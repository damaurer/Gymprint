"""Neubau nach den Bewegungsabläufen (Epic #1861), Muster core_flexion. Je Übung eine Bewegung a-<slug> nach
docs/bewegungsablaeufe/core_flexion/<slug>.md; SOLL hält die Werte der Beschreibung fest, bauen.py misst nach.
"""
import math

import geraete as G
from ablauf_lib import ROOT0, joint

M = {}
SPEC = {}
SOLL = {}


def mv(slug, poses, spec, seq, cam, props=(), ground='none', soll=None):
    mid = 'a-' + slug[3:]
    M[mid] = dict(cam, anchor=ROOT0, ground=ground, hold='none', props=list(props), poses=poses, seq=seq, slug=slug)
    SPEC[mid] = {'start': spec[0], 'pose': spec[1], 'ruhig': spec[2], 'boden': spec[3]}
    SOLL[mid] = soll or {}


def timed(keys, end):
    """[(Bild, Name, Pose)] → (Posen, [(Name, Dauer)])."""
    out = [(n, (keys[i + 1][0] if i + 1 < len(keys) else end) - f, p) for i, (f, n, p) in enumerate(keys)]
    return {n: p for n, _, p in out}, [(n, d) for n, d, _ in out]


def seq_of(keys):
    """[(Name, Bilder bis zur nächsten)] → Folge als Schleife."""
    return [[k, keys[(i + 1) % len(keys)][0], f] for i, (k, f) in enumerate(keys)]


# ---------- Rückenlage und Aufrollen ----------
# Rückenlage wie ablauf_jump.su_body (ablauf_knee_flexion.supine: Kopf +y, Füße −y), Knie 90°, Füße flach. cf_curl hebt
# den Rumpf um die Hüftgelenke (theta, Lende bis Brust starr) und beugt die Brustwirbelsäule um thor (Drehung von Brust,
# Hals, Kopf, Schultergürtel und Armen um die Querachse am Brustansatz).
UPPER = ['chest', 'upperchest', 'neck', 'head'] + [b + s for s in 'LR' for b in ('clav', 'upperarm', 'forearm', 'hand')]


def cf_base(knee=90.0):
    from ablauf_knee_flexion import supine, shin_to_floor, _bis, _knee
    beta = _bis(lambda b: _knee(shin_to_floor(supine(0, b), 0.088, -8.5)) - knee, 20.0, 75.0)
    return shin_to_floor(supine(0, beta), 0.088, -8.5)


def cf_sit(base, theta, head=0.0):
    from lib import tilt
    from ablauf_lib import body
    hb = [(joint(base, 'thighL')[i] + joint(base, 'thighR')[i]) / 2 for i in range(3)]
    p = body((0.0, 0.0, 0.9), theta, head=theta + head)
    p = dict(tilt(p, gx=-90), dx=0.0, dy=0.0, dz=0.0)
    h = [(joint(p, 'thighL')[i] + joint(p, 'thighR')[i]) / 2 for i in range(3)]
    p = dict(p, dx=hb[0] - h[0], dy=hb[1] - h[1], dz=hb[2] - h[2])
    for b in ('thigh', 'shin', 'foot'):
        for sd in 'LR':
            p[b + sd] = base[b + sd]
    for sd in 'LR':
        for b in ('upperarm', 'forearm', 'hand'):
            p[b + sd] = base[b + sd]
    return p


def cf_curl(base, theta, thor, head=0.0):
    from ablauf_lib import turn
    p = cf_sit(base, theta, head)
    return turn(p, UPPER, thor, 'x') if thor else p


def temples(p):
    """Fingerspitzen an den Schläfen, Ellbogen seitlich."""
    from ablauf_lib import hand_to
    from lib import fk
    f = fk(p, ROOT0)
    h0, h1 = f['head']
    u = [h1[i] - h0[i] for i in range(3)]
    for sd, sx in (('L', 1), ('R', -1)):
        t = [h0[i] + 0.45 * u[i] for i in range(3)]
        t[0] += sx * 0.11
        p = hand_to(p, sd, t, [sx * 1.0, 0.0, 0.0])
    return p


def foot_roll(base, r=0.075):
    """Feste Fußrolle über dem Rist: Polsterrolle Ø 15 cm quer, Unterkante 10 cm über dem Boden, Ständer außen."""
    a = joint(base, 'footR')
    y, z = a[1] - 0.07, 0.10 + r
    out = [G.rohr([-0.25, y, z], [0.25, y, z], r, G.POLSTER)]
    for sx in (1, -1):
        out.append(G.rohr([sx * 0.27, y, z], [sx * 0.27, y, 0.0], 0.02, G.SCHWARZ, 0.3))
        out.append(G.quader(sx * 0.27 - 0.04, sx * 0.27 + 0.04, y - 0.15, y + 0.15, 0.0, 0.02, G.SCHWARZ))
    return out


def mat(base):
    return G.matte((0.0, joint(base, 'thighR')[1] + 0.05), 'y')


# ---------- #2399 3/4-Sit-up ----------
# Füße unter der Rolle, Hände an den Schläfen. Brustwirbelsäule rollt zuerst ein (35°), dann hebt der Rumpf um die
# Hüftgelenke bis zur Linie Hüfte–Schulter 50° (Schultergelenke 9 → 45 cm, Hüfte 41 → 90°). 1,2 s auf, 0,2 s oben,
# 1,4 s ab.
SU_UP = 32.0


def su34_poses():
    base = cf_base()

    def at(th, tr):
        return temples(cf_curl(base, round(th, 3), round(tr, 3)))
    keys = []
    for f in (0, 5, 10, 15, 20, 25):
        e = 0.5 - 0.5 * math.cos(math.pi * f / 29)
        keys.append((f, 'A' if f == 0 else 'U%d' % f, at(SU_UP * e, 35.0 * min(1.0, f / 10.0))))
    keys.append((29, 'O', at(SU_UP, 35.0)))
    keys.append((34, 'O2', at(SU_UP, 35.0)))
    for f in (41, 48, 55, 61):
        e = 0.5 + 0.5 * math.cos(math.pi * (f - 34) / 33)
        keys.append((f, 'D%d' % f, at(SU_UP * e, 35.0 * min(1.0, (67 - f) / 10.0))))
    return timed(keys, 67), base


(_SU34, _SU34_KEYS), _SU34_B = su34_poses()
mv('ex-3-4-sit-up', _SU34,
   ('Rückenlage auf der Matte, Knie 90°, Füße unter einer festen Rolle; Fingerspitzen an den Schläfen, Ellbogen '
    'seitlich.',
    {'U10': 'Brustwirbelsäule rollt ein (35°), Kopf und Schultern lösen sich.',
     'O': 'Oben: Rumpf 50° gegen den Boden, Hüfte 90° gebeugt, Schultergelenke 45 cm hoch.',
     'D48': 'Langsam ablegen, Wirbel für Wirbel.'},
    'Füße, Gesäß.',
    'Ganz aufsitzen.'),
   seq_of(_SU34_KEYS),
   {'cam': [-3.4, -0.1, 0.60], 'target': [0.0, -0.1, 0.35], 'lens': 35},
   props=[mat(_SU34_B)] + foot_roll(_SU34_B), ground='floor',
   soll={'O': {'huefteR': (90, 4), 'knieR': (90, 2)}})
