"""Rendert die Bilder der Körperkarte über tools/animation/render_maps.py, aber mit seitlich abgespreizten Armen.

Aufruf: OSC=… CZ=… RIG=… OUTDIR=… python3 tools/koerperkarte/render.py
ARMS = Abspreizen der Oberarme in Grad (Standard −18, negativ = vom Körper weg); Unterarme und Hände 4 Grad weniger, damit die Hände im Bild bleiben.
render_maps.py bleibt unverändert; ersetzt wird nur die Zeile mit der Armhaltung (dazu durchsichtiger Hintergrund).
"""
import os
import re

ARMS = float(os.environ.get('ARMS', -18))
SRC = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'animation', 'render_maps.py')
code = open(SRC).read()
POSE = (f"pose({{'upperarmL': [0, {ARMS}], 'upperarmR': [0, {ARMS}], 'forearmL': [0, {ARMS + 4}], "
        f"'forearmR': [0, {ARMS + 4}], 'handL': [0, {ARMS + 4}], 'handR': [0, {ARMS + 4}]}}, None)")
# Durchsichtiger Hintergrund: bauen.py braucht die Umrisse der Figur samt schwarzem Helm
POSE += "\nsc.render.film_transparent = True; sc.render.image_settings.color_mode = 'RGBA'"
code, count = re.subn(r"^pose\(\{'upperarmL'.*$", lambda m: POSE, code, flags=re.M)
if count != 1:
    raise SystemExit('Armhaltung in render_maps.py nicht gefunden')
__file__ = SRC
exec(compile(code, SRC, 'exec'))
