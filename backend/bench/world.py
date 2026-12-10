"""A simulated market of new memecoins plus mock versions of every external API.

Used only by the pipeline simulation (``python -m bench.pipeline``). Response shapes follow
the parsers in ``chains/sources`` (and the recorded examples in ``tests/test_sources.py``).
All numbers below are *assumptions* of the simulation, not measurements of real markets:

* 3 new pairs per chain per minute (30 per 10 minutes), plus 24 h of history before start
* kinds: 15 % "good" (pass the market checks once 10 minutes old), 25 % "quiet" (too little
  volume; 30 % of them become active after 15-60 minutes), 40 % "thin" (too little
  liquidity), 20 % "scam pattern" (pump / wash volume / no sells)
* security: 60 % of the market-passing tokens are clean, the rest has a critical flag;
  GoPlus has no data for tokens younger than 3 minutes
* DexScreener indexes a new pair 0-3 minutes after creation
* latency 150-600 ms per request, 1 % HTTP 500, provider rate limits answered with HTTP 429
"""

from __future__ import annotations

import asyncio
import json
import math
import random
import zlib
from collections import defaultdict, deque
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Any
from urllib.parse import parse_qs, unquote

import httpx

CHAINS = ("solana", "ethereum", "base")
GT_NETWORK = {"solana": "solana", "ethereum": "eth", "base": "base"}
GT_TO_CHAIN = {v: k for k, v in GT_NETWORK.items()}
GOPLUS_ID = {"1": "ethereum", "8453": "base"}
NATIVE = {
    "solana": ("So11111111111111111111111111111111111111112", "150"),
    "ethereum": ("0xC02aaA39b223FE8D0A0e5C4F27eAD9083C756Cc2", "3000"),
    "base": ("0x4200000000000000000000000000000000000006", "3000"),
}

# Rate limits the *providers* enforce in this simulation (requests per rolling minute).
# GeckoTerminal keyless: ~5/min (CoinGecko keyless docs); GoPlus: 30 calls/min (GoPlus
# docs); DexScreener: 60/min profiles (docs), 300/min tokens (third-party figure);
# the rest are not published – generous values are assumed.
PROVIDER_LIMITS = {
    "geckoterminal": 5,
    "dexscreener-profiles": 60,
    "dexscreener": 300,
    "goplus": 30,
    "rugcheck": 60,
    "honeypot.is": 60,
    "frankfurter": 30,
    "ecb": 30,
    "rpc": 60,
}


def _stable(text: str) -> int:
    """Process-independent hash (``hash()`` of str is randomised per process)."""
    return zlib.crc32(text.encode())


@dataclass
class WToken:
    chain: str
    address: str
    pair: str
    symbol: str
    created: float  # virtual seconds (negative = before simulation start)
    kind: str  # good | quiet | thin | scam
    liquidity: float
    volume_h1: float
    activate_at: float | None = None  # quiet tokens that wake up
    secure: bool = True
    flag: str = ""
    indexed_at: float = 0.0
    profile_at: float | None = None
    scam_mode: str = ""

    def passes_market_at(self, t: float) -> float | None:
        """Earliest time >= creation at which all market checks pass (None = never)."""
        if self.kind == "good":
            start = self.created
        elif self.kind == "quiet" and self.activate_at is not None:
            start = self.activate_at
        else:
            return None
        return max(start, self.created + 600, self.indexed_at)


@dataclass
class Fault:
    bucket: str  # provider name from PROVIDER_LIMITS, or "*" for all
    start: float
    end: float
    kind: str  # "connect" (fails fast), "hang" (times out), "429", "500"
    limit: int = 0  # for kind "429": reduced provider limit


@dataclass
class RequestLog:
    t: float
    bucket: str
    status: int  # 0 = network error


@dataclass
class World:
    seed: int
    epoch: datetime
    now: Callable[[], float]
    new_per_min: float = 3.0
    faults: list[Fault] = field(default_factory=list)

    def __post_init__(self) -> None:
        self.rng = random.Random(self.seed)
        self.tokens: dict[str, list[WToken]] = {c: [] for c in CHAINS}
        self.by_addr: dict[tuple[str, str], WToken] = {}
        self.log: list[RequestLog] = []
        self._windows: dict[str, deque[float]] = defaultdict(deque)
        self._generated_until = -24 * 3600.0
        self._counter = 0
        self._generate(0.0)

    # ------------------------------------------------------------------ market model
    def _new_token(self, chain: str, created: float) -> WToken:
        self._counter += 1
        n = self._counter
        rng = self.rng
        if chain == "solana":
            address = f"Sim{n:08d}" + "x" * 30
            pair = f"SimPair{n:08d}" + "p" * 26
        else:
            address = "0x" + f"{n:040x}"
            pair = "0x" + f"{n + 10**9:040x}"
        roll = rng.random()
        kind = (
            "good" if roll < 0.15 else "quiet" if roll < 0.40 else "thin" if roll < 0.80 else "scam"
        )
        tok = WToken(
            chain=chain,
            address=address,
            pair=pair,
            symbol=f"S{n % 100000}",
            created=created,
            kind=kind,
            liquidity=0.0,
            volume_h1=0.0,
            indexed_at=created + rng.uniform(0, 180),
        )
        if kind == "good":
            tok.liquidity = rng.uniform(15000, 80000)
            tok.volume_h1 = rng.uniform(5000, min(40000, tok.liquidity * 3))
        elif kind == "quiet":
            tok.liquidity = rng.uniform(10000, 40000)
            tok.volume_h1 = rng.uniform(200, 1500)
            if rng.random() < 0.30:
                tok.activate_at = created + rng.uniform(900, 3600)
        elif kind == "thin":
            tok.liquidity = rng.uniform(800, 7500)
            tok.volume_h1 = rng.uniform(500, 6000)
        else:
            tok.liquidity = rng.uniform(9000, 30000)
            tok.volume_h1 = rng.uniform(3000, 20000)
            tok.scam_mode = rng.choice(["pump", "wash", "nosell"])
        if rng.random() > 0.60:
            tok.secure = False
            tok.flag = rng.choice(["honeypot", "mint", "concentrated", "few_holders"])
        if rng.random() < 0.20:
            tok.profile_at = created + rng.uniform(300, 1800)
        return tok

    def _generate(self, until: float) -> None:
        """Create tokens up to virtual time ``until`` (deterministic per seed)."""
        step = 60.0 / self.new_per_min
        while self._generated_until < until:
            self._generated_until += step
            for chain in CHAINS:
                tok = self._new_token(chain, self._generated_until + self.rng.uniform(0, step))
                self.tokens[chain].append(tok)
                self.by_addr[(chain, tok.address.lower())] = tok

    def visible(self, chain: str, t: float) -> list[WToken]:
        self._generate(t)
        return [x for x in self.tokens[chain] if x.created <= t]

    def eligible_tokens(self, end: float) -> list[tuple[WToken, float]]:
        """Tokens that could pass the market checks during [0, end] and when."""
        out = []
        for chain in CHAINS:
            for tok in self.tokens[chain]:
                at = tok.passes_market_at(0)
                if at is None:
                    continue
                at = max(at, 0.0)
                if at < end:
                    out.append((tok, at))
        return out

    # ------------------------------------------------------------------ JSON builders
    def _iso(self, t: float) -> str:
        return (self.epoch + timedelta(seconds=t)).isoformat()

    def _ms(self, t: float) -> int:
        return int((self.epoch + timedelta(seconds=t)).timestamp() * 1000)

    def pair_json(self, tok: WToken, t: float) -> dict[str, Any]:
        rng = random.Random(_stable(f"{tok.address}:{int(t // 30)}"))
        liq = tok.liquidity * rng.uniform(0.98, 1.02)
        vol = tok.volume_h1
        if tok.kind == "quiet" and tok.activate_at is not None and t >= tok.activate_at:
            vol = rng.uniform(4000, 20000)
        change_h1, change_h6 = rng.uniform(-10, 60), rng.uniform(0, 150)
        buys, sells = rng.randint(80, 400), rng.randint(40, 200)
        if tok.kind == "scam":
            if tok.scam_mode == "pump":
                change_h1 = rng.uniform(320, 900)
            elif tok.scam_mode == "wash":
                vol = liq * rng.uniform(9, 20)
            else:
                sells = 0
        price = 0.0001 * (1 + (_stable(tok.address) % 1000) / 100) * rng.uniform(0.97, 1.03)
        quote = "SOL" if tok.chain == "solana" else "WETH"
        return {
            "chainId": tok.chain,
            "dexId": "raydium" if tok.chain == "solana" else "uniswap",
            "url": f"https://dexscreener.com/{tok.chain}/{tok.pair}",
            "pairAddress": tok.pair,
            "baseToken": {"address": tok.address, "name": tok.symbol, "symbol": tok.symbol},
            "quoteToken": {"address": NATIVE[tok.chain][0], "symbol": quote},
            "priceUsd": f"{price:.10f}",
            "txns": {
                "m5": {"buys": buys // 12, "sells": sells // 12},
                "h1": {"buys": buys, "sells": sells},
                "h24": {"buys": buys * 6, "sells": sells * 6},
            },
            "volume": {"m5": vol / 12, "h1": vol, "h6": vol * 4, "h24": vol * 10},
            "priceChange": {"m5": change_h1 / 12, "h1": change_h1, "h6": change_h6, "h24": 80},
            "liquidity": {"usd": round(liq, 2)},
            "fdv": liq * 5,
            "pairCreatedAt": self._ms(tok.created),
        }

    def native_pair(self, chain: str) -> dict[str, Any]:
        address, price = NATIVE[chain]
        return {
            "chainId": chain,
            "dexId": "x",
            "url": "",
            "pairAddress": f"native-{chain}",
            "baseToken": {"address": address, "name": "native", "symbol": "NATIVE"},
            "quoteToken": {"address": "usd", "symbol": "USDC"},
            "priceUsd": price,
            "liquidity": {"usd": 10_000_000},
            "volume": {"h1": 1_000_000},
            "pairCreatedAt": self._ms(-400 * 86400),
        }

    def pool_json(self, tok: WToken, network: str, t: float) -> dict[str, Any]:
        return {
            "id": f"{network}_{tok.pair}",
            "type": "pool",
            "attributes": {
                "name": f"{tok.symbol} / {'SOL' if tok.chain == 'solana' else 'WETH'}",
                "address": tok.pair,
                "base_token_price_usd": self.pair_json(tok, t)["priceUsd"],
                "pool_created_at": self._iso(tok.created),
            },
            "relationships": {"base_token": {"data": {"id": f"{network}_{tok.address}"}}},
        }

    def _holders(self, tok: WToken) -> list[dict[str, Any]]:
        pct = "0.08" if tok.flag == "concentrated" else "0.015"
        return [
            {"address": f"holder{i}{tok.address[-6:]}", "percent": pct, "is_locked": 0}
            for i in range(10)
        ]

    def goplus_evm(self, tok: WToken) -> dict[str, Any]:
        bad = not tok.secure
        info = {
            "is_honeypot": "1" if bad and tok.flag == "honeypot" else "0",
            "is_open_source": "1",
            "is_mintable": "1" if bad and tok.flag == "mint" else "0",
            "owner_address": "0x" + "ab" * 20 if bad and tok.flag == "mint" else "",
            "buy_tax": "0",
            "sell_tax": "0",
            "holder_count": "40" if bad and tok.flag == "few_holders" else "420",
            "holders": self._holders(tok),
            "dex": [{"pair": tok.pair}],
        }
        return {"code": 1, "message": "OK", "result": {tok.address.lower(): info}}

    def goplus_solana(self, tok: WToken) -> dict[str, Any]:
        bad = not tok.secure
        info = {
            "mintable": {"status": "1" if bad and tok.flag in ("mint", "honeypot") else "0"},
            "freezable": {"status": "0"},
            "holders": self._holders(tok),
        }
        return {"code": 1, "message": "OK", "result": {tok.address: info}}

    # ------------------------------------------------------------------ HTTP handler
    def _bucket(self, request: httpx.Request) -> str:
        host = request.url.host
        if host == "api.dexscreener.com":
            return (
                "dexscreener-profiles"
                if request.url.path.startswith("/token-profiles")
                else "dexscreener"
            )
        if host in ("api.geckoterminal.com", "api.coingecko.com"):
            return "geckoterminal"
        if host == "api.gopluslabs.io":
            return "goplus"
        if host == "api.rugcheck.xyz":
            return "rugcheck"
        if host == "api.honeypot.is":
            return "honeypot.is"
        if host == "api.frankfurter.dev":
            return "frankfurter"
        if host == "data-api.ecb.europa.eu":
            return "ecb"
        return "rpc"

    def _fault(self, bucket: str, t: float) -> Fault | None:
        for f in self.faults:
            if f.start <= t < f.end and f.bucket in (bucket, "*"):
                return f
        return None

    def _over_limit(self, bucket: str, t: float, limit: int) -> bool:
        window = self._windows[bucket]
        while window and window[0] <= t - 60:
            window.popleft()
        if len(window) >= limit:
            return True
        window.append(t)
        return False

    async def handle(self, request: httpx.Request) -> httpx.Response:
        t = self.now()
        bucket = self._bucket(request)
        fault = self._fault(bucket, t)
        if fault is not None and fault.kind == "connect":
            self.log.append(RequestLog(t, bucket, 0))
            raise httpx.ConnectError("simulated outage", request=request)
        if fault is not None and fault.kind == "hang":
            self.log.append(RequestLog(t, bucket, 0))
            await asyncio.sleep(15.0)
            raise httpx.ReadTimeout("simulated timeout", request=request)
        await asyncio.sleep(self.rng.uniform(0.15, 0.6))
        limit = PROVIDER_LIMITS[bucket]
        if fault is not None and fault.kind == "429":
            limit = fault.limit
        if self._over_limit(bucket, t, limit):
            self.log.append(RequestLog(t, bucket, 429))
            return httpx.Response(429, headers={"Retry-After": "30"}, json={"error": "limit"})
        if (fault is not None and fault.kind == "500") or self.rng.random() < 0.01:
            self.log.append(RequestLog(t, bucket, 500))
            return httpx.Response(500, json={"error": "server"})
        try:
            body = self._route(request, bucket, self.now())
        except LookupError:
            self.log.append(RequestLog(t, bucket, 404))
            return httpx.Response(404, json={"error": "not found"})
        self.log.append(RequestLog(t, bucket, 200))
        if isinstance(body, str):
            return httpx.Response(200, text=body, headers={"Content-Type": "text/csv"})
        return httpx.Response(
            200, content=json.dumps(body).encode(), headers={"Content-Type": "application/json"}
        )

    def _route(self, request: httpx.Request, bucket: str, t: float) -> Any:
        path = unquote(request.url.path)
        query = {k: v[0] for k, v in parse_qs(request.url.query.decode()).items()}
        parts = [p for p in path.split("/") if p]
        if bucket == "dexscreener-profiles":
            items = [
                x
                for c in CHAINS
                for x in self.visible(c, t)
                if x.profile_at is not None and x.profile_at <= t and x.profile_at > t - 7200
            ]
            items.sort(key=lambda x: x.profile_at or 0, reverse=True)
            out = [{"chainId": x.chain, "tokenAddress": x.address} for x in items[:28]]
            return [{"chainId": "bsc", "tokenAddress": "0xnoise"}, *out[:29]]
        if bucket == "dexscreener":
            chain, addresses = parts[2], parts[3].split(",")
            pairs = []
            for a in addresses:
                if a == NATIVE[chain][0]:
                    pairs.append(self.native_pair(chain))
                    continue
                tok = self.by_addr.get((chain, a.lower()))
                if tok is not None and tok.indexed_at <= t:
                    pairs.append(self.pair_json(tok, t))
            return pairs
        if bucket == "geckoterminal":
            # /api/v2/networks/{net}/new_pools | trending_pools  (or /api/v3/onchain/...)
            i = parts.index("networks")
            network, kind = parts[i + 1], parts[i + 2]
            if network not in GT_TO_CHAIN:
                raise LookupError(network)
            chain = GT_TO_CHAIN[network]
            cached_at = math.floor(t / 60) * 60  # public lists refresh once per minute
            page = int(query.get("page", "1"))
            toks = self.visible(chain, cached_at)
            if kind == "new_pools":
                ordered = sorted(toks[-200:], key=lambda x: x.created, reverse=True)
            elif kind == "trending_pools":
                pool = [x for x in toks[-1500:] if cached_at - 86400 < x.created < cached_at - 3600]
                ordered = sorted(pool, key=lambda x: x.volume_h1 * (x.kind != "thin"), reverse=True)
            else:
                raise LookupError(kind)
            chunk = ordered[(page - 1) * 20 : page * 20]
            return {"data": [self.pool_json(x, network, t) for x in chunk]}
        if bucket == "goplus":
            address = query.get("contract_addresses", "")
            if "solana" in parts:
                tok = self.by_addr.get(("solana", address.lower()))
                if tok is None or t - tok.created < 180:
                    return {"code": 1, "message": "OK", "result": {}}
                return self.goplus_solana(tok)
            chain = GOPLUS_ID.get(parts[-1], "")
            tok = self.by_addr.get((chain, address.lower()))
            if tok is None or t - tok.created < 180:
                return {"code": 1, "message": "OK", "result": {}}
            return self.goplus_evm(tok)
        if bucket == "rugcheck":
            tok = self.by_addr.get(("solana", parts[2].lower()))
            if tok is None:
                raise LookupError(parts[2])
            risks = []
            if not tok.secure and tok.flag == "honeypot":
                risks.append({"name": "Freeze Authority still enabled", "level": "danger"})
            return {"risks": risks, "lpLockedPct": 100, "score": 1}
        if bucket == "honeypot.is":
            chain = GOPLUS_ID.get(query.get("chainID", ""), "")
            tok = self.by_addr.get((chain, query.get("address", "").lower()))
            if tok is None:
                raise LookupError("unknown token")
            hp = not tok.secure and tok.flag == "honeypot"
            return {
                "honeypotResult": {"isHoneypot": hp},
                "simulationSuccess": True,
                "summary": {"riskLevel": 90 if hp else 1},
                "simulationResult": {"buyTax": 0, "sellTax": 0},
                "token": {"totalHolders": 40 if tok.flag == "few_holders" else 420},
            }
        if bucket == "ecb":
            # ECB Data Portal, format=csvdata: USD per 1 EUR
            return (
                "KEY,FREQ,CURRENCY,CURRENCY_DENOM,EXR_TYPE,EXR_SUFFIX,TIME_PERIOD,OBS_VALUE\n"
                "EXR.D.USD.EUR.SP00.A,D,USD,EUR,SP00,A,2026-11-30,1.0870\n"
            )
        if bucket == "frankfurter":
            return {"amount": 1.0, "base": "USD", "date": "2026-11-30", "rates": {"EUR": 0.92}}
        # JSON-RPC eth_gasPrice
        return {"jsonrpc": "2.0", "id": 1, "result": hex(2 * 10**9)}

    # ------------------------------------------------------------------ statistics
    def usage(self, duration: float) -> dict[str, dict[str, float]]:
        out: dict[str, dict[str, float]] = {}
        for bucket in PROVIDER_LIMITS:
            times = sorted(r.t for r in self.log if r.bucket == bucket)
            peak = 0
            j = 0
            for i, ti in enumerate(times):
                while times[j] <= ti - 60:
                    j += 1
                peak = max(peak, i - j + 1)
            out[bucket] = {
                "requests": float(len(times)),
                "per_min_avg": len(times) / (duration / 60) if duration else 0.0,
                "per_min_peak": float(peak),
                "provider_limit": float(PROVIDER_LIMITS[bucket]),
                "http_429": float(
                    sum(1 for r in self.log if r.bucket == bucket and r.status == 429)
                ),
                "errors": float(
                    sum(1 for r in self.log if r.bucket == bucket and r.status in (0, 500))
                ),
            }
        return out
