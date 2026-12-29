# ADR 0111: CI nur für Pull Requests nach `qs` und `main`

- Status: angenommen
- Datum: 02.12.2026, angepasst 03.12.2026
- Anlass: Wunsch von Maurer am 02.12.2026 („Tests nur beim Mergen von develop nach qs und von qs nach master“), am 03.12.2026 präzisiert: „die PR-Pipelines sollen nur noch bei PRs von develop auf qs und von qs auf main laufen“. Das Kontingent für GitHub Actions war am 26.11.2026 erschöpft.
- Bezug: ADR 0004 (CI/CD) · ADR 0028 (Testumgebung) · ADR 0096 (Produktion) · docs/02 §6
- Ersetzt teilweise: ADR 0004 (Auslöser, Check Abhängigkeitsprüfung, Branchschutz), ADR 0028 (staging aus `develop`), ADR 0096 (Release-Tags auf `main`)
- Hinweis: zuerst als zweite „ADR 0098“ angelegt (PR #251); die Nummer war schon an Datensicherung und Aufbewahrung (#125) vergeben, deshalb jetzt 0111.
- Ergänzt durch: ADR 0130 (eigener Workflow der nativen Apps, nur bei Änderungen unter `mobile/`)

## Kontext

`ci.yml` lief bisher für jeden Pull Request und jeden Push auf `develop` und `main`. Bei gestapelten Pull Requests (ein Issue je PR) und Korrekturen in der Prüfserie löst jeder Push einen vollständigen Lauf mit fünf Jobs aus, grob 10 bis 15 Minuten. Das private Repository hat im kostenlosen Plan 2.000 Minuten im Monat; das Kontingent war am 26.11.2026 aufgebraucht. Lokal laufen dieselben Prüfungen (`./mvnw verify`, `pnpm test:ci`, `pnpm e2e`) ohnehin vor jedem Push.

## Entscheidung

### Branch-Modell

`develop` (Entwicklung, Ziel der Issue-PRs) → `qs` (Abnahme, Testumgebung `staging`) → `main` (Releases). Übergänge nur per Pull Request.

### Auslöser von `ci.yml`

- `pull_request` mit Ziel `qs` oder `main`. Die Prüfjobs **Backend**, **Frontend**, **Sicherheit** und **End-to-End** laufen nur, wenn die Quelle passt: `develop` → `qs` oder `qs` → `main` (Bedingung `if` je Job über `github.head_ref` und `github.base_ref`). Andere PRs nach `qs` oder `main` (z. B. ein Feature-Branch direkt nach `qs`) zeigen die Jobs als übersprungen.
- `push` auf `qs`: nur **Image für staging** und **Auslieferung staging**. Geprüft wurde der Stand schon im PR `develop` → `qs`; ein zweiter voller Lauf nach dem Merge kostete die Minuten doppelt.
- `workflow_dispatch`, um bei Bedarf einen beliebigen Branch von Hand zu prüfen (nur Prüfjobs, keine Auslieferung).
- Kein Lauf für PRs auf `develop`, gestapelte Issue-PRs, Dependabot-PRs und Pushes auf `develop`, `main` oder Feature-Branches. Weitere Pushes auf `develop`, solange der PR nach `qs` offen ist, lösen dort einen neuen Lauf aus; der alte wird abgebrochen (`cancel-in-progress` nur für Pull Requests).

### Folgen für die Jobs

- **Abhängigkeitsprüfung** (`dependency-review-action`) entfällt: Sie war im privaten Repository ohnehin übersprungen (ADR 0004). Neue Abhängigkeiten prüfen weiter Trivy und das pnpm-Audit im Check **Sicherheit**.
- **Image für staging** und **Auslieferung staging** laufen nach dem Merge nach `qs` (bisher nach grünem Lauf auf `develop`). Das Image heißt `ghcr.io/damaurer/gymprint:qs-<sha>` mit dem gleitenden Tag `qs`.
- Signaturidentität der Testumgebung: `…/.github/workflows/ci.yml@refs/heads/qs` (`deploy/deploy.env.example`, `deploy/test/gymprint-deploy.test.sh`). Ein bestehender Server braucht die neue Zeile in `deploy.env`; die GitHub-Umgebung `staging` erlaubt dann nur den Branch `qs`.
- `release.yml` prüft, dass der Tag auf `main` liegt (bisher `main`).

## Folgen

- Fehler fallen in der CI erst im PR nach `qs` auf. Lokale Prüfung vor jedem Push bleibt Pflicht (Definition of Done, #2).
- Ein direkter Push auf `qs` ohne PR würde ungeprüft auf staging ausgerollt. Deshalb `qs` und `main` nur per Pull Request ändern (Branchschutz, sobald verfügbar).
- Für Maurer einmalig: Branches `develop`, `qs` und `main` anlegen, in der Umgebung `staging` den Deployment-Branch auf `qs` umstellen. `main` und `master` werden nicht mehr gebraucht.
