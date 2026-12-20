"""Gemeinsame Bausteine der Neubauten nach den Bewegungsabläufen (Epic #1861, Module ablauf_<muster>.py).

Wie beine.py, aber ohne dessen Bewegungen zu laden (beine.py baut beim Import alle Posen der alten Chargen).
Koordinaten intern: x nach links der Figur, vorn = −y, z nach oben, Meter. Zeiten: 24 Bilder je Sekunde.
"""
import math

from lib import at, chest_frame, fk, frame_dir, point, reach, stand_on, torso

FPS = 24
R = 0.18                   # Beckenknochen: Hüftgelenk bis Ende (wie beine.py)
ROOT0 = ['root', [0, 0, 0]]
FOOT_FLAT = [0.0, -1, -0.15]   # Fuß flach, Zehen nach vorn


def s(sec):
    """Bilder für eine Dauer in Sekunden."""
    return round(sec * FPS)


def body(hip, lean=0, back=None, head=None):
    """Rumpf mit Mitte der Hüftgelenke bei hip = (x, y, z), um lean Grad nach vorn geneigt; der Kopf folgt dem Rumpf
    (Blick geradeaus), sofern head nichts anderes sagt. Die Pose ist schon verschoben (dx, dy, dz)."""
    a = math.radians(lean)
    end = [hip[0], hip[1] - R * math.sin(a), hip[2] + R * math.cos(a)]
    t = torso(lean, spine=back, head=lean if head is None else head)
    return dict(t, dx=end[0], dy=end[1], dz=end[2])


def leg_dir(p, side, d, foot=None):
    """Bein gestreckt in Weltrichtung d."""
    p = dict(p)
    p['thigh' + side] = point('thigh' + side, d)
    p['shin' + side] = point('shin' + side, d)
    p['foot' + side] = point('foot' + side, foot or FOOT_FLAT)
    return p


def ankle_to(p, side, target, pole=(0.0, -1, 0), foot=None, near=None):
    """Sprunggelenk an target, Knie Richtung pole."""
    return dict(p, **stand_on(p, ROOT0, side, list(target), list(pole), foot=foot or FOOT_FLAT, near=near))


def hand_to(p, side, target, pole, hand=None, near=None):
    """Griffmitte der Hand an einen Weltpunkt, Ellbogen Richtung pole."""
    return dict(p, **reach(p, ROOT0, side, list(target), list(pole), hand=hand, near=near))


def hand_body(p, side, t, pole, hand=None, near=None):
    """Griffmitte im Rahmen des Oberkörpers (front, up, side; side nach außen positiv)."""
    fr = chest_frame(p, ROOT0)
    sx = 1 if side == 'L' else -1
    hd = None if hand is None else frame_dir(fr, hand[0], hand[1], hand[2] * sx)
    return dict(p, **reach(p, ROOT0, side, at(fr, t[0], t[1], t[2] * sx), frame_dir(fr, pole[0], pole[1], pole[2] * sx),
                           hand=hd, near=near))


def joint(p, name):
    """Gelenkpunkt einer Pose (Welt): Kopf bzw. Ende eines Knochens, z. B. joint(p, 'thighR')."""
    return fk(p, ROOT0)[name][0]


# Hand am Beckenkamm (im Rahmen des Oberkörpers)
BECKENKAMM = ((0.0, -0.36, 0.17), (-0.5, 0, 1), (0.2, -1, -0.2))
