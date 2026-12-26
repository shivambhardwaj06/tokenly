"""Concurrent load & capacity benchmark for Tokenly (real measured metrics).

Spins up the FastAPI app in-process via httpx.ASGITransport AND measures:
- Throughput (req/s)
- Latency percentiles (p50, p95, p99, max in ms)
- Error rate (%)
- Process RSS memory usage (MB)
across 10, 25, 50, and 100 concurrent virtual users.

Note: Results reflect THIS machine's CPU/RAM with the deterministic heuristic
optimizer (no external LLM network latency). Cloud LLM throughput depends on
the upstream provider's rate limits and latency.
"""

from __future__ import annotations

import asyncio
import json
import os
import statistics
import time
from pathlib import Path

import httpx
import psutil

from tests import helpers  # noqa: F401 - initializes isolated temp DB/uploads

# Raise auth rate limit strictly for benchmark setup user creation
os.environ["AUTH_RATE_LIMIT_PER_MIN"] = "120"
from app.core.config import get_settings  # noqa: E402

get_settings.cache_clear()
from app.main import app  # noqa: E402

SAMPLE_PAYLOAD = {
    "original_text": (
        "BUG REPORT - Auth Middleware   \n"
        "BUG REPORT - Auth Middleware\n"
        "===============================\n"
        "HTTP Status:   500 Internal Server Error\n\n\n"
        "def verify_token(token: str) -> dict:\n"
        "    if not token:\n"
        "        raise ValueError('Missing token')\n"
        "    return jwt.decode(token, KEY, algorithms=['HS256'])\n\n"
        "Retry limit is set to 3 with backoff 500ms.\n"
    ),
    "provider": "heuristic",
    "options": {"redact_secrets": True},
    "save_to_history": False,
}


def percentile(values: list[float], p: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    idx = min(len(ordered) - 1, int(round((p / 100.0) * (len(ordered) - 1))))
    return round(ordered[idx], 2)


async def run_scenario(
    client: httpx.AsyncClient,
    name: str,
    concurrency: int,
    total_requests: int,
    coro_fn,
) -> dict:
    sem = asyncio.Semaphore(concurrency)
    latencies: list[float] = []
    errors = 0

    async def worker():
        nonlocal errors
        async with sem:
            t0 = time.perf_counter()
            try:
                status = await coro_fn(client)
                if status >= 400:
                    errors += 1
            except Exception:
                errors += 1
            latencies.append((time.perf_counter() - t0) * 1000.0)

    proc = psutil.Process(os.getpid())
    t_start = time.perf_counter()
    await asyncio.gather(*(worker() for _ in range(total_requests)))
    elapsed = time.perf_counter() - t_start
    rss_mb = round(proc.memory_info().rss / (1024 * 1024), 1)

    return {
        "scenario": name,
        "concurrency": concurrency,
        "total_requests": total_requests,
        "duration_sec": round(elapsed, 3),
        "rps": round(total_requests / max(elapsed, 0.001), 1),
        "p50_ms": percentile(latencies, 50),
        "p95_ms": percentile(latencies, 95),
        "p99_ms": percentile(latencies, 99),
        "avg_ms": round(statistics.mean(latencies), 2) if latencies else 0.0,
        "error_rate_pct": round((errors / total_requests) * 100.0, 2),
        "rss_mb": rss_mb,
    }


async def run_all_benchmarks() -> dict:
    transport = httpx.ASGITransport(app=app)
    results: list[dict] = []

    async def hit_health(cl):
        r = await cl.get("/api/health")
        return r.status_code

    async def hit_session(cl):
        r = await cl.get("/api/auth/session")
        return r.status_code

    async def hit_tokens(cl):
        r = await cl.post(
            "/api/tokens/analyze",
            json={"original_text": SAMPLE_PAYLOAD["original_text"], "optimized_text": "clean text"},
        )
        return r.status_code

    async def hit_optimize(cl):
        r = await cl.post("/api/optimize", json=SAMPLE_PAYLOAD)
        return r.status_code

    async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
        reg = await client.post(
            "/api/auth/register",
            json={
                "email": "bench@example.com",
                "full_name": "Benchmark User",
                "password": "BenchPassword123!",
            },
        )
        assert reg.status_code == 201, reg.text

        # Measure single Argon2id login latency separately (CPU-intensive by design)
        login_times = []
        for _ in range(5):
            t0 = time.perf_counter()
            lr = await client.post(
                "/api/auth/login",
                json={"email": "bench@example.com", "password": "BenchPassword123!"},
            )
            assert lr.status_code == 200
            login_times.append((time.perf_counter() - t0) * 1000.0)

        for conc in (10, 25, 50, 100):
            results.append(await run_scenario(client, "GET /api/health", conc, conc * 5, hit_health))
            results.append(await run_scenario(client, "GET /api/auth/session", conc, conc * 5, hit_session))
            results.append(await run_scenario(client, "POST /api/tokens/analyze", conc, conc * 4, hit_tokens))
            results.append(await run_scenario(client, "POST /api/optimize (heuristic + secret scan)", conc, conc * 4, hit_optimize))

        await client.delete("/api/auth/me")

    summary = {
        "cpu_count_logical": psutil.cpu_count(logical=True),
        "ram_total_gb": round(psutil.virtual_memory().total / (1024**3), 1),
        "argon2id_login_avg_ms": round(statistics.mean(login_times), 1),
        "scenarios": results,
    }
    out_path = Path(__file__).resolve().parent / "benchmark_results.json"
    out_path.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    return summary


if __name__ == "__main__":
    data = asyncio.run(run_all_benchmarks())
    print(json.dumps(data, indent=2))
