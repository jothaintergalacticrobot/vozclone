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
