from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[3]
DB_PATH = PROJECT_ROOT / "storage" / "chat_reports.sqlite3"
ALLOWED_MODULES = {"crop_gap", "disease", "fertilizer", "soil", "field_analysis"}


def _connect() -> sqlite3.Connection:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(DB_PATH, timeout=15)
    connection.row_factory = sqlite3.Row
    return connection


def initialize_chat_report_db() -> None:
    with _connect() as connection:
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS assistant_reports (
                report_key TEXT PRIMARY KEY,
                module TEXT NOT NULL,
                report_id TEXT NOT NULL,
                title TEXT NOT NULL,
                created_at TEXT NOT NULL,
                payload_json TEXT NOT NULL
            )
            """
        )
        columns = {row["name"] for row in connection.execute("PRAGMA table_info(assistant_reports)").fetchall()}
        if "farmer_id" not in columns:
            connection.execute("ALTER TABLE assistant_reports ADD COLUMN farmer_id INTEGER")
        connection.execute(
            "CREATE INDEX IF NOT EXISTS idx_assistant_reports_module_time "
            "ON assistant_reports(module, created_at DESC)"
        )


def save_chat_report(
    *,
    module: str,
    report_id: str,
    title: str,
    payload: dict[str, Any],
    created_at: str | None = None, farmer_id: int | None = None,
) -> dict[str, Any]:
    if module not in ALLOWED_MODULES:
        raise ValueError(f"Unsupported report module: {module}")
    initialize_chat_report_db()
    created = created_at or datetime.now(timezone.utc).isoformat(timespec="seconds")
    report_key = f"{module}:{report_id}"
    json_text = json.dumps(payload, ensure_ascii=False, default=str)
    if len(json_text.encode("utf-8")) > 80_000:
        raise ValueError("Report context is too large (maximum 80 KB). Send a concise summary.")
    with _connect() as connection:
        connection.execute(
            """
            INSERT INTO assistant_reports
                (report_key, module, report_id, title, created_at, payload_json, farmer_id)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(report_key) DO UPDATE SET
                title=excluded.title,
                created_at=excluded.created_at,
                payload_json=excluded.payload_json, farmer_id=excluded.farmer_id
            """,
            (report_key, module, str(report_id)[:120], str(title)[:180], created, json_text, farmer_id),
        )
    return {
        "report_key": report_key,
        "module": module,
        "report_id": str(report_id),
        "title": str(title)[:180],
        "created_at": created,
    }


def list_chat_reports(farmer_id: int, limit_per_module: int = 6) -> list[dict[str, Any]]:
    initialize_chat_report_db()
    limit_per_module = min(max(int(limit_per_module), 1), 20)
    result: list[dict[str, Any]] = []
    with _connect() as connection:
        for module in sorted(ALLOWED_MODULES):
            records = connection.execute(
                """
                SELECT report_key, module, report_id, title, created_at, payload_json
                FROM assistant_reports
                WHERE module = ? AND farmer_id = ?
                ORDER BY created_at DESC
                LIMIT ?
                """,
                (module, farmer_id, limit_per_module),
            ).fetchall()
            for record in records:
                try:
                    payload = json.loads(record["payload_json"])
                except json.JSONDecodeError:
                    payload = {"error": "Stored report JSON could not be parsed."}
                result.append({
                    "report_key": record["report_key"],
                    "module": record["module"],
                    "report_id": record["report_id"],
                    "title": record["title"],
                    "created_at": record["created_at"],
                    "payload": payload,
                })
    result.sort(key=lambda item: item["created_at"], reverse=True)
    return result


def count_chat_reports(farmer_id: int) -> dict[str, int]:
    initialize_chat_report_db()
    counts = {module: 0 for module in sorted(ALLOWED_MODULES)}
    with _connect() as connection:
        rows = connection.execute(
            "SELECT module, COUNT(*) AS total FROM assistant_reports WHERE farmer_id = ? GROUP BY module", (farmer_id,)
        ).fetchall()
    for row in rows:
        counts[row["module"]] = int(row["total"])
    return counts
