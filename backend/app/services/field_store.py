from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[3]
DB_PATH = PROJECT_ROOT / "database" / "field_records.sqlite3"


def _connect() -> sqlite3.Connection:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(DB_PATH, timeout=15)
    connection.row_factory = sqlite3.Row
    return connection


def initialize_field_db() -> None:
    with _connect() as connection:
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS field_records (
                record_id TEXT PRIMARY KEY,
                created_at TEXT NOT NULL,
                field_name TEXT NOT NULL,
                crop TEXT NOT NULL,
                location TEXT,
                area_ha REAL,
                crop_stage TEXT,
                sample_date TEXT,
                notes TEXT,
                crop_gap_job_id TEXT,
                record_json TEXT NOT NULL
            )
            """
        )
        connection.execute(
            "CREATE INDEX IF NOT EXISTS idx_field_records_created_at "
            "ON field_records(created_at DESC)"
        )


def save_field_record(record: dict[str, Any]) -> dict[str, Any]:
    payload = dict(record)
    payload["created_at"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    with _connect() as connection:
        connection.execute(
            """
            INSERT INTO field_records (
                record_id, created_at, field_name, crop, location, area_ha,
                crop_stage, sample_date, notes, crop_gap_job_id, record_json
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                payload["record_id"], payload["created_at"], payload["field_name"],
                payload["crop"], payload.get("location"), payload.get("area_ha"),
                payload.get("crop_stage"), payload.get("sample_date"),
                payload.get("notes"), payload.get("crop_gap_job_id"),
                json.dumps(payload, ensure_ascii=False),
            ),
        )
    return payload


def list_field_records(limit: int = 50, offset: int = 0) -> list[dict[str, Any]]:
    limit = min(max(int(limit), 1), 100)
    offset = max(int(offset), 0)
    with _connect() as connection:
        rows = connection.execute(
            "SELECT record_json FROM field_records "
            "ORDER BY created_at DESC, record_id DESC LIMIT ? OFFSET ?",
            (limit, offset),
        ).fetchall()
    return [json.loads(row["record_json"]) for row in rows]


def count_field_records() -> int:
    with _connect() as connection:
        row = connection.execute("SELECT COUNT(*) AS total FROM field_records").fetchone()
    return int(row["total"])


def get_field_record(record_id: str) -> dict[str, Any] | None:
    with _connect() as connection:
        row = connection.execute(
            "SELECT record_json FROM field_records WHERE record_id = ?", (record_id,)
        ).fetchone()
    return json.loads(row["record_json"]) if row else None
