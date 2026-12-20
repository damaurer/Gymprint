"""Neubau nach den Bewegungsabläufen (Epic #1861), Muster hip_abduction. Je Übung eine Bewegung a-<slug> nach
docs/bewegungsablaeufe/hip_abduction/<slug>.md; SOLL hält die Werte der Beschreibung fest, bauen.py misst nach.

24 Bilder je Sekunde: die Zeitfenster der Beschreibung ergeben die Bildzahlen im Ablauf.
"""
import math

import geraete as G
from ablauf_lib import (BECKENKAMM, ROOT0, ankle_to, body, carried, hand_body, hand_to, joint, leg_dir, on, rest_of, s,
                        dir_to, turn, turn_about)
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


def machine_props(pa, polster_innen, polster_hinten=0.0, polster_ab=0.115, polster_r=0.05):
    """Polster an den Knien (Mitte 5 cm über dem Kniegelenk), Beinarme und Fußrasten, die mit den Beinen schwenken.
    polster_hinten: Polstermitte so weit vom Knie zur Hüfte hin (Oberschenkelpolster: 0,12)."""
    pads, arms, rests = [], [], []
    for side, out in (('L', 1), ('R', -1)):
        knee = joint(pa, 'shin' + side)                       # Kniegelenk = Kopf des Schienbeins
        ankle = B_end(pa, 'shin' + side)
        o = -out if polster_innen else out
        px = knee[0] + o * polster_ab                        # Polstermitte neben dem Knie (Knie ~6 cm + Polster 5 cm)
        py = knee[1] - 0.02 + polster_hinten                 # vorn = −y: zur Hüfte hin = +y
        top = [px, py, knee[2] + 0.05 + 0.125]
        bot = [px, py, knee[2] + 0.05 - 0.125]
        pads.append(dict(G.rohr(on('thigh' + side, rest_of(pa, 'thigh' + side, top)),
                                on('thigh' + side, rest_of(pa, 'thigh' + side, bot)), polster_r, G.POLSTER)))
        foot = [ankle[0] + o * 0.0, ankle[1] - 0.06, ankle[2] - 0.075]  # Raste quer unter dem Mittelfuß
        r0 = [foot[0] - 0.06, foot[1], foot[2]]
        r1 = [foot[0] + 0.06, foot[1], foot[2]]
        rests.append(G.rohr(on('shin' + side, rest_of(pa, 'shin' + side, r0)), on('shin' + side, rest_of(pa, 'shin' + side, r1)), 0.02, G.METALL, 0.8))
        # Beinarm: von der Drehachse 8 cm vor dem Hüftgelenk waagerecht zum Polster, senkrechte Stütze zur Raste
        hip = joint(pa, 'thigh' + side)
        pivot = [hip[0], hip[1] - 0.08, 0.40]
        elbow = [px, py, 0.40]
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


# ---------- ex-banded-clamshell (#1864), ex-clamshell (#1865): Clamshell in linker Seitlage ----------
# Im Stand gebaut und mit tilt auf die linke Seite gelegt: Hüften 45°, Knie 90°, Beine übereinander, Fersen in Linie
# mit der Wirbelsäule (Knie 32 cm vor der Rumpflinie). Das rechte Bein dreht starr um die Achse Hüftgelenk–Sprunggelenk
# nach oben; Ferse bleibt liegen. Kniemitten liegen am Anfang 14 cm übereinander (Hüftbreite); Knieinnenseiten =
# Kniemitten − 11 cm (Kniebreite der Figur).
def clam_base():
    from lib import tilt
    p = body((0.0, 0.0, 0.9), 0, head=0)
    r45 = math.radians(45)
    for side in 'LR':
        p['thigh' + side] = point('thigh' + side, [0, -math.sin(r45), -math.cos(r45)])
        p['shin' + side] = point('shin' + side, [0, math.sin(r45), -math.cos(r45)])
        p['foot' + side] = point('foot' + side, [0, -0.2, -1])          # Fuß gestreckt in Verlängerung, Sohle hinten
    for b in ('upperarmL', 'forearmL', 'handL'):                       # unterer Arm über Kopf (170°), Kopf liegt darauf
        p[b] = point(b, [-0.06, -math.sin(math.radians(10)), math.cos(math.radians(10))])
    p = tilt(p, gy=90)                                                  # auf die linke Seite
    p = dict(p, dx=0.0, dy=0.0, dz=0.0)
    hip_l = joint(p, 'thighL')
    p = dict(p, dz=0.11 - hip_l[2] + p['dz'])                          # linkes Hüftgelenk 11 cm über dem Boden
    sh = joint(p, 'upperarmR')
    return hand_to(p, 'R', [sh[0] - 0.15, sh[1] - 0.19, 0.03], (0.0, 0.3, 1.0), hand=[0.4, -1, 0])


def clam_open(p, theta):
    hip = joint(p, 'thighR')
    from lib import fk
    ank = fk(p, ROOT0)['shinR'][1]
    axis = [ank[i] - hip[i] for i in range(3)]
    return turn_about(p, ['thighR', 'shinR', 'footR'], axis, theta)


def miniband_oberschenkel(pa):
    """Miniband (band.md: 5 cm breit, flach 30 cm) 5 cm oberhalb beider Kniegelenke um beide Oberschenkel: je ein
    Ring um den Oberschenkel und zwei Stränge dazwischen, die sich beim Öffnen dehnen."""
    out = []
    for side in 'LR':
        k = joint(pa, 'shin' + side)          # Kniegelenk
        h = joint(pa, 'thigh' + side)         # Hüftgelenk
        d = [h[i] - k[i] for i in range(3)]
        n = math.sqrt(sum(x * x for x in d))
        c0 = [k[i] + d[i] / n * 0.025 for i in range(3)]
        c1 = [k[i] + d[i] / n * 0.075 for i in range(3)]
        out.append({'t': 'line', 'from': on('thigh' + side, rest_of(pa, 'thigh' + side, c0)),
                    'to': on('thigh' + side, rest_of(pa, 'thigh' + side, c1)), 'r': 0.064, 'band': True})
    for off in (-1, 1):                         # Stränge vorn und hinten zwischen den Oberschenkeln
        ends = []
        for side in 'LR':
            k = joint(pa, 'shin' + side)
            ends.append(on('thigh' + side, rest_of(pa, 'thigh' + side, [k[0], k[1] + off * 0.045, k[2] + 0.05])))
        out.append({'t': 'line', 'from': ends[0], 'to': ends[1], 'r': 0.012, 'band': True})
    return out


cl_a = clam_base()
CLAM_CAM = {'cam': [-0.3, -1.40, 0.80], 'target': [-0.3, 0.0, 0.14], 'lens': 25}
CLAM_SEQ = [['A', 'B', s(1.2)], ['B', 'B', s(0.5)], ['B', 'A', s(2.3)]]
CLAM_RUHIG = 'Becken senkrecht (rollt nicht nach hinten), Füße zusammen, Oberkörper und Kopf, Hände.'
mv('ex-banded-clamshell', {'A': cl_a, 'B': clam_open(cl_a, 62)},
   ('Linke Seitlage auf der Matte, Kopf auf dem gestreckten linken Arm, Hüften 45° und Knie 90° gebeugt, Beine und '
    'Fersen übereinander, Miniband 5 cm über den Knien, rechte Hand vor der Brust am Boden.',
    {'A': 'Knie aufeinander, Band straff ohne Zug.',
     'B': 'Rechtes Knie um die Achse Hüfte–Ferse geöffnet, Oberschenkel 40° auseinander, Knieinnenseiten etwa 30 cm, Band gedehnt.'},
    CLAM_RUHIG, 'Linke Körperseite liegt auf der Matte.'),
   seq=CLAM_SEQ, cam=CLAM_CAM, ground='floor', props=[G.matte((-0.25, -0.12))] + miniband_oberschenkel(cl_a),
   soll={'A': {'schenkel': (0, 3), 'knieabstand': (14, 2), 'ellbogenR': (90, 5), 'huefteL': (45, 3), 'huefteR': (45, 3), 'knieL': (90, 3), 'knieR': (90, 3)},
         'B': {'schenkel': (40, 2), 'knieabstand': (44, 2), 'fussabstand': (14, 1), 'knieR': (90, 3)},
         'Weg': {'knoechelR': ('A', 'B', (0, 0, 0)), 'hueftR': ('A', 'B', (0, 0, 0))}})
mv('ex-clamshell', {'A': cl_a, 'B': clam_open(cl_a, 70)},
   ('Linke Seitlage auf der Matte, Kopf auf dem gestreckten linken Arm, Hüften 45° und Knie 90° gebeugt, Beine und '
    'Füße übereinander, rechte Hand vor der Brust am Boden.',
    {'A': 'Knie aufeinander.',
     'B': 'Rechtes Knie um die Achse Hüfte–Ferse geöffnet, Öffnungswinkel 45°, Knieinnenseiten 35 cm.'},
    CLAM_RUHIG, 'Linke Körperseite liegt auf der Matte.'),
   seq=CLAM_SEQ, cam=CLAM_CAM, ground='floor', props=[G.matte((-0.25, -0.12))],
   soll={'A': {'schenkel': (0, 3), 'knieabstand': (14, 2), 'knieL': (90, 3)},
         'B': {'schenkel': (45, 2), 'knieabstand': (47, 2), 'fussabstand': (14, 1), 'knieR': (90, 3)}})


# ---------- ex-hip-abduction-cable (#1866): Hüftabduktion am unteren Kabelzug, Gerät #1896 ----------
# Turm links, Rolle 10 cm hoch, 70 cm links der Körpermitte (8 cm vor der Körperebene, damit das Seil vor dem linken
# Schienbein vorbeiläuft). Rechtes Bein gestreckt von 10° Adduktion (vom Seil über die Mitte gezogen, Fuß schwebt) auf
# 35° Abspreizung; linke Hand am Haltegriff des Turms in 110 cm, rechte Hand am Beckenkamm.
KZ_ROLLE = (0.70, -0.08, 0.10)
KZ_GRIFF = (1.10, -0.21)       # Haltegriff 110 cm hoch, 21 cm vor der Rolle (Ellbogen 20°)


def cable_abd(a):
    """Stand auf dem linken Bein, rechtes Bein gestreckt um a Grad abgespreizt (negativ = Adduktion)."""
    p = body((0.0, 0.0, 0.8985), 0)
    hip_r = joint(p, 'thighR')
    r = math.radians(a)
    ank_r0 = [hip_r[0] + 0.85 * math.sin(math.radians(10)), hip_r[1] - 0.03, 0.05]
    p = ankle_to(p, 'L', [ank_r0[0] - 0.05, hip_r[1], 0.05])          # rechter Fuß 5 cm links und 3 cm vor dem linken
    d = [-math.sin(r), -0.03 / 0.85, -math.cos(r)]
    p = leg_dir(p, 'R', d)
    p = hand_to(p, 'L', [KZ_ROLLE[0] + 0.025 - 0.14, KZ_ROLLE[1] + KZ_GRIFF[1], KZ_GRIFF[0]], (0.5, 0.5, -0.6))
    return hand_body(p, 'R', *BECKENKAMM)


def ankle_cuff(pa, side):
    """Fußmanschette (kabelzug.md: Neopren 8 cm breit, D-Ring) um das Sprunggelenk; Seilende am D-Ring vorn außen."""
    from lib import fk
    k, a = fk(pa, ROOT0)['shin' + side]
    d = [k[i] - a[i] for i in range(3)]
    n = math.sqrt(sum(x * x for x in d))
    c0 = [a[i] + d[i] / n * 0.03 for i in range(3)]
    c1 = [a[i] + d[i] / n * 0.11 for i in range(3)]
    ring = [a[0] + 0.0, a[1] - 0.05, a[2] + 0.06]
    cuff = {'t': 'line', 'from': on('shin' + side, rest_of(pa, 'shin' + side, c0)),
            'to': on('shin' + side, rest_of(pa, 'shin' + side, c1)), 'r': 0.045, 'color': '#202329'}
    return cuff, on('shin' + side, rest_of(pa, 'shin' + side, ring))


kz_a = cable_abd(-10)
kz_b = cable_abd(35)
_cuff, _ring = ankle_cuff(kz_a, 'R')
_ring_a = carried(kz_a, 'shinR', _ring['rest'])
_l0 = math.dist(KZ_ROLLE, _ring_a)
mv('ex-hip-abduction-cable', {'A': kz_a, 'B': kz_b},
   ('Seitlich zum unteren Kabelzug (Turm links, Rolle 10 cm hoch, 70 cm links der Körpermitte), Manschette am rechten '
    'Knöchel, linke Hand am Haltegriff des Turms in 110 cm Höhe, rechte Hand am Beckenkamm.',
    {'A': 'Rechtes Bein gestreckt 10° über die Mitte gezogen, Fuß schwebt 1 cm über dem Boden 5 cm links und 3 cm vor dem linken.',
     'B': 'Rechtes Bein gestreckt 35° abgespreizt, Knöchel 59 cm rechts des linken; das Seil läuft vor dem linken Schienbein; kurz gehalten.'},
    'Oberkörper aufrecht, Becken waagerecht, Standbein, linke Hand am Griff.', 'Linker Fuß flach am Boden.'),
   seq=[['A', 'B', s(1.2)], ['B', 'B', s(0.5)], ['B', 'A', s(2.3)]],
   cam={'cam': [0.0, -4.6, 0.70], 'target': [0.25, 0.0, 0.92], 'lens': 46},
   props=G.mit_seil(G.kabelturm(KZ_ROLLE, 'links', _ring, last=4, griff=KZ_GRIFF), round(_l0, 4)) + [_cuff],
   soll={'A': {'abduktionR': (-10, 1.5), 'knieR': (0, 2), 'knieL': 5, 'rumpf': (0, 2), 'becken_quer': (0, 2),
               'ellbogenL': (20, 5), 'griffL': (None, None, 110)},
         'B': {'abduktionR': (35, 1.5), 'knieR': (0, 2), 'knieL': 5, 'rumpf': (0, 2), 'becken_quer': (0, 2), 'ellbogenL': (20, 5)},
         'Weg': {'knoechelR': ('A', 'B', (-63.5, None, 14))}})


# ---------- ex-machine-hip-abduction (#1867): Abduktoren-Maschine, 3° bis 45° ----------
mh_a = machine_seat(3, MS_GRIFF_Y)
mh_b = machine_seat(45, MS_GRIFF_Y, start=(mh_a, 3))
mh_v = [machine_seat(a, MS_GRIFF_Y, start=(mh_a, 3)) for a in (17, 31)]
_arms, _rests, _pads = machine_props(mh_a, polster_innen=False)
mv('ex-machine-hip-abduction', {'A': mh_a, 'B': mh_b, 'V1': mh_v[0], 'V2': mh_v[1]},
   ('Sitz der Abduktoren-Maschine 48 cm, Rücken an der 15° zurückgeneigten Lehne, Hüfte und Knie 90°, Kniemitten 20 cm '
    'auseinander, Füße auf den Stützen, Hände an den Griffen.',
    {'A': 'Knie zusammen, 3° abgespreizt.', 'B': 'Beide Hüften 45° abgespreizt, Kniemitten 78 cm auseinander, gehalten.'},
    'Oberkörper, Becken, Kniewinkel, Arme.', 'Gesäß auf dem Sitz, Füße auf den Stützen.'),
   seq=[['A', 'B', s(1.5), ['V1', 'V2']], ['B', 'B', s(1.0)], ['B', 'A', s(2.0), ['V2', 'V1']]],
   cam={'cam': [-1.25, -3.45, 1.2], 'target': [0.0, 0.05, 0.75], 'lens': 52}, ground='none',
   props=G.adduktoren_maschine(MS_HIP, _arms, _rests, _pads),
   soll={'A': {'abduktionL': (3, 1.5), 'abduktionR': (3, 1.5), 'beugungR': (90, 2), 'knieL': (90, 3), 'knieR': (90, 3),
               'knieabstand': (19, 2), 'rumpf': (-15, 2), 'becken': (0, None, 57)},
         'B': {'abduktionL': (45, 1.5), 'abduktionR': (45, 1.5), 'knieL': (90, 3), 'knieR': (90, 3),
               'knieabstand': (78, 2), 'rumpf': (-15, 2)}})


# ---------- ex-monster-walk (#1868): Monster Walk mit Minibändern an Knien und Knöcheln ----------
# Halbe Hocke: Rumpf 25° vor, Hüfte 35° (Oberschenkel 10° vor der Senkrechten), Knie 30° (Schienbein 20° vor),
# Fußmitten 35 cm auseinander. Je Schritt hebt ein Fuß 4 cm ab, schwingt auf einem flachen Bogen 10 cm nach außen
# (Fußmitten 45 cm, Bänder gespannt) und setzt 25 cm weiter vorn wieder 35 cm neben dem anderen auf; das Becken geht
# je Schritt 12,5 cm mit. Im Clip 4 Schritte vor, 4 zurück, je 0,6 s. Bei Knie 30° und Hüfte 35° steht das
# Sprunggelenk 6 cm hinter dem Hüftgelenk; Hüftgelenke 87 cm hoch (Beschreibung: 82 cm, das ergäbe Knie 50°).
MW_ANKLE = 0.05
MW_HZ = 0.860        # Mitte der Hüftgelenke im Stand (Parameter von body)
MW_HALF = 0.175


def mw_pose(yb, feet, swing=None):
    """Becken (Mitte der Hüftgelenke) bei y = yb (intern, vorn = −y); feet = {'L': y, 'R': y} der aufgesetzten Füße;
    swing = (Seite, Anteil 0–1, y von, y nach) für den schwingenden Fuß."""
    stagger = abs(feet['L'] - feet['R'])
    hz = MW_HZ - 0.01 * min(1.0, stagger / 0.25)          # bei versetzten Füßen 1 cm tiefer (Beschreibung: ± 1 cm)
    p = body((0.0, yb, hz), 25, head=37)
    for side, out in (('L', 1), ('R', -1)):
        x, y, z = out * MW_HALF, feet[side], MW_ANKLE
        if swing and swing[0] == side:
            u = swing[1]
            y = swing[2] + (swing[3] - swing[2]) * u
            x = out * (MW_HALF + 0.10 * math.sin(math.pi * u))
            z = MW_ANKLE + 0.04 * math.sin(math.pi * u)
        p = ankle_to(p, side, [x, y + 0.059, z], (out * 0.15, -1, 0))   # Knie über den Fußmitten
    return _mw_hands(p)


def _mw_hands(p):
    """Hände vor dem Bauch gefaltet, Ellbogen 90°."""
    for side in 'LR':
        p = hand_body(p, side, (0.24, -0.30, 0.02), (-0.2, -0.4, 1), hand=(0.15, 0.0, -1))
    return p


def mw_keys():
    """Schlüsselposen: S0 … S4 nach jedem Schritt vorwärts, dazu je Schritt zwei Zwischenposen im Schwung."""
    st = 0.25
    poses, seq = {}, []
    feet = {'L': 0.0, 'R': 0.0}
    order = ['R', 'L', 'R', 'L']
    yb = 0.0
    poses['S0'] = mw_pose(yb, feet)
    names = ['S0']
    for i, side in enumerate(order):                       # vorwärts (vorn = −y)
        y0 = feet[side]; y1 = y0 - st
        vias = []
        for k, u in enumerate((1 / 3, 2 / 3)):
            n = f'F{i}{k}'
            poses[n] = mw_pose(yb - st / 2 * u, feet, (side, u, y0, y1)); vias.append(n)
        feet = dict(feet, **{side: y1}); yb -= st / 2
        n = f'S{i + 1}'; poses[n] = mw_pose(yb, feet)
        seq.append([names[-1], n, s(0.6), vias]); names.append(n)
    for i, side in enumerate(order):                       # rückwärts, gleiche Schritte nach hinten
        y0 = feet[side]; y1 = y0 + st
        vias = []
        for k, u in enumerate((1 / 3, 2 / 3)):
            n = f'B{i}{k}'
            poses[n] = mw_pose(yb + st / 2 * u, feet, (side, u, y0, y1)); vias.append(n)
        feet = dict(feet, **{side: y1}); yb += st / 2
        n = f'R{i + 1}' if i < 3 else 'S0'
        if n != 'S0':
            poses[n] = mw_pose(yb, feet)
        seq.append([names[-1], n, s(0.6), vias]); names.append(n)
    return poses, seq


def miniband(pa, bone_a, bone_b, end, dist, r_ring):
    """Miniband um beide Beine an der Stelle dist (m) vom Gelenk end (0 Kopf, 1 Ende des Knochens) zur Mitte des
    Knochens hin: Ring um jedes Bein und zwei Stränge dazwischen."""
    from lib import fk
    out, ends = [], {}
    R = fk(pa, ROOT0)
    for bone in (bone_a, bone_b):
        h, t = R[bone]
        j, o = (h, t) if end == 0 else (t, h)
        d = [o[i] - j[i] for i in range(3)]
        n = math.sqrt(sum(x * x for x in d))
        c = [j[i] + d[i] / n * dist for i in range(3)]
        c0 = [c[i] - d[i] / n * 0.025 for i in range(3)]
        c1 = [c[i] + d[i] / n * 0.025 for i in range(3)]
        out.append({'t': 'line', 'from': on(bone, rest_of(pa, bone, c0)), 'to': on(bone, rest_of(pa, bone, c1)),
                    'r': r_ring, 'band': True})
        ends[bone] = c
    for off in (-1, 1):
        a = ends[bone_a]; b = ends[bone_b]
        out.append({'t': 'line', 'r': 0.012, 'band': True,
                    'from': on(bone_a, rest_of(pa, bone_a, [a[0] - r_ring * 0.6 * (1 if a[0] > b[0] else -1), a[1] + off * 0.035, a[2]])),
                    'to': on(bone_b, rest_of(pa, bone_b, [b[0] + r_ring * 0.6 * (1 if a[0] > b[0] else -1), b[1] + off * 0.035, b[2]]))})
    return out


mw_poses, mw_seq = mw_keys()
mv('ex-monster-walk', mw_poses,
   ('Halbe Hocke mit Minibändern 5 cm über den Knien und knapp über den Knöcheln: Fußmitten 35 cm auseinander, Knie '
    '30° über den Füßen, Hüfte 35°, Rumpf 25° vor, Hände vor dem Bauch gefaltet.',
    {'S0': 'Ausgangslage, beide Bänder straff.',
     'S1': 'Rechter Fuß hat 4 cm hoch auf einem Bogen 10 cm nach außen geschwungen und 25 cm weiter vorn aufgesetzt.',
     'S2': 'Linker Fuß genauso; 4 Schritte vor, dann 4 zurück.'},
    'Rumpfneigung, Beckenhöhe, Kniebeugung, Hände vor dem Bauch; Knie bleiben über den Füßen.', 'Standfuß flach am Boden.'),
   seq=mw_seq, cam={'cam': [-2.2, -2.3, 0.80], 'target': [0.0, -0.25, 0.70], 'lens': 40}, ground='clamp',
   props=miniband(mw_poses['S0'], 'thighL', 'thighR', 1, 0.05, 0.064) + miniband(mw_poses['S0'], 'shinL', 'shinR', 1, 0.06, 0.042),
   soll={'S0': {'knieL': (30, 3), 'knieR': (30, 3), 'huefteL': (35, 3), 'rumpf': (25, 2), 'fussabstand': (35, 1),
                'becken': (0, None, 87), 'ellbogenL': (90, 8), 'ellbogenR': (90, 8)},
         'F01': {'fussabstand': (45, 3), 'knieL': (30, 8)}, 'S1': {'knieL': (30, 8), 'knieR': (30, 8), 'becken': (0, None, (86))},
         'S2': {'knieL': (30, 3), 'knieR': (30, 3), 'fussabstand': (35, 1), 'becken': (0, 25, 87)},
         'Weg': {'becken': ('S0', 'S2', (0, 25, 0))}})


# ---------- ex-quadruped-hip-abduction (#1869): Vierfüßlerstand, Knie seitlich heben, Miniband über den Knien ----------
# Hüftgelenke 50 cm, Schultergelenke 58 cm (Rumpf 81° vor), Oberschenkel senkrecht, Unterschenkel waagerecht nach
# hinten, Fußrücken am Boden, Hände flach unter den Schultern (Handgelenke 4,5 cm hoch, Arme gestreckt), Blick
# senkrecht nach unten.
QA_LEAN = 77          # ergibt Schultergelenke 58 cm bei gestreckten Armen
# bei 90° Hüftbeugung bis 60° von der Senkrechten ab, Unterschenkel bleibt waagerecht nach hinten.
def quad_stance(a=0.0, lean=QA_LEAN):
    """Vierfüßlerstand; a = Abspreizung des rechten Oberschenkels von der Senkrechten (beide Knie hüftbreit 18 cm:
    Grundabspreizung 2,5°)."""
    p = body((0.0, 0.0, 0.50), lean, head=95)
    for side, out in (('L', 1), ('R', -1)):
        aa = math.radians(max(a, 2.5) if side == 'R' else 2.5)
        p['thigh' + side] = dir_to('thigh' + side, [out * math.sin(aa), 0.0, -math.cos(aa)])
        p['shin' + side] = dir_to('shin' + side, [0.0, 1.0, 0.0])        # Schienbein liegt waagerecht (Knie 90°)
        p['foot' + side] = dir_to('foot' + side, [0.0, 1.0, -0.35])
    for side, out in (('L', 1), ('R', -1)):
        sh = joint(p, 'upperarm' + side)
        p = hand_to(p, side, [sh[0], sh[1] - 0.07, 0.045], (out * 0.3, 1.0, 0.0), hand=[0.0, -1.0, 0.0])
    return p


qa_a = quad_stance(0)
qa_b = quad_stance(60)
mv('ex-quadruped-hip-abduction', {'A': qa_a, 'B': qa_b},
   ('Vierfüßlerstand auf der Matte, Hände unter den Schultern, Knie unter den Hüften (hüftbreit), Hüfte und Knie 90°, '
    'Rücken waagerecht, Miniband 5 cm über den Knien, Blick nach unten.',
    {'A': 'Beide Knie am Boden.',
     'B': 'Rechter Oberschenkel 60° seitlich abgespreizt, Knie 90°, Knie 23 cm hoch und 57 cm neben dem linken; Unterschenkel waagerecht nach hinten; Band gespannt.'},
    'Becken waagerecht, Rücken gerade, Arme gestreckt, linkes Bein.', 'Hände, linkes Knie, Schienbein und Fußrücken am Boden.'),
   seq=[['A', 'B', s(1.2)], ['B', 'B', s(0.5)], ['B', 'A', s(2.3)]],
   cam={'cam': [-2.0, 2.1, 0.90], 'target': [-0.1, -0.15, 0.32], 'lens': 44}, ground='floor',
   props=[G.matte((0.0, -0.15), laengs='y')] + miniband(qa_a, 'thighL', 'thighR', 1, 0.05, 0.064),
   soll={'A': {'becken': (0, None, 50), 'schulterL': (None, None, 58), 'abduktionR': (2.5, 1), 'knieR': (90, 4),
               'knieL': (90, 4), 'beugungL': (0, 2), 'beugungR': (0, 2), 'ellbogenL': (0, 6), 'ellbogenR': (0, 6), 'knieabstand': (18, 1.5)},
         'B': {'abduktionR': (60, 1), 'knieR': (90, 4), 'becken_quer': (0, 2)},
         'Weg': {'knieR': ('A', 'B', (-37, 0, 22))}})


# ---------- ex-seated-hip-abduction (#1870): Abduktoren-Maschine, Polster außen am Oberschenkel ----------
sh_a = machine_seat(3, MS_GRIFF_Y)
sh_b = machine_seat(40, MS_GRIFF_Y, start=(sh_a, 3))
sh_v = [machine_seat(a, MS_GRIFF_Y, start=(sh_a, 3)) for a in (15, 28)]
_arms, _rests, _pads = machine_props(sh_a, polster_innen=False, polster_hinten=0.12)
mv('ex-seated-hip-abduction', {'A': sh_a, 'B': sh_b, 'V1': sh_v[0], 'V2': sh_v[1]},
   ('Sitz der Abduktoren-Maschine 48 cm, Rücken flach an der 15° zurückgeneigten Lehne, Hüfte und Knie 90°, '
    'Oberschenkel parallel (Kniemitten 20 cm), Polster außen an den Oberschenkeln 12 cm vor den Knien, Füße auf den '
    'Stützen, Hände an den Griffen (Ellbogen 30°).',
    {'A': 'Beine geschlossen, 3° abgespreizt.', 'B': 'Beide Hüften 40° abgespreizt, Kniemitten 72 cm auseinander, Unterschenkel senkrecht; gehalten.'},
    'Rücken flach an der Lehne, Becken, Kniewinkel, Arme.', 'Gesäß auf dem Sitz, Füße auf den Stützen.'),
   seq=[['A', 'B', s(1.2), ['V1', 'V2']], ['B', 'B', s(0.8)], ['B', 'A', s(2.0), ['V2', 'V1']]],
   cam={'cam': [-1.25, -3.45, 1.2], 'target': [0.0, 0.05, 0.75], 'lens': 52}, ground='none',
   props=G.adduktoren_maschine(MS_HIP, _arms, _rests, _pads),
   soll={'A': {'abduktionL': (3, 1.5), 'abduktionR': (3, 1.5), 'beugungR': (90, 2), 'knieL': (90, 3), 'knieR': (90, 3),
               'knieabstand': (19, 2), 'rumpf': (-15, 2), 'ellbogenL': 30, 'ellbogenR': 30},
         'B': {'abduktionL': (40, 1.5), 'abduktionR': (40, 1.5), 'knieL': (90, 3), 'knieR': (90, 3),
               'knieabstand': (72, 2), 'rumpf': (-15, 2)},
         'Weg': {'knieR': ('A', 'B', (-26.6, None, 0))}})


# ---------- ex-side-lying-hip-abduction (#1871): Seitlage, gestrecktes Bein seitlich heben ----------
# Wie die Clamshell im Stand gebaut und auf die linke Seite gelegt, aber Beine gestreckt in Verlängerung des Rumpfs;
# das rechte Bein spreizt in der Körperebene von 0° auf 40° ab, Zehen zeigen nach vorn.
def side_lie(a):
    from lib import tilt
    p = body((0.0, 0.0, 0.9), 0, head=0)
    for side, out in (('L', 1), ('R', -1)):
        aa = math.radians(a if side == 'R' else 0.0)
        p['thigh' + side] = dir_to('thigh' + side, [out * math.sin(aa), 0.0, -math.cos(aa)])
        p['shin' + side] = dir_to('shin' + side, [out * math.sin(aa), 0.0, -math.cos(aa)])
        p['foot' + side] = dir_to('foot' + side, [out * 0.2 * math.sin(aa), -1.0, -0.15])   # Zehen nach vorn
    for b in ('upperarmL', 'forearmL', 'handL'):
        p[b] = point(b, [-0.06, -math.sin(math.radians(10)), math.cos(math.radians(10))])
    p = tilt(p, gy=90)
    p = dict(p, dx=0.0, dy=0.0, dz=0.0)
    hip_l = joint(p, 'thighL')
    p = dict(p, dz=0.11 - hip_l[2])
    sh = joint(p, 'upperarmR')
    return hand_to(p, 'R', [sh[0] - 0.15, sh[1] - 0.19, 0.03], (0.0, 0.3, 1.0), hand=[0.4, -1, 0])


sl_a = side_lie(0)
mv('ex-side-lying-hip-abduction', {'A': sl_a, 'B': side_lie(40)},
   ('Linke Seitlage auf der Matte, Kopf auf dem gestreckten linken Arm, Rumpf und Beine in einer Linie, Beine gestreckt '
    'übereinander, rechte Hand vor der Brust am Boden.',
    {'A': 'Rechtes Bein liegt auf dem linken.',
     'B': 'Rechtes Bein gestreckt 40° abgespreizt, Knöchel 55 cm über dem linken und 20 cm zum Kopf hin, in der Körperebene, Zehen nach vorn; gehalten.'},
    'Becken, Oberkörper, Kopf, linkes Bein, Hände.', 'Linke Körperseite liegt auf der Matte.'),
   seq=[['A', 'B', s(1.0)], ['B', 'B', s(0.5)], ['B', 'A', s(2.0)]],
   cam={'cam': [-0.1, -2.6, 0.50], 'target': [-0.1, 0.0, 0.35], 'lens': 30}, ground='floor',
   props=[G.matte((-0.1, -0.12))],
   soll={'A': {'abduktionR': (0, 2), 'knieR': (0, 3), 'knieL': (0, 3), 'huefteL': (0, 5), 'ellbogenR': (90, 6)},
         'B': {'abduktionR': (40, 1.5), 'knieR': (0, 3)},
         'Weg': {'knoechelR': ('A', 'B', (19.9, 0, 54.6))}})


# ---------- ex-supine-hip-abduction (#1872): Rückenlage, beide Beine mit Band um die Unterschenkel öffnen ----------
# Im Stand gebaut und auf den Rücken gelegt (tilt gx −90). Beine gestreckt von 3° auf 30° abgespreizt, Fersen gleiten
# auf dem Boden, Zehen senkrecht nach oben; Arme gestreckt neben dem Körper, Handflächen 10 cm neben dem Becken.
def supine(a):
    from lib import tilt
    p = body((0.0, 0.0, 0.9), 0, head=0)
    r = math.radians(a)
    for side, out in (('L', 1), ('R', -1)):
        d = [out * math.sin(r), 0.0, -math.cos(r)]
        p['thigh' + side] = dir_to('thigh' + side, d)
        p['shin' + side] = dir_to('shin' + side, d)
        p['foot' + side] = dir_to('foot' + side, [0.0, -1.0, -0.05])              # Sprunggelenk 0°, Zehen nach oben
    for side, out in (('L', 1), ('R', -1)):
        hip = joint(p, 'thigh' + side)
        p = hand_to(p, side, [hip[0] + out * 0.14, hip[1] - 0.02, hip[2] - 0.12], (out * 0.3, 0.2, 0.0), hand=[out * 0.05, 0.0, -1])
    p = tilt(p, gx=-90)
    p = dict(p, dx=0.0, dy=0.0, dz=0.0)
    return dict(p, dz=0.10 - joint(p, 'thighL')[2])


su_a = supine(3)
mv('ex-supine-hip-abduction', {'A': su_a, 'B': supine(30)},
   ('Rückenlage auf der Matte, Beine gestreckt und geschlossen, Zehen senkrecht nach oben, Band um beide Unterschenkel '
    'knapp über den Sprunggelenken, Arme gestreckt neben dem Körper.',
    {'A': 'Beine 3° abgespreizt, Band ohne Zug.',
     'B': 'Beide Hüften 30° abgespreizt, Fersen auf dem Boden je 40 cm nach außen geglitten, Zehen weiter nach oben; Band gespannt.'},
    'Becken, Oberkörper, Arme, Kopf; Fersen bleiben am Boden.', 'Rücken, Becken und Fersen liegen auf der Matte.'),
   seq=[['A', 'B', s(1.0)], ['B', 'B', s(0.5)], ['B', 'A', s(2.0)]],
   cam={'cam': [0.0, -2.35, 1.50], 'target': [0.0, -0.45, 0.10], 'lens': 34}, ground='floor',
   props=[G.matte((0.0, -0.35), laengs='y')] + miniband(su_a, 'shinL', 'shinR', 1, 0.06, 0.042),
   soll={'A': {'abduktionR': (3, 1), 'abduktionL': (3, 1), 'knieR': (0, 3), 'knieL': (0, 3), 'fussabstand': (24, 2)},
         'B': {'abduktionR': (30, 1), 'abduktionL': (30, 1), 'knieR': (0, 3), 'fussabstand': (99, 3)},
         'Weg': {'knoechelR': ('A', 'B', (-40, -11.7, None))}})
