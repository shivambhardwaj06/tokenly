"""Optional NVIDIA NIM provider (OpenAI-compatible endpoint).

Supports reasoning/thinking models (such as Nemotron 3.5 and Qwen4) by disabling
verbose hidden chain-of-thought when optimizing text so responses return fast,
clean text directly in `message.content`.
"""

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
    display_name = "NVIDIA NIM (Nemotron / Qwen)"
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
                f"Configured via NVIDIA_NIM_API_KEY ({self.settings.nvidia_nim_model})."
                if configured
                else "Not configured. Set NVIDIA_NIM_API_KEY in .env / Render env vars to enable."
            ),
        )

    async def optimize(self, text: str, options: OptimizationOptions) -> OptimizationResult:
        api_key = self.settings.nvidia_nim_api_key.strip()
        if not api_key:
            raise ProviderUnavailableError("NVIDIA_NIM_API_KEY is not configured.")

        system_prompt, user_prompt = build_optimization_prompts(text, options)
        base = self.settings.nvidia_nim_base_url.rstrip("/")
        model = self.settings.nvidia_nim_model

        payload: dict = {
            "model": model,
            "temperature": self.settings.llm_temperature,
            "max_tokens": max(self.settings.llm_max_new_tokens, 512),
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
        }
        # Disable hidden reasoning tokens on Nemotron/Qwen reasoning models for fast, clean output
        lower_model = model.lower()
        if any(tag in lower_model for tag in ("nemotron-3.5", "nemotron-3", "qwen4", "qwen3")):
            payload["chat_template_kwargs"] = {"enable_thinking": False}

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
        choices = data.get("choices") or []
        raw_content = choices[0].get("message", {}).get("content") if choices else None
        content = (raw_content or "").strip()
        if not content:
            raise ProviderUnavailableError(
                f"NVIDIA NIM model '{model}' returned an empty response.",
                status_code=502,
            )

        return OptimizationResult(
            optimized_text=content,
            provider_id=self.provider_id,
            model_name=model,
            changes_applied=[f"Optimized via NVIDIA NIM ({model})."],
        )
