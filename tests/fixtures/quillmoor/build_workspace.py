#!/usr/bin/env python3
"""(Re)build the Quillmoor evidence workspace from the fixture server.

    python3 tests/fixtures/quillmoor/build_workspace.py            # rewrite workspace/
    python3 tests/fixtures/quillmoor/build_workspace.py --out DIR  # build elsewhere (tests do this)

Starts serve.py on a fixed port (8765, so URLs in the evidence are stable),
runs the full-site-audit scripts against it, and writes the evidence to
workspace/audit/evidence/. The eval cases copy this workspace into the
agent's sandbox, where the live site is unreachable.

Run it after changing site/, serve.py or any script, then commit the result.
tests/test_audit_scripts.py fails when the committed workspace no longer
matches what the scripts produce.
"""

from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
SCRIPTS = REPO / "skills" / "full-site-audit" / "scripts"
PORT = 8765
BASE = f"http://127.0.0.1:{PORT}/"


def wait_up(url: str, timeout: float = 10) -> None:
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        try:
            urllib.request.urlopen(url, timeout=1).read()
            return
        except Exception:
            time.sleep(0.1)
    raise RuntimeError(f"fixture server did not start at {url}")


def build(out: Path, port: int = PORT) -> Path:
    base = f"http://127.0.0.1:{port}/"
    evidence = out / "audit" / "evidence"
    if evidence.exists():
        shutil.rmtree(evidence)
    evidence.mkdir(parents=True)
    server = subprocess.Popen([sys.executable, str(HERE / "serve.py"), "--port", str(port)],
                              stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        wait_up(base)
        def run(*a: object) -> None:
            # Run from inside the workspace with relative paths, so no machine path lands in the evidence.
            subprocess.run([sys.executable, *map(str, a)], check=True, cwd=out,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        ev = "audit/evidence"
        run(SCRIPTS / "crawl.py", base, "--out", f"{ev}/crawl", "--delay", "0", "--workers", "2")
        run(SCRIPTS / "onpage.py", f"{ev}/crawl", "--out", ev)
        run(SCRIPTS / "robots_check.py", f"{ev}/crawl", "--out", ev)
        run(SCRIPTS / "bot_access.py", base, base + "kettles/aurora", "--out", ev, "--delay", "0")
    finally:
        server.terminate()
        server.wait(timeout=5)
    return evidence


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, default=HERE / "workspace")
    ap.add_argument("--port", type=int, default=PORT)
    args = ap.parse_args()
    ev = build(args.out, args.port)
    print(f"built {ev}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
