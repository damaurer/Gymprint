"""Füße im Sitz auf den Boden: seated_upright & Co. halten den Oberschenkel waagerecht, dann hängen die Füße bei Sitzhöhe
43 bis 48 cm 4 bis 8 cm über dem Boden. `stellen` kippt das Bein um die Hüfte, bis das Sprunggelenk auf 8,8 cm liegt; Hüfte,
Kniewinkel, flacher Fuß und Fußabstand bleiben, der Fuß rückt einige Zentimeter unter das Knie zurück."""
import math

import numpy as np

import armdrehung as A
from ablauf_lib import ROOT0
from lib import _angles, _matrix, fk

KNOECHEL = 0.088
# Nur Übungen, deren Füße laut Beschreibung am Boden stehen; Fußstützen, Plattformen und Fußrollen gehören nicht dazu.
UEBUNGEN = {
    'butterfly-narrow-grip', 'butterfly-reverse', 'machine-chest-fly', 'pec-deck-rear-delt-fly', 'pecdeck',
    'rear-delt-machine-fly', 'reverse-machine-flyes', 'lateral-raise-machine', 'machine-side-lateral-raises',
    'cable-seated-crunch', 'cable-seated-lateral-raise', 'seated-barbell-twist', 'trunk-rotation-with-cable',
    'back-neck-stretch', 'levator-scapulae-stretch'}


def bein(p, k, sd):
    """Kippt Ober- und Unterschenkel gemeinsam um die Hüfte, bis das Sprunggelenk auf KNOECHEL liegt."""
    n, u = 'thigh' + sd, 'shin' + sd
    h, knie, fuss = (np.array(k[b][0]) for b in (n, u, 'foot' + sd))
    if fuss[2] - KNOECHEL < 0.005:
        return p
    vorn = A._norm(np.array([knie[0] - h[0], knie[1] - h[1], 0.0]))
    quer, weg = np.cross(vorn, [0.0, 0.0, 1.0]), fuss - h
    tief, voraus = weg[2], weg @ vorn
    lang = math.hypot(tief, voraus)                      # Fuß auf dem Kreis um die Hüfte bis zur Höhe KNOECHEL
    grad = math.degrees(math.atan2(-tief, voraus) - math.asin((h[2] - KNOECHEL) / lang))
    dreh = np.stack([A._um(quer, grad, e) for e in np.eye(3)], 1)
    return {**p, **{b: _angles(b, (dreh @ np.array(_matrix(b, p.get(b, 0.0)))).tolist()) for b in (n, u)}}


def stellen(mid, m):
    """Bewegung mit beiden Füßen am Boden; andere Übungen unverändert."""
    if mid[2:] not in UEBUNGEN:
        return m
    poses = {}
    for name, p in m['poses'].items():
        k = fk(p, m.get('anchor') or ROOT0)
        poses[name] = bein(bein(p, k, 'L'), k, 'R')
    return {**m, 'poses': poses}
