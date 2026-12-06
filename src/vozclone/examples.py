# SPDX-License-Identifier: GPL-3.0-only
"""Dónde están las dos voces de ejemplo (Sharvard), tanto en el repositorio como en una instalación del paquete."""
from pathlib import Path

_HERE = Path(__file__).resolve().parent


def examples_dir() -> Path:
    """`vozclone/voces_ejemplo` si el paquete se instaló con ellas (rueda); si no, `voces_ejemplo/` del repositorio."""
    packaged = _HERE / "voces_ejemplo"
    return packaged if packaged.is_dir() else _HERE.parents[1] / "voces_ejemplo"
