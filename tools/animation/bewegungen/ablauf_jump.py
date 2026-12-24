"""Neubau nach den Bewegungsabläufen (Epic #1861), Muster jump. Je Übung eine Bewegung a-<slug> nach
docs/bewegungsablaeufe/jump/<slug>.md; SOLL hält die Werte der Beschreibung fest, bauen.py misst nach.
"""
import math

from ablauf_gang import BP_SQ, bp_air, bp_squat, burpee_poses, gs_pose, shift, sl_body, sl_hold, sl_straight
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


# ---------- #2202 Box-Skip ----------
# Drei Kästen 45 cm (#1897), je 240 cm Lücke (Vorderkanten bei y −1,00, −4,01, −7,02; 61 cm tief). Start im
# Schrittstand: rechtes Sprunggelenk bei y 0 (Zehen 80 cm vor der ersten Kiste), linkes 40 cm dahinter. Kontakte im
# Wechsel: Abdruck links → rechts auf Kiste 1 → Abdruck rechts, Flug 120 cm → links am Boden → Laufschritt rechts →
# Abdruck rechts → links auf Kiste 2 → … → rechts auf Kiste 3. Aufsatz mit Knie 20° (Sprunggelenk 25 cm vor dem
# Becken), Abdruck gestreckt über den Ballen mit dem freien Knie vor bis Hüfte 100°. Feste Kamera, 4,0 s.
SK_H = 0.45
SK_EDGES = (-1.00, -4.01, -7.02)
SK_DEPTH = 0.61
SK_OFF = 3.6                        # alles um 3,6 m zurück: die Mitte der Strecke liegt im Licht der Bühne


def sk_stance(sd, fy, up, rel, knee, heel, free, lean=8.0):
    """Einbeinstand auf sd (Sprunggelenk fy auf Höhe up), Becken rel hinter dem Fuß (negativ: davor)."""
    o = _o(sd)
    fwd = free[1] > 30.0
    arms = {o: (60.0, 90.0), sd: (-40.0, 90.0)} if fwd else {sd: (40.0, 90.0), o: (-30.0, 90.0)}
    legs = {sd: ('g', fy, heel, up, 0.0, 0.10), o: free}
    return knee_at(lambda z: gs_pose(fy + rel, z, lean, legs, arms, head=0.0), knee, sd, 0.55 + up, 1.15 + up)


def sk_fly(sd, hy, hz, u):
    """Flug nach dem Abdruck von sd (u 0 … 1 bis zum Aufsatz der Gegenseite)."""
    o = _o(sd)
    legs = {sd: ('t', -20.0 + 15.0 * u, 50.0 + 40.0 * u, -30.0), o: ('t', 90.0 - 50.0 * u, 90.0 - 70.0 * u, -5.0)}
    return gs_pose(hy, hz, 8.0, legs, {sd: (60.0, 90.0), o: (-40.0, 90.0)}, head=0.0)


def sk_poses():
    sx = {'L': 1, 'R': -1}
    P, keys = {}, []

    def put(name, f, p):
        P[name] = shift(p, (0.0, SK_OFF, 0.0))
        keys.append((name, f))
    # Start: Schrittstand
    legs = {'R': ('g', 0.0, 0.0, 0.0, 0.0, 0.10), 'L': ('g', 0.40, 0.06, 0.0, 0.0, 0.10)}
    S, _ = knee_at(lambda z: gs_pose(0.22, z, 5.0, legs, {'L': (-20.0, 60.0), 'R': (20.0, 60.0)}, head=0.0),
                   10.0, 'R', 0.80, 1.00)
    put('S', 0, S)
    # Kontakte: (Seite, Sprunggelenk y, Höhe, Aufsatzbild, Abdruckbild, Flugbilder bis zum nächsten Aufsatz)
    top = lambda e: e - SK_DEPTH / 2 + 0.05
    contacts = [('L', 0.40, 0.0, None, 6),
                ('R', top(SK_EDGES[0]), SK_H, 15, 19),
                ('L', -2.50, 0.0, 31, 37),
                ('R', -3.30, 0.0, 40, 43),
                ('L', top(SK_EDGES[1]), SK_H, 52, 56),
                ('R', -5.55, 0.0, 68, 74),
                ('L', -6.35, 0.0, 77, 80),
                ('R', top(SK_EDGES[2]), SK_H, 89, None)]
    prev = None
    for i, (sd, fy, up, t_on, t_off) in enumerate(contacts):
        o = _o(sd)
        if t_on is not None:
            # nach dem Sprung von der Kiste hängt das hintere Bein angezogen über der Kante
            trail = ('t', 0.0, 110.0, -10.0) if i and contacts[i - 1][2] > 0 else ('t', -15.0, 80.0, -20.0)
            T, zt = sk_stance(sd, fy, up, 0.25, 20.0, 0.03, trail)
            if prev is not None:                       # Flug vom vorigen Abdruck bis hierher
                psd, pf, py, pz = prev
                n = t_on - pf
                zf, _ = ballistic(pz, zt, n)
                for f in range(pf + 4, t_on - 1, 4):
                    u = (f - pf) / n
                    hy = py + (fy + 0.25 - py) * u
                    put('F%d' % f, f, sk_fly(psd, hy, zf(f - pf), u))
            put('T%d' % i, t_on, T)
        if t_off is not None:
            if t_on is not None and t_off - t_on > 4:  # Abfangen auf dem Boden
                M, _ = sk_stance(sd, fy, up, 0.02, 40.0, 0.0, ('t', 10.0, 100.0, -20.0))
                put('M%d' % i, t_on + 3, M)
            Pp, zp = sk_stance(sd, fy, up, -0.32, 5.0, 0.12, ('t', 100.0, 100.0, 0.0))
            put('P%d' % i, t_off, Pp)
            prev = (sd, t_off, fy - 0.32, zp)
    put('E', 94, sk_stance('R', top(SK_EDGES[2]), SK_H, 0.05, 60.0, 0.0, ('t', 10.0, 90.0, -20.0))[0])
    keys = [(n, (keys[i + 1][1] if i + 1 < len(keys) else 96) - f) for i, (n, f) in enumerate(keys)]
    return P, keys


def sk_props():
    import geraete as G_
    out = []
    for e in SK_EDGES:
        out += G_.kasten(0.0, e + SK_OFF, hoehe=SK_H)
    return out


_SK, _SK_KEYS = sk_poses()
mv('ex-box-skip', _SK,
   ('Drei Kästen 45 cm, je 240 cm Lücke; Start im Schrittstand 80 cm vor der ersten Kiste, linker Fuß 40 cm hinten. '
    'Feste Kamera.',
    {'P0': 'Abdruck über links, rechtes Knie vor bis Hüfte 100°.',
     'T1': 'Rechter Fuß landet mitten auf der Kiste, Knie 20°.',
     'P1': 'Sofort über rechts nach vorn oben, linkes Knie hoch.',
     'F23': 'Flug von der Kiste, Becken bis 154 cm.',
     'T2': 'Landung links am Boden 120 cm weiter, Knie 20°, dann 40°.',
     'T3': 'Laufschritt rechts, Abdruck auf die nächste Kiste (Landung links).'},
    'Rumpf aufrecht (8° vor).',
    'Nicht auf der Kiste stehen bleiben.'),
   bt_seq(_SK_KEYS),
   {'cam': [-9.0, 0.0, 1.20], 'target': [0.0, 0.0, 0.80], 'lens': 30},
   props=sk_props(),
   soll={'P0': {'huefteR': (100, 10)}, 'T1': {'knieR': (20, 2)}, 'P1': {'huefteL': (100, 10)}, 'T2': {'knieL': (20, 2)}})


# ---------- #2203 Box Jump ----------
# Kasten 60 cm (#1897), Vorderkante 40 cm vor den Zehen (Sprunggelenke bei y 0). Ausholen mit Knie 70°, Hüfte 80° und
# Armen hinten; Absprung über die Ballen, Flug 8 Bilder mit angezogenen Knien (Hüfte 100°); Landung mit ganzen Füßen
# (Fersen 10 cm hinter der Vorderkante, Sprunggelenke 75 cm vor dem Start) in die Kniebeuge mit Knie 90°, Arme vor;
# aufrichten; rechts nach hinten hinuntersteigen, links folgt. 4,0 s.
BJX_H = 0.60
BJX_EDGE = -0.60
BJX_TOP = -0.75
BJX_X = 0.12


def bjx_poses(top=BJX_TOP, q_knee=90.0):
    X = BJX_X
    S, _ = bj_stand(0.03, 0.0, 15.0, 5.0, (0.0, 10.0), x=X)
    C, _ = bj_stand(0.10, 0.0, 70.0, 37.0, (-55.0, 5.0), x=X)
    T, zt = bj_stand(-0.22, 0.0, 5.0, 15.0, (110.0, 10.0), heel=0.15, x=X)
    D, zd = bj_stand(top + 0.10, top, 30.0, 20.0, (90.0, 10.0), up=BJX_H, x=X)
    Q, _ = bj_stand(top + 0.05, top, q_knee, 35.0, (80.0, 10.0), up=BJX_H, x=X)
    U, _ = bj_stand(top + 0.03, top, 5.0, 3.0, (0.0, 10.0), up=BJX_H, x=X)
    zf, apex = ballistic(zt, zd, 8)
    keys = [(0, 'S', S), (10, 'C', C), (14, 'T', T)]
    for f, legs in ((16, ('t', 70.0, 110.0, -10.0)), (19, ('t', 75.0, 100.0, -10.0))):
        u = (f - 14) / 8
        keys.append((f, 'A%d' % f, bj_air(-0.22 + (top + 0.10 + 0.22) * u, zf(f - 14), legs, (100.0, 15.0), 25.0)))
    # Absteigen: rechts tastet nach hinten hinunter (links auf der Kiste beugt), links steigt hinter rechts auf den
    # Startplatz, rechts schließt an
    legs = {'L': ('g', top, 0.0, BJX_H, 0.0, X), 'R': ('g', -0.30, 0.20, 0.0, 0.0, X)}
    R1, _ = knee_at(lambda z: gs_pose(top + 0.15, z, 12.0, legs, {'L': (10.0, 20.0), 'R': (10.0, 20.0)}, head=0.0),
                    3.0, 'R', 0.80, 1.25)
    legs = {'R': ('g', -0.30, 0.0, 0.0, 0.0, X), 'L': ('g', 0.0, 0.08, 0.0, 0.0, X)}
    R2, _ = knee_at(lambda z: gs_pose(-0.18, z, 5.0, legs, {'L': (5.0, 15.0), 'R': (5.0, 15.0)}, head=0.0),
                    10.0, 'R', 0.80, 1.00)
    legs = {'L': ('g', 0.0, 0.0, 0.0, 0.0, X), 'R': ('t', 20.0, 50.0, -20.0)}
    R3, _ = knee_at(lambda z: gs_pose(0.02, z, 5.0, legs, {'L': (0.0, 10.0), 'R': (0.0, 10.0)}, head=0.0),
                    15.0, 'L', 0.80, 1.00)
    keys += [(22, 'D', D), (31, 'Q', Q), (48, 'U', U), (54, 'U1', U), (64, 'R1', R1), (72, 'R2', R2), (78, 'R3', R3), (84, 'E', S)]
    keys = [(n, (keys[i + 1][0] if i + 1 < len(keys) else 96) - f, p) for i, (f, n, p) in enumerate(keys)]
    return {n: p for n, _, p in keys}, [(n, f) for n, f, _ in keys], apex


_BJX, _BJX_KEYS, _ = bjx_poses()
mv('ex-boxjump', _BJX,
   ('Kasten 60 cm, Vorderkante 40 cm vor den Zehen; Stand hüftbreit, Knie 15°, Arme hängen.',
    {'C': 'Ausholen: Knie 70°, Hüfte 80°, Arme hinten.',
     'T': 'Explosive Streckung über die Ballen, Arme schwingen vor.',
     'A19': 'Flug: Knie angezogen (Hüfte 100°), Füße über der Kante.',
     'Q': 'Landung mit ganzen Füßen (Fersen 10 cm hinter der Vorderkante) in die Kniebeuge, Knie 90°, Arme vor.',
     'U': 'Aufrichten auf der Kiste.',
     'R1': 'Rechter Fuß steigt nach hinten hinunter.',
     'R2': 'Linker Fuß steigt hinter dem rechten auf den Startplatz.',
     'R3': 'Rechter Fuß schließt an.'},
    'Knie über den Füßen bei der Landung.',
    'Nicht nach unten abspringen; nicht nur mit den Zehen auf der Kante landen.'),
   bt_seq(_BJX_KEYS),
   {'cam': [-4.0, -0.40, 1.10], 'target': [0.0, -0.40, 0.85], 'lens': 32},
   props=__import__('geraete').kasten(0.0, BJX_EDGE, hoehe=BJX_H),
   soll={'S': {'knieR': (15, 2)}, 'C': {'knieR': (70, 2), 'huefteR': (80, 3)}, 'A19': {'huefteR': (100, 5)},
         'Q': {'knieR': (90, 2)}})


# ---------- #2204 Burpee mit Box-Sprung ----------
# Kasten 50 cm (#1897), Vorderkante 70 cm vor den Zehen (Sprunggelenke bei y 0), sonst stößt der Kopf im Stütz an. Burpee
# wie #2157 (Hocke, Füße 98 cm zurück in den Stütz, Brust 8 cm über den Boden), die Füße springen bis an die Hände vor
# (40 cm vor den Kasten), die Hände lösen sich; dann beidbeinig auf den Kasten (Landung Knie
# 30°, Abfangen Knie 80°), aufrichten, über die hintere Kante hinunter (Landung 70 cm hinter der Kiste auf den Ballen,
# Knie 40°), umdrehen. 4,5 s; nach dem Umdrehen beginnt der Clip von vorn.
BB_H = 0.50
BB_VOR = -0.30                                 # Absprung: Füße neben den Händen
BB_EDGE = BB_VOR - 0.60
BB_TOP = BB_EDGE - 0.30
BB_DEPTH = 0.61
BB_DOWN = BB_EDGE - BB_DEPTH - 0.70 + 0.20     # Sprunggelenke nach der Landung hinter der Kiste (Zehen 70 cm dahinter)


def bb_poses():
    from ablauf_lunge import LG_X, turned
    X = LG_X
    bu = burpee_poses()
    from ablauf_carry import palm
    J = bp_air(0.30, 0.55, 75, 0.50, 0.30)
    for sd, sx in (('L', 1), ('R', -1)):
        J = palm(J, sd, sx * 0.20, 0.34)
    Q1, _ = bj_stand(BB_VOR + 0.12, BB_VOR, 105.0, 50.0, (10.0, 15.0), x=X)
    C, _ = bj_stand(BB_VOR + 0.08, BB_VOR, 70.0, 37.0, (-55.0, 5.0), x=X)
    T, zt = bj_stand(BB_VOR - 0.22, BB_VOR, 5.0, 15.0, (110.0, 10.0), heel=0.15, x=X)
    D, zd = bj_stand(BB_TOP + 0.10, BB_TOP, 30.0, 20.0, (90.0, 10.0), up=BB_H, x=X)
    Dl, _ = bj_stand(BB_TOP + 0.05, BB_TOP, 80.0, 30.0, (70.0, 15.0), up=BB_H, x=X)
    U, _ = bj_stand(BB_TOP + 0.02, BB_TOP, 5.0, 3.0, (0.0, 10.0), up=BB_H, x=X)
    P, zp = bj_stand(BB_TOP - 0.20, BB_TOP, 5.0, 10.0, (60.0, 10.0), heel=0.15, up=BB_H, x=X)
    G, zg = bj_stand(BB_DOWN + 0.08, BB_DOWN, 20.0, 15.0, (50.0, 10.0), heel=0.04, x=X)
    Gl, _ = bj_stand(BB_DOWN + 0.08, BB_DOWN, 40.0, 25.0, (30.0, 15.0), heel=0.03, x=X)
    E, _ = bj_stand(BB_DOWN + 0.02, BB_DOWN, 5.0, 3.0, (0.0, 10.0), x=X)
    keys = [(0, 'S', bu['S']), (10, 'Q', bu['Q']), (13, 'J', J), (17, 'T', bu['T']), (30, 'B', bu['B']),
            (43, 'T1', bu['T']), (47, 'J1', J), (52, 'Q1', Q1), (55, 'C', C), (58, 'U0', T)]
    zf, _ = ballistic(zt, zd, 8)
    for f, legs in ((60, ('t', 70.0, 110.0, -10.0)), (63, ('t', 75.0, 100.0, -10.0))):
        u = (f - 58) / 8
        keys.append((f, 'A%d' % f, bj_air(BB_VOR - 0.22 + (BB_TOP + 0.10 - BB_VOR + 0.22) * u, zf(f - 58), legs, (100.0, 15.0), 25.0)))
    keys += [(66, 'D', D), (72, 'Dl', Dl), (84, 'U', U), (88, 'P', P)]
    zf, _ = ballistic(zp, zg, 8)
    for f, legs in ((91, ('t', 40.0, 80.0, -15.0)), (94, ('t', 30.0, 40.0, -10.0))):
        u = (f - 88) / 8
        y = BB_TOP - 0.20 + (BB_DOWN + 0.08 - BB_TOP + 0.20) * u
        keys.append((f, 'H%d' % f, bj_air(y, zf(f - 88), legs, (60.0, 15.0), 12.0)))
    keys += [(96, 'G', G), (99, 'Gl', Gl), (102, 'E', E), (104, 'W', turned(E, 90.0)), (107, 'X', turned(E, 180.0))]
    keys = [(n, (keys[i + 1][0] if i + 1 < len(keys) else 108) - f, p) for i, (f, n, p) in enumerate(keys)]
    return {n: p for n, _, p in keys}, [(n, f) for n, f, _ in keys]


_BB, _BB_KEYS = bb_poses()
mv('ex-burpee-box-jump-over', _BB,
   ('Kasten 50 cm, Vorderkante 70 cm vor den Zehen; Stand hüftbreit.',
    {'Q': 'Burpee: Hocke, Hände flach 30 cm vor den Sprunggelenken.',
     'T': 'Füße 98 cm zurück in den hohen Stütz.',
     'B': 'Brust bis 8 cm über den Boden.',
     'Q1': 'Füße springen bis an die Hände vor in die Hocke, die Hände lösen sich.',
     'U0': 'Absprung beidbeinig über die Ballen.',
     'D': 'Landung auf der Kiste, Knie 30°, dann Abfangen mit Knie 80°.',
     'U': 'Aufrichten: Hüfte und Knie gestreckt.',
     'P': 'Sprung über die hintere Kante.',
     'G': 'Landung 70 cm hinter der Kiste auf den Ballen, Knie 20°, dann 40°; umdrehen.'},
    'Rumpf im Stütz.',
    'Springen, nicht steigen.'),
   bt_seq(_BB_KEYS),
   {'cam': [-4.2, -0.90, 1.10], 'target': [0.0, -0.90, 0.70], 'lens': 30},
   props=__import__('geraete').kasten(0.0, BB_EDGE, hoehe=BB_H),
   soll={'D': {'knieR': (30, 2)}, 'Dl': {'knieR': (80, 2)}, 'U': {'knieR': (5, 2)}, 'Gl': {'knieR': (40, 2)}})


# ---------- #2205 Carioca-Schnellschritt ----------
# Seitwärts nach links (+x), Blick und Füße nach vorn; Knie im Stand 20°, Ellbogen 90°. Je Zyklus (19 Bilder, 0,8 s,
# 60 cm): rechts setzt 15 cm hinter und 10 cm links neben den linken (Becken 20° nach rechts gedreht), rechtes Knie
# zieht senkrecht hoch bis Hüfte 80° (rechter Arm vor), links springt 30 cm nach links, rechts kreuzt 15 cm vor dem
# linken (Becken 20° nach links), links tritt 30 cm nach links aus der Kreuzung. Die Ansicht geht seitlich mit.
CA_KEYS = (  # (Bild, Becken x, Drehung, {Seite: (x, y) am Boden | None in der Luft})
    (0, 0.10, -20.0, {'L': (0.05, 0.0), 'R': (0.15, 0.15)}),
    (5, 0.12, 0.0, {'L': (0.05, 0.0), 'R': None}),
    (10, 0.30, 0.0, {'L': (0.35, 0.0), 'R': None}),
    (14, 0.40, 20.0, {'L': (0.35, 0.0), 'R': (0.45, -0.15)}),
    (17, 0.55, 0.0, {'L': (0.65, 0.0), 'R': (0.45, -0.15)}))
CA_CYCLE, CA_STEP = 19, 0.60
CM_N, CM_D = 8, 0.60


def ca_pose(hx, yaw, feet):
    from ablauf_lunge import turned
    c, s_ = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
    legs = {}
    for sd, sx in (('L', 1), ('R', -1)):
        f = feet[sd]
        if f is None:
            legs[sd] = ('t', 72.0, 95.0, -10.0)
            continue
        wx, wy = f[0] - hx, f[1]
        lx, ly = wx * c + wy * s_, -wx * s_ + wy * c
        legs[sd] = ('g', ly, 0.0, 0.0, 0.0, sx * lx, -sx * yaw)
    up = feet['R'] is None
    arms = ({'R': (50.0, 90.0), 'L': (-30.0, 90.0)} if up else
            {'R': (10.0 + yaw, 90.0), 'L': (10.0 - yaw, 90.0)})
    st = 'L' if up else 'R'
    p, _ = knee_at(lambda z: turned(gs_pose(0.0, z, 8.0, legs, arms, head=0.0), yaw), 20.0, st, 0.70, 1.00)
    return shift(p, (hx, 0.0, 0.0))


def follow_x(p, hx):
    q = dict(p, dx=p['dx'] - hx)
    for i in range(CM_N):
        x = (i * CM_D - hx) % (CM_N * CM_D) - CM_N * CM_D / 2
        z = 0.0 if abs(x) < 2.0 else -0.30
        q.update({'CM%dax' % i: x, 'CM%day' % i: -0.45, 'CM%daz' % i: z,
                  'CM%dbx' % i: x, 'CM%dby' % i: -0.15, 'CM%dbz' % i: z})
    return q


def ca_poses(n=6):
    base = [(f, hx, yaw, ca_pose(hx, yaw, feet)) for f, hx, yaw, feet in CA_KEYS]
    P, keys = {}, []
    for k in range(n):
        for i, (f, hx, yaw, p) in enumerate(base):
            d = k * CA_STEP
            P['K%d%d' % (i, k)] = follow_x(shift(p, (d, 0.0, 0.0)), hx + d)
            keys.append(('K%d%d' % (i, k), f + k * CA_CYCLE))
    keys = [(nm, (keys[i + 1][1] if i + 1 < len(keys) else n * CA_CYCLE) - f) for i, (nm, f) in enumerate(keys)]
    return P, keys


_CA, _CA_KEYS = ca_poses()
mv('ex-carioca-quick-step', _CA,
   ('Seitwärts nach links, Blick und Füße nach vorn; Knie 20°, Ellbogen 90°; die Ansicht geht seitlich mit.',
    {'K00': 'Rechter Fuß setzt 15 cm hinter und 10 cm links neben den linken, Becken 20° gedreht.',
     'K10': 'Rechtes Knie zieht senkrecht hoch bis Hüfte 80°, rechter Arm vor.',
     'K20': 'Linker Fuß springt 30 cm nach links.',
     'K30': 'Rechter Fuß kreuzt 15 cm vor dem linken, Becken 20° zur anderen Seite.',
     'K40': 'Linker Fuß tritt 30 cm nach links aus der Kreuzung.'},
    'Blick nach vorn, Schultern quer.',
    'Füße zeigen nach vorn, nie in Laufrichtung.'),
   bt_seq(_CA_KEYS),
   {'cam': [0.3, -4.2, 1.00], 'target': [0.0, 0.0, 0.75], 'lens': 32},
   props=[__import__('geraete').rohr('p:CM%da' % i, 'p:CM%db' % i, 0.02, '#C8CCD4') for i in range(CM_N)],
   soll={'K00': {'knieR': (20, 3)}, 'K10': {'huefteR': (80, 5), 'knieL': (20, 2)}})


# ---------- #2206 Fangen und Überkopfwurf ----------
# Medizinball 3 kg (Ø 22 cm), Wand 3 m vor der Figur. Schrittstellung: linkes Sprunggelenk 20 cm vor, rechtes 20 cm
# hinter dem Becken (40 cm), Knie 15°. Ausholen: Ball hinter dem Kopf (Mitte 187 cm, 25 cm hinter dem Becken),
# Ellbogen 90° nach vorn oben, Rumpf 10° zurück; Wurf: Rumpf 20° vor, Arme gestreckt 53° über der Waagerechten, der
# Ball verlässt die Hände vor der Stirn auf 190 cm und trifft nach 7 Bildern die Wand; zurück in 17 Bildern, Fang mit
# gestreckten Armen über dem Kopf, dann geben die Ellbogen nach bis in die Ausholstellung. 2,2 s.
CT_R = 0.11
CT_WALL = -3.0


def ct_stance(lean):
    legs = {'L': ('g', -0.20, 0.0, 0.0, 0.0, 0.12), 'R': ('g', 0.20, 0.05, 0.0, 0.0, 0.12)}
    return knee_at(lambda z: gs_pose(0.0, z, lean, legs, head=0.0), 15.0, 'R', 0.70, 1.00)[0]


def ct_up(p, a):
    """Arme gestreckt a Grad über der Waagerechten nach vorn (90 senkrecht), Ball zwischen den Händen."""
    r = math.radians(a)
    return sl_straight(p, [0.0, -math.cos(r), math.sin(r)])


def ct_poses():
    A = sl_hold(ct_stance(-10.0), [0.0, 0.25, 1.868], pole=(0.3, -0.6, 1.0))
    R = ct_up(ct_stance(20.0), 52.63)
    F = {k: v for k, v in ct_up(ct_stance(25.0), -10.0).items() if not k.startswith('BALL')}
    Rd = ct_up(ct_stance(0.0), 80.0)
    fig = [(0, 'A', A), (7, 'R', R), (11, 'F', F), (20, 'Rd', {k: v for k, v in Rd.items() if not k.startswith('BALL')}),
           (31, 'C', Rd)]
    r0 = (0.0, R['BALLy'], R['BALLz'])
    hit = (0.0, CT_WALL + CT_R, r0[2])
    c = (0.0, Rd['BALLy'], Rd['BALLz'])
    t1, t2 = 7 / FPS, 17 / FPS
    v1 = ((hit[1] - r0[1]) / t1, G * t1 / 2)
    v2 = ((c[1] - hit[1]) / t2, (c[2] - hit[2] + G * t2 * t2 / 2) / t2)

    def ball(f):
        if f <= 7 or f >= 31:
            return None
        if f <= 14:
            t = (f - 7) / FPS
            return (0.0, r0[1] + v1[0] * t, r0[2] + v1[1] * t - G * t * t / 2)
        t = (f - 14) / FPS
        return (0.0, hit[1] + v2[0] * t, hit[2] + v2[1] * t - G * t * t / 2)
    frames = sorted({f for f, _, _ in fig} | set(range(9, 31, 2)) | {14})
    P, keys = {}, []
    for f in frames:
        i = max(j for j, (g, _, _) in enumerate(fig) if g <= f)
        g0, name, p0 = fig[i]
        if f == g0:
            p, key = p0, name
        else:
            g1, _, p1 = fig[i + 1]
            p, key = lerp_pose(p0, p1, (f - g0) / (g1 - g0)), 'B%d' % f
        b = ball(f)
        if b is not None:
            p = dict(p, BALLx=b[0], BALLy=b[1], BALLz=b[2])
        P[key] = p
        keys.append((key, f))
    keys = [(n, (keys[i + 1][1] if i + 1 < len(keys) else 53) - f) for i, (n, f) in enumerate(keys)]
    return P, keys


_CT, _CT_KEYS = ct_poses()
mv('ex-catch-and-overhead-throw', _CT,
   ('Wand 3 m vor der Figur; Schrittstellung (links 40 cm vorn), Knie 15°; Medizinball 3 kg.',
    {'A': 'Ausholen: Ball hinter dem Kopf, Ellbogen 90° nach vorn oben, Rumpf 10° zurück.',
     'R': 'Wurf: Rumpf 20° vor, Arme gestreckt, Ball verlässt die Hände vor der Stirn auf 190 cm.',
     'F': 'Durchziehen; der Ball prallt von der Wand zurück.',
     'C': 'Fangen über dem Kopf mit gestreckten Armen; dann geben die Ellbogen nach.'},
    'Füße.',
    'Kein starkes Hohlkreuz.'),
   bt_seq(_CT_KEYS),
   {'cam': [-6.0, -1.3, 1.30], 'target': [0.0, -1.3, 1.10], 'lens': 32},
   props=[{'t': 'ball', 'r': CT_R, 'pt': 'BALL', 'color': '#3B4A6B'},
          {'t': 'box', 'loc': [0.0, CT_WALL - 0.10, 1.5], 'scale': [1.6, 0.10, 1.5], 'color': '#5A5F6B'}],
   soll={'A': {'ellbogenR': (90, 3), 'rumpf': (-10, 2), 'knieR': (15, 2)}, 'R': {'rumpf': (20, 2)}})


# ---------- #2207 Brustpass aus dem Dreipunktstand ----------
# Dreipunktstand: Füße 34 cm Spur, rechter 20 cm zurück, beide flach; Becken 66 cm, Rumpf waagerecht (Kopf gesenkt);
# rechte Fingerspitzen am Boden neben dem Ball (Ballmitte 60 cm vor dem linken Sprunggelenk = 40 cm vor den Fußspitzen),
# linker Unterarm liegt auf dem linken Oberschenkel. Knie 90° bei waagerechtem Rücken ergibt Hüfte 132° (die Doku
# nannte 100°: damit reichte die Hand nicht an den Boden). Dann wie #2159: Schritt rechts 60 cm mit Ball an der
# Brust (Rumpf 40°), Schritt links 80 cm mit Stoß (Ball verlässt die Hände 120 cm hoch), zwei Laufschritte.
TP_X = 0.17
TP_BALL = -0.60
TP_R = 0.15
TP_ARM = -5.5                  # Arme beim Abwurf unter der Waagerechten: Ballmitte 120 cm (bisect, solve=True)


def _tp_foot(a):
    a = math.radians(a)
    return [0.0, -math.cos(a), math.sin(a)]


def tp_start():
    import messung
    from ablauf_lib import ankle_to, body, dir_to, hand_to
    from ablauf_lunge import LG_ANK
    from lib import fk
    p = body((0.0, 0.0, 0.66), 85.0, head=105.0)
    for sd, sx, ay in (('L', 1, 0.0), ('R', -1, 0.20)):
        p = ankle_to(p, sd, [sx * TP_X, ay, LG_ANK], pole=(0.0, -1.0, 0.0))
        p['foot' + sd] = dir_to('foot' + sd, _tp_foot(8.5))
    go = (1 - messung.GRIP) * 0.161
    p = hand_to(p, 'R', [-0.20, TP_BALL, 0.005 + go], (0.0, -0.3, 1.0), hand=[0.0, 0.0, -1.0])
    h, k = fk(p, ROOT0)['thighL']
    t = [h[i] + (k[i] - h[i]) * 0.15 for i in range(3)]
    t[2] += 0.07
    p = hand_to(p, 'L', t, (-0.3, 0.8, -0.6), hand=[0.0, 0.85, 0.3])
    return dict(p, BALLx=0.0, BALLy=TP_BALL, BALLz=TP_R)


def tp_release(arm):
    from ablauf_gang import _step_body
    B = _step_body(-0.62, 0.835, 30.0, {'R': (-0.40, 0.10), 'L': (-0.80, 0.0)})
    return sl_straight(B, [0.0, -math.cos(math.radians(arm)), math.sin(math.radians(arm))])


def tp_poses(solve=False):
    from ablauf_gang import _step_body, follow
    from ablauf_lib import joint
    from ablauf_sprint import drive, land, toe_off, trail, world_run
    S = tp_start()
    A = _step_body(-0.18, 0.83, 40.0, {'R': (-0.40, 0.0), 'L': (0.0, 0.06)})
    Sh = joint(A, 'upperarmR')
    A = sl_hold(A, [0.0, Sh[1] - 0.26, Sh[2] - 0.12], pole=(0.6, 0.4, -0.6))
    arm = _bisect(lambda a: tp_release(a)['BALLz'] - 1.20, -15.0, 5.0) if solve else TP_ARM
    B = tp_release(arm)
    rel = [B['BALLx'], B['BALLy'], B['BALLz']]
    th = math.radians(15.0)
    v = _bisect(lambda v: rel[2] + 5.0 * math.tan(th) - G / 2 * (5.0 / (v * math.cos(th))) ** 2 - TP_R, 1.0, 20.0)
    vy, vz = v * math.cos(th), v * math.sin(th)
    t_land = 5.0 / vy

    def ball_at(t):
        t = min(t, t_land)
        return [0.0, rel[1] - vy * t, max(rel[2] + vz * t - G / 2 * t * t, TP_R)]
    off = -0.80 + 0.171
    runs = [('P', (-0.40, 0.80), 40.0, toe_off('L', -0.171), drive('R', (-0.40, 0.80)), 'L', 8),
            ('R1', (-0.70, 0.82), 38.0, land('R', -0.55), trail('L', (-0.70, 0.82)), 'L', 6),
            ('Q1', (-1.15, 0.85), 35.0, toe_off('R', -0.72), drive('L', (-1.15, 0.85)), 'R', 8),
            ('L2', (-1.50, 0.87), 32.0, land('L', -1.35), trail('R', (-1.50, 0.87)), 'R', 0)]
    names = [('S', S, 10), ('A', A, 10), ('B', B, 6)]
    names += [(n, shift(world_run(h, ln, st, sw, af), (0.0, off, 0.0)), f) for n, h, ln, st, sw, af, f in runs]
    out, seq, t = {}, [], None
    for i, (name, p, f) in enumerate(names):
        if name == 'B':
            t = 0.0
        ball = ball_at(t) if t is not None else [p['BALLx'], p['BALLy'], p['BALLz']]
        out[name] = follow(p, ball)
        if t is not None:
            t += f / FPS
        if i + 1 < len(names):
            seq.append([name, names[i + 1][0], f])
    return out, seq, arm


_TP, _TP_SEQ, _ = tp_poses()
mv('ex-chest-push-from-3-point-stance', _TP,
   ('Dreipunktstand: Füße 34 cm Spur, rechter Fuß 20 cm zurück; Knie 90°, Hüfte 132°, Becken 66 cm; Rücken flach '
    'waagerecht; rechte Fingerspitzen am Boden neben dem Medizinball (Ø 30 cm, 4 kg, 40 cm vor den Fußspitzen), linker '
    'Unterarm auf dem linken Oberschenkel.',
    {'A': 'Schritt 1: rechter Fuß 60 cm vor, beide Hände ziehen den Ball zur Brust; Rumpf 40°.',
     'B': 'Schritt 2: linker Fuß 80 cm vor, Arme gestreckt nach vorn: der Ball verlässt die Hände 120 cm hoch.',
     'P': 'Auslaufen: Abdruck links.', 'R1': 'Erster Laufschritt rechts.', 'L2': 'Zweiter Laufschritt links.'},
    'Rücken flach im Start; die Ansicht geht mit.',
    'Rechte Fingerspitzen und Füße am Boden im Start; beim Laufen Flugphasen.'),
   _TP_SEQ,
   {'cam': [-3.4, -0.4, 0.90], 'target': [0.0, -0.4, 0.70], 'lens': 32},
   props=[{'t': 'ball', 'r': TP_R, 'pt': 'BALL', 'color': '#3B4A6B'}] +
         [__import__('geraete').rohr('p:FM%da' % i, 'p:FM%db' % i, 0.03, '#C8CCD4') for i in range(8)],
   soll={'S': {'knieL': (90, 3), 'huefteL': (132, 3), 'rumpf': (90, 2), 'ellbogenR': (15, 4)},
         'A': {'rumpf': (40, 2), 'ellbogenR': (127, 4)},
         'B': {'ellbogenR': (2, 4), 'rumpf': (30, 2)}})


# ---------- #2208/#2209 Brustpass aus dem Kniestand (einzeln und mit Wandabpraller) ----------
# Kniestand (Knie bei y 0, Kniegelenke 6 cm, Zehen aufgestellt), Gesäß über den Fersen: Oberschenkel 60° vor die
# Senkrechte gekippt (Hüfte 61°, Knie 156°), Rumpf aufrecht; Schultergelenke 79 cm (die Doku nannte 85 cm: bei Hüfte
# 60° sitzt das Becken auf 28 cm). Ball am Brustbein, Ellbogen seitlich. Stoß: Oberschenkel 10° vor, Rumpf 30° vor,
# Arme gestreckt nach vorn oben bis Ballmitte 95 cm (Schulter dann 120° gebeugt; die Doku nannte 60°, damit zeigten die
# Arme schräg nach unten und der Ball läge 50 cm hoch). Fallen gestreckt über die Knie: Hände setzen bei gestreckter
# Linie Knie–Schulter (56°) flach auf, 82 cm vor den Knien, und federn bis Schultergelenke 29 cm (74°, Ellbogen 120°;
# die Doku nannte 70 cm vor den Knien: dann lägen die Hände 17 cm hinter den Schultern).
KP_R = 0.15
KP_HANDS = 0.86                # palm: Griffmitte 82 cm vor den Knien
KP_ARM = 2.3                   # Arme beim Abwurf über der Waagerechten: Ballmitte 95 cm (bisect, solve=True)
KP_WALL = 2.0                  # Wand 2 m vor den Knien (#2208)
KP_E = 0.6                     # Ball verliert an der Wand 40 % seiner Geschwindigkeit
KP_OFF = 0.8                   # Szene mit Wand ins Bühnenlicht schieben


def kp_kneel(a, b, head):
    """Kniestand wie ablauf_anti_extension.kneel, Zehen aufgestellt mit dem Zehengelenk 4,6 cm hoch."""
    from ablauf_anti_extension import KN_Z, TUCK_SHIN, kneel
    az = KN_Z + 0.402 * TUCK_SHIN[2] / math.hypot(TUCK_SHIN[1], TUCK_SHIN[2])
    sb = (az - 0.046) / 0.173
    return kneel(a, b, head=head, foot=[0.0, -math.sqrt(1 - sb * sb), -sb])


def kp_chest(p, fwd=0.26, down=0.12, pole=(0.8, 0.2, -0.4)):
    from ablauf_lib import joint
    sh = joint(p, 'upperarmR')
    return sl_hold(p, [0.0, sh[1] - fwd, sh[2] - down], pole=pole)


def kp_release(arm):
    r = math.radians(arm)
    return sl_straight(kp_kneel(10.0, 30.0, 20.0), [0.0, -math.cos(r), math.sin(r)])


def kp_land(a):
    from ablauf_carry import palm
    p = kp_kneel(a, a, a + 12.0)
    for sd, sx in (('L', 1), ('R', -1)):
        p = palm(p, sd, sx * 0.165, KP_HANDS)
    return p


def kp_base(solve=False):
    S = kp_chest(kp_kneel(-60.0, 0.0, 0.0))
    arm = _bisect(lambda a: kp_release(a)['BALLz'] - 0.95, -5.0, 10.0) if solve else KP_ARM
    return S, kp_release(arm), kp_land(56.0), kp_land(74.0), arm


def _no_ball(p):
    return {k: v for k, v in p.items() if not k.startswith('BALL')}


def ball_frames(fig, ball, end, step=2):
    """Posen fig [(Bild, Name, Pose)] mit Ball: zwischen den Schlüsselbildern alle step Bilder eine Zwischenpose (wie
    render.py überblendet), in der der Ball auf ball(Bild) liegt (None = Ball der Pose)."""
    frames = sorted({f for f, _, _ in fig} | {f for f in range(fig[0][0], end, step) if ball(f) is not None})
    P, keys = {}, []
    for f in frames:
        i = max(j for j, (g, _, _) in enumerate(fig) if g <= f)
        g0, name, p0 = fig[i]
        if f == g0:
            p, key = p0, name
        else:
            g1, _, p1 = fig[i + 1] if i + 1 < len(fig) else (end, None, fig[0][2])
            p, key = lerp_pose(p0, p1, (f - g0) / (g1 - g0)), 'B%d' % f
        b = ball(f)
        if b is not None:
            p = dict(p, BALLx=b[0], BALLy=b[1], BALLz=b[2])
        P[key] = p
        keys.append((key, f))
    return P, [(n, (keys[i + 1][1] if i + 1 < len(keys) else end) - f) for i, (n, f) in enumerate(keys)]


def kp_single():
    S, R, H, D, _ = kp_base()
    u0, z0 = -R['BALLy'], R['BALLz']

    def ball(f):
        if f < 10:
            return None
        t = (f - 10) / FPS
        return (0.0, -(u0 + 5.0 * t), max(z0 + 2.0 * t - G / 2 * t * t, KP_R))
    fig = [(0, 'S', S), (10, 'R', R), (19, 'H', _no_ball(H)), (24, 'D', _no_ball(D))]
    return ball_frames(fig, ball, 48)


def kp_multiple():
    S, R, H, D, _ = kp_base()
    K = kp_chest(kp_kneel(5.0, 10.0, 5.0), fwd=0.45, down=0.05, pole=(0.6, 0.5, -0.6))
    ur, zr, uc, zc = -R['BALLy'], R['BALLz'], -K['BALLy'], K['BALLz']
    uw, T = KP_WALL - KP_R, 26 / FPS
    v1 = ((uw - ur) + (uw - uc) / KP_E) / T
    tw = (uw - ur) / v1
    vz = (zc - zr + G / 2 * T * T) / T

    def ball(f):
        if f < 10 or f > 36:
            return None
        t = (f - 10) / FPS
        u = ur + v1 * t if t <= tw else uw - KP_E * v1 * (t - tw)
        return (0.0, -u + KP_OFF, zr + vz * t - G / 2 * t * t)
    fig = [(0, 'S', S), (10, 'R', R), (18, 'H', _no_ball(H)), (22, 'D', _no_ball(D)), (36, 'K', K)]
    fig = [(f, n, dict(shift(p, (0.0, KP_OFF, 0.0)), **({'BALLy': p['BALLy'] + KP_OFF} if 'BALLy' in p else {})))
           for f, n, p in fig]
    P, keys = ball_frames(fig, ball, 58)
    return P, keys, zr + vz * vz / (2 * G)


_KP_SPEC = ('Kniestand auf der Matte, Knie hüftbreit, Zehen aufgestellt; Gesäß über den Fersen (Hüfte 61°, Knie 156°), '
            'Rumpf aufrecht, Schultergelenke 79 cm; Medizinball (Ø 30 cm, 4 kg) am Brustbein, Ellbogen seitlich.')
_KP_POSES = {'R': 'Stoß: Hüfte streckt sich nach vorn, Rumpf 30° vor, Arme gestreckt nach vorn oben; der Ball verlässt die '
                  'Hände 95 cm hoch.',
             'H': 'Fallen gestreckt über die Knie: die Hände setzen schulterbreit 82 cm vor den Knien flach auf.',
             'D': 'Liegestützlandung: Ellbogen federn bis 120°, Schultergelenke 29 cm.'}
_KP_SOLL = {'S': {'huefteR': (61, 3), 'rumpf': (0, 2)},
            'R': {'rumpf': (30, 2)},
            'D': {'ellbogenR': (120, 4), 'schulterR': (None, None, 29)}}
_KP_PROPS = [{'t': 'ball', 'r': KP_R, 'pt': 'BALL', 'color': '#3B4A6B'},
             {'t': 'box', 'loc': [0.0, -0.25, 0.006], 'scale': [0.45, 0.85, 0.006], 'color': '#2E3A4F'}]

_KM, _KM_KEYS, _KM_TOP = kp_multiple()
mv('ex-chest-push-multiple-response', _KM,
   (_KP_SPEC + ' Wand 2 m vor den Knien.',
    dict(_KP_POSES, K='Zurück in den Kniestand (Abdruck aus den Händen); der Ball prallt von der Wand zurück, die Hände '
                      'fangen ihn vor der Brust und nehmen ihn an die Brust.'),
    'Knie am Boden.',
    'Keine Pause zwischen den Würfen.'),
   bt_seq(_KM_KEYS),
   {'cam': [-4.6, -0.2, 0.80], 'target': [0.0, -0.2, 0.95], 'lens': 30},
   props=[{'t': 'ball', 'r': KP_R, 'pt': 'BALL', 'color': '#3B4A6B'},
          {'t': 'box', 'loc': [0.0, KP_OFF - 0.25, 0.006], 'scale': [0.45, 0.85, 0.006], 'color': '#2E3A4F'},
          {'t': 'box', 'loc': [0.0, KP_OFF - KP_WALL - 0.10, 1.5], 'scale': [0.9, 0.10, 1.5], 'color': '#5A5F6B'}],
   soll=_KP_SOLL)

_KS, _KS_KEYS = kp_single()
mv('ex-chest-push-single-response', _KS,
   (_KP_SPEC,
    dict(_KP_POSES, S='Zurück in den Kniestand (Abdruck aus den Händen), Ball wieder an der Brust.'),
    'Knie am Boden.',
    'Gesicht schlägt nicht auf.'),
   bt_seq(_KS_KEYS),
   {'cam': [-3.6, -0.25, 0.80], 'target': [0.0, -0.25, 0.55], 'lens': 32},
   props=_KP_PROPS,
   soll=_KP_SOLL)


# ---------- #2210 Tiefsprung mit Sprung auf die zweite Box ----------
# Box 1 (35 cm) hinten, Vorderkante bei y DJ_E1; Lücke 75 cm; Box 2 (60 cm) davor. Füße geschlossen (Sprunggelenke
# ±9 cm), Zehen 3 cm über der Vorderkante von Box 1. Rechts tritt über die Kante, beide Füße landen mitten in der
# Lücke auf den Ballen (Knie 20°) und fangen mit Knie 60° ab; sofort Absprung über die Ballen mit Armschwung, Flug mit
# angezogenen Knien (Füße über der Kante von Box 2), Landung mitten auf Box 2 mit Knie 30°, Abfangen bis Knie 80°,
# aufrichten. 2,0 s; danach beginnt der Clip wieder auf Box 1.
DJ_E1 = 0.40                   # Vorderkante Box 1
DJ_H1, DJ_H2, DJ_GAP = 0.35, 0.60, 0.75
DJ_E2 = DJ_E1 - DJ_GAP         # hintere (nahe) Kante Box 2
DJ_X = 0.09
DJ_A1 = DJ_E1 - 0.03 + 0.20    # Sprunggelenke auf Box 1 (Zehen 3 cm über der Kante)
DJ_A0 = DJ_E1 - DJ_GAP / 2 + 0.07  # Sprunggelenke in der Lücke (Fuß mittig)
DJ_A2 = DJ_E2 - 0.30           # Sprunggelenke auf Box 2


def dj_stand(hy, fy, knee, lean, arms, heel=0.0, up=0.0):
    return bj_stand(hy, fy, knee, lean, arms, heel=heel, up=up, x=DJ_X)


def dj_poses():
    S, zs = dj_stand(DJ_A1 + 0.02, DJ_A1, 5.0, 3.0, (0.0, 10.0), up=DJ_H1)
    legs = {'L': ('g', DJ_A1, 0.0, DJ_H1, 0.0, DJ_X), 'R': ('t', 30.0, 15.0, -20.0)}
    O, zo = knee_at(lambda z: gs_pose(DJ_A1 - 0.06, z, 5.0, legs, {'L': (10.0, 15.0), 'R': (-5.0, 15.0)}, head=0.0),
                    20.0, 'L', 0.70 + DJ_H1, 1.00 + DJ_H1)
    D, zd = dj_stand(DJ_A0 + 0.10, DJ_A0, 20.0, 10.0, (30.0, 15.0), heel=0.05)
    F = bj_air((DJ_A1 + DJ_A0) / 2 + 0.05, (zo + zd) / 2 + 0.02, ('t', 10.0, 15.0, -30.0), (20.0, 15.0), 8.0)
    L, zl = dj_stand(DJ_A0 + 0.12, DJ_A0, 60.0, 30.0, (-40.0, 10.0))
    T, zt = dj_stand(DJ_A0 - 0.18, DJ_A0, 5.0, 15.0, (110.0, 10.0), heel=0.15)
    D2, zd2 = dj_stand(DJ_A2 + 0.12, DJ_A2, 30.0, 20.0, (90.0, 10.0), heel=0.03, up=DJ_H2)
    L2, zl2 = dj_stand(DJ_A2 + 0.08, DJ_A2, 80.0, 35.0, (70.0, 10.0), up=DJ_H2)
    U, _ = dj_stand(DJ_A2 + 0.02, DJ_A2, 5.0, 3.0, (0.0, 10.0), up=DJ_H2)
    f0, f1 = 17, 26
    zf, apex = ballistic(zt, zd2, f1 - f0)
    y0, y1 = DJ_A0 - 0.18, DJ_A2 + 0.12
    keys = [(0, 'S', S), (4, 'O', O), (6, 'F', F), (8, 'D', D), (13, 'L', L), (f0, 'T', T)]
    for f, legs, arms, lean in ((19, ('t', 75.0, 115.0, -10.0), (100.0, 20.0), 15.0),
                                (22, ('t', 85.0, 115.0, -10.0), (85.0, 20.0), 20.0),
                                (24, ('t', 70.0, 80.0, 0.0), (85.0, 15.0), 18.0)):
        u = (f - f0) / (f1 - f0)
        keys.append((f, 'A%d' % f, bj_air(y0 + (y1 - y0) * u, zf(f - f0), legs, arms, lean)))
    keys += [(f1, 'D2', D2), (32, 'L2', L2), (42, 'U', U)]
    keys = [(n, (keys[i + 1][0] if i + 1 < len(keys) else 48) - f, p) for i, (f, n, p) in enumerate(keys)]
    return {n: p for n, _, p in keys}, [(n, f) for n, f, _ in keys], (zs, zl, apex, zl2)


_DJ, _DJ_KEYS, _DJ_Z = dj_poses()
mv('ex-depth-jump-leap', _DJ,
   ('Box 1 (35 cm) und Box 2 (60 cm) hintereinander, Lücke 75 cm; Stand auf Box 1, Füße geschlossen, Zehen 3 cm über '
    'der Vorderkante, Arme hängen seitlich; Becken 129 cm.',
    {'O': 'Rechter Fuß tritt über die Kante, der linke bleibt bis zuletzt auf der Box.',
     'D': 'Landung beidbeinig mitten in der Lücke auf den Ballen, Knie 20°.',
     'L': 'Abfangen: Knie 60°, Becken 81 cm, Arme hinten.',
     'T': 'Sofort Absprung über die Ballen, Arme schwingen vor.',
     'A19': 'Füße mit angezogenen Knien 72 cm hoch über der Kante von Box 2.',
     'A22': 'Scheitel: Becken 154 cm.',
     'D2': 'Landung mitten auf Box 2, Knie 30°.',
     'L2': 'Abfangen: Knie 80°, Becken 133 cm; dann aufrichten.'},
    'Füße geschlossen.',
    'Nicht von Box 1 abspringen; Füße streifen die Kante nicht.'),
   bt_seq(_DJ_KEYS),
   {'cam': [-3.4, 0.0, 1.10], 'target': [0.0, 0.0, 0.95], 'lens': 28},
   props=__import__('geraete').kasten(0.0, DJ_E1 + 0.61, hoehe=DJ_H1) + __import__('geraete').kasten(0.0, DJ_E2, hoehe=DJ_H2),
   soll={'D': {'knieR': (20, 2)}, 'L': {'knieR': (60, 2), 'becken': (None, None, 81)},
         'D2': {'knieR': (30, 2)}, 'L2': {'knieR': (80, 2), 'becken': (None, None, 133)}})


# ---------- #2211 Anfersersprung beidbeinig ----------
# Stand hüftbreit (Sprunggelenke ±12 cm), Knie 15°; Gegenbewegung Knie 45°, Arme hinten; Absprung über die Ballen mit
# Armschwung vor und hoch; im Flug Hüfte gestreckt, Knie 140°, Fersen am Gesäß; Landung auf den Ballen mit Knie 30°.
BK_X = 0.12


def bk_poses():
    S, zs = bj_stand(0.03, 0.0, 15.0, 3.0, (0.0, 10.0), x=BK_X)
    C, zc = bj_stand(0.08, 0.0, 45.0, 25.0, (-50.0, 10.0), x=BK_X)
    T, zt = bj_stand(-0.02, 0.0, 5.0, 5.0, (120.0, 10.0), heel=0.15, x=BK_X)
    D, zd = bj_stand(0.02, 0.0, 30.0, 12.0, (40.0, 15.0), heel=0.05, x=BK_X)
    f0, f1 = 8, 16
    zf, apex = ballistic(zt, zd, f1 - f0)
    keys = [(0, 'S', S), (5, 'C', C), (f0, 'T', T)]
    for f, legs, arms in ((10, ('t', 0.0, 100.0, -40.0), (140.0, 10.0)),
                          (12, ('t', 0.0, 140.0, -45.0), (150.0, 10.0)),
                          (14, ('t', 0.0, 80.0, -40.0), (110.0, 10.0))):
        keys.append((f, 'A%d' % f, bj_air(0.0, zf(f - f0), legs, arms, 0.0)))
    keys += [(f1, 'D', D)]
    keys = [(n, (keys[i + 1][0] if i + 1 < len(keys) else 24) - f, p) for i, (f, n, p) in enumerate(keys)]
    return {n: p for n, _, p in keys}, [(n, f) for n, f, _ in keys], (zs, zc, apex, zd)


_BK, _BK_KEYS, _BK_Z = bk_poses()
mv('ex-double-leg-butt-kick', _BK,
   ('Stand hüftbreit, Knie 15°, Arme hängen; Becken 93 cm.',
    {'C': 'Gegenbewegung: Knie 45°, Becken 87 cm, Arme nach hinten.',
     'T': 'Absprung über die Ballen, Arme schwingen vor und hoch.',
     'A12': 'Anfersen: Hüfte gestreckt, Knie 140°, Fersen am Gesäß (Sprunggelenke 99 cm hoch), Becken 114 cm, Rumpf aufrecht.',
     'D': 'Knie öffnen sich, Landung auf den Ballen, Knie 30°.'},
    'Rumpf aufrecht, Knie zeigen nach unten.',
    'Knie nicht nach vorn ziehen.'),
   bt_seq(_BK_KEYS),
   {'cam': [-3.4, 0.0, 1.00], 'target': [0.0, 0.0, 0.95], 'lens': 35},
   soll={'S': {'knieR': (15, 2)}, 'C': {'knieR': (45, 2)}, 'A12': {'knieR': (140, 2), 'huefteR': (0, 2)},
         'D': {'knieR': (30, 2)}})


# ---------- #2212 Double Unders ----------
# Springseil 275 cm (#1913) wie #2170, schneller: das Seil dreht gleichmäßig zwei Umläufe je Sprung (0,58 s = 14
# Bilder, ein Umlauf 0,29 s; die Doku nannte 0,2 s: dann liefe das Seil dreimal je Sprung). Füße geschlossen auf den
# Ballen; Oberarme am Körper, Ellbogen 80°, Griffe 30 cm neben der Mitte auf Hüfthöhe. Absprung nach 3 Bildern, Flug
# 0,35 s mit Füßen 15 cm hoch (Knie 10°); das Seil läuft kurz nach dem Absprung und kurz vor der Landung unter den
# Füßen durch; Landung auf den Ballen mit Knie 15°.
DU_N = 14
DU_T0, DU_T1 = 3 / FPS, 3 / FPS + 0.35
DU_DZ = 0.40                   # Griffe unter den Schultern (Ellbogen 80°)
DU_TOP = 2.15                  # Scheitel des Seilbogens über dem Kopf im Sprung


def du_pose(t):
    import messung
    from ablauf_carry import arm_exact
    from ablauf_gang import JR_Y, jr_rope
    from ablauf_lib import joint
    period = DU_N / FPS / 2
    phi = (180.0 + 360.0 * (t - (DU_T0 + 0.03)) / period) % 360.0
    if DU_T0 <= t <= DU_T1:
        lift, knee = G / 2 * (t - DU_T0) * (DU_T1 - t), 10.0
    else:
        lift, knee = 0.0, 15.0 if t > DU_T1 else 15.0 - 5.0 * t / DU_T0
    legs = {sd: ('g', 0.0, 0.07, lift) for sd in 'LR'}
    at = lambda z: gs_pose(0.0, z, 2.0, legs, head=0.0)
    p = at(_bisect(lambda z: messung.winkel(at(z), ROOT0)[0]['knieR'] - knee, 0.85 + lift, 1.10 + lift))
    a = math.radians(phi)
    for sd, sx in (('L', 1), ('R', -1)):
        sh = joint(p, 'upperarm' + sd)
        c0 = [sx * 0.30 - sh[0], -0.20, -DU_DZ]
        h = [sx * 0.30, sh[1] - 0.20 - 0.05 * math.sin(a), sh[2] - DU_DZ + 0.05 * math.cos(a)]
        k = math.sqrt(sum(v * v for v in c0)) / math.sqrt(sum((h[i] - sh[i]) ** 2 for i in range(3)))
        h = [sh[i] + (h[i] - sh[i]) * k for i in range(3)]     # Kreis aus dem Handgelenk: Ellbogen bleibt 80°
        p = arm_exact(p, sd, h, [sx * 0.6, 0.6, -1.0])
        p['JH%s0x' % sd], p['JH%s0y' % sd], p['JH%s0z' % sd] = h[0], h[1], h[2] + 0.06
        p['JH%s1x' % sd], p['JH%s1y' % sd], p['JH%s1z' % sd] = h[0] + sx * 0.03, h[1] - 0.02, h[2] - 0.085
    return jr_rope(p, phi, top=DU_TOP)


_DU = {'U%02d' % k: du_pose(k / FPS) for k in range(DU_N)}
mv('ex-double-unders', _DU,
   ('Stand mit geschlossenen Füßen auf den Ballen; Oberarme am Körper, Ellbogen 80°, Griffe 30 cm neben der '
    'Körpermitte auf 111 cm; Seil hinter dem Körper.',
    {'U03': 'Absprung über die Ballen, Knie 10°.',
     'U04': 'Erster Durchschlag: das Seil läuft unter den Füßen durch.',
     'U07': 'Füße 15 cm hoch; Seil über dem Kopf.',
     'U11': 'Zweiter Durchschlag kurz vor der Landung.',
     'U12': 'Landung auf den Ballen, Knie 15°.'},
    'Oberarme am Körper, Rumpf aufrecht.',
    'Ballen am Boden außer im Sprung; Fersen setzen nie auf.'),
   [['U%02d' % k, 'U%02d' % ((k + 1) % DU_N), 1] for k in range(DU_N)] * 10,
   {'cam': [-1.9, -3.3, 1.00], 'target': [0.0, 0.0, 1.00], 'lens': 30},
   props=__import__('geraete').springseil(),
   soll={'U00': {'ellbogenR': (80, 3), 'ellbogenL': (80, 3), 'knieR': (15, 2)}, 'U07': {'knieR': (10, 2)}})


# ---------- #2213 Drop Push ----------
# Zwei Stepper-Plattformen (15 cm, quer 40 cm breit, Innenkanten 75 cm auseinander). Hoher Stütz: Füße auf den Zehen
# (Sprunggelenke bei y 0), Körper gerade, Hände flach auf den Plattformen (Griffmitten ±47,5 cm) unter den Schultern,
# Arme gestreckt. Kleiner Stoß (Hände 3 cm hoch), die Hände fallen je 30 cm nach innen und 15 cm tiefer auf den Boden
# (±17,5 cm), Landung mit gebeugten Armen und Abfangen bis Ellbogen 90°; explosiv hochdrücken und zurück auf die
# Plattformen.
DP_H = 0.15
DP_IN = 0.375
DP_W = 0.40
DP_XO, DP_XI = 0.475, 0.175
DP_HY = 1.23                   # palm: Hände unter den Schultern des Stützes auf den Plattformen (fest)


def dp_pose(alpha, hx, up, head=None):
    import ablauf_anti_extension as A
    from ablauf_carry import palm
    p = A.pike(alpha, 0, head=90 - alpha + 12 if head is None else head)
    for sd, sx in (('L', 1), ('R', -1)):
        p = palm(p, sd, sx * hx, DP_HY, up=up)
    return p


def dp_elbow(alpha, hx, up):
    import messung
    return messung.winkel(dp_pose(alpha, hx, up), ROOT0)[0]['ellbogenR']


def dp_solve():
    """Beinwinkel: gestreckte Arme auf den Plattformen, Aufsetzen (Ellbogen 25°) und unten (90°) am Boden, Landung
    zurück auf den Plattformen (30°)."""
    return (_bisect(lambda a: dp_elbow(a, DP_XO, DP_H) - 3.0, 10.0, 40.0),
            _bisect(lambda a: dp_elbow(a, DP_XI, 0.0) - 25.0, 10.0, 30.0),
            _bisect(lambda a: dp_elbow(a, DP_XI, 0.0) - 90.0, 0.0, 30.0),
            _bisect(lambda a: dp_elbow(a, DP_XO, DP_H) - 30.0, 10.0, 40.0))


DP_A = (24.47, 21.41, 14.19, 23.35)   # dp_solve()


def dp_poses():
    top, touch, low, back = DP_A
    keys = [(0, 'S', dp_pose(top, DP_XO, DP_H)), (5, 'P', dp_pose(top + 1.5, DP_XO, DP_H + 0.03)),
            (8, 'F', dp_pose(top - 2.0, (DP_XO + DP_XI) / 2, DP_H / 2 + 0.03)), (11, 'L', dp_pose(touch, DP_XI, 0.0)),
            (22, 'D', dp_pose(low, DP_XI, 0.0)), (30, 'U', dp_pose(top + 3.0, (DP_XO + DP_XI) / 2, DP_H + 0.06)),
            (36, 'R', dp_pose(back, DP_XO, DP_H))]
    return {n: p for _, n, p in keys}, [(n, (keys[i + 1][0] if i + 1 < len(keys) else 48) - f)
                                        for i, (f, n, _) in enumerate(keys)]


_DP, _DP_KEYS = dp_poses()
mv('ex-drop-push', _DP,
   ('Zwei Stepper-Plattformen (15 cm), Innenkanten 75 cm auseinander; hoher Stütz mit den Händen flach auf den '
    'Plattformen (Handmitten 95 cm auseinander) unter den Schultern, Arme gestreckt, Füße auf den Zehen, Körper gerade; '
    'Schultergelenke 63 cm.',
    {'P': 'Kleiner Stoß aus den Armen: die Hände heben 3 cm ab.',
     'F': 'Fallen: die Hände wandern je 30 cm nach innen und 15 cm tiefer.',
     'L': 'Landung schulterbreit auf dem Boden mit leicht gebeugten Armen (Ellbogen 25°).',
     'D': 'Abfangen bis Ellbogen 90°: Schultergelenke 40 cm, Brust 18 cm über dem Boden.',
     'U': 'Explosiv hochdrücken: die Hände verlassen den Boden und wandern nach außen oben.',
     'R': 'Landung auf den Plattformen mit Ellbogen 30°, dann Arme strecken.'},
    'Körperlinie.',
    'Nicht mit gestreckten Armen landen.'),
   bt_seq(_DP_KEYS),
   {'cam': [-2.4, -2.6, 0.70], 'target': [0.0, -0.70, 0.35], 'lens': 30},
   props=[q for sx in (1, -1) for q in __import__('geraete').stepper(sx * (DP_IN + DP_W / 2), -(DP_HY - 0.04) + 0.30,
                                                                       hoehe=DP_H, breit=DP_W, tief=0.60)],
   soll={'S': {'ellbogenR': (3, 3), 'schulterR': (None, None, 63)}, 'L': {'ellbogenR': (25, 3)},
         'D': {'ellbogenR': (90, 3), 'schulterR': (None, None, 40)}, 'R': {'ellbogenR': (30, 3)}})


# ---------- #2214 Box Jump aus dem Sitz mit Kurzhantel ----------
# Flachbank quer (44 cm), Kasten 45 cm (#1897) mit der Vorderkante 60 cm vor den Zehen (Sprunggelenke bei y 0).
# Kurzhantel 8 kg senkrecht vor der Brust (Griffmitte 13 cm vor und 18 cm unter der Schultermitte), beide Hände unter
# dem oberen Kopf. Sitz auf der Bankkante mit Knie 90°, Schienbeine senkrecht; vorlehnen auf 40°; aus dem Sitz
# abspringen, Knie im Flug anziehen, Landung mitten auf dem Kasten mit Knie 80°; aufrichten, rückwärts hinuntersteigen
# (rechts, dann links) und wieder hinsetzen.
SB_X = 0.12
SB_H = 0.45
SB_EDGE = -0.80                # Vorderkante des Kastens (Zehen bei −0,20)
SB_TOP = -1.08                 # Sprunggelenke auf dem Kasten
SB_SEAT = 0.39                 # Becken über der Bankkante: Gesäß liegt auf dem Polster (Netzprüfung)
SB_DB = (0.28, 0.09, 0.05)     # Länge, Kopf, Kopf-Radius (8 kg)


def sb_db(p):
    """Hantel senkrecht vor der Brust: Pose-Punkt DB (Griffmitte), Hände unter dem oberen Kopf."""
    from ablauf_lib import hand_to
    from lib import at, chest_frame
    fr = chest_frame(p, ROOT0)
    c = at(fr, 0.13, -0.18, 0.0)
    q = dict(p, DBx=c[0], DBy=c[1], DBz=c[2])
    z = c[2] + SB_DB[0] / 2 - SB_DB[1] - 0.035
    for sd, sx in (('L', 1), ('R', -1)):
        q = hand_to(q, sd, [c[0] + sx * 0.035, c[1] + 0.01, z], [sx * 0.4, 0.3, -1.0], hand=[-sx * 0.3, -0.2, 0.9])
    return q


def sb_props():
    a, h, r = SB_DB[0] / 2, SB_DB[1], SB_DB[2]

    def at(d):
        return {'at': 'p:DB', 'off': [0.0, 0.0, d]}
    G_ = __import__('geraete')
    return [G_.rohr(at(-a + h), at(a - h), 0.0165, '#8A8F99', 1.0), G_.rohr(at(-a), at(-a + h), r, '#24272F'),
            G_.rohr(at(a - h), at(a), r, '#24272F')]


def sb_seat(lean):
    legs = {sd: ('g', 0.0, 0.0, 0.0, 0.0, SB_X) for sd in 'LR'}
    p, z = knee_at(lambda z: gs_pose(SB_SEAT, z, lean, legs, head=0.0), 90.0, 'R', 0.35, 0.70)
    return sb_db(p), z


def sb_poses():
    S, zs = sb_seat(5.0)
    V, _ = sb_seat(40.0)
    T, zt = bj_stand(-0.10, 0.0, 5.0, 25.0, (0.0, 10.0), heel=0.15, x=SB_X)
    D, zd = bj_stand(SB_TOP + 0.12, SB_TOP, 25.0, 20.0, (0.0, 10.0), heel=0.03, up=SB_H, x=SB_X)
    L, zl = bj_stand(SB_TOP + 0.10, SB_TOP, 80.0, 35.0, (0.0, 10.0), up=SB_H, x=SB_X)
    U, _ = bj_stand(SB_TOP + 0.02, SB_TOP, 5.0, 3.0, (0.0, 10.0), up=SB_H, x=SB_X)
    zf, apex = ballistic(zt, zd, 10)
    keys = [(0, 'S', S), (10, 'V', V), (14, 'T', sb_db(T))]
    for f, legs in ((16, ('t', 70.0, 110.0, -10.0)), (19, ('t', 85.0, 120.0, -10.0)), (22, ('t', 60.0, 70.0, -5.0))):
        u = (f - 14) / 10
        keys.append((f, 'A%d' % f, sb_db(bj_air(-0.10 + (SB_TOP + 0.22) * u, zf(f - 14), legs, (0.0, 10.0), 25.0))))
    legs = {'L': ('g', SB_TOP, 0.0, SB_H, 0.0, SB_X), 'R': ('g', -0.25, 0.20, 0.0, 0.0, SB_X)}
    R1, _ = knee_at(lambda z: gs_pose(-0.62, z, 12.0, legs, head=0.0), 3.0, 'R', 0.80, 1.25)
    legs = {'R': ('g', -0.25, 0.0, 0.0, 0.0, SB_X), 'L': ('g', 0.0, 0.08, 0.0, 0.0, SB_X)}
    R2, _ = knee_at(lambda z: gs_pose(-0.15, z, 5.0, legs, head=0.0), 10.0, 'R', 0.80, 1.00)
    E, _ = bj_stand(0.03, 0.0, 10.0, 5.0, (0.0, 10.0), x=SB_X)
    Q, _ = bj_stand(0.25, 0.0, 70.0, 35.0, (0.0, 10.0), x=SB_X)
    keys += [(24, 'D', sb_db(D)), (34, 'L', sb_db(L)), (42, 'U', sb_db(U)), (54, 'R1', sb_db(R1)), (62, 'R2', sb_db(R2)),
             (68, 'E', sb_db(E)), (76, 'Q', sb_db(Q))]
    keys = [(n, (keys[i + 1][0] if i + 1 < len(keys) else 84) - f, p) for i, (f, n, p) in enumerate(keys)]
    return {n: p for n, _, p in keys}, [(n, f) for n, f, _ in keys], (zs, zt, apex, zl)


_SB, _SB_KEYS, _SB_Z = sb_poses()
mv('ex-dumbbell-seated-box-jump', _SB,
   ('Sitz auf der Kante einer Flachbank (44 cm), Knie 90°, Schienbeine senkrecht, Füße hüftbreit flach; Becken 53 cm; '
    'Kurzhantel 8 kg senkrecht vor dem Brustbein, beide Hände unter dem oberen Kopf; Kasten 45 cm, Vorderkante 60 cm '
    'vor den Zehen.',
    {'V': 'Vorlehnen: Rumpf 40° vor, Gewicht auf die Füße.',
     'T': 'Aus dem Sitz explosiv abspringen.',
     'A19': 'Knie angezogen über der Kante; Becken bis 146 cm.',
     'D': 'Landung mitten auf dem Kasten.',
     'L': 'Abfangen mit Knie 80°, Becken 118 cm, 137 cm vor dem Sitz.',
     'R1': 'Aufgerichtet, rechter Fuß steigt rückwärts hinunter.',
     'R2': 'Linker Fuß folgt.',
     'Q': 'Wieder hinsetzen.'},
    'Hantel am Körper.',
    'Kein Schwung mit den Armen.'),
   bt_seq(_SB_KEYS),
   {'cam': [-4.0, -0.30, 1.00], 'target': [0.0, -0.30, 0.80], 'lens': 32},
   props=__import__('geraete').flachbank(0.0, SB_SEAT - 0.08 + 0.145, laengs='x') +
         __import__('geraete').kasten(0.0, SB_EDGE, hoehe=SB_H) + sb_props(),
   soll={'S': {'knieR': (90, 2)}, 'V': {'rumpf': (40, 2)}, 'L': {'knieR': (80, 2)}})


# ---------- #2215 Sprungkniebeuge ohne Gewicht ----------
# Stand schulterbreit (Sprunggelenke ±15 cm, Spitzen 10° außen), Unterarme vor der Brust gekreuzt (Hände an den
# gegenüberliegenden Schultern). Beuge bis Knie 110° mit waagerechten Oberschenkeln, Rumpf 30° vor; explosive
# Streckung über die Ballen, Flug 8 Bilder, Landung auf den Ballen und gleich in die nächste Beuge; nach zwei Sprüngen
# aufrichten.
JS_X = 0.15


def js_arms(p):
    from ablauf_lib import hand_body
    for sd, front in (('L', 0.10), ('R', 0.15)):
        p = hand_body(p, sd, (front, -0.05, -0.14), (1.0, -0.7, 0.3), hand=(0.0, 0.3, -1.0))
    return p


def js_stand(hy, knee, lean, heel=0.0):
    legs = {sd: ('g', 0.0, heel, 0.0, 0.0, JS_X, 10.0) for sd in 'LR'}
    p, z = knee_at(lambda z: gs_pose(hy, z, lean, legs, head=-lean * 0.6), knee, 'R', 0.40, 1.10)
    return js_arms(p), z


def js_low(solve=False):
    """Becken so weit hinter den Sprunggelenken, dass die Oberschenkel bei Knie 110° waagerecht liegen."""
    from ablauf_lib import joint
    if not solve:
        return JS_LOW

    def tilt(hy):
        p, _ = js_stand(hy, 110.0, 30.0)
        return joint(p, 'thighR')[2] - joint(p, 'shinR')[2]
    return _bisect(tilt, 0.05, 0.40)


JS_LOW = 0.2897                # js_low(True)


def js_poses():
    S, zs = js_stand(0.02, 5.0, 2.0)
    Q, zq = js_stand(js_low(), 110.0, 30.0)
    T, zt = js_stand(-0.02, 5.0, 8.0, heel=0.15)
    D, zd = js_stand(0.0, 20.0, 10.0, heel=0.05)
    zf, apex = ballistic(zt, zd, 8)
    A = js_arms(gs_pose(-0.01, zf(4), 5.0, {sd: ('t', 5.0, 10.0, -30.0) for sd in 'LR'}, head=-3.0))
    keys = [(0, 'S', S)]
    for k, f0 in enumerate((19, 42)):
        keys += [(f0, 'Q%d' % k, Q), (f0 + 3, 'T%d' % k, T), (f0 + 7, 'A%d' % k, A), (f0 + 11, 'D%d' % k, D)]
    keys = [(n, (keys[i + 1][0] if i + 1 < len(keys) else 72) - f, p) for i, (f, n, p) in enumerate(keys)]
    return {n: p for n, _, p in keys}, [(n, f) for n, f, _ in keys], (zs, zq, apex, zd)


_JS, _JS_KEYS, _JS_Z = js_poses()
mv('ex-freehand-jump-squat', _JS,
   ('Stand schulterbreit, Spitzen leicht außen; Unterarme vor der Brust gekreuzt, Hände an den gegenüberliegenden '
    'Schultern; Becken 93 cm.',
    {'Q0': 'Kniebeuge: Knie 110°, Oberschenkel waagerecht, Becken 46 cm, Rumpf 30° vor.',
     'T0': 'Explosive Streckung über die Ballen; Arme bleiben gekreuzt.',
     'A0': 'Flug: Becken 114 cm, Zehen 20 cm über dem Boden.',
     'D0': 'Weiche Landung auf den Ballen, Knie 20°, gleich in die nächste Beuge.',
     'D1': 'Nach dem zweiten Sprung aufrichten.'},
    'Arme gekreuzt, Kopf hoch.',
    'Kein Armschwung.'),
   bt_seq(_JS_KEYS),
   {'cam': [-1.9, -3.3, 1.00], 'target': [0.0, 0.0, 0.85], 'lens': 32},
   soll={'Q0': {'knieR': (110, 2), 'rumpf': (30, 2), 'becken': (None, None, 46)}, 'D0': {'knieR': (20, 2)}})


# ---------- #2216 Froschsprünge ----------
# Tiefe Hocke (Knie 120°, Becken 45 cm, Rumpf 20° vor), Hände am Hinterkopf, Ellbogen seitlich; Füße schulterbreit,
# Spitzen 15° außen. Absprung schräg nach vorn oben (Becken bis 90 cm, 30 cm vor den Füßen), Flug 6 Bilder mit
# angezogenen Knien, Landung 90 cm weiter auf den Ballen (Knie 40°), tief in die Hocke. Ein Sprung 22 Bilder (0,92 s),
# drei im Clip; die Ansicht geht mit, Querstriche FH alle 90 cm.
FH_X = 0.15
FH_STEP = 0.90
FH_N = 7


def fh_hands(p):
    from ablauf_lib import hand_body
    for sd in 'LR':
        p = hand_body(p, sd, (-0.06, 0.29, 0.05), (-0.1, 0.4, 1.0), hand=(0.2, 0.5, -0.8))
    return p


def fh_low(solve=False):
    """Becken hinter den Sprunggelenken, bei dem die Hocke mit Knie 120° auf 45 cm sitzt."""
    if not solve:
        return FH_LOW
    import messung
    legs = {sd: ('g', 0.0, 0.0, 0.0, 0.0, FH_X, 15.0) for sd in 'LR'}
    at = lambda hy: knee_at(lambda z: gs_pose(hy, z, 20.0, legs, head=-10.0), 120.0, 'R', 0.30, 0.80)[0]
    return _bisect(lambda hy: messung.winkel(at(hy), ROOT0)[1]['becken'][2] - 45.0, 0.0, 0.40)


FH_LOW = 0.2001                # fh_low(True)


def fh_follow(p):
    from ablauf_gang import _hip_y
    hy = _hip_y(p)
    q = dict(p, dy=p['dy'] - hy)
    for i in range(FH_N):
        y = (i * FH_STEP - hy) % (FH_N * FH_STEP) - FH_N * FH_STEP / 2
        z = 0.0 if -2.6 < y < 2.0 else -0.30
        q.update({'FH%dax' % i: -0.60, 'FH%day' % i: y, 'FH%daz' % i: z,
                  'FH%dbx' % i: 0.60, 'FH%dby' % i: y, 'FH%dbz' % i: z})
    return q


def fh_poses():
    legs = lambda fy, heel: {sd: ('g', fy, heel, 0.0, 0.0, FH_X, 15.0) for sd in 'LR'}
    Q, zq = knee_at(lambda z: gs_pose(fh_low(), z, 20.0, legs(0.0, 0.0), head=-10.0), 120.0, 'R', 0.30, 0.80)
    T = gs_pose(-0.30, 0.90, 25.0, legs(0.0, 0.15), head=-15.0)
    L, zl = knee_at(lambda z: gs_pose(-FH_STEP + 0.10, z, 15.0, legs(-FH_STEP, 0.05), head=-8.0), 40.0, 'R', 0.60, 1.00)
    zf, apex = ballistic(0.90, zl, 6)
    y0, y1 = -0.30, -FH_STEP + 0.10
    rep = [(0, 'Q', Q), (6, 'T', T)]
    for f, lg in ((8, ('t', 50.0, 80.0, -20.0)), (10, ('t', 60.0, 100.0, -15.0))):
        u = (f - 6) / 6
        rep.append((f, 'F%d' % f, gs_pose(y0 + (y1 - y0) * u, zf(f - 6), 20.0, {sd: lg for sd in 'LR'}, head=-12.0)))
    rep.append((12, 'L', L))
    P, keys = {}, []
    for k in range(3):
        for f, n, p in rep:
            P['%s%d' % (n, k)] = fh_follow(fh_hands(shift(p, (0.0, -FH_STEP * k, 0.0))))
            keys.append(('%s%d' % (n, k), f + 22 * k))
    keys = [(n, (keys[i + 1][1] if i + 1 < len(keys) else 66) - f) for i, (n, f) in enumerate(keys)]
    return P, keys, (zq, apex, zl)


_FH, _FH_KEYS, _FH_Z = fh_poses()
mv('ex-frog-hops', _FH,
   ('Tiefe Hocke: Knie 120°, Becken 45 cm, Rumpf 20° vor; Füße schulterbreit, Spitzen leicht außen; Hände am '
    'Hinterkopf, Ellbogen seitlich.',
    {'T0': 'Absprung schräg nach vorn oben: Becken steigt auf 91 cm.',
     'F100': 'Flug: Knie ziehen wieder an, Zehen 20 bis 30 cm über dem Boden, Becken bis 98 cm.',
     'L0': 'Landung 90 cm weiter vorn auf den Ballen, Knie 40°.',
     'Q1': 'Tief in die Hocke; sofort der nächste Sprung.'},
    'Hände am Kopf, Rumpf aufrecht; die Ansicht geht mit.',
    'Keine hohen Sprünge.'),
   bt_seq(_FH_KEYS),
   {'cam': [-3.4, 0.0, 0.80], 'target': [0.0, 0.0, 0.65], 'lens': 32},
   props=[__import__('geraete').rohr('p:FH%da' % i, 'p:FH%db' % i, 0.02, '#C8CCD4') for i in range(FH_N)],
   soll={'Q0': {'knieR': (120, 2), 'rumpf': (20, 2), 'becken': (None, None, 45)}, 'L0': {'knieR': (40, 2)}})


# ---------- #2217 Box Jump nach vorn ----------
# Wie #2203 (Ablauf und Zeiten gleich), Kasten 60 cm mit der Vorderkante 45 cm vor den Zehen (Sprunggelenke bei y 0),
# Landung mit ganzen Sohlen (Fersen 10 cm hinter der Vorderkante, Sprunggelenke 80 cm vor dem Start), Knie 85°.
FB_EDGE = -0.65
FB_TOP = -0.80
_FB, _FB_KEYS, _ = bjx_poses(top=FB_TOP, q_knee=85.0)
mv('ex-front-box-jump', _FB,
   ('Kasten 60 cm, Vorderkante 45 cm vor den Zehen; Stand schulterbreit, Knie 15°, Arme hängen.',
    {'C': 'Kurze Kniebeuge: Knie 70°, Arme hinten.',
     'T': 'Explosive Streckung über die Ballen, Arme schwingen vor.',
     'A19': 'Flug: Knie angezogen, Füße über der Kante.',
     'Q': 'Landung leise mit ganzen Fußsohlen auf der Box, Knie 85°, Arme vor.',
     'U': 'Aufrichten auf der Kiste.',
     'R1': 'Rechter Fuß steigt rückwärts hinunter.',
     'R2': 'Linker Fuß folgt auf den Startplatz.',
     'R3': 'Rechter Fuß schließt an.'},
    'Knie über den Füßen bei der Landung.',
    'Knie nicht nach innen.'),
   bt_seq(_FB_KEYS),
   {'cam': [-4.0, -0.40, 1.10], 'target': [0.0, -0.40, 0.85], 'lens': 32},
   props=__import__('geraete').kasten(0.0, FB_EDGE, hoehe=BJX_H),
   soll={'C': {'knieR': (70, 2)}, 'Q': {'knieR': (85, 2)}})


# ---------- #2218 Sprünge über Hütchen bzw. Minihürden, #2219 Hürdensprünge ----------
# Beidbeinige Sprünge über eine Reihe von Hindernissen im Abstand D: Sprunggelenke vor dem Absprung D/2 vor dem
# Hindernis, Landung D/2 dahinter auf den Ballen, abfangen und sofort weiter. Die Ansicht geht mit; die Hindernisse
# sind Pose-Punkte (Name<i>), die mit der Ansicht wandern und außerhalb des Bildes versinken.
HC = {'D': 0.90, 'n': 6, 'ext': 4, 'land': 11, 'per': 17, 'tuck': ('t', 60.0, 90.0, -20.0), 'arm': 50.0,
      'cone': True, 'h': 0.25, 'name': 'HC', 'lift': ('t', 40.0, 110.0, -30.0)}
HH = {'D': 1.00, 'n': 6, 'ext': 5, 'land': 13, 'per': 19, 'tuck': ('t', 80.0, 85.0, -20.0), 'arm': 60.0,
      'cone': False, 'h': 0.45, 'name': 'HH', 'lift': ('t', 75.0, 130.0, -35.0)}


def hop_follow(p, c):
    from ablauf_gang import _hip_y
    hy = _hip_y(p)
    q = dict(p, dy=p['dy'] - hy)
    n, d = c['n'], c['D']
    for i in range(n):
        y = (i * d - hy) % (n * d) - n * d / 2
        z = 0.0 if -2.4 < y < 2.0 else -0.80
        q.update({'%s%dx' % (c['name'], i): 0.0, '%s%dy' % (c['name'], i): y, '%s%dz' % (c['name'], i): z})
    return q


def hop_props(c):
    import geraete as G_
    out = []
    for i in range(c['n']):
        at = lambda dx, z: {'at': 'p:%s%d' % (c['name'], i), 'off': [dx, 0.0, z]}
        if c['cone']:                       # Hütchen 25 cm, Ø 15 cm unten, orange, aus kurzen Kegelstücken
            out.append(G_.rohr(at(-0.09, 0.0), at(0.09, 0.0), 0.006, '#F07A1A'))
            for k in range(6):
                z0, z1 = c['h'] * k / 6, c['h'] * (k + 1) / 6
                out.append(G_.rohr(at(0.0, z0), at(0.0, z1), 0.075 * (1 - (k + 0.5) / 6) + 0.008, '#F07A1A'))
        else:                               # Minihürde: zwei Pfosten, Querstange oben, Kufen längs
            for dx in (-0.35, 0.35):
                out.append(G_.rohr(at(dx, 0.0), at(dx, c['h']), 0.012, '#E8E8E8'))
                out.append(G_.rohr({'at': 'p:%s%d' % (c['name'], i), 'off': [dx, -0.15, 0.01]},
                                   {'at': 'p:%s%d' % (c['name'], i), 'off': [dx, 0.15, 0.01]}, 0.012, '#E8E8E8'))
            out.append(G_.rohr(at(-0.35, c['h']), at(0.35, c['h']), 0.015, '#F07A1A'))
    return out


def hop_poses(c):
    d, X = c['D'], 0.15
    legs = lambda fy, heel: {sd: ('g', fy, heel, 0.0, 0.0, X) for sd in 'LR'}
    arms = lambda a: {sd: (a, 15.0) for sd in 'LR'}
    B, zb = knee_at(lambda z: gs_pose(d / 2 + 0.08, z, 20.0, legs(d / 2, 0.02), arms(-40.0), head=0.0), 45.0, 'R',
                    0.60, 1.00)
    T = gs_pose(d / 2 - 0.15, 1.04, 10.0, legs(d / 2, 0.15), arms(90.0), head=0.0)
    D, zd = knee_at(lambda z: gs_pose(-d / 2 + 0.05, z, 10.0, legs(-d / 2, 0.06), arms(c['arm']), head=0.0), 15.0, 'R',
                    0.80, 1.05)
    e, l, per = c['ext'], c['land'], c['per']
    zf, apex = ballistic(1.04, zd, l - e)
    y0, y1 = d / 2 - 0.15, -d / 2 + 0.05
    u1 = 1 / (l - e)
    R = gs_pose(y0 + (y1 - y0) * u1, zf(1), 10.0, {sd: c['lift'] for sd in 'LR'}, arms(90.0), head=0.0)
    rep = [(0, 'B', B), (e, 'T', T), (e + 1, 'R', R)]
    for k, f in enumerate(range(e + 2, l)):
        u = (f - e) / (l - e)
        lg = c['tuck'] if abs(u - 0.5) < 0.3 else ('t', c['tuck'][1] * 0.6, c['tuck'][2] * 0.6, -20.0)
        rep.append((f, 'F%d' % f, gs_pose(y0 + (y1 - y0) * u, zf(f - e), 10.0, {sd: lg for sd in 'LR'},
                                          arms(c['arm']), head=0.0)))
    rep.append((l, 'D', D))
    P, keys = {}, []
    for k in range(3):
        for f, n, p in rep:
            P['%s%d' % (n, k)] = hop_follow(shift(p, (0.0, -d * k, 0.0)), c)
            keys.append(('%s%d' % (n, k), f + per * k))
    # Ende der Runde mit weitergezählten Hütchen, sonst wandern sie zurück auf ihre Startplätze
    P['B3'] = hop_follow(shift(B, (0.0, -d * 3, 0.0)), c)
    keys.append(('B3', 3 * per - 1))
    keys = [(n, (keys[i + 1][1] if i + 1 < len(keys) else 3 * per) - f) for i, (n, f) in enumerate(keys)]
    return P, keys, (zb, apex, zd)


_HC, _HC_KEYS, _HC_Z = hop_poses(HC)
mv('ex-front-cone-hops-or-hurdle-hops', _HC,
   ('Hütchen (25 cm) in einer Reihe im Abstand von 90 cm; Stand schulterbreit mit den Zehen 28 cm vor dem ersten '
    'Hütchen, Knie 45°, Arme hinten.',
    {'T0': 'Absprung: Arme schwingen vor, Knie strecken sich.',
     'R0': 'Füße lösen sich, die Knie ziehen an.',
     'F80': 'Über dem Hütchen: Hüfte 70°, Knie 90°, Füße 40 cm über dem Boden; Becken bis 111 cm.',
     'D0': 'Landung 45 cm hinter dem Hütchen auf den Ballen, abfangen bis Knie 45°, sofort weiter.'},
    'Rumpf aufrecht; die Ansicht geht mit.',
    'Keine Pausen zwischen den Sprüngen; Hütchen nicht berühren.'),
   bt_seq(_HC_KEYS),
   {'cam': [-3.6, 0.0, 0.90], 'target': [0.0, 0.0, 0.70], 'lens': 32},
   props=hop_props(HC),
   soll={'B0': {'knieR': (45, 2)}, 'F80': {'huefteR': (70, 2)}})


# ---------- #2219 Hürdensprünge ----------
_HH, _HH_KEYS, _HH_Z = hop_poses(HH)
mv('ex-hurdle-hops', _HH,
   ('Minihürden (45 cm) im Abstand von 100 cm; Stand schulterbreit mit den Zehen 33 cm vor der ersten Hürde, Knie 45°, '
    'Arme hinten.',
    {'T0': 'Absprung: Arme vor, explosive Streckung.',
     'R0': 'Füße lösen sich, die Knie ziehen hoch.',
     'F90': 'Über der Hürde: Hüfte 90°, Füße 59 cm über dem Boden; Becken bis 114 cm.',
     'D0': 'Landung 50 cm hinter der Hürde auf den Ballen, abfangen bis Knie 45°, sofort weiter.'},
    'Rumpf; die Ansicht geht mit.',
    'Hürde nicht berühren.'),
   bt_seq(_HH_KEYS),
   {'cam': [-3.6, 0.0, 1.00], 'target': [0.0, 0.0, 0.75], 'lens': 32},
   props=hop_props(HH),
   soll={'B0': {'knieR': (45, 2)}, 'F90': {'huefteR': (90, 2)}})


# ---------- #2220 Liegestütz mit Füßen auf der Box und Handsprüngen auf Plattformen ----------
# Füße mit den Zehen auf einem Kasten (30 cm), Körper gerade, Kopf tiefer als die Füße; Hände flach schulterbreit
# (±17,5 cm) am Boden zwischen zwei Stepper-Plattformen (15 cm, Innenkanten 10 cm außerhalb der Hände). Absenken bis
# die Brust 8 cm über dem Boden ist, explosiver Abdruck, die Hände landen je 25 cm weiter außen auf den Plattformen und
# federn, springen zurück auf den Boden und fangen gleich die nächste Absenkung ab.
DS_BOX = 0.30
DS_ANK = DS_BOX + 0.088
DS_XI, DS_XO = 0.175, 0.425
DS_PL = (0.275, 0.30)          # Innenkante, Breite der Plattformen
DS_HY = 1.33                   # palm: Hände unter den Schultern (fest)


def ds_pose(alpha, hx, up, hands=True):
    import ablauf_anti_extension as A
    from ablauf_carry import palm
    dz = 0.088 - 0.047
    p = A.pike(alpha, 0, head=90 - alpha + 12, ank=DS_ANK, foot=[0.0, -math.sqrt(0.173 ** 2 - dz * dz), -dz])
    if hands:
        for sd, sx in (('L', 1), ('R', -1)):
            p = palm(p, sd, sx * hx, DS_HY, up=up)
    return p


def ds_solve():
    import messung
    w = lambda a, hx, up: messung.winkel(ds_pose(a, hx, up), ROOT0)
    return (_bisect(lambda a: w(a, DS_XI, 0.0)[0]['ellbogenR'] - 3.0, -30.0, 20.0),
            _bisect(lambda a: w(a, DS_XI, 0.0)[1]['schulterR'][2] - 30.0, -30.0, 20.0),
            _bisect(lambda a: w(a, DS_XO, 0.15)[0]['ellbogenR'] - 30.0, 5.0, 40.0),
            _bisect(lambda a: w(a, DS_XI, 0.0)[0]['ellbogenR'] - 30.0, -10.0, 20.0))


DS_A = (9.58, -2.51, 12.28, 8.79)  # ds_solve(): gestreckt, Brust 8 cm, Plattform Ellbogen 30°, Boden Ellbogen 30°


def ds_poses():
    top, low, plat, floor = DS_A
    keys = [(0, 'D', ds_pose(low, DS_XI, 0.0)), (5, 'P', ds_pose(top + 3.0, (DS_XI + DS_XO) / 2, 0.06)),
            (10, 'H', ds_pose(plat, DS_XO, 0.15)), (16, 'U', ds_pose(plat + 3.0, (DS_XI + DS_XO) / 2, 0.20)),
            (21, 'G', ds_pose(floor, DS_XI, 0.0))]
    return {n: p for _, n, p in keys}, [(n, (keys[i + 1][0] if i + 1 < len(keys) else 36) - f)
                                        for i, (f, n, _) in enumerate(keys)]


_DS, _DS_KEYS = ds_poses()
mv('ex-incline-push-up-depth-jump', _DS,
   ('Füße mit den Zehen auf einem Kasten (30 cm), Hände flach schulterbreit am Boden zwischen zwei Stepper-Plattformen '
    '(15 cm, je 10 cm außerhalb der Hände); Körper gerade, Arme gestreckt: Schultergelenke 58 cm, Kopf etwa auf Höhe '
    'der Füße.',
    {'D': 'Absenken: Brust 8 cm über dem Boden (Schultergelenke 30 cm), Kopf tiefer als die Füße.',
     'P': 'Explosiver Abdruck: die Hände lösen sich und wandern nach außen.',
     'H': 'Landung je 25 cm weiter außen auf den Plattformen, Ellbogen federn bis 30°.',
     'U': 'Abdruck von den Plattformen: die Hände springen zurück nach innen.',
     'G': 'Landung zwischen den Plattformen (Ellbogen 30°) und gleich in die nächste Absenkung.'},
    'Füße auf der Box, Körperlinie.',
    'Hüfte knickt nicht.'),
   bt_seq(_DS_KEYS),
   {'cam': [-2.4, -2.8, 0.70], 'target': [0.0, -0.80, 0.35], 'lens': 30},
   props=__import__('geraete').kasten(0.0, 0.40, hoehe=DS_BOX) +
         [q for sx in (1, -1) for q in __import__('geraete').stepper(sx * (DS_PL[0] + DS_PL[1] / 2), -(DS_HY - 0.04) + 0.25,
                                                                       hoehe=0.15, breit=DS_PL[1], tief=0.50)],
   soll={'D': {'schulterR': (None, None, 30)}, 'H': {'ellbogenR': (30, 3)}, 'G': {'ellbogenR': (30, 3)}})


# ---------- #2221 Sprungkniebeuge mit Armschwung ----------
# Stand schulterbreit, Spitzen 10° außen. Beuge mit Knie 100°, Hüfte 95°, Rumpf 35° vor, Arme gestreckt nach hinten
# (Schulter 40° gestreckt); explosive Streckung über die Ballen, Arme schwingen bis über den Kopf; Flug 9 Bilder mit
# gestrecktem Körper und Zehen nach unten; Landung auf den Ballen, Knie 20°, direkt in die nächste Beuge; nach zwei
# Sprüngen aufrichten. Die Füße bleiben am Platz.
JQ_X = 0.15


def jq_stand(hy, knee, lean, arm, heel=0.0, elbow=5.0):
    legs = {sd: ('g', 0.0, heel, 0.0, 0.0, JQ_X, 10.0) for sd in 'LR'}
    return knee_at(lambda z: gs_pose(hy, z, lean, legs, {sd: (arm, elbow) for sd in 'LR'}, head=-lean * 0.5),
                   knee, 'R', 0.40, 1.10)


def jq_low(solve=False):
    """Becken hinter den Sprunggelenken, bei dem Knie 100° und Rumpf 35° eine Hüfte von 95° ergeben."""
    if not solve:
        return JQ_LOW
    import messung
    return _bisect(lambda hy: messung.winkel(jq_stand(hy, 100.0, 35.0, -75.0)[0], ROOT0)[0]['huefteR'] - 95.0,
                   0.0, 0.40)


JQ_LOW = 0.1129                # jq_low(True)


def jq_poses():
    S, zs = jq_stand(0.02, 5.0, 2.0, 0.0, elbow=10.0)
    Q, zq = jq_stand(jq_low(), 100.0, 35.0, -75.0)
    T, zt = jq_stand(-0.02, 5.0, 8.0, 150.0, heel=0.15)
    D, zd = jq_stand(0.02, 20.0, 12.0, 60.0, heel=0.05)
    zf, apex = ballistic(zt, zd, 9)
    A = gs_pose(0.0, zf(4.5), 3.0, {sd: ('t', 3.0, 5.0, -60.0) for sd in 'LR'}, {sd: (165.0, 5.0) for sd in 'LR'},
                head=0.0)
    keys = [(0, 'S', S)]
    for k, f0 in enumerate((14, 38)):
        keys += [(f0, 'Q%d' % k, Q), (f0 + 4, 'T%d' % k, T), (f0 + 8, 'A%d' % k, A), (f0 + 13, 'D%d' % k, D)]
    keys = [(n, (keys[i + 1][0] if i + 1 < len(keys) else 70) - f, p) for i, (f, n, p) in enumerate(keys)]
    return {n: p for n, _, p in keys}, [(n, f) for n, f, _ in keys], (zs, zq, apex, zd)


_JQ, _JQ_KEYS, _JQ_Z = jq_poses()
mv('ex-jumpsquat', _JQ,
   ('Stand schulterbreit, Füße 10° auswärts, Arme hängen; Becken 93 cm.',
    {'Q0': 'Kniebeuge: Hüfte nach hinten unten, Knie 100°, Hüfte 95°, Rumpf 35° vor, Becken 62 cm; Arme gestreckt hinten.',
     'T0': 'Explosive Streckung über die Ballen, Arme schwingen bis über den Kopf.',
     'A0': 'Flug: Körper gestreckt, Zehen nach unten, Sprunggelenke 33 cm hoch, Becken 118 cm.',
     'D0': 'Landung auf den Ballen, Knie federn in Fußrichtung direkt in die nächste Beuge, Arme wieder nach hinten.',
     'D1': 'Nach dem zweiten Sprung aufrichten.'},
    'Landepunkt = Absprungpunkt, Rücken gerade.',
    'Knie fallen nicht nach innen; keine Landung auf gestreckten Beinen.'),
   bt_seq(_JQ_KEYS),
   {'cam': [-1.9, -3.3, 1.00], 'target': [0.0, 0.0, 1.00], 'lens': 30},
   soll={'Q0': {'knieR': (100, 2), 'huefteR': (95, 2), 'rumpf': (35, 2)}, 'D0': {'knieR': (20, 2)}})


# ---------- #2222 Hocksprung, Knie zu den Händen ----------
# Stand hüftbreit (Sprunggelenke ±11 cm), Knie 15°; Hände waagerecht vor der Brust (Handflächen nach unten, 130 cm),
# Ellbogen seitlich. Gegenbewegung bis Knie 50°, Absprung, Knie hoch bis Hüfte 120° (Hände bleiben, die Kniegelenke kommen
# bis 12 cm unter die Handflächen), Beine strecken sich nach unten, Landung auf den Ballen, Knie federn bis 40°.
KT_X = 0.11


def kt_hands(p):
    from ablauf_lib import hand_body
    for sd in 'LR':
        p = hand_body(p, sd, (0.28, -0.16, 0.07), (-0.2, 0.0, 1.0), hand=(0.5, 0.0, -0.3))
    return p


def kt_stand(hy, knee, lean, heel=0.0):
    legs = {sd: ('g', 0.0, heel, 0.0, 0.0, KT_X) for sd in 'LR'}
    p, z = knee_at(lambda z: gs_pose(hy, z, lean, legs, head=0.0), knee, 'R', 0.50, 1.10)
    return kt_hands(p), z


def kt_poses():
    S, zs = kt_stand(0.02, 15.0, 3.0)
    C, zc = kt_stand(0.06, 50.0, 20.0)
    T, zt = kt_stand(-0.02, 5.0, 5.0, heel=0.15)
    L, zl = kt_stand(0.04, 40.0, 15.0, heel=0.0)
    D, zd = kt_stand(0.0, 15.0, 5.0, heel=0.06)
    zf, apex = ballistic(zt, zd, 8)
    air = lambda f, legs: kt_hands(gs_pose(0.0, zf(f), 0.0, {sd: legs for sd in 'LR'}, head=0.0))
    keys = [(0, 'S', S), (5, 'C', C), (8, 'T', T), (10, 'R', air(2, ('t', 70.0, 90.0, -30.0))),
            (12, 'A', air(4, ('t', 120.0, 120.0, -20.0))), (14, 'E', air(6, ('t', 40.0, 40.0, -30.0))), (16, 'D', D),
            (21, 'L', L)]
    keys = [(n, (keys[i + 1][0] if i + 1 < len(keys) else 24) - f, p) for i, (f, n, p) in enumerate(keys)]
    return {n: p for n, _, p in keys}, [(n, f) for n, f, _ in keys], (zs, zc, apex, zl)


_KT, _KT_KEYS, _KT_Z = kt_poses()
mv('ex-knee-tuck-jump', _KT,
   ('Stand hüftbreit, Knie 15°; Hände waagerecht vor der Brust (126 cm hoch, Handflächen nach unten), Ellbogen '
    'seitlich; Becken 93 cm.',
    {'C': 'Gegenbewegung: Knie 50°, Becken 85 cm.',
     'T': 'Absprung über die Ballen.',
     'A': 'Knie hoch: Hüfte 120° gebeugt, Kniegelenke 138 cm hoch, 12 cm unter den Handflächen; Becken 115 cm.',
     'E': 'Die Beine strecken sich nach unten.',
     'L': 'Landung auf den Ballen, Knie federn bis 40° (Becken 88 cm).'},
    'Hände auf Brusthöhe.',
    'Hände gehen den Knien nicht entgegen.'),
   bt_seq(_KT_KEYS),
   {'cam': [-3.6, 0.0, 1.00], 'target': [0.0, 0.0, 1.00], 'lens': 32},
   soll={'C': {'knieR': (50, 2)}, 'A': {'huefteR': (120, 2)}, 'L': {'knieR': (40, 2)}})


# ---------- #2223 Sprungkniebeuge aus dem Knien ----------
# Langhantel 20 kg (ohne Scheiben) auf dem oberen Trapez, Rack 1,5 m hinter der Figur. Kniestand mit flachem Fußrücken,
# Gesäß auf den Fersen (Becken 30 cm); explosiv in den aufrechten Kniestand und ab, die Füße klappen in der Luft unter
# den Körper, Landung in der tiefen Kniebeuge (Knie 120°), aufstehen, über ein Knie nach dem anderen zurück.
KJ_X = 0.17          # Sprunggelenke seitlich nach der Landung (schulterbreit)
KJ_SHIN = -94.0      # Schienbein flach nach hinten (Sprunggelenk 8,8 cm)
KJ_FP = -72.0        # Fußrücken am Boden
KJ_LAND = -0.08      # Sprunggelenke nach der Landung (y, die Knie lagen bei 0)


def kj_kneel(th, lean, th_l=None, knee_y=0.0):
    """Kniestand: Oberschenkel th Grad vor der Senkrechten (links th_l), Kniegelenke 6 cm hoch bei y knee_y."""
    from ablauf_lib import joint
    from ablauf_lunge import with_back_bar
    th_l = th if th_l is None else th_l
    legs = {'R': ('t', th, th - KJ_SHIN, KJ_FP), 'L': ('t', th_l, th_l - KJ_SHIN, KJ_FP)}
    p = gs_pose(0.0, 1.0, lean, legs, head=0.0)
    k = joint(p, 'shinR')
    p = shift(p, (0.0, knee_y - k[1], 0.06 - k[2]))
    return with_back_bar(p), (knee_y - k[1], 1.06 - k[2])


def kj_stand(hy, knee, lean, heel=0.0):
    from ablauf_lunge import with_back_bar
    legs = {sd: ('g', KJ_LAND, heel, 0.0, 0.0, KJ_X, 10.0) for sd in 'LR'}
    p, z = knee_at(lambda z: gs_pose(hy, z, lean, legs, head=-lean * 0.4), knee, 'R', 0.30, 1.10)
    return with_back_bar(p), z


def kj_half(th_r, lean, shin_r=KJ_SHIN, knee_z=0.06, left=None, knee_y=0.0, fp_r=KJ_FP):
    """Rechtes Kniegelenk bei (y knee_y, Höhe knee_z), Oberschenkel th_r vor der Senkrechten, Schienbein shin_r (flach =
    am Boden); linker Fuß flach vorn bei KJ_LAND oder left = ('t', …) in der Luft."""
    from ablauf_lib import joint
    from ablauf_lunge import with_back_bar
    legs = {'L': left or ('g', KJ_LAND, 0.0, 0.0, 0.0, KJ_X, 10.0),
            'R': ('t', th_r, th_r - shin_r, fp_r)}
    hy, hz = 0.0, 0.5
    for _ in range(4):
        p = gs_pose(hy, hz, lean, legs, head=0.0)
        k = joint(p, 'shinR')
        hy, hz = hy + knee_y - k[1], hz + knee_z - k[2]
    return with_back_bar(gs_pose(hy, hz, lean, legs, head=0.0))


KJ_HY = 0.19         # Becken hinter den Sprunggelenken in der tiefen Kniebeuge (Oberschenkel waagerecht)


def kj_poses():
    from ablauf_lunge import with_back_bar
    K, _ = kj_kneel(57.7, 0.0)
    T, (ht, zt) = kj_kneel(15.0, 0.0)
    K2, _ = kj_kneel(0.0, 0.0)
    D, zd = kj_stand(KJ_LAND + KJ_HY - 0.04, 100.0, 22.0)
    L, zl = kj_stand(KJ_LAND + KJ_HY, 120.0, 30.0)
    U, zu = kj_stand(KJ_LAND + 0.03, 25.0, 3.0)
    H = kj_half(-10.0, 5.0)
    f0, f1 = 3, 9
    zf, apex = ballistic(zt, zd, f1 - f0)
    hd = KJ_LAND + KJ_HY - 0.04
    keys = [(0, 'K', K), (f0, 'T', T)]
    for f in range(f0 + 1, f1):
        u = (f - f0) / (f1 - f0)
        th = 15.0 + 65.0 * math.sin(u * math.pi / 2)
        shin = KJ_SHIN + 64.0 * u * u
        legs = ('t', th, th - shin, KJ_FP * (1 - u))
        p = gs_pose(ht + (hd - ht) * u, zf(f - f0), 22.0 * u, {sd: legs for sd in 'LR'}, head=0.0)
        keys.append((f, 'F%d' % f, with_back_bar(p)))
    V = kj_half(-5.0, 10.0, shin_r=-75.0, knee_z=0.35, knee_y=-0.02, fp_r=-30.0)
    Y = kj_half(5.0, 5.0, shin_r=-65.0, knee_z=0.46, knee_y=-0.10, fp_r=-20.0)
    W = kj_half(-10.0, 5.0, left=('t', 40.0, 125.0, -95.0))
    keys += [(f1, 'D', D), (17, 'L', L), (43, 'U', U), (48, 'Y', Y), (52, 'V', V), (56, 'H', H), (60, 'W', W),
             (64, 'N', K2)]
    keys = [(n, (keys[i + 1][0] if i + 1 < len(keys) else 72) - f, p) for i, (f, n, p) in enumerate(keys)]
    return {n: p for n, _, p in keys}, [(n, f) for n, f, _ in keys], (zt, apex, zd, zl, zu)


_KJ, _KJ_KEYS, _KJ_Z = kj_poses()
_GR = __import__('geraete')
mv('ex-kneeling-jump-squat', _KJ,
   ('Kniestand auf der Matte, Schienbeine und Fußrücken flach am Boden, Gesäß über den Fersen: Becken 30 cm, Rumpf '
    'aufrecht; Langhantel 20 kg auf dem oberen Trapez (85 cm), Obergriff; Rack 1,5 m hinter der Figur.',
    {'T': 'Hüfte streckt sich explosiv nach vorn oben (Becken 49 cm, 26 cm weiter vorn).',
     'F6': 'In der Luft: Knie lösen sich, die Füße klappen unter den Körper (Sprunggelenk aus der Streckung '
           'angezogen); Becken bis 64 cm.',
     'D': 'Landung: beide Füße flach schulterbreit, 46 cm vor der Stelle, an der sie lagen; Knie 100°.',
     'L': 'Tiefe Kniebeuge: Knie 120°, Oberschenkel waagerecht, Becken 45 cm, Rumpf 30° vor.',
     'U': 'Aufgestanden: Becken 91 cm, Knie 25°.',
     'V': 'Rechtes Bein geht zurück, das Knie senkt sich.',
     'H': 'Rechtes Knie am Boden, linker Fuß flach vorn.',
     'W': 'Linkes Knie geht zurück neben das rechte.',
     'N': 'Aufrechter Kniestand (Becken 51 cm), dann zurück auf die Fersen setzen.'},
    'Rumpf aufrecht, Stange fest auf dem Rücken.',
    'Landung auf den Knien.'),
   bt_seq(_KJ_KEYS),
   {'cam': [-3.4, -0.95, 0.80], 'target': [0.0, 0.25, 0.62], 'lens': 32},
   props=_GR.langhantel('BB', scheibe=None) + _GR.rack(0.0, 1.88) + [_GR.matte((0.0, 0.15))],
   soll={'K': {'becken': (None, None, 30)}, 'L': {'knieR': (120, 1), 'becken': (None, None, 45)},
         'D': {'knieR': (100, 1)}})


# ---------- #2224 Seitlicher Sprunglauf ----------
# Einbeinstand in halber Hocke (Knie 60°, Rumpf 20° vor, Ellbogen 90°), Abdruck seitlich, 120 cm Flug, Landung auf dem
# anderen Bein, kurz halten, gespiegelt zurück. Sprunggelenk des Standbeins LB_IN neben der Beckenmitte (unter dem
# Körper), beim Abdruck und Aufsatz LB_OUT.
LB_IN, LB_OUT = 0.05, 0.30
LB_X = 0.60          # Becken im Stand bei ±60 cm (Mitte der Bahn vor der Kamera)


def _lb_arms(swing, to_sd):
    """Ellbogen 90°; swing 0 … 1 schwingt die Arme zur Seite to_sd."""
    o = _o(to_sd)
    return {to_sd: (30.0 + 20.0 * swing, 90.0, 0.06 + 0.55 * swing),
            o: (30.0 + 20.0 * swing, 90.0, 0.06 - 0.45 * swing)}


def lb_stand(sd, fx, knee, lean, heel, swing, to_sd, free=('t', 35.0, 95.0, -15.0)):
    """Einbeinstand auf sd, Sprunggelenk fx seitlich der Beckenmitte; freies Bein (free) neben dem Standfuß."""
    o = _o(sd)
    legs = {sd: ('g', 0.0, heel, 0.0, 0.0, fx), o: free}
    return knee_at(lambda z: gs_pose(0.0, z, lean, legs, _lb_arms(swing, to_sd), head=-lean * 0.6), knee, sd,
                   0.45, 1.10)


def lb_side(sd, x0):
    """Sprung vom Stand auf sd (Becken bei x0) zur Gegenseite; Bilder relativ. Liefert Liste (Bild, Name, Pose) und
    die Beckenhöhen."""
    o = _o(sd)
    d = -1 if sd == 'L' else 1                 # Sprungrichtung in x (links → rechts = −x)
    xf = x0 + d * -LB_IN                       # Standfuß: auf der Seite sd neben der Beckenmitte
    S, zs = lb_stand(sd, LB_IN, 60.0, 20.0, 0.0, 0.0, o)
    T, zt = lb_stand(sd, LB_OUT, 10.0, 15.0, 0.15, 1.0, o)
    x1 = x0 + d * 2 * LB_X
    D, zd = lb_stand(o, LB_OUT, 20.0, 15.0, 0.05, 0.6, o)
    xt, xd = xf + d * LB_OUT, x1 - d * (LB_OUT - LB_IN)
    zf, apex = ballistic(zt, zd, 7)
    out = [(0, sd + 'S', shift(S, (x0, 0.0, 0.0))), (7, sd + 'T', shift(T, (xt, 0.0, 0.0)))]
    for f in range(8, 14):
        u = (f - 7) / 7
        legs = {sd: ('t', 5.0 + 30.0 * u, 10.0 + 15.0 * math.sin(math.pi * u) + 85.0 * u, -30.0 + 15 * u),
                o: ('t', 35.0 - 20.0 * u, 95.0 - 75.0 * u, -15.0)}
        p = gs_pose(0.0, zf(f - 7), 15.0, legs, _lb_arms(1.0 - 0.4 * u, o), head=-9.0)
        out.append((f, sd + 'F%d' % f, shift(p, (xt + (xd - xt) * u, 0.0, 0.0))))
    out.append((14, sd + 'D', shift(D, (xd, 0.0, 0.0))))
    return out, (zs, zt, apex, zd)


def lb_poses():
    a, z = lb_side('L', LB_X)
    b, _ = lb_side('R', -LB_X)
    hold = lambda sd, x: shift(lb_stand(sd, LB_IN, 60.0, 20.0, 0.0, 0.0, _o(sd))[0], (x, 0.0, 0.0))
    keys = a + [(19, 'RS', b[0][2]), (24, 'RH', hold('R', -LB_X))] + \
        [(f + 24, n, p) for f, n, p in b[1:]] + [(43, 'LS2', a[0][2]), (48, 'LH', hold('L', LB_X))]
    keys = [(n, (keys[i + 1][0] if i + 1 < len(keys) else 48) - f, p) for i, (f, n, p) in enumerate(keys)]
    keys = [k for k in keys if k[1] > 0]
    return {n: p for n, _, p in keys}, [(n, f) for n, f, _ in keys], z


_LB, _LB_KEYS, _LB_Z = lb_poses()
mv('ex-lateral-bound', _LB,
   ('Stand auf dem linken Bein in halber Hocke: Knie 60°, Rumpf 20° vor, Becken 83 cm; rechter Fuß in der Luft neben '
    'dem linken Knöchel; Ellbogen 90°.',
    {'LT': 'Abdruck links: das linke Bein streckt sich (Knie 10°) auf den Ballen, das Becken ist schon 30 cm rechts '
           'vom Fuß; die Arme schwingen nach rechts.',
     'LF10': 'Flug: Becken bis 109 cm, Füße bis 25 cm über dem Boden.',
     'LD': 'Aufsatz rechts, 30 cm rechts vom Becken.',
     'RS': 'Rechtes Knie federt auf 60°, Becken 120 cm rechts vom Start; linker Fuß in der Luft neben dem rechten '
           'Knöchel; kurz halten.',
     'RT': 'Gespiegelt zurück: Abdruck rechts.'},
    'Rumpf frontal, Ellbogen 90°.',
    'Knie knickt bei der Landung nicht ein.'),
   bt_seq(_LB_KEYS),
   {'cam': [0.0, -4.6, 1.00], 'target': [0.0, 0.0, 0.80], 'lens': 30},
   soll={'LS': {'knieL': (60, 1), 'rumpf': (20, 1)}, 'RS': {'knieR': (60, 1)}, 'LF10': {'becken': (None, None, 109)}})


# ---------- #2225 Seitlicher Box Jump ----------
# Schaumstoffbox 30 cm (60 × 75, längs neben der Figur), Kante 20 cm rechts vom rechten Sprunggelenk; seitlich hinauf
# auf die Mitte, zurück an den Platz. Szene um LX_OFF verschoben, damit die Bahn mittig vor der Kamera liegt.
LX_X = 0.10          # Sprunggelenke seitlich (hüftbreit)
LX_H = 0.30
LX_EDGE = -(LX_X + 0.20)
LX_BOX = LX_EDGE - 0.30          # Mitte der Box
LX_OFF = -LX_BOX / 2
LX_Y0 = 0.335                    # hintere Kante: Box mittig unter den Füßen


def lx_poses():
    arms = (20.0, 90.0)
    S, zs = bj_stand(0.0, 0.0, 15.0, 5.0, arms, x=LX_X)
    C, zc = bj_stand(0.04, 0.0, 50.0, 20.0, (-10.0, 90.0), x=LX_X)
    T, zt = bj_stand(-0.01, 0.0, 5.0, 8.0, (40.0, 90.0), heel=0.15, x=LX_X)
    D, zd = bj_stand(0.0, 0.0, 25.0, 10.0, (30.0, 90.0), heel=0.04, up=LX_H, x=LX_X)
    L, zl = bj_stand(0.04, 0.0, 50.0, 20.0, arms, up=LX_H, x=LX_X)
    T2, zt2 = bj_stand(-0.01, 0.0, 8.0, 8.0, (40.0, 90.0), heel=0.12, up=LX_H, x=LX_X)
    D2, zd2 = bj_stand(0.0, 0.0, 25.0, 10.0, (30.0, 90.0), heel=0.04, x=LX_X)
    keys = [(0, 'S', S, 0.0), (4, 'C', C, 0.0), (7, 'T', T, 0.0)]
    f0, f1 = 7, 13
    zf, apex = ballistic(zt, zd, f1 - f0)
    for f in range(f0 + 1, f1):
        u = (f - f0) / (f1 - f0)
        s = math.sin(math.pi * u)
        legs = ('t', 5.0 + 45.0 * s + 5.0 * u, 10.0 + 85.0 * s + 15.0 * u, -25.0 + 15.0 * u)
        keys.append((f, 'F%d' % f, bj_air(0.0, zf(f - f0), legs, (40.0 - 10.0 * u, 90.0), 8.0 + 2.0 * u), LX_BOX * u))
    keys += [(f1, 'D', D, LX_BOX), (22, 'L', L, LX_BOX), (25, 'T2', T2, LX_BOX)]
    g0, g1 = 25, 31
    zg, apex2 = ballistic(zt2, zd2, g1 - g0)
    for f in range(g0 + 1, g1):
        u = (f - g0) / (g1 - g0)
        s = math.sin(math.pi * u)
        legs = ('t', 5.0 + 40.0 * s + 5.0 * u, 10.0 + 75.0 * s + 15.0 * u, -25.0 + 15.0 * u)
        keys.append((f, 'G%d' % f, bj_air(0.0, zg(f - g0), legs, (40.0 - 10.0 * u, 90.0), 8.0 + 2.0 * u),
                     LX_BOX * (1 - u)))
    keys.append((g1, 'D2', D2, 0.0))
    keys = [(n, (keys[i + 1][0] if i + 1 < len(keys) else 34) - f, shift(p, (x + LX_OFF, 0.0, 0.0)))
            for i, (f, n, p, x) in enumerate(keys)]
    return {n: p for n, _, p in keys}, [(n, f) for n, f, _ in keys], (zs, zc, apex, zl, apex2)


_LX, _LX_KEYS, _LX_Z = lx_poses()
mv('ex-lateral-box-jump', _LX,
   ('Stand hüftbreit, Knie 15°, Ellbogen 90°; Schaumstoffbox 30 cm hoch (60 × 75 cm, längs), Kante 20 cm rechts vom '
    'rechten Fuß.',
    {'C': 'Viertelhocke: Knie 50°, Becken 86 cm.',
     'T': 'Absprung über die Ballen, Arme schwingen vor.',
     'F10': 'Seitlich nach rechts: Knie ziehen an (Knie 103°), Füße gut 10 cm über der Boxkante.',
     'D': 'Landung auf der Mitte der Box (Füße 50 cm weiter rechts).',
     'L': 'Knie federn auf 50°.',
     'T2': 'Absprung von der Box nach links.',
     'D2': 'Landung am Ausgangsplatz.'},
    'Rumpf frontal.',
    'Füße streifen die Kante nicht.'),
   bt_seq(_LX_KEYS),
   {'cam': [0.0, -4.2, 1.00], 'target': [0.0, 0.0, 0.80], 'lens': 32},
   props=_GR.schaumbox(LX_BOX + LX_OFF, LX_Y0),
   soll={'C': {'knieR': (50, 1)}, 'L': {'knieR': (50, 1)}, 'S': {'knieR': (15, 1)}})


# ---------- #2226 Seitliche Hütchensprünge ----------
# Hütchen 25 cm im Abstand von 80 cm, seitlich nach rechts darüber (je Sprung 0,7 s, 17 Bilder), drei Sprünge je
# Schleife; die Ansicht geht seitlich mit (Becken bleibt in der Mitte, die Hütchen wandern nach links).
LC_D, LC_N, LC_X, LC_PER = 0.80, 6, 0.10, 17
LC_FIRST = -(LC_X + 0.25)        # erstes Hütchen: 25 cm rechts vom rechten Sprunggelenk


def lc_follow(p, hx):
    q = dict(p, dx=p['dx'] - hx)
    span = LC_N * LC_D
    for i in range(LC_N):
        x = (LC_FIRST - i * LC_D - hx + span / 2) % span - span / 2
        q.update({'LC%dx' % i: x, 'LC%dy' % i: -0.05, 'LC%dz' % i: 0.0 if abs(x) < 1.9 else -0.80})
    return q


def lc_props():
    c = dict(HC, n=LC_N, name='LC')
    return hop_props(c)


def lc_rep():
    """Ein Sprung (Bilder relativ, Becken startet bei x 0): Liste (Bild, Name, Pose, Becken-x)."""
    legs = lambda heel: {sd: ('g', 0.0, heel, 0.0, 0.0, LC_X) for sd in 'LR'}
    arms = lambda a: {sd: (a, 90.0) for sd in 'LR'}
    stand = lambda knee, lean, heel, a: knee_at(lambda z: gs_pose(0.0, z, lean, legs(heel), arms(a), head=0.0),
                                                knee, 'R', 0.55, 1.05)
    B, zb = stand(25.0, 10.0, 0.0, 20.0)
    C, zc = stand(45.0, 18.0, 0.0, -20.0)
    T, zt = stand(5.0, 8.0, 0.15, 60.0)
    D, zd = stand(15.0, 8.0, 0.06, 40.0)
    L, zl = stand(45.0, 18.0, 0.0, 20.0)
    e, l = 4, 11
    zf, apex = ballistic(zt, zd, l - e)
    rep = [(0, 'B', B, 0.0), (2, 'C', C, 0.0), (e, 'T', T, 0.0)]
    for f in range(e + 1, l):
        u = (f - e) / (l - e)
        s = math.sin(math.pi * u)
        lg = ('t', 10.0 + 45.0 * s, 25.0 + 65.0 * s, -25.0 + 10.0 * u)
        rep.append((f, 'F%d' % f, gs_pose(0.0, zf(f - e), 8.0, {sd: lg for sd in 'LR'}, arms(60.0 - 20.0 * u),
                                          head=0.0), -LC_D * u))
    rep += [(l, 'D', D, -LC_D), (14, 'L', L, -LC_D)]
    return rep, (zb, zc, apex, zl)


def lc_poses():
    rep, z = lc_rep()
    P, keys = {}, []
    for k in range(3):
        for f, n, p, x in rep:
            hx = x - LC_D * k
            P['%s%d' % (n, k)] = lc_follow(shift(p, (hx, 0.0, 0.0)), hx)
            keys.append(('%s%d' % (n, k), f + LC_PER * k))
    # Ende der Runde mit weitergezählten Hütchen (wie hop_poses)
    P['B3'] = lc_follow(shift(rep[0][2], (-LC_D * 3, 0.0, 0.0)), -LC_D * 3)
    keys.append(('B3', 3 * LC_PER - 1))
    keys = [(n, (keys[i + 1][1] if i + 1 < len(keys) else 3 * LC_PER) - f) for i, (n, f) in enumerate(keys)]
    return P, keys, z


_LC, _LC_KEYS, _LC_Z = lc_poses()
mv('ex-lateral-cone-hops', _LC,
   ('Hütchen (25 cm) in einer Reihe im Abstand von 80 cm; Stand hüftbreit, das erste Hütchen 25 cm rechts vom rechten '
    'Fuß; Knie 25°, Ellbogen 90°, Blick nach vorn.',
    {'C0': 'Gegenbewegung: Knie 45°, Arme kurz zurück.',
     'T0': 'Absprung über die Ballen, Arme schwingen vor.',
     'F70': 'Über dem Hütchen: Knie ziehen an (Knie 88°), Füße 38 cm über dem Boden, Becken 112 cm.',
     'D0': 'Landung 80 cm weiter rechts: der rechte Fuß 25 cm vor dem nächsten Hütchen.',
     'L0': 'Knie 45°, sofort der nächste Sprung.'},
    'Blick nach vorn, Rumpf frontal; die Ansicht geht mit.',
    'Kein Drehen in Sprungrichtung; Hütchen nicht berühren.'),
   bt_seq(_LC_KEYS),
   {'cam': [0.0, -4.2, 0.90], 'target': [0.0, 0.0, 0.75], 'lens': 32},
   props=lc_props(),
   soll={'C0': {'knieR': (45, 1)}, 'L0': {'knieR': (45, 1)}, 'B0': {'knieR': (25, 1)}})


# ---------- #2227 Seitlicher Abdruck ----------
# Einbeinstand (Knie 30°, freier Fuß 5 cm über dem Boden), Abdruck 80 cm seitlich, Füße bis 15 cm hoch, Landung auf
# dem anderen Bein mit Knie 40°, 1 s halten, gespiegelt zurück (3,0 s, 72 Bilder).
PX_FREE = ('t', 40.0, 80.0, -15.0)            # freier Fuß 5 cm über dem Boden (Standknie 30°)
PX_FREE_L = ('t', 40.0, 85.0, -15.0)          # dasselbe bei Standknie 40°
PX_IN, PX_OUT, PX_X = 0.05, 0.25, 0.40


def px_side(sd, x0):
    o = _o(sd)
    d = -1 if sd == 'L' else 1
    xf = x0 - d * PX_IN
    S, zs = lb_stand(sd, PX_IN, 30.0, 10.0, 0.0, 0.0, o, PX_FREE)
    T, zt = lb_stand(sd, PX_OUT, 10.0, 8.0, 0.15, 1.0, o, PX_FREE)
    D, zd = lb_stand(o, PX_OUT - 0.05, 20.0, 8.0, 0.05, 0.5, o, PX_FREE_L)
    L, zl = lb_stand(o, PX_IN, 40.0, 10.0, 0.0, 0.0, o, PX_FREE_L)
    x1 = x0 + d * 2 * PX_X
    xt, xd = xf + d * PX_OUT, x1 - d * (PX_OUT - 0.05 - PX_IN)
    f0, f1 = 3, 7
    zf, apex = ballistic(zt, zd, f1 - f0)
    out = [(0, sd + 'S', shift(S, (x0, 0.0, 0.0))), (f0, sd + 'T', shift(T, (xt, 0.0, 0.0)))]
    for f in range(f0 + 1, f1):
        u = (f - f0) / (f1 - f0)
        s = math.sin(math.pi * u)
        legs = {sd: ('t', 5.0 + 35.0 * u, 10.0 + 25.0 * s + 75.0 * u, -30.0 + 15.0 * u),
                o: ('t', 40.0 + 5.0 * s - 25.0 * u, 80.0 + 10.0 * s - 60.0 * u, -15.0)}
        p = gs_pose(0.0, zf(f - f0), 8.0, legs, _lb_arms(1.0 - 0.5 * u, o), head=-5.0)
        out.append((f, sd + 'F%d' % f, shift(p, (xt + (xd - xt) * u, 0.0, 0.0))))
    out += [(f1, sd + 'D', shift(D, (xd, 0.0, 0.0))), (12, sd + 'L', shift(L, (x1, 0.0, 0.0))),
            (36, sd + 'H', shift(L, (x1, 0.0, 0.0)))]
    return out, (zs, zt, apex, zl)


def px_poses():
    a, z = px_side('L', PX_X)
    b, _ = px_side('R', -PX_X)
    keys = a[:-1] + [(f + 36, n, p) for f, n, p in b[1:-1]]
    keys = [(n, (keys[i + 1][0] if i + 1 < len(keys) else 72) - f, p) for i, (f, n, p) in enumerate(keys)]
    return {n: p for n, _, p in keys}, [(n, f) for n, f, _ in keys], z


_PX, _PX_KEYS, _PX_Z = px_poses()
mv('ex-lateral-push-off', _PX,
   ('Stand auf dem linken Bein, Knie 30°, Becken 91 cm; rechter Fuß 5 cm über dem Boden; Ellbogen 90°.',
    {'LT': 'Abdruck: das linke Bein streckt sich auf den Ballen, die Arme schwingen nach rechts.',
     'LF5': 'Seitlicher Sprung: Füße bis 15 cm über dem Boden.',
     'LD': 'Aufsatz auf dem rechten Fuß.',
     'LL': 'Becken 80 cm weiter rechts: rechtes Knie 40°, linker Fuß 5 cm über dem Boden; gut 1 s ruhig halten.',
     'RT': 'Zurück: gespiegelt auf das linke Bein.'},
    'Rumpf frontal; in der Haltephase ruhig.',
    'Der freie Fuß setzt nicht auf.'),
   bt_seq(_PX_KEYS),
   {'cam': [0.0, -4.2, 1.00], 'target': [0.0, 0.0, 0.80], 'lens': 34},
   soll={'LS': {'knieL': (30, 1)}, 'LL': {'knieR': (40, 1)}})


# ---------- #2228 Beschleunigungs-Drill an der Wand ----------
# Körper als gerade Linie 45° vorgeneigt, auf den Ballen, Hände mit gestreckten Armen auf Schulterhöhe an der Wand.
# Knie hoch bis Hüfte 90° (zum Rumpf), Fuß hochgezogen, halten, senkrecht zurück; rechts, links, rechts, dann schnell.
WD_LEAN = 45.0
WD_HEEL = 0.12
WD_HY = 0.67                     # Becken vor den Füßen: Hüfte gestreckt (2–3°, wd_solve findet kein exaktes 0)
WD_FREE = ('t', 45.0, 100.0, 5.0)


def wd_stand(hy, free=None):
    """Gerade Linie auf den Ballen; free = Seite mit gehobenem Knie (Hüfte 90° zum Rumpf, Knie 100°)."""
    from ablauf_anti_extension import straight_to
    from ablauf_lib import joint
    legs = {sd: ('g', 0.0, WD_HEEL, 0.0, 0.0, 0.06) for sd in 'LR'}
    build = lambda z, lg: gs_pose(-hy, z, WD_LEAN, lg, head=WD_LEAN * 0.5)
    _, z = knee_at(lambda z_: build(z_, legs), 2.0, 'R', 0.40, 1.10)
    p = build(z, dict(legs, **({free: WD_FREE} if free else {})))
    p, fwd = straight_to(p, joint(p, 'upperarmR')[2], 0.22)
    return p, fwd


def wd_solve():
    import messung
    return _bisect(lambda h: messung.winkel(wd_stand(h)[0], ROOT0)[0]['huefteR'], 0.3, 0.9)


def wd_poses():
    S, fwd = wd_stand(WD_HY)
    R, _ = wd_stand(WD_HY, 'R')
    L, _ = wd_stand(WD_HY, 'L')
    # (Bild, Name, Pose): langsam je 0,3 s hoch, 0,6 s halten, 0,2 s treiben; dann schnell je 0,4 s
    seq = [(0, 'S', S), (7, 'R1', R), (22, 'R1h', R), (26, 'S1', S), (33, 'L1', L), (48, 'L1h', L), (53, 'S2', S),
           (60, 'R2', R), (75, 'R2h', R), (79, 'S3', S), (83, 'R3', R), (88, 'S4', S), (92, 'L3', L), (98, 'S5', S),
           (102, 'R4', R)]
    keys = [(n, (seq[i + 1][0] if i + 1 < len(seq) else 108) - f, p) for i, (f, n, p) in enumerate(seq)]
    return {n: p for n, _, p in keys}, [(n, f) for n, f, _ in keys], fwd



_WD, _WD_KEYS, _WD_F = wd_poses()
_WD = {n: shift(p, (0.0, 0.8, 0.0)) for n, p in _WD.items()}       # Szene ins Bühnenlicht (Licht um y 0)
mv('ex-linear-acceleration-wall-drill', _WD,
   ('Körper als gerade Linie 45° vorgeneigt, Füße zusammen auf den Ballen, die Ballen 144 cm vor der Wand; Hände '
    'schulterbreit auf Schulterhöhe (110 cm) an der Wand, Arme gestreckt.',
    {'R1': 'Rechtes Knie hoch: Hüfte 90° zum Rumpf, Knie 100°, Fuß angezogen hinter dem Knie; das Knie geht 64 cm nach '
           'vorn (bleibt auf 46 cm Höhe).',
     'R1h': 'Halten.',
     'S1': 'Fuß stößt in den Boden und landet neben dem linken.',
     'L1': 'Links.', 'R2': 'Rechts.',
     'R3': 'Schnell rechts-links-rechts, je 0,4 s.'},
    'Körperlinie 45°, Hände an der Wand.',
    'Hüfte knickt nicht, kein Hohlkreuz.'),
   bt_seq(_WD_KEYS),
   {'cam': [-3.8, 0.0, 1.00], 'target': [0.0, 0.0, 0.80], 'lens': 32},
   props=[_GR.quader(-1.0, 1.0, -_WD_F - 0.12 + 0.8, -_WD_F - 0.02 + 0.8, 0.0, 2.4, '#5A6070')],
   soll={'S': {'rumpf': (45, 2), 'knieR': (2, 2)}, 'R1': {'huefteR': (90, 2), 'knieR': (100, 1)}})


# ---------- #2229 Linearer Tiefsprung ----------
# Wie #2210, aber zwei Boxen gleich hoch (45 cm) mit 90 cm Lücke; Zeiten nach der Beschreibung (2,0 s).
LD_E1 = 0.45                   # Vorderkante Box 1
LD_H, LD_GAP = 0.45, 0.90
LD_E2 = LD_E1 - LD_GAP         # nahe Kante Box 2
LD_A1 = LD_E1 - 0.03 + 0.20    # Sprunggelenke auf Box 1 (Zehen 3 cm über der Kante)
LD_A0 = LD_E1 - LD_GAP / 2 + 0.07
LD_A2 = LD_E2 - 0.30


def ld_poses():
    st = lambda hy, fy, knee, lean, arms, heel=0.0, up=0.0: bj_stand(hy, fy, knee, lean, arms, heel=heel, up=up,
                                                                     x=DJ_X)
    S, zs = st(LD_A1 + 0.02, LD_A1, 5.0, 3.0, (0.0, 10.0), up=LD_H)
    legs = {'L': ('g', LD_A1, 0.0, LD_H, 0.0, DJ_X), 'R': ('t', 30.0, 15.0, -20.0)}
    O, zo = knee_at(lambda z: gs_pose(LD_A1 - 0.06, z, 5.0, legs, {'L': (10.0, 15.0), 'R': (-5.0, 15.0)}, head=0.0),
                    20.0, 'L', 0.70 + LD_H, 1.00 + LD_H)
    D, zd = st(LD_A0 + 0.10, LD_A0, 20.0, 10.0, (30.0, 15.0), heel=0.05)
    F = bj_air((LD_A1 + LD_A0) / 2 - 0.08, (zo + zd) / 2 + 0.02, ('t', 10.0, 15.0, -30.0), (20.0, 15.0), 8.0)
    L, zl = st(LD_A0 + 0.12, LD_A0, 60.0, 30.0, (-40.0, 10.0))
    T, zt = st(LD_A0 - 0.18, LD_A0, 5.0, 15.0, (110.0, 10.0), heel=0.15)
    D2, zd2 = st(LD_A2 + 0.12, LD_A2, 30.0, 20.0, (90.0, 10.0), heel=0.03, up=LD_H)
    L2, zl2 = st(LD_A2 + 0.08, LD_A2, 70.0, 32.0, (70.0, 10.0), up=LD_H)
    U, zu = st(LD_A2 + 0.02, LD_A2, 5.0, 3.0, (0.0, 10.0), up=LD_H)
    f0, f1 = 16, 26
    zf, apex = ballistic(zt, zd2, f1 - f0)
    y0, y1 = LD_A0 - 0.18, LD_A2 + 0.12
    keys = [(0, 'S', S), (5, 'O', O), (8, 'F', F), (10, 'D', D), (14, 'L', L), (f0, 'T', T)]
    for f, lg, arms, lean in ((18, ('t', 70.0, 110.0, -10.0), (100.0, 20.0), 15.0),
                              (21, ('t', 85.0, 115.0, -10.0), (85.0, 20.0), 20.0),
                              (24, ('t', 70.0, 80.0, 0.0), (85.0, 15.0), 18.0)):
        u = (f - f0) / (f1 - f0)
        keys.append((f, 'A%d' % f, bj_air(y0 + (y1 - y0) * u, zf(f - f0), lg, arms, lean)))
    keys += [(f1, 'D2', D2), (31, 'L2', L2), (42, 'U', U)]
    keys = [(n, (keys[i + 1][0] if i + 1 < len(keys) else 48) - f, p) for i, (f, n, p) in enumerate(keys)]
    return {n: p for n, _, p in keys}, [(n, f) for n, f, _ in keys], (zs, zl, apex, zl2)


_LD, _LD_KEYS, _LD_Z = ld_poses()
mv('ex-linear-depth-jump', _LD,
   ('Zwei Boxen (45 cm) hintereinander, Lücke 90 cm; Stand auf Box 1, Füße geschlossen, Zehen 3 cm über der '
    'Vorderkante, Arme hängen; Becken 139 cm.',
    {'O': 'Ein Schritt ins Leere: der rechte Fuß tritt über die Kante, kein Absprung.',
     'D': 'Beide Füße landen gleichzeitig in der Mitte der Lücke auf den Ballen.',
     'L': 'Abfangen: Knie 60°, Becken 81 cm, Arme hinten; kurz.',
     'T': 'Explosiver Absprung, Arme schwingen vor.',
     'A21': 'Knie ziehen an; Scheitel Becken 145 cm.',
     'D2': 'Landung mitten auf Box 2.',
     'L2': 'Knie 70°, Becken 123 cm; dann aufrichten.'},
    'Rumpf.',
    'Keine lange Bodenkontaktzeit; Füße streifen die Kante nicht.'),
   bt_seq(_LD_KEYS),
   {'cam': [-3.4, 0.0, 1.10], 'target': [0.0, 0.0, 0.95], 'lens': 28},
   props=_GR.kasten(0.0, LD_E1 + 0.61, hoehe=LD_H) + _GR.kasten(0.0, LD_E2, hoehe=LD_H),
   soll={'L': {'knieR': (60, 2), 'becken': (None, None, 81)}, 'L2': {'knieR': (70, 2)}})


# ---------- #2230 Medizinball-Brustpass ----------
# Medizinball 4 kg (Ø 26 cm), Wand 3 m vor den Füßen. Stand schulterbreit, Knie 15°, Ball vor dem Bauch; zur Brust
# (Ellbogen 120° seitlich), Stoß mit Schritt links 40 cm vor, Arme gestreckt waagerecht, Abwurf auf 135 cm; der Ball
# trifft nach 7 Bildern die Wand und kommt in 13 Bildern zurück, Fang vor der Brust, Ellbogen geben nach, Schritt zurück.
MP_R = 0.13
MP_WALL = -3.0
MP_X = 0.17


def mp_stance(step, lean=0.0, knee=15.0):
    """step: linker Fuß so weit vor (Becken mittig zwischen den Füßen)."""
    legs = {'L': ('g', -step, 0.0, 0.0, 0.0, MP_X), 'R': ('g', 0.0, 0.03 if step else 0.0, 0.0, 0.0, MP_X)}
    return knee_at(lambda z: gs_pose(-step / 2, z, lean, legs, head=0.0), knee, 'R', 0.70, 1.00)[0]


def mp_chest(p, fwd):
    """Ball vor dem Brustbein: Mitte fwd vor den Schultergelenken, 12 cm unter ihnen; Ellbogen seitlich."""
    from ablauf_lib import joint
    sh = joint(p, 'upperarmR')
    return sl_hold(p, [0.0, sh[1] - fwd, sh[2] - 0.12], pole=(1.0, 0.2, -0.3))


def mp_solve():
    import messung
    fwd = _bisect(lambda f: messung.winkel(mp_chest(mp_stance(0.0), f), ROOT0)[0]['ellbogenR'] - 120.0, 0.15, 0.45)
    a = _bisect(lambda a_: sl_straight(mp_stance(0.40, 5.0), [0.0, -math.cos(math.radians(a_)),
                                                              math.sin(math.radians(a_))])['BALLz'] - 1.35, -20.0,
                20.0)
    return fwd, a


MP_TWIST = 80.0                     # Handflächen drehen nach dem Abwurf nach außen (Daumen unten)
MP_FWD, MP_ARM = 0.2868, -7.99        # mp_solve(): Ellbogen 120°, Abwurf 135 cm


def mp_poses():
    from ablauf_lib import joint
    S0 = mp_stance(0.0)
    sh = joint(S0, 'upperarmR')
    S = sl_hold(S0, [0.0, sh[1] - 0.24, 1.02], pole=(0.6, 0.3, -1.0))
    C = mp_chest(S0, MP_FWD)
    r = math.radians(MP_ARM)
    R = sl_straight(mp_stance(0.40, 5.0), [0.0, -math.cos(r), math.sin(r)])
    from ablauf_carry import twist_arms
    Fo = twist_arms({k: v for k, v in R.items() if not k.startswith('BALL')}, MP_TWIST)
    Rd0 = mp_stance(0.40, 5.0)
    Rd = sl_straight(Rd0, [0.0, -math.cos(r), math.sin(r)])
    Cc = {k: v for k, v in Rd.items()}
    G_ = mp_chest(Rd0, MP_FWD)
    fig = [(0, 'S', S), (7, 'C', C), (14, 'R', R), (20, 'Fo', Fo), (30, 'Rd', {k: v for k, v in Rd.items()
                                                                               if not k.startswith('BALL')}),
           (34, 'Cc', Cc), (40, 'Gc', G_)]
    r0 = (0.0, R['BALLy'], R['BALLz'])
    hit = (0.0, MP_WALL + MP_R, r0[2])
    c = (0.0, Cc['BALLy'], Cc['BALLz'])
    t1, t2 = 7 / FPS, 13 / FPS
    v1 = ((hit[1] - r0[1]) / t1, G * t1 / 2)
    v2 = ((c[1] - hit[1]) / t2, (c[2] - hit[2] + G * t2 * t2 / 2) / t2)

    def ball(f):
        if f <= 14 or f >= 34:
            return None
        if f <= 21:
            t = (f - 14) / FPS
            return (0.0, r0[1] + v1[0] * t, r0[2] + v1[1] * t - G * t * t / 2)
        t = (f - 21) / FPS
        return (0.0, hit[1] + v2[0] * t, hit[2] + v2[1] * t - G * t * t / 2)
    frames = sorted({f for f, _, _ in fig} | set(range(16, 34, 2)) | {21})
    P, keys = {}, []
    for f in frames:
        i = max(j for j, (g, _, _) in enumerate(fig) if g <= f)
        g0, name, p0 = fig[i]
        if f == g0:
            p, key = p0, name
        else:
            g1, _, p1 = fig[i + 1]
            p, key = lerp_pose(p0, p1, (f - g0) / (g1 - g0)), 'B%d' % f
        b = ball(f)
        if b is not None:
            p = dict(p, BALLx=b[0], BALLy=b[1], BALLz=b[2])
        P[key] = p
        keys.append((key, f))
    keys = [(n, (keys[i + 1][1] if i + 1 < len(keys) else 48) - f) for i, (n, f) in enumerate(keys)]
    return P, keys


_MP, _MP_KEYS = mp_poses()
mv('ex-medicine-ball-chest-pass', _MP,
   ('Wand 3 m vor der Figur; Stand schulterbreit, Knie 15°; Medizinball 4 kg (Ø 26 cm) vor dem Bauch, Hände seitlich '
    'hinten am Ball, Daumen oben.',
    {'C': 'Ball an das Brustbein (Mitte 131 cm), Ellbogen 120° seitlich.',
     'R': 'Stoß mit Schritt links 40 cm vor: Arme strecken gerade nach vorn, der Ball verlässt die Hände 135 cm hoch.',
     'Fo': 'Der Ball fliegt auf gerader Linie zur Wand und prallt zurück.',
     'Cc': 'Fangen vor der Brust mit gestreckten Armen.',
     'Gc': 'Ellbogen geben nach bis an die Brust; Schritt zurück, Ball vor den Bauch.'},
    'Rumpf aufrecht.',
    'Kein Wurf von oben.'),
   bt_seq(_MP_KEYS),
   {'cam': [-6.0, -1.3, 1.20], 'target': [0.0, -1.3, 1.10], 'lens': 32},
   props=[{'t': 'ball', 'r': MP_R, 'pt': 'BALL', 'color': '#3B4A6B'},
          {'t': 'box', 'loc': [0.0, MP_WALL - 0.10, 1.5], 'scale': [1.6, 0.10, 1.5], 'color': '#5A5F6B'}],
   soll={'C': {'ellbogenR': (120, 2), 'knieR': (15, 1)}, 'R': {'ellbogenR': (2, 3)}})


# ---------- #2231 Medizinball-Schaufelwurf ----------
# Hocke mit Knie 80°, Hüfte 90°, Rumpf 50° vor, Ball (4 kg, Ø 25 cm) an gestreckten Armen zwischen den Füßen;
# Streckung mit Absprung (Füße 10 cm), die gestreckten Arme schwingen den Ball vor dem Körper über den Kopf, Abwurf
# leicht hinter dem Kopf nach hinten oben; der Ball verlässt das Bild nach hinten. Landung mit Knie 30°, Stand, zurück
# in die Hocke (2,0 s).
SC_SQ = (0.00341, 0.72208)            # sc_solve(): Becken y, Höhe für Knie 80° und Hüfte 90°
SC_ARM = -20.0                        # Arme 20° hinter der Senkrechten: Ball zwischen den Fußspitzen
SC_V = (4.5, 3.0)                     # Ball nach dem Abwurf: m/s nach hinten, nach oben


def sc_squat(hy, hz):
    return bt_arms(sl_body(hy, hz, 50.0), SC_ARM)


def sc_solve():
    import messung

    def err(v):
        w = messung.winkel(sc_squat(v[0], v[1]), ROOT0)[0]
        return [w['knieR'] - 80.0, w['huefteR'] - 90.0]
    hy, hz = 0.10, 0.60
    for _ in range(30):
        e = err((hy, hz))
        d = 1e-3
        a, b = err((hy + d, hz)), err((hy, hz + d))
        j = [[(a[0] - e[0]) / d, (b[0] - e[0]) / d], [(a[1] - e[1]) / d, (b[1] - e[1]) / d]]
        det = j[0][0] * j[1][1] - j[0][1] * j[1][0]
        hy -= 0.7 * (e[0] * j[1][1] - e[1] * j[0][1]) / det
        hz -= 0.7 * (j[0][0] * e[1] - j[1][0] * e[0]) / det
    return hy, hz


def sc_poses():
    Q = sc_squat(*SC_SQ)
    U, _ = knee_at(lambda z: bt_arms(sl_body(-0.02, z, 15.0, 0.10), 100.0), 15.0, 'R', 0.80, 1.10)
    top = lambda lean, deg: knee_at(lambda z: bt_arms(sl_body(0.0, z, lean, 0.16), deg), 3.0, 'R', 0.85, 1.15)[0]
    E = shift(top(0.0, 160.0), (0.0, 0.0, 0.10))
    R = shift(top(-8.0, 190.0), (0.0, 0.0, 0.10))
    nob = lambda p: {k: v for k, v in p.items() if not k.startswith('BALL')}
    L, _ = knee_at(lambda z: bt_arms(sl_body(0.03, z, 15.0, 0.02), 90.0), 30.0, 'R', 0.70, 0.95)
    N = bt_arms(bt_stand(), 5.0)
    fig = [(0, 'Q', Q), (8, 'U', U), (10, 'E', E), (12, 'R', R), (18, 'L', nob(L)), (30, 'N', nob(N)),
           (36, 'N1', nob(N))]
    rel = (R['BALLy'], R['BALLz'])
    frames = sorted({f for f, _, _ in fig} | set(range(12, 34, 2)))
    P, keys = {}, []
    for f in frames:
        i = max(j for j, (g, _, _) in enumerate(fig) if g <= f)
        g0, name, p0 = fig[i]
        if f == g0:
            p, key = p0, name
        else:
            g1, _, p1 = fig[i + 1]
            p, key = lerp_pose(p0, p1, (f - g0) / (g1 - g0)), 'B%d' % f
        if f > 12:
            t = (f - 12) / FPS
            y, z = rel[0] + SC_V[0] * t, rel[1] + SC_V[1] * t - G * t * t / 2
            p = dict(p, BALLx=0.0, BALLy=y, BALLz=z if y < 3.6 else -2.0)
        elif f > 0 and 'BALLy' not in p:
            p = dict(p, BALLx=0.0, BALLy=rel[0], BALLz=rel[1])
        P[key] = p
        keys.append((key, f))
    keys = [(k, (keys[i + 1][1] if i + 1 < len(keys) else 48) - f) for i, (k, f) in enumerate(keys)]
    return P, keys, rel


_SC, _SC_KEYS, _SC_REL = sc_poses()
mv('ex-medicine-ball-scoop-throw', _SC,
   ('Hocke schulterbreit: Knie 80°, Hüfte 90°, Rumpf 50° vor, Becken 73 cm; Medizinball 4 kg (Ø 25 cm) an gestreckten '
    'Armen zwischen den Fußspitzen, Unterkante 32 cm über dem Boden; hinter der Figur freie Fläche.',
    {'U': 'Hüfte stößt nach vorn, die Beine strecken sich explosiv; die gestreckten Arme schwingen den Ball vor dem '
          'Körper hoch.',
     'E': 'Füße 10 cm in der Luft, Arme fast senkrecht.',
     'R': 'Abwurf leicht hinter dem Kopf (Ballmitte 217 cm), der Ball fliegt nach hinten oben aus dem Bild.',
     'L': 'Landung: Knie federn bis 30°, Arme sinken.',
     'N': 'Stand, dann zurück in die Hocke.'},
    'Arme gestreckt.',
    'Kein Rundrücken unten.'),
   bt_seq(_SC_KEYS),
   {'cam': [-4.5, 0.3, 1.20], 'target': [0.0, 0.3, 1.10], 'lens': 30},
   props=[{'t': 'ball', 'r': 0.125, 'pt': 'BALL', 'color': '#3B4A6B'}],
   soll={'Q': {'knieR': (80, 1), 'huefteR': (90, 1), 'rumpf': (50, 2)}, 'L': {'knieR': (30, 1)}})


# ---------- #2232 Überkopf-Slam ----------
# Medizinball 4 kg (Ø 25 cm, springt zurück). Stand schulterbreit, Ball vor dem Bauch; hoch über den Kopf auf die Ballen,
# dann Rumpf beugen und mit gestreckten Armen auf den Boden schlagen (30 cm vor den Fußspitzen); der Ball springt bis
# 80 cm (Ballmitte) zurück und wird in leichter Hocke (Knie 40°) gefangen; zurück in den Stand.
OS_R = 0.125
OS_HIT = -(0.17 + 0.30)               # Aufprall: Ballmitte 30 cm vor den Fußspitzen (y)
OS_TOP = 0.80                         # Abprall bis Ballmitte 80 cm


def os_poses():
    from ablauf_lib import joint
    from ablauf_lunge import LG_STAND
    S0 = sl_body(0.0, LG_STAND - 0.01, 3.0)
    S = sl_hold(S0, [0.0, -0.28, 1.00], pole=(0.6, 0.3, -1.0))
    U, _ = knee_at(lambda z: bt_arms(sl_body(0.0, z, -3.0, 0.10), 178.0), 2.0, 'R', 0.85, 1.15)
    W, _ = knee_at(lambda z: bt_arms(sl_body(0.0, z, 15.0, 0.02), 120.0), 15.0, 'R', 0.80, 1.10)
    D, _ = knee_at(lambda z: bt_arms(sl_body(0.06, z, 45.0), 20.0), 30.0, 'R', 0.70, 1.05)
    C, _ = knee_at(lambda z: sl_hold(sl_body(0.06, z, 30.0), [0.0, OS_HIT, OS_TOP], pole=(0.6, 0.3, -1.0)), 40.0,
                   'R', 0.70, 1.05)
    nob = lambda p: {k: v for k, v in p.items() if not k.startswith('BALL')}
    fig = [(0, 'S', S), (12, 'U', U), (15, 'W', W), (18, 'D', nob(D)), (28, 'C', C), (40, 'S1', S)]
    rel = (D['BALLy'], D['BALLz'])
    hit = (OS_HIT, OS_R)
    t_up = math.sqrt(2 * (OS_TOP - OS_R) / G)
    f_hit = 28 - t_up * FPS

    def ball(f):
        if f < 18 or f >= 28:
            return None
        if f <= f_hit:
            u = (f - 18) / (f_hit - 18)
            return (rel[0] + (hit[0] - rel[0]) * u, rel[1] + (hit[1] - rel[1]) * u)
        t = (f - f_hit) / FPS
        return (hit[0], OS_R + G * t_up * t - G * t * t / 2)
    frames = sorted({f for f, _, _ in fig} | {19, 20, 22, 24, 26})
    P, keys = {}, []
    for f in frames:
        i = max(j for j, (g, _, _) in enumerate(fig) if g <= f)
        g0, name, p0 = fig[i]
        if f == g0:
            p, key = p0, name
        else:
            g1, _, p1 = fig[i + 1]
            p, key = lerp_pose(p0, p1, (f - g0) / (g1 - g0)), 'B%d' % f
        b = ball(f)
        if b is not None:
            p = dict(p, BALLx=0.0, BALLy=b[0], BALLz=b[1])
        P[key] = p
        keys.append((key, f))
    keys = [(k, (keys[i + 1][1] if i + 1 < len(keys) else 48) - f) for i, (k, f) in enumerate(keys)]
    return P, keys, (U['BALLz'], rel, f_hit)


_OS, _OS_KEYS, _OS_Z = os_poses()
mv('ex-overhead-slam', _OS,
   ('Stand schulterbreit, Medizinball 4 kg (Ø 25 cm) vor dem Bauch.',
    {'U': 'Hoch: Arme gestreckt über dem Kopf, Fersen 10 cm hoch, Körper ganz gestreckt; Ballmitte 213 cm.',
     'W': 'Umkehr: die gestreckten Arme schlagen nach vorn unten.',
     'D': 'Slam: Rumpf 45° gebeugt, Knie 30°; der Ball verlässt die Hände und trifft 30 cm vor den Fußspitzen auf.',
     'C': 'Der Ball springt bis 80 cm zurück; Fang in leichter Hocke (Knie 40°).',
     'S1': 'Bereit: Stand, Ball vor dem Bauch.'},
    'Füße.',
    'Der Ball trifft nicht die Füße.'),
   bt_seq(_OS_KEYS),
   {'cam': [-4.0, -0.2, 1.10], 'target': [0.0, -0.2, 1.05], 'lens': 32},
   props=[{'t': 'ball', 'r': OS_R, 'pt': 'BALL', 'color': '#3B4A6B'}],
   soll={'C': {'knieR': (40, 1)}, 'D': {'knieR': (30, 1)}})


# ---------- #2233 Plyo-Liegestütz auf Kettlebells ----------
# Kettlebell 16 kg steht unter der Brustmitte (Griffmitte 27 cm, Henkel längs = Neutralgriff). Hoher Stütz auf den
# Zehen (Sprunggelenke bei y 0, fest): eine Hand auf dem Henkel, die andere flach 45 cm daneben; der gerade Körper ist
# um die Senkrechte durch die Füße gedreht (Brustmitte zwischen den Händen) und um die Längsachse gerollt, sodass beide
# Arme gestreckt sind. Absenken bis Ellbogen 90°, explosiv ab, in der Luft 45 cm zur Seite, die andere Hand landet am
# Henkel; Arme federn. Zwei Wiederholungen (nach rechts, zurück nach links) = Schleife.
PK_KB_Y = 1.20                   # Henkelmitte vor den Sprunggelenken (unter der Brustmitte, pk_solve)
PK_GRIP = 0.27
PK_W = 0.45
PK_UP = PK_GRIP - 0.02           # palm: Handgelenk 5 cm über der Henkeloberkante


def pk_hands(kb_side):
    other = 'L' if kb_side == 'R' else 'R'
    return {kb_side: (0.0, PK_UP), other: ((1 if other == 'L' else -1) * PK_W, 0.0)}


def pk_pose(alpha, roll, yaw, hands, head=None):
    """Gerader Körper (Beinwinkel alpha), Brust um roll gerollt, um yaw um die Senkrechte durch die Füße gedreht;
    hands = {Seite: (x, Höhe über dem Boden-Stütz)}."""
    import ablauf_anti_extension as A
    from ablauf_carry import palm
    from ablauf_lib import joint, turn
    from lib import BONES
    p0 = A.pike(alpha, 0, head=90 - alpha + 12 if head is None else head)
    p = dict(A.roll_chest(p0, roll), head=p0['head'])          # Kopf bleibt waagerecht (Blick zum Boden)
    q = turn(p, BONES, yaw, 'z')
    a0 = [(joint(p, 'footL')[i] + joint(p, 'footR')[i]) / 2 for i in range(3)]
    a1 = [(joint(q, 'footL')[i] + joint(q, 'footR')[i]) / 2 for i in range(3)]
    q['dx'] += a0[0] - a1[0]
    q['dy'] += a0[1] - a1[1]
    for sd in 'LR':
        q = palm(q, sd, hands[sd][0], PK_KB_Y, up=hands[sd][1])
    return q


def pk_solve(elbow, kb_side='R', kb_elbow=None):
    """(alpha, roll, yaw): beide Ellbogen elbow, Schultermitte über der Mitte zwischen den Händen."""
    import messung
    from ablauf_lib import joint
    so = 1 if kb_side == 'R' else -1
    v = [28.0, so * 45.0, so * 7.0]

    def err(v_):
        p = pk_pose(*v_, pk_hands(kb_side))
        w = messung.winkel(p, ROOT0)[0]
        sl, sr = joint(p, 'upperarmL'), joint(p, 'upperarmR')
        ke = elbow if kb_elbow is None else kb_elbow
        el = {kb_side: ke, 'L' if kb_side == 'R' else 'R': elbow}
        return [w['ellbogenL'] - el['L'], w['ellbogenR'] - el['R'], ((sl[0] + sr[0]) / 2 - so * PK_W / 2) * 100]
    for _ in range(25):
        e = err(v)
        J = []
        for k in range(3):
            d = [0.0] * 3
            d[k] = 0.2
            e2 = err([v[i] + d[i] for i in range(3)])
            J.append([(e2[i] - e[i]) / 0.2 for i in range(3)])
        # J[k][i] = d e_i / d v_k  → löse J^T dv = -e
        import numpy as np
        dv = np.linalg.lstsq(np.array(J).T, -np.array(e), rcond=None)[0]
        v = [v[i] + 0.6 * dv[i] for i in range(3)]
    return v, err(v)


PK_S = (27.93, 39.77, 7.84)          # pk_solve(10, kb_elbow=40): Bodenarm gestreckt, Henkelarm Ellbogen 40°
PK_D = (17.95, 26.06, 9.25)          # pk_solve(90, kb_elbow=110): unten
PK_L = (26.26, 34.21, 8.35)          # pk_solve(30, kb_elbow=60): Landung


def pk_rep(sd):
    """Eine Wiederholung von der Hand sd auf dem Henkel zur Gegenseite (Bilder relativ)."""
    o = 'L' if sd == 'R' else 'R'
    sg = 1 if sd == 'R' else -1
    m = lambda v, s=1: (v[0], s * v[1], s * v[2])
    h0, h1 = pk_hands(sd), pk_hands(o)
    keys = [(0, pk_pose(*m(PK_S, sg), h0)), (14, pk_pose(*m(PK_D, sg), h0)), (17, pk_pose(*m(PK_L, sg), h0))]
    lift = {k: (x, u + 0.05) for k, (x, u) in h0.items()}
    keys.append((20, pk_pose(PK_S[0] + 3.0, sg * PK_S[1] * 0.8, sg * PK_S[2] * 0.8, lift)))
    for f, u in ((22, 0.4), (24, 0.75)):
        hh = {k: (h0[k][0] + (h1[k][0] - h0[k][0]) * u, h0[k][1] + (h1[k][1] - h0[k][1]) * u + 0.10 * math.sin(math.pi * u) + 0.05 * (1 - u))
              for k in 'LR'}
        keys.append((f, pk_pose(PK_S[0] + 7.0 - 4.0 * u, sg * PK_S[1] * (1 - 2 * u), sg * PK_S[2] * (1 - 2 * u), hh)))
    keys += [(26, pk_pose(*m(PK_L, -sg), h1)), (31, pk_pose(*m(PK_D, -sg), h1) if False else pk_pose(*m(PK_L, -sg), h1)),
             (38, pk_pose(*m(PK_S, -sg), h1))]
    return keys


def pk_poses():
    a = pk_rep('R')
    b = pk_rep('L')
    seq = [(f, 'R%d' % f, p) for f, p in a[:-1]] + [(f + 38, 'L%d' % f, p) for f, p in b[:-1]]
    keys = [(n, (seq[i + 1][0] if i + 1 < len(seq) else 76) - f, p) for i, (f, n, p) in enumerate(seq)]
    return {n: p for n, _, p in keys}, [(n, f) for n, f, _ in keys]


def pk_props():
    c, y = '#2A2E37', -PK_KB_Y + 0.04
    a, b = [0.0, y - 0.095, PK_GRIP], [0.0, y + 0.095, PK_GRIP]
    return [{'t': 'ball', 'r': 0.10, 'loc': [0.0, y, 0.10], 'color': KB_COLOR_PK},
            _GR.rohr(a, b, 0.017, c), _GR.rohr(a, [0.0, y - 0.07, 0.15], 0.017, c),
            _GR.rohr(b, [0.0, y + 0.07, 0.15], 0.017, c)]


KB_COLOR_PK = '#2A2E37'
_PK, _PK_KEYS = pk_poses()
mv('ex-plyo-kettlebell-pushups', _PK,
   ('Kettlebell 16 kg unter der Brustmitte (Griff 27 cm hoch, Henkel längs). Hoher Stütz auf den Zehen: rechte Hand am '
    'Henkel, linke flach 45 cm links davon; der gerade Körper ist leicht um die Füße gedreht (Brustmitte zwischen den '
    'Händen) und um die Längsachse gekippt; der Arm am Boden ist gestreckt, der am Henkel 40° gebeugt (der Henkel liegt '
    '27 cm höher).',
    {'R14': 'Absenken: Ellbogen am Boden 90°, am Henkel 110°.',
     'R20': 'Explosiv hoch, beide Hände lösen sich.',
     'R22': 'In der Luft: Schultern 15 cm höher, der Körper schiebt sich nach rechts.',
     'R26': 'Landung 45 cm weiter rechts: linke Hand am Henkel, rechte flach 45 cm rechts davon; Arme federn.',
     'L0': 'Dann zurück nach links.'},
    'Füße.',
    'Die Hand verfehlt den Henkel nicht.'),
   bt_seq(_PK_KEYS),
   {'cam': [-2.4, -2.9, 0.70], 'target': [0.0, -0.75, 0.40], 'lens': 30},
   props=pk_props(),
   soll={'R14': {'ellbogenL': (90, 3)}, 'R0': {'ellbogenL': (10, 3), 'ellbogenR': (40, 3)}})


# ---------- #2234 Plyo-Liegestütz ----------
# Hoher Stütz, Hände flach 40 cm auseinander (Griffmitten ±20 cm) unter den Schultern, Körper gerade; absenken bis
# Ellbogen 90°, explosiv hoch, die Hände heben 10 cm ab (Füße bleiben), Landung an derselben Stelle mit Ellbogen 20°.
PP_X = 0.20


def pp_solve():
    return (_bisect(lambda a: dp_elbow(a, PP_X, 0.0) - 3.0, 10.0, 40.0),
            _bisect(lambda a: dp_elbow(a, PP_X, 0.0) - 90.0, 0.0, 30.0),
            _bisect(lambda a: dp_elbow(a, PP_X, 0.10) - 3.0, 10.0, 45.0),
            _bisect(lambda a: dp_elbow(a, PP_X, 0.0) - 20.0, 10.0, 40.0))


PP_A = (21.98, 14.11, 26.87, 21.58)   # pp_solve(): oben, unten (90°), Flug (Hände 10 cm), Landung (20°)


def pp_poses():
    top, low, fly, land = PP_A
    keys = [(0, 'S', dp_pose(top, PP_X, 0.0)), (14, 'D', dp_pose(low, PP_X, 0.0)),
            (18, 'U', dp_pose((top + fly) / 2, PP_X, 0.04)), (20, 'F', dp_pose(fly, PP_X, 0.10)),
            (22, 'E', dp_pose((top + fly) / 2, PP_X, 0.04)), (24, 'L', dp_pose(land, PP_X, 0.0))]
    return {n: p for _, n, p in keys}, [(n, (keys[i + 1][0] if i + 1 < len(keys) else 34) - f)
                                        for i, (f, n, _) in enumerate(keys)]


_PP, _PP_KEYS = pp_poses()
mv('ex-plyo-push-up', _PP,
   ('Hoher Stütz: Hände flach 40 cm auseinander unter den Schultern, Arme gestreckt, Füße auf den Zehen, Körper gerade; '
    'Schultergelenke 58 cm.',
    {'D': 'Absenken bis Ellbogen 90°: Schultergelenke 40 cm, Brust 18 cm über dem Boden.',
     'U': 'Explosiv hochdrücken, die Hände lösen sich.',
     'F': 'Hände 10 cm in der Luft, Schultergelenke 68 cm; Körper gerade, Füße bleiben am Boden.',
     'L': 'Landung an derselben Stelle mit Ellbogen 20°, dann in die nächste Absenkung.'},
    'Körperlinie, Füße.',
    'Hüfte knickt nicht; keine Landung auf gestreckten Armen.'),
   bt_seq(_PP_KEYS),
   {'cam': [-3.0, -0.75, 0.50], 'target': [0.0, -0.75, 0.40], 'lens': 32},
   soll={'S': {'ellbogenR': (3, 3), 'schulterR': (None, None, 58)}, 'D': {'ellbogenR': (90, 3)},
         'F': {'schulterR': (None, None, 68)}, 'L': {'ellbogenR': (20, 3)}})


# ---------- #2235 Schneller Sprung ----------
# Kasten 45 cm, Vorderkante 40 cm vor den Zehen. Hüpfer auf die Box (Landung flach, Knie 70°), sofort volle Streckung
# mit Armen senkrecht, Sprung 30 cm hoch nach vorn über die Box hinaus, Landung 60 cm hinter der Box (Knie 80°).
QL_H = 0.45
QL_E = -(0.17 + 0.40)            # nahe Kante (Zehen 40 cm davor)
QL_FAR = QL_E - 0.61
QL_A1 = QL_E - 0.24              # Sprunggelenke mitten auf der Box
QL_A2 = QL_FAR - 0.60 - 0.06     # Fersen 60 cm hinter der Box
QL_X = 0.10


def ql_poses():
    st = lambda hy, fy, knee, lean, arms, heel=0.0, up=0.0: bj_stand(hy, fy, knee, lean, arms, heel=heel, up=up,
                                                                     x=QL_X)
    S, zs = st(0.02, 0.0, 15.0, 3.0, (0.0, 10.0))
    C, zc = st(0.10, 0.0, 50.0, 30.0, (-50.0, 10.0))
    T, zt = st(-0.12, 0.0, 5.0, 12.0, (100.0, 10.0), heel=0.15)
    D, zd = st(QL_A1 + 0.08, QL_A1, 30.0, 15.0, (70.0, 10.0), heel=0.03, up=QL_H)
    L, zl = st(QL_A1 + 0.14, QL_A1, 70.0, 30.0, (-30.0, 10.0), up=QL_H)
    T2, zt2 = st(QL_A1 - 0.10, QL_A1, 5.0, 5.0, (175.0, 5.0), heel=0.15, up=QL_H)
    D2, zd2 = st(QL_A2 + 0.10, QL_A2, 30.0, 15.0, (90.0, 10.0), heel=0.03)
    L2, zl2 = st(QL_A2 + 0.16, QL_A2, 80.0, 35.0, (60.0, 10.0))
    U, _ = st(QL_A2 + 0.02, QL_A2, 15.0, 3.0, (0.0, 10.0))
    keys = [(0, 'S', S), (3, 'C', C), (6, 'T', T)]
    f0, f1 = 6, 13
    zf, apex = ballistic(zt, zd, f1 - f0)
    y0, y1 = -0.12, QL_A1 + 0.08
    for f in range(f0 + 1, f1):
        u = (f - f0) / (f1 - f0)
        s = math.sin(math.pi * u)
        s = s ** 0.5                       # Knie früh hoch: Zehen frei über der Kante
        lg = ('t', 10.0 + 80.0 * s + 10.0 * u, 15.0 + 105.0 * s + 15.0 * u, -25.0 + 15.0 * u)
        keys.append((f, 'F%d' % f, bj_air(y0 + (y1 - y0) * u, zf(f - f0), lg, (100.0 - 30.0 * u, 10.0), 12.0)))
    keys += [(f1, 'D', D), (16, 'L', L), (19, 'T2', T2)]
    g0, g1 = 19, 35
    zg, apex2 = ballistic(zt2, zd2, g1 - g0)
    y0, y1 = QL_A1 - 0.10, QL_A2 + 0.10
    for f in range(g0 + 1, g1, 2):
        u = (f - g0) / (g1 - g0)
        s = math.sin(math.pi * u)
        lg = ('t', 5.0 + 40.0 * s + 15.0 * u, 10.0 + 60.0 * s + 20.0 * u, -25.0 + 15.0 * u)
        keys.append((f, 'G%d' % f, bj_air(y0 + (y1 - y0) * u, zg(f - g0), lg, (175.0 - 85.0 * u, 5.0),
                                         5.0 + 10.0 * u)))
    keys += [(g1, 'D2', D2), (39, 'L2', L2), (46, 'U', U)]
    keys = [(n, (keys[i + 1][0] if i + 1 < len(keys) else 48) - f, p) for i, (f, n, p) in enumerate(keys)]
    return {n: p for n, _, p in keys}, [(n, f) for n, f, _ in keys], (zs, zl, zt2, apex2, zl2)


_QL, _QL_KEYS, _QL_Z = ql_poses()
_QL = {n: shift(p, (0.0, 1.0, 0.0)) for n, p in _QL.items()}       # Bahn mittig ins Bühnenlicht
mv('ex-quick-leap', _QL,
   ('Kasten 45 cm; Stand hüftbreit, Zehen 40 cm vor der Box, Knie 15°, Becken 93 cm.',
    {'C': 'Kurz in die Knie, Arme zurück.',
     'T': 'Hüpfer aus der Hüfte, die Knie ziehen früh an (Zehen frei über der Kante).',
     'D': 'Landung mitten auf der Box, Füße flach.',
     'L': 'Knie 70°, Becken 122 cm; ohne Zögern weiter.',
     'T2': 'Volle Streckung, Arme senkrecht über dem Kopf, Absprung nach oben vorn.',
     'G26': 'Scheitel: Becken 179 cm (30 cm über dem Absprung).',
     'D2': 'Landung 60 cm hinter der Box.',
     'L2': 'Abfangen bis Knie 80°, dann aufrichten.'},
    'Rumpf.',
    'Kein Zögern auf der Box.'),
   bt_seq(_QL_KEYS),
   {'cam': [-4.6, 0.0, 1.10], 'target': [0.0, 0.0, 1.00], 'lens': 28},
   props=_GR.kasten(0.0, QL_E + 1.0, hoehe=QL_H),
   soll={'L': {'knieR': (70, 2)}, 'L2': {'knieR': (80, 2)}})


# ---------- #2236 Rückstoß aus dem Stand ----------
# Zweipunktstand (Füße schulterbreit, Knie 60°, Hüfte 70°, Rumpf 40° vor, Hände vor den Knien); Partner (grau) 4 m
# vor der Figur mit dem Medizinball (3 kg, Ø 25 cm) an der Brust. Signal: zwei schnelle Schritte schräg nach links vorn
# (links, dann rechts, je 50 cm), Rumpf richtet sich auf 20° auf; der Partner stößt den Ball, die Figur fängt ihn auf
# Brusthöhe mit gebeugten Armen, die Ellbogen geben nach bis an die Brust, sofort Brustpass zurück. Bereit: zwei
# Schritte zurück auf den Start, wieder in den Zweipunktstand (Schleife 3,0 s).
RS_X = 0.17
RS_D = 0.50 / math.sqrt(2.0)          # Schritt 50 cm schräg (45°) nach links vorn
RS_PARTNER = -4.0
RS_R = 0.125
RS_HY = 0.0                           # rs_solve(): Becken über den Sprunggelenken für Hüfte 70°


def rs_pose(cx, hy, feet, knee, lean, side='R', arms=None, head=None, fin=None):
    """Stand mit Füßen feet = {Seite: (x, y, Höhe über dem Boden)} in der Welt; Beckenmitte bei x cx, y hy; Höhe aus
    dem Kniewinkel des Beins side; fin setzt die Arme, solange das Becken noch bei x 0 steht."""
    legs = {}
    for sd, sx in (('L', 1), ('R', -1)):
        x, y, up = feet[sd]
        legs[sd] = ('g', y, 0.0, up, 0.0, sx * (x - cx))
    p, _ = knee_at(lambda z: gs_pose(hy, z, lean, legs, arms, head=lean * 0.4 if head is None else head), knee,
                   side, 0.55, 1.05)
    if fin:
        p = fin(p)
    p = shift(p, (cx, 0.0, 0.0))
    return dict(p, BALLx=p['BALLx'] + cx) if 'BALLx' in p else p


def rs_knees(p):
    """Hände hängen vor den Knien."""
    from ablauf_lib import hand_to, joint
    for sd, sx in (('L', 1), ('R', -1)):
        k = joint(p, 'shin' + sd)
        p = hand_to(p, sd, [k[0], k[1] - 0.12, k[2] - 0.02], (sx * 0.6, 0.6, -0.2))
    return p


def rs_start(hy):
    return rs_knees(rs_pose(0.0, hy, {'L': (RS_X, 0.0, 0.0), 'R': (-RS_X, 0.0, 0.0)}, 60.0, 40.0))


def rs_solve():
    import messung
    return _bisect(lambda h: messung.winkel(rs_start(h), ROOT0)[0]['huefteR'] - 70.0, -0.10, 0.40)


RS_CATCH, RS_CHEST = 0.483, MP_FWD   # Ballmitte vor den Schultergelenken: Fang Ellbogen 60°, an der Brust 120°
RS_P_CATCH = 0.483                   # Partner fängt mit Ellbogen 60°


def rs_partner_place(q, yaw):
    """Partnerpose (gebaut mit Blick nach −y, Becken bei 0) um yaw Grad drehen und RS_PARTNER vor die Figur stellen;
    Pose-Punkte des Partners und Ballmitte in der Welt."""
    from ablauf_gang import partner_points
    from ablauf_lib import joint
    from ablauf_lunge import turned
    c = [(joint(q, 'thighL')[i] + joint(q, 'thighR')[i]) / 2 for i in range(2)]
    a = math.radians(yaw)
    b = (q['BALLx'] - c[0], q['BALLy'] - c[1])
    ball = (c[0] + b[0] * math.cos(a) - b[1] * math.sin(a), RS_PARTNER + c[1] + b[0] * math.sin(a) +
            b[1] * math.cos(a), q['BALLz'])
    return partner_points(shift(turned(q, yaw), (0.0, RS_PARTNER, 0.0))), ball


def rs_poses():
    from ablauf_carry import twist_arms
    stand = {'L': (RS_X, 0.0, 0.0), 'R': (-RS_X, 0.0, 0.0)}
    one = {'L': (RS_X + RS_D, -RS_D, 0.0), 'R': (-RS_X, 0.0, 0.0)}
    two = {'L': (RS_X + RS_D, -RS_D, 0.0), 'R': (-RS_X + RS_D, -RS_D, 0.0)}
    air_l = {'L': (RS_X + RS_D / 2, -RS_D / 2, 0.10), 'R': (-RS_X, 0.0, 0.0)}
    air_r = {'L': (RS_X + RS_D, -RS_D, 0.0), 'R': (-RS_X + RS_D / 2, -RS_D / 2, 0.10)}
    S = rs_start(RS_HY)
    A1 = rs_pose(0.09, -0.06, air_l, 50.0, 34.0, 'R', {'L': (10.0, 50.0), 'R': (25.0, 60.0)})
    B1 = rs_pose(RS_D / 2, -RS_D / 2, one, 40.0, 28.0, 'L', {'L': (30.0, 70.0), 'R': (30.0, 70.0)})
    A2 = rs_pose(RS_D * 0.75, -RS_D * 0.8, air_r, 35.0, 24.0, 'L', {'L': (40.0, 80.0), 'R': (40.0, 80.0)})
    B0 = rs_pose(RS_D, -RS_D, two, 30.0, 20.0)
    Rd = rs_pose(RS_D, -RS_D, two, 30.0, 20.0, fin=lambda p: mp_chest(p, RS_CATCH + 0.05))
    K = rs_pose(RS_D, -RS_D, two, 30.0, 20.0, fin=lambda p: mp_chest(p, RS_CATCH))
    Y = rs_pose(RS_D, -RS_D, two, 30.0, 20.0, fin=lambda p: mp_chest(p, RS_CHEST))
    R = rs_pose(RS_D, -RS_D - 0.03, two, 25.0, 24.0, fin=lambda p: sl_straight(p, [0.0, -1.0, 0.0]))
    Fo = twist_arms({k: v for k, v in R.items() if not k.startswith('BALL')}, MP_TWIST)
    N = rs_pose(RS_D, -RS_D, two, 30.0, 20.0, 'R', {'L': (40.0, 80.0), 'R': (40.0, 80.0)})
    E0 = rs_pose(0.0, 0.0, stand, 30.0, 25.0, 'R', {'L': (20.0, 60.0), 'R': (20.0, 60.0)})
    fig = [(0, 'S', S), (3, 'S1', S), (6, 'A1', A1), (9, 'B1', B1), (12, 'A2', A2), (15, 'B0', B0), (19, 'Rd', Rd),
           (21, 'K', K), (27, 'Y', Y), (31, 'Y1', Y), (37, 'R', R), (41, 'Fo', Fo), (46, 'N', N), (50, 'C2', A2),
           (54, 'C1', B1), (58, 'C0', A1), (62, 'E', E0)]
    # Partner: Ball an der Brust, Stoß bis Bild 7, Arme bleiben vorn, Fang Bild 51, Ball an die Brust bis Bild 58
    q0 = mp_stance(0.0)
    yaw = 180.0 - math.degrees(math.atan2(RS_D, -RS_PARTNER - RS_D))
    pa = [(0, mp_chest(q0, MP_FWD)), (3, mp_chest(q0, MP_FWD)),
          (7, sl_straight(mp_stance(0.0, 8.0), [0.0, -math.cos(0.1), math.sin(0.1)])),
          (13, mp_chest(q0, RS_P_CATCH + 0.03)), (51, mp_chest(q0, RS_P_CATCH)), (58, mp_chest(q0, MP_FWD)),
          (72, mp_chest(q0, MP_FWD))]
    T = 14
    rel1 = rs_partner_place(pa[2][1], yaw)[1]
    c1 = (K['BALLx'], K['BALLy'], K['BALLz'])
    rel2 = (R['BALLx'], R['BALLy'], R['BALLz'])
    c2 = rs_partner_place(pa[4][1], yaw)[1]

    def arc(a, b, f):
        t, tt = f / FPS, T / FPS
        vz = (b[2] - a[2] + G * tt * tt / 2) / tt
        return [a[0] + (b[0] - a[0]) * f / T, a[1] + (b[1] - a[1]) * f / T, a[2] + vz * t - G * t * t / 2]

    def at(keys, f):
        i = max(j for j, (g, _) in enumerate(keys) if g <= f)
        g0, p0 = keys[i]
        if f == g0 or i + 1 == len(keys):
            return p0
        g1, p1 = keys[i + 1]
        return lerp_pose(p0, p1, (f - g0) / (g1 - g0))
    end = 72
    figk = [(f, p) for f, _, p in fig] + [(end, S)]
    names = {f: n for f, n, _ in fig}
    P, keys = {}, []
    for f in sorted(set(names) | set(range(0, end, 2))):
        p = at(figk, f)
        pts, pball = rs_partner_place(at(pa, f), yaw)
        if 7 < f < 21:
            ball = arc(rel1, c1, f - 7)
        elif 21 <= f <= 37:
            ball = (p['BALLx'], p['BALLy'], p['BALLz'])
        elif 37 < f < 51:
            ball = arc(rel2, c2, f - 37)
        else:
            ball = pball
        name = names.get(f, 'B%d' % f)
        P[name] = dict(p, BALLx=ball[0], BALLy=ball[1], BALLz=ball[2], **pts)
        keys.append((name, f))
    keys = [(n, (keys[i + 1][1] if i + 1 < len(keys) else end) - f) for i, (n, f) in enumerate(keys)]
    return P, keys


_RS, _RS_KEYS = rs_poses()
_RS = {k: dict(shift(p, (0.0, 1.9, 0.0)), **{n: v + 1.9 for n, v in p.items()                    # ins Bühnenlicht
                                             if n[-1] == 'y' and (n.startswith('BALL') or n.startswith('Q'))})
       for k, p in _RS.items()}
mv('ex-return-push-from-stance', _RS,
   ('Zweipunktstand: Füße schulterbreit, Knie 60°, Hüfte 70°, Rumpf 40° vor, Becken 82 cm, Hände hängen vor den '
    'Knien. Partner (grau) 4 m vor der Figur, Medizinball 3 kg (Ø 25 cm) an der Brust.',
    {'A1': 'Signal: schneller Schritt links 50 cm schräg nach links vorn.',
     'A2': 'Schritt rechts 50 cm nach; der Partner stößt den Ball.',
     'B0': 'Stand schulterbreit, Knie 30°, Rumpf auf 20° aufgerichtet, Hände vor der Brust bereit.',
     'K': 'Fangen auf Brusthöhe (Ballmitte 124 cm) mit gebeugten Armen (Ellbogen 60°), Daumen hinten.',
     'Y': 'Ellbogen geben nach, Ball an die Brust.',
     'R': 'Sofort Brustpass: Arme strecken waagerecht nach vorn, der Ball fliegt zum Partner.',
     'N': 'Bereit; zwei Schritte zurück auf den Start und wieder in den Zweipunktstand.'},
    'Blick zum Ball.',
    'Kein Fangen mit gestreckten Armen.'),
   bt_seq(_RS_KEYS),
   {'cam': [-7.0, 0.0, 1.20], 'target': [0.2, 0.0, 1.00], 'lens': 30},
   props=[{'t': 'ball', 'r': RS_R, 'pt': 'BALL', 'color': '#3B4A6B'}] + __import__('ablauf_gang').partner_props(),
   soll={'S': {'knieR': (60, 2), 'huefteR': (70, 2), 'rumpf': (40, 2)},
         'B0': {'rumpf': (20, 2)}, 'K': {'ellbogenR': (60, 3)}, 'R': {'ellbogenR': (2, 3)}})


# ---------- #2237 Raketensprung ----------
# Stand schulterbreit, Arme seitlich; halbe Hocke Knie 90° (Becken 66 cm), Arme leicht zurück; explosive Streckung,
# Flug mit gestrecktem Körper, Arme senkrecht über dem Kopf, Zehen gestreckt; Landung auf den Ballen, Knie federn bis
# 70°, aufrichten (1,6 s).
RJ_X = 0.16


def rj_stand(hy, knee, lean, arm, heel=0.0, elbow=5.0):
    legs = {sd: ('g', 0.0, heel, 0.0, 0.0, RJ_X) for sd in 'LR'}
    return knee_at(lambda z: gs_pose(hy, z, lean, legs, {sd: (arm, elbow, 0.10) for sd in 'LR'}, head=-lean * 0.5),
                   knee, 'R', 0.40, 1.10)


def rj_poses(n=12):
    S, zs = rj_stand(0.02, 3.0, 2.0, 0.0)
    Q, zq = rj_stand(0.10, 90.0, 30.0, -25.0)
    T, zt = rj_stand(-0.01, 3.0, 4.0, 150.0, heel=0.16)
    D, zd = rj_stand(0.01, 20.0, 8.0, 120.0, heel=0.06)
    L, zl = rj_stand(0.07, 70.0, 22.0, 20.0)
    zf, apex = ballistic(zt, zd, n)
    air = lambda f, arm: gs_pose(0.0, zf(f), 0.0, {sd: ('t', 0.0, 2.0, -55.0) for sd in 'LR'},
                                 {sd: (arm, 3.0, 0.08) for sd in 'LR'}, head=0.0)
    keys = [(0, 'S', S), (4, 'S1', S), (12, 'Q', Q), (15, 'T', T), (15 + n // 2, 'A', air(n / 2, 180.0)),
            (15 + n, 'D', D), (19 + n, 'L', L), (23 + n, 'U', rj_stand(0.03, 20.0, 6.0, 10.0)[0])]
    keys = [(nm, (keys[i + 1][0] if i + 1 < len(keys) else 38) - f, p) for i, (f, nm, p) in enumerate(keys)]
    return {nm: p for nm, _, p in keys}, [(nm, f) for nm, f, _ in keys], (zs, zq, apex, zl)


_RJ, _RJ_KEYS, _RJ_Z = rj_poses()
mv('ex-rocket-jump', _RJ,
   ('Stand schulterbreit, Arme seitlich am Körper; Becken 93 cm.',
    {'Q': 'Halbe Hocke: Knie 90°, Becken 67 cm, Rumpf 30° vor, Arme leicht zurück.',
     'T': 'Explosive Streckung von Hüfte, Knie und Sprunggelenk, Arme schwingen gestreckt nach oben.',
     'A': 'Höchster Punkt: Körper gestreckt, Arme senkrecht (Fingerspitzen 252 cm), Becken 132 cm, Zehen gestreckt '
          '32 cm über dem Boden.',
     'D': 'Landung auf den Ballen, Arme senken.',
     'L': 'Knie federn auf 70° (Becken 77 cm), dann aufrichten.'},
    'Körper gestreckt in der Luft.',
    'Knie ziehen nicht an.'),
   bt_seq(_RJ_KEYS),
   {'cam': [-0.9, -4.2, 1.20], 'target': [0.0, 0.0, 1.20], 'lens': 30},
   soll={'Q': {'knieR': (90, 2)}, 'L': {'knieR': (70, 2)}, 'A': {'knieR': (2, 3), 'rumpf': (0, 2)}})


# ---------- #2238 Scherensprung ----------
# Tiefer Ausfallschritt (rechts vorn): vorderes Schienbein senkrecht, Knie 90°, hinterer Ballen 108 cm hinter dem
# vorderen Sprunggelenk (die Doku nannte 90 cm: dann steht der hintere Fuß mit den Zehen im Boden), hinteres Knie 5 cm über dem Boden, Becken 49 cm; Arme gegengleich (links vorn). Absprung über
# beide Beine mit Armschwung, im Flug kreuzen die Beine, Landung gespiegelt (links vorn) und federn in den tiefen
# Ausfallschritt. Zwei Wiederholungen (rechts, links) als Schleife; das Becken bleibt über derselben Stelle.
SJ_BALL = 1.08                # hinterer Ballen hinter dem vorderen Sprunggelenk (Schienbein senkrecht, Knie 5 cm)
SJ_X = 0.075


def sj_low(front):
    from ablauf_lunge import lunge_low
    from ablauf_lib import joint
    p, ank = lunge_low(front, shin=0.0, knee=90.0, lean=5.0, gap=0.05, ball=SJ_BALL, x=SJ_X)
    c = (joint(p, 'thighL')[1] + joint(p, 'thighR')[1]) / 2
    return shift(p, (0.0, -c, 0.0)), -c, ank[0] - c


def sj_arms(front, flex_f, flex_b, elbow=90.0):
    """Arme gegengleich: der Arm gegenüber dem vorderen Bein vorn."""
    other = 'L' if front == 'R' else 'R'
    return {other: (flex_f, elbow), front: (flex_b, elbow)}


def sj_with_arms(p, arms):
    from ablauf_sprint import arm
    for sd, a in arms.items():
        p = arm(p, sd, *a)
    return p


def sj_split(front, knee, heel_f, heel_b, arms, lean=3.0):
    """Schrittstellung auf den Ballen wie im tiefen Ausfallschritt, Beine fast gestreckt (Knie vorn knee)."""
    _, fy, by = sj_low(front)
    rear = 'L' if front == 'R' else 'R'
    legs = {front: ('g', fy, heel_f, 0.0, 0.0, SJ_X), rear: ('g', by - 0.10, heel_b, 0.0, 0.0, SJ_X)}
    return knee_at(lambda z: gs_pose(0.0, z, lean, legs, arms, head=0.0), knee, front, 0.45, 1.10)


def sj_rep(front):
    """Eine Wiederholung ab dem tiefen Ausfallschritt mit front vorn: Liste (Bild, Name, Pose), Höhen."""
    rear = 'L' if front == 'R' else 'R'
    low = sj_with_arms(sj_low(front)[0], sj_arms(front, 45.0, -35.0))
    T, zt = sj_split(front, 5.0, 0.15, 0.22, {sd: (150.0, 20.0) for sd in 'LR'})
    D, zd = sj_split(rear, 25.0, 0.10, 0.20, {sd: (110.0, 30.0) for sd in 'LR'}, lean=4.0)
    n = SJ_N
    zf, apex = ballistic(zt, zd, n)
    air = []
    for i, (thf, knf, thb, knb, arm) in enumerate(((25.0, 35.0, -20.0, 60.0, 160.0), (10.0, 70.0, 5.0, 80.0, 165.0),
                                                     (-10.0, 85.0, 25.0, 70.0, 160.0),
                                                     (-20.0, 60.0, 40.0, 40.0, 140.0))):
        f = (i + 1) * n / 5.0
        legs = {front: ('t', thf, knf, -25.0), rear: ('t', thb, knb, -25.0)}
        air.append((f, gs_pose(0.0, zf(f), 2.0, legs, {sd: (arm, 20.0) for sd in 'LR'}, head=0.0)))
    keys = [(0, 'Q' + front, low), (7, 'T' + front, T)]
    keys += [(7 + round(f), 'F%s%d' % (front, i), p) for i, (f, p) in enumerate(air)]
    keys += [(7 + n, 'D' + front, D)]
    return keys, (zt, apex, zd)


SJ_N = 11                     # Flug 11 Bilder: Becken bis 110 cm


def sj_poses():
    k1, z = sj_rep('R')
    k2, _ = sj_rep('L')
    keys = k1 + [(f + 29, nm, p) for f, nm, p in k2]
    keys = [(nm, (keys[i + 1][0] if i + 1 < len(keys) else 58) - f, p) for i, (f, nm, p) in enumerate(keys)]
    return {nm: p for nm, _, p in keys}, [(nm, f) for nm, f, _ in keys], z


_SJ, _SJ_KEYS, _SJ_Z = sj_poses()
mv('ex-scissors-jump', _SJ,
   ('Tiefer Ausfallschritt: rechter Fuß vorn, Schienbein senkrecht, Knie 90°; linker Ballen 108 cm hinter dem rechten '
    'Sprunggelenk, linkes Knie 5 cm über dem Boden; Becken 49 cm, Rumpf aufrecht; Arme gegengleich gebeugt (linker vorn).',
    {'TR': 'Absprung: beide Beine strecken, die Arme schwingen hoch.',
     'FR1': 'Flug: das rechte Bein schwingt nach hinten, das linke nach vorn; Becken 110 cm, Füße 28 cm über dem Boden.',
     'DR': 'Landung gespiegelt: links vorn auf dem Ballen, die Beine federn in den tiefen Ausfallschritt.',
     'QL': 'Unten links vorn, Arme gegengleich (rechter vorn); nächster Sprung zurück.'},
    'Rumpf aufrecht; das Becken bleibt über derselben Stelle.',
    'Hinteres Knie schlägt nicht auf.'),
   bt_seq(_SJ_KEYS),
   {'cam': [-3.4, 0.0, 0.90], 'target': [0.0, 0.0, 0.80], 'lens': 30},
   soll={'QR': {'knieR': (90, 2), 'rumpf': (5, 2)}, 'QL': {'knieL': (90, 2)},
         'FR1': {'becken': (None, None, 110)}})


# ---------- #2239 Seitlicher Standweitsprung ----------
# Stand hüftbreit, Knie 30°, Hüfte 30°; Ausholen mit Knie 70°, Gewicht und Arme nach links; Abdruck vor allem über das
# linke Bein nach rechts oben, Arme schwingen nach rechts oben; Flug (Becken bis 110 cm, Füße 20 cm hoch), Landung
# 130 cm weiter rechts auf beiden Füßen, Knie 70°, aufrichten. Danach derselbe Sprung gespiegelt zurück (Schleife).
SW_X = 0.09
SW_D = 1.30
SW_HY = 0.0432                      # sw_solve(): Becken über den Sprunggelenken für Hüfte 30°
SW_N = 8                            # Flug 8 Bilder: Becken bis 110 cm


def sw_feet(c, up=0.0):
    return {'L': (c + SW_X, 0.0, up), 'R': (c - SW_X, 0.0, up)}


def sw_arms(flex, elbow, d):
    """Arme schwingen in Richtung d (−1 rechts, +1 links): seitliche Anteile beider Arme zeigen dorthin."""
    return {'L': (flex, elbow, 0.55 * d if d > 0 else 0.45 * d), 'R': (flex, elbow, -0.45 * d if d > 0 else -0.55 * d)}


def sw_start(hy, c=0.0):
    return rs_pose(c, hy, sw_feet(c), 30.0, 12.0, 'R', {'L': (10.0, 30.0), 'R': (10.0, 30.0)}, head=0.0)


def sw_solve():
    import messung
    return _bisect(lambda h: messung.winkel(sw_start(h), ROOT0)[0]['huefteR'] - 30.0, -0.10, 0.30)


def sw_rep(c0, d):
    """Sprung von x c0 um SW_D in Richtung d (−1 rechts, +1 links): Liste (Bild, Name, Pose), Höhen."""
    sd_push = 'L' if d < 0 else 'R'                    # Abdruckbein = Bein gegenüber der Sprungrichtung
    c1 = c0 + d * SW_D
    tag = 'r' if d < 0 else 'l'
    S = sw_start(SW_HY, c0)
    C = rs_pose(c0 - d * 0.07, 0.07, sw_feet(c0), 70.0, 30.0, 'R', sw_arms(25.0, 25.0, -d), head=-10.0)
    feet_t = sw_feet(c0)
    o = 'R' if sd_push == 'L' else 'L'
    feet_t[o] = (feet_t[o][0], 0.0, 0.03)
    from ablauf_gang import gs_pose as _gs
    legs_t = {}                                        # Fersen hoch beim Abdruck
    for sd, sx in (('L', 1), ('R', -1)):
        x, y, up = feet_t[sd]
        legs_t[sd] = ('g', y, 0.16 if sd == sd_push else 0.10, up, 0.0, sx * (x - (c0 + d * 0.10)))
    T, zt = knee_at(lambda z: _gs(-0.01, z, 6.0, legs_t, sw_arms(120.0, 15.0, d), head=0.0), 5.0, sd_push, 0.70, 1.20)
    T = shift(T, (c0 + d * 0.10, 0.0, 0.0))
    D = rs_pose(c1 + d * 0.05, 0.02, sw_feet(c1), 30.0, 12.0, 'R', sw_arms(60.0, 30.0, d), head=0.0)
    L = rs_pose(c1, 0.07, sw_feet(c1), 70.0, 30.0, 'R', {'L': (40.0, 40.0), 'R': (40.0, 40.0)}, head=-10.0)
    from ablauf_lib import joint
    hz = lambda p: (joint(p, 'thighL')[2] + joint(p, 'thighR')[2]) / 2
    zt, zd = hz(T), hz(D)
    zf, apex = ballistic(zt, zd, SW_N)
    xt, xd = c0 + d * 0.10, c1 + d * 0.05
    keys = [(0, 'S' + tag, S), (12, 'C' + tag, C), (17, 'T' + tag, T)]
    for i in range(1, SW_N):
        u = i / SW_N
        s = math.sin(math.pi * u)
        lg = ('t', 5.0 + 20.0 * s + 5.0 * u, 10.0 + 35.0 * s + 10.0 * u, -40.0 + 25.0 * u)
        p = gs_pose(0.0, 0.0, 6.0 * (1 - u) + 10.0 * u, {sd: lg for sd in 'LR'}, sw_arms(120.0 - 50.0 * u, 20.0, d),
                    head=0.0)
        pz = hz(p)
        p = shift(p, (xt + (xd - xt) * u, 0.0, zf(i) - pz))
        keys.append((17 + i, 'F%s%d' % (tag, i), p))
    keys += [(17 + SW_N, 'D' + tag, D), (33, 'L' + tag, L)]
    return keys, (hz(S), hz(C), zt, apex, hz(L))


def sw_poses():
    off = SW_D / 2
    k1, z = sw_rep(0.0, -1.0)
    k2, _ = sw_rep(-SW_D, 1.0)
    keys = k1 + [(f + 43, nm, p) for f, nm, p in k2]
    keys = [(nm, (keys[i + 1][0] if i + 1 < len(keys) else 86) - f, shift(p, (off, 0.0, 0.0)))
            for i, (f, nm, p) in enumerate(keys)]
    return {nm: p for nm, _, p in keys}, [(nm, f) for nm, f, _ in keys], z


_SW, _SW_KEYS, _SW_Z = sw_poses()
mv('ex-side-standing-long-jump', _SW,
   ('Athletischer Stand hüftbreit, Knie 30°, Hüfte 30°, Becken 91 cm; Kopf und Brust hoch.',
    {'Cr': 'Ausholen: Knie 70° (Becken 78 cm), Gewicht nach links, Arme schwingen nach links.',
     'Tr': 'Abdruck vor allem über das linke Bein nach rechts oben, Arme schwingen nach rechts oben.',
     'Fr4': 'Flug: Becken 110 cm, Füße gut 20 cm hoch, Rumpf frontal.',
     'Dr': 'Landung 130 cm weiter rechts auf beiden Füßen.',
     'Lr': 'Abfangen bis Knie 70°, aufrichten.',
     'Sl': 'Derselbe Sprung gespiegelt zurück nach links.'},
    'Rumpf frontal.',
    'Keine Drehung in Sprungrichtung.'),
   bt_seq(_SW_KEYS),
   {'cam': [0.0, -5.0, 1.00], 'target': [0.0, 0.0, 0.85], 'lens': 30},
   soll={'Sr': {'knieR': (30, 2), 'huefteR': (30, 2)}, 'Cr': {'knieR': (70, 2)}, 'Lr': {'knieR': (70, 2)}})


# ---------- #2240 Box Shuffle von Seite zu Seite ----------
# Kasten 30 cm hoch, 40 cm breit, quer vor der Figur (Mitte x 0). Start rechts neben der Box: linkes Sprunggelenk auf
# der Boxmitte (flach, Knie 105°; die Doku nannte 80°: dann hinge der rechte Fuß 9 cm über dem Boden), rechtes 25 cm
# rechts der Box am Boden; Abdruck über links, Flug nach links über die
# Box, Landung rechts auf der Boxmitte, links 25 cm links der Box. Becken wandert 45 cm (die Doku nannte 65 cm: bei
# diesen Fußstellungen liegen die Beckenmitten 45 cm auseinander). Zwei Wiederholungen (hin und her) als Schleife.
SF_H = 0.30
SF_W = 0.40
SF_OUT = SF_W / 2 + 0.25          # Sprunggelenk am Boden neben der Box
SF_N = 6                          # Flug 6 Bilder
SF_Y0 = 0.225                     # Vorderkante der Box: Fuß mittig auf der Tiefe
SF_KNEE = 105.0                   # Knie auf der Box: erst ab 98° erreicht der andere Fuß den Boden


def sf_at(cx, hz, feet, lean, arms, hy=0.0):
    """Becken bei (cx, hz) frei; Füße feet = {Seite: (x, Höhe über dem Boden, Ferse hoch)} in der Welt."""
    legs = {sd: ('g', 0.0, feet[sd][2], feet[sd][1], 0.0, sx * (feet[sd][0] - cx))
            for sd, sx in (('L', 1), ('R', -1))}
    return shift(gs_pose(hy, hz, lean, legs, arms, head=0.0), (cx, 0.0, 0.0))


def sf_stand(d, knee, lean, arms, heel_box=0.0, heel_floor=0.0, hy=0.0):
    """d = −1: rechts neben der Box (links oben), d = +1: links neben der Box (rechts oben)."""
    box, flo = ('L', 'R') if d < 0 else ('R', 'L')
    x_flo = d * SF_OUT
    feet = {box: (0.0, SF_H, heel_box), flo: (x_flo, 0.0, heel_floor)}
    cx = x_flo / 2
    p, z = knee_at(lambda z: sf_at(cx, z, feet, lean, arms, hy), knee, box, 0.50, 1.30)
    return p, z, cx


def sf_rep(d):
    """Sprung von der Seite d (−1 rechts) zur anderen; Liste (Bild, Name, Pose), Höhen."""
    tag = 'r' if d < 0 else 'l'
    S, zs, cs = sf_stand(d, SF_KNEE, 20.0, {'L': (-20.0, 40.0), 'R': (-20.0, 40.0)})
    T, zt, ct = sf_stand(d, 55.0, 10.0, {'L': (90.0, 30.0), 'R': (90.0, 30.0)}, heel_box=0.10, heel_floor=0.10)
    D, zd, cd = sf_stand(-d, 65.0, 12.0, {'L': (60.0, 40.0), 'R': (60.0, 40.0)})
    zf, apex = ballistic(zt, zd, SF_N)
    box0 = 'L' if d < 0 else 'R'                  # zuerst auf der Box, landet am Boden
    flo0 = 'R' if d < 0 else 'L'
    sm = lambda v: 3 * v * v - 2 * v ** 3
    keys = [(0, 'S' + tag, S), (3, 'T' + tag, T)]
    for i in range(1, SF_N):
        u = i / SF_N
        hb = math.sin(math.pi * u)
        xa = -d * SF_OUT * sm(min(1.0, u / 0.7))         # Boxfuß: erst seitlich über die Kante, dann hinunter
        za = SF_H + 0.10 * hb - SF_H * sm(max(0.0, (u - 0.5) / 0.5))
        xb = d * SF_OUT * (1.0 - sm(max(0.0, (u - 0.3) / 0.7)))
        zb = SF_H * sm(min(1.0, u / 0.5)) + 0.10 * hb
        feet = {box0: (xa, za, 0.0), flo0: (xb, zb, 0.0)}
        p = sf_at(ct + (cd - ct) * u, zf(i), feet, 5.0 + 3.0 * u, {sd: (90.0 + 40.0 * hb, 30.0) for sd in 'LR'})
        keys.append((3 + i, 'F%s%d' % (tag, i), p))
    keys += [(3 + SF_N, 'D' + tag, D)]
    return keys, (zs, zt, apex, zd, cs, cd)


def sf_poses():
    k1, z = sf_rep(-1.0)
    k2, _ = sf_rep(1.0)
    keys = k1 + [(f + 19, nm, p) for f, nm, p in k2]
    keys = [(nm, (keys[i + 1][0] if i + 1 < len(keys) else 38) - f, p) for i, (f, nm, p) in enumerate(keys)]
    return {nm: p for nm, _, p in keys}, [(nm, f) for nm, f, _ in keys], z


_SF, _SF_KEYS, _SF_Z = sf_poses()
mv('ex-side-to-side-box-shuffle', _SF,
   ('Kasten 30 cm hoch, 40 cm breit, quer vor der Figur. Rechts neben der Box: linker Fuß flach auf der Boxmitte, '
    'Knie 105°; rechter Fuß 25 cm rechts der Box am Boden; Becken 89 cm.',
    {'Tr': 'Abdruck über den linken Fuß, Arme schwingen hoch.',
     'Fr3': 'Flug nach links über die Box: Becken 124 cm, der linke Fuß geht seitlich über die Kante, der rechte hoch '
            'auf die Box.',
     'Dr': 'Landung: rechter Fuß auf der Boxmitte, linker Fuß 25 cm links der Box; Becken 45 cm weiter links.',
     'Sl': 'Unten gespiegelt (rechtes Knie 105°), Sprung zurück nach rechts.'},
    'Blick nach vorn.',
    'Fuß verfehlt die Boxmitte nicht.'),
   bt_seq(_SF_KEYS),
   {'cam': [0.0, -4.0, 1.00], 'target': [0.0, 0.0, 0.80], 'lens': 32},
   props=_GR.kasten(0.0, SF_Y0, hoehe=SF_H, breit=SF_W),
   soll={'Sr': {'knieL': (105, 2)}, 'Sl': {'knieR': (105, 2)}})


# ---------- #2241 Einbeiniges Anfersen im Sprung ----------
# Stand auf dem rechten Bein (Sprunggelenk 3 cm rechts der Mitte, unter dem Becken), Knie 15°; linkes Knie gehoben
# (Hüfte 70°, Knie 90°); Arme 90° gebeugt. Gegenbewegung Knie 45°, Absprung über rechts mit gegengleichem Armschwung,
# im Flug Ferse rechts zum Gesäß (Knie 140°, Hüfte gestreckt), Landung rechts mit Knie 35°.
LK_X = 0.03
LK_FREE = ('t', 70.0, 90.0, -20.0)


def lk_stand(hy, knee, lean, arms, heel=0.0):
    legs = {'R': ('g', 0.0, heel, 0.0, 0.0, LK_X), 'L': LK_FREE}
    return knee_at(lambda z: gs_pose(hy, z, lean, legs, arms, head=0.0), knee, 'R', 0.50, 1.10)


def lk_air(hz, right, lean, arms):
    return gs_pose(0.0, hz, lean, {'R': right, 'L': LK_FREE}, arms, head=0.0)


def lk_poses():
    S, zs = lk_stand(0.02, 15.0, 3.0, {'L': (-10.0, 90.0), 'R': (10.0, 90.0)})
    C, zc = lk_stand(0.07, 45.0, 18.0, {'L': (25.0, 90.0), 'R': (-35.0, 90.0)})
    T, zt = lk_stand(-0.02, 5.0, 5.0, {'L': (-35.0, 90.0), 'R': (60.0, 90.0)}, heel=0.15)
    D, zd = lk_stand(0.01, 20.0, 6.0, {'L': (10.0, 90.0), 'R': (-5.0, 90.0)}, heel=0.05)
    L, zl = lk_stand(0.04, 35.0, 10.0, {'L': (0.0, 90.0), 'R': (5.0, 90.0)})
    f0, f1 = 8, 15
    zf, apex = ballistic(zt, zd, f1 - f0)
    keys = [(0, 'S', S), (5, 'C', C), (f0, 'T', T)]
    for f, right, arms in ((10, ('t', 0.0, 90.0, -40.0), (-30.0, 50.0)),
                           (12, ('t', 0.0, 140.0, -45.0), (-20.0, 30.0)),
                           (14, ('t', 0.0, 60.0, -35.0), (0.0, 10.0))):
        a = {'L': (arms[0], 90.0), 'R': (arms[1], 90.0)}
        keys.append((f, 'A%d' % f, lk_air(zf(f - f0), right, 3.0, a)))
    keys += [(f1, 'D', D), (19, 'L', L)]
    keys = [(n, (keys[i + 1][0] if i + 1 < len(keys) else 24) - f, p) for i, (f, n, p) in enumerate(keys)]
    return {n: p for n, _, p in keys}, [(n, f) for n, f, _ in keys], (zs, zc, apex, zd)


_LK, _LK_KEYS, _LK_Z = lk_poses()
mv('ex-single-leg-butt-kick', _LK,
   ('Stand auf dem rechten Bein, Knie 15°, Becken 93 cm; linkes Knie gehoben (Hüfte 70°, Knie 90°); Arme 90° gebeugt.',
    {'C': 'Gegenbewegung: rechtes Knie 45°, Becken 87 cm.',
     'T': 'Absprung über rechts, die Arme schwingen gegengleich.',
     'A12': 'Anfersen: rechtes Knie 140°, Hüfte gestreckt, Ferse am Gesäß (Sprunggelenk 96 cm hoch), Becken 111 cm; '
            'linkes Bein bleibt gehoben.',
     'A14': 'Rechtes Bein wieder leicht gebeugt unter den Körper.',
     'L': 'Landung rechts, Knie federn auf 35°.'},
    'Linkes Bein gehoben, Rumpf.',
    'Keine Landung auf beiden Beinen.'),
   bt_seq(_LK_KEYS),
   {'cam': [-3.4, 0.0, 1.00], 'target': [0.0, 0.0, 0.95], 'lens': 35},
   soll={'S': {'knieR': (15, 2), 'huefteL': (70, 4), 'knieL': (90, 2)}, 'C': {'knieR': (45, 2)},
         'A12': {'knieR': (140, 2), 'huefteR': (0, 4)}, 'L': {'knieR': (35, 2)}})


# ---------- #2242 Einbeinige Sprungfolge ----------
# Drei Hütchen (20 cm) im Abstand von 70 cm. Stand auf dem rechten Bein (Sprunggelenk 35 cm vor dem ersten Hütchen),
# Knie 20°, linkes Knie gehoben (Hüfte 60°, Knie 90°), Arme 90° gebeugt. Je Hüpfer 0,8 s: Gegenbewegung Knie 45°,
# Absprung, über das Hütchen (Fuß 30 cm hoch), Landung rechts 35 cm dahinter mit Knie 45°. Nach dem dritten Hüpfer
# linken Fuß absetzen, umdrehen, auf dem linken Bein zurück; am Start wieder umdrehen (Schleife). Die Ansicht geht mit.
LH = {'D': 0.70, 'n': 3, 'cone': True, 'h': 0.20, 'name': 'LH'}
LH_X = 0.03
LH_PER = 19


def lh_free(side):
    return ('t', 60.0, 105.0, -10.0)            # Fuß hängt hinter dem Knie, über den Hütchen


def lh_stand(side, fy, hy, knee, lean, arms, heel=0.0):
    o = 'L' if side == 'R' else 'R'
    legs = {side: ('g', fy, heel, 0.0, 0.0, LH_X), o: lh_free(o)}
    return knee_at(lambda z: gs_pose(fy + hy, z, lean, legs, arms, head=0.0), knee, side, 0.50, 1.10)


def lh_arms(side, a, b):
    """Arme 90° gebeugt: Arm gegenüber dem Standbein a, anderer b."""
    o = 'L' if side == 'R' else 'R'
    return {o: (a, 90.0), side: (b, 90.0)}


def lh_hop(side, y0):
    """Ein Hüpfer auf dem Bein side von Sprunggelenk y0 nach y0 − D (Blick −y): Liste (Bild, Name, Pose)."""
    d = LH['D']
    y1 = y0 - d
    o = 'L' if side == 'R' else 'R'
    C, _ = lh_stand(side, y0, 0.07, 45.0, 18.0, lh_arms(side, -30.0, -40.0))
    T, zt = lh_stand(side, y0, -0.06, 5.0, 8.0, lh_arms(side, 60.0, 50.0), heel=0.15)
    D, zd = lh_stand(side, y1, 0.01, 20.0, 8.0, lh_arms(side, 40.0, 30.0), heel=0.05)
    L, _ = lh_stand(side, y1, 0.07, 45.0, 18.0, lh_arms(side, 20.0, 10.0))
    zf, _ = ballistic(zt, zd, 6)
    ya, yb = y0 - 0.06, y1 + 0.01
    out = [(4, 'C', C), (6, 'T', T)]
    for f, lg in ((7, ('t', 20.0, 60.0, -35.0)), (9, ('t', 50.0, 95.0, -30.0)), (11, ('t', 25.0, 40.0, -25.0))):
        u = (f - 6) / 6.0
        out.append((f, 'F%d' % f, gs_pose(ya + (yb - ya) * u, zf(f - 6), 10.0, {side: lg, o: lh_free(o)},
                                          lh_arms(side, 60.0, 50.0), head=0.0)))
    out += [(12, 'D', D), (15, 'L', L)]
    return out


def lh_turn(y, deg):
    """Beidbeinig auf der Stelle um deg gedreht (Blick −y bei 0)."""
    from ablauf_lunge import turned
    legs = {sd: ('g', y, 0.0, 0.0, 0.0, 0.10) for sd in 'LR'}
    p, _ = knee_at(lambda z: gs_pose(y + 0.02, z, 4.0, legs, {sd: (10.0, 70.0) for sd in 'LR'}, head=0.0), 15.0,
                   'R', 0.60, 1.10)
    return turned(p, deg) if deg else p


def lh_flip(p, yc):
    """Szene um die Senkrechte durch (0, yc) um 180° drehen."""
    from ablauf_gang import _hip_y
    from ablauf_lib import joint
    from ablauf_lunge import turned
    cx = (joint(p, 'thighL')[0] + joint(p, 'thighR')[0]) / 2
    cy = _hip_y(p)
    return shift(turned(p, 180.0), (-2 * cx, 2 * yc - 2 * cy, 0.0))


def lh_follow(p):
    from ablauf_gang import _hip_y
    hy = _hip_y(p)
    q = dict(p, dy=p['dy'] - hy)
    for i in range(LH['n']):
        y = -0.35 - i * LH['D'] - hy
        q.update({'LH%dx' % i: 0.0, 'LH%dy' % i: y, 'LH%dz' % i: 0.0 if -2.4 < y < 2.2 else -0.80})
    return q


def lh_poses():
    d, n = LH['D'], LH['n']
    end = -n * d
    run = []                                       # (Bild, Name, Pose) einer Richtung, Blick −y ab y 0

    def leg_run(side, tag):
        S, _ = lh_stand(side, 0.0, 0.02, 20.0, 5.0, lh_arms(side, 10.0, 0.0))
        out = [(0, 'S' + tag, S)]
        for k in range(n):
            out += [(LH_PER * k + f, '%s%s%d' % (nm, tag, k), p) for f, nm, p in lh_hop(side, -d * k)]
            S2, _ = lh_stand(side, -d * (k + 1), 0.02, 20.0, 5.0, lh_arms(side, 10.0, 0.0))
            if k + 1 < n:
                out.append((LH_PER * (k + 1), 'S%s%d' % (tag, k + 1), S2))
        out.append((LH_PER * n, 'E' + tag, S2))
        return out
    fwd = leg_run('R', 'r')
    back = [(f, nm, lh_flip(p, end / 2)) for f, nm, p in leg_run('L', 'l')]
    t0 = LH_PER * n
    keys = fwd + [(t0 + 3, 'Ua', lh_turn(end - 0.08, 0.0)), (t0 + 7, 'Ub', lh_turn(end - 0.08, 90.0)),
                  (t0 + 11, 'Uc', lh_turn(end - 0.08, 180.0))]
    t1 = t0 + 14
    keys += [(t1 + f, nm, p) for f, nm, p in back]
    t2 = t1 + t0
    keys += [(t2 + 3, 'Va', lh_turn(0.08, 180.0)), (t2 + 7, 'Vb', lh_turn(0.08, 270.0)),
             (t2 + 11, 'Vc', lh_turn(0.08, 360.0))]
    total = t2 + 14
    keys = [(nm, (keys[i + 1][0] if i + 1 < len(keys) else total) - f, lh_follow(p)) for i, (f, nm, p) in enumerate(keys)]
    return {nm: p for nm, _, p in keys}, [(nm, f) for nm, f, _ in keys], total


_LH, _LH_KEYS, _LH_T = lh_poses()
mv('ex-single-leg-hop-progression', _LH,
   ('Drei Hütchen (20 cm) im Abstand von 70 cm. Stand auf dem rechten Bein, Sprunggelenk 35 cm vor dem ersten Hütchen, '
    'Knie 20°, Becken 92 cm; linkes Knie gehoben (Hüfte 60°); Arme 90° gebeugt.',
    {'Cr0': 'Gegenbewegung: rechtes Knie 45°, Arme zurück.',
     'Tr0': 'Absprung über rechts, Arme schwingen vor.',
     'F9r0': 'Über dem Hütchen: Becken 109 cm, rechter Fuß 35 cm hoch.',
     'Lr0': 'Landung rechts 35 cm hinter dem Hütchen, Knie 45°, Fuß in Laufrichtung; sofort der nächste Hüpfer.',
     'Ub': 'Nach dem dritten Hüpfer linken Fuß absetzen und umdrehen.',
     'Sl': 'Auf dem linken Bein zurück (rechtes Knie gehoben); am Start wieder umdrehen.'},
    'Linkes Bein gehoben; die Ansicht geht mit.',
    'Linker Fuß tippt nicht.'),
   bt_seq(_LH_KEYS),
   {'cam': [-3.6, 0.0, 0.90], 'target': [0.0, 0.0, 0.70], 'lens': 32},
   props=hop_props(LH),
   soll={'Sr': {'knieR': (20, 2), 'huefteL': (60, 6)}, 'Cr0': {'knieR': (45, 2)}, 'Lr0': {'knieR': (45, 2)}})


# ---------- #2243 Einbeiniger seitlicher Sprung ----------
# Hütchen 20 cm (Mitte x 0, unter dem Mittelfuß). Stand auf dem rechten Bein, Sprunggelenk 25 cm links des Hütchens,
# Knie 20°; linker Fuß hinter dem rechten Knöchel angehoben. Gegenbewegung Knie 40°, seitlicher Hüpfer über das Hütchen
# (Fuß 25 cm hoch), Landung 25 cm rechts davon, sofort zurück.
LL_X = 0.03                     # Sprunggelenk unter dem Becken (rechts der Mitte)
LL_A = 0.25
LL_FREE = ('t', -5.0, 75.0, -30.0)
LL_CONE = {'n': 1, 'cone': True, 'h': 0.20, 'name': 'LL'}


def ll_stand(ax, knee, lean, heel=0.0, arms=(15.0, 60.0)):
    legs = {'R': ('g', 0.0, heel, 0.0, 0.0, LL_X), 'L': LL_FREE}
    p, z = knee_at(lambda z: gs_pose(0.02, z, lean, legs, {sd: arms for sd in 'LR'}, head=0.0), knee, 'R', 0.50,
                   1.10)
    return shift(p, (ax + LL_X, 0.0, 0.0)), z


def ll_hop(a0, a1, tag):
    C, _ = ll_stand(a0, 40.0, 12.0, arms=(-10.0, 60.0))
    T, zt = ll_stand(a0 + 0.3 * (a1 - a0) / abs(a1 - a0) * 0.1, 5.0, 4.0, heel=0.15, arms=(35.0, 60.0))
    D, zd = ll_stand(a1, 20.0, 6.0, heel=0.05, arms=(25.0, 60.0))
    L, _ = ll_stand(a1, 40.0, 12.0, arms=(10.0, 60.0))
    zf, _ = ballistic(zt, zd, 5)
    out = [(3, 'C' + tag, C), (5, 'T' + tag, T)]
    for f, lg in ((6, ('t', 25.0, 55.0, -15.0)), (7, ('t', 35.0, 75.0, -5.0)), (8, ('t', 35.0, 85.0, 0.0)),
                  (9, ('t', 25.0, 55.0, -15.0))):
        u = (f - 5) / 5.0
        x = a0 + (a1 - a0) * (0.5 - 0.5 * math.cos(math.pi * u))
        p = gs_pose(0.02, zf(f - 5), 5.0, {'R': lg, 'L': LL_FREE}, {sd: (30.0, 60.0) for sd in 'LR'}, head=0.0)
        out.append((f, 'F%s%d' % (tag, f), shift(p, (x + LL_X, 0.0, 0.0))))
    out += [(10, 'D' + tag, D), (12, 'L' + tag, L)]
    return out


def ll_poses():
    S, zs = ll_stand(LL_A, 20.0, 5.0)
    keys = [(0, 'S', S)] + ll_hop(LL_A, -LL_A, 'r') + [(f + 9, n, p) for f, n, p in ll_hop(-LL_A, LL_A, 'l')[1:]]
    pt = {'LL0x': 0.0, 'LL0y': -0.05, 'LL0z': 0.0}
    keys = [(n, (keys[i + 1][0] if i + 1 < len(keys) else 24) - f, dict(p, **pt)) for i, (f, n, p) in enumerate(keys)]
    return {n: p for n, _, p in keys}, [(n, f) for n, f, _ in keys], zs


_LL, _LL_KEYS, _ = ll_poses()
mv('ex-single-leg-lateral-hop', _LL,
   ('Hütchen 20 cm; Stand auf dem rechten Bein, Sprunggelenk 25 cm links des Hütchens, Knie 20°, Becken 92 cm; linker '
    'Fuß hinter dem rechten Knöchel angehoben.',
    {'Cr': 'Gegenbewegung: Knie 40°.',
     'Tr': 'Absprung seitlich nach rechts.',
     'Fr7': 'Über dem Hütchen: Fuß gut 25 cm hoch.',
     'Dr': 'Landung auf demselben Bein 25 cm rechts des Hütchens, Knie federn auf 40°.',
     'Tl': 'Sofort zurück nach links.'},
    'Freies Bein, Rumpf.',
    'Knie knickt nicht nach innen.'),
   bt_seq(_LL_KEYS),
   {'cam': [0.0, -3.6, 0.90], 'target': [0.0, 0.0, 0.70], 'lens': 32},
   props=hop_props(LL_CONE),
   soll={'S': {'knieR': (20, 2)}, 'Cr': {'knieR': (40, 2)}, 'Lr': {'knieR': (40, 2)}})


# ---------- #2244 Einbeiniger Abdruck ----------
# Kasten 40 cm, Vorderkante 15 cm vor den linken Zehen (linkes Sprunggelenk bei y 0); rechter Fuß flach auf der Box,
# Ferse 5 cm hinter der Kante (Sprunggelenk 10 cm), linker Fuß am Boden; Arme 90° gebeugt. Abdruck über rechts mit
# Armschwung, linkes Knie zieht hoch, Becken steigt; Landung rechts auf der Box, links am Boden, abfangen.
PO_H = 0.40
PO_EDGE = -(0.17 + 0.15)
PO_RY = PO_EDGE - 0.10           # rechtes Sprunggelenk auf der Box
PO_X = 0.09


def po_pose(hy, hz, lean, left, arms, heel_r=0.0, up_r=PO_H, ry=PO_RY):
    """left: ('g', y, Ferse, Höhe …) am Boden oder ('t', …) gehoben."""
    legs = {'R': ('g', ry, heel_r, up_r, 0.0, PO_X), 'L': left}
    return gs_pose(hy, hz, lean, legs, {sd: (arms[0] if sd == 'L' else arms[1], 90.0) for sd in 'LR'}, head=0.0)


def po_stand(knee, lean, arms, hy=None):
    hy = (PO_RY / 2 + 0.03) if hy is None else hy
    return knee_at(lambda z: po_pose(hy, z, lean, ('g', 0.0, 0.0, 0.0, 0.0, PO_X), arms), knee, 'R', 0.60, 1.40)


PO_KNEE = 102.0                  # Knie rechts unten: erst ab 100° erreicht der linke Fuß den Boden (Becken 95 cm)
PO_HY = -0.13


def po_poses():
    from ablauf_lib import joint
    hz = lambda p: (joint(p, 'thighL')[2] + joint(p, 'thighR')[2]) / 2
    S, _ = po_stand(PO_KNEE, 15.0, (-20.0, 10.0), PO_HY)
    C, _ = po_stand(PO_KNEE + 8.0, 22.0, (-45.0, -40.0), PO_HY + 0.02)
    free_up = ('t', 70.0, 90.0, -20.0)
    U, _ = knee_at(lambda z: po_pose(PO_RY / 2, z, 12.0, ('t', 5.0, 100.0, -30.0), (60.0, 60.0), heel_r=0.02), 50.0,
                   'R', 0.80, 1.50)                     # linker Fuß löst sich nach hinten oben
    T, _ = knee_at(lambda z: po_pose(PO_RY + 0.02, z, 5.0, ('t', 65.0, 90.0, -20.0), (150.0, 150.0), heel_r=0.06),
                   40.0, 'R', 0.90, 1.60)
    A = po_pose(PO_RY + 0.02, hz(T) + 0.03, 4.0, ('t', 70.0, 90.0, -20.0), (165.0, 165.0), up_r=PO_H + 0.02)
    A['footR'] = T['footR']
    D, _ = knee_at(lambda z: po_pose(PO_RY + 0.03, z, 8.0, ('t', 45.0, 75.0, -20.0), (90.0, 90.0), heel_r=0.03), 35.0,
                   'R', 0.90, 1.50)
    V, _ = knee_at(lambda z: po_pose(PO_RY / 2, z, 12.0, ('t', 5.0, 95.0, -25.0), (40.0, 40.0)), 60.0, 'R', 0.80,
                   1.50)                                # linker Fuß hinter der Kante
    M, _ = knee_at(lambda z: po_pose(-0.08, z, 12.0, ('t', 0.0, 30.0, -10.0), (30.0, 30.0)), 80.0, 'R', 0.80, 1.40)
    keys = [(0, 'S', S), (3, 'C', C), (5, 'U', U), (7, 'T', T), (9, 'A', A), (11, 'D', D), (13, 'V', V), (15, 'M', M),
            (18, 'L', S)]
    keys = [(n, (keys[i + 1][0] if i + 1 < len(keys) else 24) - f, p) for i, (f, n, p) in enumerate(keys)]
    return {n: p for n, _, p in keys}, [(n, f) for n, f, _ in keys], [hz(p) for p in (S, T, A, D)]


_PO, _PO_KEYS, _PO_Z = po_poses()
mv('ex-single-leg-push-off', _PO,
   ('Kasten 40 cm, 15 cm vor den Zehen; rechter Fuß flach auf der Box (Ferse 5 cm hinter der Kante), linker Fuß am '
    'Boden; rechtes Knie 102°, Becken 93 cm; Arme 90° gebeugt.',
    {'C': 'Kurz tiefer, Arme zurück.',
     'U': 'Abdruck über rechts, linker Fuß löst sich nach hinten oben.',
     'T': 'Rechtes Bein streckt, Arme schwingen hoch, linkes Knie zieht hoch.',
     'A': 'Höchster Punkt: Becken 137 cm, rechter Fuß knapp über der Box.',
     'D': 'Landung rechts auf der Box.',
     'L': 'Linker Fuß zurück auf den Boden, rechtes Knie federn auf 102°.'},
    'Rechter Fuß bleibt auf der Box.',
    'Kein Abdruck mit links.'),
   bt_seq(_PO_KEYS),
   {'cam': [-3.4, -0.2, 1.00], 'target': [0.0, -0.2, 0.90], 'lens': 32},
   props=_GR.kasten(0.0, PO_EDGE, hoehe=PO_H),
   soll={'S': {'knieR': (102, 2)}, 'D': {'knieR': (35, 2)}})


# ---------- #2245 Einbeiniger Schrittsprung ----------
# Kasten 40 cm links neben der Figur (rechte Kante x −0,10); linkes Sprunggelenk 10 cm innerhalb der Kante auf der Box,
# rechtes 25 cm rechts der Box am Boden. Absprung über links mit Armschwung, rechtes Knie zieht hoch (Hüfte 90°), Flug,
# Landung in derselben Stellung, links abbremsen.
SZ_H = 0.40
SZ_EDGE = -0.10
SZ_L = 0.0
SZ_R = SZ_EDGE - 0.25
SZ_CX = (SZ_L + SZ_R) / 2
SZ_Y0 = 0.225


def sz_pose(cx, hz, lean, right, arms, heel_l=0.0, up_l=SZ_H, hy=0.0):
    """right: ('g', …) am Boden (x über SZ_R) oder ('t', …)."""
    legs = {'L': ('g', 0.0, heel_l, up_l, 0.0, SZ_L - cx), 'R': right}
    return shift(gs_pose(hy, hz, lean, legs, {sd: (arms, 60.0) for sd in 'LR'}, head=0.0), (cx, 0.0, 0.0))


def sz_stand(knee, lean, arms, heel_l=0.0):
    right = ('g', 0.0, 0.0, 0.0, 0.0, -(SZ_R - SZ_CX))
    return knee_at(lambda z: sz_pose(SZ_CX, z, lean, right, arms, heel_l), knee, 'L', 0.60, 1.40)


SZ_KNEE = 120.0                  # Knie links unten: erst ab 115° erreicht der rechte Fuß den Boden (Becken 90 cm)


def sz_poses():
    from ablauf_lib import joint
    hz = lambda p: (joint(p, 'thighL')[2] + joint(p, 'thighR')[2]) / 2
    S, _ = sz_stand(SZ_KNEE, 12.0, 10.0)
    C, _ = sz_stand(SZ_KNEE + 6.0, 18.0, -40.0)
    lift = lambda k, lean, right, arms, heel: knee_at(lambda z: sz_pose(SZ_CX + 0.03, z, lean, right, arms, heel), k,
                                                      'L', 0.70, 1.60)[0]
    U = lift(70.0, 12.0, ('t', 30.0, 70.0, -20.0), 60.0, 0.02)
    T = lift(55.0, 6.0, ('t', 90.0, 90.0, -20.0), 160.0, 0.04)
    A = sz_pose(SZ_CX + 0.04, hz(T) + 0.02, 4.0, ('t', 90.0, 90.0, -20.0), 170.0, up_l=SZ_H + 0.03)
    A['footL'] = T['footL']
    D = lift(40.0, 8.0, ('t', 60.0, 70.0, -20.0), 90.0, 0.03)
    V = lift(85.0, 12.0, ('t', 20.0, 40.0, -15.0), 40.0, 0.0)
    keys = [(0, 'S', S), (3, 'C', C), (5, 'U', U), (7, 'T', T), (10, 'A', A), (14, 'D', D), (18, 'V', V), (22, 'L', S)]
    keys = [(n, (keys[i + 1][0] if i + 1 < len(keys) else 29) - f, p) for i, (f, n, p) in enumerate(keys)]
    return {n: p for n, _, p in keys}, [(n, f) for n, f, _ in keys], [hz(p) for p in (S, T, A, D)]


_SZ, _SZ_KEYS, _SZ_Z = sz_poses()
mv('ex-single-leg-stride-jump', _SZ,
   ('Kasten 40 cm links neben der Figur; linker Fuß flach auf der Box, 10 cm innerhalb der rechten Kante; rechter Fuß '
    '25 cm rechts der Box am Boden; linkes Knie 120°, Becken 90 cm.',
    {'C': 'Kurz tiefer, Arme zurück.',
     'T': 'Linkes Bein streckt, Arme schwingen hoch, rechtes Knie zieht hoch (Hüfte 90°).',
     'A': 'Höchster Punkt: Becken rund 40 cm über dem Start, linker Fuß knapp über der Box.',
     'D': 'Landung links auf der Box.',
     'L': 'Rechter Fuß zurück an den Boden, links abbremsen bis Knie 120°.'},
    'Stand neben der Box.',
    'Kein seitliches Wandern.'),
   bt_seq(_SZ_KEYS),
   {'cam': [0.0, -3.8, 1.00], 'target': [0.0, 0.0, 0.85], 'lens': 32},
   props=_GR.kasten(SZ_EDGE + 0.38, SZ_Y0, hoehe=SZ_H),
   soll={'S': {'knieL': (120, 2)}, 'T': {'huefteR': (90, 6)}})


# ---------- #2246 Ausfallschritt-Sprung ----------
# Tiefer Ausfallschritt wie #2238 (rechts vorn, hinterer Ballen 108 cm hinter dem vorderen Sprunggelenk); Absprung über
# beide Beine mit Armschwung, im Flug schließen sich die Füße mit gestreckten Beinen unter dem Becken und öffnen sich
# wieder in dieselbe Schrittstellung; Landung in den tiefen Ausfallschritt.
def sx_poses():
    low = sj_with_arms(sj_low('R')[0], sj_arms('R', 45.0, -35.0))
    T, zt = sj_split('R', 5.0, 0.15, 0.22, {sd: (150.0, 20.0) for sd in 'LR'})
    D, zd = sj_split('R', 25.0, 0.10, 0.20, {sd: (110.0, 30.0) for sd in 'LR'}, lean=4.0)
    n = SJ_N
    zf, apex = ballistic(zt, zd, n)
    keys = [(0, 'Q', low), (7, 'T', T)]
    for i, (thf, knf, thb, knb, arm) in enumerate(((15.0, 10.0, -15.0, 25.0, 160.0), (2.0, 3.0, -2.0, 5.0, 170.0),
                                                     (2.0, 3.0, -2.0, 5.0, 170.0), (15.0, 15.0, -15.0, 25.0, 150.0))):
        f = (i + 1) * n / 5.0
        legs = {'R': ('t', thf, knf, -35.0), 'L': ('t', thb, knb, -35.0)}
        keys.append((7 + round(f), 'F%d' % i, gs_pose(0.0, zf(f), 2.0, legs, {sd: (arm, 20.0) for sd in 'LR'},
                                                      head=0.0)))
    keys.append((7 + n, 'D', D))
    keys = [(nm, (keys[i + 1][0] if i + 1 < len(keys) else 29) - f, p) for i, (f, nm, p) in enumerate(keys)]
    return {nm: p for nm, _, p in keys}, [(nm, f) for nm, f, _ in keys], (zt, apex, zd)


_SX, _SX_KEYS, _SX_Z = sx_poses()
mv('ex-split-jump', _SX,
   ('Tiefer Ausfallschritt: rechter Fuß vorn, Schienbein senkrecht, Knie 90°; linker Ballen 108 cm hinter dem rechten '
    'Sprunggelenk, linkes Knie 5 cm über dem Boden; Becken 49 cm, Rumpf aufrecht.',
    {'T': 'Absprung: beide Beine strecken, Arme hoch.',
     'F1': 'In der Luft schließen sich die Füße mit gestreckten Beinen unter dem Becken (Becken 110 cm).',
     'F3': 'Die Füße öffnen sich wieder in dieselbe Schrittstellung (rechts vorn).',
     'D': 'Landung und direkt in den tiefen Ausfallschritt.'},
    'Rumpf.',
    'Kein Beinwechsel.'),
   bt_seq(_SX_KEYS),
   {'cam': [-3.4, 0.0, 0.90], 'target': [0.0, 0.0, 0.80], 'lens': 30},
   soll={'Q': {'knieR': (90, 2)}, 'F1': {'knieR': (3, 3), 'knieL': (5, 3)}})


# ---------- #2247 Wechselsprünge im Ausfallschritt ----------
# Aus dem Stand hüftbreit kleiner Sprung in die Schrittstellung (rechtes Sprunggelenk 35 cm vor, linkes 35 cm hinter der
# Ausgangsstelle, hinten auf dem Ballen), Knie vorn 50°; sofort hoch, Füße 15 cm über dem Boden, Wechsel (links vorn);
# mit einem kleinen Sprung zurück in den Stand (Schleife).
SQ_A = 0.35
SQ_X = 0.09


def sq_split(front, knee, lean=6.0, heel_f=0.0, heel_b=0.15, arms=None):
    rear = 'L' if front == 'R' else 'R'
    legs = {front: ('g', -SQ_A, heel_f, 0.0, 0.0, SQ_X), rear: ('g', SQ_A, heel_b, 0.0, 0.0, SQ_X)}
    return knee_at(lambda z: gs_pose(0.0, z, lean, legs, arms, head=0.0), knee, front, 0.50, 1.10)


def sq_arms(front, a, b):
    o = 'L' if front == 'R' else 'R'
    return {o: (a, 80.0), front: (b, 80.0)}


def sq_poses():
    from ablauf_lib import joint
    hz = lambda p: (joint(p, 'thighL')[2] + joint(p, 'thighR')[2]) / 2
    stand = lambda knee, heel, arms: knee_at(lambda z: gs_pose(0.0, z, 3.0, {sd: ('g', 0.0, heel, 0.0, 0.0, SQ_X)
                                                                             for sd in 'LR'}, arms, head=0.0), knee,
                                             'R', 0.60, 1.10)[0]
    S = stand(5.0, 0.0, {sd: (10.0, 80.0) for sd in 'LR'})
    C = stand(30.0, 0.0, {sd: (-20.0, 80.0) for sd in 'LR'})
    T0 = stand(5.0, 0.12, {sd: (40.0, 80.0) for sd in 'LR'})
    QR, _ = sq_split('R', 50.0, arms=sq_arms('R', 40.0, -30.0))
    QL, _ = sq_split('L', 50.0, arms=sq_arms('L', 40.0, -30.0))
    DR, _ = sq_split('R', 20.0, heel_f=0.04, arms=sq_arms('R', 30.0, -10.0))
    DL, _ = sq_split('L', 20.0, heel_f=0.04, arms=sq_arms('L', 30.0, -10.0))
    TR, _ = sq_split('R', 5.0, heel_f=0.14, heel_b=0.20, arms=sq_arms('R', 70.0, 10.0))
    TL, _ = sq_split('L', 5.0, heel_f=0.14, heel_b=0.20, arms=sq_arms('L', 70.0, 10.0))
    D0 = stand(20.0, 0.05, {sd: (20.0, 80.0) for sd in 'LR'})

    def flight(a, b, za, zb, n, ys, arms, tag):
        """Flug: Sprunggelenke gleiten von ys[Seite][0] nach ys[Seite][1], Füße bis 15 cm über dem Boden."""
        zf, apex = ballistic(za, zb, n)
        out = []
        for i in range(1, n):
            u = i / n
            w = 3 * u * u - 2 * u ** 3
            legs = {sd: ('g', y0 + (y1 - y0) * w, 0.10, 0.15 * math.sin(math.pi * u) ** 0.7, 0.0, SQ_X)
                    for sd, (y0, y1) in ys.items()}
            out.append((i, '%s%d' % (tag, i), gs_pose(0.0, zf(i), 4.0, legs, arms, head=0.0)))
        return out, apex

    keys = [(0, 'S', S), (2, 'C', C), (4, 'T0', T0)]
    f1, a1 = flight(T0, DR, hz(T0), hz(DR), 4, {'R': (0.0, -SQ_A), 'L': (0.0, SQ_A)}, {sd: (40.0, 80.0) for sd in 'LR'}, 'A')
    keys += [(4 + i, n, p) for i, n, p in f1] + [(8, 'DR', DR), (10, 'QR', QR), (12, 'TR', TR)]
    f2, a2 = flight(TR, DL, hz(TR), hz(DL), 8, {'R': (-SQ_A, SQ_A), 'L': (SQ_A, -SQ_A)}, sq_arms('R', 70.0, 10.0), 'W')
    keys += [(12 + i, n, p) for i, n, p in f2] + [(20, 'DL', DL), (23, 'QL', QL), (25, 'TL', TL)]
    f3, a3 = flight(TL, D0, hz(TL), hz(D0), 5, {'L': (-SQ_A, 0.0), 'R': (SQ_A, 0.0)}, {sd: (30.0, 80.0) for sd in 'LR'}, 'B')
    keys += [(25 + i, n, p) for i, n, p in f3] + [(30, 'D0', D0)]
    keys = [(n, (keys[i + 1][0] if i + 1 < len(keys) else 34) - f, p) for i, (f, n, p) in enumerate(keys)]
    return {n: p for n, _, p in keys}, [(n, f) for n, f, _ in keys], (hz(QR), a2, a1, a3)


_SQ, _SQ_KEYS, _SQ_Z = sq_poses()
mv('ex-split-squats', _SQ,
   ('Stand hüftbreit, Becken 94 cm.',
    {'T0': 'Kleiner Sprung in die Schrittstellung.',
     'QR': 'Rechter Fuß 35 cm vor, linker 35 cm hinter der Ausgangsstelle (auf dem Ballen); Knie vorn 50°, Becken 77 cm.',
     'TR': 'Aus der Abwärtsbewegung sofort hoch.',
     'W4': 'Wechsel in der Luft: Becken 104 cm, Füße gut 15 cm über dem Boden.',
     'QL': 'Links vorn, rechts hinten; Knie vorn 50°.',
     'D0': 'Mit einem kleinen Sprung zurück in den Stand.'},
    'Rumpf.',
    'Kein tiefer Ausfallschritt bis zum Boden.'),
   bt_seq(_SQ_KEYS),
   {'cam': [-3.4, 0.0, 0.90], 'target': [0.0, 0.0, 0.80], 'lens': 32},
   soll={'QR': {'knieR': (50, 2)}, 'QL': {'knieL': (50, 2)}})


# ---------- #2248 Standweitsprung ----------
# Stand schulterbreit, Zehen an der Linie (Sprunggelenke 17 cm dahinter), Knie 30°, Arme vor dem Körper. Ausholen: Arme
# gestreckt 50° nach hinten, Knie 90°, Hüfte 100°, Rumpf 50° vor; Absprung mit Armschwung, Körper gestreckt 40° nach
# vorn; Flug (Becken bis 120 cm), Knie ziehen vor, Beine strecken nach vorn; Fersen setzen 210 cm vor der Linie auf, Knie
# federn bis 100°, aufrichten. Danach derselbe Sprung zurück (Schleife), Matte über die ganze Bahn.
LJ_X = 0.15
LJ_Y0 = 0.17
LJ_Y1 = -2.10 - 0.05                 # Sprunggelenke bei der Landung (Ferse 5 cm dahinter)
LJ_N = 11                            # Flug 11 Bilder: Becken bis 120 cm
LJ_C = 0.0619                        # lj_solve(): Becken hinter den Sprunggelenken für Hüfte 100°


def lj_land(hy, fy, knee, lean, arms, toes):
    legs = {sd: ('g', fy, 0.0, 0.0, toes, LJ_X) for sd in 'LR'}
    return knee_at(lambda z: gs_pose(hy, z, lean, legs, {sd: arms for sd in 'LR'}, head=-lean * 0.3), knee, 'R',
                   0.40, 1.10)


def lj_solve():
    import messung
    f = lambda h: messung.winkel(bj_stand(LJ_Y0 + h, LJ_Y0, 90.0, 50.0, (-50.0, 5.0), x=LJ_X)[0], ROOT0)[0][
        'huefteR'] - 100.0
    return _bisect(f, 0.0, 0.40)


def lj_rep():
    """Ein Sprung von LJ_Y0 nach LJ_Y1 (Blick −y): Liste (Bild, Name, Pose), Höhen."""
    from ablauf_lib import joint
    hz = lambda p: (joint(p, 'thighL')[2] + joint(p, 'thighR')[2]) / 2
    hyp = lambda p: (joint(p, 'thighL')[1] + joint(p, 'thighR')[1]) / 2
    S, _ = bj_stand(LJ_Y0 + 0.02, LJ_Y0, 30.0, 12.0, (40.0, 10.0), x=LJ_X)
    C, _ = bj_stand(LJ_Y0 + LJ_C, LJ_Y0, 90.0, 50.0, (-100.0, 5.0), x=LJ_X)     # Arme 50° hinter dem Rumpf
    U, _ = bj_stand(LJ_Y0 - 0.10, LJ_Y0, 50.0, 45.0, (20.0, 5.0), heel=0.06, x=LJ_X)
    T, _ = bj_stand(LJ_Y0 - 0.35, LJ_Y0, 5.0, 40.0, (150.0, 5.0), heel=0.17, x=LJ_X, lo=0.55, hi=1.30)
    D, _ = lj_land(LJ_Y1 + 0.38, LJ_Y1, 25.0, 30.0, (80.0, 5.0), 25.0)
    L, _ = bj_stand(LJ_Y1 + 0.10, LJ_Y1, 100.0, 45.0, (90.0, 5.0), x=LJ_X)
    E_, _ = bj_stand(LJ_Y1 + 0.02, LJ_Y1, 30.0, 12.0, (40.0, 10.0), x=LJ_X)
    zt, zd = hz(T), hz(D)
    yt, yd = hyp(T), hyp(D)
    zf, apex = ballistic(zt, zd, LJ_N)
    keys = [(0, 'S', S), (10, 'C', C), (16, 'U', U), (19, 'T', T)]
    for i, (th, kn, lean, arm) in ((2, (20.0, 40.0, 35.0, 140.0)), (4, (45.0, 80.0, 30.0, 110.0)),
                                   (6, (60.0, 90.0, 28.0, 95.0)), (8, (60.0, 55.0, 28.0, 85.0)),
                                   (10, (50.0, 30.0, 30.0, 80.0))):
        p = gs_pose(0.0, 0.0, lean, {sd: ('t', th, kn, 15.0) for sd in 'LR'}, {sd: (arm, 5.0) for sd in 'LR'},
                    head=-lean * 0.3)
        p = shift(p, (0.0, yt + (yd - yt) * i / LJ_N - hyp(p), zf(i) - hz(p)))
        keys.append((19 + i, 'F%d' % i, p))
    keys += [(19 + LJ_N, 'D', D), (38, 'L', L), (44, 'E', E_)]
    return keys, (hz(S), hz(C), zt, apex, zd, hz(L))


def lj_poses():
    k1, z = lj_rep()
    yc = (LJ_Y0 + LJ_Y1) / 2
    keys = k1 + [(f + 48, n + 'b', lh_flip(p, yc)) for f, n, p in k1]
    keys = [(n, (keys[i + 1][0] if i + 1 < len(keys) else 96) - f, shift(p, (0.0, -yc, 0.0)))
            for i, (f, n, p) in enumerate(keys)]
    return {n: p for n, _, p in keys}, [(n, f) for n, f, _ in keys], z


_LJ, _LJ_KEYS, _LJ_Z = lj_poses()
mv('ex-standing-long-jump', _LJ,
   ('Matte über die ganze Bahn, Linie am Absprung; Stand schulterbreit, Zehen an der Linie, Knie 30°, Becken 91 cm, '
    'Arme vor dem Körper.',
    {'C': 'Ausholen: Arme gestreckt 50° hinter dem Rumpf (Hände hinten oben), Knie 90°, Hüfte 100°, Rumpf 50° vor, '
          'Becken 68 cm.',
     'T': 'Absprung: Arme schwingen kräftig nach vorn oben, Körper gestreckt 40° nach vorn.',
     'F6': 'Flug: Becken bis 120 cm, Knie ziehen vor.',
     'F10': 'Beine strecken sich nach vorn, Arme vorn.',
     'D': 'Fersen setzen 210 cm vor der Linie auf.',
     'L': 'Knie federn tief (100°), Arme vorn, kein Zurückfallen; aufrichten, dann derselbe Sprung zurück.'},
    'Füße parallel.',
    'Kein Zurückfallen auf das Gesäß.'),
   bt_seq(_LJ_KEYS),
   {'cam': [-5.2, 0.0, 1.00], 'target': [0.0, 0.0, 0.80], 'lens': 30},
   props=[_GR.quader(-0.60, 0.60, -1.75, 1.75, -0.01, 0.002, '#3C4250'),
          _GR.quader(-0.60, 0.60, -(LJ_Y0 + LJ_Y1) / 2 - 0.025, -(LJ_Y0 + LJ_Y1) / 2 + 0.025, -0.01, 0.004,
                     '#E8E8E8')],
   soll={'S': {'knieR': (30, 2)}, 'C': {'knieR': (90, 2), 'huefteR': (100, 2), 'rumpf': (50, 2)},
         'L': {'knieR': (100, 2)}})


# ---------- #2249 Beidarmiger Überkopfwurf im Stehen ----------
# Stand schulterbreit, Medizinball 4 kg (Ø 25 cm) vor dem Bauch. Ausholen: Ball über und tief hinter den Kopf
# (Ellbogen 110°), Knie 25°, Rumpf 15° zurück; Wurf aus der Hüfte: Rumpf 30° vor, Arme strecken, der Ball verlässt die
# Hände vor dem Kopf auf 192 cm und fliegt nach vorn aus dem Bild; Arme schwingen bis auf Brusthöhe aus.
OT_V = (7.0, 1.5)                    # Ball nach dem Abwurf: m/s nach vorn, nach oben


def ot_stand(knee, lean, heel=0.0):
    return knee_at(lambda z: sl_body(0.0, z, lean, heel), knee, 'R', 0.70, 1.00)[0]


def ot_back(dz):
    """Ball hinter dem Kopf: Mitte 22 cm hinter den Schultergelenken, dz über ihnen."""
    from ablauf_lib import joint
    p = ot_stand(25.0, -15.0)
    sh = joint(p, 'upperarmR')
    return sl_hold(p, [0.0, sh[1] + 0.22, sh[2] + dz], pole=(0.3, -0.6, 1.0))


def ot_solve():
    import messung
    dz = _bisect(lambda d: messung.winkel(ot_back(d), ROOT0)[0]['ellbogenR'] - 110.0, 0.05, 0.40)
    a = _bisect(lambda a_: ct_up(ot_stand(10.0, 30.0), a_)['BALLz'] - 2.00, 30.0, 89.0)
    return dz, a


OT_DZ = 0.2721                       # ot_solve(): Ellbogen 110°
OT_ARM = 70.0                        # Arme 70° über der Waagerechten: Ball 192 cm vor dem Kopf (mit Rumpf 30° vor
                                     # reicht er höchstens 196 cm; die Doku nannte 200 cm)


def ot_poses():
    from ablauf_lib import joint
    S0 = ot_stand(5.0, 2.0)
    S = sl_hold(S0, [0.0, joint(S0, 'upperarmR')[1] - 0.24, 1.00], pole=(0.6, 0.3, -1.0))
    U = ct_up(ot_stand(15.0, 0.0), 100.0)                       # Ball über dem Kopf
    A = ot_back(OT_DZ)
    R = ct_up(ot_stand(10.0, 30.0), OT_ARM)
    F = {k: v for k, v in ct_up(ot_stand(15.0, 32.0), 25.0).items() if not k.startswith('BALL')}
    Fo = {k: v for k, v in ct_up(ot_stand(15.0, 25.0), 0.0).items() if not k.startswith('BALL')}
    fig = [(0, 'S', S), (8, 'U', U), (14, 'A', A), (22, 'R', R), (26, 'F', F), (34, 'Fo', Fo)]
    r0 = (R['BALLx'], R['BALLy'], R['BALLz'])

    def ball(f):
        import messung
        if f <= 22:                              # Ball zwischen den Händen der überblendeten Pose
            if f in (0, 8, 14, 22):
                return None
            i = max(j for j, (g, _, _) in enumerate(fig) if g <= f)
            p = lerp_pose(fig[i][2], fig[i + 1][2], (f - fig[i][0]) / (fig[i + 1][0] - fig[i][0]))
            pt = messung.winkel(p, ROOT0)[1]
            return (0.0, -(pt['griffL'][1] + pt['griffR'][1]) / 200.0, (pt['griffL'][2] + pt['griffR'][2]) / 200.0)
        t = (f - 22) / FPS
        y = r0[1] - OT_V[0] * t
        return (0.0, y, max(r0[2] + OT_V[1] * t - G * t * t / 2, 0.125)) if y > -4.2 else (0.0, -4.2, -1.0)
    return ball_frames(fig, ball, 48)


_OT, _OT_KEYS = ot_poses()
mv('ex-standing-two-arm-overhead-throw', _OT,
   ('Stand schulterbreit, Knie 5°; Medizinball 4 kg (Ø 25 cm) vor dem Bauch.',
    {'U': 'Arme heben den Ball über den Kopf.',
     'A': 'Ausholen: Ball tief hinter dem Kopf (Ellbogen 110°), Knie 25°, Rumpf 15° zurück.',
     'R': 'Wurf aus der Hüfte: Rumpf schnellt auf 30° vor, Arme strecken; der Ball verlässt die Hände vor dem Kopf '
          'auf 192 cm.',
     'Fo': 'Arme schwingen bis auf Brusthöhe aus.'},
    'Füße bis zum Abwurf.',
    'Kein reiner Armwurf.'),
   bt_seq(_OT_KEYS),
   {'cam': [-4.6, -1.0, 1.30], 'target': [0.0, -1.0, 1.10], 'lens': 30},
   props=[{'t': 'ball', 'r': 0.125, 'pt': 'BALL', 'color': '#3B4A6B'}],
   soll={'A': {'ellbogenR': (110, 2), 'knieR': (25, 2), 'rumpf': (-15, 2)}, 'R': {'rumpf': (30, 2)}})


# ---------- #2250 Sternsprung ----------
# Wie der Raketensprung (#2237): halbe Hocke Knie 90°, Absprung; im Flug Beine gestreckt je 35° abgespreizt
# (Sprunggelenke 115 cm auseinander; die Doku nannte 100 cm, das wären je 28°), Arme 135° abgespreizt (X-Form), Becken
# 20 cm über dem Stand; Landung schulterbreit, Knie 60°.
SR_N = 7                           # Flug 7 Bilder: Becken 20 cm über dem Stand


def sr_arms(p, deg, elbow=5.0):
    """Arme gestreckt seitlich deg Grad abgespreizt (0 hängend, 180 senkrecht)."""
    from ablauf_lib import dir_to
    p = dict(p)
    for sd, sx in (('L', 1), ('R', -1)):
        a, b = math.radians(deg), math.radians(deg - elbow)
        p['upperarm' + sd] = dir_to('upperarm' + sd, [sx * math.sin(a), 0.0, -math.cos(a)])
        p['forearm' + sd] = dir_to('forearm' + sd, [sx * math.sin(b), 0.0, -math.cos(b)])
        p['hand' + sd] = dir_to('hand' + sd, [sx * math.sin(b), 0.0, -math.cos(b)])
    return p


def sr_air(hz, spread, arm):
    """Flugpose: Beine gestreckt je spread Grad abgespreizt, Fußspitzen gestreckt; Becken auf hz."""
    from ablauf_lib import dir_to, joint
    p = gs_pose(0.0, hz, 0.0, {sd: ('t', 0.0, 2.0, -60.0) for sd in 'LR'}, head=0.0)
    for sd, sx in (('L', 1), ('R', -1)):
        a = math.radians(spread)
        d = [sx * math.sin(a), 0.0, -math.cos(a)]
        p['thigh' + sd] = dir_to('thigh' + sd, d)
        p['shin' + sd] = dir_to('shin' + sd, d)
        p['foot' + sd] = dir_to('foot' + sd, [sx * 0.3 * math.sin(a), -0.45, -0.85])
    p = shift(p, (0.0, 0.0, hz - (joint(p, 'thighL')[2] + joint(p, 'thighR')[2]) / 2))
    return sr_arms(p, arm)


def sr_poses():
    from ablauf_lib import joint
    hz = lambda p: (joint(p, 'thighL')[2] + joint(p, 'thighR')[2]) / 2
    S, zs = rj_stand(0.02, 3.0, 2.0, 0.0)
    S = sr_arms(S, 8.0)
    Q, zq = rj_stand(0.10, 90.0, 30.0, -20.0)
    T, zt = rj_stand(-0.01, 3.0, 4.0, 150.0, heel=0.16)
    D, zd = rj_stand(0.01, 20.0, 8.0, 0.0, heel=0.06)
    D = sr_arms(D, 40.0)
    L, zl = rj_stand(0.05, 60.0, 18.0, 0.0)
    L = sr_arms(L, 15.0)
    zf, apex = ballistic(hz(T), hz(D), SR_N)
    keys = [(0, 'S', S), (4, 'S1', S), (12, 'Q', Q), (15, 'T', T)]
    for i, (sp, arm) in ((1, (12.0, 120.0)), (2, (25.0, 135.0)), (3, (35.0, 135.0)), (4, (35.0, 135.0)),
                         (5, (25.0, 120.0)), (6, (10.0, 70.0))):
        keys.append((15 + i, 'F%d' % i, sr_air(zf(i), sp, arm)))
    keys += [(15 + SR_N, 'D', D), (32, 'L', L)]
    keys = [(n, (keys[i + 1][0] if i + 1 < len(keys) else 38) - f, p) for i, (f, n, p) in enumerate(keys)]
    return {n: p for n, _, p in keys}, [(n, f) for n, f, _ in keys], (hz(S), hz(Q), apex, hz(L))


_SR, _SR_KEYS, _SR_Z = sr_poses()
mv('ex-star-jump', _SR,
   ('Stand schulterbreit, Arme seitlich am Körper; Becken 93 cm.',
    {'Q': 'Halbe Hocke: Knie 90°, Becken 67 cm, Arme leicht zurück.',
     'T': 'Explosive Streckung, Arme schwingen seitlich nach oben.',
     'F3': 'Stern in der Luft: Beine gestreckt je 35° abgespreizt (Sprunggelenke 112 cm auseinander), Arme 135° '
           'abgespreizt (Hände 204 cm), Becken 112 cm, Füße bis 27 cm über dem Boden.',
     'D': 'Beine und Arme schließen, Landung schulterbreit auf den Ballen.',
     'L': 'Knie federn auf 60°, dann aufrichten.'},
    'Beine und Arme in X-Form.',
    'Knie gebeugt im Flug; Arme nur bis Schulterhöhe.'),
   bt_seq(_SR_KEYS),
   {'cam': [0.0, -4.2, 1.20], 'target': [0.0, 0.0, 1.05], 'lens': 30},
   soll={'Q': {'knieR': (90, 2)}, 'L': {'knieR': (60, 2)}, 'F3': {'knieR': (0, 3), 'abduktionR': (35, 2)}})


# ---------- #2251 Schrittsprung über Kreuz ----------
# Kasten 40 cm hoch, 40 cm breit (x 0 … 0,40). Start rechts neben der Box: linkes Sprunggelenk 8 cm innerhalb der
# rechten Kante auf der Box, rechtes 40 cm rechts davon am Boden (Knie links 120°, wie #2245). Absprung über links mit
# Armschwung, rechtes Knie zieht hoch, Flug 64 cm nach links über die Box (Becken 38 cm über dem Stand), Landung
# gespiegelt: rechter Fuß 8 cm innerhalb der linken Kante auf der Box, linker Fuß am Boden. Zweite Wiederholung
# spiegelbildlich zurück, damit die Schleife schließt.
CR_H = 0.40
CR_W = 0.40
CR_IN = 0.08                      # Sprunggelenk innerhalb der Kante
CR_GAP = 0.40                     # Abstand der Sprunggelenke
CR_KNEE = 120.0
CR_N = 8                          # Flugbilder
CR_Y0 = 0.225


def cr_out(sd, wx, cx):
    return (wx - cx) if sd == 'L' else (cx - wx)


def cr_pose(cx, hz, lean, feet, arms, hy=0.0):
    """feet = {Seite: ('g', Welt-x, Abstand zum Boden, Ferse) | ('t', Oberschenkel, Knie, Fuß)}; arms Beugung."""
    legs = {}
    for sd, f in feet.items():
        legs[sd] = ('g', 0.0, f[3], f[2], 0.0, cr_out(sd, f[1], cx)) if f[0] == 'g' else f
    p = gs_pose(hy, hz, lean, legs, {sd: (arms, 40.0) for sd in 'LR'}, head=0.0)
    return shift(p, (cx, 0.0, 0.0))


def cr_rep(go):
    """go = +1: von rechts nach links (Standfuß links auf der Box); −1 gespiegelt zurück."""
    from ablauf_lib import joint
    X = (lambda x: x) if go > 0 else (lambda x: CR_W - x)
    B, F = ('L', 'R') if go > 0 else ('R', 'L')
    xb0, xf0 = X(CR_IN), X(CR_IN - CR_GAP)                      # Start: B auf der Box, F am Boden
    xf1, xb1 = X(CR_W - CR_IN), X(CR_W - CR_IN + CR_GAP)        # Ende: F auf der Box, B am Boden
    c0, c1 = (xb0 + xf0) / 2, (xf1 + xb1) / 2
    hz = lambda p: (joint(p, 'thighL')[2] + joint(p, 'thighR')[2]) / 2

    def stand(cx, box_sd, xbox, xfloor, knee, lean, arms, heel=0.0):
        fl = 'L' if box_sd == 'R' else 'R'
        feet = {box_sd: ('g', xbox, CR_H, heel), fl: ('g', xfloor, 0.0, 0.0)}
        return knee_at(lambda z: cr_pose(cx, z, lean, feet, arms), knee, box_sd, 0.60, 1.40)[0]

    def drive(cx, knee, lean, arms, heel, th):
        feet = {B: ('g', xb0, CR_H, heel), F: ('t', th, 90.0, -20.0)}
        return knee_at(lambda z: cr_pose(cx, z, lean, feet, arms), knee, B, 0.70, 1.60)[0]

    S = stand(c0, B, xb0, xf0, CR_KNEE, 12.0, 10.0)
    C = stand(c0, B, xb0, xf0, CR_KNEE + 6.0, 18.0, -40.0)
    U = drive(c0 + go * 0.05, 70.0, 12.0, 60.0, 0.02, 40.0)
    T = drive(xb0 - go * 0.01, 60.0, 6.0, 160.0, 0.10, 90.0)
    D = stand(c1 - go * 0.02, F, xf1, xb1, 108.0, 8.0, 60.0, 0.0)
    L = stand(c1, F, xf1, xb1, CR_KNEE, 12.0, 10.0)
    zf, apex = ballistic(hz(T), hz(D), CR_N)
    cxT, cxD = xb0 - go * 0.01, c1 - go * 0.02
    fly = []
    for i in range(1, CR_N):
        s = i / CR_N
        cx = cxT + (cxD - cxT) * s
        xF = X(-0.12 + (CR_W - CR_IN + 0.12) * s)              # Schwungfuß zur Box
        uF = CR_H + 0.14 * math.cos(math.pi * s / 2) + 0.06 * math.sin(math.pi * s)
        xB = X(CR_IN + (CR_W - CR_IN + CR_GAP - CR_IN) * s)
        uB = CR_H + 0.03 + 0.10 * math.sin(math.pi * s / 0.62) if s < 0.62 else \
            (CR_H + 0.03) * 0.5 * (1 + math.cos(math.pi * (s - 0.62) / 0.38))
        feet = {F: ('g', xF, uF, 0.04), B: ('g', xB, uB, 0.06)}
        arm = 160.0 - 110.0 * s
        fly.append(('F%d' % i, cr_pose(cx, zf(i), 6.0, feet, arm)))
    return [('S', 3, S), ('C', 3, C), ('U', 2, U), ('T', 1, T)] + [(n, 1, p) for n, p in fly] + \
        [('D', 4, D), ('L', 6, L)], (hz(S), hz(T), apex, hz(D), c1 - c0)


def cr_poses():
    a, za = cr_rep(+1)
    b, _ = cr_rep(-1)
    keys, P = [], {}
    for pre, seq in (('', a), ('b', b)):
        for n, d, p in seq:
            if pre and n == 'S':
                continue                                           # Start der Rückkehr = Landung davor
            P[pre + n] = p
            keys.append((pre + n, d))
    keys[-1] = (keys[-1][0], keys[-1][1] + 3)
    return P, keys, za


_CR, _CR_KEYS, _CR_Z = cr_poses()
mv('ex-stride-jump-crossover', _CR,
   ('Kasten 40 cm hoch, 40 cm breit, links neben der Figur; linker Fuß flach auf der Box, 8 cm innerhalb der rechten '
    'Kante; rechter Fuß 40 cm rechts davon am Boden; linkes Knie 120°, Becken 90 cm.',
    {'C': 'Kurz tiefer, Arme zurück.',
     'T': 'Absprung über links, Arme schwingen hoch, rechtes Knie zieht hoch.',
     'F3': 'Über der Box: Becken rund 40 cm über dem Stand, beide Füße über der Boxfläche.',
     'D': 'Landung: rechter Fuß auf der Box nahe der linken Kante, linker Fuß links neben der Box am Boden.',
     'L': 'Rechts abbremsen bis Knie 120°; Becken 64 cm weiter links.',
     'bT': 'Zurück spiegelbildlich: Absprung über rechts.'},
    'Blick nach vorn.',
    'Fuß verfehlt die Box.'),
   bt_seq(_CR_KEYS),
   {'cam': [0.20, -4.0, 1.00], 'target': [0.20, 0.0, 0.85], 'lens': 30},
   props=_GR.kasten(CR_W / 2, CR_Y0, hoehe=CR_H, breit=CR_W),
   soll={'S': {'knieL': (120, 2)}, 'L': {'knieR': (120, 2)}})


# ---------- #2252 Brustwurf in Rückenlage ----------
# Rückenlage (ablauf_knee_flexion.supine: Kopf +y, Füße −y, Schultergelenke 9,5 cm hoch), Knie 90°, Füße flach.
# Medizinball 3 kg (Ø 25 cm) auf dem Brustbein, Hände unten seitlich, Ellbogen am Boden neben dem Rumpf. Arme strecken
# explosiv senkrecht, Abwurf mit gestreckten Armen, der Ball steigt 1 m (Flug 0,9 s), Fang mit gestreckten Armen,
# Ellbogen geben nach, Ball zurück auf die Brust.
SU_R = 0.125
SU_LOW = 0.04                      # Hände so weit unter der Ballmitte
SU_CHEST = (-0.12, 0.365)          # Ballmitte auf dem Brustbein: 12 cm fußwärts der Schultergelenke, Brust 24 cm hoch
SU_RISE = 1.0
SU_GRIP = 0.14                     # Hände seitlich der Ballmitte (wie ablauf_gang.SL_GRIP − 1,5 cm)


def su_body():
    from ablauf_knee_flexion import supine, shin_to_floor, _bis, _knee
    beta = _bis(lambda b: _knee(shin_to_floor(supine(0, b), 0.088, -8.5)) - 90.0, 20.0, 75.0)
    return shin_to_floor(supine(0, beta), 0.088, -8.5)


def su_hold(p, c, pole):
    """Hände unten seitlich am Ball mit Mitte c."""
    from ablauf_lib import hand_to
    for sd, sx in (('L', 1), ('R', -1)):
        p = hand_to(p, sd, [c[0] + sx * SU_GRIP, c[1], c[2] - SU_LOW], [sx * pole[0], pole[1], pole[2]],
                    hand=[-sx * 0.2, 0.0, 1.0])
    return dict(p, BALLx=c[0], BALLy=c[1], BALLz=c[2])


SU_TOP = 0.743                     # Ballmitte bei gestreckten Armen (Hände 70 cm, Ellbogen 2°)


def su_poses():
    """Alle Posen über su_hold (dieselbe Armlösung), damit die Überblendung nicht umklappt; Ball je Bild."""
    from ablauf_lib import joint
    base = su_body()
    sh = joint(base, 'upperarmR')
    c0 = [0.0, sh[1] + SU_CHEST[0], SU_CHEST[1]]
    c1 = [0.0, sh[1], SU_TOP]

    def at(s, pole_low=True):
        e = 0.5 - 0.5 * math.cos(math.pi * s)
        c = [0.0, c0[1] + (c1[1] - c0[1]) * e, c0[2] + (c1[2] - c0[2]) * e]
        k = min(1.0, s * 2.0)
        pole = (0.3 + 0.3 * k, -0.3, -1.0 + 0.2 * k)
        return su_hold(base, c, pole)
    t_fly = 2.0 * math.sqrt(2.0 * SU_RISE / G)
    n = int(round(t_fly * FPS))
    f_r, f_c = 6, 6 + n
    R = at(1.0)
    fig = [(f, 'C' if f == 0 else ('R' if f == f_r else 'W%d' % f), at(f / f_r)) for f in range(f_r + 1)]
    fig += [(f_c, 'Rc', R)]
    fig += [(f_c + i, 'K%d' % i, at(1.0 - i / 10.0)) for i in range(2, 11, 2)]
    fig += [(f_c + 12, 'C1', at(0.0))]
    keys = {f for f, _, _ in fig}
    r0 = (R['BALLx'], R['BALLy'], R['BALLz'])

    def ball(f):
        if f in keys or not f_r < f < f_c:
            return None
        t = (f - f_r) / FPS
        return (r0[0], r0[1], r0[2] + G * t_fly / 2 * t - G * t * t / 2)
    P, ks = ball_frames(fig, ball, 48, step=1)
    return P, ks, (c0[2], r0[2], r0[2] + SU_RISE, n)


_SU, _SU_KEYS, _SU_Z = su_poses()
mv('ex-supine-chest-throw', _SU,
   ('Rückenlage auf der Matte, Knie 90°, Füße flach; Medizinball 3 kg (Ø 25 cm) auf dem Brustbein (Mitte 37 cm hoch), '
    'Hände unten seitlich am Ball, Ellbogen am Boden neben dem Rumpf.',
    {'W3': 'Arme strecken explosiv senkrecht nach oben.',
     'R': 'Abwurf mit gestreckten Armen: Ballmitte 74 cm über dem Boden; der Ball steigt 1 m (bis 174 cm).',
     'Rc': 'Fang mit gestreckten Armen nach 0,9 s Flug.',
     'K4': 'Ellbogen geben nach.',
     'C1': 'Ball zurück auf der Brust.'},
    'Rücken und Kopf am Boden.',
    'Ball fällt aufs Gesicht.'),
   bt_seq(_SU_KEYS),
   {'cam': [-3.6, 0.10, 0.80], 'target': [0.0, -0.30, 0.80], 'lens': 30},
   props=[{'t': 'ball', 'r': SU_R, 'pt': 'BALL', 'color': '#3B4A6B'}, _GR.matte((0.0, -0.35), 'y')],
   soll={'C': {'knieR': (90, 2)}, 'R': {'ellbogenR': (2, 3)}})


# ---------- #2253 Einarmiger Überkopfwurf in Rückenlage ----------
# Rückenlage wie #2252 (Knie 90°, Füße flach). Rechter Arm gestreckt hinter dem Kopf, Medizinball 2 kg (Ø 25 cm) auf der
# Handfläche; linker Arm neben dem Körper. Der rechte Arm schwingt gestreckt über die Schulter nach vorn, der Rumpf rollt
# auf 60° auf (Hüftgelenke bleiben liegen, Beine ruhig), die linke Hand stützt neben der Hüfte; Abwurf über dem rechten
# Knie, der Ball fliegt nach vorn aus dem Bild. Zurückrollen in die Rückenlage, Arm wieder hinter den Kopf.
SO_R = 0.125
SO_UP = 60.0
SO_REL = 158.0                     # Armwinkel beim Abwurf (0 = hinter dem Kopf am Boden, 90 = senkrecht)
SO_V = (-6.0, 1.5)                 # Abwurfgeschwindigkeit nach vorn, nach oben (m/s)


def su_sit(theta, head=None):
    """Rückenlage mit um theta aufgerolltem Rumpf (Hüftgelenke und Beine wie su_body)."""
    from lib import tilt
    from ablauf_lib import body, joint
    base = su_body()
    hb = [(joint(base, 'thighL')[i] + joint(base, 'thighR')[i]) / 2 for i in range(3)]
    p = body((0.0, 0.0, 0.9), theta, head=theta + 8.0 if head is None else head)
    p = dict(tilt(p, gx=-90), dx=0.0, dy=0.0, dz=0.0)
    h = [(joint(p, 'thighL')[i] + joint(p, 'thighR')[i]) / 2 for i in range(3)]
    p = dict(p, dx=hb[0] - h[0], dy=hb[1] - h[1], dz=hb[2] - h[2])
    for b in ('thigh', 'shin', 'foot'):
        for sd in 'LR':
            p[b + sd] = base[b + sd]
    for sd in 'LR':                                         # Arme vorerst wie in su_body
        for b in ('upperarm', 'forearm', 'hand'):
            p[b + sd] = base[b + sd]
    return p


def so_arm(p, phi, sd='R'):
    """Arm gestreckt im Winkel phi (0 = hinter dem Kopf, 90 = senkrecht, 180 = zu den Füßen); Ball auf der Handfläche
    (Seite der Schwungrichtung)."""
    from ablauf_carry import _arm_len, arm_exact
    from ablauf_lib import joint
    sx = 1 if sd == 'L' else -1
    s = joint(p, 'upperarm' + sd)
    a = math.radians(phi)
    d = [sx * 0.06, math.cos(a), math.sin(a)]
    n = math.sqrt(sum(c * c for c in d))
    d = [c / n for c in d]
    L = _arm_len(sd) - 1e-4
    g = [s[i] + L * d[i] for i in range(3)]
    q = arm_exact(p, sd, g, [sx * 0.5, 0.0, -0.3])
    b = min(a, math.radians(100.0))                          # nach vorn liegt der Ball vor der Hand, nicht darunter
    nv = [0.0, -math.sin(b), math.cos(b)]
    off = SO_R + 0.035
    return dict(q, BALLx=g[0], BALLy=g[1] + off * nv[1], BALLz=g[2] + off * nv[2])


def so_left(p, k):
    """Linke Hand: k = 0 Arm neben dem Körper, 1 Hand stützt neben der Hüfte."""
    from ablauf_lib import joint, hand_to
    h = [(joint(p, 'thighL')[i] + joint(p, 'thighR')[i]) / 2 for i in range(3)]
    sh = joint(p, 'upperarmL')
    t0 = [sh[0] + 0.12, sh[1] - 0.58, 0.05]
    t1 = [h[0] + 0.30, h[1] + 0.08, 0.05]
    t = [t0[i] + (t1[i] - t0[i]) * k for i in range(3)]
    return hand_to(p, 'L', t, [1.0, 0.6, 0.2], hand=[0.0, -0.2, -1.0])


def so_pose(theta, phi, k):
    return so_left(so_arm(su_sit(theta), phi), k)


def so_poses():
    e = lambda s: 0.5 - 0.5 * math.cos(math.pi * s)
    n_t = 12                                                  # Wurf 0,5 s
    fig = []
    for f in range(n_t + 1):
        s = f / n_t
        th = SO_UP * e(min(1.0, s * 1.15))
        phi = SO_REL * (s ** 1.4)
        fig.append((f, 'S' if f == 0 else ('R' if f == n_t else 'W%d' % f), so_pose(th, phi, e(s))))
    rel = fig[-1][2]
    r0 = (rel['BALLx'], rel['BALLy'], rel['BALLz'])
    nb = lambda p: {k: v for k, v in p.items() if not k.startswith('BALL')}
    fig.append((18, 'F', nb(so_pose(SO_UP, 175.0, 1.0))))
    for f, th, phi, k in ((26, 45.0, 120.0, 0.8), (34, 22.0, 60.0, 0.4), (40, 0.0, 0.0, 0.0)):
        fig.append((f, 'Z%d' % f, nb(so_pose(th, phi, k)) if f < 40 else nb(fig[0][2])))

    def ball(f):
        if f <= n_t:
            return None
        t = (f - n_t) / FPS
        y = r0[1] + SO_V[0] * t
        return (r0[0], y, max(r0[2] + SO_V[1] * t - G * t * t / 2, SO_R)) if y > -4.4 else (0.0, -4.4, -1.0)
    P, ks = ball_frames(fig, ball, 48, step=1)
    return P, ks, r0


_SO, _SO_KEYS, _SO_REL = so_poses()
mv('ex-supine-one-arm-overhead-throw', _SO,
   ('Rückenlage auf der Matte, Knie 90°, Füße flach; rechter Arm gestreckt hinter dem Kopf, Medizinball 2 kg (Ø 25 cm) '
    'auf der rechten Handfläche; linker Arm neben dem Körper.',
    {'W6': 'Rechter Arm schwingt gestreckt über die Schulter nach vorn, der Rumpf rollt auf.',
     'R': 'Abwurf über dem rechten Knie: Rumpf 60° aufgerollt, linke Hand stützt neben der Hüfte.',
     'F': 'Arm schwingt nach, Ball fliegt nach vorn.',
     'Z34': 'Zurück in die Rückenlage, Arm wieder hinter den Kopf.'},
    'Füße.',
    'Ball fällt hinter dem Kopf.'),
   bt_seq(_SO_KEYS),
   {'cam': [-3.6, -0.70, 0.80], 'target': [0.0, -0.70, 0.50], 'lens': 30},
   props=[{'t': 'ball', 'r': SO_R, 'pt': 'BALL', 'color': '#3B4A6B'}, _GR.matte((0.0, -0.35), 'y')],
   soll={'S': {'knieR': (90, 2)}, 'R': {'rumpf': (-30, 3), 'ellbogenR': (2, 3)}})


# ---------- #2254 Beidarmiger Überkopfwurf in Rückenlage ----------
# Wie #2253, aber Medizinball 3 kg (Ø 25 cm) zwischen beiden Händen: Arme gestreckt hinter dem Kopf, Ball 5 cm über dem
# Boden (Mitte 17,5 cm). Arme schwingen gestreckt nach vorn oben, der Rumpf rollt auf 60° auf; Abwurf über den Knien.
# Bei 60° Rumpf und gestreckten Armen liegt die Ballmitte über den Knien 75 cm hoch (die Doku nannte 100 cm: so hoch
# reicht der Ball nur weiter hinten, Arme steiler).
TW_R = 0.125
TW_V = (-5.0, 2.5)


def tw_pose(theta, phi, ball=True):
    from ablauf_lib import joint
    p = su_sit(theta)
    a = math.radians(phi)
    q = sl_straight(p, (0.0, math.cos(a), math.sin(a)), hold=ball)
    return q


def tw_poses():
    from ablauf_lib import joint
    e = lambda s: 0.5 - 0.5 * math.cos(math.pi * s)
    sh = joint(su_sit(0.0), 'upperarmR')
    phi0 = math.degrees(math.asin((0.175 - sh[2]) / 0.58))

    def rel_phi():                                          # Ballmitte über dem rechten Knie
        import messung
        knee = joint(su_body(), 'shinR')[1]
        return _bisect(lambda f: tw_pose(SO_UP, f)['BALLy'] - knee, 120.0, 179.0)
    phr = rel_phi()
    n_t = 12
    fig = []
    for f in range(n_t + 1):
        s = f / n_t
        fig.append((f, 'S' if f == 0 else ('R' if f == n_t else 'W%d' % f),
                    tw_pose(SO_UP * e(min(1.0, s * 1.15)), phi0 + (phr - phi0) * s ** 1.4)))
    rel = fig[-1][2]
    r0 = (rel['BALLx'], rel['BALLy'], rel['BALLz'])
    fig.append((18, 'F', tw_pose(SO_UP, phr + 12.0, False)))
    for f, th, phi in ((26, 45.0, 120.0), (34, 22.0, 60.0)):
        fig.append((f, 'Z%d' % f, tw_pose(th, phi, False)))
    fig.append((40, 'Z40', {k: v for k, v in fig[0][2].items() if not k.startswith('BALL')}))

    def ball(f):
        if f <= n_t:
            return None
        t = (f - n_t) / FPS
        y = r0[1] + TW_V[0] * t
        return (r0[0], y, max(r0[2] + TW_V[1] * t - G * t * t / 2, TW_R)) if y > -4.4 else (0.0, -4.4, -1.0)
    P, ks = ball_frames(fig, ball, 48, step=1)
    return P, ks, (r0, phr, phi0)


_TW, _TW_KEYS, _TW_Z = tw_poses()
mv('ex-supine-two-arm-overhead-throw', _TW,
   ('Rückenlage auf der Matte, Knie 90°, Füße flach; Arme gestreckt hinter dem Kopf, Medizinball 3 kg (Ø 25 cm) '
    'zwischen den Händen, 5 cm über dem Boden.',
    {'W6': 'Arme schwingen gestreckt nach vorn oben, der Rumpf rollt explosiv auf.',
     'R': 'Abwurf über den Knien: Rumpf 60° aufgerichtet, Ballmitte 75 cm hoch.',
     'F': 'Arme schwingen nach, Ball fliegt nach vorn.',
     'Z34': 'Abrollen in die Rückenlage, Arme über den Kopf.'},
    'Füße am Boden.',
    'Beine heben ab.'),
   bt_seq(_TW_KEYS),
   {'cam': [-3.6, -0.70, 0.80], 'target': [0.0, -0.70, 0.50], 'lens': 30},
   props=[{'t': 'ball', 'r': TW_R, 'pt': 'BALL', 'color': '#3B4A6B'}, _GR.matte((0.0, -0.35), 'y')],
   soll={'S': {'knieR': (90, 2)}, 'R': {'rumpf': (-30, 3), 'ellbogenR': (2, 3)}})


# ---------- #2255 Vertikaler Schwung ----------
# Kurzhantel 15 kg (Länge 36 cm, Köpfe Ø 14 cm × 10 cm) mit beiden Händen unter dem oberen Kopf, die Hantel hängt in
# Verlängerung der Arme. Stand etwas breiter als schulterbreit (Sprunggelenke 20 cm neben der Mitte, Fußspitzen 15°
# außen), damit die Hantel zwischen den Knien durchschwingt. Rückschwung: Rumpf 60° vor, Knie 30°, Hantel hinter den
# Knien; Streckung und Sprung (Füße 8 cm hoch), Arme gestreckt über den Kopf; Landung weich, Hantel schwingt zurück.
VS_DB = (0.36, 0.10, 0.07)
VS_X = 0.24
VS_OUT = 15.0
VS_GRIP = 0.03


def vs_arms(p, phi):
    """Arme gestreckt im Winkel phi zur Senkrechten nach unten (90 = vorn waagerecht, 180 = senkrecht hoch, negativ =
    nach hinten); Pose-Punkte DA (oberer Kopf) und DE (unterer Kopf) in Verlängerung der Arme."""
    from ablauf_carry import _arm_len, arm_exact
    from ablauf_lib import joint
    S = [joint(p, 'upperarm' + sd) for sd in 'LR']
    m = [(S[0][i] + S[1][i]) / 2 for i in range(3)]
    a = math.radians(phi)
    d = [0.0, -math.sin(a), -math.cos(a)]
    q = p
    g = []
    for s_, sd, sx in ((S[0], 'L', 1), (S[1], 'R', -1)):
        dx = abs(s_[0] - m[0]) - VS_GRIP
        L = math.sqrt(max(_arm_len(sd) ** 2 - dx * dx, 0.0)) - 1e-4
        t = [m[0] + sx * VS_GRIP, m[1] + L * d[1], m[2] + L * d[2]]
        g.append(t)
        q = arm_exact(q, sd, t, [sx * 0.5, 0.3 * math.cos(a), 0.3 * math.sin(a)])
    c = [(g[0][i] + g[1][i]) / 2 for i in range(3)]
    l, h, _ = VS_DB
    da = [c[i] - d[i] * (h / 2 - 0.01) for i in range(3)]          # oberer Kopf liegt auf den Händen
    de = [da[i] + d[i] * (l - h) for i in range(3)]
    return dict(q, DAx=da[0], DAy=da[1], DAz=da[2], DEx=de[0], DEy=de[1], DEz=de[2])


def vs_props():
    G_ = __import__('geraete')
    l, h, r = VS_DB
    a, e = {'at': 'p:DA', 'off': [0.0, 0.0, 0.0]}, {'at': 'p:DE', 'off': [0.0, 0.0, 0.0]}

    def end(name):
        return {'t': 'line', 'from': {'at': 'p:' + name + '0', 'off': [0.0, 0.0, 0.0]},
                'to': {'at': 'p:' + name + '1', 'off': [0.0, 0.0, 0.0]}, 'r': r, 'color': '#24272F', 'metal': 0.0}
    return [G_.rohr(a, e, 0.0165, '#8A8F99', 1.0), end('DA'), end('DE')]


def vs_heads(p):
    """Köpfe als kurze Rohre um DA und DE in Achsrichtung."""
    d = [p['DEx'] - p['DAx'], p['DEy'] - p['DAy'], p['DEz'] - p['DAz']]
    n = math.sqrt(sum(c * c for c in d))
    d = [c / n for c in d]
    h = VS_DB[1] / 2
    out = dict(p)
    for k in ('DA', 'DE'):
        c = [p[k + 'x'], p[k + 'y'], p[k + 'z']]
        for j, sg in (('0', -1), ('1', 1)):
            for i, ax in enumerate('xyz'):
                out[k + j + ax] = c[i] + sg * h * d[i]
    return out


def vs_pose(lean, knee, phi, heel=0.0, up=0.0, hy=None):
    legs = {sd: ('g', 0.0, heel, up, 0.0, VS_X, VS_OUT) for sd in 'LR'}
    hy = 0.10 * max(lean, 0.0) / 60.0 if hy is None else hy
    p = knee_at(lambda z: gs_pose(hy, z, lean, legs, head=-lean * 0.6), knee, 'R', 0.55, 1.50)[0]
    return vs_heads(vs_arms(p, phi))


# Stützstellen (Bild, Rumpf, Knie, Armwinkel, Ferse, Füße hoch)
VS_TRACK = [(0, 4.0, 5.0, 14.0, 0.0, 0.0), (5, 30.0, 18.0, -10.0, 0.0, 0.0), (11, 60.0, 30.0, -32.0, 0.0, 0.0),
            (15, 30.0, 25.0, 40.0, 0.0, 0.0), (18, 4.0, 4.0, 110.0, 0.16, 0.0), (19, 2.0, 3.0, 130.0, 0.17, 0.02),
            (21, 0.0, 3.0, 165.0, 0.17, 0.08), (23, 0.0, 3.0, 178.0, 0.17, 0.06), (25, 2.0, 5.0, 170.0, 0.12, 0.0),
            (28, 10.0, 25.0, 140.0, 0.0, 0.0), (33, 12.0, 30.0, 90.0, 0.0, 0.0), (40, 6.0, 12.0, 30.0, 0.0, 0.0)]


def vs_poses():
    keys, P = [], {}
    tr = VS_TRACK + [(48,) + VS_TRACK[0][1:]]
    for i, (f, *v) in enumerate(VS_TRACK):
        name = 'S' if f == 0 else ('B' if f == 11 else ('A' if f == 21 else 'K%d' % f))
        P[name] = vs_pose(v[0], v[1], v[2], v[3], v[4])
        keys.append((name, tr[i + 1][0] - f))
    return P, keys


_VS, _VS_KEYS = vs_poses()
mv('ex-vertical-swing', _VS,
   ('Stand etwas breiter als schulterbreit, Fußspitzen 15° außen; Kurzhantel 15 kg mit beiden Händen unter dem oberen '
    'Kopf, hängt vor dem Becken.',
    {'B': 'Rückschwung: Hüfte 84°, Knie 30°, Rumpf 60° vor, Rücken gerade; Hantel zwischen den Oberschenkeln bis hinter '
          'die Knie.',
     'K18': 'Hüfte, Knie und Sprunggelenk strecken explosiv, Arme schwingen gestreckt nach vorn oben.',
     'A': 'Füße 8 cm in der Luft, Arme gestreckt über dem Kopf (Hantel 243 cm).',
     'K28': 'Weiche Landung, Hantel schwingt mit gestreckten Armen zurück vor das Becken.'},
    'Rücken gerade, Arme gestreckt.',
    'Rundrücken im Rückschwung.'),
   bt_seq(_VS_KEYS),
   {'cam': [-4.4, -0.6, 1.20], 'target': [0.0, -0.1, 1.15], 'lens': 30},
   props=vs_props(),
   soll={'B': {'knieR': (30, 2), 'rumpf': (62, 3)}, 'A': {'ellbogenR': (2, 3)}})


# ---------- #2256 Sprungkniebeuge mit Zusatzgewicht ----------
# Langhantel 20 kg + 2 × 5 kg auf dem oberen Trapez (with_back_bar), Rack hinter der Figur. Stand etwas breiter als
# schulterbreit, Fußspitzen 10° außen. Gegenbewegung bis Knie 70° (Rumpf 25° vor), explosiv strecken, Füße 15 cm in
# der Luft (Flug 8 Bilder), Landung auf den Ballen, Knie federn auf 60°, zurück in den Stand.
WJ_X = 0.20
WJ_N = 8


def wj_stand(knee, lean, heel=0.0, hy=None):
    legs = {sd: ('g', 0.0, heel, 0.0, 0.0, WJ_X, 10.0) for sd in 'LR'}
    hy = 0.16 * lean / 25.0 if hy is None else hy
    return knee_at(lambda z: gs_pose(hy, z, lean, legs, head=-lean * 0.5), knee, 'R', 0.40, 1.20)


def wj_poses():
    from ablauf_lunge import with_back_bar
    S, zs = wj_stand(4.0, 3.0)
    C, zc = wj_stand(70.0, 25.0)
    T, zt = wj_stand(3.0, 3.0, heel=0.17)
    D, zd = wj_stand(8.0, 4.0, heel=0.14)
    L, zl = wj_stand(60.0, 22.0)
    zf, apex = ballistic(zt, zd, WJ_N)
    keys = [(0, 'S', S), (2, 'S1', S), (10, 'C', C), (15, 'T', T)]
    for i in range(1, WJ_N):
        base, z0 = (T, zt) if i <= WJ_N // 2 else (D, zd)
        keys.append((15 + i, 'F%d' % i, shift(base, (0.0, 0.0, zf(i) - z0))))
    keys += [(15 + WJ_N, 'D', D), (29, 'L', L)]
    keys = [(n, (keys[i + 1][0] if i + 1 < len(keys) else 38) - f, with_back_bar(p)) for i, (f, n, p) in enumerate(keys)]
    return {n: p for n, _, p in keys}, [(n, d) for n, d, _ in keys], (zs, zc, zt, apex, zl)


_WJ, _WJ_KEYS, _WJ_Z = wj_poses()
mv('ex-weighted-jump-squat', _WJ,
   ('Langhantel 20 kg + 2 × 5 kg auf dem oberen Trapez (147 cm), Hände fest außerhalb der Schultern, Ellbogen unten; '
    'Stand etwas breiter als schulterbreit; Kopf und Brust hoch.',
    {'C': 'Gegenbewegung: Knie 70°, Becken 75 cm, Rumpf 25° vor; Stange sinkt auf 123 cm.',
     'T': 'Explosive Streckung, Absprung über die Ballen; die Hände drücken die Stange auf den Rücken.',
     'F4': 'Füße 14 cm in der Luft, Stange 172 cm.',
     'D': 'Landung auf den Ballen.',
     'L': 'Ferse ab, Knie federn auf 60° (Stange 129 cm), zurück in den Stand.'},
    'Stange liegt fest auf dem Rücken.',
    'Stange hüpft vom Rücken.'),
   bt_seq(_WJ_KEYS),
   {'cam': [-4.4, -0.4, 1.20], 'target': [0.0, 0.3, 1.05], 'lens': 30},
   props=_GR.langhantel('BB') + _GR.rack(0.0, 1.88),
   soll={'C': {'knieR': (70, 2), 'rumpf': (25, 3)}, 'L': {'knieR': (60, 2)}})
