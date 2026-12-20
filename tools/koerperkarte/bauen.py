"""Flache Körperkarte für die App aus den Bildern von tools/koerperkarte/render.py (ADR 0121).

Aufruf: python3 tools/koerperkarte/bauen.py <ordner von render.py>   (render.py ohne BLOOM)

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
# Ausschnitt aus 640 × 1000: ganze Figur mit abgespreizten Armen, wenig Rand
BOX = (70, 10, 570, 970)
BODY, GAP = 30, 31
# Kopf als Ellipse (Mitte, Halbachsen) im Ausschnitt; oberhalb von HEAD_CUT gilt nur Kopf und Hals
HEAD = (250, 128, 33, 44)
HEAD_CUT = 170
# Hals: oberhalb von NECK_CUT nur eine schlichte Säule (Kiefer, Ohren und Fransen des Modells fallen weg)
NECK_CUT, NECK_HALF = 186, 21
# Rumpf zwischen Hals und Hüfte: Lücken der Haut (unter den abgespreizten Armen spannt das Modell Latissimus und
# Rippen auf) bekommen die nächste Muskelgruppe; die Mitte (Brustbein, Wirbelsäule) bleibt frei
TORSO = (NECK_CUT, 470, 105, 10)  # oben, unten, halbe Breite, halbe Breite der Mitte
# Flanken unterhalb der Achseln: Rand des Rumpfs je Zeile über FLANK_ROWS Zeilen geglättet (Zacken der Muskeln weg)
FLANKS, FLANK_ROWS = (290, 470), 41

groups = json.load(open(os.path.join(SRC, 'groups.json')))
ts = open(os.path.join(HERE, '..', '..', 'frontend', 'src', 'app', 'core', 'workout', 'trained-muscles.ts')).read()
expected = re.findall(r"'(\w+)'", re.search(r'BODY_MAP_GROUPS = \[(.*?)\]', ts, re.S).group(1))
if groups != expected:
    sys.exit(f'Reihenfolge der Muskelgruppen weicht ab: {groups}')


def majority(ids, size):
    """Häufigste Fläche im Fenster size × size je Pixel."""
    best = np.zeros(ids.shape, np.float32)
    result = np.zeros_like(ids)
    for k in range(len(groups) + 1):
        share = ndimage.uniform_filter((ids == k).astype(np.float32), size)
        better = share > best
        best[better] = share[better]
        result[better] = k
    return result


def regions(raw):
    """Index je Pixel (Rotkanal = Index × 10, Kanten geglättet), Mehrheit im 5 × 5-Fenster, ohne kleine Inseln."""
    ids = np.minimum(np.rint(raw / 10), len(groups)).astype(np.uint8)
    result = majority(ids, 5)
    for k in range(1, len(groups) + 1):
        labels, count = ndimage.label(result == k)
        if count:
            sizes = ndimage.sum(np.ones_like(labels), labels, range(1, count + 1))
            for index, size in enumerate(sizes, 1):
                if size < 60:
                    result[labels == index] = 0
    return result


def run_around_middle(row):
    """Anfang und Ende des zusammenhängenden Laufs einer Zeile, der die Mitte enthält."""
    left = right = HEAD[0]
    while left > 0 and row[left - 1]:
        left -= 1
    while right < len(row) - 1 and row[right + 1]:
        right += 1
    return left, right


def smooth_flanks(body):
    """Rumpf je Zeile als Lauf um die Mitte; seine Ränder werden über FLANK_ROWS Zeilen geglättet, die Arme bleiben."""
    rows = range(*FLANKS)
    runs = np.array([run_around_middle(body[y]) for y in rows])
    smooth = ndimage.median_filter(runs, size=(FLANK_ROWS, 1), mode='nearest')
    result = body.copy()
    for (left, right), (new_left, new_right), y in zip(runs, smooth, rows):
        result[y, left:right + 1] = False
        result[y, new_left:new_right + 1] = True
    return result


os.makedirs(OUT, exist_ok=True)
for view in ('front', 'back'):
    shade = np.asarray(Image.open(os.path.join(SRC, f'{view}.png')).convert('RGB').crop(BOX)).max(axis=2)
    raw = np.asarray(Image.open(os.path.join(SRC, f'{view}_id.png')).convert('RGB').crop(BOX))[:, :, 0]
    ids = regions(raw.astype(np.float32))
    body = (shade > 16) | (ids > 0)
    body = ndimage.binary_fill_holes(ndimage.binary_closing(body, iterations=2))
    body = ndimage.binary_opening(body, structure=np.ones((7, 7)))  # Ohrringe, Finger, Fransen weg
    yy, xx = np.mgrid[0:ids.shape[0], 0:ids.shape[1]]
    body = smooth_flanks(body)
    ids[~body] = 0
    torso = (yy >= TORSO[0]) & (yy < TORSO[1]) & (np.abs(xx - HEAD[0]) <= TORSO[2])
    hole = body & (ids == 0) & torso & (np.abs(xx - HEAD[0]) > TORSO[3])
    nearest = ndimage.distance_transform_edt(ids == 0, return_distances=False, return_indices=True)
    ids[hole] = ids[nearest[0][hole], nearest[1][hole]]
    calm = majority(ids, 13)  # Grenzen im Rumpf ruhiger (gezackte Muskelränder am Rücken)
    inner = torso & (ids > 0) & (calm > 0)
    ids[inner] = calm[inner]
    shade = shade.copy()
    shade[hole] = shade[nearest[0][hole], nearest[1][hole]]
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
