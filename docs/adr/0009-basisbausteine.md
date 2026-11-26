# ADR 0009: Basisbausteine und Komponententests

- Status: angenommen
- Datum: 24.11.2026
- Aufgabe: #34 (Schritt 11 von 115), Epic #4 Designsystem
- Anforderungen: NFA-01, NFA-07 · TNFA-10
- Bezug: ADR 0007 (Tokens), ADR 0008 (Symbole), docs/04 §2, §3, §6 · Artboards `Stil`, `Main`, `Training`

## Entscheidung

### Ort und Form

Bausteine liegen unter `frontend/src/app/shared/ui/<baustein>/`: Standalone-Komponenten mit Signals, `OnPush` und nur Tokens. Wo ein natives Element die richtige Rolle, den Fokus und die Tastaturbedienung schon mitbringt, ist der Baustein ein Attributselektor darauf: `button[gpButton]`, `a[gpButton]`, `button[gpChip]`, `ul[gpList]`. Die ESLint-Regel für Elementselektoren ist an diesen drei Stellen begründet abgeschaltet.

| Baustein | Kern |
|---|---|
| `gp-number-input` | Großer Wert mit kleiner Einheit, Beschriftung oben links, Plus und Minus als 64-px-Flächen (`--gp-stepper-size`, Artboard „Training“; die Aufgabe nennt mindestens 56 px). Das Feld ist `role="spinbutton"` mit `aria-valuenow`, `-min`, `-max` und `aria-valuetext` („62,5 kg“). `inputmode="decimal"`; Komma und Punkt werden übernommen, Werte auf Grenzen und zwei Nachkommastellen gebracht. Pfeile ±1 Schritt, Bild↑/↓ ±5 Schritte, Pos1/Ende auf die Grenzen, Esc verwirft. Das Mausrad wirkt nur im fokussierten Feld bei feinem Zeiger, damit die Seite sonst normal scrollt. Langes Drücken wiederholt nach 450 ms alle 90 ms und endet an der Grenze. An der Grenze ist die Schaltfläche `aria-disabled` statt `disabled`, damit der Fokus bei Tastaturbedienung auf ihr bleibt. Nach Plus/Minus sagt ein Live-Bereich den neuen Wert an. Zahlen im Format der gewählten Sprache. |
| `gpButton` | `primary` (die eine Aktion), `secondary`, `text`, `danger`, `icon` (Name Pflicht, Test aus ADR 0008); mindestens 48 px, `size="training"` 56 px. |
| `gp-card`, `gp-metrics`, `gp-metric` | Karte als Container (`container: gp-card / inline-size`). Kennzahlen stehen unter 360 px Kartenbreite untereinander, darüber nebeneinander. `highlight` setzt Lichtring und Leuchten. |
| `gpList` | 16 px Abstand, abwechselnde Tönung, keine Linien. Die Tabellenansicht ab Stufe L kommt mit der ersten Liste, die sie braucht. |
| `gpChip` | 32 px sichtbar, 48 px Trefferfläche, `aria-pressed` und Häkchen. |
| `ToastService`, `gp-toast-region` | Live-Bereich immer im DOM. Ohne Aktion 5 s, mit Aktion 10 s. Pausiert bei Zeiger oder Fokus, höchstens drei gleichzeitig. Steht über der Navigation, ab Desktop unten rechts. |
| `gp-skeleton` | Form `text`, `block`, `circle`, `card`, für Screenreader verborgen. |
| `gp-empty-state` | Symbol, Titel, Satz und genau eine Aktion (`gpEmptyAction`). |
| `gp-avatar` | Initialen und Tönung aus dem Namen. Die Tönung kommt aus sechs Tokens über `color-mix`. Zustand als Ring und Punkt, zusätzlich im zugänglichen Namen. |

Neue Tokens: `--gp-touch-training` (56 px), `--gp-stepper-size` (64 px), `--gp-chip-height` (32 px) und `--gp-nav-height` (72 px, Abstand für Toasts bis zum App-Rahmen in #35). Neues Symbol `minus`.

### `/dev/ui`

Die Route zeigt alle Bausteine in dunkel und hell nebeneinander. Sie ist nur im Entwicklungsbuild erreichbar (`pnpm start`, `canMatch: isDevMode()`). Das Profil `dev` des Backends liefert den Produktionsbuild des Frontends aus und kennt die Route deshalb nicht. Eine Schalterlogik zwischen Backend-Profil und Frontend wäre für eine Entwicklerseite zu viel Aufwand.

### Komponententests

- `@testing-library/angular` 19.6.0 mit `@testing-library/dom` 10.4.2 (MIT): Tests aus Sicht der Nutzung über Rollen und Namen. Gepflegt von der Testing-Library-Gemeinschaft, nur in der Entwicklung.
- `axe-core` 4.14.0 (MPL 2.0, nur in Tests): `expectNoA11yViolations()` in `src/testing/a11y.ts` prüft WCAG 2.2 A/AA und Best Practices. Ein Test belegt, dass der Helfer Verstöße erkennt. Ausgenommen sind Kontrast (jsdom rechnet keine Farben; dafür gibt es den Tokentest aus ADR 0007, im Browser folgt axe in #39) und `region` (Komponenten stehen im Test ohne Seitenrahmen).
- `provideTestTranslations()` in `src/testing/translations.ts` lädt die echten deutschen Texte, damit Tests die angesagten Namen prüfen.
- `src/testing/` ist vom App-Build ausgeschlossen.

Beim Hinzufügen der Pakete hat pnpm `js-tokens` von 10.0.1 auf 10.0.0 zurückgesetzt, weil 10.0.1 jünger als 7 Tage ist (ADR 0002). Beide Versionen erfüllen die Bereiche; die nächste Auflösung hebt wieder an.
