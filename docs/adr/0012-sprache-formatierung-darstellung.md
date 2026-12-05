# ADR 0012: Sprache, Formatierung und Darstellungseinstellungen

- Status: angenommen
- Datum: 24.11.2026
- Aufgabe: #37 (Schritt 14 von 115), Epic #4 Designsystem
- Anforderungen: FA-SET-01, FA-SET-02, FA-SET-03 · FR-06 · NFA-08
- Bezug: ADR 0007 (Tokens, Designs), ADR 0011 (Bereichsrouten), docs/01 §4.11, §6 · docs/02 §4.1 · docs/04 §5.12 · docs/07 10.1

## Entscheidung

### Übersetzungen je Bereich

- ngx-translate bleibt. `@ngx-translate/http-loader` entfällt; der eigene `AreaTranslationLoader` lädt `public/i18n/<sprache>.json` (Rahmen, gemeinsame Texte, Fehler) und zusätzlich die Dateien aller schon geöffneten Bereiche.
- Ein Bereich mit eigenen Texten legt `public/i18n/<bereich>/de.json` und `en.json` an und meldet sie in seiner Routendatei mit `canMatch: [withAreaTranslations('<bereich>')]` an. Die Datei wird beim ersten Aufruf des Bereichs geladen, in die aktuelle Sprache eingemischt und bei jedem Sprachwechsel mitgeladen. Fehlt eine Bereichsdatei, bleibt die Seite benutzbar (es erscheinen die Schlüssel). Weil ngx-translate beim Eintreffen einer Sprache deren bisherige Texte ersetzt, merkt sich der Loader geladene Bereichstexte und mischt sie beim Abschluss jeder Sprache wieder ein (Direkteinstieg auf eine Bereichsroute, Sprachwechsel während des Ladens); nicht geladene Dateien versucht er beim nächsten Sprachwechsel erneut.
- Schlüssel folgen `bereich.bildschirm.element`, z. B. `settings.appearance.theme`.
- `tools/i18n-check.mjs` (in `pnpm test:ci`, damit in CI und `./mvnw verify`) bricht ab, wenn in einem Ordner ein Schlüssel nur in `de` oder `en` steht oder leer ist, und wenn ein Template Text zwischen Tags enthält, der nicht über die Pipe kommt. Ausgenommen sind Interpolationen, Kontrollfluss, Kommentare, `code`, `kbd`, Satzzeichen, Zahlen und eine kurze Liste (Marke, Einheiten).
- Komponententests bekommen beide Sprachen über `provideTestTranslations()`; neue Bereichsdateien werden dort ergänzt. Tests laufen auf Deutsch, auch wenn jsdom `en-US` meldet.

### Einstellungen auf dem Gerät

Ein `PreferencesService` statt eines eigenen `ThemeService`, weil Sprache, Einheit und Design gleich gespeichert, gleich vorbelegt und ab #51 gemeinsam mit dem Konto abgeglichen werden.

| Einstellung | Werte | Standard | Wirkung |
|---|---|---|---|
| Sprache | `de`, `en` | Konto (ab #42), sonst Browser, sonst Deutsch | `lang` am Dokument, `translate.use`, alle Formate |
| Gewichtseinheit | `kg`, `lb` | `kg` | Anzeige und Eingabe; gespeichert wird immer kg |
| Design | `system`, `light`, `dark` | `system` | `data-theme` am Dokument (bei System entfernt), dazu `color-scheme` über die Tokens und `theme-color` aus `--gp-color-ground` |

- Die Werte stehen in `localStorage` (`gp.preferences`). Eine Wahl auf dem Gerät hat Vorrang vor der Vorgabe aus dem Konto (`applyDefaults`). Ist der Speicher gesperrt, gilt der Standard.
- Alles sind Signale; ein Wechsel wirkt sofort in allen sichtbaren Bereichen, ohne Neuladen. Bewegung folgt weiter allein der Systemeinstellung (ADR 0007).
- Der Bereich „Darstellung“ ist die erste Teilansicht unter `/settings`.

### Formatierung

Alle Zahlen, Gewichte, Zeiten und Daten laufen über `FormatService` bzw. die Pipes `gpWeight`, `gpNumber`, `gpDuration`, `gpDistance`, `gpRelative` und `gpDate` (`FORMAT_PIPES`). Sie nutzen `Intl` in der gewählten Sprache; feste Formatierungen in Komponenten sind nicht erlaubt.

| Größe | Deutsch | Englisch |
|---|---|---|
| Gewicht | 82,5 kg · 181,9 lb | 82.5 kg · 181.9 lb |
| Zahl | 12.500 | 12,500 |
| Dauer | 45 s · 5:30 · 1:05:30 | gleich |
| Distanz | 850 m · 5,2 km | 850 m · 5.2 km |
| Relativ (bis 7 Tage) | vor 12 Min. · gestern | 12 min. ago · yesterday |
| Datum | Kurz, lang, Wochentag, Uhrzeit je Sprache | |

### Gewichte (FR-06)

- Gespeichert wird kg mit einer Nachkommastelle (`normalizeKg`, kaufmännisch gerundet mit Toleranz gegen Gleitkommafehler). `kgToUnit` und `unitToKg` (1 lb = 0,45359237 kg) rechnen nur für Anzeige und Eingabe um.
- Ein Einheitenwechsel ändert nie den gespeicherten Wert, nur die Anzeige. Ein Test prüft 100 Wechsel für Werte von 0 bis 500 kg.
- Eingegebene lb werden beim Speichern einmal nach kg umgerechnet und gerundet. Die Schrittweite folgt der Einheit: 2,5 kg bzw. 5 lb.
- Volumen und Bestleistungen rechnen mit den gespeicherten kg, nie mit Anzeigewerten.

## Folgen

- Neue Bereiche brauchen eine eigene Übersetzungsdatei und die Anmeldung per `withAreaTranslations`. Fehlende englische Schlüssel fallen in der CI auf.
- #42 belegt die Sprache aus dem Konto vor, und #51 gleicht die Einstellungen mit dem Server ab.
- Die Prüfung auf feste Texte ist bewusst einfach. Texte in Attributen (`aria-label`, `placeholder`) erkennt sie nicht; das bleibt Aufgabe des Reviews und der Lint-Regeln.
