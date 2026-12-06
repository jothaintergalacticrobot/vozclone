# SPDX-License-Identifier: GPL-3.0-only
"""Lectura de audio."""

from pathlib import Path

import soundfile as sf
import numpy as np
import soxr

from .buffer import AudioBuffer


MAX_DECODED_BYTES = 128 * 1024 * 1024
MAX_SECONDS = 600.0
MAX_CHANNELS = 2
MAX_RATE = 192_000


def read_audio(source, *, limit_seconds: float = MAX_SECONDS, target_rate: int | None = None) -> AudioBuffer:
    """Inspect before allocating; decode in bounded chunks and discard stereo early."""
    with sf.SoundFile(source) as stream:
        rate = stream.samplerate
        if not (8_000 <= rate <= MAX_RATE) or not (1 <= stream.channels <= MAX_CHANNELS):
            raise ValueError("Audio no admitido: usa 8–192 kHz y uno o dos canales.")
        max_frames = min(int(limit_seconds * rate), MAX_DECODED_BYTES // (4 * stream.channels))
        if stream.frames <= 0 or stream.frames > max_frames:
            raise ValueError(f"El audio supera el límite de {limit_seconds:g} s o de memoria decodificada.")
        parts = []
        frames = 0
        if stream.format == "MP3":
            # Some libmpg123 builds emit spurious bit-reservoir errors on small
            # reads. The header budget above also makes one bounded MP3 read safe.
            data = stream.read(stream.frames, dtype="float32", always_2d=True)
            if len(data) != stream.frames:
                raise ValueError("El archivo de audio está truncado.")
            parts.append(data.mean(axis=1))
            frames = len(data)
        while frames < stream.frames:
            data = stream.read(min(65_536, max_frames + 1 - frames, stream.frames - frames), dtype="float32", always_2d=True)
            if not data.size:
                raise ValueError("El archivo de audio está truncado.")
            frames += len(data)
            if frames > max_frames:
                raise ValueError("El audio decodificado supera el límite.")
            parts.append(data.mean(axis=1))
        if not parts:
            raise ValueError("El audio está vacío.")
    samples = np.concatenate(parts)
    if target_rate and target_rate != rate:
        samples = soxr.resample(samples, rate, target_rate, quality="HQ").astype("float32")
        rate = target_rate
    return AudioBuffer(samples, rate)


def load_audio(path: Path | str, *, limit_seconds: float = MAX_SECONDS, target_rate: int | None = None) -> AudioBuffer:
    return read_audio(Path(path), limit_seconds=limit_seconds, target_rate=target_rate)
