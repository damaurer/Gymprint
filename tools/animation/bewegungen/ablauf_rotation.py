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
    if left_arm == 'hang':                             # linker Arm hängt gestreckt neben dem Oberschenkel
        for b in ('upperarmL', 'forearmL', 'handL'):
            p[b] = dir_to(b, [0.12, 0.0, -1.0])
    elif left_arm[0] == 'shin':                        # linke Hand so tief am linken Schienbein, wie der Arm reicht
        from ablauf_carry import _arm_len
        S, K, A_ = joint(p, 'upperarmL'), joint(p, 'shinL'), joint(p, 'footL')
        r = _arm_len('L') - 1e-3
        off = [0.0, -0.06, 0.0]                        # vor dem Schienbein

        def pt(t):
            return [K[i] + t * (A_[i] - K[i]) + off[i] for i in range(3)]
        t = 1.0 if math.dist(S, pt(1.0)) <= r else _bisect(lambda t: math.dist(S, pt(t)) - r, 0.0, 1.0)
        p = hand_to(p, 'L', pt(t), [0.6, 0.0, 0.4], hand=[0.0, -0.3, -1.0])
    elif left_arm[0] == 'grip':                        # linke Hand am Henkel einer Kettlebell am Boden
        p = hand_to(p, 'L', left_arm[1], [0.6, 0.0, 0.4], hand=[0.0, 0.0, -1.0])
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


# ---------- Langhantel auf dem Rücken, mit dem Oberkörper gekippt ----------
BAR_SEGS = ((-0.655, 0.655, 0.014, '#B8BEC9'), (0.655, 0.685, 0.0375, '#B8BEC9'), (-0.685, -0.655, 0.0375, '#B8BEC9'),
            (0.685, 1.10, 0.025, '#B8BEC9'), (-1.10, -0.685, 0.025, '#B8BEC9'))


def back_bar_tilted(p, hx=0.40, plate=(0.225, 0.045, '#2E7D4F')):
    """Stange auf dem oberen Trapez quer zur Schulterlinie (kippt mit dem Rumpf): 4 cm über und 5 cm hinter der
    Schultermitte (im Rumpfrahmen); Hände im Obergriff hx neben der Mitte. Pose-Punkte BB (Mitte) und BB<i>a/b."""
    from ablauf_lunge import BB_BACK, BB_UP
    sm, c = _sh_mid(p), _hip_mid(p)
    up = _unit([sm[i] - c[i] for i in range(3)])
    u = _unit([joint(p, 'upperarmL')[i] - joint(p, 'upperarmR')[i] for i in range(3)])
    b = back_dir(p)
    m = [sm[i] + BB_UP * up[i] + BB_BACK * b[i] for i in range(3)]
    q = dict(p, BBx=m[0], BBy=m[1], BBz=m[2])
    pts = list(BAR_SEGS)
    if plate:
        pts += [(0.69, 0.69 + plate[1], plate[0], plate[2]), (-0.69 - plate[1], -0.69, plate[0], plate[2])]
    for i, (a, e, r, col) in enumerate(pts):
        for k, t in (('a', a), ('b', e)):
            q.update({'BB%d%s%s' % (i, k, ax): m[j] + t * u[j] for j, ax in enumerate('xyz')})
    for side, sx in (('L', 1), ('R', -1)):
        t = [m[i] + sx * hx * u[i] for i in range(3)]
        q = hand_to(q, side, t, [sx * 0.3 * u[0] + 0.6 * b[0] - up[0], sx * 0.3 * u[1] + 0.6 * b[1] - up[1],
                                  sx * 0.3 * u[2] + 0.6 * b[2] - up[2]],
                    hand=[0.1 * b[0] + 0.8 * up[0] + 0.6 * b[0], 0.8 * up[1] + 0.6 * b[1], 0.8 * up[2] + 0.6 * b[2]])
    return q


def bar_props(plate=(0.225, 0.045, '#2E7D4F')):
    import geraete as G
    pts = list(BAR_SEGS) + ([(0, 0, plate[0], plate[2]), (0, 0, plate[0], plate[2])] if plate else [])
    return [G.rohr('p:BB%da' % i, 'p:BB%db' % i, r, col, 0.9 if col == '#B8BEC9' else 0.0)
            for i, (_, _, r, col) in enumerate(pts)]


def stand_trunk(side=0.0, lean=0.0, roll=0.0, x=0.16, hz=0.935, head=None):
    """Stand mit Füßen x neben der Mitte, Rumpf mit Seitneigung (side > 0 nach links, nur Wirbelsäule)."""
    p = tg_trunk((0.0, 0.0, hz), lean, side, 0.0, head)
    if roll:
        from ablauf_lib import turn_about
        from lib import BONES
        c, sm = _hip_mid(p), _sh_mid(p)
        p = turn_about(p, [b for b in BONES if b != 'root' and not b.startswith(('thigh', 'shin', 'foot'))],
                       [sm[i] - c[i] for i in range(3)], -roll)
    for sd, sx in (('L', 1), ('R', -1)):
        p = ankle_to(p, sd, [sx * x, 0.0, LG_ANK], pole=(0.0, -1.0, 0.0))
        p['foot' + sd] = dir_to('foot' + sd, FOOT_STAND)
    return p


# ---------- #2103 Seitbeugen mit Langhantel ----------
_SB = {'A': back_bar_tilted(stand_trunk(), plate=None), 'R': back_bar_tilted(stand_trunk(-25.0), plate=None),
       'L': back_bar_tilted(stand_trunk(25.0), plate=None)}
mv('ex-barbell-side-bend', _SB,
   ('Langhantel 20 kg (Stange ohne Scheiben) auf dem oberen Trapez (149 cm), Obergriff breit; Stand '
    'schulterbreit, Knie gestreckt; Rack dahinter.',
    {'R': 'Rumpf 25° seitlich nach rechts aus der Taille, Becken waagerecht; die Stange kippt mit (rechtes Ende 45 cm '
          'tiefer).', 'L': 'Gespiegelt nach links.'},
    'Becken, Beine; kein Vor- oder Zurückneigen.',
    'Füße flach am Boden.'),
   [['A', 'R', s(1.2)], ['R', 'R', s(0.4)], ['R', 'A', s(0.9)], ['A', 'L', s(1.2)], ['L', 'L', s(0.4)],
    ['L', 'A', s(0.9)]],
   {'cam': [0.0, -3.8, 1.30], 'target': [0.0, 0.0, 1.05], 'lens': 32},
   props=bar_props(None) + __import__('geraete').rack(0.0, 0.55),
   soll={'A': {'knieR': (2, 3), 'griffR': (None, None, 149)}, 'R': {'becken_quer': (0, 1)}})


# ---------- #2104 Black Widow Knee Slides ----------
# Aus der hohen Planke (ablauf_anti_extension) bleiben Hände und Schultern stehen. Becken samt Lende kippt um die
# Brustwirbelsäule (rollt ein, Gesäß steigt nur so weit, wie das Knie es verlangt) und dreht twist° um die Rumpfachse;
# das Knie der Gegenseite liegt innen am Unterarm (dz unter dem Ellbogen), das Schienbein zeigt nach außen hinten.
def widow(side, dz, twist=25.0):
    from ablauf_anti_extension import HP_ALPHA, hands_flat, pike
    from ablauf_lib import turn_about
    P = hands_flat(pike(HP_ALPHA, 0, head=90 - HP_ALPHA + 12))
    if side is None:
        return P
    arm = 'R' if side == 'L' else 'L'                 # Knie links → rechter Arm
    sx = 1 if side == 'L' else -1
    E, H = joint(P, 'forearm' + arm), joint(P, 'hand' + arm)
    K = [H[0] + sx * 0.085, H[1], E[2] - dz]          # Kniegelenk innen neben dem Unterarm
    S0 = _sh_mid(P)
    ank = {sd: joint(P, 'foot' + sd) for sd in 'LR'}
    low = ['root', 'spine'] + [b + sd for sd in 'LR' for b in ('thigh', 'shin', 'foot')]
    thigh = 0.449

    def build(flex, roll=15.0):
        q = turn_about(dict(P), low, [1.0, 0.0, 0.0], -flex)            # Lende beugt: Becken nach vorn und tiefer
        q = turn_about(q, ['root'] + low[2:], [1.0, 0.0, 0.0], roll)    # Becken rollt ein
        c, sm = _hip_mid(q), _sh_mid(q)
        q = turn_about(q, ['root'] + low[2:], [sm[i] - c[i] for i in range(3)], sx * twist)
        sm = _sh_mid(q)
        for i, k in enumerate(('dx', 'dy', 'dz')):
            q[k] = q.get(k, 0.0) + S0[i] - sm[i]
        return q

    lo, hi = 0.0, 70.0                                # kleinste Beugung, bei der das Knie den Unterarm erreicht
    for _ in range(40):
        m = (lo + hi) / 2
        lo, hi = (m, hi) if math.dist(joint(build(m), 'thigh' + side), K) > thigh else (lo, m)
    q = build(hi)
    Hp = joint(q, 'thigh' + side)
    q['thigh' + side] = dir_to('thigh' + side, [K[i] - Hp[i] for i in range(3)])
    q['shin' + side] = dir_to('shin' + side, [sx * 0.85, 0.45, 0.12])
    q['foot' + side] = dir_to('foot' + side, [sx * 0.3, 0.45, -0.85])
    other = 'R' if side == 'L' else 'L'
    q = ankle_to(q, other, ank[other], pole=(0.0, -1.0, -0.3))
    q['foot' + other] = P['foot' + other]
    q = hands_flat(q, -joint(P, 'upperarmR')[1])
    return q


_BW = {'P': widow(None, 0), 'L1': widow('L', 0.10), 'L2': widow('L', 0.05), 'R1': widow('R', 0.10),
       'R2': widow('R', 0.05)}
mv('ex-black-widow-knee-slides', _BW,
   ('Hoher Stütz: Hände flach 33 cm auseinander unter den Schultergelenken (Schultern 59 cm), Arme gestreckt, Füße '
    'hüftbreit auf den Zehen.',
    {'L1': 'Linkes Knie unter dem Körper schräg nach rechts vorn, Becken rollt ein und dreht 25° nach rechts: das Knie '
           'liegt innen am rechten Unterarm, 10 cm unter dem Ellbogen (Becken 35 cm).',
     'L2': 'Das Knie schiebt sich 5 cm am Unterarm nach oben.',
     'R1': 'Gespiegelt: rechtes Knie zum linken Unterarm.', 'R2': 'Gespiegelt 5 cm nach oben.'},
    'Hände und Schultern; das Standbein bleibt gestreckt.',
    'Handflächen und Zehen des Standbeins am Boden.'),
   [['P', 'L1', s(0.3)], ['L1', 'L2', s(0.3)], ['L2', 'P', s(0.6)], ['P', 'R1', s(0.3)], ['R1', 'R2', s(0.3)],
    ['R2', 'P', s(0.6)]] * 2,
   {'cam': [-1.9, -2.5, 0.80], 'target': [0.0, -0.65, 0.30], 'lens': 34},
   props=[__import__('geraete').matte((0.0, -0.60), laengs='y')],
   soll={'P': {'knieR': (0, 3), 'schulterR': (None, None, 59)},
         'L1': {'knieR': (2, 3), 'knieL': (138, 5), 'becken': (None, None, 35), 'schulterR': (-16, 121, 59)},
         'R1': {'knieL': (2, 3), 'knieR': (137, 5), 'becken': (None, None, 35)}})


# ---------- #2105 Kabel-Crunch mit Seitbeugen auf dem Bosu-Ball ----------
# Gebaut mit dem Kopf nach +y (Rücken über dem Ball), danach um −90° gedreht: Kopf zum Kabelzug bei +x.
BC_HIP = 0.17                      # Hüftgelenke 17 cm hoch: Gesäß 5 cm über dem Boden
BC_TOWER = 0.80                    # Mitte des Bosu-Balls bis zur Schiene der Türme


def side_bend(p, deg):
    """Wirbelsäule (ohne Becken und Beine) um die Achse senkrecht zur Brust drehen; deg > 0 zur rechten Seite."""
    from ablauf_lib import turn_about
    from lib import BONES
    c, sm = _hip_mid(p), _sh_mid(p)
    t = _unit([sm[i] - c[i] for i in range(3)])
    lat = _unit([joint(p, 'upperarmL')[i] - joint(p, 'upperarmR')[i] for i in range(3)])
    n = _cross(lat, t)
    return turn_about(p, [b for b in BONES if b != 'root' and not b.startswith(('thigh', 'shin', 'foot'))], n, deg)


def bosu_crunch(c, side=0.0):
    """Becken fest (Hüftgelenke 17 cm), Lende steigt auf die Kuppe, Brust und Kopf hängen nach hinten über den Ball;
    c = Einrollen des Brustkorbs in Grad (0 = über der Kuppe gewölbt)."""
    from ablauf_lib import hand_body
    from lib import torso
    p = dict(torso(BC_ROOT, spine=BC_SPINE + c * 0.5, chest=BC_CHEST + c, head=BC_CHEST + 20 + c * 1.5), dx=0.0,
             dy=0.0, dz=0.0)
    p['upperchest'] = BC_CHEST - 10 + c
    h = _hip_mid(p)
    p.update(dx=-h[0], dy=-h[1], dz=BC_HIP - h[2])
    if side:
        p = side_bend(p, side)
    th = _bisect(lambda t: BC_HIP + 0.449 * math.sin(t) - 0.402 * math.cos(t) - LG_ANK, 0.0, 1.5)   # Knie 90°
    fwd = 0.449 * math.cos(th) + 0.402 * math.sin(th)
    for sd, sx in (('L', 1), ('R', -1)):
        p = ankle_to(p, sd, [sx * 0.17, -fwd, LG_ANK], pole=(0.0, -1.0, 1.0))
        p['foot' + sd] = dir_to('foot' + sd, FOOT_STAND)
        p = hand_body(p, sd, (0.02, 0.24, 0.13), (-0.2, 0.2, 1.0), hand=(0.0, 1.0, -0.3))
    return turned(p, -90.0)


BC_ROOT, BC_SPINE, BC_CHEST = -45.0, -70.0, -95.0


def bosu_props(start, bx=0.17):
    """Bosu-Ball unter der Lende, zwei Kabeltürme nebeneinander hinter dem Kopf (Rollen 15 cm hoch, 80 cm auseinander,
    je 5 kg), Seile zu den Einhandgriffen."""
    import geraete as G
    from messung import winkel
    _, pt = winkel(start, ROOT0)
    out = G.bosu(bx, 0.0)
    for sd, y in (('L', -0.40), ('R', 0.40)):
        rolle = (bx + BC_TOWER, y, 0.15)
        g = pt['griff' + sd]
        l0 = math.dist(rolle, (g[0] / 100, -g[1] / 100, g[2] / 100))
        out += G.mit_seil(G.kabelturm(rolle, 'links', 'hand' + sd, last=1, seil_id='seil' + sd), round(l0, 4))
        out.append({'t': 'handle', 'hand': sd, 'len': 0.13})
    return out


_BC = {'A': bosu_crunch(0.0), 'R': bosu_crunch(30.0, 15.0), 'L': bosu_crunch(30.0, -15.0)}
mv('ex-bosu-ball-cable-crunch-with-side-bends', _BC,
   ('Rückenlage über dem Bosu-Ball (Kuppe oben, 80 cm vor zwei Kabeltürmen, Rollen unten 15 cm, je 5 kg): Becken '
    'fest, Gesäß 5 cm über dem Boden, die Lende auf der Kuppe, Brust und Kopf nach hinten über den Ball gewölbt; Füße '
    'schulterbreit flach, Knie 90°; Einhandgriffe neben den Ohren, Kabel schräg nach hinten unten.',
    {'R': 'Brustkorb rollt 30° nach vorn ein und beugt sich zugleich 15° nach rechts; Ellbogen bleiben neben dem Kopf.',
     'L': 'Gespiegelt nach links.'},
    'Becken, Füße, Hände am Kopf.',
    'Füße flach am Boden, Gesäß über dem Boden.'),
   [['A', 'R', s(1.0)], ['R', 'A', s(1.0)], ['A', 'L', s(1.0)], ['L', 'A', s(1.0)]],
   {'cam': [-0.10, 2.3, 0.80], 'target': [0.18, 0.0, 0.32], 'lens': 32},
   props=bosu_props(_BC['A']),
   soll={'A': {'knieR': (90, 3), 'becken': (None, None, 17)}, 'R': {'knieR': (90, 3), 'becken': (None, None, 17)}})


# ---------- #2106 Russian Twists am Kabelzug ----------
# Brücke auf dem Gymnastikball: Hüftgelenke 60 cm, Rumpf und Oberschenkel auf einer Linie (rt_tilt° zum Kopf hin
# steigend), Knie 90°, Schienbein senkrecht zum Oberschenkel bis zum Sprunggelenk am Boden. Die Drehung dreht alles
# oberhalb des Beckens um die Rumpfachse (Becken bleibt waagerecht).
RT_HIP = 0.60
UPPER = ['spine', 'chest', 'upperchest', 'neck', 'head'] + [b + sd for sd in 'LR'
                                                            for b in ('clav', 'upperarm', 'forearm', 'hand')]


def ball_bridge(turn=0.0):
    from ablauf_lib import hand_body, turn_about
    th = _bisect(lambda t: RT_HIP - 0.449 * math.sin(t) - 0.402 * math.cos(t) - LG_ANK, 0.0, 0.8)
    p = tg_trunk((0.0, 0.0, RT_HIP), -(90 - math.degrees(th)), 0.0, 0.0, -(90 - math.degrees(th)) + 15)
    for sd, sx in (('L', 1), ('R', -1)):
        p = hand_body(p, sd, (0.62, -0.02, 0.025), (0.0, -0.3, 1.0), hand=(1.0, 0.0, -0.4))
        H = joint(p, 'thigh' + sd)
        K = [H[0], H[1] - 0.449 * math.cos(th), H[2] - 0.449 * math.sin(th)]
        p = ankle_to(p, sd, [sx * 0.17, K[1] + 0.402 * math.sin(th), LG_ANK], pole=(0.0, -1.0, 0.6))
        p['foot' + sd] = dir_to('foot' + sd, FOOT_STAND)
    if turn:
        c, sm = _hip_mid(p), _sh_mid(p)
        p = turn_about(p, UPPER, [sm[i] - c[i] for i in range(3)], turn)
    return p, th


def ball_under(p, th, r=0.325, at=0.40, depth=0.10):
    """Mitte des Gymnastikballs unter dem oberen Rücken: Punkt der Rumpflinie at m vor den Hüftgelenken, Rücken depth
    darunter, Ball r senkrecht zur Rumpflinie darunter."""
    c = _hip_mid(p)
    t = [0.0, math.cos(th), math.sin(th)]
    n = [0.0, -math.sin(th), math.cos(th)]
    return [c[i] + at * t[i] - (depth + r) * n[i] for i in range(3)]


def rt_props(start, th):
    """Gymnastikball unter dem oberen Rücken; Kabelturm rechts, Rolle auf Griffhöhe 100 cm rechts der Hände (Seil
    waagerecht), Einhandgriff in beiden Händen."""
    import geraete as G
    from messung import winkel
    _, pt = winkel(start, ROOT0)
    g = [(pt['griffL'][i] + pt['griffR'][i]) / 200 for i in range(3)]
    g[1] = -g[1]
    rolle = (g[0] - 1.00, g[1], g[2])
    c = ball_under(start, th)
    return [{'t': 'ball', 'loc': c, 'r': 0.325, 'color': '#2B3A55'}] + G.mit_seil(
        G.kabelturm(rolle, 'rechts', 'hands', last=2), round(math.dist(rolle, g), 4)) + [
        {'t': 'handle', 'len': 0.13}]


_RT0, _RT_TH = ball_bridge()
_RT = {'A': _RT0, 'T': ball_bridge(60.0)[0]}
mv('ex-cable-russian-twists', _RT,
   ('Brücke mit dem oberen Rücken auf dem Gymnastikball (Ø 65 cm), quer zum Kabelzug (Turm rechts, 10 kg): '
    'Hüftgelenke 60 cm, Rumpf und Oberschenkel auf einer Linie, Füße schulterbreit, Knie 90°; Arme gestreckt senkrecht '
    'über der Brust, beide Hände am Einhandgriff, Kabel waagerecht nach rechts (100 cm).',
    {'T': 'Brustkorb und Schultern rollen 60° auf dem Ball nach links (linke Schulter tiefer), die gestreckten Arme '
          'folgen schräg nach links oben: Hände 50 cm nach links, 26 cm tiefer.'},
    'Becken waagerecht, Füße; Arme gestreckt.',
    'Füße flach am Boden, oberer Rücken auf dem Ball.'),
   [['A', 'T', s(1.2)], ['T', 'A', s(1.8)]] * 2,
   {'cam': [0.0, -2.9, 0.90], 'target': [-0.25, 0.20, 0.75], 'lens': 30},
   props=rt_props(_RT0, _RT_TH),
   soll={'A': {'knieR': (90, 3), 'ellbogenR': (0, 4), 'becken': (None, None, 60), 'griffR': (None, None, 135)},
         'T': {'becken_quer': (0, 2), 'ellbogenL': (0, 4), 'griffL': (51, None, 107)}})


# ---------- #2107 Holzhacker am Kabelzug ----------
# Stand schulterbreit (Sprunggelenke ±17 cm), Knie 15°; Rumpf ab der Lende gedreht wie beim Pallof Press mit Rotation
# (Lende 1/3, Brust 2/3, obere Brust ganz), Arme gestreckt vor dem Brustbein, Griff WC_GZ hoch.
WC_TWIST = ('spine', 'chest', 'upperchest', 'neck', 'head', 'clavL', 'clavR')
WC_GZ = 1.20


def wc_stand(hip):
    from ablauf_lib import body
    p = body((0.0, 0.0, hip), 0, head=0)
    for sd, sx in (('L', 1), ('R', -1)):
        p = ankle_to(p, sd, [sx * 0.17, 0.0, LG_ANK], pole=(sx * 0.15, -1.0, 0.0))
        p['foot' + sd] = dir_to('foot' + sd, FOOT_STAND)
    return p


def wc_hip():
    import messung
    return _bisect(lambda h: messung.winkel(wc_stand(h), ROOT0)[0]['knieR'] - 15.0, 0.85, 0.94)


WC_HIP = 0.9253                       # wc_hip()


def wc_pose(deg, gz=WC_GZ):
    """Rumpf um deg gedreht (links +), Arme gestreckt in Blickrichtung der Brust, Griff gz hoch; Pose und Griffmitte."""
    from ablauf_carry import _arm_len, arm_exact
    from ablauf_lib import turn
    p = wc_stand(WC_HIP)
    for part in (WC_TWIST, WC_TWIST[1:], WC_TWIST[2:]):
        p = turn(p, part, deg / 3)
    S = {'L': joint(p, 'upperarmL'), 'R': joint(p, 'upperarmR')}
    M_ = [(S['L'][i] + S['R'][i]) / 2 for i in range(3)]
    a = math.radians(deg)
    f, lat = [math.sin(a), -math.cos(a)], [math.cos(a), math.sin(a)]
    g = {}
    for sd, sx in (('L', 1), ('R', -1)):
        off = [sx * 0.012 * lat[0], sx * 0.012 * lat[1], 0.01 if sd == 'L' else -0.01]
        d = [M_[i] + off[i] - S[sd][i] for i in range(3)]
        L = _arm_len(sd) - 1e-4
        sd_ = d[0] * lat[0] + d[1] * lat[1]
        reach = math.sqrt(L * L - sd_ ** 2 - (S[sd][2] - gz - off[2]) ** 2) - (d[0] * f[0] + d[1] * f[1])
        g[sd] = [M_[0] + off[0] + f[0] * reach, M_[1] + off[1] + f[1] * reach, gz + off[2]]
        p = arm_exact(p, sd, g[sd], [sx * lat[0] * 0.6, sx * lat[1] * 0.6, -1.0])
    return p, [(g['L'][i] + g['R'][i]) / 2 for i in range(3)]


def wc_props(start_grip, rolle=(-0.90, -0.10, WC_GZ), last=3):
    import geraete as G
    return G.mit_seil(G.kabelturm(rolle, 'rechts', 'hands', last=last), round(math.dist(rolle, start_grip), 4)) + [
        {'t': 'handle', 'len': 0.13}]


_WC = {k: wc_pose(d) for k, d in (('A', -60.0), ('M', 0.0), ('E', 45.0))}
mv('ex-cable-woodchoppers', {k: v[0] for k, v in _WC.items()},
   ('Seitlich zum Kabelzug (Turm rechts, Rolle 120 cm, 12,5 kg), Stand schulterbreit 90 cm links vom Turm, Knie 15°; '
    'Rumpf 60° zum Turm gedreht, Arme gestreckt, beide Hände am Einhandgriff 120 cm hoch, 54 cm vor der Brust.',
    {'M': 'Der Brustkorb dreht, die gestreckten Arme schwenken waagerecht vor dem Brustbein mit.',
     'E': 'Brustkorb 45° nach links (105° Drehung); Becken und Füße bleiben.'},
    'Arme gestreckt, Füße, Becken.',
    'Füße flach am Boden.'),
   [['A', 'M', s(0.5)], ['M', 'E', s(0.5)], ['E', 'E', s(0.3)], ['E', 'M', s(0.85)], ['M', 'A', s(0.85)]] * 2,
   {'cam': [0.6, -2.8, 2.20], 'target': [-0.15, 0.0, 1.00], 'lens': 32},
   props=wc_props(_WC['A'][1]),
   soll={'A': {'knieR': (15, 3), 'ellbogenR': (0, 4), 'griffR': (-47, None, 119)},
         'E': {'ellbogenL': (0, 4), 'griffR': (37, None, 119)}})


# ---------- #2108 Rumpfrotation (Core) ----------
# Sitz auf dem Gesäß (Hüftgelenke VS_HIP hoch), Rumpf lean° zurück, Knie 90°, Sprunggelenke VS_ANK über dem Boden und
# geschlossen; Drehung: alles oberhalb des Beckens um die Rumpfachse (rechts negativ).
VS_HIP = 0.10
VS_ANK = 0.13                          # Fußsohlen 10 cm über dem Boden


def v_sit(lean=-40.0, turn=0.0, knee=90.0, ank=VS_ANK, head=None):
    from ablauf_lib import turn_about
    p = tg_trunk((0.0, 0.0, VS_HIP), lean, 0.0, 0.0, lean + 25 if head is None else head)
    k = math.radians(knee)
    # Oberschenkel th über der Waagerechten, Unterschenkel um knee weiter gedreht bis zur Höhe ank
    th = _bisect(lambda t: VS_HIP + 0.449 * math.sin(t) - 0.402 * math.sin(k - t) - ank, -0.5, 1.5)
    for sd, sx in (('L', 1), ('R', -1)):
        H = joint(p, 'thigh' + sd)
        K = [H[0] + sx * 0.03, H[1] - 0.449 * math.cos(th), H[2] + 0.449 * math.sin(th)]
        A_ = [sx * 0.05, K[1] - 0.402 * math.cos(k - th), ank]
        p = ankle_to(p, sd, A_, pole=(sx * 0.1, -0.3, 1.0))
        p['foot' + sd] = dir_to('foot' + sd, [0.0, -0.95, -0.05])
    if turn:
        c, sm = _hip_mid(p), _sh_mid(p)
        p = turn_about(p, UPPER, [sm[i] - c[i] for i in range(3)], turn)
    return p


def hands_belly(p, front=0.30, up=-0.38):
    from ablauf_lib import hand_body
    for sd in 'LR':
        p = hand_body(p, sd, (front, up, 0.03), (-0.3, -0.5, 1.0), hand=(1.0, 0.0, -0.5))
    return p


def hands_floor(p, x, y, z=0.10):
    """Beide Hände nebeneinander um (x, y), Finger schräg nach unten zur Seite des Tippens: die Fingerspitzen tippen
    auf den Boden (Griffmitte z hoch)."""
    out = -1.0 if x < 0 else 1.0
    for sd, dy in (('R', 0.04 * out), ('L', -0.04 * out)):
        p = hand_to(p, sd, [x, y + dy, z], [0.0, 0.5, 1.0], hand=[out, -0.2, -0.9])
    return p


_CR = {'M': hands_belly(v_sit()), 'R': hands_floor(v_sit(turn=-50.0), -0.18, 0.20),
       'L': hands_floor(v_sit(turn=50.0), 0.18, 0.20)}
mv('ex-core-rotation', _CR,
   ('Sitz auf dem Gesäß auf der Matte, Rumpf 40° zurück, Knie 90°, Füße geschlossen 10 cm über dem Boden '
    '(Unterschenkel 46° zum Boden); Hände gefaltet vor dem Bauch.',
    {'R': 'Schultern drehen 50° nach rechts, beide Hände tippen 18 cm rechts neben und 20 cm hinter den Hüftgelenken '
          'auf den Boden.', 'L': 'Gespiegelt nach links.'},
    'Füße in der Luft, Rumpfneigung, Becken.',
    'Gesäß am Boden, Füße in der Luft.'),
   [['M', 'R', s(0.6)], ['R', 'M', s(0.6)], ['M', 'L', s(0.6)], ['L', 'M', s(0.6)]] * 2,
   {'cam': [0.0, -2.4, 0.70], 'target': [0.0, -0.05, 0.30], 'lens': 34},
   props=[__import__('geraete').matte((0.0, 0.0), laengs='y')],
   soll={'M': {'knieR': (90, 3), 'becken': (None, None, 10), 'knoechelR': (None, None, 13)},
         'R': {'griffL': (None, None, 10), 'griffR': (None, None, 10)},
         'L': {'griffL': (None, None, 10), 'griffR': (None, None, 10)}})


# ---------- #2109 Schräger Negativ-Crunch ----------
# Negativbank −20° (Beine eingehakt wie ablauf_chest_fly.lying 'hook'); der Rumpf ab der Lende hebt sich um lift° von
# der Bankfläche (Becken bleibt liegen) und dreht turn° um die Rumpfachse (links +).
DC_PIVOT = (0.05, 0.44)
DC_INCL = -20.0


def decline_crunch(lift, turn=0.0, solve=False):
    """lift = Winkel der Rumpflinie (Hüft- zu Schultermitte) gegen die Bankfläche."""
    from ablauf_chest_fly import lying
    from ablauf_lib import hand_body, turn_about
    p0 = lying(DC_INCL, DC_PIVOT, feet='hook')
    if solve:
        def elev(a):
            q = turn_about(p0, UPPER, [1.0, 0.0, 0.0], a)
            c, sm = _hip_mid(q), _sh_mid(q)
            return math.degrees(math.atan2(sm[2] - c[2], sm[1] - c[1])) - DC_INCL - lift
        return _bisect(elev, 0.0, 120.0)
    p = turn_about(p0, UPPER, [1.0, 0.0, 0.0], DC_LIFT[lift])
    if turn:
        c, sm = _hip_mid(p), _sh_mid(p)
        p = turn_about(p, UPPER, [sm[i] - c[i] for i in range(3)], turn)
    p = hand_body(p, 'R', (0.02, 0.24, 0.13), (1.0, -0.6, -0.3), hand=(0.0, 1.0, -0.3))     # Ellbogen nach vorn
    K, H = joint(p, 'shinL'), joint(p, 'thighL')
    p = hand_to(p, 'L', [0.6 * K[0] + 0.4 * H[0], 0.6 * K[1] + 0.4 * H[1], 0.6 * K[2] + 0.4 * H[2] + 0.08],
                [1.0, 0.3, 0.2], hand=[0.0, -1.0, -0.2])
    return p


DC_LIFT = {35.0: 51.0, 70.0: 95.84}      # decline_crunch(l, solve=True): Drehung der Lende für l° gegen die Bank


def dc_props():
    import geraete as G
    from ablauf_chest_fly import lying
    a = joint(lying(DC_INCL, DC_PIVOT, feet='hook'), 'footR')
    return G.hantelbank(DC_INCL, 0.0, DC_PIVOT, rollen=(a[1] - 0.075, a[2] + 0.07))


_DC = {'A': decline_crunch(35.0), 'T': decline_crunch(70.0, 35.0)}
mv('ex-decline-oblique-crunch', _DC,
   ('Hantelbank als Negativbank (−20°, Kopf tiefer), Unterschenkel hinter den Fußrollen eingehakt, Knie 90°; Becken '
    'auf dem Polster, Rumpf 35° von der Bankfläche angehoben; rechte Hand neben dem rechten Ohr, Ellbogen nach vorn, '
    'linke Hand auf dem linken Oberschenkel.',
    {'T': 'Rumpf beugt weiter auf 70° zur Bankfläche und dreht 35° nach links; der rechte Ellbogen zeigt zum linken '
          'Knie.'},
    'Füße unter den Rollen, Becken auf der Bank.',
    'Becken auf dem Polster, Unterschenkel an den Rollen.'),
   [['A', 'T', s(1.2)], ['T', 'T', s(0.4)], ['T', 'A', s(1.4)]] * 2,
   {'cam': [-1.45, -1.55, 1.10], 'target': [0.0, 0.05, 0.70], 'lens': 32}, ground='none',
   props=dc_props(),
   soll={'A': {'knieR': (90, 3), 'rumpf': (-75, 3)}, 'T': {'knieR': (90, 3), 'becken': (0, -8, 53)}})


# ---------- #2110 Windmill mit zwei Kettlebells ----------
# Untere Kettlebell (12 kg) 10 cm vor den linken Zehen in Fußrichtung; die Neigung ist so tief, dass der gestreckte
# linke Arm den Henkel (31,5 cm) erreicht (windmill(lean, …), Drehung und Becken anteilig wie bei #2102).
DK_DIR = (math.sin(math.radians(WM_TURN)), -math.cos(math.radians(WM_TURN)))      # Fußrichtung (vorn links)
DK_GRIP = [0.47, -0.26, 0.105 + 0.21]
DK_LEAN = 72.9


def dk_poses():
    from ablauf_carry import _grip
    from ablauf_lunge import kb_at
    l = DK_LEAN
    ax = [DK_DIR[0], DK_DIR[1], 0.0]
    a0 = kb_at(windmill(0.0, 0.0, 0.0, 'hang'), DK_GRIP, ax)
    b = kb_at(windmill(l, 55.0 * l / 80, 0.10, ('grip', DK_GRIP), head=60.0 * l / 80, tilt=-15.0 * l / 80), DK_GRIP, ax)
    a1 = windmill(0.0, 0.0, 0.0, 'hang')
    a1 = kb_at(a1, _grip(a1, 'L'), ax)
    return {'A0': a0, 'B': b, 'A1': a1}


_DK = dk_poses()
mv('ex-double-kettlebell-windmill', _DK,
   ('Zwei Kettlebells 12 kg: die rechte mit gestrecktem Arm senkrecht über der Schulter (Kugel auf dem Unterarm), die '
    'linke liegt 10 cm vor den linken Zehen; Füße 40 cm auseinander, beide 45° nach links gedreht; linker Arm hängt.',
    {'B': 'Unten: Becken nach rechts hinten, Rumpf aus der Hüfte nach links unten, Brust aufgedreht; die gestreckte '
          'linke Hand greift den Henkel der unteren Kettlebell (31,5 cm).',
     'A1': 'Aufgerichtet: die linke Kettlebell hängt am gestreckten Arm neben dem linken Oberschenkel.'},
    'Rechter Arm gestreckt und senkrecht.',
    'Füße flach am Boden.'),
   [['A0', 'B', s(2.2)], ['B', 'A1', s(1.8)], ['A1', 'B', s(1.0)], ['B', 'A0', s(1.0)]],
   {'cam': [0.0, -3.6, 1.20], 'target': [0.0, 0.0, 0.95], 'lens': 36},
   props=kb_rack_props('R', '#2F6FD0') + __import__('ablauf_lunge').kb_props('#2F6FD0'),
   soll={'A0': {'knieR': (2, 3), 'ellbogenR': (0, 3)},
         'B': {'knieR': (3, 3), 'ellbogenR': (0, 3), 'ellbogenL': (5, 3), 'griffL': (None, None, 32)}})


# ---------- #2111 Seitbeugen mit Kurzhantel ----------
# Stand schulterbreit (stand_trunk), Seitbeuge nur in der Wirbelsäule; linker Arm hängt senkrecht (Hantel 15 kg im
# Neutralgriff am Oberschenkel entlang), rechte Hand am Beckenkamm.
def db_side_bend(side):
    from ablauf_lib import BECKENKAMM, hand_body
    from ablauf_carry import _arm_len, arm_exact
    p = stand_trunk(side, head=0.0)
    S = joint(p, 'upperarmL')
    x = max(DS_X, S[0] + 0.03)                         # Hantel bleibt außen am Oberschenkel
    r = _arm_len('L') - 1e-4
    p = arm_exact(p, 'L', [x, S[1], S[2] - math.sqrt(r * r - (x - S[0]) ** 2)], [1.0, 0.3, 0.0])
    return hand_body(p, 'R', *BECKENKAMM)


DS_X = 0.20


_DS = {'A': db_side_bend(0.0), 'R': db_side_bend(-25.0), 'L': db_side_bend(10.0)}
mv('ex-dumbbell-side-bend', _DS,
   ('Stand schulterbreit, Kurzhantel 15 kg in der linken Hand (Handfläche zum Körper), Arm hängt neben dem '
    'Oberschenkel; rechte Hand an der Taille.',
    {'R': 'Seitliche Rumpfbeugung 25° nach rechts aus der Taille; die Hantel steigt am linken Oberschenkel entlang.',
     'L': 'Zurück bis 10° über die Mitte nach links; die Hantel sinkt.'},
    'Becken, Beine; kein Vorbeugen oder Drehen.',
    'Füße flach am Boden.'),
   [['A', 'R', s(1.0)], ['R', 'R', s(0.4)], ['R', 'L', s(1.1)], ['L', 'A', s(0.5)]] * 2,
   {'cam': [0.0, -3.4, 1.10], 'target': [0.0, 0.0, 0.95], 'lens': 34},
   props=__import__('ablauf_carry').db_in_hand('L', total=0.355, head=0.11, r_head=0.0575),
   soll={'A': {'knieR': (2, 3), 'becken_quer': (0, 1)}, 'R': {'becken_quer': (0, 1), 'ellbogenL': (0, 3)}})


# ---------- #2112 Einbeinstand mit seitlicher Kettlebell ----------
# Stand hüftbreit (Sprunggelenke ±9 cm); auf einem Bein verschiebt sich das Becken 5 cm über den Standfuß, Becken und
# Schultern bleiben waagerecht; das freie Bein: Hüfte 70° gebeugt, Unterschenkel senkrecht (Sohle 30 cm hoch).
# Kettlebell 16 kg hängt am gestreckten rechten Arm (kb_hanging).
def side_hold(stance=None, hz=0.938):
    from ablauf_lib import body
    from ablauf_lunge import kb_hanging
    shift = {None: 0.0, 'L': 0.05, 'R': -0.05}[stance]
    p = body((shift, 0.0, hz), 0, head=0)
    for sd, sx in (('L', 1), ('R', -1)):
        if sd == stance or stance is None:
            p = ankle_to(p, sd, [sx * 0.09, 0.0, LG_ANK], pole=(0.0, -1.0, 0.0))
            p['foot' + sd] = dir_to('foot' + sd, FOOT_STAND)
        else:
            a = math.radians(70.0)
            p['thigh' + sd] = dir_to('thigh' + sd, [0.0, -math.sin(a), -math.cos(a)])
            p['shin' + sd] = dir_to('shin' + sd, [0.0, 0.0, -1.0])
            p['foot' + sd] = dir_to('foot' + sd, [0.0, -0.95, -0.3])
    return kb_hanging(p, 'R')


_SH = {'A': side_hold(), 'L': side_hold('L'), 'R': side_hold('R')}
mv('ex-dynamic-side-hold', _SH,
   ('Stand hüftbreit, Kettlebell 16 kg hängt am gestreckten rechten Arm neben dem Oberschenkel (Neutralgriff); linker '
    'Arm hängt.',
    {'L': 'Stand auf links (Becken 5 cm über dem Standfuß): rechte Hüfte 70° gebeugt, Unterschenkel senkrecht, Sohle '
          '30 cm hoch; Becken und Schultern waagerecht.',
     'R': 'Stand auf rechts: linkes Knie hoch, gespiegelt.'},
    'Rumpf senkrecht, Schultern waagerecht, Arme hängen.',
    'Fuß des Standbeins flach am Boden.'),
   [['A', 'L', s(0.6)], ['L', 'L', s(1.9)], ['L', 'R', s(0.8)], ['R', 'R', s(1.7)], ['R', 'A', s(1.0)]],
   {'cam': [-1.1, -3.2, 1.10], 'target': [0.0, 0.0, 0.90], 'lens': 34},
   props=__import__('ablauf_lunge').kb_props('#C9A227'),
   soll={'A': {'knieR': (2, 3), 'schultern_quer': (0, 2)},
         'L': {'huefteR': (70, 3), 'knieL': (2, 3), 'becken_quer': (0, 1), 'schultern_quer': (0, 2)},
         'R': {'huefteL': (70, 3), 'knieR': (2, 3), 'becken_quer': (0, 1), 'schultern_quer': (0, 2)}})


# ---------- #2113 Holzhacker von oben ----------
# Stand wie side_hold (ohne Kettlebell); freies Bein mit waagerechtem Oberschenkel, Knie 90°. Beide Arme gestreckt in
# der Körperebene um phi° aus dem Hängen nach vorn oben gehoben, Hände ±14 cm an einem Medizinball Ø 30 cm (BALL).
def chop(stance, phi, knee_hip=90.0):
    from ablauf_carry import _arm_len, arm_exact
    from ablauf_lib import body
    shift = {None: 0.0, 'L': 0.05, 'R': -0.05}[stance]
    p = body((shift, 0.0, 0.938), 0, head=0)
    for sd, sx in (('L', 1), ('R', -1)):
        if sd == stance or stance is None:
            p = ankle_to(p, sd, [sx * 0.09, 0.0, LG_ANK], pole=(0.0, -1.0, 0.0))
            p['foot' + sd] = dir_to('foot' + sd, FOOT_STAND)
        else:
            a = math.radians(knee_hip)
            p['thigh' + sd] = dir_to('thigh' + sd, [0.0, -math.sin(a), -math.cos(a)])
            p['shin' + sd] = dir_to('shin' + sd, [0.0, 0.0, -1.0])
            p['foot' + sd] = dir_to('foot' + sd, [0.0, -0.95, -0.3])
    f = math.radians(phi)
    g = {}
    for sd, sx in (('L', 1), ('R', -1)):
        S = joint(p, 'upperarm' + sd)
        r = _arm_len(sd) - 1e-4
        h = math.sqrt(r * r - (sx * 0.14 + shift - S[0]) ** 2)
        g[sd] = [sx * 0.14 + shift, S[1] - h * math.sin(f), S[2] - h * math.cos(f)]
        p = arm_exact(p, sd, g[sd], [sx * 1.0, 0.3, 0.0])
    b = [(g['L'][i] + g['R'][i]) / 2 for i in range(3)]
    return dict(p, BALLx=b[0], BALLy=b[1], BALLz=b[2])


def chop_phi(z):
    """Winkel, bei dem die Ballmitte im Stand z hoch liegt."""
    return _bisect(lambda f: chop(None, f)['BALLz'] - z, 0.0, 90.0)


_FC = {'A': chop(None, 25.0), 'R': chop('L', 170.0), 'L': chop('R', 170.0), 'MR': chop('L', 95.0, 45.0),
       'ML': chop('R', 95.0, 45.0)}
mv('ex-front-wood-chop', _FC,
   ('Stand hüftbreit; Medizinball 3 kg (Ø 30 cm) zwischen den Händen, Arme gestreckt 25° vor dem Körper, Ball vor den '
    'Hüften (Mitte 90 cm hoch, 25 cm vor dem Körper).',
    {'R': 'Arme gestreckt über den Kopf (Schulter 170°, Ball 205 cm); rechtes Knie hoch, Oberschenkel waagerecht, Knie '
          '90°; Stand auf links.',
     'L': 'Gespiegelt: linkes Knie hoch.',
     'MR': 'Auf halbem Weg: Arme waagerecht nach vorn, Ball vor der Brust; Hüfte 45° gebeugt.',
     'ML': 'Auf halbem Weg, linkes Bein.'},
    'Standbein, Rumpf aufrecht, Arme gestreckt.',
    'Fuß des Standbeins flach am Boden.'),
   [['A', 'MR', s(0.4)], ['MR', 'R', s(0.4)], ['R', 'MR', s(0.4)], ['MR', 'A', s(0.4)],
    ['A', 'ML', s(0.4)], ['ML', 'L', s(0.4)], ['L', 'ML', s(0.4)], ['ML', 'A', s(0.4)]] * 2,
   {'cam': [-1.65, -2.86, 1.10], 'target': [0.0, 0.0, 1.10], 'lens': 32},
   props=[{'t': 'ball', 'r': 0.15, 'pt': 'BALL', 'color': '#3A2F2B'}],
   soll={'A': {'knieR': (2, 3), 'ellbogenR': (0, 3)},
         'R': {'huefteR': (90, 3), 'knieR': (90, 3), 'knieL': (2, 3), 'ellbogenR': (0, 3)},
         'L': {'huefteL': (90, 3), 'knieL': (90, 3)}})


# ---------- #2114 Full Sit Outs ----------
# Bärenstand: Hüftgelenke 55 cm über den Knien (Oberschenkel senkrecht, Kniegelenk 10 cm = Knie 5 cm über dem Boden),
# Füße auf den Ballen, Hände flach unter den Schultern. Sit-out: Stütz auf der linken Hand wie ein einarmiger
# Krebsgang, im eigenen Rahmen (Blick nach −y) gebaut, dann um SO_TURN gedreht und so verschoben, dass die linke Hand
# auf ihrem Platz aus dem Bärenstand bleibt.
SO_HIP = 0.55
SO_FOOT = (0.28, 0.25)                # Fuß der Stützseite neben und hinter dem Becken (fast am Platz)


def bear_stand():
    from ablauf_carry import bear_trunk, palm
    p = bear_trunk(SO_HIP, 0.60)
    for sd, sx in (('L', 1), ('R', -1)):
        H = joint(p, 'thigh' + sd)
        K = [H[0], H[1], 0.10]
        A_ = [sx * 0.10, K[1] + math.sqrt(0.402 ** 2 - 0.04 ** 2), 0.14]
        p = ankle_to(p, sd, A_, pole=(0.0, -1.0, -1.2))
        p['foot' + sd] = dir_to('foot' + sd, [0.0, -math.sqrt(0.173 ** 2 - 0.093 ** 2), -0.093])
    for sd, sx in (('L', 1), ('R', -1)):
        S = joint(p, 'upperarm' + sd)
        p = palm(p, sd, sx * 0.165, -S[1])
    return p


def sit_out(lean=35.0, roll=-70.0, side=15.0, theta=20.0, pelvis=(-0.08, -0.05, 0.33), bear=None, hand='L',
            tuck=None):
    """Sit-out zur Stützhand hand (bei 'L' geht das rechte Bein durch): Becken tief (Hüftgelenke pelvis), Rumpf lean°
    nach vorn, side° zur Stützhand, roll° aufgedreht (freie Schulter hoch), um theta zur Stützseite gewendet; Stützhand
    auf ihrem Platz aus dem Bärenstand, freies Bein gestreckt nach vorn zur Stützseite (Ferse 10 cm über dem Boden),
    Fuß der Stützseite flach neben dem Becken, freier Arm senkrecht. tuck: Sprunggelenk des freien Beins dort (Knie
    gebeugt, Zwischenpose beim Durchschieben)."""
    k = 1 if hand == 'L' else -1
    leg = 'R' if hand == 'L' else 'L'
    bear = bear or bear_stand()
    H = _grip_pt(bear, hand)
    p = turned(tg_trunk((0.0, 0.0, pelvis[2]), lean, k * side, k * roll, lean - 40), k * theta)
    c = _hip_mid(p)
    p['dx'] += k * pelvis[0] - c[0]
    p['dy'] += pelvis[1] - c[1]
    hip = joint(p, 'thigh' + leg)
    if tuck is None:
        heel = [H[0] + k * 0.10, H[1] - 0.50, 0.15]
        v = [heel[i] - hip[i] for i in range(3)]
        for b in ('thigh', 'shin'):
            p[b + leg] = dir_to(b + leg, v)
        p['foot' + leg] = dir_to('foot' + leg, [0.3 * v[0], 0.3 * v[1], 1.0])
    else:
        p = ankle_to(p, leg, [k * tuck[0], tuck[1], tuck[2]], pole=(k * 0.6, -1.0, 0.3))
        p['foot' + leg] = dir_to('foot' + leg, [0.0, 0.3, -1.0])
    p = ankle_to(p, hand, [k * (pelvis[0] + SO_FOOT[0]), pelvis[1] + SO_FOOT[1], LG_ANK], pole=(k * 0.6, -0.4, 1.0))
    p['foot' + hand] = dir_to('foot' + hand, [k * 0.5, -0.85, -0.15])
    p = hand_to(p, hand, H, [k * 1.0, 0.3, 0.3], hand=[k * 0.3, -1.0, -0.02])
    for b in ('upperarm', 'forearm', 'hand'):
        p[b + leg] = dir_to(b + leg, [0.0, 0.0, 1.0])
    return p


def _grip_pt(p, side):
    from ablauf_carry import _grip
    return _grip(p, side)


def sit_outs():
    B = bear_stand()
    out = {'B': B}
    for h, x in (('L', 'R'), ('R', 'L')):
        out['S' + x] = sit_out(bear=B, hand=h)
        out['M' + x] = sit_out(55.0, -35.0, 10.0, 10.0, (-0.04, 0.0, 0.45), B, hand=h, tuck=(0.05, -0.05, 0.18))
    return out


_SO = sit_outs()
mv('ex-full-sit-outs', _SO,
   ('Bärenstand: Hände flach unter den Schultern, Füße auf den Ballen, Oberschenkel senkrecht, Knie 5 cm über dem '
    'Boden.',
    {'MR': 'Rechte Hand löst sich, das rechte Bein zieht gebeugt unter dem Körper durch (Sprunggelenk unter dem Becken).',
     'SR': 'Sit-out: Stütz auf der linken Hand, Becken tief (Hüftgelenke 33 cm) und aufgedreht, rechtes Bein gestreckt '
           'nach vorn links (Ferse knapp über dem Boden, 36 cm vor der linken Hand), linker Fuß flach neben dem Becken; '
           'rechter Arm senkrecht zur Decke (Hand 142 cm), Blick nach oben.',
     'ML': 'Gespiegelt: linkes Bein zieht durch.', 'SL': 'Sit-out zur rechten Hand.'},
    'Stützhand am Boden.',
    'Stützhand und Fuß der Stützseite am Boden; Gesäß über dem Boden.'),
   [['B', 'MR', s(0.4)], ['MR', 'SR', s(0.4)], ['SR', 'MR', s(0.35)], ['MR', 'B', s(0.35)],
    ['B', 'ML', s(0.4)], ['ML', 'SL', s(0.4)], ['SL', 'ML', s(0.35)], ['ML', 'B', s(0.35)]] * 2,
   {'cam': [-1.9, -2.2, 1.10], 'target': [0.0, -0.25, 0.40], 'lens': 32},
   props=[__import__('geraete').matte((0.0, -0.20), laengs='y')],
   soll={'B': {'knieR': (94, 4), 'ellbogenR': (0, 4)},
         'SR': {'knieR': (0, 3), 'ellbogenL': (8, 5), 'becken': (None, None, 33), 'griffR': (None, None, 142)},
         'SL': {'knieL': (0, 3), 'ellbogenR': (2, 5), 'becken': (None, None, 33)}})


# ---------- #2115 Stoß am Boxsack ----------
# Versetzter Stand (links vorn, Sprunggelenke ±15 cm seitlich, 60 cm in Laufrichtung auseinander), Knie 20°; Becken
# und Brust drehen um die Senkrechte durch die Hüftmitte (Füße bleiben); rechte Hand flach am Sack auf 130 cm.
HB_FEET = {'L': (0.15, -0.30), 'R': (-0.15, 0.30)}
HB_HZ = 0.8727                         # Knie 20° in der Ausgangslage
HB_ANCHOR_Z = 2.80


def hb_pose(pelvis_deg, chest_deg, reach):
    """Becken pelvis_deg, Brust zusätzlich chest_deg gedreht (rechts negativ); rechte Hand reach m vor dem rechten
    Schultergelenk in Blickrichtung der Brust auf 130 cm."""
    from ablauf_lib import body, hand_body, turn_about
    from lib import BONES
    p = body((0.0, 0.0, HB_HZ), 10, head=0)
    up = [b for b in BONES if not b.startswith(('thigh', 'shin', 'foot'))]
    p = turn_about(p, up, [0.0, 0.0, 1.0], pelvis_deg)
    p = turn_about(p, UPPER, [0.0, 0.0, 1.0], chest_deg)
    c = _hip_mid(p)
    p['dx'] -= c[0]
    p['dy'] -= c[1]
    for sd in 'LR':
        p = ankle_to(p, sd, [HB_FEET[sd][0], HB_FEET[sd][1], LG_ANK], pole=(0.0, -1.0, 0.0))
        p['foot' + sd] = dir_to('foot' + sd, FOOT_STAND)
    a = math.radians(pelvis_deg + chest_deg)
    f = [math.sin(a), -math.cos(a), 0.0]               # Blickrichtung der Brust
    S = joint(p, 'upperarmR')
    t = [S[0] + reach * f[0], S[1] + reach * f[1], 1.30]
    p = hand_to(p, 'R', t, [-0.4 * f[1] - 0.5, 0.4 * f[0], -1.0], hand=[f[0], f[1], 0.25])
    p = hand_body(p, 'L', (0.28, -0.12, 0.08), (-0.2, -1.0, 0.6), hand=(0.3, 1.0, -0.4))
    return p, t, f


def with_bag(p, contact, d, anchor):
    """Boxsack, dessen Oberfläche den Punkt contact berührt (Mitte 17,5 cm weiter in Richtung d), hängt am Haken
    anchor: Pose-Punkte BAGc (Ring über dem Sack), BAGa/BAGb (Achse oben/unten)."""
    c = [contact[0] + 0.175 * d[0], contact[1] + 0.175 * d[1]]
    h = math.hypot(c[0] - anchor[0], c[1] - anchor[1])
    L = anchor[2] - 1.35                                # Haken bis Sackmitte (Unterkante 75 cm in Ruhe)
    u = [(c[0] - anchor[0]) / L, (c[1] - anchor[1]) / L, -math.sqrt(max(L * L - h * h, 0.0)) / L]
    q = dict(p)
    for k, r in (('c', L - 0.70), ('a', L - 0.60), ('b', L + 0.60)):
        q.update({'BAG' + k + ax: anchor[i] + r * u[i] for i, ax in enumerate('xyz')})
    return q


def heavy_bag():
    p0, t0, _ = hb_pose(-20.0, -25.0, 0.41)
    p1, t1, _ = hb_pose(10.0, 5.0, 0.62)
    d = _unit([t1[0] - t0[0], t1[1] - t0[1], 0.0])
    c0 = [t0[0] + 0.175 * d[0], t0[1] + 0.175 * d[1]]
    anchor = (c0[0], c0[1], HB_ANCHOR_Z)
    return {'A': with_bag(p0, t0, d, anchor), 'B': with_bag(p1, t1, d, anchor)}, anchor


_HB, _HB_ANCHOR = heavy_bag()
mv('ex-heavy-bag-thrust', _HB,
   ('Rechte Seite zum Boxsack (Ø 35 cm, 120 cm, Unterkante 75 cm, an einer Kette vom Deckenhaken); Füße versetzt 67 cm '
    'auseinander (links vorn), Knie 20°; Becken 20°, Brust 45° zum Sack gedreht; rechte Hand flach am Sack auf '
    '130 cm, Ellbogen 100°; linke Hand vor der Brust.',
    {'B': 'Becken und Brustkorb drehen 30° bzw. 60° nach links, das rechte Bein drückt ab, der Arm streckt sich: die '
          'Hand schiebt den Sack 68 cm weg.'},
    'Kopf; Hand flach am Sack.',
    'Füße am Boden.'),
   [['A', 'B', s(0.4)], ['B', 'B', s(0.4)], ['B', 'A', s(0.7)], ['A', 'A', s(0.5)]] * 2,
   {'cam': [1.8, 2.4, 1.60], 'target': [-0.15, -0.25, 1.05], 'lens': 30},
   props=__import__('geraete').boxsack(_HB_ANCHOR),
   soll={'A': {'knieR': (20, 3), 'ellbogenR': (100, 6), 'griffR': (None, None, 130)},
         'B': {'ellbogenR': (2, 4), 'griffR': (None, None, 130)}})


# ---------- #2116 Fersenberühren ----------
# Rückenlage (Kopf nach +y), Becken am Boden (Hüftgelenke 10 cm), Knie 90°, Füße flach; Brust und Kopf abgehoben
# (Lende liegt, Brustkorb HT_CHEST° gegen die Waagerechte), Seitbeuge über side_bend; Arme gestreckt 5 cm über dem
# Boden neben dem Körper bzw. die Hand der Beugeseite an der Ferse außen.
HT_HIP = 0.10
HT_CHEST = 5.0


def heel_touch(side=0.0, reach=None):
    from ablauf_carry import _arm_len
    from lib import torso
    p = dict(torso(-90.0, spine=-85.0, chest=-90.0 + HT_CHEST, head=-90.0 + HT_CHEST + 30.0), dx=0.0, dy=0.0, dz=0.0)
    h = _hip_mid(p)
    p.update(dx=-h[0], dy=-h[1], dz=HT_HIP - h[2])
    if side:
        p = side_bend(p, side)
    th = _bisect(lambda t: HT_HIP + 0.449 * math.sin(t) - 0.402 * math.cos(t) - LG_ANK, 0.0, 1.5)
    fwd = 0.449 * math.cos(th) + 0.402 * math.sin(th)
    for sd, sx in (('L', 1), ('R', -1)):
        p = ankle_to(p, sd, [sx * 0.125, -fwd, LG_ANK], pole=(0.0, -1.0, 1.0))
        p['foot' + sd] = dir_to('foot' + sd, FOOT_STAND)
    for sd, sx in (('L', 1), ('R', -1)):
        S = joint(p, 'upperarm' + sd)
        r = _arm_len(sd) - 1e-3
        out = 0.12 if reach == sd else 0.06             # Hand der Beugeseite weiter außen, zur Ferse hin
        hy = math.sqrt(max(r * r - (S[2] - 0.08) ** 2 - out ** 2, 0.0))
        t = [S[0] + sx * out, S[1] - hy, 0.08]
        p = hand_to(p, sd, t, [sx * 1.0, 0.0, 0.3], hand=[0.0, -1.0, 0.0])
    return p


_HT = {'M': heel_touch(), 'R': heel_touch(15.0, 'R'), 'L': heel_touch(-15.0, 'L')}
mv('ex-heel-touches', _HT,
   ('Rückenlage auf der Matte, Knie 90°, Füße flach (Sprunggelenke 25 cm auseinander); Kopf und Schultern abgehoben, '
    'Lende am Boden; Arme gestreckt neben dem Körper 5 cm über dem Boden.',
    {'R': 'Rumpf beugt seitlich nach rechts (Brustkorb 15°), die rechte Hand gleitet 15 cm seitlich nach unten zur '
          'rechten Ferse.', 'L': 'Gespiegelt nach links.'},
    'Schultern abgehoben, Becken, Füße.',
    'Becken, Lende und Füße am Boden.'),
   [['M', 'R', s(0.4)], ['R', 'M', s(0.4)], ['M', 'L', s(0.4)], ['L', 'M', s(0.4)]] * 3,
   {'cam': [0.0, -1.9, 1.20], 'target': [0.0, 0.05, 0.12], 'lens': 30},
   props=[__import__('geraete').matte((0.0, 0.05), laengs='y')],
   soll={'M': {'knieR': (90, 3), 'ellbogenR': (2, 4), 'becken': (None, None, 10)},
         'R': {'knieR': (90, 3), 'ellbogenR': (2, 4)}})


# ---------- #2117 Hüft-Crossover ----------
# Rückenlage flach (Kopf nach +y), Hüftgelenke HX_HIP hoch; Beine in der Tischposition (Oberschenkel senkrecht,
# Unterschenkel waagerecht zu den Füßen, Knie geschlossen); Arme 90° abgespreizt flach am Boden. Die Drehung dreht
# Becken und Beine (Lende zu einem Drittel) um die Längsachse des Rumpfs; rechts negativ.
HX_HIP = 0.10


def hip_cross(deg=0.0):
    from ablauf_lib import turn_about
    from lib import torso
    p = dict(torso(-90.0, head=-90.0), dx=0.0, dy=0.0, dz=0.0)
    h = _hip_mid(p)
    p.update(dx=-h[0], dy=-h[1], dz=HX_HIP - h[2])
    for sd, sx in (('L', 1), ('R', -1)):
        H = joint(p, 'thigh' + sd)
        p['thigh' + sd] = dir_to('thigh' + sd, [-sx * 0.10, 0.0, 1.0])        # Knie geschlossen
        p['shin' + sd] = dir_to('shin' + sd, [0.0, -1.0, 0.0])
        p['foot' + sd] = dir_to('foot' + sd, [0.0, -0.4, 1.0])
        for b in ('upperarm', 'forearm'):
            p[b + sd] = dir_to(b + sd, [sx * 1.0, 0.0, -0.08])
        p['hand' + sd] = dir_to('hand' + sd, [sx * 1.0, 0.0, -0.10])
    if deg:
        legs = [b + sd for sd in 'LR' for b in ('thigh', 'shin', 'foot')]
        p = turn_about(p, ['spine'], [0.0, 1.0, 0.0], deg / 3)
        p = turn_about(p, ['root'] + legs, [0.0, 1.0, 0.0], deg)
        # Das Becken rollt auf die Seite und hebt sich dabei; der Brustkorb bleibt liegen (Wirbelsäule neigt zurück)
        lift = 0.06 * abs(math.sin(math.radians(deg)))
        p['dz'] += lift
        S0 = _sh_mid(p)
        p = turn_about(p, UPPER, [1.0, 0.0, 0.0], -math.degrees(math.asin(lift / math.dist(S0, joint(p, 'spine')))))
    return p


_HX = {'M': hip_cross(), 'R': hip_cross(-75.0), 'L': hip_cross(75.0)}
mv('ex-hip-crossover', _HX,
   ('Rückenlage auf der Matte, Arme 90° abgespreizt flach am Boden; Knie geschlossen, Hüfte 90°, Knie 90°, '
    'Unterschenkel waagerecht in der Luft.',
    {'R': 'Die geschlossenen Knie sinken nach rechts: Becken (mit den Beinen) dreht 75° und rollt auf die rechte Seite, '
          'linke Gesäßhälfte hebt ab; Knie 26 cm hoch, 43 cm seitlich.', 'L': 'Gespiegelt nach links.'},
    'Schulterblätter und Arme am Boden, Knie geschlossen, Knie- und Hüftwinkel.',
    'Schultern, Arme und Hände am Boden.'),
   [['M', 'R', s(1.5)], ['R', 'R', s(0.5)], ['R', 'M', s(1.0)], ['M', 'L', s(1.5)], ['L', 'L', s(0.5)],
    ['L', 'M', s(1.0)]],
   {'cam': [0.0, -1.8, 1.20], 'target': [0.0, 0.10, 0.15], 'lens': 30},
   props=[__import__('geraete').matte((0.0, 0.25), laengs='y')],
   soll={'M': {'knieR': (90, 3), 'huefteR': (90, 8)}, 'R': {'knieR': (90, 3), 'becken_quer': (-75, 3)},
         'L': {'becken_quer': (75, 3)}})


# ---------- #2118 Kettlebell Windmill ----------
# Wie #2102, Neigung 70°, Becken 15 cm nach rechts hinten, Becken zur Neigeseite gekippt, bis das linke Knie 15°
# gebeugt ist (tilt −24,05°); linke Hand gleitet am Schienbein so tief, wie der gestreckte Arm reicht.
_KW = {'A': windmill(0.0, 0.0, 0.0, 'hang', head=20.0),
       'B': windmill(70.0, 50.0, 0.15, ('shin',), head=55.0, tilt=-24.05)}
mv('ex-kb-windmill', _KW,
   ('Kettlebell 12 kg mit gestrecktem rechtem Arm senkrecht über der Schulter, Kugel auf dem Unterarm (Kugelmitte '
    '188 cm); Füße 40 cm auseinander, beide 45° nach links gedreht; linker Arm hängt; Blick zur Kettlebell.',
    {'B': 'Unten: Becken 15 cm nach rechts hinten, Rumpf 70° aus der Hüfte nach links unten, Brust zur Seite geöffnet; '
          'rechtes Knie gestreckt, linkes 15°; linke Hand am Schienbein (35 cm hoch); Kettlebell senkrecht auf 161 cm.'},
    'Rechter Arm senkrecht und gestreckt, Blick zur Kettlebell.',
    'Füße flach am Boden.'),
   [['A', 'B', s(2.2)], ['B', 'B', s(0.4)], ['B', 'A', s(2.4)]],
   {'cam': [0.0, -3.6, 1.20], 'target': [0.0, 0.0, 1.00], 'lens': 36},
   props=kb_rack_props('R', '#2F6FD0'),
   soll={'A': {'knieR': (2, 3), 'ellbogenR': (0, 3)},
         'B': {'knieR': (3, 3), 'knieL': (15, 3), 'ellbogenR': (0, 3), 'ellbogenL': (2, 4)}})


# ---------- #2119 Kabel-Crunch kniend mit schrägen Drehungen ----------
# Kniestand (ablauf_anti_extension.kneel, Oberschenkel senkrecht), Becken root°; Wirbelsäule rollt ein (c = Einrollen
# des Brustkorbs gegen die Ausgangslage), Drehung turn° um die Rumpfachse; Hände an den Ohren, Ellbogen nach vorn
# unten. Gebaut mit Blick nach −y, danach um 90° gedreht: Blick nach +x, Turm dahinter bei −x.
KC_ROOT0, KC_ROOT1 = 20.0, 30.0


def kneel_crunch(c, turn=0.0):
    from ablauf_anti_extension import KN_X, KN_Z, TUCK_FOOT, TUCK_SHIN
    from ablauf_lib import hand_body, turn_about
    from lib import torso
    root = KC_ROOT0 + (KC_ROOT1 - KC_ROOT0) * c / 90.0
    p = dict(torso(root, spine=root + c * 0.5, chest=root + c, head=root + c + 10), dx=0.0, dy=0.0, dz=0.0)
    p['upperchest'] = root + c * 1.1
    h = _hip_mid(p)
    p.update(dx=-h[0], dy=-h[1], dz=KN_Z + 0.449 - h[2])
    for sd, sx in (('L', 1), ('R', -1)):
        H = joint(p, 'thigh' + sd)
        p['thigh' + sd] = dir_to('thigh' + sd, [sx * KN_X - H[0], -H[1], KN_Z - H[2]])
        p['shin' + sd] = dir_to('shin' + sd, TUCK_SHIN)
        p['foot' + sd] = dir_to('foot' + sd, TUCK_FOOT)
    if turn:
        cm, sm = _hip_mid(p), _sh_mid(p)
        p = turn_about(p, UPPER, [sm[i] - cm[i] for i in range(3)], turn)
    for sd in 'LR':
        p = hand_body(p, sd, (0.05, 0.20, 0.10), (1.0, -0.6, 0.2), hand=(0.0, 1.0, -0.3))
    return turned(p, 90.0)


def kc_props(start, rolle=(-0.60, 0.0, 2.00)):
    import geraete as G
    from ablauf_carry import _grip
    g = [(_grip(start, 'L')[i] + _grip(start, 'R')[i]) / 2 for i in range(3)]
    return G.mit_seil(G.kabelturm(rolle, 'rechts', 'hands', last=4), round(math.dist(rolle, g), 4)) + [
        G.matte((0.10, 0.0), laengs='x')]


KC_CURL = 58.0                        # Ellbogen sinken 45 cm
_KC = {'A': kneel_crunch(0.0), 'D': kneel_crunch(KC_CURL), 'DR': kneel_crunch(KC_CURL, -30.0),
       'DL': kneel_crunch(KC_CURL, 30.0)}
mv('ex-kneeling-cable-crunch-with-alternating-oblique-twists', _KC,
   ('Kniestand 60 cm vor dem Kabelturm (Rücken zum Turm), Knie hüftbreit, Oberschenkel senkrecht, Hüfte 20° gebeugt; '
    'Seil vom oberen Kabel (Rolle 200 cm, 20 kg), Seilenden neben den Ohren, Ellbogen nach vorn unten.',
    {'D': 'Eingerollt: Wirbelsäule beugt sich, Becken 30° vor, die Ellbogen sinken 45 cm vor die Knie.',
     'DR': 'Eingerollt mit 30° Drehung nach rechts: linker Ellbogen vor dem rechten Knie.',
     'DL': 'Gespiegelt nach links.'},
    'Hände an den Ohren, Oberschenkel senkrecht.',
    'Knie, Schienbeine und Zehen auf der Matte.'),
   [['A', 'D', s(0.75)], ['D', 'D', s(0.25)], ['D', 'A', s(1.0)],
    ['A', 'DR', s(0.75)], ['DR', 'DR', s(0.25)], ['DR', 'A', s(1.0)],
    ['A', 'DL', s(0.75)], ['DL', 'DL', s(0.25)], ['DL', 'A', s(1.0)]],
   {'cam': [2.0, -2.0, 0.80], 'target': [0.20, 0.0, 0.65], 'lens': 30},
   props=kc_props(_KC['A']),
   soll={'A': {'knieR': (108, 4), 'ellbogenR': (150, 8)}, 'D': {'knieR': (108, 4)}})


# ---------- #2120 Landmine-Rotation ----------
# Stand schulterbreit (Knie 15°), Hände übereinander am Hülsenende der Langhantel (LM_R vom Drehpunkt der Landmine,
# 5 cm über dem Boden). Mitte: Arme gestreckt, Griff 135 cm vor dem Brustbein, Stange 40° steigend; daraus der Abstand
# des Drehpunkts LM_D. Umkehr: Becken 30°, Brustkorb 60° gedreht, Arme gestreckt; der Griff bleibt auf der Kugel um den
# Drehpunkt. Mit gestreckten Armen erreicht er sie nur, wenn der Rumpf aus der Hüfte vorneigt (lm_lean).
LM_R = 2.10                                    # Drehpunkt bis Griffmitte (Hülse 1,785–2,20 m)
LM_Z = 0.05                                    # Drehpunkt über dem Boden
LM_MID_Z = 1.35


def _rotz(v, deg):
    a = math.radians(deg)
    return [v[0] * math.cos(a) - v[1] * math.sin(a), v[0] * math.sin(a) + v[1] * math.cos(a), v[2]]


def lm_pose(total, gz, lean=0.0):
    """Becken total/2, Brust total gedreht (rechts negativ), Rumpf lean° vorgeneigt; Arme gestreckt in Blickrichtung
    der Brust, Hände übereinander (links oben) mit der Griffmitte gz hoch. Pose und Griffmitte."""
    from ablauf_carry import _arm_len, arm_exact
    from ablauf_lib import body, turn_about
    from lib import BONES
    pd = total / 2.0
    p = body((0.0, 0.0, WC_HIP), lean, head=0)
    up = [b for b in BONES if not b.startswith(('thigh', 'shin', 'foot'))]
    p = turn_about(p, up, [0.0, 0.0, 1.0], pd)
    p = turn_about(p, UPPER, [0.0, 0.0, 1.0], total - pd)
    c = _hip_mid(p)
    p['dx'] -= c[0]
    p['dy'] -= c[1]
    p['dz'] += WC_HIP - c[2]
    for sd, sx in (('L', 1), ('R', -1)):
        spin = pd if (sd == 'L') == (pd < 0) else 0.0      # die Ferse des anderen Fußes dreht ein
        p = ankle_to(p, sd, [sx * 0.17, 0.0, LG_ANK], pole=_rotz([sx * 0.15, -1.0, 0.0], pd * 0.6))
        p['foot' + sd] = dir_to('foot' + sd, _rotz(FOOT_STAND, spin))
    S = {'L': joint(p, 'upperarmL'), 'R': joint(p, 'upperarmR')}
    M_ = [(S['L'][i] + S['R'][i]) / 2 for i in range(3)]
    a = math.radians(total)
    f, lat = [math.sin(a), -math.cos(a)], [math.cos(a), math.sin(a)]
    g = {}
    for sd, sx in (('L', 1), ('R', -1)):
        off = [sx * 0.012 * lat[0], sx * 0.012 * lat[1], 0.02 if sd == 'L' else -0.02]
        d = [M_[i] + off[i] - S[sd][i] for i in range(3)]
        L = _arm_len(sd) - 1e-4
        sd_ = d[0] * lat[0] + d[1] * lat[1]
        reach = math.sqrt(L * L - sd_ ** 2 - (S[sd][2] - gz - off[2]) ** 2) - (d[0] * f[0] + d[1] * f[1])
        g[sd] = [M_[0] + off[0] + f[0] * reach, M_[1] + off[1] + f[1] * reach, gz + off[2]]
        p = arm_exact(p, sd, g[sd], [sx * lat[0] * 0.6, sx * lat[1] * 0.6, -1.0])
    return p, [(g['L'][i] + g['R'][i]) / 2 for i in range(3)]


def lm_pivot():
    g = lm_pose(0.0, LM_MID_Z)[1]
    return (0.0, g[1] - math.sqrt(LM_R ** 2 - (LM_MID_Z - LM_Z) ** 2), LM_Z)


def with_landmine(p, g, P):
    """Pose-Punkte der Stange vom Drehpunkt P durch die Griffmitte g: LM0 Drehpunkt, LM1 Ende der Hülse der Landmine,
    LM2/LM3 Innenbund, LM4/LM5 äußerer Bund, LM6/LM7 Scheibe 5 kg, LM8 Stangenende."""
    u = _unit([g[i] - P[i] for i in range(3)])
    q = dict(p)
    for k, r in enumerate((0.0, 0.30, 0.415, 0.445, 1.755, 1.785, 1.79, 1.81, 2.20)):
        q.update({'LM%d%s' % (k, ax): P[i] + r * u[i] for i, ax in enumerate('xyz')})
    return q


def lm_solve(total, gz, P):
    """Neigung des Rumpfs, mit der die Griffmitte gz hoch auf der Kugel um den Drehpunkt liegt."""
    return _bisect(lambda l: math.dist(lm_pose(total, gz, l)[1], P) - LM_R, -15.0, 45.0)


LM_P = (0.0, -2.2332, 0.05)                   # lm_pivot(): 223 cm vor der Figur
LM_LEAN = {0.25: -3.57, 0.5: 1.28, 0.75: 13.84, 1.0: 36.80}   # lm_solve(−60 t, 1,35 − 0,45 t, LM_P)


def landmine_rotation():
    out = {'M': with_landmine(*lm_pose(0.0, LM_MID_Z), LM_P)}
    for sg, x in ((-1, 'R'), (1, 'L')):
        for k, (t, l) in enumerate(sorted(LM_LEAN.items()), 1):
            name = x if t == 1.0 else x + str(k)
            out[name] = with_landmine(*lm_pose(sg * 60.0 * t, LM_MID_Z - 0.45 * t, l), LM_P)
    return out


_LM = landmine_rotation()
mv('ex-landmine-rotation', _LM,
   ('Stand schulterbreit, Knie 15°, 223 cm vor dem Drehpunkt der Landmine (5 cm über dem Boden); Langhantel 20 kg mit '
    '5-kg-Scheibe, beide Hände übereinander am Hülsenende, Arme gestreckt, Griff 135 cm hoch vor dem Brustbein, Stange '
    '40° steigend.',
    {'R': 'Becken 30°, Brustkorb 60° nach rechts gedreht, linke Ferse dreht ein; die gestreckten Arme führen das '
          'Stangenende im Bogen neben die rechte Hüfte (90 cm hoch), der Rumpf neigt sich dabei 37° aus der Hüfte vor.',
     'L': 'Gespiegelt nach links.'},
    'Arme gestreckt; Füße am Platz.',
    'Ellbogen beugen.'),
   [['M', 'R', s(1.0), ['R1', 'R2', 'R3']], ['R', 'M', s(1.0), ['R3', 'R2', 'R1']],
    ['M', 'L', s(1.0), ['L1', 'L2', 'L3']], ['L', 'M', s(1.0), ['L3', 'L2', 'L1']]],
   {'cam': [-2.4, -2.9, 1.60], 'target': [-0.10, -0.90, 0.85], 'lens': 31},
   props=__import__('geraete').landmine(LM_P),
   soll={'M': {'knieR': (15, 3), 'ellbogenR': (0, 4), 'griffR': (None, None, 133)},
         'R': {'ellbogenR': (0, 4), 'ellbogenL': (0, 4), 'griffR': (None, None, 88)}})


# ---------- #2121 Medizinball-Übergabe Rücken an Rücken ----------
# Figur und Partner (neutrale graue Gliederpuppe aus Pose-Punkten) stehen Rücken an Rücken, Hüftmitten MB_GAP
# auseinander, Stand wie die Landmine-Rotation (Knie 15°). Gedreht wird je zur Hälfte im Becken und im Brustkorb.
# Übergabe seitlich auf halbem Weg: der Gebende hält den Ball an den Seiten (quer zur eigenen Brust), der Nehmende
# greift oben und unten. Höhe und Abstand der Übergabe folgen aus der Armlänge (MB_HAND).
MB_GAP = 0.65                                  # 75 cm: die Hände erreichen die Übergabe nicht
MB_R = 0.15                                    # Medizinball Ø 30 cm
MB_HAND = (0.30, 1.15)                         # Übergabe: 30 cm seitlich (x), 115 cm hoch
MB_FRONT = (0.26, 1.13)                        # gehaltener Ball: 26 cm vor der Hüftmitte, Ellbogen 90°
PARTNER = '#8A8F99'
PARTNER_R = {'thigh': 0.065, 'shin': 0.048, 'foot': 0.035, 'spine': 0.11, 'chest': 0.12, 'upperchest': 0.12,
             'neck': 0.05, 'clav': 0.04, 'upperarm': 0.045, 'forearm': 0.038, 'hand': 0.03}


def mb_body(total):
    """Stand, Becken total/2 und Brust total gedreht (links +); Hüftmitte über (0, 0)."""
    from ablauf_lib import body, turn_about
    from lib import BONES
    pd = total / 2.0
    p = body((0.0, 0.0, WC_HIP), 0, head=0)
    up = [b for b in BONES if not b.startswith(('thigh', 'shin', 'foot'))]
    p = turn_about(p, up, [0.0, 0.0, 1.0], pd)
    p = turn_about(p, UPPER, [0.0, 0.0, 1.0], total - pd)
    c = _hip_mid(p)
    p['dx'] -= c[0]
    p['dy'] -= c[1]
    p['dz'] += WC_HIP - c[2]
    for sd, sx in (('L', 1), ('R', -1)):
        spin = pd if (sd == 'L') == (pd < 0) else 0.0
        p = ankle_to(p, sd, [sx * 0.17, 0.0, LG_ANK], pole=_rotz([sx * 0.15, -1.0, 0.0], pd * 0.6))
        p['foot' + sd] = dir_to('foot' + sd, _rotz(FOOT_STAND, spin))
    return p


def mb_hold(p, total, B, grip):
    """Hände an den Ball mit Mitte B (Weltpunkt): grip 'side' = links und rechts quer zur Brust, 'top' = rechte Hand
    oben, linke unten; ohne B Hände locker vor dem Bauch."""
    a = math.radians(total)
    f, lat = [math.sin(a), -math.cos(a), 0.0], [math.cos(a), math.sin(a), 0.0]
    if B is None:
        B, grip = [MB_FRONT[0] * f[0], MB_FRONT[0] * f[1], MB_FRONT[1]], 'side'
    for sd, sx in (('L', 1), ('R', -1)):
        if grip == 'side':
            t = [B[i] + sx * (MB_R + 0.02) * lat[i] for i in range(3)]
            pole = [sx * lat[0] - 0.2 * f[0], sx * lat[1] - 0.2 * f[1], -1.0]
            hand = [f[0] - sx * 0.6 * lat[0], f[1] - sx * 0.6 * lat[1], 0.3]
        else:
            t = [B[0], B[1], B[2] + (-sx) * (MB_R + 0.02)]
            pole = [sx * lat[0], sx * lat[1], -0.6]
            hand = [f[0], f[1], 0.0]
        p = hand_to(p, sd, t, pole, hand=hand)
    return p


def mb_side(sign):
    """Ballmitte der Übergabe: links (sign +1, x positiv) oder rechts, auf halbem Weg zum Partner."""
    return [sign * MB_HAND[0], MB_GAP / 2.0, MB_HAND[1]]


def partner_points(q, pt='Q'):
    """Pose-Punkte der Partnerfigur: Anfang und Ende jedes Knochens (<pt><Knochen>0/1)."""
    from lib import fk
    out = {}
    for n, (h, e) in fk(q, ROOT0).items():
        for k, v in (('0', h), ('1', e)):
            out.update({pt + n + k + ax: v[i] for i, ax in enumerate('xyz')})
    return out


def partner_props(pt='Q'):
    from geraete import rohr
    out = []
    for n in ('thigh', 'shin', 'foot', 'clav', 'upperarm', 'forearm', 'hand'):
        for sd in 'LR':
            r = PARTNER_R[n]
            out.append(rohr('p:%s%s%s0' % (pt, n, sd), 'p:%s%s%s1' % (pt, n, sd), r, PARTNER))
            out.append({'t': 'ball', 'r': r, 'pt': '%s%s%s1' % (pt, n, sd), 'color': PARTNER})
    for n in ('spine', 'chest', 'upperchest', 'neck'):
        out.append(rohr('p:%s%s0' % (pt, n), 'p:%s%s1' % (pt, n), PARTNER_R[n], PARTNER))
    out.append(rohr('p:%sthighL0' % pt, 'p:%sthighR0' % pt, 0.09, PARTNER))          # Becken
    out.append(rohr('p:%sthighL0' % pt, 'p:%sspine0' % pt, 0.10, PARTNER))
    out.append(rohr('p:%sthighR0' % pt, 'p:%sspine0' % pt, 0.10, PARTNER))
    out.append({'t': 'ball', 'r': 0.11, 'pt': '%shead1' % pt, 'color': PARTNER})
    return out


def mb_front(total, partner=False):
    """Weltpunkt des vor dem Bauch gehaltenen Balls."""
    a = math.radians(total)
    if partner:
        return [-MB_FRONT[0] * math.sin(a), MB_GAP + MB_FRONT[0] * math.cos(a), MB_FRONT[1]]
    return [MB_FRONT[0] * math.sin(a), -MB_FRONT[0] * math.cos(a), MB_FRONT[1]]


def mb_frame(tf, tq, f_grip=None, q_grip=None, ball=None):
    """tf, tq: Drehung von Figur und Partner (je im eigenen Rahmen, links +); f_grip/q_grip: Griff am Ball ('side',
    'top') oder None (Hände frei vor dem Bauch); ball: Weltpunkt der Ballmitte, sonst vor dem Bauch des Haltenden."""
    if ball is None:
        ball = mb_front(tf) if f_grip else mb_front(tq, True)
    p = mb_hold(mb_body(tf), tf, ball if f_grip else None, f_grip)
    q = mb_hold(mb_body(tq), tq, [-ball[0], MB_GAP - ball[1], ball[2]] if q_grip else None, q_grip)
    q = turned(q, 180.0)
    q['dy'] += MB_GAP
    p.update(partner_points(q))
    return dict(p, BALLx=ball[0], BALLy=ball[1], BALLz=ball[2])


_MB = {'A': mb_frame(0.0, 0.0, 'side'),
       'G1': mb_frame(45.0, -45.0, 'side'),
       'G': mb_frame(90.0, -90.0, 'side', 'top', mb_side(1)),
       'M1': mb_frame(45.0, -45.0, None, 'side'),
       'M': mb_frame(0.0, 0.0, None, 'side'),
       'M2': mb_frame(-45.0, 45.0, None, 'side'),
       'E': mb_frame(-90.0, 90.0, 'top', 'side', mb_side(-1)),
       'T1': mb_frame(-45.0, 45.0, 'side')}
mv('ex-medicine-ball-full-twist', _MB,
   ('Rücken an Rücken mit einem Partner (graue Figur, Hüftmitten 65 cm auseinander), Stand schulterbreit, Knie 15°; '
    'Medizinball 6 kg (Ø 30 cm) an den Seiten gefasst vor dem Bauch (Mitte 113 cm hoch), Ellbogen 90°.',
    {'G': 'Becken 45°, Brust weitere 45° nach links (90°): Ball neben der linken Seite auf halbem Weg zum Partner '
          '(115 cm hoch); der Partner hat sich nach seiner rechten Seite gedreht und greift oben und unten.',
     'M': 'Beide zur Mitte: der Partner hält den Ball, die Figur hat die Hände frei vor dem Bauch.',
     'E': 'Beide 90° zur anderen Seite: der Partner reicht den Ball an der rechten Seite, die Figur greift oben und '
          'unten und dreht mit ihm zur Mitte.'},
    'Füße am Platz.',
    'Nur Armarbeit ohne Drehung.'),
   [['A', 'G', s(1.0), ['G1']], ['G', 'E', s(1.0), ['M1', 'M', 'M2']], ['E', 'A', s(1.0), ['T1']]] * 2,
   {'cam': [2.4, -1.4, 2.60], 'target': [0.0, 0.32, 0.85], 'lens': 30},
   props=[{'t': 'ball', 'r': MB_R, 'pt': 'BALL', 'color': '#3A2F2B'}] + partner_props(),
   soll={'A': {'knieR': (15, 3), 'ellbogenR': (90, 6), 'ellbogenL': (90, 6)},
         'G': {'ellbogenL': (10, 8)}, 'M': {'knieR': (15, 3)}})


# ---------- #2122 Medizinball-Twist ----------
# Sitz wie die Rumpfrotation (#2108), aber Fersen am Boden und Rumpf 45° zurück; der Ball (Ø 30 cm) wird an den Seiten
# gehalten (Hände quer zur Brust), vorn 30 cm vor dem Brustbein, an den Umkehrpunkten neben der Hüfte knapp über dem Boden.
MT_LEAN = -45.0


def ball_sides(p, B, r=0.15):
    """Hände an den Seiten eines Balls mit Mitte B, quer zur Brust; Ball-Punkt BALL."""
    from lib import chest_frame
    x = chest_frame(p, ROOT0)[3]
    lat = _unit([x[0], x[1], 0.0])
    for sd, sx in (('L', 1), ('R', -1)):
        t = [B[i] + sx * (r + 0.02) * lat[i] for i in range(3)]
        p = hand_to(p, sd, t, [sx * lat[0], sx * lat[1], -1.0], hand=[-sx * lat[0] * 0.5, -sx * lat[1] * 0.5 - 0.5, 0.4])
    return dict(p, BALLx=B[0], BALLy=B[1], BALLz=B[2])


def mt_pose(turn=0.0, B=None):
    from lib import at, chest_frame
    p = v_sit(MT_LEAN, turn, ank=LG_ANK)
    if B is None:
        B = at(chest_frame(p, ROOT0), 0.38, -0.19, 0.0)
    return ball_sides(p, B)


_MT = {'M': mt_pose(), 'R': mt_pose(-50.0, [-0.30, 0.0, 0.20]), 'L': mt_pose(50.0, [0.30, 0.0, 0.20])}
mv('ex-medicine-ball-twist', _MT,
   ('Sitz auf dem Gesäß auf der Matte, Rumpf 45° zurück, Knie 90°, Fersen am Boden; Medizinball 6 kg (Ø 30 cm) an den '
    'Seiten gehalten, 30 cm vor dem Brustbein (Mitte 63 cm hoch), Ellbogen 90°.',
    {'R': 'Schultern drehen 50° nach rechts; der Ball liegt neben der rechten Hüfte, 30 cm rechts der Mitte, 5 cm über dem '
          'Boden.', 'L': 'Gespiegelt nach links.'},
    'Becken, Füße, Rumpfneigung.',
    'Gesäß und Fersen am Boden.'),
   [['M', 'R', s(0.7)], ['R', 'M', s(0.7)], ['M', 'L', s(0.7)], ['L', 'M', s(0.7)]] * 2,
   {'cam': [0.0, -2.4, 0.70], 'target': [0.0, -0.05, 0.35], 'lens': 34},
   props=[{'t': 'ball', 'r': 0.15, 'pt': 'BALL', 'color': '#3A2F2B'},
          __import__('geraete').matte((0.0, 0.0), laengs='y')],
   soll={'M': {'knieR': (90, 3), 'ellbogenR': (91, 6), 'ellbogenL': (91, 6)},
         'R': {'ellbogenL': (2, 4)}, 'L': {'ellbogenR': (2, 4)}})


# ---------- #2123 Seitliche Crunches am Boden ----------
# Rechte Seitlage (aus dem Stand über tilt gy −90: Kopf −x, Füße +x, Bauch −y): Beine übereinander, Hüfte 20°, Knie 30°
# gebeugt; das rechte Hüftgelenk liegt OC_HIP über der Matte und bleibt. Die Seitbeuge nach links hebt den Brustkorb;
# linke Hand am Hinterkopf (Ellbogen zur Decke), rechte Hand flach vor der Brust auf der Matte.
OC_HIP = 0.10
OC_HAND = (-0.42, -0.30)                       # rechte Hand am Boden (x, y)


def oblique_floor(bend):
    from ablauf_lib import body, hand_body
    from lib import tilt
    p = body((0.0, 0.0, 0.9), 0, head=0)
    a, k = math.radians(20.0), math.radians(50.0)
    for sd, sx in (('L', 1), ('R', -1)):
        h = joint(p, 'thigh' + sd)
        p['thigh' + sd] = dir_to('thigh' + sd, [-sx * 0.02, -math.sin(a), -math.cos(a)])
        p['shin' + sd] = dir_to('shin' + sd, [-sx * 0.02, math.sin(k - a), -math.cos(k - a)])
        p['foot' + sd] = dir_to('foot' + sd, [0.0, -0.95, -0.1])
    if bend:
        p = side_bend(p, -bend)
    p = hand_body(p, 'L', (-0.06, 0.20, 0.08), (0.0, 0.3, 1.0), hand=(0.6, 0.6, -0.6))
    p = tilt(p, gy=-90)
    p = dict(p, dx=0.0, dy=0.0, dz=0.0)
    H = joint(p, 'thighR')
    p = dict(p, dx=-H[0], dy=-H[1], dz=OC_HIP - H[2])
    return hand_to(p, 'R', [OC_HAND[0], OC_HAND[1], 0.05], (0.0, -0.3, 1.0), hand=[-0.3, -1.0, -0.1])


OC_BEND = (18.64, 50.83)    # Seitbeuge: rechtes Schultergelenk 12 cm über der Matte; Schultermitte 15 cm höher
_OC = {'A': oblique_floor(OC_BEND[0]), 'B': oblique_floor(OC_BEND[1])}
mv('ex-oblique-crunches-on-the-floor', _OC,
   ('Rechte Seitlage auf der Matte, Beine übereinander, Hüfte 20°, Knie 30° gebeugt; rechte Hand flach vor der Brust '
    'am Boden, linke Hand am Hinterkopf, Ellbogen zur Decke.',
    {'B': 'Seitbeuge nach links um 32°: der Brustkorb hebt sich 15 cm, der linke Ellbogen wandert 34 cm Richtung '
          'Becken und 12 cm höher; halten.'},
    'Becken, Beine.',
    'Rechte Beckenseite und Beine auf der Matte.'),
   [['A', 'B', s(1.0)], ['B', 'B', s(1.0)], ['B', 'A', s(1.0)]] * 2,
   {'cam': [-0.25, -2.6, 0.50], 'target': [-0.25, 0.0, 0.25], 'lens': 32}, ground='floor',
   props=[__import__('geraete').matte((-0.05, -0.05))],
   soll={'A': {'hueftR': (None, None, 10), 'schulterR': (None, None, 12)},
         'B': {'hueftR': (None, None, 10), 'ellbogenR': (93, 6)}})


# ---------- #2124 Schräge Crunches (Füße auf der Bank) ----------
# Rückenlage (Kopf +y) wie heel_touch, Hüftgelenke 10 cm; Unterschenkel waagerecht flach auf dem Polster einer quer
# stehenden Flachbank (44 cm): das Kniegelenk liegt 5,5 cm über dem Polster, also 49,5 cm hoch, der Oberschenkel steigt
# OB_HIP (Hüfte und Knie je 62° gebeugt; 90/90 brauchte eine 49 cm hohe Fläche). Einrollen um c° (Brustkorb) und Drehung um die Rumpfachse;
# rechte Fingerspitzen am rechten Ohr, linker Arm gestreckt 45° vom Körper am Boden.
OB_HIP = math.asin((0.44 + 0.055 - HT_HIP) / 0.449)
OB_KNEE = [0.0, -0.449 * math.cos(OB_HIP), HT_HIP + 0.449 * math.sin(OB_HIP)]


def oblique_crunch(c, turn=0.0, elbow=(0.0, 0.3, 1.0)):
    from ablauf_lib import hand_body, turn_about
    from ablauf_carry import _arm_len
    from lib import torso
    p = dict(torso(-90.0, spine=-90.0 + c * 0.4, chest=-90.0 + c, head=-90.0 + c + 15.0), dx=0.0, dy=0.0, dz=0.0)
    p['upperchest'] = -90.0 + c * 1.1
    h = _hip_mid(p)
    p.update(dx=-h[0], dy=-h[1], dz=HT_HIP - h[2])
    if turn:
        cm, sm = _hip_mid(p), _sh_mid(p)
        p = turn_about(p, UPPER, [sm[i] - cm[i] for i in range(3)], turn)
    shin = [0.0, -1.0, 0.0]
    for sd, sx in (('L', 1), ('R', -1)):
        H = joint(p, 'thigh' + sd)
        p['thigh' + sd] = dir_to('thigh' + sd, [0.0, -math.cos(OB_HIP), math.sin(OB_HIP)])
        p['shin' + sd] = dir_to('shin' + sd, shin)
        p['foot' + sd] = dir_to('foot' + sd, [0.0, -0.2, 1.0])
    p = hand_body(p, 'R', (0.0, 0.16, 0.08), elbow, hand=(0.0, 1.0, 0.3))
    S = joint(p, 'upperarmL')
    r = _arm_len('L') - 1e-3
    a = math.radians(45.0)
    hz = 0.05
    d = math.sqrt(max(r * r - (S[2] - hz) ** 2, 0.0))
    return hand_to(p, 'L', [S[0] + d * math.sin(a), S[1] - d * math.cos(a), hz], (1.0, 0.0, 0.5), hand=[0.7, -0.7, 0.0])


OB_CURL = 43.91                       # rechtes Schultergelenk 25 cm über der Ausgangslage (bei 35° Drehung)
_OB = {'A': oblique_crunch(0.0), 'B': oblique_crunch(OB_CURL, 35.0, (0.8, 0.0, -0.6))}
mv('ex-oblique-crunches', _OB,
   ('Rückenlage auf der Matte, Unterschenkel waagerecht auf einer quer stehenden Flachbank (Polster 44 cm), Hüfte und '
    'Knie 62° gebeugt; rechte Fingerspitzen am rechten Ohr, Ellbogen zur Seite; linker Arm gestreckt 45° vom Körper am '
    'Boden.',
    {'B': 'Rumpf rollt ein (Brustkorb 44°) und dreht 35° nach links: die rechte Schulter hebt sich 25 cm, der rechte '
          'Ellbogen zeigt zum linken Knie (61 cm davor).'},
    'Becken, Beine auf der Bank, linke Schulter und linker Arm am Boden.',
    'Hand zieht den Kopf.'),
   [['A', 'B', s(1.0)], ['B', 'B', s(0.4)], ['B', 'A', s(1.0)]] * 2,
   {'cam': [-1.9, 1.0, 1.10], 'target': [0.0, -0.05, 0.30], 'lens': 30}, ground='floor',
   props=[__import__('geraete').matte((0.0, 0.25), laengs='y'),
          *__import__('geraete').flachbank(0.0, -0.45, laengs='x')],
   soll={'A': {'becken': (None, None, 10), 'knieR': (62, 3)},
         'B': {'becken': (None, None, 10), 'knieR': (62, 3)}})


# ---------- #2125 Einarmige Seitbeugen am oberen Kabel ----------
# Stand hüftbreit (Füße ±10 cm), Turm rechts (Rolle 200 cm); rechte Hand im Untergriff neben der rechten Schulter,
# Ellbogen an der Seite, Arm fest im Rahmen der Brust; linke Hand am Beckenkamm. Seitbeuge nur der Wirbelsäule.
HC_ROLLE = (-0.40, 0.0, 2.00)


def high_cable_bend(side):
    from ablauf_lib import BECKENKAMM, hand_body
    p = stand_trunk(side, x=0.10)
    p = hand_body(p, 'R', (0.11, -0.03, 0.21), (-0.1, -1.0, 0.3), hand=(0.2, 1.0, -0.2))
    return hand_body(p, 'L', *BECKENKAMM)


def hc_props(start):
    import geraete as G
    from ablauf_carry import _grip
    return G.mit_seil(G.kabelturm(HC_ROLLE, 'rechts', 'handR', last=3), round(math.dist(HC_ROLLE, _grip(start, 'R')), 4)) + [
        {'t': 'handle', 'hand': 'R', 'len': 0.13}]


_HC = {'A': high_cable_bend(0.0), 'R': high_cable_bend(-20.0), 'L': high_cable_bend(10.0)}
mv('ex-one-arm-high-pulley-cable-side-bends', _HC,
   ('Stand hüftbreit 40 cm links vom Kabelturm (Rolle oben 200 cm, Einhandgriff, 15 kg); rechte Hand im Untergriff neben '
    'der rechten Schulter (Griff 141 cm), Ellbogen an der Seite; linke Hand an der linken Hüfte.',
    {'R': 'Rumpf beugt sich 20° nach rechts, der Arm bleibt fest am Körper: der Griff sinkt 9 cm.',
     'L': 'Zurück bis 10° nach links (Dehnung), Griff 144 cm.'},
    'Arm am Körper, Becken.',
    'Zug mit dem Arm.'),
   [['A', 'R', s(1.0)], ['R', 'L', s(2.0)], ['L', 'R', s(1.0)], ['R', 'A', s(1.5)]],
   {'cam': [0.0, -3.4, 1.30], 'target': [-0.10, 0.0, 1.10], 'lens': 32},
   props=hc_props(_HC['A']),
   soll={'A': {'griffR': (None, None, 141)}, 'R': {'schultern_quer': (-20, 2), 'becken_quer': (0, 1)}})


# ---------- #2126 Scheiben-Twist ----------
# Sitz wie v_sit, Rumpf 30° zurück, Knie 30°, Fersen 15 cm über dem Boden, Knöchel gekreuzt (rechts oben); Hantelscheibe
# 10 kg (Ø 33 cm, 2,5 cm dick) senkrecht, an beiden Rändern gefasst, Fläche zur Brust (Pose-Punkte PL0/PL1).
PT_R = 0.165
PT_KNEE = 38.0                                 # Knie rechts 29°, links 36° (Knöchel gekreuzt)


def plate_twist(turn, C):
    p = v_sit(-30.0, turn, knee=PT_KNEE, ank=0.20)
    for sd, x, z in (('L', -0.03, 0.20), ('R', 0.03, 0.265)):
        A_ = joint(p, 'foot' + sd)
        p = ankle_to(p, sd, [x, A_[1], z], pole=(0.0, -0.3, 1.0))
        p['foot' + sd] = dir_to('foot' + sd, [0.0, -0.9, 0.3])
    a = math.radians(turn)
    n, lat = [math.sin(a), -math.cos(a), 0.0], [math.cos(a), math.sin(a), 0.0]
    for sd, sx in (('L', 1), ('R', -1)):
        t = [C[i] + sx * (PT_R + 0.01) * lat[i] for i in range(3)]
        p = hand_to(p, sd, t, [sx * lat[0], sx * lat[1], -1.0], hand=[n[0] * 0.3 - sx * lat[0], n[1] * 0.3 - sx * lat[1], 0.0])
    q = dict(p)
    for k, sg in (('0', -1), ('1', 1)):
        q.update({'PL' + k + ax: C[i] + sg * 0.0125 * n[i] for i, ax in enumerate('xyz')})
    return q


_PT = {'M': plate_twist(0.0, [0.0, -0.25, 0.40]), 'R': plate_twist(-60.0, [-0.30, 0.0, 0.265]),
       'L': plate_twist(60.0, [0.30, 0.0, 0.265])}
mv('ex-plate-twist', _PT,
   ('Sitz auf dem Gesäß auf der Matte, Rumpf 30° zurück, Beine gekreuzt (rechter Knöchel über dem linken), Knie 30° '
    'gebeugt, Fersen 15 cm über dem Boden; Hantelscheibe 10 kg (Ø 33 cm) senkrecht an beiden Rändern gefasst, Mitte 40 cm '
    'hoch vor dem Bauch, Ellbogen 30°.',
    {'R': 'Schultern drehen 60° nach rechts, die Scheibe steht neben der rechten Hüfte, Unterkante 10 cm über dem Boden.',
     'L': 'Gespiegelt nach links.'},
    'Beine in der Luft, Becken.',
    'Fersen setzen ab.'),
   [['M', 'R', s(0.8)], ['R', 'M', s(0.8)], ['M', 'L', s(0.8)], ['L', 'M', s(0.8)]],
   {'cam': [0.0, -2.4, 0.70], 'target': [0.0, -0.10, 0.35], 'lens': 34},
   props=[{'t': 'line', 'from': 'p:PL0', 'to': 'p:PL1', 'r': PT_R, 'color': '#24272F'},
          __import__('geraete').matte((0.0, -0.10), laengs='y')],
   soll={'M': {'ellbogenR': (30, 8), 'ellbogenL': (30, 8), 'knieR': (29, 3), 'knoechelL': (None, None, 20)},
         'R': {'knoechelL': (None, None, 20)}})


# ---------- #2127 Liegestütz mit Drehung ----------
# Wie #2047 (ablauf_anti_rotation ps_*), aber unten tiefer: Brust 8 cm über dem Boden (Schultergelenke 30 cm, Brustkorb
# mit Muskeln 22 cm tief, PR_BOTTOM); die zweite Wiederholung dreht zur anderen Seite (mirror).
PR_BOTTOM = 9.74                        # Neigung: Schultergelenke 30 cm, Brust (22 cm tiefer) 8 cm über dem Boden
_UPB = ('root', 'spine', 'chest', 'upperchest', 'neck', 'head')


def mirror(p):
    """Pose an der Mittelebene spiegeln: Seitenknochen tauschen, Seitneigung und Drehung des Rumpfs umkehren."""
    from lib import BONES
    q = dict(p)
    for n in BONES:
        if n in _UPB:
            v = p.get(n, 0.0)
            if isinstance(v, (list, tuple)):
                v = list(v) + [0.0] * (3 - len(v))
                q[n] = [v[0], -v[1], -v[2]]
        elif n.endswith('L'):
            q[n], q[n[:-1] + 'R'] = p.get(n[:-1] + 'R', 0.0), p.get(n, 0.0)
    q['dx'] = -p.get('dx', 0.0)
    return q


def push_up_rotation():
    import ablauf_anti_rotation as AR
    from ablauf_lib import turn
    P = {'T': AR.ps_top(), 'B': turn(AR.ps_bottom(PR_BOTTOM), ['neck', 'head'], -15.0, 'x'),   # Kopf hoch: Helm frei
         'Q1': AR.ps_side(30), 'Q2': AR.ps_side(60),
         'SP': AR.ps_side(90, True, 45)}
    for k in ('Q1', 'Q2', 'SP'):
        P[k + 'L'] = mirror(P[k])
    return P


_PR = push_up_rotation()
mv('ex-push-up-rotations', _PR,
   ('Hoher Stütz auf den Zehen, Hände flach 40 cm auseinander unter den Schultern, Füße hüftbreit, Körper gerade '
    '(Schultergelenke 59 cm).',
    {'B': 'Liegestütz: der gerade Körper sinkt, bis die Brust 8 cm über dem Boden ist (Schultergelenke 30 cm, '
          'Ellbogen 123°, 45° vom Rumpf weg); hoch.',
     'SP': 'Der Körper dreht als Brett 90° nach rechts auf die linke Hand und die Fußaußenkanten, rechter Arm '
           'senkrecht zur Decke (Hand 150 cm), Blick zur Hand; zurück.',
     'SPL': 'Nach dem nächsten Liegestütz zur anderen Seite: auf die rechte Hand, linker Arm nach oben.'},
    'Stützhand, Körperlinie.',
    'Hüfte knickt.'),
   [['T', 'B', s(0.7)], ['B', 'T', s(0.6)], ['T', 'SP', s(0.8), ['Q1', 'Q2']], ['SP', 'T', s(0.9), ['Q2', 'Q1']],
    ['T', 'B', s(0.7)], ['B', 'T', s(0.6)], ['T', 'SPL', s(0.8), ['Q1L', 'Q2L']], ['SPL', 'T', s(0.9), ['Q2L', 'Q1L']]],
   {'cam': [-2.3, -2.8, 0.80], 'target': [0.0, -0.70, 0.45], 'lens': 32}, ground='floor',
   props=[__import__('geraete').matte((0.05, -0.65), laengs='y')],
   soll={'T': {'ellbogenR': (2, 3), 'schulterR': (None, None, 59)},
         'B': {'schulterR': (None, None, 30), 'huefteR': (5, 4)},
         'SP': {'ellbogenR': (2, 4)}, 'SPL': {'ellbogenL': (2, 4)}})


# ---------- #2128 Brustwirbel-Rotation im Vierfüßlerstand ----------
# Vierfüßlerstand (ablauf_hip_abduction.quad_stance); Brustkorb, Kopf, Schultergürtel und Arme drehen um die Achse
# Lende–linke Schulter (rot > 0: rechte Schulter nach oben), so bleibt die Stützschulter über der Hand; Becken bleibt; die linke Hand bleibt am Boden stehen,
# die rechten Fingerspitzen am Hinterkopf (Ellbogen nach außen oder beim Einfädeln unter die Brust).
def thoracic_rotation(rot, thread=False):
    from ablauf_hip_abduction import quad_stance
    from ablauf_lib import hand_body, turn_about
    p = quad_stance(0)
    sh = joint(p, 'upperarmL')
    LH = [sh[0], sh[1] - 0.07, 0.045]
    o = joint(p, 'spine')                       # Lende: fester Punkt der Kette; Achse durch die linke Schulter
    p = turn_about(p, UPPER, [sh[i] - o[i] for i in range(3)], -rot)
    p = hand_to(p, 'L', LH, (0.3, 1.0, 0.0), hand=[0.0, -1.0, 0.0])
    pole = (1.0, -0.2, -0.9) if thread else (-0.2, 0.2, 1.0)
    return hand_body(p, 'R', (-0.06, 0.20, 0.08), pole, hand=(0.6, 0.6, -0.6))


_TQ = {'A': thoracic_rotation(0.0), 'T': thoracic_rotation(-30.0, True), 'V': thoracic_rotation(15.0),
       'O': thoracic_rotation(70.0)}
mv('ex-quadruped-thoracic-rotation', _TQ,
   ('Vierfüßlerstand auf der Matte: linke Hand flach unter der Schulter, Knie unter den Hüften, Rücken waagerecht; rechte '
    'Fingerspitzen am Hinterkopf, Ellbogen nach rechts außen.',
    {'T': 'Einfädeln: Brustkorb dreht 30° nach links unten, der rechte Ellbogen wandert unter die Brust bis 7 cm an den '
          'linken Oberarm.',
     'O': 'Aufdrehen: Brustkorb dreht bis 70° nach rechts oben, der rechte Ellbogen zeigt zur Decke (112 cm hoch); der '
          'Kopf dreht mit.'},
    'Becken waagerecht, Knie, linke Hand.',
    'Becken dreht mit; Gesäß zu den Fersen.'),
   [['A', 'T', s(1.5)], ['T', 'O', s(1.5), ['V']], ['O', 'A', s(1.0)]],
   {'cam': [-1.7, -1.7, 1.10], 'target': [0.0, -0.15, 0.45], 'lens': 32}, ground='floor',
   props=[__import__('geraete').matte((0.0, -0.15), laengs='y')],
   soll={'A': {'ellbogenL': (2, 6)}, 'O': {'ellbogenL': (2, 6), 'becken_quer': (0, 2)}})


# ---------- #2129 Holzhacker von unten (Band) ----------
# Stand schulterbreit (Sprunggelenke ±17 cm, RW_AY vor der Hüfte), Hände gefaltet. Unten Kniebeuge (Knie und Hüfte 70°)
# mit Brust 50° nach links, oben gestreckte Beine, Becken 25° und Brust 50° nach rechts, linke Ferse dreht ein. Die
# Arme sind gestreckt und zeigen in der Mittelebene der Brust (arms_folded) nach unten bzw. oben.
RW_AY = -0.10


def squat_turn(hz, lean, pelvis, chest):
    from ablauf_lib import body, turn_about
    from lib import BONES
    p = body((0.0, 0.0, hz), lean, head=lean * 0.5)
    up = [b for b in BONES if not b.startswith(('thigh', 'shin', 'foot'))]
    if pelvis:
        p = turn_about(p, up, [0.0, 0.0, 1.0], pelvis)
    if chest:
        cm, sm = _hip_mid(p), _sh_mid(p)
        p = turn_about(p, UPPER, [sm[i] - cm[i] for i in range(3)], chest)
    c = _hip_mid(p)
    p['dx'] -= c[0]
    p['dy'] -= c[1]
    p['dz'] += hz - c[2]
    for sd, sx in (('L', 1), ('R', -1)):
        spin = pelvis if (sd == 'L') == (pelvis < 0) else 0.0
        p = ankle_to(p, sd, [sx * 0.17, RW_AY, LG_ANK], pole=_rotz([sx * 0.25, -1.0, 0.0], pelvis * 0.6))
        p['foot' + sd] = dir_to('foot' + sd, _rotz(FOOT_STAND, spin))
    return p


def arms_folded(p, z, elev=None, reach=1.0):
    """Gestreckte Arme, Hände gefaltet in der Mittelebene der Brust auf der Höhe z (unerreichbar tief: so tief es geht)
    oder elev° gegen die Brustnormale (nach unten negativ); Pose und Handmitte."""
    from ablauf_carry import _arm_len, arm_exact
    from lib import chest_frame
    O, u, n, x = chest_frame(p, ROOT0)
    d = math.dist(joint(p, 'upperarmL'), joint(p, 'upperarmR')) / 2.0
    Lr = math.sqrt(((_arm_len('R') - 1e-4) * reach) ** 2 - (d - 0.015) ** 2)
    e_low = math.atan2(-u[2], -n[2])                    # tiefste Lage der Hände in der Mittelebene
    if elev is not None:                                # fester Winkel der Arme gegen die Brustnormale (Grad)
        e = math.radians(elev)
    elif z <= O[2] - Lr * math.hypot(n[2], u[2]):
        e = e_low
    else:
        e = _bisect(lambda e: O[2] + Lr * (math.cos(e) * n[2] + math.sin(e) * u[2]) - z, e_low, e_low + math.pi)
    P = [O[i] + Lr * (math.cos(e) * n[i] + math.sin(e) * u[i]) for i in range(3)]
    for sd, sx in (('L', 1), ('R', -1)):
        g = [P[i] + sx * 0.015 * x[i] for i in range(3)]
        p = arm_exact(p, sd, g, [sx * x[0] - 0.3 * u[0], sx * x[1] - 0.3 * u[1], sx * x[2] - 0.3 * u[2]])
    return p, P


RW_LOW = (0.7706, 28.04)              # Knie 70°, Hüfte 70° (bisektiert)
RW_TOP = 0.9268                       # Beine gestreckt


def reverse_chop():
    B, Pb = arms_folded(squat_turn(*RW_LOW, 0.0, 50.0), None, -40.0)
    M, Pm = arms_folded(squat_turn(0.85, 14.0, -12.0, 0.0), 1.27)
    T, Pt = arms_folded(squat_turn(RW_TOP, 0.0, -25.0, -25.0), 1.80)
    return {'B': B, 'M': M, 'T': T}, Pb, Pt


_RW, _RW_B, _RW_T = reverse_chop()
mv('ex-reverse-wood-chops', _RW,
   ('Stand schulterbreit; langes Band unter dem linken Fuß, Enden in den gefalteten Händen; Arme gestreckt.',
    {'B': 'Tief links: Knie 70°, Hüfte 70°, Brustkorb 50° nach links; die gestreckten Arme bringen die Hände 16 cm außen '
          'vor das linke Knie (73 cm hoch).',
     'M': 'Auf halbem Weg: Hände vor dem Körper, Beine strecken sich.',
     'T': 'Hoch rechts: Beine gestreckt, Becken 25°, Brustkorb 50° nach rechts; Hände 30 cm über und 25 cm rechts der '
          'rechten Schulter (180 cm); linke Ferse dreht ein.'},
    'Arme gestreckt.',
    'Füße flach (nur die linke Ferse dreht oben ein).'),
   [['B', 'T', s(0.8), ['M']], ['T', 'B', s(0.8), ['M']]] * 3,
   {'cam': [0.0, -3.4, 1.10], 'target': [0.0, 0.0, 1.0], 'lens': 37},
   props=[{'t': 'line', 'from': [0.17, RW_AY, 0.01], 'to': 'hands', 'band': True, 'r': 0.006}],
   soll={'B': {'knieR': (70, 3), 'huefteR': (70, 4), 'ellbogenR': (2, 4)},
         'T': {'ellbogenR': (2, 4), 'griffR': (None, None, 180)}})


# ---------- #2130 Rotationsmaschine ----------
# Sitz 48 cm (ablauf_chest_fly.seated_upright), Unterschenkel senkrecht, Füße auf der Fußstütze der drehbaren Sitzplatte.
# Die Platte dreht mit Becken und Beinen um die Senkrechte durch die Hüftmitte (turned), der Oberkörper dreht gleich weit
# zurück (Brust bleibt am festen Polster); die Hände halten die festen Griffe neben dem Polster.
RT_SEAT = 0.48
RT_GRIP = (0.25, -0.17, 0.98)                  # linker Griff (der rechte gespiegelt), senkrecht neben dem Polster


def rotary(phi):
    from ablauf_chest_fly import seated_upright
    from ablauf_lib import turn_about
    p = turned(seated_upright(RT_SEAT, 0.10), phi)
    p = turn_about(p, UPPER, [0.0, 0.0, 1.0], -phi)
    for sd, sx in (('L', 1), ('R', -1)):
        p = hand_to(p, sd, [sx * RT_GRIP[0], RT_GRIP[1], RT_GRIP[2]], (sx * 1.0, 0.3, -1.0), hand=[0.0, -0.3, 1.0])
    a = math.radians(phi)
    lat, fw = [math.cos(a), math.sin(a), 0.0], [-math.sin(a), -math.cos(a), 0.0]
    q = dict(p)

    def put(k, v):
        q.update({k + ax: v[i] for i, ax in enumerate('xyz')})
    put('RIM', [0.283 * fw[0], 0.283 * fw[1], RT_SEAT - 0.10])          # Rand der Platte: Zug zum Stapel
    for sd, sx in (('L', 1), ('R', -1)):                                 # Kniepolster außen an den Knien
        K = joint(p, 'shin' + sd)
        put('KP%sa' % sd, [K[0] + sx * 0.11 * lat[0], K[1] + sx * 0.11 * lat[1], K[2] - 0.08])
        put('KP%sb' % sd, [K[0] + sx * 0.11 * lat[0], K[1] + sx * 0.11 * lat[1], K[2] + 0.06])
    A_ = [(joint(p, 'footL')[i] + joint(p, 'footR')[i]) / 2 for i in range(3)]
    put('FRa', [A_[0] + 0.22 * lat[0], A_[1] + 0.22 * lat[1], A_[2] - 0.08])   # Fußstütze unter den Sprunggelenken
    put('FRb', [A_[0] - 0.22 * lat[0], A_[1] - 0.22 * lat[1], A_[2] - 0.08])
    put('FRm', [A_[0], A_[1], A_[2] - 0.08])
    return q


def rotary_machine(p0, last=5):
    """Rotationsmaschine (#1914): runde Sitzplatte Ø 42 cm auf einer Säule, drehbar mit Kniepolstern (Rollen außen an
    den Knien) und Fußstütze (Pose-Punkte); Brustpolster 35 × 6 × 35 cm fest auf einem Ständer vorn, senkrechte Griffe
    links und rechts daneben; Gewichtsstapel 20 × 5 kg hinten links, die oberen last Platten folgen dem Drehweg der
    Platte (unsichtbarer Zug am Rand, 2:1)."""
    import geraete as G
    out = [G.quader(-0.45, 0.45, -0.75, 0.45, 0.0, 0.05, G.SCHWARZ),
           G.rohr([0.0, 0.0, 0.05], [0.0, 0.0, RT_SEAT - 0.06], 0.05, G.SCHWARZ),
           {'t': 'line', 'from': [0.0, 0.0, RT_SEAT - 0.06], 'to': [0.0, 0.0, RT_SEAT], 'r': 0.21, 'color': G.POLSTER},
           G.rohr([0.0, 0.0, 0.25], 'p:FRm', 0.025, '#2A2E37'),
           G.rohr('p:FRa', 'p:FRb', 0.03, '#2A2E37')]
    for sd in 'LR':
        out.append(G.rohr('p:KP%sa' % sd, 'p:KP%sb' % sd, 0.045, G.POLSTER))
        out.append(G.rohr([0.0, 0.0, RT_SEAT - 0.08], 'p:KP%sa' % sd, 0.015, '#2A2E37'))
    gx, gy, gz = RT_GRIP
    out += [G.quader(-0.175, 0.175, gy - 0.02, gy + 0.04, 0.80, 1.15, G.POLSTER),               # Brustpolster
            G.quader(-0.04, 0.04, -0.70, -0.62, 0.05, 1.00, G.SCHWARZ),                         # Ständer
            G.quader(-0.04, 0.04, -0.70, gy - 0.02, 0.92, 1.00, G.SCHWARZ)]
    for sx in (1, -1):
        out.append(G.rohr([sx * gx, gy, gz - 0.10], [sx * gx, gy, gz + 0.10], 0.016, G.POLSTER))     # Griff
        out.append(G.rohr([sx * gx, gy, gz - 0.10], [sx * 0.15, gy - 0.01, gz - 0.10], 0.014, '#2A2E37'))
        out.append(G.rohr([sx * gx, gy, gz + 0.10], [sx * 0.15, gy - 0.01, gz + 0.10], 0.014, '#2A2E37'))
    anchor = [3.0, -0.20, RT_SEAT - 0.10]
    R0 = [p0['RIMx'], p0['RIMy'], p0['RIMz']]
    out.append({'t': 'line', 'from': anchor, 'to': 'p:RIM', 'r': 0.0005, 'color': '#000000', 'id': 'zug'})
    sx_, sy_ = 0.60, 0.25
    out.append(G.quader(sx_ - 0.20, sx_ + 0.20, sy_ - 0.14, sy_ + 0.14, 0.0, 0.04, G.SCHWARZ))
    for y in (sy_ - 0.12, sy_ + 0.12):
        out.append(G.rohr([sx_, y, 0.04], [sx_, y, 1.60], 0.0125, G.METALL, 0.8))
    out.append(G.quader(sx_ - 0.20, sx_ + 0.20, sy_ + 0.14, sy_ + 0.16, 0.04, 1.60, '#1D2027'))
    out.append(G.quader(sx_ - 0.20, sx_ + 0.20, sy_ - 0.14, sy_ + 0.16, 1.60, 1.65, G.SCHWARZ))
    for i in range(20):
        z0 = 0.06 + i * 0.026
        pl = G.quader(sx_ - 0.15, sx_ + 0.15, sy_ - 0.10, sy_ + 0.10, z0, z0 + 0.025, '#24272F')
        if i >= 20 - last:
            pl = dict(pl, follow={'line': 'zug', 'ratio': 0.5, 'l0': round(math.dist(anchor, R0), 4)})
        out.append(pl)
    return out


_RT = {'A': rotary(-45.0), 'B': rotary(45.0)}
mv('ex-rotary-torso-machine', _RT,
   ('In der Rotationsmaschine: Sitz 48 cm, Knie zwischen den Polstern, Füße auf der Fußstütze; Brust am festen Polster, '
    'Hände an den senkrechten Griffen daneben; Sitzplatte 45° nach rechts gedreht (Rumpf gegenüber Becken 45°).',
    {'B': 'Die Sitzplatte dreht mit Becken und Beinen 90° auf 45° links, der Brustkorb bleibt am Polster; der '
          'Gewichtsstapel hebt sich 20 cm.'},
    'Brustkorb und Kopf.',
    'Ruck am Ende.'),
   [['A', 'B', s(1.2)], ['B', 'A', s(2.3)]],
   {'cam': [0.9, -2.3, 2.20], 'target': [0.0, 0.0, 0.60], 'lens': 30},
   props=rotary_machine(_RT['A']),
   soll={'A': {'knieR': (90, 3)}, 'B': {'knieR': (90, 3)}})


# ---------- #2131 Russian Twist ----------
# Sitz wie der Medizinball-Twist (v_sit, Fersen am Boden, Rumpf 45° zurück), Füße hüftbreit; Arme fast gestreckt
# (Ellbogen 10°, reach), Hände gefaltet in der Mittelebene der Brust.
RT_REACH = 0.9962


def russian_twist(turn, z=None, elev=0.0):
    p = v_sit(-45.0, turn, ank=LG_ANK)
    for sd, sx in (('L', 1), ('R', -1)):
        A_ = joint(p, 'foot' + sd)
        p = ankle_to(p, sd, [sx * 0.10, A_[1], A_[2]], pole=(sx * 0.1, -0.3, 1.0))
        p['foot' + sd] = dir_to('foot' + sd, [0.0, -0.95, -0.05])
    return arms_folded(p, z, None if z is not None else elev, RT_REACH)


_RU = {'M': russian_twist(0.0, 0.50)[0], 'R': russian_twist(-45.0, 0.35)[0], 'L': russian_twist(45.0, 0.35)[0]}
mv('ex-russiantwist', _RU,
   ('Sitz auf dem Gesäß auf der Matte, Fersen am Boden, Füße hüftbreit, Knie 90° (45 cm hoch); Rumpf gerade 45° '
    'zurück; Arme nach vorn gestreckt (Ellbogen 10°), Hände gefaltet über der Körpermitte, 50 cm hoch.',
    {'R': 'Brustkorb und Schultern drehen 45° nach rechts um die Rumpfachse; die Hände wandern auf einem Bogen neben '
          'die rechte Hüfte (27 cm rechts der Mitte, 35 cm hoch).', 'L': 'Gespiegelt nach links.'},
    'Becken, Knie, Füße, Rumpfneigung 45°.',
    'Gesäß und Fersen am Boden.'),
   [['M', 'R', s(0.6)], ['R', 'M', s(0.6)], ['M', 'L', s(0.6)], ['L', 'M', s(0.6)]] * 2,
   {'cam': [0.0, -2.4, 0.70], 'target': [0.0, -0.05, 0.35], 'lens': 34},
   props=[__import__('geraete').matte((0.0, 0.0), laengs='y')],
   soll={'M': {'knieR': (90, 3), 'ellbogenR': (10, 4), 'becken': (None, None, 10)},
         'R': {'ellbogenR': (10, 4)}})


# ---------- #2132 Scorpion Kick ----------
# Hoher Stütz wie #2047 (ablauf_anti_rotation.ps_top). Knie zur Brust: rechte Hüfte und rechtes Knie je SK_FLEX gebeugt
# in der Mittelebene. Durchschwingen: Becken und Beine drehen um die Rumpfachse durch die Lende 60° nach links, der linke
# Fuß bleibt stehen, das rechte Bein streckt sich unter dem linken hindurch zum Ziel SK_FOOT neben dem linken Fuß.
SK_FLEX = 110.0
SK_KNEE = 140.0                                # Unterschenkel unter dem Oberschenkel, Sprunggelenk 16 cm hoch
SK_TURN = 60.0                                 # rechte Beckenseite sinkt, das Becken öffnet sich nach links


def _rot_about(v, k, deg):
    a = math.radians(deg)
    k = _unit(k)
    c, s_ = math.cos(a), math.sin(a)
    d = sum(v[i] * k[i] for i in range(3))
    cr = _cross(k, v)
    return [v[i] * c + cr[i] * s_ + k[i] * d * (1 - c) for i in range(3)]


def scorpion(stage):
    import ablauf_anti_rotation as AR
    from ablauf_lib import turn_about
    P = AR.ps_top()
    H = _hip_mid(P)
    S = _sh_mid(P)
    t = _unit([S[i] - H[i] for i in range(3)])              # Rumpfachse (zum Kopf)
    lat = [1.0, 0.0, 0.0]
    if stage == 'K':
        a = math.radians(SK_FLEX)
        down = _unit(_cross(t, lat))
        if down[2] > 0:
            down = [-v for v in down]
        th = [-math.cos(a) * t[i] + math.sin(a) * down[i] for i in range(3)]
        P['thighR'] = dir_to('thighR', th)
        P['shinR'] = dir_to('shinR', _rot_about(th, lat, SK_KNEE))
        P['footR'] = dir_to('footR', _rot_about(th, lat, SK_KNEE + 15.0))
        return P
    LA = joint(P, 'footL')
    o = joint(P, 'spine')
    q = turn_about(P, ['root', 'thighL', 'shinL', 'footL', 'thighR', 'shinR', 'footR'], t, SK_TURN)
    q = ankle_to(q, 'L', LA, pole=_rot_about([0.0, 0.0, -1.0], t, SK_TURN))
    q['footL'] = dir_to('footL', [0.4, 0.3, -1.0])
    return ankle_to(q, 'R', [LA[0] + 0.40, LA[1] - 0.05, 0.20], pole=(1.0, 0.0, 1.0))


def scorpion_kick():
    import ablauf_anti_rotation as AR
    P = {'P': AR.ps_top(), 'K': scorpion('K'), 'S': scorpion('S')}
    P['KL'], P['SL'] = mirror(P['K']), mirror(P['S'])
    return P


_SK = scorpion_kick()
mv('ex-scorpion-kick', _SK,
   ('Hoher Stütz auf den Zehen, Hände flach unter den Schultern, Füße hüftbreit, Körper gerade.',
    {'K': 'Rechtes Knie bis unter die Brust (Hüfte 110°, Knie 140°, Knie 9 cm über dem Boden).',
     'S': 'Durchschwingen: das Becken dreht 60° (rechte Seite sinkt, Bauch öffnet nach links), das rechte Bein streckt '
          'sich unter dem linken hindurch nach links außen: Sprunggelenk 22 cm hoch, 40 cm links neben dem linken Fuß.',
     'KL': 'Linkes Knie zur Brust.', 'SL': 'Gespiegelt: linkes Bein unter dem rechten nach rechts.'},
    'Hände, Schultern über den Händen.',
    'Hände bleiben flach am Boden.'),
   [['P', 'K', s(0.5)], ['K', 'S', s(0.5)], ['S', 'P', s(0.6)], ['P', 'KL', s(0.5)], ['KL', 'SL', s(0.5)],
    ['SL', 'P', s(0.6)]],
   {'cam': [-1.9, -2.4, 1.10], 'target': [0.0, -0.45, 0.35], 'lens': 32}, ground='floor',
   props=[__import__('geraete').matte((0.05, -0.60), laengs='y')],
   soll={'P': {'ellbogenR': (2, 3)}, 'K': {'huefteR': (110, 4)}, 'S': {'knieR': (2, 4), 'ellbogenR': (2, 4)}})


# ---------- #2133 Sitzende Drehung mit Langhantel ----------
# Sitz am Ende einer Flachbank (44 cm, ablauf_chest_fly.seated_upright: Oberschenkel waagerecht, Knie 90°), Füße
# schulterbreit; Stange ohne Scheiben auf dem oberen Trapez (back_bar_tilted), Hände breit; der Oberkörper dreht um die
# Senkrechte, das Becken bleibt.
def seated_bar_twist(deg):
    from ablauf_chest_fly import seated_upright
    from ablauf_lib import turn_about
    p = seated_upright(0.44, 0.17)
    if deg:
        p = turn_about(p, UPPER, [0.0, 0.0, 1.0], deg)
    return back_bar_tilted(p, hx=0.45, plate=None)


_SB = {'M': seated_bar_twist(0.0), 'R': seated_bar_twist(-45.0), 'L': seated_bar_twist(45.0)}
mv('ex-seated-barbell-twist', _SB,
   ('Sitz am Ende einer Flachbank (44 cm), Füße schulterbreit flach, Knie 90°; Langhantel 20 kg ohne Scheiben auf dem '
    'oberen Trapez (108 cm über dem Boden), Obergriff mit Handmitten 90 cm auseinander, Ellbogen unter der Stange.',
    {'R': 'Brustkorb dreht 45° nach rechts, die Stange schwenkt waagerecht mit; das rechte Stangenende wandert 76 cm '
          'nach hinten.', 'L': 'Gespiegelt nach links.'},
    'Becken auf der Bank, Füße.',
    'Stangenenden auf einem waagerechten Bogen 108 cm hoch, ±45°.'),
   [['M', 'R', s(1.0)], ['R', 'R', s(0.3)], ['R', 'M', s(0.7)],
    ['M', 'L', s(1.0)], ['L', 'L', s(0.3)], ['L', 'M', s(0.7)]],
   {'cam': [0.9, -2.3, 2.30], 'target': [0.0, 0.05, 0.80], 'lens': 32},
   props=bar_props(None) + __import__('geraete').flachbank(0.0, 0.47),
   soll={'M': {'knieR': (90, 3), 'ellbogenR': (117, 4)},
         'R': {'knieR': (90, 3)}})


# ---------- #2134 Korkenzieher im Sitzen ----------
# Sitz wie v_sit (Hüftgelenke VS_HIP hoch), Rumpf 40° zurück; Hände flach hinter dem Körper, Arme gestreckt: bei
# 40° Rumpfneigung liegen die Schultergelenke 53 cm hoch, der gestreckte Arm erreicht den Boden erst CS_HAND hinter
# den Hüftgelenken. Beine in der Mittelebene als Winkel ab der Senkrechten nach unten zur Vorderseite: gestreckt bis
# zum Sprunggelenk CS_ANK hoch; angezogen Hüfte und Knie je 110°. Dann drehen Becken und Beine um die Rumpfachse, bis
# die Knie CS_SIDE seitlich stehen; rechts negativ.
CS_HAND = (0.25, -0.46)                       # (seitlich, palm-y): Handgelenk 57 cm hinter den Hüftgelenken
CS_ANK = 0.21                                 # Fersen 15 cm über dem Boden
CS_SIDE = 0.20
CS_TURN = 29.0                                # Drehung für CS_SIDE (Knie 20 cm seitlich, Becken 20°)


def _sag(a):
    a = math.radians(a)
    return [0.0, -math.sin(a), -math.cos(a)]


def cs_pose(tuck, turn=0.0):
    from ablauf_lib import turn_about
    from ablauf_carry import palm
    p = tg_trunk((0.0, 0.0, VS_HIP), -40.0, 0.0, 0.0, -15.0)
    for sd, sx in (('L', 1), ('R', -1)):
        p = palm(p, sd, sx * CS_HAND[0], CS_HAND[1])
    if tuck:
        at_, as_ = 40.0 + 110.0, 40.0
    else:
        H = joint(p, 'thighR')
        as_ = at_ = 90.0 + math.degrees(math.asin((CS_ANK - H[2]) / 0.849))
    for sd, sx in (('L', 1), ('R', -1)):
        p['thigh' + sd] = dir_to('thigh' + sd, _sag(at_))
        p['shin' + sd] = dir_to('shin' + sd, _sag(as_))
        p['foot' + sd] = dir_to('foot' + sd, _sag(as_ + 60.0))
    if turn:
        legs = [b + sd for sd in 'LR' for b in ('thigh', 'shin', 'foot')]
        c, sm = _hip_mid(p), _sh_mid(p)
        p = turn_about(p, ['root'] + legs, [sm[i] - c[i] for i in range(3)], turn)
    return p


_CS = {'A': cs_pose(False), 'R': cs_pose(True, -CS_TURN), 'L': cs_pose(True, CS_TURN)}
mv('ex-seated-corkscrew', _CS,
   ('Gesäß auf der Matte, Rumpf 40° zurück; Arme gestreckt, Hände flach 45 cm hinter dem Gesäß und 50 cm '
    'auseinander, Finger nach vorn; Beine gestreckt und geschlossen nach vorn, Fersen 15 cm über dem Boden.',
    {'R': 'Hüften und Knie beugen auf 110°, die geschlossenen Knie wandern 20 cm nach rechts (44 cm hoch, 15 cm vor '
          'den Hüftgelenken); das Becken dreht 20° mit.', 'L': 'Gespiegelt nach links.'},
    'Hände, Arme, Rumpfneigung.',
    'Füße setzen nicht ab.'),
   [['A', 'R', s(0.8)], ['R', 'A', s(0.7)], ['A', 'L', s(0.8)], ['L', 'A', s(0.7)]] * 2,
   {'cam': [1.3, -2.1, 0.60], 'target': [0.0, -0.15, 0.25], 'lens': 34},
   props=[__import__('geraete').matte((0.0, 0.0), laengs='y')],
   soll={'A': {'knieR': (0, 4), 'ellbogenR': (2, 4), 'knoechelR': (None, None, 21)},
         'R': {'knieR': (110, 3), 'huefteR': (112, 4), 'becken_quer': (-20, 3), 'knieL': (110, 3)}})


# ---------- #2135 Seitbeugen am Gerät (Roman Chair) ----------
# Rechte Seitlage wie oblique_floor (tilt gy −90: Kopf −x, Füße +x, Bauch −y), Beine gestreckt übereinander; der
# rechte Beckenkamm liegt auf dem Polster (90 cm), die Polsterkante unter dem Hüftgelenk (Hüftgelenk RC_HIP hoch, wie
# knapp 9 cm über der Auflage). Die Wirbelsäule beugt seitlich um die Achse senkrecht zur Brust (side_bend):
# positiv zur rechten Seite = zum Boden. Hände an den Schläfen, Ellbogen zur Seite.
RC_TOP = 0.90
RC_HIP = RC_TOP + 0.0875                      # Körper liegt im Bereich des Polsters genau auf (Mesh geprüft)


def rc_side(bend):
    from ablauf_lib import body, hand_body
    from lib import tilt
    p = body((0.0, 0.0, 0.9), 0, head=0)
    for sd, sx in (('L', 1), ('R', -1)):
        p['thigh' + sd] = dir_to('thigh' + sd, [-sx * 0.03, 0.0, -1.0])
        p['shin' + sd] = dir_to('shin' + sd, [-sx * 0.03, 0.0, -1.0])
        p['foot' + sd] = dir_to('foot' + sd, [0.0, -0.95, -0.1])
    for sd in 'LR':
        p = hand_body(p, sd, (0.02, 0.24, 0.09), (-0.1, 0.1, 1.0), hand=(0.3, 0.8, -0.4))
    if bend:
        p = side_bend(p, bend)
    p = tilt(p, gy=-90)
    p = dict(p, dx=0.0, dy=0.0, dz=0.0)
    H = joint(p, 'thighR')
    return dict(p, dx=-H[0], dy=-H[1], dz=RC_HIP - H[2])


_RC = {'A': rc_side(0.0), 'D': rc_side(30.0), 'U': rc_side(-15.0)}
mv('ex-side-bends-on-machine', _RC,
   ('Rechte Seitlage auf dem Roman Chair: rechter Beckenkamm auf dem Polster (90 cm hoch, Kante unter dem '
    'Hüftgelenk), Körper gerade und waagerecht, Beine gestreckt übereinander zwischen den Fersenrollen; Hände an den '
    'Schläfen, Ellbogen zur Seite.',
    {'D': 'Rumpf beugt seitlich 30° nach unten (Kopf 74 cm über dem Boden).',
     'U': 'Rumpf hebt bis 15° über die Waagerechte (Kopf 123 cm über dem Boden).'},
    'Becken auf dem Polster, Beine, Füße.',
    'Kopf auf einem Bogen um das Polster zwischen 74 und 123 cm Höhe.'),
   [['A', 'D', s(1.2)], ['D', 'U', s(1.2)], ['U', 'A', s(0.6)]] * 2,
   {'cam': [-0.30, -2.7, 0.90], 'target': [0.05, 0.0, 0.85], 'lens': 30},
   props=__import__('geraete').roman_chair(0.0, [(0.80, 0.93), (0.80, 1.22)]),
   soll={'A': {'hueftR': (0, 0, 99), 'kopf': (None, None, 106)},
         'D': {'kopf': (None, None, 74)}, 'U': {'kopf': (None, None, 123)}})


# ---------- #2136 Seitbeugen mit Kurzhantel rechts ----------
# Wie #2111 (db_side_bend) gespiegelt: Stand hüftbreit, Hantel in der rechten Hand außen am Oberschenkel, linke Hand an
# der Taille; Seitbeuge nur der Wirbelsäule (stand_trunk, side < 0 nach rechts).
def db_side_bend_r(side):
    from ablauf_lib import BECKENKAMM, hand_body
    from ablauf_carry import _arm_len, arm_exact
    p = stand_trunk(side, x=0.09, hz=0.945, head=0.0)
    S = joint(p, 'upperarmR')
    x = min(-DS_X, S[0] - 0.03)
    r = _arm_len('R') - 1e-4
    p = arm_exact(p, 'R', [x, S[1], S[2] - math.sqrt(r * r - (x - S[0]) ** 2)], [-1.0, 0.3, 0.0])
    return hand_body(p, 'L', *BECKENKAMM)


_DR = {'A': db_side_bend_r(0.0), 'R': db_side_bend_r(-25.0), 'L': db_side_bend_r(10.0)}
mv('ex-side-dumbbell-trunk-flexion', _DR,
   ('Stand hüftbreit, Kurzhantel 15 kg in der rechten Hand (Handfläche zum Körper), Arm hängt außen neben dem '
    'Oberschenkel (Griff 85 cm hoch); linke Hand an der Taille.',
    {'R': 'Seitliche Beugung 25° nach rechts; die Hantel hängt senkrecht unter der Schulter, sinkt 10 cm auf 75 cm und '
          'rückt 12 cm nach außen.',
     'L': 'Aufrichten über die Mitte bis 10° nach links; die Hantel steigt auf 88 cm.'},
    'Becken, Beine; kein Vorbeugen.',
    'Füße flach am Boden.'),
   [['A', 'R', s(1.2)], ['R', 'L', s(1.2)], ['L', 'A', s(0.6)]] * 2,
   {'cam': [0.0, -3.4, 1.10], 'target': [0.0, 0.0, 0.95], 'lens': 34},
   props=__import__('ablauf_carry').db_in_hand('R', total=0.355, head=0.11, r_head=0.0575),
   soll={'A': {'knieR': (2, 3), 'becken_quer': (0, 2), 'griffR': (None, None, 85)},
         'R': {'becken_quer': (0, 2), 'ellbogenR': (2, 3), 'griffR': (None, None, 75)},
         'L': {'griffR': (None, None, 88)}})


# ---------- #2137 Vorschlaghammer-Schläge ----------
# Versetzter Stand (linker Fuß vorn, Sprunggelenke SH_FEET), Rumpf über body(hz, lean), Brust dreht um die Rumpfachse.
# Hammer: Stiel 90 cm vom Ende E zum Kopf, Kopfmitte 87 cm vom Ende, Kopf 20 × 6 × 6 cm quer zum Stiel in der
# Schwungebene. Die linke Hand greift am Stielende (4 cm), die rechte gleitet zwischen 14 cm (unten) und SH_SLIDE.
SH_FEET = {'L': (0.12, -0.25), 'R': (-0.12, 0.25)}
SH_HEAD = 0.87
SH_SLIDE = 0.62
SH_WOOD = '#8A6A45'
SH_STEEL = '#3A3E48'


def sh_body(hz, lean, chest=0.0):
    from ablauf_lib import body, turn_about
    p = body((0.0, 0.0, hz), lean, head=lean * 0.4)
    if chest:
        cm, sm = _hip_mid(p), _sh_mid(p)
        p = turn_about(p, UPPER, [sm[i] - cm[i] for i in range(3)], chest)
    for sd, sx in (('L', 1), ('R', -1)):
        fx, fy = SH_FEET[sd]
        p = ankle_to(p, sd, [fx, fy, LG_ANK], pole=[sx * 0.2, -1.0, 0.0])
        p['foot' + sd] = dir_to('foot' + sd, FOOT_STAND)
    return p


def sh_hammer(p, g, u, slide):
    """Hammer mit linker Griffmitte g (4 cm vom Ende) in Richtung u; rechte Hand slide m vom Ende. Pose-Punkte HE
    (Ende), HK (Kopfmitte), HA/HB (Kopfenden)."""
    u = _unit(u)
    E = [g[i] - 0.04 * u[i] for i in range(3)]
    K = [E[i] + SH_HEAD * u[i] for i in range(3)]
    side = _unit(_cross(u, [1.0, 0.0, 0.0]))
    if side[2] < 0:
        side = [-v for v in side]
    q = dict(p)
    for nm, v in (('HE', E), ('HS', [E[i] + 0.92 * u[i] for i in range(3)]), ('HK', K),
                  ('HA', [K[i] + 0.10 * side[i] for i in range(3)]), ('HB', [K[i] - 0.10 * side[i] for i in range(3)])):
        q.update({nm + ax: v[i] for i, ax in enumerate('xyz')})
    gr = [E[i] + slide * u[i] for i in range(3)]
    q = hand_to(q, 'L', g, [0.6, 0.0, -0.8], hand=u)
    q = hand_to(q, 'R', gr, [-0.6, 0.0, -0.8], hand=u)
    return q


def sh_props():
    return [{'t': 'line', 'from': 'p:HE', 'to': 'p:HS', 'r': 0.017, 'color': SH_WOOD, 'metal': 0.0},
            {'t': 'line', 'from': 'p:HA', 'to': 'p:HB', 'r': 0.034, 'color': SH_STEEL, 'metal': 0.7}]


def tire(cx, cy, r=0.565, tube=0.20, n=90):
    import geraete as G
    out = []
    for k in range(n):
        a0, a1 = 2 * math.pi * (k - 0.3) / n, 2 * math.pi * (k + 1.3) / n
        out.append(G.rohr([cx + r * math.cos(a0), cy + r * math.sin(a0), tube],
                          [cx + r * math.cos(a1), cy + r * math.sin(a1), tube], tube, '#15171C'))
    return out


SH_A = (0.84, 8.0, 18.0, (0.0, -0.4166, 0.9283), 36.896)   # Schlag: Knie 40°, vordere Hüfte 46°, Arme gestreckt
SH_TIRE = -1.545                                            # Reifenmitte: Kopf trifft 30 cm hinter der Kante


def _sag_u(th):
    """Richtung nach vorn, th° unter der Waagerechten (negativ = darüber)."""
    a = math.radians(th)
    return [0.0, -math.cos(a), -math.sin(a)]


def _toward(g, k):
    return [k[i] - g[i] for i in range(3)]


def sledge():
    hz, lean, c, g, th = SH_A
    A = sh_hammer(sh_body(hz, lean, c), list(g), _sag_u(th), 0.12)
    B = sh_hammer(sh_body(0.85, 6.0, 12.0), [0.0, -0.36, 1.04], _toward([0.0, -0.36, 1.04], [0.0, -1.08, 0.63]), 0.22)
    E = sh_hammer(sh_body(0.89, 3.0, -5.0), [-0.06, -0.32, 1.15], [0.0, 0.15, 1.0], 0.55)
    C = sh_hammer(sh_body(0.895, 0.0, -15.0), [-0.12, -0.20, 1.50], _toward([-0.12, -0.20, 1.50], [-0.12, 0.25, 2.20]),
                  SH_SLIDE)
    D = sh_hammer(sh_body(0.88, 3.0, 5.0), [-0.03, -0.37, 1.74], [0.0, -0.30, 0.95], 0.14)
    return {'A': A, 'B': B, 'E': E, 'C': C, 'D': D}


_SH = sledge()
mv('ex-sledgehammer-swings', _SH,
   ('Versetzter Stand, linker Fuß vorn (Füße 50 cm versetzt), die vorderen Zehen 36 cm vor der Kante eines liegenden '
    'Traktorreifens (Oberseite 40 cm hoch); Vorschlaghammer (Stiel 90 cm, Kopf 5 kg), linke Hand am Stielende.',
    {'B': 'Rückprall: der Hammerkopf federt 20 cm hoch, die Hände ziehen den Stiel an den Bauch, die rechte Hand '
          'rutscht am Stiel nach oben.',
     'E': 'Ausholen: Hammer steht senkrecht vor der rechten Schulter, die rechte Hand gleitet zum Kopf.',
     'C': 'Oben: Hammer über der rechten Schulter, Kopf 220 cm hoch und 25 cm hinter der Schulter; Rumpf aufgerichtet '
          'und 15° nach rechts gedreht; rechte Hand nahe am Hammerkopf, linke vor dem Kinn.',
     'D': 'Schlag: die rechte Hand gleitet zur linken herunter, die Arme strecken sich nach vorn oben, der Hammer '
          'schwingt in einem großen Bogen über den Kopf.',
     'A': 'Treffer: Knie 40°, vordere Hüfte 46°, Arme gestreckt, Hände 93 cm hoch; der Kopf trifft den Reifen 30 cm '
          'hinter der Kante.'},
    'Füße.',
    'Füße flach am Boden; Hammerkopf auf einem großen Bogen Reifen → 220 cm hinter der Schulter → Reifen.'),
   [['B', 'C', s(0.9), ['E']], ['C', 'A', s(0.4), ['D']], ['A', 'B', s(0.9)]] * 2,
   {'cam': [3.4, -0.80, 1.20], 'target': [0.0, -0.75, 1.15], 'lens': 30},
   props=sh_props() + tire(0.0, SH_TIRE),
   soll={'A': {'knieL': (40, 3), 'huefteL': (46, 4), 'ellbogenR': (2, 4), 'ellbogenL': (4, 4),
               'griffL': (None, None, 93)},
         'C': {'knieR': (16, 4)}})


# ---------- #2138 Diagonales Heben am Kabelzug (stehend) ----------
# Wie #2129 gespiegelt, mit Kabelzug rechts (Rolle unten 15 cm): Hocke mit Knie und Hüfte 80° (CL_LOW, bisektiert),
# Brustkorb 45° nach rechts, gestreckte Arme 40° unter der Brustnormalen (die Hände stehen dann außen neben dem rechten
# Knie); oben Beine gestreckt, Becken und Brust je 22,5° nach links, Hände 185 cm hoch.
CL_LOW = (0.7245, 32.54)
CL_ROLLE = (-0.80, -0.20, 0.15)


def cable_lift():
    B, Pb = arms_folded(squat_turn(*CL_LOW, 0.0, -45.0), None, -40.0)
    M, Pm = arms_folded(squat_turn(0.85, 14.0, 12.0, 0.0), 1.27)
    T, Pt = arms_folded(squat_turn(RW_TOP, 0.0, 22.5, 22.5), 1.85)
    return {'B': B, 'M': M, 'T': T}, Pb, Pt


_CL, _CL_B, _CL_T = cable_lift()
mv('ex-standing-cable-lift', _CL,
   ('Stand schulterbreit, Standmitte 80 cm links vom Kabelturm (Rolle unten, 15 cm, 10 kg); Hocke mit Knie '
    '80° und Hüfte 80°, Brustkorb 45° nach rechts; Arme gestreckt, Hände am Einhandgriff 12 cm außen neben dem '
    'rechten Knie (63 cm hoch).',
    {'M': 'Auf halbem Weg: Hände vor dem Körper, Beine strecken sich.',
     'T': 'Oben: Beine gestreckt, Becken 22,5° und Brustkorb weitere 22,5° nach links (zusammen 90° gegenüber unten); '
          'Hände 40 cm über der linken Schulter (185 cm); rechte Ferse dreht ein.'},
    'Arme gestreckt.',
    'Füße flach (nur die rechte Ferse dreht oben ein).'),
   [['B', 'T', s(1.0), ['M']], ['T', 'B', s(2.0), ['M']]] * 2,
   {'cam': [0.0, -3.6, 1.20], 'target': [-0.25, 0.0, 1.0], 'lens': 36},
   props=wc_props(_CL_B, CL_ROLLE, last=2),
   soll={'B': {'knieR': (80, 3), 'huefteR': (80, 4), 'ellbogenR': (2, 4)},
         'T': {'ellbogenR': (2, 4), 'griffL': (None, None, 185)}})


# ---------- #2139 Holzhacker stehend am Kabelzug ----------
# Umkehrung von #2138 mit oberer Rolle (200 cm): oben Beine gestreckt, Brustkorb 45° nach rechts, Hände 185 cm; unten
# Knie 35° (CW_LOW: Höhe bisektiert bei 40° Rumpfneigung), Becken und Brust je 22,5° nach links, gestreckte Arme 30°
# unter der Brustnormalen (Hände außen neben dem linken Knie).
CW_LOW = (0.8844, 40.0)
CW_ROLLE = (-0.80, -0.20, 2.00)


def cable_chop():
    T, Pt = arms_folded(squat_turn(RW_TOP, 0.0, 0.0, -45.0), 1.85)
    M, Pm = arms_folded(squat_turn(0.90, 15.0, 10.0, 0.0), 1.20)
    B, Pb = arms_folded(squat_turn(*CW_LOW, 22.5, 22.5), None, -30.0)
    return {'T': T, 'M': M, 'B': B}, Pt, Pb


_CW, _CW_T, _CW_B = cable_chop()
mv('ex-standing-cable-wood-chop', _CW,
   ('Stand schulterbreit, Standmitte 80 cm links vom Kabelturm (Rolle oben, 200 cm, 10 kg); Beine gestreckt, '
    'Brustkorb 45° zum Turm gedreht; Arme gestreckt nach rechts oben, Hände am Einhandgriff 185 cm hoch.',
    {'M': 'Auf halbem Weg: Hände vor der Brust, Knie beugen sich.',
     'B': 'Unten: Knie 35°, Rumpf 40° vorgeneigt (Hüfte 68°), Becken und Brustkorb je 22,5° nach links (Brust 90° '
          'gegenüber oben); Hände 18 cm außen neben dem linken Knie, 71 cm hoch; rechte Ferse dreht ein.'},
    'Arme gestreckt.',
    'Füße flach (nur die rechte Ferse dreht unten ein).'),
   [['T', 'B', s(1.0), ['M']], ['B', 'T', s(2.0), ['M']]] * 2,
   {'cam': [0.0, -3.6, 1.20], 'target': [-0.25, 0.0, 1.0], 'lens': 36},
   props=wc_props(_CW_T, CW_ROLLE, last=2),
   soll={'B': {'knieL': (35, 3), 'huefteL': (68, 4), 'ellbogenR': (2, 4), 'griffL': (None, None, 71)},
         'T': {'ellbogenR': (2, 4), 'griffR': (None, None, 185)}})


# ---------- #2140 Rumpfdrehen ----------
# Stand schulterbreit (squat_turn, Knie 10°: TT_HZ bisektiert), Oberarme waagerecht nach vorn (Schulter 90°), Ellbogen
# 90°, Unterarme waagerecht übereinander vor der Brust (rechter oben); der Oberkörper dreht um die Rumpfachse.
TT_HZ = 0.9238                                 # Knie 10°


def torso_twist(deg, hz=None):
    from ablauf_lib import turn_about
    p = squat_turn(TT_HZ if hz is None else hz, 0.0, 0.0, 0.0)
    for sd, sx, dz in (('L', 1, -0.07), ('R', -1, 0.07)):
        p['upperarm' + sd] = dir_to('upperarm' + sd, [-sx * 0.12, -1.0, dz])
        p['forearm' + sd] = dir_to('forearm' + sd, [-sx * 1.0, 0.12, 0.0])
        p['hand' + sd] = dir_to('hand' + sd, [-sx * 1.0, 0.10, -0.05])
    if deg:
        cm, sm = _hip_mid(p), _sh_mid(p)
        p = turn_about(p, UPPER, [sm[i] - cm[i] for i in range(3)], deg)
    return p


_TT = {'M': torso_twist(0.0), 'R': torso_twist(-50.0), 'L': torso_twist(50.0)}
mv('ex-torso-twist', _TT,
   ('Stand schulterbreit, Knie 10°; Oberarme waagerecht nach vorn (Schulter 90°), Ellbogen 90°, Unterarme waagerecht '
    'übereinander vor der Brust (rechter oben).',
    {'R': 'Brustkorb dreht 50° nach rechts; die Arme bleiben vor der Brust, die Ellbogen ziehen einen waagerechten '
          'Bogen.', 'L': 'Gespiegelt nach links.'},
    'Becken nach vorn, Knie, Füße.',
    'Füße flach am Boden.'),
   [['M', 'R', s(0.6)], ['R', 'M', s(0.6)], ['M', 'L', s(0.6)], ['L', 'M', s(0.6)]] * 2,
   {'cam': [0.6, -2.6, 2.20], 'target': [0.0, 0.0, 1.10], 'lens': 34},
   soll={'M': {'knieR': (10, 3), 'ellbogenR': (90, 4), 'ellbogenL': (90, 4), 'becken_quer': (0, 2)},
         'R': {'becken_quer': (0, 2), 'ellbogenR': (90, 4)}})


# ---------- #2141 Rumpfrotation am Kabelzug (sitzend) ----------
# Sitz quer auf der Flachbank (ablauf_chest_fly.seated_upright 44 cm, Becken nach vorn); Brustkorb um die Senkrechte
# gedreht, gestreckte Arme in der Mittelebene der Brust mit dem Griff 100 cm hoch (arms_folded); Kabelturm rechts.
TR_ROLLE = (-0.90, -0.10, 1.00)


def trunk_rotation(deg):
    from ablauf_chest_fly import seated_upright
    from ablauf_lib import turn_about
    p = seated_upright(0.44, 0.17)
    p = turn_about(p, UPPER, [0.0, 0.0, 1.0], deg)
    return arms_folded(p, 1.00)


_TR = {k: trunk_rotation(d) for k, d in (('A', -45.0), ('B', 45.0))}
mv('ex-trunk-rotation-with-cable', {k: v[0] for k, v in _TR.items()},
   ('Sitz quer auf einer Flachbank (44 cm), Becken nach vorn, Füße flach, Knie 90°; Brustkorb 45° nach rechts zum '
    'Kabelturm (Rolle 100 cm, 10 kg); Arme gestreckt vor dem Brustbein, Hände am Einhandgriff 100 cm hoch.',
    {'B': 'Brustkorb dreht 90° nach links (auf 45° links); die gestreckten Arme bleiben vor dem Brustbein, die Hände '
          'ziehen einen waagerechten Bogen in 100 cm Höhe.'},
    'Becken auf der Bank, Arme gestreckt.',
    'Füße flach am Boden.'),
   [['A', 'B', s(1.0)], ['B', 'A', s(2.0)]] * 2,
   {'cam': [0.5, -2.6, 2.00], 'target': [-0.20, -0.10, 0.85], 'lens': 34},
   props=wc_props(_TR['A'][1], TR_ROLLE, last=2) + __import__('geraete').flachbank(0.0, 0.03, laengs='x'),
   soll={'A': {'knieR': (90, 3), 'ellbogenR': (2, 4), 'griffR': (None, None, 100)},
         'B': {'ellbogenL': (9, 3), 'griffL': (None, None, 100)}})


# ---------- #2142 Schräge Bauchmuskeln am Schlingentrainer ----------
# Hoher Stütz wie #2026 (anti_extension.pike + hands_flat), Fußrücken in den Schlaufen: Sprunggelenke TX_ANK hoch, Füße
# nach unten hinten gestreckt; Beinwinkel so, dass die Arme gestreckt sind (TX_ALPHA). Anziehen: Brust und Arme bleiben,
# Becken und Beine drehen um die Lende (Beugen um die Querachse, Drehen um die Rumpfachse TX_TURN), Sprunggelenke
# pendeln TX_SWING vor und steigen auf dem Bogen um den Anker; die Knie beugen sich, bis der Abstand Hüfte–Sprunggelenk
# zu 100° Kniebeugung passt.
TX_ANK = 0.41                                  # Schlaufe 35 cm, Sprunggelenk 6 cm über dem Fußrücken
TX_FOOT = [0.0, 0.45, -0.89]
TX_TURN = 38.0                                 # gemessen Becken 35°
TX_SWING = 0.40
TX_STRAP = 1.95                                # Anker 230 cm über der Schlaufe


def tx_plank(alpha):
    import ablauf_anti_extension as AE
    return AE.hands_flat(AE.pike(alpha, 0, head=90 - alpha + 12, ank=TX_ANK, foot=TX_FOOT))


def tx_alpha():
    from lib import _blen
    L = _blen('upperarmR') + _blen('forearmR') - 2e-4
    return _bisect(lambda m: math.dist(joint(tx_plank(m), 'upperarmR'), joint(tx_plank(m), 'handR')) - L, 0.0, 30.0)


TX_ALPHA = 8.8126                              # tx_alpha(): Schultern 59 cm


def tx_tuck(sign, phi, fx=0.10):
    """sign −1 = zum rechten Ellbogen; phi = Beugung von Becken und Beinen um die Querachse durch die Lende."""
    from ablauf_lib import turn_about
    p = tx_plank(TX_ALPHA)
    legs = ['root'] + [b + sd for sd in 'LR' for b in ('thigh', 'shin', 'foot')]
    p = turn_about(p, legs, [1.0, 0.0, 0.0], phi)
    c, sm = _hip_mid(p), _sh_mid(p)
    p = turn_about(p, legs, [sm[i] - c[i] for i in range(3)], -sign * TX_TURN)
    rise = TX_STRAP - math.sqrt(TX_STRAP ** 2 - TX_SWING ** 2)
    for sd, sx in (('L', 1), ('R', -1)):
        A0 = joint(tx_plank(TX_ALPHA), 'foot' + sd)
        p = ankle_to(p, sd, [sign * fx + sx * 0.05, A0[1] - TX_SWING, A0[2] + rise], pole=[sign * 0.6, -1.0, -1.0])
        p['foot' + sd] = dir_to('foot' + sd, [0.0, 0.2, -1.0])
    return p


TX_PHI = 53.24                                 # Knie im Mittel 100°


def tx_cradles(p):
    """Pose-Punkte der Fußschlaufen: C<s> (Mitte vor dem Fußrücken), C<s>a/b (Enden quer)."""
    from lib import fk
    q = dict(p)
    F = fk(p, ROOT0)
    for sd in 'LR':
        a, t = F['foot' + sd]
        d = _unit([t[i] - a[i] for i in range(3)])
        c = [a[i] + 0.06 * d[i] for i in range(3)]
        c[1] -= 0.035
        q.update({'C%s%s' % (sd, ax): c[i] for i, ax in enumerate('xyz')})
        for k, dx in (('a', 0.05), ('b', -0.05)):
            q.update({'C%s%s%s' % (sd, k, ax): c[i] + (dx if i == 0 else 0.0) for i, ax in enumerate('xyz')})
    return q


_TX = {'A': tx_cradles(tx_plank(TX_ALPHA)), 'R': tx_cradles(tx_tuck(-1, TX_PHI)), 'L': tx_cradles(tx_tuck(1, TX_PHI))}
TX_ANCHOR = [0.0, _TX['A']['CRy'], TX_STRAP + _TX['A']['CRz']]


def tx_props():
    import geraete as G
    ax, ay, az = TX_ANCHOR
    out = [G.rohr([ax - 0.6, ay, az + 0.03], [ax + 0.6, ay, az + 0.03], 0.016, G.METALL, 0.8),
           G.rohr([ax, ay, az + 0.03], [ax, ay, az - 0.05], 0.012, G.SCHWARZ)]
    for sd in 'LR':
        out += [G.rohr([ax, ay, az - 0.05], 'p:C%sa' % sd, 0.008, G.SCHWARZ),
                G.rohr([ax, ay, az - 0.05], 'p:C%sb' % sd, 0.008, G.SCHWARZ),
                G.rohr('p:C%sa' % sd, 'p:C%sb' % sd, 0.022, '#1C1F26')]
    return out


mv('ex-trx-obliques', _TX,
   ('Hoher Stütz, Hände flach unter den Schultern, Arme gestreckt; Fußrücken in den Fußschlaufen des '
    'Schlingentrainers (Schlaufen 35 cm über dem Boden, Anker 230 cm direkt darüber); Körper gerade, fast waagerecht '
    '(Sprunggelenke 41 cm, Schultern 59 cm).',
    {'R': 'Hüften beugen auf 80°, Knie auf 100°, das Becken dreht 35° nach rechts; die Knie ziehen schräg Richtung '
          'rechter Ellbogen (rechtes Knie 11 cm außen, 52 cm hinter dem Ellbogen); die Füße pendeln in den Schlaufen '
          '40 cm vor und 4 cm höher.', 'L': 'Gespiegelt nach links.'},
    'Hände, Schultern, Arme gestreckt.',
    'Hände flach am Boden; Füße pendeln um den Anker.'),
   [['A', 'R', s(0.8)], ['R', 'A', s(0.7)], ['A', 'L', s(0.8)], ['L', 'A', s(0.7)]] * 2,
   {'cam': [-2.9, -1.6, 1.00], 'target': [0.0, -0.55, 0.45], 'lens': 32},
   props=tx_props(),
   soll={'A': {'ellbogenR': (3, 4), 'schulterR': (None, None, 59)},
         'R': {'knieR': (105, 4), 'knieL': (95, 4), 'becken_quer': (-36, 3), 'ellbogenR': (3, 4)}})


# ---------- #2143 Äußere schräge Bauchmuskeln (Hang an der Klimmzugstange) ----------
# Ruhiger Hang (klimmzugstange.md): Hüftgelenke 112, Hände an der Stange (Mitte 223,4 cm), Obergriff schulterbreit.
# Heben: Becken und Beine rollen um die Lende ein (UE_CURL um die Querachse) und kippen (UE_TILT um die Vorwärtsachse,
# rechte Beckenseite hoch); die Oberschenkel stehen 110° zur Rumpflinie, um die Rumpflinie UE_SWING nach rechts
# geschwenkt; Knie 100°.
UE_BAR = 2.234
UE_CURL = 20.0
UE_TILT = 15.0
UE_SWING = 41.0                                # Knie 25 cm rechts der Mitte, 40 cm unter der rechten Schulter


def hang_pose():
    from ablauf_lib import body
    p = body((0.0, 0.0, 1.12), 0, head=0)
    for sd, sx in (('L', 1), ('R', -1)):
        p['thigh' + sd] = dir_to('thigh' + sd, [-sx * 0.02, 0.0, -1.0])
        p['shin' + sd] = dir_to('shin' + sd, [-sx * 0.02, 0.0, -1.0])
        p['foot' + sd] = dir_to('foot' + sd, [0.0, -0.5, -0.87])
        p = hand_to(p, sd, [sx * 0.25, 0.0, UE_BAR], [sx * 1.0, 0.3, 0.0], hand=[0.0, 0.0, 1.0])
    return p


def ue_tuck(sign, swing, curl=UE_CURL, tilt=UE_TILT):
    """sign −1 = Knie zur rechten Schulter."""
    from ablauf_lib import turn_about
    p = hang_pose()
    legs = ['root'] + [b + sd for sd in 'LR' for b in ('thigh', 'shin', 'foot')]
    p = turn_about(p, legs, [1.0, 0.0, 0.0], curl)
    p = turn_about(p, legs, [0.0, 1.0, 0.0], sign * tilt)
    c, sm = _hip_mid(p), _sh_mid(p)
    t = _unit([sm[i] - c[i] for i in range(3)])
    f = _unit(_cross(t, [1.0, 0.0, 0.0]))
    if f[1] > 0:
        f = [-v for v in f]
    a = math.radians(110.0)
    th = [math.cos(a) * -t[i] + math.sin(a) * f[i] for i in range(3)]
    th = _rot_about(th, t, sign * swing)
    k = _unit(_cross(th, t))
    sh = _rot_about(th, k, 100.0)
    if sh[2] > _rot_about(th, k, -100.0)[2]:
        sh = _rot_about(th, k, -100.0)
    for sd in 'LR':
        p['thigh' + sd] = dir_to('thigh' + sd, th)
        p['shin' + sd] = dir_to('shin' + sd, sh)
        p['foot' + sd] = dir_to('foot' + sd, _rot_about(sh, k, -60.0))
    return p


_UE = {'A': hang_pose(), 'R': ue_tuck(-1, UE_SWING), 'L': ue_tuck(1, UE_SWING)}
mv('ex-upper-external-oblique', _UE,
   ('Hang im Obergriff schulterbreit an der Klimmzugstange (225 cm), Arme gestreckt; Schultergelenke 163, '
    'Hüftgelenke 112 cm; Beine gestreckt geschlossen, Fußsohlen 22 cm über dem Boden.',
    {'R': 'Hüfte 110°, Knie 100°; das Becken rollt 20° ein und kippt 15° (rechte Seite hoch); die Knie wandern 25 cm '
          'nach rechts bis 40 cm unter die rechte Schulter.', 'L': 'Gespiegelt nach links.'},
    'Arme, Schultern, Rumpf ohne Pendeln.',
    'Hände an der Stange.'),
   [['A', 'R', s(1.0)], ['R', 'A', s(1.0)], ['A', 'L', s(1.0)], ['L', 'A', s(1.0)]],
   {'cam': [0.4, -3.4, 1.50], 'target': [0.0, 0.0, 1.30], 'lens': 32},
   props=__import__('geraete').klimmzugstange(0.0),
   soll={'A': {'ellbogenR': (2, 4), 'schulterR': (None, None, 163), 'knoechelR': (None, None, 27)},
         'R': {'huefteR': (110, 3), 'knieR': (100, 3), 'becken_quer': (-15, 3)}})


# ---------- #2144 Seitbeugen auf dem Gymnastikball mit Gewicht ----------
# Aus dem Stand gebaut: Beine gestreckt, rechter Fuß vor dem linken (gekreuzt), rechte Hand mit der Scheibe an der
# rechten Kopfseite, linke Hand quer an den rechten Rippen; Seitbeuge der Wirbelsäule (side_bend, rechts positiv);
# dann linke Seitlage (tilt gy 90) und um BS_INCL geneigt, bis die Füße am Boden stehen; linke Hüfte und Taille liegen
# auf der Ballkuppe (Ball Ø 65 cm senkrecht unter der Lende); unten liegt der Rumpf auf dem Ball (Seitbeuge −65°).
BS_BALL_R = 0.325
BS_INCL = -49.11                               # linkes Sprunggelenk 8,8 cm (Fuß am Boden)
BS_CROSS = 0.20
BS_LIFT = 0.913                                # Lende; linkes Hüftgelenk 41 cm von der Ballmitte


def bs_pose(bend, incl=None):
    from ablauf_lib import body, hand_body, turn_about
    from lib import BONES, tilt
    p = body((0.0, 0.0, 0.9), 0, head=0)
    for sd, d in (('L', [0.0, 0.08, -1.0]), ('R', [BS_CROSS, -0.10, -1.0])):
        p['thigh' + sd] = dir_to('thigh' + sd, d)
        p['shin' + sd] = dir_to('shin' + sd, d)
        p['foot' + sd] = dir_to('foot' + sd, [0.0, -1.0, -0.15])
    import messung
    K = messung.winkel(p, ROOT0)[1]['kopf']
    p = hand_to(p, 'R', [K[0] / 100 - 0.21, -K[1] / 100, K[2] / 100 - 0.02], [-1.0, 0.2, -0.2], hand=[0.0, 0.0, 1.0])
    p = hand_body(p, 'L', (0.12, -0.02, -0.10), (0.3, -0.6, 0.6), hand=(0.2, 0.0, -1.0))
    if bend:
        p = side_bend(p, bend)
    p = tilt(p, gy=90)
    p = dict(p, dx=0.0, dy=0.0, dz=0.0)
    L = joint(p, 'spine')
    p = turn_about(p, BONES, [0.0, 1.0, 0.0], BS_INCL if incl is None else incl)
    L2 = joint(p, 'spine')
    # Ballkuppe senkrecht unter der Lende, die Lende BS_LIFT über dem Boden (linkes Hüftgelenk 41 cm von der Ballmitte)
    return dict(p, dx=-L2[0], dy=-L2[1], dz=BS_LIFT - L2[2])


BS_BALL_X = 0.0


def bs_ball():
    return [BS_BALL_X, 0.0, BS_BALL_R]


def bs_plate(p):
    """Pose-Punkte PL0/PL1 der Scheibe (5 kg, Ø 23 cm, 2 cm) in der rechten Hand, flach an der rechten Kopfseite."""
    from lib import fk
    F = fk(p, ROOT0)
    h, t = F['handR']
    g = [h[i] + 0.45 * (t[i] - h[i]) for i in range(3)]
    lat = _unit([joint(p, 'upperarmR')[i] - joint(p, 'upperarmL')[i] for i in range(3)])
    q = dict(p)
    for k, sg in (('0', -1), ('1', 1)):
        q.update({'PL%s%s' % (k, ax): g[i] - 0.025 * lat[i] + sg * 0.01 * lat[i] for i, ax in enumerate('xyz')})
    return q


_BS = {'A': bs_plate(bs_pose(-65.0)), 'B': bs_plate(bs_pose(-30.0))}
mv('ex-weighted-ball-side-bend', _BS,
   ('Linke Seite über dem Gymnastikball (Ø 65 cm, linke Hüfte auf der Kuppe, Lende 91 cm hoch); Beine gestreckt, '
    'rechter Fuß vor dem linken am Boden, Beinlinie 49° ansteigend; der Rumpf liegt der Rundung des Balls nach 65° '
    'seitlich nach unten (Kopf 74 cm); Hantelscheibe 5 kg mit der rechten Hand an der rechten Kopfseite, linker Arm '
    'quer über dem Rumpf.',
    {'B': 'Rumpf beugt seitlich 35° nach oben (rechte Schulter Richtung rechte Hüfte), Kopf 112 cm hoch.'},
    'Füße, Ball, Becken.',
    'Füße am Boden.'),
   [['A', 'B', s(1.2)], ['B', 'A', s(1.8)]] * 2,
   {'cam': [0.2, -2.8, 0.70], 'target': [0.05, 0.0, 0.70], 'lens': 32},
   props=[{'t': 'ball', 'loc': bs_ball(), 'r': BS_BALL_R, 'color': '#2B3A55'},
          {'t': 'line', 'from': 'p:PL0', 'to': 'p:PL1', 'r': 0.115, 'color': '#24272F'}],
   soll={'A': {'knoechelL': (None, None, 9), 'kopf': (None, None, 74)}, 'B': {'kopf': (None, None, 112)}})


# ---------- #2145 Scheibenwischer ----------
# Hang an der Klimmzugstange (UE_BAR), Rumpf 30° nach hinten geneigt, Schultergelenke WW_SH unter der Stange; Beine
# gestreckt geschlossen, Hüfte 150° gebeugt (Beine zeigen senkrecht nach oben, Füße gestreckt). Wischen: Becken und
# Beine drehen um die Rumpfachse durch die Lende (rechts negativ).
WW_SH = (0.0, 0.04, 1.625)
WW_TURN = 75.0


def wiper(deg):
    from ablauf_lib import body, turn_about
    p = body((0.0, 0.0, 1.20), -30.0, head=-10.0)
    S = _sh_mid(p)
    p.update(dx=p['dx'] + WW_SH[0] - S[0], dy=p['dy'] + WW_SH[1] - S[1], dz=p['dz'] + WW_SH[2] - S[2])
    th = _sag(30.0 + 150.0)
    for sd, sx in (('L', 1), ('R', -1)):
        d = [-sx * 0.02 + th[0], th[1], th[2]]
        p['thigh' + sd] = dir_to('thigh' + sd, d)
        p['shin' + sd] = dir_to('shin' + sd, d)
        p['foot' + sd] = dir_to('foot' + sd, [0.0, 0.25, 1.0])
        p = hand_to(p, sd, [sx * 0.25, 0.0, UE_BAR], [sx * 1.0, 0.3, 0.0], hand=[0.0, 0.0, 1.0])
    if deg:
        legs = ['root'] + [b + s_ for s_ in 'LR' for b in ('thigh', 'shin', 'foot')]
        c, sm = _hip_mid(p), _sh_mid(p)
        p = turn_about(p, legs, [sm[i] - c[i] for i in range(3)], deg)
    return p


_WW = {'M': wiper(0.0), 'R': wiper(-WW_TURN), 'L': wiper(WW_TURN)}
mv('ex-windshield-wipers', _WW,
   ('Hang im Obergriff schulterbreit an der Klimmzugstange (225 cm), Arme gestreckt, Rumpf 30° nach hinten geneigt; '
    'Beine gestreckt geschlossen senkrecht nach oben (Hüfte 150° gebeugt), Sprunggelenke 201 cm, Zehen 6 cm unter der '
    'Stange und 32 cm vor dem Gesicht.',
    {'R': 'Becken und Beine drehen 75° um die Rumpfachse nach rechts; die Füße schwenken auf einem Bogen um die '
          'Rumpfachse 39 cm nach rechts und 14 cm tiefer.', 'L': 'Gespiegelt nach links.'},
    'Schultern, Arme, Rumpf ohne Pendeln; Beine gestreckt.',
    'Hände an der Stange.'),
   [['M', 'R', s(1.0)], ['R', 'M', s(1.0)], ['M', 'L', s(1.0)], ['L', 'M', s(1.0)]],
   {'cam': [0.3, -3.8, 1.60], 'target': [0.0, 0.0, 1.55], 'lens': 32},
   props=__import__('geraete').klimmzugstange(0.0),
   soll={'M': {'huefteR': (151, 3), 'knieR': (0, 3), 'ellbogenR': (2, 4)},
         'R': {'huefteR': (152, 3), 'knieR': (0, 3)}})
