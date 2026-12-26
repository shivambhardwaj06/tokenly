"""Modular registry for local and optional external LLM providers."""

from __future__ import annotations

from typing import Dict, List, Optional

from app.core.exceptions import ContextFlowError
from app.schemas.api import ProviderStatus
from app.services.providers.base import LLMProvider
from app.services.providers.gemini_provider import GeminiProvider
from app.services.providers.heuristic import HeuristicProvider
from app.services.providers.huggingface_provider import HuggingFaceAPIProvider
from app.services.providers.nvidia_nim_provider import NvidiaNIMProvider
from app.services.providers.openai_provider import OpenAIProvider
from app.services.providers.qwen_local import QwenLocalProvider


class ProviderRegistry:
    def __init__(self):
        providers: List[LLMProvider] = [
            QwenLocalProvider(),
            HeuristicProvider(),
            OpenAIProvider(),
            GeminiProvider(),
            NvidiaNIMProvider(),
            HuggingFaceAPIProvider(),
        ]
        self._providers: Dict[str, LLMProvider] = {p.provider_id: p for p in providers}

    def get(self, provider_id: str) -> LLMProvider:
        provider = self._providers.get(provider_id)
        if not provider:
            available = ", ".join(self._providers.keys())
            raise ContextFlowError(
                f"Unknown provider '{provider_id}'. Available providers: {available}."
            )
        return provider

    def list_statuses(self) -> List[ProviderStatus]:
        from app.core.config import get_settings

        allow_external = get_settings().allow_external_providers
        statuses: List[ProviderStatus] = []
        for p in self._providers.values():
            st = p.get_status()
            if st.kind == "external_api" and not allow_external:
                st.available = False
                st.notes = "Disabled by server privacy policy (ALLOW_EXTERNAL_PROVIDERS=false)."
            statuses.append(st)
        return statuses


_registry: Optional[ProviderRegistry] = None


def get_provider_registry() -> ProviderRegistry:
    global _registry
    if _registry is None:
        _registry = ProviderRegistry()
    return _registry
