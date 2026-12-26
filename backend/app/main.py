"""ContextFlow FastAPI application entrypoint."""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api import auth, files, health, history, optimize
from app.core.config import get_settings
from app.core.exceptions import ContextFlowError
from app.db.database import init_database

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-7s | %(name)s | %(message)s",
)
logger = logging.getLogger("contextflow")


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    settings.ensure_directories()
    init_database()
    logger.info(
        "%s started | env=%s | default_provider=%s | fallback=%s | external_providers=%s",
        settings.app_name,
        settings.app_env,
        settings.default_llm_provider,
        settings.allow_heuristic_fallback,
        settings.allow_external_providers,
    )
    yield
    logger.info("%s shutting down.", settings.app_name)


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title=f"{settings.app_name} API",
        description=(
            "AI-Powered Context & Token Optimizer with Argon2id + HttpOnly JWT authentication, "
            "per-user authorization & isolated file storage, PaddleOCR, Qwen2.5-7B-Instruct "
            "(Transformers), tiktoken estimation, and structured prompt generation."
        ),
        version="0.2.0",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Content-Type", "Authorization"],
    )

    @app.middleware("http")
    async def add_security_headers(request: Request, call_next):
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        return response

    @app.exception_handler(ContextFlowError)
    async def handle_domain_error(request: Request, exc: ContextFlowError):
        return JSONResponse(
            status_code=exc.status_code,
            content={"error": exc.code, "message": exc.message},
        )

    @app.exception_handler(Exception)
    async def handle_unexpected_error(request: Request, exc: Exception):
        logger.exception("Unhandled error on %s %s", request.method, request.url.path)
        return JSONResponse(
            status_code=500,
            content={
                "error": "internal_server_error",
                "message": "An unexpected server error occurred. Check backend logs for details.",
            },
        )

    app.include_router(auth.router)
    app.include_router(health.router)
    app.include_router(files.router)
    app.include_router(optimize.router)
    app.include_router(history.router)

    @app.get("/")
    async def root():
        return {
            "name": settings.app_name,
            "status": "running",
            "docs": "/docs",
            "health": "/api/health",
        }

    return app


app = create_app()
