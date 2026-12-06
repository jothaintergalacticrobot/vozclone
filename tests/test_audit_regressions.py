# SPDX-License-Identifier: GPL-3.0-only
"""Regression scenarios from the December 2026 audit."""

import io
import json
import threading
import time
from datetime import date, timedelta

import numpy as np
import pytest
import soundfile as sf
from fastapi.testclient import TestClient

from vozclone.audio import AudioBuffer, load_audio, export_audio
from vozclone.audio.load import read_audio
from vozclone.audio.peak import true_peak
from vozclone.audio.post import limit
from vozclone.jobs import JobQueue, QueueFull
from vozclone.voices import VoiceLibrary, ConsentError, phrase_matches
from vozclone.ingest import build_reference
from vozclone.web.app import create_app, build_services


def audio(seconds=2):
    t = np.arange(int(seconds * 24_000)) / 24_000
    return AudioBuffer((0.2 * np.sin(2 * np.pi * 220 * t)).astype("float32"), 24_000)


def draft(lib):
    return lib.create_draft(name="Audit", gender="f", language="es", note="", source="test",
                            reference=audio(), transcript="")


def register(lib, voice, **overrides):
    challenge = lib.issue_challenge(voice.id, "Ana")
    data = dict(holder="Ana", scope="test", expires=date.today() + timedelta(days=1), document=b"test",
                document_name="test.txt", phrase=challenge["phrase"], phrase_audio=audio(),
                phrase_heard=challenge["phrase"], challenge_id=challenge["id"], manual_reviewed=True)
    data.update(overrides)
    return lib.register_consent(voice.id, **data), data


def test_empty_phrase_never_matches():
    assert phrase_matches("", "") == (False, 0.0)
    assert not phrase_matches("  ", " ")[0]


def test_manual_consent_works_without_speaker_model(tmp_path):
    lib = VoiceLibrary(tmp_path)
    voice, _ = register(lib, draft(lib))
    assert voice.usable and voice.state[0] == "registrado"
    assert voice.consent["review_method"] == "manual"
    assert "speaker_match" not in voice.consent


def test_old_automatic_record_is_not_silently_marked_manually_reviewed(tmp_path):
    lib = VoiceLibrary(tmp_path)
    voice, _ = register(lib, draft(lib))
    voice.consent.pop("manual_reviewed")
    voice.consent.pop("review_method")
    voice.consent.update(status="verificado", speaker_match=True)
    lib._save(voice)
    assert not lib.get(voice.id).usable
    assert "revisión manual" in lib.get(voice.id).state[1]


@pytest.mark.parametrize("reviewed", [False, None, "true", 1])
def test_consent_requires_explicit_manual_review(tmp_path, reviewed):
    lib = VoiceLibrary(tmp_path)
    voice = draft(lib)
    with pytest.raises(ValueError, match="Revisa el permiso"):
        register(lib, voice, manual_reviewed=reviewed)
    assert not lib.get(voice.id).usable


def test_challenge_is_bound_single_use_and_persistent(tmp_path):
    lib = VoiceLibrary(tmp_path)
    voice = draft(lib)
    verified, data = register(lib, voice)
    assert verified.usable
    with pytest.raises(ConsentError):
        lib.register_consent(voice.id, **data)
    challenge = lib.issue_challenge(voice.id, "Ana")
    data.update(challenge_id=challenge["id"], phrase=challenge["phrase"], phrase_heard=challenge["phrase"], holder="Bea")
    with pytest.raises(ConsentError):
        VoiceLibrary(tmp_path).register_consent(voice.id, **data)
    data["holder"] = "Ana"
    other = draft(lib)
    with pytest.raises(ConsentError):
        lib.register_consent(other.id, **data)
    path = voice.reference_path.parent / "challenge.json"
    value = json.loads(path.read_text())
    value["expires_at"] = time.time() - 1
    path.write_text(json.dumps(value))
    with pytest.raises(ConsentError):
        lib.register_consent(voice.id, **data)


def test_revoke_erases_audio_but_preserves_tombstone(tmp_path):
    lib = VoiceLibrary(tmp_path)
    voice, _ = register(lib, draft(lib))
    lib.revoke(voice.id)
    assert not voice.reference_path.exists()
    assert not (voice.reference_path.parent / "consentimiento").exists()
    assert lib.get(voice.id).state[0] == "revocado"
    assert lib.get(voice.id).consent["document_sha256"]
    with pytest.raises(ConsentError):
        lib.issue_challenge(voice.id, "Ana")


def test_corrupt_neighbor_does_not_break_other_voices(tmp_path):
    lib = VoiceLibrary(tmp_path)
    voice = draft(lib)
    folder = tmp_path / "broken"
    folder.mkdir()
    (folder / "meta.json").write_text("{")
    assert lib.get(voice.id).id == voice.id
    assert [v.id for v in lib.list() if not v.builtin] == [voice.id]
    assert "broken" in lib.read_errors


def test_queue_more_than_200_pending_does_not_evict_active_jobs():
    gate = threading.Event()
    q = JobQueue(max_pending=256)
    try:
        first = q.submit("test", "first", lambda j: gate.wait(5) and {})
        jobs = [q.submit("test", str(i), lambda j: {}) for i in range(205)]
        gate.set()
        q._queue.join()
        assert first.state == "terminado"
        assert all(j.state == "terminado" for j in jobs)
        assert q._worker.is_alive()
        assert len(q._jobs) <= 100
    finally:
        gate.set()
        q.close()


def test_full_queue_rejects_without_losing_accepted_job():
    gate = threading.Event()
    q = JobQueue(max_pending=1)
    try:
        first = q.submit("test", "first", lambda j: gate.wait(5) and {})
        with pytest.raises(QueueFull):
            q.submit("test", "extra", lambda j: {})
        gate.set()
        q._queue.join()
        assert first.state == "terminado"
    finally:
        gate.set()
        q.close()


def test_history_write_failure_does_not_kill_worker_and_can_recover(tmp_path):
    path = tmp_path / "history.json"
    path.mkdir()
    q = JobQueue(path)
    try:
        first = q.submit("test", "first", lambda j: {})
        q._queue.join()
        assert first.state == "terminado" and q.persistence_error
        path.rmdir()
        second = q.submit("test", "second", lambda j: {})
        q._queue.join()
        assert second.state == "terminado" and q.persistence_error is None
        assert len(json.loads(path.read_text())) == 2
    finally:
        q.close()


def test_decode_rejects_duration_before_reading_samples(monkeypatch):
    stream = io.BytesIO()
    sf.write(stream, audio().samples, 24_000, format="WAV")
    stream.seek(0)
    def forbidden(*args, **kwargs):
        raise AssertionError("must inspect before allocating")
    monkeypatch.setattr(sf.SoundFile, "read", forbidden)
    with pytest.raises(ValueError, match="límite"):
        read_audio(stream, limit_seconds=1)


def test_ingest_rejects_silence_and_trims_long_recording():
    with pytest.raises(ValueError, match="señal audible"):
        build_reference([(AudioBuffer(np.zeros(72_000, dtype="float32"), 24_000), True)])
    reference, warnings = build_reference([(audio(30), True)])
    assert reference.duration == pytest.approx(29)
    assert warnings


def test_limiter_and_export_control_inter_sample_peaks(tmp_path):
    t = np.arange(48_000) / 24_000
    signal = AudioBuffer(np.sin(2 * np.pi * 6000 * t + np.pi / 4).astype("float32"), 24_000)
    out = limit(signal, ceiling_db=-1.5)
    assert true_peak(out.samples, out.sample_rate) <= 10 ** (-1.5 / 20) * 1.001
    saved = load_audio(export_audio(signal, tmp_path / "out.wav"))
    assert true_peak(saved.samples, saved.sample_rate) <= 10 ** (-1 / 20) * 1.001


def test_revoking_running_generation_prevents_export(tmp_path):
    entered, release = threading.Event(), threading.Event()
    class Engine:
        def set_voice(self, reference):
            pass
        def synthesize(self, text, *, seed, check=None):
            entered.set()
            release.wait(5)
            return audio()
    svc = build_services(tmp_path / "voices", tmp_path / "outputs", None,
                         tts_factory=lambda _: Engine(), stt_factory=lambda: None)
    svc.engines._idle = 0
    client = TestClient(create_app(svc), base_url="http://127.0.0.1:8765")
    voice, _ = register(svc.library, draft(svc.library))
    try:
        response = client.post("/api/jobs/tts", json={"voice": voice.id, "blocks": ["Hola"]})
        assert response.status_code == 200
        assert entered.wait(3)
        assert client.post(f"/api/voices/{voice.id}/revoke").status_code == 200
        release.set()
        svc.jobs._queue.join()
        job = svc.jobs.get(response.json()["id"])
        assert job.state in ("cancelado", "error")
        assert not list(svc.outputs.glob("*.wav"))
        assert svc.engines.loaded["tts"] is None
    finally:
        release.set()
        svc.jobs.close()


def test_cli_rejects_unregistered_reference_before_loading_model(tmp_path):
    from vozclone.cli import main
    with pytest.raises(ConsentError, match="no pertenece"):
        main(["tts", "--texto", "Hola", "--ref", str(tmp_path / "x.wav"),
              "--salida", str(tmp_path / "out.wav"), "--datos", str(tmp_path / "voices")])


def test_cross_port_writes_and_large_text_are_rejected(tmp_path):
    svc = build_services(tmp_path / "voices", tmp_path / "out", None,
                         tts_factory=lambda _: None, stt_factory=lambda: None)
    try:
        c = TestClient(create_app(svc), base_url="http://127.0.0.1:8765")
        assert c.post("/api/engines/unload", headers={"origin": "http://127.0.0.1:9999"}).status_code == 403
        assert c.post("/api/engines/unload", headers={"origin": "http://127.0.0.1:8765"}).status_code == 200
        assert c.post("/api/jobs/tts", json={"voice": "x", "blocks": ["a" * 2001]}).status_code == 422
        assert c.post("/api/jobs/tts", json={"voice": "x", "blocks": ["a" * 2000] * 7}).status_code == 422
    finally:
        svc.jobs.close()


def test_checkpoint_resume_does_not_regenerate_finished_segments(tmp_path):
    from vozclone.pipeline import render_script
    from vozclone.jobs import Cancelled
    calls = []
    class Engine:
        def synthesize(self, text, *, seed, check=None):
            calls.append(text)
            if text == "Segundo.":
                raise Cancelled
            return audio()
    options = dict(seed=1, check=lambda: None, progress=lambda f, d: None,
                   checkpoint_dir=tmp_path / "partials")
    with pytest.raises(Cancelled):
        render_script(Engine(), ["Primero", "Segundo"], [], **options)
    assert len(list((tmp_path / "partials").glob("*.wav"))) == 1
    class Resume:
        def synthesize(self, text, *, seed, check=None):
            calls.append(text)
            return audio()
    rendered, _ = render_script(Resume(), ["Primero", "Segundo"], [], **options)
    assert calls.count("Primero.") == 1
    assert calls.count("Segundo.") == 2
    assert rendered.duration == pytest.approx(4.35)


def test_durable_job_survives_restart_and_can_resume(tmp_path):
    from vozclone.jobs import Cancelled
    path = tmp_path / "history.json"
    q = JobQueue(path)
    def interrupted(job):
        raise Cancelled
    original = q.submit("test", "resume me", interrupted, request={"text": "hello"})
    q._queue.join()
    q.close()
    recovered = JobQueue(path)
    try:
        recovered.register_handler("test", lambda job, payload: {"text": payload["text"]})
        assert recovered.get(original.id).public()["resumable"]
        job = recovered.resume(original.id)
        recovered._queue.join()
        assert job.id == original.id and job.state == "terminado"
        assert job.result == {"text": "hello"}
    finally:
        recovered.close()


def test_chunked_oversize_body_is_rejected_before_parsing(tmp_path):
    svc = build_services(tmp_path / "voices", tmp_path / "out", None,
                         tts_factory=lambda _: None, stt_factory=lambda: None)
    try:
        client = TestClient(create_app(svc), base_url="http://127.0.0.1:8765")
        response = client.post("/api/jobs/tts", content=iter([b"x" * (600 * 1024)] * 2),
                               headers={"Content-Type": "application/json"})
        assert response.status_code == 413
    finally:
        svc.jobs.close()


def test_pocket_cancellation_reaches_model_before_first_chunk():
    from vozclone.engines.pocket import PocketEngine
    from vozclone.jobs import Cancelled
    import torch
    stopped = threading.Event()
    class Model:
        sample_rate = 24_000
        def generate_audio_stream(self, voice, text, *, stop):
            if stop.wait(2):
                stopped.set()
                return
            yield torch.zeros(24_000)
    engine = PocketEngine.__new__(PocketEngine)
    engine._voice, engine._model = {}, Model()
    started = time.monotonic()
    def check():
        if time.monotonic() - started > 0.1:
            raise Cancelled
    with pytest.raises(Cancelled):
        engine.synthesize("test", seed=1, check=check)
    assert stopped.is_set()
    assert time.monotonic() - started < 1


def test_original_and_canonical_specifications_match():
    from pathlib import Path
    root = Path(__file__).resolve().parents[1]
    if not (root / "PROMPT.md").exists():
        pytest.skip("internal specification is not part of the public release")
    assert (root / "PROMPT.md").read_bytes() == (root / "prompt-clonacion-voz.md").read_bytes()


def test_linux_lock_has_no_cuda_runtime():
    from pathlib import Path
    import tomllib
    root = Path(__file__).resolve().parents[1]
    lock = tomllib.loads((root / "uv.lock").read_text())
    names = {package["name"] for package in lock["package"]}
    assert not any(name.startswith(("nvidia-", "cuda-")) for name in names)
    assert "triton" not in names
    assert any(p["name"] == "torch" and "+cpu" in p["version"] for p in lock["package"])


def test_audit_survives_history_clear_and_voice_deletion(tmp_path):
    import sqlite3
    lib = VoiceLibrary(tmp_path / "voices")
    voice, _ = register(lib, draft(lib))
    lib.revoke(voice.id)
    lib.delete(voice.id)
    with sqlite3.connect(lib.audit.path) as db:
        events = [row[0] for row in db.execute("SELECT action FROM events WHERE voice_id=? ORDER BY id", (voice.id,))]
    assert events == ["voice.draft", "consent.registered", "consent.revoked", "voice.deleted"]


def test_two_library_instances_share_export_revocation_lock(tmp_path):
    lib = VoiceLibrary(tmp_path)
    voice, _ = register(lib, draft(lib))
    other = VoiceLibrary(tmp_path)
    entered, done = threading.Event(), threading.Event()
    def revoke():
        entered.set()
        other.revoke(voice.id)
        done.set()
    with lib.export_guard(voice.id):
        worker = threading.Thread(target=revoke)
        worker.start()
        assert entered.wait(1)
        assert not done.wait(0.05)
    worker.join(2)
    assert done.is_set()
    with pytest.raises(ConsentError):
        with lib.export_guard(voice.id):
            pytest.fail("must not export after revocation")


def test_missing_resource_module_does_not_prevent_cli_help(monkeypatch, capsys):
    import sys
    import importlib
    import vozclone.cli as cli
    monkeypatch.setitem(sys.modules, "resource", None)
    importlib.reload(cli)
    assert cli.peak_ram_gb() == 0
    with pytest.raises(SystemExit) as result:
        cli.main(["--help"])
    assert result.value.code == 0
    assert "texto a voz" in capsys.readouterr().out


def test_dictionary_does_not_recursively_expand_replacements():
    from vozclone.script import apply_dictionary
    assert apply_dictionary("a", [("a", "a a")] * 500) == "a a"
    assert apply_dictionary("a", [("a", "b"), ("b", "c")]) == "b"


def test_trailing_pauses_cannot_exceed_duration_budget():
    from vozclone.pipeline import render_script
    class Engine:
        def synthesize(self, text, *, seed, check=None):
            return audio()
    with pytest.raises(ValueError, match="incluidas las pausas"):
        render_script(Engine(), ["Hola" + " [pausa 5s]" * 61], [], seed=1,
                      check=lambda: None, progress=lambda f, d: None)


def test_transcription_windows_and_upload_survive_restart(tmp_path):
    from vozclone.jobs import Cancelled
    class Stop:
        count = 0
        def transcribe(self, audio, *, language="es", check=None):
            self.count += 1
            if self.count == 2:
                raise Cancelled
            return "first window"
    stt = Stop()
    paths = (tmp_path / "voices", tmp_path / "outputs")
    services = build_services(*paths, None, tts_factory=lambda _: None, stt_factory=lambda: stt)
    services.engines._idle = 0
    stream = io.BytesIO()
    sf.write(stream, audio(45).samples, 24_000, format="WAV")
    client = TestClient(create_app(services), base_url="http://127.0.0.1:8765")
    uploaded = client.post("/api/clips", files={"file": ("speech.wav", stream.getvalue())}).json()
    response = client.post("/api/jobs/transcribe", json={"clip_ids": [uploaded["id"]]})
    job_id = response.json()["id"]
    services.jobs._queue.join()
    assert services.jobs.get(job_id).state == "cancelado"
    services.jobs.close()
    services.engines.close()
    class Resume:
        count = 0
        def transcribe(self, audio, *, language="es", check=None):
            self.count += 1
            return "next window"
    stt = Resume()
    recovered = build_services(*paths, None, tts_factory=lambda _: None, stt_factory=lambda: stt)
    recovered.engines._idle = 0
    try:
        client = TestClient(create_app(recovered), base_url="http://127.0.0.1:8765")
        assert client.post(f"/api/jobs/{job_id}/resume").status_code == 200
        recovered.jobs._queue.join()
        job = recovered.jobs.get(job_id)
        assert job.state == "terminado"
        assert stt.count == 2  # 20 s checkpoint reused; only remaining 20 s + 5 s run
        assert job.result["texts"][uploaded["id"]] == "first window next window next window"
    finally:
        recovered.jobs.close()
        recovered.engines.close()


def test_castilian_transitive_weights_are_pinned(tmp_path, monkeypatch):
    import vozclone.engines.pocket as pocket
    source = tmp_path / "remote.yaml"
    source.write_text(f"weights_path: hf://{pocket.CASTILIAN_REPO}/model.safetensors@main\n")
    received = []
    def download(repo, filename, *, revision):
        assert revision == pocket.CASTILIAN_REVISION
        return str(source)
    class Loader:
        @staticmethod
        def load_model(*, config):
            received.append(config.read_text())
            return object()
    monkeypatch.setattr(pocket, "hf_hub_download", download)
    monkeypatch.setattr(pocket, "TTSModel", Loader)
    pocket.PocketEngine("castellano")
    assert "@main" not in received[0]
    assert f"@{pocket.CASTILIAN_REVISION}" in received[0]


def test_export_cannot_overwrite_file_created_during_encoding(tmp_path, monkeypatch):
    import vozclone.audio.export as writer
    target = tmp_path / "race.wav"
    encode = writer.sf.write
    def competing_writer(*args, **kwargs):
        encode(*args, **kwargs)
        target.write_bytes(b"other writer's output")
    monkeypatch.setattr(writer.sf, "write", competing_writer)
    with pytest.raises(FileExistsError):
        writer.export_audio(audio(), target)
    assert target.read_bytes() == b"other writer's output"
    assert list(tmp_path.iterdir()) == [target]


def test_failed_durable_admission_does_not_run_or_leave_ghost_job(tmp_path):
    from vozclone.jobs import PersistenceError
    q = JobQueue(tmp_path / "history.json")
    q._state_path.mkdir()
    executed = threading.Event()
    try:
        with pytest.raises(PersistenceError):
            q.submit("test", "disk failure", lambda j: executed.set(), request={"text": "hello"})
        assert not executed.is_set()
        assert not q._jobs and not q._fns and q._queue.empty()
        assert q.persistence_error and q._worker.is_alive()
        q._state_path.rmdir()
        job = q.submit("test", "recovery", lambda j: {"ok": True}, request={"text": "hello"})
        q._queue.join()
        assert job.state == "terminado"
    finally:
        q.close()


def test_failed_resume_preserves_original_terminal_job(tmp_path, monkeypatch):
    from vozclone.jobs import Cancelled, PersistenceError
    q = JobQueue(tmp_path / "history.json")
    try:
        def cancelled(job):
            raise Cancelled
        q.register_handler("test", lambda job, payload: {})
        job = q.submit("test", "retry", cancelled, request={"text": "hello"})
        q._queue.join()
        before = job.public()
        monkeypatch.setattr(q, "_persist_state", lambda: False)
        with pytest.raises(PersistenceError):
            q.resume(job.id)
        assert job.public() == before
        assert job.id not in q._fns and q._queue.empty()
    finally:
        q.close()
