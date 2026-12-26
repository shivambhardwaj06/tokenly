"""Optional Hugging Face Inference API provider (configured solely via HF_API_TOKEN)."""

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


class HuggingFaceAPIProvider(LLMProvider):
    provider_id = "huggingface"
    display_name = "Hugging Face Inference API (Optional)"
    kind = "external_api"
    requires_api_key = True

    def __init__(self):
        self.settings = get_settings()

    def get_status(self) -> ProviderStatus:
        configured = bool(self.settings.hf_api_token.strip())
        return ProviderStatus(
            id=self.provider_id,
            name=self.display_name,
            kind="external_api",
            model=self.settings.hf_inference_model,
            configured=configured,
            available=configured,
            loaded=configured,
            requires_api_key=True,
            notes=(
                "Configured via HF_API_TOKEN."
                if configured
                else "Not configured. Set HF_API_TOKEN in .env to enable remote Hugging Face inference."
            ),
        )

    async def optimize(self, text: str, options: OptimizationOptions) -> OptimizationResult:
        token = self.settings.hf_api_token.strip()
        if not token:
            raise ProviderUnavailableError("HF_API_TOKEN is not configured.")

        system_prompt, user_prompt = build_optimization_prompts(text, options)
        url = "https://router.huggingface.co/v1/chat/completions"
        payload = {
            "model": self.settings.hf_inference_model,
            "temperature": self.settings.llm_temperature,
            "max_tokens": self.settings.llm_max_new_tokens,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
        }
        async with httpx.AsyncClient(timeout=90.0) as client:
            resp = await client.post(
                url,
                headers={"Authorization": f"Bearer {token}"},
                json=payload,
            )
        if resp.status_code >= 400:
            raise ProviderUnavailableError(
                f"Hugging Face API request failed ({resp.status_code}): {resp.text[:300]}",
                status_code=502,
            )
        data = resp.json()
        content = data["choices"][0]["message"]["content"].strip()
        return OptimizationResult(
            optimized_text=content,
            provider_id=self.provider_id,
            model_name=self.settings.hf_inference_model,
            changes_applied=[f"Optimized via Hugging Face ({self.settings.hf_inference_model})."],
        )
