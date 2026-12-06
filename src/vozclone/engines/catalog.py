# SPDX-License-Identifier: GPL-3.0-only
"""Lightweight model identifiers: importing metadata must not load a model runtime."""

from importlib.metadata import version

CASTILIAN_REPO = "inferencekey/pocket-tts-spanish-24l-castilian"
CASTILIAN_REVISION = "283ca276b39f7aec8f58a88a3e07ef386d69e241"


def engine_manifest(model: str) -> dict:
    return {"package": "pocket-tts", "version": version("pocket-tts"), "torch": version("torch"),
            "weights_revision": CASTILIAN_REVISION if model == "castellano" else "pinned-by-package-config"}
