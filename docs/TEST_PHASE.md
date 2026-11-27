# 30-Tage-Testphase / 30-day test phase

## Deutsch

**Was passiert?**

1. Beim allerersten Start speichert Tulipa das Startdatum (Berliner Zeit) in der Datenbank
   (Tabelle `test_phase`). Das Datum bleibt bei Neustarts, Updates und Sicherungen erhalten.
2. Das Dashboard zeigt auf der Übersicht und der Seite **Bericht** einen Fortschrittsbalken
   „Tag X von 30“.
3. Jeden Tag werden Tagesstatistiken gespeichert (Tabelle `daily_stats`): Kapital zu
   Tagesbeginn und -ende, realisierter Gewinn/Verlust, eröffnete und geschlossene Trades,
   Gebühren und ob die Tagesverlustgrenze erreicht wurde.
4. Während der Testphase kannst du jederzeit einen **Zwischenstand** ansehen und
   herunterladen (Seite **Bericht** → „Als Markdown herunterladen“).
5. **Nach Tag 30** (genau 30 × 24 Stunden nach dem Start) erstellt Tulipa automatisch
   einmalig den **Abschlussbericht** – auf Deutsch und Englisch. Er liegt
   - im Dashboard auf der Seite **Bericht**,
   - als Datei `data/app/reports/tulipa-30-day-report-de.md` bzw. `-en.md`,
   - in der Datenbank (Tabelle `reports`).
6. **Danach läuft der Bot ganz normal im Paper-Modus weiter.** Es gibt keine Umschaltung,
   keinen Live-Modus und keine automatische Änderung der Strategie.

**Was steht im Bericht?**

- Startkapital, Kapital am Ende, Nettoergebnis nach allen Kosten
- Alle Kennzahlen (Trades, Win Rate, Ø Gewinn/Verlust, Profit Factor, Max. Drawdown,
  Ø Haltedauer, Gebühren, Slippage) – gesamt, **nach Chain** und **nach Strategie**
- Alle Kill-Switch-Ereignisse (Not-Aus, Tageslimit, Sicherheitsstopp, Datenausfall-Pausen)
- Alle Datenausfälle (Quelle, Beginn, Ende)
- Das Ziel „1.000 € netto pro Monat“ nüchtern gerechnet
- Ein **ehrliches Fazit ohne Prognose**

**Warum keine Prognose?** 30 Tage Paper-Trading mit 100 € sind statistisch wenig. Paper-
Ergebnisse sind optimistischer als echter Handel: Sniper-Bots, MEV und Latenz kosten im
echten Handel Geld, das hier nicht vollständig simuliert werden kann.

## English

1. On the very first start Tulipa stores the start date (Berlin time) in the database.
   It survives restarts, updates and backups.
2. The dashboard shows a progress bar "Day X of 30".
3. Daily statistics are stored every day (`daily_stats`).
4. You can view and download an **interim report** at any time.
5. **After day 30** (exactly 30 × 24 hours after the start) Tulipa automatically creates the
   **final report** once, in German and English: on the **Report** page, as
   `data/app/reports/tulipa-30-day-report-{de,en}.md` and in the database.
6. **Afterwards the bot simply keeps running in paper mode.** Nothing switches.

The report contains all metrics by chain and strategy, kill switch events, data outages,
the "€1,000 net per month" goal and an honest conclusion without forecasts.
