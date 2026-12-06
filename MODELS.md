# Models

Weights are never committed. They download on demand from the original repositories and require a Hugging Face account/acceptance of the relevant conditions.

| Option | Model | Approximate download | License | Commercial use |
|---|---|---|---|---|
| `6l` | [kyutai/pocket-tts](https://huggingface.co/kyutai/pocket-tts), `spanish` | 219 MB | CC BY 4.0 with conditions | Yes, attribution required |
| `24l` | kyutai/pocket-tts, `spanish_24l` | 672 MB | CC BY 4.0 with conditions | Yes, attribution required |
| `castellano` | [inferencekey/pocket-tts-spanish-24l-castilian](https://huggingface.co/inferencekey/pocket-tts-spanish-24l-castilian) | 1.3 GB | CC BY 4.0 with conditions | Yes, attribution required |

Access conditions bind the person downloading: no cloning or impersonation without explicit lawful consent; no misinformation, fraud, presentation of generated audio as authentic recordings, or illegal/harmful content. Code licensing and model/data conditions are separate.

The third-party Castilian fine-tune is described as a pilot. Its approximately 12 hours of single-speaker training data are not published, so their provenance cannot be independently checked.

## Catalan text to speech (fixed voices, no cloning)

| Model | Download | License | Use |
|---|---|---|---|
| [BSC-LT/matxa-tts-v2-ca-central-graphemes](https://huggingface.co/BSC-LT/matxa-tts-v2-ca-central-graphemes) (Matxa-TTS v2, ONNX), revision `c4d3016` | 270 MB | GPL-3.0 (model card) | Catalan speech with 80 built-in voices; default voice 50 |

Matxa does **not** clone voices: it speaks with its built-in voices, trained on FestCat (CC BY-SA 3.0) and OpenSLR 69 (CC BY-SA 4.0). It works on graphemes, so it needs no phonemizer. Numbers are read out automatically (integers, thousands with a dot, decimals with a comma, percentages and euros), agreeing in gender with the next word (“una hora”, “dues hores”; a rule-based guess, extendable through exception lists in `text_ca.py`); ordinals such as “1r” or abbreviations such as “5G” must be written out. Voice to voice with a Catalan target voice transcribes the input audio as Catalan. The multi-accent v2 variant is not used: its license is custom and non-commercial. Measured 2026-12-06 on Apple M1/16 GB (not the reference machine): RTF 0.17–0.19 with a warm model, ONNX on CPU. Voice quality was judged by ear by the holder (voice 50 preferred). Cloning a voice into Catalan (kNN-VC on a Matxa recording) was tested and **not adopted**: with a Castilian reference the result sounds like a foreign accent, and with a Catalan reference the direct Matxa voice still sounded better.

## Voice activity detection and noise reduction (sample preparation)

| Component | Size | License | Use |
|---|---|---|---|
| [Silero VAD v5](https://github.com/snakers4/silero-vad) (ONNX, commit `446da2a`, SHA-256 checked) | 2.2 MB | MIT | Detects how much of a sample is speech; trims by speech instead of by level; gives the noise-reduction step a noise profile |
| Spectral-subtraction noise reduction (own code, `scipy`) | none | GPL-3.0 (this repository) | Optional, off by default: attenuates constant noise (hiss, hum) by at most 15 dB |

Measured 2026-12-06 on Apple M1/16 GB (not the reference machine): VAD RTF 0.004–0.011 on CPU with `onnxruntime` only (no PyTorch). Noise reduction was checked against a known clean original (real speech plus hiss, pink noise or mains hum at 5–20 dB SNR): +3.4 to +9 dB SNR improvement, and ~+10 dB for hum. Limits: it only handles **stationary** noise (not voices, music or traffic); it needs at least 0.3 s without speech to measure the noise and otherwise leaves the audio untouched and says so (continuous speech must never be attenuated as if it were noise); strong reduction can leave artefacts, so listen to the result. If the VAD model cannot be downloaded, preparation falls back to level-based trimming. **Speaker diarization is not implemented** on purpose: it needs automatic speaker comparison, which the holder excluded on 2026-12-06 (see consent rules).

## Transcription (resynthesis workflow)

| Model | Download | License | Use |
|---|---|---|---|
| [Systran/faster-whisper-small](https://huggingface.co/Systran/faster-whisper-small), faster-whisper/CTranslate2 int8 | 484 MB | MIT | Spanish input to text |

Measured 2026-12-06 on Apple M1/16 GB (not the reference machine): transcription RTF 0.20 for 18 seconds excluding load/download; complete-process peak memory 3.3 GB. Whisper small makes errors on uncommon words in the synthetic Sharvard samples ("arcoíris", "espectro", "originado"). A single sample is not a quality evaluation.

## CPU measurements

Apple M1/16 GB, 2026-12-05, 24-second reference, two-sentence text, three seeds. **Not the reference 8 GB laptop.**

| Option | Generation RTF | Voice preparation | Process peak memory |
|---|---|---|---|
| `6l` | 0.25–0.30 | 1.7–1.9 s | 2.2 GB |
| `24l` | 0.72–0.95 | 2.1–2.5 s | 3.2 GB |
| `castellano` | 0.78–0.81 | 2.1 s | 3.2 GB |

RTF is processing seconds per second of audio. Model loading is excluded. First use downloads weights, takes longer and can peak at 4 GB.

## Revisions and pending models

The Castilian config and its transitive `model.safetensors` are both pinned to `283ca276b39f7aec8f58a88a3e07ef386d69e241`. Whisper small is pinned to `536b0662742c02347bc0e980a01041f333bce120`. Spanish `6l`/`24l` configs and their pinned weights come from the locked Pocket TTS version. Changing that package requires repeating the audio/model evaluation.

Automatic speaker comparison and ECAPA-TDNN are excluded by the project’s decision on 2026-12-06. Consent uses an explicit manual review alongside the existing document, one-use phrase, expiry and revocation. No speaker-verification package or model is required.

Direct VC remains pending model selection and CPU validation. [Seed-VC](https://github.com/Plachtaa/seed-vc) declares GPL-3.0 but its upstream repository is archived; it has not been added. Current ASR → TTS is not direct VC. The complete candidate table, approval scope and acceptance gates are in [the remaining evaluation proposal](docs/model-evaluation-proposal.md).

---

# Modelos

Los pesos no van en el repositorio: se descargan al usarlos. Requieren cuenta de Hugging Face y aceptar las condiciones.

| Opción | Modelo | Descarga aprox. | Licencia | Uso comercial |
|---|---|---|---|---|
| `6l` | [kyutai/pocket-tts](https://huggingface.co/kyutai/pocket-tts), `spanish` | 219 MB | CC BY 4.0 con condiciones | Sí, con atribución |
| `24l` | kyutai/pocket-tts, `spanish_24l` | 672 MB | CC BY 4.0 con condiciones | Sí, con atribución |
| `castellano` | [inferencekey/pocket-tts-spanish-24l-castilian](https://huggingface.co/inferencekey/pocket-tts-spanish-24l-castilian) | 1,3 GB | CC BY 4.0 con condiciones | Sí, con atribución |

Condiciones de uso (obligan a quien descargue los pesos): no clonar ni imitar una voz sin consentimiento explícito y legal, no desinformar ni engañar, no presentar audio generado como grabación auténtica y no crear contenido ilegal o dañino.

El ajuste `castellano` es de un tercero, que lo describe como versión piloto. No publica sus datos de entrenamiento (unas 12 h de un solo hablante), así que su procedencia no se puede comprobar.

## Texto a voz en catalán (voces fijas, sin clonación)

| Modelo | Descarga | Licencia | Uso |
|---|---|---|---|
| [BSC-LT/matxa-tts-v2-ca-central-graphemes](https://huggingface.co/BSC-LT/matxa-tts-v2-ca-central-graphemes) (Matxa-TTS v2, ONNX), revisión `c4d3016` | 270 MB | GPL-3.0 (ficha del modelo) | Habla en catalán con 80 voces incluidas; voz predeterminada, la 50 |

Matxa **no clona** voces: habla con las suyas, entrenadas con FestCat (CC BY-SA 3.0) y OpenSLR 69 (CC BY-SA 4.0). Trabaja con letras, así que no necesita fonemizador. Lee los números automáticamente (enteros, miles con punto, decimales con coma, porcentajes y euros), con concordancia de género con la palabra siguiente («una hora», «dues hores»; es una regla aproximada, ampliable con las listas de excepciones de `text_ca.py`); los ordinales como «1r» o siglas como «5G» hay que escribirlos con letras. En voz a voz con una voz de destino catalana, el audio de entrada se transcribe como catalán. No se usa la variante multiacento v2: su licencia es propia y no comercial. Medido el 2026-12-06 en un Apple M1 de 16 GB (no es el equipo de referencia): RTF 0,17–0,19 con el modelo ya cargado, ONNX en CPU. La calidad de las voces la valoró el titular de oído (prefirió la 50). Se probó clonar una voz al catalán (kNN-VC sobre una locución de Matxa) y **no se adopta**: con referencia castellana suena a acento extranjero, y con referencia catalana la voz directa de Matxa seguía sonando mejor.

## Detección de voz y reducción de ruido (preparación de muestras)

| Componente | Tamaño | Licencia | Uso |
|---|---|---|---|
| [Silero VAD v5](https://github.com/snakers4/silero-vad) (ONNX, commit `446da2a`, SHA-256 verificado) | 2,2 MB | MIT | Detecta cuánto de una muestra es voz; recorta por voz y no por nivel; da un perfil de ruido a la reducción de ruido |
| Reducción de ruido por sustracción espectral (código propio, `scipy`) | ninguno | GPL-3.0 (este repositorio) | Opcional y desactivada por defecto: atenúa ruido constante (siseo, zumbido) como mucho 15 dB |

Medido el 2026-12-06 en un Apple M1 de 16 GB (no es el equipo de referencia): RTF del VAD 0,004–0,011 en CPU solo con `onnxruntime` (sin PyTorch). La reducción de ruido se comprobó contra un original limpio conocido (voz real con siseo, ruido rosa o zumbido de red a 5–20 dB de SNR): mejora de +3,4 a +9 dB de SNR, y ~+10 dB con zumbido. Límites: solo trata ruido **estacionario** (no voces, música ni tráfico); necesita al menos 0,3 s sin voz para medir el ruido y, si no los hay, deja el audio intacto y lo avisa (la voz continua nunca debe atenuarse como si fuera ruido); una reducción fuerte puede dejar artefactos, así que conviene escuchar el resultado. Si no se puede descargar el modelo del VAD, la preparación recorta por nivel como antes. **La diarización de hablantes no está implementada** a propósito: exige comparar hablantes automáticamente, algo que el titular excluyó el 2026-12-06 (ver las reglas de consentimiento).

## Transcripción (voz a voz)

| Modelo | Descarga | Licencia | Uso |
|---|---|---|---|
| [Systran/faster-whisper-small](https://huggingface.co/Systran/faster-whisper-small), con faster-whisper (CTranslate2, int8) | 484 MB | MIT | Pasa el audio de entrada a texto en castellano |

Medido el 2026-12-06 en el mismo Apple M1 de 16 GB (no es el equipo de referencia): RTF de transcripción 0,20 con un audio de 18 s (sin contar la carga ni la primera descarga), memoria pico del proceso completo 3,3 GB. Con las muestras sintéticas Sharvard, `small` falla en palabras poco frecuentes («arcoíris», «espectro», «originado»). No es una medida de calidad: es una sola muestra.

## Medidas en CPU

Apple M1 de 16 GB, 2026-12-05, referencia de 24 s, un texto de dos frases, tres semillas. **No es el equipo de referencia** (portátil de 8 GB).

| Opción | RTF de generación | Preparar la voz | Memoria pico del proceso |
|---|---|---|---|
| `6l` | 0,25–0,30 | 1,7–1,9 s | 2,2 GB |
| `24l` | 0,72–0,95 | 2,1–2,5 s | 3,2 GB |
| `castellano` | 0,78–0,81 | 2,1 s | 3,2 GB |

RTF: segundos de proceso por segundo de audio. No incluye la carga del modelo. La primera ejecución usa más memoria (hasta 4 GB) y tarda más porque descarga los pesos.

## Revisiones y modelos pendientes

La configuración castellana y su `model.safetensors` transitivo se fijan a `283ca276b39f7aec8f58a88a3e07ef386d69e241`. Whisper small se fija a `536b0662742c02347bc0e980a01041f333bce120`. Las configuraciones españolas `6l`/`24l` y sus pesos fijados proceden de la versión de Pocket TTS del lock. Cambiar ese paquete exige repetir la evaluación de audio/modelos.

La comparación automática de hablantes y ECAPA-TDNN quedan excluidos por decisión del proyecto del 2026-12-06. El consentimiento usa revisión manual explícita junto con documento, frase de un solo uso, caducidad y revocación. No se requiere ningún paquete ni modelo de verificación de hablantes.

La VC directa sigue pendiente de selección de modelo y validación en CPU. [Seed-VC](https://github.com/Plachtaa/seed-vc) declara GPL-3.0, pero su repositorio original está archivado; no se ha incorporado. El flujo ASR → TTS actual no es VC directa. La tabla completa de candidatos, el alcance de aprobación y las condiciones de aceptación están en [la propuesta de evaluación pendiente](docs/model-evaluation-proposal.md).
