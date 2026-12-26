"""Approximate token estimation service powered by tiktoken.

Important: Token counts computed here are estimates using tiktoken encodings
(default: cl100k_base). Actual token counts differ across ChatGPT, Google Gemini,
and Qwen tokenizers because each model family uses a different tokenizer.
"""

from __future__ import annotations

import logging
from functools import lru_cache
from typing import Dict, Optional

from app.core.config import get_settings
from app.schemas.api import TextMetrics, TokenComparison

logger = logging.getLogger(__name__)

try:
    import tiktoken
    _TIKTOKEN_AVAILABLE = True
except ImportError:  # pragma: no cover
    tiktoken = None
    _TIKTOKEN_AVAILABLE = False

TOKENIZER_DISCLAIMER = (
    "Token counts are approximate estimates computed with tiktoken and may differ "
    "from the actual token counts charged by ChatGPT, Google Gemini, or Qwen, "
    "since each model uses a different tokenizer."
)


@lru_cache(maxsize=4)
def _load_encoding(name: str):
    if not _TIKTOKEN_AVAILABLE:
        return None
    try:
        return tiktoken.get_encoding(name)
    except Exception as exc:
        logger.warning("Failed to load tiktoken encoding '%s': %s", name, exc)
        if name != "cl100k_base":
            return tiktoken.get_encoding("cl100k_base")
        return None


class TokenService:
    """Computes approximate token counts, characters, words, lines, and savings."""

    def __init__(self, default_encoding: Optional[str] = None):
        settings = get_settings()
        self.default_encoding = default_encoding or settings.tiktoken_encoding

    def get_status(self) -> Dict[str, object]:
        enc = _load_encoding(self.default_encoding) if _TIKTOKEN_AVAILABLE else None
        return {
            "library": "tiktoken" if enc is not None else "approx_char_fallback",
            "available": enc is not None,
            "encoding": self.default_encoding,
            "is_exact_for_all_models": False,
            "disclaimer": TOKENIZER_DISCLAIMER,
        }

    def count_tokens(self, text: str, encoding: Optional[str] = None) -> int:
        if not text:
            return 0
        enc_name = encoding or self.default_encoding
        enc = _load_encoding(enc_name)
        if enc is not None:
            return len(enc.encode(text, disallowed_special=()))
        # Conservative fallback only if tiktoken is missing
        return max(1, (len(text) + 3) // 4)

    def analyze_text(self, text: str, encoding: Optional[str] = None) -> TextMetrics:
        tokens = self.count_tokens(text, encoding=encoding)
        characters = len(text)
        words = len(text.split()) if text.strip() else 0
        lines = len(text.splitlines()) if text else 0
        return TextMetrics(
            tokens_estimated=tokens,
            characters=characters,
            words=words,
            lines=lines,
        )

    def compare(
        self,
        original_text: str,
        optimized_text: str,
        encoding: Optional[str] = None,
    ) -> TokenComparison:
        enc_name = encoding or self.default_encoding
        orig = self.analyze_text(original_text, encoding=enc_name)
        opt = self.analyze_text(optimized_text, encoding=enc_name)

        tokens_saved = orig.tokens_estimated - opt.tokens_estimated
        if orig.tokens_estimated > 0:
            savings_pct = ((orig.tokens_estimated - opt.tokens_estimated) / orig.tokens_estimated) * 100.0
        else:
            savings_pct = 0.0

        return TokenComparison(
            encoding=enc_name,
            original=orig,
            optimized=opt,
            tokens_saved_estimated=tokens_saved,
            savings_percent_estimated=round(savings_pct, 2),
            characters_saved=orig.characters - opt.characters,
            words_saved=orig.words - opt.words,
            disclaimer=TOKENIZER_DISCLAIMER,
        )


_token_service: Optional[TokenService] = None


def get_token_service() -> TokenService:
    global _token_service
    if _token_service is None:
        _token_service = TokenService()
    return _token_service
