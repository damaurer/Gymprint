# ADR 0006: Backend-Querschnitt – Fehlerformat, Logging, Sicherheitsheader, Ratenbegrenzung, Architekturregeln

- Status: angenommen
- Datum: 24.11.2026
- Aufgabe: #31 (Schritt 8 von 115), Epic #3 Fundament
- Anforderungen: TNFA-04, TNFA-05, TNFA-06 · FR-09
- Bezug: ADR 0005, docs/02 §3.1, §3.2, §3.4, §5, docs/03 B6, B9

## Entscheidung

### Fehlerformat

Alle Fehler unter `/api/**` sind Problem Details (RFC 9457, `application/problem+json`):

| Feld | Inhalt |
|---|---|
| `type` | stabile, relative URI `/problems/<slug>` (`ProblemTypes`), z. B. `/problems/validation`, `/problems/not-found`, `/problems/conflict`, `/problems/too-many-requests` |
| `status`, `title` | HTTP-Status und Standardtitel |
| `errorKey` | i18n-Schlüssel, den der Client übersetzt (`error.*` in `public/i18n`) |
| `fieldErrors` | bei Validierungsfehlern: `[{ field, errorKey }]`, Schlüssel `error.field.<regel>` (z. B. `error.field.notBlank`) |
| `correlationId` | ID der Anfrage für Rückfragen und das Log |

`GlobalExceptionHandler` (auf Basis von `ResponseEntityExceptionHandler`) bildet ab: `GymprintException` (fachliche Fehler mit eigenem Typ und Schlüssel, z. B. `error.workout.alreadyActive`), `NotFoundException` → 404 (auch für fremde IDs, nie 403), `ObjectOptimisticLockingFailureException` → 409, `RateLimitExceededException` → 429 mit `Retry-After`, Validierung → 400 mit Feldern, alles Unerwartete → 500 ohne Details. 401 und 403 aus den Sicherheitsfiltern schreibt `ProblemResponseWriter` im selben Format. Meldungen von Ausnahmen gehen nie an den Client; unerwartete Fehler werden nur mit Typ und Stack protokolliert, nicht mit ihrer Meldung, weil sie Inhalte enthalten kann.

### Logging

- JSON im Elastic Common Schema (`logging.structured.format.console: ecs`); im Profil `dev` lesbare Zeilen.
- `CorrelationIdFilter` (vor allen anderen Filtern): übernimmt eine harmlose `X-Request-Id` (8 bis 64 Zeichen, Buchstaben, Ziffern, Bindestrich) vom Reverse Proxy oder erzeugt eine UUID; steht im MDC (`correlationId`), im Antwort-Header und in Problem Details.
- `RequestLoggingFilter`: eine Zeile je Anfrage an `/api`, Anmeldung und Abmeldung mit Methode, Pfad, Status und Dauer. Anfrage- und Antwortinhalte nie. Werte von Abfrageparametern nur für eine Positivliste (`page`, `size`, `sort`, `since`, `lang`); alles andere, darunter `token`, `lat`, `lon` und die OAuth-Parameter `code` und `state`, als `***`. Positivliste statt Sperrliste, damit neue Parameter von selbst maskiert sind.
- PostgreSQL-Fehlermeldungen ohne Werte (`logServerErrorDetail=false` in `spring.datasource.hikari.data-source-properties`): Sonst stünde z. B. bei einer verletzten Eindeutigkeit `Key (text)=(…)` in der Ausnahme und im Log von Hibernate.
- Log-Level zur Laufzeit über `/management/loggers` (nur `ROLE_ADMIN`).

### Sicherheitsheader

| Header | Wert |
|---|---|
| `Content-Security-Policy` | `default-src 'self'; script-src 'self' 'wasm-unsafe-eval'; style-src 'self' 'nonce-…'; img-src 'self' data: blob:; font-src 'self'; worker-src 'self' blob:; connect-src 'self'; manifest-src 'self'; object-src 'none'; base-uri 'self'; frame-ancestors 'none'` |
| `Strict-Transport-Security` | `max-age=31536000 ; includeSubDomains`, nur über HTTPS (im Betrieb hinter dem Reverse Proxy) |
| `X-Content-Type-Options` | `nosniff` |
| `X-Frame-Options` | `DENY` |
| `Referrer-Policy` | `strict-origin-when-cross-origin` |
| `Permissions-Policy` | Kamera, Mikrofon und Standort nur `self`, übrige Geräte-APIs aus |

**Stile ohne `'unsafe-inline'`:** Angular legt die Stile seiner Komponenten zur Laufzeit als `<style>` an. Statt `'unsafe-inline'` bekommt jede Antwort eine Nonce (`CspNonce`); `SpaWebFilter` liefert `index.html` selbst aus und ersetzt dabei den Platzhalter `__CSP_NONCE__` im Attribut `ngCspNonce` des Wurzelelements, das Angular für seine Stile übernimmt. `index.html` wird deshalb mit `Cache-Control: no-store` ausgeliefert; alle anderen Dateien bleiben cachebar. `'wasm-unsafe-eval'` ist für die Spracherkennung im Browser nötig (E-46). COOP und COEP kommen erst, wenn #40 sie für WASM-Threads verlangt.

### Ratenbegrenzung

`@RateLimited(name = "…", key = USER | IP | GLOBAL)` an Controller-Methoden oder -Klassen; `RateLimitInterceptor` (Pfade `/api/**`) zählt mit Bucket4j 8.22 (Token-Bucket, gleichmäßiges Auffüllen) im Speicher. Ein Monolith braucht keinen verteilten Speicher; die Zähler liegen in einem Caffeine-Cache (höchstens 100.000 Schlüssel, ohne Zugriff verworfen nach dem längsten konfigurierten Zeitraum, mindestens nach 2 Stunden; sonst wäre eine Grenze mit längerem Zeitraum nach einer Pause von selbst wieder voll). Grenzen unter `gymprint.rate-limits.<name>` mit `capacity` und `period`; fehlt die Konfiguration für einen Namen, schlägt der Aufruf laut fehl statt unbegrenzt zu bleiben. `USER` zählt je `sub`, ohne Anmeldung je Adresse.

### Actuator

`/management/health/liveness` und `/readiness` sowie `/management/info` öffentlich, alles andere (u. a. `prometheus`, `loggers`) nur `ROLE_ADMIN`. Nachtrag #44 (ADR 0019): `/management/info` ist nur noch für `ROLE_ADMIN`; `/management/health` bleibt öffentlich, zeigt dort aber nur den Status. Die Abschottung über das interne Netz regelt der Reverse Proxy (docs/03).

### Architekturregeln (ArchUnit)

`ArchitectureRules` mit Prüfung in `ArchitectureTest` (läuft in `./mvnw verify`):

- Controller (`..web..`) greifen nicht auf Repositories zu.
- `ai` greift nicht auf `rival` zu und nicht auf Repositories anderer Module (Änderungen nur über Dienste).
- `rival` greift auf `workout` nur über `workout.event` zu, nie auf `domain`, `repository`, `service` oder `web`.
- Keine Zyklen zwischen den Paketen unter `app.gymprint`.
- Repositories erweitern weder `CrudRepository` noch `ListCrudRepository` oder `PagingAndSortingRepository` (eigentümergebunden, ADR 0005).
- Entitäten erben von `AbstractEntity` und liegen in `..domain..`.
- Keine Feldinjektion.

Die Modulregeln greifen, sobald die Pakete Klassen enthalten (`allowEmptyShould`). `ArchitectureRulesDetectViolationsTest` belegt mit absichtlichen Verstößen im Testpaket `archfixture` (und für die Regeln zu `ai` in `app.gymprint.ai.archfixture`), dass die Regeln anschlagen; eigene Repositories von `ai` sind erlaubt.

## Folgen

- Neue Fachfehler sind Unterklassen von `GymprintException` mit eigenem `type` und Schlüssel in beiden Übersetzungsdateien.
- `index.html` wird nicht mehr als statische Datei ausgeliefert; ohne Frontend-Build (z. B. `-Dskip.frontend`) antwortet `/` mit 404, Tests nutzen eine Platzhalterdatei unter `src/test/resources/static/`.
