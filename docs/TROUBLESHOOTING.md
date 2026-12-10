# Probleme lösen / Troubleshooting

[Deutsch](#deutsch) · [English](#english)

Kurzfassung und Code-Tabelle stehen in der [README](../README.md#9-probleme-lösen). Hier sind alle Fälle ausführlich.
The short version and the code table are in the [README](../README.en.md#9-troubleshooting). This page explains every case in detail.

---

## Deutsch

**Immer zuerst:**

```bash
cd ~/tulipa && ./tulipa doctor
```

Der Doctor prüft Docker und Compose-Version, die Dienste, die laufende Version, Ports (80/443 bzw. 8000 lokal), die Domain,
IPv4/IPv6, Namensauflösung, jede Datenquelle per HTTPS mit Antwortzeit, Datenbank, Speicherplatz, Arbeitsspeicher und Uhrzeit
(und erkennt WSL2/macOS). Jeder Punkt bekommt ✅, ⚠️ oder ❌ – und bei Problemen steht darunter, was zu tun ist.

Die Codes (`TUL-…`) sind überall dieselben: in den Logs, im Dashboard und hier.

<details>
<summary><b>1. Die Seite ist nicht erreichbar</b></summary>

**Ursache:** Der Server läuft nicht, die Dienste sind gestoppt oder eine Firewall blockiert Port 80/443.
**Lösung:** `./tulipa doctor` ausführen. Wenn ein Dienst nicht läuft: `./tulipa start`. Viele Anbieter haben
eine eigene „Cloud-Firewall“ im Kundenbereich – dort Port **80** und **443** (TCP) freigeben.
**Lokaler Modus:** Läuft Docker Desktop? Ist Port 8000 von einem anderen Programm belegt? `./tulipa doctor` zeigt es.
</details>

<details>
<summary><b>2. Passwort vergessen</b></summary>

**Lösung:** Per SSH verbinden und `./tulipa password` ausführen. Alle bisherigen Anmeldungen werden dabei beendet.
</details>

<details>
<summary><b>3. „Zu viele Versuche“ beim Login (TUL-601)</b></summary>

**Ursache:** 5 falsche Passwörter in 15 Minuten – Schutz vor Angreifern.
**Lösung:** 15 Minuten warten. Passwort vergessen? `./tulipa password`.
</details>

<details>
<summary><b>4. Domain eingerichtet, aber kein HTTPS</b></summary>

**Ursache:** Der A-Record zeigt noch nicht (oder falsch) auf den Server, oder Port 80/443 ist gesperrt.
Das Zertifikat kann erst ausgestellt werden, wenn die Domain auf den Server zeigt.
**Lösung:** `./tulipa doctor` zeigt, worauf die Domain zeigt. A-Record korrigieren, einige Minuten warten,
dann `./tulipa restart`. Details: `./tulipa logs caddy`.
</details>

<details>
<summary><b>5. „Datenquelle nicht erreichbar“ (TUL-101)</b></summary>

**Ursache:** Eine kostenlose Datenquelle (z. B. DexScreener) antwortet gerade nicht.
**Ist das schlimm?** Nein. Ohne Daten eröffnet der Bot keine neuen Trades (TUL-304); offene Positionen werden weiter überwacht.
**Lösung:** Meist erledigt es sich in Minuten. Hält es an: `./tulipa doctor` und die Internetverbindung des Servers prüfen.
</details>

<details>
<summary><b>6. „Abfrage-Limit erreicht“ (TUL-102)</b></summary>

**Ursache:** Kostenlose Datenquellen erlauben nur eine bestimmte Zahl Anfragen pro Minute.
**Lösung:** Nichts tun – der Bot wartet automatisch. Optional: kostenlosen CoinGecko-Demo-Key unter
**Einstellungen** eintragen (dort steht, wo man ihn bekommt).
</details>

<details>
<summary><b>7. „Veraltete Marktdaten“ (TUL-103) oder „Widersprüchliche Daten“ (TUL-104)</b></summary>

**Ursache:** Kurse sind zu alt oder zwei Quellen nennen sehr unterschiedliche Preise.
**Lösung:** Nichts tun. Der Bot handelt in solchen Fällen absichtlich nicht.
</details>

<details>
<summary><b>8. Not-Aus aktiv (TUL-301) / Sicherheitsstopp (TUL-303)</b></summary>

**Ursache:** Der Not-Aus wurde eingeschaltet – oder der Bot hat eine Unstimmigkeit erkannt und sich selbst gestoppt.
**Lösung:** Not-Aus: Dashboard → **Sicherheit** → „Not-Aus aufheben“ oder `./tulipa killswitch off`.
Sicherheitsstopp: erst `./tulipa doctor`, dann auf der Seite **Sicherheit** aufheben.
</details>

<details>
<summary><b>9. Tagesverlustgrenze erreicht (TUL-302)</b></summary>

**Ursache:** Heute wurde 1 % des Tagesstartkapitals verloren.
**Lösung:** Nichts tun. Um Mitternacht (Berliner Zeit) hebt sich die Sperre automatisch auf.
</details>

<details>
<summary><b>10. Seit Stunden keine Trades (TUL-201)</b></summary>

**Ursache:** Kein Token hat alle Prüfungen bestanden, oder die Kosten wären zu hoch. Das ist bei
Memecoins häufig – und gut so.
**Lösung:** Auf der Seite **Agenten** siehst du für jeden Token, warum er abgelehnt wurde. Prüfe auf
**Sicherheit**, ob eine Sperre aktiv ist.
</details>

<details>
<summary><b>11. „Wechselkurs nicht verfügbar“ (TUL-105) oder „Gebühren unklar“ (TUL-106)</b></summary>

**Ursache:** Der Euro-Kurs (EZB) oder der aktuelle Gaspreis konnte nicht geladen werden.
**Lösung:** Nichts tun – der Bot versucht es automatisch erneut und handelt bis dahin nicht.
</details>

<details>
<summary><b>12. Festplatte fast voll (TUL-401)</b></summary>

**Lösung:** Alte Docker-Daten löschen mit `docker system prune` (fragt vorher nach). Alte Sicherungen
liegen in `~/tulipa/data/app/backups` und können gelöscht werden. Danach `./tulipa doctor`.
</details>

<details>
<summary><b>13. Update fehlgeschlagen</b></summary>

**Ursache:** Keine Internetverbindung, oder Dateien im Tulipa-Ordner wurden von Hand geändert.
**Lösung:** `git status` zeigt geänderte Dateien. Mit `git checkout -- .` werden sie zurückgesetzt
(deine Daten in `data/` und die `.env` bleiben unberührt). Dann erneut `./tulipa update`.
**„Die neue Version ist nicht gesund gestartet“:** Das Update rollt dann **automatisch** auf die vorherige Version
zurück – Programmdateien und Programm-Abbild. Deine Daten bleiben erhalten; die Sicherung von vor dem Update wird
angezeigt. Bitte `./tulipa logs` ansehen und ein Issue mit der Ausgabe von `./tulipa doctor` anlegen.
</details>

<details>
<summary><b>14. Der Bot wurde neu gestartet (TUL-402)</b></summary>

**Ursache:** Update, Server-Neustart oder Absturz. Kapital, Positionen und Sperren wurden vollständig aus der Datenbank wiederhergestellt.
**Lösung:** Nichts tun. Bei häufigen Neustarts: `./tulipa logs`.
</details>

<details>
<summary><b>15. Datenbankfehler (TUL-403) / Sicherung fehlgeschlagen (TUL-404)</b></summary>

**Lösung:** `./tulipa doctor` (Speicherplatz!). Notfalls mit `./tulipa restore` die letzte Sicherung einspielen.
</details>

<details>
<summary><b>16. „Internetverbindung des Servers gestört“ (TUL-107)</b></summary>

**Ursache:** Mehrere Datenquellen sind gleichzeitig nicht erreichbar – das liegt fast immer an der Internetverbindung des Servers bzw. deines Rechners, nicht an den Quellen.
**Ist das schlimm?** Nein. Ohne Daten eröffnet der Bot keine neuen Trades; sobald die Verbindung zurück ist, arbeitet er weiter.
**Lösung:** 1. Prüfen, ob der Rechner Internet hat. 2. `./tulipa doctor` zeigt, welche Quellen erreichbar sind. 3. Bei WSL2 oder VPN: Verbindung neu aufbauen bzw. Rechner neu starten.
</details>

<details>
<summary><b>17. „Aufwärmphase“ (TUL-108, blaue Ampel)</b></summary>

**Ursache:** Der Bot ist gerade gestartet: Er lädt den Wechselkurs, prüft die Datenquellen und sucht die ersten Token.
**Ist das schlimm?** Nein, das ist normal und dauert meist nur wenige Minuten (höchstens 5; danach zeigt der Bot eine konkrete Meldung, falls etwas fehlt).
**Lösung:** Nichts tun. Die einzelnen Schritte stehen im Cockpit.
</details>

<details>
<summary><b>18. „30-Tage-Bericht fertig“ (TUL-501) / „Kein Passwort gesetzt“ (TUL-602)</b></summary>

**TUL-501:** Die Testphase ist vorbei, der Abschlussbericht liegt unter **Bericht** zum Herunterladen bereit. Nichts zu reparieren.
**TUL-602:** Es ist noch kein Dashboard-Passwort gesetzt. **Lösung:** `./tulipa password` ausführen.
</details>

<details>
<summary><b>19. „Unerwarteter Fehler“ (TUL-901)</b></summary>

**Ursache:** Ein Programmteil ist auf einen Fehler gelaufen. Der Bot läuft weiter; Kapital und Sperren sind nicht betroffen.
**Lösung:** Tritt es öfter auf: `./tulipa logs` und `./tulipa doctor`. Details stehen im ausklappbaren Bereich der Meldung.
</details>

<details>
<summary><b>20. Einstellungen: „Gespeicherte Einstellung ungültig“ (TUL-701) / „Ungültige Eingabe“ (TUL-705)</b></summary>

**TUL-701:** Ein gespeicherter Profilwert war kaputt (z. B. von Hand in der Datenbank geändert). Tulipa nutzt dafür den sicheren Standardwert und läuft weiter. **Lösung:** `./tulipa config show` zeigt die Werte; mit `./tulipa config` oder im Dashboard neu speichern.
**TUL-705:** Eine Eingabe ist keine Zahl oder liegt außerhalb der technischen Grenzen (z. B. 0 offene Positionen, mehr als 2 Nachkommastellen bei Euro). Es wurde nichts gespeichert. **Lösung:** Wert korrigieren – die Spanne steht neben dem Feld und in `./tulipa config show`.
</details>

<details>
<summary><b>21. „Startkapital nur mit neuem Testlauf änderbar“ (TUL-704) / „Neuer Testlauf gestartet“ (TUL-702)</b></summary>

**Warum?** Kontostand, Ergebnisse und Bericht rechnen alle vom Startkapital aus. Würde man es mitten im Lauf ändern, passten sie nicht mehr zusammen – Tulipa würde zu Recht einen Sicherheitsstopp auslösen. Deshalb gilt: **Startkapital ändern = neuer Testlauf.**
**Lösung:** `./tulipa newrun --capital 500` oder im Dashboard *Einstellungen → Neuen Testlauf starten*. Vorher wird automatisch eine Sicherung angelegt, der alte Lauf wird archiviert (TUL-702) und steht im Bericht. Alle anderen Regeln (Risiko, Ziel, Limits) kannst du jederzeit ohne neuen Lauf ändern.
</details>

<details>
<summary><b>22. „Neustart nötig“ (TUL-703)</b></summary>

**Ursache:** Eine Änderung wirkt erst nach einem Neustart (z. B. die Auswahl der Chains). Im Docker-Betrieb startet Tulipa sich selbst neu; diese Meldung erscheint nur, wenn das nicht möglich war.
**Lösung:** `./tulipa restart`.
</details>

---

## English

**Always first:**

```bash
cd ~/tulipa && ./tulipa doctor
```

The doctor checks Docker and the Compose version, the services, the running version, ports (80/443, or 8000 locally), the domain,
IPv4/IPv6, name resolution, every data source via HTTPS with response time, database, disk space, memory and clock
(and detects WSL2/macOS). Every item gets ✅, ⚠️ or ❌ – and for problems it says what to do.

The codes (`TUL-…`) are the same everywhere: in the logs, in the dashboard and here.

<details>
<summary><b>1. The page cannot be reached</b></summary>

**Cause:** the server is down, the services are stopped or a firewall blocks port 80/443.
**Solution:** run `./tulipa doctor`. If a service is not running: `./tulipa start`. Many providers have
their own "cloud firewall" in the customer area – open ports **80** and **443** (TCP) there.
**Local mode:** is Docker Desktop running? Is port 8000 used by another program? `./tulipa doctor` shows it.
</details>

<details>
<summary><b>2. Forgot the password</b></summary>

**Solution:** connect via SSH and run `./tulipa password`. All existing logins are ended.
</details>

<details>
<summary><b>3. "Too many attempts" at login (TUL-601)</b></summary>

**Cause:** 5 wrong passwords in 15 minutes – protection against attackers.
**Solution:** wait 15 minutes. Forgot the password? `./tulipa password`.
</details>

<details>
<summary><b>4. Domain set up, but no HTTPS</b></summary>

**Cause:** the A record does not (yet) point to the server, or port 80/443 is blocked. The certificate
can only be issued once the domain points to the server.
**Solution:** `./tulipa doctor` shows where the domain points. Fix the A record, wait a few minutes,
then `./tulipa restart`. Details: `./tulipa logs caddy`.
</details>

<details>
<summary><b>5. "Data source unreachable" (TUL-101)</b></summary>

**Cause:** a free data source (e.g. DexScreener) is not answering right now.
**Is it bad?** No. Without data the bot opens no new trades (TUL-304); open positions are still monitored.
**Solution:** usually fixes itself within minutes. If it persists: `./tulipa doctor` and check the server's internet connection.
</details>

<details>
<summary><b>6. "Rate limit reached" (TUL-102)</b></summary>

**Cause:** free data sources only allow a certain number of requests per minute.
**Solution:** nothing – the bot waits automatically. Optional: add a free CoinGecko demo key under
**Settings** (it says there where to get it).
</details>

<details>
<summary><b>7. "Market data is stale" (TUL-103) or "Conflicting data" (TUL-104)</b></summary>

**Cause:** prices are too old or two sources report very different prices.
**Solution:** nothing. The bot deliberately does not trade in such cases.
</details>

<details>
<summary><b>8. Emergency stop active (TUL-301) / safety stop (TUL-303)</b></summary>

**Cause:** the emergency stop was switched on – or the bot detected an inconsistency and stopped itself.
**Solution:** emergency stop: dashboard → **Safety** → "Release emergency stop" or `./tulipa killswitch off`.
Safety stop: first `./tulipa doctor`, then release it on the **Safety** page.
</details>

<details>
<summary><b>9. Daily loss limit reached (TUL-302)</b></summary>

**Cause:** today 1 % of the day's starting capital was lost.
**Solution:** nothing. At midnight (Berlin time) the block lifts automatically.
</details>

<details>
<summary><b>10. No trades for hours (TUL-201)</b></summary>

**Cause:** no token passed all checks, or costs would be too high. This is common with memecoins – and good.
**Solution:** the **Agents** page shows for each token why it was rejected. Check on **Safety** whether a lock is active.
</details>

<details>
<summary><b>11. "Exchange rate unavailable" (TUL-105) or "Fees unknown" (TUL-106)</b></summary>

**Cause:** the euro rate (ECB) or the current gas price could not be loaded.
**Solution:** nothing – the bot retries automatically and does not trade until then.
</details>

<details>
<summary><b>12. Disk almost full (TUL-401)</b></summary>

**Solution:** remove old Docker data with `docker system prune` (asks first). Old backups are in
`~/tulipa/data/app/backups` and can be deleted. Then `./tulipa doctor`.
</details>

<details>
<summary><b>13. Update failed</b></summary>

**Cause:** no internet connection, or files in the Tulipa folder were changed by hand.
**Solution:** `git status` shows changed files. `git checkout -- .` resets them (your data in `data/`
and the `.env` are untouched). Then run `./tulipa update` again.
**"The new version did not start healthy":** the update then rolls back **automatically** to the previous version –
program files and program image. Your data is kept; the backup from before the update is shown.
Please look at `./tulipa logs` and open an issue with the output of `./tulipa doctor`.
</details>

<details>
<summary><b>14. The bot restarted (TUL-402)</b></summary>

**Cause:** update, server reboot or crash. Capital, positions and locks were fully restored from the database.
**Solution:** nothing. If restarts happen often: `./tulipa logs`.
</details>

<details>
<summary><b>15. Database error (TUL-403) / backup failed (TUL-404)</b></summary>

**Solution:** `./tulipa doctor` (disk space!). If needed restore the last backup with `./tulipa restore`.
</details>

<details>
<summary><b>16. "Server internet connection disrupted" (TUL-107)</b></summary>

**Cause:** Several data sources are unreachable at the same time – almost always the internet connection of the server or your computer, not the sources.
**Is it bad?** No. Without data the bot opens no new trades; as soon as the connection is back it continues.
**Fix:** 1. Check that the computer has internet. 2. `./tulipa doctor` shows which sources are reachable. 3. With WSL2 or a VPN: reconnect or restart the computer.
</details>

<details>
<summary><b>17. "Warming up" (TUL-108, blue light)</b></summary>

**Cause:** The bot has just started: it loads the exchange rate, checks the data sources and looks for the first tokens.
**Is it bad?** No, this is normal and usually takes only a few minutes (at most 5; after that the bot shows a specific message if something is missing).
**Fix:** Nothing. The individual steps are shown in the cockpit.
</details>

<details>
<summary><b>18. "30-day report ready" (TUL-501) / "No password set" (TUL-602)</b></summary>

**TUL-501:** The test phase is over; the final report is ready to download under **Report**. Nothing to fix.
**TUL-602:** No dashboard password is set yet. **Fix:** run `./tulipa password`.
</details>

<details>
<summary><b>19. "Unexpected error" (TUL-901)</b></summary>

**Cause:** Part of the program ran into an error. The bot keeps running; capital and locks are not affected.
**Fix:** If it happens often: `./tulipa logs` and `./tulipa doctor`. Details are in the expandable part of the message.
</details>

<details>
<summary><b>20. Settings: "Stored setting invalid" (TUL-701) / "Invalid input" (TUL-705)</b></summary>

**TUL-701:** A stored profile value was broken (e.g. changed by hand in the database). Tulipa uses the safe default value and keeps running. **Fix:** `./tulipa config show` lists the values; save them again with `./tulipa config` or in the dashboard.
**TUL-705:** A value is not a number or lies outside the technical limits (e.g. 0 open positions, more than 2 decimal places for euros). Nothing was saved. **Fix:** correct the value – the range is shown next to the field and in `./tulipa config show`.
</details>

<details>
<summary><b>21. "Start capital needs a new test run" (TUL-704) / "New test run started" (TUL-702)</b></summary>

**Why?** Balance, results and report are all calculated from the start capital. Changing it in the middle of a run would make them disagree – and Tulipa would rightly trigger a safety stop. So: **changing the start capital = a new test run.**
**Fix:** `./tulipa newrun --capital 500` or in the dashboard *Settings → Start a new test run*. A backup is made automatically first, the old run is archived (TUL-702) and listed in the report. All other rules (risk, goal, limits) can be changed at any time without a new run.
</details>

<details>
<summary><b>22. "Restart needed" (TUL-703)</b></summary>

**Cause:** A change only takes effect after a restart (e.g. the selected chains). With Docker, Tulipa restarts itself; this message only appears if that was not possible.
**Fix:** `./tulipa restart`.
</details>
