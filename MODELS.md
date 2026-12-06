# Models

Weights are never committed. They download on demand from the original repositories and require a Hugging Face account/acceptance of the relevant conditions.

| Option | Model | Approximate download | License | Commercial use |
|---|---|---|---|---|
| `6l` | [kyutai/pocket-tts](https://huggingface.co/kyutai/pocket-tts), `spanish` | 219 MB | CC BY 4.0 with conditions | Yes, attribution required |
| `24l` | kyutai/pocket-tts, `spanish_24l` | 672 MB | CC BY 4.0 with conditions | Yes, attribution required |
| `castellano` | [inferencekey/pocket-tts-spanish-24l-castilian](https://huggingface.co/inferencekey/pocket-tts-spanish-24l-castilian) | 1.3 GB | CC BY 4.0 with conditions | Yes, attribution required |

Access conditions bind the person downloading: no cloning or impersonation without explicit lawful consent; no misinformation, fraud, presentation of generated audio as authentic recordings, or illegal/harmful content. Code licensing and model/data conditions are separate.

The third-party Castilian fine-tune is described as a pilot. Its approximately 12 hours of single-speaker training data are not published, so their provenance cannot be independently checked.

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
