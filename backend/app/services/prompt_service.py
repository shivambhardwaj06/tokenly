"""Structured 5-part prompt generator tailored for ChatGPT, Gemini, Qwen, or generic LLMs."""

from __future__ import annotations

from typing import Dict

from app.schemas.api import PromptGenerateRequest, PromptGenerateResponse
from app.services.token_service import TOKENIZER_DISCLAIMER, get_token_service

_TARGET_HINTS = {
    "chatgpt": "Respond clearly and directly. Skip unnecessary preamble.",
    "gemini": "Be structured, concise, and grounded strictly in the provided context.",
    "qwen": "Follow all constraints strictly and preserve exact technical terminology and code.",
    "generic": "Be precise, accurate, and grounded in the extracted information.",
}


def generate_structured_prompt(req: PromptGenerateRequest) -> PromptGenerateResponse:
    context = req.context.strip() or (
        "The following information was extracted from uploaded image(s)/document(s) "
        "and cleaned for token efficiency while preserving critical details."
    )
    extracted = req.extracted_info.strip()
    question = req.user_question.strip() or (
        "Analyze the extracted information above and provide the most helpful solution or explanation."
    )
    constraints = req.constraints.strip() or (
        f"- {_TARGET_HINTS.get(req.target_model, _TARGET_HINTS['generic'])}\n"
        "- Do not invent details that are not present in the extracted information.\n"
        "- Preserve exact code snippets, error messages, numbers, and identifiers."
    )
    output_format = req.expected_output_format.strip() or (
        "- Brief diagnosis or summary\n"
        "- Step-by-step answer or corrected code\n"
        "- Any edge cases or assumptions noted clearly"
    )

    sections: Dict[str, str] = {
        "context": context,
        "extracted_information": extracted,
        "question": question,
        "constraints": constraints,
        "expected_output_format": output_format,
    }

    prompt = (
        "### 1. Context\n"
        f"{context}\n\n"
        "### 2. Extracted Information\n"
        f"{extracted}\n\n"
        "### 3. Question / Task\n"
        f"{question}\n\n"
        "### 4. Constraints\n"
        f"{constraints}\n\n"
        "### 5. Expected Output Format\n"
        f"{output_format}"
    )

    token_service = get_token_service()
    metrics = token_service.analyze_text(prompt)

    return PromptGenerateResponse(
        prompt=prompt,
        sections=sections,
        token_metrics=metrics,
        encoding=token_service.default_encoding,
        disclaimer=TOKENIZER_DISCLAIMER,
    )
