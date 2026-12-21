"""Neubau nach den Bewegungsabläufen (Epic #1861), Muster jump. Je Übung eine Bewegung a-<slug> nach
docs/bewegungsablaeufe/jump/<slug>.md; SOLL hält die Werte der Beschreibung fest, bauen.py misst nach.
"""
import math

from ablauf_gang import gs_pose, shift
from ablauf_lib import ROOT0

M = {}
SPEC = {}
SOLL = {}
G = 9.81
FPS = 24.0


def mv(slug, poses, spec, seq, cam, props=(), ground='none', soll=None):
    mid = 'a-' + slug[3:]
    M[mid] = dict(cam, anchor=ROOT0, ground=ground, hold='none', props=list(props), poses=poses, seq=seq, slug=slug)
    SPEC[mid] = {'start': spec[0], 'pose': spec[1], 'ruhig': spec[2], 'boden': spec[3]}
    SOLL[mid] = soll or {}


def _o(side):
    return 'L' if side == 'R' else 'R'


def _bisect(f, lo, hi, n=40):
    flo = f(lo)
    for _ in range(n):
        m = (lo + hi) / 2
        fm = f(m)
        if (fm > 0) == (flo > 0):
            lo, flo = m, fm
        else:
            hi = m
    return (lo + hi) / 2


def knee_at(build, knee, side, lo=0.60, hi=1.05):
    """Beckenhöhe, bei der das Knie side den Winkel knee hat; liefert (Pose, Höhe)."""
    import messung
    z = _bisect(lambda z_: messung.winkel(build(z_), ROOT0)[0]['knie' + side] - knee, lo, hi)
    return build(z), z


def ballistic(z0, z1, frames):
    """Beckenhöhe im Flug: von z0 nach z1 in frames Bildern; liefert z(Bild) und den Scheitel."""
    t1 = frames / FPS
    vz = (z1 - z0 + G * t1 * t1 / 2) / t1
    return (lambda f: z0 + vz * f / FPS - G * (f / FPS) ** 2 / 2), z0 + vz * vz / (2 * G)


# Mitlaufende Ansicht (nur längs y): das Becken bleibt vorn-hinten am Platz, Querstriche an der Linie gleiten zurück.
JM_N, JM_D = 6, 1.05


def follow_y(p, hy):
    q = dict(p, dy=p['dy'] - hy)
    for i in range(JM_N):
        y = (i * JM_D - hy) % (JM_N * JM_D) - JM_N * JM_D / 2
        z = 0.0 if -2.6 < y < 1.5 else -0.30
        q.update({'JM%dax' % i: -0.15, 'JM%day' % i: y, 'JM%daz' % i: z,
                  'JM%dbx' % i: 0.15, 'JM%dby' % i: y, 'JM%dbz' % i: z})
    return q


def line_props(color='#C8CCD4'):
    import geraete as G_
    return ([G_.rohr([0.0, -3.2, 0.0], [0.0, 1.6, 0.0], 0.02, color)] +
            [G_.rohr('p:JM%da' % i, 'p:JM%db' % i, 0.02, color) for i in range(JM_N)])


# ---------- #2198 Diagonale Wechselsprünge ----------
# Füße landen abwechselnd 105 cm vor und 105 cm seitlich des vorigen (Sprung 150 cm, 45°), je 52,5 cm links und rechts
# der Linie. Je Sprung 19 Bilder (0,79 s): Stütz 10 Bilder (Aufsatz auf dem Ballen 22 cm vor und 25 cm außen neben dem
# Becken, Knie 15°; nach 4 Bildern Knie 40°, Fuß unter der Hüfte; Abdruck: Bein gestreckt, Ferse hoch, Fuß 25 cm
# hinter dem Becken, freies Knie vor bis Hüfte 90°), Flug 9 Bilder (0,375 s)
# mit Becken bis 110 cm.
DB_STEP = 1.05
DB_T, DB_A, DB_P = (-0.22, 0.25, 15.0), (-0.05, 0.15, 40.0), (0.25, 0.22, 8.0)   # (Fuß y, außen, Knie)
DB_FR = (4, 6, 3, 2, 2, 2)          # T→A, A→P, P→F1, F1→F2, F2→F3, F3→T
DB_LEAN = 5.0
DB_ARMS = {'f': (40.0, 90.0), 'b': (-45.0, 70.0), 'n': (5.0, 80.0)}


def db_stance(sd, key):
    """Stützpose relativ zum Becken (Becken bei x 0, y 0); key T, A, P."""
    o = _o(sd)
    y, out, knee = {'T': DB_T, 'A': DB_A, 'P': DB_P}[key]
    heel = {'T': 0.03, 'A': 0.0, 'P': 0.10}[key]
    free = {'T': ('t', -20.0, 70.0, -20.0), 'A': ('t', 15.0, 100.0, -15.0), 'P': ('t', 90.0, 90.0, 0.0)}[key]
    a = DB_ARMS
    # gegengleich zum freien Knie: im Abdruck der Arm der Stützseite vorn; beim Aufsatz noch die Arme des vorigen
    # Sprungs (Arm der Gegenseite vorn)
    arms = {'T': {o: a['f'], sd: a['b']}, 'A': {sd: a['n'], o: a['n']}, 'P': {sd: a['f'], o: a['b']}}[key]
    build = lambda z: gs_pose(0.0, z, DB_LEAN, {sd: ('g', y, heel, 0.0, 0.0, out), o: free},
                              {k: (v[0], v[1]) for k, v in arms.items()}, head=0.0)
    return knee_at(build, knee, sd)


def db_flight(sd, f, z):
    """Flugpose nach dem Abdruck von sd: f = 1, 2, 3."""
    o = _o(sd)
    legs = {1: {sd: ('t', -25.0, 30.0, -40.0), o: ('t', 75.0, 80.0, 0.0)},
            2: {sd: ('t', -15.0, 60.0, -30.0), o: ('t', 50.0, 45.0, -5.0)},
            3: {sd: ('t', -15.0, 75.0, -25.0), o: ('t', 30.0, 20.0, -10.0)}}[f]
    a = DB_ARMS
    return gs_pose(0.0, z, DB_LEAN, legs, {sd: a['f'], o: a['b']}, head=0.0)


def db_poses(n):
    """n Doppelsprünge (links, rechts); Becken weltweit, Ansicht folgt längs y."""
    P, names = {}, []
    st = {sd: {k: db_stance(sd, k) for k in 'TAP'} for sd in 'LR'}
    for k in range(n):
        for i, sd in enumerate('LR'):
            sx = 1 if sd == 'L' else -1
            fx, fy = sx * DB_STEP / 2, -(2 * k + i) * DB_STEP           # Stützfuß (Sprunggelenk) in der Welt
            for key in 'TAP':
                y, out, _ = {'T': DB_T, 'A': DB_A, 'P': DB_P}[key]
                p, _z = st[sd][key]
                hx, hy = fx - sx * out, fy - y
                P['%s%s%d' % (key, sd, k)] = follow_y(shift(p, (hx, hy, 0.0)), hy)
            # Flug zum Aufsatz der Gegenseite
            o = _o(sd)
            z0, z1 = st[sd]['P'][1], st[o]['T'][1]
            fl = sum(DB_FR[2:])
            zf, _apex = ballistic(z0, z1, fl)
            x0, y0 = fx - sx * DB_P[1], fy - DB_P[0]
            x1, y1 = -fx + sx * DB_T[1], fy - DB_STEP - DB_T[0]
            t = 0
            for j in (1, 2, 3):
                t += DB_FR[1 + j]
                u = t / fl
                hx, hy = x0 + (x1 - x0) * u, y0 + (y1 - y0) * u
                P['F%d%s%d' % (j, sd, k)] = follow_y(shift(db_flight(sd, j, zf(t)), (hx, hy, 0.0)), hy)
            for key, f in zip(('T', 'A', 'P', 'F1', 'F2', 'F3'), DB_FR):
                names.append(('%s%s%d' % (key, sd, k), f))
    seq = [[a_, names[(i + 1) % len(names)][0], f] for i, (a_, f) in enumerate(names)]
    return P, seq


_DB, _DB_SEQ = db_poses(3)
mv('ex-alternate-leg-diagonal-bound', _DB,
   ('Linie am Boden; Füße landen abwechselnd 52 cm links und rechts davon. Rumpf aufrecht (5° vor); die Ansicht geht '
    'nach vorn mit.',
    {'TL0': 'Landung links auf dem Ballen, 22 cm vor und 25 cm außen neben dem Becken, Knie 15°.',
     'AL0': 'Knie gibt auf 40° nach, Fuß unter der Hüfte.',
     'PL0': 'Abdruck links: Bein gestreckt, Ferse hoch; rechtes Knie vor bis Hüfte 90°; linker Arm vorn, rechter '
            'hinten.',
     'F2L0': 'Flug 45° nach rechts vorn, Becken 110 cm hoch.',
     'TR0': 'Landung rechts 105 cm vor und 105 cm rechts des linken Fußes.'},
    'Rumpf aufrecht.',
    'Nur ein Fuß am Boden; Flug zwischen den Sprüngen.'),
   _DB_SEQ,
   {'cam': [0.6, 3.2, 1.80], 'target': [0.0, -0.4, 0.75], 'lens': 30},
   props=line_props(),
   soll={'TL0': {'knieL': (15, 2)}, 'AL0': {'knieL': (40, 2)}, 'PL0': {'huefteR': (90, 5), 'knieL': (8, 3)}})
