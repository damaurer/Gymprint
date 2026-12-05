# ADR 0014: End-to-End-Tests, Barrierefreiheit im Browser und Leistungsbudget

- Status: angenommen
- Datum: 24.11.2026
- Aufgabe: #39 (Schritt 16 von 115), Epic #4 Designsystem
- Anforderungen: TNFA-01, TNFA-10 · NFA-07, NFA-09
- Bezug: ADR 0002 (pnpm-Lieferkette), ADR 0004 (CI), ADR 0009 (axe in Komponententests), ADR 0013 (Service Worker), docs/02 §2, §5 · docs/04 §9, §10

## Entscheidung

### Playwright

- `@playwright/test` 1.65.1 und `@axe-core/playwright` 4.14.0 (Apache 2.0 bzw. MPL 2.0, nur Entwicklung, zusammen vier Pakete ohne Installationsskripte).
- Tests liegen unter `frontend/e2e/` als `<bereich>.e2e.ts` und nutzen `test` aus `e2e/fixtures.ts`. Spätere Aufgaben ergänzen dort ihre Tests.
- Projekte für alle drei Geräteklassen und Engines:

  | Projekt | Gerät |
  |---|---|
  | `phone-chromium`, `phone-webkit` | Pixel 7, iPhone 14 |
  | `tablet-chromium`, `tablet-webkit` | Galaxy Tab S4, iPad (7. Generation) |
  | `desktop-chromium`, `desktop-firefox`, `desktop-webkit` | Desktop |

- Die Breitenprüfung (320, 390, 600, 900, 1200 und 1440 px, kein waagerechtes Scrollen) läuft einmal in Desktop-Chromium.
- Die Tests laufen gegen die gebaute App, nicht gegen `ng serve`, damit Service Worker, CSP und Cache-Header mitgeprüft werden. Lokal mit `pnpm build` und `pnpm e2e`: Läuft das Backend schon, wird es mitbenutzt, sonst startet Playwright `./mvnw spring-boot:run`.
- Die CI startet die Compose-Dienste und das Jar mit Profil `dev`.
- Das Projekt `setup` meldet `sportler1` einmal über Keycloak an und speichert den Zustand unter `target/e2e/.auth/`, also nie im Repository. Tests nutzen ihn mit `test.use(signedIn)`.
- Hilfen:
  - `context.setOffline()` mit `waitForServiceWorker()` für Offline-Tests
  - `secondDevice()` für ein zweites Gerät
  - `page.clock` für die Uhrzeit
  - `focusOrder()` für Tastaturdurchläufe
- Im Fehlerfall entstehen Trace, Screenshot und (in der CI) Video. Sie landen mit dem HTML-Bericht im Artefakt `e2e-berichte`.

### Barrierefreiheit im Browser

- `expectAccessible(page)` prüft mit axe nach WCAG 2.2 A/AA, einmal im hellen und einmal im dunklen Design. Bewegung ist dabei reduziert.
- Eine automatische Fixture prüft nach jedem erfolgreichen Test die zuletzt besuchte Seite der App. Seiten anderer Herkunft, etwa Keycloak, sind ausgenommen. Abschalten geht nur mit `test.use({ a11yAfterEach: false })` und Begründung.
- `a11y.e2e.ts` belegt, dass ein absichtlicher Verstoß (Bild ohne Alternativtext) den Test scheitern lässt.
- Der erste Lauf fand einen echten Fehler: In der Seitenleiste lautete der Name der KI-Schaltfläche „KI-Trainer, bereit“, sichtbar stand aber „KI-Trainer bereit“ (WCAG 2.5.3, `label-content-name-mismatch`). Der Eintrag nennt jetzt genau den sichtbaren Text. Die runde Schaltfläche behält „KI-Trainer, bereit“ (ADR 0011).

### Leistungsbudget

- **Bundle:** `tools/bundle-budget.mjs` (`pnpm budget`, im CI-Job Frontend) misst das initiale JavaScript gzip-komprimiert. Initial ist, was `index.html` lädt oder per `modulepreload` vorab holt.
  - Über 250 KB bricht der Job ab.
  - Der Bericht mit allen nachgeladenen Chunks steht in der Zusammenfassung des Laufs und ersetzt den bisherigen Größenbericht.
  - Stand: rund 93 KB.
- **Angular-Budgets:** gelten für die unkomprimierte Größe. Die Warnung kommt bei 500 kB, der Abbruch bei 800 kB, das entspricht ungefähr 250 KB gzip. Damit ist die Warnung aus ADR 0011 erledigt.
- **Kompression:** Spring Boot komprimiert jetzt HTML, CSS, JavaScript, SVG und das Manifest. JSON bleibt bewusst unkomprimiert, damit API-Antworten nicht für BREACH angreifbar werden. Das allein senkte den LCP der Willkommensseite in der Messung von rund 3,0 auf 1,8 s.
- **Service Worker:** Er registriert sich erst nach dem `load`-Ereignis, damit der Vorab-Cache (ADR 0013) nicht mit dem ersten Bild um die Leitung konkurriert.

### Ladezeit statt Lighthouse CI

Das Issue sieht Lighthouse CI vor. `@lhci/cli` 0.16 scheitert an der Vertrauensprüfung von pnpm: Bei `chromium-bidi` (über `lighthouse` und `puppeteer-core`) meldet sie eine Herabstufung des Herausgebers. Version 0.15 bringt sechs Schwachstellen der Stufe „hoch“ mit, und `pnpm audit` bricht ab. Beides aufzuweichen widerspricht ADR 0002.

Deshalb misst `e2e/performance.e2e.ts` nur im Projekt `phone-chromium` selbst. Die Drosselung entspricht Lighthouse „mobile“: vierfach langsamere CPU, 150 ms Latenz, 1,6 Mbit/s. Jede Seite wird wie beim ersten Besuch geladen, ohne Service Worker und ohne Cache.

- **LCP:** aus `largest-contentful-paint`.
- **Total Blocking Time:** als Näherung für INP, aus den langen Aufgaben nach dem ersten Bild.
- **Grenzen:** LCP 2,5 s, TBT 200 ms. Bis #126 waren es Warnungen; seit #126 (ADR 0099) sind sie Pflicht, `E2E_PERF_STRICT=0` macht sie nur zum Nachmessen auf langsamen Rechnern wieder zu Warnungen. Gemessen werden `/welcome` sowie angemeldet `/`, `/workout`, `/plans`, `/history`, `/coach`, `/nutrition` und `/gyms/:id`; bis das Ziel angemeldet erreicht ist (#258, ADR 0113; #278, ADR 0114) mit vorläufigen Grenzen je Seite (`PROVISIONAL`).
- **Ergebnis:** steht in `target/e2e/performance-public.json` und `performance-signed-in.json`, im Artefakt und in der Zusammenfassung des Laufs.

Maurer hat diese Messung am 24.11.2026 statt Lighthouse CI bestätigt. Sollte Lighthouse später doch dazukommen, lässt sich die Messung austauschen; die Grenzen bleiben.

## Folgen

- Neue Bildschirme bekommen mindestens einen E2E-Test. axe prüft sie dann automatisch in beiden Designs.
- Der Job End-to-End ist noch kein Pflicht-Check im Branchschutz. Das kann Maurer mit #24 einstellen.
- In Umgebungen mit vorinstalliertem Chromium zeigt `E2E_CHROMIUM_PATH` auf dessen Programmdatei. Firefox und WebKit laufen dort nur, wenn sie installiert sind.
