# SPDX-License-Identifier: GPL-3.0-only
"""Voz a texto con faster-whisper (CTranslate2), en CPU."""

import soxr
from collections.abc import Callable
from faster_whisper import WhisperModel
from huggingface_hub import snapshot_download

from vozclone.audio import AudioBuffer
from vozclone.audio.windows import windows

REPOS = {
    "small": ("Systran/faster-whisper-small", "536b0662742c02347bc0e980a01041f333bce120"),
}
# Whisper espera audio mono a 16 kHz.
WHISPER_RATE = 16_000


class WhisperTranscriber:
    def __init__(self, size: str = "small") -> None:
        repo, revision = REPOS[size]  # revisión fijada, como en los demás pesos
        path = snapshot_download(repo, revision=revision)
        # int8 reduce memoria y tiempo en CPU con una pérdida de calidad pequeña.
        self._model = WhisperModel(path, device="cpu", compute_type="int8")

    def transcribe(self, audio: AudioBuffer, *, language: str = "es", check: Callable[[], None] | None = None) -> str:
        samples = audio.samples
        if audio.sample_rate != WHISPER_RATE:
            samples = soxr.resample(samples, audio.sample_rate, WHISPER_RATE, quality="HQ")
        check = check or (lambda: None)
        parts = []
        # Bound each blocking CTranslate2 call; check cancellation between windows
        # and decoded segments. Twenty-second windows fit Whisper's context.
        for begin, end in windows(samples, WHISPER_RATE):
            check()
            segments, _ = self._model.transcribe(samples[begin:end].astype("float32", copy=False), language=language)
            for segment in segments:
                check()
                parts.append(segment.text.strip())
        check()
        return " ".join(parts).strip()
