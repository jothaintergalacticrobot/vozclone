# SPDX-License-Identifier: GPL-3.0-only
from pathlib import Path

import numpy as np
import pytest

from vozclone.engines import matxa
from vozclone.engines.matxa import MatxaEngine, SYMBOLS, text_to_ids


def test_vocabulary_matches_model_size():
    # Tabla idéntica a la del modelo: 199 posiciones, con el apóstrofo repetido dentro de la lista IPA.
    # No se deduplica: los identificadores dependen de la posición.
    assert SYMBOLS[0] == "_" and len(SYMBOLS) == 199 and len(set(SYMBOLS)) == 198
    assert SYMBOLS.index(" ") == 1 + matxa._PUNCTUATION.index(" ")


def test_ids_have_blank_between_symbols_and_lowercase():
    ids = text_to_ids("  Bon   DIA ")
    assert ids[0] == 0 and ids[1::2] == [SYMBOLS.index(c) for c in "bon dia"] and set(ids[0::2]) == {0}


def test_catalan_accents_are_accepted():
    assert len(text_to_ids("l·l és això, però també òptim")) > 1


def test_digits_and_unknown_characters_are_rejected_with_clear_message():
    with pytest.raises(ValueError, match="números con letras"):
        text_to_ids("Tinc 3 gats")
    with pytest.raises(ValueError, match="Carácter no admitido"):
        text_to_ids("hola @")
    with pytest.raises(ValueError, match="No hay texto"):
        text_to_ids("   ")


def test_speaker_range_is_validated():
    engine = MatxaEngine.__new__(MatxaEngine)
    engine.set_speaker(0)
    engine.set_speaker(79)
    for bad in (-1, 80):
        with pytest.raises(ValueError):
            engine.set_speaker(bad)


def test_real_synthesis_if_weights_are_cached(monkeypatch):
    monkeypatch.setenv("HF_HUB_OFFLINE", "1")
    from huggingface_hub import hf_hub_download
    from huggingface_hub.errors import LocalEntryNotFoundError

    from vozclone.engines.catalog import MATXA_ONNX, MATXA_REPO, MATXA_REVISION

    try:  # solo la ausencia de los pesos se trata como «omitida»
        weights = hf_hub_download(MATXA_REPO, MATXA_ONNX, revision=MATXA_REVISION)
    except LocalEntryNotFoundError:
        pytest.skip("Matxa weights are not cached")
    engine = MatxaEngine(Path(weights))  # un modelo dañado o un error de ONNX Runtime SÍ debe hacer fallar la prueba
    audio = engine.synthesize("Bon dia, com estàs?", seed=1)
    assert audio.sample_rate == 22050 and 1.0 < audio.duration < 8.0
    assert np.isfinite(audio.samples).all() and 0.02 < np.abs(audio.samples).max() <= 1.0


# --- integración con la biblioteca de voces y la interfaz web -------------------------------------

def test_catalan_voice_is_a_free_builtin_without_reference(tmp_path):
    from vozclone.voices import VoiceLibrary

    library = VoiceLibrary(tmp_path)  # sin carpeta de ejemplos, la voz catalana sigue incluida
    voice = library.get("catala-50")
    assert voice.engine == "matxa" and voice.speaker == 50 and voice.language == "Català"
    assert voice.state[0] == "libre" and voice.usable and "CC BY-SA" in voice.license
    assert library.reference_for_use("catala-50") == (None, "")
    with pytest.raises(ValueError):
        library.delete("catala-50")
    with library.export_guard("catala-50"):
        pass


def test_web_job_with_catalan_voice_uses_matxa_engine(tmp_path):
    import time
    from fastapi.testclient import TestClient
    from vozclone.audio import AudioBuffer
    from vozclone.web.app import build_services, create_app

    calls = []

    class FakeMatxa:
        def set_speaker(self, speaker):
            calls.append(("speaker", speaker))

        def synthesize(self, text, *, seed, check=None):
            return AudioBuffer((0.2 * np.sin(np.arange(11_025) / 5)).astype("float32"), 22_050)

    services = build_services(tmp_path / "voices", tmp_path / "salidas", None,
                              tts_factory=lambda model: (calls.append(("model", model)) or FakeMatxa()))
    services.engines._idle = 0
    with TestClient(create_app(services), base_url="http://127.0.0.1:8765") as client:
        job = client.post("/api/jobs/tts", json={"blocks": ["Bon dia."], "voice": "catala-50", "profile": "quality"}).json()
        for _ in range(300):
            data = client.get(f"/api/jobs/{job['id']}").json()
            if data["state"] in ("terminado", "error", "cancelado"):
                break
            time.sleep(0.02)
        assert data["state"] == "terminado", data
        assert ("model", "matxa") in calls and ("speaker", 50) in calls
        assert data["result"]["model"] == "matxa"
        estimate = client.post("/api/jobs/estimate", json={"blocks": ["Bon dia."], "voice": "catala-50"})
        assert estimate.status_code == 200


# --- cifras en catalán ----------------------------------------------------------------------------

@pytest.mark.parametrize("number, words", [
    (0, "zero"), (1, "un"), (16, "setze"), (20, "vint"), (21, "vint-i-un"), (29, "vint-i-nou"), (30, "trenta"),
    (45, "quaranta-cinc"), (100, "cent"), (101, "cent un"), (200, "dos-cents"), (999, "nou-cents noranta-nou"),
    (1000, "mil"), (2000, "dos mil"), (12_000, "dotze mil"), (1999, "mil nou-cents noranta-nou"),
    (2026, "dos mil vint-i-sis"), (21_000, "vint-i-un mil"), (1_000_000, "un milió"),
    (2_500_000, "dos milions cinc-cents mil"), (1_000_000_000, "mil milions"), (3_000_000_001, "tres mil milions un"),
])
def test_catalan_cardinals(number, words):
    from vozclone.text_ca import cardinal

    assert cardinal(number) == words


def test_numbers_inside_text_are_normalized():
    from vozclone.text_ca import normalize_numbers

    assert normalize_numbers("Tinc 3 gats i 12.000 abelles.") == "Tinc tres gats i dotze mil abelles."
    assert normalize_numbers("Fa 3,5 graus") == "Fa tres coma cinc graus"
    assert normalize_numbers("Un 25 % més") == "Un vint-i-cinc per cent més"
    assert normalize_numbers("Val 1 € o 20€.") == "Val un euro o vint euros."
    assert normalize_numbers("el 0,05") == "el zero coma zero cinc"
    assert normalize_numbers("Any 2026.") == "Any dos mil vint-i-sis."
    # Lo que no entiende se deja tal cual para que el motor avise.
    assert normalize_numbers("el 1r premi i el 5G") == "el 1r premi i el 5G"
    assert normalize_numbers("1.000.000.000.000") == "1.000.000.000.000"


def test_engine_reads_digits_but_still_rejects_what_it_cannot_read():
    engine = MatxaEngine.__new__(MatxaEngine)
    engine._speaker = 50

    class Session:
        def run(self, _, inputs):
            self.ids = inputs["x"][0].tolist()
            return None, np.zeros((1, 2205), dtype=np.float32) + 0.1

    import threading
    engine._session, engine._lock = Session(), threading.Lock()
    engine.synthesize("Tinc 3 gats.", seed=1)
    heard = "".join(SYMBOLS[i] for i in engine._session.ids[1::2])
    assert heard == "tinc tres gats."
    with pytest.raises(ValueError, match="números con letras"):
        engine.synthesize("el 1r premi", seed=1)


@pytest.mark.parametrize("text, spoken", [
    ("1 hora", "una hora"), ("2 hores", "dues hores"), ("1 dia", "un dia"), ("2 dies", "dos dies"),
    ("21 vegades", "vint-i-una vegades"), ("200 persones", "dues-centes persones"),
    ("122 hores", "cent vint-i-dues hores"), ("1 problema", "un problema"), ("1 mà", "una mà"),
    ("3 nits", "tres nits"), ("1 euro", "un euro"), ("2.000 dones", "dues mil dones"),
    ("2 grans cases", "dues grans cases"), ("2 altres hores", "dues altres hores"), ("1 gran dia", "un gran dia"),
    ("5.000.000 persones", "cinc milions de persones"), ("1.000.000 euros", "un milió d'euros"),
    ("2.500.000 persones", "dos milions cinc-centes mil persones"), ("el 1", "el un"),
])
def test_numbers_agree_in_gender_with_the_noun(text, spoken):
    from vozclone.text_ca import normalize_numbers

    assert normalize_numbers(text) == spoken
