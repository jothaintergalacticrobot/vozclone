# Concepts encountered

- **Sample rate:** samples per second. 24 kHz represents up to 12 kHz (half the rate: Nyquist). Upsampling does not recover missing information. https://en.wikipedia.org/wiki/Nyquist%E2%80%93Shannon_sampling_theorem
- **Bit depth:** precision per sample. 24 bits puts quantization noise well below the audible range. https://en.wikipedia.org/wiki/Audio_bit_depth
- **dBFS and clipping:** 0 dBFS is the maximum representable amplitude; values beyond it are clipped and distorted. https://en.wikipedia.org/wiki/DBFS
- **SNR:** signal to background noise ratio in dB. Here estimated by comparing strong/weak windows, for clip ranking rather than laboratory measurement. https://en.wikipedia.org/wiki/Signal-to-noise_ratio
- **RTF:** processing seconds per second of audio; below one means faster than playback. https://openvoice-tech.net/index.php/Real-time-factor
- **Seed:** TTS samples random noise; a seed selects a take and allows repeats within the same implementation/environment. https://pytorch.org/docs/stable/notes/randomness.html

- **Inter-sample peaks:** reconstruction may exceed the stored samples. The limiter/export measure a 4× oversampled waveform in bounded blocks; this is a practical approximation, not a certified broadcast meter.
- **Consent challenge:** a short-lived, voice/holder-bound single-use phrase prevents accepting arbitrary/replayed text; authorization is reviewed manually; there is no automatic speaker comparison, and neither step proves legal identity.
- **Atomic metadata:** write and sync a temporary file before replacing the old record. A process lock serializes voice changes with export/revocation.
- **Checkpoint:** completed audio chunks let a cancelled/interrupted synthesis resume without regenerating finished chunks; the consent must still be valid.

---

# Conceptos que van saliendo

- **Frecuencia de muestreo:** muestras por segundo. Con 24 kHz se representa hasta 12 kHz de audio (la mitad, límite de Nyquist). Remuestrear hacia arriba no recupera lo que falta. https://en.wikipedia.org/wiki/Nyquist%E2%80%93Shannon_sampling_theorem
- **Profundidad de bits:** precisión de cada muestra. 24 bits deja el ruido de cuantización muy por debajo de lo audible. https://en.wikipedia.org/wiki/Audio_bit_depth
- **dBFS y saturación:** 0 dBFS es el máximo representable; lo que lo supera se recorta y distorsiona. https://en.wikipedia.org/wiki/DBFS
- **SNR:** relación entre la señal y el ruido de fondo, en dB. Aquí se estima comparando las ventanas más fuertes con las más flojas; es una aproximación para ordenar clips, no una medida de laboratorio. https://en.wikipedia.org/wiki/Signal-to-noise_ratio
- **RTF (factor de tiempo real):** segundos de proceso por segundo de audio; por debajo de 1 es más rápido que escucharlo. https://openvoice-tech.net/index.php/Real-time-factor
- **Semilla:** el TTS parte de ruido aleatorio; cada semilla da una toma distinta y la misma semilla permite repetirla. https://pytorch.org/docs/stable/notes/randomness.html

- **Picos entre muestras:** la reconstrucción puede superar las muestras almacenadas. Limitador/exportación miden una forma de onda sobremuestreada 4× por bloques limitados; es una aproximación práctica, no un medidor de emisión certificado.
- **Desafío de consentimiento:** una frase de un solo uso, temporal y vinculada a voz/titular evita aceptar texto arbitrario o reutilizado; la autorización se revisa manualmente, sin comparación automática de hablantes, y ningún paso acredita identidad legal.
- **Metadatos atómicos:** se escribe y sincroniza un archivo temporal antes de sustituir el registro anterior. Un bloqueo entre procesos serializa cambios de voz con exportación/revocación.
- **Fragmento recuperable:** los fragmentos de audio terminados permiten reanudar síntesis cancelada/interrumpida sin regenerarlos; el consentimiento debe seguir vigente.
