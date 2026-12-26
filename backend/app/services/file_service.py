"""User-scoped file validation, SQLite metadata tracking, and isolated disk storage."""

from __future__ import annotations

import io
import re
import shutil
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import List, Optional, Tuple

from fastapi import UploadFile

from app.core.config import get_settings
from app.core.exceptions import FileValidationError, ResourceNotFoundError
from app.db.database import db_connect, init_database
from app.schemas.api import UploadedFileInfo

ALLOWED_EXTENSIONS = {".png", ".jpg", ".jpeg", ".pdf"}
ALLOWED_CONTENT_TYPES = {
    "image/png",
    "image/jpeg",
    "image/jpg",
    "application/pdf",
    "application/octet-stream",
}

_SAFE_NAME_RE = re.compile(r"[^A-Za-z0-9._-]+")


def _sanitize_filename(name: str) -> str:
    base = Path(name).name
    cleaned = _SAFE_NAME_RE.sub("_", base).strip("._")
    return cleaned[:100] or "upload"


class FileService:
    """Stores uploaded PNG/JPG/JPEG/PDF files isolated per authenticated user."""

    def __init__(self):
        self.settings = get_settings()
        self.base_upload_dir = self.settings.resolve_path(self.settings.upload_dir).resolve()
        self.base_upload_dir.mkdir(parents=True, exist_ok=True)
        init_database()

    def _user_dir(self, user_id: str) -> Path:
        if not re.fullmatch(r"[a-f0-9]{32}", user_id):
            raise FileValidationError("Invalid user storage identifier.")
        target = (self.base_upload_dir / user_id).resolve()
        if not target.is_relative_to(self.base_upload_dir):
            raise FileValidationError("Invalid storage path.")
        target.mkdir(parents=True, exist_ok=True)
        return target

    def _validate_image_dimensions(self, data: bytes, filename: str) -> None:
        """Guard against image decompression bombs before OCR processing."""
        try:
            from PIL import Image

            Image.MAX_IMAGE_PIXELS = self.settings.max_image_pixels
            with Image.open(io.BytesIO(data)) as img:
                width, height = img.size
                if width * height > self.settings.max_image_pixels:
                    raise FileValidationError(
                        f"Image '{filename}' resolution ({width}×{height}) exceeds the safety limit."
                    )
        except FileValidationError:
            raise
        except Exception:
            raise FileValidationError(f"Image '{filename}' appears corrupted or invalid.")

    def _inspect_pdf_pages(self, data: bytes, filename: str) -> int:
        try:
            import pymupdf as fitz

            with fitz.open(stream=data, filetype="pdf") as doc:
                page_count = len(doc)
        except Exception:
            raise FileValidationError(f"PDF '{filename}' appears corrupted or password-locked.")

        if page_count <= 0:
            raise FileValidationError(f"PDF '{filename}' contains no pages.")
        if page_count > self.settings.max_pdf_pages:
            raise FileValidationError(
                f"PDF '{filename}' has {page_count} pages, exceeding the limit of "
                f"{self.settings.max_pdf_pages} pages per file."
            )
        return page_count

    async def save_upload(self, *, user_id: str, upload: UploadFile) -> UploadedFileInfo:
        raw_name = upload.filename or "file"
        safe_name = _sanitize_filename(raw_name)
        ext = Path(safe_name).suffix.lower()

        if ext not in ALLOWED_EXTENSIONS:
            raise FileValidationError(
                f"Unsupported file type '{ext or 'unknown'}'. Allowed: PNG, JPG, JPEG, PDF."
            )

        if upload.content_type and upload.content_type.lower() not in ALLOWED_CONTENT_TYPES:
            raise FileValidationError(
                f"Unsupported content type '{upload.content_type}' for '{raw_name}'."
            )

        data = await upload.read(self.settings.max_upload_bytes + 1)
        if not data:
            raise FileValidationError(f"Uploaded file '{raw_name}' is empty.")

        if len(data) > self.settings.max_upload_bytes:
            raise FileValidationError(
                f"File '{raw_name}' exceeds the maximum allowed size of {self.settings.max_upload_mb} MB."
            )

        # Magic-byte verification + structural validation
        if ext == ".pdf":
            if not data.startswith(b"%PDF"):
                raise FileValidationError(f"File '{raw_name}' is not a valid PDF document.")
            page_count = self._inspect_pdf_pages(data, raw_name)
        elif ext == ".png":
            if not data.startswith(b"\x89PNG\r\n\x1a\n"):
                raise FileValidationError(f"File '{raw_name}' is not a valid PNG image.")
            self._validate_image_dimensions(data, raw_name)
            page_count = 1
        else:  # .jpg / .jpeg
            if not data.startswith(b"\xff\xd8\xff"):
                raise FileValidationError(f"File '{raw_name}' is not a valid JPEG image.")
            self._validate_image_dimensions(data, raw_name)
            page_count = 1

        file_id = uuid.uuid4().hex  # Full 128-bit random UUID
        stored_name = f"{file_id}_{safe_name}"
        user_dir = self._user_dir(user_id)
        dest = (user_dir / stored_name).resolve()
        if not dest.is_relative_to(user_dir):
            raise FileValidationError("Invalid destination path.")

        dest.write_bytes(data)
        uploaded_at = datetime.now(timezone.utc).isoformat()
        content_type = upload.content_type or "application/octet-stream"

        with db_connect() as conn:
            conn.execute(
                """
                INSERT INTO uploaded_files (
                    id, user_id, filename, stored_name, content_type,
                    size_bytes, extension, page_count, status, uploaded_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'uploaded', ?)
                """,
                (
                    file_id,
                    user_id,
                    raw_name,
                    stored_name,
                    content_type,
                    len(data),
                    ext,
                    page_count,
                    uploaded_at,
                ),
            )

        return UploadedFileInfo(
            file_id=file_id,
            filename=raw_name,
            stored_name=stored_name,
            content_type=content_type,
            size_bytes=len(data),
            extension=ext,
            uploaded_at=uploaded_at,
            page_count=page_count,
            status="uploaded",
        )

    def get_file(self, *, user_id: str, file_id: str) -> Tuple[UploadedFileInfo, Path]:
        with db_connect() as conn:
            row = conn.execute(
                "SELECT * FROM uploaded_files WHERE id = ? AND user_id = ?",
                (file_id, user_id),
            ).fetchone()
        if not row:
            # Generic 404 prevents probing whether another user owns this file_id
            raise ResourceNotFoundError(f"Uploaded file '{file_id}' not found.")

        user_dir = self._user_dir(user_id)
        path = (user_dir / row["stored_name"]).resolve()
        if not path.is_relative_to(user_dir) or not path.exists():
            raise ResourceNotFoundError(f"Stored file for '{file_id}' is missing on disk.")

        info = UploadedFileInfo(
            file_id=row["id"],
            filename=row["filename"],
            stored_name=row["stored_name"],
            content_type=row["content_type"],
            size_bytes=row["size_bytes"],
            extension=row["extension"],
            uploaded_at=row["uploaded_at"],
            page_count=row["page_count"],
            status=row["status"],
        )
        return info, path

    def list_files(self, *, user_id: str) -> List[UploadedFileInfo]:
        with db_connect() as conn:
            rows = conn.execute(
                """
                SELECT * FROM uploaded_files
                WHERE user_id = ?
                ORDER BY uploaded_at DESC
                """,
                (user_id,),
            ).fetchall()
        return [
            UploadedFileInfo(
                file_id=r["id"],
                filename=r["filename"],
                stored_name=r["stored_name"],
                content_type=r["content_type"],
                size_bytes=r["size_bytes"],
                extension=r["extension"],
                uploaded_at=r["uploaded_at"],
                page_count=r["page_count"],
                status=r["status"],
            )
            for r in rows
        ]

    def update_status(self, *, user_id: str, file_id: str, status: str) -> None:
        with db_connect() as conn:
            conn.execute(
                "UPDATE uploaded_files SET status = ? WHERE id = ? AND user_id = ?",
                (status, file_id, user_id),
            )

    def delete_file(self, *, user_id: str, file_id: str) -> bool:
        with db_connect() as conn:
            row = conn.execute(
                "SELECT stored_name FROM uploaded_files WHERE id = ? AND user_id = ?",
                (file_id, user_id),
            ).fetchone()
            if not row:
                return False
            conn.execute(
                "DELETE FROM uploaded_files WHERE id = ? AND user_id = ?",
                (file_id, user_id),
            )

        user_dir = self._user_dir(user_id)
        path = (user_dir / row["stored_name"]).resolve()
        if path.is_relative_to(user_dir) and path.exists():
            path.unlink()
        return True

    def delete_all_user_files(self, *, user_id: str) -> None:
        with db_connect() as conn:
            conn.execute("DELETE FROM uploaded_files WHERE user_id = ?", (user_id,))
        user_dir = (self.base_upload_dir / user_id).resolve()
        if user_dir.is_relative_to(self.base_upload_dir) and user_dir.exists():
            shutil.rmtree(user_dir, ignore_errors=True)


_file_service: Optional[FileService] = None


def get_file_service() -> FileService:
    global _file_service
    if _file_service is None:
        _file_service = FileService()
    return _file_service
