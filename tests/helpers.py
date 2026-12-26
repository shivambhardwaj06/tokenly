"""Shared test fixtures providing an isolated temp database and upload directory."""

from __future__ import annotations

import io
import os
import sys
import tempfile
from pathlib import Path

import pymupdf
from PIL import Image, ImageDraw

REPO_ROOT = Path(__file__).resolve().parent.parent
BACKEND_DIR = REPO_ROOT / "backend"

# Create one isolated temp workspace per test process so production DB/uploads are never touched
_TMP_DIR = Path(tempfile.mkdtemp(prefix="tokenly_tests_"))
os.environ["APP_ENV"] = "development"
os.environ["APP_NAME"] = "Tokenly"
os.environ["JWT_SECRET_KEY"] = "test-suite-ephemeral-secret-key-at-least-32-chars-long"
os.environ["DATA_DIR"] = str(_TMP_DIR / "data")
os.environ["UPLOAD_DIR"] = str(_TMP_DIR / "uploads")
os.environ["DATABASE_PATH"] = str(_TMP_DIR / "data" / "test_tokenly.db")
os.environ["LLM_OFFLOAD_FOLDER"] = str(_TMP_DIR / "offload")
os.environ["DEFAULT_LLM_PROVIDER"] = "heuristic"
os.environ["ALLOW_HEURISTIC_FALLBACK"] = "true"
os.environ["ALLOW_EXTERNAL_PROVIDERS"] = "false"
os.environ["COOKIE_SECURE"] = "false"
os.environ["COOKIE_SAMESITE"] = "lax"
os.environ["AUTH_RATE_LIMIT_PER_MIN"] = "15"
os.environ["MAX_FILES_PER_UPLOAD"] = "3"
os.environ["MAX_PDF_PAGES"] = "5"
os.environ["MAX_IMAGE_PIXELS"] = "4000000"
os.environ["MAX_TEXT_CHARS"] = "100000"

if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.core.config import get_settings  # noqa: E402
from app.db.database import init_database  # noqa: E402

get_settings.cache_clear()
init_database()


def get_temp_root() -> Path:
    return _TMP_DIR


def make_pdf_bytes(text: str, pages: int = 1) -> bytes:
    doc = pymupdf.open()
    for i in range(pages):
        page = doc.new_page()
        body = f"Page {i + 1}\n{text}" if pages > 1 else text
        page.insert_text((72, 72), body)
    data = doc.tobytes()
    doc.close()
    return data


def make_png_bytes(width: int = 320, height: int = 120, text: str = "Tokenly Test") -> bytes:
    img = Image.new("RGB", (width, height), "white")
    draw = ImageDraw.Draw(img)
    draw.text((16, 40), text, fill="black")
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()
