"""Yerel depo (SQLite). Tüm kayıtlar run ad alanına bağlıdır (plan/EK-A, A8).

Depo yalnızca önbellek ve ajanın özel hafızasıdır; doğruluk kaynağı sunucudur.
"""

from __future__ import annotations

import json
import sqlite3
import time
from contextlib import contextmanager
from typing import Any, Iterator

_SCHEMA = """
CREATE TABLE IF NOT EXISTS meta (run TEXT, key TEXT, value TEXT, PRIMARY KEY (run, key));
CREATE TABLE IF NOT EXISTS events_seen (run TEXT, event_id TEXT, sequence INTEGER, type TEXT, lead_id TEXT,
    received_at REAL, PRIMARY KEY (run, event_id));
CREATE TABLE IF NOT EXISTS lead_ctx (run TEXT, lead_id TEXT, data TEXT, updated_at REAL, PRIMARY KEY (run, lead_id));
CREATE TABLE IF NOT EXISTS outbox (run TEXT, key TEXT, lead_id TEXT, kind TEXT, payload TEXT, status TEXT,
    attempts INTEGER DEFAULT 0, error TEXT, response TEXT, created_at REAL, done_at REAL, PRIMARY KEY (run, key));
CREATE TABLE IF NOT EXISTS timers (id INTEGER PRIMARY KEY AUTOINCREMENT, run TEXT, lead_id TEXT, kind TEXT,
    due_at TEXT, payload TEXT, status TEXT DEFAULT 'pending');
CREATE TABLE IF NOT EXISTS trace (seq INTEGER PRIMARY KEY AUTOINCREMENT, run TEXT, ts REAL, lead_id TEXT,
    kind TEXT, data TEXT);
"""


class Store:
    def __init__(self, path: str = ":memory:") -> None:
        self.db = sqlite3.connect(path)
        self.db.row_factory = sqlite3.Row
        self.db.executescript(_SCHEMA)
        self.run = "unset"

    def close(self) -> None:
        self.db.close()

    def set_run(self, run_key: str) -> None:
        self.run = run_key

    @contextmanager
    def tx(self) -> Iterator[None]:
        """Tek yerel işlem: içindeki yazmalar birlikte kalıcı olur ya da hiçbiri olmaz."""
        try:
            yield
            self.db.commit()
        except BaseException:
            self.db.rollback()
            raise

    # ------------------------------------------------------------------ meta

    def get_meta(self, key: str, default: Any = None) -> Any:
        row = self.db.execute("SELECT value FROM meta WHERE run=? AND key=?", (self.run, key)).fetchone()
        return json.loads(row["value"]) if row else default

    def set_meta(self, key: str, value: Any) -> None:
        self.db.execute("INSERT OR REPLACE INTO meta VALUES (?,?,?)", (self.run, key, json.dumps(value)))
        self.db.commit()

    # ------------------------------------------------------------------ olaylar

    def mark_event(self, event: dict[str, Any]) -> bool:
        """Olayı kaydeder. Daha önce görüldüyse False döner (tekilleştirme)."""
        cur = self.db.execute(
            "INSERT OR IGNORE INTO events_seen VALUES (?,?,?,?,?,?)",
            (self.run, event["event_id"], event.get("sequence"), event.get("event_type"),
             event.get("lead_id"), time.time()),
        )
        self.db.commit()
        return cur.rowcount == 1

    def event_count(self) -> int:
        return self.db.execute("SELECT COUNT(*) c FROM events_seen WHERE run=?", (self.run,)).fetchone()["c"]

    # ------------------------------------------------------------------ bağlam kaydı

    def load_ctx(self, lead_id: str) -> dict[str, Any] | None:
        row = self.db.execute("SELECT data FROM lead_ctx WHERE run=? AND lead_id=?", (self.run, lead_id)).fetchone()
        return json.loads(row["data"]) if row else None

    def save_ctx(self, lead_id: str, data: dict[str, Any]) -> None:
        self.db.execute(
            "INSERT OR REPLACE INTO lead_ctx VALUES (?,?,?,?)",
            (self.run, lead_id, json.dumps(data, ensure_ascii=False), time.time()),
        )
        self.db.commit()

    def lead_ids(self) -> list[str]:
        rows = self.db.execute("SELECT lead_id FROM lead_ctx WHERE run=?", (self.run,)).fetchall()
        return [r["lead_id"] for r in rows]

    # ------------------------------------------------------------------ giden kutusu

    def outbox_get(self, key: str) -> sqlite3.Row | None:
        return self.db.execute("SELECT * FROM outbox WHERE run=? AND key=?", (self.run, key)).fetchone()

    def outbox_put(self, key: str, lead_id: str | None, kind: str, payload: dict[str, Any]) -> None:
        self.db.execute(
            "INSERT OR REPLACE INTO outbox (run,key,lead_id,kind,payload,status,attempts,created_at) "
            "VALUES (?,?,?,?,?,'pending',0,?)",
            (self.run, key, lead_id, kind, json.dumps(payload, ensure_ascii=False), time.time()),
        )
        self.db.commit()

    def outbox_attempt(self, key: str) -> None:
        self.db.execute("UPDATE outbox SET attempts=attempts+1 WHERE run=? AND key=?", (self.run, key))
        self.db.commit()

    def outbox_done(self, key: str, response: Any) -> None:
        self.db.execute(
            "UPDATE outbox SET status='done', response=?, done_at=? WHERE run=? AND key=?",
            (json.dumps(response, ensure_ascii=False), time.time(), self.run, key),
        )
        self.db.commit()

    def outbox_rejected(self, key: str, error: str) -> None:
        self.db.execute("UPDATE outbox SET status='rejected', error=? WHERE run=? AND key=?", (error, self.run, key))
        self.db.commit()

    def outbox_rows(self, status: str | None = None, lead_id: str | None = None) -> list[sqlite3.Row]:
        sql, args = "SELECT * FROM outbox WHERE run=?", [self.run]
        if status:
            sql, args = sql + " AND status=?", args + [status]
        if lead_id:
            sql, args = sql + " AND lead_id=?", args + [lead_id]
        return self.db.execute(sql + " ORDER BY created_at", args).fetchall()

    # ------------------------------------------------------------------ zamanlayıcılar

    def add_timer(self, lead_id: str, kind: str, due_at: str, payload: dict[str, Any] | None = None) -> None:
        self.db.execute(
            "INSERT INTO timers (run,lead_id,kind,due_at,payload) VALUES (?,?,?,?,?)",
            (self.run, lead_id, kind, due_at, json.dumps(payload or {})),
        )
        self.db.commit()

    def due_timers(self, now_iso: str) -> list[sqlite3.Row]:
        return self.db.execute(
            "SELECT * FROM timers WHERE run=? AND status='pending' AND due_at<=? ORDER BY due_at",
            (self.run, now_iso),
        ).fetchall()

    def pending_timers(self, lead_id: str) -> list[sqlite3.Row]:
        return self.db.execute(
            "SELECT * FROM timers WHERE run=? AND lead_id=? AND status='pending'", (self.run, lead_id)
        ).fetchall()

    def finish_timer(self, timer_id: int, status: str = "done") -> None:
        self.db.execute("UPDATE timers SET status=? WHERE id=?", (status, timer_id))
        self.db.commit()

    def cancel_timers(self, lead_id: str) -> int:
        cur = self.db.execute(
            "UPDATE timers SET status='cancelled' WHERE run=? AND lead_id=? AND status='pending'", (self.run, lead_id)
        )
        self.db.commit()
        return cur.rowcount

    # ------------------------------------------------------------------ iz kaydı

    def trace(self, kind: str, lead_id: str | None, data: dict[str, Any]) -> None:
        self.db.execute(
            "INSERT INTO trace (run,ts,lead_id,kind,data) VALUES (?,?,?,?,?)",
            (self.run, time.time(), lead_id, kind, json.dumps(data, ensure_ascii=False, default=str)),
        )
        self.db.commit()

    def traces(self, lead_id: str | None = None, kind: str | None = None) -> list[dict[str, Any]]:
        sql, args = "SELECT * FROM trace WHERE run=?", [self.run]
        if lead_id:
            sql, args = sql + " AND lead_id=?", args + [lead_id]
        if kind:
            sql, args = sql + " AND kind=?", args + [kind]
        rows = self.db.execute(sql + " ORDER BY seq", args).fetchall()
        return [{"kind": r["kind"], "lead_id": r["lead_id"], "ts": r["ts"], **json.loads(r["data"])} for r in rows]
