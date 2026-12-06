# SPDX-License-Identifier: GPL-3.0-only
import threading
import time

import numpy as np
import pytest

from vozclone.audio import AudioBuffer
from vozclone.engines.manager import Engines
from vozclone.ingest import build_reference, clip_report
from vozclone.jobs import JobQueue
from vozclone.pipeline import render_script


def tone(seconds, rate=24_000, amp=0.3):
    t = np.arange(int(seconds * rate)) / rate
    return AudioBuffer((amp * np.sin(2 * np.pi * 200 * t)).astype("float32"), rate)


class FakeTTS:
    def __init__(self):
        self.calls = []

    def synthesize(self, text, *, seed, check=None):
        self.calls.append(text)
        return tone(0.5)


def wait(job, states=("terminado", "error", "cancelado"), timeout=5):
    end = time.time() + timeout
    while job.state not in states and time.time() < end:
        time.sleep(0.01)
    return job


def test_referencia_une_nivela_y_avisa_si_es_corta():
    audio, warnings = build_reference([(tone(4.0, amp=0.05), False), (tone(5.0, rate=48_000, amp=0.9), False)])
    assert abs(audio.duration - 9.3) < 0.1 and audio.sample_rate == 24_000
    assert float(np.abs(audio.samples).max()) <= 10 ** (-3 / 20) + 1e-3
    assert any("menos" in w for w in warnings)


def test_referencia_se_corta_en_el_maximo_y_exige_minimo():
    audio, warnings = build_reference([(tone(15.0), False), (tone(15.0), False)])
    assert audio.duration <= 29.0 and any("omitido" in w for w in warnings)
    with pytest.raises(ValueError):
        build_reference([(tone(0.5), False)])
    with pytest.raises(ValueError):
        build_reference([])
    assert clip_report(tone(3.0))["duration"] == 3.0


def test_render_junta_frases_y_pausas():
    engine = FakeTTS()
    audio, warnings = render_script(engine, ["Hola [pausa 1s] adiós", "", "Segundo bloque"], [], seed=1,
                                    check=lambda: None, progress=lambda p, d: None)
    assert engine.calls == ["Hola.", "adiós.", "Segundo bloque."]
    assert abs(audio.duration - (3 * 0.5 + 1.0 + 0.35)) < 0.01
    with pytest.raises(ValueError):
        render_script(engine, ["  ", "[pausa 1s]"], [], seed=1, check=lambda: None, progress=lambda p, d: None)


def test_cola_ejecuta_cancela_y_registra_historial(tmp_path):
    queue = JobQueue(tmp_path / "h.json")
    ok = wait(queue.submit("tts", "a", lambda job: {"x": 1}))
    assert ok.state == "terminado" and ok.result == {"x": 1}

    gate = threading.Event()

    def slow(job):
        gate.wait(2)
        job.check()
        return {}

    running = queue.submit("tts", "lenta", slow)
    waiting = queue.submit("tts", "espera", lambda job: {})
    wait(running, ("en curso",))
    assert queue.cancel(waiting.id) and queue.cancel(running.id)
    gate.set()
    assert wait(running).state == "cancelado" and wait(waiting).state == "cancelado"
    bad = wait(queue.submit("tts", "mala", lambda job: 1 / 0))
    assert bad.state == "error" and "division" in bad.error
    assert [h["state"] for h in queue.history()][:3] == ["error", "cancelado", "cancelado"]
    assert JobQueue(tmp_path / "h.json").history()[0]["label"] == "mala"


def test_gestor_descarga_y_es_exclusivo():
    made = []
    engines = Engines(lambda m: made.append(("tts", m)) or object(), lambda: made.append(("stt",)) or object(),
                      idle_seconds=0, exclusive=True)
    with engines.use_tts("castellano"):
        pass
    with engines.use_tts("castellano"):
        pass
    assert made == [("tts", "castellano")]
    with engines.use_stt():
        assert engines.loaded == {"tts": None, "stt": True}  # cargar el segundo descarga el primero
    engines.unload_all()
    assert engines.loaded == {"tts": None, "stt": False}
