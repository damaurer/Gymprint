"""Neubau nach den Bewegungsabläufen (Epic #1861), Muster carry. Je Übung eine Bewegung a-<slug> nach
docs/bewegungsablaeufe/carry/<slug>.md; SOLL hält die Werte der Beschreibung fest, bauen.py misst nach.
"""
import math

import geraete as G
from ablauf_lib import ROOT0, ankle_to, body, dir_to, hand_to, joint, on, s
from lib import _blen

M = {}
SPEC = {}
SOLL = {}


def mv(slug, poses, spec, seq, cam, props=(), ground='none', soll=None):
    mid = 'a-' + slug[3:]
    M[mid] = dict(cam, anchor=ROOT0, ground=ground, hold='none', props=list(props), poses=poses, seq=seq, slug=slug)
    SPEC[mid] = {'start': spec[0], 'pose': spec[1], 'ruhig': spec[2], 'boden': spec[3]}
    SOLL[mid] = soll or {}


def _norm(v):
    n = math.sqrt(sum(c * c for c in v))
    return [c / n for c in v]


ANKLE_Z = 0.088
FUSS0 = 8.5   # Fuß flach: Ferse am Boden, Sohle waagerecht


def foot_dir(x, out=0.6, down=FUSS0):
    """Richtung des Fußknochens: Zehen nach vorn und um out·x nach außen gedreht, um down Grad nach unten."""
    d = _norm([x * out, -1.0, 0.0])
    a = math.radians(down)
    return [d[0] * math.cos(a), d[1] * math.cos(a), -math.sin(a)]


def legs(p, feet, heel=0.0):
    """Beine zu den Sprunggelenken feet = {Seite: (x, y_vorn)}; heel: Ferse um so viele Grad gehoben (Drehung um den
    Fußballen, die Zehen bleiben am Boden)."""
    for side, (x, yv) in feet.items():
        a = math.radians(FUSS0 + heel)
        lift = 0.173 * (math.sin(a) - math.sin(math.radians(FUSS0)))
        back = 0.173 * (math.cos(a) - math.cos(math.radians(FUSS0)))
        p = ankle_to(p, side, [x, -yv - back, ANKLE_Z + lift], pole=(x * 2.2, -1.0, 0.0))
        p['foot' + side] = dir_to('foot' + side, foot_dir(x, down=FUSS0 + heel))
    return p


def figure(hip, lean, back, feet, heel=0.0, head=None):
    """Körper mit Mitte der Hüftgelenke bei hip = (x, y_vorn, z), Becken lean, Rücken back (Rundrücken: back > lean)."""
    p = body((hip[0], -hip[1], hip[2]), lean, back=back, head=back - 20 if head is None else head)
    return legs(p, feet, heel)


def stone_hands(p, c, normals, hand, pole, r=0.225):
    """Hände am Stein (Mitte c, Welt intern): Griffmitte bei c + r·n je Seite (n für links, rechts gespiegelt)."""
    for side, sx in (('L', 1), ('R', -1)):
        n = _norm([normals[0] * sx, normals[1], normals[2]])
        t = [c[i] + r * n[i] for i in range(3)]
        hd = None if hand is None else [hand[0] * sx, hand[1], hand[2]]
        p = hand_to(p, side, t, [pole[0] * sx, pole[1], pole[2]], hand=hd)
    return p


def stone(p, name, c):
    return dict(p, **{name + 'x': c[0], name + 'y': c[1], name + 'z': c[2]})


# ---------- #1997 Atlas-Steine heben ----------
AT_FX = 0.275                       # Fußmitten 55 cm
AT_STEP = 0.25                      # zwei Schritte je 25 cm
AT_TOE = 0.169                      # Zehen 17 cm vor dem Sprunggelenk (Fuß 20° nach außen)
AT_EDGE = AT_TOE + 0.85             # Plattformkante 85 cm vor den Fußspitzen der Ausgangslage
AT_R = 0.20


def atlas():
    f0 = {'L': (AT_FX, 0.0), 'R': (-AT_FX, 0.0)}

    def fs(yl, yr):
        return {'L': (AT_FX, yl), 'R': (-AT_FX, yr)}

    # Ausgangslage: Knie 80°, Hüfte 135°, Rundrücken, Rumpflinie 70° vorgeneigt; Stein Mitte 20 cm, 5 cm vor den Knöcheln
    ca = [0.0, -0.05, AT_R]
    a = figure((0.0, -0.366, 0.570), 50, 75, f0)
    a = stone_hands(a, ca, (1.0, 0.0, -0.25), (-0.45, 0.0, -0.9), (1.0, 0.6, 0.6))
    # vom Boden: Knie 50°, Hüfte 100°, Stein über die Knie gerollt (Mitte 55 cm)
    cb = [0.0, -0.30, 0.55]
    b = figure((0.0, -0.228, 0.783), 45, 65, f0)
    b = stone_hands(b, cb, (1.0, 0.25, -0.25), (-0.45, 0.0, -0.9), (1.0, 0.6, 0.4))
    # Schoß: Knie 100°, Hüfte 100°, Stein auf den Oberschenkeln nahe dem Becken; Hände über den Stein umgegriffen
    cc = [0.0, -0.16, 0.66]
    c0 = figure((0.0, -0.198, 0.546), 20, 30, f0)
    c1 = stone_hands(c0, cc, (1.0, 0.1, 0.5), None, (1.0, 0.2, 0.6))                 # Umgreifen: Hände oben
    c = stone_hands(c0, cc, (0.45, -0.85, 0.1), (0.0, -0.3, -1.0), (1.0, 0.0, 1.0))
    # Brust: aufrecht, Steinmitte 120 cm
    cd = [0.0, -0.30, 1.20]
    d = figure((0.0, 0.0, 0.93), 0, 0, f0)
    d = stone_hands(d, cd, (0.45, -0.8, -0.3), (0.0, -0.3, -1.0), (1.0, 0.0, 0.6))

    def carry(yl, yr, by):
        p = figure((0.0, by, 0.93), 0, 0, fs(yl, yr))
        c = [cd[0], cd[1] - by, cd[2]]
        return stone(stone_hands(p, c, (0.45, -0.8, -0.3), (0.0, -0.3, -1.0), (1.0, 0.0, 0.6)), 'STONE', c)

    e1 = carry(0.0, AT_STEP, AT_STEP / 2)
    e2 = carry(AT_STEP, AT_STEP, AT_STEP)
    e3 = carry(AT_STEP, 2 * AT_STEP, 1.5 * AT_STEP)
    e4 = carry(2 * AT_STEP, 2 * AT_STEP, 2 * AT_STEP)
    # Ablegen: Hüfte vor, Rumpf 20° zurück, Fersen hoch; Steinunterseite 3 cm über der Plattform
    f2 = fs(2 * AT_STEP, 2 * AT_STEP)
    cf = [0.0, -(AT_EDGE - 0.12), 1.36]                 # rollt über die Kante (Abstand Mitte–Kante 20 cm)
    fp = figure((0.0, 2 * AT_STEP + 0.13, 0.94), -10, -10, f2, heel=15)
    fp = stone_hands(fp, cf, (0.7, -0.3, 0.1), (0.0, -0.4, -0.5), (1.0, 0.2, 0.2))
    cg = [0.0, -(AT_EDGE + 0.02), 1.43]
    g = figure((0.0, 2 * AT_STEP + 0.26, 0.945), -20, -20, f2, heel=30)
    g = stone_hands(g, cg, (0.85, 0.3, 0.4), (0.0, -0.5, 0.0), (1.0, 0.4, -0.2))
    # Lösen: Stein liegt auf der Plattform (Mitte 140 cm), Stand aufrecht, Arme hängen
    ch = [0.0, -(AT_EDGE + 0.25), 1.40]
    h = figure((0.0, 2 * AT_STEP, 0.93), 0, 0, f2)
    from lib import arm
    h.update(arm(2, 2, 2))
    return {'A': stone(a, 'STONE', ca), 'B': stone(b, 'STONE', cb), 'C1': stone(c1, 'STONE', cc),
            'C': stone(c, 'STONE', cc), 'D': stone(d, 'STONE', cd), 'E1': e1, 'E2': e2, 'E3': e3, 'E4': e4,
            'F': stone(fp, 'STONE', cf), 'G': stone(g, 'STONE', cg), 'H': stone(h, 'STONE', ch)}


def atlas_props():
    return [G.atlas_stein('STONE', AT_R), G.abwurf_plattform(AT_EDGE)]


mv('ex-atlas-stones', atlas(),
   ('Breit stehend (Fußmitten 55 cm), Atlas-Stein (Ø 40 cm) zwischen den Füßen, Plattform 120 cm hoch 85 cm vor den '
    'Fußspitzen.',
    {'A': 'Rücken gerundet über dem Stein, Arme umfassen ihn seitlich, Hände unter dem Äquator.',
     'B': 'Stein an den Rumpf gezogen und über die Knie gerollt (Mitte 55 cm).',
     'C1': 'Im Schoß: Hände greifen über den Stein um.',
     'C': 'Stein auf den Oberschenkeln, Unterarme oben, Handflächen auf der Rückseite der Kugel.',
     'D': 'Aufgerichtet, Stein fest an der Brust (Mitte 120 cm).',
     'E1': 'Rechter Fuß 25 cm vor.', 'E2': 'Linker Fuß zieht nach.', 'E3': 'Zweiter Schritt rechts.',
     'E4': 'Linker Fuß zieht nach, der Stein berührt die Plattform.',
     'F': 'Hüfte schiebt nach vorn, Stein rollt an der Plattformkante hoch.',
     'G': 'Hüfte vor, Rumpf 20° zurück, Fersen hoch: Stein rollt über die Plattformkante.',
     'H': 'Stein liegt auf der Plattform, Stand aufrecht, Arme gelöst.'},
    'Arme umklammern den Stein, Stein bleibt am Körper; Knie fallen nicht nach innen.',
    'Füße am Boden, beim Ablegen nur auf den Fußballen.'),
   [['A', 'A', s(0.2)], ['A', 'B', s(1.0)], ['B', 'C1', s(0.6)], ['C1', 'C', s(0.4)], ['C', 'D', s(1.2)],
    ['D', 'E1', s(0.25)], ['E1', 'E2', s(0.25)], ['E2', 'E3', s(0.25)], ['E3', 'E4', s(0.25)],
    ['E4', 'F', s(0.5)], ['F', 'G', s(0.5)], ['G', 'H', s(0.6)]],
   {'cam': [-3.4, -0.45, 1.10], 'target': [0.0, -0.45, 0.80], 'lens': 30},
   props=atlas_props(),
   soll={'A': {'knieR': (80, 4), 'huefteR': (135, 5), 'rumpf': (70, 4)},
         'B': {'knieR': (50, 4), 'huefteR': (100, 5)},
         'C': {'knieR': (100, 4), 'huefteR': (100, 5)},
         'D': {'rumpf': (0, 4)},
         'G': {'rumpf': (-20, 4)}})


# ---------- #1998 Schlitten rückwärts ziehen ----------
# Gehen wie mit mitgeführter Kamera: das Becken bleibt an seiner Stelle, der Standfuß gleitet je halben Doppelschritt
# 35 cm zum Schlitten (= Körper 35 cm zurück), Schlitten und Gurte gehen mit.
BD_FX = 0.10                          # Füße hüftbreit
BD_STEP = 0.35
BD_HEEL = 10                          # Landefuß auf dem Ballen
BD_HANDS = (0.12, 0.24, 0.85)         # Griffe: 12 cm seitlich, 24 cm vor dem Becken, 85 cm hoch
BD_SLED = 2.25                        # Schlitten (Zugöse) 2 m vor den Händen


def bd_pose(hip_z, feet, heels, swing=None):
    """feet = {Seite: y_vorn des Sprunggelenks}; heels = {Seite: Grad}; swing = (Seite, y_vorn, Höhe)."""
    p = figure((0.0, 0.0, hip_z), -15, -15, {}, 0, head=0)
    for side, yv in feet.items():
        x = BD_FX if side == 'L' else -BD_FX
        p = legs(p, {side: (x, yv)}, heels.get(side, 0.0))
    if swing:
        side, yv, up = swing
        x = BD_FX if side == 'L' else -BD_FX
        p = ankle_to(p, side, [x, -yv, ANKLE_Z + up], pole=(0.0, -1.0, 0.0))
        p['foot' + side] = dir_to('foot' + side, foot_dir(0.0, out=0.0, down=-10))
    for side, sx in (('L', 1), ('R', -1)):
        p = hand_to(p, side, [sx * BD_HANDS[0], -BD_HANDS[1], BD_HANDS[2]], [sx * 0.6, 0.3, -1.0])
    return p


def _foot_for_knee(h, side, knee, heel, sign):
    """y_vorn des Sprunggelenks, bei dem das Bein auf Hüfthöhe h den Kniewinkel knee hat (sign +1 vorn, −1 hinten)."""
    import messung
    lo, hi = 0.0, 0.6
    for _ in range(30):
        y = (lo + hi) / 2
        k = messung.winkel(bd_pose(h, {side: sign * y}, {side: heel}), ROOT0)[0]['knie' + side]
        lo, hi = (lo, y) if k < knee else (y, hi)   # weiter weg = gestreckter
    return sign * y


def backward_drag(solve=False):
    """Hüfthöhe und Landefuß: Landebein (Ballen) Knie 40°, Stoßbein Knie 10°, Füße 35 cm auseinander; mit solve neu
    gerechnet (40 s), sonst die so gerechneten Werte."""
    h, back = 0.9081, -0.1391
    if solve:
        lo, hi = 0.84, 0.95
        for _ in range(25):
            h = (lo + hi) / 2
            step = _foot_for_knee(h, 'R', 10, 0, 1) - _foot_for_knee(h, 'L', 40, BD_HEEL, -1)
            lo, hi = (h, hi) if step > BD_STEP else (lo, h)
        back = _foot_for_knee(h, 'L', 40, BD_HEEL, -1)
    front = back + BD_STEP
    mid = (back + front) / 2
    p0 = bd_pose(h, {'L': back, 'R': front}, {'L': BD_HEEL})
    m0 = bd_pose(h, {'L': mid}, {}, ('R', mid + 0.03, 0.09))
    p1 = bd_pose(h, {'R': back, 'L': front}, {'R': BD_HEEL})
    m1 = bd_pose(h, {'R': mid}, {}, ('L', mid + 0.03, 0.09))
    return {'A': p0, 'B': m0, 'C': p1, 'D': m1}


BD_SEG = [['A', 'B', 6], ['B', 'C', 5], ['C', 'D', 6], ['D', 'A', 5]]


def drag_props():
    eye = G.schlitten_oese(BD_SLED)
    return G.schlitten(BD_SLED) + [{'t': 'line', 'from': h, 'to': eye, 'r': 0.012, 'color': '#2A2E37'}
                                   for h in ('handL', 'handR')]


mv('ex-backward-drag', backward_drag(),
   ('Gesicht zum Schlitten (40 kg), Zuggurte 2 m, Hände an den Griffen auf 85 cm, Arme gestreckt, Rumpf 15° '
    'zurückgelehnt.',
    {'A': 'Linker Fuß landet 35 cm hinter dem rechten auf dem Ballen (Knie 40°), das rechte Knie ist gestreckt.',
     'B': 'Linkes Bein stößt den Körper nach hinten, rechter Fuß schwingt zurück.',
     'C': 'Rechter Fuß landet auf dem Ballen, linkes Knie auf 10° gestreckt.',
     'D': 'Rechtes Bein stößt, linker Fuß schwingt zurück.'},
    'Arme gestreckt, Rumpfneigung; Becken auf gleicher Höhe.',
    'Stand- und Landefuß am Boden; Ansicht geht mit der Person mit.'),
   BD_SEG * 6,
   {'cam': [-3.6, -1.30, 0.90], 'target': [0.0, -1.30, 0.70], 'lens': 30},
   props=drag_props(),
   soll={'A': {'knieL': (40, 3), 'knieR': (10, 3), 'rumpf': (-15, 3)},
         'C': {'knieR': (40, 3), 'knieL': (10, 3), 'rumpf': (-15, 3)}})


# ---------- #1999 Schlittenziehen im Bärengang ----------
# Bärenstellung: Hüfte 70 cm, Schultern 60 cm, Arme senkrecht, Fußballen am Boden. Gehen mit mitgeführter Ansicht:
# Becken bleibt, Hände und Füße am Boden gleiten je halben Doppelschritt 20 cm nach hinten.
BC_HIP = 0.70
BC_SH = 0.60
BC_ANK = 0.14                         # Sprunggelenk über dem Boden (Fußballen, Zehen aufgestellt)
BC_FX = 0.10
BC_HX = 0.165                         # Hände schulterbreit


def bear_trunk(hip_z=BC_HIP, sh_z=BC_SH):
    """Rumpf fast waagerecht: Neigung so, dass die Schultergelenke auf sh_z liegen; Kopf in Verlängerung."""
    import messung
    lo, hi = 60.0, 130.0
    for _ in range(30):
        lean = (lo + hi) / 2
        p = body((0.0, 0.0, hip_z), lean, head=lean - 15)
        z = messung.winkel(p, ROOT0)[1]['schulterR'][2] / 100
        lo, hi = (lean, hi) if z > sh_z else (lo, lean)
    return p


def ball_foot(p, side, x, yv, up=0.0, ank=None):
    """Fuß auf dem Ballen: Sprunggelenk ank (Standard BC_ANK, + up) hoch, Zehen 4,7 cm über dem Boden."""
    ank = BC_ANK if ank is None else ank
    p = ankle_to(p, side, [x, -yv, ank + up], pole=(0.0, -1.0, -1.2))
    dz = ank - 0.047
    p['foot' + side] = dir_to('foot' + side, [0.0, -math.sqrt(0.173 ** 2 - dz ** 2), -dz])
    return p


def palm(p, side, x, yv, up=0.0):
    """Hand flach am Boden (Handgelenk 5 cm hoch), Finger nach vorn, Ellbogen nach hinten."""
    sx = 1 if side == 'L' else -1
    return hand_to(p, side, [x, -yv + 0.04, 0.05 + up], [sx * 0.3, 1.0, 0.0], hand=[0.0, -1.0, -0.02])


def _knee_foot(p0, side, x, knee, lo=0.15, hi=0.75):
    """Abstand des Sprunggelenks hinter dem Becken, bei dem das Bein den Kniewinkel knee hat."""
    import messung
    for _ in range(30):
        y = (lo + hi) / 2
        k = messung.winkel(ball_foot(p0, side, x, -y), ROOT0)[0]['knie' + side]
        lo, hi = (lo, y) if k < knee else (y, hi)
    return y


def bear_poses(knee_front, knee_back, sh_y=None):
    """Vier Posen eines Doppelschritts (A: rechts vorn aufgesetzt, links hinten; C gespiegelt; B/D Mitte mit
    Schwungbein und Schwunghand 4 cm angehoben). Gibt Posen und die Lage des Beckens zurück."""
    import messung
    t = bear_trunk()
    sh = messung.winkel(t, ROOT0)[1]['schulterR'][1] / 100 if sh_y is None else sh_y
    front = -_knee_foot(t, 'R', -BC_FX, knee_front)
    back = -_knee_foot(t, 'R', -BC_FX, knee_back)
    step = front - back                # Schrittlänge = Weg des Körpers je halben Doppelschritt
    mid = (front + back) / 2

    def pose(feet, hands, swing_foot=None, swing_hand=None):
        p = dict(t)
        for side, yv in feet.items():
            p = ball_foot(p, side, BC_FX if side == 'L' else -BC_FX, yv, 0.05 if side == swing_foot else 0.0)
        for side, yv in hands.items():
            p = palm(p, side, BC_HX if side == 'L' else -BC_HX, yv, 0.04 if side == swing_hand else 0.0)
        return p
    h0, h1 = sh + step / 2, sh - step / 2
    return {'A': pose({'R': front, 'L': back}, {'R': h1, 'L': h0}),
            'B': pose({'R': mid, 'L': mid}, {'R': sh, 'L': sh}, 'L', 'R'),
            'C': pose({'R': back, 'L': front}, {'R': h0, 'L': h1}),
            'D': pose({'R': mid, 'L': mid}, {'R': sh, 'L': sh}, 'R', 'L')}


BC_SLED = 3.0


def bear_sled():
    return bear_poses(70, 30)


def bear_sled_props(poses):
    import messung
    pt = messung.winkel(poses['A'], ROOT0)[1]
    belt = [0.0, -pt['becken'][1] / 100 + 0.10, pt['becken'][2] / 100 + 0.06]      # Gürtel am Kreuzbein
    eye = G.schlitten_oese(BC_SLED - 0.10, hinten=True)
    return G.schlitten(BC_SLED - 0.10, hinten=True) + [
        {'t': 'line', 'from': belt, 'to': eye, 'r': 0.008, 'color': '#8C93A0', 'metal': 0.9},
        G.quader(-0.17, 0.17, belt[1] - 0.06, belt[1] + 0.01, belt[2] - 0.05, belt[2] + 0.02, '#1A1D24')]


_BS = bear_sled()
mv('ex-bear-crawl-sled-drags', _BS,
   ('Bärenstellung mit Hüftgürtel, Kette 3 m zum Schlitten (40 kg) hinter der Person: Hände schulterbreit unter den '
    'Schultern, Arme gestreckt, Fußballen hüftbreit, Hüfte 70 cm, Schultern 60 cm.',
    {'A': 'Rechter Fuß vorn aufgesetzt (Knie 70°), linkes Bein gestreckt (Knie 30°).',
     'B': 'Rechtes Bein stößt, linker Fuß und rechte Hand setzen nach vorn.',
     'C': 'Linker Fuß vorn aufgesetzt, rechtes Bein gestreckt.',
     'D': 'Linkes Bein stößt, rechter Fuß und linke Hand setzen nach vorn.'},
    'Rücken flach, Becken auf gleicher Höhe; Kette gespannt.',
    'Hände und Fußballen am Boden, Knie nie am Boden; Ansicht geht mit der Person mit.'),
   [['A', 'B', 8], ['B', 'C', 9], ['C', 'D', 8], ['D', 'A', 9]] * 4,
   {'cam': [-4.8, 1.55, 0.80], 'target': [0.0, 1.55, 0.40], 'lens': 30},
   props=bear_sled_props(_BS),
   soll={'A': {'knieR': (70, 3), 'knieL': (30, 3), 'huefteR': (100, 5), 'becken': (None, None, 70),
               'schulterR': (None, None, 60)},
         'C': {'knieL': (70, 3), 'knieR': (30, 3), 'huefteL': (100, 5)}})


# ---------- #2000 Bärengang ----------
# Knie 90° unter den Hüftgelenken, Kniegelenk 10 cm hoch (Kniescheibe 5 cm über dem Boden), Unterschenkel waagerecht;
# Hüfte 55 cm, Schultern 57 cm. Gang über Kreuz mit mitgeführter Ansicht: Kontakte gleiten je halben Doppelschritt
# 10 cm nach hinten, Hand und Fuß in der Luft setzen 20 cm (am Boden gemessen) vor.
BW_HIP, BW_SH, BW_KNEE_Z = 0.55, 0.57, 0.10


def bear_crawl():
    import messung
    t = bear_trunk(BW_HIP, BW_SH)
    sh = messung.winkel(t, ROOT0)[1]['schulterR'][1] / 100
    knee_y = 0.0                                           # Knie unter den Hüftgelenken
    ank_y = knee_y - _blen('shinR')                        # Unterschenkel waagerecht
    half = 0.05

    def pose(feet, hands, swing_foot=None, swing_hand=None):
        p = dict(t)
        for side, yv in feet.items():
            p = ball_foot(p, side, BC_FX if side == 'L' else -BC_FX, yv, 0.03 if side == swing_foot else 0.0,
                          ank=BW_KNEE_Z)
        for side, yv in hands.items():
            p = palm(p, side, BC_HX if side == 'L' else -BC_HX, yv, 0.03 if side == swing_hand else 0.0)
        return p
    f0, f1, h0, h1 = ank_y + half, ank_y - half, sh + half, sh - half
    return {'A': pose({'R': f0, 'L': f1}, {'R': h1, 'L': h0}),
            'B': pose({'R': ank_y, 'L': ank_y}, {'R': sh, 'L': sh}, 'L', 'R'),
            'C': pose({'R': f1, 'L': f0}, {'R': h0, 'L': h1}),
            'D': pose({'R': ank_y, 'L': ank_y}, {'R': sh, 'L': sh}, 'R', 'L')}


mv('ex-bear-crawl', bear_crawl(),
   ('Vierfüßlerstand mit gehobenen Knien: Hände unter den Schultern (33 cm), Fußballen hüftbreit, Knie 90° unter den '
    'Hüftgelenken 5 cm über dem Boden, Rücken waagerecht (Hüfte 55 cm, Schultern 57 cm).',
    {'A': 'Rechter Fuß und linke Hand vorn, linker Fuß und rechte Hand hinten.',
     'B': 'Rechte Hand und linker Fuß heben 3 cm ab und setzen 20 cm vor, der Rumpf schiebt 10 cm vor.',
     'C': 'Linker Fuß und rechte Hand vorn.',
     'D': 'Linke Hand und rechter Fuß setzen vor.'},
    'Rücken flach, Hüfte auf Schulterhöhe, Knie 3–7 cm über dem Boden; Becken dreht höchstens 5°.',
    'Hände und Fußballen am Boden, Knie nie; Ansicht geht mit der Person mit.'),
   [['A', 'B', 7], ['B', 'C', 7], ['C', 'D', 7], ['D', 'A', 8]] * 4,
   {'cam': [-2.0, -2.3, 0.70], 'target': [0.0, -0.15, 0.32], 'lens': 34},
   soll={'A': {'knieR': (90, 10), 'knieL': (90, 10), 'becken': (None, None, 55), 'schulterR': (None, None, 57)},
         'B': {'knieR': (90, 4), 'knieL': (90, 5), 'huefteR': (90, 3), 'rumpf': (90, 3)}})


# ---------- #2001 Conan's Wheel ----------
# Balken in den Armbeugen (Zercher-Halt, Ellbogen 110°), Hände ineinander über dem Balken. Gehen im Kreis mit
# mitgeführter Ansicht: die Drehachse bleibt links neben der Figur, die Füße gleiten je Schritt 40 cm zurück.
CW_FX = 0.10
CW_ELBOW = 110
CW_R = 0.05                          # Balken Ø 10 cm
CW_AXIS = 2.70                       # Drehachse 2,7 m links des Beckens (Balken 3 m, rechte Hand 30 cm vor dem Ende)
CW_STEP = 0.40


def zercher(p, fwd=0.25):
    """Arme im Zercher-Halt: Hände fwd vor den Schultern in der Mitte, Abstand Schulter–Griff für Ellbogen 110°."""
    S = joint(p, 'upperarmR')
    l1 = _blen('upperarmR')
    l2 = _blen('forearmR') + 0.45 * _blen('handR')
    e = math.radians(CW_ELBOW)
    d = math.sqrt(l1 * l1 + l2 * l2 + 2 * l1 * l2 * math.cos(e))
    dx = abs(S[0]) - 0.03
    dz = math.sqrt(max(0.0, d * d - fwd * fwd - dx * dx))
    for side, sx in (('L', 1), ('R', -1)):
        Sx = joint(p, 'upperarm' + side)
        p = hand_to(p, side, [sx * 0.03, Sx[1] - fwd, Sx[2] - dz], [sx * 0.6, 0.15, -1.0])
    return p


def beam_at(p):
    """Balkenmitte (Welt, intern) in den Armbeugen: Mitte der Ellbogen, 3 cm davor und 5 cm darüber."""
    a, b = joint(p, 'forearmL'), joint(p, 'forearmR')
    return [0.0, (a[1] + b[1]) / 2 - 0.03, (a[2] + b[2]) / 2 + 0.05]


def conan():
    f0 = {'L': (CW_FX, 0.0), 'R': (-CW_FX, 0.0)}
    s0 = zercher(figure((0.0, -0.0751, 0.8773), 20, 20, f0, head=5))     # Knie 40°, Hüfte 45°, Rumpf 20°
    u = zercher(figure((0.0, 0.07, 0.935), 0, 0, f0, head=-15))          # Knie 10°, Hüfte 5°, Blick nach oben

    def walk(front, back, hip_z, swing=None):
        p = figure((0.0, 0.07, hip_z), 0, 0, {}, head=-15)
        for side, (yv, heel) in {**front, **back}.items():
            p = legs(p, {side: (CW_FX if side == 'L' else -CW_FX, yv)}, heel)
        if swing:
            side, yv = swing
            x = CW_FX if side == 'L' else -CW_FX
            p = ankle_to(p, side, [x, -yv, ANKLE_Z + 0.08], pole=(0.0, -1.0, 0.0))
            p['foot' + side] = dir_to('foot' + side, foot_dir(0.0, out=0.0, down=0))
        return zercher(p)
    h = CW_STEP / 2
    a = walk({'R': (0.07 + h, 0)}, {'L': (0.07 - h, 15)}, 0.905)
    b = walk({'R': (0.07, 0)}, {}, 0.925, ('L', 0.07))
    c = walk({'L': (0.07 + h, 0)}, {'R': (0.07 - h, 15)}, 0.905)
    d = walk({'L': (0.07, 0)}, {}, 0.925, ('R', 0.07))
    poses = {'S': s0, 'U': u, 'A': a, 'B': b, 'C': c, 'D': d}
    for k, p in poses.items():
        c_ = beam_at(p)
        poses[k] = dict(p, BEAMx=c_[0], BEAMy=c_[1], BEAMz=c_[2])
    return poses


def conan_props(poses):
    y = poses['U']['BEAMy']
    zc = poses['U']['BEAMz']                                 # Drehpunkt auf Tragehöhe: beim Gehen waagerecht
    zs = poses['S']['BEAMz']
    ax = CW_AXIS
    out = [G.rohr([ax, y, 0.0], [ax, y, zc + 0.08], 0.06, G.SCHWARZ),                       # Pfosten mit Achse
           G.quader(ax - 0.30, ax + 0.30, y - 0.30, y + 0.30, 0.0, 0.03, G.SCHWARZ),         # Fußplatte
           G.rohr([ax, y, zc], {'at': 'p:BEAM', 'off': [-0.30, 0.0, 0.0]}, CW_R, '#3A3F4C'),   # Balken bis zur Person
           G.rohr({'at': 'p:BEAM', 'off': [-0.30, 0.0, 0.0]}, {'at': 'p:BEAM', 'off': [-0.70, 0.0, 0.0]}, CW_R,
                  '#3A3F4C'),
           G.rohr({'at': 'p:BEAM', 'off': [-0.62, 0.0, 0.0]}, {'at': 'p:BEAM', 'off': [-0.62, 0.0, -0.30]}, 0.015,
                  G.METALL, 0.9)]                                                              # Lastkette
    for k in range(2):                                                                         # 2 × 50 kg, hängend
        out.append({'t': 'line', 'from': {'at': 'p:BEAM', 'off': [-0.62, -0.03 + 0.06 * k, -0.52]},
                    'to': {'at': 'p:BEAM', 'off': [-0.62, 0.02 + 0.06 * k, -0.52]}, 'r': 0.225, 'color': '#24272F'})
    zb = zc + (zs - zc) * (ax - 1.40) / (ax + 0.30)                                         # Balken über dem Bock
    out.append(G.quader(1.25, 1.55, y - 0.15, y + 0.15, 0.0, zb - CW_R, G.SCHWARZ))          # Bock unter dem Balken
    return out


_CW = conan()
mv('ex-conans-wheel', _CW,
   ("Am äußeren Ende des Conan's Wheel (Balken 3 m, Achse 2,7 m links, 100 kg am Ende), Balken quer vor dem Bauch "
    'in beiden Armbeugen, Hände ineinander über dem Balken.',
    {'S': 'Knie 40°, Hüfte 45°, Rumpf 20° vorgeneigt, Rücken gerade; Balken auf dem Bock.',
     'U': 'Aufgerichtet (Knie 10°, Hüfte 5°), Balken auf Bauchhöhe, Blick nach oben.',
     'A': 'Rechter Fuß vorn aufgesetzt, linke Ferse hebt sich (Schritt 40 cm).',
     'B': 'Linkes Bein schwingt vor.', 'C': 'Linker Fuß vorn aufgesetzt.', 'D': 'Rechtes Bein schwingt vor.'},
    'Rumpf aufrecht, Balken waagerecht in den Armbeugen; Ansicht geht mit der Person im Kreis.',
    'Füße am Boden, beim Abdruck auf dem Ballen.'),
   [['S', 'S', 5], ['S', 'U', 24], ['U', 'U', 4], ['U', 'A', 6]] + [['A', 'B', 5], ['B', 'C', 6], ['C', 'D', 5],
                                                                    ['D', 'A', 6]] * 3 +
   [['A', 'U', 6], ['U', 'S', 24], ['S', 'S', 5]],
   {'cam': [-2.3, -2.9, 1.50], 'target': [0.3, 0.0, 0.85], 'lens': 30},
   props=conan_props(_CW),
   soll={'S': {'knieR': (40, 3), 'huefteR': (45, 3), 'rumpf': (20, 3), 'ellbogenR': (110, 3)},
         'U': {'knieR': (10, 5), 'huefteR': (5, 4), 'rumpf': (0, 3), 'ellbogenL': (110, 3)}})


# ---------- Gehen (gemeinsam) ----------
def walk4(hip_y, step, z_ds, z_mid, lift, fx, lean=0, head=0, arms=None, heel=15, swing_knee_y=0.0):
    """Vier Posen eines Doppelschritts mit mitgeführter Ansicht (Becken bleibt bei hip_y, Füße gleiten): A rechter Fuß
    vorn (step/2 vor dem Becken), linker hinten mit gehobener Ferse, Becken auf z_ds; B Mitte, linker Fuß schwingt lift
    hoch, Becken z_mid; C, D gespiegelt. arms(p) setzt danach die Arme."""
    h = step / 2

    def pose(front, back, z, swing=None):
        p = figure((0.0, hip_y, z), lean, lean, {}, head=head)
        if front:
            side, yv = front
            p = legs(p, {side: (fx if side == 'L' else -fx, yv)}, 0)
        if back:
            side, yv = back
            p = legs(p, {side: (fx if side == 'L' else -fx, yv)}, heel)
        if swing:
            side, yv = swing
            x = fx if side == 'L' else -fx
            p = ankle_to(p, side, [x, -yv, ANKLE_Z + lift], pole=(0.0, -1.0, 0.0))
            p['foot' + side] = dir_to('foot' + side, foot_dir(0.0, out=0.0, down=0))
        return arms(p) if arms else p
    return {'A': pose(('R', hip_y + h), ('L', hip_y - h), z_ds),
            'B': pose(('R', hip_y), None, z_mid, ('L', hip_y + swing_knee_y)),
            'C': pose(('L', hip_y + h), ('R', hip_y - h), z_ds),
            'D': pose(('L', hip_y), None, z_mid, ('R', hip_y + swing_knee_y))}


def twist_arms(p, deg, sides='LR'):
    """Unterarme und Hände um die Unterarmachse drehen (+ = nach außen)."""
    from ablauf_lib import turn_about
    for side in sides:
        sx = 1 if side == 'L' else -1
        e, w = joint(p, 'forearm' + side), joint(dict(p), 'hand' + side)
        p = turn_about(p, ['forearm' + side, 'hand' + side], [w[i] - e[i] for i in range(3)], sx * deg)
    return p


def db_in_hand(side, total=0.42, head=0.135, r_head=0.08, r_grip=0.0175, color='#24272F'):
    """Kurzhantel (30 kg: 42 cm, Köpfe 15 × 13,5 cm) in der Faust, Achse von Zeigefinger zu kleinem Finger; geht starr
    mit der Hand."""
    from lib import _skeleton
    sk = _skeleton()['hand' + side]
    h = [sk['m'][i][3] for i in range(3)]
    g = [h[i] + 0.45 * (sk['tail'][i] - h[i]) for i in range(3)]
    ax = [sk['m'][i][2] for i in range(3)]

    def at(d):
        return on('hand' + side, [g[i] + d * ax[i] for i in range(3)])
    a = total / 2
    return [G.rohr(at(-a + head), at(a - head), r_grip, '#8A8F99', 1.0),
            G.rohr(at(-a), at(-a + head), r_head, color), G.rohr(at(a - head), at(a), r_head, color)]


# ---------- #2002 Farmer's Walk ----------
FW_FX = 0.10
FW_GRIP0 = (0.32, 0.075)             # Griffmitte am Boden: 32 cm seitlich, 7,5 cm hoch (30-kg-Hantel liegt auf dem Kopf)


def farmer_arms(x, z, y=0.0, outward=0.05, twist=0):
    """Arme zu den Griffen; outward: Hand zeigt so weit nach außen (am Boden 0,8: Handfläche innen am Griff, Finger
    greifen außen herum, sonst lägen die Fingerspitzen unter dem Boden)."""
    def f(p):
        for side, sx in (('L', 1), ('R', -1)):
            hd = [sx * outward, 0.0, -math.sqrt(1 - outward * outward)]
            if outward > 0.5:   # am Boden: Hand um ihre eigene Achse drehen (Griff bleibt an seiner Stelle)
                from ablauf_lib import turn_about
                p = hand_to(p, side, [sx * x, -y, z], [sx * 0.3, 0.6, 0.0], hand=hd)
                p = turn_about(p, ['hand' + side], hd, sx * twist)
                continue
            tgt = [sx * x, -y, z]
            for _ in range(4):   # Neutralgriff: Hand um die Unterarmachse drehen, Versatz des Griffs ausgleichen
                q = twist_arms(hand_to(p, side, tgt, [sx * 0.3, 0.6, 0.0], hand=hd), twist, side)
                g = _grip(q, side)
                tgt = [tgt[i] + [sx * x, -y, z][i] - g[i] for i in range(3)]
            p = q
        return p
    return f


def _grip(p, side):
    from lib import fk
    h, t = fk(p, ROOT0)['hand' + side]
    return [h[i] + 0.45 * (t[i] - h[i]) for i in range(3)]


def farmerswalk():
    f0 = {'L': (FW_FX, 0.0), 'R': (-FW_FX, 0.0)}
    s0 = farmer_arms(*FW_GRIP0, outward=0.8)(figure((0.0, -0.38, 0.398), 55, 55, f0, head=30))    # Knie 110°, Hüfte 150°
    u = farmer_arms(0.27, 0.79)(figure((0.0, 0.0, 0.935), 0, 0, f0, head=10))
    w = walk4(0.0, 0.50, 0.893, 0.932, 0.05, FW_FX, head=10, arms=farmer_arms(0.27, 0.79))
    return dict(w, S=s0, U=u)


mv('ex-farmerswalk', farmerswalk(),
   ("Füße hüftbreit zwischen zwei Kurzhanteln (2 × 30 kg), die längs neben den Füßen liegen; Griffmitten 32 cm "
    'seitlich, 7,5 cm hoch.',
    {'S': 'Aufnehmen: Knie 110°, Hüfte 150°, Rücken gerade 55° vorgeneigt, Arme gestreckt, Neutralgriff.',
     'U': 'Aufrecht, Hanteln längs neben den Oberschenkeln, Griffmitte 84 cm, Schultern tief.',
     'A': 'Rechte Ferse setzt 50 cm vor dem linken Fuß auf (Knie 10°), linke Ferse hebt sich.',
     'B': 'Linkes Bein schwingt 5 cm hoch vor (Knie 40°), Becken 3 cm höher.',
     'C': 'Linke Ferse setzt auf.', 'D': 'Rechtes Bein schwingt vor.'},
    'Rumpf senkrecht, Schultern waagerecht, Arme gestreckt; die Hanteln pendeln kaum. Ansicht geht mit.',
    'Füße am Boden, beim Abdruck auf dem Ballen.'),
   [['S', 'S', 3], ['S', 'U', 36], ['U', 'A', 6]] + [['A', 'B', 6], ['B', 'C', 6], ['C', 'D', 6], ['D', 'A', 6]] * 2 +
   [['A', 'U', 6], ['U', 'U', 6], ['U', 'S', 36], ['S', 'S', 3]],
   {'cam': [-2.3, -2.4, 1.00], 'target': [0.0, 0.0, 0.70], 'lens': 32},
   props=db_in_hand('L') + db_in_hand('R'),
   soll={'S': {'knieR': (110, 4), 'huefteR': (150, 4), 'rumpf': (55, 3), 'griffR': (-32, 0, 8)},
         'A': {'knieR': (10, 3), 'becken': (None, None, 89)},
         'B': {'knieL': (40, 4), 'becken': (None, None, 93)}})


# ---------- #2003 Schlittenziehen vorwärts mit Drücken ----------
# Rücken zum Schlitten (3 m Seil, Doppelgriff), Schrittstellung, Rumpf 30° vor. Je Zyklus ein Schritt 60 cm (das
# hintere Bein schwingt nach vorn), dann in der Schrittstellung drücken. Ansicht geht mit: der Standfuß gleitet 60 cm.
FD_FX = 0.10
FD_FRONT, FD_BACK = 0.27, -0.33       # Füße in der Schrittstellung (vor bzw. hinter dem Becken)
FD_HIP = 0.86


def arm_exact(p, side, target, pole):
    """Arm mit Griffmitte bei target (Welt), Ellbogen Richtung pole; Knochenrichtungen exakt (dir_to), Hand in
    Verlängerung des Unterarms."""
    from lib import _two_bone
    S = joint(p, 'upperarm' + side)
    l1, l2 = _blen('upperarm' + side), _blen('forearm' + side) + 0.45 * _blen('hand' + side)
    E, W = _two_bone(S, list(target), l1, l2, list(pole))
    fd = [W[i] - E[i] for i in range(3)]
    return dict(p, **{'upperarm' + side: dir_to('upperarm' + side, [E[i] - S[i] for i in range(3)]),
                      'forearm' + side: dir_to('forearm' + side, fd), 'hand' + side: dir_to('hand' + side, fd)})


def fd_arms(p, press):
    import messung
    for side, sx in (('L', 1), ('R', -1)):
        S = joint(p, 'upperarm' + side)
        if press:   # Arme gestreckt nach vorn auf Schulterhöhe
            p = arm_exact(p, side, [sx * 0.17, S[1] - 0.62, S[2]], [sx * 0.6, 0.0, -1.0])
        else:       # Ellbogen 100°, Hände 10 cm unter den Schultern vor der Brust, Ellbogen hinter dem Körper
            l1, l2 = _blen('upperarm' + side), _blen('forearm' + side) + 0.45 * _blen('hand' + side)
            d = math.sqrt(l1 * l1 + l2 * l2 + 2 * l1 * l2 * math.cos(math.radians(100)))
            f = math.sqrt(d * d - 0.10 ** 2 - 0.045 ** 2)
            p = arm_exact(p, side, [sx * 0.21, S[1] - f, S[2] - 0.10], [sx * 0.3, 1.0, -0.6])
    return p


def fd_pose(feet, swing=None, press=False, hip_z=FD_HIP):
    p = figure((0.0, 0.0, hip_z), 30, 30, {}, head=22)
    for side, (yv, heel) in feet.items():
        p = legs(p, {side: (FD_FX if side == 'L' else -FD_FX, yv)}, heel)
    if swing:
        side, yv = swing
        x = FD_FX if side == 'L' else -FD_FX
        p = ankle_to(p, side, [x, -yv, ANKLE_Z + 0.08], pole=(0.0, -1.0, 0.0))
        p['foot' + side] = dir_to('foot' + side, foot_dir(0.0, out=0.0, down=0))
    return fd_arms(p, press)


def forward_drag():
    mid = (FD_FRONT + FD_BACK) / 2
    a = fd_pose({'R': (FD_FRONT, 0), 'L': (FD_BACK, 20)})
    b = fd_pose({'R': (mid, 0)}, ('L', mid + 0.05), hip_z=FD_HIP + 0.03)
    c = fd_pose({'L': (FD_FRONT, 0), 'R': (FD_BACK, 20)})
    d = fd_pose({'L': (mid, 0)}, ('R', mid + 0.05), hip_z=FD_HIP + 0.03)
    return {'A': a, 'B': b, 'C': c, 'D': d,
            'Ap': fd_pose({'R': (FD_FRONT, 0), 'L': (FD_BACK, 20)}, press=True),
            'Cp': fd_pose({'L': (FD_FRONT, 0), 'R': (FD_BACK, 20)}, press=True)}


FD_SLED = 2.75


def fd_props():
    from lib import _skeleton
    eye = G.schlitten_oese(FD_SLED, hinten=True)
    out = G.schlitten(FD_SLED, hinten=True, scheiben=1)
    for side, sx in (('L', 1), ('R', -1)):
        sk = _skeleton()['upperarm' + side]
        h = [sk['m'][i][3] for i in range(3)]
        arm_pit = on('chest', [h[0] - sx * 0.02, h[1] + 0.04, h[2] - 0.12])     # unter der Achsel, hinten
        out += [{'t': 'line', 'from': 'hand' + side, 'to': arm_pit, 'r': 0.012, 'color': '#2A2E37'},
                {'t': 'line', 'from': arm_pit, 'to': eye, 'r': 0.012, 'color': '#2A2E37'}]
    return out


mv('ex-forward-drag-with-press', forward_drag(),
   ('Rücken zum Schlitten (30 kg), Doppelgriff-Seil 3 m unter den Achseln nach hinten; Schrittstellung, Rumpf 30° '
    'vorgeneigt, Hände neben der Brust.',
    {'A': 'Rechter Fuß vorn, linkes Bein hinten gestreckt; Hände neben der Brust, Ellbogen hinter dem Körper.',
     'B': 'Linkes Bein schwingt vor, das rechte Bein schiebt den Körper.',
     'C': 'Schritt 60 cm vollendet, linker Fuß vorn.',
     'Cp': 'Arme nach vorn gestreckt auf Schulterhöhe, Seile gespannt.',
     'D': 'Rechtes Bein schwingt vor.', 'Ap': 'Drücken in der anderen Schrittstellung.'},
    'Rumpfneigung 30° auch beim Drücken.',
    'Füße am Boden, hinterer Fuß auf dem Ballen; Ansicht geht mit der Person mit.'),
   [['A', 'B', 7], ['B', 'C', 7], ['C', 'Cp', 12], ['Cp', 'C', 12],
    ['C', 'D', 7], ['D', 'A', 7], ['A', 'Ap', 12], ['Ap', 'A', 12]],
   {'cam': [-4.6, 1.45, 1.10], 'target': [0.0, 1.45, 0.65], 'lens': 26},
   props=fd_props(),
   soll={'A': {'rumpf': (30, 3), 'ellbogenR': (100, 3)},
         'Cp': {'rumpf': (30, 3), 'ellbogenL': (0, 5)}})


# ---------- Kettlebell (#1898, kettlebell.md): 16 kg, Kugel Ø 21 cm, Henkel Rundstahl Ø 33 mm, Fenster 19 cm ----------
KB_COLOR = '#C9A227'      # Wettkampf 16 kg gelb


def kb_rack(p, side):
    """Pose-Punkt KB<Seite> der Kugelmitte im Rack: außen am Unterarm kurz vor dem Handgelenk anliegend."""
    from lib import fk
    sx = 1 if side == 'L' else -1
    e, w = fk(p, ROOT0)['forearm' + side]
    f = _norm([w[i] - e[i] for i in range(3)])
    out = _norm([sx * 1.0 - f[0] * sx * f[0], -f[1] * sx * f[0], -f[2] * sx * f[0]])   # quer zum Unterarm nach außen
    c = [w[i] - 0.09 * f[i] + 0.11 * out[i] + (0.08 if i == 1 else 0.0) for i in range(3)]   # 8 cm zum Körper
    return dict(p, **{'KB' + side + 'x': c[0], 'KB' + side + 'y': c[1], 'KB' + side + 'z': c[2]})


def kb_rack_props(side, color=KB_COLOR):
    """Kugel am Pose-Punkt, Henkel in der Faust (Achse der Hand), Hörner zur Kugel."""
    from lib import _skeleton
    sk = _skeleton()['hand' + side]
    h = [sk['m'][i][3] for i in range(3)]
    g = [h[i] + 0.45 * (sk['tail'][i] - h[i]) for i in range(3)]
    ax = [sk['m'][i][2] for i in range(3)]
    a = on('hand' + side, [g[i] - 0.095 * ax[i] for i in range(3)])
    b = on('hand' + side, [g[i] + 0.095 * ax[i] for i in range(3)])
    return [{'t': 'ball', 'r': 0.105, 'pt': 'KB' + side, 'color': color},
            G.rohr(a, b, 0.0165, '#2A2E37'), G.rohr(a, 'p:KB' + side, 0.0165, '#2A2E37'),
            G.rohr(b, 'p:KB' + side, 0.0165, '#2A2E37')]


# ---------- #2004 Front-Rack-Tragen ----------
FR_UP = 20          # Oberarm 20° nach vorn (Ellbogen 10 cm vor dem Schultergelenk, 5 cm vor den Rippen)
FR_ELBOW = 120


def rack_arms(p):
    for side, sx in (('L', 1), ('R', -1)):
        S = joint(p, 'upperarm' + side)
        a = math.radians(FR_UP)
        e = [S[0] - sx * 0.01, S[1] - 0.29 * math.sin(a), S[2] - 0.29 * math.cos(a)]
        # Unterarm in der Ebene nach vorn oben gebeugt; Hand zur Mitte (Hände 15 cm auseinander)
        b = math.radians(FR_UP + FR_ELBOW)
        g = [sx * 0.075, e[1] - 0.317 * math.sin(b), e[2] - 0.317 * math.cos(b)]
        p = arm_exact(p, side, g, [sx * 0.25, -0.3, -1.0])
        p = kb_rack(p, side)
    return p


def front_rack():
    return walk4(0.0, 0.45, 0.900, 0.930, 0.05, 0.10, head=0, arms=rack_arms)


mv('ex-front-rack-carry', front_rack(),
   ('Zwei Kettlebells (2 × 16 kg) im Front Rack: Oberarme am Rumpf, Ellbogen 120°, Hände vor der Brust auf 138 cm, '
    '15 cm auseinander, Kugeln außen auf den Unterarmen.',
    {'A': 'Rechte Ferse setzt 45 cm vor dem linken Fuß auf, linke Ferse hebt sich.',
     'B': 'Linkes Bein schwingt 5 cm hoch vor, Becken 3 cm höher.',
     'C': 'Linke Ferse setzt auf.', 'D': 'Rechtes Bein schwingt vor.'},
    'Rack-Haltung, Rumpf senkrecht; die Hände bewegen sich nicht gegen den Brustkorb. Ansicht geht mit.',
    'Füße am Boden, beim Abdruck auf dem Ballen.'),
   [['A', 'B', 6], ['B', 'C', 7], ['C', 'D', 6], ['D', 'A', 7]] * 5,
   {'cam': [-2.3, -2.4, 1.20], 'target': [0.0, 0.0, 0.95], 'lens': 32},
   props=kb_rack_props('L') + kb_rack_props('R'),
   soll={'A': {'ellbogenR': (120, 3), 'ellbogenL': (120, 3), 'griffR': (-7.5, None, 138), 'rumpf': (0, 3)},
         'B': {'griffR': {'xyz': (None, None, 141), 'tol': 2.0}}})


# ---------- #2005 Fass laden ----------
# Fass Ø 40 cm, 55 cm hoch, 60 kg (Linie zwischen den Pose-Punkten KEGA = Deckel, KEGB = Boden). Weltkoordinaten
# hier (x, y_vorn, z); die Figur geht 5 Schritte zu 50 cm zur Plattform 3 m vor dem Start.
KG_R, KG_H = 0.20, 0.55
KG_FX = 0.18
KG_Y0 = 0.55                         # Fassmitte steht 55 cm vor den Knöcheln
KG_TILT = 60
KG_STEP = 0.50
KG_EDGE = 3.05                       # Plattformkante (vorn) vom Start


def _w(v):
    return [v[0], -v[1], v[2]]


def keg(p, top, bottom):
    t, b = _w(top), _w(bottom)
    return dict(p, KEGAx=t[0], KEGAy=t[1], KEGAz=t[2], KEGBx=b[0], KEGBy=b[1], KEGBz=b[2])


def keg_chest(p, by, hold=True):
    """Fass quer vor der Brust (Achse x), Mitte 125 cm hoch, an den Körper gezogen; Unterarme darunter."""
    S = joint(p, 'upperarmR')
    cy = -S[1] + 0.26
    c = (0.0, cy, 1.25)
    p = keg(p, (KG_H / 2, cy, 1.25), (-KG_H / 2, cy, 1.25))
    if hold:
        for side, sx in (('L', 1), ('R', -1)):
            p = arm_exact(p, side, _w((sx * 0.13, cy + 0.10, 1.25 - 0.17)), [sx * 1.0, 0.4, -0.6])
    return p, c


def keg_load():
    f0 = {'L': (KG_FX, 0.0), 'R': (-KG_FX, 0.0)}
    sq = figure((0.0, 0.0381, 0.6677), 60, 60, f0, head=35)             # Knie 90°, Hüfte 100°
    # Greifen: rechte Hand oben am Rand, linke Hand frei über dem Fass
    g0 = arm_exact(sq, 'R', _w((-0.04, KG_Y0 - 0.15, KG_H + 0.01)), [-1.0, 0.3, 0.2])
    g0 = arm_exact(g0, 'L', _w((0.10, KG_Y0 + 0.05, KG_H + 0.06)), [1.0, 0.3, 0.2])
    g0 = keg(g0, (0, KG_Y0, KG_H), (0, KG_Y0, 0.0))
    # 60° gekippt um die nahe Bodenkante: Deckel zur Person, linke Hand unter der fernen Bodenkante
    a = math.radians(KG_TILT)
    piv = KG_Y0 - KG_R
    bot = (0.0, piv + KG_R * math.cos(a), KG_R * math.sin(a))
    ax = (0.0, -math.sin(a), math.cos(a))
    top = tuple(bot[i] + KG_H * ax[i] for i in range(3))
    far = (0.03, piv + 2 * KG_R * math.cos(a) - 0.03, 2 * KG_R * math.sin(a) - 0.02)
    rim = tuple(top[i] + 0.15 * (0.0, math.cos(a), math.sin(a))[i] for i in range(3))
    g1 = arm_exact(sq, 'R', _w((-0.04, rim[1], rim[2])), [-1.0, 0.3, 0.2])
    g1 = arm_exact(g1, 'L', _w(far), [1.0, 0.3, 0.2])
    g1 = keg(g1, top, bot)
    # an der Brust: Rumpf 5° zurück, aufrecht
    up = figure((0.0, 0.03, 0.93), -5, -5, f0)
    ch, _ = keg_chest(up, 0.0)

    def walk(n, front, swing=False):
        """Nach n Schritten: Becken n·50 cm vor; front = Seite des vorderen Fußes."""
        y = n * KG_STEP
        if swing:
            p = figure((0.0, y + 0.03, 0.95), -5, -5, {})
            st = 'L' if front == 'R' else 'R'
            p = legs(p, {st: ((KG_FX if st == 'L' else -KG_FX) * 0.6, y)}, 0)
            x = (KG_FX if front == 'L' else -KG_FX) * 0.6
            p = ankle_to(p, front, [x, -y, ANKLE_Z + 0.07], pole=(0.0, -1.0, 0.0))
            p['foot' + front] = dir_to('foot' + front, foot_dir(0.0, out=0.0, down=0))
        else:
            back = 'L' if front == 'R' else 'R'
            p = figure((0.0, y + 0.03, 0.91), -5, -5, {})
            p = legs(p, {front: ((KG_FX if front == 'L' else -KG_FX) * 0.6, y + 0.25)}, 0)
            p = legs(p, {back: ((KG_FX if back == 'L' else -KG_FX) * 0.6, y - 0.25)}, 20)
        return keg_chest(p, y)[0]
    w = {}
    for n in range(5):
        side = 'R' if n % 2 == 0 else 'L'
        w['W%d' % n] = walk(n + 0.5, side)            # Fuß vorn aufgesetzt (n + 1 Schritte)
        w['M%d' % n] = walk(n, side, swing=True)      # Mitte: Standfuß unter dem Becken, Schwungbein
    yb = 5 * KG_STEP
    fe = {'L': (KG_FX, yb), 'R': (-KG_FX, yb)}
    dip, _ = keg_chest(figure((0.0, yb + 0.05, 0.918), -5, -5, fe), yb)         # Knie 20°
    push = figure((0.0, yb + 0.10, 1.03), -8, -8, fe, heel=35)
    ky = KG_EDGE + 0.12
    push = keg(push, (KG_H / 2, ky, 1.44), (-KG_H / 2, ky, 1.44))
    for side, sx in (('L', 1), ('R', -1)):
        push = arm_exact(push, side, _w((sx * 0.14, ky - 0.15, 1.40)), [sx * 1.0, 0.3, -0.6])
    land = figure((0.0, yb + 0.03, 0.93), 0, 0, fe)
    from lib import arm
    land.update(arm(2, 2, 2))
    land = keg(land, (KG_H / 2, KG_EDGE + 0.30, 1.40), (-KG_H / 2, KG_EDGE + 0.30, 1.40))
    from lib import _skeleton
    from ablauf_lib import turn
    turn_ = turn(dict(land), [k for k in _skeleton() if k in land or k in ('root',)], 179)
    turn_ = dict(turn_, KEGAx=land['KEGAx'], KEGAy=land['KEGAy'], KEGAz=land['KEGAz'], KEGBx=land['KEGBx'],
                 KEGBy=land['KEGBy'], KEGBz=land['KEGBz'])
    return dict(w, G0=g0, G1=g1, CH=ch, DIP=dip, PUSH=push, LAND=land, TURN=turn_)


def keg_props():
    return [{'t': 'line', 'from': 'p:KEGA', 'to': 'p:KEGB', 'r': KG_R, 'color': '#8C96A6', 'metal': 0.7},
            G.quader(-0.30, 0.30, -(KG_EDGE + 0.60), -KG_EDGE, 0.0, 1.20, '#5E5A52')]


_KG = keg_load()
_KG_WALK = []
for _n in range(5):
    _KG_WALK += [['W%d' % (_n - 1) if _n else 'CH', 'M%d' % _n, 5], ['M%d' % _n, 'W%d' % _n, 5 if _n < 4 else 4]]
mv('ex-keg-load', _KG,
   ('Fass (Ø 40 cm, 55 cm, 60 kg) steht 55 cm vor den Knöcheln, Füße schulterbreit; Plattform 120 cm hoch 3 m vor dem '
    'Start.',
    {'G0': 'Knie 90°, Hüfte 100°, Rücken gerade; rechte Hand am oberen Rand.',
     'G1': 'Fass 60° zur Person auf die Kante gekippt, linke Hand unter der fernen Bodenkante.',
     'CH': 'Aufgerichtet, Fass quer vor der Brust (Mitte 125 cm), Unterarme darunter, Rumpf 5° zurück.',
     'M0': 'Schritte je 50 cm zur Plattform.', 'W0': 'Rechter Fuß vorn.',
     'DIP': 'An der Plattform: Knie beugen 20°.',
     'PUSH': 'Hüfte, Knie und Sprunggelenke strecken (Zehenspitzen), das Fass geht nach vorn oben über die Kante.',
     'LAND': 'Fass liegt auf der Plattform (Mitte 140 cm), Arme lösen sich.', 'TURN': 'Umdrehen.'},
    'Rücken beim Anheben gerade, Fass am Körper.',
    'Füße am Boden, beim Laden auf den Zehenspitzen.'),
   [['G0', 'G0', 4], ['G0', 'G1', 20], ['G1', 'CH', 29]] + _KG_WALK +
   [['W4', 'DIP', 10], ['DIP', 'PUSH', 8], ['PUSH', 'LAND', 6], ['LAND', 'TURN', 19]],
   {'cam': [-5.4, -1.75, 1.20], 'target': [0.0, -1.75, 0.80], 'lens': 26},
   props=keg_props(),
   soll={'G0': {'knieR': (90, 3), 'huefteR': (100, 3)},
         'CH': {'rumpf': (-5, 3)},
         'DIP': {'knieR': (20, 4), 'knieL': (20, 4)}})


# ---------- #2006 Farmer's Walk mit Kettlebells ----------
KF_DROP = 0.21        # Kugelmitte unter der Griffmitte: Fenster 9 cm + Radius 10,5 + halber Henkel


def kb_hang(arms):
    def f(p):
        p = arms(p)
        for side in 'LR':
            g = _grip(p, side)
            p = dict(p, **{'KB' + side + 'x': g[0], 'KB' + side + 'y': g[1], 'KB' + side + 'z': g[2] - KF_DROP})
        return p
    return f


def kb_farmer():
    return walk4(0.0, 0.50, 0.893, 0.932, 0.05, 0.10, head=0, arms=kb_hang(farmer_arms(0.28, 0.80)))


mv('ex-kettlebell-farmers-walk', kb_farmer(),
   ('Aufrecht, je Hand eine Kettlebell (2 × 24 kg) am Henkel, Kugel hängt neben dem Oberschenkel.',
    {'A': 'Rechte Ferse setzt 50 cm vor dem linken Fuß auf, linke Ferse hebt sich.',
     'B': 'Linkes Bein schwingt 5 cm hoch vor.', 'C': 'Linke Ferse setzt auf.', 'D': 'Rechtes Bein schwingt vor.'},
    'Rumpf, Schultern und Arme ruhig, die Kettlebells schwingen nicht. Ansicht geht mit.',
    'Füße am Boden, beim Abdruck auf dem Ballen.'),
   [['A', 'B', 6], ['B', 'C', 7], ['C', 'D', 6], ['D', 'A', 7]] * 5,
   {'cam': [-2.3, -2.4, 1.00], 'target': [0.0, 0.0, 0.70], 'lens': 32},
   props=kb_rack_props('L', '#2F6B3A') + kb_rack_props('R', '#2F6B3A'),
   soll={'A': {'becken': (None, None, 89)}, 'B': {'becken': (None, None, 93)}})


# ---------- #2007 Überkopf-Tragen ----------
OH_TWIST = {0: -38, 1: -54}       # Unterarm so gedreht, dass die Hantel längs zur Gehrichtung liegt


def _arm_len(side):
    return _blen('upperarm' + side) + _blen('forearm' + side) + 0.45 * _blen('hand' + side)


def oh_arms(press, twist=None):
    """Rechter Arm: press 0 = Hantel an der Schulter (Griff auf Schulterhöhe, Neutralgriff), 1 = senkrecht über dem
    Schultergelenk; linker Arm hängt 15° abgespreizt."""
    tw = OH_TWIST[press] if twist is None else twist

    def f(p):
        S = joint(p, 'upperarmR')
        if press:
            p = arm_exact(p, 'R', [S[0], S[1], S[2] + _arm_len('R') - 1e-4], [-1.0, 0.0, 0.0])
        else:
            p = arm_exact(p, 'R', [S[0] - 0.02, S[1] - 0.07, S[2] + 0.02], [-0.3, -0.6, -1.0])
        p = twist_arms(p, tw, 'R')
        L = joint(p, 'upperarmL')
        a = math.radians(15)
        p = arm_exact(p, 'L', [L[0] + 0.607 * math.sin(a), L[1], L[2] - 0.607 * math.cos(a)], [0.3, 1.0, 0.0])
        return p
    return f


def overhead_carry():
    f0 = {'L': (0.10, 0.0), 'R': (-0.10, 0.0)}
    u = figure((0.0, 0.0, 0.935), 0, 0, f0, head=0)
    w = walk4(0.0, 0.45, 0.900, 0.930, 0.05, 0.10, head=0, arms=oh_arms(1))
    return dict(w, R=oh_arms(0)(u), O=oh_arms(1)(u))


mv('ex-overhead-carry', overhead_carry(),
   ('Aufrecht, Füße hüftbreit, Kurzhantel (15 kg) mit der rechten Hand auf der Schulter (Neutralgriff).',
    {'R': 'Hantel an der rechten Schulter, Griff auf Schulterhöhe.',
     'O': 'In 1 s über Kopf gedrückt: Arm senkrecht, Ellbogen 0°, Griffmitte über dem Schultergelenk (205 cm), '
          'linker Arm hängt 15° abgespreizt.',
     'A': 'Rechte Ferse setzt 45 cm vor dem linken Fuß auf, linke Ferse hebt sich.',
     'B': 'Linkes Bein schwingt 5 cm hoch vor.', 'C': 'Linke Ferse setzt auf.', 'D': 'Rechtes Bein schwingt vor.'},
    'Arm senkrecht über der Schulter, Rumpf ohne Seitneigung. Ansicht geht mit.',
    'Füße am Boden, beim Abdruck auf dem Ballen.'),
   [['R', 'R', 6], ['R', 'O', 24], ['O', 'A', 6]] + [['A', 'B', 6], ['B', 'C', 7], ['C', 'D', 6], ['D', 'A', 7]] * 4,
   {'cam': [-1.6, -2.8, 1.40], 'target': [0.0, 0.0, 1.10], 'lens': 30},
   props=db_in_hand('R', total=0.35, head=0.105, r_head=0.0575, r_grip=0.0165),
   soll={'O': {'ellbogenR': (0, 3), 'griffR': (None, None, 205)},
         'A': {'ellbogenR': (0, 3), 'becken': (None, None, 90)}})


# ---------- #2008 Scheiben-Kneifgriff halten ----------
# Zwei 10-kg-Scheiben (Ø 33 cm, zusammen 5 cm) senkrecht neben dem rechten Oberschenkel, Flächen parallel zu ihm.
# Handfläche zum Körper: vier Finger außen, Daumen innen zwischen Scheiben und Oberschenkel; Fingerspitzen 6 cm unter
# dem oberen Rand. Am Boden stehen die Scheiben auf dem Rand neben dem rechten Fuß.
PP_R = 0.165
PP_X = 0.265          # Handachse 26,5 cm rechts der Mitte (Scheiben 3 cm neben dem Oberschenkel)
PP_IN = 0.04          # Scheibenmitte 4 cm innen von der Handachse (Finger 1,5 cm, halbe Dicke 2,5 cm)


def pinch_arms(twist=None):
    def f(p):
        for side, sx in (('L', 1), ('R', -1)):
            S = joint(p, 'upperarm' + side)
            x = PP_X if side == 'R' else 0.20
            d = _norm([sx * x - S[0], 0.0, -0.6])
            r = _arm_len(side) - 1e-4
            p = arm_exact(p, side, [S[i] + r * d[i] for i in range(3)], [sx * 0.2, 1.0, 0.0])
            p = twist_arms(p, PP_TWIST[side] if twist is None else twist, side)
        return p
    return f


PP_TWIST = {'L': 0, 'R': 0}


def plates(p, slip=0.0):
    from lib import fk
    t = fk(p, ROOT0)['handR'][1]
    c = [t[0] + PP_IN, t[1], t[2] - (PP_R - 0.06) - slip]
    p = dict(p)
    for k, dx in (('PLA', -0.025), ('PLM', 0.0), ('PLB', 0.025)):
        p.update({k + 'x': c[0] + dx, k + 'y': c[1], k + 'z': c[2]})
    return p


def pinch_pose(hz, lean, hy, slip=0.0):
    f0 = {'L': (0.10, 0.0), 'R': (-0.10, 0.0)}
    return plates(pinch_arms()(figure((0.0, hy, hz), lean, lean, f0, head=lean - 15 if lean else 0)), slip)


def pinch_floor(lean, hy, solve=False):
    """Hüfthöhe, bei der die Scheiben (gestreckter Arm) auf dem Boden stehen."""
    if not solve:
        return PP_FLOOR_Z
    lo, hi = 0.40, 0.90
    for _ in range(30):
        m = (lo + hi) / 2
        if pinch_pose(m, lean, hy)['PLMz'] > PP_R:
            hi = m
        else:
            lo = m
    return (lo + hi) / 2


PP_LEAN, PP_HY = 45, -0.25
PP_FLOOR_Z = 0.6226       # pinch_floor(PP_LEAN, PP_HY, solve=True)


def plate_pinch():
    zs = pinch_floor(PP_LEAN, PP_HY)
    return {'S': pinch_pose(zs, PP_LEAN, PP_HY),
            'M': pinch_pose((zs + 0.935) / 2, PP_LEAN / 2, PP_HY / 2),
            'U': pinch_pose(0.935, 0, 0.0),
            'H': pinch_pose(0.935, 0, 0.0, slip=0.01)}


def plate_props():
    return [{'t': 'line', 'from': 'p:PLA', 'to': 'p:PLM', 'r': PP_R, 'color': '#1E2128', 'metal': 0.4},
            {'t': 'line', 'from': 'p:PLM', 'to': 'p:PLB', 'r': PP_R, 'color': '#2A2E37', 'metal': 0.4}]


mv('ex-plate-pinch-hold', plate_pinch(),
   ('Zwei 10-kg-Stahlscheiben (Ø 33 cm, zusammen 5 cm) stehen aneinander auf dem Rand neben dem rechten Fuß, glatte '
    'Seiten außen.',
    {'S': 'Aufnehmen: Knie 90°, Hüfte 112°, Rücken gerade 46° vor; rechte Hand fasst die Scheiben oben am Rand, '
          'Finger außen, Daumen innen, Fingerspitzen 6 cm unter dem Rand.',
     'M': 'Aufrichten mit gestrecktem Arm.',
     'U': 'Halten: aufrecht, rechter Arm hängt gestreckt, Scheiben senkrecht 3 cm neben dem Oberschenkel, Mitte 65 cm.',
     'H': 'Gegen Ende rutschen die Scheiben 1 cm nach unten.'},
    'Arm gestreckt, Schulter tief, Rumpf senkrecht; außer dem Rutschen keine Bewegung.',
    'Füße flach am Boden.'),
   [['S', 'S', 3], ['S', 'M', 18], ['M', 'U', 18], ['U', 'H', 72], ['H', 'M', 15], ['M', 'S', 15], ['S', 'S', 3]],
   {'cam': [-1.9, -1.6, 0.80], 'target': [-0.1, 0.0, 0.62], 'lens': 32},
   props=plate_props(),
   soll={'S': {'knieR': (90, 4), 'huefteR': (112, 4), 'rumpf': (46, 3), 'ellbogenR': (0, 4)},
         'U': {'ellbogenR': (0, 4), 'rumpf': (0, 3)}})


# ---------- #2009 Power Stairs ----------
# Rücken zur Treppe; Kiste 40 × 30 × 30 cm (80 kg) mit zwei Längsgriffen oben zwischen den Füßen. Stufen 45 cm hoch,
# 40 cm tief, Vorderkante der ersten 25 cm hinter dem Sprunggelenk. Die Person bewegt sich in der Welt (feste Kamera).
PS_FX = 0.30
PS_OUT = math.tan(math.radians(30)) / PS_FX      # Fußspitzen 30° außen
PS_STEP_H, PS_STEP_D, PS_EDGE = 0.45, 0.40, 0.25
PS_BOX = (0.20, 0.15, 0.30)                      # halbe Breite, halbe Tiefe, Höhe
PS_HANDLE = 0.02                                 # Griffe 2 cm über der Oberseite, 8 cm links und rechts der Mitte


def ps_legs(p, feet, level=0.0, heel=0.0):
    for side, (x, yv) in feet.items():
        a = math.radians(FUSS0 + heel)
        lift = 0.173 * (math.sin(a) - math.sin(math.radians(FUSS0)))
        p = ankle_to(p, side, [x, -yv, level + ANKLE_Z + lift], pole=(x * 2.2, -1.0, 0.0))
        p['foot' + side] = dir_to('foot' + side, foot_dir(x, out=PS_OUT, down=FUSS0 + heel))
    return p


def ps_box(p, c):
    """Kiste mit Mitte c = (x, y_vorn, z) als Pose-Punkte BOX, Griffe GLA/GLB/GRA/GRB (links, rechts; vorn, hinten)."""
    top = c[2] + PS_BOX[2] / 2 + PS_HANDLE
    p = dict(p, BOXx=c[0], BOXy=-c[1], BOXz=c[2])
    for k, sx in (('L', 1), ('R', -1)):
        for e, dy in (('A', 0.08), ('B', -0.08)):
            p.update({'G%s%sx' % (k, e): c[0] + sx * 0.08, 'G%s%sy' % (k, e): -(c[1] + dy), 'G%s%sz' % (k, e): top})
    return p


def ps_grip(p, c, twist=None):
    top = c[2] + PS_BOX[2] / 2 + PS_HANDLE
    for side, sx in (('L', 1), ('R', -1)):
        p = arm_exact(p, side, [c[0] + sx * 0.08, -c[1], top], [sx * 0.6, -0.3, 0.0])
        p = twist_arms(p, PS_TWIST if twist is None else twist, side)
    return ps_box(p, c)


PS_TWIST = 0


def ps_pose(hip, lean, feet, level=0.0, box=None, head=None, heel=0.0):
    p = figure(hip, lean, lean, {}, head=head)
    p = ps_legs(p, feet, level, heel)
    return p


def ps_hang(p):
    for side, sx in (('L', 1), ('R', -1)):
        S = joint(p, 'upperarm' + side)
        r = _arm_len(side) - 1e-4
        d = _norm([sx * 0.06, 0.0, -1.0])
        p = arm_exact(p, side, [S[i] + r * d[i] for i in range(3)], [sx * 0.2, 1.0, 0.0])
    return p


def ps_reach(p, c):
    """Arme gestreckt Richtung der Griffe einer Kiste bei c; die Kiste hängt dort, wo die Hände ankommen."""
    top = c[2] + PS_BOX[2] / 2 + PS_HANDLE
    g = []
    for side, sx in (('L', 1), ('R', -1)):
        S = joint(p, 'upperarm' + side)
        d = _norm([c[0] + sx * 0.08 - S[0], -c[1] - S[1], top - S[2]])
        r = _arm_len(side) - 1e-4
        p = twist_arms(arm_exact(p, side, [S[i] + r * d[i] for i in range(3)], [sx * 0.6, -0.3, 0.0]), PS_TWIST, side)
        g.append(_grip(p, side))
    m = [(g[0][i] + g[1][i]) / 2 for i in range(3)]
    return ps_box(p, (0.0, -m[1], m[2] - PS_HANDLE - PS_BOX[2] / 2))


def power_stairs():
    F0 = {'L': (PS_FX, 0.0), 'R': (-PS_FX, 0.0)}

    def box_c(y, z, lvl=0.0):
        return (0.0, y, z + lvl)

    def phase(dy, lvl, nxt):
        """Aufnehmen und Hochschwingen auf die Stufe nxt (Oberkante), Person auf Höhe lvl, Sprunggelenke bei dy."""
        F = {'L': (PS_FX, dy), 'R': (-PS_FX, dy)}
        s = ps_grip(ps_pose((0.0, dy - 0.12, lvl + 0.498), 30, F, lvl), box_c(dy, PS_BOX[2] / 2, lvl))
        m1 = ps_reach(ps_pose((0.0, dy + 0.08, lvl + 0.72), 10, F, lvl, head=0), box_c(dy - 0.02, 0.32, lvl))
        m2 = ps_grip(ps_pose((0.0, dy + 0.17, lvl + 0.88), -20, F, lvl, head=-5), box_c(dy - 0.10, 0.62, lvl))
        tt = ps_grip(ps_pose((0.0, dy - 0.13, lvl + 0.88), -20, F, lvl, head=-5),
                     box_c(dy - PS_EDGE - PS_BOX[1], nxt + PS_BOX[2] / 2))
        return s, m1, m2, tt

    s, m1, m2, tt = phase(0.0, 0.0, PS_STEP_H)
    b1 = box_c(-PS_EDGE - PS_BOX[1], PS_STEP_H + PS_BOX[2] / 2)
    y1 = b1[1]
    u = ps_box(ps_hang(ps_pose((0.0, -0.05, 0.935), 0, F0, head=0)), b1)
    c1 = ps_pose((0.0, -0.06, 0.95), 15, {'L': (PS_FX, 0.0), 'R': (-PS_FX, y1)}, head=5)
    c1 = ps_legs(c1, {'R': (-PS_FX, y1)}, PS_STEP_H)
    c1 = ps_box(ps_hang(c1), b1)
    c2 = ps_pose((0.0, y1 + 0.08, PS_STEP_H + 0.86), 15, {'R': (-PS_FX, y1)}, PS_STEP_H, head=5)
    c2 = ankle_to(c2, 'L', [PS_FX, -(y1 + 0.18), PS_STEP_H + 0.20], pole=(0.0, -1.0, 0.0))
    c2['footL'] = dir_to('footL', foot_dir(PS_FX, out=PS_OUT, down=0))
    c2 = ps_box(ps_hang(c2), b1)
    c3 = ps_box(ps_hang(ps_pose((0.0, y1 - 0.05, PS_STEP_H + 0.935), 0,
                                {'L': (PS_FX, y1), 'R': (-PS_FX, y1)}, PS_STEP_H, head=0)), b1)
    s1, n1, n2, t1 = phase(y1, PS_STEP_H, 2 * PS_STEP_H)
    return {'S': s, 'M1': m1, 'M2': m2, 'T': tt, 'U': u, 'C1': c1, 'C2': c2, 'C3': c3,
            'S1': s1, 'N1': n1, 'N2': n2, 'T1': t1}


def ps_props():
    out = []
    for i in range(3):
        y0 = PS_EDGE + i * PS_STEP_D
        out.append(G.quader(-0.55, 0.55, y0, y0 + PS_STEP_D, 0.0, (i + 1) * PS_STEP_H, '#C8A97E'))
    out.append({'t': 'box', 'loc': [0.0, 0.0, 0.0], 'scale': list(PS_BOX[:2]) + [PS_BOX[2] / 2], 'pt': 'BOX',
                'color': '#2A2E37', 'rot': 0})
    for k in 'LR':
        out.append({'t': 'line', 'from': 'p:G%sA' % k, 'to': 'p:G%sB' % k, 'r': 0.017, 'color': '#8A8F99', 'metal': 1.0})
    return out


mv('ex-power-stairs', power_stairs(),
   ('Rücken zur Treppe (Stufen 45 cm hoch, 40 cm tief, erste Vorderkante 25 cm hinter den Sprunggelenken); Kiste '
    '40 × 30 × 30 cm (80 kg) mit zwei Längsgriffen zwischen den Füßen (Fußmitten 60 cm, Spitzen 30° außen).',
    {'S': 'Knie 110°, Hüfte 103°, Rücken gerade 30° vor, Kopf und Brust hoch, Arme gestreckt an den Griffen.',
     'M1': 'Knie und Hüfte strecken, die Kiste schwingt zwischen den Beinen nach hinten oben.',
     'M2': 'Hüfte nach vorn, Rumpf 20° zurück; die Kiste ist über der Stufenkante.',
     'T': 'Kiste landet auf der ersten Stufe (Unterkante 45 cm, 25 cm hinter den Sprunggelenken); Knie stoßen mit '
          '(24°).',
     'U': 'Loslassen, aufrichten.',
     'C1': 'Rechter Fuß rückwärts auf die Stufe neben der Kiste (Knie 90°).',
     'C2': 'Hochdrücken, linker Fuß folgt.', 'C3': 'Beide Füße auf der Stufe, Kiste zwischen den Füßen.',
     'S1': 'Von der neuen Höhe aus wieder fassen.', 'T1': 'Kiste landet auf der zweiten Stufe.'},
    'Rücken gerade, Arme gestreckt beim Schwingen.',
    'Füße flach auf Boden bzw. Stufe.'),
   [['S', 'S', 12], ['S', 'M1', 8], ['M1', 'M2', 8], ['M2', 'T', 8], ['T', 'U', 6], ['U', 'C1', 10],
    ['C1', 'C2', 10], ['C2', 'C3', 10], ['C3', 'S1', 10], ['S1', 'N1', 5], ['N1', 'N2', 5], ['N2', 'T1', 4],
    ['T1', 'T1', 12]],
   {'cam': [-4.4, 0.2, 1.20], 'target': [0.0, 0.5, 0.95], 'lens': 36},
   props=ps_props(),
   soll={'S': {'knieR': (110, 3), 'huefteR': (103, 4), 'rumpf': (30, 3), 'ellbogenR': (0, 4)},
         'T': {'rumpf': (-20, 3), 'ellbogenR': (0, 4)},
         'C1': {'knieR': (90, 5)}})


# ---------- #2010 Schlitten rückwärts ziehen (Kniestrecker) ----------
# Wie #1998 mit mitgeführter Ansicht, aber immer auf den Fußballen (Fersen 2 cm hoch), Rumpf 10° zurück, Becken tiefer;
# das vordere Knie streckt sich je halben Doppelschritt von 50° auf 20°, der hintere Fuß setzt 30 cm dahinter auf.
RS_FX = 0.10
RS_STEP = 0.30
RS_HEEL = 8                           # Ferse um den Ballen gedreht: 2 cm hoch
RS_HAND_Z = 0.80


def rs_arms(p):
    for side, sx in (('L', 1), ('R', -1)):
        S = joint(p, 'upperarm' + side)
        r = _arm_len(side) - 1e-4
        dx, dz = sx * 0.12 - S[0], RS_HAND_Z - S[2]
        dy = math.sqrt(r * r - dx * dx - dz * dz)
        p = arm_exact(p, side, [S[0] + dx, S[1] - dy, RS_HAND_Z], [sx * 0.6, 0.3, -1.0])
    return p


def rs_pose(h, feet, swing=None):
    p = figure((0.0, 0.0, h), -10, -10, {}, 0, head=0)
    for side, yv in feet.items():
        p = legs(p, {side: (RS_FX if side == 'L' else -RS_FX, yv)}, RS_HEEL)
    if swing:
        side, yv, up = swing
        x = RS_FX if side == 'L' else -RS_FX
        p = ankle_to(p, side, [x, -yv, ANKLE_Z + up], pole=(0.0, -1.0, 0.0))
        p['foot' + side] = dir_to('foot' + side, foot_dir(0.0, out=0.0, down=-10))
    return rs_arms(p)


def rs_foot(h, side, knee, sign):
    import messung
    lo, hi = 0.0, 0.6
    for _ in range(30):
        y = (lo + hi) / 2
        k = messung.winkel(rs_pose(h, {side: sign * y}), ROOT0)[0]['knie' + side]
        lo, hi = (lo, y) if k < knee else (y, hi)
    return sign * y
RS_H, RS_F50, RS_F20 = 0.80, 0.345, 0.474      # rs_foot(0.80, 'L', 50, 1) bzw. 20°


def reverse_sled():
    a, k, b = RS_F50, RS_F20 - RS_F50, RS_F50 - RS_STEP
    out = {}
    for n, (fr, bk) in (('A', ('L', 'R')), ('C', ('R', 'L'))):
        out[n] = rs_pose(RS_H, {fr: a, bk: b})
        out[n + 'p'] = rs_pose(RS_H, {fr: a + k, bk: b + k})
        out[n + 'w'] = rs_pose(RS_H, {bk: b + k + 0.09}, (fr, b + k + 0.05, 0.06))
    return out


RS_SLED = 2.5      # Gurte 2,5 m


def rs_props(poses):
    from lib import fk
    hy = -_grip(poses['A'], 'L')[1]
    eye = G.schlitten_oese(hy + RS_SLED)
    return G.schlitten(hy + RS_SLED) + [{'t': 'line', 'from': h, 'to': eye, 'r': 0.012, 'color': '#2A2E37'}
                                        for h in ('handL', 'handR')]


_RS = reverse_sled()
mv('ex-reverse-sled-drag', _RS,
   ('Gesicht zum Schlitten (40 kg), Zuggurte 2,5 m, Hände an den Griffen auf 80 cm, Arme gestreckt, Rumpf 10° '
    'zurückgelehnt, auf den Fußballen (Fersen 2 cm hoch).',
    {'A': 'Rechter Fuß hat 30 cm hinter dem linken aufgesetzt; linkes Knie 50°, Hüfte 40°, Becken 80 cm.',
     'Ap': 'Linkes Knie streckt auf 20°, Körper und Schlitten gehen zurück.',
     'Aw': 'Linker Fuß schwingt nach hinten.', 'C': 'Linker Fuß setzt 30 cm hinter dem rechten auf.',
     'Cp': 'Rechtes Knie streckt auf 20°.', 'Cw': 'Rechter Fuß schwingt nach hinten.'},
    'Arme gestreckt, Rumpf; Becken auf gleicher Höhe.',
    'Nur die Fußballen am Boden; Ansicht geht mit der Person mit.'),
   [['A', 'Ap', 4], ['Ap', 'Aw', 3], ['Aw', 'C', 3], ['C', 'Cp', 4], ['Cp', 'Cw', 3], ['Cw', 'A', 3]] * 7,
   {'cam': [-4.6, -1.45, 0.90], 'target': [0.0, -1.45, 0.60], 'lens': 26},
   props=rs_props(_RS),
   soll={'A': {'knieL': (50, 3), 'huefteL': (40, 3), 'rumpf': (-10, 3), 'becken': (None, None, 80)},
         'Ap': {'knieL': (20, 3)}, 'C': {'knieR': (50, 3)}, 'Cp': {'knieR': (20, 3)}})


# ---------- #2011 Rickshaw Carry ----------
# Rahmen 200 × 60 cm: Griffstangen seitlich (x ±30 cm) an der Person, Rahmen 2 m nach hinten bis zur Achse mit zwei
# Rädern (r 25 cm) und der Last (100 kg) hinten. Die Griffe heben den Rahmen um die Achse. Gehen mit mitgeführter
# Ansicht (Rahmen bleibt bei der Person, Räder stehen im Bild).
RK_X = 0.30
RK_AXLE = -1.70                       # Achse 1,7 m hinter den Griffen (y_vorn)
RK_R = 0.25
RK_TWIST = {'L': 0, 'R': 0}


def rk_arms(z, y=0.0, straight=False):
    def f(p):
        for side, sx in (('L', 1), ('R', -1)):
            S = joint(p, 'upperarm' + side)
            t = [sx * RK_X, -y, z]
            if straight:   # Arm ganz gestreckt: Griff dort, wo die Hand ankommt (Höhe folgt der Schulter)
                r = _arm_len(side) - 1e-4
                dx, dy = t[0] - S[0], t[1] - S[1]
                t = [t[0], t[1], S[2] - math.sqrt(r * r - dx * dx - dy * dy)]
            p = arm_exact(p, side, t, [sx * 0.6, 0.3, 0.0])
            p = twist_arms(p, RK_TWIST[side], side)
        g = _grip(p, 'R')
        return rk_frame(p, g[2], -g[1])
    return f


def rk_frame(p, hz, hy):
    """Rahmen als Pose-Punkte: vorn (an den Griffen, y_vorn hy + 0,30) bis zur Achse, gerade durch den Griff."""
    p = dict(p)
    ay, az = RK_AXLE + hy, RK_R
    k = (hz - az) / (hy - ay)
    for n, yv in (('F', hy + 0.30), ('A', ay)):
        z = az + k * (yv - ay)
        for side, sx in (('L', 1), ('R', -1)):
            p.update({'RK%s%sx' % (n, side): sx * RK_X, 'RK%s%sy' % (n, side): -yv, 'RK%s%sz' % (n, side): z})
    return p


RK_S = (0.30, 45, 0.5057)         # Aufnehmen: Becken 30 cm hinter den Knöcheln, Rumpf 45°, Hüfthöhe für gestreckte Arme


def rickshaw():
    f0 = {'L': (0.10, 0.0), 'R': (-0.10, 0.0)}
    hold = rk_arms(0.0, straight=True)
    s = rk_arms(0.25)(figure((0.0, -RK_S[0], RK_S[2]), RK_S[1], RK_S[1], f0, head=25))
    u = hold(figure((0.0, 0.0, 0.935), 0, 0, f0, head=0))
    w = walk4(0.0, 0.50, 0.893, 0.932, 0.05, 0.10, head=0, arms=hold)
    return dict(w, S=s, U=u)


def rk_props():
    out = []
    for n in 'LR':
        out.append({'t': 'line', 'from': 'p:RKF' + n, 'to': 'p:RKA' + n, 'r': 0.02, 'color': '#2A2E37', 'metal': 0.6})
    out.append({'t': 'line', 'from': 'p:RKAL', 'to': 'p:RKAR', 'r': 0.025, 'color': '#2A2E37', 'metal': 0.6})
    ay = -RK_AXLE
    for sx in (1, -1):
        out.append(G.rohr([sx * 0.36, ay, RK_R], [sx * 0.42, ay, RK_R], RK_R, '#1A1C22'))
        out.append(G.rohr([sx * 0.30, ay, RK_R], [sx * 0.62, ay, RK_R], 0.02, '#8A8F99', 0.8))
        out.append(G.rohr([sx * 0.45, ay, RK_R], [sx * 0.55, ay, RK_R], 0.225, '#2A2E37'))
    return out


mv('ex-rickshaw-carry', rickshaw(),
   ('Rickshaw (Rahmen 200 × 60 cm, Griffstangen seitlich 25 cm hoch, hinten Achse mit zwei Rädern und 100 kg Last); '
    'Füße hüftbreit zwischen den Griffen, Griffe neben den Knöcheln.',
    {'S': 'Knie 103°, Hüfte 128°, Rücken gerade 45°, Arme gestreckt, Neutralgriff, Blick 2 m nach vorn.',
     'U': 'In 1 s aufgerichtet, Griffe auf 85 cm, Arme gestreckt.',
     'A': 'Rechte Ferse setzt 50 cm vor dem linken Fuß auf.', 'B': 'Linkes Bein schwingt vor.',
     'C': 'Linke Ferse setzt auf.', 'D': 'Rechtes Bein schwingt vor.'},
    'Rücken gerade, Arme gestreckt; der Rahmen geht mit (Ansicht geht mit), am Ende absetzen.',
    'Füße am Boden, beim Abdruck auf dem Ballen.'),
   [['S', 'S', 3], ['S', 'U', 24], ['U', 'A', 6]] + [['A', 'B', 5], ['B', 'C', 6], ['C', 'D', 5], ['D', 'A', 6]] * 3 +
   [['A', 'U', 6], ['U', 'S', 24], ['S', 'S', 3]],
   {'cam': [-2.6, -2.2, 1.00], 'target': [0.0, 0.4, 0.55], 'lens': 28},
   props=rk_props(),
   soll={'S': {'knieR': (103, 3), 'huefteR': (128, 4), 'rumpf': (45, 3), 'griffR': (-30, 0, 25)},
         'U': {'griffR': (-30, 0, 85)}})


# ---------- #2012 Sandsack tragen ----------
# Sack Ø 40 cm, 70 cm lang (Linie zwischen den Pose-Punkten SBA/SBB, Achse quer). Aufnehmen vom Boden, auf die
# Oberschenkel rollen, an die Brust; dann gehen mit mitgeführter Ansicht.
SB_R, SB_L = 0.20, 0.70
SB_Y0 = 0.39                          # liegt quer 2 cm vor den Fußspitzen (Mitte 39 cm vor den Knöcheln)
SB_FX = 0.17                          # Füße schulterbreit
SB_CH = 1.28
SB_HIP = (0.905, 0.920)             # Becken beim Aufsetzen bzw. über dem Standbein (Knie 15°)


def sandbag(p, c):
    a, b = _w((SB_L / 2, c[1], c[2])), _w((-SB_L / 2, c[1], c[2]))
    return dict(p, SBAx=a[0], SBAy=a[1], SBAz=a[2], SBBx=b[0], SBBy=b[1], SBBz=b[2])


def sb_hug(p, c, under=0.03, fwd=0.02, pole=(1.0, 0.3, -0.6)):
    """Unterarme unter dem Sack gekreuzt: linke Hand rechts, rechte Hand links."""
    for side, sx in (('L', 1), ('R', -1)):
        p = arm_exact(p, side, _w((-sx * 0.10, c[1] + fwd, c[2] - SB_R - under)), [sx * pole[0], pole[1], pole[2]])
    return sandbag(p, c)


def sb_chest(p):
    S = joint(p, 'upperarmR')
    return sb_hug(p, (0.0, -S[1] + 0.27, SB_CH))


def sandbag_carry():
    f0 = {'L': (SB_FX, 0.0), 'R': (-SB_FX, 0.0)}
    s = figure((0.0, -0.05, 0.418), 40, 55, f0, head=35)
    for side, sx in (('L', 1), ('R', -1)):
        S = joint(s, 'upperarm' + side)
        t = _w((sx * 0.12, SB_Y0 + 0.10, 0.15))
        d = _norm([t[i] - S[i] for i in range(3)])
        s = arm_exact(s, side, [S[i] + 0.60 * d[i] for i in range(3)], [sx * 1.0, 0.0, -0.3])
    s = sandbag(s, (0.0, SB_Y0, SB_R))
    lap = figure((0.0, -0.05, 0.66), 25, 35, f0, head=10)
    from lib import fk
    k = fk(lap, ROOT0)['thighR'][1]
    lap = sb_hug(lap, (0.0, -k[1] - 0.04, k[2] + 0.20), under=0.0, fwd=0.06)
    ch = sb_chest(figure((0.0, 0.0, SB_HIP[1]), -3, -3, f0, head=-5))
    w = walk4(0.0, 0.40, SB_HIP[0], SB_HIP[1], 0.04, 0.125, lean=-3, head=-5, arms=sb_chest)
    return dict(w, S=s, L=lap, CH=ch)


def sb_props():
    return [{'t': 'line', 'from': 'p:SBA', 'to': 'p:SBB', 'r': SB_R, 'color': '#7A6A4C'}]


mv('ex-sandbag-carry', sandbag_carry(),
   ('Sandsack (60 kg, Ø 40 cm, 70 cm) liegt quer vor den Füßen; Füße schulterbreit.',
    {'S': 'Knie 130°, Hüfte 120°, Rücken leicht gerundet 50° vor; Arme umfassen den Sack bis an die ferne Seite.',
     'L': 'Hüfte und Knie strecken, der Sack rollt auf die Oberschenkel.',
     'CH': 'Hoch an die Brust: Mitte 128 cm, Unterarme darunter gekreuzt, Rumpf 3° zurück, Knie 15°.',
     'A': 'Rechte Ferse setzt 40 cm vor dem linken Fuß auf (Spurbreite 25 cm).', 'B': 'Linkes Bein schwingt 4 cm hoch vor.',
     'C': 'Linke Ferse setzt auf.', 'D': 'Rechtes Bein schwingt vor.'},
    'Sack an der Brust, Rumpf fest. Ansicht geht beim Gehen mit.',
    'Füße am Boden, beim Abdruck auf dem Ballen.'),
   [['S', 'S', 2], ['S', 'L', 20], ['L', 'CH', 30], ['CH', 'A', 5]] +
   [['A', 'B', 7], ['B', 'C', 7], ['C', 'D', 7], ['D', 'A', 8]] * 3,
   {'cam': [-2.4, -2.4, 1.10], 'target': [0.0, -0.15, 0.80], 'lens': 32},
   props=sb_props(),
   soll={'S': {'knieR': (130, 3), 'huefteR': (120, 4), 'rumpf': (50, 3)},
         'CH': {'rumpf': (-3, 3)}, 'A': {'knieR': (15, 4)}})


# ---------- #2013 Schlittenziehen mit Geschirr ----------
# Rücken zum Schlitten, Gurt 3 m vom Geschirr zwischen den Schulterblättern; Rumpf 35° vor, Laufarme (Ellbogen 90°).
# Mitgeführte Ansicht: Landefuß 50 cm vor dem hinteren, das hintere Bein streckt von 45° auf 5° und schiebt ab.
SH_FX = 0.10
SH_LEAN = 35
SH_FRONT = 0.08                       # Landefuß (Sprunggelenk) 8 cm vor dem Becken, unter dem Schwerpunkt
SH_STEP = 0.50
SH_HEEL = (15, 25, 45)                # Ferse: Landefuß, hinterer Fuß zu Beginn, beim Abdruck


def run_arm(p, side, phi):
    """Laufarm, Ellbogen 90°: Oberarm phi Grad vor der Rumpflinie (negativ = hinten), Unterarm nach vorn oben."""
    S = joint(p, 'upperarm' + side)
    sx = 1 if side == 'L' else -1

    def v(a):
        a = math.radians(a)
        return [0.0, -math.sin(a), -math.cos(a)]
    au = -SH_LEAN + phi
    e = [S[i] + _blen('upperarm' + side) * v(au)[i] for i in range(3)]
    e[0] += sx * 0.02
    w = [e[i] + (_blen('forearm' + side) + 0.45 * _blen('hand' + side)) * v(au + 90)[i] for i in range(3)]
    w[0] -= sx * 0.04
    return arm_exact(p, side, w, [e[i] - S[i] + sx * 0.0 for i in range(3)] if False else [sx * 0.3, -v(au + 90)[1], -v(au + 90)[2]])


def sh_pose(h, feet, swing=None, arms=(0, 0)):
    """feet = {Seite: (y_vorn, Fersenwinkel)}; arms = (phi links, phi rechts)."""
    p = figure((0.0, 0.0, h), SH_LEAN, SH_LEAN, {}, head=SH_LEAN - 25)
    for side, (yv, heel) in feet.items():
        p = legs(p, {side: (SH_FX if side == 'L' else -SH_FX, yv)}, heel)
    if swing:
        side, yv, up = swing
        x = SH_FX if side == 'L' else -SH_FX
        p = ankle_to(p, side, [x, -yv, ANKLE_Z + up], pole=(0.0, -1.0, 0.0))
        p['foot' + side] = dir_to('foot' + side, foot_dir(0.0, out=0.0, down=-5))
    p = run_arm(p, 'L', arms[0])
    return run_arm(p, 'R', arms[1])


def sh_foot(h, knee, heel, start):
    """y_vorn des hinteren Fußes (ab start nach hinten), bei dem sein Knie knee hat."""
    import messung
    lo, hi = 0.0, 0.6
    for _ in range(30):
        y = (lo + hi) / 2
        k = messung.winkel(sh_pose(h, {'L': (start - y, heel)}), ROOT0)[0]['kneeL' if False else 'knieL']
        lo, hi = (lo, y) if k < knee else (y, hi)
    return start - y
SH_H, SH_BACK5 = 0.80, -0.538        # Becken für Knie 45° hinten; hinterer Fuß bei Knie 5° (sh_foot)
SH_ARM = (60, -20)


def sled_harness():
    f, b = SH_FRONT, SH_FRONT - SH_STEP
    d = b - SH_BACK5
    out = {}
    for n, fr, bk, arms in (('A', 'R', 'L', SH_ARM), ('C', 'L', 'R', SH_ARM[::-1])):
        out[n] = sh_pose(SH_H, {fr: (f, SH_HEEL[0]), bk: (b, SH_HEEL[1])}, arms=arms)
        out[n + 'p'] = sh_pose(SH_H, {fr: (f - d, 0), bk: (SH_BACK5, SH_HEEL[2])}, arms=arms)
        out[n + 'w'] = sh_pose(SH_H, {fr: ((f - d + b) / 2, 0)}, (bk, -0.12, 0.10), arms=(20, 20))
    return out


def sh_props():
    from lib import _skeleton
    sk = _skeleton()
    hl, hr = [sk['upperarm' + s]['m'][i][3] for s in 'LR' for i in range(3)][:3], \
        [sk['upperarmR']['m'][i][3] for i in range(3)]
    mid = [(hl[i] + hr[i]) / 2 for i in range(3)]
    back = on('upperchest', [mid[0], mid[1] + 0.12, mid[2] - 0.10])
    eye = G.schlitten_oese(3.0, hinten=True)
    out = G.schlitten(3.0, hinten=True, scheiben=1)
    out.append({'t': 'line', 'from': back, 'to': eye, 'r': 0.015, 'color': '#2A2E37'})
    for h, sx in ((hl, 1), (hr, -1)):
        top = on('upperchest', [h[0] - sx * 0.05, h[1], h[2] + 0.07])
        front = on('upperchest', [h[0] - sx * 0.07, h[1] - 0.13, h[2] - 0.14])
        out += [{'t': 'line', 'from': back, 'to': top, 'r': 0.02, 'color': '#2A2E37'},
                {'t': 'line', 'from': top, 'to': front, 'r': 0.02, 'color': '#2A2E37'}]
    return out


mv('ex-sled-drag-harness', sled_harness(),
   ('Rücken zum Schlitten (40 kg), Schultergeschirr, Zuggurt 3 m vom Rücken schräg nach hinten unten, gespannt.',
    {'A': 'Rechter Fuß setzt 50 cm vor dem linken auf dem Ballen auf; linkes Knie 45°, Rumpf 35° vor; linker Arm vorn.',
     'Ap': 'Linkes Bein streckt Hüfte und Knie (Knie 5°) und schiebt ab.', 'Aw': 'Linkes Bein schwingt vor.',
     'C': 'Linker Fuß setzt auf, rechter Arm vorn.', 'Cp': 'Rechtes Bein schiebt ab.', 'Cw': 'Rechtes Bein schwingt vor.'},
    'Rumpfneigung 35°, Gurt gespannt; Laufarme mit Ellbogen 90°.',
    'Fußballen am Boden; Ansicht geht mit der Person mit.'),
   [['A', 'Ap', 5], ['Ap', 'Aw', 4], ['Aw', 'C', 3], ['C', 'Cp', 5], ['Cp', 'Cw', 4], ['Cw', 'A', 3]] * 6,
   {'cam': [-4.4, 1.15, 0.90], 'target': [0.0, 1.15, 0.65], 'lens': 28},
   props=sh_props(),
   soll={'A': {'knieL': (45, 3), 'rumpf': (35, 3), 'ellbogenL': (90, 3), 'becken': (None, None, 80)},
         'Ap': {'knieL': (5, 3)}, 'C': {'knieR': (45, 3)}, 'Cp': {'knieR': (5, 3)}})


# ---------- #2014 Schlitten rückwärts gehen mit Armen über Kopf ----------
SO_FX = 0.10
SO_STEP = 0.40
SO_TWIST = {'L': -16, 'R': -54}     # Neutralgriff: Handachse längs (Griffe an den Seilen)


def so_arms(p):
    for side, sx in (('L', 1), ('R', -1)):
        S = joint(p, 'upperarm' + side)
        p = arm_exact(p, side, [S[0], S[1], S[2] + _arm_len(side) - 1e-4], [sx * 1.0, 0.0, 0.0])
        p = twist_arms(p, SO_TWIST[side], side)
    return p


def so_pose(h, feet, swing=None):
    p = figure((0.0, 0.0, h), -3, -3, {}, head=0)
    for side, (yv, heel) in feet.items():
        p = legs(p, {side: (SO_FX if side == 'L' else -SO_FX, yv)}, heel)
    if swing:
        side, yv, up = swing
        x = SO_FX if side == 'L' else -SO_FX
        p = ankle_to(p, side, [x, -yv, ANKLE_Z + up], pole=(0.0, -1.0, 0.0))
        p['foot' + side] = dir_to('foot' + side, foot_dir(0.0, out=0.0, down=-10))
    return so_arms(p)

SO_H, SO_FRONT = 0.905, 0.15


def sled_overhead():
    f, b = SO_FRONT, SO_FRONT - SO_STEP
    m = (f + b) / 2
    return {'A': so_pose(SO_H, {'L': (f, 0), 'R': (b, 12)}),
            'B': so_pose(SO_H + 0.01, {'R': (m, 0)}, ('L', m, 0.06)),
            'C': so_pose(SO_H, {'R': (f, 0), 'L': (b, 12)}),
            'D': so_pose(SO_H + 0.01, {'L': (m, 0)}, ('R', m, 0.06))}


SO_SLED = 2.37        # Seile 3 m von den Händen (200 cm hoch) zur Öse


def so_props():
    eye = G.schlitten_oese(SO_SLED)
    return G.schlitten(SO_SLED, scheiben=0) + [{'t': 'line', 'from': h, 'to': eye, 'r': 0.012, 'color': '#2A2E37'}
                                               for h in ('handL', 'handR')]


mv('ex-sled-overhead-backward-walk', sled_overhead(),
   ('Gesicht zum Schlitten (10 kg), zwei Griffe an 3-m-Seilen; Arme senkrecht über dem Kopf, Ellbogen 0°, '
    'Neutralgriff, Griffmitten 202 cm; Rumpf 3° zurück, Knie 20–30°.',
    {'A': 'Rechter Fuß setzt 40 cm hinter dem linken auf dem Ballen auf.', 'B': 'Linkes Bein schwingt nach hinten.',
     'C': 'Linker Fuß setzt 40 cm hinter dem rechten auf.', 'D': 'Rechtes Bein schwingt nach hinten.'},
    'Arme senkrecht über dem Kopf, Rumpf ruhig.',
    'Füße am Boden, Landefuß zuerst auf dem Ballen; Ansicht geht mit der Person mit.'),
   [['A', 'B', 6], ['B', 'C', 6], ['C', 'D', 6], ['D', 'A', 6]] * 6,
   {'cam': [-4.4, -1.10, 1.30], 'target': [0.0, -1.10, 1.00], 'lens': 28},
   props=so_props(),
   soll={'A': {'ellbogenR': (0, 3), 'ellbogenL': (0, 3), 'griffR': (None, None, 202), 'rumpf': (-3, 3)}})


# ---------- #2015 Schlitten ziehen (Hand über Hand) ----------
# Beine und Rumpf stehen still; je Zug (0,4 s) zieht eine Hand 70 cm Seil, der Schlitten kommt 70 cm näher (Pose-Punkt
# SL = Öse des Schlittens; die Teile des Schlittens gehen über moving() mit).
SP_FX = 0.275
SP_HIP = (0.02, 0.855)                # Knie 40°, Hüfte 50°, Rumpf 30°
SP_PULL = 0.70
SP_SLED0 = 5.0                        # Öse 5 m vor den Knöcheln


def moving(props, base, pt):
    """Requisiten starr mit dem Pose-Punkt pt mitführen (base = Lage des Punkts, für den sie gebaut sind)."""
    out = []
    for o in props:
        o = dict(o)
        if o['t'] == 'line':
            for k in ('from', 'to'):
                if isinstance(o[k], list):
                    o[k] = {'at': 'p:' + pt, 'off': [o[k][i] - base[i] for i in range(3)]}
        elif o['t'] == 'box':
            o['loc'] = [o['loc'][i] - base[i] for i in range(3)]
            o['pt'] = pt
        out.append(o)
    return out


def sp_arms(p, front):
    """front: Seite, deren Hand gestreckt vorn auf Brusthöhe greift; die andere Hand an der Hüfte (Ellbogen 110°)
    bzw. am Bauchnabel."""
    hip = [0.0, -SP_HIP[0], SP_HIP[1]]
    for side, sx in (('L', 1), ('R', -1)):
        S = joint(p, 'upperarm' + side)
        if side == front:
            r = _arm_len(side) - 1e-4
            dz = -0.15
            p = arm_exact(p, side, [sx * 0.06, S[1] - math.sqrt(r * r - dz * dz - (S[0] - sx * 0.06) ** 2), S[2] + dz],
                          [sx * 1.0, 0.0, -0.5])
        else:
            p = arm_exact(p, side, [sx * 0.10, hip[1] - 0.08, hip[2] + 0.12], [sx * 0.5, 1.0, 0.0])
    return p


def sled_pull():
    f0 = {'L': (SP_FX, 0.0), 'R': (-SP_FX, 0.0)}
    base = figure((0.0, SP_HIP[0], SP_HIP[1]), 30, 30, f0, head=10)
    out = {}
    for i in range(7):
        p = sp_arms(base, 'R' if i % 2 == 0 else 'L')
        y = SP_SLED0 - SP_PULL * i
        fr, bk = ('R', 'L') if i % 2 == 0 else ('L', 'R')
        a, b = _grip(p, fr), _grip(p, bk)
        out['P%d' % i] = dict(p, SLx=0.0, SLy=-(y - 0.05), SLz=0.10, RAx=a[0], RAy=a[1], RAz=a[2], RBx=b[0], RBy=b[1],
                              RBz=b[2])
    return out


def sp_props():
    eye = G.schlitten_oese(SP_SLED0)
    out = moving(G.schlitten(SP_SLED0), eye, 'SL')
    pile = [0.0, -0.32, 0.02]
    out += [{'t': 'line', 'from': 'p:SL', 'to': 'p:RA', 'r': 0.015, 'color': '#C8B27A'},
            {'t': 'line', 'from': 'p:RA', 'to': 'p:RB', 'r': 0.015, 'color': '#C8B27A'},
            {'t': 'line', 'from': 'p:RB', 'to': pile, 'r': 0.015, 'color': '#C8B27A'},
            {'t': 'line', 'from': [-0.10, -0.25, 0.02], 'to': [0.12, -0.40, 0.02], 'r': 0.04, 'color': '#C8B27A'}]
    return out


mv('ex-sled-pull', sled_pull(),
   ('Gesicht zum Schlitten (40 kg) 5 m entfernt, Zugseil Ø 3 cm; Füße breit (Fußmitten 55 cm), Knie 40°, Hüfte 50°, '
    'Rumpf 30° vor, Rücken gerade.',
    {'P0': 'Rechte Hand gestreckt vorn auf Brusthöhe (55 cm vor der Brust), linke Hand an der Hüfte.',
     'P1': 'Rechte Hand hat 70 cm Seil zur Hüfte gezogen (Ellbogen 110°), linke Hand greift vorn neu; Schlitten 70 cm '
           'näher.',
     'P2': 'Linke Hand zieht, rechte greift vorn.', 'P3': 'Rechts zieht.', 'P4': 'Links zieht.', 'P5': 'Rechts zieht.',
     'P6': 'Der Schlitten ist 80 cm vor den Füßen.'},
    'Beine und Rumpfneigung bleiben; das eingezogene Seil fällt vor die Füße.',
    'Füße flach am Boden.'),
   [['P0', 'P0', 6]] + [['P%d' % i, 'P%d' % (i + 1), 10] for i in range(6)] + [['P6', 'P6', 18]],
   {'cam': [-4.6, -2.3, 1.00], 'target': [0.0, -2.3, 0.60], 'lens': 24},
   props=sp_props(),
   soll={'P0': {'knieR': (40, 3), 'huefteR': (50, 3), 'rumpf': (30, 3), 'ellbogenR': (0, 4)},
         'P1': {'ellbogenR': (110, 5)}})


# ---------- #2016 Schlitten schieben ----------
# Körper 45° vor, Arme gestreckt an den hohen Stangen (100 cm, 55 cm auseinander). Mitgeführte Ansicht: der Landefuß
# setzt 45 cm vor dem anderen auf dem Ballen auf (Knie 100°), das hintere Bein streckt fast ganz und drückt ab.
PU_FX = 0.10
PU_LEAN = 45
PU_HAND_Z = 1.00
PU_TWIST = {'L': -14, 'R': -28}     # Hand an der senkrechten Stange: Handachse senkrecht


def pu_arms(p):
    for side, sx in (('L', 1), ('R', -1)):
        S = joint(p, 'upperarm' + side)
        r = _arm_len(side) - 1e-4
        dx, dz = sx * 0.275 - S[0], PU_HAND_Z - S[2]
        p = arm_exact(p, side, [S[0] + dx, S[1] - math.sqrt(r * r - dx * dx - dz * dz), PU_HAND_Z],
                      [sx * 1.0, 0.0, -0.4])
        p = twist_arms(p, PU_TWIST[side], side)
    return p


def pu_pose(h, feet, swing=None):
    p = figure((0.0, 0.0, h), PU_LEAN, PU_LEAN, {}, head=PU_LEAN - 10)
    for side, (yv, heel) in feet.items():
        p = legs(p, {side: (PU_FX if side == 'L' else -PU_FX, yv)}, heel)
    if swing:
        side, yv, up = swing
        x = PU_FX if side == 'L' else -PU_FX
        p = ankle_to(p, side, [x, -yv, ANKLE_Z + up], pole=(0.0, -1.0, 0.3))
        p['foot' + side] = dir_to('foot' + side, foot_dir(0.0, out=0.0, down=20))
    return pu_arms(p)


def pu_foot(h, side, knee, heel, sign):
    import messung
    lo, hi = 0.0, 0.9
    for _ in range(30):
        y = (lo + hi) / 2
        k = messung.winkel(pu_pose(h, {side: (sign * y, heel)}), ROOT0)[0]['knie' + side]
        lo, hi = (lo, y) if k < knee else (y, hi)
    return sign * y

PU_H, PU_BACK = 0.70, -0.61           # Becken für Knie 100°/Hüfte 90° vorn; hinterer Fuß bei Knie 15° (pu_foot)
PU_HEEL = (30, 45)


def sled_push():
    m = PU_BACK / 2
    return {'A': pu_pose(PU_H, {'R': (0.0, PU_HEEL[0]), 'L': (PU_BACK, PU_HEEL[1])}),
            'B': pu_pose(PU_H, {'R': (m, PU_HEEL[0])}, ('L', -0.12, 0.12)),
            'C': pu_pose(PU_H, {'L': (0.0, PU_HEEL[0]), 'R': (PU_BACK, PU_HEEL[1])}),
            'D': pu_pose(PU_H, {'L': (m, PU_HEEL[0])}, ('R', -0.12, 0.12))}


def pu_props(poses):
    hy = -_grip(poses['A'], 'R')[1]
    n = hy - 0.08
    c = -(n + 0.5)
    out = []
    for o in G.schlitten(n):           # Stangen zur Person: Schlitten um seine Mitte spiegeln
        o = dict(o)
        for k in ('loc', 'from', 'to'):
            if isinstance(o.get(k), list):
                o[k] = [o[k][0], 2 * c - o[k][1], o[k][2]]
        out.append(o)
    return out


_PU = sled_push()
mv('ex-sled', _PU,
   ('Schlitten (40 kg) vor der Person, Hände an den hohen Stangen auf 100 cm, 55 cm auseinander, Arme gestreckt; '
    'Körper 45° vorgeneigt, Rücken gerade, Kopf in Verlängerung.',
    {'A': 'Rechter Fuß setzt unter dem Becken auf dem Ballen auf (Hüfte 90°, Knie 100°); das linke Bein hat Hüfte und '
          'Knie fast ganz gestreckt (Knie 15°), Fuß 60 cm dahinter.',
     'B': 'Linkes Knie zieht unter den Körper, das rechte Bein schiebt; Schlitten gleitet.',
     'C': 'Linker Fuß setzt auf, rechtes Bein gestreckt.', 'D': 'Rechtes Knie zieht vor.'},
    'Arme gestreckt, Rumpfneigung 45°, Rücken gerade; Ansicht geht mit.',
    'Nur die Fußballen am Boden.'),
   [['A', 'B', 5], ['B', 'C', 5], ['C', 'D', 5], ['D', 'A', 5]] * 7,
   {'cam': [-3.4, -0.60, 0.90], 'target': [0.0, -0.60, 0.60], 'lens': 28},
   props=pu_props(_PU),
   soll={'A': {'knieR': (100, 3), 'huefteR': (90, 3), 'knieL': (15, 3), 'rumpf': (45, 3), 'ellbogenR': (0, 3),
               'becken': (None, None, 71)}})


# ---------- #2017 Suitcase Carry ----------
def suitcase_arms(p):
    p = farmer_arms(0.27, 0.79)(p)
    S = joint(p, 'upperarmL')
    r = _arm_len('L') - 1e-4
    d = _norm([0.05, 0.0, -1.0])
    return arm_exact(p, 'L', [S[i] + r * d[i] for i in range(3)], [0.2, 1.0, 0.0])


def suitcase():
    return walk4(0.0, 0.50, 0.893, 0.932, 0.05, FW_FX, head=0, arms=suitcase_arms)


mv('ex-suitcase-carry', suitcase(),
   ('Aufrecht, Kurzhantel (30 kg) nur in der rechten Hand, Neutralgriff, längs neben dem Oberschenkel; linker Arm hängt '
    'locker, Hand 3 cm neben dem Oberschenkel.',
    {'A': 'Rechte Ferse setzt 50 cm vor dem linken Fuß auf.', 'B': 'Linkes Bein schwingt 5 cm hoch vor.',
     'C': 'Linke Ferse setzt auf.', 'D': 'Rechtes Bein schwingt vor.'},
    'Schulter- und Beckenlinie waagerecht, Rumpf ohne Seitneigung, rechter Arm gestreckt. Ansicht geht mit.',
    'Füße am Boden, beim Abdruck auf dem Ballen.'),
   [['A', 'B', 6], ['B', 'C', 7], ['C', 'D', 6], ['D', 'A', 7]] * 5,
   {'cam': [-0.5, -3.4, 1.10], 'target': [0.0, 0.0, 0.85], 'lens': 35},
   props=db_in_hand('R'),
   soll={'A': {'becken': (None, None, 89), 'schultern_quer': (0, 2), 'becken_quer': (0, 2)},
         'B': {'becken': (None, None, 93), 'schultern_quer': (0, 2)}})


# ---------- #2018 Yoke Walk ----------
# Querbalken auf dem oberen Trapez (3 cm über und 7 cm hinter dem Schultergelenk, wie rock() in ablauf_calf_raise),
# Pfosten 120 cm auseinander; das Yoke geht über moving() mit dem Pose-Punkt YK (Balkenmitte) mit.
YK_X = 0.60
YK_H = 1.439                          # Balken über den Füßen der Pfosten (= Trapez bei Knie 35°)
YK_ELBOW = 30


def yk_arms(p):
    l1, l2 = _blen('upperarmR'), _blen('forearmR') + 0.45 * _blen('handR')
    d = math.sqrt(l1 * l1 + l2 * l2 + 2 * l1 * l2 * math.cos(math.radians(YK_ELBOW)))
    for side, sx in (('L', 1), ('R', -1)):
        S = joint(p, 'upperarm' + side)
        dx = sx * (YK_X - 0.04) - S[0]
        p = arm_exact(p, side, [S[0] + dx, S[1], S[2] - math.sqrt(d * d - dx * dx)], [sx * 1.0, 0.6, 0.2])
    S = joint(p, 'upperarmR')
    return dict(p, YKx=0.0, YKy=S[1] + 0.07, YKz=S[2] + 0.03)


def yoke():
    f0 = {'L': (0.10, 0.0), 'R': (-0.10, 0.0)}
    s = yk_arms(figure((0.0, -0.04, 0.90), 0, 0, f0, head=0))
    u = yk_arms(figure((0.0, -0.04, 0.94), 0, 0, f0, head=0))
    w = walk4(0.0, 0.35, 0.912, 0.930, 0.03, 0.10, head=0, arms=yk_arms, heel=5)
    return dict(w, S=s, U=u)


def yk_props(poses):
    yb = poses['S']['YKy']
    base = [0.0, yb, YK_H]
    out = []
    for sx in (1, -1):
        x = sx * YK_X
        out += [G.rohr([x, yb, 0.0], [x, yb, 1.50], 0.04, '#2A2E37', 0.4),
                G.rohr([x, yb - 0.30, 0.03], [x, yb + 0.30, 0.03], 0.035, '#2A2E37', 0.4),
                G.rohr([x, yb, 0.30], [sx * 0.84, yb, 0.30], 0.025, '#8A8F99', 0.9)]
        for k in range(2):
            out.append(G.rohr([sx * (0.66 + 0.05 * k), yb, 0.30], [sx * (0.70 + 0.05 * k), yb, 0.30], 0.225,
                              '#24272F'))
    out += [G.rohr([-YK_X, yb, YK_H], [YK_X, yb, YK_H], 0.03, '#2A2E37', 0.4),
            G.rohr([-0.25, yb, YK_H], [0.25, yb, YK_H], 0.055, '#3A2F2B')]
    return moving(out, base, 'YK')


_YK = yoke()
mv('ex-yoke-walk', _YK,
   ('Unter dem Yoke (Pfosten 120 cm auseinander, je Seite 2 × 20 kg), gepolsterter Balken auf dem oberen Trapez; '
    'Füße hüftbreit, Knie 35°; Hände an den Pfosten, Arme seitlich, Ellbogen 30°.',
    {'S': 'Balken auf dem Trapez (144 cm), Pfosten stehen am Boden.',
     'U': 'Knie strecken auf 5°, das Yoke hebt sich 4 cm.',
     'A': 'Rechter Fuß setzt 35 cm vor dem linken auf (Knie 12°).', 'B': 'Linker Fuß schwingt 3 cm hoch vor.',
     'C': 'Linker Fuß setzt auf.', 'D': 'Rechter Fuß schwingt vor.'},
    'Rumpf, Balken auf dem Rücken, Arme an den Pfosten; die Pfostenfüße bleiben 1–3 cm über dem Boden. Ansicht geht '
    'mit, am Ende absetzen.',
    'Füße am Boden, beim Abdruck auf dem Ballen.'),
   [['S', 'S', 5], ['S', 'U', 19], ['U', 'A', 4]] + [['A', 'B', 5], ['B', 'C', 5], ['C', 'D', 5], ['D', 'A', 5]] * 5 +
   [['A', 'U', 4], ['U', 'S', 12]],
   {'cam': [-2.6, -2.6, 1.20], 'target': [0.0, 0.0, 0.90], 'lens': 30},
   props=yk_props(_YK),
   soll={'S': {'knieR': (35, 3), 'ellbogenR': (30, 3)}, 'U': {'knieR': (5, 4)},
         'A': {'knieR': (12, 4)}, 'B': {'knieR': (15, 4)}})
