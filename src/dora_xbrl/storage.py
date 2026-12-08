"""SQLite WAL Zero-Custody WORM Audit Vault & Idempotent MoR Webhook Ledger."""

from __future__ import annotations

import contextlib
import hashlib
import hmac
import secrets
import sqlite3
from datetime import UTC, datetime
from pathlib import Path
from typing import Any


class LicenseVault:
    """SQLite WAL storage for SHA-256 WORM validation metadata and MoR license tokens."""

    def __init__(self, db_path: Path | str) -> None:
        self.db_path = Path(db_path)
        self._init_db()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path), timeout=15.0)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL;")
        conn.execute("PRAGMA synchronous=NORMAL;")
        return conn

    def _init_db(self) -> None:
        with contextlib.closing(self._connect()) as conn, conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS audit_events (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    created_at TEXT NOT NULL,
                    archive_sha256 TEXT NOT NULL,
                    valid INTEGER NOT NULL,
                    tables_count INTEGER NOT NULL,
                    error_count INTEGER NOT NULL,
                    prev_hash TEXT NOT NULL,
                    event_hash TEXT NOT NULL
                );
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS webhook_events (
                    event_id TEXT PRIMARY KEY,
                    received_at TEXT NOT NULL,
                    customer_email TEXT NOT NULL,
                    plan_tier TEXT NOT NULL,
                    amount_cents INTEGER NOT NULL,
                    api_token TEXT NOT NULL
                );
                """
            )

    @staticmethod
    def _compute_worm_hash(
        created_at: str,
        archive_sha256: str,
        valid: int,
        tables_count: int,
        error_count: int,
        prev_hash: str,
    ) -> str:
        payload = f"{created_at}|{archive_sha256}|{valid}|{tables_count}|{error_count}|{prev_hash}"
        return hashlib.sha256(payload.encode("utf-8")).hexdigest()

    def record_validation(
        self,
        archive_sha256: str,
        valid: bool,
        tables_count: int,
        error_count: int,
    ) -> str:
        """Append a zero-custody SHA-256 WORM audit record (no raw CSV/contract data stored)."""
        created_at = datetime.now(UTC).isoformat()
        valid_int = 1 if valid else 0
        with contextlib.closing(self._connect()) as conn, conn:
            row = conn.execute("SELECT event_hash FROM audit_events ORDER BY id DESC LIMIT 1").fetchone()
            prev_hash = str(row["event_hash"]) if row is not None else "GENESIS_0" * 7 + "0"
            event_hash = self._compute_worm_hash(
                created_at=created_at,
                archive_sha256=archive_sha256,
                valid=valid_int,
                tables_count=tables_count,
                error_count=error_count,
                prev_hash=prev_hash,
            )
            conn.execute(
                """
                INSERT INTO audit_events (
                    created_at, archive_sha256, valid, tables_count, error_count, prev_hash, event_hash
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (created_at, archive_sha256, valid_int, tables_count, error_count, prev_hash, event_hash),
            )
        return event_hash

    def verify_worm_chain(self) -> bool:
        """Verify cryptographic continuity of every audit event in the WORM chain."""
        with contextlib.closing(self._connect()) as conn:
            rows = conn.execute(
                """
                SELECT created_at, archive_sha256, valid, tables_count, error_count, prev_hash, event_hash
                FROM audit_events
                ORDER BY id ASC
                """
            ).fetchall()

        expected_prev = "GENESIS_0" * 7 + "0"
        for row in rows:
            if str(row["prev_hash"]) != expected_prev:
                return False
            recomputed = self._compute_worm_hash(
                created_at=str(row["created_at"]),
                archive_sha256=str(row["archive_sha256"]),
                valid=int(row["valid"]),
                tables_count=int(row["tables_count"]),
                error_count=int(row["error_count"]),
                prev_hash=expected_prev,
            )
            if recomputed != str(row["event_hash"]):
                return False
            expected_prev = recomputed
        return True

    def get_audit_summary(self) -> dict[str, Any]:
        """Return aggregate zero-custody validation statistics."""
        with contextlib.closing(self._connect()) as conn:
            rows = conn.execute("SELECT valid, error_count FROM audit_events").fetchall()
        total = len(rows)
        passed = sum(1 for r in rows if int(r["valid"]) == 1)
        return {
            "total_validations": total,
            "passed_validations": passed,
            "failed_validations": total - passed,
            "worm_chain_valid": self.verify_worm_chain(),
        }

    def record_webhook_event(
        self,
        event_id: str,
        customer_email: str,
        plan_tier: str,
        amount_cents: int,
    ) -> dict[str, Any]:
        """Idempotently process a Merchant-of-Record subscription webhook event."""
        with contextlib.closing(self._connect()) as conn, conn:
            existing = conn.execute(
                "SELECT event_id, customer_email, plan_tier, amount_cents, api_token "
                "FROM webhook_events WHERE event_id = ?",
                (event_id,),
            ).fetchone()
            if existing is not None:
                return {
                    "event_id": str(existing["event_id"]),
                    "customer_email": str(existing["customer_email"]),
                    "plan_tier": str(existing["plan_tier"]),
                    "amount_cents": int(existing["amount_cents"]),
                    "api_token": str(existing["api_token"]),
                    "idempotent_replay": True,
                }

            token = f"dora_gate_live_{secrets.token_hex(16)}"
            received_at = datetime.now(UTC).isoformat()
            conn.execute(
                """
                INSERT INTO webhook_events (
                    event_id, received_at, customer_email, plan_tier, amount_cents, api_token
                ) VALUES (?, ?, ?, ?, ?, ?)
                """,
                (event_id, received_at, customer_email, plan_tier, amount_cents, token),
            )
            return {
                "event_id": event_id,
                "customer_email": customer_email,
                "plan_tier": plan_tier,
                "amount_cents": amount_cents,
                "api_token": token,
                "idempotent_replay": False,
            }

    def verify_license_token(self, token: str) -> bool:
        """Verify an active commercial API license token provisioned via MoR webhook."""
        if not token or not token.startswith("dora_gate_live_"):
            return False
        with contextlib.closing(self._connect()) as conn:
            row = conn.execute(
                "SELECT api_token FROM webhook_events WHERE api_token = ?",
                (token,),
            ).fetchone()
        if row is None:
            return False
        return hmac.compare_digest(str(row["api_token"]), token)
