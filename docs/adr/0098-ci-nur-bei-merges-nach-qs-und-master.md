# ADR 0098: CI nur bei Merges nach `qs` und `master`

- Status: angenommen
- Datum: 02.12.2026
- Anlass: Wunsch von Maurer am 02.12.2026, nachdem das Kontingent für GitHub Actions am 26.11.2026 erschöpft war
- Bezug: ADR 0004 (CI/CD) · ADR 0028 (Testumgebung) · ADR 0096 (Produktion) · docs/02 §6
- Ersetzt teilweise: ADR 0004 (Auslöser, Check Abhängigkeitsprüfung, Branchschutz), ADR 0028 (staging aus `develop`), ADR 0096 (Release-Tags auf `main`)

## Kontext

`ci.yml` lief bisher für jeden Pull Request und jeden Push auf `develop` und `main`. Bei gestapelten Pull Requests (ein Issue je PR) und Korrekturen in der Prüfserie löst jeder Push einen vollständigen Lauf mit fünf Jobs aus, grob 10 bis 15 Minuten. Das private Repository hat im kostenlosen Plan 2.000 Minuten im Monat; das Kontingent war am 26.11.2026 aufgebraucht. Lokal laufen dieselben Prüfungen (`./mvnw verify`, `pnpm test:ci`, `pnpm e2e`) ohnehin vor jedem Push.

## Entscheidung

### Branch-Modell

`develop` (Entwicklung, Ziel der Issue-PRs) → `qs` (Abnahme, Testumgebung `staging`) → `master` (Releases). Übergänge nur per Merge.

### Auslöser von `ci.yml`

- `push` auf `qs` und `master`, also genau beim Merge von `develop` nach `qs` und von `qs` nach `master`.
- `workflow_dispatch`, um bei Bedarf einen beliebigen Branch von Hand zu prüfen.
- Kein Auslöser mehr für `pull_request` und für Pushes auf `develop` oder Feature-Branches. Ein Lauf je Merge statt einer je Push.
- `cancel-in-progress` ist immer aus: Auf `qs` rollt der Lauf auf staging aus, ein Abbruch ließe die Testumgebung halb umgestellt zurück.

Erwogen wurde, zusätzlich Pull Requests mit Ziel `qs` oder `master` zu prüfen. Verworfen: Ein offener PR von `develop` nach `qs` löste dann bei jedem Push auf `develop` wieder einen Lauf aus, und Pflicht-Checks lassen sich im privaten Repository ohne GitHub Pro ohnehin nicht als Branchschutz erzwingen.

### Folgen für die Jobs

- **Backend**, **Frontend**, **Sicherheit**, **End-to-End** unverändert.
- **Abhängigkeitsprüfung** (`dependency-review-action`) entfällt: Sie arbeitet nur auf Pull Requests und war im privaten Repository ohnehin übersprungen (ADR 0004). Neue Abhängigkeiten prüfen weiter Trivy und das pnpm-Audit im Check **Sicherheit**.
- **Image für staging** und **Auslieferung staging** laufen nach einem grünen Lauf auf `qs` (bisher `develop`). Das Image heißt `ghcr.io/damaurer/gymprint:qs-<sha>` mit dem gleitenden Tag `qs`.
- Signaturidentität der Testumgebung: `…/.github/workflows/ci.yml@refs/heads/qs` (`deploy/deploy.env.example`, `deploy/test/gymprint-deploy.test.sh`). Ein bestehender Server braucht die neue Zeile in `deploy.env`; die GitHub-Umgebung `staging` erlaubt dann nur den Branch `qs`.
- `release.yml` prüft, dass der Tag auf `master` liegt (bisher `main`).

## Folgen

- Fehler fallen in der CI erst beim Merge nach `qs` auf. Lokale Prüfung vor jedem Push bleibt Pflicht (Definition of Done, #2).
- Für Maurer einmalig: Branches `qs` und `master` anlegen (z. B. aus `develop`), in der Umgebung `staging` den Deployment-Branch auf `qs` umstellen. `main` wird nicht mehr gebraucht.
- Dependabot-PRs lösen keinen CI-Lauf mehr aus; sie werden lokal geprüft oder per `workflow_dispatch`.
