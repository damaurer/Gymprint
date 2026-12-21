"""Neubau nach den Bewegungsabläufen (Epic #1861), Muster jump. Je Übung eine Bewegung a-<slug> nach
docs/bewegungsablaeufe/jump/<slug>.md; SOLL hält die Werte der Beschreibung fest, bauen.py misst nach.
"""
import math

from ablauf_gang import gs_pose, shift, sl_body, sl_hold, sl_straight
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


# ---------- #2199 Medizinball-Rückwärtswurf ----------
# Medizinball 4 kg (Ø 25 cm). Stand schulterbreit (Sprunggelenke ±17 cm), Ball mit gestreckten Armen vor dem Becken.
# Hocke: Knie 100°, Hüfte 100°, Rumpf 45° (newton), Arme hängen senkrecht: Ballmitte 34 cm hoch zwischen den Knien.
# Streckung mit Sprung 10 cm (Füße gestreckt), Arme gestreckt nach oben; Abwurf 10° hinter der Senkrechten mit dem
# Rumpf 8° zurück, Ballmitte 240 cm. Der Ball fliegt in 1,0 s zum Partner 5 m hinter der Figur (fängt vor der Brust).
# 2,2 s = 53 Bilder; nach dem Fang liegt der Ball für den nächsten Wurf wieder in den Händen (Übergang in 1 Bild).
BT_SQ = (0.05926, 0.61272)          # Hocke: Becken y, Höhe (Knie 100°, Hüfte 100°)
BT_PARTNER = 5.0
BT_CATCH = (0.0, BT_PARTNER - 0.40, 1.15)
BT_FLIGHT = 24                      # Bilder vom Abwurf bis zum Fang


def bt_stand(hz_up=0.0, heel=0.0, lean=2.0, hy=0.0, hz=None):
    from ablauf_lunge import LG_STAND
    p = sl_body(hy, (LG_STAND if hz is None else hz), lean, heel)
    return shift(p, (0.0, 0.0, hz_up)) if hz_up else p


def bt_arms(p, deg):
    """Arme gestreckt, deg Grad aus der Senkrechten nach unten vorgeschwungen (0 hängend, 180 über Kopf, >180 hinter)."""
    a = math.radians(deg)
    return sl_straight(p, [0.0, -math.sin(a), -math.cos(a)])


def bt_partner():
    from ablauf_gang import partner_points
    q = sl_hold(bt_stand(lean=5.0), [0.0, -0.40, 1.15], pole=(0.6, 0.6, -0.3))
    return partner_points(shift(q, (0.0, BT_PARTNER, 0.0)))


def lerp_pose(a, b, t):
    """Zwischenpose wie die Überblendung in render.py (lerpd)."""
    o = {}
    for k in set(a) | set(b):
        x, y = a.get(k, 0.0), b.get(k, 0.0)
        if isinstance(x, (list, tuple)) or isinstance(y, (list, tuple)):
            x = (list(x) if isinstance(x, (list, tuple)) else [x]) + [0.0, 0.0]
            y = (list(y) if isinstance(y, (list, tuple)) else [y]) + [0.0, 0.0]
            o[k] = [x[i] + (y[i] - x[i]) * t for i in range(3)]
        else:
            o[k] = x + (y - x) * t
    return o


def bt_poses():
    from ablauf_lunge import LG_STAND
    part = bt_partner()
    S = bt_arms(bt_stand(), 20.0)
    Q = bt_arms(sl_body(BT_SQ[0], BT_SQ[1], 45.0), 0.0)
    U, _ = knee_at(lambda z: bt_arms(sl_body(0.0, z, 10.0, 0.10), 110.0), 15.0, 'R', 0.80, 1.10)   # Abdruck
    top = lambda lean, deg: knee_at(lambda z: bt_arms(sl_body(0.0, z, lean, 0.16), deg), 3.0, 'R', 0.85, 1.15)[0]
    E = shift(top(0.0, 170.0), (0.0, 0.0, 0.10))                                   # 10 cm in der Luft
    R = shift(top(-8.0, 190.0), (0.0, 0.0, 0.10))                                  # Abwurf
    L, _ = knee_at(lambda z: bt_arms(sl_body(0.04, z, 20.0, 0.02), 60.0, ), 30.0, 'R', 0.70, 0.95)
    L = {k: v for k, v in L.items() if not k.startswith('BALL')}
    N = {k: v for k, v in bt_arms(bt_stand(), 10.0).items() if not k.startswith('BALL')}
    fig = [(0, 'S', S), (8, 'S1', S), (14, 'Q', Q), (20, 'U', U), (24, 'E', E), (26, 'R', R), (32, 'L', L),
           (40, 'N', N), (52, 'N1', N)]
    f_rel = 26
    rel = (R['BALLx'], R['BALLy'], R['BALLz'])
    t1 = BT_FLIGHT / FPS
    vy = (BT_CATCH[1] - rel[1]) / t1
    vz = (BT_CATCH[2] - rel[2] + G * t1 * t1 / 2) / t1
    frames = sorted({f for f, _, _ in fig} | set(range(f_rel, f_rel + BT_FLIGHT + 1, 3)))
    P, keys = {}, []
    for f in frames:
        i = max(j for j, (g, _, _) in enumerate(fig) if g <= f)
        g0, name, p0 = fig[i]
        if f == g0:
            p, key = p0, name
        else:
            g1, _, p1 = fig[i + 1]
            p, key = lerp_pose(p0, p1, (f - g0) / (g1 - g0)), 'B%d' % f
        q = dict(p, **part)
        if f > f_rel:
            t = min(f - f_rel, BT_FLIGHT) / FPS
            q.update(BALLx=0.0, BALLy=rel[1] + vy * t, BALLz=rel[2] + vz * t - G * t * t / 2)
        P[key] = q
        keys.append((key, f))
    keys = [(k, (keys[i + 1][1] if i + 1 < len(keys) else 53) - f) for i, (k, f) in enumerate(keys)]
    return P, keys, rel


def bt_seq(keys):
    return [[k, keys[(i + 1) % len(keys)][0], f] for i, (k, f) in enumerate(keys)]


_BT, _BT_KEYS, _ = bt_poses()
mv('ex-backward-medicine-ball-throw', _BT,
   ('Stand schulterbreit, Ball (4 kg, Ø 25 cm) mit gestreckten Armen vor dem Becken; Partner (grau) 5 m hinter der '
    'Figur, beide schauen in dieselbe Richtung.',
    {'Q': 'Hocke: Knie 100°, Hüfte 100°, Rumpf 45° vor; Ball hängt zwischen den Knien (Mitte 34 cm hoch).',
     'U': 'Explosive Streckung: Abdruck über die Ballen, gestreckte Arme schwingen vor und hoch.',
     'E': 'Sprung: Füße 10 cm über dem Boden, Körper gestreckt, Arme senkrecht.',
     'R': 'Abwurf 10° hinter der Senkrechten, Rumpf 8° zurück, Ballmitte 217 cm; der Ball fliegt in 1 s zum Partner.',
     'L': 'Landung mit Knie 30°, dann Stand.'},
    'Arme gestreckt.',
    'Abwurf hinter dem Kopf, nicht davor.'),
   bt_seq(_BT_KEYS),
   {'cam': [-7.5, 2.3, 1.30], 'target': [0.0, 2.3, 1.05], 'lens': 32},
   props=[{'t': 'ball', 'r': 0.125, 'pt': 'BALL', 'color': '#3B4A6B'}] + __import__('ablauf_gang').partner_props(),
   soll={'Q': {'knieR': (100, 2), 'huefteR': (100, 2), 'rumpf': (45, 2), 'ellbogenR': (2, 3)},
         'R': {'rumpf': (-8, 2), 'ellbogenR': (2, 3)}})


# ---------- #2200 Banksprung ----------
# Flachbank quer (44 cm, Polster 29 cm tief), Vorderkante 40 cm vor den Zehen (Sprunggelenke bei y 0, Zehen 20 cm
# davor). Ausholen mit Knie 70° und Armen hinten, Absprung über die Ballen, Knie ziehen im Flug an, Landung 110 cm
# weiter (40 cm hinter der Bank) mit Knie 20°, dann 60°; aufrichten und in zwei Schritten umdrehen. Die zweite
# Wiederholung springt zurück zum Start (Schleife). Flug 12 Bilder (0,5 s): Becken bis 130 cm.
BJ_X = 0.15                         # Sprunggelenke seitlich (schulterbreit)
BJ_BENCH = -0.745                   # Mitte des Polsters
BJ_LAND = -1.10                     # Sprunggelenke nach der Landung


def bj_stand(hy, fy, knee, lean, arms, heel=0.0, lo=0.55, hi=1.10, up=0.0, x=BJ_X):
    """Beidbeinig auf dem Boden (oder auf einer Fläche up hoch); Beckenhöhe aus dem Kniewinkel."""
    legs = {sd: ('g', fy, heel, up, 0.0, x) for sd in 'LR'}
    return knee_at(lambda z: gs_pose(hy, z, lean, legs, {sd: arms for sd in 'LR'}, head=0.0), knee, 'R', lo + up,
                   hi + up)


def bj_air(hy, hz, legs, arms, lean):
    return gs_pose(hy, hz, lean, {sd: legs for sd in 'LR'}, {sd: arms for sd in 'LR'}, head=0.0)


def bj_rep():
    """Eine Wiederholung nach vorn (Bilder relativ): Liste (Bild, Name, Pose)."""
    from ablauf_lunge import turned
    S, _ = bj_stand(0.0, 0.0, 3.0, 2.0, (0.0, 10.0))
    C, _ = bj_stand(0.10, 0.0, 70.0, 35.0, (-55.0, 5.0))
    T, zt = bj_stand(-0.22, 0.0, 5.0, 15.0, (115.0, 10.0), heel=0.15)
    D, zd = bj_stand(BJ_LAND + 0.12, BJ_LAND, 20.0, 15.0, (70.0, 10.0), heel=0.03)
    L, _ = bj_stand(BJ_LAND + 0.06, BJ_LAND, 60.0, 30.0, (45.0, 20.0))
    U, _ = bj_stand(BJ_LAND, BJ_LAND, 3.0, 2.0, (0.0, 10.0))
    f0, f1 = 12, 24
    zf, _ = ballistic(zt, zd, f1 - f0)
    y0, y1 = -0.22, BJ_LAND + 0.12
    air = []
    for f, legs, arms, lean in ((15, ('t', 60.0, 80.0, -10.0), (100.0, 20.0), 12.0),
                                (18, ('t', 80.0, 100.0, -10.0), (80.0, 25.0), 15.0),
                                (21, ('t', 60.0, 60.0, 0.0), (70.0, 15.0), 15.0)):
        u = (f - f0) / (f1 - f0)
        air.append((f, 'A%d' % f, bj_air(y0 + (y1 - y0) * u, zf(f - f0), legs, arms, lean)))
    return ([(0, 'S', S), (10, 'C', C), (f0, 'T', T)] + air +
            [(f1, 'D', D), (28, 'L', L), (34, 'U', U), (41, 'W', turned(U, 90.0)), (48, 'X', turned(U, 180.0))])


def bj_poses():
    """Zwei Wiederholungen: hin und (um 180° gedreht) zurück."""
    from ablauf_lib import joint
    rep = bj_rep()
    P, keys = {}, []
    for k in range(2):
        for f, name, p in rep[:-1]:
            if k:
                from ablauf_lunge import turned
                hy = (joint(p, 'thighL')[1] + joint(p, 'thighR')[1]) / 2
                p = shift(turned(p, 180.0), (0.0, BJ_LAND - 2 * hy, 0.0))
            P[name + str(k)] = p
            keys.append((name + str(k), f + 48 * k))
    keys = [(n, (keys[i + 1][1] if i + 1 < len(keys) else 96) - f) for i, (n, f) in enumerate(keys)]
    return P, keys


_BJ, _BJ_KEYS = bj_poses()
mv('ex-bench-jump', _BJ,
   ('Flachbank quer (44 cm hoch), Vorderkante 40 cm vor den Zehen; Stand schulterbreit, Arme hängen.',
    {'C0': 'Ausholen: Knie 70°, Rumpf 35° vor, Arme gestreckt hinten.',
     'T0': 'Absprung über die Ballen, Arme schwingen vor und hoch.',
     'A180': 'Über der Bank: Knie angezogen, Becken 130 cm, Füße 60 cm über dem Boden.',
     'D0': 'Landung 40 cm hinter der Bank (110 cm weiter) auf den Ballen, Knie 20°.',
     'L0': 'Abfangen mit Knie 60°.',
     'W0': 'Aufrichten und umdrehen; die nächste Wiederholung springt zurück.'},
    'Rumpf.',
    'Bank nicht mit den Füßen streifen.'),
   bt_seq(_BJ_KEYS),
   {'cam': [-4.2, -0.55, 1.00], 'target': [0.0, -0.55, 0.75], 'lens': 32},
   props=__import__('geraete').flachbank(0.0, BJ_BENCH, laengs='x'),
   soll={'C0': {'knieR': (70, 2)}, 'D0': {'knieR': (20, 2)}, 'L0': {'knieR': (60, 2)}})


# ---------- #2201 Box Jump (mehrfach) ----------
# Kasten 50 cm (#1897), Vorderkante 60 cm vor den Zehen (Sprunggelenke bei y 0). Hinauf: Absprung über die Ballen mit
# Armschwung, Knie im Flug angezogen, Landung beidbeinig mitten auf der Box (Sprunggelenke 105 cm vor dem Start), Knie
# 20°, dann 60°; hinunter mit kleinem Sprung rückwärts auf den Ausgangsplatz, Landung auf den Ballen, Knie 50°, sofort
# wieder hinauf. Eine Wiederholung 38 Bilder (1,6 s), zwei im Clip.
BX_H = 0.50
BX_EDGE = -0.80
BX_TOP = -1.05


def bx_rep():
    """Bilder relativ zum Absprung: Liste (Bild, Name, Pose)."""
    X = 0.12
    T, zt = bj_stand(-0.20, 0.0, 5.0, 15.0, (110.0, 10.0), heel=0.15, x=X)
    B, zb = bj_stand(BX_TOP + 0.12, BX_TOP, 20.0, 15.0, (80.0, 10.0), heel=0.03, up=BX_H, x=X)
    Bl, _ = bj_stand(BX_TOP + 0.08, BX_TOP, 60.0, 30.0, (30.0, 20.0), up=BX_H, x=X)
    Bt, zbt = bj_stand(BX_TOP - 0.02, BX_TOP, 10.0, 5.0, (-10.0, 20.0), heel=0.10, up=BX_H, x=X)
    G, zg = bj_stand(0.06, 0.0, 20.0, 10.0, (-20.0, 15.0), heel=0.05, x=X)
    Gl, _ = bj_stand(0.10, 0.0, 50.0, 30.0, (-50.0, 5.0), heel=0.03, x=X)
    out = [(0, 'T', T)]
    zf, _ = ballistic(zt, zb, 9)
    for f, legs, arms in ((3, ('t', 45.0, 70.0, -15.0), (110.0, 15.0)), (6, ('t', 75.0, 95.0, -10.0), (95.0, 20.0))):
        y = -0.20 + (BX_TOP + 0.12 + 0.20) * f / 9
        out.append((f, 'U%d' % f, bj_air(y, zf(f), legs, arms, 15.0)))
    out += [(9, 'B', B), (15, 'L', Bl), (19, 'P', Bt)]
    zf, _ = ballistic(zbt, zg, 8)
    for f, legs, arms in ((23, ('t', 35.0, 70.0, -15.0), (-15.0, 20.0)),):
        u = (f - 19) / 8
        y = BX_TOP - 0.02 + (0.06 - BX_TOP + 0.02) * u
        out.append((f, 'D%d' % f, bj_air(y, zf(f - 19), legs, arms, 8.0)))
    out += [(27, 'G', G), (30, 'H', Gl)]
    return out


def bx_poses(n=2):
    rep = bx_rep()
    P, keys = {}, []
    for k in range(n):
        for f, name, p in rep:
            P[name + str(k)] = p
            keys.append((name + str(k), f + 38 * k))
    keys = [(nm, (keys[i + 1][1] if i + 1 < len(keys) else 38 * n) - f) for i, (nm, f) in enumerate(keys)]
    return P, keys


_BX, _BX_KEYS = bx_poses()
mv('ex-box-jump-multiple-response', _BX,
   ('Kasten 50 cm, Vorderkante 60 cm vor den Zehen; Stand hüftbreit, Knie 15°.',
    {'T0': 'Absprung über die Ballen, Arme schwingen vor und hoch.',
     'U60': 'Flug: Knie angezogen über die Kante.',
     'B0': 'Landung beidbeinig mitten auf der Box, Knie 20°.',
     'L0': 'Abfangen mit Knie 60°.',
     'P0': 'Kleiner Sprung rückwärts vom Kasten.',
     'H0': 'Landung am Ausgangsplatz auf den Ballen, Knie 50°, Arme hinten; sofort der nächste Absprung.'},
    'Rumpf.',
    'Keine Pause am Boden.'),
   bt_seq(_BX_KEYS),
   {'cam': [-4.0, -0.55, 1.10], 'target': [0.0, -0.55, 0.85], 'lens': 32},
   props=__import__('geraete').kasten(0.0, BX_EDGE, hoehe=BX_H),
   soll={'B0': {'knieR': (20, 2)}, 'L0': {'knieR': (60, 2)}, 'H0': {'knieR': (50, 2)}})
