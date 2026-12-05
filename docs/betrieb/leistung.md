# Leistung und Lasttests

Belegt, dass Gymprint seine Zeitziele unter realistischer Last hält (#126, ADR 0099): API (TNFA-02), Ladezeit im Browser (TNFA-01, NFA-02), Erfassung im Training (TNFA-00), KI-Trainer (NFA-03, TNFA-03), Programmvorschläge (TNFA-11) und Kontrahenten-Mitteilungen (TNFA-15). Werkzeuge unter `tools/loadtest/`, Dashboard „Gymprint Leistung“ in Grafana.

## Lastprofil

Auslegung laut docs/03 B2: bis etwa 500 aktive Personen, davon 100 gleichzeitig. **Bitte im PR bestätigen** (Startwerte aus dem Issue):

| Anteil | Rolle (`k6/roles.js`) | Verhalten je Iteration |
|---|---|---|
| 60 % | `training` | Dashboard, Abgleich, Training mit 5 Übungen × 3 Sätzen; ein Satz alle 60 bis 120 Sekunden, jeder als Zwischenstand an `/api/sync/push`; Abschluss als Einheit, danach Dashboard |
| 20 % | `browse` | Dashboard, Statistik (4 Wochen bis alles, Verlauf einer Übung), Bestleistungen, Kalender, Gym-Ansicht oder Abgleich; Pause 5 bis 20 Sekunden |
| 10 % | `chat` | neue Unterhaltung, Ereignisstrom bis `done`; Pause 20 bis 60 Sekunden. Ohne KI-Stub (und ohne `LOADTEST_CHAT=on`) lesen diese Personen nur |
| 5 % | `gymCare` | „Stimmt das noch?“ an einem Gerät eines Lasttest-Gyms |
| 5 % | `rivals` | Kontrahenten-Übersicht und Verlauf |

„Standardlast“ für die KI heißt: die konfigurierte Parallelität der Modellkonfiguration ist ausgelastet, aber nicht überbucht.

## Testdaten

`gymprint-loadtest prepare` legt alles mit festem Startwert (`LOADTEST_SEED`, Vorgabe 126) an; ein zweiter Aufruf ergänzt nur, was fehlt.

| Was | Umfang | Wie |
|---|---|---|
| Konten | 500 (`LOADTEST_ACCOUNTS`), `last-0001` … `last-0500`, E-Mail `…@loadtest.invalid`, Name „Last 0001“ | Admin-API von Keycloak (`KC_CLIENT_ID`/`KC_CLIENT_SECRET` eines Dienstkontos mit `manage-users`, lokal `admin`/`admin` im Realm `master`) |
| Anmeldung | Sitzungscookie und XSRF-Token je Konto in `state/sessions.json` (chmod 600) | Formular von Keycloak per `fetch`, danach Zustimmung zu den Datenschutzhinweisen |
| Historie | 2 Jahre, jedes zwanzigste Konto 5 Jahre (wie #77), 2 bis 4 Einheiten je Woche mit Übungen aus dem Grundbestand, 3 Pläne, Ernährung bei jedem zweiten Konto, Homegym bei jedem zehnten | Import (`POST /api/account/import`, Format `gymprint-export` Schemaversion 1) |
| Gerätedatensätze | 12 | `POST /api/equipment-models` |
| Gyms | 300 öffentliche Gyms um Köln mit je 4 bis 10 Geräten (`LOADTEST_GYMS`) | Warteschlange wie die App (`op: community`) |
| Push | ein Abonnement je Konto beim Push-Stub | `POST /api/push/subscriptions` |
| Kontrahenten | 20 Personen mit je 100 Kontrahenten (Höchstzahl E-66), Gegenseiten gleichmäßig verteilt | Kopplung über Anzeige, Einlösen und beidseitige Bestätigung |
| Programme | ein aktives Programm je Konto (`LOADTEST_PROGRAMS=false` schaltet ab) | Erstvorschlag mit dem KI-Stub, danach angenommen |
| Übungen | 1.520 aus dem Grundbestand | sind schon da (Liquibase) |

Die Zustände (`state/seed.json`, `fixtures.json`, `admin-totp.json`) liegen wie die Sitzungen nur auf dem Lastgenerator.

## Bedienung

Voraussetzung auf dem Lastgenerator: Docker und eine Kopie des Repositories. Node und k6 laufen als Container mit festen Digests.

```sh
cd tools/loadtest
export GYMPRINT_URL=https://staging.gymprint.app LOADTEST_PASSWORD=… KC_URL=… KC_REALM=gymprint-staging KC_CLIENT_ID=… KC_CLIENT_SECRET=…
bin/gymprint-loadtest stubs up            # KI- und Push-Stub (auf staging: LOADTEST_STAGING=1, siehe unten)
bin/gymprint-loadtest ai-config           # Modellkonfiguration „Lasttest“ mit dem KI-Stub (Administrator mit TOTP)
bin/gymprint-loadtest prepare             # Konten, Anmeldung, Testdaten
bin/gymprint-loadtest run grundlast       # Lauf, danach Auswertung am Server; Exitcode 1 bei verfehlter Schwelle
bin/gymprint-loadtest cleanup             # Testkonten löschen (Kontolöschung über die API)
```

Ergebnisse unter `results/<Zeit>-<Szenario>.md` und `.json` (Server) sowie `.k6.json` (Generator). Auswertung ohne neuen Lauf: `bin/gymprint-loadtest evaluate <szenario> <start> [<ende>]`.

**Prometheus:** lokal startet `bin/gymprint-loadtest stubs lokal` einen eigenen Prometheus auf 127.0.0.1:9090 (Token der App in `GYMPRINT_METRICS_TOKEN`). Auf dem Server über den Tunnel zu Grafana (`ssh -L 3000:127.0.0.1:3000 …`) mit `PROMETHEUS_URL=http://127.0.0.1:3000/api/datasources/proxy/uid/prometheus`, `PROMETHEUS_USER=betrieb` und `PROMETHEUS_PASSWORD` aus `secrets/GYMPRINT_GRAFANA_ADMIN_PASSWORD`.

**Stubs auf staging:** `LOADTEST_STAGING=1 bin/gymprint-loadtest stubs up` auf dem Server (hängt die Stubs an `gymprint_app`), dann für die Dauer des Laufs:

1. `/opt/gymprint/egress.local.txt`: Zeilen `ai-stub` und `push-stub`.
2. `gymprint.env`: `GYMPRINT_PUSH_ALLOWEDHOSTS=push-stub`, `GYMPRINT_PUSH_ALLOWINSECURE=true`, `GYMPRINT_AI_REGIONS_MISTRAL_LOADTEST=http://ai-stub:8091`, Geheimnis `GYMPRINT_AI_KEY_LOADTEST` mit beliebigem Wert; Gymprint neu starten.
3. Steuerung der Stubs per Tunnel (`ssh -L 8091:127.0.0.1:8091 -L 8092:127.0.0.1:8092 …`), auf dem Generator `LOADTEST_PUSH_STUB_URL=http://push-stub:8092` (Adresse, die Gymprint sieht), `LOADTEST_PUSH_STUB_PUBLIC_URL=http://127.0.0.1:8092` und `LOADTEST_AI_STUB_PUBLIC_URL=http://127.0.0.1:8091` (Adressen für k6).
4. Danach alles zurücknehmen und die vorige Modellkonfiguration wieder aktivieren. Die Laufzeit der Kontrahenten-Mitteilungen rechnet mit der Uhr des Generators gegen die des Servers; beide per NTP gestellt.

## Szenarien und Schwellen

Maßgeblich sind die Werte am Server (`evaluate.mjs`, Histogramme der App mit SLO-Buckets bei 200 und 300 ms); Lesen = `GET`, Schreiben = `POST`/`PUT`/`PATCH`/`DELETE` unter `/api/`, ohne Ereignisströme.

| Szenario | Befehl | Last | Schwellen |
|---|---|---|---|
| Grundlast | `run grundlast` | 100 Personen, 30 Minuten | 95 % Lesen < 200 ms, 95 % Schreiben < 300 ms, 5xx < 0,5 %, Outbox < 60 s |
| Dauerlauf | `run dauerlauf` | 100 Personen, 4 Stunden | wie Grundlast; Heap nach GC, Threads, offene Dateien und Lese-p95 der letzten gegen die erste halbe Stunde (nach 30 Minuten Aufwärmen) höchstens +20 %; Wartende auf DB-Verbindungen < 5 |
| Sync-Sturm | `run sync-storm` | Grundlast und 100 Geräte mit je 50 Operationen gleichzeitig, danach derselbe Stapel noch einmal | jede Einheit genau einmal in der Änderungsfolge, Wiederholung aus dem Idempotenzspeicher, Grundlast-Schwellen |
| Nachholen | `run nachholen` | 5 Geräte (`DEVICES`) lesen 3 Minuten lang die ganze Änderungsfolge ab 0 in Seiten zu 500 | 95 % der Seiten `GET /api/sync/changes` < 300 ms, jede Änderung mit Stand, 5xx < 0,5 %, Wartende auf DB-Verbindungen < 5 (#257) |
| KI-Überlast und Ausfall | `run ai` | Grundlast, doppelt so viele Chats wie Plätze (`AI_SLOTS`), danach Anbieter aus (Stub 503) | `queued` mit Position gesehen, erste Zeichen ohne Warteschlange 95 % < 3 s, übrige API hält ihre Schwellen |
| Stichprobe echter Anbieter | `run ai-sample` | 10 Chats, 3 Pläne (`SAMPLE_CHATS`, `SAMPLE_PLANS`) mit der echten Modellkonfiguration | erste Zeichen < 3 s, Plan < 30 s (NFA-03) |
| Nachtlauf | `run nightly` im Nachtfenster (B4) | Chat während der Programmprüfung, 10 manuelle Vorschläge gleichzeitig | Vorschlag jeweils < 2 Minuten, keine Entscheidung nach 7 Uhr (`gymprint_program_nightly_late_total`), erste Zeichen < 3 s |
| Kontrahenten | `run rivals` | 20 Personen mit je 100 Kontrahenten starten innerhalb einer Minute | 95 % am Push-Stub < 10 s, keine doppelt, Outbox < 60 s |
| Spitze | `run spitze` | 200 Personen, 10 Minuten | nur zur Information |
| Kurzlauf | `run kurzlauf` | 20 Personen, 5 Minuten | wie Grundlast |

**Regelmäßig:** Kurzlauf wöchentlich (Timer `tools/loadtest/systemd/gymprint-loadtest-kurzlauf.timer` auf dem Lastgenerator) und vor jedem Release auf `staging`; die volle Suite vor dem Start, danach quartalsweise und nach großen Änderungen.

**Produktion vor dem Start:** Die volle Suite darf einmal auf der Produktion laufen, solange dort keine echten Personen sind. Vorher `bin/gymprint-backup full`, nach dem Lauf `bin/gymprint-loadtest cleanup` und Wiederherstellung auf einen Zeitpunkt (UTC) kurz vor dem Lauf nach `ops/backup/RESTORE.md`, weil Gyms und Gerätedatensätze keine Person als Eigentümer haben. Testkonten im Realm danach löschen (Punkt in #130).

## Browser und Geräte

- **Leistungsbudget im Browser** (ADR 0014, seit #126 Pflicht): `frontend/e2e/performance.e2e.ts` misst gedrosselt (4× CPU, 150 ms, 1,6 Mbit/s) beim ersten Besuch `/welcome` sowie angemeldet `/`, `/workout`, `/plans`, `/history`, `/coach`, `/nutrition` und `/gyms/:id`; Ziel LCP < 2,5 s, TBT < 200 ms. Bis das Ziel angemeldet erreicht ist (#258, ADR 0113), gelten vorläufige Grenzen je Seite (`PROVISIONAL`, knapp über den Messwerten), die nur sinken dürfen. Initiales JavaScript ≤ 250 KB gzip prüft `pnpm budget`.
- **Messung im Betrieb:** Die App meldet LCP, INP und CLS anonym an `POST /api/public/vitals`; der Server führt nur Histogramme je Bereich (erstes Segment der Route) und Geräteklasse (`gymprint.web.vitals.*`). Ziel wie Google: 75 % unter 2,5 s (LCP), 200 ms (INP), 0,1 (CLS).
- **Reale Geräte** (einmal vor dem Start, gedrosseltes 4G, installierte PWA): Protokoll unten.

## Engpässe finden

- **Langsame Abfragen:** PostgreSQL lädt `pg_stat_statements` (seit #126). Einmalig `docker compose exec postgresql psql -U gymprint -c 'CREATE EXTENSION IF NOT EXISTS pg_stat_statements'`; vor einem Lauf `SELECT pg_stat_statements_reset();`, danach `SELECT calls, round(mean_exec_time::numeric, 1) AS ms, round(total_exec_time::numeric) AS total, left(query, 120) FROM pg_stat_statements ORDER BY total_exec_time DESC LIMIT 20;`. Verdächtige Abfragen mit `EXPLAIN (ANALYZE, BUFFERS)` und Beispielwerten aus den Testdaten prüfen.
- **Java Flight Recorder** im Dauerlauf: `docker compose exec gymprint jcmd 1 JFR.start name=last settings=profile duration=4h filename=/tmp/last.jfr`, danach mit `docker compose cp` holen. Auf `jdk.VirtualThreadPinned` achten (vor allem `synchronized` in Bibliotheken unter Java 21) und darauf, dass viele virtuelle Threads um 20 Datenbankverbindungen konkurrieren (`hikaricp_connections_pending`, Dashboard „Gymprint Leistung“).
- Jeder behobene Engpass bekommt einen Regressionstest oder eine Schwelle hier.

## Ergebnisse

### Lokal (Cloud-Sandbox, 02.12.2026)

Eine Maschine mit 4 vCPU für App, Datenbank, Keycloak, Stubs und Generator; 20 Testkonten mit voller Historie (416 Einheiten je Konto im Mittel), 30 Gyms, 51 Kontrahenten-Verbindungen, 20 Programme. Ersetzt keine Messung auf `staging`, zeigt aber, dass Suite und Auswertung tragen.

| Szenario | Ergebnis am Server | Bemerkung |
|---|---|---|
| Kurzlauf (20 Personen, 5 Minuten) | Lesen 97,7 % unter 200 ms (p95 98 ms), Schreiben 100 % unter 300 ms (p95 62 ms), 0 % 5xx, keine Wartenden auf DB-Verbindungen, Outbox 0 s | bestanden. Langsamster Endpunkt `GET /api/sync/changes` (p95 0,9 s), siehe Engpässe |
| Kontrahenten (3 Personen, 51 Verbindungen) | 51 Mitteilungen am Push-Stub, p95 0,32 s, keine doppelt, alle entschlüsselbar | bestanden |
| Sync-Sturm (10 Geräte × 50 Operationen, verkleinert) | jede Einheit genau einmal, Wiederholung aus dem Idempotenzspeicher | bestanden |
| Programmvorschläge mit KI-Stub | 20 von 20 offen und angenommen | Voraussetzung für den Nachtlauf |

**Browser** (gedrosselt, erster Besuch): `/welcome` LCP 2,4–2,7 s; angemeldet `/history` 3,8 s, `/`, `/workout`, `/plans`, `/coach`, `/nutrition` 4,1–4,5 s, `/gyms/:id` 5,3 s; TBT höchstens 230 ms. Initiales JavaScript 176 KB gzip. Die CPU-Drosselung wirkt relativ zur Maschine; auf der Sandbox liegen die Werte höher als in ADR 0014 (dort `/welcome` 1,8 s).

### Engpässe

| Fund | Messwert | Stand |
|---|---|---|
| Übersetzungen unkomprimiert (Server komprimiert kein JSON, BREACH) | `i18n/de.json` 74 KB auf dem Weg zum ersten Bild, alle 28 Dateien 451 KB | behoben in #126: `frontend/tools/precompress.mjs` legt `.gz` daneben, Spring liefert sie über `spring.web.resources.chain.compressed` (21 KB bzw. 134 KB). Test `tools/precompress.test.mjs` |
| Änderungsfolge liest je Zeile einzeln (N+1) | Seite mit 500 Einheiten 0,9 s und 5 MB ohne Last, unter Last bis 4,2 s | behoben in #257: `SyncHandler.readAll` liest je Entität und Seite gebündelt, Einheiten in zwei Abfragen (Übungen, dann Sätze). Lokal am Server rund 780 → 140 ms je Seite mit 500 Einheiten (5,6 MB). Test `SyncCatchUpLoadIT` (gleich viele Abfragen bei 50 und 500 Einheiten, Median unter 300 ms), Szenario `nachholen`. Seitengröße bleibt 500: unter der Schwelle, und kleinere Seiten verlängern das Nachholen um Rundreisen |
| Erster Seitenaufbau angemeldet: Prüfung von Konto und Einwilligung, danach drei Wellen kleiner Lazy-Chunks | LCP 3,8–5,3 s gedrosselt | verbessert in #258 (ADR 0113: Route vorwärmen, Rahmen im main-Bundle, Sheets ohne CDK beim Start, Bibliothek nach der ersten Seite, Schriften ohne Preload): `/welcome` 2,4 s, angemeldet 2,8–4,4 s, TBT unter 200 ms. Rest offen: viele kleine Lazy-Chunks je Bildschirm, Gym-Daten auf `/gyms/:id`; vorläufige Grenzen (`PROVISIONAL`) auf die neuen Werte gesenkt |

### Offen

| Messung | Ort | Stand |
|---|---|---|
| Grundlast, Dauerlauf, Sync-Sturm, KI, Kontrahenten, Spitze mit 500 Konten | staging | offen |
| Nachtlauf mit 500 Sportlern | staging, Nachtfenster | offen |
| Stichprobe echter Anbieter (NFA-03) | staging | offen |
| Reale Geräte: Android mit Chrome, älteres iPhone mit installierter PWA (LCP, INP, Bildschirmwechsel, Satzbestätigung < 100 ms, Sprachbefehl < 2,5 bzw. 1,5 s) | gedrosseltes 4G | offen |

### Protokoll reale Geräte

| Datum | Gerät | Netz | LCP `/` | INP | Bildschirmwechsel | Satzbestätigung | Sprachbefehl (Grund/KI) | Ergebnis |
|---|---|---|---|---|---|---|---|---|
| | | | | | | | | |
