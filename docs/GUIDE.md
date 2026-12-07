# User guide

> Non-profit project, made only to learn about the subject. Still under development, but in principle a functional beta. · [Español más abajo](#guía-de-uso)

## 1. First run

1. Install and log in to Hugging Face as described in the [README](../README.md#install).
2. Start with `./run.sh` (or `run.bat`). The browser opens on `http://127.0.0.1:8765`.
3. Pick the interface language with **ES | EN | CA** in the top bar. The choice is remembered in your browser.

## 2. Text to speech

1. Open **Text to speech**. Choose *Male voice* or *Female voice* and a voice from the list (the two example voices work out of the box).
2. Write your script in blocks. Use *Add pause* for `[pausa 1s]` (0.1–5 s). `[énfasis]` is ignored by the current engine.
3. In the right panel choose the **quality profile**: *Fast* (small model, about 3× faster) or *Quality* (Castilian fine-tune, more Peninsular accent).
4. Optional post-production: target loudness (web −16, social −14, broadcast −23 LUFS), limiter, de-esser.
5. Press **Generate audio**. The first time is slower (model download and load). Download the result as WAV (mono, 48 kHz, 24-bit).

Tips: the same *seed* gives the same take; press *Another take* for a different intonation. End questions as statements if the final intonation sounds wrong. Add difficult names in **Pronunciation** (for example “Kyutai” → “Kiútai”).

## 3. Voice to voice

1. Open **Voice to voice** and upload a recording (WAV, MP3 or OGG, up to 10 minutes).
2. Choose the target voice and press **Transcribe**. Whisper writes the text on your computer.
3. **Correct the text** (uncommon words are often wrong), then press **Convert**.

This is transcription plus resynthesis: the words are kept, the original intonation and rhythm are not.

## 4. Your own voices

Follow the [consent guide](CONSENT.md). In short: *Prepare voice* (upload clean samples of one person) → *My voices* → *Register consent*.

While preparing a voice, each sample shows how many seconds contain speech; samples with little or no speech get a warning, and silences at the start and end are trimmed to where you speak. *Reduce background noise* is optional and off by default: it attenuates constant noise (hiss, hum) by at most 15 dB and needs at least 0.3 s without speech in the sample to measure it. Listen to the result: heavy cleaning can leave artefacts.

**Catalan:** pick *Català* in the *Language* selector of the studio to use the built-in voice *Català · veu 50*. It does not need a consent record and it does not clone; numbers are read aloud (a time such as `10:30` is read as two numbers, «deu trenta»; write it in words, and also ordinals such as `1r`, which are rejected).

## 5. Command line

```sh
uv run --locked voz tts --texto "Hola." --voz ejemplo-mujer --modelo castellano --salida salidas/hola.wav
uv run --locked voz vc --entrada audio.wav --voz ejemplo-hombre --salida salidas/vc.wav
uv run --locked voz vc --entrada audio.wav --voz ejemplo-hombre --texto "texto corregido a mano" --salida salidas/vc.wav
uv run --locked voz tts --texto "Bon dia, són les 9 del matí." --voz catala-50 --salida salidas/bondia.wav
uv run --locked voz web --puerto 8765 --no-abrir
```

Add `--sobrescribir` to replace an existing file, `--semilla N` to choose the take, `--datos carpeta` for another voice library.

## 6. Where things are stored

- `voices/` — your voices, consent evidence and audit trail (never commit it; it is git-ignored).
- `salidas/` — generated audio (git-ignored).
- Model weights — in the Hugging Face cache of your user account.

## 7. Troubleshooting

- *“Origen no permitido”*: open the page at `127.0.0.1` or `localhost`, not through another address.
- Slow or out of memory: use the *Fast* profile and press *Free memory* in Settings.
- A voice is greyed out: it is a draft or its consent expired or was revoked; see [CONSENT.md](CONSENT.md).

---

# Guía de uso

> Proyecto sin ánimo de lucro, hecho solo para aprender sobre el tema. Aún en desarrollo, pero en principio es una beta funcional.

## 1. Primer arranque

1. Instala y entra en Hugging Face como se explica en el [README](../README.md#instalación).
2. Arranca con `./run.sh` (o `run.bat`). El navegador se abre en `http://127.0.0.1:8765`.
3. Elige el idioma de la interfaz con **ES | EN | CA** en la barra superior. Tu elección se recuerda en el navegador.

## 2. Texto a voz

1. Abre **Texto a voz**. Elige *Voz de hombre* o *Voz de mujer* y una voz de la lista (las dos voces de ejemplo funcionan desde el principio).
2. Escribe el guion por bloques. Con *Añadir pausa* se inserta `[pausa 1s]` (0,1–5 s). El motor actual ignora `[énfasis]`.
3. En el panel derecho elige el **perfil de calidad**: *Rápido* (modelo pequeño, unas 3 veces más deprisa) o *Calidad* (ajuste de castellano, acento más peninsular).
4. Posproducción opcional: sonoridad objetivo (web −16, redes −14, emisión −23 LUFS), limitador, de-esser.
5. Pulsa **Generar audio**. La primera vez tarda más (descarga y carga del modelo). Descarga el resultado en WAV (mono, 48 kHz, 24 bits).

Consejos: la misma *semilla* da la misma toma; pulsa *Otra toma* para otra entonación. Escribe las preguntas como afirmaciones si el final suena mal. Añade nombres difíciles en **Pronunciación** (por ejemplo «Kyutai» → «Kiútai»).

## 3. Voz a voz

1. Abre **Voz a voz** y sube una grabación (WAV, MP3 u OGG, hasta 10 minutos).
2. Elige la voz de destino y pulsa **Transcribir**. Whisper escribe el texto en tu ordenador.
3. **Corrige el texto** (las palabras poco comunes suelen fallar) y pulsa **Convertir**.

Es transcripción más resíntesis: se conservan las palabras, no la entonación ni el ritmo originales.

## 4. Tus propias voces

Sigue la [guía de consentimiento](CONSENT.md). Resumen: *Preparar voz* (sube muestras limpias de una sola persona) → *Mis voces* → *Registrar consentimiento*.

Al preparar una voz, cada muestra indica cuántos segundos contienen voz; las muestras con poca voz o sin ella reciben un aviso, y los silencios del principio y del final se recortan según dónde hablas. *Reducir el ruido de fondo* es opcional y está desactivado por defecto: atenúa ruido constante (siseo, zumbido) como mucho 15 dB y necesita al menos 0,3 s sin voz en la muestra para medirlo. Escucha el resultado: una limpieza fuerte puede dejar artefactos.

**Catalán:** elige *Català* en el selector *Lengua* del estudio para usar la voz incluida *Català · veu 50*. No necesita registro de consentimiento y no clona; los números se leen en voz alta (una hora como `10:30` se lee como dos números, «deu trenta»; escríbela con letras, y también los ordinales como `1r`, que se rechazan).

## 5. Línea de órdenes

```sh
uv run --locked voz tts --texto "Hola." --voz ejemplo-mujer --modelo castellano --salida salidas/hola.wav
uv run --locked voz vc --entrada audio.wav --voz ejemplo-hombre --salida salidas/vc.wav
uv run --locked voz vc --entrada audio.wav --voz ejemplo-hombre --texto "texto corregido a mano" --salida salidas/vc.wav
uv run --locked voz tts --texto "Bon dia, són les 9 del matí." --voz catala-50 --salida salidas/bondia.wav
uv run --locked voz web --puerto 8765 --no-abrir
```

Añade `--sobrescribir` para reemplazar un archivo, `--semilla N` para elegir la toma y `--datos carpeta` para usar otra biblioteca de voces.

## 6. Dónde se guarda todo

- `voices/` — tus voces, pruebas de consentimiento y registro de auditoría (no se sube a git; está ignorada).
- `salidas/` — audios generados (ignorada por git).
- Pesos de los modelos — en la caché de Hugging Face de tu usuario.

## 7. Problemas habituales

- *«Origen no permitido»*: abre la página en `127.0.0.1` o `localhost`, no por otra dirección.
- Lento o sin memoria: usa el perfil *Rápido* y pulsa *Liberar memoria* en Configuración.
- Una voz aparece atenuada: es un borrador o su consentimiento caducó o se revocó; consulta [CONSENT.md](CONSENT.md).
