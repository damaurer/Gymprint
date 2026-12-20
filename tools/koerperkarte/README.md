# Körperkarte (ADR 0121)

Bilder der Körperkarte im Trainingsergebnis, aus demselben Rig wie die Übungsanimationen (`tools/animation`).

Braucht Pillow, NumPy und SciPy (`pip install scipy`).

```bash
tools/animation/bin/rig.sh /tmp/anim
OSC=2.02 CZ=0.93 RIG=/tmp/anim/rig_oa.blend OUTDIR=/tmp/anim/maps python3 tools/animation/render_maps.py
python3 tools/koerperkarte/bauen.py /tmp/anim/maps   # schreibt frontend/public/body-map/
```
