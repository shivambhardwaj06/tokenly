"""Authenticated optimization, token estimation, and structured prompt endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends

from app.core.config import get_settings
from app.core.exceptions import ContextFlowError
from app.core.security import get_current_user
from app.db.history import get_history_repo
from app.schemas.api import (
    OptimizeRequest,
    OptimizeResponse,
    PromptGenerateRequest,
    PromptGenerateResponse,
    TokenAnalyzeRequest,
    TokenComparison,
)
from app.services.optimizer_service import run_optimization
from app.services.prompt_service import generate_structured_prompt
from app.services.token_service import get_token_service

router = APIRouter(prefix="/api", tags=["Optimization & Tokens"])


def _enforce_text_limit(text: str, label: str = "input text") -> None:
    max_chars = get_settings().max_text_chars
    if len(text) > max_chars:
        raise ContextFlowError(
            f"{label} exceeds the maximum allowed length of {max_chars:,} characters.",
            status_code=413,
            code="payload_too_large",
        )


@router.post("/optimize", response_model=OptimizeResponse)
async def optimize_text(
    req: OptimizeRequest,
    current_user: dict = Depends(get_current_user),
) -> OptimizeResponse:
    _enforce_text_limit(req.original_text, "Original text")
    if req.edited_text is not None:
        _enforce_text_limit(req.edited_text, "Edited text")
    return await run_optimization(req, user_id=current_user["id"])


@router.post("/tokens/analyze", response_model=TokenComparison)
async def analyze_tokens(
    req: TokenAnalyzeRequest,
    _current_user: dict = Depends(get_current_user),
) -> TokenComparison:
    _enforce_text_limit(req.original_text, "Original text")
    _enforce_text_limit(req.optimized_text, "Optimized text")
    token_service = get_token_service()
    return token_service.compare(
        req.original_text,
        req.optimized_text,
        encoding=req.encoding,
    )


@router.post("/prompt/generate", response_model=PromptGenerateResponse)
async def generate_prompt(
    req: PromptGenerateRequest,
    current_user: dict = Depends(get_current_user),
) -> PromptGenerateResponse:
    _enforce_text_limit(req.extracted_info, "Extracted information")
    result = generate_structured_prompt(req)
    if req.session_id:
        # Scoped strictly by authenticated user_id
        get_history_repo().update_prompt(
            user_id=current_user["id"],
            record_id=req.session_id,
            generated_prompt=result.prompt,
            user_question=req.user_question,
        )
    return result
