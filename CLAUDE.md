# CLAUDE.md – Arbeitsregeln für Gymprint

Gymprint ist eine Trainings-App (Nachfolger von LOCALlift): JHipster-Monolith mit Spring Boot, der eine Angular-PWA ausliefert, PostgreSQL, Anmeldung über Keycloak (OAuth 2.0 / OIDC), KI-Agent auf dem Server mit Spring AI.

## Aufbau

| Pfad                         | Inhalt                                                                                                  |
| ---------------------------- | ------------------------------------------------------------------------------------------------------- |
| `jdl/app.jdl`                | Quelle der JHipster-Generierung (Anwendung; Entitäten folgen je Modul)                                  |
| `src/main/java/app/gymprint` | Backend; Schichten `domain`, `repository`, `service`, `web.rest`, `security`, Fachmodule siehe ADR 0001 |
| `src/main/resources/config`  | Spring-Konfiguration, Liquibase unter `liquibase/`                                                      |
| `src/main/webapp`            | Angular-PWA (`app/`, Übersetzungen in `i18n/de` und `i18n/en`)                                          |
| `src/main/docker`            | Docker-Compose-Dateien für PostgreSQL, Keycloak, Überwachung                                            |
| `docs/`                      | Planung (01 bis 07), ADRs unter `docs/adr/`                                                             |
| `klickdummy/`                | Statischer Klickdummy (GitHub Pages); nicht anfassen, außer über `klickdummy/tools/build.py`            |

## Befehle

Voraussetzungen: Java 21, Node 24.21, pnpm 10.28 (`corepack enable`), Docker.

| Zweck                                                | Befehl                                                                                                                       |
| ---------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------- |
| Abhängigkeiten Frontend                              | `pnpm install --frozen-lockfile`                                                                                             |
| Lokale Dienste (PostgreSQL, Keycloak)                | `pnpm run services:up`                                                                                                       |
| Backend starten (Profil dev)                         | `./mvnw`                                                                                                                     |
| Frontend mit Live-Reload                             | `pnpm start` (http://localhost:4200)                                                                                         |
| Backend-Tests (Unit und Integration, Testcontainers) | `./mvnw -ntp -Dskip.installnodepnpm -Dskip.pnpm verify`                                                                      |
| Frontend-Lint und Tests                              | `pnpm test`                                                                                                                  |
| Nur Lint                                             | `pnpm run lint`                                                                                                              |
| Formatierung prüfen                                  | `pnpm run prettier:check`                                                                                                    |
| Produktions-JAR                                      | `./mvnw -Pprod clean verify`                                                                                                 |
| Neu erzeugen aus JDL                                 | `pnpm dlx generator-jhipster@9.4.0 jdl jdl/app.jdl --skip-git --skip-install` (Anpassungen danach gegen ADR 0001 abgleichen) |

## Arbeitsregeln

- Umsetzung nach Fahrplan #2: die offene Aufgabe mit der kleinsten Nummer ist dran (Schritt n = Issue #(23+n)). Ein Issue ist ein Pull Request gegen `develop`, der PR schließt das Issue mit `Closes #…`.
- Conventional Commits mit Issue-Nummer, z. B. `feat(#54): …`.
- Definition of Done siehe #2 (Tests grün, i18n, Barrierefreiheit, Offline-Verhalten, Eigentümerprinzip, keine Inhalte in Logs, ADR bei Abweichungen).
- Sprachen: Dokumentation, Issues und Commit-Texte Deutsch; Code und Bezeichner Englisch; Oberflächentexte nur über Übersetzungsdateien (de, en).
- Generierten JHipster-Code nur anpassen, wo nötig, und die Stelle mit „Gymprint:“ kommentieren (TNFA-09).

## Feste Regeln

- Eigentümerprinzip: Eigentümer immer aus dem Sicherheitskontext, fremde IDs ergeben 404 (docs/02 §3.2).
- Keine generierten CRUD-Ressourcen nach außen; Benutzer nur in Keycloak (FA-ADM-06).
- Design-Tokens statt Farbwerten (`--gp-*`, docs/04, ab #32).
- Offline zuerst: Schreiben lokal und über die Warteschlange (docs/02 §3.6).
- Keine Trainings-, Ernährungs-, Chat- oder Standortinhalte in Logs (TNFA-05). Keine Geheimnisse im Repository.

## Verweise

docs/01 fachlich · docs/02 technisch · docs/03 Betrieb · docs/04 Responsive/Mobile First · docs/05 Entscheidungen · docs/06 Übungs-Grundbestand · Fahrplan #2 · ADRs unter `docs/adr/`
