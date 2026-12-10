#!/usr/bin/env bash
# =============================================================================
#  Y NOT AI TRADING (Tulipa) – Installation mit einem Befehl / one-command install
#  Paper-Trading mit virtuellem Geld. Keine Wallets, keine Keys, kein echtes Geld.
#  Paper trading with virtual money. No wallets, no keys, no real money.
#
#  Server (Ubuntu/Debian, mit Domain/HTTPS):   sudo ./install.sh
#  Eigener Rechner (Linux, WSL2, macOS):        ./install.sh --local
#  Mit Einstellungen / with settings:          ./install.sh --local --capital 500 --goal 50
#  Optionen / options: ./install.sh --help
# =============================================================================
set -euo pipefail

cd "$(dirname "$0")"
TULIPA_DIR="$(pwd)"
TULIPA_VERSION="$(tr -d '[:space:]' < VERSION 2>/dev/null || echo dev)"
APP_UID=10001
# Wait up to 5 minutes if automatic updates (unattended-upgrades) hold the apt lock.
APT=(apt-get -o DPkg::Lock::Timeout=300)

# ------------------------------------------------------------------ options
LANG_CHOICE=""
DOMAIN=""
DOMAIN_GIVEN=0
GEN_PASSWORD=0
PASSWORD_STDIN=0
ASSUME_YES=0
LOCAL=0
# Profile (v1.2.0): empty = not given. Checked and explained in the container (core/configure.py).
P_CAPITAL=""
P_GOAL=""
P_GOAL_DAYS=""
P_RISK=""
P_CHAINS=""
P_TEST_DAYS=""
ACCEPT_WARNINGS=0
ORIG_ARGS=("$@")

usage() {
  cat <<'EOF'
Y NOT AI TRADING (Tulipa) – install.sh

  sudo ./install.sh                 Server: Docker, Caddy, HTTPS with your own domain
  ./install.sh --local              Own computer (Linux desktop, WSL2, macOS):
                                    no root, no firewall, dashboard on http://127.0.0.1:8000

Options:
  --lang de|en                      language (default: ask, or "de" with --yes)
  --domain NAME                     domain for HTTPS (server only); --domain "" = none
  --generate-password               create a random dashboard password and show it once
  --password-stdin                  read the dashboard password from standard input
  --yes, -y                         no questions (needs --generate-password or --password-stdin)
  --local                           local mode (see above)
  --help                            this help

Settings (optional; without them the setup wizard asks, or the defaults are used):
  --capital EUR                     virtual start capital (default 100)
  --goal EUR                        net profit goal, 0 = none (default 1000)
  --goal-days N                     days for the goal (default 30)
  --risk vorsichtig|standard|mutig  risk profile (default standard)
  --chains LIST                     e.g. solana,base (default solana,ethereum,base)
  --test-days N                     test duration in days (default 30)
  --accept-warnings                 save even if the assessment reports a severe note (■)

Example: ./install.sh --local --capital 500 --goal 50 --risk vorsichtig
Re-running the installer never changes existing settings (use ./tulipa config).
EOF
}

while [ $# -gt 0 ]; do
  case "$1" in
    --lang) LANG_CHOICE="${2:-}"; shift 2 ;;
    --lang=*) LANG_CHOICE="${1#*=}"; shift ;;
    --domain) DOMAIN="${2:-}"; DOMAIN_GIVEN=1; shift 2 ;;
    --domain=*) DOMAIN="${1#*=}"; DOMAIN_GIVEN=1; shift ;;
    --generate-password) GEN_PASSWORD=1; shift ;;
    --password-stdin) PASSWORD_STDIN=1; shift ;;
    --yes|-y) ASSUME_YES=1; shift ;;
    --local) LOCAL=1; shift ;;
    --capital|--goal|--goal-days|--risk|--chains|--test-days)
      [ $# -ge 2 ] || { echo "$1: Wert fehlt / value missing" >&2; exit 2; }
      set -- "$1=$2" "${@:3}" ;;
    --capital=*) P_CAPITAL="${1#*=}"; shift ;;
    --goal=*) P_GOAL="${1#*=}"; shift ;;
    --goal-days=*) P_GOAL_DAYS="${1#*=}"; shift ;;
    --risk=*) P_RISK="${1#*=}"; shift ;;
    --chains=*) P_CHAINS="${1#*=}"; shift ;;
    --test-days=*) P_TEST_DAYS="${1#*=}"; shift ;;
    --accept-warnings) ACCEPT_WARNINGS=1; shift ;;
    --help|-h) usage; exit 0 ;;
    *) echo "Unbekannte Option / unknown option: $1" >&2; usage; exit 2 ;;
  esac
done
case "$LANG_CHOICE" in ""|de|en) ;; *) echo "--lang: de|en" >&2; exit 2 ;; esac
# Format check only (before anything is installed); limits and the assessment are checked
# by the program itself further down (config init --dry-run), still before the bot starts.
bad_option() { echo "$1: \"$2\" – $3" >&2; exit 2; }
money_re='^[0-9]+([.,][0-9]{1,2})?$'
days_re='^[0-9]+$'
[ -z "$P_CAPITAL" ] || [[ "$P_CAPITAL" =~ $money_re ]] || bad_option --capital "$P_CAPITAL" "Betrag wie 500 oder 250,50 / amount like 500 or 250.50"
[ -z "$P_GOAL" ] || [[ "$P_GOAL" =~ $money_re ]] || bad_option --goal "$P_GOAL" "Betrag wie 50 oder 0 / amount like 50 or 0"
[ -z "$P_GOAL_DAYS" ] || [[ "$P_GOAL_DAYS" =~ $days_re ]] || bad_option --goal-days "$P_GOAL_DAYS" "ganze Tage / whole days"
[ -z "$P_TEST_DAYS" ] || [[ "$P_TEST_DAYS" =~ $days_re ]] || bad_option --test-days "$P_TEST_DAYS" "ganze Tage / whole days"
case "$P_RISK" in ""|vorsichtig|standard|mutig|cautious|default|bold) ;; *) bad_option --risk "$P_RISK" "vorsichtig|standard|mutig" ;; esac
[ -z "$P_CHAINS" ] || [[ "$P_CHAINS" =~ ^[a-z]+(,[a-z]+)*$ ]] || bad_option --chains "$P_CHAINS" "z. B. / e.g. solana,base"
PROFILE_ARGS=()
[ -z "$P_CAPITAL" ] || PROFILE_ARGS+=(--capital "$P_CAPITAL")
[ -z "$P_GOAL" ] || PROFILE_ARGS+=(--goal "$P_GOAL")
[ -z "$P_GOAL_DAYS" ] || PROFILE_ARGS+=(--goal-days "$P_GOAL_DAYS")
[ -z "$P_RISK" ] || PROFILE_ARGS+=(--risk "$P_RISK")
[ -z "$P_CHAINS" ] || PROFILE_ARGS+=(--chains "$P_CHAINS")
[ -z "$P_TEST_DAYS" ] || PROFILE_ARGS+=(--test-days "$P_TEST_DAYS")
[ "$ACCEPT_WARNINGS" -eq 0 ] || PROFILE_ARGS+=(--accept-warnings)

# ------------------------------------------------------------------ helpers
bold() { printf '\033[1m%s\033[0m\n' "$*"; }
info() { printf '\033[36m%s\033[0m\n' "$*"; }
ok()   { printf '\033[32m✅ %s\033[0m\n' "$*"; }
warn() { printf '\033[33m⚠️  %s\033[0m\n' "$*"; }
fail() { printf '\033[31m❌ %s\033[0m\n' "$*" >&2; exit 1; }
t()    { if [ "$LANG_CHOICE" = "en" ]; then printf '%s' "$2"; else printf '%s' "$1"; fi; }
line() { printf '%s\n' "------------------------------------------------------------------"; }
have() { command -v "$1" >/dev/null 2>&1; }
# Ask only when a terminal is there and --yes was not given.
ask() {  # ask VAR "prompt" default
  local __var="$1" __prompt="$2" __default="${3:-}" __answer=""
  if [ "$ASSUME_YES" -eq 1 ] || [ ! -r /dev/tty ]; then
    __answer="$__default"
  else
    read -r -p "$__prompt" __answer </dev/tty || __answer="$__default"
    [ -n "$__answer" ] || __answer="$__default"
  fi
  printf -v "$__var" '%s' "$__answer"
}
yes_no() {  # yes_no "question" -> 0 = yes
  local a=""
  ask a "$1" "n"
  case "$a" in j|J|y|Y) return 0 ;; *) return 1 ;; esac
}
dc() { docker compose "$@"; }

trap 'echo; fail "$(t "Die Installation wurde abgebrochen. Du kannst sie einfach erneut starten." "Installation aborted. You can simply start it again.") ($0)"' ERR

# --------------------------------------------------------------- root check
if [ "$LOCAL" -eq 0 ] && [ "$(id -u)" -ne 0 ]; then
  if have sudo; then exec sudo bash "$0" ${ORIG_ARGS[@]+"${ORIG_ARGS[@]}"}; fi
  fail "Bitte als root starten / please run as root: sudo ./install.sh   (oder/or: ./install.sh --local)"
fi

# ----------------------------------------------------------- language first
if [ -z "$LANG_CHOICE" ]; then
  if [ "$ASSUME_YES" -eq 1 ] || [ ! -r /dev/tty ]; then
    LANG_CHOICE="de"
  else
    clear || true
    echo
    bold "  Y NOT AI TRADING  ·  powered by Tulipa  ·  v${TULIPA_VERSION}"
    echo
    echo "  1) Deutsch"
    echo "  2) English"
    read -r -p "  Sprache / Language [1]: " choice </dev/tty || choice=1
    LANG_CHOICE="de"; [ "${choice:-1}" = "2" ] && LANG_CHOICE="en"
  fi
fi
# Play-money amount for the welcome text: the default stays word for word as in v1.1.0.
if [ -n "$P_CAPITAL" ]; then
  CAP_DE="${P_CAPITAL/./,} €"; CAP_EN="€${P_CAPITAL/,/.}"
else
  CAP_DE="100 €"; CAP_EN="€100"
fi
echo
line
if [ "$LOCAL" -eq 1 ]; then
  t "Willkommen! Dieses Programm installiert den Paper-Trading-Bot auf DIESEM Rechner
(lokaler Modus: kein Root, keine Firewall, kein HTTPS – nur du erreichst das Dashboard).
Es wird NUR mit Spielgeld (${CAP_DE} virtuell) gehandelt. Keine Finanzberatung.
" "Welcome! This program installs the paper-trading bot on THIS computer
(local mode: no root, no firewall, no HTTPS – only you can reach the dashboard).
It ONLY trades with play money (${CAP_EN} virtual). Not financial advice.
"
else
  t "Willkommen! Dieses Programm installiert den Paper-Trading-Bot auf deinem Server.
Es wird NUR mit Spielgeld (${CAP_DE} virtuell) gehandelt. Keine Finanzberatung.
Du brauchst nichts vorzubereiten – beantworte einfach die Fragen.
" "Welcome! This program installs the paper-trading bot on your server.
It ONLY trades with play money (${CAP_EN} virtual). Not financial advice.
You don't need to prepare anything – just answer the questions.
"
fi
line

if [ "$ASSUME_YES" -eq 1 ] && [ "$GEN_PASSWORD" -eq 0 ] && [ "$PASSWORD_STDIN" -eq 0 ]; then
  fail "$(t "--yes braucht --generate-password oder --password-stdin (sonst kann ich nicht nach dem Passwort fragen)." "--yes needs --generate-password or --password-stdin (otherwise I cannot ask for the password).")"
fi
# Read the password early: standard input belongs to us only at the very start.
PW1=""
if [ "$PASSWORD_STDIN" -eq 1 ]; then
  IFS= read -r PW1 || true
  [ "${#PW1}" -ge 10 ] || fail "$(t "Das Passwort von --password-stdin ist kürzer als 10 Zeichen." "The password from --password-stdin is shorter than 10 characters.")"
fi

# ------------------------------------------------------------ platform info
OS_NAME="$(uname -s)"
IS_WSL=0
grep -qi microsoft /proc/version 2>/dev/null && IS_WSL=1
if [ "$OS_NAME" = "Linux" ] && [ -r /etc/os-release ]; then
  # shellcheck disable=SC1091
  . /etc/os-release
fi
mem_mb() {
  if [ -r /proc/meminfo ]; then awk '/MemTotal/ {print int($2/1024)}' /proc/meminfo
  elif have sysctl; then echo $(( $(sysctl -n hw.memsize 2>/dev/null || echo 0) / 1024 / 1024 ))
  else echo 0; fi
}
free_gb() { df -Pk "$TULIPA_DIR" | awk 'NR==2 {print int($4/1024/1024)}'; }
port_busy() {  # port_busy PORT [ADDRESS] -> prints the owner if busy
  local port="$1"
  if have ss; then
    ss -ltnpH "sport = :$port" 2>/dev/null | head -1 | grep -o 'users:(("[^"]*"' | cut -d'"' -f2 | head -1
    ss -ltnH "sport = :$port" 2>/dev/null | grep -q . && return 0
    return 1
  elif have lsof; then
    lsof -nP -iTCP:"$port" -sTCP:LISTEN 2>/dev/null | awk 'NR==2 {print $1}'
    lsof -nP -iTCP:"$port" -sTCP:LISTEN >/dev/null 2>&1 && return 0
    return 1
  fi
  return 1
}

# Docker is required; local mode never installs it (no root), it explains instead.
docker_help() {
  if [ "$IS_WSL" -eq 1 ]; then
    t "So bekommst du Docker unter Windows/WSL2:
  1. Docker Desktop für Windows installieren: https://docs.docker.com/desktop/
  2. In Docker Desktop: Settings → Resources → WSL integration → deine Distribution einschalten.
  3. Dieses Terminal schließen, neu öffnen und ./install.sh --local erneut starten.
" "How to get Docker on Windows/WSL2:
  1. Install Docker Desktop for Windows: https://docs.docker.com/desktop/
  2. In Docker Desktop: Settings → Resources → WSL integration → enable your distribution.
  3. Close this terminal, open it again and run ./install.sh --local again.
"
  elif [ "$OS_NAME" = "Darwin" ]; then
    t "So bekommst du Docker auf dem Mac:
  1. Docker Desktop für Mac installieren: https://docs.docker.com/desktop/
  2. Docker Desktop einmal starten (Wal-Symbol in der Menüleiste).
  3. ./install.sh --local erneut starten.
" "How to get Docker on a Mac:
  1. Install Docker Desktop for Mac: https://docs.docker.com/desktop/
  2. Start Docker Desktop once (whale icon in the menu bar).
  3. Run ./install.sh --local again.
"
  else
    t "So bekommst du Docker unter Linux:
  • Ubuntu/Debian: sudo ./install.sh (Server-Modus installiert Docker automatisch), oder
    Docker Engine nach https://docs.docker.com/engine/install/ installieren.
  • Danach deinen Benutzer zur Gruppe docker hinzufügen: sudo usermod -aG docker \$USER
    und einmal ab- und wieder anmelden.
" "How to get Docker on Linux:
  • Ubuntu/Debian: sudo ./install.sh (server mode installs Docker automatically), or
    install Docker Engine as described at https://docs.docker.com/engine/install/
  • Then add your user to the docker group: sudo usermod -aG docker \$USER
    and log out and in again.
"
  fi
}

# ----------------------------------------- Docker from the official source
install_docker() {
  info "$(t "Installiere Docker aus der offiziellen Docker-Quelle … (dauert 1–3 Minuten)" "Installing Docker from the official Docker repository … (takes 1–3 minutes)")"
  export DEBIAN_FRONTEND=noninteractive
  local arch suite
  arch="$(dpkg --print-architecture 2>/dev/null || uname -m)"
  "${APT[@]}" update -qq
  "${APT[@]}" install -y -qq ca-certificates curl >/dev/null
  install -m 0755 -d /etc/apt/keyrings
  curl -fsSL "https://download.docker.com/linux/${ID}/gpg" -o /etc/apt/keyrings/docker.asc
  chmod a+r /etc/apt/keyrings/docker.asc
  if [ "$ID" = "ubuntu" ]; then suite="${UBUNTU_CODENAME:-$VERSION_CODENAME}"; else suite="$VERSION_CODENAME"; fi
  cat > /etc/apt/sources.list.d/docker.sources <<EOF
Types: deb
URIs: https://download.docker.com/linux/${ID}
Suites: ${suite}
Components: stable
Architectures: ${arch}
Signed-By: /etc/apt/keyrings/docker.asc
EOF
  "${APT[@]}" update -qq
  "${APT[@]}" install -y -qq docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin >/dev/null
  systemctl enable --now docker >/dev/null 2>&1 || true
}

# Small servers: add a 2 GB swap file so building and running cannot run out of memory.
ensure_swap() {
  local swap_kb mem
  mem="$(mem_mb)"
  swap_kb=$(awk '/SwapTotal/ {print $2}' /proc/meminfo 2>/dev/null || echo 0)
  if [ "$mem" -ge 2048 ] || [ "${swap_kb:-0}" -gt 0 ]; then return 0; fi
  if [ -e /swapfile ]; then
    warn "$(t "/swapfile existiert bereits, ist aber nicht aktiv – wird nicht verändert." "/swapfile exists but is not active – leaving it unchanged.")"
    return 0
  fi
  if [ "$(df -Pk / | awk 'NR==2 {print int($4/1024)}')" -lt 4096 ]; then
    warn "$(t "Zu wenig Speicherplatz für eine Swap-Datei – übersprungen." "Not enough disk space for a swap file – skipped.")"
    return 0
  fi
  info "$(t "Dieser Server hat nur ${mem} MB Arbeitsspeicher und keinen Swap. Ich lege eine 2-GB-Swap-Datei an (/swapfile) – Auslagerungsspeicher auf der Festplatte, der Abstürze verhindert." "This server has only ${mem} MB of memory and no swap. Creating a 2 GB swap file (/swapfile) – overflow memory on the disk that prevents crashes.")"
  if ! fallocate -l 2G /swapfile 2>/dev/null; then
    rm -f /swapfile
    dd if=/dev/zero of=/swapfile bs=1M count=2048 status=none
  fi
  chmod 600 /swapfile
  if mkswap /swapfile >/dev/null 2>&1 && swapon /swapfile 2>/dev/null; then
    grep -qE '^/swapfile[[:space:]]' /etc/fstab || echo '/swapfile none swap sw 0 0' >> /etc/fstab
    ok "$(t "2-GB-Swap-Datei angelegt und dauerhaft eingetragen (/etc/fstab)." "2 GB swap file created and made permanent (/etc/fstab).")"
  else
    rm -f /swapfile
    warn "$(t "Swap-Datei konnte auf diesem Dateisystem nicht aktiviert werden – fahre ohne fort." "Swap file could not be enabled on this file system – continuing without.")"
  fi
}

# ------------------------------------------------------ preflight (A3)
CRITICAL=()
NOTES=()
ANY_REACHED=0
SOURCES=(
  "DexScreener|https://api.dexscreener.com/token-profiles/latest/v1"
  "GeckoTerminal|https://api.geckoterminal.com/api/v2/networks?page=1"
  "GoPlus|https://api.gopluslabs.io/api/v1/supported_chains"
  "RugCheck|https://api.rugcheck.xyz/v1/stats/new_tokens"
  "Honeypot.is|https://api.honeypot.is/v2/IsHoneypot?address=0x4ed4E862860beD51a9570b96d89aF5E1B0Efefed&chainID=8453"
  "Frankfurter (EZB/ECB)|https://api.frankfurter.dev/v1/latest?base=USD&symbols=EUR"
  "EZB/ECB Data Portal|https://data-api.ecb.europa.eu/service/data/EXR/D.USD.EUR.SP00.A?lastNObservations=1&format=csvdata"
  "GitHub Container Registry|https://ghcr.io/v2/"
)

check_sources() {
  local entry name url code secs ms mark
  if ! have curl; then
    NOTES+=("$(t "curl fehlt – Datenquellen nicht geprüft." "curl missing – data sources not checked.")")
    return 0
  fi
  printf '  %-28s %-8s %s\n' "$(t "Quelle" "Source")" "$(t "Zeit" "Time")" "$(t "Ergebnis" "Result")"
  for entry in "${SOURCES[@]}"; do
    name="${entry%%|*}"; url="${entry#*|}"
    read -r code secs < <(curl -sS -o /dev/null -m 10 -w '%{http_code} %{time_total}\n' -A "Tulipa-Installer/${TULIPA_VERSION}" "$url" 2>/dev/null || echo "000 0")
    ms="$(awk -v s="${secs:-0}" 'BEGIN {printf "%d", s * 1000}')"
    if [ "$code" = "000" ]; then mark="❌ $(t "nicht erreichbar" "unreachable")"; NOTES+=("$name: $(t "nicht erreichbar" "unreachable")")
    elif [ "$code" = "429" ]; then mark="⚠️  $(t "Limit (429) – ok, der Bot wartet" "limit (429) – ok, the bot waits")"
    elif [ "$code" -ge 500 ]; then mark="⚠️  HTTP $code"; NOTES+=("$name: HTTP $code")
    else mark="✅"; fi
    [ "$code" = "000" ] || ANY_REACHED=1
    if [ "$code" = "000" ]; then ms="–"; else ms="${ms} ms"; fi
    printf '  %-28s %-8s %s\n' "$name" "$ms" "$mark"
  done
}

preflight() {
  bold "$(t "Vorab-Prüfung" "Pre-flight check")"
  local mem free owner port
  mem="$(mem_mb)"; free="$(free_gb)"
  if [ "$mem" -gt 0 ] && [ "$mem" -lt 1800 ]; then
    warn "$(t "Wenig Arbeitsspeicher (${mem} MB). Empfohlen sind 2 GB." "Low memory (${mem} MB). 2 GB are recommended.")"
  else ok "$(t "Arbeitsspeicher:" "Memory:") ${mem} MB"; fi
  if [ "$free" -lt 2 ]; then CRITICAL+=("$(t "Weniger als 2 GB Speicherplatz frei (${free} GB). Bitte Platz schaffen (z. B. docker system prune)." "Less than 2 GB disk space free (${free} GB). Please free some space (e.g. docker system prune).")")
  elif [ "$free" -lt 5 ]; then warn "$(t "Wenig freier Speicherplatz (${free} GB)." "Little free disk space (${free} GB).")"
  else ok "$(t "Speicherplatz:" "Disk space:") ${free} GB $(t "frei" "free")"; fi

  if [ "$LOCAL" -eq 1 ]; then
    if owner="$(port_busy 8000)"; then
      if ! docker ps --format '{{.Names}}' 2>/dev/null | grep -q '^tulipa-app'; then
        CRITICAL+=("$(t "Port 8000 ist schon belegt (${owner:-unbekanntes Programm}). Das andere Programm beenden und erneut starten." "Port 8000 is already in use (${owner:-unknown program}). Stop the other program and start again.")")
      fi
    fi
  else
    for port in 80 443; do
      if owner="$(port_busy "$port")"; then
        case "$owner" in
          docker-proxy|caddy) ;;
          "") NOTES+=("$(t "Port $port ist belegt (Programm unbekannt) – falls das nicht Tulipa ist, startet Caddy nicht." "Port $port is in use (unknown program) – if this is not Tulipa, Caddy will not start.")") ;;
          *)
          CRITICAL+=("$(t "Port $port ist von einem anderen Programm belegt: $owner. Tulipa braucht die Ports 80 und 443. Lösung: das Programm beenden, z. B. sudo systemctl disable --now $owner" "Port $port is used by another program: $owner. Tulipa needs ports 80 and 443. Fix: stop that program, e.g. sudo systemctl disable --now $owner")") ;;
        esac
      fi
    done
  fi

  local t0 t1
  t0="$(date +%s)"
  if have getent; then getent hosts api.dexscreener.com >/dev/null 2>&1 && dns=ok || dns=bad
  elif have nslookup; then nslookup api.dexscreener.com >/dev/null 2>&1 && dns=ok || dns=bad
  else dns=ok; fi
  t1="$(date +%s)"
  if [ "$dns" = "ok" ]; then ok "$(t "Namensauflösung (DNS) funktioniert" "Name resolution (DNS) works") ($((t1 - t0)) s)"; fi
  echo
  check_sources
  echo
  if [ "$dns" != "ok" ]; then
    # Behind an HTTP proxy local DNS may fail although HTTPS works: only critical if nothing got through.
    if [ "$ANY_REACHED" -eq 1 ]; then
      NOTES+=("$(t "Lokale Namensauflösung (DNS) schlägt fehl, HTTPS funktioniert aber (Proxy?)." "Local name resolution (DNS) fails, but HTTPS works (proxy?).")")
    else
      CRITICAL+=("$(t "Namen im Internet können nicht aufgelöst werden (DNS) und keine Verbindung kommt durch. Internetverbindung/DNS des Rechners prüfen." "Names on the internet cannot be resolved (DNS) and no connection gets through. Check the computer's internet connection/DNS.")")
    fi
  fi
}

# ============================================================ 1. platform
if [ "$LOCAL" -eq 1 ]; then
  ok "$(t "Lokaler Modus" "Local mode") – $([ "$IS_WSL" -eq 1 ] && echo "WSL2" || echo "$OS_NAME")"
  if ! have docker; then
    warn "$(t "Docker ist auf diesem Rechner nicht installiert." "Docker is not installed on this computer.")"
    docker_help
    exit 1
  fi
  if ! docker info >/dev/null 2>&1; then
    warn "$(t "Docker ist installiert, aber nicht erreichbar (läuft Docker Desktop / der Docker-Dienst? Gehörst du zur Gruppe docker?)." "Docker is installed but not reachable (is Docker Desktop / the Docker service running? Are you in the docker group?)")"
    docker_help
    exit 1
  fi
  docker compose version >/dev/null 2>&1 || { warn "$(t "Docker Compose fehlt." "Docker Compose is missing.")"; docker_help; exit 1; }
  ok "$(t "Docker ist bereit." "Docker is ready.")"
else
  case "${ID:-}" in
    ubuntu|debian) ok "$(t "Betriebssystem erkannt:" "Operating system detected:") ${PRETTY_NAME:-$ID}" ;;
    *)
      warn "$(t "Getestet nur mit Ubuntu und Debian. Dein System:" "Only tested on Ubuntu and Debian. Your system:") ${PRETTY_NAME:-$OS_NAME}"
      yes_no "$(t "Trotzdem fortfahren? (j/N) " "Continue anyway? (y/N) ")" || exit 1
      ;;
  esac
  ensure_swap
  if have docker && docker compose version >/dev/null 2>&1; then
    ok "$(t "Docker ist bereits installiert." "Docker is already installed.")"
  else
    install_docker
    ok "$(t "Docker wurde installiert." "Docker was installed.")"
  fi
  systemctl start docker >/dev/null 2>&1 || true
  docker info >/dev/null 2>&1 || fail "$(t "Docker läuft nicht. Versuche: sudo systemctl start docker" "Docker is not running. Try: sudo systemctl start docker")"
fi
echo
preflight
if [ "${#CRITICAL[@]}" -gt 0 ]; then
  for c in "${CRITICAL[@]}"; do printf '\033[31m❌ %s\033[0m\n' "$c"; done
  trap - ERR
  fail "$(t "Die Installation wurde vor dem Start angehalten – bitte die Punkte oben beheben und erneut starten." "Installation stopped before starting – please fix the points above and start again.")"
fi
if [ "${#NOTES[@]}" -gt 0 ]; then
  warn "$(t "Nicht alle Datenquellen antworten gerade. Der Bot funktioniert trotzdem und versucht es später automatisch erneut." "Not all data sources answer right now. The bot still works and retries automatically later.")"
fi

# ============================================================ 2. password
line
bold "$(t "Dashboard-Passwort" "Dashboard password")"
GENERATED=""
if [ -n "$PW1" ]; then
  ok "$(t "Passwort aus der Standardeingabe übernommen." "Password taken from standard input.")"
elif [ "$GEN_PASSWORD" -eq 1 ]; then
  PW1="$(LC_ALL=C tr -dc 'A-Za-z0-9' </dev/urandom | head -c 20 || true)"
  GENERATED="$PW1"
  ok "$(t "Zufälliges Passwort erzeugt (wird am Ende einmal angezeigt)." "Random password created (shown once at the end).")"
else
  t "Mit diesem Passwort meldest du dich im Dashboard an. Es muss mindestens 10 Zeichen
lang sein. Beim Tippen siehst du keine Zeichen – das ist normal.
" "You log in to the dashboard with this password. It must have at least 10 characters.
You will not see the characters while typing – that is normal.
"
  while true; do
    read -r -s -p "$(t "Passwort: " "Password: ")" PW1 </dev/tty; echo
    read -r -s -p "$(t "Passwort wiederholen: " "Repeat password: ")" PW2 </dev/tty; echo
    if [ "${#PW1}" -lt 10 ]; then warn "$(t "Zu kurz – mindestens 10 Zeichen." "Too short – at least 10 characters.")"; continue; fi
    if [ "$PW1" != "$PW2" ]; then warn "$(t "Die Passwörter stimmen nicht überein." "The passwords do not match.")"; continue; fi
    break
  done
  ok "$(t "Passwort festgelegt." "Password set.")"
fi

# ============================================================ 3. domain (server)
SERVER_IP=""
if [ "$LOCAL" -eq 0 ]; then
  echo
  line
  bold "$(t "Eigene Domain (optional)" "Your own domain (optional)")"
  LOCAL_IP="$(ip -4 route get 1.1.1.1 2>/dev/null | awk '{for(i=1;i<=NF;i++) if ($i=="src") print $(i+1)}' | head -1 || true)"
  PUBLIC_IP=""
  if have curl; then
    for svc in https://api.ipify.org https://ipv4.icanhazip.com https://ifconfig.me/ip; do
      candidate="$(curl -4 -fsS -m 5 "$svc" 2>/dev/null | tr -d '[:space:]' || true)"
      if echo "$candidate" | grep -Eq '^([0-9]{1,3}\.){3}[0-9]{1,3}$'; then PUBLIC_IP="$candidate"; break; fi
    done
  fi
  SERVER_IP="${PUBLIC_IP:-$LOCAL_IP}"
  if [ "$DOMAIN_GIVEN" -eq 0 ] && [ "$ASSUME_YES" -eq 0 ]; then
    t "Mit einer eigenen Domain (z. B. trading.meinname.de) bekommt das Dashboard automatisch
ein kostenloses HTTPS-Zertifikat – das ist sicherer. Dazu muss bei deinem Domain-Anbieter
ein A-Record auf die IP-Adresse dieses Servers zeigen: ${SERVER_IP:-?}
Ohne Domain einfach Enter drücken – dann erreichst du das Dashboard über http://${SERVER_IP:-SERVER-IP}
" "With your own domain (e.g. trading.myname.com) the dashboard automatically gets a free
HTTPS certificate – that is safer. Your domain provider needs an A record pointing to
this server's IP address: ${SERVER_IP:-?}
Without a domain just press Enter – you will then reach the dashboard at http://${SERVER_IP:-SERVER-IP}
"
  fi
  while true; do
    if [ "$DOMAIN_GIVEN" -eq 0 ]; then ask DOMAIN "$(t "Domain (leer = keine): " "Domain (empty = none): ")" ""; fi
    DOMAIN="$(echo "$DOMAIN" | tr '[:upper:]' '[:lower:]' | sed -E 's#^https?://##; s#/.*$##; s/[[:space:]]//g')"
    [ -z "$DOMAIN" ] && break
    if ! echo "$DOMAIN" | grep -Eq '^([a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,}$'; then
      [ "$DOMAIN_GIVEN" -eq 1 ] && fail "$(t "Ungültige Domain:" "Invalid domain:") $DOMAIN"
      warn "$(t "Das sieht nicht wie eine Domain aus. Beispiel: trading.meinname.de" "That does not look like a domain. Example: trading.myname.com")"
      continue
    fi
    RESOLVED="$(getent ahostsv4 "$DOMAIN" 2>/dev/null | awk '{print $1}' | sort -u | tr '\n' ' ' || true)"
    if [ -n "$SERVER_IP" ] && ! echo " $RESOLVED " | grep -q " $SERVER_IP " \
       && ! { [ -n "$LOCAL_IP" ] && echo " $RESOLVED " | grep -q " $LOCAL_IP "; }; then
      warn "$(t "Die Domain zeigt (noch) nicht auf diesen Server (${RESOLVED:-keine IP}). HTTPS klappt erst, wenn der A-Record stimmt – das kann einige Stunden dauern." "The domain does not point to this server (yet) (${RESOLVED:-no IP}). HTTPS only works once the A record is right – this can take a few hours.")"
      if [ "$DOMAIN_GIVEN" -eq 0 ] && ! yes_no "$(t "Trotzdem diese Domain verwenden? (j/N) " "Use this domain anyway? (y/N) ")"; then continue; fi
    fi
    break
  done
fi

# ============================================================ 4. settings
SITE_ADDRESS=":80"
[ -n "$DOMAIN" ] && SITE_ADDRESS="$DOMAIN"
MODE="server"; [ "$LOCAL" -eq 1 ] && MODE="local"
ENV_BACKUP=""
if [ -f .env ]; then ENV_BACKUP=".env.backup-$(date +%Y%m%d-%H%M%S)"; cp .env "$ENV_BACKUP"; fi
# Invalid settings found by the program itself: put the previous .env back, nothing else
# was set up yet (no password, no profile, nothing started).
undo_env() {
  if [ -n "$ENV_BACKUP" ]; then cp "$ENV_BACKUP" .env; else rm -f .env; fi
}
umask 077
{
  echo "# Automatisch erzeugt von install.sh am $(date -u +%Y-%m-%dT%H:%M:%SZ) – nicht von Hand bearbeiten."
  echo "# Generated by install.sh – do not edit by hand. Change with: ./tulipa setup"
  echo "TULIPA_MODE=${MODE}"
  echo "TULIPA_LANGUAGE=${LANG_CHOICE}"
  echo "TULIPA_DOMAIN=${DOMAIN}"
  echo "TULIPA_SITE_ADDRESS=${SITE_ADDRESS}"
  echo "TULIPA_LOG_RETENTION_DAYS=90"
  echo "TULIPA_BACKUP_KEEP=7"
  echo "# Fertiges Programm-Abbild in dieser Version / ready-made image of this version"
  echo "TULIPA_IMAGE_TAG=${TULIPA_VERSION}"
  if [ "$LOCAL" -eq 1 ]; then
    echo "# Lokaler Modus: ohne Caddy, Dashboard nur auf 127.0.0.1:8000 / local mode"
    echo "COMPOSE_FILE=docker-compose.yml:docker-compose.local.yml"
  fi
} > .env
chmod 600 .env
umask 022
ok "$(t "Einstellungen gespeichert (.env)." "Settings saved (.env).")"

if [ "$LOCAL" -eq 0 ]; then
  mkdir -p data/app data/caddy/data data/caddy/config
  chown -R "$APP_UID:$APP_UID" data
fi
chmod +x tulipa install.sh 2>/dev/null || true

# ============================================================ 5. image
echo
info "$(t "Lade fertiges Programm (v${TULIPA_VERSION}) …" "Downloading the ready-made program (v${TULIPA_VERSION}) …")"
# TULIPA_INSTALL_BUILD=1 (developers/CI): always build this checkout instead of downloading.
if [ "${TULIPA_INSTALL_BUILD:-0}" != "1" ] && dc pull -q app >/dev/null 2>&1; then
  ok "$(t "Fertiges Programm geladen." "Ready-made program downloaded.")"
else
  warn "$(t "Kein fertiges Programm für diese Version verfügbar – baue es selbst (2–6 Minuten beim ersten Mal) …" "No ready-made program for this version – building it locally (2–6 minutes the first time) …")"
  dc build --pull -q app
  ok "$(t "Programm gebaut." "Program built.")"
fi
if [ "${#PROFILE_ARGS[@]}" -gt 0 ]; then
  rc=0
  dc run --rm -T --no-deps app python -m core.cli config init --dry-run "${PROFILE_ARGS[@]}" </dev/null || rc=$?
  if [ "$rc" -ne 0 ]; then
    trap - ERR
    undo_env
    printf '\033[31m❌ %s\033[0m\n' "$(t "Die Einstellungen wurden nicht übernommen (siehe oben). Es wurde nichts eingerichtet – bitte die Optionen anpassen und erneut starten." "The settings were not accepted (see above). Nothing was set up – please adjust the options and start again.")" >&2
    exit "$rc"
  fi
fi
printf '%s\n' "$PW1" | dc run --rm -T --no-deps app python -m core.cli set-password --stdin >/dev/null
PW1=""; PW2=""
ok "$(t "Passwort sicher gespeichert (verschlüsselt mit argon2)." "Password stored securely (hashed with argon2).")"

# ============================================================ 5b. settings (profile)
# Existing settings are never changed by the installer (re-run = idempotent).
# New installation: wizard when a person sits at a terminal, otherwise options or defaults.
echo
line
bold "$(t "Einstellungen" "Settings")"
if dc run --rm -T --no-deps app python -m core.cli config exists </dev/null >/dev/null 2>&1; then
  ok "$(t "Einstellungen vorhanden – bleiben unverändert. Ändern: ./tulipa config" "Settings exist – kept unchanged. Change: ./tulipa config")"
elif [ "$ASSUME_YES" -eq 0 ] && [ "${#PROFILE_ARGS[@]}" -eq 0 ] && [ -r /dev/tty ] && [ -t 1 ]; then
  wrc=0
  dc run --rm -it --no-deps app python -m core.cli wizard </dev/tty || wrc=$?
  if [ "$wrc" -ne 0 ]; then
    dc run --rm -T --no-deps app python -m core.cli config init </dev/null >/dev/null
    warn "$(t "Assistent nicht abgeschlossen – Standardwerte übernommen (100 €, Ziel 1.000 € in 30 Tagen). Später ändern: ./tulipa config" "Wizard not finished – defaults used (€100, goal €1,000 in 30 days). Change later: ./tulipa config")"
  fi
else
  dc run --rm -T --no-deps app python -m core.cli config init ${PROFILE_ARGS[@]+"${PROFILE_ARGS[@]}"} </dev/null
  info "$(t "Prüfen und ändern: ./tulipa config" "Check and change: ./tulipa config")"
fi

# ============================================================ 6. start
info "$(t "Starte Y NOT AI TRADING …" "Starting Y NOT AI TRADING …")"
if [ "$LOCAL" -eq 1 ]; then dc up -d app; else dc up -d; fi
STATUS="starting"
for _ in $(seq 1 60); do
  STATUS="$(docker inspect -f '{{.State.Health.Status}}' "$(dc ps -q app)" 2>/dev/null || echo starting)"
  [ "$STATUS" = "healthy" ] && break
  sleep 2
done

if [ "$LOCAL" -eq 0 ] && have ufw && ufw status 2>/dev/null | grep -q "Status: active"; then
  ufw allow 80/tcp >/dev/null && ufw allow 443/tcp >/dev/null && ufw allow 443/udp >/dev/null
  ok "$(t "Firewall: Ports 80 und 443 geöffnet." "Firewall: ports 80 and 443 opened.")"
fi

# ============================================================ 7. self-test
echo
bold "$(t "Abschluss-Selbsttest" "Final self-test")"
PROBLEMS=()
if [ "$STATUS" = "healthy" ]; then ok "$(t "Bot läuft und ist gesund." "Bot is running and healthy.")"
else PROBLEMS+=("$(t "Der Bot ist nach 2 Minuten noch nicht bereit (Status: $STATUS). Prüfe: ./tulipa doctor und ./tulipa logs" "The bot is not ready after 2 minutes (status: $STATUS). Check: ./tulipa doctor and ./tulipa logs")"); fi
if [ "$LOCAL" -eq 1 ]; then BASE="http://127.0.0.1:8000"
elif [ -n "$DOMAIN" ]; then BASE="https://${DOMAIN}"
else BASE="http://127.0.0.1"; fi
if have curl; then
  if [ -n "$DOMAIN" ] && [ "$LOCAL" -eq 0 ]; then
    CURL_EXTRA=(--resolve "${DOMAIN}:443:127.0.0.1")
  else
    CURL_EXTRA=()
  fi
  # ${a[@]+"${a[@]}"}: empty arrays are "unbound" for bash < 4.4 (macOS) with set -u.
  if curl -fsS -m 10 ${CURL_EXTRA[@]+"${CURL_EXTRA[@]}"} "$BASE/api/health" 2>/dev/null | grep -q '"ok"'; then
    ok "$(t "Schnittstelle antwortet:" "API answers:") $BASE/api/health"
  elif [ -n "$DOMAIN" ]; then
    warn "$(t "HTTPS ist noch nicht bereit (das Zertifikat kommt, sobald die Domain auf diesen Server zeigt). Prüfe später: ./tulipa doctor" "HTTPS is not ready yet (the certificate arrives once the domain points to this server). Check later: ./tulipa doctor")"
  else
    PROBLEMS+=("$(t "Die Schnittstelle antwortet nicht unter $BASE/api/health." "The API does not answer at $BASE/api/health.")")
  fi
  if curl -fsS -m 10 ${CURL_EXTRA[@]+"${CURL_EXTRA[@]}"} "$BASE/" 2>/dev/null | grep -q "Y NOT"; then
    ok "$(t "Anmeldeseite wird ausgeliefert." "Login page is served.")"
  elif [ -z "$DOMAIN" ]; then
    PROBLEMS+=("$(t "Die Anmeldeseite wird nicht ausgeliefert ($BASE/)." "The login page is not served ($BASE/).")")
  fi
fi

# ============================================================ 8. finish
if [ "$LOCAL" -eq 1 ]; then URL="http://127.0.0.1:8000"
elif [ -n "$DOMAIN" ]; then URL="https://${DOMAIN}"
else URL="http://${SERVER_IP:-SERVER-IP}"; fi
trap - ERR
echo
if [ "${#PROBLEMS[@]}" -gt 0 ]; then
  for p in "${PROBLEMS[@]}"; do printf '\033[31m❌ %s\033[0m\n' "$p"; done
  echo
  printf '\033[1;33m%s\033[0m\n' "$(t "FERTIG – aber mit Problemen (siehe oben). Hilfe: ./tulipa doctor" "DONE – but with problems (see above). Help: ./tulipa doctor")"
else
  printf '\033[1;32m%s\033[0m\n' "=================================================================="
  printf '\033[1;32m  %s\033[0m\n' "$(t "FERTIG! Dein Dashboard ist erreichbar unter:" "DONE! Your dashboard is available at:")"
  echo
  printf '\033[1;37m      %s\033[0m\n' "$URL"
  echo
  printf '\033[1;32m%s\033[0m\n' "=================================================================="
fi
if [ -n "$GENERATED" ]; then
  echo
  bold "$(t "Dein Dashboard-Passwort (jetzt notieren, es wird nicht noch einmal angezeigt):" "Your dashboard password (write it down now, it is not shown again):")"
  printf '      %s\n' "$GENERATED"
  GENERATED=""
fi
echo
t "• Öffne die Adresse im Browser und melde dich mit deinem Passwort an.
• In den ersten Minuten ist die Ampel blau (Aufwärmen) – das ist normal.
• In den ersten Stunden ist es normal, dass noch keine Trades passieren.
• Live-Ansicht im Terminal: ./tulipa watch     Hilfe: ./tulipa doctor     Menü: ./tulipa
• Einstellungen (Kapital, Ziel, Risiko) prüfen und ändern: ./tulipa config
" "• Open the address in your browser and log in with your password.
• During the first minutes the light is blue (warming up) – that is normal.
• During the first hours it is normal that no trades happen yet.
• Live view in the terminal: ./tulipa watch     Help: ./tulipa doctor     Menu: ./tulipa
• Check and change settings (capital, goal, risk): ./tulipa config
"
if [ "$LOCAL" -eq 0 ] && [ -z "$DOMAIN" ]; then
  warn "$(t "Ohne Domain ist die Verbindung unverschlüsselt (http). Sicherer: Domain einrichten und ./tulipa setup ausführen." "Without a domain the connection is unencrypted (http). Safer: set up a domain and run ./tulipa setup.")"
fi
echo
warn "$(t "Nur Paper-Trading mit Spielgeld – keine Finanzberatung." "Paper trading with play money only – not financial advice.")"
