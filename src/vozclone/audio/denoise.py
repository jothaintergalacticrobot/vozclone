# SPDX-License-Identifier: GPL-3.0-only
"""Reducción de ruido estacionario por sustracción espectral, sin modelos ni dependencias nuevas.

El perfil de ruido sale de los tramos SIN voz que detecta el VAD. Funciona con zumbidos, siseo, ventiladores
y fondos constantes; no sirve para ruido que cambia (conversaciones, música, tráfico). Una reducción
fuerte deja artefactos «metálicos» que un modelo de clonación puede copiar, por eso es opcional, conservadora
(como mucho unos 15 dB) y no se activa sola.
"""

import numpy as np
from scipy.signal import istft, stft
from scipy.ndimage import uniform_filter

from .buffer import AudioBuffer

MAX_REDUCTION_DB = 15.0
OVERSUBTRACTION = 1.4
MIN_NOISE_SECONDS = 0.3  # mínimo de fondo sin voz para estimar el ruido con fiabilidad


def reduce_noise(audio: AudioBuffer, speech: list[tuple[float, float]] | None) -> AudioBuffer:
    """Devuelve el audio con el fondo estacionario atenuado, o el MISMO objeto si no hay un fondo que medir.

    `speech`: tramos de voz (s) según el VAD, o None si no se sabe."""
    rate = audio.sample_rate
    nperseg = 1 << int(np.ceil(np.log2(0.032 * rate)))
    hop = nperseg // 4
    freqs, times, spectrum = stft(audio.samples.astype(np.float64), fs=rate, nperseg=nperseg, noverlap=nperseg - hop)
    power = np.abs(spectrum) ** 2
    energy = power.sum(axis=0)

    if speech is not None:
        quiet = np.ones(len(times), dtype=bool)
        for start, end in speech:
            quiet &= ~((times >= start - 0.05) & (times <= end + 0.05))
        if quiet.sum() * hop / rate < MIN_NOISE_SECONDS:
            return audio  # voz continua: no hay fondo que medir, y quitar «lo más flojo» dañaría la voz
    else:
        # Sin VAD: solo se actúa si hay pausas claras (tramas mucho más flojas que la mediana).
        quiet = energy <= np.percentile(energy, 15)
        if quiet.sum() * hop / rate < MIN_NOISE_SECONDS or energy[quiet].mean() > 0.05 * np.median(energy):
            return audio
    noise = power[:, quiet].mean(axis=1)
    if float(np.sqrt(noise.mean())) < 1e-5:  # ya está limpio
        return audio

    floor = 10 ** (-MAX_REDUCTION_DB / 10)
    gain = np.maximum(1.0 - OVERSUBTRACTION * noise[:, None] / (power + 1e-18), floor)
    gain = uniform_filter(np.sqrt(gain), size=(3, 3), mode="nearest")  # suaviza: menos «ruido musical»
    _, cleaned = istft(spectrum * gain, fs=rate, nperseg=nperseg, noverlap=nperseg - hop)
    cleaned = cleaned[: audio.samples.size]
    if cleaned.size < audio.samples.size:
        cleaned = np.pad(cleaned, (0, audio.samples.size - cleaned.size))
    return AudioBuffer(cleaned.astype(np.float32), rate)
