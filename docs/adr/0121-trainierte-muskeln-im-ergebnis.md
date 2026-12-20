# ADR 0121: Trainierte Muskeln als Körperkarte im Ergebnis

- Status: angenommen
- Datum: 20.12.2026
- Anforderungen: FA-RES-02 (Ergebnis nach dem Training)
- Bezug: ADR 0118 (Animationen, Modell Open Anatomy 3D), ADR 0050 (Muskelgruppen in der Statistik), Issue #138 (Körperkarte, optional)

## Kontext

Maurer hat am 20.12.2026 gewünscht, dass am Schluss eines Trainings der Körper mit allen trainierten Muskeln zu sehen
ist. Die Pipeline der Übungsanimationen (ADR 0118) rendert mit `tools/animation/render_maps.py` bereits eine
Körperkarte von vorn und hinten samt ID-Karte je Muskelgruppe aus demselben Modell wie die Clips. Die Muskelgruppen je
Übung stehen in der Bibliothek (`muscleGroups`, die erste ist die Hauptmuskelgruppe).

## Entscheidung

- **Bilder:** `render_maps.py` (unverändert, Kopf aus `koepfe.DEFAULT`) rendert vorn und hinten; `tools/koerperkarte/bauen.py`
  schneidet sie auf 280 × 960 zu und schreibt nach `frontend/public/body-map/` je Ansicht ein schattiertes Bild
  (`<ansicht>.webp`) und eine ID-Karte (`<ansicht>-ids.png`, Grauwert = Index + 1 in `BODY_MAP_GROUPS`, 0 = keine
  Fläche). Zusammen rund 60 KB; der Service Worker legt sie vorab ab, das Ergebnis funktioniert auch offline.
- **Regeln:** nur in `core/workout/trained-muscles.ts`: `trainedMuscles` zählt je Übung mit Arbeitssätzen die erste
  Muskelgruppe als Hauptmuskel, die übrigen als mitbeteiligt, je mit den Sätzen; eine Gruppe ist Hauptmuskel, sobald
  eine Übung sie so führt. `bodyMapHighlights` färbt bei „Ganzkörper“ alle Flächen mindestens als mitbeteiligt.
  `BODY_MAP_GROUPS` muss der Reihenfolge in `render_maps.py` entsprechen (`bauen.py` prüft das).
- **Darstellung:** `gp-body-map` (`shared/body-map/`) färbt die Flächen im Canvas über die ID-Karte ein, Helligkeit aus
  der Schattierung, Farben aus den Tokens `--gp-body-primary` und `--gp-body-secondary` (wie in den Clips), Bühne
  `--gp-body-stage` in beiden Designs dunkel. Die Bilder sind Schmuck (`aria-hidden`); dieselben Muskeln stehen als
  Liste daneben bzw. darunter (`gp-trained-muscles`, Überschriften mit Farbpunkt = Legende). Lädt ein Bild nicht,
  verschwindet die Karte ohne Lücke, die Liste bleibt.
- **Ergebnis:** Karte „Trainierte Muskeln“ nach den Kacheln, nur wenn mindestens eine Übung Muskelgruppen hat; die
  Muskelgruppen kommen aus `ExerciseLibraryService.find` (auch eigene Übungen), die Karte lädt per `@defer (on viewport)`.
  Die Route `result/:id` lädt dafür die Bereichstexte `exercises` (Namen der Muskelgruppen).
- **Lizenz:** Die Namensnennung unter „Über Gymprint“ nennt jetzt Animationen und Körperkarte.

## Folgen

- Wechselt der Kopf der Figur (`koepfe.DEFAULT`) oder das Rig, die Karte mit `render_maps.py` und `bauen.py` neu erzeugen.
- Die Karte ist für die Wiederverwendung im Übungsdetail (Issue #138) vorbereitet; antippbare Muskeln folgen dort.
