# ADR 0004: CI/CD mit GitHub Actions

- Status: angenommen
- Datum: 24.11.2026
- Aufgabe: #29 (Schritt 6 von 115), Epic #3 Fundament
- Anforderungen: TNFA-04, TNFA-07
- Bezug: ADR 0002 (pnpm), ADR 0003 (Maven, Trivy, Jib), docs/02 §6, docs/03 B5, B9
- Ergänzt durch: ADR 0028 (Image und Auslieferung auf staging nach grünem Lauf auf `develop`, kein Abbruch laufender Läufe auf `develop` und `main`)
- Teilweise ersetzt durch: ADR 0111 (Prüfungen nur noch in PRs `develop` → `qs` und `qs` → `prod`, staging aus `qs`, Release-Tags auf `prod`, Check Abhängigkeitsprüfung entfällt)

## Entscheidung

### `ci.yml` (Pull Requests, Pushes auf `develop` und `main`)

| Check | Inhalt |
|---|---|
| **Backend** | `./mvnw verify -Dskip.frontend -Dskip.trivy`: Enforcer, Unit- und Integrationstests mit Testcontainers (PostgreSQL, Keycloak), JaCoCo. Abdeckung als Tabelle in der Job-Zusammenfassung (`tools/ci/coverage-summary.py`), Berichte als Artefakt. |
| **Frontend** | `pnpm install --frozen-lockfile`, Lint, Prettier, Unit-Tests mit Abdeckung (Tabelle je Ordner in der Job-Zusammenfassung, HTML-Bericht als Artefakt), Build mit Größenbericht (Datei, Größe, gzip) in der Job-Zusammenfassung; die Budgets in `angular.json` brechen den Build ab. |
| **Sicherheit** | `pnpm audit --audit-level=high`, die Negativtests aus ADR 0002 und 0003, `./mvnw verify -Pimage` (Trivy über `pom.xml`, `pnpm-lock.yaml` und das Image), SBOMs als Artefakt. |
| **Abhängigkeitsprüfung** | `dependency-review-action` (Schwere `high`) für neue Abhängigkeiten im PR. |
| **End-to-End** | Playwright mit axe und Ladezeitmessung gegen die gebaute App mit den Compose-Diensten (seit #39, ADR 0014). |

Die Jobs laufen parallel. Ein neuer Push auf denselben Branch bricht den laufenden Lauf ab.

### `release.yml` (Tags `v*` auf `main`)

1. Prüft, dass der Tag auf `main` liegt (`git merge-base` gegen `origin/main` aus dem vollständigen Checkout).
2. Setzt die Version aus dem Tag (`versions:set`); damit greift `requireReleaseDeps`.
3. `./mvnw verify jib:build -Pimage` in einem Lauf: alle Tests, Trivy über Abhängigkeiten und Image, danach Übertragung nach `ghcr.io/damaurer/gymprint:<version>`. `project.build.outputTimestamp` kommt aus dem Tag-Commit.
4. Signiert das Image schlüssellos mit cosign (OIDC von GitHub, Sigstore).
5. Hängt Herkunftsnachweis (`attest-build-provenance`) und beide SBOMs (`attest-sbom`) als Attestierung an das Image.
6. Legt das GitHub-Release mit beiden SBOMs als Dateien an.

Prüfung durch Betreiber: `cosign verify` und `gh attestation verify`, Befehle im Kopf von `release.yml`.

### Härtung

- Alle Actions per Commit-SHA mit Versionskommentar; Dependabot (`github-actions`, ADR 0002) hebt SHA und Kommentar gemeinsam an. Auch `pages.yml` ist umgestellt.
- Standardrechte `contents: read`. Schreibrechte nur im Release-Job, jedes mit Kommentar: `contents: write` (Release), `packages: write` (GHCR), `id-token: write` (cosign, Attestierung), `attestations: write`. `pages.yml` braucht im Job `pages: write` und `id-token: write`.
- Kein `pull_request_target`; `actions/checkout` ohne gespeicherte Zugangsdaten (`persist-credentials: false`).
- Caches nur für das Maven-Repository (`setup-java`) und den pnpm-Store (`actions/cache`). pnpm kommt über Corepack in der Version aus `packageManager`, ohne weitere Action.
- Zeitlimit für jeden Job.
- Abweichung von #29: Die Container-Images für Testcontainers (PostgreSQL, Keycloak) werden nicht zwischengespeichert, sondern je Lauf aus der Registry gezogen. Ein Docker-Cache widerspräche der Regel „Caches nur für Maven und pnpm“ und wäre bei der Größe des Keycloak-Images kaum schneller. Innerhalb eines Testlaufs teilen sich alle Tests einen PostgreSQL-Container (`PostgresTestcontainer`).

### Abdeckung

JaCoCo (0.8.16) misst Unit- und Integrationstests gemeinsam. Der Grenzwert von 80 % (TNFA-07) wird je Paket gemeldet (⚠️), aber erst ab Phase 3 erzwungen. Die Frontend-Abdeckung misst Vitest mit `@vitest/coverage-v8` (seit 28.11.2026; vorher lagen `@babel/*` 8.1.3 aus #25 noch innerhalb der Mindestreife von 7 Tagen, eine Ausnahme in `minimumReleaseAgeExclude` wäre kein Notfall im Sinne von ADR 0002 gewesen). Der Frontend-Job ruft `pnpm test:ci --coverage` auf; `tools/ci/frontend-coverage-summary.py` fasst `coverage/gymprint/coverage-summary.json` je Ordner unter `src/` als Tabelle in der Job-Zusammenfassung zusammen, der HTML-Bericht liegt als Artefakt `frontend-abdeckung` bereit. Grenzwert und Meldung wie im Backend (⚠️ unter 80 %, bis Phase 3 nicht erzwungen); welche Dateien zählen, steht in `angular.json` (`coverageInclude`/`coverageExclude`).

### Private Repositories

Gymprint ist ein privates Repository eines persönlichen Kontos. Dafür gilt:

- **Dependency Review** braucht den Abhängigkeitsgraphen mit GitHub Advanced Security. Ohne ihn wird der Schritt übersprungen und der Check meldet einen Hinweis. Trivy und das pnpm-Audit im Check Sicherheit prüfen trotzdem jede Abhängigkeit.
- **Attestierungen** (`attest-build-provenance`, `attest-sbom`, `gh attestation verify`) gibt es für private Repositories nur mit GitHub Enterprise Cloud; die Schritte werden übersprungen. Die SBOMs liegen dann nur als Release-Dateien vor.
- **cosign** funktioniert immer. Die Signatur steht im öffentlichen Transparenzlog von Sigstore (Rekor). Dort sind Repository-Name, Workflow-Pfad und Tag sichtbar, kein Code.
- **Actions-Minuten** sind begrenzt (2.000 im Monat im kostenlosen Plan); ein PR-Lauf braucht grob 10 bis 15 Minuten über alle Jobs.

Wird das Repository öffentlich, laufen alle Schritte ohne Änderung.

### Branchschutz

Pflicht-Checks für `develop` und `main` (Einstellung durch Maurer, gehört zu #24): **Backend**, **Frontend**, **Sicherheit**, **Abhängigkeitsprüfung**. Übersprungene Checks zählen bei GitHub als bestanden.
