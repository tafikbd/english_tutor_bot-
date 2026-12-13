"""Conversation history and the active document, stored in SQLite.

On Render the disk is temporary unless you attach a persistent disk and point
DATA_DIR at it, so this data is lost on redeploy or restart without one.
"""
from __future__ import annotations

import json
import sqlite3
import threading
import time
from pathlib import Path


class Memory:
    def __init__(self, data_dir: Path, keep: int):
        data_dir.mkdir(parents=True, exist_ok=True)
        self.keep = keep
        self._lock = threading.Lock()
        self.db = sqlite3.connect(data_dir / "bot.db", check_same_thread=False)
        with self.db:
            self.db.execute(
                "CREATE TABLE IF NOT EXISTS messages("
                "id INTEGER PRIMARY KEY, user_id INTEGER, role TEXT, content TEXT, ts REAL)"
            )
            self.db.execute("CREATE INDEX IF NOT EXISTS i_user ON messages(user_id, id)")
            self.db.execute("CREATE TABLE IF NOT EXISTS state(user_id INTEGER PRIMARY KEY, data TEXT)")
            self.db.execute("CREATE TABLE IF NOT EXISTS cache(key TEXT PRIMARY KEY, value TEXT)")

    def add(self, user_id: int, role: str, content: str) -> None:
        with self._lock, self.db:
            self.db.execute(
                "INSERT INTO messages(user_id, role, content, ts) VALUES(?,?,?,?)",
                (user_id, role, content, time.time()),
            )
            self.db.execute(
                "DELETE FROM messages WHERE user_id=? AND id NOT IN "
                "(SELECT id FROM messages WHERE user_id=? ORDER BY id DESC LIMIT ?)",
                (user_id, user_id, self.keep),
            )

    def history(self, user_id: int) -> list[dict]:
        with self._lock:
            rows = self.db.execute(
                "SELECT role, content FROM messages WHERE user_id=? ORDER BY id", (user_id,)
            ).fetchall()
        return [{"role": r, "content": c} for r, c in rows]

    def state(self, user_id: int) -> dict:
        with self._lock:
            row = self.db.execute("SELECT data FROM state WHERE user_id=?", (user_id,)).fetchone()
        return json.loads(row[0]) if row else {}

    def update(self, user_id: int, **changes) -> None:
        data = self.state(user_id)
        data.update(changes)
        data = {k: v for k, v in data.items() if v is not None}
        with self._lock, self.db:
            self.db.execute(
                "INSERT OR REPLACE INTO state(user_id, data) VALUES(?,?)",
                (user_id, json.dumps(data, ensure_ascii=False)),
            )

    def reset(self, user_id: int) -> None:
        old = self.state(user_id)
        kept = {k: old[k] for k in ("voice", "lang", "progress", "pin_id", "synced", "quiz_no") if k in old}
        with self._lock, self.db:
            self.db.execute("DELETE FROM messages WHERE user_id=?", (user_id,))
            self.db.execute("DELETE FROM state WHERE user_id=?", (user_id,))
        if kept:
            self.update(user_id, **kept)

    def cache_get(self, key: str) -> str | None:
        with self._lock:
            row = self.db.execute("SELECT value FROM cache WHERE key=?", (key,)).fetchone()
        return row[0] if row else None

    def cache_set(self, key: str, value: str) -> None:
        with self._lock, self.db:
            self.db.execute("INSERT OR REPLACE INTO cache(key, value) VALUES(?,?)", (key, value))

    def user_count(self) -> int:
        with self._lock:
            return self.db.execute("SELECT COUNT(DISTINCT user_id) FROM messages").fetchone()[0]

    def close(self) -> None:
        self.db.close()
