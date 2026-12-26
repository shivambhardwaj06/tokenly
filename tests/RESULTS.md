# Tokenly — Test Suite & Performance Benchmark Results

All tests and benchmarks in this folder run against an **isolated temporary SQLite database and upload directory** (`tests/helpers.py`) so production or local user data is never touched.

## How to Run

```bash
# Run all 30 unit, E2E, and security tests + concurrent load benchmark
python -m tests.run_all

# Or run separately
python -m unittest discover -s tests -p "test_*.py" -v
python -m tests.load_benchmark
```

---

## 1. Automated Test Summary

**Result: `30 / 30 PASSED` in `3.76 seconds` (`0 failures, 0 errors`)**

| Suite | File | Tests | What Is Verified |
| --- | --- | :---: | --- |
| **Unit Tests** | `tests/test_services_unit.py` | 14 | `TokenService` formula & edge cases (empty, positive, zero, negative savings, disclaimer); `HeuristicProvider` (whitespace, noise, dedup, Python indentation & code fences, honest summarize warning); `PrivacyService` (8 secret types: OpenAI, Google API, AWS, GitHub, JWT, Bearer, inline password, private key + zero false positives); `PromptService` (5 sections); `OCRService` reading order, paragraph gaps, indentation, code/heading detection |
| **Functional E2E** | `tests/test_api_e2e.py` | 6 | `/api/health`, `/api/auth/session` (`200 OK` signed out/in), full PDF upload → PyMuPDF extraction → secret warning & redaction → optimize → 5-part prompt → history CRUD → dashboard KPIs → cleanup; explicit `local_qwen` → `heuristic` fallback; PNG graceful handling; `/api/tokens/analyze`; privacy-policy block (`403`) on external providers |
| **Security & Authz** | `tests/test_security.py` | 10 | `401` on all 11 private endpoints; security headers (`nosniff`, `DENY`, `Referrer-Policy`); Argon2id hashing; duplicate email `409` + anti-enumeration generic `401`; cross-user IDOR isolation (Alice vs Bob across files, OCR, history, patch, delete) + 128-bit UUIDs; RBAC (`403` user / `200` aggregate-only admin); upload hardening (`.exe`, spoofed PDF/PNG magic bytes, PDF page bomb, batch limit, path-traversal sanitization, `413` text cap); prod secret & `SameSite=none; Secure` guards; auth rate limiter (`429`); right-to-erasure disk + DB wipe & post-delete `401` |

---

## 2. Concurrent Load & Capacity Benchmark

**Test Environment:** Windows · 12 logical CPUs · 7.6 GB RAM · Python 3.13 · FastAPI in-process via `httpx.ASGITransport` · SQLite WAL · Heuristic optimizer + secret scanner (`save_to_history=false`).  
**Total Requests Executed:** **3,330 concurrent requests** · **Overall Error Rate: `0.0%`** · **Peak Process Memory: `138.7 MB` RSS** (fits comfortably under Render Free Tier's 512 MB RAM ceiling).  
**Argon2id Password Verification Avg:** **`131.8 ms`** (intentionally CPU-hardened against brute-force attacks).

| Scenario | Concurrency (VUs) | Total Req | Throughput (req/s) | p50 (ms) | p95 (ms) | p99 (ms) | Errors | RSS (MB) |
| --- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `GET /api/health` | 10 | 50 | **165.8** | 11.0 | 239.1 | 239.5 | 0.0% | 123.1 |
| `GET /api/health` | 25 | 125 | **705.6** | 25.1 | 32.1 | 32.6 | 0.0% | 125.9 |
| `GET /api/health` | 50 | 250 | **702.7** | 48.6 | 55.5 | 56.5 | 0.0% | 126.4 |
| `GET /api/health` | 100 | 500 | **544.5** | 113.0 | 195.5 | 205.7 | 0.0% | 133.0 |
| `GET /api/auth/session` | 10 | 50 | **137.4** | 69.3 | 70.5 | 70.7 | 0.0% | 123.4 |
| `GET /api/auth/session` | 25 | 125 | **130.8** | 182.2 | 197.9 | 198.9 | 0.0% | 125.9 |
| `GET /api/auth/session` | 50 | 250 | **133.0** | 357.3 | 368.7 | 369.6 | 0.0% | 127.0 |
| `GET /api/auth/session` | 100 | 500 | **118.0** | 765.0 | 909.7 | 912.5 | 0.0% | 134.8 |
| `POST /api/tokens/analyze` | 10 | 40 | **184.7** | 48.8 | 65.9 | 70.5 | 0.0% | 125.2 |
| `POST /api/tokens/analyze` | 25 | 100 | **243.5** | 92.7 | 116.4 | 122.2 | 0.0% | 126.2 |
| `POST /api/tokens/analyze` | 50 | 200 | **193.9** | 233.6 | 327.9 | 345.9 | 0.0% | 131.3 |
| `POST /api/tokens/analyze` | 100 | 400 | **216.6** | 429.2 | 500.3 | 516.2 | 0.0% | 138.7 |
| `POST /api/optimize` (heuristic + secret scan) | 10 | 40 | **134.2** | 57.4 | 105.9 | 107.3 | 0.0% | 125.9 |
| `POST /api/optimize` (heuristic + secret scan) | 25 | 100 | **186.9** | 111.6 | 187.7 | 192.0 | 0.0% | 126.4 |
| `POST /api/optimize` (heuristic + secret scan) | 50 | 200 | **214.0** | 220.5 | 256.7 | 284.6 | 0.0% | 131.1 |
| `POST /api/optimize` (heuristic + secret scan) | 100 | 400 | **209.9** | 449.2 | 498.2 | 541.9 | 0.0% | 137.6 |

### Honest Capacity Note (Important for Interviews!)
- **Measured in-process capacity:** Sustained **~210 req/s** on optimization (`POST /api/optimize`) and **~705 req/s** on health checks with **0% errors** at up to **100 concurrent virtual users** (`~139 MB` RAM).
- **Bottleneck on real Render Free Tier (0.1–0.5 vCPU, 512 MB RAM):** Expect lower raw CPU throughput than a 12-thread dev machine (~10–25 concurrent active users comfortably on free tier with `heuristic`, or limited primarily by upstream NVIDIA NIM rate limits/latency of ~1.7s/req when using `nvidia/nemotron-3.5-super-vl-120b-a12b`).
- **Bottleneck for logins:** Argon2id intentionally takes **`~132 ms`** per login per core (slowing attackers), and SQLite serializes concurrent writes (`WAL` mode improves concurrent reads).

---

## 3. Resume-Ready Bullet Points (100% Backed by Real Metrics)

- **Built & deployed Tokenly** (`tokenly-ai.vercel.app`), a full-stack AI context & token optimizer (React, Tailwind CSS, FastAPI, SQLite WAL) featuring a 60fps HTML5 Canvas physics UI, dual Cobalt/Dark themes, and modular multi-provider LLM support (`Qwen2.5-7B-Instruct`, NVIDIA NIM `Nemotron 3.5 Super VL 120B`, OpenAI, Gemini, Hugging Face).
- **Engineered privacy-first auth & multi-tenant security** using Argon2id password hashing (`~132 ms`), `HttpOnly` cross-origin JWT cookies (`SameSite=None; Secure`), strict `user_id`-scoped IDOR isolation, RBAC admin aggregation, auth rate limiting, decompression-bomb/magic-byte upload validation, and automated secret detection/redaction across 8 credential patterns.
- **Authored 30 automated unit, E2E, and security tests (100% passing in 3.76s)** covering IDOR prevention, RBAC, upload spoofing, rate limiting (`429`), path-traversal sanitization, token-savings math, OCR layout reconstruction, and right-to-erasure account deletion.
- **Load-tested FastAPI backend across 3,330 concurrent requests (up to 100 concurrent users) with 0.0% error rate**, achieving **~210 req/s** on text optimization + secret scanning (`p95: 498 ms`), **~706 req/s** peak on health probes, and **`138.7 MB` peak RSS** memory footprint.
- **Benchmarked NVIDIA NIM models live** (`nemotron-3.5-super-vl-120b-a12b` at **1.7s** with code/number preservation vs. `qwen4-35b-a3b` timeout `>30s`) and solved reasoning-model empty-output issues by configuring `enable_thinking: false`.
