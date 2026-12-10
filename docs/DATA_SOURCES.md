# Datenquellen / Data sources

Alle Quellen sind **kostenlos** und funktionieren **ohne API-Key**. Es werden nur lesende
HTTP-Anfragen gesendet. Jede Quelle hat Timeouts, einen Rate-Limiter *unterhalb* des
dokumentierten Limits, Retries mit exponentiellem Backoff + Jitter, einen Cache und den
User-Agent `Tulipa-PaperTradingBot/1.0`.

All sources are **free** and work **without an API key**. Only read-only HTTP requests are
made.

**Stand der Prüfung / Checked on: 2026-12-09** – Limits per Web-Recherche an der offiziellen
Doku erneut geprüft. Die Entwicklungs-Sandbox konnte die APIs selbst **nicht** erreichen
(Proxy-Sperre); die Endpunkte wurden zuletzt am 2026-11-27 live ohne Key abgefragt.
Limits re-checked against the official docs via web search on 2026-12-09. The development
sandbox could **not** reach the APIs themselves (proxy); the endpoints were last called live
without a key on 2026-11-27.

| Quelle / Source | URL | Zweck / Purpose | Dokumentiertes Limit | Tulipa nutzt max. | Key nötig? |
|---|---|---|---|---|---|
| DexScreener – Token-Profile | `https://api.dexscreener.com/token-profiles/latest/v1` | neue Token finden (alle Chains) | 60/min (offizielle Referenz) | 30/min | nein |
| DexScreener – Paare | `https://api.dexscreener.com/tokens/v1/{chainId}/{addr,…}` (bis 30 Adressen) | Preis, Liquidität, Volumen, Käufe/Verkäufe, Paar-Alter | **nicht dokumentiert** (die offizielle Referenz nennt für diesen Endpunkt kein Limit; Dritt-Quellen nennen 300/min – nicht belegt) | 120/min | nein |
| GeckoTerminal – neue Pools | `https://api.geckoterminal.com/api/v2/networks/{solana\|eth\|base}/new_pools?page=N` | neue Pools je Chain, Zweitpreis zur Plausibilitätsprüfung | **ca. 5/min** keyless, schwankt mit Serverlast, IP-basiert, auch Fehlantworten zählen (CoinGecko-Doku „Keyless Public API“). Liste wird öffentlich nur **alle 60 s** aktualisiert. | 4/min (v1.0.0: 5/min) | nein |
| GeckoTerminal – OHLCV | `…/networks/{net}/pools/{pool}/ohlcv/{day\|hour\|minute}?aggregate=&limit<=1000&before_timestamp=` | Kerzen für Backtest (neueste zuerst geliefert) | wie oben | wie oben (gemeinsames Budget) | nein |
| GoPlus – EVM | `https://api.gopluslabs.io/api/v1/token_security/{1\|8453}?contract_addresses=` | Honeypot, Steuern, Owner-Rechte, Proxy, Blacklist, Holder | ohne Key: 30 Aufrufe/min (GoPlus-Doku „Support“); Gratis-Tarif mit Key wird in Compute Units angegeben: 150 CU/min, 30.000 CU/Tag (Pricing-Seite) | 10/min, Cache 30 min | nein (ohne Token nur 1 Adresse pro Anfrage) |
| GoPlus – Solana (Beta) | `https://api.gopluslabs.io/api/v1/solana/token_security?contract_addresses=` | Mint-/Freeze-Authority, Transfer-Hook/-Gebühr, Top-Holder | nicht veröffentlicht | (gemeinsam mit EVM) | nein |
| RugCheck | `https://api.rugcheck.xyz/v1/tokens/{mint}/report/summary` | Solana-Risiken (Level `danger`/`warn`), LP gesperrt % | nicht veröffentlicht | 20/min, Cache 30 min | nein (diese Route) |
| Honeypot.is | `https://api.honeypot.is/v2/IsHoneypot?address=&chainID=&pair=` | Kauf/Verkauf-Simulation, Steuern (Ethereum, Base) | nicht veröffentlicht | 20/min, Cache 30 min | nein ("not yet implemented") |
| Frankfurter (EZB) | `https://api.frankfurter.dev/v1/latest?base=USD&symbols=EUR` | Wechselkurs USD→EUR | keine Quoten, Missbrauchsschutz | 6/min, Cache 1 h | nein |
| EZB Data Portal (Ersatz, v1.1.0) | `https://data-api.ecb.europa.eu/service/data/EXR/D.USD.EUR.SP00.A?lastNObservations=1&format=csvdata` | Wechselkurs USD→EUR, **nur** wenn Frankfurter nicht antwortet (gleicher EZB-Referenzkurs; Wert = US-Dollar je Euro, Tulipa rechnet 1/x) | keine Quoten veröffentlicht | 6/min, Cache 1 h | nein |
| publicnode RPC | `https://ethereum-rpc.publicnode.com`, `https://base-rpc.publicnode.com` | **nur** `eth_gasPrice` (Gaspreis für Kostenmodell) | nicht veröffentlicht | 6/min, Cache 60 s | nein |

### Hinweise zur Prüfung vom 2026-12-09 / Notes on the 2026-12-09 check

* **GeckoTerminal:** Die CoinGecko-Doku zur keyless API nennt heute **ca. 5 Aufrufe/min** (nicht
  mehr 10). Tulipa v1.0.0 nutzte genau 5/min – also *am* statt *unter* dem Limit. Ab v1.1.0
  nutzt Tulipa ohne Key **4/min** (siehe `docs/DECISIONS.md`). Ein älterer Changelog-Eintrag
  von GeckoTerminal (2023, „30 calls/min“) ist überholt. Mit kostenlosem Demo-Key nennt die Doku
  mindestens 30/min; Tulipa nutzt dann 25/min.
  *The keyless docs now say about 5 calls/min; Tulipa uses 4/min from v1.1.0 (5 before).*
* **New-Pools-Liste:** wird öffentlich nur alle 60 s aktualisiert – häufigeres Abfragen pro
  Chain bringt nichts. *The public new-pools list refreshes every 60 s.*
* **DexScreener `/tokens/v1`:** Die frühere Angabe „300/min“ ist in der offiziellen Referenz
  nicht belegt. Tulipa bleibt bei höchstens 120/min. *Not documented; Tulipa stays at 120/min.*
* **GoPlus:** Der Gratis-Tarif *mit* Key wird in Compute Units gezählt (150 CU/min, 30.000 CU/Tag);
  für Aufrufe ohne Key nennt die Doku 30 Aufrufe/min. Tulipa nutzt ohne Key höchstens 10/min.
  *Keyless: 30 calls/min per docs; Tulipa uses at most 10/min.*
* Quellen / sources: docs.dexscreener.com/api/reference, docs.coingecko.com/docs/keyless-public-api,
  docs.coingecko.com/reference/latest-pools-network, gopluslabs.io/security-api,
  docs.gopluslabs.io/reference/support.

Wechselkurs-Ersatz / exchange-rate fallback: Das URL-Muster (`/service/data/EXR/<Schlüssel>`,
`format=csvdata`, `lastNObservations`) stammt aus der Doku des EZB Data Portals
(https://data.ecb.europa.eu/help/api/data, geprüft 2026-12-09 per Websuche; der Server war aus
der Sandbox nicht erreichbar). Der letzte gute Kurs wird zusätzlich in der Datenbank gespeichert
und nach einem Neustart weiterverwendet, solange er jünger als 96 h ist (D22).

## Optional (kostenlos / free)

| Key | Wozu? / What for? | Wo bekomme ich ihn? / Where? |
|---|---|---|
| CoinGecko Demo API Key | Höheres Limit für GeckoTerminal-Daten (über `api.coingecko.com/api/v3/onchain`, Header `x-cg-demo-api-key`) | Kostenloses Konto auf coingecko.com → Developer Dashboard → Demo-Key erstellen. Keine Zahlungsdaten nötig. |

## Bewusst nicht genutzt / Deliberately not used

* **Wallet-, Signier- oder Transaktions-Bibliotheken** – verboten (Paper-Trading only).
* **Bezahlte APIs** (z. B. Birdeye, bezahlte CoinGecko-Pläne, private RPCs) – nicht nötig.
* **Solana-RPC** – nicht nötig: Gebühren werden mit 5.000 Lamports Basisgebühr + einer
  konservativen Priority Fee (Standard 0,0002 SOL) gerechnet.

## Lücken / Gaps (ehrlich dokumentiert)

* **Holder-Anzahl auf Solana**: GoPlus (Solana) und die RugCheck-Zusammenfassung liefern
  keine Gesamtzahl der Holder. Für Solana wird nur die **Konzentration der Top-10-Wallets**
  geprüft.
* **Liquiditätsverlauf** gibt es nicht kostenlos rückwirkend. Tulipa speichert eigene
  Momentaufnahmen und kann den Verlauf erst ab dem Zeitpunkt beurteilen, ab dem es einen
  Token beobachtet.
* **Backtests** können Sicherheitsmerkmale (Honeypot, Holder) nicht rückwirkend
  rekonstruieren. Backtest-Ergebnisse sind deshalb nur ein grober Hinweis.
* Die Antwortformate sind nicht vertraglich garantiert. Bei unerwarteten Formaten wertet
  Tulipa die Quelle als ausgefallen (kein Trade) statt zu raten.
