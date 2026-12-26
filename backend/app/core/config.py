"""Environment-driven application configuration."""

from __future__ import annotations

import logging
import secrets
from functools import lru_cache
from pathlib import Path
from typing import List

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

logger = logging.getLogger(__name__)

# Project root is two levels above backend/app/core/config.py
APP_DIR = Path(__file__).resolve().parent.parent
BACKEND_DIR = APP_DIR.parent
PROJECT_ROOT = BACKEND_DIR.parent


class Settings(BaseSettings):
    """All configuration is loaded from environment variables or .env."""

    model_config = SettingsConfigDict(
        env_file=(str(PROJECT_ROOT / ".env"), str(BACKEND_DIR / ".env")),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Server
    app_name: str = "ContextFlow"
    app_env: str = "development"
    backend_host: str = "127.0.0.1"
    backend_port: int = 8000
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"
    max_upload_mb: int = Field(default=20, ge=1, le=100)
    upload_dir: str = str(BACKEND_DIR / "uploads")
    data_dir: str = str(BACKEND_DIR / "data")
    database_path: str = str(BACKEND_DIR / "data" / "contextflow.db")

    # Security & Auth
    jwt_secret_key: str = ""
    jwt_expire_minutes: int = Field(default=720, ge=15, le=10080)
    auth_cookie_name: str = "cf_access_token"
    cookie_secure: bool = False
    cookie_samesite: str = "lax"
    allow_public_registration: bool = True

    # Safety & Resource Limits
    max_files_per_upload: int = Field(default=10, ge=1, le=50)
    max_pdf_pages: int = Field(default=30, ge=1, le=200)
    max_image_pixels: int = Field(default=25_000_000, ge=1_000_000)
    max_text_chars: int = Field(default=100_000, ge=1000, le=500_000)
    auth_rate_limit_per_min: int = Field(default=15, ge=3, le=120)

    # Privacy
    allow_external_providers: bool = True

    # OCR (PaddleOCR)
    ocr_lang: str = "en"
    ocr_use_gpu: bool = False
    ocr_auto_load: bool = False
    pdf_render_scale: float = Field(default=2.0, ge=1.0, le=4.0)

    # Token Estimation (tiktoken)
    tiktoken_encoding: str = "cl100k_base"

    # Primary LLM (Qwen2.5-7B-Instruct via Hugging Face Transformers)
    default_llm_provider: str = "local_qwen"
    allow_heuristic_fallback: bool = True
    llm_model_id: str = "Qwen/Qwen2.5-7B-Instruct"
    llm_device: str = "auto"
    llm_dtype: str = "auto"
    llm_load_in_4bit: bool = False
    llm_max_new_tokens: int = Field(default=1024, ge=64, le=4096)
    llm_temperature: float = Field(default=0.1, ge=0.0, le=1.5)
    llm_offload_folder: str = str(BACKEND_DIR / "data" / "offload")

    # Optional external API providers (never hardcoded)
    openai_api_key: str = ""
    openai_model: str = "gpt-4o-mini"

    gemini_api_key: str = ""
    gemini_model: str = "gemini-2.0-flash"

    nvidia_nim_api_key: str = ""
    nvidia_nim_base_url: str = "https://integrate.api.nvidia.com/v1"
    nvidia_nim_model: str = "nvidia/nemotron-3.5-super-vl-120b-a12b"

    hf_api_token: str = ""
    hf_inference_model: str = "Qwen/Qwen2.5-7B-Instruct"

    @property
    def cors_origin_list(self) -> List[str]:
        origins = [o.strip() for o in self.cors_origins.split(",") if o.strip()]
        # Never allow wildcard origin when credentials/cookies are enabled
        return [o for o in origins if o != "*"]

    @property
    def max_upload_bytes(self) -> int:
        return self.max_upload_mb * 1024 * 1024

    def resolve_path(self, raw_path: str) -> Path:
        path = Path(raw_path)
        return path if path.is_absolute() else PROJECT_ROOT / path

    def ensure_secret(self) -> None:
        samesite = self.cookie_samesite.lower()
        if samesite not in {"lax", "strict", "none"}:
            raise RuntimeError("COOKIE_SAMESITE must be 'lax', 'strict', or 'none'.")
        if samesite == "none" and not self.cookie_secure:
            raise RuntimeError(
                "COOKIE_SECURE must be true when COOKIE_SAMESITE='none' (required by browsers)."
            )
        if self.jwt_secret_key.strip():
            return
        if self.app_env.lower() == "production":
            raise RuntimeError(
                "JWT_SECRET_KEY must be set in environment variables when APP_ENV=production."
            )
        # Generate a cryptographically strong ephemeral key for local dev (never a weak hardcoded string)
        self.jwt_secret_key = secrets.token_urlsafe(48)
        logger.warning(
            "JWT_SECRET_KEY is not set; generated an ephemeral secret for development. "
            "Set JWT_SECRET_KEY in .env to keep sessions valid across restarts."
        )

    def ensure_directories(self) -> None:
        self.resolve_path(self.upload_dir).mkdir(parents=True, exist_ok=True)
        self.resolve_path(self.data_dir).mkdir(parents=True, exist_ok=True)
        self.resolve_path(self.database_path).parent.mkdir(parents=True, exist_ok=True)
        self.resolve_path(self.llm_offload_folder).mkdir(parents=True, exist_ok=True)


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    settings = Settings()
    settings.ensure_secret()
    settings.ensure_directories()
    return settings
