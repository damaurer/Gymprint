"""Neubau nach den Bewegungsabläufen (Epic #1861), Muster anti_rotation. Je Übung eine Bewegung a-<slug> nach
docs/bewegungsablaeufe/anti_rotation/<slug>.md; SOLL hält die Werte der Beschreibung fest, bauen.py misst nach.
"""
import math

import geraete as G
from ablauf_anti_extension import pike
from ablauf_carry import KB_COLOR, KF_DROP, _arm_len, arm_exact, kb_rack_props
from ablauf_lib import ROOT0, joint

M = {}
SPEC = {}
SOLL = {}


def mv(slug, poses, spec, seq, cam, props=(), ground='none', soll=None):
    mid = 'a-' + slug[3:]
    M[mid] = dict(cam, anchor=ROOT0, ground=ground, hold='none', props=list(props), poses=poses, seq=seq, slug=slug)
    SPEC[mid] = {'start': spec[0], 'pose': spec[1], 'ruhig': spec[2], 'boden': spec[3]}
    SOLL[mid] = soll or {}


# ---------- #2041 Renegade Row im Wechsel ----------
# Liegestütz auf den Henkeln zweier 16-kg-Kettlebells (Griffmitte 31,5 cm: Kugelmitte 10,5 cm + 21 cm), Henkelmitten
# 33 cm auseinander senkrecht unter den Schultern, Füße 60 cm auseinander. Gestreckte Arme senkrecht auf 31,5 cm hohe
# Griffe heben die Schultergelenke auf 92 cm. Rudern: Ellbogen 100°, Griff 28 cm höher und 21 cm hinter der Schulter.
RR_GZ = 0.105 + KF_DROP
RR_HX = 0.165
RR_AX = 0.30


def rr_alpha(solve=False):
    """Neigung des geraden Körpers, bei der die Arme gestreckt senkrecht auf die Griffe reichen."""
    if not solve:
        return RR_ALPHA
    lo, hi = 20.0, 60.0
    for _ in range(40):
        m = (lo + hi) / 2
        S = joint(pike(m, 0, ax=RR_AX), 'upperarmR')
        lo, hi = (m, hi) if S[2] - RR_GZ < _arm_len('R') - 1e-4 else (lo, m)
    return m


RR_ALPHA = 38.78                        # rr_alpha(True)


def rr_pose(row=None, grip=(0.0, 0.0)):
    """Stütz auf beiden Kettlebells; row = rudernde Seite, Griff grip = (nach hinten, nach oben) gegenüber dem Boden."""
    a = rr_alpha()
    p = pike(a, 0, ax=RR_AX, head=90 - a + 15)
    S = joint(p, 'upperarmR')
    for side, sx in (('L', 1), ('R', -1)):
        back, up = grip if side == row else (0.0, 0.0)
        g = [sx * RR_HX, S[1] + back, RR_GZ + up]
        pole = [sx * 0.2, 0.6, 1.0] if side == row else [sx * 0.3, 1.0, 0.3]
        p = arm_exact(p, side, g, pole)
        p['KB%sx' % side], p['KB%sy' % side], p['KB%sz' % side] = g[0], g[1], g[2] - KF_DROP
    return p


RR_ROW = (0.21, 0.28)
mv('ex-alternating-renegade-row', {'B': rr_pose(), 'R': rr_pose('R', RR_ROW), 'L': rr_pose('L', RR_ROW)},
   ('Liegestütz auf den Henkeln zweier 16-kg-Kettlebells (Neutralgriff, Henkelmitten 33 cm auseinander senkrecht unter '
    'den Schultern), Arme gestreckt, Schultergelenke 92 cm; Füße 60 cm auseinander auf den Zehen, Körper gerade.',
    {'B': 'Stütz auf beiden Kettlebells.',
     'R': 'Linke Kettlebell in den Boden drücken, rechts rudern: Ellbogen 100° nah am Rumpf, Kettlebell 28 cm gehoben '
          'neben den Rippen; ablegen.',
     'L': 'Gespiegelt: links rudern, rechts stützen.'},
    'Becken waagerecht, Stützarm gestreckt.',
    'Fußspitzen am Boden, Kettlebells stehen (außer der rudernden).'),
   [['B', 'R', 18], ['R', 'B', 20], ['B', 'L', 18], ['L', 'B', 20], ['B', 'B', 8]],
   {'cam': [-2.3, -2.6, 0.80], 'target': [0.0, -0.65, 0.45], 'lens': 34},
   props=[G.matte((0.0, -0.60), laengs='y')] + kb_rack_props('R', KB_COLOR) + kb_rack_props('L', KB_COLOR),
   soll={'B': {'ellbogenR': (0, 4), 'ellbogenL': (0, 4), 'schulterR': (None, None, 92), 'fussabstand': (60, 2),
               'griffR': (-16.5, None, 31.5)},
         'R': {'ellbogenR': (100, 3), 'ellbogenL': (0, 4), 'griffR': (None, 81.4, 59.5), 'becken_quer': (0, 5)},
         'L': {'ellbogenL': (100, 3), 'ellbogenR': (0, 4), 'becken_quer': (0, 5)}})
