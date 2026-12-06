# SPDX-License-Identifier: GPL-3.0-only
"""Carga los modelos al hacer falta y los descarga tras un rato sin uso (RAM limitada)."""

import gc
import os
import threading
import sys
from collections.abc import Callable
from contextlib import contextmanager


def total_ram_gb() -> float:
    if sys.platform == "win32":
        import ctypes
        class MemoryStatus(ctypes.Structure):
            _fields_ = [("length", ctypes.c_uint32), ("load", ctypes.c_uint32)] + [
                (name, ctypes.c_uint64) for name in ("total", "available", "page_total", "page_available",
                                                    "virtual_total", "virtual_available", "extended_available")]
        status = MemoryStatus()
        status.length = ctypes.sizeof(status)
        if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)):
            return status.total / 1024**3
        return 0.0
    try:
        return os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES") / 1024**3
    except (ValueError, OSError, AttributeError):
        return 0.0


class Engines:
    def __init__(self, tts_factory: Callable, stt_factory: Callable, *, idle_seconds: float = 180.0,
                 exclusive: bool | None = None) -> None:
        self._tts_factory, self._stt_factory = tts_factory, stt_factory
        self._idle = idle_seconds
        # Con poca memoria, nunca se tienen los dos modelos cargados a la vez.
        ram = total_ram_gb()
        self._exclusive = exclusive if exclusive is not None else ram < 12
        self._lock = threading.RLock()
        self._tts = None
        self._tts_name: str | None = None
        self._stt = None
        self._timer: threading.Timer | None = None
        self._invalidate = threading.Event()

    def invalidate_voice(self) -> None:
        self._invalidate.set()
        if self._lock.acquire(blocking=False):
            try:
                self._drop("tts")
                self._invalidate.clear()
            finally:
                self._lock.release()

    @property
    def loaded(self) -> dict:
        return {"tts": self._tts_name, "stt": self._stt is not None}

    def _drop(self, which: str) -> None:
        if which == "tts":
            self._tts, self._tts_name = None, None
        else:
            self._stt = None
        gc.collect()

    def unload_all(self) -> None:
        with self._lock:
            self._drop("tts")
            self._drop("stt")

    def close(self) -> None:
        with self._lock:
            if self._timer:
                self._timer.cancel()
                self._timer = None
            self.unload_all()

    def _arm(self) -> None:
        if self._timer:
            self._timer.cancel()
        if self._idle > 0:
            self._timer = threading.Timer(self._idle, self._on_idle)
            self._timer.daemon = True
            self._timer.start()

    def _on_idle(self) -> None:
        if self._lock.acquire(blocking=False):  # si hay un trabajo en curso, se reintenta luego
            try:
                self.unload_all()
            finally:
                self._lock.release()
        else:
            self._arm()

    @contextmanager
    def use_tts(self, model: str):
        with self._lock:
            if self._timer:
                self._timer.cancel()
            if self._exclusive and self._stt is not None:
                self._drop("stt")
            if self._tts is None or self._tts_name != model:
                self._drop("tts")
                self._tts, self._tts_name = self._tts_factory(model), model
            try:
                yield self._tts
            finally:
                if self._invalidate.is_set():
                    self._drop("tts")
                    self._invalidate.clear()
                self._arm()

    @contextmanager
    def use_stt(self):
        with self._lock:
            if self._timer:
                self._timer.cancel()
            if self._exclusive and self._tts is not None:
                self._drop("tts")
            if self._stt is None:
                self._stt = self._stt_factory()
            try:
                yield self._stt
            finally:
                self._arm()
