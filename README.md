# vozclone

> **Non-profit project, made only to learn about the subject. Still under development, but in principle a functional beta.** vozclone is a personal learning project. It has no commercial purpose, comes with no warranty and is not a finished product.
>
> **Language:** English first · [Español más abajo](#vozclone--español)

Local voice cloning that runs on an ordinary computer **without a GPU** (CPU first, 8 GB of RAM as the target). It does text to speech and voice to voice (transcribe + resynthesise), with a local web interface in **English and Spanish** (selector `ES | EN` in the top bar). Everything is generated on your own computer; nothing is uploaded anywhere. Licence: GPL-3.0-only.

## Screenshots

The interface is dark, local and bilingual (`ES | EN` in the top bar). Click an image to see it full size.

![Text studio: script, voice, quality profile and generated waveform](docs/img/studio-en.png)

| Voices and consent | Prepare a voice | Voice to voice | Spanish interface |
|---|---|---|---|
| [![My voices](docs/img/voices-en.png)](docs/img/voices-en.png) | [![Prepare voice](docs/img/prepare-en.png)](docs/img/prepare-en.png) | [![Voice to voice](docs/img/voice-to-voice-en.png)](docs/img/voice-to-voice-en.png) | [![Estudio de texto](docs/img/studio-es.png)](docs/img/studio-es.png) |

## What it does

- **Text to speech** with [Pocket TTS](https://huggingface.co/kyutai/pocket-tts) (Kyutai): write a script in blocks, choose a voice, generate WAV audio. Optional pauses (`[pausa 1s]`), pronunciation dictionary, loudness normalisation (web −16, social −14, broadcast −23 LUFS), limiter and de-esser.
- **Voice to voice:** your audio is transcribed with Whisper (`small`) and said again with the target voice. The words are kept; the original intonation and rhythm are not.
- **Voice library with consent records:** a voice is usable only if it has a registered free licence or a registered consent from its holder. See the [consent guide](docs/CONSENT.md).
- Spanish (Spain) is the main language and can be cloned. **Catalan** works with a built-in voice ([Matxa-TTS v2](https://huggingface.co/BSC-LT/matxa-tts-v2-ca-central-graphemes), GPL-3.0, trained on CC BY-SA data): it does not clone voices, but it reads numbers aloud. The interface is available in Spanish, English and Catalan.

## Requirements

- macOS, Linux or Windows; Python 3.12 (installed for you by `uv`).
- About 4 GB of free disk for the Python environment and, depending on the model, 0.2–1.3 GB of weights, plus 0.5 GB for Whisper.
- 8 GB of RAM is the design target. **It has only been measured on an Apple M1 with 16 GB**; see [docs/hardware.md](docs/hardware.md).
- A free [Hugging Face](https://huggingface.co) account, to accept the model conditions (see below).

## Install

1. Install [uv](https://docs.astral.sh/uv/getting-started/installation/).
2. In this folder run `./install.sh` (macOS/Linux) or `install.bat` (Windows).
3. **Models.** Open the model pages listed in [MODELS.md](MODELS.md), accept their conditions with your own Hugging Face account, and log in once with your own account (`uv run hf auth login`). The token is stored by Hugging Face in your home folder, **never in this project**. Never paste a token into a file of this repository, an issue or a commit.

## Start

```sh
./run.sh            # macOS / Linux
run.bat             # Windows
# or: uv run --locked voz web
```

It opens <http://127.0.0.1:8765>. The server only listens on your own computer. The first generation is slower because the model is downloaded and loaded. Use the `ES | EN` selector to change the interface language.

Command line:

```sh
uv run --locked voz tts --modelo 6l --texto "Hola, esto es una prueba." --voz ejemplo-mujer --salida salidas/hola.wav
uv run --locked voz vc --entrada mi_audio.wav --voz ejemplo-hombre --salida salidas/convertido.wav
```

`--modelo` is `6l` (fast), `24l` or `castellano` (best Peninsular accent). Full walkthrough in the [user guide](docs/GUIDE.md).

## Example voices and your own voices

Two example voices (one male, one female; synthetic audio from the Sharvard corpus, CC BY 3.0) are included so you can try the tool. **To use any other voice you must have the holder’s consent**, and you create it from the interface: *Prepare voice* → *My voices* → *Register consent*. Step by step in [docs/CONSENT.md](docs/CONSENT.md). Read [RESPONSIBLE_USE.md](RESPONSIBLE_USE.md) first.

## Limitations (honest list)

- Voice to voice is transcription plus resynthesis: it does not keep the original intonation. Whisper `small` can misread uncommon words; correct the text before converting.
- Questions can end with a rising Latin-American-sounding intonation; the tool closes sentences with a full stop to avoid it.
- Not measured on an 8 GB computer. Not validated on Windows beyond the CI configuration.
- The consent register is a record, **not** a legal verification of identity or signature.

## Tests

```sh
uv run --locked pytest -q
uv run --locked ruff check src tests scripts
```

## Credits and licences

Code: GPL-3.0-only ([LICENSE](LICENSE)). Models, datasets and dependencies, with their licences and required attributions: [CREDITS.md](CREDITS.md) and [MODELS.md](MODELS.md).

---

# vozclone — Español

> **Proyecto sin ánimo de lucro, hecho solo para aprender sobre el tema. Aún en desarrollo, pero en principio es una beta funcional.** vozclone es un proyecto personal de aprendizaje. No tiene fin comercial, no ofrece garantías y no es un producto terminado.

Clonación de voz local que funciona en un ordenador corriente **sin GPU** (primero CPU, con 8 GB de RAM como objetivo). Hace texto a voz y voz a voz (transcribir y volver a sintetizar), con una interfaz web local en **español e inglés** (selector `ES | EN` en la barra superior). Todo se genera en tu ordenador; no se sube nada a ningún sitio. Licencia: GPL-3.0-only.

## Capturas

La interfaz es oscura, local y bilingüe (`ES | EN` en la barra superior). Pulsa una imagen para verla a tamaño completo.

![Estudio de texto: guion, voz, perfil de calidad y forma de onda generada](docs/img/studio-es.png)

| Voces y consentimiento | Preparar una voz | Voz a voz | Interfaz en inglés |
|---|---|---|---|
| [![Mis voces](docs/img/voices-en.png)](docs/img/voices-en.png) | [![Preparar voz](docs/img/prepare-en.png)](docs/img/prepare-en.png) | [![Voz a voz](docs/img/voice-to-voice-en.png)](docs/img/voice-to-voice-en.png) | [![Text studio](docs/img/studio-en.png)](docs/img/studio-en.png) |

## Qué hace

- **Texto a voz** con [Pocket TTS](https://huggingface.co/kyutai/pocket-tts) (Kyutai): escribes el guion por bloques, eliges una voz y generas audio WAV. Admite pausas (`[pausa 1s]`), diccionario de pronunciación, normalización de sonoridad (web −16, redes −14, emisión −23 LUFS), limitador y de-esser.
- **Voz a voz:** tu audio se transcribe con Whisper (`small`) y se vuelve a decir con la voz de destino. Se conservan las palabras; no la entonación ni el ritmo originales.
- **Biblioteca de voces con registro de consentimiento:** una voz solo se puede usar si tiene licencia libre registrada o el consentimiento registrado de su titular. Consulta la [guía de consentimiento](docs/CONSENT.md).
- El español de España es el idioma principal y se puede clonar. El **catalán** funciona con una voz incluida ([Matxa-TTS v2](https://huggingface.co/BSC-LT/matxa-tts-v2-ca-central-graphemes), GPL-3.0, entrenada con datos CC BY-SA): no clona voces, pero lee los números en voz alta. La interfaz está en español, inglés y catalán.

## Requisitos

- macOS, Linux o Windows; Python 3.12 (lo instala `uv`).
- Unos 4 GB libres para el entorno de Python y, según el modelo, 0,2–1,3 GB de pesos, más 0,5 GB de Whisper.
- 8 GB de RAM es el objetivo de diseño. **Solo se ha medido en un Apple M1 con 16 GB**; consulta [docs/hardware.md](docs/hardware.md).
- Una cuenta gratuita de [Hugging Face](https://huggingface.co) para aceptar las condiciones de los modelos (más abajo).

## Instalación

1. Instala [uv](https://docs.astral.sh/uv/getting-started/installation/).
2. En esta carpeta ejecuta `./install.sh` (macOS/Linux) o `install.bat` (Windows).
3. **Modelos.** Abre las páginas de los modelos que aparecen en [MODELS.md](MODELS.md), acepta sus condiciones con tu propia cuenta de Hugging Face e inicia sesión una vez con tu cuenta (`uv run hf auth login`). El token lo guarda Hugging Face en tu carpeta personal, **nunca en este proyecto**. No pegues nunca un token en un archivo de este repositorio, en una incidencia ni en un commit.

## Arranque

```sh
./run.sh            # macOS / Linux
run.bat             # Windows
# o: uv run --locked voz web
```

Se abre <http://127.0.0.1:8765>. El servidor solo escucha en tu propio ordenador. La primera generación tarda más porque se descarga y se carga el modelo. Con el selector `ES | EN` cambias el idioma de la interfaz.

Línea de órdenes:

```sh
uv run --locked voz tts --modelo 6l --texto "Hola, esto es una prueba." --voz ejemplo-mujer --salida salidas/hola.wav
uv run --locked voz vc --entrada mi_audio.wav --voz ejemplo-hombre --salida salidas/convertido.wav
```

`--modelo` es `6l` (rápido), `24l` o `castellano` (mejor acento peninsular). Recorrido completo en la [guía de uso](docs/GUIDE.md).

## Voces de ejemplo y voces propias

Se incluyen dos voces de ejemplo (una de hombre y otra de mujer; audio sintético del corpus Sharvard, CC BY 3.0) para probar la herramienta. **Para usar cualquier otra voz necesitas el consentimiento de su titular**, y se crea desde la interfaz: *Preparar voz* → *Mis voces* → *Registrar consentimiento*. Paso a paso en [docs/CONSENT.md](docs/CONSENT.md). Lee antes [RESPONSIBLE_USE.md](RESPONSIBLE_USE.md).

## Limitaciones (lista honesta)

- Voz a voz es transcripción más resíntesis: no conserva la entonación original. Whisper `small` puede leer mal palabras poco comunes; corrige el texto antes de convertir.
- Las preguntas pueden acabar con una entonación ascendente de sonido latinoamericano; la herramienta cierra las frases con punto para evitarlo.
- No se ha medido en un ordenador de 8 GB. No está validado en Windows más allá de la configuración de CI.
- El registro de consentimiento es un registro, **no** una verificación legal de identidad ni de firma.

## Pruebas

```sh
uv run --locked pytest -q
uv run --locked ruff check src tests scripts
```

## Créditos y licencias

Código: GPL-3.0-only ([LICENSE](LICENSE)). Modelos, datasets y dependencias, con sus licencias y atribuciones obligatorias: [CREDITS.md](CREDITS.md) y [MODELS.md](MODELS.md).
