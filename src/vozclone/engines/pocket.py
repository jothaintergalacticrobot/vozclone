# SPDX-License-Identifier: GPL-3.0-only
"""Texto a voz con Pocket TTS (Kyutai), en CPU."""

import soxr
import torch
import tempfile
import threading
import numpy as np
from collections.abc import Callable
from pathlib import Path
from huggingface_hub import hf_hub_download
from pocket_tts import TTSModel

from vozclone.audio import AudioBuffer
from vozclone.engines.catalog import CASTILIAN_REPO, CASTILIAN_REVISION

# Revisión fijada: los pesos de terceros pueden cambiar sin avisar.

MODELS = {
    "6l": {"language": "spanish"},
    "24l": {"language": "spanish_24l"},
    "castellano": {"config": f"hf://{CASTILIAN_REPO}/config.yaml@{CASTILIAN_REVISION}"},
}
# Con más de 30 s de referencia crece mucho la memoria sin mejorar el parecido.
MAX_REFERENCE_SECONDS = 30


class PocketEngine:
    def __init__(self, model: str) -> None:
        if model == "castellano":
            source = Path(hf_hub_download(CASTILIAN_REPO, "config.yaml", revision=CASTILIAN_REVISION))
            config = source.read_text(encoding="utf-8")
            floating = f"hf://{CASTILIAN_REPO}/model.safetensors@main"
            pinned = f"hf://{CASTILIAN_REPO}/model.safetensors@{CASTILIAN_REVISION}"
            if config.count(floating) != 1:
                raise ValueError("La configuración castellana no coincide con la revisión auditada.")
            # The pinned remote config refers to @main: pin its transitive weights too.
            with tempfile.TemporaryDirectory(prefix="vozclone-config-") as temporary:
                path = Path(temporary) / "config.yaml"
                path.write_text(config.replace(floating, pinned), encoding="utf-8")
                self._model = TTSModel.load_model(config=path)
        else:
            self._model = TTSModel.load_model(**MODELS[model])
        self._voice = None

    def set_voice(self, reference: AudioBuffer) -> None:
        samples = reference.samples
        rate = self._model.sample_rate  # 24 kHz
        if reference.sample_rate != rate:
            samples = soxr.resample(samples, reference.sample_rate, rate, quality="VHQ")
        samples = samples[: MAX_REFERENCE_SECONDS * rate]
        tensor = torch.from_numpy(samples.astype("float32", copy=True)).unsqueeze(0)
        self._voice = self._model.get_state_for_audio_prompt(tensor)

    def synthesize(self, text: str, *, seed: int, check: Callable[[], None] | None = None) -> AudioBuffer:
        if self._voice is None:
            raise RuntimeError("Falta la voz: llama antes a set_voice")
        # La generación muestrea ruido; con la misma semilla se repite la toma.
        torch.manual_seed(seed)
        check = check or (lambda: None)
        check()
        stop = threading.Event()
        finished = threading.Event()
        interrupted = []

        def watch():
            # Pocket's generator can compute a complete latent sequence before
            # yielding. Signal its supported stop event while next() is blocked.
            while not finished.wait(0.05):
                try:
                    check()
                except Exception as error:
                    interrupted.append(error)
                    stop.set()
                    return

        watcher = threading.Thread(target=watch, daemon=True, name="vozclone-cancel")
        watcher.start()
        stream = self._model.generate_audio_stream(self._voice, text, stop=stop)
        pieces, size = [], 0
        try:
            for chunk in stream:
                if interrupted:
                    raise interrupted[0]
                check()
                samples = chunk.cpu().float().numpy().reshape(-1).copy()
                size += samples.size
                if size > 60 * self._model.sample_rate:
                    raise ValueError("El motor superó 60 s para un fragmento; divide el texto.")
                pieces.append(samples)
            check()
            if interrupted:
                raise interrupted[0]
        finally:
            stop.set()
            finished.set()
            watcher.join()
            # Drain the stopped stream so Pocket joins its decoder thread.
            try:
                for _ in stream:
                    pass
            finally:
                stream.close()
        if not pieces:
            raise ValueError("El motor no devolvió audio.")
        return AudioBuffer(np.concatenate(pieces), self._model.sample_rate)
