"""Optional NVIDIA NIM provider (OpenAI-compatible endpoint)."""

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


class NvidiaNIMProvider(LLMProvider):
    provider_id = "nvidia_nim"
    display_name = "NVIDIA NIM (Optional)"
    kind = "external_api"
    requires_api_key = True

    def __init__(self):
        self.settings = get_settings()

    def get_status(self) -> ProviderStatus:
        configured = bool(self.settings.nvidia_nim_api_key.strip())
        return ProviderStatus(
            id=self.provider_id,
            name=self.display_name,
            kind="external_api",
            model=self.settings.nvidia_nim_model,
            configured=configured,
            available=configured,
            loaded=configured,
            requires_api_key=True,
            notes=(
                "Configured via NVIDIA_NIM_API_KEY."
                if configured
                else "Not configured. Set NVIDIA_NIM_API_KEY in .env to enable (not required for MVP)."
            ),
        )

    async def optimize(self, text: str, options: OptimizationOptions) -> OptimizationResult:
        api_key = self.settings.nvidia_nim_api_key.strip()
        if not api_key:
            raise ProviderUnavailableError("NVIDIA_NIM_API_KEY is not configured.")

        system_prompt, user_prompt = build_optimization_prompts(text, options)
        base = self.settings.nvidia_nim_base_url.rstrip("/")
        payload = {
            "model": self.settings.nvidia_nim_model,
            "temperature": self.settings.llm_temperature,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
        }
        async with httpx.AsyncClient(timeout=60.0) as client:
            resp = await client.post(
                f"{base}/chat/completions",
                headers={"Authorization": f"Bearer {api_key}"},
                json=payload,
            )
        if resp.status_code >= 400:
            raise ProviderUnavailableError(
                f"NVIDIA NIM request failed ({resp.status_code}): {resp.text[:300]}",
                status_code=502,
            )
        data = resp.json()
        content = data["choices"][0]["message"]["content"].strip()
        return OptimizationResult(
            optimized_text=content,
            provider_id=self.provider_id,
            model_name=self.settings.nvidia_nim_model,
            changes_applied=[f"Optimized via NVIDIA NIM ({self.settings.nvidia_nim_model})."],
        )
