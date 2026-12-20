"""Flache Körperkarte für die App aus den Bildern von tools/animation/render_maps.py (ADR 0121).

Aufruf: python3 tools/koerperkarte/bauen.py <ordner von render_maps.py>   (render_maps.py ohne BLOOM)

Schreibt je Ansicht frontend/public/body-map/<ansicht>.png mit zwei Kanälen: Rot = Fläche (0 = Hintergrund,
1 bis 23 = Muskelgruppe als Index + 1 in BODY_MAP_GROUPS aus frontend/src/app/core/workout/trained-muscles.ts,
30 = Körper ohne Muskelgruppe, 31 = Fuge zwischen zwei Flächen), Grün = Helligkeit aus dem schattierten Bild. Die
Farben setzt die App aus den Tokens. Statt des Helms steht ein schlichter Kopf. Braucht Pillow, NumPy und SciPy.
"""
import json
import os
import re
import sys

import numpy as np
from PIL import Image
from scipy import ndimage

SRC = sys.argv[1]
HERE = os.path.dirname(__file__)
OUT = os.path.join(HERE, '..', '..', 'frontend', 'public', 'body-map')
# Ausschnitt aus 640 × 1000: ganze Figur, wenig Rand
BOX = (180, 10, 460, 970)
BODY, GAP = 30, 31
# Kopf als Ellipse (Mitte, Halbachsen) im Ausschnitt; oberhalb von HEAD_CUT gilt nur Kopf und Hals
HEAD = (140, 128, 33, 44)
HEAD_CUT = 170
# Hals: oberhalb von NECK_CUT nur eine schlichte Säule (Kiefer, Ohren und Fransen des Modells fallen weg)
NECK_CUT, NECK_HALF = 186, 21

groups = json.load(open(os.path.join(SRC, 'groups.json')))
ts = open(os.path.join(HERE, '..', '..', 'frontend', 'src', 'app', 'core', 'workout', 'trained-muscles.ts')).read()
expected = re.findall(r"'(\w+)'", re.search(r'BODY_MAP_GROUPS = \[(.*?)\]', ts, re.S).group(1))
if groups != expected:
    sys.exit(f'Reihenfolge der Muskelgruppen weicht ab: {groups}')


def regions(raw):
    """Index je Pixel (Rotkanal = Index × 10, Kanten geglättet), Mehrheit im 5 × 5-Fenster, ohne kleine Inseln."""
    ids = np.minimum(np.rint(raw / 10), len(groups)).astype(np.uint8)
    best = np.zeros(ids.shape, np.float32)
    result = np.zeros_like(ids)
    for k in range(len(groups) + 1):
        share = ndimage.uniform_filter((ids == k).astype(np.float32), 5)
        better = share > best
        best[better] = share[better]
        result[better] = k
    for k in range(1, len(groups) + 1):
        labels, count = ndimage.label(result == k)
        if count:
            sizes = ndimage.sum(np.ones_like(labels), labels, range(1, count + 1))
            for index, size in enumerate(sizes, 1):
                if size < 60:
                    result[labels == index] = 0
    return result


os.makedirs(OUT, exist_ok=True)
for view in ('front', 'back'):
    shade = np.asarray(Image.open(os.path.join(SRC, f'{view}.png')).convert('RGB').crop(BOX)).max(axis=2)
    raw = np.asarray(Image.open(os.path.join(SRC, f'{view}_id.png')).convert('RGB').crop(BOX))[:, :, 0]
    ids = regions(raw.astype(np.float32))
    body = (shade > 16) | (ids > 0)
    body = ndimage.binary_fill_holes(ndimage.binary_closing(body, iterations=2))
    body = ndimage.binary_opening(body, structure=np.ones((7, 7)))  # Ohrringe, Finger, Fransen weg
    ids[~body] = 0
    yy, xx = np.mgrid[0:ids.shape[0], 0:ids.shape[1]]
    head = ((xx - HEAD[0]) / HEAD[2]) ** 2 + ((yy - HEAD[1]) / HEAD[3]) ** 2 <= 1
    neck = (yy < NECK_CUT) & (np.abs(xx - HEAD[0]) <= NECK_HALF) & (yy > HEAD[1])
    top = yy < NECK_CUT
    ids[top & ~neck] = 0
    body[top] = False
    body |= head | neck
    code = np.where(body, BODY, 0).astype(np.uint8)
    code[ids > 0] = ids[ids > 0]
    gap = (ndimage.maximum_filter(ids, 3) != ndimage.minimum_filter(ids, 3)) & (ids > 0)
    code[gap] = GAP
    # Helligkeit weich und in 16 Stufen: reicht für die leichte Form und hält die Datei klein
    soft = ndimage.gaussian_filter(shade.astype(np.float32), 1.5)
    light = np.where(code > 0, np.round(soft / 16) * 16, 0).clip(0, 255).astype(np.uint8)
    image = np.stack([code, light, np.zeros_like(code)], axis=2)
    Image.fromarray(image, 'RGB').save(os.path.join(OUT, f'{view}.png'), optimize=True)
    print(view, image.shape[1], '×', image.shape[0])
