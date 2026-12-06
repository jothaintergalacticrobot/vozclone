# SPDX-License-Identifier: GPL-3.0-only
"""Guion: marcas de pausa, diccionario de pronunciación y cierre de frases."""

import re
from dataclasses import dataclass

MARK = re.compile(r"\[\s*pausa(?:\s+([0-9]+(?:[.,][0-9]+)?)\s*s)?\s*\]", re.IGNORECASE)
EMPHASIS = re.compile(r"\[\s*(?:énfasis|enfasis)\s*\]", re.IGNORECASE)
MIN_PAUSE, MAX_PAUSE, DEFAULT_PAUSE = 0.1, 5.0, 0.5


@dataclass(frozen=True)
class Segment:
    kind: str  # "text" o "pause"
    text: str = ""
    seconds: float = 0.0


def close_sentence(text: str) -> str:
    """La puntuación guía la entonación; sin cierre claro la voz puede subir al final."""
    text = text.strip()
    if not text.strip(",;:- "):
        return ""  # sin nada que decir no se inventa un punto: quien llama debe tratarlo como «sin texto»
    if text.endswith((".", "?", "!", "…", '"', "»", "”", ")")):
        return text
    # «Hola,» antes de una pausa pasa a «Hola.»: sin puntuación doble («Hola,.»).
    return text.rstrip(",;:- ") + "."


def apply_dictionary(text: str, words: list[tuple[str, str]]) -> str:
    """Replace original words in one pass; replacements must never expand recursively."""
    entries = [(word.strip(), spoken) for word, spoken in words if word.strip()]
    entries.sort(key=lambda pair: -len(pair[0]))
    if not entries:
        return text
    replacements = {f"w{i}": spoken for i, (_, spoken) in enumerate(entries)}
    alternatives = "|".join(f"(?P<w{i}>{re.escape(word)})" for i, (word, _) in enumerate(entries))
    result = re.sub(rf"(?<!\w)(?:{alternatives})(?!\w)", lambda match: replacements[match.lastgroup], text, flags=re.IGNORECASE)
    if len(result) > 24_000:
        raise ValueError("El texto expandido por el diccionario es demasiado largo.")
    return result


def parse_block(text: str, words: list[tuple[str, str]] | None = None) -> tuple[list[Segment], list[str]]:
    """Divide un bloque en texto y pausas. Devuelve también los avisos."""
    segments: list[Segment] = []
    warnings: list[str] = []
    position = 0
    if EMPHASIS.search(text):
        warnings.append("El motor actual no admite énfasis: la marca [énfasis] se ha ignorado.")
        text = EMPHASIS.sub("", text)

    def add_text(chunk: str) -> None:
        chunk = apply_dictionary(chunk, words or []).strip()
        if chunk:
            segments.append(Segment("text", text=close_sentence(chunk)))

    for match in MARK.finditer(text):
        add_text(text[position : match.start()])
        position = match.end()
        raw = match.group(1)
        seconds = float(raw.replace(",", ".")) if raw else DEFAULT_PAUSE
        segments.append(Segment("pause", seconds=min(MAX_PAUSE, max(MIN_PAUSE, seconds))))
    add_text(text[position:])
    return segments, warnings
