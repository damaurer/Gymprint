"""Neubau nach den Bewegungsabläufen (Epic #1861), Muster core_flexion. Je Übung eine Bewegung a-<slug> nach
docs/bewegungsablaeufe/core_flexion/<slug>.md; SOLL hält die Werte der Beschreibung fest, bauen.py misst nach.
"""
import math

import geraete as G
from ablauf_lib import ROOT0, dir_to, joint

M = {}
SPEC = {}
SOLL = {}


def mv(slug, poses, spec, seq, cam, props=(), ground='none', soll=None):
    mid = 'a-' + slug[3:]
    M[mid] = dict(cam, anchor=ROOT0, ground=ground, hold='none', props=list(props), poses=poses, seq=seq, slug=slug)
    SPEC[mid] = {'start': spec[0], 'pose': spec[1], 'ruhig': spec[2], 'boden': spec[3]}
    SOLL[mid] = soll or {}


def timed(keys, end):
    """[(Bild, Name, Pose)] → (Posen, [(Name, Dauer)])."""
    out = [(n, (keys[i + 1][0] if i + 1 < len(keys) else end) - f, p) for i, (f, n, p) in enumerate(keys)]
    return {n: p for n, _, p in out}, [(n, d) for n, d, _ in out]


def seq_of(keys):
    """[(Name, Bilder bis zur nächsten)] → Folge als Schleife."""
    return [[k, keys[(i + 1) % len(keys)][0], f] for i, (k, f) in enumerate(keys)]


# ---------- Rückenlage und Aufrollen ----------
# Rückenlage wie ablauf_jump.su_body (ablauf_knee_flexion.supine: Kopf +y, Füße −y), Knie 90°, Füße flach. cf_curl hebt
# den Rumpf um die Hüftgelenke (theta, Lende bis Brust starr) und beugt die Brustwirbelsäule um thor (Drehung von Brust,
# Hals, Kopf, Schultergürtel und Armen um die Querachse am Brustansatz).
UPPER = ['chest', 'upperchest', 'neck', 'head'] + [b + s for s in 'LR' for b in ('clav', 'upperarm', 'forearm', 'hand')]


def cf_base(knee=90.0):
    from ablauf_knee_flexion import supine, shin_to_floor, _bis, _knee
    beta = _bis(lambda b: _knee(shin_to_floor(supine(0, b), 0.088, -8.5)) - knee, 20.0, 75.0)
    return shin_to_floor(supine(0, beta), 0.088, -8.5)


def cf_sit(base, theta, head=0.0):
    from lib import tilt
    from ablauf_lib import body
    hb = [(joint(base, 'thighL')[i] + joint(base, 'thighR')[i]) / 2 for i in range(3)]
    p = body((0.0, 0.0, 0.9), theta, head=theta + head)
    p = dict(tilt(p, gx=-90), dx=0.0, dy=0.0, dz=0.0)
    h = [(joint(p, 'thighL')[i] + joint(p, 'thighR')[i]) / 2 for i in range(3)]
    p = dict(p, dx=hb[0] - h[0], dy=hb[1] - h[1], dz=hb[2] - h[2])
    for b in ('thigh', 'shin', 'foot'):
        for sd in 'LR':
            p[b + sd] = base[b + sd]
    for sd in 'LR':
        for b in ('upperarm', 'forearm', 'hand'):
            p[b + sd] = base[b + sd]
    return p


def cf_curl(base, theta, thor, head=0.0):
    from ablauf_lib import turn
    p = cf_sit(base, theta, head)
    return turn(p, UPPER, thor, 'x') if thor else p


def temples(p):
    """Fingerspitzen an den Schläfen, Ellbogen seitlich."""
    from ablauf_lib import hand_to
    from lib import fk
    f = fk(p, ROOT0)
    h0, h1 = f['head']
    u = [h1[i] - h0[i] for i in range(3)]
    for sd, sx in (('L', 1), ('R', -1)):
        t = [h0[i] + 0.45 * u[i] for i in range(3)]
        t[0] += sx * 0.11
        p = hand_to(p, sd, t, [sx * 1.0, 0.0, 0.0])
    return p


def foot_roll(base, r=0.075):
    """Feste Fußrolle über dem Rist: Polsterrolle Ø 15 cm quer, Unterkante 10 cm über dem Boden, Ständer außen."""
    a = joint(base, 'footR')
    y, z = a[1] - 0.07, 0.10 + r
    out = [G.rohr([-0.25, y, z], [0.25, y, z], r, G.POLSTER)]
    for sx in (1, -1):
        out.append(G.rohr([sx * 0.27, y, z], [sx * 0.27, y, 0.0], 0.02, G.SCHWARZ, 0.3))
        out.append(G.quader(sx * 0.27 - 0.04, sx * 0.27 + 0.04, y - 0.15, y + 0.15, 0.0, 0.02, G.SCHWARZ))
    return out


def mat(base):
    return G.matte((0.0, joint(base, 'thighR')[1] + 0.05), 'y')


# ---------- #2399 3/4-Sit-up ----------
# Füße unter der Rolle, Hände an den Schläfen. Brustwirbelsäule rollt zuerst ein (35°), dann hebt der Rumpf um die
# Hüftgelenke bis zur Linie Hüfte–Schulter 50° (Schultergelenke 9 → 45 cm, Hüfte 41 → 90°). 1,2 s auf, 0,2 s oben,
# 1,4 s ab.
SU_UP = 32.0


def su34_poses():
    base = cf_base()

    def at(th, tr):
        return temples(cf_curl(base, round(th, 3), round(tr, 3)))
    keys = []
    for f in (0, 5, 10, 15, 20, 25):
        e = 0.5 - 0.5 * math.cos(math.pi * f / 29)
        keys.append((f, 'A' if f == 0 else 'U%d' % f, at(SU_UP * e, 35.0 * min(1.0, f / 10.0))))
    keys.append((29, 'O', at(SU_UP, 35.0)))
    keys.append((34, 'O2', at(SU_UP, 35.0)))
    for f in (41, 48, 55, 61):
        e = 0.5 + 0.5 * math.cos(math.pi * (f - 34) / 33)
        keys.append((f, 'D%d' % f, at(SU_UP * e, 35.0 * min(1.0, (67 - f) / 10.0))))
    return timed(keys, 67), base


(_SU34, _SU34_KEYS), _SU34_B = su34_poses()
mv('ex-3-4-sit-up', _SU34,
   ('Rückenlage auf der Matte, Knie 90°, Füße unter einer festen Rolle; Fingerspitzen an den Schläfen, Ellbogen '
    'seitlich.',
    {'U10': 'Brustwirbelsäule rollt ein (35°), Kopf und Schultern lösen sich.',
     'O': 'Oben: Rumpf 50° gegen den Boden, Hüfte 90° gebeugt, Schultergelenke 45 cm hoch.',
     'D48': 'Langsam ablegen, Wirbel für Wirbel.'},
    'Füße, Gesäß.',
    'Ganz aufsitzen.'),
   seq_of(_SU34_KEYS),
   {'cam': [-3.4, -0.1, 0.60], 'target': [0.0, -0.1, 0.35], 'lens': 35},
   props=[mat(_SU34_B)] + foot_roll(_SU34_B), ground='floor',
   soll={'O': {'huefteR': (90, 4), 'knieR': (90, 2)}})


# ---------- #2400 Bauchmaschine (Crunch) ----------
# Sitz 45 cm, Hüftgelenk 53 cm, Rücken an der Lehne; Oberschenkel fast waagrecht, Schienbeine senkrecht, Füße auf der
# Fußplatte unter den Rollen. Einrollen: Hüfte 10°, Lende 10°, Brust 35° (Drehungen um die Querachse); die Hände bleiben
# an den Griffen neben dem Kopf, die Oberarme an den Polstern; Hebel und Polster folgen den Pose-Punkten (Hebel 45°).
AB_HIP = (0.0, 0.53)                  # Hüftgelenk (y, z)
AB_AXIS = (-0.05, 0.68)               # Drehachse auf Höhe des Bauchnabels
AB_GRIP = (0.26, 0.18)                # Griff: entlang des Kopfes, vor dem Gesicht (Ellbogen 90°)


def ab_pose(s):
    from ablauf_lib import ankle_to, body, turn
    from ablauf_carry import arm_exact
    from lib import fk
    p = body((0.0, AB_HIP[0], AB_HIP[1]), 10.0 * s, head=0.0)
    for sd, sx in (('L', 1), ('R', -1)):
        p = ankle_to(p, sd, [sx * 0.11, AB_HIP[0] - 0.45, 0.158], (sx * 0.1, -1.0, 0.0))
    if s:
        p = turn(p, ['spine'] + UPPER, 10.0 * s, 'x')
        p = turn(p, UPPER, 35.0 * s, 'x')
    f = fk(p, ROOT0)
    h0, h1 = f['head']
    u = [h1[i] - h0[i] for i in range(3)]
    lu = math.sqrt(sum(v * v for v in u))
    u = [v / lu for v in u]
    n = [0.0, -math.cos(math.radians(55.0 * s)), -math.sin(math.radians(55.0 * s))]
    for sd, sx in (('L', 1), ('R', -1)):
        g = [h0[i] + AB_GRIP[0] * u[i] + AB_GRIP[1] * n[i] for i in range(3)]
        g[0] = sx * 0.13
        p = arm_exact(p, sd, g, [sx * 0.15, n[1], n[2] - 0.3])
    f = fk(p, ROOT0)
    out = dict(p)
    for sd, sx in (('L', 1), ('R', -1)):
        e0, e1 = f['upperarm' + sd]
        pad = [(e0[i] + 2 * e1[i]) / 3 + 0.06 * n[i] for i in range(3)]
        g = f['hand' + sd][0]
        g = [g[i] + 0.4 * (f['hand' + sd][1][i] - g[i]) for i in range(3)]
        for k, v in (('PD', pad), ('HG', g)):
            out[k + sd + 'x'], out[k + sd + 'y'], out[k + sd + 'z'] = v
    sy = AB_HIP[0] + 0.12 + 0.45
    out['STKx'], out['STKy'], out['STKz'] = 0.0, sy - 0.13, 0.08 + 14 * 0.026 + 0.156 + 0.20 * s
    return out


def ab_props():
    out = G.bauchmaschine(AB_HIP[0], achse=AB_AXIS)
    ay, az = AB_AXIS
    for sd, sx in (('L', 1), ('R', -1)):
        hub = [sx * 0.30, ay, az]
        out.append(G.rohr(hub, 'p:PD' + sd, 0.022, G.SCHWARZ, 0.3))
        out.append(G.rohr('p:PD' + sd, 'p:HG' + sd, 0.018, G.SCHWARZ, 0.3))
        out.append(G.rohr({'at': 'p:PD' + sd, 'off': [-0.07, 0.0, 0.0]}, {'at': 'p:PD' + sd, 'off': [0.07, 0.0, 0.0]},
                          0.05, G.POLSTER))
        out.append(G.rohr({'at': 'p:HG' + sd, 'off': [0.0, 0.0, -0.06]}, {'at': 'p:HG' + sd, 'off': [0.0, 0.0, 0.06]},
                          0.016, '#2A2D33'))
    return out


def ab_poses():
    keys = [(0, 'A', ab_pose(0.0))]
    for f in (6, 12, 18, 24):
        keys.append((f, 'E%d' % f, ab_pose(round(0.5 - 0.5 * math.cos(math.pi * f / 29), 4))))
    keys.append((29, 'U', ab_pose(1.0)))
    keys.append((36, 'U2', ab_pose(1.0)))
    for f in (44, 52, 60, 68):
        keys.append((f, 'Z%d' % f, ab_pose(round(0.5 + 0.5 * math.cos(math.pi * (f - 36) / 41), 4))))
    return timed(keys, 77)


_AB, _AB_KEYS = ab_poses()
mv('ex-ab-crunch-machine', _AB,
   ('Sitz 45 cm, Rücken an der Lehne, Füße auf der Fußplatte unter den Rollen; Oberarme vorn an den Polstern, '
    'Ellbogen 90°, Hände an den Griffen über den Schultern; Schultergelenke 104 cm.',
    {'E12': 'Einrollen: Brust, Lende und Hüfte beugen, die Polster drehen nach vorn unten.',
     'U': 'Unten: Brust 35°, Lende 10°, Hüfte 10° gebeugt; Schultergelenke 92 cm und 25 cm weiter vorn; Stapel 20 cm '
          'gehoben.',
     'Z52': 'Langsam zurück an die Lehne.'},
    'Becken auf dem Sitz, Füße unter den Rollen.',
    'Mit den Armen ziehen.'),
   seq_of(_AB_KEYS),
   {'cam': [-3.4, -0.3, 1.00], 'target': [0.0, 0.05, 0.80], 'lens': 35},
   props=ab_props(),
   soll={'A': {'ellbogenR': (87, 4), 'knieR': (91, 3)}, 'U': {'ellbogenR': (92, 4)}})


# ---------- #2401 Bauch einziehen ----------
# Rückenlage, Knie 90°, Füße flach, Arme neben dem Körper. Die Bauchdecke kann die Figur nicht einziehen; sichtbar ist
# die ruhige Atmung im Halten: der Brustkorb hebt sich je Atemzug (2 s) um 1 cm (Brust um DI_BREATH an ihrem Ansatz).
DI_BREATH = 2.0


def breathe(p, deg):
    """Brustkorb hebt sich: Brust, Hals, Kopf und Schlüsselbeine drehen am Brustansatz (Arme behalten ihre Richtung)."""
    from ablauf_lib import turn
    return turn(p, ['chest', 'upperchest', 'neck', 'head', 'clavL', 'clavR'], deg, 'x') if deg else p


def di_poses():
    base = cf_base()
    rest = cf_curl(base, 0.0, 0.0)
    keys = []
    for k in range(6):
        keys.append((k * 24, 'E%d' % k if k % 2 else ('A' if k == 0 else 'S%d' % k),
                     breathe(rest, DI_BREATH if k % 2 else 0.0)))
    return timed(keys, 144), base


(_DI, _DI_KEYS), _DI_B = di_poses()
mv('ex-abdominal-draw-in', _DI,
   ('Rückenlage auf der Matte, Knie 90°, Füße flach hüftbreit, Arme neben dem Körper, Handflächen unten.',
    {'E1': 'Bauch eingezogen halten, ruhig weiteratmen: der Brustkorb hebt sich je Atemzug um 1 cm.',
     'S2': 'Ausatmen, Becken und Lendenwirbelsäule bleiben unverändert.'},
    'Becken, Lendenwirbelsäule, Beine, Arme.',
    'Becken kippt; Luft anhalten.'),
   seq_of(_DI_KEYS),
   {'cam': [-3.0, -0.6, 0.70], 'target': [0.0, -0.1, 0.25], 'lens': 40},
   props=[mat(_DI_B)], ground='floor',
   soll={'A': {'knieR': (90, 2)}})


# ---------- #2402 Bauchstabilisation auf der Faszienrolle ----------
# Faszienrolle 90 cm, Ø 15 cm längs unter der Wirbelsäule: Rumpf 15 cm höher als auf der Matte (Schultergelenke 24 cm);
# Füße flach 30 cm auseinander, so nah, dass die Knie 90° haben; Arme gestreckt 30° seitlich, Hände flach am Boden,
# dann 2 cm abgehoben. Ausgleich: der Rumpf rollt ±3° um die Rolle (Becken, Rumpf, Kopf, Arme).
RO_LIFT, RO_R = 0.15, 0.075


def ro_pose(roll=0.0, hands_up=0.0):
    from ablauf_carry import _arm_len, arm_exact
    from ablauf_lib import ankle_to, turn
    from lib import TORSO
    base = cf_base()
    p = dict(cf_curl(base, 0.0, 0.0))
    p['dz'] = p.get('dz', 0.0) + RO_LIFT
    if roll:
        p = turn(p, list(TORSO) + [b + s for s in 'LR' for b in ('clav', 'upperarm', 'forearm', 'hand')], roll, 'y')
    for sd, sx in (('L', 1), ('R', -1)):
        hip = joint(p, 'thigh' + sd)

        def knee(y):
            q = ankle_to(p, sd, [sx * 0.15, y, 0.088], (0.0, 0.0, 1.0))
            import messung
            return messung.winkel(q, ROOT0)[0]['knie' + sd], q
        lo, hi = hip[1] - 0.85, hip[1] - 0.20
        for _ in range(30):
            m = (lo + hi) / 2
            lo, hi = (m, hi) if knee(m)[0] < 90.0 else (lo, m)
        p = knee((lo + hi) / 2)[1]
        p['foot' + sd] = base['foot' + sd]
        sh = joint(p, 'upperarm' + sd)
        L = _arm_len(sd) - 1e-4
        z = 0.072 + hands_up
        r = math.sqrt(L * L - (sh[2] - z) ** 2)
        a = math.radians(30.0)
        p = arm_exact(p, sd, [sh[0] + sx * r * math.sin(a), sh[1] - r * math.cos(a), z], [sx * 0.3, 0.0, 1.0])
    return p


def ro_poses():
    keys = [(0, 'A', ro_pose(0.0, 0.0)), (19, 'H', ro_pose(0.0, 0.02))]
    for k, (f, r) in enumerate(((38, 2.5), (60, -1.5), (80, -3.0), (100, 1.0), (122, 3.0))):
        keys.append((f, 'W%d' % k, ro_pose(r, 0.02)))
    keys.append((138, 'H2', ro_pose(0.0, 0.02)))
    return timed(keys, 144)


_RO, _RO_KEYS = ro_poses()
_RO_Y = joint(_RO['A'], 'thighR')[1]          # Rolle vom Kreuzbein bis über den Hinterkopf
mv('ex-abdominal-stabilization', _RO,
   ('Wirbelsäule längs auf der Faszienrolle (90 cm, Ø 15 cm), Hinterkopf und Kreuzbein liegen auf; Knie 90°, Füße '
    'flach 30 cm auseinander; Arme 30° seitlich, Handflächen am Boden.',
    {'H': 'Bauch fest, die Hände heben 2 cm ab.',
     'W0': 'Kleine Ausgleichsbewegungen: der Rumpf rollt höchstens 3° nach links und rechts, die Rolle bleibt liegen.'},
    'Rolle, Füße, Lendenwirbelsäule neutral.',
    'Hohlkreuz; Hände stützen; von der Rolle rollen.'),
   seq_of(_RO_KEYS),
   {'cam': [-2.2, -1.9, 0.90], 'target': [0.0, -0.15, 0.25], 'lens': 38},
   props=[G.matte((0.0, 0.0), 'y'), G.rohr([0.0, _RO_Y - 0.05, RO_R], [0.0, _RO_Y + 0.85, RO_R], RO_R, '#3A4C6E')],
   soll={'A': {'knieR': (90, 2)}})


# ---------- Beine in Rückenlage ----------
def leg_set(p, sd, hip, knee, foot=-70.0):
    """Bein in Rückenlage über Winkel: Hüfte hip (0 = Oberschenkel am Boden zu den Füßen, 90 = senkrecht), Knie knee
    (Beugung); Fuß um foot gegen das Schienbein (−90 = rechtwinklig, Zehen zur Decke bei waagrechtem Schienbein)."""
    from ablauf_lib import dir_to
    a = math.radians(hip)
    b = math.radians(hip - knee)
    c = math.radians(hip - knee - foot)
    sx = 0.02 if sd == 'L' else -0.02
    return dict(p, **{'thigh' + sd: dir_to('thigh' + sd, [sx, -math.cos(a), math.sin(a)]),
                      'shin' + sd: dir_to('shin' + sd, [0.0, -math.cos(b), math.sin(b)]),
                      'foot' + sd: dir_to('foot' + sd, [0.0, -math.cos(c), math.sin(c)])})


def twist(p, deg):
    """Oberkörper (Brust aufwärts mit Armen) um die Achse der Brustwirbelsäule drehen; + = nach rechts."""
    from ablauf_lib import turn_about
    from lib import fk
    c0, c1 = fk(p, ROOT0)['chest']
    return turn_about(p, UPPER, [c1[i] - c0[i] for i in range(3)], deg) if deg else p


# ---------- #2403 Fahrrad-Crunch (Air Bike) ----------
# Rückenlage, Brustwirbelsäule 25° eingerollt, Fingerspitzen hinter den Ohren. Beine im Kreis (Radbewegung): vorn rechts
# Hüfte 110°/Knie 110°, links Hüfte 30°/Knie 5° und umgekehrt; der Oberkörper dreht dabei 30° zum angezogenen Knie.
def bk_leg(phi):
    """Hüfte und Knie eines Beins auf dem Rad; phi = 0 angezogen, 180 gestreckt."""
    c, s_ = math.cos(math.radians(phi)), math.sin(math.radians(phi))
    return 70.0 - BK_HIP0 + 40.0 * c, 57.5 + 52.5 * c + 20.0 * s_


def bk_pose(base, phi):
    p = cf_curl(base, 0.0, 25.0)
    p = twist(p, BK_SIGN * 30.0 * math.cos(math.radians(phi)))
    p = temples(p)
    p = leg_set(p, 'R', *bk_leg(phi))
    p = leg_set(p, 'L', *bk_leg(phi + 180.0))
    return p


BK_SIGN = -1.0
BK_HIP0 = 12.0                        # Messung der Hüfte gegen den eingerollten Rumpf: 12° mehr als der Bodenwinkel


def bk_poses():
    base = cf_base()
    keys = []
    for k in range(12):
        phi = k * 30.0
        n = {0: 'R', 6: 'L', 3: 'M'}.get(k, 'W%d' % k)
        keys.append((k * 5 if k < 12 else 58, n, bk_pose(base, phi)))
    return timed(keys, 58), base


(_BK, _BK_KEYS), _BK_B = bk_poses()
mv('ex-air-bike', _BK,
   ('Rückenlage, Lendenwirbelsäule am Boden, Fingerspitzen hinter den Ohren, Ellbogen seitlich; Brustwirbelsäule 25° '
    'eingerollt; beide Beine angehoben.',
    {'R': 'Rechtes Knie zur Brust (Hüfte 110°, Knie 110°), linkes Bein schräg gestreckt (Hüfte 30°, Knie 5°); der '
          'Oberkörper dreht 30° nach rechts, der linke Ellbogen zeigt zum rechten Knie.',
     'M': 'Die Beine wechseln in einer Radbewegung.',
     'L': 'Gespiegelt: linkes Knie zur Brust, Drehung nach links.'},
    'Lendenwirbelsäule und Becken am Boden.',
    'Am Kopf ziehen; Hohlkreuz.'),
   seq_of(_BK_KEYS),
   {'cam': [-2.6, -1.6, 1.00], 'target': [0.0, -0.10, 0.30], 'lens': 38},
   props=[mat(_BK_B)], ground='floor',
   soll={'R': {'huefteR': (110, 3), 'knieR': (110, 3), 'huefteL': (30, 3), 'knieL': (5, 3)}})


# ---------- #2404 Fersen tippen im Wechsel ----------
# Rückenlage, Knie 90°, Füße flach 50 cm auseinander; Brust eingerollt (Schulterblätter 8 cm abgehoben, HT_THOR). Der
# Oberkörper neigt sich 20° zur Seite (Drehung um die Hochachse am Brustansatz), die Hand derselben Seite gleitet
# gestreckt 5 cm über dem Boden bis an die Ferse; die andere Hand bleibt neben der Hüfte.
HT_THOR = 22.0


def feet_wide(p, base, x):
    """Füße flach mit Sprunggelenken bei ±x, Knie 90° (Fersen gleich weit vor dem Gesäß wie in base)."""
    from ablauf_lib import ankle_to
    for sd, sx in (('L', 1), ('R', -1)):
        a = joint(base, 'foot' + sd)
        p = ankle_to(p, sd, [sx * x, a[1], a[2]], (sx * 0.3, 0.0, 1.0))
        p['foot' + sd] = base['foot' + sd]
    return p


def ht_pose(base, side):
    """side: −1 links … 0 Mitte … 1 rechts (Neigung und Hand)."""
    from ablauf_carry import _arm_len, arm_exact
    from ablauf_lib import turn
    p = cf_curl(base, 0.0, HT_THOR)
    p = turn(p, UPPER, 20.0 * side, "z")
    p = feet_wide(p, base, 0.25)
    for sd, sx in (('L', 1), ('R', -1)):
        sh = joint(p, 'upperarm' + sd)
        heel = joint(p, 'foot' + sd)
        k = max(0.0, side * -sx)
        L = _arm_len(sd) - 1e-4
        y0 = sh[1] - math.sqrt(L * L - (sh[2] - 0.05) ** 2 - 0.0)
        t = [sx * 0.24, y0, 0.05]
        if k:
            d = math.dist(sh, [heel[0] + sx * 0.05, heel[1], 0.05])
            g = [heel[0] + sx * 0.05, heel[1], 0.05] if d < L else None
            if g is None:
                v = [heel[0] + sx * 0.05 - sh[0], heel[1] - sh[1], 0.05 - sh[2]]
                n = math.sqrt(sum(c * c for c in v))
                g = [sh[i] + v[i] / n * L for i in range(3)]
            t = [t[i] + (g[i] - t[i]) * k for i in range(3)]
        p = arm_exact(p, sd, t, [sx * 0.5, 0.0, 1.0])
    return p


def ht_poses():
    base = cf_base()
    keys = [(0, 'M', ht_pose(base, 0.0)), (6, 'R6', ht_pose(base, 0.7)), (12, 'R', ht_pose(base, 1.0)),
            (18, 'R18', ht_pose(base, 0.7)), (24, 'M2', ht_pose(base, 0.0)), (30, 'L30', ht_pose(base, -0.7)),
            (36, 'L', ht_pose(base, -1.0)), (42, 'L42', ht_pose(base, -0.7))]
    return timed(keys, 48), base


(_HT, _HT_KEYS), _HT_B = ht_poses()
mv('ex-alternate-heel-touchers', _HT,
   ('Rückenlage, Knie 90°, Füße flach 50 cm auseinander; Arme gestreckt neben dem Körper, 5 cm über dem Boden; '
    'Schulterblätter 8 cm abgehoben.',
    {'R': 'Rumpf neigt sich 20° nach rechts, die rechte Hand gleitet Richtung rechte Ferse.',
     'L': 'Über die Mitte nach links, linke Hand Richtung linke Ferse.'},
    'Becken, Beine; Schultern bleiben angehoben.',
    'Kopf ablegen; Becken dreht mit.'),
   seq_of(_HT_KEYS),
   {'cam': [-2.4, -2.4, 1.30], 'target': [0.0, -0.40, 0.15], 'lens': 38},
   props=[mat(_HT_B)], ground='floor',
   soll={'M': {'knieR': (90, 6)}})


# ---------- #2405 Knieanziehen im Stütz auf dem Gymnastikball ----------
# Hände flach unter den Schultern wie in der hohen Planke (Schultergelenke ruhen in derselben Höhe), Hüftbeugung h und
# Kniebeugung k; die Rumpfneigung ist so gewählt, dass die Auflage (Schienbein, zum Schluss der Spann) genau auf der
# Kuppe des Balls (Ø 65 cm) liegt; der Ball steht unter der Auflage.
BC_R = 0.325
BC_SKIN = 0.045                       # Abstand Knochenlinie – Haut an Schienbein und Spann


def _bc_legs(p, h, k, lean):
    t = math.radians(90.0 - lean + h)                    # Oberschenkel: Winkel unter der Waagerechten nach hinten
    s = t - math.radians(k)
    for sd in ('L', 'R'):
        p['thigh' + sd] = dir_to('thigh' + sd, [0.0, math.cos(t), -math.sin(t)])
        p['shin' + sd] = dir_to('shin' + sd, [0.0, math.cos(s), -math.sin(s)])
        f = s - math.radians(25.0)                        # Fuß gestreckt, leicht nach unten
        p['foot' + sd] = dir_to('foot' + sd, [0.0, math.cos(f), -math.sin(f)])
    return p


def _bc_contact(p, u):
    """Auflagepunkt auf der Knochenlinie: u 0 … 1 Schienbein (Knie → Sprunggelenk), 1 … 2 Fuß."""
    from lib import fk
    f = fk(p, ROOT0)
    a, b = f['shinR'] if u <= 1 else f['footR']
    w = u if u <= 1 else u - 1
    return [a[i] + (b[i] - a[i]) * w for i in range(3)]


def bc_pose(h, k, u):
    from ablauf_anti_extension import HP_ALPHA, hands_flat, pike
    from ablauf_lib import body
    ref = hands_flat(pike(HP_ALPHA, 0))
    S0 = joint(ref, 'upperarmR')

    def build(lean):
        p = _bc_legs(body((0.0, 0.0, 0.6), lean, head=lean - 10), h, k, lean)
        S = joint(p, 'upperarmR')
        p['dy'] += S0[1] - S[1]
        p['dz'] += S0[2] - S[2]
        return p

    lo, hi = 40.0, 120.0
    want = 2 * BC_R + BC_SKIN
    for _ in range(40):
        m = (lo + hi) / 2
        c = _bc_contact(build(m), u)
        lo, hi = (lo, m) if c[2] > want else (m, hi)
    p = hands_flat(build(m), -S0[1])
    c = _bc_contact(p, u)
    p.update(BALLx=0.0, BALLy=c[1], BALLz=BC_R)
    return p


def bc_at(f):
    return bc_pose(110.0 * f, 120.0 * f, 0.75 + 0.75 * f)


_BC = {'A': bc_at(0.0), 'Z1': bc_at(1 / 3), 'Z2': bc_at(2 / 3), 'B': bc_at(1.0)}
mv('ex-ball-crunches', _BC,
   ('Hoher Stütz: Hände flach unter den Schultern, Arme gestreckt; Schienbeine auf der Kuppe des Gymnastikballs '
    '(Ø 65 cm), Körper gerade.',
    {'Z1': 'Hüfte und Knie beugen sich, der Ball rollt zu den Händen.',
     'B': 'Knie unter der Brust (Hüfte 110°, Knie 120°), der Spann liegt oben auf dem Ball, das Becken steigt.',
     'A': 'Langsam strecken, der Ball rollt zurück bis zum geraden Körper.'},
    'Arme gestreckt, Schultern über den Händen.',
    'Hände und Ball am Boden.'),
   [['A', 'Z1', 10], ['Z1', 'Z2', 10], ['Z2', 'B', 9], ['B', 'Z2', 13], ['Z2', 'Z1', 13], ['Z1', 'A', 12]],
   {'cam': [-3.0, -0.60, 1.10], 'target': [0.0, -0.60, 0.45], 'lens': 34},
   props=[G.matte((0.0, -0.80), laengs='y'), {'t': 'ball', 'r': BC_R, 'pt': 'BALL', 'color': '#3B4A6B'}],
   ground='clamp',
   soll={'A': {'ellbogenR': (0, 4)}, 'B': {'huefteR': (114, 8), 'knieR': (120, 5), 'ellbogenR': (0, 4)}})


# ---------- #2406 Hüftheben mit gebeugten Knien (Reverse Crunch) ----------
# Rückenlage flach, Knie fest 75°. Das Becken rollt ein: Becken und Beine drehen starr um den Ansatz der
# Lendenwirbelsäule (Ende des Beckenknochens), bis das Hüftgelenk 10 cm höher liegt; die Beine beugen dabei in der
# Hüfte von 45° auf 130° (gemessen wie überall gegen den Rumpf).
RC_KNEE = 75.0
RC_LOWER = ['root'] + [b + s for s in 'LR' for b in ('thigh', 'shin', 'foot')]


def _bis(fn, lo, hi, n=36):
    flo = fn(lo)
    for _ in range(n):
        m = (lo + hi) / 2
        fm = fn(m)
        if (fm > 0) == (flo > 0):
            lo, flo = m, fm
        else:
            hi = m
    return (lo + hi) / 2


def rc_pose(base, f):
    from ablauf_lib import turn
    import messung
    p0 = cf_curl(base, 0.0, 0.0)
    z0 = joint(p0, 'thighR')[2]
    hip_want = 45.0 + 85.0 * f

    def legs(hw, r):
        q = dict(p0)
        for sd in 'LR':
            q = leg_set(q, sd, hw, RC_KNEE, -60.0)
        return turn(q, RC_LOWER, r, 'x')

    r = _bis(lambda r: joint(legs(45.0, r), 'thighR')[2] - (z0 + 0.10 * f), 0.0, -60.0)
    hw = _bis(lambda h: messung.winkel(legs(h, r), ROOT0)[0]['huefteR'] - hip_want, 0.0, 170.0)
    return legs(hw, r)


def rc_poses():
    base = cf_base()
    P = {k: rc_pose(base, f) for k, f in (('A', 0.0), ('Z1', 1 / 3), ('Z2', 2 / 3), ('B', 1.0))}
    return P, base


_RC, _RC_B = rc_poses()
mv('ex-bent-knee-hip-raise', _RC,
   ('Rückenlage, Arme neben dem Körper, Knie 75°, Hüfte 45°, Füße frei über dem Boden.',
    {'Z1': 'Die Knie ziehen zur Brust, das Becken rollt ein.',
     'B': 'Hüfte 130°, Gesäß 10 cm abgehoben, Knie über der Brust; kurz halten.',
     'A': 'Langsam zurück, Füße bleiben in der Luft.'},
    'Kniewinkel 75°, Schultern und Arme am Boden.',
    'Füße nicht ablegen.'),
   [['A', 'Z1', 10], ['Z1', 'Z2', 10], ['Z2', 'B', 9], ['B', 'B', 19], ['B', 'Z2', 13], ['Z2', 'Z1', 13],
    ['Z1', 'A', 12]],
   {'cam': [-2.5, -1.2, 1.10], 'target': [0.0, -0.45, 0.30], 'lens': 38},
   props=[mat(_RC_B)], ground='floor',
   soll={'A': {'huefteR': (45, 4), 'knieR': (75, 4)}, 'B': {'huefteR': (130, 4), 'knieR': (75, 4)}})


# ---------- #2407 Bottoms-up ----------
def roll_legs(base, lift, hip=None, knee=0.0, world=None, foot=-60.0):
    """Rückenlage flach, Becken eingerollt, bis das Hüftgelenk lift höher liegt (wie rc_pose); Beine mit Kniebeugung
    knee und entweder gemessener Hüftbeugung hip oder Oberschenkel world Grad über dem Boden (Welt)."""
    from ablauf_lib import turn
    import messung
    p0 = cf_curl(base, 0.0, 0.0)
    z0 = joint(p0, 'thighR')[2]

    def legs(hw, r):
        q = dict(p0)
        for sd in 'LR':
            q = leg_set(q, sd, hw, knee, foot)
        return turn(q, RC_LOWER, r, 'x')

    r = _bis(lambda r: joint(legs(45.0, r), 'thighR')[2] - (z0 + lift), 0.0, -60.0) if lift else 0.0
    if world is not None:
        return legs(world + r, r)
    def beugung(h):
        return messung.winkel(legs(h, r), ROOT0)[0]['huefteR']
    gerade = min(range(-40, 41, 2), key=beugung)              # der gemessene Winkel hat kein Vorzeichen
    hw = _bis(lambda h: beugung(h) - hip, float(gerade), 170.0)
    return legs(hw, r)


def bu_poses():
    base = cf_base()
    P = {'A': roll_legs(base, 0.0, world=0.0, foot=-80.0), 'T': roll_legs(base, 0.0, hip=110.0, knee=120.0),
         'V': roll_legs(base, 0.0, hip=90.0, foot=-80.0), 'U': roll_legs(base, 0.15, world=90.0, foot=-80.0)}
    return P, base


_BU, _BU_B = bu_poses()
mv('ex-bottoms-up', _BU,
   ('Rückenlage, Beine gestreckt am Boden, Arme neben dem Körper.',
    {'T': 'Knie zur Brust ziehen (Hüfte 110°, Knie 120°).',
     'V': 'Beine senkrecht nach oben strecken.',
     'U': 'Becken rollt ein, das Gesäß hebt 15 cm ab, die Füße steigen senkrecht auf 110 cm; kurz halten.',
     'A': 'Becken ab, Knie anziehen, Beine auf den Boden strecken.'},
    'Schultern und Kopf am Boden, Arme drücken in den Boden.',
    'Beine nicht über den Kopf schwingen.'),
   [['A', 'T', 19], ['T', 'V', 14], ['V', 'U', 19], ['U', 'U', 10], ['U', 'V', 10], ['V', 'T', 10],
    ['T', 'A', 14]],
   {'cam': [-2.6, -1.0, 1.20], 'target': [0.0, -0.45, 0.45], 'lens': 36},
   props=[mat(_BU_B)], ground='floor',
   soll={'T': {'huefteR': (110, 4), 'knieR': (120, 4)}, 'V': {'huefteR': (90, 4), 'knieR': (0, 4)}})


# ---------- #2408 Butt-ups ----------
# Unterarmstütz mit geschlossenen Füßen (Sprunggelenke fest, wie pike); die Ellbogen bleiben an ihrer Stelle am Boden.
# Zu jeder Hüftbeugung h wird der Beinwinkel so gelöst, dass das Schultergelenk eine Oberarmlänge über bzw. hinter dem
# Ellbogen liegt; der Unterarm bleibt flach nach vorn.
BT_AX = 0.05


def _bt_arms(p, E):
    from ablauf_anti_extension import forearms
    p = forearms(p)
    for sd in 'LR':
        S = joint(p, 'upperarm' + sd)
        p['upperarm' + sd] = dir_to('upperarm' + sd, [E[sd][i] - S[i] for i in range(3)])
    return p


def bt_pose(h, heel=0.0):
    from ablauf_anti_extension import FP_EZ, forearm_plank_alpha, pike
    from lib import _blen, fk
    a0 = forearm_plank_alpha(BT_AX)
    ref = pike(a0, 0, ax=BT_AX)
    E = {}
    for sd in 'LR':
        S = joint(ref, 'upperarm' + sd)
        E[sd] = [S[0], S[1], FP_EZ]
    L = _blen('upperarmR')

    def build(a):
        return pike(a, h, ax=BT_AX, head=90 - a + h + 20 - h / 3)

    lo, hi = 0.0, 89.0
    for _ in range(40):
        m = (lo + hi) / 2
        lo, hi = (m, hi) if math.dist(joint(build(m), 'upperarmR'), E['R']) < L else (lo, m)
    p = _bt_arms(build(m), E)
    if heel:
        for sd in 'LR':
            p = __import__('ablauf_lib').turn(p, ['foot' + sd], heel, 'x')
    return p


BT_TOP = 52.0                         # Schultern 15 cm hinter den Ellbogen, Ellbogen 61°
_BT = {'A': bt_pose(0.0), 'M': bt_pose(BT_TOP / 2), 'B': bt_pose(BT_TOP)}
mv('ex-butt-ups', _BT,
   ('Unterarmstütz: Ellbogen unter den Schultern, Unterarme parallel, Füße geschlossen auf den Zehen.',
    {'M': 'Hüfte beugt, das Gesäß steigt, die Schultern gehen hinter die Ellbogen.',
     'B': 'Oben: Becken 54 cm hoch, Hüfte 60° gebeugt; kurz halten.',
     'A': 'Zurück bis zum geraden Unterarmstütz.'},
    'Unterarme, Füße, Kopf in Verlängerung.',
    'Unterarme und Zehen am Boden.'),
   [['A', 'M', 15], ['M', 'B', 14], ['B', 'B', 7], ['B', 'M', 18], ['M', 'A', 18]],
   {'cam': [-2.8, -0.65, 0.55], 'target': [0.0, -0.65, 0.30], 'lens': 34},
   props=[G.matte((0.0, -0.70), laengs='y')], ground='clamp',
   soll={'A': {'ellbogenR': (90, 4)}, 'B': {'huefteR': (61, 5)}})


# ---------- #2409 Butterfly-Sit-up ----------
# Sit-up mit flachen Füßen: Brust rollt 20° ein, dann hebt der Rumpf um die Hüftgelenke bis zur Linie Hüfte–Schulter
# 75°. Arme im Brustrahmen: gekreuzt (Hände auf den Gegenschultern) → Oberarme seitlich waagrecht, Ellbogen 90°,
# Unterarme zum Kopf; Zwischenstellungen über die Ziele gemischt.
BF_THOR = 20.0


def bf_arms(p, w):
    from ablauf_carry import _blen, arm_exact
    from lib import chest_frame
    O, u, n, x = chest_frame(p, ROOT0)
    l1 = _blen('upperarmR')
    l2 = _blen('forearmR') + 0.45 * _blen('handR')
    for sd, sx, d in (('L', 1, 0.07), ('R', -1, 0.11)):
        S = joint(p, 'upperarm' + sd)
        So = joint(p, 'upperarm' + ('R' if sd == 'L' else 'L'))
        cross = [So[i] + n[i] * d + u[i] * 0.02 for i in range(3)]
        E = [S[i] + sx * x[i] * l1 for i in range(3)]
        opn = [E[i] + u[i] * l2 for i in range(3)]
        t = [cross[i] + (opn[i] - cross[i]) * w for i in range(3)]
        pole = [sx * x[i] * (0.3 + w) + n[i] * (1 - w) - u[i] * 0.6 * (1 - w) for i in range(3)]
        p = arm_exact(p, sd, t, pole)
    return p


def bf_trunk(base, theta):
    from lib import fk
    return cf_curl(base, theta, BF_THOR)


def bf_line(p):
    from lib import fk
    f = fk(p, ROOT0)
    h = [(f['thighL'][0][i] + f['thighR'][0][i]) / 2 for i in range(3)]
    s = [(f['upperarmL'][0][i] + f['upperarmR'][0][i]) / 2 for i in range(3)]
    return math.degrees(math.atan2(s[2] - h[2], s[1] - h[1])), s[2]


BF_UP = None


def bf_up(base):
    return _bis(lambda t: bf_line(bf_trunk(base, t))[0] - 75.0, 0.0, 90.0)


def bf_poses():
    base = cf_base()
    top = round(bf_up(base), 3)

    def at(e, tr):
        return bf_arms(cf_curl(base, round(top * e, 3), round(tr, 3)), e)
    keys = []
    for f in (0, 6, 12, 18, 24, 29):
        e = 0.5 - 0.5 * math.cos(math.pi * f / 34)
        keys.append((f, 'A' if f == 0 else 'U%d' % f, at(e, BF_THOR * min(1.0, f / 12.0))))
    keys.append((34, 'O', at(1.0, BF_THOR)))
    keys.append((44, 'O2', at(1.0, BF_THOR)))
    for f in (51, 58, 65, 72, 77):
        e = 0.5 + 0.5 * math.cos(math.pi * (f - 44) / 38)
        keys.append((f, 'D%d' % f, at(e, BF_THOR * min(1.0, (82 - f) / 12.0))))
    return timed(keys, 82), base


(_BF, _BF_KEYS), _BF_B = bf_poses()
mv('ex-butterfly-sit-up', _BF,
   ('Rückenlage, Knie 90°, Füße flach, Arme vor der Brust gekreuzt.',
    {'U12': 'Kopf und Schultern lösen sich, die Arme beginnen sich zu öffnen.',
     'O': 'Oben: Rumpf 75°, Oberarme seitlich waagrecht, Ellbogen 90°, Unterarme zum Kopf, Handflächen nach vorn.',
     'D58': 'Langsam ablegen, die Arme kreuzen wieder vor der Brust.'},
    'Füße, Gesäß.',
    'Arme reißen den Rumpf nicht hoch.'),
   seq_of(_BF_KEYS),
   {'cam': [-3.0, -1.4, 0.95], 'target': [0.0, -0.20, 0.40], 'lens': 35},
   props=[mat(_BF_B)], ground='floor',
   soll={'O': {'knieR': (90, 3), 'ellbogenR': (90, 4)}})


# ---------- #2410 Judo-Flip am Kabelzug ----------
# Breiter Stand (Sprunggelenke ±40 cm), Turm rechts (Rolle 5 cm). Becken waagerecht seitlich über das belastete Bein
# verschoben (JF_SHIFT), Rumpf vorgeneigt, Becken und Brustkorb drehen je halb (wie squat_turn in ablauf_rotation);
# Hände gefaltet am Seilgriff in der Mittelebene der Brust (arms_folded). Am Ende rollt die Wirbelsäule 30° ein
# (Drehung des Oberkörpers um die Querachse der Brust).
JF_X = 0.40
JF_SHIFT = 0.18
JF_ROLLE = (-1.20, -0.05, 0.05)


def jf_pose(hz, lean, rot, shift, crunch=0.0, z=None, elev=None):
    from ablauf_lib import ankle_to, body, turn_about
    from ablauf_lunge import FOOT_STAND, LG_ANK, _hip_mid, _sh_mid
    from ablauf_rotation import UPPER as RUP, _rotz, arms_folded
    from lib import BONES, chest_frame
    p = body((0.0, 0.0, hz), lean, head=lean * 0.5)
    up = [b for b in BONES if not b.startswith(('thigh', 'shin', 'foot'))]
    p = turn_about(p, up, [0.0, 0.0, 1.0], rot / 2)
    cm, sm = _hip_mid(p), _sh_mid(p)
    p = turn_about(p, RUP, [sm[i] - cm[i] for i in range(3)], rot / 2)
    if crunch:
        O, u, n, x = chest_frame(p, ROOT0)
        p = turn_about(p, RUP, x, crunch)
    c = _hip_mid(p)
    p['dx'] += shift - c[0]
    p['dy'] -= c[1]
    p['dz'] += hz - c[2]
    for sd, sx in (('L', 1), ('R', -1)):
        p = ankle_to(p, sd, [sx * JF_X, -0.05, LG_ANK], pole=_rotz([sx * 0.6, -1.0, 0.0], rot * 0.3))
        p['foot' + sd] = dir_to('foot' + sd, _rotz(FOOT_STAND, sx * 15.0))
    return arms_folded(p, z, elev)


def jf_poses():
    A, Pa = jf_pose(0.56, 30.0, -40.0, -JF_SHIFT, 0.0, 0.40)
    Q, _ = jf_pose(0.76, 15.0, 0.0, 0.0, 0.0, 0.95)
    M, _ = jf_pose(0.90, 0.0, 40.0, JF_SHIFT * 0.6, 0.0, 1.50)
    E, _ = jf_pose(0.88, 10.0, 40.0, JF_SHIFT, 30.0, 1.20)
    return {'A': A, 'Q': Q, 'M': M, 'E': E}, Pa


def jf_props(start):
    return G.mit_seil(G.kabelturm(JF_ROLLE, 'rechts', 'hands', last=3), round(math.dist(JF_ROLLE, start), 4)) + [
        {'t': 'line', 'from': 'handL', 'to': 'handR', 'r': 0.013, 'color': '#15171C'}]


_JF, _JF_A = jf_poses()
mv('ex-cable-judo-flip', _JF,
   ('Breiter Stand mit der rechten Seite zum Kabelturm (Rolle unten), Sprunggelenke 80 cm auseinander; Becken über '
    'dem rechten Bein, Rumpf 40° nach rechts gedreht und 30° vorgeneigt, beide Hände am Seilgriff 40 cm hoch vor dem '
    'rechten Knie.',
    {'Q': 'Gewicht wandert nach links, der Rumpf dreht, die gestreckten Arme ziehen das Seil diagonal hoch.',
     'M': 'Hände 150 cm hoch über der linken Schulter, Rumpf 40° nach links.',
     'E': 'Die Bauchmuskeln rollen den Rumpf 30° nach vorn links unten ein, Hände 120 cm hoch.'},
    'Arme gestreckt, Füße am Boden.',
    'Nicht nur mit den Armen ziehen.'),
   [['A', 'Q', 10], ['Q', 'M', 10], ['M', 'E', 9], ['E', 'M', 15], ['M', 'Q', 14], ['Q', 'A', 14]],
   {'cam': [0.6, -3.6, 1.15], 'target': [-0.25, 0.0, 0.85], 'lens': 34},
   props=jf_props(_JF_A),
   soll={'A': {'ellbogenR': (2, 4)}, 'M': {'griffL': (None, None, 150)}})


# ---------- #2411 Reverse Crunch am Kabelzug ----------
# Wie roll_legs mit Knie 90°, Hüfte 60° → 130°, Hüftgelenk 10 cm höher. Die Figur liegt quer (tilt gz 90: Füße zur
# Turmseite +x), der Turm steht 120 cm vor dem Gesäß, Rolle 5 cm; das Seil endet zwischen den Fußmanschetten.
CR_GZ = 90.0


def cr_pose(base, f):
    from lib import fk, tilt
    p = roll_legs(base, 0.10 * f, hip=60.0 + 70.0 * f, knee=90.0, foot=-80.0)
    p = tilt(p, gz=CR_GZ)
    r = fk(p, ROOT0)
    pts = {}
    for sd in 'LR':
        a, b = r['shin' + sd]
        k = [b[i] + (a[i] - b[i]) * 0.10 for i in range(3)]
        pts.update({'C%s0x' % sd: b[0], 'C%s0y' % sd: b[1], 'C%s0z' % sd: b[2],
                    'C%s1x' % sd: k[0], 'C%s1y' % sd: k[1], 'C%s1z' % sd: k[2]})
    m = [(r['shinL'][1][i] + r['shinR'][1][i]) / 2 for i in range(3)]
    pts.update(CUFx=m[0], CUFy=m[1], CUFz=m[2])
    return dict(p, **pts)


def cr_props(A, rolle):
    out = G.mit_seil(G.kabelturm(rolle, 'links', 'p:CUF', last=3),
                     round(math.dist(rolle, (A['CUFx'], A['CUFy'], A['CUFz'])), 4))
    for sd in 'LR':
        out.append({'t': 'line', 'from': 'p:C%s0' % sd, 'to': 'p:C%s1' % sd, 'r': 0.045, 'color': '#15171C'})
    return out


def cr_poses():
    base = cf_base()
    P = {k: cr_pose(base, f) for k, f in (('A', 0.0), ('Z1', 1 / 3), ('Z2', 2 / 3), ('B', 1.0))}
    from lib import fk
    h = fk(P['A'], ROOT0)['thighR'][0]
    rolle = (round(h[0] + 1.20, 3), round(P['A']['CUFy'], 3), 0.05)
    return P, rolle, h


_CR, _CR_ROLLE, _CR_H = cr_poses()
mv('ex-cable-reverse-crunch', _CR,
   ('Rückenlage auf der Matte vor dem Kabelturm (Rolle unten), Füße zum Turm, Gesäß 120 cm entfernt; Manschetten um '
    'beide Sprunggelenke; Arme neben dem Körper, Oberschenkel 60° gehoben, Knie 90°, Kabel straff.',
    {'Z1': 'Knie zur Brust ziehen, das Becken rollt ein.',
     'B': 'Hüfte 130°, Gesäß 10 cm abgehoben, Sprunggelenke über der Hüfte; kurz halten.',
     'A': 'Kontrolliert zurück, das Gewicht zieht die Beine nicht.'},
    'Kniewinkel 90°, Schultern am Boden.',
    'Beine nicht ablegen.'),
   [['A', 'Z1', 10], ['Z1', 'Z2', 10], ['Z2', 'B', 9], ['B', 'B', 7], ['B', 'Z2', 14], ['Z2', 'Z1', 14],
    ['Z1', 'A', 13]],
   {'cam': [0.55, -3.8, 1.10], 'target': [0.65, -0.45, 0.55], 'lens': 32},
   props=[G.matte((_CR_H[0] - 0.30, _CR_ROLLE[1]), 'x')] + cr_props(_CR['A'], _CR_ROLLE), ground='floor',
   soll={'A': {'huefteR': (60, 4), 'knieR': (90, 4)}, 'B': {'huefteR': (130, 4), 'knieR': (90, 4)}})


# ---------- #2412 Crunch sitzend am Kabelzug ----------
# Sitz am Ende einer Flachbank (44 cm) mit dem Rücken zum Turm, Füße flach; Hände halten die Seilenden über den
# Schultern. Die Wirbelsäule beugt: Lende (spine samt allem darüber) und Brust (chest samt allem darüber) drehen um die
# Querachse; die Arme gehen mit, die Hände bleiben an den Schultern. Danach liegt die Figur quer (tilt gz −90: Blick
# nach −x), der Turm steht hinter ihr (+x).
SC_SEAT = 0.44
SC_GZ = -90.0


def sc_pose(lumbar, thor):
    from ablauf_chest_fly import seated_upright
    from ablauf_lib import turn
    from ablauf_rotation import UPPER as RUP
    from lib import fk, tilt
    p = seated_upright(SC_SEAT, 0.14)
    for sd, sx in (('L', 1), ('R', -1)):
        S = joint(p, 'upperarm' + sd)
        p = arm_exact_(p, sd, [S[0] - sx * 0.07, S[1] - 0.05, S[2] + 0.06], [sx * 0.6, -0.5, -1.0])
    p = turn(p, RUP, lumbar, 'x')
    p = turn(p, UPPER, thor, 'x')
    p = tilt(p, gz=SC_GZ)
    r = fk(p, ROOT0)
    g = [(r['handL'][0][i] + r['handR'][0][i]) / 2 for i in range(3)]
    return dict(p, RPx=g[0], RPy=g[1], RPz=g[2])


def arm_exact_(p, sd, t, pole):
    from ablauf_carry import arm_exact
    return arm_exact(p, sd, t, pole)


def sc_poses():
    P = {'A': sc_pose(-10.0, 0.0), 'Z': sc_pose(5.0, 15.0), 'B': sc_pose(20.0, 30.0)}
    h = joint(P['A'], 'thighR')
    hl = joint(P['A'], 'thighL')
    my = (h[1] + hl[1]) / 2
    return P, (round(h[0] + 0.03, 3), round(my, 3)), (round(h[0] + 0.03 + 0.145 + 0.40, 3), round(my, 3), 2.00)


_SC, _SC_BANK, _SC_ROLLE = sc_poses()
mv('ex-cable-seated-crunch', _SC,
   ('Sitz auf einer Flachbank (44 cm) mit dem Rücken zum Kabelturm (Rolle oben, Bank 40 cm vor dem Turm), Füße '
    'flach; Seilenden in beiden Händen über den Schultern, Lende 10° überstreckt.',
    {'Z': 'Die Wirbelsäule rollt ein, die Hände bleiben an den Schultern.',
     'B': 'Unten: Wirbelsäule 50° gebeugt, Hände 17 cm tiefer und 25 cm weiter vorn; kurz halten.',
     'A': 'Langsam aufrollen bis zur leichten Überstreckung.'},
    'Hände an den Schultern, Gesäß.',
    'Nicht mit den Armen ziehen.'),
   [['A', 'Z', 15], ['Z', 'B', 14], ['B', 'B', 7], ['B', 'Z', 20], ['Z', 'A', 21]],
   {'cam': [-0.6, -3.5, 1.25], 'target': [0.15, 0.0, 0.85], 'lens': 34},
   props=G.flachbank(*_SC_BANK) + G.mit_seil(G.kabelturm(_SC_ROLLE, 'links', 'p:RP', last=4),
                                             round(math.dist(_SC_ROLLE, (_SC['A']['RPx'], _SC['A']['RPy'],
                                                                          _SC['A']['RPz'])), 4))
   + [{'t': 'line', 'from': 'handL', 'to': 'handR', 'r': 0.013, 'color': '#15171C'}],
   soll={'B': {'huefteR': (117, 5)}})


# ---------- #2413 Kabel-Crunch kniend ----------
# Kniestand (ablauf_anti_extension.kneel, Oberschenkel senkrecht), Hände mit den Seilenden an den Schläfen, Ellbogen
# nach vorn unten. Einrollen: Rumpfneigung (Hüfte) 10 → 20°, Lende 20°, Brust 40° (Drehungen um die Querachse, die
# Arme gehen mit). Danach liegt die Figur mit Blick zur Turmseite +x (tilt gz 90); Rolle 220 cm, Knie 80 cm davor.
KC_GZ = 90.0


def kc_pose(hip, lumbar, thor):
    from ablauf_anti_extension import kneel
    from ablauf_lib import turn
    from ablauf_rotation import UPPER as RUP
    from lib import fk, tilt
    p = kneel(0.0, hip, head=hip)
    f = fk(p, ROOT0)
    h0, h1 = f['head']
    u = [h1[i] - h0[i] for i in range(3)]
    for sd, sx in (('L', 1), ('R', -1)):
        t = [h0[i] + 0.40 * u[i] for i in range(3)]
        t[0] += sx * 0.09
        t[1] -= 0.03
        p = arm_exact_(p, sd, t, [sx * 0.35, -1.0, -0.6])
    p = turn(p, RUP, lumbar, 'x')
    p = turn(p, UPPER, thor, 'x')
    p = tilt(p, gz=KC_GZ)
    r = fk(p, ROOT0)
    g = [(r['handL'][0][i] + r['handR'][0][i]) / 2 for i in range(3)]
    return dict(p, RPx=g[0], RPy=g[1], RPz=g[2])


def kc_poses():
    P = {'A': kc_pose(10.0, 0.0, 0.0), 'Z': kc_pose(15.0, 10.0, 20.0), 'B': kc_pose(20.0, 20.0, 40.0)}
    k = joint(P['A'], 'shinR')
    my = (joint(P['A'], 'thighL')[1] + joint(P['A'], 'thighR')[1]) / 2
    return P, (round(k[0] + 0.80, 3), round(my, 3), 2.20), round(my, 3)


_KC, _KC_ROLLE, _KC_Y = kc_poses()
mv('ex-cablecrunch', _KC,
   ('Kniestand auf der Matte mit Blick zum Kabelturm (Rolle oben, 220 cm), Knie 80 cm vor dem Turm, Oberschenkel '
    'senkrecht; Seilenden in beiden Händen an den Schläfen, Ellbogen nach vorn unten, Rumpf 10° vor.',
    {'Z': 'Die Wirbelsäule rollt ein, die Hüfte bleibt fast fest.',
     'B': 'Unten: Brust 40°, Lende 20°, Hüfte 20°; Kopf 83 cm, Hände 74 cm hoch; kurz halten.',
     'A': 'Langsam aufrollen.'},
    'Hüfte über den Knien, Hände am Kopf.',
    'Gesäß nicht zu den Fersen; nicht mit den Armen ziehen.'),
   [['A', 'Z', 15], ['Z', 'B', 14], ['B', 'B', 7], ['B', 'Z', 20], ['Z', 'A', 21]],
   {'cam': [-0.4, -3.6, 1.25], 'target': [0.25, _KC_Y, 0.85], 'lens': 34},
   props=[G.matte((0.05, _KC_Y), 'x')] + G.mit_seil(
       G.kabelturm(_KC_ROLLE, 'links', 'p:RP', last=4),
       round(math.dist(_KC_ROLLE, (_KC['A']['RPx'], _KC['A']['RPy'], _KC['A']['RPz'])), 4))
   + [{'t': 'line', 'from': 'handL', 'to': 'handR', 'r': 0.013, 'color': '#15171C'}],
   ground='floor',
   soll={'A': {'knieR': (97, 4)}})


# ---------- #2414 Beinheben im Captain's Chair ----------
# Aufrechter Rumpf, Oberarme senkrecht, Ellbogen 90° auf den Unterarmpolstern (Ellbogengelenk 125 cm), Unterarme
# waagerecht nach vorn, Hände an den senkrechten Griffen. Die gestreckten Beine heben in der Hüfte (Weltrichtung).
CC_ELB = 1.25


def cc_pose(hip):
    from ablauf_carry import _blen
    from ablauf_lib import body, leg_dir
    p = body((0.0, 0.0, 1.0), 0.0)
    S = joint(p, 'upperarmR')
    p['dz'] += CC_ELB + _blen('upperarmR') - S[2]
    a = math.radians(hip)
    for sd, sx in (('L', 1), ('R', -1)):
        p = leg_dir(p, sd, [sx * 0.02, -math.sin(a), -math.cos(a)],
                    foot=[0.0, -math.sin(a + math.radians(70)), -math.cos(a + math.radians(70))])
        S = joint(p, 'upperarm' + sd)
        lf = _blen('forearm' + sd) + 0.45 * _blen('hand' + sd)
        p = arm_exact_(p, sd, [S[0], S[1] - lf, CC_ELB], [0.0, 0.3, -1.0])
    return p


CC_BACK = 0.12                        # Vorderfläche des Rückenpolsters (Netz der Figur geprüft)


def cc_props(p):
    e = joint(p, 'forearmR')
    return G.captains_chair(round(abs(e[0]), 3), round(e[1], 3), CC_ELB, CC_BACK)


_CC = {'A': cc_pose(0.0), 'M': cc_pose(45.0), 'B': cc_pose(90.0)}
mv('ex-captains-chair-leg-raise', _CC,
   ("Captain's Chair: Unterarme auf den Polstern (Ellbogen 125 cm, 90°), Hände an den Griffen, Rücken am Polster; "
    'Schultergelenke 154 cm, Hüftgelenk 103 cm, Beine gestreckt hängend.',
    {'M': 'Die gestreckten Beine heben in der Hüfte.',
     'B': 'Hüfte 90°, Füße auf Hüfthöhe (103 cm) vor dem Polster; kurz halten.',
     'A': 'Langsam senken bis zum gestreckten Hang.'},
    'Rücken am Polster, Unterarme.',
    'Nicht schwingen.'),
   [['A', 'M', 17], ['M', 'B', 17], ['B', 'B', 10], ['B', 'M', 21], ['M', 'A', 21]],
   {'cam': [-2.2, -2.6, 1.40], 'target': [0.0, -0.20, 1.00], 'lens': 36},
   props=cc_props(_CC['A']),
   soll={'A': {'ellbogenR': (90, 3)}, 'B': {'huefteR': (90, 4), 'knieR': (0, 4)}})


# ---------- #2415 Cocoons ----------
# Rückenlage, Arme gestreckt hinter dem Kopf. Zusammenrollen: Brust rollt ein (cf_curl), Becken rollt ein (Becken und
# Beine um den Ansatz der Lende wie roll_legs, Hüftgelenk 8 cm höher), Knie zur Brust (Hüfte 120°, Knie 130°); die Hände
# umgreifen außen die Schienbeine. Zwischenstellung mit senkrechten Armen, damit sie nicht durch den Boden schwingen.
CO_THETA, CO_THOR = 12.0, 40.0


def _arms_dir(p, d):
    for sd, sx in (('L', 1), ('R', -1)):
        v = [d[0] * sx if False else sx * 0.12, d[1], d[2]]
        for b in ('upperarm', 'forearm', 'hand'):
            p[b + sd] = dir_to(b + sd, v)
    return p


def co_pose(base, f, arms):
    from ablauf_lib import turn
    import messung
    p0 = cf_curl(base, CO_THETA * f, CO_THOR * f, head=10.0 * f)
    z0 = joint(cf_curl(base, 0.0, 0.0), 'thighR')[2]
    hip, knee = 120.0 * f, 130.0 * f

    def legs(hw, r):
        q = dict(p0)
        for sd in 'LR':
            q = leg_set(q, sd, hw, knee, -80.0)
        return turn(q, RC_LOWER, r, 'x')

    r = _bis(lambda r: joint(legs(45.0, r), 'thighR')[2] - (z0 + 0.08 * f), 0.0, -60.0) if f else 0.0
    if f:
        hw = _bis(lambda h: messung.winkel(legs(h, r), ROOT0)[0]['huefteR'] - hip, -20.0, 170.0)
    else:
        hw = 0.0
    p = legs(hw, r)
    if arms == 'over':
        p = _arms_dir(p, [0.0, 1.0, 0.06])
    elif arms == 'up':
        p = _arms_dir(p, [0.0, 0.15, 1.0])
    else:
        from lib import fk
        fr = fk(p, ROOT0)
        for sd, sx in (('L', 1), ('R', -1)):
            a, b = fr['shin' + sd]
            t = [a[i] + (b[i] - a[i]) * 0.45 for i in range(3)]
            t[0] += sx * 0.07
            p = arm_exact_(p, sd, t, [sx * 1.0, 0.0, -0.3])
    return p


def co_poses():
    base = cf_base()
    return {'A': co_pose(base, 0.0, 'over'), 'M': co_pose(base, 0.5, 'up'), 'B': co_pose(base, 1.0, 'grip')}, base


_CO, _CO_B = co_poses()
mv('ex-cocoons', _CO,
   ('Rückenlage, Beine gestreckt, Arme gestreckt hinter dem Kopf.',
    {'M': 'Knie ziehen heran, die Arme schwingen über die Senkrechte nach vorn.',
     'B': 'Zusammengerollt: Hüfte 120°, Knie 130°, Gesäß 8 cm abgehoben, Brust eingerollt, Hände außen an den '
          'Schienbeinen; kurz halten.',
     'A': 'Öffnen: Beine strecken, Arme zurück über den Kopf.'},
    'Oberer Rücken bleibt beim Einrollen frei.',
    'Kein Schwung aus den Beinen.'),
   [['A', 'M', 12], ['M', 'B', 12], ['B', 'B', 10], ['B', 'M', 16], ['M', 'A', 17]],
   {'cam': [-2.6, -1.2, 1.20], 'target': [0.0, -0.30, 0.35], 'lens': 36},
   props=[G.matte((0.0, -0.30), 'y')], ground='floor',
   soll={'B': {'huefteR': (120, 4), 'knieR': (130, 4)}})


# ---------- #2416 Crunch über Kreuz ----------
# Rückenlage, Knie 120° gebeugt, Füße flach, Fingerspitzen am Kopf, Ellbogen seitlich. Zur Seite sd ('L': rechter
# Ellbogen zum linken Knie): Brust rollt 35° ein und dreht 30° (twist wie beim Fahrrad-Crunch: zum linken Knie +),
# das Bein derselben Seite hebt mit Knie 120° bis zur Hüfte 110° (gemessen).
XB_KNEE = 120.0


def xb_pose(base, sd, f):
    import messung
    p = cf_curl(base, 0.0, 35.0 * f)
    p = twist(p, (30.0 if sd == 'L' else -30.0) * f)
    p = temples(p)
    if f:
        p = elbow_toward(p, 'R' if sd == 'L' else 'L', f)
        h0 = messung.winkel(base, ROOT0)[0]['huefte' + sd]
        want = h0 + (110.0 - h0) * f
        hw = _bis(lambda h: messung.winkel(leg_set(p, sd, h, XB_KNEE, -70.0), ROOT0)[0]['huefte' + sd] - want,
                  0.0, 150.0)
        p = leg_set(p, sd, hw, XB_KNEE, -70.0)
    return p


def elbow_toward(p, arm, f):
    """Hand bleibt am Kopf, der Ellbogen schwenkt um die Linie Schulter–Hand Richtung Bauchnabel (f 0 … 1)."""
    from ablauf_carry import arm_exact
    from lib import fk
    fr = fk(p, ROOT0)
    sx = 1 if arm == 'L' else -1
    S, W = fr['upperarm' + arm][0], fr['hand' + arm][0]
    g = [W[i] + (fr['hand' + arm][1][i] - W[i]) * 0.45 for i in range(3)]
    nav = [(fr['spine'][0][i] + fr['spine'][1][i]) / 2 for i in range(3)]
    nav[2] += 0.25
    lat = [sx * 1.0, 0.0, 0.0]
    to = [nav[i] - S[i] for i in range(3)]
    pole = [lat[i] * (1 - f) + to[i] * f * 3.0 for i in range(3)]
    return arm_exact(p, arm, g, pole)


def xb_poses():
    base = cf_base(XB_KNEE)
    keys = [(0, 'A', xb_pose(base, 'L', 0.0)), (14, 'L5', xb_pose(base, 'L', 0.5)), (29, 'L', xb_pose(base, 'L', 1.0)),
            (39, 'L2', xb_pose(base, 'L', 1.0)), (48, 'A2', xb_pose(base, 'L', 0.0)),
            (62, 'R5', xb_pose(base, 'R', 0.5)), (77, 'R', xb_pose(base, 'R', 1.0)),
            (87, 'R2', xb_pose(base, 'R', 1.0))]
    return timed(keys, 96), base


(_XB, _XB_KEYS), _XB_B = xb_poses()
mv('ex-cross-body-crunch', _XB,
   ('Rückenlage, Knie 120° gebeugt, Füße flach, Hände locker am Kopf, Ellbogen seitlich.',
    {'L': 'Brust rollt 35° ein und dreht 30° nach links, der rechte Ellbogen schwenkt über die Brust; das linke Knie '
          'kommt heran (Hüfte 110°); kurz halten, ablegen.',
     'R': 'Gespiegelt: linker Ellbogen zum rechten Knie.'},
    'Becken am Boden, Hände am Kopf.',
    'Nicht am Kopf ziehen.'),
   seq_of(_XB_KEYS),
   {'cam': [-2.6, -1.6, 1.30], 'target': [0.0, -0.35, 0.25], 'lens': 37},
   props=[mat(_XB_B)], ground='floor',
   soll={'L': {'huefteL': (110, 4)}, 'R': {'huefteR': (110, 4)}})


# ---------- #2417 Crunch mit Armen über dem Kopf ----------
# Crunch (Knie 120°, cf_curl) mit gestreckten Armen in Verlängerung der oberen Brustwirbelsäule (Richtung des Knochens
# upperchest), Hände übereinander auf der Mittellinie (rechte oben).
HO_DROP = -12.0                       # Arme gegen den Knochen upperchest zum Boden gesenkt (Hände 5 cm über dem Boden)


def overhead_arms(p):
    from ablauf_carry import _arm_len, arm_exact
    from lib import chest_frame, fk
    fr = fk(p, ROOT0)
    a, b = fr['upperchest']
    u = [b[i] - a[i] for i in range(3)]
    n_ = math.sqrt(sum(c * c for c in u))
    u = [c / n_ for c in u]
    O, _, n, x = chest_frame(p, ROOT0)
    dl = math.radians(HO_DROP)
    u = [u[i] * math.cos(dl) + n[i] * math.sin(dl) for i in range(3)]
    ux = sum(u[i] * x[i] for i in range(3))
    u = [u[i] - ux * x[i] for i in range(3)]
    n_ = math.sqrt(sum(c * c for c in u))
    u = [c / n_ for c in u]
    for sd, sx, d in (('L', 1, 0.0), ('R', -1, 0.03)):
        S = joint(p, 'upperarm' + sd)
        L = _arm_len(sd) + 0.005                     # knapp außer Reichweite: Arm gestreckt
        w = math.dist(S, O)
        reach = math.sqrt(max(0.0, L * L - w * w))
        t = [O[i] + u[i] * reach + n[i] * d for i in range(3)]
        p = arm_exact(p, sd, t, [n[i] * -0.5 + sx * x[i] for i in range(3)])
    return p


def ho_poses():
    base = cf_base(XB_KNEE)

    def at(e):
        return overhead_arms(cf_curl(base, 0.0, round(35.0 * e, 3)))
    keys = []
    for f in (0, 7, 14, 21, 28):
        keys.append((f, 'A' if f == 0 else 'U%d' % f, at(0.5 - 0.5 * math.cos(math.pi * f / 34))))
    keys += [(34, 'O', at(1.0)), (43, 'O2', at(1.0))]
    for f in (50, 57, 64, 71):
        keys.append((f, 'D%d' % f, at(0.5 + 0.5 * math.cos(math.pi * (f - 43) / 34))))
    return timed(keys, 77), base


(_HO, _HO_KEYS), _HO_B = ho_poses()
mv('ex-crunch-hands-overhead', _HO,
   ('Rückenlage, Knie 120°, Füße flach; Arme gestreckt über dem Kopf in Verlängerung des Rumpfs, knapp über dem '
    'Boden, Hände übereinander, Oberarme an den Ohren.',
    {'U14': 'Brust rollt ein, die Arme bleiben in Verlängerung und heben mit.',
     'O': 'Oben: Brustwirbelsäule 35°, Schulterblätter abgehoben; kurz halten.',
     'D57': 'Langsam ablegen.'},
    'Arme in Verlängerung des Rumpfs, Lende, Füße.',
    'Arme nicht nach vorn schwingen.'),
   seq_of(_HO_KEYS),
   {'cam': [-2.6, -0.9, 1.10], 'target': [0.0, -0.10, 0.25], 'lens': 36},
   props=[mat(_HO_B)], ground='floor',
   soll={'A': {'knieR': (120, 4)}})


# ---------- #2418 Crunch mit den Beinen auf dem Gymnastikball ----------
# Rückenlage, Hüfte und Knie 90° (Unterschenkel waagrecht 54 cm hoch); die Fersen liegen auf der oberen Rundung des
# Balls (Ø 65 cm), der Ball steht so, dass er die Fersen berührt. Brust rollt 35° ein, Hände an den Kopfseiten.
LB_R = 0.325


def lb_pose(base, f):
    import messung
    p = cf_curl(base, 0.0, 35.0 * f)
    p = temples(p)
    q0 = cf_curl(base, 0.0, 0.0)
    hw = _bis(lambda h: messung.winkel(leg_set(q0, 'R', h, 90.0, -95.0), ROOT0)[0]['huefteR'] - 90.0, 40.0, 140.0)
    for sd in 'LR':
        p = leg_set(p, sd, hw, 90.0, -95.0)
    return p


def lb_ball(p):
    from lib import fk
    a = fk(p, ROOT0)['footR'][0]
    d = LB_R + 0.06
    y = a[1] - math.sqrt(max(0.0, d * d - (a[2] - LB_R) ** 2))
    return y


def lb_poses():
    base = cf_base()
    A = lb_pose(base, 0.0)
    y = lb_ball(A)
    keys = []
    for f in (0, 6, 12, 18, 24):
        keys.append((f, 'A' if f == 0 else 'U%d' % f, lb_pose(base, 0.5 - 0.5 * math.cos(math.pi * f / 29))))
    keys += [(29, 'O', lb_pose(base, 1.0)), (36, 'O2', lb_pose(base, 1.0))]
    for f in (45, 54, 63):
        keys.append((f, 'D%d' % f, lb_pose(base, 0.5 + 0.5 * math.cos(math.pi * (f - 36) / 36))))
    (P, K) = timed(keys, 72)
    for k in P:
        P[k] = dict(P[k], BALLx=0.0, BALLy=y, BALLz=LB_R)
    return (P, K), base


(_LB, _LB_KEYS), _LB_B = lb_poses()
mv('ex-crunch-legs-on-exercise-ball', _LB,
   ('Rückenlage, Hüfte und Knie 90°, die Fersen liegen auf dem Gymnastikball (Ø 65 cm); Hände leicht an den '
    'Kopfseiten, Ellbogen offen.',
    {'U12': 'Brust rollt ein, Kopf und Schultern lösen sich.',
     'O': 'Oben: Brustwirbelsäule 35°, Schultergelenke 24 cm hoch; kurz halten.',
     'D54': 'Langsam ablegen.'},
    'Ball liegt still, Becken.',
    'Ball nicht wegrollen oder mit den Fersen ziehen.'),
   seq_of(_LB_KEYS),
   {'cam': [-2.6, -1.4, 1.10], 'target': [0.0, -0.55, 0.30], 'lens': 35},
   props=[G.matte((0.0, -0.45), 'y'), {'t': 'ball', 'r': LB_R, 'pt': 'BALL', 'color': '#3B4A6B'}], ground='floor',
   soll={'A': {'huefteR': (90, 4), 'knieR': (90, 4)}})


# ---------- #2419 Crunch ----------
# Rückenlage, Knie 90°, Füße flach (cf_base), Fingerspitzen an den Schläfen; Brust rollt 35° ein, der Kopf beugt 10°
# mehr (Kinn eine Faust vor der Brust). 1,2 s auf, 0,3 s oben, 1,5 s ab.
def cr_curl_poses(base, thor=35.0, head=10.0, arms=temples, up=29, hold=7, down=36):
    def at(e):
        return arms(cf_curl(base, 0.0, round(thor * e, 3), head=round(head * e, 3)))
    keys = []
    for f in range(0, up, max(1, up // 5)):
        if f >= up - 2:
            break
        keys.append((f, 'A' if f == 0 else 'U%d' % f, at(0.5 - 0.5 * math.cos(math.pi * f / up))))
    keys += [(up, 'O', at(1.0)), (up + hold, 'O2', at(1.0))]
    end = up + hold + down
    for f in range(up + hold + max(1, down // 4), end - 2, max(1, down // 4)):
        keys.append((f, 'D%d' % f, at(0.5 + 0.5 * math.cos(math.pi * (f - up - hold) / down))))
    return timed(keys, end)


def temples_open(p, deg=30.0):
    """Wie temples, die Ellbogen zeigen seitlich und deg Grad gegen den Boden angehoben (Richtung im Brustrahmen)."""
    from ablauf_carry import arm_exact
    from lib import chest_frame, fk
    f = fk(p, ROOT0)
    h0, h1 = f['head']
    u = [h1[i] - h0[i] for i in range(3)]
    O, cu, n, x = chest_frame(p, ROOT0)
    a = math.radians(deg)
    for sd, sx in (('L', 1), ('R', -1)):
        t = [h0[i] + 0.45 * u[i] + sx * 0.11 * x[i] for i in range(3)]
        pole = [sx * math.cos(a) * x[i] + math.sin(a) * n[i] for i in range(3)]
        p = arm_exact(p, sd, t, pole)
    return p


_CRB = cf_base()
_CRN, _CRN_KEYS = cr_curl_poses(_CRB, arms=temples_open)
mv('ex-crunch', _CRN,
   ('Rückenlage, Kopf liegt auf; Beine aufgestellt (Knie 90°), Füße flach; Fingerspitzen an den Schläfen, Ellbogen '
    'seitlich.',
    {'U10': 'Hals- und Brustwirbelsäule beugen Wirbel für Wirbel, das Kinn kommt Richtung Brust.',
     'O': 'Oben: Brustwirbelsäule 35° gebeugt, Schulterblätter abgehoben, Lende liegt auf; kurz halten, ausatmen.',
     'D54': 'Langsam abrollen, bis Schulterblätter und Kopf aufliegen.'},
    'Becken, Füße, Lendenwirbelsäule am Boden; Ellbogen bleiben seitlich offen.',
    'Nicht am Nacken ziehen; Füße bleiben am Boden.'),
   seq_of(_CRN_KEYS),
   {'cam': [-2.4, -1.0, 1.00], 'target': [0.0, -0.20, 0.20], 'lens': 36},
   props=[mat(_CRB)], ground='floor',
   soll={'A': {'knieR': (90, 3)}})


# ---------- #2420 Crunch an der Bauchmaschine mit Brustpolster ----------
# Sitz wie #2400 (Hüftgelenk 53 cm, Rücken an der Lehne), Füße flach am Boden. Einrollen: Lende 10°, Brust 35°; das
# Brustpolster liegt quer vor der oberen Brust (Pose-Punkt CP), zwei Hebel führen zu den Naben der Achse; die Hände
# halten Griffe an den Polsterenden.
def mc_pose(s):
    from ablauf_lib import ankle_to, body, turn
    from ablauf_carry import arm_exact
    from lib import chest_frame, fk
    p = body((0.0, AB_HIP[0], AB_HIP[1]), 0.0, head=0.0)
    for sd, sx in (('L', 1), ('R', -1)):
        p = ankle_to(p, sd, [sx * 0.12, AB_HIP[0] - 0.50, 0.088], (sx * 0.1, -1.0, 0.0))
    if s:
        p = turn(p, ['spine'] + UPPER, 10.0 * s, 'x')
        p = turn(p, UPPER, 35.0 * s, 'x')
    f = fk(p, ROOT0)
    O, u, n, x = chest_frame(p, ROOT0)
    c0 = f['upperchest'][0]
    cp = [c0[i] + n[i] * 0.16 + u[i] * 0.08 for i in range(3)]
    for sd, sx in (('L', 1), ('R', -1)):
        g = [cp[i] + sx * 0.23 * x[i] + u[i] * 0.04 for i in range(3)]
        p = arm_exact(p, sd, g, [sx * 1.0 - n[0] * 0.3, -n[1] * 0.3, -1.0])
    out = dict(p)
    for k, v in (('CP', cp), ('CU', [cp[i] + u[i] for i in range(3)])):
        out[k + 'x'], out[k + 'y'], out[k + 'z'] = v
    for sd, sx in (('L', 1), ('R', -1)):
        g = [cp[i] + sx * 0.23 * x[i] + u[i] * 0.04 for i in range(3)]
        out['MG' + sd + 'x'], out['MG' + sd + 'y'], out['MG' + sd + 'z'] = g
    sy = AB_HIP[0] + 0.12 + 0.45
    out['STKx'], out['STKy'], out['STKz'] = 0.0, sy - 0.13, 0.08 + 14 * 0.026 + 0.156 + 0.20 * s
    return out


def mc_props():
    out = G.bauchmaschine(AB_HIP[0], achse=AB_AXIS, fussrollen=False)
    ay, az = AB_AXIS
    out.append(G.rohr({'at': 'p:CP', 'off': [-0.20, 0.0, 0.0]}, {'at': 'p:CP', 'off': [0.20, 0.0, 0.0]}, 0.055,
                      G.POLSTER))
    for sd, sx in (('L', 1), ('R', -1)):
        out.append(G.rohr([sx * 0.30, ay, az], {'at': 'p:CP', 'off': [sx * 0.30, 0.0, 0.0]}, 0.022, G.SCHWARZ, 0.3))
        out.append(G.rohr({'at': 'p:CP', 'off': [sx * 0.30, 0.0, 0.0]}, {'at': 'p:CP', 'off': [sx * 0.18, 0.0, 0.0]},
                          0.02, G.SCHWARZ, 0.3))
        out.append(G.rohr({'at': 'p:MG' + sd, 'off': [-0.06, 0.0, 0.0]}, {'at': 'p:MG' + sd, 'off': [0.06, 0.0, 0.0]},
                          0.016, '#2A2D33'))
    return out


def mc_poses():
    keys = [(0, 'A', mc_pose(0.0))]
    for f in (7, 14, 21, 28):
        keys.append((f, 'E%d' % f, mc_pose(round(0.5 - 0.5 * math.cos(math.pi * f / 34), 4))))
    keys += [(34, 'U', mc_pose(1.0)), (38, 'U2', mc_pose(1.0))]
    for f in (47, 56, 65, 74):
        keys.append((f, 'Z%d' % f, mc_pose(round(0.5 + 0.5 * math.cos(math.pi * (f - 38) / 44), 4))))
    return timed(keys, 82)


_MC, _MC_KEYS = mc_poses()
mv('ex-crunches-on-machine', _MC,
   ('Bauchmaschine mit Brustpolster: Sitz 45 cm, Rücken an der Lehne, Füße flach am Boden; das Polster liegt quer an '
    'der oberen Brust, Hände an den Griffen der Polsterenden.',
    {'E14': 'Lende und Brust rollen ein, das Polster dreht nach vorn unten.',
     'U': 'Unten: Brustwirbelsäule 35°, Lende 10°; kurz halten.',
     'Z56': 'Kontrolliert zurück, das Gewicht schlägt nicht an.'},
    'Becken, Füße.',
    'Gewicht nicht aufschlagen lassen.'),
   seq_of(_MC_KEYS),
   {'cam': [-2.4, -2.2, 1.45], 'target': [0.0, -0.05, 0.80], 'lens': 36},
   props=mc_props(),
   soll={'A': {'knieR': (74, 4)}})


# ---------- #2421 Crunch mit senkrechten Beinen ----------
# Rückenlage, Beine gestreckt senkrecht (Oberschenkel 90° gegen den Boden), Füße geschlossen. Arme gestreckt: am Anfang
# senkrecht nach oben, oben reichen sie so hoch es geht an die Schienbeine (Ziel auf der Beinlinie, Höhe bisektiert).
LU_THOR = 40.0


def lu_pose(base, e, reach):
    from ablauf_carry import _arm_len, arm_exact
    from lib import fk
    p = cf_curl(base, 0.0, LU_THOR * e, head=8.0 * e)
    for sd in 'LR':
        p = leg_set(p, sd, 90.0, 0.0, -60.0)
    fr = fk(p, ROOT0)
    for sd, sx in (('L', 1), ('R', -1)):
        S = fr['upperarm' + sd][0]
        L = _arm_len(sd) + 0.005
        up = [S[0] * 0.7, S[1], S[2] + L]
        if reach:
            k = fr['shin' + sd]
            yl = (k[0][1] + k[1][1]) / 2 + 0.06                  # vor den Schienbeinen (zum Kopf hin)
            z = _bis(lambda z: math.dist(S, [sx * 0.06, yl, z]) - (L - 0.006), S[2], S[2] + L)
            leg = [sx * 0.06, yl, z]
            t = [up[i] + (leg[i] - up[i]) * reach for i in range(3)]
        else:
            t = up
        p = arm_exact(p, sd, t, [sx * 1.0, 0.0, -0.5])
    return p


def lu_poses():
    base = cf_base()
    keys = []
    for f in (0, 7, 14, 21):
        e = 0.5 - 0.5 * math.cos(math.pi * f / 29)
        keys.append((f, 'A' if f == 0 else 'E%d' % f, lu_pose(base, e, e)))
    keys += [(29, 'U', lu_pose(base, 1.0, 1.0)), (34, 'U2', lu_pose(base, 1.0, 1.0))]
    for f in (42, 50, 58):
        e = 0.5 + 0.5 * math.cos(math.pi * (f - 34) / 33)
        keys.append((f, 'D%d' % f, lu_pose(base, e, e)))
    return timed(keys, 67), base


(_LU, _LU_KEYS), _LU_B = lu_poses()
mv('ex-crunches-with-legs-up', _LU,
   ('Rückenlage, Beine gestreckt senkrecht (Füße 94 cm hoch, geschlossen), Arme gestreckt senkrecht nach oben.',
    {'E14': 'Brust rollt ein, die gestreckten Arme greifen nach vorn oben.',
     'U': 'Oben: Brustwirbelsäule 40°, Fingerspitzen an den Schienbeinen; kurz halten.',
     'D50': 'Langsam ablegen, Arme zurück in die Senkrechte.'},
    'Beine senkrecht, Becken am Boden.',
    'Beine kippen nicht zum Kopf.'),
   seq_of(_LU_KEYS),
   {'cam': [-2.6, -1.3, 1.10], 'target': [0.0, -0.30, 0.45], 'lens': 36},
   props=[mat(_LU_B)], ground='floor',
   soll={'A': {'knieR': (1, 3)}, 'U': {'ellbogenR': (5, 5)}})


# ---------- #2422 Beinheben auf der Negativbank ----------
# Rückenlage flach gebaut (wie roll_legs, Beine gestreckt), Hände greifen die Polsterseiten am oberen Ende hinter dem
# Kopf; dann kippt die ganze Pose um die Querachse (Kopf DL_DEG höher) und liegt auf der Lehne der Hantelbank
# (Drehpunkt DL_PIVOT, Sitz in derselben Neigung). Flach: Rückenfläche z 0, Drehpunkt 5 cm fußwärts der Hüftgelenke.
DL_DEG = 30.0
DL_PIVOT_Z = 0.60


def _dl_map(p, q, deg=DL_DEG):
    """Punkt q der flachen Pose in die gekippte (Drehung um den Wurzelpunkt wie lib.tilt)."""
    a = math.radians(deg)
    r = [p['dx'], p['dy'], p['dz']]
    v = [q[i] - r[i] for i in range(3)]
    w = [v[0], v[1] * math.cos(a) - v[2] * math.sin(a), v[1] * math.sin(a) + v[2] * math.cos(a)]
    return [r[i] + w[i] for i in range(3)]


def dl_pose(base, legs_world=None, hip=None, lift=0.0, knee=0.0, deg=DL_DEG, pz=DL_PIVOT_Z):
    from ablauf_carry import arm_exact
    from lib import tilt
    if legs_world is not None:
        p = roll_legs(base, lift, world=legs_world, knee=knee, foot=-80.0)
    else:
        p = roll_legs(base, lift, hip=hip, knee=knee, foot=-80.0)
    h = joint(cf_curl(base, 0.0, 0.0), 'thighR')
    piv = [0.0, h[1] - 0.05, 0.0]                         # flach: Drehpunkt (Füße liegen bei −y)
    for sd, sx in (('L', 1), ('R', -1)):
        p = arm_exact(p, sd, [sx * 0.16, piv[1] + 0.80, 0.03], [sx * 1.0, 0.0, 1.0])
    pv = _dl_map(p, piv, deg)
    p = tilt(p, gx=deg)
    p['dz'] += pz - pv[2]
    return p, (pv[1], pz)


def dl_poses():
    base = cf_base()
    A, pv = dl_pose(base, legs_world=4.0)
    M, _ = dl_pose(base, hip=45.0)
    H, _ = dl_pose(base, hip=80.0)
    B, _ = dl_pose(base, hip=80.0, lift=0.10)
    return {'A': A, 'M': M, 'H': H, 'B': B}, pv


_DL, _DL_PV = dl_poses()
mv('ex-decline-bench-leg-raise', _DL,
   ('Rückenlage auf der Hantelbank, Lehne und Sitz 30° geneigt, Kopf am hohen Ende; die Hände greifen die Lehne '
    'hinter dem Kopf; Beine gestreckt in Verlängerung der Bank, Fersen knapp über dem Polster.',
    {'M': 'Die gestreckten Beine heben in der Hüfte.',
     'H': 'Hüfte 80°.',
     'B': 'Das Becken rollt ein und hebt 10 cm vom Polster; kurz halten.',
     'A': 'Langsam senken bis knapp über das Polster.'},
    'Oberkörper, Hände.',
    'Beine nicht abschlagen lassen, kein Hohlkreuz.'),
   [['A', 'M', 19], ['M', 'H', 19], ['H', 'B', 10], ['B', 'B', 5], ['B', 'H', 14], ['H', 'M', 18], ['M', 'A', 19]],
   {'cam': [-2.8, -1.2, 1.40], 'target': [0.0, -0.40, 0.85], 'lens': 34},
   props=G.hantelbank(DL_DEG, DL_DEG, _DL_PV),
   soll={'A': {'knieR': (1, 3)}, 'H': {'huefteR': (80, 4)}})


# ---------- #2423 Crunch auf der Negativbank ----------
# Rückenlage auf der Hantelbank −15° (ablauf_chest_fly.lying, Beine unter der Fußrolle eingehakt wie #1981); Brust rollt
# 35° ein (Drehung des Oberkörpers um die Querachse), Hände an den Kopfseiten, Ellbogen nach vorn innen.
def ng_base():
    from ablauf_chest_fly import DD_PIVOT, DD_ROLLE, lying
    return lying(-15, DD_PIVOT, feet='hook'), DD_PIVOT, DD_ROLLE


def ng_pose(base, e, arms):
    from ablauf_lib import turn
    p = turn(base, UPPER, 35.0 * e, 'x') if e else dict(base)
    p = turn(p, ['head'], 10.0 * e, 'x') if e else p
    return arms(p)


def ng_curl_poses(arms, up=29, hold=7, down=36):
    b, pv, ro = ng_base()

    def at(e):
        return ng_pose(b, round(e, 4), arms)
    keys = []
    for f in range(0, up - 2, max(1, up // 5)):
        keys.append((f, 'A' if f == 0 else 'U%d' % f, at(0.5 - 0.5 * math.cos(math.pi * f / up))))
    keys += [(up, 'O', at(1.0)), (up + hold, 'O2', at(1.0))]
    end = up + hold + down
    for f in range(up + hold + max(1, down // 4), end - 2, max(1, down // 4)):
        keys.append((f, 'D%d' % f, at(0.5 + 0.5 * math.cos(math.pi * (f - up - hold) / down))))
    return timed(keys, end), pv, ro


(_NG, _NG_KEYS), _NG_PV, _NG_RO = ng_curl_poses(lambda p: temples_open(p, 70.0))
mv('ex-decline-crunch', _NG,
   ('Rückenlage auf der Negativbank (−15°, Kopf tiefer), Beine unter der Fußrolle eingehakt; Hände leicht an den '
    'Kopfseiten, Ellbogen nach vorn innen.',
    {'U10': 'Brust rollt ein, Kopf und Schultern lösen sich vom Polster.',
     'O': 'Oben: Brustwirbelsäule 35°, Schultern 17 cm über dem Polster, Lende liegt auf; kurz halten.',
     'D45': 'Langsam zurück.'},
    'Lendenwirbelsäule am Polster, Beine.',
    'Nicht ganz aufsitzen.'),
   seq_of(_NG_KEYS),
   {'cam': [-2.7, 0.1, 1.20], 'target': [0.0, 0.30, 0.55], 'lens': 36},
   props=G.hantelbank(-15, 0.0, _NG_PV, rollen=_NG_RO))


# ---------- #2424 Reverse Crunch auf der Negativbank ----------
# Wie #2422 auf der Hantelbank mit 15° (Kopf oben, dl_pose), Beine anfangs waagrecht (15° über der Bank); Einrollen:
# Knie 0 → 120°, Hüfte 110° (gemessen), Becken rollt ein, Hüftgelenk 12 cm höher.
NR_DEG, NR_PZ = 15.0, 0.50


def nr_poses():
    base = cf_base()
    A, pv = dl_pose(base, legs_world=NR_DEG, deg=NR_DEG, pz=NR_PZ)
    M, _ = dl_pose(base, hip=60.0, knee=60.0, lift=0.04, deg=NR_DEG, pz=NR_PZ)
    B, _ = dl_pose(base, hip=110.0, knee=120.0, lift=0.12, deg=NR_DEG, pz=NR_PZ)
    return {'A': A, 'M': M, 'B': B}, pv


_NR, _NR_PV = nr_poses()
mv('ex-decline-reverse-crunch', _NR,
   ('Rückenlage auf der Hantelbank, Lehne und Sitz 15° geneigt, Kopf am hohen Ende; die Hände greifen das Polster '
    'hinter dem Kopf; Beine gestreckt waagrecht, Knie und Füße geschlossen.',
    {'M': 'Knie beugen und ziehen zur Brust.',
     'B': 'Knie 120°, Hüfte 110°, das Becken rollt ein und hebt 12 cm vom Polster; kurz halten.',
     'A': 'Becken ab, Beine strecken waagrecht.'},
    'Oberkörper, Hände.',
    'Kein Schwung, nicht auf der Bank rutschen.'),
   [['A', 'M', 17], ['M', 'B', 17], ['B', 'B', 10], ['B', 'M', 21], ['M', 'A', 21]],
   {'cam': [-2.8, -1.0, 1.35], 'target': [0.0, -0.45, 0.75], 'lens': 34},
   props=G.hantelbank(NR_DEG, NR_DEG, _NR_PV),
   soll={'A': {'knieR': (1, 3)}, 'B': {'huefteR': (110, 4), 'knieR': (120, 4)}})


# ---------- #2425 Beidbeiniges Bauchdrücken (gehalten) ----------
# Rückenlage, Hüfte und Knie 90° (Unterschenkel waagrecht), Kopf liegt. Die gestreckten Arme drücken die Handflächen
# gegen die Vorderseite der Oberschenkel, so weit zum Knie, wie die Arme bei liegenden Schultern reichen (bisektiert).
def dp_pose(base, shake=0.0, slack=0.0):
    from ablauf_carry import _arm_len, arm_exact
    from lib import fk
    import messung
    p = cf_curl(base, 0.0, 0.0)
    q0 = dict(p)
    hw = _bis(lambda h: messung.winkel(leg_set(q0, 'R', h, 90.0, -95.0), ROOT0)[0]['huefteR'] - 90.0, 40.0, 140.0)
    for sd in 'LR':
        p = leg_set(p, sd, hw, 90.0, -95.0)
    fr = fk(p, ROOT0)
    for sd, sx in (('L', 1), ('R', -1)):
        S = fr['upperarm' + sd][0]
        a, b = fr['thigh' + sd]
        L = _arm_len(sd) - slack

        def pt(t):
            return [a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t + 0.08, a[2] + (b[2] - a[2]) * t]
        t = _bis(lambda t: math.dist(S, pt(t)) - (L + 0.003), 0.2, 1.0)
        g = pt(t)
        g[2] += shake
        p = arm_exact(p, sd, g, [sx * 1.0, 0.0, -0.4])
    return p


def dp_poses():
    base = cf_base()
    keys = [(0, 'A', dp_pose(base, slack=0.03)), (12, 'H', dp_pose(base))]
    for i, f in enumerate(range(24, 108, 12)):
        keys.append((f, 'T%d' % f, dp_pose(base, shake=0.003 if i % 2 == 0 else -0.003)))
    keys.append((108, 'H2', dp_pose(base)))
    return timed(keys, 120), base


(_DP, _DP_KEYS), _DP_B = dp_poses()
mv('ex-double-leg-abdominal-press', _DP,
   ('Rückenlage, Hüfte und Knie 90° (Unterschenkel waagrecht), Kopf liegt.',
    {'H': 'Die gestreckten Arme drücken die Handflächen kurz vor den Knien gegen die Oberschenkel, die Knie drücken '
          'zurück; halten, die Arme zittern leicht.',
     'A': 'Lösen.'},
    'Alles; ruhig atmen, Lende flach am Boden.',
    'Luft nicht anhalten; Knie geben nicht nach.'),
   seq_of(_DP_KEYS),
   {'cam': [-2.4, -1.4, 1.00], 'target': [0.0, -0.30, 0.30], 'lens': 36},
   props=[mat(_DP_B)], ground='floor',
   soll={'H': {'huefteR': (90, 3), 'knieR': (90, 3), 'ellbogenR': (3, 4)}})


# ---------- #2426 Crunch mit Kurzhantel ----------
# Crunch wie #2419; eine Kurzhantel (10 kg, 33 cm) liegt quer auf dem Brustbein (Pose-Punkte DBA/DBB = Enden des
# Griffs), beide Hände umfassen die Köpfe, die Unterarme liegen auf der Brust.
def db_chest(p):
    from ablauf_carry import arm_exact
    from lib import chest_frame, fk
    fr = fk(p, ROOT0)
    O, u, n, x = chest_frame(p, ROOT0)
    c0 = fr['upperchest'][1]
    c = [c0[i] + n[i] * 0.13 - u[i] * 0.06 for i in range(3)]
    out = dict(p)
    for sd, sx in (('L', 1), ('R', -1)):
        g = [c[i] + sx * 0.125 * x[i] for i in range(3)]
        out = arm_exact(out, sd, g, [sx * x[i] - n[i] * 0.25 - u[i] * 0.5 for i in range(3)])
    for k, sx in (('DBA', 1), ('DBB', -1)):
        e = [c[i] + sx * 0.10 * x[i] for i in range(3)]
        out[k + 'x'], out[k + 'y'], out[k + 'z'] = e
    return out


def db_props():
    out = [G.rohr('p:DBA', 'p:DBB', 0.016, G.METALL, 0.8)]
    for k, sx in (('DBA', 1), ('DBB', -1)):
        out.append(G.rohr({'at': 'p:' + k, 'off': [sx * 0.005, 0.0, 0.0]}, {'at': 'p:' + k, 'off': [sx * 0.065, 0.0, 0.0]},
                          0.06, '#24272F'))
    return out


_DBC, _DBC_KEYS = cr_curl_poses(_CRB, arms=db_chest, up=29, hold=14, down=39)
mv('ex-dumbbell-crunches', _DBC,
   ('Rückenlage, Knie 90°, Füße flach; Kurzhantel (10 kg) quer auf dem Brustbein, beide Hände umfassen die Köpfe, '
    'Unterarme auf der Brust.',
    {'U10': 'Brust rollt ein, die Hantel bleibt auf der Brust und steigt mit.',
     'O': 'Oben: Brustwirbelsäule 35°, Schulterblätter abgehoben; halten.',
     'D52': 'Langsam ablegen.'},
    'Hantel auf der Brust, Becken, Füße.',
    'Hantel nicht nach vorn stoßen.'),
   seq_of(_DBC_KEYS),
   {'cam': [-2.4, -1.0, 1.00], 'target': [0.0, -0.20, 0.20], 'lens': 36},
   props=[mat(_CRB)] + db_props(), ground='floor',
   soll={'A': {'knieR': (90, 3)}})


# ---------- #2427 Dynamische Planche (Füße springen aus dem Stütz in die Hocke) ----------
# Hoher Stütz und Hocke wie der Squat Thrust (#2381, Helfer aus ablauf_gang): Hände flach am Platz, die Füße springen
# gemeinsam flach vor in die Hocke (Füße flach, Knie 133°) und zurück auf die Ballen.
def _helpers(module):
    """Nur Funktionen und Konstanten eines Ablauf-Moduls laden (wie ablauf_squat._helpers)."""
    import ast
    import os
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), module + '.py')
    tree = ast.parse(open(path, encoding='utf-8').read())

    def plain(node):
        return not any(isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id.endswith('_poses')
                       for n in ast.walk(node))
    keep = [n for n in tree.body if isinstance(n, (ast.Import, ast.ImportFrom, ast.FunctionDef)) or (
        isinstance(n, ast.Assign) and plain(n) and all(isinstance(t, ast.Name) and (t.id.isupper() or t.id == '_GR')
                                                       for t in n.targets))]
    ns = {'__name__': module + '_helpers', '__file__': path}
    exec(compile(ast.Module(body=keep, type_ignores=[]), path, 'exec'), ns)
    return ns


def dpl_poses():
    import messung
    from ablauf_carry import palm
    import ablauf_anti_extension as A
    g = _helpers('ablauf_gang')
    g['LG_X'] = 0.15
    q = g['bp_squat'](*g['BP_SQ'], hx=0.20)
    air = g['bp_air'](0.30, 0.55, 75, 0.50, 0.30)
    for sd, sx in (('L', 1), ('R', -1)):
        air = palm(air, sd, sx * 0.20, g['BP_HAND'])
    pl = A.hands_flat(A.pike(A.HP_ALPHA, 0, head=90 - A.HP_ALPHA + 12))
    gq, gp = messung.winkel(q, ROOT0)[1]['griffR'], messung.winkel(pl, ROOT0)[1]['griffR']
    return {'P': g['shift'](pl, (0.0, (gp[1] - gq[1]) / 100.0, 0.0)), 'J': air, 'Q': q}


_DPL = dpl_poses()
mv('ex-dynamic-planche', _DPL,
   ('Hoher Stütz: Hände flach unter den Schultern, Füße hüftbreit auf den Ballen, Körper gerade.',
    {'J': 'Gewicht auf die Hände, die Füße springen gemeinsam flach nach vorn.',
     'Q': 'Landung in der Hocke: Füße flach 30 cm hinter den Händen, Knie 133°, Becken 41 cm.',
     'P': 'Zurückspringen auf die Ballen in den geraden Stütz.'},
    'Hände am Platz, Arme gestreckt.',
    'Hände verrutschen nicht.'),
   [['P', 'Q', 12, ['J']], ['Q', 'P', 12, ['J']], ['P', 'P', 10]],
   {'cam': [-3.4, 0.30, 0.90], 'target': [0.0, 0.30, 0.50], 'lens': 32},
   soll={'Q': {'knieR': (133, 3), 'ellbogenR': (2, 3)}, 'P': {'huefteR': (0, 4), 'ellbogenR': (0, 4)}})


# ---------- #2428 Ellbogen zum Knie (Bein überkreuzt) ----------
# Rückenlage, linkes Bein aufgestellt (cf_base), das rechte Sprunggelenk liegt auf dem linken Knie, das rechte Knie
# zeigt nach außen. Hände hinter dem Kopf; Brust rollt 40° ein und dreht 35° nach rechts, der linke Ellbogen schwenkt
# vor den Kopf und mit der Brust zum rechten Knie.
def behind_head(p):
    from ablauf_carry import arm_exact
    from lib import chest_frame, fk
    fr = fk(p, ROOT0)
    h0, h1 = fr['head']
    O, u, n, x = chest_frame(p, ROOT0)
    for sd, sx in (('L', 1), ('R', -1)):
        t = [h0[i] + 0.35 * (h1[i] - h0[i]) - 0.09 * n[i] + sx * 0.04 * x[i] for i in range(3)]
        p = arm_exact(p, sd, t, [sx * x[i] + 0.3 * u[i] + 0.3 * n[i] for i in range(3)])
    return p


def figure_four(p, base):
    from ablauf_lib import ankle_to
    from lib import fk
    k = fk(base, ROOT0)['shinL'][0]
    p = ankle_to(p, 'R', [k[0] - 0.04, k[1], k[2] + 0.07], pole=(-1.0, 0.0, 0.25))
    p['footR'] = dir_to('footR', [0.8, 0.0, 0.25])
    return p


def ek_pose(base, f, swing=True):
    from ablauf_carry import arm_exact
    from lib import chest_frame, fk
    p = cf_curl(base, 0.0, 40.0 * f)
    p = twist(p, -35.0 * f)
    p = figure_four(p, base)
    p = behind_head(p)
    if f and swing:
        fr = fk(p, ROOT0)
        W, (_, u, n, x) = fr['handL'][0], chest_frame(p, ROOT0)
        g = [W[i] + (fr['handL'][1][i] - W[i]) * 0.45 for i in range(3)]
        # Der Ellbogen schwenkt vor den Kopf und mit der Brust nach rechts, nicht durch den Hals
        pole = [x[i] + 0.3 * u[i] + (0.3 + 1.2 * f) * n[i] for i in range(3)]
        p = arm_exact(p, 'L', g, pole)
    return p


def ek_poses():
    base = cf_base()
    keys = []
    for f in (0, 6, 12, 18, 24):
        keys.append((f, 'A' if f == 0 else 'U%d' % f, ek_pose(base, 0.5 - 0.5 * math.cos(math.pi * f / 29))))
    keys += [(29, 'O', ek_pose(base, 1.0)), (36, 'O2', ek_pose(base, 1.0))]
    for f in (45, 54, 63):
        keys.append((f, 'D%d' % f, ek_pose(base, 0.5 + 0.5 * math.cos(math.pi * (f - 36) / 36))))
    return timed(keys, 72), base


(_EK, _EK_KEYS), _EK_B = ek_poses()
mv('ex-elbow-to-knee', _EK,
   ('Rückenlage, linkes Bein aufgestellt (Knie 90°, Fuß flach), das rechte Sprunggelenk liegt auf dem linken Knie, '
    'das rechte Knie zeigt nach außen; Hände hinter dem Kopf verschränkt.',
    {'U12': 'Brust rollt ein und dreht nach rechts, der linke Ellbogen schwenkt quer über den Körper.',
     'O': 'Oben: Brustwirbelsäule 40°, Rumpf 35° nach rechts, linker Ellbogen Richtung rechtes Knie; kurz halten.',
     'D54': 'Langsam ablegen.'},
    'Beine, Becken; rechte Schulter nahe am Boden.',
    'Kopf nicht nach vorn reißen.'),
   seq_of(_EK_KEYS),
   {'cam': [-2.4, -1.6, 1.20], 'target': [0.0, -0.35, 0.25], 'lens': 36},
   props=[mat(_EK_B)], ground='floor',
   soll={'A': {'knieL': (90, 3)}})


# ---------- #2429 Crunch auf dem Gymnastikball ----------
# Die Lende liegt auf der Ballkuppe: Rumpfknochen 'spine' waagerecht nach hinten (body lean −90), die Höhe des
# Hüftgelenks so, dass die Mitte der Lende 10 cm über der Kuppe (65 cm) liegt; Füße flach 40 cm auseinander, 50 cm vor
# der Hüfte. Die Brust (UPPER) hängt −20° unter die Waagerechte und rollt bis +30° ein; der Ball steht unter der Lende.
EB_R = 0.325


EB_LEAN = -70.0                       # Lende steigt 20° von der Hüfte zur Kuppe
EB_FEET = 0.42                        # Sprunggelenke vor der Hüfte
EB_TOP = 0.60                         # Kuppe unter der Last (Ball Ø 65 cm gibt 5 cm nach)


def eb_pose(phi, hz=None):
    from ablauf_lib import ankle_to, body, turn
    from lib import fk
    if hz is None:
        hz = _bis(lambda z: _eb_lumbar(eb_pose(0.0, z))[2] - (EB_TOP + 0.08), 0.3, 0.9)
    p = body((0.0, 0.0, hz), EB_LEAN, head=EB_LEAN)
    p = turn(p, UPPER, phi - (90.0 + EB_LEAN) - 8.0, 'x')         # 8°: Brustknochen gegen die Lende
    for sd, sx in (('L', 1), ('R', -1)):
        p = ankle_to(p, sd, [sx * 0.20, -EB_FEET, 0.088], (sx * 0.3, -1.0, 0.3))
        p['foot' + sd] = dir_to('foot' + sd, [0.0, -math.cos(math.radians(8.5)), -math.sin(math.radians(8.5))])
    p = temples(p)
    c = _eb_lumbar(p)
    p.update(BALLx=0.0, BALLy=c[1], BALLz=EB_R)
    return p


def _eb_lumbar(p):
    from lib import fk
    a, b = fk(p, ROOT0)['spine']
    return [(a[i] + b[i]) / 2 for i in range(3)]


def eb_poses():
    hz = round(_bis(lambda z: _eb_lumbar(eb_pose(0.0, z))[2] - (EB_TOP + 0.08), 0.3, 0.9), 4)
    keys = []
    for f in (0, 7, 14, 21, 28):
        keys.append((f, 'A' if f == 0 else 'U%d' % f, eb_pose(-20.0 + 50.0 * (0.5 - 0.5 * math.cos(math.pi * f / 34)),
                                                               hz)))
    keys += [(34, 'O', eb_pose(30.0, hz)), (43, 'O2', eb_pose(30.0, hz))]
    for f in (51, 60, 69):
        keys.append((f, 'D%d' % f, eb_pose(-20.0 + 50.0 * (0.5 + 0.5 * math.cos(math.pi * (f - 43) / 34)), hz)))
    return timed(keys, 77)


_EB, _EB_KEYS = eb_poses()
mv('ex-exercise-ball-crunch', _EB,
   ('Die Lende liegt auf der Kuppe des Gymnastikballs (Ø 65 cm, unter der Last 60 cm), Füße flach 40 cm auseinander; '
    'der obere Rumpf hängt 20° unter die Waagerechte über den Ball; Hände an den Kopfseiten.',
    {'U14': 'Die Brust rollt über den Ball ein.',
     'O': 'Oben: Brust 30° über der Waagerechten, Schultergelenke 84 cm; kurz halten.',
     'D60': 'Langsam zurück bis 20° unter die Waagerechte.'},
    'Ball, Füße, Becken.',
    'Ball rollt nicht, Gesäß rutscht nicht ab.'),
   seq_of(_EB_KEYS),
   {'cam': [-2.8, -0.6, 1.10], 'target': [0.0, 0.05, 0.55], 'lens': 36},
   props=[{'t': 'ball', 'r': EB_R, 'pt': 'BALL', 'color': '#3B4A6B'}], ground='none')


# ---------- #2430 Knie zum Ball anziehen (Pull-in) ----------
# Dieselbe Bewegung wie #2405 (bc_pose), im Takt der Beschreibung: 1,2 s anziehen, 0,2 s halten, 1,6 s strecken.
def pi_poses():
    keys = []
    for f in (0, 7, 14, 21):
        keys.append((f, 'A' if f == 0 else 'U%d' % f, bc_at(0.5 - 0.5 * math.cos(math.pi * f / 29))))
    keys += [(29, 'B', bc_at(1.0)), (34, 'B2', bc_at(1.0))]
    for f in (44, 54, 63):
        keys.append((f, 'D%d' % f, bc_at(0.5 + 0.5 * math.cos(math.pi * (f - 34) / 38))))
    return timed(keys, 72)


_PI, _PI_KEYS = pi_poses()
mv('ex-exercise-ball-pull-in', _PI,
   ('Hoher Stütz: Hände flach schulterbreit unter den Schultern, Arme gestreckt; Schienbeine auf der Kuppe des '
    'Gymnastikballs (Ø 65 cm), Körper gerade.',
    {'U14': 'Hüfte und Knie beugen sich, der Ball rollt zu den Händen.',
     'B': 'Knie unter der Brust, der Spann liegt oben auf dem Ball; kurz halten.',
     'D54': 'Langsam strecken, der Ball rollt zurück bis zum geraden Körper.'},
    'Hände, Schultern über den Händen.',
    'Kein Hohlkreuz.'),
   seq_of(_PI_KEYS),
   {'cam': [-3.0, -0.60, 1.10], 'target': [0.0, -0.60, 0.45], 'lens': 34},
   props=[G.matte((0.0, -0.80), laengs='y'), {'t': 'ball', 'r': BC_R, 'pt': 'BALL', 'color': '#3B4A6B'}],
   ground='clamp',
   soll={'A': {'ellbogenR': (0, 4)}, 'B': {'huefteR': (114, 8), 'knieR': (120, 5), 'ellbogenR': (0, 4)}})


# ---------- #2431 Knie anziehen auf der Flachbank ----------
# Rückenlage flach (roll_legs), Rückenfläche auf dem Polster (44 cm); das Gesäß liegt am Fußende, die Hände greifen die
# Polsterseiten neben dem Gesäß. Beine gestreckt waagrecht über das Ende hinaus; Knie zur Brust (Hüfte 110°, Knie
# 120°), das Becken rollt FB_ROLL ein (Hüftgelenk hebt FB_LIFT).
FB_TOP = 0.44
FB_LIFT = 0.04


def fb_pose(base, hip=None, knee=0.0, lift=0.0, world=None):
    from ablauf_carry import arm_exact
    p = roll_legs(base, lift, hip=hip, knee=knee, world=world, foot=-80.0)
    h = joint(cf_curl(base, 0.0, 0.0), 'thighR')
    for sd, sx in (('L', 1), ('R', -1)):
        p = arm_exact(p, sd, [sx * 0.165, h[1] + 0.02, -0.03], [sx * 1.0, 0.6, 0.6])
    p['dz'] += FB_TOP
    return p


def fb_end(base):
    """y des Fußendes des Polsters: 6 cm fußwärts der Hüftgelenke (Sitzbeinhöcker am Rand)."""
    p = fb_pose(base, world=0.0)
    return joint(p, 'thighR')[1] - 0.06


def fb_poses():
    base = cf_base()

    def at(e):
        e = round(e, 4)
        return fb_pose(base, world=0.0) if e == 0 else fb_pose(base, hip=110.0 * e, knee=120.0 * e, lift=FB_LIFT * e)
    keys = [(f, 'A' if f == 0 else 'U%d' % f, at(0.5 - 0.5 * math.cos(math.pi * f / 29))) for f in (0, 7, 14, 21)]
    keys.append((29, 'B', at(1.0)))
    keys += [(f, 'D%d' % f, at(0.5 + 0.5 * math.cos(math.pi * (f - 29) / 38))) for f in (38, 48, 57)]
    return timed(keys, 67), fb_end(base)


(_FB, _FB_KEYS), _FB_END = fb_poses()
mv('ex-flat-bench-leg-pull-in', _FB,
   ('Rückenlage längs auf der Flachbank (Polster 44 cm), Gesäß am Fußende; die Hände halten die Polsterseiten neben '
    'dem Gesäß; Beine gestreckt waagrecht über das Ende hinaus.',
    {'U14': 'Knie beugen und ziehen zur Brust.',
     'B': 'Hüfte 110°, Knie 120°, das Becken rollt leicht ein.',
     'D48': 'Langsam strecken bis die Beine wieder waagrecht sind.'},
    'Oberkörper, Hände.',
    'Beine nicht unter die Bankhöhe senken.'),
   seq_of(_FB_KEYS),
   {'cam': [-2.6, -1.4, 1.30], 'target': [0.0, -0.40, 0.60], 'lens': 34},
   props=G.flachbank(0.0, _FB_END + 0.61, oben=FB_TOP), ground='none',
   soll={'A': {'knieR': (1, 3)}, 'B': {'huefteR': (110, 4), 'knieR': (120, 4)}})


# ---------- #2432 Frosch-Sit-up ----------
# Rückenlage, Fußsohlen aneinander (Sprunggelenke 4 cm neben der Mitte, Fersen vor dem Gesäß), Knie nach außen und
# unten; Arme gekreuzt (bf_arms w 0). Brust rollt 40° ein, der Rumpf hebt um die Hüftgelenke (cf_curl).
FS_HEEL = 0.40                        # Sprunggelenke vor den Hüftgelenken
FS_POLE = 0.0                         # Knie: Höhe der Polrichtung (Knie knapp über dem Boden)


def frog_legs(p):
    from ablauf_lib import ankle_to
    h = joint(p, 'thighR')
    for sd, sx in (('L', 1), ('R', -1)):
        p = ankle_to(p, sd, [sx * 0.045, h[1] - FS_HEEL, 0.10], (sx * 1.0, -0.1, FS_POLE))
        p['foot' + sd] = dir_to('foot' + sd, [-sx * 0.25, -0.75, -0.6])
    return p


def fs_pose(base, theta, thor):
    return bf_arms(frog_legs(cf_curl(base, theta, thor)), 0.0)


def fs_poses():
    base = cf_base()

    def at(e):
        return fs_pose(base, 0.0, round(40.0 * e, 3))
    keys = [(f, 'A' if f == 0 else 'U%d' % f, at(0.5 - 0.5 * math.cos(math.pi * f / 29))) for f in (0, 7, 14, 21)]
    keys += [(29, 'O', at(1.0)), (53, 'O2', at(1.0))]
    keys += [(f, 'D%d' % f, at(0.5 + 0.5 * math.cos(math.pi * (f - 53) / 29))) for f in (60, 67, 74)]
    return timed(keys, 82), base


(_FS, _FS_KEYS), _FS_B = fs_poses()
mv('ex-frog-sit-ups', _FS,
   ('Rückenlage, Fußsohlen aneinander, Fersen vor dem Gesäß, Knie fallen nach außen (Hüfte 50° gebeugt und 50° '
    'abgespreizt); Arme vor der Brust gekreuzt, Hände an den Gegenschultern.',
    {'U14': 'Die Lende drückt flach, der Oberkörper rollt auf.',
     'O': 'Oben: Brustwirbelsäule 40°, Linie Hüfte–Schulter 20° über dem Boden; 1 s halten.',
     'D67': 'Langsam ablegen.'},
    'Füße zusammen, Knie außen, Arme gekreuzt.',
    'Knie schließen sich nicht.'),
   seq_of(_FS_KEYS),
   {'cam': [-2.4, -1.6, 1.20], 'target': [0.0, -0.35, 0.20], 'lens': 36},
   props=[mat(_FS_B)], ground='floor',
   soll={'A': {'huefteR': (52, 4)}})


# ---------- #2433 Gorilla-Klimmzug mit Knieheben ----------
# Hang im Untergriff an der Klimmzugstange (Oberkante 225 cm, Hände 60 cm), Knie 90°, Unterschenkel waagrecht nach
# hinten. Hoch: Hüftgelenke steigen um GC_RISE (Ellbogen beugen sich über die Hand-IK), die Schultern wandern 6 cm hinter
# die Stange; gleichzeitig beugt die Hüfte 0 → 110°, der Kniewinkel bleibt 90°.
GC_BAR = 2.234                         # Mitte der Stange
GC_HZ = 1.12
GC_BACK = 0.14                         # Schultern oben hinter der Stange (Kopf frei)
GC_RISE = 0.50


def gc_pose(e, rise):
    from ablauf_lib import body, hand_to
    a = math.radians(110.0 * e)
    b = a - math.radians(90.0)
    c = b + math.radians(20.0)
    p = body((0.0, 0.0, GC_HZ + rise * e), 0.0, head=0.0)
    for sd, sx in (('L', 1), ('R', -1)):
        p['thigh' + sd] = dir_to('thigh' + sd, [sx * 0.03, -math.sin(a), -math.cos(a)])
        p['shin' + sd] = dir_to('shin' + sd, [0.0, -math.sin(b), -math.cos(b)])
        p['foot' + sd] = dir_to('foot' + sd, [0.0, -math.sin(c), -math.cos(c)])
    S = [(joint(p, 'upperarmL')[i] + joint(p, 'upperarmR')[i]) / 2 for i in range(3)]
    p['dy'] += GC_BACK * e - S[1]
    for sd, sx in (('L', 1), ('R', -1)):
        p = hand_to(p, sd, [sx * 0.30, 0.0, GC_BAR], [sx * 0.35, -1.0, -0.3], hand=[0.0, 0.0, 1.0])
    return p


def gc_poses():
    def at(e):
        return gc_pose(round(e, 4), GC_RISE)
    keys = [(f, 'A' if f == 0 else 'U%d' % f, at(0.5 - 0.5 * math.cos(math.pi * f / 34))) for f in (0, 7, 14, 21, 28)]
    keys += [(34, 'O', at(1.0)), (39, 'O2', at(1.0))]
    keys += [(f, 'D%d' % f, at(0.5 + 0.5 * math.cos(math.pi * (f - 39) / 47))) for f in (48, 58, 68, 78)]
    return timed(keys, 86)


_GC, _GC_KEYS = gc_poses()
mv('ex-gorilla-chin-crunch', _GC,
   ('Hang im Untergriff an der Klimmzugstange (225 cm), Hände 60 cm auseinander, Arme gestreckt; Oberschenkel '
    'senkrecht, Knie 90°, Unterschenkel waagrecht nach hinten.',
    {'U14': 'Arme beugen, der Körper steigt; zugleich ziehen die Knie nach vorn oben.',
     'O': 'Oben: Kinn knapp über der Stange, Ellbogen 138°, Hüfte 110°, Knie vor der Brust; kurz halten.',
     'D58': 'Langsam ablassen, Hüfte strecken, Unterschenkel wieder waagrecht hinten.'},
    'Kniewinkel 90°, kein Pendeln.',
    'Kein Schwung.'),
   seq_of(_GC_KEYS),
   {'cam': [-2.9, -2.0, 1.60], 'target': [0.0, -0.05, 1.45], 'lens': 32},
   props=G.klimmzugstange(0.0), ground='none',
   soll={'A': {'ellbogenR': (2, 4), 'knieR': (90, 3)}, 'O': {'huefteR': (110, 3), 'knieR': (90, 3)}})


# ---------- #2434 Knieheben im Hang ----------
# Hang im Obergriff (Hände HK_GRIP auseinander), Arme gestreckt; das Becken rollt roll° ein (Beine samt Becken um die
# Querachse), Oberschenkel über die gemessene Hüftbeugung (Bisektion), Kniewinkel knee. Danach wird die ganze Pose so
# verschoben, dass die Hände wieder an der Stange liegen (Rumpf bleibt senkrecht, kein Pendeln).
def hang_base(grip, hz=None, bar=GC_BAR):
    from ablauf_lib import body, hand_to
    import messung
    if hz is None:                                      # Arme gestreckt (Ellbogen 3°)
        hz = _bis(lambda z: messung.winkel(hang_base(grip, z, bar), ROOT0)[0]['ellbogenR'] - 3.0, 1.0, 1.3)
    p = body((0.0, 0.0, hz), 0.0, head=0.0)
    for sd, sx in (('L', 1), ('R', -1)):
        p = hand_to(p, sd, [sx * grip / 2, 0.0, bar], [sx * 1.0, 0.3, 0.0], hand=[0.0, 0.0, 1.0])
    return p


def hang_legs(p, hip, knee, roll, foot=20.0, grip=None, bar=GC_BAR):
    """Beine im Hang: Becken roll° eingerollt, gemessene Hüftbeugung hip, Knie knee; Hände bleiben an der Stange."""
    from ablauf_lib import turn
    import messung
    g0 = [(joint(p, 'handL')[i] + joint(p, 'handR')[i]) / 2 for i in range(3)]

    def legs(a):
        q = dict(p)
        ar = math.radians(a)
        br = math.radians(a - knee)
        cr = math.radians(a - knee + foot)
        for sd, sx in (('L', 1), ('R', -1)):
            q['thigh' + sd] = dir_to('thigh' + sd, [sx * 0.02, -math.sin(ar), -math.cos(ar)])
            q['shin' + sd] = dir_to('shin' + sd, [sx * 0.02, -math.sin(br), -math.cos(br)])
            q['foot' + sd] = dir_to('foot' + sd, [0.0, -math.sin(cr), -math.cos(cr)])
        return turn(q, RC_LOWER, -roll, 'x') if roll else q
    # Der gemessene Winkel hat kein Vorzeichen: Suche erst ab der Streckung, sonst landen kleine Winkel hinter dem Körper
    def beugung(a):
        return messung.winkel(legs(a), ROOT0)[0]['huefteR']
    gerade = min(range(-30, 31, 2), key=beugung) if hip > 1 else 0.0
    a = _bis(lambda a: beugung(a) - hip, float(gerade), 230.0) if hip > 1 else 0.0
    q = legs(a)
    g = [(joint(q, 'handL')[i] + joint(q, 'handR')[i]) / 2 for i in range(3)]
    for i, k in enumerate(('dx', 'dy', 'dz')):
        q[k] += g0[i] - g[i]
    return q


HK_GRIP = 0.55


def hk_pose(e):
    return hang_legs(hang_base(HK_GRIP), 115.0 * e, 20.0 + 90.0 * e, 15.0 * e)


def hk_poses():
    base = hang_base(HK_GRIP)

    def at(e):
        e = round(e, 4)
        return hang_legs(base, 115.0 * e, 20.0 + 90.0 * e, 15.0 * e)
    keys = [(f, 'A' if f == 0 else 'U%d' % f, at(0.5 - 0.5 * math.cos(math.pi * f / 29))) for f in (0, 7, 14, 21)]
    keys += [(29, 'O', at(1.0)), (34, 'O2', at(1.0))]
    keys += [(f, 'D%d' % f, at(0.5 + 0.5 * math.cos(math.pi * (f - 34) / 38))) for f in (44, 54, 63)]
    return timed(keys, 72)


_HK, _HK_KEYS = hk_poses()
mv('ex-hanging-knee-raise', _HK,
   ('Hang im Obergriff an der Klimmzugstange (225 cm), Hände 55 cm auseinander, Arme gestreckt; Knie 20° gebeugt, '
    'Füße frei über dem Boden.',
    {'U14': 'Knie ziehen nach vorn oben.',
     'O': 'Oben: Hüfte 115°, Knie 110°, Knie über Hüfthöhe, das Becken rollt 15° ein; kurz halten.',
     'D54': 'Langsam strecken.'},
    'Arme, Schultern, kein Pendeln.',
    'Kein Schwung.'),
   seq_of(_HK_KEYS),
   {'cam': [-2.9, -2.0, 1.50], 'target': [0.0, -0.10, 1.35], 'lens': 32},
   props=G.klimmzugstange(0.0), ground='none',
   soll={'A': {'ellbogenR': (3, 3), 'knieR': (20, 3)}, 'O': {'huefteR': (115, 3), 'knieR': (110, 3)}})


# ---------- #2435 Hängender Pike ----------
# Hang im Obergriff 60 cm, Arme gestreckt senkrecht (Ziel über der Reichweite); Rumpf kippt um lean nach hinten (Becken
# rollt ein), Hüfte und Knie über hang_legs; zuletzt wird die Pose verschoben, bis die Griffmitte an der Stange liegt.
HP_GRIP = 0.60


def hp_pose(lean, hip, knee, grip=HP_GRIP, foot=20.0):
    from ablauf_lib import body, hand_to
    p = body((0.0, 0.0, 1.2), lean, head=lean)
    for sd, sx in (('L', 1), ('R', -1)):
        S = joint(p, 'upperarm' + sd)
        d = [sx * grip / 2 - S[0], 0.0, 0.58]
        p = hand_to(p, sd, [S[0] + 2.5 * d[0], S[1], S[2] + 2.5 * d[2]], [sx * 1.0, 0.3, 0.0], hand=[0.0, 0.0, 1.0])
    p = hang_legs(p, hip, knee, 0.0, foot=foot)
    g = [(joint(p, 'handL')[i] + joint(p, 'handR')[i]) / 2 for i in range(3)]
    g0 = [(joint(hang_base(HK_GRIP), 'handL')[i] + joint(hang_base(HK_GRIP), 'handR')[i]) / 2 for i in range(3)]
    for i, k in enumerate(('dx', 'dy', 'dz')):
        p[k] += g0[i] - g[i]
    return p


def hp_poses():
    def at(e):
        e = round(e, 4)
        return hp_pose(-50.0 * e, 90.0 + 60.0 * e, 90.0 - 75.0 * e)
    keys = [(f, 'A' if f == 0 else 'U%d' % f, at(0.5 - 0.5 * math.cos(math.pi * f / 38))) for f in (0, 8, 16, 24, 31)]
    keys += [(38, 'O', at(1.0)), (43, 'O2', at(1.0))]
    keys += [(f, 'D%d' % f, at(0.5 + 0.5 * math.cos(math.pi * (f - 43) / 53))) for f in (53, 64, 75, 86)]
    return timed(keys, 96)


_HP, _HP_KEYS = hp_poses()
mv('ex-hanging-pike', _HP,
   ('Hang im Obergriff an der Klimmzugstange (225 cm), Hände 60 cm auseinander, Arme gestreckt; Hüfte und Knie 90° '
    '(Oberschenkel waagrecht, Unterschenkel senkrecht), Beine geschlossen.',
    {'U16': 'Das Becken rollt ein und steigt, der Rumpf kippt nach hinten, die Knie strecken sich.',
     'O': 'Oben: Rumpf 50° zurück, Hüfte 150°, Knie 15°, Schienbeine knapp unter der Stange; kurz halten.',
     'D64': 'So langsam wie möglich zurück in die Ausgangslage.'},
    'Arme gestreckt, Griff.',
    'Kein Schwung, Arme nicht beugen.'),
   seq_of(_HP_KEYS),
   {'cam': [-2.9, -2.0, 1.60], 'target': [0.0, -0.15, 1.50], 'lens': 32},
   props=G.klimmzugstange(0.0), ground='none',
   soll={'A': {'ellbogenR': (2, 3), 'huefteR': (90, 3), 'knieR': (90, 3)},
         'O': {'ellbogenR': (2, 3), 'huefteR': (150, 3), 'knieR': (15, 3)}})


# ---------- #2436 Beinheben im Hang ----------
# Wie #2435 (hp_pose), Beine gestreckt: Hüfte 0 → 100°, der Rumpf neigt 10° zurück (Becken rollt ein), Hände 55 cm.
def hl_at(e):
    e = round(e, 4)
    return hp_pose(-10.0 * e, 100.0 * e, 0.0, grip=0.55, foot=15.0)


def hl_poses():
    keys = [(f, 'A' if f == 0 else 'U%d' % f, hl_at(0.5 - 0.5 * math.cos(math.pi * f / 34))) for f in (0, 7, 14, 21, 28)]
    keys += [(34, 'O', hl_at(1.0)), (39, 'O2', hl_at(1.0))]
    keys += [(f, 'D%d' % f, hl_at(0.5 + 0.5 * math.cos(math.pi * (f - 39) / 47))) for f in (48, 58, 68, 78)]
    return timed(keys, 86)


_HL, _HL_KEYS = hl_poses()
mv('ex-hanginglegraise', _HL,
   ('Hang im Obergriff an der Klimmzugstange (225 cm), Hände 55 cm auseinander, Arme gestreckt; Beine gestreckt '
    'geschlossen, Füße frei über dem Boden.',
    {'U14': 'Die gestreckten Beine heben nach vorn.',
     'O': 'Oben: Hüfte 100°, Füße über Hüfthöhe, das Becken rollt ein, der Rumpf neigt 10° zurück; kurz halten.',
     'D58': 'Langsam senken, unten abbremsen.'},
    'Arme gestreckt, Griff, kein Pendeln.',
    'Kein Schwung, Knie nicht beugen.'),
   seq_of(_HL_KEYS),
   {'cam': [-2.9, -2.0, 1.50], 'target': [0.0, -0.20, 1.35], 'lens': 32},
   props=G.klimmzugstange(0.0), ground='none',
   soll={'A': {'ellbogenR': (2, 3), 'knieR': (0, 3)}, 'O': {'huefteR': (100, 3), 'knieR': (0, 3)}})


# ---------- #2437 Hüftbeugen mit Band ----------
# Stand, Hände an den Hüften; Loop-Band vom Pfosten 70 cm hinter der Figur (10 cm hoch) zum rechten Sprunggelenk
# (band_knoechel aus ablauf_hip_adduction). Rechtes Knie hebt: Hüfte 0 → 90°, Knie 0 → 90°.
HB_POST = (-0.08, 0.70)


def hb_pose(e):
    from ablauf_lib import BECKENKAMM, ankle_to, body, hand_body
    p = body((0.0, 0.0, 0.94), 0.0)
    h = joint(p, 'thighL')
    p = ankle_to(p, 'L', [h[0], h[1], 0.088])
    p['footL'] = dir_to('footL', [0.0, -math.cos(math.radians(8.5)), -math.sin(math.radians(8.5))])
    a = math.radians(90.0 * e)
    b = a - math.radians(90.0 * e)
    p['thighR'] = dir_to('thighR', [-0.02, -math.sin(a), -math.cos(a)])
    p['shinR'] = dir_to('shinR', [-0.02, -math.sin(b), -math.cos(b)])
    c = b + math.radians(90.0 - 8.5 - 15.0 * e)
    p['footR'] = dir_to('footR', [0.0, -math.sin(c), -math.cos(c)])
    p = hand_body(p, 'L', *BECKENKAMM)
    return hand_body(p, 'R', *BECKENKAMM)


def hb_props(pa):
    from ablauf_hip_adduction import band_knoechel
    x, y = HB_POST
    return [G.rohr([x, y, 0.0], [x, y, 1.00], 0.04, G.SCHWARZ),
            G.quader(x - 0.20, x + 0.20, y - 0.20, y + 0.20, 0.0, 0.02, G.SCHWARZ)] + \
        band_knoechel(pa, 'R', [x, y - 0.04, 0.10])


def hb_poses():
    def at(e):
        return hb_pose(round(e, 4))
    keys = [(f, 'A' if f == 0 else 'U%d' % f, at(0.5 - 0.5 * math.cos(math.pi * f / 24))) for f in (0, 6, 12, 18)]
    keys += [(24, 'O', at(1.0)), (38, 'O2', at(1.0))]
    keys += [(f, 'D%d' % f, at(0.5 + 0.5 * math.cos(math.pi * (f - 38) / 29))) for f in (45, 52, 60)]
    return timed(keys, 67)


(_HB, _HB_KEYS) = hb_poses()
mv('ex-hip-flexion-with-band', _HB,
   ('Stand mit dem Rücken zu einem Pfosten (70 cm hinter der Figur), Hände an den Hüften; Loop-Band vom Pfosten '
    '(10 cm hoch) um das rechte Sprunggelenk, leicht gespannt.',
    {'U12': 'Das rechte Knie hebt nach vorn oben, das Band dehnt sich.',
     'O': 'Oben: Hüfte 90°, Knie 90°, Oberschenkel waagrecht; halten.',
     'D52': 'Langsam zurück, der Fuß setzt wieder auf.'},
    'Rumpf aufrecht, Standbein.',
    'Linker Fuß flach am Boden.'),
   seq_of(_HB_KEYS),
   {'cam': [-2.8, -1.8, 1.10], 'target': [0.0, 0.10, 0.70], 'lens': 36},
   props=hb_props(_HB['A']),
   soll={'A': {'knieL': (2, 3)}, 'O': {'huefteR': (90, 3), 'knieR': (90, 3), 'rumpf': (0, 2)}})


# ---------- #2438 Sit-up auf der Negativbank ----------
# Wie #2423 (ng_base, −15°, Beine unter den Rollen); Hände hinter dem Kopf. Aufrollen: Lende und Brust um die Querachse
# (ablauf_rotation.UPPER ab der Lende IS_LUMB, dann die Brust IS_THOR), bis die Linie Hüfte–Schulter 85° gegen das
# Polster steht.
IS_THOR = 20.0


def is_pose(base, theta, thor):
    """theta: Rumpf um die Hüftgelenke aufgerichtet (Grad gegen das Polster), Beine aus base."""
    from ablauf_chest_fly import lean_for
    from ablauf_lib import body, turn
    ln = lean_for(-90.0 - 15.0 + theta)
    p = body((0.0, 0.0, 1.0), ln, head=ln)
    hb, h = joint(base, 'thighR'), joint(p, 'thighR')
    for i, k in enumerate(('dx', 'dy', 'dz')):
        p[k] += hb[i] - h[i]
    for b in ('thigh', 'shin', 'foot'):
        for sd in 'LR':
            p[b + sd] = base[b + sd]
    p = turn(p, UPPER, thor, 'x') if thor else p
    return behind_head(p)


def is_line(p):
    from lib import fk
    f = fk(p, ROOT0)
    h = [(f['thighL'][0][i] + f['thighR'][0][i]) / 2 for i in range(3)]
    s = [(f['upperarmL'][0][i] + f['upperarmR'][0][i]) / 2 for i in range(3)]
    return math.degrees(math.atan2(s[2] - h[2], s[1] - h[1]))


def is_poses():
    b, pv, ro = ng_base()
    top = round(_bis(lambda t: is_line(is_pose(b, t, IS_THOR)) - 70.0, 0.0, 100.0), 3)

    def at(e):
        e = round(e, 4)
        return is_pose(b, top * e, IS_THOR * min(1.0, 3.0 * e))
    keys = [(f, 'A' if f == 0 else 'U%d' % f, at(0.5 - 0.5 * math.cos(math.pi * f / 34))) for f in (0, 7, 14, 21, 28)]
    keys += [(34, 'O', at(1.0)), (38, 'O2', at(1.0))]
    keys += [(f, 'D%d' % f, at(0.5 + 0.5 * math.cos(math.pi * (f - 38) / 39))) for f in (46, 54, 62, 70)]
    return timed(keys, 77), pv, ro


(_IS, _IS_KEYS), _IS_PV, _IS_RO = is_poses()
mv('ex-incline-crunches', _IS,
   ('Rückenlage auf der Negativbank (−15°, Kopf 30 cm tiefer als das Becken), Beine hinter den Fußrollen, Knie 90°; '
    'Hände hinter dem Kopf.',
    {'U14': 'Brust rollt ein, dann richtet sich der Rumpf um die Hüftgelenke auf.',
     'O': 'Oben: Rumpf 85° gegen das Polster, Ellbogen zeigen zu den Knien; kurz halten.',
     'D54': 'Langsam zurücklegen.'},
    'Beine an den Rollen.',
    'Kein Schwung, Kopf nicht nach vorn ziehen.'),
   seq_of(_IS_KEYS),
   {'cam': [-2.7, -0.4, 1.30], 'target': [0.0, 0.15, 0.70], 'lens': 36},
   props=G.hantelbank(-15, 0.0, _IS_PV, rollen=_IS_RO))


# ---------- #2439 Klappmesser (Jackknife-Sit-up) ----------
# Rückenlage gestreckt; Rumpf (cf_sit, Linie Hüfte–Schulter jk_line) und gestreckte Beine (leg_set) heben zugleich bis je
# 55°, nur das Gesäß liegt auf. Arme: über dem Kopf (5 cm über dem Boden) → senkrecht → Fingerspitzen an den Schienbeinen.
def jk_pose(base, f, arms, legs=None):
    th = _bis(lambda t: bf_line(cf_sit(base, t))[0] - 55.0 * f, -10.0, 90.0) if f else 0.0
    p = cf_sit(base, th, head=10.0 * f)
    lw = 55.0 * f if legs is None else legs
    for sd in 'LR':
        p = leg_set(p, sd, lw, 0.0, -60.0)
    if arms == 'over':
        p = _arms_dir(p, [0.0, 1.0, 0.0])
    elif arms == 'up':
        p = _arms_dir(p, [0.0, -0.25, 1.0])
    else:
        from lib import fk
        fr = fk(p, ROOT0)
        for sd, sx in (('L', 1), ('R', -1)):
            a, b = fr['shin' + sd]
            t = [a[i] + (b[i] - a[i]) * 0.25 for i in range(3)]
            t[0] += sx * 0.06
            t[2] += 0.05
            p = arm_exact_(p, sd, t, [sx * 1.0, 0.0, -0.3])
    return p


def jk_poses():
    base = cf_base()

    def at(e):
        e = round(e, 4)
        return jk_pose(base, e, 'over' if e < 0.2 else ('up' if e < 0.8 else 'grip'))
    keys = [(0, 'A', at(0.0)), (5, 'U5', at(0.1)), (12, 'U12', at(0.5)), (24, 'O', at(1.0)), (29, 'O2', at(1.0)),
            (40, 'D40', at(0.5)), (52, 'D52', at(0.1))]
    return timed(keys, 62), base


(_JK, _JK_KEYS), _JK_B = jk_poses()
mv('ex-jackknife-sit-up', _JK,
   ('Rückenlage, Beine gestreckt und geschlossen, Arme gestreckt über dem Kopf knapp über dem Boden.',
    {'U12': 'Arme schwingen gestreckt nach vorn, Rumpf und gestreckte Beine heben zugleich.',
     'O': 'Oben: Rumpf und Beine je 55° über dem Boden, nur das Gesäß liegt auf; Fingerspitzen an den Schienbeinen.',
     'D40': 'Arme und Beine zurück, die Fersen bleiben knapp über dem Boden.'},
    'Knie gestreckt, Gesäß am Boden.',
    'Füße schlagen nicht auf.'),
   seq_of(_JK_KEYS),
   {'cam': [-2.6, -1.5, 1.10], 'target': [0.0, -0.40, 0.30], 'lens': 36},
   props=[mat(_JK_B)], ground='floor',
   soll={'A': {'knieR': (0, 3)}, 'O': {'huefteR': (110, 4), 'knieR': (0, 3)}})


# ---------- #2440 Janda-Sit-up ----------
# Rückenlage, Knie 90°, Füße flach, Arme gekreuzt (bf_arms w 0). Nach dem Spannen rollt zuerst die Brust ein (JS_THOR),
# dann richtet sich der Rumpf um die Hüftgelenke auf, bis die Linie Hüfte–Schulter 60° steht.
JS_THOR = 30.0


def js_poses():
    base = cf_base()
    top = round(_bis(lambda t: bf_line(cf_curl(base, t, JS_THOR))[0] - 60.0, 0.0, 90.0), 3)

    def at(e):
        e = round(e, 4)
        return bf_arms(cf_curl(base, top * max(0.0, (e - 0.3) / 0.7), JS_THOR * min(1.0, e / 0.3), head=10.0 * e), 0.0)
    keys = [(0, 'A', at(0.0)), (12, 'S', at(0.0))]
    keys += [(12 + f, 'U%d' % f, at(0.5 - 0.5 * math.cos(math.pi * f / 48))) for f in (8, 16, 24, 32, 40)]
    keys.append((60, 'O', at(1.0)))
    keys += [(60 + f, 'D%d' % f, at(0.5 + 0.5 * math.cos(math.pi * f / 60))) for f in (10, 20, 30, 40, 50)]
    return timed(keys, 120), base


(_JS, _JS_KEYS), _JS_B = js_poses()
mv('ex-janda-sit-up', _JS,
   ('Rückenlage, Knie 90°, Füße flach, Arme vor der Brust gekreuzt.',
    {'S': 'Fersen ziehen gegen den Boden Richtung Gesäß (ohne zu rutschen), das Gesäß ist fest.',
     'U24': 'Wirbel für Wirbel aufrollen.',
     'O': 'Oben: Rumpf 60°.',
     'D30': 'Langsam ablegen.'},
    'Fersen, Füße, Gesäß.',
    'Füße heben nicht ab.'),
   seq_of(_JS_KEYS),
   {'cam': [-2.4, -1.6, 1.20], 'target': [0.0, -0.35, 0.30], 'lens': 36},
   props=[mat(_JS_B)], ground='floor',
   soll={'A': {'knieR': (90, 3)}, 'O': {'knieR': (90, 3)}})


# ---------- #2441 Kettlebell-Acht ----------
# Breiter Stand (Sprunggelenke 35 cm neben der Mitte, Fußspitzen 15° außen), Knie 30°, Rumpf 60° vor (st_body). Der
# Griff läuft auf einer liegenden Acht um die Knie (x = F8_AX sin θ, y = Knie + F8_AY sin 2θ; vorn höher). Die haltende
# Hand folgt dem Griff (arm_exact), die freie wandert hinter den Beinen zur nächsten Übergabe; die Kugel hängt unter
# dem Griff der haltenden Hand (Punkt KB).
F8_AX, F8_AY = 0.38, 0.20
F8_T0 = 0.3                            # Übergaben bei θ = 0.3 und π + 0.3 (hinter den Beinen, nahe der Mitte)


def f8_body():
    from ablauf_olympic import st_body
    return st_body(30.0, 60.0, 0.35, 15.0)


def f8_grip(base, th):
    """Griff auf der Acht: vorn F8_AY vor den Knien und F8_ZF hoch, hinten F8_BY hinter ihnen und F8_ZB hoch."""
    k = (joint(base, 'shinL')[1] + joint(base, 'shinR')[1]) / 2
    w = math.sin(2 * th)
    if w < 0:
        return [F8_AX * math.sin(th), k + F8_AY * w, F8_ZM - (F8_ZF - F8_ZM) * w]
    return [F8_AX * math.sin(th), k + F8_BY * w, F8_ZM + (F8_ZB - F8_ZM) * w]


F8_BY = 0.18
F8_ZM, F8_ZF, F8_ZB = 0.58, 0.66, 0.58


def f8_pose(base, th):
    from ablauf_carry import _grip
    from ablauf_olympic import KB_DROP
    t = th % (2 * math.pi)
    right = t >= math.pi + F8_T0 or t < F8_T0 or abs(t - F8_T0) < 1e-6
    hold, free = ('R', 'L') if right else ('L', 'R')
    g = f8_grip(base, th)
    p = arm_exact_(dict(base), hold, g, [(1 if hold == 'L' else -1) * 0.8, 0.2, -0.3])
    # freie Hand: von der letzten Übergabe hinter den Beinen zur nächsten
    a, b = (F8_T0, math.pi + F8_T0) if free == 'R' else (math.pi + F8_T0, F8_T0 + 2 * math.pi)
    tt = t if t >= a else t + 2 * math.pi
    s = min(1.0, max(0.0, (tt - a) / (b - a)))
    ga, gb = f8_grip(base, a), f8_grip(base, b)
    gf = [ga[i] + (gb[i] - ga[i]) * s for i in range(3)]
    gf[1] += 0.06 * math.sin(math.pi * s)
    p = arm_exact_(p, free, gf, [(1 if free == 'L' else -1) * 0.8, 0.2, -0.3])
    G = _grip(p, hold)
    return dict(p, KBx=G[0], KBy=G[1], KBz=G[2] - KB_DROP)


def f8_props():
    from ablauf_olympic import KB_BLUE
    h = lambda dx: {'at': 'p:KB', 'off': [dx, 0.0, 0.19]}
    return [{'t': 'ball', 'r': 0.105, 'pt': 'KB', 'color': KB_BLUE},
            G.rohr(h(-0.055), h(0.055), 0.0165, '#2A2E37'),
            G.rohr(h(-0.055), {'at': 'p:KB', 'off': [-0.07, 0.0, 0.06]}, 0.0165, '#2A2E37'),
            G.rohr(h(0.055), {'at': 'p:KB', 'off': [0.07, 0.0, 0.06]}, 0.0165, '#2A2E37')]


def f8_poses():
    base = f8_body()
    t0 = -F8_T0 - 0.6                                  # Anfang vor dem rechten Knie
    span = 2 * math.pi
    ths = sorted(set([round(t0 + span * i / 12, 4) for i in range(12)] + [F8_T0, math.pi + F8_T0]))
    keys = []
    for th in ths:
        f = round(72 * (th - t0) / span)
        keys.append((f, 'A' if f == 0 else 'T%d' % f, f8_pose(base, th)))
    return timed(keys, 72), base


(_F8, _F8_KEYS), _F8_B = f8_poses()
mv('ex-kettlebell-figure-8', _F8,
   ('Breiter Stand (Fersen 70 cm), Knie 30°, Rumpf 60° vorgeneigt, Rücken gerade; Kettlebell 12 kg in der rechten Hand '
    'vor dem rechten Knie.',
    {'T12': 'Die rechte Hand führt die Kettlebell zwischen den Beinen nach hinten; die linke greift hinter den Beinen zu '
            'und übernimmt.',
     'T30': 'Die linke Hand führt sie außen um das linke Bein nach vorn und wieder zwischen den Beinen nach hinten.',
     'T48': 'Übergabe an die rechte Hand hinter den Beinen; außen um das rechte Bein nach vorn.'},
    'Rücken gerade, Rumpfneigung, Füße.',
    'Die Kettlebell schlägt nicht an die Beine.'),
   seq_of(_F8_KEYS),
   {'cam': [-3.0, -1.4, 1.20], 'target': [0.0, -0.05, 0.60], 'lens': 38},
   props=f8_props(),
   soll={'A': {'knieR': (30, 3)}})


# ---------- #2442 Kettlebell zwischen den Beinen übergeben ----------
# Stand wie #2441 mit Fersen 60 cm. Der Griff läuft auf einem W: außen am rechten Knie – vorn – Mitte zwischen den Knien
# (Übergabe, beide Hände am Henkel) – vorn – außen am linken Knie und zurück (u = −1 … 1). Die freie Hand wartet vor
# ihrem Knie und kommt zur Übergabe.
PB_AX, PB_FRONT = 0.38, 0.18


def pb_body():
    from ablauf_olympic import st_body
    return st_body(30.0, 60.0, 0.30, 15.0)


def pb_grip(base, u):
    k = (joint(base, 'shinL')[1] + joint(base, 'shinR')[1]) / 2
    return [PB_AX * u, k - PB_FRONT * math.sin(math.pi * abs(u)), F8_ZM + 0.06 * math.sin(math.pi * abs(u))]


def pb_pose(base, u):
    from ablauf_carry import _grip
    from ablauf_olympic import KB_DROP
    hold, free = ('R', 'L') if u <= 0 else ('L', 'R')
    g = pb_grip(base, u)
    p = arm_exact_(dict(base), hold, g, [(1 if hold == 'L' else -1) * 0.8, 0.2, -0.3])
    sx = 1 if free == 'L' else -1
    k = joint(base, 'shin' + free)
    rest = [k[0] - sx * 0.02, k[1] - 0.12, k[2] + 0.12]
    c = pb_grip(base, 0.0)
    w = 1.0 - min(1.0, abs(u) / 0.6)
    gf = [rest[i] + (c[i] - rest[i]) * w for i in range(3)]
    p = arm_exact_(p, free, gf, [sx * 0.8, 0.2, -0.3])
    G = _grip(p, hold)
    return dict(p, KBx=G[0], KBy=G[1], KBz=G[2] - KB_DROP)


def pb_poses():
    base = pb_body()
    us = [-1.0, -0.75, -0.5, -0.25, 0.0, 0.25, 0.5, 0.75, 1.0]
    keys = [(round(29 * i / 8), 'A' if i == 0 else 'H%d' % i, pb_pose(base, u)) for i, u in enumerate(us)]
    keys += [(29 + round(29 * i / 8), 'R%d' % i, pb_pose(base, u)) for i, u in enumerate(reversed(us)) if 0 < i < 8]
    return timed(keys, 58)


_PB, _PB_KEYS = pb_poses()
mv('ex-kettlebell-pass-between-the-legs', _PB,
   ('Breiter Stand (Fersen 60 cm), Knie 30°, Rumpf 60° vorgeneigt, Rücken gerade; Kettlebell 12 kg in der rechten '
    'Hand außen am rechten Knie, die linke Hand vor dem linken Knie.',
    {'H4': 'Die rechte Hand führt die Kettlebell vorn herum zwischen die Knie, die linke übernimmt.',
     'H8': 'Die linke Hand führt sie nach vorn außen um das linke Knie.',
     'R4': 'Gleicher Weg zurück zur rechten Hand.'},
    'Rücken gerade, Füße.',
    'Kein Rundrücken.'),
   seq_of(_PB_KEYS),
   {'cam': [-3.0, -1.4, 1.20], 'target': [0.0, -0.05, 0.60], 'lens': 38},
   props=f8_props(),
   soll={'A': {'knieR': (30, 3)}})


# ---------- #2443 Knieheben im Captain's Chair ----------
# Wie #2414 (cc_pose 0), Beine über hang_legs: Becken rollt CK_ROLL° ein, Hüfte 0 → 120°, Knie 0 → 110°; die Hände
# bleiben an den Griffen.
CK_ROLL = 15.0


def ck_pose(e):
    return hang_legs(cc_pose(0.0), 120.0 * e, 110.0 * e, CK_ROLL * e, foot=10.0)


def ck_poses():
    def at(e):
        return ck_pose(round(e, 4))
    keys = [(f, 'A' if f == 0 else 'U%d' % f, at(0.5 - 0.5 * math.cos(math.pi * f / 29))) for f in (0, 7, 14, 21)]
    keys += [(29, 'O', at(1.0)), (39, 'O2', at(1.0))]
    keys += [(f, 'D%d' % f, at(0.5 + 0.5 * math.cos(math.pi * (f - 39) / 38))) for f in (48, 58, 67)]
    return timed(keys, 77)


_CK, _CK_KEYS = ck_poses()
mv('ex-knee-hip-raise-on-parallel-bars', _CK,
   ("Captain's Chair: Unterarme auf den Polstern (Ellbogen 90°), Hände an den Griffen, unterer Rücken am Polster; "
    'Beine hängen gestreckt.',
    {'U14': 'Knie ziehen nach vorn oben.',
     'O': 'Oben: Hüfte 120°, Knie 110°, das Becken rollt ein, Knie auf Brusthöhe; halten.',
     'D58': 'Langsam senken bis zum gestreckten Hang.'},
    'Oberkörper, Schultern, Unterarme.',
    'Kein Schwung.'),
   seq_of(_CK_KEYS),
   {'cam': [-2.2, -2.6, 1.40], 'target': [0.0, -0.20, 1.00], 'lens': 36},
   props=cc_props(_CK['A']), ground='none',
   soll={'A': {'ellbogenR': (90, 3)}, 'O': {'huefteR': (120, 3), 'knieR': (110, 3)}})


# ---------- #2444 Knieheben im Hang (Oberschenkel waagrecht) ----------
def kr_poses():
    base = hang_base(HK_GRIP)

    def at(e):
        e = round(e, 4)
        return hang_legs(base, 90.0 * e, 20.0 + 70.0 * e, 0.0)
    keys = [(f, 'A' if f == 0 else 'U%d' % f, at(0.5 - 0.5 * math.cos(math.pi * f / 29))) for f in (0, 7, 14, 21)]
    keys += [(29, 'O', at(1.0)), (43, 'O2', at(1.0))]
    keys += [(f, 'D%d' % f, at(0.5 + 0.5 * math.cos(math.pi * (f - 43) / 39))) for f in (53, 63, 73)]
    return timed(keys, 82)


_KR, _KR_KEYS = kr_poses()
mv('ex-knee-raises', _KR,
   ('Hang im Obergriff an der Klimmzugstange (225 cm), Hände 55 cm auseinander, Arme gestreckt; Knie 20° gebeugt, '
    'Füße frei über dem Boden.',
    {'U14': 'Die Knie heben nach vorn.',
     'O': 'Oben: Hüfte 90°, Knie 90°, Oberschenkel waagrecht, Unterschenkel senkrecht; halten.',
     'D63': 'Langsam senken.'},
    'Arme, Rumpf, kein Pendeln.',
    'Kein Schwung.'),
   seq_of(_KR_KEYS),
   {'cam': [-2.9, -2.0, 1.50], 'target': [0.0, -0.10, 1.35], 'lens': 32},
   props=G.klimmzugstange(0.0), ground='none',
   soll={'A': {'ellbogenR': (3, 3), 'knieR': (20, 3)}, 'O': {'huefteR': (90, 3), 'knieR': (90, 3)}})


# ---------- #2445 L-Halte am Boden ----------
# Langsitz (ablauf_anti_extension.lsit_support), Hände flach neben den Hüften (palm, Finger nach vorn). Die gestreckten
# senkrechten Arme reichen bei flachen Händen nur LH_LIFT unter die Sitzhöhe: um so viel hebt das Becken, die Beine
# stehen dabei waagrecht (Hüfte 90°), Fußspitzen gestreckt.
LH_HX = 0.20


def lh_pose(lift, legs):
    from ablauf_anti_extension import lsit_support
    from ablauf_carry import palm
    if legs is None:
        p = _lh_depress(lsit_support(lift), lift)
    else:
        p = lsit_support(lift, legs=legs, foot=(0.0, -1.0, 0.05))
    p = _lh_depress(p, lift)
    S = joint(p, 'upperarmR')
    for sd, sx in (('L', 1), ('R', -1)):
        p = palm(p, sd, sx * LH_HX, -S[1] - 0.02)
    return p


LH_DEP = 0.07                          # Schultern tief: Schlüsselbeine kippen 7 cm


def _lh_depress(p, lift):
    from ablauf_olympic import shrug
    return shrug(p, -LH_DEP)


def lh_lift():
    """Größter Hub, bei dem die flachen Hände noch am Boden liegen (Handgelenk 5 cm hoch, Arme gestreckt)."""
    return _bis(lambda z: joint(lh_pose(z, 0.0), 'handR')[2] - 0.052, 0.0, 0.12)


def lh_poses():
    top = round(lh_lift(), 4)
    S = lh_pose(0.0, None)
    U = lh_pose(top, 0.0)
    M = lh_pose(top * 0.5, 0.0)
    return {'S': S, 'M': M, 'U': U}, top


_LH, _LH_TOP = lh_poses()
mv('ex-l-hold', _LH,
   ('Langsitz auf der Matte, Beine gestreckt, Hände flach neben den Hüften, Finger nach vorn.',
    {'M': 'Die Schultern drücken nach unten, Gesäß und Beine heben gleichzeitig ab.',
     'U': 'Halten: Arme gestreckt senkrecht, Schultern tief, Gesäß knapp über dem Boden, Beine gestreckt waagrecht '
          '(Hüfte 90°), Fußspitzen gestreckt, Rumpf senkrecht.',
     'S': 'Absetzen.'},
    'Alles während des Haltens.',
    'Nur die Hände am Boden; Fersen schleifen nicht.'),
   [['S', 'M', 10], ['M', 'U', 9], ['U', 'U', 82], ['U', 'S', 19]],
   {'cam': [-2.6, -0.35, 0.45], 'target': [0.0, -0.35, 0.33], 'lens': 36},
   props=[G.matte((0.0, -0.40), laengs='y')], ground='none',
   soll={'U': {'ellbogenR': (2, 3), 'huefteR': (90, 2), 'knieR': (0, 2), 'rumpf': (0, 2)}})
