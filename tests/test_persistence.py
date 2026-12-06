# SPDX-License-Identifier: GPL-3.0-only
"""Persistencia y recuperación: muestras dañadas, borrado del historial, reanudaciones y doble servidor."""
import json
import os
import time

import numpy as np
import pytest
import soundfile as sf

from vozclone.jobs import JobQueue
from vozclone.storage import InstanceInUse, exclusive_instance
from vozclone.web.app import build_services


def wait(queue, job_id):
    for _ in range(200):
        job = queue.get(job_id)
        if job and job.state in ("terminado", "error", "cancelado"):
            return job
        time.sleep(0.02)
    raise AssertionError("el trabajo no terminó")


def test_one_damaged_stored_sample_does_not_stop_the_whole_app(tmp_path):
    uploads = tmp_path / "voices" / "_uploads"
    uploads.mkdir(parents=True)
    for stem, meta in (("0123456789abcdef", ["no", "es", "un", "objeto"]), ("fedcba9876543210", {"name": "ok.wav", "samples_bytes": 100})):
        sf.write(uploads / f"{stem}.wav", np.zeros(100, dtype="float32"), 16_000)
        (uploads / f"{stem}.json").write_text(json.dumps(meta), encoding="utf-8")
    services = build_services(tmp_path / "voices", tmp_path / "salidas", None, tts_factory=lambda m: None, stt_factory=lambda: None)
    assert set(services.clips) == {"fedcba9876543210"}  # la dañada se descarta, la buena se recupera
    services.jobs.close()


def test_clearing_history_reports_failure_and_changes_nothing(tmp_path, monkeypatch):
    from vozclone import jobs as jobs_module

    queue = JobQueue(tmp_path / "historial.json")
    wait(queue, queue.submit("síntesis", "uno", lambda job: {"file": "a.wav"}, {"voice_id": "v"}).id)
    time.sleep(0.1)
    assert len(queue.history()) == 1
    real = jobs_module.atomic_json
    monkeypatch.setattr(jobs_module, "atomic_json", lambda *a, **k: (_ for _ in ()).throw(OSError("disco de solo lectura")))
    with pytest.raises(OSError):
        queue.clear_history()
    monkeypatch.setattr(jobs_module, "atomic_json", real)
    assert len(queue.history()) == 1  # el fallo no hace creer que se borró
    queue.close()
    assert len(JobQueue(tmp_path / "historial.json").history()) == 1  # y tras reiniciar sigue ahí, como se le dijo al usuario


def test_scripts_and_recognised_text_are_not_kept_after_the_job_or_after_clearing(tmp_path):
    queue = JobQueue(tmp_path / "historial.json")
    secret = "texto confidencial del guion"
    done = wait(queue, queue.submit("síntesis", "uno", lambda job: {"file": "a.wav"}, {"voice_id": "v"}, request={"blocks": [secret]}).id)
    spoken = wait(queue, queue.submit("transcripción", "dos", lambda job: {"texts": {"x": "lo que se dijo en el audio"}},
                                      {}, request={"clip_ids": ["x"]}).id)
    time.sleep(0.1)
    on_disk = (tmp_path / "trabajos.json").read_text(encoding="utf-8") + (tmp_path / "historial.json").read_text(encoding="utf-8")
    assert secret not in on_disk and "lo que se dijo" not in on_disk  # ni siquiera antes de borrar el historial
    assert spoken.result["texts"]["x"] and done.result["file"] == "a.wav"  # pero la interfaz sí recibe el resultado
    failing = wait(queue, queue.submit("síntesis", "tres", lambda job: 1 / 0, {"voice_id": "v"}, request={"blocks": [secret]}).id)
    assert failing.state == "error" and secret in (tmp_path / "trabajos.json").read_text(encoding="utf-8")  # reanudable: se guarda
    queue.clear_history()
    assert secret not in (tmp_path / "trabajos.json").read_text(encoding="utf-8")  # borrar el historial lo elimina
    assert queue.history() == []
    queue.close()


def test_interrupted_transcription_whose_sample_was_cleaned_is_no_longer_offered_for_resume(tmp_path):
    paths = (tmp_path / "voices", tmp_path / "salidas")
    first = build_services(*paths, None, tts_factory=lambda m: None, stt_factory=lambda: None)
    first.jobs.close()
    (tmp_path / "salidas").mkdir(exist_ok=True)
    request = {"clip_ids": ["0123456789abcdef"], "language": "es"}
    record = {"id": "j1", "kind": "transcripción", "label": "Transcribir 1 audio(s)", "state": "interrumpido", "progress": 0.3,
              "detail": "x", "result": None, "error": None, "created": time.time(), "finished": None, "meta": {}, "request": request}
    (tmp_path / "salidas" / "trabajos.json").write_text(json.dumps([record]), encoding="utf-8")
    (tmp_path / "salidas" / "historial.json").write_text(json.dumps([{**record, "resumable": True}]), encoding="utf-8")
    again = build_services(*paths, None, tts_factory=lambda m: None, stt_factory=lambda: None)
    assert again.jobs.get("j1").public()["resumable"] is False  # su muestra (>24 h) ya no existe
    assert again.jobs.history()[-1]["resumable"] is False and "vuelve a subir" in again.jobs.history()[-1]["detail"]
    again.jobs.close()


def test_a_second_server_on_the_same_folders_is_refused(tmp_path):
    first = exclusive_instance(tmp_path / ".vozclone-web.lock")
    with pytest.raises(InstanceInUse):
        exclusive_instance(tmp_path / ".vozclone-web.lock")
    first.close()
    exclusive_instance(tmp_path / ".vozclone-web.lock").close()  # al cerrar el primero, se puede volver a abrir
    assert os.path.exists(tmp_path / ".vozclone-web.lock")
