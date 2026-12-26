"""SQLite repository for user accounts and aggregate admin statistics."""

from __future__ import annotations

import sqlite3
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Optional

from app.core.exceptions import ContextFlowError
from app.db.database import db_connect, init_database


class UserRepository:
    def __init__(self, db_path: Optional[Path] = None):
        self.db_path = db_path
        init_database(self.db_path)

    @staticmethod
    def _row_to_public(row: sqlite3.Row) -> Dict[str, Any]:
        return {
            "id": row["id"],
            "email": row["email"],
            "full_name": row["full_name"],
            "role": row["role"],
            "is_active": bool(row["is_active"]),
            "created_at": row["created_at"],
        }

    def create(
        self,
        *,
        email: str,
        full_name: str,
        password_hash: str,
        role: str = "user",
    ) -> Dict[str, Any]:
        normalized_email = email.strip().lower()
        user_id = uuid.uuid4().hex  # Full 128-bit random UUID hex
        created_at = datetime.now(timezone.utc).isoformat()
        try:
            with db_connect(self.db_path) as conn:
                conn.execute(
                    """
                    INSERT INTO users (id, email, full_name, password_hash, role, is_active, created_at)
                    VALUES (?, ?, ?, ?, ?, 1, ?)
                    """,
                    (user_id, normalized_email, full_name.strip(), password_hash, role, created_at),
                )
                row = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
        except sqlite3.IntegrityError:
            raise ContextFlowError(
                "An account with this email address already exists.",
                status_code=409,
                code="email_already_exists",
            )
        return self._row_to_public(row)

    def get_by_email_with_secret(self, email: str) -> Optional[Dict[str, Any]]:
        normalized_email = email.strip().lower()
        with db_connect(self.db_path) as conn:
            row = conn.execute(
                "SELECT * FROM users WHERE email = ?", (normalized_email,)
            ).fetchone()
        if not row:
            return None
        data = self._row_to_public(row)
        data["password_hash"] = row["password_hash"]
        return data

    def get_by_id(self, user_id: str) -> Optional[Dict[str, Any]]:
        with db_connect(self.db_path) as conn:
            row = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
        return self._row_to_public(row) if row else None

    def count_users(self) -> int:
        with db_connect(self.db_path) as conn:
            return int(conn.execute("SELECT COUNT(*) AS c FROM users").fetchone()["c"])

    def delete_user(self, user_id: str) -> bool:
        with db_connect(self.db_path) as conn:
            cursor = conn.execute("DELETE FROM users WHERE id = ?", (user_id,))
        return cursor.rowcount > 0

    def get_admin_overview(self) -> Dict[str, Any]:
        """Aggregate non-content metrics for admins (never exposes user text or prompts)."""
        with db_connect(self.db_path) as conn:
            users_count = conn.execute("SELECT COUNT(*) AS c FROM users").fetchone()["c"]
            files_count = conn.execute("SELECT COUNT(*) AS c FROM uploaded_files").fetchone()["c"]
            sessions_count = conn.execute("SELECT COUNT(*) AS c FROM processing_history").fetchone()["c"]
        return {
            "total_users": int(users_count),
            "total_uploaded_files": int(files_count),
            "total_optimization_sessions": int(sessions_count),
            "note": "Admins only see aggregate counts; private user text and prompts are not exposed here.",
        }


_user_repo: Optional[UserRepository] = None


def get_user_repo() -> UserRepository:
    global _user_repo
    if _user_repo is None:
        _user_repo = UserRepository()
    return _user_repo
