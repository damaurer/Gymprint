"""Neubau nach den Bewegungsabläufen (Epic #1861), Muster sprint. Je Übung eine Bewegung a-<slug> nach
docs/bewegungsablaeufe/sprint/<slug>.md; SOLL hält die Werte der Beschreibung fest, bauen.py misst nach.
"""
import math

import geraete as G
from ablauf_lunge import LG_ANK, LG_X, _bisect, _deg_foot, feet_pose, swing_arms

from ablauf_lib import ROOT0, dir_to, s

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
