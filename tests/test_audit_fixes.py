# SPDX-License-Identifier: GPL-3.0-only
"""Regresiones de la auditoría de 2026-12-06 (límites, limpieza, puntuación, exportación)."""

import asyncio
import os
import re
import time

import numpy as np
import pytest

from vozclone.audio import AudioBuffer, export_audio
from vozclone.audio.windows import windows
from vozclone.pipeline import text_chunks
from vozclone.script import close_sentence, parse_block
from vozclone.web.app import OUTPUT_NAME, build_services
from vozclone.web.limits import RequestLimitsMiddleware


def test_pause_after_comma_has_no_double_punctuation():
    segments, _ = parse_block("Hola, [pausa 1s] mundo.", [])
    texts = [s.text for s in segments if s.kind == "text"]
    assert texts == ["Hola.", "mundo."]
    assert close_sentence("Primero:") == "Primero."
    assert close_sentence("¿Qué tal?") == "¿Qué tal?" and close_sentence("Dijo «sí»") == "Dijo «sí»"


def test_long_text_is_cut_at_sentence_boundaries():
    sentence = "Esta es una frase de prueba bastante larga para el motor. "
    text = (sentence * 12).strip()
    chunks = text_chunks(text, 350)
    assert len(chunks) > 1 and all(len(c) <= 350 for c in chunks)
    assert all(c.endswith(".") for c in chunks)
    assert " ".join(chunks) == text
    assert text_chunks("palabra " * 100, 50)  # sin puntuación: cae al espacio y no se queda en bucle


def test_transcription_windows_cut_in_silence_and_cover_everything():
    rate = 16_000
    t = np.arange(50 * rate) / rate
    audio = (0.3 * np.sin(2 * np.pi * 220 * t)).astype("float32")
    audio[int(18.5 * rate):int(19.0 * rate)] = 0  # hueco dentro de la zona de búsqueda de la primera ventana
    spans = windows(audio, rate)
    assert spans[0][0] == 0 and spans[-1][1] == len(audio)
    assert all(a[1] == b[0] for a, b in zip(spans, spans[1:]))
    assert int(18.5 * rate) <= spans[0][1] <= int(19.0 * rate)
    assert windows(audio[:rate], rate) == [(0, rate)]


def test_output_name_rejects_trailing_newline():
    good = "a" * 32 + ".wav"
    assert OUTPUT_NAME.fullmatch(good) and not OUTPUT_NAME.fullmatch(good + "\n")


def test_export_falls_back_when_hard_links_are_unavailable(tmp_path, monkeypatch):
    def no_links(src, dst, **kwargs):
        raise PermissionError("Operation not permitted")

    monkeypatch.setattr(os, "link", no_links)
    audio = AudioBuffer((0.2 * np.sin(np.arange(24_000) / 7)).astype("float32"), 24_000)
    path = export_audio(audio, tmp_path / "salida.wav")
    assert path.is_file() and path.stat().st_size > 1000
    with pytest.raises(FileExistsError):
        export_audio(audio, tmp_path / "salida.wav")  # sigue sin sobrescribir


def test_abandoned_uploads_and_old_partials_are_cleaned_at_start(tmp_path):
    uploads = tmp_path / "voices" / "_uploads"
    partials = tmp_path / "salidas" / "_partials"
    uploads.mkdir(parents=True)
    partials.mkdir(parents=True)
    old = time.time() - 3 * 86_400
    (uploads / ("a" * 16 + ".wav")).write_bytes(b"RIFF")
    (uploads / ("a" * 16 + ".json")).write_text('{"name": "x", "samples_bytes": 10}')
    (uploads / ("b" * 16 + ".wav")).write_bytes(b"RIFF")  # huérfano, sin metadatos
    for path in (uploads / ("a" * 16 + ".wav"), uploads / ("a" * 16 + ".json")):
        os.utime(path, (old, old))
    fresh, stale = partials / "reciente", partials / "viejo"
    fresh.mkdir()
    stale.mkdir()
    os.utime(stale, (time.time() - 10 * 86_400,) * 2)
    services = build_services(tmp_path / "voices", tmp_path / "salidas", None, tts_factory=lambda m: None, stt_factory=lambda: None)
    assert services.clips == {}
    assert not list(uploads.glob("*"))
    assert fresh.exists() and not stale.exists()


def test_slow_uploads_do_not_block_revocation_requests():
    gate = asyncio.Event()
    served = []

    async def inner(scope, receive, send):
        await receive()
        served.append(scope["path"])
        if scope["path"].startswith("/slow"):
            await gate.wait()
        await send({"type": "http.response.start", "status": 200, "headers": []})
        await send({"type": "http.response.body", "body": b"ok"})

    middleware = RequestLimitsMiddleware(inner)

    async def call(path):
        messages = iter([{"type": "http.request", "body": b"{}", "more_body": False}])

        async def receive():
            return next(messages)

        sent = []

        async def send(message):
            sent.append(message)

        scope = {"type": "http", "method": "POST", "path": path, "headers": [(b"content-length", b"2")]}
        await middleware(scope, receive, send)
        return sent

    async def scenario():
        slow = [asyncio.create_task(call(f"/slow{i}")) for i in range(2)]
        await asyncio.sleep(0.05)
        revoke = await asyncio.wait_for(call("/api/voices/x/revoke"), timeout=1)  # no debe esperar al cupo
        gate.set()
        await asyncio.gather(*slow)
        return revoke

    revoke = asyncio.run(scenario())
    assert revoke[0]["status"] == 200 and "/api/voices/x/revoke" in served
    assert re.fullmatch(r"[0-9a-f]{32}\.wav", "a" * 32 + ".wav")
