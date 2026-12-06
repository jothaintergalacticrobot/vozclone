# SPDX-License-Identifier: GPL-3.0-only
"""Texto a voz en catalán con Matxa-TTS v2 (BSC/Aina), en CPU mediante ONNX.

Matxa no clona voces: tiene 80 voces fijas (identificadas por un número) entrenadas con
FestCat (CC BY-SA 3.0) y OpenSLR 69 (CC BY-SA 4.0). El modelo es GPL-3.0.
Trabaja directamente con letras (sin fonemizador), así que no necesita espeak-ng.
"""

import re
import threading
from collections.abc import Callable
from pathlib import Path

import numpy as np

from vozclone.audio import AudioBuffer
from vozclone.text_ca import normalize_numbers
from vozclone.engines.catalog import MATXA_REPO, MATXA_REVISION, MATXA_ONNX

SAMPLE_RATE = 22050
SPEAKERS = 80
DEFAULT_SPEAKER = 50  # la voz que el titular eligió tras escuchar las pruebas (2026-12-06)

# Vocabulario del modelo (matcha/text/symbols.py, rama v2-graphemes). El orden define los identificadores.
_PAD = "_"
_PUNCTUATION = ';:,.!?¡¿—…"«»“”()- '
_LETTERS = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz"
_IPA = ("ɑɐɒæɓʙβɔɕçɗɖðʤəɘɚɛɜɝɞɟʄɡɠɢʛɦɧħɥʜɨɪʝɭɬɫɮʟɱɯɰŋɳɲɴøɵɸθœɶʘɹɺɾɻʀʁɽʂʃʈʧʉʊʋⱱʌɣɤʍχʎʏʑʐʒʔʡʕʢǀǁǂǃˈˌːˑʼʴʰʱʲʷˠˤ˞↓↑→↗↘'̩'ᵻ")
_ACCENTED = "àáèéìíòóùú·üïöñ’#´"
SYMBOLS = [_PAD] + list(_PUNCTUATION) + list(_LETTERS) + list(_IPA) + list(_ACCENTED)
_SYMBOL_ID = {symbol: index for index, symbol in enumerate(SYMBOLS)}
# ç y alguna variante común no están en la lista tal cual: se usan las formas que sí existen.
_ALIASES = {"’": "'", "‘": "'", "–": "—", " ": " "}


def text_to_ids(text: str) -> list[int]:
    """Texto catalán → identificadores con un blanco (0) entre cada símbolo, como pide el modelo."""
    text = re.sub(r"\s+", " ", text.lower()).strip()
    if re.search(r"\d", text):
        raise ValueError("Matxa no lee cifras: escribe los números con letras («tres», no «3»).")  # solo llega aquí lo que text_ca no entiende (p. ej. «1r», «5G»)
    ids = [0]
    for char in text:
        char = _ALIASES.get(char, char)
        if char not in _SYMBOL_ID:
            raise ValueError(f"Carácter no admitido por el modelo catalán: «{char}».")
        ids += [_SYMBOL_ID[char], 0]
    if len(ids) == 1:
        raise ValueError("No hay texto que sintetizar.")
    return ids


class MatxaEngine:
    def __init__(self, model_path: Path | None = None) -> None:
        import onnxruntime

        if model_path is None:
            from huggingface_hub import hf_hub_download
            model_path = Path(hf_hub_download(MATXA_REPO, MATXA_ONNX, revision=MATXA_REVISION))
        options = onnxruntime.SessionOptions()
        options.log_severity_level = 3
        self._session = onnxruntime.InferenceSession(str(model_path), options, providers=["CPUExecutionProvider"])
        self._speaker = DEFAULT_SPEAKER
        self._lock = threading.Lock()

    def set_speaker(self, speaker: int) -> None:
        if not 0 <= speaker < SPEAKERS:
            raise ValueError(f"La voz debe estar entre 0 y {SPEAKERS - 1}.")
        self._speaker = speaker

    def synthesize(self, text: str, *, seed: int, check: Callable[[], None] | None = None) -> AudioBuffer:
        # El ONNX muestrea ruido internamente y no admite semilla: `seed` se acepta por compatibilidad.
        check = check or (lambda: None)
        ids = np.array([text_to_ids(normalize_numbers(text))], dtype=np.int64)
        check()
        inputs = {"x": ids, "x_lengths": np.array([ids.shape[1]], dtype=np.int64),
                  "scales": np.array([0.667, 1.0], dtype=np.float32),  # temperatura, velocidad
                  "spks": np.array([self._speaker], dtype=np.int64)}
        with self._lock:
            _, wav = self._session.run(None, inputs)
        check()
        samples = np.asarray(wav, dtype=np.float32).reshape(-1).copy()
        if not samples.size:
            raise ValueError("El motor no devolvió audio.")
        return AudioBuffer(samples, SAMPLE_RATE)
