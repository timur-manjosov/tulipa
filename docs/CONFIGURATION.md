# Einstellungen & Einordnung / Settings & assessment (v1.2.0)

[Deutsch](#deutsch) · [English](#english)

Alle Zahlen in diesem Dokument sind **gerechnet** (aus den Regeln und Kostenparametern im Code),
nicht gemessen. Sie sind keine Prognose. / All numbers in this document are **calculated** from
the rules and cost parameters in the code, not measured. They are no forecast.

---

## Deutsch

### 1. Was du einstellen kannst

| Schlüssel | Bedeutung | Standard | Erlaubt (technische Grenze) | Wirkt |
|---|---|---|---|---|
| `start_capital_eur` | Startkapital (Spielgeld) | 100 | 1 … 100.000.000, 2 Nachkommastellen | nur mit **neuem Testlauf** |
| `goal_net_eur` | Gewinnziel netto | 1000 | 0 … 1.000.000.000 (0 = kein Ziel) | sofort |
| `goal_days` | Zeitraum für das Ziel | 30 | 1 … 3650 Tage | sofort |
| `test_phase_days` | Testdauer bis zum Abschlussbericht | 30 | 1 … 3650 Tage | sofort |
| `max_risk_per_trade_pct` | höchster geplanter Verlust pro Trade | 0,25 | > 0 … 100 % | sofort |
| `max_position_pct` | höchste Positionsgröße | 2 | > 0 … 100 % | sofort |
| `daily_loss_limit_pct` | Tagesverlust-Grenze | 1 | > 0 … 100 % | sofort |
| `max_open_positions` | offene Positionen gleichzeitig | 5 | 1 … 50 | sofort |
| `min_reward_risk` | Mindest-Chance-Risiko nach Kosten | 2 | 1 … 20 (: 1) | sofort |
| `reentry_cooldown_hours` | Pause nach Verlust (gleicher Token) | 24 | 0 … 720 Stunden | sofort |
| `chains` | beobachtete Chains | solana,ethereum,base | mindestens eine | nach Neustart |

Die technischen Grenzen verhindern nur Werte, die das Programm kaputt machen würden (Division
durch null, 0 offene Positionen, Überlauf). **Alles dazwischen ist erlaubt** – auch
unrealistische Kombinationen. Sie bekommen eine Erklärung (Abschnitt 4), kein Verbot.

Unveränderlich bleiben (nicht einstellbar): Mindestgröße einer Position 0,50 €, höchster
Price Impact 1 %, höchste Abweichung beim Ausführen 3 %, Mindestliquidität 8.000 $, die
Strategien (Stop/Kursziel/Zeit-Stop), das Kostenmodell (DEX 0,30 %, Spread 0,10 %,
Grund-Slippage 0,30 % je Chain) und die Filter. Es gibt **keinen Live-Modus**: keine
Einstellung kann echtes Geld, Schlüssel oder Live-Handel einschalten.

### 2. Wo du es einstellst

- **Installer:** `./install.sh --capital 500 --goal 50 --goal-days 30 --risk vorsichtig --chains solana,base --test-days 30 [--accept-warnings]`.
  Ohne Optionen und mit Terminal startet ein kurzer Assistent; mit `--yes` gelten die
  Standardwerte (genau wie v1.1.0). Ungültige Werte brechen ab, **bevor** etwas geändert wird.
  Ein bestehendes Profil ändert der Installer nie.
- **Terminal:** `./tulipa config` (Assistent), `./tulipa config show [--json]`,
  `./tulipa config set KEY=WERT [--yes] [--accept-warnings]`, `./tulipa config preset vorsichtig|standard|mutig`,
  `./tulipa config check [--capital X]`, `./tulipa config history`,
  `./tulipa newrun --capital X`. Exit-Codes: 0 = ok, 1 = abgelehnt/abgebrochen, 2 = ungültige Eingabe.
  Reihenfolge immer: prüfen → nachfragen → speichern.
- **Dashboard:** Einstellungen → *Mein Testlauf*, *Risikoprofil*, *Einordnung*, *Verlauf*.
  Jede Eingabe wird 300 ms nach der letzten Änderung vom Server eingeordnet.

Gespeichert wird das Profil in der Datenbank (Migration 3). Sie ist die Quelle der Wahrheit;
Werte in `.env` werden nur beim allerersten Start übernommen (`./tulipa doctor` zeigt
Abweichungen). Jede Änderung steht mit Zeit, altem/neuem Wert und Quelle im Verlauf.

### 3. Neuer Testlauf

Das Startkapital gehört zum Testlauf: Kontostand, Ergebnisse und Bericht rechnen von ihm aus.
Darum ändert es sich nur mit einem **neuen Testlauf** (`./tulipa newrun --capital X` oder
Dashboard → *Neuen Testlauf starten …*):

1. automatische Sicherung der Datenbank,
2. der alte Lauf wird archiviert (Start, Ende, Startkapital, Endkapital, Netto, Trades),
3. Kontostand, Testphase und Tagesstatistik beginnen neu mit dem neuen Startkapital,
4. geordneter Neustart (im Docker-Betrieb automatisch, sonst Hinweis TUL-703).

Trades und Berichte des alten Laufs bleiben erhalten; der nächste Bericht listet frühere Läufe.

### 4. Die Einordnung – Modell und Formeln

Gerechnet wird in Anteilen des **aktuellen** Kapitals, weil der Risikomanager Positionen in
Prozent des Kapitals bemisst (Zinseszins). Für jede aktive Strategie (Stop `s`, Kursziel `g`,
Zeit-Stop) und die Kosten je Chain:

```
p = max_position_pct/100            r = max_risk_per_trade_pct/100
k = 2·(DEX + Spread/2 + Slippage)/100   Kosten pro Kauf+Verkauf (heute 1,30 %)
f = min(p, r/(s + k))               Positionsanteil: Obergrenze oder Risikobudget
G = f·(g − k)    L = f·(s + k)      Gewinn eines Treffers / Verlust eines Fehltreffers
a = −ln(1 − L)   b = ln(1 + G)
m = (C + T)/C                       Zielfaktor (C Startkapital, T Ziel, N Tage)
p_be     = a/(a + b)                Break-even-Trefferquote
n_all    = ln(m)/(b·N)              Trades pro Tag, wenn JEDER Trade gewinnt
p_req(t) = (ln(m)/(t·N) + a)/(a + b)   nötige Trefferquote bei t Trades pro Tag
t_max    = max_open_positions · 1440 / kürzester Zeit-Stop   Höchsttempo der Regeln
```

Bezugsstrategie ist die mit der niedrigsten Break-even-Quote (heute `listing_momentum`,
Stop 10 %, Kursziel 35 %, Zeit-Stop 120 min; `breakout` 9 %/30 %/180 min). Das Modell ist
absichtlich **optimistisch** (keine Überschneidung der Plätze, keine Volatilitäts-Slippage,
kein Price Impact, unabhängige Treffer). Erreicht selbst dieses Modell das Ziel nicht, ist die
Aussage robust.

**Annahme Tempo:** 5 Trades pro Tag (gerechnet, nicht gemessen – es gibt noch keine echten
Ergebnisse). Im Dashboard und mit `config check --trades-per-day` änderbar. Sobald genug
Trades vorliegen, zeigt Tulipa zusätzlich das **gemessene** Tempo und die gemessene Trefferquote.

**Bänder** für `p_req` beim angenommenen Tempo (Konvention, D38):

| `p_req` | Einordnung |
|---|---|
| ≤ 40 % | ✓ passt |
| ≤ 55 % | ℹ Hinweis |
| ≤ 100 % | ▲ Warnung |
| > 100 % | ■ schwerer Hinweis (rechnerisch unmöglich bei diesem Tempo) |

**Referenztabelle** (Standardregeln, t = 5, N = 30; gerechnet):

| C → T | p_req(5) | Trades/Tag bei 50 % | p_req(60) = bei t_max | Einordnung |
|---|---|---|---|---|
| 100 € → +10 € | 32,3 % | 1,4 | 25,8 % | ✓ |
| 100 € → +20 € | 38,7 % | 2,7 | 26,3 % | ✓ |
| 100 € → +50 € | 55,3 % | 6,1 | 27,7 % | ▲ |
| 100 € → +100 € | 76,7 % | 10,4 | 29,5 % | ▲ |
| 100 € → +1.000 € | 203 % | 35,9 | 40,0 % | ■ |
| 100 € → +10.000 € | 368 % | 69,1 | 53,7 % | ■ |
| 1.000 € → +100 € | 32,3 % | 1,4 | 25,8 % | ✓ |

Break-even der Standardregeln: ≈ 25,2 %. `t_max` = 5 · 1440 / 120 = 60 Trades pro Tag.

**Weitere Prüfungen:**

| Code | Prüft | Einordnung |
|---|---|---|
| `PLA-GOAL` | Ziel gegen Kapital (oben) | Bänder; mit Vorschlag für ein realistischeres Ziel |
| `PLA-RR` | Erreicht eine Strategie das Mindest-Chance-Risiko `(g − k)/(s + k)`? | ▲ wenn einzelne nicht, ■ wenn keine |
| `PLA-MINPOS` | Position `f·C` gegen 0,50 € Mindestgröße | ■ unter 0,50 € (kein Kauf möglich), ℹ unter 1,50 €; „handelbar ab ≈“ = 0,50 €/f |
| `PLA-SLOTS` | `max_open_positions · f` > 100 % des Kapitals? | ▲ |
| `PLA-DAILY` | Tagesgrenze gegen Verlust eines Fehltreffers | ▲ wenn die Grenze kleiner als ein Fehltreffer ist, sonst ℹ „≈ n Fehltreffer“ |
| `PLA-RISK` | Was das Risiko pro Trade in € bedeutet | ℹ |
| `PLA-FEES` | feste Netzwerkgebühr (live) als Anteil der Position gegen den Stop | ▲ ab ⅓ des kleinsten Stops, ■ ab ⅔ oder wenn kein Trade mehr das Chance-Risiko schafft; Vorschlag: Chain abwählen. Nur mit Live-Gebühren, nie mit erfundenen Werten |
| `PLA-CAPACITY` | Pooltiefe für einen Kauf bei 1 % Price Impact: `L = 198 · Kauf` (bei 8.000 $ höchstens ≈ 40 $ Kauf) | ▲ ab 100.000 $, ■ ab 1.000.000 $ |
| `PLA-TESTDAYS` | Testdauer gegen Mindestdaten (7 Tage, 30 Trades) und Zielzeitraum | ℹ |
| `PLA-OK` | alles passt | ✓ |

**Bestätigung:** Ein schwerer Hinweis (■) verbietet nichts, muss aber einmal ausdrücklich
bestätigt werden (Häkchen im Dashboard, Rückfrage im Terminal, `--accept-warnings` in
Skripten). Gefragt wird nur, wenn ein **neuer** schwerer Hinweis entsteht, nicht bei jeder
Änderung erneut (D38).

### 5. Die drei Risikoprofile bei 100 € (gerechnet)

| | Vorsichtig | Standard | Mutig |
|---|---|---|---|
| Risiko pro Trade / Position / Tagesgrenze | 0,1 / 1 / 0,5 % | 0,25 / 2 / 1 % | 0,5 / 5 / 3 % |
| offene Positionen / Chance-Risiko / Pause | 3 / 2 : 1 / 48 h | 5 / 2 : 1 / 24 h | 8 / 2 : 1 / 12 h |
| größte Position | ≈ 0,97 € (Risikobudget bindet) | 2,00 € | ≈ 4,85 € (Risikobudget bindet) |
| Verlust beim Stop | 0,10 € | ≈ 0,23 € | 0,50 € |
| Tagesgrenze | 0,50 € ≈ 5 Fehltreffer | 1,00 € ≈ 4,4 | 3,00 € ≈ 6 |
| Kapital im Einsatz (alle Plätze) | ≈ 2,9 % | 10 % | ≈ 38,8 % |
| handelbar ab ≈ | 51,50 € | 25 € | 10,30 € |

### 6. Nicht geprüft

Die Einordnung kennt keine echten Marktbedingungen: Sniper-Bots, MEV, Latenz, Kurslücken und
die tatsächliche Zahl handelbarer Gelegenheiten sind nicht enthalten. Paper-Ergebnisse sind
optimistischer als echter Handel.

---

## English

### 1. What you can set

| Key | Meaning | Default | Allowed (technical limit) | Takes effect |
|---|---|---|---|---|
| `start_capital_eur` | start capital (play money) | 100 | 1 … 100,000,000, 2 decimals | only with a **new test run** |
| `goal_net_eur` | net profit goal | 1000 | 0 … 1,000,000,000 (0 = no goal) | right away |
| `goal_days` | period for the goal | 30 | 1 … 3650 days | right away |
| `test_phase_days` | test duration until the final report | 30 | 1 … 3650 days | right away |
| `max_risk_per_trade_pct` | largest planned loss per trade | 0.25 | > 0 … 100 % | right away |
| `max_position_pct` | largest position size | 2 | > 0 … 100 % | right away |
| `daily_loss_limit_pct` | daily loss limit | 1 | > 0 … 100 % | right away |
| `max_open_positions` | open positions at once | 5 | 1 … 50 | right away |
| `min_reward_risk` | minimum reward-to-risk after costs | 2 | 1 … 20 (: 1) | right away |
| `reentry_cooldown_hours` | pause after a loss (same token) | 24 | 0 … 720 hours | right away |
| `chains` | watched chains | solana,ethereum,base | at least one | after a restart |

The technical limits only stop values that would break the program (division by zero, 0 open
positions, overflow). **Everything in between is allowed** – unrealistic combinations too. They
get an explanation (section 4), not a ban.

Not adjustable: minimum position €0.50, maximum price impact 1 %, maximum fill drift 3 %,
minimum liquidity $8,000, the strategies (stop/target/time stop), the cost model (DEX 0.30 %,
spread 0.10 %, base slippage 0.30 % per chain) and the filters. There is **no live mode**: no
setting can switch on real money, keys or live trading.

### 2. Where you set it

- **Installer:** `./install.sh --capital 500 --goal 50 --goal-days 30 --risk vorsichtig --chains solana,base --test-days 30 [--accept-warnings]`.
  Without options and with a terminal a short wizard starts; with `--yes` the defaults apply
  (exactly as v1.1.0). Invalid values stop **before** anything is changed. The installer never
  changes an existing profile.
- **Terminal:** `./tulipa config` (wizard), `./tulipa config show [--json]`,
  `./tulipa config set KEY=VALUE [--yes] [--accept-warnings]`, `./tulipa config preset vorsichtig|standard|mutig`,
  `./tulipa config check [--capital X]`, `./tulipa config history`,
  `./tulipa newrun --capital X`. Exit codes: 0 = ok, 1 = refused/aborted, 2 = invalid input.
  Order is always: check → ask → save.
- **Dashboard:** Settings → *My test run*, *Risk profile*, *Assessment*, *History*. Every input
  is assessed by the server 300 ms after the last change.

The profile is stored in the database (migration 3). It is the source of truth; values in
`.env` are only taken over on the very first start (`./tulipa doctor` shows differences). Every
change is in the history with time, old/new value and source.

### 3. New test run

The start capital belongs to the test run: balance, results and report are computed from it.
So it only changes with a **new test run** (`./tulipa newrun --capital X` or dashboard →
*Start a new test run …*):

1. automatic database backup,
2. the old run is archived (start, end, start capital, end equity, net, trades),
3. balance, test phase and daily statistics start over with the new start capital,
4. orderly restart (automatic in Docker, otherwise note TUL-703).

Trades and reports of the old run are kept; the next report lists earlier runs.

### 4. The assessment – model and formulas

See the formula block in the German section (identical symbols). In short: position share
`f = min(p, r/(s + k))`, gain/loss of a hit/miss `G = f·(g − k)`, `L = f·(s + k)`,
`a = −ln(1 − L)`, `b = ln(1 + G)`, goal factor `m = (C + T)/C`, break-even `p_be = a/(a + b)`,
required hit rate `p_req(t) = (ln(m)/(t·N) + a)/(a + b)`, rules' maximum pace
`t_max = max_open_positions · 1440 / shortest time stop`. The model is deliberately
**optimistic**; if even it misses the goal, the statement is robust.

**Pace assumption:** 5 trades per day (calculated, not measured). Adjustable in the dashboard
and with `config check --trades-per-day`. Once enough trades exist, Tulipa also shows the
**measured** pace and hit rate.

**Bands** for `p_req` at the assumed pace: ≤ 40 % ✓ · ≤ 55 % ℹ · ≤ 100 % ▲ · > 100 % ■.

**Reference table** (default rules, t = 5, N = 30; calculated):

| C → T | p_req(5) | trades/day at 50 % | p_req(60) | assessment |
|---|---|---|---|---|
| €100 → +€10 | 32.3 % | 1.4 | 25.8 % | ✓ |
| €100 → +€20 | 38.7 % | 2.7 | 26.3 % | ✓ |
| €100 → +€50 | 55.3 % | 6.1 | 27.7 % | ▲ |
| €100 → +€100 | 76.7 % | 10.4 | 29.5 % | ▲ |
| €100 → +€1,000 | 203 % | 35.9 | 40.0 % | ■ |
| €100 → +€10,000 | 368 % | 69.1 | 53.7 % | ■ |
| €1,000 → +€100 | 32.3 % | 1.4 | 25.8 % | ✓ |

Break-even of the default rules ≈ 25.2 %; `t_max` = 5 · 1440 / 120 = 60 trades per day.

Further checks (codes as in the German table): `PLA-RR` reward-to-risk reachable, `PLA-MINPOS`
position against the €0.50 minimum (■ below €0.50, ℹ below €1.50; "tradable from ≈ €0.50/f"),
`PLA-SLOTS` all slots above 100 % of capital (▲), `PLA-DAILY` daily limit against one miss,
`PLA-RISK` risk per trade in €, `PLA-FEES` live network fee per round trip against the stop
(▲ from ⅓ of the smallest stop, ■ from ⅔ or when no trade reaches the reward-to-risk; only with
live fees, never with invented values), `PLA-CAPACITY` pool depth `L = 198 · buy` for 1 % price
impact (≈ $40 buy at $8,000; ▲ from $100,000, ■ from $1,000,000), `PLA-TESTDAYS`, `PLA-OK`.

**Confirmation:** a severe note (■) forbids nothing but needs one explicit confirmation
(tick in the dashboard, question in the terminal, `--accept-warnings` in scripts) – only when a
**new** severe note appears (D38).

### 5. The three risk profiles at €100 (calculated)

| | Cautious (`vorsichtig`) | Standard | Bold (`mutig`) |
|---|---|---|---|
| risk per trade / position / daily limit | 0.1 / 1 / 0.5 % | 0.25 / 2 / 1 % | 0.5 / 5 / 3 % |
| open positions / reward-to-risk / pause | 3 / 2 : 1 / 48 h | 5 / 2 : 1 / 24 h | 8 / 2 : 1 / 12 h |
| largest position | ≈ €0.97 (risk budget binds) | €2.00 | ≈ €4.85 (risk budget binds) |
| loss at the stop | €0.10 | ≈ €0.23 | €0.50 |
| daily limit | €0.50 ≈ 5 misses | €1.00 ≈ 4.4 | €3.00 ≈ 6 |
| capital in use (all slots) | ≈ 2.9 % | 10 % | ≈ 38.8 % |
| tradable from ≈ | €51.50 | €25 | €10.30 |

### 6. Not checked

The assessment knows no real market conditions: sniper bots, MEV, latency, price gaps and the
real number of tradable opportunities are not included. Paper results are more optimistic than
real trading.
