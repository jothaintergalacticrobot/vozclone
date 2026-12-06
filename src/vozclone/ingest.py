# SPDX-License-Identifier: GPL-3.0-only
"""Prepara una referencia de voz: limpia y une las muestras elegidas."""

import numpy as np
import soxr

from vozclone.audio import AudioBuffer
from vozclone.audio.analysis import is_clipped, peak_dbfs, trim_silence

REFERENCE_RATE = 24_000  # frecuencia nativa de Pocket TTS
GAP = 0.3  # silencio entre muestras, para no pegar dos frases
MIN_SECONDS, RECOMMENDED_SECONDS, MAX_SECONDS = 1.5, 20.0, 29.0  # Pocket TTS puede truncar a 30 s
TARGET_PEAK_DB = -3.0


def clip_report(audio: AudioBuffer) -> dict:
    from vozclone.audio.analysis import estimate_snr

    return {"duration": round(audio.duration, 2), "peak_db": round(peak_dbfs(audio), 1),
            "clipped": is_clipped(audio), "snr_db": round(estimate_snr(audio), 0),
            "trimmed_duration": round(trim_silence(audio).duration, 2)}


def _prepare(audio: AudioBuffer, trim: bool) -> AudioBuffer:
    # Silence is not a voice reference, regardless of its duration.
    centered = audio.samples.astype("float64") - float(np.mean(audio.samples))
    if float(np.sqrt(np.mean(centered ** 2))) < 1e-5:
        raise ValueError("La muestra no contiene señal audible. Graba voz antes de continuar.")
    if trim:
        audio = trim_silence(audio)
    samples = audio.samples
    if audio.sample_rate != REFERENCE_RATE:
        samples = soxr.resample(samples, audio.sample_rate, REFERENCE_RATE, quality="HQ")
    peak = float(np.abs(samples).max())
    if peak > 1e-6:  # nivela todas las muestras al mismo pico, sin recortar
        samples = samples * (10 ** (TARGET_PEAK_DB / 20) / peak)
    return AudioBuffer(samples.astype("float32"), REFERENCE_RATE)


def build_reference(clips: list[tuple[AudioBuffer, bool]]) -> tuple[AudioBuffer, list[str]]:
    """Une las muestras en orden hasta llegar al máximo. Devuelve el audio y los avisos."""
    if not clips:
        raise ValueError("Elige al menos una muestra.")
    warnings: list[str] = []
    gap = np.zeros(int(GAP * REFERENCE_RATE), dtype="float32")
    parts: list[np.ndarray] = []
    total = 0.0
    for index, (audio, trim) in enumerate(clips):
        piece = _prepare(audio, trim)
        added = piece.duration + (GAP if parts else 0)
        if total + added > MAX_SECONDS:
            available = MAX_SECONDS - total - (GAP if parts else 0)
            if available >= MIN_SECONDS:
                # Bound long recordings instead of silently omitting the whole first clip.
                piece = AudioBuffer(piece.samples[:int(available * REFERENCE_RATE)], REFERENCE_RATE)
                parts += [gap, piece.samples] if parts else [piece.samples]
                total += piece.duration + (GAP if index else 0)
            warnings.append(f"Se ha recortado la referencia y omitido el audio restante: máximo {MAX_SECONDS:.0f} s.")
            break
        parts += [gap, piece.samples] if parts else [piece.samples]
        total += added
    if total < MIN_SECONDS:
        raise ValueError(f"La referencia dura {total:.1f} s; hacen falta al menos {MIN_SECONDS} s.")
    if total < RECOMMENDED_SECONDS:
        warnings.append(f"La referencia dura {total:.0f} s. Funciona, pero con menos de {RECOMMENDED_SECONDS:.0f} s el parecido es menor.")
    return AudioBuffer(np.concatenate(parts), REFERENCE_RATE), warnings
