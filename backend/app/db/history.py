"""User-scoped SQLite persistence for ContextFlow processing history."""

from __future__ import annotations

import json
import sqlite3
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from app.db.database import db_connect, init_database


class HistoryRepository:
    def __init__(self, db_path: Optional[Path] = None):
        self.db_path = db_path
        init_database(self.db_path)

    @staticmethod
    def _row_to_dict(row: sqlite3.Row) -> Dict[str, Any]:
        return {
            "id": row["id"],
            "title": row["title"],
            "created_at": row["created_at"],
            "source_files": json.loads(row["source_files"] or "[]"),
            "provider_used": row["provider_used"],
            "model_used": row["model_used"],
            "used_fallback": bool(row["used_fallback"]),
            "original_text": row["original_text"],
            "optimized_text": row["optimized_text"],
            "generated_prompt": row["generated_prompt"],
            "user_question": row["user_question"],
            "original_tokens_est": row["original_tokens_est"],
            "optimized_tokens_est": row["optimized_tokens_est"],
            "tokens_saved_est": row["tokens_saved_est"],
            "savings_percent_est": row["savings_percent_est"],
            "encoding": row["encoding"],
            "notes": json.loads(row["notes"] or "[]"),
        }

    def create(
        self,
        *,
        user_id: str,
        title: str,
        source_files: List[str],
        provider_used: str,
        model_used: str,
        used_fallback: bool,
        original_text: str,
        optimized_text: str,
        generated_prompt: str,
        user_question: str,
        original_tokens_est: int,
        optimized_tokens_est: int,
        tokens_saved_est: int,
        savings_percent_est: float,
        encoding: str,
        notes: Optional[List[str]] = None,
    ) -> Dict[str, Any]:
        record_id = uuid.uuid4().hex  # Full 128-bit UUID
        created_at = datetime.now(timezone.utc).isoformat()
        with db_connect(self.db_path) as conn:
            conn.execute(
                """
                INSERT INTO processing_history (
                    id, user_id, title, created_at, source_files, provider_used, model_used,
                    used_fallback, original_text, optimized_text, generated_prompt,
                    user_question, original_tokens_est, optimized_tokens_est,
                    tokens_saved_est, savings_percent_est, encoding, notes
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    record_id,
                    user_id,
                    title,
                    created_at,
                    json.dumps(source_files),
                    provider_used,
                    model_used,
                    1 if used_fallback else 0,
                    original_text,
                    optimized_text,
                    generated_prompt,
                    user_question,
                    original_tokens_est,
                    optimized_tokens_est,
                    tokens_saved_est,
                    savings_percent_est,
                    encoding,
                    json.dumps(notes or []),
                ),
            )
            row = conn.execute(
                "SELECT * FROM processing_history WHERE id = ? AND user_id = ?",
                (record_id, user_id),
            ).fetchone()
        return self._row_to_dict(row)

    def list_records(
        self, *, user_id: str, limit: int = 50, offset: int = 0
    ) -> tuple[List[Dict[str, Any]], int]:
        with db_connect(self.db_path) as conn:
            total = conn.execute(
                "SELECT COUNT(*) AS c FROM processing_history WHERE user_id = ?",
                (user_id,),
            ).fetchone()["c"]
            rows = conn.execute(
                """
                SELECT * FROM processing_history
                WHERE user_id = ?
                ORDER BY created_at DESC
                LIMIT ? OFFSET ?
                """,
                (user_id, limit, offset),
            ).fetchall()
        return [self._row_to_dict(r) for r in rows], int(total)

    def get(self, *, user_id: str, record_id: str) -> Optional[Dict[str, Any]]:
        with db_connect(self.db_path) as conn:
            row = conn.execute(
                "SELECT * FROM processing_history WHERE id = ? AND user_id = ?",
                (record_id, user_id),
            ).fetchone()
        return self._row_to_dict(row) if row else None

    def update_prompt(
        self,
        *,
        user_id: str,
        record_id: str,
        generated_prompt: str,
        title: Optional[str] = None,
        user_question: Optional[str] = None,
    ) -> Optional[Dict[str, Any]]:
        existing = self.get(user_id=user_id, record_id=record_id)
        if not existing:
            return None
        new_title = title if title is not None else existing["title"]
        new_question = user_question if user_question is not None else existing["user_question"]
        with db_connect(self.db_path) as conn:
            conn.execute(
                """
                UPDATE processing_history
                SET generated_prompt = ?, title = ?, user_question = ?
                WHERE id = ? AND user_id = ?
                """,
                (generated_prompt, new_title, new_question, record_id, user_id),
            )
            row = conn.execute(
                "SELECT * FROM processing_history WHERE id = ? AND user_id = ?",
                (record_id, user_id),
            ).fetchone()
        return self._row_to_dict(row) if row else None

    def delete(self, *, user_id: str, record_id: str) -> bool:
        with db_connect(self.db_path) as conn:
            cursor = conn.execute(
                "DELETE FROM processing_history WHERE id = ? AND user_id = ?",
                (record_id, user_id),
            )
        return cursor.rowcount > 0

    def clear_all(self, *, user_id: str) -> int:
        with db_connect(self.db_path) as conn:
            cursor = conn.execute(
                "DELETE FROM processing_history WHERE user_id = ?",
                (user_id,),
            )
        return int(cursor.rowcount)

    def get_dashboard_stats(self, *, user_id: str) -> Dict[str, Any]:
        with db_connect(self.db_path) as conn:
            agg = conn.execute(
                """
                SELECT
                    COUNT(*) AS total_sessions,
                    COALESCE(SUM(original_tokens_est), 0) AS total_orig,
                    COALESCE(SUM(optimized_tokens_est), 0) AS total_opt,
                    COALESCE(SUM(tokens_saved_est), 0) AS total_saved,
                    COALESCE(AVG(savings_percent_est), 0.0) AS avg_savings
                FROM processing_history
                WHERE user_id = ?
                """,
                (user_id,),
            ).fetchone()
            recent_rows = conn.execute(
                """
                SELECT id, title, created_at, source_files, provider_used, model_used,
                       used_fallback, original_tokens_est, optimized_tokens_est,
                       tokens_saved_est, savings_percent_est
                FROM processing_history
                WHERE user_id = ?
                ORDER BY created_at DESC
                LIMIT 6
                """,
                (user_id,),
            ).fetchall()
            all_files = conn.execute(
                "SELECT source_files FROM processing_history WHERE user_id = ?",
                (user_id,),
            ).fetchall()

        total_files = sum(len(json.loads(r["source_files"] or "[]")) for r in all_files)
        recent_sessions = [
            {
                "id": r["id"],
                "title": r["title"],
                "created_at": r["created_at"],
                "source_files": json.loads(r["source_files"] or "[]"),
                "provider_used": r["provider_used"],
                "model_used": r["model_used"],
                "used_fallback": bool(r["used_fallback"]),
                "original_tokens_est": r["original_tokens_est"],
                "optimized_tokens_est": r["optimized_tokens_est"],
                "tokens_saved_est": r["tokens_saved_est"],
                "savings_percent_est": round(float(r["savings_percent_est"]), 2),
            }
            for r in recent_rows
        ]

        return {
            "total_sessions": int(agg["total_sessions"]),
            "total_files_processed": total_files,
            "total_original_tokens_est": int(agg["total_orig"]),
            "total_optimized_tokens_est": int(agg["total_opt"]),
            "total_tokens_saved_est": int(agg["total_saved"]),
            "average_savings_percent": round(float(agg["avg_savings"]), 2),
            "recent_sessions": recent_sessions,
        }


_repo_instance: Optional[HistoryRepository] = None


def get_history_repo() -> HistoryRepository:
    global _repo_instance
    if _repo_instance is None:
        _repo_instance = HistoryRepository()
    return _repo_instance
