"""Neubau nach den Bewegungsabläufen (Epic #1861), Muster sprint. Je Übung eine Bewegung a-<slug> nach
docs/bewegungsablaeufe/sprint/<slug>.md; SOLL hält die Werte der Beschreibung fest, bauen.py misst nach.
"""
import math

import geraete as G
from ablauf_lunge import LG_ANK, LG_X, _bisect, _deg_foot, feet_pose, swing_arms

from ablauf_lib import ROOT0, ankle_to, body, dir_to, s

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
