# ADR 0125: Alle Geräte eines Studios aus Fotos in einer Anfrage erfassen

- Status: angenommen
- Datum: 24.12.2026
- Aufgabe: Wunsch Maurer vom 24.12.2026 (nicht im Fahrplan #2)
- Anforderungen: FA-GYM-35 (neu) · FA-GYM-34 · TNFA-05
- Bezug: ADR 0070 (Anonymisierung) · ADR 0107 (Gym bestücken) · ADR 0109 (Geräte per Foto) · ADR 0123 (Gerätefoto im Chat)

## Kontext

Die Erkennung per Foto wertete höchstens fünf Fotos aus, jedes in einer eigenen Anfrage. Ein Gerät auf zwei Fotos erschien doppelt, ein ganzes Studio brauchte viele Durchgänge, Gewichte fehlten. Wunsch: alle Geräte eines Studios anhand von Bildern in einer Anfrage erfassen und dabei möglichst Gewichte und Abstufungen erkennen.

## Entscheidung

### Eine Anfrage, ein Modellaufruf

- `POST /api/ai/equipment-photos` nimmt 1 bis 20 Fotos als `multipart/form-data` (Teile `photo`, je höchstens 3 MB). Nur ein gemeinsamer Aufruf sieht, dass dasselbe Gerät auf mehreren Fotos steht. Die Teile bleiben im Speicher (`file-size-threshold` über der Größe eines Fotos), gespeichert wird nichts.
- Eigene Aufgabe `EQUIPMENT_SURVEY` über den Zweck `equipment_photo` (dieselbe Modellkonfiguration, Kosten unter „Geräteerkennung“). Nur sie darf bis zu 20 Bilder anmelden (`AiRun.MAX_SURVEY_IMAGES`), alle anderen weiter eines. Jedes Bild kodiert der Server neu wie in ADR 0109.
- Höchstens 60 Geräte, jedes einmal, mit den Nummern seiner Fotos (`photos`, das deutlichste zuerst) und der Anzahl gleicher Geräte nebeneinander (`count`). Keine Erklärung, damit die Antwort kurz bleibt. Bricht sie an der Ausgabegrenze (12.000 Tokens) ab, bleiben die vollständigen Geräte, und `incomplete` führt zu einem Hinweis.
- Ratenbegrenzung `equipment-survey`: 10 je Tag und Person. Zeitlimit für Antworten der Anbieter (`gymprint.ai.read-timeout`) 120 statt 60 Sekunden, weil eine lange Liste sonst abbrechen kann.

### Gewichte und Abstufung

- Je Gerät `weightMin`, `weightMax`, `weightStep` und die aufgedruckte Einheit, auch bei der Einzelerkennung. Das Modell soll nur ablesen, nie übliche Werte nennen. Der Server rechnet Pfund in kg um und verwirft Unplausibles (kleinstes über größtem, Abstufung über der Spanne, über 1.000 kg).
- Bilder haben jetzt 1.568 statt 1.024 px lange Kante, damit Zahlen am Steckgewicht lesbar bleiben.
- Werte eines neuen Geräts nur über `photoValues`: Abgelesene Angaben gehen vor, weil Gerätetypen im Katalog nur übliche Werte nennen (Latzug 5 bis 150 kg); was nicht lesbar war, kommt aus dem Datensatz. Dazu die erkannte Anzahl. Bei schon hinterlegten Geräten bleibt es bei „eines mehr“ (PR #3433), ihre Gewichte ändert das Foto nicht.

### Ablauf

- „Per Foto erkennen“ sammelt im Blatt „Gerät hinzufügen“ und in der Abhakliste erst Fotos aus Kamera und Galerie (einzeln entfernbar), „Fotos auswerten“ schickt sie gemeinsam. Ein einzelnes Foto geht über die Einzelerkennung. Fällt die Auswertung aus, bleiben die Fotos gesammelt; ein unlesbares Foto nennt die App mit Nummer.
- Übernommen wird wie bisher erst nach Bestätigung. Übung ersetzen und Chat bleiben bei einem Foto je Anfrage.

## Folgen

- Wie gut Dubletten und Gewichte erkannt werden, hängt vom Modell ab. Tests nutzen Aufzeichnungen; eine Prüfung mit echtem Schlüssel und echten Studiofotos steht aus. Reicht Haiku nicht, lässt sich für den Zweck `equipment_photo` ein stärkeres Modell einstellen.
- Größere Bilder kosten je Foto etwas mehr Tokens als bisher.
