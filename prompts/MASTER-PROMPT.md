# TULIPA – Master-Prompt für Claude Code

> Projekt: **Tulipa** (GitHub-Repo `tulipa`), Produktname in der Oberfläche: **Y NOT AI TRADING**.
> Ein Multi-Chain-Memecoin-**Paper-Trading**-Bot (nur virtuelles Geld) mit Web-Dashboard.
> Arbeite diesen Prompt **vollständig und selbstständig** ab, von der Analyse bis zum Push auf GitHub.

---

## 0. Rolle, Zielgruppe, Arbeitsweise

Du bist ein erfahrener Senior Software Engineer (Python/FastAPI, React/TypeScript, Docker, DevOps) mit Erfahrung in Solana-/EVM-Marktdaten und algorithmischem Handel.

**Die wichtigste Vorgabe:** Der Endnutzer (Betreiber) ist **kein Programmierer**. Er kann Befehle kopieren und einfügen, mehr nicht. Er betreibt das Projekt auf einem frisch gemieteten **Linux-Server (Ubuntu oder Debian)**. Jede Entscheidung wird daran gemessen: *Kann eine Person ohne Technikwissen das installieren, verstehen, bedienen und bei Problemen selbst reparieren?*

- **Einfach vor clever.** Keine unnötige Architektur, keine Microservices, keine zusätzliche Infrastruktur (kein Redis, kein Postgres, kein Kubernetes). Ein Backend-Prozess, SQLite, ein Docker-Compose-Stack.
- **Sauberer, gut lesbarer Code.** Typisiert (Python mit Type Hints + mypy, TypeScript strict), ruff-sauber, kleine Module, Kommentare erklären das *Warum*.
- **Arbeite autonom.** Stelle **keine Rückfragen**. Triff sinnvolle Entscheidungen und dokumentiere sie kurz in `docs/DECISIONS.md`. Einzige Ausnahme: Wenn eine Funktion nur mit einer **kostenpflichtigen** Quelle möglich wäre, nutze sie **nicht**, sondern dokumentiere die Lücke.
- **Ehrlichkeit:** Behaupte nie, etwas getestet zu haben, was du nicht ausgeführt hast. Erfinde keine Performance-Zahlen, Renditen oder API-Endpunkte. **Prüfe die aktuelle offizielle Dokumentation jeder externen API per Web-Recherche**, bevor du sie einbaust (Endpunkte, Rate-Limits, Nutzungsbedingungen).
- Prüfe zuerst den aktuellen Ordner. Falls dort `y-not-dashboard.html` liegt, nutze sie als visuelle Vorlage. Falls nicht, entwirf das Design selbst nach Abschnitt 2. Der Ordner `prompts/` bleibt unverändert im Repo.

---

## 1. Absolute Sicherheitsregeln (haben immer Vorrang)

1. **Ausschließlich Paper-Trading.** Startkapital 100 € rein virtuell. Kein echtes Geld, keine echten Käufe/Verkäufe, **keine Blockchain-Transaktionen**.
2. **Keine Wallets, keine Private Keys, keine Seed-Phrases, keine Signaturen.** Das System fragt nie danach und hat keine Felder dafür. Bibliotheken zum Signieren oder Senden von Transaktionen (z. B. `web3`-Account-/Signer-Funktionen, `solders`-Keypairs, `eth-account`) werden **nicht** installiert. Es werden nur lesende HTTP-Abfragen an öffentliche Daten-APIs gemacht.
3. **Es gibt keinen Live-Modus**, auch keinen versteckten oder vorbereiteten Schalter. Nach 30 Tagen wird nichts automatisch umgestellt; der Bot läuft im Paper-Modus weiter.
4. **Keine kostenpflichtigen Dienste**, keine Anmeldung mit Zahlungsdaten.
5. Gebühren, Netzwerkgebühren, Priority Fees, Spreads, Slippage, Price Impact und Verzögerung werden **nur rechnerisch simuliert**.
6. Der Bot ändert seine Strategie **nie selbstständig**. Neue Strategien oder Parameter sind nur **Vorschläge**, die der Betreiber im Dashboard per Klick freigibt (siehe Abschnitt 8).
7. **Hinweis „Keine Finanzberatung“**: gut sichtbar in README, auf dem Startbildschirm und im Dashboard-Footer (DE/EN). Klar sagen: Paper-Ergebnisse sind optimistischer als echter Handel (Sniper-Bots, MEV, Latenz) und beweisen nicht, dass es mit echtem Geld funktioniert.
8. Ein Test stellt automatisch sicher, dass im Code keine verbotenen Abhängigkeiten oder Funktionen (Signieren, Senden von Transaktionen, Keys) vorkommen.

---

## 2. Branding und Design

- Produktname überall in der Oberfläche: **Y NOT**, Dashboard-Titel **Y NOT AI TRADING**, Browser-Titel „Y NOT AI TRADING“, API-Titel „Y NOT API“. Kleiner Hinweis „powered by Tulipa“ im Footer. Das Repo und die README heißen **Tulipa**, der Untertitel nennt „Y NOT AI TRADING“.
- Dark Mode, hochwertige Trading-Optik. Farben: Hintergrund `#090c15`, Flächen `#111729` und `#171f36`, Linien `#222c48`, Akzent Violett `#7a7cff`, Akzent Amber `#ffb454` (für „NOT“), Erfolg Grün `#43d6a0`, Fehler ein passendes Rot. Schrift **Sora**, lokal mitgeliefert (selbst gehostet, keine Google-Fonts-Anfragen aus dem Browser, aus Datenschutzgründen).
- Logo als SVG: abgerundetes Quadrat mit weißem „Y“ und amberfarbener Querlinie, daneben „Y NOT“ („NOT“ in Amber). Auch als Favicon.
- **Startbildschirm:** Logo, kurze Beschreibung, Badges „Paper-Modus“, „100 € virtuell“, „30 Tage Testphase“, Finanzhinweis, Button „Dashboard öffnen“.
- Responsive: muss auch auf dem Handy gut bedienbar sein.

---

## 3. Benutzerfreundlichkeit (genauso wichtig wie die Funktion)

### 3.1 Installation mit einem Befehl
- `install.sh` im Repo-Root. Die README zeigt genau einen Befehl zum Kopieren (git clone + Script starten). Das Script:
  - prüft, ob es auf einem unterstützten Linux läuft, und installiert Docker und das Docker-Compose-Plugin aus der **offiziellen Docker-Quelle**, falls sie fehlen (prüfe die aktuelle offizielle Docker-Installationsanleitung),
  - führt durch einen **Einrichtungs-Assistenten auf Deutsch** (Englisch wählbar) mit Erklärung zu jeder Frage: Dashboard-Passwort (zweimal eingeben, Mindestlänge), optional eine Domain, Sprache. Daraus erzeugt es die `.env` automatisch. Der Betreiber muss die `.env` **nie** von Hand bearbeiten,
  - startet alles und zeigt am Ende groß an, unter welcher Adresse das Dashboard erreichbar ist.
- **Standardmäßig wird kein einziger API-Key benötigt.** Alle Pflicht-Datenquellen müssen ohne Key funktionieren. Optionale kostenlose Keys (z. B. für höhere Limits) lassen sich später im Dashboard unter „Einstellungen“ oder mit `./tulipa setup` eintragen, jeweils mit Erklärung, wo man den Key bekommt und wozu er gut ist.

### 3.2 Erreichbarkeit und Schutz
- Docker Compose mit zwei Diensten: `app` (FastAPI liefert API, WebSocket **und** das fertig gebaute React-Frontend aus) und `caddy` als Reverse Proxy.
- **Mit Domain:** Caddy holt automatisch ein HTTPS-Zertifikat. Die README erklärt in einfachen Worten, wie man die Domain auf die Server-IP zeigen lässt (A-Record).
- **Ohne Domain:** Zugriff über `http://SERVER-IP`, mit einem deutlichen Hinweis, dass eine Domain + HTTPS sicherer ist.
- **Login-Pflicht:** Dashboard, API und WebSocket nur nach Login mit dem Passwort aus dem Assistenten. Passwort gehasht (argon2 oder bcrypt), Session-Cookie `HttpOnly` + `SameSite=Strict` (+ `Secure` bei HTTPS), Schutz vor Brute Force (Rate-Limit beim Login), CSRF-sicher. Passwort-Reset über `./tulipa password`.
- Container laufen ohne Root-Rechte, nur die nötigen Ports (80/443) sind offen, Neustart automatisch (`restart: unless-stopped`).

### 3.3 Verwaltungsbefehl `./tulipa`
Ein einfaches Shell-Script mit verständlichen deutschen Ausgaben (Englisch per Sprachwahl):
`start`, `stop`, `restart`, `status`, `logs`, `update` (neueste Version holen + neu starten, Daten bleiben erhalten), `backup` (Datenbank-Sicherung mit Datum), `restore`, `password`, `setup`, **`doctor`**.
- **`./tulipa doctor`** prüft alles und erklärt Probleme in Klartext mit konkreter Lösung: Docker installiert/läuft? Container gesund? Ports 80/443 frei? Domain zeigt auf diesen Server? Datenquellen erreichbar? Speicherplatz? Datenbank lesbar? Uhrzeit synchron? Ausgabe pro Punkt ✅/⚠️/❌.

### 3.4 Fehler verständlich machen
- Im Dashboard nie rohe Stacktraces anzeigen. Jeder Fehler und jede Warnung erscheint als Karte nach dem Schema **„Was ist passiert?“ – „Ist das schlimm?“ – „Was kann ich tun?“** (DE/EN). Technische Details sind in einem ausklappbaren Bereich.
- Zentrale Fehlerkatalog-Datei (Fehlercode → Klartext DE/EN → Lösung). Dieselben Codes erscheinen in Logs, Dashboard und README-FAQ.
- Häufige Situationen müssen abgedeckt sein: Datenquelle nicht erreichbar oder Rate-Limit, veraltete Daten, Kill-Switch aktiv, Tagesverlustgrenze erreicht, keine passenden Token gefunden, Wechselkurs nicht verfügbar, Festplatte fast voll, Neustart nach Absturz.

### 3.5 Verständliche Sprache
- Dashboard komplett **zweisprachig (Deutsch Standard, Englisch umschaltbar)** über i18n-Dateien, keine fest eingebauten Texte.
- Fachbegriffe (Slippage, Drawdown, Profit Factor, Win Rate, Stop-Loss, Liquidität, Honeypot, Rug Pull …) haben ein **ⓘ-Symbol mit einer Erklärung in einem Satz**. Dazu gibt es eine Glossar-Seite.
- Leere Zustände zeigen „–“ bzw. „Noch keine Daten – der Bot sammelt gerade Informationen“, **niemals Beispielwerte**.

---

## 4. Datenquellen (kostenlos, ohne Key, sauber gekapselt)

- Gemeinsame Schnittstelle `ChainDataProvider` + ein Modul pro Chain (Solana, Ethereum, Base). Eine neue Chain braucht nur ein neues Provider-Modul + Konfiguration.
- Recherchiere und verwende nur aktuell dokumentierte, **kostenlose** Quellen. Kandidaten, die du jeweils an der offiziellen Doku verifizieren musst: **DexScreener API** (neue Paare, Preise, Liquidität, Volumen), **GeckoTerminal API** (Pools, OHLCV), **GoPlus Security API** (Token-Sicherheit EVM und Solana), **RugCheck** (Solana), **Honeypot.is** (EVM), öffentliche RPC-Endpunkte nur, wenn wirklich nötig. Wechselkurs USD→EUR über eine kostenlose Quelle mit EZB-Daten (z. B. Frankfurter API). Ist eine Quelle nicht kostenlos ohne Key nutzbar, ersetze sie oder lass die Funktion weg und dokumentiere das.
- Pro Quelle: Timeouts, Rate-Limiter **unterhalb** der dokumentierten Limits, Retry mit exponentiellem Backoff + Jitter, Cache, eindeutiger User-Agent.
- `docs/DATA_SOURCES.md`: URL, Zweck, Limits, Key nötig ja/nein, Stand der Prüfung (Datum).
- Bei Ausfall, veralteten oder widersprüchlichen Daten: **keine neuen Trades**, sichtbare Warnung im Dashboard. Bestehende Positionen werden weiter so gut wie möglich überwacht.

---

## 5. Sechs Agenten (Module mit festen Regeln, kein LLM)

Die „KI-Agenten“ sind regelbasierte, nachvollziehbare Python-Module. Es werden keine LLM-APIs verwendet, damit nichts kostet und alles erklärbar bleibt. Alle arbeiten chain-übergreifend, laufen per `asyncio` und melden Status + aktuelle Aufgabe an das Dashboard. Jeder Token ist eindeutig über `(chain, address)` identifiziert; die Chain ist Teil jedes DB-Schlüssels.

1. **SCOUT:** findet neue Memecoins/Paare auf allen drei Chains und beobachtet Volumen, Liquidität und Preisbewegung. Übergibt an den FILTER.
2. **FILTER:** prüft Liquidität (Höhe + Entwicklung), Volumen, Holder-Zahl/-Verteilung, Konzentration großer Wallets, Mint-/Freeze-Authority (Solana), Owner-Rechte/Proxy/Blacklist/Steuern (EVM), Honeypot-, Rug-Pull- und Pump-and-Dump-Muster, auffälliges Volumen. **Kritische Risiken = automatischer Ausschluss.** Jeder Ausschluss bekommt einen verständlichen Grund (DE/EN).
3. **ANALYST:** bewertet Momentum, Volatilität, Volumen, Liquidität, Ein- und Ausstiegspunkte. Vergibt einen Score von 0–100, der zwischen Chains vergleichbar ist, mit einer Begründung in Klartext. Ein hoher Score allein löst **nie** einen Trade aus.
4. **EXECUTOR:** nur virtuelle Trades. Realistischer Ausführungspreis durch chain-spezifisches Kostenmodell (Netzwerkgebühr, Priority Fee, DEX-Gebühr, Spread, Slippage abhängig von Positionsgröße/Liquidität, Price Impact, Verzögerung). Idempotente Orders (Schutz vor Duplikaten).
5. **RISK MANAGER:** zentrale, nicht umgehbare Instanz. **Jeder** Trade läuft technisch zwingend über ihn (siehe Abschnitt 6).
6. **LOGGER:** speichert Trades, Gewinne und Verluste, alle Agentenentscheidungen, abgelehnte Token mit Grund, Gebühren, Slippage, Fehler und Warnungen in SQLite und streamt sie per WebSocket ins Dashboard.

---

## 6. Risk Manager

- Virtuelles Startkapital 100 €. Alle Geldbeträge intern mit `Decimal`, nie mit Float.
- Max. geplanter Verlust pro Trade: **0,25 %** des aktuellen Kapitals. Max. Positionsgröße: **2 %**.
- **Tagesverlust-Schwelle 1 %** des Tagesstartkapitals: sofort keine neuen Trades, Kill-Switch „Tageslimit“ aktiv, Ereignis protokollieren, offene Positionen prüfen und mit realistischen Kosten über Ausstiege entscheiden. Hinweis im Dashboard: Die 1 % sind eine Stopp-Schwelle, keine Garantie (Slippage, Kurslücken).
- **Handelstag = Kalendertag in Europe/Berlin.** Das Tageslimit setzt sich um Mitternacht (Berliner Zeit) **automatisch** zurück.
- **Manueller Not-Aus** (großer Knopf im Dashboard + `./tulipa`-Befehl): wird **nur manuell** wieder aufgehoben, mit Bestätigungsdialog.
- Automatischer Stopp auch bei Systemfehlern, Datenausfall oder Inkonsistenzen.
- Pflicht-Stop-Loss bei jeder Position. Kein Averaging Down, keine Rettungskäufe, keine Vergrößerung von Verlustpositionen.
- Keine Trades bei veralteten oder unvollständigen Daten, unklaren Gebühren, zu wenig Liquidität oder fehlendem Wechselkurs.
- Mindestens 2:1 Chance-Risiko-Verhältnis, erwarteter Nettogewinn **nach** Gebühren und Slippage > 0. Folge, die in der README erklärt werden soll: Bei Positionen von ca. 2 € machen Netzwerkgebühren auf Ethereum fast jeden Trade unrentabel. Der Bot lehnt diese dann korrekt ab.
- Zustand (Kapital, Positionen, Risikostatus, Kill-Switch, Testphase) wird nach jedem Neustart vollständig aus der DB wiederhergestellt.

---

## 7. Auswertung, Chain-Vergleich, Zielmodul

- **Kennzahlen:** Gesamt-P&L, Nettoprofit nach allen Kosten, Win Rate, Ø Gewinn, Ø Verlust, Profit Factor, Max. Drawdown, Anzahl Trades, Ø Haltedauer, Gebühren gesamt, Slippage-Kosten. Jeweils getrennt nach Chain und Strategie.
- **Chain-Vergleich:** wo aktuell die meisten interessanten Bewegungen sind, wo die Liquidität reicht, wo die Kosten am niedrigsten sind, welche Strategie auf welcher Chain am besten funktioniert (nur auf Basis echter Paper-Daten).
- **Einfacher Backtest (ehrlich begrenzt):** Ein- und Ausstiegsregeln auf historischen OHLCV-Kursdaten aus kostenlosen Quellen, mit getrennten Zeiträumen für Training, Validierung und Test (zeitlich sortiert, kein Data Leakage). Klar dokumentieren: Sicherheitsmerkmale (Holder, Honeypot) lassen sich rückwirkend nicht rekonstruieren, Backtests sind deshalb nur ein grober Hinweis.
- **Zielmodul „1.000 € Netto pro Monat“:** Zeigt, welches Kapital bei welcher Monatsrendite nötig wäre (Tabelle), welche Rendite beim aktuellen Kapital nötig wäre (bei 100 €: +1.000 %/Monat, das soll das Modul nüchtern so sagen), wie stark Gebühren und Verluste wirken und wie realistisch das Ziel laut echten Paper-Ergebnissen ist. Unter einer Mindestdatenmenge (z. B. < 30 abgeschlossene Trades oder < 7 Tage) zeigt es **„Zu wenig Daten“**. Keine Prognosen.

---

## 8. Strategien und Freigabe

- Starte mit 2–3 einfachen, klar beschriebenen Strategien (z. B. Momentum nach Listing, Liquiditäts-Ausbruch), jede mit Beschreibung in Klartext (DE/EN).
- Das Optimierungsmodul darf **nur Vorschläge** erzeugen (neue Parameter + Begründung + Backtest-/Paper-Kennzahlen). Im Dashboard gibt es eine Seite **„Vorschläge“** mit „Freigeben“ / „Ablehnen“. Erst nach Freigabe wird die neue Version aktiv. Jede Version wird gespeichert und kann zurückgesetzt werden.

---

## 9. 30-Tage-Testphase

- Startdatum, Tageszähler und Tagesstatistiken in der DB; Fortschrittsbalken im Dashboard.
- Nach Tag 30 wird automatisch ein vollständiger Bericht erstellt (Markdown-Datei zum Download + Ansicht im Dashboard, Sprache DE/EN). Inhalt: alle Kennzahlen aus Abschnitt 7 nach Chain und Strategie, Kill-Switch-Ereignisse, Datenausfälle, ehrliches Fazit ohne Prognose.
- Danach läuft der Bot ganz normal im Paper-Modus weiter. Es gibt keinerlei Umschaltung.

---

## 10. Dashboard-Seiten

Technik: React + TypeScript (strict) + Vite + Tailwind CSS, Diagramme mit einer schlanken, verbreiteten Bibliothek, Live-Updates per WebSocket mit automatischem Reconnect.

1. **Start** (Startbildschirm), **Login**
2. **Übersicht:** Startkapital, aktuelles Kapital, Gesamt-/Tages-P&L, Nettoprofit, Win Rate, Profit Factor, Max. Drawdown, Kapitalkurve, 30-Tage-Fortschritt, **Ampel „Systemstatus“** (Grün = alles ok, Gelb = Warnung, Rot = gestoppt, jeweils mit einem Satz warum).
3. **Ziel:** Monatsziel, simulierter Nettogewinn, Abstand, nötige vs. tatsächliche Rendite, Kapitalbedarf-Tabelle.
4. **Chains:** Vergleich Solana / Ethereum / Base.
5. **Trading:** offene und geschlossene Positionen (Chain, Token, Einstieg, aktueller Preis, Stop-Loss, Take-Profit, Größe, P&L) mit Link zum Token auf DexScreener.
6. **Agenten:** Status + aktuelle Aufgabe aller sechs, erkannte, akzeptierte und abgelehnte Token mit Begründung.
7. **Sicherheit:** Tagesverlust in %, verbleibendes Tagesbudget, Kill-Switch-Status + Not-Aus-Knopf, Warnungen und Fehler (als Klartext-Karten).
8. **Vorschläge** (Strategie-Freigaben), **Bericht** (30 Tage), **Live-Logs**, **Einstellungen** (Sprache, optionale API-Keys, Passwort ändern), **Hilfe/Glossar**.

---

## 11. Technik, Datenbank, Qualität

- Backend: Python 3.12+, FastAPI, asyncio, httpx, Pydantic v2 (+ pydantic-settings), SQLite mit WAL-Modus und einfachen Migrationen. Abhängigkeiten mit festen Versionen (prüfe aktuelle stabile Versionen).
- Tabellen u. a.: tokens (mit chain), token_analyses, trades, positions, agents, strategies (versioniert), strategy_proposals, performance, fees, logs, risk_state, daily_stats, test_phase, settings.
- **Datenpflege:** Logs älter als 90 Tage automatisch löschen (konfigurierbar), Trades/Berichte nie. Automatisches tägliches DB-Backup, die letzten 7 bleiben erhalten.
- Konfiguration zentral, `.env.example` mit Kommentaren auf Deutsch und Englisch, `.gitignore` (u. a. `.env`, Datenbank, Backups, `node_modules`), keine Secrets im Code, Eingabevalidierung an allen API-Grenzen.
- Struktur: `backend/` (agents, api, core, chains, database, trading, risk, optimization, goals, tests), `frontend/` (src mit components, pages, services, i18n), `docs/`, `prompts/`, `install.sh`, `tulipa`, `docker-compose.yml`, `Caddyfile`, `README.md`, `README.en.md`, `LICENSE` (MIT), `CHANGELOG.md`.

### Tests (pytest, externe APIs immer gemockt, Tests brauchen kein Internet)
Alle sechs Agenten, Paper-Trading, Kostenmodell je Chain, Slippage, Stop-Loss, Positionsgrößen, Tagesverlustgrenze, Kill-Switch, Multi-Chain-Zuordnung, Datenbank, API-Endpunkte inkl. Login-Pflicht, Zielmodul, Optimierung/Freigabe, Wechselkurs-Ausfall. **Pflichtfälle:**
- Bei 1 % Tagesverlust wird kein neuer Trade eröffnet.
- Der Kill-Switch lässt sich von keinem Agenten und keinem API-Aufruf ohne Login umgehen.
- Es gibt keinen Live-Modus und keine Transaktions-/Signierfunktionen (statischer Test über Code und Abhängigkeiten).
- Ungültige oder veraltete Daten verhindern Trades.
- Ein Neustart stellt den Zustand exakt wieder her.
- Das Tageslimit wird um Mitternacht Berliner Zeit zurückgesetzt, der manuelle Not-Aus nicht.

Frontend: Typecheck + Lint + Build müssen fehlerfrei durchlaufen; ein paar Komponententests (Vitest) für Formatierung, i18n und leere Zustände.

### CI
GitHub Actions: Backend (ruff, mypy, pytest), Frontend (lint, typecheck, test, build), Docker-Image baut. Badge in der README.

---

## 12. README (das Herzstück für den Betreiber)

`README.md` auf **Deutsch** (Standard), `README.en.md` auf **Englisch**, oben jeweils ein Sprachlink. Schreibe für jemanden, der noch nie ein Terminal benutzt hat: kurze Sätze, nummerierte Schritte, jeder Befehl in einem eigenen Codeblock zum Kopieren, nach jedem Schritt „So sieht es aus, wenn es geklappt hat“.

Inhalt:
1. **Was ist das?** In drei Sätzen + großer Hinweis: nur Spielgeld, keine Finanzberatung, Paper-Ergebnisse ≠ echte Ergebnisse.
2. **Was brauche ich?** Ein Linux-Server (Ubuntu 24.04 oder Debian 12 empfohlen, mind. 2 GB RAM / 1 vCPU / 20 GB), optional eine Domain. Kosten grob einordnen, ohne Werbung für einen bestimmten Anbieter.
3. **Schritt für Schritt:** Server mieten → mit SSH verbinden (Windows, macOS, Linux erklärt) → Installationsbefehl kopieren → Assistent beantworten → Dashboard öffnen und einloggen.
4. **Erste Schritte im Dashboard:** was man auf welcher Seite sieht, was in den ersten Stunden normal ist (z. B. noch keine Trades).
5. **Alltag:** `./tulipa status`, `update`, `backup`, `stop`/`start`, Not-Aus.
6. **Probleme lösen:** Zuerst immer `./tulipa doctor`. Danach eine **FAQ mit den 10–15 häufigsten Problemen** (Seite nicht erreichbar, Passwort vergessen, Domain ohne HTTPS, „Datenquelle nicht erreichbar“, Rate-Limit, Kill-Switch aktiv, Festplatte voll, keine Trades seit Stunden, Update fehlgeschlagen …), jeweils mit Ursache und Lösung in Klartext und Verweis auf die Fehlercodes.
7. **Glossar** der Fachbegriffe.
8. **Für Entwickler** (am Ende, eingeklappt): Architektur, lokale Entwicklung, Tests, Datenquellen, Entscheidungen.

Wenn möglich, erstelle echte Screenshots des laufenden Dashboards (z. B. mit Playwright) für die README. Ist das nicht möglich, lass sie weg. **Keine Fake-Bilder.**

---

## 13. Phasen (nach jeder Phase: Tests ausführen, Fehler beheben, Git-Commit)

1. Ordner analysieren, Projektstruktur, Branding/Logo, Git-Repo initialisieren.
2. Konfiguration, Datenbank, Migrationen, Chain-Provider + Datenquellen (Doku verifizieren).
3. Sechs Agenten.
4. Paper-Trading-Engine mit chain-spezifischem Kostenmodell.
5. Risk Manager, Stop-Loss, Kill-Switch, Wiederherstellung nach Neustart + Tests.
6. Auswertung, Backtest, Chain-Vergleich, Zielmodul, Strategie-Vorschläge.
7. API + Login + WebSocket, Dashboard (DE/EN), Fehlerkatalog.
8. Docker, Caddy, `install.sh`, `./tulipa` inkl. `doctor`. Stack lokal bauen und starten, Smoke-Test (Login, Dashboard lädt, WebSocket verbindet, Agenten laufen).
9. 30-Tage-Dokumentation und automatischer Bericht.
10. README (DE/EN), docs, CI, LICENSE, CHANGELOG. Gesamte Testsuite + Frontend-Build + Docker-Build, alles grün.
11. **Veröffentlichen** (Abschnitt 14).

Gib nach jeder Phase eine kurze Zusammenfassung: was erstellt wurde, welche Tests **tatsächlich** gelaufen und bestanden sind.

---

## 14. Veröffentlichung auf GitHub

- Commits im Conventional-Commits-Stil (`feat:`, `fix:`, `docs:`, `test:`, `chore:`), sinnvoll pro Phase.
- Vor dem Push: `git status` prüfen und sicherstellen, dass keine `.env`, keine Datenbank, keine Backups, keine Keys und kein `node_modules` im Repo landen (`git ls-files` kontrollieren).
- Prüfe `gh auth status`. Ist der Nutzer nicht eingeloggt, brich hier ab und erkläre in einem Satz, dass er `gh auth login` ausführen soll.
- Erstelle ein **öffentliches** Repo `tulipa` unter dem eingeloggten Account und pushe:
  `gh repo create tulipa --public --source=. --remote=origin --push --description "Y NOT AI TRADING – multi-chain memecoin paper-trading bot (virtual money only) with a beginner-friendly dashboard"`
  Existiert der Name bereits, wähle `tulipa-ynot`.
- Setze Topics (z. B. `paper-trading`, `solana`, `ethereum`, `base`, `fastapi`, `react`, `self-hosted`, `trading-bot`) und erstelle ein Release `v1.0.0` mit kurzen Release-Notes.
- Gib zum Schluss die Repo-URL aus, dazu den **einen Installationsbefehl**, den der Betreiber auf seinem Server ausführen muss.

**Beginne jetzt mit Phase 1.**
