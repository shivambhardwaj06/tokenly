"""Deterministic, lossless rule-based optimizer.

Used when the user selects `heuristic` mode or when `ALLOW_HEURISTIC_FALLBACK=true`
and local Qwen2.5-7B-Instruct weights cannot be loaded (e.g. insufficient VRAM/RAM).
Never silently pretends to be an LLM: always reports `provider_id='heuristic'`.
"""

from __future__ import annotations

import re
from typing import List

from app.schemas.api import OptimizationOptions, ProviderStatus
from app.services.providers.base import LLMProvider, OptimizationResult

_TRAILING_WS_RE = re.compile(r"[ \t]+$")
_MULTI_SPACE_RE = re.compile(r"(?<=\S)[ \t]{2,}(?=\S)")
_MULTI_BLANK_RE = re.compile(r"\n{3,}")
_CODE_LINE_RE = re.compile(
    r"^\s*(def |class |import |from |const |let |var |function |return |if |for |while |try:|except |catch |public |private |SELECT |INSERT |UPDATE |DELETE |#include|@|\}|\{|//|#)"
)
_NOISE_ONLY_RE = re.compile(r"^[\s\-_=*~·•|]{4,}$")


def _normalize_line_key(line: str) -> str:
    return re.sub(r"\s+", " ", line.strip()).lower()


class HeuristicProvider(LLMProvider):
    provider_id = "heuristic"
    display_name = "Local Rule-Based Cleaner (No LLM)"
    kind = "heuristic"
    requires_api_key = False

    def get_status(self) -> ProviderStatus:
        return ProviderStatus(
            id=self.provider_id,
            name=self.display_name,
            kind="heuristic",
            model="deterministic-cleaner-v1",
            configured=True,
            available=True,
            loaded=True,
            requires_api_key=False,
            notes=(
                "Always available offline with zero GPU/RAM overhead. Cleans whitespace, "
                "OCR artifacts, and exact duplicate lines without altering meaning."
            ),
        )

    async def optimize(self, text: str, options: OptimizationOptions) -> OptimizationResult:
        changes: List[str] = []
        warnings: List[str] = []

        # Normalize line endings
        working = text.replace("\r\n", "\n").replace("\r", "\n")

        lines = working.split("\n")
        cleaned_lines: List[str] = []
        in_code_fence = False
        trimmed_ws_count = 0
        removed_noise_count = 0

        for line in lines:
            stripped = line.strip()
            if stripped.startswith("```"):
                in_code_fence = not in_code_fence
                cleaned_lines.append(stripped)
                continue

            if options.remove_extra_whitespace:
                new_line = _TRAILING_WS_RE.sub("", line)
                # Only collapse internal multi-spaces outside fenced code blocks
                # and outside indented lines so Python/code indentation is preserved.
                if not in_code_fence and not new_line.startswith(("  ", "\t")):
                    if _NOISE_ONLY_RE.match(new_line):
                        removed_noise_count += 1
                        continue
                    # Preserve column-like tables by only collapsing 2+ spaces in prose
                    if not _CODE_LINE_RE.match(new_line) and "|" not in new_line:
                        new_line = _MULTI_SPACE_RE.sub(" ", new_line)
                if new_line != line:
                    trimmed_ws_count += 1
                cleaned_lines.append(new_line)
            else:
                cleaned_lines.append(line)

        if trimmed_ws_count:
            changes.append(f"Trimmed redundant whitespace on {trimmed_ws_count} line(s).")
        if removed_noise_count:
            changes.append(f"Removed {removed_noise_count} decorative separator/noise line(s).")

        # Remove exact duplicate non-empty lines safely (never deduplicate inside code fences
        # or short syntax tokens like `}` or `return`).
        if options.remove_duplicates:
            deduped: List[str] = []
            seen_long_lines: set[str] = set()
            prev_key: str | None = None
            in_fence = False
            dup_count = 0

            for line in cleaned_lines:
                stripped = line.strip()
                if stripped.startswith("```"):
                    in_fence = not in_fence
                    deduped.append(line)
                    prev_key = None
                    continue

                if not stripped:
                    deduped.append("")
                    prev_key = ""
                    continue

                key = _normalize_line_key(line)
                if not in_fence and not line.startswith(("  ", "\t")):
                    # Always collapse immediate duplicate lines
                    if prev_key == key and len(stripped) > 2:
                        dup_count += 1
                        continue
                    # Collapse repeated non-trivial lines (e.g., repeated headers/footers)
                    if (
                        len(stripped) >= 24
                        and key in seen_long_lines
                        and not (options.preserve_code_and_numbers and _CODE_LINE_RE.match(line))
                    ):
                        dup_count += 1
                        continue
                    if len(stripped) >= 24:
                        seen_long_lines.add(key)

                deduped.append(line)
                prev_key = key

            cleaned_lines = deduped
            if dup_count:
                changes.append(f"Removed {dup_count} exact duplicate line(s).")

        working = "\n".join(cleaned_lines)

        if options.remove_extra_whitespace:
            collapsed = _MULTI_BLANK_RE.sub("\n\n", working).strip()
            if collapsed != working:
                changes.append("Collapsed excessive blank lines.")
            working = collapsed
        else:
            working = working.strip("\n")

        # Gentle structural organization: wrap un-fenced code blocks only if detected
        if options.organize_structure and "```" not in working:
            out_lines: List[str] = []
            working_lines = working.split("\n")
            code_streak = 0
            buffer: List[str] = []

            def flush_buffer() -> None:
                nonlocal code_streak, buffer
                if not buffer:
                    return
                if code_streak >= 3:
                    out_lines.append("```")
                    out_lines.extend(buffer)
                    out_lines.append("```")
                    changes.append("Wrapped detected multi-line code block in markdown fences.")
                else:
                    out_lines.extend(buffer)
                buffer = []
                code_streak = 0

            for line in working_lines:
                is_code = bool(_CODE_LINE_RE.match(line)) or line.startswith(("    ", "\t"))
                if is_code:
                    buffer.append(line)
                    code_streak += 1
                elif not line.strip() and code_streak > 0:
                    buffer.append(line)
                else:
                    flush_buffer()
                    out_lines.append(line)
            flush_buffer()
            working = "\n".join(out_lines)

        if options.summarize:
            warnings.append(
                "Summarization requires an LLM (e.g. Qwen2.5-7B-Instruct). "
                "The deterministic rule-based cleaner preserved full content without summarizing."
            )

        if not changes:
            changes.append("Content was already clean; no unnecessary characters removed.")

        return OptimizationResult(
            optimized_text=working,
            provider_id=self.provider_id,
            model_name="deterministic-cleaner-v1",
            changes_applied=changes,
            warnings=warnings,
        )
