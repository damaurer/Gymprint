# Datenschutzhinweise für Gymprint

Fassung 1 (Entwurf #129, Stand 03.12.2026). Gilt ab Aktivierung in der Administration.

Gymprint ist eine Trainings-App für einen geschlossenen Kreis eingeladener Mitglieder. Diese Hinweise erklären, welche
Daten Gymprint verarbeitet, wozu, wie lange und welche Rechte du hast. Einige Funktionen nutzt du nur, wenn du gesondert
einwilligst: Gesundheitsangaben im Fitnessprofil und der Kontrahenten-Modus. Beides kannst du jederzeit widerrufen.

## 1 Verantwortlicher und Kontakt

[Name des Betreibers]
[Anschrift]
E-Mail: [Kontaktadresse für Datenschutz]

Einen Datenschutzbeauftragten gibt es [nicht, weil keine Pflicht besteht / Name und Kontakt].

## 2 Wo deine Daten liegen

Gymprint läuft auf einem Server in einem Rechenzentrum in Deutschland, mit dem ein Vertrag zur Auftragsverarbeitung
besteht. Datenbank, Sicherungen, Protokolle und Messwerte liegen dort; der zweite Sicherungsstandort liegt ebenfalls in
Deutschland. Gymprint nutzt keinen Karten- oder Adressdienst; Adressen von Gyms gibst du selbst ein.

Auf deinem Gerät speichert Gymprint deine Trainingsdaten, damit die App auch ohne Internet funktioniert (Speicher des
Browsers, je Person getrennt). Beim Abmelden kannst du sie löschen lassen.

## 3 Was Gymprint verarbeitet und wozu

| Bereich | Daten | Zweck | Rechtsgrundlage |
|---|---|---|---|
| Konto und Anmeldung | Name, E-Mail-Adresse, Anmeldedaten und zweiter Faktor (im Anmeldedienst Keycloak), Sitzung | Zugang zur App, Einladung, Passwort zurücksetzen | Vertrag (Art. 6 Abs. 1 lit. b DSGVO) |
| Training | Pläne, Programm, Einheiten mit Sätzen, Bestleistungen, Übungs- und Geräteeinstellungen, eigene Übungen | Trainingsplanung und -erfassung, Statistik | Vertrag |
| Fitnessprofil | Ziele, Erfahrung, Trainingstage, Vorlieben, Notizen; Geschlecht nur für die Form persönlicher Texte | Passende Pläne und Vorschläge | Vertrag |
| Gesundheitsangaben | Körperdaten (z. B. Gewicht, Maße) und Einschränkungen | Rücksicht in Plänen und Vorschlägen, Verlauf deiner Körperdaten | ausdrückliche Einwilligung (Art. 9 Abs. 2 lit. a DSGVO), siehe 5 |
| Ernährung | Mahlzeiten, Kalorien, Makronährstoffe, Wasser, Ziele | Ernährungstagebuch, Statistik | Vertrag |
| Gyms und Geräte | Gyms, Geräte, Gewichtsbereiche, Meldungen, Bestätigungen; dein Homegym; Teilen-Links | Gemeinsame Gym-Datenbank, Ausführbarkeit von Übungen | Vertrag; für Beiträge an alle zusätzlich berechtigtes Interesse an einer verlässlichen Datenbank (Art. 6 Abs. 1 lit. f DSGVO) |
| KI-Trainer | Chat, Erstgespräch, Planvorschläge, Sprachbefehle als Text | Beratung, Pläne und Vorschläge, Befehle im Training | Vertrag; nur wenn „KI-Trainer verwenden“ eingeschaltet ist |
| Kontrahenten-Modus | siehe 7 | gegenseitige Motivation | Einwilligung (Art. 6 Abs. 1 lit. a DSGVO) |
| Benachrichtigungen | Push-Abonnement deines Geräts, Erinnerungszeiten, Ruhezeiten | Erinnerungen, Antworten des Trainers, Vorschläge, Kontrahenten | Einwilligung über die Erlaubnis deines Browsers |
| Betrieb und Sicherheit | Zugriffsprotokolle mit gekürzter IP-Adresse, Fehlerprotokolle ohne Inhalte, Messwerte ohne Personenbezug | Betrieb, Fehlersuche, Schutz vor Missbrauch | berechtigtes Interesse (Art. 6 Abs. 1 lit. f DSGVO) |
| Ladezeiten | Messwerte zur Geschwindigkeit der App (Web Vitals) je Bereich und Geräteklasse, anonym zusammengefasst | Leistung der App sichern | berechtigtes Interesse |

Gymprint verwendet keine Werbung, keine Analyse- oder Tracking-Dienste und keine Cookies von Dritten. Es gibt nur ein
technisch notwendiges Sitzungs-Cookie (bis zu 30 Tage, nur für die Anmeldung), ein Cookie zum Schutz von
Formularen (CSRF) und drei Cookies, mit denen der Server die App schneller lädt (je ein Jahr, ohne Bezug zu deiner
Person): die Sprache und die Zeitzone deines Geräts sowie ein Merker, ob die Daten auf dem Gerät schon vollständig
sind.

## 4 KI-Trainer und Anonymisierung

Das Sprachmodell des KI-Trainers betreibt ein externer Anbieter: derzeit [Anthropic PBC, San Francisco, USA] mit dem Modell Claude. Die Verarbeitung kann außerhalb der EU stattfinden;
[Grundlage der Übermittlung in die USA, z. B. EU-US Data Privacy Framework oder Standardvertragsklauseln, und Speicherdauer
beim Anbieter vor dem Start prüfen und eintragen].
Bevor eine Anfrage den Server verlässt, entfernt Gymprint alles, was dich erkennbar macht: Name, E-Mail-Adresse und
Kennungen werden durch Platzhalter ersetzt, Daten vergröbert (z. B. Altersgruppe statt Geburtsdatum, relative statt
genaue Tage). Gesundheitsangaben gehen nur mit deiner Einwilligung und nur ohne Bezug zu dir an das Modell. Die
Anonymisierung wird vor jeder Freischaltung eines Anbieters und laufend geprüft.

**Restrisiko:** Was du selbst in den Chat schreibst, geht als Text an das Modell. Schreibe dort keine Namen, Adressen oder
andere Angaben, die dich erkennbar machen. Gymprint maskiert erkannte Kontaktdaten, Adressen, Telefonnummern und Namen und
macht Datumsangaben relativ, kann aber nicht jeden freien Text sicher erkennen.

Den KI-Trainer kannst du in den Einstellungen ausschalten („KI-Trainer verwenden“); dann gehen keine Daten an den Anbieter.
Inhalte von Chats und Antworten stehen nie in Protokollen. Agentenläufe werden nach 90 Tagen gelöscht, den Chatverlauf
löschst du selbst mit „Chat leeren“.

Lässt du ein Gerät per Foto erkennen, geht nur das Foto an den Anbieter: verkleinert, neu kodiert, ohne Ort,
Aufnahmezeit oder Kameradaten und ohne Angaben zu dir oder deinem Gym. Das Foto wird nicht gespeichert und nach der
Antwort verworfen. Fotografiere bitte nur das Gerät, keine anderen Personen.

Für Essen per Foto gilt dasselbe. Die Nährwerte sucht unser Server danach bei USDA FoodData Central (USA) und Open Food
Facts (Frankreich); dorthin geht nur der Name des Lebensmittels, nicht das Foto und nichts über dich.

Sucht der Trainer im Internet nach einer Übung, geht nur der Name der Übung an eine Suchmaschine [Anbieter der
Suchmaschine], nie Angaben zu dir.

Wechselt der Anbieter, gibt es eine neue Fassung dieser Hinweise, der du erneut zustimmst.

## 5 Gesundheitsangaben

Körperdaten und Einschränkungen speichert Gymprint nur mit deiner ausdrücklichen Einwilligung, die du online im
Fitnessprofil erteilst. Ohne Einwilligung bleiben diese Felder gesperrt, und das Erstgespräch schwärzt solche Stellen,
bevor das Modell sie sieht. Du kannst die Einwilligung jederzeit widerrufen, auch ohne Internet: wahlweise mit Löschen
der Angaben oder nur für künftige Verarbeitung. In gespeicherten früheren Planvorschlägen werden sie beim Widerruf
geschwärzt. Gesundheitsangaben sieht niemand außer dir, auch nicht die Administration, und sie gehen nie an Kontrahenten.

## 6 Standort, Mikrofon und Kamera

- **Standort:** Nur wenn du es erlaubst, bestimmt Gymprint einmal dein aktuelles Gym oder sucht Gyms in der Nähe. Die
  Koordinaten werden auf etwa 100 m gerundet, nur für diese Anfrage verwendet und weder gespeichert noch protokolliert.
  Legst du ein Gym an und tippst auf „Meinen Standort verwenden“, wird dein Standort (auf etwa 10 m gerundet) als Lage
  des Gyms gespeichert, damit andere es in der Nähe finden. Andere sehen nur die Lage des Gyms, nicht, wer es angelegt hat.
- **Mikrofon:** Spracherkennung läuft vollständig auf deinem Gerät (Sprachpaket, das du einmal lädst). Ton wird nie
  gespeichert und nie an den Server gesendet. Nur der erkannte Text eines Befehls kann an den KI-Trainer gehen, wenn der
  Trainer eingeschaltet ist; diktierter Text landet nur im Eingabefeld.
- **Kamera:** nur zum Scannen eines QR-Codes im Kontrahenten-Modus, das Bild verlässt dein Gerät nicht.

## 7 Kontrahenten-Modus

Der Modus ist freiwillig und braucht eine eigene Einwilligung (unabhängig von der für Gesundheitsangaben).

- **Was geteilt wird:** dein Anzeigename, ob der Modus an oder pausiert ist, dass du ein Training gestartet hast (mit
  Bezeichnung des Trainingstags und Zahl der Übungen), neue Bestleistungen mit Übung und Wert (den Wert nur, wenn du ihn
  teilst) und deine Reaktionen. **Nicht** geteilt werden E-Mail-Adresse, Gym, Standort, Körperdaten, Ernährung, Pläne,
  Dauer und Ende eines Trainings.
- **Mit wem:** nur mit Personen, mit denen du dich persönlich verbunden hast (QR-Code oder Zahlencode) und die bestätigt
  haben. Die Administration sieht keine Namen und keine Verläufe, nur Meldungen mit einer Nummer. Der KI-Trainer erhält
  keine Daten aus dem Modus.
- **Geschlecht:** Die Angabe aus deinem Fitnessprofil bestimmt nur die grammatische Form der Reaktionstexte, die du
  erhältst; sie wird nie als Wert weitergegeben.
- **Fristen:** Mitteilungen, Reaktionen und Zustellungen werden nach 90 Tagen gelöscht, Zustellprotokolle nach 7 Tagen,
  Kopplungscodes stündlich nach Ablauf (gültig 15 Sekunden bzw. 60 Sekunden für den Zahlencode).
- **Widerruf:** jederzeit unter Einstellungen → „Kontrahenten“. Er beendet alle Verbindungen und löscht deine
  Mitteilungen und Reaktionen auch bei deinen Kontrahenten; deine Blockierungen bleiben. Ausschalten oder Pausieren
  löscht nichts.
- **Meldungen:** Meldest du jemanden, sieht die Administration den Grund und deine Notiz, nicht deinen Namen. Meldungen
  bleiben für die Bearbeitung, nach einer Kontolöschung ohne die gelöschte Person.

## 8 Benachrichtigungen

Push-Benachrichtigungen bekommst du nur, wenn du sie in deinem Browser erlaubst. Sie laufen verschlüsselt über den
Push-Dienst deines Browserherstellers (z. B. Google, Apple, Mozilla, Microsoft); dabei können Daten in Länder außerhalb
der EU gelangen. Der Dienst sieht nur verschlüsselte Daten und die Adresse deines Geräts. Auf dem Sperrbildschirm sind
Benachrichtigungen lesbar; mit „Details verbergen“ zeigen sie keinen Inhalt. Abmelden entfernt das Abonnement deines
Geräts.

## 9 Gemeinsame Daten: Gyms und vorgeschlagene Übungen

Gyms, Geräte, Meldungen und Bestätigungen sind für alle Mitglieder sichtbar, aber nie mit deinem Namen. Intern wird
gespeichert, wer eine Änderung gemacht hat, um Missbrauch zu begegnen. Übungen, die du für alle vorschlägst, werden Teil
der Bibliothek. Bei einer Kontolöschung bleiben diese Beiträge ohne Bezug zu dir erhalten. Dein Homegym ist nur für dich
und die Personen sichtbar, mit denen du es teilst; es wird mit deinem Konto gelöscht.

## 10 Wie lange Daten gespeichert werden

| Daten | Frist |
|---|---|
| Kontodaten und Trainingsdaten | bis du dein Konto löschst |
| Agentenläufe des KI-Trainers, Tagesverbrauch | 90 Tage |
| Chatverlauf | bis du ihn leerst oder dein Konto löschst |
| Mitteilungen, Reaktionen und Zustellungen im Kontrahenten-Modus | 90 Tage, Zustellprotokolle 7 Tage |
| Versandnachweise von Erinnerungen | 30 Tage |
| Änderungsfolge der Synchronisation | 90 Tage |
| Protokolle (gekürzte IP-Adressen, keine Inhalte) | 14 Tage |
| Messwerte ohne Personenbezug | 62 Tage |
| Sicherungen | 30 Tage |

Löschst du dein Konto, löscht Gymprint deine Daten sofort und auch dein Konto im Anmeldedienst. Aus Sicherungen
verschwinden sie nach spätestens 30 Tagen; wird eine Sicherung zurückgespielt, löscht Gymprint gelöschte Konten erneut.

## 11 Empfänger

- Hosting-Anbieter des Servers in Deutschland [Name] (Auftragsverarbeitung)
- KI-Anbieter [Anthropic PBC, USA] nur mit anonymisierten Daten (siehe 4)
- Zahlungsdienst Stripe [Stripe Payments Europe, Ltd., Irland] für die Umlage der KI-Kosten, nur wenn du ein Zahlungsmittel hinterlegst: E-Mail-Adresse, Kundennummer und Beträge je Tag; Karten- oder Kontodaten gibst du direkt bei Stripe ein, Gymprint sieht sie nie. Für Zahlungen ist Stripe [eigener Verantwortlicher bzw. Auftragsverarbeiter, prüfen]; Rechtsgrundlage ist der Vertrag über die Kostenumlage (Art. 6 Abs. 1 lit. b DSGVO), Aufbewahrung der Abrechnungsdaten 25 Monate bzw. nach den gesetzlichen Fristen bei Stripe.
- Suchmaschine für Übungsnamen [Anbieter] ohne Angaben zu dir
- Push-Dienste der Browserhersteller (siehe 8)
- E-Mail-Versand für Einladung und Passwort [Anbieter des Mailservers] (Auftragsverarbeitung)
- Kontrahenten nur im Rahmen von 7

Die Administration von Gymprint sieht keine Fachdaten wie Trainings, Ernährung, Gesundheitsangaben oder Chats.

## 12 Deine Rechte

Du hast das Recht auf Auskunft (Art. 15 DSGVO), Berichtigung (Art. 16), Löschung (Art. 17), Einschränkung (Art. 18),
Datenübertragbarkeit (Art. 20) und Widerspruch gegen Verarbeitungen aus berechtigtem Interesse (Art. 21). Einwilligungen
kannst du jederzeit mit Wirkung für die Zukunft widerrufen (Art. 7 Abs. 3).

Vieles erledigst du selbst in den Einstellungen: „Daten exportieren“ liefert alle deine Daten als Datei, „Konto löschen“
löscht sie. Für alles andere schreibe an [Kontaktadresse].

Du kannst dich bei einer Datenschutzaufsichtsbehörde beschweren, z. B. bei [zuständige Behörde am Sitz des Betreibers].

## 13 Änderungen

Ändern sich Anbieter, Fristen oder die Art der Daten, gibt es eine neue Fassung dieser Hinweise. Gymprint zeigt sie dir
beim nächsten Öffnen, und du stimmst erneut zu.
