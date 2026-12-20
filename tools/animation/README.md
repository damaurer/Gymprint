# Übungsanimationen (eigene Blender-Produktion)

Rendert die Animationen der Übungen, die Gymprint im Übungsdetail, beim Planen und im Training zeigt (ADR 0118). Jeder
Clip folgt genau dem Ausführungstext seiner Übung; Übungen ohne passenden Clip zeigen „Animation folgt“, es gibt keine
Musterclips. Eine Bewegung ist eine kleine JSON-Datei mit Schlüsselposen; Blender (als Python-Paket `bpy`) rendert
daraus mit Gerät und Muskeln der Übung einen Clip, `ffmpeg` kodiert ihn.

## Quelle und Lizenz

- Modell: [Open Anatomy 3D](https://github.com/MervinR07/open-anatomy-3d), `anatomy-male.glb`, CC BY 4.0;
  Anatomie aus BodyParts3D © The Database Center for Life Science, CC BY 4.0.
- Wir ändern das Modell (Skelett, Posen, Farben je Muskelgruppe, Visierhelm statt des Schädels, siehe „Kopf“).
  Die Clips stehen damit ebenfalls unter Namensnennungspflicht; sie steht in der App unter „Über Gymprint“.
- Keine anderen Modelle oder Texturen in die Pipeline holen, ohne ihre Lizenz in ADR 0118 zu ergänzen.

## Voraussetzungen

- Python 3.13 mit `pip install bpy` (Blender 5.3), unter Linux zusätzlich `libegl1` und `libgl1`.
- `ffmpeg` mit `libx264` und `libwebp`, Node (für `npx @gltf-transform/cli`), git.
- Skripte nicht `inspect.py` o. ä. nennen, sonst bricht `import bpy` ab.

## Kopf

Der Schädel des Modells ist ausgeblendet; den Kopf bildet eine Maske aus `koepfe.py`, gebaut aus Grundformen und
Schattierung (keine fremden Modelle oder Texturen), am Kopfknochen befestigt. Zur Wahl stehen `marshmallow` (Helm mit
Orbit-Ring und Logo, bisher), `luchador`, `fuchs` (Origami), `fechten`, `visier`, `gasmaske`, `taucher` und `disco`
(Spiegelkugel), dazu Visier-Varianten (`VISIERE`: `visier_schwarz`, `_gold`, `_augen`, `_logo`, `_scanner`, `_katze`,
`_kuppel`). `bin/rig.sh` baut `koepfe.DEFAULT` (seit 20.12.2026 `visier_schwarz`: schwarzer Visierhelm mit Equalizer in Magenta), `HEAD=<name> bin/rig.sh …` einen anderen. Der Kopf geht nicht in den
Clip-Schlüssel ein: nach einem Wechsel von `DEFAULT` alle Clips neu rendern (leeres `MEDIA`).

```bash
python3 bin/koepfe.py /tmp/anim /tmp/koepfe.png [kopf ...]  # Vergleichsbogen: vorn, links vorn, Kniebeuge (etwa 20 s je Kopf)
```

## Ablauf je Charge (Epic #327)

```bash
bin/rig.sh /tmp/anim                                  # einmalig: Modell holen, entpacken, Rig bauen (etwa 10 s)
python3 bewegungen/bauen.py                           # Bewegungen aus bewegungen/<charge>.py nach uebungen/m-*.json
python3 zuordnung.py                                  # Übung → Bewegung, schreibt zuordnung.json, gibt die Prüfliste aus
bin/preview.sh /tmp/anim m-curl-stand                 # beim Bauen einer Pose: drei kleine Bilder nebeneinander
bin/boden.sh /tmp/anim m-curl-stand                   # tiefster Punkt je Bild ohne Korrektur (nichts unter 0)
python3 issues.py arme elbow_flexion,elbow_extension  # je Übung ein Issue mit Spezifikation (--update: neu schreiben)
MEDIA=/tmp/media RIG=/tmp/anim/rig_oa.blend python3 stapel.py   # alle Clips der Zuordnung (Neustart macht weiter)
python3 bin/kontaktbogen.py /tmp/media /tmp/kontaktbogen.jpg  # Durchsicht der Charge durch Maurer
cd ../../frontend && node tools/exercise-media.mjs adopt /tmp/media && node tools/exercise-media.mjs check
```

- **Bewegung** (`bewegungen/<charge>.py`, Hilfen in `lib.py`): Posen, Ablauf, feste Geräte (Bank, Pult, Kabelturm),
  Kamera, was die Hände halten (`hold`), woher ein Kabel oder Band zieht (`pull`, `band_from`) und die Spezifikation in
  Worten (`SPEC`: Ausgangslage, Ziel je Pose, was ruhig bleibt, Bodenkontakt). Daraus schreibt `spezifikation.py` das
  Issue mit Ablauf, Dauer und Gelenkwinkeln je Pose.
- **Zuordnung** (`zuordnung.py`): Regeln je Bewegungsmuster nach dem englischen Namen, Ausnahmen je Slug nach Prüfung
  des Ausführungstexts in `FEST` (auch „keine Bewegung“ mit Grund). `ALT` (alte Kernclips als `legacy`) ist seit
  Abschluss aller Chargen leer: alle 1.520 Übungen haben eine Bewegung und einen eigenen Clip (Stand 16.12.2026).
- **Fehlender oder unklarer Text:** Hat eine Übung keinen Ausführungstext oder beschreibt er die Bewegung nicht
  eindeutig, wird sie online recherchiert (nicht auf Klärung warten). Den Ablauf in eigenen Worten in
  `docs/daten/uebungen-grundbestand.json` eintragen (`descriptionDe`/`descriptionEn`, Herkunft `generiert` mit Datum,
  nie fremde Texte übernehmen), falsches Gerät oder falsche Muskeln nach der Quelle korrigieren, die Quellen in
  `recherche.json` festhalten (erscheinen im Issue) und dann die Bewegung bauen.
- **Hände und Füße fest** (Stange, Boden): Winkel je Pose so wählen, dass Griff und Knöchel in allen Posen gleich liegen,
  und Zwischenposen als vierten Wert im Ablauf angeben (`["A", "B", 24, ["M1", "M2"]]`, ohne Halt durchlaufen), sonst
  verschiebt die Überblendung die Hände. `CHECK=1 POINTS=1` gibt Hände und Knöchel je Bild aus.
- **Clip** (`variante.py`): Bewegung + Gerät der Übung (Langhantel, Kurzhanteln, Kabel, Band, …) + ihre Muskeln.
  Gleicher Inhalt ergibt denselben Schlüssel `clip-<prüfsumme>` und eine gemeinsame Datei; jede Änderung an einer
  Bewegung ändert den Schlüssel, `stapel.py` rendert dann neu.
- **Boden:** `render.py` hebt eine Pose an, die unter den Boden reicht, und schreibt `boden <clip> <tiefe>` ins
  Protokoll; solche Bewegungen korrigieren. Lagen am Boden setzen `"ground": "floor"`.
- **Ohne Bodenkorrektur** (`"ground": "none"`, Bank, Maschine, Rolle) stellt `bauen.py` Füße und Hände, die unter den
  Boden reichen, über das Knie bzw. den Ellbogen auf den Boden (`feet_on_floor`, `hands_on_floor`) und gibt einer
  Überblendung, die unterwegs in den Boden reicht, eine Zwischenpose (`floor_vias`). Für alle Bewegungen wählt
  `continuous` je Knochen die Winkel, deren Überblendung den kürzesten Drehweg nimmt (sonst dreht z. B. ein Bein
  einmal durch den Boden). Prüfen mit `bin/boden.sh`.
- `exercise-media.mjs check` (auch in `pnpm test:pwa`) verlangt genau die Clips der Zuordnung: jede Übung mit Bewegung
  hat ihren Clip, keine andere Übung hat einen (außer `legacy`).
- **Neu zu erzeugen** (`neu-erzeugen.json`, Label `clip:neu` am Issue): Übungen, deren Clip nicht mehr zu Text, Gerät
  oder Muskeln passt (zuletzt nach dem Abgleich der Texte mit Internetquellen am 17.12.2026). `grund` `bewegung`: den
  Ablauf nach dem neuen Ausführungstext bauen (teilen andere Übungen die Bewegung, eine eigene anlegen und in
  `zuordnung.py` zuweisen), `issues.py --update`; `geraet`/`muskeln`: nur `stapel.py`, der Schlüssel ändert sich von
  selbst. Nach `adopt` und `check` den Eintrag und das Label entfernen. Bis dahin zeigt die App den bisherigen Clip.

## Übungsdatei

Bewegungen heißen `uebungen/m-<name>.json` (aus `bauen.py`), die alten Kernübungen `uebungen/<slug>.json`.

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
  `"yaw": 45` dreht dazwischen (links und rechts gespiegelt). `"grip"` in einer Pose verschiebt den Griff entlang der
  Hand (0,45 Handfläche, bis 0,9 Fingerspitzen), etwa für Fingercurls.
- Knochen: `root spine chest upperchest neck head`, je Seite `clav upperarm forearm hand thigh shin foot` mit `L`/`R`.
- Anker: `ankles`, `toes`, `hands`, `knees`, `elbows` oder ein Knochen (dessen Spitze), optional mit Zielpunkt.
  Liegende Übungen verankern `root` oder die Zehen, Klimmzüge die Hände.
- Der zweite Abschnitt beginnt mit der Arbeitsposition; daraus entsteht das Standbild.

## Körperkarte

`render_maps.py` rendert Vorder- und Rückansicht mit ID-Karte (Gruppenindex × 10 im Rotkanal) für die spätere
Muskelauswahl (#138):
`OSC=2.02 CZ=0.93 RIG=/tmp/anim/rig_oa.blend OUTDIR=/tmp/anim/maps python3 render_maps.py`.

## Render-Dienst

Für Übungen, die nach dem Grundbestand dazukommen, rendert `service/renderer.py` die Clips auf das Volume: Bewegung aus
`zuordnung.json` oder, für neue Übungen, nach deren Regeln (englischer Name und Bewegungsmuster aus `requests.json`).
Ohne passende Bewegung kein Clip. Tests: `python3 -m unittest tools/animation/service/test_renderer.py`.
