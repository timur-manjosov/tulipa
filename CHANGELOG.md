# Changelog

All notable changes to this project are documented here. Format: [Keep a Changelog](https://keepachangelog.com/), versioning: [SemVer](https://semver.org/).

## [1.1.0] – 2026-12-09

### Highlights
- **Faster pipeline:** checks run in priority order (open positions > watchlist > security checks > search) with fair waiting, a circuit breaker per source and a discovery planner – no loop stalls any more, many more checks per hour under load.
- **Cockpit:** new start page with traffic light, funnel (found → checked → watched → blocked → bought), open positions, activity feed, data sources and equity chart with ranges.
- **Calm, honest status:** blue "warm-up" for the first minutes, short hiccups no longer turn the light yellow, one clear message when the server's internet is down (TUL-107).
- **Easy setup:** ready-made image from GHCR (falls back to a local build), `./install.sh --local` for your own computer (Linux, WSL2, macOS), preflight checks, menu, safe `./tulipa update` with automatic rollback.

### Added
- `GET /api/pipeline`, `GET /api/equity?range=…`, `GET /api/sources`; version in `/api/health`.
- `./tulipa watch` (live terminal view), `./tulipa open`, `./tulipa version`, numbered menu when called without a command; `./tulipa status --json`.
- Installer: `--local`, `--yes`, `--generate-password`, `--password-stdin`, `--domain`, `--lang`; preflight for memory, disk, ports, DNS and every data source.
- ECB Data Portal as keyless fallback for the EUR/USD rate; last rate survives restarts.
- New codes TUL-107 (server internet disrupted) and TUL-108 (warm-up).
- Release workflow publishing multi-arch images (amd64/arm64) to GHCR; Dependabot.
- `VERSION` file as the single version source.

### Changed
- `./tulipa update`: backup first, pull or build, health check (≤ 90 s), automatic rollback to the previous image, shows what's new.
- `./tulipa doctor`: IPv4/IPv6, DNS time, HTTPS and response time per data source, image version, WSL/macOS detection, clock, Compose version.
- Equity chart is downsampled (≤ 600 points); drawdown still uses the full history.

### Unchanged
- Paper trading only. Strategy, risk rules, filter thresholds and ANALYST score are untouched. Rate limits stay below the documented limits.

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
