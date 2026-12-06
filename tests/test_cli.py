# SPDX-License-Identifier: GPL-3.0-only
import pytest

from vozclone.cli import MODEL_NAMES, main
from vozclone.engines.pocket import MODELS


def test_los_modelos_de_la_cli_existen():
    assert set(MODEL_NAMES) == set(MODELS)


def test_no_pisa_una_salida_existente(tmp_path):
    out = tmp_path / "s.wav"
    out.write_bytes(b"x")
    with pytest.raises(SystemExit, match="Ya existe"):
        main(["tts", "--texto", "hola", "--ref", "no.wav", "--salida", str(out)])
    assert out.read_bytes() == b"x"


def test_vc_no_pisa_una_salida_existente(tmp_path):
    out = tmp_path / "s.wav"
    out.write_bytes(b"x")
    with pytest.raises(SystemExit, match="Ya existe"):
        main(["vc", "--entrada", "a.wav", "--ref", "r.wav", "--salida", str(out)])
    assert out.read_bytes() == b"x"


def test_close_sentence():
    from vozclone.cli import close_sentence

    assert close_sentence(" hola ") == "hola."
    assert close_sentence("¿Qué tal?") == "¿Qué tal?"
