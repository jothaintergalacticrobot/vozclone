# SPDX-License-Identifier: GPL-3.0-only
import re
import ast
from pathlib import Path

import numpy as np
import pytest
import soundfile as sf

from vozclone.audio import AudioBuffer, export_audio, load_audio

ROOT = Path(__file__).resolve().parents[1]


def tone(rate=24_000, amplitude=0.5, seconds=1.0):
    t = np.arange(int(rate * seconds)) / rate
    return AudioBuffer((amplitude * np.sin(2 * np.pi * 440 * t)).astype(np.float32), rate)


def test_exporta_wav_48k_24_bits(tmp_path):
    path = export_audio(tone(), tmp_path / "a.wav")
    info = sf.info(path)
    assert (info.samplerate, info.channels, info.subtype) == (48_000, 1, "PCM_24")
    assert info.duration == pytest.approx(1.0, abs=0.01)


def test_atenua_picos_y_no_amplifica(tmp_path):
    loud = load_audio(export_audio(tone(amplitude=1.5), tmp_path / "fuerte.wav"))
    quiet = load_audio(export_audio(tone(amplitude=0.1), tmp_path / "flojo.wav"))
    assert abs(loud.samples).max() == pytest.approx(10 ** (-1 / 20), abs=1e-3)
    assert abs(quiet.samples).max() == pytest.approx(0.1, abs=1e-3)


def test_no_sobrescribe_sin_permiso(tmp_path):
    path = export_audio(tone(), tmp_path / "a.wav")
    with pytest.raises(FileExistsError):
        export_audio(tone(), path)
    export_audio(tone(), path, overwrite=True)
    assert list(tmp_path.iterdir()) == [path]


@pytest.mark.parametrize("samples", [np.array([]), np.array([np.nan]), np.zeros((2, 2))])
def test_rechaza_audio_invalido(samples):
    with pytest.raises(ValueError):
        AudioBuffer(samples, 24_000)


def test_mezcla_a_mono(tmp_path):
    stereo = np.column_stack([np.full(100, 0.5), np.zeros(100)])
    sf.write(tmp_path / "e.wav", stereo, 48_000)
    assert load_audio(tmp_path / "e.wav").samples == pytest.approx(0.25, abs=1e-3)


def test_solo_export_escribe_audio():
    # Búsqueda de texto: detecta las formas habituales, no cualquier truco.
    writers = re.compile(r"\b(sf|soundfile)\.write\(|torchaudio\.save|wavfile\.write")
    def writes(path):
        source = path.read_text(encoding="utf-8")
        if writers.search(source):
            return True
        for node in ast.walk(ast.parse(source)):
            if not isinstance(node, ast.Call) or not isinstance(node.func, ast.Attribute):
                continue
            if node.func.attr not in ("SoundFile", "open"):
                continue
            if not isinstance(node.func.value, ast.Name) or node.func.value.id not in ("sf", "soundfile", "wave"):
                continue
            mode = next((kw.value for kw in node.keywords if kw.arg == "mode"),
                        node.args[1] if len(node.args) > 1 else ast.Constant("r"))
            if not isinstance(mode, ast.Constant) or mode.value not in ("r", "rb"):
                return True
        return False
    offenders = [
        p.relative_to(ROOT).as_posix()
        for folder in ("src", "scripts")
        for p in (ROOT / folder).rglob("*.py")
        if writes(p)
    ]
    assert offenders == ["src/vozclone/audio/export.py"]
