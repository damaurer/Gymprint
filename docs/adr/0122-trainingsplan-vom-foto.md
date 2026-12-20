# ADR 0122: Trainingsplan vom Foto im KI-Chat übernehmen

- Status: angenommen
- Datum: 20.12.2026
- Aufgabe: Wunsch Maurer vom 20.12.2026 (nicht im Fahrplan #2)
- Anforderungen: FA-AI-21 (neu) · FA-PLAN-09 · TNFA-05
- Bezug: ADR 0033 (Pläne) · ADR 0063 (Plan-Import) · ADR 0070 (Anonymisierung) · ADR 0073 (Planerzeugung) · ADR 0074 (Chat im Client) · ADR 0109 (Geräte per Foto) · ADR 0110 (Kosten je Person)

## Kontext

Viele bringen ihren Trainingsplan mit: als Ausdruck vom Trainer, als handschriftliche Liste oder als Bildschirmfoto einer anderen App. Bisher hieß das, jede Übung von Hand zu suchen und jeden Satz einzutragen. Im KI-Chat soll man ein Foto des Plans hochladen und ihn in die App übernehmen können. Die Anonymisierung ließ bisher nur Bilder der Geräteerkennung hinaus (ADR 0109).

## Entscheidung

### Eigener, schlanker Endpunkt statt Bild im Chatverlauf

- `POST /api/ai/plan-photo` mit dem Bild als Körper (`image/jpeg` oder `image/png`, höchstens 3 MB), wie `equipment-photo`: kein Agentenlauf, keine Werkzeuge, keine Konversation, kein Kontingent, eigene Ratenbegrenzung `plan-photo` (20 je Tag und Person). Das Bild wird nicht Teil des Chatverlaufs: Verlauf und Nachrichten schreibt nur der Server und speichert keine Medien, und ein Bild im Verlauf ginge bei jeder weiteren Nachricht erneut an den Anbieter.
- Neue Aufgabe `AiTask.PLAN_PHOTO` über den Zweck `chat` (Vorgabe Claude Opus 5.5), nicht über `equipment_photo` (Haiku): Tabellen, Abkürzungen und Handschrift liest das größere Modell deutlich verlässlicher, und ein Plan wird selten fotografiert. Die Kosten zählen als `plan` (`AiUsageKind.of`).
- `AiRun.image` erlaubt Bilder jetzt für `EQUIPMENT_PHOTO` und `PLAN_PHOTO` (`AiRun.IMAGE_TASKS`), sonst unverändert: höchstens ein Bild je Lauf, nur vom Server neu kodierte Bytes; der Kanarientest prüft beide Aufgaben.
- Das Bild bereinigen Client und Server wie in ADR 0109, aber mit 1.568 px langer Kante (`PLAN_PHOTO_MAX_EDGE`, `PlanPhotoService.MAX_EDGE`), damit kleine Schrift lesbar bleibt; größere Bilder verkleinert Claude ohnehin. Mit dem Bild geht nur die Sprache der Person hinaus; der Prompt verlangt, Namen von Personen, Gyms und Telefonnummern nie zu übernehmen, und die App bittet, sie abzudecken.

### Lesen, nichts raten

- `PlanPhotoPrompt`: strukturierte Ausgabe mit `observation` (Arbeitsnotiz, verworfen), `weightUnit` und je Trainingstag ein Plan (höchstens sieben) mit Name und Übungen in der Reihenfolge des Fotos. Je Übung der Text wie auf dem Foto, ein üblicher deutscher und englischer Name (Abkürzungen wie „LH“, „KH“ ausgeschrieben), die Sätze einzeln („3 × 10“ = drei Sätze, „12/10/8“ = drei verschiedene, Bereich „8–12“ = untere Zahl) und die Pause. Nicht Angegebenes bleibt leer.
- `parse` prüft: Werte außerhalb sinnvoller Grenzen werden leer, Pfund werden zu kg mit einer Nachkommastelle, Übungen ohne Namen und Pläne ohne Übung fallen weg, höchstens 50 Übungen und 30 Sätze wie `PLAN_LIMITS`.
- Die Bibliothek sieht das Modell nicht (1.520 Übungen). Der Server ordnet nach dem Lauf über die Namen zu: gleicher Name oder Aliasname einer eigenen Übung (`ExerciseService.existing`), dann einer Übung für alle über die ganze Bibliothek (`LibraryMatcher.byNames`), sonst die ähnlichste (Trigramme). Antwort je Übung `match` = `same`, `similar` oder `none`, die vorgeschlagene Übung und bis zu drei Alternativen.

### Vorschau und Übernahme im Client

- Im Chat (Seite und Desktop-Panel) gibt es neben dem Mikrofon die Schaltfläche „Trainingsplan vom Foto übernehmen“ und bei leerem Verlauf die Kachel „Plan vom Foto“; beide nur mit „KI-Trainer verwenden“, offline deaktiviert. Sie öffnen `PlanPhotoSheet` (nachgeladen): Hinweis, „Foto aufnehmen“ (Kamera erst nach Antippen) oder „Aus Galerie wählen“, während des Lesens das Foto mit `gp-scan`.
- Die Vorschau zeigt je Plan Name (änderbar), bei mehreren „Diesen Plan übernehmen“, und je Übung den Text vom Foto, die zugeordnete Übung, die Sätze und „Ändern“ (Übungsauswahl `ExercisePicker`, deren Texte das Sheet erst dann lädt) bzw. „Weglassen“. Nur ähnliche Treffer sind als „Bitte prüfen“ markiert; ohne Treffer steht „Keine passende Übung gefunden“. Übungen ohne Zuordnung werden nicht übernommen, die Vorschau sagt wie viele.
- „Übernehmen“ legt jeden markierten Plan über `PlanService.create` an (lokal und Warteschlange, Herkunft `imported`, keine Tags) und öffnet den Plan bzw. bei mehreren die Planliste. Regeln in `core/coach/plan-photo.ts`: Erfassungsart nach den Werten vom Foto (nur Zeiten = Halten oder Ausdauer, wenn die Übung das kennt), fehlende Pflichtwerte über `shapeSet`, Pause vom Foto für jeden Satz, ohne Sätze die Startsätze der Übung, einseitige Übungen mit Werten je Seite.
- Gespeichert wird vorher nichts; Bild und Antwort erscheinen in keinem Log (Kennzahl `gymprint.ai.plan_photo` nur mit Ausgang).

## Folgen

- Ein Plan vom Foto ist nach dem Prüfen in einem Schritt angelegt; Abweichungen korrigiert die Person in der Vorschau oder danach im Planeditor.
- Die Lesequalität hängt vom Foto ab; ohne echten Schlüssel prüfen die Tests nur Aufzeichnungen (`ai/replay/0116-plan-photo.json`, `PlanPhotoIT`). Ein Prüfsatz echter Planfotos fehlt noch.
- Gruppen (Supersätze, Zirkel) und Hinweise wie „langsam ablassen“ übernimmt die erste Fassung nicht; sie lassen sich danach im Planeditor setzen.
