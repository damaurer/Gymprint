"""Neubau nach den Bewegungsabläufen (Epic #1861), Muster lunge. Je Übung eine Bewegung a-<slug> nach
docs/bewegungsablaeufe/lunge/<slug>.md; SOLL hält die Werte der Beschreibung fest, bauen.py misst nach.
"""
import math

from ablauf_lib import BECKENKAMM, ROOT0, ankle_to, body, dir_to, hand_body, joint, s

M = {}
SPEC = {}
SOLL = {}


def mv(slug, poses, spec, seq, cam, props=(), ground='none', soll=None):
    mid = 'a-' + slug[3:]
    M[mid] = dict(cam, anchor=ROOT0, ground=ground, hold='none', props=list(props), poses=poses, seq=seq, slug=slug)
    SPEC[mid] = {'start': spec[0], 'pose': spec[1], 'ruhig': spec[2], 'boden': spec[3]}
    SOLL[mid] = soll or {}


# ---------- Ausfallschritt rückwärts (Grundform) ----------
# Modell: Sprunggelenke im Stand 8,8 cm, Bein 84,9 cm → Hüftgelenke 93,7 cm. Unten steht das vordere Schienbein
# senkrecht (Knie 90°, Oberschenkel waagerecht): Hüftgelenke 49 cm, 45 cm hinter dem vorderen Sprunggelenk. Das hintere
# Knie bleibt 5 cm über dem Boden (Kniegelenk 11 cm, auf der Matte läge es bei 6 cm): der hintere Oberschenkel zeigt
# 32° schräg nach hinten unten. Hinterer Fuß auf dem Ballen (Zehengelenk 4,6 cm, Fuß 60° steil).
LG_X = 0.09            # Sprunggelenke neben der Mitte (hüftbreit)
LG_ANK = 0.088
LG_KNEE_BACK = 0.11
LG_BALL = 0.046
LG_FOOT_DEG = 60.0
LG_THIGH = 0.449
LG_SHIN = 0.402
LG_R = 0.18
LG_STAND = 0.939       # Hüftgelenke im Stand (Knie 2°)
FOOT_STAND = [0.0, -math.cos(math.radians(8.5)), -math.sin(math.radians(8.5))]


def _foot_back():
    a = math.radians(LG_FOOT_DEG)
    return [0.0, -math.cos(a), -math.sin(a)]


def lg_bottom_geo(front='L'):
    """Lage unten: Hüftmitte (y hinter dem vorderen Sprunggelenk, z), hinteres Sprunggelenk (y, z)."""
    hip_z = LG_ANK + LG_SHIN
    hip_y = LG_THIGH
    drop = hip_z - LG_KNEE_BACK
    knee_y = hip_y + math.sqrt(LG_THIGH ** 2 - drop ** 2)
    fa = math.radians(LG_FOOT_DEG)
    ank_z = LG_BALL + 0.173 * math.sin(fa)
    ank_y = knee_y + math.sqrt(LG_SHIN ** 2 - (ank_z - LG_KNEE_BACK) ** 2)
    return hip_y, hip_z, ank_y, ank_z


def lg_pose(hip, front='L', back=None, hands=True, exact=False):
    """Aufrecht, Hüftmitte bei hip = (y, z); vorderes Sprunggelenk am Startplatz (y 0), hinteres bei back = (y, z)
    auf dem Ballen (None = neben dem vorderen, Fuß flach)."""
    sf = 1 if front == 'L' else -1
    rear = 'R' if front == 'L' else 'L'
    p = body((0.0, hip[0], hip[1]), 0, head=0)
    if exact:
        # Oberschenkel waagerecht nach vorn, Schienbein senkrecht; Pose so verschieben, dass das Sprunggelenk am Platz steht
        h = joint(p, 'thigh' + front)
        out = sf * LG_X - h[0]
        p['thigh' + front] = dir_to('thigh' + front, [out, -math.sqrt(LG_THIGH ** 2 - out * out), 0.0])
        p['shin' + front] = dir_to('shin' + front, [0.0, 0.0, -1.0])
        a = joint(p, 'foot' + front)
        for k, t in (('dx', sf * LG_X - a[0]), ('dy', -a[1]), ('dz', LG_ANK - a[2])):
            p[k] += t
    else:
        p = ankle_to(p, front, [sf * LG_X, 0.0, LG_ANK], pole=(0.0, -1.0, 0.0))
    p['foot' + front] = dir_to('foot' + front, FOOT_STAND)
    if back is None:
        p = ankle_to(p, rear, [-sf * LG_X, 0.0, LG_ANK], pole=(0.0, -1.0, 0.0))
        p['foot' + rear] = dir_to('foot' + rear, FOOT_STAND)
    else:
        p = ankle_to(p, rear, [-sf * LG_X, back[0], back[1]], pole=(0.0, -1.0, -0.3))
        p['foot' + rear] = dir_to('foot' + rear, _foot_back())
    if hands:
        p = hand_body(p, 'L', *BECKENKAMM)
        p = hand_body(p, 'R', *BECKENKAMM)
    return p


def _leg_reach(front, back, hip_y, reach=0.845):
    """Hüfthöhe, bei der das hintere Bein (fast gestreckt) den Ballen erreicht."""
    sf = 1 if front == 'L' else -1
    hx = -sf * 0.072
    dx, dy = -sf * LG_X - hx, back[0] - hip_y
    return back[1] + math.sqrt(reach ** 2 - dx * dx - dy * dy)


def lg_poses(front='L'):
    """Stand, Schritt aufgesetzt (Ballen hinten, Hüfte etwas zurück), unten."""
    hy, hz, by, bz = lg_bottom_geo(front)
    back = (by, bz)               # Weltlage: vorderes Sprunggelenk bleibt bei y 0, Hüfte geht hy zurück
    stand = lg_pose((0.0, LG_STAND), front)
    step = lg_pose((hy, _leg_reach(front, back, hy)), front, back)
    air = lg_pose((0.5 * hy, 0.5 * (LG_STAND + step['dz'] - LG_R)), front, (0.55 * back[0], 0.16))
    rear = 'R' if front == 'L' else 'L'
    air['foot' + rear] = dir_to('foot' + rear, [0.0, -math.cos(math.radians(25)), -math.sin(math.radians(25))])
    low = lg_pose((hy, hz), front, back, exact=True)
    return stand, air, step, low, back


def lg_seq(names, t_step=0.5, t_down=0.8, t_up=0.9):
    """Folge für eine Seite: Stand → Schritt (über air) → unten → Schritt → Stand."""
    a, air, step, low = names
    up1 = s(t_up) * 2 // 5
    return [[a, step, s(t_step), [air]], [step, low, s(t_down)], [low, step, up1], [step, a, s(t_up) - up1, [air]]]


# ---------- #2054 Ausfallschritte rückwärts im Wechsel ----------
_A_L = lg_poses('L')      # rechter Fuß hinten
_A_R = lg_poses('R')      # linker Fuß hinten
mv('ex-alternate-back-lunges',
   {'A': _A_L[0], 'VR': _A_L[1], 'TR': _A_L[2], 'BR': _A_L[3], 'VL': _A_R[1], 'TL': _A_R[2], 'BL': _A_R[3]},
   ('Stand hüftbreit, Hände an den Hüften, Rumpf aufrecht.',
    {'TR': 'Rechter Fuß 108 cm zurück auf dem Ballen (Sprunggelenk), Becken 76 cm.',
     'BR': 'Unten: linkes Knie 90° senkrecht über dem Sprunggelenk, Becken 49 cm, rechtes Knie 5 cm über dem Boden '
           '(Gelenk 11 cm).',
     'BL': 'Gespiegelt: linkes Bein hinten.'},
    'Rumpf senkrecht, Hände an den Hüften, vorderer Fuß.',
    'Vorderer Fuß flach, hinterer auf dem Ballen.'),
   lg_seq(('A', 'VR', 'TR', 'BR')) + lg_seq(('A', 'VL', 'TL', 'BL')),
   {'cam': [-3.6, 0.30, 0.90], 'target': [0.0, 0.30, 0.65], 'lens': 52},
   soll={'BR': {'knieL': (90, 2), 'rumpf': (0, 2), 'becken': (None, None, 49), 'knieR': (70, 3)},
         'BL': {'knieR': (90, 2), 'rumpf': (0, 2), 'becken': (None, None, 49)},
         'A': {'knieL': (0, 3), 'knieR': (0, 3)}})
