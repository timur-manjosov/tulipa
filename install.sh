#!/usr/bin/env bash
# =============================================================================
#  Y NOT AI TRADING (Tulipa) – Installation mit einem Befehl / one-command install
#  Paper-Trading mit virtuellem Geld. Keine Wallets, keine Keys, kein echtes Geld.
#  Paper trading with virtual money. No wallets, no keys, no real money.
# =============================================================================
set -euo pipefail

cd "$(dirname "$(readlink -f "$0")")"
TULIPA_DIR="$(pwd)"
LANG_CHOICE="de"
APP_UID=10001
# Wait up to 5 minutes if automatic updates (unattended-upgrades) hold the apt lock.
APT=(apt-get -o DPkg::Lock::Timeout=300)

# ------------------------------------------------------------------ helpers
bold() { printf '\033[1m%s\033[0m\n' "$*"; }
info() { printf '\033[36m%s\033[0m\n' "$*"; }
ok()   { printf '\033[32m✅ %s\033[0m\n' "$*"; }
warn() { printf '\033[33m⚠️  %s\033[0m\n' "$*"; }
fail() { printf '\033[31m❌ %s\033[0m\n' "$*" >&2; exit 1; }
t()    { if [ "$LANG_CHOICE" = "en" ]; then printf '%s' "$2"; else printf '%s' "$1"; fi; }
line() { printf '%s\n' "------------------------------------------------------------------"; }

trap 'echo; fail "$(t "Die Installation wurde abgebrochen. Du kannst sie einfach erneut starten: sudo ./install.sh" "Installation aborted. You can simply start it again: sudo ./install.sh")"' ERR

# --------------------------------------------------------------- root check
if [ "$(id -u)" -ne 0 ]; then
  if command -v sudo >/dev/null 2>&1; then
    exec sudo bash "$0" "$@"
  fi
  fail "Bitte als root starten / please run as root: sudo ./install.sh"
fi

# ----------------------------------------------------------- language first
clear || true
echo
bold "  Y NOT AI TRADING  ·  powered by Tulipa"
echo
echo "  1) Deutsch"
echo "  2) English"
read -r -p "  Sprache / Language [1]: " choice </dev/tty || choice=1
[ "${choice:-1}" = "2" ] && LANG_CHOICE="en"
echo
line
t "Willkommen! Dieses Programm installiert den Paper-Trading-Bot auf deinem Server.
Es wird NUR mit Spielgeld (100 € virtuell) gehandelt. Keine Finanzberatung.
Du brauchst nichts vorzubereiten – beantworte einfach die Fragen.
" "Welcome! This program installs the paper-trading bot on your server.
It ONLY trades with play money (€100 virtual). Not financial advice.
You don't need to prepare anything – just answer the questions.
"
line

# ------------------------------------------------------------ check system
. /etc/os-release 2>/dev/null || fail "$(t "Unbekanntes Betriebssystem." "Unknown operating system.")"
case "${ID:-}" in
  ubuntu|debian) ok "$(t "Betriebssystem erkannt:" "Operating system detected:") ${PRETTY_NAME:-$ID}" ;;
  *)
    warn "$(t "Getestet nur mit Ubuntu und Debian. Dein System:" "Only tested on Ubuntu and Debian. Your system:") ${PRETTY_NAME:-unknown}"
    read -r -p "$(t "Trotzdem fortfahren? (j/N) " "Continue anyway? (y/N) ")" yn </dev/tty
    case "$yn" in j|J|y|Y) ;; *) exit 1 ;; esac
    ;;
esac
ARCH="$(dpkg --print-architecture 2>/dev/null || uname -m)"
MEM_MB=$(awk '/MemTotal/ {print int($2/1024)}' /proc/meminfo)
# Small servers: add a 2 GB swap file so building and running cannot run out of memory.
ensure_swap() {
  local swap_kb
  swap_kb=$(awk '/SwapTotal/ {print $2}' /proc/meminfo)
  if [ "$MEM_MB" -ge 2048 ] || [ "${swap_kb:-0}" -gt 0 ]; then
    return 0
  fi
  if [ -e /swapfile ]; then
    warn "$(t "/swapfile existiert bereits, ist aber nicht aktiv – wird nicht verändert." "/swapfile exists but is not active – leaving it unchanged.")"
    return 0
  fi
  if [ "$(df -Pk / | awk 'NR==2 {print int($4/1024)}')" -lt 4096 ]; then
    warn "$(t "Zu wenig Speicherplatz für eine Swap-Datei – übersprungen." "Not enough disk space for a swap file – skipped.")"
    return 0
  fi
  info "$(t "Dieser Server hat nur ${MEM_MB} MB Arbeitsspeicher und keinen Swap.
Ich lege eine 2-GB-Swap-Datei an (/swapfile). Das ist Auslagerungsspeicher auf der
Festplatte und verhindert Abstürze, wenn der Arbeitsspeicher knapp wird." "This server has only ${MEM_MB} MB of memory and no swap.
Creating a 2 GB swap file (/swapfile). This is overflow memory on the disk and
prevents crashes when memory runs low.")"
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
[ "$MEM_MB" -lt 1800 ] && warn "$(t "Wenig Arbeitsspeicher (${MEM_MB} MB). Empfohlen sind 2 GB." "Low memory (${MEM_MB} MB). 2 GB are recommended.")"
ensure_swap
FREE_GB=$(df -Pk "$TULIPA_DIR" | awk 'NR==2 {print int($4/1024/1024)}')
[ "$FREE_GB" -lt 5 ] && warn "$(t "Wenig freier Speicherplatz (${FREE_GB} GB)." "Little free disk space (${FREE_GB} GB).")"

# ----------------------------------------- Docker from the official source
install_docker() {
  info "$(t "Installiere Docker aus der offiziellen Docker-Quelle … (dauert 1–3 Minuten)" "Installing Docker from the official Docker repository … (takes 1–3 minutes)")"
  export DEBIAN_FRONTEND=noninteractive
  "${APT[@]}" update -qq
  "${APT[@]}" install -y -qq ca-certificates curl >/dev/null
  install -m 0755 -d /etc/apt/keyrings
  curl -fsSL "https://download.docker.com/linux/${ID}/gpg" -o /etc/apt/keyrings/docker.asc
  chmod a+r /etc/apt/keyrings/docker.asc
  if [ "$ID" = "ubuntu" ]; then
    SUITE="${UBUNTU_CODENAME:-$VERSION_CODENAME}"
  else
    SUITE="$VERSION_CODENAME"
  fi
  cat > /etc/apt/sources.list.d/docker.sources <<EOF
Types: deb
URIs: https://download.docker.com/linux/${ID}
Suites: ${SUITE}
Components: stable
Architectures: ${ARCH}
Signed-By: /etc/apt/keyrings/docker.asc
EOF
  "${APT[@]}" update -qq
  "${APT[@]}" install -y -qq docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin >/dev/null
  systemctl enable --now docker >/dev/null 2>&1 || true
}

if command -v docker >/dev/null 2>&1 && docker compose version >/dev/null 2>&1; then
  ok "$(t "Docker ist bereits installiert." "Docker is already installed.")"
else
  install_docker
  ok "$(t "Docker wurde installiert." "Docker was installed.")"
fi
systemctl start docker >/dev/null 2>&1 || true
docker info >/dev/null 2>&1 || fail "$(t "Docker läuft nicht. Versuche: sudo systemctl start docker" "Docker is not running. Try: sudo systemctl start docker")"

# ------------------------------------------------------------------- wizard
echo
line
bold "$(t "Schritt 1/2: Dashboard-Passwort" "Step 1/2: Dashboard password")"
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

echo
line
bold "$(t "Schritt 2/2: Eigene Domain (optional)" "Step 2/2: Your own domain (optional)")"
# Public IP via a simple HTTPS service (servers behind NAT/cloud firewalls often only
# know their private IP); falls back to the local IP if no service answers.
LOCAL_IP="$(ip -4 route get 1.1.1.1 2>/dev/null | awk '{for(i=1;i<=NF;i++) if ($i=="src") print $(i+1)}' | head -1)"
PUBLIC_IP=""
if command -v curl >/dev/null 2>&1; then
  for svc in https://api.ipify.org https://ipv4.icanhazip.com https://ifconfig.me/ip; do
    candidate="$(curl -4 -fsS -m 5 "$svc" 2>/dev/null | tr -d '[:space:]' || true)"
    if echo "$candidate" | grep -Eq '^([0-9]{1,3}\.){3}[0-9]{1,3}$'; then PUBLIC_IP="$candidate"; break; fi
  done
fi
SERVER_IP="${PUBLIC_IP:-$LOCAL_IP}"
t "Mit einer eigenen Domain (z. B. trading.meinname.de) bekommt das Dashboard automatisch
ein kostenloses HTTPS-Zertifikat – das ist sicherer. Dazu muss bei deinem Domain-Anbieter
ein A-Record auf die IP-Adresse dieses Servers zeigen: ${SERVER_IP:-?}
Ohne Domain einfach Enter drücken – dann erreichst du das Dashboard über http://${SERVER_IP:-SERVER-IP}
" "With your own domain (e.g. trading.myname.com) the dashboard automatically gets a free
HTTPS certificate – that is safer. Your domain provider needs an A record pointing to
this server's IP address: ${SERVER_IP:-?}
Without a domain just press Enter – you will then reach the dashboard at http://${SERVER_IP:-SERVER-IP}
"
DOMAIN=""
while true; do
  read -r -p "$(t "Domain (leer = keine): " "Domain (empty = none): ")" DOMAIN </dev/tty || DOMAIN=""
  DOMAIN="$(echo "$DOMAIN" | tr 'A-Z' 'a-z' | sed -E 's#^https?://##; s#/.*$##; s/[[:space:]]//g')"
  if [ -z "$DOMAIN" ]; then break; fi
  if ! echo "$DOMAIN" | grep -Eq '^([a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,}$'; then
    warn "$(t "Das sieht nicht wie eine Domain aus. Beispiel: trading.meinname.de" "That does not look like a domain. Example: trading.myname.com")"
    continue
  fi
  RESOLVED="$(getent ahostsv4 "$DOMAIN" 2>/dev/null | awk '{print $1}' | sort -u | tr '\n' ' ')"
  if [ -n "$SERVER_IP" ] && ! echo " $RESOLVED " | grep -q " $SERVER_IP " \
     && ! { [ -n "$LOCAL_IP" ] && echo " $RESOLVED " | grep -q " $LOCAL_IP "; }; then
    warn "$(t "Die Domain zeigt (noch) nicht auf diesen Server (${RESOLVED:-keine IP}). HTTPS klappt erst, wenn der A-Record stimmt – das kann bis zu einige Stunden dauern." "The domain does not point to this server (yet) (${RESOLVED:-no IP}). HTTPS only works once the A record is right – this can take a few hours.")"
    read -r -p "$(t "Trotzdem diese Domain verwenden? (j/N) " "Use this domain anyway? (y/N) ")" yn </dev/tty
    case "$yn" in j|J|y|Y) break ;; *) continue ;; esac
  fi
  break
done

SITE_ADDRESS=":80"
[ -n "$DOMAIN" ] && SITE_ADDRESS="$DOMAIN"

# -------------------------------------------------------------- write .env
if [ -f .env ]; then cp .env ".env.backup-$(date +%Y%m%d-%H%M%S)"; fi
umask 077
cat > .env <<EOF
# Automatisch erzeugt von install.sh am $(date -Iseconds) – nicht von Hand bearbeiten.
# Generated by install.sh – do not edit by hand. Change with: ./tulipa setup
TULIPA_LANGUAGE=${LANG_CHOICE}
TULIPA_DOMAIN=${DOMAIN}
TULIPA_SITE_ADDRESS=${SITE_ADDRESS}
TULIPA_LOG_RETENTION_DAYS=90
TULIPA_BACKUP_KEEP=7
EOF
chmod 600 .env
umask 022
ok "$(t "Einstellungen gespeichert (.env)." "Settings saved (.env).")"

mkdir -p data/app data/caddy/data data/caddy/config
chown -R "$APP_UID:$APP_UID" data
chmod +x tulipa install.sh

# ----------------------------------------------------------- build + start
echo
info "$(t "Baue das Programm … (beim ersten Mal 2–6 Minuten)" "Building the program … (2–6 minutes the first time)")"
docker compose build --pull -q
docker compose run --rm -T --no-deps app python -m core.cli set-password --stdin <<<"$PW1" >/dev/null
unset PW1 PW2
ok "$(t "Passwort sicher gespeichert (verschlüsselt mit argon2)." "Password stored securely (hashed with argon2).")"

info "$(t "Starte Y NOT AI TRADING …" "Starting Y NOT AI TRADING …")"
docker compose up -d
for _ in $(seq 1 60); do
  STATUS="$(docker inspect -f '{{.State.Health.Status}}' "$(docker compose ps -q app)" 2>/dev/null || echo starting)"
  [ "$STATUS" = "healthy" ] && break
  sleep 2
done
[ "${STATUS:-}" = "healthy" ] || warn "$(t "Der Start dauert länger als erwartet. Prüfe mit: ./tulipa doctor" "Startup takes longer than expected. Check with: ./tulipa doctor")"

# Firewall: open web ports if ufw is active (SSH stays allowed).
if command -v ufw >/dev/null 2>&1 && ufw status 2>/dev/null | grep -q "Status: active"; then
  ufw allow 80/tcp >/dev/null && ufw allow 443/tcp >/dev/null && ufw allow 443/udp >/dev/null
  ok "$(t "Firewall: Ports 80 und 443 geöffnet." "Firewall: ports 80 and 443 opened.")"
fi

# ------------------------------------------------------------------ finish
if [ -n "$DOMAIN" ]; then URL="https://${DOMAIN}"; else URL="http://${SERVER_IP:-SERVER-IP}"; fi
trap - ERR
echo
printf '\033[1;32m%s\033[0m\n' "=================================================================="
printf '\033[1;32m  %s\033[0m\n' "$(t "FERTIG! Dein Dashboard ist erreichbar unter:" "DONE! Your dashboard is available at:")"
echo
printf '\033[1;37m      %s\033[0m\n' "$URL"
echo
printf '\033[1;32m%s\033[0m\n' "=================================================================="
t "• Öffne die Adresse im Browser und melde dich mit deinem Passwort an.
• In den ersten Stunden ist es normal, dass noch keine Trades passieren.
• Hilfe bei Problemen: ./tulipa doctor     Übersicht aller Befehle: ./tulipa
" "• Open the address in your browser and log in with your password.
• During the first hours it is normal that no trades happen yet.
• Help with problems: ./tulipa doctor     All commands: ./tulipa
"
[ -z "$DOMAIN" ] && warn "$(t "Ohne Domain ist die Verbindung unverschlüsselt (http). Sicherer: Domain einrichten und ./tulipa setup ausführen." "Without a domain the connection is unencrypted (http). Safer: set up a domain and run ./tulipa setup.")"
echo
warn "$(t "Nur Paper-Trading mit Spielgeld – keine Finanzberatung." "Paper trading with play money only – not financial advice.")"
