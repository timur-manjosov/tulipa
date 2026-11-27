# Changelog

All notable changes to this project are documented here. Format: [Keep a Changelog](https://keepachangelog.com/), versioning: [SemVer](https://semver.org/).

## [1.0.0] – 2026-11-27

### Added
- Paper-trading bot for memecoins on **Solana, Ethereum and Base** – virtual money only (€100), no live mode, no wallets, no keys, no blockchain transactions.
- Six rule-based agents: SCOUT, FILTER, ANALYST, EXECUTOR, RISK MANAGER, LOGGER.
- Free, keyless data sources: DexScreener, GeckoTerminal, GoPlus Security, RugCheck, Honeypot.is, Frankfurter (ECB), public read-only RPC for gas prices.
- Chain-specific cost model: network fee + priority fee, DEX fee, spread, slippage, price impact, latency.
- Risk manager: 0.25 % max planned loss per trade, 2 % max position, 1 % daily loss threshold (resets at midnight Europe/Berlin), manual emergency stop, automatic safety stop, mandatory stop-loss, ≥ 2:1 reward:risk after costs, full state recovery after restarts.
- Two strategies (post-listing momentum, liquidity breakout) with versioning, rollback and an optimizer that only creates proposals.
- Backtest on OHLCV data with time-ordered train/validation/test split.
- Metrics, chain comparison, goal module "€1,000 net per month", 30-day test phase with automatic final report (DE/EN).
- Bilingual React dashboard (German default, English), plain-language error cards, glossary, live updates via WebSocket.
- Login with argon2 password hash, HttpOnly + SameSite=Strict cookie, CSRF protection, brute-force lock.
- Docker Compose stack (app + Caddy with automatic HTTPS), one-command installer, `./tulipa` management command with `doctor`.
- CI: ruff, mypy, pytest, ESLint, TypeScript, Vitest, frontend build, Docker build.
