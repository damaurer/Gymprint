"""Neubau nach den Bewegungsabläufen (Epic #1861), Muster sprint. Je Übung eine Bewegung a-<slug> nach
docs/bewegungsablaeufe/sprint/<slug>.md; SOLL hält die Werte der Beschreibung fest, bauen.py misst nach.
"""
import math

import geraete as G
from ablauf_lunge import LG_ANK, LG_X, _bisect, _deg_foot, feet_pose, swing_arms

from ablauf_lib import ROOT0, ankle_to, body, dir_to, hand_to, s

M = {}
SPEC = {}
SOLL = {}

THIGH, SHIN = 0.449, 0.402


def mv(slug, poses, spec, seq, cam, props=(), ground='none', soll=None):
    mid = 'a-' + slug[3:]
    M[mid] = dict(cam, anchor=ROOT0, ground=ground, hold='none', props=list(props), poses=poses, seq=seq, slug=slug)
    SPEC[mid] = {'start': spec[0], 'pose': spec[1], 'ruhig': spec[2], 'boden': spec[3]}
    SOLL[mid] = soll or {}


def hip_over_ankle(hip_flex, knee, lean):
    """Lage der Hüftgelenke über dem Sprunggelenk (vorn, hoch) für Hüftbeugung, Kniebeugung und Rumpfneigung (Grad):
    der Oberschenkel steht hip_flex − lean vor der Senkrechten, das Schienbein knee dahinter."""
    t = math.radians(hip_flex - lean)
    sh = math.radians(hip_flex - lean - knee)
    fwd = THIGH * math.sin(t) + SHIN * math.sin(sh)
    down = THIGH * math.cos(t) + SHIN * math.cos(sh)
    return -fwd, down             # Hüfte liegt fwd hinter dem Sprunggelenk


def arms_mid(p):
    """Arme beim Wechsel: Oberarme senkrecht, Ellbogen 90°."""
    for side, sx in (('L', 1), ('R', -1)):
        p['upperarm' + side] = dir_to('upperarm' + side, [sx * 0.08, 0.0, -1.0])
        p['forearm' + side] = dir_to('forearm' + side, [0.0, -1.0, 0.0])
        p['hand' + side] = dir_to('hand' + side, [0.0, -1.0, 0.0])
    return p


# ---------- #2091 Sprint an der Bank ----------
# Box 45 cm; Fuß oben mit der Ferse 5 cm hinter der Vorderkante (Sprunggelenk 12 cm hinter der Kante), unteres Bein
# auf dem Ballen 15 cm vor der Box. Unten: Knie 95°, Hüfte 85°, Rumpf 10° vor → Hüftgelenke 103 cm, 30 cm vor dem oberen
# Sprunggelenk (in Blickrichtung dahinter). Umkehrpunkt: Knie und Hüfte 10° → Hüftgelenke 138 cm (35 cm höher), 7 cm
# vor dem oberen Sprunggelenk. Der untere Fuß ist dort 55 cm über dem Boden (das Bein reicht nicht weiter).
BS_BOX = 0.45
BS_EDGE = -0.18            # Vorderkante der Box (intern, vorn = −y)
BS_ANK = BS_EDGE - 0.12
BS_BALL = BS_EDGE + 0.15
BS_LEAN = 10.0


def bench_sprint(up):
    """Posen mit dem Fuß up oben: A (unten, gelandet), T (Umkehrpunkt), F (Wechsel in der Luft)."""
    sx = 1 if up == 'L' else -1
    dn = 'R' if up == 'L' else 'L'
    za = BS_BOX + LG_ANK
    top = ((sx * LG_X, BS_ANK, za), _deg_foot(8.5))
    fa = math.radians(65.0)
    low = ((-sx * LG_X, BS_BALL + 0.173 * math.cos(fa), 0.046 + 0.173 * math.sin(fa)), _deg_foot(65.0))
    import messung
    knee = lambda p: messung.winkel(p, ROOT0)[0]['knie' + up]
    b, h = hip_over_ankle(85.0, 95.0, BS_LEAN)
    a_at = lambda z: feet_pose((BS_ANK - b, z), BS_LEAN, {up: top, dn: low})
    A = swing_arms(a_at(_bisect(lambda z: 95.0 - knee(a_at(z)), za + h - 0.05, za + h + 0.02)), dn)
    b, h = hip_over_ankle(10.0, 10.0, BS_LEAN)
    ty = BS_ANK - b
    t_at = lambda z: feet_pose((ty, z), BS_LEAN, {up: top, dn: ((-sx * LG_X, ty + 0.15, z - 0.83), _deg_foot(40.0))})
    zt = _bisect(lambda z: 10.0 - knee(t_at(z)), za + h - 0.05, za + h + 0.005)
    T = swing_arms(t_at(zt), dn)
    h = zt - za
    F = arms_mid(feet_pose((BS_ANK + 0.12, za + h - 0.10), BS_LEAN,
                           {dn: ((-sx * LG_X, BS_ANK + 0.02, za + 0.16), _deg_foot(5.0)),
                            up: ((sx * LG_X, BS_EDGE + 0.12, za + 0.02), _deg_foot(40.0))}))
    return {'A' + up: A, 'T' + up: T, 'F' + up: F}


_BS = dict(bench_sprint('R'), **bench_sprint('L'))


def _bs_seq():
    out = []
    for i in range(8):
        u, d = ('R', 'L') if i % 2 == 0 else ('L', 'R')
        out += [['A' + u, 'T' + u, s(0.2)], ['T' + u, 'F' + u, s(0.15)], ['F' + u, 'A' + d, s(0.25)]]
    return out


mv('ex-bench-sprint', _BS,
   ('Frontal vor der 45 cm hohen Box: rechter Fuß ganz oben, Ferse 5 cm hinter der Vorderkante, rechtes Knie 95°, Hüfte '
    '85°; linker Fuß auf dem Ballen 15 cm vor der Box; Rumpf 10° vor; Arme 90° gebeugt, linker vorn, rechter hinten. '
    'Hüftgelenke 103 cm.',
    {'TR': 'Umkehrpunkt: rechte Hüfte und rechtes Knie 10°, Hüftgelenke 138 cm (35 cm höher); linker Fuß in der Luft.',
     'FR': 'Wechsel in der Luft: linkes Knie zieht nach vorn oben über die Kante, rechter Fuß löst sich von der Box.',
     'AL': 'Gelandet: linker Fuß flach auf der Box, rechter auf dem Ballen vor der Box; Arme gewechselt.'},
    'Rumpf 10° vor, Stand vor der Box (Figur wandert nicht).',
    'Fuß oben flach auf der Box, Ferse nicht über der Kante; unterer Fuß auf dem Ballen.'),
   _bs_seq(),
   {'cam': [-4.2, -0.15, 0.90], 'target': [0.0, -0.15, 0.85], 'lens': 40},
   props=G.kasten(0.0, BS_EDGE, BS_BOX),
   soll={'AR': {'knieR': (95, 1), 'huefteR': (85, 2), 'rumpf': (10, 1), 'becken': (None, None, 103)},
         'TR': {'knieR': (10, 2), 'huefteR': (10, 2), 'rumpf': (10, 1), 'becken': (None, None, 138)},
         'AL': {'knieL': (95, 1), 'huefteL': (85, 2), 'rumpf': (10, 1)}})


# ---------- Laufarme ----------
def arm(p, side, flex, elbow, out=0.06):
    """Arm in der Laufebene: Oberarm flex Grad vor der Senkrechten (negativ = zurück), Ellbogen elbow gebeugt."""
    sx = 1 if side == 'L' else -1
    a, b = math.radians(flex), math.radians(flex + elbow)
    p = dict(p)
    p['upperarm' + side] = dir_to('upperarm' + side, [sx * out, -math.sin(a), -math.cos(a)])
    p['forearm' + side] = dir_to('forearm' + side, [0.0, -math.sin(b), -math.cos(b)])
    p['hand' + side] = dir_to('hand' + side, [0.0, -math.sin(b), -math.cos(b)])
    return p


def arm_to_z(p, side, elbow, z, lo, hi):
    """Arm mit Ellbogen elbow so weit vor bzw. zurück, dass der Griff auf Höhe z (m) liegt (flex zwischen lo und hi)."""
    import messung
    g = lambda f: messung.winkel(arm(p, side, f, elbow), ROOT0)[1]['griff' + side][2] / 100.0 - z
    return arm(p, side, _bisect(g, lo, hi) if g(lo) < g(hi) else _bisect(lambda f: -g(f), lo, hi), elbow)


def arm_to_y(p, side, elbow, dy, lo, hi):
    """Arm mit Ellbogen elbow so, dass der Griff dy (m, vorn +) vor den Hüftgelenken liegt."""
    import messung

    def g(f):
        w, pt = messung.winkel(arm(p, side, f, elbow), ROOT0)
        return (pt['griff' + side][1] - pt['becken'][1]) / 100.0 - dy
    return arm(p, side, _bisect(g, lo, hi) if g(lo) < g(hi) else _bisect(lambda f: -g(f), lo, hi), elbow)


# ---------- #2092 Armschwung-Drill im Knien ----------
# Halbknien: rechtes Knie am Boden (Kniegelenk 6 cm) senkrecht unter dem Hüftgelenk, Zehen aufgestellt (Fuß 75° steil),
# Hüftgelenke 50,9 cm; linker Fuß flach, Schienbein senkrecht, Oberschenkel 2° nach vorn unten (Knie 88°).
def half_kneel(front='L'):
    sx = 1 if front == 'L' else -1
    back = 'R' if front == 'L' else 'L'
    hz = 0.06 + THIGH
    p = body((0.0, 0.0, hz), 0.0, head=0.0)
    p['thigh' + back] = dir_to('thigh' + back, [0.0, 0.0, -1.0])
    p['shin' + back] = dir_to('shin' + back, [0.0, math.sqrt(SHIN ** 2 - 0.153 ** 2), 0.153])
    a = math.radians(75.0)
    p['foot' + back] = dir_to('foot' + back, [0.0, math.cos(a), -math.sin(a)])
    dy = math.sqrt(THIGH ** 2 - (hz - LG_ANK - SHIN) ** 2)
    p = ankle_to(p, front, [sx * LG_X, -dy + 0.03, LG_ANK], pole=(0.0, -1.0, 0.0))
    p['foot' + front] = dir_to('foot' + front, _deg_foot(8.5))
    return p


def kneel_arms(kind, front):
    """Arme gegengleich, Arm front vorn: Pendel (Ellbogen 15°, vorn Schulter 70°, hinten 40°), Joggen (Ellbogen 90°,
    vorn Hand auf Brusthöhe 86 cm, hinten neben der Hüfte), Sprint (Ellbogen 85°, vorn Kinnhöhe 113 cm, hinten 10 cm
    hinter der Hüfte auf 70 cm)."""
    other = 'R' if front == 'L' else 'L'
    p = half_kneel()
    if kind == 'P':
        return arm(arm(p, front, 70.0, 15.0), other, -40.0, 15.0)
    if kind == 'J':
        p = arm_to_z(p, front, 90.0, 0.86, 0.0, 60.0)
        return arm(p, other, -50.0, 90.0)
    p = arm_to_z(p, front, 85.0, 1.13, 10.0, 80.0)
    return arm_to_y(p, other, 85.0, -0.10, -80.0, -30.0)


_KA = {'H': half_kneel()}
for _k in 'PJS':
    for _f in 'LR':
        _KA[_k + _f] = kneel_arms(_k, _f)


def _ka_seq():
    seq = [['H', 'PL', s(0.25)], ['PL', 'PR', s(0.5)], ['PR', 'PL', s(0.5)], ['PL', 'PR', s(0.5)], ['PR', 'JL', s(0.25)]]
    for a, b in (('JL', 'JR'), ('JR', 'JL'), ('JL', 'JR'), ('JR', 'JL')):
        seq.append([a, b, 8])                                  # 1,5 Zyklen je Sekunde
    seq.append(['JL', 'SR', 4])
    cur = 'SR'
    for _ in range(11):                                        # 2,4 Zyklen je Sekunde (5 Bilder je Halbzyklus)
        nxt = 'SL' if cur == 'SR' else 'SR'
        seq.append([cur, nxt, 5])
        cur = nxt
    seq.append([cur, 'H', 5])
    return seq


mv('ex-kneeling-arm-drill', _KA,
   ('Halbknien: linker Fuß flach vorn, Knie 90° über dem Sprunggelenk; rechtes Knie am Boden senkrecht unter dem '
    'Hüftgelenk, Zehen aufgestellt; Rumpf aufrecht, Hüftgelenke 51 cm, Schultergelenke 102 cm; Arme hängen.',
    {'PL': 'Pendel: Ellbogen 15°, linke Schulter 70° vor (Hand 89 cm), rechte 40° zurück.',
     'JL': 'Joggen: Ellbogen 90°, linke Hand vorn auf Brusthöhe (86 cm), rechte neben der Hüfte.',
     'SL': 'Sprint: Ellbogen 85°, linke Hand vorn auf Kinnhöhe (113 cm), rechte 10 cm hinter der Hüfte (58 cm hoch).',
     'PR': 'Gegengleich.'},
    'Rumpf aufrecht ohne Drehung, Becken, Beine.',
    'Linker Fuß flach, rechtes Knie und rechte Zehen am Boden.'),
   _ka_seq(),
   {'cam': [-3.4, -0.25, 0.90], 'target': [0.0, -0.15, 0.70], 'lens': 40},
   soll={'H': {'knieL': (90, 1), 'rumpf': (0, 2), 'becken': (None, None, 51), 'schulterL': (None, None, 102),
               },
         'PL': {'ellbogenL': (15, 1), 'ellbogenR': (15, 1)},
         'JL': {'ellbogenL': (90, 1), 'griffL': (None, None, 86)},
         'SL': {'ellbogenL': (85, 1), 'ellbogenR': (85, 1), 'griffL': (None, None, 113)},
         'SR': {'ellbogenR': (85, 1), 'griffR': (None, None, 113)}})


# ---------- #2093 Linearer Start in drei Phasen ----------
# Startstellung: linker Fuß flach (Sprunggelenk y 0, Zehen 5 cm hinter der Linie), rechter Fuß auf dem Ballen 51° steil,
# Zehen 12 cm hinter der linken Ferse, Spur 15 cm. Mit Knie 100° (links) und 110° (rechts) stehen die Hüftgelenke auf
# 64 cm, 9,5 cm hinter dem linken Sprunggelenk; das rechte Knie liegt neben dem linken Fuß 18 cm über dem Boden. Damit die
# gestreckte rechte Hand die Linie erreicht, ist der Rumpf 84° vorgeneigt (bei 60° fehlen 16 cm).
# Laufen: die Kamera läuft mit (Becken bleibt bei y 0, die Linie gleitet zurück). Aufsätze: rechts 70 cm vor dem
# linken Startfuß, links 90 cm weiter, rechts 110 cm weiter; Fuß jeweils hinter dem Knie (Becken 15 cm vor dem Fuß).
LS_X = 0.075
LS_TOE = -0.171
LS_LINE = LS_TOE - 0.05


def stance_body(hip, lean, head, feet, x=LS_X):
    """Wie feet_pose, aber mit eigener Kopfhaltung (head = Neigung des Kopfes)."""
    p = body((0.0, hip[0], hip[1]), lean, head=head)
    for side, (ank, fd) in feet.items():
        p = ankle_to(p, side, list(ank), pole=(0.0, -1.0, 0.0))
        p['foot' + side] = dir_to('foot' + side, fd)
    return p


def _follow(p, hy, line=True):
    """Kamera läuft mit: Pose um die Beckenlage hy zurückschieben, Linie als Pose-Punkt LINE."""
    p = dict(p)
    p['dy'] -= hy
    if line:
        p.update(LINEx=0.0, LINEy=LS_LINE - hy, LINEz=0.0)
    return p


def start_stance():
    import messung
    from ablauf_lunge import fk_end
    f = math.radians(51.0)
    feet = {'L': ((LS_X, 0.0, LG_ANK), _deg_foot(8.5)),
            'R': ((-LS_X, 0.19 + 0.173 * math.cos(f), 0.046 + 0.173 * math.sin(f)), _deg_foot(51.0))}
    go = (1 - messung.GRIP) * 0.161

    def at(th):
        p = stance_body((0.095, 0.628), th, th + 25.0, feet)
        p = hand_to(p, 'R', [-0.16, LS_LINE, 0.005 + go], (0.0, -0.3, 1.0), hand=[0.0, 0.0, -1.0])
        for b in ('upperarmL', 'forearmL', 'handL'):
            p[b] = dir_to(b, [0.15, 1.0, 0.0])
        return p
    th = _bisect(lambda t: fk_end(at(t), 'handR')[2] - 0.006, 70.0, 88.0)
    return _follow(at(th), 0.095)


def run_pose(hip, lean, stance, swing, arm_front):
    """Laufpose: stance/swing = (Seite, Sprunggelenk, Fußwinkel); Arm arm_front 50° vor, der andere 45° zurück,
    Ellbogen 90°."""
    p = stance_body(hip, lean, lean - 10.0, {stance[0]: (stance[1], _deg_foot(stance[2])),
                                              swing[0]: (swing[1], _deg_foot(swing[2]))})
    other = 'R' if arm_front == 'L' else 'L'
    return _follow(arm(arm(p, arm_front, 50.0, 90.0), other, -45.0, 90.0), hip[0])


def _sx(side):
    return LS_X if side == 'L' else -LS_X


def toe_off(side, toe_y):
    a = math.radians(60.0)
    return (side, (_sx(side), toe_y + 0.173 * math.cos(a), 0.046 + 0.173 * math.sin(a)), 60.0)


def drive(side, hip):
    return (side, (_sx(side), hip[0] - 0.22, hip[1] - 0.50), 10.0)


def land(side, ank_y):
    return (side, (_sx(side), ank_y, LG_ANK), 8.5)


def trail(side, hip):
    return (side, (_sx(side), hip[0] + 0.32, hip[1] - 0.46), 40.0)


def linear_start():
    P = {'S': start_stance()}
    h = (-0.62, 0.80)
    P['P'] = run_pose(h, 45.0, toe_off('L', LS_TOE), drive('R', h), 'L')
    h = (-0.85, 0.80)
    P['R1'] = run_pose(h, 42.0, land('R', -0.70), trail('L', h), 'L')
    h = (-1.30, 0.84)
    P['L1'] = run_pose(h, 40.0, toe_off('R', -0.70 - 0.171), drive('L', h), 'R')
    h = (-1.75, 0.86)
    P['L2'] = run_pose(h, 37.0, land('L', -1.60), trail('R', h), 'R')
    h = (-2.15, 0.88)
    P['R2'] = run_pose(h, 34.0, toe_off('L', -1.60 - 0.171), drive('R', h), 'L')
    h = (-2.80, 0.90)
    P['R3'] = run_pose(h, 30.0, land('R', -2.70), trail('L', h), 'L')
    return P


_LS = linear_start()
mv('ex-linear-3-part-start-technique', _LS,
   ('Startstellung an der Linie: linker Fuß flach, Zehen 5 cm hinter der Linie; rechter Fuß auf dem Ballen, Zehen 12 cm '
    'hinter der linken Ferse, Spur 15 cm; linkes Knie 100°, rechtes 110°, rechtes Knie 18 cm über dem Boden neben dem '
    'linken Fuß; Hüftgelenke 64 cm; Rumpf 84° vor (Kopf gesenkt, 67 cm); rechte Hand gestreckt, Fingerspitzen auf der Linie; '
    'linker Arm gestreckt waagerecht nach hinten.',
    {'P': 'Abdruck: linkes Bein streckt sich bis auf die Zehen, rechtes Knie schnellt vor; linker Arm vor, rechter '
          'zurück; Rumpf 45°.',
     'R1': 'Erster Schritt: rechter Fuß setzt 70 cm vor dem linken Startfuß auf, hinter dem Knie; Rumpf 42°.',
     'L2': 'Zweiter Schritt: linker Fuß 90 cm weiter; Rumpf 37°.',
     'R3': 'Dritter Schritt: rechter Fuß 110 cm weiter; Rumpf 30°, Hüftgelenke 91 cm, 2,9 m vor dem Start.'},
    'In der Startstellung alles.',
    'Füße flach bzw. auf dem Ballen; in der Flugphase kein Fuß am Boden.'),
   [['S', 'S', s(1.0)], ['S', 'P', s(0.25)], ['P', 'R1', s(0.25)], ['R1', 'L1', s(0.2)], ['L1', 'L2', s(0.3)],
    ['L2', 'R2', s(0.2)], ['R2', 'R3', s(0.3)]],
   {'cam': [-4.4, -0.2, 0.80], 'target': [0.0, -0.2, 0.60], 'lens': 40},
   props=[G.rohr({'at': 'p:LINE', 'off': [-0.6, 0.0, 0.002]}, {'at': 'p:LINE', 'off': [0.6, 0.0, 0.002]}, 0.025, '#E8E8E8')],
   soll={'S': {'knieL': (100, 3), 'knieR': (110, 3), 'rumpf': (84, 2), 'becken': (None, None, 64)},
         'P': {'rumpf': (45, 2)}, 'R3': {'rumpf': (30, 2)}})


# ---------- #2094 Ausfallschritt-Sprint an der Multipresse ----------
# Schrittstellung 90 cm (hinterer Ballen hinter dem vorderen Sprunggelenk), Spur 20 cm. Unten vorderes Knie 90°, hinteres
# Knie 8 cm über dem Boden: bei 90 cm steht das vordere Schienbein 5° vor, Becken 53 cm; die Stange (oberes Trapez)
# steht dann 46 cm hinter dem vorderen Sprunggelenk, also über der Mitte der Füße. Oben (hinteres Knie 5°) und im Sprung
# bleibt die Stange in derselben Führung.
LP_X = 0.10


def lunge_jump(front):
    from ablauf_lunge import _hip_mid, joint, lunge_low, with_back_bar
    import messung
    rear = 'R' if front == 'L' else 'L'
    low, _ = lunge_low(front, shin=5.0, knee=90.0, lean=0.0, gap=0.08, ball=0.90, x=LP_X)
    lb = with_back_bar(low, 'BAR', 0.25)
    ank_f, ank_r = joint(low, 'foot' + front), joint(low, 'foot' + rear)
    c = _hip_mid(low)

    def top(z, dy=0.0):
        p = body((0.0, c[1] + dy, z), 0.0, head=0.0)
        p = ankle_to(p, front, ank_f, pole=(0.0, -1.0, 0.0))
        p['foot' + front] = low['foot' + front]
        p = ankle_to(p, rear, ank_r, pole=(0.0, -1.0, -0.3))
        p['foot' + rear] = low['foot' + rear]
        return p
    dy = lb['BARy'] - with_back_bar(top(c[2] + 0.30), 'BAR', 0.25)['BARy']
    z = _bisect(lambda m: messung.winkel(top(m, dy), ROOT0)[0]['knie' + rear] - 5.0, c[2] + 0.05, c[2] + 0.40)
    lt = with_back_bar(top(z, dy), 'BAR', 0.25)
    # Sprung: dieselbe Haltung 8 cm höher, Füße gestreckt (Zehen unten)
    j = top(z, dy)
    j['foot' + front] = dir_to('foot' + front, _deg_foot(55.0))
    j['foot' + rear] = dir_to('foot' + rear, _deg_foot(70.0))
    j['dz'] += 0.176
    lj = with_back_bar(j, 'BAR', 0.25)
    return lt, lb, lj, c, z, dy


def lunge_switch(c, z, dy):
    """Mitte des Wechsels in der Luft: Beine schwingen aneinander vorbei, Füße 15 cm über dem Boden."""
    from ablauf_lunge import with_back_bar
    p = body((0.0, c[1] + dy, z + 0.12), 0.0, head=0.0)
    for side, sx, fy in (('L', 1, -0.12), ('R', -1, 0.12)):
        p = ankle_to(p, side, [sx * LP_X, c[1] + dy + fy, 0.23], pole=(0.0, -1.0, 0.0))
        p['foot' + side] = dir_to('foot' + side, _deg_foot(50.0))
    return with_back_bar(p, 'BAR', 0.25)


def plates_5kg(pt='BAR'):
    out = []
    for sx in (-1, 1):
        out.append({'t': 'line', 'from': {'at': 'p:' + pt, 'off': [sx * 0.785, 0.0, 0.0]},
                    'to': {'at': 'p:' + pt, 'off': [sx * 0.815, 0.0, 0.0]}, 'r': 0.14, 'color': '#C23A3A'})
    return out


_LJ_A, _LJ_B, _LJ_J, _LJ_C, _LJ_Z, _LJ_DY = lunge_jump('R')
_LJL_A, _LJL_B, _LJL_J, _, _, _ = lunge_jump('L')
_LJ = {'AR': _LJ_A, 'BR': _LJ_B, 'JR': _LJ_J, 'X': lunge_switch(_LJ_C, _LJ_Z, _LJ_DY),
       'AL': _LJL_A, 'BL': _LJL_B, 'JL': _LJL_J}


def _lj_seq():
    out = []
    for f, o in (('R', 'L'), ('L', 'R')):
        out += [['A' + f, 'B' + f, s(0.6)], ['B' + f, 'J' + f, s(0.3)], ['J' + f, 'X', s(0.1)], ['X', 'J' + o, s(0.1)],
                ['J' + o, 'A' + o, s(0.5)]]
    return out


mv('ex-lunge-sprint', _LJ,
   ('Multipresse, Stange (15 kg + 2 × 5 kg) auf dem oberen Trapez, Obergriff außerhalb der Schultern; Schrittstellung '
    'rechts vorn, linker Ballen 90 cm hinter dem rechten Sprunggelenk, Spur 20 cm; hinteres Knie 5°, vorderes 49°, Stange 129 cm, senkrecht '
    'über der Mitte zwischen den Füßen.',
    {'BR': 'Unten: rechtes Knie 90°, Schienbein 5° vor; linkes Knie 8 cm über dem Boden; Becken 53 cm, Stange 108 cm.',
     'JR': 'Absprung: Beine gestreckt, Füße 8 cm über dem Boden, Stange steigt mit.',
     'X': 'Wechsel in der Luft: die Beine schwingen aneinander vorbei.',
     'AL': 'Gelandet: links vorn, rechts hinten; weiter in die nächste Absenkung.'},
    'Rumpf aufrecht, Hände an der Stange, Stange in der Führung.',
    'Vorderer Fuß flach, hinterer auf dem Ballen; im Sprung kein Fuß am Boden.'),
   _lj_seq(),
   {'cam': [-4.6, -1.2, 1.10], 'target': [0.0, 0.40, 0.85], 'lens': 40},
   props=G.multipresse(_LJ_B['BARy'], 'BAR', scheiben=0) + plates_5kg(),
   soll={'AR': {'knieL': (5, 1), 'rumpf': (0, 2)},
         'BR': {'knieR': (90, 1), 'rumpf': (0, 2), 'becken': (None, None, 53), 'zehenL': (None, -90, None)},
         'BL': {'knieL': (90, 1), 'rumpf': (0, 2)}})


# ---------- #2095 Krallen-Laufdrill ----------
# Kamera läuft mit (Becken fest bei y 0, Hüftgelenke 92 cm), der Standfuß gleitet unter dem Körper zurück: Aufsatz 10 cm
# vor der Hüfte, Abdruck 22 cm dahinter. Schwungbein: Ferse zum Gesäß (Oberschenkel senkrecht, Knie 140°), Vorbringen
# (Oberschenkel waagerecht, Knie 140°: Knie auf Hüfthöhe 92 cm), Krallen (Knie 30°, Aufsatz auf dem Ballen).
MC_HIP = 0.92


def _leg(p, side, thigh_deg, knee, foot):
    """Schwungbein über Winkel: Oberschenkel thigh_deg vor der Senkrechten, Knie knee gebeugt, Fußrichtung foot."""
    a, b = math.radians(thigh_deg), math.radians(thigh_deg - knee)
    p['thigh' + side] = dir_to('thigh' + side, [0.0, -math.sin(a), -math.cos(a)])
    p['shin' + side] = dir_to('shin' + side, [0.0, -math.sin(b), -math.cos(b)])
    p['foot' + side] = dir_to('foot' + side, foot)
    return p


def claw_pose(stance, ank_y, swing, phase, arm_front):
    """stance: Seite am Boden (Sprunggelenk bei ank_y; 'E' = Abdruck auf dem Ballen, 'C' = Aufsatz auf dem Ballen),
    swing: (Seite, Phase H|K)."""
    sx = LS_X if stance == 'L' else -LS_X
    if ank_y == 'E':
        a = math.radians(60.0)
        st = ((sx, 0.22, 0.046 + 0.173 * math.sin(a)), _deg_foot(60.0))
    elif ank_y == 'C':
        a = math.radians(30.0)
        st = ((sx, -0.10, 0.046 + 0.173 * math.sin(a)), _deg_foot(30.0))
    else:
        st = ((sx, ank_y, LG_ANK), _deg_foot(8.5))
    p = stance_body((0.0, MC_HIP), 0.0, 0.0, {stance: st})
    if phase == 'H':
        p = _leg(p, swing, -5.0, 140.0, [0.0, 0.5, -0.87])
    else:
        p = _leg(p, swing, 90.0, 140.0, [0.0, 0.3, -0.95])
    if arm_front is None:
        return arms_mid(p)
    other = 'R' if arm_front == 'L' else 'L'
    p = arm_to_z(p, arm_front, 90.0, 1.50, 30.0, 120.0)
    return arm(p, other, -55.0, 90.0)


def claw_poses():
    P = {}
    P['P0'] = claw_pose('R', 0.079, 'L', 'K', 'R')
    P['P2'] = claw_pose('L', 0.007, 'R', 'H', None)
    P['P3'] = claw_pose('L', 0.079, 'R', 'K', 'L')
    P['P5'] = claw_pose('R', 0.007, 'L', 'H', None)
    # Abdruck des einen und Aufsatz des anderen Beins zugleich
    for name, a, b, front in (('P1', 'R', 'L', 'R'), ('P4', 'L', 'R', 'L')):
        p = claw_pose(a, 'E', b, 'K', front)
        sx = LS_X if b == 'L' else -LS_X
        ca = math.radians(18.0)
        p = ankle_to(p, b, [sx, -0.10, 0.046 + 0.173 * math.sin(ca)], pole=(0.0, -1.0, 0.0))
        p['foot' + b] = dir_to('foot' + b, _deg_foot(18.0))
        P[name] = p
    return P


_MC = claw_poses()
_MC_SEQ = []
for _i in range(4):
    _MC_SEQ += [['P0', 'P1', 2], ['P1', 'P2', 4], ['P2', 'P3', 3], ['P3', 'P4', 2], ['P4', 'P5', 4], ['P5', 'P0', 2]]
mv('ex-moving-claw-series', _MC,
   ('Lockerer Lauf, Rumpf aufrecht, Hüftgelenke 92 cm, Arme 90°; die Kamera läuft mit.',
    {'P1': 'Rechts Abdruck (Hüfte gestreckt, Ballen 22 cm hinter der Hüfte), links krallt der Fuß von oben auf den '
           'Ballen 10 cm vor der Hüfte (Knie 30°).',
     'P2': 'Rechte Ferse zum Gesäß: Oberschenkel senkrecht, Knie 140°, Ferse 80 cm hoch.',
     'P3': 'Rechtes Knie vor bis Oberschenkel waagerecht (Knie 92 cm hoch), Ferse bleibt unter dem Gesäß; linker Arm '
           'vorn auf Kinnhöhe, rechter hinter der Hüfte.',
     'P4': 'Rechts krallt der Fuß auf den Boden, links Abdruck.'},
    'Rumpf aufrecht, Kopf.',
    'Aufsatz auf dem Ballen unter dem Körper, nie weit vorn.'),
   _MC_SEQ,
   {'cam': [-3.8, -0.2, 0.90], 'target': [0.0, -0.1, 0.85], 'lens': 40},
   soll={'P2': {'knieR': (140, 2), 'rumpf': (0, 2)}, 'P3': {'knieR': (140, 2), 'becken': (None, None, 92)},
         'P4': {'knieR': (30, 6)}})


# ---------- #2096 Prowler-Sprint ----------
# Mitgeführte Ansicht (Becken fest, Schlitten fest, Füße gleiten). Körper als Linie von der hinteren Ferse zum Kopf 45°:
# das Druckbein liegt gestreckt in der Rumpflinie, Ballen am Boden → Hüftgelenke 80 cm, Sprunggelenk hinten 59 cm hinter
# der Hüfte; Schultern 113 cm. Hände gestreckt an den hohen Stangen auf 110 cm (60 cm vor den Schultern). Der Landefuß
# setzt unter der Hüfte auf dem Ballen auf; Schwungknie mit Hüfte 80° (Knie 42 cm hoch).
PS_LEAN = 45.0


def prowler_pose(front, stance_y, swing):
    """front: Seite am Boden mit Sprunggelenk bei stance_y (intern, Ballen); swing: 'push' (anderes Bein gestreckt in
    der Rumpflinie) oder 'drive' (Hüfte 80°, Knie 90°)."""
    import ablauf_carry as C
    other = 'R' if front == 'L' else 'L'
    a = math.radians(PS_LEAN)
    leg = 0.845
    hz = 0.046 + 0.173 * math.sin(math.radians(60.0)) + leg * math.cos(a)
    fa = math.radians(60.0)
    st = ((_sx(front), stance_y, 0.046 + 0.173 * math.sin(fa)), _deg_foot(60.0))
    p = stance_body((0.0, hz), PS_LEAN, PS_LEAN - 10.0, {front: st})
    if swing == 'push':
        from ablauf_lunge import joint
        h = joint(p, 'thigh' + other)
        p = ankle_to(p, other, [_sx(other), h[1] + 0.847 * math.sin(a), h[2] - 0.847 * math.cos(a)], pole=(0.0, -1.0, 0.0))
        p['foot' + other] = dir_to('foot' + other, _deg_foot(60.0))
    else:
        p = _leg(p, other, 80.0 - PS_LEAN, 90.0, _deg_foot(20.0))
    old = C.PU_HAND_Z
    C.PU_HAND_Z = 1.10
    try:
        p = C.pu_arms(p)
    finally:
        C.PU_HAND_Z = old
    return p


def prowler_poses():
    return {'A': prowler_pose('L', 0.0, 'push'), 'B': prowler_pose('L', 0.30, 'drive'),
            'C': prowler_pose('R', 0.0, 'push'), 'D': prowler_pose('R', 0.30, 'drive')}


_PS = prowler_poses()


def ps_props():
    import ablauf_carry as C
    return C.pu_props(_PS)


mv('ex-prowler-sprint', _PS,
   ('Hände an den hohen Stangen des Prowlers (40 kg + 2 × 20 kg) auf 110 cm, Neutralgriff, Arme gestreckt, Schultern '
    '113 cm, 60 cm hinter den Händen; Körper als Linie von der hinteren Ferse zum Kopf 45° vor; linker Fuß unter der '
    'Hüfte auf dem Ballen, rechter 59 cm dahinter gestreckt.',
    {'A': 'Rechtes Bein hat abgedrückt (Knie gestreckt), linker Fuß unter der Hüfte.',
     'B': 'Rechtes Knie zieht vor (Hüfte 80°, Knie 43 cm hoch), linkes Bein schiebt.',
     'C': 'Gespiegelt: rechter Fuß unter der Hüfte, linkes Bein gestreckt.', 'D': 'Linkes Knie zieht vor.'},
    'Arme gestreckt, Rumpf 45°, Hände an den Stangen; Ansicht geht mit.',
    'Nur die Fußballen am Boden.'),
   [['A', 'B', 4], ['B', 'C', 3], ['C', 'D', 4], ['D', 'A', 3]] * 8,
   {'cam': [-3.4, -0.60, 0.80], 'target': [0.0, -0.40, 0.65], 'lens': 28},
   props=ps_props(),
   soll={'A': {'rumpf': (45, 3), 'knieR': (5, 5), 'ellbogenR': (0, 4), 'griffR': (None, None, 110)},
         'B': {'huefteR': (80, 3), 'ellbogenL': (0, 4)}})


# ---------- #2097 Seitsprung-Sprint ----------
# Hütchen 23 cm (Kleingeräte #1899) 20 cm links der Figur. Stand auf den Ballen (Fuß 25° steil), Knie und Hüfte 30°,
# Rumpf 15° vor; Sprung 50 cm seitlich, Füße 30 cm hoch, Becken 5 cm höher; Landung Knie 40°. Nach sechs Sprüngen
# Sprint 4 m nach vorn (Rumpf 40° → 15°).
SH_FOOT = 25.0
SH_FX = 0.05


def _shift(p, dx=0.0, dy=0.0):
    p = dict(p)
    p['dx'] += dx
    p['dy'] += dy
    return p


def hop_crouch(x, knee, lean, arms=True):
    a = math.radians(SH_FOOT)
    az = 0.046 + 0.173 * math.sin(a)
    b, h = hip_over_ankle(knee, knee, lean)
    feet = {s_: ((sx * SH_FX, 0.0, az), _deg_foot(SH_FOOT)) for s_, sx in (('L', 1), ('R', -1))}
    p = stance_body((-b, az + h), lean, 0.0, feet)
    p = arm(arm(p, 'L', 35.0, 90.0, out=0.1), 'R', 35.0, 90.0, out=0.1)
    return _shift(p, dx=x), az + h


def hop_air(x, hz):
    a = math.radians(40.0)
    p = stance_body((0.0, hz), 15.0, 0.0, {s_: ((sx * SH_FX, 0.0, 0.30 + 0.046 + 0.173 * math.sin(a)), _deg_foot(40.0))
                                           for s_, sx in (('L', 1), ('R', -1))})
    p = arm(arm(p, 'L', 35.0, 90.0, out=0.1), 'R', 35.0, 90.0, out=0.1)
    return _shift(p, dx=x)


def world_run(hip, lean, stance, swing, arm_front):
    p = run_pose(hip, lean, stance, swing, arm_front)
    p = _shift(p, dy=hip[0])
    for k in ('LINEx', 'LINEy', 'LINEz'):
        p.pop(k, None)
    return p


def side_hop_poses():
    S, hz = hop_crouch(0.0, 30.0, 15.0)
    P = {'S': S, 'L0': hop_crouch(0.0, 40.0, 20.0)[0], 'L1': hop_crouch(0.50, 40.0, 20.0)[0],
         'U': hop_air(0.25, hz + 0.05)}
    runs = [('P', (-0.40, 0.80), 40.0, toe_off('L', -0.171), drive('R', (-0.40, 0.80)), 'L'),
            ('R1', (-0.70, 0.82), 38.0, land('R', -0.55), trail('L', (-0.70, 0.82)), 'L'),
            ('Q1', (-1.15, 0.85), 35.0, toe_off('R', -0.72), drive('L', (-1.15, 0.85)), 'R'),
            ('L2', (-1.50, 0.87), 32.0, land('L', -1.35), trail('R', (-1.50, 0.87)), 'R'),
            ('Q2', (-1.98, 0.89), 28.0, toe_off('L', -1.52), drive('R', (-1.98, 0.89)), 'L'),
            ('R3', (-2.40, 0.90), 25.0, land('R', -2.25), trail('L', (-2.40, 0.90)), 'L'),
            ('Q3', (-2.90, 0.91), 22.0, toe_off('R', -2.42), drive('L', (-2.90, 0.91)), 'R'),
            ('L4', (-3.30, 0.92), 20.0, land('L', -3.15), trail('R', (-3.30, 0.92)), 'R'),
            ('Q4', (-3.80, 0.92), 18.0, toe_off('L', -3.32), drive('R', (-3.80, 0.92)), 'L'),
            ('R5', (-4.20, 0.92), 15.0, land('R', -4.05), trail('L', (-4.20, 0.92)), 'L')]
    for name, hip, lean, st, sw, af in runs:
        P[name] = world_run(hip, lean, st, sw, af)
    return P


_SH = side_hop_poses()


def _sh_seq():
    seq = [['S', 'U', 4], ['U', 'L1', 4]]
    for i in range(5):
        a, b = ('L1', 'L0') if i % 2 == 0 else ('L0', 'L1')
        seq += [[a, 'U', 4], ['U', b, 4]]
    # nach der letzten Landung (L0, 2,0 s) der Sprint bis 5,0 s
    names = ['L0', 'P', 'R1', 'Q1', 'L2', 'Q2', 'R3', 'Q3', 'L4', 'Q4', 'R5']
    frames = [7, 6, 8, 6, 8, 6, 8, 6, 8, 6]
    for i, f in enumerate(frames):
        seq.append([names[i], names[i + 1], f])
    return seq


mv('ex-side-hop-sprint', _SH,
   ('Hütchen (23 cm) 20 cm links der Figur; Füße geschlossen (10 cm), auf den Ballen, Knie und Hüfte 30°, Arme 90° vor '
    'dem Körper.',
    {'U': 'Über dem Hütchen: Füße 30 cm hoch, Knie angezogen, Becken 5 cm höher.',
     'L1': 'Landung 30 cm links des Hütchens (50 cm seitlich) auf den Ballen, Knie 40°.',
     'L0': 'Zurück an den Start; nach sechs Sprüngen Sprint nach vorn.',
     'R1': 'Erster Schritt nach vorn, Rumpf 38°.', 'R5': 'Nach 4 m: Rumpf 15°.'},
    'Rumpf frontal, Blick geradeaus.',
    'Landung auf den Ballen, Hütchen nie berührt.'),
   _sh_seq(),
   {'cam': [-5.0, -7.5, 1.10], 'target': [0.0, -2.0, 0.75], 'lens': 42},
   props=G.huetchen(0.20, 0.0),
   soll={'S': {'knieL': (30, 3), 'knieR': (30, 3), 'rumpf': (15, 2)},
         'L1': {'knieL': (40, 3), 'knieR': (40, 3), 'zehenL': (55, None, None)},
         'U': {'zehenL': (None, None, 34)}})


# ---------- #2098 Sprint-Drill mit einem Hütchen ----------
# Hütchen 23 cm (Kleingeräte #1899) 40 cm links der Figur. Trippeln am Platz (8 Kontakte je Sekunde, Füße 5 cm hoch),
# dann drei Runden um das Hütchen gegen den Uhrzeigersinn: Becken auf einem Kreis mit 50 cm Radius, 8 Schritte je Runde
# (1,5 s), Rumpf 10° vor und mit dem ganzen Körper 10° zur Kreismitte geneigt, Schwungknie mit Hüftbeugung 60°.
SC_CONE = (0.40, 0.0)
SC_R = 0.50


def _hip_c(p):
    from ablauf_lunge import joint
    return [(joint(p, 'thighL')[i] + joint(p, 'thighR')[i]) / 2 for i in range(3)]


def trip_pose(up, arm_front):
    """Trippeln: Fuß up 5 cm über dem Boden, der andere auf dem Ballen; Knie 25°, Rumpf 10° vor."""
    a = math.radians(SH_FOOT)
    az = 0.046 + 0.173 * math.sin(a)
    b, h = hip_over_ankle(26.0, 29.0, 10.0)
    feet = {s_: ((_sx(s_), 0.0, az + (0.05 if s_ == up else 0.0)), _deg_foot(SH_FOOT)) for s_ in 'LR'}
    p = stance_body((-b, az + h), 10.0, 0.0, feet)
    other = 'R' if arm_front == 'L' else 'L'
    return arm(arm(p, arm_front, 30.0, 90.0), other, -25.0, 90.0)


def circle_pose(stance, phi):
    """Laufpose (Standbein stance unter der Hüfte, anderes Knie hoch), um das Hütchen bei Winkel phi (Grad)."""
    from ablauf_lib import turn
    from ablauf_lunge import joint, turned
    from lib import BONES
    sw = 'R' if stance == 'L' else 'L'
    a = math.radians(SH_FOOT)
    st = ((_sx(stance), 0.0, 0.046 + 0.173 * math.sin(a)), _deg_foot(SH_FOOT))
    p = stance_body((0.03, 0.85), 10.0, 0.0, {stance: st})
    p = _leg(p, sw, 60.0 - 10.0, 90.0, _deg_foot(20.0))
    p = arm(arm(p, sw, -35.0, 90.0), stance, 45.0, 90.0)
    a0 = joint(p, 'foot' + stance)
    q = turn(p, BONES, 10.0, 'y')
    a1 = joint(q, 'foot' + stance)
    for k, i in (('dx', 0), ('dy', 1), ('dz', 2)):
        q[k] += a0[i] - a1[i]
    q = turned(q, phi - 180.0)
    c = _hip_c(q)
    f = math.radians(phi)
    q['dx'] += SC_CONE[0] + SC_R * math.cos(f) - c[0]
    q['dy'] += SC_CONE[1] + SC_R * math.sin(f) - c[1]
    return q


def cone_poses():
    P = {'TL': trip_pose('L', 'R'), 'TR': trip_pose('R', 'L')}
    for k in range(8):
        P['C%d' % k] = circle_pose('R' if k % 2 == 0 else 'L', 180.0 + 45.0 * k)
    return P


_SC = cone_poses()


def _sc_seq():
    seq = []
    for i in range(12):
        seq.append(['TL', 'TR', 3] if i % 2 == 0 else ['TR', 'TL', 3])
    seq[-1] = ['TR', 'C0', 3]
    for lap in range(3):
        for k in range(8):
            if lap == 2 and k == 7:
                break
            seq.append(['C%d' % k, 'C%d' % ((k + 1) % 8), 4 if k % 2 == 0 else 5])
    seq.append(['C7', 'TL', 5])
    return seq


mv('ex-single-cone-sprint-drill', _SC,
   ('Hütchen (23 cm) 40 cm links der Figur; Füße hüftbreit auf den Ballen, Knie 25°, Rumpf 10° vor; rechter Arm vorn '
    '(Ellbogen 90°), linker hinten.',
    {'TL': 'Trippeln: Füße wechseln mit 8 Kontakten je Sekunde, 5 cm hoch; Arme schlagen kurz mit.',
     'C0': 'Lauf um das Hütchen gegen den Uhrzeigersinn, Becken auf einem Kreis mit 50 cm Radius; Schwungknie mit '
           'Hüfte 60° (Knie 55 cm hoch); Körper 10° zur Kreismitte geneigt.',
     'C4': 'Gegenüber dem Start, Blick zum Hütchen.'},
    'Kopf, Blick zum Hütchen.',
    'Nur die Ballen am Boden, kurze Kontakte.'),
   _sc_seq(),
   {'cam': [-2.8, -2.8, 1.60], 'target': [0.40, 0.0, 0.50], 'lens': 32},
   props=G.huetchen(*SC_CONE),
   soll={'TL': {'knieR': (25, 3), 'rumpf': (10, 2)}, 'C0': {'huefteL': (60, 4)}})


# ---------- #2099 Sprint ----------
# Laufband-Darstellung (Becken fest, Standfuß gleitet zurück), Rumpf 10° vor. Je Halbschritt: Aufsatz auf dem Ballen
# 25 cm vor der Hüfte (Knie 20°, Hüftgelenke 92 cm), Nachgeben (Knie 40°, Fuß unter der Hüfte), Abdruck (Knie 10°,
# Sprunggelenk 25° gestreckt, Bein 20° hinter der Senkrechten), Flug (Becken 5 cm höher, Schwungoberschenkel mit
# Hüftbeugung 75°, Knie 130°; hinteres Bein Ferse zum Gesäß, Knie 120°).
SP_LEAN = 10.0


def sprint_pose(stance, phase, arm_front):
    sw = 'R' if stance == 'L' else 'L'
    if phase == 'TD':
        kn, st, swing = 20.0, ((_sx(stance), -0.25, 0.11), _deg_foot(12.0)), (-10.0, 120.0)
    elif phase == 'MS':
        kn, st, swing = 40.0, ((_sx(stance), 0.0, 0.10), _deg_foot(10.0)), (20.0, 130.0)
    else:
        a = math.radians(55.0)
        kn, st, swing = 10.0, ((_sx(stance), 0.28, 0.046 + 0.173 * math.sin(a)), _deg_foot(55.0)), (60.0, 125.0)
    import messung
    at = lambda z: stance_body((0.0, z), SP_LEAN, SP_LEAN, {stance: st})
    p = at(_bisect(lambda z: messung.winkel(at(z), ROOT0)[0]['knie' + stance] - kn, 0.70, 1.00))
    p = _leg(p, sw, swing[0], swing[1], _deg_foot(10.0))
    return sprint_arms(p, arm_front)


def sprint_flight(front, arm_front):
    """Flug: Bein front vorn (Hüftbeugung 75°, Knie 130°), das andere hinten (Oberschenkel 20° zurück, Knie 120°)."""
    back = 'R' if front == 'L' else 'L'
    p = body((0.0, 0.0, 0.97), SP_LEAN, head=SP_LEAN)
    p = _leg(p, front, 75.0 - SP_LEAN, 130.0, _deg_foot(10.0))
    p = _leg(p, back, -20.0, 120.0, _deg_foot(40.0))
    return sprint_arms(p, arm_front)


def sprint_arms(p, front):
    if front is None:
        return arms_mid(p)
    other = 'R' if front == 'L' else 'L'
    p = arm_to_z(p, front, 90.0, 1.50, 30.0, 120.0)
    return arm(p, other, -55.0, 90.0)


_SPR = {'TDR': sprint_pose('R', 'TD', 'L'), 'MSR': sprint_pose('R', 'MS', None), 'TOR': sprint_pose('R', 'TO', 'R'),
        'FLR': sprint_flight('L', 'R'),
        'TDL': sprint_pose('L', 'TD', 'R'), 'MSL': sprint_pose('L', 'MS', None), 'TOL': sprint_pose('L', 'TO', 'L'),
        'FLL': sprint_flight('R', 'L')}
_SPR_SEQ = [['TDR', 'MSR', 1], ['MSR', 'TOR', 1], ['TOR', 'FLR', 2], ['FLR', 'TDL', 2],
            ['TDL', 'MSL', 1], ['MSL', 'TOL', 2], ['TOL', 'FLL', 2], ['FLL', 'TDR', 2]] * 8
mv('ex-sprint', _SPR,
   ('Laufen bei Höchsttempo (Laufband-Darstellung, die Figur läuft auf der Stelle): Rumpf 10° vor, Kopf in Verlängerung, '
    'Ellbogen 90°.',
    {'TDR': 'Rechter Fuß setzt 25 cm vor der Hüfte auf dem Ballen auf (Ferse 2 cm hoch), Knie 20°.',
     'MSR': 'Rechtes Knie gibt bis 40° nach, Fuß unter der Hüfte.',
     'TOR': 'Abdruck über die Zehen: rechtes Knie 10°, Sprunggelenk gestreckt; linkes Knie zieht vor.',
     'FLR': 'Flug: Becken 5 cm höher, linker Oberschenkel 75° gebeugt (Knie 80 cm hoch), Ferse unter dem Gesäß '
            '(Knie 130°); rechtes Bein hinten, Ferse zum Gesäß (Knie 120°); rechte Hand vorn auf Kinnhöhe (150 cm), '
            'linke 10 cm hinter der Hüfte.'},
    'Kopf ruhig, Schultern ohne Drehung.',
    'Nur der Ballen am Boden, Ferse 2 cm hoch.'),
   _SPR_SEQ,
   {'cam': [-4.2, -0.10, 1.00], 'target': [0.0, -0.10, 0.85], 'lens': 40},
   soll={'TDR': {'knieR': (20, 3), 'rumpf': (10, 2)}, 'MSR': {'knieR': (40, 3)}, 'TOR': {'knieR': (10, 4)},
         'FLR': {'huefteL': (75, 3), 'knieL': (130, 2), 'knieR': (120, 2), 'griffR': (None, None, 150)}})


# ---------- #2100 Schwimmen 50-m-Sprints (Kraul) ----------
# Gebaut in Standhaltung und dann auf den Bauch gekippt (tilt gx 90): oben = vorn im Wasser, vorn = Wassertiefe. Je
# Armzyklus (1,08 s) sechs Lagen: Eintauchen, Fassen, Zugmitte (Ellbogen 90°), Druckende am Oberschenkel, Austauchen,
# Rückholen (Ellbogen hoch, 100°); links eine halbe Periode versetzt. Rollen 35–40° zur Seite des ziehenden Arms,
# sechs Beinschläge je Zyklus (Füße 30 cm auf und ab). Wasseroberfläche durchscheinend auf 1,00 m (Beckenboden = Boden).
SW_WATER = 1.00
SW_ARM = {  # (Oberarm, Unterarm) in Standhaltung, rechte Seite (x nach außen negativ)
    0: ([-0.10, -0.15, 1.0], [-0.08, -0.25, 1.0]),
    1: ([-0.12, -0.55, 0.85], [-0.05, -0.95, 0.30]),
    2: ([-0.15, -0.60, 0.80], [0.0, -0.80, -0.60]),
    3: ([-0.08, -0.15, -1.0], [-0.05, -0.10, -1.0]),
    4: ([-0.35, 0.80, -0.45], [-0.10, -0.10, -1.0]),
    5: ([-0.30, 0.90, 0.25], [0.0, -0.60, 0.80]),
}


def swim_pose(k, head_turn=0.0):
    from ablauf_lib import turn
    from lib import BONES, tilt
    from ablauf_lunge import joint
    p = body((0.0, 0.0, 0.94), 0.0, head=0.0)
    for side, sx, ph in (('R', 1, k % 6), ('L', -1, (k + 3) % 6)):
        ua, fa = SW_ARM[ph]
        p['upperarm' + side] = dir_to('upperarm' + side, [sx * ua[0], ua[1], ua[2]])
        p['forearm' + side] = dir_to('forearm' + side, [sx * fa[0], fa[1], fa[2]])
        p['hand' + side] = dir_to('hand' + side, [sx * fa[0], fa[1], fa[2]])
    down = 'R' if k % 2 == 0 else 'L'
    for side, sx in (('L', 1), ('R', -1)):
        d = -0.17 if side == down else 0.17
        p['thigh' + side] = dir_to('thigh' + side, [sx * 0.03, d * 0.6, -1.0])
        p['shin' + side] = dir_to('shin' + side, [sx * 0.03, d * (1.6 if side == down else 0.6), -1.0])
        p['foot' + side] = dir_to('foot' + side, [0.0, 0.25, -1.0])
    p = turn(p, BONES, 35.0 * math.sin(math.radians(60.0 * k)), 'z')
    if head_turn:
        p = turn(p, ['neck', 'head'], head_turn, 'z')
    q = tilt(p, gx=90)
    c = _hip_c(q)
    q['dx'] -= c[0]
    q['dy'] -= c[1]
    q['dz'] += SW_WATER - 0.12 - c[2]
    return q


_SW = {'K%d' % k: swim_pose(k) for k in range(6)}
_SW.update({'H1': swim_pose(1, 50.0), 'H2': swim_pose(2, 60.0), 'H4': swim_pose(4, -50.0), 'H5': swim_pose(5, -60.0)})


def _sw_seq():
    fr = [4, 5, 4, 4, 5, 4]
    names = []
    for cyc in range(3):
        for k in range(6):
            n = 'K%d' % k
            if cyc == 1 and k in (1, 2):
                n = 'H%d' % k
            if cyc == 2 and k in (4, 5):
                n = 'H%d' % k
            names.append(n)
    names.append('K0')
    return [[names[i], names[i + 1], fr[i % 6]] for i in range(len(names) - 1)]


mv('ex-swimming-50m-sprints', _SW,
   ('Kraul in Bauchlage, Körper waagerecht gestreckt, Hüfte knapp unter der Wasseroberfläche, Gesicht im Wasser, '
    'Blick zum Beckenboden; Darstellung am Platz.',
    {'K0': 'Rechte Hand taucht vor der rechten Schulter ein, Arm fast gestreckt; linke Hand am Oberschenkel.',
     'K2': 'Zugmitte rechts: Ellbogen hoch, 90°, Unterarm senkrecht nach unten unter der Brust; Körper rollt nach '
           'rechts.',
     'K3': 'Rechte Hand am Oberschenkel, Arm gestreckt; linke Hand taucht ein.',
     'K5': 'Rechts rückholen: Ellbogen voran über Wasser (100°), Hand nah am Wasser nach vorn.',
     'H2': 'Atmung (jeder dritte Zug): Kopf dreht mit, Mund an der Oberfläche.'},
    'Kopf in der Längsachse (außer Atmung), Körper waagerecht.',
    'Im Wasser, kein Bodenkontakt.'),
   _sw_seq(),
   {'cam': [-2.4, -2.2, 2.00], 'target': [0.0, 0.25, 0.85], 'lens': 38},
   props=[{'t': 'box', 'loc': [0.0, 0.3, SW_WATER], 'scale': [1.6, 2.2, 0.004], 'color': '#3A8FD0', 'alpha': 0.15}],
   soll={'K2': {'ellbogenR': (90, 12)}, 'K5': {'ellbogenR': (100, 15)}})


# ---------- #2101 Laufband-Intervalle ----------
# Laufband (Cardiogeräte #1890): Lauffläche 20 cm hoch, Figur in der vorderen Hälfte (Sprunggelenk im Stütz hinter
# der Vorderkante, 70 cm). Traben: Rumpf 5° vor, Schwungknie mit Hüftbeugung 40° (Knie 60 cm über dem Band), Ferse hinten bis
# Kniehöhe, Hand vorn 125 cm über dem Band (Brust); schnell: Rumpf 8° vor, Hüftbeugung 65° (Knie 72 cm), Fersen unter das
# Gesäß, Hand vorn auf Kinnhöhe, hinten 10 cm hinter der Hüfte. Alles 20 cm höher (Band).
TM_DECK = 0.20
TM_GAIT = {
    'T': dict(lean=5.0, td=(-0.20, 15.0), ms=35.0, to=(0.30, 10.0, 45.0), sw_td=(-15.0, 90.0), sw_ms=(10.0, 100.0),
              sw_to=(35.0, 95.0), fl_front=(40.0, 95.0), fl_back=(-15.0, 90.0), fl_z=0.95, hand=1.25, back=-35.0),
    'S': dict(lean=8.0, td=(-0.15, 20.0), ms=40.0, to=(0.30, 10.0, 55.0), sw_td=(-10.0, 120.0), sw_ms=(20.0, 130.0),
              sw_to=(55.0, 125.0), fl_front=(65.0, 125.0), fl_back=(-20.0, 125.0), fl_z=0.97, hand=1.50, back=-55.0),
}


def gait_pose(g, stance, phase, arm_front):
    import messung
    G_ = TM_GAIT[g]
    sw = 'R' if stance == 'L' else 'L'
    lean = G_['lean']
    if phase == 'FL':
        p = body((0.0, 0.0, G_['fl_z']), lean, head=lean)
        p = _leg(p, stance, G_['fl_front'][0] - lean, G_['fl_front'][1], _deg_foot(10.0))
        p = _leg(p, sw, G_['fl_back'][0], G_['fl_back'][1], _deg_foot(40.0))
    else:
        if phase == 'TD':
            (y, kn), swing = G_['td'], G_['sw_td']
            st = ((_sx(stance), y, LG_ANK + 0.01), _deg_foot(5.0))
        elif phase == 'MS':
            kn, swing = G_['ms'], G_['sw_ms']
            st = ((_sx(stance), 0.0, LG_ANK), _deg_foot(8.5))
        else:
            y, kn, fd = G_['to']
            swing = G_['sw_to']
            a = math.radians(fd)
            st = ((_sx(stance), y, 0.046 + 0.173 * math.sin(a)), _deg_foot(fd))
        at = lambda z: stance_body((0.0, z), lean, lean, {stance: st})
        p = at(_bisect(lambda z: messung.winkel(at(z), ROOT0)[0]['knie' + stance] - kn, 0.70, 1.00))
        p = _leg(p, sw, swing[0], swing[1], _deg_foot(10.0))
    if arm_front is None:
        p = arms_mid(p)
    else:
        other = 'R' if arm_front == 'L' else 'L'
        p = arm_to_z(p, arm_front, 90.0, G_['hand'], 10.0, 120.0)
        p = arm(p, other, G_['back'], 90.0)
    p = dict(p)
    p['dz'] += TM_DECK
    return p


def gait(g):
    """Doppelschritt: rechts Aufsatz, Mitte, Abdruck, Flug (linkes Bein vorn), dann links."""
    return {g + 'TDR': gait_pose(g, 'R', 'TD', 'L'), g + 'MSR': gait_pose(g, 'R', 'MS', None),
            g + 'TOR': gait_pose(g, 'R', 'TO', 'R'), g + 'FLR': gait_pose(g, 'L', 'FL', 'R'),
            g + 'TDL': gait_pose(g, 'L', 'TD', 'R'), g + 'MSL': gait_pose(g, 'L', 'MS', None),
            g + 'TOL': gait_pose(g, 'L', 'TO', 'L'), g + 'FLL': gait_pose(g, 'R', 'FL', 'L')}


_TM = dict(gait('T'), **gait('S'))


def _gait_seq(g, fr):
    n = [g + k for k in ('TDR', 'MSR', 'TOR', 'FLR', 'TDL', 'MSL', 'TOL', 'FLL')]
    return [[n[i], n[(i + 1) % 8], fr[i]] for i in range(8)]


def _tm_seq():
    slow = [2, 2, 2, 3, 2, 2, 2, 3]                     # 18 Bilder = 0,75 s
    fast = [2, 2, 1, 2, 2, 2, 1, 2]                     # 14 Bilder = 0,58 s
    seq = _gait_seq('T', slow) * 2
    mid = _gait_seq('T', [2, 2, 2, 2, 2, 2, 2, 2])      # Übergang 16 Bilder
    mid[-1] = ['TFLL', 'STDR', 2]
    seq += mid
    seq += _gait_seq('S', fast) * 5
    last = _gait_seq('S', fast)
    last[-1] = ['SFLL', 'TTDR', 2]
    return seq + last


mv('ex-treadmill-intervals', _TM,
   ('Laufband (Lauffläche 20 cm hoch, Handläufe 100 cm), Figur in der vorderen Hälfte; ruhiges Traben: Rumpf 5° vor, '
    'Arme 90° locker.',
    {'TFLR': 'Traben: Schwungknie mit Hüftbeugung 40° (Knie 60 cm über dem Band), Ferse hinten bis Kniehöhe; Hand vorn '
             'auf Brusthöhe (125 cm über dem Band), hinten an der Hüfte.',
     'SFLR': 'Schnell: Rumpf 8° vor, Hüftbeugung 65° (Knie 72 cm), Ferse unter dem Gesäß; Hand vorn auf Kinnhöhe '
             '(150 cm über dem Band), hinten 10 cm hinter der Hüfte.',
     'STDR': 'Aufsatz auf dem Mittelfuß unter dem Knie; die Figur bleibt auf derselben Stelle des Bands.'},
    'Stelle auf dem Band, Kopf; Hände berühren die Handläufe nie.',
    'Nur Fußkontakt mit dem Band.'),
   _tm_seq(),
   {'cam': [-4.6, 0.10, 1.20], 'target': [0.0, 0.05, 0.85], 'lens': 36},
   props=G.laufband(-0.70),
   soll={'TFLR': {'huefteL': (40, 4)}, 'SFLR': {'huefteL': (65, 4), 'knieL': (125, 3)}, 'TMSR': {'knieR': (35, 2)},
         'SMSR': {'knieR': (40, 2)}})
