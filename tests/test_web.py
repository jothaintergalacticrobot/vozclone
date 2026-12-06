# SPDX-License-Identifier: GPL-3.0-only
import io
import time
from datetime import date, timedelta

import numpy as np
import pytest
import soundfile as sf
from fastapi.testclient import TestClient

from vozclone.audio import AudioBuffer
from vozclone.web.app import build_services, create_app


class FakeTTS:
    def set_voice(self, reference):
        self.reference = reference

    def synthesize(self, text, *, seed, check=None):
        t = np.arange(12_000) / 24_000
        return AudioBuffer((0.2 * np.sin(2 * np.pi * 200 * t)).astype("float32"), 24_000)


class FakeSTT:
    def transcribe(self, audio, *, language="es", check=None):
        return self.said


def wav(seconds=3.0, rate=24_000):
    t = np.arange(int(seconds * rate)) / rate
    buffer = io.BytesIO()
    sf.write(buffer, (0.3 * np.sin(2 * np.pi * 220 * t)).astype("float32"), rate, format="WAV")
    return buffer.getvalue()


@pytest.fixture
def env(tmp_path):
    examples = tmp_path / "ejemplos"
    examples.mkdir()
    sf.write(examples / "sharvard_F.mp3", np.zeros(4000, dtype="float32") + 0.01, 22_050, format="WAV")  # lectura por contenido
    stt = FakeSTT()
    services = build_services(tmp_path / "voices", tmp_path / "salidas", examples, tts_factory=lambda m: FakeTTS(), stt_factory=lambda: stt)
    services.engines._idle = 0
    with TestClient(create_app(services), base_url="http://127.0.0.1:8765") as client:
        yield client, services, stt


def wait_job(client, job_id):
    for _ in range(300):
        data = client.get(f"/api/jobs/{job_id}").json()
        if data["state"] in ("terminado", "error", "cancelado"):
            return data
        time.sleep(0.02)
    raise AssertionError("el trabajo no terminó")


def make_voice(client):
    clip = client.post("/api/clips", files={"file": ("a.wav", wav(), "audio/wav")}).json()
    created = client.post("/api/voices", json={"name": "Mi voz", "gender": "f", "source": "grabación propia", "clips": [{"id": clip["id"]}]})
    assert created.status_code == 200, created.text
    return created.json()["voice"]


def test_la_pagina_y_el_estado(env):
    client, _, _ = env
    assert client.get("/").status_code == 200
    status = client.get("/api/status").json()
    assert status["profiles"]["quality"] == "castellano" and "hardware" in status


def test_no_admite_trabajo_si_no_puede_guardarlo(env):
    client, services, _ = env
    services.jobs._state_path.mkdir()
    response = client.post("/api/jobs/tts", json={"blocks": ["Hola"], "voice": "ejemplo-mujer"})
    assert response.status_code == 503
    assert "guardar" in response.json()["detail"]
    assert not services.jobs._jobs
    assert services.jobs._worker.is_alive()
    assert client.get("/api/status").json()["persistence_error"]


def test_rechaza_hosts_y_origenes_ajenos(env):
    client, _, _ = env
    assert client.get("/api/status", headers={"host": "evil.example"}).status_code == 400
    assert client.post("/api/engines/unload", headers={"origin": "https://evil.example"}).status_code == 403
    assert client.post("/api/engines/unload", headers={"origin": "http://127.0.0.1:9999"}).status_code == 403
    assert client.post("/api/engines/unload", headers={"origin": "http://127.0.0.1:8765"}).status_code == 200


def test_voz_sin_consentimiento_no_sintetiza(env):
    client, _, _ = env
    voice = make_voice(client)
    assert voice["state"] == "pendiente"
    response = client.post("/api/jobs/tts", json={"blocks": ["Hola"], "voice": voice["id"]})
    assert response.status_code == 403 and "consentimiento" in response.json()["detail"].lower()


def test_flujo_completo_con_consentimiento(env):
    client, services, stt = env
    voice = make_voice(client)
    challenge = client.get("/api/consent/phrase", params={"holder": "Ana Pérez", "voice_id": voice["id"]}).json()
    phrase = challenge["phrase"]
    stt.said = phrase
    files = {"document": ("firma.pdf", b"%PDF-firmado", "application/pdf"), "phrase_audio": ("f.wav", wav(), "audio/wav")}
    data = {"holder": "Ana Pérez", "scope": "Pruebas", "expires": (date.today() + timedelta(days=10)).isoformat(),
            "phrase": phrase, "challenge_id": challenge["id"], "manual_reviewed": "true"}
    result = client.post(f"/api/voices/{voice['id']}/consent", data=data, files=files).json()
    assert result["voice"]["state"] == "registrado"
    assert result["voice"]["consent"]["review_method"] == "manual"
    assert result["voice"]["consent"]["manual_reviewed"] is True

    job = client.post("/api/jobs/tts", json={"blocks": ["Hola [pausa 1s] mundo", "Otro bloque"], "voice": voice["id"],
                                             "post": {"loudness": "web", "deesser": True, "limiter": True}}).json()
    done = wait_job(client, job["id"])
    assert done["state"] == "terminado", done
    assert abs(done["result"]["lufs"] - (-16.0)) < 1.0
    audio = client.get(f"/api/outputs/{done['result']['file']}")
    assert audio.status_code == 200 and audio.content[:4] == b"RIFF"
    assert client.get("/api/history").json()[0]["id"] == job["id"]
    # Terminado: los fragmentos intermedios ya no hacen falta.
    assert not (services.outputs / "_partials" / job["id"]).exists()

    client.post(f"/api/voices/{voice['id']}/revoke")
    # Revocar borra también el audio ya generado con esa voz y su rastro en el historial.
    assert client.get(f"/api/outputs/{done['result']['file']}").status_code == 404
    assert all(entry["id"] != job["id"] for entry in client.get("/api/history").json())
    assert client.post("/api/jobs/tts", json={"blocks": ["Hola"], "voice": voice["id"]}).status_code == 403


@pytest.mark.parametrize("review", [None, "false"])
def test_sin_revision_manual_no_registra_ni_transcribe(env, review):
    client, services, stt = env
    voice = make_voice(client)
    challenge = client.get("/api/consent/phrase", params={"holder": "Ana", "voice_id": voice["id"]}).json()
    files = {"document": ("permiso.txt", b"permiso", "text/plain"), "phrase_audio": ("frase.wav", wav(), "audio/wav")}
    data = {"holder": "Ana", "scope": "Pruebas", "expires": (date.today() + timedelta(days=10)).isoformat(),
            "phrase": challenge["phrase"], "challenge_id": challenge["id"]}
    if review is not None:
        data["manual_reviewed"] = review
    # FakeSTT has no transcript configured: calling it would fail this request.
    assert not hasattr(stt, "said")
    response = client.post(f"/api/voices/{voice['id']}/consent", data=data, files=files)
    assert response.status_code == 400
    assert "revisión manual" in response.json()["detail"]
    assert services.library.get(voice["id"]).state[0] == "pendiente"
    assert (services.library.get(voice["id"]).reference_path.parent / "challenge.json").exists()


def test_frase_equivocada_deja_la_voz_pendiente(env):
    client, _, stt = env
    voice = make_voice(client)
    challenge = client.get("/api/consent/phrase", params={"holder": "Ana", "voice_id": voice["id"]}).json()
    stt.said = "otra cosa muy distinta"
    files = {"document": ("firma.pdf", b"x", "application/pdf"), "phrase_audio": ("f.wav", wav(), "audio/wav")}
    data = {"holder": "Ana", "scope": "x", "expires": (date.today() + timedelta(days=10)).isoformat(),
            "phrase": challenge["phrase"], "challenge_id": challenge["id"], "manual_reviewed": "true"}
    assert client.post(f"/api/voices/{voice['id']}/consent", data=data, files=files).json()["voice"]["state"] == "pendiente"


def test_voces_de_ejemplo_y_transcripcion(env):
    client, _, stt = env
    ids = [v["id"] for v in client.get("/api/voices").json()]
    assert "ejemplo-mujer" in ids
    clip = client.post("/api/clips", files={"file": ("a.wav", wav(), "audio/wav")}).json()
    stt.said = "texto dicho"
    done = wait_job(client, client.post("/api/jobs/transcribe", json={"clip_ids": [clip["id"]]}).json()["id"])
    assert done["result"]["texts"][clip["id"]] == "texto dicho"
    ejemplo = client.post("/api/jobs/tts", json={"blocks": ["Hola"], "voice": "ejemplo-mujer"}).json()
    assert wait_job(client, ejemplo["id"])["state"] == "terminado"


def test_entradas_invalidas(env):
    client, _, _ = env
    assert client.post("/api/clips", files={"file": ("a.wav", b"no es audio", "audio/wav")}).status_code == 400
    assert client.get("/api/outputs/../../etc/passwd").status_code == 404
    assert client.get("/api/outputs/" + "0" * 32 + ".wav").status_code == 404
    assert client.post("/api/jobs/tts", json={"blocks": [], "voice": "x"}).status_code == 422
    assert client.post("/api/jobs/tts", json={"blocks": ["a"], "voice": "no-existe"}).status_code == 404
    assert client.post("/api/voices", json={"name": "x", "gender": "q", "source": "abc", "clips": [{"id": "no"}]}).status_code in (400, 422)


def test_interface_language_selector_and_nonprofit_notice(env):
    client, _, _ = env
    page = client.get("/")
    assert "/i18n.js" in page.text and 'data-lang="en"' in page.text and "sin ánimo de lucro" in page.text
    script = client.get("/i18n.js")
    assert script.status_code == 200 and "javascript" in script.headers["content-type"]
    assert "A non-profit tool" in script.text


def test_favicon_does_not_404_and_transcription_accepts_catalan(env):
    client, services, stt = env
    assert client.get("/favicon.ico").status_code == 204
    clip = client.post("/api/clips", files={"file": ("a.wav", wav(), "audio/wav")}).json()
    heard = []
    stt.said = "Bon dia"
    stt.transcribe = lambda audio, *, language="es", check=None: heard.append(language) or "Bon dia"
    job = client.post("/api/jobs/transcribe", json={"clip_ids": [clip["id"]], "language": "ca"}).json()
    assert wait_job(client, job["id"])["state"] == "terminado" and heard and set(heard) == {"ca"}
    assert client.post("/api/jobs/transcribe", json={"clip_ids": [clip["id"]], "language": "fr"}).status_code == 422


def test_revocation_removes_every_output_even_after_history_rotation(env):
    client, services, stt = env
    services.jobs._keep = 1  # el historial olvida casi todo: la asociación voz → audio debe sobrevivir
    voice = make_voice(client)
    challenge = client.get("/api/consent/phrase", params={"holder": "Ana Pérez", "voice_id": voice["id"]}).json()
    stt.said = challenge["phrase"]
    files = {"document": ("firma.pdf", b"%PDF-firmado", "application/pdf"), "phrase_audio": ("f.wav", wav(), "audio/wav")}
    data = {"holder": "Ana Pérez", "scope": "Pruebas", "expires": (date.today() + timedelta(days=10)).isoformat(),
            "phrase": challenge["phrase"], "challenge_id": challenge["id"], "manual_reviewed": "true"}
    assert client.post(f"/api/voices/{voice['id']}/consent", data=data, files=files).json()["voice"]["state"] == "registrado"
    names = []
    for _ in range(3):
        job = client.post("/api/jobs/tts", json={"blocks": ["Hola"], "voice": voice["id"]}).json()
        done = wait_job(client, job["id"])
        assert done["state"] == "terminado", done
        names.append(done["result"]["file"])
    assert len(client.get("/api/history").json()) < 3  # el historial ya perdió trabajos
    assert all(client.get(f"/api/outputs/{n}").status_code == 200 for n in names)
    client.post(f"/api/voices/{voice['id']}/revoke")
    assert [client.get(f"/api/outputs/{n}").status_code for n in names] == [404, 404, 404]
    assert "_voces" not in "".join(p.name for p in services.outputs.glob("*.wav"))


def test_index_failure_does_not_leave_an_unregistered_wav(env, monkeypatch):
    client, services, stt = env
    voice = make_voice(client)
    challenge = client.get("/api/consent/phrase", params={"holder": "Ana Pérez", "voice_id": voice["id"]}).json()
    stt.said = challenge["phrase"]
    files = {"document": ("firma.pdf", b"%PDF-firmado", "application/pdf"), "phrase_audio": ("f.wav", wav(), "audio/wav")}
    data = {"holder": "Ana Pérez", "scope": "Pruebas", "expires": (date.today() + timedelta(days=10)).isoformat(),
            "phrase": challenge["phrase"], "challenge_id": challenge["id"], "manual_reviewed": "true"}
    assert client.post(f"/api/voices/{voice['id']}/consent", data=data, files=files).json()["voice"]["state"] == "registrado"
    from vozclone.web import app as web_app

    real_atomic = web_app.atomic_json

    def failing_atomic(path, data, *args, **kwargs):
        if str(path).endswith("_voces.json"):
            raise OSError("el registro no se puede escribir")
        return real_atomic(path, data, *args, **kwargs)

    monkeypatch.setattr(web_app, "atomic_json", failing_atomic)
    job = client.post("/api/jobs/tts", json={"blocks": ["Hola"], "voice": voice["id"]}).json()
    done = wait_job(client, job["id"])
    assert done["state"] == "error"
    assert not list(services.outputs.glob("*.wav"))  # no se publicó ningún audio sin asociar
    assert client.get(f"/api/outputs/{job['id']}.wav").status_code == 404
    assert client.post(f"/api/voices/{voice['id']}/revoke").status_code == 200


def test_fixed_catalan_voice_has_no_reference_audio_and_says_so(env):
    client, _, _ = env
    answer = client.get("/api/voices/catala-50/reference")
    assert answer.status_code == 404 and "no tiene audio de referencia" in answer.json()["detail"]
    assert client.get("/api/voices/ejemplo-mujer/reference").status_code == 200  # las demás siguen igual


def test_interface_keeps_project_language_and_pins_the_clip_of_a_conversion():
    from pathlib import Path

    html = (Path(__file__).resolve().parents[1] / "src/vozclone/web/static/index.html").read_text(encoding="utf-8")
    # Comprobado de verdad en Chrome (guardar proyecto catalán → español → reabrir; cambiar de archivo en plena
    # conversión; ficha de la voz catalana). Aquí solo se vigilan las piezas que lo hacen posible.
    assert "language:state.language," in html and "language:p.language||" in html
    assert "const clip=vcClip;" in html and "if(vcClip!==clip)return;" in html and "$('#vc-a').src=clip.localUrl" in html
    assert "v.usable&&v.engine!=='matxa'?`<audio" in html


def _registered_voice_with_outputs(client, stt, count=2):
    voice = make_voice(client)
    challenge = client.get("/api/consent/phrase", params={"holder": "Ana Pérez", "voice_id": voice["id"]}).json()
    stt.said = challenge["phrase"]
    files = {"document": ("firma.pdf", b"%PDF-firmado", "application/pdf"), "phrase_audio": ("f.wav", wav(), "audio/wav")}
    data = {"holder": "Ana Pérez", "scope": "Pruebas", "expires": (date.today() + timedelta(days=10)).isoformat(),
            "phrase": challenge["phrase"], "challenge_id": challenge["id"], "manual_reviewed": "true"}
    assert client.post(f"/api/voices/{voice['id']}/consent", data=data, files=files).json()["voice"]["state"] == "registrado"
    names = []
    for _ in range(count):
        done = wait_job(client, client.post("/api/jobs/tts", json={"blocks": ["Hola"], "voice": voice["id"]}).json()["id"])
        assert done["state"] == "terminado", done
        names.append(done["result"]["file"])
    return voice, names


def test_revocation_keeps_track_of_a_file_it_could_not_delete_until_a_retry_removes_it(env, monkeypatch):
    from pathlib import Path

    client, services, stt = env
    voice, names = _registered_voice_with_outputs(client, stt)
    stuck = services.outputs / names[0]
    real_unlink = Path.unlink

    def failing_unlink(self, *args, **kwargs):
        if self == stuck:
            raise PermissionError("Operation not permitted")  # el disco no deja borrar este archivo
        return real_unlink(self, *args, **kwargs)

    monkeypatch.setattr(Path, "unlink", failing_unlink)
    first = client.post(f"/api/voices/{voice['id']}/revoke")
    assert first.status_code == 500 and "vuelve a intentar" in first.json()["detail"]
    # Mientras no se pueda borrar, tampoco se sirve: la voz ya está revocada.
    assert client.get(f"/api/outputs/{names[0]}").status_code == 404
    assert client.get(f"/api/outputs/{names[1]}").status_code == 404
    monkeypatch.undo()
    assert stuck.exists()  # sigue en disco, pero con rastro para poder borrarlo
    retry = client.post(f"/api/voices/{voice['id']}/revoke")
    assert retry.status_code == 200
    assert not stuck.exists() and not list(services.outputs.glob("*.wav"))


def test_audit_failure_does_not_stop_the_revocation_cleanup_and_is_registered_on_retry(env, monkeypatch):
    client, services, stt = env
    voice, names = _registered_voice_with_outputs(client, stt)
    real_record = services.library.audit.record

    def failing_record(action, **kwargs):
        if action == "consent.revoked":
            raise OSError("disco lleno")
        return real_record(action, **kwargs)

    monkeypatch.setattr(services.library.audit, "record", failing_record)
    answer = client.post(f"/api/voices/{voice['id']}/revoke")
    assert answer.status_code == 500  # el fallo de la auditoría se comunica...
    reference = services.library.get(voice["id"]).reference_path
    assert not reference.exists()  # ...pero la referencia y los audios derivados YA se borraron
    assert [client.get(f"/api/outputs/{n}").status_code for n in names] == [404, 404]
    assert not list(services.outputs.glob("*.wav"))
    monkeypatch.undo()
    assert client.post(f"/api/voices/{voice['id']}/revoke").status_code == 200  # reintento: queda registrado
    import sqlite3

    events = sqlite3.connect(services.library.audit.path).execute(
        "SELECT action FROM events WHERE voice_id=?", (voice["id"],)).fetchall()
    assert ("consent.revoked",) in events
    assert "audit_pending" not in (services.library.get(voice["id"]).consent or {})


def _consent_form(client, stt, voice_id, document=b"%PDF-firmado"):
    challenge = client.get("/api/consent/phrase", params={"holder": "Ana Pérez", "voice_id": voice_id}).json()
    stt.said = challenge["phrase"]
    files = {"document": ("firma.pdf", document, "application/pdf"), "phrase_audio": ("f.wav", wav(), "audio/wav")}
    data = {"holder": "Ana Pérez", "scope": "Pruebas", "expires": (date.today() + timedelta(days=10)).isoformat(),
            "phrase": challenge["phrase"], "challenge_id": challenge["id"], "manual_reviewed": "true"}
    return client.post(f"/api/voices/{voice_id}/consent", data=data, files=files)


def test_unreadable_index_is_rebuilt_not_treated_as_empty(env, monkeypatch):
    from pathlib import Path

    client, services, stt = env
    voice, names = _registered_voice_with_outputs(client, stt)
    real_unlink = Path.unlink
    monkeypatch.setattr(Path, "unlink", lambda self, *a, **k: (_ for _ in ()).throw(PermissionError("no")) if self.suffix == ".wav" and self.parent == services.outputs else real_unlink(self, *a, **k))
    assert client.post(f"/api/voices/{voice['id']}/revoke").status_code == 500  # los WAV siguen en disco
    monkeypatch.undo()
    (services.outputs / "_voces.json").write_text("{esto no es json", encoding="utf-8")
    assert [client.get(f"/api/outputs/{n}").status_code for n in names] == [404, 404]  # no se sirve nada de una voz revocada
    index = __import__("json").loads((services.outputs / "_voces.json").read_text(encoding="utf-8"))
    assert sorted(index[voice["id"]]) == sorted(names)  # reconstruido desde la auditoría
    assert list(services.outputs.glob("_voces.json.danado-*"))  # el archivo dañado se conserva para revisarlo
    assert client.post(f"/api/voices/{voice['id']}/revoke").status_code == 200  # y el reintento ya puede borrarlos
    assert not list(services.outputs.glob("*.wav"))


def test_a_new_export_never_replaces_a_damaged_index_with_a_single_entry(env):
    client, services, stt = env
    voice, names = _registered_voice_with_outputs(client, stt)
    (services.outputs / "_voces.json").write_text("[]]", encoding="utf-8")
    done = wait_job(client, client.post("/api/jobs/tts", json={"blocks": ["Otra vez"], "voice": voice["id"]}).json()["id"])
    assert done["state"] == "terminado"
    index = __import__("json").loads((services.outputs / "_voces.json").read_text(encoding="utf-8"))
    assert set(index[voice["id"]]) == {*names, done["result"]["file"]}


def test_deleting_a_voice_can_be_retried_when_the_cleanup_failed(env, monkeypatch):
    from pathlib import Path

    client, services, stt = env
    voice, names = _registered_voice_with_outputs(client, stt)
    stuck = services.outputs / names[0]
    real_unlink = Path.unlink
    monkeypatch.setattr(Path, "unlink", lambda self, *a, **k: (_ for _ in ()).throw(PermissionError("no")) if self == stuck else real_unlink(self, *a, **k))
    assert client.delete(f"/api/voices/{voice['id']}").status_code == 500  # la ficha ya no existe, la limpieza falló
    assert client.get(f"/api/outputs/{names[0]}").status_code == 404
    monkeypatch.undo()
    assert client.delete(f"/api/voices/{voice['id']}").status_code == 200  # el reintento llega a la limpieza pendiente
    assert not stuck.exists()
    assert client.delete(f"/api/voices/{voice['id']}").status_code == 404  # y ya no queda nada que limpiar


def test_consent_is_not_enabled_when_its_audit_event_cannot_be_saved(env, monkeypatch):
    client, services, stt = env
    voice = make_voice(client)
    real_record = services.library.audit.record
    monkeypatch.setattr(services.library.audit, "record",
                        lambda action, **k: (_ for _ in ()).throw(OSError("disco lleno")) if action == "consent.registered" else real_record(action, **k))
    with pytest.raises(OSError):
        _consent_form(client, stt, voice["id"])
    state = next(v for v in client.get("/api/voices").json() if v["id"] == voice["id"])
    assert state["state"] == "pendiente" and not state["usable"]  # un error al registrar no deja la voz habilitada


def test_interrupted_consent_renewal_keeps_the_original_evidence_matching_its_hash(env, monkeypatch):
    import hashlib

    client, services, stt = env
    voice = make_voice(client)
    assert _consent_form(client, stt, voice["id"], document=b"%PDF-original").status_code == 200
    original = services.library.get(voice["id"]).consent
    base = services.library.get(voice["id"]).reference_path.parent / "consentimiento"
    monkeypatch.setattr(services.library, "_save", lambda v: (_ for _ in ()).throw(OSError("sin espacio")))
    with pytest.raises(OSError):
        _consent_form(client, stt, voice["id"], document=b"%PDF-NUEVO-distinto")
    monkeypatch.undo()
    current = services.library.get(voice["id"])
    assert current.state[0] == "registrado" and current.consent["document_sha256"] == original["document_sha256"]
    document = next((base / current.consent["evidence"]).glob("documento.*"))
    assert hashlib.sha256(document.read_bytes()).hexdigest() == current.consent["document_sha256"]
    assert [p.name for p in base.iterdir()] == [current.consent["evidence"]]  # la revisión fallida no deja restos


def test_voice_creation_counts_a_repeated_clip_once_and_survives_its_removal(env):
    client, services, _ = env
    clip = client.post("/api/clips", files={"file": ("a.wav", wav(8), "audio/wav")}).json()
    body = {"name": "Mi voz", "gender": "f", "source": "Mi propia voz", "transcript": "",
            "clips": [{"id": clip["id"], "trim": True}] * 40}  # 40 copias del mismo identificador
    created = client.post("/api/voices", json=body)
    assert created.status_code == 200, created.text
    assert 7.0 < created.json()["seconds"] < 9.0  # una sola copia (≈8 s), no 40 × 8 s
    gone = client.post("/api/voices", json={**body, "name": "Otra"})
    assert gone.status_code == 400 and "ya no está cargada" in gone.json()["detail"]  # el clip se consumió: error claro, no 500


def test_interface_keeps_editors_in_sync_and_reports_failed_saves():
    from pathlib import Path

    html = (Path(__file__).resolve().parents[1] / "src/vozclone/web/static/index.html").read_text(encoding="utf-8")
    # Verificado en Chrome; aquí se vigilan las piezas: guion completo sincronizado al cargar un proyecto,
    # bloques del estudio troceados, aviso real si el navegador rechaza el guardado, Escape sin diálogo
    # abierto inofensivo y liberación de la URL del audio ANTERIOR en voz a voz.
    assert "$('#full-editor').value=state.blocks.join(" in html and "document.activeElement!==$('#full-editor')" in html
    assert "state.blocks.filter(b=>b.trim()).flatMap(b=>splitText(b.trim()))" in html
    assert "return true}catch{" in html and "if(store())toast('Proyecto guardado" in html
    assert "e.key==='Escape'&&!$('#modal-back').classList.contains('hidden')" in html
    assert "const previous=vcClip;" in html and "URL.revokeObjectURL(previous.localUrl)" in html


def test_installed_package_finds_its_bundled_example_voices(tmp_path, monkeypatch):
    import vozclone.examples as examples

    packaged = tmp_path / "vozclone" / "voces_ejemplo"
    packaged.mkdir(parents=True)
    monkeypatch.setattr(examples, "_HERE", tmp_path / "vozclone")
    assert examples.examples_dir() == packaged  # con la carpeta dentro del paquete, se usa esa
    packaged.rmdir()
    assert examples.examples_dir().name == "voces_ejemplo"  # y si no, la del repositorio


def test_failed_index_rebuild_keeps_blocking_instead_of_looking_empty(env, monkeypatch):
    from pathlib import Path

    from vozclone.web import app as web_app

    client, services, stt = env
    voice, names = _registered_voice_with_outputs(client, stt)
    stuck = {services.outputs / n for n in names}
    real_unlink = Path.unlink
    monkeypatch.setattr(Path, "unlink", lambda self, *a, **k: (_ for _ in ()).throw(PermissionError("no")) if self in stuck else real_unlink(self, *a, **k))
    assert client.post(f"/api/voices/{voice['id']}/revoke").status_code == 500  # WAV revocados que siguen en disco
    monkeypatch.undo()
    (services.outputs / "_voces.json").write_text("{dañado", encoding="utf-8")
    real_atomic = web_app.atomic_json
    monkeypatch.setattr(web_app, "atomic_json", lambda path, data, *a, **k: (_ for _ in ()).throw(OSError("sin espacio")) if str(path).endswith("_voces.json") else real_atomic(path, data, *a, **k))
    # Con la reconstrucción fallando, TODAS las peticiones siguen bloqueadas, no solo la primera.
    assert [client.get(f"/api/outputs/{n}").status_code for n in names * 2] == [404] * (2 * len(names))
    assert (services.outputs / "_voces.json").exists()  # el archivo dañado no desaparece, así que no se confunde con «sin índice»


def test_deleting_a_voice_can_be_retried_when_only_partial_fragments_remain(env, monkeypatch):
    import shutil

    client, services, stt = env
    voice = make_voice(client)
    partial = services.outputs / "_partials" / "trabajo-interrumpido"
    partial.mkdir(parents=True)
    (partial / "progress.json").write_text(__import__("json").dumps({"context": __import__("json").dumps({"voice_id": voice["id"]})}), encoding="utf-8")
    (partial / "0.wav").write_bytes(b"fragmento")
    real_rmtree = shutil.rmtree
    monkeypatch.setattr(shutil, "rmtree", lambda p, *a, **k: (_ for _ in ()).throw(OSError("ocupado")) if str(p) == str(partial) else real_rmtree(p, *a, **k))
    assert client.delete(f"/api/voices/{voice['id']}").status_code == 500  # ficha borrada, fragmentos no
    monkeypatch.undo()
    assert partial.exists()
    assert client.delete(f"/api/voices/{voice['id']}").status_code == 200  # el reintento llega a limpiarlos
    assert not partial.exists()
    assert client.delete(f"/api/voices/{voice['id']}").status_code == 404


def test_repeated_clips_keep_their_first_position_in_the_reference(env, monkeypatch):
    client, services, _ = env
    a = client.post("/api/clips", files={"file": ("A.wav", wav(8), "audio/wav")}).json()["id"]
    b = client.post("/api/clips", files={"file": ("B.wav", wav(5), "audio/wav")}).json()["id"]
    seen = []
    real = web_app_module().build_reference
    monkeypatch.setattr(web_app_module(), "build_reference", lambda clips, **k: (seen.append(clips), real(clips, **k))[1])
    body = {"name": "Mi voz", "gender": "f", "source": "Mi propia voz", "transcript": "",
            "clips": [{"id": a, "trim": False}, {"id": b, "trim": True}, {"id": a, "trim": True}]}  # [A, B, A]
    assert client.post("/api/voices", json=body).status_code == 200
    # El orden decide qué grabación entra si la referencia se recorta por duración: A (8 s) va primero, con SU primera elección.
    assert [round(audio.duration) for audio, _ in seen[0]] == [8, 5]
    assert [trim for _, trim in seen[0]] == [False, True]


def web_app_module():
    from vozclone.web import app

    return app


def test_interface_estimate_splits_long_blocks_and_clears_a_stale_figure():
    from pathlib import Path

    html = (Path(__file__).resolve().parents[1] / "src/vozclone/web/static/index.html").read_text(encoding="utf-8")
    start = html.index("async function estimateJob()")
    function = html[start:html.index("function scheduleEstimate", start)]
    assert "flatMap(b=>splitText(b.trim()))" in function  # la estimación manda los mismos bloques que «Generar»
    assert "catch{$('#job-detail').textContent=''}" in function  # y si falla, no se queda una cifra antigua
