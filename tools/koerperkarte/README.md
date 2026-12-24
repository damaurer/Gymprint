# Körperkarte (ADR 0121)

Bilder der Körperkarte im Trainingsergebnis, aus demselben Rig wie die Übungsanimationen (`tools/animation`).

Braucht Pillow, NumPy und SciPy (`pip install scipy`).

```bash
tools/animation/bin/rig.sh /tmp/anim
OSC=2.02 CZ=0.93 RIG=/tmp/anim/rig_oa.blend OUTDIR=/tmp/anim/maps python3 tools/koerperkarte/render.py
python3 tools/koerperkarte/bauen.py /tmp/anim/maps   # schreibt frontend/public/body-map/
```

`render.py` nimmt `tools/animation/render_maps.py` unverändert und tauscht nur die Armhaltung (dazu durchsichtiger
Hintergrund): Die Oberarme sind um `ARMS` Grad (Standard −18, negativ = vom Körper weg) abgespreizt, damit Arme und
Rumpf getrennt stehen. Unter den abgespreizten Armen zieht das Modell Latissimus und Rippen auseinander; `bauen.py`
glättet deshalb die Flanken des Rumpfs, füllt Lücken und dunkle Spalten im Rumpf weich auf und beruhigt die Grenzen
der Muskelgruppen. Ergebnis je Ansicht: `<ansicht>.webp` (Figur) und `<ansicht>-ids.png` (Muskelgruppe je Pixel).
