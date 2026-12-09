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
