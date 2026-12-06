# SPDX-License-Identifier: GPL-3.0-only
import numpy as np
import pytest
import soxr

from vozclone.audio import AudioBuffer
from vozclone.audio.denoise import reduce_noise
from vozclone.audio.vad import FRAME, RATE, VADUnavailable, segments_from_probabilities, speech_segments
from vozclone.ingest import build_reference, clip_report

FRAME_S = FRAME / RATE


def probs(pattern):
    """'..xx.' → probabilidades: x = voz (0,9), . = silencio (0,05)."""
    return np.array([0.9 if c == "x" else 0.05 for c in pattern], dtype=np.float32)


def test_segments_merge_short_gaps_and_drop_short_blips():
    p = probs("." * 10 + "x" * 20 + "." * 3 + "x" * 20 + "." * 30 + "x" * 2 + "." * 5)
    segments = segments_from_probabilities(p)
    assert len(segments) == 1  # el hueco de ~0,1 s se une; el chasquido de 2 tramas (64 ms) se descarta
    start, end = segments[0]
    assert abs(start - (10 * FRAME_S - 0.06)) < 1e-6 and end > 53 * FRAME_S


def test_segments_hysteresis_keeps_weak_tail_of_a_word():
    p = np.array([0.05] * 5 + [0.9] * 10 + [0.42] * 4 + [0.05] * 10, dtype=np.float32)
    (start, end), = segments_from_probabilities(p, pad=0.0)
    assert abs(end - 19 * FRAME_S) < 1e-6  # los 4 tramos débiles (≥ umbral − 0,15) siguen siendo voz


def load_speech():
    from vozclone.audio.load import load_audio
    from pathlib import Path

    path = Path(__file__).resolve().parents[1] / "voces_ejemplo" / "sharvard_F.mp3"
    if not path.is_file():
        pytest.skip("example voice not available")
    return load_audio(path)


@pytest.fixture(scope="module")
def speech16k():
    a = load_speech()
    s = soxr.resample(a.samples, a.sample_rate, RATE)
    return (s / np.abs(s).max() * 0.5).astype(np.float32)


def test_real_vad_finds_speech_and_ignores_noise_and_tones(speech16k):
    try:
        segments = speech_segments(AudioBuffer(speech16k, RATE))
    except VADUnavailable:
        pytest.skip("Silero VAD is not cached and cannot be downloaded")
    assert sum(e - s for s, e in segments) > 0.8 * len(speech16k) / RATE
    rng = np.random.default_rng(0)
    for signal in (0.1 * rng.standard_normal(RATE * 4), 0.3 * np.sin(2 * np.pi * 220 * np.arange(RATE * 4) / RATE), np.full(RATE * 4, 1e-4)):
        assert speech_segments(AudioBuffer(signal.astype(np.float32), RATE)) == []


def snr(reference, signal):
    return 10 * np.log10(np.sum(reference ** 2) / np.sum((signal - reference) ** 2))


def test_noise_reduction_improves_snr_against_the_clean_original(speech16k):
    lead = np.zeros(2 * RATE, dtype=np.float32)
    clean = np.concatenate([lead, speech16k, lead])
    rng = np.random.default_rng(1)
    t = np.arange(len(clean)) / RATE
    hum = rng.standard_normal(len(clean)) * 0.3 + np.sin(2 * np.pi * 50 * t) + 0.5 * np.sin(2 * np.pi * 150 * t)
    noise = hum / np.std(hum) * np.sqrt(np.mean(speech16k ** 2)) / 10 ** (10 / 20)  # SNR de entrada: 10 dB
    noisy = (clean + noise).astype(np.float32)
    speech = [(2.0, 2.0 + len(speech16k) / RATE)]  # tramos de voz conocidos: no depende del VAD
    cleaned = reduce_noise(AudioBuffer(noisy, RATE), speech)
    assert cleaned.samples.shape == noisy.shape and np.isfinite(cleaned.samples).all()
    assert snr(clean, cleaned.samples) > snr(clean, noisy) + 3.0


def test_noise_reduction_leaves_clean_and_unusable_audio_alone():
    silent = AudioBuffer(np.zeros(RATE, dtype=np.float32), RATE)
    assert reduce_noise(silent, None) is silent
    tone = AudioBuffer((0.3 * np.sin(np.arange(RATE) / 9)).astype(np.float32), RATE)
    assert reduce_noise(tone, [(0.0, 1.0)]) is tone  # sin tramos sin voz ni silencio fiable


def test_ingest_reports_speech_and_warns_about_clips_without_voice(speech16k):
    voice = AudioBuffer(speech16k, RATE)
    try:
        report = clip_report(voice)
    except Exception as error:  # pragma: no cover
        pytest.skip(str(error))
    if not report["vad"]:
        pytest.skip("Silero VAD is not available")
    assert report["speech_seconds"] > 10
    tone = AudioBuffer((0.3 * np.sin(2 * np.pi * 220 * np.arange(RATE * 4) / RATE)).astype(np.float32), RATE)
    _, warnings = build_reference([(voice, True), (tone, True)])
    assert any(w.startswith("Muestra 2: no se detecta voz") for w in warnings)
    assert not any(w.startswith("Muestra 1") for w in warnings)
    # Voz continua sin pausas: no hay fondo que medir, así que NO se toca la voz y se avisa.
    _, warnings = build_reference([(voice, True)], denoise=True)
    assert any("no hay un tramo sin voz" in w for w in warnings)
    assert not any("Se ha reducido el ruido de fondo" in w for w in warnings)
    # Con 2 s de fondo antes y después, sí se reduce.
    rng = np.random.default_rng(3)
    hiss = (0.01 * rng.standard_normal(2 * RATE)).astype(np.float32)
    _, warnings = build_reference([(AudioBuffer(np.concatenate([hiss, speech16k, hiss]), RATE), True)], denoise=True)
    assert any("Se ha reducido el ruido de fondo" in w for w in warnings)


def test_continuous_speech_is_never_attenuated_as_if_it_were_noise(speech16k):
    audio = AudioBuffer(speech16k, RATE)
    assert reduce_noise(audio, [(0.0, len(speech16k) / RATE)]) is audio
