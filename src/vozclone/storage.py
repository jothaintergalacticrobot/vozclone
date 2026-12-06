# SPDX-License-Identifier: GPL-3.0-only
"""Atomic, durable writes for small local metadata files."""

import json
import os
import tempfile
import threading
import sys
from pathlib import Path

_LOCKS: dict[str, object] = {}
_REGISTRY_LOCK = threading.Lock()


class _ProcessLock:
    def __init__(self, path):
        self.path = path
        self.mutex = threading.RLock()
        self.local = threading.local()

    def __enter__(self):
        self.mutex.acquire()
        depth = getattr(self.local, "depth", 0)
        try:
            if depth == 0:
                stream = self.path.open("a+b")
                try:
                    if sys.platform == "win32":
                        import msvcrt
                        if self.path.stat().st_size == 0:
                            stream.write(b"\0")
                            stream.flush()
                        stream.seek(0)
                        msvcrt.locking(stream.fileno(), msvcrt.LK_LOCK, 1)
                    else:
                        import fcntl
                        fcntl.flock(stream.fileno(), fcntl.LOCK_EX)
                except BaseException:
                    stream.close()
                    raise
                self.local.stream = stream
            self.local.depth = depth + 1
            return self
        except BaseException:
            self.mutex.release()
            raise

    def __exit__(self, *exc):
        self.local.depth -= 1
        try:
            if self.local.depth == 0:
                stream = self.local.stream
                try:
                    if sys.platform == "win32":
                        import msvcrt
                        stream.seek(0)
                        msvcrt.locking(stream.fileno(), msvcrt.LK_UNLCK, 1)
                    else:
                        import fcntl
                        fcntl.flock(stream.fileno(), fcntl.LOCK_UN)
                finally:
                    stream.close()
        finally:
            self.mutex.release()


def process_lock(path: Path):
    with _REGISTRY_LOCK:
        return _LOCKS.setdefault(str(path.resolve()), _ProcessLock(path))


def atomic_json(path: Path, value: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    handle, temporary = tempfile.mkstemp(prefix=".metadata-", dir=path.parent)
    try:
        with os.fdopen(handle, "w", encoding="utf-8") as stream:
            json.dump(value, stream, ensure_ascii=False, indent=2, allow_nan=False)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
    finally:
        Path(temporary).unlink(missing_ok=True)


class InstanceInUse(RuntimeError):
    """Otro proceso ya está usando esta carpeta de datos."""


def exclusive_instance(path: Path):
    """Reserva `path` para este proceso mientras viva el objeto devuelto. Dos servidores sobre las mismas
    carpetas se pisarían la cola y el historial (cada uno guarda su copia): el segundo se niega a arrancar."""
    path.parent.mkdir(parents=True, exist_ok=True)
    stream = path.open("a+b")
    try:
        if sys.platform == "win32":
            import msvcrt
            if path.stat().st_size == 0:
                stream.write(b"\0")
                stream.flush()
            stream.seek(0)
            msvcrt.locking(stream.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(stream.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError as error:
        stream.close()
        raise InstanceInUse(str(path)) from error
    return stream
