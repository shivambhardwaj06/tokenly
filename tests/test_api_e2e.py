"""End-to-end functional API integration tests for Tokenly."""

from __future__ import annotations

import io
import unittest

from tests import helpers  # noqa: F401 - initializes isolated env first

from fastapi.testclient import TestClient
from app.main import app


class TestTokenlyAPIE2E(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.client = TestClient(app)
        cls.email = "e2e_flow@tokenly.example.com"
        cls.password = "StrongFlowPass123!"
        r = cls.client.post(
            "/api/auth/register",
            json={"email": cls.email, "full_name": "E2E Tester", "password": cls.password},
        )
        assert r.status_code == 201, r.text
        cls.user = r.json()["user"]

    @classmethod
    def tearDownClass(cls) -> None:
        cls.client.delete("/api/auth/me")

    def test_01_public_health_and_session(self) -> None:
        h = self.client.get("/api/health")
        self.assertEqual(h.status_code, 200)
        body = h.json()
        self.assertEqual(body["app_name"], "Tokenly")
        self.assertTrue(body["token_estimator"]["available"])
        self.assertEqual(len(body["providers"]), 6)

        anon = TestClient(app)
        s_out = anon.get("/api/auth/session")
        self.assertEqual(s_out.status_code, 200)
        self.assertEqual(s_out.json(), {"authenticated": False, "user": None})

        s_in = self.client.get("/api/auth/session")
        self.assertEqual(s_in.status_code, 200)
        self.assertTrue(s_in.json()["authenticated"])

    def test_02_full_upload_ocr_optimize_prompt_history_cycle(self) -> None:
        pdf = helpers.make_pdf_bytes(
            "BUG REPORT\nBUG REPORT\nHTTP Status: 500\nRetry limit: 3\napi_key=sk-proj-1234567890abcdefghijklmnop"
        )
        up = self.client.post(
            "/api/files/upload",
            files=[("files", ("bug_report.pdf", io.BytesIO(pdf), "application/pdf"))],
        )
        self.assertEqual(up.status_code, 200, up.text)
        file_id = up.json()["files"][0]["file_id"]

        ocr = self.client.post(
            "/api/files/ocr",
            json={"file_ids": [file_id], "prefer_pdf_text_layer": True, "preserve_layout": True},
        )
        self.assertEqual(ocr.status_code, 200, ocr.text)
        extracted = ocr.json()["combined_text"]
        self.assertIn("500", extracted)

        # Optimize with secret redaction OFF -> warns
        opt_warn = self.client.post(
            "/api/optimize",
            json={
                "original_text": extracted + "\n\n\n\n",
                "provider": "heuristic",
                "options": {"redact_secrets": False},
                "save_to_history": False,
            },
        )
        self.assertEqual(opt_warn.status_code, 200)
        self.assertTrue(any("Privacy warning" in w for w in opt_warn.json()["warnings"]))

        # Optimize with secret redaction ON -> redacts & saves history
        opt = self.client.post(
            "/api/optimize",
            json={
                "original_text": extracted + "\n\n\n\n",
                "provider": "heuristic",
                "options": {"redact_secrets": True},
                "save_to_history": True,
                "source_files": ["bug_report.pdf"],
                "user_question": "Why did HTTP 500 occur?",
            },
        )
        self.assertEqual(opt.status_code, 200)
        data = opt.json()
        self.assertNotIn("1234567890abcdefghijklmnop", data["optimized_text"])
        self.assertIn("REDACTED", data["optimized_text"])
        self.assertGreater(data["token_analysis"]["savings_percent_estimated"], 0)
        session_id = data["session_id"]
        self.assertIsNotNone(session_id)

        # Regenerate & persist edited prompt
        prompt = self.client.post(
            "/api/prompt/generate",
            json={
                "extracted_info": data["optimized_text"],
                "user_question": "Give root cause of HTTP 500",
                "target_model": "chatgpt",
                "session_id": session_id,
            },
        )
        self.assertEqual(prompt.status_code, 200)
        self.assertIn("### 1. Context", prompt.json()["prompt"])

        # History CRUD & dashboard aggregation
        hist = self.client.get("/api/history").json()
        self.assertGreaterEqual(hist["total"], 1)
        item = self.client.get(f"/api/history/{session_id}")
        self.assertEqual(item.status_code, 200)
        self.assertIn("root cause", item.json()["user_question"].lower())

        upd = self.client.patch(
            f"/api/history/{session_id}",
            json={"generated_prompt": "Custom edited prompt", "title": "Updated Title"},
        )
        self.assertEqual(upd.status_code, 200)
        self.assertEqual(upd.json()["title"], "Updated Title")

        dash = self.client.get("/api/dashboard").json()
        self.assertGreaterEqual(dash["total_sessions"], 1)

        # Cleanup record & file
        self.assertEqual(self.client.delete(f"/api/history/{session_id}").status_code, 200)
        self.assertEqual(self.client.delete(f"/api/files/{file_id}").json()["deleted"], True)

    def test_03_explicit_fallback_when_local_qwen_unavailable(self) -> None:
        r = self.client.post(
            "/api/optimize",
            json={
                "original_text": "Line A\nLine A\n\n\nLine B",
                "provider": "local_qwen",
                "allow_fallback": True,
                "save_to_history": False,
            },
        )
        self.assertEqual(r.status_code, 200, r.text)
        body = r.json()
        self.assertEqual(body["provider_requested"], "local_qwen")
        self.assertEqual(body["provider_used"], "heuristic")
        self.assertTrue(body["used_fallback"])

    def test_04_png_upload_accepted_and_gracefully_warns_without_paddle(self) -> None:
        png = helpers.make_png_bytes()
        up = self.client.post(
            "/api/files/upload",
            files=[("files", ("shot.png", io.BytesIO(png), "image/png"))],
        )
        self.assertEqual(up.status_code, 200, up.text)
        fid = up.json()["files"][0]["file_id"]

        ocr = self.client.post("/api/files/ocr", json={"file_ids": [fid]})
        self.assertEqual(ocr.status_code, 200)
        self.assertIn(ocr.json()["results"][0]["status"], ("completed", "warning"))
        self.client.delete(f"/api/files/{fid}")

    def test_05_token_analyze_endpoint(self) -> None:
        r = self.client.post(
            "/api/tokens/analyze",
            json={"original_text": "one two three four five six", "optimized_text": "one two"},
        )
        self.assertEqual(r.status_code, 200)
        self.assertGreater(r.json()["savings_percent_estimated"], 0)

    def test_06_external_provider_blocked_by_privacy_policy(self) -> None:
        r = self.client.post(
            "/api/optimize",
            json={
                "original_text": "secret corporate text",
                "provider": "openai",
                "allow_fallback": False,
                "save_to_history": False,
            },
        )
        self.assertEqual(r.status_code, 403)


if __name__ == "__main__":
    unittest.main()
