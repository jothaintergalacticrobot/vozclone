# SPDX-License-Identifier: GPL-3.0-only
import numpy as np

from vozclone.audio import AudioBuffer
from vozclone.audio.analysis import estimate_snr, is_clipped, trim_silence
from vozclone.audio.post import deess, limit, measure_lufs, normalize_loudness, postprocess

RATE = 24_000


def tone(db: float, seconds: float = 3.0, freq: float = 997.0) -> AudioBuffer:
    t = np.arange(int(seconds * RATE)) / RATE
    return AudioBuffer((10 ** (db / 20) * np.sin(2 * np.pi * freq * t)).astype("float32"), RATE)


def test_sonoridad_de_un_seno_de_referencia():
    # Un seno de 997 Hz a -20 dBFS de pico mide unos -23 LUFS en mono (BS.1770).
    assert abs(measure_lufs(tone(-20.0)) - (-23.0)) < 0.7


def test_normaliza_al_objetivo():
    out = normalize_loudness(tone(-30.0), -16.0)
    assert abs(measure_lufs(out) - (-16.0)) < 0.7


def test_el_limitador_no_deja_pasar_picos():
    audio = tone(0.0)
    out = limit(audio, ceiling_db=-3.0)
    assert np.abs(out.samples).max() <= 10 ** (-3.0 / 20) * 1.001


def test_deesser_baja_las_sibilantes_y_deja_los_graves():
    t = np.arange(3 * RATE) / RATE
    # La voz real siempre lleva algo de energía en la banda aguda; la ráfaga la supera con creces.
    voz = 0.2 * np.sin(2 * np.pi * 200 * t) + 0.01 * np.sin(2 * np.pi * 6000 * t)
    ess = np.zeros_like(t)
    ess[RATE : RATE + 2400] = 0.5 * np.sin(2 * np.pi * 8000 * t[:2400])
    audio = AudioBuffer((voz + ess).astype("float32"), RATE)
    out = deess(audio)
    burst = slice(RATE, RATE + 2400)
    assert np.abs(out.samples[burst] - voz[burst]).max() < np.abs(ess[burst]).max() * 0.8
    quiet = slice(0, RATE // 2)
    assert np.allclose(out.samples[quiet], audio.samples[quiet], atol=0.02)


def test_postprocess_sin_nada_no_toca_el_audio():
    audio = tone(-20.0)
    assert postprocess(audio, loudness=None, de_esser=False, limiter=False) is audio


def test_recorta_silencios_y_detecta_saturacion():
    silencio = np.zeros(RATE, dtype="float32")
    audio = AudioBuffer(np.concatenate([silencio, tone(-10.0, 1.0).samples, silencio]), RATE)
    assert trim_silence(audio).duration < 1.5
    assert not is_clipped(tone(-10.0))
    assert is_clipped(AudioBuffer(np.ones(100, dtype="float32"), RATE))
    assert estimate_snr(tone(-10.0)) >= 0
