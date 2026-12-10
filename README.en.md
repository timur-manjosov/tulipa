<p align="center"><img src="frontend/public/logo.svg" width="88" alt="Y NOT logo"></p>

<h1 align="center">Tulipa</h1>

<p align="center">
  <b>Y NOT AI TRADING</b> · Memecoin paper trading for Solana, Ethereum and Base<br>
  Around the clock, explainable, with a calm dashboard – and with play money only.
</p>

<p align="center">
  <a href="README.md">🇩🇪 Deutsch</a> · 🇬🇧 English
</p>

<p align="center">
  <a href="https://github.com/timur-manjosov/tulipa/actions/workflows/ci.yml"><img src="https://github.com/timur-manjosov/tulipa/actions/workflows/ci.yml/badge.svg" alt="CI"></a>
  <a href="https://github.com/timur-manjosov/tulipa/releases"><img src="https://img.shields.io/github/v/release/timur-manjosov/tulipa?label=version&color=5b5bd6" alt="Version"></a>
  <img src="https://img.shields.io/badge/mode-paper%20trading%20only-1f9d6b" alt="Paper trading only">
  <img src="https://img.shields.io/badge/API%20keys-none%20needed-1f9d6b" alt="No API keys needed">
  <img src="https://img.shields.io/badge/licence-MIT-6b7280" alt="MIT licence">
</p>

> [!WARNING]
> **Play money only. Not financial advice.**
> Tulipa trades **virtual money only**. There is no live mode, no wallet and no real purchase.
> Paper results are **more optimistic than real trading** (sniper bots, MEV, delays) and **do not prove**
> that a strategy works with real money.

<p align="center">
  <img src="docs/screenshots/cockpit-en-light.png" width="430" alt="Cockpit, light theme (simulated market data)">
  <img src="docs/screenshots/cockpit-en-dark.png" width="430" alt="Cockpit, dark theme (simulated market data)"><br>
  <sub>Cockpit light and dark – screenshots with simulated market data</sub>
</p>

## At a glance

| | |
|---|---|
| **What it does** | Finds new memecoins, checks them for scam patterns and **simulates** buys and sells with realistic fees. |
| **Real money** | Never. No live mode, no wallet, no private keys. |
| **Cost** | Tulipa is free (MIT). Only a server costs money, roughly €4–10 a month – or you use your own computer. |
| **Accounts & API keys** | None needed. All data sources are free. |
| **Installation** | One installer with a setup assistant, about 10 minutes. No programming – you copy and paste commands. |
| **Runs on** | Linux server (recommended: Ubuntu or Debian), Linux desktop, macOS, Windows (WSL2) |
| **Language & look** | German and English · light, dark or as the system |

## Contents

1. [How Tulipa works](#1-how-tulipa-works)
2. [Which way suits you?](#2-which-way-suits-you)
3. [Install on a server (recommended)](#3-install-on-a-server-recommended)
4. [Install on your own computer](#4-install-on-your-own-computer) – [macOS](#41-macos) · [Windows (WSL2)](#42-windows-with-wsl2) · [Linux](#43-linux-desktop)
5. [The first minutes](#5-the-first-minutes)
6. [The dashboard](#6-the-dashboard)
7. [Settings: capital, goal, risk](#7-settings-capital-goal-risk)
8. [Day to day: the most important commands](#8-day-to-day-the-most-important-commands)
9. [Troubleshooting](#9-troubleshooting)
10. [Frequently asked questions](#10-frequently-asked-questions)
11. [Glossary](#11-glossary)
12. [For developers and more documents](#12-for-developers-and-more-documents)

---

## 1. How Tulipa works

Tulipa is a program that runs on your server or computer. Six **agents** work together like an assembly line.
Agents here are fixed, explainable rules – **no AI language models**, and none of it costs money.

```mermaid
flowchart LR
  A[SCOUT<br>finds new tokens] --> B[FILTER<br>checks for scams]
  B --> C[ANALYST<br>rates 0–100]
  C --> D[RISK<br>checks every order]
  D --> E[EXECUTOR<br>buys virtually]
  E -.-> F[LOGGER<br>records everything]
```

| Agent | Job |
|---|---|
| **SCOUT** | Finds new memecoins on Solana, Ethereum and Base. |
| **FILTER** | Checks safety (honeypot, taxes, liquidity, owner rights …) and excludes risky tokens. |
| **ANALYST** | Rates tokens with a score from 0 to 100. A high score alone never triggers a buy. |
| **RISK** | Checks every trade against fixed rules. **Nobody can bypass it.** |
| **EXECUTOR** | Executes **virtual** trades only – with realistic fees, slippage and spread. |
| **LOGGER** | Records everything and shows it live in the dashboard. |

**Good to know**

- Every decision is shown in the dashboard **with a reason**: why it bought, why it rejected.
- The bot **never changes its strategy by itself**. Improvements are only proposals that you approve with a click.
- You set start capital, goal, risk profile, chains and test duration yourself. Defaults: €100 play money,
  goal €1,000 in 30 days, "standard" profile, all three chains, 30-day test phase.
- After the test phase you get an **honest final report**. The bot then keeps running – still with play money only.

## 2. Which way suits you?

The bot only works while the computer is running. The 30-day test phase is meant for a **server**.

| | 🖥️ **Server** (recommended) | 💻 **Your own computer** |
|---|---|---|
| Runs | around the clock | only while the computer is on and awake |
| You need | a rented Linux server (Ubuntu or Debian) | Docker Desktop (macOS, Windows) or Docker (Linux) |
| Cost | roughly €4–10 a month for the server | none |
| Dashboard | in the browser, from anywhere – optionally with your own domain and HTTPS | only on this computer: http://127.0.0.1:8000 |
| Guide | [section 3](#3-install-on-a-server-recommended) | [section 4](#4-install-on-your-own-computer) |

<details>
<summary><b>Tested platforms (honestly)</b></summary>

| Platform | Mode | Status |
|---|---|---|
| Ubuntu 24.04 LTS / Debian 12 or 13 (x86-64) | server | **recommended.** The installer's server path is checked with `bash -n` and ShellCheck, but not re-tested on a real rented server. |
| Linux desktop (x86-64) | local | **tested:** installation, status, backup, restore, update and automatic rollback run automatically in CI on Ubuntu with Docker. |
| Windows 10/11 with WSL2 + Docker Desktop | local | **not checked.** WSL detection and opening the browser are built in. |
| macOS (Apple silicon / Intel) + Docker Desktop | local | **not checked.** The scripts are written for the macOS bash 3.2. |
| ARM64 (e.g. Raspberry Pi 4/5 with a 64-bit OS) | server/local | **not checked.** An ARM64 program is built as well. |
| Newer Ubuntu versions (e.g. 26.04 LTS) | server | **not checked.** Should work as long as Docker supports the version. |
</details>

> [!TIP]
> **How to read this guide:** grey boxes are commands. Click the copy icon at the top right of the box, paste the
> command into the terminal and press **Enter**. Wait until the command has finished, then run the next one.
> **Pasting in the terminal:** Windows = right-click · macOS = Cmd + V · Linux = Ctrl + Shift + V.

## 3. Install on a server (recommended)

### Step 1 – Rent a server

Rent a Linux server from a provider of your choice (often called "VPS" or "cloud server"):

| | Recommendation |
|---|---|
| Operating system | **Ubuntu 24.04 LTS** (or Debian 12/13) |
| Size | at least **2 GB RAM, 1 CPU core, 20 GB storage** |
| Access | login as `root` with a password or an SSH key |

You then get an **IP address** (e.g. `203.0.113.10`), a user name (usually `root`) and a password.

> [!IMPORTANT]
> Many providers have their own **firewall** in the customer area. These ports must be open there:
> **22** (SSH, to connect), **80** and **443** (dashboard).

### Step 2 – Connect to the server

SSH is a secure remote control for your server. Open a terminal:

- **Windows:** Start menu → "Terminal" (or "PowerShell")
- **macOS:** Applications → Utilities → "Terminal"
- **Linux:** Ctrl + Alt + T

Type this command and replace the IP address with yours:

```bash
ssh root@203.0.113.10
```

The first time, SSH asks whether you trust the server: type `yes`, Enter. Then enter the password –
**no characters appear** while typing, that is normal.

✅ **It worked if** you see a line like `root@my-server:~#`. From now on all commands run on the server.

### Step 3 – Update the server

```bash
apt-get update && apt-get upgrade -y
```

This brings the system up to date and takes 1–5 minutes. If a blue window with a question appears, just press
**Enter** – that keeps the suggested answer.

> [!NOTE]
> If your line ends with `$` instead of `#`, you are not logged in as `root`. Then put `sudo ` in front of every
> command in steps 3 and 4 that starts with `apt-get` or `./install.sh` – for example `sudo apt-get update`.

### Step 4 – Download and install Tulipa

Run the three commands one after another:

```bash
apt-get install -y git
```

```bash
git clone https://github.com/timur-manjosov/tulipa.git && cd tulipa
```

```bash
./install.sh
```

If Docker is missing, the installer installs it automatically from the official Docker repository (1–3 minutes).
Before that it checks memory, disk space, ports, name resolution and every data source – and stops with an
explanation **before** changing anything if there is a real obstacle.

### Step 5 – Answer the assistant's questions

| Question | What you enter |
|---|---|
| Language | `1` for German, `2` for English |
| Dashboard password | at least 10 characters, twice. Invisible while typing. **Remember it.** |
| Domain | Just **Enter** if you have none. With a domain see [below](#your-own-domain-and-https-optional). |
| Start capital, goal, risk, chains, test duration | **Enter** keeps the default each time. Everything can be changed later. |

### Step 6 – Open the dashboard

At the end you see in large green letters:

```
==================================================================
  DONE! Your dashboard is available at:

      http://203.0.113.10

==================================================================
```

Open the address in your browser – on your computer or your phone – and log in with your password.
Before that the **self-test** shows: "bot is running and healthy", "API answers", "login page is served".
If one item fails, it says "DONE – but with problems" with the next step.

🎉 **Done.** You can close the terminal – the bot keeps running on the server.

### Your own domain and HTTPS (optional)

Without a domain the connection is unencrypted (`http://`). That works, but a domain with HTTPS protects your
password much better. A domain costs roughly €1–15 a year.

<details>
<summary><b>How to set up the domain</b></summary>

1. Log in at the provider where you bought the domain.
2. Open the **DNS** section (sometimes "DNS settings" or "name server records").
3. Create a new record:
   - **Type:** `A`
   - **Name / host:** e.g. `trading` (for `trading.myname.com`) or `@` (for `myname.com`)
   - **Value / target:** your server's IP address
4. Save. It can take a few minutes up to a few hours until the record is known everywhere.
5. Enter the domain in the assistant – or later on the server:
   ```bash
   cd ~/tulipa && ./tulipa setup
   ```
   Tulipa then gets the HTTPS certificate **automatically and for free**.
</details>

## 4. Install on your own computer

In local mode Tulipa needs **no administrator rights**, no firewall change and no HTTPS. The dashboard is only
reachable on this computer: **http://127.0.0.1:8000**. The bot only runs while the computer is on and awake and
Docker is running.

### 4.1 macOS

1. Install **Docker Desktop for Mac** from [docker.com](https://www.docker.com/products/docker-desktop/)
   (pick Apple silicon or Intel) and start it once. Wait until the whale in the menu bar stops moving.
2. Open **Terminal**: Applications → Utilities → Terminal.
3. Check git (if it is missing, macOS offers to install it – confirm, then run the command again):
   ```bash
   git --version
   ```
4. Download Tulipa:
   ```bash
   git clone https://github.com/timur-manjosov/tulipa.git && cd tulipa
   ```
5. Install:
   ```bash
   ./install.sh --local
   ```
6. Open the dashboard:
   ```bash
   ./tulipa open
   ```

### 4.2 Windows with WSL2

WSL2 is a Linux built into Windows. Tulipa runs inside it.

1. Install **Docker Desktop for Windows** from [docker.com](https://www.docker.com/products/docker-desktop/).
   During setup choose **"Use WSL 2"**.
2. Open **PowerShell as administrator** (right-click Start → "Terminal (Admin)" or "Windows PowerShell (Admin)") and install Ubuntu:
   ```powershell
   wsl --install -d Ubuntu
   ```
   Then restart the computer. When you first open **Ubuntu** (Start menu), you create a user name and a password.
3. In Docker Desktop: **Settings → Resources → WSL integration** → switch on **Ubuntu** → *Apply & restart*.
4. In the **Ubuntu** app (not in PowerShell), run one after another:
   ```bash
   sudo apt-get update && sudo apt-get install -y git
   ```
   ```bash
   cd ~ && git clone https://github.com/timur-manjosov/tulipa.git && cd tulipa
   ```
   ```bash
   ./install.sh --local
   ```
5. Open the dashboard in the normal Windows browser: **http://127.0.0.1:8000** (or `./tulipa open`).

> [!NOTE]
> Stay in the Linux folder (`~`). Do **not** install under `/mnt/c/…` – that is much slower.

### 4.3 Linux desktop

1. Install **Docker Engine** with the Compose plugin following the official guide:
   [docs.docker.com/engine/install](https://docs.docker.com/engine/install/) (or Docker Desktop for Linux).
2. Add yourself to the `docker` group, then **log out and back in**:
   ```bash
   sudo usermod -aG docker $USER
   ```
3. Install git (Ubuntu/Debian):
   ```bash
   sudo apt-get install -y git
   ```
4. Download and install Tulipa:
   ```bash
   git clone https://github.com/timur-manjosov/tulipa.git && cd tulipa
   ```
   ```bash
   ./install.sh --local
   ```
5. Open the dashboard:
   ```bash
   ./tulipa open
   ```

<details>
<summary><b>Installer options for advanced users</b></summary>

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
| `--risk vorsichtig\|standard\|mutig` | risk profile: cautious, standard, bold (also `cautious\|default\|bold`; default: standard) |
| `--chains solana,base` | which chains are watched (default: all three) |
| `--test-days 30` | test duration until the final report (default 30) |
| `--accept-warnings` | confirm severe assessment notices (■) without asking |

Without options the installer asks briefly (Enter = default); with `--yes` the defaults apply.
Invalid values (e.g. `--capital abc`) stop **before** anything is changed. The installer never changes an existing
profile – use `./tulipa config` for that.
Example: `./install.sh --local --yes --generate-password --capital 500 --goal 50 --risk cautious`
</details>

## 5. The first minutes

Right after the start **not much happens yet** – that is intended.

| Time after start | What you see | Meaning |
|---|---|---|
| 0–5 minutes | **blue "warming up"** light (TUL-108) with a checklist | The bot loads the exchange rate and first market data. This is over after 5 minutes at most. |
| first minutes | small grey or yellow chips on single sources | A source briefly does not answer. The bot retries automatically. |
| after a few minutes | "found" and "checked" appear in the **funnel** | In a simulation the first token reached the watchlist after 1–5 minutes (simulated, not measured). |
| first hours | **no trades yet** | Most new memecoins fail the safety checks, or the costs would be too high. |
| any time | yellow "server internet connection disrupted" (TUL-107) | Several sources gone at once – usually the computer's internet. `./tulipa doctor` |

Why so few trades? With positions of about €2, network fees – especially on **Ethereum** – make almost every trade
unprofitable. The bot recalculates every signal with the **current** gas price and rejects such trades. The
**Agents** page shows the reason for every token. Empty fields show "–"; example values are never shown.

In the terminal you can see the state at any time with `./tulipa status`:

```
Y NOT AI TRADING  ·  Paper trading only (play money)
● Light: Blue – Warming up – 2 of 4 steps done.
  Up for 0 min

💶 Free: 100.00 €  ·  invested: 0.00 €  ·  closed trades: 0  ·  test phase day 1

Funnel (last hour)
  found 0 → checked 0 → watched 0 → bought 0   (0.0 checks/h)
```

## 6. The dashboard

Navigation has three groups: **Overview** (Cockpit, Trading, Chains), **My run** (Goal, Report, Proposals, Settings)
and **System** (Agents, Safety, Live logs) – plus Help & glossary. On a phone, Cockpit, Trading, Goal and Safety sit
at the bottom; everything else is behind **"More"**.

| Page | What you see there |
|---|---|
| **Cockpit** | Traffic light with one sentence why · capital and equity curve · **funnel** found → checked → watched → blocked → bought · open positions · activity · data sources. Second level **Key figures**: P&L today and in total, win rate, test phase progress. |
| **Trading** | Open positions as cards; closed trades as a table with an all/wins/losses filter and a detail view. |
| **Chains** | Solana, Ethereum and Base compared: movement, liquidity, fees. |
| **Goal** | Your goal – soberly calculated, with the return it needs. |
| **Report** | Interim status and, after the test phase, the final report to download or print. |
| **Proposals** | Improvements for the strategies. Nothing changes without your click on "Approve". |
| **Settings** | Test run, risk profile with assessment, appearance, language, optional keys, password. |
| **Agents** | What each agent is doing and which tokens were found, accepted or rejected – **with a reason**. |
| **Safety** | State, big **emergency stop button**, daily loss and daily budget, current warnings. |
| **Live logs** | Everything that happens, live – with filter and pause. |

<p align="center">
  <img src="docs/screenshots/agents.png" width="600" alt="Agents page, dark theme (simulated market data)">
  <img src="docs/screenshots/mobile-cockpit.png" width="200" alt="Cockpit on a phone (simulated market data)"><br>
  <sub>Agents (dark) and the cockpit on a phone – screenshots with simulated market data (German interface)</sub>
</p>

**Appearance:** the default is **System** – the dashboard follows your device's setting. Switch it at the top right
(on a phone under "More") or under **Settings → Appearance**. Both themes meet the contrast rules (WCAG 2.2 AA),
meaning is never carried by colour alone, and with "reduce motion" there are no animations. The report always prints light.

### Safety rules and emergency stop

Nobody can bypass these rules, not even an agent. The numbers are those of the "standard" profile and are
[adjustable](#7-settings-capital-goal-risk).

- at most **0.25 %** planned loss per trade and **2 %** of capital per position
- **1 % daily loss** → no new trades until midnight (Berlin time). *This is a stop threshold, not a guarantee –
  slippage and price gaps can make the loss slightly larger.*
- mandatory stop-loss, never adding to losers, at least **2 : 1** reward to risk **after** all costs
- no trade on stale, incomplete or conflicting data, unclear fees or a missing exchange rate

<p align="center"><img src="docs/screenshots/safety.png" width="700" alt="Safety page with emergency stop button (simulated market data)"><br><sub>Safety page – screenshot with simulated market data (German interface)</sub></p>

**Emergency stop:** the big red button on the **Safety** page immediately stops all new trades – one click and one
confirmation. It is released **only by hand**, also with confirmation. Open positions are still monitored and
protected by their stop-loss. In the terminal: `./tulipa killswitch on` or `./tulipa killswitch off`.

## 7. Settings: capital, goal, risk

You change everything in the dashboard under **Settings** or in the terminal with `./tulipa config`.

| Setting | Default | Takes effect |
|---|---|---|
| Start capital (play money) | €100 | only with a **new test run**: `./tulipa newrun --capital 500` |
| Net profit goal and period | €1,000 in 30 days | right away (0 = no goal) |
| Test duration | 30 days | right away |
| Risk profile | "standard" | right away |
| Chains | Solana, Ethereum, Base | after a restart (happens automatically) |

**The three risk profiles at €100 start capital** (calculated, not measured):

| | Cautious | Standard | Bold |
|---|---|---|---|
| Risk per trade / position size | 0.1 % / 1 % | 0.25 % / 2 % | 0.5 % / 5 % |
| largest position | ≈ €0.97 | €2.00 | ≈ €4.85 |
| loss when the stop triggers | ≈ €0.10 | ≈ €0.23 | ≈ €0.50 |
| daily limit | €0.50 | €1.00 | €3.00 |
| open positions | 3 | 5 | 8 |
| tradable from ≈ | €51.50 | €25 | €10.30 |

**The assessment** recalculates on every change whether your values fit together – and **forbids nothing**:
✓ fits · ℹ note · ▲ warning · ■ severe notice (must be confirmed once).
Example: €100 should become €1,100 in 30 days. At 5 trades a day Tulipa would need a win rate of **203 %** –
impossible. More realistic would be e.g. +€20 (≈ 39 % wins). Formulas, limits and more examples:
[docs/CONFIGURATION.md](docs/CONFIGURATION.md).

## 8. Day to day: the most important commands

Connect to the server (`ssh root@YOUR-IP`) or open a terminal on your computer, then go to the Tulipa folder:

```bash
cd ~/tulipa
```

Easiest: just type `./tulipa` – a **numbered menu** with all actions appears.

| I want to … | Command |
|---|---|
| see how it is going | `./tulipa status` |
| watch live in the terminal (quit with `q`) | `./tulipa watch` |
| open the dashboard | `./tulipa open` |
| check that everything is fine | `./tulipa doctor` |
| **update to the newest version** | `./tulipa update` |
| see the installed version | `./tulipa version` |
| make a backup now (also happens automatically every day) | `./tulipa backup` |
| restore a backup | `./tulipa restore` |
| stop / start / restart | `./tulipa stop` · `./tulipa start` · `./tulipa restart` |
| follow what happens (quit with Ctrl + C) | `./tulipa logs` |
| change the password | `./tulipa password` |
| change language or domain | `./tulipa setup` |
| change settings | `./tulipa config` (also `config show`, `config check`, `config history`) |
| start a new test run | `./tulipa newrun --capital 500` |
| **stop all new trades immediately** | `./tulipa killswitch on` |
| release the emergency stop (asks first) | `./tulipa killswitch off` |

**Updates:** `./tulipa update` first makes a backup, then loads the new version, checks for up to 90 seconds that it
starts healthy and **rolls back automatically** if there are problems. Afterwards it shows what is new.

**Where is my data?** Server: in the folder `~/tulipa/data/` (backups in `data/app/backups/`).
Own computer: in a Docker volume; `./tulipa backup` also puts a copy in `~/tulipa/backups/`.

<details>
<summary><b>Removing Tulipa</b></summary>

> [!CAUTION]
> This deletes all of Tulipa's data, including backups in the Tulipa folder. Copy what you want to keep first.

```bash
cd ~/tulipa && docker compose down --volumes
```

```bash
cd ~ && rm -rf tulipa
```

On a server as a normal user: put `sudo ` in front of both commands. Docker itself stays installed.
</details>

## 9. Troubleshooting

**Always first:**

```bash
cd ~/tulipa && ./tulipa doctor
```

The doctor checks Docker, the services, ports, domain, name resolution, every data source, database, disk space,
memory and clock. Every item gets ✅, ⚠️ or ❌ – and below it says what to do.

**The most common cases**

| Problem | Solution |
|---|---|
| The page cannot be reached | `./tulipa doctor`. If a service is not running: `./tulipa start`. Open ports **80** and **443** in your server provider's firewall. Locally: is Docker Desktop running? |
| Forgot the password | On the server or computer: `./tulipa password` |
| Domain set up, but no HTTPS | The A record does not point to the server yet. `./tulipa doctor` shows where it points. Fix it, wait, `./tulipa restart`. |
| No trades for hours | Normal with memecoins. The **Agents** page shows why tokens were rejected; the **Safety** page whether a lock is active. |
| Update failed | `git status` shows files changed by hand; `git checkout -- .` resets them (data and `.env` stay). Then `./tulipa update` again. |
| Disk almost full | `docker system prune` (asks first) and delete old backups in `~/tulipa/data/app/backups`. |

<details>
<summary><b>All message codes (TUL-…) at a glance</b></summary>

The codes are the same everywhere: in the dashboard, in the logs and here. Detailed explanations: [docs/TROUBLESHOOTING.md](docs/TROUBLESHOOTING.md#english).

| Code | Message | What to do? |
|---|---|---|
| TUL-101 | Data source unreachable | Usually fixes itself within minutes. If it persists: `./tulipa doctor`. |
| TUL-102 | Rate limit reached | Nothing – the bot waits. Optionally add a free CoinGecko demo key under Settings. |
| TUL-103 | Market data is stale | Wait. More than 30 minutes: `./tulipa doctor`. |
| TUL-104 | Conflicting data | Nothing. Happens often with very new tokens; the bot then deliberately does not trade. |
| TUL-105 | Exchange rate unavailable | Usually brief. If it lasts longer: `./tulipa doctor`. |
| TUL-106 | Fees unknown | Nothing – the bot retries automatically. |
| TUL-107 | Server internet connection disrupted | Check the computer's internet, `./tulipa doctor`; with WSL2/VPN reconnect. |
| TUL-108 | Warming up | Nothing. Normal after the start, 5 minutes at most. |
| TUL-201 | No suitable tokens found | Nothing. The **Agents** page shows the reasons. |
| TUL-301 | Emergency stop active | **Safety** page → "Release emergency stop" or `./tulipa killswitch off`. |
| TUL-302 | Daily loss limit reached | Nothing. The lock lifts at midnight (Berlin time). |
| TUL-303 | Automatic safety stop | `./tulipa doctor`, then release it on the **Safety** page. |
| TUL-304 | Data outage – trading paused | Nothing. If it lasts for hours: `./tulipa doctor`. |
| TUL-401 | Disk almost full | `docker system prune`, delete old backups, `./tulipa doctor`. |
| TUL-402 | Restart detected | Nothing – everything was restored. If restarts happen often: `./tulipa logs`. |
| TUL-403 | Database error | `./tulipa doctor`; if needed `./tulipa restore`. |
| TUL-404 | Backup failed | Check disk space, then `./tulipa backup`. |
| TUL-501 | 30-day report ready | Open the **Report** page. Nothing to fix. |
| TUL-601 | Login locked | Wait 15 minutes. Forgot the password? `./tulipa password`. |
| TUL-602 | No password set | `./tulipa password` |
| TUL-701 | Stored setting invalid | `./tulipa config show`, then save again (`./tulipa config` or dashboard). |
| TUL-702 | New test run started | Nothing. Earlier runs are listed in the report. |
| TUL-703 | Restart needed | `./tulipa restart` |
| TUL-704 | Start capital needs a new test run | `./tulipa newrun --capital 500` or Settings → "Start a new test run". |
| TUL-705 | Invalid input | Correct the value – the allowed range is shown next to the field. |
| TUL-901 | Unexpected error | If it happens often: `./tulipa logs` and `./tulipa doctor`. |
</details>

Still stuck? Open an [issue](https://github.com/timur-manjosov/tulipa/issues) and add the output of `./tulipa doctor`.

## 10. Frequently asked questions

<details>
<summary><b>Can Tulipa lose real money?</b></summary>

No. Tulipa has no live mode, no wallet and no private keys. An automated test makes sure that the code contains
no functions for signing or sending transactions.
</details>

<details>
<summary><b>Do I need programming skills?</b></summary>

No. You only copy commands, paste them and confirm with Enter. Everything else happens in the dashboard.
</details>

<details>
<summary><b>Do I need API keys or exchange accounts?</b></summary>

No. All data sources (among them DexScreener, GeckoTerminal, GoPlus, RugCheck, Honeypot.is, ECB exchange rate) are free
and work without a key. Optionally you can add a free CoinGecko demo key for higher limits.
List and limits: [docs/DATA_SOURCES.md](docs/DATA_SOURCES.md).
</details>

<details>
<summary><b>Does the bot keep running when I close the terminal?</b></summary>

Yes. Tulipa runs in the background in Docker. On a server it runs around the clock and starts again by itself after
the server reboots. On your computer it pauses while the computer sleeps or Docker is closed.
</details>

<details>
<summary><b>What happens to my data during an update?</b></summary>

It is kept. `./tulipa update` backs up the database first and rolls back automatically if there are problems.
</details>

<details>
<summary><b>Does Tulipa send data to third parties?</b></summary>

No. There is no telemetry and no advertising. Tulipa only reads from the data sources. Even the font is served
locally – no requests to Google or any other server.
</details>

## 11. Glossary

<details>
<summary><b>Terms explained in one sentence</b></summary>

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
| **Docker** | A program that runs Tulipa in a sealed "container" – so it works the same everywhere. |
| **SSH** | An encrypted connection that lets you run commands on your server. |
</details>

## 12. For developers and more documents

| Document | Contents |
|---|---|
| [docs/DEVELOPMENT.md](docs/DEVELOPMENT.md#english) | Architecture, local development, tests, measurement tools, release |
| [docs/TROUBLESHOOTING.md](docs/TROUBLESHOOTING.md#english) | All problems and message codes in detail |
| [docs/CONFIGURATION.md](docs/CONFIGURATION.md#english) | All settings, limits and the assessment formulas |
| [docs/TEST_PHASE.md](docs/TEST_PHASE.md) | How the test phase and the final report work |
| [docs/DATA_SOURCES.md](docs/DATA_SOURCES.md) | Data sources with limits and check date |
| [docs/DESIGN.md](docs/DESIGN.md) | Design system, colours, contrast, accessibility |
| [docs/PERFORMANCE.md](docs/PERFORMANCE.md) | Measurements and simulations |
| [docs/DECISIONS.md](docs/DECISIONS.md) | Architecture and product decisions |
| [docs/THIRD_PARTY.md](docs/THIRD_PARTY.md) | Libraries used and their licences |
| [CHANGELOG.md](CHANGELOG.md) | What changed in which version |

---

<p align="center"><sub>Y NOT AI TRADING · powered by Tulipa · MIT licence · <b>Paper trading only – not financial advice.</b></sub></p>
