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
| E-14 | Umfang der Änderungen je Vorschlag | **Entschieden (12.11.2026):** Höchstens ein Drittel der Übungen wird getauscht (außer nicht mehr ausführbare). Ein Vorschlag kann auch nur die Intensität erhöhen oder reduzieren, ohne eine Übung zu tauschen. | — |
| E-15 | Gesundheitsangaben | **Entschieden (12.11.2026):** Wie Annahme: Körperdaten und Einschränkungen nur mit eigener Einwilligung (Art. 9 DSGVO). | — |
| E-16 | Gerätekatalog | **Entschieden (12.11.2026):** Im MVP entsteht der Katalog nur aus Einträgen der Mitglieder: Wer ein Gerät als Erster erfasst, gibt alles selbst an, einschließlich der möglichen Übungen. Automatisch geladene Herstellerdaten und Vorlagen folgen in Ausbaustufe 2. | — |
| E-17 | Verfügbarkeit von Herstellerdaten | **Entschieden (12.11.2026):** Für den MVP nicht nötig, da die Mitglieder alles selbst erfassen. Die Prüfung, welche Hersteller Daten maschinenlesbar und mit Nutzungserlaubnis bereitstellen, bleibt Voraussetzung für Ausbaustufe 2. | — |
| E-18 | Wirksamkeit von Meldungen | **Entschieden (12.11.2026):** Wie Annahme: „Defekt“ und „Nicht mehr da“ wirken nach zweiter Bestätigung oder 48 Stunden ohne Widerspruch. | — |
| E-19 | Sichtbarkeit von Beiträgen | **Entschieden (12.11.2026):** Anonym („von einem Mitglied“). | — |
| E-20 | Scannen von Geräte-Codes | **Entschieden (12.11.2026):** Entfällt. Geräte werden über Suche bzw. Artikelnummer gefunden. | — |
| E-21 | Umkreis der Gym-Erkennung | **Entschieden (12.11.2026):** Wie Annahme: 150 m, abhängig von der Ortungsgenauigkeit. | — |
| E-22 | Ortsermittlung ohne Server | **Entschieden (12.11.2026):** Wie Annahme: Abgleich zuerst lokal mit gespiegelten Gyms, Serverabfrage mit gerundeten Koordinaten nur als Rückfall. | — |
| E-23 | Geokodierung beim Anlegen | **Entschieden (12.11.2026):** Photon (Open Source, OpenStreetMap-Daten), selbst betrieben als Container auf dem Server in Deutschland; Adressvorschläge und Rückwärtssuche, keine Daten an Dritte, Quellenangabe „© OpenStreetMap-Mitwirkende“. | — |
| E-24 | Programm ohne festes Gym | **Entschieden (12.11.2026):** Wie Annahme: Agent nutzt allgemein verbreitete Geräte und weist auf fehlende Prüfung hin. | — |
| E-25 | Spracherkennung | **Entschieden (12.11.2026):** Kleines Whisper-Modell auf dem Gerät (im Browser), für Chat, Erstgespräch und Sprachbefehle; kein Spracherkennungsdienst auf dem Server. | — |
| E-26 | Sprachausgabe der Antworten | Kann-Funktion über die Sprachausgabe des Browsers | Weglassen; serverseitige Sprachsynthese |
| E-27 | Umfang des Erstgesprächs | Pflicht: Ziel, Erfahrung, Tage, Dauer; höchstens etwa zehn Rückfragen | Mehr Pflichtfelder (z. B. Gym); feste Fragenliste statt freier Gesprächsführung |
| E-28 | Zitate zu Angaben | Zitat der Aussage wird gespeichert und ist für den Sportler sichtbar | Nur Herkunft und Datum, kein Zitat (weniger gespeicherter Text) |
| E-29 | Spracherkennung offline im Training | **Entschieden (12.11.2026):** Durch E-25 gelöst: Das Whisper-Modell auf dem Gerät arbeitet auch offline. Offen bleibt nur die Modellgröße (E-46). | — |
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
| E-41 | Inhalte des eigenen Designs | **Entschieden (12.11.2026):** Das Design wird mit Claude Design erstellt und vollständig anhand der in den Planungsdokumenten festgelegten Funktionen generiert (Designsystem, Komponenten, alle Bildschirme). | — |
| E-42 | Wer darf einladen | Administratoren; Mitglieder nur mit Kontingent (Standard 0) | Jedes Mitglied mit festem Kontingent; nur Administratoren |
| E-43 | Mindestabstand automatischer Vorschläge | Höchstens ein automatischer Vorschlag pro 7 Tage; Schwellen laut FR-31 | Kürzerer Abstand (3 Tage); nur nachts gebündelt |
| E-44 | Restrisiko Freitext | Freitexte werden automatisch maskiert; das Restrisiko wird in den Datenschutzhinweisen benannt | Freitext vor dem Senden der Person zur Bestätigung anzeigen; Freitext gar nicht an den Anbieter senden |
| E-45 | Konfliktlösung bei Plänen | Automatisches Zusammenführen getrennter Teile, sonst Auswahl durch die Person | Immer neueste Fassung gewinnt |
| E-46 | Größe des Whisper-Modells | Kleinste Größe, die im Studiolärm Zahlen und Befehle zuverlässig erkennt (Kandidaten „tiny“ und „base“, quantisiert); Auswahl im ersten Frontend-Spike | Größeres Modell für bessere Qualität im Chat, längerer Download |
| E-47 | Homegym teilen | Teilen per Link als Mitnutzung desselben Homegyms (immer aktueller Bestand); Eigentümer entscheidet, ob Mitnutzende mitpflegen dürfen (Standard: nur ansehen); keine Namen sichtbar | Teilen nur als Kopie (jede Person pflegt ihr eigenes Homegym); Mitnutzende dürfen immer mitpflegen |
| E-48 | Hilfe bei der Übungszuordnung im MVP | Bibliothek wird nach der Art des Geräts vorsortiert, die Person wählt selbst; keine automatische Zuordnung | Vorschläge durch den Agenten zum Bestätigen; ganz ohne Vorsortierung |
| E-49 | Umfang von „alles selbst“ im MVP | **Entschieden (12.11.2026):** Betrifft Gyms, Geräte und die Zuordnung von Übungen zu Geräten. Die Übungsbibliothek startet mit einer soliden Grundlage und wird von Hand und durch den Agenten per Websuche erweitert. | — |
| E-50 | Start von Ausbaustufe 2 | Nach dem MVP, sobald Herstellerquellen rechtlich und technisch geklärt sind (E-17) | Herstellerdaten dauerhaft weglassen |
| E-51 | Umfang des Grundbestands an Übungen | LOCALlift-Bestand (ca. 130) ergänzt auf rund 250 geprüfte Übungen mit Abdeckung aller Muskelgruppen, Equipment- und Erfassungsarten | Start mit den 130 Übungen; größerer Bestand aus einer lizenzierten Quelle |
| E-52 | Sichtbarkeit ergänzter Übungen | Von Mitgliedern vorgeschlagene und vom Agenten recherchierte Übungen sind sofort für alle nutzbar, gekennzeichnet als „ungeprüft“, bis ein Administrator sie prüft | Für alle erst nach Freigabe sichtbar; ohne Prüfung |
| E-53 | Websuche des Agenten | Websuch-Werkzeug des LLM-Anbieters oder eigene Suchschnittstelle; mindestens zwei übereinstimmende Quellen, Bestätigung durch den Sportler vor dem Speichern | Nur Quellen aus einer festen Liste vertrauenswürdiger Seiten; Speichern ohne Bestätigung |
