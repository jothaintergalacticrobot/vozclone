# SPDX-License-Identifier: GPL-3.0-only
"""Bound the request before multipart parsing, including chunked uploads."""

import asyncio
import tempfile

from starlette.responses import JSONResponse


class RequestLimitsMiddleware:
    def __init__(self, app):
        self.app = app
        self._uploads = asyncio.Semaphore(2)

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or scope["method"] in ("GET", "HEAD"):
            return await self.app(scope, receive, send)
        path = scope["path"]
        maximum = 121 * 1024 * 1024 if path.endswith("/consent") else 61 * 1024 * 1024 if path == "/api/clips" else 1024 * 1024
        headers = dict(scope["headers"])
        length = headers.get(b"content-length", b"0")
        if not length.isdigit() or int(length) > maximum:
            return await JSONResponse({"detail": "Petición demasiado grande."}, status_code=413)(scope, receive, send)
        with tempfile.SpooledTemporaryFile(max_size=1024 * 1024) as body:
            size = 0
            # El cupo de 2 lo ocupa solo la lectura del cuerpo, no el trabajo posterior: así una
            # revocación o una cancelación no esperan detrás de dos subidas lentas.
            async with self._uploads:
                while True:
                    message = await receive()
                    if message["type"] == "http.disconnect":
                        return
                    chunk = message.get("body", b"")
                    size += len(chunk)
                    if size > maximum:
                        return await JSONResponse({"detail": "Petición demasiado grande."}, status_code=413)(scope, receive, send)
                    body.write(chunk)
                    if not message.get("more_body", False):
                        break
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
