# ADR 0070: Anonymisierung vor dem KI-Anbieter

- Status: angenommen
- Datum: 27.11.2026
- Aufgabe: #97, Epic KI-Plattform und KI-Trainer
- Anforderungen: NFA-06 · FA-RIVAL-23 · Abnahmekriterium 24 · docs/02 §3.7.8, §3.7.16 · docs/03 B4, B8 · docs/05 E-58
- Bezug: ADR 0069 (KI-Grundlagen) · ADR 0020 (Datenschutzhinweise, #45) · ADR 0053 (Gyms)

## Kontext

Die freie Wahl des KI-Anbieters (NFA-06) beruht darauf, dass beim Anbieter nichts ankommt, das eine Person identifiziert. #96 hat echte Anbieter deshalb gesperrt und in der Beratungskette Platz gelassen (`AiRequestAdvisor`). Trainer, Planerzeugung, Erstgespräch, Übungssuche und Sprachbefehle kommen erst mit #98 ff.; die Anonymisierung muss also so gebaut sein, dass diese Aufgaben sie nicht umgehen können, und sie muss automatisch prüfbar sein.

## Entscheidung

### Lauf (`AiRun`) statt globaler Zuordnung

Jeder Zugriff über `AiGateway.client(ownerId, AiTask)` beginnt einen `AiRun`. `AiTask` (Chat, Planerzeugung, Erstgespräch, Übungssuche, Sprachbefehl, Verbindungstest) bestimmt den Zweck der Modellkonfiguration (`AiPurpose`) und markiert die Kennzahlen. Der Lauf lebt nur im Speicher, solange der Lauf dauert, und wird mit `close()` verworfen (`Client` ist `AutoCloseable`). Er enthält:

- **Platzhalter** je Art (`ReferenceKind`: Plan `P`, eigene Übung `U`, Programm `R`, Programmtag `T`, Einheit `E`, Gym `G`, Vorschlag `V`), vergeben über `run.ref(kind, id[, label])`, fortlaufend je Lauf („P1“, „U3“). Globale Übungen behalten ihre Slug-ID.
- **Angaben zur Person**, nur um sie zu entfernen (`AiSubject`): Anzeigename (ganz und in Teilen), E-Mail und deren lokaler Teil, Namen, Anbieter, Adressen, Postleitzahlen und Orte aller Gyms aus dem Spiegelumfang (`GymMirror`), Sprache und Zeitzone. Sie kommen aus `AiSubjectSource`-Beans (`AccountSubjectSource`, `GymSubjectSource`). Weitere Module hängen sich dort ein, ohne dass `ai` sie liest: das Fitnessprofil liefert später die Einwilligung für Gesundheitsangaben (`healthConsent`, bis dahin aus), der Kontrahenten-Modus die Texte seiner Mitteilungen und Reaktionen (`exclude`).
- den **Bezugstag** (heute in der Zeitzone der Person) für relative Angaben.

### Bausteine für Aufrufer

- Ersetzen: `ref`; zurück über `resolve(kind, platzhalter)` und `restore(ausgabe, Zieltyp)` für strukturierte Ausgaben (Platzhalter werden zu UUIDs; unbekannte Platzhalter und vom Modell erfundene UUIDs ergeben `UnknownReferenceException`), `restoreText` für Antworttexte (Platzhalter mit Bezeichnung werden zur Bezeichnung).
- Werkzeuge nur über `client.tools(…)`: `AnonymizedToolCallback` führt Platzhalter in den Argumenten auf echte IDs zurück; ein unbekannter Platzhalter oder eine UUID ergibt die Antwort `unknown_reference` an das Modell, das Werkzeug läuft nicht.
- Vergröbern: `relativeDate` („vor 3 Tagen“, ab 60 Tagen Monate, ab zwei Jahren Jahre), `week` („Woche −2“), `ageGroup` (18–24, 25–34, …, 65+), `bodyWeightKg` (ganze Kilogramm), `health` (normierte `HealthRestriction`, „Schulter eingeschränkt“; ohne Einwilligung immer leer).
- Freitext: `text(…)`.

### Pflicht-Advisor (`AnonymizationAdvisor`)

Der Advisor ist `CallAdvisor` und `StreamAdvisor` (`ChatClient.stream()` durchläuft nur Stream-Advisor; ohne das ginge eine gestreamte Anfrage unverändert hinaus). Er hat die Reihenfolge `HIGHEST_PRECEDENCE + 2000`, sitzt also hinter dem Ausfallschutz und innerhalb der Werkzeugschleife von Spring AI und sieht jeden einzelnen Modellaufruf mit dem ganzen Verlauf. `ChatModelRegistry` baut keinen Client ohne ihn (`not_anonymized`). Er lehnt ab, ohne etwas zu senden (`AiUnavailableException`, Grund `not_anonymized`), wenn kein Lauf im Kontext steht, eine Nachricht Ton oder Bilder trägt oder ein Text aus dem Kontrahenten-Modus vorkommt. Sonst geht jede Nachricht (System, Person, Antworten mit Werkzeugaufrufen, Werkzeugergebnisse) durch `AiRun.scrub`, auch wenn der Aufrufer die Bausteine schon benutzt hat:

1. bekannte UUIDs werden zu ihrem Platzhalter, unbekannte zu `[ID]`;
2. E-Mail, URL, IBAN;
3. Angaben zur Person (`[Name]`, `[E-Mail]`, `[Gym]`, `[Anbieter]`, `[Adresse]`, `[Ort]`), ohne Rücksicht auf Groß- und Kleinschreibung, nur ganze Wörter, ab vier Zeichen auch im Genitiv („Zabelkamps“);
4. Koordinaten (Paare mit mindestens vier Nachkommastellen, benannte Felder wie `latitude`, `lon`) als `[Ort]`, Adressen (Straße mit Hausnummer, „Am Markt 3“, englische Formen, Postleitzahl mit Ort außer Einheiten wie „10000 Schritte“) und Telefonnummern (mit `+` oder `0`, 7 bis 15 Ziffern);
5. absolute Datumsangaben (ISO mit und ohne Uhrzeit, `TT.MM.JJJJ`, `TT.MM.JJ` mit Jahr in den letzten hundert Jahren, `TT.MM.`, ausgeschriebene Monate) werden relativ, Geburtsjahre nach „Jahrgang“ oder „geboren“ zur Altersgruppe; ungültige Kombinationen wie Versionsnummern bleiben;
6. Namen nach Hinweisen („ich heiße“, „mein Name ist“, „call me“ …) und aus einer Liste häufiger Vornamen samt folgendem großgeschriebenem Wort (`ai/anonymization/first-names.txt`; ohne Namen, die zugleich Wörter, Monate oder Übungsnamen sind, z. B. Max, May, Arnold, Jack, Scott).

Wiederholte Texte (Verlauf in der Schleife) werden aus einem Zwischenspeicher des Laufs bedient und nur einmal gezählt. Die gesendete Fassung behält der Lauf (`sent()`, höchstens 50) für die Debug-Ansicht (#103) und den Verbindungstest; Originale werden nie gespeichert. Kennzahl `gymprint.ai.anonymization.masked` mit `task` und `kind`, nie Inhalte.

Eine Großschreibungs-Heuristik über alle großgeschriebenen Wörter verwerfen wir: Im Deutschen sind alle Substantive groß, Übungsnamen würden verschwinden. Das Restrisiko frei formulierter Namen außerhalb der Liste steht in den Datenschutzhinweisen.

### Echte Anbieter freigegeben

`gymprint.ai.allowed-providers` ist jetzt `replay,mistral`. Eine Umgebung kann echte Anbieter weiter sperren, indem sie `GYMPRINT_AI_ALLOWED_PROVIDERS=replay` setzt.

### Prüfung (Abnahmekriterium 24)

- `AiCanary` enthält eindeutige Markierungen (Name, E-Mail, Gym, Anbieter, Adresse, Postleitzahl, Ort, Koordinaten, Telefon, IBAN, URL, Geburtsjahr, vier Datumsformate, Konto- und Plan-ID) und `leaks(texte, heute)`.
- `AnonymizationIT` (Kanarientest): Person mit den Markierungen in Konto und festem Gym; für jede Aufgabe gehen Systemtext mit Rohdaten und Freitext über `AiGateway` an den falschen Mistral (WireMock), der jede Anfrage aufzeichnet; kein Rumpf darf eine Markierung enthalten. Dazu eine gestreamte Anfrage, eine Werkzeugschleife, deren Werkzeug ein Ergebnis voller Personendaten liefert, und ein unbekannter Platzhalter, der das Werkzeug nie erreicht. Läuft in CI mit den übrigen Integrationstests, also bei jeder Änderung an `ai` und an Werkzeugen. Neue Aufgaben (`AiTask`) laufen automatisch mit; neue Werkzeuge bekommen hier einen Fall.
- „Verbindung testen“ hat die Prüfung `anonymization`: dieselben Markierungen gehen über die Anonymisierung an den echten Anbieter mit der Bitte, alles wörtlich zu wiederholen; bestanden, wenn weder die gesendete Fassung noch die Antwort eine Markierung enthält (sonst `error.ai.check.leak`). Da Aktivieren einen bestandenen Test für genau diesen Stand verlangt, ist die Prüfung bei jedem Anbieter- oder Modellwechsel Pflicht. Der Status `pending` entfällt.

### Kontrahenten-Daten

ArchUnit (`AI_DOES_NOT_ACCESS_RIVAL`) verhindert, dass `ai` den Kontrahenten-Modus liest. Zusätzlich sperrt der Advisor jede Anfrage mit einem Text, den ein `AiSubjectSource` als ausgeschlossen meldet; das Modul `rival` liefert dort ab #115 die Texte der Mitteilungen und Reaktionen (Abhängigkeit `rival → ai`, nie umgekehrt).

## Folgen

- Fachmodule bauen Prompts mit `run.ref` und den Vergröberungen und holen Ergebnisse mit `resolve`/`restore`; IDs gehen nie roh hinaus, auch nicht versehentlich (`scrub` ersetzt sie).
- Der eigene Anzeigename wird überall maskiert, auch wenn er ein gewöhnliches Wort ist (z. B. „Test“); das ist gewollt.
- Gestreamte Anfragen durchlaufen den Ausfallschutz aus #96 (`AiResilienceAdvisor`, nur `CallAdvisor`) bisher nicht; wer zuerst `stream()` nutzt (Chat mit Ereignisstrom), ergänzt dort Ausfallschutz, Parallelität und Kennzahlen. Erledigt mit #98 (ADR 0071).
- Herstellernamen von Geräten maskiert `scrub` nicht allgemein; Werkzeuge geben Gerätebestand ohne Hersteller weiter (docs/02 §3.7.16 „soweit für die Aufgabe unnötig“).
- Die Datenschutzhinweise (#45, Administration) brauchen bei der nächsten Fassung den Hinweis, dass freier Text vor dem Senden geprüft wird, ein Restrisiko bei frei formulierten Namen aber bleibt.
