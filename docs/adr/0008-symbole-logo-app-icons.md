# ADR 0008: Symbole, Logo und App-Icons

- Status: angenommen
- Datum: 24.11.2026
- Aufgabe: #33 (Schritt 10 von 115), Epic #4 Designsystem
- Anforderungen: FA-PWA-01 · NFA-07 · E-41
- Bezug: ADR 0007 (Tokens), docs/02 §4.4, docs/04 §2 · Canvas-Artboard `Logo` und alle Screens

## Entscheidung

### Symbole als SVG-Sprite

- **Quelle:** `frontend/src/icons/<name>.svg`, je Symbol eine Datei auf dem Raster 24 × 24. Die Pfade stammen unverändert aus den Screens des Canvas (Klickdummy). Strich, Enden und Ecken legt `gp-icon` einheitlich fest: Strich 1,8, runde Enden und Ecken. Gefüllte Formen (z. B. `play`, `more-vertical`) tragen `fill="currentColor" stroke="none"`. Andere Farben sind nicht erlaubt.
- **48 Symbole.** Im Entwurf gab es einige Doppelungen mit leicht abweichender Geometrie. Sie sind jeweils auf ein Symbol zusammengeführt: `check`, `chevron-right`, `arrow-right`, `play`, `trophy` und `mic`. `backspace` lag im Entwurf auf 26 × 20 und ist auf 24 × 24 übertragen.
- **Bau:** `frontend/tools/icons.mjs` prüft jede Datei und baut daraus `public/icons/sprite.svg` (ein `<symbol>` je Symbol, nicht eingecheckt). Es schreibt außerdem `src/app/shared/icon/icon-names.ts` (Typ `IconName`, eingecheckt). Das Skript läuft vor `pnpm start` und `pnpm build`. Eine Prüfsumme des Sprites hängt als `?v=` an der URL, damit geänderte Symbole nicht aus dem Cache kommen.
- **Kein SVGO:** Die Pfade sind schon minimal. Die Prüfung im Skript lässt nur `path`, `circle` und `rect` mit Geometrie-Attributen zu. SVGO würde ein zusätzliches Paket mit großem Abhängigkeitsbaum bringen und hätte hier nichts zu kürzen. Kommen später Symbole aus anderen Quellen, wird es neu bewertet.
- **Keine Symbolschrift und keine externen Quellen.** Das Sprite liegt unter `/icons/` im eigenen Build.

### `gp-icon`

`<gp-icon name="home" />` ist dekorativ und bekommt `aria-hidden`. `<gp-icon name="close" [label]="…" />` wird ein Bild mit Namen (`role="img"`, `aria-label`). Farbe über `currentColor`, Größe über `--gp-icon-size` (Standard 24 px), Strichstärke über `--gp-icon-stroke`.

### Logo

`gp-logo` enthält die Bildmarke „Der Abdruck“ als eingebettetes SVG mit `currentColor`. `compact` zeigt die Variante mit drei Bögen für 16 px. Der Name ist „Gymprint“; mit `decorative` ist die Marke für Screenreader verborgen. Als Dateien liegen `public/brand/logo-dark.svg` (Cyan) und `logo-light.svg` (#007A8F) vor, etwa für das Keycloak-Theme. Laut Artboard gehört das Leuchten zur App und nicht zur Marke, deshalb zeigen Icons und Dateien die Marke ohne Schein.

### App-Icons

`frontend/tools/app-icons.mjs` rendert die Icons nach dem Artboard `Logo` mit Chromium (Playwright). Es läuft nur, wenn sich die Marke ändert; die Ergebnisse sind eingecheckt.

| Datei | Größe | Gestaltung |
|---|---|---|
| `icons/icon-192.png`, `icon-512.png` | 192, 512 | Verlauf, Rundung 22,5 %, Marke 60 % |
| `icons/icon-maskable-192.png`, `-512.png` | 192, 512 | randlos, Marke 47,5 % innerhalb der sicheren Zone (Kreis mit 80 % Durchmesser) |
| `icons/apple-touch-icon.png` | 180 | randlos deckend (iOS rundet selbst) |
| `icons/badge-72.png` | 72 | einfarbig weiß auf transparent für Android-Benachrichtigungen |
| `favicon.ico` | 16, 32, 48 | Kachel in Flächenfarbe, 16 px mit drei Bögen |
| `favicon.svg` | Vektor | Kachel wie im Klickdummy |

Ein eigenes Skript statt `@vite-pwa/assets-generator`, weil dieses `sharp` mit Installationsskript und nativen Binärdateien mitbringt (ADR 0002). Das Manifest folgt in #38.

### Prüfung

- `tools/icons.test.mjs`:
  - Raster- und Farbregel, auch mit Negativfällen.
  - Abgleich mit `icon-names.ts`.
  - Jedes 24-px-Symbol aus `klickdummy/screens` ist im Sprite oder ausdrücklich zusammengeführt.
  - Keine Schaltfläche und kein Link in den Templates besteht nur aus einem Symbol ohne Namen (`aria-label`, `aria-labelledby` oder `gp-icon` mit `label`).
- `tools/app-icons.test.mjs`:
  - Größen aller PNGs.
  - Maskierbare Icons: randlos deckend, jedes Pixel der Marke liegt in der sicheren Zone.
  - Badge rein weiß.
  - Größen im ICO.
- Beide laufen in `pnpm test:ci` (`pnpm test:icons`).
- Die Musterseite `/design` zeigt alle Symbole mit Namen und das Logo in dunkel und hell.

### Lizenz

Symbole, Logo und App-Icons sind eigene Gestaltung aus Claude Design; vermerkt wird das in „Über Gymprint“ (#55).
