"""Health, provider status, and user-scoped dashboard metrics endpoints."""

from __future__ import annotations

from typing import List

from fastapi import APIRouter, Depends

from app.core.config import get_settings
from app.core.security import get_current_user
from app.db.history import get_history_repo
from app.schemas.api import DashboardStatsResponse, ProviderStatus, SystemHealthResponse
from app.services.ocr_service import get_ocr_service
from app.services.providers.registry import get_provider_registry
from app.services.token_service import get_token_service

router = APIRouter(prefix="/api", tags=["System"])


@router.get("/health", response_model=SystemHealthResponse)
async def get_health() -> SystemHealthResponse:
    """Public non-sensitive health check (no user data, no API keys)."""
    settings = get_settings()
    return SystemHealthResponse(
        status="ok",
        app_name=settings.app_name,
        max_upload_mb=settings.max_upload_mb,
        ocr_engine=get_ocr_service().get_status(),
        token_estimator=get_token_service().get_status(),
        default_provider=settings.default_llm_provider,
        fallback_enabled=settings.allow_heuristic_fallback,
        providers=get_provider_registry().list_statuses(),
    )


@router.get("/providers", response_model=List[ProviderStatus])
async def list_providers(_current_user: dict = Depends(get_current_user)) -> List[ProviderStatus]:
    return get_provider_registry().list_statuses()


@router.get("/dashboard", response_model=DashboardStatsResponse)
async def get_dashboard(
    current_user: dict = Depends(get_current_user),
) -> DashboardStatsResponse:
    stats = get_history_repo().get_dashboard_stats(user_id=current_user["id"])
    return DashboardStatsResponse(**stats)
