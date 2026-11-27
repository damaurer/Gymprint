# CLAUDE.md – Arbeitsregeln für Gymprint

Gymprint ist eine Trainings-App (Nachfolger von LOCALlift): Spring-Boot-Monolith, der eine Angular-PWA ausliefert, PostgreSQL, Anmeldung über Keycloak (OAuth 2.0 / OIDC, Backend-for-Frontend), KI-Agent auf dem Server mit Spring AI. Kein JHipster (E-72, ADR 0001).

## Aufbau

| Pfad | Inhalt |
|---|---|
| `pom.xml`, `src/main/java/app/gymprint` | Backend; Schichten und Fachmodule siehe ADR 0001 |
| `src/main/resources` | `application.yml`, Liquibase unter `db/changelog/` |
| `keycloak/` | Realm `gymprint` als Code für keycloak-config-cli (`realm/` für alle Umgebungen, `local/` Testkonten `sportler1`/`sportler1`, `sportler2`/`sportler2`, `admin`/`admin` mit TOTP-Pflicht), auch für den Keycloak-Testcontainer; ADR 0015, Betrieb in `docs/betrieb/keycloak.md` |
| `keycloak/theme/` | Login- und E-Mail-Theme `gymprint` (nur Stil und Texte über `keycloak.v2`/`base`), gebaut als `target/gymprint-<version>-keycloak-theme.jar`; `tokens.css` und Schriften erzeugt `node tools/keycloak-theme.mjs` (ADR 0022) |
| `compose.yaml` | Lokale Dienste: PostgreSQL, Keycloak, Mailpit (http://localhost:8025) |
| `frontend/` | Angular-Workspace (`src/app/core`, `src/app/layout` (Rahmen), `src/app/features`, Übersetzungen in `public/i18n`, Tokens in `src/styles/tokens.scss`, Musterseite `/design`) |
| `deploy/` | Betrieb auf dem Server (ADR 0028): `compose.yaml` (PostgreSQL, Gymprint per Digest, Caddy), `Caddyfile`, `bin/gymprint-deploy` (Signatur prüfen, sichern, ausrollen, Rücksprung), Vorlagen `*.example`; Prüfung `deploy/test/check.sh`; Anleitung `docs/betrieb/testumgebung.md` |
| `.github/` | CI (`ci.yml`: Backend, Frontend, Sicherheit, Abhängigkeitsprüfung, End-to-End; auf `develop` danach Image signiert nach GHCR und Auslieferung auf staging), Release (`release.yml`), Dependabot; ADR 0004 |
| `docs/` | Planung (01 bis 07), ADRs unter `docs/adr/` |
| `klickdummy/` | Statischer Klickdummy (GitHub Pages); nicht anfassen, außer über `klickdummy/tools/build.py` |

## Befehle

Voraussetzungen: Java 21, Node 24.21, pnpm 10.34 (`corepack enable`), Docker.

| Zweck | Befehl |
|---|---|
| Alles bauen und testen (Frontend über pnpm, Backend mit Testcontainers) | `./mvnw verify` |
| Nur Backend-Tests | `./mvnw verify -Dskip.frontend` |
| Lokale Dienste starten · stoppen · zurücksetzen | `docker compose up -d` · `docker compose stop` · `docker compose down -v` |
| Backend starten (Profil `dev`, startet die Compose-Dienste mit) | `./mvnw spring-boot:run -Dskip.frontend` |
| Frontend mit Live-Reload (Proxy auf :8080) | `cd frontend && pnpm start` |
| Frontend-Tests (mit Kontrast-, Symbol-, Übersetzungs- und PWA-Prüfung) / Lint / Format | `cd frontend && pnpm test:ci` · `pnpm lint` · `pnpm format:check` |
| End-to-End-Tests gegen die gebaute App (Backend läuft oder wird gestartet) | `cd frontend && pnpm build && pnpm e2e` (einzelnes Gerät: `pnpm e2e --project=phone-chromium`) |
| Leistungsbudget prüfen (initiales JS ≤ 250 KB gzip) | `cd frontend && pnpm budget` |
| Container-Image lokal bauen | `./mvnw package jib:dockerBuild -DskipTests` (Image `gymprint:<version>`) |
| Image bauen und mit Trivy prüfen | `./mvnw verify -Pimage` |
| Ohne Schwachstellenprüfung (z. B. offline) | `./mvnw verify -Dskip.trivy` |
| Betriebsdateien prüfen (Skript-Tests, shellcheck, Caddyfile, Compose; Docker nötig) | `./deploy/test/check.sh` |
| Lieferkettenhärtung prüfen (Docker und Netz nötig) | `./tools/check-build-hardening.sh` · `cd frontend && ./tools/check-pnpm-hardening.sh` |

## Arbeitsregeln

- Umsetzung nach Fahrplan #2: die offene Aufgabe mit der kleinsten Nummer ist dran (Schritt n = Issue #(23+n)). Ein Issue ist ein Pull Request gegen `develop`, der PR schließt das Issue mit `Closes #…`.
- Conventional Commits mit Issue-Nummer, z. B. `feat(#54): …`.
- Definition of Done siehe #2 (Tests grün, i18n, Barrierefreiheit, Offline-Verhalten, Eigentümerprinzip, keine Inhalte in Logs, ADR bei Abweichungen).
- Sprachen: Dokumentation, Issues und Commit-Texte Deutsch; Code und Bezeichner Englisch; Oberflächentexte nur über Übersetzungsdateien (de, en).
- Frontend-Abhängigkeiten nur mit exakter Version und über pnpm; die Lockdatei wird mitgeliefert.
- Neue Pakete nur nach Prüfung von Lizenz, Pflegezustand und Größe; kein `pnpm add` ohne Begründung im PR. Installationsskripte werden in `frontend/pnpm-workspace.yaml` (`allowBuilds`) einzeln freigegeben oder abgelehnt, Audit-Ausnahmen nur mit Begründung und Ablaufdatum (ADR 0002).
- Backend-Abhängigkeiten ohne Versionsbereiche, `LATEST` oder `RELEASE`; Konflikte über `dependencyManagement` auflösen (Enforcer). Trivy-Ausnahmen nur in `.trivyignore.yaml` mit `statement` und `expired_at` (ADR 0003). Basis-Images immer per Digest.
- GitHub Actions nur per Commit-SHA mit Versionskommentar, `permissions` je Job minimal (Standard `contents: read`), kein `pull_request_target` (ADR 0004).

## Fachmodule und Schema (ADR 0005)

- Je Fachmodul unter `app.gymprint.<modul>`: `domain` (Entitäten), `repository` (Spring Data), `service` (Transaktionen, DTOs als Records, Abbildung von Hand; MapStruct nur, wenn es spürbar Arbeit spart), `web.rest` (fachliche Endpunkte von Hand). Vorlage: Beispielmodul `src/test/java/app/gymprint/example`.
- Entitäten erben von `app.gymprint.domain.AbstractEntity`: UUID ohne Generator (Client darf sie setzen, sonst `UUID.randomUUID()` im Dienst), `@Version`, `createdAt`/`updatedAt` in UTC über Auditing. Zeitzone des Sportlers nur für Tagesgrenzen (Profil, #43).
- Personenbezogene Entitäten erben von `app.gymprint.domain.OwnedEntity` (`ownerId` = Profil-ID), ihre Repositories von `app.gymprint.repository.OwnedRepository` mit nur eigentümergebundenen Methoden (`…OwnerId…` bzw. `@Param("ownerId")`, `requireOwned` für 404); kein `JpaRepository`. ArchUnit prüft das (ADR 0018).
- Eigentümer im Controller nur über `CurrentUserService.ownerId()`, Dienste bekommen ihn als Parameter. Jedes Modul liefert einen `UserDataContributor` (Export, Import, Löschung, Zählung) mit Reihenfolge aus `UserDataOrder`; ein Test bricht, wenn eine Entität mit `ownerId` keinen hat. Tabellen mit `owner_id` bekommen `fk_<tabelle>_user_profile` und `ix_<tabelle>_owner_id`. Datenauskunft und Kontolöschung (ADR 0027) laufen nur über diese Contributors: Datensätze eines Typs nacheinander schreiben (Export wird gestreamt), neuen Abschnitt in `docs/formate/gymprint-export.schema.json` beschreiben, neue Tabelle mit `owner_id` in `AccountDeletionIT` mit Testdaten ergänzen; Module mit lokaler Tabelle tragen ihren Abschnitt in `LOCAL_EXPORT_SECTIONS` (`frontend/src/app/core/data/user-data-export.ts`) ein.
- Übungsbibliothek (Modul `exercise`, ADR 0029): Grundbestand nur in `docs/daten/uebungen-grundbestand.json` ändern; der Build kopiert ihn in den Klassenpfad, Liquibase gleicht ihn beim nächsten Start über die Slug-ID ab (`runOnChange`, Prüfsumme der Datei). Normierte Werte als Enums mit `WireValue` (in API und Datenbank klein mit Unterstrich). Die Bibliotheksversion zählen Trigger; Suche nur über `ExerciseSearchText` normalisieren. Im Client (ADR 0030) Übungen nur über `ExerciseLibraryService.exercises()` (Spiegel, auch offline) lesen und über `ExerciseSearchIndex` suchen (`normalizeSearchText` muss `ExerciseSearchText` entsprechen); normierte Werte übersetzt der Bereich `exercises` (`exercises.value.<feld>.<wert>`). Eigene Übungen (ADR 0031) liegen in derselben Tabelle (`Exercise` ist `OptionallyOwned`, eigene Abfragen nur mit `OwnerId`); Module mit Verweisen auf Übungen melden Verwendungen über `ExerciseUsage` (Server) und `EXERCISE_USAGE` (Client) und hängen sie beim Zusammenführen über `ExerciseMergeParticipant` um (in der Transaktion der Administration, #57); `ExerciseUsage.countUses` ordnet die Prüfliste. Administration der Bibliothek (ADR 0032): Änderungen über `ExerciseAdminService` (markiert Korrekturen mit `curated_at`, die ein Dateiimport stehen lässt), Import neuer Fassungen über `ExerciseImportService` (Vorschau = zurückgerollter Probelauf); Admin-Aktionen protokolliert `AdminAuditService.record` in derselben Transaktion, nur mit Verweisen und Zählungen.
- Trainingspläne (Modul `plan`, ADR 0033): nur über die Synchronisation (`PlanSyncHandler`, Versionsprüfung mit Drei-Wege-Zusammenführung `PlanMerge` gegen `workout_plan_revision`); `exercises` geht immer als vollständige Liste, Planübungen behalten ihre UUID. Geschätzte Dauer nur über `PlanDuration` bzw. `estimatePlanDuration` (gemeinsame Fälle in `src/test/resources/plan/duration-cases.json`). Im Client Pläne nur über `PlanService`; versionsgeprüfte Entitäten stehen in `VERSION_CHECKED_ENTITIES` (Zusammenfassen nicht gesendeter Änderungen, eine Operation je Objekt und Stapel, Basis nachsetzen). Konflikt-Sheet-Texte je Entität über `CONFLICT_PRESENTERS`. Planwerte je Erfassungsart nur über `TRACKING_SPECS` (`core/plans/set-fields.ts`, ADR 0034): einseitig = Satzpaare mit `side`, Pausenintensität eines Intervalls in `params.restIntensity`; Satzkarten je Art hinter `SetCard`/`gp-set-card`. Gruppen (ADR 0035): Art und `groupParams` stehen in jeder Planübung der Gruppe, Gruppen hängen zusammen (`PlanGroups.consistent` bzw. `groupsConsistent`); Gruppen im Client nur über `core/plans/plan-groups.ts` ändern.
- Kennzahlen und Bestleistungen (ADR 0040): Regeln nur in `WorkoutMetrics` (Server) und `core/workout/metrics.ts` (Client), beide gegen `docs/formate/kennzahlen-fixtures.json` getestet; neue Regel zuerst als Fall dort. Der Server rechnet maßgeblich (`SessionCalculator`), aktuelle Bestwerte in `personal_record` über `PersonalRecordService`; nach Import und Zusammenführen `WorkoutRecalculation.recalculate` (keine Domänenereignisse), Statistik und Kontrahenten hängen sich dort ein. Erfassung im Training je Art (ADR 0041): Satzart, Anstrengung und Notiz als `mark` des aktiven Satzes (`markSet`), Aufwärmsätze verbrauchen keinen Zielsatz (`workSets`), einseitig zählen Paare (`setLabels`, `doneCount`, `secondSide`); Kennzahlen je Übung über `exerciseSummary` bzw. `WorkoutMetrics.summary`. Timer von Halten, Intervall und Ausdauer (ADR 0042) nur als Zeitstempel in `state.timer` (`core/workout/set-timer.ts`, `startTimer`/`stopTimer`); Verpasstes nachholen, nicht nachspielen; Felder nur der Erfassung (Steigung, Kalorien, Puls) in `LOG_ONLY_FIELDS`. Gruppen im Training (ADR 0043): Ziele je Runde beim Start über `groupTargets`, Sätze tragen `round` (AMRAP-Rest `partial`); AMRAP und EMOM nur als Uhr der Gruppe in `state.roundClock` über `core/workout/round-format.ts`; Bestleistung `amrap_rounds` je Zeitfenster.
- Liquibase: Changelogs je Modul unter `db/changelog/<modul>/NNNN-<beschreibung>.yaml`, Modul per `includeAll` in `db.changelog-master.yaml`. Changeset-ID `<modul>-NNNN-<beschreibung>`, Autor `gymprint`. Ein Changeset je Änderung; bestehende Changesets nie ändern. Spalten umbauen über zwei Releases: erweitern, umstellen, aufräumen. Tabellen und Spalten `snake_case` im Singular; Namen immer angeben: `pk_<tabelle>`, `fk_<tabelle>_<ziel>`, `ux_<tabelle>_<spalten>`, `ix_<tabelle>_<spalten>`. Zeitpunkte `timestamp with time zone`. `ddl-auto: validate` bleibt.
- Tests: Repository- und Dienst-Tests erben von `app.gymprint.test.AbstractRepositoryIT`, Testdaten über Builder je Entität, `newOwner()`/`newUser()` und `TestIds`. Jede Ressource bekommt `expectNotFoundForOtherUser(…)` (zweite Person erhält 404). Test-Tabellen unter `src/test/resources/db/changelog/test/`.

## Querschnitt (ADR 0006)

- Fehler als Problem Details mit `type` aus `ProblemTypes` und `errorKey`; fachliche Fehler als Unterklasse von `GymprintException`, Schlüssel in `public/i18n/de.json` und `en.json`. Fremde IDs: `NotFoundException` (404).
- Logs nur über SLF4J, nie mit Inhalten oder Request-Bodies; neue Abfrageparameter sind im Anfrageprotokoll automatisch maskiert.
- Teure oder missbrauchbare Endpunkte bekommen `@RateLimited` und eine Grenze unter `gymprint.rate-limits`.
- CSP nicht aufweichen: keine Inline-Skripte, kein `'unsafe-inline'`; Angular-Stile laufen über die Nonce.
- Geplante Aufgaben mit `@Scheduled` (Zeitplan als Eigenschaft, `-` schaltet ab) und `@SchedulerLock` (ShedLock, Tabelle `shedlock`), Uhr immer über die `Clock`-Bean (ADR 0021).
- Architekturregeln in `src/test/java/app/gymprint/ArchitectureRules.java`.

## Feste Regeln

- Eigentümerprinzip: Eigentümer immer aus dem Sicherheitskontext, fremde IDs ergeben 404 (docs/02 §3.2).
- Keine generischen CRUD-Ressourcen nach außen; Benutzer nur in Keycloak (FA-ADM-06).
- Design-Tokens statt Farbwerten (`--gp-*`, docs/04, ADR 0007): feste Werte nur in `frontend/src/styles/tokens.scss`, Haltepunkte über `@use 'breakpoints' as bp`, Licht und Bewegung über die Klassen aus `styles/_effects.scss`. Neue Text- oder Flächenfarben bekommen ein Paar im Kontrasttest (`frontend/tools/contrast.test.mjs`). Nach Änderungen an den Tokens `node tools/keycloak-theme.mjs`, sonst bricht `pnpm test:ci`.
- Bausteine aus `frontend/src/app/shared/ui/` (ADR 0009) statt eigener Varianten; Referenz unter `/dev/ui` (nur `pnpm start`). Komponententests mit Testing Library über Rollen und Namen und `expectNoA11yViolations()` (axe) aus `src/testing/a11y.ts`. Neue Bildschirme bekommen einen E2E-Test unter `frontend/e2e/<bereich>.e2e.ts` mit `test` aus `e2e/fixtures.ts`; axe prüft dort automatisch hell und dunkel (ADR 0014).
- Overlays und Formulare (ADR 0010): Rückfragen über `ConfirmService`, Erfassungsmasken und Aktionslisten über `SheetService` (Bottom Sheet, ab 900 px Dialog, Zurück-Geste über `BackStackService`), Felder als `gp-field` mit `[gpInput]`; kein eigenes Overlay neben Angular CDK.
- App-Rahmen (ADR 0011): neue Bereiche als `features/<bereich>/<bereich>.routes.ts` per `loadChildren`, Titel und Zurück-Ziel über `data` (`PageData`), Seiteninhalt beginnt bei `h2`; Kopfzeilenaktion über `*gpHeaderAction`; Tastaturkürzel nur über `ShortcutService.register`, nie über eigene `keydown`-Listener am Dokument.
- Sprache und Formate (ADR 0012): Übersetzungen eines Bereichs unter `public/i18n/<bereich>/de.json` und `en.json`, angemeldet per `canMatch: [withAreaTranslations('<bereich>')]`; Schlüssel `bereich.bildschirm.element`. Zahlen, Gewichte, Dauer, Distanz und Daten nur über `FormatService` bzw. die Pipes aus `core/format`; Gewichte immer in kg mit einer Nachkommastelle speichern (`normalizeKg`, `unitToKg`). Sprache, Einheit und Design über `PreferencesService`.
- Symbole nur über `<gp-icon name="…">` aus `frontend/src/icons/` (ADR 0008); neues Symbol als SVG auf 24 × 24 ablegen, dann `node tools/icons.mjs`. Symbolschaltflächen brauchen einen Namen (`aria-label` oder `label`). Logo über `<gp-logo>`; App-Icons nach Änderung der Marke mit `node tools/app-icons.mjs` neu erzeugen.
- Offline zuerst: Schreiben lokal und über die Warteschlange (docs/02 §3.6): im Client nur über `LocalStore.write` (Objekt und Operation in einer IndexedDB-Transaktion, Datenbank je Person), Lesen über `LocalStore.live`; neue lokale Tabellen als neue Version in `core/offline/local-schema.ts` mit Test in `MIGRATION_TESTS` (ADR 0024). Den Abgleich macht `SyncService` (ADR 0025); Schaltflächen, die nur online gehen, bekommen `gpOnlineOnly`, Konflikte mit zwei Fassungen zeigt `ConflictService`. Synchronisierte Entitäten bekommen einen `SyncHandler` (Vorlage `EntitySyncHandler` mit `ConflictRule`, Beispiel `ExampleNoteSyncHandler`); jede Änderung an ihnen, auch außerhalb der Warteschlange, meldet `SyncChangeRecorder.record` in derselben Transaktion (ADR 0023). Einstellungen der Person über `SettingsService` (synchronisiert, Modul `settings`, ADR 0026), Gerätebezogenes über `DeviceSettingsService`; Fachmodule fragen „KI-Trainer verwenden“ über `UserSettingsService.aiEnabled` ab. Service Worker in `frontend/src/sw/sw.ts` ohne Bibliothek, gebaut von `tools/sw-build.mjs` (ADR 0013); Updates aktivieren sich nur nach Bestätigung, Sicherungen vor dem Wechsel über `PwaUpdateService.beforeActivate`. API-Antworten cacht der Service Worker nicht.
- Anmeldung und Sitzung (ADR 0017): Sitzung und Tokens nur auf dem Server (Spring Session JDBC, Tabelle `http_session`), nie im Browser. Abmelden aus der Oberfläche über `SignOutService.signOut()` (prüft die Warteschlange, löscht lokale Daten nur auf Wunsch und nur bei leerer Warteschlange), das danach `AccountService.logout()` aufruft (Formular-POST mit CSRF); alles im Rahmen schützt `signedInGuard`. Ein 401 löscht nie lokale Daten, sondern setzt `AccountService.sessionExpired`.
- Administration (ADR 0019): neue Admin-Bereiche als `AdminArea`-Bean (Schlüssel, offene Punkte), Kindroute in `features/admin/admin.routes.ts` und Eintrag in `ADMIN_PAGES`; Seiten mit `gp-admin-page` und Tabellen über `gp-data-table` (Karten auf dem Smartphone). `/api/admin/**` und `/management/**` nur `ROLE_ADMIN`; Geheimnisse in `env`/`configprops` maskiert `ActuatorConfiguration`.
- Datenschutz (ADR 0020): Fachendpunkte unter `/api/**` verlangen die Einwilligung in die aktuellen Datenschutzhinweise (`ConsentRequiredInterceptor`, 403 `consent-required`); ausgenommen nur `/api/account/**`, `/api/public/**`, `/api/admin/**`. Im Client schützt `consentGuard` Rahmen und Training. Texte aus der Administration nur über `gp-markdown`, nie über `innerHTML`. Tests: `newUser()` hat zugestimmt, `newUserWithoutConsent()` nicht.
- Spring-Profile: `dev` gegen die Compose-Dienste, `test` gegen Testcontainers (kein H2). Entwicklungsdaten nur unter `db/changelog/dev/` (Liquibase-Kontext `dev`). Integrationstests importieren `PostgresTestcontainer` und bei Bedarf `KeycloakTestcontainer`.
- Keine Trainings-, Ernährungs-, Chat- oder Standortinhalte in Logs (TNFA-05). Keine Geheimnisse im Repository; das Client-Geheimnis kommt aus `GYMPRINT_OIDC_CLIENT_SECRET`.

## Verweise

docs/01 fachlich · docs/02 technisch · docs/03 Betrieb · docs/04 Responsive/Mobile First · docs/05 Entscheidungen · docs/06 Übungs-Grundbestand · Fahrplan #2 · ADRs unter `docs/adr/`
