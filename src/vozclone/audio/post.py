# SPDX-License-Identifier: GPL-3.0-only
"""Posproducción: sonoridad (EBU R128), de-esser y limitador.

Todo se hace en memoria y antes de la exportación única.
"""

import numpy as np
from scipy import signal
from scipy.ndimage import minimum_filter1d, uniform_filter1d

from .buffer import AudioBuffer
from .peak import true_peak

LOUDNESS_TARGETS = {"web": -16.0, "redes": -14.0, "emision": -23.0}  # LUFS
TRUE_PEAK_CEILING_DB = -1.5  # margen bajo el -1 dBFS de la exportación


def _k_weight(samples: np.ndarray, rate: int) -> np.ndarray:
    """Filtro K de ITU-R BS.1770: realce de agudos y corte de graves."""
    gain, q, fc = 3.999843853973347, 0.7071752369554196, 1681.9744509555319
    k = np.tan(np.pi * fc / rate)
    vh = 10 ** (gain / 20)
    vb = vh**0.4996667741545416
    a0 = 1 + k / q + k**2
    shelf_b = [(vh + vb * k / q + k**2) / a0, 2 * (k**2 - vh) / a0, (vh - vb * k / q + k**2) / a0]
    shelf_a = [1, 2 * (k**2 - 1) / a0, (1 - k / q + k**2) / a0]
    q, fc = 0.5003270373238773, 38.13547087613982
    k = np.tan(np.pi * fc / rate)
    a0 = 1 + k / q + k**2
    return signal.lfilter([1, -2, 1], [1, 2 * (k**2 - 1) / a0, (1 - k / q + k**2) / a0],
                          signal.lfilter(shelf_b, shelf_a, samples))


def measure_lufs(audio: AudioBuffer) -> float:
    """Sonoridad integrada con puertas absoluta (-70) y relativa (-10), en LUFS."""
    weighted = _k_weight(audio.samples.astype("float64"), audio.sample_rate)
    block = int(0.4 * audio.sample_rate)
    step = block // 4  # solape del 75 %
    if weighted.size < block:
        weighted = np.pad(weighted, (0, block - weighted.size))
    starts = range(0, weighted.size - block + 1, step)
    power = np.array([np.mean(weighted[s : s + block] ** 2) for s in starts])
    loud = -0.691 + 10 * np.log10(power + 1e-12)
    kept = power[loud > -70.0]
    if kept.size == 0:
        return -70.0
    relative = -0.691 + 10 * np.log10(kept.mean()) - 10.0
    kept = power[loud > max(-70.0, relative)]
    return float(-0.691 + 10 * np.log10(kept.mean() + 1e-12))


def limit(audio: AudioBuffer, ceiling_db: float = TRUE_PEAK_CEILING_DB, lookahead_ms: float = 5.0) -> AudioBuffer:
    """Limitador con anticipación: baja la ganancia antes del pico, sin recortar."""
    ceiling = 10 ** (ceiling_db / 20)
    window = max(3, int(lookahead_ms / 1000 * audio.sample_rate) | 1)
    magnitude = np.abs(audio.samples) + 1e-12
    wanted = np.minimum(1.0, ceiling / magnitude)
    gain = uniform_filter1d(minimum_filter1d(wanted, window, mode="nearest"), window, mode="nearest")
    samples = (audio.samples * gain).astype(audio.samples.dtype)
    # Sample peaks alone miss reconstructed peaks. A final uniform attenuation
    # enforces the ceiling after smoothing, including the oversampled waveform.
    peak = true_peak(samples, audio.sample_rate)
    if peak > ceiling:
        samples *= ceiling / peak
    return AudioBuffer(samples, audio.sample_rate)


def normalize_loudness(audio: AudioBuffer, target_lufs: float) -> AudioBuffer:
    """Lleva la sonoridad al objetivo y contiene los picos con el limitador.

    El limitador baja algo el nivel, así que se corrige en un par de pasadas más.
    """
    out = audio
    for _ in range(3):
        gain = 10 ** ((target_lufs - measure_lufs(out)) / 20)
        out = limit(AudioBuffer((out.samples * gain).astype(out.samples.dtype), out.sample_rate))
        if abs(measure_lufs(out) - target_lufs) < 0.15:
            break
    return out


def deess(audio: AudioBuffer, *, cutoff_hz: float = 5000.0, strength: float = 1.0) -> AudioBuffer:
    """Atenúa solo la banda de las sibilantes cuando se sale de su nivel habitual."""
    rate = audio.sample_rate
    if cutoff_hz >= rate / 2 * 0.9:
        return audio
    sos = signal.butter(4, cutoff_hz, btype="highpass", fs=rate, output="sos")
    band = signal.sosfiltfilt(sos, audio.samples)
    envelope = uniform_filter1d(np.abs(band), max(1, int(0.005 * rate)))
    active = envelope[envelope > 1e-4]
    if active.size == 0:
        return audio
    threshold = 1.5 * float(np.median(active))
    gain = np.minimum(1.0, threshold / (envelope + 1e-12)) ** strength
    gain = uniform_filter1d(gain, max(1, int(0.003 * rate)))
    out = audio.samples - band + band * gain
    return AudioBuffer(out.astype(audio.samples.dtype), rate)


def postprocess(audio: AudioBuffer, *, loudness: str | None, de_esser: bool, limiter: bool) -> AudioBuffer:
    if de_esser:
        audio = deess(audio)
    if loudness:
        audio = normalize_loudness(audio, LOUDNESS_TARGETS[loudness])
    elif limiter:
        audio = limit(audio)
    return audio
