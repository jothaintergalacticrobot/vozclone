# SPDX-License-Identifier: GPL-3.0-only
from datetime import date, timedelta

import numpy as np
import pytest

from vozclone.audio import AudioBuffer
from vozclone.script import apply_dictionary, close_sentence, parse_block
from vozclone.voices import ConsentError, VoiceLibrary, new_consent_phrase, phrase_similarity


def clip(seconds=3.0, rate=24_000):
    t = np.arange(int(seconds * rate)) / rate
    return AudioBuffer((0.2 * np.sin(2 * np.pi * 220 * t)).astype("float32"), rate)


@pytest.fixture
def library(tmp_path):
    examples = tmp_path / "ejemplos"
    examples.mkdir()
    (examples / "sharvard_F.mp3").write_bytes(b"x")
    return VoiceLibrary(tmp_path / "voices", examples)


def draft(library):
    return library.create_draft(name="Mi voz", gender="f", language="Castellano", note="", source="grabación propia",
                                reference=clip(), transcript="hola")


def consent(library, voice, heard=None, expires=None):
    challenge = library.issue_challenge(voice.id, "Ana Pérez")
    phrase = challenge["phrase"]
    return library.register_consent(voice.id, holder="Ana Pérez", scope="Pruebas personales",
                                    expires=expires or date.today() + timedelta(days=30), document=b"%PDF firmado",
                                    document_name="c.pdf", phrase=phrase, phrase_audio=clip(), phrase_heard=heard or phrase,
                                    challenge_id=challenge["id"], manual_reviewed=True)


def test_una_voz_nueva_no_se_puede_usar(library):
    voice = draft(library)
    assert library.get(voice.id).state[0] == "pendiente"
    with pytest.raises(ConsentError):
        library.reference_for_use(voice.id)


def test_con_consentimiento_vigente_se_usa(library):
    voice = consent(library, draft(library))
    assert voice.state[0] == "registrado"
    audio, text = library.reference_for_use(voice.id)
    assert audio.duration > 2 and text == "hola"


def test_frase_que_no_coincide_deja_la_voz_pendiente(library):
    voice = consent(library, draft(library), heard="buenos días a todos")
    assert voice.state[0] == "pendiente"
    with pytest.raises(ConsentError):
        library.reference_for_use(voice.id)


def test_sin_el_codigo_final_no_se_verifica(library):
    draft_voice = draft(library)
    challenge = library.issue_challenge(draft_voice.id, "Ana Pérez")
    phrase = challenge["phrase"]
    sin_codigo = phrase.rsplit("Mi código", 1)[0]
    voice = library.register_consent(draft_voice.id, holder="Ana Pérez", scope="x", expires=date.today() + timedelta(days=9),
                                     document=b"d", document_name="c.pdf", phrase=phrase, phrase_audio=clip(),
                                     phrase_heard=sin_codigo, challenge_id=challenge["id"], manual_reviewed=True)
    assert voice.state[0] == "pendiente" and "código" in voice.state[1]


def test_consentimiento_caducado_y_revocado_bloquean(library):
    voice = consent(library, draft(library))
    voice.consent["expires"] = (date.today() - timedelta(days=1)).isoformat()
    library._save(voice)
    assert library.get(voice.id).state[0] == "caducado"
    voice.consent["expires"] = (date.today() + timedelta(days=5)).isoformat()
    library._save(voice)
    library.revoke(voice.id)
    assert library.get(voice.id).state[0] == "revocado"
    with pytest.raises(ConsentError):
        library.reference_for_use(voice.id)


def test_no_acepta_caducidad_pasada_ni_falta_de_documento(library):
    voice = draft(library)
    with pytest.raises(ValueError):
        consent(library, voice, expires=date.today())
    with pytest.raises(ValueError):
        library.register_consent(voice.id, holder="A", scope="x", expires=date.today() + timedelta(days=3), document=b"",
                                 document_name="c.pdf", phrase="p", phrase_audio=clip(), phrase_heard="p")


def test_las_voces_de_ejemplo_son_libres_y_no_se_borran(library):
    example = library.get("ejemplo-mujer")
    assert example.state[0] == "libre" and example.usable
    with pytest.raises(ValueError):
        library.delete("ejemplo-mujer")


def test_borrar_una_voz_quita_su_carpeta(library):
    voice = draft(library)
    library.delete(voice.id)
    assert voice.id not in [v.id for v in library.list()]


def test_frase_de_consentimiento_cambia_cada_vez():
    assert new_consent_phrase("Ana") != new_consent_phrase("Ana")
    assert phrase_similarity("Hola, mundo.", "hola mundo") > 0.9


def test_pausas_diccionario_y_cierre():
    segments, warnings = parse_block("Hola [pausa 1,5s] adiós [énfasis] ya", [("adiós", "adiós")])
    assert [s.kind for s in segments] == ["text", "pause", "text"]
    assert segments[1].seconds == 1.5 and segments[0].text == "Hola."
    assert "énfasis" in warnings[0]
    assert close_sentence("¿Qué tal?") == "¿Qué tal?"
    assert apply_dictionary("Kyutai es Kyutai", [("kyutai", "kiútai")]) == "kiútai es kiútai"
    assert parse_block("[pausa 99s]")[0][0].seconds == 5.0
