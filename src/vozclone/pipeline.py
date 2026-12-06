# SPDX-License-Identifier: GPL-3.0-only
"""Del guion al audio: síntesis por segmentos, pausas y posproducción."""

from collections.abc import Callable
import hashlib
import json
from pathlib import Path

import numpy as np

from vozclone.audio import AudioBuffer, load_audio, export_audio
from vozclone.audio.post import postprocess
from vozclone.script import parse_block
from vozclone.storage import atomic_json

BLOCK_GAP = 0.35  # silencio entre bloques
MAX_OUTPUT_SECONDS = 300
MAX_SEGMENT_CHARS = 350


def text_chunks(text: str, maximum: int = MAX_SEGMENT_CHARS) -> list[str]:
    """Split on whitespace so a single model call cannot grow with an entire script."""
    chunks = []
    while len(text) > maximum:
        window = text[:maximum + 1]
        # Mejor cortar al final de una frase, luego en una coma o similar, y solo si no hay, en un espacio:
        # cada trozo se sintetiza por separado y no debe terminar con entonación de final a mitad de frase.
        cut = 0
        for marks in (".!?…", ";:,"):
            found = max((i for i, c in enumerate(window[:maximum]) if c in marks and i >= maximum // 3), default=-1)
            if found >= 0:
                cut = found + 1
                break
        if cut <= 0:
            cut = window.rfind(" ")
        if cut <= 0:
            cut = maximum
        chunks.append(text[:cut].strip())
        text = text[cut:].strip()
    if text:
        chunks.append(text)
    return chunks


def render_script(engine, blocks: list[str], words: list[tuple[str, str]], *, seed: int,
                  check: Callable[[], None], progress: Callable[[float, str], None],
                  checkpoint_dir: Path | None = None, checkpoint_context: str = "") -> tuple[AudioBuffer, list[str]]:
    parsed = [parse_block(block, words) for block in blocks if block.strip()]
    if sum(len(s.text) for segments, _ in parsed for s in segments) > 24_000:
        raise ValueError("El texto expandido por el diccionario supera 24.000 caracteres.")
    texts = sum(len(text_chunks(s.text)) for segments, _ in parsed for s in segments if s.kind == "text")
    if texts == 0:
        raise ValueError("No hay texto que sintetizar.")
    warnings = sorted({w for _, found in parsed for w in found})
    items: list[tuple[str, object]] = []
    done = 0
    seconds = 0.0
    for index, (segments, _) in enumerate(parsed):
        if index:
            items.append(("pause", BLOCK_GAP))
            seconds += BLOCK_GAP
        for segment in segments:
            check()
            if segment.kind == "pause":
                seconds += segment.seconds
                if seconds > MAX_OUTPUT_SECONDS:
                    raise ValueError(f"El resultado supera {MAX_OUTPUT_SECONDS} s, incluidas las pausas.")
                items.append(("pause", segment.seconds))
                continue
            for chunk in text_chunks(segment.text):
                check()
                progress(done / texts, f"Frase {done + 1} de {texts}")
                signature = hashlib.sha256(json.dumps([chunk, seed, checkpoint_context]).encode()).hexdigest()
                cached = checkpoint_dir / f"{done:04d}-{signature}.wav" if checkpoint_dir else None
                if cached and cached.is_file():
                    generated = load_audio(cached, limit_seconds=60)
                else:
                    generated = engine.synthesize(chunk, seed=seed, check=check)
                    check()
                    if cached:
                        export_audio(generated, cached)
                        # Use exactly the stored representation on both first run and resume.
                        generated = load_audio(cached, limit_seconds=60)
                        atomic_json(checkpoint_dir / "progress.json", {"segments": done + 1, "total": texts,
                                                                     "context": checkpoint_context})
                check()
                seconds += generated.duration
                if seconds > MAX_OUTPUT_SECONDS:
                    raise ValueError(f"El resultado supera {MAX_OUTPUT_SECONDS} s. Divide el guion en proyectos más cortos.")
                items.append(("audio", generated))
                done += 1
    rate = next(a.sample_rate for kind, a in items if kind == "audio")
    if any(a.sample_rate != rate for kind, a in items if kind == "audio"):
        raise ValueError("El motor devolvió frecuencias de muestreo distintas.")
    parts = [a.samples if kind == "audio" else np.zeros(int(a * rate), dtype="float32") for kind, a in items]
    return AudioBuffer(np.concatenate(parts).astype("float32"), rate), warnings


def post(audio: AudioBuffer, options: dict) -> AudioBuffer:
    return postprocess(audio, loudness=options.get("loudness"), de_esser=bool(options.get("deesser")),
                       limiter=bool(options.get("limiter")))
