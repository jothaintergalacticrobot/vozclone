# SPDX-License-Identifier: GPL-3.0-only
"""Interfaces comunes. Los motores reciben y devuelven audio en memoria."""

from typing import Protocol
from collections.abc import Callable

from vozclone.audio import AudioBuffer


class TTSEngine(Protocol):
    def set_voice(self, reference: AudioBuffer) -> None:
        """Analiza la referencia una sola vez; sirve para varios textos."""

    def synthesize(self, text: str, *, seed: int, check: Callable[[], None] | None = None) -> AudioBuffer: ...


class Transcriber(Protocol):
    def transcribe(self, audio: AudioBuffer, *, language: str = "es",
                   check: Callable[[], None] | None = None) -> str: ...


class VCEngine(Protocol):
    def convert(self, source: AudioBuffer, reference: AudioBuffer, *,
                check: Callable[[], None] | None = None) -> AudioBuffer: ...


class Enhancer(Protocol):
    def enhance(self, audio: AudioBuffer, *, check: Callable[[], None] | None = None) -> AudioBuffer: ...
