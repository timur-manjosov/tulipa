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

## Nicht geprüft / not checked

* Echter Durchsatz gegen die Live-APIs (Sandbox ohne Zugang).
* Verhalten der echten Anbieter bei Last (Limits sind aus der Doku übernommen, siehe
  `docs/DATA_SOURCES.md`).
