# SPDX-License-Identifier: GPL-3.0-only
"""Prepara una referencia de voz: limpia y une las muestras elegidas."""

import numpy as np
import soxr

from vozclone.audio import AudioBuffer
from vozclone.audio.analysis import is_clipped, peak_dbfs, trim_silence
from vozclone.audio.denoise import reduce_noise
from vozclone.audio.vad import VADUnavailable, speech_segments

REFERENCE_RATE = 24_000  # frecuencia nativa de Pocket TTS
GAP = 0.3  # silencio entre muestras, para no pegar dos frases
MIN_SECONDS, RECOMMENDED_SECONDS, MAX_SECONDS = 1.5, 20.0, 29.0  # Pocket TTS puede truncar a 30 s
TARGET_PEAK_DB = -3.0


MARGIN = 0.15  # segundos de margen alrededor de la voz al recortar
MIN_SPEECH_RATIO = 0.5  # por debajo, se avisa de que la muestra es sobre todo ruido o silencio


def _speech(audio: AudioBuffer) -> list[tuple[float, float]] | None:
    """Tramos de voz según Silero VAD, o None si el modelo no está disponible (se usa el nivel de señal)."""
    try:
        return speech_segments(audio)
    except VADUnavailable:
        return None


def _trim(audio: AudioBuffer, segments: list[tuple[float, float]] | None) -> AudioBuffer:
    if not segments:  # sin VAD, o sin voz detectada: recorte por nivel, como antes
        return trim_silence(audio)
    rate = audio.sample_rate
    start = max(0, int((segments[0][0] - MARGIN) * rate))
    end = min(audio.samples.size, int((segments[-1][1] + MARGIN) * rate))
    return AudioBuffer(audio.samples[start:end].copy(), rate) if end > start else audio


def clip_report(audio: AudioBuffer) -> dict:
    from vozclone.audio.analysis import estimate_snr

    segments = _speech(audio)
    speech = None if segments is None else round(sum(end - start for start, end in segments), 2)
    return {"duration": round(audio.duration, 2), "peak_db": round(peak_dbfs(audio), 1),
            "clipped": is_clipped(audio), "snr_db": round(estimate_snr(audio), 0),
            "trimmed_duration": round(_trim(audio, segments).duration, 2),
            "vad": segments is not None, "speech_seconds": speech}


def _prepare(audio: AudioBuffer, trim: bool, *, denoise: bool = False, label: int = 1,
             warnings: list[str] | None = None) -> tuple[AudioBuffer, bool]:
    """Devuelve la muestra lista y si se le redujo el ruido."""
    # Silence is not a voice reference, regardless of its duration.
    centered = audio.samples.astype("float64") - float(np.mean(audio.samples))
    if float(np.sqrt(np.mean(centered ** 2))) < 1e-5:
        raise ValueError("La muestra no contiene señal audible. Graba voz antes de continuar.")
    segments = _speech(audio)
    if segments is not None and warnings is not None:
        spoken = sum(end - start for start, end in segments)
        if not segments:
            warnings.append(f"Muestra {label}: no se detecta voz; revisa que sea una grabación de voz.")
        elif spoken < MIN_SPEECH_RATIO * audio.duration:
            warnings.append(f"Muestra {label}: solo {spoken:.0f} s de {audio.duration:.0f} s contienen voz.")
    reduced = False
    if denoise:
        cleaned = reduce_noise(audio, segments)  # antes de recortar: el perfil de ruido sale de los tramos sin voz
        reduced = cleaned is not audio
        audio = cleaned
        if not reduced and warnings is not None:
            warnings.append(f"Muestra {label}: no hay un tramo sin voz para medir el ruido; no se ha reducido.")
    if trim:
        audio = _trim(audio, segments)
    samples = audio.samples
    if audio.sample_rate != REFERENCE_RATE:
        samples = soxr.resample(samples, audio.sample_rate, REFERENCE_RATE, quality="HQ")
    peak = float(np.abs(samples).max())
    if peak > 1e-6:  # nivela todas las muestras al mismo pico, sin recortar
        samples = samples * (10 ** (TARGET_PEAK_DB / 20) / peak)
    return AudioBuffer(samples.astype("float32"), REFERENCE_RATE), reduced


def build_reference(clips: list[tuple[AudioBuffer, bool]], *, denoise: bool = False) -> tuple[AudioBuffer, list[str]]:
    """Une las muestras en orden hasta llegar al máximo. Devuelve el audio y los avisos."""
    if not clips:
        raise ValueError("Elige al menos una muestra.")
    warnings: list[str] = []
    gap = np.zeros(int(GAP * REFERENCE_RATE), dtype="float32")
    parts: list[np.ndarray] = []
    total = 0.0
    any_reduced = False
    for index, (audio, trim) in enumerate(clips):
        piece, reduced = _prepare(audio, trim, denoise=denoise, label=index + 1, warnings=warnings)
        any_reduced = any_reduced or reduced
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
    if any_reduced:
        warnings.append("Se ha reducido el ruido de fondo. Escucha la referencia: una limpieza fuerte puede dejar artefactos.")
    if total < RECOMMENDED_SECONDS:
        warnings.append(f"La referencia dura {total:.0f} s. Funciona, pero con menos de {RECOMMENDED_SECONDS:.0f} s el parecido es menor.")
    return AudioBuffer(np.concatenate(parts), REFERENCE_RATE), warnings
