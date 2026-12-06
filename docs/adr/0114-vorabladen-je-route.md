# ADR 0114: Vorabladen je Route und schlanker Start

- Status: angenommen; ergänzt durch ADR 0116 (#280: Daten der Seite vorladen, Ziel jetzt auf allen Seiten erreicht)
- Datum: 05.12.2026
- Aufgabe: #278 (Folge von #258)
- Anforderungen: TNFA-01 · NFA-02
- Bezug: ADR 0011 (App-Rahmen) · ADR 0012 (Sprache) · ADR 0013 (Service Worker) · ADR 0024 (lokale Datenbank) · ADR 0099 (Leistung) · ADR 0113 (Erster Seitenaufbau)

## Kontext

Nach #258 lagen angemeldete Bildschirme im Leistungstest (`frontend/e2e/performance.e2e.ts`, gedrosselt wie Lighthouse „mobile“) bei 2,8 bis 4,4 s. Die Zeitachse zeigte drei Ursachen: Die Chunks einer Seite kamen erst in Wellen nach dem Start von `main.js` (jede Welle 150 ms Latenz über HTTP/1.1), Spring lieferte vorab komprimierte Dateien als gzip statt Brotli aus (Chrome nennt `gzip` vor `br`), und `main.js` enthielt Hintergrunddienste des Rahmens, die beim ersten Bild niemand braucht.

## Entscheidung

- **Vorabladen je Route im HTML** (`tools/route-preload.mjs`, `RoutePreloads`): Der Build liest die Routen aus dem Quelltext (`loadComponent`/`loadChildren`, `withAreaTranslations`, `signedInGuard`) und ordnet über `ng build --stats-json` jeder Route ihre Chunks samt statischer Importe zu, ohne die von `main`. Die Liste liegt als `route-preload.json` neben `static/` (nicht öffentlich, nicht im Service Worker). Für angemeldete Personen setzt `SpaWebFilter` in `index.html`: `main.js` als `modulepreload` mit `fetchpriority="high"` (es steht im Körper und würde sonst hinter allen Chunks angefordert), `GET /api/account` und `/api/account/consent` sowie Grund- und Bereichstexte als `preload as=fetch crossorigin` (gleicher Cache-Eintrag wie `fetch` der App) und die Chunks der Seite als `modulepreload` mit `fetchpriority="low"`. Gäste bekommen nichts davon; `/index.html` für den Service Worker bleibt unverändert. Die Hinweise sind keine Sicherheitsfunktion.
- **Sprache für den Server:** `PreferencesService` legt die Gerätesprache zusätzlich im Cookie `gymprint-lang` ab (ein Jahr, `SameSite=Lax`, nur die Sprache), damit `RoutePreloads` die richtigen Texte vorlädt; ohne Cookie gilt die erste Angabe von `Accept-Language`, Deutsch lädt immer mit.
- **Brotli zuerst:** `StaticCacheFilter` stellt bei App-Dateien `br` in `Accept-Encoding` nach vorn (außer `br;q=0`), weil Spring die erste passende Kodierung nimmt. `tools/precompress.mjs` schreibt neben `.gz` auch `.br`, nun auch für Übersetzungen und SVG. `main.js` sinkt so von 213 auf 184 KB.
- **Schriften nach der ersten Seite:** Die `@font-face`-Regeln stehen in `fonts.css` (eigenes Bundle ohne Einbindung, `src/font-faces.scss`), `provideFonts` hängt es an, sobald `FirstRenderService.done` gilt; steuert der Service Worker die Seite, sofort. Bis dahin zeigt die Systemschrift den Text.
- **`FirstRenderService.done` nach Netzruhe:** erst nach der ersten Navigation und 300 ms ohne offene Anfrage (`NetworkActivity`, Interceptor), dann im Leerlauf; Rückfall nach 6 s. Die Übernahme der Gerätezeitzone (`adoptDeviceTimeZone`) wartet auf `whenDone`.
- **Schlanker Start:** Hintergrundarbeit des Rahmens (aktuelles Gym, Trainer, Kontrahenten, Übungsvorschläge, Programmvorschläge) lädt `layout/shell-background.ts` nach der ersten Seite nach. `EXERCISE_USAGE` und die Entitätsnamen des Trainings liegen in eigenen Dateien (`core/exercises/exercise-usage.ts`, `core/workout/workout-entities.ts`), damit `main` nicht die Übungs- und Trainingslogik mitzieht. `LocalDb` deklariert nur Versionen mit `upgrade` und die letzte (`declaredVersions`), Dexie gleicht das Schema selbst ab. Initiales JavaScript sinkt von 208,5 auf 169,8 KB gzip.

- **Erstbefüllung löscht nichts:** `SyncService.loadSnapshot` entfernt lokale Datensätze, die der Snapshot nicht enthält, nur noch auf einem Gerät mit früherem Stand (Folge-Nummer vorhanden) und beim Neuladen nach Wiederherstellung oder 410. Beim ersten Mal liegt lokal nur, was Seiten schon online gelesen haben (Geräte oder Verlauf eines Gyms außerhalb des Spiegels); seit die Seite vor dem Snapshot fertig ist, verschwand das sonst wieder.

## Verworfen

- **HTTP/2 als Lösung:** Probe über Caddy (#258) kaum besser; die Drosselung begrenzt die Bandbreite, nicht die Zahl der Verbindungen.
- **Seiten-Chunks ohne Vorabladen, nur `main.js` zuerst:** wieder Wellen nach dem Start, `/gyms/:id` und `/workout` langsamer als vorher.
- **Synchronisations-Snapshot oder Dashboard im HTML vorladen:** braucht Zeitzone bzw. Stand des Geräts in der URL und lädt bei warmem Spiegel umsonst. (Mit #280 doch umgesetzt, Zeitzone und Stand kommen als Cookies, siehe ADR 0116.)
- **`Temporal` statt `Intl` für die Zeitzone:** spart die Zeitzonenabfrage, die Initialisierung von ICU kommt mit dem ersten Zahlenformat trotzdem.

## Folgen

- Gemessen (Sandbox, mehrere Läufe): `/welcome` 1,7 s; `/plans` 2,0–2,1 s, `/history` 1,9–2,0 s, `/nutrition` 2,1–2,3 s, `/coach` 2,2–2,5 s; `/` 2,9–3,2 s, `/workout` 2,8–2,9 s, `/gyms/:id` 2,9 s; TBT überall unter 200 ms. `PROVISIONAL` enthält nur noch `/`, `/workout`, `/gyms/:id` und `/coach` (streut bis an die Grenze).
- Der Rest ist Bandbreite: `main.js` (148 KB br) und die Seiten-Chunks (`/workout` 128 KB, `/gyms/:id` 92 KB, `/` 67 KB) teilen sich 1,6 Mbit/s. Die Startseite wartet zusätzlich auf `GET /api/dashboard`. Weiter ginge es nur über weniger Bytes je Seite (`@defer` für Teile unterhalb des sichtbaren Bereichs) oder Daten der Seite im HTML.
- Neue Routen brauchen nichts Zusätzliches: `route-preload.mjs` liest sie beim Build. Eine Ladefunktion ohne `import('…')`-Literal erkennt es nicht; die Seite lädt dann wie früher in Wellen. Fehlt zu einem Import die Ausgabedatei, bricht der Build ab.
- Ein Cookie mehr (`gymprint-lang`), ohne Personenbezug.
