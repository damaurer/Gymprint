# ADR 0001: Projektgerüst ohne JHipster, Versionen und Paketstruktur

- Status: angenommen
- Datum: 23.11.2026
- Aufgabe: #25 (Schritt 2 von 115), Epic #3 Fundament
- Entscheidung: E-72 in docs/05
- Anforderungen: FA-AUTH-11, FA-ADM-06, TNFA-04, TNFA-08, TNFA-09, E-03

## Kontext

Die Planung sah einen JHipster-Monolithen vor. Ein erster Versuch mit JHipster 9.4.0 hat gezeigt, dass wir den größten Teil des Generats wieder umbauen würden: Die Planung schließt generierte CRUD-Ressourcen nach außen aus (Eigentümerprinzip, Offline-Sync), verlangt ein eigenes Designsystem statt Bootstrap und pnpm statt npm (JHipster ruft im Maven-Build weiter npm auf). Die Pflicht, den Code neu generierbar zu halten, hätte jede Aufgabe verteuert. Maurer hat am 23.11.2026 entschieden, ohne JHipster neu aufzusetzen.

## Entscheidung

### Aufbau

- **Backend:** Spring-Boot-Monolith mit Maven (`pom.xml`, Maven Wrapper), Paket `app.gymprint`.
- **Frontend:** Angular-Workspace unter `frontend/`, erzeugt mit der Angular CLI (Standalone-Komponenten, zonenlos, SCSS, Vitest, angular-eslint). `ng build` schreibt direkt nach `target/classes/static`; der Monolith liefert die App aus.
- **Ein Build:** `./mvnw verify` installiert Node und pnpm unter `target/`, führt `pnpm install --frozen-lockfile`, Build, Lint und Tests des Frontends aus und danach die Backend-Tests. `-Dskip.frontend` überspringt das Frontend.
- **Lokale Umgebung:** `compose.yaml` mit PostgreSQL und Keycloak; der Realm `gymprint` mit Client `gymprint-web`, Rollen `ROLE_USER`/`ROLE_ADMIN` und Testkonten (seit #28 `sportler1`, `sportler2`, `admin`; dazu Mailpit) wird aus `src/main/docker/keycloak/gymprint-realm.json` importiert (nur lokal; der versionierte Realm für die Server folgt in #41). `spring-boot-docker-compose` startet die Dienste bei `./mvnw spring-boot:run` und wird nicht ins JAR gepackt. Abweichend von der Empfehlung in #28 legt nicht ein Compose-Init-Skript, sondern ein Liquibase-Changeset die Erweiterungen `pg_trgm` und `unaccent` an (beide „trusted“, es reicht das CREATE-Recht des Datenbankeigentümers); so sind sie in Entwicklung, Test und Betrieb gleich vorhanden. Liquibase-Kontexte: `main` als Grundeinstellung, `dev` im Profil `dev` (zusätzlich die Entwicklungsdaten unter `db/changelog/dev/`), `test` im Profil `test`. Integrationstests teilen sich je Testlauf einen PostgreSQL-Container (`PostgresTestcontainer`).

### Was von Hand gebaut ist (statt JHipster)

| Thema | Umsetzung |
|---|---|
| Anmeldung | Backend-for-Frontend mit Spring Security `oauth2Login` gegen Keycloak (Authorization Code mit PKCE, Tokens nur in der Sitzung). Client-Registrierung mit festen Endpunkten aus `gymprint.oidc.issuer-uri`, damit der Start nicht von Keycloak abhängt. Abmelden per RP-initiated Logout. |
| Rollen | `KeycloakAuthoritiesMapper` übernimmt Realm-Rollen mit Präfix `ROLE_` aus dem Claim `roles` (Fallback `realm_access.roles`). |
| REST ohne Anmeldung | `/api/**` antwortet mit 401 statt Weiterleitung. `GET /api/account` liefert die angemeldete Person. |
| CSRF | `csrf.spa()`: Cookie `XSRF-TOKEN`, Angular sendet `X-XSRF-TOKEN`. |
| Sicherheitsheader | Content Security Policy ohne Inline-Skripte (Angular-Option `inlineCritical` deshalb aus), Referrer-Policy, Frame-Schutz. Ausbau in #31. |
| Angular-Routen | `SpaWebFilter` leitet App-Pfade ohne Dateiendung auf `index.html` weiter. |
| Betrieb | Actuator unter `/management`: `health` und `info` öffentlich, alles andere nur `ROLE_ADMIN`; Prometheus-Endpunkt. |
| Datenbank | PostgreSQL, Liquibase (`db/changelog/db.changelog-master.yaml`, Ausgangs-Changeset ohne Tabellen), `ddl-auto: validate`, `open-in-view` aus. |
| Cache | Caffeine. |
| Übersetzung | ngx-translate mit `frontend/public/i18n/de.json` und `en.json`; Deutsch ist Standard, sonst die Browsersprache, wenn unterstützt. |
| Design | `frontend/src/styles/tokens.scss` ist die Token-Quelle aus dem Designentwurf; Stile nutzen nur `--gp-*`. Ausbau in #32 (ADR 0007). |

Bewusst noch nicht enthalten (eigene Aufgaben im Fahrplan): pnpm-Härtung #26, SBOM und Container-Image #27, ausgebaute lokale Umgebung #28, CI #29, Domänenbasis #30, Fehlerformat/Logging/Ratenbegrenzung #31, PWA #38, End-to-End-Tests #39, Sitzungsdauer und Token-Erneuerung #42.

### Festgeschriebene Versionen

| Baustein | Version | Festgeschrieben in |
|---|---|---|
| Spring Boot | 4.1.2 (seit #27, ADR 0003) | `pom.xml` (Parent) |
| Java | 21 (LTS) | `pom.xml` (`java.version`, Enforcer) |
| Maven | 3.9.16 | `.mvn/wrapper/maven-wrapper.properties` (mit SHA-256 seit #27) |
| Angular | 22.3.0 | `frontend/package.json` (exakte Versionen, `.npmrc` `save-exact`) |
| TypeScript | 6.0.3 | `frontend/package.json` |
| Node | 24.21.0 | `pom.xml` (`node.version`), `frontend/package.json` (`engines`) |
| pnpm | 10.34.9 (seit #26, ADR 0002) | `frontend/package.json` (`packageManager`), `pom.xml` (`pnpm.version`) |
| PostgreSQL | 18.6 | `compose.yaml`, Testcontainers |
| Keycloak (lokal) | 26.8.2 (seit Dezember 2026, vorher 26.7.4) | `compose.yaml` |
| ArchUnit | 1.5.0 | `pom.xml` |

docs/02 nannte „Spring Boot 3“; wir nehmen die aktuelle Hauptversion 4. PostgreSQL 18 erfüllt „16 oder neuer“, Keycloak 26.7 „26 oder neuer“.

### Paketstruktur

Technische Schichten: `config`, `security`, `web.rest`, `web.filter`, später `domain`, `repository`, `service`. Fachmodule aus docs/02 §3.1 als eigene Pakete unter `app.gymprint`, angelegt mit `package-info.java`:

`sync`, `workout`, `ai`, `notification`, `importexport`, `gym`, `catalog`, `profile`, `program`, `admin`, `rival`.

Innerhalb eines Moduls gilt dieselbe Schichtung (`<modul>.domain`, `<modul>.repository`, `<modul>.service`, `<modul>.web.rest`). Weitere Module (z. B. Übungsbibliothek, Pläne) entstehen mit ihrer ersten Aufgabe. `ArchitectureTest` prüft schon jetzt: Web-Schicht nicht auf Repositories, `ai` nicht auf `rival`, `rival` nicht auf Repositories von `workout`. Der Ausbau folgt in #31.

Frontend nach docs/02 §4.1: `core` (Anmeldung, Übersetzung), `features/<bereich>` (per Lazy Loading), später `shared`, `layout`, `offline`.

## Folgen

- Weniger Code und keine Bindung an den Takt eines Generators; Anmeldung, i18n und Querschnitt pflegen wir selbst.
- TNFA-09 gilt ohne JDL und Neugenerierbarkeit. Betroffene Aufgaben (#25, #30 und Verweise auf JHipster in späteren Issues) beziehen sich ab jetzt auf dieses Gerüst.
