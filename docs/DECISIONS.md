# Entscheidungen / Decisions

Kurze Begründungen für Architektur- und Produktentscheidungen. Neueste unten.
Short rationale for architecture and product decisions. Newest at the bottom.

## D1 – Ein Prozess, SQLite, Docker Compose
Ein FastAPI-Prozess enthält API, WebSocket, Agenten-Schleife und liefert das fertige
React-Frontend aus. SQLite (WAL) statt Postgres, kein Redis. Grund: ein Betreiber ohne
Technikwissen muss nur zwei Container (app + caddy) verstehen.

## D2 – Paket-Layout im Backend
`backend/` enthält die Pakete `agents`, `api`, `core`, `chains`, `database`, `trading`,
`risk`, `optimization`, `goals` direkt (wie im Master-Prompt vorgegeben). Der Server wird
aus `backend/` gestartet (`uvicorn api.main:app`).

## D3 – Keine eigene Design-Vorlage vorhanden
Im Projektordner lag keine `y-not-dashboard.html`. Das Design wurde nach Abschnitt 2 des
Master-Prompts selbst entworfen (Farben, Sora-Schrift lokal via `@fontsource/sora`).

## D4 – Datenquellen (Stand der Prüfung: 2026-11-27)
Alle Pflichtquellen wurden an der offiziellen Doku geprüft **und** einmal live ohne Key
abgefragt (siehe `docs/DATA_SOURCES.md`).
- GeckoTerminal ist ohne Key auf ca. 10 Aufrufe/Minute begrenzt (die Doku nennt 10/min,
  ein Test lief nach wenigen Aufrufen in HTTP 429). Tulipa nutzt daher höchstens
  **5 Aufrufe/Minute** und verwendet GeckoTerminal nur für die Suche nach neuen Pools und
  für OHLCV-Kerzen (Backtest). Preise kommen von DexScreener (300/min laut Doku, Tulipa
  nutzt max. 120/min).
- Optional kann ein **kostenloser CoinGecko-Demo-Key** eingetragen werden; dann laufen
  die GeckoTerminal-Abfragen über `api.coingecko.com/api/v3/onchain` mit höherem Limit.
- GoPlus hat keine veröffentlichten Limits für die Nutzung ohne Token. Tulipa fragt maximal
  10/min ab und cached Ergebnisse 30 Minuten.
- Gaspreise für Ethereum/Base kommen per **lesendem** JSON-RPC-Aufruf `eth_gasPrice` von
  öffentlichen Knoten (publicnode.com). Das ist nötig, weil die Netzwerkgebühr auf Ethereum
  der wichtigste Kostenfaktor ist. Es werden ausschließlich lesende Methoden verwendet.
- Solana-Netzwerkgebühr: 5.000 Lamports Basisgebühr pro Signatur plus eine konfigurierbare,
  bewusst konservative Priority Fee (Standard 0,0002 SOL), weil Memecoin-Käufe in der
  Praxis fast immer mit Priority Fee laufen.
- **Vermerk 2026-12-09 (v1.1.0):** Die Angaben „GeckoTerminal ca. 10/min“ und „DexScreener
  300/min“ sind überholt bzw. nicht belegt. Die CoinGecko-Doku nennt keyless heute ca. 5/min
  (Tulipa nutzt ab v1.1.0 4/min), für DexScreener `/tokens/v1` nennt die offizielle Referenz
  kein Limit (Tulipa bleibt bei 120/min). Details: `docs/DATA_SOURCES.md`, D14.

## D5 – Erwarteter Nettogewinn
Tulipa kennt keine echten Gewinnwahrscheinlichkeiten. "Erwarteter Nettogewinn > 0" wird
daher streng umgesetzt als: Gewinn am Take-Profit **nach** allen simulierten Kosten
(beide Seiten) > 0 **und** (Gewinn am Take-Profit nach Kosten) / (Verlust am Stop-Loss
inkl. Kosten) ≥ 2. So werden Trades mit hohen Fixkosten (Ethereum-Gas) korrekt abgelehnt.

## D6 – Risk Manager technisch nicht umgehbar
Freigaben (`ApprovedOrder`), Ausstiege und Fills werden vom Risk Manager mit einem HMAC
versiegelt (Schlüssel nur im Arbeitsspeicher, neu bei jedem Start). Executor und Ledger
akzeptieren nur versiegelte Objekte; das Ledger liest Not-Aus/Tageslimit/Sicherheitsstopp
zusätzlich innerhalb der Datenbank-Transaktion. Ein statischer Test stellt sicher, dass nur
API und Server-CLI den Not-Aus aufheben können.

## D7 – Kapitalbewertung konservativ
"Aktuelles Kapital" = freies Geld + Verkaufswert offener Positionen **nach** geschätzten
Ausstiegskosten (Netzwerkgebühr, DEX-Gebühr, Spread, Slippage, Price Impact). Die
Tagesverlustgrenze wird auf dieser Basis geprüft – sie greift dadurch eher früher.

## D8 – Verhalten bei erreichter Tagesverlustgrenze
Positionen, die nach realistischen Kosten im Gewinn sind, werden geschlossen (Gewinn sichern).
Verlustpositionen behalten ihren Stop-Loss: Ein sofortiger Verkauf würde nur den Verlust plus
Gebühren realisieren, während der Stop-Loss das Restrisiko bereits begrenzt.

## D9 – "Noch nicht bereit" ≠ "abgelehnt"
Token, die nur zu jung, zu dünn oder zu ruhig sind, bekommen den Status "später erneut" und
werden bis zu 6 Stunden lang alle 15 Minuten erneut geprüft. Sicherheitsprobleme (Honeypot,
Mint-Authority, hohe Steuern …) führen dagegen zum dauerhaften Ausschluss.

> **Vermerk (2026-12-09, v1.1.0):** Die festen 15 Minuten wurden durch einen geplanten
> Zeitpunkt `retry_at` ersetzt (siehe D17). Die Unterscheidung „noch nicht bereit" ≠ „abgelehnt"
> und die Höchstdauer von 6 Stunden bleiben unverändert.

## D10 – Passwort in der Datenbank statt in der .env
Der argon2-Hash wird in der Datenbank gespeichert. So kann `./tulipa password` und das
Dashboard das Passwort ändern, ohne dass jemand die `.env` bearbeiten muss, und es gibt keine
Probleme mit `$`-Zeichen in Docker-Compose-Variablen.

## D11 – Caddy ohne Root
Caddy läuft als Benutzer 10001 mit `cap_drop: ALL` und nur `NET_BIND_SERVICE` (das offizielle
Caddy-Binary trägt diese Datei-Capability; ohne sie startet es nicht). Die App läuft mit
`read_only`, ohne Capabilities und ohne Root.

## D12 – Optimierer
Gitter-Stichprobe (60 deterministisch gewählte Parameter-Kombinationen innerhalb fester
Grenzen) statt vollständiger Suche – das hält die Rechenzeit auf einem kleinen Server klein.
Ein Vorschlag entsteht nur, wenn er im Validierungszeitraum besser **und** im Testzeitraum nicht
schlechter ist als die aktive Version. Er wird nie automatisch aktiviert.

## D13 – Strategie-Parameter
Momentum: Stop-Loss 10 %, Kursziel 35 %; Liquiditäts-Ausbruch: 9 % / 30 %. Mit typischen
Solana-Kosten (~3–4 % für Kauf + Verkauf bei 2 €) ergibt das knapp über 2:1 nach Kosten. Engere
Ziele würden die 2:1-Regel nach Kosten fast nie erfüllen.

## D14 – GeckoTerminal: 4 Abfragen/Minute, eine Abfrage pro Zeitfenster (v1.1.0)
Die öffentliche GeckoTerminal-API erlaubt ohne Schlüssel laut Dokumentation **ca. 5 Abfragen pro
Minute** (nicht ~10, wie im Überarbeitungs-Auftrag angenommen – siehe `DATA_SOURCES.md`) und
erneuert ihre Listen nur alle 60 Sekunden. v1.0.0 nutzte 5/min und lag damit genau am Limit.
v1.1.0 nutzt **4/min** und einen Planer (`DiscoveryPlanner`), der pro Zeitfenster genau *eine*
Abfrage stellt: Seite 1 der neuen Pools je Chain höchstens alle 60 s (öfter liefert der Cache
nichts Neues), reihum statt drei Abfragen auf einmal. Ist die Beobachtungsliste leer
(Kaltstart), kommen alle 300 s abwechselnd „Trending Pools" und Seite 2 der neuen Pools hinzu.
Ein Schlüssel ist weiterhin nicht nötig; mit CoinGecko-Demo-Schlüssel gilt das höhere Limit.

## D15 – Getrennte Schleifen und ein Budget mit Vorrang (v1.1.0)
Statt eines 90-Sekunden-Zyklus, in dem Suche, Prüfung und Beobachtung nacheinander liefen,
gibt es eigene Schleifen: Suche (Schritt alle ≤ 15 s), Prüfung (10 s), Beobachtung (45 s),
offene Positionen (5 s), Gesundheit (5 s). Jede meldet ihren letzten erfolgreichen Lauf. Alle
teilen sich die Rate-Limiter der Quellen; wer wartet, wird nach Vorrang bedient:
**Positionen > Beobachtungsliste > Sicherheitsprüfung > Suche**. Damit niemand verhungert,
steigt die Priorität wartender Anfragen alle 20 s um eine Stufe (Positionen bleiben immer
vorne). Die Limiter vergeben Abfragen gleichmäßig verteilt (Eimer-Größe 1) – die
dokumentierten Limits werden nie überschritten (Test in virtueller Zeit).

## D16 – Schnell aufgeben statt warten: Fail-fast und Schutzschalter (v1.1.0)
Netzwerkfehler und Zeitüberschreitungen werden nicht mehr mehrfach wiederholt. Nach 3 Fehlern
in Folge öffnet ein Schutzschalter (Circuit Breaker): Die Quelle wird 30 s (dann 60, 120 … bis
300 s, ±20 % Zufall) nicht gefragt, danach testet *eine* Probeanfrage, ob sie wieder da ist. So
blockiert eine hängende Quelle keine andere Schleife mehr (v1.0.0: Suche stand bis zu 6 min
still, siehe `PERFORMANCE.md`). HTTP 429 zählt nicht als Ausfall: Der Limiter wartet die
angegebene `Retry-After`-Zeit ab. Kurze Wiederholungen gibt es nur bei 5xx und kaputtem JSON.

## D17 – Geplante Neuprüfung (`retry_at`) und faire Warteschlange (v1.1.0)
Migration 2 ergänzt `tokens.retry_at` und `tokens.retry_count` (nur neue Spalten, keine
Daten werden verändert). „Zu jung" wird genau dann erneut geprüft, wenn das Paar alt genug ist
(Erstellung + Mindestalter + 1 min); andere „noch nicht bereit"-Gründe nach 5, 10, dann alle
15 Minuten, höchstens 6 Stunden lang. Die Warteschlange wird nach Fälligkeit
(`COALESCE(retry_at, updated_at)`) und reihum je Chain abgearbeitet – v1.0.0 nahm immer die 60
neuesten Token, ältere fällige verhungerten bei viel Betrieb. Alte Zeilen ohne `retry_at`
werden wie bisher nach 15 Minuten wieder fällig.

## D18 – Sicherheitsprüfung nach Budget statt fester Anzahl (v1.1.0)
`max_checks_per_cycle = 4` entfällt. Pro Durchlauf wird so viel geprüft, wie das kleinste
Sicherheits-Limit in 60 s erlaubt (heute GoPlus 10/min → 10 Prüfungen), mit 3 parallelen
Arbeitern (`TULIPA_SECURITY_WORKERS`, 1–5). Die Quellen eines Tokens (z. B. GoPlus + RugCheck) werden
gleichzeitig gefragt; fällt eine aus, gilt dieselbe `safe()`-Regel wie bisher. Reihenfolge:
früher Verschobene zuerst, dann nach Qualität (Liquidität × Volumen). **Was** akzeptiert wird,
ist unverändert (FilterRules, Sicherheitsregeln).

## D19 – Positionen alle 5 s, Beobachtungsliste bis 90 je Chain (v1.1.0)
DexScreener erlaubt 300 Abfragen/min für Paar-Daten; Tulipa nutzt höchstens 120/min (unverändert).
Planung (je Minute, 3 Chains): Positionen alle 5 s, eine Abfrage je Chain mit offener Position
→ max. 36; Beobachtung alle 45 s, 30 Adressen je Abfrage, 90 Token je Chain → 3 × 3 × 60/45 =
12; Prüfung realistisch ≤ 1 Abfrage je Chain und Durchlauf (10 s) → ≤ 18; Wechselkurs der
Grundwährung ~1,5. Summe ≈ 67,5/min ≈ **56 % von 120** (mit 100 Token je Chain ≈ 60 %). Damit
bleibt Reserve; mehr als 90 je Chain wird nicht erlaubt (`TULIPA_MAX_WATCHLIST_PER_CHAIN`, 10–100).
Gemessen in der Simulation: siehe `PERFORMANCE.md`.

## D20 – Gebündelte Schreibzugriffe (v1.1.0)
Marktdaten der Beobachtungsliste werden je Chain in *einer* Transaktion mit `executemany`
geschrieben statt Zeile für Zeile. Neue Indizes (Migration 2) beschleunigen Warteschlange und
Trichter-Auswertung (`GET /api/pipeline`). Die Auswertung liest nur vorhandene Tabellen – es
gibt keine zusätzliche Buchführung, die nach einem Neustart falsch sein könnte.

## D21 – Ruhige, ehrliche Ampel: Schwere nach Wirkung und Dauer (v1.1.0)
Bisher machte jede nicht-„info"-Meldung die Ampel sofort gelb – auch eine Quelle, die nur
eine Minute hakte (simuliert: 2 min Wechselkurs-Ausfall → 30 min gelb). Jetzt:
* **Rot** bleibt unverändert (Not-Aus, Sicherheitsstopp, Tagesverlustgrenze).
* **Blau „Aufwärmen" (TUL-108)** direkt nach dem Start, bis Wechselkurs, Selbsttest der
  Quellen, erste Suche und erste Marktdaten da sind – höchstens 5 Minuten.
* Kurze Quellen-Probleme (TUL-101, TUL-105, TUL-304) sind die ersten **5 Minuten** nur
  „info"; danach „warning" (gelb).
* Probleme nur einer Chain (deren Gebühren-RPC) erscheinen als **Chip an der Chain**, nie
  als globale Warnung.
* Sind ≥ 3 Quellen gleichzeitig mit Netzwerkfehlern weg, gibt es **eine** Karte
  „Internetverbindung des Servers gestört" (TUL-107, sofort gelb) statt vieler Einzelkarten.
* Es gibt eine Hauptmeldung, alle weiteren sind aufklappbar (`others`).
Die Sicherheitsregeln selbst ändern sich nicht: Die Datenpause greift wie bisher sofort, nur
die *Anzeige* wartet die 5 Minuten ab.

## D22 – Wechselkurs: gespeichert und mit EZB als Ersatz (v1.1.0)
Der letzte gültige USD→EUR-Kurs wird in `settings` (`fx_last`) gespeichert und beim Start
geladen, wenn er jünger als `fx_max_age_hours` (96 h) ist. Fällt Frankfurter aus, wird der
gleiche EZB-Referenzkurs direkt beim EZB Data Portal geholt (ohne Schlüssel). Die
Plausibilitätsgrenze 0,5 < Kurs < 2 gilt für beide Quellen und für den gespeicherten Wert.
Ohne gültigen Kurs versucht der Bot es nach 60 s erneut statt erst nach 30 min.


## D23 – Eine Versionsquelle: Datei `VERSION` (v1.1.0)
Die Version steht nur in `VERSION` im Wurzelordner. Das Backend liest sie (`core/version.py`,
im Image `/app/VERSION`), `install.sh` und `./tulipa` lesen sie, das Image-Tag in `.env`
(`TULIPA_IMAGE_TAG`) wird daraus gesetzt. `frontend/package.json` kann die Datei ohne
`@types/node` nicht zur Build-Zeit lesen; deshalb trägt sie dieselbe Nummer, und
`tests/test_version.py` erzwingt die Gleichheit (VERSION = Backend = package.json = Lockfile,
und CHANGELOG hat einen Abschnitt dafür).

## D24 – Fertiges Image aus GHCR, lokaler Build als Rückfall (v1.1.0)
`release.yml` baut bei jedem Push auf `main` (`edge`) und bei Tags `vX.Y.Z` (`X.Y.Z`, `X.Y`,
`latest`) ein Image für amd64 und arm64 und veröffentlicht es in der GitHub Container Registry –
keine neue Infrastruktur, nur GitHub. `docker-compose.yml` nennt `image:` **und** `build: .`:
`install.sh` und `./tulipa update` versuchen zuerst `docker compose pull`, scheitert das
(Paket noch privat, kein Netz, Tag fehlt), bauen sie lokal wie in v1.0.0. Das Tag ist die
Version aus `VERSION`, damit Code-Stand und Image zusammenpassen; `latest` wird nie stillschweigend
genutzt. Nach dem ersten Veröffentlichen muss das GHCR-Paket einmal von Hand auf „public“ gestellt
werden, sonst greift immer der lokale Build.

## D25 – Lokaler Modus als Compose-Override statt zweiter Stack (v1.1.0)
`./install.sh --local` schreibt `COMPOSE_FILE=docker-compose.yml:docker-compose.local.yml` in die
`.env`. Der Override bindet nur `127.0.0.1:8000`, ersetzt den Bind-Mount durch das benannte Volume
`tulipa-data` (`!override`, vermeidet Rechteprobleme mit UID 10001 auf Docker Desktop/WSL2/macOS)
und es wird nur der Dienst `app` gestartet – Caddy bleibt im Server-Modus unverändert. Kein Root,
keine Firewall-Änderung, kein Swap. Alte Installationen ohne `COMPOSE_FILE` verhalten sich wie bisher.
Sicherungen liegen im Volume; `./tulipa backup` kopiert sie zusätzlich nach `./backups/`.

## D26 – Sicheres Update mit automatischem Zurückrollen (v1.1.0)
`./tulipa update`: (1) Sicherung, ohne Sicherung kein Update; (2) `git pull --ff-only`;
(3) `TULIPA_IMAGE_TAG` = neue Version, Pull mit Build-Rückfall; (4) Start und Gesundheitsprüfung
(Docker-Health „healthy“ **und** `/api/health` antwortet) bis 90 s; (5) sonst `git reset --keep`
auf den alten Commit, altes Tag zurück in `.env`, die alte Image-ID bekommt ihren Namen zurück,
Neustart und erneute Prüfung. Die Datenbank wird beim Zurückrollen nicht automatisch ersetzt
(Migrationen sind append-only; v1.1.0 fügt nur Spalten und Indizes hinzu, v1.0.0 schreibt mit
expliziten Spaltenlisten – nach Code-Durchsicht kompatibel, nicht als Test mit v1.0.0 ausgeführt); die Sicherung von vor dem
Update wird angezeigt. Im Test (lokaler Modus, absichtlich kaputte Version 1.1.1) lief nach
ca. 105 s inklusive Build wieder die vorherige Version.

## D27 – Dashboard: Seiten als eigene Chunks, Diagramme nur bei Bedarf (v1.1.0)
Jede Dashboard-Seite wird per `React.lazy` nachgeladen; Rolldown-`codeSplitting` legt das
Framework (React, React DOM, Router) in einen eigenen, lange cachebaren Chunk `react` und alles
Übrige aus `node_modules` – das ist recharts mit d3/redux-Helfern – in `charts`.
`LazyEquityChart` lädt `charts` erst, wenn es mindestens zwei Kurvenpunkte gibt; eine frische
Installation lädt die Diagramm-Bibliothek nie. Gemessen (`python -m bench.frontend`): erster
Seitenaufruf 103,1 kB JS gzip statt 226 kB. Das Ziel „≤ 35 %“ (≈ 79 kB) wird **nicht** erreicht:
allein der Framework-Chunk ist 81,6 kB gzip (aus Source-Map gemessen); weniger ginge nur mit
einem anderen Framework, was ausgeschlossen ist. `manualChunks` (Rollup-Kompatibilität) wurde
verworfen, weil es React als Abhängigkeit von recharts in `charts` zog (gemessen: 219 kB initial).
Keine neue Abhängigkeit.

## D28 – Schrift, Barrierefreiheit, ehrliches „Live“ (v1.1.0)
Sora nur noch als latin-woff2 in 400/600/700 (je ~15 kB, vorab geladen per `<link rel=preload>`
aus einem kleinen Vite-Plugin), statt aller Untermengen in woff und woff2. Navigations-Icons
sind Inline-SVG (`aria-hidden`), keine Unicode-Zeichen mehr. Kontrast nach WCAG AA geprüft
(gerechnet): `--color-muted` 5,5–6,6 : 1 auf allen Flächen; weiße Schrift auf `accent` hatte
nur 3,4 : 1 → neue Füllfarben `accent-fill` (5,0 : 1) und `danger-fill` (5,1 : 1). Dazu
Sprunglink „Zum Inhalt“, `prefers-reduced-motion`, Tabellenziffern. „Live verbunden“ gilt erst,
wenn der Server wirklich etwas geschickt hat, und fällt nach 60 s Stille (Server pingt alle 25 s)
zurück und verbindet neu. Gleiche gleichzeitige GET-Anfragen teilen sich eine Netzwerkanfrage;
im versteckten Tab wird nicht abgefragt.

## D29 – Lese-Isolation mit zweiter, nur lesender Verbindung (v1.1.0, Befund 10)
Befund 10 bestätigt: Ein Test (`tests/test_read_isolation.py`) zeigte, dass eine API-Abfrage
während einer offenen Schreibtransaktion deren unbestätigte Daten sah (gleiche Verbindung, Lesen
ohne Lock). Jetzt: Lesen innerhalb der eigenen Transaktion auf der Schreibverbindung (sieht eigene
Änderungen), alle anderen Lesezugriffe über eine zweite Verbindung `mode=ro` (WAL: sieht nur
Bestätigtes, wartet nicht). In-Memory-Datenbanken (nur Tests) können keine zweite Verbindung
haben; dort wartet das Lesen auf das Lock. Schreibzugriffe bleiben auf der einen Verbindung mit Lock.

## D30 – Demo-Server und Bildschirmfotos (v1.1.0)
`python -m bench.demo` startet die echte App in Echtzeit, nur die HTTP-Datenquellen sind durch
den simulierten Markt aus `bench/world.py` ersetzt (keine Anfrage verlässt den Rechner). Alle
Bildschirmfotos in `docs/screenshots/` stammen daraus (Playwright) und tragen sichtbar das Etikett
„Simulierte Marktdaten – Demo“. Nicht im Docker-Image.

## D31 – Bekannter Zielkonflikt: Schutzschalter verzögert die Entwarnung (v1.1.0)
Die Endmessung (`PERFORMANCE.md`, Abschnitt v1.1.0) zeigt: Nach einem 20-minütigen Netzausfall
bleibt die Ampel ~3 min länger gelb als in v1.0.0 (simuliert 23,6 statt 20,3 min), weil der
Schutzschalter aus D16 seine Pause bis 300 s verlängert, bevor er wieder probiert. Bewusst so
belassen: Während eines Ausfalls schont das die kostenlosen Anbieter, die Warnung kommt viel früher
(8 s statt 36 s), und eine zu kurze Pause würde bei langen Ausfällen unnötig Anfragen verbrauchen.
Möglicher späterer Schritt: kürzere Höchstpause (z. B. 120 s) – erst nach erneuter Simulation.

## D32 – Virtuelle Zeit: auch Verbindungsaufbau zählt als echte Arbeit (v1.1.0)
Der Regressionstest lief lokal grün, in der CI rot (Lücke der Positions-Schleife 36 s statt
≤ 30 s). Ursache lag im Messwerkzeug, nicht im Bot: `bench/vtime.py` hielt die virtuelle Uhr nur
während `aiosqlite`-Abfragen an, nicht beim Öffnen und Schließen einer Verbindung (Ziel der
stündlichen Sicherung, Leseverbindung aus D29). Je nachdem, wie schnell der echte Thread war,
sprang die Uhr dabei um bis zu ~45 s weiter. Jetzt zählen `_connect` und `close` mit; zehn Läufe
unter starker CPU-Last liefern identische Ergebnisse (vorher vier verschiedene). Die v1.1.0-Zahlen in
`PERFORMANCE.md` sind damit neu simuliert; die Baseline v1.0.0 ergab mit dem korrigierten
Werkzeug exakt dieselben Werte.

## D33 – Node.js nur auf LTS-Linien (v1.2.0)
Dependabot hatte die Build-Stufe des Dockerfiles von `node:24-alpine` auf `node:25-alpine`
gehoben. Ungerade Hauptversionen sind kurzlebig; Node 25 ist laut Analyse vom 10.12.2026
(Quellen: endoflife.date/node, nodejs.org/about/releases – aus der Sandbox nicht abrufbar,
Aussage aus der Analyse übernommen) End-of-Life. Gewählt: **`node:26-alpine`** (LTS „Lithium“).
Geprüft am 10.12.2026: Das Tag existiert auf Docker Hub (amd64, arm64); `npm ci`, Lint,
Typecheck, 37 Vitest-Tests und `npm run build` laufen in `node:26-alpine` (v26.15.0) grün.
CI (`actions/setup-node`) nutzt ebenfalls 26. Dependabot ignoriert Hauptversionssprünge von
`node` im Docker-Ökosystem; einen Wechsel der LTS-Linie macht ein Mensch bewusst.

## D34 – Profil in der Datenbank statt in `.env` (v1.2.0)
Startkapital, Ziel, Risikoregeln, Chains und Testdauer bilden ein **Profil** (Tabellen
`profile`, `profile_changes`, `profile_meta`, `archived_runs`; Migration 3, nur angehängt).
Eine deklarative Registry (`core/profile.py`, `REGISTRY`) speist Validierung, API, CLI,
Assistent, Dashboard und Doku. Rangfolge: **Profil (DB) > `.env`-Startwerte > Standard.**
`TULIPA_*` säen das Profil nur beim allerersten Start. Die Werte werden beim Start auf das
bestehende `Settings`-Objekt kopiert; `risk/`, `agents/` und alle Tests lesen weiter
`settings.max_open_positions` usw. – die Entscheidungslogik bleibt Zeile für Zeile gleich,
mit dem Standardprofil sind alle Entscheidungen identisch zu v1.1.0 (Regressions-, Risk- und
Pipeline-Tests unverändert grün). Harte Grenzen schützen nur vor Abstürzen und Unsinn
(nicht numerisch, ≤ 0, Überlauf, > 2 Nachkommastellen bei Euro); kaputte gespeicherte Werte
→ Standardwert + TUL-701, kein Absturz. Der Änderungszähler steht in `profile_meta` (nicht in
`settings`, wo `health_cycle` den Laufzeit-Schnappschuss schreibt).

## D35 – Startkapital gehört zum Testlauf; Rekonstruktion beim Upgrade (v1.2.0)
`RiskManager.verify_consistency()` prüft bei jedem Start
`cash == Startkapital + Σ realisierter P&L − Σ Kosten offener Positionen`. Ein geändertes
Startkapital bei bestehender Datenbank würde einen Sicherheitsstopp auslösen. Deshalb:
* `ProfileService.update()` lehnt eine Änderung des Startkapitals ab (TUL-704); das geht nur
  mit einem neuen Testlauf (D36).
* Beim Upgrade von v1.1.0 wird das Startkapital **aus dem Ledger rekonstruiert**
  (`cash + Σ open.cost − Σ closed.pnl`), nicht aus der Umgebung. Getestet mit einer echten
  v1.1.0-Datenbank (`tests/fixtures/v1_1_0.sql`, mit dem v1.1.0-Code erzeugt, 250 €, zwei
  offene und eine geschlossene Position) bei `.env` = 100 €: Profil 250 €, kein Stopp.
* Alle anderen Regeln wirken nur auf künftige Entscheidungen und sind live änderbar
  (protokolliert in `profile_changes`, im Bericht sichtbar).

## D36 – Neuer Testlauf als Auftrag + geordneter Neustart (v1.2.0)
Ein neuer Testlauf wird nicht im laufenden Prozess umgeschaltet. Dashboard/CLI legen nur
einen Auftrag `pending_newrun` (JSON in `settings`) ab; danach startet die App neu (im
Container beendet sie sich per SIGTERM, Docker startet sie über `restart: unless-stopped`
neu; ohne Container: „Bitte neu starten“, TUL-703). Beim Start wird der Auftrag **vor** dem
Laden des Risk Managers angewendet: Sicherung (`Database.backup_to`) → in **einer**
Transaktion Zusammenfassung nach `archived_runs`, Handelsdaten leeren, neues Profil, Auftrag
löschen (genau einmal). Geleert werden `fees`, `trades`, `positions`, `performance`,
`daily_stats`, `kill_switch_events`, `test_phase`, `reports` (nur Zeilen, Dateien bleiben),
`risk_state`; `tokens` mit Status `traded` → `expired`. Behalten werden `settings`, `profile`,
`profile_changes`, `archived_runs`, `sessions`, `login_attempts`, `logs`, `strategies`,
`strategy_proposals`, `candles`, `token_analyses`, `snapshots`, `agents`, `outages`
(Lernwissen und Protokoll gehören nicht zum Testlauf). **Ein aktiver manueller Not-Aus bleibt
bestehen** – nur ein Mensch hebt ihn auf; ein automatischer Sicherheitsstopp entfällt, weil
das Ledger danach konsistent ist. Offene Positionen werden zum Einstandswert archiviert (beim
Start gibt es keine Marktpreise).

## D37 – Voreinstellungen Vorsichtig / Standard / Mutig (v1.2.0)
Endgültige Werte (Risiko/Trade %, Position %, Tagesgrenze %, max. offen, Chance:Risiko,
Sperre h): **Vorsichtig** 0,10 / 1 / 0,5 / 3 / 2 / 48 · **Standard** 0,25 / 2 / 1 / 5 / 2 / 24
(= v1.1.0) · **Mutig** 0,50 / 5 / 3 / 8 / 2 / 12. Mit dem Plausibilitätsmodul geprüft
(gerechnet, Test `test_presets_in_euro_at_100`), bei 100 € Startkapital:

| Profil | Position (Momentum / Breakout) | Verlust am Stop | Fehltreffer bis Tagesstopp | Plätze belegt (max.) | handelbar ab |
|---|---|---|---|---|---|
| Vorsichtig | 0,88 € / 0,97 € (Risikobudget greift) | 0,10 € | ≈ 5,0 | 2,9 % | 51,50 € |
| Standard | 2,00 € / 2,00 € (Deckel greift) | 0,23 € / 0,21 € | ≈ 4,4 | 10 % | 25,00 € |
| Mutig | 4,42 € / 4,85 € (Risikobudget greift) | 0,50 € | ≈ 6,0 | 38,8 % | 10,30 € |

Keine Voreinstellung erzeugt einen Widerspruch (PLA-SLOTS, PLA-RR, PLA-DAILY-Warnung). Bei
Vorsichtig liegt die Position bei 100 € unter 1,50 € → ℹ „Positionen sehr klein“ (handelbar).
Die Voreinstellung wird nie gespeichert, sondern aus den Werten **abgeleitet** (`preset_of`);
passt keine, heißt das Profil „Eigene Werte“ (`custom`). Die Prompt-Werte wurden unverändert
übernommen – die Prüfung ergab keinen Grund zur Änderung.

## D38 – Plausibilität: Bänder, Annahme 5 Trades/Tag, Bestätigung nur bei Neuem (v1.2.0)
* **Annahme 5 Trades/Tag** ist eine bewusst vorsichtige *Annahme*: Es gibt noch keine echten
  Ergebnisse. Sie ist im Dashboard änderbar und wird überall als Annahme benannt; nach
  `MIN_DAYS` = 7 und `MIN_TRADES` = 30 stehen gemessene Werte daneben.
* **Bänder** für die nötige Trefferquote beim angenommenen Tempo: ✓ ≤ 40 %, ℹ 40–55 %,
  ▲ 55–100 %, ■ > 100 % (Grenzwert gehört zum unteren Band). Orientierung, kein Urteil über
  Märkte: 40 % liegt deutlich über dem Break-even der Standardregeln (≈ 25 %), 55 % liegt über
  dem, was regelbasierte Strategien üblicherweise erreichen; über 100 % ist das Ziel bei
  diesem Tempo rechnerisch unmöglich. Das Modell ist absichtlich optimistisch (keine
  Überlappung, keine Kurslücken, unabhängige Treffer); was dort scheitert, scheitert robust.
* **Bezugsstrategie** für das Ziel ist die günstigste aktive Strategie (niedrigste
  Break-even-Quote, heute ListingMomentum) – passend zum optimistischen Modell. `t_max` nutzt
  den kürzesten Zeit-Stopp.
* **Gebühren** (nur mit Live-Daten, sonst kein Hinweis): Kauf+Verkauf als Anteil der Position
  ab ⅓ des engsten Stop-Abstands ▲, ab ⅔ ■ – zusätzlich ■, wenn die Gebühr eines Verkaufs
  die Chance:Risiko-Regel des Risk Managers unerfüllbar macht (Formel in
  `docs/CONFIGURATION.md`).
* **Kapazität**: Poolgröße für ≤ 1 % Preiseinfluss = 198 × Kaufbetrag; ▲ ab 100.000 $, ■ ab
  1.000.000 $. Ohne Wechselkurs wird 1 € ≈ 1 $ gerechnet und das im Text gesagt.
* **Zusatz PLA-RR** (nicht im Auftrag, ergänzt): `min_reward_risk` ist bis 20 einstellbar.
  Erreicht keine Strategie nach Kosten das verlangte Verhältnis, würde nie ein Trade die
  Prüfung bestehen – das wird als ■ erklärt (▲, wenn nur ein Teil der Strategien betroffen ist).
* **Nichts blockiert.** Eine ausdrückliche Bestätigung (`accept_warnings`, CLI `j/N` bzw.
  `--accept-warnings`) wird nur verlangt, wenn eine Änderung einen **schweren Hinweis in
  neuer Form** erzeugt (Code + Zahlen). Das Standardprofil (100 € → 1.000 €) ist selbst ■;
  sonst müsste jede kleine Regeländerung erneut bestätigt werden. Das Anlegen des
  Standardprofils (Installer `--yes`, Enter im Assistenten bzw. Upgrade) verhält sich exakt wie
  v1.1.0 und fragt nicht.
* Die Rechnung ist reine Funktion (`core/plausibility.py`, keine DB, kein Netz); Live-Werte
  sammelt `core/plausibility_context.py` (aktive Strategieversionen, letzte Netzwerkgebühren
  aus dem Laufzeit-Snapshot, gespeicherter Wechselkurs, Messwerte des Testlaufs).

## D39 – Chains abwählen, ohne Positionen zu vergessen (v1.2.0)
`chains` wirkt nach einem Neustart. Nur SCOUT und FILTER bekommen die aktiven Chains
(`Orchestrator.active_providers`); Überwachung, Ausführung und Risk Manager behalten alle
Provider. Offene Positionen einer abgewählten Chain werden deshalb weiter überwacht und
regulär geschlossen (Test). Neue Token einer abgewählten Chain werden weder gesucht noch
geprüft, also entstehen dort keine neuen Einstiege – ohne Eingriff in den Risk Manager.
Der Such-Planer verteilt sein Budget automatisch auf weniger Chains (Kaltstart mit einer
Chain: 3 statt 9 Anfragen unter demselben Limiter). Mehr als eine Anfrage pro Minute und
Liste je Chain bringt keine neuen Daten (GeckoTerminal aktualisiert minütlich) – Limits
bleiben unverändert.

## D40 – Einrichtung im Terminal: Assistent, `./tulipa config`, Installer-Optionen (v1.2.0)
* **Alles Rechnen im Container.** `./tulipa config …`, `./tulipa newrun` und der Assistent
  laufen als `python -m core.cli` im App-Container (`core/configure.py`); Bash reicht nur
  Argumente durch. Reihenfolge immer **prüfen und zeigen → fragen → speichern**.
* **Exit-Codes:** 0 erledigt (oder nichts zu tun), 1 nicht gespeichert (abgelehnt, Bestätigung
  fehlt, nicht erlaubt – mit Erklärung), 2 ungültige Eingabe. `config check` ist reine
  Information und endet mit 0 (außer bei ungültiger Eingabe).
* **Bestätigung:** Ein schwerer Hinweis braucht `j` bzw. `--accept-warnings` nur in **neuer
  Form** (D38). Bezugspunkt beim Installer und beim ersten Assistenten ist das
  Standardprofil – Enter überall bzw. `--yes` verhält sich exakt wie v1.1.0 und fragt nicht.
  „Neue Form“ heißt beim Ziel: Zielfaktor (Kapital → Ziel) oder Zeitraum geändert; eine
  Regeländerung (z. B. max. Positionen) fragt nicht erneut. Ein neuer Testlauf fragt immer
  (`[j/N]`, Enter = nein), weil er den laufenden Test archiviert.
* **Assistent:** `<` geht einen Schritt zurück, Strg+C/Ende der Eingabe ändert nichts. Neues
  Startkapital bei bestehendem Profil = Auftrag für einen neuen Testlauf. Ausgabe ≤ 80
  Spalten (umbricht ohne „25,2 | %“ zu trennen), `NO_COLOR` wird respektiert.
* **Installer:** Optionen `--capital --goal --goal-days --risk --chains --test-days
  --accept-warnings`. Formatfehler → Exit 2 vor jeder Änderung. Grenzen und Einordnung prüft
  das Programm selbst (`config init --dry-run`, ohne Datenbank) **bevor** Passwort, Profil oder
  Start angelegt werden; scheitert das, wird die vorherige `.env` zurückgelegt (bzw. die neue
  gelöscht) – Docker und das geladene Programm-Abbild bleiben, das ist kein halber
  Tulipa-Zustand. Assistent nur mit Terminal, ohne `--yes` und ohne Einstellungs-Optionen
  (`docker compose run --rm -it … wizard </dev/tty`); sonst Optionen bzw. Standardwerte.
  Ein bestehendes Profil ändert der Installer **nie** (wiederholter Lauf = idempotent, Hinweis
  auf `./tulipa config`). Nicht geprüft: Verhalten von `-it` auf allen Terminals (Abschnitt
  1.7) – lokal nur mit Pipe/ohne TTY getestet.
* `TULIPA_INSTALL_BUILD=1` (nur Entwickler/CI): baut diesen Checkout statt das veröffentlichte
  Abbild der Version zu laden – sonst würde der CI-Test nach einem Release das alte Abbild
  testen.
* `./tulipa doctor` zeigt das Profil, die aktiven Chains und – nur für Schlüssel, die in
  `.env`/Umgebung wirklich gesetzt sind – eine Info-Zeile, wenn `.env` und Datenbank abweichen
  (die Datenbank gewinnt, D34). `./tulipa status` zeigt Startkapital und Ziel.

## D41 – Profil-API: zustandslose Prüfung mit Drossel, geordneter Neustart (v1.2.0)
`GET /api/profile`, `POST /api/profile/check`, `PUT /api/profile`, `POST /api/profile/newrun`
– alle hinter Login, Schreibzugriffe mit CSRF-Token und Same-Origin wie bisher
(`auth.require_session`). Unbekannte Schlüssel → 422, ungültige Werte → 400 mit TUL-705,
Startkapital per PUT → 400 TUL-704, neuer schwerer Hinweis ohne `accept_warnings` → 409
`CONFIRM` mit den Hinweisen. `check` speichert nichts (Startkapital darin erlaubt, für den
Neuer-Testlauf-Dialog) und ist pro Sitzung auf 30 Aufrufe in 10 s gedrosselt (429) – das
Dashboard ruft es 300 ms nach der letzten Eingabe auf. Chains (`restart`) und neuer Testlauf
lösen im Container einen geordneten Neustart aus (SIGTERM, D36); außerhalb des Containers
antwortet die API mit `restart_hint: TUL-703`. Antworten enthalten nur Profilwerte,
Einordnung und Verlauf – keine Passwörter, Sitzungen oder Schlüssel (Test).

## D42 – Dashboard: ein Entwurf, eine Prüfung, Texte aus Vorlagen (v1.2.0)
* Einstellungen → „Mein Testlauf“, „Risikoprofil“, „Einordnung“, „Verlauf“ bearbeiten **einen**
  Entwurf. Jede Eingabe wird 300 ms nach der letzten Änderung vom Server eingeordnet
  (`/api/profile/check`, aria-live-Zusammenfassung); gespeichert wird mit einem Knopf, nur die
  geänderten Schlüssel. Ein neuer schwerer Hinweis (■) sperrt „Speichern“, bis das Häkchen
  gesetzt ist (`accept_warnings`). Ohne Änderung heißt der Knopf „Einstellungen bestätigen“
  und blendet die Cockpit-Karte „Prüfe deine Einstellungen“ aus.
* Das Startkapital hat **kein** freies Feld: nur der Dialog „Neuen Testlauf starten …“ mit
  eigener Live-Prüfung und `confirm: true` (D36).
* Feste Beträge in Texten (`1.000 €`, `100 €`, `30 Tage`) sind jetzt Vorlagen (`{target}`,
  `{capital}`, `{days}`), formatiert mit `eurText` (ohne erzwungene Nachkommastellen, normales
  Leerzeichen). Mit dem Standardprofil ergeben sie Wort für Wort die Texte von v1.1.0 (Test je
  Sprache). Der Satz „Das ist mit diesem Kapital realistisch nicht erreichbar.“ erscheint nur
  noch, wenn die Rechnung (PLA-GOAL) ■ meldet – beim Standardprofil ist das der Fall.
* Startseiten-Badges erscheinen erst, wenn `/api/public/info` geantwortet hat, statt kurz
  falsche Standardwerte zu zeigen. Die Kopfzeile zeigt das echte Startkapital.
* Die Frontend-Tests nutzen eine aufgezeichnete echte Antwort von `GET /api/profile`
  (Standardprofil) als Fixture – so prüfen sie den tatsächlichen Vertrag, nicht einen erfundenen.

## D43 – Bericht und Texte folgen dem Profil, ohne v1.1.0-Sätze zu verlieren (v1.2.0)
* Bericht: Titel und Zwischenstand nennen die eingestellte Testdauer, die Zielzeile den
  eingestellten Betrag und Zeitraum („pro Monat“ bei 30 Tagen, sonst „in N Tagen“; ohne Ziel
  ein ruhiger Satz). Neu sind die Abschnitte *Startprofil dieses Testlaufs*,
  *Regeländerungen während des Testlaufs* (ohne Übernahme/Neuer-Testlauf-Einträge, die das
  Startprofil schon zeigt) und *Frühere Testläufe*. Der Dateiname
  `tulipa-30-day-report-{de,en}.md` bleibt, damit vorhandene Links und Skripte weiter gehen.
* „Das ist mit diesem Kapital realistisch nicht erreichbar.“ steht nur noch, wenn PLA-GOAL ■
  meldet (wie im Dashboard, D42). Mit dem Standardprofil ist das so – der Bericht enthält
  dann jede Zeile der v1.1.0-Ausgabe unverändert und in derselben Reihenfolge; geprüft gegen
  eine Aufzeichnung des echten v1.1.0-Codes (`tests/fixtures/report_v1_1_0.json`).
* Dashboard: „30-Tage-Testphase“, „30-Tage-Bericht“ und „nach Tag 30“ sind Vorlagen mit der
  Testdauer; mit 30 Tagen wortgleich (Test).
* Unverändert gelassen: der Docstring in `risk/manager.py` („virtual start capital 100 €“),
  weil die Datei zeilengleich bleiben soll (Abschnitt 2); 100 € ist dort der Standardwert.

## D44 – TypeScript bleibt auf 6.0.x, bis typescript-eslint 7 unterstützt (v1.3.0)
Der Dependabot-Merge „typescript 6.0.3 → 7.0.2“ (PR #13) hat `main` rot gemacht: typescript-eslint
8.74/8.75 verlangt `typescript >=4.8.4 <6.1.0`, deshalb bricht `npm ci` mit ERESOLVE ab – im
Frontend-CI-Job und im Image-Build (Dockerfile führt `npm ci` aus). Auf dem Branch `design` wird
TypeScript auf **6.0.3** zurückgesetzt (gemessen: `npm ci`, lint, typecheck, 55 Tests, Build grün).
`.github/dependabot.yml` ignoriert TypeScript-Major-Sprünge; der Sprung auf 7 erfolgt von Hand,
sobald typescript-eslint ihn in seinem Peer-Bereich führt.

## D45 – Schrift: Google Sans (variabel) statt Sora (v1.3.0)
Geprüft wurden Google Sans Flex (OFL 1.1), Google Sans (OFL 1.1) und als Ersatz Inter (OFL 1.1),
alle über Fontsource (`@fontsource-variable/…`). Alle drei enthalten im latin-Subset Umlaute,
ß, €, „“ und das OpenType-Merkmal `tnum` (mit fontTools gemessen). Gewählt: **Google Sans**
(`@fontsource-variable/google-sans` 5.3.4, fest gepinnt): eine einzige Datei
`google-sans-latin-wght-normal.woff2` mit Gewichtsachse 400–700, **36,0 kB** – kleiner als
Google Sans Flex (51,1 kB, Achse 1–1000, die wir nicht brauchen) und als die bisherigen drei
Sora-Dateien zusammen (44,9 kB). Lizenzdatei im Paket (`LICENSE`, SIL OFL 1.1), eingetragen in
`docs/THIRD_PARTY.md`. Selbst ausgeliefert, vorab geladen (das Vite-Plugin `preloadFonts` sucht
jetzt diesen Dateinamen), `font-display: swap`. Sora (`@fontsource/sora`) ist entfernt. ▲/▼ sind
nicht im Subset – Pfeile sind deshalb Inline-SVG.

## D46 – Keine UI-Bibliothek: eigene, kleine Bausteine statt Radix/shadcn (v1.3.0)
Radix-Primitives wären erlaubt. Gebraucht werden aber nur Dialog (Fokusfalle, Esc,
Fokus-Rückgabe), Tooltip, Segment-Reiter, Schalter, Blatt (Handy-„Mehr“) und Toast; das
bestehende `ui.tsx` hatte davon schon die Hälfte. Die eigenen Bausteine kosten im ersten
Aufruf wenige kB (gemessen in Phase 6, `PERFORMANCE.md`); die Radix-Größe wurde **nicht**
gemessen. Zusätzlich lägen Radix-Pakete ohne Umbau der Chunk-Regel (alles aus `node_modules`
außer React geht in `charts`) im falschen Chunk. Kein `tailwind-merge`/`clsx`/`cva` – die Varianten sind
einfache Objekte. Tastaturverhalten ist getestet (`design.test.tsx`). Keine neue Abhängigkeit
außer der Schrift (D45).

## D47 – Ein Token-System mit `light-dark()` (v1.3.0)
Alle Farben, Radien, Schatten, Dauern und Dichten stehen in `src/design/tokens.css`, Farben als
OKLCH in `light-dark(HELL, DUNKEL)` – hell und dunkel kommen so aus *einer* Zeile und können
nicht auseinanderlaufen. Tailwind liest sie über `@theme inline`; die alten Namen (`danger`,
`success`, `amber`, `accent-fill`) sind überall durch die neuen ersetzt (`loss`, `gain`, `warn`,
`primary`). Lightning CSS (in Tailwind) übersetzt `light-dark()` für ältere Browser in
Variablen-Umschalter; `[data-theme]` und `prefers-color-scheme` funktionieren in beiden Wegen
(im Build geprüft). Schatten wechseln über ihre Farbe, weil `light-dark()` nur Farben annimmt.
Kontraste prüft `scripts/contrast.mjs` (läuft in `npm test`, Abbruch bei Unterschreitung).
Abweichung vom ersten Entwurf, die das Skript erzwungen hat: im Dunkeln sind gefüllte
Schaltflächen und der aktive Reiter hell mit dunkler Schrift (`--primary`/`--on-primary`), weil
ein dunkles Indigo mit weißer Schrift sich nicht ≥ 3:1 von den dunklen Flächen abhebt.

## D48 – Navigation in Gruppen, „Übersicht“ als zweite Ebene des Cockpits (v1.3.0)
Zwölf gleich laute Punkte werden zu drei Gruppen plus Hilfe: *Überblick* (Cockpit, Handel,
Chains), *Mein Lauf* (Ziel, Bericht, Vorschläge, Einstellungen), *System* (Agenten, Sicherheit,
Live-Logs), *Hilfe*. Die Seitenleiste lässt sich auf Symbole einklappen (gemerkt in
`localStorage` `tulipa.nav`, Beschriftung bleibt für Screenreader). Am Handy: Leiste unten mit
Cockpit, Handel, Ziel, Sicherheit und „Mehr“ (Blatt mit dem Rest, Thema, Sprache, Abmelden).
**Übersicht:** nach Ansicht beider Seiten (Vorher-Bilder) *nicht* ins Cockpit gemischt, sondern
als zweite Ebene „Live | Kennzahlen“ behalten. Das Cockpit beantwortet „Was passiert gerade?“,
die Übersicht „Wie gut läuft es?“ (Trefferquote, Profit Factor, Drawdown, Durchschnitte, Kosten,
Testphase) – zusammen würde das Cockpit wieder überladen. Route `/app/overview` bleibt.
**Not-Aus erreichbar von jeder Seite:** der Status-Chip in der Kopfzeile ist ein Link zur
Sicherheitsseite; bei Gelb/Rot hat er einen farbigen Ring, Symbol und Text. Der Not-Aus selbst
bleibt ein Klick + ein Bestätigungsdialog (Fokus liegt direkt auf „Not-Aus“), nichts in Menüs.

## D49 – Cockpit als Referenzseite: eine Hauptzahl, gebündelte Aktivität (v1.3.0)
Oben steht genau eine große Zahl: das aktuelle Kapital (Karte „Kapital“ mit Verlaufsakzent),
darunter „seit Start“ und „heute“ als Pfeil + Vorzeichen + Text (nie nur Farbe) und die
Kapitalkurve. Vier Kennzahl-Kacheln (offene Positionen, Ergebnis heute, Ergebnis gesamt,
Trefferquote) mit kleinen Verlaufslinien, die aus der vorhandenen `equity_curve` von
`/api/overview` berechnet werden – keine neue API, kein neues Datenfeld. Der Systemstatus ist
eine Zeile; Details (Chains, Quellen, Schleifen, weitere Meldungen) klappen auf und öffnen sich
bei Gelb/Rot von selbst. **Aktivität:** Filter-Chips (Alle, Käufe/Verkäufe, Ablehnungen, System)
und Bündelung gleicher Meldungen hintereinander („3× in 4 Min.“) – reine Anzeige
(`services/activity.ts`, getestet), die Logs selbst bleiben unverändert. Der Funnel zeigt die
drei häufigsten Ablehnungsgründe, der Rest liegt hinter „Alle anzeigen“.

## D50 – Muster für die übrigen Seiten (v1.3.0)
- **Ein Dialog-Baustein:** `useModalFocus` (erster Fokus, Fokusfalle, Esc, Rückgabe des Fokus)
  steckt hinter dem Bestätigungsdialog, dem neuen Detail-Blatt (`Sheet`), dem „Mehr“-Blatt am
  Handy und dem Dialog „Neuer Testlauf“. Der Esc-Handler liegt in einer Ref, damit eine
  Live-Aktualisierung der Seite den Fokus im offenen Dialog nicht zurücksetzt (vorher möglich).
- **Sicherheit in vier Zonen:** Not-Aus · Tageslimit (mit festen Regeln) · Datenquellen und
  Warnungen · Ereignisse. Einschalten: ein Klick + *ein* Dialog, Fokus auf „NOT-AUS“.
  Aufheben (Not-Aus und automatischer Stopp): weiter bestätigungspflichtig, Fokus auf
  „Abbrechen“. Beides getestet (`pages.test.tsx`).
- **Handel:** offene Positionen als Karten; geschlossene als Tabelle mit festem Kopf und
  rechtsbündigen Zahlen (am Handy als Zeilenliste), Filter Alle/Gewinne/Verluste, Details im
  Blatt. Es werden nur Felder gezeigt, die `/api/positions` schon liefert – eine Kosten-
  aufschlüsselung pro Trade gibt die API nicht her und wird nicht erfunden.
- **Lange Listen** (Agenten-Token, Entscheidungen) in Seiten zu je 20 mit „Mehr anzeigen“ statt
  8.400 px Scrollen; Filter als Chips mit Anzahl statt Auswahlliste.
- **Ziel:** der Ring zeigt „Anteil der nötigen Rendite, den das hochgerechnete Paper-Ergebnis
  erreicht“ (tatsächlich ÷ nötig, auf 0–100 % begrenzt, nur bei genug Daten) – gerechnet aus
  den vorhandenen Werten, keine Prognose. **Kennzahlen:** Ring für den Fortschritt der Testphase.
- **Verlaufstext** nur für Wörter in Display-Größe (Startseite); jede Verlaufsfarbe ist gegen
  Seiten- und Kartenhintergrund ≥ 3:1 geprüft (große Schrift). Bei erzwungenen Farben
  (Windows-Kontrastmodus) fällt der Verlauf weg.
- **Bericht:** Lesebreite 72 Zeichen, Knopf „Drucken“, Druckstil immer hell, ohne Navigation,
  Überschriften bleiben bei ihrem Text.
- **Startseite:** der Hinweis „Nur Spielgeld“ steht einmal groß; die Fußzeile lässt ihn dort weg
  (vorher doppelt). Alle anderen Seiten zeigen ihn in der Fußzeile.
