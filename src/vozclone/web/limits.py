# SPDX-License-Identifier: GPL-3.0-only
"""Bound the request before multipart parsing, including chunked uploads.

Las subidas (muestras y consentimientos) comparten un cupo pequeño y tienen límite de tiempo: una conexión
que deja el cuerpo a medias no puede retener plazas ni bloquear a las demás. Las operaciones de control
(revocar, cancelar, descargar modelos) y el resto de peticiones pequeñas NO usan ese cupo: su cuerpo está
acotado a 1 MiB y a unos segundos, así que una revocación nunca espera detrás de una subida lenta.
"""

import asyncio
import tempfile

from starlette.responses import JSONResponse

UPLOAD_SLOTS = 2
UPLOAD_IDLE = 15.0  # segundos sin recibir un trozo
UPLOAD_TOTAL = 120.0  # segundos en total para recibir una subida (es un servidor local: debería ser inmediato)
SMALL_IDLE = 5.0
SMALL_TOTAL = 10.0


def is_upload(path: str) -> bool:
    return path == "/api/clips" or path.endswith("/consent")


class RequestLimitsMiddleware:
    def __init__(self, app, *, upload_slots: int = UPLOAD_SLOTS, upload_idle: float = UPLOAD_IDLE,
                 upload_total: float = UPLOAD_TOTAL, small_idle: float = SMALL_IDLE, small_total: float = SMALL_TOTAL):
        self.app = app
        self._uploads = asyncio.Semaphore(upload_slots)
        self._timeouts = {True: (upload_idle, upload_total), False: (small_idle, small_total)}

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or scope["method"] in ("GET", "HEAD"):
            return await self.app(scope, receive, send)
        path = scope["path"]
        upload = is_upload(path)
        maximum = 121 * 1024 * 1024 if path.endswith("/consent") else 61 * 1024 * 1024 if path == "/api/clips" else 1024 * 1024
        headers = dict(scope["headers"])
        length = headers.get(b"content-length", b"0")
        if not length.isdigit() or int(length) > maximum:
            return await JSONResponse({"detail": "Petición demasiado grande."}, status_code=413)(scope, receive, send)
        idle, total = self._timeouts[upload]
        with tempfile.SpooledTemporaryFile(max_size=1024 * 1024) as body:
            try:
                if upload:
                    async with self._uploads:  # solo mientras se recibe el cuerpo, no durante el trabajo posterior
                        size = await self._read(body, receive, maximum, idle, total)
                else:
                    size = await self._read(body, receive, maximum, idle, total)
            except asyncio.TimeoutError:
                return await JSONResponse({"detail": "La petición tardó demasiado en llegar."}, status_code=408)(scope, receive, send)
            if size is None:  # desconexión
                return
            if size < 0:
                return await JSONResponse({"detail": "Petición demasiado grande."}, status_code=413)(scope, receive, send)
            body.seek(0)
            finished = False

            async def replay():
                nonlocal finished
                if finished:
                    return await receive()
                chunk = body.read(65_536)
                more = body.tell() < size
                finished = not more
                return {"type": "http.request", "body": chunk, "more_body": more}

            await self.app(scope, replay, send)

    @staticmethod
    async def _read(body, receive, maximum: int, idle: float, total: float):
        """Copia el cuerpo a `body`. Devuelve su tamaño, -1 si excede el máximo o None si el cliente se fue."""
        loop = asyncio.get_running_loop()
        deadline = loop.time() + total
        size = 0
        while True:
            remaining = deadline - loop.time()
            if remaining <= 0:
                raise asyncio.TimeoutError
            message = await asyncio.wait_for(receive(), timeout=min(idle, remaining))
            if message["type"] == "http.disconnect":
                return None
            chunk = message.get("body", b"")
            size += len(chunk)
            if size > maximum:
                return -1
            body.write(chunk)
            if not message.get("more_body", False):
                return size
