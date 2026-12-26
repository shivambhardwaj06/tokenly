"""Unit tests for Tokenly core services (no HTTP layer)."""

from __future__ import annotations

import asyncio
import unittest

from tests import helpers  # noqa: F401 - initializes isolated env first

from app.schemas.api import OptimizationOptions, PromptGenerateRequest
from app.services.ocr_service import OCRService, _looks_code_like, _looks_heading_like
from app.services.privacy_service import scan_and_redact_secrets
from app.services.prompt_service import generate_structured_prompt
from app.services.providers.heuristic import HeuristicProvider
from app.services.token_service import TokenService


class TestTokenService(unittest.TestCase):
    def setUp(self) -> None:
        self.svc = TokenService("cl100k_base")

    def test_empty_text_metrics(self) -> None:
        res = self.svc.compare("", "")
        self.assertEqual(res.original.tokens_estimated, 0)
        self.assertEqual(res.optimized.tokens_estimated, 0)
        self.assertEqual(res.savings_percent_estimated, 0.0)

    def test_positive_savings_formula(self) -> None:
        orig = "Error 500\nError 500\nError 500\nError 500\n"
        opt = "Error 500"
        res = self.svc.compare(orig, opt)
        expected = round(
            ((res.original.tokens_estimated - res.optimized.tokens_estimated) / res.original.tokens_estimated) * 100.0,
            2,
        )
        self.assertEqual(res.savings_percent_estimated, expected)
        self.assertGreater(res.tokens_saved_estimated, 0)
        self.assertGreater(res.characters_saved, 0)

    def test_identical_text_zero_savings(self) -> None:
        sample = "def add(a, b):\n    return a + b"
        res = self.svc.compare(sample, sample)
        self.assertEqual(res.tokens_saved_estimated, 0)
        self.assertEqual(res.savings_percent_estimated, 0.0)

    def test_expanded_text_negative_savings(self) -> None:
        res = self.svc.compare("hi", "hello world this is significantly longer")
        self.assertLess(res.tokens_saved_estimated, 0)
        self.assertLess(res.savings_percent_estimated, 0.0)

    def test_disclaimer_always_present(self) -> None:
        res = self.svc.compare("abc", "a")
        self.assertIn("tiktoken", res.disclaimer.lower())
        self.assertIn("differ", res.disclaimer.lower())


class TestHeuristicProvider(unittest.TestCase):
    def setUp(self) -> None:
        self.provider = HeuristicProvider()

    def _run(self, text: str, **opts):
        return asyncio.run(self.provider.optimize(text, OptimizationOptions(**opts)))

    def test_removes_whitespace_and_noise_lines(self) -> None:
        raw = "Hello   world   \n==========\n\n\n\nLine two   "
        res = self._run(raw)
        self.assertNotIn("==========", res.optimized_text)
        self.assertNotIn("   world", res.optimized_text)
        self.assertNotIn("\n\n\n", res.optimized_text)

    def test_deduplicates_exact_lines_safely(self) -> None:
        raw = "Repeated header banner line here\nContent line\nRepeated header banner line here"
        res = self._run(raw, remove_duplicates=True)
        self.assertEqual(res.optimized_text.count("Repeated header banner line here"), 1)
        self.assertIn("Content line", res.optimized_text)

    def test_preserves_python_indentation_and_fences_code(self) -> None:
        raw = "def compute(x):\n    y = x * 2\n    return y"
        res = self._run(raw, organize_structure=True)
        self.assertIn("```", res.optimized_text)
        self.assertIn("    y = x * 2", res.optimized_text)
        self.assertIn("    return y", res.optimized_text)

    def test_summarize_emits_honest_warning(self) -> None:
        res = self._run("Some detailed technical text here.", summarize=True)
        self.assertTrue(any("summarization requires an llm" in w.lower() for w in res.warnings))
        self.assertIn("Some detailed technical text here.", res.optimized_text)


class TestPrivacyService(unittest.TestCase):
    def test_detects_all_common_secrets(self) -> None:
        samples = [
            ("openai_key", "key = sk-proj-1234567890abcdefghijklmnop"),
            ("google_api_key", "AIzaSyA12345678901234567890123456789012"),
            ("aws_access_key", "AKIAIOSFODNN7EXAMPLE"),
            ("github_token", "ghp_" + "a" * 36),
            ("jwt_token", "eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiIxMjM0NTYifQ.abcdef123456"),
            ("bearer_token", "Authorization: Bearer abcdefghijklmnopqrstuvwxyz123456"),
            ("inline_secret", "password = 'SuperSecretPassword99!'"),
            ("private_key", "-----BEGIN RSA PRIVATE KEY-----\nMIIEowIBAAK\n-----END RSA PRIVATE KEY-----"),
        ]
        for expected_label, text in samples:
            with self.subTest(expected_label=expected_label):
                scan_only = scan_and_redact_secrets(text, redact=False)
                self.assertTrue(
                    any(expected_label in f for f in scan_only.findings),
                    f"Missed {expected_label}: {scan_only.findings}",
                )
                self.assertEqual(scan_only.sanitized_text, text)

                redacted = scan_and_redact_secrets(text, redact=True)
                self.assertGreaterEqual(redacted.redacted_count, 1)
                self.assertIn("REDACTED", redacted.sanitized_text)

    def test_clean_text_has_no_false_positives(self) -> None:
        text = "def factorial(n: int) -> int:\n    return 1 if n <= 1 else n * factorial(n - 1)"
        res = scan_and_redact_secrets(text, redact=True)
        self.assertEqual(res.findings, [])
        self.assertEqual(res.redacted_count, 0)
        self.assertEqual(res.sanitized_text, text)


class TestPromptService(unittest.TestCase):
    def test_generates_all_five_sections(self) -> None:
        resp = generate_structured_prompt(
            PromptGenerateRequest(
                context="Debugging auth service",
                extracted_info="ExpiredSignatureError on line 42",
                user_question="How do I fix token refresh?",
                constraints="Keep response concise",
                expected_output_format="Bullet list + patch",
                target_model="gemini",
            )
        )
        for header in (
            "### 1. Context",
            "### 2. Extracted Information",
            "### 3. Question / Task",
            "### 4. Constraints",
            "### 5. Expected Output Format",
        ):
            self.assertIn(header, resp.prompt)
        self.assertGreater(resp.token_metrics.tokens_estimated, 0)


class TestOCRLayoutHelpers(unittest.TestCase):
    def test_reconstructs_reading_order_paragraph_gap_and_indent(self) -> None:
        items = [
            ([[100, 10], [200, 10], [200, 26], [100, 26]], "World", 0.99),
            ([[10, 10], [80, 10], [80, 26], [10, 26]], "Hello", 0.98),
            ([[48, 80], [220, 80], [220, 96], [48, 96]], "return 42", 0.95),
        ]
        text, blocks = OCRService._reconstruct_lines(items, preserve_layout=True)
        lines = text.splitlines()
        self.assertEqual(lines[0], "Hello World")
        self.assertEqual(lines[1], "")  # Vertical paragraph gap preserved
        self.assertTrue(lines[2].startswith("  "))  # Indentation preserved
        self.assertEqual(len(blocks), 2)

    def test_code_and_heading_heuristics(self) -> None:
        self.assertTrue(_looks_code_like("def verify_token(token):"))
        self.assertTrue(_looks_code_like("    return payload"))
        self.assertTrue(_looks_heading_like("AUTHENTICATION OVERVIEW"))
        self.assertFalse(_looks_heading_like("This is a regular sentence ending with a period."))


if __name__ == "__main__":
    unittest.main()
