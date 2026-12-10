# TULIPA – Konfigurations-Prompt für Claude Code („Operation Stellschraube“)

> Projekt: **Tulipa** (Repo `timur-manjosov/tulipa`, Produktname in der Oberfläche **Y NOT AI TRADING**).
> Multi-Chain-Memecoin-**Paper-Trading**-Bot (nur virtuelles Geld) mit Web-Dashboard. Version **1.1.0** ist veröffentlicht (PR #1 gemergt, Tag `v1.1.0`).
> Ziel dieses Laufs: **Version 1.2.0** – jede Person richtet Tulipa **individuell** ein (Startkapital, Gewinnziel, Risikoprofil, Chains, Testdauer), ohne Programmierkenntnisse, per Einrichtungsassistent auf dem Server **und** später im Dashboard. Unrealistische Kombinationen werden **nicht verboten**, sondern **mathematisch erklärt** („100 € Startkapital und 10.000 € Gewinn – das passt nicht zusammen, und hier ist die Rechnung“).
> Das Design-Update ist ein **eigener, späterer Lauf** (`DESIGN-PROMPT.md`). In diesem Lauf werden bestehende Komponenten wiederverwendet, kein Redesign.
> Arbeite diesen Prompt **vollständig und selbstständig** ab, von der Prüfung bis zum Pull Request.

---

## 0. Rolle und Arbeitsweise

Du bist ein erfahrener Senior Software Engineer (Python/asyncio/FastAPI, SQLite, React/TypeScript, Bash, Docker) mit Gespür für sichere Konfigurationssysteme und gute Kommandozeilen-Erfahrung für Einsteiger.

- **Autonom.** Stelle keine Rückfragen. Triff sinnvolle Entscheidungen und dokumentiere sie kurz in `docs/DECISIONS.md` (neue Einträge ab **D33**, bestehende nicht umschreiben).
- **Ehrlichkeit vor Eindruck.** Behaupte nie, etwas getestet oder gemessen zu haben, was du nicht ausgeführt hast. Trenne im Bericht strikt: **gemessen**, **simuliert**, **gerechnet** und **nicht geprüft**. Erfinde keine Zahlen.
- **Code ist die Wahrheit.** Abschnitt 1 enthält Befunde aus einer Analyse vom 10.12.2026. Prüfe jeden Befund kurz am Code nach, bevor du darauf aufbaust. Widerspricht der Code dem Prompt, gilt der Code. Halte die Abweichung im Abschlussbericht fest.
- **Entscheidungsregel bei Zielkonflikten:** Sicherheitsregeln > Korrektheit > Einsteigerfreundlichkeit > Performance > Optik.
- **Einfach vor clever.** Keine neue Infrastruktur, keine neuen schweren Abhängigkeiten. Neue Pakete nur, wenn es mit Bordmitteln keine vernünftige Lösung gibt: feste Version, Begründung in `docs/DECISIONS.md`, `tests/test_safety.py` bleibt grün.
- **Kleine Schritte.** Conventional Commits (`feat:`, `fix:`, `test:`, `docs:`, `chore:`, `ci:`). **Pushe den Branch nach jeder Phase.**
- Lege zu Beginn eine Aufgabenliste an und hake sie ab. Nach jeder Phase 3–6 Zeilen Zwischenstand: was geändert wurde, welche Prüfungen **tatsächlich** liefen.
- Der Ordner `prompts/` bleibt unverändert, **außer** dass du diese Datei dort ablegen darfst, falls sie fehlt.

---

## 1. Ausgangslage und Erkenntnisse (Analyse vom 10.12.2026)

Alles hier ist Ausgangswissen, kein Auftrag. Die Aufträge stehen ab Abschnitt 4.

### 1.1 Repo-Stand (am 10.12.2026 geprüft)
- `main` enthält v1.1.0 (`VERSION` = `1.1.0`), Tags `v1.0.0` und `v1.1.0`. Mehrere Dependabot-PRs wurden direkt gemergt, darunter **`Dockerfile`: `node:24-alpine` → `node:25-alpine`**.
- **Problem:** Node 25 ist laut `endoflife.date/node` und `nodejs.org/about/releases` **End-of-Life**. Aktuelle LTS-Linien sind **24 („Krypton“)** und **26 („Lithium“**, LTS seit Oktober 2026, Security-Support laut `endoflife.date` bis April 2029). Node 27 ist Alpha. Der Frontend-Build in der Dockerfile-Stufe 1 läuft damit auf einer nicht mehr gepflegten Version. → Paket H.
- Backend-Qualität laut v1.1.0-Stand: `ruff`, `mypy --strict`, Tests grün (Zahl am Anfang selbst prüfen), Frontend-Lint/Typecheck/Vitest/Build grün.

### 1.2 Wo „feste“ Werte stecken
- `backend/core/config.py` → `Settings` (pydantic-settings, Präfix `TULIPA_`, `lru_cache`, **veränderbares** Objekt; Tests ändern Felder direkt, z. B. `settings.max_open_positions = 2` in `tests/test_risk.py`). Relevante Felder: `start_capital_eur=100`, `max_risk_per_trade_pct=0.25`, `max_position_pct=2`, `daily_loss_limit_pct=1`, `max_open_positions=5`, `min_reward_risk=2`, `reentry_cooldown_hours=24`, `test_phase_days=30`.
- `backend/goals/goal.py`: `TARGET_EUR = Decimal(1000)`, feste Rendite-Stufen; Ziel „1.000 € netto pro Monat“ ist außerdem **hartcodiert** in `goals/report.py` (DE/EN-Texte), `frontend/src/i18n/{de,en}.json` (u. a. `goal.title`, `goal.requiredText`), den READMEs und der Hilfe.
- „100 € virtuell“ steht fest in `i18n` (`start.badgeVirtual`), `install.sh` (Hinweistexte), beiden READMEs, `agents/orchestrator.py` (Logzeile beim ersten Start nutzt schon `settings.start_capital_eur`).
- Konstanten im Risk Manager, die **bleiben**: `MIN_POSITION_EUR = 0.50`, `MAX_PRICE_IMPACT = 1 %`, `MAX_FILL_DRIFT_PCT = 3`. Filter-Schwellen (`FilterRules`, z. B. `min_liquidity_usd = 8000`) bleiben ebenfalls fest.
- Kostenparameter je Chain (`ChainCostParams`): DEX-Gebühr 0,30 %, Spread 0,10 %, Basis-Slippage 0,30 % (alle drei Chains gleich). Netzwerkgebühr: Solana 5.000 Lamports + `solana_priority_fee_sol` (0,0002 SOL); EVM `(gas_gwei + priority_gwei) × 180.000 Gas × ETH-Preis` (+ L1-Datenanteil), live aus `provider.network_fee_usd()`, gecacht in `risk.fee_cache`.
- Strategien (aus `trading/strategies.py`): Momentum `stop 10 %`, `tp 35 %`, Zeit-Stopp 120 min; Liquiditäts-Ausbruch `stop 9 %`, `tp 30 %`, Zeit-Stopp 180 min. Die aktive Parameterversion steht in der DB (`strategies`), nicht nur im Code.

### 1.3 Kritischer Befund: Das Startkapital steckt auch im Ledger
- `RiskManager.load()` legt beim **ersten Start** `risk_state.cash_eur = settings.start_capital_eur` an (`risk/manager.py`, `__init__`/`load`).
- `RiskManager.verify_consistency()` prüft bei **jedem Start**: `cash == start_capital + Σ(closed.pnl) − Σ(open.cost)`. Weicht das ab, ruft sie `halt(…)` auf → **automatischer Sicherheitsstopp** („Kapital-Abgleich passt nicht“).
- Folge: Wer bei einer **bestehenden** Datenbank `TULIPA_START_CAPITAL_EUR` ändert, löst beim nächsten Start einen Sicherheitsstopp aus. Außerdem rechnen `goals/report.py`, `goals/equity.py`, `goals/goal.py`, `trading/metrics.py` und `api/routes.py` (Overview, Equity, Report, `/api/public/info`) mit `settings.start_capital_eur`.
- **Konsequenz für das Design:** Das Startkapital ist **Teil eines Testlaufs** und kann nur mit einem **neuen Testlauf** geändert werden (Backup → Archiv → Zurücksetzen). Alle anderen Regeln (Risiko, Ziel, Limits) wirken nur auf **künftige Entscheidungen** und dürfen im laufenden Betrieb geändert werden – protokolliert und im Bericht sichtbar.

### 1.4 Wie Einstellungen heute fließen
- `.env` (von `install.sh` / `./tulipa setup` geschrieben) enthält nur Modus, Sprache, Domain, Retention, Backup-Anzahl, Image-Tag. `docker-compose.yml` reicht sie per `env_file` an den Container.
- DB-Tabelle `settings` (`key`/`value`, Migration 1) enthält nur `language` und `coingecko_demo_key`. API: `GET/PUT /api/settings` (nur diese zwei). Schreiben per `Database.set_setting`.
- `./tulipa` (Bash) ruft serverseitige Hilfsbefehle per `python -m core.cli …` **im App-Container** auf (`core/cli.py`, `argparse`, Unterbefehle u. a. `set-password`, `killswitch`, `backup`, `restore`, `status`, `watch`, `check-db`, `check-sources`). Der Not-Aus wirkt prozessübergreifend über die DB (`RiskManager.sync_from_db()`). **Dieses Muster ist die Vorlage** für Profiländerungen per CLI.
- Migrationen: `database/migrations.py` (Liste, aktuell 2 Einträge; die nächste ist Nr. 3). `Database.backup_to()` und `core.cli backup/list-backups/restore` existieren.

### 1.5 Rechenmodell für die Plausibilität (Prototyp, am 10.12.2026 in Python gerechnet – **gerechnet, nicht am Markt gemessen**)
Alle Größen sind Anteile des **aktuellen Eigenkapitals** (Positionen werden in % des Kapitals bemessen → Zinseszins). Eingaben: Startkapital `C`, Ziel-Nettogewinn `T`, Zieltage `N`, Regeln, Strategieparameter `s` (Stop) und `g` (Take-Profit) als Anteile.

```
p  = max_position_pct / 100                 r = max_risk_per_trade_pct / 100
k  = 2 · (dex_fee + spread/2 + base_slippage) / 100          # Rundreise-Kosten, Standard: 1,30 %
f  = min(p, r / (s + k))                    # Positionsanteil: Deckel oder Risikobudget, was zuerst greift
G  = f · (g − k)        # Gewinn eines Treffers, Anteil am Kapital     (Standard ≈ 0,674 %)
L  = f · (s + k)        # Verlust eines Fehltreffers                   (Standard ≈ 0,226 %)
a  = −ln(1 − L)         b = ln(1 + G)
m  = (C + T) / C                            # Zielfaktor
d  = m^(1/N) − 1                            # nötige Tagesrendite (Zinseszins)
p_be  = a / (a + b)                         # Break-even-Trefferquote (Wachstum 0), Standard ≈ 25,2 %
n_all = ln(m) / (b · N)                     # nötige Trades/Tag, wenn JEDER Trade gewinnt
p_req(t) = ( ln(m)/(t·N) + a ) / ( a + b )  # nötige Trefferquote bei t Trades pro Tag; > 1 ⇒ nicht erreichbar
t_max = max_open_positions · 1440 / min(Zeit-Stopp der aktiven Strategien in min)   # Deckel der Regeln (Standard: 5·1440/120 = 60/Tag)
```
Orientierungswerte (Standardregeln `p=2 %, r=0,25 %, s=10 %, g=35 %, k=1,3 %`, `N=30`, Annahme `t=5` Trades/Tag; Toleranz ±0,5 Prozentpunkte):

| Startkapital → Gewinnziel | Zielfaktor `m` | Tagesrendite `d` | `p_req(5/Tag)` | nötige Trades/Tag bei 50 % Trefferquote | `p_req(60/Tag)` |
|---|---|---|---|---|---|
| 100 € → +10 € | 1,10 | 0,32 % | 32,3 % | 1,4 | 25,8 % |
| 100 € → +20 € | 1,20 | 0,61 % | 38,7 % | 2,7 | 26,3 % |
| 100 € → +50 € | 1,50 | 1,36 % | 55,3 % | 6,1 | 27,7 % |
| 100 € → +100 € | 2,00 | 2,34 % | 76,7 % | 10,4 | 29,5 % |
| 100 € → +1.000 € (heutiger Standard) | 11,0 | 8,32 % | **203 %** (nicht erreichbar) | 35,9 | 40,0 % |
| 100 € → +10.000 € | 101 | 16,63 % | **368 %** (nicht erreichbar) | 69,1 | 53,7 % |
| 1.000 € → +100 € | 1,10 | 0,32 % | 32,3 % | 1,4 | 25,8 % |

Zwei Dinge sind wichtig, und beide gehören **ehrlich** in die Texte:
1. **Das Modell hängt nur vom Verhältnis `T/C` ab**, nicht vom Betrag. +10 % sind bei 100 € und bei 1.000 € gleich schwer. Die Höhe des Kapitals ändert nur die **Nebenbedingungen** (Mindestposition, Gebühren, Pool-Tiefe, siehe 1.6).
2. **Die Aussage „unmöglich“ ist immer relativ zum angenommenen Tempo** `t`. Bei `t=5` ist +10.000 € unmöglich (selbst wenn jeder Trade gewinnt, wären ≈ 23 Trades/Tag nötig). Beim theoretischen Maximum `t_max = 60` (jede Position sofort ersetzt, rund um die Uhr, kein Pool-Limit) bräuchte man 54 % Trefferquote – rechnerisch nicht ausgeschlossen, praktisch aber weit außerhalb dessen, was die Datenpipeline liefert. **Das Modell ist absichtlich optimistisch** (keine Überlappung der Slots, keine Volatilitäts-Slippage, kein Preiseinfluss, Trefferquote unabhängig). Wenn selbst dieses optimistische Modell das Ziel nicht hergibt, ist die Aussage belastbar.

### 1.6 Nebenbedingungen, die sich aus dem Code ergeben (gerechnet)
- **Mindestposition:** `MIN_POSITION_EUR = 0,50 €`. Ist `Startkapital × p < 0,50 €`, kann der Bot **nie** handeln (`R_SMALL`). Bei Standardregeln: unter 25 € Startkapital (10 € → 0,20 €, 20 € → 0,40 €, 25 € → 0,50 €). Bei dem risikobegrenzten Fall `f = r/(s+k)` entsprechend mit `f`.
- **Slots:** `max_open_positions × f` darf 100 % nicht überschreiten, sonst können nie alle Plätze gleichzeitig belegt werden (Standard 5 × 2 % = 10 %, Beispiel „mutig“ 8 × 5 % = 40 %).
- **Tagesgrenze:** Bei `daily_loss_limit_pct = 1 %` und `L ≈ 0,226 %` beenden ≈ **4,4 Fehltreffer** den Handelstag. Ist das Tageslimit **kleiner als ein einzelner Verlust** (`daily < L`), beendet bereits der erste Fehltreffer den Tag.
- **Pool-Kapazität:** Der Risk Manager lehnt Käufe ab, wenn der Preiseinfluss > `MAX_PRICE_IMPACT = 1 %` ist (`impact = x / (liquidity/2 + x)`). Daraus folgt `x_max = liquidity / 198`. Beim Filter-Minimum von 8.000 $ Liquidität sind das ≈ **40 $** pro Kauf; 2.000 € Positionsgröße (≈ 2.300 $) bräuchten Pools ab ≈ **455.000 $** Liquidität. Zu **großes** Kapital ist also ebenso unplausibel wie zu kleines.
- **Feste Gebühr pro Swap:** Solana ≈ `(5.000/1e9 + 0,0002) SOL × SOL-Preis` (Rechenbeispiel mit angenommenen 150 $: ≈ 0,031 $; das sind ≈ 2,7 % einer 2-€-Position pro Rundreise). Ethereum bei **angenommenen** 0,1 / 0,5 / 2 gwei und ETH 3.000 $: 0,08 / 0,30 / 1,11 $ pro Swap, also 7 % / 26 % / 96 % einer 2-€-Position pro Rundreise. **Das sind Rechenbeispiele mit angenommenen Preisen, keine Marktdaten.** Die echte Prüfung nutzt `provider.network_fee_usd()` live.
- Die Kostenformeln in `trading/costs.py` und die Risikoprüfung in `risk/manager.py` (`evaluate_entry`) sind die Quelle der Wahrheit. Nutze **dieselben Konstanten und Funktionen** (importieren, nicht kopieren), damit sich Plausibilitätsprüfung und echter Handel nie auseinanderentwickeln.

### 1.7 Nicht geprüft
- Es gibt **keine echten Handelsergebnisse**, aus denen man eine realistische Trefferquote oder Handelsfrequenz ableiten könnte. Der Default `t = 5` Trades/Tag ist eine **bewusst konservative Annahme**, kein Messwert.
- Ob `docker compose run -it` unter WSL2/macOS/`curl | bash` überall ein TTY bekommt, ist ungetestet. Plane einen sauberen Rückfall ein (Abschnitt 7).

---

## 2. Unverrückbare Leitplanken

Alle Regeln aus `prompts/MASTER-PROMPT.md` Abschnitt 1 und aus dem Überarbeitungs-Prompt von v1.1.0 gelten weiter. Besonders:

1. **Nur Paper-Trading.** Kein Live-Modus, keine Wallets, Keys, Signaturen. `tests/test_safety.py` (Backend **und** Frontend) bleibt grün. Eine Einstellung darf **niemals** Geld, Schlüssel oder Live-Handel einführen.
2. **Die Entscheidungslogik des Risk Managers bleibt Zeile für Zeile gleich.** Erlaubt ist ausschließlich, dass die **Werte** (`max_risk_per_trade_pct` usw.) aus dem Profil statt nur aus `.env` kommen. Mit dem **Standardprofil** müssen alle Entscheidungen **identisch** zu v1.1.0 sein: Die deterministischen Regressionstests (`tests/test_regression.py`, `tests/test_risk.py`, `tests/test_pipeline.py`) laufen **unverändert** weiter; ändere sie nicht, um sie grün zu bekommen.
3. **Strategien, Kostenmodell, Filter-Schwellen, ANALYST-Score bleiben unverändert.** Die Plausibilitätsprüfung **liest** sie, ändert sie nicht.
4. **Nichts wird verboten, außer was das Programm kaputt machen würde.** „Harte“ Grenzen gibt es nur gegen Abstürze und Unsinn (nicht numerisch, ≤ 0, Überlauf, mehr als 2 Nachkommastellen bei Euro). **Jede andere Kombination ist erlaubt**; sie bekommt eine **Einordnung** (Abschnitt 6). Ein Hinweis darf nie blockieren – höchstens eine ausdrückliche Bestätigung verlangen („Ich habe verstanden und möchte genau so starten“).
5. **Geld ist `Decimal`**, in SQLite als TEXT; im Plausibilitätsmodul darf für `ln`/`exp` `Decimal.ln()` oder `float` genutzt werden, Ergebnisse werden mit dokumentierter Genauigkeit in `Decimal` zurückgegeben; Ein-/Ausgaben der API sind Strings.
6. **Migrationen sind nur anhängend.** Eine v1.1.0-Datenbank (mit Positionen, Trades, offenen Positionen) muss ohne Datenverlust und **ohne Sicherheitsstopp** auf 1.2.0 hochziehen. Teste das mit einer echten v1.1.0-Datenbank (analog `tests/test_migration_v1.py` und seiner Fixture).
7. **Datenschutz/Sicherheit:** keine Telemetrie, kein CDN, strenge CSP unverändert (`script-src 'self'`, `connect-src 'self'`, `font-src 'self'`). Alle neuen Endpunkte hinter Login **und** CSRF wie die bestehenden. Eingaben werden serverseitig validiert, nie nur im Browser.
8. **Einsteigerfreundlich:** kurze Texte, DE **und** EN immer beide (i18n-Paritätstest), Fehler als Karten „Was ist passiert? – Ist das schlimm? – Was kann ich tun?“, neue Fehlercodes in `core/errors.py` **und** README-FAQ (neuer Bereich **TUL-7xx**).
9. **Standardverhalten unverändert:** Wer nichts eingibt (`--yes`, Enter, nichts ändern), bekommt **exakt** v1.1.0: 100 €, Ziel 1.000 € in 30 Tagen, Risikoprofil „Standard“, alle drei Chains, 30 Testtage.

---

## 3. Arbeitsumgebung und Testmethode

- Die Claude-Code-Web-Sandbox erreicht die Daten-APIs vermutlich nicht. Das ist für diesen Lauf **kein Problem**: Nichts hier braucht echte Marktdaten. Tests laufen mit Fakes (`tests/fakes.py`, `tests/system.py`) und ohne Internet (`conftest.py` sperrt Sockets).
- Prüfe `docker --version`. Ohne Docker sind `install.sh`/Compose nicht ausführbar: dann `bash -n`, `shellcheck` (falls installierbar) und gezielte Python-Tests des Assistenten (Eingabe über gemocktes `stdin`), und nenne den Rest im Bericht **ungetestet**. Die CI deckt die Lücke ab (CI-Smoke-Test, Abschnitt 10).
- Für Bildschirmfotos und Ausprobieren gibt es `python -m bench.demo` (echte App mit simuliertem Markt, D30). Nutze es, um den Dashboard-Teil einmal real zu sehen; Screenshots bleiben als „simuliert“ gekennzeichnet.

---

## 4. Paket H – Hygiene (klein, zuerst)

1. `Dockerfile` Stufe 1: `node:25-alpine` ersetzen durch eine **LTS-Linie**. Prüfe auf Docker Hub, dass das Tag existiert. Bevorzugt `node:26-alpine`; wenn Build/Tests dort scheitern, `node:24-alpine`. Prüfe auch `actions/setup-node` und `node-version` in `.github/workflows/*.yml` sowie den Entwicklerabschnitt der READMEs und gleiche an.
2. `.github/dependabot.yml`, Abschnitt `docker`: Hauptversionssprünge von `node` **ignorieren** (`ignore: - dependency-name: "node"  update-types: ["version-update:semver-major"]`), damit Dependabot nicht wieder auf Nicht-LTS-Linien springt. Kommentar mit Begründung und Link zur Node-Release-Seite. Prüfe die Syntax gegen die offizielle Dependabot-Doku.
3. Kurzer Eintrag in `docs/DECISIONS.md` (D33) mit Quelle und Datum.

---

## 5. Paket P – Profil-Kern (Backend)

**Ziel:** Ein **Profil** (Testlauf + Regeln) als einzige Wahrheit, in der DB, mit Protokoll, Registry und sauberer Übernahme in das laufende Programm.

### 5.1 Einstellungs-Registry (`backend/core/profile.py`)
Eine deklarative Liste `SettingSpec` (Datenklasse) – **ein Ort**, aus dem Validierung, API, CLI, Assistent, Dashboard und Doku gespeist werden:

`key`, `kind` (`money`, `percent`, `int`, `days`, `choice`, `set`), `default`, harte Grenzen `hard_min`/`hard_max`, `decimals`, Gruppe, `apply_mode`, Titel/Hilfe/Beispiel in DE **und** EN (kurz, in Alltagssprache), Einheit.

`apply_mode`: `live` (wirkt ab der nächsten Entscheidung), `restart` (nach automatischem Neustart), `new_run` (nur mit neuem Testlauf).

Startumfang (Standardwerte = heutige Werte, harte Grenzen sind nur Schutz vor Unsinn und werden im Code begründet):

| Schlüssel | Standard | Harte Grenzen | Wirkung |
|---|---|---|---|
| `start_capital_eur` | 100 | 1 … 100.000.000, ≤ 2 Nachkommastellen | `new_run` |
| `test_phase_days` | 30 | 1 … 3650 | `live` |
| `goal_net_eur` | 1000 (0 = „kein Ziel“) | 0 … 1.000.000.000 | `live` |
| `goal_days` | 30 | 1 … 3650 | `live` |
| `max_risk_per_trade_pct` | 0,25 | > 0 … 100 | `live` |
| `max_position_pct` | 2 | > 0 … 100 | `live` |
| `daily_loss_limit_pct` | 1 | > 0 … 100 | `live` |
| `max_open_positions` | 5 | 1 … 50 | `live` |
| `min_reward_risk` | 2 | 1 … 20 | `live` |
| `reentry_cooldown_hours` | 24 | 0 … 720 | `live` |
| `chains` | solana, ethereum, base | mindestens 1 | `restart` |

Nicht aufnehmen: Pipeline-Tuning (`watch_interval_s` usw.), Filter-Schwellen, Strategieparameter (die ändert der Vorschlags-Mechanismus). Die Registry muss aber so gebaut sein, dass weitere Einstellungen später mit wenigen Zeilen dazukommen.

### 5.2 Risikoprofile (Presets)
Drei Presets, die **nur** die sechs Regelwerte setzen (`max_risk_per_trade_pct`, `max_position_pct`, `daily_loss_limit_pct`, `max_open_positions`, `min_reward_risk`, `reentry_cooldown_hours`):
- **Standard** = exakt die heutigen Werte (0,25 / 2 / 1 / 5 / 2 / 24).
- **Vorsichtig** (Startvorschlag: 0,10 / 1 / 0,5 / 3 / 2 / 48) und **Mutig** (Startvorschlag: 0,50 / 5 / 3 / 8 / 2 / 12). Prüfe die Vorschläge mit dem Plausibilitätsmodul (keine Regelwidersprüche, `max_open × f ≤ 100 %`), passe sie nur bei einem begründeten Fehler an und halte die endgültigen Werte samt Begründung in `docs/DECISIONS.md` fest. Ein Preset ist **kein** eigener Schlüssel: Es ist nur eine Abkürzung, die die sechs Werte setzt. Das aktive Preset wird aus den gespeicherten Werten **abgeleitet** (`custom`, wenn sie zu keinem passen).
- Jede Preset-Anzeige nennt die **Folgen in Euro** für das gewählte Kapital („Pro Trade riskierst du höchstens 0,25 €, eine Position ist höchstens 2,00 € groß, bei −1,00 € Tagesverlust stoppt der Bot“).

### 5.3 Speicherung und Übernahme
- **Migration 3** (nur anhängend): Tabellen `profile` (`key` PK, `value`, `updated_at`), `profile_changes` (append-only: `id`, `ts`, `key`, `old`, `new`, `source` ∈ `wizard|dashboard|cli|seed|newrun`, `note`), `archived_runs` (`id`, `started_at`, `ended_at`, `start_capital_eur`, `end_equity_eur`, `net_pnl_eur`, `trades`, `profile_json`, `backup_file`) und ein Zähler `profile_rev` (z. B. Zeile in `settings`) für die Änderungserkennung.
- **Reihenfolge beim Start** (`api/main.py` `lifespan`): DB verbinden → migrieren → **ausstehenden neuen Testlauf anwenden** (5.4) → Profil laden bzw. **einmalig säen** → Profil **auf das `Settings`-Objekt anwenden** → `Orchestrator` bauen. `Settings` bleibt Träger der Werte, damit `risk/`, `agents/` und Tests unverändert lesen (`self.settings.max_open_positions` usw.). Ungültige Werte in der DB (manuell kaputtgemacht) → Standardwert + Logzeile + Warnung, **kein Absturz**.
- **Säen (`seed`)**: gibt es noch kein Profil, werden Werte aus `Settings`/Umgebung (`TULIPA_*`) übernommen. **Upgrade von v1.1.0:** Das Startkapital wird aus dem **Ledger rekonstruiert**, nicht aus der Umgebung: `start = risk_state.cash + Σ(open.cost) − Σ(closed.pnl)` (Umkehrung von `verify_consistency`). So kann beim Upgrade **nie** ein Sicherheitsstopp entstehen. Weicht das Ergebnis vom `.env`-Wert ab, nur eine Info-Logzeile. Danach gilt: **Die DB gewinnt.** `TULIPA_START_CAPITAL_EUR` & Co. sind nur noch Startwerte für die allererste Einrichtung; `./tulipa doctor` zeigt eine Info, wenn `.env` und Profil abweichen.
- **Änderungen im laufenden Betrieb:** `ProfileService.update(changes, source, accept_warnings)` validiert (harte Grenzen), schreibt `profile` + `profile_changes` in **einer** Transaktion, erhöht `profile_rev` und wendet `live`-Werte sofort auf `Settings` an. Der App-Prozess prüft `profile_rev` im bestehenden `health`-Zyklus (`Orchestrator.health_cycle`, alle 5 s) und übernimmt Änderungen der **CLI** (anderer Prozess) – nach dem Vorbild von `RiskManager.sync_from_db()` (aufgerufen in den Zyklen in `agents/orchestrator.py`). Beachte: `health_cycle` schreibt bereits einen Laufzeit-Schnappschuss in die Tabelle `settings`; die neuen Schlüssel dürfen dem nicht in die Quere kommen. Änderungen am **Startkapital** über `update` werden **abgelehnt** („dafür braucht es einen neuen Testlauf“).
- Bei jeder Änderung: Logzeile (DE/EN), Event auf dem Bus, Eintrag im Verlauf. Der Abschlussbericht des Testlaufs (`goals/report.py`) listet **Startprofil** und **alle Regeländerungen während des Laufs** (Zeitpunkt, alt → neu). Ohne diese Liste wäre ein Ergebnis nicht vergleichbar.

### 5.4 Neuer Testlauf (`new_run`)
Gemeinsame, getestete Funktion `apply_new_run(db, settings, new_values)`:
1. **Automatisches Backup** (`Database.backup_to`), Dateiname im Archiv vermerken.
2. Eine Transaktion: Zusammenfassung des alten Laufs in `archived_runs`; **Handelsdaten zurücksetzen** und Start neu setzen. Entscheide am Schema (`database/migrations.py`) und dokumentiere in `docs/DECISIONS.md`. Vorschlag: zurücksetzen `positions`, `trades`, `fees`, `performance`, `daily_stats`, `risk_state`, `kill_switch_events`, `test_phase`, `reports`(Zeilen; Dateien auf der Platte bleiben); behalten `settings`, `profile`, `profile_changes`, `archived_runs`, `sessions`, `logs`, `strategies`, `strategy_proposals`, `candles`, `token_analyses`, `snapshots`; `tokens` mit Status `traded` auf `expired` setzen. Neue Werte ins Profil (Quelle `newrun`).
3. Danach muss `verify_consistency()` mit dem **neuen** Startkapital bestehen (Test!).
4. **Ablauf aus dem laufenden Programm:** Der Endpunkt/Befehl legt nur einen **Auftrag** (`pending_newrun`, JSON in `settings`) ab und löst einen **sauberen Neustart** aus (Prozess beendet sich geordnet; Docker startet ihn über `restart: unless-stopped` neu – prüfe, dass die Richtlinie in `docker-compose.yml` **und** `docker-compose.local.yml` greift). Beim nächsten Start wird der Auftrag **vor** dem Laden des Risk Managers angewendet. So gibt es keine halbfertige Zustandsumschaltung im laufenden Prozess. Läuft die App ohne Container (Entwicklung), zeigt das Dashboard „Bitte neu starten“.
5. Die CLI (`./tulipa newrun`) macht dasselbe: Auftrag schreiben, App neu starten.

### 5.5 Chains
`chains` filtert `chains.registry.build_providers`/die Schleifen so, dass nur aktivierte Chains laufen (Scout, Filter, Watch, Monitor). Offene Positionen einer **deaktivierten** Chain werden weiter überwacht und regulär geschlossen (kein „Vergessen“ von Positionen!), es werden nur keine neuen eröffnet. Teste das. Mindestens eine Chain muss aktiv bleiben. Weniger Chains = mehr Rate-Limit-Budget je Chain: prüfe, dass der Scout-Planer das nutzt, **ohne** Limits zu erhöhen.

---

## 6. Paket M – Plausibilitätsmodul (`backend/core/plausibility.py`)

**Reine Funktionen, keine DB, keine Netzwerkzugriffe, vollständig getestet.** Eingabe: Kandidatenwerte (alle Registry-Schlüssel), Annahmen (`trades_per_day`, Standard **5**), Strategieparameter, Kostenparameter je Chain, optional **Live-Gebühren** je Chain (`risk.fee_cache`) und **Live-Messwerte** (nach `MIN_DAYS = 7` und `MIN_TRADES = 30` aus `goals/goal.py`: gemessene Trades/Tag und Trefferquote). Ausgabe: Liste von **Befunden** (`code`, `severity`, `params`, `title_de/en`, `text_de/en`, optional `suggestion`).

### 6.1 Schweregrade (Schriftzeichen **und** Farbe, nie nur Farbe)
`ok` (✓ passt) · `info` (ℹ Einordnung) · `warn` (▲ Achtung) · `severe` (■ rechnerisch nicht erreichbar bzw. Regelwiderspruch). **Kein Schweregrad blockiert.** Bei `severe` verlangen Assistent, CLI und Dashboard eine **ausdrückliche Bestätigung** („Ich habe das verstanden und möchte genau so starten“; CLI: Rückfrage `j/N`; Skript: `--accept-warnings`).

### 6.2 Prüfungen
- **PLA-GOAL (Ziel vs. Kapital)** – die Rechnung aus 1.5. Zeige, in dieser Reihenfolge und in Alltagssprache: Zielfaktor `m` und nötige Tagesrendite `d`; „Selbst wenn jeder Trade gewinnt, bräuchtest du ≥ `n_all` Trades pro Tag“; Tabelle „Trades/Tag → nötige Trefferquote“ für `t ∈ {Annahme, 10, 20, 40, t_max}`; Break-even-Trefferquote `p_be`; Deckel `t_max` der Regeln. Einordnung nach `p_req` bei der **angenommenen** Geschwindigkeit `t`:
  `ok` ≤ 40 % · `info` 40–55 % („ambitioniert“) · `warn` 55–100 % („sehr unwahrscheinlich“) · `severe` > 100 % („bei diesem Tempo nicht erreichbar“). Die Bandgrenzen sind **Konventionen**, keine Marktbelege: als Konstanten an **einer** Stelle, in `docs/DECISIONS.md` so benannt („Orientierung, kein Urteil über Märkte“). Liegt auch bei `t_max` die nötige Trefferquote über 100 %, ergänzt der Text: „Auch beim theoretischen Maximum der Regeln nicht erreichbar.“ Ziel `0` ⇒ kein Befund („kein Ziel gesetzt“).
  Sind Messwerte vorhanden, zeige sie **neben** der Annahme („Gemessen bisher: 3,2 Trades/Tag, Trefferquote 41 %“) und rechne zusätzlich mit ihnen.
- **PLA-MINPOS (Mindestposition)** – `Startkapital × f < MIN_POSITION_EUR` ⇒ `severe` („Der Bot kann damit nie einen Trade eröffnen“), bis 3 × die Mindestposition ⇒ `info`. Mit Rat: „ab 25 € bei diesen Regeln“ (berechnet, nicht hartcodiert).
- **PLA-SLOTS** – `max_open_positions × f > 100 %` ⇒ `warn`.
- **PLA-DAILY** – `daily_loss_limit_pct < L` ⇒ `warn` („ein einziger Fehltreffer beendet den Tag“); sonst `info` mit „≈ n Fehltreffer bis zum Tagesstopp“.
- **PLA-RISK** – welche Grenze greift (Positionsdeckel oder Risikobudget), in Euro.
- **PLA-FEES** (nur wenn Live-Gebühren übergeben werden): feste Gebühr je Rundreise in % der Position je Chain. Ab einem Drittel der Stop-Distanz `warn`, ab dem Doppelten `severe` („kein Trade besteht die Gewinn-/Risiko-Prüfung“) mit Hinweis, die Chain zu deaktivieren. Ohne Live-Daten **keine** Annahme erfinden: Befund entfällt, der Assistent sagt „wird nach dem ersten Start mit echten Gebühren geprüft“.
- **PLA-CAPACITY** – Positionsgröße in $ × 198 = nötige Pool-Liquidität; mit dem Filter-Minimum (8.000 $) vergleichen. Ab 100.000 $ nötiger Tiefe `warn`, ab 1.000.000 $ `severe` („kaum ein neuer Pool ist so tief“).
- **PLA-TESTDAYS** – `test_phase_days < 7` ⇒ `info` („zu kurz für eine Auswertung, siehe `MIN_DAYS`“); `goal_days > test_phase_days` ⇒ `info`.
- **PLA-OK** – wenn nichts auffällt, **ein** ruhiger Satz („Passt zusammen“), keine Liste leerer Haken.

### 6.3 Qualität
- Texte kurz, ohne Fachjargon, jeweils mit **Zahlenbeispiel in Euro**, DE und EN gleichwertig. Fachbegriffe (Trefferquote, Break-even, Zinseszins) kommen zusätzlich ins Glossar (Objekt `glossary` in `frontend/src/i18n/{de,en}.json`, angezeigt in `Help.tsx`).
- Ton: sachlich und freundlich, **kein** Zeigefinger („Kollege“-Humor höchstens in einem Satz der CLI-Zusammenfassung; nie bei `severe`-Befunden in der Oberfläche).
- Alle Konstanten (Bandgrenzen, Standard-Tempo, Gebühren-Schwellen) an einer Stelle mit Kommentar, **warum** dieser Wert. Dokumentiere in `docs/CONFIGURATION.md` die Formeln aus 1.5 (kurz, mit einem durchgerechneten Beispiel).

---

## 7. Paket W – Einrichtungsassistent, CLI, Installer

### 7.1 Befehle (`backend/core/cli.py`, Unterbefehl `profile`, Wrapper in `./tulipa`)
```
./tulipa config                    # geführter Assistent (Menü: was möchtest du ändern?)
./tulipa config show [--json]      # aktuelle Werte, Preset, Einordnung
./tulipa config set KEY=VALUE …    # einzelne Werte (live), mit Einordnung und Rückfrage bei „severe“
./tulipa config preset vorsichtig|standard|mutig
./tulipa config check [--capital 500 --goal 50 --goal-days 30 …]   # nur rechnen, nichts speichern
./tulipa config history            # Änderungsverlauf
./tulipa newrun [--capital …]      # neuer Testlauf (Backup, Archiv, Neustart)
```
- Exit-Codes: `0` ok, `1` Fehler/abgebrochen, `2` ungültige Eingabe. `--json` überall, wo sinnvoll (für Skripte). `--yes`/`--accept-warnings` für nichtinteraktiv. Reihenfolge der Wirkung: **erst prüfen und anzeigen, dann fragen, dann speichern.**
- Kein neues Paket für die Oberfläche: `core/terminal.py` (ANSI) wiederverwenden. Ausgabe auch ohne Farbe lesbar (Symbole `✓ ℹ ▲ ■`), `NO_COLOR` respektieren, Breite ≤ 80 Spalten.
- Der Assistent läuft **im Container** (`python -m core.cli wizard`), damit Validierung und Mathe **nur einmal** (in Python) existieren. Bash enthält **keine** Plausibilitätsmathematik.

### 7.2 Ablauf des Assistenten (DE/EN, Sprache wie bei der Installation)
1. **Kurzer Einstieg:** drei Sätze, was gleich passiert; „Enter übernimmt den Standardwert in Klammern“; „nur virtuelles Geld“.
2. **Startkapital** (Standard 100 €) – mit Hinweis „nur Spielgeld“ und der Spanne, in der der Bot sinnvoll arbeitet (aus PLA-MINPOS/CAPACITY).
3. **Gewinnziel**: „Welchen Netto-Gewinn möchtest du erreichen – und in wie vielen Tagen?“ (Standard 1.000 € in 30 Tagen; `0` = kein Ziel). Danach **sofort** die Einordnung (PLA-GOAL) in einem Kasten.
4. **Risikoprofil**: Vorsichtig / Standard / Mutig / Eigene Werte, je mit den **Euro-Folgen** für das gewählte Kapital; „Eigene Werte“ fragt die sechs Regeln einzeln mit Einheit, Spanne und Beispiel.
5. **Chains**: Auswahl (Standard alle drei) mit einem Satz zu Gebühren („Ethereum-Gebühren sind bei kleinem Kapital oft zu hoch; das prüft Tulipa nach dem Start mit echten Daten“).
6. **Testdauer** (Standard 30 Tage).
7. **Zusammenfassung** als Tabelle + alle Befunde, dann „So starten? [J/n]“. Bei `severe`: zusätzliche Bestätigung. „Zurück“ je Schritt möglich (Eingabe `<`), Abbruch mit `Strg+C` ändert **nichts**.
Beispiel für Tonfall und Länge der Einordnung (nur als Vorlage, Zahlen kommen aus der Berechnung):
```
▲ Dein Ziel passt nicht zu deinem Kapital
  Aus 100,00 € sollen 10.100,00 € werden: das ist ×101.
  Dafür müsstest du 30 Tage lang jeden Tag +16,6 % schaffen.
  Selbst wenn jeder Trade gewinnt, wären ≈ 23 Trades pro Tag nötig – du nimmst 5 an.
  Bei 60 Trades pro Tag (Maximum der Regeln) wären es 54 % Trefferquote.
  Du kannst es trotzdem so starten. Realistischer wäre z. B. +20 € in 30 Tagen (≈ 39 %).
```

### 7.3 Installer (`install.sh`)
- Nach dem Laden des Images und **vor** dem ersten Start: Assistent starten (`docker compose run --rm -it app python -m core.cli wizard`), **wenn** ein TTY da ist und noch kein bestätigtes Profil existiert. Kein TTY (z. B. `curl | bash`, CI) oder `--yes`: Standardprofil säen und am Ende einen Hinweis „Anpassen mit `./tulipa config`“ ausgeben. Prüfe den Rückfall, wenn `-it` im Umfeld nicht klappt (WSL2/macOS-Terminals).
- Neue Optionen, alle optional und kombinierbar mit `--yes`: `--capital 500`, `--goal 50`, `--goal-days 30`, `--risk vorsichtig|standard|mutig`, `--chains solana,base`, `--test-days 30`, `--accept-warnings`. Ungültige Werte → klare Meldung, Exit-Code ≠ 0, **nichts** installiert halb.
- **Erneutes Ausführen von `install.sh` ändert ein bestehendes Profil nicht** (Idempotenz!) und startet den Assistenten nicht erneut; es nennt `./tulipa config`.
- Alle Hinweistexte mit „100 € virtuell“ in `install.sh` werden dynamisch (aus dem Profil bzw. neutral „virtuellem Geld“).
- `./tulipa` bekommt `config` und `newrun` im Menü, in `usage()` und in der Hilfe; `./tulipa doctor` zeigt Profil, Abweichung `.env`↔Profil und die aktive Chain-Liste; `./tulipa status` nennt Startkapital und Ziel.

---

## 8. Paket D – Dashboard (mit vorhandenen Komponenten)

Backend-API (alle hinter Login + CSRF, Antworten DE/EN-fähig wie die bestehenden):
- `GET /api/profile` – Werte, Registry-Metadaten (Grenzen, Einheit, Hilfe, `apply_mode`), aktives Preset, Verlauf (letzte 50).
- `POST /api/profile/check` – Kandidatenwerte + Annahmen ⇒ Befunde (**ohne** zu speichern, zustandslos, gedrosselt). Nutzt Live-Gebühren und – falls vorhanden – Messwerte.
- `PUT /api/profile` – nur `live`/`restart`-Schlüssel; bei `severe` nur mit `accept_warnings: true`. `restart`-Schlüssel (`chains`) lösen den geordneten Neustart aus.
- `POST /api/profile/newrun` – Kandidatenwerte inkl. Startkapital, `confirm: true`; legt den Auftrag ab (5.4) und löst den Neustart aus. Antwort: „Neustart läuft“.
- `/api/public/info` und alle Stellen mit `start_capital_eur` lesen aus dem **Profil** (das auf `Settings` angewendet ist); prüfe jede Fundstelle aus 1.3.

Frontend (`frontend/src/pages/Settings.tsx` erweitern, ggf. Unterkomponenten; **bestehende** `Card`, `Tabs`, `Button`, `Badge`, `ConfirmDialog` nutzen, kein Redesign):
- Abschnitt **„Mein Testlauf“**: Startkapital, Gewinnziel + Zieltage, Testdauer, Chains. Startkapital und Testdauer-Start sind nur über **„Neuen Testlauf starten …“** änderbar (Dialog mit Zusammenfassung, Hinweis „Backup wird automatisch angelegt“, Einordnung, Bestätigung, danach „Neustart läuft …“ mit automatischem Wiederverbinden).
- Abschnitt **„Risikoprofil“**: Preset-Auswahl (Segment-Tabs) mit **Euro-Folgen**, darunter „Eigene Werte“ (aufklappbar, jede Zeile: Name in Alltagssprache, Feld, Einheit, Spanne, Hilfe, Beispiel „= 2,00 € pro Position“).
- **Live-Einordnung** neben/unter den Feldern: ruft `POST /api/profile/check` entprellt (≈ 300 ms) auf, zeigt Befunde mit Symbol **und** Text, `aria-live="polite"`, die Annahme „Trades pro Tag“ als kleines, änderbares Feld mit Erklärung. Speichern ist **immer** möglich; bei `severe` erscheint die Bestätigungs-Checkbox.
- **Verlauf** der Änderungen (Tabelle, wer/wann/alt→neu).
- Zielseite (`Goal.tsx`) und Berichte lesen Ziel und Tage **dynamisch**; Titel „Ziel: X € netto pro Monat“ bei 30 Tagen, sonst „in N Tagen“; Kein-Ziel-Zustand ruhig und ohne Fehler. Header-Badge „100 € virtuell“ zeigt das **tatsächliche** Kapital.
- Nach dem ersten Login mit **unbestätigtem** Profil (nur wenn die Installation ohne Assistent lief): eine ruhige Karte „Prüfe deine Einstellungen“ im Cockpit, die verschwindet, sobald das Profil einmal bestätigt wurde.
- Tests (Vitest): Formular-Validierung, Befund-Anzeige je Schweregrad, Bestätigungspflicht bei `severe`, Dialog für neuen Testlauf, Tastaturbedienung, i18n-Parität.

---

## 9. Paket R – Texte, Berichte, Dokumentation, Version

- **Hartcodierte Fundstellen** aus 1.2 ersetzen (`grep -rnE "1\.000|1,000|100 ?€|€ ?100"` über Backend, Frontend, Skripte, READMEs; Tests/CHANGELOG historisch lassen). Mit Standardprofil müssen Texte **wortgleich** bleiben (ein Test pro Sprache, der das prüft).
- `goals/goal.py`/`goals/report.py` verallgemeinern: Ziel `T` in `N` Tagen; `monthly_net` wird zu `period_net = net / days_running × N`; Rendite-Tabelle zeigt Kapital-Bedarf je Rendite für das **gesetzte** Ziel. Mit `N = 30`, `T = 1000` ist die Ausgabe identisch zu v1.1.0 (Test).
- Bericht des Testlaufs: Startprofil, Regeländerungen (5.3), archivierte frühere Läufe (Kurztabelle).
- READMEs (DE/EN): neuer Abschnitt **„Einstellungen & Einordnung“** (Assistent, `./tulipa config`, Presets, „Wie liest man die Einordnung?“ mit **einem** durchgerechneten Beispiel), Installationsoptionen, FAQ für neue Fehlercodes TUL-7xx, Hinweis „Startkapital ändern = neuer Testlauf, warum“. Support-Tabelle und Befehlsliste aktualisieren.
- `docs/CONFIGURATION.md` (neu, DE+EN kurz): Tabelle aller Einstellungen (Standard, Grenzen, Wirkung, `apply_mode`), Formeln der Plausibilität, Bandgrenzen mit Begründung, Hinweis zur Rangfolge `Profil (DB) > .env-Startwerte > Standard`.
- `docs/DECISIONS.md`: D33 ff. (Node-LTS, Profil in der DB statt `.env`, Startkapital gehört zum Testlauf, Rekonstruktion beim Upgrade, `pending_newrun` + geordneter Neustart, Presets, Plausibilitäts-Bänder als Konventionen, Standard-Tempo 5/Tag, Chains deaktivieren ohne Positionen zu vergessen).
- `CHANGELOG.md` [1.2.0]; `VERSION` und `frontend/package.json` auf **1.2.0** (der Test `tests/test_version.py` erzwingt Gleichheit).

---

## 10. Pflichttests (zusätzlich zu allen bestehenden, die unverändert grün bleiben)

1. **Golden-Test Standardprofil:** gleiche Eingaben ⇒ gleiche Entscheidungen wie v1.1.0 (nutze `tests/test_regression.py`, `tests/test_risk.py` unverändert).
2. **Migration/Upgrade:** echte v1.1.0-DB (mit offenen und geschlossenen Positionen, abweichendem Startkapital z. B. 250 €) ⇒ Migration 3 ⇒ Profil gesät mit **rekonstruiertem** Startkapital ⇒ `verify_consistency()` besteht ⇒ **kein** Sicherheitsstopp.
3. **Startkapital ändern ohne neuen Testlauf** wird abgelehnt (API, CLI, Registry).
4. **Neuer Testlauf Ende-zu-Ende:** Backup existiert, Archivzeile stimmt, Handelsdaten leer, Profil neu, `verify_consistency()` mit neuem Kapital besteht, Neustart wendet `pending_newrun` genau einmal an, Wiederholung ist harmlos.
5. **Live-Änderung:** Regeländerung per API **und** per CLI (zweiter Prozess über die DB) wirkt nach ≤ 1 `health`-Zyklus auf die nächste Entscheidung (z. B. `max_open_positions`), erscheint im Verlauf und im Bericht.
6. **Chains:** deaktivierte Chain eröffnet nichts Neues, eine offene Position dort wird weiter überwacht und geschlossen.
7. **Plausibilität:** Orientierungswerte aus 1.5 (Toleranz), Bandgrenzen exakt an den Rändern (40/55/100 %), `PLA-MINPOS` (Standardregeln: 24 € ⇒ `severe`, 25 € ⇒ nicht `severe`), `PLA-DAILY`, `PLA-CAPACITY` (≈ 40 $ bei 8.000 $), `PLA-FEES` mit und ohne Live-Gebühr, Ziel `0`. **Eigenschaftstest ohne neue Abhängigkeit:** ein Gitter bzw. seeded `random` über alle Registry-Werte innerhalb der harten Grenzen – `check()` wirft **nie** und liefert deterministisch dieselben Befunde; **kein** Befund blockiert (API speichert mit `accept_warnings`).
8. **Assistent/CLI:** interaktiver Durchlauf mit gemocktem `stdin` (Standardwerte per Enter ⇒ Standardprofil; Beispiel 100 € → 10.000 € ⇒ `severe` + Bestätigung; Abbruch ⇒ nichts gespeichert; ungültige Eingabe ⇒ erneute Frage), `--json`, Exit-Codes, `NO_COLOR`.
9. **Installer:** `bash -n`, `shellcheck`; CI-Smoke-Test erweitern: Installation mit `--yes` (Standardprofil) **und** mit `--yes --capital 500 --goal 50 --risk vorsichtig --accept-warnings` ⇒ App gesund ⇒ `/api/profile` zeigt die Werte. Zweiter Lauf von `install.sh` ändert das Profil nicht.
10. **API:** Login/CSRF-Pflicht, Validierung, Drosselung von `/api/profile/check`, `accept_warnings`, Rückgabeformat, kein Leck von Secrets.
11. **i18n-Parität** (alle neuen Schlüssel/Texte), **Wortgleichheit** der Standardtexte (9), `tests/test_safety.py` grün.

---

## 11. Reihenfolge der Phasen (nach jeder Phase: Prüfungen, Commit, Push)

1. **Paket H** (Abschnitt 4)
2. **Paket P** (Abschnitt 5) – inkl. Migration, Upgrade-Test, neuer Testlauf, Chains
3. **Paket M** (Abschnitt 6) – Modul + Tests, **bevor** irgendeine Oberfläche es nutzt
4. **Paket W** (Abschnitt 7) – CLI, Assistent, Installer, CI-Smoke-Test
5. **Paket D** (Abschnitt 8) – API + Dashboard
6. **Paket R** (Abschnitt 9) – Texte, Berichte, Doku, Version 1.2.0
7. **Gesamtlauf aller Prüfungen**, **Pull Request** (Abschnitt 13)

Wird die Zeit knapp: **P, M, W vollständig** (das ist der Kern: Profil, Mathe, Assistent), D auf „Risikoprofil + Einordnung + Verlauf“ verkleinern (neuer Testlauf per Dashboard darf als „folgt“ markiert und nur per CLI angeboten werden), und im Bericht offen benennen, was fehlt.

**Prüfungen nach jeder Phase (soweit betroffen):**
```
cd backend && ruff check . && ruff format --check . && mypy . && pytest -q
cd frontend && npm run lint && npm run typecheck && npm test && npm run build
bash -n install.sh tulipa && docker compose config -q        # falls verfügbar
```
Fehler beheben, nicht überspringen. Scheitert etwas aus Umgebungsgründen (kein Docker), das **genau so** im Bericht nennen.

---

## 12. Nicht-Ziele

- Kein Live-Trading, keine Wallets/Keys, keine neuen Chains, Börsen oder Aggregatoren.
- **Keine** Änderung an der Entscheidungslogik von `risk/`, an Strategien, Kostenmodell, Filter-Schwellen oder ANALYST-Score. Filter-Schwellen und Strategieparameter sind **nicht** einstellbar (spätere Erweiterung).
- Keine Änderung des Designs (kommt im `DESIGN-PROMPT.md`), keine neuen Seiten außer den hier beschriebenen Abschnitten.
- Keine Mehrbenutzer-/Mehrprofil-Verwaltung, keine anderen Währungen als EUR, keine Cloud-Synchronisation.
- Keine neue Infrastruktur (Redis, Postgres, Queue), keine Telemetrie, keine Bezahldienste, keine Erhöhung von API-Limits.
- Keine Secrets, `.env`, Datenbanken oder Backups im Repo.

---

## 13. Veröffentlichung (GitHub)

- Arbeite auf dem Branch **`profile`** (neu von `main`). **Nicht** auf `main` pushen, **nicht** selbst mergen, **keinen** Tag und **kein** Release.
- Vor jedem Push `git status` und `git ls-files` prüfen (keine `.env`, DB, Backups, Keys, `node_modules`).
- Am Ende ein **Pull Request gegen `main`**: `feat: Tulipa 1.2 – individuelle Einrichtung, Plausibilitätsprüfung, neuer Testlauf`. Text: Zusammenfassung je Paket, **tatsächlich ausgeführte** Prüfungen mit Ergebnis, Tabelle „gerechnet/gemessen/simuliert/ungetestet“, Liste der Entscheidungen (D33 ff.), Hinweis auf Abweichungen von diesem Prompt.

---

## 14. Abschlussbericht (letzte Ausgabe)

Kurz und ehrlich, in dieser Reihenfolge:
1. **Ergebnis je Paket** (H, P, M, W, D, R): fertig / teilweise / nicht gemacht, je ein bis zwei Sätze.
2. **Die wichtigsten Zahlen:** Orientierungstabelle aus 1.5 (deine Implementierung vs. Prototyp), Presets mit Euro-Folgen bei 100 €, Bandgrenzen. Alles als **gerechnet** gekennzeichnet.
3. **Tatsächlich ausgeführte Prüfungen** (Befehl, Ergebnis) und **nicht ausgeführte** (mit Grund).
4. **Abweichungen von diesem Prompt** (nicht bestätigte Befunde, getroffene Entscheidungen, z. B. endgültige Preset-Werte, Node-Version).
5. **Manuelle Schritte für Timur:** PR prüfen und mergen; danach Release/Tag `v1.2.0` (genauen `gh`-Befehl nennen); auf dem Server `./tulipa update`; GHCR-Image kontrollieren; optional `./tulipa config` einmal durchspielen.
6. **PR-Link** und die Installationsbefehle (Server, `--local`, mit Beispiel-Optionen `--capital … --goal … --risk …`).

**Beginne jetzt mit Paket H.**
