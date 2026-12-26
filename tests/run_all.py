"""One-command runner for all Tokenly unit, E2E, security tests, and load benchmark."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def main() -> int:
    print("=== 1. Running Unit, Functional E2E & Security Tests ===")
    r1 = subprocess.run(
        [sys.executable, "-m", "unittest", "discover", "-s", "tests", "-p", "test_*.py", "-v"],
        cwd=str(ROOT),
    )
    if r1.returncode != 0:
        return r1.returncode

    print("\n=== 2. Running Concurrent Load & Capacity Benchmark ===")
    r2 = subprocess.run(
        [sys.executable, "-m", "tests.load_benchmark"],
        cwd=str(ROOT),
    )
    return r2.returncode


if __name__ == "__main__":
    raise SystemExit(main())
