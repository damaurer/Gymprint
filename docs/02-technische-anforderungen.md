# Gymprint – Technische Anforderungen

| Feld | Inhalt |
|---|---|
| Dokument | Technische Anforderungsspezifikation und Zielarchitektur |
| Stand | 12.11.2026, Entwurf 0.1 |
| Grundlage | [Fachliche Anforderungen](01-fachliche-anforderungen.md) |

Dieses Dokument beschreibt Architektur, Technologien und Schnittstellen in Textform. Es enthält bewusst keinen Quellcode.

---

## 1. Architekturüberblick

### 1.1 Bausteine

| Baustein | Aufgabe |
|---|---|
| **Gymprint-Monolith** (Spring Boot) | Liefert die Angular-PWA als statische Ressourcen aus, stellt die REST-API bereit, führt den KI-Agenten aus, erstellt Programmvorschläge im Hintergrund, berechnet die ausführbaren Übungen je Gym, versendet Web-Push-Nachrichten und plant Erinnerungen. Ein einziges deploybares Artefakt (ausführbares JAR bzw. Container-Image). |
| **Angular-PWA** | Benutzeroberfläche, Service Worker, vollständige Offline-Kopie der eigenen Daten und eine Synchronisationswarteschlange. Ist Teil des Monolithen und wird mit ihm gebaut. |
| **PostgreSQL** | Persistenz aller Fachdaten, der Konversationen und der Agentenläufe. |
| **Keycloak (zentral)** | Zentral betriebener Identity Provider, der auch andere Anwendungen bedienen kann. Gymprint nutzt einen eigenen Realm bzw. Client darin: Login, Rollen, Passwortrichtlinien, Einladungen (Selbstregistrierung abgeschaltet). |
| **LLM-Anbieter (extern)** | Leistungsstarkes Sprachmodell eines externen Anbieters, angesprochen über Spring AI; derzeit Claude von Anthropic mit API-Schlüssel (ADR 0108), Mistral als austauschbare Alternative. Nur der Monolith kommuniziert mit dem Anbieter, nie der Browser. Alle Anfragen laufen durch die Anonymisierungsschicht (3.7.16). |
| **Reverse Proxy** | TLS-Terminierung, HTTP/2, Weiterleitung an Monolith und Keycloak, Kompression, Sicherheitsheader. |

### 1.2 Kommunikationsbeziehungen

1. Der Browser spricht ausschließlich mit dem Reverse Proxy, also mit dem Monolithen und der Keycloak-Login-Seite.
2. Der Monolith spricht mit PostgreSQL (JDBC), Keycloak (OIDC, Token-Endpunkt, Admin-API für Kontolöschung), dem externen LLM-Anbieter (HTTPS, nur anonymisierte Inhalte), den Push-Diensten der Browserhersteller (Web Push) und den freigegebenen Datenquellen der Gerätehersteller (ausgehend, nur zu konfigurierten Adressen).
3. Ausgehende Verbindungen sind auf eine Freigabeliste beschränkt (LLM-Anbieter, Websuche, Push-Dienste, zentraler Keycloak; in Ausbaustufe 2 Herstellerquellen).
4. Alle Komponenten von Gymprint laufen als Container auf einem Server in Deutschland. Einen Geokodierungs- oder Kartendienst gibt es nicht (ADR 0115).

---

## 2. Technologie-Stack

| Ebene | Technologie | Bemerkung |
|---|---|---|
| Projektgerüst | Spring Boot und Angular CLI, ohne Generator | Entschieden am 23.11.2026 (E-72): kein JHipster. Backend als Spring-Boot-Monolith mit Maven, Frontend als Angular-Workspace unter `frontend/`, das Maven mit pnpm baut und ins JAR legt. Versionen in ADR 0001 (`docs/adr/`). |
| Laufzeit | Java 21 LTS oder neuer | Virtuelle Threads für blockierende Aufrufe zum LLM-Anbieter. |
| Framework | Spring Boot 4, Spring Security, Spring Data JPA, Hibernate | Aktuelle Hauptversion; virtuelle Threads aktiv. |
| Datenbank | PostgreSQL 16 oder neuer | Liquibase für alle Schemaänderungen. |
| Cache | Caffeine (lokal im Monolithen) | Für Übungsbibliothek und Konfiguration. Kein verteilter Cache nötig. |
| Identität | Zentraler Keycloak (Version 26 oder neuer) | Eigener Realm `gymprint` oder eigener Client in einem gemeinsamen Realm (Abstimmung mit dem Betrieb des zentralen Keycloak). |
| KI-Integration | Spring AI (ChatClient, Tool Calling, strukturierte Ausgabe, Advisors) | Festgelegt. Die Anonymisierung wird als Spring-AI-Advisor vor jedem Modellaufruf eingehängt. |
| Sprachmodell | Leistungsstärkstes verfügbares Modell eines externen Anbieters mit nativem Tool-Calling und strukturierter Ausgabe nach JSON-Schema | Anbieter und Modell über Konfiguration austauschbar (Spring-AI-Abstraktion). Die Wahl des Anbieters ist frei, da nur anonymisierte Daten übermittelt werden. Für die Auswertung der Sprachbefehle wird ein schnelles, kleines Modell desselben oder eines anderen Anbieters konfiguriert. |
| Push | Web Push Protocol mit VAPID | Eigene Umsetzung mit JCA und JDK-`HttpClient` (RFC 8291 `aes128gcm`, RFC 8292), Schlüssel im Geheimnisspeicher (ADR 0064). |
| Frontend | Angular, Angular Router, ngx-translate, Angular Signals für Zustand | Standalone-Komponenten, zonenlos. |
| Styling | SCSS mit Design-Tokens als CSS Custom Properties | Kein Bootstrap; eigenes Designsystem. Details im Dokument [Aufbau Responsive / Mobile First](04-aufbau-responsive-mobile-first.md). |
| Spracherkennung | Whisper (kleine Modellgröße, z. B. „tiny“ oder „base“, mehrsprachig, quantisiert) im Browser über WebAssembly bzw. WebGPU in einem Web Worker | Läuft vollständig auf dem Gerät, auch offline. Kein serverseitiger Dienst. Modell wird einmalig geladen und im Cache Storage bzw. OPFS dauerhaft gespeichert. Modellgröße wird im ersten Frontend-Spike anhand von Erkennungsqualität im Studiolärm und Laufzeit auf Mittelklasse-Smartphones gewählt. Spike #40: ADR 0016 (whisper.cpp als WASM braucht COOP/COEP; Modelle vom eigenen Server, damit `connect-src 'self'` bleibt). |
| Offline | Service Worker, IndexedDB über eine Wrapper-Bibliothek | App-Shell, vollständige lokale Kopie der eigenen Daten, Synchronisationswarteschlange und Abgleich (3.6). |
| Tests Backend | JUnit 5, Spring Boot Test, Testcontainers (PostgreSQL, Keycloak), ArchUnit | |
| Tests Frontend | Vitest (Angular-Standard), Angular Testing Library | |
| End-to-End | Playwright oder Cypress | Mit mobiler Geräteemulation. |
| Build | Maven Wrapper, Node für das Frontend | Ein Build erzeugt JAR und Container-Image (Jib). |
| Paketmanager Frontend | **pnpm**, sicher konfiguriert | Ausschließlich pnpm (Version über `packageManager` festgelegt). Sicherheitsvorgaben: Installation nur mit gesperrter Lockdatei, Ausführung von Installationsskripten nur für freigegebene Pakete, Mindestalter für neue Paketversionen (z. B. 7 Tage) gegen kompromittierte Neuveröffentlichungen, strikte Abhängigkeitsauflösung ohne Zugriff auf nicht deklarierte Pakete, Sicherheitsprüfung (Audit) im Build, automatische Update-Vorschläge über einen Bot mit Review. Auch der Maven-Build ruft pnpm auf. |
| Abhängigkeiten Backend | Maven mit Prüfung | Abhängigkeitsprüfung auf bekannte Schwachstellen im Build, festgelegte Versionen, Prüfsummen bzw. Signaturprüfung, Software-Stückliste (SBOM) je Release. |

---

## 3. Backend-Architektur

### 3.1 Schichten und Pakete

Die technischen Schichten (`domain`, `repository`, `service`, `web.rest`, `security`, `config`) werden um fachliche Module ergänzt; innerhalb eines Moduls gilt dieselbe Schichtung:

| Modul | Inhalt |
|---|---|
| `domain` | JPA-Entitäten |
| `repository` | Spring-Data-Repositories, jede Abfrage ist auf den Eigentümer eingeschränkt |
| `service` | Fachlogik, Transaktionen, DTOs und Mapper (MapStruct) |
| `web.rest` | REST-Controller, Fehlerbehandlung nach RFC 7807 (Problem Details) |
| `security` | OIDC-Konfiguration, Rollen-Mapping aus Keycloak, Hilfsfunktion für den aktuellen Benutzer |
| `account` | Gymprint-Profil (`UserProfile`), Abgleich mit Keycloak bei der Anmeldung, aktueller Eigentümer (`CurrentUserService`), Datenvertrag der Module (`UserDataContributor`, ADR 0018) |
| `ai` | Agent, Werkzeuge, Prompt-Bausteine, Planerzeugung, LLM-Client, Agentenlauf-Verwaltung |
| `sync` | Annahme der Offline-Warteschlange, Idempotenz |
| `settings` | Einstellungen der Person (`UserSettings`, über alle Geräte synchronisiert), Kennzahlen der Einstellungen (ADR 0026) |
| `exercise` | Gemeinsame Übungsbibliothek: Grundbestand und Import, normierte Stammdaten, Suche, Bibliotheksversion und Gesamtabzug für die Spiegelung im Client, Quellen und Lizenzen (ADR 0029); eigene Übungen (Eigentümer nullbar, Sync-Handler, Datenauskunft), Vorschlag für alle und Duplikatprüfung (ADR 0031); Administration: Prüfliste, Pflege, Zusammenführen und Import neuer Fassungen mit Vorschau (ADR 0032) |
| `plan` | Trainingspläne mit Planübungen und Satzvorlagen, Synchronisation mit Versionsprüfung und Drei-Wege-Zusammenführung, geschätzte Dauer, Verwendung von Übungen (ADR 0033) |
| `workout` | Aktives Training, abgeschlossene Einheiten mit Übungen und Sätzen, Korrekturen, Kennzahlen und Bestleistungen (ADR 0040), Domänenereignisse zu Start, Abschluss, Korrektur, Löschung und Bestleistung (ADR 0038) |
| `nutrition` | Ernährungstage mit Wasser (Zähler) und Momentaufnahme der Ziele, Einträge, Tagesziele, Werte je Tag für die Statistik (ADR 0066) |
| `event` | Domänenereignisse über eine Outbox-Tabelle, Zustellung genau einmal nach dem Commit, Nachholen nach Neustart (ADR 0038) |
| `notification` | Push-Abonnements, Erinnerungs-Scheduler, Versand |
| `importexport` | Gymprint- und LOCALlift-Import, Datenexport |
| `gym` | Gyms, Gerätebestand, Geräte-Übungs-Zuordnung, Ausführbarkeitsberechnung, Meldungen und Bestätigungen, Wirksamkeit von Meldungen, Änderungsverlauf, Rückgängig, Dublettenerkennung, Vorlagen, Moderation |
| `catalog` | Gerätetypen, Hersteller, Gerätemodelle, Herstellerquellen, Adapter je Quelle, regelmäßige Abfrage, Prüfliste für unsichere Zuordnungen |
| `profile` | Fitnessprofil, Körpergewichtsverlauf, Einschränkungen, Vorlieben, Einwilligung für Gesundheitsangaben |
| `program` | Trainingsprogramme, Programmversionen, Planvorschläge, Änderungsliste, Auswertung der Historie, Akzeptanzlogik, Planungs-Scheduler |
| `admin` | Übungsimport, Gerätekatalog, Herstellerquellen, Moderation der Gym-Daten, KI-Konfiguration, Kennzahlen |
| `rival` | Kontrahenten-Modus: Profil, Verbindungen, Kopplung per QR-Code, Mitteilungen, Reaktionen, Versand. Liest Trainings- und Bestleistungsereignisse nur über Domain-Events des Moduls `workout`, nie über dessen Repositories. Kein Zugriff aus dem Modul `ai` (ArchUnit-Regel). |
| `billing` | Abrechnung der KI-Kosten über Stripe (ADR 0112): Konto je Person, Meldungen des Verbrauchs (Meter-Events), Webhooks, Gebühren, Mindestbetrag, Ausgleich, Zeiträume ohne Weitergabe, EZB-Kurse. Liest Kosten nur über `AiCostService`; sperrt den KI-Trainer über die Schnittstelle `AiBillingGate` des Moduls `ai`. Stripe nur über den eigenen `StripeClient` (`OutboundHttp.external()`). |

ArchUnit-Tests stellen sicher, dass Controller nicht direkt auf Repositories zugreifen und das Modul `ai` die Fachdaten nur über Services verändert.

### 3.2 Mandantentrennung (Datenbesitz)

- Jede benutzerbezogene Tabelle hat eine Spalte `owner_id`, die auf das Gymprint-Benutzerprofil verweist.
- Der Eigentümer wird **immer** aus dem Sicherheitskontext ermittelt, nie aus Request-Parametern.
- Repositories bieten nur Methoden mit Eigentümer-Einschränkung an. Methoden ohne Einschränkung gibt es nicht. Umsetzung (ADR 0018): Entitäten erben von `OwnedEntity`, Repositories von `OwnedRepository`; ArchUnit prüft jede Methode.
- Ein Zugriff auf eine fremde ID liefert „nicht gefunden" (HTTP 404) statt „verboten", um keine Existenz preiszugeben.
- Integrationstests prüfen für jede Ressource den Zugriff mit einem zweiten Benutzer.
- **Gym-Daten** sind für alle angemeldeten Personen lesbar (außer Homegyms: diese sind nur für den Eigentümer und für Mitnutzende lesbar, die über einen Teilen-Link beigetreten sind). Schreibzugriff auf öffentliche Gyms haben alle angemeldeten Personen, die nicht von der Gym-Pflege ausgeschlossen sind; auf Homegyms der Eigentümer und, falls beim Teilen erlaubt, die Mitnutzenden. Homegyms erscheinen weder in der Suche noch in der Standortabfrage anderer Personen. Schreibzugriffe werden je Person begrenzt (z. B. höchstens 100 Änderungen pro Tag), um Missbrauch und Fehlbedienung einzudämmen. Im Änderungsverlauf wird die Person intern gespeichert, nach außen aber nicht angezeigt.
- **Gesundheitsangaben** (Körperdaten, Einschränkungen) liegen in eigenen Tabellen. Der Zugriff erfolgt nur über den Profil-Service, der vor jeder Weitergabe an den Agenten die Einwilligung prüft. Keine Admin-Ansicht liest diese Tabellen.
- **Kontrahenten-Daten** sind die einzige Ausnahme vom Grundsatz, dass Mitglieder einander nicht sehen (entschiedene Ausnahme von E-07, siehe E-58). Lesbar für eine andere Person sind ausschließlich der Anzeigename, Mitteilungen (RivalEvent) und Reaktionen, und nur, solange eine bestätigte, nicht blockierte Verbindung besteht. Neue Mitteilungen entstehen und fließen nur, wenn beide den Modus eingeschaltet haben; der bis dahin entstandene Verlauf bleibt bei pausiertem Modus lesbar. Die Prüfung liegt in einer einzigen Methode des Rival-Service, die jede lesende Abfrage verwendet; Repositories liefern Kontrahenten-Daten nur über die Verbindungstabelle. Fremde Trainings, Pläne, Profile und Gyms bleiben auch für Kontrahenten unzugänglich. Die Geschlechtsangabe verlässt den Profil-Service nie als Wert; der Rival-Service fragt nur „welche Textfassung für Person X“ ab und erhält „neutral“, „weiblich“ oder „männlich“; ohne Angabe kommt „neutral“ zurück. Voraussetzung ist die Einwilligung in den Modus. Integrationstests prüfen: kein Zugriff ohne Verbindung, nach dem Beenden, nach dem Blockieren, im pausierten Modus und auf fremde Trainingsdaten über die Kontrahenten-Endpunkte.

### 3.3 Datenmodell

Alle Primärschlüssel sind **UUIDs, die auch der Client erzeugen darf**. Das ist Voraussetzung für die Offline-Erfassung und für idempotente Wiederholungen. Änderbare Entitäten haben eine Versionsspalte für optimistisches Sperren sowie Erstellungs- und Änderungszeitpunkt.

| Entität | Wichtige Attribute | Beziehungen |
|---|---|---|
| UserProfile | Keycloak-Subject, Anzeigename, E-Mail, Sprache, Zeitzone, Erstellungszeit | 1:1 zu UserSettings, 1:n zu allen Fachdaten |
| UserSettings | Gewichtseinheit, Design, Sprache, Bewegung reduzieren, Wochenbeginn, KI aktiviert, Anstrengung und Notiz je Satz, Dauer von „Rückgängig“ (#51); Erinnerung aktiv, Uhrzeit, Wochentage (Bitmaske) folgen mit #81. Leere Felder heißen „nicht gewählt“ (ADR 0026) | gehört zu UserProfile, ID = Profil-ID |
| ConsentRecord | Version (`notice_version`), Zeitpunkt (`decided_at`), akzeptiert; je Bestätigung ein Datensatz (ADR 0020) | n:1 UserProfile, n:1 PrivacyNoticeVersion |
| PrivacyNoticeVersion | Version (`notice_version`), Text (de, en) als Markdown, gültig ab (leer bei Entwürfen; aktivierte Fassungen sind unveränderlich, ADR 0020) | global |
| Exercise | UUID (beim Grundbestand aus der Slug-ID abgeleitet, ADR 0029), Slug-ID (z. B. `ex-bench-press`), Name (de, en), Beschreibung (de, en), Kategorie, Bewegungsmuster, Equipment, Schwierigkeit, Standard-Erfassungsart, erlaubte Erfassungsarten, einseitig ja/nein, Bild-URL, aktiv, Herkunft (Grundbestand, Mitglied, Agent), Sichtbarkeit (eigen, für alle), Prüfstatus (geprüft, ungeprüft, abgelehnt, zusammengeführt in), Quellenlinks (bei Herkunft Agent), Bibliotheksversion | optional n:1 UserProfile (nur bei eigenen Übungen); n:m Muskelgruppen und Tags als Element-Collections |
| WorkoutPlan | Name, Beschreibung, Tags, geschätzte Dauer, Herkunft (eigen, KI-Plan, KI-Programm, geteilt, importiert), archiviert; Fassungen je Version für die Zusammenführung (ADR 0033) | n:1 UserProfile, 1:n PlanExercise |
| PlanExercise | Reihenfolge, Erfassungsart (optional, sonst aus Übungseinstellungen bzw. Übung), Parameter der Erfassungsart als JSON (z. B. Arbeitszeit, Pausenzeit, Runden), Gruppe für Supersatz bzw. Zirkel | n:1 WorkoutPlan, n:1 Exercise, 1:n SetTemplate |
| SetTemplate | Reihenfolge, Gewicht in kg (Zusatz- oder Unterstützungsgewicht je nach Art), Wiederholungen, Dauer in Sekunden, Distanz in Metern, Runden, Intensität (Wert und Einheit, z. B. Stufe, Watt, km/h), Seite, Pause in Sekunden; nicht benötigte Felder bleiben leer | n:1 PlanExercise |
| UserExerciseSetting | Erfassungsart, Parameter als JSON, Satzanzahl, Pause, zuletzt geändert, Herkunft (Training, Konfigurator, Agent) | n:1 UserProfile, n:1 Exercise, eindeutig je Person und Übung |
| UserEquipmentSetting | Einstellungen als Liste von Name und Wert (z. B. „Sitzhöhe“ = „4“), zuletzt geändert | n:1 UserProfile, n:1 Exercise, n:1 Gym, optional n:1 GymEquipment; eindeutig je Person, Übung und Gym |
| ActiveWorkout | Startzeit, aufgeklappte Übung, Stand als strukturierte JSON-Spalte (Übungen, Zielsätze, protokollierte Sätze, aktuelle Werte, für dieses Training ersetzte Übungen), letzte Aktualisierung, Gerätekennung, Kennzeichen „ohne Gym“ | 1:1 UserProfile, n:1 WorkoutPlan, optional n:1 Gym |
| WorkoutSession | Planname (Momentaufnahme), Start, Ende, Dauer, aktive Zeit, Pausenzeit, Volumen, Satzanzahl, Arbeitszeit und Distanz (Ausdauer, Intervall), Planerfüllung in Prozent, Anzahl Bestleistungen, Bewertung (1 bis 5, optional), Notiz, Ende korrigiert ja/nein, Programmtag, geplant für Datum (falls verschoben), Art der Gym-Bestimmung (Standort, selbst gewählt, festes Gym, ohne Gym) | n:1 UserProfile, optional n:1 WorkoutPlan (bleibt bei Löschung leer), optional n:1 Gym, 1:n SessionExercise |
| SessionExercise | Übungsname (Momentaufnahme), Reihenfolge | n:1 WorkoutSession, n:1 Exercise, 1:n LoggedSet |
| LoggedSet | Gewicht in kg, Wiederholungen, Dauer (bei Zeitübungen), Satzart (normal, Aufwärmen, Drop, Versagen), Anstrengung (optional), Notiz (optional), Erfassungsart (Tippen, Sprache, Benachrichtigung), Zeitpunkt, Reihenfolge | n:1 SessionExercise |
| NutritionDay | Datum, Wasser in ml | n:1 UserProfile, eindeutig je Datum, 1:n FoodEntry |
| FoodEntry | Bezeichnung, kcal, Protein, Kohlenhydrate, Fett, Mahlzeittyp, Zeitpunkt | n:1 NutritionDay |
| NutritionGoals | kcal, Protein, Kohlenhydrate, Fett, Wasser | 1:1 UserProfile |
| SharedPlan | Prüfsumme (SHA-256) des Tokens, das das Gerät zufällig erzeugt (128 Bit, nicht erratbar; der Server kennt das Token nie), Momentaufnahme des Plans samt Definitionen der verwendeten eigenen Übungen als JSON, optionaler Hinweis der teilenden Person, Ablaufdatum, widerrufen (ADR 0036) | n:1 UserProfile, n:1 WorkoutPlan |
| GymShare | Token (zufällig, nicht erratbar, nur als Prüfsumme gespeichert), Berechtigung (ansehen, mitpflegen), Ablaufdatum, widerrufen | n:1 Gym (nur Homegym) |
| GymMember | beigetreten am, Berechtigung | n:1 Gym (nur Homegym), n:1 UserProfile; Eigentümer sieht nur die Anzahl |
| Conversation | Titel, letzte Aktivität | n:1 UserProfile, 1:n ChatMessage |
| ChatMessage | Rolle (user, assistant), Inhalt, Zeitpunkt, Status (streaming, fertig, Fehler) | n:1 Conversation, 1:n ToolInvocation |
| ToolInvocation | Werkzeugname, Argumente (JSON), Ergebnis (JSON, gekürzt), Erfolg, Dauer | n:1 ChatMessage |
| AgentRun | Status (wartend, läuft, fertig, Fehler, abgebrochen), Start, Ende, Iterationen, Token-Zahlen, Fehlertext | n:1 ChatMessage |
| AiUsage | Datum, Anzahl Läufe, Tokens | n:1 UserProfile, für Kontingente |
| AiUsageCost | Tag (Zeitzone der Person), Art, Modell, Aufrufe, vier Token-Arten, Kosten in Millionstel der Währung, Aufrufe ohne Preis | n:1 UserProfile, KI-Kosten je Person (#254, ADR 0110) |
| AiModelConfig | Zweck (Chat, Sprache), Anbieter, Modellname, Referenz auf API-Schlüssel im Geheimnisspeicher (`GYMPRINT_AI_KEY_…`), Region, Kontextgröße, Temperatur, maximale Iterationen, Tageskontingent, Parallelität, Debug erlaubt, aktiv, bestandener Verbindungstest (Fingerabdruck) | global, je Zweck genau eine aktiv (ADR 0069) |
| PushSubscription | Endpoint, Schlüssel, Gerätebezeichnung, letzte erfolgreiche Zustellung | n:1 UserProfile |
| ReminderDispatch | geplanter Zeitpunkt, versendet, Fehler | n:1 UserProfile, verhindert Doppelversand |
| IdempotencyKey | Schlüssel, Ergebnis-Status, Zeitpunkt | n:1 UserProfile, Aufbewahrung 30 Tage |
| Provider (Anbieter) | Name, Website, aktiv | global, 1:n Gym |
| Gym | Name, Anbieter (optional), Adresse, Ort, Postleitzahl, Land, Geokoordinaten (optional), Zeitzone, Status (aktiv, gesperrt, zusammengeführt in), Art (öffentlich, Homegym), Adresse bei Homegym optional, angelegt von (intern, bei Kontolöschung anonymisiert) | optional n:1 UserProfile (Eigentümer, nur Homegyms), 1:n GymShare, 1:n GymMember |
| GymManufacturer | Reihenfolge (Haupthersteller zuerst) *(Ausbaustufe 2)* | n:1 Gym, n:1 Manufacturer; ein Gym kann mehreren Herstellern zugewiesen sein |
| GymTemplate | Name (z. B. „typisches Fitnessstudio“), Liste von Gerätetypen mit Standardanzahl und Bereich | global, vom Administrator gepflegt |
| Manufacturer | Name, Website, aktiv | global |
| ManufacturerSource | Hersteller, Art (Schnittstelle, Datenfeed, Datei), Adresse, Zugangsdaten-Referenz im Geheimnisspeicher, Adapter, Abfrageintervall, Lizenz- und Nutzungshinweis, aktiv, letzte Abfrage, Ergebnis, Prüfsumme bzw. Änderungsmarke *(Ausbaustufe 2)* | n:1 Manufacturer |
| EquipmentModel | Hersteller, Produktlinie, Modellname, Artikelnummer, Gerätetyp, Gewichtsart, Gewicht minimal, maximal, Schrittweite, Status (aktuell, eingestellt), Herkunft (Hersteller oder Mitglieder), externe ID der Quelle, zuletzt aktualisiert | n:1 Manufacturer, n:1 EquipmentType |
| EquipmentModelAdjustment | Name des verstellbaren Punkts (z. B. Sitzhöhe), Wertebereich bzw. Stufen | n:1 EquipmentModel, aus Herstellerdaten |
| EquipmentModelExercise | Übung, Herkunft (Hersteller, automatisch zugeordnet, geprüft) | n:1 EquipmentModel, n:1 Exercise |
| CatalogReviewItem | Art (unbekannter Gerätetyp, unsichere Übungszuordnung, Dublette von Mitgliederdatensatz), Vorschlag, Status (offen, freigegeben, verworfen) | n:1 ManufacturerSource oder n:1 EquipmentModel |
| CatalogSyncRun | Quelle, Start, Ende, neu, geändert, eingestellt, zur Prüfung, Fehler | n:1 ManufacturerSource |
| EquipmentType | Slug-ID (z. B. `eq-leg-press-45`), Name (de, en), Equipment-Klasse (normierte Werte), Gewichtsart (feste Scheiben, Steckgewicht, Hantelsatz, Körpergewicht), Standard-Gewichtsbereich | global |
| EquipmentTypeExercise | Übung, Gerätetyp, notwendig oder optional | globale Zuordnung, n:1 EquipmentType, n:1 Exercise |
| GymEquipment | Anzahl, Bereich im Gym, Gewicht minimal, maximal, Schrittweite, Kennzeichen „abweichend vom Modell“ je Wert, wirksamer Status (verfügbar, defekt, entfernt), Statusänderung am, zuletzt bestätigt am, freier Hersteller- und Modelltext (falls kein Modell gewählt) | n:1 Gym, n:1 EquipmentType, optional n:1 EquipmentModel |
| EquipmentStatusReport | Gemeldeter Status, gemeldet am, wirksam ab, Bestätigungen, Widerspruch | n:1 GymEquipment, n:1 UserProfile (intern) |
| EquipmentConfirmation | Art (bestätigt, abgeleitet aus Training), Zeitpunkt | n:1 GymEquipment, n:1 UserProfile (intern) |
| GymExerciseOverride | Übung, Gerätetyp, Art (ergänzt, ausgeschlossen) | n:1 Gym |
| GymExecutableExercise | Übung, Gym, ausführbar über welche Geräte, berechnet am | n:1 Gym, n:1 Exercise. Abgeleitete Tabelle bzw. materialisierte Sicht, wird bei jeder Bestandsänderung neu berechnet |
| GymChangeLog | Gym, Person (intern), Zeitpunkt, Art der Änderung, alter und neuer Wert, rückgängig gemacht durch | n:1 Gym |
| GymAbuseReport | Gym oder Änderung, Grund, Text, Status (offen, erledigt) | n:1 Gym, n:1 UserProfile (intern), wird von Administratoren bearbeitet |
| GymContributionBan | Person, Grund, bis | n:1 UserProfile |
| UserGymPreference | festes Gym oder Anbieter (genau eins oder keins), Favoriten, zuletzt genutzter Standort je Anbieter | 1:1 UserProfile, optional n:1 Gym, optional n:1 Provider |
| DeviceSetting (nur im Gerät) | Zustimmung zur Standortbestimmung, Zeitpunkt, Bestätigungsfragen an/aus, Vibration | wird nicht an den Server übertragen, außer als Kennzahl ohne Personenbezug |
| FitnessProfile | Hauptziel, Nebenziel, Erfahrung, Trainingsjahre, Tage pro Woche, bevorzugte Wochentage, Dauer je Einheit, Geburtsjahr, Größe, Geschlecht (optional, inkl. „keine Angabe") | 1:1 UserProfile |
| BodyMeasurement | Datum, Körpergewicht, Körperfettanteil | n:1 UserProfile |
| Limitation | Körperbereich (normierte Liste), zu meidende Bewegungsmuster, Freitext, aktiv seit | n:1 UserProfile |
| ExercisePreference | Übung, Art (Favorit, ungeliebt, ausgeschlossen) | n:1 UserProfile, n:1 Exercise |
| HealthDataConsent | Version, erteilt, widerrufen am | n:1 UserProfile |
| OnboardingConversation | Status (läuft, Zusammenfassung offen, bestätigt, abgebrochen), Anzahl Rückfragen, erkannter Stand der Angaben als JSON (je Feld: Wert, Sicherheit, Zitat, bestätigt), Start, Ende | n:1 UserProfile, 1:1 Conversation (Nachrichtenverlauf wie im Chat) |
| SettingProvenance | Feld (z. B. Ziel, Tage pro Woche, Einschränkung), Herkunft (Erstgespräch, Formular, Einstellungen, Import), Zeitpunkt, Zitat (optional, für Gesundheitsangaben nur mit Einwilligung) | n:1 UserProfile, optional n:1 OnboardingConversation |
| TrainingNote | Text, Herkunft, aktiv | n:1 UserProfile |
| ProgramSettings | Aktualisierung aktiv, letzte nächtliche Entscheidung mit Begründung, letzter automatischer Vorschlag, manuelle Auslösungen heute, Gym für das Programm | 1:1 UserProfile |
| Invitation | E-Mail, eingeladen von, Token-Prüfsumme, Status (offen, angenommen, abgelaufen, widerrufen), läuft ab am, Keycloak-Benutzer-ID nach Annahme | n:1 UserProfile (einladende Person) |
| SyncChange | Entität, ID, Version, Art (angelegt, geändert, gelöscht), Änderungszeitpunkt, Änderungsfolge-Nummer | n:1 UserProfile; Grundlage für den Abgleich „Änderungen seit“ |
| TrainingProgram | Name, Status (aktiv, beendet), aktive Version | n:1 UserProfile, 1:n ProgramVersion |
| ProgramVersion | Versionsnummer, gültig ab, Gesamterklärung, Split, Laufzeit, Grundlage (Momentaufnahme der verwendeten Daten als JSON: Gerätebestand, Profilstand, Zeitraum und Kennzahlen der Historie), Herkunft (Agent, manuell, Rückkehr zu früherer Version) | n:1 TrainingProgram, 1:n ProgramDay |
| ProgramDay | Bezeichnung (z. B. „Tag A Push"), Wochentag im Wochenplan, Reihenfolge | n:1 ProgramVersion, 1:1 WorkoutPlan |
| ScheduleOverride | Woche, Programmtag, Art (verschoben, getauscht, ausgelassen), neues Datum | n:1 UserProfile, n:1 ProgramDay; für dauerhafte Änderung wird der Wochentag am ProgramDay geändert |
| ProgramManualChange | Programmtag, Übung (optional), Feld, Wert vorher, Wert nachher (kurze normierte Angaben, nie Freitext), Zeitpunkt. Entsteht beim Bearbeiten des Plans eines Programmtags und bei dauerhaften Verschiebungen; Vorschläge lesen es, damit der Agent bewusste Entscheidungen respektiert (#106, FA-PROG-19, ADR 0079) | n:1 UserProfile, n:1 ProgramDay |
| TodayWorkout | Kürzere Fassung des fälligen Tags nur für heute: Plan, Tag, Zeitbudget, geschätzte Dauer, Übungen mit Sätzen und Pause; schreibt nur der Server (#106, FA-AI-18) | n:1 UserProfile; höchstens eine je Tag |
| PersonalRecord | Übung, Art der Bestleistung (z. B. schwerstes Gewicht bei n Wiederholungen, geschätztes Maximum, meiste Wiederholungen, längste Zeit, bestes Tempo, meiste Runden), Wert, Datum, Einheit | n:1 UserProfile, n:1 Exercise, n:1 LoggedSet bzw. WorkoutSession |
| WeeklyStats | Woche, Trainings, geplante Trainings, Trainingszeit je Art, aktive Zeit, Volumen gesamt und je Muskelgruppe, Sätze je Muskelgruppe, Distanz, Bestleistungen, Planerfüllung | n:1 UserProfile; vorberechnete Aggregation, wird beim Speichern bzw. Ändern einer Einheit aktualisiert |
| PlanProposal | Status (in Erstellung, offen, angenommen, teilweise angenommen, abgelehnt, abgelaufen, ersetzt, fehlgeschlagen), Auslöser (erstmalig, Leistungsdaten mit auslösender Regel, manuell, Profiländerung, Gymänderung, Rückfrage), gültig bis, Gesamterklärung, Ablehnungsgrund, vorgeschlagene Version als JSON | n:1 TrainingProgram, n:1 AgentRun, optional n:1 vorheriger Vorschlag |
| ProposalChange | Art (Übung ersetzt, hinzugefügt, entfernt, Sätze/Wiederholungen geändert, Gewicht geändert, Tag hinzugefügt/entfernt), betroffener Tag, alte Übung, neue Übung, Grund (feste Liste), Erklärung, Entscheidung (offen, angenommen, abgelehnt) | n:1 PlanProposal |
| ProposalFeedback | Freitext oder Rückfrage zum Vorschlag | n:1 PlanProposal |
| RivalProfile | Modus aktiv, Einwilligungsversion und Zeitpunkt, Werte bei Bestleistungen mitteilen, Ruhezeit von und bis, Details in Benachrichtigungen verbergen, ausgeschlossen (durch Administrator, mit Grund). Der Name kommt aus UserProfile (Anzeigename), das Geschlecht aus FitnessProfile. | 1:1 UserProfile |
| RivalConnection | Person A, Person B (kleinere UUID immer als A, eindeutiger Index auf das Paar), Status (bestätigt, blockiert), blockiert von, stummgeschaltet durch A, stummgeschaltet durch B, verbunden seit | n:1 UserProfile (zweimal); beendete Verbindungen werden sofort gelöscht, blockierte bleiben ohne Verlauf als Sperre bestehen |
| RivalPairingToken | Art (QR-Token, Zahlencode), Prüfsumme des Werts, gültig bis (QR-Token 15 Sekunden, Zahlencode 60 Sekunden), eingelöst am, scannende Person, Bestätigung der zeigenden und der scannenden Person, Frist für die Bestätigung (2 Minuten nach dem Einlösen) | n:1 UserProfile (zeigende Person); je zeigender Person höchstens zwei gültige QR-Token und ein Zahlencode; abgelaufene Einträge werden stündlich gelöscht |
| RivalEvent | Art (Training gestartet, Bestleistung), Zeitpunkt des Ereignisses, Daten als JSON (Bezeichnung des Trainingstags, Anzahl Übungen bzw. Übungs-ID, Art der Bestleistung, Wert und Einheit oder „ohne Wert“), Bezug (Trainings- bzw. Satz-ID für Idempotenz), nachgemeldet, Push versendet ja oder nein | n:1 UserProfile (Absender); Löschung nach 90 Tagen |
| RivalReaction | Reaktionsvorlage, Zeitpunkt, ausgelieferte Fassung (neutral, weiblich, männlich) | n:1 RivalEvent, n:1 UserProfile (reagierende Person); höchstens eine je Ereignis und Person |
| ReactionTemplate | Anlass (Trainingsstart, Bestleistung), Reihenfolge, Text je Sprache (de, en) und Fassung (neutral, weiblich, männlich), Emoji (optional), aktiv | global, gepflegt durch Administratoren; inaktive Vorlagen bleiben für bestehende Reaktionen lesbar |
| RivalDelivery | Empfänger, Ereignis oder Reaktion, Status (versendet, still wegen Ruhezeit, stumm, nur Übersicht, fehlgeschlagen), Zeitpunkt | n:1 UserProfile; verhindert Doppelversand, zugleich Verlauf des Empfängers, Aufbewahrung mit dem Ereignis 90 Tage (ADR 0091) |
| RivalReport | Gemeldete Person, Anlass (unerwünschte Verbindung, Missbrauch der Reaktionen, unpassender Name, Sonstiges; automatisch erkannt: auffällig viele Verbindungen, auffällig viele Reaktionen), Herkunft (Mitglied, automatisch erkannt mit Zahl, Grenze und Zeitraum), Notiz, Verbindung beendet ja/nein, Status (offen, erledigt), Ergebnis (#121, ADR 0094) | n:1 UserProfile (meldende Person, nach außen nur als Nummer; bei Kontolöschung leer, die Meldung bleibt) |

Indizes mindestens auf `owner_id` in allen Benutzertabellen, auf `(owner_id, started_at)` bei WorkoutSession, auf `(owner_id, date)` bei NutritionDay und auf den Volltext von Exercise-Namen (PostgreSQL `pg_trgm` für unscharfe Suche).

### 3.4 REST-API

Basis-Pfad `/api`. Alle Endpunkte außer den öffentlich markierten verlangen eine angemeldete Sitzung. Listen sind paginiert. Fehler folgen dem Problem-Details-Format.

| Bereich | Endpunkte (fachlich) |
|---|---|
| Einladungen | Einladung anlegen (Administrator, optional Mitglied mit Kontingent), Liste mit Status, widerrufen, erneut senden |
| Konto | aktuelles Konto lesen, Einstellungen lesen und ändern, Einwilligung abgeben, aktuelle Datenschutzversion lesen (öffentlich), Konto löschen |
| Übungen | Bibliothek suchen und filtern, eigene Übung anlegen, ändern, löschen, globale Übung kopieren, KI-Beschreibung anfordern, eigene Übung für alle vorschlagen, vom Agenten recherchierte Übung bestätigen; Admin: Prüfliste für vorgeschlagene Übungen (freigeben, korrigieren, zusammenführen, ablehnen) |
| Pläne | Liste, Detail, anlegen, ändern, duplizieren, löschen, teilen (Token erzeugen, widerrufen), geteilten Plan per Token ansehen und importieren, Datei-Import |
| Training | aktives Training lesen, starten, Zwischenstand speichern, beenden, abbrechen |
| Historie | Einheiten paginiert, Detail, korrigieren, löschen, Fortschritt je Übung |
| Dashboard | Kennzahlen für heute, Woche und Streak sowie nächster fälliger Trainingstag in einem Aufruf |
| Wochenplan | Woche lesen (geplant, erledigt, verschoben, ausgelassen, außerplanmäßig), Trainingstag verschieben, tauschen, auslassen, Wochenplan dauerhaft ändern, nächsten fälligen Tag abfragen |
| Statistik | Kennzahlen für Zeitraum mit Vorperiodenvergleich, Reihen je Woche (Häufigkeit, Zeit nach Art, Volumen nach Muskelgruppe, Planerfüllung), Muskelgruppen-Verteilung, Verlauf je Übung und Kennzahl, Aktivitätskalender, Bestleistungen, Körperdaten (nur mit Einwilligung); alle Antworten als Datenreihen, Darstellung im Client |
| Ernährung | Tage, Einträge, Wasser und Ziele nur über die Synchronisation (`nutrition-day`, `food-entry`, `nutrition-goals`); Werte je Tag gegen das damals gültige Ziel unter `GET /api/statistics/nutrition` (ADR 0066) |
| Synchronisation | Warteschlange annehmen (`POST /api/sync/push`, Stapel bis 200 Operationen mit Idempotenzschlüssel), Änderungen seit einer Änderungsfolge-Nummer abrufen (`GET /api/sync/changes?since=&limit=`), Erstbefüllung der lokalen Kopie (`GET /api/sync/snapshot`, gestreamt); Ablauf und Ergebnisarten in ADR 0023 |
| KI | Konversationen auflisten, Nachrichten lesen, Nachricht senden (startet Agentenlauf), Ereignisstrom eines Laufs abonnieren, Lauf abbrechen, Konversation leeren |
| Push | VAPID-Public-Key lesen (`GET /api/push/vapid-public-key`), Abonnement anlegen oder erneuern (`POST /api/push/subscriptions`, mit `id` oder `previousEndpoint`), eigene Geräte auflisten und einzeln entfernen (`GET`, `DELETE /api/push/subscriptions/{id}`), Testbenachrichtigung (`POST /api/push/test`); nur an freigegebene Push-Dienste (ADR 0064) |
| Import/Export | vollständigen Export erzeugen (`GET /api/account/export`), Import vorab prüfen (`POST /api/account/import/preview`) und ausführen (`POST /api/account/import`), beide mit der Datei als Rumpf und `includeSettings` (ADR 0067) |
| Gyms | Hersteller eines Gyms zuweisen und entfernen, Modellkatalog der zugewiesenen Hersteller für die Bestückung abrufen, Gyms und Anbieter suchen, Gyms in der Nähe eines übergebenen Standorts ermitteln (Koordinaten werden nur für die Anfrage verwendet und nicht gespeichert oder protokolliert), Detail mit Gerätebestand und ausführbaren Übungen, festes Gym oder Anbieter und Favoriten setzen, Ausführbarkeit eines Plans in einem Gym prüfen mit Ersatzvorschlägen, Homegym anlegen und dessen Geräte pflegen, Homegym per Link teilen (Link erzeugen, widerrufen, Berechtigung festlegen, Zugriff für alle beenden), Vorschau eines geteilten Homegyms, beitreten und verlassen, Meldung abgeben |
| Gym-Pflege | Gym anlegen (mit Dublettenprüfung und Vorlage), Geräte gesammelt abhaken, Gerät anlegen und ändern, Status melden, Angaben bestätigen, gym-spezifische Zuordnung ergänzen oder einschränken, Änderungsverlauf, Änderung rückgängig machen, Missbrauch melden, nächste offene Bestätigungsfrage abrufen |
| Gerätekatalog | Gerätetypen und Herstellermodelle durchsuchen (Autovervollständigung), Modell per Artikelnummer finden, Mitgliederdatensatz für ein Modell anlegen. Umsetzung im MVP (#83, ADR 0056): `GET /api/equipment-types`, `GET/POST /api/equipment-models`, `GET/PATCH /api/equipment-models/{id}`, `POST …/exercises`; Bestand `GET/POST /api/gyms/{id}/equipment`, Sammelpflege `POST …/equipment/batch`, Kopie `POST /api/gyms/{id}/copy-from/{sourceId}`, `PATCH /api/gym-equipment/{id}` und `POST …/confirm`, `…/status`, `…/remove` |
| Erstgespräch | Gespräch starten oder fortsetzen, Nachricht senden (Text), Audio zur Umwandlung senden, Ereignisstrom wie beim Chat, aktuellen Stand der erkannten Angaben lesen, einzelne Angabe in der Zusammenfassung korrigieren, Zusammenfassung bestätigen (übernimmt in die Einstellungen und stößt den ersten Planvorschlag an), abbrechen |
| Fitnessprofil | Notizen zum Training lesen, ändern, löschen; Herkunft je Angabe lesen; Profil lesen und ändern, Körpermessungen, Einschränkungen, Vorlieben, Einwilligung für Gesundheitsangaben erteilen und widerrufen |
| Programm | aktives Programm mit Version und Erklärung, Versionsverlauf, Aktualisierungseinstellungen, Vorschlag anfordern, offenen Vorschlag lesen, Vorschlag annehmen (ganz oder mit Entscheidungen je Änderung), ablehnen mit Grund, Rückfrage stellen, zu früherer Version zurückkehren |
| Kontrahenten | Eigenes Kontrahentenprofil lesen und ändern (Modus, Werte mitteilen, Ruhezeiten, Details verbergen), Einwilligung erteilen und widerrufen (der Widerruf löscht Verbindungen sowie eigene Mitteilungen und Reaktionen), QR-Token erzeugen und erneuern (nur mit gültiger Einwilligung, sonst HTTP 403 mit Hinweis auf das Einschalten; liefert Token, Zahlencode, Ablauf), Token oder Zahlencode einlösen (ebenfalls nur mit Einwilligung; liefert den Namen der Gegenseite zur Bestätigung), Kopplung bestätigen oder ablehnen, Status einer Kopplung abfragen (für die zeigende Person, über den Ereignisstrom), Kontrahenten auflisten, Verlauf je Kontrahent und gesamt (paginiert, 90 Tage), Reaktionsvorlagen für ein Ereignis mit den Texten in der Fassung für den Empfänger, Reaktion setzen, ändern, zurücknehmen, stummschalten, Verbindung beenden, blockieren, Blockierung aufheben, melden |
| Admin | Reaktionsvorlagen pflegen, Meldungen zum Kontrahenten-Modus (vom Modus ausschließen), Übungsimport, Übungen pflegen, Gerätekatalog und globale Zuordnungen, Herstellerquellen und Abfrageläufe, Prüfliste, Gym-Vorlagen, Moderation (Rücksetzen, Zusammenführen, Sperren, Ausschluss), KI-Konfiguration, Einstellungen der Planaktualisierung, Datenschutzversionen, Kennzahlen, Management-Endpunkte (Spring Boot Actuator unter `/management`, ADR 0006, ADR 0019) |

Die Dashboard- und Insight-Werte (letztes Gewicht, bestes Set, Volumentrend) werden serverseitig berechnet und gecacht, statt jedes Mal alle Einheiten im Client zu durchlaufen.

### 3.5 Authentifizierung und Autorisierung

**Verfahren:** Backend-for-Frontend mit Spring Security (OAuth 2.0 Client) gegen den zentralen Keycloak. Der Monolith ist ein vertraulicher OIDC-Client (Authorization Code Flow mit PKCE). Nach dem Login hält der Server die Tokens, der Browser erhält nur ein HttpOnly-Sitzungscookie. Damit gelangen keine Access-Tokens in den Browser-Speicher (Backend-for-Frontend-Muster).

| Thema | Vorgabe |
|---|---|
| Realm | `gymprint` |
| Client | `gymprint-web`, vertraulich, Standard Flow mit PKCE, Redirect-URIs nur auf die eigene Domain |
| Client der Apps | `gymprint-mobile`, öffentlich, nur Authorization Code mit PKCE S256 im System-Browser, Rückkehr nur auf `https://<Gymprint>/login/app/callback`, die das System nur der App dieser Domain gibt (iOS ab 17.4). Die Apps senden ihr Zugriffstoken als `Authorization: Bearer` an `/api/**`; der Server prüft Signatur, Ablauf, Aussteller und Zielgruppe `gymprint-api`, ohne Sitzung und CSRF. `/api/admin/**` und `/management/**` nehmen diese Tokens nie an (ADR 0127). |
| Rollen | Realm-Rollen `ROLE_USER` (Standard für neue Konten) und `ROLE_ADMIN`. Eine eigene Rolle für die Gym-Pflege gibt es nicht; jede angemeldete Person darf Gyms pflegen, solange kein Ausschluss besteht. Abbildung über einen Mapper in den Claim `roles`, den der Monolith ausliest. |
| Sitzung | Server-Sitzung mit HttpOnly-, Secure- und SameSite=Lax-Cookie. Lebensdauer an die Keycloak-SSO-Sitzung gekoppelt, Refresh-Token serverseitig. Für Studio-Nutzung lange Sitzungen (z. B. 30 Tage „Angemeldet bleiben"). |
| CSRF | CSRF-Token per Cookie `XSRF-TOKEN`, Angular sendet es als Header `X-XSRF-TOKEN` mit. |
| Sprache | Cookie `gymprint-lang` (nur `de` oder `en`, `SameSite=Lax`, ein Jahr) mit der Gerätesprache, damit der Server die passenden Texte vorlädt (ADR 0114). |
| Logout | RP-initiated Logout bei Keycloak, danach Rückleitung zur Startseite. |
| Registrierung | Selbstregistrierung im Realm abgeschaltet. Einladung (ADR 0021): Gymprint legt über die Admin-API (Service-Account `gymprint-admin-client`, Rechte nur für Benutzer dieses Realms) einen aktiven Benutzer ohne Zugangsdaten mit den erforderlichen Aktionen „Passwort setzen“ und „E-Mail bestätigen“ an und lässt Keycloak die E-Mail mit dem Link versenden, gültig 7 Tage und nur einmal verwendbar. Ohne Passwort ist keine Anmeldung möglich. Einen deaktivierten Benutzer verwendet Gymprint nicht, weil Keycloak für deaktivierte Benutzer keinen Aktions-Link verschickt. Mit der ersten Anmeldung oder dem eingelösten Link ist die Einladung „angenommen“. Ein täglicher Lauf (ShedLock) setzt abgelaufene Einladungen auf „abgelaufen“ und löscht den unbestätigten Benutzer; Widerrufen löscht ihn sofort. |
| Benutzerabgleich | Bei jedem Login wird UserProfile aus dem ID-Token aktualisiert (Name, E-Mail, Sprache), bei den Apps einmal je Zugriffstoken. |
| Kontolöschung | `DELETE /api/account` löscht alle Fachdaten über die `UserDataContributor` in einer Transaktion und legt dabei einen Outbox-Eintrag (`account_deletion`) an, beendet alle Sitzungen der Person und löscht danach das Keycloak-Konto über die Admin-API mit einem eigenen Service-Account (`gymprint-admin-client`, nur Recht „manage-users"). Ist Keycloak nicht erreichbar, holt ein Lauf das Löschen mit wachsendem Abstand nach; bis dahin ist keine Anmeldung möglich und die Administration sieht den Eintrag (ADR 0027). |
| Login-Design | Eigenes Keycloak-Theme im Gymprint-Design, mobil optimiert. |
| Sicherheitsfunktionen | Brute-Force-Schutz, Passwortrichtlinie, E-Mail-Verifizierung, zweiter Faktor (TOTP) Pflicht für `ROLE_ADMIN` bei Anmeldung mit Passwort; Passkeys (Fingerabdruck, Face ID, Displaysperre) für alle, eingerichtet aus den Einstellungen über `kc_action` (ADR 0120). |

**Offline und Sitzung:** Läuft die Sitzung ab, während das Gerät offline ist, bleiben die gepufferten Trainingsdaten im Gerät. Nach erneutem Login wird die Warteschlange übertragen. Der Puffer ist an das Keycloak-Subject gebunden, damit bei Benutzerwechsel auf einem Gerät keine Daten vermischt werden.

### 3.6 Offline-Strategie und Synchronisation

**Grundsatz:** Die gesamte App ist offline nutzbar, nur die KI-Unterstützung nicht. Der Client hält dazu eine vollständige lokale Kopie der eigenen Daten in IndexedDB und arbeitet immer zuerst lokal (Local First). Der Server bleibt führend und gleicht ab.

| Bereich | Offline-Verhalten |
|---|---|
| App-Shell (HTML, JS, CSS, Schriften, Icons, Übersetzungen) | Vorab im Service Worker gecacht. |
| Eigene Daten (Pläne, Programme, Trainingseinheiten, aktives Training, Ernährung, Fitnessprofil, Einstellungen, Übungseinstellungen, eigene Übungen, eigene und mitgenutzte Homegyms, Einwilligungen) | Vollständig lokal lesbar und schreibbar. |
| Übungsbibliothek, Gerätekatalog | Vollständig gespiegelt, aktualisiert anhand der Version. |
| Öffentliche Gyms | Festes Gym, Standorte des Anbieters und Favoriten vollständig gespiegelt und offline pflegbar; andere Gyms nur nach vorherigem Aufruf im Lesecache. |
| Historie und Statistik | Aus der lokalen Kopie berechnet (gleiche Regeln wie auf dem Server), die vorberechneten Wochenwerte werden mitgespiegelt. |
| Teilen | Link kann offline erzeugt werden (client-erzeugtes, zufälliges Token); er wird beim nächsten Abgleich registriert und ist erst danach für andere nutzbar. |
| Import und Export | Offline möglich; Import wird lokal ausgewertet und synchronisiert. |
| Kontrahenten | Liste und Verlauf liegen im Lese-Cache (90 Tage) und sind offline lesbar. Reaktionsvorlagen werden nicht roh gespiegelt, sondern die fertige Auswahl je Mitteilung in der Fassung der empfangenden Person (ADR 0092, ADR 0093); so sieht der Client nie das Geschlecht. Ein offline gestartetes Training und offline erzielte Bestleistungen erzeugen RivalEvents erst auf dem Server beim Abgleich; der Client sendet keine eigenen Mitteilungen. Reaktionen sind offline wählbar und laufen über die Warteschlange. Verbinden ist nur online möglich. |
| Nur online | KI (Chat, Erstgespräch, Vorschläge, Beschreibungen), neuen Kontrahenten verbinden, Anmeldung und Einladung bei Keycloak, Kontolöschung, Übernahme fremder geteilter Pläne, Suche nach nicht gespiegelten Gyms. Schaltflächen sind offline deaktiviert und erklären warum. |

**Erstbefüllung und Abgleich:** Nach der Anmeldung lädt der Client einen vollständigen Stand der eigenen Daten. Danach holt er nur noch Änderungen seit seiner letzten Änderungsfolge-Nummer (SyncChange) und sendet eigene Änderungen über die Warteschlange. Abgleich beim App-Start, beim Online-Ereignis, nach jeder Änderung (gebündelt) und über Background Sync, wo verfügbar. Nach einem Fehler wartet der Client mit wachsendem Abstand (2 s bis 5 min, mit Zufallsanteil); Konflikte, verworfene und abgelehnte Änderungen sammelt er in einem Konfliktspeicher, den die Statuszeile anzeigt (ADR 0025).

**Warteschlange:** Jede Operation hat eine client-erzeugte UUID als Idempotenzschlüssel, die Ziel-Entität mit ihrer UUID und Basisversion, die Art der Operation und einen Zeitstempel. Der Client überträgt in Reihenfolge und stapelweise. Der Server verarbeitet jede Operation genau einmal und quittiert pro Schlüssel mit der neuen Version.

**Konflikte:**

| Datenart | Regel |
|---|---|
| Aktives Training, Ernährungseinträge, Einstellungen, Übungseinstellungen | Je Feld „neuester gewinnt“ anhand des Änderungszeitpunkts. |
| Wasser je Tag | Zähler: das Gerät sendet die Differenz, der Server addiert (genau einmal je Idempotenzschlüssel); kommt ein Serverstand an, rechnet das Gerät seine noch offenen Differenzen dazu (ADR 0066). |
| Abgeschlossene Einheiten | Kein Konflikt beim Anlegen; Korrekturen nach „neuester gewinnt“ je Satz. |
| Pläne und Programme | Versionsprüfung. Betreffen beide Änderungen unterschiedliche Teile (z. B. unterschiedliche Übungen), wird automatisch zusammengeführt; sonst zeigt die App beide Fassungen und lässt wählen (FA-PWA-05). Pläne: Drei-Wege-Vergleich gegen die gespeicherte Fassung der Basisversion, je Planfeld und je Planübung (UUID), Löschen gewinnt (ADR 0033). |
| Gym-Daten (Community) | Jede Änderung ist eine eigene Operation und wird in Eingangsreihenfolge angewendet und im Verlauf protokolliert; Rückgängig bleibt möglich. |
| Löschen gegen Ändern | Löschen gewinnt, die Änderung wird der Person als verworfen angezeigt. |

**Speicher:** Beim ersten Start wird dauerhafter Speicher angefordert. Die lokale Kopie ist an das Keycloak-Subject gebunden (eine Datenbank je Person, benannt nach einem Hash der Profil-ID) und wird beim Abmelden auf Wunsch gelöscht, aber nur, wenn die Warteschlange leer ist; sonst warnt die App mit der Anzahl nicht übertragener Änderungen. Umsetzung mit Dexie, Objekt und Operation entstehen in einer Transaktion (ADR 0024).

**Grundsatz:** Der Service Worker darf beim Update niemals ungesicherte Daten verwerfen. Neue Versionen werden erst nach Bestätigung aktiviert; Schemaänderungen der lokalen Datenbank werden als Migration ausgeführt, bevor die neue Version arbeitet.

### 3.7 KI-Agent auf dem Server

#### 3.7.1 Ablauf eines Agentenlaufs

1. Der Client sendet eine Nachricht. Der Server legt die Benutzernachricht und eine leere Assistentennachricht an und erzeugt einen AgentRun im Status „wartend". Antwort: IDs von Nachricht und Lauf.
2. Der Client abonniert den Ereignisstrom des Laufs per **Server-Sent Events**. Ereignistypen: Token, Werkzeug gestartet, Werkzeug beendet (mit Erfolg), Debug (nur bei Freigabe), fertig, Fehler.
3. Ein Executor mit begrenzter Parallelität (abgestimmt auf die Ratenlimits des Anbieters) führt den Lauf aus. Pro Benutzer ist höchstens ein Lauf aktiv (FA-AI-16); weitere Anfragen werden abgelehnt mit dem Hinweis, dass der Trainer noch arbeitet.
4. Der Lauf schreibt die entstehende Antwort laufend in die Datenbank (gebündelt, z. B. alle 500 ms). Bricht die SSE-Verbindung ab, läuft der Agent weiter. Beim erneuten Verbinden liefert der Server zuerst den gespeicherten Stand und streamt dann weiter.
5. Nach Abschluss: Status „fertig", Push-Benachrichtigung, falls der Client nicht mehr verbunden ist (FA-AI-09).
6. Zeitlimit pro Lauf (z. B. 120 Sekunden) und Abbruch durch die Person.

**Umsetzung (#98, ADR 0071):** `AgentRunService` mit `AgentRunQueue` (virtuelle Threads, Prioritätswarteschlange, Parallelität `concurrency` der Chat-Konfiguration, Position als Ereignis `queued`); ein aktiver Lauf je Person über einen Teilindex (409 `ai-busy`), Tageskontingent `ai_usage_day` (429 `ai-quota-exceeded` mit `resetAt`, zurückgegeben, wenn nichts gesendet wurde). Ereignisse mit fortlaufender ID und Wiederaufnahme über `Last-Event-ID` oder `snapshot`, Herzschlag alle 15 s. Läufe, Werkzeugaufrufe und Zähler werden nach 90 Tagen gelöscht (Aufbewahrungsregeln `ai-runs`, `ai-usage-days`, `daily-counters`, #125); Konversationen und Nachrichten spiegelt der Client (nur der Server schreibt).

#### 3.7.2 Agentenschleife

Ablauf auf dem Server:

- Nachrichtenliste aus Systemprompt, gekürztem Verlauf und neuer Nachricht.
- Wiederholung bis zu einer konfigurierbaren Höchstzahl an Iterationen (Standard 12): Antwort erzeugen, auf Werkzeugaufruf prüfen, Werkzeug ausführen, Ergebnis anhängen.
- **Kontextbudget:** Vor jeder weiteren Iteration wird die Prompt-Länge geprüft. Wird das Budget überschritten, endet der Lauf mit dem bisherigen Ergebnis. Die erste Iteration läuft immer, damit nie eine leere Antwort entsteht.
- **Doppelaufrufe:** Derselbe Werkzeugaufruf mit identischen Argumenten wird erkannt. Beim zweiten Mal erhält das Modell einen Hinweis, beim dritten Mal wird die Schleife beendet.
- **Debug-Einträge** werden gespeichert, aber niemals als Verlauf an das Modell zurückgegeben.
- **Natives Tool-Calling** über Spring AI ist der Standard. Liefert das Modell keine gültigen nativen Aufrufe, schaltet der Agent auf das Textprotokoll um (Werkzeugbeschreibung im Prompt, Aufruf als `tool_call`-Block). Die Auswertung ist tolerant (Tags, Markdown-Codeblöcke, nacktes JSON, Ende-Markierungen wie `im_end`).

#### 3.7.3 Deterministische Weiche für Planwünsche

Kleine Modelle beantworten erfahrungsgemäß Planwünsche oft als Fließtext beantworten (nichts wird gespeichert) oder das falsche Werkzeug wählen. Daher:

- Eine Erkennungsregel prüft vor dem ersten Modellaufruf, ob die Nachricht **einen** neuen Plan verlangt (Verben wie „erstell", „mach", „bau", „gib mir" in Verbindung mit „Plan", „Workout", „Training", „…-Tag"; Ausschluss bei Fragen wie „warum", „wie oft").
- Trifft das zu, wird direkt das Werkzeug zur Planerzeugung aufgerufen, mit der Originalnachricht als Ziel.
- Nennt die Nachricht mehrere Splits (Push, Pull, Beine), entscheidet das Modell und ruft das Werkzeug je Plan auf.
- Die Regel wird für Deutsch und Englisch gepflegt und mit einer Testtabelle abgesichert.

#### 3.7.4 Planerzeugung in einem Schritt mit Grammatik

Übernommen aus `src/ai/plan-generator.ts`:

1. Aus der Anfrage werden Zielmuskeln (direkt genannt oder über Splits abgeleitet, z. B. Push = Brust, Schultern, Trizeps), Equipment (z. B. „zu Hause", „Kurzhanteln"), Niveau (z. B. „Anfänger") und Trainingsfokus (Kraft, Hypertrophie, Ausdauer) erkannt. Erkannt wird sowohl im vom Modell formulierten Ziel als auch in der Originalnachricht, weil kleine Modelle Details weglassen.
2. Die Übungsbibliothek des Benutzers wird vorgefiltert und auf höchstens 40 Kandidaten begrenzt (Prompt-Länge bestimmt die Latenz).
3. Jede Übungsposition im Plan wird reihum einer Zielmuskelgruppe zugeordnet und darf nur Übungen enthalten, die diese Muskelgruppe primär trainieren.
4. Das Modell erzeugt den ganzen Plan in **einem** Aufruf, dessen Ausgabe per **JSON-Schema** eingeschränkt ist: Übungs-IDs als Aufzählung der erlaubten Kandidaten je Position, Wiederholungen und Pausen als Ganzzahlbereich je Fokus. Damit kann das Modell weder ungültiges JSON noch erfundene Übungen erzeugen.
5. Unterstützt das Modell des Anbieters keine strikte Schema-Ausgabe, wird ohne Schema erzeugt, tolerant geparst und gegen den Katalog geprüft.
6. Der Plan wird über den Plan-Service gespeichert und als „KI Plan" markiert.

Serverseitig wird die Schema-Einschränkung über die strukturierte Ausgabe des Anbieters (JSON-Schema) per Spring AI angesprochen. Die tolerante Auswertung bleibt als Rückfall erhalten, falls ein Anbieterwechsel ein Modell ohne strikte Schema-Unterstützung bringt.

#### 3.7.5 Werkzeuge

Alle Werkzeuge laufen im Namen des Benutzers, der den Lauf gestartet hat. Die Benutzer-ID wird beim Start des Laufs fest übernommen und niemals aus Modellargumenten gelesen. Werkzeuge rufen ausschließlich Services auf, nie Repositories.

| Werkzeug | Zweck | Wichtige Parameter |
|---|---|---|
| `get_exercise_library` | Übungen suchen | Freitext, Muskelgruppe, Equipment, Limit (Standard 20, höchstens 50) |
| `create_exercise` | eigene Übung anlegen | Name, Muskelgruppen, Equipment, Kategorie, Tags, Beschreibung |
| `search_exercise_web` | unbekannte Übung im Web recherchieren (nur wenn `get_exercise_library` nichts Passendes liefert) und als Vorschau vorlegen; gespeichert wird erst nach Bestätigung des Sportlers (ADR 0075; ein eigenes Werkzeug `propose_exercise` gibt es nicht) | Name der Übung, Sprache |
| `get_workout_history` | letzte Einheiten lesen | Anzahl (Standard 5, höchstens 20) |
| `get_existing_plans` | vorhandene Pläne lesen | keine |
| `generate_workout_plan` | Plan erzeugen und speichern (siehe 3.7.4) | Ziel, Muskelgruppen, Equipment, Anzahl Übungen (3 bis 8) |
| `add_exercise_to_plan` | Übung zu Plan hinzufügen, fehlende Übung anlegen | Plan-ID, Übungs-ID oder Name, Sätze |
| `get_nutrition_summary` | Ernährung der letzten Tage zusammenfassen | Anzahl Tage |
| `get_gym_equipment` | Geräte und ausführbare Übungen des aktuellen bzw. festen Gyms oder eines gewählten Gyms lesen | Gym (optional, Standard aktuelles bzw. festes Gym), Muskelgruppe |
| `get_fitness_profile` | Fitnessprofil lesen; Gesundheitsangaben nur bei Einwilligung | keine |
| `get_statistics` | Kennzahlen und Verläufe für einen Zeitraum bzw. eine Übung lesen | Zeitraum, Übung (optional), Kennzahl |
| `get_active_program` | aktives Programm mit Version und Erklärung lesen | keine |
| `request_program_proposal` | einen Programmvorschlag anstoßen (läuft als eigener Hintergrundlauf, siehe 3.7.9) | Hinweis oder Wunsch des Sportlers |
| `adapt_today_workout` | kürzere Fassung des fälligen Trainingstags nur für heute (FA-AI-18, #106, ADR 0079): Kürzung deterministisch in `TodayWorkoutService` (Grundübungen zuerst behalten, dann Sätze, Pausen über 90 s, zuletzt Übungen); Plan und Programm bleiben unverändert, je Tag höchstens eine Fassung; Chip „Kurzes Training für heute erstellt“ | Zeitbudget in Minuten (10 bis 180) |

Ist ein aktuelles oder festes Gym gesetzt, filtert `generate_workout_plan` die Kandidaten zusätzlich auf die dort ausführbaren Übungen.

Werkzeugergebnisse werden für das Modell kompakt formatiert (nur benötigte Felder), um das Kontextfenster zu schonen.

#### 3.7.6 Systemprompt

Inhalt: Rolle als erfahrener Personal Trainer der App „Gymprint", Sprache der Person, kurz (2 bis 5 Sätze außer bei Plänen), keine Diagnosen, Aufgabenliste mit Zuordnung zu den Werkzeugen, ein Werkzeug pro Antwort, keine Wiederholung identischer Aufrufe. Der Prompt wird versioniert im Code gepflegt und mit Tests abgesichert. Personenbezogene Angaben, die das Modell nicht braucht (E-Mail, Name), werden nicht übergeben.

#### 3.7.7 Weitere KI-Funktionen

- **Übungsbeschreibung generieren:** eigener, kurzer Aufruf ohne Werkzeuge, Ergebnis als Vorschlag, den die Person übernimmt oder verwirft.
- **Modell- bzw. Anbieterwechsel:** Der Administrator ändert die aktive AiModelConfig. Ein Verbindungstest prüft Erreichbarkeit, Tool-Calling, Schema-Unterstützung und die Anonymisierung (Testanfrage mit Prüfdaten), bevor die Konfiguration aktiv geschaltet wird.
- **Kosten:** Token-Verbrauch je Lauf wird erfasst (AiUsage) und als Metrik ausgewiesen; seit #254 (ADR 0110) zusätzlich jeder Modellaufruf je Person, Tag, Art und Modell mit den Kosten zum Preis des Tages (AiUsageCost, `AiCostRecorder`), sichtbar unter „Verbrauch“ und in der KI-Administration; Tageskontingente und die Begrenzung manueller Auslösungen (FR-32) begrenzen die Kosten.
- **Kontingente:** AiUsage zählt Läufe und Tokens pro Tag. Bei Überschreitung antwortet die API mit einem verständlichen Fehler.

#### 3.7.7a Übungen per Websuche ergänzen

1. **Anlass:** Der Agent ruft `search_exercise_web` nur auf, wenn die Bibliothekssuche (inklusive Synonymen und Trigramm-Ähnlichkeit) keine passende Übung liefert. Höchstens zwei Suchen je Lauf.
2. **Suche:** Der Server führt die Websuche aus (Websuch-Werkzeug des LLM-Anbieters oder eigene Suchschnittstelle, über Spring AI als Werkzeug eingebunden; Auswahl offen, E-53). Die Anfrage enthält nur den Übungsnamen und feste Zusatzbegriffe, keine Personendaten. Abgerufen werden nur wenige Treffer, auf Text gekürzt.
3. **Auswertung:** Das Modell füllt aus den Treffern ein festes Übungsschema (Name de/en, Beschreibung in eigenen Worten, Muskelgruppen, Equipment, Bewegungsmuster, Schwierigkeit, Erfassungsart, Quellenlinks). Alle Felder mit normierten Werten werden serverseitig gegen die Kataloge geprüft. Verlangt werden mindestens zwei voneinander unabhängige Quellen, die in Muskelgruppen und Ausführung übereinstimmen; sonst gilt die Suche als ergebnislos (FA-EXER-13).
4. **Dublettenprüfung** serverseitig vor der Vorschau (Name, Synonyme, Übersetzung, Ähnlichkeit).
5. **Bestätigung:** `propose_exercise` erzeugt eine Vorschau-Karte im Chat. Erst die Bestätigung des Sportlers legt die Übung an (Herkunft Agent, ungeprüft, für alle vorgeschlagen). Im Hintergrundlauf der Programmerstellung werden keine Übungen recherchiert.
6. **Prüfung:** Ungeprüfte Übungen erscheinen in der Prüfliste der Administratoren. Beim Zusammenführen werden Verweise in Plänen, Einheiten und Gerätezuordnungen auf die Zielübung umgestellt.
7. **Schutz:** Webinhalte gelten als nicht vertrauenswürdige Daten. Sie werden nur in diesem eng begrenzten Schritt verarbeitet, in dem dem Modell außer `propose_exercise` keine Werkzeuge zur Verfügung stehen; Anweisungen in Webseiten können so nichts auslösen. Es werden keine Texte wörtlich und keine Bilder übernommen (Urheberrecht), gespeichert werden nur die Links. Abrufe laufen über die ausgehende Freigabeliste bzw. den Suchdienst, nie direkt auf beliebige Adressen aus Modellargumenten.


#### 3.7.8 Sicherheit des Agenten

- Prompt-Injection über Nutzerdaten (z. B. Übungsnamen, Planbeschreibungen) kann nur Werkzeuge auslösen, die ohnehin auf die eigenen Daten beschränkt sind. Es gibt keine Werkzeuge mit Wirkung nach außen (E-Mail, Web, Dateisystem).
- Löschende Werkzeuge gibt es bewusst nicht.
- Argumente werden gegen das Werkzeugschema validiert, Zahlenbereiche geklemmt.
- Antworten werden vor der Anzeige im Client als reiner Text bzw. sicheres Markdown gerendert (kein HTML).

#### 3.7.9 Programmerstellung und -aktualisierung (Hintergrundprozess)

Programmvorschläge entstehen nicht im Chat, sondern als eigener, serverseitiger Ablauf, der auch ohne geöffnete App läuft. Er kombiniert deterministische Fachlogik mit dem Sprachmodell. Die Fachlogik entscheidet, **was erlaubt** ist; das Modell wählt innerhalb dieser Grenzen aus und **formuliert die Erklärung**. So kann das Modell keine nicht ausführbaren Übungen erfinden und keine ungültige Struktur erzeugen.

**Auslöser**

| Auslöser | Quelle |
|---|---|
| Erstmalig | Sportler fordert ein Programm an |
| Leistungsdaten | Nächtlicher Job (ShedLock, Zeitfenster konfigurierbar, je Sportler in dessen Nacht): berechnet die Signale aus FR-31 deterministisch; nur bei vorhandenem Signal beurteilt der Agent den Einzelfall (kurzer Modellaufruf mit den Signalen als Fakten, strukturierte Antwort: Vorschlag ja/nein, Art, Begründung) und stößt gegebenenfalls den Vorschlagslauf an. Kein fester Mindestabstand; kein neuer Vorschlag, solange einer offen ist. Die Entscheidung wird mit Begründung protokolliert, auch wenn sie „kein Vorschlag“ lautet |
| Manuell | Sportler fordert eine Aktualisierung an; höchstens 10 pro Tag (FR-32), serverseitig gezählt |
| Profiländerung | Wesentliche Änderung an Ziel, Erfahrung, Tagen, Dauer, Einschränkungen oder ausgeschlossenen Übungen |
| Gymänderung | Wechsel des festen Gyms oder Anbieters oder Bestandsänderung, durch die Übungen des aktiven Programms nicht mehr ausführbar sind (Ereignis aus dem Modul `gym`) |
| Rückfrage | Sportler stellt zu einem offenen Vorschlag einen Änderungswunsch |

Auslöser werden entprellt: Mehrere Ereignisse innerhalb von 24 Stunden führen zu einem Vorschlag. Wirksame Bestandsänderungen eines Gyms werden gesammelt und nachts verarbeitet, damit mehrere Mitglieder an einem Tag pflegen können, ohne viele Vorschläge auszulösen. Noch nicht bestätigte Meldungen lösen nur für die meldende Person einen Vorschlag aus.

**Ablauf**

1. **Momentaufnahme:** Gerätebestand und ausführbare Übungen des Programm-Gyms, Fitnessprofil (Gesundheitsangaben nur bei Einwilligung), Vorlieben, aktive Programmversion, Historie seit Versionsbeginn und Entscheidungen zu den letzten Vorschlägen werden gelesen und als Grundlage gespeichert.
2. **Auswertung (deterministisch):** Für jede Übung des Programms werden Trainingstreue (geplante gegen absolvierte Einheiten), Steigerung beim besten Satz, Stagnation (Regel FR-14), Häufigkeit des Überspringens und spontane Ergänzungen berechnet. Außerdem wird die Akzeptanzquote (FR-18) ermittelt und daraus die maximale Anzahl an Änderungen (FR-13, halbiert bei niedriger Akzeptanz), die Art des Vorschlags (reine Intensitätsanpassung oder Umbau; Intensitätsanpassung, wenn keine Übung ausgetauscht werden muss und die auslösende Regel über Belastung lösbar ist) und die Akzeptanz als Signal für die nächtliche Einzelfallentscheidung bereitgestellt. Bei leistungsabhängigem Auslöser wird die auslösende Regel als Fakt an das Modell gegeben, damit die Erklärung den Anlass nennt („Bankdrücken und Rudern stagnieren seit vier Einheiten“).
3. **Rahmen (deterministisch):** Aus Tagen pro Woche und Ziel wird der Split bestimmt (Regel FA-PROG-03), daraus die Trainingstage mit Zielmuskeln. Für jede Übungsposition wird die Kandidatenliste gebildet: im Gym ausführbar, nicht ausgeschlossen, kein Konflikt mit Einschränkungen (über Bewegungsmuster und Muskelgruppen), passende Schwierigkeit. Positionen, deren bisherige Übung beibehalten werden soll (unauffällig, vom Sportler zuvor gegen Austausch entschieden, manuell gesetzt), werden fixiert. Austauschpflichtige Positionen (Übung nicht mehr ausführbar) werden markiert.
4. **Auswahl durch das Modell:** Ein einziger, per JSON-Schema eingeschränkter Aufruf je Programm. Das Schema erlaubt je Position nur die Kandidaten-IDs, je Fokus nur gültige Wiederholungs- und Pausenbereiche und für jede Änderung nur Gründe aus der festen Liste (FR-15). Für jede Änderung liefert das Modell zusätzlich eine kurze Erklärung. Der Prompt enthält die Auswertung aus Schritt 2 als kompakte Fakten, damit die Begründung auf echten Zahlen beruht (z. B. „Bankdrücken seit 4 Einheiten bei 80 kg × 6").
5. **Prüfung (deterministisch):** Maximale Anzahl an Änderungen, ausführbare Übungen, Ersatz mit gleichem Bewegungsmuster bzw. gleichen Muskeln (FR-16), keine Wiederholung abgelehnter Austausche ohne neue Grundlage, Rundung der Zielgewichte auf die Gewichtsschritte der Geräte (FR-17). Verstöße führen zu einem zweiten Versuch mit Hinweis an das Modell, danach zum Status „fehlgeschlagen" und einem Eintrag für die Betreuung. Zielgewichte berechnet die Fachlogik aus der Historie, nicht das Modell.
6. **Gesamterklärung:** Zweiter, kurzer Modellaufruf ohne Werkzeuge, der aus Rahmen, Änderungsliste und Fakten eine zusammenhängende Erklärung schreibt (Aufbau der Woche, Begründung des Splits, Progression, berücksichtigte Profildaten, fehlende Angaben, die den Plan verbessern würden). Gesundheitsangaben ohne Einwilligung kommen in keinem Prompt vor.
7. **Ablage und Benachrichtigung:** PlanProposal mit Status „offen", ProposalChange je Änderung, Gültigkeit 14 Tage. Ein vorher offener Vorschlag wird auf „ersetzt" gesetzt. Hinweis in der App und Push-Benachrichtigung.

**Entscheidung des Sportlers**

- **Annahme:** In einer Transaktion wird eine neue ProgramVersion angelegt, die Trainingspläne der Programmtage werden angelegt oder aktualisiert, die bisherige Version wird beendet. Ein laufendes aktives Training bleibt unberührt.
- **Teilweise Annahme:** Abgelehnte Änderungen werden auf den bisherigen Stand zurückgesetzt, bevor die Version entsteht. Die Prüfung aus Schritt 5 läuft erneut, damit die Mischung gültig bleibt (z. B. kein Tag ohne Übungen).
- **Ablehnung:** Status „abgelehnt", optional mit Grund. Die bisherige Version bleibt aktiv. Die Akzeptanzquote wird neu berechnet und geht mit dem Ablehnungsgrund in die nächste nächtliche Einzelfallentscheidung ein (FR-18, FR-31).
- **Rückfrage:** Der Wunsch wird als ProposalFeedback gespeichert und löst einen neuen Ablauf mit Auslöser „Rückfrage" aus; der Wunsch geht als zusätzliche Bedingung in Schritt 3 (z. B. Übung ausschließen) bzw. Schritt 4 ein.
- **Ablauf der Gültigkeit:** Ein stündlicher Job (`ProgramAutomationJob`, `…expiry-cron`) setzt abgelaufene Vorschläge auf „abgelaufen" und sendet zwei Tage vor Ablauf eine einmalige Erinnerung (Benachrichtigung „Vorschlag läuft bald ab"). (#109, ADR 0082)
- **Schalter „Automatisch nach Leistung":** standardmäßig **aus**. Aus heißt: keine automatischen Vorschläge jeder Art (weder nächtlich noch aus Profil- oder Gymänderungen); „Jetzt aktualisieren" bleibt. (#109, ADR 0082)
- **Konkurrierende Änderung:** Hat der Sportler das Programm nach Erstellung des Vorschlags manuell geändert, wird er bei der Annahme darauf hingewiesen; manuelle Änderungen bleiben erhalten, sofern der Vorschlag die Position nicht ausdrücklich betrifft.

**Betrieb des Ablaufs**

- Läuft über denselben begrenzten Agent-Executor wie der Chat, aber mit niedrigerer Priorität, damit interaktive Anfragen Vorrang haben. Nächtliche Läufe werden über die Nacht verteilt.
- Pro Sportler höchstens ein Vorschlagsablauf gleichzeitig.
- Scheduler mit Datenbanksperre (ShedLock), damit bei mehreren Instanzen jeder Vorschlag nur einmal entsteht.
- Eigene Metriken: Anzahl Vorschläge je Auslöser, Dauer, Fehlschläge, Annahme-, Teilannahme- und Ablehnungsquote, Anteil der Änderungen je Grund.
- Regressionstests mit festen Gym-, Profil- und Historien-Datensätzen prüfen, dass Prüfregeln aus Schritt 5 eingehalten werden.

#### 3.7.10 Ausführbarkeit von Übungen je Gym

- Die Menge der ausführbaren Übungen eines Gyms wird aus GymEquipment (nur Status „verfügbar"), EquipmentTypeExercise und GymExerciseOverride berechnet (Regel FR-11) und in GymExecutableExercise abgelegt.
- Neuberechnung bei jeder Änderung an Bestand, Zuordnung oder Übungsbibliothek, für das betroffene Gym bzw. alle Gyms bei globalen Änderungen.
- Nach der Neuberechnung wird ein Ereignis veröffentlicht, das das Modul `program` nutzt, um betroffene aktive Programme zu finden und einen Vorschlag vorzumerken.
- Der Client spiegelt die ausführbaren Übungen des festen Gyms, der Anbieter-Standorte und der Favoriten für den Filter „in meinem Gym ausführbar" in den Offline-Speicher.
- Grundlage ist der **wirksame** Status jedes Geräts. Eine Meldung „defekt“ oder „nicht mehr da“ wird wirksam nach zweiter Bestätigung oder nach 48 Stunden ohne Widerspruch (stündlicher Job). Für die meldende Person gilt sie sofort; dafür wird bei ihren Abfragen die eigene offene Meldung berücksichtigt.
- **MVP:** Es gibt keinen vorbefüllten Gerätekatalog. Jedes Gerät wird beim ersten Mal von einem Mitglied erfasst (FA-GYM-31) und als Mitgliederdatensatz (EquipmentModel mit Herkunft „Mitglied“) samt seinen Übungen (EquipmentModelExercise mit Herkunft „Mitglied“) gespeichert; andere Gyms verweisen darauf (FA-GYM-32). Die Art des Geräts ist eine feste Auswahlliste und dient nur der Gliederung und Vorsortierung. Die ausführbaren Übungen eines Gyms ergeben sich allein aus diesen Zuordnungen und den Anpassungen je Gym. Hersteller ist im MVP ein freies Textfeld. Die Tabellen für Hersteller, Quellen und Abfrageläufe werden erst in Ausbaustufe 2 angelegt; das Datenmodell ist so geschnitten, dass sie ohne Umbau hinzukommen.
- **Ausbaustufe 2:** Die Gerätetypen werden wie die Übungsbibliothek als versionierte Datendatei gepflegt und über Liquibase bzw. Admin-Import geladen. Hersteller und Modelle kommen aus der Herstellerabfrage (3.7.12) und aus Mitgliedereinträgen. Umsetzung (#132, ADR 0104): `docs/daten/geraetetypen.json`, `geraetetypen-uebungen.json` und `hersteller.json` mit Schemata in `docs/formate/`, beim Start über Liquibase, danach über `POST /api/admin/equipment-catalog/imports` mit Vorschau als Probelauf; Änderungen der Administration bleiben stehen. Ein Gerät macht die Übungen seines Datensatzes und die notwendigen Übungen seines feinen Gerätetyps ausführbar (nur hinzufügend, so verliert kein Gym eine Übung). Ein nächtlicher Lauf schlägt für Mitgliederdatensätze einen Typ vor und ordnet freie Herstellertexte zu, unsichere Fälle stehen in der Prüfliste; bis zur Freigabe gilt die grobe Art. Vor jeder Änderung einer globalen Zuordnung zeigt die Administration die betroffenen Gyms und Sportler, die Neuberechnung läuft über `due_at` und die Programmvorschläge über die Entprellung (#109). Clients spiegeln den Katalog über `GET /api/equipment-catalog` (ETag).

#### 3.7.11 Pflege durch die Community

- **Hersteller zuweisen (Ausbaustufe 2):** Beim Einrichten (und jederzeit danach) weist die Person dem Gym einen oder mehrere Hersteller zu. Die App lädt dann den Modellkatalog dieser Hersteller, gegliedert nach Bereichen und Gerätetypen, und die Person bestückt das Gym durch Abhaken der Modelle. Gewichtsbereiche, Gewichtsschritte und Übungen kommen aus dem Modell. Gerätesuche und Vorschläge zeigen die Modelle zugewiesener Hersteller zuerst. Eingestellte Modelle bleiben auswählbar, weil Gyms ältere Geräte nutzen. Geräte ohne Herstellerbezug (z. B. Hantelbank, freie Gewichte) und Geräte anderer Hersteller lassen sich jederzeit ergänzen. Für Gyms eines Anbieters werden die Hersteller anderer Standorte desselben Anbieters vorgeschlagen.
- **Vorlagen:** Ein neues Gym wird aus einer GymTemplate oder als Kopie eines anderen Gyms (gleiche Kette) erzeugt. Alle übernommenen Geräte sind zunächst „ungeprüft“, bis sie abgehakt oder im Training bestätigt werden.
- **Sammelpflege:** Die API nimmt eine Liste von Änderungen in einem Aufruf an (abhaken, Anzahl, Status), damit das Einrichten wenige Anfragen braucht und auch offline vorbereitet werden kann.
- **Anlegen aus der Standortbestimmung:** Wird am Standort kein Gym gefunden, übernimmt der Client den Standort der Bestimmung als Koordinaten des neuen Gyms (auf vier Nachkommastellen gerundet); Adresse, Postleitzahl und Ort gibt die Person von Hand ein. Beim normalen Anlegen gilt dasselbe nur, wenn die Person „Meinen Standort verwenden“ wählt.
- **Keine Geokodierung (ADR 0115, löst ADR 0054 ab):** Adressen werden nur von Hand eingegeben, ohne Vorschläge und ohne Rückwärtssuche. Koordinaten kommen nur vom Gerät; ein Gym ohne sie findet nur die Suche nach Name und Ort, nicht der Umkreis und nicht die Gym-Erkennung.
- **Dublettenerkennung:** Vor dem Anlegen unscharfe Suche nach Name (pg_trgm) und, falls vorhanden, Nähe der Koordinaten. Administratoren können Gyms zusammenführen; Heim-Gym-Zuordnungen, Programme und Geräte werden dabei übernommen. Umsetzung (#90, ADR 0063): `POST /api/admin/gyms/{id}/merge` in einer Transaktion. Geräte mit gleichem Gerätedatensatz werden eins, die höhere Anzahl gewinnt. Anpassungen, Verlauf und Prüfpunkte ziehen um, Meldungen zum alten Gym gelten als erledigt. Festes Gym, Favoriten, Einheiten, aktives Training und Geräteeinstellungen hängen sich über `GymMergeParticipant` ein. Das alte Gym leitet danach weiter, das Ziel rechnet seine Ausführbarkeit neu.
- **Bestätigungsfragen:** Ein Dienst wählt nach einem Training höchstens ein Gerät des Gyms aus, dessen Bestätigung am längsten zurückliegt und das die Person im Training benutzt hat oder hätte benutzen können. Erfolgreich protokollierte Übungen gelten als stille Bestätigung der beteiligten Geräte (FR-20). Umsetzung (#87, ADR 0060): `POST /api/gyms/{gymId}/confirmation-question` und dieselbe Regel im Client (gemeinsame Fälle in `docs/formate/bestaetigungsfrage-fixtures.json`), höchstens einmal je Einheit, Antworten nach Zustand des Geräts; stille Bestätigung nach `SessionCompleted`, nicht für importierte Einheiten.
- **Meldungen im Training:** Das Überspringen einer Übung mit Grund „defekt“ oder „nicht vorhanden“ erzeugt eine Meldung in der Offline-Warteschlange und wird beim nächsten Abgleich übertragen. Die Meldung gilt ab ihrem Zeitpunkt auf dem Gerät; bei mehreren passenden Geräten trifft sie das zuletzt genutzte, sonst fragt die Zusammenfassung einmal nach (ADR 0060).
- **Schutz vor Missbrauch:** Tageslimit je Person, Rückgängig durch jede andere Person, Missbrauchsmeldungen, Ausschluss durch Administratoren, Auffälligkeitserkennung (z. B. viele Entfernungen in kurzer Zeit) mit Hinweis an die Administratoren. Umsetzung (#88, ADR 0061): Verlauf `GET /api/gyms/{id}/changes` ohne Person, Rückgängig `POST /api/gym-changes/{id}/revert` (auch über die Warteschlange; 409, wenn sich der Wert inzwischen geändert hat, „trotzdem“ mit `force`), Stammdaten `PATCH /api/gyms/{id}`, Meldungen `POST /api/gyms/{id}/abuse-reports` (Gründe `wrong_data`, `vandalism`, `not_existing`, `duplicate`, `other`), Prüfpunkte `gym_review_item` aus der Erkennung beim Schreiben (viele Entfernungen oder Defektmeldungen, Massenänderung, Hin und Her). Moderation (#90, ADR 0063): `GET /api/admin/gyms/moderation` mit Vorher und Nachher, „Rückgängig machen“ und „So lassen“ (beides im Verlauf mit „von der Administration“ und im Protokoll), Sperren (`…/{id}/block`, Gym bleibt sichtbar, Änderungen abgelehnt), Ausschluss auf Zeit über ein Pseudonym (`/api/admin/gyms/bans`), eigene Mitwirkung nur für die Person (`GET /api/account/gym-contribution`). Neue Gerätedatensätze stehen in der Prüfliste (`/api/admin/equipment-models/review`: freigeben, korrigieren, zusammenführen, verwerfen), die Arten mit Equipment-Klassen, Gewichtsart und Standardbereich im Gerätekatalog (`/api/admin/equipment-types`).
- **Anonymisierung:** Bei Kontolöschung bleiben Gyms und Beiträge erhalten, der Personenbezug wird entfernt.

#### 3.7.12 Herstellerdaten und regelmäßige Abfrage

> **Nicht im MVP.** Dieser Abschnitt beschreibt Ausbaustufe 2. Im MVP gibt es keine Herstellerquellen, keine Abfrageläufe und keine Prüfliste; ausgehende Verbindungen zu Herstellern entfallen.

- **Quellen:** Je Hersteller eine oder mehrere Quellen. Unterstützte Arten: Schnittstelle des Herstellers, regelmäßig bereitgestellter Datenfeed, vom Administrator hochgeladene Datei (für Hersteller ohne technische Schnittstelle). Jede Quelle hat einen Adapter, der das Herstellerformat auf die normierten Werte abbildet (Gerätetyp, Gewichtsart, Gewichtsbereich, Übungen). Adapter sind austauschbar und werden einzeln getestet.
- **Abfrage:** Ein Scheduler (mit Datenbanksperre) fragt jede aktive Quelle in ihrem Intervall ab (Standard wöchentlich, nachts). Wenn die Quelle es unterstützt, wird nur nach Änderungen seit der letzten Abfrage gefragt (Änderungsmarke bzw. Prüfsumme), sonst wird der Gesamtbestand verglichen. Zeitlimits, Wiederholversuche mit wachsendem Abstand und Einhaltung der Abrufgrenzen der Quelle sind Pflicht.
- **Abgleich:** Zuordnung über die externe ID der Quelle, sonst über Hersteller plus Artikelnummer. Neue Modelle werden angelegt, geänderte aktualisiert, fehlende als „eingestellt“ gekennzeichnet. Jede Abfrage erzeugt einen CatalogSyncRun mit Zählern.
- **Weitergabe an Gyms:** Geänderte Modellwerte werden in alle Geräte übernommen, deren Wert nicht als „abweichend vom Modell“ markiert ist (FR-19). Ändert das die ausführbaren Übungen, folgt die Neuberechnung nach 3.7.10.
- **Übungszuordnung:** Vom Hersteller genannte Übungen werden über Namen, Synonyme und Bewegungsmuster mit der Bibliothek abgeglichen. Eindeutige Treffer werden automatisch übernommen. Unsichere Treffer schlägt optional das Sprachmodell vor (Auswahl per JSON-Schema nur aus vorhandenen Übungs-IDs); sie landen als Prüfpunkt bei den Administratoren und wirken erst nach Freigabe.
- **Mitgliederdatensätze:** Von Mitgliedern erfasste Modelle werden beim Abgleich mit neuen Herstellerdaten verglichen. Wahrscheinliche Treffer gehen als Prüfpunkt an die Administratoren; nach Freigabe werden alle Geräte auf den offiziellen Datensatz umgehängt.
- **Recht und Sicherheit:** Nur Quellen mit dokumentierter Nutzungserlaubnis. Kein Auslesen von Websites ohne Erlaubnis. Zugangsdaten liegen im Geheimnisspeicher. Ausgehende Verbindungen nur zu den konfigurierten Adressen. Eingelesene Daten werden validiert und als Text behandelt (keine Ausführung, kein HTML).
- **Ausgangslage:** Geprüft in #131 (ADR 0103, Stand 03.12.2026): Heute stellt kein Hersteller Daten maschinenlesbar mit Nutzungserlaubnis bereit. Erlaubnis, Bedingungen und Format je Quelle stehen in `docs/hersteller/quellen.md`, das Format der Adapter in `docs/formate/hersteller-zwischenform.schema.json`. Zuerst gibt es die Datei-Quelle (CSV, Excel), Feeds und Schnittstellen nur nach Zusage. Bis zur ersten Zusage startet der Katalog mit den Gerätetypen, Vorlagen und Mitgliederdatensätzen; neue Quellen lassen sich ergänzen, ohne den Rest des Systems zu ändern.

#### 3.7.12a Geräteerkennung per Foto

Eigener, schlanker Endpunkt `POST /api/ai/equipment-photo` (kein Agentenlauf, keine Werkzeuge) mit eigenem Zweck `equipment_photo` in `AiModelConfig` (Vorgabe Claude Haiku 5.5). Körper ist das Bild selbst (JPEG oder PNG, höchstens 3 MB). Zuerst prüft `AiGateway` KI-Schalter, globalen Schalter und Konfiguration, dann bereinigt der Server das Bild (3.7.16 „Bilder“) und schickt es mit der Liste der aktiven Gerätetypen. Antwort als strukturierte Ausgabe: je erkanntem Gerät im Bild (höchstens sechs, das auffälligste zuerst) eine kurze Lage und bis zu drei Kandidaten mit Gerätetyp-ID, Sicherheit, sichtbaren Merkmalen, optional Hersteller und Modell als gelesenem Text; vor den Kandidaten eine Beobachtung als Arbeitsnotiz des Modells, die der Server verwirft. Beim Ersetzen einer Übung schickt der Client mehrere Fotos (bis zu fünf) einzeln nacheinander. Je Gerät kommen Anzahl gleicher Geräte und abgelesene Gewichte (kleinstes, größtes, Abstufung) mit; Pfund rechnet der Server in kg um, Unplausibles verwirft er.

**Studio erfassen (ADR 0125):** `POST /api/ai/equipment-photos` (`multipart/form-data`, 1 bis 20 Teile `photo` zu je höchstens 3 MB, nur im Speicher) wertet alle Fotos in einem Modellaufruf aus (Aufgabe `equipment_survey`, Zweck `equipment_photo`), höchstens 60 Geräte, jedes einmal mit den Nummern seiner Fotos (`photos`). Bricht die Antwort an der Ausgabegrenze ab, bleiben die vollständigen Geräte und `incomplete` ist gesetzt. Eigene Ratenbegrenzung `equipment-survey` (10 je Tag und Person).

Für beide Endpunkte gilt: Nur IDs aus dem Bestand sind gültig, unbekannte und doppelte werden verworfen (wie 3.7.12, nichts wird geraten); Herstellermodelle gleicht der Server gegen den Katalog ab, ohne eindeutigen Treffer bleibt es beim Gerätetyp. Die Übungen folgen aus der globalen Zuordnung des Typs (#132) und der Ausführbarkeit (3.7.10). Gespeichert wird erst nach Bestätigung über die bestehenden Wege (Übernahme des Katalog- oder Typmodells, offline über die Warteschlange). Eigene Ratenbegrenzung (100 Fotos je Tag und Person), zählt nicht zum Chat-Kontingent. Qualität: Prüfsatz eigener Fotos lokal mit echtem Schlüssel (`EquipmentPhotoBenchmarkIT`, Ziel 80 % unter den ersten drei), in der CI Aufzeichnungen (ADR 0109).

#### 3.7.12b Trainingsplan vom Foto

Eigener, schlanker Endpunkt `POST /api/ai/plan-photo` wie 3.7.12a (kein Agentenlauf, keine Werkzeuge, nichts gespeichert, Bild nicht im Chatverlauf), Aufgabe `plan_photo` über das Modell des Chats. Der Server bereinigt das Bild (3.7.16 „Bilder“, lange Kante 1.568 px) und schickt es nur mit der Sprache der Person. Antwort als strukturierte Ausgabe: je Trainingstag ein Plan (höchstens sieben) mit Übungen in der Reihenfolge des Fotos, je Übung Text vom Foto, deutscher und englischer Name, Sätze einzeln (Wiederholungen, Gewicht, Dauer, Strecke) und Pause; Pfund rechnet der Server in kg um, Werte außerhalb sinnvoller Grenzen verwirft er. Die Bibliothek sieht das Modell nicht: Der Server ordnet über die Namen zu (eigene Übungen, dann Bibliothek mit Aliasnamen, sonst ähnlichste) und kennzeichnet jede Übung als gleich, ähnlich oder ohne Treffer. Angelegt werden die Pläne erst nach Prüfung in der Vorschau über die Synchronisation (Herkunft `imported`). Eigene Ratenbegrenzung (20 Fotos je Tag und Person), zählt nicht zum Chat-Kontingent (ADR 0122).

#### 3.7.12c Essen per Foto

Eigener, schlanker Endpunkt `POST /api/ai/food-photo` wie 3.7.12b, Aufgabe `food_photo` über das Modell des Chats. Antwort des Modells: höchstens zwölf Lebensmittel mit Name in der Sprache der Person, englischem Suchbegriff, Marke und Produkt einer Packung, Menge in g, abgelesener Nährwerttabelle und geschätzten Werten je 100 g. Danach fragt der Server über `FoodReferenceService` (Modul `nutrition`) USDA FoodData Central und bei Packungen Open Food Facts, nur mit dem Suchbegriff, sortiert unpassende Treffer aus und liefert je Lebensmittel die möglichen Werte, die beste Quelle zuerst (Tabelle, Open Food Facts, USDA, Schätzung). Fällt eine Quelle aus, bleibt die Schätzung. Eingetragen wird nach Prüfung über die Synchronisation (`food-entry`). Eigene Ratenbegrenzung (40 Fotos je Tag und Person), zählt nicht zum Chat-Kontingent (ADR 0128).

#### 3.7.13 Bestimmung des aktuellen Gyms

- **Ablauf beim Öffnen der App** (und beim Zurückkehren nach mehr als 30 Minuten): Hat die Person auf diesem Gerät der Standortbestimmung zugestimmt und ist die Browserfreigabe erteilt, fragt der Client einmalig den Standort mit begrenzter Wartezeit (z. B. 5 Sekunden) ab. Die Bestimmung blockiert den App-Start nicht; die Oberfläche erscheint sofort mit dem bisher gültigen Gym und aktualisiert sich nach dem Ergebnis.
- **Abgleich:** Zuerst lokal gegen die gespiegelten Koordinaten des festen Gyms bzw. aller Standorte des hinterlegten Anbieters und der Favoriten. Nur wenn das kein Ergebnis liefert und eine Verbindung besteht, fragt der Client den Server nach Gyms in der Nähe. Die Koordinaten werden dabei vor dem Senden gerundet, nicht gespeichert und nicht in Logs geschrieben.
- **Entscheidung:** Ein eindeutiger Treffer im Umkreis (FR-22) wird gesetzt, beim festen Gym oder bei einem Standort des Anbieters ohne Rückfrage, sonst mit kurzem Hinweis und „Ändern“. Mehrere Treffer führen zu einer Auswahl. Kein Treffer: Das feste Gym bleibt aktuell, mit dem Angebot „Gym hier anlegen“.
- **Ohne Zustimmung oder ohne Ortung:** Das feste Gym bzw. der zuletzt genutzte Standort des Anbieters ist vorausgewählt; die Person kann jederzeit wechseln oder „ohne Gym“ wählen.
- **Offline:** Der lokale Abgleich funktioniert auch offline. Neu angelegte Gyms und Meldungen gehen in die Warteschlange.
- **Training:** Beim Start wird das aktuelle Gym am ActiveWorkout gespeichert, die Plan-Übungen werden gegen die gespiegelten ausführbaren Übungen geprüft und für nicht ausführbare Übungen Ersatz aus derselben Bewegungsmuster- bzw. Muskelgruppe angeboten. Beim Training ohne Gym entfallen Prüfung, Bestätigungsfragen und Gerätemeldungen.
- **Spiegelung:** Offline gespiegelt werden das feste Gym, alle Standorte des Anbieters (Koordinaten und ausführbare Übungen) und die Favoriten.

#### 3.7.14 Erstgespräch (Gesprächsführung durch den Agenten)

Das Erstgespräch nutzt die Agenteninfrastruktur des Chats (Agentenlauf, Ereignisstrom, Speicherung), folgt aber einem festen Ablauf, damit kleine und mittlere Modelle zuverlässig zum Ziel kommen. Wie bei der Planerzeugung entscheidet die Fachlogik, **was noch fehlt**; das Modell **versteht die Antworten und formuliert die Fragen**.

**Datenmodell des Gesprächs:** Eine feste Liste von Feldern (Ziel, Nebenziel, Erfahrung, Trainingsjahre, Tage pro Woche, bevorzugte Tage, Dauer, Gym oder Anbieter, Standorterkennung, Einschränkungen, Vorlieben, Ausschlüsse, Aktualisierungsintervall, Notizen). Jedes Feld hat Status (fehlt, erkannt, unsicher, bestätigt), Wert, Sicherheit und das Zitat, aus dem es stammt. Pflichtfelder für den ersten Plan: Ziel, Erfahrung, Tage pro Woche, Dauer.

**Ablauf je Antwort des Sportlers:**

1. **Eingabe:** Text direkt. Audio wird auf dem Gerät mit dem Whisper-Modell in Text umgewandelt (siehe „Sprachbefehle – Aufbau in fünf Stufen“). Die Aufnahme bleibt nur im Arbeitsspeicher und wird nach der Umwandlung verworfen. Der erkannte Text erscheint im Eingabefeld und wird erst nach Absenden des Sportlers verarbeitet. Ist das Modell noch nicht geladen, bietet die App den Download an.
2. **Extraktion:** Ein Modellaufruf mit JSON-Schema-Ausgabe ordnet die Antwort den Feldern zu. Das Schema erlaubt je Feld nur gültige Werte (z. B. Ziel aus der festen Liste, Tage 1 bis 7, Dauer 15 bis 180 Minuten, Gym-Angabe als Freitext zur anschließenden Suche). Jede Zuordnung enthält das wörtliche Zitat und eine Sicherheit. Nicht zuordenbare, aber planungsrelevante Aussagen werden als Notiz vorgeschlagen.
3. **Prüfung (deterministisch):** Werte außerhalb der Bereiche werden verworfen, Widersprüche nach festen Regeln erkannt (z. B. Tage mal Dauer gegen genannte Wochenzeit). Gym-Angaben werden gegen die Gym-Suche aufgelöst; bei mehreren Treffern entsteht eine Auswahlfrage. Gesundheitsbezogene Felder werden ohne Einwilligung nur als „Einwilligung nötig“ markiert und nicht gespeichert.
4. **Nächste Frage (deterministisch gewählt, vom Modell formuliert):** Die Fachlogik wählt das wichtigste offene Feld nach fester Reihenfolge: zuerst Widersprüche und unsichere Pflichtfelder, dann fehlende Pflichtfelder, dann Einwilligung, dann optionale Felder. Das Modell formuliert daraus eine natürliche, kurze Frage im Ton des Trainers und kann Antwortvorschläge als Chips mitgeben. Bereits bekannte Felder werden nie erneut gefragt.
5. **Abschluss:** Sind alle Pflichtfelder erkannt und die optionalen einmal angefragt, ist die Grenze von etwa zehn Rückfragen erreicht oder bittet der Sportler darum, erzeugt der Server die Zusammenfassung aus dem Feldstand (nicht aus dem Modell), ergänzt um vom Modell formulierte Annahmen für fehlende Pflichtfelder.
6. **Bestätigung:** Erst mit der Bestätigung werden alle Werte in einer Transaktion in FitnessProfile, UserGymPreference, ProgramSettings, ExercisePreference, Limitation und TrainingNote geschrieben und je Feld eine SettingProvenance angelegt. Danach wird der erste Planvorschlag (3.7.9, Auslöser „erstmalig“) gestartet.

**Weitere Regeln:**

- Das Erstgespräch ist zustandsbehaftet auf dem Server; der Client kann jederzeit neu verbinden und den Stand laden (Fortsetzen auf anderem Gerät).
- Ein erneutes Gespräch lädt die gespeicherten Werte als „bestätigt“ vor und fragt nur nach Änderungen.
- Das Formular als Alternative schreibt dieselben Felder mit Herkunft „Formular“.
- Das Gespräch ist in Deutsch und Englisch verfügbar; die Antwortsprache folgt der App-Sprache.
- **Schwärzen von Gesundheitsangaben (#111, ADR 0084):** Erkennt die Extraktion eine Stelle zu Beschwerden, Verletzungen oder Körperdaten, fragt der Trainer zuerst nach der Einwilligung. Bis dahin sieht das Modell die Stelle nur geschwärzt; im Gesprächsstand stehen nur ihre Positionen. Wird die Einwilligung abgelehnt oder bleibt sie offen, schwärzt der Server die Stelle auch in der gespeicherten Nachricht (`OnboardingStore.redact`); der Wortlaut bleibt nirgends erhalten.
- Regressionstests mit festen Gesprächsverläufen prüfen, dass bekannte Felder nicht erneut erfragt, Widersprüche erkannt und ohne Einwilligung keine Gesundheitsangaben gespeichert werden.
- Eigene Metriken: Anzahl Rückfragen bis zur Bestätigung, Abbruchquote, Anteil Audio, Anteil Korrekturen in der Zusammenfassung.

#### 3.7.15 Wochenplan, Ergebnis und Statistik

- **Nächster fälliger Tag** wird nach FR-27 aus Wochenplan, ScheduleOverride und abgeschlossenen Einheiten berechnet, serverseitig für Dashboard und Erinnerungen und clientseitig (offline) mit denselben Regeln (`ScheduleRules` bzw. `core/program/schedule.ts`); beide Implementierungen werden mit derselben Testtabelle `docs/formate/faelliger-tag-fixtures.json` geprüft (#106, ADR 0079). Dasselbe Muster gilt für Dashboard (`dashboard-fixtures.json`), Statistik (`statistik-fixtures.json`) und Kennzahlen (`kennzahlen-fixtures.json`).
- **Streak** in Wochen nach FR-03 (Klärung #23 Punkt 10): Dashboard und Statistik nutzen dieselbe Regel; die geplante Zahl je Woche kommt aus dem Programm, ohne Programm ist sie eins.
- **Erinnerungen** lesen den Wochenplan mit Verschiebungen und versenden „Heute: Tag B Pull“ zur eingestellten Uhrzeit.
- **Ergebnis:** Aktive Zeit, Pausenzeit, Planerfüllung, Bestleistungen und Vergleich mit dem letzten gleichen Trainingstag werden im Client sofort beim Beenden berechnet (offline verfügbar) und beim Abgleich auf dem Server verbindlich nachberechnet. Abweichungen gewinnt der Server; der Client übernimmt sie still.
- **Bestleistungen** werden beim Speichern einer Einheit je Erfassungsart ermittelt und in PersonalRecord geführt. Wird eine Einheit korrigiert oder gelöscht, werden die betroffenen Bestleistungen neu berechnet.
- **Aggregation:** WeeklyStats wird transaktional mit jeder gespeicherten, korrigierten oder gelöschten Einheit aktualisiert; bei Regeländerungen werden die Aggregate per Hintergrundjob neu aufgebaut. Abfragen über lange Zeiträume lesen nur WeeklyStats, Verläufe je Übung lesen indizierte Satzdaten (Index auf Person, Übung, Zeitpunkt).
- **Zeitzone:** Wochen und Tage werden in der Zeitzone des Sportlers gebildet.
- **Diagramme:** Der Server liefert nur Datenreihen; gezeichnet wird im Client mit **eigenen, schlanken SVG-Komponenten** (keine fremde Diagrammbibliothek). Benötigt werden wenige Grundformen: Säulen (auch gestapelt), Linie mit Markierungen, Rangbalken und Kalenderraster, dazu Achsen, Ziellinie, Touch-Tooltip und Tabellenansicht. Skalen und Achsenteilung werden in kleinen, getesteten Hilfsfunktionen berechnet. Farben und Abstände kommen aus den Design-Tokens, die Komponenten stammen aus dem mit Claude Design generierten Designsystem. Sie werden nur im Statistikbereich per Lazy Loading geladen.
- **Offline:** Die zuletzt geladenen Statistikantworten werden im Lesecache gehalten.

#### 3.7.16 Anonymisierung vor dem LLM-Anbieter

Jeder Modellaufruf durchläuft einen Spring-AI-Advisor, der die Anfrage anonymisiert und die Antwort wieder zuordnet. Ziel ist, dass beim Anbieter keine Angaben ankommen, die eine Person identifizieren.

- **Weglassen:** Name, E-Mail, Konto-, Geräte- und Sitzungs-IDs, Gym-Namen, Adressen, Koordinaten, Anbieter- und Herstellernamen, soweit für die Aufgabe unnötig.
- **Ersetzen:** Interne IDs (Pläne, Übungen des Sportlers, Programmtage) durch kurzlebige Platzhalter je Lauf („P1“, „U3“); die Zuordnung bleibt nur im Speicher des Servers und wird nach dem Lauf verworfen. Werkzeugargumente und strukturierte Ausgaben werden beim Zurückkommen wieder auf echte IDs abgebildet. Globale Übungen dürfen ihre öffentliche Slug-ID behalten.
- **Vergröbern:** Datumsangaben werden relativ („vor 3 Tagen“, „Woche −2“), Geburtsjahr zu Altersgruppe, Körpergewicht auf ganze Kilogramm, Orte entfallen. Gesundheitsangaben nur mit Einwilligung und nur als normierte Kategorie (z. B. „Schulter eingeschränkt“) statt Freitext.
- **Freitext prüfen:** Nachrichten im Chat und im Erstgespräch, Notizen und Übungsbeschreibungen werden vor dem Senden auf personenbezogene Angaben geprüft (Muster für E-Mail, Telefonnummer, Adresse, URL, IBAN sowie eine Namenserkennung) und maskiert („[Name]“). Die Person sieht in den Datenschutzhinweisen, dass freier Text verarbeitet wird; ein Restrisiko bei frei formulierten Inhalten wird dort benannt.
- **Prüfung:** Automatische Tests senden präparierte Daten durch den Advisor und prüfen, dass keine der verbotenen Angaben die Anfrage verlässt. Im Debug-Modus sieht der Administrator die anonymisierte Fassung, nicht die Originale.
- **Anbieterwahl:** Da die übermittelten Daten anonymisiert und nicht zuordenbar sind, ist der Anbieter frei wählbar und über die Konfiguration austauschbar; Kriterien sind Qualität, Geschwindigkeit und Kosten. Die Anonymisierung ist deshalb die tragende Schutzmaßnahme und wird bei jedem Anbieter- oder Modellwechsel erneut geprüft. API-Schlüssel nur im Geheimnisspeicher.
- **Audio:** Sprachaufnahmen gehen nicht an den LLM-Anbieter. Die Umwandlung erfolgt ausschließlich auf dem Gerät; nur der bestätigte, anonymisierte Text geht weiter.
- **Bilder (#253, ADR 0109, ADR 0122, ADR 0128):** Nur die Geräteerkennung, der Plan vom Foto und Essen per Foto senden Bilder, je Lauf eines, beim Erfassen eines Studios bis zu 20 (ADR 0125). Der Client verkleinert auf 1.568 px und kodiert neu (ohne EXIF, GPS, Gerätekennung), der Server prüft und kodiert noch einmal als JPEG ohne Metadaten (`EquipmentPhotoImage`) und meldet das Ergebnis über `AiRun.image` an; der Advisor lässt nur so angemeldete Bilder hinaus. Mit dem Bild gehen nur die Typliste (Geräteerkennung) und die Sprache, keine Angaben zu Person, Gym oder Ort. Bilder werden nicht gespeichert und erscheinen in keinem Log; die App bittet vorher, keine Personen, Gesichter oder Namensschilder aufzunehmen.
- **Umsetzung (#97, ADR 0070):** Jeder Lauf hat einen `AiRun` (nur im Speicher) mit Platzhaltern, Bezugstag und den Angaben zur Person, die entfernt werden müssen (`AiSubject` aus Konto und Gyms; weitere Module über `AiSubjectSource`). Der `AnonymizationAdvisor` ist Pflicht in jedem `ChatClient` und sitzt innerhalb der Werkzeugschleife; ohne Lauf, mit Ton, mit nicht angemeldeten Bildern oder mit Text aus dem Kontrahenten-Modus geht nichts hinaus. Der Kanarientest (`AnonymizationIT`) prüft Abnahmekriterium 24 für jede Aufgabe, „Verbindung testen“ dieselben Markierungen gegen den echten Anbieter.

### 3.8 Erinnerungen und Web Push

- VAPID-Schlüsselpaar in der Konfiguration, öffentlicher Schlüssel über die API abrufbar.
- Ein Scheduler (Spring Scheduling mit Datenbanksperre, z. B. ShedLock, damit bei mehreren Instanzen nur eine versendet) prüft jede Minute, welche Benutzer laut Uhrzeit, Wochentag und Zeitzone fällig sind.
- ReminderDispatch verhindert Doppelversand. Abonnements, die vom Push-Dienst mit „nicht mehr gültig" beantwortet werden, werden gelöscht.
- Der Service Worker zeigt die Nachricht an und öffnet beim Antippen die passende Route (Dashboard, Chat, Historie).
- Benachrichtigung bei Trainingsabschluss wird lokal im Gerät erzeugt (funktioniert offline).
- Weitere Push-Anlässe: neuer Planvorschlag, Erinnerung vor Ablauf eines Vorschlags, fertige KI-Antwort. Jeder Anlass ist in den Einstellungen einzeln abschaltbar.
- Mitteilungen und Reaktionen aus dem Kontrahenten-Modus nutzen dieselben Abonnements, haben aber eigene Regeln für Ruhezeiten, Stummschaltung und Details (3.8a). Sie sind zeitkritisch: Ein Trainingsstart nützt dem Kontrahenten nur, wenn er sofort ankommt.

### 3.8a Kontrahenten-Modus

**Kopplung per QR-Code:**

0. **Einwilligung zuerst:** Der Client zeigt den Bereich „Kontrahent hinzufügen“ erst, wenn das RivalProfile eine gültige Einwilligung in der aktuellen Version hat; sonst führt er durch das Einschalten. Der Server prüft das zusätzlich bei jedem Erzeugen und Einlösen eines Tokens.
1. Die zeigende Person fordert ein Token an. Der Server erzeugt 128 Bit Zufall und einen sechsstelligen Zahlencode, speichert nur Prüfsummen und gibt beides mit Ablauf zurück. Der angezeigte QR-Code wechselt alle 10 Sekunden. Jedes Token gilt 15 Sekunden, also 5 Sekunden über den Wechsel hinaus, damit ein Scan im Augenblick des Wechsels nicht scheitert; mehr als zwei Token sind nie gleichzeitig gültig. Der Zahlencode gilt 60 Sekunden. Der QR-Code enthält eine App-URL `https://<host>/rivals/connect#<token>`; das Token steht im Fragment, damit es in keinem Server- oder Proxy-Protokoll landet. Die App erneuert beides automatisch, solange der Bildschirm offen und im Vordergrund ist.
2. Die scannende Person öffnet in der App den Scanner. Wird der Code stattdessen mit der Kamera-App des Geräts gelesen, öffnet die URL Gymprint; ohne Einwilligung führt die App zuerst durch das Einschalten, danach muss neu gescannt werden, weil das Token dann abgelaufen ist. Der Client sendet das Token oder den Zahlencode. Der Server prüft Gültigkeit, einmalige Verwendung, Höchstzahl der Kontrahenten auf beiden Seiten, Blockierung und Ausschluss und liefert den Namen der Gegenseite. Ein Zahlencode ist nur gültig, solange genau ein offenes Token dazu passt; Fehlversuche sind je Person begrenzt (5 je 10 Minuten), damit Codes nicht erraten werden.
3. Mit dem Einlösen ist das Token verbraucht, alle anderen offenen Token und der Zahlencode der zeigenden Person werden ungültig, und die Anzeige wechselt nicht weiter. Beide sehen den Namen des anderen und bestätigen innerhalb von 2 Minuten. Die zeigende Person erhält das Scan-Ereignis über einen kurzen Ereignisstrom (Server-Sent Events, gleiche Technik wie beim Chat). Erst wenn beide bestätigt haben, entsteht die RivalConnection, in einer Transaktion mit erneuter Prüfung der Höchstzahl. Lehnt eine Seite ab oder läuft die Frist ab, wird der Vorgang verworfen; die Gegenseite erfährt nur „nicht verbunden“.
4. **Schutz vor Screenshots (E-70):** Eine Web-App kann Screenshots und Bildschirmaufnahmen nicht sperren; das erlauben nur native Apps (Android: `FLAG_SECURE` des Fensters; iOS: keine echte Sperre, nur Ausblenden über eine geschützte Ebene und Erkennen von Aufnahmen). Für die PWA gilt deshalb: Der Code ist nach spätestens 15 Sekunden wertlos, wird nur im Vordergrund angezeigt und verschwindet beim Wechsel der App bzw. bei `visibilitychange`, ein Token ist einmalig, und die zeigende Person muss den Namen der scannenden Person aktiv bestätigen. Ein weitergeschickter Screenshot führt so nie unbemerkt zu einer Verbindung. Entschieden (E-70): Gymprint bleibt eine reine PWA ohne native Hülle; der Schutz beruht auf diesen Maßnahmen.

**QR-Scan im Client:** Kamera nur nach ausdrücklichem Antippen von „Code scannen“ und nur für die Dauer des Scans. Erkennung über die BarcodeDetector-Schnittstelle, wo vorhanden, sonst über eine kleine, lokal ausgelieferte Bibliothek zur QR-Erkennung (nachgeladen per Lazy Loading, nicht im Start-Bundle). Kein Bild wird gespeichert oder übertragen. Die QR-Erzeugung erfolgt im Client aus dem Token.

**Entstehen der Mitteilungen:** Das Modul `workout` veröffentlicht nach dem Speichern Domain-Events „Training gestartet“ und „Bestleistung erzielt“ (aus der Bestleistungsberechnung, die auch die Statistik nutzt). Der Rival-Service lauscht transaktional nach dem Commit (Outbox-Muster, damit kein Ereignis verloren geht) und legt RivalEvents an:

- **Start:** genau ein Ereignis je Trainingseinheit (FR-34), Idempotenz über die Trainings-ID. Fortsetzen, Korrigieren oder Import erzeugen nichts.
- **Bestleistung:** nur Arten nach FR-33, nicht für Körperdaten, nicht für importierte, nachträglich erfasste oder korrigierte Einheiten. Bestleistungen derselben Einheit werden 60 Sekunden gesammelt und dann als eine Mitteilung versendet; wird der Satz in dieser Zeit rückgängig gemacht, entfällt sie. Höchstens drei Bestleistungs-Pushes je Einheit und Empfänger, weitere nur im Verlauf.
- **Nachmeldung:** Kommt ein Start über den Abgleich mehr als 15 Minuten nach dem Startzeitpunkt an, wird er nur im Verlauf angezeigt. Bestleistungen werden bis 24 Stunden nach dem Satz noch per Push gemeldet, danach nur im Verlauf.
- **Modus aus oder ausgeschlossen:** Es entsteht kein Ereignis. Für Empfänger mit ausgeschaltetem Modus wird nichts zugestellt und nichts in den Verlauf geschrieben; maßgeblich ist der Zustand beim Entstehen des Ereignisses.
- **Kein „trainiert gerade“:** Das Ende eines Trainings wird nicht weitergegeben. Die Kennzeichnung „vor Kurzem gestartet“ leitet der Client allein aus dem Startzeitpunkt ab (60 Minuten).

**Versand:** Ein Versanddienst bildet je Empfänger eine RivalDelivery (Ruhezeit nach Zeitzone des Empfängers und Stummschaltung: kein Push, nur Verlauf; eine verlässlich lautlose Benachrichtigung bietet Web Push nicht) und nutzt dieselbe Web-Push-Infrastruktur wie die Erinnerungen. Die Nutzlast ist klein und verschlüsselt (Web Push), sie enthält den Namen des Kontrahenten, Anlass und, wenn der Empfänger keine Details verbirgt, Übung und Wert, sowie die Ereignis-ID. Die Texte werden auf dem Server in der Sprache und Gewichtseinheit des Empfängers erzeugt. Mitteilungen sind als eigene Kategorie gekennzeichnet (Tag je Kontrahent), damit mehrere Mitteilungen eines Kontrahenten sich ersetzen statt sich zu stapeln.

**Reaktionen aus der Benachrichtigung:** Die Benachrichtigung enthält bis zu zwei Aktionen mit den ersten Reaktionsvorlagen des Anlasses (Plattformgrenze) und „Mehr …“, das die App mit dem Reaktionsblatt öffnet. Der Service Worker sendet eine gewählte Reaktion direkt an die API (Sitzungscookie und CSRF-Token wie jede schreibende Anfrage); ohne Verbindung oder bei abgelaufener Sitzung legt er sie in die Warteschlange in IndexedDB, sie geht beim nächsten Öffnen der App hinaus. Wo Aktionen nicht unterstützt werden (insbesondere iOS), öffnet das Antippen das Reaktionsblatt. Umgesetzt schreibt der Service Worker die Reaktion wie die App in die Warteschlange und überträgt sie sofort (ADR 0092).

**Geschlechtsangepasste Texte:** Grundlage ist die Angabe im Fitnessprofil, abgedeckt durch die Einwilligung in den Modus (eine eigene Zustimmung gibt es nicht, weil sich Kontrahenten persönlich kennen). Beim Laden der Reaktionsvorlagen für ein Ereignis fragt der Client die Fassungen für den Empfänger (den Absender des Ereignisses) ab. Der Server antwortet mit dem fertigen Text, nicht mit dem Geschlecht, sodass der Client die Angabe nie sieht. Gespeichert wird die gesendete Fassung, damit der Text beim Empfänger genau dem Vorschautext entspricht (FR-35), auch wenn sich die Angabe später ändert.

**Aufbewahrung und Löschung:** Ein nächtlicher Job löscht RivalEvents mit Reaktionen und Zustellungen (RivalDelivery, zugleich Verlauf des Empfängers, ADR 0091) nach 90 Tagen, verbrauchte und abgelaufene Pairing-Tokens stündlich. Beenden einer Verbindung löscht sie samt gemeinsamem Verlauf auf beiden Seiten (der Verlauf wird pro Verbindung gefiltert, Ereignisse selbst bleiben für andere Kontrahenten bestehen). Kontolöschung und Widerruf der Einwilligung löschen Verbindungen, eigene Ereignisse und Reaktionen; die Kontolöschung zusätzlich das RivalProfile. Bloßes Ausschalten des Modus löscht nichts. Blockierungen werden bei Kontolöschung der blockierten Person ebenfalls entfernt. Umsetzung (#122, ADR 0095): Der nächtliche Lauf `rival-events-cleanup` löscht nach 90 Tagen und verwirft nach 7 Tagen das Zustellprotokoll (Zustand und Zeitpunkte des Sendens) von Zustellungen und Reaktionen; die Zustellung bleibt als Verlauf des Empfängers (Zustand `archived`). Metrik `gymprint.rival.retention` je Art. Bei der Kontolöschung entfallen auch Blockierungen durch die Person; Meldungen behalten ihr Ergebnis ohne die gelöschte Person, offene Meldungen über sie schließt die Löschung (`closure = account_deleted`), eigene Meldungen bleiben ohne meldende Person. Nachweis, wer was sieht: Prüfmatrix `src/test/resources/rival-access-matrix.csv` (docs/03 A9b.7).

**Grenzen:** Höchstzahl der Kontrahenten (Standard 100), Wechsel des QR-Codes (10 Sekunden) und Gültigkeit eines Tokens (15 Sekunden), Gültigkeit des Zahlencodes (60 Sekunden), Frist für die Bestätigung (2 Minuten), Sammelfenster (60 Sekunden), Nachmeldefenster (15 Minuten bzw. 24 Stunden), Bestleistungs-Pushes je Einheit (3) und Aufbewahrung (90 Tage) sind Konfigurationswerte. Ratenbegrenzung: höchstens 10 Anzeigen des eigenen Codes je Stunde (je Anzeige höchstens 5 Minuten, danach „Antippen zum Fortsetzen“), 30 Reaktionen je Stunde, 5 Fehlversuche bei Zahlencodes je 10 Minuten.

**Abgrenzung zur KI:** Das Modul `ai` hat keinen Zugriff auf das Modul `rival` (ArchUnit). Kontrahenten-Daten erscheinen weder im Kontext des Agenten noch in Planbegründungen. Zur Laufzeit prüft `AnonymizationIT` je Werkzeug, dass aufgezeichnete Anfragen einer Person mit Kontrahenten-Daten nichts davon enthalten; die Prüfmatrix prüft die Werkzeugergebnisse für verbundene Kontrahenten.

### 3.9 Import und Export

- **Export:** `GET /api/account/export` streamt das Format `gymprint-export` (Schema `docs/formate/gymprint-export.schema.json`, ADR 0027); ohne Verbindung erzeugt der Client dieselbe Datei aus IndexedDB und gespiegelten Abschnitten. Alle Daten der Person als JSON mit Schemaversion, inklusive Einstellungen, Einwilligungen, Konversationen, Fitnessprofil, eigenen Homegyms, Programmversionen und Planvorschlägen mit Erklärungen, sowie Kontrahentenprofil, Kontrahenten (nur deren Namen), eigene Mitteilungen und Reaktionen. Mitteilungen anderer Personen sind nicht Teil des Exports. Ein Import stellt keine Kontrahenten-Verbindungen her, weil diese nur persönlich entstehen dürfen. Wird synchron erzeugt, bei großen Datenmengen als Download nach Fertigstellung.
- **Import Gymprint:** Gleiche Struktur, Abgleich über UUIDs. Umsetzung (#94, ADR 0067): Modul `importexport`, Format über `ImportFormat` erkannt, gestreamt gelesen (höchstens 50 MB), ältere Schemaversionen über `GymprintExportMigration` angehoben, neuere abgelehnt; IDs anderer Personen werden durch aus Person und alter ID abgeleitete ersetzt (`ImportIds`, Verweise folgen), ein zweiter Import legt nichts doppelt an. Eigene Übungen mit gleichem Namen werden wiederverwendet, eigene Homegyms samt Geräten neu angelegt, Einstellungen nur auf Wunsch. Importierte Einheiten tragen die Herkunft `imported` und lösen keine Ereignisse aus; danach rechnet `WorkoutRecalculation` Bestleistungen und Statistik neu. Der Import verlangt die Einwilligung in die Datenschutzhinweise.
- **Import LOCALlift:** Ein eigener Adapter liest das Exportformat aus LOCALlift (Pläne, Sessions, Übungen; Ernährung, sofern enthalten). Übungen werden über die ID auf die globale Bibliothek abgebildet, unbekannte als eigene Übungen angelegt. Die alten Muskelgruppen (chest, back, shoulders, biceps, triceps, abs, legs, glutes sowie deutsche Bezeichnungen) werden auf die normierten Werte abgebildet. LOCALlift-IDs, die keine UUIDs sind, werden deterministisch in UUIDs überführt (namensbasierte UUID), damit ein erneuter Import keine Duplikate erzeugt. Umsetzung (#95, ADR 0068): `LocalliftBackupFormat` erkennt Fassung 1 (ohne Kennung) und Fassung 2 (`format: "localift-backup"`, `version: 2`, zusätzlich Einstellungen und Ernährung) und bildet die Datei auf die Abschnitte der Gymprint-Sicherung ab (`LocalliftBackupMapping`); Vorschau, Transaktion und Abgleich sind die aus #94. IDs als UUID Version 5 aus `localift:<typ>:<id>` (`LocalliftIds`), Zuordnung der Übungen über `LibraryMatcher` (Slug-ID bzw. LOCALlift-ID, sonst Name, sonst Aliasname), Muskelgruppen über `docs/formate/localift-muskelgruppen.json`. Gewichte ohne Einheit folgen der Satzvorlage, sonst der Antwort aus der Vorschau (`weightUnit`), sonst den Einstellungen.
- **Plan-Datei:** Format `localift-plan` Version 1 wird gelesen, Gymprint schreibt ein eigenes Format `gymprint-plan` Version 1 mit gleicher Struktur und mehrsprachigen Übungsnamen. Umsetzung (#63, ADR 0037): Schema `docs/formate/gymprint-plan.schema.json`, globale Übungen nur per Slug-ID, eigene mit Definition, keine UUIDs; Export und Import ganz auf dem Gerät (offline), Import vollständig oder gar nicht, neue eigene Übungen und Plan in einer Transaktion (`LocalStore.writeAll`), Abgleich der Übungen über Slug-ID bzw. LOCALlift-ID, sonst gleichen Namen, sonst neue eigene Übung.
- **Vorschau:** Jeder Import wird zuerst trocken ausgeführt und liefert die Mengen und Konflikte.

### 3.10 Übungsbibliothek

- Der Grundbestand wird als versionierte Datendatei im Repository gepflegt (`docs/daten/uebungen-grundbestand.json`, Schema gemäß fachlichen Anforderungen Abschnitt 5, Namen in Deutsch und Englisch). Er umfasst so viele Übungen wie möglich (Stand 13.11.2026: 1.520) aus eigenem Bestand, free-exercise-db (Public Domain), wger (nur Namen und Zuordnungen) und eigenen Ergänzungen; Details in `docs/06-uebungs-grundbestand.md`.
- Jeder Eintrag trägt Quelle, Lizenz und Prüfstatus. Der Import übernimmt diese Felder; die Lizenz- und Quellenangaben werden in der App unter „Über Gymprint“ angezeigt.
- Volltextsuche über Namen beider Sprachen und Aliasnamen mit Trigramm-Index, damit auch bei über tausend Übungen die Suche während der Eingabe schnell bleibt; Listen werden seitenweise bzw. virtuell gerendert.
- Beim Start lädt Liquibase die Startversion. Spätere Versionen importiert der Administrator über die Oberfläche oder eine Liquibase-Änderung.
- Der Import gleicht über die Slug-ID ab: neue Übungen werden angelegt, bestehende aktualisiert, entfernte deaktiviert (nicht gelöscht).
- Der Client spiegelt die Bibliothek nur neu, wenn sich die Version geändert hat.
- Umsetzung (#54, ADR 0029): Import als Liquibase-`customChange` mit der Prüfsumme der Datei und `runOnChange`, eine neue Fassung wird also beim nächsten Start abgeglichen. Version = Fassung der Datei plus Zähler, den Trigger bei jeder Änderung an Übungen für alle erhöhen. Suche über einen in Java normalisierten Suchtext (Umlaute als `ae` und `a`) mit GIN-Trigramm-Index. Endpunkte: `GET /api/exercises` (Suche und Filter), `/api/exercises/{id}`, `/api/exercises/library-version`, `/api/exercises/library` (Gesamtabzug mit `ETag`, gzip), `/api/exercises/sources`.
- Client (#55, ADR 0030): Spiegel in der lokalen Tabelle `exerciseLibrary`, neu geladen nur bei geänderter Version und in einer Transaktion ersetzt; Offline-Suche über einen eigenen Index im Speicher (gleiche Normalisierung wie der Server, Präfix, Teilwort, Tippfehler), unter 30 ms je Eingabe. „Über Gymprint“ zeigt Quellen und Lizenzen auch offline.
- Eigene Übungen (#56, ADR 0031): in derselben Tabelle mit nullbarem `owner_id` (Herkunft `member`, privat, Slug `ex-<uuid>`), synchronisiert über `ExerciseSyncHandler` (neuester gewinnt je Feld) und im Client in der lokalen Tabelle `exercise`, die über den Spiegel gelegt wird. „Für alle vorschlagen“ (`POST /api/exercises/{id}/proposal`, nur online) macht die Übung öffentlich und ungeprüft; danach ist sie für die Person nicht mehr änderbar. Duplikatprüfung auf dem Gerät per Trigramm-Ähnlichkeit wie `pg_trgm`, auf dem Server über `GET /api/exercises/{id}/similar`. Löschen verhindert der Erweiterungspunkt `ExerciseUsage`, die Kontolöschung anonymisiert Vorschläge.
- Administration der Bibliothek (#57, ADR 0032): Prüfliste unter `/api/admin/exercises/review` (Vorschläge von Mitgliedern und Agent, häufig verwendete zuerst über `ExerciseUsage.countUses`), Freigeben, Korrigieren, Ablehnen (bleibt für den Ersteller privat) und Zusammenführen (alle `ExerciseMergeParticipant` in einer Transaktion, Status `merged` mit `mergedIntoId`, der Client folgt über `resolveMergedId`). Übungen für alle anlegen, ändern, deaktivieren; Korrekturen der Administration (`curated_at`) lässt ein späterer Dateiimport unverändert. Import neuer Fassungen: Prüfung gegen `docs/formate/uebungen-grundbestand.schema.json`, Vorschau als zurückgerollter Probelauf desselben Abgleichs, Ausführen nur mit gleichen Zahlen, Protokoll in `exercise_import`. Jede Aktion steht im Protokoll `admin_audit_event` (`AdminAuditService`, `GET /api/admin/audit`).

---

## 4. Frontend-Architektur

### 4.1 Struktur

| Bereich | Inhalt |
|---|---|
| `core` | Authentifizierung (Account-Service), HTTP-Interceptors (CSRF, Fehler, Offline-Erkennung), Übersetzung, Konfiguration |
| `shared` | Design-Komponenten (Buttons, Zahleneingabe mit Plus/Minus, Karten, Chips, Dialoge, Bottom Sheet, Toast), Pipes (Gewichtseinheit, Dauer, Datum), Direktiven |
| `layout` | App-Rahmen mit Kopfzeile, Bottom-Navigation, Seitenleiste ab Tablet, KI-Schaltfläche, Offline-Banner, Update-Hinweis |
| `features/dashboard`, `plans`, `workout`, `history`, `exercises`, `nutrition`, `coach`, `program`, `profile`, `gyms`, `rivals`, `settings`, `admin` | Fachliche Bereiche, je per Lazy Loading geladen |
| `offline` | IndexedDB-Zugriff, Warteschlange, Synchronisationsdienst, Lesecache |

Es gibt keine generierten Entity-CRUD-Seiten; jede Oberfläche wird fachlich gebaut.

### 4.2 Zustand

- Pro Fachbereich ein Store-Service auf Basis von Angular Signals (Settings, Exercise, Plan, Workout, Nutrition, AI).
- Das aktive Training ist die einzige Quelle der Wahrheit im Gerät und wird bei jeder Änderung sofort in IndexedDB geschrieben.
- Der KI-Store hält den Laufstatus für die Statusfarbe der Navigation (blau, rot, gelb) und zeigt einen Toast, wenn eine Antwort fertig ist, während die Person in einem anderen Bereich ist.

### 4.3 Routen

| Route | Bildschirm |
|---|---|
| `/` | Dashboard |
| `/plans`, `/plans/new`, `/plans/:id`, `/plans/:id/exercise/:planExerciseId` | Pläne, Plan bearbeiten, Übungs-Konfigurator |
| `/workout` | Aktives Training (Vollbild, ohne globale Kopfzeile) |
| `/history`, `/history/:id` | Historie, Detail |
| `/nutrition` | Ernährung |
| `/coach` | KI-Trainer-Chat |
| `/exercises` | Übungsbibliothek |
| `/exercises/new`, `/exercises/:id/edit` | Eigene Übung anlegen (auch als Kopie über `?copy=`) und bearbeiten |
| `/settings` | Einstellungen |
| `/share/:token` | Geteilten Plan ansehen und importieren |
| `/program`, `/program/proposal`, `/program/history` | Mein Programm, offener Vorschlag mit Vergleich, Versionsverlauf |
| `/profile` | Fitnessprofil |
| `/onboarding` | Erstgespräch mit dem Agenten (Text oder Audio), Zusammenfassung, Formular als Alternative |
| `/gyms`, `/gyms/new`, `/gyms/:id`, `/gyms/:id/edit`, `/gyms/:id/history` | Gym-Suche, Gym anlegen (Vorlage, Abhakliste), Gym-Detail mit Geräten, Geräte pflegen, Änderungsverlauf |
| `/rivals`, `/rivals/connect`, `/rivals/:id` | Kontrahenten (Liste und Verlauf), Verbinden (eigenen QR-Code zeigen, Code scannen, Zahlencode eingeben, Bestätigen), Verlauf mit einem Kontrahenten |
| `/admin/...` | Administration (nur `ROLE_ADMIN`) |
| `/welcome` | Öffentliche Startseite mit Login |

Guards: angemeldet, Einwilligung erteilt, Einwilligung in den Kontrahenten-Modus erteilt und nicht ausgeschlossen (für `/rivals/...`, sonst Weiterleitung zum Einschalten; `/rivals/connect` verlangt zusätzlich den eingeschalteten Modus), kein Ausschluss von der Gym-Pflege (für Bearbeitungsrouten), Admin-Rolle. Der Server leitet alle Nicht-API-Pfade auf die Angular-App weiter.

### 4.3a Satzerfassung und Sprachbefehle im aktiven Training

Die Erfassung ist vollständig **clientseitig und offline-fähig**. Der Server ist am Erfassen eines Satzes nicht beteiligt; die Übertragung läuft über die Warteschlange (3.6).

**Vorbelegung:** Der Client berechnet für jeden Satz die vorbelegten Werte aus der lokal gespiegelten Historie, den Zielwerten des Plans und der Progressionsregel des Programms. Gewichtsschritte kommen aus dem Gerät des aktuellen Gyms (gespiegelt), sonst aus Standardwerten je Equipment-Klasse.

**Erfassungsarten:** Die Eingabeoberfläche des aktiven Satzes ist je Erfassungsart eine eigene Komponente (Wiederholungen mit Gewicht, Körpergewicht, Unterstützung, Einseitig, Halten auf Zeit, Intervall, Ausdauer, Gewicht und Strecke, Runden-Format), die dieselbe Schnittstelle zur Erfassung und zur Warteschlange nutzt. Der Intervall- und Zeit-Timer läuft auf Basis von Zeitstempeln (nicht auf Basis von Zähl-Intervallen), damit er nach Bildschirmsperre, Hintergrund oder Neuladen korrekt weiterläuft; Phasenwechsel werden über Ton, Vibration, Sprachausgabe und die Pausen-Benachrichtigung angekündigt. Kennzahlen (Volumen, Bestwerte, Tempo) werden je Erfassungsart berechnet, im Client für die Anzeige und auf dem Server für Dashboard und Programmauswertung.

**Übungseinstellungen:** Beim Start wird je Übung der Stand aus UserExerciseSetting und UserEquipmentSetting (für das aktuelle Gym) geladen und offline gespiegelt. Änderungen im Training werden sofort im ActiveWorkout geführt und beim Abschluss als Operation „Übungseinstellungen aktualisieren“ in die Warteschlange gestellt, getrennt von der Frage, ob Zielwerte in den Plan übernommen werden. Konflikte zwischen Geräten löst „neuester gewinnt“.

**Sprachbefehle – Aufbau in fünf Stufen:**

1. **Spracherkennung (auf dem Gerät):** Ein kleines Whisper-Modell läuft in einem Web Worker im Browser (WebGPU, wo vorhanden, sonst WebAssembly). Im aktiven Training hört die App bei geöffneter App durchgehend zu: Eine Sprachaktivitätserkennung erkennt Sprechabschnitte, nur diese werden umgewandelt; außerhalb des Trainings wird mit der Sprechtaste aufgenommen. Ziel ist ein Text in unter einer Sekunde nach Sprechende auf einem Mittelklasse-Smartphone. Als Anfangskontext (Prompt) werden Zahlen, Einheiten, Befehlswörter und die Übungsnamen des aktuellen Plans übergeben, um die Trefferquote im Lärm des Studios zu erhöhen. Das Modell wird nach Rückfrage einmalig geladen, dauerhaft gespeichert (dauerhafter Speicher wird angefordert) und über eine Versionsprüfung aktualisiert. Ist WebAssembly bzw. das Gerät zu schwach, bleibt die Bedienung per Tippen. Grundsatz: Download fortsetzbar, Fortschritt sichtbar, Modell im Worker laden, damit die Oberfläche flüssig bleibt.
2. **Vorfilter auf dem Gerät:** Beim durchgehenden Zuhören entscheidet ein einfacher lokaler Filter, ob ein erkannter Satz ein möglicher Befehl ist (enthält Zahlen, Einheiten, Befehlswörter, Übungsnamen des Plans oder eine direkte Ansprache). Alles andere wird sofort verworfen und verlässt das Gerät nicht. So gelangen Gespräche im Studio nicht an den Server.
3. **Befehlsauswertung durch das Sprachmodell (online):** Der Text geht an einen eigenen, schlanken Endpunkt (kein vollständiger Agentenlauf). Der Server ergänzt den Zusammenhang (aktuelle Übung, Erfassungsart, Satznummer, Zielwerte, letzte Werte, Einheit; anonymisiert nach 3.7.16) und ruft über Spring AI ein schnelles Modell mit strukturierter Ausgabe auf. Das Ergebnis ist genau eine Absicht aus einer festen Liste (Satz abschließen, Werte setzen oder korrigieren, Pause, Navigation, Überspringen mit Grund, Rückgängig, Abfrage, Beenden, Timer starten und stoppen, Runde fertig, Distanz, Intensität, Seite, Geräteeinstellung setzen, Frage an den Trainer, kein Befehl) mit Werten und einer Sicherheit. Das Modell hat hier keine Werkzeuge und kann nichts selbst speichern. Bei niedriger Sicherheit fragt die App nach. Fragen an den Trainer werden an den Chat weitergegeben (FA-VOICE-08). Diese Aufrufe zählen nicht zum Chat-Kontingent, haben aber eine eigene Ratenbegrenzung je Person.
4. **Rückfall ohne Verbindung:** Offline oder wenn das Modell nicht innerhalb von 1,5 Sekunden antwortet, wertet eine kleine feste Regelmenge im Client die Grundbefehle aus (FA-VOICE-06c), inklusive ausgeschriebener Zahlen, Dezimalangaben („zweiundachtzig fünf“, „einhalb“) und Kurzformen („acht mal achtzig“). Nicht erkannte Eingaben werden mit „Nicht verstanden“ und der Befehlsübersicht beantwortet. Die Oberfläche zeigt „Nur Grundbefehle“.
5. **Plausibilitätsprüfung und Ausführung:** Werte werden gegen Gerätegrenzen, Gewichtsschritte und die Historie geprüft (z. B. Abweichung über 50 % vom letzten Gewicht, Wiederholungen über 50). Unplausible Werte führen zu einer Rückfrage. Danach wird dieselbe Aktion ausgeführt wie beim Tippen, sodass Tippen und Sprache identische Ergebnisse liefern.

**Rückmeldung:** Große Bestätigungsanzeige, Bestätigungston bzw. Ansage über die Sprachausgabe des Browsers, Vibration. „Rückgängig“ bleibt 5 Sekunden sichtbar und per Sprache auslösbar.

**Durchgehendes Zuhören im Training:** Aktiv, solange die App im Vordergrund ist und ein Training läuft, mit dauerhaft sichtbarem Mikrofonsymbol; ein Tippen pausiert es. Kein Aufzeichnen im Hintergrund oder bei gesperrtem Bildschirm. Audio verlässt das Gerät nie; nur der Text möglicher Befehle geht zur Auswertung an den Server. Während eigener Ansagen und Signaltöne wird nicht ausgewertet, damit die App sich nicht selbst hört. Um Akku zu sparen, läuft dauerhaft nur die leichte Sprachaktivitätserkennung, Whisper nur bei erkannter Sprache. Außerhalb des Trainings gilt die Sprechtaste.

**Benachrichtigung während der Pause:** Der Service Worker zeigt eine dauerhafte Benachrichtigung mit Restzeit, nächstem Satz und der Aktion „Satz abschließen“. Die Aktion schreibt den Satz in IndexedDB und in die Warteschlange, auch wenn die App im Hintergrund ist. Unterstützung je Plattform ist zu prüfen; wo sie fehlt, entfällt die Aktion.

**Qualitätssicherung:** Testkatalog mit gesprochenen Befehlsvarianten (Text und aufgezeichnete Beispiele mit Hintergrundgeräuschen), Messung von Erkennungsquote und Fehlerkennungen, Tests der Modellauswertung und der Rückfallregeln für alle Befehle in beiden Sprachen, Test des Vorfilters mit Studiogesprächen (nichts davon darf das Gerät verlassen), End-to-End-Test „Training nur per Sprache“. Metriken ohne Personenbezug: Anteil Sprachbefehle, Anteil Rückgängig nach Sprachbefehl, Anteil „Nicht verstanden“.

### 4.4 PWA

- Web-App-Manifest mit Name „Gymprint", Standalone-Anzeige, Hochformat bevorzugt, Themen- und Hintergrundfarbe aus den Design-Tokens, Icons inklusive maskierbarer Variante und Apple-Touch-Icon.
- Share Target für Plandateien (JSON): `POST /share-target`, der Service Worker legt die Datei im Cache `gp-share-target` ab und leitet auf `/plans?import=shared`, wo der Import-Dialog sie liest und den Cache leert (#63, ADR 0037). Ohne Service Worker leitet der Server nur weiter.
- Update-Hinweis mit Bestätigung, regelmäßige Prüfung auf neue Versionen.
- Installationshinweis für Android (beforeinstallprompt) und iOS (Anleitung).
- Standortabfrage über die Geolocation-Schnittstelle nur nach Zustimmung in der App und Freigabe im Browser, nur im Vordergrund.
- Wake Lock im aktiven Training, Vibration über die Vibrations-Schnittstelle, Spracheingabe über die Speech-Recognition-Schnittstelle, jeweils nur, wenn verfügbar.
- Kamera nur für den QR-Scan im Kontrahenten-Modus und für die Geräteerkennung per Foto (über das Dateifeld des Systems mit `capture`, 3.7.12a), jeweils nur nach Antippen und nur während der Aufnahme bzw. des Scans; ohne Kamera oder Freigabe Zahlencode. Benachrichtigungs-Aktionen für Reaktionen, wo unterstützt. Auf iOS setzt Web Push eine zum Home-Bildschirm hinzugefügte App voraus; die App weist im Kontrahenten-Modus darauf hin.

---

## 5. Nicht-funktionale technische Anforderungen

| ID | Anforderung |
|---|---|
| TNFA-00 | **Erfassung:** Satz abschließen bis zur sichtbaren Bestätigung unter 100 ms, Sprachbefehl bis zur Bestätigung unter 2,5 s nach Sprechende mit Auswertung durch das Sprachmodell, unter 1,5 s mit den Grundbefehlen offline. Das aktive Training wird mit höchster Priorität getestet (Unit, Befehlsauswertung, End-to-End, reale Geräte). |
| TNFA-01 | **Leistung Frontend:** Initiales JavaScript-Bundle unter 250 KB komprimiert, Largest Contentful Paint unter 2,5 s auf einem Mittelklasse-Smartphone über 4G, Interaction to Next Paint unter 200 ms. |
| TNFA-02 | **Leistung API:** 95 % der Lese-Anfragen unter 200 ms, Schreib-Anfragen unter 300 ms bei 100 gleichzeitigen Benutzern. |
| TNFA-03 | **KI-Last:** Parallelität des Agent-Executors entspricht den Ratenlimits des Anbieters. Wartende Läufe werden der Person mit Position angezeigt. Fällt der Anbieter aus, bleibt die übrige App uneingeschränkt nutzbar. |
| TNFA-04 | **Sicherheit:** OWASP ASVS Stufe 2 als Leitlinie, Content Security Policy ohne Inline-Skripte, HSTS, sichere Cookies, Abhängigkeitsprüfung im Build, keine Geheimnisse im Repository. |
| TNFA-05 | **Datenschutz:** Protokolle enthalten keine Trainings-, Ernährungs- oder Chatinhalte. Chatinhalte werden nicht zum Training von Modellen verwendet. Aufbewahrung von Agentenläufen und Debug-Daten höchstens 90 Tage, Konversationen bis zur Löschung durch die Person. |
| TNFA-06 | **Beobachtbarkeit:** Health-, Metrics- und Prometheus-Endpunkte (Spring Boot Actuator), strukturierte JSON-Logs mit Korrelations-ID, eigene Metriken für Agentenläufe (Dauer, Iterationen, Fehler, Token) und Push-Versand. |
| TNFA-07 | **Testabdeckung:** Fachlogik und Agenten-Bausteine mindestens 80 % Zeilenabdeckung. |
| TNFA-08 | **Portierbarkeit:** Betrieb als Container. Keine Abhängigkeit von einem bestimmten Cloud-Anbieter. |
| TNFA-09 | **Wartbarkeit:** Liquibase-Changelogs und Design-Tokens sind die zentralen, versionierten Quellen. Es gibt keinen generierten Anwendungscode, der neu erzeugbar bleiben muss (E-72). |
| TNFA-10 | **Barrierefreiheit:** Automatische Prüfung (axe) in den End-to-End-Tests. |
| TNFA-11 | **Programmvorschläge:** Ein Vorschlag ist bei Standardlast innerhalb von 2 Minuten nach dem Auslöser fertig (manuell angefordert) bzw. bis 7 Uhr Ortszeit (nächtlich geplant). |
| TNFA-12 | **Erklärbarkeit:** Jede Begründung in einem Vorschlag muss sich auf gespeicherte Fakten der Grundlage zurückführen lassen. Stichproben werden in Tests gegen die Momentaufnahme geprüft. |
| TNFA-13 | **Herstellerabfrage (Ausbaustufe 2):** Eine Abfrage beeinträchtigt den Betrieb nicht (eigener Thread-Pool, niedrige Priorität). Fehlerhafte Quellen werden nach drei Fehlschlägen in Folge pausiert und gemeldet. |
| TNFA-14 | **Einfachheit der Pflege:** Ein Gerät lässt sich auf dem Smartphone mit höchstens drei Eingaben hinzufügen (Suche, Auswahl, Speichern), sofern ein Herstellermodell vorliegt. Bestätigen kostet genau ein Tippen. |
| TNFA-15 | **Kontrahenten-Mitteilungen:** Push einer Mitteilung „Training gestartet“ oder einer Reaktion innerhalb von 10 Sekunden nach dem Eingang auf dem Server (95 %), Bestleistungen nach dem Sammelfenster. Kein Ereignis darf doppelt zugestellt werden; Tests für Idempotenz, Nachmeldung, Ruhezeit, Stummschaltung, Beenden, Blockieren und für die Zugriffsprüfung gegenüber Dritten. |

Nachweis (#126, ADR 0099): Lastprofil, Lasttest-Suite (`tools/loadtest/`) und Ergebnisse in `docs/betrieb/leistung.md`. TNFA-01 misst zusätzlich der Betrieb: Die App meldet LCP, INP und CLS anonym an `POST /api/public/vitals`; der Server führt daraus nur Histogramme je Bereich und Geräteklasse (`gymprint.web.vitals.*`), ohne Person und ohne einzelne Werte.

---

## 6. Entwicklungs- und Lieferprozess

- Branch-Modell: Entwicklung auf `develop`, Abnahme auf `qs` (Testumgebung), Releases auf `main`; Übergänge per Pull Request `develop` → `qs` → `main` (ADR 0111).
- CI prüft nur diese beiden Pull Requests (`develop` → `qs`, `qs` → `main`) oder von Hand, nicht jeden Pull Request und keine Pushes; nach dem Merge nach `qs` folgt nur die Auslieferung auf staging (ADR 0111). Ausnahme: Die nativen Apps prüft ein eigener Workflow in jedem Pull Request, der `mobile/` ändert (ADR 0130).
- CI (GitHub Actions): Build, Backend-Tests mit Testcontainers, Frontend-Tests, Lint, End-to-End-Tests, Abhängigkeits- und Containerprüfung, Container-Image bauen und in eine Registry übertragen.
- Lokale Entwicklung: Docker Compose (`compose.yaml`) für PostgreSQL und einen lokalen Keycloak, der den zentralen ersetzt. Für den Agenten wird in Tests ein Platzhalter-Modell verwendet (aufgezeichnete Antworten); echte Anbieteraufrufe nur in gesonderten Integrationstests mit eigenem Schlüssel.
- Lieferkette: Paketinstallation nur mit gesperrter Lockdatei, Abhängigkeits- und Containerprüfung, SBOM je Release, signierte Container-Images.
- Versionsnummer der App sichtbar in den Einstellungen.

---

## 7. Erkenntnisse und Konsequenzen (Zusammenfassung)

| Erkenntnis | Konsequenz für Gymprint |
|---|---|
| Kleine Modelle rufen Werkzeuge unzuverlässig auf und schreiben Pläne als Text. | Deterministische Weiche für Planwünsche und Planerzeugung mit Schema-Grammatik. |
| Modelle erfinden Übungen. | Übungs-IDs im Schema als Aufzählung erlaubter Kandidaten. |
| Unausgewogene Pläne. | Positionen reihum an Zielmuskeln binden. |
| Details gehen zwischen Nachricht und Werkzeugargument verloren. | Originalnachricht immer an die Planerzeugung mitgeben. |
| Modelle wiederholen identische Werkzeugaufrufe. | Erkennung von Doppelaufrufen mit Hinweis und Abbruch. |
| Kontextfenster läuft über. | Zeichen- bzw. Tokenbudget, kompakte Werkzeugergebnisse. |
| Native Tool-Formate unterscheiden sich je Modell. | Fallback auf Textprotokoll mit toleranter Auswertung. |
| Debug-Ausgaben verwirren das Modell, wenn sie im Verlauf landen. | Debug getrennt speichern, nie zurückspielen. |
| Modell-Download im Browser ist groß und langsam. | Inferenz auf dem Server, Endgerät lädt nichts. |
| Modellwechsel über eine Datei im Repository. | Konfiguration im Admin-Bereich mit Verbindungstest. |
| Übungsdaten waren uneinheitlich (Deutsch/Englisch gemischt, Tippfehler in IDs). | Normierte englische Werte, mehrsprachige Anzeige, stabile Slug-IDs. |
| Gleichzeitiges Laden des Modells verursachte Cache-Fehler. | Serverseitig ein Lauf pro Benutzer und begrenzter Executor. |
| Zuletzt verwendete Gewichte vorzubelegen spart viel Eingabe. | Beibehalten, serverseitig berechnet und offline gespiegelt. |
| Erinnerungen ohne Server funktionieren nur bei offenem Tab. | Web Push mit Scheduler. |
| HashRouter war nur wegen GitHub Pages nötig. | Echte Pfade, Weiterleitung durch den Server. |
| Das Modell ist gut im Formulieren, schlecht im Einhalten von Regeln. | Bei Programmvorschlägen entscheidet die Fachlogik über Kandidaten, Grenzen und Gewichte; das Modell wählt im Schema aus und erklärt. |
