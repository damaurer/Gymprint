# ADR 0123: Gerätefoto im KI-Chat erklären und zum aktiven Gym hinzufügen

- Status: angenommen
- Datum: 24.12.2026
- Aufgabe: Wunsch Maurer vom 24.12.2026 (nicht im Fahrplan #2)
- Anforderungen: FA-AI-22 (neu) · FA-GYM-31 · TNFA-05
- Bezug: ADR 0057 (Geräte im Client) · ADR 0059 (aktuelles Gym) · ADR 0062 (Homegyms) · ADR 0070 (Anonymisierung) · ADR 0074 (Chat im Client) · ADR 0109 (Geräte per Foto) · ADR 0122 (Plan vom Foto)

## Kontext

Wer im Studio vor einem unbekannten Gerät steht, fotografiert es und will wissen, was es ist und wie es geht. Bisher konnte der Chat nur Trainingspläne vom Foto lesen (ADR 0122); Gerätefotos gab es nur beim Gerät hinzufügen im Gym (ADR 0109), ohne Erklärung. Wunsch: Ein Gerätefoto im Chat wird erklärt, und der Chat fragt, ob das Gerät zum aktiven Gym hinzukommen soll. Ist es dort schon hinterlegt, zeigt er wie bei PR #3433 die Anzahl und fragt nach „eines mehr“.

## Entscheidung

### Erkennung wie ADR 0109, mit Erklärung

- Der Chat nutzt denselben Endpunkt `POST /api/ai/equipment-photo` (`EquipmentPhotoService`, Aufgabe `EQUIPMENT_PHOTO`, eigene Ratenbegrenzung, kein Kontingent, kein Agentenlauf). Kein neuer Weg für Bilder durch die Anonymisierung, das Bild wird weder gespeichert noch Teil des Chatverlaufs.
- `EquipmentPhotoPrompt` verlangt je Gerät zusätzlich `explanation`: zwei bis drei kurze Sätze in der Sprache der Person (was das Gerät ist, wie man es benutzt, welche Muskeln es vor allem trainiert), reiner Text, nichts über Personen. `parse` bereinigt sie wie die übrigen Texte (ohne Steuerzeichen, höchstens 500 Zeichen); fehlt sie, bleibt sie leer. Antwort je Gerät `explanation` neben `position`. Die Erklärung kommt aus demselben Aufruf, damit kein zweiter Modellaufruf nötig ist; sie beschreibt das Gerät im Foto, nicht jeden Kandidaten.

### Im Chat statt im Sheet

- Die Kamera-Schaltfläche im Eingabefeld heißt jetzt „Foto senden“ und öffnet ein Menü: „Gerät fotografieren“, „Gerätefoto aus der Galerie“ und „Trainingsplan vom Foto übernehmen“ (ADR 0122). Bei leerem Verlauf kommt die Kachel „Gerät erklären lassen“ dazu. Eine automatische Unterscheidung Plan oder Gerät gäbe es nur mit einem zusätzlichen Modellaufruf oder einer Weiche im Prompt, die bei Plänen an der Wand vor Geräten falsch läge.
- Ein Gerätefoto erscheint als eigene Karte im Chat (`gp-equipment-photo-answer`): das Foto als Nachricht der Person (nur Vorschau auf dem Gerät), darunter die Antwort im Stil des Trainers. Die Karten leben nur, solange der Chat offen ist, und stehen nicht im Verlauf des Servers (der schreibt Konversationen allein und speichert keine Medien).
- Je erkanntem Gerät: Symbol des Gerätetyps, Name, Sicherheit, ggf. das Herstellermodell, die Erklärung, die Übungen des Gerätetyps (vier Namen, Rest als Zahl) und bei mehreren Kandidaten „Oder ist es:“ zum Umschalten.

### Frage nach dem aktiven Gym

- Regel `photoGymOffer` (`core/gyms/equipment-photo.ts`): ohne aktives Gym (`CurrentGymService`) „Gym wählen“ (Gym-Auswahl), in einem Homegym nur zum Ansehen (`canMaintainGym`) keine Frage, sonst „Soll ich es zu … hinzufügen?“ bzw. mit `photoExisting` (PR #3433) „… schon hinterlegt (n Geräte). Soll eines dazukommen?“.
- Standard ist nichts hinzufügen; erst „Ja“ übernimmt über `EquipmentPhotoService.addToGym`: schon hinterlegt eines mehr am vorhandenen Gerät (`EquipmentStore.update`, Anzahl + 1, gilt als Bestätigung), sonst ein neues Gerät mit der erkannten Anzahl und den abgelesenen Gewichten, sonst denen des Datensatzes (ADR 0124) (`EquipmentStore.adopt`, lokal und Warteschlange). Den Datensatz wählt `EquipmentPhotoService.modelFor` wie beim Gerät hinzufügen (Herstellermodell bei eindeutigem Treffer, sonst Typmodell); das Blatt „Gerät hinzufügen“ nutzt dieselbe Methode.
- Danach zeigt die Karte „Zu … hinzugefügt, jetzt n im Gym“ mit Link zum Gerät; „Nein“ zeigt „Okay, ich habe nichts hinzugefügt.“ Den Bestand des aktiven Gyms holt die Karte vorher frisch (`EquipmentStore.refresh`), damit die Zahl stimmt.

## Folgen

- Gerätefotos im Chat kosten einen Aufruf des Zwecks `equipment_photo` mit etwas mehr Ausgabe (die Erklärung); das Tageslimit `equipment-photo` gilt auch im Chat.
- Nach einem Neuladen sind die Karten weg; wer die Erklärung später braucht, fotografiert erneut. Fragen zum Gerät stellt man danach als normale Nachricht.
- Die Erklärung ist so gut wie das Modell der Geräteerkennung (Vorgabe Haiku); ohne echten Schlüssel prüfen die Tests nur Aufzeichnungen (`ai/replay/0114-equipment-photo.json`).
