# Contributing

> Non-profit project, made only to learn about the subject. Still under development, but in principle a functional beta. · [Español más abajo](#contribuir)

Use Python 3.12 and `uv sync --locked`. Before a pull request run `uv run --locked ruff check src tests scripts` and `uv run --locked pytest -q`. CI runs the CPU tests on Windows, macOS and Ubuntu.

- Everything must work on CPU. A GPU may only accelerate.
- Every model adapter follows the protocols in `engines/base.py`, supports cancellation and returns audio in memory. All audio files are written through `export_audio`.
- Check the licence of every new dependency or model against GPL-3.0 and record it in `CREDITS.md` / `MODELS.md`.
- Never commit weights, datasets, voices, consent documents, generated audio or credentials (tokens, `.env`). The only audio in the repository is the two Sharvard examples attributed in `CREDITS.md`.
- Documentation goes first in English, then in Spanish, in the same file.
- Add regression tests for any observable failure you fix.

---

# Contribuir

> Proyecto sin ánimo de lucro, hecho solo para aprender sobre el tema. Aún en desarrollo, pero en principio es una beta funcional.

Usa Python 3.12 y `uv sync --locked`. Antes de una pull request ejecuta `uv run --locked ruff check src tests scripts` y `uv run --locked pytest -q`. El CI ejecuta las pruebas en CPU en Windows, macOS y Ubuntu.

- Todo debe funcionar en CPU. La GPU solo puede acelerar.
- Cada adaptador de modelo sigue los protocolos de `engines/base.py`, admite cancelación y devuelve el audio en memoria. Todos los archivos de audio se escriben con `export_audio`.
- Comprueba la licencia de cada dependencia o modelo nuevo frente a GPL-3.0 y regístrala en `CREDITS.md` / `MODELS.md`.
- No subas nunca pesos, datasets, voces, documentos de consentimiento, audio generado ni credenciales (tokens, `.env`). El único audio del repositorio son las dos voces de ejemplo de Sharvard atribuidas en `CREDITS.md`.
- La documentación va primero en inglés y después en español, en el mismo archivo.
- Añade pruebas de regresión para cualquier fallo observable que corrijas.
