# SPDX-License-Identifier: GPL-3.0-only
"""Detección de voz (VAD) con Silero VAD v5 (MIT) en CPU, sin PyTorch: solo onnxruntime.

Sirve para saber cuánto de una muestra es voz de verdad, recortar con criterio y sacar un perfil del
ruido de fondo. El modelo ocupa 2,2 MB y se descarga una vez, fijado a un commit y verificado por hash.
Si no está disponible (sin red y sin caché), la ingesta sigue funcionando con el recorte por nivel.
"""

import hashlib
import os
import tempfile
import threading
import urllib.request
from pathlib import Path

import numpy as np
import soxr

from .buffer import AudioBuffer

COMMIT = "446da2ad95fc90d67a3b12e12ea3f5410b9b3ec4"
URL = f"https://raw.githubusercontent.com/snakers4/silero-vad/{COMMIT}/src/silero_vad/data/silero_vad.onnx"
SHA256 = "f6f4407b41e05e277e7f5cfd9b9ae957b1dfe763c6076a934734c0b448e09b31"
RATE = 16_000
FRAME = 512  # 32 ms a 16 kHz: el tamaño que admite el modelo
CONTEXT = 64


class VADUnavailable(RuntimeError):
    pass


def _cache_dir() -> Path:
    return Path(os.environ.get("VOZCLONE_CACHE", Path.home() / ".cache" / "voz-clone"))


def model_path() -> Path:
    path = _cache_dir() / f"silero_vad-{COMMIT[:8]}.onnx"
    if path.is_file() and hashlib.sha256(path.read_bytes()).hexdigest() == SHA256:
        return path
    if os.environ.get("HF_HUB_OFFLINE") == "1":
        raise VADUnavailable("Silero VAD no está descargado y el modo sin conexión está activo.")
    try:
        with urllib.request.urlopen(URL, timeout=30) as response:
            data = response.read(8_000_000)
    except OSError as error:
        raise VADUnavailable(f"No se pudo descargar Silero VAD: {error}") from error
    if hashlib.sha256(data).hexdigest() != SHA256:
        raise VADUnavailable("El modelo descargado no coincide con el hash fijado.")
    path.parent.mkdir(parents=True, exist_ok=True)
    handle, temp = tempfile.mkstemp(dir=path.parent)
    with os.fdopen(handle, "wb") as out:
        out.write(data)
    os.replace(temp, path)
    return path


_session = None
_lock = threading.Lock()


def _load():
    global _session
    if _session is None:
        import onnxruntime

        options = onnxruntime.SessionOptions()
        options.log_severity_level = 3
        options.intra_op_num_threads = 1
        _session = onnxruntime.InferenceSession(str(model_path()), options, providers=["CPUExecutionProvider"])
    return _session


def probabilities(samples16k: np.ndarray) -> np.ndarray:
    """Probabilidad de voz por trama de 32 ms."""
    with _lock:
        session = _load()
        state = np.zeros((2, 1, 128), dtype=np.float32)
        context = np.zeros((1, CONTEXT), dtype=np.float32)
        padded = np.pad(samples16k.astype(np.float32), (0, (-len(samples16k)) % FRAME))
        out = []
        for start in range(0, len(padded), FRAME):
            chunk = np.concatenate([context, padded[start:start + FRAME][None]], axis=1)
            probability, state = session.run(None, {"input": chunk, "state": state, "sr": np.array(RATE, dtype=np.int64)})
            context = chunk[:, -CONTEXT:]
            out.append(float(probability[0, 0]))
    return np.array(out, dtype=np.float32)


def segments_from_probabilities(p: np.ndarray, *, threshold: float = 0.5, min_speech: float = 0.25,
                                min_silence: float = 0.2, pad: float = 0.06) -> list[tuple[float, float]]:
    """Probabilidades → tramos de voz (segundos). Histéresis, huecos cortos unidos y tramos mínimos."""
    frame_seconds = FRAME / RATE
    strong, weak = p >= threshold, p >= threshold - 0.15
    speech = strong.copy()
    for i in range(1, len(p)):  # la voz continúa mientras la probabilidad no caiga por debajo del umbral débil
        if weak[i] and speech[i - 1]:
            speech[i] = True
    for i in range(len(p) - 2, -1, -1):
        if weak[i] and speech[i + 1]:
            speech[i] = True
    runs, start = [], None
    for i, flag in enumerate(speech):
        if flag and start is None:
            start = i
        if not flag and start is not None:
            runs.append([start, i])
            start = None
    if start is not None:
        runs.append([start, len(speech)])
    merged: list[list[int]] = []
    for run in runs:
        if merged and (run[0] - merged[-1][1]) * frame_seconds < min_silence:
            merged[-1][1] = run[1]
        else:
            merged.append(run)
    total = len(p) * frame_seconds
    return [(max(0.0, a * frame_seconds - pad), min(total, b * frame_seconds + pad)) for a, b in merged
            if (b - a) * frame_seconds >= min_speech]


def speech_segments(audio: AudioBuffer) -> list[tuple[float, float]]:
    """Tramos de voz de la muestra, en segundos. Lanza VADUnavailable si el modelo no está disponible."""
    samples = audio.samples
    if audio.sample_rate != RATE:
        samples = soxr.resample(samples, audio.sample_rate, RATE, quality="HQ")
    return segments_from_probabilities(probabilities(samples))
