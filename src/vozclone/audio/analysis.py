# SPDX-License-Identifier: GPL-3.0-only
"""Medidas sobre una muestra: nivel, saturación, ruido y silencios."""

import numpy as np

from .buffer import AudioBuffer


def peak_dbfs(audio: AudioBuffer) -> float:
    peak = float(np.abs(audio.samples).max())
    return 20 * float(np.log10(max(peak, 1e-9)))


def is_clipped(audio: AudioBuffer) -> bool:
    """Más de dos muestras pegadas al máximo suele indicar saturación."""
    return int((np.abs(audio.samples) >= 0.999).sum()) > 2


def estimate_snr(audio: AudioBuffer) -> float:
    """SNR aproximada en dB: ventanas fuertes (voz) frente a flojas (fondo)."""
    frame = int(0.03 * audio.sample_rate)  # 30 ms, escala típica de un fonema
    count = audio.samples.size // frame
    if count < 2:
        return 0.0
    frames = audio.samples[: count * frame].reshape(count, frame)
    rms = np.sqrt((frames**2).mean(axis=1)) + 1e-9
    return float(20 * np.log10(np.percentile(rms, 95) / np.percentile(rms, 10)))


def trim_silence(audio: AudioBuffer, *, threshold_db: float = -45.0, margin: float = 0.15) -> AudioBuffer:
    """Quita el silencio del principio y del final, dejando un margen en segundos."""
    frame = max(1, int(0.02 * audio.sample_rate))
    count = audio.samples.size // frame
    if count == 0:
        return audio
    frames = audio.samples[: count * frame].reshape(count, frame)
    level = 20 * np.log10(np.sqrt((frames**2).mean(axis=1)) + 1e-9)
    voiced = np.flatnonzero(level > threshold_db)
    if voiced.size == 0:
        return audio
    pad = int(margin * audio.sample_rate)
    start = max(0, voiced[0] * frame - pad)
    end = min(audio.samples.size, (voiced[-1] + 1) * frame + pad)
    return AudioBuffer(audio.samples[start:end].copy(), audio.sample_rate)
