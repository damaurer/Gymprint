"""Neubau nach den Bewegungsabläufen (Epic #1861), Muster calf_raise. Je Übung eine Bewegung a-<slug> nach
docs/bewegungsablaeufe/calf_raise/<slug>.md; SOLL hält die Werte der Beschreibung fest, bauen.py misst nach.
"""
import math

import geraete as G
from ablauf_lib import ROOT0, ankle_to, body, dir_to, hand_to, joint, s

M = {}
SPEC = {}
SOLL = {}

THIGH, SHIN = 0.449, 0.402


def mv(slug, poses, spec, seq, cam, props=(), ground='clamp', soll=None):
    mid = 'a-' + slug[3:]
    M[mid] = dict(cam, anchor=ROOT0, ground=ground, hold='none', props=list(props), poses=poses, seq=seq, slug=slug)
    SPEC[mid] = {'start': spec[0], 'pose': spec[1], 'ruhig': spec[2], 'boden': spec[3]}
    SOLL[mid] = soll or {}


def _circle(a, b, ra, rb, up=1):
    """Schnittpunkt zweier Kreise in der Ebene (y, z) um a (Radius ra) und b (Radius rb), der obere (up=1)."""
    dy, dz = b[0] - a[0], b[1] - a[1]
    d = math.hypot(dy, dz)
    x = (ra * ra - rb * rb + d * d) / (2 * d)
    h = math.sqrt(max(0.0, ra * ra - x * x))
    my, mz = a[0] + dy * x / d, a[1] + dz * x / d
    py, pz = -dz / d, dy / d
    if pz * up < 0:
        py, pz = -py, -pz
    return my + h * py, mz + h * pz


# ---------- ex-ankle-dorsiflexion-rocks (#1942): Halbkniestand, rechtes Sprunggelenk 0° → 35° Dorsalflexion ----------
# Linkes Knie auf der Matte (Kniegelenk 6 cm hoch) bleibt, rechte Ferse bleibt; das Becken liegt auf beiden Kreisen
# (Oberschenkel links um das linke Knie, rechts um das rechte Knie).
DR_KNEE_L = (0.0, 0.06)              # y, z
DR_ANK_R = (-0.45, 0.085)


def rocks(d):
    r = math.radians(d)
    kr = (DR_ANK_R[0] - SHIN * math.sin(r), DR_ANK_R[1] + SHIN * math.cos(r))
    hy, hz = _circle(DR_KNEE_L, kr, THIGH, THIGH)
    p = body((0.0, hy, hz), 0)
    h = joint(p, 'thighL')
    p['thighL'] = dir_to('thighL', [0.09 - h[0], DR_KNEE_L[0] - h[1], DR_KNEE_L[1] - h[2]])
    p['shinL'] = dir_to('shinL', [0.0, 1.0, -0.02])
    p['footL'] = dir_to('footL', [0.0, 1.0, -0.12])
    p = ankle_to(p, 'R', [-0.09, DR_ANK_R[0], DR_ANK_R[1]], pole=(0.0, -1.0, 0.3))
    k = [-0.09, kr[0], kr[1]]
    for side, out in (('L', 1), ('R', -1)):
        p = hand_to(p, side, [k[0] + out * 0.05, k[1] + 0.02, k[2] + 0.075], (out * 0.6, 0.3, -0.5),
                    hand=[-out * 0.3, -1.0, -0.3])
    return p


mv('ex-ankle-dorsiflexion-rocks', {'A': rocks(0), 'B': rocks(35)},
   ('Halbkniestand: linkes Knie und linker Fußrücken auf der Matte, rechter Fuß flach 45 cm vor dem linken Knie, '
    'linkes Knie 90°, rechtes 85°, Rumpf aufrecht, Hände auf dem rechten Knie.',
    {'A': 'Rechter Unterschenkel senkrecht, Sprunggelenk 0°.',
     'B': 'Rechtes Sprunggelenk 35° gebeugt, Knie 23 cm weiter vorn und 7 cm tiefer, Becken 23 cm vor; Ferse am '
          'Boden; gehalten.'},
    'Rechte Ferse am Boden, linkes Knie auf der Matte, Rumpf aufrecht.', 'Rechte Fußsohle, linkes Knie und Fußrücken.'),
   seq=[['A', 'B', s(1.2)], ['B', 'B', s(1.5)], ['B', 'A', s(1.3)]],
   cam={'cam': [-2.6, -0.25, 0.40], 'target': [0.0, -0.25, 0.45], 'lens': 40}, ground='floor',
   props=[G.matte((0.0, -0.10), laengs='y')],
   soll={'A': {'knieL': (90, 4), 'knieR': (85, 3), 'rumpf': (0, 3)},
         'B': {'rumpf': (0, 3)},
         'Weg': {'knieR': ('A', 'B', (0, 23.1, -7.3)), 'knoechelR': ('A', 'B', (0, 0, 0))}})


# ---------- Sitzend mit fester Fußballenkante (#1944, #1958, #1964–#1966) ----------
# Ebene (vorn, hoch) mit vorn = −y. Fußknochen (Sprunggelenk–Ballen, 17,3 cm) liegt bei 0° Sprunggelenk 8,5° unter
# der Senkrechten zum Schienbein; Dorsalflexion d hebt die Zehen (+), Plantarflexion = −d.
FOOT = 0.173
FUSS0 = math.degrees(math.atan(0.15))


def _sag(a):
    r = math.radians(a)
    return math.cos(r), math.sin(r)


def leg_chain(hip, ball, d, up=1):
    """Bein von hip (vorn, hoch) zum Fußballen ball bei Sprunggelenk d Grad (Dorsalflexion +). Liefert
    (Knie, Sprunggelenk, Winkel Unterschenkel, Winkel Fuß) in der Ebene; Winkel gegen die Waagerechte nach vorn."""
    def parts(a_s):
        a_f = a_s + 90 - FUSS0 + d
        c, s_ = _sag(a_f)
        ank = (ball[0] - FOOT * c, ball[1] - FOOT * s_)
        c, s_ = _sag(a_s)
        knee = (ank[0] - SHIN * c, ank[1] - SHIN * s_)
        return knee, ank, a_s, a_f

    def err(a_s):
        k = parts(a_s)[0]
        return math.hypot(k[0] - hip[0], k[1] - hip[1]) - THIGH
    lo, hi = -170.0, -10.0                      # Unterschenkel zeigt nach unten
    # Knie vorn oben: Lösung mit dem Knie vor der Linie Hüfte–Sprunggelenk
    best = None
    n = 400
    prev = err(lo)
    for i in range(1, n + 1):
        a = lo + (hi - lo) * i / n
        e = err(a)
        if (e > 0) != (prev > 0):
            a0, a1 = a - (hi - lo) / n, a
            for _ in range(40):
                m = (a0 + a1) / 2
                if (err(m) > 0) == (err(a0) > 0):
                    a0 = m
                else:
                    a1 = m
            cand = parts((a0 + a1) / 2)
            if best is None or cand[0][1] * up > best[0][1] * up:
                best = cand
        prev = e
    return best


def set_leg(p, side, x, chain, hip_x=None):
    knee, ank, a_s, a_f = chain
    h = joint(p, 'thigh' + side)
    p['thigh' + side] = dir_to('thigh' + side, [x - h[0], -knee[0] - h[1], knee[1] - h[2]])
    c, s_ = _sag(a_s)
    p['shin' + side] = dir_to('shin' + side, [0.0, -c, s_])
    c, s_ = _sag(a_f)
    p['foot' + side] = dir_to('foot' + side, [0.0, -c, s_])
    return p


def knee_angle(hip, chain):
    knee, ank = chain[0], chain[1]
    t = (knee[0] - hip[0], knee[1] - hip[1])
    u = (ank[0] - knee[0], ank[1] - knee[1])
    c = (t[0] * u[0] + t[1] * u[1]) / (math.hypot(*t) * math.hypot(*u))
    return math.degrees(math.acos(max(-1.0, min(1.0, c))))


def hip_for_knee(hip_z, ball, d, k):
    """Hüfte (vorn) auf der Höhe hip_z so, dass das Knie bei Sprunggelenk d genau k Grad gebeugt ist."""
    lo, hi = ball[0] - 0.80, ball[0] - 0.05
    for _ in range(50):
        m = (lo + hi) / 2
        ch = leg_chain((m, hip_z), ball, d)
        if ch is None or knee_angle((m, hip_z), ch) > k:
            hi = m
        else:
            lo = m
    return (lo + hi) / 2


def seated(hip, ball, d, x=0.09, lean=0, legs='LR', d_other=None):
    """Sitzend, Hüftgelenke bei hip = (vorn, hoch), Fußballen auf ball = (vorn, hoch), Sprunggelenk d."""
    p = body((0.0, -hip[0], hip[1]), lean, head=0)
    for side, out in (('L', 1), ('R', -1)):
        dd = d if side in legs else d_other
        p = set_leg(p, side, out * x, leg_chain(hip, ball, dd))
    return p


def thigh_point(p, side, back, up):
    """Punkt über dem Oberschenkel: back m vom Kniegelenk zur Hüfte, up m senkrecht darüber (in der Ebene)."""
    k = joint(p, 'shin' + side)
    h = joint(p, 'thigh' + side)
    v = [h[i] - k[i] for i in range(3)]
    ln = math.sqrt(sum(c * c for c in v))
    v = [c / ln for c in v]
    n = [0.0, v[2], -v[1]] if v[1] > 0 else [0.0, -v[2], v[1]]   # senkrecht zur Linie in (y, z), nach oben
    if n[2] < 0:
        n = [-c for c in n]
    return [k[i] + v[i] * back + n[i] * up for i in range(3)]


# ---------- ex-barbell-seated-calf-raise (#1944): Flachbank, Block 7 cm 30 cm vor der Bank, Stange auf den Knien ----------
BS_SEAT = 0.44
BS_HIPZ = BS_SEAT + 0.09
BS_BALL = (0.30, 0.07 + 0.02)               # Bankvorderkante bei vorn 0; Ballen 2 cm über der Blockkante
BS_HIPF = hip_for_knee(BS_HIPZ, BS_BALL, 15, 90)


def bb_seated(d):
    p = seated((BS_HIPF, BS_HIPZ), BS_BALL, d)
    bar = thigh_point(p, 'R', 0.08, 0.085)
    for side, out in (('L', 1), ('R', -1)):
        p = hand_to(p, side, [out * 0.22, bar[1], bar[2]], (out * 0.7, 0.4, -0.4), hand=[0.0, -0.3, -1.0])
    return p


def block(kante, hoch=0.07, tief=0.25, breit=0.50):
    """Block bzw. Stufe: die Fußballen stehen auf der hinteren Kante bei vorn = kante, der Block reicht tief nach vorn,
    die Fersen hängen hinter der Kante frei."""
    return G.quader(-breit / 2, breit / 2, -kante, -kante - tief, 0.0, hoch, '#3A3F4A')


mv('ex-barbell-seated-calf-raise', {'A': bb_seated(15), 'B': bb_seated(-35)},
   ('Sitz vorn auf der Flachbank, Fußballen auf der Kante eines 7 cm hohen Blocks 30 cm vor der Bank, Fersen frei, '
    'Knie 90°; Langhantel (40 kg, mit Polster) quer auf den Oberschenkeln 8 cm vor den Kniescheiben, Hände '
    'schulterbreit im Obergriff, Rumpf aufrecht.',
    {'A': 'Sprunggelenke 15° Dorsalflexion (Fersen unter der Blockkante).',
     'B': 'Sprunggelenke 35° Plantarflexion, Knie und Stange 10 cm höher; 1 s gehalten.'},
    'Gesäß, Rumpf, Hände; Fußballen auf der Kante.', 'Gesäß auf der Bank, Fußballen auf dem Block.'),
   seq=[['A', 'B', s(1.0)], ['B', 'B', s(1.0)], ['B', 'A', s(1.5)]],
   cam={'cam': [-2.2, -2.3, 0.75], 'target': [0.0, -0.15, 0.50], 'lens': 40}, ground='none',     # Scheibe verdeckt rein seitlich
   props=G.flachbank(0.0, 0.145, laengs='x') + [block(BS_BALL[0])] + [{'t': 'barbell'}],
   soll={'A': {'knieR': (90, 3), 'knieL': (90, 3), 'rumpf': (0, 3)},
         'B': {'rumpf': (0, 3)},
         'Weg': {'griffR': ('A', 'B', (0, -2.6, 10))}})


# ---------- Stehend auf den Fußballen (#1945 und folgende) ----------
# Beine gestreckt und senkrecht über dem Sprunggelenk; Fußballen (Ende des Fußknochens) fest. Fußmitten 20 cm.
HIP_X = 0.072


def straight_leg(ball, d, hip_fwd):
    """Gestrecktes Bein vom Fußballen ball = (vorn, hoch) bei Sprunggelenk d, Hüfte bei vorn = hip_fwd (in der Ebene):
    liefert (Sprunggelenk, Winkel Bein, Winkel Fuß, Hüfthöhe der Ebene)."""
    a_s = -90.0
    for _ in range(30):
        a_f = a_s + 90 - FUSS0 + d
        c, s_ = _sag(a_f)
        ank = (ball[0] - FOOT * c, ball[1] - FOOT * s_)
        dy = hip_fwd - ank[0]
        a_s = -90.0 + math.degrees(math.asin(max(-1.0, min(1.0, dy / (THIGH + SHIN)))))
        a_s = -a_s - 180.0                      # Bein zeigt von der Hüfte nach unten
    a_f = a_s + 90 - FUSS0 + d
    c, s_ = _sag(a_f)
    ank = (ball[0] - FOOT * c, ball[1] - FOOT * s_)
    c, s_ = _sag(a_s)
    return ank, a_s, a_f


def stand_calf(d, ball, x=0.10, lean=None, hip_fwd=None):
    """Stand auf den Fußballen, Beine gestreckt; die Hüfte bleibt bei vorn = hip_fwd (Standard: 12 cm hinter den
    Fußballen, zwischen Sprunggelenk und Ballen). lean None: Rumpf in Verlängerung der Beine (Körper eine Gerade)."""
    if hip_fwd is None:
        hip_fwd = ball[0] - 0.12
    ank, a_s, a_f = straight_leg(ball, d, hip_fwd)
    if lean is None:
        lean = math.degrees(math.asin((hip_fwd - ank[0]) / (THIGH + SHIN)))
    leg = THIGH + SHIN
    dx = x - HIP_X
    hz = ank[1] + math.sqrt(leg ** 2 - dx ** 2 - (hip_fwd - ank[0]) ** 2)
    p = body((0.0, -hip_fwd, hz), lean, head=0)
    for side, sgn in (('L', 1), ('R', -1)):
        h = joint(p, 'thigh' + side)
        v = [sgn * x - h[0], -ank[0] - h[1], ank[1] - h[2]]
        p['thigh' + side] = dir_to('thigh' + side, v)
        p['shin' + side] = dir_to('shin' + side, v)
        c, s_ = _sag(a_f)
        p['foot' + side] = dir_to('foot' + side, [0.0, -c, s_])
    return p


def hang_arm(p, side, out):
    sh = joint(p, 'upperarm' + side)
    return hand_to(p, side, [sh[0] + out * 0.05, sh[1] + 0.02, sh[2] - 0.60], (out * 0.2, 1.0, 0.0),
                   hand=[out * 0.05, 0.05, -1.0])


def gelaender(x, y0, y1, z):
    """Geländer: Handlauf längs (y) in Höhe z bei x, zwei Pfosten."""
    return [G.rohr([x, y0, z], [x, y1, z], 0.02, '#2B2F38'),
            G.rohr([x, y0, 0.0], [x, y0, z], 0.02, '#2B2F38'),
            G.rohr([x, y1, 0.0], [x, y1, z], 0.02, '#2B2F38')]


# ---------- ex-bw-calfraise (#1945): Stufe 15 cm, Fersen frei, rechte Hand am Geländer ----------
BW_BALL = (0.0, 0.15 + 0.02)
BW_POST = (-0.45, 0.30)              # Geländerpfosten rechts, knapp hinter der Figur (verdeckt seitlich nichts)


def bw_calf(d):
    p = stand_calf(d, BW_BALL)
    sh = joint(p, 'upperarmR')
    p = hand_to(p, 'R', [BW_POST[0] + 0.03, BW_POST[1] - 0.03, sh[2] - 0.05], (-0.6, 0.3, -0.8),
                hand=[-0.3, 0.9, 0.1])
    return hang_arm(p, 'L', 1)


mv('ex-bw-calfraise', {'A': bw_calf(15), 'B': bw_calf(-35)},
   ('Stand mit den Fußballen auf der Kante einer 15 cm hohen Stufe, Fersen frei, Füße hüftbreit, Beine gestreckt, '
    'Körper senkrecht über den Fußballen; rechte Hand in Schulterhöhe leicht am Geländerpfosten rechts, linker Arm hängt.',
    {'A': 'Sprunggelenke 15° Dorsalflexion, Fersen unter der Stufenkante.',
     'B': 'Sprunggelenke 35° Plantarflexion, Fersen über der Kante, Körper 14 cm höher; kurz gehalten.'},
    'Knie, Hüfte und Rumpf gestreckt, Fußballen auf der Kante.', 'Fußballen auf der Stufe.'),
   seq=[['A', 'B', s(1.0)], ['B', 'B', s(0.5)], ['B', 'A', s(2.0)]],
   cam={'cam': [-3.2, -0.35, 0.30], 'target': [0.0, 0.0, 0.85], 'lens': 40}, ground='none',
   props=[G.quader(-0.30, 0.30, -BW_BALL[0] + 0.04 - 0.30, -BW_BALL[0] + 0.04, 0.0, 0.15, '#3A3F4A')]
   + [G.rohr([BW_POST[0], BW_POST[1], 0.0], [BW_POST[0], BW_POST[1], 1.60], 0.025, '#2B2F38')],
   soll={'A': {'knieR': (0, 3), 'knieL': (0, 3), 'huefteR': (0, 4), 'rumpf': (0, 5)},
         'B': {'knieR': (0, 3), 'huefteR': (0, 4), 'rumpf': (0, 5)},
         'Weg': {'zehenR': ('A', 'B', (0, 0, 0))}})


# ---------- Beinpresse 45° (Gerät #1885): Wadendrücken mit den Fußballen am unteren Plattenrand (#1946, #1961, #1962) ----------
def _bones():
    from lib import fk
    f = fk(body((0.0, 0.0, 0.9), 0), ROOT0)
    return {sd: (math.dist(f['thigh' + sd][0], f['shin' + sd][0]), math.dist(f['shin' + sd][0], f['shin' + sd][1]))
            for sd in 'LR'}


BONE = _bones()                      # Längen Oberschenkel, Unterschenkel des Modells je Seite
LP_HIP = (0.0, 0.50)                 # Hüftgelenke (y, z): im Sitz an der Lehne
LP_R = 41.0                          # Linie Hüfte–Sprunggelenk (Hüfte 90° bei Rumpf 45° an der Lehne); Schiene 45°
LP_X = 0.175                         # Fußmitten 35 cm


def _pl(a):
    r = math.radians(a)
    return math.cos(r), math.sin(r)


def leg_line(d, knee, x, line, hip, lean, head, griff):
    """Sitzend oder angelehnt: Hüftgelenke bei hip = (y, z), Rumpf lean (negativ = zurück), Linie Hüfte–Sprunggelenk
    line Grad über der Waagerechten nach vorn, Knie knee°, Sprunggelenk d; Hände an Griffen griff = (x, y, z) (links
    gespiegelt). Liefert Pose und Ballenpunkt rechts."""
    p = body((0.0, -hip[0], hip[1]), lean, head=head)
    a_f = line - knee / 2 + 90 - FUSS0 + d          # Unterschenkel liegt knee/2 unter der Linie (fast gestreckt)
    c, s_ = _pl(a_f)
    fd = [0.0, -c, s_]
    balls = []
    for side, sgn in (('L', 1), ('R', -1)):
        h = joint(p, 'thigh' + side)
        T_, S_ = BONE[side]
        dist = math.sqrt(T_ * T_ + S_ * S_ + 2 * T_ * S_ * math.cos(math.radians(knee)))
        c, s_ = _pl(line)
        dp = math.sqrt(dist ** 2 - (sgn * x - h[0]) ** 2)
        an = [sgn * x, h[1] - dp * c, h[2] + dp * s_]
        p = ankle_to(p, side, an, pole=(0.0, -math.sin(math.radians(line)), math.cos(math.radians(line))), foot=fd)
        balls.append([an[0], an[1] + FOOT * fd[1], an[2] + FOOT * fd[2]])
    for side, sgn in (('L', 1), ('R', -1)):
        p = hand_to(p, side, [sgn * griff[0], griff[1], griff[2]], (sgn * 0.6, 0.6, -0.3), hand=[0.0, -1.0, 0.0])
    return p, balls[1]


def lp_pose(d, knee=5.0, x=LP_X):
    """Rumpf 45° zurück an der Lehne, Beine 41° nach vorn oben (Hüfte 90°), Knie knee°, Sprunggelenk d; Hände an den
    Seitengriffen. Pose-Wert SLED = Mitte der Fußplatte (Ballen am unteren Rand, Platte senkrecht zur Schiene)."""
    p, b = leg_line(d, knee, x, LP_R, LP_HIP, -45, -35, (0.30, LP_HIP[0] - 0.08, LP_HIP[1] - 0.08))
    u = (0.0, math.sqrt(0.5), math.sqrt(0.5))
    off = 0.02 + 0.025                              # Sohle 2 cm vor dem Ballen, halbe Plattendicke
    c, s_ = _pl(45)
    sled = [0.0, b[1] - c * off + u[1] * 0.29, b[2] + s_ * off + u[2] * 0.29]
    return dict(p, SLEDx=sled[0], SLEDy=sled[1], SLEDz=sled[2])


def sled_u(p):
    """Lage der Plattenmitte quer zur Schiene (45°, nach hinten oben) gegenüber der Linie durch die Hüftgelenke."""
    c = math.sqrt(0.5)
    return (p['SLEDy'] - LP_HIP[0]) * c + (p['SLEDz'] - LP_HIP[1]) * c


def sled_move(pa, pb):
    return round(math.dist([pa['SLEDx'], pa['SLEDy'], pa['SLEDz']], [pb['SLEDx'], pb['SLEDy'], pb['SLEDz']]) * 100, 1)


lp_a, lp_b = lp_pose(15), lp_pose(-35)
LP_MOVE = sled_move(lp_a, lp_b)
mv('ex-calf-press-on-the-leg-press-machine', {'A': lp_a, 'B': lp_b},
   ('In der Beinpresse 45°: Rücken an der Lehne, Hände an den Seitengriffen, Fußballen am unteren Plattenrand, Fersen '
    'frei, Fußmitten 35 cm; Knie 5°, Hüfte 90°; Last 80 kg.',
    {'A': 'Sprunggelenke 15° Dorsalflexion.',
     'B': f'Sprunggelenke 35° Plantarflexion, Plattform {LP_MOVE:.0f} cm weiter weg; 1 s gehalten.'},
    'Knie, Hüfte, Rücken, Hände.', 'Gesäß im Sitz, Rücken an der Lehne.'),
   seq=[['A', 'B', s(1.0)], ['B', 'B', s(1.0)], ['B', 'A', s(2.0)]],
   cam={'cam': [-3.6, -0.75, 0.80], 'target': [0.0, -0.75, 0.80], 'lens': 36}, ground='none',
   props=G.beinpresse(LP_HIP, sled_u(lp_a)),
   soll={'A': {'knieR': (5, 3), 'knieL': (5, 3), 'huefteR': (90, 4), 'rumpf': (-45, 3)},
         'B': {'knieR': (5, 3), 'huefteR': (90, 4)}})


# ---------- ex-calf-press (#1947): sitzende Wadenpresse, Platte senkrecht am Hebel, Gewichtsstapel ----------
# Sitz 45 cm, Lehne 20° zurück; Linie Hüfte–Sprunggelenk 5° abfallend, Knie 10°. Die Platte hängt an einem Hebel,
# dessen Achse 65 cm über der Plattenoberkante der Ausgangslage liegt; sie schwingt auf dem Bogen nach vorn.
CP_HIP = (0.0, 0.45 + 0.09)
CP_X = 0.10
CP_LINE = -5.0
CP_R = 0.65 + 0.30                  # Hebel: Achse bis Plattenmitte


def _cp(d):
    return leg_line(d, 10.0, CP_X, CP_LINE, CP_HIP, -20, None, (0.29, CP_HIP[0] - 0.05, CP_HIP[1] - 0.04))


_b0 = _cp(20)[1]
CP_PIV = (_b0[1] - 0.045, _b0[2] + 0.13 + CP_R)          # Achse über der Plattenmitte der Ausgangslage (y, z)


def cp_pose(d):
    p, b = _cp(d)
    y = b[1] - 0.045                                     # Plattenmitte 4,5 cm vor dem Ballen (Sohle, halbe Dicke)
    z = CP_PIV[1] - math.sqrt(CP_R ** 2 - (y - CP_PIV[0]) ** 2)
    return dict(p, PLATEx=0.0, PLATEy=y, PLATEz=z)


def wadenpresse(hip, piv):
    """Sitz 45 cm mit Lehne 20°, Griffe seitlich; Gestell mit Hebelachse piv = (y, z), Hebel zur Platte (Pose-Punkt
    PLATE), Gewichtsstapel links neben dem Sitz, Seil vom Hebel über eine Rolle zum Stapel."""
    hy, hz = hip
    out = [G.quader(-0.20, 0.20, hy - 0.10, hy + 0.32, 0.38, 0.45, G.POLSTER),
           G.kipp_quader([0.0, hy + 0.36, hz + 0.33], [0.22, 0.04, 0.36], -20, G.POLSTER),
           G.quader(-0.04, 0.04, hy, hy + 0.20, 0.04, 0.38, G.SCHWARZ),
           G.quader(-0.04, 0.04, piv[0] - 0.35, hy + 0.20, 0.0, 0.05, G.SCHWARZ)]
    for x in (-0.29, 0.29):
        out.append(G.rohr([x, hy - 0.13, hz - 0.12], [x, hy + 0.03, hz - 0.12], 0.016, '#2A2E37'))
        out.append(G.rohr([x * 0.75, hy - 0.05, hz - 0.12], [x, hy - 0.05, hz - 0.12], 0.016, '#2A2E37'))
    py, pz = piv
    for x in (-0.30, 0.30):                                       # Portal vor der Platte, Ausleger zurück zur Achse
        out.append(G.rohr([x, py - 0.35, 0.02], [x, py - 0.35, pz], 0.035))
        out.append(G.rohr([x, py - 0.35, pz], [x, py, pz], 0.035))
    out.append(G.rohr([-0.30, py, pz], [0.30, py, pz], 0.03, G.METALL, 0.7))
    out.append(G.rohr([-0.30, py - 0.35, 0.03], [0.30, py - 0.35, 0.03], 0.035))
    for x in (-0.12, 0.12):                                       # Hebel von der Achse zur Platte
        out.append(G.rohr([x, py, pz], {'at': 'p:PLATE', 'off': [x, 0.03, 0.30]}, 0.025))
    out.append({'t': 'box', 'loc': [0.0, 0.0, 0.0], 'scale': [0.30, 0.02, 0.30], 'color': '#3A3F4A', 'pt': 'PLATE'})
    sx, sy = 0.62, hy + 0.10                                      # Stapel links neben dem Sitz
    out.append(G.quader(sx - 0.18, sx + 0.18, sy - 0.12, sy + 0.12, 0.0, 1.70, '#16181E'))
    rolle = [sx - 0.18, py + 0.02, pz + 0.05]
    seil = {'t': 'line', 'from': rolle, 'to': {'at': 'p:PLATE', 'off': [0.0, 0.03, 0.62]}, 'r': 0.005,
            'color': '#0E0F12', 'id': 'seil'}
    out.append(G.rohr([sx - 0.18, sy, 1.70], rolle, 0.02))
    out.append(seil)
    return out, sy, sx


cp_a, cp_b = cp_pose(20), cp_pose(-35)
CP_MOVE = round(math.dist([cp_a['PLATEy'], cp_a['PLATEz']], [cp_b['PLATEy'], cp_b['PLATEz']]) * 100, 1)
_cp_props, _sy, _sx = wadenpresse(CP_HIP, CP_PIV)
_l0 = math.dist([_sx - 0.18, CP_PIV[0] + 0.02, CP_PIV[1] + 0.05], [0.0, cp_a['PLATEy'] + 0.03, cp_a['PLATEz'] + 0.62])
for i in range(12):                                                # Platten 5 kg, oberste 10 heben sich mit (50 kg)
    z0 = 0.06 + i * 0.026
    pl = G.quader(_sx - 0.12, _sx + 0.12, _sy - 0.08, _sy + 0.08, z0, z0 + 0.025, '#24272F')
    if i >= 2:
        pl = dict(pl, follow={'line': 'seil', 'ratio': 1.0, 'l0': _l0})
    _cp_props.append(pl)
mv('ex-calf-press', {'A': cp_a, 'B': cp_b},
   ('Sitzende Wadenpresse: Rücken an der Lehne (20° zurück), Hände an den Griffen, Fußballen auf dem unteren Teil der '
    'senkrechten Platte, Fersen frei, Knie 10°, hüftbreit; Last 50 kg.',
    {'A': 'Sprunggelenke 20° Dorsalflexion, Platte nah.',
     'B': f'Sprunggelenke 35° Plantarflexion, Platte {CP_MOVE:.0f} cm weiter vorn (Bogen um die Hebelachse).'},
    'Knie, Hüfte, Rücken.', 'Gesäß im Sitz, Rücken an der Lehne.'),
   seq=[['A', 'B', s(1.0)], ['B', 'B', s(0.5)], ['B', 'A', s(2.0)]],
   cam={'cam': [-3.4, -0.55, 0.70], 'target': [0.0, -0.55, 0.75], 'lens': 38}, ground='none',
   props=_cp_props,
   soll={'A': {'knieR': (10, 3), 'knieL': (10, 3), 'rumpf': (-20, 3)},
         'B': {'knieR': (10, 3), 'rumpf': (-20, 3)}})
