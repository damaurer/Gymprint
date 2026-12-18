"""Charge 9: Beinisolation (knee_flexion, knee_extension, hip_abduction, hip_adduction). Jede Bewegung folgt dem
Ausführungstext ihrer Übungen.

Maschinen (Beinbeuger, Beinstrecker, Abduktoren, Adduktoren) halten den Körper fest: nur Unterschenkel bzw.
Oberschenkel drehen sich, Polster und Rollen hängen an den Knochenenden (render.py: {'at': Knochen, 'off': …}).
Bewegungen mit festem Knie (Nordic Curl, Glute-Ham-Raise, Reverse Nordic) drehen den gestreckten Körper um das Knie;
die Pose wird danach so verschoben, dass das Knie an seinem Platz bleibt (pin). Seitlagen entstehen stehend
beschrieben und werden mit lib.tilt auf die linke Seite gelegt.
"""
import math

import beine as B
from lib import fk, pad, point, stand_on, tilt

M = {}
SPEC = {}

ROOT0 = B.ROOT0
box, DARK, MID = B.box, B.DARK, B.MID
body, legs_dir, hands_w, arms_c, carry, shoulders, _shift = B.body, B.legs_dir, B.hands_w, B.arms_c, B.carry, B.shoulders, B._shift
THIGH, SHIN = 0.45, 0.402
PADC = '#33405A'
UP = [['A', 'B', 22], ['B', 'B', 6], ['B', 'A', 26], ['A', 'A', 6]]          # anheben bzw. beugen, oben kurz halten, langsam zurück
SLOW = [['A', 'B', 40], ['B', 'B', 6], ['B', 'A', 30], ['A', 'A', 8]]        # langsames Absenken (Nordic)
SIDE = {'cam': [-3.3, -1.5, 1.4], 'target': [0, 0.0, 0.6], 'lens': 44}       # von rechts, leicht von vorn
SEATCAM = {'cam': [2.7, -2.6, 1.4], 'target': [0, -0.15, 0.55], 'lens': 44}
FACE = {'cam': [0.9, -3.9, 1.3], 'target': [0, 0, 0.75], 'lens': 46}
FLOORCAM = {'cam': [-2.4, -2.6, 1.6], 'target': [0, -0.15, 0.3], 'lens': 42}
STEH = 'Der Standfuß steht flach am Boden; nichts sinkt in den Boden.'


def sp(mid, start, pose, ruhig, boden=STEH):
    SPEC[mid] = {'start': start, 'pose': pose, 'ruhig': ruhig, 'boden': boden}


def mv(mid, poses, spec, cam=SIDE, seq=None, ground='none', hold='none', props=None, extra=None):
    M[mid] = dict(cam, anchor=ROOT0, ground=ground, hold=hold, props=props or [], poses=poses, seq=seq or UP, **(extra or {}))
    sp(mid, *spec)


def unit(v):
    n = math.sqrt(sum(x * x for x in v))
    return [x / n for x in v]


def pin(p, bone, target, end=1):
    """Ganze Pose so verschieben, dass Kopf (end=0) bzw. Ende (end=1) des Knochens bei target liegt."""
    cur = fk(p, ROOT0)[bone][end]
    return dict(p, dx=p.get('dx', 0.0) + target[0] - cur[0], dy=p.get('dy', 0.0) + target[1] - cur[1],
                dz=p.get('dz', 0.0) + target[2] - cur[2])


def knee_at(p, s='R'):
    return fk(p, ROOT0)['thigh' + s][1]


def roller(a='shinL', b='shinR', w=0.13, r=0.045, off=(0, 0, 0)):
    """Rolle quer über beide Knochenenden (Sprunggelenke bzw. Knie)."""
    return {'t': 'line', 'from': {'at': a, 'off': [w, off[1], off[2]]}, 'to': {'at': b, 'off': [-w, off[1], off[2]]}, 'r': r, 'color': PADC}


# ---------- Beinbeuger liegend (Maschine) ----------
BENCH_Z = 0.62


def lie_curl(k, near=None):
    """Bauchlage auf dem Polster, Knie knapp hinter der Kante; k = Kniebeugung in Grad."""
    p, an = body((0.0, 0.0, BENCH_Z + 0.11), 90, head=78)
    a = math.radians(k)
    p = legs_dir(p, [0, 1, -0.03], foot=[0, 0.3, -0.95])
    for s in 'LR':
        sh = [0, math.cos(a), math.sin(a)]
        n = [0, math.sin(a), -math.cos(a)]   # Vorderseite des Schienbeins
        p['shin' + s] = point('shin' + s, sh)
        p['foot' + s] = point('foot' + s, unit([n[i] + 0.3 * sh[i] for i in range(3)]))
    p = dict(p, **_shift(an))
    sl, _ = shoulders(p, ROOT0)
    return hands_w(p, ROOT0, [0.24, sl[1] - 0.12, BENCH_Z - 0.12], (0.6, 0.3, 0.2), hand=[0, -0.3, -1], near=near)


lc0 = lie_curl(0)
KN = knee_at(lc0)
LIE_PROPS = [pad([0, KN[1] - 0.62, BENCH_Z - 0.04], [0.2, 0.6, 0.04]), box([0, KN[1] - 0.62, (BENCH_Z - 0.08) / 2], [0.08, 0.4, (BENCH_Z - 0.08) / 2], DARK),
             roller(off=(0, 0, 0.05)),
             {'t': 'line', 'from': [-0.26, KN[1], KN[2] - 0.06], 'to': {'at': 'shinR', 'off': [-0.26, 0, 0.05]}, 'r': 0.022, 'color': DARK}] + [
    {'t': 'line', 'from': [sx * 0.24, KN[1] - 1.08, BENCH_Z - 0.2], 'to': [sx * 0.24, KN[1] - 1.08, BENCH_Z - 0.04], 'r': 0.02, 'color': DARK} for sx in (-1, 1)]
LIE_TXT = {'A': 'Beine gestreckt, Rolle hinten über den Fersen.', 'B': 'Unterschenkel so weit wie möglich zum Gesäß gebeugt; Hüfte bleibt auf dem Polster, kurz gehalten.'}
mv('m-leg-curl-lying', {'A': lc0, 'B': lie_curl(120, near=lc0)},
   ('Bauchlage auf der Beinbeuger-Maschine, Knie knapp hinter der Polsterkante, Rolle hinten auf den Unterschenkeln über den Fersen, Hände an den Griffen.',
    LIE_TXT, 'Oberkörper, Becken und Oberschenkel bleiben auf dem Polster; nur die Knie bewegen sich, langsam zurück.', 'Körper liegt auf dem Polster.'),
   props=LIE_PROPS, cam={'cam': [-3.2, -1.2, 1.5], 'target': [0, -0.1, 0.65], 'lens': 44})


# ---------- Beinbeuger und Beinstrecker sitzend ----------
SEAT_H = (0.0, 0.08, 0.56)


def seat_pose(lean=-12, near=None, hands='side'):
    p, an = body(SEAT_H, lean, head=lean + 8)
    p = legs_dir(p, [0, -1, 0.0])
    p = dict(p, **_shift(an))
    if hands == 'side':
        sl, _ = shoulders(p, ROOT0)
        p = hands_w(p, ROOT0, [0.3, SEAT_H[1] - 0.05, 0.47], (0.5, 0.3, 0.3), hand=[0, -1, -0.2], near=near)
    return p


def shin_front(p, s, a, flex=True):
    """Unterschenkel bei gestrecktem Oberschenkel (waagrecht nach vorn): a = Winkel des Schienbeins zur Senkrechten
    (0 hängt, 90 waagrecht nach vorn), flex: negativ = unter den Sitz."""
    r = math.radians(a)
    sh = [0, -math.sin(r), -math.cos(r)]
    n = [0, -math.cos(r), math.sin(r)]
    p['shin' + s] = point('shin' + s, sh)
    p['foot' + s] = point('foot' + s, unit([n[i] + 0.15 * sh[i] for i in range(3)]))
    return p


def sit_curl(a, near=None, hands='side'):
    p = seat_pose(near=near, hands=hands)
    for s in 'LR':
        p = shin_front(p, s, a)
    return p


sc0 = sit_curl(86)
SK = knee_at(sc0)
SEAT_PROPS = [box([0, SEAT_H[1] - 0.05, 0.25], [0.22, 0.26, 0.25], DARK),
              pad([0, SEAT_H[1] + 0.22, 0.85], [0.22, 0.05, 0.32], rot=-12)]
SC_PROPS = SEAT_PROPS + [roller(off=(0, 0.02, -0.05)),
                         {'t': 'line', 'from': {'at': 'thighL', 'off': [0.13, 0.12, 0.09]}, 'to': {'at': 'thighR', 'off': [-0.13, 0.12, 0.09]}, 'r': 0.05, 'color': PADC},
                         {'t': 'line', 'from': [-0.27, SK[1], SK[2]], 'to': {'at': 'shinR', 'off': [-0.27, 0, -0.05]}, 'r': 0.022, 'color': DARK}]
mv('m-leg-curl-seated', {'A': sc0, 'B': sit_curl(-14, near=sc0)},
   ('Sitzend in der Beinbeuger-Maschine, Rücken am Polster, Rolle unter den Waden knapp über den Fersen, Knieauflage fest über den Knien, Hände an den Griffen, Beine gestreckt nach vorn.',
    {'A': 'Beine fast gestreckt nach vorn, Rolle unter den Waden.', 'B': 'Rolle so weit wie möglich nach hinten unter den Sitz gezogen, Knie stark gebeugt, kurz gehalten.'},
    'Oberkörper und Oberschenkel bleiben ruhig; nur die Knie bewegen sich, langsam zurück.', 'Gesäß auf dem Sitz, Oberschenkel unter der Knieauflage.'),
   props=SC_PROPS, cam=SEATCAM)

BAND_SEAT = [box([0, SEAT_H[1] - 0.02, 0.2], [0.18, 0.5, 0.2], '#2A3142'), box([0, -1.45, 0.25], [0.05, 0.05, 0.25], DARK)] + [
    {'t': 'line', 'from': [0, -1.42, 0.08], 'to': {'at': 'shin' + s, 'off': [0, 0.04, 0]}, 'band': True, 'r': 0.01} for s in 'LR']


def band_curl(a, lean, near=None):
    p, an = body(SEAT_H[:2] + (0.5,), lean, head=lean + 8)
    p = legs_dir(p, [0, -1, 0.04])
    p = dict(p, **_shift(an))
    p = hands_w(p, ROOT0, [0.24, SEAT_H[1] + 0.08, 0.42], (0.5, 0.3, 0.3), hand=[0, -1, -0.2], near=near)
    for s in 'LR':
        p = shin_front(p, s, a)
    return p


bc0 = band_curl(84, -4)
mv('m-leg-curl-band-seated', {'A': bc0, 'B': band_curl(-18, -14, near=bc0)},
   ('Auf einer Bank sitzen, ein Band ist vorn knapp über dem Boden befestigt und liegt hinter beiden Knöcheln; Beine gestreckt, Hände an der Bankkante.',
    {'A': 'Beine gestreckt nach vorn, Band gespannt.', 'B': 'Knie gegen das Band gebeugt, Füße unter die Bank gezogen, Oberkörper leicht zurückgelehnt; kurz gehalten.'},
    'Oberschenkel bleiben auf der Bank; langsam wieder strecken.', 'Gesäß auf der Bank, die Füße berühren den Boden nicht.'),
   props=BAND_SEAT, cam={'cam': [-3.0, -2.0, 1.3], 'target': [0, -0.3, 0.45], 'lens': 42}, extra={'equip': {}})


def leg_ext(al, ar, near=None):
    p = seat_pose(near=near)
    p = shin_front(p, 'L', al)
    return shin_front(p, 'R', ar)


le0 = leg_ext(2, 2)
EK = knee_at(le0)
EXT_PROPS = SEAT_PROPS + [roller(off=(0, -0.05, 0)),
                          {'t': 'line', 'from': [-0.27, EK[1], EK[2]], 'to': {'at': 'shinR', 'off': [-0.27, -0.05, 0]}, 'r': 0.022, 'color': DARK}]
EXT_TXT = {'A': 'Knie etwa 90 Grad gebeugt, Polster vorn auf den Unterschenkeln über den Füßen.', 'B': 'Beine ganz gestreckt, kurz gehalten.'}
mv('m-leg-extension', {'A': le0, 'B': leg_ext(88, 88, near=le0)},
   ('Sitzend am Beinstrecker, Rücken am Polster, Knie an der Drehachse, Polster vorn auf den Unterschenkeln knapp über den Füßen, Hände an den Griffen.',
    EXT_TXT, 'Oberkörper und Oberschenkel bleiben auf dem Sitz; langsam zurück, nicht unter 90 Grad.', 'Gesäß auf dem Sitz.'),
   props=EXT_PROPS, cam=SEATCAM)
EXT1_PROPS = SEAT_PROPS + [{'t': 'line', 'from': {'at': 'shinR', 'off': [0.0, -0.05, 0]}, 'to': {'at': 'shinR', 'off': [-0.2, -0.05, 0]}, 'r': 0.045, 'color': PADC},
                           {'t': 'line', 'from': [-0.27, EK[1], EK[2]], 'to': {'at': 'shinR', 'off': [-0.27, -0.05, 0]}, 'r': 0.022, 'color': DARK}]
mv('m-leg-extension-one', {'A': le0, 'B': leg_ext(2, 88, near=le0)},
   ('Sitzend am Beinstrecker, Rücken am Polster, Polster vorn am unteren rechten Schienbein, Hände an den Griffen.',
    {'A': 'Rechtes Knie etwa 90 Grad gebeugt.', 'B': 'Rechtes Bein ganz gestreckt, kurz gehalten; das linke Bein bleibt hängen.'},
    'Oberkörper ruhig; ohne Pause zurück, die Spannung bleibt; danach Seite wechseln.', 'Gesäß auf dem Sitz.'),
   props=EXT1_PROPS, cam=SEATCAM)


# ---------- Beinbeuger stehend (Maschine) ----------
PLAT = 0.1


def stand_curl(k, near=None):
    p, an = body((0.0, 0.06, 0.86 + PLAT), 30, head=20)
    p.update(stand_on(p, an, 'L', [0.11, 0.02, 0.066 + PLAT], B.knees(5), foot=[0.1, -1, -0.09]))
    a = math.radians(k)
    p['thighR'] = point('thighR', [-0.02, -0.38, -1])
    sh = [0, math.sin(a) - 0.38 * math.cos(a) * 0.0, -math.cos(a)]
    n = [0, -math.cos(a), -math.sin(a)]
    p['shinR'] = point('shinR', unit(sh))
    p['footR'] = point('footR', unit([n[i] + 0.1 * sh[i] for i in range(3)]))
    p = dict(p, **_shift(an))
    sl, _ = shoulders(p, ROOT0)
    return hands_w(p, ROOT0, [0.22, sl[1] - 0.3, sl[2] - 0.32], (0.5, 0.2, -0.6), hand=[0, -1, -0.2], near=near)


st0 = stand_curl(-10)
TK = knee_at(st0)
STAND_PROPS = [box([0, 0.02, PLAT / 2], [0.25, 0.3, PLAT / 2], '#33405A'), pad([-0.1, TK[1] - 0.08, TK[2] + 0.02], [0.08, 0.05, 0.12]),
               box([-0.1, TK[1] - 0.2, (TK[2]) / 2], [0.05, 0.05, TK[2] / 2], DARK),
               {'t': 'line', 'from': {'at': 'shinR', 'off': [0.06, 0.05, 0.0]}, 'to': {'at': 'shinR', 'off': [-0.14, 0.05, 0.0]}, 'r': 0.045, 'color': PADC},
               {'t': 'line', 'from': [-0.22, TK[1], TK[2]], 'to': {'at': 'shinR', 'off': [-0.2, 0.05, 0.0]}, 'r': 0.022, 'color': DARK}] + [
    {'t': 'line', 'from': [sx * 0.22, TK[1] - 0.3, 0.0], 'to': [sx * 0.22, TK[1] - 0.3, 0.98], 'r': 0.022, 'color': DARK} for sx in (-1, 1)]
mv('m-leg-curl-standing', {'A': st0, 'B': stand_curl(112, near=st0)},
   ('An der stehenden Beinbeuger-Maschine, linker Fuß auf der Plattform, Oberkörper etwa 30 Grad vorgeneigt, Hände an den Griffen; Vorderseite des rechten Oberschenkels am Polster, Rolle hinten über der rechten Ferse.',
    {'A': 'Rechtes Bein gestreckt.', 'B': 'Rechte Ferse so weit wie möglich zum Gesäß gebeugt, Oberschenkel bleibt am Polster; kurz gehalten.'},
    'Oberkörper bleibt vorgeneigt und ruhig; langsam strecken, danach Seite wechseln.', 'Linker Fuß steht flach auf der Plattform.'),
   props=STAND_PROPS, cam={'cam': [-3.3, -1.0, 1.4], 'target': [0, 0.0, 0.75], 'lens': 44})


# ---------- Brücke mit Fersen auf Gleitern bzw. auf dem Ball ----------
HEEL = [0, -0.55, 0.83]     # Ferse am Boden, Zehen zeigen nach oben


def bridge(hip_z, ank, foot=HEEL, near=None, sh=(0.42, 0.1)):
    """Rückenlage mit Schultern bei sh=(y, z), Hüfte auf Höhe hip_z, Sprunggelenke bei ank=(y, z)."""
    L = 0.5
    dz = sh[1] - hip_z
    dy = math.sqrt(max(L * L - dz * dz, 0.0))
    lean = -math.degrees(math.atan2(dy, dz))
    p, an = body((0.0, sh[0] - dy, hip_z), lean, head=lean + 20 if lean > -95 else -86)
    for s, sx in (('L', 1), ('R', -1)):
        p.update(stand_on(p, an, s, [sx * 0.12, ank[0], ank[1]], (sx * 0.1, -1, 0.6), foot=[sx * foot[0], foot[1], foot[2]] if foot[0] else foot))
    p = B.floor_arms(p, an, near)
    return dict(p, **_shift(an))


sl0 = bridge(0.42, (-0.3, 0.075))
SLIDERS = [{'t': 'line', 'from': {'at': 'shin' + s, 'off': [-0.05, -0.02, -0.07]}, 'to': {'at': 'shin' + s, 'off': [0.05, -0.02, -0.07]}, 'r': 0.045, 'color': '#5A6478'} for s in 'LR']
mv('m-slider-hamstring-curl', {'A': sl0, 'B': bridge(0.24, (-0.86, 0.075), near=sl0)},
   ('Rückenlage, Fersen auf zwei Gleitscheiben, Arme neben dem Körper; die Hüfte ist in die Brücke gehoben.',
    {'A': 'Brücke: Knie gebeugt, Fersen nah am Gesäß.', 'B': 'Fersen nach vorn geschoben, Beine fast gestreckt, die Hüfte bleibt vom Boden abgehoben.'},
    'Schultern und Arme bleiben am Boden; mit den Beinbeugern zurück zum Gesäß ziehen.', 'Schultern, Arme und Fersen bleiben am Boden.'),
   props=SLIDERS, cam=FLOORCAM, ground='floor', seq=[['A', 'B', 30], ['B', 'B', 4], ['B', 'A', 22], ['A', 'A', 6]])

BALL_R = 0.3


def ball_curl(k, near=None):
    if k == 'A':
        p = bridge(0.31, (-0.82, 2 * BALL_R + 0.04), foot=[0, -0.35, 0.94], near=near)
        c = (0.0, -0.82, BALL_R)
    else:
        p = bridge(0.5, (-0.36, 2 * BALL_R - 0.02), foot=[0, -1, 0.1], near=near)
        c = (0.0, -0.48, BALL_R)
    return dict(p, ballx=c[0], bally=c[1], ballz=c[2])


bl0 = ball_curl('A')
mv('m-ball-leg-curl', {'A': bl0, 'B': ball_curl('B', near=bl0)},
   ('Rückenlage, Arme neben dem Körper, Fersen bzw. Knöchel liegen oben auf einem Gymnastikball, Beine gestreckt; die Hüfte ist angehoben.',
    {'A': 'Beine gestreckt auf dem Ball, Körper von den Schultern bis zu den Fersen in einer Linie.', 'B': 'Knie gebeugt, Ball mit den Fußsohlen so nah wie möglich zum Gesäß gerollt, Hüfte hoch.'},
    'Gewicht auf Schulterblättern und Füßen; die Hüfte sinkt nicht ab; kurz halten und zurückrollen.', 'Schultern und Arme am Boden, Füße auf dem Ball.'),
   props=[{'t': 'ball', 'r': BALL_R, 'pt': 'ball', 'color': '#2B3A55'}], cam=FLOORCAM, ground='floor',
   seq=[['A', 'B', 22], ['B', 'B', 6], ['B', 'A', 24], ['A', 'A', 6]])


# ---------- Drehung um das feste Knie: Glute-Ham-Raise, Nordic Curl, Reverse Nordic ----------
def pivot(theta, knee, shin, foot, arms='cross', hip_flex=0.0, near=None, hands=None):
    """Körper gestreckt in einer Linie vom Knie zum Kopf; theta = Winkel der Oberschenkel zur Waagrechten (90 aufrecht,
    0 waagrecht nach vorn, über 90 nach hinten geneigt); hip_flex beugt den Rumpf zusätzlich nach vorn."""
    t = math.radians(theta)
    lean = 90 - theta + hip_flex
    p, an = body((0.0, 0.0, 1.0), lean, head=lean - 8)
    for s in 'LR':
        p['thigh' + s] = point('thigh' + s, [0, math.cos(t), -math.sin(t)])
        p['shin' + s] = point('shin' + s, shin)
        p['foot' + s] = point('foot' + s, foot)
    p = pin(dict(p, **_shift(an)), 'thighL', [0.1, knee[0], knee[1]])
    if hands:
        return hands(p, near)
    return carry(arms)(p, ROOT0, near=near)


# Glute-Ham-Raise am Gerät: Knie knapp hinter dem Polster, Füße an der Fußplatte zwischen den Rollen
GK = (0.0, 0.95)
GH_SHIN = unit([0, 1, -0.15])
GH = {'A': pivot(2, GK, GH_SHIN, [0, 0.1, -1]), 'B': pivot(88, GK, GH_SHIN, [0, 0.1, -1])}
GH['B'] = pivot(88, GK, GH_SHIN, [0, 0.1, -1], near=GH['A'])
GHD = [pad([0, GK[0] - 0.12, GK[1] - 0.12], [0.18, 0.14, 0.07]), box([0, GK[0] - 0.12, (GK[1] - 0.19) / 2], [0.06, 0.06, (GK[1] - 0.19) / 2], DARK),
       box([0, GK[0] + 0.42, GK[1] - 0.12], [0.16, 0.02, 0.14], DARK), box([0, GK[0] + 0.25, (GK[1] - 0.2) / 2], [0.05, 0.3, 0.05], DARK),
       roller('shinL', 'shinR', w=0.14, r=0.04, off=(0, -0.02, 0.06))]
mv('m-glute-ham-raise', GH,
   ('Im Glute-Ham-Gerät, Bauchlage, Knie knapp hinter dem Polster, Füße gegen die Fußplatte zwischen den Rollen, Arme vor der Brust verschränkt; Start unten mit waagrechtem Körper.',
    {'A': 'Körper waagrecht nach vorn, Hüfte gestreckt.', 'B': 'Über die Knie aufgerichtet, bis der Körper aufrecht ist; Hüfte bleibt gestreckt.'},
    'Rücken gerade, keine Beugung in der Hüfte; Zehen gegen die Platte drücken, kontrolliert absenken.', 'Knie auf dem Polster, Füße an der Fußplatte.'),
   props=GHD, cam={'cam': [-3.2, -1.6, 1.6], 'target': [0, -0.2, 0.95], 'lens': 44},
   seq=[['A', 'A', 6], ['A', 'B', 26], ['B', 'B', 6], ['B', 'A', 34]])

# Nordic Curl am Boden: Füße fixiert, langsam nach vorn fallen lassen, mit den Händen abfangen, abdrücken
NK = (0.0, 0.042)
N_SHIN = [0, 1, 0.03]
N_FOOT = [0, 1, -0.15]


def catch(z):
    def f(p, near):
        sl, _ = shoulders(p, ROOT0)
        return hands_w(p, ROOT0, [0.2, sl[1] - 0.1, z], (0.4, 0.6, 0.6), hand=[0, -1, 0], near=near)
    return f


NO = {'A': pivot(90, NK, N_SHIN, N_FOOT)}
NO['M'] = pivot(60, NK, N_SHIN, N_FOOT, near=NO['A'])  # Zwischenstand: Knie bleiben beim Absenken auf der Matte
NO['B'] = pivot(30, NK, N_SHIN, N_FOOT, hands=catch(0.2), near=NO['A'])
NO['C'] = pivot(14, NK, N_SHIN, N_FOOT, hands=catch(0.072), near=NO['B'])
ANKLE_BAR = [roller('shinL', 'shinR', w=0.16, r=0.035, off=(0, 0.0, 0.06)), box([0.0, 0.42, 0.06], [0.3, 0.12, 0.06], '#2A3142')]
NO_TXT = {'A': 'Aufrechter Kniestand, Hüfte gestreckt, Arme vor der Brust verschränkt.', 'B': 'Körper gestreckt langsam nach vorn abgesenkt, Hüfte bleibt gestreckt; die Hände lösen sich und gehen nach vorn.',
          'C': 'Mit den Händen am Boden abgefangen.'}
mv('m-nordic-curl', NO,
   ('Kniend auf einer weichen Matte, die Fersen werden von einem Partner bzw. einer Halterung festgehalten, Oberkörper und Oberschenkel aufrecht.',
    NO_TXT, 'Keine Beugung in der Hüfte; so langsam wie möglich fallen lassen, mit den Händen leicht abdrücken und zurück in den Kniestand.',
    'Knie und Unterschenkel auf der Matte, Füße fixiert.'),
   props=ANKLE_BAR, cam={'cam': [-3.1, -2.0, 1.3], 'target': [0, -0.3, 0.45], 'lens': 42},
   seq=[['A', 'A', 4], ['A', 'B', 44, ['M']], ['B', 'C', 10], ['C', 'C', 4], ['C', 'B', 12], ['B', 'A', 26, ['M']]])

# Natural Glute-Ham-Raise: Knie auf dem Sitz, Knöchel unter dem Beinpolster, ohne Hände
QK = (0.0, 0.5)
NG = {'A': pivot(90, QK, N_SHIN, N_FOOT)}
NG['B'] = pivot(8, QK, N_SHIN, N_FOOT, near=NG['A'])
NGH = [pad([0, QK[0] + 0.22, QK[1] - 0.09], [0.2, 0.3, 0.04]), box([0, QK[0] + 0.22, (QK[1] - 0.13) / 2], [0.08, 0.08, (QK[1] - 0.13) / 2], DARK),
       roller('shinL', 'shinR', w=0.16, r=0.05, off=(0, 0.0, 0.08))]
mv('m-natural-ghr', NG,
   ('Rücklings zur Latzugmaschine bzw. Scottbank: Knie auf dem Sitz, Knöchel unter dem Beinpolster, aufrechte Haltung, Arme vor der Brust verschränkt.',
    {'A': 'Aufrechter Kniestand, Hüfte gestreckt.', 'B': 'Kontrolliert nach vorn abgesenkt, bis die Knie fast ganz gestreckt sind.'},
    'Hüfte bleibt gestreckt, Rücken gerade; kontrolliert wieder hoch in den Kniestand.', 'Knie auf dem Sitz, Knöchel unter dem Polster.'),
   props=NGH, cam={'cam': [-3.2, -2.0, 1.5], 'target': [0, -0.3, 0.75], 'lens': 42}, seq=SLOW)

# Reverse Nordic: Körper aus dem Kniestand gestreckt nach hinten neigen
RN = {'A': pivot(90, NK, N_SHIN, N_FOOT)}
RN['B'] = pivot(132, NK, N_SHIN, N_FOOT, near=RN['A'])
mv('m-reverse-nordic', RN,
   ('Aufrecht auf einer Matte knien, Knie hüftbreit, Fußrücken am Boden, Arme vor der Brust verschränkt.',
    {'A': 'Aufrechter Kniestand.', 'B': 'Ganzer Körper von den Knien bis zum Kopf in einer Linie nach hinten geneigt.'},
    'Hüfte bleibt gestreckt; langsam nach hinten, mit den vorderen Oberschenkeln zurück.', 'Knie, Unterschenkel und Fußrücken auf der Matte.'),
   cam={'cam': [-3.2, -1.6, 1.2], 'target': [0, 0.1, 0.5], 'lens': 42}, ground='clamp', seq=SLOW)

# Sissy Squat ohne Gewicht: eine Hand am Pfosten, die andere vor der Brust
mv('m-sissy-squat', {'A': B.sissy('A'), 'B': B.sissy('B')},
   ('Aufrecht, Füße hüftbreit, die linke Hand hält sich an einem Pfosten fest, die rechte Hand liegt vor der Brust.',
    {'A': 'Aufrecht stehend.', 'B': 'Auf den Fußballen, Knie weit nach vorn, Oberkörper nach hinten geneigt; Knie, Hüfte und Schultern in einer Linie.'},
    'Hüfte bleibt gestreckt; mit den vorderen Oberschenkeln zurück in den Stand.', 'Füße am Boden, unten auf den Fußballen.'),
   props=[box([0.5, 0.0, 1.1], [0.035, 0.035, 1.1], DARK)], cam=B.FRONT, ground='clamp', seq=[['A', 'B', 26], ['B', 'B', 4], ['B', 'A', 22], ['A', 'A', 6]])


# ---------- Abduktion und Adduktion im Stand (Körpergewicht, Kabel, Band) ----------
def side_leg(d, hold='L', near=None, cross=False):
    """Stand auf dem linken Bein; rechtes Bein hängt (d=None) bzw. gestreckt in Richtung d; eine Hand hält sich fest
    (hold='L' an einer Stütze links, 'R' am Gerät rechts), die andere liegt an der Hüfte."""
    p, an = body((0.0, 0.0, 0.87), 2)
    p.update(stand_on(p, an, 'L', [0.1, 0.0, 0.062], (0.1, -1, 0), foot=[0.1, -1, -0.09]))
    if d is None:
        p.update(stand_on(p, an, 'R', [-0.1, 0.02, 0.1], (-0.1, -1, 0), foot=[-0.1, -1, -0.25]))
    else:
        p = legs_dir(p, unit(d), foot=[0.0, -1, -0.1], sides='R')
    p = dict(p, **_shift(an))
    sl, sr = shoulders(p, ROOT0)
    if hold == 'L':
        p = hands_w(p, ROOT0, [0.58, sl[1] - 0.02, 1.0], (0.2, 0.3, -1), hand=[0.3, -1, 0], sides='L', near=near)
        p = arms_c(p, ROOT0, B.HIPS[0], B.HIPS[1], sides='R', near=near)
    else:
        p = hands_w(p, ROOT0, [-0.62, sr[1] - 0.02, 1.0], (-0.2, 0.3, -1), hand=[-0.3, -1, 0], sides='R', near=near)
        p = arms_c(p, ROOT0, B.HIPS[0], B.HIPS[1], sides='L', near=near)
    return p


ab0 = side_leg(None)
POST_L = [box([0.66, 0.0, 0.55], [0.04, 0.04, 0.55], DARK)]
TOWER_L = [box([0.78, 0.0, 1.05], [0.12, 0.2, 1.05], DARK), {'t': 'line', 'from': [0.66, -0.02, 0.1], 'to': {'at': 'shinR', 'off': [0, -0.02, 0.02]}}]
BAND_L = POST_L + [{'t': 'line', 'from': [0.63, 0.0, 0.1], 'to': {'at': 'shinR', 'off': [0, -0.02, 0.02]}, 'band': True, 'r': 0.01}]
ABD_TXT = {'A': 'Rechtes Bein hängt neben dem Standbein, Fuß knapp über dem Boden.', 'B': 'Rechtes Bein gestreckt etwa 35 Grad seitlich abgespreizt, Zehen nach vorn; kurz gehalten.'}
mv('m-hip-abduction-standing', {'A': ab0, 'B': side_leg([-0.57, 0.0, -0.82], near=ab0)},
   ('Aufrecht auf dem linken Bein, die linke Hand hält eine Stütze (beim Kabelzug: das Gerät, Manschette am rechten Knöchel, Kabel läuft vor dem Standbein), die rechte Hand an der Hüfte.',
    ABD_TXT, 'Oberkörper bleibt aufrecht und kippt nicht zur Seite; langsam zurück, danach Seite wechseln.'),
   props=POST_L, cam=FACE, ground='clamp', extra={'equip': {'cable': TOWER_L, 'band': BAND_L}})

TOWER_R = [box([-0.82, 0.0, 1.05], [0.12, 0.2, 1.05], DARK), {'t': 'line', 'from': [-0.7, -0.02, 0.1], 'to': {'at': 'shinR', 'off': [0, -0.02, 0.02]}}]
BAND_R = [box([-0.72, 0.0, 0.55], [0.04, 0.04, 0.55], DARK), {'t': 'line', 'from': [-0.69, 0.0, 0.1], 'to': {'at': 'shinR', 'off': [0, -0.02, 0.02]}, 'band': True, 'r': 0.01}]
ad0 = side_leg([-0.45, 0.0, -0.89], hold='R')
mv('m-hip-adduction-standing', {'A': ad0, 'B': side_leg([0.2, -0.24, -0.95], hold='R', near=ad0)},
   ('Seitlich zum unteren Kabelzug bzw. Pfosten (rechts), Manschette bzw. Band am rechten Knöchel, die rechte Hand hält sich fest, die linke an der Hüfte; Stand auf dem linken Bein.',
    {'A': 'Rechtes Bein vom Zug seitlich nach außen gezogen.', 'B': 'Rechtes Bein gestreckt vor dem Standbein vorbei zur linken Seite geführt; kurz gehalten.'},
    'Oberkörper aufrecht, das Bein bleibt gestreckt; langsam zurück, danach Seite wechseln.'),
   props=TOWER_R, cam=FACE, ground='clamp', extra={'equip': {'band': BAND_R, 'cable': TOWER_R}})


# ---------- Abduktoren- und Adduktorenmaschine, sitzend mit Miniband ----------
def seat_spread(s, near=None, band=False):
    """Sitzend, Knie etwa 90 Grad; Oberschenkel um s Grad je Seite gespreizt. Maschine: Unterschenkel hängen an den
    Polstern mit; band: Füße bleiben hüftbreit am Boden stehen."""
    p, an = body((0.0, 0.08, 0.53 if band else 0.56), -8 if not band else 2, head=0)
    r = math.radians(s)
    for side_, sx in (('L', 1), ('R', -1)):
        if band:
            p.update(stand_on(p, an, side_, [sx * 0.13, -0.38, 0.062], (sx * math.tan(r) * 1.4, -1, 0.15), foot=[sx * 0.1, -1, -0.09]))
        else:
            p['thigh' + side_] = point('thigh' + side_, [sx * math.sin(r), -math.cos(r), -0.02])
            p['shin' + side_] = point('shin' + side_, [sx * 0.05, -0.08, -1])
            p['foot' + side_] = point('foot' + side_, [sx * 0.1, -1, -0.15])
    p = dict(p, **_shift(an))
    y = 0.02
    return hands_w(p, ROOT0, [0.3, y, 0.46 if not band else 0.43], (0.5, 0.3, 0.3), hand=[0, -1, -0.2], near=near)


def knee_pads(inside):
    o = -1 if inside else 1
    return [{'t': 'line', 'from': {'at': 'thigh' + s, 'off': [sx * o * 0.08, 0.16, 0]}, 'to': {'at': 'thigh' + s, 'off': [sx * o * 0.08, -0.02, 0]}, 'r': 0.05,
             'color': PADC} for s, sx in (('L', 1), ('R', -1))] + [
        {'t': 'line', 'from': {'at': 'shin' + s, 'off': [sx * 0.06, -0.06, 0.02]}, 'to': {'at': 'shin' + s, 'off': [-sx * 0.04, -0.06, 0.02]}, 'r': 0.02, 'color': DARK}
        for s, sx in (('L', 1), ('R', -1))]


SEAT_AB = [box([0, 0.06, 0.25], [0.22, 0.24, 0.25], DARK), pad([0, 0.28, 0.85], [0.22, 0.05, 0.32], rot=-8)]
ma0 = seat_spread(4)
mv('m-abductor-machine', {'A': ma0, 'B': seat_spread(30, near=ma0)},
   ('Sitzend in der Abduktoren-Maschine, Rücken am Polster, Außenseiten der Knie an den Polstern, Füße auf den Fußstützen, Hände an den Griffen.',
    {'A': 'Knie geschlossen.', 'B': 'Knie gegen den Widerstand auseinandergedrückt; kurz gehalten.'},
    'Oberkörper bleibt ruhig am Polster; kontrolliert schließen.', 'Gesäß auf dem Sitz, Füße auf den Stützen.'),
   props=SEAT_AB + knee_pads(False), cam={'cam': [0.9, -3.4, 1.7], 'target': [0, -0.2, 0.6], 'lens': 44})
md0 = seat_spread(32)
mv('m-adductor-machine', {'A': md0, 'B': seat_spread(4, near=md0)},
   ('Sitzend in der Adduktoren-Maschine, Rücken am Polster, Innenseiten der Knie an den Polstern, Beine weit gespreizt, Hände an den Griffen.',
    {'A': 'Beine weit gespreizt.', 'B': 'Knie gegen den Widerstand zusammengedrückt; kurz gehalten.'},
    'Oberkörper bleibt ruhig am Polster; kontrolliert wieder öffnen.', 'Gesäß auf dem Sitz, Füße auf den Stützen.'),
   props=SEAT_AB + knee_pads(True), cam={'cam': [0.9, -3.4, 1.7], 'target': [0, -0.2, 0.6], 'lens': 44})
sb0 = seat_spread(6, band=True)
MINI_KNEE = [{'t': 'line', 'from': {'at': 'thighL', 'off': [0.06, 0.05, 0.0]}, 'to': {'at': 'thighR', 'off': [-0.06, 0.05, 0.0]}, 'band': True, 'r': 0.012}]
mv('m-seated-abduction-band', {'A': sb0, 'B': seat_spread(26, band=True, near=sb0)},
   ('Aufrecht auf einer Bank sitzen, Füße hüftbreit flach am Boden, Miniband knapp über den Knien, Hände am Sitz.',
    {'A': 'Knie hüftbreit, Band leicht gespannt.', 'B': 'Knie gegen das Band nach außen gedrückt, die Füße bleiben stehen; kurz gehalten.'},
    'Oberkörper aufrecht, Füße bleiben am Boden; langsam zurück.', 'Gesäß auf der Bank, Füße flach am Boden.'),
   props=[box([0, 0.08, 0.22], [0.25, 0.2, 0.22], '#2A3142')] + MINI_KNEE, cam={'cam': [0.9, -3.4, 1.6], 'target': [0, -0.2, 0.5], 'lens': 44},
   ground='clamp')


# ---------- Seitlage links (stehend beschrieben, dann mit tilt auf die linke Seite gelegt) ----------
def side_lying(legs, near=None):
    p, an = body((0.0, 0.0, 0.9), 0, head=0)
    p = legs(p, an)
    for b in ('upperarmL', 'forearmL', 'handL'):
        p[b] = point(b, [0.08, -0.05, 1])          # unterer Arm lang über dem Kopf, der Kopf liegt darauf
    H = fk(p, an)
    c = H['chest'][1]
    p.update(B.reach(p, an, 'R', [c[0] + 0.12, c[1] - 0.3, c[2] - 0.12], [-0.6, -0.2, 0.3], hand=[0, -1, 0.2], near=near))
    p = tilt(p, gy=90)
    return dict(p, **_shift(an))


def clam_legs(alpha, target=None):
    def f(p, an):
        for s in 'LR':
            p['thigh' + s] = point('thigh' + s, [0, -0.707, -0.707])
            p['shin' + s] = point('shin' + s, [0, 0.707, -0.707])
            p['foot' + s] = point('foot' + s, [0, -0.6, -0.8])
        if alpha:
            a = math.radians(alpha)
            ank = fk(p, an)['shinR'][1]
            p.update(stand_on(p, an, 'R', list(ank), [-math.sin(a), -0.707 * math.cos(a), -0.707 * math.cos(a)], foot=[0, -0.6, -0.8]))
        return p
    return f


cl0 = side_lying(clam_legs(0))
CLAM_CAM = {'cam': [-0.6, -3.4, 1.9], 'target': [0, 0.0, 0.25], 'lens': 40}
CLAM_TXT = {'A': 'Seitlage links, Hüfte etwa 45 Grad und Knie etwa 90 Grad gebeugt, Beine übereinander.',
            'B': 'Oberes Knie so weit wie möglich nach oben geöffnet, die Füße bleiben zusammen; kurz gehalten.'}
mv('m-clamshell', {'A': cl0, 'B': side_lying(clam_legs(42), near=cl0)},
   ('Auf der linken Seite liegen, Kopf auf dem unteren Arm, Hüfte und Knie gebeugt, Beine und Füße übereinander; die rechte Hand stützt vor der Brust (beim Band: Miniband über den Knien).',
    CLAM_TXT, 'Becken dreht nicht nach hinten, die Füße bleiben zusammen; langsam schließen, danach Seite wechseln.',
    'Linke Körperseite, unterer Arm und unteres Bein liegen am Boden.'),
   cam=CLAM_CAM, ground='floor', extra={'equip': {'band': [{'t': 'line', 'from': {'at': 'thighL', 'off': [0, 0.04, 0]}, 'to': {'at': 'thighR', 'off': [0, 0.04, 0]}, 'band': True, 'r': 0.012}]}})


def straight_legs(beta):
    def f(p, an):
        p = legs_dir(p, [0, 0, -1], foot=[0, -1, -0.1], sides='L')
        b = math.radians(beta)
        return legs_dir(p, [-math.sin(b), 0, -math.cos(b)], foot=[0, -1, -0.1], sides='R')
    return f


sa0 = side_lying(straight_legs(0))
mv('m-side-lying-abduction', {'A': sa0, 'B': side_lying(straight_legs(40), near=sa0)},
   ('Auf der linken Seite liegen, Kopf auf dem unteren Arm, beide Beine gestreckt übereinander, die rechte Hand vor der Brust am Boden.',
    {'A': 'Beine gestreckt übereinander.', 'B': 'Oberes Bein gestreckt etwa 40 Grad angehoben, Zehen nach vorn; kurz gehalten.'},
    'Becken bleibt senkrecht, das Bein bleibt in Linie mit dem Körper; langsam absenken, danach Seite wechseln.',
    'Linke Körperseite, unterer Arm und unteres Bein liegen am Boden.'),
   cam=CLAM_CAM, ground='floor')


# ---------- Rückenlage: Beine mit Band auseinanderführen ----------
def supine_spread(s, near=None):
    p, an = body((0.0, 0.0, 0.12), -90, head=-86)
    r = math.radians(s)
    p = legs_dir(p, [math.sin(r), -math.cos(r), 0.02], foot=[0.1, -0.3, 1], sides='L')
    p = legs_dir(p, [-math.sin(r), -math.cos(r), 0.02], foot=[-0.1, -0.3, 1], sides='R')
    p = B.floor_arms(p, an, near)
    return dict(p, **_shift(an))


ss0 = supine_spread(3)
ANKLE_BAND = [{'t': 'line', 'from': {'at': 'shinL', 'off': [0, 0.0, 0.0]}, 'to': {'at': 'shinR', 'off': [0, 0.0, 0.0]}, 'band': True, 'r': 0.012}]
mv('m-supine-abduction', {'A': ss0, 'B': supine_spread(22, near=ss0)},
   ('Rückenlage, Beine gestreckt, ein Widerstandsband um beide Knöchel, Arme neben dem Körper.',
    {'A': 'Beine geschlossen, Zehen nach oben.', 'B': 'Beide Beine gestreckt gegen das Band auseinandergeführt; kurz gehalten.'},
    'Becken und Rücken bleiben ruhig am Boden; langsam wieder schließen.', 'Rücken, Becken und Fersen liegen am Boden.'),
   props=ANKLE_BAND, cam={'cam': [1.2, -3.0, 2.2], 'target': [0, -0.2, 0.1], 'lens': 40}, ground='floor')


# ---------- Vierfüßlerstand: Fire Hydrant ----------
def hydrant(beta, near=None):
    p = B.quad(near=near)
    b = math.radians(beta)
    p['thighR'] = point('thighR', [-math.sin(b), 0.0, -math.cos(b)])
    p['shinR'] = point('shinR', [0, 1, 0.0])
    p['footR'] = point('footR', [0, 0.95, -0.3])
    return p


hy0 = hydrant(0)
hy0 = B.quad()
mv('m-fire-hydrant', {'A': hy0, 'B': hydrant(72, near=hy0)},
   ('Vierfüßlerstand, Hände unter den Schultern, Knie unter der Hüfte, Miniband knapp über den Knien.',
    {'A': 'Vierfüßlerstand.', 'B': 'Rechtes Bein mit 90 Grad gebeugtem Knie seitlich angehoben, Oberschenkel etwa waagrecht; kurz gehalten.'},
    'Rücken gerade, Becken bleibt waagrecht und kippt nicht; langsam absenken, danach Seite wechseln.', 'Hände und linkes Knie bleiben am Boden.'),
   props=[{'t': 'line', 'from': {'at': 'thighL', 'off': [0, -0.04, 0.03]}, 'to': {'at': 'thighR', 'off': [0, -0.04, 0.03]}, 'band': True, 'r': 0.012}],
   cam={'cam': [-1.6, 2.8, 1.5], 'target': [0, 0.0, 0.35], 'lens': 40}, ground='floor')


# ---------- Monster Walk: kleine Schritte nach vorn, Bänder um Knöchel und Knie ----------
MW_FOOT = B.stance(0.2, 8)[1]


def monster(ly, ry, lz=0.062, rz=0.062):
    return B.pose2((0.0, 0.02, 0.76), 16, (0.2, ly, lz), (-0.2, ry, rz), pole=B.knees(14), foot=MW_FOOT, load='hips')


MW = {'A': monster(-0.16, 0.16), 'B': monster(0.0, 0.0, rz=0.12), 'C': monster(0.16, -0.16), 'D': monster(0.0, 0.0, lz=0.12)}
MW_BANDS = [{'t': 'line', 'from': 'shinL', 'to': 'shinR', 'band': True, 'r': 0.012},
            {'t': 'line', 'from': {'at': 'thighL', 'off': [0.03, 0.03, 0.02]}, 'to': {'at': 'thighR', 'off': [-0.03, 0.03, 0.02]}, 'band': True, 'r': 0.012}]
mv('m-monster-walk', MW,
   ('Ein Band um beide Knöchel und eines um beide Knie, schulterbreit in halber Hocke, Hände an den Hüften; die Bänder sind gespannt.',
    {'A': 'Linker Fuß vorn.', 'B': 'Rechter Fuß schreitet kurz angehoben nach vorn.', 'C': 'Rechter Fuß vorn.', 'D': 'Linker Fuß schreitet nach vorn.'},
    'Kurze Schritte, die Füße bleiben schulterbreit und die Bänder gespannt, halbe Hocke beibehalten; nach einigen Schritten rückwärts zurück (auf der Stelle gezeigt).'),
   props=MW_BANDS, cam={'cam': [2.6, -2.6, 1.3], 'target': [0, 0, 0.7], 'lens': 46}, ground='clamp', seq=[['A', 'B', 10], ['B', 'C', 10], ['C', 'D', 10], ['D', 'A', 10]] * 3)
