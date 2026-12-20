"""Neubau nach den Bewegungsabläufen (Epic #1861), Muster anti_extension. Je Übung eine Bewegung a-<slug> nach
docs/bewegungsablaeufe/anti_extension/<slug>.md; SOLL hält die Werte der Beschreibung fest, bauen.py misst nach.
"""
import math

import geraete as G
from ablauf_carry import _arm_len, _norm, arm_exact
from ablauf_lib import ROOT0, body, dir_to, joint, s

M = {}
SPEC = {}
SOLL = {}


def mv(slug, poses, spec, seq, cam, props=(), ground='none', soll=None):
    mid = 'a-' + slug[3:]
    M[mid] = dict(cam, anchor=ROOT0, ground=ground, hold='none', props=list(props), poses=poses, seq=seq, slug=slug)
    SPEC[mid] = {'start': spec[0], 'pose': spec[1], 'ruhig': spec[2], 'boden': spec[3]}
    SOLL[mid] = soll or {}


# ---------- Kniestand mit Händen am Gerät ----------
# Knie (Gelenk 6 cm über der Matte) fest bei y_vorn 0, hüftbreit; Schienbeine nach hinten, Zehen aufgestellt.
KN_Z = 0.06
KN_X = 0.10
THIGH = 0.449
TUCK_SHIN = [0.0, 1.0, 0.10]          # Schienbein steigt nach hinten leicht an (Zehen aufgestellt)
TUCK_FOOT = [0.0, -0.45, -0.89]       # Fuß vom Sprunggelenk schräg nach vorn unten auf die Zehen


def kneel(a, b, head=None):
    """Oberschenkel a Grad aus der Senkrechten nach vorn, Rumpf b Grad vorgeneigt."""
    r = math.radians(a)
    hip = (0.0, -THIGH * math.sin(r), KN_Z + THIGH * math.cos(r))
    p = body(hip, b, head=b if head is None else head)
    for side, sx in (('L', 1), ('R', -1)):
        h = joint(p, 'thigh' + side)
        p['thigh' + side] = dir_to('thigh' + side, [sx * KN_X - h[0], -h[1], KN_Z - h[2]])
        p['shin' + side] = dir_to('shin' + side, TUCK_SHIN)
        p['foot' + side] = dir_to('foot' + side, TUCK_FOOT)
    return p


def straight_to(p, z, hx, fwd=None):
    """Beide Arme gestreckt zu Griffen bei x ±hx, Höhe z; fwd = y_vorn der Griffe (sonst senkrecht unter der Schulter
    so weit vorn, wie die Armlänge reicht). Gibt Pose und y_vorn zurück."""
    S = joint(p, 'upperarmR')
    r = _arm_len('R') - 1e-4
    if fwd is None:
        dx = hx - abs(S[0])
        fwd = -S[1] + math.sqrt(max(0.0, r * r - dx * dx - (S[2] - z) ** 2))
    for side, sx in (('L', 1), ('R', -1)):
        p = arm_exact(p, side, [sx * hx, -fwd, z], [sx * 1.0, 0.0, 0.3])
    return p, fwd


# ---------- #2019 Bauchrad Rollout ----------
AW_AXLE = 0.09
AW_HX = 0.11                          # Griffmitte 11 cm neben der Mitte


def aw_pose(a, b, head=None):
    p, y = straight_to(kneel(a, b, head), AW_AXLE, AW_HX)
    return dict(p, AWx=0.0, AWy=-y, AWz=AW_AXLE)


def aw_start(solve=False):
    """Rumpfneigung, bei der die gestreckten Arme senkrecht zum Rad unter den Schultern reichen."""
    if not solve:
        return AW_B0
    lo, hi = 30.0, 89.0
    for _ in range(40):
        m = (lo + hi) / 2
        S = joint(kneel(0, m), 'upperarmR')
        lo, hi = (m, hi) if S[2] - AW_AXLE > math.sqrt((_arm_len('R') - 1e-4) ** 2 - (AW_HX - abs(S[0])) ** 2) else (lo, m)
    return (lo + hi) / 2


def aw_end(solve=False):
    """Brett von den Knien zu den Schultern, Schultern 22 cm hoch."""
    if not solve:
        return AW_T1
    lo, hi = 60.0, 89.0
    for _ in range(40):
        m = (lo + hi) / 2
        lo, hi = (m, hi) if joint(kneel(m, m), 'upperarmR')[2] > 0.22 else (lo, m)
    return (lo + hi) / 2


AW_B0, AW_T1 = 64.76, 78.55       # aw_start(True), aw_end(True)


def abwheel():
    b0, t1 = aw_start(), aw_end()
    out = {}
    for i, f in enumerate((0.0, 0.25, 0.5, 0.75, 1.0)):
        a, b = t1 * f, b0 + (t1 - b0) * f
        out['P%d' % i] = aw_pose(a, b, head=b - 10 + 10 * f)
    return out


def _there_and_back(n, out, hold, back):
    seq = [['P%d' % i, 'P%d' % (i + 1), out] for i in range(n - 1)] + [['P%d' % (n - 1), 'P%d' % (n - 1), hold]]
    return seq + [['P%d' % i, 'P%d' % (i - 1), back] for i in range(n - 1, 0, -1)]


mv('ex-abwheel', abwheel(),
   ('Kniestand auf der Matte (Knie hüftbreit, Zehen aufgestellt), Bauchroller (Ø 18 cm) in beiden Händen am Boden '
    'unter den Schultern.',
    {'P0': 'Oberschenkel senkrecht, Hüfte 65° gebeugt, Rücken leicht gerundet; Arme gestreckt senkrecht, Schultern '
           '70 cm hoch.',
     'P2': 'Das Rad rollt geradeaus nach vorn, Hüfte und Schultern öffnen sich, Arme bleiben gestreckt.',
     'P4': 'Körper als Brett von den Knien zu den Händen: Hüfte gestreckt, Schultern 22 cm hoch, Rad 106 cm weiter '
           'vorn; kurz halten, dann zurückrollen.'},
    'Arme gestreckt, Knie am Boden, Becken ohne Durchhängen.',
    'Knie und Zehen auf der Matte, Rad am Boden.'),
   _there_and_back(5, 15, 12, 12),
   {'cam': [-2.8, -0.75, 0.40], 'target': [0.0, -0.75, 0.32], 'lens': 32},
   props=[G.matte((0.0, -0.55), laengs='y')] + G.bauchroller('AW'),
   soll={'P0': {'huefteR': (65, 4), 'ellbogenR': (0, 3), 'schulterR': (None, None, 70)},
         'P4': {'huefteR': (7, 4), 'ellbogenR': (0, 3), 'schulterR': (None, None, 22)}})


# ---------- Rollout allgemein (Kniestand, gestreckte Arme, Gerät rollt) ----------
def rollout_start(axle, hx):
    lo, hi = 20.0, 89.0
    for _ in range(40):
        m = (lo + hi) / 2
        S = joint(kneel(0, m), 'upperarmR')
        lo, hi = (m, hi) if S[2] - axle > math.sqrt((_arm_len('R') - 1e-4) ** 2 - (hx - abs(S[0])) ** 2) else (lo, m)
    return (lo + hi) / 2


def rollout_end(sh_z):
    lo, hi = 50.0, 89.9
    for _ in range(40):
        m = (lo + hi) / 2
        lo, hi = (m, hi) if joint(kneel(m, m), 'upperarmR')[2] > sh_z else (lo, m)
    return (lo + hi) / 2


def rollout(axle, hx, sh_end, pt, n=5):
    b0, t1 = rollout_start(axle, hx), rollout_end(sh_end)
    out = {}
    for i in range(n):
        f = i / (n - 1)
        a, b = t1 * f, b0 + (t1 - b0) * f
        p, y = straight_to(kneel(a, b, head=b - 10 + 10 * f), axle, hx)
        out['P%d' % i] = dict(p, **{pt + 'x': 0.0, pt + 'y': -y, pt + 'z': axle})
    return out


# ---------- #2020 Langhantel-Rollout auf Knien ----------
BB_AXLE = 0.115                       # je eine 5-kg-Scheibe Ø 23 cm


mv('ex-barbell-ab-rollout-on-knees', rollout(BB_AXLE, 0.225, 0.25, 'BB'),
   ('Kniestand auf der Matte (Knie hüftbreit, Zehen aufgestellt), Langhantel mit je einer 5-kg-Scheibe (Ø 23 cm) unter '
    'den Schultern, Hände 45 cm im Obergriff.',
    {'P0': 'Oberschenkel senkrecht, Hüfte 65° gebeugt, Rücken leicht gerundet; Arme gestreckt senkrecht, Schultern '
           '72 cm hoch, Blick zur Stange.',
     'P2': 'Die Stange rollt geradeaus nach vorn, Hüfte und Schultern öffnen sich.',
     'P4': 'Körper gestreckt von den Knien zu den Händen, Schultern 25 cm über der Matte, Stange 106 cm weiter vorn; '
           '1 s halten, dann zurück.'},
    'Arme gestreckt, Knie, Becken ohne Durchhängen.',
    'Knie und Zehen auf der Matte, Scheiben am Boden.'),
   _there_and_back(5, 15, 24, 12),
   {'cam': [-2.8, -0.75, 0.40], 'target': [0.0, -0.75, 0.32], 'lens': 32},
   props=[G.matte((0.0, -0.55), laengs='y')] + G.langhantel('BB'),
   soll={'P0': {'huefteR': (65, 4), 'ellbogenR': (0, 3), 'schulterR': (None, None, 72)},
         'P4': {'huefteR': (6, 4), 'ellbogenR': (0, 3), 'schulterR': (None, None, 25)}})
