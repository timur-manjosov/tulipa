"""Token security sources – all free and keyless (checked 2026-11-27).

* GoPlus Security  https://api.gopluslabs.io  (EVM: /api/v1/token_security/{chain_id},
  Solana: /api/v1/solana/token_security). No published keyless limit -> we use 10/min.
* RugCheck        https://api.rugcheck.xyz   (/v1/tokens/{mint}/report/summary, Solana)
* Honeypot.is     https://api.honeypot.is    (/v2/IsHoneypot, Ethereum + Base)

Parsers are pure functions so they are easy to test with recorded responses.
Every flag carries a plain-language reason in German and English.
"""

from __future__ import annotations

import contextlib
from dataclasses import dataclass, field
from decimal import Decimal
from typing import Any

from chains.models import SecurityFlag
from core.http import SourceClient, SourceError
from core.money import HUNDRED, ZERO, D

GOPLUS_URL = "https://api.gopluslabs.io"
RUGCHECK_URL = "https://api.rugcheck.xyz"
HONEYPOT_URL = "https://api.honeypot.is"

DEAD_ADDRESSES = {
    "0x0000000000000000000000000000000000000000",
    "0x000000000000000000000000000000000000dead",
    "1nc1nerator11111111111111111111111111111111",
}

MAX_TAX_PCT = Decimal("10")


def make_clients() -> tuple[SourceClient, SourceClient, SourceClient]:
    goplus = SourceClient("goplus", GOPLUS_URL, per_minute=10, cache_ttl_s=1800, timeout_s=20)
    rugcheck = SourceClient("rugcheck", RUGCHECK_URL, per_minute=20, cache_ttl_s=1800)
    honeypot = SourceClient(
        "honeypot.is", HONEYPOT_URL, per_minute=20, cache_ttl_s=1800, timeout_s=25
    )
    return goplus, rugcheck, honeypot


@dataclass
class SecurityFindings:
    flags: list[SecurityFlag] = field(default_factory=list)
    holder_count: int | None = None
    top10_pct: Decimal | None = None
    buy_tax_pct: Decimal | None = None
    sell_tax_pct: Decimal | None = None
    lp_locked_pct: Decimal | None = None

    def add(self, code: str, critical: bool, de: str, en: str) -> None:
        self.flags.append(SecurityFlag(code, critical, de, en))


def _flag(value: Any) -> bool:
    return str(value).strip() == "1"


def _top10_pct(holders: Any, exclude: set[str]) -> Decimal | None:
    """Share of supply held by the 10 largest *normal* wallets, in percent.

    Locked holdings, burn addresses and the pool itself are excluded – they are not
    wallets that can dump the token. GoPlus reports ``percent`` as a fraction (0.05 = 5 %).
    """
    if not isinstance(holders, list):
        return None
    total = ZERO
    for holder in holders[:10]:
        if not isinstance(holder, dict):
            continue
        address = str(holder.get("address") or holder.get("token_account") or "").lower()
        if _flag(holder.get("is_locked")) or address in exclude or address in DEAD_ADDRESSES:
            continue
        total += D(holder.get("percent"), ZERO)
    return total * HUNDRED


# --------------------------------------------------------------------------- GoPlus EVM
_EVM_CRITICAL: list[tuple[str, str, str, str]] = [
    (
        "is_honeypot",
        "HONEYPOT",
        "Honeypot: Token kann nach dem Kauf nicht verkauft werden.",
        "Honeypot: the token cannot be sold after buying.",
    ),
    (
        "cannot_sell_all",
        "CANNOT_SELL_ALL",
        "Man kann nicht alle Token verkaufen.",
        "You cannot sell all tokens.",
    ),
    (
        "cannot_buy",
        "CANNOT_BUY",
        "Der Token kann nicht gekauft werden.",
        "The token cannot be bought.",
    ),
    (
        "is_blacklisted",
        "BLACKLIST",
        "Der Besitzer kann Wallets sperren (Blacklist).",
        "The owner can block wallets (blacklist).",
    ),
    (
        "hidden_owner",
        "HIDDEN_OWNER",
        "Der Vertrag hat einen versteckten Besitzer.",
        "The contract has a hidden owner.",
    ),
    (
        "can_take_back_ownership",
        "TAKE_BACK_OWNERSHIP",
        "Der Besitzer kann sich die Kontrolle zurückholen.",
        "The owner can take back ownership.",
    ),
    (
        "owner_change_balance",
        "OWNER_CHANGE_BALANCE",
        "Der Besitzer kann Guthaben anderer Wallets ändern.",
        "The owner can change other wallets' balances.",
    ),
    (
        "selfdestruct",
        "SELFDESTRUCT",
        "Der Vertrag kann sich selbst zerstören.",
        "The contract can self-destruct.",
    ),
    (
        "transfer_pausable",
        "TRANSFER_PAUSABLE",
        "Der Besitzer kann den Handel anhalten.",
        "The owner can pause trading.",
    ),
    (
        "slippage_modifiable",
        "TAX_MODIFIABLE",
        "Der Besitzer kann die Gebühren (Steuern) ändern.",
        "The owner can change the fees (taxes).",
    ),
    (
        "is_proxy",
        "PROXY",
        "Proxy-Vertrag: Der Code kann jederzeit ausgetauscht werden.",
        "Proxy contract: the code can be replaced at any time.",
    ),
    ("is_airdrop_scam", "AIRDROP_SCAM", "Als Airdrop-Betrug bekannt.", "Known airdrop scam."),
]


def parse_goplus_evm(data: Any, address: str, pair_address: str) -> SecurityFindings:
    if not isinstance(data, dict) or data.get("code") != 1:
        raise ValueError("GoPlus returned an error")
    result = data.get("result") or {}
    info = result.get(address.lower()) or result.get(address)
    if not isinstance(info, dict) or not info:
        raise ValueError("GoPlus has no data for this token yet")
    findings = SecurityFindings()
    for key, code, de, en in _EVM_CRITICAL:
        if _flag(info.get(key)):
            findings.add(code, True, de, en)
    if str(info.get("is_open_source")) == "0":
        findings.add(
            "CLOSED_SOURCE",
            True,
            "Der Quellcode ist nicht veröffentlicht.",
            "The source code is not published.",
        )
    owner = str(info.get("owner_address") or "").lower()
    renounced = owner in ("", *DEAD_ADDRESSES)
    if _flag(info.get("is_mintable")) and not renounced:
        findings.add(
            "MINTABLE",
            True,
            "Der Besitzer kann neue Token erzeugen (Mint).",
            "The owner can create new tokens (mint).",
        )
    buy_tax = (
        D(info.get("buy_tax"), ZERO) * HUNDRED if info.get("buy_tax") not in (None, "") else None
    )
    sell_tax = (
        D(info.get("sell_tax"), ZERO) * HUNDRED if info.get("sell_tax") not in (None, "") else None
    )
    findings.buy_tax_pct, findings.sell_tax_pct = buy_tax, sell_tax
    for label_de, label_en, tax in (("Kauf", "Buy", buy_tax), ("Verkauf", "Sell", sell_tax)):
        if tax is not None and tax > MAX_TAX_PCT:
            findings.add(
                "HIGH_TAX",
                True,
                f"{label_de}-Steuer zu hoch ({tax:.1f} %).",
                f"{label_en} tax too high ({tax:.1f} %).",
            )
    try:
        findings.holder_count = int(str(info.get("holder_count")))
    except ValueError:
        findings.holder_count = None
    exclude = {pair_address.lower()}
    for dex in info.get("dex") or []:
        if isinstance(dex, dict) and dex.get("pair"):
            exclude.add(str(dex["pair"]).lower())
    findings.top10_pct = _top10_pct(info.get("holders"), exclude)
    return findings


async def goplus_evm(
    client: SourceClient, chain_id: str, address: str, pair_address: str
) -> SecurityFindings:
    data = await client.get_json(
        f"/api/v1/token_security/{chain_id}", {"contract_addresses": address}
    )
    try:
        return parse_goplus_evm(data, address, pair_address)
    except ValueError as exc:
        raise SourceError(client.name, str(exc)) from exc


# ------------------------------------------------------------------------ GoPlus Solana
def _status_on(obj: Any) -> bool:
    return isinstance(obj, dict) and str(obj.get("status")) == "1"


def parse_goplus_solana(data: Any, mint: str, pair_address: str) -> SecurityFindings:
    if not isinstance(data, dict) or data.get("code") != 1:
        raise ValueError("GoPlus returned an error")
    info = (data.get("result") or {}).get(mint)
    if not isinstance(info, dict) or not info:
        raise ValueError("GoPlus has no data for this token yet")
    findings = SecurityFindings()
    if _status_on(info.get("mintable")):
        findings.add(
            "MINT_AUTHORITY",
            True,
            "Mint-Authority aktiv: Es können jederzeit neue Token erzeugt werden.",
            "Mint authority active: new tokens can be created at any time.",
        )
    if _status_on(info.get("freezable")):
        findings.add(
            "FREEZE_AUTHORITY",
            True,
            "Freeze-Authority aktiv: Dein Guthaben könnte eingefroren werden.",
            "Freeze authority active: your balance could be frozen.",
        )
    if _status_on(info.get("balance_mutable_authority")):
        findings.add(
            "BALANCE_MUTABLE",
            True,
            "Guthaben können von außen geändert werden.",
            "Balances can be changed externally.",
        )
    if str(info.get("none_transferable")) == "1":
        findings.add(
            "NON_TRANSFERABLE",
            True,
            "Der Token ist nicht übertragbar.",
            "The token is not transferable.",
        )
    if str(info.get("default_account_state")) == "2":
        findings.add(
            "DEFAULT_FROZEN",
            True,
            "Neue Konten sind standardmäßig eingefroren.",
            "New accounts are frozen by default.",
        )
    hooks = info.get("transfer_hook")
    if isinstance(hooks, list) and hooks:
        findings.add(
            "TRANSFER_HOOK",
            True,
            "Transfer-Hook: Fremder Code läuft bei jedem Transfer.",
            "Transfer hook: external code runs on every transfer.",
        )
    fee = (
        (info.get("transfer_fee") or {}).get("current_fee_rate")
        if isinstance(info.get("transfer_fee"), dict)
        else None
    )
    if isinstance(fee, dict):
        # fee_rate is in basis points for Token-2022 transfer fees.
        rate_pct = D(fee.get("fee_rate"), ZERO) / 100
        findings.sell_tax_pct = findings.buy_tax_pct = rate_pct
        if rate_pct > MAX_TAX_PCT:
            findings.add(
                "HIGH_TAX",
                True,
                f"Transfer-Gebühr zu hoch ({rate_pct:.1f} %).",
                f"Transfer fee too high ({rate_pct:.1f} %).",
            )
    findings.top10_pct = _top10_pct(info.get("holders"), {pair_address.lower()})
    return findings


async def goplus_solana(client: SourceClient, mint: str, pair_address: str) -> SecurityFindings:
    data = await client.get_json("/api/v1/solana/token_security", {"contract_addresses": mint})
    try:
        return parse_goplus_solana(data, mint, pair_address)
    except ValueError as exc:
        raise SourceError(client.name, str(exc)) from exc


# ----------------------------------------------------------------------------- RugCheck
def parse_rugcheck(data: Any) -> SecurityFindings:
    if not isinstance(data, dict) or data.get("error"):
        raise ValueError("RugCheck returned an error")
    findings = SecurityFindings()
    for risk in data.get("risks") or []:
        if not isinstance(risk, dict):
            continue
        level = str(risk.get("level", "")).lower()
        name = str(risk.get("name", "Risiko"))[:80]
        if level == "danger":
            findings.add(
                f"RUGCHECK:{name}",
                True,
                f"RugCheck-Warnung (gefährlich): {name}",
                f"RugCheck warning (danger): {name}",
            )
        elif level == "warn":
            findings.add(
                f"RUGCHECK:{name}", False, f"RugCheck-Hinweis: {name}", f"RugCheck notice: {name}"
            )
    if data.get("lpLockedPct") is not None:
        findings.lp_locked_pct = D(data.get("lpLockedPct"), ZERO)
    return findings


async def rugcheck(client: SourceClient, mint: str) -> SecurityFindings:
    data = await client.get_json(f"/v1/tokens/{mint}/report/summary")
    try:
        return parse_rugcheck(data)
    except ValueError as exc:
        raise SourceError(client.name, str(exc)) from exc


# ---------------------------------------------------------------------------- Honeypot
def parse_honeypot(data: Any) -> SecurityFindings:
    if not isinstance(data, dict):
        raise ValueError("Honeypot.is returned an unexpected response")
    findings = SecurityFindings()
    honeypot = data.get("honeypotResult") or {}
    if honeypot.get("isHoneypot") is True:
        findings.add(
            "HONEYPOT",
            True,
            "Honeypot (Simulation): Verkauf nicht möglich.",
            "Honeypot (simulation): selling is not possible.",
        )
    if data.get("simulationSuccess") is False:
        findings.add(
            "SIMULATION_FAILED",
            True,
            "Kauf/Verkauf-Simulation fehlgeschlagen – Verkauf evtl. unmöglich.",
            "Buy/sell simulation failed – selling may be impossible.",
        )
    summary = data.get("summary") or {}
    raw_level = summary.get("riskLevel")
    try:
        level = int(raw_level) if raw_level is not None else None
    except (TypeError, ValueError):
        level = None
    if level is not None and level >= 60:
        findings.add(
            "HIGH_RISK",
            True,
            f"Honeypot.is stuft das Risiko als hoch ein ({level}/100).",
            f"Honeypot.is rates the risk as high ({level}/100).",
        )
    sim = data.get("simulationResult") or {}
    if sim:
        findings.buy_tax_pct = D(sim.get("buyTax"), ZERO)
        findings.sell_tax_pct = D(sim.get("sellTax"), ZERO)
        worst = max(findings.buy_tax_pct, findings.sell_tax_pct)
        if worst > MAX_TAX_PCT:
            findings.add(
                "HIGH_TAX",
                True,
                f"Simulierte Steuer zu hoch ({worst:.1f} %).",
                f"Simulated tax too high ({worst:.1f} %).",
            )
    token = data.get("token") or {}
    if token.get("totalHolders") is not None:
        with contextlib.suppress(TypeError, ValueError):
            findings.holder_count = int(token["totalHolders"])
    return findings


async def honeypot(
    client: SourceClient, chain_id: str, address: str, pair_address: str
) -> SecurityFindings:
    params = {"address": address, "chainID": chain_id}
    if pair_address:
        params["pair"] = pair_address
    data = await client.get_json("/v2/IsHoneypot", params)
    try:
        return parse_honeypot(data)
    except ValueError as exc:
        raise SourceError(client.name, str(exc)) from exc
