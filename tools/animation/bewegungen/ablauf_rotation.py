"""Neubau nach den Bewegungsabläufen (Epic #1861), Muster rotation. Je Übung eine Bewegung a-<slug> nach
docs/bewegungsablaeufe/rotation/<slug>.md; SOLL hält die Werte der Beschreibung fest, bauen.py misst nach.
"""
import math

from ablauf_carry import KB_COLOR, kb_rack_props
from ablauf_lunge import (FOOT_STAND, LG_ANK, _bisect, _hip_mid, _sh_mid, joint, tg_arm_up, tg_kb, tg_trunk,
                          turned)

from ablauf_lib import ROOT0, ankle_to, dir_to, hand_to, s

M = {}
SPEC = {}
SOLL = {}


def mv(slug, poses, spec, seq, cam, props=(), ground='none', soll=None):
    mid = 'a-' + slug[3:]
    M[mid] = dict(cam, anchor=ROOT0, ground=ground, hold='none', props=list(props), poses=poses, seq=seq, slug=slug)
    SPEC[mid] = {'start': spec[0], 'pose': spec[1], 'ruhig': spec[2], 'boden': spec[3]}
    SOLL[mid] = soll or {}


def _unit(v):
    n = math.sqrt(sum(x * x for x in v))
    return [x / n for x in v]


def _cross(a, b):
    return [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]


def back_dir(p):
    """Richtung aus dem Rücken heraus (senkrecht zu Rumpfachse und Schulterlinie)."""
    c, sm = _hip_mid(p), _sh_mid(p)
    a = [sm[i] - c[i] for i in range(3)]
    l_ = [joint(p, 'upperarmL')[i] - joint(p, 'upperarmR')[i] for i in range(3)]
    f = _unit(_cross(l_, a))
    return [-x for x in f]


def hand_on_sacrum(p, side='L'):
    """Handrücken am Kreuzbein: Hand hinter dem Becken, Ellbogen zur Seite und nach hinten."""
    sx = 1 if side == 'L' else -1
    b = back_dir(p)
    sp = joint(p, 'spine')
    t = [sp[i] + 0.14 * b[i] for i in range(3)]
    return hand_to(p, side, t, [sx * 1.0 + b[0], b[1], b[2]], hand=[-sx * 1.0, 0.0, -0.2])


# ---------- Windmill (Grundform) ----------
# Gebaut in der Blickrichtung der Füße (45° nach links gedreht) und danach gedreht: Füße 40 cm Spur, linker Fuß vorn;
# das Becken geht in dieser Richtung nach hinten (in der Ansicht nach rechts hinten) und kippt zur Neigeseite (linke
# Hüfte 4 cm tiefer, sonst erreicht der linke Fuß bei gestrecktem rechtem Knie den Boden nicht), der Rumpf neigt sich aus der Hüfte
# zum linken Fuß und dreht die Brust auf (rechte Schulter hoch), der rechte Arm bleibt senkrecht. Becken so hoch, dass das
# rechte Knie gestreckt bleibt.
WM_TURN = 45.0
WM_W = 0.20


def windmill(lean, roll, shift, left_arm, head=None, tilt=0.0):
    """lean: Rumpfneigung aus der Hüfte, roll: Brust auf (rechte Schulter hoch), shift: Becken nach hinten (m, in
    Fußrichtung), left_arm: 'sacrum' oder ('leg', Höhe der Hand)."""
    import messung
    c45, s45 = math.cos(math.radians(WM_TURN)), math.sin(math.radians(WM_TURN))
    feet = {'L': [WM_W * c45, -WM_W * s45, LG_ANK], 'R': [-WM_W * c45, WM_W * s45, LG_ANK]}

    def at(z):
        from ablauf_lib import turn_about
        from lib import BONES
        p = tg_trunk((0.0, shift, z), lean, 0.0, 0.0, head)
        if tilt:                 # Becken kippt zur Neigeseite (linke Hüfte tiefer)
            p = turn_about(p, ['root'], [0.0, -1.0, 0.0], tilt)
            p['dz'] += z - _hip_mid(p)[2]
        if roll:                 # Brust aufdrehen: nur oberhalb des Beckens
            c, sm = _hip_mid(p), _sh_mid(p)
            p = turn_about(p, [b for b in BONES if b != 'root' and not b.startswith(('thigh', 'shin', 'foot'))],
                           [sm[i] - c[i] for i in range(3)], -roll)
        for sd in 'LR':
            p = ankle_to(p, sd, feet[sd], pole=(0.0, -1.0, 0.0))
            p['foot' + sd] = dir_to('foot' + sd, FOOT_STAND)
        return p
    z = _bisect(lambda m: messung.winkel(at(m), ROOT0)[0]['knieR'] - 3.0, 0.70, 0.95)
    p = tg_kb(tg_arm_up(at(z)))
    if left_arm == 'sacrum':
        p = hand_on_sacrum(p)
    p = turned(p, WM_TURN)
    c = _hip_mid(p)
    w = [-shift * s45, shift * c45]                    # Becken in der Ansicht nach rechts hinten
    p['dx'] += w[0] - c[0]
    p['dy'] += w[1] - c[1]
    return tg_kb(p)


# ---------- #2102 Kettlebell-Windmill für Fortgeschrittene ----------
_AW_A = windmill(0.0, 0.0, 0.0, 'sacrum')
_AW_B = windmill(80.0, 55.0, 0.10, 'sacrum', head=60.0, tilt=-15.0)
mv('ex-advanced-kettlebell-windmill', {'A': _AW_A, 'B': _AW_B},
   ('Kettlebell 16 kg mit gestrecktem rechtem Arm senkrecht über der Schulter, Kugel auf dem Unterarm; Füße 40 cm '
    'auseinander, beide 45° nach links gedreht; linke Hand auf dem Rücken (Handrücken am Kreuzbein).',
    {'B': 'Unten: Becken 15 cm nach rechts hinten, Rumpf aus der Hüfte nach links unten, Brust aufgedreht; rechter Arm '
          'senkrecht, Kettlebell senkrecht abgesenkt; rechtes Knie gestreckt.'},
    'Rechter Arm gestreckt und senkrecht, linke Hand auf dem Rücken.',
    'Füße flach am Boden.'),
   [['A', 'B', s(2.5)], ['B', 'B', s(1.0)], ['B', 'A', s(2.5)]],
   {'cam': [0.0, -3.6, 1.20], 'target': [0.0, 0.0, 1.00], 'lens': 36},
   props=kb_rack_props('R', KB_COLOR),
   soll={'A': {'knieR': (2, 3), 'ellbogenR': (0, 3)}, 'B': {'knieR': (2, 3), 'ellbogenR': (0, 3)}})
