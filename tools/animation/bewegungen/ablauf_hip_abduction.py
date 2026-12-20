"""Neubau nach den Bewegungsabläufen (Epic #1861), Muster hip_abduction. Je Übung eine Bewegung a-<slug> nach
docs/bewegungsablaeufe/hip_abduction/<slug>.md; SOLL hält die Werte der Beschreibung fest, bauen.py misst nach.

24 Bilder je Sekunde: die Zeitfenster der Beschreibung ergeben die Bildzahlen im Ablauf.
"""
import math

import geraete as G
from ablauf_lib import (BECKENKAMM, ROOT0, ankle_to, body, carried, hand_body, hand_to, joint, leg_dir, on, rest_of, s,
                        turn)
from lib import point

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


# ---------- ex-abductor (#1863): Abduktoren-Maschine, Gerät #1883 ----------
# Sitz 48 cm: Hüftgelenke 57 cm. Rücken an der 15° zurückgeneigten Lehne, Hüfte 90° (Oberschenkel waagerecht),
# Knie 90°, Unterschenkel senkrecht, Füße auf den Rasten. Die Beine schwenken um senkrechte Achsen durch die
# Hüftgelenke von 3° auf 40° Abspreizung; Polster außen an den Knien, Fußrasten schwenken mit.
MS_HIP = (0.0, 0.0, 0.57)
MS_LEAN = -15


def machine_seat(a, griff_y, start=None):
    """Sitz in der Abduktoren-/Adduktoren-Maschine, beide Oberschenkel waagerecht um a Grad abgespreizt. Mit start
    (Pose der Ausgangslage mit Abspreizung start[1]) werden die Beine starr um die Hochachse durch die Hüftgelenke
    gedreht, damit die Polster an derselben Stelle der Beine bleiben."""
    if start is not None:
        p0, a0 = start
        p = p0
        for side, out in (('L', 1), ('R', -1)):
            p = turn(p, ['thigh' + side, 'shin' + side, 'foot' + side], out * (a - a0))
        return p
    p = body(MS_HIP, MS_LEAN, head=0)
    r = math.radians(a)
    for side, out in (('L', 1), ('R', -1)):
        d = [out * math.sin(r), -math.cos(r), 0.0]          # Oberschenkel waagerecht, um a nach außen
        p['thigh' + side] = point('thigh' + side, d)
        p['shin' + side] = point('shin' + side, [0, 0, -1])
        p['foot' + side] = point('foot' + side, [d[0], d[1], -0.15])
    for side, out in (('L', 1), ('R', -1)):
        p = hand_to(p, side, [out * 0.26, griff_y, 0.505], (out * 0.8, 0.6, -0.2))
    return p


MS_GRIFF_Y = 0.02           # Griff in 50 cm Höhe so, dass die Ellbogen 30° gebeugt sind


def machine_props(pa, polster_innen):
    """Polster an den Knien (Mitte 5 cm über dem Kniegelenk), Beinarme und Fußrasten, die mit den Beinen schwenken."""
    pads, arms, rests = [], [], []
    for side, out in (('L', 1), ('R', -1)):
        knee = joint(pa, 'shin' + side)                       # Kniegelenk = Kopf des Schienbeins
        ankle = B_end(pa, 'shin' + side)
        o = -out if polster_innen else out
        px = knee[0] + o * 0.115                             # Polstermitte neben dem Knie (Knie ~6 cm + Polster 5 cm)
        top = [px, knee[1] - 0.02, knee[2] + 0.05 + 0.125]
        bot = [px, knee[1] - 0.02, knee[2] + 0.05 - 0.125]
        pads.append(dict(G.rohr(on('thigh' + side, rest_of(pa, 'thigh' + side, top)),
                                on('thigh' + side, rest_of(pa, 'thigh' + side, bot)), 0.05, G.POLSTER)))
        foot = [ankle[0] + o * 0.0, ankle[1] - 0.06, ankle[2] - 0.075]  # Raste quer unter dem Mittelfuß
        r0 = [foot[0] - 0.06, foot[1], foot[2]]
        r1 = [foot[0] + 0.06, foot[1], foot[2]]
        rests.append(G.rohr(on('shin' + side, rest_of(pa, 'shin' + side, r0)), on('shin' + side, rest_of(pa, 'shin' + side, r1)), 0.02, G.METALL, 0.8))
        # Beinarm: von der Drehachse 8 cm vor dem Hüftgelenk waagerecht zum Polster, senkrechte Stütze zur Raste
        hip = joint(pa, 'thigh' + side)
        pivot = [hip[0], hip[1] - 0.08, 0.40]
        elbow = [px, knee[1] - 0.02, 0.40]
        e = on('thigh' + side, rest_of(pa, 'thigh' + side, elbow))
        arms += [G.rohr(pivot, e, 0.025), G.rohr(e, on('thigh' + side, rest_of(pa, 'thigh' + side, bot)), 0.02),
                 G.rohr(e, on('shin' + side, rest_of(pa, 'shin' + side, [px, foot[1], foot[2]])), 0.02),
                 G.rohr(on('shin' + side, rest_of(pa, 'shin' + side, [px, foot[1], foot[2]])), on('shin' + side, rest_of(pa, 'shin' + side, r1 if out == -1 else r0)), 0.018),
                 G.rohr([pivot[0], pivot[1], 0.06], pivot, 0.03)]
    return arms, rests, pads


def B_end(p, bone):
    from lib import fk
    return fk(p, ROOT0)[bone][1]


ma_a = machine_seat(3, MS_GRIFF_Y)
ma_b = machine_seat(40, MS_GRIFF_Y, start=(ma_a, 3))
ma_v = [machine_seat(a, MS_GRIFF_Y, start=(ma_a, 3)) for a in (15, 28)]   # Zwischenstände auf dem Bogen
_arms, _rests, _pads = machine_props(ma_a, polster_innen=False)
mv('ex-abductor', {'A': ma_a, 'B': ma_b, 'V1': ma_v[0], 'V2': ma_v[1]},
   ('Sitz der Abduktoren-Maschine 48 cm, Rücken an der 15° zurückgeneigten Lehne, Hüfte und Knie 90°, Knie geschlossen '
    '(Kniemitten 20 cm auseinander), Füße auf den Rasten, Hände an den Griffen.',
    {'A': 'Beine geschlossen, 3° abgespreizt, Polster außen an den Knien.',
     'B': 'Beide Hüften 40° abgespreizt, Kniemitten 72 cm auseinander, kurz gehalten.'},
    'Oberkörper an der Lehne, Becken, Kniewinkel, Arme.', 'Gesäß auf dem Sitz, Füße auf den Rasten.'),
   seq=[['A', 'B', s(1.2), ['V1', 'V2']], ['B', 'B', s(0.8)], ['B', 'A', s(2.0), ['V2', 'V1']]],
   cam={'cam': [-1.25, -3.45, 1.2], 'target': [0.0, 0.05, 0.75], 'lens': 52}, ground='none',
   props=G.adduktoren_maschine(MS_HIP, _arms, _rests, _pads),
   soll={'A': {'abduktionL': (3, 1.5), 'abduktionR': (3, 1.5), 'beugungL': (90, 2), 'beugungR': (90, 2),
               'knieL': (90, 3), 'knieR': (90, 3), 'rumpf': (-15, 2), 'ellbogenL': 30, 'ellbogenR': 30,
               'becken': (0, None, 57)},
         'B': {'abduktionL': (40, 1.5), 'abduktionR': (40, 1.5), 'knieL': (90, 3), 'knieR': (90, 3), 'rumpf': (-15, 2),
               'ellbogenL': 30, 'ellbogenR': 30},
         'Weg': {'knieR': ('A', 'B', (-26.6, None, 0)), 'knieL': ('A', 'B', (26.6, None, 0))}})
