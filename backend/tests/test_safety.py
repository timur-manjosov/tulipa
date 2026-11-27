"""Static safety checks: no live mode, no wallets/keys, no signing or sending transactions.

These tests scan the source code and dependency files of backend AND frontend.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

from core.config import Settings

ROOT = Path(__file__).resolve().parents[2]
BACKEND = ROOT / "backend"
FRONTEND = ROOT / "frontend"

FORBIDDEN_PACKAGES = {
    # Python
    "web3",
    "eth-account",
    "eth_account",
    "solders",
    "solana",
    "solana-py",
    "anchorpy",
    "bip-utils",
    "bip_utils",
    "mnemonic",
    "pynacl",
    "ecdsa",
    "coincurve",
    "eth-keys",
    "py-solc-x",
    "bitcoinlib",
    "eth-brownie",
    "ape",
    # JavaScript
    "ethers",
    "web3.js",
    "@solana/web3.js",
    "@solana/kit",
    "viem",
    "wagmi",
    "@metamask/sdk",
    "@walletconnect/web3wallet",
    "@solana/wallet-adapter-react",
    "bs58",
    "tweetnacl",
    "@coral-xyz/anchor",
    "@reown/appkit",
}

# Function / method names that would sign or send transactions or handle keys.
FORBIDDEN_CODE = [
    r"eth_sendRawTransaction",
    r"eth_sendTransaction",
    r"sendTransaction",
    r"sendRawTransaction",
    r"signTransaction",
    r"sign_transaction",
    r"signMessage",
    r"sign_message",
    r"Keypair",
    r"from_secret_key",
    r"private_key",
    r"privateKey",
    r"secret_key",
    r"seed_phrase",
    r"seedPhrase",
    r"mnemonic",
    r"wallet_connect",
    r"walletconnect",
    r"live_mode",
    r"LIVE_MODE",
    r"liveMode",
    r"real_trading",
    r"TRADING_MODE",
]

CODE_SUFFIXES = {".py", ".ts", ".tsx", ".js", ".mjs", ".sh"}
SKIP_DIRS = {"node_modules", "dist", ".venv", "__pycache__", "tests", "coverage"}


def _code_files() -> list[Path]:
    files = []
    for base in (BACKEND, FRONTEND / "src"):
        for path in base.rglob("*"):
            if path.suffix in CODE_SUFFIXES and not (SKIP_DIRS & set(path.parts)):
                files.append(path)
    for script in ("install.sh", "tulipa"):
        if (ROOT / script).exists():
            files.append(ROOT / script)
    return files


def _requirement_names(path: Path) -> set[str]:
    names = set()
    for line in path.read_text().splitlines():
        line = line.split("#")[0].strip()
        if not line or line.startswith("-r"):
            continue
        names.add(re.split(r"[\[=<>~! ]", line)[0].lower())
    return names


def test_no_forbidden_python_dependencies() -> None:
    for req in BACKEND.glob("requirements*.txt"):
        assert not (_requirement_names(req) & FORBIDDEN_PACKAGES), req


def test_no_forbidden_js_dependencies() -> None:
    pkg = FRONTEND / "package.json"
    if not pkg.exists():
        return
    data = json.loads(pkg.read_text())
    deps = set(data.get("dependencies", {})) | set(data.get("devDependencies", {}))
    assert not (deps & FORBIDDEN_PACKAGES)
    lock = FRONTEND / "package-lock.json"
    if lock.exists():
        installed = {
            p.split("node_modules/")[-1] for p in json.loads(lock.read_text()).get("packages", {})
        }
        assert not (installed & FORBIDDEN_PACKAGES)


def test_no_signing_sending_or_key_handling_in_code() -> None:
    pattern = re.compile("|".join(FORBIDDEN_CODE))
    offenders = []
    for path in _code_files():
        for number, line in enumerate(path.read_text(errors="ignore").splitlines(), 1):
            if pattern.search(line):
                offenders.append(f"{path.relative_to(ROOT)}:{number}: {line.strip()}")
    assert offenders == [], "\n".join(offenders)


def test_no_live_mode_setting() -> None:
    names = " ".join(Settings.model_fields).lower()
    for word in ("live", "mainnet", "real_money", "wallet", "private", "seed", "mode"):
        assert word not in names


def test_rpc_is_read_only() -> None:
    from chains.sources.rpc import ALLOWED_METHODS

    assert ALLOWED_METHODS == frozenset({"eth_gasPrice"})


def test_http_client_only_get_and_readonly_post() -> None:
    source = (BACKEND / "core" / "http.py").read_text()
    methods = set(re.findall(r'_request\(\s*"([A-Z]+)"', source))
    assert methods <= {"GET", "POST"}
    # POST is only used by the read-only RPC module.
    users = [
        p for p in BACKEND.rglob("*.py") if "post_json(" in p.read_text() and "tests" not in p.parts
    ]
    assert {p.name for p in users} <= {"http.py", "rpc.py"}
