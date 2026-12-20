"""Neubau nach den Bewegungsabläufen (Epic #1861), Muster hip_abduction. Je Übung eine Bewegung a-<slug> nach
docs/bewegungsablaeufe/hip_abduction/<slug>.md; SOLL hält die Werte der Beschreibung fest, bauen.py misst nach.

24 Bilder je Sekunde: die Zeitfenster der Beschreibung ergeben die Bildzahlen im Ablauf.
"""
import math

import geraete as G
from ablauf_lib import BECKENKAMM, FOOT_FLAT, ROOT0, ankle_to, body, hand_body, hand_to, joint, leg_dir, s

M = {}
SPEC = {}
SOLL = {}


def mv(slug, poses, spec, seq, cam, props=(), ground='clamp', soll=None):
    mid = 'a-' + slug[3:]
    M[mid] = dict(cam, anchor=ROOT0, ground=ground, hold='none', props=list(props), poses=poses, seq=seq, slug=slug)
    SPEC[mid] = {'start': spec[0], 'pose': spec[1], 'ruhig': spec[2], 'boden': spec[3]}
    SOLL[mid] = soll or {}


# ---------- ex-abduction-while-standing (#1862): Abduktion im Stand, linke Hand an der Stuhllehne ----------
# Becken 4 cm nach links (Gewicht auf dem linken Bein), rechtes Bein senkrecht unter dem Hüftgelenk (0°), linker Fuß
# 18 cm links davon (hüftbreit), linkes Knie 5° gebeugt. Stuhllehne 90 cm hoch, 45 cm links der Körpermitte; die
# Lehne steht 20 cm vor den Schultern, damit der linke Ellbogen bei der Hand auf der Lehne 30° gebeugt ist.
ABD_DX = 0.04
STUHL_X, STUHL_Y = 0.45, -0.20          # Mitte der Lehnenoberkante (vorn = −y)
STUHL_GRIFF = [STUHL_X, STUHL_Y, 0.92]  # Griffmitte der flach aufgelegten Hand


def abd_stand(a, near=None):
    """Stand auf dem linken Bein, rechtes Bein gestreckt um a Grad abgespreizt."""
    p = body((ABD_DX, 0.0, 0.899), 0)
    hip_r = joint(p, 'thighR')
    p = ankle_to(p, 'L', [hip_r[0] + 0.18, hip_r[1], 0.05])
    r = math.radians(a)
    p = leg_dir(p, 'R', [-math.sin(r), 0.0, -math.cos(r)])
    p = hand_to(p, 'L', STUHL_GRIFF, (0.6, 0.6, -0.4), hand=[0.1, -0.3, -1], near=near)
    return hand_body(p, 'R', *BECKENKAMM, near=near)


ab_a = abd_stand(0)
ab_b = abd_stand(35, near=ab_a)
mv('ex-abduction-while-standing', {'A': ab_a, 'B': ab_b},
   ('Aufrecht, Füße hüftbreit, Gewicht auf dem linken Bein (Becken 4 cm nach links), linke Hand auf der Lehne eines '
    'Stuhls links, rechte Hand am rechten Beckenkamm.',
    {'A': 'Beide Füße flach am Boden, rechtes Bein gestreckt.',
     'B': 'Rechtes Bein gestreckt 35° abgespreizt, Knöchel 49 cm weiter rechts und 15 cm hoch, Zehen nach vorn.'},
    'Oberkörper aufrecht, Becken waagerecht, Standbein, Arme.', 'Linker Fuß flach am Boden.'),
   seq=[['A', 'B', s(1.0)], ['B', 'B', s(0.5)], ['B', 'A', s(2.0)]],
   cam={'cam': [0.0, -4.4, 0.9], 'target': [0.1, 0.0, 0.88], 'lens': 58},
   props=G.stuhl([STUHL_X, STUHL_Y], seite='links'),
   soll={'A': {'knieL': 5, 'knieR': (0, 2), 'abduktionR': (0, 2), 'rumpf': (0, 2), 'becken_quer': (0, 2),
               'ellbogenL': 30, 'knoechelR': (None, None, 5), 'knoechelL': (None, None, 5), 'becken': (4, None, None),
               'griffL': (45, None, 92)},
         'B': {'abduktionR': (35, 2), 'knieR': (0, 2), 'knieL': 5, 'rumpf': (0, 2), 'becken_quer': (0, 2),
               'knoechelR': (None, None, 20), 'ellbogenL': 30, 'griffL': (45, None, 92)},
         'Weg': {'knoechelR': ('A', 'B', (-49, 0, 15))}})
