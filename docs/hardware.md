# Hardware — English

The minimum target is a Ryzen 5 laptop with 8 GB RAM and no NVIDIA GPU. It has **not yet been tested**. Memory limits and a passing test suite do not substitute for running the complete workflow on that machine.

Measured on Apple M1, 16 GB RAM, CPU, 2026-12-06, cached models, synthetic Sharvard female reference, short Spanish sentence:

| Engine | Load | Voice preparation | Processing | Audio duration | RTF |
|---|---:|---:|---:|---:|---:|
| Pocket `6l` | 0.76 s | 1.39 s | 0.91 s | 3.84 s output | 0.236 |
| Pocket `castellano` | 3.23 s | 1.74 s | 3.06 s | 4.32 s output | 0.709 |
| Whisper small int8 | 0.37 s | — | 2.85 s | 17.97 s input | 0.158 |

The combined process peaked at approximately 3 GiB; this is a cumulative process peak, not an isolated measurement for each model. RTF excludes load/reference preparation and downloads. Do not extrapolate these short runs to long scripts or infer quality from speed. Models also passed an offline synthesis smoke check after the fixes; this does not replace a new benchmark campaign.

`6l` is the CPU default. Below 12 GB (or with unknown RAM), the engine manager loads TTS and ASR exclusively. The upload store is limited to 64 MiB, individual decoded inputs to 128 MiB, and synthesis output to five minutes. These bounds reduce risk but do not prove the 8 GB requirement. Close other memory-heavy applications and measure system memory/swap during validation.

Windows and Linux installation/tests are configured in `.github/workflows/tests.yml`; actual CI results remain pending because no remote is connected. Windows RAM detection uses `GlobalMemoryStatusEx`; memory reporting must not prevent startup.

No GPU adapter or remote GPU worker is currently validated. There are no measured GPU speedups, VRAM budgets or training timings for this project. A GPU is not required for the implemented CPU workflow. GPU recommendations and automatic acceleration must wait for model/device benchmarks; do not buy hardware based on the M1 CPU numbers above.

---

# Hardware — Español

El objetivo mínimo es un portátil Ryzen 5 con 8 GB de RAM y sin GPU NVIDIA. **Todavía no se ha probado**. Los límites de memoria y las pruebas correctas no sustituyen ejecutar el flujo completo en ese equipo.

Medido en Apple M1, 16 GB de RAM, CPU, 2026-12-06, modelos en caché, referencia sintética Sharvard femenina y una frase corta en castellano:

| Motor | Carga | Preparar voz | Procesamiento | Duración de audio | RTF |
|---|---:|---:|---:|---:|---:|
| Pocket `6l` | 0,76 s | 1,39 s | 0,91 s | 3,84 s de salida | 0,236 |
| Pocket `castellano` | 3,23 s | 1,74 s | 3,06 s | 4,32 s de salida | 0,709 |
| Whisper small int8 | 0,37 s | — | 2,85 s | 17,97 s de entrada | 0,158 |

El proceso conjunto alcanzó unos 3 GiB; es un pico acumulado del proceso, no una medida aislada de cada modelo. El RTF excluye carga, preparación de referencia y descargas. No extrapoles estas pruebas cortas a guiones largos ni deduzcas calidad a partir de velocidad. Los modelos también pasaron una comprobación de síntesis sin conexión tras los cambios; no sustituye una nueva campaña de medidas.

`6l` es la opción CPU predeterminada. Con menos de 12 GB (o RAM desconocida), el gestor carga TTS y ASR de forma exclusiva. El almacén de subidas se limita a 64 MiB, cada entrada decodificada a 128 MiB y la síntesis a cinco minutos de salida. Estos límites reducen riesgo, pero no demuestran el requisito de 8 GB. Cierra aplicaciones que consuman mucha memoria y mide memoria/swap del sistema durante la validación.

La instalación y pruebas de Windows/Linux están configuradas en `.github/workflows/tests.yml`; faltan resultados reales de CI porque no hay remoto conectado. En Windows, la RAM se detecta con `GlobalMemoryStatusEx`; la medición no debe impedir el arranque.

No hay un adaptador GPU ni worker remoto validados. El proyecto no dispone de medidas de aceleración GPU, presupuestos de VRAM ni tiempos de entrenamiento. La GPU no es necesaria para el flujo CPU implementado. Las recomendaciones de GPU y aceleración automática requieren medidas por modelo/dispositivo; no compres hardware basándote en las cifras CPU del M1 anteriores.
