"""Shared SQLite connection & schema initialization with foreign keys and WAL mode."""

from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator, Optional

from app.core.config import get_settings


def get_db_path(custom_path: Optional[Path] = None) -> Path:
    if custom_path is not None:
        custom_path.parent.mkdir(parents=True, exist_ok=True)
        return custom_path
    settings = get_settings()
    path = settings.resolve_path(settings.database_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    return path


@contextmanager
def db_connect(db_path: Optional[Path] = None) -> Iterator[sqlite3.Connection]:
    path = get_db_path(db_path)
    conn = sqlite3.connect(str(path), timeout=15.0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA journal_mode = WAL")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_database(db_path: Optional[Path] = None) -> None:
    """Create tables for users, uploaded_files, and user-scoped processing_history."""
    with db_connect(db_path) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS users (
                id TEXT PRIMARY KEY,
                email TEXT NOT NULL UNIQUE,
                full_name TEXT NOT NULL,
                password_hash TEXT NOT NULL,
                role TEXT NOT NULL DEFAULT 'user',
                is_active INTEGER NOT NULL DEFAULT 1,
                created_at TEXT NOT NULL
            )
            """
        )
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_users_email ON users(email)"
        )

        # Uploaded files scoped strictly by user_id (replaces global _manifest.json)
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS uploaded_files (
                id TEXT PRIMARY KEY,
                user_id TEXT NOT NULL,
                filename TEXT NOT NULL,
                stored_name TEXT NOT NULL,
                content_type TEXT NOT NULL,
                size_bytes INTEGER NOT NULL,
                extension TEXT NOT NULL,
                page_count INTEGER,
                status TEXT NOT NULL DEFAULT 'uploaded',
                uploaded_at TEXT NOT NULL,
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
            )
            """
        )
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_files_user_uploaded ON uploaded_files(user_id, uploaded_at DESC)"
        )

        # Migrate pre-auth processing_history table if it lacks user_id
        existing_cols = {
            row["name"]
            for row in conn.execute("PRAGMA table_info(processing_history)").fetchall()
        }
        if existing_cols and "user_id" not in existing_cols:
            # Archive legacy unowned rows instead of leaking them to the first new user
            conn.execute("ALTER TABLE processing_history RENAME TO processing_history_legacy_unscoped")

        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS processing_history (
                id TEXT PRIMARY KEY,
                user_id TEXT NOT NULL,
                title TEXT NOT NULL,
                created_at TEXT NOT NULL,
                source_files TEXT NOT NULL DEFAULT '[]',
                provider_used TEXT NOT NULL,
                model_used TEXT NOT NULL,
                used_fallback INTEGER NOT NULL DEFAULT 0,
                original_text TEXT NOT NULL,
                optimized_text TEXT NOT NULL,
                generated_prompt TEXT NOT NULL DEFAULT '',
                user_question TEXT NOT NULL DEFAULT '',
                original_tokens_est INTEGER NOT NULL DEFAULT 0,
                optimized_tokens_est INTEGER NOT NULL DEFAULT 0,
                tokens_saved_est INTEGER NOT NULL DEFAULT 0,
                savings_percent_est REAL NOT NULL DEFAULT 0.0,
                encoding TEXT NOT NULL DEFAULT 'cl100k_base',
                notes TEXT NOT NULL DEFAULT '[]',
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
            )
            """
        )
        conn.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_history_user_created
            ON processing_history(user_id, created_at DESC)
            """
        )
