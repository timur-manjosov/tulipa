# Für Entwickler / For developers

[Deutsch](#deutsch) · [English](#english)

Für die Installation als Nutzer siehe die [README](../README.md). / To install Tulipa as a user, see the [README](../README.en.md).

---

## Deutsch

### Architektur

```
Browser ──HTTPS──▶ Caddy (Reverse Proxy, Auto-HTTPS)
                     │
                     ▼
               app (FastAPI, ein Prozess, nicht-root)
               ├─ REST-API + WebSocket + gebautes React-Dashboard
               ├─ Agenten (asyncio):  SCOUT → FILTER → ANALYST → Strategie-Signal
               │                       → RISK MANAGER (versiegelte Freigabe) → EXECUTOR → Ledger
               │                       LOGGER protokolliert alles, Datenpflege, tägliche Backups
               └─ SQLite (WAL) in ./data/app
```

- **Backend** (`backend/`): Python 3.12+ (Docker/CI: 3.13), FastAPI, httpx, Pydantic v2, aiosqlite. Pakete: `agents`, `api`,
  `core`, `chains` (ein Provider pro Chain hinter `ChainDataProvider`), `database`, `trading` (Kostenmodell,
  Strategien, Ledger, Kennzahlen), `risk`, `optimization` (Backtest, Vorschläge), `goals` (Zielmodul, Bericht).
- **Nicht umgehbarer Risk Manager:** Freigaben und Fills sind per HMAC versiegelt; Executor und Ledger
  akzeptieren nur versiegelte Objekte, und das Ledger prüft die Kill-Switches zusätzlich innerhalb der
  Datenbank-Transaktion.
- **Geld** ist überall `Decimal` (in SQLite als TEXT).
- **Frontend** (`frontend/`): React 19, TypeScript strict, Vite, Tailwind CSS 4, Recharts, eigene i18n (DE/EN).
  Design-Tokens in `frontend/src/design/tokens.css` (hell/dunkel, siehe [docs/DESIGN.md](DESIGN.md));
  Schrift Google Sans (OFL) wird lokal ausgeliefert – keine Anfragen an Google oder andere Server.

### Lokale Entwicklung

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -r backend/requirements-dev.txt
cd backend && TULIPA_DATA_DIR=../data/dev uvicorn api.main:create_app --factory --reload
# zweites Terminal
cd frontend && npm ci && npm run dev     # http://localhost:5173 (Proxy auf :8000)
# Passwort für die lokale Instanz setzen
cd backend && TULIPA_DATA_DIR=../data/dev python -m core.cli set-password
```

### Tests

```bash
cd backend && ruff check . && mypy . && pytest -q        # externe APIs sind gemockt, kein Internet nötig
cd frontend && npm run lint && npm run typecheck && npm test && npm run build
docker build -t tulipa-app .
```

### Messwerkzeuge (`backend/bench/`, nicht im Docker-Image)

```bash
cd backend
python -m bench.pipeline              # Pipeline-Simulation: 2 h virtuelle Zeit, 5 Szenarien × 3 Seeds
python -m bench.pipeline --scenario normal --seeds 1 --hours 1
python -m bench.inprocess             # Python/SQLite-Kosten von watch_cycle und FILTER (echte Zeit)
python -m bench.frontend              # Bundle-Größen aus frontend/dist (vorher npm run build)
python -m bench.screenshots --qa      # Bildschirmfotos + Prüfung (Layout-Shift, Zoom 200 %, Ziele ≥ 44 px, Fokus) – braucht Chromium/Playwright
TULIPA_DATA_DIR=/tmp/demo python -m core.cli set-password   # einmalig
TULIPA_DATA_DIR=/tmp/demo python -m bench.demo 8010   # echte App + simulierter Markt, http://127.0.0.1:8010
```

`tests/test_regression.py` führt die Pipeline-Simulation mit festem Seed in virtueller Zeit aus und
prüft feste Schwellen (Szenario „busy“: ≥ 2,5× Prüfungen/h gegenüber v1.0.0, Limits, keine Schleifen-Stillstände).
`tests/test_migration_v1.py` migriert eine echte v1.0.0-Datenbank und startet die App darauf.
Bildschirmfotos entstehen mit `bench.demo` und tragen das Etikett „Simulierte Marktdaten“.

Die Simulation nutzt den echten Orchestrator, echte Rate-Limiter und eine echte SQLite-Datei gegen
Mock-APIs (`bench/world.py`) in virtueller Zeit. Ergebnisse und Annahmen: [docs/PERFORMANCE.md](PERFORMANCE.md).

Pflichtfälle u. a.: kein Trade nach 1 % Tagesverlust; Kill-Switch ohne Login nicht aufhebbar; statischer
Test gegen Signier-/Transaktionsfunktionen und Wallet-Bibliotheken; veraltete Daten verhindern Trades;
Neustart stellt den Zustand exakt wieder her; Tageslimit-Reset um Mitternacht Europe/Berlin (Not-Aus nicht).

### Release (für Maintainer)

1. Version an fünf Stellen setzen: `VERSION`, `frontend/package.json` (und beide Einträge in
   `frontend/package-lock.json`), `backend/tests/test_version.py`, `.env.example` (`TULIPA_IMAGE_TAG`).
2. `CHANGELOG.md` ergänzen, Pull Request gegen `main`, CI grün, mergen.
3. **Direkt danach** das Release anlegen – erst der Tag `vX.Y.Z` baut die Programm-Abbilder
   `ghcr.io/timur-manjosov/tulipa:X.Y.Z`, `:X.Y` und `:latest` (Workflow `release.yml`, amd64 + arm64):
   ```bash
   gh release create vX.Y.Z --repo timur-manjosov/tulipa --target main --title "Tulipa X.Y.Z" --notes "Siehe CHANGELOG.md, Abschnitt [X.Y.Z]."
   ```
4. Warten, bis der Workflow „Release“ grün ist. Nutzer bekommen die Version mit `./tulipa update`
   (holt `main` per `git pull` und lädt das Abbild mit dem Tag aus `VERSION`).

Warum sofort? Solange es das Abbild `X.Y.Z` noch nicht gibt, baut `./tulipa update` das Programm
lokal – das funktioniert, dauert auf kleinen Servern aber mehrere Minuten.

### Weitere Dokumente

- [docs/DATA_SOURCES.md](DATA_SOURCES.md) – alle Datenquellen mit Limits und Prüfdatum
- [docs/DECISIONS.md](DECISIONS.md) – Architektur- und Produktentscheidungen
- [docs/TEST_PHASE.md](TEST_PHASE.md) – Ablauf der 30-Tage-Testphase und des Berichts
- [CHANGELOG.md](../CHANGELOG.md)

---

## English

### Architecture

```
Browser ──HTTPS──▶ Caddy (reverse proxy, automatic HTTPS)
                     │
                     ▼
               app (FastAPI, one process, non-root)
               ├─ REST API + WebSocket + built React dashboard
               ├─ agents (asyncio):  SCOUT → FILTER → ANALYST → strategy signal
               │                      → RISK MANAGER (sealed approval) → EXECUTOR → ledger
               │                      LOGGER records everything, housekeeping, daily backups
               └─ SQLite (WAL) in ./data/app
```

- **Backend** (`backend/`): Python 3.12+ (Docker/CI: 3.13), FastAPI, httpx, Pydantic v2, aiosqlite. Packages: `agents`, `api`,
  `core`, `chains` (one provider per chain behind `ChainDataProvider`), `database`, `trading` (cost model,
  strategies, ledger, metrics), `risk`, `optimization` (backtest, proposals), `goals` (goal module, report).
- **Non-bypassable risk manager:** approvals and fills are sealed with an HMAC; executor and ledger only
  accept sealed objects, and the ledger re-checks the kill switches inside the database transaction.
- **Money** is `Decimal` everywhere (stored as TEXT in SQLite).
- **Frontend** (`frontend/`): React 19, strict TypeScript, Vite, Tailwind CSS 4, Recharts, own i18n (DE/EN).
  Design tokens in `frontend/src/design/tokens.css` (light/dark, see [docs/DESIGN.md](DESIGN.md));
  the Google Sans font (OFL) is self-hosted – no requests to Google or any other server.

### Local development

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -r backend/requirements-dev.txt
cd backend && TULIPA_DATA_DIR=../data/dev uvicorn api.main:create_app --factory --reload
# second terminal
cd frontend && npm ci && npm run dev     # http://localhost:5173 (proxies to :8000)
# set a password for the local instance
cd backend && TULIPA_DATA_DIR=../data/dev python -m core.cli set-password
```

### Tests

```bash
cd backend && ruff check . && mypy . && pytest -q        # external APIs are mocked, no internet needed
cd frontend && npm run lint && npm run typecheck && npm test && npm run build
docker build -t tulipa-app .
```

### Measurement tools (`backend/bench/`, not in the Docker image)

```bash
cd backend
python -m bench.pipeline              # pipeline simulation: 2 h virtual time, 5 scenarios × 3 seeds
python -m bench.pipeline --scenario normal --seeds 1 --hours 1
python -m bench.inprocess             # Python/SQLite cost of watch_cycle and FILTER (real time)
python -m bench.frontend              # bundle sizes from frontend/dist (run npm run build first)
python -m bench.screenshots --qa      # screenshots + checks (layout shift, 200 % zoom, targets ≥ 44 px, focus) – needs Chromium/Playwright
TULIPA_DATA_DIR=/tmp/demo python -m core.cli set-password   # once
TULIPA_DATA_DIR=/tmp/demo python -m bench.demo 8010   # real app + simulated market, http://127.0.0.1:8010
```

`tests/test_regression.py` runs the pipeline simulation with a fixed seed in virtual time and checks
fixed thresholds (scenario “busy”: ≥ 2.5× checks/h compared with v1.0.0, limits, no loop stalls).
`tests/test_migration_v1.py` migrates a real v1.0.0 database and starts the app on it.
Screenshots are made with `bench.demo` and carry the label "simulated market data".

The simulation runs the real orchestrator, real rate limiters and a real SQLite file against mock
APIs (`bench/world.py`) in virtual time. Results and assumptions: [docs/PERFORMANCE.md](PERFORMANCE.md).

Mandatory cases include: no trade after 1 % daily loss; kill switch cannot be released without login;
static test against signing/transaction functions and wallet libraries; stale data prevents trades;
a restart restores the state exactly; daily limit resets at midnight Europe/Berlin (the emergency stop does not).

### Release (for maintainers)

1. Set the version in five places: `VERSION`, `frontend/package.json` (and both entries in
   `frontend/package-lock.json`), `backend/tests/test_version.py`, `.env.example` (`TULIPA_IMAGE_TAG`).
2. Update `CHANGELOG.md`, open a pull request against `main`, wait for green CI, merge.
3. **Right after that** create the release – only the tag `vX.Y.Z` builds the images
   `ghcr.io/timur-manjosov/tulipa:X.Y.Z`, `:X.Y` and `:latest` (workflow `release.yml`, amd64 + arm64):
   ```bash
   gh release create vX.Y.Z --repo timur-manjosov/tulipa --target main --title "Tulipa X.Y.Z" --notes "See CHANGELOG.md, section [X.Y.Z]."
   ```
4. Wait until the "Release" workflow is green. Users get the version with `./tulipa update`
   (it runs `git pull` on `main` and pulls the image with the tag from `VERSION`).

Why right away? As long as the image `X.Y.Z` does not exist, `./tulipa update` builds the program
locally – that works, but takes several minutes on small servers.

### More documents

- [docs/DATA_SOURCES.md](DATA_SOURCES.md) – all data sources with limits and check date
- [docs/DECISIONS.md](DECISIONS.md) – architecture and product decisions
- [docs/TEST_PHASE.md](TEST_PHASE.md) – how the 30-day test phase and report work
- [CHANGELOG.md](../CHANGELOG.md)
