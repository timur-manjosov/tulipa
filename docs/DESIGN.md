# Design von Y NOT AI TRADING (Tulipa 1.3)

Dieses Dokument beschreibt das Aussehen des Dashboards: die Idee dahinter, das Token-System,
die Regeln für Verläufe, Schrift und Komponenten – und vor allem, **wie du das Aussehen selbst
änderst**. Alle Werte stehen an genau einer Stelle: `frontend/src/design/tokens.css`.

## Leitidee

* **Ruhig und luftig.** Viel Weißraum, wenige gleich laute Elemente. Pro Seite gibt es eine
  Hauptsache (im Cockpit: das Kapital), alles andere ordnet sich unter.
* **Fläche statt Rahmen.** Karten heben sich durch ihren Farbton ab (tonale Ebenen), nicht durch
  Linien. Haarlinien gibt es nur dort, wo Ton allein nicht trennt (Tabellen, Eingabefelder).
* **Verlauf als Akzent.** Der „Aurora“-Verlauf (Indigo → Blau → Violett → Koralle) markiert die
  eine Hauptaktion oder die Hauptzahl einer Fläche – nie Fließtext, nie Gewinn/Verlust.
* **Hell und dunkel gleichwertig.** Beide Themen werden aus denselben Tokens erzeugt und gegen
  dieselben Kontrastregeln geprüft. Standard ist „wie System“.
* **Zahlen zuerst lesbar.** Tabellarische Ziffern, rechtsbündig in Tabellen, klare Größenstufen.
* **Sicherheit vor Schönheit.** Reihenfolge bei Konflikten: Sicherheit/Bedienbarkeit des
  Not-Aus > Barrierefreiheit > Lesbarkeit der Zahlen > Konsistenz > Schönheit > Animation.

## Token-System

`frontend/src/design/tokens.css` definiert alle Werte als CSS-Variablen. Farben sind OKLCH und
werden als `light-dark(HELL, DUNKEL)` geschrieben – der Browser wählt den Wert über
`color-scheme`. `frontend/src/index.css` macht daraus Tailwind-Namen (`@theme inline`), z. B.
`bg-surface`, `text-muted`, `bg-gain-container`, `rounded-lg`, `shadow-2`, `text-display`.

| Gruppe | Tokens | Tailwind |
|---|---|---|
| Flächen | `--bg`, `--surface-0…3` (tonale Ebenen) | `bg-bg`, `bg-surface`, `bg-surface2`, `bg-surface3` |
| Text | `--on-surface`, `--on-surface-muted` | `text-text`, `text-muted` |
| Linien | `--line` (Haarlinie), `--line-strong` (Eingabefelder, ≥ 3:1) | `border-line`, `border-line-strong` |
| Akzent | `--accent` (Text/Icons), `--primary`/`--on-primary` (gefüllte Schaltfläche, aktiver Reiter), `--accent-container`/`--on-accent-container`, `--focus` | `text-accent`, `bg-primary`, … |
| Bedeutung | `--gain`, `--loss`, `--warn`, `--info` – je mit `*-container` und `on-*-container`; `--loss-fill`/`--on-loss-fill` für den Not-Aus | `text-gain`, `bg-loss-container`, … |
| Chains | `--chain-solana`, `--chain-ethereum`, `--chain-base` (nur Punkte; Text bleibt `--on-surface`) | `bg-chain-solana` … |
| Verlauf | `--aurora-1…4`, `--gradient-accent`, `--gradient-primary`, `--gradient-accent-soft`, `--mesh-a/b/c` (≤ 8 %) | `.bg-aurora`, `.bg-aurora-primary`, `.bg-aurora-soft`, `.bg-mesh`, `.text-aurora` (nur Display-Schrift) |
| Diagramme | `--chart-line`, `--chart-fill-from`, `--chart-fill-to`, `--chart-grid`, `--chart-axis`, `--chart-ref` | – |
| Form | `--r-sm` 8 px, `--r-md` 12 px, `--r-lg` 16 px, `--r-xl` 24 px, `--r-pill`; 4-px-Raster (Tailwind-Abstände) | `rounded-sm/md/lg/xl/full` |
| Schatten | `--elev-1…3`: weich im Hellen, im Dunkeln fast keine (dort trägt der Ton) | `shadow-1/2/3` |
| Bewegung | `--dur-fast/base/slow` = 120/200/320 ms, `--motion-standard`, `--motion-exit`, `--motion-spring` (`linear()` mit `cubic-bezier`-Ersatz) | `ease-standard`, `ease-spring` |
| Dichte | `--row-py`, `--card-p`; `data-density="compact"` (Live-Logs) | – |

**Thema wählen:** `<html data-theme="light|dark">` pinnt ein Thema, ohne Attribut gilt die
Systemeinstellung. Die Wahl (Hell/Dunkel/System, Schalter oben rechts) wird in `localStorage`
(`tulipa.theme`) gemerkt – wenn der Speicher gesperrt ist, gilt einfach das System.
`public/theme-init.js` setzt das Attribut vor dem ersten Bild (kein Aufblitzen des falschen
Themas); die Datei liegt auf dem eigenen Server, weil die CSP Inline-Skripte verbietet.
`<meta name="theme-color">` gibt es je Thema (mit `media`).

## Verlaufsregeln

1. Höchstens **ein** kräftiges Verlaufselement pro Bildschirmbereich: Hauptzahl/Kapitalkurve,
   Hauptaktion (`Button variant="gradient"`), Fortschrittsring/-balken.
2. **Nie** auf Fließtext, Tabellen oder Gewinn-/Verlustfarben.
3. Hintergrund-Mesh höchstens 8 % Deckkraft (`--mesh-*`).
4. Im Dunkeln weniger Sättigung (die `--aurora-*`-Werte sind dort schon gedämpft).
5. Weißer Text nur auf `--gradient-primary` (alle Stufen ≥ 4,5:1, vom Kontrast-Skript geprüft).

## Typografie

* Schrift: **Google Sans** (variabel, OFL 1.1) über `@fontsource-variable/google-sans`, selbst
  ausgeliefert: eine Datei (latin, Gewichtsachse 400–700, 36 kB), vorab geladen, `font-display: swap`.
* Stufen: Display 40–56 px (`text-display`, Hauptzahl), Headline 24–28 px (`text-headline`,
  Seitentitel), Title 18–20 px (`text-title`), Body 15–16 px (`text-sm`/`text-base`), Label
  12–13 px (`text-xs`/`text-2xs`). Keine dauerhaften Großbuchstaben.
* Alle Geld-, Prozent- und Zeitwerte mit tabellarischen Ziffern (`.tabular`, Tabellen und
  `<time>` automatisch), in Tabellen rechtsbündig. Fließtext höchstens ~70 Zeichen breit.

## Komponenten (`frontend/src/components/ui.tsx`)

| Komponente | Zweck |
|---|---|
| `Button` | `primary` (gefüllt), `gradient` (die eine Hauptaktion), `tonal`, `outlined`/`ghost`, `text`, `danger` (Not-Aus), `success`; Pillenform, ≥ 44 px hoch |
| `Badge`, `Chip`, `ChainBadge` | Status mit Symbol **und** Text; Filter-Chips mit `aria-pressed` |
| `Card` | `raised` (Standard), `flat`, `hero` (weicher Verlauf); ohne Rahmen |
| `Stat`, `Delta`, `Sparkline` | große Zahl + Delta-Pille (Pfeil + Vorzeichen) + optionale Mini-Kurve |
| `Tabs` | Segment-Reiter mit gleitendem Indikator; Pfeiltasten, Pos1/Ende |
| `ProgressBar`, `ProgressRing` | Fortschritt mit Aurora-Verlauf, Wert immer als Text daneben |
| `Skeleton`, `EmptyState`, `LoadState` | Lade-, Leer- und Fehlerzustände – nie Beispielwerte |
| `ConfirmDialog`, `Sheet`, `useModalFocus` | ein Dialog-Baustein: erster Fokus, Fokusfalle, Esc, Fokus kehrt zurück; Not-Aus fokussiert direkt „NOT-AUS“, Aufheben fokussiert „Abbrechen“; `Sheet` = Detail-Blatt (Handy: von unten) |
| `Info` | ⓘ-Erklärung aus dem Glossar (Esc schließt) |
| `Switch`, `inputClass`, `selectClass` | Formulare mit sichtbarem Rahmen und Fokusring |
| `Toast`/`useToast` | kurze Rückmeldung in einer `aria-live`-Region |
| `ThemeSwitch`, `LanguageSwitch`, `Disclaimer` | Hell/Dunkel/System, DE/EN, Hinweis „Nur Spielgeld – keine Finanzberatung“ |

Symbole sind eigene Inline-SVGs (`components/icons.tsx`, 24-px-Raster, 1,8 px Strich, runde
Enden) – keine Icon-Schrift, keine Emoji als Bedienelement.

## So änderst du das Aussehen

Alles Folgende sind Ein-Zeilen-Änderungen in `frontend/src/design/tokens.css`; danach
`npm run build` (bzw. `./tulipa update` nach dem Merge). `npm test` prüft die Kontraste.

1. **Akzentfarbe** („mehr Blau“): den Farbton (dritte Zahl, 0–360) von `--accent` und `--primary`
   ändern, z. B. 279 → 255:
   `--accent: light-dark(oklch(0.51 0.2 255), oklch(0.76 0.135 255));`
2. **Rundung** („runder“/„eckiger“): die Radien anpassen, z. B.
   `--r-lg: 20px;` (Karten) oder `--r-lg: 10px;`
3. **Dichte** („kompakter“): Innenabstände verkleinern, z. B.
   `--card-p: 14px;` und `--row-py: 6px;`
4. **Verlauf** („weniger bunt“): die Koralle aus dem Aurora-Verlauf nehmen, z. B.
   `--aurora-4: light-dark(oklch(0.58 0.21 305), oklch(0.64 0.15 305));`
5. **Hintergrund-Ton** („wärmeres Hell“): Farbton der Flächen ändern, z. B.
   `--bg: light-dark(oklch(0.972 0.008 80), oklch(0.165 0.02 275));`

Schrift tauschen: `frontend/src/fonts.css` (Datei) und `--font-sans` in `frontend/src/index.css`;
der Vorab-Lader in `vite.config.ts` sucht den Dateinamen.

## Kontraste (gerechnet)

`npm run contrast` (läuft auch in `npm test`) rechnet jedes Paar in beiden Themen nach WCAG 2.2:
Text ≥ 4,5:1, Bedienelemente und Fokusring ≥ 3:1. Stand dieser Version:

| Vordergrund | Hintergrund | Verwendung | Soll | Hell | Dunkel |
|---|---|---|---:|---:|---:|
| `--on-surface` | `--bg` | Text | 4.5:1 | 15.42:1 ✓ | 16.91:1 ✓ |
| `--on-surface` | `--surface-1` | Text | 4.5:1 | 16.62:1 ✓ | 15.73:1 ✓ |
| `--on-surface` | `--surface-2` | Text | 4.5:1 | 14.53:1 ✓ | 14.26:1 ✓ |
| `--on-surface` | `--surface-3` | Text | 4.5:1 | 13.10:1 ✓ | 12.33:1 ✓ |
| `--on-surface-muted` | `--bg` | Nebentext | 4.5:1 | 6.18:1 ✓ | 9.12:1 ✓ |
| `--on-surface-muted` | `--surface-1` | Nebentext | 4.5:1 | 6.67:1 ✓ | 8.48:1 ✓ |
| `--on-surface-muted` | `--surface-2` | Nebentext | 4.5:1 | 5.83:1 ✓ | 7.69:1 ✓ |
| `--on-surface-muted` | `--surface-3` | Nebentext | 4.5:1 | 5.25:1 ✓ | 6.65:1 ✓ |
| `--accent` | `--bg` | Link/Akzent-Text | 4.5:1 | 5.71:1 ✓ | 8.67:1 ✓ |
| `--accent` | `--surface-1` | Link/Akzent-Text | 4.5:1 | 6.15:1 ✓ | 8.07:1 ✓ |
| `--accent` | `--surface-2` | Link/Akzent-Text | 4.5:1 | 5.38:1 ✓ | 7.31:1 ✓ |
| `--gain` | `--bg` | Status-Text | 4.5:1 | 5.22:1 ✓ | 10.97:1 ✓ |
| `--gain` | `--surface-1` | Status-Text | 4.5:1 | 5.62:1 ✓ | 10.20:1 ✓ |
| `--gain` | `--surface-2` | Status-Text | 4.5:1 | 4.91:1 ✓ | 9.25:1 ✓ |
| `--loss` | `--bg` | Status-Text | 4.5:1 | 5.61:1 ✓ | 7.78:1 ✓ |
| `--loss` | `--surface-1` | Status-Text | 4.5:1 | 6.05:1 ✓ | 7.24:1 ✓ |
| `--loss` | `--surface-2` | Status-Text | 4.5:1 | 5.29:1 ✓ | 6.56:1 ✓ |
| `--warn` | `--bg` | Status-Text | 4.5:1 | 5.04:1 ✓ | 11.24:1 ✓ |
| `--warn` | `--surface-1` | Status-Text | 4.5:1 | 5.43:1 ✓ | 10.46:1 ✓ |
| `--warn` | `--surface-2` | Status-Text | 4.5:1 | 4.75:1 ✓ | 9.48:1 ✓ |
| `--info` | `--bg` | Status-Text | 4.5:1 | 5.47:1 ✓ | 10.12:1 ✓ |
| `--info` | `--surface-1` | Status-Text | 4.5:1 | 5.89:1 ✓ | 9.41:1 ✓ |
| `--info` | `--surface-2` | Status-Text | 4.5:1 | 5.15:1 ✓ | 8.53:1 ✓ |
| `--on-accent-container` | `--accent-container` | Chip/Hinweis | 4.5:1 | 9.32:1 ✓ | 9.43:1 ✓ |
| `--on-gain-container` | `--gain-container` | Chip/Hinweis | 4.5:1 | 9.57:1 ✓ | 10.24:1 ✓ |
| `--on-loss-container` | `--loss-container` | Chip/Hinweis | 4.5:1 | 8.94:1 ✓ | 9.54:1 ✓ |
| `--on-warn-container` | `--warn-container` | Chip/Hinweis | 4.5:1 | 9.00:1 ✓ | 9.77:1 ✓ |
| `--on-info-container` | `--info-container` | Chip/Hinweis | 4.5:1 | 9.16:1 ✓ | 10.13:1 ✓ |
| `--on-primary` | `--primary` | Schaltfläche | 4.5:1 | 6.52:1 ✓ | 8.19:1 ✓ |
| `--on-loss-fill` | `--loss-fill` | Not-Aus-Beschriftung | 4.5:1 | 6.13:1 ✓ | 6.13:1 ✓ |
| `--focus` | `--bg` | Fokusring | 3:1 | 6.01:1 ✓ | 9.87:1 ✓ |
| `--focus` | `--surface-1` | Fokusring | 3:1 | 6.48:1 ✓ | 9.18:1 ✓ |
| `--focus` | `--surface-2` | Fokusring | 3:1 | 5.66:1 ✓ | 8.32:1 ✓ |
| `--line-strong` | `--surface-1` | Eingabe-Rahmen | 3:1 | 3.94:1 ✓ | 3.84:1 ✓ |
| `--line-strong` | `--surface-2` | Eingabe-Rahmen | 3:1 | 3.44:1 ✓ | 3.48:1 ✓ |
| `--primary` | `--surface-1` | Aktiver Reiter (Zustand) | 3:1 | 6.48:1 ✓ | 8.07:1 ✓ |
| `--primary` | `--surface-2` | Aktiver Reiter (Zustand) | 3:1 | 5.66:1 ✓ | 7.31:1 ✓ |
| `--primary` | `--surface-3` | Aktiver Reiter (Zustand) | 3:1 | 5.11:1 ✓ | 6.32:1 ✓ |
| `--chain-solana` | `--surface-1` | Chain-Punkt | 3:1 | 5.31:1 ✓ | 6.80:1 ✓ |
| `--chain-solana` | `--surface-2` | Chain-Punkt | 3:1 | 4.64:1 ✓ | 6.16:1 ✓ |
| `--chain-ethereum` | `--surface-1` | Chain-Punkt | 3:1 | 5.61:1 ✓ | 7.15:1 ✓ |
| `--chain-ethereum` | `--surface-2` | Chain-Punkt | 3:1 | 4.91:1 ✓ | 6.48:1 ✓ |
| `--chain-base` | `--surface-1` | Chain-Punkt | 3:1 | 6.29:1 ✓ | 6.11:1 ✓ |
| `--chain-base` | `--surface-2` | Chain-Punkt | 3:1 | 5.50:1 ✓ | 5.54:1 ✓ |
| `--aurora-1` | `--bg` | Verlauf (Balken/Ring, Display-Text) | 3:1 | 3.88:1 ✓ | 5.98:1 ✓ |
| `--aurora-1` | `--surface-1` | Verlauf (Balken/Ring, Display-Text) | 3:1 | 4.18:1 ✓ | 5.56:1 ✓ |
| `--aurora-1` | `--surface-2` | Verlauf (Balken/Ring, Display-Text) | 3:1 | 3.66:1 ✓ | 5.04:1 ✓ |
| `--aurora-2` | `--bg` | Verlauf (Balken/Ring, Display-Text) | 3:1 | 3.68:1 ✓ | 6.20:1 ✓ |
| `--aurora-2` | `--surface-1` | Verlauf (Balken/Ring, Display-Text) | 3:1 | 3.96:1 ✓ | 5.76:1 ✓ |
| `--aurora-2` | `--surface-2` | Verlauf (Balken/Ring, Display-Text) | 3:1 | 3.46:1 ✓ | 5.23:1 ✓ |
| `--aurora-3` | `--bg` | Verlauf (Balken/Ring, Display-Text) | 3:1 | 4.38:1 ✓ | 5.39:1 ✓ |
| `--aurora-3` | `--surface-1` | Verlauf (Balken/Ring, Display-Text) | 3:1 | 4.72:1 ✓ | 5.01:1 ✓ |
| `--aurora-3` | `--surface-2` | Verlauf (Balken/Ring, Display-Text) | 3:1 | 4.12:1 ✓ | 4.54:1 ✓ |
| `--aurora-4` | `--bg` | Verlauf (Balken/Ring, Display-Text) | 3:1 | 3.61:1 ✓ | 8.07:1 ✓ |
| `--aurora-4` | `--surface-1` | Verlauf (Balken/Ring, Display-Text) | 3:1 | 3.89:1 ✓ | 7.50:1 ✓ |
| `--aurora-4` | `--surface-2` | Verlauf (Balken/Ring, Display-Text) | 3:1 | 3.40:1 ✓ | 6.80:1 ✓ |
| `--on-gradient` | `--gradient-primary[0]` | Hauptaktion | 4.5:1 | 6.08:1 ✓ | 6.08:1 ✓ |
| `--on-gradient` | `--gradient-primary[1]` | Hauptaktion | 4.5:1 | 6.81:1 ✓ | 6.81:1 ✓ |
| `--on-gradient` | `--gradient-primary[2]` | Hauptaktion | 4.5:1 | 7.73:1 ✓ | 7.73:1 ✓ |

## Barrierefreiheit – Checkliste

Geprüft mit `npm test` (gerechnet/Unit-Tests) und `python -m bench.screenshots --qa`
(`bench/qa.mjs`, gemessen in Chromium gegen die Demo, beide Themen, alle 14 Seiten auf Deutsch,
Start/Cockpit/Sicherheit zusätzlich auf Englisch).

* [x] Kontraste wie oben, in beiden Themen – *gerechnet*, das Skript bricht bei Unterschreitung ab
* [x] Bedeutung nie nur über Farbe: Gewinn/Verlust mit Vorzeichen **und** Pfeil, Status mit Symbol
  **und** Text – *angesehen* auf den Bildschirmfotos
* [x] Tastatur und sichtbarer Fokus: je 30 Tab-Schritte auf Anmeldung, Cockpit, Sicherheit,
  Einstellungen, jedes fokussierte Element mit Ring – *gemessen*; Sprunglink „Zum Inhalt“
* [x] Zielgrößen ≥ 44 × 44 px für alle sichtbaren Bedienelemente (Ausnahmen: Links im Fließtext,
  Elemente mit `.hit-44`-Trefferfläche) – *gemessen*, 0 Funde
* [x] `prefers-reduced-motion`: keine laufende Animation nach dem Laden – *gemessen*, 0 auf allen Seiten
* [x] Landmarken: genau ein `h1`, `main`, `nav`, `footer` je Seite – *gemessen*
* [x] Dialoge mit Fokusfalle, Esc und Fokus-Rückgabe – *Unit-Tests* (`design.test.tsx`, `pages.test.tsx`)
* [x] 200 % Zoom (halbe CSS-Breite, 720 px) und Umbruch bei 320 px ohne waagrechtes Scrollen –
  *gemessen*, 0 px Überlauf auf allen Seiten
* [x] Keine Layoutverschiebung beim Laden: CLS 0,000–0,019 je Seite – *gemessen* (ein Einzelwert
  0,141 im Cockpit trat nur beim Wechsel „Aufwärmen → bereit“ auf und war bei der Wiederholung
  0,003–0,018)
* [x] Hinweis „Nur Spielgeld – keine Finanzberatung“ auf jeder Seite, beide Sprachen und Themen – *gemessen*
* [ ] Echter Screenreader (NVDA/VoiceOver) – *nicht geprüft*, nur Rollen und Namen per Test
* [ ] Windows-Kontrastmodus (`forced-colors`) – *nicht geprüft*, nur per CSS berücksichtigt
