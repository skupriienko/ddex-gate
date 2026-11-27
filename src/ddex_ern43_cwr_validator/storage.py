"""SQLite WAL-backed validation audit vault and commercial license/token helpers."""

import base64
import contextlib
import hashlib
import hmac
import json
import os
import sqlite3
from datetime import UTC, datetime
from pathlib import Path
from typing import Any


def create_offline_token(*, org: str, secret: str) -> str:
    """Create a deterministic HMAC-SHA256 signed offline token (ddex_cwr_offline_...)."""
    payload = json.dumps({"org": org, "tier": "commercial"}, separators=(",", ":"), sort_keys=True).encode()
    b64_payload = base64.urlsafe_b64encode(payload).decode().rstrip("=")
    sig = hmac.new(secret.encode(), b64_payload.encode(), hashlib.sha256).hexdigest()
    return f"ddex_cwr_offline_{b64_payload}.{sig}"


def verify_offline_token(token: str, *, secret: str) -> bool:
    """Verify an offline signed token locally without network calls."""
    prefix = "ddex_cwr_offline_"
    if not token.startswith(prefix):
        return False
    body = token[len(prefix) :]
    if "." not in body:
        return False
    b64_payload, sig = body.rsplit(".", 1)
    expected_sig = hmac.new(secret.encode(), b64_payload.encode(), hashlib.sha256).hexdigest()
    return hmac.compare_digest(sig, expected_sig)


def verify_paddle_signature(*, raw_body: bytes, signature_header: str, secret: str) -> bool:
    """Verify Paddle Merchant-of-Record HMAC-SHA256 webhook signature."""
    if not signature_header or not secret:
        return False
    parts: dict[str, str] = {}
    for item in signature_header.split(";"):
        if "=" in item:
            k, v = item.split("=", 1)
            parts[k.strip()] = v.strip()
    h1 = parts.get("h1", "")
    if not h1:
        return False
    expected = hmac.new(secret.encode(), raw_body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(h1, expected)


class AuditVault:
    """SQLite WAL-backed audit vault for validation events and commercial licenses."""

    def __init__(self, db_path: str | Path) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    def _init_schema(self) -> None:
        with contextlib.closing(sqlite3.connect(self.db_path)) as conn, conn:
            conn.execute("PRAGMA journal_mode=WAL;")
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS validation_audit (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    created_at TEXT NOT NULL,
                    standard TEXT NOT NULL,
                    valid INTEGER NOT NULL,
                    error_count INTEGER NOT NULL,
                    summary TEXT NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS licenses (
                    license_key TEXT PRIMARY KEY,
                    customer_id TEXT NOT NULL,
                    subscription_id TEXT NOT NULL,
                    active INTEGER NOT NULL,
                    created_at TEXT NOT NULL
                )
                """
            )

    def record_validation(self, *, standard: str, valid: bool, error_count: int, summary: str) -> None:
        now = datetime.now(UTC).isoformat()
        with contextlib.closing(sqlite3.connect(self.db_path)) as conn, conn:
            conn.execute(
                "INSERT INTO validation_audit (created_at, standard, valid, error_count, summary) VALUES (?, ?, ?, ?, ?)",
                (now, standard, 1 if valid else 0, error_count, summary),
            )

    def list_recent(self, *, limit: int = 20) -> list[dict[str, Any]]:
        with contextlib.closing(sqlite3.connect(self.db_path)) as conn:
            conn.row_factory = sqlite3.Row
            rows = conn.execute(
                "SELECT id, created_at, standard, valid, error_count, summary FROM validation_audit ORDER BY id DESC LIMIT ?",
                (limit,),
            ).fetchall()
            return [dict(row) for row in rows]

    def issue_license(self, *, customer_id: str, subscription_id: str) -> str:
        digest = hashlib.sha256(f"{customer_id}:{subscription_id}".encode()).hexdigest()[:24]
        license_key = f"ddex_cwr_live_{digest}"
        now = datetime.now(UTC).isoformat()
        with contextlib.closing(sqlite3.connect(self.db_path)) as conn, conn:
            conn.execute(
                """
                INSERT INTO licenses (license_key, customer_id, subscription_id, active, created_at)
                VALUES (?, ?, ?, 1, ?)
                ON CONFLICT(license_key) DO UPDATE SET active = 1
                """,
                (license_key, customer_id, subscription_id, now),
            )
        return license_key

    def is_license_active(self, license_key: str) -> bool:
        if not license_key:
            return False
        offline_secret = os.environ.get("DDEX_CWR_OFFLINE_SECRET", "")
        if offline_secret and verify_offline_token(license_key, secret=offline_secret):
            return True
        with contextlib.closing(sqlite3.connect(self.db_path)) as conn:
            row = conn.execute(
                "SELECT active FROM licenses WHERE license_key = ?",
                (license_key,),
            ).fetchone()
            return bool(row and row[0] == 1)
