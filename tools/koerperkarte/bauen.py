"""Körperkarte für die App aus den Bildern von tools/animation/render_maps.py (ADR 0121).

Aufruf: python3 tools/koerperkarte/bauen.py <ordner von render_maps.py>
Schreibt frontend/public/body-map/{front,back}.webp (schattiert) und {front,back}-ids.png (Graustufen, Wert =
Index der Muskelgruppe + 1 aus BODY_MAP_GROUPS in
frontend/src/app/core/workout/trained-muscles.ts, 0 = keine). Braucht Pillow.
"""
import json
import os
import re
import sys

from PIL import Image

SRC = sys.argv[1]
OUT = os.path.join(os.path.dirname(__file__), '..', '..', 'frontend', 'public', 'body-map')
# Ausschnitt aus 640 × 1000: ganze Figur mit Helm, wenig Rand
BOX = (180, 10, 460, 970)

groups = json.load(open(os.path.join(SRC, 'groups.json')))
ts = open(os.path.join(os.path.dirname(__file__), '..', '..', 'frontend', 'src', 'app', 'core', 'workout',
                       'trained-muscles.ts')).read()
expected = re.findall(r"'(\w+)'", re.search(r'BODY_MAP_GROUPS = \[(.*?)\]', ts, re.S).group(1))
if groups != expected:
    sys.exit(f'Reihenfolge der Muskelgruppen weicht ab: {groups}')
os.makedirs(OUT, exist_ok=True)
for view in ('front', 'back'):
    shade = Image.open(os.path.join(SRC, f'{view}.png')).convert('RGB').crop(BOX)
    shade.save(os.path.join(OUT, f'{view}.webp'), quality=82, method=6)
    red = Image.open(os.path.join(SRC, f'{view}_id.png')).convert('RGB').crop(BOX).getchannel('R')
    # Rotkanal = Index × 10; Kanten sind geglättet, also auf den nächsten Index runden
    ids = red.point(lambda v: min(round(v / 10), len(groups)))
    ids.save(os.path.join(OUT, f'{view}-ids.png'), optimize=True)
    print(view, shade.size)
