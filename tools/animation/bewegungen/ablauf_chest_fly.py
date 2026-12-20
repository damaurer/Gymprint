"""Neubau nach den Bewegungsabläufen (Epic #1861), Muster chest_fly. Je Übung eine Bewegung a-<slug> nach
docs/bewegungsablaeufe/chest_fly/<slug>.md; SOLL hält die Werte der Beschreibung fest, bauen.py misst nach.
"""
import math

import geraete as G
from ablauf_lib import ROOT0, ankle_to, body, carried, dir_to, joint, on, s
from lib import _blen, _skeleton, _two_bone

M = {}
SPEC = {}
SOLL = {}


def mv(slug, poses, spec, seq, cam, props=(), ground='clamp', soll=None):
    mid = 'a-' + slug[3:]
    M[mid] = dict(cam, anchor=ROOT0, ground=ground, hold='none', props=list(props), poses=poses, seq=seq, slug=slug)
    SPEC[mid] = {'start': spec[0], 'pose': spec[1], 'ruhig': spec[2], 'boden': spec[3]}
    SOLL[mid] = soll or {}


def _norm(v):
    n = math.sqrt(sum(c * c for c in v))
    return [c / n for c in v]


def reach_len(side, elbow):
    """Abstand Schultergelenk–Griffmitte bei Ellbogenwinkel elbow (Hand in Verlängerung des Unterarms)."""
    l1, l2 = _blen('upperarm' + side), _blen('forearm' + side) + 0.45 * _blen('hand' + side)
    e = math.radians(elbow)
    return math.sqrt(l1 * l1 + l2 * l2 + 2 * l1 * l2 * math.cos(e))


def fly_arm(p, side, d, elbow, pole, hand=None):
    """Arm mit festem Ellbogenwinkel: Griffmitte in Richtung d (Welt) vom Schultergelenk, Ellbogen zeigt Richtung pole;
    Knochenrichtungen exakt (dir_to). hand: Richtung der Hand, sonst in Verlängerung des Unterarms."""
    S = joint(p, 'upperarm' + side)
    l1, l2 = _blen('upperarm' + side), _blen('forearm' + side) + 0.45 * _blen('hand' + side)
    d = _norm(d)
    r = reach_len(side, elbow)
    T = [S[i] + d[i] * r for i in range(3)]
    E, W = _two_bone(S, T, l1, l2, list(pole))
    fd = [W[i] - E[i] for i in range(3)]
    return dict(p, **{'upperarm' + side: dir_to('upperarm' + side, [E[i] - S[i] for i in range(3)]),
                      'forearm' + side: dir_to('forearm' + side, fd),
                      'hand' + side: dir_to('hand' + side, hand or fd)})


def trunk(lean):
    """Richtungen des Rumpfs bei Neigung lean (vorn +): (oben, vorn aus der Brust) in Weltkoordinaten (y hinten +)."""
    a = math.radians(lean)
    return [0.0, -math.sin(a), math.cos(a)], [0.0, -math.cos(a), -math.sin(a)]


def stand(lean, feet, knee, hip_y=0.0, knee_leg='R'):
    """Stand mit Rumpfneigung lean; feet = {Seite: (x, hinten)} Sprunggelenke auf 8,8 cm; die Hüfthöhe ergibt
    Kniewinkel knee am Bein knee_leg (das andere Bein folgt)."""
    import messung
    lo, hi = 0.70, 0.98
    for _ in range(40):
        z = (lo + hi) / 2
        p = body((0.0, hip_y, z), lean, head=lean)
        for side, (x, y) in feet.items():
            p = ankle_to(p, side, [x, y, 0.088], pole=(0.0, -1.0, 0.0))
            p['foot' + side] = dir_to('foot' + side, [0.0, -math.cos(math.radians(8.5)), -math.sin(math.radians(8.5))])
        k = messung.winkel(p, ROOT0)[0]['knie' + knee_leg]
        if k > knee:
            lo = z
        else:
            hi = z
    return p


def d_griff(side):
    """Einhandgriff (D-Griff): Griffrolle Ø 32 mm, 12 cm, quer in der Faust (Achse der Hand von Zeigefinger zu kleinem
    Finger), geht starr mit der Hand."""
    sk = _skeleton()['hand' + side]
    h = [sk['m'][i][3] for i in range(3)]
    g = [h[i] + 0.45 * (sk['tail'][i] - h[i]) for i in range(3)]
    ax = [sk['m'][i][2] for i in range(3)]
    a = [g[i] - 0.06 * ax[i] for i in range(3)]
    b = [g[i] + 0.06 * ax[i] for i in range(3)]
    return {'t': 'line', 'from': on('hand' + side, a), 'to': on('hand' + side, b), 'r': 0.016, 'color': '#2A2E37'}


def griff_punkt(p, side):
    import messung
    return messung.winkel(p, ROOT0)[1]['griff' + side]


def cable_props(pa, rolle_z, rolle_y, last=4):
    """Doppelkabelzug mit Seilen zu beiden Griffen; Seillängen der Ausgangslage aus Pose pa."""
    import messung
    pt = messung.winkel(pa, ROOT0)[1]
    l0 = []
    for side, sx in (('L', 1), ('R', -1)):
        g = pt['griff' + side]
        gw = [g[0] / 100, -g[1] / 100, g[2] / 100]
        l0.append(round(math.dist(gw, [sx * 1.475, rolle_y, rolle_z]), 4))
    return G.doppelkabelzug(rolle_z, rolle_y, ('handL', 'handR'), l0, last=last) + [d_griff('L'), d_griff('R')]


# ---------- ex-bent-over-cable-flye (#1972): Rollen 210 cm, Rumpf 45° vor, Hände treffen sich unter den Schultern ----------
BO_LEAN = 45.0
BO_ROLLE_Y = 0.40                   # Füße 40 cm vor der Rollenlinie (Sprunggelenke unter der Hüfte bei hinten 0)


def bent_over(t):
    """t = 0: Arme seitlich senkrecht zum Rumpf (waagerecht nach außen); t = 1: Hände 60 cm unter den Schultern,
    3 cm auseinander. Dazwischen Viertelkreis um die Schulter."""
    p = stand(BO_LEAN, {'L': (0.10, 0.0), 'R': (-0.10, 0.0)}, 15)
    up, fw = trunk(BO_LEAN)
    pole = [-c for c in fw]
    for side, sx in (('L', 1), ('R', -1)):
        S = joint(p, 'upperarm' + side)
        dx = sx * 0.015 - S[0]
        d1 = _norm([dx, 0.0, -math.sqrt(reach_len(side, 20) ** 2 - dx * dx)])
        d0 = [sx * 1.0, 0.0, 0.0]
        a = math.acos(max(-1.0, min(1.0, sum(d0[i] * d1[i] for i in range(3)))))
        w = t * a
        dd = [(math.sin(a - w) * d0[i] + math.sin(w) * d1[i]) / math.sin(a) for i in range(3)]
        p = fly_arm(p, side, dd, 20, pole)
    return p


bo_a, bo_b = bent_over(0), bent_over(1)
mv('ex-bent-over-cable-flye', {'A': bo_a, 'B': bo_b},
   ('Zwischen zwei Kabeltürmen (Rollen 210 cm, Einhandgriffe, je 10 kg): Füße hüftbreit 40 cm vor der Rollenlinie, '
    'Knie 15°; Rumpf 45° aus der Hüfte vorgeneigt, Wirbelsäule neutral, Kopf in Verlängerung; Arme seitlich '
    'ausgebreitet senkrecht zum Rumpf, Ellbogen 20°, Handflächen nach unten.',
    {'A': 'Arme waagerecht zur Seite, Hände je 60 cm neben den Schultern.',
     'B': 'Hände treffen sich 58 cm unter den Schultern, 3 cm Abstand; 0,5 s gehalten.'},
    'Rumpfneigung 45°, Beine, Ellbogen 20°.', 'Füße flach am Boden.'),
   seq=[['A', 'B', s(1.3)], ['B', 'B', s(0.5)], ['B', 'A', s(2.2)]],
   cam={'cam': [-2.3, -2.8, 1.20], 'target': [0.0, -0.15, 1.05], 'lens': 32}, ground='none',
   props=cable_props(bo_a, 2.10, BO_ROLLE_Y, last=2),
   soll={'A': {'knieR': (15, 2), 'knieL': (15, 3), 'rumpf': (45, 2), 'ellbogenR': (20, 2), 'ellbogenL': (20, 2)},
         'B': {'rumpf': (45, 2), 'ellbogenR': (20, 2), 'ellbogenL': (20, 2)},
         'Weg': {'schulterR': ('A', 'B', (0, 0, 0)), 'griffR': ('A', 'B', (75, 0, -58))}})
