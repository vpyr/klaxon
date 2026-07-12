"""SQLite persistence: dedup state, last values, alert history, dead-letter."""
from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

from .models import Alert

SCHEMA = """
CREATE TABLE IF NOT EXISTS sent_alerts (
    fingerprint TEXT PRIMARY KEY,
    rule_id TEXT NOT NULL,
    key TEXT NOT NULL,
    sent_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS last_values (
    source TEXT NOT NULL,
    key TEXT NOT NULL,
    value REAL,
    PRIMARY KEY (source, key)
);
CREATE TABLE IF NOT EXISTS alert_history (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    rule_id TEXT NOT NULL,
    source TEXT NOT NULL,
    key TEXT NOT NULL,
    message TEXT NOT NULL,
    channel TEXT NOT NULL,
    delivered INTEGER NOT NULL,
    at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS dead_letter (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    rule_id TEXT NOT NULL,
    channel TEXT NOT NULL,
    payload TEXT NOT NULL,
    error TEXT NOT NULL,
    at TEXT NOT NULL
);
"""


class Storage:
    def __init__(self, path: str | Path = "alert_engine.db"):
        self.conn = sqlite3.connect(str(path))
        self.conn.row_factory = sqlite3.Row
        self.conn.executescript(SCHEMA)
        self.conn.commit()

    # --- dedup -----------------------------------------------------------
    def already_sent(self, fingerprint: str) -> bool:
        cur = self.conn.execute(
            "SELECT 1 FROM sent_alerts WHERE fingerprint = ?", (fingerprint,)
        )
        return cur.fetchone() is not None

    def mark_sent(self, alert: Alert, fingerprint: str) -> None:
        self.conn.execute(
            "INSERT OR IGNORE INTO sent_alerts VALUES (?, ?, ?, ?)",
            (fingerprint, alert.rule_id, alert.key, _now()),
        )
        self.conn.commit()

    # --- last values (for change detection) ------------------------------
    def get_last_value(self, source: str, key: str) -> float | None:
        cur = self.conn.execute(
            "SELECT value FROM last_values WHERE source = ? AND key = ?",
            (source, key),
        )
        row = cur.fetchone()
        return row["value"] if row else None

    def set_last_value(self, source: str, key: str, value: float) -> None:
        self.conn.execute(
            "INSERT INTO last_values (source, key, value) VALUES (?, ?, ?) "
            "ON CONFLICT(source, key) DO UPDATE SET value = excluded.value",
            (source, key, value),
        )
        self.conn.commit()

    # --- history & dead-letter -------------------------------------------
    def record_history(self, alert: Alert, channel: str, delivered: bool) -> None:
        self.conn.execute(
            "INSERT INTO alert_history "
            "(rule_id, source, key, message, channel, delivered, at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            (alert.rule_id, alert.source, alert.key, alert.message,
             channel, int(delivered), _now()),
        )
        self.conn.commit()

    def dead_letter(self, alert: Alert, channel: str, error: str) -> None:
        self.conn.execute(
            "INSERT INTO dead_letter (rule_id, channel, payload, error, at) "
            "VALUES (?, ?, ?, ?, ?)",
            (alert.rule_id, channel, json.dumps(alert.model_dump(mode="json")),
             error, _now()),
        )
        self.conn.commit()

    def history(self, limit: int = 50) -> list[dict]:
        cur = self.conn.execute(
            "SELECT * FROM alert_history ORDER BY id DESC LIMIT ?", (limit,)
        )
        return [dict(r) for r in cur.fetchall()]

    def dead_letters(self) -> list[dict]:
        cur = self.conn.execute("SELECT * FROM dead_letter ORDER BY id DESC")
        return [dict(r) for r in cur.fetchall()]

    def close(self) -> None:
        self.conn.close()


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()
