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
| E-07 | Zielgruppe | **Entschieden (12.11.2026, angepasst 14.11.2026):** Einzelpersonen; Mitglieder sehen sich gegenseitig nicht. Einzige Ausnahme ist der Kontrahenten-Modus (E-58). | Später Trainer-Kunden-Beziehungen |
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
| E-19 | Sichtbarkeit von Beiträgen | **Entschieden (12.11.2026):** Anonym („von einem Mitglied“). Gilt für Gym-Beiträge auch gegenüber Kontrahenten (siehe E-59). | — |
| E-20 | Scannen von Geräte-Codes | **Entschieden (12.11.2026):** Entfällt. Geräte werden über Suche bzw. Artikelnummer gefunden. | — |
| E-21 | Umkreis der Gym-Erkennung | **Entschieden (12.11.2026):** Wie Annahme: 150 m, abhängig von der Ortungsgenauigkeit. | — |
| E-22 | Ortsermittlung ohne Server | **Entschieden (12.11.2026):** Wie Annahme: Abgleich zuerst lokal mit gespiegelten Gyms, Serverabfrage mit gerundeten Koordinaten nur als Rückfall. | — |
| E-23 | Geokodierung beim Anlegen | **Entschieden (12.11.2026):** Photon (Open Source, OpenStreetMap-Daten), selbst betrieben als Container auf dem Server in Deutschland; Adressvorschläge und Rückwärtssuche, keine Daten an Dritte, Quellenangabe „© OpenStreetMap-Mitwirkende“. | — |
| E-24 | Programm ohne festes Gym | **Entschieden (12.11.2026):** Wie Annahme: Agent nutzt allgemein verbreitete Geräte und weist auf fehlende Prüfung hin. | — |
| E-25 | Spracherkennung | **Entschieden (12.11.2026):** Kleines Whisper-Modell auf dem Gerät (im Browser), für Chat, Erstgespräch und Sprachbefehle; kein Spracherkennungsdienst auf dem Server. | — |
| E-26 | Sprachausgabe der Antworten | **Entschieden (14.11.2026):** Wie Annahme: Kann-Funktion über die Sprachausgabe des Browsers | — |
| E-27 | Umfang des Erstgesprächs | **Entschieden (13.11.2026):** Wie Annahme: Pflicht: Ziel, Erfahrung, Tage, Dauer; höchstens etwa zehn Rückfragen. | — |
| E-28 | Zitate zu Angaben | **Entschieden (13.11.2026):** Wie Annahme: Zitat der Aussage wird gespeichert und ist für den Sportler sichtbar. | — |
| E-29 | Spracherkennung offline im Training | **Entschieden (12.11.2026):** Durch E-25 gelöst: Das Whisper-Modell auf dem Gerät arbeitet auch offline. Offen bleibt nur die Modellgröße (E-46). | — |
| E-30 | Auslösung der Sprachbefehle | **Entschieden (13.11.2026):** Im aktiven Training hört die App bei geöffneter App von selbst zu (pausierbar); überall sonst gilt die Sprechtaste. Kein Aktivierungswort, kein Zuhören im Hintergrund. | — |
| E-31 | Auswertung der Befehle | **Entschieden (13.11.2026):** Auswertung der Befehle durch das Sprachmodell (schnelles Modell, strukturierte Ausgabe, anonymisiert). Gespräche werden vorher auf dem Gerät aussortiert. Für den Offline-Betrieb bleibt eine kleine Menge fester Grundbefehle als Rückfall (siehe E-54). | — |
| E-32 | Erfassung aus der Benachrichtigung | **Entschieden (13.11.2026):** Wie Annahme: Soll-Funktion, wo die Plattform Aktionen in Benachrichtigungen erlaubt. | — |
| E-33 | Umfang der Erfassungsarten in Version 1 | **Entschieden (13.11.2026):** Voller Umfang aller Erfassungsarten ist Pflicht und Kernfunktion der ersten Fassung, einschließlich Unterstützung, Gewicht und Strecke, Supersatz/Zirkel, AMRAP und EMOM. | — |
| E-34 | Geltungsbereich der Übungseinstellungen | **Entschieden (13.11.2026):** Wie Annahme: Je Person und Übung für alle Pläne; Geräteeinstellungen zusätzlich je Gym. | — |
| E-35 | Übernahme geänderter Zielwerte in den Plan | **Entschieden (14.11.2026):** Wie Annahme: Einmalige Rückfrage beim Abschluss des Trainings | — |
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
| E-46 | Größe des Whisper-Modells | **Entschieden (14.11.2026):** Wie Annahme: Kleinste Größe, die im Studiolärm Zahlen und Befehle zuverlässig erkennt (Kandidaten „tiny“ und „base“, quantisiert); Auswahl im ersten Frontend-Spike | — |
| E-47 | Homegym teilen | **Entschieden (14.11.2026):** Wie Annahme: Teilen per Link als Mitnutzung desselben Homegyms (immer aktueller Bestand); Eigentümer entscheidet, ob Mitnutzende mitpflegen dürfen (Standard: nur ansehen); keine Namen sichtbar | — |
| E-48 | Hilfe bei der Übungszuordnung im MVP | **Entschieden (14.11.2026):** Wie Annahme: Bibliothek wird nach der Art des Geräts vorsortiert, die Person wählt selbst; keine automatische Zuordnung | — |
| E-49 | Umfang von „alles selbst“ im MVP | **Entschieden (12.11.2026):** Betrifft Gyms, Geräte und die Zuordnung von Übungen zu Geräten. Die Übungsbibliothek startet mit einer soliden Grundlage und wird von Hand und durch den Agenten per Websuche erweitert. | — |
| E-50 | Start von Ausbaustufe 2 | **Entschieden (14.11.2026):** Wie Annahme: Nach dem MVP, sobald Herstellerquellen rechtlich und technisch geklärt sind (E-17) | — |
| E-51 | Umfang des Grundbestands an Übungen | **Entschieden (13.11.2026):** So viele Übungen wie möglich, ohne Obergrenze. Erstellt mit 1.520 Übungen (`daten/uebungen-grundbestand.json`); wird erweitert, sobald weitere frei nutzbare Quellen vorliegen. | — |
| E-52 | Sichtbarkeit ergänzter Übungen | **Entschieden (14.11.2026):** Wie Annahme: Von Mitgliedern vorgeschlagene und vom Agenten recherchierte Übungen sind sofort für alle nutzbar, gekennzeichnet als „ungeprüft“, bis ein Administrator sie prüft | — |
| E-53 | Websuche des Agenten | **Entschieden (14.11.2026):** Wie Annahme: Websuch-Werkzeug des LLM-Anbieters oder eigene Suchschnittstelle; mindestens zwei übereinstimmende Quellen, Bestätigung durch den Sportler vor dem Speichern | — |
| E-54 | Sprachbefehle ohne Verbindung | **Entschieden (14.11.2026):** Wie Annahme: Offline und bei langsamer Antwort versteht die App feste Grundbefehle über eine kleine Regelmenge im Gerät, damit die Erfassung per Sprache offline möglich bleibt | — |
| E-55 | Nutzung der wger-Daten | **Entschieden (14.11.2026):** Wie Annahme: Aus wger (CC-BY-SA) wurden nur Namen und Zuordnungen übernommen, keine Beschreibungstexte; Quelle und Lizenz sind je Eintrag vermerkt und werden in der App genannt | — |
| E-56 | Deutsche Beschreibungen und Prüfung | **Entschieden (14.11.2026):** Wie Annahme: 1.387 Übungen haben noch keine deutsche Beschreibung (787 davon eine englische, 600 gar keine). Der Agent übersetzt bzw. ergänzt sie vor dem Start, Administratoren prüfen nach Nutzungshäufigkeit | — |
| E-57 | Qualität der Zuordnungen | **Entschieden (14.11.2026):** Wie Annahme: Kategorie, Bewegungsmuster und Erfassungsart wurden für fremde Quellen regelbasiert aus Name und Muskelangaben abgeleitet und sind als ungeprüft markiert | — |
| E-58 | Kontrahenten-Modus und E-07 („Mitglieder sehen sich nicht“) | **Entschieden (14.11.2026):** Wie Annahme. Der Modus ist die einzige, bewusste Ausnahme von E-07: Sichtbar wird nur, was die eigene Einwilligung nennt (Name, Trainingsstart, Bestleistungen, Reaktionen), nur für persönlich verbundene Kontrahenten und nur bei eingeschaltetem Modus. Für alle anderen gilt E-07 unverändert. | — |
| E-59 | Name im Kontrahenten-Modus | **Entschieden (14.11.2026):** Man tritt mit dem echten Namen auf, weil man sich kennt und niemand einseitig in den Modus gebracht werden kann. Gym-Beiträge bleiben anonym (E-19). | — |
| E-60 | Geschlecht für Reaktionstexte | **Entschieden (14.11.2026):** Das Geschlecht ist durch die persönliche Begegnung ohnehin bekannt. Es wird die Angabe aus dem Fitnessprofil verwendet; die Einwilligung in den Modus deckt das ab, eine eigene Zustimmung entfällt. Ohne Angabe neutral. Der Wert selbst wird nie übertragen, nur die passende Textfassung. | — |
| E-61 | Ein Training von der Mitteilung ausnehmen | **Entschieden (14.11.2026):** Wie Annahme: Nicht möglich; jeder Start wird mitgeteilt, weil das der Kern des Modus ist. Wer nicht teilen möchte, pausiert den Modus. | — |
| E-62 | Wert bei Bestleistungen | **Entschieden (14.11.2026):** Wie Annahme: Standardmäßig mitgeteilt, in den Einstellungen abschaltbar (dann nur Übung und „neue Bestleistung“) | — |
| E-63 | Push und Plattformgrenzen | **Entschieden (14.11.2026):** Wie Annahme: Web Push über die vorhandene Infrastruktur. Reaktionen direkt aus der Benachrichtigung, wo die Plattform Aktionen erlaubt, sonst über das Reaktionsblatt. Auf dem iPhone kommen Mitteilungen nur an, wenn Gymprint zum Home-Bildschirm hinzugefügt ist; die App weist darauf hin. Ohne erlaubte Benachrichtigungen steht alles im Verlauf. | — |
| E-64 | Kontrahenten ohne Verbindung (offline) | **Entschieden (14.11.2026):** Wie Annahme: Verbinden nur online. Offline gestartete Trainings werden nachgemeldet: Push nur bis 15 Minuten nach dem Start, sonst nur im Verlauf. Bestleistungen bis 24 Stunden per Push. Reaktionen offline wählbar und nachgesendet. | — |
| E-65 | Einwilligung für geteilte Trainingsdaten | **Entschieden (14.11.2026):** Wie Annahme. Die Einwilligung muss erteilt sein, bevor beim Hinzufügen eines Kontrahenten der QR-Code oder der Scanner erscheint. Eigene, versionierte Einwilligung, getrennt von den Datenschutzhinweisen; sie nennt abschließend, was geteilt wird und was nie. Widerruf schaltet den Modus aus. | — |
| E-66 | Höchstzahl Kontrahenten | **Entschieden (14.11.2026):** Höchstens 100 Kontrahenten je Person, durch Administratoren änderbar. | — |
| E-67 | Reaktionen | **Entschieden (14.11.2026):** Wie Annahme: Nur vorgefertigte Reaktionen aus einer von Administratoren gepflegten Liste, je Anlass etwa 6 bis 8, je in Deutsch und Englisch mit drei Fassungen; keine Reaktion auf Reaktionen | — |
| E-68 | QR-Code | **Entschieden (14.11.2026):** Wie Annahme: QR-Code wechselt alle 10 Sekunden und ist einmal verwendbar, Zahlencode gilt 60 Sekunden, beide bestätigen, Anzeige nur im Vordergrund | — |
| E-69 | Aufbewahrung des Verlaufs | **Entschieden (14.11.2026):** Wie Annahme: 90 Tage, danach automatisch gelöscht | — |
| E-70 | Screenshot-Sperre des QR-Codes | **Entschieden (14.11.2026):** Reine PWA. Ein Screenshot ist möglich, aber wertlos: Der QR-Code wechselt alle 10 Sekunden, gilt nur einmal und wird nur im Vordergrund angezeigt; die zeigende Person bestätigt den Namen ihres Gegenübers. Eine native Hülle ist nicht vorgesehen. | — |
