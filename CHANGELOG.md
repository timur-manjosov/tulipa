# Changelog

All notable changes to this project are documented here. Format: [Keep a Changelog](https://keepachangelog.com/), versioning: [SemVer](https://semver.org/).

## [1.3.0] – 2026-12-10

### Highlights
- **New design:** calm, airy surfaces without borders, one large number per screen, the "Aurora" gradient only as an accent (main figure, equity curve, progress, the one main action).
- **Light, dark or system:** chosen in the header, the phone "More" sheet or Settings → *Appearance*; remembered per browser, set before the first paint (no flash).
- **New navigation:** groups (Overview · My run · System · Help), collapsible sidebar, phone bottom bar with Cockpit, Trading, Goal, Safety and "More"; status chip in the header links to the safety page from every page.
- **Cockpit as the reference page:** capital as the main number with "since start"/"today", equity curve, four KPI tiles with sparklines, one-line system status with details on demand, activity with filters and grouping of repeated messages.

### Added
- Design tokens in one file (`frontend/src/design/tokens.css`, OKLCH, `light-dark()`), documented in `docs/DESIGN.md` including "how to change the look" in one line.
- Contrast check for 118 colour pairs in both themes (`npm run contrast`, part of `npm test`).
- Browser checks `python -m bench.screenshots --qa` (layout shift, 200 % zoom, 320 px reflow, target size, focus, reduced motion, landmarks, disclaimer) and screenshots `python -m bench.screenshots`.
- Detail sheet for closed trades, filters (all/wins/losses), password show/hide on login, print button and print style for the report, progress rings on Goal and Key figures.
- Tests: activity grouping, page behaviour (emergency stop, release, password toggle, trade filter and sheet), design components, navigation.

### Changed
- Font: Google Sans (variable, OFL, self-hosted, one 36 kB file) instead of Sora (three files, 44.9 kB) – see `docs/THIRD_PARTY.md`.
- All pages restyled; long lists (agent tokens, decisions) shown in pages of 20 with "Show more"; Safety in four zones (emergency stop · daily limit · sources · events).
- Emergency stop: still one click plus one confirmation (focus now directly on the confirm button); releasing it stays confirmation-required.
- "Overview" is now "Key figures", the second level of the cockpit (same route).
- First-load JavaScript 107.3 → 114.8 kB gzip, CSS 7.2 → 9.7 kB gzip – inside the budgets (`docs/PERFORMANCE.md`, v1.3.0).
- TypeScript pinned to 6.0.3 (Dependabot 7.x broke `npm ci`).
- README (German and English) rewritten for beginners: step-by-step installation for a server (recommended: Ubuntu 24.04 LTS / Debian 12–13), macOS, Windows (WSL2) and Linux; one command per box, checkpoints, a table of all message codes, FAQ and removal guide. Detailed troubleshooting moved to `docs/TROUBLESHOOTING.md`, developer notes and release steps to `docs/DEVELOPMENT.md`.
- Dependencies: FastAPI 0.166.0, Uvicorn 0.56.0, Vite 8.4.2, typescript-eslint 8.75.0, Caddy 2.11.9; `npm audit` clean.

### Unchanged (on purpose)
- Paper trading only. Backend, API contracts, security logic, data model, strategies and risk rules are unchanged; strict CSP, no external requests, no telemetry.

## [1.2.0] – 2026-12-10

### Highlights
- **Your own test run:** start capital, profit goal and period, risk profile (cautious / standard / bold or custom values), chains and test duration – set in the installer, in a terminal wizard (`./tulipa config`) or in the dashboard (Settings → *My test run*, *Risk profile*).
- **Calculated, not forbidden:** every combination is assessed mathematically (hit rate needed, break-even, minimum position, slots, daily limit, network fees, pool depth) with ✓ ℹ ▲ ■ and euro consequences. A severe note (■) only needs one explicit confirmation.
- **New test run:** a different start capital starts a new run – automatic backup, the old run is archived and listed in the report.
- **Defaults = v1.1.0:** `--yes`/Enter keep exactly the v1.1.0 behaviour (€100, €1,000 goal per month, standard rules, all chains, 30 days); texts read word for word as before.

### Added
- Profile in the database (migration 3) as the single source of truth; upgrade-safe seed from v1.1.0 databases (start capital from the ledger), change history with source.
- `core/plausibility.py` (pure, tested incl. a property test over 600 random profiles) and the codes `PLA-GOAL`, `PLA-RR`, `PLA-MINPOS`, `PLA-SLOTS`, `PLA-DAILY`, `PLA-RISK`, `PLA-FEES`, `PLA-CAPACITY`, `PLA-TESTDAYS`, `PLA-OK`.
- CLI: `./tulipa config` (wizard), `config show [--json]`, `config set KEY=VALUE`, `config preset`, `config check [--capital] [--trades-per-day]`, `config history`, `./tulipa newrun [--capital]`; exit codes 0/1/2, `--yes`, `--accept-warnings`, `NO_COLOR`, ≤ 80 columns.
- Installer: `--capital`, `--goal`, `--goal-days`, `--risk`, `--chains`, `--test-days`, `--accept-warnings`; wizard in the terminal; invalid values stop before any change; re-runs never touch an existing profile.
- API: `GET /api/profile`, `POST /api/profile/check` (stateless, throttled), `PUT /api/profile`, `POST /api/profile/newrun` (`confirm: true`) – behind login and CSRF, validated on the server.
- Dashboard: settings sections with live assessment (300 ms debounce, aria-live), preset tabs with euro amounts, history and earlier runs; header badge with the real start capital; cockpit card "Check your settings"; new glossary terms.
- Report: start profile of the run, rule changes during the run, earlier (archived) runs.
- Error codes TUL-701 … TUL-705 (catalog, README FAQ).
- `docs/CONFIGURATION.md` (German/English) with all formulas and limits.
- CI: installer smoke test (defaults, idempotent re-run, invalid values, options).

### Changed
- Goal page, goal API and report follow the profile ("€X net per month" or "in N days", calm state without a goal); the "not realistically achievable" sentence appears only when the calculation says so (■).
- `./tulipa doctor` and `./tulipa status` show the profile.
- Chain selection takes effect after an orderly restart (automatic in Docker); open positions on a deselected chain are still monitored until they close.
- Dashboard built on Node 26 LTS (Node 25 is end of life).

### Unchanged (on purpose)
- Paper trading only. Risk manager logic, strategies, cost model, filters and ANALYST are unchanged; `MIN_POSITION_EUR = 0.50`, `MAX_PRICE_IMPACT = 1 %`, `MAX_FILL_DRIFT_PCT = 3`, `min_liquidity_usd = 8000` stay fixed.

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
- Dashboard: skeletons while loading, keyboard-friendly tabs, skip link, inline SVG icons.
- `python -m bench.demo`: the real app with a simulated market (for screenshots and trying it out).
- Tests: read isolation, migration from a real v1.0.0 database, deterministic pipeline regression
  in virtual time; CI runs ShellCheck and a Docker smoke test (build, healthy, login).

### Changed
- `./tulipa update`: backup first, pull or build, health check (≤ 90 s), automatic rollback to the previous image, shows what's new.
- `./tulipa doctor`: IPv4/IPv6, DNS time, HTTPS and response time per data source, image version, WSL/macOS detection, clock, Compose version.
- Equity chart is downsampled (≤ 600 points); drawdown still uses the full history.
- Dashboard loads per page; the chart library only loads when there is a curve to draw
  (first load 103 kB instead of 226 kB JavaScript, gzip). Fonts: latin woff2 only, preloaded.
- "Live connected" is only shown while the server really sends data; hidden tabs stop polling.
- Contrast of white text on coloured buttons raised to WCAG AA.
- `.env.example` documents mode, image tag and local compose file; validated ranges for
  log retention and backups.

### Fixed
- Dashboard reads no longer see half-written data of a running transaction (second,
  read-only database connection).
- Installer: a successful source check no longer ended the script; `/etc/os-release` no longer
  overwrote the version number.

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
