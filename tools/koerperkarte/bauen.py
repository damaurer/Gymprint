"""Körperkarte für die App aus den Bildern von tools/koerperkarte/render.py (ADR 0121).

Aufruf: python3 tools/koerperkarte/bauen.py <ordner von render.py>   (render.py ohne BLOOM)

Schreibt je Ansicht frontend/public/body-map/<ansicht>.webp (schattierte Figur mit Helm wie in den Clips, Hintergrund
durchsichtig) und <ansicht>-ids.png (Graustufen: Index + 1 der Muskelgruppe in BODY_MAP_GROUPS aus
frontend/src/app/core/workout/trained-muscles.ts, 0 = keine). Die App färbt die Muskeln über der Schattierung ein.
Unter den abgespreizten Armen zieht das Modell Latissimus und Rippen auseinander: Die Flanken des Rumpfs werden
geglättet, Lücken und dunkle Spalten im Rumpf bekommen die nächste Muskelgruppe bzw. eine weich aufgefüllte
Schattierung.
Braucht Pillow, NumPy und SciPy.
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
# Ausschnitt aus 640 × 1000: ganze Figur mit Helm und abgespreizten Armen, wenig Rand
BOX = (70, 10, 570, 970)
MIDDLE = 250  # Körpermitte im Ausschnitt
# Rumpf zwischen Hals und Hüfte: Lücken (Rippen, Fugen) füllen; die Mitte (Brustbein, Wirbelsäule) bleibt
TORSO = (186, 470, 105, 10)  # oben, unten, halbe Breite, halbe Breite der Mitte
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
    left = right = MIDDLE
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


def inpaint(rgb, hole, steps=400):
    """Füllt die Löcher weich aus ihrer Umgebung (Mittelwert der Nachbarn, wiederholt)."""
    out = rgb.astype(np.float32)
    nearest = ndimage.distance_transform_edt(hole, return_distances=False, return_indices=True)
    out[hole] = out[nearest[0][hole], nearest[1][hole]]
    for _ in range(steps):
        mean = (np.roll(out, 1, 0) + np.roll(out, -1, 0) + np.roll(out, 1, 1) + np.roll(out, -1, 1)) / 4
        out[hole] = mean[hole]
    return out


os.makedirs(OUT, exist_ok=True)
for view in ('front', 'back'):
    shade = np.asarray(Image.open(os.path.join(SRC, f'{view}.png')).convert('RGBA').crop(BOX)).astype(np.float32)
    raw = np.asarray(Image.open(os.path.join(SRC, f'{view}_id.png')).convert('RGB').crop(BOX))[:, :, 0]
    ids = regions(raw.astype(np.float32))
    body = shade[:, :, 3] > 128
    yy, xx = np.mgrid[0:ids.shape[0], 0:ids.shape[1]]
    body = smooth_flanks(body)
    ids[~body] = 0
    torso = (yy >= TORSO[0]) & (yy < TORSO[1]) & (np.abs(xx - MIDDLE) <= TORSO[2])
    hole = body & (ids == 0) & torso & (np.abs(xx - MIDDLE) > TORSO[3])
    nearest = ndimage.distance_transform_edt(ids == 0, return_distances=False, return_indices=True)
    ids[hole] = ids[nearest[0][hole], nearest[1][hole]]
    calm = majority(ids, 13)  # Grenzen im Rumpf ruhiger (gezackte Muskelränder am Rücken)
    inner = torso & (ids > 0) & (calm > 0)
    ids[inner] = calm[inner]
    # Dunkle Spalten zwischen auseinandergezogenen Muskeln (Schatten bis auf die Rippen) gelten auch als Loch
    lum = shade[:, :, :3].mean(axis=2)
    dark = torso & body & (lum < 0.55 * ndimage.median_filter(lum, 21))
    rgb = inpaint(shade[:, :, :3], hole | dark | (torso & body & (shade[:, :, 3] < 250)))
    alpha = np.where(body, np.maximum(shade[:, :, 3], np.where(torso, 255, 0)), 0)
    alpha = ndimage.gaussian_filter(alpha, 0.6)  # weiche Kante, wo die Flanke geglättet ist
    image = np.dstack([rgb, alpha]).clip(0, 255).astype(np.uint8)
    Image.fromarray(image, 'RGBA').save(os.path.join(OUT, f'{view}.webp'), quality=82, method=6)
    Image.fromarray(ids, 'L').save(os.path.join(OUT, f'{view}-ids.png'), optimize=True)
    print(view, image.shape[1], '×', image.shape[0])
