"""Pipeline simulation in virtual time: ``python -m bench.pipeline``.

Runs the *real* orchestrator, agents, rate limiters and SQLite database against the mock
APIs of ``bench/world.py`` for two hours of virtual time (takes seconds to minutes of real
time) and reports throughput, waiting times, starvation, per-source usage and how fast a
failing source shows up in the status. All results are SIMULATED (see docs/PERFORMANCE.md).
"""

from __future__ import annotations

import argparse
import asyncio
import json
import random
import statistics
import sys
import tempfile
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

import httpx

from agents.orchestrator import Orchestrator
from bench import vtime
from bench.world import Fault, World
from chains.registry import build_providers, build_sources
from core import clock
from core.config import Settings
from core.events import EventBus
from database.db import Database

FAULT_START = 40 * 60.0
FAULT_END = 70 * 60.0
STARVED_AFTER = 20 * 60.0

SCENARIOS: dict[str, list[Fault]] = {
    "normal": [],
    # Busy market: 10 new pairs per chain and minute (instead of 3) – shows the capacity limit.
    "busy": [],
    # A security source hangs (every request runs into a 15 s timeout) for 30 minutes.
    "source_down": [Fault("goplus", FAULT_START, FAULT_END, "hang")],
    # GeckoTerminal answers HTTP 429 above 2 requests/minute for 30 minutes.
    "rate_limited": [Fault("geckoterminal", FAULT_START, FAULT_END, "429", limit=2)],
    # The server loses its internet connection for 20 minutes (all sources fail fast).
    "network_down": [Fault("*", FAULT_START, FAULT_START + 20 * 60, "connect")],
    # The exchange-rate service (Frankfurter) is unreachable for 2 minutes after start.
    "fx_blip": [Fault("frankfurter", 0, 120, "connect")],
}
NEW_PER_MIN = {"busy": 10.0}


@dataclass
class Result:
    scenario: str
    hours: float
    security_checks: int = 0
    security_checks_per_hour: float = 0.0
    security_checks_per_hour_h2: float = 0.0
    first_watch_min: float | None = None
    first_watch_new_pools_min: float | None = None
    watched_total: int = 0
    discovered: int = 0
    eligible_in_world: int = 0
    eligible_discovered: int = 0
    wait_found_to_checked_min: dict[str, float] = field(default_factory=dict)
    wait_eligible_to_checked_min: dict[str, float] = field(default_factory=dict)
    starved: int = 0
    starved_of: int = 0
    trades: int = 0
    usage: dict[str, dict[str, float]] = field(default_factory=dict)
    reaction_unhealthy_s: float | None = None
    reaction_warning_s: float | None = None
    yellow_seconds: float = 0.0
    light_colors: dict[str, float] = field(default_factory=dict)
    max_loop_gap_s: dict[str, float] = field(default_factory=dict)
    notes: list[str] = field(default_factory=list)


def _pct(values: list[float], q: float) -> float:
    if not values:
        return float("nan")
    values = sorted(values)
    k = (len(values) - 1) * q
    lo, hi = int(k), min(int(k) + 1, len(values) - 1)
    return values[lo] + (values[hi] - values[lo]) * (k - lo)


def _summary(values: list[float]) -> dict[str, float]:
    if not values:
        return {"n": 0}
    return {
        "n": len(values),
        "median": round(statistics.median(values), 1),
        "p95": round(_pct(values, 0.95), 1),
    }


def _light(bot: Orchestrator) -> str:
    try:
        from api.routes import system_light
    except Exception:  # pragma: no cover
        return "?"
    return str(system_light(bot)["color"])


async def simulate(scenario: str, seed: int, hours: float, workdir: Path) -> Result:
    random.seed(seed)
    loop = asyncio.get_running_loop()
    duration = hours * 3600
    world = World(
        seed,
        vtime.EPOCH,
        loop.time,
        new_per_min=NEW_PER_MIN.get(scenario, 3.0),
        faults=SCENARIOS[scenario],
    )
    transport = httpx.MockTransport(world.handle)
    settings = Settings(data_dir=workdir / scenario, fill_latency_s=2.0)
    db = Database(settings.db_path)
    await db.connect()
    sources = build_sources()
    for client in sources.all():
        client.transport = transport
    providers = build_providers(settings, sources)
    bus = EventBus(max_queue=100_000)
    events = bus.subscribe()
    bot = Orchestrator(settings, db, bus, sources, providers)

    checks: list[tuple[float, str, str]] = []  # (t, chain, address)
    for provider in providers.values():
        original = provider.security

        async def counted(address: str, pair: str, _o: Any = original, _p: Any = provider) -> Any:
            checks.append((loop.time(), _p.chain, address))
            return await _o(address, pair)

        provider.security = counted  # type: ignore[method-assign, assignment]

    accepted_at: list[tuple[float, str, str]] = []
    warnings_raised: list[tuple[float, str, str]] = []
    unhealthy_at: dict[str, float] = {}
    colors: dict[str, float] = {}
    last_seen_cycle: dict[str, str] = {}
    last_change: dict[str, float] = {}
    max_gap: dict[str, float] = {}

    async def consume() -> None:
        while True:
            ev = await events.get()
            if ev["type"] == "token" and ev["data"].get("verdict") == "accepted":
                accepted_at.append((loop.time(), ev["data"]["chain"], ev["data"]["address"]))
            elif ev["type"] == "warning" and ev["data"].get("action") == "raised":
                warnings_raised.append((loop.time(), ev["data"]["code"], ev["data"]["scope"]))

    async def sample() -> None:
        step = 2.0
        while True:
            t = loop.time()
            for client in sources.all():
                if not client.health.healthy and client.name not in unhealthy_at:
                    unhealthy_at[client.name] = t
            color = _light(bot)
            colors[color] = colors.get(color, 0.0) + step
            for name, ts in bot.last_cycle.items():
                if last_seen_cycle.get(name) != ts:
                    last_seen_cycle[name] = ts
                    last_change[name] = t
                max_gap[name] = max(max_gap.get(name, 0.0), t - last_change.get(name, 0.0))
            await asyncio.sleep(step)

    await bot.startup()
    bot.start()
    helpers = [asyncio.create_task(consume()), asyncio.create_task(sample())]
    await asyncio.sleep(duration)
    await bot.stop()
    for task in helpers:
        task.cancel()
    await asyncio.gather(*helpers, return_exceptions=True)

    res = Result(scenario=scenario, hours=hours)
    res.security_checks = len(checks)
    res.security_checks_per_hour = round(len(checks) / hours, 1)
    if hours >= 2:
        res.security_checks_per_hour_h2 = float(sum(1 for t, _, _ in checks if t >= 3600))
    res.first_watch_min = round(accepted_at[0][0] / 60, 1) if accepted_at else None
    res.watched_total = len(accepted_at)

    rows = await db.fetchall("SELECT chain, address, first_seen, source FROM tokens")
    source = {(r["chain"], r["address"]): r["source"] for r in rows}
    gecko = [t for t, c, a in accepted_at if source.get((c, a)) == "geckoterminal"]
    res.first_watch_new_pools_min = round(gecko[0] / 60, 1) if gecko else None
    first_seen = {
        (r["chain"], r["address"].lower()): (
            clock.parse_iso(r["first_seen"]) - vtime.EPOCH
        ).total_seconds()
        for r in rows
    }
    res.discovered = len(first_seen)
    first_check: dict[tuple[str, str], float] = {}
    for t, chain, address in checks:
        first_check.setdefault((chain, address.lower()), t)
    res.wait_found_to_checked_min = _summary(
        [(t - first_seen[k]) / 60 for k, t in first_check.items() if k in first_seen]
    )
    eligible = world.eligible_tokens(duration)
    res.eligible_in_world = sum(1 for tok, _ in eligible if tok.created >= 0)
    waits: list[float] = []
    starved = considered = 0
    for tok, at in eligible:
        key = (tok.chain, tok.address.lower())
        if key not in first_seen:
            continue
        res.eligible_discovered += tok.created >= 0
        ready = max(at, first_seen[key])
        checked = first_check.get(key)
        # A check before the token became ready counts from "ready" (re-check later).
        later = [t for t, c, a in checks if (c, a.lower()) == key and t >= ready]
        done = later[0] if later else None
        if done is not None:
            waits.append((done - ready) / 60)
        if ready < duration - STARVED_AFTER:
            considered += 1
            if done is None or done - ready > STARVED_AFTER:
                starved += 1
        del checked
    res.wait_eligible_to_checked_min = _summary(waits)
    res.starved, res.starved_of = starved, considered
    trades = await db.fetchone("SELECT COUNT(*) AS n FROM trades")
    res.trades = int(trades["n"]) if trades else 0
    res.usage = world.usage(duration)
    res.light_colors = {k: round(v / 60, 1) for k, v in sorted(colors.items())}
    res.yellow_seconds = colors.get("yellow", 0.0)
    res.max_loop_gap_s = {k: round(v) for k, v in sorted(max_gap.items())}

    faults = SCENARIOS[scenario]
    if faults:
        f = faults[0]
        names = (
            [c.name for c in sources.all()]
            if f.bucket == "*"
            else [c.name for c in sources.all() if c.name.startswith(f.bucket)]
        )
        hits = [unhealthy_at[n] - f.start for n in names if unhealthy_at.get(n, -1) >= f.start]
        res.reaction_unhealthy_s = round(min(hits), 1) if hits else None
        warn = [
            t - f.start
            for t, _code, scope in warnings_raised
            if t >= f.start and any(scope.startswith(n) for n in names)
        ]
        res.reaction_warning_s = round(min(warn), 1) if warn else None
    await sources.close()
    await db.close()
    return res


def run(scenarios: list[str], seeds: list[int], hours: float) -> list[Result]:
    out = []
    for seed in seeds:
        for name in scenarios:
            with tempfile.TemporaryDirectory(prefix="tulipa-bench-") as tmp:
                workdir = Path(tmp)

                def job(n: str = name, s: int = seed, w: Path = workdir) -> Any:
                    return simulate(n, s, hours, w)

                res: Result = vtime.run(job)
                res.notes.append(f"seed={seed}")
                out.append(res)
    return out


def aggregate(results: list[Result]) -> list[Result]:
    """Median over seeds per scenario (numbers only; lists/dicts from the first seed)."""
    by_name: dict[str, list[Result]] = {}
    for r in results:
        by_name.setdefault(r.scenario, []).append(r)
    out = []
    for name, rs in by_name.items():
        if len(rs) == 1:
            out.append(rs[0])
            continue
        agg = Result(scenario=name, hours=rs[0].hours)
        for attr in (
            "security_checks",
            "security_checks_per_hour",
            "security_checks_per_hour_h2",
            "first_watch_min",
            "first_watch_new_pools_min",
            "watched_total",
            "discovered",
            "eligible_in_world",
            "eligible_discovered",
            "starved",
            "starved_of",
            "trades",
            "reaction_unhealthy_s",
            "reaction_warning_s",
            "yellow_seconds",
        ):
            values = [getattr(r, attr) for r in rs if getattr(r, attr) is not None]
            setattr(agg, attr, round(statistics.median(values), 1) if values else None)
        for attr in ("wait_found_to_checked_min", "wait_eligible_to_checked_min"):
            keys = {k for r in rs for k in getattr(r, attr)}
            setattr(
                agg,
                attr,
                {
                    k: round(statistics.median([getattr(r, attr).get(k, 0) for r in rs]), 1)
                    for k in keys
                },
            )
        agg.usage = rs[0].usage
        agg.light_colors = rs[0].light_colors
        agg.max_loop_gap_s = {
            k: max(r.max_loop_gap_s.get(k, 0) for r in rs) for k in rs[0].max_loop_gap_s
        }
        agg.notes = [f"median of {len(rs)} seeds"]
        out.append(agg)
    return out


def to_markdown(results: list[Result]) -> str:
    lines = [
        "| Szenario | Prüfungen/h | erste Beobachtung (min; nur neue Pools) | Wartezeit "
        "bereit→geprüft Median/P95 (min) | verhungert | entdeckt/geeignet | "
        "Reaktion Ausfall (s) | Gelb (min) |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for r in results:
        w = r.wait_eligible_to_checked_min
        lines.append(
            f"| {r.scenario} | {r.security_checks_per_hour} | {r.first_watch_min} "
            f"({r.first_watch_new_pools_min}) | "
            f"{w.get('median', '–')} / {w.get('p95', '–')} | {r.starved}/{r.starved_of} | "
            f"{r.eligible_discovered}/{r.eligible_in_world} | "
            f"{r.reaction_unhealthy_s if r.reaction_unhealthy_s is not None else '–'} | "
            f"{round(r.yellow_seconds / 60, 1)} |"
        )
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m bench.pipeline")
    parser.add_argument("--scenario", default="all", help="all or " + ", ".join(SCENARIOS))
    parser.add_argument("--seeds", default="1,2,3", help="comma separated random seeds")
    parser.add_argument("--hours", type=float, default=2.0)
    parser.add_argument("--json", type=Path, help="write full results as JSON")
    args = parser.parse_args(argv)
    names = list(SCENARIOS) if args.scenario == "all" else args.scenario.split(",")
    import logging

    logging.disable(logging.CRITICAL)
    raw = run(names, [int(x) for x in args.seeds.split(",")], args.hours)
    results = aggregate(raw)
    print(to_markdown(results))
    for r in results:
        usage = ", ".join(
            f"{k} {v['per_min_avg']:.1f}/min (Spitze {v['per_min_peak']:.0f}, "
            f"Limit {v['provider_limit']:.0f}, 429: {v['http_429']:.0f})"
            for k, v in r.usage.items()
            if v["requests"]
        )
        print(f"\n[{r.scenario}] Nutzung: {usage}")
        print(f"[{r.scenario}] Schleifen max. Lücke (s): {r.max_loop_gap_s}")
        print(f"[{r.scenario}] Ampel (min): {r.light_colors} · Trades: {r.trades}")
        print(f"[{r.scenario}] Wartezeit gefunden→geprüft (min): {r.wait_found_to_checked_min}")
        if r.reaction_warning_s is not None:
            print(f"[{r.scenario}] Warnung nach {r.reaction_warning_s} s")
    if args.json:
        args.json.write_text(
            json.dumps(
                {"median": [asdict(r) for r in results], "runs": [asdict(r) for r in raw]}, indent=2
            )
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
