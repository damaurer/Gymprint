# ADR 0007: Designsystem mit Tokens, Schriften und Designs

- Status: angenommen
- Datum: 24.11.2026
- Aufgabe: #32 (Schritt 9 von 115), Epic #4 Designsystem
- Anforderungen: NFA-01, NFA-07, TNFA-09 · E-10, E-41
- Bezug: docs/04 §2, §3, §8 · Canvas-Artboards `Stil` und `Tokens` · ADR 0002 (neue Pakete), ADR 0006 (CSP)

## Entscheidung

### Eine Token-Quelle

`frontend/src/styles/tokens.scss` ist die einzige Stelle mit festen Gestaltungswerten. Sie ersetzt `tokens.css` aus #25 (gleiche Werte, abgeglichen mit den Artboards `Stil` und `Tokens`; Abweichungen gab es keine). Die Kopie `klickdummy/assets/gymprint-tokens.css` bleibt für den Klickdummy und wird nur über dessen Build-Skript gepflegt.

- **Designs:** Die Farben und Leuchteffekte stehen in zwei Mixins, `dark-theme` (vollständig) und `light-theme` (nur Abweichungen). Daraus entstehen `:root` und `[data-theme='dark']` (dunkel, Grundzustand), `[data-theme='light']` sowie `@media (prefers-color-scheme: light)` für `:root:not([data-theme='dark'])`. Systemwahl und ausdrückliche Wahl kommen so aus derselben Quelle. Die Einstellung in #37 setzt nur `data-theme` an `<html>`. Weil der Selektor an jedem Element greift, zeigt die Musterseite beide Designs nebeneinander.
- **SCSS statt CSS:** nur für die Mixins und die Haltepunkte; ausgeliefert werden weiterhin CSS-Variablen (`--gp-*`).
- **Neue Tokens** gegenüber #25, alle aus Werten des Artboards `Stil` bzw. `gp.css`: `--gp-glow-action-strong`, `--gp-glow-ai-soft`, `--gp-glow-ai-strong` (Atmen), `--gp-flow-gradient` (Lichtfluss), `--gp-dots` (Punktraster), `--gp-content-max` (1440 px, docs/04 §3), `--gp-mask-opaque` (Maske des Lichtrings). `--gp-page-margin` wechselt ab 600 px auf 24 px und ab 1200 px auf 32 px.

### Haltepunkte

`styles/_breakpoints.scss` mit `$medium` (600 px), `$large` (900 px), `$xlarge` (1200 px) und dem Mixin `from()`. SCSS-Variablen, weil Medienabfragen keine CSS-Variablen lesen. Komponenten binden sie mit `@use 'breakpoints' as bp;` ein (`stylePreprocessorOptions.includePaths`).

### Schriften

Space Grotesk (Kennzahlen, Titel) und Inter (Text) als variable WOFF2-Dateien aus `@fontsource-variable/space-grotesk` und `@fontsource-variable/inter` 5.3.0.

| Prüfung | Ergebnis |
|---|---|
| Lizenz | SIL OFL 1.1, Auslieferung im eigenen Build erlaubt |
| Pflege | Fontsource, regelmäßige Veröffentlichungen; 5.3.0 vom 19.07.2026 |
| Größe | `angular.json` kopiert nur vier Dateien nach `/fonts`: Latin (Inter 48 KB, Space Grotesk 22 KB) und Latin Extended (85 KB, 19 KB). Andere Teilmengen und Schnitte bleiben draußen. |
| Installationsskripte | keine |

Eigene `@font-face`-Regeln in `styles/_fonts.scss` mit `font-display: swap` und `unicode-range`. `index.html` lädt die beiden Latin-Dateien vorab; Latin Extended lädt der Browser nur, wenn ein Zeichen daraus vorkommt. Variable Schriften statt einzelner Schnitte, weil das Design Inter in 400 bis 700 und Space Grotesk in 500 bis 700 nutzt. Kein Fremd-CDN; `font-src 'self'` der CSP bleibt.

### Licht und Bewegung

`styles/_effects.scss` setzt die Effekte aus `Stil` als Klassen um: `gp-ring` (Lichtring), `gp-glow` und `gp-glow-ai` (Atmen), `gp-flow` (Lichtfluss), `gp-pulse` (Puls), `gp-dots`, außerdem `gp-num` (tabellarische Ziffern) und `gp-sr-only`. Farben, Dauer und Takt kommen aus den Tokens.

Bei `prefers-reduced-motion: reduce` werden alle `--gp-glow-*` und `--gp-motion-*` zu `none` bzw. `0ms`, und eine globale Regel hält Animationen und Übergänge an. `gp-glow` und `gp-glow-ai` zeigen dann eine statische Farbmarkierung (docs/04 §3). Der Lichtring bleibt als ruhender Rahmenverlauf sichtbar.

### Reset und Grundstile

`styles/_reset.scss` ist ein kleines eigenes Reset (Box-Modell, Abstände, Medien, Formularschrift). `styles/_base.scss` setzt Grund, Text, Links, Fokusrahmen und Auswahl über Tokens. Kein CSS-Framework.

### Kontrasttest

`frontend/tools/contrast.test.mjs` (Node-Testrunner, `pnpm test:tokens`, Teil von `pnpm test:ci` und damit von Maven-Build und CI) liest beide Mixins aus `tokens.scss` und prüft nach WCAG 2.2:

| Mindestkontrast | Paare |
|---|---|
| 4,5:1 | Text, Zweit- und gedämpfter Text sowie Aktions-, KI-, Hinweis- und Fehlertext auf Grund, Fläche und getönter Fläche; Text auf Bedienflächen; `on-action` auf Aktions- und Hinweisfläche; farbiger Text auf seiner Tönung |
| 3:1 | KI- und Fehlerfarbe als Symbol, Rahmen oder Fläche auf Grund und Fläche |
| 7:1 | `text-strong` (Kennzahlen im Training) auf Grund und Fläche |

Alle 34 Paare bestehen in beiden Designs (68 Prüfungen). Ein Test stellt außerdem sicher, dass das helle Mixin kein Token einführt, das im dunklen fehlt.

Bewusst nicht als Paar geprüft, weil die Verwendung das nicht verlangt:
- `color-action` als Fläche im hellen Design (2,2:1 zum Grund): Die Aktion trägt immer eine Beschriftung in `on-action` (8,0:1), ihre Fläche muss sich nach WCAG 1.4.11 nicht selbst abheben.
- `chart-*` (hell 2,4:1): Diagramme haben laut Token-Datei immer Legende und Beschriftung.
- `action-text` auf `control` im hellen Design (4,1:1): Das Design sieht diese Kombination nicht vor. Wird sie gebraucht, braucht es zuerst einen dunkleren Wert im Canvas.
- `color-notice` als Fläche im hellen Design (1,5:1 zum Grund): wie `color-action` nur Fläche hinter `on-action` (11,8:1); als Text und Symbol dient `notice-text` (5,4:1).
- `color-ai-working` im hellen Design (2,6:1 zum Grund): Der Zustand „KI arbeitet“ steht immer zusätzlich als Text da. Ein Symbol allein in dieser Farbe reicht nicht (WCAG 1.4.11); dafür braucht es zuerst einen dunkleren Wert im Canvas.

Im dunklen Design erreichen alle Farben auf Grund, Fläche und Bedienfläche mindestens 3:1.

### Musterseite

`/design` (ohne Anmeldung, ohne Daten) zeigt Farben mit den berechneten Werten, Schriften, Abstände, Rundungen und Effekte nebeneinander in dunkel und hell.

### Stylelint

`stylelint` 18.0.0 mit `postcss-scss` 4.0.9 (MIT, aktiv gepflegt, nur Entwicklungsabhängigkeit) verbietet feste Farbwerte außerhalb von `tokens.scss`: `color-no-hex`, `color-named: never` und `function-disallowed-list` für `rgb`, `rgba`, `hsl`, `hsla`, `hwb`, `lab`, `lch`, `oklab`, `oklch` und `color`. `color-mix()` bleibt erlaubt, solange es nur Tokens mischt. `pnpm lint` ruft `pnpm lint:styles` für alle SCSS-Dateien auf; `tools/stylelint.test.mjs` (in `pnpm test:tokens`) prüft, dass die Regeln greifen, und wendet sie zusätzlich auf die Inline-Stile der Komponenten an. Die erste Installation scheiterte an der Wartezeit aus ADR 0002 (`@csstools/css-calc` 3.4.4), deshalb kam die Regel einen Tag später ohne Ausnahme hinzu.
