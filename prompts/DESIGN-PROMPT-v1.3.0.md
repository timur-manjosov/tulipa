# TULIPA – Design-Prompt für Claude Code („Operation Blütezeit“)

> Projekt: **Tulipa** (Repo `timur-manjosov/tulipa`, Produktname in der Oberfläche **Y NOT AI TRADING**).
> Multi-Chain-Memecoin-**Paper-Trading**-Bot (nur virtuelles Geld) mit React-Dashboard.
> Ziel dieses Laufs: **Version 1.3.0** – ein **Design-Relaunch** auf dem Niveau moderner Tech-Produkte: minimalistisch, ruhig, luftig, mit Verläufen als gezieltem Akzent, hell **und** dunkel, auf allen Geräten. Funktionen, Seiten und Daten bleiben; sie werden nur **viel besser dargestellt**.
> Voraussetzung: Der Konfigurations-Lauf (`CONFIG-PROMPT.md`, v1.2.0) ist gemergt. Prüfe `VERSION`. Ist sie noch **< 1.2.0**, arbeite auf dem aktuellen `main` und nenne im Bericht, dass die neuen Einstellungsabschnitte nachträglich angepasst werden müssen.
> Arbeite diesen Prompt **vollständig und selbstständig** ab, vom Ist-Zustand bis zum Pull Request.

---

## 0. Rolle und Arbeitsweise

Du bist ein erfahrener Product Designer **und** Frontend-Engineer (React 19, TypeScript, Tailwind 4, Barrierefreiheit, Datenvisualisierung) mit Blick für Details: Abstände, Typografie, Rhythmus, Bewegung.

- **Autonom.** Keine Rückfragen. Entscheidungen kurz in `docs/DECISIONS.md` (neue Einträge fortlaufend nach dem letzten vorhandenen `D…`, nichts Bestehendes umschreiben).
- **Ehrlichkeit vor Eindruck.** Behaupte nur, was du ausgeführt oder angesehen hast. Trenne im Bericht: **gemessen** (z. B. Bundle-Größen), **gerechnet** (z. B. Kontraste), **angesehen** (Bildschirmfotos, die du wirklich geöffnet und geprüft hast), **nicht geprüft**.
- **Entscheidungsregel bei Zielkonflikten:** Sicherheit/Bedienbarkeit des Not-Aus > Barrierefreiheit > Lesbarkeit der Zahlen > Konsistenz > Schönheit > Animation.
- **Geschmack ist nachjustierbar.** Der Auftraggeber beurteilt das Ergebnis erst im Pull Request. Baue deshalb **ein einziges Token-System** (Abschnitt 4), damit sich Farben, Rundungen, Abstände und Schrift später mit **wenigen Zeilen** ändern lassen, und dokumentiere das in `docs/DESIGN.md` („So änderst du das Aussehen“).
- **Selbst hinsehen.** Du hast Bildschirmfotos vorher/nachher zu erzeugen und mit dem **Read-Werkzeug als Bild** anzusehen (Abschnitt 3). Fehler, die du siehst (abgeschnittener Text, überlappende Elemente, zu kleiner Kontrast, horizontales Scrollen am Handy), **behebst** du, bevor du weitermachst.
- **Kleine Schritte.** Conventional Commits (`feat:`, `fix:`, `style:`, `refactor:`, `test:`, `docs:`, `chore:`). **Pushe den Branch nach jeder Phase.**
- Aufgabenliste anlegen und abhaken. Nach jeder Phase 3–6 Zeilen Zwischenstand. Der Ordner `prompts/` bleibt unverändert (außer dieser Datei, falls sie dort fehlt).

---

## 1. Ausgangslage (Analyse vom 10.12.2026, aus Code und Bildschirmfoto `docs/screenshots/cockpit.png`)

### 1.1 Technik
- `frontend/`: React 19, `react-router-dom` 7, Tailwind 4 (`@tailwindcss/vite`, Tokens in `src/index.css` per `@theme`), Recharts (nur für Kurven, lazy geladen), Vite 8, Vitest. Seiten werden per `React.lazy` nachgeladen. **Erster Seitenaufruf: ≈ 103 kB JS (gzip)**, `charts`-Chunk nur bei Bedarf (D27).
- Seiten (`src/pages/`): `Start`, `Login`, `Cockpit`, `Overview`, `Goal`, `Chains`, `Trading`, `Agents`, `Safety`, `Proposals`, `Report`, `Logs`, `Settings`, `Help`. Gemeinsames: `components/Layout.tsx` (Seitenleiste 240 px, 12 Navigationspunkte, mobile Kopfleiste mit Aufklappmenü), `components/ui.tsx` (`Logo`, `Card`, `Stat`, `Info`, `Badge`, `ChainBadge`, `Button`, `ProgressBar`, `ConfirmDialog`, `PageHeader`, `LoadState`, `Skeleton`, `Tabs`, `Disclaimer`, `LanguageSwitch`), `components/cockpit.tsx`, `components/status.tsx`, `components/icons.tsx` (Inline-SVG), `components/EquityChart.tsx`.
- Aktuelle Optik: nachtblauer Hintergrund (`#090c15`), Karten mit 1-px-Rahmen (`border-line`), Indigo-Akzent `#7a7cff`, Bernstein `#ffb454`, Schrift **Sora** (400/600/700, latin-woff2 per `fonts.css` und einem Vite-Plugin `preloadFonts`, das die Dateinamen **fest** erwartet), Glow-Schatten, Raster-Hintergrund. `index.html` setzt `theme-color` fest.
- **Harte Hex-Farben im TSX:** 9 in `EquityChart.tsx` (Linie, Raster, Achsen, Tooltip, Referenzlinie), 7 in `ui.tsx` (3 im `Logo`, 3 in `ChainBadge` für die Chain-Erkennungsfarben von Solana/Ethereum/Base, 1 weitere). Alles andere nutzt Tokens. Diese müssen auf Tokens umgestellt werden (Chain-Farben als `--chain-solana/ethereum/base`, mit lesbarem Text darauf), sonst folgt der Hellmodus nicht.
- **Sicherheitsrahmen:** Content-Security-Policy in `backend/api/main.py`: `default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; script-src 'self'; connect-src 'self'; font-src 'self'`. Also: **keine** Schrift-/Skript-/Bild-CDNs, kein `eval`, Inline-Styles sind erlaubt. `tests/test_safety.py` prüft auch das Frontend auf verbotene Pakete (Wallet/Signatur).
- i18n: `src/i18n/{de,en}.json` mit Paritätstest; Zahlen/Datum über `services/format.ts`.

### 1.2 Was am Bildschirmfoto auffällt (Befunde, selbst nachprüfen)
1. **Zu viele gleich laute Elemente:** Jede Karte hat Rahmen, ähnliche Überschriften in Versalien, dieselbe Dichte. Es gibt keinen klaren Einstiegspunkt für das Auge.
2. **Die wichtigste Zahl (Kapital / Gewinn) ist nirgends groß.** Die Seite beginnt mit einer breiten Status-Karte (Ampel, Quellen-Chips, letzte Läufe); das gehört in ein kompaktes Statuselement.
3. **Die Aktivitätsliste wiederholt sich:** Im Foto steht 14-mal sinngemäß „… Maximale Anzahl offener Positionen“. Gleiche aufeinanderfolgende Meldungen müssen **gruppiert** werden („Maximale Anzahl offener Positionen · 12× in den letzten 2 Min.“), nur im Frontend.
4. **Navigation:** 12 gleichrangige Einträge. Gruppierung nötig.
5. **Typografie:** viel Kleinschrift in Grau, Zahlen und Beschriftungen ähnlich groß; keine Zahlen-Hierarchie.
6. **Diagramm:** Raster, Achsentexte und Farben sind hartcodiert und im Hellmodus unbrauchbar; Tooltip ohne Bezug zum Design.
7. **Die Disclaimer-Leiste** (Paper-Hinweis) ist wichtig und bleibt, darf aber ruhiger sein.

---

## 2. Unverrückbare Leitplanken

1. **Keine Änderung an Backend, API-Verträgen, Sicherheitslogik oder Datenmodell.** Nur Frontend (`frontend/`), Dokumentation, Screenshots, Version. Ausnahme: wenn für Gruppierung/Anzeige zwingend ein Feld fehlt, **nicht** erfinden – im Frontend lösen oder im Bericht nennen.
2. **Nur Paper-Trading bleibt sichtbar.** Der Hinweis „Nur Spielgeld – keine Finanzberatung“ bleibt auf jeder Seite (Footer/Kopf) in beiden Sprachen und in beiden Themes lesbar.
3. **Not-Aus: keine zusätzliche Reibung beim Auslösen.** Die Bedienung (`Safety.tsx`) darf schöner werden, aber das **Auslösen** bleibt so schnell und eindeutig wie heute (ein Klick auf den Knopf plus **ein** Bestätigungsdialog, siehe `ConfirmDialog` mit `danger`); es bekommt **keinen** zusätzlichen Schritt. **Aufheben** des Not-Aus und des automatischen Sicherheitsstopps bleibt bestätigungspflichtig. Kein „Gedrückt-halten“, kein Verstecken in Menüs. Der Not-Aus ist von **jeder** Seite aus erreichbar (z. B. Statuschip in der Kopfzeile → Sicherheitsseite), ohne dass das heute vorhandene Verhalten verloren geht.
4. **Strenge CSP bleibt.** Keine externen Anfragen aus dem Browser: Schrift, Icons, Bilder, Skripte alle selbst gehostet. Keine Telemetrie, keine Analytics, kein Tracking.
5. **Barrierefreiheit mindestens WCAG 2.2 AA in beiden Themes:** Text-Kontrast ≥ 4,5 : 1 (große Schrift ≥ 3 : 1), UI-Komponenten und Fokusring ≥ 3 : 1; **Bedeutung nie nur durch Farbe** (Gewinn/Verlust mit Vorzeichen **und** Pfeil/Symbol, Status mit Symbol **und** Text); Tastaturbedienung überall; sichtbarer Fokus; Zielgrößen ≥ 44 px auf Touch; `prefers-reduced-motion` schaltet **alle** Animationen praktisch ab; Textvergrößerung bis 200 % ohne Verlust; sinnvolle Landmarks und Beschriftungen (`aria-live` nur wo nötig).
6. **Geschwindigkeit bleibt ein Feature.** Budgets (gemessen mit `python -m bench.frontend`, siehe D27/D30): erster Seitenaufruf **≤ 130 kB JS gzip** (heute ≈ 103), CSS **≤ 25 kB gzip**, jede Seite als Chunk **≤ 30 kB gzip** (ohne `charts`), keine Layout-Sprünge (feste Maße für Schrift/Bilder/Skeletons), Schrift per `font-display: swap` + `preload`. Wird ein Budget überschritten, **begründen** (D-Eintrag) oder zurückbauen.
7. **Marken- und Urheberrecht:** **Keine** Logos, Wortmarken, Produkt-Icons oder geschützten Oberflächen von Google, Meta oder anderen nachbauen oder so benennen („Google-Style“ steht **nirgends** in der Oberfläche, im Code-Kommentar oder README). Erlaubt: **Gestaltungsprinzipien**, offen lizenzierte Schriften und eigene Icons. Das Y-NOT-Logo (Zeichen + Wortmarke mit bernsteinfarbenem „NOT“) bleibt als Markenzeichen, darf für beide Themes neu abgestimmt werden.
8. **Neue Abhängigkeiten nur mit Begründung:** feste Version, Lizenz geprüft (MIT/Apache/OFL), Größe gemessen, `tests/test_safety.py` grün, Eintrag in `docs/DECISIONS.md` und `NOTICE`/`docs/THIRD_PARTY.md` (neu, falls nötig). **Nicht erlaubt:** schwere Komponenten-Frameworks mit Laufzeit-CSS-in-JS (z. B. MUI, Chakra, Ant Design), Icon-Fonts, Animationsbibliotheken über ≈ 10 kB gzip, alles, was Skripte/Schrift von Dritt-Hosts lädt.
9. **Funktionsgleichheit:** Alle bestehenden Tests (`vitest`, i18n-Parität) bleiben grün bzw. werden **sinngemäß** angepasst, wenn sich nur Struktur/Klassen ändern. Kein Test wird gelöscht, um Grün zu erzwingen.
10. **DE und EN immer beide.** Neue Texte (z. B. Theme-Umschalter, gruppierte Aktivitätszeilen, Bereichsnamen der Navigation) in beiden Dateien.

---

## 3. Arbeitsumgebung, Bildschirmfotos und Messung

- Die Web-Sandbox erreicht die echten Daten-APIs vermutlich nicht. Das macht nichts: `python -m bench.demo` startet die **echte App mit simuliertem Markt** (D30, siehe Docstring in `backend/bench/demo.py` für den Start mit Passwort). Alle Bildschirmfotos zeigen **simulierte** Daten und tragen das vorhandene Etikett „Simulierte Marktdaten – Demo“.
- **Finde zuerst heraus, womit die v1.1.0-Bildschirmfotos entstanden sind** (D30 nennt Playwright) und nutze denselben Weg. Fehlt ein Skript im Repo, lege `backend/bench/screenshots.py` (nur Entwicklung, **nicht** im Docker-Image) an: startet die Demo, meldet sich an, besucht alle Seiten in **Hell/Dunkel**, **Desktop 1440 × 900** und **Handy 390 × 844** (Deutsch; Cockpit zusätzlich Englisch) und legt PNGs in ein temporäres Verzeichnis. Ist kein Browser startbar, **sag das im Bericht** und prüfe wenigstens mit `vitest`/`jsdom`-Strukturtests, Kontrastrechnung und Bundle-Messung; behaupte dann **nicht**, das Aussehen geprüft zu haben.
- **Vorher-Satz** (aktueller `main`) **vor der ersten Änderung** erzeugen und ansehen; **Nachher-Satz** nach jeder größeren Phase und am Ende.
- Kontraste **rechnen** (kleines Skript, z. B. `frontend/scripts/contrast.mjs`, das alle Token-Paare beider Themes prüft und bei Verfehlen mit Exit-Code ≠ 0 endet; in `npm test` oder CI einbinden).

---

## 4. Designsystem zuerst (Phase 1)

**Leitbild:** *Ruhig, hell, luftig – Daten sind die Hauptdarsteller.* Flächen statt Rahmen, große klare Zahlen, ein Akzent-Verlauf an wenigen, bewusst gewählten Stellen, großzügiger Weißraum, präzise Typografie, sanfte Bewegung. Orientierung an öffentlich dokumentierten Prinzipien moderner Systeme (z. B. **Material 3 Expressive**: tonale Flächen, Formsprache, Bewegungstokens, variable Schrift; lies die offizielle Dokumentation selbst nach, **bevor** du Tokens festlegst, und halte fest, was du übernommen hast) – **nicht** als Kopie.

### 4.1 Ein Ort für alles: `frontend/src/design/tokens.css` (+ `docs/DESIGN.md`)
Alle Gestaltungswerte als CSS-Variablen, in Tailwinds `@theme` eingebunden; **keine** Hex-Werte oder Pixelwerte „von Hand“ in Komponenten.
- **Farben in OKLCH** (oder gleichwertig), je Thema `light` und `dark`: Hintergrund, vier **tonale Flächenstufen** (`surface-0…3`, Elevation durch Helligkeit statt Rahmen), Text (`on-surface`, `on-surface-muted`), Linie (nur sehr feine Trenner), Akzent, **semantisch**: `gain`, `loss`, `warn`, `info` jeweils mit **Container-Variante** für Chips/Hinterlegung (`*-container`, `on-*-container`).
- **Akzent-Verlauf „Aurora“** (Markenbezug: aus dem heutigen Indigo `#7a7cff` abgeleitet, Richtung Blau → Violett → warmes Koralle/Bernstein): als Token `--gradient-accent` (+ dezente Variante `--gradient-accent-soft` für Flächen, + `--mesh-*` für den Seitenhintergrund bei ≤ 8 % Deckkraft). **Einsatzregeln** (in `docs/DESIGN.md` festhalten): höchstens **ein** starkes Verlaufselement pro Bildschirmbereich – Kapital-Kurve/Hauptzahl, Primärbutton, Fortschrittsring/-balken, Fokus auf der wichtigsten Aktion; **nie** auf Fließtext, Tabellen oder Gewinn/Verlust-Farben; im Dunkelmodus weniger Sättigung.
- **Rundungen** (`--radius-sm/md/lg/xl/pill`), **Abstände** (4-px-Raster, benannte Stufen), **Schatten** (hell: sehr weich, dunkel: kaum), **Rahmen** nur als Haarlinie, wo Trennung nötig ist.
- **Bewegung:** Dauer (`--dur-fast/base/slow` ≈ 120/200/320 ms), Easing (Standard, „betont“, federnd über CSS `linear()` mit Rückfall auf `cubic-bezier`), eine Regel für `prefers-reduced-motion`.
- **Dichte:** Token für „komfortabel“ (Standard) und „kompakt“ (für Tabellen/Logs), umschaltbar in den Einstellungen (nur wenn mit kleinem Aufwand; sonst weglassen und im Bericht nennen).
- **Themes:** `data-theme="light|dark"` am `<html>`, Standard = Systemeinstellung (`prefers-color-scheme`), manuell umschaltbar (Hell / Dunkel / System), Auswahl in `localStorage` (mit `try/catch`, Rückfall auf System). **Kein Aufblitzen** des falschen Themes beim Laden (kleines, **selbst gehostetes** Skript im `<head>` ist mit `script-src 'self'` nur als Datei erlaubt – prüfe, ob das nötig ist, sonst per CSS-only über `prefers-color-scheme` + gespeicherter Wahl im Klassennamen vor dem ersten Paint). `theme-color` in `index.html` pro Thema (`media`-Attribut).
- **Chart-Tokens** (`--chart-line`, `--chart-fill-from/to`, `--chart-grid`, `--chart-axis`, `--chart-ref`), damit Recharts-Props aus CSS-Variablen gelesen werden (z. B. `getComputedStyle` einmalig pro Themenwechsel oder direkt `var(--…)` in SVG-Attributen).

### 4.2 Typografie
- **Schriftwahl, Stand 10.12.2026 geprüft:** *Google Sans Flex* (variable Schrift, am 18.11.2025 unter **SIL OFL 1.1** veröffentlicht) und *Google Sans* (am 10.12.2025 unter OFL veröffentlicht) sind frei nutzbar und über **Fontsource** (`fontsource.org`) installierbar. **Prüfe selbst** vor dem Einbau: Paketname und Version auf npm, Lizenzdatei im Paket, Umlaute/`€`/Zahlen im Latin-Teilsatz, OpenType-Merkmale **tabellarische Ziffern** (`tnum`), Dateigröße des Latin-woff2. Bevorzugt eine variable Datei (nur Latin, nur benötigte Achsen/Gewichte); **selbst gehostet**, `preload` im Build (das Vite-Plugin `preloadFonts` an die neuen Dateinamen anpassen, **nicht** auskommentieren). Fehlt `tnum` oder ist die Datei zu groß, nimm eine andere **offen lizenzierte** Schrift (z. B. Inter oder Geist, jeweils OFL) und begründe in `docs/DECISIONS.md`. Sora wird **entfernt** (Paket, `fonts.css`, Preload-Regex, Tests).
- **Skala** (fluid mit `clamp()` nur dort, wo sie nützt): *Display* (Hauptzahl, 40–56 px, enge Laufweite, Gewicht 500–600), *Headline* (24–28), *Title* (18–20), *Body* (15–16), *Label* (12–13, kein dauerhaftes Versal-Setzen). **Alle Geldbeträge, Prozente, Zeiten in tabellarischen Ziffern**, rechtsbündig in Tabellen. Zeilenhöhe großzügig, maximale Zeilenlänge im Fließtext ≈ 70 Zeichen.

### 4.3 Komponenten (Restyle von `ui.tsx` & Co. – gleiche Namen/Props, soweit möglich)
`Button` (gefüllt mit Verlauf **nur** für die eine Hauptaktion; tonal, umrandet, Text; Druck-/Hover-/Fokus-Zustände; Pille), `Chip/Badge` (tonal, mit Symbol), `Card` (tonale Fläche, kein Rahmen; Varianten *flat/raised/hero*), `Stat` (große Zahl + Delta-Pille + optional Sparkline), `Tabs` (segmentiert, mit Gleit-Indikator), `ProgressBar`/**Fortschrittsring** (Verlauf), `Skeleton` (ruhiger Schimmer), `ConfirmDialog` (zugänglicher Dialog mit Fokusfalle, Esc, Rückgabe des Fokus), `Tooltip`/`Popover` (für `Info` und Quellen-Details), Eingabefelder (Beschriftung, Hilfetext, Fehlerzustand, Einheit), Schalter/Auswahl, `EmptyState` (ruhige Illustration aus Inline-SVG + ein Satz + eine Aktion), Toast (klein, `aria-live`).
- **Barrierefreie Bausteine nicht selbst erfinden, wenn es erprobte, kleine gibt:** Erlaubt und empfohlen sind **Radix-Primitives** (Paket `radix-ui` bzw. die Einzelpakete; für Dialog, Popover, Tooltip, Tabs, Switch, Select, Slider) und optional **shadcn/ui als Kopier-Vorlage** (offizielle Doku, Stand geprüft: unterstützt **React 19 und Tailwind v4**; Komponenten werden **in den eigenen Code kopiert**, nicht als Laufzeit-Bibliothek eingebunden). Bei jeder Übernahme: nur das **wirklich Gebrauchte**, `tailwind-merge`/`clsx`/`class-variance-authority` nur, wenn sie die Komponenten spürbar vereinfachen. Miss die Bundle-Wirkung (Budget 2.6) und dokumentiere.
- **Icons:** weiter **Inline-SVG** (`icons.tsx`), konsistentes Raster (24 px, 1,75–2 px Strich, runde Enden), im Stil offener Symbolsätze. Werden Pfade aus einem Open-Source-Set (z. B. Material Symbols, Apache-2.0) übernommen: **Lizenz im Repo prüfen** und in `NOTICE`/`docs/THIRD_PARTY.md` vermerken. Keine Icon-Fonts, keine Emoji als UI-Symbole.
- **Hand gemachte Mini-Diagramme** (Sparkline, Fortschrittsring, Bereichsleiste Stopp–Einstieg–Ziel) als kleine SVG-Komponenten ohne Bibliothek (jeweils ≲ 1 kB). Recharts bleibt für die große Kapitalkurve (lazy).

**Ende Phase 1:** `tokens.css`, `docs/DESIGN.md`, neue/umgebaute Basis-Komponenten, Theme-Umschalter, Kontrast-Skript grün, Bundle gemessen. Kleine Beispielseite oder Test, der **alle** Komponenten in **beiden** Themes rendert (Vitest + Kontrast-Check). Commit, Push, Zwischenstand.

---

## 5. Gerüst und Navigation (Phase 2)

- **Desktop:** schlanke linke Leiste (Icon + Text, einklappbar auf nur Icons, Zustand gemerkt), **gruppiert**: *Überblick* (Cockpit, Handel, Chains) · *Mein Lauf* (Ziel, Bericht, Vorschläge, Einstellungen) · *System* (Agenten, Sicherheit, Live-Logs) · *Hilfe*. `Overview` (Übersicht) mit dem Cockpit zusammenführen **oder** als zweite Ebene behalten – entscheide nach Blick auf beide Seiten, ohne Inhalte zu verlieren, und begründe es.
- **Kopfzeile:** Seitentitel, **Status-Chip** (Ampel als kompaktes Element „Alles in Ordnung · Paper-Modus“; Klick öffnet Details/Sicherheitsseite; bei Warnung gut sichtbar), Themen-Umschalter, Sprache, Konto-Menü (Abmelden). Optional: **Befehlspalette** (Strg/Cmd + K) für Seitenwechsel, klein und tastaturfreundlich, ohne neue schwere Abhängigkeit – nur wenn Zeit bleibt.
- **Handy:** obere Leiste (Logo, Status-Chip), **untere Navigation** mit 4–5 Hauptzielen (Cockpit, Handel, Ziel, Sicherheit, Mehr); „Mehr“ öffnet ein Blatt mit dem Rest. Sichere Bereiche (`env(safe-area-inset-*)`), Zielgrößen ≥ 44 px.
- **Seitenübergänge:** kurzes Einblenden (≈ 150–200 ms, 8 px), optional View-Transitions-API, wenn unterstützt; ohne Unterstützung kein Fehler; bei `prefers-reduced-motion` keine Bewegung.
- Footer/Disclaimer ruhig, aber vorhanden.

---

## 6. Referenzseite Cockpit zuerst, dann alle anderen (Phasen 3–4)

### 6.1 Cockpit (Referenz für den Rest; nach Fertigstellung committen, pushen, Bildschirmfotos ansehen)
1. **Hero:** große Display-Zahl **Kapital** (€), daneben **Delta-Pille** (▲/▼, Betrag und %, seit Start und „heute“), darunter die **Kapitalkurve** (Aurora-Linie, weicher Flächenverlauf, kein Raster oder nur Haarlinien, Startkapital als dezente gestrichelte Referenz, Bereichswahl 1T/7T/30T/Alles als segmentierte Tabs, Tooltip im Designsprachstil, Zeichenanimation einmalig und nur ohne `reduced-motion`).
2. **Kennzahlen-Streifen** (4 Kacheln, je mit Mini-Sparkline, wo Daten vorliegen): offene Positionen, Ergebnis heute, Ergebnis gesamt, Trefferquote (nur mit ausreichender Datenlage, sonst ruhiger Leer-Zustand ohne Beispielwerte).
3. **Trichter** als horizontale **Pipeline** (Gefunden → Geprüft → Beobachtet → Gekauft) mit proportionalen Segmenten, Zahlen, Prüfungen/Stunde und Wartezeit als kleine Zusatzzeilen; „Häufigste Gründe für Nein“ als Top 3 mit Balken, **Alle anzeigen** aufklappbar.
4. **Offene Positionen** als Karten in einem **responsiven Raster**: Symbol/Chain-Chip, Ergebnis (Farbe **und** Vorzeichen **und** Pfeil), schlanke **Bereichsleiste** Stopp · Einstieg · Ziel mit Marker für den aktuellen Kurs, Zeit-Stopp als Restzeit. Link „Chart auf DexScreener“ bleibt (externer Link, `rel="noopener noreferrer"`, kein Einbetten).
5. **Aktivität** als **Zeitleiste**: Symbol je Art, Uhrzeit, Text; **gleiche aufeinanderfolgende Meldungen gruppieren** („… · 12× in den letzten 2 Min.“), Filter-Chips (Alle / Käufe / Ablehnungen / System).
6. **Status** nicht mehr als große Karte oben: kompakter Chip (Kopfzeile) + **aufklappbare** Detailansicht (Datenquellen mit Latenz als Punkte + Tooltip, „Letzter erfolgreicher Lauf“, Warnungen als Karten „Was ist passiert? – Ist das schlimm? – Was kann ich tun?“). Das **Aufwärmen**-Banner (blau) und die Warnkarten behalten ihre Bedeutung und Texte.
7. Das Banner „Simulierte Marktdaten – Demo“ bleibt sichtbar, wenn die Demo läuft.

### 6.2 Übrige Seiten (gleiche Sprache, gleiche Komponenten)
- **Start/Login:** große Wortmarke, ruhiger Verlaufs-Hintergrund (Mesh ≤ 8 %), **eine** Hauptaktion, Hinweis „Nur Spielgeld“. Passwortfeld mit Anzeigen/Verbergen.
- **Übersicht/Ziel:** Fortschrittsring mit Verlauf („so weit bist du, so weit wäre nötig“), große Zahlen, die Rechnung als ruhige Tabelle/Stufen; die Einordnungs-Befunde aus v1.2.0 (falls vorhanden) mit Symbol **und** Text.
- **Chains:** drei Vergleichskarten (Gebühren, Ergebnis, Anzahl Trades) mit klarer Hierarchie.
- **Handel (Trading):** moderne Tabelle: feste Kopfzeile, Zebra nur dezent/gar nicht, Zeilen-Hover, Ziffern rechtsbündig, Filter-Chips, Detail-Blatt (Seitenpanel/Dialog) pro Trade mit Kostenaufschlüsselung; am Handy Karten statt Tabelle.
- **Agenten:** Karten mit Statuspunkt (Symbol + Text), letzte Aktivität, Laufzeit der Schleifen (aus den vorhandenen Daten).
- **Sicherheit:** klare Zonen („Not-Aus“, „Tageslimit“, „Quellenstatus“, „Ereignisse“). Der Not-Aus ist ein **großer, eindeutiger** Knopf (siehe 2.3).
- **Vorschläge, Bericht, Live-Logs, Hilfe & Glossar, Einstellungen:** gleiche Bausteine; Logs mit Dichte „kompakt“, Monospace nur dort, wo es hilft; Bericht als lesefreundlicher Fließtext (Zeilenlänge!); Einstellungen als ruhiges Zwei-Spalten-Formular mit den **Einordnungs-Chips** (v1.2.0).
- **Leere, Lade- und Fehlerzustände** überall gestaltet (Skeleton, `EmptyState`, Fehlerkarte mit Wiederholen), nie mit Beispielwerten.

---

## 7. Diagramme, Bewegung, Feinschliff (Phase 5)

- **Kapitalkurve:** alle Farben/Schriften aus Tokens, Hell/Dunkel getestet; Achsen sparsam, Zahlen tabellarisch; Hover/Fokus-Lesepunkt, per Tastatur erreichbar (Pfeiltasten → Punkt) **oder** eine sinnvolle Textalternative (`aria-label`/Tabelle für Screenreader).
- **Mikro-Interaktionen:** Hover-/Druckzustände, Zahlenwechsel mit kurzer Überblendung (kein Hochzählen bei `reduced-motion`), Tab-Gleiter, sanftes Auf-/Zuklappen (Höhe über `grid-template-rows` oder `interpolate-size`, ohne Layout-Sprünge), Skeleton → Inhalt ohne Sprung.
- **Leistungsprobe:** keine Animation, die Layout/Paint dauerhaft belastet (`transform`/`opacity` bevorzugen), `contain`/`content-visibility` für lange Listen, große Listen (Logs) begrenzt oder virtualisiert (nur wenn nötig und ohne schwere Bibliothek).
- **Druck/Export:** Der Bericht ist weiter druckbar (heller Druckstil per `@media print`).

---

## 8. Qualitätssicherung (Phase 6) und Tests

1. `cd frontend && npm run lint && npm run typecheck && npm test && npm run build` – grün; **Vitest** an die neue Struktur angepasst, plus **neue Tests**: Theme-Umschaltung (Standard, gespeicherte Wahl, Rückfall bei fehlendem `localStorage`), Gruppierung gleicher Aktivitätszeilen, `Stat`/Delta-Pille (Vorzeichen + Symbol), `Tabs`/`ConfirmDialog` per Tastatur, Navigation (gruppiert, mobil), i18n-Parität.
2. **Kontrast-Skript** über alle Token-Paare beider Themes (Abschnitt 3), Ergebnis als Tabelle in `docs/DESIGN.md`.
3. **Bundle:** `python -m bench.frontend` vorher/nachher; Budgets aus 2.6; Tabelle nach `docs/PERFORMANCE.md` (Abschnitt „v1.3.0“, als **gemessen** gekennzeichnet).
4. **Bildschirmfotos** (Abschnitt 3): Nachher-Satz komplett ansehen; Checkliste je Seite/Theme/Breite: kein abgeschnittener Text, kein horizontales Scrollen, Abstände einheitlich, Hierarchie klar, Fokus sichtbar, Zahlen ausgerichtet, DE-Texte (länger!) passen in alle Kacheln. Gefundene Fehler beheben und neu aufnehmen.
5. `backend`: `cd backend && ruff check . && mypy . && pytest -q` (unverändert grün; insbesondere `tests/test_safety.py`, `tests/test_version.py`). `docker build .` falls verfügbar (CI-Smoke-Test deckt es sonst ab).

---

## 9. Dokumentation, Bildschirmfotos, Version (Phase 7)

- **`docs/DESIGN.md`** (neu, kurz, DE): Leitbild, Token-Übersicht, Verlauf-Regeln, Typografie, Komponentenliste, **„So änderst du das Aussehen“** (die fünf wichtigsten Stellschrauben in `tokens.css`: Markenfarbe/Verlaufsstopps, Rundungen, Schrift, Dichte, Themes – je mit Beispielzeile), Kontrasttabelle, Barrierefreiheits-Checkliste.
- **README (DE/EN):** Bildschirmfotos ersetzen (Cockpit hell **und** dunkel, Handy, Sicherheit, Agenten; alle mit dem Etikett „Simulierte Marktdaten“), kurzer Absatz „Aussehen: Hell/Dunkel/System“. Alte, nicht mehr passende Bilder aus `docs/screenshots/` entfernen.
- `docs/DECISIONS.md` (Schrift und Lizenz, Radix/shadcn-Entscheidung, Token-System, Verlaufsregeln, Navigationsgruppen, Gruppierung der Aktivität, Budgets und tatsächliche Messwerte, Not-Aus-Regel).
- `CHANGELOG.md` [1.3.0]; `VERSION` und `frontend/package.json` auf **1.3.0**.

---

## 10. Reihenfolge der Phasen (nach jeder Phase: Prüfungen, Commit, Push)

0. **Vorher-Satz** Bildschirmfotos + Bundle-Messung (Abschnitt 3)
1. **Designsystem** (Abschnitt 4)
2. **Gerüst und Navigation** (Abschnitt 5)
3. **Cockpit als Referenz** (6.1) – danach Bildschirmfotos prüfen, Korrekturen
4. **Übrige Seiten** (6.2)
5. **Diagramme, Bewegung, Feinschliff** (Abschnitt 7)
6. **Qualitätssicherung** (Abschnitt 8)
7. **Doku, Version 1.3.0, Pull Request** (Abschnitte 9 und 11)

Wird die Zeit knapp: **Phasen 0–4 vollständig und sauber**, Feinschliff (5) verkleinern (Befehlspalette, Dichte-Umschalter, View-Transitions entfallen zuerst), und im Bericht offen benennen, was fehlt. Lieber **weniger Seiten perfekt** als alle halb – aber **nie** eine Seite im alten und eine im neuen Stil mischen: Wird eine Seite nicht fertig, bekommt sie wenigstens die neuen Tokens/Komponenten über die Basiskomponenten.

---

## 11. Nicht-Ziele und GitHub

**Nicht-Ziele:** keine Backend-/API-Änderung, keine neuen Funktionen oder Seiten, kein Live-Trading, keine externen Dienste/CDNs/Telemetrie, keine schwere UI-Bibliothek, keine Nachbildung fremder Marken, keine Änderung der Sicherheitslogik, keine Secrets/`.env`/Datenbanken im Repo, Ordner `prompts/` unverändert.

**GitHub:** Branch **`design`** (neu von `main`), **nicht** auf `main` pushen, **nicht** selbst mergen, **kein** Tag/Release. Vor jedem Push `git status`/`git ls-files` prüfen. Am Ende **Pull Request gegen `main`**: `feat: Tulipa 1.3 – neues Design (hell/dunkel, ruhig, Verläufe, neue Navigation)`. PR-Text: Zusammenfassung je Phase, **Vorher/Nachher-Bildschirmfotos** (simuliert), Bundle- und Kontrasttabellen (gemessen/gerechnet), Liste ungeprüfter Punkte.

---

## 12. Abschlussbericht (letzte Ausgabe)

Kurz und ehrlich:
1. **Ergebnis je Phase** (0–7): fertig / teilweise / nicht gemacht.
2. **Gewählte Richtung in fünf Sätzen** (Schrift mit Lizenz, Farben/Verlauf, Navigationsgruppen, Bibliotheken, was bewusst weggelassen wurde).
3. **Zahlen:** Bundle vorher/nachher (gemessen), Kontrast-Ergebnis (gerechnet), Anzahl angesehener Bildschirmfotos (angesehen).
4. **Tatsächlich ausgeführte Prüfungen** und **nicht ausgeführte** (mit Grund, z. B. kein Browser).
5. **Abweichungen von diesem Prompt** und offene Punkte.
6. **Manuelle Schritte für Timur:** PR ansehen (Bildschirmfotos zuerst), Geschmackswünsche als Stichworte notieren (z. B. „mehr Blau“, „runder“, „kompakter“ – das sind Ein-Zeilen-Änderungen in `tokens.css`), danach mergen, Release `v1.3.0` setzen (genauen `gh`-Befehl nennen), auf dem Server `./tulipa update`.
7. **PR-Link.**

**Beginne jetzt mit Phase 0 (Vorher-Bildschirmfotos und Messung).**