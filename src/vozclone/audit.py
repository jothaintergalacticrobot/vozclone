# SPDX-License-Identifier: GPL-3.0-only
"""Append-only application audit, separate from the user-clearable job history."""

import getpass
import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from contextlib import closing


class AuditLog:
    def __init__(self, path: Path):
        self.path = path
        with closing(sqlite3.connect(path)) as db, db:
            db.execute("PRAGMA journal_mode=WAL")
            db.execute("CREATE TABLE IF NOT EXISTS events (id INTEGER PRIMARY KEY, at TEXT NOT NULL, operator TEXT NOT NULL, action TEXT NOT NULL, voice_id TEXT, job_id TEXT, evidence TEXT NOT NULL)")

    def record(self, action: str, *, voice_id: str | None = None, job_id: str | None = None, **evidence):
        with closing(sqlite3.connect(self.path, timeout=5)) as db, db:
            db.execute("PRAGMA synchronous=FULL")
            db.execute("INSERT INTO events(at, operator, action, voice_id, job_id, evidence) VALUES(?,?,?,?,?,?)",
                       (datetime.now(timezone.utc).isoformat(), getpass.getuser(), action, voice_id, job_id,
                        json.dumps(evidence, ensure_ascii=False, allow_nan=False)))

    def exports(self) -> list[tuple[str, str]]:
        """(voz, trabajo) de cada audio exportado: permite reconstruir qué audios salieron de cada voz."""
        with closing(sqlite3.connect(self.path, timeout=5)) as db:
            rows = db.execute("SELECT voice_id, job_id FROM events WHERE action='generation.exported' "
                              "AND voice_id IS NOT NULL AND job_id IS NOT NULL").fetchall()
        return [(voice, job) for voice, job in rows]

    def estimate(self, model: str, characters: int, hardware: str) -> dict:
        with closing(sqlite3.connect(self.path, timeout=5)) as db:
            rows = db.execute("SELECT evidence FROM events WHERE action='generation.exported' ORDER BY id DESC LIMIT 200").fetchall()
        samples = []
        for (raw,) in rows:
            entry = json.loads(raw)
            if (entry.get("model") == model and entry.get("hardware") == hardware
                    and entry.get("characters", 0) > 0 and entry.get("wall_seconds", 0) > 0
                    and not entry.get("resumed")):
                samples.append(entry)
        if not samples:
            return {"seconds": None, "samples": 0, "reason": "Aún no hay medidas de este modelo en este equipo."}
        rate = sum(s["wall_seconds"] for s in samples) / sum(s["characters"] for s in samples)
        seconds = max(1, round(characters * rate))
        return {"seconds": seconds, "samples": len(samples), "range": [max(1, round(seconds * 0.5)), seconds * 2],
                "reason": "Orientación basada en trabajos completos medidos aquí; carga, texto y pausas pueden variar."}
