"""Central error catalog: code -> plain-language text (DE/EN) -> solution.

The same codes appear in logs, in the dashboard (as "What happened? / Is it bad? /
What can I do?" cards) and in the README FAQ. Never show stack traces to the operator.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

Severity = Literal["info", "warning", "critical"]


@dataclass(frozen=True)
class Text:
    de: str
    en: str


@dataclass(frozen=True)
class CatalogEntry:
    code: str
    severity: Severity
    title: Text
    what: Text  # Was ist passiert?
    serious: Text  # Ist das schlimm?
    action: Text  # Was kann ich tun?

    def as_dict(self) -> dict[str, object]:
        return {
            "code": self.code,
            "severity": self.severity,
            "title": {"de": self.title.de, "en": self.title.en},
            "what": {"de": self.what.de, "en": self.what.en},
            "serious": {"de": self.serious.de, "en": self.serious.en},
            "action": {"de": self.action.de, "en": self.action.en},
        }


_ENTRIES: list[CatalogEntry] = [
    CatalogEntry(
        "TUL-101",
        "warning",
        Text("Datenquelle nicht erreichbar", "Data source unreachable"),
        Text(
            "Eine Datenquelle (z. B. DexScreener) hat nicht geantwortet.",
            "A data source (e.g. DexScreener) did not respond.",
        ),
        Text(
            "Nein. Solange Daten fehlen, eröffnet der Bot keine neuen Trades. Offene "
            "Positionen werden weiter überwacht, so gut es geht.",
            "No. While data is missing the bot opens no new trades. Open positions are "
            "still monitored as well as possible.",
        ),
        Text(
            "Meist erledigt sich das in wenigen Minuten von selbst. Bleibt es länger, "
            "führe ./tulipa doctor aus und prüfe die Internetverbindung des Servers.",
            "This usually fixes itself within minutes. If it persists, run ./tulipa doctor "
            "and check the server's internet connection.",
        ),
    ),
    CatalogEntry(
        "TUL-102",
        "info",
        Text("Abfrage-Limit erreicht", "Rate limit reached"),
        Text(
            "Eine kostenlose Datenquelle hat gemeldet, dass zu viele Anfragen kamen.",
            "A free data source reported too many requests.",
        ),
        Text(
            "Nein. Der Bot wartet automatisch und versucht es später erneut.",
            "No. The bot waits automatically and retries later.",
        ),
        Text(
            "Nichts tun. Optional kannst du unter Einstellungen einen kostenlosen "
            "CoinGecko-Demo-Key eintragen, dann sind die Limits höher.",
            "Nothing. Optionally add a free CoinGecko demo key under Settings for higher limits.",
        ),
    ),
    CatalogEntry(
        "TUL-103",
        "warning",
        Text("Veraltete Marktdaten", "Market data is stale"),
        Text(
            "Die letzten Kursdaten sind älter als erlaubt.",
            "The latest price data is older than allowed.",
        ),
        Text(
            "Nein. Mit alten Daten wird nie gehandelt, deshalb pausieren neue Trades.",
            "No. The bot never trades on old data, so new trades are paused.",
        ),
        Text(
            "Warten. Wenn es länger als 30 Minuten anhält: ./tulipa doctor.",
            "Wait. If it lasts more than 30 minutes: ./tulipa doctor.",
        ),
    ),
    CatalogEntry(
        "TUL-104",
        "warning",
        Text("Widersprüchliche Daten", "Conflicting data"),
        Text(
            "Zwei Datenquellen nennen für denselben Token sehr unterschiedliche Preise.",
            "Two data sources report very different prices for the same token.",
        ),
        Text(
            "Nein. Der Token wird zur Sicherheit nicht gehandelt.",
            "No. The token is not traded, to be safe.",
        ),
        Text(
            "Nichts tun. Das passiert bei sehr jungen Token öfter.",
            "Nothing. This happens often with very new tokens.",
        ),
    ),
    CatalogEntry(
        "TUL-105",
        "warning",
        Text("Wechselkurs nicht verfügbar", "Exchange rate unavailable"),
        Text(
            "Der Kurs US-Dollar → Euro (EZB-Daten) konnte nicht geladen werden.",
            "The US dollar → euro rate (ECB data) could not be loaded.",
        ),
        Text(
            "Nein. Ohne Wechselkurs eröffnet der Bot keine Trades.",
            "No. Without an exchange rate the bot opens no trades.",
        ),
        Text(
            "Meist nur kurz. Wenn es länger dauert: ./tulipa doctor.",
            "Usually brief. If it lasts longer: ./tulipa doctor.",
        ),
    ),
    CatalogEntry(
        "TUL-106",
        "warning",
        Text("Gebühren unklar", "Fees unknown"),
        Text(
            "Die aktuelle Netzwerkgebühr (Gaspreis) einer Chain ist nicht bekannt.",
            "The current network fee (gas price) of a chain is unknown.",
        ),
        Text(
            "Nein. Auf dieser Chain wird nicht gehandelt, bis die Gebühr bekannt ist.",
            "No. No trades on this chain until the fee is known.",
        ),
        Text(
            "Nichts tun, der Bot versucht es automatisch erneut.",
            "Nothing, the bot retries automatically.",
        ),
    ),
    CatalogEntry(
        "TUL-107",
        "warning",
        Text("Internetverbindung des Servers gestört", "Server internet connection disrupted"),
        Text(
            "Mehrere Datenquellen sind gleichzeitig nicht erreichbar. Das liegt fast immer "
            "an der Internetverbindung des Servers (oder deines Rechners), nicht an den "
            "Quellen selbst.",
            "Several data sources are unreachable at the same time. This is almost always "
            "the internet connection of the server (or your computer), not the sources.",
        ),
        Text(
            "Nein. Ohne Daten eröffnet der Bot keine neuen Trades. Sobald die Verbindung "
            "zurück ist, arbeitet er automatisch weiter.",
            "No. Without data the bot opens no new trades. As soon as the connection is "
            "back it continues automatically.",
        ),
        Text(
            "1. Prüfe, ob der Server/Rechner Internet hat (z. B. eine Webseite öffnen). "
            "2. Führe ./tulipa doctor aus – es zeigt, welche Quellen erreichbar sind. "
            "3. Bei WSL2 oder VPN: Verbindung neu aufbauen oder Rechner neu starten.",
            "1. Check that the server/computer has internet (e.g. open a website). "
            "2. Run ./tulipa doctor – it shows which sources are reachable. "
            "3. With WSL2 or a VPN: reconnect or restart the computer.",
        ),
    ),
    CatalogEntry(
        "TUL-108",
        "info",
        Text("Aufwärmphase", "Warming up"),
        Text(
            "Der Bot ist gerade gestartet. Er lädt den Wechselkurs, prüft die Datenquellen "
            "und sucht die ersten Token.",
            "The bot has just started. It loads the exchange rate, checks the data sources "
            "and looks for the first tokens.",
        ),
        Text(
            "Nein, das ist normal und dauert meist nur wenige Minuten.",
            "No, this is normal and usually takes only a few minutes.",
        ),
        Text(
            "Nichts tun. Die Schritte siehst du im Cockpit. Hängt es länger als 5 Minuten, "
            "zeigt der Bot eine konkrete Meldung.",
            "Nothing. You can see the steps in the cockpit. If it takes longer than 5 "
            "minutes, the bot shows a specific message.",
        ),
    ),
    CatalogEntry(
        "TUL-201",
        "info",
        Text("Keine passenden Token gefunden", "No suitable tokens found"),
        Text(
            "Der Bot hat gesucht, aber kein Token hat alle Sicherheits- und "
            "Qualitätsprüfungen bestanden.",
            "The bot searched, but no token passed all safety and quality checks.",
        ),
        Text(
            "Nein, das ist normal und sogar gut: Die meisten neuen Memecoins sind riskant.",
            "No, this is normal and even good: most new memecoins are risky.",
        ),
        Text(
            "Nichts tun. Auf der Seite Agenten siehst du, warum Token abgelehnt wurden.",
            "Nothing. The Agents page shows why tokens were rejected.",
        ),
    ),
    CatalogEntry(
        "TUL-301",
        "critical",
        Text("Not-Aus aktiv", "Emergency stop active"),
        Text(
            "Der Not-Aus wurde von Hand eingeschaltet. Es werden keine neuen Trades eröffnet.",
            "The emergency stop was switched on manually. No new trades are opened.",
        ),
        Text(
            "Nein, das ist eine Schutzfunktion. Offene Positionen werden weiter überwacht.",
            "No, this is a safety feature. Open positions are still monitored.",
        ),
        Text(
            "Wenn du wieder handeln willst: Seite Sicherheit → Not-Aus aufheben "
            "(mit Bestätigung) oder ./tulipa killswitch off.",
            "To trade again: Safety page → release emergency stop (with confirmation) "
            "or ./tulipa killswitch off.",
        ),
    ),
    CatalogEntry(
        "TUL-302",
        "warning",
        Text("Tagesverlustgrenze erreicht", "Daily loss limit reached"),
        Text(
            "Heute wurde 1 % des Tagesstartkapitals verloren. Neue Trades sind gestoppt.",
            "Today 1 % of the day's starting capital was lost. New trades are stopped.",
        ),
        Text(
            "Nein, so ist es gewollt. Die Sperre hebt sich um Mitternacht (Berliner Zeit) "
            "automatisch auf.",
            "No, this is intended. The block lifts automatically at midnight (Berlin time).",
        ),
        Text(
            "Nichts tun. Hinweis: Die 1 % sind eine Stopp-Schwelle, keine Garantie – durch "
            "Slippage und Kurslücken kann der Verlust etwas größer sein.",
            "Nothing. Note: 1 % is a stop threshold, not a guarantee – slippage and price "
            "gaps can make the loss slightly larger.",
        ),
    ),
    CatalogEntry(
        "TUL-303",
        "critical",
        Text("Automatischer Sicherheitsstopp", "Automatic safety stop"),
        Text(
            "Der Bot hat eine Unstimmigkeit oder einen Systemfehler erkannt und den Handel "
            "angehalten.",
            "The bot detected an inconsistency or system error and halted trading.",
        ),
        Text(
            "Dein (virtuelles) Geld ist sicher. Es wird nur nichts Neues gehandelt.",
            "Your (virtual) money is safe. Nothing new is traded.",
        ),
        Text(
            "Führe ./tulipa doctor aus. Danach kannst du den Stopp auf der Seite "
            "Sicherheit aufheben.",
            "Run ./tulipa doctor. Then release the stop on the Safety page.",
        ),
    ),
    CatalogEntry(
        "TUL-304",
        "info",
        Text("Datenausfall – Handel pausiert", "Data outage – trading paused"),
        Text(
            "Wichtige Datenquellen fehlen. Neue Trades sind pausiert.",
            "Important data sources are missing. New trades are paused.",
        ),
        Text(
            "Nein. Die Pause endet automatisch, sobald die Daten wieder da sind.",
            "No. The pause ends automatically when data is back.",
        ),
        Text(
            "Nichts tun. Hält es Stunden an: ./tulipa doctor.",
            "Nothing. If it lasts for hours: ./tulipa doctor.",
        ),
    ),
    CatalogEntry(
        "TUL-401",
        "warning",
        Text("Festplatte fast voll", "Disk almost full"),
        Text(
            "Auf dem Server ist nur noch wenig Speicherplatz frei.",
            "There is little free disk space left on the server.",
        ),
        Text(
            "Bald ja: Bei voller Festplatte kann die Datenbank nicht mehr schreiben.",
            "Soon yes: with a full disk the database can no longer write.",
        ),
        Text(
            "Alte Docker-Daten löschen: docker system prune (fragt nach). Alte Backups "
            "in data/backups löschen. Danach ./tulipa doctor.",
            "Remove old Docker data: docker system prune (asks first). Delete old backups "
            "in data/backups. Then ./tulipa doctor.",
        ),
    ),
    CatalogEntry(
        "TUL-402",
        "info",
        Text("Neustart erkannt", "Restart detected"),
        Text(
            "Der Bot wurde neu gestartet (z. B. nach Update, Server-Neustart oder Absturz). "
            "Kapital, Positionen und Sperren wurden aus der Datenbank wiederhergestellt.",
            "The bot restarted (e.g. after an update, server reboot or crash). Capital, "
            "positions and locks were restored from the database.",
        ),
        Text("Nein.", "No."),
        Text(
            "Nichts tun. Bei häufigen Neustarts: ./tulipa logs ansehen.",
            "Nothing. If restarts happen often: check ./tulipa logs.",
        ),
    ),
    CatalogEntry(
        "TUL-403",
        "critical",
        Text("Datenbankfehler", "Database error"),
        Text(
            "Die Datenbank konnte nicht gelesen oder geschrieben werden.",
            "The database could not be read or written.",
        ),
        Text(
            "Ja, der Handel ist gestoppt, bis das behoben ist.",
            "Yes, trading is stopped until this is fixed.",
        ),
        Text(
            "./tulipa doctor ausführen. Notfalls letzte Sicherung mit ./tulipa restore einspielen.",
            "Run ./tulipa doctor. If needed restore the last backup with ./tulipa restore.",
        ),
    ),
    CatalogEntry(
        "TUL-404",
        "warning",
        Text("Sicherung fehlgeschlagen", "Backup failed"),
        Text(
            "Die automatische tägliche Datenbank-Sicherung hat nicht geklappt.",
            "The automatic daily database backup failed.",
        ),
        Text(
            "Nicht sofort, aber ohne Sicherung gehen bei einem Defekt Daten verloren.",
            "Not immediately, but without backups data can be lost on failure.",
        ),
        Text(
            "Speicherplatz prüfen (./tulipa doctor) und ./tulipa backup von Hand ausführen.",
            "Check disk space (./tulipa doctor) and run ./tulipa backup manually.",
        ),
    ),
    CatalogEntry(
        "TUL-501",
        "info",
        Text("30-Tage-Bericht fertig", "30-day report ready"),
        Text(
            "Die Testphase ist vorbei. Der Abschlussbericht wurde erstellt.",
            "The test phase is over. The final report was created.",
        ),
        Text(
            "Nein. Der Bot läuft ganz normal im Paper-Modus weiter.",
            "No. The bot keeps running in paper mode as usual.",
        ),
        Text(
            "Seite Bericht öffnen oder den Bericht herunterladen.",
            "Open the Report page or download the report.",
        ),
    ),
    CatalogEntry(
        "TUL-601",
        "warning",
        Text("Anmeldung gesperrt", "Login locked"),
        Text(
            "Zu viele falsche Passwörter in kurzer Zeit.",
            "Too many wrong passwords in a short time.",
        ),
        Text("Nein, das ist ein Schutz vor Angreifern.", "No, this protects against attackers."),
        Text(
            "15 Minuten warten. Passwort vergessen? ./tulipa password",
            "Wait 15 minutes. Forgot the password? ./tulipa password",
        ),
    ),
    CatalogEntry(
        "TUL-602",
        "critical",
        Text("Kein Passwort gesetzt", "No password set"),
        Text(
            "Für das Dashboard wurde noch kein Passwort festgelegt.",
            "No dashboard password has been set yet.",
        ),
        Text(
            "Das Dashboard bleibt gesperrt, bis ein Passwort gesetzt ist.",
            "The dashboard stays locked until a password is set.",
        ),
        Text("Auf dem Server ausführen: ./tulipa password", "Run on the server: ./tulipa password"),
    ),
    CatalogEntry(
        "TUL-701",
        "warning",
        Text("Gespeicherte Einstellung ungültig", "Stored setting invalid"),
        Text(
            "Ein gespeicherter Wert im Profil war ungültig (z. B. von Hand in der Datenbank "
            "geändert). Tulipa nutzt dafür den Standardwert.",
            "A stored profile value was invalid (e.g. changed by hand in the database). "
            "Tulipa uses the default value instead.",
        ),
        Text(
            "Nein. Der Bot läuft mit dem sicheren Standardwert weiter.",
            "No. The bot keeps running with the safe default value.",
        ),
        Text(
            "./tulipa config show zeigt die Werte; mit ./tulipa config oder im Dashboard unter "
            "Einstellungen neu speichern.",
            "./tulipa config show lists the values; save them again with ./tulipa config or "
            "in the dashboard under Settings.",
        ),
    ),
    CatalogEntry(
        "TUL-702",
        "info",
        Text("Neuer Testlauf gestartet", "New test run started"),
        Text(
            "Ein neuer Testlauf hat begonnen. Der alte Lauf wurde archiviert und vorher gesichert.",
            "A new test run has started. The previous run was archived and backed up first.",
        ),
        Text(
            "Nein, das hast du so angefordert.",
            "No, you asked for this.",
        ),
        Text(
            "Nichts. Frühere Läufe stehen im Bericht; die Sicherung liegt im Ordner backups.",
            "Nothing. Earlier runs are listed in the report; the backup is in the backups folder.",
        ),
    ),
    CatalogEntry(
        "TUL-703",
        "info",
        Text("Neustart nötig", "Restart needed"),
        Text(
            "Eine Änderung (z. B. die Auswahl der Chains) wirkt erst nach einem Neustart.",
            "A change (e.g. the selected chains) only takes effect after a restart.",
        ),
        Text(
            "Nein. Bis zum Neustart arbeitet der Bot mit den bisherigen Werten.",
            "No. Until the restart the bot keeps the previous values.",
        ),
        Text("Auf dem Server ausführen: ./tulipa restart", "Run on the server: ./tulipa restart"),
    ),
    CatalogEntry(
        "TUL-704",
        "info",
        Text(
            "Startkapital nur mit neuem Testlauf änderbar",
            "Start capital needs a new test run",
        ),
        Text(
            "Das Startkapital gehört zum laufenden Testlauf. Es lässt sich nicht nebenbei "
            "ändern, sonst passen Kontostand und Ergebnisse nicht mehr zusammen.",
            "The start capital belongs to the running test run. It cannot be changed on the "
            "side, otherwise balance and results would no longer match.",
        ),
        Text(
            "Nein. Es wurde nichts geändert.",
            "No. Nothing was changed.",
        ),
        Text(
            "Neuen Testlauf starten: ./tulipa newrun oder Einstellungen → „Neuen Testlauf "
            "starten“. Der alte Lauf wird vorher gesichert und archiviert.",
            "Start a new test run: ./tulipa newrun or Settings → “Start a new test run”. The "
            "old run is backed up and archived first.",
        ),
    ),
    CatalogEntry(
        "TUL-705",
        "info",
        Text("Ungültige Eingabe", "Invalid input"),
        Text(
            "Ein eingegebener Wert ist keine gültige Zahl oder liegt außerhalb der "
            "technischen Grenzen (z. B. 0 offene Positionen).",
            "A value is not a valid number or lies outside the technical limits (e.g. 0 open "
            "positions).",
        ),
        Text("Nein. Es wurde nichts gespeichert.", "No. Nothing was saved."),
        Text(
            "Wert korrigieren. Die erlaubte Spanne steht neben dem Feld bzw. in "
            "./tulipa config show.",
            "Correct the value. The allowed range is shown next to the field or in "
            "./tulipa config show.",
        ),
    ),
    CatalogEntry(
        "TUL-901",
        "warning",
        Text("Unerwarteter Fehler", "Unexpected error"),
        Text(
            "In einem Programmteil ist ein unerwarteter Fehler aufgetreten.",
            "An unexpected error occurred in part of the program.",
        ),
        Text(
            "Meist nicht. Der Bot macht automatisch weiter; neue Trades pausieren kurz.",
            "Usually not. The bot continues automatically; new trades pause briefly.",
        ),
        Text(
            "Wenn es öfter passiert: ./tulipa logs und ./tulipa doctor. Details stehen im "
            "ausklappbaren Bereich.",
            "If it happens often: ./tulipa logs and ./tulipa doctor. Details are in the "
            "expandable section.",
        ),
    ),
]

CATALOG: dict[str, CatalogEntry] = {e.code: e for e in _ENTRIES}

# Readable aliases used in code.
DATA_SOURCE_DOWN = "TUL-101"
RATE_LIMITED = "TUL-102"
DATA_STALE = "TUL-103"
DATA_CONFLICT = "TUL-104"
FX_UNAVAILABLE = "TUL-105"
FEES_UNKNOWN = "TUL-106"
NETWORK_DOWN = "TUL-107"
WARMING_UP = "TUL-108"
NO_CANDIDATES = "TUL-201"
KILL_SWITCH_MANUAL = "TUL-301"
DAILY_LIMIT = "TUL-302"
SYSTEM_HALT = "TUL-303"
DATA_OUTAGE_PAUSE = "TUL-304"
DISK_LOW = "TUL-401"
RESTART_RECOVERED = "TUL-402"
DB_ERROR = "TUL-403"
BACKUP_FAILED = "TUL-404"
REPORT_READY = "TUL-501"
LOGIN_LOCKED = "TUL-601"
NO_PASSWORD = "TUL-602"
PROFILE_INVALID_STORED = "TUL-701"
NEW_RUN_STARTED = "TUL-702"
RESTART_NEEDED = "TUL-703"
CAPITAL_NEEDS_NEW_RUN = "TUL-704"
INVALID_INPUT = "TUL-705"
INTERNAL_ERROR = "TUL-901"


def entry(code: str) -> CatalogEntry:
    return CATALOG.get(code, CATALOG[INTERNAL_ERROR])
