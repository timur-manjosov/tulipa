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

## D5 – Erwarteter Nettogewinn
Tulipa kennt keine echten Gewinnwahrscheinlichkeiten. "Erwarteter Nettogewinn > 0" wird
daher streng umgesetzt als: Gewinn am Take-Profit **nach** allen simulierten Kosten
(beide Seiten) > 0 **und** (Gewinn am Take-Profit nach Kosten) / (Verlust am Stop-Loss
inkl. Kosten) ≥ 2. So werden Trades mit hohen Fixkosten (Ethereum-Gas) korrekt abgelehnt.
