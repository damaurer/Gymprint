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
| E-27 | Umfang des Erstgesprächs | **Entschieden (13.11.2026):** Wie Annahme: Pflicht: Ziel, Erfahrung, Tage, Dauer; höchstens etwa zehn Rückfragen. | — |
| E-28 | Zitate zu Angaben | **Entschieden (13.11.2026):** Wie Annahme: Zitat der Aussage wird gespeichert und ist für den Sportler sichtbar. | — |
| E-29 | Spracherkennung offline im Training | **Entschieden (12.11.2026):** Durch E-25 gelöst: Das Whisper-Modell auf dem Gerät arbeitet auch offline. Offen bleibt nur die Modellgröße (E-46). | — |
| E-30 | Auslösung der Sprachbefehle | **Entschieden (13.11.2026):** Im aktiven Training hört die App bei geöffneter App von selbst zu (pausierbar); überall sonst gilt die Sprechtaste. Kein Aktivierungswort, kein Zuhören im Hintergrund. | — |
| E-31 | Auswertung der Befehle | **Entschieden (13.11.2026):** Auswertung der Befehle durch das Sprachmodell (schnelles Modell, strukturierte Ausgabe, anonymisiert). Gespräche werden vorher auf dem Gerät aussortiert. Für den Offline-Betrieb bleibt eine kleine Menge fester Grundbefehle als Rückfall (siehe E-54). | — |
| E-32 | Erfassung aus der Benachrichtigung | **Entschieden (13.11.2026):** Wie Annahme: Soll-Funktion, wo die Plattform Aktionen in Benachrichtigungen erlaubt. | — |
| E-33 | Umfang der Erfassungsarten in Version 1 | **Entschieden (13.11.2026):** Voller Umfang aller Erfassungsarten ist Pflicht und Kernfunktion der ersten Fassung, einschließlich Unterstützung, Gewicht und Strecke, Supersatz/Zirkel, AMRAP und EMOM. | — |
| E-34 | Geltungsbereich der Übungseinstellungen | **Entschieden (13.11.2026):** Wie Annahme: Je Person und Übung für alle Pläne; Geräteeinstellungen zusätzlich je Gym. | — |
| E-35 | Übernahme geänderter Zielwerte in den Plan | Einmalige Rückfrage beim Abschluss des Trainings | Automatisch übernehmen; nie übernehmen (nur Übungseinstellungen) |
| E-36 | Diagrammbibliothek | **Entschieden (13.11.2026):** Eigene, schlanke SVG-Diagrammkomponenten, keine fremde Bibliothek. | — |
| E-37 | Nachholen verpasster Trainingstage | **Entschieden (13.11.2026):** Wie Annahme: Reihenfolge des Programms bleibt erhalten; verpasste Tage der Vorwoche werden nicht automatisch nachgeholt. | — |
| E-38 | Formel für das geschätzte Maximum | **Entschieden (13.11.2026):** Wie Annahme: Epley, nur bis 12 Wiederholungen. | — |
| E-39 | Wochenbeginn | **Entschieden (13.11.2026):** Wie Annahme: Montag, in den Einstellungen änderbar. | — |
| E-40 | LLM-Anbieter | **Entschieden (13.11.2026):** Der Anbieter ist frei wählbar und austauschbar, weil die Daten anonymisiert und nicht zuordenbar gesendet werden; Auswahl nach Qualität und Kosten. | — |
| E-41 | Inhalte des eigenen Designs | **Entschieden (12.11.2026):** Das Design wird mit Claude Design erstellt und vollständig anhand der in den Planungsdokumenten festgelegten Funktionen generiert (Designsystem, Komponenten, alle Bildschirme). | — |
| E-42 | Wer darf einladen | **Entschieden (13.11.2026):** Wie Annahme: Administratoren; Mitglieder nur mit Kontingent (Standard 0). | — |
| E-43 | Mindestabstand automatischer Vorschläge | **Entschieden (13.11.2026):** Kein fester Abstand. Ein nächtlicher Job prüft jeden Sportler, und der Agent entscheidet von Fall zu Fall, ob ein Vorschlag entsteht. | — |
| E-44 | Restrisiko Freitext | **Entschieden (13.11.2026):** Wie Annahme: Freitexte werden automatisch maskiert; das Restrisiko wird in den Datenschutzhinweisen benannt. | — |
| E-45 | Konfliktlösung bei Plänen | **Entschieden (13.11.2026):** Wie Annahme: Automatisches Zusammenführen getrennter Teile, sonst Auswahl durch die Person. | — |
| E-46 | Größe des Whisper-Modells | Kleinste Größe, die im Studiolärm Zahlen und Befehle zuverlässig erkennt (Kandidaten „tiny“ und „base“, quantisiert); Auswahl im ersten Frontend-Spike | Größeres Modell für bessere Qualität im Chat, längerer Download |
| E-47 | Homegym teilen | Teilen per Link als Mitnutzung desselben Homegyms (immer aktueller Bestand); Eigentümer entscheidet, ob Mitnutzende mitpflegen dürfen (Standard: nur ansehen); keine Namen sichtbar | Teilen nur als Kopie (jede Person pflegt ihr eigenes Homegym); Mitnutzende dürfen immer mitpflegen |
| E-48 | Hilfe bei der Übungszuordnung im MVP | Bibliothek wird nach der Art des Geräts vorsortiert, die Person wählt selbst; keine automatische Zuordnung | Vorschläge durch den Agenten zum Bestätigen; ganz ohne Vorsortierung |
| E-49 | Umfang von „alles selbst“ im MVP | **Entschieden (12.11.2026):** Betrifft Gyms, Geräte und die Zuordnung von Übungen zu Geräten. Die Übungsbibliothek startet mit einer soliden Grundlage und wird von Hand und durch den Agenten per Websuche erweitert. | — |
| E-50 | Start von Ausbaustufe 2 | Nach dem MVP, sobald Herstellerquellen rechtlich und technisch geklärt sind (E-17) | Herstellerdaten dauerhaft weglassen |
| E-51 | Umfang des Grundbestands an Übungen | **Entschieden (13.11.2026):** So viele Übungen wie möglich, ohne Obergrenze. Erstellt mit 1.520 Übungen (`daten/uebungen-grundbestand.json`); wird erweitert, sobald weitere frei nutzbare Quellen vorliegen. | — |
| E-52 | Sichtbarkeit ergänzter Übungen | Von Mitgliedern vorgeschlagene und vom Agenten recherchierte Übungen sind sofort für alle nutzbar, gekennzeichnet als „ungeprüft“, bis ein Administrator sie prüft | Für alle erst nach Freigabe sichtbar; ohne Prüfung |
| E-53 | Websuche des Agenten | Websuch-Werkzeug des LLM-Anbieters oder eigene Suchschnittstelle; mindestens zwei übereinstimmende Quellen, Bestätigung durch den Sportler vor dem Speichern | Nur Quellen aus einer festen Liste vertrauenswürdiger Seiten; Speichern ohne Bestätigung |
| E-54 | Sprachbefehle ohne Verbindung | Offline und bei langsamer Antwort versteht die App feste Grundbefehle über eine kleine Regelmenge im Gerät, damit die Erfassung per Sprache offline möglich bleibt | Sprachbefehle nur online (offline nur Tippen) |
| E-55 | Nutzung der wger-Daten | Aus wger (CC-BY-SA) wurden nur Namen und Zuordnungen übernommen, keine Beschreibungstexte; Quelle und Lizenz sind je Eintrag vermerkt und werden in der App genannt | Auch die Beschreibungen übernehmen (dann Namensnennung und Weitergabe unter gleicher Lizenz für diese Texte); wger-Einträge ganz weglassen |
| E-56 | Deutsche Beschreibungen und Prüfung | 1.387 Übungen haben noch keine deutsche Beschreibung (787 davon eine englische, 600 gar keine). Der Agent übersetzt bzw. ergänzt sie vor dem Start, Administratoren prüfen nach Nutzungshäufigkeit | Start nur mit geprüften Übungen sichtbar, Rest über die Suche „alle anzeigen“ |
| E-57 | Qualität der Zuordnungen | Kategorie, Bewegungsmuster und Erfassungsart wurden für fremde Quellen regelbasiert aus Name und Muskelangaben abgeleitet und sind als ungeprüft markiert | Vollständige manuelle Prüfung vor dem Start |
