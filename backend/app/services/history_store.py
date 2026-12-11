"""Persistent SQLite storage for AgriScanAI crop-gap analysis runs."""
from __future__ import annotations
import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[3]
DB_PATH = PROJECT_ROOT / "database" / "agriscanai_history.sqlite3"


def _connect() -> sqlite3.Connection:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(DB_PATH, timeout=15)
    connection.row_factory = sqlite3.Row
    return connection


def initialize_history_db() -> None:
    """Create the analysis-history table if it does not already exist."""
    with _connect() as connection:
        connection.execute("""
            CREATE TABLE IF NOT EXISTS crop_gap_analyses (
                job_id TEXT PRIMARY KEY,
                created_at TEXT NOT NULL,
                input_filename TEXT NOT NULL,
                image_width INTEGER,
                image_height INTEGER,
                plant_count INTEGER NOT NULL DEFAULT 0,
                mean_confidence REAL,
                row_count INTEGER NOT NULL DEFAULT 0,
                candidate_gap_count INTEGER NOT NULL DEFAULT 0,
                annotated_image_url TEXT,
                result_json TEXT NOT NULL
            )
        """)
        connection.execute("CREATE INDEX IF NOT EXISTS idx_crop_gap_created_at ON crop_gap_analyses(created_at DESC)")
        columns = {row["name"] for row in connection.execute("PRAGMA table_info(crop_gap_analyses)").fetchall()}
        if "farmer_id" not in columns:
            connection.execute("ALTER TABLE crop_gap_analyses ADD COLUMN farmer_id INTEGER")
        connection.execute("CREATE INDEX IF NOT EXISTS idx_crop_gap_farmer_created ON crop_gap_analyses(farmer_id, created_at DESC)")


def save_analysis(result: dict[str, Any], farmer_id: int) -> dict[str, Any]:
    """Persist a completed analysis and return it with a UTC timestamp."""
    payload = dict(result)
    payload["created_at"] = payload.get("created_at") or datetime.now(timezone.utc).isoformat(timespec="seconds")
    dimensions = payload.get("image_dimensions") or {}
    plant_summary = payload.get("plant_summary") or {}
    rows = payload.get("row_summary") or []
    gaps = payload.get("candidate_gaps") or []
    values = (
        payload["job_id"], payload["created_at"], str(payload.get("input_filename") or "unknown"),
        dimensions.get("width"), dimensions.get("height"), int(plant_summary.get("plant_count") or 0),
        plant_summary.get("mean_confidence"), len(rows), len(gaps), payload.get("annotated_image_url"),
        json.dumps(payload, ensure_ascii=False), farmer_id,
    )
    with _connect() as connection:
        connection.execute("""
            INSERT INTO crop_gap_analyses (
                job_id, created_at, input_filename, image_width, image_height,
                plant_count, mean_confidence, row_count, candidate_gap_count,
                annotated_image_url, result_json, farmer_id
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(job_id) DO UPDATE SET
                created_at=excluded.created_at, input_filename=excluded.input_filename,
                image_width=excluded.image_width, image_height=excluded.image_height,
                plant_count=excluded.plant_count, mean_confidence=excluded.mean_confidence,
                row_count=excluded.row_count, candidate_gap_count=excluded.candidate_gap_count,
                annotated_image_url=excluded.annotated_image_url, result_json=excluded.result_json,
                farmer_id=excluded.farmer_id
        """, values)
    return payload


def list_analyses(farmer_id: int, limit: int = 50, offset: int = 0) -> list[dict[str, Any]]:
    """Return compact history summaries, newest first."""
    limit = min(max(int(limit), 1), 100)
    offset = max(int(offset), 0)
    with _connect() as connection:
        records = connection.execute("""
            SELECT job_id, created_at, input_filename, image_width, image_height,
                   plant_count, mean_confidence, row_count, candidate_gap_count,
                   annotated_image_url
            FROM crop_gap_analyses WHERE farmer_id = ?
            ORDER BY created_at DESC, job_id DESC LIMIT ? OFFSET ?
        """, (farmer_id, limit, offset)).fetchall()
    return [dict(record) for record in records]


def get_analysis(job_id: str, farmer_id: int) -> dict[str, Any] | None:
    """Return the full stored result for one analysis ID."""
    with _connect() as connection:
        record = connection.execute("SELECT result_json FROM crop_gap_analyses WHERE job_id = ? AND farmer_id = ?", (job_id, farmer_id)).fetchone()
    return json.loads(record["result_json"]) if record else None


def count_analyses(farmer_id: int) -> int:
    with _connect() as connection:
        record = connection.execute("SELECT COUNT(*) AS total FROM crop_gap_analyses WHERE farmer_id = ?", (farmer_id,)).fetchone()
    return int(record["total"])
