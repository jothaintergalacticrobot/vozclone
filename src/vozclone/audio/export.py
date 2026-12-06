# SPDX-License-Identifier: GPL-3.0-only
"""Única salida de audio del sistema: nada más debe escribir archivos de audio."""

import os
import shutil
import tempfile
from pathlib import Path

import soundfile as sf
import soxr

from .buffer import AudioBuffer
from .peak import true_peak

# 48 kHz es el estándar de vídeo y emisión. Subir desde 24 kHz no añade
# contenido: solo facilita usar el archivo en otras herramientas.
EXPORT_SAMPLE_RATE = 48_000
# -1 dBFS deja margen para que un códec o un conversor posterior no sature.
PEAK_CEILING = 10 ** (-1 / 20)


def export_audio(audio: AudioBuffer, path: Path | str, *, overwrite: bool = False) -> Path:
    """Escribe un WAV mono de 48 kHz y 24 bits y devuelve su ruta."""
    path = Path(path)
    if path.suffix.lower() != ".wav":
        raise ValueError("De momento solo se exporta a .wav")
    if path.exists() and not overwrite:
        raise FileExistsError(f"Ya existe: {path}")

    samples = audio.samples
    if audio.sample_rate != EXPORT_SAMPLE_RATE:
        samples = soxr.resample(samples, audio.sample_rate, EXPORT_SAMPLE_RATE, quality="VHQ")

    # Se mide después de remuestrear, que puede crear picos nuevos. Se atenúa
    # todo por igual (no se recorta) y nunca se amplifica.
    peak = true_peak(samples, EXPORT_SAMPLE_RATE)
    if peak > PEAK_CEILING:
        samples = samples * (PEAK_CEILING / peak)

    path.parent.mkdir(parents=True, exist_ok=True)
    # Se escribe aparte y se renombra: si se cancela, no queda un WAV a medias.
    handle, temp = tempfile.mkstemp(suffix=".wav", dir=path.parent)
    os.close(handle)
    try:
        sf.write(temp, samples, EXPORT_SAMPLE_RATE, subtype="PCM_24")
        if overwrite:
            os.replace(temp, path)
        else:
            # Link publication is atomic and refuses an existing destination,
            # including one created after the early existence check above.
            try:
                os.link(temp, path)
            except FileExistsError:
                raise
            except OSError:
                # Sistemas sin enlaces duros (exFAT/FAT32, algunas carpetas de red): creación exclusiva.
                target = open(path, "xb")  # FileExistsError: el destino ya es de otro; no se toca
                try:
                    with target, open(temp, "rb") as source:
                        shutil.copyfileobj(source, target)
                except BaseException:
                    path.unlink(missing_ok=True)  # solo llega aquí un archivo creado por esta operación
                    raise
    finally:
        Path(temp).unlink(missing_ok=True)
    return path
