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


def bp_squat(hy, hz, lean, hand=BP_HAND):
    from ablauf_carry import palm
    p = body((0.0, hy, hz), lean, head=lean * 0.6)
    for sd, sx in (('L', 1), ('R', -1)):
        p = ankle_to(p, sd, [sx * LG_X, 0.0, LG_ANK], pole=(sx * 0.3, -1.0, 0.0))
        p['foot' + sd] = dir_to('foot' + sd, FOOT_STAND)
        p = palm(p, sd, sx * 0.16, hand)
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


def _ped(phi):
    a = math.radians(phi)
    return AB_BB[0] - AB_R * math.sin(a), AB_BB[1] + AB_R * math.cos(a)


def _grip(psi):
    a = math.radians(psi)
    return AB_PIV[0] - AB_LEV * math.sin(a), AB_PIV[1] + AB_LEV * math.cos(a)


def ab_legs(phi, lean, swing=None):
    from ablauf_carry import _blen, arm_exact
    fl = _blen('footR')
    p = body((0.0, AB_HIP[0], AB_HIP[1]), lean, head=lean * 0.5)
    th = math.radians(AB_FOOT)
    f = [0.0, -math.cos(th), math.sin(th)]
    for sd, sx, ph in (('R', -1, phi), ('L', 1, phi + 180)):
        y, z = _ped(ph)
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
