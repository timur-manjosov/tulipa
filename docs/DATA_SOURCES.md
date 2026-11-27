# Datenquellen / Data sources

Alle Quellen sind **kostenlos** und funktionieren **ohne API-Key**. Es werden nur lesende
HTTP-Anfragen gesendet. Jede Quelle hat Timeouts, einen Rate-Limiter *unterhalb* des
dokumentierten Limits, Retries mit exponentiellem Backoff + Jitter, einen Cache und den
User-Agent `Tulipa-PaperTradingBot/1.0`.

All sources are **free** and work **without an API key**. Only read-only HTTP requests are
made.

**Stand der Prüfung / Checked on: 2026-11-27** – Doku gelesen und jeweils einmal live
ohne Key abgefragt / docs read and each endpoint called once live without a key.

| Quelle / Source | URL | Zweck / Purpose | Dokumentiertes Limit | Tulipa nutzt max. | Key nötig? |
|---|---|---|---|---|---|
| DexScreener – Token-Profile | `https://api.dexscreener.com/token-profiles/latest/v1` | neue Token finden (alle Chains) | 60/min | 30/min | nein |
| DexScreener – Paare | `https://api.dexscreener.com/tokens/v1/{chainId}/{addr,…}` (bis 30 Adressen) | Preis, Liquidität, Volumen, Käufe/Verkäufe, Paar-Alter | 300/min | 120/min | nein |
| GeckoTerminal – neue Pools | `https://api.geckoterminal.com/api/v2/networks/{solana\|eth\|base}/new_pools` | neue Pools je Chain, Zweitpreis zur Plausibilitätsprüfung | ca. 10/min (keyless) | 5/min | nein |
| GeckoTerminal – OHLCV | `…/networks/{net}/pools/{pool}/ohlcv/{day\|hour\|minute}?aggregate=&limit<=1000&before_timestamp=` | Kerzen für Backtest (neueste zuerst geliefert) | wie oben | wie oben | nein |
| GoPlus – EVM | `https://api.gopluslabs.io/api/v1/token_security/{1\|8453}?contract_addresses=` | Honeypot, Steuern, Owner-Rechte, Proxy, Blacklist, Holder | nicht veröffentlicht | 10/min, Cache 30 min | nein (ohne Token nur 1 Adresse pro Anfrage) |
| GoPlus – Solana (Beta) | `https://api.gopluslabs.io/api/v1/solana/token_security?contract_addresses=` | Mint-/Freeze-Authority, Transfer-Hook/-Gebühr, Top-Holder | nicht veröffentlicht | (gemeinsam mit EVM) | nein |
| RugCheck | `https://api.rugcheck.xyz/v1/tokens/{mint}/report/summary` | Solana-Risiken (Level `danger`/`warn`), LP gesperrt % | nicht veröffentlicht | 20/min, Cache 30 min | nein (diese Route) |
| Honeypot.is | `https://api.honeypot.is/v2/IsHoneypot?address=&chainID=&pair=` | Kauf/Verkauf-Simulation, Steuern (Ethereum, Base) | nicht veröffentlicht | 20/min, Cache 30 min | nein ("not yet implemented") |
| Frankfurter (EZB) | `https://api.frankfurter.dev/v1/latest?base=USD&symbols=EUR` | Wechselkurs USD→EUR | keine Quoten, Missbrauchsschutz | 6/min, Cache 1 h | nein |
| publicnode RPC | `https://ethereum-rpc.publicnode.com`, `https://base-rpc.publicnode.com` | **nur** `eth_gasPrice` (Gaspreis für Kostenmodell) | nicht veröffentlicht | 6/min, Cache 60 s | nein |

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
