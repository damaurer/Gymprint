# Gymprint

![Status: Konzept](https://img.shields.io/badge/Status-Konzept-FFC24D)
![Phase: Planung abgeschlossen](https://img.shields.io/badge/Phase-Planung%20abgeschlossen-22E6FF)
[![Klickdummy](https://img.shields.io/badge/Klickdummy-GitHub%20Pages-B65CFF)](https://damaurer.github.io/Gymprint/)

> [!IMPORTANT]
> **Dieses Repository ist ein Konzept.** Es enthält die vollständige Planung, den Designentwurf und einen klickbaren Prototyp. Das Projektgerüst (Spring Boot und Angular) steht; die fachliche Umsetzung folgt Schritt für Schritt nach dem Fahrplan (siehe unten).

**Klickdummy ansehen:** <https://damaurer.github.io/Gymprint/>

## Worum es geht

Gymprint ist eine Trainings-App für strukturiertes Krafttraining und der Nachfolger von [LOCALlift](https://github.com/damaurer/localift). LOCALlift lief vollständig im Browser; Gymprint wird eine richtige Mehrbenutzer-Anwendung mit Server, behält aber den Kern: Training muss im Studio schnell, verlässlich und auch ohne Netz funktionieren.

Die wichtigsten Ideen:

- **Pläne, die zum Gym passen.** Mitglieder erfassen ihr Gym, die Geräte und welche Übungen an welchem Gerät gehen. Einmal Erfasstes steht allen zur Verfügung; die Community pflegt die Daten gemeinsam, ohne Verwalterrolle. Training ohne Gym (zu Hause, unterwegs) ist genauso möglich.
- **Sätze mit einem Tippen oder per Stimme erfassen.** Das aktive Training ist der wichtigste Bildschirm. Gewicht und Wiederholungen sind vorbelegt, ein Tippen schließt den Satz ab. Sprachbefehle werden auf dem Gerät mit einem kleinen Whisper-Modell erkannt, es gibt eigene Erfassungsarten für Halten, Intervalle, Ausdauer und einseitige Übungen.
- **Ein KI-Trainer, der erklärt.** Ein Agent auf dem Server erstellt das Programm aus den Geräten des Gyms und freiwilligen Angaben aus einem Erstgespräch (Text oder Sprache). Änderungen am Plan schlägt er vor, begründet jede einzelne und übernimmt sie nur mit Zustimmung.
- **Offline zuerst.** Die ganze App ist offline nutzbar, nur der KI-Trainer braucht eine Verbindung. Eingaben landen zuerst im Browser und werden später synchronisiert.
- **Kontrahenten-Modus.** Freiwillig und nur per Einwilligung: Freunde sehen, wann du trainierst und wann du eine Bestleistung schaffst, und können mit vorgegebenen Reaktionen antworten.
- **Datenschutz.** Registrierung nur auf Einladung, Nutzer sehen sich gegenseitig nicht (außer im Kontrahenten-Modus), Daten und Sicherungen liegen auf Servern in Deutschland, an den KI-Anbieter gehen nur anonymisierte Daten.

### Technik im Überblick

| Bereich | Entscheidung |
|---|---|
| Anwendung | Spring-Boot-Monolith, liefert eine Angular-PWA aus |
| Daten | PostgreSQL, im Browser IndexedDB mit Synchronisationswarteschlange |
| Anmeldung | OAuth 2.0 / OpenID Connect mit Keycloak, Registrierung nur per Einladung |
| KI | Agent auf dem Server mit Spring AI, externes Top-Modell, Daten anonymisiert |
| Sprache | Whisper im Browser, Befehlsauswertung mit lokalem Vorfilter und Offline-Rückfall |
| Betrieb | Container auf einem Server in Deutschland, ohne Geokodierungs- oder Kartendienst |
| Design | Eigenes Designsystem „Neon Flow“, Mobile First, dunkel und hell |

## Klickdummy

Der Klickdummy unter [`klickdummy/`](klickdummy/) zeigt alle **88 Screens** des Designentwurfs „Neon Flow“, jeweils als Smartphone, Tablet und Desktop in dunkel und hell (493 Fassungen). Er ist rein statisch, hat kein Backend und speichert keine Eingaben.

- **Ansehen:** <https://damaurer.github.io/Gymprint/> (wird bei jedem Push auf den Standard-Branch über GitHub Actions veröffentlicht).
- **Bedienung:** Die Schaltflächen führen zum passenden nächsten Screen, zum Beispiel Anmelden → Datenschutz → Erstgespräch → Planvorschlag oder Workout starten → Satz abschließen → Pause → Training beenden → Ergebnis. Die Leiste oben wechselt Format und Thema, blättert mit ‹ › (oder den Pfeiltasten) durch alle Screens und markiert unter „Klickbereiche“, wo es weitergeht.
- **Lokal öffnen:** `python3 -m http.server -d klickdummy 8000` und <http://localhost:8000> aufrufen.
- **Aktualisieren:** Die Screens kommen aus dem Design-Canvas. Nach Änderungen dort die Dateien `project/*.dc.html` exportieren und `python3 klickdummy/tools/build.py <export-ordner> <design/screens.md>` ausführen. Die Klickpfade stehen in [`klickdummy/assets/klickdummy.js`](klickdummy/assets/klickdummy.js).

## Entwicklung

Voraussetzungen: Java 21, Node 24.21, pnpm 10.34 (`corepack enable`), Docker.

```bash
docker compose up -d                          # PostgreSQL, lokaler Keycloak (Realm gymprint) und Mailpit
./mvnw spring-boot:run -Dskip.frontend        # Backend im Profil dev auf http://localhost:8080
cd frontend && pnpm install && pnpm start     # Frontend mit Live-Reload auf http://localhost:4200
docker compose stop                           # Dienste anhalten (Daten bleiben)
docker compose down -v                        # Zurücksetzen: Datenbank leeren, Realm beim nächsten Start neu importieren
```

Lokale Testkonten: `sportler1` / `sportler1` und `sportler2` / `sportler2` (Rolle Mitglied), `admin` / `admin` (Administration). E-Mails von Keycloak (z. B. Einladungen aus Administration → Einladungen oder „Passwort vergessen“) landen in Mailpit unter <http://localhost:8025>, die Keycloak-Verwaltung liegt unter <http://localhost:9080/admin> (`admin` / `admin`).

Integrationstests starten PostgreSQL und Keycloak selbst über Testcontainers. Für schnelle Wiederholungen lokal `testcontainers.reuse.enable=true` in `~/.testcontainers.properties` eintragen; die Container bleiben dann zwischen den Läufen stehen. Tests: `./mvnw verify` baut Backend und Frontend und führt alle Tests aus (Integrationstests mit Testcontainers). Weitere Befehle und Arbeitsregeln stehen in [CLAUDE.md](CLAUDE.md), Versionen und Aufbau in [ADR 0001](docs/adr/0001-projektgeruest-und-versionen.md).

## Planungsdokumente

Die Planung liegt unter [`docs/`](docs/) und ist abgeschlossen; alle offenen Entscheidungen sind getroffen.

| Dokument | Inhalt |
|---|---|
| [Fachliche Anforderungen](docs/01-fachliche-anforderungen.md) | Zielbild, Rollen, Begriffe, alle funktionalen Anforderungen mit IDs, fachliche Regeln, Migration aus LOCALlift, Abnahmekriterien |
| [Technische Anforderungen](docs/02-technische-anforderungen.md) | Architektur, Stack, Datenmodell, API, Keycloak, Offline-Synchronisation, serverseitiger KI-Agent, Push, Import/Export, Lehren aus LOCALlift |
| [Betriebshandbuch](docs/03-betriebshandbuch.md) | Teil A: Bedienung sämtlicher Funktionen. Teil B: Installation, Konfiguration, Updates, Überwachung, Sicherung, Störungsbehebung |
| [Aufbau Responsive / Mobile First](docs/04-aufbau-responsive-mobile-first.md) | Textuelle Beschreibung des Oberflächenaufbaus je Bildschirm und Haltepunkt |
| [Offene Entscheidungen](docs/05-offene-entscheidungen.md) | Alle Entscheidungen mit Datum; keine mehr offen |
| [Übungs-Grundbestand](docs/06-uebungs-grundbestand.md) | Herkunft, Lizenzen, Umfang und offene Punkte der Übungsdatei [`docs/daten/uebungen-grundbestand.json`](docs/daten/uebungen-grundbestand.json) |

Das Benutzerhandbuch (docs/07) ist in Arbeit ([PR #1](https://github.com/damaurer/Gymprint/pull/1)).

## Aufbauschritte

Die Umsetzung ist als GitHub-Issues geplant: der [Fahrplan #2](https://github.com/damaurer/Gymprint/issues/2), **20 Epics** ([#3](https://github.com/damaurer/Gymprint/issues/3) bis [#22](https://github.com/damaurer/Gymprint/issues/22)) und **115 Aufgaben** ([#24](https://github.com/damaurer/Gymprint/issues/24) bis [#138](https://github.com/damaurer/Gymprint/issues/138)). Vorher klärt [#23](https://github.com/damaurer/Gymprint/issues/23) zwölf kleine Abweichungen zwischen Design und Planung.

So wird gearbeitet:

- **Streng linear:** Die offene Aufgabe mit der kleinsten Nummer ist die nächste. Schritt *n* ist Issue #(23 + *n*).
- **Ein Issue ist ein Pull Request** gegen `develop`, zugeschnitten auf einen Durchgang.
- **Abhängigkeiten zeigen nur rückwärts.** Jedes Issue nennt Ziel, Umsetzungsempfehlung, Akzeptanzkriterien, Abhängigkeiten, die betroffenen Screens und die Anforderungs-IDs.
- **Umfang:** MVP sind Schritt 1 bis 107 (Go-live mit [#130](https://github.com/damaurer/Gymprint/issues/130)), Ausbaustufe 2 sind Schritt 108 bis 112, Schritt 113 bis 115 (Übungsanimationen) sind optional.
- **Definition of Done:** Akzeptanzkriterien erfüllt, Tests grün (Unit, Integration mit Testcontainers, E2E mit Playwright und axe), alle Texte übersetzbar, barrierefrei (Trefferflächen ab 48 px, im Training 56 px), Offline-Verhalten wie gefordert, keine Trainings- oder Gesundheitsdaten in Logs.

### Phasen im Überblick

| Phase | Schritte | Inhalt |
|---|---|---|
| 1. Fundament | 1 bis 17 | Repository, Build, Lieferkette, CI/CD, Designsystem, App-Rahmen, PWA, Whisper-Spike |
| 2. Konto und Offline-Kern | 18 bis 30 | Keycloak, Anmeldung, Einwilligung, Einladungen, Synchronisation, Export und Kontolöschung, Testumgebung |
| 3. Training (erste Eigennutzung) | 31 bis 56 | Übungsbibliothek, Pläne, aktives Training, Erfassungsarten, Sprache offline, Historie, Dashboard, Statistik |
| 4. Gyms, Erinnerungen, Ernährung, Umzug | 57 bis 72 | Gyms und Geräte, Geokodierung, Moderation, Web-Push, Ernährung, Import aus LOCALlift |
| 5. KI und Programm | 73 bis 91 | Spring AI, Anonymisierung, Agent, Planerzeugung, KI-Chat, Fitnessprofil, Programm, Planvorschläge, Erstgespräch |
| 6. Kontrahenten-Modus | 92 bis 99 | Einwilligung, Verbinden per QR- oder Zahlencode, Mitteilungen, Reaktionen, Melden und Blockieren |
| 7. Start (MVP) | 100 bis 107 | Produktion, Überwachung, Sicherung, Last- und Barrierefreiheitstests, Abnahme, Go-live |
| 8a. Ausbaustufe 2 | 108 bis 112 | Herstellerkataloge und Gym-Vorlagen |
| 8b. Optional | 113 bis 115 | Übungsanimationen und Körperkarte |

### Alle Schritte

<details>
<summary><strong>1. Fundament</strong> · Schritt 1 bis 17, #24 bis #40</summary>

Repository, Build, Lieferkette, Designsystem, App-Rahmen, PWA, Whisper-Spike.

| Schritt | Issue | Aufgabe | Epic |
|---|---|---|---|
| 1 | [#24](https://github.com/damaurer/Gymprint/issues/24) | Repository vorbereiten: Branches, Vorlagen, Design-Quellen und CLAUDE.md | [#3](https://github.com/damaurer/Gymprint/issues/3) Fundament |
| 2 | [#25](https://github.com/damaurer/Gymprint/issues/25) | Projektgerüst mit Spring Boot und Angular aufsetzen und Versionen festschreiben | [#3](https://github.com/damaurer/Gymprint/issues/3) Fundament |
| 3 | [#26](https://github.com/damaurer/Gymprint/issues/26) | pnpm sicher konfigurieren (Frontend-Lieferkette) | [#3](https://github.com/damaurer/Gymprint/issues/3) Fundament |
| 4 | [#27](https://github.com/damaurer/Gymprint/issues/27) | Maven-Lieferkette, SBOM und Container-Image (Jib) | [#3](https://github.com/damaurer/Gymprint/issues/3) Fundament |
| 5 | [#28](https://github.com/damaurer/Gymprint/issues/28) | Lokale Entwicklungsumgebung mit Docker Compose und Testcontainers | [#3](https://github.com/damaurer/Gymprint/issues/3) Fundament |
| 6 | [#29](https://github.com/damaurer/Gymprint/issues/29) | CI/CD mit GitHub Actions | [#3](https://github.com/damaurer/Gymprint/issues/3) Fundament |
| 7 | [#30](https://github.com/damaurer/Gymprint/issues/30) | Domänenbasis sowie Modul- und Liquibase-Konventionen | [#3](https://github.com/damaurer/Gymprint/issues/3) Fundament |
| 8 | [#31](https://github.com/damaurer/Gymprint/issues/31) | Backend-Querschnitt: Fehlerformat, Logging, Sicherheitsheader, Ratenbegrenzung, ArchUnit | [#3](https://github.com/damaurer/Gymprint/issues/3) Fundament |
| 9 | [#32](https://github.com/damaurer/Gymprint/issues/32) | Design-Tokens, Schriften und Themes | [#4](https://github.com/damaurer/Gymprint/issues/4) Designsystem |
| 10 | [#33](https://github.com/damaurer/Gymprint/issues/33) | Symbole, Logo und App-Icons | [#4](https://github.com/damaurer/Gymprint/issues/4) Designsystem |
| 11 | [#34](https://github.com/damaurer/Gymprint/issues/34) | Basisbausteine I: Zahleneingabe, Karte, Liste, Chip, Toast, Zustände | [#4](https://github.com/damaurer/Gymprint/issues/4) Designsystem |
| 12 | [#35](https://github.com/damaurer/Gymprint/issues/35) | Basisbausteine II: Bottom Sheet, Dialog, Aktionsleiste, Formulare | [#4](https://github.com/damaurer/Gymprint/issues/4) Designsystem |
| 13 | [#36](https://github.com/damaurer/Gymprint/issues/36) | App-Rahmen: Kopfzeile, Navigation, Statuszeile, KI-Schaltfläche, Tastaturkürzel | [#4](https://github.com/damaurer/Gymprint/issues/4) Designsystem |
| 14 | [#37](https://github.com/damaurer/Gymprint/issues/37) | Mehrsprachigkeit, Formatierung und Darstellungseinstellungen | [#4](https://github.com/damaurer/Gymprint/issues/4) Designsystem |
| 15 | [#38](https://github.com/damaurer/Gymprint/issues/38) | PWA-Grundlage: Service Worker, Manifest, Updates, Installation | [#4](https://github.com/damaurer/Gymprint/issues/4) Designsystem |
| 16 | [#39](https://github.com/damaurer/Gymprint/issues/39) | End-to-End-Tests, Barrierefreiheitsprüfung und Leistungsbudget | [#4](https://github.com/damaurer/Gymprint/issues/4) Designsystem |
| 17 | [#40](https://github.com/damaurer/Gymprint/issues/40) | Spike: Spracherkennung mit Whisper im Browser (E-46) | [#18](https://github.com/damaurer/Gymprint/issues/18) Sprache |

</details>

<details>
<summary><strong>2. Konto und Offline-Kern</strong> · Schritt 18 bis 30, #41 bis #53</summary>

Keycloak, Anmeldung, Einwilligung, Einladungen, Synchronisation, Einstellungen, Export und Kontolöschung, Testumgebung.

| Schritt | Issue | Aufgabe | Epic |
|---|---|---|---|
| 18 | [#41](https://github.com/damaurer/Gymprint/issues/41) | Keycloak-Realm gymprint als versionierte Konfiguration | [#5](https://github.com/damaurer/Gymprint/issues/5) Konto |
| 19 | [#42](https://github.com/damaurer/Gymprint/issues/42) | Anmeldung, Sitzung und Abmeldung (Backend-for-Frontend) | [#5](https://github.com/damaurer/Gymprint/issues/5) Konto |
| 20 | [#43](https://github.com/damaurer/Gymprint/issues/43) | Benutzerprofil, Eigentümerprinzip und Datenverträge der Module | [#5](https://github.com/damaurer/Gymprint/issues/5) Konto |
| 21 | [#44](https://github.com/damaurer/Gymprint/issues/44) | Administrationsbereich: Rahmen und Betriebsansichten | [#5](https://github.com/damaurer/Gymprint/issues/5) Konto |
| 22 | [#45](https://github.com/damaurer/Gymprint/issues/45) | Datenschutzhinweise und Einwilligung | [#5](https://github.com/damaurer/Gymprint/issues/5) Konto |
| 23 | [#46](https://github.com/damaurer/Gymprint/issues/46) | Einladungen über die Keycloak-Admin-API | [#5](https://github.com/damaurer/Gymprint/issues/5) Konto |
| 24 | [#47](https://github.com/damaurer/Gymprint/issues/47) | Keycloak-Theme und E-Mail-Vorlagen im Gymprint-Design | [#5](https://github.com/damaurer/Gymprint/issues/5) Konto |
| 25 | [#48](https://github.com/damaurer/Gymprint/issues/48) | Synchronisation auf dem Server: Warteschlange, Änderungsfolge, Erstbefüllung | [#6](https://github.com/damaurer/Gymprint/issues/6) Offline-Kern |
| 26 | [#49](https://github.com/damaurer/Gymprint/issues/49) | Lokale Datenhaltung im Browser: IndexedDB, Outbox und Kontobindung | [#6](https://github.com/damaurer/Gymprint/issues/6) Offline-Kern |
| 27 | [#50](https://github.com/damaurer/Gymprint/issues/50) | Synchronisationsdienst im Client und Offline-Statusanzeige | [#6](https://github.com/damaurer/Gymprint/issues/6) Offline-Kern |
| 28 | [#51](https://github.com/damaurer/Gymprint/issues/51) | Einstellungen als erstes synchronisiertes Fachobjekt | [#6](https://github.com/damaurer/Gymprint/issues/6) Offline-Kern |
| 29 | [#52](https://github.com/damaurer/Gymprint/issues/52) | Datenauskunft (Export) und Kontolöschung | [#5](https://github.com/damaurer/Gymprint/issues/5) Konto |
| 30 | [#53](https://github.com/damaurer/Gymprint/issues/53) | Testumgebung auf dem Server in Deutschland (E-08) | [#20](https://github.com/damaurer/Gymprint/issues/20) Qualität und Start |

</details>

<details>
<summary><strong>3. Training (erste Eigennutzung)</strong> · Schritt 31 bis 56, #54 bis #79</summary>

Übungsbibliothek, Pläne, aktives Training mit allen Erfassungsarten, Sprachbefehle offline, Historie, Dashboard, Statistik.

| Schritt | Issue | Aufgabe | Epic |
|---|---|---|---|
| 31 | [#54](https://github.com/damaurer/Gymprint/issues/54) | Übungsbibliothek: Datenmodell, Grundbestand und Suche (Backend) | [#7](https://github.com/damaurer/Gymprint/issues/7) Übungsbibliothek |
| 32 | [#55](https://github.com/damaurer/Gymprint/issues/55) | Übungsbibliothek im Client: Spiegelung, Offline-Suche und Detail | [#7](https://github.com/damaurer/Gymprint/issues/7) Übungsbibliothek |
| 33 | [#56](https://github.com/damaurer/Gymprint/issues/56) | Eigene Übungen, Dublettenprüfung und Vorschlag für alle | [#7](https://github.com/damaurer/Gymprint/issues/7) Übungsbibliothek |
| 34 | [#57](https://github.com/damaurer/Gymprint/issues/57) | Administration: Übungsprüfung, Pflege und Import neuer Fassungen | [#7](https://github.com/damaurer/Gymprint/issues/7) Übungsbibliothek |
| 35 | [#58](https://github.com/damaurer/Gymprint/issues/58) | Trainingspläne: Datenmodell, Synchronisation und Konfliktregeln | [#8](https://github.com/damaurer/Gymprint/issues/8) Pläne |
| 36 | [#59](https://github.com/damaurer/Gymprint/issues/59) | Planübersicht, Plan anlegen und bearbeiten | [#8](https://github.com/damaurer/Gymprint/issues/8) Pläne |
| 37 | [#60](https://github.com/damaurer/Gymprint/issues/60) | Übungs-Konfigurator und Erfassungsart je Planübung | [#8](https://github.com/damaurer/Gymprint/issues/8) Pläne |
| 38 | [#61](https://github.com/damaurer/Gymprint/issues/61) | Supersätze, Zirkel und Runden-Formate im Plan | [#8](https://github.com/damaurer/Gymprint/issues/8) Pläne |
| 39 | [#62](https://github.com/damaurer/Gymprint/issues/62) | Plan teilen per Link und geteilten Plan übernehmen | [#8](https://github.com/damaurer/Gymprint/issues/8) Pläne |
| 40 | [#63](https://github.com/damaurer/Gymprint/issues/63) | Plandatei exportieren und importieren (mit Share Target) | [#8](https://github.com/damaurer/Gymprint/issues/8) Pläne |
| 41 | [#64](https://github.com/damaurer/Gymprint/issues/64) | Training auf dem Server: Datenmodell, Abschluss und Domänenereignisse | [#9](https://github.com/damaurer/Gymprint/issues/9) Training |
| 42 | [#65](https://github.com/damaurer/Gymprint/issues/65) | Aktives Training: Ablauf und Satzerfassung mit einem Tippen | [#9](https://github.com/damaurer/Gymprint/issues/9) Training |
| 43 | [#66](https://github.com/damaurer/Gymprint/issues/66) | Pause, Timer, Pausen-Benachrichtigung und Training beenden | [#9](https://github.com/damaurer/Gymprint/issues/9) Training |
| 44 | [#67](https://github.com/damaurer/Gymprint/issues/67) | Ergebnis, Kennzahlen und Bestleistungen | [#9](https://github.com/damaurer/Gymprint/issues/9) Training |
| 45 | [#68](https://github.com/damaurer/Gymprint/issues/68) | Erfassungsarten I: Körpergewicht, Unterstützung, Einseitig, Satzarten, RPE und Notiz | [#9](https://github.com/damaurer/Gymprint/issues/9) Training |
| 46 | [#69](https://github.com/damaurer/Gymprint/issues/69) | Erfassungsarten II: Halten auf Zeit, Intervall, Ausdauer, Gewicht und Strecke | [#9](https://github.com/damaurer/Gymprint/issues/9) Training |
| 47 | [#70](https://github.com/damaurer/Gymprint/issues/70) | Supersätze, Zirkel, AMRAP und EMOM im Training | [#9](https://github.com/damaurer/Gymprint/issues/9) Training |
| 48 | [#71](https://github.com/damaurer/Gymprint/issues/71) | Übungseinstellungen und Geräteeinstellungen | [#9](https://github.com/damaurer/Gymprint/issues/9) Training |
| 49 | [#72](https://github.com/damaurer/Gymprint/issues/72) | Im Training überspringen, ersetzen, hinzufügen und auf anderem Gerät fortsetzen | [#9](https://github.com/damaurer/Gymprint/issues/9) Training |
| 50 | [#73](https://github.com/damaurer/Gymprint/issues/73) | Spracherkennung auf dem Gerät: Modell, Worker, Zuhören und Vorfilter | [#18](https://github.com/damaurer/Gymprint/issues/18) Sprache |
| 51 | [#74](https://github.com/damaurer/Gymprint/issues/74) | Grundbefehle offline: Regelgrammatik, Plausibilitätsprüfung und Rückmeldung | [#18](https://github.com/damaurer/Gymprint/issues/18) Sprache |
| 52 | [#75](https://github.com/damaurer/Gymprint/issues/75) | Trainingshistorie: Liste, Detail, Korrektur und Löschen | [#10](https://github.com/damaurer/Gymprint/issues/10) Historie und Statistik |
| 53 | [#76](https://github.com/damaurer/Gymprint/issues/76) | Dashboard | [#10](https://github.com/damaurer/Gymprint/issues/10) Historie und Statistik |
| 54 | [#77](https://github.com/damaurer/Gymprint/issues/77) | Statistik: Aggregation und Datenreihen (Server) | [#10](https://github.com/damaurer/Gymprint/issues/10) Historie und Statistik |
| 55 | [#78](https://github.com/damaurer/Gymprint/issues/78) | Diagrammbausteine als eigene SVG-Komponenten | [#10](https://github.com/damaurer/Gymprint/issues/10) Historie und Statistik |
| 56 | [#79](https://github.com/damaurer/Gymprint/issues/79) | Statistik-Bildschirm | [#10](https://github.com/damaurer/Gymprint/issues/10) Historie und Statistik |

</details>

<details>
<summary><strong>4. Gyms, Erinnerungen, Ernährung, Umzug</strong> · Schritt 57 bis 72, #80 bis #95</summary>

Community-Pflege der Gyms, Web Push, Ernährung, Import und LOCALlift-Umzug.

| Schritt | Issue | Aufgabe | Epic |
|---|---|---|---|
| 57 | [#80](https://github.com/damaurer/Gymprint/issues/80) | Gyms: Datenmodell, Suche, Sichtbarkeit und Dublettenprüfung (Backend) | [#11](https://github.com/damaurer/Gymprint/issues/11) Gyms |
| 58 | [#81](https://github.com/damaurer/Gymprint/issues/81) | Geokodierung mit Photon (wieder entfernt, ADR 0115) | [#11](https://github.com/damaurer/Gymprint/issues/11) Gyms |
| 59 | [#82](https://github.com/damaurer/Gymprint/issues/82) | Gym-Suche, Gym-Seite und Gym anlegen (Client) | [#11](https://github.com/damaurer/Gymprint/issues/11) Gyms |
| 60 | [#83](https://github.com/damaurer/Gymprint/issues/83) | Geräte und Mitglieder-Gerätekatalog (Backend) | [#11](https://github.com/damaurer/Gymprint/issues/11) Gyms |
| 61 | [#84](https://github.com/damaurer/Gymprint/issues/84) | Gym einrichten und Geräte pflegen (Client) | [#11](https://github.com/damaurer/Gymprint/issues/11) Gyms |
| 62 | [#85](https://github.com/damaurer/Gymprint/issues/85) | Ausführbarkeit von Übungen je Gym | [#11](https://github.com/damaurer/Gymprint/issues/11) Gyms |
| 63 | [#86](https://github.com/damaurer/Gymprint/issues/86) | Aktuelles Gym bestimmen und Gym im Training | [#11](https://github.com/damaurer/Gymprint/issues/11) Gyms |
| 64 | [#87](https://github.com/damaurer/Gymprint/issues/87) | Pflege nebenbei: Meldungen, Bestätigungsfrage und Wirksamkeit | [#11](https://github.com/damaurer/Gymprint/issues/11) Gyms |
| 65 | [#88](https://github.com/damaurer/Gymprint/issues/88) | Änderungsverlauf, Rückgängig und Missbrauchsschutz | [#11](https://github.com/damaurer/Gymprint/issues/11) Gyms |
| 66 | [#89](https://github.com/damaurer/Gymprint/issues/89) | Homegym anlegen und teilen | [#11](https://github.com/damaurer/Gymprint/issues/11) Gyms |
| 67 | [#90](https://github.com/damaurer/Gymprint/issues/90) | Administration: Moderation der Gym-Daten, Geräteprüfung und Gerätekatalog | [#11](https://github.com/damaurer/Gymprint/issues/11) Gyms |
| 68 | [#91](https://github.com/damaurer/Gymprint/issues/91) | Web-Push-Infrastruktur und Berechtigungen | [#12](https://github.com/damaurer/Gymprint/issues/12) Benachrichtigungen |
| 69 | [#92](https://github.com/damaurer/Gymprint/issues/92) | Trainingserinnerungen und Benachrichtigungseinstellungen | [#12](https://github.com/damaurer/Gymprint/issues/12) Benachrichtigungen |
| 70 | [#93](https://github.com/damaurer/Gymprint/issues/93) | Ernährung: Tagesansicht, Einträge, Wasser und Ziele | [#13](https://github.com/damaurer/Gymprint/issues/13) Ernährung |
| 71 | [#94](https://github.com/damaurer/Gymprint/issues/94) | Import einer Gymprint-Sicherung mit Vorschau | [#14](https://github.com/damaurer/Gymprint/issues/14) Import und Umzug |
| 72 | [#95](https://github.com/damaurer/Gymprint/issues/95) | LOCALlift-Umzug: Backup-Import ohne Duplikate | [#14](https://github.com/damaurer/Gymprint/issues/14) Import und Umzug |

</details>

<details>
<summary><strong>5. KI und Programm</strong> · Schritt 73 bis 91, #96 bis #114</summary>

KI-Plattform mit Anonymisierung, Chat, Planerzeugung, Websuche, Fitnessprofil, Programm mit Vorschlägen, Erstgespräch, Sprachauswertung.

| Schritt | Issue | Aufgabe | Epic |
|---|---|---|---|
| 73 | [#96](https://github.com/damaurer/Gymprint/issues/96) | KI-Grundlagen: Spring AI, Modellkonfiguration und Verbindungstest | [#15](https://github.com/damaurer/Gymprint/issues/15) KI |
| 74 | [#97](https://github.com/damaurer/Gymprint/issues/97) | Anonymisierung vor dem LLM-Anbieter | [#15](https://github.com/damaurer/Gymprint/issues/15) KI |
| 75 | [#98](https://github.com/damaurer/Gymprint/issues/98) | Agentenlauf: Executor, Ereignisstrom, Speicherung und Kontingente | [#15](https://github.com/damaurer/Gymprint/issues/15) KI |
| 76 | [#99](https://github.com/damaurer/Gymprint/issues/99) | Agentenschleife und Werkzeuge (Port aus LOCALlift) | [#15](https://github.com/damaurer/Gymprint/issues/15) KI |
| 77 | [#100](https://github.com/damaurer/Gymprint/issues/100) | Planerzeugung mit Schema-Ausgabe und deterministischer Weiche | [#15](https://github.com/damaurer/Gymprint/issues/15) KI |
| 78 | [#101](https://github.com/damaurer/Gymprint/issues/101) | KI-Trainer-Chat im Client | [#15](https://github.com/damaurer/Gymprint/issues/15) KI |
| 79 | [#102](https://github.com/damaurer/Gymprint/issues/102) | Übungen per Websuche ergänzen und Beschreibungen generieren | [#15](https://github.com/damaurer/Gymprint/issues/15) KI |
| 80 | [#103](https://github.com/damaurer/Gymprint/issues/103) | Administration: KI-Debug-Ansicht und anonymisierte Kennzahlen | [#15](https://github.com/damaurer/Gymprint/issues/15) KI |
| 81 | [#104](https://github.com/damaurer/Gymprint/issues/104) | Fehlende deutsche Übungsbeschreibungen ergänzen (E-56) | [#7](https://github.com/damaurer/Gymprint/issues/7) Übungsbibliothek |
| 82 | [#105](https://github.com/damaurer/Gymprint/issues/105) | Fitnessprofil und Einwilligung für Gesundheitsangaben | [#16](https://github.com/damaurer/Gymprint/issues/16) Fitnessprofil und Erstgespräch |
| 83 | [#106](https://github.com/damaurer/Gymprint/issues/106) | Programm, Programmversionen und Wochenplan | [#17](https://github.com/damaurer/Gymprint/issues/17) Programm |
| 84 | [#107](https://github.com/damaurer/Gymprint/issues/107) | Programmerstellung: Momentaufnahme, Rahmen, Auswahl und Prüfung | [#17](https://github.com/damaurer/Gymprint/issues/17) Programm |
| 85 | [#108](https://github.com/damaurer/Gymprint/issues/108) | Planvorschlag prüfen und entscheiden | [#17](https://github.com/damaurer/Gymprint/issues/17) Programm |
| 86 | [#109](https://github.com/damaurer/Gymprint/issues/109) | Leistungsabhängige Aktualisierung, manuelle Auslösung und Ablauf | [#17](https://github.com/damaurer/Gymprint/issues/17) Programm |
| 87 | [#110](https://github.com/damaurer/Gymprint/issues/110) | Versionsverlauf, Rückkehr und Administration der Planaktualisierung | [#17](https://github.com/damaurer/Gymprint/issues/17) Programm |
| 88 | [#111](https://github.com/damaurer/Gymprint/issues/111) | Erstgespräch: Gesprächsführung auf dem Server | [#16](https://github.com/damaurer/Gymprint/issues/16) Fitnessprofil und Erstgespräch |
| 89 | [#112](https://github.com/damaurer/Gymprint/issues/112) | Erstgespräch im Client und Formular als Alternative | [#16](https://github.com/damaurer/Gymprint/issues/16) Fitnessprofil und Erstgespräch |
| 90 | [#113](https://github.com/damaurer/Gymprint/issues/113) | Befehlsauswertung durch das Sprachmodell, Ansagen und Fragen an den Trainer | [#18](https://github.com/damaurer/Gymprint/issues/18) Sprache |
| 91 | [#114](https://github.com/damaurer/Gymprint/issues/114) | Spracheingabe in Chat und Erstgespräch, Vorlesen von Antworten | [#18](https://github.com/damaurer/Gymprint/issues/18) Sprache |

</details>

<details>
<summary><strong>6. Kontrahenten-Modus</strong> · Schritt 92 bis 99, #115 bis #122</summary>

Einwilligung, Verbinden per QR und Zahlencode, Mitteilungen, Reaktionen, Moderation, Datenschutz.

| Schritt | Issue | Aufgabe | Epic |
|---|---|---|---|
| 92 | [#115](https://github.com/damaurer/Gymprint/issues/115) | Kontrahenten: Modul, Profil, Einwilligung und Einstellungen | [#19](https://github.com/damaurer/Gymprint/issues/19) Kontrahenten |
| 93 | [#116](https://github.com/damaurer/Gymprint/issues/116) | Verbinden per QR-Code und Zahlencode (Server) | [#19](https://github.com/damaurer/Gymprint/issues/19) Kontrahenten |
| 94 | [#117](https://github.com/damaurer/Gymprint/issues/117) | Verbinden im Client: Code zeigen, scannen, Zahlencode, bestätigen | [#19](https://github.com/damaurer/Gymprint/issues/19) Kontrahenten |
| 95 | [#118](https://github.com/damaurer/Gymprint/issues/118) | Mitteilungen: Trainingsstart und Bestleistungen | [#19](https://github.com/damaurer/Gymprint/issues/19) Kontrahenten |
| 96 | [#119](https://github.com/damaurer/Gymprint/issues/119) | Reaktionen mit geschlechtsangepassten Texten | [#19](https://github.com/damaurer/Gymprint/issues/19) Kontrahenten |
| 97 | [#120](https://github.com/damaurer/Gymprint/issues/120) | Kontrahenten-Übersicht, Verlauf, Stummschalten, Beenden, Blockieren, Melden | [#19](https://github.com/damaurer/Gymprint/issues/19) Kontrahenten |
| 98 | [#121](https://github.com/damaurer/Gymprint/issues/121) | Administration: Reaktionsvorlagen und Kontrahenten-Meldungen | [#19](https://github.com/damaurer/Gymprint/issues/19) Kontrahenten |
| 99 | [#122](https://github.com/damaurer/Gymprint/issues/122) | Kontrahenten: Datenschutzpflichten und Prüfmatrix | [#19](https://github.com/damaurer/Gymprint/issues/19) Kontrahenten |

</details>

<details>
<summary><strong>7. Start (MVP)</strong> · Schritt 100 bis 107, #123 bis #130</summary>

Produktion, Überwachung, Sicherung, Leistung, Barrierefreiheit, Abnahme, Dokumentation, Go-live.

| Schritt | Issue | Aufgabe | Epic |
|---|---|---|---|
| 100 | [#123](https://github.com/damaurer/Gymprint/issues/123) | Produktionsumgebung: Reverse Proxy, Freigabeliste und Auslieferung | [#20](https://github.com/damaurer/Gymprint/issues/20) Qualität und Start |
| 101 | [#124](https://github.com/damaurer/Gymprint/issues/124) | Überwachung, Dashboards und Alarme | [#20](https://github.com/damaurer/Gymprint/issues/20) Qualität und Start |
| 102 | [#125](https://github.com/damaurer/Gymprint/issues/125) | Datensicherung, Wiederherstellung und Aufbewahrungsjobs | [#20](https://github.com/damaurer/Gymprint/issues/20) Qualität und Start |
| 103 | [#126](https://github.com/damaurer/Gymprint/issues/126) | Leistungs- und Lasttests | [#20](https://github.com/damaurer/Gymprint/issues/20) Qualität und Start |
| 104 | [#127](https://github.com/damaurer/Gymprint/issues/127) | Barrierefreiheit, Tastaturkürzel und Studio-Test | [#20](https://github.com/damaurer/Gymprint/issues/20) Qualität und Start |
| 105 | [#128](https://github.com/damaurer/Gymprint/issues/128) | Abnahmetests der Kriterien 1 bis 30 (MVP-Teil) | [#20](https://github.com/damaurer/Gymprint/issues/20) Qualität und Start |
| 106 | [#129](https://github.com/damaurer/Gymprint/issues/129) | Dokumentation nachziehen: Benutzer- und Betriebshandbuch, Datenschutzhinweise | [#20](https://github.com/damaurer/Gymprint/issues/20) Qualität und Start |
| 107 | [#130](https://github.com/damaurer/Gymprint/issues/130) | MVP-Start (Go-live) | [#20](https://github.com/damaurer/Gymprint/issues/20) Qualität und Start |

</details>

<details>
<summary><strong>8a. Ausbaustufe 2</strong> · Schritt 108 bis 112, #131 bis #135</summary>

Herstellerdaten, Herstellerabfrage, Vorlagen.

| Schritt | Issue | Aufgabe | Epic |
|---|---|---|---|
| 108 | [#131](https://github.com/damaurer/Gymprint/issues/131) | Spike: Herstellerquellen klären (E-17) und Lizenzen dokumentieren | [#21](https://github.com/damaurer/Gymprint/issues/21) Ausbaustufe 2 |
| 109 | [#132](https://github.com/damaurer/Gymprint/issues/132) | Herstellerkatalog: Datenmodell und Gerätetypen-Datei | [#21](https://github.com/damaurer/Gymprint/issues/21) Ausbaustufe 2 |
| 110 | [#133](https://github.com/damaurer/Gymprint/issues/133) | Herstellerabfrage: Adapter, Zeitplan, Abgleich und Weitergabe an Gyms | [#21](https://github.com/damaurer/Gymprint/issues/21) Ausbaustufe 2 |
| 111 | [#134](https://github.com/damaurer/Gymprint/issues/134) | Administration: Herstellerquellen und Prüfliste | [#21](https://github.com/damaurer/Gymprint/issues/21) Ausbaustufe 2 |
| 112 | [#135](https://github.com/damaurer/Gymprint/issues/135) | Gym bestücken über Hersteller und Vorlagen | [#21](https://github.com/damaurer/Gymprint/issues/21) Ausbaustufe 2 |

</details>

<details>
<summary><strong>8b. Optional</strong> · Schritt 113 bis 115, #136 bis #138</summary>

Übungsanimationen und Körperkarte.

| Schritt | Issue | Aufgabe | Epic |
|---|---|---|---|
| 113 | [#136](https://github.com/damaurer/Gymprint/issues/136) | Übungsanimationen: Format, Lizenz und Auslieferung festlegen | [#22](https://github.com/damaurer/Gymprint/issues/22) Animationen (optional) |
| 114 | [#137](https://github.com/damaurer/Gymprint/issues/137) | Render-Pipeline für alle Übungen (Vorlagen je Bewegungsmuster) | [#22](https://github.com/damaurer/Gymprint/issues/22) Animationen (optional) |
| 115 | [#138](https://github.com/damaurer/Gymprint/issues/138) | Animationen und Körperkarte in Übungsdetail und Training einbinden | [#22](https://github.com/damaurer/Gymprint/issues/22) Animationen (optional) |

</details>

## Projektstand

| Bereich | Stand |
|---|---|
| Planung (docs/01 bis 06) | abgeschlossen, alle Entscheidungen getroffen |
| Benutzerhandbuch (docs/07) | in Arbeit, [PR #1](https://github.com/damaurer/Gymprint/pull/1) |
| Design „Neon Flow“ | 88 Screens in 6 Fassungen, Durchsicht steht aus |
| Klickdummy | veröffentlicht über GitHub Pages |
| Umsetzungsplan | als Issues angelegt ([#2](https://github.com/damaurer/Gymprint/issues/2) bis [#138](https://github.com/damaurer/Gymprint/issues/138)) |
| Anwendungscode | Projektgerüst steht (Spring Boot 4.1.2, Angular 22.3.0), siehe [ADR 0001](docs/adr/0001-projektgeruest-und-versionen.md) |
