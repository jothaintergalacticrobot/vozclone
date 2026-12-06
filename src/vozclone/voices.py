# SPDX-License-Identifier: GPL-3.0-only
"""Biblioteca de voces con registro de consentimiento.

Una voz solo se puede usar si tiene licencia libre registrada o un consentimiento
revisado manualmente y vigente. Esto es un registro y una comprobación de la frase,
no una verificación legal de la identidad de nadie.
"""

import difflib
import hashlib
import json
import re
import secrets
import shutil
import time
import unicodedata
from contextlib import contextmanager
from functools import wraps
from dataclasses import dataclass
from datetime import date, datetime, timezone
from pathlib import Path

from vozclone.audio import AudioBuffer, export_audio, load_audio
from vozclone.storage import atomic_json, process_lock
from vozclone.audit import AuditLog

GENDERS = ("f", "m")
SCOPE_MAX = 600
PHRASE_THRESHOLD = 0.7  # parecido mínimo entre la frase leída y la transcrita
CHALLENGE_SECONDS = 600


def synchronized(method):
    @wraps(method)
    def wrapped(self, *args, **kwargs):
        with self._lock:
            return method(self, *args, **kwargs)
    return wrapped

_CODE_WORDS = ("amapola", "bruma", "cometa", "delta", "enebro", "faro", "glaciar", "huerto",
               "isla", "jazmín", "kiwi", "laurel", "marea", "nogal", "olivo", "pradera")


class RevocationIncomplete(Exception):
    """La voz ya está revocada, pero algún paso de la limpieza o del registro falló: conviene reintentar."""

    def __init__(self, voice, problems):
        self.voice = voice
        self.problems = problems
        super().__init__("; ".join(f"{type(p).__name__}: {p}" for p in problems))


class ConsentError(Exception):
    """La voz no se puede usar: falta consentimiento, está caducado o revocado."""


class VoiceNotFound(KeyError):
    pass


@dataclass
class Voice:
    id: str
    name: str
    gender: str
    language: str
    note: str
    builtin: bool
    source: str
    license: str
    created: str
    consent: dict | None
    transcript: str
    reference_path: Path
    engine: str = "pocket"  # «matxa»: voz fija del modelo catalán, sin audio de referencia
    speaker: int = 0

    @property
    def state(self) -> tuple[str, str]:
        """(estado, motivo). Estados: libre, registrado, pendiente, caducado, revocado."""
        if self.license and self.builtin:
            return "libre", f"Licencia libre registrada: {self.license}"
        consent = self.consent
        if not consent:
            return "pendiente", "Falta registrar el consentimiento del titular."
        if consent.get("revoked"):
            return "revocado", "El titular ha revocado el consentimiento."
        if consent.get("audit_pending"):
            return "pendiente", "No se pudo guardar el registro de auditoría del consentimiento; vuelve a registrarlo."
        if (consent.get("status") != "registrado" or not consent.get("challenge_id")
                or consent.get("manual_reviewed") is not True or consent.get("review_method") != "manual"):
            return "pendiente", consent.get("reason") or "Falta registrar la revisión manual del consentimiento."
        if date.fromisoformat(consent["expires"]) < date.today():
            return "caducado", f"El consentimiento caducó el {consent['expires']}."
        return "registrado", f"Consentimiento de {consent['holder']} revisado manualmente y vigente hasta {consent['expires']}."

    @property
    def usable(self) -> bool:
        return self.state[0] in ("libre", "registrado")

    def public(self) -> dict:
        state, reason = self.state
        consent = None
        if self.consent:
            consent = {k: self.consent.get(k) for k in ("holder", "scope", "expires", "status", "revoked", "phrase_score", "manual_reviewed", "review_method")}
        return {
            "id": self.id, "name": self.name, "gender": self.gender, "language": self.language,
            "note": self.note, "builtin": self.builtin, "source": self.source, "license": self.license,
            "engine": self.engine, "created": self.created, "state": state, "reason": reason, "usable": self.usable,
            "consent": consent, "reference_seconds": None,
        }


def _slug(name: str) -> str:
    text = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:30] or "voz"


def _normalize(text: str) -> str:
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9 ]+", " ", text).split() and " ".join(re.sub(r"[^a-z0-9 ]+", " ", text).split())


def new_consent_phrase(holder: str) -> str:
    """Frase aleatoria que el titular debe leer: evita reutilizar una grabación antigua."""
    code = " ".join(secrets.choice(_CODE_WORDS) for _ in range(3))
    return f"Yo, {holder.strip()}, autorizo el uso de mi voz con esta herramienta. Mi código es {code}."


def phrase_code(phrase: str) -> list[str]:
    """Las tres palabras aleatorias del final: prueban que la grabación es nueva."""
    return (_normalize(phrase) or "").split()[-3:]


def phrase_matches(expected: str, heard: str) -> tuple[bool, float]:
    """Parecido suficiente y, además, el código aleatorio completo y en su sitio."""
    if not (_normalize(expected) and _normalize(heard)):
        return False, 0.0
    score = phrase_similarity(expected, heard)
    spoken = (_normalize(heard) or "").split()
    code = phrase_code(expected)
    has_code = spoken[-len(code):] == code if code else True
    return score >= PHRASE_THRESHOLD and has_code, score


def phrase_similarity(expected: str, heard: str) -> float:
    return difflib.SequenceMatcher(None, _normalize(expected) or "", _normalize(heard) or "").ratio()


class VoiceLibrary:
    def __init__(self, root: Path, examples_dir: Path | None = None) -> None:
        self.root = Path(root)
        self.examples_dir = Path(examples_dir) if examples_dir else None
        self.root.mkdir(parents=True, exist_ok=True, mode=0o700)
        self._lock = process_lock(self.root / "_library.lock")
        self.audit = AuditLog(self.root / "_audit.sqlite3")
        self.read_errors: dict[str, str] = {}

    @synchronized
    def issue_challenge(self, voice_id: str, holder: str) -> dict:
        voice = self.get(voice_id)
        holder = holder.strip()
        if not holder or len(holder) > 80 or voice.builtin or voice.state[0] == "revocado":
            raise ConsentError("No se puede emitir una frase para esa voz o titular.")
        challenge = {"id": secrets.token_hex(24), "voice_id": voice.id, "holder": holder,
                     "phrase": new_consent_phrase(holder), "expires_at": time.time() + CHALLENGE_SECONDS}
        atomic_json(voice.reference_path.parent / "challenge.json", challenge)
        return challenge

    def _consume_challenge(self, voice: Voice, challenge_id: str, holder: str, phrase: str) -> None:
        path = voice.reference_path.parent / "challenge.json"
        try:
            challenge = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            raise ConsentError("Genera una nueva frase de consentimiento.") from None
        if (not challenge_id or challenge.get("id") != challenge_id or challenge.get("voice_id") != voice.id
                or challenge.get("holder") != holder or challenge.get("phrase") != phrase
                or challenge.get("expires_at", 0) <= time.time()):
            raise ConsentError("La frase no corresponde a esta voz y titular, o ha caducado.")
        # A submitted recording consumes the challenge even when transcription fails.
        path.unlink()

    # --- lectura -----------------------------------------------------------
    def _builtins(self) -> list[Voice]:
        voices = [Voice("catala-50", "Català · veu 50", "f", "Català", "Voz incluida del modelo Matxa v2 (voz 50)", True,
                        "Matxa-TTS v2 (BSC / Aina); entrenado con FestCat y OpenSLR 69",
                        "GPL-3.0 (modelo) · CC BY-SA 3.0/4.0 (datos)", "2026-12-06", None, "", Path(), "matxa", 50)]
        if not self.examples_dir:
            return voices
        items = [("ejemplo-mujer", "Sharvard · mujer", "f", "sharvard_F.mp3"),
                 ("ejemplo-hombre", "Sharvard · hombre", "m", "sharvard_M.mp3")]
        for vid, name, gender, filename in items:
            path = self.examples_dir / filename
            if path.is_file():
                voices.append(Voice(vid, name, gender, "Castellano · España", "Voz de ejemplo (audio sintético)", True,
                                    "Sharvard (Aubanel, García Lecumberri y Cooke, 2014) vía Piper", "CC BY 3.0",
                                    "2026-12-06", None, "", path))
        return voices

    def _read(self, folder: Path) -> Voice | None:
        meta_path = folder / "meta.json"
        if not meta_path.is_file():
            return None
        try:
            if folder.is_symlink():
                raise ValueError("No se admiten enlaces simbólicos en la biblioteca.")
            meta = json.loads(meta_path.read_text(encoding="utf-8"))
            if not isinstance(meta, dict) or meta.get("id") != folder.name:
                raise ValueError("Identificador de voz inválido.")
            voice = Voice(builtin=False, reference_path=folder / "reference.wav", **meta)
            if any(not isinstance(getattr(voice, key), str) for key in
                   ("id", "name", "gender", "language", "note", "source", "license", "created", "transcript")):
                raise ValueError("Metadatos de voz inválidos.")
            if voice.consent is not None and not isinstance(voice.consent, dict):
                raise ValueError("Consentimiento inválido.")
            voice.state  # validate dates/fields before returning the record
            self.read_errors.pop(folder.name, None)
            return voice
        except (OSError, ValueError, TypeError, KeyError) as error:
            self.read_errors[folder.name] = str(error)
            return None

    @synchronized
    def list(self) -> list[Voice]:
        users = [v for f in sorted(self.root.iterdir()) if f.is_dir() and not f.name.startswith("_") and (v := self._read(f))]
        return self._builtins() + users

    @synchronized
    def get(self, voice_id: str) -> Voice:
        for voice in self._builtins():
            if voice.id == voice_id:
                return voice
        if not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,50}", voice_id):
            raise VoiceNotFound(voice_id)
        voice = self._read(self.root / voice_id)
        if voice is not None:
            return voice
        raise VoiceNotFound(voice_id)

    # --- escritura ---------------------------------------------------------
    @synchronized
    def _save(self, voice: Voice) -> None:
        meta = {k: getattr(voice, k) for k in ("id", "name", "gender", "language", "note", "source", "license",
                                                "created", "consent", "transcript")}
        atomic_json(voice.reference_path.parent / "meta.json", meta)

    @synchronized
    def create_draft(self, *, name: str, gender: str, language: str, note: str, source: str,
                     reference: AudioBuffer, transcript: str) -> Voice:
        name = name.strip()
        if not name or len(name) > 40:
            raise ValueError("El nombre debe tener entre 1 y 40 caracteres.")
        if gender not in GENDERS:
            raise ValueError("El tipo de voz debe ser «f» o «m».")
        voice_id = f"{_slug(name)}-{secrets.token_hex(3)}"
        folder = self.root / voice_id
        folder.mkdir(mode=0o700)
        try:
            export_audio(reference, folder / "reference.wav")
            voice = Voice(voice_id, name, gender, language, note.strip()[:200], False, source.strip()[:300], "",
                          datetime.now(timezone.utc).isoformat(timespec="seconds"), None, transcript.strip(),
                          folder / "reference.wav")
            self._save(voice)
            self.audit.record("voice.draft", voice_id=voice.id)
        except Exception:
            shutil.rmtree(folder, ignore_errors=True)
            raise
        return voice

    @synchronized
    def register_consent(self, voice_id: str, *, holder: str, scope: str, expires: date, document: bytes,
                         document_name: str, phrase: str, phrase_audio: AudioBuffer, phrase_heard: str,
                         challenge_id: str = "", manual_reviewed: bool = False) -> Voice:
        voice = self.get(voice_id)
        if voice.builtin:
            raise ValueError("Las voces de ejemplo no necesitan consentimiento: tienen licencia libre.")
        if voice.state[0] == "revocado":
            raise ConsentError("Esta voz fue revocada; sus muestras ya no están disponibles.")
        holder, scope = holder.strip(), scope.strip()
        if not holder or not scope or len(scope) > SCOPE_MAX:
            raise ValueError("Indica el titular y el alcance del uso (hasta 600 caracteres).")
        if expires <= date.today():
            raise ValueError("La fecha de caducidad debe ser posterior a hoy.")
        if not document:
            raise ValueError("Falta el documento de consentimiento firmado.")
        if manual_reviewed is not True:
            raise ValueError("Revisa el permiso y confirma que las muestras están autorizadas para el alcance indicado.")
        self._consume_challenge(voice, challenge_id, holder, phrase)
        ok, score = phrase_matches(phrase, phrase_heard)
        # Cada alta guarda sus pruebas en su PROPIA carpeta: si algo falla a medias, el consentimiento vigente
        # sigue apuntando a sus pruebas originales (documento y frase que casan con su hash).
        revision = f"{datetime.now(timezone.utc):%Y%m%dT%H%M%S}-{secrets.token_hex(3)}"
        base = voice.reference_path.parent / "consentimiento"
        folder = base / revision
        folder.mkdir(parents=True)
        suffix = Path(document_name).suffix.lower()
        suffix = suffix if re.fullmatch(r"\.[a-z0-9]{1,5}", suffix) else ".bin"
        try:
            (folder / f"documento{suffix}").write_bytes(document)
            export_audio(phrase_audio, folder / "frase.wav", overwrite=True)
        except BaseException:
            shutil.rmtree(folder, ignore_errors=True)
            raise
        voice.consent = {
            "evidence": revision,
            # La voz no se habilita hasta que el evento de auditoría esté guardado (ver Voice.state).
            "audit_pending": "consent.registered",
            "holder": holder, "scope": scope, "expires": expires.isoformat(), "revoked": False,
            "challenge_id": challenge_id,
            "manual_reviewed": True, "review_method": "manual",
            "document_sha256": hashlib.sha256(document).hexdigest(), "phrase": phrase, "phrase_heard": phrase_heard,
            "phrase_score": round(score, 2), "registered": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "status": "registrado" if ok else "pendiente",
            "reason": None if ok else f"La frase leída no coincide con la pedida o falta el código final (parecido {score:.0%}). Graba de nuevo.",
        }
        try:
            self._save(voice)
        except BaseException:
            shutil.rmtree(folder, ignore_errors=True)  # la ficha no cambió: estas pruebas no pertenecen a nadie
            raise
        self.audit.record("consent.registered", voice_id=voice.id, challenge_id=challenge_id,
                          status=voice.consent["status"], document_sha256=voice.consent["document_sha256"], review_method="manual")
        voice.consent.pop("audit_pending")
        self._save(voice)
        # Con el nuevo consentimiento ya guardado, las pruebas de revisiones anteriores sobran.
        for old in base.iterdir():
            if old.name != revision:
                shutil.rmtree(old, ignore_errors=True) if old.is_dir() else old.unlink(missing_ok=True)
        return voice

    @synchronized
    def revoke(self, voice_id: str) -> Voice:
        voice = self.get(voice_id)
        if voice.builtin or not voice.consent:
            raise ValueError("Esta voz no tiene un consentimiento que revocar.")
        voice.consent["revoked"] = True
        self._save(voice)
        # La revocación manda: un fallo del registro de auditoría NO puede impedir la limpieza. Si falla, el
        # evento queda marcado como pendiente en meta.json y se registra en el siguiente intento.
        problems: list[Exception] = []
        try:
            self.audit.record("consent.revoked", voice_id=voice.id,
                              document_sha256=voice.consent.get("document_sha256"))
            if voice.consent.pop("audit_pending", None):
                self._save(voice)
        except Exception as error:
            problems.append(error)
            voice.consent["audit_pending"] = "consent.revoked"
            try:
                self._save(voice)
            except Exception:
                pass  # sin poder anotarlo, el error se comunica igualmente y revocar de nuevo lo reintenta
        # Keep the tombstone and document hash; erase audio and derived material.
        for path in voice.reference_path.parent.iterdir():
            if path.name == "meta.json":
                continue
            try:
                if path.is_dir() and not path.is_symlink():
                    shutil.rmtree(path)
                else:
                    path.unlink(missing_ok=True)
            except OSError as error:
                problems.append(error)  # se sigue con el resto; revocar de nuevo reintenta lo que falte
        if problems:
            raise RevocationIncomplete(voice, problems)
        return voice

    @synchronized
    def delete(self, voice_id: str) -> None:
        voice = self.get(voice_id)
        if voice.builtin:
            raise ValueError("Las voces de ejemplo forman parte del repositorio.")
        self.audit.record("voice.deleted", voice_id=voice.id)
        shutil.rmtree(voice.reference_path.parent)

    # --- uso ---------------------------------------------------------------
    @synchronized
    def reference_for_use(self, voice_id: str) -> tuple[AudioBuffer, str]:
        """Devuelve la referencia solo si el consentimiento lo permite."""
        voice = self.get(voice_id)
        if not voice.usable:
            raise ConsentError(f"No se puede usar «{voice.name}»: {voice.state[1]}")
        if voice.engine != "pocket":  # voz fija: no hay audio que preparar
            return None, ""
        return load_audio(voice.reference_path), voice.transcript

    @contextmanager
    def export_guard(self, voice_id: str):
        """Linearize export against revocation: no export can start after it."""
        with self._lock:
            voice = self.get(voice_id)
            if not voice.usable:
                raise ConsentError("El consentimiento de esta voz no está vigente.")
            yield voice

    def id_for_reference(self, path: Path) -> str:
        """Legacy --ref accepts only an existing, authorized library reference."""
        for voice in self.list():
            # Las voces fijas (Matxa) no tienen archivo de referencia: su `Path()` vacío coincidiría con «.»
            if voice.engine != "pocket" or not voice.reference_path.is_file():
                continue
            if voice.reference_path.resolve() == path.resolve():
                with self.export_guard(voice.id):
                    return voice.id
        raise ConsentError("La referencia no pertenece a una voz autorizada. Regístrala en la biblioteca y usa --voz.")
