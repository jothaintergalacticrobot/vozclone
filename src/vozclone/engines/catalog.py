# SPDX-License-Identifier: GPL-3.0-only
"""Lightweight model identifiers: importing metadata must not load a model runtime."""

from importlib.metadata import version

CASTILIAN_REPO = "inferencekey/pocket-tts-spanish-24l-castilian"
CASTILIAN_REVISION = "283ca276b39f7aec8f58a88a3e07ef386d69e241"

# Matxa-TTS v2 catalán (GPL-3.0). Revisión fijada: los pesos de terceros pueden cambiar sin avisar.
MATXA_REPO = "BSC-LT/matxa-tts-v2-ca-central-graphemes"
MATXA_REVISION = "c4d30164239fbf9525b1fdc2adb3af637d2fe275"
MATXA_ONNX = "matxa_v2_graphemes_10_steps_wavenext.onnx"


def engine_manifest(model: str) -> dict:
    if model == "matxa":
        return {"package": "matxa-tts-v2", "onnxruntime": version("onnxruntime"), "weights_revision": MATXA_REVISION}
    return {"package": "pocket-tts", "version": version("pocket-tts"), "torch": version("torch"),
            "weights_revision": CASTILIAN_REVISION if model == "castellano" else "pinned-by-package-config"}
