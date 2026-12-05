# ADR 0099: Leistungs- und Lasttests

- Status: angenommen
- Datum: 02.12.2026
- Aufgabe: #126 (Schritt 103 von 115), Epic #20 Qualität, Betrieb und Start
- Anforderungen: TNFA-00, TNFA-01, TNFA-02, TNFA-03, TNFA-11, TNFA-15 · NFA-02, NFA-03
- Bezug: docs/betrieb/leistung.md (Lastprofil, Bedienung, Ergebnisse) · docs/03 B2, B4, B6 · ADR 0014 (Leistungsbudget im Browser) · ADR 0071 (Agentenlauf) · ADR 0082 (Nachtlauf) · ADR 0091 (Kontrahenten-Mitteilungen) · ADR 0096 (Produktionsumgebung) · ADR 0097 (Überwachung)

## Kontext

Die Zeitziele aus docs/01 §7 waren bis #125 nur einzeln belegt: Unit- und Integrationstests prüfen Korrektheit, das Leistungsbudget im Browser (ADR 0014) misst zwei Seiten und warnt nur. Ob die API bei 100 gleichzeitigen Personen unter 200 bzw. 300 ms bleibt, ob die Outbox der Kontrahenten bei 2.000 Verbindungen nachkommt, ob der Nachtlauf den Chat ausbremst und ob nach Stunden Speicher oder Verbindungen wachsen, war offen. Nach dem Start gab es außerdem keine Sicht auf die Ladezeiten echter Geräte.

## Entscheidung

### Werkzeug und Ort

- **k6** (Container `grafana/k6:1.4.2` per Digest) für die Szenarien, mit Schwellen als Code unter `tools/loadtest/k6/`. Rollen der virtuellen Personen in `roles.js`, Szenarien unter `scenarios/` (Mischung, Sync-Sturm, KI-Überlast und Ausfall, Stichprobe mit echtem Anbieter, Kontrahenten, Nachtlauf).
- **Node** (Container `node:24.21.0-alpine` per Digest) für alles, was keine Last ist: Konten, Anmeldung, Testdaten, Stubs, Auswertung (`tools/loadtest/loadtest.mjs`, `evaluate.mjs`). Ein Befehl `tools/loadtest/bin/gymprint-loadtest` bündelt beides und braucht auf dem Lastgenerator nur Docker.
- Der Lastgenerator läuft auf einer eigenen Maschine in Deutschland, nicht auf dem Zielserver. Steuerung der Stubs und Abfragen an Prometheus gehen per SSH-Tunnel.

### Maßgeblich ist die Messung am Server

`evaluate.mjs` fragt Prometheus aus #124 für das Zeitfenster des Laufs ab und prüft die Schwellen mit den Histogrammen der App. Für die Grenzen 200 und 300 ms hat `http.server.requests` eigene SLO-Buckets (`management.metrics.distribution.slo`), damit der Anteil darunter exakt ist statt interpoliert. Lesen ist `GET`, Schreiben `POST`/`PUT`/`PATCH`/`DELETE`, jeweils unter `/api/`; Ereignisströme (`…/events`) laufen absichtlich lange und zählen nicht. Die Werte des Generators (inklusive Netzweg) stehen zusätzlich in `results/*.k6.json`.

Für die KI misst `gymprint.ai.run.first-token` jetzt mit Tag `queued` (`yes`, wenn der Lauf länger als 500 ms auf einen Platz wartete) und einem SLO-Bucket bei 3 Sekunden: Das Ziel „erste Zeichen unter 3 s“ gilt für Läufe, die sofort einen Platz bekommen; wartende bekommen `queued` mit Position (TNFA-03).

### Daten und Anmeldung

- Testkonten `last-0001` … `last-0500` (E-Mail `…@loadtest.invalid`) legt das Skript über die Admin-API von Keycloak an; jede Person meldet sich einmal an, Sitzungscookie und XSRF-Token landen in `state/sessions.json` (chmod 600, nicht im Repository). Kein Lasttest geht durch die Anmeldung.
- Historie über den Import (`POST /api/account/import`, Format `gymprint-export`), erzeugt mit festem Startwert (`LOADTEST_SEED`, Vorgabe 126): zwei Jahre, jedes zwanzigste Konto fünf Jahre (wie #77), Pläne, Ernährung bei jedem zweiten Konto, Homegyms. Gleicher Startwert ergibt dieselben IDs; ein zweiter Lauf legt nichts doppelt an.
- Öffentliche Gyms (300, mit Geräten aus 12 Gerätedatensätzen) entstehen über die normalen Endpunkte bzw. die Warteschlange, Kontrahenten (20 Personen mit je 100) über den echten Kopplungsablauf, Push-Abonnements beim Push-Stub, aktive Programme über einen Erstvorschlag mit dem KI-Stub.

### Stubs statt echter Dienste

- **KI-Stub** (`stubs/ai-stub.mjs`): Mistral-kompatibel, eingetragen als eigene Region `loadtest` der Modellkonfiguration (#96); einstellbar sind Zeit bis zum ersten Token, Token je Sekunde, Länge, Anteil 429, Fehler, Ausfall und Werkzeugaufrufe. Strukturierte Ausgaben erzeugt er aus dem mitgeschickten JSON-Schema (IDs aus dem Prompt), sodass Verbindungstest, Pläne und Programmvorschläge die echte Prüfung durchlaufen. Gegen den echten Anbieter läuft nur `ai-sample` mit fester Anzahl von Läufen.
- **Push-Stub** (`stubs/push-stub.mjs`): nimmt Web Push an wie ein Push-Dienst, entschlüsselt mit den aus dem Startwert abgeleiteten Geräteschlüsseln (RFC 8291) und meldet je Mitteilung Laufzeit und Dubletten. Der Absender ist am Namen des Testkontos im Text erkennbar.
- Auf `staging` hängen beide im Netz `gymprint_app` und werden für die Dauer des Laufs in `egress.local.txt`, `GYMPRINT_PUSH_ALLOWEDHOSTS` und als Region freigegeben.

### Browser

Das Leistungsbudget aus ADR 0014 ist ab jetzt Pflicht (`E2E_PERF_STRICT=0` nur zum Nachmessen auf langsamen Rechnern) und misst zusätzlich angemeldet `/`, `/workout`, `/plans`, `/history`, `/coach`, `/nutrition` und `/gyms/:id`. Die angemeldeten Seiten verfehlen das Ziel gedrosselt deutlich (3,8 bis 5,3 s, Wasserfall aus Prüfungen und Lazy-Chunks); bis zur Behebung in #258 gelten je Seite vorläufige Grenzen knapp über den Messwerten, die nur sinken dürfen. So bricht der Test bei jedem Rückschritt ab, ohne bis dahin dauerhaft rot zu sein.

Übersetzungen liefert der Server vorab mit gzip komprimiert aus (`frontend/tools/precompress.mjs`, `spring.web.resources.chain.compressed`): Die Kompression des Servers bleibt für JSON aus (BREACH, ADR 0014), die Übersetzungen sind aber statisch und ohne Geheimnisse.

### Messung im Betrieb

Die App meldet LCP, INP und CLS (`core/performance/web-vitals.service.ts`) beim Seitenwechsel und beim Ausblenden an `POST /api/public/vitals`. Der Server verdichtet sie sofort zu Histogrammen `gymprint.web.vitals.*` mit den Tags `route` (erstes Segment der Route, IDs als `:id`, Unbekanntes als `other`) und `device` (`phone`, `tablet`, `desktop`). Keine Person, keine Sitzung, keine einzelnen Werte, keine Speicherung; unplausible Werte werden verworfen, die Ratenbegrenzung gilt je IP. Der Endpunkt liegt unter `/api/public/**`, weil die Startseite ohne Anmeldung zählt (CSRF gilt trotzdem). Dashboard „Gymprint Leistung“.

### Engpässe

PostgreSQL lädt `pg_stat_statements` (nur normalisierte Abfragen ohne Werte); Auswertung und JFR-Aufnahme während des Dauerlaufs beschreibt docs/betrieb/leistung.md. Jeder behobene Engpass bekommt einen Test oder eine Schwelle, offene stehen mit Messwert als Issue (#257 Änderungsfolge, #258 erster Seitenaufbau).

## Alternativen

- **Playwright für die Anmeldung** (Empfehlung im Issue): Ein Browser je Konto braucht für 500 Konten Minuten und Chromium auf dem Generator. Das Formular von Keycloak lässt sich mit `fetch` und einer Cookie-Dose genauso abschicken (PKCE und Weiterleitungen übernimmt der Server, BFF); das ist schneller und braucht nur Node. Die Anmeldung selbst ist durch die E2E-Tests abgedeckt.
- **Prometheus Remote Write aus k6** (Empfehlung im Issue): Prometheus hängt nur an internen Netzen und ist von außen nicht erreichbar (ADR 0097); ein Port oder eine Öffnung nur für Lasttests widerspricht der Härtung. Die Werte des Generators sind ohnehin nur Zusatzinformation; sie stehen als Zusammenfassung in `results/`. Die Abfragen der Auswertung gehen über den Datenquellen-Proxy von Grafana (vorhandener Tunnel auf 127.0.0.1:3000).
- **Lighthouse CI**: bereits in ADR 0014 durch die eigene Messung mit Playwright ersetzt; dabei bleibt es.
- **Programme über den Import**: Das Exportformat kennt keine Programme (sie entstehen nur über Vorschläge, ADR 0080). Deshalb legt der Generator sie über einen Erstvorschlag mit dem KI-Stub an.
- **Gatling oder JMeter**: schwerer auf dem Generator, Szenarien nicht in derselben Sprache wie der Client; k6 reicht für 200 virtuelle Personen bei Weitem.

## Folgen

- Ein Befehl erzeugt die Daten (`gymprint-loadtest prepare`), ein Befehl startet ein Szenario samt Auswertung (`gymprint-loadtest run <szenario>`, Exitcode 1 bei verfehlter Schwelle).
- `deploy/test/check.sh` prüft die Suite ohne laufende App (`tools/loadtest/test/check.sh`: Tests der Werkzeuge, `k6 inspect`, shellcheck, Compose).
- Der Kurzlauf (20 Personen, 5 Minuten) läuft wöchentlich und vor jedem Release auf `staging`, die volle Suite vor dem Start und danach quartalsweise. Auf der Produktion nur vor dem Start, mit Sicherung vorher und Wiederherstellung danach (#130).
- Die Messungen auf zwei realen Geräten (TNFA-00, TNFA-01, NFA-02), die Stichprobe mit dem echten Anbieter (NFA-03) und die volle Suite auf `staging` stehen noch aus; das Protokoll dafür steht in docs/betrieb/leistung.md.
- Die Datenschutzhinweise nennen die anonyme Messung der Ladezeiten (Nachtrag in #129).
