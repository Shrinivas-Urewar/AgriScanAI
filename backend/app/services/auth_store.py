from __future__ import annotations

import hashlib
import hmac
import secrets
import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[3]
DB_PATH = PROJECT_ROOT / "storage" / "farmers.sqlite3"
SESSION_DAYS = 30


def _connect() -> sqlite3.Connection:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(DB_PATH, timeout=15)
    connection.row_factory = sqlite3.Row
    return connection


def initialize_auth_db() -> None:
    with _connect() as connection:
        connection.executescript(
            """
            CREATE TABLE IF NOT EXISTS farmers (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                email TEXT NOT NULL UNIQUE COLLATE NOCASE,
                password_hash TEXT NOT NULL,
                village TEXT NOT NULL DEFAULT '',
                farm_name TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS farmer_sessions (
                token_hash TEXT PRIMARY KEY,
                farmer_id INTEGER NOT NULL REFERENCES farmers(id) ON DELETE CASCADE,
                expires_at TEXT NOT NULL
            );
            CREATE INDEX IF NOT EXISTS idx_farmer_sessions_farmer ON farmer_sessions(farmer_id);
            """
        )


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _hash_password(password: str, salt: bytes | None = None) -> str:
    salt = salt or secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, 310_000)
    return f"pbkdf2_sha256$310000${salt.hex()}${digest.hex()}"


def _verify_password(password: str, stored: str) -> bool:
    try:
        algorithm, rounds, salt_hex, digest_hex = stored.split("$", 3)
        if algorithm != "pbkdf2_sha256":
            return False
        calculated = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), bytes.fromhex(salt_hex), int(rounds))
        return hmac.compare_digest(calculated.hex(), digest_hex)
    except (TypeError, ValueError):
        return False


def _farmer(record: sqlite3.Row) -> dict:
    return {
        "id": record["id"], "name": record["name"], "email": record["email"],
        "village": record["village"], "farm_name": record["farm_name"],
        "created_at": record["created_at"],
    }


def create_farmer(name: str, email: str, password: str, village: str = "", farm_name: str = "") -> dict:
    initialize_auth_db()
    now = _now().isoformat(timespec="seconds")
    try:
        with _connect() as connection:
            cursor = connection.execute(
                "INSERT INTO farmers (name, email, password_hash, village, farm_name, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (name.strip(), email.strip().lower(), _hash_password(password), village.strip(), farm_name.strip(), now, now),
            )
            farmer_id = cursor.lastrowid
            row = connection.execute("SELECT * FROM farmers WHERE id = ?", (farmer_id,)).fetchone()
    except sqlite3.IntegrityError as exc:
        raise ValueError("An account already exists for this email address.") from exc
    return _farmer(row)


def authenticate_farmer(email: str, password: str) -> dict | None:
    initialize_auth_db()
    with _connect() as connection:
        row = connection.execute("SELECT * FROM farmers WHERE email = ?", (email.strip().lower(),)).fetchone()
    return _farmer(row) if row and _verify_password(password, row["password_hash"]) else None


def create_session(farmer_id: int) -> str:
    initialize_auth_db()
    token = secrets.token_urlsafe(32)
    expiry = (_now() + timedelta(days=SESSION_DAYS)).isoformat(timespec="seconds")
    with _connect() as connection:
        connection.execute("DELETE FROM farmer_sessions WHERE expires_at <= ?", (_now().isoformat(timespec="seconds"),))
        connection.execute("INSERT INTO farmer_sessions (token_hash, farmer_id, expires_at) VALUES (?, ?, ?)", (hashlib.sha256(token.encode()).hexdigest(), farmer_id, expiry))
    return token


def get_farmer_for_token(token: str) -> dict | None:
    if not token:
        return None
    initialize_auth_db()
    with _connect() as connection:
        row = connection.execute(
            "SELECT farmers.* FROM farmer_sessions JOIN farmers ON farmers.id = farmer_sessions.farmer_id WHERE token_hash = ? AND expires_at > ?",
            (hashlib.sha256(token.encode()).hexdigest(), _now().isoformat(timespec="seconds")),
        ).fetchone()
    return _farmer(row) if row else None


def update_farmer(farmer_id: int, name: str, village: str, farm_name: str) -> dict:
    initialize_auth_db()
    with _connect() as connection:
        connection.execute("UPDATE farmers SET name = ?, village = ?, farm_name = ?, updated_at = ? WHERE id = ?", (name.strip(), village.strip(), farm_name.strip(), _now().isoformat(timespec="seconds"), farmer_id))
        row = connection.execute("SELECT * FROM farmers WHERE id = ?", (farmer_id,)).fetchone()
    return _farmer(row)


def delete_session(token: str) -> None:
    if token:
        with _connect() as connection:
            connection.execute("DELETE FROM farmer_sessions WHERE token_hash = ?", (hashlib.sha256(token.encode()).hexdigest(),))
