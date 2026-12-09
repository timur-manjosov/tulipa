"""Demo server with SIMULATED market data – for screenshots and trying out the dashboard.

    TULIPA_DATA_DIR=/tmp/tulipa-demo python -m core.cli set-password   # once
    TULIPA_DATA_DIR=/tmp/tulipa-demo python -m bench.demo [port] [seed]

The real app (API, agents, risk manager, database) runs in real time; only the HTTP data
sources are replaced by the simulated market from ``bench/world.py``. No request leaves
the machine. Everything shown is simulated – label screenshots accordingly. Not part of
the Docker image.
"""

from __future__ import annotations

import sys
import time
from datetime import UTC, datetime

import httpx
import uvicorn

from api.main import create_app
from bench.world import World
from chains.registry import build_providers, build_sources
from core.config import get_settings


def main() -> None:
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8010
    seed = int(sys.argv[2]) if len(sys.argv) > 2 else 1
    settings = get_settings()
    t0 = time.monotonic()
    world = World(seed, datetime.now(UTC), lambda: time.monotonic() - t0)
    transport = httpx.MockTransport(world.handle)
    sources = build_sources()
    for client in sources.all():
        client.transport = transport
    app = create_app(settings, sources, build_providers(settings, sources))
    print(f"Demo (simulierte Marktdaten / simulated market data): http://127.0.0.1:{port}")
    uvicorn.run(app, host="127.0.0.1", port=port, log_level="warning")


if __name__ == "__main__":
    main()
