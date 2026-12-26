"""Optional Google Gemini API provider (configured solely via GEMINI_API_KEY env var)."""

from __future__ import annotations

import httpx

from app.core.config import get_settings
from app.core.exceptions import ProviderUnavailableError
from app.schemas.api import OptimizationOptions, ProviderStatus
from app.services.providers.base import (
    LLMProvider,
    OptimizationResult,
    build_optimization_prompts,
)


class GeminiProvider(LLMProvider):
    provider_id = "gemini"
    display_name = "Google Gemini API (Optional)"
    kind = "external_api"
    requires_api_key = True

    def __init__(self):
        self.settings = get_settings()

    def get_status(self) -> ProviderStatus:
        configured = bool(self.settings.gemini_api_key.strip())
        return ProviderStatus(
            id=self.provider_id,
            name=self.display_name,
            kind="external_api",
            model=self.settings.gemini_model,
            configured=configured,
            available=configured,
            loaded=configured,
            requires_api_key=True,
            notes=(
                "Configured via GEMINI_API_KEY."
                if configured
                else "Not configured. Set GEMINI_API_KEY in .env to enable (not required for MVP)."
            ),
        )

    async def optimize(self, text: str, options: OptimizationOptions) -> OptimizationResult:
        api_key = self.settings.gemini_api_key.strip()
        if not api_key:
            raise ProviderUnavailableError("GEMINI_API_KEY is not configured.")

        system_prompt, user_prompt = build_optimization_prompts(text, options)
        url = (
            f"https://generativelanguage.googleapis.com/v1beta/models/"
            f"{self.settings.gemini_model}:generateContent"
        )
        payload = {
            "system_instruction": {"parts": [{"text": system_prompt}]},
            "contents": [{"parts": [{"text": user_prompt}]}],
            "generationConfig": {"temperature": self.settings.llm_temperature},
        }
        async with httpx.AsyncClient(timeout=60.0) as client:
            resp = await client.post(
                url,
                headers={"x-goog-api-key": api_key},
                json=payload,
            )
        if resp.status_code >= 400:
            raise ProviderUnavailableError(
                f"Gemini API request failed ({resp.status_code}): {resp.text[:300]}",
                status_code=502,
            )
        data = resp.json()
        parts = data.get("candidates", [{}])[0].get("content", {}).get("parts", [])
        content = "".join(p.get("text", "") for p in parts).strip()
        return OptimizationResult(
            optimized_text=content or text,
            provider_id=self.provider_id,
            model_name=self.settings.gemini_model,
            changes_applied=[f"Optimized via Google Gemini ({self.settings.gemini_model})."],
        )
