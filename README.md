# vozclone

> **Non-profit project, made only to learn about the subject. Still under development, but in principle a functional beta.** vozclone is a personal learning project. It has no commercial purpose, comes with no warranty and is not a finished product.
>
> **Language:** English first · [Español más abajo](#vozclone--español)

Local voice cloning that runs on an ordinary computer **without a GPU** (CPU first, 8 GB of RAM as the target). It does text to speech and voice to voice (transcribe + resynthesise), with a local web interface in **Spanish, English and Catalan** (selector `ES | EN | CA` in the top bar). Everything is generated on your own computer; nothing is uploaded anywhere. Licence: GPL-3.0-only.

## Screenshots

The interface is dark, local and available in three languages (`ES | EN | CA` in the top bar). Click an image to see it full size.

![Text studio: script, voice, quality profile and generated waveform](docs/img/studio-en.png)

| Voices and consent | Prepare a voice | Voice to voice | Spanish interface |
|---|---|---|---|
| [![My voices](docs/img/voices-en.png)](docs/img/voices-en.png) | [![Prepare voice](docs/img/prepare-en.png)](docs/img/prepare-en.png) | [![Voice to voice](docs/img/voice-to-voice-en.png)](docs/img/voice-to-voice-en.png) | [![Estudio de texto](docs/img/studio-es.png)](docs/img/studio-es.png) |

## What it does

- **Text to speech** with [Pocket TTS](https://huggingface.co/kyutai/pocket-tts) (Kyutai): write a script in blocks, choose a voice, generate WAV audio. Optional pauses (`[pausa 1s]`), pronunciation dictionary, loudness normalisation (web −16, social −14, broadcast −23 LUFS), limiter and de-esser.
- **Voice to voice:** your audio is transcribed with Whisper (`small`) and said again with the target voice. The words are kept; the original intonation and rhythm are not.
- **Voice library with consent records:** a voice is usable only if it has a registered free licence or a registered consent from its holder. See the [consent guide](docs/CONSENT.md).
- **Voice preparation:** when you build a voice from your own recordings, speech detection ([Silero VAD](https://github.com/snakers4/silero-vad), MIT) trims each sample to where you actually speak, warns about samples with little or no speech, and offers an optional, conservative background-noise reduction.
- Spanish (Spain) is the main language and can be cloned. **[Catalan](#catalan)** works with a built-in voice and also in voice to voice; it does not clone voices. The interface is available in Spanish, English and Catalan.

## Catalan

![Studio in Catalan: built-in voice «Català · veu 50», script with numbers, generated waveform](docs/img/studio-ca.png)

- **Built-in voice.** *Català · veu 50* comes from [Matxa-TTS v2](https://huggingface.co/BSC-LT/matxa-tts-v2-ca-central-graphemes) (BSC, central Catalan; model GPL-3.0, trained on FestCat CC BY-SA 3.0 and OpenSLR 69 CC BY-SA 4.0). It is registered in the voice library with its free licence, so it needs no consent record. Pick *Català* in the *Language* selector and the voice list switches to it.
- **It does not clone voices.** Matxa has 80 fixed voices; this one was chosen by listening to several. Cloning stays Spanish-only: a Catalan voice-conversion test (kNN-VC) sounded like a foreigner speaking Catalan, so it was not adopted.
- **Numbers are read aloud**, with Catalan grammar: *1 hora → «una hora»*, *2 cases → «dues cases»*, thousands, decimals, `%` and `€`, and *de/d'* after *milió*. Gender agreement is a heuristic (word ending plus exception lists). Times are read as two plain numbers (`10:30` → «deu trenta»), not as a clock time; ordinals (`1r`) and mixed forms (`5G`) are not handled and the tool stops with a clear message, so write those out in words.
- **Voice to voice into Catalan:** the input audio is transcribed with Whisper in Catalan and said again with the built-in voice. Review the text before converting.
- **Catalan interface.** The translation is written to sound natural, not word for word. Choosing a Catalan voice and the Catalan interface are independent.
- **Command line:** `uv run --locked voz tts --texto "Bon dia, són les 9 del matí." --voz catala-50 --salida salidas/bondia.wav` (the engine is selected by the voice). Measured on an Apple M1 (16 GB, not the 8 GB target): real-time factor about 0.2 and 0.5 GB of peak RAM.

| My voices in Catalan |
|---|
| [![Les meves veus](docs/img/voices-ca.png)](docs/img/voices-ca.png) |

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

It opens <http://127.0.0.1:8765>. The server only listens on your own computer. The first generation is slower because the model is downloaded and loaded. Use the `ES | EN | CA` selector to change the interface language.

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
- Catalan has one built-in voice and no cloning; number reading covers plain numbers, not clock times (read as two numbers) or ordinals. Noise reduction only handles constant noise (hiss, hum), not voices, music or traffic.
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

Clonación de voz local que funciona en un ordenador corriente **sin GPU** (primero CPU, con 8 GB de RAM como objetivo). Hace texto a voz y voz a voz (transcribir y volver a sintetizar), con una interfaz web local en **español, inglés y catalán** (selector `ES | EN | CA` en la barra superior). Todo se genera en tu ordenador; no se sube nada a ningún sitio. Licencia: GPL-3.0-only.

## Capturas

La interfaz es oscura, local y está en tres idiomas (`ES | EN | CA` en la barra superior). Pulsa una imagen para verla a tamaño completo.

![Estudio de texto: guion, voz, perfil de calidad y forma de onda generada](docs/img/studio-es.png)

| Voces y consentimiento | Preparar una voz | Voz a voz | Interfaz en inglés |
|---|---|---|---|
| [![Mis voces](docs/img/voices-en.png)](docs/img/voices-en.png) | [![Preparar voz](docs/img/prepare-en.png)](docs/img/prepare-en.png) | [![Voz a voz](docs/img/voice-to-voice-en.png)](docs/img/voice-to-voice-en.png) | [![Text studio](docs/img/studio-en.png)](docs/img/studio-en.png) |

## Qué hace

- **Texto a voz** con [Pocket TTS](https://huggingface.co/kyutai/pocket-tts) (Kyutai): escribes el guion por bloques, eliges una voz y generas audio WAV. Admite pausas (`[pausa 1s]`), diccionario de pronunciación, normalización de sonoridad (web −16, redes −14, emisión −23 LUFS), limitador y de-esser.
- **Voz a voz:** tu audio se transcribe con Whisper (`small`) y se vuelve a decir con la voz de destino. Se conservan las palabras; no la entonación ni el ritmo originales.
- **Biblioteca de voces con registro de consentimiento:** una voz solo se puede usar si tiene licencia libre registrada o el consentimiento registrado de su titular. Consulta la [guía de consentimiento](docs/CONSENT.md).
- **Preparación de voces:** al crear una voz con tus grabaciones, la detección de voz ([Silero VAD](https://github.com/snakers4/silero-vad), MIT) recorta cada muestra a lo que realmente dices, avisa de muestras con poca voz o sin ella y ofrece una reducción de ruido de fondo opcional y prudente.
- El español de España es el idioma principal y se puede clonar. El **[catalán](#catalán)** funciona con una voz incluida y también en voz a voz; no clona voces. La interfaz está en español, inglés y catalán.

## Catalán

![Estudio en catalán: voz incluida «Català · veu 50», guion con números, forma de onda generada](docs/img/studio-ca.png)

- **Voz incluida.** *Català · veu 50* procede de [Matxa-TTS v2](https://huggingface.co/BSC-LT/matxa-tts-v2-ca-central-graphemes) (BSC, catalán central; modelo GPL-3.0, entrenado con FestCat CC BY-SA 3.0 y OpenSLR 69 CC BY-SA 4.0). Está registrada en la biblioteca con su licencia libre, así que no necesita registro de consentimiento. Elige *Català* en el selector *Lengua* y la lista de voces cambia a ella.
- **No clona voces.** Matxa tiene 80 voces fijas; esta se eligió escuchando varias. La clonación sigue siendo solo en español: una prueba de conversión de voz en catalán (kNN-VC) sonaba como un extranjero hablando catalán, así que no se adoptó.
- **Lee los números en voz alta**, con la gramática catalana: *1 hora → «una hora»*, *2 cases → «dues cases»*, millares, decimales, `%` y `€`, y *de/d'* tras *milió*. La concordancia de género es una heurística (terminación de la palabra más listas de excepciones). Las horas se leen como dos números sueltos (`10:30` → «deu trenta»), no como una hora de reloj; los ordinales (`1r`) y las formas mixtas (`5G`) no se tratan y la herramienta se detiene con un mensaje claro, así que escríbelos con letras.
- **Voz a voz hacia catalán:** el audio de entrada se transcribe con Whisper en catalán y se vuelve a decir con la voz incluida. Revisa el texto antes de convertir.
- **Interfaz en catalán.** La traducción está escrita para sonar natural, no palabra por palabra. Elegir una voz catalana y elegir la interfaz en catalán son cosas independientes.
- **Línea de órdenes:** `uv run --locked voz tts --texto "Bon dia, són les 9 del matí." --voz catala-50 --salida salidas/bondia.wav` (el motor lo elige la voz). Medido en un Apple M1 (16 GB, no el objetivo de 8 GB): factor de tiempo real de unos 0,2 y 0,5 GB de RAM de pico.

| Mis voces en catalán |
|---|
| [![Les meves veus](docs/img/voices-ca.png)](docs/img/voices-ca.png) |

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

Se abre <http://127.0.0.1:8765>. El servidor solo escucha en tu propio ordenador. La primera generación tarda más porque se descarga y se carga el modelo. Con el selector `ES | EN | CA` cambias el idioma de la interfaz.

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
- El catalán tiene una voz incluida y no clona; la lectura de números cubre números simples, no horas de reloj (se leen como dos números) ni ordinales. La reducción de ruido solo trata ruido constante (siseo, zumbido), no voces, música ni tráfico.
- El registro de consentimiento es un registro, **no** una verificación legal de identidad ni de firma.

## Pruebas

```sh
uv run --locked pytest -q
uv run --locked ruff check src tests scripts
```

## Créditos y licencias

Código: GPL-3.0-only ([LICENSE](LICENSE)). Modelos, datasets y dependencias, con sus licencias y atribuciones obligatorias: [CREDITS.md](CREDITS.md) y [MODELS.md](MODELS.md).
