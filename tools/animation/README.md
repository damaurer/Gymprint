# Übungsanimationen (eigene 3D-Produktion)

Erzeugt realistische anatomische Übungsanimationen und die Körperkarte zur Muskelauswahl.
Stand: Prototyp vom 15.11.2026 mit Kniebeuge, Rumänischem Kreuzheben und Bizepscurl.

## Quelle und Lizenz

- 3D-Modell: [Z-Anatomy](https://github.com/LluisV/Z-Anatomy), Dateien `Resources/Models/FBX/MuscularSystem100.fbx`
  und `SkeletalSystem100.fbx`, Lizenz CC BY-SA 4.0, abgeleitet von BodyParts3D © DBCLS.
- Die gerenderten Clips und Karten sind Bearbeitungen und stehen damit ebenfalls unter CC BY-SA 4.0.
  Die App muss Z-Anatomy unter „Über Gymprint“ nennen.

## Voraussetzungen

- Python 3.13 mit `pip install bpy` (Blender 5.3 als Python-Modul), `numpy` kommt mit.
- Rendern mit Cycles auf der CPU. Ein Bild mit 640 px und 24 Samples dauert auf 4 Kernen etwa 25 s.
  Mit Grafikkarte (Cycles GPU) deutlich schneller.
- `ffmpeg` zum Zusammensetzen der Clips.
- Wichtig: Skripte nicht `inspect.py` o. ä. nennen, sonst bricht `import bpy` ab.

## Ablauf

1. **Rig bauen** (einmalig, etwa 30 s):
   `ZA=<Pfad zu Resources/Models/FBX> OUT=rig.blend python build_rig.py`
   Importiert Muskeln und Knochen, entfernt Faszien, Schleimbeutel und verdeckte Kleinstmuskeln,
   ordnet jeden Muskel einer der 23 Gymprint-Muskelgruppen zu (Material je Gruppe),
   berechnet die Gelenke aus dem Skelett, baut 20 Knochen und bindet die Muskeln über eigene Distanzgewichte
   (Übergänge an Hüfte und Schulter weich geblendet).
2. **Übung rendern**:
   `RIG=rig.blend EX=uebungen/squat.json OUTDIR=out/squat FRAMES=all RES=640 SAMPLES=24 python render.py`
   danach `ffmpeg -framerate 24 -i out/squat/f%03d.png -vf scale=540:540 -c:v libx264 -pix_fmt yuv420p -crf 26 squat.mp4`
3. **Körperkarte** (vorne/hinten, schattiert plus ID-Karte mit Gruppenindex × 10 im Rotkanal):
   `RIG=rig.blend OUTDIR=out/maps python render_maps.py`

## Übungsdatei

```jsonc
{
  "id": "ex-rdl",
  "muscles": ["hamstrings", "glutes", "lower_back"],   // erster Eintrag = Hauptmuskel
  "props": [{"t": "barbell"}],                            // barbell | dumbbells | box
  "anchor": ["ankles", null],                             // Füße bleiben am Boden
  "cam": [3.0, -2.3, 1.0], "target": [0, 0.05, 0.82], "lens": 56,
  "poses": {
    "A": {"thighL": -2, "thighR": -2},
    "B": {"root": 60, "spine": 60, "thighL": 14, "shinL": -12}
  },
  "seq": [["A", "B", 24], ["B", "B", 4], ["B", "A", 16], ["A", "A", 4]]   // [von, nach, Bilder]
}
```

Winkel sind absolute Neigungen je Knochen in Grad gegenüber dem aufrechten Stand, positiv = nach vorn.
Ein Paar `[vor, seitlich]` spreizt zusätzlich ab. Knochen: `root spine chest upperchest neck head`,
je Seite `clav upperarm forearm hand thigh shin foot` mit Endung `L`/`R`.

## Skalierung

Je Bewegungsmuster (`movementPattern` im Grundbestand) eine Vorlage; Übungen ändern nur Gerät,
Griff und Muskeln. Offene Punkte: Bodenübungen (Liegestütz, Bankdrücken) brauchen Anker an Händen bzw. Rumpf,
Rotation und seitliche Bewegungen eine dritte Achse, Hände greifen noch nicht aktiv.

## Open Anatomy 3D mit Marshmallow-Helm (17.11.2026)

Gewähltes Modell: Open Anatomy 3D (github.com/MervinR07/open-anatomy-3d, CC BY 4.0). Die GLB-Dateien sind meshopt-komprimiert und müssen vorher entpackt werden.

```
OA=oa_male.glb OUT=rig_oa.blend LOGO=gymprint-logo.png python build_oa.py
RIG=rig_oa.blend EX=uebungen/squat.json OUTDIR=out/squat BLOOM=1 python render.py
OSC=2.02 CZ=0.93 RIG=rig_oa.blend OUTDIR=out/maps python render_maps.py
```

`build_oa.py` ordnet jede Muskelfläche einer der 23 Gymprint-Muskelgruppen zu, baut das Rig und hängt einen dunklen Marshmallow-Helm mit Orbit-Ring und leuchtendem Gymprint-Logo an den Kopfknochen. `BLOOM=1` lässt Helm und Ring leuchten.
