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
> Tulipa handelt ausschließlich mit **100 € virtuellem Geld**. Es gibt keinen Live-Modus, keine Wallet
> und keine echten Käufe. Paper-Ergebnisse sind **optimistischer als echter Handel** (Sniper-Bots, MEV,
> Verzögerungen) und **beweisen nicht**, dass eine Strategie mit echtem Geld funktioniert.

## Inhalt

1. [Was ist das?](#1-was-ist-das)
2. [Was brauche ich?](#2-was-brauche-ich)
3. [Installation Schritt für Schritt](#3-installation-schritt-für-schritt)
4. [Erste Schritte im Dashboard](#4-erste-schritte-im-dashboard)
5. [Alltag: die wichtigsten Befehle](#5-alltag-die-wichtigsten-befehle)
6. [Probleme lösen (FAQ)](#6-probleme-lösen)
7. [Glossar](#7-glossar)
8. [Für Entwickler](#8-für-entwickler)

---

## 1. Was ist das?

Tulipa ist ein Programm, das auf deinem eigenen Server läuft. Es sucht rund um die Uhr nach neuen
Memecoins auf drei Blockchains (Solana, Ethereum, Base), prüft sie auf typische Betrugsmuster und
**simuliert** Käufe und Verkäufe – mit realistischen Gebühren, aber nur mit Spielgeld.
Im Dashboard „Y NOT AI TRADING“ siehst du jederzeit, was der Bot tut, warum er es tut und wie gut
(oder schlecht) es läuft.

<p align="center"><img src="docs/screenshots/overview.png" width="860" alt="Dashboard Übersicht"></p>

**Wichtig zu wissen:**

- Es gibt **sechs „Agenten“**. Das sind feste, nachvollziehbare Regeln – keine KI-Sprachmodelle. Nichts davon kostet Geld.
- Es wird **kein einziger API-Key** benötigt. Alle Datenquellen sind kostenlos.
- Der Bot ändert seine Strategie **nie selbst**. Verbesserungen sind nur Vorschläge, die du per Klick freigibst.
- Nach **30 Tagen Testphase** bekommst du automatisch einen ehrlichen Bericht. Danach läuft der Bot einfach weiter – weiterhin nur mit Spielgeld.

## 2. Was brauche ich?

| | |
|---|---|
| **Einen Linux-Server** (zur Miete, „VPS“ oder „Cloud-Server“) | **Ubuntu 24.04** oder **Debian 12/13** empfohlen. Mindestens **2 GB RAM, 1 CPU-Kern, 20 GB Speicher**. |
| **Optional: eine eigene Domain** | z. B. `trading.meinname.de`. Damit wird die Verbindung automatisch verschlüsselt (HTTPS). |
| **Einen Computer mit Internet** | Windows, macOS oder Linux – nur um dich mit dem Server zu verbinden. |

**Was kostet das ungefähr?** Ein kleiner Server mit 2 GB RAM kostet bei üblichen Anbietern grob
**4–10 € pro Monat**. Eine Domain kostet grob **1–15 € pro Jahr**. Tulipa selbst ist kostenlos
(MIT-Lizenz) und braucht keine kostenpflichtigen Dienste.

## 3. Installation Schritt für Schritt

### Schritt 1: Server mieten

Miete bei einem Anbieter deiner Wahl einen Server mit **Ubuntu 24.04** (oder Debian 12/13).
Nach der Bestellung bekommst du per E-Mail oder im Kundenbereich:

- die **IP-Adresse** des Servers (z. B. `203.0.113.10`)
- einen **Benutzernamen** (meist `root`) und ein **Passwort** (oder du hinterlegst einen SSH-Schlüssel)

✅ **So sieht es aus, wenn es geklappt hat:** Du hast eine IP-Adresse und Zugangsdaten notiert.

### Schritt 2: Mit dem Server verbinden (SSH)

SSH ist eine sichere „Fernbedienung“ für den Server. Ersetze `203.0.113.10` durch deine IP-Adresse.

**Windows 10/11:** Startmenü öffnen → „Terminal“ (oder „PowerShell“) eintippen → öffnen. Dann:

```
ssh root@203.0.113.10
```

**macOS:** Programme → Dienstprogramme → „Terminal“ öffnen. Dann:

```
ssh root@203.0.113.10
```

**Linux:** Terminal öffnen (meist Strg + Alt + T). Dann:

```
ssh root@203.0.113.10
```

Beim ersten Mal fragt dein Computer, ob du dem Server vertraust: `yes` eintippen und Enter drücken.
Dann das Passwort eingeben (beim Tippen siehst du **keine Zeichen** – das ist normal) und Enter drücken.

✅ **So sieht es aus, wenn es geklappt hat:** Du siehst eine Zeile wie `root@mein-server:~#` und kannst Befehle eintippen.

> 💡 **Kopieren und Einfügen im Terminal:** Windows: Rechtsklick fügt ein. macOS: Cmd + V. Linux: Strg + Umschalt + V.

### Schritt 3: Installationsbefehl kopieren und ausführen

Kopiere diesen **einen** Befehl komplett, füge ihn im Terminal ein und drücke Enter:

```bash
S=$([ "$(id -u)" -eq 0 ] || echo sudo); $S apt-get -o DPkg::Lock::Timeout=300 update && $S apt-get -o DPkg::Lock::Timeout=300 install -y git && git clone https://github.com/timur-manjosov/tulipa.git && cd tulipa && $S ./install.sh
```

Der Befehl lädt Tulipa herunter und startet den Einrichtungsassistenten. Falls Docker fehlt, wird es
automatisch aus der **offiziellen Docker-Quelle** installiert (dauert 1–3 Minuten).

✅ **So sieht es aus, wenn es geklappt hat:** Du wirst nach der Sprache gefragt: `1) Deutsch  2) English`.

### Schritt 4: Assistent beantworten

Der Assistent stellt nur zwei Fragen und erklärt jede davon:

1. **Dashboard-Passwort** – mindestens 10 Zeichen, zweimal eingeben. Beim Tippen siehst du nichts – das ist normal.
2. **Domain (optional)** – einfach **Enter** drücken, wenn du keine hast.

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

Danach baut der Assistent das Programm (beim ersten Mal 2–6 Minuten) und startet es.

✅ **So sieht es aus, wenn es geklappt hat:** Am Ende steht groß in Grün:

```
==================================================================
  FERTIG! Dein Dashboard ist erreichbar unter:

      http://203.0.113.10
==================================================================
```

> ⚠️ **Ohne Domain** ist die Verbindung unverschlüsselt (http). Das funktioniert, aber mit Domain +
> HTTPS ist es sicherer – vor allem für dein Passwort.

### Schritt 5: Dashboard öffnen und einloggen

Öffne die angezeigte Adresse in deinem Browser (Chrome, Firefox, Safari, Edge – auch auf dem Handy).
Klicke auf **„Dashboard öffnen“** und melde dich mit deinem Passwort an.

<p align="center"><img src="docs/screenshots/start.png" width="760" alt="Startbildschirm"></p>

✅ **So sieht es aus, wenn es geklappt hat:** Du siehst die Übersicht mit der Ampel „Systemstatus: Grün“.

## 4. Erste Schritte im Dashboard

| Seite | Was du dort siehst |
|---|---|
| **Übersicht** | Startkapital, aktuelles Kapital, Gewinn/Verlust heute und gesamt, Kennzahlen, Kapitalkurve, 30-Tage-Fortschritt und die **Ampel „Systemstatus“** (Grün = alles ok, Gelb = Warnung, Rot = gestoppt – immer mit einem Satz, warum). |
| **Ziel** | Das Ziel „1.000 € netto pro Monat“ – nüchtern gerechnet. Bei 100 € Kapital wären **+1.000 % pro Monat** nötig. Das Modul sagt das ehrlich. |
| **Chains** | Vergleich Solana / Ethereum / Base: wo es Bewegung gibt, wo genug Liquidität ist, wo die Gebühren am niedrigsten sind. |
| **Trading** | Offene und geschlossene (Paper-)Positionen mit Einstieg, Stop-Loss, Kursziel, Größe und Gewinn/Verlust – mit Link zu DexScreener. |
| **Agenten** | Was die sechs Agenten gerade tun, welche Token gefunden, akzeptiert oder abgelehnt wurden – **jeweils mit Begründung**. |
| **Sicherheit** | Tagesverlust, verbleibendes Tagesbudget, großer **Not-Aus-Knopf**, aktuelle Warnungen als verständliche Karten. |
| **Vorschläge** | Verbesserungsvorschläge für die Strategien. Nichts ändert sich ohne deinen Klick auf „Freigeben“. |
| **Bericht** | Zwischenstand und – nach Tag 30 – der Abschlussbericht zum Herunterladen. |
| **Live-Logs**, **Einstellungen**, **Hilfe & Glossar** | Alles, was passiert · Sprache, optionale Keys, Passwort · Erklärungen aller Fachbegriffe. |

<p align="center"><img src="docs/screenshots/agents.png" width="860" alt="Agenten-Seite"></p>

**Was ist in den ersten Stunden normal?**

- **Noch keine Trades.** Die meisten neuen Memecoins fallen durch die Sicherheitsprüfung (Honeypot, zu wenig Liquidität, zu viele Token bei wenigen Wallets …). Das ist gewollt.
- **Viele Signale werden abgelehnt, weil die Kosten zu hoch wären.** Bei Positionen von ca. 2 € machen Netzwerkgebühren – vor allem auf **Ethereum** bei höheren Gaspreisen – fast jeden Trade unrentabel. Der Bot rechnet bei jedem Signal mit dem **aktuellen** Gaspreis nach und lehnt solche Trades korrekt ab (sichtbar auf der Seite Agenten).
- Leere Felder zeigen **„–“** oder „Noch keine Daten – der Bot sammelt gerade Informationen“. Es werden nie Beispielwerte angezeigt.

<p align="center"><img src="docs/screenshots/mobile-overview.png" width="300" alt="Dashboard auf dem Handy"></p>

**Die festen Sicherheitsregeln** (kann niemand umgehen, auch kein Agent):

- max. **0,25 %** geplanter Verlust pro Trade, max. **2 %** Positionsgröße
- **1 % Tagesverlust** → bis Mitternacht (Berliner Zeit) keine neuen Trades. *Die 1 % sind eine Stopp-Schwelle, keine Garantie – durch Slippage und Kurslücken kann der Verlust etwas größer sein.*
- Pflicht-Stop-Loss, kein Nachkaufen von Verlierern, mindestens **2:1** Chance-Risiko **nach** allen Kosten
- keine Trades bei veralteten, unvollständigen oder widersprüchlichen Daten, unklaren Gebühren oder fehlendem Wechselkurs

## 5. Alltag: die wichtigsten Befehle

Verbinde dich per SSH mit dem Server und wechsle in den Tulipa-Ordner:

```
cd ~/tulipa
```

| Befehl | Was er tut |
|---|---|
| `./tulipa status` | Kurzer Status: Kapital, offene Positionen, Sperren |
| `./tulipa doctor` | **Prüft alles** und erklärt Probleme mit Lösung |
| `./tulipa update` | Neueste Version holen und neu starten – deine Daten bleiben erhalten |
| `./tulipa backup` | Datenbank sofort sichern (mit Datum). Zusätzlich passiert das jeden Tag automatisch. |
| `./tulipa restore` | Eine Sicherung zurückspielen |
| `./tulipa stop` / `./tulipa start` | Anhalten / starten |
| `./tulipa logs` | Live mitlesen, was passiert (beenden mit Strg + C) |
| `./tulipa password` | Neues Dashboard-Passwort setzen |
| `./tulipa setup` | Sprache oder Domain ändern |
| `./tulipa killswitch on` | **Not-Aus**: sofort keine neuen Trades mehr |
| `./tulipa killswitch off` | Not-Aus aufheben (mit Rückfrage) |

Jeden Befehl einzeln kopieren, z. B.:

```
./tulipa status
```

✅ **So sieht es aus, wenn es geklappt hat:**

```
💶 Freies Kapital: 100.00 € · investiert: 0.00 € (0 offene Positionen)
📊 Abgeschlossene Trades: 0 · Testphase: Tag 1
🛡️ Sperren: keine
```

**Not-Aus:** Im Dashboard unter **Sicherheit** gibt es einen großen roten Knopf. Er wird **nur von Hand**
wieder aufgehoben – mit Bestätigung. Offene Positionen werden weiter überwacht und über ihren Stop-Loss geschützt.

## 6. Probleme lösen

**Immer zuerst:**

```
cd ~/tulipa && ./tulipa doctor
```

Der Doctor prüft Docker, die Dienste, Ports 80/443, die Domain, alle Datenquellen, Speicherplatz,
Datenbank und Uhrzeit. Jeder Punkt bekommt ✅, ⚠️ oder ❌ – und bei Problemen steht darunter, was zu tun ist.

<p align="center"><img src="docs/screenshots/safety.png" width="860" alt="Sicherheitsseite mit Not-Aus"></p>

Die Codes (`TUL-…`) sind überall dieselben: in den Logs, im Dashboard und hier.

<details>
<summary><b>1. Die Seite ist nicht erreichbar</b></summary>

**Ursache:** Der Server läuft nicht, die Dienste sind gestoppt oder eine Firewall blockiert Port 80/443.
**Lösung:** `./tulipa doctor` ausführen. Wenn ein Dienst nicht läuft: `./tulipa start`. Viele Anbieter haben
eine eigene „Cloud-Firewall“ im Kundenbereich – dort Port **80** und **443** (TCP) freigeben.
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

## 7. Glossar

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

## 8. Für Entwickler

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
  Schrift Sora wird lokal ausgeliefert (keine Google-Fonts-Anfragen).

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
```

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
