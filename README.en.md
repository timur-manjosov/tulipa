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
> Tulipa trades exclusively with **virtual money** (default €100, adjustable). There is no live mode, no wallet and no
> real purchases. Paper results are **more optimistic than real trading** (sniper bots, MEV, delays)
> and **do not prove** that a strategy works with real money.

## Contents

1. [What is this?](#1-what-is-this)
2. [Quick start in 3 steps](#2-quick-start-in-3-steps)
3. [Where should Tulipa run?](#3-where-should-tulipa-run) – [Server](#31-server-recommended-for-247) · [Linux desktop](#32-linux-desktop) · [Windows (WSL2)](#33-windows-with-wsl2) · [macOS](#34-macos)
4. [What it looks like when it worked](#4-what-it-looks-like-when-it-worked)
5. [First steps in the dashboard](#5-first-steps-in-the-dashboard) – [Settings & assessment](#settings--assessment)
6. [Everyday commands](#6-everyday-commands)
7. [Troubleshooting (FAQ)](#7-troubleshooting)
8. [Glossary](#8-glossary)
9. [For developers](#9-for-developers)

---

## 1. What is this?

Tulipa is a program that runs on your own server or computer. Around the clock it looks for new memecoins on
three blockchains (Solana, Ethereum, Base), checks them for typical scam patterns and **simulates**
buys and sells – with realistic fees, but only with play money. In the "Y NOT AI TRADING" dashboard
you can always see what the bot does, why it does it and how well (or badly) it is going.

<p align="center"><img src="docs/screenshots/cockpit-en-light.png" width="425" alt="Cockpit, light theme (simulated market data)"> <img src="docs/screenshots/cockpit-en-dark.png" width="425" alt="Cockpit, dark theme (simulated market data)"><br><sub>Cockpit light and dark – screenshots with simulated market data</sub></p>

**Good to know:**

- There are **six "agents"**. They are fixed, explainable rules – no AI language models. None of it costs money.
- **Not a single API key** is required. All data sources are free.
- The bot **never** changes its strategy by itself. Improvements are only proposals that you approve with a click.
- You set start capital, goal, risk profile, chains and test duration yourself (defaults: €100, goal €1,000 in 30 days, risk profile "standard", all three chains, 30 days). Unrealistic combinations are **calculated for you, not forbidden** – see [Settings & assessment](#settings--assessment).
- After the **test phase** (default 30 days) you automatically get an honest report. Afterwards the bot simply keeps running – still only with play money.

## 2. Quick start in 3 steps

| | Server (around the clock) | Your own computer (local) |
|---|---|---|
| **1. Prepare** | Rent a Linux server with Ubuntu 24.04 or Debian 12/13, connect via SSH ([guide](#31-server-recommended-for-247)) | Install Docker: [Linux](#32-linux-desktop) · [Windows/WSL2](#33-windows-with-wsl2) · [macOS](#34-macos) |
| **2. Install** | Copy command A (below), paste, Enter | Copy command B (below), paste, Enter |
| **3. Open** | Open the address shown in your browser, log in with your password | `./tulipa open` or open http://127.0.0.1:8000 |

**Command A – server:**

```bash
S=$([ "$(id -u)" -eq 0 ] || echo sudo); $S apt-get -o DPkg::Lock::Timeout=300 update && $S apt-get -o DPkg::Lock::Timeout=300 install -y git && git clone https://github.com/timur-manjosov/tulipa.git && cd tulipa && $S ./install.sh --lang en
```

**Command B – your own computer** (Docker must be running, no root needed):

```bash
git clone https://github.com/timur-manjosov/tulipa.git && cd tulipa && ./install.sh --local --lang en
```

Before installing, the installer checks memory, disk space, ports, name resolution and every data source
(✅/⚠️/❌ with response time) and stops with an explanation **before** installing if there is a real obstacle.
Then it downloads the ready-made program (or builds it itself if that fails), starts it and tests it.

<details>
<summary><b>Options for advanced users</b></summary>

| Option | Effect |
|---|---|
| `--local` | Local mode: no root, no firewall, no HTTPS, only `http://127.0.0.1:8000` |
| `--yes` | no questions (for scripts) |
| `--generate-password` | create a random password and show it **once** at the end |
| `--password-stdin` | read the password from standard input, e.g. `printf '%s\n' "$PW" \| ./install.sh --local --yes --password-stdin` |
| `--domain trading.example.com` | set the domain directly (server) |
| `--lang de\|en` | language |
| `--capital 500` | start capital in € (play money, default 100) |
| `--goal 50` | net profit goal in € (0 = no goal, default 1000) |
| `--goal-days 30` | period for the goal in days (default 30) |
| `--risk vorsichtig\|standard\|mutig` | risk profile: cautious, standard, bold (default standard) |
| `--chains solana,base` | which chains are watched (default: all three) |
| `--test-days 30` | test duration until the final report (default 30) |
| `--accept-warnings` | confirm severe notes (■) of the assessment without asking |

Without these options the installer asks briefly in the terminal (Enter = default); with `--yes` the defaults apply – exactly as in version 1.1. Invalid values (e.g. `--capital abc`) stop **before** anything is changed. The installer never changes an existing profile; use `./tulipa config` for that. Example: `./install.sh --local --yes --capital 500 --goal 50 --risk vorsichtig`
</details>

## 3. Where should Tulipa run?

| Platform | Mode | Status in v1.1.0 |
|---|---|---|
| Ubuntu 24.04 / Debian 12/13 server (x86-64) | server | **recommended.** Server path of the installer checked with `bash -n` and ShellCheck; **not** re-tested on a real server for v1.1.0. |
| Linux desktop (x86-64) | local | **tested:** install, status, backup, restore, update and automatic rollback, automated on Ubuntu 24.04 with Docker. |
| Windows 10/11 with WSL2 + Docker Desktop | local | **not checked.** WSL detection and browser opening are built in, but untested. |
| macOS (Apple Silicon / Intel) + Docker Desktop | local | **not checked.** Scripts are written for the macOS bash 3.2, but not tested on a Mac. |
| ARM64 server (e.g. Raspberry Pi 4/5 with 64-bit OS) | server/local | **not checked.** An ARM64 program is built as well. |

**Server or your own computer?** The bot only works while the machine is running. On a server it runs
around the clock; on your own computer it pauses when you close the lid or switch it off. The 30-day test phase
is meant for a server.

### 3.1 Server (recommended for 24/7)

| | |
|---|---|
| **A Linux server** (rented, "VPS" or "cloud server") | **Ubuntu 24.04** or **Debian 12/13**. At least **2 GB RAM, 1 CPU core, 20 GB storage**. |
| **Optional: your own domain** | e.g. `trading.myname.com`. The connection is then encrypted automatically (HTTPS). |
| **A computer with internet** | Windows, macOS or Linux – only to connect to the server. |

**Roughly how much does it cost?** A small server with 2 GB RAM costs about **€4–10 per month** at
common providers. A domain costs about **€1–15 per year**. Tulipa itself is free (MIT licence) and
needs no paid services.

**Step 1: Rent a server.** Rent a server with **Ubuntu 24.04** (or Debian 12/13). You get the
**IP address** (e.g. `203.0.113.10`), a **user name** (usually `root`) and a **password** (or you add an SSH key).

**Step 2: Connect to the server (SSH).** SSH is a secure "remote control" for the server.
On Windows open "Terminal" (or "PowerShell"), on macOS Applications → Utilities → "Terminal", on Linux a terminal (Ctrl + Alt + T). Replace the IP address with yours:

```
ssh root@203.0.113.10
```

The first time, type `yes` and press Enter. Then enter the password (you will **not see any characters** while typing – that is normal).

✅ **It worked if** you see a line like `root@my-server:~#`.

> 💡 **Copy and paste in the terminal:** Windows: right-click pastes. macOS: Cmd + V. Linux: Ctrl + Shift + V.

**Step 3: Run command A** (see [quick start](#2-quick-start-in-3-steps)). If Docker is missing, it is installed
automatically from the **official Docker source** (1–3 minutes). The wizard asks for the
**dashboard password** (at least 10 characters, invisible while typing) and a **domain** (optional – just press Enter if you have none).

<details>
<summary><b>I have a domain – how do I set it up?</b></summary>

1. Log in at the provider where you bought the domain.
2. Look for **DNS**, **DNS settings** or **name server records**.
3. Create a new record:
   - **Type:** `A`
   - **Name / host:** e.g. `trading` (for `trading.myname.com`) or `@` (for `myname.com`)
   - **Value / target / IP address:** your server's IP address
4. Save. It can take a few minutes up to a few hours until the record is known everywhere.
5. Enter the domain in the wizard (or later with `./tulipa setup`). Tulipa then gets the HTTPS
   certificate **automatically and for free**.
</details>

> ⚠️ **Without a domain** the connection is unencrypted (http). It works, but a domain + HTTPS is
> safer – especially for your password.

### 3.2 Linux desktop

1. Install Docker: either **Docker Engine** with the Compose plugin following the official guide
   ([docs.docker.com/engine/install](https://docs.docker.com/engine/install/)) or **Docker Desktop**.
2. With Docker Engine, add yourself to the `docker` group, then log out and in again:
   ```bash
   sudo usermod -aG docker $USER
   ```
3. Install `git` (e.g. `sudo apt-get install git`) and run **command B**.

### 3.3 Windows with WSL2

1. Install **Docker Desktop for Windows** and choose "WSL 2" during setup.
2. Install a Linux environment: open PowerShell, enter `wsl --install -d Ubuntu`, then restart.
3. In Docker Desktop: *Settings → Resources → WSL integration* → switch on **Ubuntu**.
4. Open the **Ubuntu** app from the start menu and run **command B** there. Important: stay in the Linux folder
   (`~`), do **not** install under `/mnt/c/…` – that is much slower.
5. Open the dashboard in your normal Windows browser at http://127.0.0.1:8000 (or `./tulipa open`).

The bot only runs while Windows is on and Docker Desktop is running.

### 3.4 macOS

1. Install **Docker Desktop for Mac** (Apple Silicon or Intel) and start it once.
2. Open Applications → Utilities → **Terminal**. If `git` is missing, macOS offers to install it on the first `git` command.
3. Run **command B**. `./tulipa open` opens the dashboard in your default browser.

The bot only runs while the Mac is awake and Docker Desktop is running.

## 4. What it looks like when it worked

At the end of the installation you see this in big green letters (English output of the installer; the same lines appeared in German in a real test run in local mode):

```
==================================================================
  DONE! Your dashboard is available at:

      http://127.0.0.1:8000

==================================================================

• Open the address in your browser and log in with your password.
• During the first minutes the light is blue (warming up) – that is normal.
• During the first hours it is normal that no trades happen yet.
• Live view in the terminal: ./tulipa watch     Help: ./tulipa doctor     Menu: ./tulipa
```

On a server it shows `https://your-domain` or `http://<IP address>`. Before that, the **final self-test**
shows: "bot is running and healthy", "API answers", "login page is served". If an item fails, it says
"DONE – but with problems" with the next step.

### What is normal during the first minutes?

| Time after start | What you see | Meaning |
|---|---|---|
| 0–5 minutes | **Blue "warming up"** light (TUL-108) with a checklist: exchange rate, data sources, first search, first market data | The bot collects start-up data. The warm-up ends after 5 minutes at the latest. |
| first minutes | Small grey/yellow chips on single sources or chains | One source briefly does not answer. For 5 minutes this only counts as a notice; the bot retries automatically. |
| after a few minutes | "found" and "checked" appear in the **funnel** | In a simulation with test data the first token reached the watchlist after **1–5 minutes** (simulated, not measured). |
| first hours | **No trades yet** | Most new memecoins fail the safety checks, or costs would be too high. This is intended. |
| any time | Yellow "server internet connection disrupted" (TUL-107) | Several sources unreachable at once – usually the computer's internet. `./tulipa doctor` |

## 5. First steps in the dashboard

Navigation has three groups – **Overview** (Cockpit, Trading, Chains), **My run** (Goal, Report, Proposals, Settings) and **System** (Agents, Safety, Live logs) – plus Help. On a phone, Cockpit, Trading, Goal and Safety sit at the bottom; everything else is behind "More".

| Page | What you see there |
|---|---|
| **Cockpit** (start page) | Traffic light with one sentence why · **funnel** found → checked → watched → blocked → bought (with waiting times and most frequent rejection reasons) · open positions with stop-loss/target bars · activity · data sources with response time and budget · equity curve (1 d / 7 d / 30 d / all). |
| **Key figures** (second level in the Cockpit) | Starting capital, current capital, P&L today and in total, metrics, equity curve, 30-day progress and the **"System status" light** (green = all good, yellow = warning, red = stopped – always with one sentence why). |
| **Goal** | Your goal (default "€1,000 net per month") – sober maths. With €100 of capital that needs **+1,000 % per month**. The module says so honestly. |
| **Chains** | Solana / Ethereum / Base compared: where the movement is, where liquidity is sufficient, where fees are lowest. |
| **Trading** | Open positions as cards, closed (paper) positions as a table with an all/wins/losses filter and a detail view – with entry, stop-loss, target, size, P&L and a link to DexScreener. |
| **Agents** | What the six agents are doing, which tokens were found, accepted or rejected – **each with a reason**. |
| **Safety** | Four zones: state, big **emergency stop button** (one click + one confirmation), daily loss and remaining daily budget, current warnings as plain-language cards. |
| **Proposals** | Improvement proposals for the strategies. Nothing changes without your click on "Approve". |
| **Report** | Interim status and – after day 30 – the final report to download. |
| **Live logs**, **Settings**, **Help & glossary** | Everything that happens · **my test run, risk profile with assessment**, language, optional keys, password · explanations of all terms. |

<p align="center"><img src="docs/screenshots/agents.png" width="860" alt="Agents page (simulated market data)"><br><sub>Screenshot with simulated market data</sub></p>

**What is normal during the first hours?** (see also [the first minutes](#what-is-normal-during-the-first-minutes))

- **No trades yet.** Most new memecoins fail the safety checks (honeypot, too little liquidity, too many tokens in few wallets …). This is intended.
- **Many signals are rejected because costs would be too high.** With positions of about €2, network fees – especially on **Ethereum** at higher gas prices – make almost every trade unprofitable. The bot recalculates every signal with the **current** gas price and correctly rejects such trades (visible on the Agents page).
- Empty fields show **"–"** or "No data yet – the bot is collecting information". Example values are never shown.

<p align="center"><img src="docs/screenshots/mobile-cockpit.png" width="300" alt="Dashboard on a phone (simulated market data)"><br><sub>Screenshot with simulated market data</sub></p>

**The safety rules** (nobody can bypass them, not even an agent; the numbers are those of the "standard" risk profile and are [adjustable](#settings--assessment)):

- max **0.25 %** planned loss per trade, max **2 %** position size
- **1 % daily loss** → no new trades until midnight (Berlin time). *The 1 % is a stop threshold, not a guarantee – slippage and price gaps can make the loss slightly larger.*
- mandatory stop-loss, never adding to losers, at least **2:1** reward:risk **after** all costs
- no trades on stale, incomplete or conflicting data, unclear fees or a missing exchange rate

### Appearance: light/dark/system

The dashboard has a light and a dark theme. The default is **System** – it follows your computer's or phone's setting. Switch it at the top right of the header (on a phone under "More") or under **Settings → Appearance**; the choice is stored only in your browser. Both themes meet the contrast rules (WCAG 2.2 AA), meaning is never carried by colour alone, and if "reduce motion" is set in your system you see no animations. The report always prints light.

### Settings & assessment

Under **Settings → My test run / Risk profile** (or in the terminal with `./tulipa config`) you decide:

| Setting | Default | Takes effect |
|---|---|---|
| Start capital | €100 | only with a **new test run** (`./tulipa newrun`) |
| Net profit goal and period | €1,000 in 30 days | right away (0 = no goal) |
| Test duration | 30 days | right away |
| Risk profile: risk per trade, position size, daily loss limit, open positions, reward-to-risk, pause after a loss | "standard" | right away |
| Chains | Solana, Ethereum, Base | after a restart (automatic when running in Docker) |

**The three risk profiles at €100 start capital** (calculated, not measured):

| | Cautious (`vorsichtig`) | Standard | Bold (`mutig`) |
|---|---|---|---|
| Risk per trade / position size | 0.1 % / 1 % | 0.25 % / 2 % | 0.5 % / 5 % |
| largest position | ≈ €0.97 | €2.00 | ≈ €4.85 |
| loss when the stop hits | ≈ €0.10 | ≈ €0.23 | ≈ €0.50 |
| daily limit | €0.50 (≈ 5 misses) | €1.00 (≈ 4.4) | €3.00 (≈ 6) |
| open positions | 3 | 5 | 8 |
| tradable from ≈ | €51.50 | €25 | €10.30 |

With less capital a position gets smaller than the fixed minimum of €0.50 – then Tulipa buys nothing. The assessment tells you beforehand.

**The assessment** checks on every change whether your values fit together and **forbids nothing**:
✓ fits · ℹ note · ▲ warning · ■ severe note (needs one explicit confirmation).
Goal example: €100 should become €1,100 (×11 in 30 days). With an assumed 5 trades per day (calculated, not measured – you can change the assumption) Tulipa would need a hit rate of **203 %** – impossible. From ≈ 36 trades per day 50 % would do. More realistic would be e.g. +€20 (≈ 39 %).

| Goal in 30 days | required hit rate at 5 trades/day | trades/day at 50 % hits | assessment |
|---|---|---|---|
| €100 → +€10 | 32.3 % | 1.4 | ✓ |
| €100 → +€20 | 38.7 % | 2.7 | ✓ |
| €100 → +€50 | 55.3 % | 6.1 | ▲ |
| €100 → +€100 | 76.7 % | 10.4 | ▲ |
| €100 → +€1,000 (default) | 203 % | 35.9 | ■ |
| €1,000 → +€100 | 32.3 % | 1.4 | ✓ |

All numbers are **calculated** from the rules (stop, target, costs, break-even ≈ 25.2 %), not a forecast. Formulas and limits: [docs/CONFIGURATION.md](docs/CONFIGURATION.md).

## 6. Everyday commands

On a server connect via SSH, on your own computer open a terminal, then change into the Tulipa folder:

```
cd ~/tulipa
```

Easiest: just type `./tulipa` – a **numbered menu** appears.

| Command | What it does |
|---|---|
| `./tulipa` | Menu with all actions |
| `./tulipa status` | Short status: light, capital, open positions, funnel, data sources (`--json` for programs) |
| `./tulipa watch` | **Live view** in the terminal, refreshes every 3 seconds (end with `q` or Ctrl + C) |
| `./tulipa open` | Open the dashboard in the browser (otherwise prints the address) |
| `./tulipa doctor` | **Checks everything** and explains problems with a solution |
| `./tulipa update` | Newest version: backup first, then update, health check (up to 90 s) and **automatic rollback** if something is wrong. Shows what's new afterwards. |
| `./tulipa version` | Installed and running version |
| `./tulipa backup` | Back up the database now (with date). This also happens automatically every day. |
| `./tulipa restore` | Restore a backup (the current state is saved first) |
| `./tulipa stop` / `./tulipa start` / `./tulipa restart` | Stop / start / restart |
| `./tulipa logs` | Follow what happens live (end with Ctrl + C) |
| `./tulipa password` | Set a new dashboard password |
| `./tulipa setup` | Change language or domain |
| `./tulipa config` | Change **settings** in the terminal (wizard); `config show`, `config set KEY=VALUE`, `config preset`, `config check`, `config history` |
| `./tulipa newrun --capital 500` | **New test run** with another start capital (automatic backup first, the old run is archived) |
| `./tulipa killswitch on` | **Emergency stop**: no new trades from now on |
| `./tulipa killswitch off` | Release the emergency stop (asks for confirmation) |

**Where is the data?** Server: in the `data/` folder next to the program (backups in `data/app/backups/`).
Local mode: in a Docker volume (`tulipa_tulipa-data`); `./tulipa backup` additionally puts a copy into `backups/` next to the program.

✅ **What it looks like when it worked** (`./tulipa status` right after the start):

```
Y NOT AI TRADING  ·  Paper trading only (play money)
● Light: Blue – Warming up – 2 of 4 steps done.
  Up for 0 min

💶 Free: 100.00 €  ·  invested: 0.00 €  ·  closed trades: 0  ·  test phase day 1

Funnel (last hour)
  found 0 → checked 0 → watched 0 → bought 0   (0.0 checks/h)
```

**Emergency stop:** in the dashboard under **Safety** there is a big red button. It is released **only by
hand** – with confirmation. Open positions are still monitored and protected by their stop-loss.

## 7. Troubleshooting

**Always first:**

```
cd ~/tulipa && ./tulipa doctor
```

The doctor checks Docker and the Compose version, the services, the running version, ports (80/443, or 8000 locally), the domain,
IPv4/IPv6, name resolution, every data source via HTTPS with response time, database, disk space, memory and clock
(and detects WSL2/macOS). Every item gets ✅, ⚠️ or ❌ – and for problems it says what to do.

<p align="center"><img src="docs/screenshots/safety.png" width="860" alt="Safety page with emergency stop (simulated market data)"><br><sub>Screenshot with simulated market data</sub></p>

The codes (`TUL-…`) are the same everywhere: in the logs, in the dashboard and here.

<details>
<summary><b>1. The page cannot be reached</b></summary>

**Cause:** the server is down, the services are stopped or a firewall blocks port 80/443.
**Solution:** run `./tulipa doctor`. If a service is not running: `./tulipa start`. Many providers have
their own "cloud firewall" in the customer area – open ports **80** and **443** (TCP) there.
**Local mode:** is Docker Desktop running? Is port 8000 used by another program? `./tulipa doctor` shows it.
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
**"The new version did not start healthy":** the update then rolls back **automatically** to the previous version –
program files and program image. Your data is kept; the backup from before the update is shown.
Please look at `./tulipa logs` and open an issue with the output of `./tulipa doctor`.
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

<details>
<summary><b>20. Settings: "Stored setting invalid" (TUL-701) / "Invalid input" (TUL-705)</b></summary>

**TUL-701:** A stored profile value was broken (e.g. changed by hand in the database). Tulipa uses the safe default value and keeps running. **Fix:** `./tulipa config show` lists the values; save them again with `./tulipa config` or in the dashboard.
**TUL-705:** A value is not a number or lies outside the technical limits (e.g. 0 open positions, more than 2 decimal places for euros). Nothing was saved. **Fix:** correct the value – the range is shown next to the field and in `./tulipa config show`.
</details>

<details>
<summary><b>21. "Start capital needs a new test run" (TUL-704) / "New test run started" (TUL-702)</b></summary>

**Why?** Balance, results and report are all calculated from the start capital. Changing it in the middle of a run would make them disagree – and Tulipa would rightly trigger a safety stop. So: **changing the start capital = a new test run.**
**Fix:** `./tulipa newrun --capital 500` or in the dashboard *Settings → Start a new test run*. A backup is made automatically first, the old run is archived (TUL-702) and listed in the report. All other rules (risk, goal, limits) can be changed at any time without a new run.
</details>

<details>
<summary><b>22. "Restart needed" (TUL-703)</b></summary>

**Cause:** A change only takes effect after a restart (e.g. the selected chains). With Docker, Tulipa restarts itself; this message only appears if that was not possible.
**Fix:** `./tulipa restart`.
</details>

## 8. Glossary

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

## 9. For developers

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
  Design tokens in `frontend/src/design/tokens.css` (light/dark, see [docs/DESIGN.md](docs/DESIGN.md));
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
