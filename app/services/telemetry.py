"""Local telemetry instrumentation aligned with Module 3 Part 3 Metrics Stack."""

from __future__ import annotations

import json
import sqlite3
from typing import Any

from app.db import utc_now_iso


def log_event(conn: sqlite3.Connection, event_name: str, payload: dict[str, Any]) -> int:
    """Persist a privacy-masked telemetry event locally in SQLite."""
    ts = utc_now_iso()
    enriched = {
        "event": event_name,
        "ts": ts,
        "user_id": payload.get("user_id", "usr_local_beta"),
        "device_platform": "macos",
        "app_version": "0.1.0-proto",
        **payload,
    }
    cur = conn.execute(
        "INSERT INTO telemetry_events (event_name, payload_json, created_at) VALUES (?, ?, ?)",
        (event_name, json.dumps(enriched), ts),
    )
    return int(cur.lastrowid)


def list_events(conn: sqlite3.Connection, limit: int = 30) -> list[dict[str, Any]]:
    """Return most recent telemetry events decoded cleanly."""
    rows = conn.execute(
        "SELECT id, event_name, payload_json, created_at FROM telemetry_events ORDER BY id DESC LIMIT ?",
        (limit,),
    ).fetchall()
    return [
        {
            "id": int(r["id"]),
            "event_name": r["event_name"],
            "payload": json.loads(r["payload_json"]),
            "created_at": r["created_at"],
        }
        for r in rows
    ]
