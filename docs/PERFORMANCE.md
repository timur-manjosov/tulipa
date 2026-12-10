# Performance – Messung und Simulation / measurement and simulation

Kurzfassung (DE): Diese Datei trennt strikt **gemessen** (real ausgeführt), **simuliert**
(echter Code gegen Mock-APIs in virtueller Zeit) und **nicht geprüft**. Kein Wert hier stammt
aus einem Lauf gegen die echten Börsen-APIs: Die Entwicklungs-Sandbox konnte sie nicht
erreichen (Proxy-Sperre, `ProxyError` bei `python -m core.cli check-sources` am 2026-12-09).

Summary (EN): this file strictly separates **measured** (really executed), **simulated** (real
code against mock APIs in virtual time) and **not checked**. No number here comes from a run
against the real market APIs – the development sandbox could not reach them.

## Methode / method

| Werkzeug / tool | Was / what | Art / kind |
|---|---|---|
| `python -m bench.pipeline` | Echter Orchestrator, echte Agenten, echte Rate-Limiter und echte SQLite-Datei gegen Mock-APIs (`bench/world.py`) in **virtueller Zeit** (2 h je Lauf, 3 Seeds, Median). / Real orchestrator, agents, limiters and SQLite against mock APIs in virtual time. | simuliert / simulated |
| `python -m bench.inprocess` | Python-/SQLite-Kosten von `watch_cycle` und einem FILTER-Durchlauf mit Fake-Providern (ohne Netz). / Pure Python + SQLite cost. | gemessen / measured |
| `python -m bench.frontend` | Größen aus `frontend/dist` (gzip Stufe 9). / Bundle sizes. | gemessen / measured |

**Annahmen der Simulation / simulation assumptions** (`bench/world.py`): 3 neue Paare pro Chain
und Minute (Szenario `busy`: 10), 15 % bestehen die Marktprüfung ab 10 min Alter, weitere 7,5 %
werden später aktiv, 60 % davon sind sicher; DexScreener indexiert nach 0–3 min; Latenz
150–600 ms; 1 % HTTP 500; Anbieter-Limits: GeckoTerminal 5/min, GoPlus 30/min, DexScreener
300/min (Paare) bzw. 60/min (Profile). Die Marktwelt ist erfunden – absolute Zahlen sind nur
im Vergleich v1.0.0 ↔ v1.1.0 aussagekräftig, nicht als Vorhersage für echte Märkte.

Szenarien: `normal`; `busy` (mehr Zulauf); `source_down` (GoPlus hängt 30 min in Timeouts);
`rate_limited` (GeckoTerminal antwortet 30 min mit HTTP 429 über 2/min); `network_down`
(20 min kein Internet); `fx_blip` (Frankfurter 2 min nicht erreichbar direkt nach dem Start).

## Baseline v1.0.0

### Pipeline (simuliert, Median aus 3 Seeds, je 2 h)

| Szenario | Sicherheitsprüfungen/h | erste Beobachtung (min) – davon über neue Pools | Wartezeit bereit→geprüft Median / P95 (min) | verhungert (> 20 min) | Reaktion Ausfall → Quelle „ungesund“ (s) | Ampel gelb (min) |
|---|---|---|---|---|---|---|
| normal | 89,5 | 2,5 – 16,7 | 8,8 / 16,0 | 32 von 190 | – | 0 |
| busy | 2,0 | 2,4 – nie | 0,0 / 0,1 (n = 4) | 577 von 581 | – | 0 |
| source_down | 73,0 | 2,5 – 16,7 | 9,4 / 20,2 | 69 von 198 | 242 | 26,2 |
| rate_limited | 85,0 | 2,5 – 16,7 | 8,9 / 16,0 | 29 von 175 | – (429 gilt nicht als Ausfall) | 0 |
| network_down | 73,5 | 2,5 – 16,7 | 8,8 / 28,2 | 50 von 163 | 36 | 20,3 |
| fx_blip | 89,0 | 2,5 – 16,7 | 8,6 / 14,8 | 31 von 191 | – | **30,0** |

Beobachtungen / observations:

* **busy:** Bei viel Zulauf bricht v1.0.0 ein (2 Prüfungen/h). Ursache: `pending_tokens()` nimmt
  immer die *neuesten* 60 Token; das sind fast nur zu junge Token, die zurückgestellt werden.
  Zurückgestellte Token kommen danach nie mehr nach vorn und verfallen nach 30 min (Befund 4a
  bestätigt, simuliert).
* **normal:** Die Nachfrage nach Prüfungen liegt in dieser Welt bei ~100/h; v1.0.0 schafft 89,5/h,
  aber mit Wartezeit (Median 8,8 min) und 17 % verhungerten Token. Die theoretische Obergrenze
  von v1.0.0 liegt bei 4 Prüfungen pro Zyklus (~90 s Pause + Suchdauer) ≈ 100–120/h (Befund 1).
* **erste Beobachtung:** über DexScreener-Profile nach ~2,5 min (Profile liefern oft schon ältere
  Token); über neue GeckoTerminal-Pools nach 16,7 min. Die erwarteten „≥ 25 min“ aus der Analyse
  gelten für einen Token, der mit Alter 0 gefunden wird (10 min Mindestalter + 15 min festes
  Requeue). Seite 1 der neuen Pools enthält beim Start schon 0–7 min alte Pools – daher früher.
* **fx_blip:** Ein Ausfall des Wechselkursdienstes von nur 2 Minuten beim Start färbt die Ampel
  **30 Minuten gelb**, weil der Kurs nur alle 30 min neu geladen wird – sehr wahrscheinlich die
  „orange Meldung“, die Nutzer gesehen haben (simuliert).
* **source_down:** Die Suche (gleiche Schleife wie die Prüfung) stand bis zu 374 s still.
* Nutzung (normal): GeckoTerminal 1,4/min (eigenes Limit 5/min), DexScreener 9,3/min
  (eigenes Limit 120/min, ~8 %), GoPlus 1,4/min (eigenes Limit 10/min). Kein HTTP 429.

### In-Process (gemessen, echte Zeit, Median aus 5 Läufen, Sandbox-CPU)

| N beobachtete Token | `watch_cycle` (ms) | ms/Token | FILTER-Durchlauf (ms) |
|---|---|---|---|
| 20 | 15 | 0,75 | 8 |
| 60 | 46 | 0,77 | 15 |
| 180 | 137 | 0,76 | 14 |
| 360 | 251 | 0,70 | 16 |

Die Analyse nannte ~111 ms für 180 Token; hier 137 ms auf einer anderen Maschine – gleiche
Größenordnung. Python/SQLite ist nicht der Engpass. (FILTER-Durchlauf v1.0.0: höchstens 60 Token,
höchstens 4 Sicherheitsprüfungen.)

### Frontend (gemessen, `npm run build`)

| | v1.0.0 |
|---|---|
| Initial-JS | 762,3 kB (222,8 kB gzip) – ein einziger Block |
| Initial-CSS | 34,8 kB (6,7 kB gzip) |
| Schriftdateien | 12 (woff + woff2, inkl. latin-ext), 152,7 kB |

(Vite selbst meldet 225,8 kB gzip; `bench.frontend` nutzt gzip-Stufe 9.)

## v1.1.0 – Ergebnis / result

Gleiche Werkzeuge, gleiche Welt, gleiche Seeds wie die Baseline (Code-Stand des Branches nach
Paket F, neu simuliert am 2026-12-10 mit dem korrigierten Zeit-Werkzeug aus D32; die Baseline
wurde dabei mit demselben Werkzeug wiederholt und ergab exakt dieselben Werte wie oben).

Summary (EN), same tools, world and seeds as the baseline – **simulated** unless marked measured:
security checks per hour under load 2 → 345, normal 89.5 → 121 (supply-limited: every eligible
token is checked, median wait 1.1 min instead of 8.8, no starved tokens); first watch 2.5 → 0.3 min;
a 2-minute FX outage no longer turns the light yellow (30 → 0 min); outages are detected faster
(242 → 104 s, 36 → 8 s), but after a 20-minute network outage the light stays yellow ~3 min longer
than in v1.0.0 because of the circuit-breaker back-off (≤ 300 s). No HTTP 429, peaks below every
provider limit. Measured: `watch_cycle` ~45 % faster; first-load JavaScript 222.8 → 103.1 kB gzip
(the 35 % target was missed), fonts 152.7 → 44.9 kB.

### Pipeline (simuliert, Median aus 3 Seeds, je 2 h)

| Szenario | Prüfungen/h v1.0.0 → **v1.1.0** | erste Beobachtung (min) – über neue Pools | Wartezeit bereit→geprüft Median / P95 (min) | verhungert (> 20 min) | Reaktion Ausfall → Quelle „ungesund“ (s) v1.0.0 → v1.1.0 | Ampel gelb (min) v1.0.0 → **v1.1.0** |
|---|---|---|---|---|---|---|
| normal | 89,5 → **121,0** | 0,3 – 5,0 | 1,1 / 11,3 | 0 von 202 | – | 0 → **0** |
| busy | 2,0 → **345,0** | 0,3 – 9,5 | 1,2 / 11,9 | 0 von 583 | – | 0 → **0** |
| source_down | 73,0 → **126,5** | 0,3 – 5,0 | 1,1 / 10,8 | 0 von 215 | 242 → **104** | 26,2 → **27,1** |
| rate_limited | 85,0 → **114,5** | 0,3 – 5,0 | 1,1 / 10,7 | 0 von 200 | – (erste Meldung nach 6 s; 429 gilt nicht als Ausfall) | 0 → **0** |
| network_down | 73,5 → **104,0** | 0,3 – 5,0 | 1,2 / 21,1 | 12 von 182 | 36 → **8** | 20,3 → **23,6** |
| fx_blip | 89,0 → **115,0** | 0,3 – 5,0 | 1,1 / 11,1 | 0 von 199 | – | **30,0 → 0** |

Einordnung / reading the numbers:

* **busy (Last):** 2 → 345 Prüfungen/h (×172). Das ist der Fall, für den die faire Warteschlange
  gebaut wurde (Befund 4a). Ziel „≥ 2,5× unter Last“: erreicht (simuliert).
* **normal:** +35 % (89,5 → 121). Hier ist nicht die Pipeline der Engpass, sondern das
  **Angebot**: In dieser Welt werden in 2 h nur ~200 prüfbare Token geeignet; v1.1.0 prüft alle
  davon (entdeckt/geeignet 202/202) mit 1,1 min Median-Wartezeit statt 8,8 min, und kein Token
  verhungert mehr (vorher 17 %). Eine 2,5-fache Steigerung ist hier nicht möglich, ohne Token
  doppelt zu prüfen – deshalb wird sie für `normal` **nicht** behauptet.
* **erste Beobachtung:** 2,5 → 0,3 min; über neue Pools 16,7 → 5,0 min.
* **fx_blip:** 30 → 0 gelbe Minuten. Ein kurzer Ausfall des Wechselkursdienstes färbt die Ampel
  nicht mehr; der zuletzt bekannte Kurs bleibt gespeichert, die EZB ist Ersatzquelle.
* **source_down / network_down:** Quelle früher als „ungesund“ erkannt (104 s statt 242 s bzw. 8 s statt 36 s). Die
  Suche steht nicht mehr still (größte Lücke der Such-Schleife 16 s statt 374 s).
  **Zielkonflikt (ehrlich):** Nach Ende eines 20-minütigen Netzausfalls ist die Ampel ~3 min
  *länger* gelb als in v1.0.0 (23,6 statt 20,3 min; je Seed 22,1–25,0 min). Ursache: Der Circuit-Breaker verdoppelt seine
  Pause bis höchstens 300 s (±20 %), bevor er wieder probiert – das schont die Anbieter während
  eines Ausfalls, verzögert aber die Entwarnung um bis zu einen Breaker-Takt. Bei `source_down`
  (30 min Ausfall) gilt dasselbe: 5 min Ruhefrist (nur „info“), dann gelb, plus Nachlauf → 27,1 min. Kandidat für
  eine spätere Feinjustierung (kürzere Höchstpause), in v1.1.0 bewusst nicht geändert.
* **network_down:** 12 von 182 Token warten über 20 min – während 20 min ohne Internet kann
  niemand prüfen; v1.0.0: 50 von 163.

**Nutzung gegen Limits (normal, Median-Lauf) / usage vs. limits:**

| Quelle | Ø pro min | Spitze pro min | Anbieter-Limit | HTTP 429 |
|---|---|---|---|---|
| GeckoTerminal | 3,0 | 4 | 5 | 0 |
| DexScreener (Paare) | 27,0 | 40 | 300 | 0 |
| DexScreener (Profile) | 1,0 | 1 | 60 | 0 |
| GoPlus | 2,0 | 10 | 30 | 0 |
| RugCheck | 0,8 | 10 | 60 | 0 |
| Honeypot.is | 1,3 | 6 | 60 | 0 |
| Öffentlicher RPC | 1,9 | 3 | 60 | 0 |

Unter Last (`busy`) liegt die höchste Spitze bei GoPlus 10/min und DexScreener 49/min – unter
allen Limits, kein 429. Die einzigen 429 (30 Stück) stammen aus `rate_limited`, wo die Mock-API sie
absichtlich ab 2/min schickt. Die eigenen Limits in `core/http.py` sind unverändert und bleiben
unter den in `docs/DATA_SOURCES.md` dokumentierten Grenzen.

**Größte Lücke je Schleife (s, normal):** Suche 16 · Prüfung 64 · Beobachtung 60 · Positionen 16 ·
Gesundheit 4. (v1.0.0 hatte eine gemeinsame Schleife für Suche und Prüfung: Lücke 144 s im
Szenario normal, bis 374 s bei `source_down`.)
Dieselben Grenzen sichert `backend/tests/test_regression.py` dauerhaft ab (0,5 h, Seed 1).

### In-Process (gemessen, echte Zeit, Median aus 5 Läufen, Sandbox-CPU, 2 Läufe)

| N beobachtete Token | `watch_cycle` (ms) v1.0.0 → v1.1.0 | ms/Token | FILTER-Durchlauf (ms) v1.0.0 → v1.1.0 |
|---|---|---|---|
| 20 | 15 → 10–12 | 0,5–0,6 | 8 → 12–13 |
| 60 | 46 → 23–31 | 0,4–0,5 | 15 → 11–13 |
| 180 | 137 → 73–75 | 0,4 | 14 → 15–16 |
| 360 | 251 → 140–149 | 0,4 | 16 → 22–23 |

`watch_cycle` ist etwa **45 % schneller** (gebündelte Schreibzugriffe und neue Indizes, D20). Ein FILTER-Durchlauf ist etwas
teurer, weil er nicht mehr bei 4 Sicherheitsprüfungen abbricht, sondern die faire Warteschlange
abarbeitet – gegenüber den Netz-Wartezeiten (Sekunden) vernachlässigbar.

### Frontend (gemessen, `python -m bench.frontend`, gzip Stufe 9)

| | v1.0.0 | v1.1.0 |
|---|---|---|
| Initial-JS | 762,3 kB (222,8 kB gzip), ein Block | 318,7 kB (**103,1 kB gzip**) |
| Initial-CSS | 34,8 kB (6,7 kB gzip) | 37,7 kB (7,1 kB gzip) |
| Schriftdateien | 12 (woff + woff2, inkl. latin-ext), 152,7 kB | 3 (latin woff2), **44,9 kB**, vorgeladen |
| Alle JS | 762,3 kB (222,8 kB gzip) | 794,7 kB (240,5 kB gzip) in 20 Dateien |

Erster Aufruf: −54 % JavaScript, −71 % Schriften. Die Diagramm-Bibliothek (117 kB gzip) lädt erst,
wenn eine Kurve zu zeichnen ist. Das Prompt-Ziel „≤ 35 % des alten Initial-JS“ (≈ 79 kB) ist
**verfehlt**: React + Router allein sind 81,6 kB gzip (siehe D27).

Playwright gegen `python -m bench.demo` (gemessen, Chromium, lokal): 9 API-Aufrufe beim Laden des
Cockpits, keine doppelten, **keine Anfrage an fremde Server**.

## v1.3.0 – Design (gemessen)

Gemessen mit `python -m bench.frontend` nach `npm run build` (gzip-Werte, gleiche Einheit wie
Vite). „Vorher“ = `main` (v1.2.0) mit TypeScript 6.0.3 (D44), „nachher“ = Branch `design`.
Summary (EN): first-load JS +7.5 kB gzip (new theme/dialog code, Google Sans instead of Sora),
CSS +2.5 kB, one font file of 36 kB instead of three of 44.9 kB; every value inside its budget.

| Messgröße | Vorher | Nachher | Budget | |
|---|---:|---:|---:|---|
| Erstes Laden JS (gzip) | 107,3 kB | 114,8 kB | ≤ 130 kB | ✓ |
| CSS (gzip) | 7,2 kB | 9,7 kB | ≤ 25 kB | ✓ |
| größter Seiten-Chunk (gzip) | 5,59 kB (`profile`) | 7,20 kB (`Cockpit`) | ≤ 30 kB je Seite | ✓ |
| Schrift, vorgeladen | 44,9 kB (3 × Sora) | 36,0 kB (1 × Google Sans, variabel) | – | |
| alle JS-Dateien (gzip) | 250,2 kB in 20 Dateien | 265,4 kB in 21 Dateien | – | |
| Diagramm-Chunk `charts` (gzip, nachgeladen) | 117,2 kB | 116,0 kB | – | |
| Layoutverschiebung (CLS) je Seite | nicht gemessen | 0,000–0,019 | keine | ✓ |

Seiten-Chunks nachher (gzip): Cockpit 7,20 · profile 5,96 · Trading 2,55 · Safety 2,44 ·
Agents 2,07 · Proposals 1,89 · Settings 1,81 · Goal 1,80 · Report 1,47 · Logs 1,35 · Chains 1,35 ·
Overview 1,28 · Help 0,70 kB. Keine neue Laufzeit-Abhängigkeit außer der Schrift (D45).
CLS: `python -m bench.screenshots --qa` (Chromium, 1440 × 900, frischer Aufruf, 2,5 s
beobachtet, beide Themen); Einzelausreißer siehe `docs/DESIGN.md`, Checkliste.

## Nicht geprüft / not checked

* Echter Durchsatz gegen die Live-APIs (Sandbox ohne Zugang). Alle Pipeline-Zahlen oben sind
  **simuliert**.
* Verhalten der echten Anbieter bei Last (Limits sind aus der Doku übernommen, siehe
  `docs/DATA_SOURCES.md`).
* Ein echter Server (VPS) mit Domain und Caddy/HTTPS in v1.1.0; WSL2; macOS; ARM64.
* Ziehen des fertigen Images von GHCR (das Paket existiert erst nach dem ersten Release; getestet
  wurde der Rückfall „lokal bauen“).
* Ladezeiten über echte Mobilfunk-/DSL-Verbindungen (nur Größen gemessen).
