# SPDX-License-Identifier: GPL-3.0-only
"""Cola de trabajos de un solo hilo: progreso, cancelación e historial."""

import json
import copy
import queue
import threading
import time
import uuid
from collections.abc import Callable
from pathlib import Path

from vozclone.storage import atomic_json

TERMINAL = frozenset(("terminado", "error", "cancelado", "interrumpido"))


class QueueFull(ValueError):
    """The bounded queue has no admission capacity left."""


class PersistenceError(OSError):
    """A durable request could not be saved; it was not admitted to the queue."""


class Cancelled(Exception):
    pass


class Job:
    def __init__(self, kind: str, label: str, meta: dict) -> None:
        self.id = uuid.uuid4().hex
        self.kind, self.label, self.meta = kind, label, meta
        self.state = "en cola"  # en cola, en curso, terminado, error, cancelado
        self.progress = 0.0
        self.detail = ""
        self.result: dict | None = None
        self.error: str | None = None
        self.created = time.time()
        self.finished: float | None = None
        self._cancel = threading.Event()
        self.request: dict | None = None

    def check(self) -> None:
        if self._cancel.is_set():
            raise Cancelled

    def update(self, progress: float, detail: str = "") -> None:
        self.progress, self.detail = max(0.0, min(1.0, progress)), detail

    def public(self) -> dict:
        return {"id": self.id, "kind": self.kind, "label": self.label, "state": self.state, "progress": round(self.progress, 3),
                "detail": self.detail, "result": self.result, "error": self.error, "created": self.created,
                "finished": self.finished, "meta": self.meta,
                "resumable": self.request is not None and self.state in ("cancelado", "error", "interrumpido")}


class JobQueue:
    def __init__(self, history_path: Path | None = None, keep: int = 100, *, max_pending: int = 32) -> None:
        if keep < 1 or max_pending < 1:
            raise ValueError("Los límites de la cola deben ser positivos.")
        self._queue: queue.Queue = queue.Queue()
        self._jobs: dict[str, Job] = {}
        self._fns: dict[str, Callable[[Job], dict]] = {}
        self._history_path, self._keep = history_path, keep
        self._history: list[dict] = []
        self._max_pending = max_pending
        self.persistence_error: str | None = None
        self._closed = False
        self._handlers: dict[str, Callable] = {}
        self._state_path = history_path.with_name("trabajos.json") if history_path else None
        if history_path and history_path.is_file():
            try:
                saved = json.loads(history_path.read_text(encoding="utf-8"))
                if not isinstance(saved, list) or any(not isinstance(item, dict) for item in saved):
                    raise ValueError("Formato de historial inválido")
                self._history = saved[-keep:]
            except (OSError, ValueError) as error:
                self._history = []
                self.persistence_error = str(error)
        if self._state_path and self._state_path.is_file():
            try:
                records = json.loads(self._state_path.read_text(encoding="utf-8"))
                if not isinstance(records, list):
                    raise ValueError("Estado de trabajos inválido")
                for record in records:
                    job = Job(record["kind"], record["label"], record["meta"])
                    if not isinstance(record.get("request"), dict):
                        continue
                    for key in ("id", "state", "created", "finished", "result", "error", "progress", "detail", "request"):
                        setattr(job, key, record[key])
                    if job.state not in TERMINAL:
                        job.state = "interrumpido"
                        job.detail = "La aplicación se cerró. Puedes reanudar los fragmentos guardados."
                        self._history = [entry for entry in self._history if entry.get("id") != job.id]
                        self._history.append(job.public())
                    self._jobs[job.id] = job
            except (OSError, ValueError, KeyError, TypeError) as error:
                self.persistence_error = str(error)
        self._lock = threading.RLock()
        self._worker = threading.Thread(target=self._run, daemon=True, name="vozclone-jobs")
        self._worker.start()

    def submit(self, kind: str, label: str, fn: Callable[[Job], dict], meta: dict | None = None,
               *, request: dict | None = None) -> Job:
        job = Job(kind, label, meta or {})
        job.request = request
        with self._lock:
            if self._closed:
                raise QueueFull("La cola está cerrada.")
            active = sum(j.state not in TERMINAL for j in self._jobs.values())
            if active >= self._max_pending:
                raise QueueFull(f"Cola llena (máximo {self._max_pending} trabajos activos). Espera a que termine alguno.")
            self._jobs[job.id] = job
            self._fns[job.id] = fn
            saved = self._persist_state()
            if request is not None and (self._state_path is None or not saved):
                self._jobs.pop(job.id)
                self._fns.pop(job.id)
                raise PersistenceError("No se pudo guardar el trabajo. Comprueba el espacio y los permisos antes de reintentarlo.")
            self._queue.put(job.id)
        return job

    def register_handler(self, kind: str, handler: Callable[[Job, dict], dict]) -> None:
        self._handlers[kind] = handler

    def resume(self, job_id: str) -> Job:
        with self._lock:
            job = self._jobs.get(job_id)
            if not job or not job.public()["resumable"] or job.kind not in self._handlers:
                raise ValueError("Este trabajo no se puede reanudar.")
            if self._closed or sum(j.state not in TERMINAL for j in self._jobs.values()) >= self._max_pending:
                raise QueueFull("No hay capacidad para reanudar el trabajo.")
            previous = (job.state, job.error, job.finished, job.result, job.progress, job.detail, job._cancel.is_set())
            job._cancel.clear()
            job.state, job.error, job.finished = "en cola", None, None
            job.result, job.progress, job.detail = None, 0.0, "Reanudando fragmentos guardados."
            self._fns[job.id] = lambda j: self._handlers[j.kind](j, j.request)
            if not self._persist_state():
                job.state, job.error, job.finished, job.result, job.progress, job.detail, cancelled = previous
                if cancelled:
                    job._cancel.set()
                self._fns.pop(job.id)
                raise PersistenceError("No se pudo guardar la reanudación. El trabajo anterior se conserva.")
            self._queue.put(job.id)
            return job

    def get(self, job_id: str) -> Job | None:
        return self._jobs.get(job_id)

    def cancel(self, job_id: str) -> bool:
        job = self._jobs.get(job_id)
        if not job or job.state not in ("en cola", "en curso"):
            return False
        job._cancel.set()
        return True

    def history(self) -> list[dict]:
        with self._lock:
            latest = {}
            for entry in reversed(self._history):
                latest.setdefault(entry.get("id"), entry)
            return copy.deepcopy(list(latest.values()))

    def clear_history(self) -> None:
        """Vacía el historial y los trabajos terminados (con sus guiones). Si no se puede guardar, no hace nada y avisa."""
        with self._lock:
            old_history, old_jobs = self._history, dict(self._jobs)
            self._history = []
            for key in [k for k, j in self._jobs.items() if j.state in TERMINAL]:
                del self._jobs[key]
            try:
                if self._history_path:
                    atomic_json(self._history_path, [])
                self._write_state()
            except BaseException:
                self._history, self._jobs = old_history, old_jobs
                try:  # si la mitad llegó a escribirse, se devuelve a su estado anterior
                    if self._history_path:
                        atomic_json(self._history_path, self._history)
                except Exception:
                    pass
                raise

    def drop_resume(self, predicate: Callable[[dict], bool], reason: str) -> None:
        """Quita la opción de reanudar a los trabajos cuya petición cumple `predicate` (p. ej. su muestra ya no existe)."""
        with self._lock:
            changed = False
            for job in self._jobs.values():
                if job.request is not None and job.state in TERMINAL and predicate(job.request):
                    job.request, job.detail, changed = None, reason, True
            for entry in self._history:
                job = self._jobs.get(entry.get("id"))
                if job is not None and job.request is None and entry.get("resumable"):
                    entry["resumable"], entry["detail"] = False, reason
            if changed:
                self._persist()

    def _persist(self) -> None:
        try:
            if self._history_path:
                atomic_json(self._history_path, self._history)
            if self._persist_state():
                self.persistence_error = None
        except (OSError, ValueError, TypeError) as error:
            # Persistence errors are observable; they must never kill the worker.
            self.persistence_error = str(error)

    def _write_state(self) -> None:
        if self._state_path:
            records = [dict(job.public(), request=job.request) for job in self._jobs.values() if job.request is not None]
            atomic_json(self._state_path, records)

    def _persist_state(self) -> bool:
        try:
            self._write_state()
            return True
        except (OSError, ValueError, TypeError) as error:
            self.persistence_error = str(error)
            return False

    def voice_files(self, voice_id: str) -> list[str]:
        """Audios de los trabajos terminados de una voz, sin tocar el historial."""
        with self._lock:
            entries = list(self._history) + [{"meta": j.meta, "state": j.state, "result": j.result} for j in self._jobs.values()]
        return list(dict.fromkeys(
            e["result"]["file"] for e in entries
            if (e.get("meta") or {}).get("voice_id") == voice_id and e.get("state") in TERMINAL and (e.get("result") or {}).get("file")))

    def purge_voice(self, voice_id: str) -> list[str]:
        """Quita del historial los trabajos terminados de una voz y devuelve los audios que generaron."""
        files: list[str] = []
        with self._lock:
            kept = []
            for entry in self._history:
                if (entry.get("meta") or {}).get("voice_id") == voice_id and entry.get("state") in TERMINAL:
                    if (entry.get("result") or {}).get("file"):
                        files.append(entry["result"]["file"])
                else:
                    kept.append(entry)
            self._history = kept
            for job_id, job in list(self._jobs.items()):
                if job.meta.get("voice_id") == voice_id and job.state in TERMINAL:
                    if (job.result or {}).get("file"):
                        files.append(job.result["file"])
                    del self._jobs[job_id]
            self._persist()
        return list(dict.fromkeys(files))

    def cancel_voice(self, voice_id: str) -> None:
        with self._lock:
            for job in self._jobs.values():
                if job.meta.get("voice_id") == voice_id and job.state not in TERMINAL:
                    job._cancel.set()

    def close(self, timeout: float = 2.0) -> None:
        with self._lock:
            if not self._closed:
                self._closed = True
                for job in self._jobs.values():
                    if job.state not in TERMINAL:
                        job._cancel.set()
                self._queue.put(None)
        self._worker.join(timeout)

    def _run(self) -> None:
        while True:
            job_id = self._queue.get()
            if job_id is None:
                self._queue.task_done()
                return
            with self._lock:
                job = self._jobs[job_id]
                fn = self._fns.pop(job.id)
            try:
                job.check()
                job.state = "en curso"
                with self._lock:
                    saved = self._persist_state()
                    if job.request is not None and not saved:
                        raise PersistenceError("No se puede actualizar el estado persistente del trabajo.")
                job.result = fn(job)
                job.check()
                job.state, job.progress = "terminado", 1.0
            except Cancelled:
                job.state, job.detail = "cancelado", "Cancelado."
            except Exception as error:  # el trabajo no debe tumbar el hilo
                job.state, job.error = "error", str(error) or error.__class__.__name__
            job.finished = time.time()
            if job.state == "terminado":
                job.request = None  # no es reanudable: el guion no se conserva en disco
            entry = job.public()
            entry["detail"] = job.detail
            if isinstance(entry.get("result"), dict) and "texts" in entry["result"]:
                entry["result"] = {k: v for k, v in entry["result"].items() if k != "texts"}  # el texto reconocido no se archiva
            with self._lock:
                self._history = (self._history + [entry])[-self._keep:]
                self._persist()
                # Never evict queued/running jobs: their ids still belong to the queue.
                completed = [key for key, item in self._jobs.items() if item.state in TERMINAL]
                for key in completed[:-self._keep]:
                    self._jobs.pop(key, None)
            self._queue.task_done()
