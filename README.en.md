<p align="center"><img src="frontend/public/logo.svg" width="88" alt="Y NOT logo"></p>

<h1 align="center">Tulipa</h1>
<p align="center"><b>Y NOT AI TRADING</b> – a memecoin paper-trading bot for Solana, Ethereum and Base<br>with a beginner-friendly dashboard. Virtual money only.</p>

<p align="center">
  <a href="README.md">🇩🇪 Deutsch</a> · 🇬🇧 English<br><br>
  <a href="https://github.com/timur-manjosov/tulipa/actions/workflows/ci.yml"><img src="https://github.com/timur-manjosov/tulipa/actions/workflows/ci.yml/badge.svg" alt="CI"></a>
  <img src="https://img.shields.io/badge/mode-paper%20trading%20only-43d6a0" alt="Paper trading only">
  <img src="https://img.shields.io/badge/license-MIT-7a7cff" alt="MIT">
</p>

---

> [!WARNING]
> **Play money only. Not financial advice.**
> Tulipa trades exclusively with **€100 of virtual money**. There is no live mode, no wallet and no
> real purchases. Paper results are **more optimistic than real trading** (sniper bots, MEV, delays)
> and **do not prove** that a strategy works with real money.

## Contents

1. [What is this?](#1-what-is-this)
2. [What do I need?](#2-what-do-i-need)
3. [Step-by-step installation](#3-step-by-step-installation)
4. [First steps in the dashboard](#4-first-steps-in-the-dashboard)
5. [Everyday commands](#5-everyday-commands)
6. [Troubleshooting (FAQ)](#6-troubleshooting)
7. [Glossary](#7-glossary)
8. [For developers](#8-for-developers)

---

## 1. What is this?

Tulipa is a program that runs on your own server. Around the clock it looks for new memecoins on
three blockchains (Solana, Ethereum, Base), checks them for typical scam patterns and **simulates**
buys and sells – with realistic fees, but only with play money. In the "Y NOT AI TRADING" dashboard
you can always see what the bot does, why it does it and how well (or badly) it is going.

<p align="center"><img src="docs/screenshots/overview.png" width="860" alt="Dashboard overview"></p>

**Good to know:**

- There are **six "agents"**. They are fixed, explainable rules – no AI language models. None of it costs money.
- **Not a single API key** is required. All data sources are free.
- The bot **never** changes its strategy by itself. Improvements are only proposals that you approve with a click.
- After the **30-day test phase** you automatically get an honest report. Afterwards the bot simply keeps running – still only with play money.

## 2. What do I need?

| | |
|---|---|
| **A Linux server** (rented "VPS" or "cloud server") | **Ubuntu 24.04** or **Debian 12/13** recommended. At least **2 GB RAM, 1 CPU core, 20 GB disk**. |
| **Optional: your own domain** | e.g. `trading.myname.com`. The connection is then encrypted automatically (HTTPS). |
| **A computer with internet** | Windows, macOS or Linux – only to connect to the server. |

**Roughly what does it cost?** A small server with 2 GB RAM costs roughly **€4–10 per month** with
common providers. A domain costs roughly **€1–15 per year**. Tulipa itself is free (MIT licence) and
needs no paid services.

## 3. Step-by-step installation

### Step 1: Rent a server

Rent a server with **Ubuntu 24.04** (or Debian 12/13) from a provider of your choice. After ordering
you receive by e-mail or in the customer area:

- the server's **IP address** (e.g. `203.0.113.10`)
- a **user name** (usually `root`) and a **password** (or you add an SSH key)

✅ **What success looks like:** you have written down an IP address and login details.

### Step 2: Connect to the server (SSH)

SSH is a secure "remote control" for the server. Replace `203.0.113.10` with your IP address.

**Windows 10/11:** open the Start menu → type "Terminal" (or "PowerShell") → open it. Then:

```
ssh root@203.0.113.10
```

**macOS:** Applications → Utilities → open "Terminal". Then:

```
ssh root@203.0.113.10
```

**Linux:** open a terminal (usually Ctrl + Alt + T). Then:

```
ssh root@203.0.113.10
```

The first time, your computer asks whether you trust the server: type `yes` and press Enter. Then
enter the password (you will **not see any characters** while typing – that is normal) and press Enter.

✅ **What success looks like:** you see a line like `root@my-server:~#` and can type commands.

> 💡 **Copy and paste in the terminal:** Windows: right-click pastes. macOS: Cmd + V. Linux: Ctrl + Shift + V.

### Step 3: Copy and run the installation command

Copy this **one** command completely, paste it into the terminal and press Enter:

```bash
S=$([ "$(id -u)" -eq 0 ] || echo sudo); $S apt-get -o DPkg::Lock::Timeout=300 update && $S apt-get -o DPkg::Lock::Timeout=300 install -y git && git clone https://github.com/timur-manjosov/tulipa.git && cd tulipa && $S ./install.sh
```

The command downloads Tulipa and starts the setup wizard. If Docker is missing, it is installed
automatically from the **official Docker repository** (takes 1–3 minutes).

✅ **What success looks like:** you are asked for the language: `1) Deutsch  2) English`.

### Step 4: Answer the wizard

The wizard asks only two questions and explains each one:

1. **Dashboard password** – at least 10 characters, entered twice. You see nothing while typing – that is normal.
2. **Domain (optional)** – just press **Enter** if you don't have one.

<details>
<summary><b>I have a domain – how do I set it up?</b></summary>

1. Log in at the provider where you bought the domain.
2. Find the **DNS**, **DNS settings** or **name server records** section.
3. Create a new record:
   - **Type:** `A`
   - **Name / host:** e.g. `trading` (for `trading.myname.com`) or `@` (for `myname.com`)
   - **Value / target / IP address:** your server's IP address
4. Save. It can take a few minutes up to a few hours until the record is known everywhere.
5. Enter the domain in the wizard (or later with `./tulipa setup`). Tulipa then gets the HTTPS
   certificate **automatically and for free**.
</details>

The wizard then builds the program (2–6 minutes the first time) and starts it.

✅ **What success looks like:** at the end you see in big green letters:

```
==================================================================
  DONE! Your dashboard is available at:

      http://203.0.113.10
==================================================================
```

> ⚠️ **Without a domain** the connection is unencrypted (http). It works, but a domain + HTTPS is
> safer – especially for your password.

### Step 5: Open the dashboard and log in

Open the address shown in your browser (Chrome, Firefox, Safari, Edge – also on your phone). Click
**"Open dashboard"** and log in with your password.

<p align="center"><img src="docs/screenshots/start.png" width="760" alt="Start screen"></p>

✅ **What success looks like:** you see the overview with the light "System status: Green".

## 4. First steps in the dashboard

| Page | What you see there |
|---|---|
| **Overview** | Starting capital, current capital, P&L today and in total, metrics, equity curve, 30-day progress and the **"System status" light** (green = all good, yellow = warning, red = stopped – always with one sentence why). |
| **Goal** | The goal "€1,000 net per month" – sober maths. With €100 of capital **+1,000 % per month** would be needed. The module says so honestly. |
| **Chains** | Solana / Ethereum / Base compared: where the movement is, where liquidity is sufficient, where fees are lowest. |
| **Trading** | Open and closed (paper) positions with entry, stop-loss, target, size and P&L – with a link to DexScreener. |
| **Agents** | What the six agents are doing, which tokens were found, accepted or rejected – **each with a reason**. |
| **Safety** | Daily loss, remaining daily budget, big **emergency stop button**, current warnings as plain-language cards. |
| **Proposals** | Improvement proposals for the strategies. Nothing changes without your click on "Approve". |
| **Report** | Interim status and – after day 30 – the final report to download. |
| **Live logs**, **Settings**, **Help & glossary** | Everything that happens · language, optional keys, password · explanations of all terms. |

<p align="center"><img src="docs/screenshots/agents.png" width="860" alt="Agents page"></p>

**What is normal during the first hours?**

- **No trades yet.** Most new memecoins fail the safety checks (honeypot, too little liquidity, too many tokens in few wallets …). This is intended.
- **Many signals are rejected because costs would be too high.** With positions of about €2, network fees – especially on **Ethereum** at higher gas prices – make almost every trade unprofitable. The bot recalculates every signal with the **current** gas price and correctly rejects such trades (visible on the Agents page).
- Empty fields show **"–"** or "No data yet – the bot is collecting information". Example values are never shown.

<p align="center"><img src="docs/screenshots/mobile-overview.png" width="300" alt="Dashboard on a phone"></p>

**The fixed safety rules** (nobody can bypass them, not even an agent):

- max **0.25 %** planned loss per trade, max **2 %** position size
- **1 % daily loss** → no new trades until midnight (Berlin time). *The 1 % is a stop threshold, not a guarantee – slippage and price gaps can make the loss slightly larger.*
- mandatory stop-loss, never adding to losers, at least **2:1** reward:risk **after** all costs
- no trades on stale, incomplete or conflicting data, unclear fees or a missing exchange rate

## 5. Everyday commands

Connect to the server via SSH and change into the Tulipa folder:

```
cd ~/tulipa
```

| Command | What it does |
|---|---|
| `./tulipa status` | Short status: capital, open positions, locks |
| `./tulipa doctor` | **Checks everything** and explains problems with a solution |
| `./tulipa update` | Get the newest version and restart – your data is kept |
| `./tulipa backup` | Back up the database now (with date). This also happens automatically every day. |
| `./tulipa restore` | Restore a backup |
| `./tulipa stop` / `./tulipa start` | Stop / start |
| `./tulipa logs` | Follow what happens live (end with Ctrl + C) |
| `./tulipa password` | Set a new dashboard password |
| `./tulipa setup` | Change language or domain |
| `./tulipa killswitch on` | **Emergency stop**: no new trades from now on |
| `./tulipa killswitch off` | Release the emergency stop (asks first) |

Copy each command on its own, e.g.:

```
./tulipa status
```

✅ **What success looks like:**

```
💶 Free cash: €100.00 · invested: €0.00 (0 open positions)
📊 Closed trades: 0 · test phase: day 1
🛡️ Locks: none
```

**Emergency stop:** on the **Safety** page there is a big red button. It is released **only by hand** –
with confirmation. Open positions are still monitored and protected by their stop-loss.

## 6. Troubleshooting

**Always first:**

```
cd ~/tulipa && ./tulipa doctor
```

The doctor checks Docker, the services, ports 80/443, the domain, all data sources, disk space,
database and clock. Every item gets ✅, ⚠️ or ❌ – and for problems it says what to do.

<p align="center"><img src="docs/screenshots/safety.png" width="860" alt="Safety page with emergency stop"></p>

The codes (`TUL-…`) are the same everywhere: in the logs, in the dashboard and here.

<details>
<summary><b>1. The page cannot be reached</b></summary>

**Cause:** the server is down, the services are stopped or a firewall blocks port 80/443.
**Solution:** run `./tulipa doctor`. If a service is not running: `./tulipa start`. Many providers have
their own "cloud firewall" in the customer area – open ports **80** and **443** (TCP) there.
</details>

<details>
<summary><b>2. Forgot the password</b></summary>

**Solution:** connect via SSH and run `./tulipa password`. All existing logins are ended.
</details>

<details>
<summary><b>3. "Too many attempts" at login (TUL-601)</b></summary>

**Cause:** 5 wrong passwords in 15 minutes – protection against attackers.
**Solution:** wait 15 minutes. Forgot the password? `./tulipa password`.
</details>

<details>
<summary><b>4. Domain set up, but no HTTPS</b></summary>

**Cause:** the A record does not (yet) point to the server, or port 80/443 is blocked. The certificate
can only be issued once the domain points to the server.
**Solution:** `./tulipa doctor` shows where the domain points. Fix the A record, wait a few minutes,
then `./tulipa restart`. Details: `./tulipa logs caddy`.
</details>

<details>
<summary><b>5. "Data source unreachable" (TUL-101)</b></summary>

**Cause:** a free data source (e.g. DexScreener) is not answering right now.
**Is it bad?** No. Without data the bot opens no new trades (TUL-304); open positions are still monitored.
**Solution:** usually fixes itself within minutes. If it persists: `./tulipa doctor` and check the server's internet connection.
</details>

<details>
<summary><b>6. "Rate limit reached" (TUL-102)</b></summary>

**Cause:** free data sources only allow a certain number of requests per minute.
**Solution:** nothing – the bot waits automatically. Optional: add a free CoinGecko demo key under
**Settings** (it says there where to get it).
</details>

<details>
<summary><b>7. "Market data is stale" (TUL-103) or "Conflicting data" (TUL-104)</b></summary>

**Cause:** prices are too old or two sources report very different prices.
**Solution:** nothing. The bot deliberately does not trade in such cases.
</details>

<details>
<summary><b>8. Emergency stop active (TUL-301) / safety stop (TUL-303)</b></summary>

**Cause:** the emergency stop was switched on – or the bot detected an inconsistency and stopped itself.
**Solution:** emergency stop: dashboard → **Safety** → "Release emergency stop" or `./tulipa killswitch off`.
Safety stop: first `./tulipa doctor`, then release it on the **Safety** page.
</details>

<details>
<summary><b>9. Daily loss limit reached (TUL-302)</b></summary>

**Cause:** today 1 % of the day's starting capital was lost.
**Solution:** nothing. At midnight (Berlin time) the block lifts automatically.
</details>

<details>
<summary><b>10. No trades for hours (TUL-201)</b></summary>

**Cause:** no token passed all checks, or costs would be too high. This is common with memecoins – and good.
**Solution:** the **Agents** page shows for each token why it was rejected. Check on **Safety** whether a lock is active.
</details>

<details>
<summary><b>11. "Exchange rate unavailable" (TUL-105) or "Fees unknown" (TUL-106)</b></summary>

**Cause:** the euro rate (ECB) or the current gas price could not be loaded.
**Solution:** nothing – the bot retries automatically and does not trade until then.
</details>

<details>
<summary><b>12. Disk almost full (TUL-401)</b></summary>

**Solution:** remove old Docker data with `docker system prune` (asks first). Old backups are in
`~/tulipa/data/app/backups` and can be deleted. Then `./tulipa doctor`.
</details>

<details>
<summary><b>13. Update failed</b></summary>

**Cause:** no internet connection, or files in the Tulipa folder were changed by hand.
**Solution:** `git status` shows changed files. `git checkout -- .` resets them (your data in `data/`
and the `.env` are untouched). Then run `./tulipa update` again.
</details>

<details>
<summary><b>14. The bot restarted (TUL-402)</b></summary>

**Cause:** update, server reboot or crash. Capital, positions and locks were fully restored from the database.
**Solution:** nothing. If restarts happen often: `./tulipa logs`.
</details>

<details>
<summary><b>15. Database error (TUL-403) / backup failed (TUL-404)</b></summary>

**Solution:** `./tulipa doctor` (disk space!). If needed restore the last backup with `./tulipa restore`.
</details>

<details>
<summary><b>16. "Server internet connection disrupted" (TUL-107)</b></summary>

**Cause:** Several data sources are unreachable at the same time – almost always the internet connection of the server or your computer, not the sources.
**Is it bad?** No. Without data the bot opens no new trades; as soon as the connection is back it continues.
**Fix:** 1. Check that the computer has internet. 2. `./tulipa doctor` shows which sources are reachable. 3. With WSL2 or a VPN: reconnect or restart the computer.
</details>

<details>
<summary><b>17. "Warming up" (TUL-108, blue light)</b></summary>

**Cause:** The bot has just started: it loads the exchange rate, checks the data sources and looks for the first tokens.
**Is it bad?** No, this is normal and usually takes only a few minutes (at most 5; after that the bot shows a specific message if something is missing).
**Fix:** Nothing. The individual steps are shown in the cockpit.
</details>

<details>
<summary><b>18. "30-day report ready" (TUL-501) / "No password set" (TUL-602)</b></summary>

**TUL-501:** The test phase is over; the final report is ready to download under **Report**. Nothing to fix.
**TUL-602:** No dashboard password is set yet. **Fix:** run `./tulipa password`.
</details>

<details>
<summary><b>19. "Unexpected error" (TUL-901)</b></summary>

**Cause:** Part of the program ran into an error. The bot keeps running; capital and locks are not affected.
**Fix:** If it happens often: `./tulipa logs` and `./tulipa doctor`. Details are in the expandable part of the message.
</details>

## 7. Glossary

| Term | One-sentence explanation |
|---|---|
| **Paper trading** | Trading with play money: buys and sells are only simulated, real money is never moved. |
| **Slippage** | The difference between the expected price and the price at which a buy or sell is actually executed. |
| **Price impact** | How much your own buy or sell moves the price in the pool – the less liquidity, the bigger it is. |
| **Spread** | The gap between buy and sell price that you lose on every trade. |
| **Network fee / priority fee** | The blockchain's fee per transaction, and a surcharge to have it executed faster. |
| **Liquidity** | How much money is in the trading pool – more liquidity means more stable prices. |
| **Drawdown** | The largest drop of capital from a peak to the following low. |
| **Profit factor** | Sum of all profits divided by sum of all losses – above 1 means profit overall. |
| **Win rate** | Share of trades that were closed with a profit. |
| **Stop-loss / take-profit** | A fixed price at which the position is sold automatically with a limited loss or with a profit. |
| **Reward:risk ratio** | Possible profit compared to possible loss – Tulipa requires at least 2:1 after costs. |
| **Honeypot** | A scam token you can buy but never sell again. |
| **Rug pull** | The developers suddenly pull the liquidity – the token becomes practically worthless. |
| **Pump and dump** | The price is pushed up artificially so insiders can sell expensively to latecomers. |
| **Mint / freeze authority** | The right to create new tokens or to freeze other people's balances (Solana). |
| **Kill switch / emergency stop** | A switch that immediately stops all new trades. |
| **Score** | A rating 0–100 from momentum, buy pressure, volume, liquidity and volatility – a high score alone never triggers a trade. |
| **Backtest** | A strategy is tried on old price data – only a rough hint, no guarantee. |
| **MEV / sniper bots** | Other bots that jump ahead of transactions to make a profit – costs money in real trading, not in paper trading. |

## 8. For developers

<details>
<summary><b>Architecture, local development, tests, data sources, decisions</b></summary>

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

- **Backend** (`backend/`): Python 3.12+, FastAPI, httpx, Pydantic v2, aiosqlite. Packages: `agents`, `api`,
  `core`, `chains` (one provider per chain behind `ChainDataProvider`), `database`, `trading` (cost model,
  strategies, ledger, metrics), `risk`, `optimization` (backtest, proposals), `goals` (goal module, report).
- **Non-bypassable risk manager:** approvals and fills are sealed with an HMAC; executor and ledger only
  accept sealed objects, and the ledger re-checks the kill switches inside the database transaction.
- **Money** is `Decimal` everywhere (stored as TEXT in SQLite).
- **Frontend** (`frontend/`): React 19, strict TypeScript, Vite, Tailwind CSS 4, Recharts, own i18n (DE/EN).
  The Sora font is self-hosted (no Google Fonts requests).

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
```

The simulation runs the real orchestrator, real rate limiters and a real SQLite file against mock
APIs (`bench/world.py`) in virtual time. Results and assumptions: [docs/PERFORMANCE.md](docs/PERFORMANCE.md).

Mandatory cases include: no trade after 1 % daily loss; kill switch cannot be released without login;
static test against signing/transaction functions and wallet libraries; stale data prevents trades;
a restart restores the state exactly; daily limit resets at midnight Europe/Berlin (the emergency stop does not).

### More documents

- [docs/DATA_SOURCES.md](docs/DATA_SOURCES.md) – all data sources with limits and check date
- [docs/DECISIONS.md](docs/DECISIONS.md) – architecture and product decisions
- [docs/TEST_PHASE.md](docs/TEST_PHASE.md) – how the 30-day test phase and report work
- [CHANGELOG.md](CHANGELOG.md)
</details>

---

<p align="center"><sub>Y NOT AI TRADING · powered by Tulipa · MIT licence · <b>Paper trading only – not financial advice.</b></sub></p>
