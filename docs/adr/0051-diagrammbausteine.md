# ADR 0051: Diagrammbausteine als eigene SVG-Komponenten

- Status: angenommen
- Datum: 27.11.2026
- Aufgabe: #78 (Schritt 55 von 115), Epic #10 Historie, Dashboard und Statistik
- Anforderungen: FA-STAT-13 · NFA-07 · E-36
- Bezug: docs/02 §3.7.15 (Diagramme) · docs/04 §5.8b, §8, §9 · ADR 0007 (Tokens) · ADR 0009 (Basisbausteine, Tabelle) · ADR 0012 (Sprache) · ADR 0014 (Leistungsbudget) · ADR 0050 (Datenreihen)

## Kontext

Die Statistik (#79) braucht Säulen (auch gestapelt), Linien mit Markierungen, Rangbalken und ein Kalenderraster, jeweils mit Achsen, Ziellinie, antippbaren Werten und Tabellenansicht. E-36 schließt eine fremde Diagrammbibliothek aus: Sie wäre größer als alle vier Formen zusammen, ließe sich nur mühsam an Tokens, Barrierefreiheit und Touch anpassen und brächte eine weitere Abhängigkeit in die Lieferkette (ADR 0002).

## Entscheidung

### Bausteine unter `shared/charts/`

- `gp-chart-bars` (Säulen; mehrere Reihen gestapelt, Legende als Chips zum Ein- und Ausblenden, Ziellinie, Säulen unter dem Ziel gedämpft, laufender Eintrag hervorgehoben), `gp-chart-line` (Punkte je Eintrag, Lücken bei `null`, hervorgehobene Punkte für Bestleistungen, senkrechte Markierungen mit Kurzbeschriftung für Programmwechsel, Ziellinie, Achse nahe am kleinsten Wert oder mit `zero` ab 0), `gp-chart-rank` (waagerechte Balken nach Wert sortiert, Hinweistext für vernachlässigte Gruppen) und `gp-chart-calendar` (Monatsraster mit Wochen als Zeilen, Jahresraster mit Wochen als Spalten; vier Abstufungen der Akzentfarbe; meldet den gewählten Tag über `daySelect`).
- Eingaben sind nur Datenreihen (`ChartSeries`, `RankItem`, `CalendarDay`), fertig übersetzte Beschriftungen, Einheit, Zusammenfassung und optional ein Zahlformat; Standard ist `FormatService.number` mit einer Nachkommastelle. Die Bausteine kennen weder Statistik-Dienste noch Endpunkte.
- Gezeichnet wird als SVG in Bildpunkten: Jeder Baustein misst seine Breite (`ResizeObserver`) und setzt `viewBox` auf die gemessene Breite, damit Schrift und Strichstärken bei breiten Karten nicht mitwachsen. Die Rangbalken sind eine Liste mit Text und je einem schmalen SVG-Balken, weil Beschriftung und Wert dort als Text umbrechen müssen (200 % Schrift).
- Farben und Abstände nur aus Tokens: Reihen `--gp-chart-1` bis `-3`, gedämpft `--gp-chart-muted`, Ziellinie und Bestleistung `--gp-color-notice`, Programmwechsel `--gp-color-ai`, Hilfslinien `--gp-color-outline`, Kalenderstufen als `color-mix` aus `--gp-chart-1` und `--gp-color-control`. Neues Token `--gp-motion-chart` für das Einblenden, mit „Bewegung reduzieren“ `none`.

### Reine Hilfsfunktionen

- `chart-scale.ts`: `niceStep`/`niceTicks` („schöne“ Schritte 1, 2, 2,5, 5 × 10ⁿ), `linear`, `bands`, `nearestIndex`, `spread`/`thin` (Achsenbeschriftung nach Breite, erster und letzter Eintrag bleiben), `segments` (Lücken), `stack`/`totals`, `level` (Kalenderstufen).
- `chart-dates.ts`: Kalendertage als ISO-Datum in UTC gerechnet (keine Verschiebung durch die Zeitzone; Tage und Wochen bildet vorher der Server bzw. `core/statistics`), `isoWeek`, `weekTicks` (Kalenderwoche nach dem Donnerstag, auch bei Wochenbeginn Sonntag), `monthTicks`, `calendarWeeks`, `localDate` für `FormatService.date`.
- Beide sind ohne Angular und DOM mit Unit-Tests abgedeckt.

### Bedienung und Barrierefreiheit

- Jedes Diagramm ist ein fokussierbares `svg` mit `role="img"`, der Zusammenfassung als Name und einem Hinweis zur Tastatur (`aria-describedby`).
- Werte erscheinen als Text in einer Wertanzeige über dem Diagramm (Live-Bereich, nicht unter dem Finger): Antippen wählt den nächsten Eintrag, gedrückt halten und waagerecht wischen verschiebt die Auswahl (`touch-action: pan-y`, senkrecht scrollt die Seite), die Maus wählt beim Darüberfahren, Pfeiltasten, Pos1 und Ende bewegen die Auswahl, Esc hebt sie auf. Im Kalender bewegen die Pfeiltasten um Tag und Woche, Eingabe oder Antippen meldet den Tag.
- `gp-chart-frame` bündelt Wertanzeige, Legende und den Umschalter „Als Tabelle“/„Als Diagramm“. Die Tabelle ist `gp-data-table` mit denselben Werten (ab Stufe M echte Tabelle, darunter Karten, ADR 0009); die Kalendertabelle listet nur Tage mit Wert. Legenden zeigen Farbe immer zusammen mit Text.
- Kontraste: Text nutzt die geprüften Text-Tokens; die Töne `--gp-chart-*` bleiben wie in ADR 0007 ungeprüft, weil Wertanzeige, Legende und Tabelle die Information immer zusätzlich als Text tragen.

### Nur im Statistikbereich geladen

- Die Texte der Bausteine liegen im Bereich `statistics` (`public/i18n/statistics/`, Schlüssel `chart.*`), angemeldet an der Statistik-Route und an `/dev/ui`.
- `tools/bundle-budget.mjs` sucht die Selektoren `gp-chart-*` im Build, nennt die Chunks im Bericht und schlägt fehl, wenn einer davon initial geladen wird. Stand #78: nur im Chunk der Musterseite; #79 bindet sie in der Statistik (und kompakt in `UebungDetail` sowie der Historie, ebenfalls nachgeladen) ein.
- Musterseite: alle Formen hell und dunkel unter `/dev/ui` (Abschnitt „Diagramme“, `DevCharts`).

## Folgen

- #79 baut die Karten (Überschrift, Kernaussage, Diagramm) aus diesen Bausteinen und berechnet die Kernaussage aus derselben Reihe. Neue Diagrammformen entstehen hier und nicht in den Fachbereichen.
- Das Dashboard (#76) zeichnet seine Wochenbalken weiter selbst, damit die Startseite die Bausteine nicht initial lädt.
- Keine neue Abhängigkeit; der Chunk mit allen vier Formen ist klein (Bericht des Leistungsbudgets).
