# Gymprint – Offene Entscheidungen

Die Planungsdokumente gehen bei den folgenden Punkten von einer Annahme aus. Sie sollten vor Beginn der Umsetzung bestätigt oder geändert werden.

| Nr. | Thema | Annahme in den Dokumenten | Alternativen |
|---|---|---|---|
| E-01 | Hosting des Sprachmodells | **Entschieden (12.11.2026):** Leistungsstärkstes Modell eines externen Anbieters; übermittelte Daten werden anonymisiert (Auftragsverarbeitung, kein Training, keine Speicherung). | — |
| E-02 | Modellgröße | **Entschieden (12.11.2026):** Entfällt durch E-01, es wird kein eigenes Modell betrieben. | — |
| E-03 | KI-Integration im Backend | **Entschieden (12.11.2026):** Spring AI. | — |
| E-04 | Offline-Umfang | **Entschieden (12.11.2026):** Die gesamte App ist offline nutzbar (lesen und schreiben, inklusive Pläne), nur die KI-Unterstützung nicht. | — |
| E-05 | Registrierung | **Entschieden (12.11.2026):** Nur auf Einladung, abgewickelt über einen zentralen Keycloak. | — |
| E-06 | Plan teilen | **Entschieden (12.11.2026):** Teilen nur per Link, die Übernahme erfordert eine Anmeldung. | — |
| E-07 | Zielgruppe | **Entschieden (12.11.2026):** Einzelpersonen; Mitglieder sehen sich vorerst gegenseitig nicht. | Später Trainer-Kunden-Beziehungen |
| E-08 | Betriebsumgebung | **Entschieden (12.11.2026):** Container auf einem Server in Deutschland, Sicherungen ebenfalls in Deutschland. | Konkrete Orchestrierung (Docker Compose oder Kubernetes) noch festzulegen |
| E-09 | Paketmanager Frontend | **Entschieden (12.11.2026):** pnpm mit sicherer Konfiguration (gesperrte Lockdatei, Freigabeliste für Installationsskripte, Mindestalter neuer Versionen, Audit). | — |
| E-10 | Design | **Entschieden (12.11.2026):** Eigenes Gymprint-Design; LOCALlift-Design wird nicht übernommen. Details siehe E-41. | — |
| E-11 | Wer erfasst Gyms und Geräte | **Entschieden (12.11.2026):** Die Mitglieder halten Gyms und Geräte gemeinsam aktuell. Administratoren moderieren nur. | — |
| E-12 | Auslöser der Planaktualisierung | **Entschieden (12.11.2026):** Leistungsabhängig statt fester Intervalle; zusätzlich bis zu 10 manuelle Auslösungen pro Tag. | — |
| E-13 | Auslegung „je nach Akzeptanz" | **Entschieden (12.11.2026):** Wie in der Auslegung: Aktualisierung nur mit Zustimmung; die Annahmequote steuert die Zahl der Änderungen und, statt eines längeren Intervalls, die Auslöseschwellen. | — |
| E-14 | Umfang der Austausche je Vorschlag | höchstens ein Drittel der Übungen, außer bei nicht mehr ausführbaren Übungen | frei durch den Agenten; fest eine bis zwei Übungen je Trainingstag |
| E-15 | Gesundheitsangaben | Körperdaten und Einschränkungen nur mit eigener Einwilligung (Art. 9 DSGVO) | Diese Angaben ganz weglassen, um die rechtliche Einordnung zu vereinfachen |
| E-16 | Gerätekatalog | Eigene Gerätetypen, ergänzt um automatisch geladene Herstellerdaten und Mitgliederdatensätze | Nur Gerätetypen ohne Herstellerebene |
| E-17 | Verfügbarkeit von Herstellerdaten | Vor Umsetzung wird geprüft, welche Hersteller Daten maschinenlesbar und mit Nutzungserlaubnis bereitstellen; ohne solche Quellen startet der Katalog mit Mitgliederdatensätzen und Datei-Importen | Gezielte Kooperationen mit einzelnen Herstellern; Verzicht auf Herstellerdaten |
| E-18 | Wirksamkeit von Meldungen | „Defekt“ und „Nicht mehr da“ wirken für andere nach zweiter Bestätigung oder 48 Stunden ohne Widerspruch | Sofort für alle; nur nach zweiter Bestätigung |
| E-19 | Sichtbarkeit von Beiträgen | Änderungen erscheinen anonym („von einem Mitglied“) | Anzeige des Anzeigenamens zur Förderung der Mitwirkung |
| E-20 | Scannen von Geräte-Codes | Kann-Funktion, nur wenn Herstellerdaten Codes enthalten | Weglassen; Pflichtfunktion |
| E-21 | Umkreis der Gym-Erkennung | 150 m, abhängig von der Ortungsgenauigkeit | Größerer Umkreis (z. B. 300 m) für große Anlagen; je Gym einstellbar |
| E-22 | Ortsermittlung ohne Server | Abgleich zuerst lokal mit gespiegelten Gyms, Serverabfrage mit gerundeten Koordinaten nur als Rückfall | Immer Serverabfrage; immer nur lokal (dann keine Erkennung unbekannter Gyms) |
| E-23 | Geokodierung beim Anlegen | Selbst betriebener oder vertraglich abgesicherter Dienst für Adressvorschläge | Keine Geokodierung, Adresse wird manuell eingegeben |
| E-24 | Programm ohne festes Gym | Agent nutzt allgemein verbreitete Geräte und weist auf fehlende Prüfung hin | Programm erst nach Wahl eines Gyms |
| E-25 | Spracherkennung | Im Browser, wo verfügbar; sonst selbst betriebener Dienst auf dem Server, Aufnahmen werden sofort verworfen | Immer serverseitig (einheitliche Qualität); nur im Browser (dann keine Audioeingabe auf manchen Geräten) |
| E-26 | Sprachausgabe der Antworten | Kann-Funktion über die Sprachausgabe des Browsers | Weglassen; serverseitige Sprachsynthese |
| E-27 | Umfang des Erstgesprächs | Pflicht: Ziel, Erfahrung, Tage, Dauer; höchstens etwa zehn Rückfragen | Mehr Pflichtfelder (z. B. Gym); feste Fragenliste statt freier Gesprächsführung |
| E-28 | Zitate zu Angaben | Zitat der Aussage wird gespeichert und ist für den Sportler sichtbar | Nur Herkunft und Datum, kein Zitat (weniger gespeicherter Text) |
| E-29 | Spracherkennung offline im Training | Erkennung des Geräts, wo offline verfügbar; als Ausweg ein kleines Befehlserkennungsmodell im Browser | Sprachbefehle nur online; immer eigenes Modell im Gerät (größerer Download) |
| E-30 | Auslösung der Sprachbefehle | Sprechtaste als Standard, Freisprechmodus nur während der Pause und optional | Aktivierungswort („Hey Gymprint“) mit dauerhaftem Zuhören; nur Sprechtaste |
| E-31 | Auswertung der Befehle | Feste Befehlsgrammatik ohne Sprachmodell (offline, vorhersehbar) | Auswertung durch das Sprachmodell auf dem Server (flexibler, aber nur online und langsamer) |
| E-32 | Erfassung aus der Benachrichtigung | Soll-Funktion, wo die Plattform Aktionen in Benachrichtigungen erlaubt | Weglassen |
| E-33 | Umfang der Erfassungsarten in Version 1 | Muss: Wiederholungen mit Gewicht, Körpergewicht, Einseitig, Halten auf Zeit, Intervall, Ausdauer. Soll: Unterstützung, Gewicht und Strecke, Supersatz/Zirkel. Kann: AMRAP, EMOM | Alle Arten in Version 1; nur Kraft und Zeit |
| E-34 | Geltungsbereich der Übungseinstellungen | Je Person und Übung für alle Pläne; Geräteeinstellungen zusätzlich je Gym | Je Plan getrennt; Geräteeinstellungen gymübergreifend |
| E-35 | Übernahme geänderter Zielwerte in den Plan | Einmalige Rückfrage beim Abschluss des Trainings | Automatisch übernehmen; nie übernehmen (nur Übungseinstellungen) |
| E-36 | Diagrammbibliothek | Bibliothek mit SVG- oder Canvas-Ausgabe, Touch-Tooltips, Theming über Design-Tokens, nur im Statistikbereich geladen; Auswahl im ersten Frontend-Spike | Eigene, schlanke Diagrammkomponenten |
| E-37 | Nachholen verpasster Trainingstage | Reihenfolge des Programms bleibt erhalten; verpasste Tage der Vorwoche werden nicht automatisch nachgeholt | Strikt nach Wochentag (verpasste Tage verfallen sofort); alle verpassten Tage nachholen |
| E-38 | Formel für das geschätzte Maximum | Epley, nur bis 12 Wiederholungen | Brzycki; keine Schätzung anzeigen |
| E-39 | Wochenbeginn | Montag, in den Einstellungen änderbar | fest Montag |
| E-40 | LLM-Anbieter | Anbieter mit Auftragsverarbeitung, Verarbeitung in der EU, Zero-Retention und Ausschluss von Modelltraining; Auswahl vor Umsetzung | — |
| E-41 | Inhalte des eigenen Designs | Eigene Designphase liefert Farben, Schriften, Logo, Tokens und Komponenten nach den Gestaltungsregeln im Aufbau-Dokument | Externe Agentur; bestehende Komponentenbibliothek mit eigenem Theme |
| E-42 | Wer darf einladen | Administratoren; Mitglieder nur mit Kontingent (Standard 0) | Jedes Mitglied mit festem Kontingent; nur Administratoren |
| E-43 | Mindestabstand automatischer Vorschläge | Höchstens ein automatischer Vorschlag pro 7 Tage; Schwellen laut FR-31 | Kürzerer Abstand (3 Tage); nur nachts gebündelt |
| E-44 | Restrisiko Freitext | Freitexte werden automatisch maskiert; das Restrisiko wird in den Datenschutzhinweisen benannt | Freitext vor dem Senden der Person zur Bestätigung anzeigen; Freitext gar nicht an den Anbieter senden |
| E-45 | Konfliktlösung bei Plänen | Automatisches Zusammenführen getrennter Teile, sonst Auswahl durch die Person | Immer neueste Fassung gewinnt |
