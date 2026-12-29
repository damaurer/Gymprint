# Gymprint – Fachliche Anforderungen

| Feld | Inhalt |
|---|---|
| Dokument | Fachliche Anforderungsspezifikation |
| Stand | 12.11.2026, Entwurf 0.1 |
| Zugehörige Dokumente | [Technische Anforderungen](02-technische-anforderungen.md), [Betriebshandbuch](03-betriebshandbuch.md), [Aufbau Responsive / Mobile First](04-aufbau-responsive-mobile-first.md) |

---

## 1. Ausgangslage und Zielbild

### 1.1 Ausgangslage

Eine rein clientseitige PWA für strukturiertes Krafttraining, deren Daten nur im Browser liegen (IndexedDB und localStorage), die keine Benutzerkonten kennt und deren KI-Trainer als WebAssembly-Sprachmodell (ca. 730 MB) direkt im Browser läuft, stößt im Betrieb an folgende Grenzen:

- Daten sind an ein Gerät und einen Browser gebunden. Ein Gerätewechsel oder das Löschen der Browserdaten bedeutet Datenverlust, sofern kein manueller JSON-Export existiert.
- Der KI-Trainer verlangt einen großen Download pro Gerät, belegt viel Arbeitsspeicher und ist auf schwächeren Smartphones langsam. Er benötigt außerdem COOP/COEP-Header, die nicht jede Hosting-Plattform liefert.
- Erinnerungen funktionieren nur, solange die App im Tab geöffnet ist, weil es keinen Push-Server gibt.
- Eine Übungsbibliothek wird als statische JSON-Datei ausgeliefert und nur additiv mit dem lokalen Bestand zusammengeführt.

### 1.2 Zielbild

Gymprint ist deshalb eine serverbasierte Anwendung:

- Ein **Spring-Boot-Monolith** liefert eine **Angular-PWA** aus und stellt die Fach-API bereit.
- Die Daten werden zentral in **PostgreSQL** gespeichert und sind damit geräteübergreifend verfügbar.
- Die Anmeldung erfolgt über **OAuth 2.0 / OpenID Connect mit einem zentralen Keycloak**. Eine Registrierung ist **nur auf Einladung** möglich.
- Der **KI-Agent läuft auf dem Server** (Spring AI) und nutzt ein **leistungsstarkes Sprachmodell eines externen Anbieters**. An den Anbieter gehen nur **anonymisierte** Daten. Das Endgerät muss kein Modell mehr laden.
- Für jedes Gym wird erfasst, **welche Geräte es gibt und welche Übungen darauf ausgeführt werden können**.
- Ein **Agent erstellt aus den Gerätedaten des Gyms und den freiwilligen Fitnessdaten des Sportlers einen persönlichen Trainingsplan**. Der Plan wird in regelmäßigen Abständen überarbeitet, sofern der Sportler das wünscht. Jeder neue Plan muss vom Sportler **ausdrücklich angenommen** werden und wird **genau erklärt**, einschließlich der Begründung, warum Übungen ausgetauscht wurden.
- Die **gesamte App ist offline nutzbar**, weil im Studio häufig kein stabiler Empfang besteht. Nur die KI-Unterstützung braucht eine Verbindung.
- Betrieb als **Container auf einem Server in Deutschland**.
- Gymprint erhält ein **eigenes Design**.
- Die Oberfläche folgt einem **Mobile-First-Ansatz** und skaliert responsiv auf Tablet und Desktop.

### 1.3 Abgrenzung (nicht im Umfang von Version 1)

- Offene soziale Funktionen (öffentliche Feeds, Freundeslisten mit Suche, Bestenlisten, freie Nachrichten). Einzige Ausnahme ist der **Kontrahenten-Modus** (4.17): eine bewusst enge, persönlich vereinbarte Verbindung zwischen zwei Mitgliedern.
- Trainer-Kunden-Verwaltung mit Fremdzugriff auf Daten
- Anbindung von Wearables und Gesundheitsplattformen
- Bezahlfunktionen
- Native Apps für App Stores (die PWA ist das einzige Frontend)

---

### 1.4 MVP und Ausbaustufe

Die erste auslieferbare Fassung (**MVP**) verzichtet auf vorbefüllte Gerätedaten. **Im MVP spezifizieren die Mitglieder beim ersten Mal alles selbst:** Wer ein Gym, ein Gerät oder die Übungen eines Geräts als Erster erfasst, gibt die Angaben von Hand ein. Was einmal erfasst wurde, bleibt gespeichert und steht danach allen zur Auswahl, sodass dieselbe Angabe kein zweites Mal eingegeben werden muss.

| Thema | MVP | Ausbaustufe 2 (nach dem MVP) |
|---|---|---|
| Gym anlegen | von Hand (Name, Ort), Dublettenprüfung | unverändert |
| Geräte eines Gyms | jedes Gerät von Hand erfassen oder aus bereits von Mitgliedern erfassten Geräten wählen | zusätzlich Bestücken über Herstellerkatalog und Vorlagen |
| Übungen je Gerät | bei der ersten Erfassung eines Geräts von Hand aus der Übungsbibliothek zuordnen | automatisch aus Herstellerdaten und globaler Zuordnung |
| Gerätekatalog | entsteht ausschließlich aus den Einträgen der Mitglieder | zusätzlich automatisch geladene Herstellerdaten mit regelmäßiger Abfrage |
| Hersteller | freies Textfeld am Gerät (optional) | Hersteller zuweisen, Modellkatalog, Herstellerquellen, Prüfliste |

Anforderungen der Ausbaustufe 2 tragen in der Spalte „Prio“ das Kennzeichen **A2**. Die Übungsbibliothek selbst startet mit einer soliden, geprüften Grundlage und kann von Hand und durch den Agenten (Websuche) erweitert werden (4.7); von Hand erfasst werden Gyms, Geräte und die Zuordnung von Übungen zu Geräten.


## 2. Stakeholder und Rollen

| Rolle | Beschreibung | Technische Abbildung |
|---|---|---|
| Gast | Nicht angemeldete Person. Sieht nur Startseite, Datenschutzhinweise und Anmeldung. Kann sich nur mit einer Einladung registrieren. | Keine Rolle |
| Sportler | Angemeldete Person, die eigene Pläne, Trainings, Ernährung und den KI-Trainer nutzt und gemeinsam mit anderen die Gyms und ihre Geräte aktuell hält. | Keycloak-Rolle `ROLE_USER` |
| Administrator | Pflegt die globale Übungsbibliothek und die Herstellerquellen, prüft unsichere Herstellerzuordnungen, moderiert die Gym-Daten (Rücksetzen, Zusammenführen, Sperren), pflegt die KI-Konfiguration und überwacht den Betrieb. | Keycloak-Rolle `ROLE_ADMIN` |
| Betreiber | Betreibt Server, Datenbank, Keycloak und das Sprachmodell. | Keine Anwendungsrolle, Zugriff auf Infrastruktur |

Grundregel: Ein Sportler sieht und verändert ausschließlich seine eigenen Daten. **Sportler sehen sich gegenseitig nicht**: Es gibt kein Verzeichnis, keine Profile und keine Namen anderer Mitglieder. Austausch geschieht über geteilte Links (Pläne, Homegym). **Ausnahme Kontrahenten-Modus (4.17):** Zwei Mitglieder, die sich persönlich per QR-Code verbunden und beide eingewilligt haben, sehen voneinander den echten Anzeigenamen sowie Trainingsstarts und neue Bestleistungen, sonst nichts. Die Gym-Pflege bleibt auch zwischen Kontrahenten anonym. Auch Administratoren sehen in der Anwendung keine Trainings- oder Ernährungsdaten anderer Personen.

---

## 3. Fachliches Datenmodell (Begriffe)

| Begriff | Bedeutung |
|---|---|
| Übung | Eine Bewegung mit Name, Kategorie, Bewegungsmuster, Equipment, Muskelgruppen, Schwierigkeit, Tags und Beschreibung. Es gibt **globale Übungen** (vom Administrator gepflegt) und **eigene Übungen** (vom Sportler angelegt, nur für ihn sichtbar). |
| Trainingsplan | Benannte, geordnete Liste von Planübungen mit Beschreibung, Tags und geschätzter Dauer. |
| Planübung | Eine Übung innerhalb eines Plans mit Reihenfolge und einer Liste von Satzvorlagen. |
| Erfassungsart | Legt fest, wie eine Übung geplant und erfasst wird, z. B. Sätze mit Wiederholungen und Gewicht, Halten auf Zeit, Intervalle, Ausdauer mit Dauer und Distanz (siehe Abschnitt 5a). Jede Übung hat eine Standard-Erfassungsart. |
| Satzvorlage | Zielwerte eines Satzes bzw. einer Runde je nach Erfassungsart (z. B. Gewicht und Wiederholungen, Dauer, Arbeits- und Pausenzeit, Distanz, Intensität) und Pausenzeit. |
| Übungseinstellungen | Persönliche, gespeicherte Einstellungen eines Sportlers zu einer Übung: gewählte Erfassungsart mit ihren Parametern (z. B. Intervalllängen, Rundenzahl, je Seite) und Geräteeinstellungen (z. B. Sitzhöhe, Polsterposition, Griff). Werden im Training geändert und beim nächsten Training wiederverwendet. |
| Aktives Training | Laufende, noch nicht abgeschlossene Trainingseinheit. Pro Sportler gibt es höchstens eine. |
| Trainingseinheit | Abgeschlossenes Training mit Start, Ende, Dauer, Planbezug und protokollierten Sätzen. Planname und Übungsnamen werden als Momentaufnahme gespeichert, damit die Historie auch nach Änderung oder Löschung des Plans stimmt. |
| Protokollierter Satz | Tatsächlich geleistete Werte je nach Erfassungsart (Gewicht, Wiederholungen, Dauer, Distanz, Runden, Intensität) und Zeitpunkt. |
| Ernährungstag | Ein Kalendertag mit Mahlzeiteneinträgen und Wassermenge. |
| Mahlzeiteneintrag | Bezeichnung, Kalorien, Protein, Kohlenhydrate, Fett, Mahlzeittyp (Frühstück, Mittagessen, Abendessen, Snack) und Zeitpunkt. |
| Ernährungsziele | Tagesziele für Kalorien, Makronährstoffe und Wasser. |
| Konversation | Verlauf des Chats mit dem KI-Trainer inklusive ausgeführter Werkzeuge. |
| Einwilligung | Versionierte Zustimmung zu den Datenschutzhinweisen. Für Fitness- und Gesundheitsangaben gibt es eine eigene, jederzeit widerrufbare Einwilligung. |
| Anbieter | Betreiber bzw. Kette mehrerer Gyms (z. B. eine Studiokette mit mehreren Standorten). Ein Gym kann zu einem Anbieter gehören. |
| Gym | Ein Trainingsort mit Name, Adresse, Geokoordinaten und Öffnungsangaben, optional einem Anbieter zugeordnet. |
| Festes Gym (Heim-Gym) | Das Gym, das der Sportler dauerhaft hinterlegt. Alternativ hinterlegt er einen Anbieter; dann gilt jeweils der Standort dieses Anbieters, an dem er gerade trainiert. |
| Aktuelles Gym | Das Gym, in dem der Sportler gerade trainiert: per Standort bestimmt (mit Zustimmung), selbst gewählt oder, wenn nichts davon zutrifft, das feste Gym. Kann auch leer sein (Training ohne Gym). |
| Gerätetyp | Eintrag im globalen Gerätekatalog, z. B. „Beinpresse 45°", „Kabelzugturm", „Kurzhanteln bis 40 kg". Hat eine Equipment-Klasse (siehe Abschnitt 5) und optionale Eigenschaften wie Gewichtsbereich und Gewichtsschritte. |
| Hersteller und Gerätemodell | Eintrag im Herstellerkatalog, automatisch aus Herstellerdaten geladen oder von Mitgliedern erfasst. Ein Modell gehört zu einem Gerätetyp und bringt Gewichtsbereich und Übungen mit. |
| Gerät | Ein konkret im Gym vorhandenes Exemplar eines Gerätetyps, optional mit Gerätemodell, mit Anzahl, Bereich im Gym, Status (verfügbar, defekt, entfernt) und Zeitpunkt der letzten Bestätigung. |
| Geräte-Übungs-Zuordnung | Legt fest, welche Übungen auf einem Gerätetyp ausführbar sind. Die Zuordnung wird global am Gerätetyp gepflegt und kann je Gym ergänzt oder eingeschränkt werden. |
| Fitnessprofil | Freiwillige Angaben des Sportlers: Ziel, Erfahrung, verfügbare Trainingstage und -dauer, Körperdaten, Einschränkungen und Vorlieben (siehe 4.15). |
| Trainingsprogramm | Vom Agenten erstellter persönlicher Plan, bestehend aus einem oder mehreren Trainingstagen (je ein Trainingsplan, z. B. „Tag A Push"), einer Laufzeit und einem Bezug zu Gym und Fitnessprofil. Jede angenommene Fassung ist eine Programmversion. |
| Planvorschlag | Neue, noch nicht angenommene Fassung eines Trainingsprogramms mit Gesamterklärung, Änderungsliste und Begründung je geänderter Übung. Status: offen, angenommen, abgelehnt, abgelaufen, ersetzt. |
| Kontrahent | Ein anderes Mitglied, mit dem man sich persönlich per QR-Code verbunden hat. Die Verbindung ist gegenseitig. Kontrahenten erhalten voneinander Mitteilungen über Trainingsstarts und neue Bestleistungen und können mit vorgefertigten Reaktionen antworten. |
| Name im Kontrahenten-Modus | Der echte Anzeigename aus dem Konto. Kontrahenten kennen sich persönlich, deshalb gibt es keinen eigenen Spitznamen. |
| Reaktion | Vorgefertigte Antwort auf eine Mitteilung eines Kontrahenten (Symbol und kurzer Text). Freie Texte gibt es nicht. |

Volumen ist durchgängig definiert als Summe aus Gewicht mal Wiederholungen über alle protokollierten Sätze.

---

## 4. Funktionale Anforderungen

Die Anforderungen sind mit IDs versehen. Priorität: **M** = Muss (Version 1), **S** = Soll, **K** = Kann, **A2** = Ausbaustufe 2 nach dem MVP (siehe 1.4). Die Spalte „Herkunft" zeigt, ob die Funktion aus der rein clientseitigen Vorgängerfassung übernommen (Ü), verändert (V) oder neu (N) ist.

### 4.1 Anmeldung, Konto und Einwilligung

| ID | Anforderung | Prio | Herkunft |
|---|---|---|---|
| FA-AUTH-01 | Die Anmeldung erfolgt ausschließlich über Keycloak (OpenID Connect). Gymprint speichert keine Passwörter. | M | N |
| FA-AUTH-02 | **Registrierung nur auf Einladung.** Eine freie Selbstregistrierung gibt es nicht. Administratoren laden Personen per E-Mail ein; die Einladung enthält einen zeitlich begrenzten Link, über den die Person in Keycloak ihr Passwort setzt und die E-Mail bestätigt. Passwort vergessen läuft ebenfalls über Keycloak. | M | V |
| FA-AUTH-09 | Einladungen sind einmalig verwendbar, laufen nach 7 Tagen ab, können widerrufen und erneut versendet werden. Administratoren sehen den Status (offen, angenommen, abgelaufen, widerrufen). | M | N |
| FA-AUTH-10 | Optional können Mitglieder eine begrenzte Zahl eigener Einladungen versenden (Kontingent durch Administratoren einstellbar, Standard 0). | K | N |
| FA-AUTH-11 | Die Identitäten werden von einem **zentralen Keycloak** verwaltet, der auch für andere Anwendungen genutzt werden kann. Gymprint betreibt keine eigene Benutzerverwaltung. | M | N |
| FA-AUTH-12 | **Anmelden mit Passkey:** Mitglieder können in den Einstellungen einen Passkey einrichten und sich danach ohne Passwort mit Fingerabdruck, Face ID oder der Displaysperre des Geräts anmelden. Das Passwort bleibt als Rückfall. Passkeys werden auf der Kontoseite von Keycloak verwaltet (ADR 0120). | S | N |
| FA-AUTH-03 | Abmelden beendet die Sitzung in Gymprint und in Keycloak (Single Logout). | M | N |
| FA-AUTH-04 | Beim ersten Login wird ein Gymprint-Benutzerprofil aus den Keycloak-Angaben angelegt (Name, E-Mail, Sprache). | M | N |
| FA-AUTH-05 | Optional kann die Anmeldung über externe Identitätsanbieter (z. B. Google, Apple) in Keycloak freigeschaltet werden. | K | N |
| FA-AUTH-06 | Vor der ersten Nutzung muss der Sportler die Datenschutzhinweise bestätigen. Die Zustimmung wird mit Version und Zeitpunkt gespeichert. Ändert sich die Version, wird erneut gefragt. | M | V |
| FA-AUTH-07 | Die Datenschutzhinweise erklären transparent: Speicherung auf dem Server, Verarbeitung durch den serverseitigen KI-Trainer, optionale Erinnerungen per Push, sowie für den Kontrahenten-Modus, welche Angaben an Kontrahenten gehen (eigene Einwilligung, FA-RIVAL-02). Der Text der ersten Produktionsfassung liegt in `docs/datenschutz/` (Deutsch und Englisch) mit Verarbeitungsverzeichnis und Schwellwertanalyse zur Datenschutz-Folgenabschätzung. | M | V |
| FA-AUTH-08 | Ein Sportler kann sein Konto samt aller Daten selbst löschen. Die Löschung wird doppelt bestätigt und entfernt auch das Keycloak-Konto. Gemeinsame Beiträge (Gyms, Geräte, für alle vorgeschlagene Übungen) bleiben ohne Bezug zur Person erhalten (FA-GYM-01, FA-EXER-10). | M | V |

### 4.2 Dashboard

| ID | Anforderung | Prio | Herkunft |
|---|---|---|---|
| FA-DASH-01 | Anzeige des Volumens der laufenden Woche als Hauptkennzahl, darunter Trainingszeit und Satzanzahl der Woche; Ausdauerwerte (Arbeitszeit, Strecke) stehen getrennt. Das Volumen eines einzelnen Trainings steht im Ergebnis und in der Historie. (Klärung #23 Punkt 9, E-81) | M | V |
| FA-DASH-02 | Streak-Zähler in **Wochen**: Anzahl zusammenhängend erfüllter Wochen bis heute (Regel FR-03). (Klärung #23 Punkt 10, E-82) | M | V |
| FA-DASH-03 | Wochenaktivität der laufenden Kalenderwoche als Balkenreihe (Höhe nach Trainingszeit, heute ohne Training gestrichelt). | M | V |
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
| FA-PLAN-08 | **Plan teilen per Link:** Weil Mitglieder sich gegenseitig nicht sehen, ist ein Link der einzige Weg, einen Plan weiterzugeben. Der Link wird über das Teilen-Menü des Geräts verschickt. Eine angemeldete Person, die ihn öffnet, sieht eine Vorschau und übernimmt eine Kopie des Plans samt benötigter eigener Übungsdefinitionen. Die Vorschau zeigt nicht, wer geteilt hat (außer der Teilende fügt selbst einen Hinweis hinzu). Der Link ist widerrufbar und hat optional ein Ablaufdatum. Ein Link kann auch offline erzeugt werden; er funktioniert für andere, sobald das eigene Gerät wieder synchronisiert hat. | M | V (LOCALlift teilte eine JSON-Datei) |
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
| FA-WORK-10 | Das aktive Training funktioniert vollständig ohne Netzverbindung. Erfasste Sätze werden lokal gesichert und automatisch übertragen, sobald wieder eine Verbindung besteht (siehe auch FA-PWA-03). | M | V |
| FA-WORK-11 | Ein aktives Training kann auf einem anderen Gerät fortgesetzt werden, sofern der letzte Stand übertragen wurde. | S | N |
| FA-WORK-12 | Nach Abschluss erscheint eine Benachrichtigung mit Planname, Dauer und Satzanzahl, und die App wechselt in die Detailansicht der Einheit. | M | Ü |
| FA-WORK-13 | Übungen während des Trainings überspringen oder eine Übung spontan hinzufügen. | S | N |

### 4.5a Erfassung der Trainingsdaten und Sprachbefehle

Die Erfassung während des Trainings ist die **wichtigste Funktion** von Gymprint. Zwischen zwei Sätzen ist der Sportler außer Atem, hat Kreide oder Schweiß an den Händen und will nicht tippen. Jede Erfassung soll deshalb im Normalfall **ein Tippen oder ein kurzer Sprachbefehl** sein.

| ID | Anforderung | Prio | Herkunft |
|---|---|---|---|
| FA-LOG-01 | **Ein Tippen für den Normalfall:** Der aktive Satz ist mit den wahrscheinlichsten Werten vorbelegt (zuletzt erreichte Werte, sonst Zielwerte, mit Progression aus dem Programm). Wurde der Satz so ausgeführt, genügt „Satz abschließen“. | M | V |
| FA-LOG-02 | **Schnelle Korrektur:** Abweichungen werden mit großen Plus/Minus-Schaltflächen erfasst. Die Gewichtsschritte richten sich nach dem Gerät im aktuellen Gym (z. B. 2 kg bei Kurzhanteln, 5 kg am Kabelzug, 2,5 kg an der Langhantel). Zusätzlich gibt es Schnellchips für typische Abweichungen („−1 Wdh.“, „−2 Wdh.“, „+1 Wdh.“). | M | V |
| FA-LOG-03 | Ein Satz kann nachträglich mit einem Tippen korrigiert oder gelöscht werden, auch nach dem Wechsel zur nächsten Übung. Ein „Rückgängig“ steht nach jeder Erfassung einige Sekunden lang bereit. | M | N |
| FA-LOG-04 | Optional pro Satz: Anstrengung (RPE bzw. Wiederholungen in Reserve) mit einem Tippen auf eine Skala, und eine kurze Notiz. Beides ist standardmäßig ausgeblendet und in den Einstellungen einschaltbar. | S | N |
| FA-LOG-05 | Satzarten: normaler Satz, Aufwärmsatz, Drop-Satz, Satz bis Muskelversagen. Aufwärmsätze zählen nicht in Volumen und Bestwerte. | S | N |
| FA-LOG-06 | Die Erfassung passt sich der Erfassungsart der Übung an (siehe 4.5b): Bei Körpergewichtsübungen wird nur die Wiederholungszahl erfasst, Zusatzgewicht optional; bei Zeitübungen läuft ein Timer; bei Intervallen führt ein Intervall-Timer durch Arbeits- und Pausenphasen; bei Ausdauerübungen werden Dauer, Distanz und Intensität erfasst. | M | V |
| FA-LOG-07 | Die Erfassung funktioniert bei gesperrtem Bildschirm bzw. aus der Benachrichtigung heraus: Während der Pause zeigt eine Benachrichtigung Restzeit und nächsten Satz mit der Aktion „Satz abschließen“, sofern das Gerät das unterstützt. | S | N |
| FA-LOG-08 | **Sprachbefehle:** Alle Erfassungsschritte im aktiven Training können per Sprache ausgeführt werden (siehe FA-VOICE). | M | N |

**Sprachbefehle im aktiven Training**

| ID | Anforderung | Prio | Herkunft |
|---|---|---|---|
| FA-VOICE-01 | **Zuhören im Training:** Ist die App geöffnet und ein Training aktiv, hört sie von selbst auf Sprachbefehle, ohne dass eine Taste gedrückt werden muss. Ein deutlich sichtbares Symbol zeigt dauerhaft an, dass zugehört wird; ein Tippen darauf pausiert das Zuhören. **Überall sonst** (Chat, Erstgespräch, außerhalb eines Trainings) wird per **Sprechtaste** gesprochen: auf die Mikrofonfläche tippen, sprechen, fertig. Liegt die App im Hintergrund oder ist der Bildschirm gesperrt, wird nicht zugehört. | M | N |
| FA-VOICE-01a | Beim Zuhören im Training verwirft die App Gesprochenes, das kein Befehl ist (Gespräche, Umgebungsgeräusche), bereits auf dem Gerät. Nur mögliche Befehle werden weiter ausgewertet. | M | N |
| FA-VOICE-02 | Unterstützte Befehle (Deutsch und Englisch, mit sinngleichen Varianten): Satz abschließen, auch mit Werten („Satz fertig, 80 Kilo, 8 Wiederholungen“, „acht mal achtzig“, „wie geplant“, „gleich wie letztes Mal“); nur Wiederholungen („10 Wiederholungen“) oder nur Gewicht („82,5 Kilo“, „plus 2,5“); Pause überspringen, Pause verlängern („30 Sekunden mehr“); nächste Übung, vorherige Übung; Übung überspringen, auch mit Grund („Gerät belegt“, „Gerät defekt“); Ersatzübung vorschlagen lassen; Satz hinzufügen; letzten Satz rückgängig machen oder korrigieren; Abfragen („Wie viele Sätze noch?“, „Was ist der nächste Satz?“, „Was habe ich letztes Mal geschafft?“); Training beenden (immer mit Rückfrage). | M | N |
| FA-VOICE-03 | Jeder erkannte Befehl wird **sichtbar und hörbar bestätigt**: große Anzeige des Ergebnisses („Satz 3: 80 kg × 8 gespeichert“), kurzer Bestätigungston oder Ansage und Vibration. Ein „Rückgängig“ (per Tippen oder Sprache) bleibt einige Sekunden verfügbar. | M | N |
| FA-VOICE-04 | Ist ein Befehl unklar oder liegen die Werte außerhalb eines plausiblen Bereichs (z. B. 800 kg statt 80 kg, mehr als das Doppelte des letzten Gewichts), fragt die App kurz nach („80 Kilo?“) und speichert erst nach Bestätigung. | M | N |
| FA-VOICE-05 | Gewichte werden in der eingestellten Einheit verstanden (kg oder lbs) und auf die Gewichtsschritte des Geräts geprüft. Dezimalzahlen werden in gesprochener Form erkannt („zweiundachtzig fünf“, „zweiundachtzigeinhalb“). | M | N |
| FA-VOICE-06 | Die Spracherkennung (Sprache zu Text) läuft über ein kleines Whisper-Modell direkt auf dem Gerät (im Browser, ohne Server); keine Aufnahme verlässt das Gerät. Ist ein Gerät zu schwach für das Modell, zeigt die App dies an, und die Bedienung per Tippen bleibt vollständig erhalten. | M | N |
| FA-VOICE-06b | **Auswertung durch das Sprachmodell:** Was ein erkannter Satz bedeutet, wertet das Sprachmodell des KI-Anbieters aus. Es versteht dadurch auch frei formulierte Befehle („mach die letzten beiden gleich wie eben“, „das waren nur sieben, nicht acht“) und Fragen. Gesendet wird nur der erkannte Text mit dem nötigen Zusammenhang des Trainings, anonymisiert. Das Modell liefert nur die Absicht und die Werte; gespeichert wird über dieselbe geprüfte Aktion wie beim Tippen. | M | N |
| FA-VOICE-06c | **Ohne Verbindung** oder wenn das Sprachmodell nicht rechtzeitig antwortet, versteht die App weiterhin die festen Grundbefehle (Satz fertig mit Werten, Wiederholungen, Gewicht, Pause, nächste Übung, überspringen, Timer und Runden, rückgängig), damit die Erfassung per Sprache auch offline funktioniert. Die App zeigt an, dass nur Grundbefehle verfügbar sind. | M | N |
| FA-VOICE-06a | Das Sprachmodell wird beim ersten Einschalten der Spracheingabe nach Rückfrage einmalig geladen (Größe wird angezeigt, Ziel unter 100 MB) und dauerhaft auf dem Gerät gespeichert. Der Download läuft im Hintergrund, kann pausiert werden und ist in den Einstellungen löschbar. Es gibt eine Option „nur im WLAN laden“. | M | V |
| FA-VOICE-07 | Optional werden Ansagen ausgegeben: Pausenende („Noch 10 Sekunden“, „Los geht's“), nächster Satz mit Zielwerten, Bestätigung erfasster Sätze. Ansagen funktionieren mit Kopfhörern und lassen sich einzeln abschalten. | S | N |
| FA-VOICE-08 | Freie Fragen an den KI-Trainer während des Trainings („Wie tief soll ich bei der Kniebeuge gehen?“) werden erkannt und an den Chat weitergegeben, sofern online. Sie unterbrechen die Erfassung nicht. | S | N |
| FA-VOICE-09 | Sprachbefehle sind in den Einstellungen ein- und ausschaltbar. Eine Übersicht der Befehle ist im Training mit einem Tippen erreichbar. | M | N |
| FA-VOICE-10 | Aufnahmen werden nicht gespeichert. Gespeichert wird nur das Ergebnis (der Satz) mit dem Hinweis, dass er per Sprache erfasst wurde. | M | N |

### 4.5b Erfassungsarten je Übung und gespeicherte Übungseinstellungen

| ID | Anforderung | Prio | Herkunft |
|---|---|---|---|
| FA-TYPE-00 | **Kernfunktion:** Der volle Umfang der Erfassungsarten (Abschnitt 5a) ist Pflicht und gehört zur ersten Fassung. Jede Art ist durchgängig umgesetzt: Planung, Erfassung per Tippen und Sprache, Timer, Historie, Bestleistungen, Statistik, Programme des Agenten und Offline-Betrieb. | M | N |
| FA-TYPE-01 | Jede Übung hat eine **Standard-Erfassungsart** aus einer festen Liste (Abschnitt 5a). Sie kommt aus der Übungsbibliothek, bei Geräten mit Herstellerdaten optional aus dem Gerätemodell (z. B. Laufband: Ausdauer). | M | N |
| FA-TYPE-02 | Planung, Erfassung, Anzeige in der Historie, Volumen und Bestwerte richten sich nach der Erfassungsart. Beispiele: Wiederholungen mit Gewicht ergeben Volumen in kg; Halten auf Zeit ergibt die längste Haltezeit; Intervalle ergeben Runden, Arbeitszeit und optional Intensität; Ausdauer ergibt Distanz, Dauer und Tempo. | M | N |
| FA-TYPE-03 | Der Sportler kann für eine Übung eine andere passende Erfassungsart wählen (z. B. Rudergerät als Intervall statt Dauerlauf, Kniebeuge je Seite bei Bulgarian Split Squat, Klimmzug mit Unterstützungsgewicht). Die Auswahl ist auf die für die Übung sinnvollen Arten beschränkt. | M | N |
| FA-TYPE-04 | **Intervalle:** Arbeitszeit, Pausenzeit, Rundenzahl und optional Intensität je Phase (z. B. Stufe, Watt, Geschwindigkeit, Steigung) sind einstellbar. Vorlagen für gängige Formate (z. B. 20/10 × 8, 40/20 × 10, 1 Minute an / 1 Minute aus). Der Intervall-Timer kündigt Phasenwechsel mit Ton, Vibration und optionaler Ansage an. | M | N |
| FA-TYPE-05 | **Ausdauer:** Ziel nach Dauer, Distanz oder beidem; erfasst werden Dauer, Distanz, optional Intensität bzw. Stufe, Steigung, Kalorien laut Gerät und Herzfrequenz (manuell). | M | N |
| FA-TYPE-06 | **Halten auf Zeit:** Zielzeit je Satz, Timer mit Countdown oder Stoppuhr, optional Zusatzgewicht. | M | N |
| FA-TYPE-07 | **Einseitig:** Wiederholungen bzw. Zeit werden je Seite erfasst (links, rechts); ein Satz gilt als abgeschlossen, wenn beide Seiten erfasst sind. | M | N |
| FA-TYPE-08 | **Gewicht und Strecke** (z. B. Farmer's Walk, Schlittenschieben): Gewicht und Distanz bzw. Zeit je Durchgang. | M | N |
| FA-TYPE-09 | **Unterstützt** (z. B. Klimmzug- oder Dip-Maschine): Unterstützungsgewicht statt Zusatzgewicht; Fortschritt bedeutet weniger Unterstützung. | M | N |
| FA-TYPE-10 | **Runden-Formate** wie AMRAP (so viele Runden wie möglich in fester Zeit) und EMOM (jede Minute eine Aufgabe) für Zirkel aus mehreren Übungen. | M | N |
| FA-TYPE-11 | **Supersätze und Zirkel:** Übungen können im Plan gruppiert werden; das Training wechselt dann nach jedem Satz automatisch zur nächsten Übung der Gruppe und erst nach der Gruppe in die Pause. | M | N |
| FA-SET-EX-01 | **Übungseinstellungen speichern:** Alle Einstellungen, die der Sportler für eine Übung wählt, werden gespeichert und **beim nächsten Training automatisch wiederverwendet**: Erfassungsart und ihre Parameter (z. B. Intervalllängen, Rundenzahl, Zielzeit, je Seite), Satzanzahl, Pausenzeit, zuletzt erreichte Werte und Geräteeinstellungen. | M | N |
| FA-SET-EX-02 | **Geräteeinstellungen:** Je Übung und Gerät können frei benannte Einstellungen hinterlegt werden (z. B. „Sitzhöhe 4“, „Rückenpolster 2“, „Griff breit“, „Kabelhöhe 7“). Sie werden je Gym gespeichert, weil gleiche Übungen in verschiedenen Gyms unterschiedliche Geräte nutzen, und beim nächsten Training gut sichtbar angezeigt. Bei Herstellermodellen werden die verstellbaren Punkte als Vorschlag angeboten, sofern die Herstellerdaten sie enthalten. | M | N |
| FA-SET-EX-03 | Ändert der Sportler Einstellungen während des Trainings (z. B. kürzere Intervalle, andere Sitzhöhe, eine Runde mehr), gelten sie sofort und werden beim Abschluss als neue Übungseinstellungen gespeichert. Der Plan selbst bleibt unverändert; beim Abschluss fragt die App einmalig, ob geänderte Zielwerte auch in den Plan übernommen werden sollen. Bei einem Programm des Agenten gilt die Übernahme als manuelle Anpassung (FA-PROG-19). | M | N |
| FA-SET-EX-04 | Übungseinstellungen sind im Übungs-Konfigurator und in der Übungsbibliothek einsehbar, änderbar und zurücksetzbar. | M | N |
| FA-SET-EX-05 | Übungseinstellungen gelten für alle Pläne, in denen die Übung vorkommt. Abweichende Zielwerte im Plan haben für die Zielwerte Vorrang; Erfassungsart-Parameter und Geräteeinstellungen kommen immer aus den Übungseinstellungen, sofern im Plan nichts anderes festgelegt ist. | M | N |
| FA-SET-EX-06 | Der Agent berücksichtigt Erfassungsart und Übungseinstellungen bei Planerstellung und Aktualisierung und erklärt Änderungen daran wie andere Änderungen (FA-PROG-11). | M | N |

### 4.6 Trainingshistorie

| ID | Anforderung | Prio | Herkunft |
|---|---|---|---|
| FA-HIST-01 | Chronologische Liste aller Einheiten, gruppiert nach Monaten, mit Datum, Planname, Dauer, Volumen und Satzanzahl. | M | Ü |
| FA-HIST-02 | Detailansicht mit allen Übungen und jedem protokollierten Satz sowie Volumen und bestem Set pro Übung. | M | Ü |
| FA-HIST-03 | Nachträgliches Korrigieren oder Löschen einer Einheit. | S | N |
| FA-HIST-04 | Fortschrittsansicht pro Übung (Verlauf von bestem Gewicht und Volumen über die Zeit). | S | N |

### 4.6a Trainingstage (vordefiniert, aber variabel)

| ID | Anforderung | Prio | Herkunft |
|---|---|---|---|
| FA-DAY-01 | Jedes Programm hat einen **Wochenplan**: Jeder Trainingstag des Programms (z. B. „Tag A Push“) ist einem Wochentag zugeordnet. Die Zuordnung entsteht aus den bevorzugten Wochentagen im Fitnessprofil bzw. dem Erstgespräch und wird bei manuellen Plänen vom Sportler festgelegt. | M | N |
| FA-DAY-02 | Die Trainingstage sind **variabel**: Der Sportler kann einen Trainingstag auf einen anderen Tag verschieben, zwei Tage tauschen, einen Tag ausfallen lassen oder an einem nicht geplanten Tag trainieren. Verschieben gilt für diese Woche; auf Wunsch wird der Wochenplan dauerhaft geändert. | M | N |
| FA-DAY-03 | Die App schlägt immer den **nächsten fälligen Trainingstag** in der Reihenfolge des Programms vor, unabhängig vom Wochentag. Wurde „Tag A“ am Montag ausgelassen, steht er am Dienstag weiter als nächster an, statt übersprungen zu werden. Der Sportler kann einen anderen Tag wählen. | M | N |
| FA-DAY-04 | Ein Training auf einen anderen als den geplanten Tag zählt als erledigter Trainingstag. Für die Trainingstreue zählt, ob die geplante Anzahl Einheiten pro Woche erreicht wurde, nicht der genaue Wochentag. | M | N |
| FA-DAY-05 | Erinnerungen richten sich nach dem Wochenplan inklusive Verschiebungen (z. B. „Heute: Tag B Pull“). An Tagen ohne geplantes Training wird nicht erinnert. Die freie Erinnerungszeit aus FA-NOTI-01 bleibt als Alternative für Sportler ohne Programm. | M | V |
| FA-DAY-06 | Eine Wochenübersicht (Kalender) zeigt geplante, erledigte, verschobene und ausgelassene Trainingstage sowie Einheiten außerhalb des Plans. | M | N |
| FA-DAY-07 | Häufige Verschiebungen fließen in die Programmaktualisierung ein: Der Agent kann vorschlagen, den Wochenplan an die tatsächlich genutzten Tage anzupassen (mit Begründung und Zustimmungspflicht wie in 4.16). | S | N |

### 4.6b Trainingszeit und Ergebnis des Trainings

| ID | Anforderung | Prio | Herkunft |
|---|---|---|---|
| FA-RES-01 | **Trainingszeit:** Erfasst werden Beginn, Ende und Gesamtdauer sowie die aktive Zeit (Sätze, Intervalle, Ausdauer) und die Pausenzeit. Zusätzlich die Dauer je Übung. Eine vergessene Beendigung wird erkannt (z. B. mehr als 30 Minuten ohne Eingabe), und die App schlägt beim Beenden das Ende nach der letzten Eingabe vor. | M | V |
| FA-RES-02 | **Ergebnis des Trainings:** Nach dem Beenden zeigt eine Zusammenfassung: Dauer (aktiv und Pause), Satzanzahl, Volumen (Kraft), Arbeitszeit und Distanz (Ausdauer, Intervalle), **Planerfüllung** (erledigte gegen geplante Sätze bzw. Runden in Prozent), **neue Bestleistungen** je Übung, **Vergleich mit dem letzten Training desselben Trainingstags** (mehr, gleich, weniger je Übung) sowie übersprungene und ersetzte Übungen. | M | V |
| FA-RES-03 | Optional bewertet der Sportler das Training mit einem Tippen (Gefühl von 1 bis 5) und ergänzt eine Notiz. Beides fließt in die Programmaktualisierung ein. | S | N |
| FA-RES-04 | **Bestleistungen** werden automatisch erkannt, je Erfassungsart: schwerstes Gewicht bei gegebener Wiederholungszahl, geschätztes Maximum, meiste Wiederholungen, längste Haltezeit, schnellstes Tempo über eine Distanz, meiste Runden. Neue Bestleistungen werden im Training sofort und in der Zusammenfassung hervorgehoben. | M | N |
| FA-RES-05 | Das Ergebnis wird an der Trainingseinheit gespeichert und ist in der Historie und Statistik abrufbar. | M | V |

### 4.6c Statistik mit Diagrammen

Die Statistik ist ein eigener Bereich. Die Diagramme werden hier nur fachlich beschrieben; die Darstellung steht im Dokument zum Aufbau.

| ID | Anforderung | Prio | Herkunft |
|---|---|---|---|
| FA-STAT-01 | Zeitraum wählbar: 4 Wochen, 3 Monate, 6 Monate, 1 Jahr, gesamt. Alle Diagramme und Kennzahlen folgen dem gewählten Zeitraum. | M | N |
| FA-STAT-02 | **Kennzahlen oben:** Anzahl Trainings, Trainingszeit gesamt, durchschnittliche Dauer je Training, Trainingstreue (erreichte gegen geplante Einheiten), aktuelle und längste Streak in Wochen (FR-03; die längste ist die längste Folge erfüllter Wochen im Zeitraum), Anzahl neuer Bestleistungen, jeweils mit Veränderung zum vorherigen gleich langen Zeitraum. | M | N |
| FA-STAT-03 | **Trainingshäufigkeit:** Diagramm der Trainings je Woche mit der geplanten Anzahl als Ziellinie. | M | N |
| FA-STAT-04 | **Trainingszeit:** Diagramm der Trainingszeit je Woche, aufgeteilt in Kraft, Intervall und Ausdauer, optional mit Anteil aktiver Zeit. | M | N |
| FA-STAT-05 | **Volumen:** Diagramm des Volumens je Woche, wahlweise gesamt oder aufgeteilt nach Muskelgruppen. | M | N |
| FA-STAT-06 | **Muskelgruppen-Verteilung:** Sätze je Muskelgruppe im Zeitraum als Rangfolge, mit Hinweis auf vernachlässigte Gruppen. | M | N |
| FA-STAT-07 | **Fortschritt je Übung:** Auswahl einer Übung, Verlauf der wichtigsten Kennzahl je Erfassungsart über die Zeit (Kraft: bestes Gewicht und geschätztes Maximum; Körpergewicht: meiste Wiederholungen; Halten: längste Zeit; Ausdauer: Tempo und Distanz; Intervall: Runden bzw. Intensität). Bestleistungen sind markiert, Wechsel der Programmversion als senkrechte Markierung erkennbar. Ersetzt und erweitert FA-HIST-04. | M | V |
| FA-STAT-08 | **Aktivitätskalender:** Jahres- bzw. Monatsübersicht, in der jeder Tag nach Trainingszeit abgestuft gekennzeichnet ist. | S | N |
| FA-STAT-09 | **Planerfüllung:** Verlauf der Planerfüllung je Training bzw. Woche. | S | N |
| FA-STAT-10 | **Körperdaten:** Verlauf von Körpergewicht und Körperfett, nur mit Einwilligung für Gesundheitsangaben. | S | N |
| FA-STAT-11 | **Bestleistungen:** Liste aller aktuellen Bestleistungen je Übung mit Datum, filterbar nach Muskelgruppe. | M | N |
| FA-STAT-12 | **Ernährung:** Verlauf von Kalorien und Protein gegen das Tagesziel. | K | N |
| FA-STAT-13 | Jedes Diagramm lässt sich antippen, um die genauen Werte eines Punkts zu sehen, und bietet eine Tabellenansicht derselben Daten. Die Diagramme sind eigene, schlanke Gymprint-Komponenten (SVG) im eigenen Design, keine fremde Diagrammbibliothek. | M | N |
| FA-STAT-14 | Die Statistik zeigt offline den zuletzt geladenen Stand mit Hinweis. | M | N |
| FA-STAT-15 | Der Agent kann im Chat auf die Statistik zugreifen und sie erklären („Wie hat sich mein Bankdrücken in den letzten drei Monaten entwickelt?“). | S | N |

### 4.7 Übungsbibliothek

| ID | Anforderung | Prio | Herkunft |
|---|---|---|---|
| FA-EXER-01 | **Solide, möglichst große Grundlage:** Die gemeinsame Bibliothek startet mit so vielen Übungen wie möglich; eine Obergrenze gibt es nicht. Der Grundbestand liegt als Datendatei vor ([`daten/uebungen-grundbestand.json`](daten/uebungen-grundbestand.json), Stand 13.11.2026: 1.520 Übungen, siehe [Übungs-Grundbestand](06-uebungs-grundbestand.md)). Er vereint einen eigenen Bestand mit frei nutzbaren Übungssammlungen und eigenen Ergänzungen und deckt alle Muskelgruppen, Bewegungsmuster, Equipment-Arten und Erfassungsarten ab. Jede Übung hat Namen in Deutsch und Englisch und normierte Angaben. Übungen aus fremden Quellen sind als „ungeprüft“ gekennzeichnet, bis sie fachlich geprüft sind; deutsche Beschreibungen werden schrittweise ergänzt. Der Bestand wird fortlaufend erweitert, sobald weitere frei nutzbare Quellen vorliegen. | M | V |
| FA-EXER-02 | Jede Übung hat normierte Werte für Kategorie, Bewegungsmuster, Equipment, Muskelgruppen und Schwierigkeit (siehe Abschnitt 5). | M | V (Normierung aus `EXERCISE.md`) |
| FA-EXER-03 | Name und Beschreibung sind mehrsprachig (Deutsch, Englisch). | M | V |
| FA-EXER-04 | Sportler suchen und filtern nach Freitext, Muskelgruppe, Equipment und Schwierigkeit. | M | Ü |
| FA-EXER-05 | **Händisch erweitern:** Sportler legen eigene Übungen an, bearbeiten und löschen sie. Eigene Übungen sind zunächst nur für sie sichtbar. | M | Ü |
| FA-EXER-10 | Eine eigene Übung kann **für alle vorgeschlagen** werden. Übungen, die einem gemeinsam genutzten Gerät zugeordnet werden (FA-GYM-31), werden automatisch vorgeschlagen. Vorgeschlagene Übungen sind für alle sofort auffindbar und nutzbar, tragen aber das Kennzeichen „von Mitgliedern, ungeprüft“, bis ein Administrator sie geprüft, bei Bedarf korrigiert oder mit einer vorhandenen Übung zusammengeführt hat. Löscht die vorschlagende Person ihr Konto, bleibt eine vorgeschlagene Übung ohne Bezug zur Person erhalten (anonymisiert wie Gym-Beiträge, FA-GYM-01); nur private eigene Übungen werden gelöscht. (Klärung #23 Punkt 11, E-83) | M | N |
| FA-EXER-11 | **Erweitern durch den Agenten:** Fragt ein Sportler nach einer Übung, die es in der Bibliothek nicht gibt (im Chat, im Erstgespräch, beim Planwunsch oder über „Übung nicht gefunden? Trainer fragen“ in der Suche), sucht der Agent im Web danach. Findet er verlässliche Angaben, legt er die Übung an: Name, Beschreibung der Ausführung in eigenen Worten, Muskelgruppen, Equipment, Bewegungsmuster, Schwierigkeit, Erfassungsart, in Deutsch und Englisch. | M | N |
| FA-EXER-12 | Eine vom Agenten angelegte Übung zeigt ihre **Herkunft und Quellen**: Kennzeichen „vom Trainer ergänzt, ungeprüft“ und die Links der verwendeten Webseiten. Der Sportler sieht die Übung vor dem Speichern als Vorschau und bestätigt sie; er kann sie danach sofort verwenden. Sie wird wie in FA-EXER-10 für alle vorgeschlagen. | M | N |
| FA-EXER-13 | Findet der Agent nichts Verlässliches oder widersprechen sich die Quellen, legt er **keine** Übung an und erfindet nichts. Er sagt das, nennt ähnliche vorhandene Übungen und bietet an, die Übung von Hand anzulegen. | M | N |
| FA-EXER-14 | Vor dem Anlegen prüft die App auf Dubletten (gleicher oder ähnlicher Name, Synonyme, anderer Sprachname) und bietet stattdessen die vorhandene Übung an. | M | N |
| FA-EXER-15 | An die Websuche geht nur der Name der gesuchten Übung, keine Angaben zur Person. Die Websuche ist nur online verfügbar und zählt zum Tageskontingent des Trainers. Texte und Bilder fremder Seiten werden nicht übernommen. | M | N |
| FA-EXER-06 | Eine Übung, die in einem Plan verwendet wird, kann nicht gelöscht werden. Der Sportler erhält einen Hinweis. | M | Ü |
| FA-EXER-07 | Globale Übungen kann ein Sportler nicht verändern, aber als eigene Variante kopieren. | M | N |
| FA-EXER-08 | Der KI-Trainer kann auf Wunsch eine Übungsbeschreibung generieren. | S | Ü |
| FA-EXER-09 | Administratoren pflegen die gemeinsame Bibliothek (anlegen, ändern, deaktivieren, Massenimport) und prüfen vorgeschlagene Übungen von Mitgliedern und vom Agenten (freigeben, korrigieren, zusammenführen, ablehnen). Deaktivierte Übungen bleiben in bestehenden Plänen und Historien erhalten; abgelehnte Vorschläge bleiben als eigene Übung bei der Person, die sie angelegt hat. | M | N |
| FA-EXER-16 | **Ausführung zeigen:** Übungen zeigen ihre Bewegung als kurze Animation (eigene 3D-Renderings, arbeitende Muskeln hervorgehoben), damit auch Neulinge die Ausführung verstehen. Die Animation läuft stumm in Schleife, lässt sich anhalten, startet bei „Bewegung reduzieren“ und im Datensparmodus nicht von selbst und ist nach dem ersten Abruf offline verfügbar. Jede Übung hat eine Vorschau, auch eigene und neu hinzugefügte: ohne eigenen Clip zeigt sie den Clip ihres Bewegungsmusters (passend zum Gerät) mit dem Hinweis, dass er das Muster zeigt. Zuerst die Kernübungen und Musterclips, danach Clips je Übung (ADR 0118). | S | N |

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
| FA-NUTR-08 | **Essen per Foto:** Die Person fotografiert ihr Essen oder wählt ein Bild. Das Sprachmodell erkennt die Lebensmittel und schätzt die Mengen, die App holt die Nährwerte je 100 g aus Datenbanken im Internet (USDA FoodData Central, Open Food Facts) oder von der Nährwerttabelle auf dem Foto und nennt die Quelle; ohne Treffer gilt eine gekennzeichnete Schätzung. Die Person prüft Name, Menge und Quelle, erst „Eintragen“ speichert. Nur mit „KI-Trainer verwenden“ und Verbindung; das Bild wird nicht gespeichert. (ADR 0128) | S | N |

### 4.9 KI-Trainer (serverseitiger Agent)

| ID | Anforderung | Prio | Herkunft |
|---|---|---|---|
| FA-AI-01 | Chat mit dem KI-Trainer auf Deutsch (oder in der gewählten App-Sprache), motivierend, konkret und kurz, ohne medizinische Diagnosen. | M | Ü |
| FA-AI-02 | Wissensfragen (Technik, Häufigkeit, Satz- und Wiederholungszahlen, Regeneration, Ernährung, Motivation) beantwortet der Trainer direkt. | M | Ü |
| FA-AI-03 | Der Trainer kann einen vollständigen Trainingsplan erstellen und speichern. Er verwendet nur Übungen, die in der Bibliothek des Sportlers vorhanden sind. Muskelgruppen, Equipment, Niveau und Trainingsfokus werden aus der Anfrage übernommen. Ist ein Heim-Gym gewählt, werden nur dort ausführbare Übungen verwendet. Für ein vollständiges, regelmäßig aktualisiertes Programm siehe 4.16. | M | V |
| FA-AI-04 | Für mehrere Pläne in einer Anfrage (z. B. Push/Pull/Beine) erstellt der Trainer je Split einen Plan. | M | Ü |
| FA-AI-05 | Der Trainer kann die Trainingshistorie und vorhandene Pläne lesen, um Fortschritt zu analysieren und Feedback zu geben. Er erfindet keine Nutzerdaten. | M | Ü |
| FA-AI-06 | Der Trainer kann einem bestehenden Plan eine Übung hinzufügen und fehlende Übungen anlegen; unbekannte Übungen recherchiert er dafür im Web (FA-EXER-11 bis FA-EXER-15). | M | Ü |
| FA-AI-07 | Jede Aktion des Trainers wird im Chat als Chip angezeigt (z. B. „Trainingsplan erstellt", „Trainingsverlauf gelesen"), inklusive Erfolg oder Fehler. | M | Ü |
| FA-AI-08 | Antworten erscheinen fortlaufend (gestreamt), während sie entstehen. | M | Ü |
| FA-AI-09 | Die Verarbeitung läuft auf dem Server weiter, auch wenn der Sportler die Seite wechselt oder die App schließt. Ist die Antwort fertig, erscheint ein Hinweis in der App oder eine Push-Benachrichtigung. | M | V |
| FA-AI-10 | Konversationen werden gespeichert, sind auf allen Geräten sichtbar und können einzeln oder alle gelöscht werden. Beim Öffnen der App beginnt ein neuer Chat; frühere stehen im Chat-Verlauf und lassen sich dort öffnen und weiterführen (ADR 0124). | M | V |
| FA-AI-11 | Schnellaktionen: „Plan analysieren", „Trainingstipp", „Regeneration", „Neuer Plan". | M | Ü |
| FA-AI-12 | Spracheingabe über das Mikrofon in Chat und Erstgespräch. Die Umwandlung in Text erfolgt mit demselben Whisper-Modell auf dem Gerät wie bei den Sprachbefehlen; der erkannte Text erscheint im Eingabefeld und wird erst nach Absenden verarbeitet. | S | Ü |
| FA-AI-13 | Statusanzeige des Trainers in der Navigation: blau = arbeitet, rot = Fehler, gelb = Aktion erforderlich. | M | Ü |
| FA-AI-14 | Der KI-Trainer kann pro Sportler in den Einstellungen deaktiviert werden. Dann werden keine Daten an das Sprachmodell übergeben. | M | Ü |
| FA-AI-15 | Ohne Netzverbindung ist der Chat gesperrt und zeigt einen verständlichen Hinweis. | M | N |
| FA-AI-16 | Pro Sportler läuft höchstens eine Anfrage gleichzeitig. Ein Tageskontingent verhindert übermäßige Nutzung. | M | N |
| FA-AI-17 | Administratoren können eine Debug-Ansicht aktivieren, die Agenten-Schritte, Werkzeugaufrufe und Ergebnisse zeigt. Für Sportler ist sie nicht sichtbar. | S | V |
| FA-AI-18 | **Training von heute anpassen:** Sagt der Sportler, wie viel Zeit er heute hat (z. B. „Ich habe heute nur 30 Minuten“), erstellt der Trainer eine kürzere Fassung des fälligen Trainingstags nur für heute (10 bis 180 Minuten). Gekürzt wird nach festen Regeln: Grundübungen bleiben zuerst erhalten, dann werden Sätze und lange Pausen verringert, zuletzt Übungen entfernt; mindestens eine Übung bleibt. Plan und Programm bleiben unverändert, je Tag gibt es höchstens eine solche Fassung. Der Chat zeigt den Chip „Kurzes Training für heute erstellt“, das Dashboard die Fassung unter „Heute fällig“. (#106) | S | N |
| FA-AI-19 | **Kosten je Person:** Jeder Aufruf eines Sprachmodells wird mit Zweck, Modell und Token-Arten (Eingabe, Zwischenspeicher schreiben und lesen, Ausgabe) der Person zugeordnet und mit dem am Tag gültigen Preis bewertet; spätere Preisänderungen ändern gespeicherte Werte nicht. Der Sportler sieht unter Einstellungen → KI-Trainer → „Verbrauch“ den laufenden Monat, die letzten sechs Monate und die Aufteilung nach Art (Chat, Pläne, Sprachbefehle, Geräte per Foto, Websuche, automatische Vorschläge), Administratoren die Kosten je Person für einen Monat. Die Werte sind Teil der Datenauskunft und werden mit dem Konto gelöscht. (#254, ADR 0110) | S | N |
| FA-AI-20 | **Kostenumlage über Stripe:** Ist die Abrechnung eingeschaltet, werden die KI-Kosten aus FA-AI-19 ohne Aufschlag an die Person weitergegeben, in Euro zum EZB-Referenzkurs des Verbrauchstags, monatlich über Stripe eingezogen. Die Person bestätigt unter Einstellungen → KI-Trainer → „Verbrauch“ die Kostenumlage und hinterlegt einmal ein Zahlungsmittel (Karte, SEPA-Lastschrift oder PayPal) auf der Seite von Stripe; Ändern und Quittungen über „Zahlungen verwalten“. Die Zahlungsgebühr wird so hochgerechnet, dass nach Abzug der Gebühren genau die KI-Kosten übrig bleiben, und erscheint als eigene Position; Abweichungen zur tatsächlichen Gebühr werden im Folgemonat ausgeglichen. Beträge unter dem Mindestbetrag (5 €) werden höchstens zweimal in Folge übertragen. Ohne Zahlungsmittel oder bei offener Rechnung nach dem letzten Einzugsversuch ist nur der KI-Trainer gesperrt, nach Zahlung sofort wieder frei. Administratoren sehen je Mitglied Zahlungsstand, letzten Einzug und offenen Betrag und können die Weitergabe ab einem Tag aussetzen (der Betreiber trägt die Kosten, keine Meldung, keine Sperre) oder wieder einschalten (protokolliert). Gymprint speichert keine Zahlungsmitteldaten; an Stripe gehen nur E-Mail, Betrag und Kundennummer. (#255, ADR 0112) | S | N |
| FA-AI-21 | **Trainingsplan vom Foto:** Im Chat des KI-Trainers kann die Person einen Trainingsplan fotografieren oder ein Bild aus der Galerie wählen (Ausdruck, Handschrift, Bildschirmfoto einer anderen App). Der Trainer liest je Trainingstag einen Plan mit Übungen und Sätzen; die App ordnet jede Übung der Bibliothek oder einer eigenen Übung zu und zeigt eine Vorschau, in der die Person Namen, Zuordnungen und die zu übernehmenden Pläne prüft und ändert. Erst „Übernehmen“ legt die Pläne an. Das Bild geht ohne Metadaten an das Sprachmodell, wird nicht gespeichert und erscheint nicht im Chatverlauf. (ADR 0122) | S | N |
| FA-AI-22 | **Gerät vom Foto erklären:** Im Chat des KI-Trainers kann die Person ein Trainingsgerät fotografieren oder ein Foto aus der Galerie wählen. Der Trainer erkennt das Gerät, erklärt kurz, was es ist, wie man es benutzt und welche Muskeln es trainiert, nennt die Übungen daran und fragt, ob es zum aktiven Gym hinzukommen soll; ist es dort schon hinterlegt, nennt er die Anzahl und fragt, ob eines dazukommen soll. Erst „Ja“ ändert das Gym. Das Bild geht ohne Metadaten an das Sprachmodell, wird nicht gespeichert und erscheint nicht im Chatverlauf. (ADR 0123) | S | N |

### 4.10 Erinnerungen und Benachrichtigungen

| ID | Anforderung | Prio | Herkunft |
|---|---|---|---|
| FA-NOTI-01 | Trainingserinnerungen mit frei wählbarer Uhrzeit und Wochentagen (Mo bis So). | M | Ü |
| FA-NOTI-02 | Erinnerungen werden serverseitig per Web Push zugestellt und funktionieren auch bei geschlossener App. | M | V |
| FA-NOTI-03 | Die Erinnerung richtet sich nach der Zeitzone des Sportlers. | M | N |
| FA-NOTI-04 | Ein Tippen auf die Benachrichtigung öffnet die App direkt im passenden Bereich. | M | Ü |
| FA-NOTI-05 | Push-Abonnements gelten pro Gerät und lassen sich einzeln entfernen. | S | N |
| FA-NOTI-06 | Ist die Erlaubnis blockiert, zeigt die App, wie sie im Browser freigegeben wird. | M | Ü |
| FA-NOTI-07 | Mitteilungen und Reaktionen aus dem Kontrahenten-Modus kommen als Push-Benachrichtigung (4.17). Sie sind getrennt von den Erinnerungen einstellbar: Ruhezeiten, einzelne Kontrahenten stummschalten, Details in der Benachrichtigung verbergen. | M | N |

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
| FA-SET-13 | Bereich „Kontrahenten“: Modus ein oder aus, Werte bei Bestleistungen mitteilen ja oder nein, Ruhezeiten, Details verbergen, Liste der Kontrahenten und blockierten Personen. Der angezeigte Name und das Geschlecht für die Reaktionstexte kommen aus Konto bzw. Fitnessprofil und werden dort geändert. | M | N |

### 4.12 Installation und App-Verhalten

| ID | Anforderung | Prio | Herkunft |
|---|---|---|---|
| FA-PWA-01 | Die App ist als PWA installierbar. Android erhält einen Installationsdialog, iOS eine Anleitung („Teilen" und „Zum Home-Bildschirm"). | M | Ü |
| FA-PWA-02 | Steht eine neue Version bereit, erscheint ein Hinweis mit „Jetzt aktualisieren". Ungesicherte Trainingsdaten gehen dabei nicht verloren. | M | Ü |
| FA-PWA-03 | **Die gesamte App ist offline nutzbar**: Dashboard, Pläne (anlegen, bearbeiten, löschen), Training, Historie, Statistik, Übungsbibliothek, Ernährung, Gyms und Geräte pflegen, Fitnessprofil, Einstellungen, Import und Export. Alle Änderungen werden lokal gespeichert und automatisch synchronisiert, sobald eine Verbindung besteht. Ein Zähler zeigt nicht übertragene Änderungen. | M | V |
| FA-PWA-04 | **Ausnahmen ohne Verbindung:** die KI-Unterstützung (Chat, Erstgespräch, Planvorschläge, Beschreibungen generieren), außerdem Anmeldung bzw. Registrierung bei Keycloak, Kontolöschung, Verbinden mit einem neuen Kontrahenten, Übernahme eines fremden geteilten Plans und die Suche nach Gyms, die nicht lokal gespiegelt sind. Die App erklärt diese Ausnahmen an der jeweiligen Stelle. | M | N |
| FA-PWA-05 | Konflikte durch Änderungen auf mehreren Geräten werden automatisch zusammengeführt, wo das eindeutig ist; sonst zeigt die App beide Fassungen und lässt wählen. | M | N |

### 4.13 Administration

| ID | Anforderung | Prio | Herkunft |
|---|---|---|---|
| FA-ADM-01 | Pflege der globalen Übungsbibliothek inklusive Import einer versionierten Übungsdatei. | M | N (ersetzt `exercises.json`) |
| FA-ADM-02 | Konfiguration des KI-Trainers: Modell-Endpunkt, Modellname, Kontingente, Debug-Freigabe. Änderungen wirken ohne Neuauslieferung. | M | N (ersetzt `model.json`) |
| FA-ADM-03 | Pflege der Datenschutzhinweise mit Versionsnummer. | M | N |
| FA-ADM-04 | Betriebsansichten: Gesundheit, Metriken, Konfiguration, Log-Level (Spring Boot Actuator). | M | N |
| FA-ADM-05 | Übersicht über anonymisierte Kennzahlen (Anzahl aktiver Konten, KI-Anfragen pro Tag, Fehlerquote). Keine personenbezogenen Trainingsdaten. | S | N |
| FA-ADM-06 | Benutzerverwaltung (Sperren, Rollen) erfolgt in Keycloak, nicht in Gymprint. | M | N |
| FA-ADM-07 | Pflege des globalen Gerätekatalogs (Gerätetypen, Equipment-Klasse, Eigenschaften) und der globalen Zuordnung von Übungen zu Gerätetypen. | M | N |
| FA-ADM-08 | Moderation der Gym-Daten: gemeldete Änderungen prüfen, zurücksetzen, Gyms zusammenführen oder sperren, Personen von der Gym-Pflege ausschließen. | M | N |
| FA-ADM-10 | Verwaltung der Herstellerquellen (Art, Adresse, Abfrageintervall, Lizenzhinweis, aktiv) mit Status der letzten Abfrage und einer Prüfliste für unsichere Zuordnungen. | M | N |
| FA-ADM-09 | Konfiguration der Planaktualisierung: Signale für die nächtliche Einzelfallentscheidung (FR-31), Zeitfenster des nächtlichen Laufs, Höchstzahl manueller Auslösungen pro Tag, Gültigkeitsdauer von Vorschlägen, maximale Anzahl Austausche je Vorschlag. | M | N |

### 4.14 Gyms und Geräteerfassung (Pflege durch die Community)

Jedes eingerichtete Gym wird mit seinen Geräten dauerhaft gespeichert. **Die Sportler selbst halten die Daten aktuell.** Es gibt keine eigene Verwalterrolle; jede angemeldete Person kann Gyms anlegen und Geräte pflegen. Die Pflege soll so einfach wie möglich sein, deshalb geschieht ein großer Teil nebenbei während des Trainings und mit einem Tippen. Wo möglich werden Herstellerdaten automatisch übernommen (siehe 4.14a).

| ID | Anforderung | Prio | Herkunft |
|---|---|---|---|
| FA-GYM-01 | Jede angemeldete Person kann ein Gym anlegen. Das Gym und sein Gerätebestand bleiben dauerhaft gespeichert und stehen allen Personen zur Verfügung, auch wenn die anlegende Person ihr Konto löscht (die Beiträge werden dann anonymisiert). | M | N |
| FA-GYM-02 | Vor dem Anlegen prüft die App anhand von Name und Ort, ob das Gym schon existiert, und schlägt mögliche Dubletten vor. | M | N |
| FA-GYM-03 | Für jedes Gym wird der Gerätebestand erfasst: Gerätetyp, optional Hersteller und Modell, Anzahl, Bereich im Gym (z. B. „Freihantelbereich") und Status (verfügbar, defekt, entfernt). | M | N |
| FA-GYM-04 | Für Freigewichte und verstellbare Geräte werden Gewichtsbereich und Gewichtsschritte erfasst (z. B. Kurzhanteln 2 bis 40 kg in 2-kg-Schritten). Ist ein Herstellermodell gewählt, werden diese Werte aus den Herstellerdaten vorbelegt. | M | N |
| FA-GYM-05 | Für jedes Gym ist ersichtlich, welche Übungen der Bibliothek dort ausführbar sind. Die Ableitung erfolgt über die Geräte-Übungs-Zuordnung. Körpergewichtsübungen ohne Gerät gelten in jedem Gym als ausführbar. | M | N |
| FA-GYM-06 | Jede Person kann Geräte hinzufügen, ändern, als defekt oder entfernt markieren und die Übungszuordnung für dieses Gym ergänzen oder einschränken. | M | N |
| FA-GYM-07 | **Schnelles Einrichten:** Im MVP kann ein neues Gym als **Kopie eines bereits erfassten Gyms** starten (z. B. ein anderer Standort derselben Kette); danach werden Geräte nur noch abgehakt und bei Bedarf die Anzahl angepasst. Ohne Kopie wird jedes Gerät einzeln erfasst (FA-GYM-31). In Ausbaustufe 2 kommen der Start über zugewiesene Hersteller (FA-GYM-30) und Vorlagen (typisches Fitnessstudio, kleines Studio, Homegym) hinzu. | M | N |
| FA-GYM-08 | **Schnelles Hinzufügen:** Die Gerätesuche schlägt während der Eingabe Geräte vor, die Mitglieder bereits erfasst haben (zuerst die aus Gyms desselben Anbieters). Mit der Auswahl werden Bezeichnung, Gewichtsbereich und Übungen übernommen. Gibt es keinen Treffer, wird das Gerät neu erfasst (FA-GYM-31). In Ausbaustufe 2 erscheinen zusätzlich Herstellermodelle. | M | N |
| FA-GYM-31 | **Erste Erfassung eines Geräts (MVP):** Wer ein Gerät als Erster erfasst, gibt selbst an: Bezeichnung, Art (Freigewicht, Maschine, Kabelzug, Cardio, Sonstiges), optional Hersteller und Modell als freien Text, bei Bedarf Gewichtsbereich und Schrittweite, verstellbare Punkte (z. B. Sitzhöhe) und die **Übungen, die an dem Gerät ausgeführt werden können**. Die Übungen werden aus der Bibliothek gewählt (Suche, Mehrfachauswahl); fehlt eine Übung, kann sie als eigene Übung angelegt werden. Ohne mindestens eine Übung kann ein Gerät gespeichert werden, es trägt dann den Hinweis „Übungen fehlen“ und zählt nicht für die Ausführbarkeit. | M | N |
| FA-GYM-32 | **Einmal erfassen, überall wählen:** Ein so erfasstes Gerät steht danach allen Mitgliedern in der Gerätesuche zur Verfügung. Andere können es in ihr Gym übernehmen, ohne die Angaben erneut einzugeben, und fehlende Angaben oder Übungen ergänzen. Ergänzungen an den gemeinsamen Angaben folgen den Regeln der gemeinsamen Pflege (Verlauf, Rückgängig). | M | N |
| FA-GYM-33 | Für die Auswahl der Übungen hilft die App nur beim Finden: Die Bibliothek ist nach der gewählten Art des Geräts vorsortiert und durchsuchbar. Eine automatische Zuordnung ohne Bestätigung findet im MVP nicht statt. | M | N |
| FA-GYM-10 | **Pflege nebenbei im Training:** Kann eine Übung im aktiven Training nicht ausgeführt werden, wählt die Person einen Grund (Gerät belegt, defekt, nicht vorhanden). „Defekt" und „nicht vorhanden" werden als Hinweis zum Gerät gespeichert, ohne dass die Person das Training verlassen muss. | M | N |
| FA-GYM-11 | **Ein-Tipp-Bestätigung:** Nach einem Training fragt die App höchstens einmal zu einem Gerät, dessen Angaben lange nicht bestätigt wurden: „Stimmt das noch?". Die Antworten hängen vom Zustand des Geräts ab: bei einem Gerät in Betrieb „Ja", „Defekt", „Nicht mehr da", bei einem als defekt gemeldeten Gerät „Ja, noch defekt", „Läuft wieder", „Nicht mehr da"; dazu immer „Überspringen" (dasselbe Gerät wird dann 14 Tage nicht erneut erfragt). Die Frage lässt sich in den Einstellungen abschalten. (Klärung #23 Punkt 2, E-74) | M | N |
| FA-GYM-12 | **Aktualitätsanzeige:** Jedes Gerät zeigt, wann es zuletzt bestätigt wurde. Angaben, die länger als 90 Tage nicht bestätigt wurden, sind als „ungeprüft" gekennzeichnet. | M | N |
| FA-GYM-13 | **Bestätigung durch andere:** Die Meldung „defekt" oder „nicht mehr da" wirkt für die meldende Person sofort. „Defekt" wird für alle wirksam, sobald eine zweite Person sie bestätigt oder 48 Stunden ohne Widerspruch vergangen sind. „Nicht mehr da" bzw. „falsch zugeordnet" ist eine Stimme zum Entfernen: für alle wirksam, sobald zwei Personen mit dem Gym als festem Gym oder Favorit so gemeldet haben, ohne Wartezeit. Sofort entfernen dürfen nur die Administration und wer das Gerät hinzugefügt hat (ADR 0119). „Wieder verfügbar" wirkt sofort für alle. | M | N |
| FA-GYM-14 | Jede Änderung wird im Änderungsverlauf des Gyms gespeichert (Zeitpunkt, Art, alter und neuer Wert). Andere sehen keine Namen, nur „von einem Mitglied". Jede Änderung kann von einer anderen Person rückgängig gemacht werden; das Hinzufügen eines Geräts nehmen nur die Administration und wer es hinzugefügt hat zurück (ADR 0119). | M | N |
| FA-GYM-15 | Missbräuchliche Änderungen oder falsche Gyms können gemeldet werden. Administratoren können Änderungen zurücksetzen, Gyms zusammenführen, sperren und Personen von der Gym-Pflege ausschließen. | M | N |
| FA-GYM-16 | Ändert sich der wirksame Gerätebestand so, dass Übungen in aktiven Trainingsprogrammen nicht mehr ausführbar sind, wird für betroffene Sportler ein außerplanmäßiger Planvorschlag ausgelöst (siehe FA-PROG-08). | S | N |
| FA-GYM-17 | Der Sportler hinterlegt ein **festes Gym** oder einen **Anbieter**. Die Suche erfolgt nach Name, Anbieter und Ort. Weitere Gyms können als Favoriten ergänzt werden. | M | N |
| FA-GYM-21 | **Automatische Bestimmung per Standort:** Stimmt der Sportler zu, bestimmt die App beim Öffnen anhand des Standorts, in welchem Gym er sich befindet, und setzt es als aktuelles Gym. Die Zustimmung wird gesondert eingeholt, ist jederzeit widerrufbar und gilt pro Gerät zusätzlich zur Standortfreigabe des Browsers. | M | N |
| FA-GYM-22 | Ist ein Anbieter hinterlegt, wird bei der Standortbestimmung bevorzugt ein Standort dieses Anbieters gewählt. Ist ein festes Gym hinterlegt und befindet sich der Sportler dort, wird es ohne Rückfrage gesetzt. | M | N |
| FA-GYM-23 | Liegen mehrere Gyms im Umkreis oder ist die Bestimmung unsicher, zeigt die App eine kurze Auswahl der nächstgelegenen Gyms. Liegt kein bekanntes Gym in der Nähe, bleibt das feste Gym aktuell. Nur wenn kein festes Gym eingetragen ist, bietet die App an, das Gym am aktuellen Ort neu anzulegen (FA-GYM-01), und zwar höchstens einmal je App-Start. | M | N |
| FA-GYM-24 | **Ohne Zustimmung** zur Standortbestimmung wählt der Sportler das aktuelle Gym selbst. Standardmäßig ist das feste Gym bzw. der zuletzt genutzte Standort des Anbieters vorausgewählt; ein Wechsel ist mit einem Tippen möglich. | M | N |
| FA-GYM-25 | Existiert das Gym noch nicht in der Datenbank, kann der Sportler es direkt aus der Gym-Auswahl heraus anlegen. Die Adresse gibt der Sportler von Hand ein (keine Adressvorschläge, keine Geokodierung, E-23). Bei Standortbestimmung bzw. auf Wunsch („Meinen Standort verwenden“) wird der Standort als Lage des Gyms übernommen; Standort und Adresse gehen nicht an Dritte. Anlegen geht auch offline. | M | N |
| FA-GYM-26 | **Training ohne Gym:** Ein Training nach Plan ist auch ohne Gym-Auswahl möglich. Die App weist dann einmalig pro Training darauf hin, dass nicht sichergestellt ist, dass alle Übungen ausführbar sind. Filter und Prüfungen auf Ausführbarkeit entfallen. | M | N |
| FA-GYM-27 | Beim Start eines Trainings prüft die App die Übungen des Plans gegen das aktuelle Gym. Nicht ausführbare Übungen werden markiert, und die App bietet je Übung eine ausführbare Ersatzübung für dieses Training an. Der Plan selbst bleibt unverändert. | M | N |
| FA-GYM-28 | Das Gym, in dem trainiert wurde, wird an der Trainingseinheit gespeichert (oder „ohne Gym“). Meldungen und Bestätigungen zu Geräten (FA-GYM-10, FA-GYM-11) beziehen sich auf dieses Gym und entfallen beim Training ohne Gym. | M | N |
| FA-GYM-29 | Weicht das aktuelle Gym vom Gym des Trainingsprogramms ab, zeigt die App das an. Trainiert der Sportler regelmäßig in einem anderen Gym, bietet sie an, das feste Gym zu wechseln und einen Planvorschlag für das neue Gym zu erstellen. | S | N |
| FA-GYM-30 | **Bestücken über Hersteller:** Beim Einrichten kann die Person dem Gym einen oder mehrere Hersteller von Trainingsequipment zuweisen. Danach zeigt die App den Gerätekatalog dieser Hersteller nach Bereichen und Gerätetypen, und das Gym wird durch Abhaken der vorhandenen Modelle und Anpassen der Anzahl bestückt. Gewichtsbereiche und Übungen werden aus den Modelldaten übernommen. Die Zuweisung lässt sich später ändern; Geräte anderer Hersteller und herstellerlose Geräte können jederzeit ergänzt werden. | A2 | N |
| FA-GYM-34 | **Gerät per Foto erkennen:** Beim Hinzufügen eines Geräts und beim Ersetzen einer Übung im Training kann die Person das Gerät fotografieren (Kamera nur nach Antippen) oder ein Bild aus der Galerie wählen. Die App nennt bis zu drei passende Gerätetypen mit Sicherheit, sichtbaren Merkmalen, wenn lesbar dem Herstellermodell aus dem Katalog und den Übungen des Typs. Gespeichert wird erst nach Bestätigung über die üblichen Wege. Das Bild wird ohne Metadaten und ohne Angaben zu Person, Gym oder Ort an das Sprachmodell geschickt, nicht gespeichert und nach der Antwort verworfen. Nur mit eingeschaltetem KI-Trainer und mit Verbindung; die Suche von Hand bleibt immer. (#253, ADR 0109) | A2 | N |
| FA-GYM-35 | **Studio per Fotos erfassen:** Beim Hinzufügen von Geräten sammelt die Person bis zu 20 Fotos eines Studios und wertet sie in einer Anfrage aus. Jedes Gerät erscheint nur einmal, auch wenn es auf mehreren Fotos zu sehen ist, mit der Anzahl gleicher Geräte nebeneinander. Kleinstes und größtes Gewicht und die Abstufung liest die App ab, soweit sie auf dem Foto lesbar sind, und übernimmt sie statt der üblichen Werte des Gerätetyps; geschätzt wird nichts. Gespeichert wird erst nach Bestätigung, Datenschutz wie FA-GYM-34. (ADR 0125) | A2 | N |
| FA-GYM-18 | **Homegym:** Für das Training zu Hause kann ein Homegym angelegt werden. Es ist nur für die eigene Nutzung gedacht, erscheint nicht in der Suche und ist nur für die anlegende Person sichtbar. Es wird genauso gepflegt wie ein öffentliches Gym (Geräte erfassen oder aus bereits erfassten wählen), braucht aber keine Adresse. Änderungen gelten sofort, ohne Bestätigung durch andere. Es kann als festes Gym gesetzt und für Programme des Agenten verwendet werden. | M | N |
| FA-GYM-18a | **Homegym teilen:** Der Eigentümer kann sein Homegym über einen **Link** mit anderen Mitgliedern teilen (z. B. Mitbewohner, Trainingspartner). Wer den Link angemeldet öffnet, sieht eine Vorschau des Gerätebestands und kann das Homegym **mitnutzen**: Es erscheint bei seinen Gyms, kann als festes Gym gesetzt werden und dient der Ausführbarkeitsprüfung und dem Agenten. Mitnutzende sehen immer den aktuellen Bestand. Der Link ist widerrufbar und hat optional ein Ablaufdatum. | M | N |
| FA-GYM-18b | Der Eigentümer legt beim Teilen fest, ob Mitnutzende den Bestand **nur ansehen** oder **mitpflegen** dürfen (Standard: nur ansehen; Meldungen „Defekt“ sind immer möglich). Er sieht die Anzahl der Mitnutzenden, aber keine Namen, und kann den Zugriff für alle beenden. Mitnutzende können das Homegym jederzeit bei sich entfernen. Adresse und Standort des Homegyms werden Mitnutzenden nicht angezeigt. | M | N |
| FA-GYM-18c | Wird der Zugriff beendet oder das Homegym gelöscht, behalten Mitnutzende ihre Pläne und Trainingsdaten; die App weist darauf hin, dass die Ausführbarkeit nicht mehr geprüft wird, und bietet an, ein eigenes Homegym als Kopie des letzten Stands anzulegen. | S | N |
| FA-GYM-19 | Beim Hinzufügen von Übungen zu einem Plan und im aktiven Training kann nach „in meinem Gym ausführbar" gefiltert werden. | M | N |
| FA-GYM-20 | Die eigene Mitwirkung (Anzahl bestätigter und gepflegter Geräte) ist im Profil sichtbar, nur für die Person selbst. | K | N |

### 4.14a Herstellerdaten

> **Nicht im MVP.** Automatisch geladene Herstellerdaten sind Ausbaustufe 2. Im MVP gilt aus diesem Abschnitt nur FA-HERST-06 (freie Erfassung durch Mitglieder) und FA-HERST-07 in der Form „von Mitgliedern erfasst“.

| ID | Anforderung | Prio | Herkunft |
|---|---|---|---|
| FA-HERST-01 | Gymprint führt einen Katalog von Herstellern und deren Gerätemodellen: Hersteller, Produktlinie, Modellname, Artikelnummer, Gerätetyp, Gewichtsart, Gewichtsbereich und -schritte, vom Hersteller genannte Übungen, Status (aktuell, eingestellt). | A2 | N |
| FA-HERST-02 | Wo ein Hersteller Daten bereitstellt (Schnittstelle, Datenfeed oder Datei), werden sie automatisch in den Katalog geladen. | A2 | N |
| FA-HERST-03 | Die Herstellerdaten werden durch eine **regelmäßige Abfrage** aktuell gehalten (Standard wöchentlich, je Quelle einstellbar). Neue Modelle werden ergänzt, geänderte Angaben übernommen, eingestellte Modelle gekennzeichnet, aber nicht gelöscht. | A2 | N |
| FA-HERST-04 | Ändern sich Angaben eines Modells, werden sie bei allen Geräten übernommen, die dieses Modell verwenden, sofern die Gym-Mitglieder den Wert nicht bewusst abweichend gesetzt haben (z. B. weil das Gym nur einen Teil der Hantelscheiben hat). | A2 | N |
| FA-HERST-05 | Vom Hersteller genannte Übungen werden automatisch Übungen der Bibliothek zugeordnet. Unsichere Zuordnungen und unbekannte Gerätetypen landen zur Prüfung bei den Administratoren und werden erst nach Freigabe wirksam. | A2 | N |
| FA-HERST-06 | Gibt es zu einem Gerät keine Herstellerdaten, kann die Person Hersteller und Modell frei eintragen. Solche Einträge sind als „von Mitgliedern erfasst" gekennzeichnet, werden für alle Gyms vorgeschlagen und später mit einem offiziellen Datensatz verknüpft, sobald einer vorliegt. | M | N |
| FA-HERST-07 | Herkunft und Stand der Daten sind am Gerät sichtbar („Herstellerdaten, Stand 03.11.2026" bzw. „von Mitgliedern erfasst"). | M | N |
| FA-HERST-08 | Herstellerdaten werden nur aus Quellen geladen, deren Nutzung rechtlich erlaubt ist (Lizenz, Nutzungsbedingungen). Für jede Quelle ist dies dokumentiert. | A2 | N |

### 4.15 Freiwillige Fitnessdaten (Fitnessprofil)

| ID | Anforderung | Prio | Herkunft |
|---|---|---|---|
| FA-FIT-01 | Alle Angaben im Fitnessprofil sind freiwillig. Jedes Feld kann leer bleiben. Der Agent arbeitet mit den vorhandenen Angaben und nennt in der Erklärung, welche fehlenden Angaben den Plan verbessern würden. | M | N |
| FA-FIT-02 | Ziel: Kraft, Muskelaufbau, Fettabbau, Ausdauer, allgemeine Fitness, Beweglichkeit. Ein Hauptziel und optional ein Nebenziel. | M | N |
| FA-FIT-03 | Erfahrung: Einsteiger, Fortgeschritten, Erfahren, Experte, sowie Trainingsjahre. | M | N |
| FA-FIT-04 | Verfügbarkeit: Trainingstage pro Woche, bevorzugte Wochentage und Dauer je Einheit. | M | N |
| FA-FIT-05 | Körperdaten: Geburtsjahr, Größe, Körpergewicht (mit Verlauf), optional Körperfettanteil. Die Angabe des Geschlechts ist optional und enthält die Option „keine Angabe". | M | N |
| FA-FIT-06 | Leistungswerte: optional bekannte Bestwerte (z. B. Wiederholungsmaximum) für Grundübungen. Werte aus der Trainingshistorie werden automatisch ergänzt. | S | N |
| FA-FIT-07 | Einschränkungen: Körperbereiche mit Beschwerden (z. B. Schulter, Knie, unterer Rücken) und Bewegungen, die gemieden werden sollen, als Auswahl plus Freitext. Gymprint stellt keine Diagnosen und ersetzt keine ärztliche Beratung; ein entsprechender Hinweis wird angezeigt. | M | N |
| FA-FIT-08 | Vorlieben: Lieblingsübungen, ungeliebte Übungen und ausgeschlossene Übungen. Ausgeschlossene Übungen verwendet der Agent nie. | M | N |
| FA-FIT-09 | Die Nutzung von Fitness- und Gesundheitsangaben (Körperdaten, Einschränkungen) durch den Agenten erfordert eine eigene, ausdrückliche Einwilligung. Ohne sie nutzt der Agent nur Ziel, Erfahrung, Verfügbarkeit, Vorlieben und Trainingshistorie. | M | N |
| FA-FIT-10 | Der Sportler kann jede Angabe jederzeit ändern oder löschen und die Einwilligung widerrufen. Ein Widerruf wirkt ab dem nächsten Planvorschlag. | M | N |
| FA-FIT-11 | Die Angaben werden im Erstgespräch mit dem Agenten erhoben (siehe 4.15a) und sind danach im Fitnessprofil bzw. in den Einstellungen einseh- und änderbar. | M | N |

### 4.15a Erstgespräch mit dem Agenten

Der Weg zum ersten Plan ist ein Gespräch. Statt ein Formular auszufüllen, erzählt der Sportler per Text oder Sprache, was er vorhat, und der Agent fragt gezielt nach, bis er genug weiß, um den ersten Plan zu erstellen.

| ID | Anforderung | Prio | Herkunft |
|---|---|---|---|
| FA-ONB-01 | Nach der ersten Anmeldung (und jederzeit über „Programm erstellen lassen“) startet das Erstgespräch mit dem Agenten. Der Agent stellt sich kurz vor und beginnt mit einer offenen Frage, z. B. „Was möchtest du mit deinem Training erreichen?“. | M | N |
| FA-ONB-02 | Der Sportler antwortet wahlweise per **Texteingabe** oder **Audioeingabe** (Sprache). Beide Wege sind gleichwertig und können innerhalb des Gesprächs gewechselt werden. Bei Audio wird die erkannte Antwort als Text angezeigt und kann vor dem Absenden korrigiert werden. | M | N |
| FA-ONB-03 | Der Agent stellt **sinnvolle Rückfragen**: Er fragt nur, was für den ersten Plan fehlt oder unklar ist, und übernimmt, was aus früheren Antworten bereits hervorgeht (sagt der Sportler „dreimal die Woche nach der Arbeit, etwa eine Stunde“, fragt der Agent weder nach Tagen noch nach Dauer). Pro Nachricht stellt er höchstens eine Frage, bei Bedarf mit kurzen Antwortvorschlägen zum Antippen. | M | N |
| FA-ONB-04 | Benötigt für den ersten Plan sind mindestens Ziel, Erfahrung, Trainingstage pro Woche und Dauer je Einheit. Gym bzw. Anbieter, Einschränkungen und Vorlieben fragt der Agent an, sie dürfen aber unbeantwortet bleiben. Fehlende Pflichtangaben ergänzt der Agent nach einer zweiten Nachfrage mit einer genannten Annahme (z. B. „Ich gehe von Einsteiger aus“). | M | N |
| FA-ONB-05 | Erwähnt der Sportler Beschwerden oder Körperdaten, holt der Agent vor der Übernahme die Einwilligung für Gesundheitsangaben ein (FA-FIT-09). Ohne Einwilligung werden diese Aussagen nicht gespeichert und nicht verwendet; der Agent sagt das. | M | N |
| FA-ONB-06 | Der Agent erkennt Mehrdeutigkeiten und Widersprüche (z. B. „Kraft und Abnehmen gleichzeitig“, „fünf Tage, aber nur zwei Stunden pro Woche“) und klärt sie mit einer Rückfrage, statt still eine Annahme zu treffen. | M | N |
| FA-ONB-07 | Das Gespräch ist auf etwa zehn Rückfragen begrenzt. Der Sportler kann jederzeit „Reicht so, erstell den Plan“ sagen; dann arbeitet der Agent mit den vorhandenen Angaben und benennt die Annahmen. | M | N |
| FA-ONB-08 | Vor der Planerstellung zeigt der Agent eine **Zusammenfassung** aller erkannten Angaben. Der Sportler bestätigt sie oder korrigiert einzelne Punkte direkt im Gespräch oder durch Antippen. | M | N |
| FA-ONB-09 | **Sämtliche getroffenen Aussagen werden in den Einstellungen festgehalten**: Ziel, Erfahrung, Verfügbarkeit, Gym oder Anbieter, Zustimmung zur Standorterkennung, Einschränkungen (mit Einwilligung), Vorlieben und Ausschlüsse, Wünsche zur Planaktualisierung. Jede Angabe trägt den Hinweis „aus dem Erstgespräch“ mit Datum und auf Wunsch das zugrunde liegende Zitat. | M | N |
| FA-ONB-10 | Alle so gespeicherten Angaben sind **im Nachhinein in der App änderbar**, über Fitnessprofil und Einstellungen wie jede andere Angabe. Eine geänderte Angabe ersetzt die aus dem Gespräch; wesentliche Änderungen können einen Planvorschlag auslösen (FA-PROG-08). | M | N |
| FA-ONB-11 | Aussagen, die sich keinem Einstellungsfeld zuordnen lassen, aber für die Planung wichtig sind (z. B. „Ich bereite mich auf einen Hindernislauf im Mai vor“), werden als **Notizen zum Training** gespeichert, in den Einstellungen angezeigt, sind änderbar und löschbar und fließen in Planerstellung und Aktualisierung ein. | M | N |
| FA-ONB-12 | Nach der Bestätigung erstellt der Agent den ersten Planvorschlag (siehe 4.16). Rückfragen zum Vorschlag sind im selben Gespräch möglich. | M | N |
| FA-ONB-13 | Das Gespräch kann unterbrochen und später fortgesetzt werden, auch auf einem anderen Gerät. Bereits bestätigte Angaben bleiben erhalten. | M | N |
| FA-ONB-14 | Ein Gespräch kann jederzeit erneut geführt werden (z. B. nach längerer Pause oder bei neuem Ziel). Der Agent kennt dann die gespeicherten Angaben, fragt nur nach Änderungen und übernimmt bestätigte Änderungen wieder in die Einstellungen. | S | N |
| FA-ONB-15 | Wer nicht sprechen oder schreiben möchte, kann das Gespräch überspringen und die Angaben in einem kurzen Formular eintragen. Das Ergebnis ist identisch. | M | N |
| FA-ONB-16 | Ohne Internet ist das Erstgespräch nicht möglich; die App bietet dann das Formular an. | M | N |
| FA-ONB-17 | Antworten des Agenten können optional vorgelesen werden (Sprachausgabe). | K | N |

### 4.16 Persönliches Trainingsprogramm durch den Agenten

| ID | Anforderung | Prio | Herkunft |
|---|---|---|---|
| FA-PROG-01 | Der Sportler fordert ein persönliches Trainingsprogramm an (über das Erstgespräch, das Dashboard oder den KI-Trainer-Chat). Der Agent erstellt es aus dem Gerätebestand des gewählten Gyms, dem Fitnessprofil und der Trainingshistorie. | M | N |
| FA-PROG-02 | Das Programm verwendet ausschließlich Übungen, die im gewählten Gym auf verfügbaren Geräten ausführbar sind, und berücksichtigt Gewichtsbereiche und Gewichtsschritte der Geräte bei den Zielgewichten. | M | N |
| FA-PROG-03 | Das Programm passt zu Ziel, Erfahrung, Trainingstagen und Dauer je Einheit. Es teilt die Woche in passende Trainingstage auf (z. B. Ganzkörper bei 2 bis 3 Tagen, Oberkörper/Unterkörper bei 4 Tagen, Push/Pull/Beine bei 5 bis 6 Tagen). | M | N |
| FA-PROG-04 | Einschränkungen und ausgeschlossene Übungen werden beachtet. Übungen, die einen als eingeschränkt markierten Bereich stark belasten, werden gemieden oder durch schonendere Varianten ersetzt. | M | N |
| FA-PROG-05a | **Arten von Vorschlägen:** Ein Aktualisierungsvorschlag ist entweder eine reine **Intensitätsanpassung** (gleiche Übungen, höhere oder geringere Belastung) oder ein **Umbau** mit ausgetauschten Übungen, jeweils mit Erklärung je Änderung. Die Art steht in der Überschrift des Vorschlags („Intensität angepasst“ bzw. „Programm überarbeitet“). | M | N |
| FA-PROG-05 | Jeder Vorschlag enthält eine **verständliche Gesamterklärung**: Aufbau der Woche, Begründung von Split, Satz- und Wiederholungsbereichen und Progression, sowie welche Profildaten berücksichtigt wurden. | M | N |
| FA-PROG-06 | Der erste Vorschlag ist erst nach Annahme durch den Sportler aktiv. Bis dahin entstehen keine Pläne in seiner Planliste. | M | N |
| FA-PROG-07 | **Leistungsabhängige Aktualisierung:** Der Sportler legt fest, ob das Programm automatisch überarbeitet werden darf (ein oder aus). Ist es eingeschaltet, entscheiden die **Leistungsdaten**, wann ein Vorschlag entsteht, nicht ein fester Zeitabstand. Auslöser sind z. B. Stagnation bei mehreren Übungen, wiederholtes deutliches Übertreffen der Zielwerte, sinkende Trainingstreue, häufig übersprungene oder ersetzte Übungen, häufige Verschiebungen im Wochenplan oder eine lange Laufzeit ohne Veränderung (Signale in FR-31). Ob daraus ein Vorschlag wird, entscheidet der Agent **von Fall zu Fall in einem nächtlichen Lauf**; einen festen Mindest- oder Höchstabstand gibt es nicht. Ohne Zustimmung zur Aktualisierung erstellt der Agent keine Vorschläge von sich aus. | M | V |
| FA-PROG-07a | **Manuell auslösen:** Unabhängig davon kann der Sportler eine Aktualisierung jederzeit selbst anfordern, **bis zu 10-mal pro Tag**. Die App zeigt die verbleibende Anzahl. Ein laufender Vorschlag muss erst fertig sein, bevor der nächste angefordert werden kann. | M | N |
| FA-PROG-08 | Ein Vorschlag wird außerdem ausgelöst, wenn der Sportler Gym oder Fitnessprofil wesentlich ändert oder wenn Übungen des Programms im Gym nicht mehr ausführbar sind. | M | N |
| FA-PROG-09 | Grundlage einer Aktualisierung sind die seit der letzten Version absolvierten Einheiten: Trainingshäufigkeit im Vergleich zum Plan, erreichte Gewichte und Wiederholungen, Stagnation, übersprungene Übungen und spontan hinzugefügte Übungen, sowie das Feedback zu früheren Vorschlägen. | M | N |
| FA-PROG-10 | **Zustimmungspflicht:** Jede neue Programmversion muss der Sportler ausdrücklich annehmen. Bis zur Annahme bleibt die bisherige Version unverändert aktiv. Es gibt keine automatische Übernahme. | M | N |
| FA-PROG-11 | **Änderungserklärung:** Ein Aktualisierungsvorschlag zeigt die bisherige und die neue Fassung im Vergleich. Für jede ausgetauschte Übung wird angegeben, welche Übung sie ersetzt und **warum** (z. B. Stagnation über mehrere Einheiten, Gerät nicht mehr verfügbar, neue Einschränkung, Abwechslung nach langer Laufzeit, häufig übersprungen, besser passend zum neuen Ziel). Auch geänderte Satz-, Wiederholungs- und Gewichtsvorgaben werden kurz begründet. Unveränderte Übungen werden als unverändert gekennzeichnet. | M | N |
| FA-PROG-12 | Der Sportler kann einen Vorschlag **ganz annehmen**, **ablehnen** (optional mit Grund) oder **einzelne Änderungen ablehnen** und den Rest annehmen. Bei teilweiser Annahme bleibt für abgelehnte Austausche die bisherige Übung im Plan. | M | N |
| FA-PROG-13 | Der Sportler kann zu einem Vorschlag eine Rückfrage oder einen Änderungswunsch an den Agenten stellen (z. B. „Bitte keine Beinpresse"). Der Agent erstellt daraufhin einen überarbeiteten Vorschlag, der den vorherigen ersetzt. | S | N |
| FA-PROG-14 | **Akzeptanz steuert die Aktualisierung:** Gymprint wertet aus, wie der Sportler auf Vorschläge reagiert. Werden Vorschläge wiederholt abgelehnt oder nur teilweise angenommen, macht der Agent beim nächsten Mal weniger und vorsichtigere Änderungen, und der Agent entscheidet in der nächtlichen Prüfung zurückhaltender, sodass seltener Vorschläge kommen. Abgelehnte Austausche und deren Gründe werden in späteren Vorschlägen nicht wiederholt, solange sich die Grundlage nicht geändert hat. | M | N |
| FA-PROG-15 | Ein offener Vorschlag hat eine Gültigkeit (Standard 14 Tage). Danach läuft er ab, die bisherige Version bleibt aktiv, und der Sportler wird einmalig erinnert. | M | N |
| FA-PROG-16 | Über einen neuen Vorschlag wird der Sportler in der App (Hinweis auf dem Dashboard) und, falls aktiviert, per Push-Benachrichtigung informiert. | M | N |
| FA-PROG-17 | Mit der Annahme werden die Trainingspläne der neuen Version angelegt bzw. aktualisiert und als „KI Programm" gekennzeichnet. Ein laufendes aktives Training wird nicht verändert; die neue Version gilt ab dem nächsten Start. | M | N |
| FA-PROG-18 | Alle Programmversionen bleiben mit Erklärung und Änderungsliste einsehbar. Der Sportler kann zu einer früheren Version zurückkehren; auch das erzeugt eine neue, von ihm angenommene Version. | S | N |
| FA-PROG-19 | Der Sportler kann ein vom Agenten erzeugtes Programm jederzeit manuell anpassen. Manuelle Änderungen gelten als bewusste Entscheidung und werden vom Agenten bei der nächsten Aktualisierung nur mit besonderer Begründung zurückgenommen. | M | N |
| FA-PROG-20 | Die Planaktualisierung kann jederzeit ausgeschaltet werden. Das aktive Programm bleibt dann bestehen, es entstehen keine neuen Vorschläge. | M | N |

### 4.17 Kontrahenten-Modus

Ziel: Mitglieder sollen am Ball bleiben und nicht aufgeben. Wer weiß, dass sein Kontrahent gerade trainiert oder eine Bestleistung geschafft hat, geht eher selbst ins Training. Der Modus ist freiwillig, standardmäßig aus und bewusst eng gefasst: nur Kontrahenten, die man persönlich kennt, nur zwei Anlässe, nur vorgefertigte Reaktionen.

| ID | Anforderung | Prio | Herkunft |
|---|---|---|---|
| FA-RIVAL-01 | Der Kontrahenten-Modus ist **freiwillig und standardmäßig ausgeschaltet**. Er lässt sich jederzeit ein- und wieder ausschalten. | M | N |
| FA-RIVAL-02 | Beim Einschalten erteilt der Sportler eine **eigene Einwilligung**, die genau benennt, was Kontrahenten erfahren: echter Anzeigename, Zeitpunkt eines Trainingsstarts mit Bezeichnung des Trainingstags, neue Bestleistungen mit Übung und Wert, eigene Reaktionen sowie die Form der Reaktionen an einen selbst (neutral, weiblich oder männlich, aus dem Fitnessprofil). Nicht geteilt werden: E-Mail, Gym und Standort, Körperdaten, Einschränkungen, Ernährung, Trainingsdauer, Pläne, vollständige Trainingsdaten. Die Einwilligung ist versioniert und widerrufbar. Der Widerruf geht weiter als das Ausschalten (FA-RIVAL-20): Er beendet alle Verbindungen und entfernt die eigenen Mitteilungen und Reaktionen auch bei den Kontrahenten (E-71). Ändert sich der Umfang der Einwilligung, ruht der Modus, bis der neuen Version zugestimmt ist. | M | N |
| FA-RIVAL-03 | Im Modus tritt der Sportler mit seinem **echten Anzeigenamen** aus dem Konto auf. Ein eigener Spitzname ist nicht vorgesehen: Kontrahenten kennen sich persönlich, und niemand kann einseitig in den Modus gebracht werden, weil beide selbst einwilligen und beide die Verbindung bestätigen. | M | N |
| FA-RIVAL-04 | **Kontrahent werden nur persönlich:** Eine Person zeigt in der App ihren QR-Code, die andere scannt ihn mit ihrem Telefon. Es gibt keine Suche, keine Vorschläge, kein Einladen aus der Ferne. | M | N |
| FA-RIVAL-05 | **Erst einwilligen, dann QR-Code:** Der Bildschirm „Kontrahent hinzufügen“ zeigt den QR-Code bzw. öffnet den Scanner erst, wenn die Person den Modus eingeschaltet und eingewilligt hat (FA-RIVAL-02). Ohne Einwilligung führt die App zuerst durch das Einschalten. Das gilt für die zeigende wie für die scannende Person; ein Scannen ohne Einwilligung gibt es nicht. Der QR-Code wechselt alle 10 Sekunden (FA-RIVAL-26) und ist nur einmal verwendbar. Nach dem Scannen wechselt er nicht weiter; beide sehen den Namen des anderen und **bestätigen beide** innerhalb von 2 Minuten, erst dann besteht die Verbindung. Lehnt eine Seite ab oder läuft die Zeit ab, entsteht nichts. Beide müssen online sein. | M | N |
| FA-RIVAL-06 | Die Verbindung ist **gegenseitig**: Beide erhalten die Mitteilungen des anderen. Eine einseitige Beobachtung gibt es nicht. | M | N |
| FA-RIVAL-07 | Kann ein Gerät nicht scannen (keine Kamera, keine Freigabe), kann stattdessen der unter dem QR-Code angezeigte sechsstellige Zahlencode eingetippt werden. Er gilt 60 Sekunden und ist ebenfalls nur einmal verwendbar; auch hier bestätigen beide. | S | N |
| FA-RIVAL-08 | **Trainingsstart:** Startet ein Sportler ein Training, erhalten **alle** seine Kontrahenten eine Push-Benachrichtigung, z. B. „Alex hat ein Training gestartet: Tag B Pull“. Enthalten sind Name, Bezeichnung des Trainingstags bzw. Plans und die Anzahl der Übungen. Ein einzelnes Training lässt sich nicht ausnehmen; das ist der Kern des Modus. | M | N |
| FA-RIVAL-09 | **Neue Bestleistung:** Erzielt ein Sportler eine neue Bestleistung, erhalten alle Kontrahenten eine Push-Benachrichtigung, z. B. „Alex: neue Bestleistung im Bankdrücken, 85 kg × 5“. Enthalten sind Name, Übung, Art der Bestleistung und der Wert in der Einheit des Empfängers. Der Sportler kann einstellen, dass der Wert weggelassen wird („neue Bestleistung im Bankdrücken“). | M | N |
| FA-RIVAL-10 | Geteilt werden **nur die wichtigsten Angaben zu Übungen**. Das Ende und die Dauer eines Trainings werden nicht mitgeteilt; die App zeigt deshalb nie „trainiert gerade“, sondern nur, wann ein Training gestartet wurde. Körpergewicht, Körperfett und alle Bestwerte, die sich auf Körperdaten beziehen, lösen nie eine Mitteilung aus. Nachträglich erfasste, importierte oder korrigierte Trainings lösen keine Mitteilungen aus. | M | N |
| FA-RIVAL-11 | Mehrere Bestleistungen kurz hintereinander werden zu einer Mitteilung zusammengefasst; je Training gehen höchstens drei Mitteilungen zu Bestleistungen an einen Kontrahenten, weitere stehen nur in der Übersicht. Wird ein Satz rückgängig gemacht, bevor die Mitteilung versendet ist, entfällt sie. | M | N |
| FA-RIVAL-12 | **Reaktionen:** Der Empfänger kann auf jede Mitteilung mit einer **vorgefertigten Reaktion** antworten, direkt aus der Benachrichtigung (wo das Gerät Schaltflächen in Benachrichtigungen erlaubt) oder in der App. Freie Texte, Bilder oder Sprachnachrichten gibt es nicht. Je Mitteilung ist eine Reaktion möglich, sie kann geändert oder zurückgenommen werden. | M | N |
| FA-RIVAL-13 | Die Reaktion kommt beim anderen als Push-Benachrichtigung an („Sam reagiert: Stark, das hole ich mir zurück!“). Auf Reaktionen kann nicht erneut reagiert werden, damit kein Chat entsteht. | M | N |
| FA-RIVAL-14 | Es gibt eigene Reaktionen je Anlass: zum Trainingsstart (z. B. „Viel Erfolg!“, „Ich komme auch!“, „Heute gewinnst du“) und zur Bestleistung (z. B. „Respekt!“, „Das hole ich mir zurück!“, „Maschine!“). Die Liste pflegen Administratoren in Deutsch und Englisch. | M | N |
| FA-RIVAL-15 | **Anpassung an das Geschlecht:** Die Texte der Reaktionen sind je nach Geschlecht angepasst. Maßgeblich ist das Geschlecht der Person, an die sich die Reaktion richtet (z. B. „Starker Auftritt, König!“ bzw. „Starker Auftritt, Königin!“). Verwendet wird die Angabe aus dem Fitnessprofil; die Einwilligung in den Modus deckt das ab, eine zusätzliche Zustimmung ist nicht nötig, weil sich Kontrahenten persönlich kennen. Ohne Angabe, bei „keine Angabe“ und bei jeder anderen Angabe als weiblich oder männlich gilt die neutrale Fassung. Jede Reaktion hat deshalb drei Fassungen: neutral, weiblich, männlich. | M | N |
| FA-RIVAL-16 | **Übersicht „Kontrahenten“:** Liste der Kontrahenten mit letzter Mitteilung und dem Hinweis, wer vor Kurzem ein Training gestartet hat, darunter der Verlauf der Mitteilungen und Reaktionen der letzten 90 Tage. So geht nichts verloren, wenn eine Benachrichtigung verpasst wurde oder Benachrichtigungen aus sind. | M | N |
| FA-RIVAL-17 | Der Empfänger steuert, wie ihn Mitteilungen erreichen: Ruhezeiten (in dieser Zeit keine Benachrichtigung, die Mitteilung steht nur in der Übersicht), einzelne Kontrahenten stummschalten, Details in der Benachrichtigung verbergen („Neues von einem Kontrahenten“). Das ändert nichts daran, dass der Absender immer mitteilt. | M | N |
| FA-RIVAL-18 | Jeder kann eine Verbindung **jederzeit beenden**. Der andere erhält keine Benachrichtigung; der Kontrahent verschwindet aus beiden Listen, der gemeinsame Verlauf wird bei beiden entfernt. Eine Person kann zusätzlich blockiert werden; dann ist auch ein erneutes Verbinden nicht möglich. | M | N |
| FA-RIVAL-19 | Höchstens 100 Kontrahenten je Person (einstellbar durch Administratoren). | M | N |
| FA-RIVAL-20 | Wird der Modus ausgeschaltet (pausiert), gehen ab sofort keine Mitteilungen mehr hinaus und keine mehr ein; was in dieser Zeit geschieht, wird auch später nicht nachgereicht. Der bisherige Verlauf bleibt lesbar. Die Verbindungen bleiben bestehen und werden beim Einschalten wieder wirksam; Kontrahenten sehen in ihrer Liste „pausiert“. | M | N |
| FA-RIVAL-21 | **Ohne Verbindung:** Wird ein Training offline gestartet, wird der Start nachgemeldet. Liegt er beim Eintreffen mehr als 15 Minuten zurück, erscheint er bei den Kontrahenten nur in der Übersicht („hat um 18:05 trainiert“), ohne Push. Bestleistungen werden bis zu 24 Stunden nachträglich als Push mitgeteilt, danach nur in der Übersicht. Reaktionen können offline gewählt werden und werden nachgesendet. | M | N |
| FA-RIVAL-22 | Missbrauch (z. B. unpassende Nutzung der Reaktionen) kann gemeldet werden. Administratoren können Personen vom Kontrahenten-Modus ausschließen. | M | N |
| FA-RIVAL-23 | Der KI-Trainer erhält keine Daten aus dem Kontrahenten-Modus; an den KI-Anbieter geht davon nichts. | M | N |
| FA-RIVAL-24 | Beim Löschen des Kontos enden alle Verbindungen; die Mitteilungen der Person verschwinden auch bei ihren Kontrahenten. Der Datenexport enthält die eigenen Kontrahenten (nur deren Namen), eigene Mitteilungen und Reaktionen. | M | N |
| FA-RIVAL-25 | Ein Wochenvergleich mit jedem Kontrahenten (Anzahl Trainings und Bestleistungen in dieser Woche, ohne weitere Werte). | K | N |
| FA-RIVAL-26 | **Ein Screenshot des QR-Codes ist wertlos:** Der QR-Code darf nicht per Screenshot oder Bildschirmaufnahme weitergegeben werden können, damit eine Verbindung nur persönlich entsteht. Da eine Web-App Screenshots nicht sperren kann, wird der Screenshot technisch wertlos gemacht: Der Code wechselt alle 10 Sekunden, gilt nur einmal, erscheint nur im Vordergrund, und die zeigende Person bestätigt den Namen ihres Gegenübers (E-70, technische Anforderungen 3.8a). | M | N |


---

## 5. Normierte Stammdaten der Übungsbibliothek

Technische Werte sind englisch, die Anzeige wird übersetzt.

| Feld | Werte |
|---|---|
| Kategorie | push, pull, legs, hinge, core, olympic, kettlebell, calisthenics, conditioning, mobility |
| Bewegungsmuster | horizontal_press, vertical_press, chest_fly, horizontal_pull, vertical_pull, shoulder_raise, elbow_flexion, elbow_extension, squat, lunge, hinge, knee_extension, knee_flexion, calf_raise, hip_abduction, hip_adduction, carry, rotation, core_flexion, anti_extension, anti_rotation, olympic_lift, jump, sprint, cardio, mobility |
| Equipment | barbell, ez_bar, trap_bar, dumbbell, kettlebell, cable, machine, cardio_machine, bodyweight, pull_up_bar, rings, suspension_trainer, band, medicine_ball, exercise_ball, foam_roller, ab_wheel, box, rope, sled, strongman_implement, other |
| Muskelgruppen | chest, upper_chest, lats, upper_back, traps, rear_delts, side_delts, front_delts, biceps, triceps, forearms, neck, quads, hamstrings, glutes, calves, adductors, abductors, core, obliques, hip_flexors, lower_back, full_body |
| Schwierigkeit | beginner, intermediate, advanced, expert |
| Erfassungsart | reps_weight, reps_bodyweight, reps_assisted, hold_time, interval, endurance, weight_distance (Runden-Formate und Supersätze sind Planstrukturen, keine Eigenschaft der Übung); „einseitig“ ist ein eigenes Kennzeichen |
| Herkunft und Prüfstatus | Quelle, Lizenz, Autor (falls verlangt), geprüft oder ungeprüft |
| ID-Konvention | englisch, kebab-case, Präfix `ex-`, keine Leerzeichen, stabil über alle Versionen |

Für Filter in der Oberfläche und für den KI-Trainer werden die feinen Muskelgruppen zusätzlich zu groben Gruppen zusammengefasst (Brust, Rücken, Schultern, Bizeps, Trizeps, Bauch, Beine, Gesäß).

---

## 5a. Erfassungsarten

| Erfassungsart | Planwerte je Satz bzw. Runde | Erfasste Werte | Kennzahlen | Typische Übungen |
|---|---|---|---|---|
| Wiederholungen mit Gewicht | Gewicht, Wiederholungen, Pause | Gewicht, Wiederholungen | Volumen, bestes Set, geschätztes Maximum | Bankdrücken, Kniebeuge, Maschinen |
| Wiederholungen mit Körpergewicht | Wiederholungen, optional Zusatzgewicht, Pause | Wiederholungen, Zusatzgewicht | Wiederholungen gesamt, bestes Set | Liegestütz, Klimmzug, Dips |
| Wiederholungen mit Unterstützung | Unterstützungsgewicht, Wiederholungen, Pause | Unterstützungsgewicht, Wiederholungen | Abnahme der Unterstützung | Klimmzug- und Dip-Maschine |
| Einseitig | wie oben, je Seite | Werte je Seite | wie oben, Seitenvergleich | Ausfallschritt, einarmiges Rudern |
| Halten auf Zeit | Zielzeit, optional Zusatzgewicht, Pause | Zeit | längste Haltezeit, Gesamtzeit | Plank, Wandsitz, Dead Hang |
| Intervall | Arbeitszeit, Pausenzeit, Runden, optional Intensität je Phase | absolvierte Runden, Arbeitszeit, Intensität | Runden, Arbeitszeit gesamt | Tabata, HIIT am Rad, Rudern 500 m × 6 |
| Ausdauer | Dauer und/oder Distanz, optional Intensität | Dauer, Distanz, Intensität, Kalorien, Herzfrequenz | Distanz, Tempo, Dauer | Laufband, Crosstrainer, Rudergerät |
| Gewicht und Strecke | Gewicht, Distanz oder Zeit | Gewicht, Distanz, Zeit | Gesamtstrecke mit Last | Farmer's Walk, Schlitten |
| Runden-Format (AMRAP, EMOM) | Zeitfenster, enthaltene Übungen mit Zielwerten | Runden, Wiederholungen | Runden je Zeitfenster | Zirkeltraining |

Die Liste ist erweiterbar. Jede Übung der Bibliothek erhält eine Standard-Erfassungsart und die Liste der für sie erlaubten Arten.

## 6. Fachliche Regeln

| ID | Regel |
|---|---|
| FR-01 | Ein Sportler hat höchstens ein aktives Training. Ein neuer Start fragt, ob das laufende fortgesetzt oder verworfen wird. |
| FR-02 | Ein Training gilt erst als Trainingseinheit, wenn es beendet wurde. Abgebrochene Trainings werden nicht gespeichert. |
| FR-03 | Die Streak zählt **Wochen** (Wochenbeginn aus den Einstellungen) in der Zeitzone des Sportlers. Eine Woche zählt, wenn in ihr mindestens die geplante Zahl an Einheiten beendet wurde; ohne Programm reicht eine Einheit. Gezählt werden zusammenhängend erfüllte Wochen bis zur Vorwoche; die laufende Woche zählt mit, sobald sie erfüllt ist, und unterbricht die Streak nicht, solange sie noch läuft. Eine Einheit zählt am Tag ihres Endes. Geplante Ruhetage unterbrechen nichts. (Klärung #23 Punkt 10, E-82) |
| FR-04 | Geschätzte Plandauer = Summe aller Pausenzeiten plus eine feste Ausführungszeit pro Satz (Startwert 45 Sekunden, konfigurierbar). |
| FR-05 | Das beste Set einer Übung ist der Satz mit dem höchsten Gewicht, bei Gleichstand mit mehr Wiederholungen. |
| FR-06 | Gewichte werden in kg mit einer Nachkommastelle gespeichert. Die Umrechnung in lbs erfolgt nur in der Anzeige. |
| FR-07 | Vom KI-Trainer erzeugte Pläne halten je nach Fokus Wiederholungs- und Pausenbereiche ein (z. B. Kraft: wenige Wiederholungen, lange Pausen; Hypertrophie: mittlere Bereiche). Grundübungen erhalten weniger Wiederholungen und längere Pausen als Isolationsübungen. |
| FR-08 | Vom KI-Trainer erzeugte Pläne enthalten 3 bis 8 Übungen, Standard 5, und verteilen die Übungen ausgewogen auf die gewünschten Muskelgruppen. |
| FR-09 | Der KI-Trainer darf nur auf Daten des anfragenden Sportlers zugreifen. Ein Werkzeugaufruf, der fremde IDs nennt, schlägt fehl. |
| FR-10 | Ein geteilter Plan wird beim Import kopiert. Spätere Änderungen am Original wirken nicht auf die Kopie. |
| FR-11 | Eine Übung ist in einem Gym ausführbar, wenn mindestens ein wirksam verfügbares Gerät eines zugeordneten Gerätetyps vorhanden ist oder die Übung kein Gerät benötigt. Gym-spezifische Einschränkungen gehen der globalen Zuordnung vor. Für die meldende Person gilt ihre eigene, noch unbestätigte Meldung bereits als wirksam (FA-GYM-13). |
| FR-19 | Werte, die Mitglieder an einem Gerät bewusst abweichend vom Herstellermodell gesetzt haben, werden durch die Herstellerabfrage nicht überschrieben. |
| FR-20 | Eine Geräteangabe gilt als bestätigt, wenn eine Person sie anlegt, ändert oder ausdrücklich bestätigt oder wenn ein Training eine darauf beruhende Übung erfolgreich protokolliert. |
| FR-21 | Der Standort wird nur zur Bestimmung des aktuellen Gyms verwendet. Er wird weder gespeichert noch protokolliert; gespeichert wird nur das ermittelte Gym. |
| FR-22 | Ein Gym gilt als „am Standort“, wenn der Standort innerhalb eines Umkreises um seine Koordinaten liegt (Startwert 150 m, unter Berücksichtigung der gemeldeten Ortungsgenauigkeit). |
| FR-23 | Für Programmvorschläge gilt das Gym des Programms (Standard: festes Gym; bei hinterlegtem Anbieter der am häufigsten genutzte Standort). Ohne festes Gym und ohne Anbieter erstellt der Agent ein Programm mit allgemein verbreiteten Geräten und weist in der Erklärung darauf hin, dass die Ausführbarkeit nicht geprüft ist. |
| FR-24 | Eine Aussage aus dem Erstgespräch wird erst nach Bestätigung der Zusammenfassung in den Einstellungen gespeichert. Ändert der Sportler eine Angabe später in den Einstellungen, gilt immer der zuletzt gesetzte Wert, unabhängig von seiner Herkunft. |
| FR-25 | Volumen in kg wird nur für Erfassungsarten mit Gewicht berechnet. Dashboard-Kennzahlen weisen Ausdauer- und Intervallarbeit getrennt aus (z. B. „Kraft: 8.400 kg · Ausdauer: 25 Min, 4,2 km“). Die Streak zählt alle Erfassungsarten. |
| FR-26 | Vorbelegung eines Satzes in dieser Reihenfolge: im Training geänderter Wert, Zielwert des Plans bzw. Programms mit Progression, zuletzt erreichter Wert, Standardwert der Erfassungsart. Erfassungsart-Parameter und Geräteeinstellungen kommen aus den Übungseinstellungen. |
| FR-27 | Nächster fälliger Trainingstag = erster Trainingstag des Programms in der Reihenfolge, der seit dem letzten Abschluss des jeweiligen Vorgängers noch nicht absolviert wurde. Eine neue Woche beginnt am Montag (bzw. dem in den Einstellungen gewählten Wochenbeginn); nicht absolvierte Tage der Vorwoche werden nicht nachgeholt, außer der Sportler wählt sie. |
| FR-28 | Aktive Zeit = Summe der Zeiten zwischen Start und Abschluss von Sätzen, Intervallen und Ausdauerphasen; bei Wiederholungssätzen ohne Start wird je Satz ein Standardwert (45 s, konfigurierbar) angesetzt. Pausenzeit = Gesamtdauer minus aktive Zeit. |
| FR-29 | Planerfüllung = absolvierte Sätze bzw. Runden mit mindestens 90 % der Zielwiederholungen bzw. Zielzeit geteilt durch geplante Sätze bzw. Runden. Ersetzte Übungen zählen als erfüllt, übersprungene nicht. |
| FR-30 | Geschätztes Maximum aus Gewicht und Wiederholungen nach einer festen Formel (z. B. Epley), nur für Sätze bis 12 Wiederholungen. Aufwärmsätze zählen nicht. |
| FR-31 | **Leistungsabhängige Auslöser, Entscheidung von Fall zu Fall:** Ein nächtlicher Lauf berechnet für jeden Sportler mit eingeschalteter Aktualisierung die Signale aus den Trainingsdaten: Stagnation (FR-14), übertroffene Zielwerte, Planerfüllung, übersprungene oder ersetzte Übungen, Trainingstreue, Verschiebungen, Zeit seit der letzten angenommenen Änderung, Akzeptanz früherer Vorschläge. Liegt mindestens ein Signal vor, beurteilt der Agent den Einzelfall und entscheidet, ob ein Vorschlag sinnvoll ist, und wenn ja, ob als Intensitätsanpassung oder Umbau. Er begründet die Entscheidung; die Begründung steht im Vorschlag. Es gibt keine feste Frist zwischen Vorschlägen. Schutzregeln: kein neuer automatischer Vorschlag, solange einer offen ist; höchstens einer je Nacht; nach einer Ablehnung berücksichtigt der Agent den Ablehnungsgrund und schlägt dasselbe nicht erneut vor. Ohne Signal findet kein Aufruf des Sprachmodells statt. |
| FR-32 | Manuelle Auslösungen sind auf 10 pro Kalendertag (Zeitzone des Sportlers) begrenzt. Automatische Vorschläge zählen nicht dazu. Ein Vorschlag, der fehlschlägt, zählt nicht. |
| FR-33 | **Bestleistung im Kontrahenten-Modus:** Mitgeteilt werden Bestleistungen der Arten bestes Gewicht, geschätztes Maximum, meiste Wiederholungen, längste Haltezeit, größte Distanz bzw. bestes Tempo und meiste Runden, jeweils je Übung. Voraussetzung: Die Übung wurde zuvor mindestens in zwei Trainings ausgeführt (die ersten Einträge einer neuen Übung gelten nicht als Bestleistung), der Satz ist nicht rückgängig gemacht und der Wert ist plausibel (FA-VOICE-04). |
| FR-34 | Eine Mitteilung „Training gestartet“ entsteht je Training genau einmal, beim ersten Start. Ein fortgesetztes Training löst keine weitere aus. |
| FR-35 | Maßgeblich für die Reaktionstexte ist das Geschlecht der Person, an die sich die Reaktion richtet, laut Fitnessprofil; ohne Angabe gilt die neutrale Fassung. Der Absender sieht vor dem Senden genau den Text, der ankommt. |
| FR-12 | Pro Sportler gibt es höchstens ein aktives Trainingsprogramm und höchstens einen offenen Planvorschlag. Ein neuer Vorschlag ersetzt einen offenen älteren (Status „ersetzt"). |
| FR-13 | Ein Aktualisierungsvorschlag tauscht standardmäßig höchstens ein Drittel der Übungen eines Programms aus, damit Fortschritt messbar bleibt. Ausnahme: Übungen, die nicht mehr ausführbar sind, werden immer ersetzt. Ein Vorschlag darf auch **ganz ohne Austausch** auskommen und nur die **Intensität erhöhen oder reduzieren** (Gewicht, Wiederholungen, Sätze, Pausen, Zeiten, Runden, Intensitätsstufe). Der Agent wählt diese Form bevorzugt, wenn die Übungen grundsätzlich passen, z. B. bei übertroffenen Zielwerten (erhöhen) oder sinkender Planerfüllung bzw. Erschöpfungszeichen (reduzieren). |
| FR-14 | Eine Übung gilt als stagniert, wenn über mindestens drei Einheiten weder Gewicht noch Wiederholungen beim besten Satz gesteigert wurden. Stagnation führt zuerst zu einer Anpassung von Sätzen und Wiederholungen, erst danach zu einem Austausch. |
| FR-15 | Jeder Austausch braucht einen Grund aus einer festen Liste (Stagnation, Gerät nicht verfügbar, neue Einschränkung, Zieländerung, Abwechslung, häufig übersprungen, Wunsch des Sportlers) plus eine Erklärung in Sätzen. Ein Vorschlag ohne Begründung für jeden Austausch wird nicht angezeigt. |
| FR-16 | Ersatzübungen sollen dasselbe Bewegungsmuster oder dieselben primären Muskelgruppen abdecken wie die ersetzte Übung, sofern der Grund nicht etwas anderes verlangt. |
| FR-17 | Zielgewichte werden auf die Gewichtsschritte des Geräts im gewählten Gym gerundet. |
| FR-18 | Akzeptanzquote = angenommene Änderungen geteilt durch vorgeschlagene Änderungen über die letzten drei Vorschläge. Liegt sie unter 50 %, wird die Anzahl der Änderungen im nächsten Vorschlag halbiert und die niedrige Akzeptanz geht als Signal in die nächtliche Einzelfallentscheidung ein (FR-31), sodass der Agent zurückhaltender vorschlägt. |

---

## 7. Nicht-funktionale Anforderungen (fachliche Sicht)

| ID | Anforderung |
|---|---|
| NFA-00 | **Priorität der Erfassung:** Die Satzerfassung im aktiven Training hat Vorrang vor allen anderen Funktionen bei Gestaltung, Leistung und Tests. Ein Satz im Normalfall: ein Tippen oder ein Sprachbefehl, gespeichert in unter 100 ms ohne Warten auf den Server. Ein Sprachbefehl ist innerhalb von 1,5 Sekunden nach Sprechende bestätigt. |
| NFA-01 | **Bedienbarkeit im Studio:** Alle Bedienelemente im aktiven Training sind mit einer Hand und mit verschwitzten Fingern bedienbar (Zielgröße mindestens 48 × 48 Pixel). Wichtige Zahlen sind aus etwa 1,5 m Entfernung lesbar. |
| NFA-02 | **Reaktionszeit:** Bildschirmwechsel unter 300 ms, Satzabschluss sofort (ohne Warten auf den Server). |
| NFA-03 | **KI-Antwortzeit:** Erste sichtbare Zeichen einer Chat-Antwort innerhalb von 3 Sekunden, ein Plan in unter 30 Sekunden (bei Standardlast). |
| NFA-04 | **Verfügbarkeit:** 99 % im Monat für die Fach-API. Das aktive Training ist von Serverausfällen nicht betroffen. |
| NFA-05 | **Datenschutz:** Verarbeitung nach DSGVO, Betrieb und Datenhaltung auf Servern in Deutschland (einschließlich Sicherungen), Datenminimierung, Recht auf Auskunft (Export) und Löschung. Trainings- und Ernährungsdaten sind Gesundheitsdaten im weiteren Sinne und werden entsprechend geschützt. |
| NFA-06 | **KI mit externem Anbieter, anonymisiert:** Das Sprachmodell wird von einem externen Anbieter bezogen (leistungsstärkstes verfügbares Modell). Vor jeder Übermittlung werden die Daten anonymisiert: keine Namen, E-Mail-Adressen, Konto- oder Geräte-IDs, keine Adressen oder Koordinaten, Gyms nur als Gerätebestand ohne Namen und Ort, Zeitangaben relativ statt als Datum, interne IDs durch kurzlebige Platzhalter ersetzt, freie Texte des Sportlers vor dem Senden auf personenbezogene Angaben geprüft und maskiert. Weil die Daten anonymisiert und keiner Person zuordenbar sind, ist die Wahl des Anbieters frei und richtet sich nach Qualität und Kosten. Die Datenschutzhinweise nennen den Anbieter und das Restrisiko bei frei formulierten Texten. |
| NFA-07 | **Barrierefreiheit:** WCAG 2.2 Stufe AA, insbesondere Kontraste in beiden Designs, Bedienbarkeit per Tastatur und Screenreader-Beschriftungen. |
| NFA-08 | **Mehrsprachigkeit:** Alle Texte über Übersetzungsdateien, keine fest verdrahteten Texte. |
| NFA-09 | **Geräte:** Aktuelle Versionen von Chrome, Safari (iOS ab 16.4 für Web Push), Firefox und Edge. Bildschirmbreiten ab 320 Pixel. |
| NFA-10 | **Gesundheitsdaten:** Körperdaten und Einschränkungen werden nur mit ausdrücklicher Einwilligung verarbeitet (Art. 9 DSGVO), getrennt widerrufbar und nur für die Planerstellung verwendet. Administratoren haben keinen Zugriff darauf. |
| NFA-11 | **Nachvollziehbarkeit:** Für jeden Planvorschlag ist gespeichert, auf welchen Daten (Gerätebestand, Profilstand, Zeitraum der Historie) er beruht, damit Erklärungen überprüfbar sind. |
| NFA-12 | **Standortdaten:** Die Standortbestimmung erfolgt nur nach ausdrücklicher Zustimmung, nur beim Öffnen bzw. Zurückkehren in die App (keine Hintergrundortung) und ohne Speicherung von Koordinaten. |
| NFA-13 | **Audioeingabe:** Sprachaufnahmen werden nur zur Umwandlung in Text verwendet und danach sofort verworfen. Gespeichert wird nur der vom Sportler bestätigte Text. |
| NFA-14 | **Kontrahenten-Modus:** Daten gehen nur an Personen, mit denen eine bestätigte, persönlich hergestellte Verbindung besteht, und nur im eingewilligten Umfang. Die Geschlechtsangabe wird nur für die Form der Reaktionstexte verwendet und nie als Wert übertragen. Benachrichtigungen enthalten so wenig wie möglich, weil sie auf dem Sperrbildschirm sichtbar sein können. Mitteilungen werden nach 90 Tagen gelöscht. |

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

1. Eine eingeladene Person kann sich über den Einladungslink registrieren (ohne Einladung ist keine Registrierung möglich), die Datenschutzhinweise bestätigen, einen Plan mit drei Übungen anlegen, ein Training absolvieren und es in der Historie sehen.
2. Das Training aus Punkt 1 lässt sich im Flugmodus vollständig durchführen und erscheint nach Wiederherstellung der Verbindung auf einem zweiten Gerät.
3. Die Anfrage „Erstelle mir einen Push-Tag für Muskelaufbau mit Kurzhanteln" erzeugt einen gespeicherten Plan mit 5 Übungen, die alle in der Bibliothek existieren, mit Kurzhanteln ausführbar sind und Brust, Schultern und Trizeps abdecken.
4. Während eine KI-Antwort entsteht, kann die App geschlossen werden. Nach dem erneuten Öffnen ist die vollständige Antwort im Chat sichtbar.
5. Eine Erinnerung für 18:00 Uhr wird bei geschlossener App zugestellt.
6. Ein LOCALlift-Backup wird zweimal importiert und erzeugt keine doppelten Einträge.
7. Nach der Kontolöschung sind in der Datenbank und in Keycloak keine Daten der Person mehr vorhanden.
8. Für ein Gym ohne Langhantel und mit Kabelzug, Kurzhanteln bis 30 kg und Beinpresse erzeugt der Agent für „Muskelaufbau, 3 Tage, 60 Minuten, Fortgeschritten" ein Programm, das nur auf diesen Geräten ausführbare Übungen enthält, Zielgewichte im Bereich der Kurzhanteln rundet und eine Gesamterklärung zeigt.
9. Wird im Gym die Beinpresse von zwei Personen als defekt gemeldet, erhält ein betroffener Sportler einen Vorschlag, in dem die Beinpresse ersetzt und mit „Gerät nicht verfügbar" begründet ist. Bis zur Annahme bleibt das bisherige Programm aktiv.
10. Ein Sportler lehnt in einem Vorschlag einen von drei Austauschen ab und nimmt den Rest an. Im aktiven Programm stehen danach zwei neue und die eine bisherige Übung, und der abgelehnte Austausch erscheint im nächsten regulären Vorschlag nicht erneut.
11. Ohne Einwilligung zur Nutzung von Gesundheitsangaben enthält die Erklärung eines Vorschlags keinen Bezug auf Körperdaten oder Einschränkungen.
12. Eine Person richtet ein neues Gym aus der Vorlage „typisches Fitnessstudio“ in unter fünf Minuten auf dem Smartphone ein, ohne Gewichtsbereiche von Hand einzugeben, wo Herstellermodelle gewählt wurden.
13. Ein Hersteller ändert in seinen Daten den Gewichtsbereich eines Modells. Nach der nächsten regelmäßigen Abfrage zeigen alle Geräte mit diesem Modell den neuen Bereich, außer jenen mit bewusst abweichenden Werten.
14. Mit Zustimmung zur Standortbestimmung öffnet ein Sportler die App in einem Standort seines hinterlegten Anbieters; dieser Standort wird ohne Rückfrage als aktuelles Gym gesetzt. Ohne Zustimmung ist das feste Gym vorausgewählt und kann mit einem Tippen gewechselt werden.
15. Ein Training nach Plan lässt sich ohne Gym starten und abschließen; die App zeigt dabei den Hinweis, dass die Ausführbarkeit nicht geprüft ist.
16. Ein Sportler beschreibt im Erstgespräch per Sprache „Ich will Muskeln aufbauen, kann dreimal die Woche eine Stunde und habe Probleme mit der linken Schulter“. Der Agent fragt nicht erneut nach Tagen oder Dauer, holt die Einwilligung für die Schulterangabe ein, fragt nach der Erfahrung, zeigt eine Zusammenfassung und speichert nach Bestätigung alle Angaben, die danach in den Einstellungen sichtbar und änderbar sind.
17. Ein Sportler absolviert ein Training mit 5 Übungen und 15 Sätzen ausschließlich per Sprachbefehl, auch im Flugmodus (mit zuvor geladenem Sprachmodell auf dem Gerät). Jeder Satz wird sichtbar bestätigt; ein falsch verstandener Satz wird mit „Rückgängig“ korrigiert.
18. Bei planmäßig ausgeführten Sätzen braucht die Erfassung eines Satzes genau ein Tippen.
19. Ein Sportler ändert im Training beim Rudergerät die Intervalle von 40/20 auf 30/30 Sekunden und stellt an der Beinpresse „Sitz 5“ ein. Beim nächsten Training sind beide Einstellungen ohne erneute Eingabe vorbelegt bzw. angezeigt.
20. Eine Plank wird als Halten auf Zeit mit Timer erfasst, ein Laufband als Ausdauer mit Dauer und Distanz, und beide erscheinen in der Historie mit passenden Kennzahlen statt Gewicht und Wiederholungen.
21. Ein Sportler mit Wochenplan Mo/Mi/Fr lässt Montag aus und trainiert Dienstag; die App schlägt am Dienstag „Tag A“ vor, der Montag erscheint im Kalender als verschoben, und die Woche zählt bei drei Trainings als vollständig erfüllt.
22. Nach dem Training zeigt die Zusammenfassung Dauer (aktiv und Pause), Planerfüllung, neue Bestleistungen und den Vergleich zum letzten gleichen Trainingstag; in der Statistik erscheinen die Werte im Diagramm der Woche.
23. Im Flugmodus lassen sich ein Plan anlegen, ein Training absolvieren, ein Gerät im Gym als defekt melden und das Fitnessprofil ändern; nach Wiederherstellung der Verbindung sind alle Änderungen auf einem zweiten Gerät sichtbar. Nur der KI-Trainer ist offline gesperrt.
24. Eine an den KI-Anbieter gesendete Anfrage enthält in einer Prüfung mit Testdaten weder Name, E-Mail, Gym-Name, Adresse noch Datumsangaben des Sportlers.
25. Nach zehn manuell angeforderten Aktualisierungen an einem Tag ist die Schaltfläche bis Mitternacht gesperrt und nennt den Grund.
26. Ein Sportler legt ein Homegym an, das in der Gym-Suche anderer nicht erscheint. Über einen Link nutzt ein zweites Mitglied dasselbe Homegym mit und erhält ein dazu passendes Programm; nach Widerruf des Links und Beenden des Zugriffs ist es für das zweite Mitglied nicht mehr sichtbar.
27. MVP: In einer leeren Installation legt ein Mitglied ein Gym an, erfasst eine Beinpresse von Hand und ordnet ihr zwei Übungen zu. Ein zweites Mitglied findet diese Beinpresse in der Gerätesuche und übernimmt sie in ein anderes Gym, ohne Angaben erneut einzugeben; beide Übungen gelten dort als ausführbar.
28. Ein Sportler fragt den Trainer nach einer Übung, die nicht in der Bibliothek steht. Der Trainer findet sie im Web, zeigt eine Vorschau mit Quellenlinks, und nach Bestätigung ist die Übung mit dem Kennzeichen „vom Trainer ergänzt, ungeprüft“ in einem Plan verwendbar. Bei einer frei erfundenen Bezeichnung legt der Trainer keine Übung an.
29. Zwei Mitglieder mit eingeschaltetem Kontrahenten-Modus verbinden sich, indem eines den QR-Code des anderen scannt und beide bestätigen. Startet das eine ein Training, erhält das andere innerhalb weniger Sekunden eine Benachrichtigung mit dem Namen und dem Trainingstag und antwortet mit einer vorgefertigten Reaktion, die beim ersten ankommt. Eine neue Bestleistung wird ebenso mitgeteilt.
30. Ohne Einwilligung erscheint weder ein QR-Code noch der Scanner. Ohne Geschlechtsangabe im Fitnessprofil erhält eine Person nur neutrale Reaktionstexte. Ein Screenshot des QR-Codes lässt sich nicht zum Verbinden nutzen. Ein drittes Mitglied ohne Verbindung sieht von beiden nichts. Nach dem Beenden der Verbindung erhält keines mehr Mitteilungen des anderen.
