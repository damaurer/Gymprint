# ADR 0003: Maven-Lieferkette, SBOM und Container-Image

- Status: angenommen
- Datum: 24.11.2026
- Aufgabe: #27 (Schritt 4 von 115), Epic #3 Fundament
- Anforderungen: TNFA-04, TNFA-08
- Bezug: ADR 0001 (Versionen), ADR 0002 (pnpm), docs/02 §2 (Build, Abhängigkeiten Backend), §6 · docs/03 B2, B5

## Kontext

Nach #25 gab es einen Maven Wrapper ohne Prüfsumme, einen Enforcer nur für Java- und Maven-Version und `build-info`. Es fehlten Schwachstellenprüfung, SBOM, Container-Image und der Commit in `/management/info`. Die erste Trivy-Prüfung fand in Spring Boot 4.1.1 vier kritische Lücken in Tomcat 11.0.24 und fünf hohe in Jackson 3.1.5.

## Entscheidung

### Spring Boot 4.1.2

Anhebung von 4.1.1 auf **4.1.2** (22.10.2026; Tomcat 11.0.27, Jackson 3.1.7), damit die Prüfung grün ist. 4.1.3 und 4.2.0 sind am 19.11.2026 erschienen und damit jünger als die Wartezeit von 7 Tagen; Dependabot schlägt sie danach vor.

### Maven Wrapper

`distributionSha256Sum` in `.mvn/wrapper/maven-wrapper.properties`, abgeglichen mit der offiziellen SHA-512 auf Maven Central. Der Wrapper läuft als `only-script` und braucht kein JAR; das ungenutzte `maven-wrapper.jar` ist entfernt. `wrapperSha256Sum` entfällt deshalb.

### Enforcer

Zusätzlich zu Java 21 und Maven 3.9:

| Regel | Wirkung |
|---|---|
| `banDynamicVersions` | Keine `LATEST`, `RELEASE`, Versionsbereiche oder fremden SNAPSHOTs. |
| `requireUpperBoundDeps` | Keine transitive Abhängigkeit unter der Version, die eine andere verlangt. |
| `dependencyConvergence` | Jede Abhängigkeit in genau einer Version. Heute zwei Konflikte aus `liquibase-core`/`opencsv` (`commons-collections4`, `commons-text`), in `dependencyManagement` auf die höhere Version festgelegt. |
| `requireReleaseDeps` | Bei Releases keine SNAPSHOT-Abhängigkeiten oder SNAPSHOT-Parent. |
| `requirePluginVersions` | Jedes Plugin mit fester Version, keine SNAPSHOTs. |

### Schwachstellenprüfung mit Trivy

Trivy 0.76.2 läuft als Container (Image per Digest in `pom.xml`, `trivy.image`); Docker ist wegen Testcontainers ohnehin Voraussetzung. So muss niemand Trivy installieren, und die Version ist für alle gleich. Trivy statt OWASP Dependency-Check, weil es ohne NVD-Schlüssel auskommt, schneller ist und auch Lockdatei und Image prüft.

- **`./mvnw verify`** (Ausführung `trivy-scan`, Phase `verify`): `trivy fs` über `pom.xml` und `frontend/pnpm-lock.yaml`. Einstellungen in `trivy.yaml`: Stufen `HIGH` und `CRITICAL` brechen ab. Abhängigkeiten kommen aus dem lokalen Maven-Repository (`scan.offline`, entspricht `--offline-scan`; schreibgeschützt eingehängt); Maven Central drosselt sonst wiederholte Abfragen. Trivy prüft nur ausgelieferte Abhängigkeiten: Maven-Testabhängigkeiten und pnpm-Entwicklungsabhängigkeiten bleiben außen vor (Standard von Trivy); Letztere deckt `pnpm audit` ab (ADR 0002).
- **`./mvnw verify -Pimage`**: baut das Image mit `jib:buildTar` (ohne Docker-Daemon) und prüft es mit `trivy image`. Hier zählen nur Funde mit verfügbarer Korrektur (`--ignore-unfixed`): Lücken im Basis-Image ohne Debian-Korrektur können wir nicht beheben, und sie kämen sonst bei jedem Build zurück. Sobald es eine Korrektur gibt, schlägt der Build fehl, bis das Basis-Image angehoben ist.
- **Ausnahmen** nur in `.trivyignore.yaml`, jeweils mit `statement` (Begründung) und `expired_at` (höchstens drei Monate). Trivy wertet das Ablaufdatum selbst aus. Die YAML-Form statt `.trivyignore`, weil nur sie Begründung und Ablaufdatum als Felder kennt.
- **Abschalten:** `-Dskip.trivy` (z. B. offline). `-Dtrivy.docker.options=…` reicht zusätzliche Optionen an `docker run` weiter, etwa Netz und CA-Zertifikate hinter einem Proxy.
- Die Trivy-Datenbank liegt im Docker-Volume `gymprint-trivy-cache` und wird höchstens alle paar Stunden neu geladen.

### SBOM

- **Backend:** `cyclonedx-maven-plugin` mit der Konfiguration aus `spring-boot-starter-parent` nach `META-INF/sbom/application.cdx.json` im JAR (CycloneDX, Zeitstempel aus `project.build.outputTimestamp`).
- **Frontend:** `trivy fs --format cyclonedx` über `frontend/` nach `target/sbom/frontend.cdx.json` (Phase `package`), nur Laufzeitabhängigkeiten. Die Datei entsteht aus der Standardausgabe von `docker run`; `docker run --quiet` unterdrückt die Meldungen beim ersten Herunterladen des Trivy-Images, die sonst in der Datei landen (exec-maven-plugin schreibt stdout und stderr in dieselbe Datei). Kein zusätzliches npm-Paket wie `@cyclonedx/cdxgen` nötig, und pnpm 10 hat keinen eigenen SBOM-Befehl. Die Datei liegt bewusst nicht im JAR, weil sie Zeitstempel und Seriennummer enthält und das JAR sonst nicht reproduzierbar wäre.
- Beide SBOMs legt die Release-Pipeline (#29) als Artefakt ab.

### Container-Image mit Jib

- **Basis:** `gcr.io/distroless/java21-debian13:nonroot` per Digest (Index für amd64 und arm64). Distroless statt Eclipse Temurin, weil es keine Shell und keinen Paketmanager enthält und den Benutzer `nonroot` (65532) mitbringt. Beide waren zum Zeitpunkt der Entscheidung ohne behebbare Funde. Der Digest wird von Hand angehoben (Dependabot erkennt Images in `pom.xml` nicht), spätestens wenn `-Pimage` einen behebbaren Fund meldet.
- **Ausführung:** `user` `65532:65532`, `TZ=UTC` und `-Duser.timezone=UTC`, `-XX:MaxRAMPercentage=75`, Port 8080, Einstiegspunkt direkt `java` (keine Shell).
- **OCI-Labels:** `title`, `description`, `version`, `revision` (Commit), `source`, `base.name`.
- **Bauen:** `./mvnw package jib:dockerBuild -DskipTests` für den lokalen Docker-Daemon (Image `gymprint:<version>`), `jib:build` mit `-Djib.target.image=<registry>/gymprint` für eine Registry (#29, #123). `jib:dockerBuild` braucht die kompilierten Klassen und das Frontend, deshalb `package` davor.

### Version und Commit

- `git-commit-id-maven-plugin` (Konfiguration aus dem Spring-Boot-Parent) schreibt `git.properties`; `/management/info` zeigt damit `build.version` und `git.commit.id`. Nur stabile Angaben (Branch, Commit, Commit-Zeit, `dirty`), keine Build-Zeit. Ohne `.git` (z. B. Quellarchiv) läuft der Build weiter, es fehlt nur der Commit.
- `GET /api/account` liefert zusätzlich `appVersion` für die Anzeige in den Einstellungen (#51).

### Reproduzierbarkeit

`project.build.outputTimestamp` ist fest gesetzt und wird bei einem Release auf den Zeitpunkt des Release-Commits angehoben. Jib setzt Zeitstempel im Image ohnehin auf einen festen Wert.

### Prüfung

`tools/check-build-hardening.sh` belegt die Akzeptanzkriterien mit Negativtests auf Kopien des Projekts: falsche Wrapper-Prüfsumme, Versionsbereich in einer Abhängigkeit (Enforcer), `log4j-core` 2.14.1 (Log4Shell, Trivy). Es läuft von Hand und ab #29 in der CI.

## Folgen

- `./mvnw verify` braucht Docker und Netzzugriff auf die Trivy-Datenbank (`mirror.gcr.io`); offline hilft `-Dskip.trivy`.
- Eine neu veröffentlichte Lücke kann einen bis dahin grünen Build rot machen. Das ist gewollt (docs/03: kritische Lücken innerhalb von 7 Tagen beheben). Abhilfe ist ein Update; nur wenn keines verfügbar und der Fund nicht ausnutzbar ist, eine befristete Ausnahme.
- Images in `pom.xml` (Basis, Trivy) und `PostgresTestcontainer` pflegen wir von Hand; Dependabot deckt nur `compose.yaml` ab.
