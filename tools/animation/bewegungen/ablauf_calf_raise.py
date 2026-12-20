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


def leg_line(d, knee, x, line, hip, lean, head, griff, pole=None):
    """Sitzend oder angelehnt: Hüftgelenke bei hip = (y, z), Rumpf lean (negativ = zurück), Linie Hüfte–Sprunggelenk
    line Grad über der Waagerechten nach vorn, Knie knee°, Sprunggelenk d; Hände an Griffen griff = (x, y, z) (links
    gespiegelt). Liefert Pose und Ballenpunkt rechts."""
    p = body((0.0, -hip[0], hip[1]), lean, head=head)
    kn_s = -1 if pole else 1                        # Knie zeigt nach oben (1) bzw. nach vorn (−1)
    a_f = line - kn_s * knee / 2 + 90 - FUSS0 + d  # Unterschenkel liegt knee/2 unter (über) der Linie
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
        pl = pole or (0.0, -math.sin(math.radians(line)), math.cos(math.radians(line)))
        p = ankle_to(p, side, an, pole=pl, foot=fd)
        p['foot' + side] = dir_to('foot' + side, fd)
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


# ---------- ex-calf-raise-on-a-dumbbell (#1948): Fußballen auf dem Griff einer quer liegenden Kurzhantel ----------
# Scheiben Ø 20 cm: Griffmitte 10 cm hoch, Ballen 2 cm darüber. Die Hantel rollt unter dem Fuß 2 cm vor → 2 cm hinter
# ihre Mittellage; die Hüfte bleibt über der Mittellage 12 cm hinter dem Ballen.
DB_Z = 0.10
DB_POST = (-0.45, 0.30)


def hantel_am_boden(pt):
    """Kurzhantel quer (x) am Pose-Punkt pt (Griffmitte): Griff 34 cm, zwei Scheiben Ø 20 cm."""
    def at(x):
        return {'at': 'p:' + pt, 'off': [x, 0.0, 0.0]}
    out = [G.rohr(at(-0.17), at(0.17), 0.015, G.METALL, 0.8)]
    for sx in (-1, 1):
        out.append({'t': 'line', 'from': at(sx * 0.10), 'to': at(sx * 0.145), 'r': DB_Z, 'color': '#24272F'})
    return out


def db_calf(d, roll):
    ball = (roll, DB_Z + 0.02)
    p = stand_calf(d, ball, hip_fwd=-0.12)
    sh = joint(p, 'upperarmR')
    p = hand_to(p, 'R', [DB_POST[0] + 0.03, DB_POST[1] - 0.03, sh[2] - 0.15], (-0.6, 0.3, -0.8), hand=[-0.3, 0.9, 0.1])
    h = joint(p, 'thighL')
    p = hand_to(p, 'L', [h[0] + 0.10, h[1] + 0.02, h[2] + 0.10], (1.0, 0.6, 0.0), hand=[0.2, 0.2, -1.0])
    return dict(p, DBx=0.0, DBy=-roll, DBz=DB_Z)


mv('ex-calf-raise-on-a-dumbbell', {'A': db_calf(15, 0.02), 'B': db_calf(-35, -0.02)},
   ('Fußballen beider Füße auf dem Griff einer quer liegenden Kurzhantel (Scheiben Ø 20 cm), Fersen frei, Knie '
    'gestreckt, Rumpf aufrecht; rechte Hand am Pfosten, linke Hand an der Hüfte.',
    {'A': 'Sprunggelenke 15° Dorsalflexion, Hantel 2 cm vor ihrer Mittellage.',
     'B': 'Sprunggelenke 35° Plantarflexion, Hantel 4 cm nach hinten gerollt, Körper höher; 1 s gehalten.'},
    'Knie, Rumpf, Halt am Pfosten.', 'Fußballen auf dem Hantelgriff, Hantel am Boden.'),
   seq=[['A', 'B', s(1.0)], ['B', 'B', s(1.0)], ['B', 'A', s(1.5)]],
   cam={'cam': [-3.2, -0.35, 0.30], 'target': [0.0, 0.0, 0.80], 'lens': 40}, ground='none',
   props=hantel_am_boden('DB') + [G.rohr([DB_POST[0], DB_POST[1], 0.0], [DB_POST[0], DB_POST[1], 2.0], 0.04, '#2B2F38')],
   soll={'A': {'knieR': (0, 3), 'knieL': (0, 3), 'huefteR': (0, 4), 'rumpf': (0, 5)},
         'B': {'knieR': (0, 3), 'huefteR': (0, 4), 'rumpf': (0, 5)}})


# ---------- ex-calf-raise-using-hack-squat-machine (#1949): Hackenschmidt (Gerät #1902) ----------
# Körper als Gerade 45° nach hinten an der Schiene; Fußballen auf dem unteren (hinteren) Rand der um 20° ansteigenden
# Fußplatte, Fersen hängen frei dahinter. Bei 25° Dorsalflexion zeigt der Fuß 59° nach oben, die Ferse liegt 20 cm
# unter dem Ballen: der Rand muss dafür 26 cm hoch liegen (Platte auf dem Grundrahmen erhöht).
# Der Körper gleitet mit dem Schlitten entlang seiner Linie.
HS_EDGE = 0.26
HS_BALL = (0.0, HS_EDGE + 0.02)
HS_X = 0.10
HS_KNEE = 5.0
HS_LINE = -48.0                     # Linie Hüfte–Sprunggelenk: Oberschenkel dann in Flucht des Rumpfs (45°)


def _hs_hip(d):
    """Hüfte so, dass der Fußballen bei Sprunggelenk d auf dem Rand liegt (Linie Hüfte–Sprunggelenk 45° nach vorn unten)."""
    T_, S_ = BONE['R']
    dist = math.sqrt(T_ * T_ + S_ * S_ + 2 * T_ * S_ * math.cos(math.radians(HS_KNEE)))
    dp = math.sqrt(dist ** 2 - (HS_X - HIP_X) ** 2)
    a_f = HS_LINE + HS_KNEE / 2 + 90 - FUSS0 + d
    c, s_ = _pl(a_f)
    an = (HS_BALL[0] - FOOT * c, HS_BALL[1] - FOOT * s_)
    c, s_ = _pl(HS_LINE)
    return (an[0] - dp * c, an[1] - dp * s_)                     # (vorn, hoch) der Hüfte


def hs_pose(d):
    hip = _hs_hip(d)
    t = (math.sqrt(0.5), math.sqrt(0.5))                         # Rumpf nach hinten oben (y, z)
    sh = (-hip[0] + t[0] * 0.53, hip[1] + t[1] * 0.53)          # Schulter (y, z)
    p, b = leg_line(d, HS_KNEE, HS_X, HS_LINE, hip, -45, -45, (0.30, sh[0] - 0.02, sh[1] + 0.02), pole=(0.0, -0.7, 0.7))
    return dict(p, SLEDx=0.0, SLEDy=-hip[0], SLEDz=hip[1])


def hackenschmidt(hip0):
    """Schienen 45° hinter dem Rücken, Schlitten (Rückenpolster, Schulterpolster, Griffe) am Pose-Punkt SLED
    (Hüftgelenke), Fußplatte 70 × 60 cm 20° ansteigend mit dem hinteren Rand bei HS_BALL."""
    c = math.sqrt(0.5)
    t, n = (c, c), (c, -c)                                       # längs (hinten oben), quer zum Rücken hin nach hinten unten

    def rel(a, b, x=0.0):
        return {'at': 'p:SLED', 'off': [x, t[0] * a + n[0] * b, t[1] * a + n[1] * b]}
    out = [{'t': 'box', 'loc': [0.0, t[0] * 0.35 + n[0] * 0.14, t[1] * 0.35 + n[1] * 0.14], 'scale': [0.175, 0.03, 0.45],
            'rot': -45, 'color': G.POLSTER, 'pt': 'SLED'}]
    for x in (-0.11, 0.11):
        out.append(G.rohr(rel(0.62, 0.06, x), rel(0.62, -0.10, x), 0.06, G.POLSTER))       # Schulterpolster
        out.append(G.rohr(rel(0.62, 0.12, x), rel(0.62, 0.06, x), 0.03))
    for x in (-0.30, 0.30):
        out.append(G.rohr(rel(0.52, -0.06, x), rel(0.52, 0.17, x), 0.016, '#2A2E37'))     # Griffe
        out.append(G.rohr(rel(0.52, 0.17, x), rel(0.52, 0.17, x * 0.55), 0.016, '#2A2E37'))
    for x in (-0.20, 0.20):
        out.append(G.rohr(rel(-0.05, 0.20, x), rel(0.85, 0.20, x), 0.03, G.METALL, 0.6))  # Gleitschuhe
        out.append(G.rohr(rel(0.30, 0.17, x), rel(0.30, 0.24, x), 0.03))
    hy, hz = hip0
    for x in (-0.20, 0.20):                                                                 # Schienen 160 cm
        a = [x, hy + t[0] * -0.35 + n[0] * 0.26, hz + t[1] * -0.35 + n[1] * 0.26]
        b = [x, a[1] + t[0] * 1.60, a[2] + t[1] * 1.60]
        out.append(G.rohr(a, b, 0.03, G.METALL, 0.7))
        out.append(G.rohr(a, [x, a[1], 0.03], 0.035))
        out.append(G.rohr(b, [x, b[1], 0.03], 0.04))
    by = -HS_BALL[0]
    out.append({'t': 'box', 'loc': [0.0, by - 0.30 * math.cos(math.radians(20)), HS_EDGE + 0.30 * math.sin(math.radians(20)) - 0.02],
                'scale': [0.35, 0.30, 0.02], 'rot': -20, 'color': '#3A3F4A'})
    out.append(G.quader(-0.35, 0.35, by - 0.58, by - 0.02, 0.0, HS_EDGE - 0.03, G.SCHWARZ))
    out.append(G.rohr([0.0, by, 0.03], [0.0, a[1], 0.03], 0.04))
    return out


hs_a, hs_b = hs_pose(25), hs_pose(-25)
HS_MOVE = round(math.dist([hs_a['SLEDy'], hs_a['SLEDz']], [hs_b['SLEDy'], hs_b['SLEDz']]) * 100, 1)
mv('ex-calf-raise-using-hack-squat-machine', {'A': hs_a, 'B': hs_b},
   ('In der Hackenschmidt-Maschine: Rücken flach am Schlitten, Schultern unter den Polstern, Hände an den Griffen, '
    'Fußballen auf dem unteren Rand der Fußplatte, Fersen frei; Körper 45° wie die Schiene, Knie 5°; Last 40 kg.',
    {'A': 'Sprunggelenke 25° Dorsalflexion (Dehnung), Schlitten unten.',
     'B': f'Sprunggelenke 25° Plantarflexion, Schlitten {HS_MOVE:.0f} cm weiter oben.'},
    'Knie, Hüfte, Rücken am Polster.', 'Fußballen auf dem Plattenrand.'),
   seq=[['A', 'B', s(1.0)], ['B', 'B', s(0.5)], ['B', 'A', s(2.0)]],
   cam={'cam': [-3.8, 0.20, 0.70], 'target': [0.0, 0.20, 0.90], 'lens': 38}, ground='none',
   props=hackenschmidt((hs_a['SLEDy'], hs_a['SLEDz'])),
   soll={'A': {'knieR': (5, 3), 'knieL': (5, 3), 'huefteR': (0, 5), 'rumpf': (-45, 3)},
         'B': {'knieR': (5, 3), 'huefteR': (0, 5), 'rumpf': (-45, 3)}})


# ---------- Einbeinig auf der Stufe (#1950, #1952): rechter Fußballen auf der Kante, linkes Bein frei ----------
def stand_one(d, ball, knee=5.0, x=0.10, shift=0.05, hip_fwd=None, legs='R', lean=0, head=0):
    """Rechtes Bein auf dem Fußballen (Knie knee°), Becken shift m nach rechts über dem Standbein; Rumpf aufrecht.
    Das linke Bein setzen die Aufrufer."""
    if hip_fwd is None:
        hip_fwd = ball[0] - 0.12
    ank, a_s, a_f = straight_leg(ball, d, hip_fwd)
    T_, S_ = BONE['R']
    dist = math.sqrt(T_ * T_ + S_ * S_ + 2 * T_ * S_ * math.cos(math.radians(knee)))
    hx = -shift - HIP_X
    hz = ank[1] + math.sqrt(dist ** 2 - (-x - hx) ** 2 - (hip_fwd - ank[0]) ** 2)
    p = body((-shift, -hip_fwd, hz), lean, head=head)
    h = joint(p, 'thighR')                               # Hüftgelenk genau auf Abstand zum Sprunggelenk setzen
    ah = [-x, -ank[0], ank[1]]
    need = ah[2] + math.sqrt(dist ** 2 - (ah[0] - h[0]) ** 2 - (ah[1] - h[1]) ** 2)
    p = dict(p, dz=p['dz'] + need - h[2])
    c, s_ = _sag(a_f)
    for side, sgn in (('L', 1), ('R', -1)):
        if side in legs:
            p = ankle_to(p, side, [sgn * x, ah[1], ah[2]], pole=(0.0, -1.0, 0.0), foot=[0.0, -c, s_])
            p['foot' + side] = dir_to('foot' + side, [0.0, -c, s_])   # ankle_to stellt den Fuß nur ungefähr
    return p


def left_knee_back(p, knee=90.0):
    """Linker Oberschenkel senkrecht, Unterschenkel knee° nach hinten gebeugt, Fuß locker gestreckt."""
    p['thighL'] = dir_to('thighL', [0.0, 0.0, -1.0])
    r = math.radians(knee)
    p['shinL'] = dir_to('shinL', [0.0, math.sin(r), -math.cos(r)])
    p['footL'] = dir_to('footL', [0.0, math.sin(r) * 0.4, -1.0])
    return p


def wall_hand(p, post):
    sh = joint(p, 'upperarmR')
    return hand_to(p, 'R', [post[0] + 0.03, post[1] - 0.03, sh[2] - 0.05], (-0.6, 0.3, -0.8), hand=[-0.3, 0.9, 0.1])


def hip_hand(p):
    h = joint(p, 'thighL')
    return hand_to(p, 'L', [h[0] + 0.10, h[1] + 0.02, h[2] + 0.10], (1.0, 0.6, 0.0), hand=[0.2, 0.2, -1.0])


def step_box(edge_fwd, hoch, breit=0.60, tief=0.30):
    """Stufe, deren hintere Kante 4 cm hinter dem Fußballen liegt (vorn = edge_fwd), reicht tief nach vorn."""
    return G.quader(-breit / 2, breit / 2, -edge_fwd + 0.04, -edge_fwd + 0.04 - tief, 0.0, hoch, '#3A3F4A')


# ---------- ex-calf-raises-leg (#1950): einbeinig, Stufe 15 cm, Wand bzw. Pfosten rechts ----------
def cr_leg(d):
    p = stand_one(d, BW_BALL)
    p = left_knee_back(p)
    return hip_hand(wall_hand(p, BW_POST))


mv('ex-calf-raises-leg', {'A': cr_leg(15), 'B': cr_leg(-35)},
   ('Nur der rechte Fußballen auf der Kante einer 15 cm hohen Stufe, Ferse frei, rechtes Knie 5°; linkes Knie 90° '
    'gebeugt, Oberschenkel senkrecht, Fuß hinter dem Körper; Rumpf aufrecht, rechte Hand am Pfosten, linke Hand an '
    'der Hüfte.',
    {'A': 'Rechtes Sprunggelenk 15° Dorsalflexion, Ferse unter der Kante.',
     'B': 'Rechtes Sprunggelenk 35° Plantarflexion, Körper 13 cm höher; 3 s gehalten.'},
    'Rechtes Knie, linkes Bein, Rumpf, Hand am Pfosten.', 'Rechter Fußballen auf der Stufe.'),
   seq=[['A', 'B', s(1.2)], ['B', 'B', s(3.0)], ['B', 'A', s(1.8)]],
   cam={'cam': [-3.2, -0.35, 0.30], 'target': [0.0, 0.0, 0.85], 'lens': 40}, ground='none',
   props=[step_box(BW_BALL[0], 0.15)]
   + [G.rohr([BW_POST[0], BW_POST[1], 0.0], [BW_POST[0], BW_POST[1], 1.60], 0.025, '#2B2F38')],
   soll={'A': {'knieR': (5, 3), 'knieL': (90, 4), 'rumpf': (0, 3)},
         'B': {'knieR': (5, 3), 'knieL': (90, 4), 'rumpf': (0, 3)},
         'Weg': {'zehenR': ('A', 'B', (0, 0, 0))}})


# ---------- ex-calf-raises-on-hackenschmitt-machine (#1951): Mitte → oben → tief → Mitte ----------
hh_a, hh_b, hh_c = hs_pose(0), hs_pose(-35), hs_pose(20)
HH_UP, HH_DN = (round(math.dist([hh_a['SLEDy'], hh_a['SLEDz']], [q['SLEDy'], q['SLEDz']]) * 100, 1) for q in (hh_b, hh_c))
mv('ex-calf-raises-on-hackenschmitt-machine', {'A': hh_a, 'B': hh_b, 'C': hh_c},
   ('In der Hackenschmidt-Maschine: Rücken am Schlitten, Schultern unter den Polstern, Hände an den Griffen, '
    'Fußballen am unteren Plattenrand, Fersen frei, hüftbreit, Knie 5°; Last 40 kg.',
    {'A': 'Sprunggelenke 0°.',
     'B': f'Sprunggelenke 35° Plantarflexion, Schlitten {HH_UP:.0f} cm höher.',
     'C': f'Sprunggelenke 20° Dorsalflexion, Schlitten {HH_DN:.0f} cm unter der Ausgangslage.'},
    'Knie, Rücken am Polster.', 'Fußballen auf dem Plattenrand.'),
   seq=[['A', 'B', s(1.0)], ['B', 'B', s(0.3)], ['B', 'C', s(2.0)], ['C', 'A', s(0.7)]],
   cam={'cam': [-3.8, 0.20, 0.70], 'target': [0.0, 0.20, 0.90], 'lens': 38}, ground='none',
   props=hackenschmidt((hh_a['SLEDy'], hh_a['SLEDz'])),
   soll={'A': {'knieR': (5, 3), 'knieL': (5, 3), 'huefteR': (0, 5), 'rumpf': (-45, 3)},
         'B': {'knieR': (5, 3), 'rumpf': (-45, 3)}, 'C': {'knieR': (5, 3), 'rumpf': (-45, 3)}})


# ---------- ex-calf-raises-one-legged (#1952): linker Fußrist hinter der rechten Wade eingehakt (Knie links 40°) ----------
def hook_left(p, knee=40.0):
    """Linkes Sprunggelenk hinter der rechten Wade (8 cm dahinter, Mitte zwischen den Beinen); die Höhe entlang der
    Wade so, dass das linke Knie knee° gebeugt ist."""
    from lib import fk
    import messung
    f = fk(p, ROOT0)
    k, a = f['shinR'][0], f['shinR'][1]

    def at(t):
        tgt = [a[0] + (k[0] - a[0]) * t + 0.04, a[1] + (k[1] - a[1]) * t + 0.08, a[2] + (k[2] - a[2]) * t]
        q = ankle_to(dict(p), 'L', tgt, pole=(0.0, -1.0, 0.0), foot=[0.0, 0.6, -1.0])
        return q, messung.winkel(q, ROOT0)[0]['knieL']
    lo, hi = 0.0, 0.9
    for _ in range(30):
        m = (lo + hi) / 2
        lo, hi = (lo, m) if at(m)[1] > knee else (m, hi)
    return at((lo + hi) / 2)[0]


def cr_one(d):
    p = stand_one(d, BW_BALL)
    p = hook_left(p)
    return hip_hand(wall_hand(p, BW_POST))


mv('ex-calf-raises-one-legged', {'A': cr_one(15), 'B': cr_one(-35)},
   ('Rechter Fußballen auf der Kante einer 15 cm hohen Stufe, Ferse frei, rechtes Knie 5°; linker Fußrist hinter der '
    'rechten Wade eingehakt (linkes Knie 40°); Rumpf aufrecht, rechte Hand am Pfosten, linke Hand an der Hüfte.',
    {'A': 'Rechtes Sprunggelenk 15° Dorsalflexion, Ferse unter der Kante.',
     'B': 'Rechtes Sprunggelenk 35° Plantarflexion, Körper 13 cm höher, der linke Fuß geht mit.'},
    'Knie, Becken, eingehakter Fuß, Rumpf.', 'Rechter Fußballen auf der Stufe.'),
   seq=[['A', 'B', s(1.0)], ['B', 'B', s(0.3)], ['B', 'A', s(2.2)]],
   cam={'cam': [-3.2, -0.35, 0.30], 'target': [0.0, 0.0, 0.85], 'lens': 40}, ground='none',
   props=[step_box(BW_BALL[0], 0.15)]
   + [G.rohr([BW_POST[0], BW_POST[1], 0.0], [BW_POST[0], BW_POST[1], 1.60], 0.025, '#2B2F38')],
   soll={'A': {'knieR': (5, 3), 'knieL': (40, 4), 'rumpf': (0, 3)},
         'B': {'knieR': (5, 3), 'knieL': (40, 4), 'rumpf': (0, 3)},
         'Weg': {'zehenR': ('A', 'B', (0, 0, 0))}})


# ---------- ex-calf-raises-with-bands (#1953): Tube unter den Fußballen, Griffe neben dem Kopf ----------
# Oberarme 80° abgespreizt, Ellbogen 90°, Unterarme senkrecht: die Griffe stehen 27 cm über den Schultergelenken.
FLOOR_BALL = 0.088 - FOOT * math.sin(math.radians(FUSS0))      # Fußballen über dem Boden bei flachem Fuß


def guard_arms(p):
    for side, out in (('L', 1), ('R', -1)):
        sh = joint(p, 'upperarm' + side)
        a = math.radians(80)
        el = [sh[0] + out * 0.292 * math.sin(a), sh[1], sh[2] - 0.292 * math.cos(a)]
        p = hand_to(p, side, [el[0], el[1], el[2] + 0.245 + 0.11], (out * 0.3, 0.3, -1.0), hand=[0.0, 0.0, 1.0])
    return p


def band_calf(d):
    return guard_arms(stand_calf(d, (0.0, FLOOR_BALL), hip_fwd=-0.15))


bc_a, bc_b = band_calf(0), band_calf(-40)
mv('ex-calf-raises-with-bands', {'A': bc_a, 'B': bc_b},
   ('Stand, Füße flach und hüftbreit, die Mitte einer Tube unter beiden Fußballen; Knie gestreckt, Rumpf aufrecht; '
    'Oberarme 80° abgespreizt, Ellbogen 90°, Unterarme senkrecht, Griffe neben dem Kopf, Band außen am Körper gespannt.',
    {'A': 'Fersen am Boden, Sprunggelenke 0°.',
     'B': 'Sprunggelenke 40° Plantarflexion, Körper und Hände höher, Band gedehnt; 1 s gehalten.'},
    'Armhaltung, Knie, Rumpf.', 'Fußballen am Boden.'),
   seq=[['A', 'B', s(0.8)], ['B', 'B', s(1.0)], ['B', 'A', s(1.2)]],
   cam={'cam': [-2.6, -2.4, 0.9], 'target': [0.0, 0.0, 0.95], 'lens': 40}, ground='none',
   props=[{'t': 'line', 'from': 'footL', 'to': 'footR', 'r': 0.008, 'color': '#2E7D5B'},
          {'t': 'line', 'from': 'footL', 'to': 'handL', 'r': 0.008, 'color': '#2E7D5B'},
          {'t': 'line', 'from': 'footR', 'to': 'handR', 'r': 0.008, 'color': '#2E7D5B'}],
   soll={'A': {'knieR': (0, 3), 'knieL': (0, 3), 'rumpf': (0, 5), 'ellbogenR': (90, 6), 'ellbogenL': (90, 6)},
         'B': {'knieR': (0, 3), 'rumpf': (0, 5), 'ellbogenR': (90, 6)},
         'Weg': {'zehenR': ('A', 'B', (0, 0, 0))}})


# ---------- Wadenmaschine stehend (Gerät #1917): Block 15 cm, Schulterpolster am senkrechten Schlitten ----------
def waden_stehend(p0, last=8):
    """Gestell hinter der Figur mit Führungen, Schlitten mit zwei Schulterpolstern am Pose-Punkt PAD (Mitte über den
    Schultern), Griffe vorn an den Polstern, Stapel 20 × 5 kg (die oberen last Platten heben sich mit)."""
    sh = joint(p0, 'upperarmR')
    gy = sh[1] + 0.32                                   # Führungen hinter dem Rücken

    def rel(x, y, z):
        return {'at': 'p:PAD', 'off': [x, y, z]}
    out = []
    for x in (-0.22, 0.22):
        out.append(G.rohr([x, gy, 0.0], [x, gy, 2.25], 0.035))
        out.append(G.rohr(rel(x * 0.55, -0.15, 0.0), rel(x * 0.55, 0.12, 0.0), 0.06, G.POLSTER))        # Polster
        out.append(G.rohr(rel(x * 0.55, 0.10, 0.04), rel(x, gy - p0['PADy'], 0.04), 0.03))              # Arm zum Schlitten
        out.append(G.rohr(rel(x * 0.55, -0.15, 0.0), rel(x * 0.80, -0.20, -0.12), 0.016, '#2A2E37'))     # Griff
    out.append({'t': 'box', 'loc': [0.0, gy - p0['PADy'], 0.04], 'scale': [0.24, 0.04, 0.12], 'color': G.SCHWARZ,
                'pt': 'PAD'})
    out.append(G.rohr([-0.22, gy, 2.25], [0.22, gy, 2.25], 0.035))
    out.append(G.quader(-0.30, 0.30, gy - 0.05, gy + 0.55, 0.0, 0.05, G.SCHWARZ))
    sy = gy + 0.30
    out.append(G.quader(-0.20, 0.20, sy - 0.12, sy + 0.14, 0.05, 2.20, '#16181E'))
    for i in range(20):
        z0 = 0.08 + i * 0.026
        if i >= 20 - last:
            out.append({'t': 'box', 'loc': [0.0, sy - 0.20 - p0['PADy'], z0 + 0.0125 - p0['PADz']],
                        'scale': [0.12, 0.06, 0.0125], 'color': '#24272F', 'pt': 'PAD'})
        else:
            out.append(G.quader(-0.12, 0.12, sy - 0.26, sy - 0.14, z0, z0 + 0.025, '#24272F'))
    return out


def with_pad(p):
    sh = [(joint(p, 'upperarmR')[i] + joint(p, 'upperarmL')[i]) / 2 for i in range(3)]
    return dict(p, PADx=0.0, PADy=sh[1], PADz=sh[2] + 0.13)


def pad_hands(p):
    sh = joint(p, 'upperarmR')
    for side, out in (('L', 1), ('R', -1)):
        p = hand_to(p, side, [out * 0.17, sh[1] - 0.20, sh[2] + 0.02], (out * 0.6, 0.6, -0.6), hand=[0.0, -0.3, -1.0])
    return p


# ---------- ex-calfrise (#1954): stehende Wadenmaschine ----------
WS_BALL = (0.0, 0.15 + 0.02)


def calfrise(d):
    p = stand_one(d, WS_BALL, knee=5.0, shift=0.0, hip_fwd=-0.12, legs='LR')
    return with_pad(pad_hands(p))


cm_a, cm_b = calfrise(20), calfrise(-35)
mv('ex-calfrise', {'A': cm_a, 'B': cm_b},
   ('Stehende Wadenmaschine: Fußballen auf der Kante des 15 cm hohen Blocks, Fersen frei, hüftbreit; Schultern unter '
    'den Polstern, Hände an den Griffen; Knie 5°, Hüfte gestreckt, Rumpf aufrecht; Last 40 kg.',
    {'A': 'Sprunggelenke 20° Dorsalflexion, Fersen unter der Kante.',
     'B': 'Sprunggelenke 35° Plantarflexion, Körper und Schlitten höher.'},
    'Knie, Hüfte, Rumpf, Hände.', 'Fußballen auf dem Block.'),
   seq=[['A', 'B', s(1.0)], ['B', 'B', s(0.5)], ['B', 'A', s(2.0)]],
   cam={'cam': [-3.2, -0.80, 0.60], 'target': [0.0, 0.0, 0.95], 'lens': 40}, ground='none',
   props=[step_box(WS_BALL[0], 0.15, breit=0.50, tief=0.15)] + waden_stehend(cm_a),
   soll={'A': {'knieR': (5, 3), 'knieL': (5, 3), 'huefteR': (0, 5), 'rumpf': (0, 3)},
         'B': {'knieR': (5, 3), 'huefteR': (0, 5), 'rumpf': (0, 3)},
         'Weg': {'zehenR': ('A', 'B', (0, 0, 0))}})


# ---------- ex-db-calfraise (#1955): Stufe 11 cm, Kurzhanteln hängend im Neutralgriff ----------
# Bei 15° Dorsalflexion liegt die Ferse 11 cm unter dem Fußballen: auf einem 7-cm-Brett stünde sie im Boden.
DC_H = 0.11
DC_BALL = (0.0, DC_H + 0.02)


def db_stand(d):
    p = stand_calf(d, DC_BALL)
    for side, out in (('L', 1), ('R', -1)):
        sh = joint(p, 'upperarm' + side)
        p = hand_to(p, side, [sh[0] + out * 0.07, sh[1] + 0.01, sh[2] - 0.60], (out * 0.2, 1.0, 0.0),
                    hand=[0.0, 0.0, -1.0])
    return p


mv('ex-db-calfraise', {'A': db_stand(15), 'B': db_stand(-35)},
   ('Fußballen auf der Kante einer 11 cm hohen Stufe, Fersen berühren gerade den Boden, hüftbreit; Knie gestreckt, '
    'Rumpf aufrecht; Arme hängen gestreckt, Kurzhanteln (2 × 12,5 kg) im Neutralgriff neben den Oberschenkeln.',
    {'A': 'Sprunggelenke 15° Dorsalflexion, Fersen am Boden.',
     'B': 'Sprunggelenke 35° Plantarflexion, Körper und Hanteln 13 cm höher.'},
    'Arme hängen, Knie, Rumpf.', 'Fußballen auf dem Brett.'),
   seq=[['A', 'B', s(1.0)], ['B', 'B', s(0.5)], ['B', 'A', s(2.0)]],
   cam={'cam': [-3.2, -0.80, 0.40], 'target': [0.0, 0.0, 0.85], 'lens': 40}, ground='none',
   props=[step_box(DC_BALL[0], DC_H, breit=0.60, tief=0.25), {'t': 'dumbbells', 'axis': 'y'}],
   soll={'A': {'knieR': (0, 3), 'knieL': (0, 3), 'huefteR': (0, 4), 'rumpf': (0, 5)},
         'B': {'knieR': (0, 3), 'huefteR': (0, 4), 'rumpf': (0, 5)},
         'Weg': {'zehenR': ('A', 'B', (0, 0, 0))}})


# ---------- ex-donkey-calf-raises (#1956): Donkey-Wadenmaschine, Rumpf waagerecht, Polster auf dem Kreuzbein ----------
DK_GRIFF = (-0.80, 1.00)            # (y, z): 80 cm vor den Fußballen, 100 cm hoch
DK_PIV = (-0.55, 0.30)             # Drehachse des Hebels vorn unten


def donkey(d):
    p = stand_one(d, WS_BALL, knee=5.0, shift=0.0, hip_fwd=-0.12, legs='LR', lean=84, head=84)
    for side, out in (('L', 1), ('R', -1)):
        p = hand_to(p, side, [out * 0.22, DK_GRIFF[0], DK_GRIFF[1]], (out * 0.6, 0.2, -1.0), hand=[0.0, -1.0, -0.3])
    h = [(joint(p, 'thighR')[i] + joint(p, 'thighL')[i]) / 2 for i in range(3)]
    return dict(p, PADx=0.0, PADy=h[1] + 0.04, PADz=h[2] + 0.16)


def donkey_props(p0):
    def rel(x, y, z):
        return {'at': 'p:PAD', 'off': [x, y, z]}
    out = [{'t': 'box', 'loc': [0.0, 0.0, 0.0], 'scale': [0.15, 0.10, 0.04], 'color': G.POLSTER, 'pt': 'PAD'}]
    for x in (-0.18, 0.18):
        out.append(G.rohr([x, DK_PIV[0], DK_PIV[1]], rel(x, 0.0, -0.03), 0.03))                    # Hebelarme
        out.append(G.rohr([x, DK_PIV[0], 0.0], [x, DK_PIV[0], DK_PIV[1]], 0.035))
        out.append(G.rohr([x, DK_GRIFF[0] - 0.05, 0.0], [x, DK_GRIFF[0] - 0.05, DK_GRIFF[1] - 0.05], 0.035))
        out.append(G.rohr([x * 1.2, DK_GRIFF[0], DK_GRIFF[1]], [x * 1.2, DK_GRIFF[0] - 0.08, DK_GRIFF[1] - 0.05],
                          0.016, '#2A2E37'))
    out.append(G.rohr([-0.18, DK_PIV[0], DK_PIV[1]], [0.18, DK_PIV[0], DK_PIV[1]], 0.03, G.METALL, 0.7))
    out.append(G.rohr([-0.27, DK_GRIFF[0], DK_GRIFF[1]], [0.27, DK_GRIFF[0], DK_GRIFF[1]], 0.02, '#2A2E37'))
    out.append(G.quader(-0.30, 0.30, DK_GRIFF[0] - 0.12, 0.10, 0.0, 0.04, G.SCHWARZ))
    hy, hz = [(DK_PIV[0] - p0['PADy']) * 0.75, (DK_PIV[1] - p0['PADz']) * 0.75]                   # Horn am Hebel unten
    for sx in (-1, 1):                                                                              # mit je 20 kg
        out.append(G.rohr(rel(sx * 0.18, hy, hz), rel(sx * 0.40, hy, hz), 0.025, G.METALL, 0.8))
        out.append({'t': 'line', 'from': rel(sx * 0.25, hy, hz), 'to': rel(sx * 0.30, hy, hz), 'r': 0.225,
                    'color': '#24272F'})
    return out


dk_a, dk_b = donkey(20), donkey(-35)
mv('ex-donkey-calf-raises', {'A': dk_a, 'B': dk_b},
   ('Donkey-Wadenmaschine: Fußballen auf der Kante des 15 cm hohen Blocks, Fersen frei, hüftbreit, Knie 5°; Hüfte 90° '
    'gebeugt, Rumpf waagerecht (Schultern 5 cm unter dem Becken), Polster auf dem Kreuzbein, Hände an den Griffen.',
    {'A': 'Sprunggelenke 20° Dorsalflexion, Fersen unter der Kante.',
     'B': 'Sprunggelenke 35° Plantarflexion, Becken und Polster höher, Rumpf bleibt waagerecht; 1 s gehalten.'},
    'Hüftwinkel 90°, Knie, Rücken.', 'Fußballen auf dem Block.'),
   seq=[['A', 'B', s(1.0)], ['B', 'B', s(1.0)], ['B', 'A', s(1.5)]],
   cam={'cam': [-3.4, -0.45, 0.80], 'target': [0.0, -0.40, 0.80], 'lens': 38}, ground='none',
   props=[step_box(WS_BALL[0], 0.15, breit=0.50, tief=0.15)] + donkey_props(dk_a),
   soll={'A': {'knieR': (5, 3), 'knieL': (5, 8), 'huefteR': (90, 4), 'rumpf': (90, 3)},   # links: Becken bei 84° Neigung leicht schief
         'B': {'knieR': (5, 3), 'huefteR': (90, 4), 'rumpf': (90, 3)},
         'Weg': {'zehenR': ('A', 'B', (0, 0, 0))}})


# ---------- ex-double-leg-calf-raise (#1957): ebener Boden, Hände an den Oberschenkeln ----------
def thigh_hands(p):
    for side, out in (('L', 1), ('R', -1)):
        h = joint(p, 'thigh' + side)
        p = hand_to(p, side, [h[0] + out * 0.09, h[1] - 0.02, h[2] - 0.18], (out * 0.3, 1.0, 0.0), hand=[0.0, 0.0, -1.0])
    return p


def floor_calf(d):
    return thigh_hands(stand_calf(d, (0.0, FLOOR_BALL), hip_fwd=-0.15))


fl_a, fl_b = floor_calf(0), floor_calf(-40)
mv('ex-double-leg-calf-raise', {'A': fl_a, 'B': fl_b},
   ('Stand auf ebenem Boden, Füße flach und hüftbreit (Fußmitten 20 cm), Knie gestreckt, Rumpf aufrecht, Arme hängen, '
    'Hände an den Oberschenkeln.',
    {'A': 'Fersen am Boden, Sprunggelenke 0°.',
     'B': 'Sprunggelenke 40° Plantarflexion, Fersen und Körper höher; kurz gehalten.'},
    'Knie gestreckt, Rumpf aufrecht, Arme.', 'Fußballen am Boden.'),
   seq=[['A', 'B', s(0.8)], ['B', 'B', s(0.5)], ['B', 'A', s(1.7)]],
   cam={'cam': [-3.2, -0.80, 0.40], 'target': [0.0, 0.0, 0.85], 'lens': 40}, ground='none',
   soll={'A': {'knieR': (0, 3), 'knieL': (0, 3), 'huefteR': (0, 4), 'rumpf': (0, 5)},
         'B': {'knieR': (0, 3), 'huefteR': (0, 4), 'rumpf': (0, 5)},
         'Weg': {'zehenR': ('A', 'B', (0, 0, 0))}})


# ---------- ex-dumbbell-seated-one-leg-calf-raise (#1958): Flachbank, rechter Fuß auf dem Block, Hantel auf dem Knie ----------
def seated_one(d):
    hip = (BS_HIPF, BS_HIPZ)
    p = body((0.0, -hip[0], hip[1]), 0, head=0)
    p = set_leg(p, 'R', -0.09, leg_chain(hip, BS_BALL, d))
    lb = (BS_HIPF + 0.449 + FOOT * math.cos(math.radians(FUSS0)), FLOOR_BALL)
    p = set_leg(p, 'L', 0.11, leg_chain(hip, lb, 0.0))
    bar = thigh_point(p, 'R', 0.08, 0.085)
    p = hand_to(p, 'R', bar, (-0.7, 0.4, -0.4), hand=[0.0, -0.3, -1.0])
    h = joint(p, 'thighL')
    return hand_to(p, 'L', [h[0] + 0.08, h[1] - 0.25, h[2] + 0.07], (0.7, 0.5, -0.3), hand=[0.0, -1.0, -0.3])


so_a, so_b = seated_one(15), seated_one(-35)
mv('ex-dumbbell-seated-one-leg-calf-raise', {'A': so_a, 'B': so_b},
   ('Sitz vorn auf der Flachbank, rechter Fußballen auf der Kante eines 7 cm hohen Blocks 30 cm vor der Bank, linker '
    'Fuß flach daneben, beide Knie 90°; Kurzhantel (20 kg) quer auf dem rechten Oberschenkel 8 cm hinter dem Knie, '
    'rechte Hand hält sie; Rumpf aufrecht.',
    {'A': 'Rechtes Sprunggelenk 15° Dorsalflexion.',
     'B': 'Rechtes Sprunggelenk 35° Plantarflexion, rechtes Knie und Hantel 10 cm höher; 1 s gehalten.'},
    'Linkes Bein, Rumpf.', 'Gesäß auf der Bank, Füße am Block bzw. Boden.'),
   seq=[['A', 'B', s(1.0)], ['B', 'B', s(1.0)], ['B', 'A', s(1.5)]],
   cam={'cam': [-3.0, -0.60, 0.60], 'target': [0.0, -0.20, 0.55], 'lens': 40}, ground='none',
   props=G.flachbank(0.0, 0.145, laengs='x') + [block(BS_BALL[0])] + [{'t': 'dumbbells', 'hand': 'R'}],
   soll={'A': {'knieR': (90, 3), 'knieL': (90, 6), 'rumpf': (0, 3)},
         'B': {'knieL': (90, 6), 'rumpf': (0, 3)},
         'Weg': {'griffR': ('A', 'B', (0, -2.6, 10))}})


# ---------- Langsitz am Boden (#1959, #1960): Beine gestreckt, Fersen am Boden ----------
LS_HIP = (0.0, 0.10)                # Hüftgelenke (y, z) im Sitz am Boden
LS_ANK_Z = 0.07                     # Sprunggelenk über dem Boden (Ferse liegt auf)


def long_sit(d, lean=0.0):
    p = body((0.0, -LS_HIP[0], LS_HIP[1]), lean, head=lean)
    L = THIGH + SHIN
    a_s = -math.degrees(math.asin((LS_HIP[1] - LS_ANK_Z) / L))
    a_f = a_s + 90 - FUSS0 + d
    c, s_ = _pl(a_s)
    for side, sgn in (('L', 1), ('R', -1)):
        h = joint(p, 'thigh' + side)
        v = [sgn * 0.10 - h[0], -L * c, LS_ANK_Z - h[2]]
        p['thigh' + side] = dir_to('thigh' + side, v)
        p['shin' + side] = dir_to('shin' + side, v)
        cf, sf = _pl(a_f)
        p['foot' + side] = dir_to('foot' + side, [0.0, -cf, sf])
    return p


# ---------- ex-exercise-band-dorsiflexion (#1959): Band vom Pfosten über die Fußrücken, Hände stützen hinten ----------
def dorsi(d):
    p = long_sit(d, lean=-15)
    for side, out in (('L', 1), ('R', -1)):
        h = joint(p, 'thigh' + side)
        p = hand_to(p, side, [out * 0.20, h[1] + 0.28, 0.035], (out * 0.3, 1.0, 0.2), hand=[0.0, -1.0, -0.05])
    return p


_ank_y = -(LS_HIP[0] + THIGH + SHIN)
BD_POST = (_ank_y - 0.70, 0.10)
mv('ex-exercise-band-dorsiflexion', {'A': dorsi(-30), 'B': dorsi(20)},
   ('Langsitz am Boden, Beine gestreckt und hüftbreit, Fersen am Boden; Loop-Band von einem Pfosten (10 cm hoch, 70 cm '
    'vor den Füßen) um beide Fußrücken; Rumpf 15° zurückgelehnt, Hände stützen gestreckt hinter dem Gesäß.',
    {'A': 'Sprunggelenke 30° Plantarflexion (das Band zieht die Fußspitzen nach vorn).',
     'B': 'Sprunggelenke 20° Dorsalflexion, Fußspitzen zum Schienbein gezogen, Band gedehnt.'},
    'Beine gestreckt, Fersen am Boden, Rumpf.', 'Gesäß, Beinrückseiten, Fersen und Hände am Boden.'),
   seq=[['A', 'B', s(1.0)], ['B', 'B', s(0.3)], ['B', 'A', s(1.7)]],
   cam={'cam': [-2.8, -0.55, 0.40], 'target': [0.0, -0.55, 0.25], 'lens': 40}, ground='floor',
   props=[G.rohr([0.0, BD_POST[0], 0.0], [0.0, BD_POST[0], 0.60], 0.03, '#2B2F38'),
          {'t': 'line', 'from': [0.0, BD_POST[0] + 0.03, BD_POST[1]], 'to': 'footL', 'r': 0.008, 'color': '#2E7D5B'},
          {'t': 'line', 'from': [0.0, BD_POST[0] + 0.03, BD_POST[1]], 'to': 'footR', 'r': 0.008, 'color': '#2E7D5B'},
          {'t': 'line', 'from': 'footL', 'to': 'footR', 'r': 0.008, 'color': '#2E7D5B'}],
   soll={'A': {'knieR': (0, 3), 'knieL': (0, 3), 'rumpf': (-15, 3)}, 'B': {'knieR': (0, 3), 'rumpf': (-15, 3)}})


# ---------- ex-exercise-band-plantarflexion (#1960): Band um die Fußballen, Enden in den Händen ----------
def plantar(d):
    p = long_sit(d)
    for side, out in (('L', 1), ('R', -1)):
        sh = joint(p, 'upperarm' + side)
        p = hand_to(p, side, [sh[0] + out * 0.02, sh[1] - 0.31, sh[2] - 0.29], (out * 0.3, 1.0, -0.6),
                    hand=[0.0, -1.0, 0.0])
    return p


mv('ex-exercise-band-plantarflexion', {'A': plantar(10), 'B': plantar(-45)},
   ('Langsitz am Boden, Beine gestreckt und hüftbreit, Rumpf aufrecht; Loop-Band um beide Fußballen, die Hände halten '
    'die Enden auf Bauchhöhe, Ellbogen 90° neben den Rippen, Band gespannt.',
    {'A': 'Sprunggelenke 10° Dorsalflexion.', 'B': 'Sprunggelenke 45° Plantarflexion, Band gedehnt; kurz gehalten.'},
    'Beine, Rumpf, Arme.', 'Gesäß, Beinrückseiten und Fersen am Boden.'),
   seq=[['A', 'B', s(1.0)], ['B', 'B', s(0.3)], ['B', 'A', s(1.7)]],
   cam={'cam': [-2.8, -0.55, 0.40], 'target': [0.0, -0.45, 0.30], 'lens': 40}, ground='floor',
   props=[{'t': 'line', 'from': 'footL', 'to': 'handL', 'r': 0.008, 'color': '#2E7D5B'},
          {'t': 'line', 'from': 'footR', 'to': 'handR', 'r': 0.008, 'color': '#2E7D5B'},
          {'t': 'line', 'from': 'footL', 'to': 'footR', 'r': 0.008, 'color': '#2E7D5B'}],
   soll={'A': {'knieR': (0, 3), 'knieL': (0, 3), 'rumpf': (0, 3), 'ellbogenR': (90, 10)},
         'B': {'knieR': (0, 3), 'rumpf': (0, 3)}})


# ---------- ex-leg-press-calf-raise (#1961) und ex-leg-press-toe-press (#1962): Beinpresse 45°, hüftbreit ----------
def lp_variant(slug, d0, t_hold, text0):
    a, b = lp_pose(d0, x=0.10), lp_pose(-35, x=0.10)
    mv_ = sled_move(a, b)
    mv(slug, {'A': a, 'B': b},
       ('In der Beinpresse 45°: Rücken an der Lehne, Gesäß im Sitz, Hände an den Seitengriffen, Fußballen am unteren '
        'Plattformrand, Fersen frei, hüftbreit; Knie 5°, Hüfte 90°; Last 80 kg.',
        {'A': text0, 'B': f'Sprunggelenke 35° Plantarflexion, Plattform {mv_:.0f} cm entlang der Schiene weiter weg.'},
        'Knie, Hüfte, Rücken.', 'Gesäß im Sitz, Rücken an der Lehne.'),
       seq=[['A', 'B', s(1.0)], ['B', 'B', s(t_hold)], ['B', 'A', s(2.0)]],
       cam={'cam': [-3.6, -0.75, 0.80], 'target': [0.0, -0.75, 0.80], 'lens': 36}, ground='none',
       props=G.beinpresse(LP_HIP, sled_u(a)),
       soll={'A': {'knieR': (5, 3), 'knieL': (5, 3), 'huefteR': (90, 4), 'rumpf': (-45, 3)},
             'B': {'knieR': (5, 3), 'huefteR': (90, 4)}})
    return mv_


LPC_MOVE = lp_variant('ex-leg-press-calf-raise', 20, 0.5, 'Sprunggelenke 20° Dorsalflexion, Fersen unter dem Rand.')
LPT_MOVE = lp_variant('ex-leg-press-toe-press', 15, 0.5, 'Sprunggelenke 15° Dorsalflexion.')


# ---------- ex-rocking-standing-calf-raise (#1963): Langhantel auf dem Trapez, Fersen heben, dann Zehen heben ----------
# Füße 15° nach außen, Fußmitten 35 cm. Fersen heben: Drehung um den Fußballen; Zehen heben: Drehung um das
# Sprunggelenk (es bleibt stehen), der Fußballen hebt sich 6 cm.
RK_OUT = 15.0
RK_X = 0.175


def _foot_dir(a_f, sgn, out=RK_OUT):
    c, s_ = _sag(a_f)
    o = math.radians(out)
    return [sgn * math.sin(o) * c, -math.cos(o) * c, s_]


def rock(d, pivot='ball', knee=5.0, x=RK_X, out=RK_OUT, lift=0.0, hip_back=0.15, bar_back=0.07):
    """Stand mit Stange auf dem Trapez. pivot 'ball': Fußballen fest bei vorn 0, Höhe FLOOR_BALL + lift;
    'ankle': Sprunggelenk fest über der Ferse (Ferse auf dem Boden bzw. einem Block der Höhe lift). Hüfte hip_back
    hinter den Fußballen, Rumpf aufrecht; Pose-Punkt BAR = Stangenmitte zwischen den Händen."""
    a_f = -90 + 90 - FUSS0 + d                          # Unterschenkel praktisch senkrecht
    ank = {}
    for side, sgn in (('L', 1), ('R', -1)):
        if pivot == 'ball':
            fd = _foot_dir(a_f, sgn, out)
            ball = [sgn * x, 0.0, FLOOR_BALL + lift]
            ank[side] = ([ball[i] - FOOT * fd[i] for i in range(3)], fd)
        else:
            fd0 = _foot_dir(-FUSS0, sgn, out)
            a0 = [sgn * x - FOOT * fd0[0], -FOOT * fd0[1], 0.088 + lift]
            ank[side] = (a0, _foot_dir(a_f, sgn, out))
    T_, S_ = BONE['R']
    dist = math.sqrt(T_ * T_ + S_ * S_ + 2 * T_ * S_ * math.cos(math.radians(knee)))
    p = body((0.0, hip_back, 0.9), 0, head=0)
    h = joint(p, 'thighR')
    a = ank['R'][0]
    hz = a[2] + math.sqrt(dist ** 2 - (a[0] - h[0]) ** 2 - (a[1] - h[1]) ** 2)
    p = body((0.0, hip_back, 0.9 + hz - h[2]), 0, head=0)
    for side, sgn in (('L', 1), ('R', -1)):
        a, fd = ank[side]
        p = ankle_to(p, side, a, pole=(sgn * 0.3, -1.0, 0.0), foot=fd)
        p['foot' + side] = dir_to('foot' + side, fd)
    sh = joint(p, 'upperarmR')
    bar = [0.0, sh[1] + bar_back, sh[2] + 0.03]
    for side, o in (('L', 1), ('R', -1)):
        p = hand_to(p, side, [o * 0.25, bar[1], bar[2]], (o * 0.6, 0.6, -1.0), hand=[0.0, -0.2, 1.0])
    return dict(p, BARx=0.0, BARy=bar[1], BARz=bar[2])


mv('ex-rocking-standing-calf-raise', {'A': rock(0), 'B': rock(-40), 'C': rock(20, 'ankle')},
   ('Stand auf ebenem Boden, Füße flach, Fußmitten 35 cm, Fußspitzen 15° außen; Knie 5° gebeugt, Rumpf aufrecht; '
    'Langhantel auf dem oberen Trapez, Hände 50 cm, Blick geradeaus.',
    {'A': 'Füße flach (Ausgangsstellung).',
     'B': 'Sprunggelenke 40° Plantarflexion, Körper und Stange 10 cm höher; 1 s gehalten.',
     'C': 'Sprunggelenke 20° Dorsalflexion, Fußballen 6 cm über dem Boden, Becken über den Fersen; 1 s gehalten.'},
    'Knie, Hüfte, Rumpf, Stange auf dem Trapez.', 'Fußballen (A, B) bzw. Fersen (C) am Boden.'),
   seq=[['A', 'B', s(1.0)], ['B', 'B', s(1.0)], ['B', 'A', s(1.0)], ['A', 'C', s(1.0)], ['C', 'C', s(1.0)],
        ['C', 'A', s(1.0)]],
   cam={'cam': [-3.2, -0.80, 0.40], 'target': [0.0, 0.0, 0.85], 'lens': 40}, ground='none',
   props=[{'t': 'barbell'}],
   soll={'A': {'knieR': (5, 3), 'knieL': (5, 3), 'huefteR': (3, 4), 'rumpf': (0, 3)},
         'B': {'knieR': (5, 3), 'rumpf': (0, 3)},
         'C': {'knieR': (5, 3), 'rumpf': (0, 3)},
         'Weg': {'zehenR': ('A', 'B', (0, 0, 0)), 'griffR': ('A', 'C', (0, 0, 0))}})


# ---------- ex-seated-calf (#1964): sitzende Wadenmaschine, Kniepolster am Hebel, Achse vorn am Block ----------
# Knie 90° und Unterschenkel senkrecht bei 20° Dorsalflexion legen die Hüfthöhe fest (Oberschenkel waagerecht):
# Fußballen 2 cm über der Kante des 10 cm hohen Blocks.
SC_BLOCK = 0.10
SC_D0 = 20.0
_scf = math.radians(-90 + 90 - FUSS0 + SC_D0)
SC_HIPZ = SC_BLOCK + 0.02 - FOOT * math.sin(_scf) + SHIN
SC_SEAT = SC_HIPZ - 0.09
SC_BALL = (0.25 + 0.12 + 0.0, SC_BLOCK + 0.02)                       # Ballen 25 cm vor der Sitzvorderkante (+12 Sitz)
SC_HIPF = SC_BALL[0] - FOOT * math.cos(_scf) - THIGH                 # Kniegelenk senkrecht über dem Sprunggelenk
SC_PIV = (SC_BALL[0] + 0.30, SC_BLOCK + 0.04)                        # Drehachse vorn am Block (vorn, hoch)


def sc_pose(d, hipf=SC_HIPF, lean=10):
    p = seated((hipf, SC_HIPZ), SC_BALL, d, x=0.10, lean=lean)
    pad = [(thigh_point(p, 'R', 0.04, 0.115)[i] + thigh_point(p, 'L', 0.04, 0.115)[i]) / 2 for i in range(3)]
    p = dict(p, PADx=0.0, PADy=pad[1], PADz=pad[2])
    for side, out in (('L', 1), ('R', -1)):
        p = hand_to(p, side, [out * 0.20, pad[1] - 0.01, pad[2] + 0.06], (out * 0.6, 0.3, -0.8), hand=[0.0, -0.4, -1.0])
    return p


def wadenmaschine_sitzend(p0, hipf=SC_HIPF):
    """Sitz, Trittblock, Hebel mit Achse vorn am Block bis zu den Kniepolstern (Pose-Punkt PAD), Scheibenhorn am
    Hebel, Sperrhebel rechts."""
    def rel(x, y, z):
        return {'at': 'p:PAD', 'off': [x, y, z]}
    sy = -hipf + 0.12                                 # Sitzmitte (Hüftgelenk 3 cm vor der Mitte)
    out = [G.quader(-0.175, 0.175, sy - 0.175, sy + 0.175, SC_SEAT - 0.07, SC_SEAT, G.POLSTER),
           G.rohr([0.0, sy, 0.0], [0.0, sy, SC_SEAT - 0.07], 0.04),
           G.quader(-0.25, 0.25, sy - 0.20, sy + 0.30, 0.0, 0.04),
           G.quader(-0.25, 0.25, -SC_BALL[0] - 0.30, sy + 0.30, 0.0, 0.03),         # Rahmen am Boden
           block(SC_BALL[0], SC_BLOCK, tief=0.30, breit=0.50)]
    py = -SC_PIV[0]
    for x in (-0.27, 0.27):
        out.append(G.rohr([x, py, 0.0], [x, py, SC_PIV[1] + 0.04], 0.04))           # Lagerböcke
        out.append(G.rohr([x, py, SC_PIV[1]], rel(x, 0.0, 0.0), 0.035))            # Hebelarme
    out.append(G.rohr([-0.30, py, SC_PIV[1]], [0.30, py, SC_PIV[1]], 0.025))       # Achse
    out.append(G.rohr(rel(-0.27, 0.0, 0.0), rel(0.27, 0.0, 0.0), 0.02))           # Querrohr
    for x in (-0.17, 0.17):
        out.append(G.rohr(rel(x - 0.08, 0.0, 0.0), rel(x + 0.08, 0.0, 0.0), 0.05, G.POLSTER))     # Rollen Ø 10
    out.append(G.rohr(rel(0.27, 0.0, 0.0), rel(0.45, 0.0, 0.0), 0.02))            # Scheibenhorn links außen
    out.append(G.rohr(rel(0.33, 0.0, 0.0), rel(0.37, 0.0, 0.0), 0.16, '#24272F'))  # Scheiben
    out.append(G.rohr(rel(-0.27, -0.10, -0.05), rel(-0.36, -0.12, 0.10), 0.014, '#2A2E37'))   # Sperrhebel rechts
    return out


sc_a, sc_b = sc_pose(SC_D0), sc_pose(-35)
SC_RISE = round((sc_b['PADz'] - sc_a['PADz']) * 100)
mv('ex-seated-calf', {'A': sc_a, 'B': sc_b},
   ('In der sitzenden Wadenmaschine: Gesäß auf dem Sitz, Fußballen auf der Kante des 10 cm hohen Trittblocks 25 cm vor '
    'dem Sitz, Fersen frei, hüftbreit; Knie 90°, Unterschenkel senkrecht; Kniepolster (zwei Rollen) 3 cm hinter den '
    'Kniescheiben auf den Oberschenkeln, Last 30 kg; Rumpf 10° nach vorn geneigt, Hände auf dem Polster.',
    {'A': 'Sprunggelenke 20° Dorsalflexion, Fersen unter der Kante.',
     'B': f'Sprunggelenke 35° Plantarflexion, Knie und Polster {SC_RISE} cm höher, Knie 99°; 0,5 s gehalten.'},
    'Gesäß, Rumpf, Hände.', 'Gesäß auf dem Sitz, Fußballen auf dem Block.'),
   seq=[['A', 'B', s(1.0)], ['B', 'B', s(0.5)], ['B', 'A', s(2.0)]],
   cam={'cam': [-3.0, -0.70, 0.60], 'target': [0.0, -0.30, 0.55], 'lens': 40}, ground='none',
   props=wadenmaschine_sitzend(sc_a),
   soll={'A': {'knieR': (90, 3), 'knieL': (90, 3), 'rumpf': (10, 3)},
         'B': {'rumpf': (10, 3)},
         'Weg': {'griffR': ('A', 'B', (0, -5, SC_RISE))}})


# ---------- ex-seated-dumbbell-calf-raise (#1965): Flachbank, Stufe 7 cm, Kurzhanteln hochkant auf den Knien ----------
def upright_db(name, color='#24272F'):
    """Kurzhantel hochkant am Pose-Punkt name (Mitte des Griffs), Köpfe Ø 15 cm 12 cm über und unter der Mitte."""
    def rel(z):
        return {'at': 'p:' + name, 'off': [0.0, 0.0, z]}
    return [G.rohr(rel(-0.12), rel(0.12), 0.015, '#8A8F99', metal=1.0),
            G.rohr(rel(-0.145), rel(-0.10), 0.075, color), G.rohr(rel(0.10), rel(0.145), 0.075, color)]


def sdb(d):
    p = seated((BS_HIPF, BS_HIPZ), BS_BALL, d, x=0.10, lean=10)
    for side, out in (('L', 1), ('R', -1)):
        c = thigh_point(p, side, 0.05, 0.07 + 0.145)
        p = dict(p, **{'DB' + side + 'x': c[0], 'DB' + side + 'y': c[1], 'DB' + side + 'z': c[2]})
        p = hand_to(p, side, [c[0], c[1], c[2] + 0.13], (out * 0.7, 0.4, -0.5), hand=[0.0, -0.3, -1.0])
    return p


mv('ex-seated-dumbbell-calf-raise', {'A': sdb(15), 'B': sdb(-35)},
   ('Sitz im vorderen Drittel der Flachbank, Fußballen auf der Kante einer 7 cm hohen Stufe 30 cm vor der Bank, Fersen '
    'frei, hüftbreit; Knie 90°, Unterschenkel senkrecht; Kurzhanteln (2 × 20 kg) stehen hochkant auf den Oberschenkeln '
    'direkt hinter den Knien, die Hände halten die oberen Köpfe; Rumpf 10° vorgeneigt.',
    {'A': 'Sprunggelenke 15° Dorsalflexion.',
     'B': 'Sprunggelenke 35° Plantarflexion, Knie und Hanteln 10 cm höher; 0,5 s gehalten.'},
    'Gesäß, Rumpf, Hände an den Hanteln.', 'Gesäß auf der Bank, Fußballen auf der Stufe.'),
   seq=[['A', 'B', s(1.0)], ['B', 'B', s(0.5)], ['B', 'A', s(2.0)]],
   cam={'cam': [-3.0, -0.60, 0.60], 'target': [0.0, -0.20, 0.55], 'lens': 40}, ground='none',
   props=G.flachbank(0.0, 0.145, laengs='x') + [block(BS_BALL[0])] + upright_db('DBL') + upright_db('DBR'),
   soll={'A': {'knieR': (90, 3), 'knieL': (90, 3), 'rumpf': (10, 3)},
         'B': {'rumpf': (10, 3)},
         'Weg': {'griffR': ('A', 'B', (0, -6, 10))}})


# ---------- ex-sitting-calf-raises (#1966): sitzende Wadenmaschine, aus 0° erst tief, dann hoch ----------
SR_HIPF = hip_for_knee(SC_HIPZ, SC_BALL, 0, 90)
sr = {k: sc_pose(d, SR_HIPF, 0) for k, d in (('A', 0), ('B', 20), ('C', -35))}
SR_DOWN = round((sr['A']['PADz'] - sr['B']['PADz']) * 100)
SR_UP = round((sr['C']['PADz'] - sr['B']['PADz']) * 100)
mv('ex-sitting-calf-raises', sr,
   ('In der sitzenden Wadenmaschine: Gesäß auf dem Sitz, Kniepolster 3 cm hinter den Kniescheiben auf den '
    'Oberschenkeln, Fußballen auf der Kante des Trittblocks, Fersen frei, hüftbreit; Knie 90°, Rumpf aufrecht, Hände '
    'auf dem Polster; Last 30 kg.',
    {'A': 'Sprunggelenke 0° (Ausgangslage).',
     'B': f'Sprunggelenke 20° Dorsalflexion, Knie und Polster {SR_DOWN} cm tiefer.',
     'C': f'Sprunggelenke 35° Plantarflexion, Knie und Polster {SR_UP} cm über dem tiefsten Punkt; 0,6 s gehalten.'},
    'Gesäß, Rumpf, Hände.', 'Gesäß auf dem Sitz, Fußballen auf dem Block.'),
   seq=[['A', 'B', s(1.2)], ['B', 'C', s(1.2)], ['C', 'C', s(0.6)], ['C', 'A', s(1.0)]],
   cam={'cam': [-3.0, -0.70, 0.60], 'target': [0.0, -0.30, 0.55], 'lens': 40}, ground='none',
   props=wadenmaschine_sitzend(sr['A'], SR_HIPF),
   soll={'A': {'knieR': (90, 3), 'knieL': (90, 3), 'rumpf': (0, 3)},
         'B': {'rumpf': (0, 3)}, 'C': {'rumpf': (0, 3)}})


# ---------- ex-smith-machine-calf-raise (#1967): Multipresse, Block 11 cm unter der Stange, Fußballen unter der Stange ----------
# Wie #1955: bei 15° Dorsalflexion liegt die Ferse 11 cm unter dem Fußballen, ein 7-cm-Block reicht nicht.
SM_LIFT = DC_H + 0.02 - FLOOR_BALL                  # Fußballen 2 cm über der Blockkante
SM_HB = 0.15 - rock(0, lift=SM_LIFT, x=0.10, out=0)['BARy']          # Stange senkrecht über den Fußballen


def sm_pose(d):
    return rock(d, lift=SM_LIFT, x=0.10, out=0, hip_back=SM_HB)


sm_a, sm_b = sm_pose(15), sm_pose(-35)
SM_RISE = round((sm_b['BARz'] - sm_a['BARz']) * 100)
mv('ex-smith-machine-calf-raise', {'A': sm_a, 'B': sm_b},
   ('In der Multipresse: Fußballen auf der Kante eines 11 cm hohen Blocks genau unter der Stange, Fersen frei, hüftbreit, '
    'Fußspitzen nach vorn; Knie 5°, Rumpf aufrecht; Stange ausgehakt auf dem oberen Trapez, Hände 50 cm im Obergriff.',
    {'A': 'Sprunggelenke 15° Dorsalflexion, Fersen unter der Blockkante.',
     'B': f'Sprunggelenke 35° Plantarflexion, Stange {SM_RISE} cm höher (senkrecht in den Führungen); 0,5 s gehalten.'},
    'Knie, Hüfte, Rumpf, Stange auf dem Trapez.', 'Fußballen auf dem Block.'),
   seq=[['A', 'B', s(1.0)], ['B', 'B', s(0.5)], ['B', 'A', s(2.0)]],
   cam={'cam': [-3.6, -0.40, 0.50], 'target': [0.0, 0.0, 0.85], 'lens': 36}, ground='none',
   props=G.multipresse(0.0) + [step_box(0.0, DC_H, breit=0.60, tief=0.30)],
   soll={'A': {'knieR': (5, 3), 'knieL': (5, 3), 'rumpf': (0, 3)},
         'B': {'knieR': (5, 3), 'rumpf': (0, 3)},
         'Weg': {'zehenR': ('A', 'B', (0, 0, 0)), 'griffR': ('A', 'B', (0, 0, SM_RISE))}})


# ---------- ex-smith-machine-reverse-calf-raises (#1968): Multipresse, Fersen auf einem 10 cm hohen Block ----------
# Sprunggelenk fest über der Ferse, Vorfuß ragt über die Blockvorderkante (unter der Fußmitte) und dreht nach oben.
SR2_H = 0.10
_ank_back = FOOT * math.cos(math.radians(FUSS0))          # Sprunggelenk hinter dem Fußballen bei flachem Fuß
SR2_HB = _ank_back + 0.02                                 # Hüfte über dem Sprunggelenk


def smr_pose(d):
    return rock(d, pivot='ankle', x=0.175, out=0, lift=SR2_H, hip_back=SR2_HB)


smr_a, smr_b = smr_pose(-30), smr_pose(20)
SR2_BAR = smr_a['BARy']
mv('ex-smith-machine-reverse-calf-raises', {'A': smr_a, 'B': smr_b},
   ('In der Multipresse: Fersen auf einem 10 cm hohen Block, die Blockvorderkante liegt unter der Fußmitte, der Vorfuß '
    'ragt über; Fußmitten 35 cm, Fußspitzen nach vorn; Knie 5°, Rumpf aufrecht; Stange auf dem oberen Trapez, '
    'Hände 50 cm.',
    {'A': 'Sprunggelenke 30° Plantarflexion, Fußspitzen hängen unter die Blockoberkante.',
     'B': 'Sprunggelenke 20° Dorsalflexion, Fußspitzen über der Blockoberkante; 1 s gehalten.'},
    'Knie, Hüfte, Rumpf, Stange.', 'Fersen auf dem Block.'),
   seq=[['A', 'B', s(1.0)], ['B', 'B', s(1.0)], ['B', 'A', s(1.5)]],
   cam={'cam': [-3.6, SR2_BAR - 0.40, 0.30], 'target': [0.0, SR2_BAR, 0.85], 'lens': 36}, ground='none',
   props=G.multipresse(SR2_BAR) + [G.quader(-0.30, 0.30, _ank_back - 0.07, _ank_back + 0.25, 0.0, SR2_H, '#3A3F4A')],
   soll={'A': {'knieR': (5, 3), 'knieL': (5, 3), 'rumpf': (0, 3)},
         'B': {'knieR': (5, 3), 'rumpf': (0, 3)},
         'Weg': {'knoechelR': ('A', 'B', (0, 0, 0)), 'griffR': ('A', 'B', (0, 0, 0))}})


# ---------- ex-standing-barbell-calf-raise (#1969): Langhantel auf dem Trapez, Fersen heben ----------
mv('ex-standing-barbell-calf-raise', {'A': rock(0, bar_back=0.05), 'B': rock(-40, bar_back=0.05)},
   ('Stand auf ebenem Boden, Füße flach, Fußmitten 35 cm, Fußspitzen 15° außen; Knie 5° gebeugt, Rumpf aufrecht; '
    'Langhantel auf dem oberen Trapez, Hände 50 cm, Ellbogen nach unten hinten, Blick geradeaus.',
    {'A': 'Füße flach.', 'B': 'Sprunggelenke 40° Plantarflexion, Körper und Stange 10 cm höher; 1 s gehalten.'},
    'Knie, Hüfte, Rumpf, Stange auf dem Trapez.', 'Fußballen am Boden.'),
   seq=[['A', 'B', s(1.0)], ['B', 'B', s(1.0)], ['B', 'A', s(1.5)]],
   cam={'cam': [-3.2, -0.80, 0.50], 'target': [0.0, 0.0, 0.85], 'lens': 40}, ground='none',
   props=[{'t': 'barbell'}],
   soll={'A': {'knieR': (5, 3), 'knieL': (5, 3), 'huefteR': (3, 4), 'rumpf': (0, 3)},
         'B': {'knieR': (5, 3), 'rumpf': (0, 3)},
         'Weg': {'zehenR': ('A', 'B', (0, 0, 0)), 'griffR': ('A', 'B', (0, 0, 10))}})


# ---------- ex-standing-calf-raise-machine (#1970): stehende Wadenmaschine, aus 0° hoch, dann tief, zurück zur Mitte ----------
scm = {k: calfrise(d) for k, d in (('A', 0), ('B', -35), ('C', 20))}
SCM_UP = round((scm['B']['PADz'] - scm['A']['PADz']) * 100)
SCM_DOWN = round((scm['A']['PADz'] - scm['C']['PADz']) * 100)
mv('ex-standing-calf-raise-machine', scm,
   ('Stehende Wadenmaschine: Fußballen auf der Kante des 15 cm hohen Blocks, Fersen frei, hüftbreit, Fußspitzen nach '
    'vorn; Schultern unter den Polstern, Hände an den Griffen; Knie 5°, Rumpf aufrecht; Last 40 kg.',
    {'A': 'Sprunggelenke 0°, Fersen auf Kantenhöhe.',
     'B': f'Sprunggelenke 35° Plantarflexion, Körper und Polster {SCM_UP} cm höher; 0,3 s gehalten.',
     'C': f'Sprunggelenke 20° Dorsalflexion, Körper und Polster {SCM_DOWN} cm unter der Ausgangslage.'},
    'Knie, Hüfte, Rumpf, Hände.', 'Fußballen auf dem Block.'),
   seq=[['A', 'B', s(1.0)], ['B', 'B', s(0.3)], ['B', 'C', s(2.0)], ['C', 'A', s(0.7)]],
   cam={'cam': [-3.2, -0.80, 0.50], 'target': [0.0, 0.0, 0.95], 'lens': 40}, ground='none',
   props=[step_box(WS_BALL[0], 0.15, breit=0.50, tief=0.15)] + waden_stehend(scm['A']),
   soll={'A': {'knieR': (5, 3), 'knieL': (5, 3), 'huefteR': (0, 5), 'rumpf': (0, 3)},
         'B': {'knieR': (5, 3), 'huefteR': (0, 5), 'rumpf': (0, 3)},
         'C': {'knieR': (5, 3), 'rumpf': (0, 3)},
         'Weg': {'zehenR': ('A', 'B', (0, 0, 0))}})


# ---------- ex-tibialis-raises (#1971): an die Wand gelehnt, Füße kippen um die Fersen nach oben ----------
# Körper vom Sprunggelenk bis zum Kopf eine Gerade, 10° nach hinten an die Wand gelehnt (Sprunggelenke 30 cm vor der
# Wand). Die Füße drehen im Sprunggelenk; damit die Ferse (5 cm hinter, 8,8 cm unter dem Sprunggelenk) am Boden
# bleibt, gleitet der Körper oben 1 cm an der Wand hoch.
TB_WALL = 0.31
TB_LEAN = -10.0
TB_X = 0.075
TB_HIP = (0.0, (THIGH + SHIN) * math.sin(math.radians(-TB_LEAN)),
          0.088 + (THIGH + SHIN) * math.cos(math.radians(TB_LEAN)))      # (x, hinten, hoch) über dem Sprunggelenk 0


def tib(theta):
    t = math.radians(theta)
    az = 0.05 * math.sin(t) + 0.088 * math.cos(t)
    p = body((TB_HIP[0], TB_HIP[1], TB_HIP[2] + az - 0.088), TB_LEAN, head=TB_LEAN)
    c, s_ = _sag(-FUSS0 + theta)
    for side, sgn in (('L', 1), ('R', -1)):
        a = [sgn * TB_X, 0.0, az]
        p = ankle_to(p, side, a, pole=(0.0, -1.0, 0.0), foot=[0.0, -c, s_])
        p['foot' + side] = dir_to('foot' + side, [0.0, -c, s_])
    for side, out in (('L', 1), ('R', -1)):
        p = hang_arm(p, side, out)
    return p


mv('ex-tibialis-raises', {'A': tib(0), 'B': tib(25)},
   ('Gesäß und Schulterblätter an der Wand, Fersen 30 cm vor der Wand, Füße flach, hüftbreit (Fersen 15 cm), '
    'Fußspitzen nach vorn; Beine gestreckt, der Körper ist eine Gerade, 10° nach hinten an die Wand gelehnt; Arme '
    'hängen seitlich.',
    {'A': 'Sprunggelenke 10° Plantarflexion, Füße flach.',
     'B': 'Sprunggelenke 15° Dorsalflexion (25° um die Fersen), Fußballen 9 cm über dem Boden; kurz gehalten.'},
    'Körper an der Wand, Beine gestreckt, Fersen.', 'Fersen am Boden, Gesäß und Schulterblätter an der Wand.'),
   seq=[['A', 'B', s(0.8)], ['B', 'B', s(0.2)], ['B', 'A', s(1.5)]],
   cam={'cam': [-2.2, 0.0, 0.30], 'target': [0.0, 0.02, 0.40], 'lens': 40}, ground='none',
   props=[G.quader(-1.0, 1.0, TB_WALL, TB_WALL + 0.10, 0.0, 2.20, '#2B2F38')],
   soll={'A': {'knieR': (0, 3), 'knieL': (0, 3), 'rumpf': (-10, 3)},
         'B': {'knieR': (0, 3), 'rumpf': (-10, 3)},
         'Weg': {'knoechelR': ('A', 'B', (0, 0, 1))}})
