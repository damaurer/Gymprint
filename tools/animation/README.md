# Übungsanimationen (eigene Blender-Produktion)

Rendert die Animationen der Übungen, die Gymprint im Übungsdetail zeigt (ADR 0118). Jede Übung ist eine kleine
JSON-Datei mit Schlüsselposen; Blender (als Python-Paket `bpy`) rendert daraus einen Clip, `ffmpeg` kodiert ihn.

## Quelle und Lizenz

- Modell: [Open Anatomy 3D](https://github.com/MervinR07/open-anatomy-3d), `anatomy-male.glb`, CC BY 4.0;
  Anatomie aus BodyParts3D © The Database Center for Life Science, CC BY 4.0.
- Wir ändern das Modell (Skelett, Posen, Farben je Muskelgruppe, Helm „Marshmallow mit Orbit“ mit Gymprint-Logo).
  Die Clips stehen damit ebenfalls unter Namensnennungspflicht; sie steht in der App unter „Über Gymprint“.
- Keine anderen Modelle oder Texturen in die Pipeline holen, ohne ihre Lizenz in ADR 0118 zu ergänzen.

## Voraussetzungen

- Python 3.13 mit `pip install bpy` (Blender 5.3), unter Linux zusätzlich `libegl1` und `libgl1`.
- `ffmpeg` mit `libx264` und `libwebp`, Node (für `npx @gltf-transform/cli`), git.
- Skripte nicht `inspect.py` o. ä. nennen, sonst bricht `import bpy` ab.

## Ablauf

```bash
bin/rig.sh /tmp/anim                      # einmalig: Modell holen, entpacken, Rig bauen (etwa 10 s)
bin/preview.sh /tmp/anim ex-squat         # beim Bauen einer Pose: drei kleine Bilder nebeneinander
bin/render.sh /tmp/anim                   # alle Übungen (nur geänderte), etwa 4 Minuten je Übung auf 4 Kernen
bin/kontaktbogen.sh /tmp/anim /tmp/anim/kontaktbogen.png   # Durchsicht einer Charge
node ../../frontend/tools/exercise-media.mjs publish /tmp/anim/out   # Musterclips und Kernübungen in die App
node ../../frontend/tools/exercise-media.mjs publish /tmp/anim/out --dir /opt/gymprint/exercise-media   # Clips je Übung aufs Volume
```

`publish` legt Clips (VP9/WebM und H.264/MP4, 480 × 480, 24 Bilder/s) und Standbild (WebP, Beginn der Arbeitsphase)
mit Prüfsumme im Namen ab und ersetzt alte Fassungen. In die App gehören nur Musterclips und Kernübungen; dabei
übernimmt `publish` die Zuordnung aus `muster.json`. `pnpm test:pwa` prüft Manifest, Dateien, Grenzen und dass jedes
Bewegungsmuster des Grundbestands einen Musterclip hat.

## Musterclips

Jede Übung ohne eigenen Clip zeigt den Clip ihres Bewegungsmusters. `muster.json` ordnet je Muster einen Clip zu
(`default`) und abweichende je Gerät (`bodyweight`, `dumbbell`, …) oder Geräteklasse (`equipmentClasses`, z. B.
`ez_bar` → `barbell`). Musterclips heißen `pattern-<muster>[-<gerät>]` und liegen wie Übungen unter `uebungen/`;
eine Kernübung kann selbst Musterclip sein (`squat` → `ex-squat`). Eine Variante übernimmt eine Grunddatei und
ersetzt nur einzelne Schlüssel:

```json
{"id": "pattern-elbow_flexion-barbell", "base": "ex-curl", "props": [{"t": "barbell"}]}
```

## Übungsdatei

Dateiname = Slug der Übung im Grundbestand (`uebungen/ex-rdl.json`).

```jsonc
{
  "id": "ex-rdl",
  "muscles": ["hamstrings", "glutes", "lower_back"],     // erster Eintrag = Hauptmuskel, leuchtet stärker
  "props": [{"t": "barbell"}],                              // barbell | dumbbells | kettlebell | pullbar | box (loc, scale)
  "anchor": ["ankles", null],                               // dieser Punkt bleibt stehen (null = Ruheposition)
  "cam": [3.0, -2.3, 1.0], "target": [0, 0.05, 0.82], "lens": 56,
  "poses": {
    "A": {"thighL": -2, "thighR": -2},
    "B": {"root": 60, "spine": 60, "thighL": 14, "shinL": -12}
  },
  "seq": [["A", "B", 24], ["B", "B", 4], ["B", "A", 16], ["A", "A", 4]]   // [von, nach, Bilder]
}
```

- Winkel sind absolute Neigungen je Knochen in Grad gegenüber dem aufrechten Stand, positiv = nach vorn
  (vorn ist −y). Wenn sich der Rumpf um +a neigt, zeigt ein mitgeführter Arm oder Kopf bei −a (Arme) bzw. +a (Rumpf).
- Ein Paar `[vor, seitlich]` dreht danach um die Längsachse: bei Armen über Kopf (um 180) spreizt ein positiver Wert ab,
  bei hängenden Armen (um 0) führt er zur Mitte; für leicht abgespreizte hängende Arme also negativ (`[0, -6]`).
- Ein dritter Wert `[vor, seitlich, hoch]` dreht um die Hochachse: bei waagrechten Armen öffnet ein positiver Wert
  nach außen, ein negativer führt die Hände zusammen; beim Rumpf ist es eine Drehung des Oberkörpers.
- `dz` und `dy` in einer Pose verschieben den ganzen Körper (Sprung, Hüfte zurück), in Metern.
- Kurzhanteln liegen quer (`axis` `x`, Obergriff); `{"t": "dumbbells", "axis": "y"}` für Neutralgriff.
- Knochen: `root spine chest upperchest neck head`, je Seite `clav upperarm forearm hand thigh shin foot` mit `L`/`R`.
- Anker: `ankles`, `toes`, `hands`, `knees`, `elbows` oder ein Knochen (dessen Spitze), optional mit Zielpunkt.
  Liegende Übungen verankern `root` oder die Zehen, Klimmzüge die Hände.
- Der zweite Abschnitt beginnt mit der Arbeitsposition; daraus entsteht das Standbild.

## Körperkarte

`render_maps.py` rendert Vorder- und Rückansicht mit ID-Karte (Gruppenindex × 10 im Rotkanal) für die spätere
Muskelauswahl (#138):
`OSC=2.02 CZ=0.93 RIG=/tmp/anim/rig_oa.blend OUTDIR=/tmp/anim/maps python3 render_maps.py`.

## Skalierung

Je Bewegungsmuster (`movementPattern`) entsteht eine Vorlage; Übungen desselben Musters ändern nur Gerät, Griff,
Kamera und Muskeln. Gerendert wird in Chargen, Maurer sieht je Charge den Kontaktbogen durch.

## Stapellauf für den ganzen Bestand

Ohne Render-Dienst entstehen alle fehlenden Clips des Grundbestands in einem Lauf (ADR 0118). Aufträge aus der Bibliothek
erzeugen, rendern (Zwischenstand im Manifest, ein Neustart macht weiter), in die App übernehmen:

```
python3 -c "import json; d=json.load(open('docs/daten/uebungen-grundbestand.json')); json.dump({'exercises': [{'slug': e['id'], 'movementPattern': e.get('movementPattern'), 'equipment': e.get('equipment'), 'muscleGroups': e.get('muscleGroups') or []} for e in d['exercises']]}, open('/tmp/queue/requests.json', 'w'))"
QUEUE=/tmp/queue MEDIA=/tmp/media RIG=/tmp/anim/rig_oa.blend python3 tools/animation/service/renderer.py --all
cd frontend && node tools/exercise-media.mjs adopt /tmp/media && node tools/exercise-media.mjs check
```

`ONLY=<vorlage>,…` beschränkt den Lauf auf einzelne Vorlagen, etwa um ihn auf mehrere Rechner zu verteilen.
