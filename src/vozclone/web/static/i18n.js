/* SPDX-License-Identifier: GPL-3.0-only
 * Interface language (es/en). The source text of the interface is Spanish; this file
 * translates it to English at runtime: exact strings first, then patterns with numbers.
 * Anything not listed stays in Spanish (safe fallback). */
(() => {
const EN = {
// ---- navigation and headings
'vozclone — Estudio de voz local': 'vozclone — Local voice studio',
'ESTUDIO DE VOZ': 'VOICE STUDIO', 'ESPACIO DE TRABAJO': 'WORKSPACE', 'Mi espacio': 'My space',
'Estudio de texto': 'Text studio', 'Texto a voz': 'Text to speech', 'Voz a voz': 'Voice to voice',
'Mis voces': 'My voices', 'Preparar voz': 'Prepare voice', 'Proyectos': 'Projects',
'Pronunciación': 'Pronunciation', 'PRONUNCIACIÓN': 'PRONUNCIATION', 'Historial': 'History',
'Configuración': 'Settings', 'Idioma': 'Language', 'Personal · Local': 'Personal · Local',
'SOLO EN ESTE ORDENADOR': 'ONLY ON THIS COMPUTER', 'Un estudio pensado para funcionar en tu equipo.': 'A studio designed to run on your own computer.',
'Tus ideas, listas para volver a sonar.': 'Your ideas, ready to sound again.',
'Escribe el guion, elige una voz y genera el audio en tu ordenador.': 'Write the script, pick a voice and generate the audio on your computer.',
'Tu audio, dicho con otra voz.': 'Your audio, said with another voice.',
'Cada voz, con su origen y su consentimiento.': 'Every voice, with its origin and consent.',
'De unas grabaciones sueltas a una referencia limpia, lista para clonar.': 'From loose recordings to a clean reference, ready to clone.',
'Cada trabajo, con su resultado.': 'Every job, with its result.',
'Nombres, marcas y palabras que merecen sonar bien.': 'Names, brands and words that deserve to sound right.',
// ---- text studio
'Proyecto sin título': 'Untitled project', 'Sin título': 'Untitled', 'Nuevo proyecto': 'New project',
'Guardar proyecto': 'Save project', 'Exportar proyecto': 'Export project', 'Añadir bloque': 'Add block',
'Añadir pausa': 'Add pause', 'Énfasis': 'Emphasis', 'Por bloques': 'By blocks', 'Texto completo': 'Full text',
'Generar audio': 'Generate audio', 'Cancelar': 'Cancel', 'Descargar WAV': 'Download WAV', 'Descargar': 'Download',
'Listo para generar': 'Ready to generate', 'Sin generar': 'Not generated', 'Resultado': 'Result',
'Genera el audio para escucharlo aquí.': 'Generate the audio to listen to it here.',
'Forma de onda del audio generado': 'Waveform of the generated audio',
'Guardado en este navegador': 'Saved in this browser', 'Guardando…': 'Saving…',
'El guion se guarda en este navegador. El audio se genera aquí y no se envía a ningún servidor.': 'The script is saved in this browser. The audio is generated here and is not sent to any server.',
'El audio se genera en este ordenador. La primera vez tarda más: descarga y carga el modelo.': 'The audio is generated on this computer. The first time takes longer: it downloads and loads the model.',
'El archivo se queda en este ordenador': 'The file stays on this computer',
'El motor actual ignora esta marca': 'The current engine ignores this mark',
'Opciones de generación': 'Generation options', 'Mostrar opciones de generación': 'Show generation options',
'Otra toma de la misma frase': 'Another take of the same sentence',
'Voz del guion': 'Script voice', 'Guion completo': 'Full script', 'Nombre del proyecto': 'Project name',
'Tipo de voz': 'Voice type', 'Voz de hombre': 'Male voice', 'Voz de mujer': 'Female voice',
'VOZ': 'VOICE', 'GENERACIÓN': 'GENERATION', 'POSPRODUCCIÓN': 'POST-PRODUCTION',
'Perfil de calidad': 'Quality profile', 'Rápido': 'Fast', 'Calidad': 'Quality',
'Rápido usa el modelo pequeño: va unas 3 veces más deprisa, pero puede sonar menos peninsular. Calidad usa el ajuste de castellano.': 'Fast uses the small model: about 3 times faster, but it may sound less Peninsular. Quality uses the Castilian fine-tune.',
'Toma (semilla)': 'Take (seed)', 'Otra toma': 'Another take',
'La misma semilla repite la misma toma. Cambiarla da una entonación distinta.': 'The same seed repeats the same take. Changing it gives a different intonation.',
'Velocidad': 'Speed', 'Estilo': 'Style', 'Natural': 'Natural',
'Desactivado: Pocket TTS no permite cambiar la velocidad sin alterar la voz.': 'Disabled: Pocket TTS cannot change the speed without altering the voice.',
'Desactivado: el estilo lo marca la voz de referencia.': 'Disabled: the style comes from the reference voice.',
'Sonoridad objetivo': 'Target loudness', 'Sin normalizar': 'Not normalised',
'Web · −16 LUFS': 'Web · −16 LUFS', 'Redes · −14 LUFS': 'Social · −14 LUFS', 'Emisión · −23 LUFS': 'Broadcast · −23 LUFS',
'De-esser': 'De-esser', 'Limitador': 'Limiter', 'Volumen': 'Volume', 'Escuchar': 'Play', 'Detener': 'Stop',
'Motor: sin cargar': 'Engine: not loaded', 'Selecciona una voz': 'Select a voice',
'Sin voces de este tipo': 'No voices of this type', 'No hay voces utilizables': 'No usable voices',
'Castellano · España': 'Spanish · Spain', 'Català · Próximamente (fase 2)': 'Catalan · Coming soon (phase 2)',
'Catalán': 'Catalan', 'Previsto para la fase 2': 'Planned for phase 2',
'Se descargará al usarlo': 'Will be downloaded on first use', 'Descargado': 'Downloaded',
'sin cargar (se carga al generar)': 'not loaded (loaded when generating)', ' en memoria': ' in memory',
'Abrir menú': 'Open menu', 'Volver al inicio': 'Back to start', 'Navegación principal': 'Main navigation',
'Ayuda': 'Help', 'Ayuda del estudio': 'Studio help', 'Cómo funciona': 'How it works', 'Entendido': 'Got it',
// ---- voice to voice
'1. Audio original': '1. Original audio', '2. Voz de destino': '2. Target voice',
'Arrastra tu audio aquí': 'Drag your audio here', 'o haz clic para seleccionar un archivo': 'or click to select a file',
'WAV, MP3 u OGG · el análisis se hace en este ordenador': 'WAV, MP3 or OGG · analysis happens on this computer',
'Sube una grabación (WAV, MP3 u OGG, hasta 10 minutos).': 'Upload a recording (WAV, MP3 or OGG, up to 10 minutes).',
'Cómo funciona: se transcribe tu audio y se vuelve a decir con la voz de destino. Se conserva lo que dices, no la entonación ni el ritmo del original. Revisa el texto antes de convertir.': 'How it works: your audio is transcribed and said again with the target voice. What you say is kept, not the original intonation or rhythm. Review the text before converting.',
'Transcribir': 'Transcribe', 'Convertir': 'Convert', 'Convertido': 'Converted', 'Original': 'Original',
'Texto reconocido (puedes corregirlo)': 'Recognised text (you can correct it)',
'Revisa el texto y pulsa «Convertir».': 'Review the text and press “Convert”.',
'No están alineados palabra a palabra: el audio convertido se genera de nuevo a partir del texto.': 'They are not aligned word by word: the converted audio is generated again from the text.',
'Transposición de tono': 'Pitch transposition', '0 semitonos': '0 semitones', 'Modo canto · preservar F0': 'Singing mode · preserve F0', 'Modo canto': 'Singing mode',
'Tono y modo canto: desactivados. Exigen un motor de conversión directa (por ejemplo Seed-VC), que esta versión no incluye.': 'Pitch and singing mode: disabled. They need a direct conversion engine (for example Seed-VC), which this version does not include.',
'Solo aparecen las voces con licencia libre o consentimiento vigente. Usa el perfil y la posproducción elegidos en el estudio.': 'Only voices with a free licence or valid consent appear. It uses the profile and post-production chosen in the studio.',
'Cargando el audio…': 'Loading the audio…', 'La conversión falló.': 'The conversion failed.',
'La transcripción no terminó.': 'The transcription did not finish.',
'Transcribiendo… la primera vez tarda por la carga del modelo.': 'Transcribing… the first time takes longer because the model has to load.',
'Transcripción lista. Corrige lo que haga falta.': 'Transcription ready. Correct whatever is needed.',
// ---- voices, consent
'Nueva voz': 'New voice', 'Todavía no hay voces.': 'There are no voices yet.', 'Usar en el estudio': 'Use in the studio',
'Registrar consentimiento': 'Register consent', 'Revocar': 'Revoke', 'Eliminar': 'Delete', 'Reanudar': 'Resume', 'Abrir': 'Open',
'Una voz solo se puede usar con licencia libre registrada o con el consentimiento de su titular. Se registran el documento, la fecha y una frase de un solo uso. Para registrar el permiso debes confirmar que lo has revisado y que autoriza estas muestras y su alcance. No se comparan hablantes automáticamente. Esto no verifica legalmente la identidad ni la firma. La responsabilidad de tener el permiso es tuya.': 'A voice can only be used with a registered free licence or with the consent of its holder. The document, the date and a single-use phrase are recorded. To register the permission you must confirm that you have reviewed it and that it authorises these samples and their scope. Speakers are not compared automatically. This does not legally verify identity or signature. Having the permission is your responsibility.',
'Consentimiento registrado. La voz ya se puede usar.': 'Consent registered. The voice can now be used.',
'Registra el permiso del titular de la voz: un documento firmado, el alcance y la fecha de caducidad, y una frase que el titular lee en voz alta. Se comprueba que la frase leída coincide con la pedida.': 'Register the voice holder’s permission: a signed document, the scope and the expiry date, and a phrase the holder reads aloud. The phrase read is checked against the one requested.',
'Titular de la voz': 'Voice holder', 'Nombre y apellidos': 'Full name', 'Alcance del uso permitido': 'Permitted scope of use',
'Ej. Pruebas personales y demos del proyecto': 'E.g. Personal tests and project demos',
'Caduca el': 'Expires on', 'Documento de consentimiento firmado': 'Signed consent document',
'Frase que debe leer el titular': 'Phrase the holder must read', 'Generar frase': 'Generate phrase',
'Escribe el nombre del titular y pulsa «Generar frase».': 'Enter the holder’s name and press “Generate phrase”.',
'Grabación de la frase': 'Recording of the phrase', 'Grabar': 'Record', 'Grabar de nuevo': 'Record again',
'Parar y añadir la grabación': 'Stop and add the recording', 'Grabar con el micrófono': 'Record with the microphone',
'Grabación lista.': 'Recording ready.', 'Grabando… lee la frase en voz alta.': 'Recording… read the phrase aloud.',
'He revisado el permiso y confirmo que estas muestras están autorizadas para el alcance indicado.': 'I have reviewed the permission and confirm that these samples are authorised for the stated scope.',
'Comprobar y registrar': 'Check and register',
'Comprobando la frase con Whisper… la primera vez tarda por la carga del modelo.': 'Checking the phrase with Whisper… the first time takes longer because the model has to load.',
'Escribe primero el nombre del titular.': 'Enter the holder’s name first.', 'Genera la frase y léela.': 'Generate the phrase and read it.',
'Falta la grabación de la frase.': 'The recording of the phrase is missing.',
'No se ha registrado: ': 'Not registered: ',
'Este navegador no permite grabar. Sube un archivo de audio.': 'This browser cannot record. Upload an audio file.',
'No hay permiso para usar el micrófono.': 'There is no permission to use the microphone.',
'¿Revocar el consentimiento? La voz dejará de poder usarse.': 'Revoke the consent? The voice will no longer be usable.',
'Libre': 'Free', 'Pendiente': 'Pending', 'Registrado': 'Registered', 'Caducado': 'Expired', 'Revocado': 'Revoked',
'libre': 'free', 'pendiente': 'pending', 'registrado': 'registered', 'caducado': 'expired', 'revocado': 'revoked',
'Falta registrar el consentimiento del titular.': 'The holder’s consent has not been registered yet.',
'El titular ha revocado el consentimiento.': 'The holder has revoked the consent.',
'Falta registrar la revisión manual del consentimiento.': 'The manual review of the consent has not been registered yet.',
// ---- prepare voice
'1. Muestras': '1. Samples', '2. Limpieza y transcripción': '2. Cleaning and transcription', '3. Guardar la voz': '3. Save the voice',
'Arrastra tus muestras aquí': 'Drag your samples here', 'o haz clic para seleccionar archivos': 'or click to select files',
'Sube o graba una o varias muestras de una sola persona. Con 20–30 s en total se clona mejor; con menos funciona, con peor parecido.': 'Upload or record one or more samples from a single person. With 20–30 s in total the cloning is better; with less it works, but resembles the voice less.',
'Solo se preparan voces propias o con licencia libre registrada. Al crear la voz queda como borrador, y no se puede usar hasta registrar el consentimiento del titular.': 'Only your own voices or voices with a registered free licence are prepared. A new voice is created as a draft and cannot be used until the holder’s consent is registered.',
'Se comprueba el nivel, la saturación y el ruido de cada muestra. Al unirlas se igualan al mismo nivel.': 'The level, clipping and noise of each sample are checked. When joined, they are matched to the same level.',
'Recortar los silencios del principio y del final': 'Trim silences at the start and end',
'La transcripción es opcional, pero algunos modelos mejoran con ella. Puedes corregir el texto en cada muestra.': 'The transcription is optional, but some models improve with it. You can correct the text of each sample.',
'Transcribir las muestras elegidas': 'Transcribe the selected samples', 'Transcripción (opcional)': 'Transcription (optional)',
'Nombre de la voz': 'Voice name', 'Ej. Mi voz': 'E.g. My voice', 'Origen y licencia de las muestras': 'Origin and licence of the samples',
'Ej. Grabación propia / CC BY 4.0, autor y enlace': 'E.g. Own recording / CC BY 4.0, author and link',
'Soy el titular de la voz o tengo su autorización para prepararla.': 'I am the voice holder or I have their authorisation to prepare it.',
'Crear voz (borrador)': 'Create voice (draft)', 'Subir': 'Move up', 'Bajar': 'Move down', 'Quitar': 'Remove',
'saturada': 'clipped', 'muy baja': 'very low', 'ruido alto': 'high noise',
'Elige una voz con licencia libre o consentimiento vigente.': 'Pick a voice with a free licence or valid consent.',
// ---- projects, dictionary, history
'Aún no has guardado ningún proyecto.': 'You have not saved any project yet.', 'Proyecto guardado en este navegador.': 'Project saved in this browser.',
'Proyecto exportado en JSON. El audio se descarga con «Descargar WAV».': 'Project exported as JSON. The audio is downloaded with “Download WAV”.',
'voz no disponible': 'voice not available',
'Añadir palabra': 'Add word', 'Añadir pronunciación': 'Add pronunciation', 'PALABRA': 'WORD', 'ACCIÓN': 'ACTION', 'Añade tu primera palabra.': 'Add your first word.',
'Guarda cómo quieres que se lea una palabra.': 'Save how you want a word to be read.', 'Palabra original': 'Original word',
'Se pronuncia como…': 'Pronounced as…', 'Guardar': 'Save',
'Antes de generar, cada palabra de la lista se sustituye por cómo la escribes aquí (sin distinguir mayúsculas). Escribe la pronunciación tal como se lee, por ejemplo «Kyutai» → «Kiútai». Se guarda en este navegador.': 'Before generating, each word in the list is replaced by how you write it here (case-insensitive). Write the pronunciation as it is read, for example “Kyutai” → “Kiútai”. It is saved in this browser.',
'Borrar historial': 'Clear history', 'Aquí aparecerán los trabajos que hagas.': 'The jobs you run will appear here.',
'¿Borrar el historial? Los audios generados se quedan en la carpeta de salidas.': 'Clear the history? Generated audio files stay in the output folder.',
'síntesis': 'synthesis', 'transcripción': 'transcription', 'terminado': 'finished', 'error': 'error', 'cancelado': 'cancelled', 'en cola': 'queued',
'En cola': 'Queued', 'Generando': 'Generating', 'síntesis (': 'synthesis (', 'Exportación de audio': 'Audio export',
'WAV mono, 48 kHz, 24 bits (única salida de audio)': 'Mono WAV, 48 kHz, 24-bit (the only audio output)',
// ---- settings
'Este ordenador': 'This computer', 'Procesador': 'Processor', 'Núcleos': 'Cores', 'Memoria (RAM)': 'Memory (RAM)', 'Almacenamiento': 'Storage',
'Modelos': 'Models', 'Producto': 'Product', 'Versión': 'Version', 'Detectando…': 'Detecting…', 'En este navegador': 'In this browser',
'Liberar memoria': 'Free memory', 'Modelos descargados de la memoria.': 'Models unloaded from memory.',
'La interfaz solo escucha en 127.0.0.1: no es accesible desde otros equipos de la red.': 'The interface only listens on 127.0.0.1: it is not reachable from other computers on the network.',
'La primera generación tarda más porque descarga y carga el modelo. Si el equipo va justo de memoria, puedes liberarla en Configuración.': 'The first generation takes longer because it downloads and loads the model. If the computer is short of memory, you can free it in Settings.',
'Escribe el guion por bloques, elige una voz y genera el audio. Todo ocurre en este ordenador: ni el texto ni el audio salen de él.': 'Write the script in blocks, pick a voice and generate the audio. Everything happens on this computer: neither the text nor the audio leave it.',
'Una voz solo se puede usar si tiene licencia libre registrada o el consentimiento de su titular. Para crear una voz propia, ve a «Preparar voz» y después registra el consentimiento en «Mis voces».': 'A voice can only be used if it has a registered free licence or its holder’s consent. To create your own voice, go to “Prepare voice” and then register the consent in “My voices”.',
'La primera generación tarda más porque descarga y carga el modelo.': 'The first generation takes longer because it downloads and loads the model.',
// ---- toasts and errors (client)
'El texto está vacío.': 'The text is empty.', 'Escribe un texto antes de generar.': 'Write some text before generating.',
'Espera a que termine la generación.': 'Wait for the generation to finish.', 'Genera primero el audio.': 'Generate the audio first.',
'Generación cancelada': 'Generation cancelled', 'No se pudo generar': 'Could not generate', 'Mantén al menos un bloque en el guion.': 'Keep at least one block in the script.',
'No hay ninguna voz utilizable de este tipo. Crea una en «Preparar voz».': 'There is no usable voice of this type. Create one in “Prepare voice”.',
'No se pudo guardar localmente': 'Could not save locally', 'El guion y los ajustes siguen guardados.': 'The script and settings are still saved.',
'Hay datos que no son válidos.': 'Some data is not valid.', 'Error ': 'Error ',
'No se puede conectar con el servidor local. ¿Sigue abierto «voz web»?': 'Cannot connect to the local server. Is “voz web” still running?',
' Buena duración.': ' Good length.', ' Es corta: funciona, pero con menos parecido.': ' Short: it works, but with less resemblance.',
' Pasa de 29 s: se recortará el audio restante.': ' Over 29 s: the remaining audio will be trimmed.',
'Sin muestras elegidas.': 'No samples selected.', 'Previsto': 'Planned',
'¿Eliminar': 'Delete',
'Hola, esta es una prueba de referencia.': 'Hola, esta es una prueba de referencia.',
'Voz de ejemplo (audio sintético)': 'Example voice (synthetic audio)',
'Sharvard (Aubanel, García Lecumberri y Cooke, 2014) vía Piper': 'Sharvard (Aubanel, García Lecumberri and Cooke, 2014) via Piper',
'Consentimiento revocado.': 'Consent revoked.', 'Voz eliminada.': 'Voice deleted.', 'Parar': 'Stop',
'Enviando…': 'Sending…', 'Audio generado': 'Audio generated', 'Audio generado.': 'Audio generated.', 'Cancelando…': 'Cancelling…',
'Generado': 'Generated', 'No hay ninguna voz utilizable. Revisa «Mis voces».': 'There is no usable voice. Check “My voices”.',
'Cancelado.': 'Cancelled.', 'Sin voz': 'No voice', 'En memoria ahora': 'In memory now', 'Audios generados': 'Generated audio',
'Voces y consentimientos': 'Voices and consents', 'Entrenamiento · niveles 1 y 2': 'Training · levels 1 and 2', 'Requiere GPU · No disponible': 'Requires GPU · Not available',
'Castellano · España': 'Spanish · Spain', 'Castellano': 'Spanish',
// ---- non-profit notice
'Herramienta sin ánimo de lucro, creada solo para aprender sobre el tema. Aún en desarrollo, pero en principio es una beta funcional.': 'A non-profit tool, made only to learn about the subject. Still under development, but in principle a functional beta.',
// ---- server messages
'Petición demasiado grande.': 'Request too large.', 'Origen no permitido.': 'Origin not allowed.',
'Esa voz no existe.': 'That voice does not exist.', 'Ese trabajo no existe.': 'That job does not exist.',
'Ese trabajo ya no existe.': 'That job no longer exists.', 'Ese audio no existe.': 'That audio does not exist.',
'No se puede leer ese audio. Prueba con WAV, MP3 u OGG.': 'That audio cannot be read. Try WAV, MP3 or OGG.',
'El archivo es demasiado grande (máximo 60 MB).': 'The file is too large (maximum 60 MB).',
'El tipo de voz debe ser «f» o «m».': 'The voice type must be “f” or “m”.',
'Una de las muestras ya no está cargada. Vuelve a subirla.': 'One of the samples is no longer loaded. Upload it again.',
'Indica el nombre del titular.': 'Enter the holder’s name.',
'Confirma la revisión manual del permiso y de las muestras autorizadas.': 'Confirm the manual review of the permission and of the authorised samples.',
'La fecha de caducidad no es válida.': 'The expiry date is not valid.',
'Memoria de muestras llena. Quita muestras antes de subir otras.': 'Sample memory is full. Remove samples before uploading more.',
'La muestra no contiene señal audible. Graba voz antes de continuar.': 'The sample contains no audible signal. Record some voice before continuing.',
'Elige al menos una muestra.': 'Pick at least one sample.',
'El texto supera 12.000 caracteres; divide el trabajo.': 'The text exceeds 12,000 characters; split the job.',
'El texto expandido por el diccionario supera 24.000 caracteres.': 'The text expanded by the dictionary exceeds 24,000 characters.',
'El texto expandido por el diccionario es demasiado largo.': 'The text expanded by the dictionary is too long.',
'No hay texto que sintetizar.': 'There is no text to synthesise.',
'El motor devolvió frecuencias de muestreo distintas.': 'The engine returned different sample rates.',
'La cola está cerrada.': 'The queue is closed.',
'No se pudo guardar el trabajo. Comprueba el espacio y los permisos antes de reintentarlo.': 'The job could not be saved. Check disk space and permissions before retrying.',
'Este trabajo no se puede reanudar.': 'This job cannot be resumed.', 'No hay capacidad para reanudar el trabajo.': 'There is no capacity to resume the job.',
'No se pudo guardar la reanudación. El trabajo anterior se conserva.': 'The resume could not be saved. The previous job is kept.',
'No se puede actualizar el estado persistente del trabajo.': 'The persistent state of the job cannot be updated.',
'El motor actual no admite énfasis: la marca [énfasis] se ha ignorado.': 'The current engine does not support emphasis: the [énfasis] mark was ignored.',
'El archivo de audio está truncado.': 'The audio file is truncated.', 'El audio está vacío.': 'The audio is empty.',
'Audio no admitido: usa 8–192 kHz y uno o dos canales.': 'Unsupported audio: use 8–192 kHz and one or two channels.',
'El audio decodificado supera el límite.': 'The decoded audio exceeds the limit.',
'No se puede emitir una frase para esa voz o titular.': 'A phrase cannot be issued for that voice or holder.',
'Genera una nueva frase de consentimiento.': 'Generate a new consent phrase.',
'La frase no corresponde a esta voz y titular, o ha caducado.': 'The phrase does not match this voice and holder, or it has expired.',
'El nombre debe tener entre 1 y 40 caracteres.': 'The name must be between 1 and 40 characters.',
'Las voces de ejemplo no necesitan consentimiento: tienen licencia libre.': 'The example voices do not need consent: they have a free licence.',
'Esta voz fue revocada; sus muestras ya no están disponibles.': 'This voice was revoked; its samples are no longer available.',
'Indica el titular y el alcance del uso (hasta 600 caracteres).': 'Enter the holder and the scope of use (up to 600 characters).',
'La fecha de caducidad debe ser posterior a hoy.': 'The expiry date must be after today.',
'Falta el documento de consentimiento firmado.': 'The signed consent document is missing.',
'Revisa el permiso y confirma que las muestras están autorizadas para el alcance indicado.': 'Review the permission and confirm that the samples are authorised for the stated scope.',
'Esta voz no tiene un consentimiento que revocar.': 'This voice has no consent to revoke.',
'Las voces de ejemplo forman parte del repositorio.': 'The example voices are part of the repository.',
'El consentimiento de esta voz no está vigente.': 'This voice’s consent is not valid.',
'Aún no hay medidas de este modelo en este equipo.': 'There are no measurements for this model on this computer yet.',
'Orientación basada en trabajos completos medidos aquí; carga, texto y pausas pueden variar.': 'Estimate based on complete jobs measured here; loading, text and pauses may vary.',
'Falta la voz: llama antes a set_voice': 'The voice is missing: call set_voice first',
'El motor no devolvió audio.': 'The engine returned no audio.',
};
const PAT = [
[/^Toma nueva: semilla (\d+)$/, (m) => `New take: seed ${m[1]}`],
[/^Archivo elegido: (.*)$/, (m) => `File chosen: ${m[1]}`],
[/^(.*) · (mujer|hombre) · (.*)$/, (m) => `${m[1]} · ${m[2] == 'hombre' ? 'male' : 'female'} · ${({mujer: 'female', hombre: 'male'})[m[3]] || m[3]}`],
[/^(.*) vía Piper( · .*)?$/, (m) => `${m[1]} via Piper${m[2] || ''}`],
[/^(Voz de hombre|Voz de mujer) · (.*)$/, (m) => `${m[1] == 'Voz de hombre' ? 'Male' : 'Female'} voice · ${tr(m[2])}`],
[/^Tiempo orientativo: (\d+)–(\d+) s \((\d+) trabajos medidos aquí\)\.$/, (m) => `Estimated time: ${m[1]}–${m[2]} s (${m[3]} jobs measured here).`],
[/^(\d+) bloques? · (\d+) caracteres · ~ (\d+) s de audio$/, (m) => `${m[1]} block${m[1] == 1 ? '' : 's'} · ${m[2]} characters · ~ ${m[3]} s of audio`],
[/^(.*) · (\d+) núcleos · (\d+(?:[.,]\d+)?) GB de RAM$/, (m) => `${m[1]} · ${m[2]} cores · ${m[3]} GB of RAM`],
[/^(En cola|Generando) · (\d+) %$/, (m) => `${m[1] == 'En cola' ? 'Queued' : 'Generating'} · ${m[2]} %`],
[/^(En cola|Generando)…\s*$/, (m) => `${m[1] == 'En cola' ? 'Queued' : 'Generating'}…`],
[/^(\d+) bloques? · (.*) · (.*)$/, (m) => `${m[1]} block${m[1] == 1 ? '' : 's'} · ${tr(m[2])} · ${m[3]}`],
[/^(\d+(?:[.,]\d+)?) caracteres$/, (m) => `${m[1]} characters`],
[/^(.*) · (hombre|mujer)$/, (m) => `${m[1]} · ${m[2] == 'hombre' ? 'male' : 'female'}`],
[/^(.*) · (libre|pendiente|registrado|caducado|revocado)$/, (m) => `${m[1]} · ${tr(m[2])}`],
[/^Voz (?:de hombre|de mujer) · (.*)$/, (m) => `${/hombre/.test(m[0]) ? 'Male' : 'Female'} voice · ${m[1] == 'es' || m[1] == 'Español' ? 'Spanish' : m[1]}`],
[/^Titular: (.*) · hasta (.*)$/, (m) => `Holder: ${m[1]} · until ${m[2]}`],
[/^Origen: (.*)$/, (m) => `Origin: ${m[1]}`],
[/^Licencia libre registrada: (.*)$/, (m) => `Registered free licence: ${m[1]}`],
[/^El consentimiento caducó el (.*)\.$/, (m) => `The consent expired on ${m[1]}.`],
[/^Consentimiento de (.*) revisado manualmente y vigente hasta (.*)\.$/, (m) => `Consent from ${m[1]} reviewed manually and valid until ${m[2]}.`],
[/^La frase leída no coincide con la pedida o falta el código final \(parecido (\d+)%\)\. Graba de nuevo\.$/, (m) => `The phrase read does not match the one requested, or the final code is missing (similarity ${m[1]}%). Record again.`],
[/^Consentimiento de «(.*)»$/, (m) => `Consent for “${m[1]}”`],
[/^Eliminar «(.*)»$/, (m) => `Delete “${m[1]}”`],
[/^Eliminar pronunciación (.*)$/, (m) => `Delete pronunciation ${m[1]}`],
[/^¿Eliminar «(.*)»\? Se borran su referencia y su registro de consentimiento\.$/s, (m) => `Delete “${m[1]}”? Its reference and consent record are erased.`],
[/^Voz creada \((.*) s\)\. Registra ahora el consentimiento\.$/, (m) => `Voice created (${m[1]} s). Now register the consent.`],
[/^Referencia total: (.*) s\.(.*)$/, (m) => `Total reference: ${m[1]} s.${tr(m[2])}`],
[/^Usar (.+)$/, (m) => `Use ${m[1]}`],
[/^Transcribir (\d+) audio\(s\)$/, (m) => `Transcribe ${m[1]} audio(s)`],
[/^(.*) · (\d+) caracteres$/, (m) => `${m[1]} · ${m[2]} characters`],
[/^(.*) · (\d+(?:[.,]\d+)?) s$/, (m) => `${tr(m[1])} · ${m[2]} s`],
[/^Cola llena \(máximo (\d+) trabajos activos\)\. Espera a que termine alguno\.$/, (m) => `Queue full (maximum ${m[1]} active jobs). Wait for one to finish.`],
[/^La referencia dura (.*) s; hacen falta al menos (.*) s\.$/, (m) => `The reference lasts ${m[1]} s; at least ${m[2]} s are needed.`],
[/^La referencia dura (.*) s\. Funciona, pero con menos de (.*) s el parecido es menor\.$/, (m) => `The reference lasts ${m[1]} s. It works, but with less than ${m[2]} s the resemblance is lower.`],
[/^Se ha recortado la referencia y omitido el audio restante: máximo (.*) s\.$/, (m) => `The reference was trimmed and the remaining audio skipped: maximum ${m[1]} s.`],
[/^El audio dura (.*) s; el máximo es (.*) s\.$/, (m) => `The audio lasts ${m[1]} s; the maximum is ${m[2]} s.`],
[/^El guion supera (\d+) caracteres\.$/, (m) => `The script exceeds ${m[1]} characters.`],
[/^El resultado supera (\d+) s(?:, incluidas las pausas|\. Divide el guion en proyectos más cortos)\.$/, (m) => `The result exceeds ${m[1]} s${/incluidas/.test(m[0]) ? ', pauses included' : '. Split the script into shorter projects'}.`],
[/^No se puede usar «(.*)»: (.*)$/, (m) => `“${m[1]}” cannot be used: ${tr(m[2])}`],
[/^Transcribir (\d+) audio/, (m) => `Transcribe ${m[1]} audio`],
];
const ATTRS = ['title', 'aria-label', 'placeholder', 'alt'];
const store = { orig: new WeakMap(), wrote: new WeakMap(), attrs: new WeakMap() };
let lang = 'es';
try { lang = localStorage.getItem('eco-lang') || ((navigator.language || 'en').toLowerCase().startsWith('es') ? 'es' : 'en'); } catch { lang = 'en'; }
if (lang !== 'es' && lang !== 'en') lang = 'en';

function tr(s) {
  if (lang === 'es' || typeof s !== 'string') return s;
  const lead = s.match(/^\s*/)[0], tail = s.match(/\s*$/)[0];
  const core = s.trim();
  if (!core) return s;
  if (Object.prototype.hasOwnProperty.call(EN, core)) return lead + EN[core] + tail;
  if (Object.prototype.hasOwnProperty.call(EN, s)) return EN[s];
  for (const [re, fn] of PAT) { const m = core.match(re); if (m) return lead + fn(m) + tail; }
  return s;
}
window.tr = tr;
window.getLang = () => lang;
window.dateLocale = () => (lang === 'es' ? 'es-ES' : 'en-GB');

let observer;
function textNode(node) {
  const known = store.wrote.get(node);
  if (known === undefined || node.nodeValue !== known) store.orig.set(node, node.nodeValue);
  const out = tr(store.orig.get(node));
  if (node.nodeValue !== out) node.nodeValue = out;
  store.wrote.set(node, out);
}
function element(el) {
  if (el.nodeType !== 1) return;
  for (const a of ATTRS) {
    if (!el.hasAttribute(a)) continue;
    let rec = store.attrs.get(el); if (!rec) store.attrs.set(el, rec = {});
    const cur = el.getAttribute(a);
    if (!rec[a] || rec[a].wrote !== cur) rec[a] = { orig: cur, wrote: cur };
    const out = tr(rec[a].orig);
    if (cur !== out) el.setAttribute(a, out);
    rec[a].wrote = out;
  }
}
function walk(root) {
  if (root.nodeType === 3) { textNode(root); return; }
  if (root.nodeType !== 1) return;
  const tag = root.tagName;
  if (tag === 'SCRIPT' || tag === 'STYLE' || tag === 'TEXTAREA') return;
  element(root);
  for (const child of root.childNodes) walk(child);
}
function apply() {
  if (observer) observer.disconnect();
  document.documentElement.lang = lang;
  document.title = tr('vozclone — Estudio de voz local');
  walk(document.body);
  document.querySelectorAll('[data-lang]').forEach((b) => { b.setAttribute('aria-pressed', String(b.dataset.lang === lang)); b.classList.toggle('on', b.dataset.lang === lang); });
  const sel = document.getElementById('lang-select'); if (sel) sel.value = lang;
  if (observer) observer.observe(document.body, { subtree: true, childList: true, characterData: true, attributes: true, attributeFilter: ATTRS });
}
window.setLang = (l) => {
  lang = l === 'es' ? 'es' : 'en';
  try { localStorage.setItem('eco-lang', lang); } catch {}
  apply();
  window.dispatchEvent(new Event('langchange'));
};
const nativeConfirm = window.confirm.bind(window);
window.confirm = (m) => nativeConfirm(tr(m));
window.addEventListener('DOMContentLoaded', () => {
  observer = new MutationObserver((records) => {
    observer.disconnect();
    for (const r of records) {
      if (r.type === 'childList') r.addedNodes.forEach(walk);
      else if (r.type === 'characterData') walk(r.target);
      else if (r.type === 'attributes') element(r.target);
    }
    observer.observe(document.body, { subtree: true, childList: true, characterData: true, attributes: true, attributeFilter: ATTRS });
  });
  apply();
});
})();
