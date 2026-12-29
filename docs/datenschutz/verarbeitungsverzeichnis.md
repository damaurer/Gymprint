# Verzeichnis der Verarbeitungstätigkeiten (Art. 30 Abs. 1 DSGVO)

Entwurf #129, Stand 03.12.2026. Keine Rechtsberatung; der Betreiber prüft und ergänzt die Angaben in eckigen Klammern.

## Allgemeine Angaben

| Angabe | Inhalt |
|---|---|
| Verantwortlicher | [Name, Anschrift, E-Mail des Betreibers] |
| Vertreter / Datenschutzbeauftragter | [entfällt / Name, Kontakt] |
| System | Gymprint, Trainings-App (PWA) für einen geschlossenen Kreis eingeladener Mitglieder |
| Betroffene | Mitglieder (eingeladene Sportler), Administratoren |
| Ort der Verarbeitung | Server in Deutschland (Hosting mit Auftragsverarbeitung), zweiter Sicherungsstandort in Deutschland; Gerät der Person (lokaler Speicher des Browsers) |
| Allgemeine TOM | siehe Abschnitt „Technische und organisatorische Maßnahmen“ |

## Verarbeitungstätigkeiten

Fristen nach docs/03 B8; „Konto“ heißt: bis zur Kontolöschung, danach sofort gelöscht, aus Sicherungen nach 30 Tagen.

### V1 Konto, Anmeldung und Sitzung

- **Zweck:** Zugang für eingeladene Mitglieder, Einladung, Passwort zurücksetzen, Zwei-Faktor-Anmeldung für Administratoren.
- **Rechtsgrundlage:** Art. 6 Abs. 1 lit. b DSGVO.
- **Daten:** Name, E-Mail-Adresse, Passwort-Hash und zweiter Faktor (Keycloak), Rollen, Sitzung (Spring Session, Tabelle `http_session`, Cookie bis 30 Tage), Einwilligung in die Datenschutzhinweise mit Fassung und Zeitpunkt, Einladungen.
- **Empfänger:** Keycloak (eigener Betrieb [bzw. zentraler Keycloak des Betreibers]), Mailserver für Einladungen [Anbieter, AV-Vertrag].
- **Fristen:** Konto; Einladungen 90 Tage nach Abschluss oder Ablauf; Sitzungen mit Ablauf.

### V2 Training, Pläne und Programm

- **Zweck:** Planung, Erfassung und Auswertung des Trainings.
- **Rechtsgrundlage:** Art. 6 Abs. 1 lit. b DSGVO.
- **Daten:** Pläne, Programmversionen, Wochenplan, Einheiten mit Sätzen, Bestleistungen, Wochenstatistik, Übungs- und Geräteeinstellungen, eigene Übungen, Einstellungen.
- **Empfänger:** keine (KI nur nach V5).
- **Fristen:** Konto; Änderungsfolge der Synchronisation 90 Tage, Idempotenzschlüssel 30 Tage.

### V3 Fitnessprofil und Gesundheitsangaben

- **Zweck:** passende Pläne und Vorschläge; Verlauf der Körperdaten.
- **Rechtsgrundlage:** Profil Art. 6 Abs. 1 lit. b; Körperdaten und Einschränkungen Art. 9 Abs. 2 lit. a DSGVO (ausdrückliche, versionierte Einwilligung, nur online erteilbar, Widerruf auch offline).
- **Daten:** Ziele, Erfahrung, Trainingstage, Vorlieben, Notizen, Geschlecht (nur für die Form von Texten); mit Einwilligung Körperdaten und Einschränkungen.
- **Empfänger:** KI-Anbieter nur anonymisiert und nur mit Einwilligung (V5). Keine Admin-Schnittstelle, kein Kontrahenten-Modus.
- **Fristen:** Konto; Widerruf mit Löschen löscht sofort, Momentaufnahmen früherer Vorschläge werden geschwärzt.

### V4 Ernährung

- **Zweck:** Ernährungstagebuch und Statistik.
- **Rechtsgrundlage:** Art. 6 Abs. 1 lit. b DSGVO.
- **Daten:** Tage, Einträge, Wasser, Ziele.
- **Empfänger:** keine; beim Essen per Foto KI-Anbieter (Foto ohne Metadaten, V5) sowie USDA FoodData Central (USA) und Open Food Facts (Frankreich) nur mit dem Namen des Lebensmittels, vom Server gesendet, ohne Bezug zur Person (ADR 0128).
- **Fristen:** Konto.

### V5 KI-Trainer (Chat, Erstgespräch, Vorschläge, Sprachbefehle, Übungsbeschreibungen, Geräteerkennung und Essen per Foto)

- **Zweck:** Beratung, Plan- und Programmvorschläge, Auswertung von Sprachbefehlen, Websuche nach Übungen, Erkennung von Geräten auf Fotos.
- **Rechtsgrundlage:** Art. 6 Abs. 1 lit. b DSGVO (Funktion abschaltbar über „KI-Trainer verwenden“); Gesundheitsangaben Art. 9 Abs. 2 lit. a.
- **Daten:** Konversationen und Nachrichten, Agentenläufe mit Werkzeugaufrufen, Tagesverbrauch, Vorschläge; an den Anbieter nur anonymisiert (Platzhalter statt IDs, vergröberte Daten, Maskierung freier Texte, docs/02 §3.7.16); Fotos von Geräten nur neu kodiert ohne Metadaten, nur für die Dauer der Anfrage im Speicher, nie gespeichert (ADR 0109).
- **Empfänger:** KI-Anbieter [Anthropic PBC, USA] (anonymisierte Daten; Commercial Terms mit DPA [ja/nein], Drittlandübermittlung [Grundlage], ADR 0108); Suchmaschine [Anbieter] nur mit dem Übungsnamen.
- **Drittland:** nein (bei Anbieterwechsel neu prüfen, neue Fassung der Hinweise).
- **Fristen:** Agentenläufe und Tagesverbrauch 90 Tage; Konversation bis zum Löschen im Chat-Verlauf oder Konto; offene Übungsvorschläge bis Ablauf.

### V5a Umlage der KI-Kosten über Stripe (#255, ADR 0112)

- **Zweck:** monatlicher Einzug der KI-Kosten (Kostenumlage ohne Gewinn), Sperre des KI-Trainers bei fehlendem Zahlungsmittel oder offener Rechnung.
- **Rechtsgrundlage:** Art. 6 Abs. 1 lit. b DSGVO (bestätigte Vereinbarung zur Kostenumlage, Fassung `gymprint.billing.terms-version`).
- **Daten:** Stripe-Kundennummer, Abo, Zahlungsstand, letzter Einzug und offener Betrag, Verbrauch je Tag in Euro mit EZB-Kurs, Rechnungen mit KI-Kosten und Gebühr, Art des Zahlungsmittels; Zeiträume ohne Weitergabe. Keine Zahlungsmitteldaten (erfasst nur Stripe), keine Inhalte oder Zwecke der KI-Nutzung.
- **Empfänger:** Stripe [Stripe Payments Europe, Ltd., Irland] mit E-Mail-Adresse, Kundennummer, Beträgen; Administration mit Name, E-Mail und Zahlungsstand.
- **Drittland:** möglich über Stripe Inc. (USA); [Grundlage prüfen, z. B. EU-US Data Privacy Framework].
- **Fristen:** Meldungen und Rechnungen 25 Monate, Webhook-Ereignisse 30 Tage; bei Kontolöschung sofort (Schlussabrechnung ohne Personenbezug), bei Stripe nach den gesetzlichen Fristen.

### V6 Gyms, Geräte und Homegyms

- **Zweck:** gemeinsame Gym-Datenbank, Ausführbarkeit von Übungen, aktuelles Gym, Missbrauchsabwehr.
- **Rechtsgrundlage:** Art. 6 Abs. 1 lit. b; für den internen Urheber einer Änderung Art. 6 Abs. 1 lit. f (Missbrauchsabwehr).
- **Daten:** Gyms, Geräte, Änderungsverlauf mit internem Urheber, Meldungen, Bestätigungen, Favoriten, festes Gym; Homegym mit Eigentümer, Teilen-Links (nur SHA-256), Mitgliedschaften. Standort für Suche und Gym-Bestimmung nur einmalig, gerundet auf drei Nachkommastellen, nicht gespeichert; beim Anlegen eines Gyms auf ausdrücklichen Wunsch als Lage des Gyms (vier Nachkommastellen, etwa 10 m); anonyme Zähler der Gym-Bestimmung. Kein Geokodierungs- oder Kartendienst.
- **Empfänger:** andere Mitglieder (ohne Person), Administration (Personen nur als Pseudonym).
- **Fristen:** Beiträge bleiben bei Kontolöschung ohne Urheber; Homegym mit dem Konto (weich gelöscht, dann entfernt).

### V7 Kontrahenten-Modus

- **Zweck, Rechtsgrundlage, Daten, Empfänger, Fristen, Widerruf, Kontolöschung, Auskunft:** wie in docs/03 B8 „Kontrahenten-Modus, Grundlage für Datenschutzhinweise und Verarbeitungsverzeichnis“ (Einwilligung Art. 6 Abs. 1 lit. a, Fassung `gymprint.rival.consent-version`).
- **Kurz:** Anzeigename, Zustand, Trainingsstarts, Bestleistungen, Reaktionen, Einstellungen, Verbindungen, Blockierungen, Meldungen; Empfänger nur bestätigte Kontrahenten und Push-Dienste; Mitteilungen 90 Tage, Zustellprotokolle 7 Tage, Reaktionszeitpunkte 1 Tag, Kopplungsdaten nach Ablauf.
- **Prüfung:** Matrix `src/test/resources/rival-access-matrix.csv` (`RivalAccessMatrixIT`).

### V8 Benachrichtigungen und Erinnerungen

- **Zweck:** Erinnerungen, Antworten des Trainers, Vorschläge, Kontrahenten.
- **Rechtsgrundlage:** Art. 6 Abs. 1 lit. a (Erlaubnis im Browser), Schalter je Anlass.
- **Daten:** Push-Endpoint und Schlüssel je Gerät, Erinnerungszeiten, Ruhezeiten, Versandnachweise.
- **Empfänger:** Push-Dienste der Browserhersteller (Google FCM, Apple, Mozilla, Microsoft); Inhalte Ende-zu-Ende verschlüsselt (RFC 8291).
- **Drittland:** möglich (USA); [Grundlage prüfen, z. B. Angemessenheitsbeschluss EU-US Data Privacy Framework].
- **Fristen:** Abonnement bis Abmelden oder Ablehnung durch den Dienst; Versandnachweise 30 Tage.

### V9 Datenauskunft, Import und Kontolöschung

- **Zweck:** Rechte nach Art. 15, 17, 20 DSGVO; Umzug von LOCALlift.
- **Rechtsgrundlage:** Art. 6 Abs. 1 lit. c DSGVO.
- **Daten:** alle Daten der Person (Export gestreamt, Import mit Vorschau).
- **Empfänger:** nur die Person.
- **Fristen:** Export nicht gespeichert; Löschung sofort, Keycloak mit Wiederholung.

### V10 Betrieb, Sicherheit, Überwachung und Sicherungen

- **Zweck:** Betrieb, Fehlersuche, Schutz vor Missbrauch, Wiederherstellung, Leistung.
- **Rechtsgrundlage:** Art. 6 Abs. 1 lit. f DSGVO.
- **Daten:** Zugriffsprotokolle mit gekürzter IP-Adresse (IPv4 /24, IPv6 /48), ohne Abfrageparameter und Referer; Anwendungsprotokolle ohne Inhalte; Metriken ohne Personen, IDs oder E-Mail-Adressen; Web Vitals nur als Histogramm je Bereich und Geräteklasse; Admin-Protokoll mit Verweisen und Zählungen; Sicherungen der Datenbank.
- **Empfänger:** Hosting-Anbieter (AV), zweiter Sicherungsstandort (AV), E-Mail für Alarme an den Betrieb.
- **Fristen:** Logs 14 Tage, Metriken 62 Tage, Sicherungen 30 Tage, Domänenereignisse 7 Tage.

## Technische und organisatorische Maßnahmen (Art. 32 DSGVO)

- **Vertraulichkeit:** TLS für alle Verbindungen; Anmeldung über OIDC mit Tokens nur auf dem Server; Eigentümerprinzip (fremde IDs 404, ArchUnit-Regeln); Administratoren ohne Sicht auf Fachdaten, mit TOTP; Container ohne root, schreibgeschützt, interne Netze, ausgehender Verkehr nur über eine Freigabeliste; Datenbankzugriff nur für benannte Betreiber, protokolliert.
- **Datenminimierung:** Anonymisierung vor dem KI-Anbieter mit Kanarientest; Standort gerundet und nicht gespeichert; Audio nur auf dem Gerät; Tokens und Codes nur als Prüfsumme; keine Inhalte in Logs (TNFA-05).
- **Integrität und Verfügbarkeit:** tägliche Sicherungen mit pgBackRest an zwei Standorten in Deutschland, wöchentliche Wiederherstellungsprobe, Überwachung mit Alarmen (docs/03 B6, B7).
- **Löschung:** gemeinsamer Löschlauf mit Metriken je Regel (docs/03 B8), Kontolöschung über alle Module.
- **Überprüfung:** Prüfmatrizen und Tests in CI, Lieferkettenhärtung, signierte Images (ADR 0002 bis 0004, 0096).

## Auftragsverarbeiter und Empfänger

| Empfänger | Leistung | Ort | Vertrag |
|---|---|---|---|
| [Hosting-Anbieter] | Server, Speicher | Deutschland | AV-Vertrag [Datum] |
| [Anbieter zweiter Sicherungsstandort] | Sicherungen | Deutschland | AV-Vertrag [Datum] |
| [Mailserver] | Einladungen, Passwort, Alarme | [Ort] | AV-Vertrag [Datum] |
| [Anthropic PBC] | Sprachmodell (Claude) | USA | [DPA der Commercial Terms, Grundlage der Drittlandübermittlung prüfen] |
| [Stripe Payments Europe, Ltd.] | Einzug der KI-Kosten (#255, ADR 0112): E-Mail, Kundennummer, Beträge; Zahlungsmitteldaten nur bei Stripe | Irland (Übermittlung in die USA möglich) | [Stripe Data Processing Agreement, Rolle prüfen] |
| [Mistral AI SAS] | Sprachmodell (Alternative, nur wenn konfiguriert) | EU | [AV-Vertrag vorsorglich / nicht nötig wegen Anonymisierung, prüfen] |
| [Suchmaschine] | Websuche nach Übungsnamen | [Ort] | keine personenbezogenen Daten |
| Google, Apple, Mozilla, Microsoft | Push-Dienste | EU/USA | Nutzungsbedingungen der Dienste |
