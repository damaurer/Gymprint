"""Neubau nach den Bewegungsabläufen (Epic #1861), Muster knee_extension. Je Übung eine Bewegung a-<slug> nach
docs/bewegungsablaeufe/knee_extension/<slug>.md; SOLL hält die Werte der Beschreibung fest, bauen.py misst nach.
"""
import math

import geraete as G
from ablauf_lib import ROOT0, body, carried, dir_to, hand_to, joint, on, rest_of, s

M = {}
SPEC = {}
SOLL = {}


def mv(slug, poses, spec, seq, cam, props=(), ground='clamp', soll=None):
    mid = 'a-' + slug[3:]
    M[mid] = dict(cam, anchor=ROOT0, ground=ground, hold='none', props=list(props), poses=poses, seq=seq, slug=slug)
    SPEC[mid] = {'start': spec[0], 'pose': spec[1], 'ruhig': spec[2], 'boden': spec[3]}
    SOLL[mid] = soll or {}


def sag(pitch, x=0.0):
    """Richtung in der Sagittalebene: pitch Grad unter der Waagerechten nach vorn (vorn = −y)."""
    r = math.radians(pitch)
    return [x, -math.cos(r), -math.sin(r)]


# ---------- Beinstrecker (Gerät #1888): Sitz 50 cm, Lehne 10° zurück, Drehachse in Flucht der Kniegelenke 56 cm ----------
BS_HIP_Z = 0.59        # Hüftgelenke 9 cm über dem Sitz
BS_KNEE_Z = 0.56       # Kniegelenk 6 cm über dem Sitz = Drehachse
BS_KNEE_X = 0.09       # Kniescheiben 18 cm auseinander
BS_LEAN = -10
BS_GRIFF_Z = 0.525     # Griffe (Gerät: 50 cm); der Arm des Modells ist 3 cm kürzer als der der Bezugsfigur, mit Ellbogen 20°
#                         reicht die Hand bis 52,5 cm
FUSS0 = math.degrees(math.atan(0.15))   # Fuß in Ruhe 8,5° unter der Senkrechten zum Schienbein (Sprunggelenk 0°)


def bs_pose(knee_r, knee_l, griff_y):
    """Sitz im Beinstrecker: Rumpf 10° zurück an der Lehne, Oberschenkel zum Knie auf der Achse, Unterschenkel um
    knee Grad gebeugt (Schwenk um das Kniegelenk), Füße 0° zum Schienbein, Hände an den Griffen."""
    p = body((0.0, 0.0, BS_HIP_Z), BS_LEAN, head=0)
    for side, out, k in (('L', 1, knee_l), ('R', -1, knee_r)):
        hip = joint(p, 'thigh' + side)
        knee = [out * BS_KNEE_X, hip[1] - 0.449, BS_KNEE_Z]
        d = [knee[i] - hip[i] for i in range(3)]
        p['thigh' + side] = dir_to('thigh' + side, d)
        tilt = math.degrees(math.atan2(-d[2], math.hypot(d[0], d[1])))       # Oberschenkel fällt nach vorn
        p['shin' + side] = dir_to('shin' + side, sag(tilt + k))
        p['foot' + side] = dir_to('foot' + side, sag(tilt + k - 90 + FUSS0))
    for side, out in (('L', 1), ('R', -1)):
        p = hand_to(p, side, [out * 0.25, griff_y, BS_GRIFF_Z], (out * 0.6, 0.6, -0.3))
    return p


def bs_props(pa, rolle_ab, beine='RL'):
    """Beinstrecker-Maschine passend zur Ausgangslage pa. Hebelarm, Rolle und Nockenscheibe hängen am rechten
    Schienbein (schwenken um die Achse mit); rolle_ab = Mitte der Rolle unter der Achse, am Schienbein entlang."""
    kr = joint(pa, 'shinR')
    ar = joint(pa, 'footR')                                    # Sprunggelenk
    d = [ar[i] - kr[i] for i in range(3)]
    n = math.sqrt(sum(v * v for v in d))
    d = [v / n for v in d]
    fwd = [0.0, -d[2], d[1]]                                  # senkrecht zum Schienbein nach vorn (Ebene y–z)
    if fwd[1] > 0:
        fwd = [-v for v in fwd]
    c = [kr[i] + d[i] * rolle_ab + fwd[i] * 0.105 for i in range(3)]   # Schienbein ~4,5 cm + Rolle 6 cm
    xs = (-BS_KNEE_X - 0.20, BS_KNEE_X + 0.20) if 'L' in beine else (-BS_KNEE_X - 0.20, -BS_KNEE_X + 0.20)
    ax = -BS_KNEE_X - 0.17                                     # Achse rechts neben dem Knie
    seat_front = kr[1] + 0.085                                 # 3 cm hinter der Kniekehle
    seat_back = 0.12                                           # Lehne am Rücken
    out = []
    # Rolle Ø 12 cm quer vor den Schienbeinen, Hebelarm von der Achse zur Rolle, Nocke 20 cm hinter der Achse
    out.append({'t': 'line', 'from': on('shinR', rest_of(pa, 'shinR', [xs[0], c[1], c[2]])),
                'to': on('shinR', rest_of(pa, 'shinR', [xs[1], c[1], c[2]])), 'r': 0.06, 'color': G.POLSTER})
    hebel_unten = [ax, c[1], c[2]]
    out.append(G.rohr(on('shinR', rest_of(pa, 'shinR', [ax, kr[1], kr[2]])), on('shinR', rest_of(pa, 'shinR', hebel_unten)), 0.025))
    out.append(G.rohr(on('shinR', rest_of(pa, 'shinR', hebel_unten)), on('shinR', rest_of(pa, 'shinR', [xs[0] + 0.01, c[1], c[2]])), 0.02))
    nocke = [ax, kr[1] - d[1] * 0.20, kr[2] - d[2] * 0.20]     # gegenüber der Rolle über der Achse
    out.append(G.rohr(on('shinR', rest_of(pa, 'shinR', [ax, kr[1], kr[2]])), on('shinR', rest_of(pa, 'shinR', nocke)), 0.03))
    out.append({'t': 'line', 'from': [ax - 0.03, kr[1], kr[2]], 'to': [ax + 0.005, kr[1], kr[2]], 'r': 0.035, 'color': '#C0262D'})
    # Sitz, Lehne 10° zurück, Säule, Grundrahmen, Achsträger rechts
    out.append(G.quader(-0.20, 0.20, seat_front, seat_back, 0.43, 0.50, G.POLSTER))
    out.append(G.quader(-0.10, 0.10, seat_front + 0.08, seat_back - 0.05, 0.06, 0.43, G.SCHWARZ))
    a = math.radians(10)
    mitte = [0.0, seat_back + 0.04 + 0.30 * math.sin(a), 0.50 + 0.30 * math.cos(a)]
    out.append(G.kipp_quader(mitte, [0.19, 0.04, 0.30], -10, G.POLSTER))
    out.append(G.kipp_quader([0.0, mitte[1] + 0.06, mitte[2] - 0.05], [0.05, 0.03, 0.30], -10))
    out.append(G.quader(-0.35, 0.40, seat_front - 0.10, 0.75, 0.0, 0.06, G.SCHWARZ))
    out.append(G.rohr([ax - 0.04, kr[1] + 0.05, 0.06], [ax - 0.04, kr[1] + 0.05, kr[2] - 0.05], 0.03))
    out.append(G.rohr([ax - 0.04, kr[1] + 0.05, kr[2] - 0.05], [ax - 0.04, kr[1], kr[2]], 0.03))
    for sx in (-1, 1):                                         # Haltegriffe waagerecht in 50 cm Höhe, 25 cm seitlich
        gx = sx * 0.25
        out.append(G.rohr([gx, seat_front + 0.10, BS_GRIFF_Z], [gx, seat_back - 0.05, BS_GRIFF_Z], 0.016, '#2A2E37'))
        out.append(G.rohr([gx, seat_back - 0.05, BS_GRIFF_Z], [sx * 0.10, seat_back - 0.05, 0.40], 0.018))
    # Gewichtsstapel links hinter dem Sitz, Seil von der Nocke über eine Rolle hinter dem Sitz (hebt sich 30 cm)
    sx0, sy0 = 0.30, 0.50
    out.append(G.quader(sx0 - 0.13, sx0 + 0.13, sy0 - 0.10, sy0 + 0.10, 1.40, 1.45, G.SCHWARZ))
    for xx in (sx0 - 0.12, sx0 + 0.12):
        out.append(G.quader(xx - 0.02, xx + 0.02, sy0 - 0.08, sy0 + 0.08, 0.06, 1.42, G.SCHWARZ))
    rolle = [ax, 0.45, kr[2] + 0.05]
    seil = {'t': 'line', 'from': rolle, 'to': on('shinR', rest_of(pa, 'shinR', nocke)), 'r': 0.005, 'color': '#0E0F12', 'id': 'seil'}
    out.append(seil)
    ecke = [sx0, sy0 - 0.09, rolle[2]]                         # quer hinter dem Sitz zur Säule, dort hinauf über die obere Rolle
    out.append({'t': 'line', 'from': rolle, 'to': ecke, 'r': 0.005, 'color': '#0E0F12'})
    out.append({'t': 'line', 'from': ecke, 'to': [sx0, sy0 - 0.09, 1.37], 'r': 0.005, 'color': '#0E0F12'})
    out.append({'t': 'line', 'from': [rolle[0], rolle[1] - 0.01, rolle[2]], 'to': [rolle[0], rolle[1] + 0.01, rolle[2]], 'r': 0.04, 'color': '#3A3F4A'})
    l0 = math.dist(rolle, nocke)
    for i in range(15):
        z0 = 0.08 + i * 0.026
        out.append(dict(G.quader(sx0 - 0.10, sx0 + 0.10, sy0 - 0.07, sy0 + 0.07, z0, z0 + 0.024, '#22262F'),
                        **({'follow': {'line': 'seil', 'ratio': 0.30 / 0.28, 'l0': round(l0, 4)}} if i >= 11 else {})))
    return out


BS_GRIFF_Y = -0.05
BS_SEQ = [['A', 'B', s(1.0)], ['B', 'B', s(1.0)], ['B', 'C', s(2.0)]]

le_a, le_b, le_c = bs_pose(90, 90, BS_GRIFF_Y), bs_pose(5, 5, BS_GRIFF_Y), bs_pose(80, 80, BS_GRIFF_Y)
mv('ex-legext', {'A': le_a, 'B': le_b, 'C': le_c},
   ('Sitz des Beinstreckers 50 cm, Rücken an der 10° zurückgeneigten Lehne, Oberschenkel auf dem Sitz, Kniegelenke '
    '56 cm hoch in Flucht der Drehachse, Knie 90°, Unterschenkel senkrecht, Rolle 35 cm unter der Achse vor den '
    'Schienbeinen, Hände an den Griffen neben dem Sitz.',
    {'A': 'Knie 90°, Unterschenkel senkrecht, Füße hängen frei.',
     'B': 'Knie auf 5° gestreckt, Unterschenkel fast waagerecht, Fußspitzen nach oben; gehalten.',
     'C': 'Abgesenkt bis Knie 80°, Gewicht nicht abgesetzt; nächste Wiederholung.'},
    'Becken, Rumpf, Kopf und Arme; Oberschenkel bleiben auf dem Sitz; Füße 0° zum Schienbein.',
    'Gesäß und Oberschenkel auf dem Sitz.'),
   seq=BS_SEQ, cam={'cam': [-3.4, -0.25, 0.56], 'target': [0.0, -0.30, 0.72], 'lens': 46}, ground='none',
   props=bs_props(le_a, 0.35),
   soll={'A': {'knieL': (90, 4), 'knieR': (90, 4), 'huefteR': (80, 5), 'rumpf': (-10, 2), 'ellbogenL': (20, 5),
               'ellbogenR': (20, 5)},
         'B': {'knieL': (5, 2), 'knieR': (5, 2)},
         'C': {'knieL': (80, 2), 'knieR': (80, 2)}})


# ---------- ex-single-leg-leg-extension (#1881): Beinstrecker einbeinig rechts, Rolle 33 cm unter der Achse ----------
sl_a, sl_b, sl_c = bs_pose(90, 90, BS_GRIFF_Y), bs_pose(5, 90, BS_GRIFF_Y), bs_pose(80, 90, BS_GRIFF_Y)
mv('ex-single-leg-leg-extension', {'A': sl_a, 'B': sl_b, 'C': sl_c},
   ('Sitz des Beinstreckers 50 cm, Rücken an der 10° zurückgeneigten Lehne, beide Knie 90° in Flucht der Drehachse, '
    'Rolle 33 cm unter der Achse vor dem rechten Schienbein, das linke Bein hängt dahinter; Hände an den Griffen.',
    {'A': 'Beide Knie 90°, Unterschenkel senkrecht.',
     'B': 'Rechtes Knie auf 5° gestreckt, rechter Unterschenkel fast waagerecht; linkes Bein hängt unverändert; gehalten.',
     'C': 'Rechtes Knie auf 80° abgesenkt, Gewicht nicht abgesetzt.'},
    'Linkes Bein komplett, Becken ohne seitliches Kippen oder Drehen, Rumpf an der Lehne, Arme.',
    'Gesäß und beide Oberschenkel auf dem Sitz.'),
   seq=BS_SEQ, cam={'cam': [-2.95, -2.0, 0.56], 'target': [0.0, -0.30, 0.72], 'lens': 46}, ground='none',
   props=bs_props(sl_a, 0.33, beine='R'),
   soll={'A': {'knieL': (90, 4), 'knieR': (90, 4), 'huefteR': (80, 5), 'rumpf': (-10, 2), 'ellbogenL': (20, 5),
               'ellbogenR': (20, 5), 'becken_quer': (0, 2)},
         'B': {'knieL': (90, 4), 'knieR': (5, 2), 'becken_quer': (0, 2)},
         'C': {'knieL': (90, 4), 'knieR': (80, 2)}})


# ---------- ex-reverse-nordic-curl (#1880): Kniestand auf der Matte, Körper als Brett um die Knie nach hinten ----------
# Knie stehen fest (Gelenk 6 cm über dem Boden, Schienbeine und Fußrücken liegen auf), Hüfte bleibt gestreckt: Knie,
# Hüfte, Schulter und Ohr auf einer Geraden, die sich von senkrecht bis 60° nach hinten neigt. Die Knie beugen sich
# dabei von 90° auf 150° (Ferse–Gesäß rücken zusammen).
RN_KNEE_Z = 0.06
from ablauf_lib import hand_body   # noqa: E402


def arms_crossed(p):
    """Arme vor der Brust verschränkt, rechter Unterarm oben, Hände auf der jeweils anderen Schulter."""
    p = hand_body(p, 'L', (0.07, -0.07, -0.15), (1.0, -0.4, 0.5), hand=(0.0, 0.3, -1.0))
    return hand_body(p, 'R', (0.11, -0.02, -0.15), (1.0, -0.3, 0.5), hand=(0.0, 0.3, -1.0))


def kneel_lean(theta, lean=None, foot=(0.0, 1.0, -0.12), arms=None):
    """Kniestand, Linie Knie–Hüfte θ Grad nach hinten; der Rumpf so geneigt, dass die Hüfte gestreckt bleibt."""
    if lean is None:
        import messung

        def hip_flex(l):
            return messung.winkel(kneel_lean(theta, l, foot, lambda q: q), ROOT0)[0]['huefteR']
        lo, hi = theta - 12, theta + 12     # kleinster Winkel Oberschenkel–Rumpf (Messwert ohne Vorzeichen)
        for _ in range(40):
            m1, m2 = lo + (hi - lo) / 3, hi - (hi - lo) / 3
            lo, hi = (m1, hi) if hip_flex(m1) > hip_flex(m2) else (lo, m2)
        lean = (lo + hi) / 2
    r = math.radians(theta)
    L = 0.449
    hip = (0.0, L * math.sin(r), RN_KNEE_Z + L * math.cos(r))
    p = body(hip, -lean)
    for side, out in (('L', 1), ('R', -1)):
        h = joint(p, 'thigh' + side)
        knee = [out * BS_KNEE_X, 0.0, RN_KNEE_Z]
        p['thigh' + side] = dir_to('thigh' + side, [knee[i] - h[i] for i in range(3)])
        p['shin' + side] = dir_to('shin' + side, [0.0, 1.0, -0.02])
        p['foot' + side] = dir_to('foot' + side, list(foot))
    return (arms or arms_crossed)(p)


rn_a, rn_b = kneel_lean(0), kneel_lean(60)
mv('ex-reverse-nordic-curl', {'A': rn_a, 'B': rn_b, 'V': kneel_lean(30)},
   ('Kniestand auf der Matte, Knie hüftbreit, Schienbeine und Fußrücken flach auf, Oberschenkel und Rumpf senkrecht in '
    'einer Linie, Arme vor der Brust verschränkt.',
    {'A': 'Kniestand aufrecht, Knie 90°.',
     'B': 'Körper als gerade Linie 60° nach hinten geneigt (Knie 150° gebeugt), Hüfte gestreckt; kurz gehalten.'},
    'Hüfte gestreckt, Wirbelsäule und Kopf in Linie, Arme verschränkt, Unterschenkel und Füße auf der Matte.',
    'Knie, Schienbeine und Fußrücken auf der Matte.'),
   seq=[['A', 'B', s(3.0), ['V']], ['B', 'B', s(0.3)], ['B', 'A', s(1.7), ['V']]],
   cam={'cam': [-3.3, 0.15, 0.60], 'target': [0.0, 0.15, 0.55], 'lens': 46}, ground='floor',
   props=[G.matte((0.0, 0.20), laengs='y')],
   soll={'A': {'knieL': (90, 3), 'knieR': (90, 3), 'huefteR': (0, 4), 'huefteL': (0, 4), 'rumpf': (0, 3),
               'ellbogenL': (120, 15), 'ellbogenR': (120, 15)},
         'B': {'knieL': (150, 3), 'knieR': (150, 3), 'huefteR': (0, 4), 'rumpf': (-60, 3)},
         'Weg': {'hueftR': ('A', 'B', (0, -38.9, -22.5))}})


# ---------- ex-sissy-squat (#1882): Sissy Squat auf den Fußballen, linke Hand am Pfosten ----------
# Fußballen (Ende des Fußknochens) stehen fest, Füße 20 cm auseinander, 10° nach außen. Unterschenkel neigt sich von
# 0° auf 70° nach vorn, Knie beugen sich von 0° auf 110°, Oberschenkel und Rumpf bleiben eine Linie (Hüfte 0°), die
# sich so 40° nach hinten neigt. Die Ferse hebt sich von 6 auf 10 cm: Fuß 26° bzw. 38° unter der Waagerechten.
SQ_OUT = 10.0
SQ_POST = (0.45, None)              # Pfosten 45 cm links der Mitte auf Höhe der Fußspitzen
SQ_BALL_Y = -0.12


def _fwd(out):
    r = math.radians(SQ_OUT)
    return [out * math.sin(r), -math.cos(r), 0.0]


def sissy(tau, k, beta, hand_z):
    L_SHIN, L_TH = 0.402, 0.449
    feet = {}
    for side, out in (('L', 1), ('R', -1)):
        f = _fwd(out)
        b = math.radians(beta)
        fd = [f[0] * math.cos(b), f[1] * math.cos(b), -math.sin(b)]
        ball = [out * 0.10 + f[0] * 0.10, SQ_BALL_Y, 0.03]
        ank = [ball[i] - fd[i] * 0.173 for i in range(3)]
        t = math.radians(tau)
        knee = [ank[i] + L_SHIN * (math.cos(t) * (1 if i == 2 else 0) + math.sin(t) * f[i]) for i in range(3)]
        th = math.radians(k - tau)                         # Oberschenkel nach hinten geneigt
        hip = [knee[i] + L_TH * (math.cos(th) * (1 if i == 2 else 0) - math.sin(th) * f[i]) for i in range(3)]
        feet[side] = (ank, fd, f, hip)
    hc = [(feet['L'][3][i] + feet['R'][3][i]) / 2 for i in range(3)]
    hc[0] = 0.0

    def build(lean):
        p = body(tuple(hc), -lean)
        for side in 'LR':
            ank, fd, f, _ = feet[side]
            p = ankle_to(p, side, ank, f, foot=fd)
        return p
    import messung
    lo, hi = k - tau - 8, k - tau + 12
    for _ in range(40):                                    # Rumpf in Linie mit dem Oberschenkel (Hüfte 0°)
        m1, m2 = lo + (hi - lo) / 3, hi - (hi - lo) / 3
        h1 = messung.winkel(build(m1), ROOT0)[0]['huefteR']
        h2 = messung.winkel(build(m2), ROOT0)[0]['huefteR']
        lo, hi = (m1, hi) if h1 > h2 else (lo, m2)
    p = build((lo + hi) / 2)
    p = hand_to(p, 'L', [SQ_POST[0] - 0.045, SQ_BALL_Y - 0.03, hand_z], (0.6, 0.6, -0.4))
    return hand_body(p, 'R', (0.09, -0.06, -0.07), (1.0, -0.5, -0.3), hand=(0.0, 0.3, -1.0))


def rack_strebe(x, y):
    """Senkrechte Strebe eines Power Racks (rack.md): Stahlprofil 7,5 × 7,5 cm, 230 cm, Lochreihe, Fußplatte."""
    out = [G.quader(x - 0.0375, x + 0.0375, y - 0.0375, y + 0.0375, 0.0, 2.30, G.SCHWARZ),
           G.quader(x - 0.15, x + 0.15, y - 0.15, y + 0.15, 0.0, 0.015, G.SCHWARZ)]
    for i in range(36):
        z = 0.40 + i * 0.05
        out.append(G.quader(x - 0.039, x - 0.035, y - 0.008, y + 0.008, z - 0.012, z + 0.012, '#05060A'))
    return out


from ablauf_lib import ankle_to  # noqa: E402

SQ_HAND_A, SQ_HAND_B = 0.97, 0.675     # Ellbogen 30° bzw. 10° (Beschreibung: 125 und 85 cm)
sq_a = sissy(0, 0, 26, SQ_HAND_A)
sq_b = sissy(70, 110, 38.5, SQ_HAND_B)
sq_v = sissy(35, 55, 32, (SQ_HAND_A + SQ_HAND_B) / 2)
mv('ex-sissy-squat', {'A': sq_a, 'B': sq_b, 'V': sq_v},
   ('Stand auf den Fußballen (Fersen 6 cm hoch), Füße 20 cm auseinander und 10° nach außen, Körper gestreckt und '
    'senkrecht, linke Hand am Pfosten 45 cm links (Ellbogen 30°), rechte Hand auf dem linken Schlüsselbein.',
    {'A': 'Aufrecht auf den Fußballen, Knie gestreckt.',
     'B': 'Knie 110° gebeugt und 38 cm vor, 27 cm hoch; Unterschenkel 70° vorgeneigt; Oberschenkel, Rumpf und Kopf eine '
          'Linie 40° nach hinten; Fersen 10 cm hoch; linke Hand am Pfosten nach unten geglitten; kurz gehalten.'},
    'Fußballen am Boden, Hüfte gestreckt, Kopf in Linie, rechter Arm vor der Brust.', 'Fußballen auf dem Boden.'),
   seq=[['A', 'B', s(2.5), ['V']], ['B', 'B', s(0.3)], ['B', 'A', s(2.2), ['V']]],
   cam={'cam': [-3.6, -0.15, 0.90], 'target': [0.0, -0.15, 0.85], 'lens': 46},
   props=rack_strebe(SQ_POST[0], SQ_BALL_Y - 0.03),
   soll={'A': {'knieL': (0, 3), 'knieR': (0, 3), 'huefteR': (0, 4), 'ellbogenL': (30, 6)},
         'B': {'knieL': (110, 3), 'knieR': (110, 3), 'huefteR': (10, 4), 'beugungR': (40, 4), 'rumpf': (-40, 4), 'ellbogenL': (10, 6)},
         'Weg': {'knieR': ('A', 'B', (None, 38, -22))}})
