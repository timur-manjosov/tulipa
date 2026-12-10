<p align="center"><img src="frontend/public/logo.svg" width="88" alt="Y NOT Logo"></p>

<h1 align="center">Tulipa</h1>

<p align="center">
  <b>Y NOT AI TRADING</b> · Memecoin-Paper-Trading für Solana, Ethereum und Base<br>
  Rund um die Uhr, nachvollziehbar, mit einem ruhigen Dashboard – und ausschließlich mit Spielgeld.
</p>

<p align="center">
  🇩🇪 Deutsch · <a href="README.en.md">🇬🇧 English</a>
</p>

<p align="center">
  <a href="https://github.com/timur-manjosov/tulipa/actions/workflows/ci.yml"><img src="https://github.com/timur-manjosov/tulipa/actions/workflows/ci.yml/badge.svg" alt="CI"></a>
  <a href="https://github.com/timur-manjosov/tulipa/releases"><img src="https://img.shields.io/github/v/release/timur-manjosov/tulipa?label=Version&color=5b5bd6" alt="Version"></a>
  <img src="https://img.shields.io/badge/Modus-nur%20Paper--Trading-1f9d6b" alt="Nur Paper-Trading">
  <img src="https://img.shields.io/badge/API--Keys-keine%20n%C3%B6tig-1f9d6b" alt="Keine API-Keys nötig">
  <img src="https://img.shields.io/badge/Lizenz-MIT-6b7280" alt="MIT-Lizenz">
</p>

> [!WARNING]
> **Nur Spielgeld. Keine Finanzberatung.**
> Tulipa handelt ausschließlich mit **virtuellem Geld**. Es gibt keinen Live-Modus, keine Wallet und keine echten Käufe.
> Paper-Ergebnisse sind **optimistischer als echter Handel** (Sniper-Bots, MEV, Verzögerungen) und **beweisen nicht**,
> dass eine Strategie mit echtem Geld funktioniert.

<p align="center">
  <img src="docs/screenshots/cockpit-light.png" width="430" alt="Cockpit, helles Design (simulierte Marktdaten)">
  <img src="docs/screenshots/cockpit-dark.png" width="430" alt="Cockpit, dunkles Design (simulierte Marktdaten)"><br>
  <sub>Cockpit hell und dunkel – Bildschirmfotos mit simulierten Marktdaten</sub>
</p>

## Auf einen Blick

| | |
|---|---|
| **Was es tut** | Findet neue Memecoins, prüft sie auf Betrugsmuster und **simuliert** Käufe und Verkäufe mit realistischen Gebühren. |
| **Echtes Geld** | Nie. Kein Live-Modus, keine Wallet, keine privaten Schlüssel. |
| **Kosten** | Tulipa ist kostenlos (MIT). Nur ein Server kostet Geld, grob 4–10 € im Monat – oder du nutzt deinen eigenen Computer. |
| **Konten & API-Keys** | Keine nötig. Alle Datenquellen sind kostenlos. |
| **Installation** | Ein Installer mit Assistent, etwa 10 Minuten. Kein Programmieren nötig, nur Befehle kopieren und einfügen. |
| **Läuft auf** | Linux-Server (empfohlen: Ubuntu oder Debian), Linux-Desktop, macOS, Windows (WSL2) |
| **Sprache & Aussehen** | Deutsch und Englisch · hell, dunkel oder wie das System |

## Inhalt

1. [So funktioniert Tulipa](#1-so-funktioniert-tulipa)
2. [Welcher Weg passt zu dir?](#2-welcher-weg-passt-zu-dir)
3. [Installation auf einem Server (empfohlen)](#3-installation-auf-einem-server-empfohlen)
4. [Installation auf dem eigenen Computer](#4-installation-auf-dem-eigenen-computer) – [macOS](#41-macos) · [Windows (WSL2)](#42-windows-mit-wsl2) · [Linux](#43-linux-desktop)
5. [Die ersten Minuten](#5-die-ersten-minuten)
6. [Das Dashboard](#6-das-dashboard)
7. [Einstellungen: Kapital, Ziel, Risiko](#7-einstellungen-kapital-ziel-risiko)
8. [Alltag: die wichtigsten Befehle](#8-alltag-die-wichtigsten-befehle)
9. [Probleme lösen](#9-probleme-lösen)
10. [Häufige Fragen](#10-häufige-fragen)
11. [Glossar](#11-glossar)
12. [Für Entwickler und weitere Dokumente](#12-für-entwickler-und-weitere-dokumente)

---

## 1. So funktioniert Tulipa

Tulipa ist ein Programm, das auf deinem Server oder Computer läuft. Sechs **Agenten** arbeiten wie ein Fließband
zusammen. Agenten sind hier feste, nachvollziehbare Regeln – **keine KI-Sprachmodelle**, und nichts davon kostet Geld.

```mermaid
flowchart LR
  A[SCOUT<br>findet neue Token] --> B[FILTER<br>prüft auf Betrug]
  B --> C[ANALYST<br>bewertet 0–100]
  C --> D[RISK<br>prüft jede Order]
  D --> E[EXECUTOR<br>kauft virtuell]
  E -.-> F[LOGGER<br>protokolliert alles]
```

| Agent | Aufgabe |
|---|---|
| **SCOUT** | Findet neue Memecoins auf Solana, Ethereum und Base. |
| **FILTER** | Prüft Sicherheit (Honeypot, Steuern, Liquidität, Besitzrechte …) und schließt riskante Token aus. |
| **ANALYST** | Bewertet Token mit einem Score von 0 bis 100. Ein hoher Score allein löst nie einen Kauf aus. |
| **RISK** | Prüft jeden Trade gegen feste Regeln. **Kann von niemandem umgangen werden.** |
| **EXECUTOR** | Führt nur **virtuelle** Trades aus – mit realistischen Gebühren, Slippage und Spread. |
| **LOGGER** | Speichert alles und zeigt es live im Dashboard. |

**Was du wissen solltest**

- Jede Entscheidung steht mit **Begründung** im Dashboard: warum gekauft, warum abgelehnt.
- Der Bot ändert seine Strategie **nie selbst**. Verbesserungen sind nur Vorschläge, die du per Klick freigibst.
- Startkapital, Ziel, Risikoprofil, Chains und Testdauer stellst du selbst ein. Standard: 100 € Spielgeld,
  Ziel 1.000 € in 30 Tagen, Profil „Standard“, alle drei Chains, 30 Tage Testphase.
- Nach der Testphase bekommst du einen **ehrlichen Abschlussbericht**. Danach läuft der Bot weiter – weiterhin nur mit Spielgeld.

## 2. Welcher Weg passt zu dir?

Der Bot arbeitet nur, solange der Rechner läuft. Für die Testphase über 30 Tage ist ein **Server** gedacht.

| | 🖥️ **Server** (empfohlen) | 💻 **Eigener Computer** |
|---|---|---|
| Läuft | rund um die Uhr | nur, solange der Computer an und wach ist |
| Du brauchst | einen gemieteten Linux-Server (Ubuntu oder Debian) | Docker Desktop (macOS, Windows) oder Docker (Linux) |
| Kosten | grob 4–10 € pro Monat für den Server | keine |
| Dashboard | im Browser, von überall – optional mit eigener Domain und HTTPS | nur auf diesem Computer: http://127.0.0.1:8000 |
| Anleitung | [Abschnitt 3](#3-installation-auf-einem-server-empfohlen) | [Abschnitt 4](#4-installation-auf-dem-eigenen-computer) |

<details>
<summary><b>Getestete Plattformen (ehrlich)</b></summary>

| Plattform | Modus | Stand |
|---|---|---|
| Ubuntu 24.04 LTS / Debian 12 oder 13 (x86-64) | Server | **empfohlen.** Server-Pfad des Installers ist mit `bash -n` und ShellCheck geprüft, aber nicht auf einem echten Mietserver neu getestet. |
| Linux-Desktop (x86-64) | lokal | **getestet:** Installation, Status, Sicherung, Wiederherstellung, Update und automatisches Zurückrollen laufen automatisiert in der CI unter Ubuntu mit Docker. |
| Windows 10/11 mit WSL2 + Docker Desktop | lokal | **nicht geprüft.** WSL-Erkennung und Browser-Öffnen sind eingebaut. |
| macOS (Apple Silicon / Intel) + Docker Desktop | lokal | **nicht geprüft.** Die Skripte sind für die macOS-Bash 3.2 geschrieben. |
| ARM64 (z. B. Raspberry Pi 4/5 mit 64-Bit-System) | Server/lokal | **nicht geprüft.** Ein ARM64-Programm wird mitgebaut. |
| Neuere Ubuntu-Versionen (z. B. 26.04 LTS) | Server | **nicht geprüft.** Sollte funktionieren, solange Docker die Version unterstützt. |
</details>

> [!TIP]
> **So liest du diese Anleitung:** Graue Kästen sind Befehle. Klicke rechts oben im Kasten auf das Kopier-Symbol,
> füge den Befehl im Terminal ein und drücke **Enter**. Warte, bis der Befehl fertig ist, dann kommt der nächste.
> **Einfügen im Terminal:** Windows = Rechtsklick · macOS = Cmd + V · Linux = Strg + Umschalt + V.

## 3. Installation auf einem Server (empfohlen)

### Schritt 1 – Server mieten

Miete bei einem Anbieter deiner Wahl einen Linux-Server (oft „VPS“ oder „Cloud-Server“ genannt):

| | Empfehlung |
|---|---|
| Betriebssystem | **Ubuntu 24.04 LTS** (oder Debian 12/13) |
| Größe | mindestens **2 GB RAM, 1 CPU-Kern, 20 GB Speicher** |
| Zugang | Anmeldung als `root` mit Passwort oder SSH-Schlüssel |

Danach bekommst du eine **IP-Adresse** (z. B. `203.0.113.10`), einen Benutzernamen (meist `root`) und ein Passwort.

> [!IMPORTANT]
> Viele Anbieter haben im Kundenbereich eine eigene **Firewall**. Dort müssen diese Ports offen sein:
> **22** (SSH, zum Verbinden), **80** und **443** (Dashboard).

### Schritt 2 – Mit dem Server verbinden

SSH ist eine sichere Fernbedienung für deinen Server. Öffne ein Terminal:

- **Windows:** Startmenü → „Terminal“ (oder „PowerShell“)
- **macOS:** Programme → Dienstprogramme → „Terminal“
- **Linux:** Strg + Alt + T

Tippe diesen Befehl und ersetze die IP-Adresse durch deine:

```bash
ssh root@203.0.113.10
```

Beim ersten Mal fragt SSH, ob du dem Server vertraust: `yes` eintippen, Enter. Dann das Passwort eingeben –
beim Tippen erscheinen **keine Zeichen**, das ist normal.

✅ **Geklappt, wenn** du eine Zeile wie `root@mein-server:~#` siehst. Ab jetzt laufen alle Befehle auf dem Server.

### Schritt 3 – Server aktualisieren

```bash
apt-get update && apt-get upgrade -y
```

Das bringt das System auf den neuesten Stand und dauert 1–5 Minuten. Erscheint dabei ein blaues Fenster mit einer
Frage, drücke einfach **Enter** – damit gilt die vorgeschlagene Antwort.

> [!NOTE]
> Endet deine Zeile mit `$` statt `#`, bist du nicht als `root` angemeldet. Dann setze vor jeden Befehl
> in Schritt 3 und 4, der mit `apt-get` oder `./install.sh` beginnt, ein `sudo ` – zum Beispiel `sudo apt-get update`.

### Schritt 4 – Tulipa herunterladen und installieren

Führe die drei Befehle nacheinander aus:

```bash
apt-get install -y git
```

```bash
git clone https://github.com/timur-manjosov/tulipa.git && cd tulipa
```

```bash
./install.sh
```

Der Installer installiert Docker automatisch aus der offiziellen Docker-Quelle, falls es fehlt (1–3 Minuten).
Vorher prüft er Arbeitsspeicher, Speicherplatz, Ports, Namensauflösung und jede Datenquelle – und bricht bei
echten Hindernissen **vor** jeder Änderung mit einer Erklärung ab.

### Schritt 5 – Fragen des Assistenten beantworten

| Frage | Was du eingibst |
|---|---|
| Sprache | `1` für Deutsch, `2` für Englisch |
| Dashboard-Passwort | mindestens 10 Zeichen, zweimal. Beim Tippen unsichtbar. **Gut merken.** |
| Domain | Einfach **Enter**, wenn du keine hast. Mit Domain siehe [unten](#eigene-domain-und-https-optional). |
| Startkapital, Ziel, Risiko, Chains, Testdauer | **Enter** übernimmt jeweils den Standard. Alles lässt sich später ändern. |

### Schritt 6 – Dashboard öffnen

Am Ende steht groß in Grün:

```
==================================================================
  FERTIG! Dein Dashboard ist erreichbar unter:

      http://203.0.113.10

==================================================================
```

Öffne die Adresse in deinem Browser – auf dem Computer oder dem Handy – und melde dich mit deinem Passwort an.
Davor zeigt der **Selbsttest**: „Bot läuft und ist gesund“, „Schnittstelle antwortet“, „Anmeldeseite wird ausgeliefert“.
Klappt ein Punkt nicht, steht dort „FERTIG – aber mit Problemen“ mit dem nächsten Schritt.

🎉 **Fertig.** Du kannst das Terminal schließen – der Bot läuft auf dem Server weiter.

### Eigene Domain und HTTPS (optional)

Ohne Domain ist die Verbindung unverschlüsselt (`http://`). Das funktioniert, aber mit Domain und HTTPS ist
vor allem dein Passwort besser geschützt. Eine Domain kostet grob 1–15 € pro Jahr.

<details>
<summary><b>So richtest du die Domain ein</b></summary>

1. Melde dich bei dem Anbieter an, bei dem du die Domain gekauft hast.
2. Öffne den Bereich **DNS** (manchmal „DNS-Einstellungen“ oder „Nameserver-Einträge“).
3. Lege einen neuen Eintrag an:
   - **Typ:** `A`
   - **Name / Host:** z. B. `trading` (für `trading.meinname.de`) oder `@` (für `meinname.de`)
   - **Wert / Ziel:** die IP-Adresse deines Servers
4. Speichern. Bis der Eintrag überall bekannt ist, kann es einige Minuten bis wenige Stunden dauern.
5. Gib die Domain im Assistenten ein – oder später auf dem Server:
   ```bash
   cd ~/tulipa && ./tulipa setup
   ```
   Das HTTPS-Zertifikat holt sich Tulipa danach **automatisch und kostenlos**.
</details>

## 4. Installation auf dem eigenen Computer

Im lokalen Modus braucht Tulipa **keine Administratorrechte**, keine Firewall-Änderung und kein HTTPS. Das Dashboard
ist nur auf diesem Computer erreichbar: **http://127.0.0.1:8000**. Der Bot läuft nur, solange der Computer an
und wach ist und Docker läuft.

### 4.1 macOS

1. **Docker Desktop für Mac** von [docker.com](https://www.docker.com/products/docker-desktop/) installieren
   (Apple Silicon oder Intel passend wählen) und einmal starten. Warten, bis der Wal oben in der Menüleiste ruhig ist.
2. **Terminal** öffnen: Programme → Dienstprogramme → Terminal.
3. Git prüfen (fehlt es, bietet macOS die Installation an – bestätigen und danach den Befehl wiederholen):
   ```bash
   git --version
   ```
4. Tulipa herunterladen:
   ```bash
   git clone https://github.com/timur-manjosov/tulipa.git && cd tulipa
   ```
5. Installieren:
   ```bash
   ./install.sh --local
   ```
6. Dashboard öffnen:
   ```bash
   ./tulipa open
   ```

### 4.2 Windows mit WSL2

WSL2 ist ein in Windows eingebautes Linux. Tulipa läuft darin.

1. **Docker Desktop für Windows** von [docker.com](https://www.docker.com/products/docker-desktop/) installieren.
   Beim Einrichten **„Use WSL 2“** wählen.
2. **PowerShell als Administrator** öffnen (Rechtsklick auf Start → „Terminal (Administrator)“ bzw. „Windows PowerShell (Administrator)“) und Ubuntu installieren:
   ```powershell
   wsl --install -d Ubuntu
   ```
   Danach den Computer neu starten. Beim ersten Start von **Ubuntu** (Startmenü) legst du einen Benutzernamen und ein Passwort an.
3. In Docker Desktop: **Settings → Resources → WSL integration** → den Schalter bei **Ubuntu** einschalten → *Apply & restart*.
4. Im Programm **Ubuntu** (nicht in der PowerShell) nacheinander ausführen:
   ```bash
   sudo apt-get update && sudo apt-get install -y git
   ```
   ```bash
   cd ~ && git clone https://github.com/timur-manjosov/tulipa.git && cd tulipa
   ```
   ```bash
   ./install.sh --local
   ```
5. Das Dashboard im normalen Windows-Browser öffnen: **http://127.0.0.1:8000** (oder `./tulipa open`).

> [!NOTE]
> Bleib im Linux-Ordner (`~`). Installiere **nicht** unter `/mnt/c/…` – das ist deutlich langsamer.

### 4.3 Linux-Desktop

1. **Docker Engine** mit Compose-Plugin nach der offiziellen Anleitung installieren:
   [docs.docker.com/engine/install](https://docs.docker.com/engine/install/) (oder Docker Desktop für Linux).
2. Dich selbst zur Gruppe `docker` hinzufügen, danach **ab- und wieder anmelden**:
   ```bash
   sudo usermod -aG docker $USER
   ```
3. Git installieren (Ubuntu/Debian):
   ```bash
   sudo apt-get install -y git
   ```
4. Tulipa herunterladen und installieren:
   ```bash
   git clone https://github.com/timur-manjosov/tulipa.git && cd tulipa
   ```
   ```bash
   ./install.sh --local
   ```
5. Dashboard öffnen:
   ```bash
   ./tulipa open
   ```

<details>
<summary><b>Installer-Optionen für Fortgeschrittene</b></summary>

| Option | Wirkung |
|---|---|
| `--local` | Lokaler Modus: kein Root, keine Firewall, kein HTTPS, nur `http://127.0.0.1:8000` |
| `--yes` | keine Rückfragen (für Skripte) |
| `--generate-password` | zufälliges Passwort erzeugen und am Ende **einmal** anzeigen |
| `--password-stdin` | Passwort aus der Standardeingabe lesen, z. B. `printf '%s\n' "$PW" \| ./install.sh --local --yes --password-stdin` |
| `--domain trading.example.com` | Domain direkt setzen (Server) |
| `--lang de\|en` | Sprache |
| `--capital 500` | Startkapital in € (Spielgeld, Standard 100) |
| `--goal 50` | Gewinnziel netto in € (0 = kein Ziel, Standard 1000) |
| `--goal-days 30` | Zeitraum für das Ziel in Tagen (Standard 30) |
| `--risk vorsichtig\|standard\|mutig` | Risikoprofil (Standard: standard) |
| `--chains solana,base` | Welche Chains beobachtet werden (Standard: alle drei) |
| `--test-days 30` | Testdauer bis zum Abschlussbericht (Standard 30) |
| `--accept-warnings` | Schwere Hinweise (■) der Einordnung ohne Rückfrage bestätigen |

Ohne Optionen fragt der Installer kurz nach (Enter = Standardwert); mit `--yes` gelten die Standardwerte.
Ungültige Werte (z. B. `--capital abc`) brechen **vor** jeder Änderung ab. Ein bestehendes Profil ändert der
Installer nie – dafür gibt es `./tulipa config`.
Beispiel: `./install.sh --local --yes --generate-password --capital 500 --goal 50 --risk vorsichtig`
</details>

## 5. Die ersten Minuten

Direkt nach dem Start ist **noch nicht viel los** – das ist gewollt.

| Zeit nach dem Start | Was du siehst | Bedeutung |
|---|---|---|
| 0–5 Minuten | Ampel **blau „Aufwärmen“** (TUL-108) mit Checkliste | Der Bot lädt Wechselkurs und erste Marktdaten. Nach spätestens 5 Minuten ist das vorbei. |
| erste Minuten | kleine graue oder gelbe Chips an einzelnen Quellen | Eine Quelle antwortet kurz nicht. Der Bot versucht es automatisch erneut. |
| nach einigen Minuten | im **Trichter** erscheinen „gefunden“ und „geprüft“ | In einer Simulation kam der erste Token nach 1–5 Minuten auf die Beobachtungsliste (simuliert, nicht gemessen). |
| erste Stunden | **noch keine Trades** | Die meisten neuen Memecoins fallen durch die Sicherheitsprüfung, oder die Kosten wären zu hoch. |
| jederzeit | gelb „Internetverbindung des Servers gestört“ (TUL-107) | Mehrere Quellen gleichzeitig weg – meist liegt es am Internet des Rechners. `./tulipa doctor` |

Warum so wenige Trades? Bei Positionen von etwa 2 € machen Netzwerkgebühren – vor allem auf **Ethereum** – fast
jeden Trade unrentabel. Der Bot rechnet bei jedem Signal mit dem **aktuellen** Gaspreis nach und lehnt solche Trades
ab. Auf der Seite **Agenten** steht für jeden Token, warum. Leere Felder zeigen „–“; es werden nie Beispielwerte angezeigt.

Im Terminal siehst du den Stand jederzeit mit `./tulipa status`:

```
Y NOT AI TRADING  ·  Nur Paper-Trading (Spielgeld)
● Ampel: Blau – Aufwärmen – 2 von 4 Schritten erledigt.
  Läuft seit 0 min

💶 Frei: 100.00 €  ·  investiert: 0.00 €  ·  abgeschlossene Trades: 0  ·  Testphase Tag 1

Trichter (letzte Stunde)
  gefunden 0 → geprüft 0 → beobachtet 0 → gekauft 0   (0.0 Prüfungen/h)
```

## 6. Das Dashboard

Die Navigation hat drei Gruppen: **Überblick** (Cockpit, Handel, Chains), **Mein Lauf** (Ziel, Bericht, Vorschläge,
Einstellungen) und **System** (Agenten, Sicherheit, Live-Logs) – plus Hilfe & Glossar. Auf dem Handy stehen Cockpit,
Handel, Ziel und Sicherheit unten; alles andere liegt hinter **„Mehr“**.

| Seite | Was du dort siehst |
|---|---|
| **Cockpit** | Ampel mit einem Satz, warum · Kapital und Kapitalkurve · **Trichter** gefunden → geprüft → beobachtet → blockiert → gekauft · offene Positionen · Aktivitäten · Datenquellen. Zweite Ebene **Kennzahlen**: Gewinn/Verlust heute und gesamt, Trefferquote, Fortschritt der Testphase. |
| **Handel** | Offene Positionen als Karten; abgeschlossene Trades als Tabelle mit Filter Alle/Gewinne/Verluste und Detailansicht. |
| **Chains** | Solana, Ethereum und Base im Vergleich: Bewegung, Liquidität, Gebühren. |
| **Ziel** | Dein Ziel – nüchtern gerechnet, mit der nötigen Rendite. |
| **Bericht** | Zwischenstand und nach der Testphase der Abschlussbericht zum Herunterladen oder Drucken. |
| **Vorschläge** | Verbesserungen für die Strategien. Nichts ändert sich ohne deinen Klick auf „Freigeben“. |
| **Einstellungen** | Testlauf, Risikoprofil mit Einordnung, Aussehen, Sprache, optionale Keys, Passwort. |
| **Agenten** | Was jeder Agent gerade tut und welche Token gefunden, akzeptiert oder abgelehnt wurden – **mit Begründung**. |
| **Sicherheit** | Zustand, großer **Not-Aus-Knopf**, Tagesverlust und Tagesbudget, aktuelle Warnungen. |
| **Live-Logs** | Alles, was passiert, live – mit Filter und Pause. |

<p align="center">
  <img src="docs/screenshots/agents.png" width="600" alt="Agenten-Seite, dunkles Design (simulierte Marktdaten)">
  <img src="docs/screenshots/mobile-cockpit.png" width="200" alt="Cockpit auf dem Handy (simulierte Marktdaten)"><br>
  <sub>Agenten (dunkel) und Cockpit auf dem Handy – Bildschirmfotos mit simulierten Marktdaten</sub>
</p>

**Aussehen:** Standard ist **System** – das Dashboard folgt der Einstellung deines Geräts. Umschalten kannst du oben
rechts (auf dem Handy unter „Mehr“) oder unter **Einstellungen → Aussehen**. Beide Designs erfüllen die
Kontrastregeln (WCAG 2.2 AA), Bedeutung steht nie nur in Farbe, und mit „Bewegung reduzieren“ gibt es keine Animationen.
Der Bericht druckt immer hell.

### Sicherheitsregeln und Not-Aus

Diese Regeln kann niemand umgehen, auch kein Agent. Die Zahlen gelten für das Profil „Standard“ und sind
[einstellbar](#7-einstellungen-kapital-ziel-risiko).

- höchstens **0,25 %** geplanter Verlust pro Trade und **2 %** des Kapitals pro Position
- **1 % Tagesverlust** → bis Mitternacht (Berliner Zeit) keine neuen Trades. *Das ist eine Stopp-Schwelle, keine
  Garantie – durch Slippage und Kurslücken kann der Verlust etwas größer sein.*
- Pflicht-Stop-Loss, kein Nachkaufen von Verlierern, mindestens **2 : 1** Chance zu Risiko **nach** allen Kosten
- kein Trade bei veralteten, unvollständigen oder widersprüchlichen Daten, unklaren Gebühren oder fehlendem Wechselkurs

<p align="center"><img src="docs/screenshots/safety.png" width="700" alt="Seite Sicherheit mit Not-Aus-Knopf (simulierte Marktdaten)"><br><sub>Seite Sicherheit – Bildschirmfoto mit simulierten Marktdaten</sub></p>

**Not-Aus:** Der große rote Knopf auf der Seite **Sicherheit** stoppt sofort alle neuen Trades – ein Klick und eine
Rückfrage. Aufgehoben wird er **nur von Hand**, ebenfalls mit Bestätigung. Offene Positionen werden weiter überwacht
und über ihren Stop-Loss geschützt. Im Terminal: `./tulipa killswitch on` bzw. `./tulipa killswitch off`.

## 7. Einstellungen: Kapital, Ziel, Risiko

Du änderst alles im Dashboard unter **Einstellungen** oder im Terminal mit `./tulipa config`.

| Einstellung | Standard | Wirkt |
|---|---|---|
| Startkapital (Spielgeld) | 100 € | nur mit **neuem Testlauf**: `./tulipa newrun --capital 500` |
| Gewinnziel (netto) und Zeitraum | 1.000 € in 30 Tagen | sofort (0 = kein Ziel) |
| Testdauer | 30 Tage | sofort |
| Risikoprofil | „Standard“ | sofort |
| Chains | Solana, Ethereum, Base | nach Neustart (passiert automatisch) |

**Die drei Risikoprofile bei 100 € Startkapital** (gerechnet, nicht gemessen):

| | Vorsichtig | Standard | Mutig |
|---|---|---|---|
| Risiko pro Trade / Positionsgröße | 0,1 % / 1 % | 0,25 % / 2 % | 0,5 % / 5 % |
| größte Position | ≈ 0,97 € | 2,00 € | ≈ 4,85 € |
| Verlust, wenn der Stop greift | ≈ 0,10 € | ≈ 0,23 € | ≈ 0,50 € |
| Tagesgrenze | 0,50 € | 1,00 € | 3,00 € |
| offene Positionen | 3 | 5 | 8 |
| handelbar ab ≈ | 51,50 € | 25 € | 10,30 € |

**Die Einordnung** rechnet bei jeder Änderung nach, ob deine Werte zusammenpassen – und **verbietet nichts**:
✓ passt · ℹ Hinweis · ▲ Warnung · ■ schwerer Hinweis (muss einmal bestätigt werden).
Beispiel: Aus 100 € sollen in 30 Tagen 1.100 € werden. Bei 5 Trades pro Tag bräuchte Tulipa dafür eine Trefferquote
von **203 %** – unmöglich. Realistischer wäre z. B. +20 € (≈ 39 % Treffer). Formeln, Grenzen und weitere Beispiele:
[docs/CONFIGURATION.md](docs/CONFIGURATION.md).

## 8. Alltag: die wichtigsten Befehle

Verbinde dich mit dem Server (`ssh root@DEINE-IP`) bzw. öffne auf deinem Computer ein Terminal und wechsle in den Tulipa-Ordner:

```bash
cd ~/tulipa
```

Am einfachsten: nur `./tulipa` eingeben – dann erscheint ein **nummeriertes Menü** mit allen Aktionen.

| Ich möchte … | Befehl |
|---|---|
| sehen, wie es läuft | `./tulipa status` |
| zusehen, live im Terminal (beenden mit `q`) | `./tulipa watch` |
| das Dashboard öffnen | `./tulipa open` |
| prüfen lassen, ob alles in Ordnung ist | `./tulipa doctor` |
| **auf die neueste Version aktualisieren** | `./tulipa update` |
| die installierte Version sehen | `./tulipa version` |
| jetzt eine Sicherung machen (passiert auch täglich automatisch) | `./tulipa backup` |
| eine Sicherung zurückspielen | `./tulipa restore` |
| anhalten / starten / neu starten | `./tulipa stop` · `./tulipa start` · `./tulipa restart` |
| mitlesen, was passiert (beenden mit Strg + C) | `./tulipa logs` |
| das Passwort ändern | `./tulipa password` |
| Sprache oder Domain ändern | `./tulipa setup` |
| Einstellungen ändern | `./tulipa config` (auch `config show`, `config check`, `config history`) |
| einen neuen Testlauf starten | `./tulipa newrun --capital 500` |
| **sofort alle neuen Trades stoppen** | `./tulipa killswitch on` |
| den Not-Aus aufheben (mit Rückfrage) | `./tulipa killswitch off` |

**Updates:** `./tulipa update` macht zuerst eine Sicherung, lädt dann die neue Version, prüft bis zu 90 Sekunden,
ob sie gesund startet, und **rollt bei Problemen automatisch zurück**. Danach zeigt es, was neu ist.

**Wo liegen meine Daten?** Server: im Ordner `~/tulipa/data/` (Sicherungen in `data/app/backups/`).
Eigener Computer: in einem Docker-Volume; `./tulipa backup` legt zusätzlich eine Kopie in `~/tulipa/backups/` ab.

<details>
<summary><b>Tulipa wieder entfernen</b></summary>

> [!CAUTION]
> Das löscht alle Daten von Tulipa, auch Sicherungen im Tulipa-Ordner. Kopiere vorher, was du behalten willst.

```bash
cd ~/tulipa && docker compose down --volumes
```

```bash
cd ~ && rm -rf tulipa
```

Auf einem Server als normaler Benutzer: vor beide Befehle `sudo ` setzen. Docker selbst bleibt installiert.
</details>

## 9. Probleme lösen

**Immer zuerst:**

```bash
cd ~/tulipa && ./tulipa doctor
```

Der Doctor prüft Docker, die Dienste, Ports, Domain, Namensauflösung, jede Datenquelle, Datenbank, Speicherplatz,
Arbeitsspeicher und Uhrzeit. Jeder Punkt bekommt ✅, ⚠️ oder ❌ – und darunter steht, was zu tun ist.

**Die häufigsten Fälle**

| Problem | Lösung |
|---|---|
| Die Seite ist nicht erreichbar | `./tulipa doctor`. Läuft ein Dienst nicht: `./tulipa start`. Beim Server-Anbieter die Ports **80** und **443** in der Firewall freigeben. Lokal: läuft Docker Desktop? |
| Passwort vergessen | Auf dem Server bzw. Computer: `./tulipa password` |
| Domain eingerichtet, aber kein HTTPS | Der A-Eintrag zeigt noch nicht auf den Server. `./tulipa doctor` zeigt, wohin er zeigt. Korrigieren, warten, `./tulipa restart`. |
| Seit Stunden keine Trades | Normal bei Memecoins. Seite **Agenten** zeigt, warum Token abgelehnt wurden; Seite **Sicherheit**, ob eine Sperre aktiv ist. |
| Update fehlgeschlagen | `git status` zeigt von Hand geänderte Dateien; `git checkout -- .` setzt sie zurück (Daten und `.env` bleiben). Dann erneut `./tulipa update`. |
| Festplatte fast voll | `docker system prune` (fragt vorher nach) und alte Sicherungen in `~/tulipa/data/app/backups` löschen. |

<details>
<summary><b>Alle Meldungscodes (TUL-…) auf einen Blick</b></summary>

Die Codes sind überall dieselben: im Dashboard, in den Logs und hier. Ausführliche Erklärungen: [docs/TROUBLESHOOTING.md](docs/TROUBLESHOOTING.md).

| Code | Meldung | Was tun? |
|---|---|---|
| TUL-101 | Datenquelle nicht erreichbar | Meist von selbst in Minuten erledigt. Hält es an: `./tulipa doctor`. |
| TUL-102 | Abfrage-Limit erreicht | Nichts – der Bot wartet. Optional kostenlosen CoinGecko-Demo-Key unter Einstellungen eintragen. |
| TUL-103 | Veraltete Marktdaten | Warten. Länger als 30 Minuten: `./tulipa doctor`. |
| TUL-104 | Widersprüchliche Daten | Nichts. Passiert bei sehr jungen Token öfter; der Bot handelt dann absichtlich nicht. |
| TUL-105 | Wechselkurs nicht verfügbar | Meist nur kurz. Dauert es länger: `./tulipa doctor`. |
| TUL-106 | Gebühren unklar | Nichts – der Bot versucht es automatisch erneut. |
| TUL-107 | Internetverbindung des Servers gestört | Internet des Rechners prüfen, `./tulipa doctor`; bei WSL2/VPN neu verbinden. |
| TUL-108 | Aufwärmphase | Nichts. Normal nach dem Start, höchstens 5 Minuten. |
| TUL-201 | Keine passenden Token gefunden | Nichts. Seite **Agenten** zeigt die Gründe. |
| TUL-301 | Not-Aus aktiv | Seite **Sicherheit** → „Not-Aus aufheben“ oder `./tulipa killswitch off`. |
| TUL-302 | Tagesverlustgrenze erreicht | Nichts. Um Mitternacht (Berliner Zeit) hebt sich die Sperre auf. |
| TUL-303 | Automatischer Sicherheitsstopp | `./tulipa doctor`, dann auf der Seite **Sicherheit** aufheben. |
| TUL-304 | Datenausfall – Handel pausiert | Nichts. Hält es Stunden an: `./tulipa doctor`. |
| TUL-401 | Festplatte fast voll | `docker system prune`, alte Sicherungen löschen, `./tulipa doctor`. |
| TUL-402 | Neustart erkannt | Nichts – alles wurde wiederhergestellt. Bei häufigen Neustarts: `./tulipa logs`. |
| TUL-403 | Datenbankfehler | `./tulipa doctor`; notfalls `./tulipa restore`. |
| TUL-404 | Sicherung fehlgeschlagen | Speicherplatz prüfen, dann `./tulipa backup`. |
| TUL-501 | 30-Tage-Bericht fertig | Seite **Bericht** öffnen. Nichts zu reparieren. |
| TUL-601 | Anmeldung gesperrt | 15 Minuten warten. Passwort vergessen? `./tulipa password`. |
| TUL-602 | Kein Passwort gesetzt | `./tulipa password` |
| TUL-701 | Gespeicherte Einstellung ungültig | `./tulipa config show`, dann neu speichern (`./tulipa config` oder Dashboard). |
| TUL-702 | Neuer Testlauf gestartet | Nichts. Frühere Läufe stehen im Bericht. |
| TUL-703 | Neustart nötig | `./tulipa restart` |
| TUL-704 | Startkapital nur mit neuem Testlauf änderbar | `./tulipa newrun --capital 500` oder Einstellungen → „Neuen Testlauf starten“. |
| TUL-705 | Ungültige Eingabe | Wert korrigieren – die erlaubte Spanne steht neben dem Feld. |
| TUL-901 | Unerwarteter Fehler | Tritt es öfter auf: `./tulipa logs` und `./tulipa doctor`. |
</details>

Nicht gelöst? Lege ein [Issue](https://github.com/timur-manjosov/tulipa/issues) an und füge die Ausgabe von
`./tulipa doctor` bei.

## 10. Häufige Fragen

<details>
<summary><b>Kann Tulipa echtes Geld verlieren?</b></summary>

Nein. Tulipa hat keinen Live-Modus, keine Wallet und keine privaten Schlüssel. Ein automatischer Test stellt
sicher, dass im Code keine Funktionen zum Signieren oder Senden von Transaktionen vorkommen.
</details>

<details>
<summary><b>Brauche ich Programmierkenntnisse?</b></summary>

Nein. Du musst nur Befehle kopieren, einfügen und mit Enter bestätigen. Alles Weitere passiert im Dashboard.
</details>

<details>
<summary><b>Brauche ich API-Keys oder Konten bei Börsen?</b></summary>

Nein. Alle Datenquellen (u. a. DexScreener, GeckoTerminal, GoPlus, RugCheck, Honeypot.is, EZB-Wechselkurs) sind kostenlos
und funktionieren ohne Key. Optional kannst du einen kostenlosen CoinGecko-Demo-Key für höhere Limits eintragen.
Liste und Limits: [docs/DATA_SOURCES.md](docs/DATA_SOURCES.md).
</details>

<details>
<summary><b>Läuft der Bot weiter, wenn ich das Terminal schließe?</b></summary>

Ja. Tulipa läuft im Hintergrund in Docker. Auf einem Server läuft es rund um die Uhr und startet nach einem
Neustart des Servers von selbst. Auf deinem Computer pausiert es, wenn der Computer schläft oder Docker beendet wird.
</details>

<details>
<summary><b>Was passiert mit meinen Daten bei einem Update?</b></summary>

Sie bleiben erhalten. `./tulipa update` sichert vorher die Datenbank und rollt bei Problemen automatisch zurück.
</details>

<details>
<summary><b>Sendet Tulipa Daten an Dritte?</b></summary>

Nein. Es gibt keine Telemetrie und keine Werbung. Tulipa ruft nur die Datenquellen lesend ab. Auch die Schrift wird
lokal ausgeliefert – keine Anfragen an Google oder andere Server.
</details>

## 11. Glossar

<details>
<summary><b>Fachbegriffe in einem Satz erklärt</b></summary>

| Begriff | Erklärung in einem Satz |
|---|---|
| **Paper-Trading** | Handeln mit Spielgeld: Kauf und Verkauf werden nur simuliert, echtes Geld wird nie bewegt. |
| **Slippage** | Der Unterschied zwischen dem erwarteten Preis und dem Preis, zu dem ein Kauf oder Verkauf tatsächlich ausgeführt wird. |
| **Price Impact** | Wie stark der eigene Kauf oder Verkauf den Preis im Pool verschiebt – je weniger Liquidität, desto größer. |
| **Spread** | Die Lücke zwischen Kauf- und Verkaufspreis, die man bei jedem Trade verliert. |
| **Netzwerkgebühr / Priority Fee** | Die Gebühr der Blockchain pro Transaktion bzw. ein Aufpreis, damit sie schneller ausgeführt wird. |
| **Liquidität** | Wie viel Geld im Handels-Pool liegt – mehr Liquidität bedeutet stabilere Preise. |
| **Drawdown** | Der größte Rückgang des Kapitals von einem Höchststand bis zum folgenden Tiefpunkt. |
| **Profit Factor** | Summe aller Gewinne geteilt durch Summe aller Verluste – über 1 bedeutet unterm Strich Gewinn. |
| **Win Rate / Trefferquote** | Anteil der Trades, die mit Gewinn geschlossen wurden. |
| **Stop-Loss / Take-Profit** | Fester Preis, bei dem automatisch mit begrenztem Verlust bzw. mit Gewinn verkauft wird. |
| **Chance-Risiko-Verhältnis** | Möglicher Gewinn im Verhältnis zum möglichen Verlust – Tulipa verlangt mindestens 2:1 nach Kosten. |
| **Honeypot** | Ein Betrugs-Token, den man kaufen, aber nicht wieder verkaufen kann. |
| **Rug Pull** | Die Entwickler ziehen plötzlich die Liquidität ab – der Token wird praktisch wertlos. |
| **Pump-and-Dump** | Der Preis wird künstlich hochgetrieben, damit Insider teuer an Nachzügler verkaufen können. |
| **Mint-/Freeze-Authority** | Das Recht, neue Token zu erzeugen bzw. fremde Guthaben einzufrieren (Solana). |
| **Kill-Switch / Not-Aus** | Ein Schalter, der sofort alle neuen Trades stoppt. |
| **Score** | Bewertung 0–100 aus Momentum, Kaufdruck, Volumen, Liquidität und Volatilität – ein hoher Score allein löst nie einen Trade aus. |
| **Backtest** | Eine Strategie wird an alten Kursdaten ausprobiert – nur ein grober Hinweis, keine Garantie. |
| **MEV / Sniper-Bots** | Andere Bots, die Transaktionen vorziehen, um Gewinn zu machen – kostet im echten Handel Geld, im Paper-Trading nicht. |
| **Docker** | Ein Programm, das Tulipa in einem abgeschlossenen „Container“ laufen lässt – so funktioniert es überall gleich. |
| **SSH** | Eine verschlüsselte Verbindung, mit der du Befehle auf deinem Server ausführst. |
</details>

## 12. Für Entwickler und weitere Dokumente

| Dokument | Inhalt |
|---|---|
| [docs/DEVELOPMENT.md](docs/DEVELOPMENT.md) | Architektur, lokale Entwicklung, Tests, Messwerkzeuge, Release |
| [docs/TROUBLESHOOTING.md](docs/TROUBLESHOOTING.md) | Alle Probleme und Meldungscodes ausführlich |
| [docs/CONFIGURATION.md](docs/CONFIGURATION.md) | Alle Einstellungen, Grenzen und die Formeln der Einordnung |
| [docs/TEST_PHASE.md](docs/TEST_PHASE.md) | Ablauf der Testphase und des Abschlussberichts |
| [docs/DATA_SOURCES.md](docs/DATA_SOURCES.md) | Datenquellen mit Limits und Prüfdatum |
| [docs/DESIGN.md](docs/DESIGN.md) | Design-System, Farben, Kontraste, Barrierefreiheit |
| [docs/PERFORMANCE.md](docs/PERFORMANCE.md) | Messwerte und Simulationen |
| [docs/DECISIONS.md](docs/DECISIONS.md) | Architektur- und Produktentscheidungen |
| [docs/THIRD_PARTY.md](docs/THIRD_PARTY.md) | Verwendete Bibliotheken und Lizenzen |
| [CHANGELOG.md](CHANGELOG.md) | Was sich in welcher Version geändert hat |

---

<p align="center"><sub>Y NOT AI TRADING · powered by Tulipa · MIT-Lizenz · <b>Nur Paper-Trading – keine Finanzberatung.</b></sub></p>
