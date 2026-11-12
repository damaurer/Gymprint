# Gymprint – Fachliche Anforderungen

| Feld | Inhalt |
|---|---|
| Dokument | Fachliche Anforderungsspezifikation |
| Stand | 12.11.2026, Entwurf 0.1 |
| Grundlage | Erkenntnisse aus dem Vorgängerprojekt LOCALlift (Repository `damaurer/localift`) |
| Zugehörige Dokumente | [Technische Anforderungen](02-technische-anforderungen.md), [Betriebshandbuch](03-betriebshandbuch.md), [Aufbau Responsive / Mobile First](04-aufbau-responsive-mobile-first.md) |

---

## 1. Ausgangslage und Zielbild

### 1.1 Ausgangslage

LOCALlift ist eine rein clientseitige PWA für strukturiertes Krafttraining. Alle Daten liegen im Browser (IndexedDB und localStorage), es gibt keine Benutzerkonten, und der KI-Trainer läuft als WebAssembly-Sprachmodell (wllama, GGUF, ca. 730 MB) direkt im Browser. Daraus ergaben sich im Betrieb folgende Grenzen:

- Daten sind an ein Gerät und einen Browser gebunden. Ein Gerätewechsel oder das Löschen der Browserdaten bedeutet Datenverlust, sofern kein manueller JSON-Export existiert.
- Der KI-Trainer verlangt einen großen Download pro Gerät, belegt viel Arbeitsspeicher und ist auf schwächeren Smartphones langsam. Er benötigt außerdem COOP/COEP-Header, die nicht jede Hosting-Plattform liefert.
- Erinnerungen funktionieren nur, solange die App im Tab geöffnet ist, weil es keinen Push-Server gibt.
- Eine Übungsbibliothek wird als statische JSON-Datei ausgeliefert und nur additiv mit dem lokalen Bestand zusammengeführt.

### 1.2 Zielbild

Gymprint übernimmt den fachlichen Funktionsumfang von LOCALlift und überführt ihn in eine serverbasierte Anwendung:

- Ein **JHipster-Monolith** liefert eine **Angular-PWA** aus und stellt die Fach-API bereit.
- Die Daten werden zentral in **PostgreSQL** gespeichert und sind damit geräteübergreifend verfügbar.
- Die Anmeldung erfolgt über **OAuth 2.0 / OpenID Connect mit Keycloak**.
- Der **KI-Agent läuft auf dem Server**. Das Endgerät muss kein Modell mehr laden.
- Das aktive Training bleibt **offline nutzbar**, weil im Studio häufig kein stabiler Empfang besteht.
- Die Oberfläche folgt einem **Mobile-First-Ansatz** und skaliert responsiv auf Tablet und Desktop.

### 1.3 Abgrenzung (nicht im Umfang von Version 1)

- Soziale Funktionen (Feeds, Freunde, Bestenlisten)
- Trainer-Kunden-Verwaltung mit Fremdzugriff auf Daten
- Anbindung von Wearables und Gesundheitsplattformen
- Bezahlfunktionen
- Native Apps für App Stores (die PWA ist das einzige Frontend)

---

## 2. Stakeholder und Rollen

| Rolle | Beschreibung | Technische Abbildung |
|---|---|---|
| Gast | Nicht angemeldete Person. Sieht nur Startseite, Datenschutzhinweise und Anmeldung. | Keine Rolle |
| Sportler | Angemeldete Person, die eigene Pläne, Trainings, Ernährung und den KI-Trainer nutzt. | Keycloak-Rolle `ROLE_USER` |
| Administrator | Pflegt die globale Übungsbibliothek, die KI-Konfiguration und überwacht den Betrieb. | Keycloak-Rolle `ROLE_ADMIN` |
| Betreiber | Betreibt Server, Datenbank, Keycloak und das Sprachmodell. | Keine Anwendungsrolle, Zugriff auf Infrastruktur |

Grundregel: Ein Sportler sieht und verändert ausschließlich seine eigenen Daten. Auch Administratoren sehen in der Anwendung keine Trainings- oder Ernährungsdaten anderer Personen.

---

## 3. Fachliches Datenmodell (Begriffe)

| Begriff | Bedeutung |
|---|---|
| Übung | Eine Bewegung mit Name, Kategorie, Bewegungsmuster, Equipment, Muskelgruppen, Schwierigkeit, Tags und Beschreibung. Es gibt **globale Übungen** (vom Administrator gepflegt) und **eigene Übungen** (vom Sportler angelegt, nur für ihn sichtbar). |
| Trainingsplan | Benannte, geordnete Liste von Planübungen mit Beschreibung, Tags und geschätzter Dauer. |
| Planübung | Eine Übung innerhalb eines Plans mit Reihenfolge und einer Liste von Satzvorlagen. |
| Satzvorlage | Zielgewicht, Gewichtseinheit, Zielwiederholungen und Pausenzeit eines Satzes. |
| Aktives Training | Laufende, noch nicht abgeschlossene Trainingseinheit. Pro Sportler gibt es höchstens eine. |
| Trainingseinheit | Abgeschlossenes Training mit Start, Ende, Dauer, Planbezug und protokollierten Sätzen. Planname und Übungsnamen werden als Momentaufnahme gespeichert, damit die Historie auch nach Änderung oder Löschung des Plans stimmt. |
| Protokollierter Satz | Tatsächlich geleistetes Gewicht, Wiederholungen und Zeitpunkt. |
| Ernährungstag | Ein Kalendertag mit Mahlzeiteneinträgen und Wassermenge. |
| Mahlzeiteneintrag | Bezeichnung, Kalorien, Protein, Kohlenhydrate, Fett, Mahlzeittyp (Frühstück, Mittagessen, Abendessen, Snack) und Zeitpunkt. |
| Ernährungsziele | Tagesziele für Kalorien, Makronährstoffe und Wasser. |
| Konversation | Verlauf des Chats mit dem KI-Trainer inklusive ausgeführter Werkzeuge. |
| Einwilligung | Versionierte Zustimmung zu den Datenschutzhinweisen. |

Volumen ist durchgängig definiert als Summe aus Gewicht mal Wiederholungen über alle protokollierten Sätze.

---

## 4. Funktionale Anforderungen

Die Anforderungen sind mit IDs versehen. Priorität: **M** = Muss (Version 1), **S** = Soll, **K** = Kann. Die Spalte „Herkunft" zeigt, ob die Funktion aus LOCALlift übernommen (Ü), verändert (V) oder neu (N) ist.

### 4.1 Anmeldung, Konto und Einwilligung

| ID | Anforderung | Prio | Herkunft |
|---|---|---|---|
| FA-AUTH-01 | Die Anmeldung erfolgt ausschließlich über Keycloak (OpenID Connect). Gymprint speichert keine Passwörter. | M | N |
| FA-AUTH-02 | Registrierung, Passwort vergessen und E-Mail-Verifizierung werden über die Keycloak-Oberfläche abgewickelt, die im Gymprint-Design gestaltet ist. | M | N |
| FA-AUTH-03 | Abmelden beendet die Sitzung in Gymprint und in Keycloak (Single Logout). | M | N |
| FA-AUTH-04 | Beim ersten Login wird ein Gymprint-Benutzerprofil aus den Keycloak-Angaben angelegt (Name, E-Mail, Sprache). | M | N |
| FA-AUTH-05 | Optional kann die Anmeldung über externe Identitätsanbieter (z. B. Google, Apple) in Keycloak freigeschaltet werden. | K | N |
| FA-AUTH-06 | Vor der ersten Nutzung muss der Sportler die Datenschutzhinweise bestätigen. Die Zustimmung wird mit Version und Zeitpunkt gespeichert. Ändert sich die Version, wird erneut gefragt. | M | V (in LOCALlift lokal gespeichert) |
| FA-AUTH-07 | Die Datenschutzhinweise erklären transparent: Speicherung auf dem Server, Verarbeitung durch den serverseitigen KI-Trainer, optionale Erinnerungen per Push. | M | V |
| FA-AUTH-08 | Ein Sportler kann sein Konto samt aller Daten selbst löschen. Die Löschung wird doppelt bestätigt und entfernt auch das Keycloak-Konto. | M | V (in LOCALlift „Alle Daten löschen") |

### 4.2 Dashboard

| ID | Anforderung | Prio | Herkunft |
|---|---|---|---|
| FA-DASH-01 | Anzeige des heutigen Gesamtvolumens, der Trainingsdauer und der Satzanzahl. | M | Ü |
| FA-DASH-02 | Streak-Zähler: Anzahl aufeinanderfolgender Trainingstage bis heute. | M | Ü |
| FA-DASH-03 | Wochenaktivität der letzten 7 Tage als Balkenreihe. | M | Ü |
| FA-DASH-04 | Schnellstart: Start des zuletzt genutzten oder nächsten Plans mit vorgeladenen letzten Gewichten. Ohne Plan führt der Button zur Planerstellung. | M | Ü |
| FA-DASH-05 | Hinweis auf ein laufendes aktives Training mit Sprung zurück ins Training. | M | Ü |
| FA-DASH-06 | Die drei letzten Trainingseinheiten mit Volumen, Dauer und Satzanzahl. | M | Ü |
| FA-DASH-07 | Kurzliste „Meine Pläne" mit Startbutton und Link „Alle anzeigen". | M | Ü |
| FA-DASH-08 | Leerzustand für neue Konten mit Willkommenstext und „Ersten Plan erstellen". | M | Ü |

### 4.3 Trainingspläne

| ID | Anforderung | Prio | Herkunft |
|---|---|---|---|
| FA-PLAN-01 | Übersicht aller eigenen Pläne mit Suche nach Name. | M | Ü |
| FA-PLAN-02 | Plan anlegen in zwei Schritten: zuerst Name, Beschreibung und Tags, danach werden die Übungen freigeschaltet. | M | Ü |
| FA-PLAN-03 | Tags aus einer festen Liste: Kraft, Hypertrophie, Ausdauer, Mobilität, Ganzkörper, Oberkörper, Unterkörper, Push, Pull, Beine. | M | Ü |
| FA-PLAN-04 | Übungen aus der Bibliothek per Suche und Filter (Muskelgruppe, Equipment) hinzufügen, auch mehrere auf einmal. | M | Ü |
| FA-PLAN-05 | Reihenfolge der Übungen per Ziehen oder Pfeiltasten ändern. | S | N |
| FA-PLAN-06 | Die geschätzte Dauer wird automatisch aus Satzanzahl und Pausenzeiten berechnet. | M | Ü |
| FA-PLAN-07 | Pläne bearbeiten, duplizieren und löschen. Löschen erfordert eine Bestätigung. Abgeschlossene Trainings bleiben erhalten. | M | V (Duplizieren neu) |
| FA-PLAN-08 | Plan teilen: Es wird ein Teilen-Link erzeugt, über den eine andere angemeldete Person eine Kopie des Plans samt benötigter eigener Übungsdefinitionen importieren kann. Der Link ist widerrufbar und kann ein Ablaufdatum haben. | M | V (LOCALlift teilte eine JSON-Datei) |
| FA-PLAN-09 | Plan als Datei exportieren und importieren. Das LOCALlift-Format (`localift-plan`, Version 1) wird beim Import unterstützt. | M | Ü |
| FA-PLAN-10 | Über das System-Teilen-Menü des Smartphones geteilte Plandateien öffnen direkt den Import-Dialog (Share Target). | S | Ü |
| FA-PLAN-11 | Kennzeichnung von Plänen, die der KI-Trainer erstellt hat („KI Plan"). | M | Ü |

### 4.4 Übungs-Konfigurator

| ID | Anforderung | Prio | Herkunft |
|---|---|---|---|
| FA-CONF-01 | Pro Planübung beliebig viele Sätze anlegen, entfernen und kopieren. | M | Ü |
| FA-CONF-02 | Pro Satz: Zielgewicht, Zielwiederholungen und Pause in Sekunden. Bei Körpergewichtsübungen heißt das Gewichtsfeld „Zusatzgewicht". | M | Ü |
| FA-CONF-03 | Insight-Bereich mit Daten aus der Historie: zuletzt verwendetes Gewicht, bestes Set und Volumentrend. | M | Ü |
| FA-CONF-04 | Übungsbeschreibung einsehbar. | M | Ü |

### 4.5 Aktives Training

| ID | Anforderung | Prio | Herkunft |
|---|---|---|---|
| FA-WORK-01 | Training aus einem Plan starten. Gewicht und Wiederholungen werden mit den zuletzt erreichten Werten vorbelegt, sonst mit den Zielwerten. | M | Ü |
| FA-WORK-02 | Akkordeon-Ansicht aller Übungen, die aktuelle Übung ist aufgeklappt. | M | Ü |
| FA-WORK-03 | Satz-für-Satz-Erfassung, Anpassung von Gewicht und Wiederholungen über große Plus/Minus-Schaltflächen und direkte Eingabe. | M | Ü |
| FA-WORK-04 | Nach jedem abgeschlossenen Satz startet automatisch der Pausen-Timer. Die Pause kann übersprungen oder verlängert werden. | M | Ü (Verlängern neu) |
| FA-WORK-05 | Laufende Gesamtzeit und Fortschrittsbalken über alle Übungen. | M | Ü |
| FA-WORK-06 | Automatischer Wechsel zur nächsten Übung, sobald alle Sätze abgeschlossen sind. | M | Ü |
| FA-WORK-07 | Vibration bei Pausenende und Satzabschluss, abschaltbar. | M | Ü |
| FA-WORK-08 | Der Bildschirm bleibt während des Trainings eingeschaltet, sofern das Gerät dies unterstützt. | S | N |
| FA-WORK-09 | Training beenden mit Bestätigung und Zusammenfassung, oder abbrechen mit Warnung, dass der Fortschritt verloren geht. | M | Ü |
| FA-WORK-10 | Das aktive Training funktioniert vollständig ohne Netzverbindung. Erfasste Sätze werden lokal gesichert und automatisch übertragen, sobald wieder eine Verbindung besteht. | M | V |
| FA-WORK-11 | Ein aktives Training kann auf einem anderen Gerät fortgesetzt werden, sofern der letzte Stand übertragen wurde. | S | N |
| FA-WORK-12 | Nach Abschluss erscheint eine Benachrichtigung mit Planname, Dauer und Satzanzahl, und die App wechselt in die Detailansicht der Einheit. | M | Ü |
| FA-WORK-13 | Übungen während des Trainings überspringen oder eine Übung spontan hinzufügen. | S | N |

### 4.6 Trainingshistorie

| ID | Anforderung | Prio | Herkunft |
|---|---|---|---|
| FA-HIST-01 | Chronologische Liste aller Einheiten, gruppiert nach Monaten, mit Datum, Planname, Dauer, Volumen und Satzanzahl. | M | Ü |
| FA-HIST-02 | Detailansicht mit allen Übungen und jedem protokollierten Satz sowie Volumen und bestem Set pro Übung. | M | Ü |
| FA-HIST-03 | Nachträgliches Korrigieren oder Löschen einer Einheit. | S | N |
| FA-HIST-04 | Fortschrittsansicht pro Übung (Verlauf von bestem Gewicht und Volumen über die Zeit). | S | N |

### 4.7 Übungsbibliothek

| ID | Anforderung | Prio | Herkunft |
|---|---|---|---|
| FA-EXER-01 | Die globale Bibliothek wird mit dem bereinigten Datenbestand aus LOCALlift (ca. 130 Übungen) befüllt. | M | Ü |
| FA-EXER-02 | Jede Übung hat normierte Werte für Kategorie, Bewegungsmuster, Equipment, Muskelgruppen und Schwierigkeit (siehe Abschnitt 5). | M | V (Normierung aus `EXERCISE.md`) |
| FA-EXER-03 | Name und Beschreibung sind mehrsprachig (Deutsch, Englisch). | M | V |
| FA-EXER-04 | Sportler suchen und filtern nach Freitext, Muskelgruppe, Equipment und Schwierigkeit. | M | Ü |
| FA-EXER-05 | Sportler legen eigene Übungen an, bearbeiten und löschen sie. Eigene Übungen sind nur für sie sichtbar. | M | Ü |
| FA-EXER-06 | Eine Übung, die in einem Plan verwendet wird, kann nicht gelöscht werden. Der Sportler erhält einen Hinweis. | M | Ü |
| FA-EXER-07 | Globale Übungen kann ein Sportler nicht verändern, aber als eigene Variante kopieren. | M | N |
| FA-EXER-08 | Der KI-Trainer kann auf Wunsch eine Übungsbeschreibung generieren. | S | Ü |
| FA-EXER-09 | Administratoren pflegen die globale Bibliothek (anlegen, ändern, deaktivieren, Massenimport). Deaktivierte Übungen bleiben in bestehenden Plänen und Historien erhalten. | M | N |

### 4.8 Ernährung (Kalorien-Tracking)

| ID | Anforderung | Prio | Herkunft |
|---|---|---|---|
| FA-NUTR-01 | Tagesansicht mit verbleibenden Kalorien, Fortschritt der Makronährstoffe und Wasser. | M | Ü |
| FA-NUTR-02 | Einträge pro Mahlzeit anlegen, bearbeiten und löschen. | M | Ü |
| FA-NUTR-03 | Tages-Timeline der Einträge nach Mahlzeiten. | M | Ü |
| FA-NUTR-04 | Wasser schnell in festen Schritten hinzufügen. | M | Ü |
| FA-NUTR-05 | Tagesziele für Kalorien, Protein, Kohlenhydrate, Fett und Wasser anpassen. | M | Ü |
| FA-NUTR-06 | Verlauf vergangener Tage einsehen und zwischen Tagen wechseln. | M | Ü |
| FA-NUTR-07 | Häufig genutzte Einträge als Favoriten erneut eintragen. | K | N |

### 4.9 KI-Trainer (serverseitiger Agent)

| ID | Anforderung | Prio | Herkunft |
|---|---|---|---|
| FA-AI-01 | Chat mit dem KI-Trainer auf Deutsch (oder in der gewählten App-Sprache), motivierend, konkret und kurz, ohne medizinische Diagnosen. | M | Ü |
| FA-AI-02 | Wissensfragen (Technik, Häufigkeit, Satz- und Wiederholungszahlen, Regeneration, Ernährung, Motivation) beantwortet der Trainer direkt. | M | Ü |
| FA-AI-03 | Der Trainer kann einen vollständigen Trainingsplan erstellen und speichern. Er verwendet nur Übungen, die in der Bibliothek des Sportlers vorhanden sind. Muskelgruppen, Equipment, Niveau und Trainingsfokus werden aus der Anfrage übernommen. | M | Ü |
| FA-AI-04 | Für mehrere Pläne in einer Anfrage (z. B. Push/Pull/Beine) erstellt der Trainer je Split einen Plan. | M | Ü |
| FA-AI-05 | Der Trainer kann die Trainingshistorie und vorhandene Pläne lesen, um Fortschritt zu analysieren und Feedback zu geben. Er erfindet keine Nutzerdaten. | M | Ü |
| FA-AI-06 | Der Trainer kann einem bestehenden Plan eine Übung hinzufügen und fehlende Übungen als eigene Übung anlegen. | M | Ü |
| FA-AI-07 | Jede Aktion des Trainers wird im Chat als Chip angezeigt (z. B. „Trainingsplan erstellt", „Trainingsverlauf gelesen"), inklusive Erfolg oder Fehler. | M | Ü |
| FA-AI-08 | Antworten erscheinen fortlaufend (gestreamt), während sie entstehen. | M | Ü |
| FA-AI-09 | Die Verarbeitung läuft auf dem Server weiter, auch wenn der Sportler die Seite wechselt oder die App schließt. Ist die Antwort fertig, erscheint ein Hinweis in der App oder eine Push-Benachrichtigung. | M | V |
| FA-AI-10 | Konversationen werden gespeichert, sind auf allen Geräten sichtbar und können geleert werden. | M | V |
| FA-AI-11 | Schnellaktionen: „Plan analysieren", „Trainingstipp", „Regeneration", „Neuer Plan". | M | Ü |
| FA-AI-12 | Spracheingabe über das Mikrofon, sofern der Browser sie unterstützt. | S | Ü |
| FA-AI-13 | Statusanzeige des Trainers in der Navigation: blau = arbeitet, rot = Fehler, gelb = Aktion erforderlich. | M | Ü |
| FA-AI-14 | Der KI-Trainer kann pro Sportler in den Einstellungen deaktiviert werden. Dann werden keine Daten an das Sprachmodell übergeben. | M | Ü |
| FA-AI-15 | Ohne Netzverbindung ist der Chat gesperrt und zeigt einen verständlichen Hinweis. | M | N |
| FA-AI-16 | Pro Sportler läuft höchstens eine Anfrage gleichzeitig. Ein Tageskontingent verhindert übermäßige Nutzung. | M | N |
| FA-AI-17 | Administratoren können eine Debug-Ansicht aktivieren, die Agenten-Schritte, Werkzeugaufrufe und Ergebnisse zeigt. Für Sportler ist sie nicht sichtbar. | S | V (in LOCALlift für alle) |

### 4.10 Erinnerungen und Benachrichtigungen

| ID | Anforderung | Prio | Herkunft |
|---|---|---|---|
| FA-NOTI-01 | Trainingserinnerungen mit frei wählbarer Uhrzeit und Wochentagen (Mo bis So). | M | Ü |
| FA-NOTI-02 | Erinnerungen werden serverseitig per Web Push zugestellt und funktionieren auch bei geschlossener App. | M | V |
| FA-NOTI-03 | Die Erinnerung richtet sich nach der Zeitzone des Sportlers. | M | N |
| FA-NOTI-04 | Ein Tippen auf die Benachrichtigung öffnet die App direkt im passenden Bereich. | M | Ü |
| FA-NOTI-05 | Push-Abonnements gelten pro Gerät und lassen sich einzeln entfernen. | S | N |
| FA-NOTI-06 | Ist die Erlaubnis blockiert, zeigt die App, wie sie im Browser freigegeben wird. | M | Ü |

### 4.11 Einstellungen

| ID | Anforderung | Prio | Herkunft |
|---|---|---|---|
| FA-SET-01 | Gewichtseinheit kg oder lbs für alle Anzeigen. Gespeichert wird intern immer in kg. | M | V |
| FA-SET-02 | Sprache Deutsch oder Englisch. Deutsch ist Standard. | M | Ü |
| FA-SET-03 | Design hell oder dunkel, Standard folgt der Systemeinstellung. | M | V |
| FA-SET-04 | Vibration ein oder aus. | M | Ü |
| FA-SET-05 | Einstellungen werden im Konto gespeichert und gelten auf allen Geräten. Gerätespezifisch bleiben nur Vibration und Push-Erlaubnis. | M | N |
| FA-SET-06 | Datenexport: vollständiger Export aller eigenen Daten als JSON (Datenauskunft). | M | Ü |
| FA-SET-07 | Datenimport aus einer Gymprint- oder LOCALlift-Sicherung. Vor dem Import wird angezeigt, wie viele Pläne, Einheiten, Übungen und Ernährungstage übernommen werden. Duplikate werden erkannt. | M | V |
| FA-SET-08 | Statistik: Anzahl gespeicherter Einheiten, Pläne und eigener Übungen. | M | Ü |
| FA-SET-09 | Verwaltung der Geräte mit Offline-Daten und Push-Abonnement. | S | N (ersetzt „Speicheranzeige") |
| FA-SET-10 | Feedback und Fehlermeldung über einen Link zu den GitHub Issues. | M | Ü |
| FA-SET-11 | Datenschutzhinweise jederzeit einsehbar. | M | Ü |
| FA-SET-12 | Konto löschen (siehe FA-AUTH-08). | M | V |

### 4.12 Installation und App-Verhalten

| ID | Anforderung | Prio | Herkunft |
|---|---|---|---|
| FA-PWA-01 | Die App ist als PWA installierbar. Android erhält einen Installationsdialog, iOS eine Anleitung („Teilen" und „Zum Home-Bildschirm"). | M | Ü |
| FA-PWA-02 | Steht eine neue Version bereit, erscheint ein Hinweis mit „Jetzt aktualisieren". Ungesicherte Trainingsdaten gehen dabei nicht verloren. | M | Ü |
| FA-PWA-03 | Die App-Oberfläche startet auch offline. Bereiche, die den Server brauchen, zeigen den zuletzt bekannten Stand und kennzeichnen ihn als offline. | M | V |

### 4.13 Administration

| ID | Anforderung | Prio | Herkunft |
|---|---|---|---|
| FA-ADM-01 | Pflege der globalen Übungsbibliothek inklusive Import einer versionierten Übungsdatei. | M | N (ersetzt `exercises.json`) |
| FA-ADM-02 | Konfiguration des KI-Trainers: Modell-Endpunkt, Modellname, Kontingente, Debug-Freigabe. Änderungen wirken ohne Neuauslieferung. | M | N (ersetzt `model.json`) |
| FA-ADM-03 | Pflege der Datenschutzhinweise mit Versionsnummer. | M | N |
| FA-ADM-04 | Betriebsansichten von JHipster: Gesundheit, Metriken, Konfiguration, Log-Level. | M | N |
| FA-ADM-05 | Übersicht über anonymisierte Kennzahlen (Anzahl aktiver Konten, KI-Anfragen pro Tag, Fehlerquote). Keine personenbezogenen Trainingsdaten. | S | N |
| FA-ADM-06 | Benutzerverwaltung (Sperren, Rollen) erfolgt in Keycloak, nicht in Gymprint. | M | N |

---

## 5. Normierte Stammdaten der Übungsbibliothek

Übernommen aus der Bereinigung in LOCALlift (`EXERCISE.md`). Technische Werte sind englisch, die Anzeige wird übersetzt.

| Feld | Werte |
|---|---|
| Kategorie | push, pull, legs, hinge, core, olympic, kettlebell, calisthenics, conditioning, mobility |
| Bewegungsmuster | horizontal_press, vertical_press, horizontal_pull, vertical_pull, squat, hinge, carry, rotation, anti_extension, anti_rotation, jump, sprint, mobility |
| Equipment | barbell, dumbbell, cable, machine, bodyweight, kettlebell, rings, ab_wheel, sled, rope, box, medicine_ball |
| Muskelgruppen | chest, upper_chest, lats, upper_back, traps, rear_delts, side_delts, front_delts, biceps, triceps, forearms, quads, hamstrings, glutes, calves, core, obliques, hip_flexors, lower_back, full_body |
| Schwierigkeit | beginner, intermediate, advanced, expert |
| ID-Konvention | englisch, kebab-case, Präfix `ex-`, keine Leerzeichen, stabil über alle Versionen |

Für Filter in der Oberfläche und für den KI-Trainer werden die feinen Muskelgruppen zusätzlich zu groben Gruppen zusammengefasst (Brust, Rücken, Schultern, Bizeps, Trizeps, Bauch, Beine, Gesäß), wie es in LOCALlift üblich war.

---

## 6. Fachliche Regeln

| ID | Regel |
|---|---|
| FR-01 | Ein Sportler hat höchstens ein aktives Training. Ein neuer Start fragt, ob das laufende fortgesetzt oder verworfen wird. |
| FR-02 | Ein Training gilt erst als Trainingseinheit, wenn es beendet wurde. Abgebrochene Trainings werden nicht gespeichert. |
| FR-03 | Die Streak zählt Kalendertage in der Zeitzone des Sportlers. Ein Tag zählt, wenn mindestens eine Einheit an ihm beendet wurde. |
| FR-04 | Geschätzte Plandauer = Summe aller Pausenzeiten plus eine feste Ausführungszeit pro Satz (Startwert 45 Sekunden, konfigurierbar). |
| FR-05 | Das beste Set einer Übung ist der Satz mit dem höchsten Gewicht, bei Gleichstand mit mehr Wiederholungen. |
| FR-06 | Gewichte werden in kg mit einer Nachkommastelle gespeichert. Die Umrechnung in lbs erfolgt nur in der Anzeige. |
| FR-07 | Vom KI-Trainer erzeugte Pläne halten je nach Fokus Wiederholungs- und Pausenbereiche ein (z. B. Kraft: wenige Wiederholungen, lange Pausen; Hypertrophie: mittlere Bereiche). Grundübungen erhalten weniger Wiederholungen und längere Pausen als Isolationsübungen. |
| FR-08 | Vom KI-Trainer erzeugte Pläne enthalten 3 bis 8 Übungen, Standard 5, und verteilen die Übungen ausgewogen auf die gewünschten Muskelgruppen. |
| FR-09 | Der KI-Trainer darf nur auf Daten des anfragenden Sportlers zugreifen. Ein Werkzeugaufruf, der fremde IDs nennt, schlägt fehl. |
| FR-10 | Ein geteilter Plan wird beim Import kopiert. Spätere Änderungen am Original wirken nicht auf die Kopie. |

---

## 7. Nicht-funktionale Anforderungen (fachliche Sicht)

| ID | Anforderung |
|---|---|
| NFA-01 | **Bedienbarkeit im Studio:** Alle Bedienelemente im aktiven Training sind mit einer Hand und mit verschwitzten Fingern bedienbar (Zielgröße mindestens 48 × 48 Pixel). Wichtige Zahlen sind aus etwa 1,5 m Entfernung lesbar. |
| NFA-02 | **Reaktionszeit:** Bildschirmwechsel unter 300 ms, Satzabschluss sofort (ohne Warten auf den Server). |
| NFA-03 | **KI-Antwortzeit:** Erste sichtbare Zeichen einer Chat-Antwort innerhalb von 3 Sekunden, ein Plan in unter 30 Sekunden (bei Standardlast). |
| NFA-04 | **Verfügbarkeit:** 99 % im Monat für die Fach-API. Das aktive Training ist von Serverausfällen nicht betroffen. |
| NFA-05 | **Datenschutz:** Verarbeitung nach DSGVO, Datenhaltung in der EU, Datenminimierung, Recht auf Auskunft (Export) und Löschung. Trainings- und Ernährungsdaten sind Gesundheitsdaten im weiteren Sinne und werden entsprechend geschützt. |
| NFA-06 | **KI-Datenhoheit:** Standardmäßig läuft das Sprachmodell selbst betrieben (keine Übermittlung an Dritte). Ein externer Anbieter darf nur nach Freigabe durch den Betreiber und mit Hinweis in den Datenschutzhinweisen genutzt werden. |
| NFA-07 | **Barrierefreiheit:** WCAG 2.2 Stufe AA, insbesondere Kontraste in beiden Designs, Bedienbarkeit per Tastatur und Screenreader-Beschriftungen. |
| NFA-08 | **Mehrsprachigkeit:** Alle Texte über Übersetzungsdateien, keine fest verdrahteten Texte. |
| NFA-09 | **Geräte:** Aktuelle Versionen von Chrome, Safari (iOS ab 16.4 für Web Push), Firefox und Edge. Bildschirmbreiten ab 320 Pixel. |

---

## 8. Übernahme aus LOCALlift (Migration)

| ID | Anforderung |
|---|---|
| MIG-01 | Ein LOCALlift-JSON-Backup (Pläne, Einheiten, Übungen, Ernährungsdaten soweit enthalten) kann nach der Anmeldung importiert werden. |
| MIG-02 | LOCALlift-Übungen werden über ihre ID mit der globalen Bibliothek abgeglichen. Unbekannte Übungen werden als eigene Übungen angelegt. Alte, deutschsprachige Muskelgruppen werden auf die normierten Werte abgebildet. |
| MIG-03 | Der Import ist wiederholbar, ohne Duplikate zu erzeugen. |
| MIG-04 | Einstellungen (Gewichtseinheit, Sprache, Design, Erinnerungen) werden auf Wunsch übernommen. |

---

## 9. Abnahmekriterien (Auszug)

1. Eine neue Person kann sich registrieren, die Datenschutzhinweise bestätigen, einen Plan mit drei Übungen anlegen, ein Training absolvieren und es in der Historie sehen.
2. Das Training aus Punkt 1 lässt sich im Flugmodus vollständig durchführen und erscheint nach Wiederherstellung der Verbindung auf einem zweiten Gerät.
3. Die Anfrage „Erstelle mir einen Push-Tag für Muskelaufbau mit Kurzhanteln" erzeugt einen gespeicherten Plan mit 5 Übungen, die alle in der Bibliothek existieren, mit Kurzhanteln ausführbar sind und Brust, Schultern und Trizeps abdecken.
4. Während eine KI-Antwort entsteht, kann die App geschlossen werden. Nach dem erneuten Öffnen ist die vollständige Antwort im Chat sichtbar.
5. Eine Erinnerung für 18:00 Uhr wird bei geschlossener App zugestellt.
6. Ein LOCALlift-Backup wird zweimal importiert und erzeugt keine doppelten Einträge.
7. Nach der Kontolöschung sind in der Datenbank und in Keycloak keine Daten der Person mehr vorhanden.
