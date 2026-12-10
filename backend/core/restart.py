"""Orderly self-restart for changes that need a fresh process (v1.2.0, decision D36).

Inside the Docker container (``TULIPA_CONTAINER=1``, set in the Dockerfile) the process
ends itself with SIGTERM: uvicorn shuts down cleanly (agents stopped, database closed)
and Docker starts it again (``restart: unless-stopped`` in docker-compose.yml, inherited
by docker-compose.local.yml). Without a container (development) nothing is killed; the
caller shows "please restart" instead.
"""

from __future__ import annotations

import asyncio
import logging
import os
import signal

log = logging.getLogger("tulipa")


def in_container() -> bool:
    return os.environ.get("TULIPA_CONTAINER") == "1"


def schedule_restart(delay_s: float = 1.0) -> bool:
    """Ask the running server to stop after ``delay_s`` (so the HTTP answer still goes
    out). Returns False when there is no supervisor to start it again."""
    if not in_container():
        return False

    def stop() -> None:
        log.info("orderly restart requested – stopping, Docker starts the app again")
        os.kill(os.getpid(), signal.SIGTERM)

    asyncio.get_running_loop().call_later(delay_s, stop)
    return True
