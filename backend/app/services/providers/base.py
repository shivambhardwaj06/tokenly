"""Base interface and shared system prompts for ContextFlow LLM providers."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import List

from app.schemas.api import OptimizationOptions, ProviderStatus


@dataclass
class OptimizationResult:
    optimized_text: str
    provider_id: str
    model_name: str
    changes_applied: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)


def build_optimization_prompts(text: str, options: OptimizationOptions) -> tuple[str, str]:
    """Construct strict meaning-preserving system & user prompts for LLM optimization."""
    rules = [
        "You are ContextFlow, an expert technical context optimizer.",
        "Your job is to clean and optimize OCR-extracted text to minimize unnecessary tokens "
        "WITHOUT losing any information that could change meaning.",
        "Hard safety rules:",
        "- NEVER invent, assume, or hallucinate facts, values, or code.",
        "- NEVER drop error messages, stack traces, numbers, versions, URLs, file paths, or identifiers.",
        "- Preserve code blocks inside fenced markdown blocks (```) when code is present.",
        "- Output ONLY the cleaned/optimized text with no conversational preamble or meta-commentary.",
    ]

    if options.remove_extra_whitespace:
        rules.append("- Remove excessive blank lines, trailing spaces, and accidental OCR spacing artifacts.")
    if options.remove_duplicates:
        rules.append("- Remove exact duplicate lines or repeated UI boilerplate headers/footers.")
    if options.organize_structure:
        rules.append("- Organize unstructured fragments into clean sections, bullet points, or code blocks.")
    if options.preserve_code_and_numbers:
        rules.append("- Keep ALL code syntax, variable names, numeric values, and technical terminology exact.")
    if options.summarize:
        rules.append(
            "- The user explicitly requested a concise summary. Summarize prose while keeping "
            "every critical fact, error, number, and code reference intact."
        )
    else:
        rules.append("- Do NOT summarize or omit content. Keep full fidelity.")

    style_instructions = {
        "structured": "Use crisp headings and concise bullet points where appropriate.",
        "compact": "Maximize token efficiency using tight phrasing while remaining fully unambiguous.",
        "technical": "Use clean engineering documentation formatting with strict technical precision.",
    }
    rules.append(f"- Output style: {style_instructions.get(options.output_style, style_instructions['structured'])}")

    system_prompt = "\n".join(rules)
    user_prompt = f"Optimize the following extracted content:\n\n<<<CONTENT\n{text}\nCONTENT>>>"
    return system_prompt, user_prompt


class LLMProvider(ABC):
    provider_id: str
    display_name: str
    kind: str  # "local_llm" | "heuristic" | "external_api"
    requires_api_key: bool = False

    @abstractmethod
    def get_status(self) -> ProviderStatus:
        """Return availability and configuration state without triggering heavy downloads."""

    @abstractmethod
    async def optimize(self, text: str, options: OptimizationOptions) -> OptimizationResult:
        """Run text optimization and return cleaned text plus metadata."""
