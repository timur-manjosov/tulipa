<p align="center"><img src="frontend/public/logo.svg" width="88" alt="Y NOT Logo"></p>

<h1 align="center">Tulipa</h1>
<p align="center"><b>Y NOT AI TRADING</b> – ein Memecoin-Paper-Trading-Bot für Solana, Ethereum und Base<br>mit einem einfachen Dashboard. Nur virtuelles Geld.</p>

<p align="center">
  🇩🇪 Deutsch · <a href="README.en.md">🇬🇧 English</a><br><br>
  <a href="https://github.com/timur-manjosov/tulipa/actions/workflows/ci.yml"><img src="https://github.com/timur-manjosov/tulipa/actions/workflows/ci.yml/badge.svg" alt="CI"></a>
  <img src="https://img.shields.io/badge/Modus-nur%20Paper--Trading-43d6a0" alt="Nur Paper-Trading">
  <img src="https://img.shields.io/badge/Lizenz-MIT-7a7cff" alt="MIT">
</p>

---

> [!WARNING]
> **Nur Spielgeld. Keine Finanzberatung.**
> Tulipa handelt ausschließlich mit **virtuellem Geld** (Standard: 100 €, einstellbar). Es gibt keinen Live-Modus, keine Wallet
> und keine echten Käufe. Paper-Ergebnisse sind **optimistischer als echter Handel** (Sniper-Bots, MEV,
> Verzögerungen) und **beweisen nicht**, dass eine Strategie mit echtem Geld funktioniert.

## Inhalt

1. [Was ist das?](#1-was-ist-das)
2. [Schnellstart in 3 Schritten](#2-schnellstart-in-3-schritten)
3. [Wo soll Tulipa laufen?](#3-wo-soll-tulipa-laufen) – [Server](#31-server-empfohlen-für-247) · [Linux-Desktop](#32-linux-desktop) · [Windows (WSL2)](#33-windows-mit-wsl2) · [macOS](#34-macos)
4. [So sieht es aus, wenn es geklappt hat](#4-so-sieht-es-aus-wenn-es-geklappt-hat)
5. [Erste Schritte im Dashboard](#5-erste-schritte-im-dashboard) – [Einstellungen & Einordnung](#einstellungen--einordnung)
6. [Alltag: die wichtigsten Befehle](#6-alltag-die-wichtigsten-befehle)
7. [Probleme lösen (FAQ)](#7-probleme-lösen)
8. [Glossar](#8-glossar)
9. [Für Entwickler](#9-für-entwickler)

---

## 1. Was ist das?

Tulipa ist ein Programm, das auf deinem eigenen Server oder Computer läuft. Es sucht rund um die Uhr nach neuen
Memecoins auf drei Blockchains (Solana, Ethereum, Base), prüft sie auf typische Betrugsmuster und
**simuliert** Käufe und Verkäufe – mit realistischen Gebühren, aber nur mit Spielgeld.
Im Dashboard „Y NOT AI TRADING“ siehst du jederzeit, was der Bot tut, warum er es tut und wie gut
(oder schlecht) es läuft.

<p align="center"><img src="docs/screenshots/cockpit-light.png" width="425" alt="Cockpit, helles Design (simulierte Marktdaten)"> <img src="docs/screenshots/cockpit-dark.png" width="425" alt="Cockpit, dunkles Design (simulierte Marktdaten)"><br><sub>Cockpit hell und dunkel – Bildschirmfotos mit simulierten Marktdaten</sub></p>

**Wichtig zu wissen:**

- Es gibt **sechs „Agenten“**. Das sind feste, nachvollziehbare Regeln – keine KI-Sprachmodelle. Nichts davon kostet Geld.
- Es wird **kein einziger API-Key** benötigt. Alle Datenquellen sind kostenlos.
- Der Bot ändert seine Strategie **nie selbst**. Verbesserungen sind nur Vorschläge, die du per Klick freigibst.
- Startkapital, Ziel, Risikoprofil, Chains und Testdauer stellst du selbst ein (Standard: 100 €, Ziel 1.000 € in 30 Tagen, Risikoprofil „Standard“, alle drei Chains, 30 Tage). Unrealistische Kombinationen werden **vorgerechnet, nicht verboten** – siehe [Einstellungen & Einordnung](#einstellungen--einordnung).
- Nach der **Testphase** (Standard: 30 Tage) bekommst du automatisch einen ehrlichen Bericht. Danach läuft der Bot einfach weiter – weiterhin nur mit Spielgeld.

## 2. Schnellstart in 3 Schritten

| | Server (rund um die Uhr) | Eigener Computer (lokal) |
|---|---|---|
| **1. Vorbereiten** | Linux-Server mit Ubuntu 24.04 oder Debian 12/13 mieten, per SSH verbinden ([Anleitung](#31-server-empfohlen-für-247)) | Docker installieren: [Linux](#32-linux-desktop) · [Windows/WSL2](#33-windows-mit-wsl2) · [macOS](#34-macos) |
| **2. Installieren** | Befehl A (unten) kopieren, einfügen, Enter | Befehl B (unten) kopieren, einfügen, Enter |
| **3. Öffnen** | Die angezeigte Adresse im Browser öffnen, mit deinem Passwort anmelden | `./tulipa open` oder http://127.0.0.1:8000 öffnen |

**Befehl A – Server:**

```bash
S=$([ "$(id -u)" -eq 0 ] || echo sudo); $S apt-get -o DPkg::Lock::Timeout=300 update && $S apt-get -o DPkg::Lock::Timeout=300 install -y git && git clone https://github.com/timur-manjosov/tulipa.git && cd tulipa && $S ./install.sh
```

**Befehl B – eigener Computer** (Docker muss laufen, kein Root nötig):

```bash
git clone https://github.com/timur-manjosov/tulipa.git && cd tulipa && ./install.sh --local
```

Der Installer prüft vorher Arbeitsspeicher, Speicherplatz, Ports, Namensauflösung und jede Datenquelle
(✅/⚠️/❌ mit Antwortzeit) und bricht bei echten Hindernissen **vor** der Installation mit einer Erklärung ab.
Dann lädt er das fertige Programm (oder baut es selbst, falls das nicht klappt), startet es und testet es.

<details>
<summary><b>Optionen für Fortgeschrittene</b></summary>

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

Ohne diese Optionen fragt der Installer im Terminal kurz nach (Enter = Standardwert); mit `--yes` gelten die Standardwerte – genau wie in Version 1.1. Ungültige Werte (z. B. `--capital abc`) brechen **vor** jeder Änderung ab. Ein bestehendes Profil ändert der Installer nie; dafür gibt es `./tulipa config`. Beispiel: `./install.sh --local --yes --capital 500 --goal 50 --risk vorsichtig`
</details>

## 3. Wo soll Tulipa laufen?

| Plattform | Modus | Stand in v1.1.0 |
|---|---|---|
| Ubuntu 24.04 / Debian 12/13 Server (x86-64) | Server | **empfohlen.** Server-Pfad des Installers mit `bash -n` und ShellCheck geprüft; in v1.1.0 **nicht** auf einem echten Server neu getestet. |
| Linux-Desktop (x86-64) | lokal | **getestet:** Installation, Status, Sicherung, Wiederherstellung, Update und automatisches Zurückrollen automatisiert unter Ubuntu 24.04 mit Docker. |
| Windows 10/11 mit WSL2 + Docker Desktop | lokal | **nicht geprüft.** WSL-Erkennung und Browser-Öffnen sind eingebaut, aber ungetestet. |
| macOS (Apple Silicon / Intel) + Docker Desktop | lokal | **nicht geprüft.** Skripte sind für die macOS-Bash 3.2 geschrieben, aber nicht auf einem Mac getestet. |
| ARM64-Server (z. B. Raspberry Pi 4/5 mit 64-Bit-OS) | Server/lokal | **nicht geprüft.** Ein ARM64-Programm wird mitgebaut. |

**Server oder eigener Computer?** Der Bot arbeitet nur, solange der Rechner läuft. Auf einem Server läuft er
rund um die Uhr; auf dem eigenen Computer pausiert er, wenn du ihn zuklappst oder ausschaltest. Die 30-Tage-Testphase
ist für einen Server gedacht.

### 3.1 Server (empfohlen für 24/7)

| | |
|---|---|
| **Linux-Server** (zur Miete, „VPS“ oder „Cloud-Server“) | **Ubuntu 24.04** oder **Debian 12/13**. Mindestens **2 GB RAM, 1 CPU-Kern, 20 GB Speicher**. |
| **Optional: eine eigene Domain** | z. B. `trading.meinname.de`. Damit wird die Verbindung automatisch verschlüsselt (HTTPS). |
| **Einen Computer mit Internet** | Windows, macOS oder Linux – nur um dich mit dem Server zu verbinden. |

**Was kostet das ungefähr?** Ein kleiner Server mit 2 GB RAM kostet bei üblichen Anbietern grob
**4–10 € pro Monat**. Eine Domain kostet grob **1–15 € pro Jahr**. Tulipa selbst ist kostenlos
(MIT-Lizenz) und braucht keine kostenpflichtigen Dienste.

**Schritt 1: Server mieten.** Miete einen Server mit **Ubuntu 24.04** (oder Debian 12/13). Du bekommst die
**IP-Adresse** (z. B. `203.0.113.10`), einen **Benutzernamen** (meist `root`) und ein **Passwort** (oder du hinterlegst einen SSH-Schlüssel).

**Schritt 2: Mit dem Server verbinden (SSH).** SSH ist eine sichere „Fernbedienung“ für den Server.
Öffne auf Windows „Terminal“ (oder „PowerShell“), auf macOS Programme → Dienstprogramme → „Terminal“, auf Linux ein Terminal (Strg + Alt + T). Ersetze die IP-Adresse durch deine:

```
ssh root@203.0.113.10
```

Beim ersten Mal `yes` eintippen und Enter drücken. Dann das Passwort eingeben (beim Tippen siehst du **keine Zeichen** – das ist normal).

✅ **Geklappt, wenn:** du eine Zeile wie `root@mein-server:~#` siehst.

> 💡 **Kopieren und Einfügen im Terminal:** Windows: Rechtsklick fügt ein. macOS: Cmd + V. Linux: Strg + Umschalt + V.

**Schritt 3: Befehl A ausführen** (siehe [Schnellstart](#2-schnellstart-in-3-schritten)). Falls Docker fehlt, wird es
automatisch aus der **offiziellen Docker-Quelle** installiert (1–3 Minuten). Der Assistent fragt nach Sprache,
**Dashboard-Passwort** (mindestens 10 Zeichen, beim Tippen unsichtbar) und **Domain** (optional – einfach Enter, wenn du keine hast).

<details>
<summary><b>Ich habe eine Domain – wie richte ich sie ein?</b></summary>

1. Melde dich bei dem Anbieter an, bei dem du die Domain gekauft hast.
2. Suche den Bereich **DNS**, **DNS-Einstellungen** oder **Nameserver-Einträge**.
3. Lege einen neuen Eintrag an:
   - **Typ:** `A`
   - **Name / Host:** z. B. `trading` (für `trading.meinname.de`) oder `@` (für `meinname.de`)
   - **Wert / Ziel / IP-Adresse:** die IP-Adresse deines Servers
4. Speichern. Es kann einige Minuten bis wenige Stunden dauern, bis der Eintrag überall bekannt ist.
5. Gib die Domain im Assistenten ein (oder später mit `./tulipa setup`). Das HTTPS-Zertifikat holt sich
   Tulipa danach **automatisch und kostenlos**.
</details>

> ⚠️ **Ohne Domain** ist die Verbindung unverschlüsselt (http). Das funktioniert, aber mit Domain +
> HTTPS ist es sicherer – vor allem für dein Passwort.

### 3.2 Linux-Desktop

1. Docker installieren: entweder **Docker Engine** mit Compose-Plugin nach der offiziellen Anleitung
   ([docs.docker.com/engine/install](https://docs.docker.com/engine/install/)) oder **Docker Desktop**.
2. Bei Docker Engine dich selbst zur Gruppe `docker` hinzufügen, dann ab- und wieder anmelden:
   ```bash
   sudo usermod -aG docker $USER
   ```
3. `git` installieren (z. B. `sudo apt-get install git`) und **Befehl B** ausführen.

### 3.3 Windows mit WSL2

1. **Docker Desktop für Windows** installieren und beim Einrichten „WSL 2“ verwenden.
2. Eine Linux-Umgebung installieren: PowerShell öffnen und `wsl --install -d Ubuntu` eingeben, danach neu starten.
3. In Docker Desktop: *Settings → Resources → WSL integration* → bei **Ubuntu** den Schalter einschalten.
4. Das Programm **Ubuntu** im Startmenü öffnen und dort **Befehl B** ausführen. Wichtig: im Linux-Ordner
   (`~`) bleiben, **nicht** unter `/mnt/c/…` installieren – das ist deutlich langsamer.
5. Das Dashboard öffnest du im normalen Windows-Browser unter http://127.0.0.1:8000 (oder `./tulipa open`).

Der Bot läuft nur, solange Windows an ist und Docker Desktop läuft.

### 3.4 macOS

1. **Docker Desktop für Mac** installieren (Apple Silicon oder Intel) und einmal starten.
2. Programme → Dienstprogramme → **Terminal** öffnen. Fehlt `git`, bietet macOS beim ersten `git`-Befehl die Installation an.
3. **Befehl B** ausführen. Das Dashboard öffnet `./tulipa open` im Standard-Browser.

Der Bot läuft nur, solange der Mac wach ist und Docker Desktop läuft.

## 4. So sieht es aus, wenn es geklappt hat

Am Ende der Installation steht groß in Grün (Beispiel aus einem echten Testlauf im lokalen Modus):

```
==================================================================
  FERTIG! Dein Dashboard ist erreichbar unter:

      http://127.0.0.1:8000

==================================================================

• Öffne die Adresse im Browser und melde dich mit deinem Passwort an.
• In den ersten Minuten ist die Ampel blau (Aufwärmen) – das ist normal.
• In den ersten Stunden ist es normal, dass noch keine Trades passieren.
• Live-Ansicht im Terminal: ./tulipa watch     Hilfe: ./tulipa doctor     Menü: ./tulipa
```

Auf einem Server steht dort `https://deine-domain` bzw. `http://<IP-Adresse>`. Davor zeigt der
**Abschluss-Selbsttest**: „Bot läuft und ist gesund“, „Schnittstelle antwortet“, „Anmeldeseite wird ausgeliefert“.
Klappt ein Punkt nicht, steht dort „FERTIG – aber mit Problemen“ mit dem nächsten Schritt.

### Was ist in den ersten Minuten normal?

| Zeit nach dem Start | Was du siehst | Bedeutung |
|---|---|---|
| 0–5 Minuten | Ampel **blau „Aufwärmen“** (TUL-108) mit Checkliste: Wechselkurs, Datenquellen, erste Suche, erste Marktdaten | Der Bot sammelt Startdaten. Spätestens nach 5 Minuten ist die Aufwärmphase vorbei. |
| erste Minuten | Kleine graue/gelbe Chips an einzelnen Quellen oder Chains | Eine Quelle antwortet kurz nicht. Für 5 Minuten zählt das nur als Hinweis; der Bot versucht es automatisch erneut. |
| nach einigen Minuten | Im **Trichter** tauchen „gefunden“ und „geprüft“ auf | In einer Simulation mit Testdaten kam der erste Token nach **1–5 Minuten** auf die Beobachtungsliste (simuliert, nicht gemessen). |
| erste Stunden | **Noch keine Trades** | Die meisten neuen Memecoins fallen durch die Sicherheitsprüfung, oder die Kosten wären zu hoch. Das ist gewollt. |
| jederzeit | Gelb „Internetverbindung des Servers gestört“ (TUL-107) | Mehrere Quellen gleichzeitig nicht erreichbar – meist liegt es am Internet des Rechners. `./tulipa doctor` |

## 5. Erste Schritte im Dashboard

Die Navigation hat drei Gruppen – **Überblick** (Cockpit, Handel, Chains), **Mein Lauf** (Ziel, Bericht, Vorschläge, Einstellungen) und **System** (Agenten, Sicherheit, Live-Logs) – plus Hilfe. Auf dem Handy stehen Cockpit, Handel, Ziel und Sicherheit unten; alles andere liegt hinter „Mehr“.

| Seite | Was du dort siehst |
|---|---|
| **Cockpit** (Startseite) | Ampel mit einem Satz, warum · **Trichter** gefunden → geprüft → beobachtet → blockiert → gekauft (mit Wartezeiten und häufigsten Ablehnungsgründen) · offene Positionen mit Stop-Loss/Kursziel-Balken · Aktivitäten · Datenquellen mit Antwortzeit und Budget · Kapitalkurve (1 T / 7 T / 30 T / alles). |
| **Kennzahlen** (zweite Ebene im Cockpit) | Startkapital, aktuelles Kapital, Gewinn/Verlust heute und gesamt, Kennzahlen, Kapitalkurve, 30-Tage-Fortschritt und die **Ampel „Systemstatus“** (Grün = alles ok, Gelb = Warnung, Rot = gestoppt – immer mit einem Satz, warum). |
| **Ziel** | Dein Ziel (Standard „1.000 € netto pro Monat“) – nüchtern gerechnet. Bei 100 € Kapital wären dafür **+1.000 % pro Monat** nötig. Das Modul sagt das ehrlich. |
| **Chains** | Vergleich Solana / Ethereum / Base: wo es Bewegung gibt, wo genug Liquidität ist, wo die Gebühren am niedrigsten sind. |
| **Handel** | Offene Positionen als Karten, geschlossene (Paper-)Positionen als Tabelle mit Filter Alle/Gewinne/Verluste und Detailansicht – mit Einstieg, Stop-Loss, Kursziel, Größe, Gewinn/Verlust und Link zu DexScreener. |
| **Agenten** | Was die sechs Agenten gerade tun, welche Token gefunden, akzeptiert oder abgelehnt wurden – **jeweils mit Begründung**. |
| **Sicherheit** | Vier Bereiche: Zustand, großer **Not-Aus-Knopf** (ein Klick + eine Rückfrage), Tagesverlust und verbleibendes Tagesbudget, aktuelle Warnungen als verständliche Karten. |
| **Vorschläge** | Verbesserungsvorschläge für die Strategien. Nichts ändert sich ohne deinen Klick auf „Freigeben“. |
| **Bericht** | Zwischenstand und – nach Tag 30 – der Abschlussbericht zum Herunterladen. |
| **Live-Logs**, **Einstellungen**, **Hilfe & Glossar** | Alles, was passiert · **Mein Testlauf, Risikoprofil mit Einordnung**, Sprache, optionale Keys, Passwort · Erklärungen aller Fachbegriffe. |

<p align="center"><img src="docs/screenshots/agents.png" width="860" alt="Agenten-Seite (simulierte Marktdaten)"><br><sub>Bildschirmfoto mit simulierten Marktdaten</sub></p>

**Was ist in den ersten Stunden normal?** (siehe auch [die ersten Minuten](#was-ist-in-den-ersten-minuten-normal))

- **Noch keine Trades.** Die meisten neuen Memecoins fallen durch die Sicherheitsprüfung (Honeypot, zu wenig Liquidität, zu viele Token bei wenigen Wallets …). Das ist gewollt.
- **Viele Signale werden abgelehnt, weil die Kosten zu hoch wären.** Bei Positionen von ca. 2 € machen Netzwerkgebühren – vor allem auf **Ethereum** bei höheren Gaspreisen – fast jeden Trade unrentabel. Der Bot rechnet bei jedem Signal mit dem **aktuellen** Gaspreis nach und lehnt solche Trades korrekt ab (sichtbar auf der Seite Agenten).
- Leere Felder zeigen **„–“** oder „Noch keine Daten – der Bot sammelt gerade Informationen“. Es werden nie Beispielwerte angezeigt.

<p align="center"><img src="docs/screenshots/mobile-cockpit.png" width="300" alt="Dashboard auf dem Handy (simulierte Marktdaten)"><br><sub>Bildschirmfoto mit simulierten Marktdaten</sub></p>

**Die Sicherheitsregeln** (kann niemand umgehen, auch kein Agent; die Zahlen gelten für das Risikoprofil „Standard“ und sind [einstellbar](#einstellungen--einordnung)):

- max. **0,25 %** geplanter Verlust pro Trade, max. **2 %** Positionsgröße
- **1 % Tagesverlust** → bis Mitternacht (Berliner Zeit) keine neuen Trades. *Die 1 % sind eine Stopp-Schwelle, keine Garantie – durch Slippage und Kurslücken kann der Verlust etwas größer sein.*
- Pflicht-Stop-Loss, kein Nachkaufen von Verlierern, mindestens **2:1** Chance-Risiko **nach** allen Kosten
- keine Trades bei veralteten, unvollständigen oder widersprüchlichen Daten, unklaren Gebühren oder fehlendem Wechselkurs

### Aussehen: Hell/Dunkel/System

Das Dashboard hat ein helles und ein dunkles Design. Standard ist **System** – es folgt der Einstellung deines Rechners oder Handys. Umschalten kannst du oben rechts in der Kopfzeile (auf dem Handy unter „Mehr“) oder unter **Einstellungen → Aussehen**; die Wahl wird nur in deinem Browser gespeichert. Beide Designs erfüllen die Kontrastregeln (WCAG 2.2 AA), Bedeutung steht nie nur in Farbe, und wer im System „Bewegung reduzieren“ eingestellt hat, sieht keine Animationen. Der Bericht druckt immer hell.

### Einstellungen & Einordnung

Unter **Einstellungen → Mein Testlauf / Risikoprofil** (oder im Terminal mit `./tulipa config`) legst du fest:

| Einstellung | Standard | Wirkt |
|---|---|---|
| Startkapital | 100 € | nur mit **neuem Testlauf** (`./tulipa newrun`) |
| Gewinnziel (netto) und Zeitraum | 1.000 € in 30 Tagen | sofort (0 = kein Ziel) |
| Testdauer | 30 Tage | sofort |
| Risikoprofil: Risiko pro Trade, Positionsgröße, Tagesverlust-Grenze, offene Positionen, Chance-Risiko, Pause nach Verlust | „Standard“ | sofort |
| Chains | Solana, Ethereum, Base | nach Neustart (passiert im Docker-Betrieb automatisch) |

**Die drei Risikoprofile bei 100 € Startkapital** (gerechnet, nicht gemessen):

| | Vorsichtig | Standard | Mutig |
|---|---|---|---|
| Risiko pro Trade / Positionsgröße | 0,1 % / 1 % | 0,25 % / 2 % | 0,5 % / 5 % |
| größte Position | ≈ 0,97 € | 2,00 € | ≈ 4,85 € |
| Verlust, wenn der Stop greift | ≈ 0,10 € | ≈ 0,23 € | ≈ 0,50 € |
| Tagesgrenze | 0,50 € (≈ 5 Fehltreffer) | 1,00 € (≈ 4,4) | 3,00 € (≈ 6) |
| offene Positionen | 3 | 5 | 8 |
| handelbar ab ≈ | 51,50 € | 25 € | 10,30 € |

Bei weniger Kapital wird die Position kleiner als die feste Mindestgröße von 0,50 € – dann kauft Tulipa nichts. Die Einordnung sagt dir das vorher.

**Die Einordnung** rechnet bei jeder Änderung nach, ob deine Werte zusammenpassen, und **verbietet nichts**:
✓ passt · ℹ Hinweis · ▲ Warnung · ■ schwerer Hinweis (muss einmal ausdrücklich bestätigt werden).
Beispiel Ziel: Aus 100 € sollen 1.100 € werden (×11 in 30 Tagen). Bei angenommenen 5 Trades pro Tag (gerechnet, nicht gemessen – die Annahme kannst du ändern) bräuchte Tulipa eine Trefferquote von **203 %** – unmöglich. Ab ≈ 36 Trades pro Tag reichten 50 %. Realistischer wäre z. B. +20 € (≈ 39 %).

| Ziel in 30 Tagen | nötige Trefferquote bei 5 Trades/Tag | Trades/Tag bei 50 % Treffern | Einordnung |
|---|---|---|---|
| 100 € → +10 € | 32,3 % | 1,4 | ✓ |
| 100 € → +20 € | 38,7 % | 2,7 | ✓ |
| 100 € → +50 € | 55,3 % | 6,1 | ▲ |
| 100 € → +100 € | 76,7 % | 10,4 | ▲ |
| 100 € → +1.000 € (Standard) | 203 % | 35,9 | ■ |
| 1.000 € → +100 € | 32,3 % | 1,4 | ✓ |

Alle Zahlen sind **gerechnet** aus den Regeln (Stop, Kursziel, Kosten, Break-even ≈ 25,2 %), keine Prognose. Formeln und Grenzen: [docs/CONFIGURATION.md](docs/CONFIGURATION.md).

## 6. Alltag: die wichtigsten Befehle

Auf dem Server per SSH verbinden, auf dem eigenen Computer ein Terminal öffnen, dann in den Tulipa-Ordner wechseln:

```
cd ~/tulipa
```

Am einfachsten: nur `./tulipa` eingeben – dann erscheint ein **nummeriertes Menü**.

| Befehl | Was er tut |
|---|---|
| `./tulipa` | Menü mit allen Aktionen |
| `./tulipa status` | Kurzstatus: Ampel, Kapital, offene Positionen, Trichter, Datenquellen (`--json` für Programme) |
| `./tulipa watch` | **Live-Ansicht** im Terminal, aktualisiert sich alle 3 Sekunden (beenden mit `q` oder Strg + C) |
| `./tulipa open` | Dashboard im Browser öffnen (zeigt sonst die Adresse an) |
| `./tulipa doctor` | **Prüft alles** und erklärt Probleme mit Lösung |
| `./tulipa update` | Neueste Version: erst Sicherung, dann Update, Gesundheitsprüfung (bis 90 s) und bei Problemen **automatisches Zurückrollen**. Zeigt danach, was neu ist. |
| `./tulipa version` | Installierte und laufende Version |
| `./tulipa backup` | Datenbank sofort sichern (mit Datum). Zusätzlich passiert das jeden Tag automatisch. |
| `./tulipa restore` | Eine Sicherung zurückspielen (der aktuelle Stand wird vorher gesichert) |
| `./tulipa stop` / `./tulipa start` / `./tulipa restart` | Anhalten / starten / neu starten |
| `./tulipa logs` | Live mitlesen, was passiert (beenden mit Strg + C) |
| `./tulipa password` | Neues Dashboard-Passwort setzen |
| `./tulipa setup` | Sprache oder Domain ändern |
| `./tulipa config` | **Einstellungen** im Terminal ändern (Assistent); `config show`, `config set KEY=WERT`, `config preset`, `config check`, `config history` |
| `./tulipa newrun --capital 500` | **Neuer Testlauf** mit anderem Startkapital (vorher automatische Sicherung, alter Lauf wird archiviert) |
| `./tulipa killswitch on` | **Not-Aus**: sofort keine neuen Trades mehr |
| `./tulipa killswitch off` | Not-Aus aufheben (mit Rückfrage) |

**Wo liegen die Daten?** Server: im Ordner `data/` neben dem Programm (Sicherungen in `data/app/backups/`).
Lokaler Modus: in einem Docker-Volume (`tulipa_tulipa-data`); `./tulipa backup` legt zusätzlich eine Kopie in `backups/` neben dem Programm ab.

✅ **So sieht es aus, wenn es geklappt hat** (`./tulipa status` direkt nach dem Start):

```
Y NOT AI TRADING  ·  Nur Paper-Trading (Spielgeld)
● Ampel: Blau – Aufwärmen – 2 von 4 Schritten erledigt.
  Läuft seit 0 min

💶 Frei: 100.00 €  ·  investiert: 0.00 €  ·  abgeschlossene Trades: 0  ·  Testphase Tag 1

Trichter (letzte Stunde)
  gefunden 0 → geprüft 0 → beobachtet 0 → gekauft 0   (0.0 Prüfungen/h)
```

**Not-Aus:** Im Dashboard unter **Sicherheit** gibt es einen großen roten Knopf. Er wird **nur von Hand**
wieder aufgehoben – mit Bestätigung. Offene Positionen werden weiter überwacht und über ihren Stop-Loss geschützt.

## 7. Probleme lösen

**Immer zuerst:**

```
cd ~/tulipa && ./tulipa doctor
```

Der Doctor prüft Docker und Compose-Version, die Dienste, die laufende Version, Ports (80/443 bzw. 8000 lokal), die Domain,
IPv4/IPv6, Namensauflösung, jede Datenquelle per HTTPS mit Antwortzeit, Datenbank, Speicherplatz, Arbeitsspeicher und Uhrzeit
(und erkennt WSL2/macOS). Jeder Punkt bekommt ✅, ⚠️ oder ❌ – und bei Problemen steht darunter, was zu tun ist.

<p align="center"><img src="docs/screenshots/safety.png" width="860" alt="Sicherheitsseite mit Not-Aus (simulierte Marktdaten)"><br><sub>Bildschirmfoto mit simulierten Marktdaten</sub></p>

Die Codes (`TUL-…`) sind überall dieselben: in den Logs, im Dashboard und hier.

<details>
<summary><b>1. Die Seite ist nicht erreichbar</b></summary>

**Ursache:** Der Server läuft nicht, die Dienste sind gestoppt oder eine Firewall blockiert Port 80/443.
**Lösung:** `./tulipa doctor` ausführen. Wenn ein Dienst nicht läuft: `./tulipa start`. Viele Anbieter haben
eine eigene „Cloud-Firewall“ im Kundenbereich – dort Port **80** und **443** (TCP) freigeben.
**Lokaler Modus:** Läuft Docker Desktop? Ist Port 8000 von einem anderen Programm belegt? `./tulipa doctor` zeigt es.
</details>

<details>
<summary><b>2. Passwort vergessen</b></summary>

**Lösung:** Per SSH verbinden und `./tulipa password` ausführen. Alle bisherigen Anmeldungen werden dabei beendet.
</details>

<details>
<summary><b>3. „Zu viele Versuche“ beim Login (TUL-601)</b></summary>

**Ursache:** 5 falsche Passwörter in 15 Minuten – Schutz vor Angreifern.
**Lösung:** 15 Minuten warten. Passwort vergessen? `./tulipa password`.
</details>

<details>
<summary><b>4. Domain eingerichtet, aber kein HTTPS</b></summary>

**Ursache:** Der A-Record zeigt noch nicht (oder falsch) auf den Server, oder Port 80/443 ist gesperrt.
Das Zertifikat kann erst ausgestellt werden, wenn die Domain auf den Server zeigt.
**Lösung:** `./tulipa doctor` zeigt, worauf die Domain zeigt. A-Record korrigieren, einige Minuten warten,
dann `./tulipa restart`. Details: `./tulipa logs caddy`.
</details>

<details>
<summary><b>5. „Datenquelle nicht erreichbar“ (TUL-101)</b></summary>

**Ursache:** Eine kostenlose Datenquelle (z. B. DexScreener) antwortet gerade nicht.
**Ist das schlimm?** Nein. Ohne Daten eröffnet der Bot keine neuen Trades (TUL-304); offene Positionen werden weiter überwacht.
**Lösung:** Meist erledigt es sich in Minuten. Hält es an: `./tulipa doctor` und die Internetverbindung des Servers prüfen.
</details>

<details>
<summary><b>6. „Abfrage-Limit erreicht“ (TUL-102)</b></summary>

**Ursache:** Kostenlose Datenquellen erlauben nur eine bestimmte Zahl Anfragen pro Minute.
**Lösung:** Nichts tun – der Bot wartet automatisch. Optional: kostenlosen CoinGecko-Demo-Key unter
**Einstellungen** eintragen (dort steht, wo man ihn bekommt).
</details>

<details>
<summary><b>7. „Veraltete Marktdaten“ (TUL-103) oder „Widersprüchliche Daten“ (TUL-104)</b></summary>

**Ursache:** Kurse sind zu alt oder zwei Quellen nennen sehr unterschiedliche Preise.
**Lösung:** Nichts tun. Der Bot handelt in solchen Fällen absichtlich nicht.
</details>

<details>
<summary><b>8. Not-Aus aktiv (TUL-301) / Sicherheitsstopp (TUL-303)</b></summary>

**Ursache:** Der Not-Aus wurde eingeschaltet – oder der Bot hat eine Unstimmigkeit erkannt und sich selbst gestoppt.
**Lösung:** Not-Aus: Dashboard → **Sicherheit** → „Not-Aus aufheben“ oder `./tulipa killswitch off`.
Sicherheitsstopp: erst `./tulipa doctor`, dann auf der Seite **Sicherheit** aufheben.
</details>

<details>
<summary><b>9. Tagesverlustgrenze erreicht (TUL-302)</b></summary>

**Ursache:** Heute wurde 1 % des Tagesstartkapitals verloren.
**Lösung:** Nichts tun. Um Mitternacht (Berliner Zeit) hebt sich die Sperre automatisch auf.
</details>

<details>
<summary><b>10. Seit Stunden keine Trades (TUL-201)</b></summary>

**Ursache:** Kein Token hat alle Prüfungen bestanden, oder die Kosten wären zu hoch. Das ist bei
Memecoins häufig – und gut so.
**Lösung:** Auf der Seite **Agenten** siehst du für jeden Token, warum er abgelehnt wurde. Prüfe auf
**Sicherheit**, ob eine Sperre aktiv ist.
</details>

<details>
<summary><b>11. „Wechselkurs nicht verfügbar“ (TUL-105) oder „Gebühren unklar“ (TUL-106)</b></summary>

**Ursache:** Der Euro-Kurs (EZB) oder der aktuelle Gaspreis konnte nicht geladen werden.
**Lösung:** Nichts tun – der Bot versucht es automatisch erneut und handelt bis dahin nicht.
</details>

<details>
<summary><b>12. Festplatte fast voll (TUL-401)</b></summary>

**Lösung:** Alte Docker-Daten löschen mit `docker system prune` (fragt vorher nach). Alte Sicherungen
liegen in `~/tulipa/data/app/backups` und können gelöscht werden. Danach `./tulipa doctor`.
</details>

<details>
<summary><b>13. Update fehlgeschlagen</b></summary>

**Ursache:** Keine Internetverbindung, oder Dateien im Tulipa-Ordner wurden von Hand geändert.
**Lösung:** `git status` zeigt geänderte Dateien. Mit `git checkout -- .` werden sie zurückgesetzt
(deine Daten in `data/` und die `.env` bleiben unberührt). Dann erneut `./tulipa update`.
**„Die neue Version ist nicht gesund gestartet“:** Das Update rollt dann **automatisch** auf die vorherige Version
zurück – Programmdateien und Programm-Abbild. Deine Daten bleiben erhalten; die Sicherung von vor dem Update wird
angezeigt. Bitte `./tulipa logs` ansehen und ein Issue mit der Ausgabe von `./tulipa doctor` anlegen.
</details>

<details>
<summary><b>14. Der Bot wurde neu gestartet (TUL-402)</b></summary>

**Ursache:** Update, Server-Neustart oder Absturz. Kapital, Positionen und Sperren wurden vollständig aus der Datenbank wiederhergestellt.
**Lösung:** Nichts tun. Bei häufigen Neustarts: `./tulipa logs`.
</details>

<details>
<summary><b>15. Datenbankfehler (TUL-403) / Sicherung fehlgeschlagen (TUL-404)</b></summary>

**Lösung:** `./tulipa doctor` (Speicherplatz!). Notfalls mit `./tulipa restore` die letzte Sicherung einspielen.
</details>

<details>
<summary><b>16. „Internetverbindung des Servers gestört“ (TUL-107)</b></summary>

**Ursache:** Mehrere Datenquellen sind gleichzeitig nicht erreichbar – das liegt fast immer an der Internetverbindung des Servers bzw. deines Rechners, nicht an den Quellen.
**Ist das schlimm?** Nein. Ohne Daten eröffnet der Bot keine neuen Trades; sobald die Verbindung zurück ist, arbeitet er weiter.
**Lösung:** 1. Prüfen, ob der Rechner Internet hat. 2. `./tulipa doctor` zeigt, welche Quellen erreichbar sind. 3. Bei WSL2 oder VPN: Verbindung neu aufbauen bzw. Rechner neu starten.
</details>

<details>
<summary><b>17. „Aufwärmphase“ (TUL-108, blaue Ampel)</b></summary>

**Ursache:** Der Bot ist gerade gestartet: Er lädt den Wechselkurs, prüft die Datenquellen und sucht die ersten Token.
**Ist das schlimm?** Nein, das ist normal und dauert meist nur wenige Minuten (höchstens 5; danach zeigt der Bot eine konkrete Meldung, falls etwas fehlt).
**Lösung:** Nichts tun. Die einzelnen Schritte stehen im Cockpit.
</details>

<details>
<summary><b>18. „30-Tage-Bericht fertig“ (TUL-501) / „Kein Passwort gesetzt“ (TUL-602)</b></summary>

**TUL-501:** Die Testphase ist vorbei, der Abschlussbericht liegt unter **Bericht** zum Herunterladen bereit. Nichts zu reparieren.
**TUL-602:** Es ist noch kein Dashboard-Passwort gesetzt. **Lösung:** `./tulipa password` ausführen.
</details>

<details>
<summary><b>19. „Unerwarteter Fehler“ (TUL-901)</b></summary>

**Ursache:** Ein Programmteil ist auf einen Fehler gelaufen. Der Bot läuft weiter; Kapital und Sperren sind nicht betroffen.
**Lösung:** Tritt es öfter auf: `./tulipa logs` und `./tulipa doctor`. Details stehen im ausklappbaren Bereich der Meldung.
</details>

<details>
<summary><b>20. Einstellungen: „Gespeicherte Einstellung ungültig“ (TUL-701) / „Ungültige Eingabe“ (TUL-705)</b></summary>

**TUL-701:** Ein gespeicherter Profilwert war kaputt (z. B. von Hand in der Datenbank geändert). Tulipa nutzt dafür den sicheren Standardwert und läuft weiter. **Lösung:** `./tulipa config show` zeigt die Werte; mit `./tulipa config` oder im Dashboard neu speichern.
**TUL-705:** Eine Eingabe ist keine Zahl oder liegt außerhalb der technischen Grenzen (z. B. 0 offene Positionen, mehr als 2 Nachkommastellen bei Euro). Es wurde nichts gespeichert. **Lösung:** Wert korrigieren – die Spanne steht neben dem Feld und in `./tulipa config show`.
</details>

<details>
<summary><b>21. „Startkapital nur mit neuem Testlauf änderbar“ (TUL-704) / „Neuer Testlauf gestartet“ (TUL-702)</b></summary>

**Warum?** Kontostand, Ergebnisse und Bericht rechnen alle vom Startkapital aus. Würde man es mitten im Lauf ändern, passten sie nicht mehr zusammen – Tulipa würde zu Recht einen Sicherheitsstopp auslösen. Deshalb gilt: **Startkapital ändern = neuer Testlauf.**
**Lösung:** `./tulipa newrun --capital 500` oder im Dashboard *Einstellungen → Neuen Testlauf starten*. Vorher wird automatisch eine Sicherung angelegt, der alte Lauf wird archiviert (TUL-702) und steht im Bericht. Alle anderen Regeln (Risiko, Ziel, Limits) kannst du jederzeit ohne neuen Lauf ändern.
</details>

<details>
<summary><b>22. „Neustart nötig“ (TUL-703)</b></summary>

**Ursache:** Eine Änderung wirkt erst nach einem Neustart (z. B. die Auswahl der Chains). Im Docker-Betrieb startet Tulipa sich selbst neu; diese Meldung erscheint nur, wenn das nicht möglich war.
**Lösung:** `./tulipa restart`.
</details>

## 8. Glossar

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
| **Win Rate** | Anteil der Trades, die mit Gewinn geschlossen wurden. |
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

## 9. Für Entwickler

<details>
<summary><b>Architektur, lokale Entwicklung, Tests, Datenquellen, Entscheidungen</b></summary>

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

- **Backend** (`backend/`): Python 3.12+, FastAPI, httpx, Pydantic v2, aiosqlite. Pakete: `agents`, `api`,
  `core`, `chains` (ein Provider pro Chain hinter `ChainDataProvider`), `database`, `trading` (Kostenmodell,
  Strategien, Ledger, Kennzahlen), `risk`, `optimization` (Backtest, Vorschläge), `goals` (Zielmodul, Bericht).
- **Nicht umgehbarer Risk Manager:** Freigaben und Fills sind per HMAC versiegelt; Executor und Ledger
  akzeptieren nur versiegelte Objekte, und das Ledger prüft die Kill-Switches zusätzlich innerhalb der
  Datenbank-Transaktion.
- **Geld** ist überall `Decimal` (in SQLite als TEXT).
- **Frontend** (`frontend/`): React 19, TypeScript strict, Vite, Tailwind CSS 4, Recharts, eigene i18n (DE/EN).
  Design-Tokens in `frontend/src/design/tokens.css` (hell/dunkel, siehe [docs/DESIGN.md](docs/DESIGN.md));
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
Mock-APIs (`bench/world.py`) in virtueller Zeit. Ergebnisse und Annahmen: [docs/PERFORMANCE.md](docs/PERFORMANCE.md).

Pflichtfälle u. a.: kein Trade nach 1 % Tagesverlust; Kill-Switch ohne Login nicht aufhebbar; statischer
Test gegen Signier-/Transaktionsfunktionen und Wallet-Bibliotheken; veraltete Daten verhindern Trades;
Neustart stellt den Zustand exakt wieder her; Tageslimit-Reset um Mitternacht Europe/Berlin (Not-Aus nicht).

### Weitere Dokumente

- [docs/DATA_SOURCES.md](docs/DATA_SOURCES.md) – alle Datenquellen mit Limits und Prüfdatum
- [docs/DECISIONS.md](docs/DECISIONS.md) – Architektur- und Produktentscheidungen
- [docs/TEST_PHASE.md](docs/TEST_PHASE.md) – Ablauf der 30-Tage-Testphase und des Berichts
- [CHANGELOG.md](CHANGELOG.md)
</details>

---

<p align="center"><sub>Y NOT AI TRADING · powered by Tulipa · MIT-Lizenz · <b>Nur Paper-Trading – keine Finanzberatung.</b></sub></p>
