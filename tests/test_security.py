"""Security, authorization, IDOR, RBAC, upload hardening, and privacy test suite."""

from __future__ import annotations

import io
import unittest

from tests import helpers  # noqa: F401 - initializes isolated env first

from fastapi.testclient import TestClient
from app.core.config import Settings
from app.core.security import hash_password, verify_password
from app.main import app


class TestTokenlySecurity(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.anon = TestClient(app)
        cls.alice = TestClient(app)
        cls.bob = TestClient(app)

        r1 = cls.alice.post(
            "/api/auth/register",
            json={"email": "alice_sec@example.com", "full_name": "Alice", "password": "AlicePassword123!"},
        )
        assert r1.status_code == 201, r1.text
        cls.alice_role = r1.json()["user"]["role"]

        r2 = cls.bob.post(
            "/api/auth/register",
            json={"email": "bob_sec@example.com", "full_name": "Bob", "password": "BobPassword456!"},
        )
        assert r2.status_code == 201, r2.text
        assert r2.json()["user"]["role"] == "user"

    @classmethod
    def tearDownClass(cls) -> None:
        cls.alice.delete("/api/auth/me")
        cls.bob.delete("/api/auth/me")

    def test_01_all_private_endpoints_require_auth(self) -> None:
        private = [
            ("GET", "/api/auth/me"),
            ("GET", "/api/dashboard"),
            ("GET", "/api/providers"),
            ("GET", "/api/files"),
            ("POST", "/api/files/ocr"),
            ("POST", "/api/optimize"),
            ("POST", "/api/tokens/analyze"),
            ("POST", "/api/prompt/generate"),
            ("GET", "/api/history"),
            ("DELETE", "/api/history"),
            ("GET", "/api/admin/overview"),
        ]
        for method, path in private:
            with self.subTest(method=method, path=path):
                r = self.anon.request(method, path, json={})
                self.assertEqual(r.status_code, 401)

    def test_02_security_headers_present(self) -> None:
        r = self.anon.get("/api/health")
        self.assertEqual(r.headers.get("X-Content-Type-Options"), "nosniff")
        self.assertEqual(r.headers.get("X-Frame-Options"), "DENY")
        self.assertEqual(r.headers.get("Referrer-Policy"), "strict-origin-when-cross-origin")

    def test_03_argon2id_password_hashing(self) -> None:
        hashed = hash_password("MyStrongSecret!9")
        self.assertTrue(hashed.startswith("$argon2id$"))
        self.assertTrue(verify_password("MyStrongSecret!9", hashed))
        self.assertFalse(verify_password("WrongPassword", hashed))

    def test_04_duplicate_email_and_anti_enumeration(self) -> None:
        dup = self.anon.post(
            "/api/auth/register",
            json={"email": "ALICE_SEC@example.com", "full_name": "Clone", "password": "Password123!"},
        )
        self.assertEqual(dup.status_code, 409)

        wrong_pw = self.anon.post(
            "/api/auth/login",
            json={"email": "alice_sec@example.com", "password": "wrong"},
        )
        no_user = self.anon.post(
            "/api/auth/login",
            json={"email": "ghost@example.com", "password": "wrong"},
        )
        self.assertEqual(wrong_pw.status_code, 401)
        self.assertEqual(no_user.status_code, 401)
        self.assertEqual(wrong_pw.json()["detail"], no_user.json()["detail"])

    def test_05_cross_user_idor_isolation(self) -> None:
        pdf = helpers.make_pdf_bytes("ALICE PRIVATE DOC 777")
        up = self.alice.post(
            "/api/files/upload",
            files=[("files", ("alice_private.pdf", io.BytesIO(pdf), "application/pdf"))],
        )
        self.assertEqual(up.status_code, 200)
        alice_fid = up.json()["files"][0]["file_id"]
        self.assertEqual(len(alice_fid), 32)  # Full 128-bit UUID hex

        opt = self.alice.post(
            "/api/optimize",
            json={"original_text": "ALICE SECRET 777", "provider": "heuristic", "save_to_history": True},
        )
        alice_sid = opt.json()["session_id"]

        # Bob must see zero Alice data & be blocked on every direct ID operation
        self.assertEqual(len(self.bob.get("/api/files").json()), 0)
        self.assertEqual(len(self.bob.get("/api/history").json()["items"]), 0)
        self.assertEqual(self.bob.get(f"/api/history/{alice_sid}").status_code, 404)
        self.assertEqual(
            self.bob.patch(f"/api/history/{alice_sid}", json={"generated_prompt": "hijack"}).status_code,
            404,
        )
        self.assertEqual(self.bob.delete(f"/api/history/{alice_sid}").status_code, 404)
        self.assertEqual(self.bob.post("/api/files/ocr", json={"file_ids": [alice_fid]}).status_code, 404)
        self.assertFalse(self.bob.delete(f"/api/files/{alice_fid}").json()["deleted"])

        # Cleanup Alice test records
        self.alice.delete(f"/api/history/{alice_sid}")
        self.alice.delete(f"/api/files/{alice_fid}")

    def test_06_rbac_admin_vs_user(self) -> None:
        self.assertEqual(self.bob.get("/api/admin/overview").status_code, 403)
        if self.alice_role == "admin":
            res = self.alice.get("/api/admin/overview")
            self.assertEqual(res.status_code, 200)
            self.assertIn("total_users", res.json())
            # Must not expose private text fields
            self.assertNotIn("original_text", res.text)

    def test_07_upload_validation_and_dos_limits(self) -> None:
        # Unsupported extension
        bad_ext = self.bob.post(
            "/api/files/upload",
            files=[("files", ("malware.exe", io.BytesIO(b"MZ"), "application/octet-stream"))],
        )
        self.assertEqual(bad_ext.status_code, 400)

        # Spoofed PDF magic bytes
        spoof_pdf = self.bob.post(
            "/api/files/upload",
            files=[("files", ("fake.pdf", io.BytesIO(b"NOT_A_PDF"), "application/pdf"))],
        )
        self.assertEqual(spoof_pdf.status_code, 400)

        # Spoofed PNG magic bytes
        spoof_png = self.bob.post(
            "/api/files/upload",
            files=[("files", ("fake.png", io.BytesIO(b"NOT_A_PNG"), "image/png"))],
        )
        self.assertEqual(spoof_png.status_code, 400)

        # PDF page-count bomb (>MAX_PDF_PAGES=5 in test env)
        huge_pdf = helpers.make_pdf_bytes("overflow", pages=7)
        too_many_pages = self.bob.post(
            "/api/files/upload",
            files=[("files", ("huge.pdf", io.BytesIO(huge_pdf), "application/pdf"))],
        )
        self.assertEqual(too_many_pages.status_code, 400)

        # Batch upload cap (>MAX_FILES_PER_UPLOAD=3 in test env)
        png = helpers.make_png_bytes(60, 60)
        too_many_files = self.bob.post(
            "/api/files/upload",
            files=[("files", (f"f{i}.png", io.BytesIO(png), "image/png")) for i in range(4)],
        )
        self.assertEqual(too_many_files.status_code, 400)

        # Path traversal filename sanitized
        trav = self.bob.post(
            "/api/files/upload",
            files=[("files", ("../../evil.png", io.BytesIO(png), "image/png"))],
        )
        self.assertEqual(trav.status_code, 200)
        stored = trav.json()["files"][0]["stored_name"]
        self.assertNotIn("..", stored)
        self.assertNotIn("/", stored)
        self.assertNotIn("\\", stored)
        self.bob.delete(f"/api/files/{trav.json()['files'][0]['file_id']}")

        # Oversized text rejected with 413
        big_txt = self.bob.post(
            "/api/optimize",
            json={"original_text": "x" * 100_005, "provider": "heuristic"},
        )
        self.assertEqual(big_txt.status_code, 413)

    def test_08_production_secret_and_cookie_guards(self) -> None:
        with self.assertRaises(RuntimeError):
            Settings(app_env="production", jwt_secret_key="").ensure_secret()
        with self.assertRaises(RuntimeError):
            Settings(cookie_samesite="none", cookie_secure=False, jwt_secret_key="abc").ensure_secret()
        # Wildcard CORS stripped when credentials enabled
        cfg = Settings(cors_origins="*,https://tokenly-ai.vercel.app", jwt_secret_key="abc")
        self.assertNotIn("*", cfg.cors_origin_list)

    def test_09_rate_limiter_triggers_429(self) -> None:
        client = TestClient(app)
        statuses = []
        for _ in range(17):
            r = client.post(
                "/api/auth/login",
                json={"email": "ratelimit_target@example.com", "password": "wrong"},
            )
            statuses.append(r.status_code)
        self.assertIn(429, statuses)

    def test_10_right_to_erasure_invalidates_cookie_and_clears_disk(self) -> None:
        temp_user = TestClient(app)
        r = temp_user.post(
            "/api/auth/register",
            json={"email": "erase_me@example.com", "full_name": "Erase", "password": "ErasePassword123!"},
        )
        self.assertEqual(r.status_code, 201)
        uid = r.json()["user"]["id"]
        png = helpers.make_png_bytes(60, 60)
        temp_user.post(
            "/api/files/upload",
            files=[("files", ("temp.png", io.BytesIO(png), "image/png"))],
        )
        user_dir = helpers.get_temp_root() / "uploads" / uid
        self.assertTrue(user_dir.exists())

        del_res = temp_user.delete("/api/auth/me")
        self.assertEqual(del_res.status_code, 200)
        self.assertFalse(user_dir.exists())  # Disk folder deleted
        self.assertEqual(temp_user.get("/api/auth/me").status_code, 401)


if __name__ == "__main__":
    unittest.main()
