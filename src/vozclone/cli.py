# SPDX-License-Identifier: GPL-3.0-only
"""Línea de órdenes. Aquí no hay lógica de audio."""

import argparse
import sys
import time
import json
import hashlib
import shutil
from pathlib import Path

from vozclone.audio import export_audio, load_audio
from vozclone.script import close_sentence
from vozclone.voices import VoiceLibrary, VoiceNotFound
from vozclone.engines.catalog import engine_manifest
from vozclone.pipeline import render_script

MODEL_NAMES = ("6l", "24l", "castellano")  # Pocket TTS; las voces catalanas usan Matxa y ignoran --modelo


def peak_ram_gb() -> float:
    # ru_maxrss viene en bytes en macOS y en KiB en Linux. No existe en Windows.
    try:
        import resource
    except ImportError:
        return 0.0  # unavailable, never prevent Windows startup
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return peak / (1024**3 if sys.platform == "darwin" else 1024**2)


def peak_ram_label() -> str:
    peak = peak_ram_gb()
    return f"{peak:.2f}GB" if peak else "no disponible"


NOTICE = ("vozclone: non-profit tool, made only to learn about the subject; still under development, but in principle a functional beta. / "
          "Herramienta sin ánimo de lucro, creada solo para aprender sobre el tema; aún en desarrollo, pero en principio una beta funcional.")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="voz", description=__doc__, epilog=NOTICE)
    commands = parser.add_subparsers(dest="command", required=True)
    tts = commands.add_parser("tts", help="texto a voz")
    tts.add_argument("--texto", required=True)
    tts_voice = tts.add_mutually_exclusive_group(required=True)
    tts_voice.add_argument("--ref", type=Path, help="referencia ya registrada en la biblioteca")
    tts_voice.add_argument("--voz", help="identificador de voz autorizada")
    tts.add_argument("--datos", type=Path, default=Path("voices"))
    tts.add_argument("--salida", type=Path, required=True)
    tts.add_argument("--modelo", choices=MODEL_NAMES, default="6l")
    tts.add_argument("--semilla", type=int, default=1234)
    tts.add_argument("--sobrescribir", action="store_true")
    vc = commands.add_parser("vc", help="voz a voz: transcribe el audio y lo dice con la voz de referencia")
    vc.add_argument("--entrada", type=Path, required=True, help="audio a convertir")
    vc_voice = vc.add_mutually_exclusive_group(required=True)
    vc_voice.add_argument("--ref", type=Path, help="referencia ya registrada en la biblioteca")
    vc_voice.add_argument("--voz", help="identificador de voz autorizada")
    vc.add_argument("--datos", type=Path, default=Path("voices"))
    vc.add_argument("--salida", type=Path, required=True)
    vc.add_argument("--modelo", choices=MODEL_NAMES, default="castellano")
    vc.add_argument("--semilla", type=int, default=1234)
    vc.add_argument("--texto", help="saltar la transcripción y usar este texto (corregido a mano)")
    vc.add_argument("--sobrescribir", action="store_true")
    web = commands.add_parser("web", help="abre la interfaz en el navegador (solo en este ordenador)")
    web.add_argument("--puerto", type=int, default=8765)
    web.add_argument("--datos", type=Path, default=Path("voices"), help="carpeta de las voces creadas")
    web.add_argument("--salidas", type=Path, default=Path("salidas"), help="carpeta de los audios generados")
    web.add_argument("--no-abrir", action="store_true", help="no abrir el navegador")
    return parser


def authorized_reference(args):
    from vozclone.examples import examples_dir

    library = VoiceLibrary(args.datos, examples_dir())
    voice_id = args.voz or library.id_for_reference(args.ref)
    reference, _ = library.reference_for_use(voice_id)
    if reference is None:  # voz fija catalana: se usa el motor Matxa, no Pocket TTS
        args.modelo = "matxa"
    return library, voice_id, reference


def build_engine(args, library, voice_id, reference):
    """Importación tardía: torch y onnxruntime tardan en cargar y la ayuda no los necesita."""
    if reference is None:
        from vozclone.engines.matxa import MatxaEngine

        engine = MatxaEngine()
        engine.set_speaker(library.get(voice_id).speaker)
        return engine
    from vozclone.engines.pocket import PocketEngine

    engine = PocketEngine(args.modelo)
    engine.set_voice(reference)
    return engine


def render_cli(engine, args, library, voice_id, text):
    voice = library.get(voice_id)
    context = {"voice_id": voice_id, "engine": engine_manifest(args.modelo),
               "reference_sha256": hashlib.sha256(
                   f"matxa:{voice.speaker}".encode() if voice.engine == "matxa" else voice.reference_path.read_bytes()).hexdigest()}
    signature = hashlib.sha256(json.dumps([text, args.semilla, context], sort_keys=True).encode()).hexdigest()
    checkpoint = args.salida.parent / "_partials" / f"cli-{signature}"
    def check():
        with library.export_guard(voice_id):
            pass
    try:
        audio, _ = render_script(engine, [text], [], seed=args.semilla, check=check,
                                 progress=lambda f, detail: print(f"{f:.0%} {detail}"),
                                 checkpoint_dir=checkpoint, checkpoint_context=json.dumps(context, sort_keys=True))
        shutil.rmtree(checkpoint, ignore_errors=True)  # completado: los fragmentos intermedios sobran
        return audio
    finally:
        try:
            usable = library.get(voice_id).usable
        except VoiceNotFound:
            usable = False
        if not usable:
            shutil.rmtree(checkpoint, ignore_errors=True)


def run_vc(args: argparse.Namespace) -> None:
    if args.salida.exists() and not args.sobrescribir:
        raise SystemExit(f"Ya existe: {args.salida} (usa --sobrescribir)")
    library, voice_id, reference = authorized_reference(args)
    source = load_audio(args.entrada)

    start = time.perf_counter()
    if args.texto is not None:
        text = args.texto.strip()
    else:
        from vozclone.engines.whisper import WhisperTranscriber

        # Con una voz catalana, el audio de entrada se entiende como catalán.
        text = close_sentence(WhisperTranscriber().transcribe(source, language="ca" if reference is None else "es"))
    transcribed = time.perf_counter()
    if not text.strip(",;:.- "):  # antes de cargar ningún motor
        raise SystemExit("No se detectó habla en el audio de entrada (o el texto está vacío); no hay nada que sintetizar.")
    if len(text) > 12_000:
        raise ValueError("El texto supera 12.000 caracteres; divide el trabajo.")
    print(f"texto: {text}")

    engine = build_engine(args, library, voice_id, reference)
    ready = time.perf_counter()
    audio = render_cli(engine, args, library, voice_id, text)
    done = time.perf_counter()
    with library.export_guard(voice_id):
        export_audio(audio, args.salida, overwrite=args.sobrescribir)
        library.audit.record("generation.exported", voice_id=voice_id, model=args.modelo, seed=args.semilla,
                             entrypoint="cli.vc", output=str(args.salida), engine=engine_manifest(args.modelo),
                             output_sha256=hashlib.sha256(args.salida.read_bytes()).hexdigest(),
                             text_sha256=hashlib.sha256(text.encode()).hexdigest())
    print(
        f"transcripción={transcribed - start:.1f}s (RTF={(transcribed - start) / source.duration:.2f}) "
        f"carga+voz={ready - transcribed:.1f}s generación={done - ready:.1f}s "
        f"(RTF={(done - ready) / audio.duration:.2f}) RAM_pico={peak_ram_label()}"
    )


def run_web(args: argparse.Namespace) -> None:
    import threading
    import webbrowser

    import uvicorn

    from vozclone.web.app import build_services, create_app

    from vozclone.storage import InstanceInUse, exclusive_instance

    try:  # se conservan hasta salir: el sistema los libera aunque el proceso muera
        _held = [exclusive_instance(folder / ".vozclone-web.lock") for folder in dict.fromkeys((args.salidas, args.datos))]
    except InstanceInUse:
        raise SystemExit("Ya hay otra instancia de «voz web» usando estas carpetas de datos o de salidas. "
                         "Ciérrala antes de abrir otra: dos servidores sobre las mismas carpetas se pisarían el historial.")
    from vozclone.examples import examples_dir

    examples = examples_dir()
    app = create_app(build_services(args.datos, args.salidas, examples))
    url = f"http://127.0.0.1:{args.puerto}"
    print(f"Interfaz en {url} (solo accesible desde este ordenador). Ctrl+C para salir.")
    if not args.no_abrir:
        threading.Timer(1.0, webbrowser.open, args=(url,)).start()
    uvicorn.run(app, host="127.0.0.1", port=args.puerto, log_level="warning")


def main(argv: list[str] | None = None) -> None:
    args = build_parser().parse_args(argv)
    print(NOTICE, file=sys.stderr)
    if args.command == "vc":
        run_vc(args)
        return
    if args.command == "web":
        run_web(args)
        return
    # Antes de cargar el modelo, para no esperar y fallar al final.
    if args.salida.exists() and not args.sobrescribir:
        raise SystemExit(f"Ya existe: {args.salida} (usa --sobrescribir)")
    library, voice_id, reference = authorized_reference(args)

    # Importación tardía: torch tarda en cargar y la ayuda no lo necesita.
    if len(args.texto) > 12_000:
        raise ValueError("El texto supera 12.000 caracteres; divide el trabajo.")
    start = time.perf_counter()
    engine = build_engine(args, library, voice_id, reference)
    loaded = prepared = time.perf_counter()
    audio = render_cli(engine, args, library, voice_id, args.texto)
    done = time.perf_counter()
    with library.export_guard(voice_id):
        export_audio(audio, args.salida, overwrite=args.sobrescribir)
        library.audit.record("generation.exported", voice_id=voice_id, model=args.modelo, seed=args.semilla,
                             entrypoint="cli.tts", output=str(args.salida), engine=engine_manifest(args.modelo),
                             output_sha256=hashlib.sha256(args.salida.read_bytes()).hexdigest(),
                             text_sha256=hashlib.sha256(args.texto.encode()).hexdigest())

    # RTF: segundos de proceso por segundo de audio; menos de 1 gana al tiempo real.
    print(
        f"modelo={args.modelo} carga={loaded - start:.1f}s voz={prepared - loaded:.1f}s "
        f"generación={done - prepared:.1f}s audio={audio.duration:.1f}s "
        f"RTF={(done - prepared) / audio.duration:.2f} RAM_pico={peak_ram_label()}"
    )
