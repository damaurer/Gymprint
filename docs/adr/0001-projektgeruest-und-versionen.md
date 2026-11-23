# ADR 0001: Projektgerüst, Versionen und Paketstruktur

- Status: angenommen
- Datum: 23.11.2026
- Aufgabe: #25 (Schritt 2 von 115), Epic #3 Fundament
- Anforderungen: FA-AUTH-11, FA-ADM-06, TNFA-08, TNFA-09, E-03

## Kontext

Gymprint wird als JHipster-Monolith mit Angular-PWA umgesetzt (docs/02 §1 und §2). Das Grundgerüst soll reproduzierbar erzeugt werden und neu generierbar bleiben (TNFA-09). Eigene Anpassungen müssen vom Generat getrennt erkennbar sein.

## Entscheidung

### Erzeugung

- Quelle ist `jdl/app.jdl`. Erzeugt wird nicht interaktiv mit
  `pnpm dlx generator-jhipster@9.4.0 jdl jdl/app.jdl --skip-git --skip-install --force`.
- Der erste Commit des Gerüsts („unverändertes Generat“) enthält ausschließlich die Ausgabe des Generators. Alle Gymprint-Anpassungen folgen in eigenen Commits und sind im Code mit „Gymprint:“ kommentiert. Eine Neuerzeugung ohne eigene Änderungen ist damit gegen diesen Commit prüfbar; geprüft am 23.11.2026, einziger Unterschied ist das Entwicklungszertifikat `src/main/resources/config/tls/keystore.p12`, das je Lauf neu entsteht und deshalb nicht versioniert wird.
- Optionen: `monolith`, `oauth2`, PostgreSQL für Entwicklung und Betrieb (kein H2; Tests mit Testcontainers), Maven, Angular, Caffeine mit Hibernate-Cache, i18n mit Deutsch als Standard und Englisch, Paket `app.gymprint`, keine Cypress-Tests (End-to-End mit Playwright in #39), `nodePackageManager pnpm`.

### Festgeschriebene Versionen

| Baustein | Version | Festgeschrieben in |
|---|---|---|
| JHipster | 9.4.0 | `.yo-rc.json`, `package.json` (`generator-jhipster`), `pom.xml` (`jhipster-framework.version`) |
| Spring Boot | 4.1.1 | `pom.xml` (Parent) |
| Java | 21 (LTS) | `pom.xml` (`java.version`) |
| Angular | 22.1.6 (CLI 22.1.8) | `package.json` |
| TypeScript | 6.0.3 | `package.json` |
| Node | 24.21.0 | `pom.xml` (`node.version`), `package.json` (`engines`) |
| pnpm | 10.28.0 | `package.json` (`packageManager`), `pom.xml` (`pnpm.version`) |
| PostgreSQL (lokal) | 18.6 | `src/main/docker/postgresql.yml` |
| Keycloak (lokal) | 26.7.4 | `src/main/docker/keycloak.yml` |
| Frontend-Tests | Vitest 4.1.11 | `package.json` |

**Abweichung von docs/02 §2:** Dort steht „Spring Boot 3“. Die aktuelle JHipster-Hauptversion 9 bringt Spring Boot 4 mit; docs/02 verlangt zugleich die aktuelle JHipster-Hauptversion. Wir folgen JHipster. docs/02 wird in #129 angeglichen. PostgreSQL 18 erfüllt „16 oder neuer“, Keycloak 26.7 erfüllt „26 oder neuer“.

### Anpassungen am Generat

1. **pnpm im Maven-Build:** JHipster 9.4.0 stellt die Skripte in `package.json` auf pnpm um, der `frontend-maven-plugin` ruft aber weiter npm auf. Umgestellt auf `install-node-and-pnpm` und `pnpm` mit `install --frozen-lockfile`; die Skip-Schalter heißen entsprechend `-Dskip.installnodepnpm -Dskip.pnpm`. Die Härtung (Freigabeliste für Installationsskripte, Mindestalter, Audit) folgt in #26.
2. **Virtuelle Threads:** `spring.threads.virtual.enabled: true` in `application.yml` (blockierende Aufrufe zum LLM-Anbieter).
3. **Startseite:** JHipster-Beispielinhalte (Links, Demo-Zugangsdaten, Bild) durch einen übersetzten Platzhalter ersetzt; das Dashboard folgt in #76, die Willkommensseite in #42.
4. **Benutzerverwaltung:** Mit `oauth2` erzeugt JHipster keine Benutzerverwaltungsseiten; Benutzer werden nur in Keycloak verwaltet (FA-ADM-06). Die Betriebsansichten (Gesundheit, Metriken, Konfiguration, Logs, API) bleiben für #44.
5. **Klickdummy und Planungsdokumente:** `klickdummy/` und `docs/` sind von ESLint und Prettier ausgenommen, damit der statische Klickdummy (GitHub Pages, `.github/workflows/pages.yml`) unverändert bleibt.
6. **Keine Geheimnisse:** `keystore.p12` und `.env` sind in `.gitignore`; `.env.example` nennt die lokalen Werte. Die Keycloak-Zugangsdaten unter `src/main/docker/realm-config` und `application-secret-samples.yml` sind JHipster-Beispielwerte nur für die lokale Umgebung; der Realm `gymprint` folgt in #41.

### Paketstruktur

Die JHipster-Schichten bleiben: `domain`, `repository`, `service`, `web.rest`, `security`, `config`. Die Fachmodule aus docs/02 §3.1 bekommen eigene Pakete unter `app.gymprint`, angelegt mit `package-info.java`:

`sync`, `workout`, `ai`, `notification`, `importexport`, `gym`, `catalog`, `profile`, `program`, `admin`, `rival`.

Innerhalb eines Fachmoduls gilt dieselbe Schichtung (`<modul>.domain`, `<modul>.repository`, `<modul>.service`, `<modul>.web.rest`), damit die vorhandene ArchUnit-Regel (`TechnicalStructureTest`) greift. Weitere Module (z. B. für Übungsbibliothek oder Pläne) werden mit ihrer ersten Aufgabe angelegt. Die modulübergreifenden Regeln (Controller nicht auf Repositories, `ai` ändert Fachdaten nur über Services, `rival` liest `workout` nur über Domain-Events, kein Zugriff aus `ai` auf `rival`) prüft ArchUnit ab #31.

## Folgen

- `./mvnw verify` und `pnpm test` laufen ohne weitere Einrichtung; Integrationstests brauchen Docker (Testcontainers).
- Bei einem JHipster-Update wird neu erzeugt und das Ergebnis gegen die Anpassungsliste oben abgeglichen.
