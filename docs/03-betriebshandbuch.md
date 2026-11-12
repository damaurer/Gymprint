# Gymprint – Betriebshandbuch

| Feld | Inhalt |
|---|---|
| Dokument | Betriebshandbuch (Bedienung und Betrieb) |
| Stand | 12.11.2026, Entwurf 0.1 (Planungsstand, vor Implementierung) |
| Zielgruppen | Teil A: Sportler und Administratoren. Teil B: Betreiber. |

Das Handbuch beschreibt den geplanten Soll-Zustand. Es wird mit der Implementierung fortgeschrieben.

---

# Teil A – Funktionen und Bedienung

## A1. Erste Schritte

### A1.1 Aufrufen und installieren

1. Gymprint im Browser unter der Adresse des Betreibers öffnen.
2. **Android (Chrome, Edge):** Es erscheint der Hinweis „Gymprint installieren". „Installieren" tippen. Die App liegt danach auf dem Startbildschirm.
3. **iPhone/iPad (Safari):** Der Hinweis erklärt den Weg: auf „Teilen" tippen, dann „Zum Home-Bildschirm". Erst nach der Installation sind Push-Benachrichtigungen unter iOS möglich.
4. **Desktop:** Über das Installationssymbol in der Adressleiste oder einfach im Browser nutzen.

Der Hinweis lässt sich mit „Nicht jetzt" schließen und erscheint dann vorerst nicht wieder.

### A1.2 Registrieren und anmelden

1. Auf der Startseite „Anmelden" wählen. Es öffnet sich die Gymprint-Anmeldeseite (bereitgestellt durch Keycloak).
2. Neue Personen wählen „Registrieren", geben Name, E-Mail und Passwort ein und bestätigen die E-Mail über den zugesandten Link.
3. Falls freigeschaltet, ist die Anmeldung auch über externe Konten (z. B. Google) möglich.
4. „Angemeldet bleiben" sorgt dafür, dass man im Studio nicht erneut ein Passwort eingeben muss.
5. **Passwort vergessen:** Auf der Anmeldeseite „Passwort vergessen" wählen und dem Link in der E-Mail folgen.

### A1.3 Datenschutzhinweise bestätigen

Beim ersten Start erscheinen die Datenschutzhinweise. Sie erklären, dass die Daten auf dem Server des Betreibers gespeichert werden, dass der KI-Trainer auf dem Server arbeitet und dass Erinnerungen optional sind. Das Häkchen „Ich habe die Hinweise gelesen" setzen und „Bestätigen & fortfahren" wählen. Bei „Ablehnen" kann die App nicht genutzt werden. Werden die Hinweise geändert, erscheinen sie erneut.

### A1.4 Aufbau der Oberfläche

- **Smartphone:** Unten eine Navigationsleiste mit Home, Pläne, KI-Trainer (Mitte), Ernährung und Einstellungen. Oben eine schlanke Kopfzeile mit Titel und Zurück-Pfeil.
- **Tablet und Desktop:** Die Navigation wandert in eine Seitenleiste links, Inhalte werden in mehreren Spalten angezeigt.
- **KI-Schaltfläche:** Leuchtet **blau**, während der Trainer arbeitet, **rot** bei einem Fehler und **gelb**, wenn eine Aktion nötig ist (z. B. Trainer deaktiviert oder Kontingent erschöpft).
- **Offline-Banner:** Ein schmaler Hinweis oben zeigt an, dass keine Verbindung besteht. Angezeigte Daten können dann veraltet sein.

## A2. Dashboard (Home)

- **Tageswerte:** Gesamtvolumen, Trainingsdauer und Satzanzahl von heute.
- **Streak:** Anzahl Tage in Folge mit mindestens einem abgeschlossenen Training.
- **Wochenaktivität:** Balken für die letzten 7 Tage.
- **Workout starten:** Startet den vorgeschlagenen Plan. Die letzten Gewichte sind vorgeladen. „Anderen Plan starten" öffnet die Planauswahl. Ohne Plan heißt die Schaltfläche „Ersten Plan erstellen".
- **Aktives Training:** Läuft bereits ein Training, erscheint eine Karte, die direkt zurück ins Training führt.
- **Letzte Einheiten:** Die drei letzten Trainings. Antippen öffnet die Details, „Verlauf" die gesamte Historie.
- **Meine Pläne:** Kurzliste mit Startknopf, „Alle anzeigen" öffnet die Planübersicht.

## A3. Trainingspläne

### A3.1 Übersicht

Unter „Pläne" stehen alle eigenen Pläne mit Tags, Übungsanzahl und geschätzter Dauer. Das Suchfeld filtert nach Namen. Vom KI-Trainer erstellte Pläne tragen die Kennzeichnung „KI Plan".

Aktionen pro Plan (über das Menü der Karte): Starten, Bearbeiten, Duplizieren, Teilen, Exportieren, Löschen.

### A3.2 Plan anlegen

1. „Neuer Plan" wählen.
2. **Schritt 1 – Plan-Info:** Planname eingeben (Pflicht), optional Beschreibung, Tags auswählen (Kraft, Hypertrophie, Ausdauer, Mobilität, Ganzkörper, Oberkörper, Unterkörper, Push, Pull, Beine).
3. **Schritt 2 – Übungen:** Wird erst freigeschaltet, wenn ein Name eingetragen ist. „Übung hinzufügen" öffnet die Auswahl mit Suche und Filtern nach Muskelgruppe und Equipment. Mehrere Übungen können nacheinander angetippt werden.
4. Reihenfolge per Ziehgriff (Touch) oder Pfeiltasten ändern, Übungen über „Entfernen" löschen.
5. Jede Übung antippen, um die Sätze zu konfigurieren (siehe A4).
6. „Plan speichern". Die geschätzte Dauer berechnet sich automatisch.

### A3.3 Plan bearbeiten, duplizieren, löschen

- Bearbeiten funktioniert wie das Anlegen. Haben zwei Geräte gleichzeitig denselben Plan geändert, weist die App darauf hin und zeigt den neueren Stand.
- Duplizieren erzeugt eine Kopie mit dem Zusatz „(Kopie)".
- Löschen verlangt eine Bestätigung. Bereits absolvierte Trainings bleiben in der Historie.

### A3.4 Plan teilen und importieren

- **Teilen per Link:** „Teilen" erzeugt einen Link und öffnet das Teilen-Menü des Geräts. Wer den Link öffnet und angemeldet ist, sieht eine Vorschau und kann den Plan als Kopie übernehmen. Eigene Übungen des Plans werden mitkopiert. Unter „Geteilte Links" lässt sich ein Link jederzeit widerrufen.
- **Datei exportieren:** Speichert den Plan als JSON-Datei.
- **Datei importieren:** „Plan importieren" wählen und eine Gymprint- oder LOCALlift-Plandatei auswählen. Auf dem Smartphone kann eine Plandatei auch aus einer anderen App über „Teilen" direkt an Gymprint geschickt werden. Ungültige Dateien werden mit „Ungültige Datei" abgelehnt.

## A4. Übungs-Konfigurator

- Für jede Übung im Plan werden die Sätze festgelegt: **Gewicht** (bei Körpergewichtsübungen „Zusatzgewicht"), **Wiederholungen** und **Pause in Sekunden**.
- „Satz hinzufügen" kopiert die Werte des letzten Satzes. Sätze lassen sich einzeln entfernen.
- **Insight:** Zeigt das zuletzt verwendete Gewicht, das beste Set und den Volumentrend der Übung aus der eigenen Historie.
- Die Übungsbeschreibung ist über „Info" abrufbar.
- „Konfiguration speichern" übernimmt die Werte in den Plan.

## A5. Aktives Training

### A5.1 Ablauf

1. Training über das Dashboard oder die Planübersicht starten. Läuft schon ein Training, fragt die App, ob es fortgesetzt oder verworfen werden soll.
2. Oben stehen Planname, laufende Gesamtzeit und der Fortschrittsbalken.
3. Die aktuelle Übung ist aufgeklappt und zeigt den aktiven Satz mit Zielwerten in großer Schrift.
4. Gewicht und Wiederholungen über die großen Plus- und Minus-Schaltflächen anpassen oder direkt antippen und eintippen.
5. **„Satz abschließen"** speichert den Satz. Der **Pausen-Timer** startet automatisch. „Überspringen" beendet die Pause, „+30 s" verlängert sie. Zum Pausenende vibriert das Gerät (falls aktiviert).
6. Sind alle Sätze einer Übung erledigt, springt die App zur nächsten Übung. Andere Übungen lassen sich jederzeit aufklappen.
7. Optional: Übung überspringen oder spontan eine Übung hinzufügen.
8. Während des Trainings bleibt der Bildschirm eingeschaltet, sofern das Gerät es erlaubt.

### A5.2 Beenden oder abbrechen

- **„Beenden"** zeigt eine Zusammenfassung (Sätze, Dauer). „Training speichern" legt die Einheit in der Historie ab, es erscheint eine Benachrichtigung, und die Detailansicht öffnet sich. „Weitertrainieren" kehrt zurück.
- **„Training abbrechen"** warnt, dass alle Fortschritte verloren gehen. Nach „Ja, abbrechen" wird nichts gespeichert.

### A5.3 Training ohne Internet

Das Training funktioniert vollständig ohne Verbindung. Jeder Satz wird sofort auf dem Gerät gesichert. Ein kleines Symbol zeigt an, wie viele Änderungen noch nicht übertragen sind. Sobald wieder Empfang besteht, überträgt die App alles automatisch. Auch das Beenden eines Trainings funktioniert offline. Die App darf dabei geschlossen werden; die Daten bleiben erhalten und werden beim nächsten Öffnen übertragen.

### A5.4 Gerät wechseln

Wurde der letzte Stand übertragen, kann ein laufendes Training auf einem anderen angemeldeten Gerät über die Karte „Aktives Training" fortgesetzt werden.

## A6. Trainingshistorie

- Liste aller Einheiten, nach Monaten gruppiert, mit Datum, Planname, Dauer, Volumen und Satzanzahl.
- Antippen zeigt alle Übungen mit jedem protokollierten Satz, Volumen und bestem Set.
- Über das Menü lässt sich eine Einheit korrigieren (z. B. falsches Gewicht) oder löschen.
- **Fortschritt:** In der Übungsansicht zeigt ein Verlauf das beste Gewicht und das Volumen über die Zeit.

## A7. Übungsbibliothek

- Erreichbar über Einstellungen → „Übungen" oder bei der Übungsauswahl im Plan.
- Suche nach Namen, Filter nach Muskelgruppe, Equipment und Schwierigkeit.
- **Globale Übungen** (gekennzeichnet) werden vom Betreiber gepflegt und können nicht verändert werden. „Als eigene Variante kopieren" legt eine bearbeitbare Kopie an.
- **Neue Übung:** Name, Kategorie, Equipment, Muskelgruppen, Tags (kommagetrennt) und Beschreibung eingeben. „Beschreibung generieren" lässt den KI-Trainer einen Vorschlag schreiben (nur online und bei aktiviertem Trainer).
- **Löschen:** Nur eigene Übungen, die in keinem Plan verwendet werden. Andernfalls erscheint „Diese Übung wird in einem Plan verwendet."

## A8. Ernährung

- **Tagesansicht:** Verbleibende Kalorien, Fortschritt bei Protein, Kohlenhydraten und Fett, Wasserstand.
- **Eintrag hinzufügen:** Bezeichnung (z. B. „Hähnchenbrust"), Kalorien, Protein, Kohlenhydrate, Fett und Mahlzeit (Frühstück, Mittagessen, Abendessen, Snack) eingeben und speichern. Funktioniert auch offline.
- **Tages-Timeline:** Einträge nach Mahlzeiten. Antippen zum Bearbeiten, Wischen oder Menü zum Löschen.
- **Wasser:** Schnelltasten fügen feste Mengen hinzu.
- **Ziele anpassen:** Kalorien, Makronährstoffe und Wasser als Tagesziele festlegen.
- **Verlauf:** Zwischen Tagen wechseln und vergangene Tage einsehen.

## A9. KI-Trainer

### A9.1 Nutzung

- Über die mittlere Schaltfläche der Navigation den Chat öffnen.
- Frei schreiben oder eine **Schnellaktion** wählen: „Plan analysieren", „Trainingstipp", „Regeneration", „Neuer Plan".
- Das Mikrofonsymbol startet die Spracheingabe (wenn der Browser es unterstützt).
- Die Antwort erscheint fortlaufend. Ausgeführte Aktionen erscheinen als Chips, z. B. „Trainingsplan erstellt", „Trainingsverlauf gelesen", „Übung hinzugefügt", jeweils mit Erfolg oder Fehler.

### A9.2 Was der Trainer kann

- Fragen zu Technik, Trainingshäufigkeit, Satz- und Wiederholungszahlen, Regeneration, Ernährung und Motivation beantworten.
- Trainingspläne erstellen und speichern, z. B. „Erstelle mir einen Push-Tag für Muskelaufbau mit Kurzhanteln" oder „Mach mir einen Ganzkörperplan für Anfänger zu Hause". Für „Push/Pull/Beine" entstehen drei Pläne.
- Die eigene Historie analysieren und Feedback geben.
- Einem vorhandenen Plan eine Übung hinzufügen.
- Die Ernährung der letzten Tage zusammenfassen.

Der Trainer stellt keine medizinischen Diagnosen und erfindet keine Daten. Er verwendet nur Übungen aus der eigenen Bibliothek.

### A9.3 Hintergrundverarbeitung

Die Antwort entsteht auf dem Server. Man kann den Chat verlassen oder die App schließen. Ist die Antwort fertig, erscheint in der App ein Hinweis „KI hat geantwortet" bzw. eine Push-Benachrichtigung. Der Verlauf ist auf allen Geräten sichtbar. „Chat leeren" löscht die Konversation.

### A9.4 Grenzen

- Ohne Internet ist der Chat gesperrt.
- Es läuft immer nur eine Anfrage gleichzeitig. Bei hoher Auslastung zeigt die App eine Warteposition.
- Ein Tageskontingent begrenzt die Anzahl Anfragen. Ist es erschöpft, leuchtet die Schaltfläche gelb und ein Hinweis nennt den Zeitpunkt der Rücksetzung.
- In den Einstellungen lässt sich der Trainer abschalten. Dann werden keine Daten an das Sprachmodell gegeben.

## A10. Erinnerungen und Benachrichtigungen

1. Einstellungen → „Erinnerungen". Beim ersten Mal „Benachrichtigungen aktivieren" und die Browser-Abfrage erlauben.
2. Uhrzeit wählen und Wochentage (Mo bis So) markieren.
3. Die Erinnerung kommt auch bei geschlossener App, in der eigenen Zeitzone. Antippen öffnet Gymprint.
4. „Test senden" prüft die Zustellung.
5. Ist die Erlaubnis blockiert, zeigt die App, wo sie in den Browser- bzw. Systemeinstellungen freigegeben wird.
6. Unter „Geräte" sind alle Geräte mit Benachrichtigungen aufgeführt und einzeln entfernbar.

Nach jedem beendeten Training erscheint außerdem eine Benachrichtigung mit Planname, Dauer und Satzanzahl.

## A11. Einstellungen

| Einstellung | Wirkung |
|---|---|
| Gewichtseinheit | kg oder lbs für alle Anzeigen |
| Sprache | Deutsch oder Englisch |
| Design | Dunkel, Hell oder wie System |
| Vibration | Haptisches Feedback an oder aus (gilt pro Gerät) |
| KI-Trainer | An oder aus, Erklärung der Fähigkeiten und Statusfarben |
| Erinnerungen | siehe A10 |
| Übungen | Übungsbibliothek verwalten (siehe A7) |
| Daten exportieren | Lädt alle eigenen Daten als JSON-Datei herunter |
| Daten importieren | Gymprint- oder LOCALlift-Sicherung auswählen. Eine Vorschau zeigt, was übernommen wird. Mehrfaches Importieren erzeugt keine Duplikate. |
| Statistik | Anzahl Einheiten, Pläne und eigene Übungen |
| Geräte | Geräte mit Offline-Daten und Benachrichtigungen |
| Feedback & Probleme | Öffnet die GitHub-Issues-Seite. „Nicht mehr anzeigen" springt künftig direkt dorthin. |
| Datenschutzhinweise | Hinweise erneut lesen |
| Konto | Profil bei Keycloak bearbeiten (Name, Passwort, zweiter Faktor), Abmelden |
| Konto löschen | Löscht alle Daten und das Konto nach doppelter Bestätigung unwiderruflich |

### A11.1 Umzug von LOCALlift

1. In LOCALlift unter Einstellungen „Daten exportieren" wählen und die JSON-Datei speichern.
2. In Gymprint anmelden, Einstellungen → „Daten importieren" und die Datei wählen.
3. Die Vorschau prüfen und „Importieren" bestätigen. Übungen werden der Bibliothek zugeordnet, unbekannte als eigene Übungen angelegt.

## A12. App-Updates

Steht eine neue Version bereit, erscheint „Neue Version verfügbar – Jetzt aktualisieren". Die App lädt danach neu. Noch nicht übertragene Trainingsdaten bleiben erhalten.

## A13. Administration (nur Administratoren)

Erreichbar über Einstellungen → „Administration".

| Bereich | Funktion |
|---|---|
| Übungsbibliothek | Globale Übungen anlegen, ändern, deaktivieren. Import einer versionierten Übungsdatei mit Vorschau (neu, geändert, deaktiviert). |
| KI-Konfiguration | Endpunkt, Modellname, Kontextgröße, Temperatur, maximale Iterationen, Tageskontingent, Parallelität, Debug-Freigabe. „Verbindung testen" prüft Erreichbarkeit, Werkzeugaufrufe und JSON-Schema-Unterstützung. Erst danach kann aktiviert werden. |
| Debug-Ansicht | Bei Freigabe zeigt der Chat für Administratoren rohe Modellausgaben, Werkzeugaufrufe und Ergebnisse. |
| Datenschutzhinweise | Neue Version anlegen (Deutsch, Englisch). Mit Aktivierung müssen alle Personen erneut zustimmen. |
| Kennzahlen | Aktive Konten, KI-Anfragen pro Tag, Fehlerquote, Push-Zustellquote. Keine personenbezogenen Inhalte. |
| Betrieb | JHipster-Ansichten: Gesundheit, Metriken, Konfiguration, Log-Level zur Laufzeit. |
| Benutzer | Sperren, Rollen vergeben und Passwörter zurücksetzen erfolgen in der Keycloak-Administrationskonsole (Link). |

---

# Teil B – Betrieb

## B1. Systemlandschaft

| Komponente | Rolle | Erreichbarkeit |
|---|---|---|
| Reverse Proxy | TLS, Weiterleitung, Sicherheitsheader | öffentlich (Port 443) |
| Gymprint (Container) | Anwendung, API, PWA, Agent, Scheduler | nur über Proxy |
| Keycloak (Container) | Anmeldung und Benutzer | Login-Pfade öffentlich über Proxy, Admin-Konsole nur intern oder per IP-Freigabe |
| PostgreSQL | Daten für Gymprint (Datenbank `gymprint`) und Keycloak (Datenbank `keycloak`) | nur intern |
| LLM-Inferenzdienst | Sprachmodell | nur intern |
| Monitoring | Prometheus, Grafana, Log-Sammlung | intern |

Empfohlene Domains: `gymprint.<domain>` für die App, `auth.<domain>` für Keycloak.

## B2. Systemvoraussetzungen

| Komponente | Mindestausstattung (bis ca. 500 aktive Personen) |
|---|---|
| Gymprint | 2 vCPU, 2 GB RAM, Java 21 im Container |
| Keycloak | 1 vCPU, 1 GB RAM |
| PostgreSQL | 2 vCPU, 4 GB RAM, 50 GB SSD, Version 16 oder neuer |
| LLM-Dienst | GPU mit mindestens 16 GB Speicher für ein Modell mit 3 bis 8 Mrd. Parametern. Ohne GPU nur für Entwicklung oder sehr geringe Last (kleines Modell, z. B. 1,2 Mrd. Parameter, quantisiert). |
| Betriebssystem | Linux mit Container-Laufzeit (Docker oder Kubernetes) |

## B3. Installation

1. **Datenbank:** PostgreSQL bereitstellen, Datenbanken `gymprint` und `keycloak` mit je eigenem Benutzer anlegen. Die Erweiterung `pg_trgm` in `gymprint` aktivieren (wird auch von Liquibase angelegt, falls Rechte vorhanden).
2. **Keycloak:** Container starten, an die Datenbank `keycloak` anbinden, den Realm `gymprint` aus der versionierten Realm-Exportdatei des Repositories importieren. Darin enthalten: Clients `gymprint-web` und `gymprint-admin-client`, Rollen `ROLE_USER` und `ROLE_ADMIN`, Standardrolle, Mapper, Theme, Passwortrichtlinie, Brute-Force-Schutz.
3. **Client-Geheimnisse:** In Keycloak neue Secrets für beide Clients erzeugen und in den Geheimnisspeicher des Betriebs übernehmen.
4. **E-Mail:** SMTP-Server im Realm eintragen (für Verifizierung und Passwort vergessen).
5. **LLM-Dienst:** Inferenzdienst mit dem gewählten Modell starten, OpenAI-kompatible Schnittstelle im internen Netz freigeben.
6. **VAPID-Schlüssel** für Web Push einmalig erzeugen und sicher ablegen.
7. **Gymprint:** Container mit der Konfiguration aus B4 starten. Beim ersten Start legt Liquibase das Schema an und lädt die Übungsbibliothek.
8. **Reverse Proxy:** TLS-Zertifikate (z. B. Let's Encrypt), Weiterleitung, HSTS. Für Server-Sent Events Pufferung auf dem Pfad des KI-Ereignisstroms abschalten und Lese-Zeitlimit auf mindestens 5 Minuten setzen.
9. **Ersten Administrator** in Keycloak anlegen und ihm `ROLE_ADMIN` zuweisen.
10. **Abnahme:** Gesundheitsendpunkt prüfen, Login testen, KI-Verbindungstest im Admin-Bereich, Testbenachrichtigung senden.

## B4. Konfiguration

Alle Werte werden über Umgebungsvariablen bzw. den Geheimnisspeicher gesetzt, nie im Repository.

| Bereich | Parameter | Beschreibung |
|---|---|---|
| Profil | Spring-Profil | `prod` im Betrieb |
| Datenbank | URL, Benutzer, Passwort | Verbindung zu `gymprint` |
| Datenbank | Pool-Größe | Startwert 20 |
| OIDC | Issuer-URI | Realm-URL von Keycloak |
| OIDC | Client-ID, Client-Secret | `gymprint-web` |
| Keycloak-Admin | Client-ID, Client-Secret | `gymprint-admin-client` für Kontolöschung |
| Sitzung | Lebensdauer | an Keycloak-SSO angelehnt, z. B. 30 Tage bei „Angemeldet bleiben" |
| KI | Endpunkt, Modell | Startwerte; danach über Admin-Bereich änderbar |
| KI | Parallelität | gleichzeitige Agentenläufe gesamt |
| KI | Zeitlimit pro Lauf | Startwert 120 Sekunden |
| KI | Tageskontingent | Läufe pro Person und Tag |
| KI | API-Schlüssel | nur bei externem Anbieter, nach Freigabe |
| Push | VAPID Public Key, Private Key, Kontakt | Kontakt-Adresse des Betreibers |
| Erinnerungen | Scheduler aktiv | auf genau einer Instanz oder mit Datenbanksperre |
| Feedback | URL der Issue-Seite | Link in den Einstellungen |
| Logging | Log-Level, JSON-Ausgabe | `INFO`, JSON im Betrieb |
| Aufbewahrung | Tage für Agentenläufe, Debug-Daten, Idempotenzschlüssel | 90, 90, 30 |

## B5. Start, Stopp und Updates

- **Start-Reihenfolge:** PostgreSQL, Keycloak, LLM-Dienst, Gymprint, Proxy. Gymprint wartet beim Start auf Datenbank und Issuer-Erreichbarkeit.
- **Stopp:** Gymprint fährt geordnet herunter, laufende Agentenläufe werden als „abgebrochen" markiert und können von der Person neu angestoßen werden.
- **Update der Anwendung:**
  1. Release-Hinweise lesen (Schema- und Konfigurationsänderungen).
  2. Datenbanksicherung erstellen (B7).
  3. Neues Image ausrollen. Liquibase führt Schemaänderungen beim Start aus.
  4. Gesundheitsendpunkt und Smoke-Test prüfen.
  5. Clients erhalten den Update-Hinweis automatisch über den Service Worker.
- **Rollback:** Vorheriges Image starten. Liquibase-Änderungen sind abwärtskompatibel zu gestalten (zuerst erweitern, später aufräumen), damit ein Rollback ohne Datenbankrücksicherung möglich ist. Andernfalls Sicherung zurückspielen.
- **Keycloak-Update:** Nach Herstelleranleitung, vorher Sicherung der Keycloak-Datenbank. Theme auf Kompatibilität prüfen.
- **Modellwechsel:** Neues Modell im Inferenzdienst bereitstellen, im Admin-Bereich eintragen, Verbindungstest, aktivieren. Kein Neustart von Gymprint nötig.
- **Übungsbibliothek aktualisieren:** Neue Datei im Admin-Bereich importieren, Vorschau prüfen, bestätigen. Clients laden die neue Version automatisch.

## B6. Überwachung

| Prüfpunkt | Quelle | Schwellwert für Alarm |
|---|---|---|
| Anwendung erreichbar | Health-Endpunkt (Liveness, Readiness) | 2 Fehlversuche in Folge |
| Datenbank | Health-Indikator, Verbindungs-Pool | Pool-Auslastung über 80 % |
| Keycloak | Health-Endpunkt, Login-Fehlerrate | Fehlerrate über 5 % |
| API-Latenz | Metriken (p95) | über 500 ms für 5 Minuten |
| Fehlerrate API | HTTP 5xx | über 1 % für 5 Minuten |
| KI-Läufe | eigene Metriken (Dauer, Fehler, Warteschlange) | Fehlerquote über 10 %, Wartezeit über 60 s |
| LLM-Dienst | Erreichbarkeit, GPU-Auslastung | nicht erreichbar oder Speicher voll |
| Push-Versand | eigene Metriken | Zustellquote unter 90 % |
| Sync-Fehler | eigene Metriken | Anstieg abgelehnter Operationen |
| Speicherplatz | Datenbank-Volume | über 80 % |
| Zertifikate | Proxy | Ablauf in weniger als 14 Tagen |

Logs werden zentral gesammelt. Sie enthalten Korrelations-IDs, aber keine Trainings-, Ernährungs- oder Chatinhalte.

## B7. Datensicherung und Wiederherstellung

| Was | Wie | Häufigkeit | Aufbewahrung |
|---|---|---|---|
| Datenbank `gymprint` | Vollsicherung plus kontinuierliche WAL-Archivierung (Point-in-Time-Recovery) | täglich voll, WAL laufend | 30 Tage |
| Datenbank `keycloak` | Vollsicherung | täglich | 30 Tage |
| Konfiguration und Geheimnisse | im Geheimnisspeicher versioniert | bei Änderung | dauerhaft |
| Realm-Export | aus Keycloak exportieren und im Repository versionieren (ohne Geheimnisse) | bei Änderung | dauerhaft |

- Sicherungen verschlüsselt und an einem zweiten Standort innerhalb der EU ablegen.
- Wiederherstellung quartalsweise auf einer Testumgebung üben.
- **Zielwerte:** Datenverlust höchstens 15 Minuten (RPO), Wiederanlauf innerhalb von 4 Stunden (RTO).
- Offline-Daten auf den Geräten sind keine Sicherung; sie werden bei der nächsten Verbindung übertragen.

## B8. Datenschutz im Betrieb

- **Auskunft:** Personen nutzen „Daten exportieren". Für Anfragen auf anderem Weg erzeugt ein Administrator den Export im Namen der Person nach Identitätsprüfung.
- **Löschung:** Personen nutzen „Konto löschen". Gelöschte Daten verschwinden aus Sicherungen nach Ablauf der Aufbewahrungsfrist.
- **Aufbewahrung:** Automatische Bereinigung von Agentenläufen, Debug-Daten, Idempotenzschlüsseln und versendeten Erinnerungen nach den konfigurierten Fristen.
- **KI:** Der selbst betriebene LLM-Dienst speichert keine Anfragen. Bei Einsatz eines externen Anbieters sind Auftragsverarbeitungsvertrag, EU-Datenhaltung und Ausschluss der Nutzung für Modelltraining sicherzustellen und die Datenschutzhinweise anzupassen (neue Version).
- **Zugriff:** Administratoren der Anwendung haben keine Sicht auf Fachdaten. Direkter Datenbankzugriff ist auf benannte Betreiber beschränkt und wird protokolliert.

## B9. Sicherheit im Betrieb

- Abhängigkeits- und Image-Prüfung bei jedem Build, kritische Lücken innerhalb von 7 Tagen beheben.
- Client-Secrets und VAPID-Schlüssel jährlich oder bei Verdacht rotieren. Beim Rotieren der VAPID-Schlüssel müssen sich alle Geräte neu für Push registrieren (geschieht beim nächsten App-Start automatisch).
- Keycloak-Admin-Konsole nicht öffentlich erreichbar, Administratoren mit zweitem Faktor.
- Rate-Limits am Proxy für Login und API, zusätzlich KI-Kontingente in der Anwendung.
- Content Security Policy, HSTS, X-Content-Type-Options und Referrer-Policy am Proxy oder in der Anwendung setzen.

## B10. Störungsbehebung

| Symptom | Mögliche Ursache | Maßnahme |
|---|---|---|
| Login-Schleife oder „Invalid redirect" | Redirect-URI oder Issuer stimmt nicht mit der Domain überein | Client-Einstellungen in Keycloak und Issuer-URI in Gymprint prüfen, Proxy-Header (Forwarded) prüfen |
| Nach Login „Zugriff verweigert" | Rolle `ROLE_USER` fehlt oder Mapper fehlt | Standardrolle und Rollen-Mapper im Realm prüfen |
| KI-Schaltfläche dauerhaft rot | LLM-Dienst nicht erreichbar oder Modell nicht geladen | Health des Inferenzdienstes, Verbindungstest im Admin-Bereich |
| KI-Antworten brechen nach Sekunden ab | Proxy puffert oder hat kurzes Zeitlimit für SSE | Pufferung abschalten, Lese-Zeitlimit erhöhen |
| Pläne werden als Text statt gespeichert geliefert | Modell ohne Tool- oder Schema-Unterstützung | Verbindungstest, geeignetes Modell wählen, Debug-Ansicht prüfen |
| Lange Wartezeiten beim Trainer | Parallelität zu gering oder GPU ausgelastet | Parallelität anpassen, Kontingente senken, Kapazität erhöhen |
| Keine Erinnerungen | Push-Erlaubnis fehlt, Abonnement abgelaufen, VAPID falsch, Scheduler inaktiv | Testbenachrichtigung, Logs des Versands, Scheduler-Status |
| Erinnerung zur falschen Uhrzeit | Zeitzone im Profil falsch | Zeitzone in den Einstellungen der Person prüfen |
| iOS erhält keine Push-Nachrichten | App nicht auf dem Home-Bildschirm installiert oder iOS zu alt | Installation über „Zum Home-Bildschirm", iOS 16.4 oder neuer |
| „Nicht übertragene Änderungen" bleiben stehen | Sitzung abgelaufen oder Server lehnt Operation ab | Neu anmelden; bei Ablehnung Sync-Metriken und Logs (Korrelations-ID) prüfen |
| Import meldet Konflikte | Daten bereits vorhanden oder ungültiges Format | Vorschau lesen, LOCALlift-Version des Exports prüfen |
| App zeigt alte Version | Service Worker noch nicht aktualisiert | „Jetzt aktualisieren" bestätigen oder App neu starten |

## B11. Rollen und Verantwortlichkeiten im Betrieb

| Aufgabe | Verantwortlich |
|---|---|
| Server, Container, Netzwerk, Zertifikate | Betreiber |
| Datenbank, Sicherung, Wiederherstellung | Betreiber |
| Keycloak (Realm, Clients, Benutzer, Theme) | Betreiber, Benutzerpflege durch Administratoren |
| Übungsbibliothek, KI-Konfiguration, Datenschutzhinweise | Administratoren |
| Releases und Updates | Entwicklung und Betreiber gemeinsam |
| Bearbeitung von Feedback (GitHub Issues) | Entwicklung |
