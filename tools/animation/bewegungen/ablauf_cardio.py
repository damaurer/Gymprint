"""Neubau nach den Bewegungsabläufen (Epic #1861), Muster cardio. Je Übung eine Bewegung a-<slug> nach
docs/bewegungsablaeufe/cardio/<slug>.md; SOLL hält die Werte der Beschreibung fest, bauen.py misst nach.
"""
import math

from ablauf_carry import db_in_hand
from ablauf_lunge import (FOOT_STAND, LG_ANK, LG_BALL, LG_STAND, LG_X, _foot_back, hanging_dumbbells, lg_pose,
                          turned)

from ablauf_lib import ROOT0, ankle_to, body, dir_to, joint, s

M = {}
SPEC = {}
SOLL = {}


def mv(slug, poses, spec, seq, cam, props=(), ground='none', soll=None):
    mid = 'a-' + slug[3:]
    M[mid] = dict(cam, anchor=ROOT0, ground=ground, hold='none', props=list(props), poses=poses, seq=seq, slug=slug)
    SPEC[mid] = {'start': spec[0], 'pose': spec[1], 'ruhig': spec[2], 'boden': spec[3]}
    SOLL[mid] = soll or {}


def newton(pose, target, guess, steps=40, free=None):
    """Parameter von pose(*h) so, dass die Winkel target = {Name: Grad} erreicht sind (gedämpftes Newton-Verfahren
    mit Rückschritt); free = Indizes der freien Parameter."""
    import messung
    import numpy as np
    names = list(target)
    free = list(range(len(guess))) if free is None else free

    def err(h):
        w = messung.winkel(pose(*h), ROOT0)[0]
        return np.array([w[n] - target[n] for n in names])

    h = np.array(guess, dtype=float)
    f = err(h)
    for _ in range(steps):
        if np.max(np.abs(f)) < 0.05:
            break
        J = np.zeros((len(names), len(free)))
        for c, k in enumerate(free):
            g = h.copy()
            g[k] += 1e-3
            J[:, c] = (err(g) - f) / 1e-3
        d = np.linalg.lstsq(J, -f, rcond=None)[0]
        d = d * min(1.0, 0.03 / max(1e-9, np.max(np.abs(d))))
        t = 1.0
        while t > 1e-3:
            g = h.copy()
            g[free] += t * d
            fg = err(g)
            if np.linalg.norm(fg) < np.linalg.norm(f):
                h, f = g, fg
                break
            t /= 2
        else:
            break
    return [round(float(v), 5) for v in h]


def shift(p, d):
    return dict(p, dx=p['dx'] + d[0], dy=p['dy'] + d[1], dz=p['dz'] + d[2])


# ---------- #2146 3D-Ausfallschritt-Aufwärmen ----------
# Linker Fuß bleibt am Platz (Sprunggelenk x 9 cm, y 0). Nach vorn: rechtes Sprunggelenk L3_FWD vor; das hintere linke
# Bein steht auf dem Ballen (der Ballen bleibt, wo er im Stand war; Fuß 60° steil), Rumpf L3_LEAN vor. Zur Seite:
# rechtes Sprunggelenk L3_SIDE rechts, beide Füße flach, Rumpf so weit vor, dass die rechte Hüfte 80° gebeugt ist.
# Schräg hinten: wie nach vorn mit L3_BACK Schritt, dann die ganze Figur 135° nach rechts um den linken Ballen gedreht.
L3_FWD = 0.90
L3_SIDE = 0.80
L3_BACK = 1.10                                 # rechtes Sprunggelenk landet 71 cm schräg hinter seinem Start
L3_LEAN = 10.0
L3_BALL0 = -0.173 * math.cos(math.radians(8.5))       # linker Ballen im Stand vor dem Sprunggelenk


def l3_forward(step, hy, hz, lean=L3_LEAN):
    """Ausfallschritt nach vorn im Rahmen des linken Fußes: vorderes rechtes Sprunggelenk step vor dem Start."""
    fa = math.radians(60.0)
    ball = L3_BALL0 + step                            # Ballen relativ zum vorderen Sprunggelenk (lg_pose: vorn y 0)
    back = (ball + 0.173 * math.cos(fa), LG_BALL + 0.173 * math.sin(fa))
    p = lg_pose((hy, hz), 'R', back, hands=False, lean=lean)
    return shift(p, (0.0, -step, 0.0))


def l3_side(hx, hy, hz, lean):
    p = body((hx, hy, hz), lean, head=0)
    p = ankle_to(p, 'R', [-LG_X - L3_SIDE, 0.0, LG_ANK], pole=(-0.3, -1.0, 0.0))
    p['footR'] = dir_to('footR', FOOT_STAND)
    p = ankle_to(p, 'L', [LG_X, 0.0, LG_ANK], pole=(0.0, -1.0, 0.0))
    p['footL'] = dir_to('footL', FOOT_STAND)
    return p


def l3_turned(p, deg):
    """Figur deg° um die Senkrechte durch den linken Ballen drehen."""
    a = joint(p, 'footL')
    q = turned(p, deg)
    b = joint(q, 'footL')
    # Ballen = Sprunggelenk + Fuß; nach der Drehung zurück an seine Stelle (Sprunggelenk wandert auf dem Kreis um ihn)
    fa, fb = _ball(p), _ball(q)
    return shift(q, (fa[0] - fb[0], fa[1] - fb[1], 0.0)) if a and b else q


def _ball(p):
    from lib import fk
    h, t = fk(p, ROOT0)['footL']
    return [h[i] + (t[i] - h[i]) * 0.173 / math.dist(h, t) for i in range(3)]


L3_F = (0.11093, 0.67479)                      # lunge3d(True): knieR 90, knieL 15
L3_S = (-0.6643, 0.04591, 0.66157, 30.0)        # knieR 90, huefteR 80, knieL 2
L3_B = (0.27313, 0.61521)                       # knieR 90, knieL 15


def lunge3d(solve=False):
    F, S_, B = L3_F, L3_S, L3_B
    if solve:
        F = newton(lambda y, z: l3_forward(L3_FWD, y, z), {'knieR': 90, 'knieL': 15}, F)
        S_ = newton(lambda x, y, z, l: l3_side(x, y, z, l), {'knieR': 90, 'huefteR': 80, 'knieL': 2}, S_,
                    free=[0, 1, 2])
        B = newton(lambda y, z: l3_forward(L3_BACK, y, z), {'knieR': 90, 'knieL': 15}, B)
    return F, S_, B


def l3_air(hip, lean, ank, foot=FOOT_STAND):
    """Zwischenpose: rechter Fuß in der Luft bei ank, linker flach am Platz."""
    p = body(hip, lean, head=0)
    p = ankle_to(p, 'R', list(ank), pole=(-0.1, -1.0, 0.0))
    p['footR'] = dir_to('footR', foot)
    p = ankle_to(p, 'L', [LG_X, 0.0, LG_ANK], pole=(0.0, -1.0, 0.0))
    p['footL'] = dir_to('footL', FOOT_STAND)
    return p


def lunge3d_poses():
    F, S_, B = lunge3d()
    st = lg_pose((0.0, LG_STAND), 'R', hands=False)
    fwd = l3_forward(L3_FWD, *F)
    side = l3_side(*S_)
    back = l3_turned(l3_forward(L3_BACK, *B), -135.0)
    a_f = l3_air((0.0, -0.25, 0.86), 5.0, (-LG_X, -0.45, 0.20))
    a_s = l3_air((-0.30, 0.0, 0.86), 10.0, (-LG_X - 0.40, 0.0, 0.20))
    a_b = l3_turned(l3_air((0.0, -0.25, 0.86), 5.0, (-LG_X, -0.55, 0.20)), -67.5)
    return {k: hanging_dumbbells(v, out=0.06) for k, v in
            (('S', st), ('F', fwd), ('AF', a_f), ('D', side), ('AD', a_s), ('B', back), ('AB', a_b))}


mv('ex-3d-lunge-warmup', lunge3d_poses(),
   ('Stand hüftbreit, Kurzhanteln 2 × 4 kg hängen seitlich; der linke Fuß bleibt die ganze Runde am Platz.',
    {'F': 'Nach vorn: rechter Fuß 90 cm vor, rechtes Knie 90°, linkes Knie 15° (Ballen am Boden, Ferse hoch), Rumpf '
          '10° vor; Becken 68 cm.',
     'D': 'Zur Seite: rechter Fuß 80 cm nach rechts, rechtes Knie 90°, rechte Hüfte 80° (Gesäß nach hinten, Rumpf 30° '
          'vor), linkes Bein gestreckt; Becken 67 cm.',
     'B': 'Schräg nach hinten mit Drehung: Körper dreht 135° nach rechts auf dem linken Ballen, der rechte Fuß setzt 71 '
          'cm schräg rechts hinter seinem Start auf (Fußspitze in die neue Richtung); rechtes Knie 90°, linkes 15°; '
          'Becken 62 cm.'},
    'Linker Fuß am Platz, Hanteln hängen.',
    'Linker Fuß am Boden (im Ausfallschritt auf dem Ballen).'),
   [['S', 'F', s(1.0), ['AF']], ['F', 'S', s(1.0), ['AF']], ['S', 'D', s(1.0), ['AD']], ['D', 'S', s(1.0), ['AD']],
    ['S', 'B', s(1.0), ['AB']], ['B', 'S', s(1.0), ['AB']]],
   {'cam': [0.3, -3.6, 2.20], 'target': [-0.25, 0.0, 0.70], 'lens': 30},
   props=[o for sd in 'LR' for o in db_in_hand(sd, 0.27, 0.07, 0.045, 0.0165)],
   soll={'F': {'knieR': (90, 2), 'knieL': (15, 2), 'becken': (None, None, 68)},
         'D': {'knieR': (90, 2), 'huefteR': (80, 2), 'knieL': (2, 3), 'becken': (None, None, 67)},
         'B': {'knieR': (90, 2), 'knieL': (15, 2), 'becken': (None, None, 62)}})


# ---------- #2147 Burpees mit 4 Zählzeiten ----------
# Hocke: Füße flach hüftbreit am Platz, Becken BP_SQ hoch und hinter den Sprunggelenken, Rumpf vorgeneigt, Hände flach
# BP_HAND vor den Sprunggelenken (ablauf_carry.palm). Hoher Stütz wie #2026 (anti_extension.hands_flat + pike), so
# verschoben, dass die Hände dort bleiben.
BP_HAND = 0.34                       # Griffpunkt 30 cm vor den Sprunggelenken
BP_SQ = (0.10, 0.40, 65.0)           # Becken 10 cm hinter den Sprunggelenken, 41 cm hoch, Rumpf 65° vor


def bp_squat(hy, hz, lean, hand=BP_HAND, hx=0.16):
    from ablauf_carry import palm
    p = body((0.0, hy, hz), lean, head=lean * 0.6)
    for sd, sx in (('L', 1), ('R', -1)):
        p = ankle_to(p, sd, [sx * LG_X, 0.0, LG_ANK], pole=(sx * 0.3, -1.0, 0.0))
        p['foot' + sd] = dir_to('foot' + sd, FOOT_STAND)
        p = palm(p, sd, sx * hx, hand)
    return p


def bp_plank():
    import ablauf_anti_extension as A
    import messung
    q = messung.winkel(bp_squat(*BP_SQ), ROOT0)[1]['griffR']
    p = A.hands_flat(A.pike(A.HP_ALPHA, 0, head=90 - A.HP_ALPHA + 12))
    g = messung.winkel(p, ROOT0)[1]['griffR']
    return shift(p, (0.0, (g[1] - q[1]) / 100.0, 0.0))


def bp_air(hy, hz, lean, ay, az):
    """Füße in der Luft (Sprunggelenke ay hinter dem Start, az hoch), Hände am Platz."""
    from ablauf_carry import palm
    p = body((0.0, hy, hz), lean, head=lean * 0.6)
    for sd, sx in (('L', 1), ('R', -1)):
        p = ankle_to(p, sd, [sx * LG_X, ay, az], pole=(sx * 0.2, -1.0, -0.3))
        p['foot' + sd] = dir_to('foot' + sd, [0.0, -0.5, -0.87])
        p = palm(p, sd, sx * 0.16, BP_HAND)
    return p


_BS = lg_pose((0.0, LG_STAND), 'R', hands=False)
_BQ = bp_squat(*BP_SQ)
_BP = bp_plank()
mv('ex-4-count-burpees', {'S': _BS, 'Q': _BQ, 'P': _BP, 'J': bp_air(0.30, 0.55, 75, 0.50, 0.30)},
   ('Stand hüftbreit, Arme hängen.',
    {'S': 'Stand hüftbreit.',
     'Q': 'Eins und Drei: Hocke, Füße flach, Hände flach 30 cm vor den Sprunggelenken, Arme gestreckt; Knie 133°, '
          'Hüfte 141°, Becken 41 cm.',
     'P': 'Zwei: hoher Stütz wie #2026, Hände am selben Platz, Füße 98 cm weiter hinten (Sprunggelenk 10, Hüfte 44, '
          'Schulter 59 cm).'},
    'Hände in Zwei und Drei; kein Liegestütz, kein Sprung am Ende.',
    'Füße am Boden (im Stütz auf den Ballen), Hände flach in Eins bis Drei.'),
   [['S', 'Q', s(0.5)], ['Q', 'P', s(0.5), ['J']], ['P', 'Q', s(0.5), ['J']], ['Q', 'S', s(0.5)]] * 2,
   {'cam': [-3.4, 0.30, 0.90], 'target': [0.0, 0.30, 0.50], 'lens': 32},
   soll={'Q': {'knieR': (133, 2), 'huefteR': (141, 2), 'ellbogenR': (2, 3), 'becken': (None, None, 41),
               'griffR': (None, 30, None)},
         'P': {'huefteR': (0, 4), 'knieR': (0, 3), 'ellbogenR': (0, 4), 'schulterR': (None, None, 59),
               'knoechelR': (None, -98, 10), 'griffR': (None, 30, None)}})


# ---------- #2148/#2149 Air Bike ----------
# Tretlager bei y 0, 30 cm hoch, Kurbel 17 cm; Hüftmitte AB_HIP so, dass das Knie unten 25° und oben 110° gebeugt
# ist (Fuß fest AB_FOOT° Zehen abwärts, Ballen 4,5 cm über der Pedalachse). Armhebel um AB_PIV (Länge AB_LEV), mit
# der Kurbel gekoppelt: rechter Griff ganz vorn, wenn die rechte Kurbel oben steht (phi 0); dann tritt rechts nach
# vorn unten, während die linke Hand nach vorn drückt und die rechte zieht. Lüfterflügel F0–F5 drehen mit.
AB_BB = (0.0, 0.30)
AB_R = 0.17
AB_HIP = (0.31, 1.022)
AB_FOOT = -12.0
AB_PIV = (-0.1326, 0.45)
AB_LEV = 0.75
AB_SWING = 13.49             # Hebelausschlag ± Grad: Griffweg 35 cm, vorn Ellbogen 15° (hinten 106°, mehr erlaubt der
                             # Griff 120 cm hoch nicht); AB_PIV mit ab_swing bestimmt
AB_GX = 0.25                 # Griffe 50 cm auseinander
AB_FAN = (-0.62, 0.55)
AB_SADDLE = (0.33, 0.955)          # Oberseite unter dem tiefsten Punkt des Gesäßes (Netz geprüft)


def _ped(phi, bb=AB_BB):
    a = math.radians(phi)
    return bb[0] - AB_R * math.sin(a), bb[1] + AB_R * math.cos(a)


def _grip(psi):
    a = math.radians(psi)
    return AB_PIV[0] - AB_LEV * math.sin(a), AB_PIV[1] + AB_LEV * math.cos(a)


def ab_legs(phi, lean, swing=None, bb=AB_BB, head=None):
    """Beine auf den Pedalen (Tretlager bb, Hüfte relativ zum Tretlager wie AB_HIP zu AB_BB)."""
    from ablauf_carry import _blen, arm_exact
    fl = _blen('footR')
    p = body((0.0, AB_HIP[0] + bb[0] - AB_BB[0], AB_HIP[1] + bb[1] - AB_BB[1]), lean,
             head=lean * 0.5 if head is None else head)
    th = math.radians(AB_FOOT)
    f = [0.0, -math.cos(th), math.sin(th)]
    for sd, sx, ph in (('R', -1, phi), ('L', 1, phi + 180)):
        y, z = _ped(ph, bb)
        p = ankle_to(p, sd, [sx * 0.10, y - f[1] * fl, z + 0.045 - f[2] * fl], pole=(sx * 0.1, -1.0, 0.3))
        p['foot' + sd] = dir_to('foot' + sd, f)
        p['P%sx' % sd], p['P%sy' % sd], p['P%sz' % sd] = sx * 0.10, y, z
        p['Q%sx' % sd], p['Q%sy' % sd], p['Q%sz' % sd] = sx * 0.16, y, z
        p['K%sx' % sd], p['K%sy' % sd], p['K%sz' % sd] = sx * 0.075, y, z
    if swing is not None:
        for sd, sx, sg in (('R', -1, 1), ('L', 1, -1)):
            gy, gz = _grip(sg * swing * math.cos(math.radians(phi)))
            p = arm_exact(p, sd, [sx * AB_GX, gy, gz], [sx * 0.6, 0.5, -1.0])
            p['G%sx' % sd], p['G%sy' % sd], p['G%sz' % sd] = sx * AB_GX, gy, gz
            for k, dz in (('a', -0.08), ('b', 0.08)):
                p['G%s%sx' % (sd, k)], p['G%s%sy' % (sd, k)], p['G%s%sz' % (sd, k)] = sx * AB_GX, gy, gz + dz
    return p


def ab_pose(phi, lean, fan, swing=AB_SWING):
    p = ab_legs(phi, lean, swing)
    for k in range(6):
        a = math.radians(fan + 60 * k)
        p['F%dx' % k], p['F%dy' % k], p['F%dz' % k] = 0.0, AB_FAN[0] + 0.30 * math.cos(a), AB_FAN[1] + 0.30 * math.sin(a)
    return p


def ab_props():
    import geraete as G
    out = G.air_bike(AB_BB, AB_SADDLE, AB_PIV, AB_FAN)
    dark = '#1B1E24'
    for sd, sx in (('R', -1), ('L', 1)):
        out.append(G.rohr([sx * 0.075, AB_BB[0], AB_BB[1]], 'p:K%s' % sd, 0.014, '#9AA0AB', 0.6))    # Kurbel
        out.append(G.rohr('p:K%s' % sd, 'p:Q%s' % sd, 0.012, '#9AA0AB', 0.6))                         # Pedalachse
        out.append(G.rohr('p:P%s' % sd, 'p:Q%s' % sd, 0.022, dark))                                    # Pedal
        out.append(G.rohr([sx * AB_GX, AB_PIV[0], AB_PIV[1]], 'p:G%s' % sd, 0.02, '#3A3E48'))          # Hebel
        out.append(G.rohr('p:G%sa' % sd, 'p:G%sb' % sd, 0.018, dark))                                  # Griff
    for k in range(6):
        out.append(G.rohr([0.0, AB_FAN[0], AB_FAN[1]], 'p:F%d' % k, 0.012, '#6B707B'))                # Lüfterflügel
    return out


def ab_swing(lean=15.0):
    """Hebelausschlag und Drehpunkt: Ellbogen vorn 15°, hinten 110° (nur zum Bestimmen)."""
    import messung

    def elbow(psi, piv):
        global AB_PIV
        old, AB_PIV = AB_PIV, piv
        try:
            p = ab_legs(0.0, lean, None)
            from ablauf_carry import arm_exact
            gy, gz = _grip(psi)
            p = arm_exact(p, 'R', [-AB_GX, gy, gz], [-0.6, 0.5, -1.0])
            return messung.winkel(p, ROOT0)[0]['ellbogenR']
        finally:
            AB_PIV = old
    return elbow


def ab_ring(prefix, lean):
    return {'%s%d' % (prefix, k): ab_pose(45.0 * k, lean, 37.5 * k) for k in range(8)}


def ab_seq(prefix, steps, laps, last=None):
    """Umdrehungen über die Phasen prefix0–7 (je 45°), steps = Bilder je Schritt (8 Werte); der letzte Schritt
    endet in last0 (Übergang in einen anderen Ring)."""
    seq = []
    for n in range(laps):
        for k in range(8):
            nxt = '%s%d' % (prefix, (k + 1) % 8)
            if n == laps - 1 and k == 7 and last:
                nxt = last + '0'
            seq.append(['%s%d' % (prefix, k), nxt, steps[k]])
    return seq


_AI = dict(ab_ring('A', 15.0), **ab_ring('B', 20.0))
mv('ex-assault-bike-intervals', _AI,
   ('Sitz auf dem Air Bike (Sattel 96 cm), Füße auf den Pedalen, Hände an den Hebelgriffen (120 cm hoch, 50 cm '
    'auseinander); rechte Kurbel oben.',
    {'A0': 'Ruhig, Rumpf 15° vor: rechte Kurbel oben, rechter Griff ganz vorn (Ellbogen 15°), linker hinten (106°).',
     'A4': 'Rechte Kurbel unten, rechtes Knie 25°; Griffe getauscht.',
     'B0': 'Voll, Rumpf 20° vor, sonst wie A0.'},
    'Becken auf dem Sattel; die Hebel laufen immer 35 cm (mit der Kurbel gekoppelt).',
    'Becken auf dem Sattel, Füße auf den Pedalen, Hände an den Griffen.'),
   ab_seq('A', [4, 3] * 4, 2, 'B') + ab_seq('B', [2] * 8, 5, 'A'),
   {'cam': [-3.4, -0.10, 1.10], 'target': [0.0, -0.10, 0.85], 'lens': 32},
   props=ab_props(),
   soll={'A0': {'knieR': (110, 3), 'ellbogenR': (15, 2), 'ellbogenL': (106, 2)},
         'A4': {'knieR': (26, 3), 'ellbogenR': (106, 2), 'ellbogenL': (15, 2)}})


mv('ex-assault-bike', {k: v for k, v in _AI.items() if k[0] == 'A'},
   ('Sitz auf dem Air Bike (Sattel 96 cm), Füße auf den Pedalen, Hände an den Hebelgriffen (120 cm hoch, 50 cm '
    'auseinander), Rumpf 15° vor; rechte Kurbel oben.',
    {'A0': 'Rechte Kurbel oben (Knie 110°), rechter Griff ganz vorn (Ellbogen 15°), linker hinten (106°).',
     'A2': 'Kurbeln waagerecht, rechte vorn; beide Ellbogen 84°.',
     'A4': 'Rechte Kurbel unten (Knie 25°), Griffe getauscht.'},
    'Becken und Rumpf; die Hebel laufen 35 cm, mit der Kurbel gekoppelt.',
    'Becken auf dem Sattel, Füße auf den Pedalen, Hände an den Griffen.'),
   ab_seq('A', [3, 3, 3, 2] * 2, 6),
   {'cam': [-3.4, -0.10, 1.10], 'target': [0.0, -0.10, 0.85], 'lens': 32},
   props=ab_props(),
   soll={'A0': {'knieR': (110, 3), 'ellbogenR': (15, 2), 'ellbogenL': (106, 2)},
         'A2': {'ellbogenR': (84, 3), 'ellbogenL': (84, 3)},
         'A4': {'knieR': (26, 3), 'ellbogenR': (106, 2), 'ellbogenL': (15, 2)}})


# ---------- #2150 Sandsacktraining (Jab-Cross) ----------
# Boxstellung: linkes Sprunggelenk vorn, rechtes BX_BACK dahinter und BX_SIDE rechts, beide Ballen am Boden, rechte
# Ferse 3 cm hoch; Becken und Brust um die Senkrechte durch die Hüftmitte gedreht (rechts negativ). Fäuste über
# hand_to auf Punkte relativ zum Kinn (Pose-Punkt-frei); Jab und Cross treffen den Sack auf 150 cm.
BX_BACK = 0.45
BX_SIDE = 0.25
BX_UPPER = ['spine', 'chest', 'upperchest', 'neck', 'head'] + [b + sd for sd in 'LR'
                                                               for b in ('clav', 'upperarm', 'forearm', 'hand')]
BX_HIT = 1.50


def _fdir(yaw, pitch):
    """Fußrichtung: yaw Grad nach rechts gedreht (von vorn = −y), pitch Grad Zehen abwärts."""
    a, b = math.radians(yaw), math.radians(pitch)
    return [-math.sin(a) * math.cos(b), -math.cos(a) * math.cos(b), -math.sin(b)]


def bx_pose(hz, pelvis, chest, r_yaw=45.0, heel=0.03, lean=8.0):
    from ablauf_lib import turn_about
    from ablauf_lunge import _hip_mid
    from lib import BONES
    p = body((0.0, 0.0, hz), lean, head=-4.0)
    up = [b for b in BONES if not b.startswith(('thigh', 'shin', 'foot'))]
    p = turn_about(p, up, [0.0, 0.0, 1.0], pelvis)
    p = turn_about(p, BX_UPPER, [0.0, 0.0, 1.0], chest)
    c = _hip_mid(p)
    p['dx'] -= c[0]
    p['dy'] -= c[1]
    fl = 0.174
    for sd, sx, bx, by, yaw, h in (('L', 1, BX_SIDE / 2, -BX_BACK / 2, 15.0, 0.0),
                                    ('R', -1, -BX_SIDE / 2, BX_BACK / 2, r_yaw, heel)):
        f = _fdir(yaw, 8.5 + math.degrees(math.asin(h / 0.20)))
        a0 = _fdir(yaw, 8.5)
        ball = [bx + a0[0] * fl, by + a0[1] * fl, LG_ANK + a0[2] * fl]          # Ballen bleibt am Platz
        ank = [ball[i] - f[i] * fl for i in range(3)]
        p = ankle_to(p, sd, ank, pole=(-math.sin(math.radians(yaw)), -math.cos(math.radians(yaw)), 0.0))
        p['foot' + sd] = dir_to('foot' + sd, f)
    return p


def bx_fists(p, left='guard', right='guard', yaw=None):
    """Fäuste: 'guard' (links 15 cm vor dem Kinn, rechts an der rechten Wange) oder ein Weltpunkt (Schlag)."""
    from ablauf_lib import hand_to
    H = joint(p, 'head')
    a = math.radians(yaw)
    fw, rt = [math.sin(a), -math.cos(a), 0.0], [-math.cos(a), -math.sin(a), 0.0]   # vorn, rechts (Brust)
    chin = [H[0] + 0.06 * fw[0], H[1] + 0.06 * fw[1], H[2] - 0.02]
    for sd, t in (('L', left), ('R', right)):
        sx = 1 if sd == 'L' else -1
        if t == 'guard':
            if sd == 'L':
                g = [chin[i] + 0.15 * fw[i] - 0.04 * rt[i] for i in range(2)] + [chin[2] - 0.02]
            else:
                g = [chin[i] + 0.04 * fw[i] + 0.08 * rt[i] for i in range(2)] + [chin[2] + 0.02]
            p = hand_to(p, sd, g, [sx * 0.2 - 0.1 * fw[0], -fw[1] * 0.3 + 0.3, -1.0],
                        hand=[fw[0] * 0.3, fw[1] * 0.3, 1.0])
        else:
            from ablauf_carry import arm_exact
            p = arm_exact(p, sd, t, [sx * 0.3, 0.2, -1.0])
    return p


BX_HZ = 0.905                # vorderes Knie 15°
BX_GUARD = (-25.0, -5.0)     # Becken, Brust zusätzlich (zusammen 30° nach rechts)
BX_CROSS = (10.0, 5.0)       # zusammen 15° nach links (45° Drehung)
BX_HZ_C = 0.895              # im Cross sinkt die Hüfte 1 cm, vorderes Knie bleibt leicht gebeugt
BX_ANCHOR_Z = 2.80


def bx_bag():
    """Sackmitte so, dass der gestreckte linke Arm (Stellung) und der gestreckte rechte Arm (Cross) die Oberfläche
    auf 150 cm treffen (Faust 4 cm vor der Oberfläche)."""
    from ablauf_carry import _arm_len
    sl = joint(bx_pose(BX_HZ, *BX_GUARD), 'upperarmL')
    sr = joint(bx_pose(BX_HZ_C, *BX_CROSS, r_yaw=0.0), 'upperarmR')
    rr = [math.sqrt(max(_arm_len(sd) ** 2 - (BX_HIT - s_[2]) ** 2, 0.0)) for sd, s_ in (('L', sl), ('R', sr))]
    R = rr[0] + 0.175 + 0.04
    mx, my = (sl[0] + sr[0]) / 2, (sl[1] + sr[1]) / 2
    dx, dy = sr[0] - sl[0], sr[1] - sl[1]
    d = math.hypot(dx, dy)
    h = math.sqrt(R * R - (d / 2) ** 2)
    nx, ny = dy / d, -dx / d                          # senkrecht, nach vorn (−y)
    if ny > 0:
        nx, ny = -nx, -ny
    c = (mx + h * nx, my + h * ny)

    def hit(s_, r):
        u = [c[0] - s_[0], c[1] - s_[1]]
        n = math.hypot(*u)
        return [s_[0] + (r - 1e-4) * u[0] / n, s_[1] + (r - 1e-4) * u[1] / n, BX_HIT]
    return c, hit(sl, rr[0]), hit(sr, rr[1])


def bx_bag_pts(p, c, push=0.0, toward=(0.0, -1.0)):
    """Pose-Punkte des Sacks (BAGc Ring, BAGa/BAGb Achse oben/unten); Mitte um push in Richtung toward ausgelenkt."""
    a = (c[0], c[1], BX_ANCHOR_Z)
    cx, cy = c[0] + push * toward[0], c[1] + push * toward[1]
    L = BX_ANCHOR_Z - 1.35
    h = math.hypot(cx - a[0], cy - a[1])
    u = [(cx - a[0]) / L, (cy - a[1]) / L, -math.sqrt(L * L - h * h) / L]
    q = dict(p)
    for k, r in (('c', L - 0.70), ('a', L - 0.60), ('b', L + 0.60)):
        q.update({'BAG' + k + ax: a[i] + r * u[i] for i, ax in enumerate('xyz')})
    return q


def boxing():
    c, jab, cross = bx_bag()
    yg, yc = sum(BX_GUARD), sum(BX_CROSS)
    g = bx_fists(bx_pose(BX_HZ, *BX_GUARD), yaw=yg)
    j = bx_fists(bx_pose(BX_HZ, *BX_GUARD), left=jab, yaw=yg)
    k = bx_fists(bx_pose(BX_HZ_C, *BX_CROSS, r_yaw=0.0), right=cross, yaw=yc)
    dr = bx_fists(bx_pose(BX_HZ_C, *BX_CROSS, r_yaw=0.0), yaw=yc)
    u = [c[0] - cross[0], c[1] - cross[1]]
    n = math.hypot(*u)
    u = (u[0] / n, u[1] / n)
    return ({'G': bx_bag_pts(g, c), 'J': bx_bag_pts(j, c), 'C': bx_bag_pts(k, c), 'D': bx_bag_pts(dr, c, 0.05, u)},
            (c[0], c[1], BX_ANCHOR_Z))


_BX, _BX_ANCHOR = boxing()
mv('ex-bag-training', _BX,
   ('Boxstellung vor dem Sack (Ø 35 cm, Unterkante 75 cm): linkes Sprunggelenk vorn, rechtes 45 cm dahinter und 25 cm '
    'rechts, rechte Ferse 3 cm hoch; vorderes Knie 15°; Becken 25°, Brust 30° nach rechts gedreht; Fäuste vor dem '
    'Kinn (linke 15 cm vorn, rechte an der Wange).',
    {'G': 'Deckung.',
     'J': 'Jab: linker Arm gestreckt, Faust trifft den Sack auf 150 cm.',
     'C': 'Cross: rechte Ferse dreht nach außen, Becken und Brust 45° nach links, rechter Arm gestreckt, Faust trifft '
          'auf 150 cm; linke Faust am Kinn.',
     'D': 'Rechte Faust zurück am Kinn, Sack schwingt 5 cm.'},
    'Kopf, Deckung der anderen Hand.',
    'Füße am Boden (rechts auf dem Ballen).'),
   [['G', 'J', s(0.15)], ['J', 'G', s(0.15)], ['G', 'G', s(0.1)], ['G', 'C', s(0.2)], ['C', 'D', s(0.2)],
    ['D', 'G', s(0.4)]] * 4,
   {'cam': [-2.3, 2.4, 1.50], 'target': [0.0, -0.30, 1.05], 'lens': 30},
   props=__import__('geraete').boxsack(_BX_ANCHOR),
   soll={'G': {'knieL': (15, 2)},
         'J': {'ellbogenL': (1, 3), 'griffL': (None, None, 150)},
         'C': {'ellbogenR': (1, 3), 'griffR': (None, None, 150)}})


# ---------- #2151 Ball Slams ----------
# Stand schulterbreit (Sprunggelenke ±SL_X, Zehen 10° außen), Slam Ball Ø 25 cm; Hände seitlich am Ball (Griffmitten
# 15,5 cm neben der Ballmitte), Ballmitte als Pose-Punkt BALL.
SL_X = 0.17
SL_R = 0.125
SL_GRIP = 0.155


def sl_body(hy, hz, lean, heel=0.0):
    p = body((0.0, hy, hz), lean, head=lean * 0.5)
    fl = 0.174
    for sd, sx in (('L', 1), ('R', -1)):
        yaw = -sx * 10.0
        f = _fdir(yaw, 8.5 + math.degrees(math.asin(heel / 0.20)))
        a0 = _fdir(yaw, 8.5)
        ball = [sx * SL_X + a0[0] * fl, a0[1] * fl, LG_ANK + a0[2] * fl]
        ank = [ball[i] - f[i] * fl for i in range(3)]
        p = ankle_to(p, sd, ank, pole=(sx * 0.15, -1.0, 0.0))
        p['foot' + sd] = dir_to('foot' + sd, f)
    return p


def sl_ball(p, c):
    return dict(p, BALLx=c[0], BALLy=c[1], BALLz=c[2])


def sl_hold(p, c, pole=(0.5, 0.4, -1.0)):
    """Hände seitlich am Ball mit Mitte c (Welt), Ellbogen Richtung pole (links; rechts gespiegelt)."""
    from ablauf_lib import hand_to
    for sd, sx in (('L', 1), ('R', -1)):
        p = hand_to(p, sd, [c[0] + sx * SL_GRIP, c[1], c[2]], [sx * pole[0], pole[1], pole[2]],
                    hand=[-sx * 0.2, -0.3, -1.0] if pole[2] < 0 else None)
    return sl_ball(p, c)


def sl_straight(p, d, hold=True):
    """Arme gestreckt in Richtung d (Einheitsvektor) aus den Schultergelenken; hold: Ball zwischen den Händen."""
    from ablauf_carry import _arm_len, arm_exact
    S = [joint(p, 'upperarm' + sd) for sd in 'LR']
    out = p
    g = []
    for sd, s_, sx in (('L', S[0], 1), ('R', S[1], -1)):
        dx = SL_GRIP - abs(s_[0])
        L = math.sqrt(max(_arm_len(sd) ** 2 - dx * dx, 0.0)) - 1e-4
        t = [sx * SL_GRIP, s_[1] + L * d[1], s_[2] + L * d[2]]
        g.append(t)
        out = arm_exact(out, sd, t, [sx * 0.5, 0.3, -0.5])
    c = [0.0, (g[0][1] + g[1][1]) / 2, (g[0][2] + g[1][2]) / 2]
    return sl_ball(out, c) if hold else out


SL_FLOOR = (0.0, -0.42, SL_R)            # Ballmitte am Boden: 42 cm vor den Sprunggelenken
SL_H = (0.10, 0.86284, 51.84846)         # Schlag: Knie 40°, Hüfte 80° (newton)
SL_P = (0.20, 0.48125, 62.0)             # Aufnehmen: Hände seitlich am Ball, Ellbogen 12° (newton)


def slam_poses():
    st = sl_body(0.0, 0.93, 0.0)
    out = {'S': sl_hold(st, [0.0, -0.22, 0.87], pole=(0.4, 0.6, -1.0)),
           'SU': sl_straight(sl_body(0.0, 0.95, 0.0, heel=0.025), [0.0, -0.94, 0.34]),
           'U': sl_straight(sl_body(0.0, 0.978, 0.0, heel=0.05), [0.0, 0.0, 1.0]),
           'M': sl_straight(sl_body(0.05, 0.90, 20.0), [0.0, -0.96, -0.28]),
           'H': sl_ball(sl_straight(sl_body(*SL_H), [0.0, -0.3, -0.954], hold=False), SL_FLOOR),
           'P': sl_hold(sl_body(*SL_P), list(SL_FLOOR)),
           'PS': sl_hold(sl_body(0.12, 0.72, 35.0), [0.0, -0.30, 0.50], pole=(0.4, 0.6, -1.0))}
    return out


mv('ex-ball-slams', slam_poses(),
   ('Stand schulterbreit (Sprunggelenke 34 cm auseinander), Slam Ball (Ø 25 cm) mit beiden Händen seitlich gefasst vor '
    'den Hüften, Ballmitte 87 cm hoch und 22 cm vor den Sprunggelenken; Arme fast gestreckt.',
    {'S': 'Ausgangsstellung.',
     'SU': 'Ball steigt mit gestreckten Armen vor dem Körper.',
     'U': 'Arme gestreckt über dem Kopf, Ballmitte 210 cm; Fersen 5 cm hoch, Körper gestreckt.',
     'M': 'Rumpf beugt sich, Arme schlagen gestreckt nach vorn unten (Ball noch in den Händen, 120 cm).',
     'H': 'Hüfte 80°, Knie 40°, Arme gestreckt nach unten; der Ball liegt 42 cm vor den Sprunggelenken am Boden.',
     'P': 'Hocke (Knie 114°, Hüfte 143°), Hände seitlich am Ball.',
     'PS': 'Aufrichten mit dem Ball vor den Knien.'},
    'Füße (Ballen am Platz).',
    'Füße am Boden; Ball liegt nach dem Schlag still.'),
   [['S', 'U', s(0.6), ['SU']], ['U', 'H', s(0.3), ['M']], ['H', 'P', s(0.9)], ['P', 'S', s(0.6), ['PS']]] * 2,
   {'cam': [-3.8, -0.25, 1.10], 'target': [0.0, -0.25, 1.12], 'lens': 30},
   props=[{'t': 'ball', 'r': SL_R, 'pt': 'BALL', 'color': '#2A2D33'}],
   soll={'U': {'knieR': (2, 3), 'ellbogenR': (2, 3), 'griffR': (None, None, 210)},
         'H': {'knieR': (40, 2), 'huefteR': (80, 2)},
         'P': {'knieR': (114, 3), 'griffR': (None, 42, 12)}})


# ---------- #2152 Battle Ropes ----------
# Stand schulterbreit, Knie 40°, Hüfte 40°, Rumpf 30° vor (BR_BODY über newton). Hände im Neutralgriff 40 cm
# auseinander vor dem Körper, Höhe h(t) je Hand; das Seil folgt der Hand mit Verzögerung (Welle läuft mit BR_C zum
# Anker 6,5 m vor der Figur), Ausschlag nimmt zum Anker auf 18 % ab. Ein Pose je 2 Bilder (BR_STEP), Seilpunkte
# R<seite><k> als Pose-Punkte.
BR_BODY = (0.0, 0.87429, 30.0)     # Becken über den Sprunggelenken, Knie 40° (newton); Hüfte damit 50°
BR_HAND_Y = -0.38
BR_ANCHOR_Y = -6.5
BR_C = 2.6                     # Wellengeschwindigkeit m/s (Wellenlänge ~2 m)
BR_N = 30                      # Seilabschnitte je Seite
BR_STEP = 2
BR_T = 6.0


BR_ALT = (0.93, 0.17)         # abwechselnd: Mitte, Ausschlag (76 ↔ 110 cm; tiefer reicht der gestreckte Arm nicht)
BR_BOTH = (0.925, 0.175)      # gleichzeitig: 75 ↔ 110 cm, Knie federn 3,5 cm mit


def br_mean(t):
    return (BR_ALT if t % BR_T < 3.0 else BR_BOTH)[0]


def br_hand(side, t):
    """Griffhöhe (m) zur Zeit t (s), Periode 6 s: 0–3 s abwechselnd (0,75 s), 3–6 s gleichzeitig (0,5 s)."""
    t %= BR_T
    if t < 3.0:
        w = math.sin(2 * math.pi * t / 0.75)
        return BR_ALT[0] + BR_ALT[1] * (w if side == 'R' else -w)
    return BR_BOTH[0] + BR_BOTH[1] * math.sin(2 * math.pi * (t - 3.0) / 0.5)


def br_bounce(t):
    """Knie federn: 0 mit den Händen oben, 1 mit den Händen unten (nur gleichzeitig)."""
    t %= BR_T
    return 0.0 if t < 3.0 else 0.5 * (1 - math.sin(2 * math.pi * (t - 3.0) / 0.5))


def br_body(dz=0.0, hy=None, hz=None):
    hy0, hz0, lean = BR_BODY
    hy = hy0 if hy is None else hy
    hz = hz0 if hz is None else hz
    p = body((0.0, hy, hz - dz), lean, head=lean * 0.3 - 10.0)
    for sd, sx in (('L', 1), ('R', -1)):
        p = ankle_to(p, sd, [sx * SL_X, 0.0, LG_ANK], pole=(sx * 0.15, -1.0, 0.0))
        p['foot' + sd] = dir_to('foot' + sd, _fdir(-sx * 10.0, 8.5))
    return p


def br_pose(t, dz_bounce=0.035):
    from ablauf_lib import hand_to
    p = br_body(dz_bounce * br_bounce(t))
    d = abs(BR_ANCHOR_Y - BR_HAND_Y)
    for sd, sx in (('L', 1), ('R', -1)):
        h = br_hand(sd, t)
        p = hand_to(p, sd, [sx * 0.20, BR_HAND_Y, h], [sx * 0.6, 0.6, -0.4], hand=[0.0, -1.0, -0.1])
        for k in range(BR_N + 1):
            u = k / BR_N
            x = sx * (0.20 + (0.05 - 0.20) * u)
            y = BR_HAND_Y + (BR_ANCHOR_Y - BR_HAND_Y) * u
            base = 0.92 + (0.04 - 0.92) * u ** 0.7 - 0.10 * math.sin(math.pi * u)
            tu = t - u * d / BR_C
            z = base + (1 - 0.82 * u) * (br_hand(sd, tu) - br_mean(tu))
            if k == 0:
                z = h
            z = max(z, 0.02)
            p['R%s%dx' % (sd, k)], p['R%s%dy' % (sd, k)], p['R%s%dz' % (sd, k)] = x, y, z
    return p


def br_props():
    import geraete as G
    out = [G.quader(-0.15, 0.15, BR_ANCHOR_Y - 0.15, BR_ANCHOR_Y + 0.15, 0.0, 0.02, '#2B2E36'),
           G.rohr([-0.06, BR_ANCHOR_Y, 0.05], [0.06, BR_ANCHOR_Y, 0.05], 0.03, METALL_BR, 0.7),
           G.rohr([-0.06, BR_ANCHOR_Y, 0.02], [-0.06, BR_ANCHOR_Y, 0.05], 0.02, METALL_BR, 0.7),
           G.rohr([0.06, BR_ANCHOR_Y, 0.02], [0.06, BR_ANCHOR_Y, 0.05], 0.02, METALL_BR, 0.7)]
    for sd in 'LR':
        for k in range(BR_N):
            out.append(G.rohr('p:R%s%d' % (sd, k), 'p:R%s%d' % (sd, k + 1), 0.019, '#2E3440' if k else '#111317'))
            if k:
                out.append({'t': 'ball', 'r': 0.019, 'pt': 'R%s%d' % (sd, k), 'color': '#2E3440'})   # Knick ohne Fuge
    out.append(G.rohr([0.05, BR_ANCHOR_Y, 0.04], [-0.05, BR_ANCHOR_Y, 0.04], 0.019, '#2E3440'))   # um den Anker
    return out


METALL_BR = '#9AA0AB'


def battle_ropes():
    n = int(round(BR_T * 24 / BR_STEP))
    poses = {'T%02d' % i: br_pose(i * BR_STEP / 24.0) for i in range(n)}
    seq = [['T%02d' % i, 'T%02d' % ((i + 1) % n), BR_STEP] for i in range(n)]
    return poses, seq


_BRP, _BRS = battle_ropes()
mv('ex-battleropes', _BRP,
   ('Stand schulterbreit, Knie 40°, Becken über den Sprunggelenken, Rumpf 30° vor (Hüfte 50°); Hände im Neutralgriff an '
    'den Seilenden 40 cm auseinander, 38 cm vor den Sprunggelenken; Anker 6,5 m vor der Figur.',
    {'T00': 'Abwechselnd: beide Hände auf 93 cm, rechte geht hoch.',
     'T02': 'Rechte Hand oben (110 cm, Ellbogen 135°), linke unten (76 cm, Arm gestreckt).',
     'T36': 'Gleichzeitig: beide Hände auf 92 cm, gehen hoch.',
     'T40': 'Beide Hände fast unten (77 cm, ganz unten 75 cm), Becken 3 cm tiefer (Knie 51°).'},
    'Füße, Rumpfneigung.',
    'Füße am Boden; Seil am Anker.'),
   _BRS,
   {'cam': [-5.6, -1.9, 1.20], 'target': [0.0, -3.0, 0.65], 'lens': 26},
   props=br_props(),
   soll={'T00': {'knieR': (40, 2), 'huefteR': (50, 2), 'griffR': (None, 38, 93)},
         'T02': {'griffR': (None, None, 110), 'griffL': (None, None, 76), 'ellbogenL': (16, 4)},
         'T40': {'knieR': (51, 2), 'griffR': (None, None, 77), 'griffL': (None, None, 77)}})


# ---------- #2153 Bear Walk ----------
# Hohe Bärenstellung: Becken bei y 0 (hz), Rumpf lean vor; Hände flach schulterbreit mit gestreckten Armen vor den
# Schultern (so weit, wie der Arm reicht), Fußballen hüftbreit BW_FEET hinter den Händen (Sprunggelenk 14 cm, Zehen
# aufgestellt). hz und lean so, dass Hüfte 80° und Knie 20° gebeugt sind (bw_solve). Mitgeführte Ansicht: Becken
# bleibt, Hände und Füße gleiten in der Stützphase nach hinten (je Schritt 15 cm, d. h. 30 cm je Doppelschritt).
BW_FEET = 0.90                 # Sprunggelenke hinter der Griffmitte der Hände (mittlere Lage)
BW_STEP = 0.15
BW_FWD = 0.02                  # Hände 2 cm vor den Schultergelenken (mittlere Lage)


def bw_base(hz, lean, hand_off=0.0, foot_off=None, lift=None, fwd=None, feet=None):
    """hand_off/foot_off: {Seite: Versatz nach vorn}, lift: Seiten, die 5 cm gehoben sind; fwd: Hände so weit vor
    den Schultergelenken (Griffmitte), feet: Sprunggelenke so weit hinter den Händen."""
    from ablauf_carry import ball_foot, palm
    p = body((0.0, 0.0, hz), lean, head=lean)
    lift = lift or ()
    S = joint(p, 'upperarmR')
    hy = -S[1] + (BW_FWD if fwd is None else fwd)
    feet = BW_FEET if feet is None else feet
    off_h = hand_off if isinstance(hand_off, dict) else {'L': 0.0, 'R': 0.0}
    off_f = foot_off or {'L': 0.0, 'R': 0.0}
    for sd, sx in (('L', 1), ('R', -1)):
        p = ball_foot(p, sd, sx * 0.09, hy - feet + off_f[sd], 0.05 if 'F' + sd in lift else 0.0)
        p = palm(p, sd, sx * 0.165, hy + off_h[sd], 0.05 if 'H' + sd in lift else 0.0)
    return p


BW_BODY = (0.77, 111.0)       # Becken 78 cm, Schultern 56 cm: so hoch, dass auch die hintere Hand und der hintere
                              # Fuß den Boden mit gestrecktem Arm bzw. Bein erreichen


def bw_poses():
    hz, lean = BW_BODY
    h = BW_STEP / 2
    A = bw_base(hz, lean, {'R': -h, 'L': h}, {'L': -h, 'R': h})
    B = bw_base(hz, lean, None, None, ('HR', 'FL'))
    C = bw_base(hz, lean, {'R': h, 'L': -h}, {'L': h, 'R': -h})
    D = bw_base(hz, lean, None, None, ('HL', 'FR'))
    return {'A': A, 'B': B, 'C': C, 'D': D}


mv('ex-bear-walk-2', bw_poses(),
   ('Bärenstellung hoch: Hände flach schulterbreit, Arme gestreckt; Fußballen hüftbreit 86 cm hinter den Händen '
    '(Sprunggelenk 14 cm); Becken 78 cm, Schultern 56 cm, Hüfte 99°, Knie 37° (in der Mitte des Schritts).',
    {'A': 'Rechte Hand und linker Fuß hinten (vor dem Schritt), linke Hand und rechter Fuß vorn; hinteres Bein fast '
          'gestreckt.',
     'B': 'Rechte Hand und linker Fuß 5 cm gehoben, schwingen nach vorn.',
     'C': 'Gespiegelt zu A.',
     'D': 'Linke Hand und rechter Fuß 5 cm gehoben.'},
    'Becken und Schultern (Ansicht geht mit); Rücken gerade, Kopf zwischen den Armen.',
    'Je zwei diagonale Stützen am Boden.'),
   [['A', 'B', 7], ['B', 'C', 7], ['C', 'D', 7], ['D', 'A', 7]] * 5,
   {'cam': [-3.0, -0.10, 0.80], 'target': [0.0, -0.10, 0.45], 'lens': 32},
   soll={'A': {'knieL': (6, 4), 'knieR': (53, 3), 'griffR': (None, None, 4)},
         'B': {'becken': (None, None, 78), 'schulterR': (None, None, 56)}})


# ---------- #2154 Fahrradergometer ----------
# Beine wie am Air Bike (ab_legs: Tretlager 30 cm, Kurbel 17 cm, Knie unten 25°, oben 110°), Hände am Lenker ER_BAR
# (Griffe außen, 40 cm vor der Sattelspitze, 100 cm hoch), Rumpf ER_LEAN vor.
ER_BAR = (-0.20, 1.00)
ER_LEAN = 24.0                 # Ellbogen 15° am Lenker
ER_GX = 0.30


def er_pose(phi, lean=ER_LEAN, bar=ER_BAR):
    from ablauf_lib import hand_to
    p = ab_legs(phi, lean)
    for sd, sx in (('L', 1), ('R', -1)):
        p = hand_to(p, sd, [sx * ER_GX, bar[0], bar[1]], [sx * 0.6, 0.6, -0.6], hand=[sx * 0.4, -1.0, -0.3])
    return p


def crank_props(bb=AB_BB):
    import geraete as G
    out = []
    for sd, sx in (('R', -1), ('L', 1)):
        out.append(G.rohr([sx * 0.075, bb[0], bb[1]], 'p:K%s' % sd, 0.014, '#9AA0AB', 0.6))
        out.append(G.rohr('p:K%s' % sd, 'p:Q%s' % sd, 0.012, '#9AA0AB', 0.6))
        out.append(G.rohr('p:P%s' % sd, 'p:Q%s' % sd, 0.022, '#1B1E24'))
    return out


_ER = {'A%d' % k: er_pose(45.0 * k) for k in range(8)}
mv('ex-bicycling-stationary', _ER,
   ('Sitz auf dem Fahrradergometer (Sattel 96 cm, Knie unten 25°), Ballen über der Pedalachse; Hände außen am Lenker '
    '(100 cm hoch, 40 cm vor der Sattelspitze), Ellbogen 15°; Rumpf 24° vor.',
    {'A0': 'Rechte Kurbel oben: rechtes Knie 108°, Hüfte 91°.',
     'A4': 'Rechte Kurbel unten: rechtes Knie 25°.'},
    'Becken auf dem Sattel, Oberkörper, Hände am Lenker.',
    'Becken auf dem Sattel, Füße auf den Pedalen.'),
   ab_seq('A', [2, 3, 2, 3, 2, 3, 2, 2], 7),
   {'cam': [-3.2, -0.05, 1.00], 'target': [0.0, -0.05, 0.80], 'lens': 32},
   props=__import__('geraete').ergometer(AB_BB, AB_SADDLE, ER_BAR) + crank_props(),
   soll={'A0': {'knieR': (108, 3), 'huefteR': (91, 3), 'ellbogenR': (15, 3)},
         'A4': {'knieR': (25, 3)}})


# ---------- #2155 Fahrrad ----------
# Tretlager 28 cm, Achsen 45 cm dahinter und 55 cm davor (Radstand 100 cm), Räder Ø 70 cm drehen 2,8-mal je
# Kurbelumdrehung (126° je Schritt von 45°; 10 Speichen, also sichtbar 18° weiter). Mitlaufende Ansicht: Fahrrad
# bleibt, Fahrbahnstriche RD<i> (alle 1,54 m) laufen je Schritt 77 cm nach hinten; wer über das Ende läuft, taucht
# unter den Boden.
BI_BB = (0.0, 0.28)
BI_REAR, BI_FRONT = 0.45, -0.55
BI_RAD = 0.35
BI_BAR = (-0.35, 1.00)
BI_GX = 0.225
BI_LEAN = 35.0
BI_SADDLE = (AB_SADDLE[0], AB_SADDLE[1] + BI_BB[1] - AB_BB[1])
RD_D, RD_N, RD_X, RD_Y0 = 1.54, 6, -0.70, -4.6


def bi_pose(k, lean=BI_LEAN, head=None, road=0.77, rd=(RD_D, RD_N)):
    """Phase k (je 45°); road = Weg der Fahrbahn je Phase, rd = (Abstand, Zahl) der Fahrbahnstriche."""
    from ablauf_lib import hand_to
    p = ab_legs(45.0 * k, lean, bb=BI_BB, head=head)
    for sd, sx in (('L', 1), ('R', -1)):
        p = hand_to(p, sd, [sx * BI_GX, BI_BAR[0], BI_BAR[1]], [sx * 0.6, 0.6, -0.6], hand=[sx * 0.2, -1.0, -0.3])
    for w, cy in (('H', BI_REAR), ('V', BI_FRONT)):
        for j in range(10):
            a = math.radians(36 * j + 18 * k)
            p['W%s%dx' % (w, j)], p['W%s%dy' % (w, j)], p['W%s%dz' % (w, j)] = (
                0.0, cy + (BI_RAD - 0.04) * math.cos(a), BI_RAD + (BI_RAD - 0.04) * math.sin(a))
    span = rd[0] * rd[1]
    for i in range(rd[1]):
        y = RD_Y0 + (i * rd[0] + k * road) % span
        hide = y > RD_Y0 + span - 0.80 or y < RD_Y0 + 0.78
        z = -0.30 if hide else 0.0
        p['RD%dax' % i], p['RD%day' % i], p['RD%daz' % i] = RD_X, y, z
        p['RD%dbx' % i], p['RD%dby' % i], p['RD%dbz' % i] = RD_X, y + 0.45, z
    return p


def bi_props(n=RD_N):
    import geraete as G
    out = G.fahrrad(BI_BB, BI_SADDLE, BI_BAR, BI_REAR, BI_FRONT, BI_RAD, 2 * BI_GX) + crank_props(BI_BB)
    for w, cy in (('H', BI_REAR), ('V', BI_FRONT)):
        for j in range(10):
            out.append(G.rohr([0.0, cy, BI_RAD], 'p:W%s%d' % (w, j), 0.003, '#9AA0AB', 0.8))
    for i in range(n):
        out.append(G.rohr('p:RD%da' % i, 'p:RD%db' % i, 0.04, '#C8CCD4'))
    return out


_BI = {'A%d' % k: bi_pose(k) for k in range(8)}
mv('ex-bicycling', _BI,
   ('Sitz auf dem Fahrrad (Sattel 93,5 cm, Tretlager 28 cm), Hände an den Lenkergriffen (100 cm hoch, 45 cm '
    'auseinander, 55 cm vor der Sattelspitze), Ellbogen 42°; Rumpf 35° vor; Ballen auf den Pedalen.',
    {'A0': 'Rechte Kurbel oben: Knie 108°, Hüfte 102°.',
     'A4': 'Rechte Kurbel unten: Knie 23°.'},
    'Oberkörper, Becken; das Fahrrad bleibt in der Ansicht, die Fahrbahn läuft durch.',
    'Becken auf dem Sattel, Füße auf den Pedalen, Räder auf dem Boden.'),
   ab_seq('A', [2, 2, 3, 2, 2, 3, 2, 2], 8),
   {'cam': [-3.6, -0.05, 1.10], 'target': [0.0, -0.05, 0.75], 'lens': 30},
   props=bi_props(),
   soll={'A0': {'knieR': (108, 3), 'huefteR': (102, 3), 'ellbogenR': (42, 3)},
         'A4': {'knieR': (23, 3)}})


# ---------- #2156 Bronco (Pendellauf, Wende am Hütchen) ----------
# Laufposen aus ablauf_sprint.run_pose, je Pose mit der Hüfte bei y 0 gebaut, dann gedreht (turned) und an ihren Platz
# geschoben (Weltkoordinaten, Lauf nach −y, Hütchen bei y 0 rechts der Laufbahn). Lauf 15 km/h: Schritt 1,25 m in
# 0,3 s (Landen → Abdruck 3 Bilder, Flug 4 Bilder); Abbremsen mit vier Schritten von 50 cm, Becken sinkt auf 75 cm,
# Rumpf 10° zurück; Wende 180° über links in zwei kurzen Schritten; drei kurze Antrittsschritte, dann Lauf zurück.
BR_CONE = (-0.32, 0.0)
BRO_HZ = 0.95


def _local_run(kind, side, hz, lean, reach=0.20, back=0.25):
    from ablauf_sprint import drive, land, run_pose, toe_off, trail
    other = 'R' if side == 'L' else 'L'
    if kind == 'land':
        p = run_pose((0.0, hz), lean, land(side, -reach), trail(other, (0.0, hz)), other)
    else:
        p = run_pose((0.0, hz), lean, toe_off(side, back), drive(other, (0.0, hz)), side)
    for k in ('LINEx', 'LINEy', 'LINEz'):
        p.pop(k, None)
    return p


def _place(p, y, deg=0.0, x=0.0):
    from ablauf_lunge import turned
    q = turned(p, deg) if deg else dict(p)
    return dict(q, dx=q['dx'] + x, dy=q['dy'] + y)


def _brake(side, hz, lean):
    """Bremsschritt: Fuß setzt 35 cm vor der Hüfte flach auf, anderer Fuß noch hinten am Boden (Ballen)."""
    from ablauf_sprint import stance_body
    from ablauf_lunge import _deg_foot
    sx = 1 if side == 'L' else -1
    ox = -sx
    p = stance_body((0.0, hz), lean, lean, {side: ((sx * 0.10, -0.35, LG_ANK), _deg_foot(8.5)),
                                            ('R' if side == 'L' else 'L'): ((ox * 0.10, 0.30, 0.12), _deg_foot(45.0))})
    from ablauf_sprint import arm
    return arm(arm(p, 'L', 30.0 if side == 'R' else -20.0, 90.0), 'R', 30.0 if side == 'L' else -20.0, 90.0)


def _crouch(hz, lean, wide=0.20, rear=0.0):
    """Tiefe Wendestellung: Füße 40 cm auseinander, flach, Knie gebeugt."""
    from ablauf_sprint import arm, stance_body
    from ablauf_lunge import _deg_foot
    p = stance_body((0.0, hz), lean, lean, {'L': ((wide, rear, LG_ANK), _deg_foot(8.5)),
                                            'R': ((-wide, -rear, LG_ANK), _deg_foot(8.5))})
    return arm(arm(p, 'L', 20.0, 90.0), 'R', 20.0, 90.0)


def bronco():
    P, seq = {}, []
    y = 10.50                                  # Hüfte beim ersten Aufsetzen (außerhalb des Bildes)
    names = []
    side = 'L'
    for i in range(7):                          # Lauf 0,0–2,0 s: sieben Schritte zu 1,25 m (Landen, Abdruck)
        P['RL%d' % i] = _place(_local_run('land', side, BRO_HZ, 12.0), y)
        P['RT%d' % i] = _place(_local_run('toe', side, BRO_HZ, 12.0), y - 0.42)
        names += [('RL%d' % i, 3), ('RT%d' % i, 4)]
        y -= 1.25
        side = 'R' if side == 'L' else 'L'
    # y ist jetzt die Hüfte beim nächsten Aufsetzen: vier Bremsschritte zu 50 cm, Becken 92 → 75 cm, Rumpf → −10°
    for i, (hz, lean) in enumerate(((0.90, 0.0), (0.85, -5.0), (0.80, -8.0), (0.75, -10.0))):
        P['B%d' % i] = _place(_brake(side, hz, lean), y)
        names.append(('B%d' % i, 5))
        y -= 0.50
        side = 'R' if side == 'L' else 'L'
    # Wende 2,8–3,4 s: rechter Fuß tippt neben dem Hütchen, Drehung über links (zwei kurze Schritte)
    P['W0'] = _place(_crouch(0.75, 5.0, 0.20, 0.05), y + 0.30, 70.0)
    P['W1'] = _place(_crouch(0.76, 10.0, 0.20, -0.05), y + 0.35, 140.0)
    P['W2'] = _place(_crouch(0.78, 20.0, 0.18, 0.15), y + 0.35, 180.0)
    names += [('W0', 5), ('W1', 5), ('W2', 5)]
    # Antritt 3,4–6,0 s nach +y: drei kurze Schritte (60, 80, 100 cm), dann Lauf
    y += 0.35
    side = 'L'
    for i, (st, lean) in enumerate(((0.60, 35.0), (0.80, 28.0), (1.00, 20.0))):
        y += st
        P['A%d' % i] = _place(_local_run('toe', side, 0.90 + 0.02 * i, lean, back=0.30), y, 180.0)
        names.append(('A%d' % i, 6))
        side = 'R' if side == 'L' else 'L'
    for i in range(6):
        y += 0.42
        P['RB%d' % i] = _place(_local_run('land', side, BRO_HZ, 12.0), y, 180.0)
        y += 0.83
        P['RC%d' % i] = _place(_local_run('toe', side, BRO_HZ, 12.0), y, 180.0)
        names += [('RB%d' % i, 3), ('RC%d' % i, 4)]
        side = 'R' if side == 'L' else 'L'
    for i in range(len(names)):
        a, f = names[i]
        b = names[(i + 1) % len(names)][0]
        seq.append([a, b, f])
    return P, seq


_BRO, _BRO_SEQ = bronco()
mv('ex-bronco', _BRO,
   ('Hütchen bei 0 m (rechts der Laufbahn); die Figur läuft mit 15 km/h darauf zu.',
    {'RL0': 'Lauf: Schritt 1,25 m, Becken 95 cm, Rumpf 12° vor.',
     'B3': 'Vierter Bremsschritt: Becken 75 cm, Rumpf 10° zurück, Fuß setzt vor der Hüfte auf.',
     'W1': 'Wende über links, tiefe Stellung.',
     'W2': 'Gedreht (180°), Rumpf lehnt in die neue Richtung.',
     'A0': 'Erster Antrittsschritt (60 cm), Rumpf 35° vor.'},
    'Kopf.',
    'Füße am Boden in den Bremsschritten und der Wende; beim Laufen Flugphasen.'),
   _BRO_SEQ,
   {'cam': [-7.5, 0.6, 1.20], 'target': [0.0, 0.6, 0.85], 'lens': 45},
   props=__import__('geraete').huetchen(BR_CONE[0], BR_CONE[1]),
   soll={'B3': {'becken': (None, None, 75), 'rumpf': (-10, 2)},
         'RL0': {'becken': (None, None, 95)}})


# ---------- #2157 Burpee ----------
# Hocke wie #2147 (Hände 40 cm auseinander, wie im Liegestütz #2047), hoher Stütz und Liegestütz aus
# ablauf_anti_rotation (ps_top, ps_bottom mit Brust 8 cm über dem Boden), so verschoben, dass die Hände bleiben;
# Strecksprung: Stand auf den Ballen mit gestreckten Armen über dem Kopf, 20 cm in der Luft, Landung auf den Ballen.
BU_LAND = 0.92075              # Hüftmitte bei der Landung auf den Ballen: Knie 40° (newton)
BU_UP = 1.005                  # auf den Ballen (Fersen 8 cm), Beine gestreckt


def bu_stand(hz, heel, arms_up):
    p = body((0.0, 0.0, hz), 0.0, head=0.0)
    fl = 0.174
    for sd, sx in (('L', 1), ('R', -1)):
        f = _fdir(0.0, 8.5 + math.degrees(math.asin(heel / 0.20)))
        a0 = _fdir(0.0, 8.5)
        ball = [sx * LG_X + a0[0] * fl, a0[1] * fl, LG_ANK + a0[2] * fl]
        p = ankle_to(p, sd, [ball[i] - f[i] * fl for i in range(3)], pole=(sx * 0.1, -1.0, 0.0))
        p['foot' + sd] = dir_to('foot' + sd, f)
    if arms_up:
        p = sl_straight(p, [0.0, 0.0, 1.0], hold=False)
    return p


def burpee_poses():
    import ablauf_anti_rotation as AR
    import messung
    from ablauf_lib import turn
    q = bp_squat(*BP_SQ, hx=0.20)
    gq = messung.winkel(q, ROOT0)[1]['griffR']
    T = AR.ps_top()
    B = turn(AR.ps_bottom(9.74), ['neck', 'head'], -15.0, 'x')
    gt = messung.winkel(T, ROOT0)[1]['griffR']
    d = (0.0, (gt[1] - gq[1]) / 100.0, 0.0)
    air = bp_air(0.30, 0.55, 75, 0.50, 0.30)
    from ablauf_carry import palm
    for sd, sx in (('L', 1), ('R', -1)):
        air = palm(air, sd, sx * 0.20, BP_HAND)
    U = bu_stand(BU_UP, 0.08, True)
    return {'S': lg_pose((0.0, LG_STAND), 'R', hands=False), 'Q': q, 'J': air, 'T': shift(T, d), 'B': shift(B, d),
            'U': U, 'F': shift(bu_stand(BU_UP, 0.08, True), (0.0, 0.0, 0.20)),
            'L': bu_stand(BU_LAND, 0.04, False)}


_BU = burpee_poses()
mv('ex-burpee', _BU,
   ('Stand hüftbreit, Arme hängen.',
    {'Q': 'Hocke: Hände flach 40 cm auseinander, 30 cm vor den Sprunggelenken; Knie 133°, Hüfte 141°, Becken 41 cm.',
     'J': 'Füße springen nach hinten (in der Luft).',
     'T': 'Hoher Stütz: Füße 98 cm weiter hinten auf den Ballen, Schultergelenke 59 cm, Körper gerade.',
     'B': 'Liegestütz unten: Brust 8 cm über dem Boden (Schultergelenke 30 cm, Becken 26 cm), Ellbogen 122°.',
     'U': 'Aufgerichtet auf den Ballen (Fersen 8 cm), Arme gestreckt über dem Kopf.',
     'F': 'Strecksprung: 20 cm in der Luft, Hände 233 cm.',
     'L': 'Landung auf den Ballen, Knie 40°.'},
    'Körperlinie im Stütz; Hände am Platz von der Hocke bis zum Aufrichten.',
    'Hände und Füße am Boden in Hocke und Stütz; Füße in der Luft beim Sprung.'),
   [['S', 'Q', s(0.5)], ['Q', 'T', s(0.3), ['J']], ['T', 'B', s(0.55)], ['B', 'T', s(0.55)], ['T', 'Q', s(0.3), ['J']],
    ['Q', 'U', s(0.4)], ['U', 'F', s(0.2)], ['F', 'L', s(0.2)], ['L', 'S', s(0.4)]],
   {'cam': [-4.0, 0.30, 0.90], 'target': [0.0, 0.30, 1.05], 'lens': 28},
   soll={'Q': {'knieR': (133, 2), 'griffR': (None, 30, None)},
         'T': {'schulterR': (None, None, 59), 'knoechelR': (None, -98, 10)},
         'B': {'schulterR': (None, None, 30)},
         'F': {'griffR': (None, None, 233), 'knieR': (2, 3)},
         'L': {'knieR': (40, 2)}})


# ---------- #2158 Burpees (gleich wie #2157) ----------
mv('ex-burpees', dict(_BU), (M['a-burpee']['slug'] and SPEC['a-burpee']['start'], SPEC['a-burpee']['pose'],
                             SPEC['a-burpee']['ruhig'], SPEC['a-burpee']['boden']),
   M['a-burpee']['seq'], {k: M['a-burpee'][k] for k in ('cam', 'target', 'lens')}, soll=SOLL['a-burpee'])


# ---------- #2159 Brustpass mit Sprint ----------
# Athletischer Stand (Füße schulterbreit, Becken 5 cm hinter den Sprunggelenken, Knie 50°, Rumpf 45°), Medizinball
# Ø 30 cm mit gestreckten Armen vor den Knien; Schritt rechts 60 cm mit Ball an der Brust; Schritt links 80 cm und
# Stoß (Arme gestreckt nach vorn, Ball verlässt die Hände); dann Sprint (Laufposen wie #2093 ex-side-hop-sprint).
# Mitlaufende Ansicht: jede Pose um die Lage ihres Beckens zurückgeschoben; Bodenstriche FM<i> (alle 1 m) und der Ball
# als Pose-Punkte in derselben Ansicht.
CP_HZ = 0.84055                # Knie 50° bei Becken 5 cm hinter den Sprunggelenken (newton)
CP_R = 0.15
CP_ARM = 2.0                   # Arme beim Abwurf 2° über der Waagerechten (Ball 125 cm)
FM_N, FM_D, FM_W = 8, 1.0, 4.0


def _hip_y(p):
    return (joint(p, 'thighL')[1] + joint(p, 'thighR')[1]) / 2


def follow(p, ball=None):
    """Ansicht geht mit: Pose und Ball um die Beckenlage zurück, Bodenstriche relativ dazu."""
    hy = _hip_y(p)
    q = dict(p, dy=p['dy'] - hy)
    if ball is not None:
        q.update(BALLx=ball[0], BALLy=ball[1] - hy, BALLz=ball[2])
    for i in range(FM_N):
        y = (i * FM_D - hy) % (FM_N * FM_D) - FM_W
        z = -0.30 if (y > FM_W - 0.7 or y < -FM_W + 0.7) else 0.0
        q.update({'FM%dax' % i: -0.45, 'FM%day' % i: y, 'FM%daz' % i: z,
                  'FM%dbx' % i: -0.45, 'FM%dby' % i: y + 0.30, 'FM%dbz' % i: z})
    return q


def _step_body(hy, hz, lean, feet):
    """Stand mit Füßen feet = {Seite: (y, Ferse hoch)} (Sprunggelenke ±SL_X)."""
    p = body((0.0, hy, hz), lean, head=lean * 0.5)
    fl = 0.174
    for sd, sx in (('L', 1), ('R', -1)):
        fy, heel = feet[sd]
        f = _fdir(0.0, 8.5 + math.degrees(math.asin(heel / 0.20)))
        a0 = _fdir(0.0, 8.5)
        ball = [sx * SL_X + a0[0] * fl, fy + a0[1] * fl, LG_ANK + a0[2] * fl]
        p = ankle_to(p, sd, [ball[i] - f[i] * fl for i in range(3)], pole=(sx * 0.1, -1.0, 0.0))
        p['foot' + sd] = dir_to('foot' + sd, f)
    return p


def chest_pass():
    from ablauf_sprint import drive, land, toe_off, trail, world_run
    P, seq = {}, []
    S = sl_hold(sl_body(0.05, CP_HZ, 45.0), [0.0, -0.32, 0.58], pole=(0.4, 0.6, -1.0))
    A = _step_body(-0.28, 0.83, 35.0, {'R': (-0.60, 0.0), 'L': (0.0, 0.06)})
    Sh = joint(A, 'upperarmR')
    A = sl_hold(A, [0.0, Sh[1] - 0.26, Sh[2] - 0.12], pole=(0.6, 0.4, -0.6))
    B = _step_body(-1.05, 0.835, 30.0, {'R': (-0.60, 0.10), 'L': (-1.40, 0.0)})
    d = [0.0, -math.cos(math.radians(CP_ARM)), math.sin(math.radians(CP_ARM))]
    B = sl_straight(B, d)
    rel = [B['BALLx'], B['BALLy'], B['BALLz']]
    # Flug: Abwurf 15° nach oben, Landung 5 m weiter auf dem Boden (Ballmitte 15 cm)
    th = math.radians(15.0)
    lo, hi = 1.0, 20.0
    for _ in range(50):
        v = (lo + hi) / 2
        t = 5.0 / (v * math.cos(th))
        z = rel[2] + v * math.sin(th) * t - 4.905 * t * t
        lo, hi = (v, hi) if z < CP_R else (lo, v)
    vx, vz = v * math.cos(th), v * math.sin(th)
    t_land = 5.0 / vx

    def ball_at(t):
        if t <= 0:
            return rel
        tt = min(t, t_land)
        return [0.0, rel[1] - vx * tt, max(rel[2] + vz * tt - 4.905 * tt * tt, CP_R)]
    names = [('S', S, None, 10), ('A', A, None, 9), ('B', B, 0.0, 7)]
    off = -1.23
    runs = [('P', (-0.40, 0.80), 40.0, toe_off('L', -0.171), drive('R', (-0.40, 0.80)), 'L', 6),
            ('R1', (-0.70, 0.82), 38.0, land('R', -0.55), trail('L', (-0.70, 0.82)), 'L', 8),
            ('Q1', (-1.15, 0.85), 35.0, toe_off('R', -0.72), drive('L', (-1.15, 0.85)), 'R', 6),
            ('L2', (-1.50, 0.87), 32.0, land('L', -1.35), trail('R', (-1.50, 0.87)), 'R', 8),
            ('Q2', (-1.98, 0.89), 28.0, toe_off('L', -1.52), drive('R', (-1.98, 0.89)), 'L', 6),
            ('R3', (-2.40, 0.90), 25.0, land('R', -2.25), trail('L', (-2.40, 0.90)), 'L', 8),
            ('Q3', (-2.90, 0.91), 22.0, toe_off('R', -2.42), drive('L', (-2.90, 0.91)), 'R', 6),
            ('L4', (-3.30, 0.92), 20.0, land('L', -3.15), trail('R', (-3.30, 0.92)), 'R', 8),
            ('Q4', (-3.80, 0.92), 18.0, toe_off('L', -3.32), drive('R', (-3.80, 0.92)), 'L', 7)]
    t = 0.0
    for name, hip, lean, st, sw, af, f in runs:
        t_prev = t
        names.append((name, shift(world_run(hip, lean, st, sw, af), (0.0, off, 0.0)), None, f))
    # Zeit seit dem Abwurf je Pose
    out, tt = {}, None
    for i, (name, p, t0, f) in enumerate(names):
        if t0 is not None:
            tt = 0.0
        ball = ball_at(tt) if tt is not None else [p.get('BALLx', 0.0), p.get('BALLy', 0.0), p.get('BALLz', 0.0)]
        if tt is None:
            hold = {'S': S, 'A': A}[name]
            ball = [hold['BALLx'], hold['BALLy'], hold['BALLz']]
        out[name] = follow(p, ball)
        if tt is not None:
            tt += f / 24.0
        if i + 1 < len(names):
            seq.append([name, names[i + 1][0], f])
    return out, seq, t_land


_CP, _CP_SEQ, _ = chest_pass()
mv('ex-chest-push-with-run-release', _CP,
   ('Füße schulterbreit, Becken 5 cm hinter den Sprunggelenken, Knie 50°, Hüfte 74°, Rumpf 45° vor; Medizinball '
    '(Ø 30 cm, 4 kg) mit fast gestreckten Armen vor den Knien, Ballmitte 58 cm.',
    {'A': 'Schritt 1: rechter Fuß 60 cm vor, Ball an der Brust (Ellbogen 127°).',
     'B': 'Schritt 2: linker Fuß 80 cm weiter vor, Arme gestreckt waagerecht nach vorn: der Ball verlässt die Hände '
          '125 cm hoch und landet 5 m weiter.',
     'P': 'Sprint beginnt: Rumpf 40° vor.', 'Q4': 'Nach 4 m: Rumpf 18°.'},
    'Rücken flach im Start; die Ansicht geht mit.',
    'Füße am Boden im Start und in den Schritten; beim Sprint Flugphasen.'),
   _CP_SEQ,
   {'cam': [-4.2, -0.6, 1.00], 'target': [0.0, -0.6, 0.80], 'lens': 30},
   props=[{'t': 'ball', 'r': CP_R, 'pt': 'BALL', 'color': '#3B4A6B'}] +
         [__import__('geraete').rohr('p:FM%da' % i, 'p:FM%db' % i, 0.03, '#C8CCD4') for i in range(FM_N)],
   soll={'S': {'knieR': (50, 2), 'ellbogenR': (21, 4)},
         'A': {'ellbogenR': (127, 4)},
         'B': {'ellbogenR': (2, 4)}})


def same_as(slug, src):
    """Bewegung wie eine schon gebaute (gleiche Posen, Folge, Kamera, Geräte, SOLL)."""
    a = M['a-' + src[3:]]
    mv(slug, dict(a['poses']), (SPEC['a-' + src[3:]]['start'], SPEC['a-' + src[3:]]['pose'],
                                SPEC['a-' + src[3:]]['ruhig'], SPEC['a-' + src[3:]]['boden']),
       a['seq'], {k: a[k] for k in ('cam', 'target', 'lens')}, props=a['props'], ground=a['ground'],
       soll=SOLL['a-' + src[3:]])


# ---------- #2160 Radfahren (wie #2155) ----------
same_as('ex-cycling', 'ex-bicycling')


# ---------- #2161 Crosstrainer ----------
# Pedale (40 × 17 cm, Fuß flach, Sprunggelenk über der Pedalmitte) laufen auf einer Ellipse 50 × 25 cm (tiefster Punkt
# 30 cm, Mitte bei y 0); phi 0 = rechtes Pedal oben, 90 = vorn. Becken fest bei CT_HIP. Armstangen um CT_PIV, Griffe
# 150 cm hoch auf der Stange (105 cm über dem Drehpunkt), gegenläufig zu den Füßen: rechter Griff hinten, wenn das
# rechte Pedal vorn ist.
CT_A, CT_B, CT_ZC = 0.25, 0.125, 0.425
CT_HIP = (0.05, 1.23)          # Knie 13–92° über die Ellipse
CT_PIV = (-0.2591, 0.45)       # vorderer Griff: Ellbogen 30° (Bisektion)
CT_RAD = (-0.62, 0.40)         # Schwungrad im Gehäuse vorn
CT_L = 1.05                    # Griffe 150 cm hoch (Brusthöhe auf den Pedalen), Stangen 160 cm
CT_SWING = 11.0               # Griffbögen 40 cm
CT_GX = 0.25


def _ct_ped(phi):
    a = math.radians(phi)
    return -CT_A * math.sin(a), CT_ZC + CT_B * math.cos(a)


def _ct_grip(psi):
    a = math.radians(psi)
    return CT_PIV[0] - CT_L * math.sin(a), CT_PIV[1] + CT_L * math.cos(a)


def ct_pose(phi, hip=None, arms=True):
    from ablauf_carry import arm_exact
    hy, hz = hip or CT_HIP
    p = body((0.0, hy, hz), 0.0, head=0.0)
    for sd, sx, ph in (('R', -1, phi), ('L', 1, phi + 180)):
        y, z = _ct_ped(ph)
        p = ankle_to(p, sd, [sx * 0.10, y + 0.02, z + LG_ANK], pole=(sx * 0.1, -1.0, 0.0))
        p['foot' + sd] = dir_to('foot' + sd, FOOT_STAND)
        for k, dy in (('a', -0.20), ('b', 0.20)):
            p['C%s%sx' % (sd, k)], p['C%s%sy' % (sd, k)], p['C%s%sz' % (sd, k)] = sx * 0.10, y + dy, z - 0.02
        psi = -CT_SWING * math.sin(math.radians(ph))
        gy, gz = _ct_grip(psi)
        tz = CT_PIV[1] + 1.15 * math.cos(math.radians(psi))
        ty = CT_PIV[0] - 1.15 * math.sin(math.radians(psi))
        p['T%sx' % sd], p['T%sy' % sd], p['T%sz' % sd] = sx * CT_GX, ty, tz
        if arms:
            p = arm_exact(p, sd, [sx * CT_GX, gy, gz], [sx * 0.6, 0.5, -1.0])
        c = math.radians(ph)
        p['F%sx' % sd], p['F%sy' % sd], p['F%sz' % sd] = (sx * 0.12, CT_RAD[0] - 0.12 * math.sin(c),
                                                          CT_RAD[1] + 0.12 * math.cos(c))
    return p


def ct_props():
    import geraete as G
    out = G.crosstrainer(CT_PIV, CT_RAD)
    for sd, sx in (('R', -1), ('L', 1)):
        out.append(G.rohr('p:C%sa' % sd, 'p:C%sb' % sd, 0.035, '#20232A'))                       # Pedal
        out.append(G.rohr('p:C%sa' % sd, 'p:F%s' % sd, 0.02, '#3A3E48'))                         # Pedalarm
        out.append(G.rohr([sx * CT_GX, CT_PIV[0], CT_PIV[1]], 'p:T%s' % sd, 0.02, '#9AA0AB', 0.6))   # Armstange
    return out


mv('ex-elliptical-trainer', {'A%d' % k: ct_pose(45.0 * k) for k in range(8)},
   ('Füße flach hüftbreit auf den Pedalen; Hände an den Armstangen auf Brusthöhe (150 cm, 50 cm auseinander); Rumpf '
    'aufrecht.',
    {'A0': 'Rechtes Pedal oben: rechtes Knie 92°; Griffe in der Mitte (Ellbogen 96°).',
     'A2': 'Rechtes Pedal vorn: rechte Hand hinten (Ellbogen 122°), linke vorn (30°).',
     'A4': 'Rechtes Pedal unten: rechtes Knie 13°.'},
    'Rumpf, Becken; Füße flach auf den Pedalen.',
    'Füße auf den Pedalen, Hände an den Stangen.'),
   ab_seq('A', [3] * 8, 6),
   {'cam': [-3.6, -0.15, 1.10], 'target': [0.0, -0.15, 1.00], 'lens': 30},
   props=ct_props(),
   soll={'A0': {'knieR': (92, 3), 'ellbogenR': (96, 3)},
         'A2': {'ellbogenR': (122, 3), 'ellbogenL': (31, 3)},
         'A4': {'knieR': (13, 4)}})


# ---------- Gangposen für Skipping, Kniehebelauf und Laufen am Platz ----------
GS_X = 0.09


def gs_pose(hy, hz, lean, legs, arms=None, head=None):
    """Stand oder Flug: legs = {Seite: ('g', y, Ferse hoch, Abstand zum Boden[, Steigung[, x[, außen]]]) Ballen am
    Boden (Ferse 0 = flach; Steigung in Grad, Boden steigt nach vorn; x = Sprunggelenk seitlich; außen = Fußspitze
    nach außen in Grad) |
    ('t', Oberschenkel vor der Senkrechten, Knie, Fußneigung) Schwungbein über Winkel};
    arms = {Seite: (Oberarm vor der Senkrechten, Ellbogen)}."""
    from ablauf_sprint import _leg, arm
    p = body((0.0, hy, hz), lean, head=lean * 0.5 if head is None else head)
    fl = 0.174
    for sd, sx in (('L', 1), ('R', -1)):
        lg = legs[sd]
        if lg[0] == 'g':
            _, fy, heel, up = lg[:4]
            sl = lg[4] if len(lg) > 4 else 0.0          # Boden steigt nach vorn um sl Grad
            fx = lg[5] if len(lg) > 5 else GS_X          # Sprunggelenk seitlich (Betrag)
            out = lg[6] if len(lg) > 6 else 0.0          # Fußspitze nach außen (Grad)
            yaw = -sx * out
            f = _fdir(yaw, 8.5 - sl + math.degrees(math.asin(min(heel / 0.20, 0.99))))
            a0 = _fdir(yaw, 8.5 - sl)
            ball = [sx * fx + a0[0] * fl, fy + a0[1] * fl, LG_ANK + up + a0[2] * fl]
            pole = (sx * (0.1 + math.sin(math.radians(out))), -1.0, 0.0)
            p = ankle_to(p, sd, [ball[i] - f[i] * fl for i in range(3)], pole=pole)
            p['foot' + sd] = dir_to('foot' + sd, f)
        else:
            _, th, kn, fp = lg
            b = math.radians(th - kn + 90.0 + fp)
            p = _leg(p, sd, th, kn, [0.0, -math.sin(b), -math.cos(b)])
    for sd, a_ in (arms or {}).items():
        p = arm(p, sd, a_[0], a_[1], *a_[2:])          # (Beugung, Ellbogen[, seitlich])
    return p


def gs_cycle(half, step, n, mirror=True):
    """Doppelschritt aus der ersten Hälfte half = [(Name, Bilder, Fortschritt in m, Fn(hy) -> Pose)], n Wiederholungen;
    die zweite Hälfte spiegelt die Seiten (Fn bekommt die Seite). Liefert Posen und Folge mit mitlaufender Ansicht."""
    P, names = {}, []
    y = 0.0
    for k in range(n):
        for side in (('R', 'L') if mirror else ('R',)):
            for name, f, dy, fn in half:
                key = '%s%s%d' % (name, side, k)
                P[key] = follow(fn(y + dy, side))
                names.append((key, f))
            y -= step
    seq = [[a, names[(i + 1) % len(names)][0], f] for i, (a, f) in enumerate(names)]
    return P, seq


def floor_marks():
    import geraete as G
    return [G.rohr('p:FM%da' % i, 'p:FM%db' % i, 0.03, '#C8CCD4') for i in range(FM_N)]


def _o(side):
    return 'L' if side == 'R' else 'R'


# ---------- #2162 Schnelles Skipping ----------
# Mitlaufend, 2,5 m/s: Doppelschritt 0,6 s (14 Bilder), 1,5 m. Je Hälfte: Ballen landet 5 cm vor der Hüfte, kurzer
# Hopser 3 cm auf demselben Fuß (Schwungknie vor bis Hüfte 60°), zweiter Kontakt unter dem Körper, dann setzt das
# andere Bein unter dem Körper auf. Arme kurz gegengleich, vordere Hand auf Brusthöhe.
FS_STEP = 0.75
FS_V = FS_STEP / 7.0


def fs_half():
    def a(hy, sd):
        o = _o(sd)
        return gs_pose(hy, 0.95, 3.0, {sd: ('g', hy - 0.05, 0.03, 0.0), o: ('t', -15.0, 40.0, -40.0)},
                       {sd: (10.0, 90.0), o: (-10.0, 90.0)})

    def b(hy, sd):
        o = _o(sd)
        return gs_pose(hy, 0.99, 3.0, {sd: ('g', hy + 0.08, 0.06, 0.03), o: ('t', 60.0, 80.0, 0.0)},
                       {sd: (30.0, 90.0), o: (-35.0, 90.0)})

    def c(hy, sd):
        o = _o(sd)
        return gs_pose(hy, 0.955, 3.0, {sd: ('g', hy + 0.06, 0.03, 0.0), o: ('t', 35.0, 55.0, -5.0)},
                       {sd: (25.0, 90.0), o: (-20.0, 90.0)})
    return [('a', 2, 0.0, a), ('b', 2, -2 * FS_V, b), ('c', 3, -4 * FS_V, c)]


_FS, _FS_SEQ = gs_cycle(fs_half(), FS_STEP, 4)
mv('ex-fast-skipping', _FS,
   ('Locker aufrecht, Ellbogen 90°; die Ansicht läuft mit (2,5 m/s).',
    {'aR0': 'Rechter Ballen landet 5 cm vor der Hüfte.',
     'bR0': 'Kurzer Hopser 3 cm auf rechts, linkes Knie vor bis Hüfte 60°; rechte Hand vorn auf Brusthöhe.',
     'cR0': 'Zweiter Kontakt rechts unter dem Körper.',
     'aL0': 'Linker Ballen setzt unter dem Körper auf: gespiegelt.'},
    'Rumpf aufrecht.',
    'Fußballen am Boden außer im kurzen Hopser (Füße höchstens 8 cm über dem Boden).'),
   _FS_SEQ,
   {'cam': [-3.6, 0.0, 0.90], 'target': [0.0, 0.0, 0.85], 'lens': 32},
   props=floor_marks(),
   soll={'bR0': {'huefteL': (60, 4), 'ellbogenR': (90, 3)}})


# ---------- #2163 Kniehebesprünge ----------
# Am Platz. Ausholen Knie 60°, Hüfte 50°, Rumpf 22° (Hüftgelenke über den Sprunggelenken: Becken 83 cm), Absprung auf
# den Ballen, oben beide Knie bis Hüfte 110° (Becken 125, Knie 140, Füße unter den Knien), Beine strecken sich zur
# Landung, Landung auf den Ballen mit Knie 50°. Arme: Ellbogen 90°, Unterarme vor dem Bauch; oben Hände 145 cm über
# den Knien.
def _kj_crouch(hf, kn, lean, arms, heel):
    from ablauf_sprint import hip_over_ankle
    b, d = hip_over_ankle(hf, kn, lean)
    return gs_pose(-b, LG_ANK + d, lean, {'L': ('g', 0.0, heel, 0.0), 'R': ('g', 0.0, heel, 0.0)},
                   {'L': arms, 'R': arms})


def kj_poses():
    from ablauf_carry import arm_exact
    P = {'S': gs_pose(0.0, 0.945, 0.0, {'L': ('g', 0.0, 0.0, 0.0), 'R': ('g', 0.0, 0.0, 0.0)},
                      {'L': (0.0, 90.0), 'R': (0.0, 90.0)}, head=0.0)}
    P['A'] = _kj_crouch(50.0, 61.6, 22.0, (-25.0, 90.0), 0.0)
    P['T'] = gs_pose(0.0, 1.08, 5.0, {'L': ('g', 0.0, 0.16, 0.02), 'R': ('g', 0.0, 0.16, 0.02)},
                     {'L': (25.0, 90.0), 'R': (25.0, 90.0)})
    K = gs_pose(0.0, 1.25, 0.0, {'L': ('t', 110.0, 110.0, -15.0), 'R': ('t', 110.0, 110.0, -15.0)}, head=0.0)
    for sd, sx in (('L', 1), ('R', -1)):
        kn = joint(K, 'shin' + sd)
        K = arm_exact(K, sd, [sx * 0.16, kn[1] - 0.04, 1.45], [sx * 0.8, 0.3, -1.0])
    P['K'] = K
    P['E'] = gs_pose(0.0, 1.13, 3.0, {'L': ('g', 0.0, 0.14, 0.10), 'R': ('g', 0.0, 0.14, 0.10)},
                     {'L': (15.0, 90.0), 'R': (15.0, 90.0)})
    P['D'] = _kj_crouch(36.0, 44.0, 18.0, (5.0, 90.0), 0.03)
    return P


_KJ = kj_poses()
mv('ex-high-knee-jumps', _KJ,
   ('Stand hüftbreit, Ellbogen 90°, Unterarme waagerecht vor dem Bauch, Hände 110 cm hoch.',
    {'A': 'Ausholen: Knie 60°, Hüfte 50°, Becken 83 cm; Arme leicht zurück.',
     'T': 'Absprung: Streckung, Füße lösen sich.',
     'K': 'Oben: beide Knie bis Hüfte 110°, Becken 125 cm, Knie 140 cm, Hände 145 cm über den Knien.',
     'D': 'Landung auf den Ballen, Knie federn auf 50°.'},
    'Hände vor dem Körper, Rumpf aufrecht.',
    'Ballen am Boden beim Ausholen und Landen; dazwischen in der Luft.'),
   [['S', 'A', 7], ['A', 'T', 4], ['T', 'K', 6], ['K', 'E', 6], ['E', 'D', 4],
    ['D', 'A', 7], ['A', 'T', 4], ['T', 'K', 6], ['K', 'E', 6], ['E', 'D', 4],
    ['D', 'A', 7], ['A', 'T', 4], ['T', 'K', 6], ['K', 'E', 6], ['E', 'D', 4],
    ['D', 'A', 7], ['A', 'T', 4], ['T', 'K', 6], ['K', 'E', 6], ['E', 'D', 4], ['D', 'S', 10]],
   {'cam': [-3.4, -0.3, 1.00], 'target': [0.0, -0.1, 0.95], 'lens': 32},
   soll={'A': {'knieR': (60, 2), 'huefteR': (50, 2), 'becken': (None, None, 83)},
         'K': {'huefteR': (110, 3), 'becken': (None, None, 125), 'griffR': (None, None, 145)},
         'D': {'knieR': (50, 2), 'becken': (None, None, 88)}})


# ---------- #2164 Kniehebelauf (Skippings) ----------
# Hopserlauf mitlaufend, 1 m je Doppelschritt (0,9 s = 22 Bilder). Je Hälfte: Fuß setzt unter der Hüfte auf, Hopser auf
# demselben Ballen (Becken 10 cm höher), das andere Knie bis Oberschenkel waagerecht, Fuß angezogen unter dem Knie;
# Arm der Knieseite hinten, der andere vor bis Kinnhöhe; Landung auf demselben Ballen, Knie federt 25°.
HS_STEP = 0.50
HS_V = HS_STEP / 11.0


def hs_half():
    def a(hy, sd):
        o = _o(sd)
        return gs_pose(hy, 0.935, 3.0, {sd: ('g', hy - 0.04, 0.03, 0.0), o: ('t', -12.0, 45.0, -35.0)},
                       {sd: (5.0, 90.0), o: (-5.0, 90.0)})

    def b(hy, sd):
        o = _o(sd)
        return gs_pose(hy, 1.035, 3.0, {sd: ('g', hy + 0.06, 0.12, 0.02), o: ('t', 90.0, 90.0, 5.0)},
                       {sd: (45.0, 90.0), o: (-45.0, 90.0)})

    def c(hy, sd):
        o = _o(sd)
        return gs_pose(hy, 0.94, 3.0, {sd: ('g', hy + 0.07, 0.03, 0.0), o: ('t', 60.0, 75.0, 0.0)},
                       {sd: (35.0, 90.0), o: (-20.0, 90.0)})
    return [('a', 3, 0.0, a), ('b', 3, -3 * HS_V, b), ('c', 5, -6 * HS_V, c)]


_HS, _HS_SEQ = gs_cycle(hs_half(), HS_STEP, 3)
mv('ex-high-knee-skips', _HS,
   ('Aufrecht, Ellbogen 90°; die Ansicht läuft mit (1 m je Doppelschritt).',
    {'aR0': 'Rechter Ballen setzt unter der Hüfte auf.',
     'bR0': 'Hopser rechts: Becken 10 cm höher, linkes Knie bis Oberschenkel waagerecht (Knie 104 cm), Fuß angezogen; '
            'linker Arm hinten, rechter vor bis Kinnhöhe.',
     'cR0': 'Landung auf demselben Ballen, Knie federt 25°.',
     'aL0': 'Schritt links und Hopser links: gespiegelt.'},
    'Rumpf aufrecht.',
    'Ballen am Boden beim Aufsetzen und Landen; kurze Hopser.'),
   _HS_SEQ,
   {'cam': [-3.6, 0.0, 1.00], 'target': [0.0, 0.0, 0.90], 'lens': 32},
   props=floor_marks(),
   soll={'bR0': {'huefteL': (93, 3), 'knieL': (90, 2), 'becken': (None, None, 104)},
         'cR0': {'knieR': (25, 3)}})


# ---------- #2165 Knie hoch ----------
# Am Platz, Doppelschritt 0,5 s (12 Bilder). Oben: Oberschenkel waagerecht (Knie auf Hüfthöhe 96 cm), Fuß unter dem
# Knie angezogen; Standbein auf dem Ballen (Ferse 3 cm); Gegenarm vor bis Kinnhöhe. Wechsel: Ballen landet unter der
# Hüfte, das andere Knie steigt.
def hk_half():
    def u(hy, sd):
        o = _o(sd)
        return gs_pose(hy, 0.965, 0.0, {o: ('g', hy, 0.03, 0.0), sd: ('t', 90.0, 90.0, 5.0)},
                       {o: (52.0, 90.0), sd: (-40.0, 90.0)}, head=0.0)

    def w(hy, sd):
        o = _o(sd)
        return gs_pose(hy, 0.945, 0.0, {sd: ('g', hy, 0.03, 0.01), o: ('t', 25.0, 35.0, -10.0)},
                       {o: (0.0, 90.0), sd: (0.0, 90.0)}, head=0.0)
    return [('u', 3, 0.0, u), ('w', 3, 0.0, w)]


_HK, _HK_SEQ = gs_cycle(hk_half(), 0.0, 6)
for _k in list(_HK):
    for _n in [n for n in _HK[_k] if n.startswith('FM')]:
        del _HK[_k][_n]
mv('ex-high-knees', _HK,
   ('Stand hüftbreit auf den Ballen, Ellbogen 90°.',
    {'uR0': 'Rechtes Knie oben: Oberschenkel waagerecht (Knie 96 cm), Fuß unter dem Knie, Sprunggelenk angezogen; '
            'linker Ballen am Boden, Ferse 3 cm; linker Arm vor bis Kinnhöhe.',
     'wR0': 'Wechsel: rechter Ballen landet unter der Hüfte, linkes Knie steigt.'},
    'Rumpf senkrecht.',
    'Standfuß auf dem Ballen, Ferse nie am Boden.'),
   _HK_SEQ,
   {'cam': [-1.8, -3.12, 1.00], 'target': [0.0, 0.0, 0.90], 'lens': 32},
   soll={'uR0': {'huefteR': (90, 3), 'knieR': (90, 2), 'knieL': (5, 5)}})


# ---------- Gehen auf geneigtem Boden (#2166 Hang, #2167 Laufband mit Steigung) ----------
# Boden steigt nach vorn um sl Grad und geht bei y 0 durch base. Die Ansicht folgt der Hüfte längs der Steigung
# (uw_follow), der Boden bleibt dabei stehen; Striche (Pose-Punkte HM) gleiten mit dem Boden zurück. Je Hälfte (frames
# Bilder, Schritt step): Aufsatz (Fuß flach reach vor dem Becken, Knie knee_td), Abdruck des hinteren Fußes, Mitte
# (Standknie 5°, Schwungknie 65°), Vorschwingen.
def uw_ground(c, y):
    return c['base'] - y * math.tan(math.radians(c['sl']))


def _uw_stance(c, hy, legs, knee, side, arms):
    import messung
    from ablauf_sprint import _bisect
    at = lambda z: gs_pose(hy, z, c['lean'], legs, arms, head=0.0)
    return at(_bisect(lambda z: messung.winkel(at(z), ROOT0)[0]['knie' + side] - knee, uw_ground(c, hy) + 0.65,
                      uw_ground(c, hy) + 1.05))


def uw_follow(c, p):
    hy = _hip_y(p)
    t = math.tan(math.radians(c['sl']))
    q = dict(p, dy=p['dy'] - hy, dz=p['dz'] - (uw_ground(c, hy) - c['base']))
    n, gap, mx, my, vis = c['marks']
    for i in range(n):
        d = (i * gap - hy) % (n * gap) - n * gap / 2          # waagerecht, damit die Folge nahtlos schließt
        y = my + d
        z = uw_ground(c, y) + 0.01 if abs(d) < vis else -1.0
        q.update({'HM%dax' % i: mx, 'HM%day' % i: y, 'HM%daz' % i: z,
                  'HM%dbx' % i: mx, 'HM%dby' % i: y + 0.30, 'HM%dbz' % i: z - 0.30 * t})
    return q


def uw_half(c):
    """Posen einer Hälfte: Hüfte bei hy, Aufsatz bei Hüfte y0 (Standfuß sd steht bei y0 − reach, der andere Fuß bis
    zum Abdruck bei y0 + step − reach)."""
    r, st = c['reach'], c['step']
    fa, ba, el = c['arms']

    def g(y, heel=0.0):
        return ('g', y, heel, uw_ground(c, y), c['sl'])

    def arms(front, k=1.0):
        o = _o(front)
        out = (c['arm_out'],) if 'arm_out' in c else ()
        return {front: (fa * k, el) + out, o: (ba * k, el) + out}

    def a(hy, y0, sd):
        o = _o(sd)
        return _uw_stance(c, hy, {sd: g(y0 - r), o: g(y0 + st - r, 0.08)}, c['knee_td'], sd, arms(o))

    def b(hy, y0, sd):
        o = _o(sd)
        return _uw_stance(c, hy, {sd: g(y0 - r), o: g(y0 + st - r, 0.17)}, c.get('knee_load', c['knee_td'] - 7.0), sd,
                          arms(o, 0.6))

    def m(hy, y0, sd):
        o = _o(sd)
        return _uw_stance(c, hy, {sd: g(y0 - r), o: ('t', c['swing'], 65.0, 5.0)}, 5.0, sd, arms(o, 0.0))

    def d(hy, y0, sd):
        o = _o(sd)
        return _uw_stance(c, hy, {sd: g(y0 - r, 0.05), o: ('t', 38.0, 30.0, 12.0)}, 5.0, sd, arms(sd, 0.6))
    f = c['frames']
    fr = [0, round(f / 4), round(f * 5 / 8), round(f * 7 / 8)]
    return (('a', fr[1], 0, a), ('b', fr[2] - fr[1], fr[1], b), ('c', fr[3] - fr[2], fr[2], m),
            ('d', f - fr[3], fr[3], d))


def uw_poses(c, n):
    P, names = {}, []
    y0 = 0.0
    v = c['step'] / c['frames']
    for k in range(n):
        for sd in ('R', 'L'):
            for nm, f, fr, fn in uw_half(c):
                key = '%s%s%d' % (nm, sd, k)
                P[key] = uw_follow(c, fn(y0 - v * fr, y0, sd))
                names.append((key, f))
            y0 -= c['step']
    seq = [[a_, names[(i + 1) % len(names)][0], f] for i, (a_, f) in enumerate(names)]
    return P, seq


def uw_marks(c, color='#C8CCD4'):
    import geraete as G
    return [G.rohr('p:HM%da' % i, 'p:HM%db' % i, 0.025, color) for i in range(c['marks'][0])]


# ---------- #2166 Wandern bergauf ----------
# Hang 7° (12 %); Hüfte bei y 0 auf 25 cm über dem Boden des Studios, der Hang trifft den Boden 2 m hinter der Figur.
# Doppelschritt 1,3 s (32 Bilder), Schritt 60 cm, Becken steigt je Doppelschritt 15 cm. Aufsatz 30 cm vor dem Becken,
# Knie 25°; Schwungfuß 12 cm über dem Hang (tiefer geht er mit Knie 65° nicht).
HI = dict(sl=7.0, base=0.25, lean=10.0, step=0.60, reach=0.30, frames=16, knee_td=25.0, swing=30.0,
          arms=(8.0, -18.0, 30.0), marks=(9, 0.9, -0.42, 0.0, 3.3))
HI_SL, HI_BASE = HI['sl'], HI['base']
HI_T = math.tan(math.radians(HI_SL))


def hi_ground(y):
    return uw_ground(HI, y)


def hi_props():
    import geraete as G
    L = 12.0
    c = math.cos(math.radians(HI_SL))
    # Oberfläche geht durch (0, 0, HI_BASE); Platte 10 cm dick, Mitte 5 cm unter der Oberfläche
    ym = -L / 2 * c + HI_BASE / HI_T
    mid = [0.0, ym + 0.05 * math.sin(math.radians(HI_SL)), hi_ground(ym) - 0.05 * c]
    return [G.kipp_quader(mid, [1.5, L / 2, 0.05], -HI_SL, '#5C5A4E')] + uw_marks(HI)


_HI, _HI_SEQ = uw_poses(HI, 3)
mv('ex-hiking', _HI,
   ('Hang mit 12 % Steigung (7°); Rumpf 10° gegen das Lot vor, Blick voraus; die Ansicht geht den Hang mit.',
    {'aR0': 'Aufsatz: rechter Fuß flach 30 cm vor dem Becken, 7 cm höher als der linke; Knie 25°.',
     'bR0': 'Hochdrücken; linke Ferse hebt, Zehenabdruck.',
     'cR0': 'Mitte: rechtes Knie 5°, linkes Knie 65°, Fuß 12 cm über dem Hang.',
     'dR0': 'Linkes Bein schwingt vor; Becken ist je Doppelschritt 15 cm gestiegen.'},
    'Kopf, Rumpfneigung.',
    'Ganze Sohle beim Aufsatz, kein Ballengang.'),
   _HI_SEQ,
   {'cam': [-4.0, 0.0, 1.25], 'target': [0.0, 0.0, 1.05], 'lens': 32},
   props=hi_props(),
   soll={'aR0': {'knieR': (25, 2)}, 'cR0': {'knieR': (5, 2), 'knieL': (65, 2)}})



# ---------- #2167 Gehen auf dem Laufband mit Steigung ----------
# Laufband (#1890) mit 12 % (6,8°): hinteres Ende 20 cm, vorderes 18 cm höher. Becken 50 cm hinter der Konsole (Vorderkante
# der Lauffläche 40 cm vor dem Becken). 5 km/h, Schritt 70 cm, Doppelschritt 1,0 s (24 Bilder); Rumpf 8° gegen das Lot
# vor; Aufsatz flach 30 cm vor dem Becken mit Knie 20°; Ellbogen 80°. Das Band und seine Striche laufen schräg nach
# hinten unten, die Figur bleibt am Platz.
IT_SL = math.degrees(math.atan(0.12))
IT_FRONT = -0.40
IT_Y1 = IT_FRONT + 1.50
IT = dict(sl=IT_SL, base=0.20 + IT_Y1 * 0.12, lean=8.0, step=0.70, reach=0.30, frames=12, knee_td=20.0,
          swing=30.0, arms=(25.0, -25.0, 80.0), marks=(5, 0.70, -0.20, IT_FRONT + 0.75, 0.62))
_IT, _IT_SEQ = uw_poses(IT, 3)
mv('ex-incline-treadmill-walk', _IT,
   ('Laufband mit 12 % Steigung (Lauffläche 6,8° geneigt, vorn 18 cm höher), 5 km/h; Becken 50 cm hinter der '
    'Konsole, Rumpf 8° gegen das Lot vor; Hände frei.',
    {'aR0': 'Aufsatz: ganzer rechter Fuß 30 cm vor dem Becken, Knie 20°, Sprunggelenk angezogen (Band steigt).',
     'bR0': 'Hochdrücken; die linke Ferse hebt, Abdruck über die Zehen.',
     'cR0': 'Mitte: rechtes Knie 5°, linkes Knie 65° schwingt vor.',
     'dR0': 'Linkes Bein greift vor; der rechte Fuß gleitet mit dem Band nach hinten unten.'},
    'Hände frei, Rumpfneigung, Lage auf dem Band.',
    'Nur Fußkontakt mit dem Band; nie an der Konsole festhalten.'),
   _IT_SEQ,
   {'cam': [-4.0, 0.10, 1.35], 'target': [0.0, 0.10, 1.05], 'lens': 34},
   props=__import__('geraete').laufband(IT_FRONT, steigung=IT_SL) + uw_marks(IT, '#3A3E48'),
   soll={'aR0': {'knieR': (20, 2)}, 'cR0': {'knieR': (5, 2), 'knieL': (65, 2)}})


# ---------- Laufzyklus (#2168 Joggen auf dem Laufband, #2169 Joggen) ----------
# Je Hälfte (frames Bilder, Schritt step): Aufsatz auf dem Mittelfuß (Sprunggelenk td vor dem Becken, Knie knees[0]),
# Mitte des Stützes (Knie knees[1], Becken sinkt), Abdruck über die Zehen (Knie knees[2]), Flug. Das Schwungbein:
# Ferse steigt hinten (Knie 100°), Knie zieht vor bis Hüfte hip_sw. Arme gegengleich mit Ellbogen 90°, Hand vorn auf
# hand_z, hinten so tief, wie der gebeugte Arm reicht.
def rn_half(c):
    st = c['step']
    k_td, k_ms, k_to = c['knees']
    lean = c['lean']

    def g(y, heel=0.0):
        return ('g', y, heel, uw_ground(c, y), c['sl'])

    def arms(p, front):
        from ablauf_sprint import arm
        return arm(arm(p, front, c['arm_front'], 90.0), _o(front), c['arm_back'], 90.0)

    def stance(hy, legs, knee, side, front):
        import messung
        from ablauf_sprint import _bisect
        at = lambda z: gs_pose(hy, z, lean, legs, head=0.0)
        z = _bisect(lambda z: messung.winkel(at(z), ROOT0)[0]['knie' + side] - knee, uw_ground(c, hy) + 0.65,
                    uw_ground(c, hy) + 1.02)
        return arms(at(z), front), z

    def td(hy, y0, sd):
        o = _o(sd)
        return stance(hy, {sd: g(y0 - c['td'], c.get('td_heel', 0.02)),
                           o: ('t', -18.0 + lean, c.get('td_sw', 85.0), -25.0)}, k_td, sd,
                      o)[0]

    def ms(hy, y0, sd):
        o = _o(sd)
        return stance(hy, {sd: g(y0 - c['td']), o: ('t', 5.0 + lean, c.get('sw_knee', 100.0), -20.0)}, k_ms, sd, o)[0]

    def to(hy, y0, sd):
        o = _o(sd)
        return stance(hy, {sd: g(y0 - c['td'], c.get('to_heel', 0.10)), o: ('t', c['hip_sw'] - lean, 80.0, 0.0)}, k_to,
                      sd, sd)[0]

    def fl(hy, y0, sd):              # Flug: Becken fly über dem Boden
        o = _o(sd)
        q = gs_pose(hy, uw_ground(c, hy) + c['fly'], lean, {sd: ('t', -25.0 + lean, c.get('fl_knee', 60.0), -30.0),
                                                            o: ('t', c['hip_sw'] - 10.0, 35.0, 0.0)}, head=0.0)
        return arms(q, sd)
    f = c['frames']
    return (('t', f[0], 0, td), ('m', f[1], f[0], ms), ('o', f[2], f[0] + f[1], to), ('f', f[3], f[0] + f[1] + f[2], fl))


def rn_poses(c, n):
    P, names = {}, []
    y0 = 0.0
    v = c['step'] / sum(c['frames'])
    for k in range(n):
        for sd in ('R', 'L'):
            for nm, f, fr, fn in rn_half(c):
                key = '%s%s%d' % (nm, sd, k)
                P[key] = uw_follow(c, fn(y0 - v * fr, y0, sd))
                names.append((key, f))
            y0 -= c['step']
    seq = [[a_, names[(i + 1) % len(names)][0], f] for i, (a_, f) in enumerate(names)]
    return P, seq


JG = dict(sl=0.0, base=0.0, lean=5.0, step=0.90, td=0.08, frames=(2, 3, 2, 2), knees=(15.0, 40.0, 10.0), hip_sw=40.0,
          fly=0.95, arm_front=10.0, arm_back=-40.0, marks=(10, 1.0, -0.45, 0.0, 3.3))
JT_FRONT = -0.45
JT = dict(JG, base=0.20, marks=(5, 0.60, -0.20, JT_FRONT + 0.75, 0.62))
_JT, _JT_SEQ = rn_poses(JT, 5)
mv('ex-jogging-treadmill', _JT,
   ('Laufband 9 km/h, 0 % Steigung; Figur in der vorderen Hälfte (Becken 55 cm hinter der Konsole), Rumpf 5° vor, '
    'Ellbogen 90°.',
    {'tR0': 'Aufsatz rechts auf dem Mittelfuß 15 cm vor dem Becken, Knie 15°.',
     'mR0': 'Stütz: Knie federt auf 40°, Becken 6 cm tiefer; linke Ferse hinten hoch (Knie 100°).',
     'oR0': 'Abdruck über die Zehen, Knie 10°; der Fuß ist mit dem Band 50 cm zurückgeglitten; linkes Knie vor bis '
            'Hüfte 40°.',
     'fR0': 'Flug: beide Füße über dem Band.'},
    'Lage auf dem Band; Hände berühren die Handläufe nicht.',
    'Nur Fußkontakt mit dem Band.'),
   _JT_SEQ,
   {'cam': [-4.6, 0.10, 1.20], 'target': [0.0, 0.10, 0.95], 'lens': 36},
   props=__import__('geraete').laufband(JT_FRONT) + uw_marks(JT, '#3A3E48'),
   soll={'tR0': {'knieR': (15, 2)}, 'mR0': {'knieR': (40, 2), 'knieL': (100, 2)}, 'oR0': {'huefteL': (40, 3)}})


# ---------- #2169 Joggen ----------
_JG, _JG_SEQ = rn_poses(JG, 5)
mv('ex-jogging', _JG,
   ('Rumpf 5° vor, Ellbogen 90°, Hände locker; die Ansicht läuft mit (9 km/h, Schritt 90 cm).',
    {'tR0': 'Aufsatz rechts auf dem Mittelfuß 15 cm vor dem Becken, Knie 15°.',
     'mR0': 'Stütz: Knie federt auf 40°, Becken 6 cm tiefer; linke Ferse hinten 40 cm hoch (Knie 100°).',
     'oR0': 'Abdruck über die Zehen, Knie 10°; linkes Knie vor bis Hüfte 40°; rechte Hand vorn auf Brusthöhe.',
     'fR0': 'Flug: beide Füße über dem Boden.'},
    'Kopf; Schultern locker.',
    'Fuß am Boden im Stütz; Flugphase zwischen den Schritten.'),
   _JG_SEQ,
   {'cam': [-3.8, 0.0, 1.00], 'target': [0.0, 0.0, 0.85], 'lens': 32},
   props=uw_marks(JG),
   soll={'tR0': {'knieR': (15, 2)}, 'mR0': {'knieR': (40, 2), 'knieL': (100, 2)}, 'oR0': {'huefteL': (40, 3)}})


# ---------- Seilspringen (#2170 Grundsprünge, #2172 Seilspringen) ----------
# Springseil 275 cm (#1913). Füße geschlossen auf den Ballen; Oberarme am Körper, Ellbogen 45°, Griffe 100 cm hoch,
# 28 cm neben der Körpermitte; die Handgelenke kreisen 10 cm. 0,5 s je Sprung (12 Bilder, das Seil dreht 30° je Bild):
# Scheitel des Bogens 20 cm über dem Kopf, unten 1 cm über dem Boden unter den Füßen (die Füße sind dann 4 cm hoch).
# phi = Lage des Seilscheitels um die Griffachse (0 oben, 90 vorn, 180 unten), unten bei t = 0,375 s.
JR_N = 24
JR_X, JR_Y, JR_DZ = 0.28, -0.17, 0.525  # Griffe 50 cm unter den Schultern (100 cm): Ellbogen 45°
JR_TOP = 2.02                    # 20 cm über dem Kopf (Helm oben 182 cm auf den Ballen)
JR_A = 0.75                      # Bogen reicht vorn und hinten so weit


def jr_rope(p, phi):
    a = math.radians(phi)
    zc = (JR_TOP + 0.01) / 2
    b = (JR_TOP - 0.01) / 2
    apex = [0.0, JR_Y - JR_A * math.sin(a), zc + b * math.cos(a)]
    hl = [p['JHL1x'], p['JHL1y'], p['JHL1z']]
    hr = [p['JHR1x'], p['JHR1y'], p['JHR1z']]
    for k in range(JR_N + 1):
        u = k / JR_N
        w = math.sin(math.pi * u) ** 0.35        # U-Form: Seil geht von den Griffen fast gerade weg, Bogen flach
        base = [hl[i] + (hr[i] - hl[i]) * u for i in range(3)]
        q = [base[0] * (1.0 + 0.30 * math.sin(math.pi * u)), base[1] + (apex[1] - base[1]) * w,
             base[2] + (apex[2] - base[2]) * w]
        p['JR%dx' % k], p['JR%dy' % k], p['JR%dz' % k] = q
    return p


def jr_pose(t, landing_knee=15.0):
    """Figur und Seil zur Zeit t (s) im Sprung von 0,5 s."""
    from ablauf_carry import arm_exact
    import messung
    from ablauf_sprint import _bisect
    phi = (180.0 + 720.0 * (t - 0.375)) % 360.0
    if 0.30 <= t <= 0.45:
        lift, knee = 0.04 * math.sin(math.pi * (t - 0.30) / 0.15), 3.0
    elif t > 0.45:
        lift, knee = 0.0, landing_knee
    else:
        lift, knee = 0.0, landing_knee - (landing_knee - 3.0) * min(t / 0.25, 1.0)
    legs = {'L': ('g', 0.0, 0.07, lift), 'R': ('g', 0.0, 0.07, lift)}
    at = lambda z: gs_pose(0.0, z, 2.0, legs, head=0.0)
    p = at(_bisect(lambda z: messung.winkel(at(z), ROOT0)[0]['knieR'] - knee, 0.85, 1.10))
    a = math.radians(phi)
    for sd, sx in (('L', 1), ('R', -1)):
        sh = joint(p, 'upperarm' + sd)           # Hände gehen mit dem Sprung mit: fester Abstand zur Schulter
        h = [sx * JR_X, JR_Y - 0.05 * math.sin(a), sh[2] - JR_DZ + 0.05 * math.cos(a)]
        c0 = [sx * JR_X - sh[0], JR_Y - sh[1], -JR_DZ]
        k = math.sqrt(sum(v * v for v in c0)) / math.sqrt(sum((h[i] - sh[i]) ** 2 for i in range(3)))
        h = [sh[i] + (h[i] - sh[i]) * k for i in range(3)]     # Kreis aus dem Handgelenk: Ellbogen bleibt 45°
        p = arm_exact(p, sd, h, [sx * 0.6, 0.6, -1.0])
        p['JH%s0x' % sd], p['JH%s0y' % sd], p['JH%s0z' % sd] = h[0], h[1], h[2] + 0.06
        p['JH%s1x' % sd], p['JH%s1y' % sd], p['JH%s1z' % sd] = h[0] + sx * 0.03, h[1] - 0.02, h[2] - 0.085
    return jr_rope(p, phi)


_JR = {'J%02d' % k: jr_pose(k / 24.0) for k in range(12)}
_JR_SEQ = [['J%02d' % k, 'J%02d' % ((k + 1) % 12), 1] for k in range(12)] * 8


def jr_mv(slug):
    mv(slug, dict(_JR),
       ('Stand mit geschlossenen Füßen auf den Ballen; Oberarme am Körper, Ellbogen 45°, Griffe 28 cm neben der '
        'Körpermitte auf 100 cm Höhe; Seil hinter den Fersen.',
        {'J00': 'Seil hinter dem Körper auf Griffhöhe; Handgelenke kreisen.',
         'J03': 'Seil über dem Kopf (Scheitel 20 cm über dem Kopf).',
         'J09': 'Sprung: Füße 4 cm hoch, das Seil läuft 1 cm über dem Boden unter den Füßen durch.',
         'J11': 'Landung auf den Ballen, Knie 15°.'},
        'Oberarme am Körper, Rumpf.',
        'Ballen am Boden außer im Sprung; Fersen setzen nie auf.'),
       _JR_SEQ,
       {'cam': [-1.9, -3.3, 1.00], 'target': [0.0, 0.0, 1.00], 'lens': 30},
       props=__import__('geraete').springseil(),
       soll={'J00': {'ellbogenR': (45, 4), 'ellbogenL': (45, 4)}, 'J11': {'knieR': (15, 2)}})


# ---------- #2170 Seilspringen Grundsprung ----------
jr_mv('ex-jump-rope-basic-jumps')



# ---------- #2171 Hampelmann ----------
# Zu: Füße geschlossen (Sprunggelenke 7 cm neben der Mitte), Arme hängen. Sprung 5 cm; auf: Füße 60 cm auseinander
# (Sprunggelenke ±30 cm), Spitzen 15° außen, Knie 20°; Arme gestreckt seitlich hoch bis 170° (Hände 204 cm hoch,
# 54 cm auseinander).
def jj_arms(p, abd):
    a = math.radians(abd)
    for sd, sx in (('L', 1), ('R', -1)):
        d = [sx * math.sin(a), 0.0, -math.cos(a)]
        for b in ('upperarm', 'forearm', 'hand'):
            p[b + sd] = dir_to(b + sd, d)
    return p


def jj_pose(x, out, knee, abd, lift=0.0, heel=0.04):
    import messung
    from ablauf_sprint import _bisect
    legs = {sd: ('g', 0.0, heel, lift, 0.0, x, out) for sd in 'LR'}
    if knee is None:
        p = gs_pose(0.0, 1.02 + lift, 0.0, legs, head=0.0)
    else:
        at = lambda z: gs_pose(0.0, z, 0.0, legs, head=0.0)
        p = at(_bisect(lambda z: messung.winkel(at(z), ROOT0)[0]['knieR'] - knee, 0.80, 1.05))
    return jj_arms(p, abd)


_JJ = {'C': jj_pose(0.07, 5.0, 10.0, 6.0), 'F': jj_pose(0.18, 10.0, None, 90.0, 0.05, 0.12),
       'O': jj_pose(0.30, 15.0, 20.0, 170.0), 'G': jj_pose(0.18, 10.0, None, 90.0, 0.05, 0.12)}
mv('ex-jumpingjack', _JJ,
   ('Füße geschlossen, Arme hängen seitlich, Handflächen zum Körper.',
    {'F': 'Sprung 5 cm hoch; Beine öffnen, Arme seitlich auf Schulterhöhe.',
     'O': 'Landung mit Füßen 60 cm auseinander (Spitzen leicht außen), Knie 20°; Arme gestreckt seitlich hoch (170°), '
          'Hände 204 cm hoch über dem Kopf.',
     'C': 'Zurück: Füße geschlossen, Arme seitlich unten.'},
    'Rumpf aufrecht, Blick nach vorn.',
    'Ballen am Boden bei den Landungen; dazwischen 5 cm Flug.'),
   [['C', 'F', 5], ['F', 'O', 6], ['O', 'G', 5], ['G', 'C', 6]] * 5,
   {'cam': [-1.9, -3.3, 1.05], 'target': [0.0, 0.0, 1.05], 'lens': 30},
   soll={'O': {'knieR': (20, 2), 'griffR': (-27, None, 204)}, 'C': {'knieR': (10, 2)}})


# ---------- #2172 Seilspringen ----------
jr_mv('ex-jumprope')


# ---------- #2173 Marschieren oder Laufen auf der Stelle ----------
# 0–3 s Marsch (Doppelschritt 1,0 s = 24 Bilder): Knie bis Oberschenkel waagerecht (Hüfte 90°, Knie 90°), Fuß hängt
# locker, Standfuß flach; Gegenarm vor, Hand auf Brusthöhe. 3–6 s Laufen am Platz (Doppelschritt 0,58 s = 14 Bilder):
# Knie bis Hüfte 70°, Standfuß auf dem Ballen, kurzer Flug mit Füßen 4 cm hoch.
def mj_poses():
    P = {}
    for sd in 'RL':
        o = _o(sd)
        P['U' + sd] = gs_pose(0.0, 0.95, 0.0, {o: ('g', 0.0, 0.0, 0.0), sd: ('t', 90.0, 90.0, -20.0)},
                              {o: (30.0, 90.0), sd: (-30.0, 90.0)}, head=0.0)
        P['W' + sd] = gs_pose(0.0, 0.94, 0.0, {o: ('g', 0.0, 0.0, 0.0), sd: ('g', 0.0, 0.02, 0.0)},
                              {o: (0.0, 90.0), sd: (0.0, 90.0)}, head=0.0)
        P['RU' + sd] = gs_pose(0.0, 0.975, 3.0, {o: ('g', 0.0, 0.06, 0.0), sd: ('t', 70.0, 95.0, -10.0)},
                               {o: (45.0, 90.0), sd: (-40.0, 90.0)}, head=0.0)
        P['RF' + sd] = gs_pose(0.0, 0.985, 3.0, {o: ('t', 8.0, 22.0, -25.0), sd: ('t', 20.0, 30.0, -20.0)},
                               {o: (10.0, 90.0), sd: (-10.0, 90.0)}, head=0.0)
    return P


_MJ = mj_poses()
_MJ_SEQ = [['WR', 'UR', 6], ['UR', 'WL', 6], ['WL', 'UL', 6], ['UL', 'WR', 6]] * 3
_MJ_SEQ += [['WR', 'RUR', 3]] + [['RUR', 'RFR', 3], ['RFR', 'RUL', 4], ['RUL', 'RFL', 3], ['RFL', 'RUR', 4]] * 4 + \
    [['RUR', 'RFR', 3], ['RFR', 'RUL', 4], ['RUL', 'RFL', 3], ['RFL', 'WR', 4]]
mv('ex-march-or-jog-in-place', _MJ,
   ('Stand hüftbreit, aufrecht, Ellbogen 90°.',
    {'UR': 'Marsch: rechtes Knie bis Oberschenkel waagerecht (Hüfte 90°, Knie 90°, Knie 95 cm hoch), Fuß hängt locker; '
           'linker Arm vor, Hand auf Brusthöhe.',
     'WR': 'Rechter Fuß setzt auf dem Ballen und dann flach auf derselben Stelle auf.',
     'RUR': 'Laufen am Platz: rechtes Knie bis Hüfte 70°, linker Ballen am Boden; Arme schneller.',
     'RFR': 'Kurzer Flug, Füße 4–6 cm hoch.'},
    'Rumpf aufrecht; Becken bleibt am Platz.',
    'Marsch: Standfuß flach; Lauf: Landung auf den Ballen.'),
   _MJ_SEQ,
   {'cam': [-3.4, -1.2, 1.00], 'target': [0.0, -0.1, 0.95], 'lens': 32},
   soll={'UR': {'huefteR': (90, 3), 'knieR': (90, 2)}, 'RUR': {'huefteR': (70, 4)}})


# ---------- #2174 Bergsteiger ----------
# Hoher Stütz wie #2026 (Hände am selben Platz), Becken leicht gehoben (pike 30°/20°: Hüftgelenk 54 statt 44 cm,
# Schultern 58): erst so geht das Knie mit Hüfte 110° und Knie 120° über dem Boden unter die Brust; der Ballen tippt
# 63 cm hinter den Händen. Wechsel mit kleinem Sprung (beide Beine auf halbem Weg in der Luft).
MC_PIKE = (30.0, 20.0)


def leg_rel(p, sd, flex, knee, foot):
    """Bein über Winkel zum Rumpf (Seitenebene): Hüfte flex gebeugt (0 = in Verlängerung des Rumpfs), Knie knee."""
    sh = [(joint(p, 'upperarmL')[i] + joint(p, 'upperarmR')[i]) / 2 for i in range(3)]
    hp = [(joint(p, 'thighL')[i] + joint(p, 'thighR')[i]) / 2 for i in range(3)]
    t = math.atan2(sh[2] - hp[2], -(sh[1] - hp[1]))          # Rumpf in (vorn, hoch)
    th = t + math.pi + math.radians(flex)
    sn = th - math.radians(knee)
    p = dict(p)
    p['thigh' + sd] = dir_to('thigh' + sd, [0.0, -math.cos(th), math.sin(th)])
    p['shin' + sd] = dir_to('shin' + sd, [0.0, -math.cos(sn), math.sin(sn)])
    p['foot' + sd] = dir_to('foot' + sd, foot)
    return p


def mc_drive(alpha, h, sd=None):
    """Hoher Stütz mit leicht gehobenem Becken (pike alpha, h), Hände am Platz des hohen Stützes, Bein sd vorn."""
    import ablauf_anti_extension as A
    import messung
    q = messung.winkel(bp_plank(), ROOT0)[1]['griffR']
    p = A.hands_flat(A.pike(alpha, h, head=90 - alpha + 12))
    g = messung.winkel(p, ROOT0)[1]['griffR']
    p = shift(p, (0.0, (g[1] - q[1]) / 100.0, 0.0))
    return leg_rel(p, sd, 110.0, 120.0, [0.0, -0.8, -0.6]) if sd else p


def mc_poses():
    X = mc_drive(*MC_PIKE)
    for sd in 'LR':
        X = leg_rel(X, sd, 55.0, 70.0, [0.0, 0.6, -0.8])
    return {'R': mc_drive(*MC_PIKE, 'R'), 'L': mc_drive(*MC_PIKE, 'L'), 'X': X}


_MC = mc_poses()
mv('ex-mountainclimber', _MC,
   ('Hoher Stütz, Füße hüftbreit auf den Ballen, Hände flach unter den Schultern; Becken leicht gehoben (54 cm).',
    {'R': 'Rechtes Knie unter der Brust (Hüfte 110°, Knie 120°), Ballen tippt 63 cm hinter den Händen; linkes Bein '
          'gestreckt hinten auf dem Ballen.',
     'X': 'Wechsel mit kleinem Sprung: beide Beine auf halbem Weg in der Luft.',
     'L': 'Linkes Knie unter der Brust, rechtes Bein hinten.'},
    'Hände, Schultern über den Händen, Becken ±3 cm.',
    'Hände flach am Boden; Ballen tippen nur auf.'),
   [['R', 'X', 4], ['X', 'L', 4], ['L', 'X', 4], ['X', 'R', 5]] * 6,
   {'cam': [-3.2, 0.25, 0.90], 'target': [0.0, 0.25, 0.40], 'lens': 32},
   soll={'R': {'huefteR': (110, 2), 'knieR': (120, 2), 'becken': (None, None, 54)}})



# ---------- #2175 Radfahren draußen ----------
# Wie #2155; Kopf gehoben (Blick 15 m voraus), Kurbelumdrehung 0,7 s (17 Bilder), 22 km/h: Fahrbahn 4,28 m je
# Umdrehung (Striche alle 1,07 m, damit die Schleife nahtlos schließt).
OC_RD = (1.07, 9)
_OC = {'A%d' % k: bi_pose(k, head=0.0, road=4.28 / 8, rd=OC_RD) for k in range(8)}
mv('ex-outdoor-cycling', _OC,
   ('Wie Radfahren: Sitz auf dem Fahrrad, Hände an den Lenkergriffen, Rumpf 35° vor; Kopf gehoben, Blick 15 m voraus.',
    {'A0': 'Rechte Kurbel oben: Knie 108°, Hüfte 102°.',
     'A4': 'Rechte Kurbel unten: Knie 23°.'},
    'Oberkörper, Becken, Kopf; das Fahrrad bleibt in der Ansicht, die Fahrbahn läuft mit 22 km/h durch.',
    'Becken auf dem Sattel, Füße auf den Pedalen, Räder auf dem Boden.'),
   ab_seq('A', [2, 2, 2, 2, 2, 2, 2, 3], 8),
   {'cam': [-3.6, -0.05, 1.10], 'target': [0.0, -0.05, 0.75], 'lens': 30},
   props=bi_props(OC_RD[1]),
   soll={'A0': {'knieR': (108, 3), 'huefteR': (102, 3)}, 'A4': {'knieR': (23, 3)}})



# ---------- #2176 Laufen draußen ----------
# 11 km/h, Schritt 105 cm, Doppelschritt 0,67 s (16 Bilder: Stütz 5, Flug 3); Aufsatz 12 cm vor dem Becken (Knie 18°), Stütz bis Knie 42°, Abdruck mit 8°; Ferse hinten bis 55 cm (Knie 115°), Knie vor bis Hüfte 45°.
OR = dict(JG, lean=6.0, step=1.05, td=0.12, to_heel=0.18, frames=(2, 3, 1, 2), knees=(18.0, 42.0, 8.0), hip_sw=45.0, sw_knee=115.0,
          arm_front=15.0, marks=(10, 1.05, -0.45, 0.0, 3.3))
_OR, _OR_SEQ = rn_poses(OR, 6)
mv('ex-outdoor-running', _OR,
   ('Rumpf 6° vor, Ellbogen 90°; die Ansicht läuft mit (11 km/h, Schritt 105 cm).',
    {'tR0': 'Aufsatz rechts auf dem Mittelfuß 12 cm vor dem Becken, Knie 18°.',
     'mR0': 'Stütz: Knie federt auf 42°; linke Ferse hinten 55 cm hoch.',
     'oR0': 'Abdruck, Knie 8°; linkes Knie vor bis Hüfte 45°; rechte Hand vorn 125 cm hoch.',
     'fR0': 'Flug: beide Füße über dem Boden.'},
    'Kopf; Schultern locker.',
    'Fuß am Boden im Stütz; Flugphase zwischen den Schritten.'),
   _OR_SEQ,
   {'cam': [-4.0, 0.0, 1.00], 'target': [0.0, 0.0, 0.85], 'lens': 32},
   props=uw_marks(OR),
   soll={'tR0': {'knieR': (18, 2)}, 'mR0': {'knieR': (42, 2)}, 'oR0': {'huefteL': (45, 3)}})



# ---------- #2182 Laufen am Laufband ----------
# Wie Laufen im Freien (#2176) auf dem Laufband (11 km/h, 0 %); Becken 55 cm hinter der Konsole wie beim Joggen am Band.
# Im Stütz (5 Bilder, 0,21 s) gleitet der Fuß mit dem Band 64 cm zurück.
RT = dict(OR, base=0.20, marks=(5, 0.60, -0.20, JT_FRONT + 0.75, 0.62))
_RT, _RT_SEQ = rn_poses(RT, 6)
mv('ex-run-treadmill', _RT,
   ('Laufband 11 km/h, 0 % Steigung; Becken 55 cm hinter der Konsole, Rumpf 6° vor, Ellbogen 90°.',
    {'tR0': 'Aufsatz rechts auf dem Mittelfuß 12 cm vor dem Becken, Knie 18°.',
     'mR0': 'Stütz: Knie federt auf 42°; linke Ferse hinten 55 cm hoch.',
     'oR0': 'Abdruck, Knie 8°; der Fuß ist mit dem Band 64 cm zurückgeglitten; linkes Knie vor bis Hüfte 45°.',
     'fR0': 'Flug: beide Füße über dem Band.'},
    'Lage auf dem Band; Hände berühren die Handläufe nicht.',
    'Nur Fußkontakt mit dem Band.'),
   _RT_SEQ,
   {'cam': [-4.6, 0.10, 1.20], 'target': [0.0, 0.10, 0.95], 'lens': 36},
   props=__import__('geraete').laufband(JT_FRONT) + uw_marks(RT, '#3A3E48'),
   soll={'tR0': {'knieR': (18, 2)}, 'mR0': {'knieR': (42, 2)}, 'oR0': {'huefteL': (45, 3)}})


# ---------- #2183 Laufen auf dem Laufband mit 1 % ----------
RS_SL = math.degrees(math.atan(0.01))
RS = dict(RT, sl=RS_SL, base=0.20 + (JT_FRONT + 1.50) * 0.01)
_RS, _RS_SEQ = rn_poses(RS, 6)
mv('ex-running-treadmill', _RS,
   ('Laufband 11 km/h, 1 % Steigung (Vorderende 1,5 cm höher); Becken 55 cm hinter der Konsole, Rumpf 6° vor, '
    'Ellbogen 90°.',
    {'tR0': 'Aufsatz rechts auf dem Mittelfuß 12 cm vor dem Becken, Knie 18°.',
     'mR0': 'Stütz: Knie federt auf 42°; linke Ferse hinten 55 cm hoch.',
     'oR0': 'Abdruck, Knie 8°; der Fuß gleitet mit dem Band zurück; linkes Knie vor bis Hüfte 45°.',
     'fR0': 'Flug: beide Füße über dem Band.'},
    'Lage auf dem Band; Hände berühren die Handläufe nicht.',
    'Nur Fußkontakt mit dem Band.'),
   _RS_SEQ,
   {'cam': [-4.6, 0.10, 1.20], 'target': [0.0, 0.10, 0.95], 'lens': 36},
   props=__import__('geraete').laufband(JT_FRONT, steigung=RS_SL) + uw_marks(RS, '#3A3E48'),
   soll={'tR0': {'knieR': (18, 2)}, 'mR0': {'knieR': (42, 2)}, 'oR0': {'huefteL': (45, 3)}})

# ---------- #2177 Liegeergometer ----------
# Liegeergometer (#1890): Sitzoberseite 50 cm, Lehne 30° zurück, Tretlager 45 cm hoch, 80 cm vor dem Sitz; Kurbel
# 17 cm. Becken hinten im Sitz (Hüftgelenk 9 cm über der Sitzfläche), Rücken an der Lehne; Ballen auf den Pedalen,
# Fuß senkrecht zum Schienbein; Hände an den Griffen neben dem Sitz. Knie am weitesten Punkt 20°.
RB_SEAT = (0.0, 0.50)
RB_BB = (-0.80, 0.45)
RB_LEAN = -30.0
RB_HIP = (0.0, 0.59)           # Knie 20° am weitesten Punkt, 106° am nächsten
RB_GRIP_Y = 0.02


def rb_pose(phi, hip=RB_HIP):
    from ablauf_carry import _blen, arm_exact
    fl = _blen('footR')
    p = body((0.0, hip[0], hip[1]), RB_LEAN, head=-20.0)
    for sd, sx, ph in (('R', -1, phi), ('L', 1, phi + 180)):
        a = math.radians(ph)
        y, z = RB_BB[0] - 0.17 * math.sin(a), RB_BB[1] + 0.17 * math.cos(a)
        f = [0.0, -math.cos(math.radians(35.0)), math.sin(math.radians(35.0))]     # Fuß zeigt 35° nach oben
        n = [0.0, f[2], -f[1]]
        n = [0.0, -n[1], -n[2]] if n[2] < 0 else n
        ank = [sx * 0.15, y + 0.045 * n[1] - f[1] * fl, z + 0.045 * n[2] - f[2] * fl]
        p = ankle_to(p, sd, ank, pole=(sx * 0.1, 0.0, 1.0))
        p['foot' + sd] = dir_to('foot' + sd, f)
        p['P%sx' % sd], p['P%sy' % sd], p['P%sz' % sd] = sx * 0.13, y, z
        p['Q%sx' % sd], p['Q%sy' % sd], p['Q%sz' % sd] = sx * 0.20, y, z
        p['K%sx' % sd], p['K%sy' % sd], p['K%sz' % sd] = sx * 0.10, y, z
        p = arm_exact(p, sd, [sx * 0.25, RB_GRIP_Y, RB_SEAT[1] - 0.05], [sx * 1.0, 0.3, 0.0])
    return p



_RB = {'A%d' % k: rb_pose(45.0 * k) for k in range(8)}
mv('ex-recumbent-bike', _RB,
   ('Liegeergometer: Rücken an der Lehne (30° zurück), Becken hinten im Sitz; Hände an den Griffen neben dem Sitz; '
    'Ballen auf den Pedalen.',
    {'A2': 'Rechte Kurbel vorn: rechtes Bein gestreckt bis Knie 20°, Hüfte 58°.',
     'A6': 'Rechte Kurbel hinten: Knie 106°, Hüfte 88°.'},
    'Rücken an der Lehne, Becken, Hände an den Griffen.',
    'Becken im Sitz, Füße auf den Pedalen.'),
   ab_seq('A', [2, 2, 3, 2, 2, 3, 2, 3], 7),
   {'cam': [-3.6, -0.30, 1.00], 'target': [0.0, -0.30, 0.65], 'lens': 32},
   props=__import__('geraete').liegeergometer(RB_SEAT, 30.0, RB_BB, RB_GRIP_Y) + crank_props(RB_BB),
   soll={'A2': {'knieR': (20, 3), 'huefteR': (58, 3)}, 'A6': {'knieR': (106, 3)}})


# ---------- Rudergerät (#2178–#2180) ----------
# Rudergerät (#1890): Sitzoberseite 35 cm (Hüftgelenke 9 cm darüber), Sprunggelenke fest in den Fußbrettern. Auslage:
# Knie 120°, Schienbeine senkrecht (Sprunggelenk 39 cm vor der Hüfte, 26 cm hoch), Rumpf 30° vor, Arme gestreckt, Griff
# 55 cm hoch. Endzug: Beine fast gestreckt (Knie 5°: der Sitz rollt 43 cm, weiter reicht das Bein nicht), Rumpf 20°
# zurück, Griff am unteren Brustkorb. Der Griff läuft auf einer Geraden.
RW_HZ = 0.44
RW_ANK = (-0.3889, 0.2625)
RW_GX = 0.22
RW_LEAN = (30.0, -20.0)


def rw_body(hy, lean, knee=None):
    p = body((0.0, hy, RW_HZ), lean, head=lean * 0.4)
    f = [0.0, -math.cos(math.radians(55.0)), math.sin(math.radians(55.0))]     # Fuß im Brett, Spitze 55° hoch
    for sd, sx in (('L', 1), ('R', -1)):
        p = ankle_to(p, sd, [sx * 0.10, RW_ANK[0], RW_ANK[1]], pole=(sx * 0.1, -0.3, 1.0))
        p['foot' + sd] = dir_to('foot' + sd, f)
    p['SEATx'], p['SEATy'], p['SEATz'] = 0.0, hy + 0.03, RW_HZ - 0.09
    return p


def rw_hip_for_knee(knee):
    import messung
    from ablauf_sprint import _bisect
    return _bisect(lambda y: messung.winkel(rw_body(y, 0.0), ROOT0)[0]['knieR'] - knee, 0.0, 0.50)


def _rw_handle(p, h):
    from ablauf_carry import arm_exact
    for sd, sx in (('L', 1), ('R', -1)):
        p = arm_exact(p, sd, [sx * RW_GX, h[0], h[1]], [sx * 0.5, 1.0, -0.2])
    p['HDLx'], p['HDLy'], p['HDLz'] = 0.275, h[0], h[1]
    p['HDRx'], p['HDRy'], p['HDRz'] = -0.275, h[0], h[1]
    p['HDL2x'], p['HDL2y'], p['HDL2z'] = 0.15, h[0], h[1]
    p['HDR2x'], p['HDR2y'], p['HDR2z'] = -0.15, h[0], h[1]
    p['HDMx'], p['HDMy'], p['HDMz'] = 0.0, h[0], h[1]
    return p


def rw_reach(p, line):
    """Gestreckte Arme: Griff auf der Geraden line = (Auslage, Endzug), so weit vorn, wie die Arme reichen."""
    from ablauf_carry import _arm_len
    from ablauf_sprint import _bisect
    sh = joint(p, 'upperarmR')
    L = _arm_len('R') - 1e-4
    (y0, z0), (y1, z1) = line
    at = lambda t: (y0 + (y1 - y0) * t, z0 + (z1 - z0) * t)

    def d(t):
        y, z = at(t)
        return math.sqrt((-RW_GX - sh[0]) ** 2 + (y - sh[1]) ** 2 + (z - sh[2]) ** 2) - L
    return _rw_handle(p, at(_bisect(lambda t: -d(t), -0.5, 1.0)))


def rw_poses():
    import messung
    from ablauf_carry import _arm_len
    y_end = rw_hip_for_knee(5.0)
    # Auslage: Griff 55 cm hoch, gestreckte Arme
    C = rw_body(0.0, RW_LEAN[0])
    sh = joint(C, 'upperarmR')
    L = _arm_len('R') - 1e-4
    dz = 0.55 - sh[2]
    cy = sh[1] - math.sqrt(L * L - dz * dz - (RW_GX - abs(sh[0])) ** 2)
    F = rw_body(y_end, RW_LEAN[1])
    sf = joint(F, 'upperarmR')
    fin = (sf[1] - 0.24, sf[2] - 0.20)                 # unterer Brustkorb, Griff knapp davor
    line = ((cy, 0.55), fin)
    P = {'C': _rw_handle(C, (cy, 0.55))}
    P['D'] = rw_reach(rw_body(y_end, RW_LEAN[0]), line)                 # Beine gestreckt, Rumpf noch vor
    P['B'] = rw_reach(rw_body(y_end, RW_LEAN[1]), line)                 # Rumpf zurück, Arme gestreckt
    P['F'] = _rw_handle(F, fin)                                         # Arme gebeugt
    P['A'] = rw_reach(rw_body(y_end, 0.0), line)                        # Rückweg: Arme gestreckt, Rumpf aufrecht
    P['V'] = rw_reach(rw_body(y_end, RW_LEAN[0]), line)                 # Rumpf vor, dann Knie beugen
    P['K'] = rw_reach(rw_body(y_end * 0.5, RW_LEAN[0]), line)           # Sitz auf halbem Weg nach vorn
    return P, line, y_end


_RW, _RW_LINE, _RW_END = rw_poses()


def rw_stroke(drive, back):
    """Ein Schlag: drive = Bilder (Beine, Rumpf, Arme), back = Bilder (Arme vor, Rumpf vor, Sitz halb, Sitz vorn)."""
    return [['C', 'D', drive[0]], ['D', 'B', drive[1]], ['B', 'F', drive[2]],
            ['F', 'A', back[0]], ['A', 'V', back[1]], ['V', 'K', back[2]], ['K', 'C', back[3]]]


def rw_props():
    import geraete as G
    return G.rudergeraet(RW_ANK[0], 1.20, rad=(-1.05, 0.50))


RW_SPEC = {'C': 'Auslage: Knie 120°, Schienbeine senkrecht, Rumpf 30° vor, Arme gestreckt; Griff 55 cm hoch, 26 cm vor den '
                'Fußspitzen (die Arme gehen außen an den Knien vorbei).',
           'D': 'Beine gestreckt: der Sitz ist 43 cm zurückgerollt; Rumpf und Arme unverändert.',
           'B': 'Rumpf schwingt auf 20° zurück.',
           'F': 'Endzug: Ellbogen nah am Körper gebeugt, Griff am unteren Brustkorb (73 cm hoch).',
           'K': 'Rückweg: Arme gestreckt, Rumpf vor, Sitz rollt nach vorn.'}


# ---------- #2178 Rudergerät-Intervalle ----------
mv('ex-rowing-machine-intervals', dict(_RW),
   ('Rudergerät (Rollsitz 35 cm, Fußbretter 30°), Füße in den Schlaufen; Auslage wie beim Rudergerät.',
    dict(RW_SPEC, C='Ruhiger Schlag 2,7 s (22/min), danach zwei schnelle zu 1,65 s (36/min) mit kräftigem Durchzug '
                    '(0,6 s). ' + RW_SPEC['C']),
    'Rücken gerade, Handgelenke gerade; Füße in den Schlaufen.',
    'Becken auf dem Rollsitz, Füße auf den Brettern.'),
   rw_stroke((10, 5, 5), (10, 10, 13, 11)) + rw_stroke((7, 3, 4), (5, 5, 9, 7)) * 2,
   {'cam': [-3.6, 0.0, 1.10], 'target': [0.0, -0.05, 0.55], 'lens': 30},
   props=rw_props(),
   soll={'C': {'knieR': (120, 3), 'rumpf': (30, 2), 'griffR': (None, None, 55)},
         'F': {'rumpf': (-20, 2), 'griffR': (None, None, 73)}})


# ---------- #2179 Rudergerät ----------
# Ein Schlag 2,5 s (60 Bilder), Verhältnis 1 : 2: Beine 0,0–0,4 s, Rumpf 0,4–0,6 s, Arme 0,6–0,8 s, Rückweg 0,8–2,5 s.
mv('ex-rowing-machine', dict(_RW),
   ('Rudergerät (Rollsitz 35 cm, Fußbretter 30°), Füße in den Schlaufen; Auslage.',
    RW_SPEC,
    'Rücken gerade, Handgelenke gerade; Füße in den Schlaufen.',
    'Becken auf dem Rollsitz, Füße auf den Brettern.'),
   rw_stroke((10, 5, 5), (8, 8, 13, 11)) * 2,
   {'cam': [-3.6, 0.0, 1.10], 'target': [0.0, -0.05, 0.55], 'lens': 30},
   props=rw_props(),
   soll={'C': {'knieR': (120, 3), 'rumpf': (30, 2), 'griffR': (None, None, 55)},
         'F': {'rumpf': (-20, 2), 'griffR': (None, None, 73)}})


# ---------- #2180 Rudern (stationär) ----------
same_as('ex-rowing-stationary', 'ex-rowing-machine')



def rn_chain(parts, marks):
    """Laufabschnitte nacheinander: parts = [(Name, Konfiguration, Doppelschritte)], gemeinsame Bodenstriche marks."""
    P, names = {}, []
    y0 = 0.0
    for nm0, c, n in parts:
        c = dict(c, marks=marks)
        v = c['step'] / sum(c['frames'])
        for k in range(n):
            for sd in ('R', 'L'):
                for nm, f, fr, fn in rn_half(c):
                    key = '%s%s%s%d' % (nm0, nm, sd, k)
                    P[key] = uw_follow(c, fn(y0 - v * fr, y0, sd))
                    names.append((key, f))
                y0 -= c['step']
    seq = [[a_, names[(i + 1) % len(names)][0], f] for i, (a_, f) in enumerate(names)]
    return P, seq, -y0


# ---------- #2181 Lauf-Intervalltraining ----------
# 0–2,2 s Traben wie #2169 (drei Doppelschritte zu 0,75 s), Antritt (ein Doppelschritt, Rumpf 9°), dann schnell:
# Doppelschritt 0,58 s (14 Bilder), Schritt 140 cm; Aufsatz auf dem Vorfuß 20 cm vor dem Becken; Knie vorn bis Hüfte
# 70°, Ferse hinten unter das Gesäß (Knie 130°); Hand vorn bis Kinnhöhe, hinten hinter die Hüfte.
RI_FAST = dict(JG, lean=12.0, step=1.40, td=0.20, td_heel=0.07, frames=(2, 2, 1, 2), knees=(20.0, 45.0, 8.0),
               hip_sw=70.0, sw_knee=130.0, to_heel=0.20, arm_front=55.0, arm_back=-55.0, fly=0.98)
RI_MID = dict(JG, lean=9.0, step=1.10, td=0.15, frames=(2, 2, 2, 2), knees=(18.0, 42.0, 8.0), hip_sw=55.0,
              sw_knee=115.0, to_heel=0.15, arm_front=30.0, arm_back=-45.0)
RI_MARKS = (10, 0.9, -0.45, 0.0, 3.3)
_RI, _RI_SEQ, _RI_WAY = rn_chain([('T', JG, 3), ('A', RI_MID, 1), ('S', RI_FAST, 5)], RI_MARKS)
mv('ex-run-interval-training', _RI,
   ('Traben wie Joggen; die Ansicht läuft mit.',
    {'TtR0': 'Traben (Doppelschritt 0,75 s): Aufsatz auf dem Mittelfuß, Knie vorn bis Hüfte 40°.',
     'AtR0': 'Antritt: Rumpf 9° vor, Schritte schneller.',
     'SoR0': 'Schnell (Doppelschritt 0,58 s): Rumpf 12° vor, Knie vorn bis Hüfte 70° (Knie 76 cm hoch), Hand vorn bis '
             'Kinnhöhe (155 cm), hinten hinter der Hüfte.',
     'SmR0': 'Ferse hinten unter dem Gesäß (Knie 130°); Aufsatz auf dem Vorfuß 20 cm vor dem Becken.'},
    'Kopf; Schultern locker.',
    'Fuß am Boden im Stütz; Flugphase zwischen den Schritten.'),
   _RI_SEQ,
   {'cam': [-4.0, 0.0, 1.00], 'target': [0.0, 0.0, 0.85], 'lens': 32},
   props=uw_marks(dict(marks=RI_MARKS)),
   soll={'SoR0': {'huefteL': (70, 3)}, 'SmR0': {'knieL': (130, 3)}, 'TmR0': {'knieR': (40, 2)}})


# ---------- #2184 Inlineskaten ----------
# Inlineskates (#1890): Sohle 10 cm über dem Boden, 4 Rollen Ø 8 cm in einer Reihe, Schiene 30 cm. Rumpf 40° vor,
# Gleitbein Knie 50–55°, Hüfte 60° (Becken 93–95 cm). Doppelschritt 1,58 s (38 Bilder): Abdruck rechts 0,5 s
# (12 Bilder) schräg nach hinten außen, bis das Knie fast gestreckt ist (8°): mit Knie 55° am Gleitbein reicht das Bein
# 35 cm, der Skate endet 34 cm seitlich vom Becken; Zurückholen 0,29 s (7 Bilder, Skate 5 cm hoch). Becken ±15 cm
# über das Gleitbein. Fahrt 2,5 m/s (2 m je Hälfte); die Ansicht läuft mit.
SK_LEAN, SK_UP = 40.0, 0.10
SK_HZ = (0.9507, 0.9291, 0.94)          # Becken: Grundstellung, Abdruck, Zurückholen (Newton: Knie 50°/55°, Hüfte 60°)
SK_GY = (0.0555, 0.0786)                # Gleitskate hinter dem Becken (Grundstellung, Abdruck)
SK_PUSH = 0.352                         # Abdruckweg schräg (45°)
SK_SWAY = 0.15
SK_FRAMES = (12, 4, 3)
SK_WAY = 2.0


def sk_pose(hz, legs, lean=SK_LEAN):
    """legs = {Seite: (x seitlich vom Becken (außen +), y hinter dem Becken, Sohle über dem Boden, Spitze außen °)}."""
    return gs_pose(0.0, hz, lean, {sd: ('g', y, 0.0, up, 0.0, x, out) for sd, (x, y, up, out) in legs.items()},
                   head=lean * 0.7)


def sk_arms(p, fwd):
    """Arme gegengleich: fwd = Seite, deren Arm vorn innen ist (None = beide hängen)."""
    from ablauf_carry import arm_exact
    for sd, sx in (('L', 1), ('R', -1)):
        S = joint(p, 'upperarm' + sd)
        if fwd is None:
            t, pole = [S[0] + sx * 0.06, S[1] - 0.05, S[2] - 0.58], (sx * 0.3, 1.0, 0.0)
        elif sd == fwd:
            t, pole = [S[0] - sx * 0.20, S[1] - 0.40, S[2] - 0.33], (sx * 0.5, 0.3, -1.0)
        else:
            t, pole = [S[0] + sx * 0.08, S[1] + 0.50, S[2] - 0.10], (sx * 0.2, -0.3, -1.0)
        p = arm_exact(p, sd, t, [pole[i] + S[i] for i in range(3)])
    return p


def sk_skates(p):
    """Skates aus Sprunggelenk und Fußrichtung: Schiene SKxa–SKxb, Rollen SKxw<i>a/b, Schuh SKxs–SKxf und Schaft SKxs–SKxt."""
    from lib import fk
    F = fk(p, ROOT0)
    q = dict(p)
    for sd in ('L', 'R'):
        a, e = F['foot' + sd]
        h = [e[0] - a[0], e[1] - a[1]]
        n = math.hypot(*h)
        h = [h[0] / n, h[1] / n]
        lat = [-h[1], h[0]]
        z0 = a[2] - LG_ANK - SK_UP + 0.04             # Rollenmitte (Rollen am Boden, wenn die Sohle 10 cm hoch ist)
        pts = {'a': (-0.08, z0 + 0.035), 'b': (0.20, z0 + 0.035), 's': (-0.05, a[2] - 0.05),
               'f': (0.16, a[2] - 0.06)}
        for k, (u, z) in pts.items():
            q.update({'SK%s%sx' % (sd, k): a[0] + h[0] * u, 'SK%s%sy' % (sd, k): a[1] + h[1] * u, 'SK%s%sz' % (sd, k): z})
        q.update({'SK%stx' % sd: a[0], 'SK%sty' % sd: a[1], 'SK%stz' % sd: a[2] + 0.09})
        for i in range(4):
            u = -0.06 + i * 0.08
            for k, sg in (('a', -1), ('b', 1)):
                q.update({'SK%sw%d%sx' % (sd, i, k): a[0] + h[0] * u + lat[0] * 0.012 * sg,
                          'SK%sw%d%sy' % (sd, i, k): a[1] + h[1] * u + lat[1] * 0.012 * sg,
                          'SK%sw%d%sz' % (sd, i, k): z0})
    return q


def sk_props():
    import geraete as G
    out = floor_marks()
    for sd in ('L', 'R'):
        out.append(G.rohr('p:SK%sa' % sd, 'p:SK%sb' % sd, 0.012, '#9AA3B2', 0.6))
        out.append(G.rohr('p:SK%ss' % sd, 'p:SK%st' % sd, 0.055, '#3A3F4A'))
        out.append(G.rohr('p:SK%ss' % sd, 'p:SK%sf' % sd, 0.05, '#3A3F4A'))
        out += [G.rohr('p:SK%sw%da' % (sd, i), 'p:SK%sw%db' % (sd, i), 0.04, '#5BC8F0') for i in range(4)]
    return out


def sk_half(side, y):
    """Abdruck mit side; Posen Grundstellung (0), Abdruckende (P), Zurückholen (Q)."""
    gl = _o(side)
    sg = 1 if gl == 'L' else -1                 # Becken wandert zur Gleitseite (+x = links)
    c = math.sqrt(0.5)
    base = sk_pose(SK_HZ[0], {'L': (0.09, SK_GY[0], SK_UP, 10.0), 'R': (0.09, SK_GY[0], SK_UP, 10.0)})
    push = sk_pose(SK_HZ[1], {gl: (0.0, SK_GY[1], SK_UP, 10.0),
                              side: (0.09 + SK_PUSH * c, SK_GY[0] + SK_PUSH * c, SK_UP, 40.0)})
    back = sk_pose(SK_HZ[2], {gl: (0.08, SK_GY[1], SK_UP, 10.0), side: (0.15, 0.10, SK_UP + 0.05, 15.0)})
    out = []
    for nm, q, fwd, dx, fr, dy in (('G', base, None, 0.0, 0.0, 0.0), ('P', push, side, SK_SWAY, 12, 12),
                                   ('Q', back, None, 0.07, 16, 16)):
        q = sk_arms(shift(q, (sg * dx, -(y + SK_WAY * dy / 19.0), 0.0)), fwd)
        out.append((nm, q))
    return out


def sk_poses(n=3):
    P, names = {}, []
    y = 0.0
    for k in range(n):
        for side in ('R', 'L'):
            for (nm, q), f in zip(sk_half(side, y), SK_FRAMES):
                key = '%s%s%d' % (nm, side, k)
                P[key] = sk_skates(follow(q))
                names.append((key, f))
            y += SK_WAY
    seq = [[a, names[(i + 1) % len(names)][0], f] for i, (a, f) in enumerate(names)]
    return P, seq


_SK, _SK_SEQ = sk_poses(3)
mv('ex-skating', _SK,
   ('Inlineskates (Sohle 10 cm hoch); hüftbreit gleitend, Knie 50°, Hüfte 60°, Rumpf 40° vor; die Ansicht fährt mit '
    '(2,5 m/s).',
    {'GR0': 'Beide Skates unter dem Körper, Arme hängen.',
     'PR0': 'Abdruck rechts schräg nach hinten außen bis Knie 8°; Gewicht auf links (Knie 55°), Becken 15 cm über das '
            'linke Gleitbein; rechter Arm vorn innen, linker hinten.',
     'QR0': 'Rechter Skate 5 cm hoch zurück unter die Hüfte.'},
    'Kniebeugung des Gleitbeins, Rumpfneigung.',
    'Rollen des Abdruckskates bleiben am Boden; Gleitskate rollt.'),
   _SK_SEQ,
   {'cam': [0.8, 4.4, 1.50], 'target': [0.0, 0.0, 0.65], 'lens': 38},
   props=sk_props(),
   soll={'PR0': {'knieL': (55, 2), 'huefteL': (60, 2), 'knieR': (8, 3)}, 'GR0': {'knieL': (50, 2), 'huefteL': (60, 2)}})


# ---------- #2185/#2186 Ski-Ergometer ----------
# Ski-Ergometer (#1890): Turmvorderseite 40 cm vor den Sprunggelenken, Seilrollen 202 cm hoch, 40 cm auseinander.
# Ausholen: Knie 10°, Becken über den Füßen, Arme vor-hoch (Schulter 150°, Ellbogen 15°), Hände 192 cm hoch, 30 cm vor
# dem Kopf. Zug: Hüfte 50°, Knie 35°; damit das Becken wie beschrieben zurückgeht (13 cm), neigt sich der Rumpf 26° vor
# (mit 45° stünde das Becken 16 cm vor den Füßen). Arme fast gestreckt (Ellbogen 15°) bis neben die Oberschenkel.
SE_FRONT = -0.40
SE_ROLLE = 2.02


def se_body(hy, hz, lean):
    return gs_pose(hy, hz, lean, {'L': ('g', 0.0, 0.0, 0.0, 0.0, 0.11, 5.0), 'R': ('g', 0.0, 0.0, 0.0, 0.0, 0.11, 5.0)},
                   head=lean * 0.6)


def se_hands(p, hand):
    """hand(S, sx, p) -> Griffmitte (Welt); Ellbogen nach außen hinten; Seilpunkte SE<x>a/b."""
    from ablauf_carry import arm_exact
    q = dict(p)
    for sd, sx in (('L', 1), ('R', -1)):
        S = joint(q, 'upperarm' + sd)
        t = hand(S, sx, q)
        q = arm_exact(q, sd, t, [S[0] + sx * 0.6, S[1] + 0.5, S[2] - 0.3])
        r = [sx * 0.20, SE_FRONT + 0.03, SE_ROLLE]
        u = [r[i] - t[i] for i in range(3)]
        n = math.sqrt(sum(v * v for v in u))
        u = [v / n for v in u]
        q.update({'SE%sa%s' % (sd, c): t[i] - 0.05 * u[i] for i, c in enumerate('xyz')})
        q.update({'SE%sb%s' % (sd, c): t[i] + 0.07 * u[i] for i, c in enumerate('xyz')})
    return q


def se_up(S, sx, p):
    """Ausholen: Schulter 150° gebeugt, Ellbogen 15°."""
    a = math.radians(150.0)
    L = 0.602
    return [S[0] - sx * 0.04, S[1] - L * math.sin(a), S[2] - L * math.cos(a)]


def se_down(back):
    """Hände neben den Oberschenkeln, back m hinter dem Hüftgelenk, Arm mit Ellbogen 15°."""
    def f(S, sx, p):
        H = joint(p, 'thigh' + ('L' if sx > 0 else 'R'))
        x, y = S[0] + sx * 0.08, H[1] + back
        L = 0.602
        return [x, y, S[2] - math.sqrt(max(L * L - (x - S[0]) ** 2 - (y - S[1]) ** 2, 0.01))]
    return f


SE_POSES = {'A': (-0.0296, 0.9342, 0.0), 'M': (0.04, 0.9165, 15.9), 'Z': (0.10, 0.8845, 25.5), 'Zr': (0.06, 0.9142, 19.6)}


def se_pose(k):
    hy, hz, lean = SE_POSES[k]
    p = se_body(hy, hz, lean)
    if k == 'A':
        return se_hands(p, se_up)
    if k == 'M':
        def mid(S, sx, q):
            a = math.radians(60.0)
            return [S[0] + sx * 0.02, S[1] - 0.602 * math.sin(a), S[2] - 0.602 * math.cos(a)]
        return se_hands(p, mid)
    return se_hands(p, se_down(0.02))


def se_seq(parts):
    """parts = [(Endpose des Zugs, Bilder Zug, Bilder Rückweg)]; Zug über die Zwischenpose M."""
    seq = []
    for z, fz, fr in parts:
        seq += [['A', 'M', fz // 2], ['M', z, fz - fz // 2], [z, 'A', fr]]
    return seq


_SE = {k: se_pose(k) for k in SE_POSES}
_SE_SPEC = ('Ski-Ergometer: Turm 40 cm vor den Füßen; Stand hüftbreit, Knie 10°, Arme vor-hoch (Schulter 150°, Ellbogen '
            '15°), Hände an den Griffen 196 cm hoch, 30 cm vor dem Kopf.',
            {'A': 'Ausholen: aufrecht, Arme vor-hoch.',
             'M': 'Mitte des Zugs: Hände auf Brusthöhe vor dem Körper, Hüfte 30°, Knie 22°.',
             'Z': 'Zugende: Hüfte 50°, Knie 35°, Rumpf 26° vor, Becken 13 cm zurück; Hände 78 cm hoch neben den '
                  'Oberschenkeln, Ellbogen 15°.',
             'Zr': 'Ruhiger Zug: Hüfte 35°, Knie 22°.'},
            'Füße; Arme fast gestreckt.',
            'Füße flach am Boden; Seile straff zu den Rollen oben am Turm.')
_SE_CAM = {'cam': [-3.4, 0.45, 1.30], 'target': [0.0, -0.15, 1.10], 'lens': 34}

mv('ex-ski-erg-intervals', _SE, _SE_SPEC, se_seq([('Zr', 19, 29)] + [('Z', 10, 14)] * 4), _SE_CAM,
   props=__import__('geraete').ski_erg(SE_FRONT),
   soll={'A': {'knieR': (10, 2), 'ellbogenR': (15, 3), 'griffR': (None, None, 196)},
         'Z': {'knieR': (35, 2), 'huefteR': (50, 2)}, 'Zr': {'huefteR': (35, 2)}})

# Ein Zug 1,5 s: Zug 0,6 s (14 Bilder), Rückweg 0,9 s (22 Bilder).
mv('ex-ski-machine', _SE, _SE_SPEC, se_seq([('Z', 14, 22)] * 3), _SE_CAM,
   props=__import__('geraete').ski_erg(SE_FRONT),
   soll={'A': {'knieR': (10, 2), 'ellbogenR': (15, 3), 'griffR': (None, None, 196)},
         'Z': {'knieR': (35, 2), 'huefteR': (50, 2), 'griffR': (None, None, 78)}})


# ---------- #2187 Seilspringen Grundschritt (wie #2170) ----------
jr_mv('ex-skipping-standard')


# ---------- #2188 Treppensteigen ----------
# Treppe 17 cm hoch, 29 cm tief, mitlaufend: die Ansicht steigt gleichmäßig mit (Treppe fährt nach hinten unten). Ferse
# 3 cm vor der Stufenkante (Sprunggelenk 9 cm). Doppelschritt 1,0 s (24 Bilder), je Schritt eine Stufe: Aufsatz rechts
# Knie 70°, Hüfte 60° (Rumpf 8° vor); nach 0,25 s Knie 45°, links auf dem Ballen; nach 0,46 s linkes Knie 80° über der
# Kante der Stufe, auf der rechts steht, rechtes Knie 29°, Becken 17 cm höher als beim Aufsatz.
ST = dict(rise=0.17, run=0.29, n=16, back=5, z0=0.55, step=12, lean=8.0, swing=(30.0, 80.0), push_heel=0.20,
          poses=(('T', 0, -0.1626, 0.9136), ('M', 6, -0.30, 1.0363), ('P', 11, -0.40, 1.08)), arms=None)
# n Stufen (umlaufend), davon back hinter der Standstufe; Standstufe der Ansicht bei z0; step Bilder je Schritt;
# arms(p, nm, side) setzt die Arme (sonst gegengleich, Ellbogen 60°).


def st_foot(c, s):
    return -s * c['run'] - 0.09


def st_world(c, nm, hy, hz, side):
    """Schritt mit side auf Stufe 1, das andere Bein von Stufe 0 (Welt, Standstufe 0 oben bei z 0)."""
    o = _o(side)
    up = {side: ('g', st_foot(c, 1), 0.0, c['rise'])}
    if nm == 'T':
        legs = dict(up, **{o: ('g', st_foot(c, 0), 0.0, 0.0)})
    elif nm == 'M':
        legs = dict(up, **{o: ('g', st_foot(c, 0), c['push_heel'], 0.0)})
    else:
        legs = dict(up, **{o: ('t', c['swing'][0], c['swing'][1], 0.0)})
    if c['arms']:
        return c['arms'](gs_pose(hy, hz, c['lean'], legs), nm, side)
    sw = {'T': 25.0, 'M': 0.0, 'P': -20.0}[nm]
    return gs_pose(hy, hz, c['lean'], legs, arms={o: (sw, 60.0), side: (-sw, 60.0)})


def st_frame(c, p, t):
    """Weltpose auf die Ansicht bei Fortschritt t (Stufen): Standstufe der Ansicht bei z0; Treppe als Pose-Punkte
    ST<b> (Mitte der Trittfläche oben), umlaufend: die hinterste Stufe springt im Bild zwischen zwei Schritten nach
    vorn oben (hinten liegt sie dann unter dem Boden, vorn außerhalb des Bildes bzw. im Gehäuse)."""
    k = math.floor(t + 1e-9)
    f = t - k
    q = shift(p, (0.0, t * c['run'], c['z0'] - t * c['rise']))
    for b in range(c['n']):
        r = (b - k) % c['n'] - c['back'] - f
        q.update({'ST%dx' % b: 0.0, 'ST%dy' % b: -r * c['run'] - c['run'] / 2, 'ST%dz' % b: c['z0'] + r * c['rise']})
    return q


def st_poses(c, n):
    P, names = {}, []
    for h in range(2 * n):
        side = 'R' if h % 2 == 0 else 'L'
        for nm, fr, hy, hz in c['poses']:
            w = st_world(c, nm, hy, hz, side)
            key = '%s%s%d' % (nm, side, h // 2)
            # Welt: dieser Schritt beginnt auf Stufe h; die Pose ist für Stufe 0 gebaut, also um h Stufen versetzt
            P[key] = st_frame(c, shift(w, (0.0, -h * c['run'], h * c['rise'])), h + fr / float(c['step']))
            names.append((key, fr))
    seq = []
    for i, (a, fr) in enumerate(names):
        b, fb = names[(i + 1) % len(names)]
        seq.append([a, b, (fb if fb else c['step']) - fr])
    return P, seq


def st_props(c, breit=0.55, color='#3A3F4A'):
    return [{'t': 'box', 'loc': [0.0, 0.0, -1.50], 'scale': [breit, c['run'] / 2, 1.50], 'color': color,
             'pt': 'ST%d' % b} for b in range(c['n'])]


_ST, _ST_SEQ = st_poses(ST, 4)
mv('ex-stair-climbing', _ST,
   ('Treppe 17 cm hoch, 29 cm tief; aufwärts, die Ansicht steigt mit. Rumpf 8° vor, Ellbogen 60°.',
    {'TR0': 'Aufsatz rechts: ganzer Fuß auf der nächsten Stufe, Ferse 3 cm vor der Kante, Knie 70°, Hüfte 60°.',
     'MR0': 'Hochdrücken: rechtes Knie 45°; links auf dem Ballen.',
     'PR0': 'Linkes Knie 80°, der Fuß schwingt über die Kante der Stufe, auf der rechts steht; Becken 17 cm höher als '
            'beim Aufsatz.'},
    'Rumpf.',
    'Ganzer Fuß auf der Stufe; kein Geländer.'),
   _ST_SEQ,
   {'cam': [-4.4, -0.15, 1.75], 'target': [0.0, -0.15, 1.35], 'lens': 35},
   props=st_props(ST),
   soll={'TR0': {'knieR': (70, 2), 'huefteR': (60, 2)}, 'PR0': {'knieL': (80, 2)}})


# ---------- #2189 Treppensteiger ----------
# Treppensteiger (#1890): Platten 35 × 20 cm (Mitten x ±12 cm), oben 40 cm. Füße ganz auf den Platten, Sprunggelenke
# 6 cm hinter der Plattenmitte. Oben Knie 60°, unten Knie 5° (Rumpf 5° vor): damit liegt die untere Platte 11,4 cm
# tiefer (28,6 cm); ein tieferer Weg ginge nur mit stärker gebeugtem oberem Knie. Doppelschritt 1,17 s (28 Bilder).
TS_FRONT = -0.45
TS_HI, TS_LO = 0.40, (0.2863, 0.2877)      # untere Platte links, rechts (Knie 5°)
TS_HZ = (1.2221, 1.2100, 1.2226)                # Becken: rechts oben, Platten gleich hoch, links oben


def ts_pose(r_plate, l_plate, hz, sw):
    p = gs_pose(0.0, hz, 5.0, {'R': ('g', 0.0, 0.0, r_plate, 0.0, 0.12, 0.0),
                                'L': ('g', 0.0, 0.0, l_plate, 0.0, 0.12, 0.0)},
                arms={'L': (sw, 60.0), 'R': (-sw, 60.0)})
    for sd, sx, z in (('L', 1, l_plate), ('R', -1, r_plate)):
        p.update({'TP%sx' % sd: sx * 0.12, 'TP%sy' % sd: -0.06, 'TP%sz' % sd: z,
                  'TP%sfx' % sd: sx * 0.12, 'TP%sfy' % sd: -0.06 - 0.17, 'TP%sfz' % sd: z - 0.04})
    return p


_TM = (TS_HI + TS_LO[0]) / 2
_TS = {'A': ts_pose(TS_HI, TS_LO[0], TS_HZ[0], 10.0), 'AB': ts_pose(_TM, _TM, TS_HZ[1], 0.0),
       'B': ts_pose(TS_LO[1], TS_HI, TS_HZ[2], -10.0), 'BA': ts_pose(_TM, _TM, TS_HZ[1], 0.0)}
mv('ex-stairmaster', _TS,
   ('Treppensteiger: beide Füße ganz auf den Platten (hüftbreit), rechte Platte oben (40 cm), linke unten (28,6 cm); '
    'Rumpf 5° vor; Hände frei, Ellbogen 60°.',
    {'A': 'Rechte Platte oben, rechtes Knie 60°, linkes Knie 5°.',
     'AB': 'Platten gleich hoch (34 cm).',
     'B': 'Linke Platte oben, linkes Knie 60°, rechtes Knie 5°.',
     'BA': 'Platten gleich hoch.'},
    'Rumpf, Kopf; Becken am Platz (±1 cm).',
    'Füße flach auf den Platten; Platten schlagen nicht an.'),
   [['A', 'AB', 7], ['AB', 'B', 7], ['B', 'BA', 7], ['BA', 'A', 7]] * 5,
   {'cam': [-3.4, -0.40, 1.50], 'target': [0.0, -0.10, 1.15], 'lens': 36},
   props=__import__('geraete').treppensteiger(TS_FRONT),
   soll={'A': {'knieR': (60, 2), 'knieL': (5, 2)}, 'B': {'knieL': (60, 2), 'knieR': (5, 2)}})


# ---------- #2190 Fahrradergometer-Intervalle ----------
# Wie #2154: Erholung 72/min (2 Umdrehungen zu 0,83 s = 1,67 s, Rumpf 20° vor: die Arme sind am Lenker fast gestreckt),
# Intervall 110/min (7 Umdrehungen zu 0,54 s = 3,79 s, Rumpf 25° vor); 5,46 s.
_SB = dict({'A%d' % k: er_pose(45.0 * k, 20.0) for k in range(8)}, **{'B%d' % k: er_pose(45.0 * k, 25.0) for k in range(8)})
mv('ex-stationary-bike-intervals', _SB,
   ('Sitz auf dem Fahrradergometer (Sattel 96 cm, Knie unten 25°), Ballen über der Pedalachse; Hände außen am Lenker '
    '(100 cm hoch, 40 cm vor der Sattelspitze).',
    {'A0': 'Erholung, Rumpf 20° vor (Arme fast gestreckt): rechte Kurbel oben, rechtes Knie 108°.',
     'A4': 'Rechte Kurbel unten: rechtes Knie 25°.',
     'B0': 'Intervall, Rumpf 25° vor, Ellbogen gebeugt.'},
    'Becken auf dem Sattel, Schultern.',
    'Becken auf dem Sattel, Füße auf den Pedalen, Hände am Lenker.'),
   ab_seq('A', [3, 2, 3, 2, 3, 2, 3, 2], 2, 'B') + ab_seq('B', [2, 2, 2, 1, 2, 2, 1, 1], 7, 'A'),
   {'cam': [-3.2, -0.05, 1.00], 'target': [0.0, -0.05, 0.80], 'lens': 32},
   props=__import__('geraete').ergometer(AB_BB, AB_SADDLE, ER_BAR) + crank_props(),
   soll={'A0': {'knieR': (108, 3), 'rumpf': (20, 2)}, 'B0': {'rumpf': (25, 2)}, 'A4': {'knieR': (25, 3)}})


# ---------- #2191 Stepmill ----------
# Stepmill (#1890): Stufen 20 cm hoch, 25 cm tief, 55 cm breit, fahren mit 60 Stufen/min nach unten; die Figur bleibt
# am Platz (Doppelschritt 2,0 s, 48 Bilder). Aufsatz Knie 75°, Hüfte 62°; nach 0,5 s Knie 45°, nach 0,92 s schwingt
# das andere Knie mit 80° über die Stufe. Hände locker an den Handläufen (100 cm über der Standstufe).
SM = dict(ST, rise=0.20, run=0.25, n=8, back=3, z0=0.45, step=24, push_heel=0.15,
          poses=(('T', 0, -0.1332, 0.9245), ('M', 12, -0.2532, 1.0654), ('P', 22, -0.3532, 1.1045)))
SM_FRONT = -0.75
SM_HAND = (0.30, -0.33, SM['z0'] + 1.00)


def sm_arms(p, nm, side):
    """Hände an den Handläufen (Ansicht fest): Weltziel = Ansichtsziel minus Verschiebung der Ansicht bei u."""
    from ablauf_lib import hand_to
    u = {n: fr for n, fr, _, _ in SM['poses']}[nm] / float(SM['step'])
    for sd, sx in (('L', 1), ('R', -1)):
        t = [sx * SM_HAND[0], SM_HAND[1] - u * SM['run'], SM_HAND[2] - (SM['z0'] - u * SM['rise'])]
        p = hand_to(p, sd, t, [sx * 0.6, 0.6, -0.6], hand=[sx * 0.2, -1.0, -0.3])
    return p


SM['arms'] = sm_arms
_SM, _SM_SEQ = st_poses(SM, 3)
mv('ex-step-mill', _SM,
   ('Stepmill: Stufen 20 cm hoch, 25 cm tief, fahren nach unten (60/min); Figur am Platz, Rumpf 8° vor, Hände locker '
    'an den Handläufen (100 cm über der Standstufe).',
    {'TR0': 'Rechter Fuß ganz auf der oberen Stufe, Knie 75°, Hüfte 62°.',
     'MR0': 'Rechtes Bein streckt (Knie 45°), während die Stufe nach unten fährt; links auf dem Ballen.',
     'PR0': 'Linkes Knie 80°, der Fuß schwingt über die Kante auf die nächste Stufe.'},
    'Position auf der Maschine; Becken am Platz.',
    'Ganzer Fuß auf der Stufe; Hände nur locker am Handlauf.'),
   _SM_SEQ,
   {'cam': [-3.8, -0.30, 1.40], 'target': [0.0, -0.30, 1.10], 'lens': 34},
   props=st_props(SM, 0.275) + __import__('geraete').stepmill_rahmen(SM_FRONT, SM_HAND[2]),
   soll={'TR0': {'knieR': (75, 2), 'huefteR': (62, 2)}, 'PR0': {'knieL': (80, 2)}})


# ---------- #2192 Schwimmen (Kraul, ruhig) ----------
# Wie Kraul-Sprints (#2100, ablauf_sprint.swim_pose), ruhiger: Armzyklus 1,42 s (34 Bilder, sechs Lagen), Rollen ±40°,
# vier Beinschläge je Zyklus (zwei Perioden, Füße ±15 cm), Atmung bei jedem zweiten Zug nach rechts (Kopf 90°, wenn die
# rechte Hand am Oberschenkel ankommt und austaucht).
def sw_pose(k, head_turn=0.0):
    from ablauf_lib import turn
    from lib import BONES, tilt
    from ablauf_sprint import SW_ARM, SW_WATER, _hip_c
    p = body((0.0, 0.0, 0.94), 0.0, head=0.0)
    for side, sx, ph in (('R', 1, k % 6), ('L', -1, (k + 3) % 6)):
        ua, fa = SW_ARM[ph]
        p['upperarm' + side] = dir_to('upperarm' + side, [sx * ua[0], ua[1], ua[2]])
        p['forearm' + side] = dir_to('forearm' + side, [sx * fa[0], fa[1], fa[2]])
        p['hand' + side] = dir_to('hand' + side, [sx * fa[0], fa[1], fa[2]])
    kick = math.sin(math.radians(240.0 * k)) / math.sin(math.radians(60.0))
    for side, sx, sg in (('L', 1, 1.0), ('R', -1, -1.0)):
        d = 0.17 * kick * sg
        p['thigh' + side] = dir_to('thigh' + side, [sx * 0.03, d * 0.6, -1.0])
        p['shin' + side] = dir_to('shin' + side, [sx * 0.03, d * (1.6 if d < 0 else 0.6), -1.0])
        p['foot' + side] = dir_to('foot' + side, [0.0, 0.25, -1.0])
    p = turn(p, BONES, 40.0 * math.sin(math.radians(60.0 * k)), 'z')
    if head_turn:
        p = turn(p, ['neck', 'head'], head_turn, 'z')
    q = tilt(p, gx=90)
    c = _hip_c(q)
    q['dx'] -= c[0]
    q['dy'] -= c[1]
    q['dz'] += SW_WATER - 0.12 - c[2]
    return q


_SWC = {'K%d' % k: sw_pose(k) for k in range(6)}
_SWC.update({'H3': sw_pose(3, -70.0), 'H4': sw_pose(4, -90.0)})
_SWC_FR = [6, 5, 6, 6, 5, 6]
_SWC_N = ['K0', 'K1', 'K2', 'H3', 'H4', 'K5'] * 3 + ['K0']
mv('ex-swimming', _SWC,
   ('Kraul in Bauchlage, Körper waagerecht gestreckt, Wasserlinie an der Stirn, Gesicht im Wasser; Darstellung am '
    'Platz.',
    {'K0': 'Rechte Hand taucht vor der rechten Schulter ein, Arm fast gestreckt; linke Hand am Oberschenkel.',
     'K2': 'Zugmitte rechts: Ellbogen hoch, 90°, Hand 40 cm tief unter der Brust; Körper rollt nach rechts.',
     'H3': 'Rechte Hand am Oberschenkel; Kopf dreht zur Atmung nach rechts.',
     'H4': 'Atmung: Kopf 90° nach rechts gedreht, Mund an der Oberfläche; rechte Hand taucht aus.',
     'K5': 'Rechts rückholen: Ellbogen voran über Wasser, Hand nah am Wasser nach vorn.'},
    'Längsachse; Kopf außer zur Atmung.',
    'Im Wasser, kein Bodenkontakt.'),
   [[_SWC_N[i], _SWC_N[i + 1], _SWC_FR[i % 6]] for i in range(18)],
   {'cam': [-2.4, -2.2, 2.00], 'target': [0.0, 0.25, 0.85], 'lens': 38},
   props=[{'t': 'box', 'loc': [0.0, 0.3, 1.00], 'scale': [1.6, 2.2, 0.004], 'color': '#3A8FD0', 'alpha': 0.15}],
   soll={'K2': {'ellbogenR': (90, 12)}, 'K5': {'ellbogenR': (100, 15)}})


# ---------- #2193 Tabata-Zirkel ----------
# Kniebeugen: Füße schulterbreit (Sprunggelenke ±17 cm), 10° auswärts; unten Knie 110°, Oberschenkel waagerecht, Rumpf
# 35° vor (Hüfte 125°): Becken 47 cm (tiefer geht es mit waagerechtem Oberschenkel nicht). Hände vor der Brust.
# Wechsel über die Hocke mit Händen am Boden (#2157) in den Bergsteiger (#2174), am Ende zurück in die Hocke.
TB_X = 0.17


def tb_squat(hy, hz, lean):
    from ablauf_carry import arm_exact
    p = body((0.0, hy, hz), lean, head=lean * 0.6)
    for sd, sx in (('L', 1), ('R', -1)):
        p = ankle_to(p, sd, [sx * TB_X, 0.0, LG_ANK], pole=(sx * 0.35, -1.0, 0.0))
        p['foot' + sd] = dir_to('foot' + sd, _fdir(-sx * 10.0, 8.5))
    S = [(joint(p, 'upperarmL')[i] + joint(p, 'upperarmR')[i]) / 2 for i in range(3)]
    for sd, sx in (('L', 1), ('R', -1)):
        Sh = joint(p, 'upperarm' + sd)
        p = arm_exact(p, sd, [S[0] + sx * 0.05, S[1] - 0.24, S[2] - 0.14], [Sh[0] + sx * 0.4, Sh[1] + 0.1, Sh[2] - 0.6])
    return p


TB_POSES = {'S': (0.0, 0.93155, 3.0), 'Q': (0.29858, 0.44603, 35.0)}   # Newton: Knie 3° bzw. 110°/Hüfte 125°
_TB = {k: tb_squat(*v) for k, v in TB_POSES.items()}
_TB.update(C=bp_squat(*BP_SQ), **_MC)
mv('ex-tabata-bodyweight-circuit', _TB,
   ('Stand schulterbreit, Füße 10° auswärts, Hände vor der Brust.',
    {'S': 'Stand, Knie 3°.',
     'Q': 'Kniebeuge unten: Knie 110°, Oberschenkel waagerecht (Becken 45 cm), Rumpf 35° vor, Fersen am Boden.',
     'C': 'Wechsel: Hocke, Hände flach am Boden 30 cm vor den Füßen.',
     'R': 'Bergsteiger: rechtes Knie unter der Brust (Hüfte 110°, Knie 120°).',
     'L': 'Linkes Knie unter der Brust.'},
    'Fersen am Boden in der Kniebeuge; im Stütz Hände und Schultern.',
    'Füße am Boden; im Stütz Hände flach, Ballen tippen.'),
   [['S', 'Q', 12], ['Q', 'S', 12]] * 3 + [['S', 'C', 5], ['C', 'X', 5]] +
   [['X', 'R', 4], ['R', 'X', 4], ['X', 'L', 4], ['L', 'X', 4]] * 3 + [['X', 'C', 6], ['C', 'S', 6]],
   {'cam': [-3.0, -1.6, 0.90], 'target': [0.0, 0.10, 0.55], 'lens': 32},
   soll={'Q': {'knieR': (110, 2), 'huefteR': (125, 2), 'rumpf': (35, 2)}, 'R': {'knieR': (120, 2)}})


# ---------- #2194 Trailrunning bzw. Wandern ----------
# Weg mit 10 % Anstieg und 10 % Gefälle, mitlaufend (die Figur bleibt auf der Bodenhöhe TR_G0 der Ansicht). Bergauf
# traben 3 s (vier Doppelschritte zu 0,75 s, Schritt 70 cm: 5,6 m, 56 cm hoch), bergab gehen 3 s (drei Doppelschritte zu
# 1,0 s, Schritt 50 cm: 3 m). Gelände periodisch (8,6 m): Mulde – Anstieg – Kuppe – Gefälle – Mulde, als dicke Quader
# (Anstieg U, Gefälle D je zweimal), deren Oberseiten zusammen das Profil ergeben. Am Clip-Ende stehen alle Quader eine
# Periode weiter: ein Quader, der außerhalb des Bildes liegt, taucht unter den Boden, fährt unter den sichtbaren
# gleichen Quader und steigt in ihm auf; dieser taucht in ihm ab und fährt außer Sicht nach vorn.
TR_G0 = 0.45
TR_SL = math.degrees(math.atan(0.10))
TR_UP, TR_DN = 5.6, 3.0
TR_PER = TR_UP + TR_DN
TR_RISE = 0.10 * (TR_UP - TR_DN)          # je Periode 26 cm höher (bergauf 56 cm, bergab 30 cm)
TR_THICK = 3.0
TU = dict(JG, sl=TR_SL, base=TR_G0, lean=8.0, step=0.70, td=0.03, td_heel=0.02, to_heel=0.20, hip_sw=55.0,
          frames=(2, 3, 2, 2), marks=(0, 1.0, 0.0, 0.0, 0.0))
TD = dict(sl=-TR_SL, base=TR_G0, lean=0.0, step=0.50, reach=0.25, frames=12, knee_td=20.0, knee_load=35.0, swing=25.0,
          arms=(10.0, -10.0, 30.0), arm_out=0.55, marks=(0, 1.0, 0.0, 0.0, 0.0))


def tr_ground(s):
    """Höhe des Weges an der Wegstelle s (m vorwärts ab einer Mulde)."""
    m = math.floor(s / TR_PER)
    u = s - m * TR_PER
    return TR_RISE * m + (0.10 * u if u <= TR_UP else 0.10 * TR_UP - 0.10 * (u - TR_UP))


def tr_seg(kind, m):
    """Quader m-ter Periode: ('U', m) Anstieg ab 3 m vor der Mulde bis zur Kuppe, ('D', m) Gefälle ab der Kuppe 6 m
    weit (die Verlängerungen liegen im jeweils anderen Quader). Liefert (s0, s1, Höhe(s))."""
    v = TR_PER * m
    h = TR_RISE * m
    if kind == 'U':
        return v - TR_DN, v + TR_UP, lambda x: h + 0.10 * (x - v)
    c = v + TR_UP
    return c, c + 6.0, lambda x: h + 0.10 * TR_UP - 0.10 * (x - c)


def tr_points(q, s_hip, boxes):
    """Quader als Pose-Punkte TB<Name> (Mitte); boxes = {Name: (Art, m, abgesenkt)}."""
    q = dict(q)
    zh = tr_ground(s_hip)
    a = math.atan(0.10)
    for nm, (kind, m, sunk) in boxes.items():
        s0, s1, top = tr_seg(kind, m)
        sm = (s0 + s1) / 2
        ny = math.sin(a) if kind == 'U' else -math.sin(a)      # Normale der Oberseite (y intern hinten +)
        y = -(sm - s_hip) - ny * TR_THICK / 2
        z = TR_G0 + (top(sm) - zh) - math.cos(a) * TR_THICK / 2 - (6.0 if sunk else 0.0)
        q.update({'TB%sx' % nm: 0.0, 'TB%sy' % nm: y, 'TB%sz' % nm: z})
    c = TR_UP                       # Füllstück unter der Kuppe (die einzige, die im Clip ins Bild kommt)
    sunk = 6.0 if s_hip < 1.8 or s_hip > 7.8 else 0.0   # außerhalb des Bildes abgesenkt (Sprung an der Naht)
    q.update({'TCx': 0.0, 'TCy': -(c - s_hip), 'TCz': TR_G0 + tr_ground(c) - zh - 0.035 - sunk})
    for i in range(10):                                  # Wegmarken alle 0,86 m
        d = (i * TR_PER / 10 - s_hip) % TR_PER - TR_PER / 2
        z = TR_G0 + tr_ground(s_hip + d) - zh + 0.012 if abs(d) < 3.2 else -1.0
        z2 = TR_G0 + tr_ground(s_hip + d + 0.30) - zh + 0.012 if abs(d) < 3.2 else -1.0
        q.update({'TM%dax' % i: -0.45, 'TM%day' % i: -d, 'TM%daz' % i: z,
                  'TM%dbx' % i: -0.45, 'TM%dby' % i: -d - 0.30, 'TM%dbz' % i: z2})
    return q


def tr_props():
    import geraete as G
    a = math.degrees(math.atan(0.10))
    out = []
    for nm, kind, ln in (('X', 'U', TR_PER), ('Y', 'U', TR_PER), ('Z', 'D', 6.0), ('W', 'D', 6.0)):
        out.append({'t': 'box', 'loc': [0.0, 0.0, 0.0], 'scale': [0.80 if kind == 'U' else 0.795,
                                                                  ln / 2 / math.cos(math.radians(a)),
                    TR_THICK / 2], 'color': '#4A4436', 'rot': -a if kind == 'U' else a, 'pt': 'TB' + nm})
    out.append({'t': 'box', 'loc': [0.0, 0.0, -1.5], 'scale': [0.805, 0.25, 1.5], 'color': '#4A4436', 'pt': 'TC'})
    return out + [G.rohr('p:TM%da' % i, 'p:TM%db' % i, 0.025, '#C8CCD4') for i in range(10)]


# Wechsel der Quader: (Wegstelle ab, {Name: (Art, m, abgesenkt)}) in dieser Reihenfolge, je mindestens eine Pose
TR_SWAP = [(-1e9, {'X': ('U', 0, 0), 'Y': ('U', 1, 0), 'Z': ('D', -1, 0), 'W': ('D', 0, 0)}),
           (2.8, {'Z': ('D', -1, 1)}), (3.3, {'Z': ('D', 0, 1)}), (3.8, {'Z': ('D', 0, 0)}),
           (4.3, {'W': ('D', 0, 1)}), (4.8, {'W': ('D', 1, 0)}),
           (7.65, {'X': ('U', 0, 1)}), (7.80, {'X': ('U', 1, 1)}), (7.96, {'X': ('U', 1, 0)}),
           (8.15, {'Y': ('U', 1, 1)}), (8.30, {'Y': ('U', 2, 0)})]


def tr_boxes(s):
    b = {}
    for s0, ch in TR_SWAP:
        if s >= s0:
            b.update(ch)
    return b


def tr_poses():
    P, names = {}, []
    for part, c, n, half, off in (('U', TU, 4, rn_half, 0.0), ('D', TD, 3, uw_half, TR_UP)):
        y0 = 0.0
        tot = sum(c['frames']) if part == 'U' else c['frames']
        v = c['step'] / tot
        for k in range(n):
            for sd in ('R', 'L'):
                for nm, f, fr, fn in half(c):
                    raw = fn(y0 - v * fr, y0, sd)
                    s_hip = off - _hip_y(raw)
                    key = '%s%s%s%d' % (part, nm, sd, k)
                    P[key] = tr_points(uw_follow(c, raw), s_hip, tr_boxes(s_hip))
                    names.append((key, f, s_hip))
                y0 -= c['step']
    seq = [[a_, names[(i + 1) % len(names)][0], f] for i, (a_, f, _) in enumerate(names)]
    return P, seq, [(k, round(s_, 2)) for k, _, s_ in names]


_TR, _TR_SEQ, _ = tr_poses()
mv('ex-trail-running-walking', _TR,
   ('Weg im Gelände (10 % Anstieg, 10 % Gefälle); die Ansicht läuft mit. Lockerer Trab, Rumpf 8° vor.',
    {'UtR0': 'Bergauf: rechter Fuß setzt auf dem Mittelfuß unter dem Körper auf (3 cm vor dem Becken).',
     'UoR0': 'Abdruck über die Wade (Ferse 20 cm hoch); linkes Knie vor bis Hüfte 55°.',
     'DaR0': 'Bergab gehen: Rumpf senkrecht, rechter Fuß setzt flach 25 cm vor dem Becken auf, Knie 20°; Arme 30° '
             'seitlich.',
     'DbR0': 'Knie gibt auf 35° nach.'},
    'Kopf, Blick auf den Weg.',
    'Fuß auf dem Weg im Stütz; bergauf kurze Flugphase.'),
   _TR_SEQ,
   {'cam': [-3.4, -0.10, 1.10], 'target': [0.0, -0.10, 0.95], 'lens': 34},
   props=tr_props(),
   soll={'UtR0': {'rumpf': (8, 2)}, 'UoR0': {'huefteL': (55, 3)}, 'DaR0': {'knieR': (20, 2), 'rumpf': (0, 2)},
         'DbR0': {'knieR': (35, 2)}})


# ---------- Gehzyklus mit Fersenaufsatz (#2195 Gehen auf dem Laufband, #2196 Gehen) ----------
# Doppelschritt 1,1 s (26 Bilder), Schritt 80 cm (5,5 km/h). Je Hälfte: h Fersenaufsatz (Knie 5°, Sprunggelenk 10°
# angezogen; mit Knie 5° reicht die Ferse bei Becken 87 nur 15 cm vor das Becken), f Fuß flach unter dem Becken (Knie
# 15°, Becken oben), m Mitte (Knie 10°, Schwungknie 60°, Fuß 7 cm über dem Boden), p Ferse löst sich (Knie 25°), dann
# Aufsatz der Gegenseite; der hintere Fuß drückt dabei über den Ballen ab (Knie 35°).
WK_HEEL = (0.05, 0.085)        # Ferse hinter / unter dem Sprunggelenk (flacher Fuß)


def wk_heel(p, sd, y_heel, z0, pitch):
    """Fersenaufsatz: Ferse bei y_heel auf dem Boden z0, Fuß pitch Grad Zehen hoch."""
    sx = 1 if sd == 'L' else -1
    a = math.radians(pitch)
    hb, hd = WK_HEEL
    ank = [sx * GS_X, y_heel - (hb * math.cos(a) + hd * math.sin(a)), z0 + hd * math.cos(a) - hb * math.sin(a)]
    p = ankle_to(p, sd, ank, pole=(sx * 0.1, -1.0, 0.0))
    p['foot' + sd] = dir_to('foot' + sd, [0.0, -math.cos(a), math.sin(a) - 0.15 * math.cos(a)])
    return p


def _wk_hz(at, knee, side, lo, hi):
    import messung
    from ablauf_sprint import _bisect
    return at(_bisect(lambda z: messung.winkel(at(z), ROOT0)[0]['knie' + side] - knee, lo, hi))


def wk_half(c):
    """Halber Doppelschritt: (Name, Bilder, Startbild, Fn(hy, y0, Seite)); Hüfte bei y0 im Aufsatz."""
    import messung
    from ablauf_sprint import _bisect
    st, F0, pitch = c['step'], c['heel'], c['pitch']
    lean, fa, ba = c['lean'], c['arm_front'], c['arm_back']
    r = F0 + WK_HEEL[0]                 # flaches Sprunggelenk vor dem Becken beim Aufsatz
    g0 = c['base']

    def g(y, heel=0.0):
        return ('g', y, heel, g0)

    def arms(front, k):                 # k 1: front vorn, 0: Mitte zwischen beiden Lagen
        o = _o(front)
        return {front: (fa * k + ba * (1 - k), c['el_front']), o: (ba * k + fa * (1 - k), c['el_back'])}

    def knee(q, s_):
        return messung.winkel(q, ROOT0)[0]['knie' + s_]

    def h(hy, y0, sd):
        o = _o(sd)
        at = lambda z, heel: wk_heel(gs_pose(hy, z, lean, {o: g(y0 - r + st, heel), sd: g(y0 - r)}, arms(o, 1.0),
                                             head=0.0), sd, y0 - F0, g0, pitch)
        z, e = g0 + c['hz_h'], 0.12
        for _ in range(3):              # Standknie 5° über die Beckenhöhe, Abdruckknie über die Ferse
            z = _bisect(lambda z_: knee(at(z_, e), sd) - 5.0, g0 + 0.80, g0 + 0.92)
            e = _bisect(lambda e_: knee(at(z, e_), o) - c['push'], 0.04, 0.25)
        return at(z, e)

    def f(hy, y0, sd):
        o = _o(sd)
        at = lambda z: gs_pose(hy, z, lean, {sd: g(y0 - r), o: ('t', *c['swing_f'])}, arms(o, 0.6), head=0.0)
        return _wk_hz(at, c['knees'][0], sd, g0 + 0.80, g0 + 0.95)

    def m(hy, y0, sd):
        o = _o(sd)
        at = lambda z: gs_pose(hy, z, lean, {sd: g(y0 - r), o: ('t', *c['swing_m'])}, arms(o, 0.5), head=0.0)
        return _wk_hz(at, c['knees'][1], sd, g0 + 0.80, g0 + 0.95)

    def p(hy, y0, sd):
        o = _o(sd)
        at = lambda e: gs_pose(hy, g0 + c['hz_p'], lean, {sd: g(y0 - r, e), o: ('t', *c['swing_p'])}, arms(o, 0.2),
                               head=0.0)
        return at(_bisect(lambda e: knee(at(e), sd) - c['knee_p'], 0.0, 0.15))
    fr, n = c['at'], c['frames']
    return (('h', fr[0], 0, h), ('f', fr[1] - fr[0], fr[0], f), ('m', fr[2] - fr[1], fr[1], m),
            ('p', n - fr[2], fr[2], p))


def wk_poses(c, n):
    """n Doppelschritte; der erste wird gerechnet, die weiteren sind verschoben (Ansicht folgt über uw_follow)."""
    P, names, base = {}, [], {}
    v = c['step'] / c['frames']
    for k in range(n):
        y0 = 0.0
        for sd in ('R', 'L'):
            for nm, f, fr, fn in wk_half(c):
                if k == 0:
                    base[nm + sd] = fn(y0 - v * fr, y0, sd)
                key = '%s%s%d' % (nm, sd, k)
                P[key] = uw_follow(c, shift(base[nm + sd], (0.0, -2 * c['step'] * k, 0.0)))
                names.append((key, f))
            y0 -= c['step']
    seq = [[a_, names[(i + 1) % len(names)][0], f] for i, (a_, f) in enumerate(names)]
    return P, seq


WK = dict(sl=0.0, base=0.0, lean=2.0, step=0.80, frames=13, at=(3, 7, 10), hz_h=0.87, heel=0.152, pitch=24.2,
          push=35.0, knees=(15.0, 10.0), hz_p=0.895, knee_p=25.0, swing_f=(-12.0, 55.0, -25.0),
          swing_m=(15.0, 60.0, 25.0), swing_p=(28.0, 25.0, 15.0), arm_front=8.0, arm_back=-33.0, el_front=30.0,
          el_back=20.0, marks=(10, 0.8, -0.45, 0.0, 3.3))


# ---------- #2195 Gehen auf dem Laufband ----------
# Laufband (#1890) 5,5 km/h; Becken 50 cm hinter der Konsole (Vorderkante der Lauffläche 40 cm vor dem Becken). Im
# Stütz (0,6 s) gleitet der Fuß mit dem Band 80 cm nach hinten; Striche auf dem Band alle 40 cm.
WT_FRONT = -0.40
WT = dict(WK, base=0.20, marks=(5, 0.40, -0.20, WT_FRONT + 0.75, 0.62))
_WT, _WT_SEQ = wk_poses(WT, 5)
mv('ex-walking-treadmill', _WT,
   ('Laufband 5,5 km/h, 0 % Steigung; Becken 50 cm hinter der Konsole, aufrecht (Rumpf 2° vor), Hände frei.',
    {'hR0': 'Fersenaufsatz rechts: Knie 5°, Sprunggelenk 10° angezogen, Ferse 15 cm vor dem Becken, Fußspitze 11 cm '
            'hoch; links Abdruck über den Ballen, Knie 35°.',
     'fR0': 'Fuß flach unter dem Becken, Knie 15°, Becken 6 cm höher als im Aufsatz.',
     'mR0': 'Mitte: rechtes Knie 10°, linkes Knie 60°, Fuß 7 cm über dem Band.',
     'pR0': 'Rechte Ferse löst sich, Knie 25°; linkes Bein greift vor; der rechte Fuß ist mit dem Band 55 cm '
            'zurückgeglitten.'},
    'Kopf, Lage auf dem Band; Hände berühren die Handläufe nicht.',
    'Nur Fußkontakt mit dem Band; nie festhalten.'),
   _WT_SEQ,
   {'cam': [-4.6, 0.10, 1.20], 'target': [0.0, 0.10, 0.95], 'lens': 36},
   props=__import__('geraete').laufband(WT_FRONT) + uw_marks(WT, '#3A3E48'),
   soll={'hR0': {'knieR': (5, 2), 'knieL': (35, 2)}, 'fR0': {'knieR': (15, 2)}, 'mR0': {'knieR': (10, 2),
                                                                                       'knieL': (60, 2)},
         'pR0': {'knieR': (25, 2)}})


# ---------- #2196 Gehen ----------
# Gehzyklus wie #2195 auf ebenem Boden; die Ansicht geht mit, Striche am Boden alle 80 cm gleiten zurück. Bodenkorrektur
# 'clamp' (nur wenn etwas einsinkt): feet_on_floor würde das Sprunggelenk im Fersenaufsatz (5,7 cm) anheben.
_WK, _WK_SEQ = wk_poses(WK, 5)
mv('ex-walking', _WK,
   ('Zügig gehen, 5,5 km/h, Schritt 80 cm; aufrecht (Rumpf 2° vor), Blick voraus; die Ansicht geht mit.',
    {'hR0': 'Fersenaufsatz rechts: Knie 5°, Sprunggelenk 10° angezogen, Ferse 15 cm vor dem Becken, Fußspitze 11 cm '
            'hoch; links Abdruck über den Ballen, Knie 35°; Hand vorn 25 cm vor der Hüfte, hinten 20 cm dahinter.',
     'fR0': 'Fuß flach unter dem Becken, Knie 15°, Becken 6 cm höher als im Aufsatz.',
     'mR0': 'Mitte: rechtes Knie 10°, linkes Knie 60°, Fuß 7 cm über dem Boden.',
     'pR0': 'Rechte Ferse löst sich, Knie 25°; linkes Bein greift vor.'},
    'Kopf, Rumpf aufrecht.',
    'Fersenaufsatz, kein flacher Aufsatz; Arme kreuzen nicht vor dem Körper.'),
   _WK_SEQ,
   {'cam': [-4.0, 0.0, 1.00], 'target': [0.0, 0.0, 0.90], 'lens': 34},
   props=uw_marks(WK), ground='clamp',            # Ferse im Aufsatz liegt tiefer als feet_on_floor zulässt
   soll={'hR0': {'knieR': (5, 2), 'knieL': (35, 2)}, 'fR0': {'knieR': (15, 2)}, 'mR0': {'knieR': (10, 2),
                                                                                       'knieL': (60, 2)},
         'pR0': {'knieR': (25, 2)}})


# ---------- #2197 Laufen in Zone 2 ----------
# Wie Joggen (#2169), ruhiger: 8 km/h, Schritt 85 cm, Doppelschritt 0,75 s (18 Bilder); Flug 2 Bilder (0,08 s) mit den
# Füßen 2 cm über dem Boden; Schwungknie 60° beim Aufsatz und 90° im Stütz, so steigt die Ferse hinten nur bis 40 cm;
# Knie vorn bis Hüfte 35°; Stützknie 35° (Becken ±3 cm); Hand vorn bis 116 cm.
Z2 = dict(JG, lean=4.0, step=0.85, knees=(15.0, 35.0, 10.0), hip_sw=35.0, sw_knee=90.0, td_sw=60.0, fl_knee=45.0,
          fly=0.91, arm_front=0.0, marks=(10, 0.85, -0.45, 0.0, 3.3))
_Z2, _Z2_SEQ = rn_poses(Z2, 5)
mv('ex-zone-2-running', _Z2,
   ('Locker in ruhigem Tempo (8 km/h, Schritt 85 cm); Rumpf 4° vor, Ellbogen 90°, Schultern locker; die Ansicht läuft '
    'mit.',
    {'tR0': 'Aufsatz rechts auf dem Mittelfuß, Sprunggelenk 10 cm vor dem Becken, Knie 15°; linke Ferse hinten 40 cm '
            'hoch.',
     'mR0': 'Stütz: Knie federt auf 35°, Becken 5 cm tiefer.',
     'oR0': 'Abdruck über die Zehen, Knie 10°; linkes Knie vor bis Hüfte 35°; rechte Hand vorn 116 cm hoch.',
     'fR0': 'Kurzer Flug: Füße 2 cm über dem Boden.'},
    'Kopf, Gesicht entspannt.',
    'Hektische Arme.'),
   _Z2_SEQ,
   {'cam': [-3.8, 0.0, 1.00], 'target': [0.0, 0.0, 0.85], 'lens': 32},
   props=uw_marks(Z2),
   soll={'tR0': {'knieR': (15, 2), 'knieL': (60, 2)}, 'mR0': {'knieR': (35, 2)}, 'oR0': {'huefteL': (35, 3)}})
