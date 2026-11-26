# ADR 0013: PWA-Grundlage mit eigenem Service Worker

- Status: angenommen
- Datum: 24.11.2026
- Aufgabe: #38 (Schritt 15 von 115), Epic #4 Designsystem
- Anforderungen: FA-PWA-01, FA-PWA-02 · NFA-09
- Bezug: ADR 0006 (CSP mit Nonce), ADR 0011 (Statuszeile), docs/02 §3.6, §4.4 · docs/04 §9 · docs/07 1.1 · LOCALlift `src/sw.ts`

## Entscheidung

### Service Worker ohne Bibliothek

Das Issue empfiehlt Workbox mit `workbox-build` und esbuild. Wir schreiben den Service Worker selbst (`frontend/src/sw/sw.ts`, rund 100 Zeilen), weil wir nur Vorab-Cache, Navigation und Update brauchen:

- `workbox-build` zieht Rollup, Babel und Terser mit mehreren Dutzend Paketen in die Lieferkette (ADR 0002). Das ist für drei Aufgaben zu viel.
- esbuild ist nur indirekt über `@angular/build` vorhanden. Ein direkter Aufruf wäre eine versteckte Abhängigkeit. TypeScript liegt ohnehin vor.
- Synchronisation (#50), Web Push, Benachrichtigungsaktionen und Share Target (#63) brauchen ohnehin eigenen Code. Workbox-Module können später einzeln dazukommen, wenn eine Aufgabe sie wirklich braucht.

Der Pfad weicht vom Issue ab (`src/main/webapp/sw.ts`), weil das Frontend unter `frontend/` liegt (ADR 0001).

### Build

`pnpm build` ruft nach `ng build` das Skript `tools/sw-build.mjs` auf. Es läuft in drei Schritten:

1. Es prüft `sw.ts` mit eigener `tsconfig` (Lib `WebWorker`) und übersetzt die Datei.
2. Es setzt die Liste der vorab zu speichernden Dateien ein und schreibt `sw.js` in die Ausgabe.
3. Die Version ist eine Prüfsumme über alle Dateien und ihre Prüfsummen. Jede geänderte Datei ergibt also eine neue Version.

Vorab gespeichert werden `index.html`, alle JS- und CSS-Dateien (also auch alle Lazy-Chunks, nicht nur das Training), Schriften, Übersetzungen aller Bereiche, Symbol-Sprite, Logo, Manifest und das 192er-Icon. Das sind zurzeit rund 770 kB. Nicht gespeichert werden PNG-Icons außer dem 192er, `favicon.ico` und die Lizenzliste.

`pnpm start` registriert keinen Service Worker (`SERVICE_WORKER_ENABLED`).

### Verhalten

| Anfrage | Verhalten |
|---|---|
| Navigation | Erst das Netz mit 3 s Zeitlimit, danach die gespeicherte `index.html`. Online gibt es so immer eine frische CSP-Nonce (ADR 0006). Offline läuft die gespeicherte Antwort mit ihrer eigenen, passenden Nonce. Die gespeicherte `index.html` startet auch bei Serverfehlern (5xx) und wenn die Antwort des Netzes Skripte oder Stile lädt, die nicht zur aktiven Version gehören (der Server hat schon eine neuere Version). Sonst liefe neuer Code mit den gespeicherten Übersetzungen und Symbolen der alten Version, und die neue Version wäre ohne Bestätigung aktiv. |
| Gespeicherte Datei | Aus dem Cache der aktiven Version, sonst aus dem Netz |
| `/api`, `/oauth2`, `/login`, `/logout`, `/management`, `/error`, fremde Ursprünge, alles außer GET | Nicht angefasst. API-Antworten speichert die lokale Datenhaltung (#49), nicht der Service Worker. |

Eine Installation, bei der eine Datei fehlt, bricht ab. Eine halbe Version wird nie aktiv.

### Update (Lehre aus LOCALlift)

- Der Service Worker ruft `skipWaiting` nur auf die Nachricht `SKIP_WAITING` der Seite auf.
- `PwaUpdateService` registriert `/sw.js` mit `updateViaCache: 'none'`. Er prüft beim Start, beim Zurückkehren in den Vordergrund und stündlich auf eine neue Version.
- Wartet eine neue Version, zeigt die Statuszeile „Neue Version verfügbar · Neu laden“.
- „Neu laden“ führt zuerst alle Hooks aus `beforeActivate()` aus. #49 meldet dort an, dass die Warteschlange gesichert ist und Migrationen vorbereitet sind. Wirft ein Hook, bleibt die alte Version aktiv, und ein Hinweis bittet um einen neuen Versuch.
- Erst danach aktiviert die Seite die neue Version und lädt neu.
- Die Seite lädt nur nach eigener Bestätigung neu. Übernimmt der Service Worker die Seite beim ersten Besuch, bleibt sie still.
- Aktiviert ein anderer Tab die neue Version, lädt die Seite ebenfalls nicht von selbst neu. Ihre alten Dateien sind dann aber aus dem Cache entfernt. Deshalb bleibt der Hinweis stehen, und „Neu laden“ führt die eigenen Hooks aus und lädt danach neu.

### Manifest und Installation

- `public/manifest.webmanifest` enthält:
  - `id`, `scope` und `start_url` jeweils `/`
  - `display: standalone` und `orientation: any`. Das Issue nennt Hochformat als bevorzugt. Das Manifest kennt aber keine Vorliebe, sondern nur eine Sperre. Eine Sperre auf Hochformat schlösse in der installierten App das Querformat aus, das docs/04 für Smartphone und Tablet vorsieht (Training im Querformat, `TabletTraining`). Die Oberfläche ist deshalb für Hochformat gestaltet, dreht aber mit.
  - als Farben den Grund des dunklen Designs (Standard)
  - die Icons aus #33 als `any` und `maskable`
- `tools/manifest.test.mjs` prüft Pflichtfelder, Farben gegen `tokens.scss` und die Größen der Icons.
- Das Share Target folgt in #63.
- `InstallService` fängt `beforeinstallprompt` früh ab. `gp-install-hint` zeigt je nach Gerät und Zustand:
  - wo der Browser die Installation anbietet: einen eigenen Knopf
  - auf iOS außerhalb der installierten App: eine Anleitung („Teilen“, „Zum Home-Bildschirm“, „Hinzufügen“)
  - in der installierten App: nichts
- Der Hinweis steht in `Willkommen` und in `Einstellungen`. In den Einstellungen nennt er zusätzlich, ob die App installiert ist oder nur das Browsermenü hilft.

### Server

`StaticCacheFilter` setzt `Cache-Control` vor der Vorgabe von Spring Security (`no-store`):

| Dateien | Cache-Control |
|---|---|
| Dateien mit Hash im Namen (`main-…`, `chunk-…`, `styles-…`, `media/…`) | `max-age=31536000, public, immutable` |
| Übrige Dateien (`sw.js`, Manifest, Schriften, Übersetzungen, Symbole) | `no-cache` |
| `index.html` und App-Pfade | `no-store` über `SpaWebFilter`, wegen der Nonce. Das ist strenger als das im Issue genannte `no-cache`. |

Außerdem ist `webmanifest` als `application/manifest+json` eingetragen.

## Prüfung

- `tools/sw.test.mjs` führt das übersetzte `sw.js` in einer nachgebauten Service-Worker-Umgebung aus und prüft:
  - Vorab-Cache und abgebrochene Installation
  - kein selbstständiges Aktivieren
  - Aufräumen alter Versionen
  - Start ohne Netz, auch bei tiefen Links
  - gespeicherte Shell bei Serverfehlern und bei einer neueren Version auf dem Server
  - keine Eingriffe bei API und Anmeldung
- `pwa-update.service.spec.ts` prüft den Update-Ablauf mit offener Warteschlange. Schlägt das Sichern fehl, bleibt die alte Version aktiv. Erst nach erfolgreicher Sicherung wird gewechselt.
- `StaticCacheFilterTest` und `StaticFilesIT` prüfen die Header.
- Von Hand geprüft am laufenden Server mit Chromium (Playwright):
  - `Page.getInstallabilityErrors` meldet keine Fehler.
  - Im Offline-Modus starten alle Bereiche mit Rahmen.
  - Eine neu gebaute Version erscheint als Hinweis und ist nach „Neu laden“ aktiv.
- Lighthouse hat seit Version 12 keine PWA-Kategorie mehr. Die Installierbarkeit prüft deshalb Chromium direkt.

## Folgen

- Jede neue Bereichsdatei landet automatisch im Vorab-Cache.
- Wächst der Cache deutlich, etwa durch Übungsanimationen, begrenzt eine spätere Aufgabe die Vorab-Liste auf das Nötigste und lädt den Rest bei Bedarf.
- #49 muss einen Hook mit `beforeActivate` anmelden, bevor die Warteschlange Daten hält.
- Offline schlägt der Abruf `/api/account` fehl. Den Umgang damit regeln #42 und #49.
