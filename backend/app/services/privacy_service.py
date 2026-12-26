"""Lightweight secret detection & redaction to protect user privacy in screenshots/logs.

Detects common accidental secrets (API keys, bearer tokens, private keys, JWTs,
and inline credential assignments) and can optionally redact them before
sending text to an LLM or saving it to processing history.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import List, Tuple

_SECRET_PATTERNS: List[Tuple[str, re.Pattern[str], str]] = [
    ("private_key", re.compile(r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----[\s\S]*?-----END [A-Z0-9 ]*PRIVATE KEY-----"), "[REDACTED_PRIVATE_KEY]"),
    ("openai_key", re.compile(r"\bsk-(?:proj-)?[A-Za-z0-9_-]{20,}\b"), "[REDACTED_OPENAI_KEY]"),
    ("google_api_key", re.compile(r"\bAIza[0-9A-Za-z\-_]{35}\b"), "[REDACTED_GOOGLE_API_KEY]"),
    ("aws_access_key", re.compile(r"\bAKIA[0-9A-Z]{16}\b"), "[REDACTED_AWS_KEY]"),
    ("github_token", re.compile(r"\bgh[pousr]_[A-Za-z0-9]{30,}\b"), "[REDACTED_GITHUB_TOKEN]"),
    ("jwt_token", re.compile(r"\beyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\b"), "[REDACTED_JWT]"),
    ("bearer_token", re.compile(r"(?i)(Bearer\s+)[A-Za-z0-9\-._~+/]{20,}=*"), r"\1[REDACTED_TOKEN]"),
    ("inline_secret", re.compile(r"(?i)\b((?:api[_-]?key|secret[_-]?key|password|passwd|access[_-]?token|auth[_-]?token)\s*[:=]\s*[\"']?)([^\s\"',;}{]{8,})([\"']?)"), r"\1[REDACTED_SECRET]\3"),
]


@dataclass
class PrivacyScanResult:
    sanitized_text: str
    findings: List[str]
    redacted_count: int


def scan_and_redact_secrets(text: str, *, redact: bool = False) -> PrivacyScanResult:
    """Scan text for likely secrets. Only modifies text when `redact=True`."""
    findings: List[str] = []
    redacted_count = 0
    working = text

    for label, pattern, replacement in _SECRET_PATTERNS:
        matches = list(pattern.finditer(working))
        if not matches:
            continue
        findings.append(f"{label} ({len(matches)})")
        if redact:
            working, count = pattern.subn(replacement, working)
            redacted_count += count

    return PrivacyScanResult(
        sanitized_text=working,
        findings=findings,
        redacted_count=redacted_count,
    )
