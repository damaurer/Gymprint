<p align="center">
  <picture>
    <source media="(prefers-color-scheme: light)" srcset="docs/bilder/readme/kopf-hell.png">
    <img src="docs/bilder/readme/kopf-dunkel.png" alt="Gymprint – Krafttraining, das zu deinem Gym passt. Offline, per Stimme, mit KI-Trainer." width="100%">
  </picture>
</p>

<p align="center">
  <img alt="Status: MVP umgesetzt, Abnahme offen" src="https://img.shields.io/badge/Status-MVP%20umgesetzt%20%C2%B7%20Abnahme%20offen-22E6FF?style=flat-square&labelColor=0E1119">
  <img alt="Java 21" src="https://img.shields.io/badge/Java-21-EEF4FF?style=flat-square&labelColor=0E1119&logo=openjdk&logoColor=white">
  <img alt="Spring Boot 4.2" src="https://img.shields.io/badge/Spring%20Boot-4.2-6DB33F?style=flat-square&labelColor=0E1119&logo=springboot&logoColor=6DB33F">
  <img alt="Spring AI 2.0" src="https://img.shields.io/badge/Spring%20AI-2.0-B65CFF?style=flat-square&labelColor=0E1119&logo=spring&logoColor=B65CFF">
  <img alt="Angular 22" src="https://img.shields.io/badge/Angular-22-FF5D73?style=flat-square&labelColor=0E1119&logo=angular&logoColor=FF5D73">
  <img alt="PostgreSQL 18" src="https://img.shields.io/badge/PostgreSQL-18-4169E1?style=flat-square&labelColor=0E1119&logo=postgresql&logoColor=white">
  <img alt="Keycloak 26" src="https://img.shields.io/badge/Keycloak-26-FFC24D?style=flat-square&labelColor=0E1119&logo=keycloak&logoColor=FFC24D">
  <img alt="PWA, offline zuerst" src="https://img.shields.io/badge/PWA-offline%20zuerst-22E6FF?style=flat-square&labelColor=0E1119&logo=pwa&logoColor=22E6FF">
  <img alt="WCAG 2.2 AA" src="https://img.shields.io/badge/WCAG-2.2%20AA-EEF4FF?style=flat-square&labelColor=0E1119">
</p>

<p align="center">
  <a href="#funktionen">Funktionen</a> ·
  <a href="#so-sieht-es-aus">Screenshots</a> ·
  <a href="#architektur">Architektur</a> ·
  <a href="#schnellstart">Schnellstart</a> ·
  <a href="#dokumentation">Dokumentation</a>
</p>

---

**Gymprint** ist eine Trainings-App für strukturiertes Krafttraining. Sie erfasst Sätze im Studio mit einem Tippen oder per Stimme, zeigt jede Übung als Animation, funktioniert ohne Netz und plant das Training passend zu den Geräten, die in deinem Gym wirklich stehen. Ein KI-Trainer auf dem Server schlägt Programme vor und begründet jede Änderung; übernommen wird nur, was du bestätigst.

> [!NOTE]
> Gymprint ist eine geschlossene Anwendung: **Registrierung nur auf Einladung.** Konten legt die Administration über Keycloak an, Nutzer sehen sich gegenseitig nicht (außer freiwillig im Kontrahenten-Modus).

## Funktionen

| | |
|---|---|
| 🏋️ **Training mit einem Tippen** | Gewicht und Wiederholungen sind aus dem letzten Training vorbelegt, ein Tippen schließt den Satz ab. Pausen-Timer mit Benachrichtigung, Überspringen, Ersetzen und Weitermachen auf einem anderen Gerät. |
| 🎬 **Jede Übung als Animation** | Eigene 3D-Clips aus Blender, arbeitende Muskeln leuchten. Der Grundbestand hat eigene Clips, jede weitere Übung zeigt den Clip ihres Bewegungsmusters. Im Training läuft der Clip der aktuellen Übung mit, vorab geladen und offline verfügbar; bei „Bewegung reduzieren“ bleibt es beim Standbild. |
| 🎙️ **Sprachbefehle auf dem Gerät** | „80 Kilo, 8 Wiederholungen“: Whisper läuft im Browser, ohne Sprachdienst. Grundbefehle gehen offline, freie Sätze wertet bei Verbindung das Sprachmodell aus. |
| 🧩 **Alle Erfassungsarten** | Gewicht, Körpergewicht, Unterstützung, einseitig, Halten auf Zeit, Intervall, Ausdauer, Gewicht und Strecke; Supersätze, Zirkel, AMRAP und EMOM. |
| 📍 **Pläne, die zum Gym passen** | Mitglieder pflegen Gyms und Geräte gemeinsam (mit Verlauf, Rückgängig und Moderation). Gymprint weiß, welche Übungen im aktuellen Gym ausführbar sind, und schlägt Ersatz vor. Homegyms lassen sich per Link teilen. |
| 📷 **Geräte erfassen und pflegen** | Geräte per Foto erkennen lassen (das Bild wird nicht gespeichert), aus Herstellerkatalogen und Gym-Vorlagen übernehmen; jedes Gerät zeigt das Symbol seines Gerätetyps. Falsch zugeordnete Geräte entfernt die Administration oder wer sie angelegt hat sofort, sonst nach zwei Stimmen „nicht mehr da“. |
| ✨ **KI-Trainer** | Erstgespräch per Text oder Stimme, Programm mit Wochenplan, Vorschläge mit Begründung je Änderung, Teilannahme und Versionsverlauf. An den Anbieter gehen nur anonymisierte Daten. |
| 📈 **Statistik und Bestleistungen** | Dashboard mit Wochenvolumen und Streak, Statistik nach Zeitraum und Muskelgruppe, Fortschritt je Übung, Historie mit Korrektur. Eigene SVG-Diagramme statt Bibliothek. |
| 🥗 **Ernährung** | Tagesansicht mit Mahlzeiten, Makros, Wasser und Zielen. |
| 🤝 **Kontrahenten-Modus** | Freiwillig und nur mit Einwilligung: Verbinden per QR- oder Zahlencode, Mitteilungen bei Trainingsstart und Bestleistung, vorgegebene Reaktionen. |
| 📴 **Offline zuerst** | Alles außer dem KI-Trainer geht ohne Netz. Eingaben landen in IndexedDB und werden mit Konfliktregeln synchronisiert. Installierbar als PWA mit Web Push; eine neue Version meldet sich einmal je Start und wird erst nach Bestätigung aktiv. |
| 🔁 **Deine Daten** | Sicherung und Import ohne Duplikate, Plandateien zum Teilen, Datenauskunft und Kontolöschung auf Knopfdruck. |

## So sieht es aus

Design „Neon Flow“: dunkler Grund, eine Aktionsfarbe (Cyan), Violett für alles, was vom KI-Trainer kommt. Hell und dunkel, Mobile First, ab 900 px mit Seitennavigation.

<table>
  <tr>
    <td align="center" width="25%"><img src="docs/bilder/readme/handy-dashboard.png" alt="Dashboard auf dem Handy: Wochenvolumen, Streak, neuer Planvorschlag und nächster Trainingstag" width="220"><br><sub><b>Dashboard</b></sub></td>
    <td align="center" width="25%"><img src="docs/bilder/readme/handy-training.png" alt="Aktives Training: Bankdrücken mit Langhantel, Animation der Übung neben dem Namen, 20 kg und 10 Wiederholungen vorbelegt, Schaltfläche Satz abschließen" width="220"><br><sub><b>Aktives Training mit Animation</b></sub></td>
    <td align="center" width="25%"><img src="docs/bilder/readme/handy-ausfuehrung.png" alt="Ausführung ansehen im Training: große Animation des Bankdrückens, arbeitende Muskeln leuchten, Hinweis auf das gezeigte Bewegungsmuster" width="220"><br><sub><b>Ausführung ansehen</b></sub></td>
    <td align="center" width="25%"><img src="docs/bilder/readme/handy-planvorschlag.png" alt="Planvorschlag des KI-Trainers: Dips werden durch Defizit-Liegestütze ersetzt, mit Begründung" width="220"><br><sub><b>Planvorschlag mit Begründung</b></sub></td>
  </tr>
  <tr>
    <td align="center"><img src="docs/bilder/readme/handy-ki-trainer.png" alt="KI-Trainer: Einstiege Plan analysieren, Trainingstipp, Regeneration und Neuer Plan" width="220"><br><sub><b>KI-Trainer</b></sub></td>
    <td align="center"><img src="docs/bilder/readme/handy-programm.png" alt="Programm Push Pull Beine mit Wochenleiste und heute fälligem Tag" width="220"><br><sub><b>Programm und Wochenplan</b></sub></td>
    <td align="center"><img src="docs/bilder/readme/handy-statistik.png" alt="Statistik der letzten vier Wochen: Trainings, Trainingszeit, Volumen, Streak und Bestleistungen" width="220"><br><sub><b>Statistik</b></sub></td>
    <td align="center"><img src="docs/bilder/readme/handy-dashboard-hell.png" alt="Dashboard im hellen Design" width="220"><br><sub><b>Helles Design</b></sub></td>
  </tr>
</table>

<details open>
<summary><b>Desktop</b></summary>
<br>

![Dashboard am Desktop mit Seitennavigation, Wochenvolumen, Streak, Planvorschlag, nächstem Trainingstag, letzten Einheiten und Ernährung](docs/bilder/readme/desktop-dashboard.png)

![Statistik am Desktop: Kennzahlen, Häufigkeit, Trainingszeit und Volumen je Kalenderwoche](docs/bilder/readme/desktop-statistik.png)

![Planvorschlag am Desktop: Tage mit Änderungen, ersetzte Übung mit Begründung und Erklärung des Trainers](docs/bilder/readme/desktop-planvorschlag.png)

</details>

<sub>Aufgenommen mit Playwright aus der lokal gestarteten App (Profil <code>dev</code>, Konto <code>sportler1</code>, zehn Wochen Beispieltrainings, Beispielprogramm und -vorschlag aus <code>/api/dev/program</code>; Training und Ausführung vom 13.12.2026).</sub>

## Architektur

```mermaid
flowchart LR
  subgraph Client["Browser / installierte PWA"]
    UI["Angular 22<br/>zonenlos, Signals"]
    IDB[("IndexedDB<br/>Spiegel + Warteschlange")]
    SW["Service Worker<br/>Offline, Web Push"]
    W["Whisper im Browser<br/>(Web Worker)"]
    UI <--> IDB
    UI --- SW
    UI --- W
  end

  subgraph Server["Spring Boot 4 (ein Monolith)"]
    BFF["Backend-for-Frontend<br/>Sitzung, CSRF, CSP"]
    SYNC["Synchronisation<br/>Konfliktregeln je Entität"]
    MOD["Fachmodule<br/>Training · Pläne · Gyms · Programm<br/>Statistik · Ernährung · Kontrahenten"]
    AI["KI-Agent (Spring AI)<br/>Anonymisierung · Werkzeuge · Kontingente"]
    BFF --> SYNC --> MOD
    BFF --> AI --> MOD
  end

  KC["Keycloak<br/>OIDC, Einladungen, TOTP"]
  PG[("PostgreSQL 18<br/>Liquibase")]
  LLM["KI-Anbieter<br/>(nur anonymisiert)"]

  UI -- "HTTPS, Cookie-Sitzung" --> BFF
  BFF -- "OAuth 2.0 / OIDC" --> KC
  MOD --> PG
  AI -- "über Egress-Proxy" --> LLM
```

| Bereich | Umsetzung |
|---|---|
| Anwendung | Spring Boot 4.2 (Java 21, virtuelle Threads) liefert die Angular-22-PWA aus; Fachmodule mit eigenen Liquibase-Changelogs, Regeln per ArchUnit geprüft ([ADR 0001](docs/adr/0001-projektgeruest-und-versionen.md), [ADR 0005](docs/adr/0005-domaenenbasis-modul-liquibase.md)) |
| Anmeldung | Keycloak über OAuth 2.0 / OIDC als Backend-for-Frontend: Tokens bleiben auf dem Server, im Browser liegt nur das Sitzungs-Cookie; eigenes Login- und E-Mail-Theme |
| Offline | Schreiben immer lokal (Objekt und Operation in einer IndexedDB-Transaktion), Abgleich über Warteschlange und Änderungsfolge, Drei-Wege-Zusammenführung für Pläne |
| KI | Spring AI mit eigener Agentenschleife und Werkzeugen, Anonymisierung als Pflicht-Advisor, Replay-Tests ohne Netz, Kosten je Person und Abrechnung über Stripe |
| Sprache | Whisper und Silero-VAD im Browser, Regelgrammatik für Grundbefehle, Sprachmodell nur für freie Sätze |
| Animationen | Blender-Pipeline (`bpy`, Modell Open Anatomy 3D, CC BY 4.0) mit Musterclips je Bewegungsmuster, WebM/MP4 und WebP-Standbild, Ablage im Service Worker; Render-Dienst ohne Netz für später hinzukommende Übungen |
| Betrieb | Container per Digest auf einem Server in Deutschland, Caddy, ausgehender Proxy mit Freigabeliste, signierte Images, pgBackRest mit wöchentlicher Wiederherstellungsprobe, Prometheus/Grafana/Loki |
| Qualität | Unit- und Integrationstests mit Testcontainers, E2E mit Playwright und axe (hell und dunkel), Leistungsbudget, Lasttests mit k6, Trivy und gehärtete Lieferkette |

## Schnellstart

Voraussetzungen: **Java 21**, **Node 24.21**, **pnpm 10.34** (`corepack enable`) und **Docker**.

```bash
git clone https://github.com/damaurer/Gymprint.git && cd Gymprint
./mvnw spring-boot:run -Dskip.frontend        # Backend im Profil dev, startet PostgreSQL, Keycloak und Mailpit mit
cd frontend && pnpm install && pnpm start     # Frontend mit Live-Reload auf http://localhost:4200
```

Danach mit einem der lokalen Testkonten anmelden:

| Konto | Passwort | Rolle |
|---|---|---|
| `sportler1` | `sportler1` | Mitglied |
| `sportler2` | `sportler2` | Mitglied (z. B. als Kontrahent) |
| `admin` | `admin` | Administration (TOTP-Pflicht) |

| Dienst | Adresse |
|---|---|
| App (gebaut, über das Backend) | <http://localhost:8080> |
| App mit Live-Reload | <http://localhost:4200> |
| Keycloak-Verwaltung (`admin` / `admin`) | <http://localhost:9080/admin> |
| Mailpit (Einladungen aus Administration → Einladungen, Passwort vergessen) | <http://localhost:8025> |

> [!TIP]
> Ein Beispielprogramm „Push Pull Beine“ legt im Profil `dev` ein `POST /api/dev/program` für die angemeldete Person an, einen offenen Vorschlag dazu `POST /api/dev/program/proposal`. Für den KI-Trainer lokal den Schlüssel als Umgebungsvariable `GYMPRINT_AI_KEY_ANTHROPIC` setzen und unter Administration → KI-Konfiguration anlegen, testen und aktivieren.

Häufige Befehle:

| Zweck | Befehl |
|---|---|
| Alles bauen und testen | `./mvnw verify` |
| Nur Backend-Tests | `./mvnw verify -Dskip.frontend` |
| Frontend-Tests, Lint, Format | `cd frontend && pnpm test:ci` · `pnpm lint` · `pnpm format:check` |
| End-to-End-Tests | `cd frontend && pnpm build && pnpm e2e` |
| Container-Image bauen | `./mvnw package jib:dockerBuild -DskipTests` |
| Lokale Dienste zurücksetzen | `docker compose down -v` |

Alle Befehle und die Arbeitsregeln stehen in [CLAUDE.md](CLAUDE.md).

## Dokumentation

| Dokument | Inhalt |
|---|---|
| [Fachliche Anforderungen](docs/01-fachliche-anforderungen.md) | Zielbild, Rollen, alle Anforderungen mit IDs, Regeln, Abnahmekriterien |
| [Technische Anforderungen](docs/02-technische-anforderungen.md) | Architektur, Datenmodell, API, Offline-Synchronisation, KI-Agent, Sicherheit |
| [Betriebshandbuch](docs/03-betriebshandbuch.md) | Bedienung aller Funktionen, Installation, Konfiguration, Überwachung, Sicherung, Störungen |
| [Aufbau Responsive / Mobile First](docs/04-aufbau-responsive-mobile-first.md) | Oberflächenaufbau je Bildschirm und Haltepunkt |
| [Entscheidungen](docs/05-offene-entscheidungen.md) | Alle Entscheidungen mit Datum |
| [Übungs-Grundbestand](docs/06-uebungs-grundbestand.md) | Herkunft und Lizenzen der 1.520 Übungen |
| [Benutzerhandbuch](docs/07-benutzerhandbuch.md) | Alle Bildschirme und Funktionen aus Sicht der Nutzer |
| [Architekturentscheidungen (ADRs)](docs/adr/) | 119 ADRs, vom Projektgerüst bis zu den Übungsanimationen |
| [Betrieb](docs/betrieb/) | [Produktion](docs/betrieb/produktion.md), [Testumgebung](docs/betrieb/testumgebung.md), [Keycloak](docs/betrieb/keycloak.md), [Überwachung](docs/betrieb/ueberwachung.md), [Leistung](docs/betrieb/leistung.md), [Start](docs/betrieb/start.md) |
| [Native Apps](mobile/README.md) | Apps für iOS und Android (im Aufbau): Gerüst, Bauen, Umgebungen |
| [Datenschutz](docs/datenschutz/) | Datenschutzhinweise (de, en), Verarbeitungsverzeichnis, Schwellwertanalyse |
| [Qualität](docs/qualitaet/) | [Barrierefreiheit](docs/qualitaet/barrierefreiheit.md), [Tastaturkürzel](docs/qualitaet/tastaturkuerzel.md), [Abnahme](docs/abnahme.md) |

## Projektstand

| Bereich | Stand |
|---|---|
| MVP (Fahrplan Schritt 1 bis 107) | umgesetzt und nach `develop` gemergt |
| Ausbaustufe 2 (Herstellerkataloge, Gym-Vorlagen, Geräte per Foto, KI-Kosten) | umgesetzt |
| Übungsanimationen ([#136](https://github.com/damaurer/Gymprint/issues/136) bis [#138](https://github.com/damaurer/Gymprint/issues/138), [ADR 0118](docs/adr/0118-animationen-der-uebungen.md)) | umgesetzt: Clips für den ganzen Grundbestand, im Übungsdetail und im Training; Render-Dienst für neue Übungen |
| Abnahme | Vorlauf lokal bestanden, formaler Lauf auf staging offen ([docs/abnahme.md](docs/abnahme.md)) |

Der Weg dorthin steht im [Fahrplan #2](https://github.com/damaurer/Gymprint/issues/2): ein Issue je Schritt, ein Pull Request je Issue gegen `develop`. Der statische [Klickdummy](klickdummy/) des ursprünglichen Designentwurfs bleibt als Referenz im Repository.
