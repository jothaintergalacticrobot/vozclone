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


def test_export_fallback_never_deletes_a_file_it_did_not_create(tmp_path, monkeypatch):
    import builtins

    def no_links(src, dst, **kwargs):
        raise PermissionError("Operation not permitted")

    destination = tmp_path / "salida.wav"
    real_open = builtins.open

    def racing_open(path, mode="r", *args, **kwargs):
        if str(path) == str(destination) and mode == "xb":
            destination.write_bytes(b"AJENO")  # otro proceso lo crea justo antes de exportar
        return real_open(path, mode, *args, **kwargs)

    monkeypatch.setattr(os, "link", no_links)
    monkeypatch.setattr(builtins, "open", racing_open)
    audio = AudioBuffer((0.2 * np.sin(np.arange(24_000) / 7)).astype("float32"), 24_000)
    with pytest.raises(FileExistsError):
        export_audio(audio, destination)
    monkeypatch.undo()
    assert destination.read_bytes() == b"AJENO"


def test_voice_to_voice_text_is_split_into_blocks_the_api_accepts():
    import json
    import shutil
    import subprocess
    from pathlib import Path

    if shutil.which("node") is None:
        pytest.skip("Node.js no está instalado")
    html = (Path(__file__).resolve().parents[1] / "src/vozclone/web/static/index.html").read_text(encoding="utf-8")
    start = html.index("function splitText(")
    function = html[start:html.index("function setGender(", start)]
    sentence = "Esta es una frase de prueba de la transcripción. "
    texts = [sentence * 60, "palabra " * 600, "una sola frase sin punto " * 100, "corta."]
    script = function + "\nconst t = JSON.parse(process.argv[1]); console.log(JSON.stringify(t.map((x) => splitText(x))));"
    out = subprocess.run(["node", "-e", script, json.dumps(texts)], capture_output=True, text=True, check=True).stdout
    for original, blocks in zip(texts, json.loads(out)):
        assert blocks and all(0 < len(b) <= 2000 for b in blocks)
        assert " ".join(blocks).split() == original.split()  # no se pierde ni se inventa nada


def test_stalled_uploads_neither_hold_the_slots_forever_nor_block_control_requests():
    served = []

    async def inner(scope, receive, send):
        served.append(scope["path"])
        await send({"type": "http.response.start", "status": 200, "headers": []})
        await send({"type": "http.response.body", "body": b"ok"})

    middleware = RequestLimitsMiddleware(inner, upload_idle=0.3, upload_total=1.0, small_total=0.5, small_idle=0.3)

    async def stalled(path):
        never = asyncio.Event()
        sent = []

        async def receive():
            await never.wait()  # el cliente abre la conexión y deja el cuerpo pendiente

        async def send(message):
            sent.append(message)

        scope = {"type": "http", "method": "POST", "path": path, "headers": [(b"content-length", b"1000")]}
        await middleware(scope, receive, send)
        return sent

    async def quick(path):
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
        stuck = [asyncio.create_task(stalled("/api/clips")) for _ in range(2)]
        await asyncio.sleep(0.05)
        # Con las dos plazas de subida ocupadas, revocar, cancelar y descargar modelos responden al momento.
        for path in ("/api/voices/x/revoke", "/api/jobs/y/cancel", "/api/engines/unload"):
            sent = await asyncio.wait_for(quick(path), timeout=0.2)
            assert sent[0]["status"] == 200
        results = await asyncio.gather(*stuck)
        # Las subidas paradas terminan con 408 en vez de retener la plaza indefinidamente.
        assert all(r[0]["status"] == 408 for r in results)
        again = await asyncio.wait_for(quick("/api/clips"), timeout=0.5)  # y las plazas quedaron libres
        assert again[0]["status"] == 200
        small = await asyncio.wait_for(stalled("/api/voices/x/revoke"), timeout=2)
        assert small[0]["status"] == 408  # un cuerpo pequeño parado tampoco se queda esperando

    asyncio.run(scenario())


def test_empty_text_is_not_turned_into_a_full_stop():
    from vozclone.script import close_sentence

    assert close_sentence("") == "" and close_sentence("   ") == "" and close_sentence(" , ; ") == ""
    assert close_sentence("Hola,") == "Hola."


def test_voice_to_voice_cli_stops_before_loading_the_engine_when_no_speech_is_detected(tmp_path, monkeypatch):
    import soundfile as sf

    from vozclone import cli

    source = tmp_path / "silencio.wav"
    sf.write(source, np.zeros(16_000, dtype="float32"), 16_000)
    monkeypatch.setattr("vozclone.engines.whisper.WhisperTranscriber.transcribe", lambda self, audio, language="es": "  ")
    monkeypatch.setattr("vozclone.engines.whisper.WhisperTranscriber.__init__", lambda self, *a, **k: None)
    monkeypatch.setattr(cli, "build_engine", lambda *a, **k: pytest.fail("no debe cargar el motor sin texto"))
    with pytest.raises(SystemExit, match="No se detectó habla"):
        cli.main(["vc", "--entrada", str(source), "--salida", str(tmp_path / "salida.wav"), "--voz", "catala-50"])
    with pytest.raises(SystemExit, match="No se detectó habla"):
        cli.main(["vc", "--entrada", str(source), "--salida", str(tmp_path / "salida.wav"), "--voz", "catala-50", "--texto", "   "])


def test_current_directory_is_not_a_valid_reference(tmp_path):
    from pathlib import Path

    from vozclone.voices import ConsentError, VoiceLibrary

    library = VoiceLibrary(tmp_path)  # incluye la voz fija catala-50, que no tiene archivo de referencia
    for bogus in (Path("."), Path(""), tmp_path):
        with pytest.raises(ConsentError):
            library.id_for_reference(bogus)


def test_text_chunks_never_exceed_their_limit_even_with_punctuation_at_the_edge():
    from vozclone.pipeline import text_chunks

    for position in (348, 349, 350, 351, 352):
        text = "a" * position + "." + "b" * 40
        pieces = text_chunks(text, 350)
        assert all(0 < len(p) <= 350 for p in pieces), (position, [len(p) for p in pieces])
        assert "".join(pieces).replace(" ", "") == text
    spaced = ("palabra " * 80).strip()
    assert all(len(p) <= 350 for p in text_chunks(spaced, 350))
