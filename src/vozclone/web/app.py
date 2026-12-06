# SPDX-License-Identifier: GPL-3.0-only
"""Servidor local. Solo escucha en 127.0.0.1 y rechaza peticiones de otros orígenes."""

import io
import os
import platform
import re
import subprocess
import sys
import threading
import shutil
import json
import hashlib
import asyncio
import time
from importlib.metadata import version
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import Annotated
from urllib.parse import urlsplit

from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, JSONResponse, Response
from pydantic import BaseModel, Field, model_validator
from starlette.middleware.trustedhost import TrustedHostMiddleware

from vozclone import __version__
from vozclone.audio import AudioBuffer, export_audio
from vozclone.audio.load import read_audio, load_audio
from vozclone.audio.post import measure_lufs
from vozclone.audio.windows import windows
from vozclone.engines.manager import Engines, total_ram_gb
from vozclone.engines.catalog import engine_manifest
from vozclone.ingest import build_reference, clip_report
from vozclone.jobs import JobQueue, QueueFull, PersistenceError
from vozclone.pipeline import post, render_script
from vozclone.voices import GENDERS, ConsentError, RevocationIncomplete, VoiceLibrary, VoiceNotFound
from vozclone.web.limits import RequestLimitsMiddleware
from vozclone.storage import atomic_json

STATIC = Path(__file__).parent / "static"
PROFILES = {"fast": "6l", "quality": "castellano"}
MAX_UPLOAD = 60 * 1024 * 1024
MAX_CLIP_SECONDS = 180
MAX_VC_SECONDS = 600
MAX_STORED_CLIPS = 40
MAX_CLIPS_BYTES = 64 * 1024 * 1024
MAX_TEXT_CHARS = 12_000
OUTPUT_NAME = re.compile(r"[0-9a-f]{32}\.wav")
ABANDONED_SECONDS = 24 * 3600
DECODE_SLOTS = threading.BoundedSemaphore(2)


@dataclass
class StoredClip:
    name: str
    path: Path
    samples_bytes: int

    def audio(self):
        return load_audio(self.path, target_rate=24_000)


@dataclass
class Services:
    library: VoiceLibrary
    engines: Engines
    jobs: JobQueue
    outputs: Path
    clips: dict[str, StoredClip]
    clips_lock: object = field(default_factory=threading.RLock)


class Post(BaseModel):
    loudness: str | None = Field(default=None, pattern="^(web|redes|emision)$")
    deesser: bool = False
    limiter: bool = False


class TTSRequest(BaseModel):
    blocks: list[Annotated[str, Field(max_length=2000)]] = Field(min_length=1, max_length=200)
    voice: str
    profile: str = Field(default="fast", pattern="^(fast|quality)$")
    seed: int = Field(default=1234, ge=0, le=2**31 - 1)
    words: list[tuple[Annotated[str, Field(max_length=80)], Annotated[str, Field(max_length=120)]]] = Field(default_factory=list, max_length=500)
    post: Post = Post()

    @model_validator(mode="after")
    def bounded_text(self):
        if sum(map(len, self.blocks)) > MAX_TEXT_CHARS:
            raise ValueError(f"El guion supera {MAX_TEXT_CHARS} caracteres.")
        return self


class TranscribeRequest(BaseModel):
    clip_ids: list[str] = Field(min_length=1, max_length=MAX_STORED_CLIPS)
    language: str = Field(default="es", pattern="^(es|ca)$")  # idioma del audio: la voz catalana pide catalán


class ClipChoice(BaseModel):
    id: str
    trim: bool = True


class NewVoice(BaseModel):
    name: str
    gender: str
    language: str = "Castellano · España"
    note: str = ""
    source: str = Field(min_length=3, max_length=300)
    transcript: str = ""
    denoise: bool = False  # reducción conservadora de ruido estacionario antes de guardar la referencia
    clips: list[ClipChoice] = Field(min_length=1, max_length=MAX_STORED_CLIPS)


def decode_audio(data: bytes, limit_seconds: float) -> AudioBuffer:
    try:
        with DECODE_SLOTS:
            audio = read_audio(io.BytesIO(data), limit_seconds=limit_seconds, target_rate=24_000)
    except ValueError as error:
        raise HTTPException(400, str(error)) from error
    except Exception as error:
        raise HTTPException(400, "No se puede leer ese audio. Prueba con WAV, MP3 u OGG.") from error
    if audio.duration > limit_seconds:
        raise HTTPException(400, f"El audio dura {audio.duration:.0f} s; el máximo es {limit_seconds:.0f} s.")
    return audio


def read_upload(file: UploadFile) -> bytes:
    data = file.file.read(MAX_UPLOAD + 1)
    if len(data) > MAX_UPLOAD:
        raise HTTPException(413, "El archivo es demasiado grande (máximo 60 MB).")
    return data


def hardware() -> dict:
    cpu = platform.processor() or platform.machine()
    if sys.platform == "darwin":
        try:
            cpu = subprocess.run(["sysctl", "-n", "machdep.cpu.brand_string"], capture_output=True, text=True, timeout=2).stdout.strip() or cpu
        except (OSError, subprocess.SubprocessError):
            pass
    return {"cpu": cpu, "cores": os.cpu_count(), "ram_gb": round(total_ram_gb(), 1), "system": platform.system()}


def hardware_key() -> str:
    return json.dumps([hardware(), __version__, version("pocket-tts"), version("torch")], sort_keys=True)


def cached_models() -> list[dict]:
    from huggingface_hub.constants import HF_HUB_CACHE

    items = [("Pocket TTS · 6 capas", "kyutai/pocket-tts", "rápido"), ("Pocket TTS · ajuste castellano", "inferencekey/pocket-tts-spanish-24l-castilian", "calidad"),
             ("Whisper small", "Systran/faster-whisper-small", "transcripción"),
             ("Matxa-TTS v2 · catalán", "BSC-LT/matxa-tts-v2-ca-central-graphemes", "catalán")]
    return [{"name": n, "repo": r, "use": u, "downloaded": (Path(HF_HUB_CACHE) / f"models--{r.replace('/', '--')}").is_dir()} for n, r, u in items]


def create_app(services: Services) -> FastAPI:
    @asynccontextmanager
    async def lifespan(app):
        try:
            yield
        finally:
            await asyncio.to_thread(services.jobs.close, 30)
            await asyncio.to_thread(services.engines.close)

    app = FastAPI(title="vozclone", docs_url=None, redoc_url=None, openapi_url=None, lifespan=lifespan)
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost"])
    app.add_middleware(RequestLimitsMiddleware)
    svc = services

    @app.get("/favicon.ico", include_in_schema=False)
    def favicon():
        return Response(status_code=204)  # sin icono propio: evita el 404 en la consola del navegador

    def model_for(body: TTSRequest) -> str:
        """Las voces fijas del catálogo catalán usan su propio motor; el perfil solo afecta a Pocket TTS."""
        try:
            if svc.library.get(body.voice).engine == "matxa":
                return "matxa"
        except VoiceNotFound:
            pass
        return PROFILES[body.profile]
    svc.outputs.mkdir(parents=True, exist_ok=True)

    @app.middleware("http")
    async def same_origin_only(request: Request, call_next):
        if request.method not in ("GET", "HEAD"):
            origin = request.headers.get("origin")
            expected = urlsplit(str(request.base_url))
            def origin_tuple(url):
                parsed = urlsplit(url)
                return parsed.scheme, parsed.hostname, parsed.port or (443 if parsed.scheme == "https" else 80)
            try:
                allowed = not origin or origin_tuple(origin) == origin_tuple(expected.geturl())
            except ValueError:
                allowed = False
            if not allowed or request.headers.get("sec-fetch-site") == "cross-site":
                return JSONResponse({"detail": "Origen no permitido."}, status_code=403)
            length = request.headers.get("content-length", "0")
            if not length.isdecimal() or int(length) > 2 * MAX_UPLOAD + 1024 * 1024:
                return JSONResponse({"detail": "Petición demasiado grande."}, status_code=413)
        response = await call_next(request)
        response.headers["Cache-Control"] = "no-store"
        response.headers["X-Content-Type-Options"] = "nosniff"
        return response

    @app.exception_handler(ConsentError)
    async def consent_error(_: Request, error: ConsentError):
        return JSONResponse({"detail": str(error)}, status_code=403)

    @app.exception_handler(QueueFull)
    async def queue_full(_: Request, error: QueueFull):
        return JSONResponse({"detail": str(error)}, status_code=429, headers={"Retry-After": "5"})

    @app.exception_handler(PersistenceError)
    async def persistence_error(_: Request, error: PersistenceError):
        return JSONResponse({"detail": str(error)}, status_code=503)

    @app.exception_handler(VoiceNotFound)
    async def not_found(_: Request, error: VoiceNotFound):
        return JSONResponse({"detail": "Esa voz no existe."}, status_code=404)

    @app.exception_handler(ValueError)
    async def bad_value(_: Request, error: ValueError):
        return JSONResponse({"detail": str(error)}, status_code=400)

    @app.get("/")
    def index():
        return FileResponse(STATIC / "index.html", media_type="text/html")

    @app.get("/i18n.js")
    def i18n():
        return FileResponse(STATIC / "i18n.js", media_type="text/javascript")

    # --- estado ------------------------------------------------------------
    @app.get("/api/status")
    def status():
        return {"version": __version__, "hardware": hardware(), "models": cached_models(), "loaded": svc.engines.loaded,
                "profiles": PROFILES, "outputs": str(svc.outputs), "voices": str(svc.library.root),
                "persistence_error": svc.jobs.persistence_error, "voice_errors": svc.library.read_errors}

    @app.post("/api/engines/unload")
    def unload():
        svc.engines.unload_all()
        return svc.engines.loaded

    # --- voces -------------------------------------------------------------
    @app.get("/api/voices")
    def voices():
        return [v.public() for v in svc.library.list()]

    @app.get("/api/voices/{voice_id}/reference")
    def reference(voice_id: str):
        voice = svc.library.get(voice_id)
        if not voice.usable:
            raise ConsentError(f"No se puede usar «{voice.name}»: {voice.state[1]}")
        if voice.engine != "pocket" or not voice.reference_path.is_file():
            # Las voces fijas de Matxa no tienen audio de referencia: no hay nada que servir.
            raise HTTPException(404, f"«{voice.name}» es una voz fija del modelo: no tiene audio de referencia.")
        return FileResponse(voice.reference_path)

    @app.post("/api/voices")
    def create_voice(body: NewVoice):
        if body.gender not in GENDERS:
            raise HTTPException(400, "El tipo de voz debe ser «f» o «m».")
        chosen: list[ClipChoice] = []
        for choice in body.clips:  # una muestra repetida cuenta una vez, en su primera posición y con su primera elección
            if all(choice.id != kept.id for kept in chosen):
                chosen.append(choice)
        clips = []
        with svc.clips_lock:  # la misma cerradura que borra muestras: no se puede quitar una entre la comprobación y la lectura
            for choice in chosen:
                stored = svc.clips.get(choice.id)
                if stored is None:
                    raise HTTPException(400, "Una de las muestras ya no está cargada. Vuelve a subirla.")
                try:
                    clips.append((stored.audio(), choice.trim))
                except OSError as error:
                    raise HTTPException(400, "Una de las muestras ya no se puede leer. Vuelve a subirla.") from error
        audio, warnings = build_reference(clips, denoise=body.denoise)
        voice = svc.library.create_draft(name=body.name, gender=body.gender, language=body.language, note=body.note,
                                         source=body.source, reference=audio, transcript=body.transcript)
        for choice in chosen:
            drop_clip(choice.id)
        return {"voice": voice.public(), "warnings": warnings, "seconds": round(audio.duration, 1)}

    @app.get("/api/consent/phrase")
    def consent_phrase(holder: str, voice_id: str):
        if not holder.strip() or len(holder) > 80:
            raise HTTPException(400, "Indica el nombre del titular.")
        return svc.library.issue_challenge(voice_id, holder)

    @app.post("/api/voices/{voice_id}/consent")
    def consent(voice_id: str, holder: str = Form(...), scope: str = Form(...), expires: str = Form(...),
                phrase: str = Form(...), challenge_id: str = Form(...),
                document: UploadFile = File(...), phrase_audio: UploadFile = File(...), manual_reviewed: bool = Form(False)):
        if not manual_reviewed:
            raise HTTPException(400, "Confirma la revisión manual del permiso y de las muestras autorizadas.")
        try:
            expiry = date.fromisoformat(expires)
        except ValueError as error:
            raise HTTPException(400, "La fecha de caducidad no es válida.") from error
        spoken = decode_audio(read_upload(phrase_audio), 60)
        with svc.engines.use_stt() as stt:
            heard = stt.transcribe(spoken)
        voice = svc.library.register_consent(voice_id, holder=holder, scope=scope, expires=expiry, document=read_upload(document),
                                             document_name=document.filename or "", phrase=phrase, phrase_audio=spoken,
                                             phrase_heard=heard, challenge_id=challenge_id, manual_reviewed=manual_reviewed)
        return {"voice": voice.public(), "heard": heard}

    @app.post("/api/voices/{voice_id}/revoke")
    def revoke(voice_id: str):
        problem = None
        try:
            voice = svc.library.revoke(voice_id)
        except RevocationIncomplete as error:
            voice, problem = error.voice, error  # ya está revocada: se limpia todo lo demás y luego se avisa
        purge_voice_artifacts(voice_id)
        if problem:
            raise HTTPException(500, "Voz revocada, pero algún paso falló (registro de auditoría o borrado de archivos); "
                                     f"vuelve a intentar la revocación. Detalle: {problem}")
        return voice.public()

    index_lock = threading.RLock()
    index_path = svc.outputs / "_voces.json"

    class IndexUnreadable(Exception):
        pass

    def parse_index() -> dict:
        """El índice, `{}` si todavía no existe. Un archivo que existe pero no se puede leer NO es un índice vacío."""
        try:
            text = index_path.read_text(encoding="utf-8")
        except FileNotFoundError:
            return {}
        except OSError as error:
            raise IndexUnreadable(str(error)) from error
        try:
            data = json.loads(text)
        except ValueError as error:
            raise IndexUnreadable(str(error)) from error
        if not isinstance(data, dict) or any(not isinstance(v, list) for v in data.values()):
            raise IndexUnreadable("estructura inesperada")
        return data

    def recover_index() -> dict:
        """Reconstruye el índice desde el registro de auditoría y el historial; el archivo dañado se conserva aparte."""
        with index_lock:
            try:
                return parse_index()  # otro hilo ya lo recuperó
            except IndexUnreadable:
                pass
            rebuilt: dict[str, list[str]] = {}
            for voice_id, job_id in svc.library.audit.exports():
                name = f"{job_id}.wav"
                if OUTPUT_NAME.fullmatch(name) and (svc.outputs / name).is_file():
                    rebuilt.setdefault(voice_id, []).append(name)
            if index_path.exists():
                # Se COPIA, no se mueve: el archivo dañado sigue en su sitio (y por tanto sigue bloqueando) hasta que
                # el índice nuevo está escrito; si esa escritura falla, no queda un «no existe» que parezca índice vacío.
                shutil.copy2(index_path, index_path.with_name(f"_voces.json.danado-{int(time.time())}"))
            atomic_json(index_path, rebuilt)
            return rebuilt

    def read_index() -> dict:
        with index_lock:
            try:
                return parse_index()
            except IndexUnreadable:
                return recover_index()

    def index_add(voice_id: str, name: str) -> None:
        """Cada audio exportado queda asociado a su voz aunque el historial lo olvide."""
        with index_lock:
            data = read_index()
            names = data.setdefault(voice_id, [])
            if name not in names:
                names.append(name)
                atomic_json(index_path, data)

    def index_names(voice_id: str) -> list[str]:
        with index_lock:
            return [n for n in read_index().get(voice_id, []) if isinstance(n, str)]

    def index_add_many(voice_id: str, names: list[str]) -> None:
        with index_lock:
            data = read_index()
            known = data.setdefault(voice_id, [])
            fresh = [n for n in names if n not in known]
            if fresh:
                known.extend(fresh)
                atomic_json(index_path, data)

    def pending_revocation(name: str) -> bool:
        """True si el audio figura en el índice de una voz revocada o borrada: no se sirve aunque siga en disco."""
        try:
            index = read_index()
        except Exception:
            return True  # sin poder saber de quién es el audio, no se sirve
        for voice_id, names in index.items():
            if name in names:
                try:
                    return bool((svc.library.get(voice_id).consent or {}).get("revoked"))
                except Exception:
                    return True
        return False

    def index_forget(name: str) -> None:
        with index_lock:
            data = read_index()
            changed = False
            for names in data.values():
                if name in names:
                    names.remove(name)
                    changed = True
            if changed:
                atomic_json(index_path, {k: v for k, v in data.items() if v})

    def partial_folders(voice_id: str) -> list[Path]:
        """Fragmentos de síntesis interrumpidas de esa voz (carpetas de `_partials`)."""
        found = []
        for manifest in (svc.outputs / "_partials").glob("*/progress.json"):
            try:
                context = json.loads(json.loads(manifest.read_text(encoding="utf-8"))["context"])
                if context.get("voice_id") == voice_id:
                    found.append(manifest.parent)
            except (OSError, ValueError, KeyError, TypeError):
                continue
        return found

    def purge_voice_artifacts(voice_id: str):
        svc.jobs.cancel_voice(voice_id)
        # A running engine owns its lock; invalidate its voice at release, without blocking revocation.
        svc.engines.invalidate_voice()
        # Los audios ya exportados con esa voz también son material derivado: se borran y salen del historial.
        # El rastro (índice e historial) solo se quita DESPUÉS de confirmar que el archivo ya no existe: si el
        # borrado falla, el archivo sigue registrado, no se sirve y un nuevo intento lo vuelve a buscar.
        index_add_many(voice_id, svc.jobs.voice_files(voice_id))
        failures: list[str] = []
        for name in index_names(voice_id):
            if OUTPUT_NAME.fullmatch(name):
                try:
                    (svc.outputs / name).unlink(missing_ok=True)
                except OSError as error:
                    failures.append(f"{name}: {error}")
                    continue
            index_forget(name)
        for folder in partial_folders(voice_id):
            try:
                shutil.rmtree(folder)
            except OSError as error:
                failures.append(f"{folder.name}: {error}")
        if failures:
            raise HTTPException(500, "Voz revocada, pero no se pudieron borrar todos sus audios derivados "
                                     f"({len(failures)}); vuelve a intentar la revocación. Detalle: {failures[0]}")
        svc.jobs.purge_voice(voice_id)

    @app.delete("/api/voices/{voice_id}")
    def delete_voice(voice_id: str):
        try:
            svc.library.delete(voice_id)
        except VoiceNotFound:
            # La ficha ya se borró en un intento anterior cuya limpieza falló: se reintenta solo la limpieza.
            if not (index_names(voice_id) or svc.jobs.voice_files(voice_id) or partial_folders(voice_id)):
                raise
        purge_voice_artifacts(voice_id)
        return {"ok": True}

    # --- muestras en memoria (ingesta y voz a voz) ----------------------------
    @app.post("/api/clips")
    def upload_clip(file: UploadFile = File(...)):
        limit = MAX_VC_SECONDS
        audio = decode_audio(read_upload(file), limit)
        clip_id = os.urandom(8).hex()
        name = (file.filename or "audio")[:80]
        with svc.clips_lock:
            used = sum(item.samples_bytes for item in svc.clips.values())
            if len(svc.clips) >= MAX_STORED_CLIPS or used + audio.samples.nbytes > MAX_CLIPS_BYTES:
                raise HTTPException(413, "Memoria de muestras llena. Quita muestras antes de subir otras.")
            folder = svc.library.root / "_uploads"
            path = export_audio(audio, folder / f"{clip_id}.wav")
            atomic_json(folder / f"{clip_id}.json", {"name": name, "samples_bytes": audio.samples.nbytes})
            svc.clips[clip_id] = StoredClip(name, path, audio.samples.nbytes)
        return {"id": clip_id, "name": name, **clip_report(audio)}

    @app.delete("/api/clips/{clip_id}")
    def drop_clip(clip_id: str):
        with svc.clips_lock:
            clip = svc.clips.pop(clip_id, None)
            if clip:
                clip.path.unlink(missing_ok=True)
                clip.path.with_suffix(".json").unlink(missing_ok=True)
        return {"ok": True}

    # --- trabajos ----------------------------------------------------------
    def execute_transcription(job, payload):
        body = TranscribeRequest.model_validate(payload)
        items = list(dict.fromkeys(body.clip_ids))
        checkpoint = svc.outputs / "_partials" / job.id / "transcripts.json"
        texts = json.loads(checkpoint.read_text(encoding="utf-8")) if checkpoint.is_file() else {}
        fragments_path = checkpoint.with_name("windows.json")
        fragments = json.loads(fragments_path.read_text(encoding="utf-8")) if fragments_path.is_file() else {}
        with svc.engines.use_stt() as stt:
            for index, clip_id in enumerate(items):
                job.check()
                if clip_id in texts:
                    continue
                with svc.clips_lock:
                    if clip_id not in svc.clips:
                        raise ValueError("La muestra se eliminó antes de transcribirla.")
                    audio = svc.clips[clip_id].audio()
                job.update(index / len(items), f"Transcribiendo {index + 1} de {len(items)}")
                cached = fragments.setdefault(clip_id, {})
                spans = windows(audio.samples, audio.sample_rate)
                for number, (begin, end) in enumerate(spans):
                    job.check()
                    key = str(number)
                    if key not in cached:
                        cached[key] = stt.transcribe(AudioBuffer(audio.samples[begin:end], audio.sample_rate),
                                                     language=body.language, check=job.check)
                        atomic_json(fragments_path, fragments)
                texts[clip_id] = " ".join(cached[str(i)] for i in range(len(spans))).strip()
                atomic_json(checkpoint, texts)
        shutil.rmtree(checkpoint.parent, ignore_errors=True)  # terminado: ya no hace falta reanudar
        return {"texts": texts}

    svc.jobs.register_handler("transcripción", execute_transcription)

    @app.post("/api/jobs/transcribe")
    def transcribe(body: TranscribeRequest):
        with svc.clips_lock:
            if any(c not in svc.clips for c in body.clip_ids):
                raise HTTPException(400, "Una de las muestras ya no está cargada. Vuelve a subirla.")
        return svc.jobs.submit("transcripción", f"Transcribir {len(body.clip_ids)} audio(s)",
                               lambda job: execute_transcription(job, body.model_dump()), request=body.model_dump()).public()

    def execute_tts(job, payload):
        started = time.monotonic()
        body = TTSRequest.model_validate(payload)
        voice = svc.library.get(body.voice)
        model = model_for(body)
        checkpoint = svc.outputs / "_partials" / job.id
        resumed = checkpoint.exists()
        try:
            def check():
                job.check()
                with svc.library.export_guard(body.voice):
                    pass
            reference_audio, _ = svc.library.reference_for_use(body.voice)  # y otra vez al ejecutar: pudo revocarse
            with svc.engines.use_tts(model) as engine:
                job.update(0.02, "Preparando la voz")
                if reference_audio is None:
                    engine.set_speaker(voice.speaker)
                else:
                    engine.set_voice(reference_audio)
                audio, warnings = render_script(engine, body.blocks, body.words, seed=body.seed, check=check,
                                                progress=lambda f, d: job.update(0.05 + 0.85 * f, d),
                                                checkpoint_dir=checkpoint,
                                                checkpoint_context=json.dumps(job.meta, sort_keys=True))
            job.check()
            job.update(0.93, "Posproducción")
            audio = post(audio, body.post.model_dump())
            with svc.library.export_guard(body.voice):
                job.check()
                name = f"{job.id}.wav"
                # Primero la asociación voz → audio y después el WAV: si el registro falla, el trabajo termina
                # en error SIN haber publicado un archivo que la revocación no sabría encontrar.
                index_add(voice.id, name)
                path = export_audio(audio, svc.outputs / name, overwrite=True)
                svc.library.audit.record("generation.exported", voice_id=voice.id, job_id=job.id,
                                         model=model, parameters=job.meta,
                                         hardware=hardware_key(), characters=sum(map(len, body.blocks)),
                                         wall_seconds=time.monotonic() - started, resumed=resumed,
                                         output_sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
                                         request_sha256=hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest())
            exported = load_audio(path)
            shutil.rmtree(checkpoint, ignore_errors=True)  # exportado: los fragmentos intermedios sobran
            return {"file": path.name, "duration": round(exported.duration, 2), "lufs": round(measure_lufs(exported), 1),
                    "warnings": warnings, "voice": voice.name, "model": model}
        finally:
            try:
                usable = svc.library.get(body.voice).usable
            except VoiceNotFound:
                usable = False
            if not usable:
                shutil.rmtree(checkpoint, ignore_errors=True)
                (svc.outputs / f"{job.id}.wav").unlink(missing_ok=True)

    svc.jobs.register_handler("síntesis", execute_tts)

    @app.post("/api/jobs/estimate")
    def estimate(body: TTSRequest):
        return svc.library.audit.estimate(model_for(body), sum(map(len, body.blocks)), hardware_key())

    @app.post("/api/jobs/tts")
    def tts(body: TTSRequest):
        voice = svc.library.get(body.voice)
        with svc.library.export_guard(body.voice):
            pass
        model = model_for(body)

        chars = sum(len(b) for b in body.blocks)
        return svc.jobs.submit("síntesis", f"{voice.name} · {chars} caracteres", lambda job: execute_tts(job, body.model_dump()),
                               {"voice": voice.name, "voice_id": voice.id, "model": model, "seed": body.seed,
                                "version": __version__, "engine": engine_manifest(model),
                                "post": body.post.model_dump()}, request=body.model_dump()).public()

    @app.post("/api/jobs/{job_id}/resume")
    def resume(job_id: str):
        found = svc.jobs.get(job_id)
        if not found:
            raise HTTPException(404, "Ese trabajo no existe.")
        if found.meta.get("voice_id"):
            with svc.library.export_guard(found.meta["voice_id"]):
                pass
        return svc.jobs.resume(job_id).public()

    @app.get("/api/jobs/{job_id}")
    def job(job_id: str):
        found = svc.jobs.get(job_id)
        if not found:
            raise HTTPException(404, "Ese trabajo ya no existe.")
        return found.public()

    @app.post("/api/jobs/{job_id}/cancel")
    def cancel(job_id: str):
        return {"cancelled": svc.jobs.cancel(job_id)}

    @app.get("/api/history")
    def history():
        return svc.jobs.history()

    @app.delete("/api/history")
    def clear_history():
        try:
            svc.jobs.clear_history()
        except (OSError, ValueError, TypeError) as error:
            raise HTTPException(500, f"No se pudo borrar el historial; sigue como estaba. Detalle: {error}") from error
        return {"ok": True}

    # --- resultados --------------------------------------------------------
    @app.get("/api/outputs/{name}")
    def output(name: str):
        if not OUTPUT_NAME.fullmatch(name) or not (svc.outputs / name).is_file() or pending_revocation(name):
            raise HTTPException(404, "Ese audio no existe.")
        return FileResponse(svc.outputs / name, media_type="audio/wav", filename=name)

    @app.delete("/api/outputs/{name}")
    def delete_output(name: str):
        if not OUTPUT_NAME.fullmatch(name):
            raise HTTPException(404, "Ese audio no existe.")
        (svc.outputs / name).unlink(missing_ok=True)
        index_forget(name)
        return {"ok": True}

    return app


def build_services(data_dir: Path, outputs_dir: Path, examples_dir: Path | None, *, tts_factory=None, stt_factory=None) -> Services:
    if tts_factory is None:
        def tts_factory(model):  # importación tardía: torch tarda en cargar
            if model == "matxa":
                from vozclone.engines.matxa import MatxaEngine

                return MatxaEngine()
            from vozclone.engines.pocket import PocketEngine

            return PocketEngine(model)

    if stt_factory is None:
        def stt_factory():
            from vozclone.engines.whisper import WhisperTranscriber

            return WhisperTranscriber()

    clips = {}
    uploads = data_dir / "_uploads"
    now = time.time()
    # Muestras subidas y abandonadas (pestaña cerrada antes de crear la voz): la interfaz ya no las conoce
    # y ocuparían la cuota para siempre, además de ser audio de una voz. Se borran pasado un día.
    for path in list(uploads.glob("*")):
        try:
            if path.is_file() and now - path.stat().st_mtime > ABANDONED_SECONDS:
                path.unlink()
        except OSError:
            continue
    for path in (uploads).glob("*.wav"):
        if not path.with_suffix(".json").is_file():
            path.unlink(missing_ok=True)  # WAV sin sus metadatos: huérfano
    # Fragmentos de trabajos interrumpidos hace más de una semana: ya nadie los va a reanudar.
    for folder in list((outputs_dir / "_partials").glob("*")) if (outputs_dir / "_partials").is_dir() else []:
        try:
            if folder.is_dir() and now - folder.stat().st_mtime > 7 * 86_400:
                shutil.rmtree(folder, ignore_errors=True)
        except OSError:
            continue
    for path in uploads.glob("*.json"):
        try:
            if not re.fullmatch(r"[0-9a-f]{16}", path.stem) or not path.with_suffix(".wav").is_file():
                continue
            meta = json.loads(path.read_text(encoding="utf-8"))
            if not isinstance(meta.get("name"), str) or not isinstance(meta.get("samples_bytes"), int) or meta["samples_bytes"] <= 0:
                continue
            clips[path.stem] = StoredClip(meta["name"], path.with_suffix(".wav"), meta["samples_bytes"])
        except (OSError, ValueError, TypeError, AttributeError):
            continue  # una muestra dañada se descarta; el resto de la biblioteca arranca igual
    jobs = JobQueue(outputs_dir / "historial.json")
    # La limpieza de muestras antiguas ya pasó: una transcripción interrumpida cuya muestra se borró no se puede reanudar.
    jobs.drop_resume(lambda request: any(c not in clips for c in request.get("clip_ids") or []),
                     "La muestra ya no está disponible; vuelve a subir el audio.")
    return Services(library=VoiceLibrary(data_dir, examples_dir), engines=Engines(tts_factory, stt_factory),
                    jobs=jobs, outputs=outputs_dir, clips=clips)
