"""In-process benchmark (real time): ``python -m bench.inprocess``.

Measures the pure Python + SQLite cost of one ``watch_cycle`` and one FILTER pass for
N = 20 / 60 / 180 / 360 tokens with fake providers (no network latency) and a real SQLite
file in WAL mode. Reports the median of several runs.
"""

from __future__ import annotations

import argparse
import asyncio
import logging
import statistics
import sys
import tempfile
import time
from datetime import timedelta
from pathlib import Path

from chains.provider import ChainDataProvider
from core import clock
from core.config import Settings
from database import repo
from database.db import Database
from tests.fakes import FakeProvider, make_snap
from tests.system import make_system

CHAINS = ("solana", "ethereum", "base")


async def _setup(n: int, workdir: Path, status: str) -> tuple[object, Database]:
    settings = Settings(data_dir=workdir, fill_latency_s=0)
    settings.max_watchlist_per_chain = max(60, n // 3 + 1)  # benchmark only: above the cap
    db = Database(settings.db_path)
    await db.connect()
    providers: dict[str, ChainDataProvider] = {
        "solana": FakeProvider("solana"),
        "ethereum": FakeProvider("ethereum", fee_usd="3"),
        "base": FakeProvider("base", fee_usd="0.01"),
    }
    bot = await make_system(db, settings, providers)
    now = clock.now()
    for i in range(n):
        chain = CHAINS[i % 3]
        address = f"T{i:05d}"
        # Calm market data: the strategies do not fire, so no trades change the state.
        snap = make_snap(
            chain=chain,
            address=address,
            change_m5=0,
            change_h1=1,
            buys_m5=5,
            sells_m5=5,
            pair_created_at=now - timedelta(hours=2),
        )
        providers[chain].snaps[address] = snap  # type: ignore[attr-defined]
        await db.execute(
            "INSERT INTO tokens(chain, address, symbol, pair_address, source, status, "
            "first_seen, updated_at, watch_until) VALUES(?, ?, 'T', ?, 'bench', ?, ?, ?, ?)",
            (
                chain,
                address,
                snap.pair_address,
                status,
                clock.iso(now),
                clock.iso(now),
                clock.iso(now + timedelta(hours=2)),
            ),
        )
    return bot, db


async def measure(n: int, runs: int) -> dict[str, float]:
    out: dict[str, float] = {}
    with tempfile.TemporaryDirectory() as tmp:
        bot, db = await _setup(n, Path(tmp) / "watch", repo.WATCH)
        times = []
        for _ in range(runs):
            t0 = time.perf_counter()
            await bot.watch_cycle()  # type: ignore[attr-defined]
            times.append((time.perf_counter() - t0) * 1000)
        out["watch_cycle_ms"] = statistics.median(times)
        await db.close()

        times = []
        for r in range(runs):
            bot, db = await _setup(n, Path(tmp) / f"filter{r}", repo.NEW)
            t0 = time.perf_counter()
            await bot.filter.process_pending()  # type: ignore[attr-defined]
            times.append((time.perf_counter() - t0) * 1000)
            await db.close()
        out["filter_pass_ms"] = statistics.median(times)
    return out


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m bench.inprocess")
    parser.add_argument("--sizes", default="20,60,180,360")
    parser.add_argument("--runs", type=int, default=5)
    args = parser.parse_args(argv)
    logging.disable(logging.CRITICAL)
    print("| N | watch_cycle (ms) | ms/Token | FILTER-Durchlauf (ms) |")
    print("|---|---|---|---|")
    for n in (int(x) for x in args.sizes.split(",")):
        res = asyncio.run(measure(n, args.runs))
        print(
            f"| {n} | {res['watch_cycle_ms']:.0f} | {res['watch_cycle_ms'] / n:.2f} | "
            f"{res['filter_pass_ms']:.0f} |"
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
