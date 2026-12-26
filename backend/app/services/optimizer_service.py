"""Orchestrates text optimization, meaning-preservation checks, token analysis, and history."""

from __future__ import annotations

import logging
import re
import time
from typing import List

from app.core.config import get_settings
from app.core.exceptions import ProviderUnavailableError
from app.db.history import get_history_repo
from app.schemas.api import (
    OptimizeRequest,
    OptimizeResponse,
    PromptGenerateRequest,
)
from app.services.privacy_service import scan_and_redact_secrets
from app.services.prompt_service import generate_structured_prompt
from app.services.providers.registry import get_provider_registry
from app.services.token_service import get_token_service

logger = logging.getLogger(__name__)

_NUMBER_RE = re.compile(r"\b\d+(?:\.\d+)?\b")
_URL_RE = re.compile(r"https?://[^\s)\]>]+")


def _check_preserved_details(source: str, optimized: str) -> List[str]:
    """Warn if critical numbers or URLs disappeared during optimization."""
    warnings: List[str] = []
    src_nums = set(_NUMBER_RE.findall(source))
    opt_nums = set(_NUMBER_RE.findall(optimized))
    missing_nums = sorted(src_nums - opt_nums)
    if missing_nums:
        sample = ", ".join(missing_nums[:6])
        suffix = "..." if len(missing_nums) > 6 else ""
        warnings.append(
            f"Verify optimization: {len(missing_nums)} numeric value(s) from the source "
            f"are not present in the optimized text ({sample}{suffix})."
        )

    src_urls = set(_URL_RE.findall(source))
    opt_urls = set(_URL_RE.findall(optimized))
    missing_urls = sorted(src_urls - opt_urls)
    if missing_urls:
        warnings.append(
            f"Verify optimization: {len(missing_urls)} URL(s) from the source were removed."
        )
    return warnings


def _derive_title(text: str, source_files: List[str]) -> str:
    if source_files:
        return source_files[0] if len(source_files) == 1 else f"{source_files[0]} (+{len(source_files) - 1})"
    for line in text.splitlines():
        cleaned = line.strip().lstrip("#").strip()
        if cleaned:
            return cleaned[:60] + ("…" if len(cleaned) > 60 else "")
    return "Untitled Context Session"


async def run_optimization(req: OptimizeRequest, *, user_id: str) -> OptimizeResponse:
    start = time.perf_counter()
    settings = get_settings()
    registry = get_provider_registry()
    token_service = get_token_service()

    # The user may have corrected OCR mistakes in `edited_text`; optimize that while
    # keeping `original_text` preserved for baseline comparison!
    working_input = (req.edited_text if req.edited_text is not None else req.original_text).strip()
    baseline_text = req.original_text

    provider_requested = (req.provider or settings.default_llm_provider).strip()
    allow_fallback = settings.allow_heuristic_fallback if req.allow_fallback is None else req.allow_fallback

    used_fallback = False
    warnings: List[str] = []

    # Scan for accidental secrets (API keys, JWTs, passwords, private keys)
    privacy_scan = scan_and_redact_secrets(
        working_input, redact=req.options.redact_secrets
    )
    if privacy_scan.findings:
        found_str = ", ".join(privacy_scan.findings)
        if req.options.redact_secrets:
            working_input = privacy_scan.sanitized_text
            warnings.append(
                f"Privacy protection: redacted {privacy_scan.redacted_count} potential secret(s): {found_str}."
            )
        else:
            warnings.append(
                f"Privacy warning: detected potential secret(s) in your text ({found_str}). "
                "Enable 'Redact detected secrets' before sending to external AI models."
            )

    provider = registry.get(provider_requested)
    if provider.kind == "external_api" and not settings.allow_external_providers:
        raise ProviderUnavailableError(
            "External cloud AI providers are disabled by server privacy policy "
            "(ALLOW_EXTERNAL_PROVIDERS=false).",
            status_code=403,
        )
    if provider.kind == "external_api":
        warnings.append(
            f"Privacy notice: Content was sent to external provider '{provider.display_name}'."
        )
    try:
        result = await provider.optimize(working_input, req.options)
        warnings.extend(result.warnings)
    except ProviderUnavailableError as exc:
        if allow_fallback and provider_requested != "heuristic":
            logger.info("Provider '%s' unavailable (%s). Using explicit heuristic fallback.", provider_requested, exc.message)
            fallback_provider = registry.get("heuristic")
            result = await fallback_provider.optimize(working_input, req.options)
            used_fallback = True
            warnings.append(
                f"Requested provider '{provider_requested}' is unavailable right now: {exc.message} "
                "Ran the transparent local rule-based cleaner instead so your workflow is not blocked."
            )
            warnings.extend(result.warnings)
        else:
            raise

    if req.options.preserve_code_and_numbers:
        warnings.extend(_check_preserved_details(working_input, result.optimized_text))

    # Compare original extracted text against optimized output
    token_analysis = token_service.compare(baseline_text, result.optimized_text)
    duration_ms = int((time.perf_counter() - start) * 1000)

    session_id = None
    if req.save_to_history:
        prompt_preview = generate_structured_prompt(
            PromptGenerateRequest(
                context=req.context_summary,
                extracted_info=result.optimized_text or working_input,
                user_question=req.user_question,
                constraints=req.constraints,
                expected_output_format=req.expected_output_format,
                target_model=req.options.target_model,
            )
        )
        repo = get_history_repo()
        record = repo.create(
            user_id=user_id,
            title=req.title or _derive_title(working_input, req.source_files),
            source_files=req.source_files,
            provider_used=result.provider_id,
            model_used=result.model_name,
            used_fallback=used_fallback,
            original_text=baseline_text,
            optimized_text=result.optimized_text,
            generated_prompt=prompt_preview.prompt,
            user_question=req.user_question,
            original_tokens_est=token_analysis.original.tokens_estimated,
            optimized_tokens_est=token_analysis.optimized.tokens_estimated,
            tokens_saved_est=token_analysis.tokens_saved_estimated,
            savings_percent_est=token_analysis.savings_percent_estimated,
            encoding=token_analysis.encoding,
            notes=warnings,
        )
        session_id = record["id"]

    return OptimizeResponse(
        session_id=session_id,
        original_text=baseline_text,
        optimized_text=result.optimized_text,
        provider_requested=provider_requested,
        provider_used=result.provider_id,
        model_used=result.model_name,
        used_fallback=used_fallback,
        warnings=warnings,
        changes_applied=result.changes_applied,
        token_analysis=token_analysis,
        duration_ms=duration_ms,
    )
