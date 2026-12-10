"""Screenshots of every dashboard page from the demo – ``python -m bench.screenshots [options]``.

Starts ``bench.demo`` (real app, SIMULATED market data, nothing leaves the machine) in a fresh
temporary data directory, sets a throw-away password, lets the simulated market run for a
while and then drives a headless Chromium through all pages:

* themes: light and dark (``prefers-color-scheme`` emulation),
* sizes: desktop 1440×900 and phone 390×844,
* language: German; the Cockpit additionally in English.

Every image carries the visible label "Simulierte Marktdaten – Demo" (D30). The PNGs go to a
temporary directory (printed at the end) unless ``--out`` is given. Development tool only: needs
``npm run build`` beforehand (the demo serves ``frontend/dist``) and Node.js with Playwright
(``require("playwright")`` must resolve). Not part of the Docker image (``.dockerignore``).

    PYTHONPATH=. .venv/bin/python -m bench.screenshots --warmup 90 --out /tmp/shots
"""

from __future__ import annotations

import argparse
import os
import secrets
import shutil
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import httpx

HERE = Path(__file__).resolve().parent
BACKEND = HERE.parent


def _free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def _wait_ready(base: str, proc: subprocess.Popen[bytes], timeout: float = 60) -> None:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if proc.poll() is not None:
            raise RuntimeError("Demo-Server hat sich beendet / demo server exited")
        try:
            if httpx.get(f"{base}/api/public/info", timeout=2).status_code == 200:
                return
        except httpx.HTTPError:
            pass
        time.sleep(0.5)
    raise RuntimeError("Demo-Server antwortet nicht / demo server not ready")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", type=Path, help="target directory (default: new temp dir)")
    parser.add_argument(
        "--warmup", type=float, default=75, help="seconds of simulated market before shooting"
    )
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("--pages", default="", help="comma-separated page keys (default: all)")
    parser.add_argument("--themes", default="light,dark")
    parser.add_argument("--sizes", default="desktop,phone")
    parser.add_argument(
        "--scale", type=float, default=1, help="deviceScaleFactor (2 for images people see)"
    )
    parser.add_argument("--viewport-only", action="store_true", help="no full-page images")
    parser.add_argument(
        "--qa",
        action="store_true",
        help="run the browser checks (bench/qa.mjs: layout shift, 200 % zoom, focus, targets, "
        "landmarks, reduced motion, disclaimer) instead of taking pictures",
    )
    args = parser.parse_args(argv)

    if shutil.which("node") is None:
        print("Node.js fehlt / Node.js is missing", file=sys.stderr)
        return 2
    out = args.out or Path(tempfile.mkdtemp(prefix="tulipa-shots-"))
    out.mkdir(parents=True, exist_ok=True)
    data_dir = Path(tempfile.mkdtemp(prefix="tulipa-demo-"))
    password = secrets.token_urlsafe(18)
    env = {**os.environ, "TULIPA_DATA_DIR": str(data_dir), "PYTHONPATH": str(BACKEND)}
    subprocess.run(
        [sys.executable, "-m", "core.cli", "set-password", "--stdin"],
        input=password.encode(),
        env=env,
        cwd=BACKEND,
        check=True,
        capture_output=True,
    )
    port = _free_port()
    base = f"http://127.0.0.1:{port}"
    demo = subprocess.Popen(
        [sys.executable, "-m", "bench.demo", str(port), str(args.seed)],
        env=env,
        cwd=BACKEND,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    try:
        _wait_ready(base, demo)
        print(f"Demo läuft ({base}); simulierter Markt wärmt {args.warmup:.0f} s auf …", flush=True)
        time.sleep(args.warmup)
        driver_env = {
            **os.environ,
            "SHOTS_BASE": base,
            "SHOTS_OUT": str(out),
            "SHOTS_PASSWORD": password,
            "SHOTS_PAGES": args.pages,
            "SHOTS_THEMES": args.themes,
            "SHOTS_SIZES": args.sizes,
            "SHOTS_SCALE": str(args.scale),
            "SHOTS_FULL": "0" if args.viewport_only else "1",
        }
        result = subprocess.run(
            ["node", str(HERE / ("qa.mjs" if args.qa else "screenshots.mjs"))],
            env=driver_env,
            check=False,
        )
    finally:
        demo.terminate()
        try:
            demo.wait(timeout=15)
        except subprocess.TimeoutExpired:
            demo.kill()
        shutil.rmtree(data_dir, ignore_errors=True)
    print(f"Bilder: {out}")
    return result.returncode


if __name__ == "__main__":
    raise SystemExit(main())
