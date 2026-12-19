"""Charge 8: Kondition (cardio, sprint, jump, carry, olympic_lift). Jede Bewegung folgt dem Ausführungstext.

Fortbewegung (Gehen, Laufen, Sprinten, Tragen) wird auf der Stelle gezeigt: ein vollständiger Schrittzyklus, der sich
wiederholt, wie auf einem Laufband. Haltungen mit freien Gliedern stehen als absolute Winkel (T, L, A aus der Charge
Mobilität), Haltungen mit festen Punkten (Pedale, Griffe, Stange) über die IK-Helfer aus beine.py. Sprünge heben den
Körper über dz an (Boden „clamp“: nichts sinkt ein, in der Luft schwebt die Figur frei). Geworfene Bälle und Seile
folgen Punkten aus der Pose (render.py: Punkt „p:<name>“).
"""
import math

import beine as B
import mobilitaet as _MO
from lib import fk, grip_at, merge, point, reach, side, stand_on, tilt

M = {}
SPEC = {}

T, A, L = _MO.T, _MO.A, _MO.L
box, DARK, MID = B.box, B.DARK, B.MID
ANK = ['ankles', None]
ROOT0 = B.ROOT0
SIDE = {'cam': [-3.4, -1.3, 1.2], 'target': [0, 0, 0.85], 'lens': 48}       # von rechts, leicht von vorn
SIDE_LO = {'cam': [-3.3, -1.4, 0.9], 'target': [0, 0, 0.6], 'lens': 46}
SIDE_WIDE = {'cam': [-4.2, -1.8, 1.3], 'target': [0, -0.2, 0.8], 'lens': 46}
FRONT = {'cam': [2.7, -2.6, 1.15], 'target': [0, 0, 0.85], 'lens': 48}
FRONT_WIDE = {'cam': [3.2, -3.2, 1.3], 'target': [0, 0, 0.85], 'lens': 46}
FACE = {'cam': [0.8, -3.9, 1.25], 'target': [0, 0, 0.9], 'lens': 46}
FLOOR_SIDE = {'cam': [-3.0, -1.7, 1.4], 'target': [0, -0.1, 0.4], 'lens': 40}
STEH = 'Füße stehen auf dem Boden bzw. Gerät; nichts sinkt ein, in der Luft schwebt die Figur frei.'
LAUF = 'Immer mindestens ein Fuß am Boden bzw. auf dem Band, außer in der Flugphase des Laufens; nichts sinkt ein.'


def sp(mid, start, pose, ruhig, boden=STEH):
    SPEC[mid] = {'start': start, 'pose': pose, 'ruhig': ruhig, 'boden': boden}


def mv(mid, poses, seq, spec, cam=SIDE, anchor=ANK, ground='clamp', hold='none', props=None, extra=None):
    M[mid] = merge(cam, {'anchor': anchor, 'ground': ground, 'hold': hold, 'props': props or [], 'poses': poses,
                         'seq': seq}, extra or {})
    sp(mid, *spec)


def P(*parts, **kw):
    """Haltung aus Teilen; kw: dx, dy, dz und Punkte (z. B. ballx)."""
    return merge(*parts, kw)


def cycle(keys, n, reps):
    """Ablauf A→B→C→…→A mit n Frames je Abschnitt, reps Wiederholungen."""
    seq = [[keys[i], keys[(i + 1) % len(keys)], n] for i in range(len(keys))]
    return seq * reps


def hands_at(p, an=ANK):
    """Mitte der Griffe beider Hände (für Bälle aus der Pose)."""
    r = fk(p, an)
    g = [0.0, 0.0, 0.0]
    for s in 'LR':
        h, e = r['hand' + s]
        for i in range(3):
            g[i] += (h[i] + (e[i] - h[i]) * 0.45) / 2
    return g


_REST = fk({}, ANK)
ANK_Z = _REST['shinL'][1][2]


def plant(p, s, lift=0.0, foot_drop=0.0):
    """Verschiebt die Haltung senkrecht, sodass das Sprunggelenk der Seite s (L, R oder LR = tieferes) auf Standhöhe
    liegt, plus lift (Sprunghöhe); foot_drop: Sprunggelenk tiefer bzw. höher (Stand auf den Zehen > 0)."""
    r = fk(dict(p, dz=0.0), ANK)
    z = min(r['shin' + k][1][2] for k in s)
    return dict(p, dz=ANK_Z + foot_drop + lift - z)


def lift_to(p, h):
    """Verschiebt die Haltung senkrecht, sodass ihr tiefster Punkt (Fersen, Zehen, Knie) auf Höhe h liegt."""
    r = fk(dict(p, dz=0.0), ANK)
    low = min(min(r['shin' + k][1][2] - 0.045, r['foot' + k][1][2] - 0.02, r['thigh' + k][1][2] - 0.055) for k in 'LR')
    return dict(p, dz=h - low)


# ======================================================================================================================
# Gehen und Laufen (auf der Stelle)
# ======================================================================================================================
def arms_run(fl, fr, bend=90, out=-8):
    """Arme gegengleich: fl/fr = Oberarm nach vorn (Grad, negativ = nach hinten), Ellbogen um bend gebeugt."""
    return merge(A('L', [fl, out], [fl + bend, out]), A('R', [fr, out], [fr + bend, out]))


def gait(kind):
    """Vier Haltungen eines Schrittzyklus: C1 linker Fuß vorn aufgesetzt, P1 rechtes Bein schwingt vorbei,
    C2 rechter Fuß vorn, P2 linkes Bein schwingt vorbei."""
    if kind == 'walk':
        t, front, back, swing, arm, bend = T(2, head=0), (24, 18, 14), (-16, -22, -24), (18, -22, 0), 18, 14
        stance = (0, 0, 0)
    elif kind == 'hike':
        t, front, back, swing, arm, bend = T(8, head=2), (30, 20, 10), (-12, -26, -20), (30, -10, 0), 20, 18
        stance = (4, -4, 0)
    elif kind == 'jog':
        t, front, back, swing, arm, bend = T(6, head=0), (28, 12, 8), (-20, -70, -40), (45, -55, -10), 30, 90
        stance = (6, -18, -6)
    elif kind == 'run':
        t, front, back, swing, arm, bend = T(8, head=2), (34, 12, 6), (-26, -85, -50), (58, -50, -10), 38, 90
        stance = (8, -22, -6)
    elif kind == 'sprint':
        t, front, back, swing, arm, bend = T(14, head=6), (48, 18, 4), (-30, -70, -55), (80, -20, 0), 60, 95
        stance = (12, -26, -10)
    else:
        raise ValueError(kind)

    def legs(lead, a, b):
        o = 'R' if lead == 'L' else 'L'
        return merge(L(lead, *a), L(o, *b))
    c1 = P(t, legs('L', front, back), arms_run(-arm, arm, bend))
    p1 = P(t, legs('L', stance, swing), arms_run(0, 0, bend))
    c2 = P(t, legs('R', front, back), arms_run(arm, -arm, bend))
    p2 = P(t, legs('R', stance, swing), arms_run(0, 0, bend))
    if kind in ('run', 'sprint', 'jog'):   # kurze Flugphase im Wechsel
        p1['dz'] = p2['dz'] = 0.0
    return {'C1': c1, 'P1': p1, 'C2': c2, 'P2': p2}


GAIT_TXT = {
    'C1': 'Linker Fuß vorn aufgesetzt, rechtes Bein hinten, rechter Arm schwingt vor.',
    'P1': 'Linkes Bein trägt unter dem Körper, das rechte Bein schwingt nach vorn.',
    'C2': 'Rechter Fuß vorn aufgesetzt, linkes Bein hinten, linker Arm schwingt vor.',
    'P2': 'Rechtes Bein trägt, das linke Bein schwingt nach vorn.'}
G4 = ['C1', 'P1', 'C2', 'P2']

# Laufband: Band (flach am Boden), Seitenholme, Konsole vorn
TREAD = [box([0, 0.05, 0.004], [0.3, 0.9, 0.004], MID), box([0, 0.05, 0.03], [0.36, 0.95, 0.02], DARK)] + [
    box([sx * 0.34, -0.9, 0.6], [0.025, 0.025, 0.6], DARK) for sx in (-1, 1)] + [
    box([0, -0.95, 1.18], [0.34, 0.08, 0.06], DARK)] + [
    {'t': 'line', 'from': [sx * 0.34, -0.9, 1.0], 'to': [sx * 0.34, -0.45, 1.0], 'r': 0.016} for sx in (-1, 1)]
TREAD_CAM = {'cam': [-3.6, -2.2, 1.4], 'target': [0, -0.2, 0.8], 'lens': 44}

for mid, kind, frames, reps, start, ruhig, props, cam in [
    ('m-walk', 'walk', 9, 4, 'Aufrecht, Blick nach vorn, Schultern locker.', 'Ferse setzt zuerst auf, der Fuß rollt bis zur Spitze ab; Arme schwingen locker gegengleich.', [], SIDE),
    ('m-walk-treadmill', 'walk', 9, 4, 'Auf dem Laufband, aufrecht, ohne sich an den Haltegriffen festzuhalten.', 'Gleichmäßige Schritte mittig auf dem Band; Arme schwingen gegengleich.', TREAD, TREAD_CAM),
    ('m-hike', 'hike', 10, 3, 'Gehen im Gelände, Oberkörper leicht nach vorn geneigt, kürzere Schritte.', 'Ganzer Fuß wird aufgesetzt, Knie leicht gebeugt; Arme schwingen locker.', [], SIDE),
    ('m-jog', 'jog', 7, 5, 'Locker laufen, Oberkörper aufrecht und leicht nach vorn geneigt, Ellbogen etwa 90 Grad gebeugt.', 'Kurze Schritte, die Füße landen unter dem Körper; Arme schwingen gegengleich nah am Körper.', [], SIDE),
    ('m-jog-treadmill', 'jog', 7, 5, 'Auf dem Laufband, Oberkörper aufrecht, Ellbogen etwa 90 Grad gebeugt, ohne Haltegriffe.', 'Füße landen unter dem Körper mittig auf dem Band; Arme schwingen gegengleich.', TREAD, TREAD_CAM),
    ('m-run', 'run', 6, 6, 'Laufen, Oberkörper leicht nach vorn geneigt, Blick nach vorn, Ellbogen etwa 90 Grad gebeugt.', 'Füße landen unter dem Körper, kurze Flugphase; Arme schwingen kräftig gegengleich.', [], SIDE),
    ('m-run-treadmill', 'run', 6, 6, 'Auf dem Laufband laufen, Oberkörper leicht nach vorn geneigt, ohne Haltegriffe.', 'Füße landen unter dem Körper mittig auf dem Band; Arme schwingen gegengleich.', TREAD, TREAD_CAM),
    ('m-sprint', 'sprint', 5, 7, 'Sprinten, Oberkörper deutlich nach vorn geneigt, Ellbogen etwa 90 Grad gebeugt.', 'Knie werden hoch nach vorn gezogen, Landung auf dem Vorfuß unter dem Körper; Arme schwingen kraftvoll gegengleich.', [], SIDE),
    ('m-sprint-treadmill', 'sprint', 5, 7, 'Schneller Abschnitt auf dem Laufband, Oberkörper nach vorn geneigt, ohne Haltegriffe.', 'Knie hoch nach vorn, Landung auf dem Vorfuß mittig auf dem Band; kräftiger Armeinsatz.', TREAD, TREAD_CAM),
]:
    g = gait(kind)
    mv(mid, g, cycle(G4, frames, reps), (start, GAIT_TXT, ruhig, LAUF), cam=cam, ground='floor', props=props)

# Bergaufgehen auf dem Laufband: Band mit Steigung (8 Grad), Körper aufrecht zur Schwerkraft, leicht nach vorn geneigt
INC = 8


def on_slope(p, slope=INC, y0=0.0):
    """Hebt bzw. senkt die Haltung so, dass der tiefste Fußpunkt genau auf der schrägen Ebene z = (y0 − y)·tan(slope)
    liegt (vorn = −y ist höher)."""
    r = fk(p, ANK)
    k = math.tan(math.radians(slope))
    best = None
    for s in 'LR':
        ank = r['shin' + s][1]
        toe = r['foot' + s][1]
        for q, dz in ((ank, -0.065), (toe, -0.015)):
            gap = (q[2] + dz) - (y0 - q[1]) * k
            best = gap if best is None else min(best, gap)
    return dict(p, dz=p.get('dz', 0.0) - best)


def incline_walk():
    t = T(10, head=4)
    out = {}
    for k, (lead, a, b, arm) in {'C1': ('L', (34, 26, 22), (-10, -16, -10), 18), 'P1': ('L', (8, 0, 8), (32, -18, 6), 0),
                                 'C2': ('R', (34, 26, 22), (-10, -16, -10), -18), 'P2': ('R', (8, 0, 8), (32, -18, 6), 0)}.items():
        o = 'R' if lead == 'L' else 'L'
        p = P(t, L(lead, *a), L(o, *b), arms_run(-arm if lead == 'L' else arm, arm if lead == 'L' else -arm, 20))
        out[k] = on_slope(p)
    return out


TREAD_INC = [box([0, 0.05, 0.004 + 0.0], [0.3, 0.9, 0.006], MID, rot=-INC), box([0, 0.05, -0.02], [0.36, 0.95, 0.02], DARK, rot=-INC)] + [
    box([sx * 0.34, -0.9, 0.72], [0.025, 0.025, 0.6], DARK) for sx in (-1, 1)] + [box([0, -0.95, 1.3], [0.34, 0.08, 0.06], DARK)]
mv('m-walk-incline', incline_walk(), cycle(G4, 10, 3),
   ('Laufband mit Steigung, zügig gehen, ohne Haltegriffe und ohne Zurücklehnen.', GAIT_TXT,
    'Körper leicht nach vorn geneigt, der ganze Fuß setzt auf dem ansteigenden Band auf; Arme schwingen angewinkelt.',
    'Die Füße stehen auf dem schrägen Band; nichts sinkt ein.'), cam=TREAD_CAM, ground='none', props=TREAD_INC)

# Kniehebelauf auf der Stelle, Marschieren, Skippings
def knee_up(lead, h, bend=90, arm=45, dz=0.0, t=T(2, head=0)):
    o = 'R' if lead == 'L' else 'L'
    p = P(t, L(lead, h, h - 95, -10), L(o, 0, 0, -10 if dz else 0),
          arms_run(-arm if lead == 'L' else arm, arm if lead == 'L' else -arm, bend))
    return plant(p, o, lift=dz, foot_drop=0.03 if dz else 0.0)


mv('m-high-knees', {'L': knee_up('L', 90, dz=0.05), 'R': knee_up('R', 90, dz=0.05)},
   [['L', 'R', 7], ['R', 'L', 7]] * 9 + [['L', 'L', 4]],
   ('Aufrecht stehend, Ellbogen angewinkelt.', {'L': 'Linkes Knie bis auf Hüfthöhe gehoben, Landung auf dem rechten Fußballen, rechter Arm vorn.',
                                                'R': 'Rechtes Knie bis auf Hüfthöhe, linker Arm vorn.'},
    'Oberkörper bleibt aufrecht; zügiger Wechsel auf den Fußballen.'), cam=SIDE)
mv('m-march', {'L': knee_up('L', 75, bend=30, arm=30), 'R': knee_up('R', 75, bend=30, arm=30)},
   [['L', 'R', 14], ['R', 'L', 14]] * 5,
   ('Aufrecht stehend, Arme locker.', {'L': 'Linkes Knie etwa auf Hüfthöhe, rechter Arm schwingt vor.', 'R': 'Rechtes Knie gehoben, linker Arm vor.'},
    'Oberkörper aufrecht; Fuß setzt ruhig wieder auf.'), cam=SIDE)
SK = {'L': knee_up('L', 80, arm=50, dz=0.12), 'Lg': knee_up('L', 50, arm=35),
      'R': knee_up('R', 80, arm=50, dz=0.12), 'Rg': knee_up('R', 50, arm=35)}
mv('m-skip-high', SK, [['Lg', 'L', 7], ['L', 'Rg', 7], ['Rg', 'R', 7], ['R', 'Lg', 7]] * 5,
   ('Hopserlauf, Ellbogen angewinkelt.', {'Lg': 'Landung auf dem rechten Fuß, linkes Knie kommt hoch.',
                                         'L': 'Kleiner Hopser auf dem rechten Bein, linkes Knie auf Hüfthöhe, Fußspitze angezogen, rechter Arm vorn.',
                                         'Rg': 'Landung auf dem linken Fuß, rechtes Knie kommt hoch.', 'R': 'Hopser auf dem linken Bein, rechtes Knie auf Hüfthöhe, linker Arm vorn.'},
    'Bei jedem Hopser wechseln Bein und Arm.'), cam=SIDE)
FS = {'L': knee_up('L', 40, arm=30, dz=0.04), 'Lg': knee_up('L', 22, arm=20),
      'R': knee_up('R', 40, arm=30, dz=0.04), 'Rg': knee_up('R', 22, arm=20)}
mv('m-skip-fast', FS, [['Lg', 'L', 4], ['L', 'Rg', 4], ['Rg', 'R', 4], ['R', 'Lg', 4]] * 8,
   ('Locker stehend, ein Bein leicht vorn.', {'Lg': 'Schritt auf das rechte Bein.', 'L': 'Kurzer Hopser rechts, linkes Knie leicht vorn.',
                                              'Rg': 'Schritt auf das linke Bein.', 'R': 'Kurzer Hopser links, rechtes Knie leicht vorn.'},
    'Muster rechts-rechts-Schritt, links-links-Schritt; flach und schnell, kaum Flugzeit.'), cam=SIDE)


# ======================================================================================================================
# Ausdauergeräte (Pedale, Griffe und Sitz fest im Raum)
# ======================================================================================================================
def fixed(hip, lean, l, r, hl=None, hr=None, pole=(0.15, -1, 0.2), arm_pole=(0.4, 0.3, -0.6), foot=None, footr=None,
          near=None, head=None, back=None, arms=None):
    """Haltung mit Hüftgelenk hip (x, y, z), Sprunggelenken l/r und Griffen hl/hr (Weltpunkte); arms(p, an) statt Griffen."""
    p, an = B.body(hip, lean, head=head, back=back)
    p = B.feet(p, an, l, r=r, pole=pole, foot=foot or [0, -1, -0.15], footr=footr or foot or [0, -1, -0.15])
    if hl is not None:
        p = B.hands_w(p, an, hl, arm_pole, tr=hr, near=near)
    elif arms:
        p = arms(p, an)
    return dict(p, **B._shift(an))


def crank(c, r, th, side_=0.11, up=0.06):
    """Sprunggelenk auf dem Pedalkreis um c=(y, z): th = 0 vorn, 90 unten, 180 hinten, 270 oben."""
    a = math.radians(th)
    return (side_, c[0] - r * math.cos(a) + 0.03, c[1] - r * math.sin(a) + up)


def pedal_poses(hip, lean, c, r, hands, pole=(0.12, -1, 0.3), arm_pole=(0.5, 0.2, -0.6), arms=None, head=None, back=None, footdir=None):
    out, near = {}, None
    for k, th in (('Q0', 0), ('Q1', 90), ('Q2', 180), ('Q3', 270)):
        lt = crank(c, r, th)
        rt = list(crank(c, r, th + 180)); rt[0] = -rt[0]
        fd = footdir or [0, -1, -0.15 + 0.25 * math.sin(math.radians(th))]
        h = hands(k) if callable(hands) else hands
        p = fixed(hip, lean, lt, rt, *(h or (None, None)), pole=pole, arm_pole=arm_pole, foot=fd,
                  footr=[0, -1, -0.15 + 0.25 * math.sin(math.radians(th + 180))], near=near, arms=arms, head=head, back=back)
        out[k] = p
        near = p
    return out


PEDAL_TXT = {'Q0': 'Linkes Pedal vorn, rechtes hinten.', 'Q1': 'Linkes Pedal unten, Knie leicht gebeugt, rechtes oben.',
             'Q2': 'Linkes Pedal hinten, rechtes vorn.', 'Q3': 'Linkes Pedal oben, rechtes unten.'}
Q4 = ['Q0', 'Q1', 'Q2', 'Q3']
CRANK = [{'t': 'line', 'from': 'shinL', 'to': 'shinR', 'r': 0.012}]


def wheel(an, y, z=0.34, r=0.33):
    e = an
    return {'t': 'plate', 'r': r, 'w': 0.035, 'side': True, 'color': '#2A3142', 'at': 'root', 'off': [-e[0], y - e[1], z - e[2]]}


# Straßenrad: Sitz hinten oben, Lenker tief vorn
RB_HIP, RB_C = (0.0, 0.2, 0.98), (-0.08, 0.33)
_p, RB_AN = B.body(RB_HIP, 42)
ROAD = [wheel(RB_AN[1], 0.62), wheel(RB_AN[1], -0.52)] + CRANK + [
    {'t': 'line', 'from': [0, RB_HIP[1] + 0.03, RB_HIP[2] - 0.1], 'to': [0, RB_C[0], RB_C[1]], 'r': 0.018},
    {'t': 'line', 'from': [0, RB_HIP[1] + 0.01, RB_HIP[2] - 0.14], 'to': [0, -0.48, 0.86], 'r': 0.018},
    {'t': 'line', 'from': [0, -0.48, 0.92], 'to': [0, -0.52, 0.34], 'r': 0.016},
    {'t': 'line', 'from': [0, RB_C[0], RB_C[1]], 'to': [0, 0.62, 0.34], 'r': 0.014},
    {'t': 'line', 'from': [0.22, -0.5, 0.92], 'to': [-0.22, -0.5, 0.92], 'r': 0.014},
    box([0, RB_HIP[1] + 0.02, RB_HIP[2] - 0.09], [0.06, 0.12, 0.02], DARK)]
mv('m-bike-road', pedal_poses(RB_HIP, 42, RB_C, 0.16, ((0.2, -0.5, 0.94), (-0.2, -0.5, 0.94))), cycle(Q4, 6, 6),
   ('Auf dem Fahrrad sitzend, Hände am Lenker, Ellbogen leicht gebeugt, Oberkörper nach vorn geneigt, Rücken lang.', PEDAL_TXT,
    'Gleichmäßig rund treten, Knie zeigen nach vorn und bleiben unten leicht gebeugt; Oberkörper und Schultern ruhig.',
    'Gesäß sitzt auf dem Sattel, Füße auf den Pedalen; das Rad steht auf dem Boden.'), cam=SIDE_WIDE, anchor=ROOT0, ground='none',
   props=ROAD)

# Fahrradergometer: aufrechter, Lenker höher
EB_HIP, EB_C = (0.0, 0.18, 0.96), (-0.08, 0.33)
ERGO = CRANK + [box([0, -0.05, 0.03], [0.22, 0.55, 0.03], DARK), box([0, 0.12, 0.42], [0.06, 0.08, 0.4], DARK),
                box([0, EB_HIP[1] + 0.02, EB_HIP[2] - 0.09], [0.07, 0.12, 0.025], DARK), box([0, -0.46, 0.55], [0.05, 0.05, 0.5], DARK),
                {'t': 'line', 'from': [0.22, -0.46, 1.06], 'to': [-0.22, -0.46, 1.06], 'r': 0.016},
                {'t': 'plate', 'r': 0.2, 'w': 0.06, 'side': True, 'color': '#2A3142', 'at': 'root', 'off': [0, -0.3 - 0.0, -0.55]}]
mv('m-bike-stationary', pedal_poses(EB_HIP, 18, EB_C, 0.16, ((0.2, -0.46, 1.06), (-0.2, -0.46, 1.06))), cycle(Q4, 6, 6),
   ('Auf dem Fahrradergometer sitzend, Sattel auf Hüfthöhe eingestellt, Hände am Lenker.', PEDAL_TXT,
    'Oberkörper aufrecht und ruhig, Knie zeigen nach vorn; gleichmäßige Trittfrequenz.', 'Gesäß sitzt auf dem Sattel, Füße auf den Pedalen.'),
   cam=SIDE_WIDE, anchor=ROOT0, ground='none', props=ERGO)

# Liegeergometer: Sitz mit Lehne, Pedale vorn auf Hüfthöhe
RC_HIP, RC_C = (0.0, 0.25, 0.55), (-0.62, 0.42)
RECUMB = CRANK + [box([0, 0.0, 0.03], [0.24, 0.8, 0.03], DARK), box([0, 0.3, 0.27], [0.2, 0.2, 0.22], DARK),
                  box([0, 0.48, 0.72], [0.2, 0.05, 0.28], DARK, rot=-18), box([0, RC_C[0], 0.25], [0.05, 0.05, 0.22], DARK)]
mv('m-bike-recumbent', pedal_poses(RC_HIP, -18, RC_C, 0.16, ((0.27, 0.2, 0.5), (-0.27, 0.2, 0.5)), pole=(0.1, -0.2, 1),
                                   arm_pole=(0.4, 0.3, 0.2), head=-6), cycle(Q4, 6, 6),
   ('Im Liegeergometer sitzend, Rücken an der Lehne, Füße auf den Pedalen vor dem Körper, Hände an den Seitengriffen.', PEDAL_TXT,
    'Rücken bleibt an der Lehne, Knie zeigen nach oben; gleichmäßig treten.', 'Gesäß sitzt im Sitz, Füße auf den Pedalen.'),
   cam=SIDE_WIDE, anchor=ROOT0, ground='none', props=RECUMB)


# Air Bike: Arme drücken und ziehen gegengleich zu den Beinen
def ab_hands(k):
    f = {'Q0': (-0.58, -0.38), 'Q1': (-0.48, -0.48), 'Q2': (-0.38, -0.58), 'Q3': (-0.48, -0.48)}[k]
    return ((0.24, f[1], 1.04), (-0.24, f[0], 1.04))


AIRB = CRANK + [box([0, -0.05, 0.03], [0.24, 0.6, 0.03], DARK), box([0, 0.12, 0.42], [0.06, 0.08, 0.4], DARK),
                box([0, EB_HIP[1] + 0.02, EB_HIP[2] - 0.09], [0.07, 0.12, 0.025], DARK),
                {'t': 'plate', 'r': 0.33, 'w': 0.12, 'side': True, 'color': '#2A3142', 'at': 'root', 'off': [0, -0.75, -0.42]}] + [
    {'t': 'line', 'from': {'at': 'hand' + s, 'off': [0, 0, 0]}, 'to': [sx * 0.24, -0.5, 0.45], 'r': 0.016} for s, sx in (('L', 1), ('R', -1))]
mv('m-air-bike', pedal_poses(EB_HIP, 14, EB_C, 0.16, ab_hands), cycle(Q4, 6, 6),
   ('Auf dem Air Bike sitzend, Knie unten leicht gebeugt, Hände an den beweglichen Griffen.',
    {'Q0': 'Linkes Pedal vorn; rechter Griff vorn gedrückt, linker Griff zurückgezogen.', 'Q1': 'Linkes Pedal unten, Griffe gleich weit.',
     'Q2': 'Linkes Pedal hinten; linker Griff vorn gedrückt, rechter zurückgezogen.', 'Q3': 'Linkes Pedal oben, Griffe gleich weit.'},
    'Arm und gegenüberliegendes Bein drücken zugleich; Oberkörper aufrecht und ruhig.', 'Gesäß sitzt auf dem Sattel, Füße auf den Pedalen.'),
   cam=SIDE_WIDE, anchor=ROOT0, ground='none', props=AIRB)


# Crosstrainer: stehend, Füße auf Pedalen auf einer Ellipse, Hände an den Schwinggriffen
def ell(th, side_=0.12):
    a = math.radians(th)
    return (side_, -0.05 - 0.24 * math.cos(a), 0.28 + 0.08 * math.sin(a))


def elliptical():
    out, near = {}, None
    for k, th in (('Q0', 0), ('Q1', 90), ('Q2', 180), ('Q3', 270)):
        lt = ell(th); rt = list(ell(th + 180)); rt[0] = -rt[0]
        hip = (0.0, 0.02, 0.28 + 0.86 + 0.02 * math.sin(math.radians(th)))
        hl = (0.26, -0.4 + 0.12 * math.cos(math.radians(th)), 1.15)
        hr = (-0.26, -0.4 - 0.12 * math.cos(math.radians(th)), 1.15)
        p = fixed(hip, 6, lt, rt, hl, hr, near=near, foot=[0, -1, -0.12])
        out[k] = p
        near = p
    return out


ELL = [box([0, 0.0, 0.05], [0.24, 0.65, 0.05], DARK), box([0, -0.62, 0.7], [0.07, 0.07, 0.68], DARK)] + [
    {'t': 'line', 'from': {'at': 'shin' + s, 'off': [0, 0.03, -0.06]}, 'to': {'at': 'hand' + s, 'off': [0, 0, 0]}, 'r': 0.014} for s in 'LR'] + [
    box([sx * 0.12, 0, 0], [0.05, 0.16, 0.012], MID) for sx in ()]
mv('m-elliptical', elliptical(), cycle(Q4, 7, 5),
   ('Aufrecht auf den Pedalen des Crosstrainers, Hände an den beweglichen Griffen.',
    {'Q0': 'Linkes Pedal vorn, rechter Griff vorn.', 'Q1': 'Linkes Pedal unten auf der Ellipse.', 'Q2': 'Linkes Pedal hinten, linker Griff vorn.',
     'Q3': 'Linkes Pedal oben auf der Ellipse.'},
    'Oberkörper aufrecht, Füße bleiben flach auf den Pedalen; Arme schieben und ziehen gegengleich.', 'Füße stehen auf den Pedalen.'),
   cam=SIDE_WIDE, anchor=ROOT0, ground='none', props=ELL)


# Rudergerät: Auslage (C), Beine gestreckt (D), Endzug (F), Arme vor (R)
def row_pose(hip_y, lean, handle, near=None):
    hip = (0.0, hip_y, 0.47)
    return fixed(hip, lean, (0.11, -0.7, 0.3), None, (0.2, handle[0], handle[1]), (-0.2, handle[0], handle[1]),
                 pole=(0.25, -0.3, 1), arm_pole=(0.6, 0.6, -0.3), foot=[0, -0.55, 0.85], near=near, head=lean - 10)


_c = row_pose(-0.22, 28, (-0.66, 0.62))
ROW = {'C': _c, 'D': row_pose(0.24, 2, (-0.32, 0.66), near=_c), 'F': row_pose(0.3, -22, (0.06, 0.82), near=_c),
       'R': row_pose(0.3, -18, (-0.36, 0.68), near=_c)}
ROWER = [box([0, 0.0, 0.17], [0.05, 0.95, 0.03], DARK), box([0, 0.85, 0.07], [0.15, 0.05, 0.07], DARK),
         box([0, -0.95, 0.3], [0.13, 0.12, 0.3], DARK), box([0, -0.68, 0.25], [0.15, 0.04, 0.12], MID, rot=-35),
         box([0, -0.15, 0.03], [0.22, 0.05, 0.03], DARK),
         {'t': 'pullbar', 'len': 0.5}, {'t': 'line', 'from': [0, -0.9, 0.55], 'to': 'hands', 'r': 0.006}]
mv('m-rower', ROW, [['C', 'D', 10], ['D', 'F', 8], ['F', 'F', 2], ['F', 'R', 8], ['R', 'C', 14]] * 3,
   ('Auf dem Rollsitz des Rudergeräts, Füße in den Fußstützen, Griff mit gestreckten Armen.',
    {'C': 'Auslage: Knie gebeugt, Schienbeine senkrecht, Oberkörper leicht nach vorn, Arme gestreckt.',
     'D': 'Mit den Beinen abgedrückt, Oberkörper aufrecht, Arme noch gestreckt.',
     'F': 'Endzug: Oberkörper leicht zurückgelehnt, Griff an der unteren Brust, Ellbogen hinter dem Körper.',
     'R': 'Arme wieder gestreckt nach vorn, Oberkörper kippt vor, dann gleiten die Knie zurück in die Auslage.'},
    'Reihenfolge im Zug Beine, Oberkörper, Arme, zurück umgekehrt; Rücken lang.', 'Gesäß sitzt auf dem Rollsitz, Füße in den Fußstützen.'),
   cam=SIDE_WIDE, anchor=ROOT0, ground='none', props=ROWER)


# Ski-Ergometer: Griffe von oben kraftvoll nach unten ziehen, Hüfte und Knie beugen
def ski(k, near=None):
    if k == 'U':
        return fixed((0.0, 0.0, 0.9), -2, (0.13, 0.0, 0.075), None, (0.22, -0.34, 1.86), (-0.22, -0.34, 1.86),
                     arm_pole=(0.5, 0.2, -0.3), pole=B.knees(8), near=near)
    return fixed((0.0, 0.2, 0.74), 48, (0.13, 0.0, 0.075), None, (0.22, -0.02, 0.62), (-0.22, -0.02, 0.62),
                 arm_pole=(0.5, 0.6, 0.2), pole=B.knees(8), near=near, head=26)


_u = ski('U')
SKI = [box([0, -0.62, 1.1], [0.16, 0.08, 1.1], DARK), box([0, -0.25, 0.01], [0.3, 0.35, 0.01], MID)] + [
    {'t': 'line', 'from': [sx * 0.12, -0.56, 2.05], 'to': 'hand' + s, 'r': 0.006} for s, sx in (('L', 1), ('R', -1))] + [
    {'t': 'handle', 'hand': 'L'}, {'t': 'handle', 'hand': 'R'}]
mv('m-skierg', {'U': _u, 'D': ski('D', near=_u)}, [['U', 'D', 12], ['D', 'D', 3], ['D', 'U', 16], ['U', 'U', 3]] * 3,
   ('Vor dem Ski-Ergometer stehend, ein Griff in jeder Hand über Kopfhöhe.',
    {'U': 'Aufrecht, Arme fast gestreckt nach vorn oben.', 'D': 'Griffe mit fast gestreckten Armen nach unten gezogen, Hüfte gebeugt, Knie leicht gebeugt, Rumpf eingerollt; Hände neben den Oberschenkeln.'},
    'Beide Arme ziehen gleichzeitig; die Kraft kommt aus Rumpf und Hüfte.'), cam=SIDE_WIDE, anchor=ROOT0, props=SKI)


# Treppensteiger (Pedale) und Stepmill (laufende Stufen)
def stepper(k, near=None):
    hi, lo = (0.11, -0.12, 0.36), (-0.11, 0.0, 0.14)
    l, r = (hi, lo) if k == 'L' else ((0.11, 0.0, 0.14), (-0.11, -0.12, 0.36))
    zh = min(l[2], r[2]) + 0.82
    return fixed((0.0, 0.03, zh), 10, l, r, (0.3, -0.2, 1.02), (-0.3, -0.2, 1.02), near=near, foot=[0, -1, -0.1], arm_pole=(0.6, 0.3, -0.6))


_s = stepper('L')
RAILS = [box([sx * 0.32, -0.25, 0.5], [0.025, 0.025, 0.5], DARK) for sx in (-1, 1)] + [
    {'t': 'line', 'from': [sx * 0.32, -0.45, 1.0], 'to': [sx * 0.32, 0.15, 1.0], 'r': 0.016} for sx in (-1, 1)] + [
    box([0, -0.55, 0.5], [0.3, 0.04, 0.5], DARK)]
LAT = {'cam': [-4.0, -0.7, 1.3], 'target': [0, -0.1, 0.8], 'lens': 46}
STAIRM = RAILS + [box([sx * 0.11, -0.06, z], [0.07, 0.15, 0.02], MID) for sx, z in ()] + [
    {'t': 'line', 'from': {'at': 'shin' + s, 'off': [0, 0.0, -0.07]}, 'to': {'at': 'shin' + s, 'off': [0, -0.15, -0.07]}, 'r': 0.03} for s in 'LR']
mv('m-stairmaster', {'L': _s, 'R': stepper('R', near=_s)}, [['L', 'R', 14], ['R', 'L', 14]] * 5,
   ('Auf den Pedalen des Treppensteigers, Hände leicht an den Haltegriffen.',
    {'L': 'Linkes Pedal oben, rechtes Bein drückt sein Pedal nach unten.', 'R': 'Rechtes Pedal oben, linkes Bein drückt nach unten.'},
    'Gleichmäßiger Rhythmus, Pedale nicht ganz bis zum Boden; Oberkörper aufrecht.', 'Füße stehen auf den Pedalen.'),
   cam=LAT, anchor=ROOT0, props=STAIRM)
STEPS = RAILS + [box([0, y, z / 2], [0.3, 0.14, z / 2], MID if i % 2 else '#323A4E') for i, (y, z) in enumerate(((0.16, 0.12), (-0.12, 0.34), (-0.4, 0.56)))]
mv('m-stepmill', {'L': _s, 'R': stepper('R', near=_s)}, [['L', 'R', 14], ['R', 'L', 14]] * 5,
   ('Auf der Stepmill, Hände leicht an den Haltegriffen.',
    {'L': 'Linker Fuß auf der höheren Stufe, rechter Fuß unten.', 'R': 'Rechter Fuß steigt auf die höhere Stufe, links unten.'},
    'Die Stufen laufen nach unten, der Körper bleibt auf gleicher Höhe; Oberkörper aufrecht.', 'Füße stehen auf den Stufen.'),
   cam=LAT, anchor=ROOT0, props=STEPS)


# Treppensteigen: von Stufe zu Stufe
def stair(k, near=None):
    if k == 'A':   # linker Fuß auf Stufe 1, rechter auf dem Boden
        return fixed((0.0, 0.0, 0.86), 8, (0.11, -0.16, 0.245), (-0.11, 0.14, 0.075), arms=lambda p, an: B.arm_dirs(p, an, (-0.3, -1, 0.1), (0.2, -1, 0.1), (0.2, -1, 0)),
                     foot=[0, -1, -0.15], pole=(0.1, -1, 0.2))
    return fixed((0.0, -0.24, 1.03), 10, (0.11, -0.16, 0.245), (-0.11, -0.44, 0.415), arms=lambda p, an: B.arm_dirs(p, an, (0.3, -1, 0.1), (0.6, -1, 0.1), (0.6, -1, 0)),
                 foot=[0, -1, -0.15], pole=(0.1, -1, 0.2), near=near)


_a = stair('A')
STAIRS = [box([0, y, z / 2], [0.45, 0.14, z / 2], MID if i % 2 else '#323A4E') for i, (y, z) in enumerate(((-0.16, 0.17), (-0.44, 0.34), (-0.72, 0.51)))]
mv('m-stairs', {'A': _a, 'B': stair('B', near=_a)}, [['A', 'B', 16], ['B', 'B', 4]] * 6,
   ('Vor einer Treppe, linker Fuß auf der ersten Stufe.',
    {'A': 'Linker Fuß ganz auf der Stufe, rechter Fuß unten, Oberkörper leicht nach vorn geneigt.',
     'B': 'Über das linke Bein hochgedrückt, rechter Fuß auf der nächsten Stufe; die Arme schwingen mit.'},
    'Den ganzen Fuß aufsetzen, über das vordere Bein hochdrücken.', 'Füße stehen auf den Stufen.'), cam=SIDE_WIDE, anchor=ROOT0, props=STAIRS)


# Kraulschwimmen: Bauchlage im Wasser (Wasseroberfläche als Fläche), Arme im Wechsel, Beinschlag
def swim(k):
    roll = {'S1': 0, 'S2': -22, 'S3': 0, 'S4': 22}[k]
    head = {'S1': 0, 'S2': -55, 'S3': 0, 'S4': 0}[k]
    t = merge(T(0, twist=roll), {'neck': [0, 0, head], 'head': [0, 0, head]})
    fwd, pull, back, rec = A('L', [178, -4]), A('L', [100, -6], [60, -6]), A('L', [-5, -6]), A('L', [-40, -40, 60], [40, -50, 60])
    R = lambda a: {k_.replace('L', 'R'): v for k_, v in a.items()}
    arms = {'S1': merge(fwd, R(back)), 'S2': merge(pull, R(rec)), 'S3': merge(back, R(fwd)), 'S4': merge(rec, R(pull))}[k]
    kick = 10 if k in ('S1', 'S3') else -10
    legs = merge(L('L', kick, kick - 6, -60), L('R', -kick, -kick - 6, -60))
    return tilt(merge(t, arms, legs), gx=88)


WATER = [box([0, -0.2, 0.31], [1.4, 1.8, 0.012], '#163452')]
mv('m-swim-crawl', {k: swim(k) for k in ('S1', 'S2', 'S3', 'S4')}, cycle(['S1', 'S2', 'S3', 'S4'], 9, 4),
   ('Im Wasser in Bauchlage gestreckt, Gesicht im Wasser.',
    {'S1': 'Linker Arm gestreckt vorn, rechter Arm am Ende des Zugs an der Hüfte.',
     'S2': 'Linker Arm zieht unter dem Körper nach hinten, rechter Arm kehrt mit hohem Ellbogen über dem Wasser nach vorn zurück; Kopf dreht zum Atmen zur Seite.',
     'S3': 'Rechter Arm gestreckt vorn, linker Arm an der Hüfte.', 'S4': 'Rechter Arm zieht, linker Arm kehrt über dem Wasser zurück.'},
    'Beine gestreckt mit schnellem, kleinem Beinschlag; der Körper rollt leicht mit dem Zug.', 'Der Körper liegt im Wasser; kein Bodenkontakt.'),
   cam={'cam': [-2.2, -1.9, 1.5], 'target': [0, -0.25, 0.3], 'lens': 40}, anchor=['root', [0, 0.1, 0.3]], ground='none', props=WATER)


# Seilspringen: Seil als zwei Abschnitte von den Händen zu einem Punkt, der um den Körper läuft
ROPE = [{'t': 'line', 'from': 'handL', 'to': 'p:rope', 'r': 0.006}, {'t': 'line', 'from': 'p:rope', 'to': 'handR', 'r': 0.006},
        {'t': 'handle', 'hand': 'L', 'axis': 'y'}, {'t': 'handle', 'hand': 'R', 'axis': 'y'}]
ROPE_AT = {'top': (0, 0.05, 2.0), 'front': (0, -0.5, 1.0), 'under': (0, 0.0, 0.01), 'back': (0, 0.5, 1.0)}


def rope_pose(where, dz=0.0, knee=6):
    t = T(2, head=0)
    p = P(t, L('LR', knee, -knee, -25 if dz else 0), A('LR', [12, -24], [62, -30], [62, -30]))
    p = plant(p, 'LR', lift=dz, foot_drop=0.03 if dz else 0.0)
    x, y, z = ROPE_AT[where]
    if where == 'under':
        z = 0.01
    return dict(p, ropex=x, ropey=y, ropez=z)


RJ = {'T': rope_pose('top', knee=10), 'F': rope_pose('front', knee=14), 'U': rope_pose('under', dz=0.07), 'B': rope_pose('back', dz=0.02, knee=4)}
mv('m-jump-rope', RJ, cycle(['T', 'F', 'U', 'B'], 5, 7),
   ('Aufrecht, Seilgriffe in den Händen, Ellbogen nah am Körper, Unterarme leicht nach vorn.',
    {'T': 'Seil über dem Kopf, Füße am Boden.', 'F': 'Seil kommt vorn herunter, kurzer Absprung beginnt.',
     'U': 'Beide Füße wenige Zentimeter in der Luft, das Seil läuft unter den Füßen durch.', 'B': 'Landung auf den Fußballen, Seil hinter dem Körper.'},
    'Das Seil dreht aus den Handgelenken; Oberkörper aufrecht, kleine Sprünge.'), cam=SIDE, props=ROPE)
DU = {'T': rope_pose('top', dz=0.16), 'F': rope_pose('front', dz=0.2), 'U': rope_pose('under', dz=0.2), 'B': rope_pose('back', dz=0.16),
      'G': dict(rope_pose('top', knee=12)), 'H': rope_pose('front', dz=0.08)}
DU['G'] = dict(DU['G'], ropey=0.4, ropez=0.6)
mv('m-double-under', DU, [['G', 'H', 4], ['H', 'U', 3], ['U', 'B', 3], ['B', 'T', 3], ['T', 'F', 3], ['F', 'U', 3], ['U', 'G', 5]] * 5,
   ('Aufrecht, Seilgriffe in den Händen, Ellbogen nah am Körper.',
    {'G': 'Am Boden, Seil hinter dem Körper.', 'H': 'Absprung, etwas höher als beim Grundsprung, Beine fast gestreckt.',
     'U': 'In der Luft: das Seil läuft unter den Füßen durch.', 'B': 'Noch in der Luft, Seil hinten.', 'T': 'Noch in der Luft, Seil über dem Kopf.',
     'F': 'Seil kommt vorn herunter und läuft ein zweites Mal unter den Füßen durch.'},
    'Seil dreht schnell aus den Handgelenken: zwei Durchschläge je Sprung; Landung auf den Fußballen.'), cam=SIDE, props=ROPE)


# Hampelmann, Sternsprung, Raketensprung
def jj(open_, dz=0.0, squat=0):
    if open_:
        p = P(T(0), L('L', [squat, -16], [-squat, -16], -20 if dz else 0), L('R', [squat, -16], [-squat, -16], -20 if dz else 0), A('LR', [0, -170], [0, -175]))
    else:
        p = P(T(squat * 0.4), L('LR', [squat, -2], [-squat, -2], 0), A('LR', [6, -6]))
    return plant(p, 'LR', lift=dz, foot_drop=0.03 if dz else 0.0)


mv('m-jumping-jack', {'A': jj(False), 'U': jj(True, dz=0.06), 'B': jj(True)}, [['A', 'U', 6], ['U', 'B', 5], ['B', 'U', 5], ['U', 'A', 6]] * 6,
   ('Aufrecht, Füße geschlossen, Arme hängen.',
    {'A': 'Füße geschlossen, Arme an den Seiten.', 'U': 'Kleiner Sprung, Beine und Arme öffnen sich.',
     'B': 'Grätsche, Arme seitlich über den Kopf geführt; locker auf den Fußballen gelandet.'},
    'Sprünge klein und rhythmisch, Landung auf den Fußballen.'), cam=FACE)


def star(k):
    if k == 'A':
        return jj(False)
    if k == 'Q':   # halbe Kniebeuge, Arme nah am Körper
        return plant(P(T(30), L('LR', [60, -4], [-30, -4], 0), A('LR', [-25, -6], [10, -6])), 'LR')
    return plant(P(T(-2), L('L', [0, -24], [0, -24], -40), L('R', [0, -24], [0, -24], -40), A('LR', [0, -135], [0, -140])), 'LR', lift=0.32, foot_drop=0.04)


mv('m-star-jump', {k: star(k) for k in 'AQS'}, [['A', 'Q', 10], ['Q', 'S', 8], ['S', 'S', 2], ['S', 'Q', 9], ['Q', 'A', 10], ['A', 'A', 6]] * 3,
   ('Lockerer Stand, Füße schulterbreit, Arme nah am Körper.',
    {'A': 'Aufrecht.', 'Q': 'Halbe Kniebeuge, Arme nah am Körper.',
     'S': 'Explosiv hochgesprungen, Körper ganz gestreckt, Arme und Beine weit vom Körper gespreizt (Stern).'},
    'Bei der Landung Arme und Beine wieder heranziehen und über die Beine abfedern.'), cam=FACE)


def rocket(k):
    if k == 'A':
        return jj(False)
    if k == 'Q':
        return plant(P(T(30), L('LR', [60, -4], [-30, -4], 0), A('LR', [-30, -6], [0, -6])), 'LR')
    return plant(P(T(-3), L('LR', [0, -4], [0, -4], -45), A('LR', [178, -6])), 'LR', lift=0.32, foot_drop=0.04)


mv('m-rocket-jump', {k: rocket(k) for k in 'AQS'}, [['A', 'Q', 10], ['Q', 'S', 8], ['S', 'S', 2], ['S', 'Q', 9], ['Q', 'A', 10], ['A', 'A', 6]] * 3,
   ('Lockerer Stand, Füße schulterbreit, Arme nah am Körper.',
    {'A': 'Aufrecht.', 'Q': 'Halbe Kniebeuge, Arme hinter dem Körper.', 'S': 'Explosiv hochgesprungen, ganzer Körper gestreckt, Arme so weit wie möglich über dem Kopf.'},
    'Landung über die Beine abfedern.'), cam=SIDE)


# ======================================================================================================================
# Burpees, Mountain Climber (Hände fest am Boden)
# ======================================================================================================================
FL = [0, -1, 0]
HAND_Y = -0.42


def support(hip, lean, l, r=None, hy=HAND_Y, hx=0.17, hz=0.072, pole=(0, -1, -0.4), foot=None, footr=None, near=None, head=None,
            arm_pole=(0.2, 0.3, 1)):
    """Stütz: Hände flach bei (±hx, hy, hz), Sprunggelenke l/r."""
    p, an = B.body(hip, lean, head=lean - 18 if head is None else head)
    p = B.feet(p, an, l, r=r, pole=pole, foot=foot or B.TOE_PLANK, footr=footr)
    p = B.hands_w(p, an, [hx, hy, hz], arm_pole, hand=FL, near=near)
    return dict(p, **B._shift(an))


def stand_hang(near=None, lean=3):
    return B.pose2((0.02, 0.86), lean, (0.14, 0.0, 0.05), None, pole=B.knees(10), foot=B.stance(0.14, 10)[1], load='hang', near=near)


def crouch(near=None, hy=HAND_Y):
    return support((0.0, 0.12, 0.4), 62, (0.14, 0.0, 0.052), pole=B.knees(14), foot=B.stance(0.14, 14)[1], hy=hy, near=near, head=30)


def plank_top(near=None, hy=HAND_Y):
    return support((0.0, hy + 0.46, 0.46), 68, (0.12, hy + 1.25, 0.125), near=near)


def plank_low(near=None, hy=HAND_Y):
    return support((0.0, hy + 0.42, 0.2), 86, (0.12, hy + 1.25, 0.125), near=near, arm_pole=(1, 0.6, 0.7))


def jump_up(dz=0.28, arms='over'):
    p = P(T(-2), L('LR', [0, -4], [0, -4], -45), A('LR', [176, -8]) if arms == 'over' else A('LR', [5, -8]))
    return plant(p, 'LR', lift=dz, foot_drop=0.04)


_s = stand_hang()
_q = crouch(near=_s)
_t = plank_top(near=_q)
BURPEE = {'S': _s, 'Q': _q, 'P': _t, 'D': plank_low(near=_t)}
BURPEE['J'] = dict(B.pose2((0.02, 0.87 + 0.26), -2, (0.14, 0.0, 0.33), None, pole=B.knees(4), foot=[0, -0.6, -0.8],
                           load=lambda p, an, near: B.arm_dirs(p, an, (0.1, 1, 0.1), (0.1, 1, 0.1), (0, 1, 0))))
SEQ_B = [['S', 'Q', 10], ['Q', 'P', 7], ['P', 'D', 8], ['D', 'P', 7], ['P', 'Q', 7], ['Q', 'J', 8], ['J', 'J', 2], ['J', 'S', 8], ['S', 'S', 3]] * 2
mv('m-burpee', BURPEE, SEQ_B,
   ('Aufrecht stehend, Füße hüftbreit.',
    {'S': 'Aufrecht stehend.', 'Q': 'Hocke, Hände flach vor den Füßen am Boden.', 'P': 'Füße nach hinten gesprungen: hoher Stütz, Körper gerade.',
     'D': 'Liegestütz: Brust knapp über dem Boden.', 'J': 'Aus der Hocke explosiv hochgesprungen, Arme über dem Kopf gestreckt.'},
    'Hände bleiben am Boden, während die Füße zurück- und wieder nach vorn springen; Körper im Stütz gerade.',
    'Hände und Füße auf dem Boden, im Sprung frei; nichts sinkt ein.'), cam=B.HIGH, anchor=ROOT0, ground='clamp')
mv('m-burpee-4', {k: BURPEE[k] for k in 'SQP'}, [['S', 'Q', 10], ['Q', 'P', 7], ['P', 'P', 3], ['P', 'Q', 7], ['Q', 'S', 10], ['S', 'S', 3]] * 3,
   ('Aufrecht stehend, Füße hüftbreit.',
    {'S': '1 und 4: aufrecht stehend.', 'Q': '1 und 3: Hocke, Hände flach vor den Füßen am Boden.', 'P': '2: Füße nach hinten in den hohen Stütz gesprungen.'},
    'Ohne Liegestütz und ohne Sprung am Ende; Hände bleiben am Boden, solange die Füße springen.', 'Hände und Füße auf dem Boden; nichts sinkt ein.'),
   cam=B.HIGH, anchor=ROOT0, ground='clamp')


def climber(k, near=None):
    hy = HAND_Y
    ext = (0.12, hy + 1.25, 0.125)
    tuck = (0.12, hy + 0.55, 0.15)
    if k == 'L':
        l, r = tuck, (-ext[0], ext[1], ext[2])
    else:
        l, r = ext, (-tuck[0], tuck[1], tuck[2])
    return support((0.0, hy + 0.47, 0.47), 70, l, r, near=near, pole=(0, -1, -0.6))


_l = climber('L')
mv('m-mountain-climber', {'L': _l, 'R': climber('R', near=_l)}, [['L', 'R', 7], ['R', 'L', 7]] * 8 + [['L', 'L', 4]],
   ('Hoher Stütz, Hände unter den Schultern, Gewicht auf Händen und Zehen.',
    {'L': 'Linkes Knie unter die Hüfte gezogen, rechtes Bein gestreckt auf den Zehen.', 'R': 'Beine explosiv gewechselt: rechtes Knie vorn, linkes Bein gestreckt.'},
    'Hände und Schultern bleiben ruhig, Hüfte bleibt tief; die Beine wechseln schnell.', 'Hände und Zehen auf dem Boden; nichts sinkt ein.'),
   cam=B.HIGH, anchor=ROOT0)


# ======================================================================================================================
# Boxsack, Battle Ropes, Inlineskaten, Slams
# ======================================================================================================================
def boxer(k):
    """Boxstellung (linker Fuß vorn, Körper leicht nach rechts gedreht); k: G Deckung, J Jab links, C Cross rechts."""
    tw = {'G': -22, 'J': -28, 'C': 18}[k]
    t = T(6, twist=tw, head=[0, 0, -tw * 0.6])
    legs = merge(L('L', [16, -6, 10], [4, -6, 10], 0), L('R', [-18, -8, -20], [-26, -8, -20], -20 if k == 'C' else 0))
    guard = lambda s: A(s, [28, -14], [150, -10], [160, -10])
    jab = lambda s: A(s, [88, 4, 0], [90, 4, 0], [90, 4, 0])
    arms = merge(guard('L'), guard('R')) if k == 'G' else merge(jab('L'), guard('R')) if k == 'J' else merge(guard('L'), jab('R'))
    return plant(P(t, legs, arms), 'LR')


BAG = [{'t': 'line', 'from': [0, -0.78, 1.55], 'to': [0, -0.78, 0.65], 'r': 0.19}, {'t': 'line', 'from': [0, -0.78, 1.55], 'to': [0, -0.78, 2.6], 'r': 0.008}]
mv('m-bag-punch', {k: boxer(k) for k in 'GJC'}, [['G', 'J', 5], ['J', 'G', 6], ['G', 'C', 6], ['C', 'G', 7], ['G', 'G', 4]] * 4,
   ('Boxstellung vor dem Sandsack: Füße schulterbreit versetzt, linker Fuß vorn, Fäuste vor dem Kinn.',
    {'G': 'Deckung: Fäuste am Kinn, Ellbogen am Körper.', 'J': 'Jab: linke Faust gerade nach vorn in den Sack.',
     'C': 'Cross: rechte Faust gerade nach vorn, Hüfte und hinterer Fuß drehen mit ein.'},
    'Nach jedem Schlag die Faust schnell zurück zum Kinn; Knie leicht gebeugt.'), cam={'cam': [2.6, -2.2, 1.35], 'target': [0, -0.3, 1.0], 'lens': 44},
   props=BAG)


def bag_thrust(k, near=None):
    tw = -30 if k == 'A' else 28
    p, an = B.body((0.0, 0.02, 0.84), 8)
    p = merge(p, {n: [v if not isinstance(v, list) else v[0], 0, tw if n not in ('root',) else 0] for n, v in p.items()})
    p = B.feet(p, an, (0.2, -0.22, 0.072), r=(-0.2, 0.2, 0.072), pole=B.knees(10), foot=[0.1, -1, -0.15])
    tgt = (-0.05, -0.38, 1.2) if k == 'A' else (-0.02, -0.68, 1.22)
    p = merge(p, reach(p, an, 'R', list(tgt), [-0.6, 0.6, -0.4], hand=[0, -0.3, 1], near=near))
    p = B.arm_dirs(p, an, (0.1, -1, 0.2), (0.4, 1, 0.1), (0.5, 1, 0), sides='L')
    return dict(p, **B._shift(an))


_a = bag_thrust('A')
BAG_H = [{'t': 'line', 'from': {'at': 'handR', 'off': [0.0, -0.2, 0.42]}, 'to': {'at': 'handR', 'off': [0.0, -0.2, -0.5]}, 'r': 0.19},
         {'t': 'line', 'from': {'at': 'handR', 'off': [0.0, -0.2, 0.42]}, 'to': [0, -0.6, 2.6], 'r': 0.008}]
mv('m-bag-thrust', {'A': _a, 'B': bag_thrust('B', near=_a)}, [['A', 'B', 8], ['B', 'B', 4], ['B', 'A', 12], ['A', 'A', 4]] * 4,
   ('Aufrecht neben dem Sandsack, Füße weit versetzt, rechte Hand auf Brusthöhe am Sack.',
    {'A': 'Oberkörper nach rechts gedreht, Arm gebeugt, der Sack schwingt heran.', 'B': 'Mit einer schnellen Drehung in der Taille den Sack kraftvoll nach vorn weggestoßen, Arm gestreckt.'},
    'Die Kraft kommt aus der Rumpfdrehung; den zurückschwingenden Sack mit gebeugtem Arm abfangen.'), cam=FRONT_WIDE, anchor=ROOT0, props=BAG_H)


def ropes(k, near=None):
    p, an = B.body((0.0, 0.14, 0.7), 28)
    p = B.feet(p, an, (0.2, 0.0, 0.05), pole=B.knees(15), foot=B.stance(0.2, 15)[1])
    hi, lo = (0.22, -0.42, 1.25), (0.2, -0.38, 0.72)
    l, r = (hi, (-lo[0], lo[1], lo[2])) if k == 'L' else (lo, (-hi[0], hi[1], hi[2]))
    p = B.hands_w(p, an, l, (0.6, 0.2, -0.5), tr=r, poler=(-0.6, 0.2, -0.5), hand=[0, -1, 0.2], near=near)
    return dict(p, **B._shift(an))


_l = ropes('L')
ROPES = [{'t': 'line', 'from': 'hand' + s, 'to': [sx * 0.15, -4.0, 0.05], 'r': 0.022} for s, sx in (('L', 1), ('R', -1))] + [
    {'t': 'handle', 'hand': 'L', 'axis': 'y'}, {'t': 'handle', 'hand': 'R', 'axis': 'y'}]
mv('m-battle-ropes', {'L': _l, 'R': ropes('R', near=_l)}, [['L', 'R', 6], ['R', 'L', 6]] * 10,
   ('Vor dem verankerten Seil, in jeder Hand ein Seilende, halbe Kniebeuge, Arme gestreckt neben dem Körper.',
    {'L': 'Linker Arm schnell auf Schulterhöhe gerissen, rechter Arm unten.', 'R': 'Rechter Arm oben, linker Arm fällt nach unten.'},
    'Arme wechseln schnell und peitschen die Seile auf und ab; Knie gebeugt, Rücken gerade.'), cam=FRONT_WIDE, anchor=ROOT0, props=ROPES)


def skate(k):
    push = 'L' if k == 'L' else 'R'
    o = 'R' if push == 'L' else 'L'
    t = T(38, side_=8 if push == 'L' else -8, head=20)
    legs = merge(L(o, [70, 0], [10, 0], 0), L(push, [5, -50], [0, -50], -10))
    arms = merge(A(o, [-50, -10], [-30, -10]), A(push, [60, -10], [100, -10])) if True else {}
    return plant(P(t, legs, arms), 'LR')


mv('m-skating', {'L': skate('L'), 'R': skate('R')}, [['L', 'R', 14], ['R', 'L', 14]] * 5,
   ('Auf Inlineskates, Knie gebeugt, Oberkörper nach vorn geneigt.',
    {'L': 'Gewicht auf dem rechten Bein, das linke Bein drückt gestreckt zur Seite nach außen ab.', 'R': 'Gewicht auf dem linken Bein, rechtes Bein drückt zur Seite ab.'},
    'Arme schwingen gegengleich mit; das Standknie bleibt gebeugt.', 'Ein Skate steht immer am Boden; nichts sinkt ein.'), cam=FACE)


def slam(k, near=None):
    if k == 'A':   # Ball über dem Kopf, auf den Zehen
        p = fixed((0.0, 0.0, 0.96), -4, (0.13, 0.03, 0.135), None, foot=[0, -0.75, -0.65], pole=B.knees(8),
                  arms=lambda p, an: B.arms_c(p, an, (0.06, 0.66, 0.11), (-0.2, 0.3, 1)), near=near)
    elif k == 'B':   # geschlagen: Rumpf gebeugt, Arme unten vorn
        p = fixed((0.0, 0.2, 0.66), 56, (0.13, 0.0, 0.062), None, pole=B.knees(12), foot=B.stance(0.13, 12)[1],
                  hl=(0.12, -0.5, 0.42), hr=(-0.12, -0.5, 0.42), arm_pole=(0.4, 0.6, 0.2), near=near)
    else:            # aufgenommen: Hocke, Hände am Ball
        p = fixed((0.0, 0.2, 0.5), 52, (0.13, 0.0, 0.062), None, pole=B.knees(12), foot=B.stance(0.13, 12)[1],
                  hl=(0.13, -0.42, 0.13), hr=(-0.13, -0.42, 0.13), arm_pole=(0.4, 0.3, 0.3), near=near)
    return p


SL = {'A': slam('A')}
SL['B'] = slam('B', near=SL['A']); SL['C'] = slam('C', near=SL['B'])
for k in 'AC':
    g = hands_at(SL[k], ROOT0)
    SL[k].update(ballx=g[0], bally=g[1], ballz=g[2])
SL['B'].update(ballx=0.0, bally=-0.42, ballz=0.12)
MB = {'medicine_ball': [{'t': 'ball', 'r': 0.12, 'pt': 'ball'}]}
mv('m-ball-slam', SL, [['C', 'A', 12], ['A', 'A', 3], ['A', 'B', 6], ['B', 'B', 3], ['B', 'C', 8], ['C', 'C', 4]] * 3,
   ('Schulterbreit stehend, Ball mit beiden Händen vor dem Körper.',
    {'A': 'Ball mit gestreckten Armen über dem Kopf, Körper ganz gestreckt, auf den Zehen.',
     'B': 'Rumpf kraftvoll gebeugt, Ball mit beiden Händen vor den Füßen auf den Boden geschlagen.', 'C': 'In der Hocke den Ball wieder aufgenommen.'},
    'Rücken bleibt beim Schlagen und Aufnehmen gerade; die Arme bleiben fast gestreckt.'), cam=FRONT, anchor=ROOT0, hold='both',
   extra={'equip': MB})


# ======================================================================================================================
# Sprünge
# ======================================================================================================================
def jp(kind, dy=0.0, dz=0.0, dx=0.0, arms=None, twist=0):
    """Sprunghaltungen (Sprunggelenke auf Höhe dz über dem Boden, Verschiebung dx/dy):
    stand, dip (Ausholen, Arme hinten), air (gestreckt, Arme vorn oben), land (Knie gebeugt, Arme vorn),
    tuck (Knie zur Brust), kick (Fersen zum Gesäß)."""
    if kind == 'stand':
        p = P(T(2), L('LR', [0, -3], [0, -3], 0), A('LR', [6, -6]))
    elif kind == 'dip':
        p = P(T(32, head=14), L('LR', [58, -4], [-26, -4], 0), A('LR', [-45, -8], [-25, -8]))
    elif kind == 'quarter':
        p = P(T(16, head=6), L('LR', [34, -4], [-14, -4], 0), A('LR', [-30, -8], [-10, -8]))
    elif kind == 'air':
        p = P(T(-2), L('LR', [0, -4], [0, -4], -45), A('LR', [165, -10]))
    elif kind == 'reach':     # in der Luft, Beine leicht nach vorn (Weitsprung)
        p = P(T(30, head=10), L('LR', [70, -4], [40, -4], 20), A('LR', [40, -8], [60, -8]))
    elif kind == 'land':
        p = P(T(26, head=10), L('LR', [52, -4], [-22, -4], 0), A('LR', [55, -8], [80, -8]))
    elif kind == 'tuck':
        p = P(T(8, head=0), L('LR', [105, -6], [-10, -6], -30), A('LR', [80, -14], [90, -14], [90, -14]))
    elif kind == 'kick':
        p = P(T(6), L('LR', [-5, -4], [-150, -4], -60), A('LR', [100, -10], [120, -10]))
    elif kind == 'palms':     # Hände vor der Brust, Handflächen nach unten
        p = P(T(4), L('LR', [10, -3], [-5, -3], 0), A('LR', [70, -14], [90, -14], [90, -14]))
    else:
        raise ValueError(kind)
    if arms is not None:
        p = merge(p, arms)
    if twist:
        p = merge(p, {k: [v[0], 0, twist] for k, v in T(p['spine'][0] if isinstance(p['spine'], list) else p['spine']).items() if k != 'root'})
    air = kind in ('air', 'reach', 'tuck', 'kick')
    p = plant(p, 'LR', lift=dz, foot_drop=0.03 if air and kind not in ('tuck', 'kick') else 0.0)
    return dict(p, dx=dx, dy=dy)


J_TXT = {'A': 'Aufrecht, Füße schulterbreit.', 'Q': 'Kurze Kniebeuge, Arme schwingen nach hinten.'}
BOXJ = [box([0, -0.62, 0.225], [0.32, 0.25, 0.225], MID)]


def boxjump(dy=-0.62, h=0.45):
    return {'A': jp('stand'), 'Q': jp('dip'), 'U': jp('air', dy=dy * 0.5, dz=h + 0.2), 'L': jp('land', dy=dy, dz=h),
            'S': jp('stand', dy=dy, dz=h), 'D': jp('land', dy=dy * 0.35, dz=h + 0.06)}


BJ = boxjump()
mv('m-box-jump', BJ, [['A', 'Q', 10], ['Q', 'U', 8], ['U', 'L', 7], ['L', 'S', 10], ['S', 'S', 6], ['S', 'A', 18, ['D']], ['A', 'A', 6]] * 2,
   ('Vor einer stabilen Box (etwa 30 bis 60 cm vor den Füßen), Füße schulterbreit, Arme hängen.',
    dict(J_TXT, U='Explosiv über Hüfte, Knie und Sprunggelenke gestreckt, Arme schwingen nach vorn oben.',
         L='Mit beiden Füßen gleichzeitig weich auf der Box gelandet, Knie gebeugt.', S='Auf der Box aufgerichtet.',
         D='Zurück auf den Boden (gesprungen oder Bein für Bein abgestiegen).'),
    'Landung leise mit gebeugten Knien, Knie zeigen über die Zehen.'), cam=SIDE_WIDE, props=BOXJ)
QL = {k: dict(BJ[k]) for k in 'AQUL'}
for k in 'UL':   # niedrigere Box (30 cm)
    QL[k]['dz'] -= 0.15
QL['X'] = jp('air', dy=-0.62, dz=0.6)
QL['Y'] = jp('land', dy=-1.15, dz=0.0)
mv('m-box-quick-leap', QL, [['A', 'Q', 8], ['Q', 'U', 7], ['U', 'L', 6], ['L', 'X', 7], ['X', 'X', 2], ['X', 'Y', 9], ['Y', 'Y', 4], ['Y', 'A', 1], ['A', 'A', 5]] * 2,
   ('Vor einer Box, 30 bis 60 cm von der Kante entfernt.',
    dict(J_TXT, U='Aus der Hüfte auf die Box gehüpft.', L='Auf beiden Füßen gelandet, Knie gebeugt, Füße flach.',
         X='Sofort ganz gestreckt und mit den Armen über dem Kopf nach oben von der Box abgesprungen.', Y='Hinter der Box über die Beine abgefedert gelandet.'),
    'Kein Halt auf der Box: landen und sofort wieder abspringen.'), cam=SIDE_WIDE, props=[box([0, -0.62, 0.15], [0.32, 0.25, 0.15], MID)])


# Sitzend von der Bank auf die Box (Kurzhantel vor der Brust)
def seated_jump(k, near=None):
    chest = lambda p, an, near=None: B.arms_c(p, an, (0.24, -0.16, 0.06), (0.4, -1, 0.3), near=near)
    if k == 'A':
        p, an = B.body((0.0, 0.18, 0.5), 8)
        p = B.feet(p, an, (0.13, -0.28, 0.062), pole=B.knees(12), foot=B.stance(0.13, 12)[1])
    elif k == 'V':
        p, an = B.body((0.0, 0.05, 0.6), 38)
        p = B.feet(p, an, (0.13, -0.28, 0.062), pole=B.knees(12), foot=B.stance(0.13, 12)[1])
    elif k == 'U':
        p, an = B.body((0.0, -0.35, 1.25), 6)
        p = B.feet(p, an, (0.13, -0.42, 0.5), pole=B.knees(8), foot=[0, -0.8, -0.6])
    else:
        p, an = B.body((0.0, -0.62, 0.95), 26)
        p = B.feet(p, an, (0.13, -0.82, 0.5), pole=B.knees(12), foot=B.stance(0.13, 12)[1])
    p = chest(p, an, near=near)
    return dict(p, **B._shift(an))


SJ = {'A': seated_jump('A')}
for k in 'VUL':
    SJ[k] = seated_jump(k, near=SJ['A'])
mv('m-box-jump-seated', SJ, [['A', 'V', 10], ['V', 'U', 9], ['U', 'L', 7], ['L', 'L', 10], ['L', 'A', 20, ['U']], ['A', 'A', 8]] * 2,
   ('Auf einer Bank sitzend, die Box etwa 60 cm vor den Füßen, eine Kurzhantel mit beiden Händen vor der Brust.',
    {'A': 'Sitzend, Füße fest am Boden.', 'V': 'Oberkörper nach vorn gelehnt, Gewicht auf den Füßen.',
     'U': 'Hüfte und Knie explosiv gestreckt, nach vorn oben gesprungen.', 'L': 'Mit beiden Füßen auf der Box gelandet, Hüfte und Knie fangen ab.'},
    'Hantel bleibt an der Brust; danach absteigen und wieder setzen.'), cam=SIDE_WIDE, anchor=ROOT0, hold='both',
   props=[B.box([0, 0.3, 0.21], [0.18, 0.3, 0.21], DARK), box([0, -0.95, 0.225], [0.3, 0.22, 0.225], MID)], extra={'axis': 'z'})


# Über eine Bank springen (Banksprung)
BENCH_J = [box([0, -0.42, 0.21], [0.6, 0.15, 0.21], DARK)]
BV = {'A': jp('stand'), 'Q': jp('dip'), 'U': jp('air', dy=-0.42, dz=0.5), 'L': jp('land', dy=-0.85)}
mv('m-bench-jump', BV, [['A', 'Q', 10], ['Q', 'U', 8], ['U', 'L', 8], ['L', 'L', 6], ['L', 'A', 1], ['A', 'A', 6]] * 3,
   ('Hinter einer Bank (30 bis 60 cm entfernt) quer zur Bank stehend, Füße schulterbreit.',
    dict(J_TXT, U='Hoch und nach vorn über die Bank gesprungen, Arme nach vorn oben.', L='Hinter der Bank mit gebeugten Knien gelandet; umdrehen und zurückspringen.'),
    'Landung über die Beine abfedern.'), cam=SIDE_WIDE, props=BENCH_J)

# Hürden- und Hütchensprünge vorwärts, seitlich
HURD = [{'t': 'line', 'from': [sx * 0.35, y, 0.0], 'to': [sx * 0.35, y, 0.32], 'r': 0.012} for sx in (-1, 1) for y in (-0.45, -1.35)] + [
    {'t': 'line', 'from': [-0.35, y, 0.32], 'to': [0.35, y, 0.32], 'r': 0.014} for y in (-0.45, -1.35)]
HH = {'A': jp('land', arms=A('LR', [-40, -8], [-20, -8])), 'U': jp('tuck', dy=-0.45, dz=0.38, arms=A('LR', [100, -10], [120, -10])), 'L': jp('land', dy=-0.9)}
mv('m-hurdle-hop', HH, [['A', 'U', 8], ['U', 'L', 8], ['L', 'A', 1], ['A', 'A', 4]] * 6,
   ('Vor der ersten von mehreren kleinen Hürden (bzw. Hütchen), Füße schulterbreit.',
    {'A': 'Knie gebeugt, Arme hinten.', 'U': 'Beidbeinig über die Hürde gesprungen, Knie angezogen, Arme schwingen nach vorn.',
     'L': 'Hinter der Hürde gelandet und sofort zur nächsten abgesprungen.'},
    'Kurzer Bodenkontakt, Landung über die Beine abfedern.'), cam=SIDE_WIDE, props=HURD)
CONE = lambda x, y: {'t': 'line', 'from': [x, y, 0.0], 'to': [x, y, 0.22], 'r': 0.05}
LAT_CAM = {'cam': [0.6, -4.0, 1.2], 'target': [0.0, 0, 0.7], 'lens': 44}
LH = {'A': jp('land', dx=0.32, arms=A('LR', [-30, -8], [-10, -8])), 'U': jp('tuck', dx=0.0, dz=0.32, arms=A('LR', [70, -10], [100, -10])),
      'B': jp('land', dx=-0.32, arms=A('LR', [-30, -8], [-10, -8]))}
mv('m-cone-hop-lateral', LH, [['A', 'U', 7], ['U', 'B', 7], ['B', 'U', 7], ['U', 'A', 7]] * 5,
   ('Seitlich neben einem Hütchen, Füße hüftbreit.',
    {'A': 'Links neben dem Hütchen, Knie gebeugt.', 'U': 'Beidbeinig seitlich über das Hütchen gesprungen, Knie angezogen.',
     'B': 'Auf der anderen Seite gelandet und sofort zurückgesprungen.'}, 'Kurzer Bodenkontakt; Blick nach vorn.'),
   cam=LAT_CAM, props=[CONE(0, -0.2)])
mv('m-cone-hops-lateral-row', {'A': LH['A'], 'U': dict(LH['U'], dx=-0.1), 'B': dict(LH['B'], dx=-0.45)},
   [['A', 'U', 7], ['U', 'B', 7], ['B', 'A', 1], ['A', 'A', 3]] * 7,
   ('Am Ende einer Reihe von Hütchen, quer zur Laufrichtung stehend.',
    {'A': 'Knie leicht gebeugt (Ausholen).', 'U': 'Hoch und seitlich über das Hütchen gesprungen.', 'B': 'Gelandet, abgefedert und gleich zum nächsten Hütchen.'},
    'Landung über die Beine abfedern, sofort weiterspringen.'), cam=LAT_CAM, props=[CONE(0.0, -0.05)])

# Hocksprung, Anfersen im Sprung
mv('m-tuck-jump', {'A': jp('palms'), 'Q': jp('quarter', arms=A('LR', [70, -14], [90, -14], [90, -14])), 'U': jp('tuck', dz=0.42)},
   [['A', 'Q', 7], ['Q', 'U', 8], ['U', 'U', 2], ['U', 'Q', 9], ['Q', 'A', 8], ['A', 'A', 4]] * 3,
   ('Lockerer Stand, Knie leicht gebeugt, Hände vor der Brust, Handflächen nach unten, Fingerspitzen zusammen.',
    {'A': 'Aufrecht, Hände vor der Brust.', 'Q': 'Schnell in eine Viertelkniebeuge abgetaucht.', 'U': 'Explosiv hochgesprungen, Knie zur Brust bis an die Handflächen gezogen.'},
    'Landung mit wieder gestreckten, dann abfedernden Beinen.'), cam=SIDE)
mv('m-butt-kick-jump', {'A': jp('stand'), 'Q': jp('quarter'), 'U': jp('kick', dz=0.45)},
   [['A', 'Q', 7], ['Q', 'U', 8], ['U', 'U', 2], ['U', 'Q', 9], ['Q', 'A', 8], ['A', 'A', 4]] * 3,
   ('Stand mit leicht gebeugten Knien.', {'A': 'Stand, Knie leicht gebeugt.', 'Q': 'Kurze, schnelle Kniebeuge.',
                                          'U': 'Maximal hochgesprungen, Fersen an das Gesäß gezogen.'},
    'Landung mit nur leicht gebeugten Knien, über die Beine abfedern.'), cam=SIDE)


def one_leg(kind, s='L', dz=0.0, dy=0.0, dx=0.0, arms=None):
    """Einbeinig auf s, das andere Knie angehoben."""
    o = 'R' if s == 'L' else 'L'
    if kind == 'stand':
        p = P(T(6), L(s, [8, -2], [-4, -2], 0), L(o, [70, -2], [-20, -2], -10), A('LR', [10, -8], [40, -8]))
    elif kind == 'dip':
        p = P(T(26, head=10), L(s, [45, -2], [-20, -2], 0), L(o, [60, -2], [-30, -2], -10), A('LR', [-35, -8], [-15, -8]))
    elif kind == 'air':
        p = P(T(4), L(s, [0, -2], [0, -2], -45), L(o, [75, -2], [-15, -2], -10), A('LR', [80, -8], [110, -8]))
    elif kind == 'kick':
        p = P(T(6), L(s, [-5, -2], [-150, -2], -60), L(o, [70, -2], [-20, -2], -10), A('LR', [80, -8], [110, -8]))
    p = merge(p, arms or {})
    p = lift_to(p, dz) if kind == 'kick' else plant(p, s, lift=dz, foot_drop=0.03 if kind in ('air',) else 0.0)
    return dict(p, dx=dx, dy=dy)


mv('m-butt-kick-one', {'A': one_leg('stand'), 'Q': one_leg('dip'), 'U': one_leg('kick', dz=0.25)},
   [['A', 'Q', 7], ['Q', 'U', 8], ['U', 'U', 2], ['U', 'Q', 9], ['Q', 'A', 8], ['A', 'A', 4]] * 3,
   ('Auf dem linken Bein stehend, rechtes Knie gebeugt angehoben.',
    {'A': 'Einbeinig, rechtes Knie vorn oben.', 'Q': 'Kurzes Ausholen im Standbein.', 'U': 'Hüfte, Knie und Sprunggelenk gestreckt abgesprungen, linke Ferse zum Gesäß gezogen.'},
    'Das angehobene rechte Bein bleibt fast unverändert; Landung mit leicht gebeugtem Knie.'), cam=SIDE)
mv('m-hop-one', {'A': one_leg('dip'), 'U': one_leg('air', dy=-0.35, dz=0.3), 'L': one_leg('dip', dy=-0.7)},
   [['A', 'U', 8], ['U', 'L', 8], ['L', 'A', 1], ['A', 'A', 5]] * 5,
   ('Auf dem linken Bein vor einer Reihe Hütchen, rechtes Knie angehoben.',
    {'A': 'Ausholen im linken Bein.', 'U': 'Einbeinig nach vorn über das Hütchen gesprungen.', 'L': 'Auf demselben Bein gelandet und gleich zum nächsten Hütchen.'},
    'Rechtes Knie bleibt angehoben; am Ende umdrehen und mit dem anderen Bein zurück.'), cam=SIDE_WIDE,
   props=[CONE(0.0, -0.4), CONE(0.0, -1.1)])
mv('m-hop-lateral-one', {'A': one_leg('dip', dx=0.28), 'U': one_leg('air', dx=0.0, dz=0.28), 'B': one_leg('dip', dx=-0.28)},
   [['A', 'U', 7], ['U', 'B', 7], ['B', 'U', 7], ['U', 'A', 7]] * 5,
   ('Auf dem linken Bein seitlich neben einem Hütchen, Knie leicht gebeugt.',
    {'A': 'Ausholen, links neben dem Hütchen.', 'U': 'Einbeinig seitlich über das Hütchen gehüpft.', 'B': 'Auf demselben Bein gelandet und sofort zurück.'},
    'Rechtes Bein bleibt angehoben, Oberkörper ruhig.'), cam=LAT_CAM, props=[CONE(0, -0.2)])

# Weitsprung aus dem Stand, seitlicher Standweitsprung
LJ = {'A': jp('stand'), 'Q': jp('dip', arms=A('LR', [-60, -8], [-40, -8])), 'U': jp('air', dy=-0.55, dz=0.35, arms=A('LR', [150, -8])),
      'R': jp('reach', dy=-1.0, dz=0.2), 'L': jp('land', dy=-1.35)}
mv('m-long-jump', LJ, [['A', 'Q', 10], ['Q', 'U', 8], ['U', 'R', 6], ['R', 'L', 6], ['L', 'L', 8], ['L', 'A', 1], ['A', 'A', 6]] * 2,
   ('Halbe Kniebeuge, Füße schulterbreit.',
    {'A': 'Aufrecht.', 'Q': 'Großer Armschwung nach hinten, Gegenbewegung der Beine.', 'U': 'Explosiv nach vorn oben abgesprungen, Arme nach vorn.',
     'R': 'In der Luft: Beine nach vorn gestreckt, so weit wie möglich.', 'L': 'Mit den Füßen vorn gelandet, Knie gebeugt.'},
    'Landung über die Beine abfedern.'), cam={'cam': [-4.4, -2.2, 1.3], 'target': [0, -0.65, 0.7], 'lens': 42})
SLJ = {'A': jp('quarter', arms=A('LR', [10, -8], [40, -8])),
       'Q': merge(jp('dip'), {'spine': [20, -14, 0], 'chest': [20, -14, 0], 'upperchest': [20, -14, 0]}),
       'U': dict(jp('air', dz=0.3, arms=merge(A('L', [0, -90], [0, -90]), A('R', [0, -30], [0, -40]))), dx=-0.4),
       'L': dict(jp('land'), dx=-0.85)}
mv('m-long-jump-side', SLJ, [['A', 'Q', 10], ['Q', 'U', 8], ['U', 'L', 8], ['L', 'L', 8], ['L', 'A', 1], ['A', 'A', 6]] * 2,
   ('Athletischer Stand, Füße hüftbreit, Kopf und Brust oben, Knie und Hüfte leicht gebeugt.',
    {'A': 'Ausgangsstellung.', 'Q': 'Nach rechts gelehnt, Knie und Hüfte gebeugt.', 'U': 'Hüfte, Knie und Sprunggelenke gestreckt, so weit wie möglich nach rechts gesprungen; Arme führen.',
     'L': 'In derselben Blickrichtung gelandet, Füße hüftbreit, abgefedert.'},
    'Blick bleibt nach vorn; Landung über die Beine abfedern.'), cam={'cam': [-0.2, -4.2, 1.2], 'target': [-0.4, 0, 0.7], 'lens': 42})


# Seitliche und diagonale Sprungläufe (Bounds)
def bound(s, dx, dy=0.0, phase='land'):
    o = 'R' if s == 'L' else 'L'
    sx = 1 if s == 'L' else -1
    if phase == 'land':
        p = P(T(26, side_=sx * 8, head=10), L(s, [50, sx * 6], [-15, sx * 6], 0), L(o, [20, -20], [-60, -10], -20),
              A(s, [-30, -8], [0, -8]), A(o, [60, -8], [90, -8]))
        p = plant(p, s)
    else:
        p = P(T(10), L(s, [70, -6], [0, -6], -20), L(o, [-10, -10], [-50, -10], -40), A(s, [70, -8], [100, -8]), A(o, [-30, -8], [0, -8]))
        p = plant(p, 'LR', lift=0.3)
    return dict(p, dx=dx, dy=dy)


LB = {'R': bound('R', 0.45), 'U': bound('L', 0.0, phase='air'), 'L': bound('L', -0.45), 'V': bound('R', 0.0, phase='air')}
mv('m-bound-lateral', LB, [['R', 'U', 8], ['U', 'L', 8], ['L', 'L', 3], ['L', 'V', 8], ['V', 'R', 8], ['R', 'R', 3]] * 3,
   ('Halbe Kniebeuge, quer zur Bewegungsrichtung.',
    {'R': 'Auf dem rechten Bein gelandet, Gewicht außen.', 'U': 'Mit dem rechten Bein kräftig zur Seite abgedrückt, so weit wie möglich.',
     'L': 'Auf dem linken Bein gelandet.', 'V': 'Sofort in die Gegenrichtung zurückgesprungen.'},
    'Landung auf dem äußeren Bein abfedern und sofort zurück.'), cam=LAT_CAM)
DB_ = {'R': bound('R', 0.3, 0.0), 'U': bound('L', 0.0, -0.4, phase='air'), 'L': bound('L', -0.3, -0.8), 'V': bound('R', 0.0, -1.2, phase='air'),
       'S': bound('R', 0.3, -1.6)}
mv('m-bound-diagonal', DB_, [['R', 'U', 8], ['U', 'L', 8], ['L', 'V', 8], ['V', 'S', 8], ['S', 'S', 6], ['S', 'R', 1], ['R', 'R', 4]] * 3,
   ('Lockerer Stand, ein Fuß etwas vor dem anderen.',
    {'R': 'Vom rechten Bein abgedrückt.', 'U': 'Linkes Knie schräg nach vorn hochgezogen, weiter Sprung diagonal nach links.',
     'L': 'Auf dem linken Bein gelandet.', 'V': 'Vom linken Bein schräg nach rechts vorn gesprungen, rechtes Knie hoch.', 'S': 'Auf dem rechten Bein gelandet.'},
    'So viel seitlichen Abstand wie möglich je Sprung; Landung abfedern.'), cam={'cam': [3.2, -4.4, 1.5], 'target': [0, -0.8, 0.75], 'lens': 40})

# Carioca: seitlich laufen, rechter Fuß kreuzt hinter dem linken, Knie hoch
CA = {'A': P(T(4), L('L', [6, -10], [0, -10], 0), L('R', [6, -10], [0, -10], 0), A('L', [40, -30], [90, -30]), A('R', [10, -20], [50, -20]), dx=0.0),
      'B': P(T(6, twist=-15), L('L', [10, -6], [0, -6], 0), L('R', [70, 20, -20], [-20, 20, -20], -10), A('L', [-20, -20], [30, -20]), A('R', [60, -20], [100, -20]), dx=0.12),
      'C': P(T(4, twist=-10), L('L', [0, -12], [0, -12], 0), L('R', [-8, 14, -20], [-10, 14, -20], 0), A('L', [40, -30], [90, -30]), A('R', [10, -20], [50, -20]), dx=0.25)}
for k in CA:
    CA[k] = plant(CA[k], 'LR')
mv('m-carioca', CA, [['A', 'B', 6], ['B', 'C', 6], ['C', 'C', 2], ['C', 'A', 1], ['A', 'A', 3]] * 7,
   ('Füße wenige Zentimeter auseinander, linker Arm locker angehoben, athletische Haltung.',
    {'A': 'Ausgangsstellung, Blick nach vorn.', 'B': 'Rechter Fuß schnell hinter dem linken vorbei, rechtes Knie gerade nach oben gezogen, Arme schwingen hoch.',
     'C': 'Rechter Fuß hinter dem linken aufgesetzt, weiter seitwärts nach links.'},
    'Füße nicht verdrehen, Blick bleibt nach vorn; Knie geht gerade auf und ab.'), cam=FACE)


# Einbeinige Sprünge an der Box (ein Fuß auf der Box)
BOX_LO = [box([0, -0.35, 0.15], [0.25, 0.2, 0.15], MID)]
BOX_SIDE = [box([0, 0.0, 0.15], [0.2, 0.25, 0.15], MID)]


TOE = [0, -0.75, -0.65]
FLAT = [0, -1, -0.15]


def fp(hip, lean, l, r, arms, fl=FLAT, fr=FLAT, pole=(0.1, -1, 0.1), head=None):
    """Haltung mit Hüftgelenk und Sprunggelenken als Weltpunkte, Arme als absolute Winkel."""
    return fixed(hip, lean, l, r, foot=fl, footr=fr, pole=pole, head=head, arms=lambda p, an: merge(p, arms))


ZB = ANK_Z + 0.325   # Sprunggelenk auf der 30-cm-Box (flacher Fuß: Sohle 7 cm unter dem Gelenk)
Z0 = ANK_Z + 0.025
ZT = Z0 + 0.062   # auf den Fußballen (Ferse hoch)
ZS = 0.05          # Fuß mit Zehen leicht nach außen (B.stance)
ARMS_BACK, ARMS_UP, ARMS_MID = A('LR', [-35, -8], [-15, -8]), A('LR', [160, -10]), A('LR', [10, -8], [40, -8])

# Box-Shuffle bzw. Schrittsprung über Kreuz: seitlich neben der Box, ein Fuß auf der Box; die Füße wechseln über die Box
SH = {'A': fp((-0.17, 0.0, 0.86), 14, (0.0, 0.0, ZB), (-0.36, 0.0, Z0), ARMS_BACK),
      'U': fp((0.0, 0.0, 1.32), 4, (0.12, 0.0, ZB + 0.3), (-0.12, 0.0, ZB + 0.28), ARMS_UP, fl=TOE, fr=TOE),
      'B': fp((0.17, 0.0, 0.86), 14, (0.36, 0.0, Z0), (0.0, 0.0, ZB), ARMS_BACK)}
mv('m-box-shuffle', SH, [['A', 'U', 8], ['U', 'B', 8], ['B', 'U', 8], ['U', 'A', 8]] * 4,
   ('Seitlich neben einer niedrigen Box, linker Fuß auf der Mitte der Box, rechter Fuß am Boden.',
    {'A': 'Linker Fuß auf der Box, rechter am Boden, Knie gebeugt.', 'U': 'Hoch und seitlich über die Box gesprungen, Arme schwingen mit.',
     'B': 'Auf der anderen Seite: rechter Fuß auf der Box, linker am Boden.'},
    'Ohne Pause hin und her; der Fuß auf der Box wechselt mit jedem Sprung.', 'Ein Fuß auf der Box, einer am Boden; nichts sinkt ein.'),
   cam=LAT_CAM, anchor=ROOT0, props=BOX_SIDE)
SJ2 = {'A': SH['A'], 'U': fp((-0.15, 0.0, 1.22), 4, (0.0, 0.0, ZB + 0.3), (-0.3, -0.25, ZB + 0.35), ARMS_UP, fl=TOE, pole=(0, -1, 0.3))}
mv('m-box-stride-jump', SJ2, [['A', 'U', 9], ['U', 'U', 2], ['U', 'A', 9], ['A', 'A', 6]] * 5,
   ('Seitlich neben einer Box, der innere (linke) Fuß nah an der Kante auf der Box, der rechte am Boden.',
    {'A': 'Ausholen: Knie gebeugt, Arme hinten.', 'U': 'Über das Bein auf der Box so hoch wie möglich gesprungen, Arme nach oben, rechtes Knie hochgezogen.'},
    'In derselben Stellung landen, das Bein auf der Box bremst ab.', 'Ein Fuß auf der Box, einer am Boden; nichts sinkt ein.'),
   cam=LAT_CAM, anchor=ROOT0, props=BOX_SIDE)


def push_off(top, kind='stand'):
    """Fuß top steht auf der Box vor dem Körper (Ferse nah an der Kante), der andere am Boden."""
    sx = 1 if top == 'L' else -1
    if kind == 'stand':
        t, o = (sx * 0.11, -0.3, ZB), (-sx * 0.11, 0.08, Z0)
        hip, lean, arms = (0.0, -0.06, 0.88), 12, merge(A(top, [-25, -8], [0, -8]), A('R' if top == 'L' else 'L', [30, -8], [60, -8]))
        return fp(hip, lean, *((t, o) if top == 'L' else (o, t)), arms)
    t, o = (sx * 0.11, -0.3, ZB + 0.25), (-sx * 0.11, -0.45, ZB + 0.45)
    arms = merge(A(top, [-30, -8], [0, -8]), A('R' if top == 'L' else 'L', [90, -8], [120, -8]))
    return fp((0.0, -0.3, 1.43), 4, *((t, o) if top == 'L' else (o, t)), arms, fl=TOE, fr=TOE, pole=(0, -1, 0.4))


mv('m-box-push-off', {'A': push_off('L'), 'U': push_off('L', 'air')}, [['A', 'U', 9], ['U', 'U', 2], ['U', 'A', 9], ['A', 'A', 6]] * 5,
   ('Vor einer Box, linker Fuß auf der Box (Ferse nah an der Kante), rechter Fuß am Boden.',
    {'A': 'Linker Fuß auf der Box, rechter Fuß am Boden.', 'U': 'Über Hüfte und Knie des linken Beins so hoch wie möglich abgedrückt, rechtes Knie hoch.'},
    'Mit demselben Fuß wieder auf der Box landen, der andere Fuß kehrt an seinen Platz zurück.', 'Ein Fuß auf der Box, einer am Boden; nichts sinkt ein.'),
   cam=SIDE_WIDE, anchor=ROOT0, props=BOX_LO)
_bl, _br = push_off('L'), push_off('R')
_bu = fp((0.0, -0.12, 1.08), 8, (0.11, -0.12, ZB + 0.12), (-0.11, -0.12, ZB + 0.1), A('LR', [20, -8], [60, -8]), fl=TOE, fr=TOE, pole=(0, -1, 0.3))
mv('m-bench-sprint', {'L': _bl, 'U': _bu, 'R': _br},
   [['L', 'U', 5], ['U', 'R', 5], ['R', 'R', 2], ['R', 'U', 5], ['U', 'L', 5], ['L', 'L', 2]] * 6,
   ('Vor einer Bank bzw. Box, ein Fuß auf der Bank (Ferse nah an der Kante), der andere am Boden.',
    {'L': 'Linker Fuß auf der Bank, rechter am Boden.', 'U': 'Vom Fuß auf der Bank abgedrückt, Hüfte und Knie gestreckt, die Beine wechseln in der Luft.',
     'R': 'Beine gewechselt: rechter Fuß auf der Bank, linker am Boden.'},
    'Schnell im Wechsel, Arme laufen gegengleich mit.', 'Ein Fuß auf der Bank, einer am Boden; nichts sinkt ein.'), cam=SIDE_WIDE, anchor=ROOT0, props=BOX_LO)

# Box-Skip: vom hinteren Bein auf die Box springen und mit dem anderen Bein weit abspringen
BS = {'A': fp((0.0, 0.05, 0.9), 14, (0.11, -0.1, Z0), (-0.11, 0.3, Z0 + 0.06), merge(A('L', [-30, -8]), A('R', [30, -8], [60, -8])), fr=TOE),
      'U': fp((0.0, -0.4, 1.25), 10, (0.11, -0.75, 1.0), (-0.11, -0.2, 0.55), merge(A('L', [80, -8], [110, -8]), A('R', [-40, -8])), fr=TOE, pole=(0, -1, 0.3)),
      'B': fp((0.0, -0.75, 1.13), 14, (0.11, -0.75, ZB), (-0.11, -0.45, 0.62), merge(A('L', [-20, -8]), A('R', [40, -8], [70, -8])), fr=TOE),
      'V': fp((0.0, -1.15, 1.42), 10, (0.11, -0.9, 0.75), (-0.11, -1.45, 1.05), merge(A('R', [80, -8], [110, -8]), A('L', [-40, -8])), fl=TOE, pole=(0, -1, 0.3)),
      'L': fp((0.0, -1.55, 0.86), 20, (0.11, -1.62, Z0), (-0.11, -1.25, 0.25), A('LR', [20, -8], [50, -8]), fr=TOE)}
mv('m-box-skip', BS, [['A', 'U', 8], ['U', 'B', 7], ['B', 'V', 8], ['V', 'L', 8], ['L', 'L', 6], ['L', 'A', 1], ['A', 'A', 4]] * 3,
   ('Vor der ersten Box (Boxen etwa 2,5 m auseinander), ein Bein etwas hinter dem anderen.',
    {'A': 'Vom hinteren Bein abdrücken.', 'U': 'Hüfte so hoch wie möglich, linkes Knie nach vorn oben.', 'B': 'Mit dem linken Fuß auf der Box gelandet.',
     'V': 'Sofort das rechte Bein nach vorn oben getrieben, weit von der Box abgesprungen.', 'L': 'Zwischen den Boxen auf dem linken Bein gelandet, dann zur nächsten Box gehen.'},
    'Landung abfedern; Arme schwingen gegengleich.', 'Füße auf Boden bzw. Box; nichts sinkt ein.'),
   cam={'cam': [-4.4, -2.2, 1.4], 'target': [0, -0.75, 0.7], 'lens': 40}, anchor=ROOT0, props=[box([0, -0.75, 0.15], [0.3, 0.2, 0.15], MID)])

# Tiefsprung: von einer Box fallen lassen, landen und sofort auf die andere Box springen
DJ = {'A': jp('stand', dz=0.3), 'F': jp('land', dy=-0.25, dz=0.1, arms=A('LR', [-20, -8], [0, -8])), 'G': jp('dip', dy=-0.5),
      'U': jp('air', dy=-0.85, dz=0.65), 'L': jp('land', dy=-1.2, dz=0.45)}
DJ['F'] = dict(jp('stand', dy=-0.3, dz=0.15), **{k: v for k, v in DJ['F'].items() if k.startswith(('thigh', 'shin', 'foot'))})
mv('m-depth-jump', DJ, [['A', 'F', 8], ['F', 'G', 5], ['G', 'U', 8], ['U', 'L', 7], ['L', 'L', 10], ['L', 'A', 1], ['A', 'A', 6]] * 2,
   ('Auf einer niedrigen Box stehend, Zehen knapp über der Kante, Arme seitlich; vorn in kurzem Abstand eine höhere Box.',
    {'A': 'Auf der ersten Box.', 'F': 'Locker von der Box nach unten fallen gelassen.', 'G': 'Mit beiden Füßen gelandet, Hüfte und Knie federn ab.',
     'U': 'Sofort explosiv nach vorn oben gesprungen, Arme schwingen mit.', 'L': 'Weich auf der zweiten Box gelandet.'},
    'Kurzer Bodenkontakt zwischen Landung und Absprung.', 'Füße auf Box bzw. Boden; nichts sinkt ein.'),
   cam={'cam': [-4.4, -2.4, 1.5], 'target': [0, -0.65, 0.6], 'lens': 40},
   props=[box([0, 0.05, 0.15], [0.3, 0.22, 0.15], MID), box([0, -1.25, 0.225], [0.3, 0.22, 0.225], MID)])

# Seitlicher Box Jump
LBJ = {'A': jp('stand', dx=0.45), 'Q': jp('quarter', dx=0.45), 'U': jp('tuck', dx=0.2, dz=0.55), 'L': jp('land', dx=0.0, dz=0.3),
       'V': jp('tuck', dx=-0.2, dz=0.42), 'B': jp('land', dx=-0.45)}
mv('m-box-jump-lateral', LBJ, [['A', 'Q', 6], ['Q', 'U', 7], ['U', 'L', 6], ['L', 'L', 3], ['L', 'V', 6], ['V', 'B', 6], ['B', 'B', 4],
                                ['B', 'V', 6], ['V', 'L', 6], ['L', 'U', 6], ['U', 'A', 6], ['A', 'A', 4]] * 2,
   ('Seitlich neben einer niedrigen Box stehend.',
    {'A': 'Aufrecht neben der Box.', 'Q': 'Schnell in die Viertelkniebeuge abgetaucht.', 'U': 'Hoch und zur Seite gesprungen, Knie hoch genug über die Kante.',
     'L': 'Mitten auf der Box gelandet, Beine fangen ab.', 'V': 'Vorsichtig zur anderen Seite hinuntergesprungen.', 'B': 'Auf der anderen Seite gelandet, dann zurück.'},
    'Landung über die Beine abfedern.', 'Füße auf Box bzw. Boden; nichts sinkt ein.'), cam=LAT_CAM, props=[box([0, 0.0, 0.15], [0.2, 0.3, 0.15], MID)])


# Beschleunigungs-Drill an der Wand: 45 Grad angelehnt, Knie im Wechsel hoch und nach unten in den Boden
WALL = [box([0, -1.05, 1.2], [0.9, 0.06, 1.2], '#2A3142')]


def wall_drill(k):
    hip = (0.0, -0.18, 0.78)
    up = {'A': None, 'L': 'L', 'R': 'R'}[k]
    l = (0.1, 0.12, ZT) if up != 'L' else (0.1, -0.32, 0.42)
    r = (-0.1, 0.12, ZT) if up != 'R' else (-0.1, -0.32, 0.42)
    return fixed(hip, 44, l, r, (0.2, -0.99, 1.45), (-0.2, -0.99, 1.45), foot=TOE if up != 'L' else [0, -0.6, 0.6],
                 footr=TOE if up != 'R' else [0, -0.6, 0.6], pole=(0, -1, 0.2), arm_pole=(0.6, 0.2, -0.6), head=30)


WD = {k: wall_drill(k) for k in 'ALR'}
mv('m-wall-drill-accel', WD, [['A', 'L', 6], ['L', 'L', 4], ['L', 'A', 4], ['A', 'R', 6], ['R', 'R', 4], ['R', 'A', 4], ['A', 'L', 6], ['L', 'A', 4],
                        ['A', 'L', 3], ['L', 'A', 3], ['A', 'R', 3], ['R', 'A', 3], ['A', 'L', 3], ['L', 'A', 3], ['A', 'R', 3], ['R', 'A', 3], ['A', 'A', 4]] * 2,
   ('Etwa 45 Grad gegen eine Wand gelehnt, Hände an der Wand, Füße zusammen, Gesäß angespannt.',
    {'A': 'Schräge Linie von Kopf bis Fuß, beide Fußballen am Boden.', 'L': 'Linkes Knie schnell nach vorn oben gezogen, kurz gehalten.',
     'R': 'Rechtes Knie hoch, das linke Bein ist gerade nach unten in den Boden gestoßen.'},
    'Körper bleibt eine gerade schräge Linie; zum Schluss schnelle Wechsel links und rechts.', 'Fußballen auf dem Boden, Hände an der Wand; nichts sinkt ein.'),
   cam=SIDE_WIDE, anchor=ROOT0, props=WALL)


# Linearer Start in drei Phasen: Dreipunktstart, dann erste kraftvolle Schritte
def sprint_start(k):
    if k == 'A':   # Dreipunktstand: rechte Hand auf der Linie, Nase nah am linken Knie, Kopf tiefer als die Hüfte
        return fixed((0.0, 0.1, 0.7), 78, (0.1, -0.15, Z0), (-0.1, 0.12, ZT), (0.06, -0.25, 1.55), (-0.08, -0.48, 0.072),
                     foot=FLAT, footr=TOE, pole=(0, -1, 0.1), arm_pole=(0.4, 0.4, -0.5), head=60)
    if k == 'B':   # erster Schritt: rechtes Knie vorn, linkes Bein gestreckt, Körper flach nach vorn
        return fixed((0.0, -0.25, 0.82), 50, (0.1, -0.15, ZT), (-0.1, -0.5, 0.32), arms=lambda p, an: merge(p, A('L', [70, -8], [140, -8]), A('R', [-50, -8], [10, -8])),
                     foot=TOE, footr=[0, -0.8, 0.2], pole=(0, -1, 0.1), head=35)
    return fixed((0.0, -0.75, 0.9), 35, (0.1, -1.0, 0.35), (-0.1, -0.6, ZT), arms=lambda p, an: merge(p, A('R', [70, -8], [140, -8]), A('L', [-50, -8], [10, -8])),
                 foot=[0, -0.8, 0.2], footr=TOE, pole=(0, -1, 0.1), head=25)


mv('m-sprint-start', {k: sprint_start(k) for k in 'ABC'}, [['A', 'A', 14], ['A', 'B', 8], ['B', 'C', 8], ['C', 'C', 6], ['C', 'A', 1], ['A', 'A', 8]] * 3,
   ('An der Startlinie: linker Fuß vorn (Zehen neben dem rechten Knöchel), rechter Fuß 10 bis 15 cm dahinter.',
    {'A': 'Dreipunktstart: rechte Hand auf der Linie, Nase nah am linken Knie, Kopf tiefer als die Hüfte, Gewicht auf dem linken Bein; linker Arm hinten oben.',
     'B': 'Explosiver Antritt: rechtes Knie nach vorn getrieben, linkes Bein gestreckt, Körper flach nach vorn geneigt.',
     'C': 'Zweiter Schritt: linkes Knie vorn, Arme schwingen kräftig gegengleich.'},
    'In den ersten Schritten bleibt der Körper flach nach vorn geneigt und richtet sich erst allmählich auf.', LAUF),
   cam={'cam': [-4.2, -2.4, 1.3], 'target': [0, -0.4, 0.6], 'lens': 40}, anchor=ROOT0)

# Krallen-Laufdrill: Laufen mit Fersen zum Gesäß, Arme stoßen schnell
_cl = gait('run')
for k, lead in (('C1', 'R'), ('C2', 'L')):   # hinteres Bein: Ferse zum Gesäß
    _cl[k] = merge(_cl[k], L(lead, [-10, 0], [-150, 0], -60))
for k, lead in (('P1', 'R'), ('P2', 'L')):
    _cl[k] = merge(_cl[k], L(lead, [50, 0], [-90, 0], -30))
mv('m-claw-run', _cl, cycle(G4, 5, 7),
   ('Laufen, Oberkörper leicht nach vorn geneigt, Ellbogen etwa 90 Grad gebeugt.',
    {'C1': 'Linker Fuß greift unter dem Körper in den Boden, rechte Ferse zieht zum Gesäß.', 'P1': 'Rechtes Knie schwingt mit gefaltetem Bein nach vorn.',
     'C2': 'Rechter Fuß greift, linke Ferse zum Gesäß.', 'P2': 'Linkes Knie schwingt nach vorn.'},
    'Kniebeugung, Fersen zum Gesäß, Fuß krallt aktiv nach hinten in den Boden; Arme stoßen im schnellen 1-2-Rhythmus.', LAUF), ground='floor')


# ======================================================================================================================
# Sprungkniebeugen, Schwung, Holzhacker
# ======================================================================================================================
def sq(hip, lean, load='none', air=0.0, x=0.14, out=10, near=None, head=None):
    """Stand bzw. Kniebeuge mit Hüftgelenk hip=(y, z); air > 0: in der Luft, Füße gestreckt (Sprunggelenk so hoch)."""
    if air:
        p, an = B.body((0.0, hip[0], hip[1] + air), lean, head=head)
        p = B.feet(p, an, (x, 0.02, ANK_Z + air + 0.06), pole=B.knees(out), foot=TOE)
    else:
        p, an = B.body((0.0,) + tuple(hip), lean, head=head)
        p = B.feet(p, an, (x, 0.0, ZS), pole=B.knees(out), foot=B.stance(x, out)[1])
    p = B.carry(load)(p, an, near=near) if isinstance(load, str) else load(p, an, near)
    return dict(p, **B._shift(an))


def arms_abs(a):
    return lambda p, an, near=None: merge(p, a)


SQ_TOP, SQ_PAR, SQ_HALF = ((0.02, 0.87), 3), ((0.26, 0.44), 38), ((0.14, 0.62), 22)
JS = {'A': sq(*SQ_TOP, load=arms_abs(A('LR', [6, -6]))), 'B': sq(*SQ_PAR, load=arms_abs(A('LR', [-40, -8], [-20, -8]))),
      'U': sq((0.02, 0.9), -2, load=arms_abs(A('LR', [160, -10])), air=0.3)}
mv('m-jump-squat', JS, [['A', 'B', 12], ['B', 'U', 7], ['U', 'U', 2], ['U', 'B', 9], ['B', 'B', 2], ['B', 'U', 7], ['U', 'A', 9], ['A', 'A', 5]] * 2,
   ('Füße schulterbreit, aufrecht.', {'A': 'Aufrecht.', 'B': 'Kniebeuge, Arme schwingen nach hinten.', 'U': 'Explosiv nach oben gesprungen, Arme schwingen nach oben.'},
    'Weich auf den Fußballen landen, über die ganze Sohle abrollen und direkt in die nächste Kniebeuge; Knie stabil.'), cam=SIDE, anchor=ROOT0)
JC = {'A': sq(*SQ_TOP, load='cross'), 'B': sq(*SQ_PAR, load='cross'), 'U': sq((0.02, 0.9), -2, load='cross', air=0.3)}
mv('m-jump-squat-cross', JC, [['A', 'B', 12], ['B', 'U', 7], ['U', 'U', 2], ['U', 'B', 9], ['B', 'B', 2], ['B', 'U', 7], ['U', 'A', 9], ['A', 'A', 5]] * 2,
   ('Arme vor der Brust verschränkt, Füße schulterbreit, Kopf oben, Rücken gerade.',
    {'A': 'Aufrecht.', 'B': 'Kniebeuge, bis die Oberschenkel waagrecht sind, Brust oben.', 'U': 'Vor allem über die Fußballen senkrecht so hoch wie möglich gesprungen.'},
    'Arme bleiben verschränkt; nach der Landung sofort in die nächste Kniebeuge.'), cam=SIDE, anchor=ROOT0)
JB = {'A': sq(*SQ_TOP, load='back', x=0.17), 'B': sq(*SQ_HALF, load='back', x=0.17), 'U': sq((0.02, 0.9), 0, load='back', air=0.22, x=0.17)}
mv('m-jump-squat-bar', JB, [['A', 'B', 10], ['B', 'U', 7], ['U', 'U', 2], ['U', 'B', 9], ['B', 'A', 8], ['A', 'A', 6]] * 3,
   ('Leichte Langhantel auf dem oberen Rücken, Füße etwas weiter als schulterbreit, Kopf und Brust oben.',
    {'A': 'Aufrecht.', 'B': 'Gegenbewegung: teilweise Kniebeuge.', 'U': 'Sofort umgekehrt und über Hüfte, Knie und Sprunggelenke vom Boden abgesprungen.'},
    'Stange bleibt fest auf dem Rücken; Landung abfedern.'), cam=SIDE, anchor=ROOT0, hold='both')
_k1 = B.kneel(68, 30, 'back')
_k0 = B.kneel(10, 6, 'back', near=_k1)
KJ = {'K': _k1, 'A': _k0, 'F': sq((0.24, 0.48), 34, load='back'), 'S': sq(*SQ_TOP, load='back')}
mv('m-kneel-jump-squat', KJ, [['K', 'A', 8], ['A', 'F', 8], ['F', 'F', 4], ['F', 'S', 14], ['S', 'S', 6], ['S', 'K', 1], ['K', 'K', 8]] * 2,
   ('Kniend am Boden, Langhantel auf dem oberen Rücken (oder ohne Gewicht).',
    {'K': 'Gesäß nach hinten bis auf die Fersen gesetzt, Kopf und Brust oben.', 'A': 'Hüfte explosiv nach vorn oben gestreckt.',
     'F': 'Füße flach auf dem Boden gelandet, tiefe Kniebeuge.', 'S': 'Über die Fersen hochgedrückt, Knie gestreckt, aufrecht.'},
    'Rücken bleibt gerade; die Kraft kommt aus der Hüfte.', 'Knie bzw. Füße am Boden; nichts sinkt ein.'), cam=SIDE, anchor=ROOT0, hold='both', ground='floor')


# Vertikaler Schwung: Kurzhantel zwischen den Beinen, explosiv strecken und über den Kopf schwingen (Sprung)
def vswing(k):
    if k == 'A':
        return fixed((0.0, 0.24, 0.72), 58, (0.18, 0.0, ZS + 0.011), None, (0.02, 0.18, 0.42), (-0.02, 0.18, 0.42), pole=B.knees(14), foot=B.stance(0.18, 14)[1], arm_pole=(0.3, -0.3, 0.4))
    if k == 'U':
        return fixed((0.0, 0.0, 1.12), -6, (0.18, 0.03, ANK_Z + 0.3), None, (0.03, -0.12, 2.12), (-0.03, -0.12, 2.12), pole=B.knees(8), foot=TOE, arm_pole=(0.3, -0.3, 0.4))
    return fixed((0.0, 0.0, 0.88), 2, (0.18, 0.0, ZS + 0.011), None, (0.03, -0.3, 1.3), (-0.03, -0.3, 1.3), pole=B.knees(10), foot=B.stance(0.18, 14)[1], arm_pole=(0.5, 0.2, -0.6))


VS = {k: vswing(k) for k in 'AUC'}
mv('m-db-vertical-swing', VS, [['C', 'A', 12], ['A', 'U', 10], ['U', 'U', 2], ['U', 'C', 10], ['C', 'C', 3]] * 3,
   ('Kurzhantel mit beiden Händen, Arme hängen gestreckt zwischen den Beinen, Rücken gerade, Kopf oben.',
    {'A': 'Hantel zwischen den Beinen nach hinten geschwungen, Hüfte gebeugt, Knie leicht gebeugt.',
     'U': 'Hüfte, Knie und Sprunggelenke kraftvoll gestreckt, vom Boden abgehoben, Hantel mit gestreckten Armen über dem Kopf.',
     'C': 'Gelandet und abgefedert, Hantel vor den Körper zurückgeführt.'},
    'Rücken bleibt gerade; die Arme bleiben gestreckt.'), cam=SIDE, anchor=ROOT0, hold='both', extra={'axis': 'z'})


# Holzhacker mit gefalteten Händen (ohne Gerät): von rechts oben nach links unten bzw. umgekehrt
def chop(k):
    if k == 'H':   # Hände über der rechten Schulter, Rumpf nach rechts gedreht
        p, an = B.body((0.0, 0.0, 0.88), 0)
        p = merge(p, {n: [v, 0, -35] if n != 'root' else v for n, v in p.items()})
        p = B.feet(p, an, (0.17, 0.0, ZS), pole=B.knees(12), foot=B.stance(0.17, 12)[1])
        p = B.hands_w(p, an, [-0.32, -0.22, 1.72], (0.6, 0.6, -0.2), tr=[-0.38, -0.22, 1.72], poler=(-0.6, 0.6, -0.2))
    else:          # Hände außen am linken Knie, Knie gebeugt, Rumpf nach links gedreht
        p, an = B.body((0.0, 0.14, 0.66), 34)
        p = merge(p, {n: [v, 0, 35] if n != 'root' else v for n, v in p.items()})
        p = B.feet(p, an, (0.17, 0.0, ZS), pole=B.knees(14), foot=B.stance(0.17, 14)[1])
        p = B.hands_w(p, an, [0.36, -0.28, 0.42], (0.6, 0.6, 0.0), tr=[0.3, -0.3, 0.42], poler=(-0.6, 0.6, 0.0))
    return dict(p, **B._shift(an))


CH = {'H': chop('H'), 'L': chop('L')}
mv('m-chop-up', CH, [['L', 'H', 14], ['H', 'H', 4], ['H', 'L', 16], ['L', 'L', 4]] * 3,
   ('Schulterbreit stehend, Hände gefaltet.',
    {'L': 'Leicht in den Knien, gestreckte Arme an der Außenseite des linken Knies, Rumpf nach links gedreht.',
     'H': 'Aufgerichtet, Arme diagonal vor dem Körper nach oben über die rechte Schulter geführt, Rumpf nach rechts gedreht.'},
    'Arme bleiben gestreckt; danach Seite wechseln.'), cam=FRONT, anchor=ROOT0)

# Isometrisches Brustpressen: Handflächen vor der Brust gegeneinander, Arme 90 Grad gebeugt
_c0 = sq(*SQ_TOP, load=lambda p, an, near: B.arms_c(p, an, (0.3, -0.12, 0.0), (0, -0.3, 1), hand=(1, 0.0, -0.25), near=near))
_c1 = sq(*SQ_TOP, load=lambda p, an, near: B.arms_c(p, an, (0.3, -0.12, -0.012), (0, -0.25, 1), hand=(1, 0.0, -0.35), near=near))
mv('m-chest-squeeze', {'A': _c0, 'B': dict(_c1, **{'clavL': [0, 0, -6], 'clavR': [0, 0, -6]})}, [['A', 'B', 18], ['B', 'B', 84], ['B', 'A', 24], ['A', 'A', 8]],
   ('Aufrecht stehend (oder sitzend), Arme 90 Grad gebeugt, Handflächen vor der Brust aneinander, Finger zeigen nach vorn.',
    {'A': 'Hände liegen locker aneinander.', 'B': 'Hände drücken langsam zunehmend gegeneinander, die Brust spannt an; gehalten.'},
    'Keine sichtbare Bewegung: die Spannung steigt langsam und wird langsam gelöst; ruhig weiteratmen.'), cam=FRONT, anchor=ROOT0)


# ---------------------------------------------------------------------------------------------------------------
# Medizinballwürfe: Ball folgt dem Punkt 'ball' (in jeder Pose gesetzt; nach dem Loslassen frei im Raum)
import rumpf as R  # noqa: E402

BALL = [{'t': 'ball', 'r': 0.12, 'pt': 'ball'}]
MBX = {'medicine_ball': BALL}


def ball_in(p, an=ROOT0, at=None):
    g = at or hands_at(p, an)
    return dict(p, ballx=g[0], bally=g[1], ballz=g[2])


def st(hip_y, hip_z, lean, hl, hr=None, arm_pole=(0.4, 0.3, -0.6), foot=None, near=None, x=0.15, back=None, head=None, ly=0.0):
    """Schulterbreiter Stand, Hände an Weltpunkten."""
    return fixed((0.0, hip_y, hip_z), lean, (x, ly, ZS if foot is None else ZT), None, hl, hr or (-hl[0], hl[1], hl[2]),
                 pole=B.knees(10), foot=foot or B.stance(x, 10)[1], arm_pole=arm_pole, near=near, back=back, head=head)


# Überkopfwurf im Stand: Ball tief hinter den Kopf, Knie leicht gebeugt, zurückgelehnt; kraftvoll nach vorn werfen
def oh_throw():
    a = st(0.0, 0.9, 2, (0.12, -0.25, 1.2), arm_pole=(0.5, 0.3, -0.6))
    b = st(-0.04, 0.84, -14, (0.08, 0.2, 1.72), arm_pole=(0.4, -0.2, 0.9), near=a)
    c = st(0.06, 0.86, 28, (0.07, -0.55, 1.35), arm_pole=(0.4, 0.3, 0.2), near=b)
    P_ = {'A': ball_in(a), 'B': ball_in(b), 'C': dict(c, ballx=0.0, bally=-1.6, ballz=1.6), 'D': dict(c, ballx=0.0, bally=-1.2, ballz=1.5)}
    P_['R'] = ball_in(st(0.0, 0.88, 6, (0.11, -0.5, 1.28), arm_pole=(0.5, 0.3, -0.4), near=a))
    return P_


OH = oh_throw()
OH_SEQ = [['A', 'B', 12], ['B', 'B', 3], ['B', 'C', 6], ['C', 'D', 6], ['D', 'R', 8], ['R', 'A', 5]] * 3
OH_TXT = {'A': 'Aufrecht, Ball mit beiden Händen vor der Brust.', 'B': 'Ball mit beiden Händen tief hinter den Kopf geführt, Knie leicht gebeugt, Oberkörper zurückgelehnt.',
          'C': 'Ball kraftvoll nach vorn geworfen: Hüfte gebeugt, Arme gestreckt nach vorn; der Ball fliegt zur Wand bzw. zum Partner.',
          'D': 'Ball prallt von der Wand zurück.', 'R': 'Ball mit beiden Händen vor dem Körper aufgefangen.'}
mv('m-overhead-throw', OH, OH_SEQ,
   ('Schulterbreit stehend, Medizinball mit beiden Händen, Blick zur Wand bzw. zum Partner.', OH_TXT,
    'Der ganze Körper arbeitet mit; Arme bleiben beim Wurf fast gestreckt.'), cam=SIDE_WIDE, anchor=ROOT0, hold='both', extra={'equip': MBX})


# Würfe aus der Rückenlage (Knie gebeugt)
def sup_ball(p, at=None):
    return ball_in(p, R.SUP_AN, at)


def sup_throw(one=False):
    sides = 'L' if one else 'LR'
    def arm(v):
        return A('LR', v) if not one else merge(A('L', v), A('R', [0, -20]))
    a = R.sup(R.FLAT, R.KNEES, arm([180, -6]))
    b = R.sup(R.SIT34, R.KNEES, arm([150, -4]))
    c = R.sup(R.SITUP, R.KNEES, arm([25, -4]))
    def at_hand(p):
        if not one:
            return sup_ball(p)
        h, e = fk(p, R.SUP_AN)['handL']
        return dict(p, ballx=h[0] + (e[0] - h[0]) * 0.6, bally=h[1] + (e[1] - h[1]) * 0.6, ballz=h[2] + (e[2] - h[2]) * 0.6)
    return {'A': at_hand(a), 'B': at_hand(b), 'C': dict(c, ballx=0.0, bally=-1.7, ballz=1.2), 'D': dict(c, ballx=0.0, bally=-2.4, ballz=0.4),
            }, sides


for _mid, _one in (('m-supine-overhead-throw', False), ('m-supine-overhead-throw-one', True)):
    _p, _s = sup_throw(_one)
    _ar = 'den gestreckten linken Arm' if _one else 'beide gestreckten Arme'
    R.M.pop(_mid, None)
    mv(_mid, _p, [['A', 'B', 7], ['B', 'C', 5], ['C', 'D', 8], ['D', 'A', 18]] * 3,
       ('Rückenlage, Knie gebeugt, Füße flach am Boden, Medizinball ' + ('in der linken Hand' if _one else 'mit beiden Händen') + ', Arm' + ('' if _one else 'e') + ' gestreckt hinter dem Kopf am Boden.',
        {'A': 'Ball liegt mit gestreckt' + ('em Arm' if _one else 'en Armen') + ' hinter dem Kopf.',
         'B': 'Bewegung beginnt in der Schulter: ' + _ar + ' führen den Ball über den Kopf nach vorn, der Oberkörper rollt sich auf.',
         'C': 'Ball beim Aufsitzen direkt nach vorn losgelassen, Oberkörper aufrecht, Arm' + ('' if _one else 'e') + ' zeigen nach vorn.',
         'D': 'Ball fliegt weit nach vorn zum Partner bzw. an die Wand; danach wieder ablegen.'},
        'Füße bleiben am Boden; der Wurf geht gerade nach vorn.', R.LIEGT), cam=R.SUP_CAM, anchor=R.SUP_AN, ground='floor', hold='both', extra={'equip': MBX})


def sup_chest():
    a = R.sup(R.FLAT, R.KNEES, armsf=R.AT_CHEST)
    u = R.sup(R.FLAT, R.KNEES, R.ARMS_UP)
    ga, gu = hands_at(a, R.SUP_AN), hands_at(u, R.SUP_AN)
    return {'A': ball_in(a, R.SUP_AN), 'U': ball_in(u, R.SUP_AN), 'T': dict(u, ballx=gu[0], bally=gu[1], ballz=gu[2] + 0.75),
            'C': ball_in(u, R.SUP_AN), 'A2': ball_in(a, R.SUP_AN)}


mv('m-supine-chest-throw', sup_chest(), [['A', 'U', 5], ['U', 'T', 10], ['T', 'C', 10], ['C', 'A', 8], ['A', 'A', 3]] * 3,
   ('Rückenlage, Knie gebeugt, Füße flach, Medizinball auf der Brust, beide Hände von unten am Ball.',
    {'A': 'Ball liegt an der Brust.', 'U': 'Arme explosiv gestreckt, Ball senkrecht nach oben geworfen.', 'T': 'Ball fliegt so hoch wie möglich über der Brust.',
     'C': 'Ball mit beiden Händen über der Brust aufgefangen.', 'A2': 'Ball zurück an die Brust.'},
    'Rücken und Füße bleiben am Boden; nur die Arme stoßen.', R.LIEGT), cam=R.SUP_CAM, anchor=R.SUP_AN, ground='floor', hold='both', extra={'equip': MBX})


def chest_c(f, u, s=0.1, pole=(0.0, -0.4, 1.0)):
    """Hände seitlich am Ball im Brustrahmen (front, up, side)."""
    return lambda p, an, near=None: B.arms_c(p, an, (f, u, s), pole, hand=(0.3, 0, -1), near=near)


def stc(hip_y, hip_z, lean, arms, x=0.15, ly=0.0, ry=None, foot=None, near=None, head=None, twist=0, pole=None):
    """Stand mit Armen im Brustrahmen; ly/ry: Füße vor (−) bzw. hinter (+)."""
    p, an = B.body((0.0, hip_y, hip_z), lean, head=head, twist=twist)
    ry = ly if ry is None else ry
    p = B.feet(p, an, (x, ly, ZS), r=(-x, ry, ZS), pole=pole or B.knees(10), foot=foot or B.stance(x, 10)[1])
    p = arms(p, an, near=near)
    return dict(p, **B._shift(an))


# Brustpass im Stand: Ball am Rumpf, an die Brust ziehen, mit gestreckten Armen wegstoßen, zurückkommenden Ball fangen
def chest_pass():
    a = stc(0.0, 0.88, 4, chest_c(0.22, -0.32, 0.12))
    b = stc(0.0, 0.88, 4, chest_c(0.2, -0.02, 0.11), near=a)
    c = stc(0.0, 0.86, 10, chest_c(0.56, 0.02, 0.1, pole=(0, -0.2, 1)), near=b)
    r = stc(0.0, 0.87, 6, chest_c(0.42, 0.0, 0.11, pole=(0, -0.2, 1)), near=b)
    return {'A': ball_in(a), 'B': ball_in(b), 'C': ball_in(c), 'D': dict(c, ballx=0.0, bally=-1.9, ballz=1.32), 'R': ball_in(r)}


CP = chest_pass()
mv('m-chest-pass', CP, [['A', 'B', 8], ['B', 'C', 5], ['C', 'D', 8], ['D', 'R', 8], ['R', 'B', 5], ['B', 'C', 5], ['C', 'D', 8], ['D', 'R', 8], ['R', 'A', 8]] * 2,
   ('Schulterbreit stehend, dem Partner bzw. der Wand zugewandt, Medizinball mit beiden Händen vor dem Rumpf.',
    {'A': 'Ball mit beiden Händen vor dem Bauch.', 'B': 'Ball an die Brust gezogen, Ellbogen gebeugt.', 'C': 'Arme explosiv gestreckt, Ball auf Brusthöhe nach vorn gestoßen.',
     'D': 'Ball fliegt zum Partner bzw. zur Wand.', 'R': 'Zurückkommenden Ball mit beiden Händen auf Brusthöhe gefangen.'},
    'Ellbogen zeigen schräg nach außen; der Stoß geht gerade nach vorn.'), cam=SIDE_WIDE, anchor=ROOT0, hold='both', extra={'equip': MBX})


# Brustpass kniend: aufrechter Kniestand, Ball an der Brust; Hüfte explodiert nach vorn, Ball weg, mit den Händen abfangen
def kneel_push():
    a = B.kneel(0, 0, chest_c(0.2, -0.02, 0.11))
    c = B.kneel(-28, 34, chest_c(0.56, 0.06, 0.1, pole=(0, -0.2, 1)), near=a)
    f = B.kneel(-62, 66, lambda p, an, near=None: B.hands_w(p, an, (0.17, -0.98, 0.072), (0.6, 0.3, 0.2), near=near), near=c)
    return {'A': ball_in(a), 'C': ball_in(c), 'D': dict(c, ballx=0.0, bally=-2.0, ballz=0.9), 'F': dict(f, ballx=0.0, bally=-2.6, ballz=0.12)}


KP = kneel_push()
mv('m-kneel-chest-push', KP, [['A', 'C', 6], ['C', 'D', 6], ['D', 'F', 8], ['F', 'F', 4], ['F', 'A', 12], ['A', 'A', 6]] * 3,
   ('Aufrechter Kniestand, Wand bzw. Partner vor sich, Medizinball mit beiden Händen fest an der Brust.',
    {'A': 'Aufrecht kniend, Ball an der Brust.', 'C': 'Hüfte explodiert nach vorn oben, Arme strecken sich, Ball wird so weit wie möglich nach vorn gestoßen.',
     'D': 'Ball fliegt nach vorn, der Körper fällt hinterher.', 'F': 'Nach vorn gefallen und mit beiden Händen am Boden abgefangen (kniender Liegestütz).'},
    'Knie bleiben am Boden; danach sofort wieder aufrichten.', 'Knie und Unterschenkel liegen am Boden; nichts sinkt ein.'),
   cam=SIDE_WIDE, anchor=ROOT0, ground='floor', hold='both', extra={'equip': MBX})


# Brustpass aus dem Dreipunktstand bzw. aus dem Athletikstand mit Antritt (Schritte am Platz gezeigt)
def push_run():
    tri = fixed((0.0, 0.18, 0.62), 62, (0.15, -0.12, ZS), (-0.15, 0.22, ZT), (0.1, -0.62, 0.3), (-0.16, -0.5, 0.072),
                pole=B.knees(8), foot=B.stance(0.15, 8)[1], footr=TOE, arm_pole=(0.4, 0.4, 0.2))
    ath = fixed((0.0, 0.16, 0.7), 48, (0.15, 0.0, ZS), (-0.15, 0.0, ZS), (0.1, -0.2, 0.42), (-0.1, -0.2, 0.42),
                pole=B.knees(10), foot=B.stance(0.15, 10)[1], arm_pole=(0.5, 0.3, 0.2))
    def stride(lead, lean, arms):
        l, r = ((0.13, -0.32, ZS), (-0.13, 0.3, ZT)) if lead == 'L' else ((0.13, 0.3, ZT), (-0.13, -0.32, ZS))
        p, an = B.body((0.0, 0.02, 0.84), lean)
        p = B.feet(p, an, l, r=r, pole=B.knees(4), foot=B.stance(0.13, 4)[1] if lead == 'L' else TOE,
                   footr=TOE if lead == 'L' else B.stance(0.13, 4)[1])
        p = arms(p, an, near=None)
        return dict(p, **B._shift(an))
    s1 = stride('L', 28, chest_c(0.2, -0.02, 0.11))
    s2 = stride('R', 30, chest_c(0.56, 0.04, 0.1, pole=(0, -0.2, 1)))
    run1 = merge(stride('L', 24, lambda p, an, near=None: p), arms_run(-40, 60))
    run2 = merge(stride('R', 24, lambda p, an, near=None: p), arms_run(60, -40))
    gone = dict(ballx=0.0, bally=-2.6, ballz=0.9)
    return {'T': ball_in(tri, at=[0.0, -0.62, 0.12]), 'A': ball_in(ath), 'S1': ball_in(s1), 'S2': ball_in(s2),
            'D': dict(s2, ballx=0.0, bally=-1.9, ballz=1.2), 'K1': dict(run1, **gone), 'K2': dict(run2, **gone)}


PR_ = push_run()
PR_TXT = {'T': 'Dreipunktstand: tief gehockt, Rücken flach, rechte Hand am Boden, Ball liegt direkt vor dem Körper.',
          'A': 'Athletikstand: Knie gebeugt, Hüfte zurück, Rücken flach, Ball vor den Beinen.',
          'S1': 'Erster Schritt (links): Ball an die Brust gezogen, beide Hände seitlich am Ball.',
          'S2': 'Zweiter Schritt (rechts): Ball explosiv mit gestreckten Armen nach vorn gestoßen.',
          'D': 'Ball fliegt weit nach vorn.', 'K1': 'Sprint: linker Fuß setzt auf, Arme schwingen gegengleich.', 'K2': 'Sprint: rechter Fuß setzt auf.'}
mv('m-chest-push-3pt', {k: PR_[k] for k in ('T', 'S1', 'S2', 'D')}, [['T', 'T', 6], ['T', 'S1', 8], ['S1', 'S2', 6], ['S2', 'D', 10], ['D', 'T', 14]] * 3,
   ('Dreipunktstand, Medizinball vor sich am Boden.', {k: PR_TXT[k] for k in ('T', 'S1', 'S2', 'D')},
    'Rücken bleibt flach; der Stoß kommt aus Beinen und Armen zugleich.'), cam=SIDE_WIDE, anchor=ROOT0, hold='both', extra={'equip': MBX})
mv('m-chest-push-run', {k: PR_[k] for k in ('A', 'S1', 'S2', 'D', 'K1', 'K2')},
   [['A', 'A', 4], ['A', 'S1', 8], ['S1', 'S2', 6], ['S2', 'D', 6], ['D', 'K1', 6], ['K1', 'K2', 7], ['K2', 'K1', 7], ['K1', 'K2', 7], ['K2', 'A', 12]] * 2,
   ('Athletikstand, Medizinball vor den Beinen.', {k: PR_TXT[k] for k in ('A', 'S1', 'S2', 'D', 'K1', 'K2')},
    'Nach dem Stoß sofort etwa 10 m lossprinten (am Platz gezeigt).', LAUF), cam=SIDE_WIDE, anchor=ROOT0, hold='both', extra={'equip': MBX})


# Rückwärtswurf bzw. Schaufelwurf: Ball zwischen den Beinen, tief, explosiv strecken, Ball über den Kopf nach hinten
def back_throw(jump):
    a = st(0.0, 0.9, 2, (0.05, -0.12, 0.66), arm_pole=(0.5, 0.3, -0.6))
    b = st(0.24, 0.6, 52, (0.05, 0.1, 0.3), arm_pole=(0.4, 0.4, 0.2), near=a)
    c = fixed((0.0, 0.04, 1.0 + (0.18 if jump else 0.0)), -12, (0.15, 0.06, ZT + (0.18 if jump else -0.017)), None,
              (0.06, 0.28, 2.0 + (0.18 if jump else 0.0)), (-0.06, 0.28, 2.0 + (0.18 if jump else 0.0)), pole=B.knees(6), foot=TOE,
              arm_pole=(0.3, -0.4, 0.4), near=b)
    g = hands_at(c)
    return {'A': ball_in(a), 'B': ball_in(b), 'C': ball_in(c), 'D': dict(c, ballx=0.0, bally=g[1] + 0.9, ballz=g[2] + 0.4),
            'E': dict(a, ballx=0.0, bally=2.6, ballz=0.4)}


for _mid, _j, _st in (('m-ball-throw-back', False, 'Stand, Partner einige Meter hinter sich, Medizinball mit gestreckten Armen vor den Beinen.'),
                      ('m-ball-scoop-throw', True, 'Halbe Hocke, Medizinball mit hängenden Armen nahe den Füßen.')):
    _p = back_throw(_j)
    mv(_mid, _p, [['A', 'B', 8], ['B', 'C', 6], ['C', 'D', 6], ['D', 'E', 10], ['E', 'A', 6]] * 3 if not _j else
       [['B', 'B', 4], ['B', 'C', 6], ['C', 'D', 6], ['D', 'E', 10], ['E', 'B', 10]] * 3,
       (_st, {'A': 'Aufrecht, Ball vor den Oberschenkeln.', 'B': 'In die Hocke gegangen, Ball tief zwischen den Beinen, Arme gestreckt, Rücken flach.',
              'C': 'Explosiv gestreckt' + (' und abgesprungen' if _j else ' bis auf die Zehen') + ': Hüfte nach vorn, gestreckte Arme schwingen über den Kopf, Ball wird losgelassen.',
              'D': 'Ball fliegt über den Kopf nach hinten.', 'E': ('Gelandet, ' if _j else '') + 'Ball liegt weit hinten (Partner rollt ihn zurück).'},
        'Arme bleiben gestreckt; die Kraft kommt aus Beinen und Hüfte.'), cam=SIDE_WIDE, anchor=ROOT0, hold='both', extra={'equip': MBX})
if True:
    M['m-ball-scoop-throw']['poses']['E'] = dict(M['m-ball-scoop-throw']['poses']['B'], ballx=0.0, bally=2.6, ballz=0.4)
    SPEC['m-ball-scoop-throw']['pose']['E'] = 'Wieder in der halben Hocke gelandet, Ball liegt weit hinten.'


# Rumpfdrehung mit Übergabe: Rücken an Rücken mit dem Partner, Ball vor dem Rumpf, ganz nach links drehen und übergeben,
# rechts herum zurückkommenden Ball annehmen
def twist_pass():
    def tw(t):
        return stc(0.0, 0.88, 4, chest_c(0.3, -0.18, 0.12), twist=t, pole=B.knees(14))
    c, l, r = tw(0), tw(75), tw(-75)
    gl, gr = hands_at(l), hands_at(r)
    return {'C': ball_in(c), 'L': ball_in(l), 'X': dict(l, ballx=gl[0], bally=0.9, ballz=gl[2]), 'Y': dict(r, ballx=gr[0], bally=0.9, ballz=gr[2]),
            'R': ball_in(r)}


mv('m-ball-twist-pass', twist_pass(), [['C', 'L', 8], ['L', 'X', 6], ['X', 'Y', 8], ['Y', 'R', 6], ['R', 'C', 8], ['C', 'C', 2]] * 3,
   ('Rücken an Rücken mit dem Partner (60–90 cm Abstand), Medizinball mit beiden Händen vor dem Rumpf.',
    {'C': 'Ball vor dem Rumpf, Blick nach vorn.', 'L': 'Hüfte geöffnet, Schultern ganz nach links gedreht (gegen den Uhrzeigersinn), Ball seitlich hinten.',
     'X': 'Ball an den Partner übergeben.', 'Y': 'Ganz nach rechts gedreht, der Partner reicht den Ball auf dieser Seite zurück.', 'R': 'Ball mit beiden Händen angenommen.'},
    'Füße bleiben stehen; Rumpf und Hüfte drehen gemeinsam.'), cam=FRONT_WIDE, anchor=ROOT0, hold='both', extra={'equip': MBX})


# ---------------------------------------------------------------------------------------------------------------
# Plyometrische Liegestütze (Hilfen aus druecken.py)
import druecken as D  # noqa: E402

PUSH_CAM = D.PUSH


def _pu(tmp, **kw):
    r = D.pushup(tmp, **kw)
    m = D.M.pop(tmp)
    return r, m


_r, _m = _pu('k-plyo-tmp', half=0.26, depths={'C': -0.10})
_c = _r['C']
M['m-plyo-pushup'] = dict(_m, seq=[['A', 'B', 14, ['V1', 'V2']], ['B', 'B', 2], ['B', 'C', 6], ['C', 'C', 2], ['C', 'B', 7, ['V2']], ['B', 'C', 6],
                                   ['C', 'A', 7], ['A', 'A', 4]] * 2)
sp('m-plyo-pushup', 'Liegestützposition auf Händen und Fußspitzen, Arme gestreckt, Hände etwa schulterbreit, Körper gerade.',
   {'A': 'Arme gestreckt, Körper eine Linie.', 'V1': 'Ellbogen beugen sich.', 'V2': 'Brust sinkt weiter.', 'B': 'Brust knapp über dem Boden.',
    'C': 'So schnell wie möglich hochgedrückt, bis die Hände vom Boden abheben.'},
   'Körper bleibt die ganze Zeit gerade; weich mit gebeugten Armen landen.', 'Fußspitzen bleiben am Boden, Hände landen wieder am Boden; nichts sinkt ein.')

# Auf Kettlebells: eine Hand am Boden, eine am Griff; tief, explosiv auf die andere Seite der Kettlebell wechseln
KB_TOP = 0.26
_y = D.grip_at(D.M['m-pushup']['poses']['A'], ['toes', [0, 0.8, 0.065]], 'L')[1]
_rl, _ml = _pu('k-kbl-tmp', hands=([0.47, _y, 0.072], [0.03, _y, KB_TOP]), depths={'C': -0.1})
_rr, _mr = _pu('k-kbr-tmp', hands=([-0.03, _y, KB_TOP], [-0.47, _y, 0.072]), depths={'C': -0.1})
_kbp = {'A': dict(_rl['A'], dz=-0.0146), 'V1': dict(_rl['V1'], dz=-0.0146), 'V2': dict(_rl['V2'], dz=-0.0146), 'B': dict(_rl['B'], dz=-0.0146), 'C': _rl['C'], 'A2': _rr['A'], 'W1': _rr['V1'], 'W2': _rr['V2'], 'B2': _rr['B'], 'C2': _rr['C']}
_kbp['X'] = {k: (_rl['C'].get(k, 0) + _rr['C'].get(k, 0)) / 2 if not isinstance(_rl['C'].get(k), list) else
             [(a + b) / 2 for a, b in zip(_rl['C'][k], _rr['C'][k])] for k in set(_rl['C']) | set(_rr['C'])}
KB_FLOOR = [{'t': 'ball', 'r': 0.105, 'loc': [0, _y, 0.105], 'color': '#3A3F4A'},
            {'t': 'line', 'from': [0.06, _y, KB_TOP - 0.045], 'to': [-0.06, _y, KB_TOP - 0.045], 'r': 0.014}]
M['m-plyo-kb-pushup'] = dict(_ml, poses=_kbp, props=KB_FLOOR,
                             seq=[['A', 'B', 12, ['V1', 'V2']], ['B', 'C', 5], ['C', 'X', 3], ['X', 'C2', 3], ['C2', 'B2', 5], ['B2', 'C2', 5], ['C2', 'X', 3],
                                  ['X', 'C', 3], ['C', 'B', 5], ['B', 'A', 8, ['V2', 'V1']]] * 2, extra_equip=True)
M['m-plyo-kb-pushup'].pop('extra_equip')
M['m-plyo-kb-pushup']['equip'] = {'kettlebell': []}
sp('m-plyo-kb-pushup', 'Kettlebell steht am Boden; Liegestützposition auf den Zehen, linke Hand am Boden, rechte Hand am Kettlebell-Griff, Arme gestreckt.',
   {'A': 'Links am Boden, rechts am Griff, Arme gestreckt.', 'V1': 'Ellbogen beugen.', 'V2': 'Tiefer.', 'B': 'So tief wie möglich, Rücken gerade.',
    'C': 'Explosiv hochgedrückt, beide Hände lösen sich.', 'X': 'In der Luft über die Kettlebell nach rechts versetzt, Hände wechseln.',
    'C2': 'Auf der anderen Seite: linke Hand greift den Griff, rechte Hand landet am Boden.', 'B2': 'Tief abgefedert auf der anderen Seite.',
    'A2': 'Arme gestreckt, links am Griff.', 'W1': 'Ellbogen beugen.', 'W2': 'Tiefer.'},
   'Rücken bleibt gerade; die Hände wechseln bei jedem Sprung die Seite.', 'Fußspitzen bleiben am Boden; nichts sinkt ein.')

# Drop Push: Hände auf zwei niedrigen Kästen (60–90 cm auseinander), abdrücken, Hände schulterbreit am Boden landen
STEP_H = 0.15
_rb, _mb = _pu('k-dropb-tmp', hands=([0.42, _y, STEP_H + 0.002], [-0.42, _y, STEP_H + 0.002]), depths={'C': -0.08})
_rf, _ = _pu('k-dropf-tmp', half=0.25)
_SH = STEP_H - 0.051  # Pose A ist um 5,1 cm gesenkt (Zehen am Boden), die Kästen entsprechend niedriger
STEPS2 = [D.bench_under(_SH, _y - 0.18, _y + 0.18, w=0.12) | {'loc': [sx * 0.44, _y, _SH / 2]} for sx in (-1, 1)]
M['m-drop-push'] = dict(_mb, props=STEPS2, poses={'A': dict(_rb['A'], dz=-0.051), 'C': dict(_rb['C'], dz=-0.02), 'L': _rf['V2'], 'F': _rf['A']},
                        seq=[['A', 'A', 4], ['A', 'C', 5], ['C', 'L', 6], ['L', 'L', 3], ['L', 'F', 8], ['F', 'F', 4], ['F', 'A', 10]] * 3)
sp('m-drop-push', 'Zwei niedrige Kästen 60–90 cm auseinander; Liegestützposition dazwischen, Hände auf den Kästen, Arme gestreckt.',
   {'A': 'Hände auf den Kästen, Körper gerade.', 'C': 'Von den Kästen abgedrückt, Hände lösen sich und wandern nach innen.',
    'L': 'Hände landen schulterbreit am Boden, Ellbogen beugen sich und fangen den Aufprall ab.', 'F': 'Arme gestreckt am Boden; danach Hände zurück auf die Kästen.'},
   'Körperspannung halten; die Landung federn die Arme ab.', 'Fußspitzen bleiben am Boden; nichts sinkt ein.')

# Erhöhter Liegestütz mit Tiefsprung: Füße auf einem 30-cm-Kasten, Hände am Boden zwischen zwei Steps; tief, abdrücken,
# Hände landen auf den Steps
_toe = (0, 0.8, 0.365)
_yi = _y - 0.06
_ri, _mi = _pu('k-incf-tmp', toe=_toe, hands=([0.22, _yi, 0.072], [-0.22, _yi, 0.072]), depths={'C': -0.08})
_rs, _ = _pu('k-incs-tmp', toe=_toe, hands=([0.42, _yi, STEP_H + 0.002], [-0.42, _yi, STEP_H + 0.002]))
INC_PROPS = [{'t': 'box', 'loc': [0, 0.95, 0.15], 'scale': [0.3, 0.25, 0.15], 'color': '#2A3142'}] + \
            [{'t': 'box', 'loc': [sx * 0.44, _yi, STEP_H / 2], 'scale': [0.1, 0.2, STEP_H / 2], 'color': '#323A4E'} for sx in (-1, 1)]
M['m-depth-pushup'] = dict(_mi, props=INC_PROPS, poses={'A': _ri['A'], 'V1': _ri['V1'], 'V2': _ri['V2'], 'B': _ri['B'], 'C': _ri['C'], 'S': _rs['V1'], 'SA': _rs['A']},
                           seq=[['A', 'B', 10, ['V1', 'V2']], ['B', 'C', 5], ['C', 'S', 5], ['S', 'S', 3], ['S', 'C', 6], ['C', 'B', 5], ['B', 'A', 8, ['V2', 'V1']]] * 2)
sp('m-depth-pushup', 'Füße auf einem etwa 30 cm hohen Kasten, zwei Steps knapp außerhalb der Schultern, Hände dazwischen am Boden (erhöhter Liegestütz).',
   {'A': 'Arme gestreckt zwischen den Steps.', 'V1': 'Ellbogen beugen.', 'V2': 'Tiefer.', 'B': 'Brust tief.', 'C': 'Explosiv abgedrückt, Hände verlassen den Boden.',
    'S': 'Hände landen auf den Steps, Ellbogen gebeugt zum Abfedern.', 'SA': 'Auf den Steps gestreckt.'},
   'Körper bleibt gerade; von den Steps wieder zurück zwischen die Steps springen.', 'Füße bleiben auf dem Kasten; nichts sinkt ein.')


# ---------------------------------------------------------------------------------------------------------------
# Ausfallschritte
def keep_foot(p, ref, s='R', an=ROOT0):
    """Pose so verschieben, dass das Sprunggelenk der Seite s wie in ref steht (nach tilt um die Hochachse)."""
    a, b = fk(ref, an)['shin' + s][1], fk(p, an)['shin' + s][1]
    return dict(p, dx=p.get('dx', 0) + a[0] - b[0], dy=p.get('dy', 0) + a[1] - b[1], dz=p.get('dz', 0) + a[2] - b[2])


def lunge3d():
    a = B.stand_at(0.0, 'hang')
    f = B.lunge(1, 'hang', off=-B.LU_B, near=a)
    s = B.lateral('B', 'hang', near=a)
    r = keep_foot(tilt(s, gz=45), s)
    return {'A': a, 'F': f, 'S': s, 'D': r}


mv('m-lunge-matrix', lunge3d(), [['A', 'F', 12], ['F', 'F', 3], ['F', 'A', 11], ['A', 'S', 12], ['S', 'S', 3], ['S', 'A', 11], ['A', 'D', 12], ['D', 'D', 3], ['D', 'A', 11], ['A', 'A', 2]],
   ('Aufrecht stehend, in jeder Hand eine leichte Kurzhantel seitlich am Körper.',
    {'A': 'Aufrecht stehend, Füße hüftbreit.', 'F': 'Ausfallschritt mit links nach vorn, tief in das linke Bein gesunken.',
     'S': 'Ausfallschritt mit links zur Seite, linkes Knie gebeugt, rechtes Bein gestreckt.',
     'D': 'Mit einer Drehung schräg nach hinten links getreten, tief in das linke Bein gesunken, rechtes Bein lang.'},
    'Jeweils über das Schrittbein zurück in den Stand drücken; danach mit dem rechten Bein.'), cam=FRONT_WIDE, anchor=ROOT0, hold='both')


# Ausfallschritt-Sprung an der Multipresse: unten in der Schrittstellung, explosiv abspringen, Beine in der Luft wechseln
def smith_split():
    l = B.lunge(1, 'back')
    r = B.lunge(1, 'back', mirror=True, near=l)
    ul = B.lunge(0.2, 'back', near=l)
    ur = B.lunge(0.2, 'back', mirror=True, near=l)
    ul['dz'] = ul.get('dz', 0) + 0.12
    ur['dz'] = ur.get('dz', 0) + 0.12
    return {'L': l, 'U': ul, 'R': r, 'V': ur}


mv('m-smith-split-jump', smith_split(), [['L', 'L', 3], ['L', 'V', 9], ['V', 'R', 9], ['R', 'R', 3], ['R', 'U', 9], ['U', 'L', 9]] * 3,
   ('An der Multipresse: Stange auf dem oberen Rücken, ausgehakt; Schrittstellung, linker Fuß vorn, rechter hinten.',
    {'L': 'Unten: linker Fuß vorn, hinteres Knie knapp über dem Boden.', 'V': 'Explosiv über die vordere Ferse abgesprungen, die Beine wechseln in der Luft.',
     'R': 'Gelandet und tief abgefedert, jetzt rechter Fuß vorn.', 'U': 'Wieder abgesprungen, Beine wechseln zurück.'},
    'Oberkörper aufrecht unter der Stange; leichter Druck auch vom hinteren Fuß.', 'Füße landen sicher am Boden; in der Luft schwebt die Figur frei.'),
   cam=B.LU_CAM, anchor=ROOT0, hold='both', props=B.SMITH, extra={'equip': B.SMITH_EQ})


# Hütchen-Drill: neben dem Hütchen, Füße hacken schnell, Knie hoch, Arme blocken; drei Runden um das Hütchen (am Platz gezeigt)
CC = {'L': knee_up('L', 55, arm=50, t=T(8, head=0)), 'R': knee_up('R', 55, arm=50, t=T(8, head=0))}
mv('m-cone-chop', CC, [['L', 'R', 4], ['R', 'L', 4]] * 16,
   ('Neben einem Hütchen stehend, ein Arm vorn, ein Arm hinten.', {'L': 'Linkes Knie hoch, rechter Arm vorn, Füße hacken schnell auf den Fußballen.', 'R': 'Rechtes Knie hoch, linker Arm vorn.'},
    'Knie hoch, sehr schnelle Fußarbeit, die Arme blocken wie beim Sprint; in kleinen Schritten um das Hütchen herum (am Platz gezeigt), nach drei Runden Pause.'),
   cam=SIDE, props=[CONE(-0.45, -0.15)])


# Armschwung-Drill im Knien: linker Fuß vorn, rechtes Knie am Boden; erst lange Pendelschwünge, dann Lauf-, dann Sprintarme
def arm_drill(fl, fr, bend):
    p = B.lunge(1.08, lambda p, an, near=None: p, lean=2)
    return merge(p, arms_run(fl, fr, bend, out=-6))


AD = {'P1': arm_drill(45, -45, 8), 'P2': arm_drill(-45, 45, 8), 'J1': arm_drill(35, -35, 90), 'J2': arm_drill(-35, 35, 90),
      'S1': arm_drill(65, -55, 85), 'S2': arm_drill(-55, 65, 85)}
mv('m-kneeling-arm-drill', AD, [['P1', 'P2', 12], ['P2', 'P1', 12]] * 2 + [['P1', 'J2', 8], ['J2', 'J1', 8], ['J1', 'J2', 8], ['J2', 'S1', 6]] + [['S1', 'S2', 5], ['S2', 'S1', 5]] * 3 + [['S1', 'P1', 10]],
   ('Halber Kniestand: linker Fuß vorn, rechtes Knie am Boden, Druck über die vordere Ferse.',
    {'P1': 'Lange, fast gestreckte Pendelschwünge: rechter Arm vorn, linker hinten.', 'P2': 'Pendel gewechselt: linker Arm vorn.',
     'J1': 'Armwinkel geschlossen (etwa 90 Grad) wie beim Joggen, rechter Arm vorn.', 'J2': 'Joggingarme, linker Arm vorn.',
     'S1': 'Sprintarme: schnell und weit, sobald die Hand die Hüfte passiert, nach vorn beschleunigt.', 'S2': 'Sprintarme gewechselt.'},
    'Oberkörper aufrecht, Gesäß und Beinrückseite angespannt; danach Knie wechseln.', 'Vorderer Fuß und hinteres Knie am Boden; nichts sinkt ein.'),
   cam=SIDE, anchor=ROOT0, ground='floor')


# ---------------------------------------------------------------------------------------------------------------
# Tragen (Gehen am Platz, Last in den Händen bzw. auf den Schultern)
CARRY_TXT = {'C1': 'Linker Fuß vorn aufgesetzt, rechtes Bein hinten.', 'P1': 'Linkes Bein trägt, das rechte schwingt nach vorn.',
             'C2': 'Rechter Fuß vorn aufgesetzt, linkes Bein hinten.', 'P2': 'Rechtes Bein trägt, das linke schwingt nach vorn.'}
ARM_KEYS = ('upperarmL', 'forearmL', 'handL', 'upperarmR', 'forearmR', 'handR', 'clavL', 'clavR')


def carry_walk(load, keep=None, short=True):
    """Gehzyklus am Platz mit Last: load wie B.carry; keep: Seite, deren Arm frei mitschwingt."""
    g = gait('walk')
    out = {}
    prev = None
    for k in G4:
        p = dict(g[k])
        if short:   # kürzere, ruhige Schritte
            for b in ('thighL', 'thighR', 'shinL', 'shinR'):
                v = p.get(b)
                if isinstance(v, list):
                    p[b] = [v[0] * 0.7] + v[1:]
        q = B.carry(load)(p, ANK, near=prev) if isinstance(load, str) else load(p, ANK, prev)
        if keep:
            for b in ARM_KEYS:
                if b.endswith(keep) and b in g[k]:
                    q[b] = g[k][b]
        out[k] = q
        prev = q
    return out


def carry_mv(mid, load, start, ruhig, hold='both', keep=None, props=None, extra=None, cam=SIDE):
    mv(mid, carry_walk(load, keep), cycle(G4, 10, 3), (start, CARRY_TXT, ruhig, LAUF.replace(', außer in der Flugphase des Laufens', '')),
       cam=cam, ground='floor', hold=hold, props=props, extra=extra)


carry_mv('m-farmers-walk', 'hang', 'Aufrecht stehend, in jeder Hand ein schweres Gewicht seitlich neben dem Körper, Arme gestreckt.',
         'Schultern unten und hinten, Rumpf fest, Arme bleiben gestreckt; zügig mit kurzen Schritten gehen.')
carry_mv('m-suitcase-carry', 'hang', 'Aufrecht stehend, eine schwere Kurzhantel nur in der linken Hand neben dem Körper.',
         'Nicht zur Seite der Hantel kippen, Schultern waagrecht, der freie Arm schwingt locker; danach Hand wechseln.', hold='L', keep='R', cam=FRONT)
carry_mv('m-front-rack-walk', 'db_sh', 'Zwei Kettlebells in der Front-Rack-Position: Griffe vor der Brust, Kugeln außen auf den Unterarmen, Ellbogen nah am Körper.',
         'Aufrecht mit ruhigen, kurzen Schritten; Rumpf fest, Ellbogen bleiben am Körper.')
carry_mv('m-overhead-carry-one', lambda p, an, near=None: merge(p, A('L', [178, -6], [178, -6]), A('R', [0, -14], [10, -14])), 'Eine Kurzhantel mit der linken Hand gestreckt über dem Kopf, Arm senkrecht, Handgelenk gerade, rechte Hand seitlich.',
         'Nicht zur Seite kippen, Arm bleibt senkrecht über der Schulter; danach Arm wechseln.', hold='L', cam=FRONT)
carry_mv('m-sandbag-carry', 'cross', 'Sandsack vom Boden aufgenommen und mit beiden Armen fest vor der Brust umarmt (Bear Hug).',
         'Aufrecht mit kurzen Schritten; der Rumpf bleibt fest und kippt nicht nach hinten.', hold='none',
         extra={'equip': {'strongman_implement': [{'t': 'ball', 'r': 0.2, 'at': 'chest', 'off': [0, -0.24, -0.12], 'color': '#5A4A35'}]}})
YOKE = [{'t': 'line', 'from': {'at': 'handL', 'off': [0.42, 0.0, 0.0]}, 'to': {'at': 'handR', 'off': [-0.42, 0.0, 0.0]}, 'r': 0.03}] + \
       [{'t': 'line', 'from': {'at': h, 'off': [sx * 0.42, 0.0, 0.0]}, 'to': {'at': h, 'off': [sx * 0.42, 0.0, -1.38]}, 'r': 0.03} for h, sx in (('handL', 1), ('handR', -1))] + \
       [{'t': 'line', 'from': {'at': h, 'off': [sx * 0.42, 0.0, -1.38]}, 'to': {'at': h, 'off': [sx * 0.42, 0.0, -1.0]}, 'r': 0.09} for h, sx in (('handL', 1), ('handR', -1))]
carry_mv('m-yoke-walk', 'back', 'Joch quer auf dem oberen Rücken, Hände an der Querstange bzw. den Seitenpfosten, Blick nach vorn, Rücken gestreckt.',
         'Aus den Fersen angehoben, dann so schnell wie möglich mit kurzen, schnellen Schritten gehen; das Joch bleibt ruhig.',
         extra={'equip': {'strongman_implement': YOKE}}, cam=FRONT_WIDE)
RICKSHAW = [{'t': 'line', 'from': {'at': h, 'off': [0.0, -0.45, 0.0]}, 'to': {'at': h, 'off': [0.0, 0.9, 0.0]}, 'r': 0.022} for h in ('handL', 'handR')] + \
           [{'t': 'line', 'from': {'at': h, 'off': [0.0, 0.9, 0.0]}, 'to': {'at': h, 'off': [0.0, 1.05, -0.55]}, 'r': 0.03} for h in ('handL', 'handR')]
carry_mv('m-rickshaw-carry', 'hang', 'In der Mitte des Rahmens stehend, Griffe seitlich in den Händen, Arme gestreckt; Rahmen aus den Fersen angehoben.',
         'Brust hoch, Kopf nach vorn, Rücken gerade; zügig mit schnellen, kontrollierten Schritten gehen, am Ende den Rahmen absetzen.',
         extra={'equip': {'other': RICKSHAW}})


# Atlas-Stein (bzw. Atlas-Trainer): Stein zwischen den Füßen umarmen, über die Knie ziehen, auf den Oberschenkeln ablegen,
# hoch an die Brust umgreifen und aufrichten
STONE_R = 0.2
STONE = [{'t': 'ball', 'r': STONE_R, 'pt': 'stone', 'color': '#5C5F66'}]


def wpt(p, name, xyz):
    return dict(p, **{name + 'x': xyz[0], name + 'y': xyz[1], name + 'z': xyz[2]})


def atlas():
    s0, s1, s2, s3 = (0.0, -0.08, STONE_R), (0.0, -0.2, 0.62), (0.0, -0.3, 1.0), (0.0, -0.32, 1.16)
    a = fixed((0.0, 0.3, 0.6), 72, (0.27, 0.0, ZS), None, (0.2, -0.06, 0.12), (-0.2, -0.06, 0.12), pole=B.knees(22),
              foot=B.stance(0.27, 20)[1], arm_pole=(0.6, 0.2, 0.2))
    b = fixed((0.0, 0.34, 0.5), 42, (0.27, 0.0, ZS), None, (0.2, -0.2, 0.58), (-0.2, -0.2, 0.58), pole=B.knees(22),
              foot=B.stance(0.27, 20)[1], arm_pole=(0.6, 0.0, -0.3), near=a)
    c = fixed((0.0, 0.26, 0.56), 22, (0.27, 0.0, ZS), None, (0.12, -0.26, 1.16), (-0.12, -0.26, 1.16), pole=B.knees(22),
              foot=B.stance(0.27, 20)[1], arm_pole=(0.6, 0.0, -0.4), near=b)
    d = fixed((0.0, 0.04, 0.9), -6, (0.27, 0.0, ZS), None, (0.11, -0.3, 1.3), (-0.11, -0.3, 1.3), pole=B.knees(12),
              foot=B.stance(0.27, 20)[1], arm_pole=(0.6, 0.0, -0.4), near=c)
    return {'A': wpt(a, 'stone', s0), 'B': wpt(b, 'stone', s1), 'C': wpt(c, 'stone', s2), 'D': wpt(d, 'stone', s3)}


mv('m-atlas-stone', atlas(), [['A', 'A', 4], ['A', 'B', 12], ['B', 'B', 4], ['B', 'C', 10], ['C', 'D', 12], ['D', 'D', 6], ['D', 'B', 12], ['B', 'A', 8], ['A', 'A', 4]] * 2,
   ('Breit stehend, Atlas-Stein (bzw. beladener Atlas-Trainer) zwischen den Füßen.',
    {'A': 'Aus der Hüfte gebeugt, Arme umschließen den Stein von der Seite, Finger möglichst darunter.',
     'B': 'Stein über die Knie gezogen und auf den Oberschenkeln abgelegt, Gesäß nach hinten gesetzt.',
     'C': 'Tief sitzend den Stein hoch an die Brust gezogen, Hände greifen über den Stein.',
     'D': 'Über Hüfte und Knie aufgerichtet, Stein so hoch wie möglich an der Brust; danach kontrolliert ablegen.'},
    'Stein bleibt eng am Körper; Kraft aus dem hinteren Teil der Füße.'), cam=SIDE, anchor=ROOT0, hold='none',
   extra={'equip': {'strongman_implement': STONE}})


# Fässer laden: Fass am Boden fassen, vor die Brust heben, schnell zur Plattform gehen und hoch aufladen
KEG = [{'t': 'ball', 'r': 0.2, 'pt': 'keg', 'color': '#8C96A6'}, {'t': 'box', 'loc': [0, -0.98, 0.6], 'scale': [0.3, 0.2, 0.6], 'color': '#2A3142'}]


def keg_load():
    a = fixed((0.0, 0.32, 0.66), 64, (0.2, 0.25, ZS), None, (0.18, -0.15, 0.22), (-0.18, -0.12, 0.22), pole=B.knees(18),
              foot=B.stance(0.2, 15)[1], arm_pole=(0.6, 0.2, 0.2))
    b = fixed((0.0, 0.2, 0.86), 4, (0.16, 0.2, ZS), None, (0.17, -0.12, 1.12), (-0.17, -0.12, 1.12), pole=B.knees(10),
              foot=B.stance(0.16, 10)[1], arm_pole=(0.6, 0.2, -0.5), near=a)
    w1 = fixed((0.0, 0.05, 0.86), 6, (0.13, -0.15, ZS), (-0.13, 0.28, ZT), (0.17, -0.27, 1.12), (-0.17, -0.27, 1.12), pole=B.knees(6),
               foot=B.stance(0.13, 6)[1], footr=TOE, arm_pole=(0.6, 0.2, -0.5), near=b)
    w2 = fixed((0.0, -0.1, 0.86), 6, (0.13, 0.15, ZT), (-0.13, -0.3, ZS), (0.17, -0.42, 1.12), (-0.17, -0.42, 1.12), pole=B.knees(6),
               foot=TOE, footr=B.stance(0.13, 6)[1], arm_pole=(0.6, 0.2, -0.5), near=w1)
    l = fixed((0.0, -0.12, 1.0), -4, (0.13, -0.08, ZT - 0.017), (-0.13, -0.08, ZT - 0.017), (0.17, -0.68, 1.42), (-0.17, -0.68, 1.42), pole=B.knees(6),
              foot=TOE, arm_pole=(0.6, 0.4, -0.5), near=w2)
    def k(p, dx=0.0, dy=-0.14, dz=0.0):
        g = hands_at(p, ROOT0)
        return wpt(p, 'keg', (g[0] + dx, g[1] + dy, g[2] + dz))
    return {'A': wpt(a, 'keg', (0.0, -0.13, 0.2)), 'B': k(b), 'W1': k(w1), 'W2': k(w2), 'L': wpt(l, 'keg', (0.0, -0.88, 1.4)),
            'R': wpt(b, 'keg', (0.0, -0.9, 1.4))}


mv('m-keg-load', keg_load(), [['A', 'A', 6], ['A', 'B', 14], ['B', 'W1', 8], ['W1', 'W2', 8], ['W2', 'L', 10], ['L', 'L', 8], ['L', 'R', 12], ['R', 'R', 10]] * 1 + [['R', 'A', 1]],
   ('Fass liegt einige Meter vor der Ladeplattform am Boden.',
    {'A': 'Fass am Boden: nahen Griff gefasst, Fass auf die Seite gekippt, andere Hand an der Unterkante.',
     'B': 'Fass vor die Brust gehoben (nicht auf die Schulter), fest gehalten.', 'W1': 'Schnelle Schritte zur Plattform, linker Fuß vorn.',
     'W2': 'Nächster Schritt, rechter Fuß vorn.', 'L': 'An der Plattform: Hüfte, Knie und Sprunggelenke explosiv gestreckt, Fass so hoch wie möglich aufgeladen.',
     'R': 'Fass liegt auf der Plattform; zurück zum nächsten Fass.'},
    'Fass fest am Körper halten; die Strecke (am Platz gezeigt) so schnell wie möglich gehen.'), cam=LAT, anchor=ROOT0, hold='none',
   extra={'equip': {'strongman_implement': KEG}})


# Bärengang (Knie schweben wenige Zentimeter über dem Boden): diagonal rechte Hand + linker Fuß, dann linke Hand + rechter Fuß
def crawl(base, hip_dy=0.0):
    hy = grip_at(base, ROOT0, 'L')[1]

    def pose(dl, dr, lift_l=0.0, lift_r=0.0, near=None):
        """dl: Versatz (y, − = vorn) von linker Hand und rechtem Fuß; dr: von rechter Hand und linkem Fuß."""
        p = dict(base)
        p.update(reach(p, ROOT0, 'L', [0.17, hy + dl, 0.072 + lift_l], (0, 0.3, 1), hand=B.FL, near=near))
        p.update(reach(p, ROOT0, 'R', [-0.17, hy + dr, 0.072 + lift_r], (0, 0.3, 1), hand=B.FL, near=near))
        p.update(B.stand_on(p, ROOT0, 'R', [-0.14, 0.42 + dl, 0.125 + lift_l], (0, -1, -0.15), foot=B.TOE_PLANK))
        p.update(B.stand_on(p, ROOT0, 'L', [0.14, 0.42 + dr, 0.125 + lift_r], (0, -1, -0.15), foot=B.TOE_PLANK))
        return p
    x = pose(-0.1, 0.1)
    return {'X': x, 'M1': pose(0.0, 0.0, lift_r=0.07, near=x), 'Y': pose(0.1, -0.1, near=x), 'M2': pose(0.0, 0.0, lift_l=0.07, near=x)}


BEAR_TXT = {'X': 'Linke Hand und rechter Fuß vorn, Knie knapp über dem Boden.', 'M1': 'Rechte Hand und linker Fuß werden gleichzeitig angehoben und ein Stück nach vorn gesetzt.',
            'Y': 'Rechte Hand und linker Fuß vorn.', 'M2': 'Linke Hand und rechter Fuß werden nach vorn gesetzt.'}
BEAR_CAM = {'cam': [-2.8, -2.0, 1.3], 'target': [0, -0.1, 0.35], 'lens': 40}
mv('m-bear-crawl', crawl(R.bear_t()), [['X', 'Y', 14, ['M1']], ['Y', 'X', 14, ['M2']]] * 4,
   ('Vierfüßlerstand, Hände unter den Schultern, Knie unter der Hüfte, dann die Knie wenige Zentimeter vom Boden gehoben.', BEAR_TXT,
    'Rücken flach, Knie bleiben knapp über dem Boden; vorwärts krabbeln (am Platz gezeigt).', 'Hände und Fußballen am Boden, die Knie berühren ihn nicht.'),
   cam=BEAR_CAM, anchor=ROOT0)
SLED_BEHIND = [{'t': 'box', 'loc': [0, 2.3, 0.14], 'scale': [0.32, 0.45, 0.14], 'color': '#3A3F4A'},
               {'t': 'line', 'from': 'root', 'to': [0, 1.85, 0.2], 'r': 0.012}]
mv('m-bear-crawl-sled', crawl(R.bear_t(lean=78, hip=(0.0, 0.05, 0.56), feet_y=0.48)), [['X', 'Y', 12, ['M1']], ['Y', 'X', 12, ['M2']]] * 5,
   ('Gurt bzw. Gewichtsgürtel um, Kette hinten zum Schlitten, Gesicht vom Schlitten weg; Hände am Boden, Rücken flach, Knie gebeugt.',
    {k: v.replace('Knie knapp über dem Boden', 'Beine treiben kräftig') for k, v in BEAR_TXT.items()},
    'Die Beine schieben im Wechsel, die Hände halten das Gleichgewicht und ziehen mit; Rücken bleibt flach (am Platz gezeigt).',
    'Hände und Fußballen am Boden, die Knie berühren ihn nicht.'), cam=BEAR_CAM, anchor=ROOT0, props=SLED_BEHIND)


# ---------------------------------------------------------------------------------------------------------------
# Schlitten (am Platz gezeigt; der Schlitten steht fest, Seile bzw. Gurte als Linien)
SLED_COL = '#3A3F4A'


def step2(lead, hip, lean, hl=None, hr=None, arms=None, back_y=0.3, front_y=-0.15, arm_pole=(0.6, 0.3, -0.4), x=0.13, toe_back=True, near=None, head=None):
    """Schrittstellung: Fuß lead vorn flach, der andere hinten auf dem Ballen."""
    fl, fr = ((x, front_y, ZS), (-x, back_y, ZT if toe_back else ZS)) if lead == 'L' else ((x, back_y, ZT if toe_back else ZS), (-x, front_y, ZS))
    stl = B.stance(x, 12)[1]
    sr = [-stl[0], stl[1], stl[2]]
    return fixed(hip, lean, fl, fr, hl, hr, pole=B.knees(6), foot=stl if lead == 'L' else (TOE if toe_back else stl),
                 footr=(TOE if toe_back else sr) if lead == 'L' else sr, arm_pole=arm_pole, arms=arms, near=near, head=head)


def sled_box(y, uprights=False):
    out = [{'t': 'box', 'loc': [0, y, 0.12], 'scale': [0.3, 0.42, 0.12], 'color': SLED_COL}]
    if uprights:
        out += [{'t': 'box', 'loc': [sx * 0.25, y + 0.3, 0.55], 'scale': [0.03, 0.03, 0.45], 'color': SLED_COL} for sx in (-1, 1)]
    return out


# Schlitten schieben (auch Prowler-Sprint): weit nach vorn gelehnt, Arme gestreckt an den hohen Griffen, kurze schnelle Schritte
_sh = [(0.25, -0.72, 0.98), (-0.25, -0.72, 0.98)]
SP = {'L': step2('L', (0.0, 0.18, 0.8), 52, *_sh, back_y=0.5, front_y=0.0), 'R': step2('R', (0.0, 0.18, 0.8), 52, *_sh, back_y=0.5, front_y=0.0)}
SP['L2'] = step2('L', (0.0, 0.22, 0.86), 52, *_sh, back_y=0.42, front_y=0.06, near=SP['L'])
mv('m-sled-push', SP, [['L', 'R', 8], ['R', 'L', 8]] * 8,
   ('Beladener Schlitten vor sich, Hände an den Griffen, Arme gestreckt, Körper weit in den Schlitten gelehnt.',
    {'L': 'Linker Fuß vorn aufgesetzt, rechtes Bein streckt Hüfte und Knie kraftvoll.', 'R': 'Rechter Fuß vorn, linkes Bein streckt.'},
    'Arme bleiben gestreckt, Rücken gerade; mit kurzen, schnellen Schritten so schnell wie möglich schieben (am Platz gezeigt).', LAUF),
   cam=LAT, anchor=ROOT0, props=sled_box(-1.12, uprights=True))
del SP['L2']


# Seil Hand über Hand heranziehen: breit und leicht gebeugt, Gesicht zum Schlitten
def rope_pull():
    def pose(front):
        f = (0.04, -0.58, 1.05) if front == 'R' else (-0.04, -0.58, 1.05)
        b = (0.06, -0.12, 0.92) if front == 'R' else (-0.06, -0.12, 0.92)
        hr, hl = (f, (b[0] + 0.06, b[1], b[2])) if front == 'R' else ((b[0] - 0.06, b[1], b[2]), f)
        p = fixed((0.0, 0.14, 0.78), 26, (0.24, 0.0, ZS), None, hl, hr, pole=B.knees(18), foot=B.stance(0.24, 18)[1], arm_pole=(0.6, 0.2, -0.5))
        gf = grip_at(p, ROOT0, front)
        gb = grip_at(p, ROOT0, 'L' if front == 'R' else 'R')
        return dict(p, rfx=gf[0], rfy=gf[1], rfz=gf[2], rbx=gb[0], rby=gb[1], rbz=gb[2])
    return {'R': pose('R'), 'L': pose('L')}


ROPE_PULL = sled_box(-3.0) + [{'t': 'line', 'from': [0, -2.6, 0.2], 'to': 'p:rf', 'r': 0.014}, {'t': 'line', 'from': 'p:rf', 'to': 'p:rb', 'r': 0.014},
                              {'t': 'line', 'from': 'p:rb', 'to': [0.1, 0.35, 0.01], 'r': 0.014}]
mv('m-sled-rope-pull', rope_pull(), [['R', 'L', 12], ['L', 'R', 12]] * 5,
   ('Gesicht zum beladenen Schlitten, Zugseil vor dem Körper; breit und leicht gebeugt stehend.',
    {'R': 'Rechte Hand greift weit vorn ans Seil, linke Hand hat das Seil zur Brust gezogen.', 'L': 'Linke Hand greift vorn, rechte zieht zur Brust; Hand über Hand.'},
    'Rumpf bleibt fest, die Füße stehen; ziehen, bis der Schlitten ankommt.'), cam=SIDE_WIDE, anchor=ROOT0, props=ROPE_PULL)


def sled_lines(hands_to, from_hands=True):
    return [{'t': 'line', 'from': h, 'to': list(t), 'r': 0.012} for h, t in zip(('handL', 'handR'), hands_to)]


# Rückwärts ziehen: Gesicht zum Schlitten, Griffe mit gestreckten Armen, leicht gebeugt, kleine Schritte rückwärts
_fh = [(0.16, -0.45, 0.78), (-0.16, -0.45, 0.78)]
RD = {'L': step2('L', (0.0, 0.2, 0.74), 30, *_fh, front_y=0.05, back_y=0.42), 'R': step2('R', (0.0, 0.2, 0.74), 30, *_fh, front_y=0.05, back_y=0.42)}
mv('m-sled-drag-back', RD, [['L', 'R', 10], ['R', 'L', 10]] * 6,
   ('Gesicht zum Schlitten, die Griffe der Zugseile mit gestreckten Armen vor dem Körper.',
    {'L': 'Leicht gebeugt nach hinten gelehnt, der rechte Fuß setzt hinten auf dem Ballen auf, Knie arbeiten.', 'R': 'Nächster kleiner Schritt rückwärts mit links.'},
    'Arme bleiben gestreckt, Rücken gerade; mit kleinen Schritten über die Fußballen rückwärts ziehen (am Platz gezeigt).', LAUF),
   cam=LAT, anchor=ROOT0, props=sled_box(-2.6) + sled_lines([(0.12, -2.2, 0.2), (-0.12, -2.2, 0.2)]))

# Mit Gurt ziehen: in Zugrichtung gelehnt, Hüfte und Knie kraftvoll strecken
HD = {'L': step2('L', (0.0, 0.16, 0.8), 38, arms=lambda p, an: merge(p, arms_run(-30, 40, 90))),
      'R': step2('R', (0.0, 0.16, 0.8), 38, arms=lambda p, an: merge(p, arms_run(40, -30, 90)))}
mv('m-sled-drag-harness', HD, [['L', 'R', 9], ['R', 'L', 9]] * 7,
   ('Beladener Schlitten hinter sich, Zuggurt am Hüftgurt bzw. Geschirr befestigt, Gesicht vom Schlitten weg.',
    {'L': 'In Zugrichtung gelehnt, linker Fuß vorn, rechtes Bein streckt Hüfte und Knie.', 'R': 'Rechter Fuß vorn, linkes Bein streckt.'},
    'Oberkörper bleibt nach vorn gelehnt, Arme schwingen mit; Schritt für Schritt ziehen (am Platz gezeigt).', LAUF),
   cam=LAT, anchor=ROOT0, props=sled_box(2.6) + [{'t': 'line', 'from': 'root', 'to': [0, 2.2, 0.2], 'r': 0.014}])

# Ziehen mit Drücken: Gesicht vom Schlitten weg, je ein Griff in der Hand; ein Schritt, dann Hände nach vorn drücken
_ch = [(0.16, -0.18, 1.18), (-0.16, -0.18, 1.18)]
_ph = [(0.12, -0.72, 1.22), (-0.12, -0.72, 1.22)]
DP = {'S': step2('L', (0.0, 0.18, 0.8), 30, *_ch, back_y=0.5, front_y=0.0, arm_pole=(0.6, 0.6, -0.3)),
      'P': step2('L', (0.0, 0.18, 0.8), 30, *_ph, back_y=0.5, front_y=0.0, arm_pole=(0.6, 0.4, -0.3)),
      'S2': step2('R', (0.0, 0.18, 0.8), 30, *_ch, back_y=0.5, front_y=0.0, arm_pole=(0.6, 0.6, -0.3)),
      'P2': step2('R', (0.0, 0.18, 0.8), 30, *_ph, back_y=0.5, front_y=0.0, arm_pole=(0.6, 0.4, -0.3))}
mv('m-sled-drag-press', DP, [['S', 'P', 8], ['P', 'P', 3], ['P', 'S2', 12], ['S2', 'P2', 8], ['P2', 'P2', 3], ['P2', 'S', 12]] * 3,
   ('Gesicht vom Schlitten weg, in jeder Hand ein Griff der Zugseile vor der Brust.',
    {'S': 'Einen Schritt nach vorn (links), nach vorn gelehnt, Beine und Hüfte strecken.', 'P': 'Kurz anhalten und beide Hände mit gestreckten Ellbogen nach vorn drücken.',
     'S2': 'Hände zurück zur Brust, nächster Schritt mit rechts.', 'P2': 'Wieder nach vorn drücken.'},
    'Rumpf fest, nach vorn gelehnt; je Schritt ein Druck (am Platz gezeigt).', LAUF),
   cam=LAT, anchor=ROOT0, props=sled_box(2.6) + sled_lines([(0.12, 2.2, 0.2), (-0.12, 2.2, 0.2)]))


# Gesicht zum Schlitten, Seile gespannt: Reverse Flys, Rudern, Überkopf-Rückwärtsgehen
def face_sled(hl, hr=None, lean=18, hip=(0.0, 0.1, 0.84), arm_pole=(0.6, 0.3, -0.5), near=None, lead=None):
    hr = hr or (-hl[0], hl[1], hl[2])
    if lead:
        return step2(lead, hip, lean, hl, hr, front_y=0.02, back_y=0.38, arm_pole=arm_pole, near=near)
    return fixed(hip, lean, (0.15, 0.0, ZS), None, hl, hr, pole=B.knees(10), foot=B.stance(0.15, 10)[1], arm_pole=arm_pole, near=near)


FS_LINES = sled_box(-2.6) + sled_lines([(0.1, -2.2, 0.2), (-0.1, -2.2, 0.2)])
_a = face_sled((0.12, -0.5, 0.86), lean=14)
RF = {'A': _a, 'B': face_sled((0.68, -0.25, 1.28), lean=8, arm_pole=(0.0, 0.3, -1), near=_a), 'S': face_sled((0.12, -0.5, 0.86), lean=14, lead='L', near=_a)}
mv('m-sled-reverse-fly', RF, [['A', 'B', 10], ['B', 'B', 3], ['B', 'A', 10], ['A', 'A', 2]] * 3 + [['A', 'S', 8], ['S', 'A', 8]],
   ('Gesicht zum leicht beladenen Schlitten, zurückgegangen bis die Seile gespannt sind; Griffe mit gestreckten Armen auf Hüfthöhe, Knie leicht gebeugt, Brust und Kopf hoch.',
    {'A': 'Arme gestreckt vor dem Körper auf Hüfthöhe.', 'B': 'Ohne die Ellbogen zu beugen, Griffe nach oben und auseinander gezogen, Handflächen nach vorn (Außenrotation).',
     'S': 'Ein, zwei Schritte zurück, um das Seil wieder zu spannen.'},
    'Ellbogen bleiben gestreckt, Rumpf ruhig.'), cam=FRONT_WIDE, anchor=ROOT0, props=FS_LINES)
_a = face_sled((0.12, -0.55, 0.94), lean=16)
SR = {'A': _a, 'B': face_sled((0.18, -0.05, 1.0), lean=12, arm_pole=(0.4, 1, -0.3), near=_a), 'S': face_sled((0.12, -0.55, 0.94), lean=16, lead='L', near=_a)}
mv('m-sled-row', SR, [['A', 'B', 9], ['B', 'B', 3], ['B', 'A', 10], ['A', 'A', 2]] * 3 + [['A', 'S', 8], ['S', 'A', 8]],
   ('Gesicht zum beladenen Schlitten, Seile gespannt; ein Griff in jeder Hand, Arme gestreckt, Knie leicht gebeugt, Kopf und Brust hoch.',
    {'A': 'Arme gestreckt vor dem Körper.', 'B': 'Ellbogen gebeugt und nach hinten gezogen, Schulterblätter zusammen; der Schlitten kommt heran.',
     'S': 'Ein, zwei Schritte zurück, bis das Seil wieder gespannt ist.'},
    'Rücken gerade, Oberkörper bleibt ruhig.'), cam=SIDE_WIDE, anchor=ROOT0, props=FS_LINES)
_oh = [(0.12, -0.1, 2.06), (-0.12, -0.1, 2.06)]
OW = {'L': step2('L', (0.0, 0.04, 0.88), 4, *_oh, front_y=0.0, back_y=0.34, arm_pole=(0.6, 0.0, -0.6)),
      'R': step2('R', (0.0, 0.04, 0.88), 4, *_oh, front_y=0.0, back_y=0.34, arm_pole=(0.6, 0.0, -0.6))}
mv('m-sled-overhead-walk', OW, [['L', 'R', 12], ['R', 'L', 12]] * 5,
   ('Gesicht zum leicht beladenen Schlitten, Seile gespannt; Hände mit gestreckten Ellbogen direkt über dem Kopf.',
    {'L': 'Arme senkrecht über dem Kopf, rechter Fuß tritt nach hinten.', 'R': 'Nächster Schritt rückwärts mit links, Arme bleiben oben.'},
    'Ruhig rückwärts gehen, ohne ruckartige Bewegungen (am Platz gezeigt).', LAUF),
   cam=SIDE_WIDE, anchor=ROOT0, props=sled_box(-2.6) + sled_lines([(0.1, -2.2, 0.2), (-0.1, -2.2, 0.2)]))


# Trizepsstrecken über Kopf: Gesicht vom Schlitten weg, Hände zusammen über dem Kopf, Ellbogen zeigen nach oben
def oh_tri(ext):
    return step2('L', (0.0, 0.08, 0.86), 10, arms=lambda p, an: merge(p, A('LR', [170, -6], [175 if ext else 25, -6])), front_y=-0.1, back_y=0.34)


OT = {'A': oh_tri(False), 'B': oh_tri(True)}
mv('m-sled-overhead-triceps', OT, [['A', 'B', 12], ['B', 'B', 3], ['B', 'A', 12], ['A', 'A', 3]] * 3,
   ('Gesicht vom Schlitten weg, Seile gespannt; versetzter Stand, Hände zusammen über dem Kopf, Handflächen zueinander, Ellbogen gebeugt und nach oben.',
    {'A': 'Oberarme senkrecht, Hände hinter dem Kopf.', 'B': 'Ellbogen gestreckt, Arme senkrecht über dem Kopf.'},
    'Oberarme bleiben ruhig; nach dem Strecken einen Schritt vor, um das Seil wieder zu spannen.'),
   cam=SIDE_WIDE, anchor=ROOT0, props=sled_box(2.8) + sled_lines([(0.08, 2.4, 0.2), (-0.08, 2.4, 0.2)]))


# Vorschlaghammer auf einen Reifen: versetzter Stand, Hammer über die Schulter hoch, kräftig auf den Reifen schlagen
TIRE = [{'t': 'box', 'loc': [0, -0.9, 0.11], 'scale': [0.45, 0.45, 0.11], 'color': '#1E2129'}]
HAMMER = [{'t': 'line', 'from': 'p:hb', 'to': 'p:hh', 'r': 0.014}, {'t': 'ball', 'r': 0.07, 'pt': 'hh', 'color': '#6A7080'}]


def hammer(side):
    sx = 1 if side == 'L' else -1   # L: Hammer über die linke Schulter (Linkshänder-Seite)
    up = step2('L' if side == 'R' else 'R', (0.0, 0.08, 0.88), -4, (sx * 0.1, 0.08, 1.62), (sx * 0.18, 0.05, 1.42), front_y=-0.08, back_y=0.28,
               toe_back=False, arm_pole=(sx * 0.6, 0.6, -0.2))
    dn = step2('L' if side == 'R' else 'R', (0.0, 0.18, 0.74), 46, (0.02, -0.5, 0.62), (-0.02, -0.46, 0.66), front_y=-0.08, back_y=0.28,
               toe_back=False, arm_pole=(0.6, 0.2, 0.3), near=up)
    gu, gd = grip_at(up, ROOT0, 'R' if side == 'R' else 'L'), grip_at(dn, ROOT0, 'R')
    U = dict(up, hbx=gu[0] + sx * 0.02, hby=gu[1] + 0.05, hbz=gu[2] - 0.05, hhx=sx * 0.3, hhy=0.42, hhz=1.95)
    Dn = dict(dn, hbx=gd[0], hby=gd[1] + 0.06, hbz=gd[2] - 0.02, hhx=0.0, hhy=-0.92, hhz=0.29)
    return U, Dn


_ur, _dr = hammer('R')
_ul, _dl = hammer('L')
mv('m-sledgehammer', {'U': _ur, 'D': _dr, 'V': _ul, 'E': _dl}, [['D', 'U', 12], ['U', 'D', 7], ['D', 'D', 4], ['D', 'U', 12], ['U', 'D', 7], ['D', 'E', 6], ['E', 'V', 12], ['V', 'E', 7], ['E', 'E', 4], ['E', 'V', 12], ['V', 'E', 7], ['E', 'D', 6]],
   ('Etwa 60 cm vor einem Reifen in Schrittstellung, Vorschlaghammer: linke Hand unten am Stiel, rechte Hand nahe am Kopf.',
    {'U': 'Hammer über die rechte Schulter hochgeführt, die rechte Hand gleitet zum Kopf des Hammers.',
     'D': 'Mit aller Kraft auf den Reifen geschlagen, die rechte Hand gleitet zur linken herunter; den Rückprall kontrollieren.',
     'V': 'Andere Seite: Hammer über die linke Schulter hoch.', 'E': 'Auf den Reifen geschlagen.'},
    'Rumpf fest, Rücken gerade; die Kraft kommt aus Hüfte und Rumpf.'), cam=SIDE_WIDE, anchor=ROOT0, props=TIRE + HAMMER,
   extra={'equip': {'sled': [], 'other': []}})


# Power Stairs: Gerät (Kasten bzw. Reifen) mit beiden Händen breitbeinig vom Boden heben und auf die Stufe (40–45 cm) schwingen
STAIR = [{'t': 'box', 'loc': [0, -0.62, 0.21], 'scale': [0.5, 0.24, 0.21], 'color': '#2A3142'},
         {'t': 'box', 'loc': [0, -1.08, 0.42], 'scale': [0.5, 0.22, 0.42], 'color': '#323A4E'}]
IMPL = [{'t': 'line', 'from': 'p:im', 'to': 'p:ib', 'r': 0.11}, {'t': 'line', 'from': 'hands', 'to': 'p:im', 'r': 0.014}]


def power_stairs():
    a = fixed((0.0, 0.26, 0.6), 50, (0.3, 0.0, ZS), None, (0.06, -0.04, 0.42), (-0.06, -0.04, 0.42), pole=B.knees(24), foot=B.stance(0.3, 22)[1], arm_pole=(0.6, 0.3, 0.0))
    b = fixed((0.0, 0.02, 0.89), -18, (0.3, 0.0, ZS), None, (0.06, -0.22, 0.78), (-0.06, -0.22, 0.78), pole=B.knees(12), foot=B.stance(0.3, 22)[1], arm_pole=(0.6, 0.3, -0.4), near=a)
    c = fixed((0.0, 0.1, 0.86), 30, (0.3, 0.0, ZS), None, (0.06, -0.44, 0.74), (-0.06, -0.44, 0.74), pole=B.knees(14), foot=B.stance(0.3, 22)[1], arm_pole=(0.6, 0.3, 0.0), near=b)
    def im(p, top, bot):
        return dict(p, imx=top[0], imy=top[1], imz=top[2], ibx=bot[0], iby=bot[1], ibz=bot[2])
    return {'A': im(a, (0, -0.06, 0.3), (0, -0.06, 0.12)), 'B': im(b, (0, -0.3, 0.62), (0, -0.3, 0.44)),
            'C': im(c, (0, -0.62, 0.6), (0, -0.62, 0.43)), 'R': im(b, (0, -0.62, 0.6), (0, -0.62, 0.43))}


mv('m-power-stairs', power_stairs(), [['A', 'A', 5], ['A', 'B', 12], ['B', 'C', 10], ['C', 'C', 5], ['C', 'R', 10], ['R', 'R', 6], ['R', 'A', 1]] * 2,
   ('Breitbeinig über dem Gerät (Kasten bzw. Reifen mit Griff), Kopf und Brust hoch, Treppe mit 40–45 cm hohen Stufen vor sich.',
    {'A': 'Gerät mit beiden Händen gefasst, Hüfte tief, Rücken gerade.', 'B': 'Über die Fersen Knie und Hüfte gestreckt, nach hinten gelehnt, das Gerät schwingt hoch.',
     'C': 'Gerät nach vorn auf die Stufe geschwungen, die Beine helfen nach.', 'R': 'Aufgerichtet; danach zur nächsten Stufe (3–5 Wiederholungen, dann schwerer).'},
    'Rücken bleibt gerade; so schnell wie möglich.'), cam=LAT, anchor=ROOT0, props=STAIR + IMPL)


# ======================================================================================================================
# Olympisches Gewichtheben mit der Langhantel (Stange folgt der Handmitte)
# ======================================================================================================================
GC, GS = 0.26, 0.43            # halbe Griffbreite Umsetzen/Stoßen bzw. Reißen
ARM_L = 0.585


def lift(hip, lean, arms, fx=0.15, out=14, toe=False, shrug=False, near=None, head=None, back=None):
    """Stand für Gewichtheben: Füße hüftbreit (fx), arms(p, an, near) setzt die Arme; shrug zieht die Schultern hoch."""
    p, an = B.body(hip, lean, head=head, back=back)
    if shrug:
        p = merge(p, side('clav', [0, -24]))
    fz = ZT if toe else ZS
    st_ = B.stance(fx, out)[1]
    p = B.feet(p, an, (fx, 0.0, fz), r=(-fx, 0.0, fz), pole=B.knees(out), foot=TOE if toe else st_,
               footr=TOE if toe else [-st_[0], st_[1], st_[2]])
    p = arms(p, an, near)
    return dict(p, **B._shift(an))


def bar_at(y, z, half=GC, pole=(0.7, 0.2, 0.0)):
    """Hände an der Stange (Weltpunkt der Handmitte y, z)."""
    return lambda p, an, near=None: B.hands_w(p, an, [half, y, z], pole, near=near)


def rack_arms(p, an, near=None):
    return B.carry('front')(p, an, near=near)


def back_arms(half=GS):
    def f(p, an, near=None):
        sl, sr = B.shoulders(p, an)
        return B.hands_w(p, an, [half, sl[1] + 0.08, sl[2] + 0.02], (0.4, 0.4, -0.6), near=near)
    return f


def over(half=GS, fwd=0.0):
    """Stange gestreckt über dem Kopf, knapp hinter der Schulterlinie."""
    def f(p, an, near=None):
        sl, sr = B.shoulders(p, an)
        dx = half - sl[0]
        dy = 0.03 - fwd
        dz = max(0.2, (ARM_L ** 2 - dx ** 2 - dy ** 2)) ** 0.5
        return B.hands_w(p, an, [half, sl[1] + dy, sl[2] + dz - 0.015], (0.4, 0.6, -0.1), near=near)
    return f


def jerk_bar(half=GC):
    def f(p, an, near=None):
        sl, sr = B.shoulders(p, an)
        return B.hands_w(p, an, [half, sl[1] + 0.02, sl[2] + 0.3], (0.6, 0.6, -0.4), near=near)
    return f


def high_pull(half=GC):
    def f(p, an, near=None):
        sl, sr = B.shoulders(p, an)
        return B.hands_w(p, an, [half, sl[1] - 0.1, sl[2] - 0.12], (0.9, 0.3, 0.6), near=near)
    return f


def split_lift(arms, depth=0.75, mirror=False):
    return B.lunge(depth, lambda p, an, near=None: arms(p, an, near), mirror=mirror, lean=2)


def ol_poses(half=GC):
    """Grundhaltungen für Umsetzen (half=GC) bzw. Reißen (half=GS)."""
    wide = half > 0.35
    P_ = {}
    P_['FL'] = lift((0.0, 0.3, 0.6 if not wide else 0.56), 54 if not wide else 58, bar_at(-0.03, 0.225, half), out=16)
    P_['KN'] = lift((0.0, 0.32, 0.72), 50, bar_at(-0.05, 0.5, half), out=16, near=P_['FL'])
    P_['HG'] = lift((0.0, 0.2, 0.82), 26, bar_at(-0.07, 0.7 if not wide else 0.74, half), out=14, near=P_['KN'])
    P_['HB'] = lift((0.0, 0.08, 0.89), 6, bar_at(-0.07, 0.8 if not wide else 0.84, half), out=12, near=P_['HG'])
    P_['EX'] = lift((0.0, 0.02, 0.981), -8, bar_at(-0.05, 0.95 if not wide else 1.0, half), toe=True, shrug=True, out=12, near=P_['HB'])
    P_['PL'] = lift((0.0, 0.02, 0.98), -4, high_pull(half), toe=True, shrug=True, out=12, near=P_['EX'])
    P_['SH'] = lift((0.0, 0.2, 0.82), 26, bar_at(-0.07, 0.74 if not wide else 0.78, half), shrug=True, out=14, near=P_['HG'])
    if not wide:
        P_['RP'] = lift((0.0, 0.16, 0.74), 18, rack_arms, fx=0.18, out=18)
        P_['RS'] = lift((0.0, 0.18, 0.46), 22, rack_arms, fx=0.18, out=22)
        P_['RX'] = split_lift(rack_arms)
        P_['ST'] = lift((0.0, 0.02, 0.895), 2, rack_arms, out=12)
        P_['DP'] = lift((0.0, 0.05, 0.83), 2, rack_arms, out=14)
        P_['DR'] = lift((0.0, 0.02, 0.98), -2, jerk_bar(), toe=True, out=12)
    P_['OP'] = lift((0.0, 0.15, 0.75), 14, over(half), fx=0.18, out=18)
    P_['OS'] = lift((0.0, 0.15, 0.47), 26, over(half, fwd=0.02), fx=0.18, out=22)
    P_['OX'] = split_lift(over(half))
    P_['OT'] = lift((0.0, 0.02, 0.895), 2, over(half), out=12)
    return P_


OLC, OLS = ol_poses(GC), ol_poses(GS)
OL_TXT = {
    'FL': 'Startposition: Stange am Boden dicht an den Schienbeinen, Griff knapp außerhalb der Beine, Hüfte tief, Rücken gerade, Brust hoch, Schultern knapp vor der Stange.',
    'KN': 'Erster Zug: über die Fersen Knie gestreckt, Rückenwinkel bleibt gleich, Arme gestreckt, Stange über die Knie.',
    'HG': 'Stange an der Oberschenkelmitte, Oberkörper leicht nach vorn geneigt, Arme gestreckt.',
    'HB': 'Aufgerichtet, Stange vor den Oberschenkeln, Arme gestreckt.',
    'EX': 'Zweiter Zug: Hüfte, Knie und Sprunggelenke explosiv gestreckt (auf den Zehen), Schultern zu den Ohren gezogen.',
    'PL': 'Dritter Zug: Ellbogen nach oben und außen, Körper zieht sich unter die Stange.',
    'SH': 'Schultern kräftig zu den Ohren gezogen, Arme bleiben gestreckt.',
    'RP': 'Stange in der Frontposition auf den Schultern gefangen, Ellbogen hoch nach vorn, in einer kleinen Kniebeuge.',
    'RS': 'Stange in der Frontposition in der tiefen Kniebeuge gefangen, Ellbogen hoch.',
    'RX': 'Stange in der Frontposition in der Schrittstellung gefangen (linkes Bein vorn).',
    'ST': 'Aufgerichtet, Stange vorn auf den Schultern, Füße hüftbreit.',
    'DP': 'Dip: Knie kurz und gerade gebeugt, Hüfte geht nicht nach hinten, Oberkörper senkrecht.',
    'DR': 'Drive: über die Fersen explosiv gestreckt, die Stange verlässt die Schultern, Kopf aus dem Weg.',
    'OP': 'Stange mit gestreckten Armen über dem Kopf in einer kleinen Kniebeuge gefangen.',
    'OS': 'Stange mit gestreckten Armen über dem Kopf in der tiefen Kniebeuge gefangen, Oberkörper aufrecht.',
    'OX': 'Stange mit gestreckten Armen über dem Kopf in der Schrittstellung gefangen (linkes Bein vorn).',
    'OT': 'Aufgerichtet, Füße zusammengeführt, Stange mit gestreckten Armen über dem Kopf.',
    'BK': 'Stange quer auf dem oberen Rücken, breiter Reißgriff.',
    'BD': 'Kurzer Dip in den Knien, dann kräftig strecken, um die Stange zu entlasten.',
}
OL_CAM = {'cam': [-3.3, -1.9, 1.3], 'target': [0, 0, 0.9], 'lens': 44}
OL_BODEN = 'Füße am Boden (beim Strecken auf den Fußballen); nichts sinkt ein.'


def ol(mid, P_, seq, start, ruhig, props=None, extra=None, txt=None):
    used = []
    for s in seq:
        for k in [s[0], s[1]] + list(s[3] if len(s) > 3 else []):
            if k not in used:
                used.append(k)
    t = dict(OL_TXT, **(txt or {}))
    mv(mid, {k: P_[k] for k in used}, seq, (start, {k: t[k] for k in used}, ruhig, OL_BODEN), cam=OL_CAM, anchor=ROOT0, hold='both',
       props=props, extra=extra)


def blocks(z):
    h = z - 0.225
    return [{'t': 'box', 'loc': [sx * 0.86, -0.05, h / 2], 'scale': [0.12, 0.3, h / 2], 'color': '#2A3142'} for sx in (-1, 1)]


BLK = blocks(0.5)
GRIP_S = ' (breiter Reißgriff)'
_down = [['ST', 'HG', 12], ['HG', 'FL', 10], ['FL', 'FL', 4]]
ol('m-clean', OLC, [['FL', 'FL', 4], ['FL', 'KN', 12], ['KN', 'EX', 8], ['EX', 'RS', 6], ['RS', 'RS', 4], ['RS', 'ST', 14], ['ST', 'ST', 6]] + _down,
   'Langhantel am Boden dicht an den Schienbeinen, Füße hüftbreit.', 'Stange bleibt dicht am Körper; Rücken gerade, Rückenwinkel im ersten Zug gleich.')
ol('m-power-clean', OLC, [['FL', 'FL', 4], ['FL', 'KN', 12], ['KN', 'EX', 8], ['EX', 'RP', 6], ['RP', 'RP', 4], ['RP', 'ST', 10], ['ST', 'ST', 6]] + _down,
   'Langhantel am Boden dicht an den Schienbeinen, Füße hüftbreit.', 'Explosive Hüftstreckung; gefangen wird hoch, nur in einer kleinen Kniebeuge.')
ol('m-split-clean', OLC, [['FL', 'FL', 4], ['FL', 'KN', 12], ['KN', 'EX', 8], ['EX', 'RX', 6], ['RX', 'RX', 4], ['RX', 'ST', 12], ['ST', 'ST', 6]] + _down,
   'Langhantel am Boden dicht an den Schienbeinen, Griff knapp außerhalb der Beine.', 'Beim Fangen springen die Füße in die Schrittstellung; danach Füße zusammenführen.')
for _mid, _rc, _t in (('m-clean-blocks', 'RS', 'tiefen Kniebeuge'), ('m-power-clean-blocks', 'RP', 'kleinen Kniebeuge')):
    ol(_mid, OLC, [['KN', 'KN', 6], ['KN', 'EX', 8], ['EX', _rc, 6], [_rc, _rc, 4], [_rc, 'ST', 12], ['ST', 'ST', 6], ['ST', 'HG', 12], ['HG', 'KN', 10], ['KN', 'KN', 4]] * 1,
       'Langhantel liegt auf Blöcken etwa auf Kniehöhe; Griff knapp außerhalb der Beine, Hüfte tief, Schultern knapp vor der Stange.',
       'Erster Zug von den Blöcken, dann wie beim Umsetzen; gefangen in der ' + _t + '.', props=BLK,
       txt={'KN': 'Startposition: Stange auf den Blöcken, Arme gestreckt, Rücken gerade, Schultern vor der Stange.'})
ol('m-hang-clean', OLC, [['HB', 'HG', 8], ['HG', 'EX', 7], ['EX', 'RP', 6], ['RP', 'RP', 4], ['RP', 'ST', 10], ['ST', 'ST', 4], ['ST', 'HB', 10]] * 2,
   'Aufrecht, Langhantel mit Obergriff vor den Oberschenkeln (Hüfthöhe), Arme gestreckt.', 'Neutraler Rücken; die Kraft kommt aus der Hüftstreckung.',
   txt={'HG': 'Leicht vorgebeugt, Stange gleitet zur Oberschenkelmitte, Rücken neutral.'})
ol('m-hang-clean-low', OLC, [['HB', 'KN', 10], ['KN', 'EX', 8], ['EX', 'RS', 6], ['RS', 'RS', 3], ['RS', 'ST', 12], ['ST', 'ST', 4], ['ST', 'HB', 10]] * 2,
   'Schulterbreiter Obergriff, Stange hängt knapp unter den Knien, Rücken gerade, Oberkörper nach vorn geneigt.', 'Ellbogen drehen schnell nach vorn; Stange bleibt nah am Körper.',
   txt={'KN': 'Stange knapp unter den Knien, Rücken gerade, Oberkörper geneigt.'})
ol('m-hang-power-clean-smith', OLC, [['HB', 'HG', 8], ['HG', 'EX', 7], ['EX', 'RP', 6], ['RP', 'RP', 4], ['RP', 'ST', 10], ['ST', 'ST', 4], ['ST', 'HB', 10]] * 2,
   'An der Multipresse, Stange ausgehakt, Obergriff etwas weiter als schulterbreit, Arme gestreckt, Kopf und Brust hoch, Hüfte zurück.',
   'Stange läuft senkrecht in der Führung; gefangen in einer kleinen Kniebeuge.', props=B.SMITH, extra={'equip': B.SMITH_EQ})
ol('m-clean-pull', OLC, [['FL', 'FL', 4], ['FL', 'KN', 14], ['KN', 'EX', 9], ['EX', 'EX', 4], ['EX', 'HG', 12], ['HG', 'FL', 12], ['FL', 'FL', 4]] * 2,
   'Langhantel am Boden dicht an den Schienbeinen, Obergriff knapp außerhalb der Beine.', 'Arme bleiben gestreckt, Ellbogen nach außen; kein Umsetzen.')
ol('m-snatch-pull', OLS, [['FL', 'FL', 4], ['FL', 'KN', 14], ['KN', 'EX', 9], ['EX', 'EX', 4], ['EX', 'HG', 12], ['HG', 'FL', 12], ['FL', 'FL', 4]] * 2,
   'Langhantel am Boden dicht an den Schienbeinen, breiter Reißgriff.', 'Arme bleiben gestreckt; kein Reißen.')
ol('m-clean-shrug', OLC, [['HG', 'SH', 10], ['SH', 'SH', 4], ['SH', 'HG', 10], ['HG', 'HG', 4]] * 4,
   'Schulterbreiter Obergriff, Stange hängt an der Oberschenkelmitte, Rücken gerade, leicht nach vorn geneigt.', 'Nur die Schultern bewegen sich; zügig, nicht überladen.',
   txt={'HG': 'Stange an der Oberschenkelmitte, Schultern locker.'})
ol('m-snatch-shrug', OLS, [['HG', 'SH', 10], ['SH', 'SH', 4], ['SH', 'HG', 10], ['HG', 'HG', 4]] * 4,
   'Breiter Griff, Stange hängt an der Oberschenkelmitte, Rücken gerade, leicht nach vorn geneigt.', 'Nur die Schultern bewegen sich; zügig, nicht überladen.',
   txt={'HG': 'Stange an der Oberschenkelmitte, Schultern locker.'})
ol('m-clean-deadlift', OLC, [['FL', 'FL', 4], ['FL', 'KN', 16], ['KN', 'HB', 14], ['HB', 'HB', 4], ['HB', 'KN', 14], ['KN', 'FL', 12], ['FL', 'FL', 4]] * 1,
   'Langhantel dicht an den Schienbeinen, Füße unter der Hüfte, Zehen leicht nach außen, schulterbreiter Obergriff.', 'Rückenwinkel bleibt bis über die Knie gleich; Rücken in voller Streckung.')
ol('m-snatch-deadlift', OLS, [['FL', 'FL', 4], ['FL', 'KN', 16], ['KN', 'HB', 14], ['HB', 'HB', 4], ['HB', 'KN', 14], ['KN', 'FL', 12], ['FL', 'FL', 4]] * 1,
   'Langhantel am Boden, breiter Reißgriff, Füße unter der Hüfte.', 'Rückenwinkel bleibt bis über die Knie gleich, dann die Hüfte durch zur Stange schieben.')
ol('m-snatch', OLS, [['FL', 'FL', 4], ['FL', 'KN', 12], ['KN', 'EX', 8], ['EX', 'OS', 7], ['OS', 'OS', 4], ['OS', 'OT', 14], ['OT', 'OT', 6], ['OT', 'HG', 14], ['HG', 'FL', 10], ['FL', 'FL', 3]],
   'Langhantel am Boden dicht an den Schienbeinen, breiter Reißgriff.', 'Stange bleibt nah am Körper und läuft in einem Zug über den Kopf; Arme beim Fangen gestreckt.')
ol('m-power-snatch', OLS, [['FL', 'FL', 4], ['FL', 'KN', 12], ['KN', 'EX', 8], ['EX', 'OP', 7], ['OP', 'OP', 4], ['OP', 'OT', 10], ['OT', 'OT', 6], ['OT', 'HG', 14], ['HG', 'FL', 10], ['FL', 'FL', 3]],
   'Langhantel am Boden, breiter Reißgriff.', 'Wie das Reißen, aber gefangen wird hoch in einer kleinen Kniebeuge.')
ol('m-split-snatch', OLS, [['FL', 'FL', 4], ['FL', 'KN', 12], ['KN', 'EX', 8], ['EX', 'OX', 7], ['OX', 'OX', 4], ['OX', 'OT', 12], ['OT', 'OT', 6], ['OT', 'HG', 14], ['HG', 'FL', 10], ['FL', 'FL', 3]],
   'Langhantel am Boden dicht an den Schienbeinen, breiter Griff.', 'Beim Fangen springen die Füße in die Schrittstellung; dann Füße zusammenführen.')
for _mid, _rc, _t in (('m-snatch-blocks', 'OS', 'tiefen'), ('m-power-snatch-blocks', 'OP', 'kleinen')):
    ol(_mid, OLS, [['KN', 'KN', 6], ['KN', 'EX', 8], ['EX', _rc, 7], [_rc, _rc, 4], [_rc, 'OT', 12], ['OT', 'OT', 6], ['OT', 'HG', 14], ['HG', 'KN', 10], ['KN', 'KN', 4]],
       'Langhantel auf Blöcken, breiter Griff, Hüfte tief, Brust hoch, Schultern knapp vor der Stange, Ellbogen nach außen.',
       'Stange von den Blöcken in einem Zug über den Kopf; gefangen in der ' + _t + ' Kniebeuge.', props=blocks(0.5),
       txt={'KN': 'Startposition: Stange auf den Blöcken, Arme gestreckt, Rücken gerade.'})
ol('m-hang-snatch', OLS, [['HB', 'HG', 8], ['HG', 'EX', 7], ['EX', 'OS', 7], ['OS', 'OS', 4], ['OS', 'OT', 14], ['OT', 'OT', 5], ['OT', 'HB', 14], ['HB', 'HB', 3]] * 1 + [['HB', 'HG', 8], ['HG', 'EX', 7], ['EX', 'OS', 7], ['OS', 'OT', 14], ['OT', 'HB', 12]],
   'Breiter Griff, Füße unter der Hüfte, Knie leicht gebeugt, Oberkörper nach vorn geneigt, Stange an der Hüfte.',
   'Bei voller Streckung Schultern hochziehen, Ellbogen zur Seite; unter die Stange in die Kniebeuge.',
   txt={'HB': 'Stange an der Hüfte, Arme gestreckt.', 'HG': 'Knie leicht gebeugt, Oberkörper nach vorn geneigt.'})
ol('m-hang-snatch-low', OLS, [['HB', 'KN', 10], ['KN', 'EX', 8], ['EX', 'OS', 7], ['OS', 'OS', 4], ['OS', 'OT', 14], ['OT', 'OT', 5], ['OT', 'HB', 14]] * 2,
   'Breiter Griff, Stange knapp unter den Knien, Knie leicht gebeugt, Oberkörper nach vorn geneigt.', 'Stange in einem Zug über den Kopf; Arme beim Fangen gestreckt.',
   txt={'KN': 'Stange knapp unter den Knien, Rücken gerade.'})
ol('m-muscle-snatch', OLS, [['HB', 'HG', 8], ['HG', 'EX', 8], ['EX', 'PL', 6], ['PL', 'OT', 8], ['OT', 'OT', 5], ['OT', 'HB', 14], ['HB', 'HB', 4]] * 2,
   'Breiter Griff, Stange an der Oberschenkelmitte, Hüfte gesenkt, Brust hoch, Schultern knapp vor der Stange.',
   'Kein erneutes Beugen der Knie: die Stange wird mit den Armen über den Kopf weitergeführt.',
   txt={'PL': 'Ellbogen nach oben und außen, die Stange steigt dicht am Körper.', 'OT': 'Stange mit gestreckten Armen über dem Kopf, im Stand gefangen.'})

# Stoßen aus der Frontposition
JK = dict(OLC, BK=lift((0.0, 0.02, 0.895), 2, back_arms(GS), out=12), BD=lift((0.0, 0.05, 0.83), 2, back_arms(GS), out=14))
JK['OPj'] = lift((0.0, 0.12, 0.76), 6, over(GC), fx=0.18, out=18)
JK['OSj'] = lift((0.0, 0.15, 0.47), 26, over(GC, fwd=0.02), fx=0.18, out=22)
JK['OXj'] = split_lift(over(GC))
JK['OTj'] = lift((0.0, 0.02, 0.895), 2, over(GC), out=12)
JK['OXs'] = split_lift(over(GC), depth=0.35)
JTXT = {'OPj': OL_TXT['OP'], 'OSj': OL_TXT['OS'], 'OXj': OL_TXT['OX'], 'OTj': OL_TXT['OT'], 'OXs': 'Mit dem vorderen Fuß in eine kurze Schrittstellung gesprungen, Stange mit gestreckten Armen über dem Kopf.'}
_jdown = [['OTj', 'ST', 12], ['ST', 'ST', 4]]
for _mid, _rc, _st, _ru in (
        ('m-jerk', 'OPj', 'Langhantel vorn auf den Schultern (Frontposition), Ellbogen nach vorn, Füße unter der Hüfte.', 'Dip kurz und gerade; die Beine treiben die Stange hoch, nicht die Arme.'),
        ('m-power-jerk', 'OPj', 'Langhantel vorn auf den Schultern, Füße unter der Hüfte.', 'Füße landen schnell in der Fangposition; gefangen in einer kleinen Kniebeuge.'),
        ('m-split-jerk', 'OXj', 'Langhantel vorn auf den Schultern, Füße unter der Hüfte.', 'Füße springen in die Schrittstellung; danach erst vorderen, dann hinteren Fuß zurückführen.'),
        ('m-squat-jerk', 'OSj', 'Langhantel vorn auf den Schultern, Füße unter der Hüfte.', 'Unter die Stange in die tiefe Kniebeuge, Arme gestreckt; dann aufrichten.')):
    ol(_mid, JK, [['ST', 'ST', 4], ['ST', 'DP', 7], ['DP', 'DR', 5], ['DR', _rc, 6], [_rc, _rc, 4], [_rc, 'OTj', 12], ['OTj', 'OTj', 6]] + _jdown, _st, _ru, txt=JTXT)
ol('m-jerk-balance', JK, [['ST', 'ST', 4], ['ST', 'DP', 7], ['DP', 'DR', 5], ['DR', 'OXs', 6], ['OXs', 'OXs', 5], ['OXs', 'ST', 14], ['ST', 'ST', 4]] * 2,
   'Langhantel in der Frontposition, Schultern vorn, Oberkörper aufrecht, Füße leicht in Schrittstellung.',
   'Hinterer Fuß bleibt stehen und schiebt den Körper nach vorn; die Beine treiben die Stange, nicht die Arme.', txt=JTXT)
ol('m-jerk-dip-squat', JK, [['ST', 'DP', 10], ['DP', 'DP', 3], ['DP', 'ST', 8], ['ST', 'ST', 4]] * 4,
   'Langhantel in der Frontposition, Schultern vorn als Ablage, Stange berührt leicht den Hals; Füße unter der Hüfte.',
   'Oberkörper bleibt senkrecht, Knie wandern nach vorn, die Hüfte nicht nach hinten; der Dip ist nicht zu tief.',
   txt={'ST': 'Aufrecht, Stange in der Frontposition.', 'DP': 'Dip: Knie gebeugt und nach vorn, Oberkörper senkrecht.'})
ol('m-clean-jerk', JK, [['FL', 'FL', 3], ['FL', 'KN', 10], ['KN', 'EX', 7], ['EX', 'RP', 6], ['RP', 'ST', 9], ['ST', 'DP', 6], ['DP', 'DR', 5], ['DR', 'OXj', 6], ['OXj', 'OXj', 4],
                        ['OXj', 'OTj', 10], ['OTj', 'OTj', 5], ['OTj', 'ST', 10], ['ST', 'HG', 10], ['HG', 'FL', 9], ['FL', 'FL', 3]],
   'Langhantel am Boden dicht an den Schienbeinen.', 'Erst Umsetzen (kleine Kniebeuge), dann Stoßen mit kurzer Schrittstellung; Füße zum Schluss zusammenführen.', txt=JTXT)
ol('m-clean-press', JK, [['FL', 'FL', 3], ['FL', 'KN', 10], ['KN', 'EX', 7], ['EX', 'RP', 6], ['RP', 'ST', 9], ['ST', 'ST', 3], ['ST', 'OTj', 14], ['OTj', 'OTj', 4], ['OTj', 'ST', 12],
                         ['ST', 'HG', 12], ['HG', 'FL', 10], ['FL', 'FL', 3]],
   'Schulterbreiter Stand, Knie innerhalb der Arme; Langhantel dicht an den Schienbeinen, Obergriff etwas weiter als schulterbreit.',
   'Rücken flach; die Stange wird aus der Frontposition nur mit den Armen über den Kopf gedrückt.',
   txt=dict(JTXT, OTj='Stange über den Kopf gedrückt, Arme gestreckt, Beine gestreckt.'))
for _mid, _ex in (('m-snatch-balance', ''), ('m-snatch-balance-heave', '')):
    ol(_mid, dict(JK, OS=OLS['OS'], OT=OLS['OT']), [['BK', 'BK', 4], ['BK', 'BD', 7], ['BD', 'BK', 5], ['BK', 'OS', 8], ['OS', 'OS', 5], ['OS', 'OT', 14], ['OT', 'OT', 5], ['OT', 'BK', 16], ['BK', 'BK', 3]],
       'Füße wie beim Ziehen bzw. etwas breiter als hüftbreit, Zehen nach außen; Langhantel quer auf dem oberen Rücken, breiter Reißgriff.',
       'Kräftig unter die Stange treiben, Oberkörper senkrecht, Hüfte zwischen die Beine; danach aufrichten und die Stange vorsichtig absetzen.',
       txt={'OS': 'Unter die Stange getrieben: Stange mit gestreckten Armen über dem Kopf, tief in der Kniebeuge.', 'OT': 'Aufgerichtet, Stange über dem Kopf.'})


# ======================================================================================================================
# Kettlebell- und Kurzhantel-Varianten des Umsetzens, Reißens und Stoßens (eine Seite: links; doppelt: beide)
# ======================================================================================================================
def k_arm(kind, s):
    sx = 1 if s == 'L' else -1

    def f(p, an, near=None):
        if kind == 'swing':     # zwischen den Beinen nach hinten geschwungen
            return B.hands_w(p, an, [sx * 0.07, 0.2, 0.48], (sx * 0.3, -0.3, 0.4), sides=s, near=near)
        if kind == 'floor':     # Griff am Boden zwischen den Füßen
            return B.hands_w(p, an, [sx * 0.09, -0.02, 0.26], (sx * 0.5, 0.0, 0.3), sides=s, near=near)
        if kind == 'knee':      # hängt auf Kniehöhe vor dem Körper
            return B.hands_w(p, an, [sx * 0.09, -0.06, 0.56], (sx * 0.5, 0.2, 0.0), sides=s, near=near)
        if kind == 'thigh':     # hängt mit gestrecktem Arm vor dem Oberschenkel
            return B.hands_w(p, an, [sx * 0.12, -0.08, 0.72], (sx * 0.5, 0.3, -0.2), sides=s, near=near)
        if kind == 'rack':      # an der Schulter, Ellbogen unten am Körper
            return B.arms_c(p, an, (0.16, -0.1, 0.1), (0.1, -1, 0.15), sides=s, near=near)
        if kind == 'over':      # gestreckt über dem Kopf
            return merge(p, A(s, [178, -6], [178, -6]))
        if kind == 'press':     # halb gedrückt
            return merge(p, A(s, [150, -30], [175, -10]))
        if kind == 'free':      # freier Arm locker seitlich
            return merge(p, A(s, [8, -22], [20, -22]))
        if kind == 'side':      # freier Arm zur Seite (Gleichgewicht)
            return merge(p, A(s, [40, -60], [50, -60]))
        raise ValueError(kind)
    return f


def k_arms(l, r):
    def f(p, an, near=None):
        return k_arm(r, 'R')(k_arm(l, 'L')(p, an, near), an, near)
    return f


def kpose(k, arms):
    """Körperhaltungen für Kettlebell- und Kurzhantelübungen."""
    if k == 'G':
        return lift((0.0, 0.28, 0.56), 50, arms, fx=0.18, out=18)
    if k == 'H':
        return lift((0.0, 0.3, 0.7), 56, arms, fx=0.18, out=16)
    if k == 'K':
        return lift((0.0, 0.2, 0.78), 32, arms, fx=0.18, out=14)
    if k == 'E':
        return lift((0.0, 0.02, 0.97), -6, arms, fx=0.18, out=12, toe=True)
    if k == 'Q':
        return lift((0.0, 0.12, 0.76), 8, arms, fx=0.2, out=18)
    if k == 'D':
        return lift((0.0, 0.05, 0.83), 2, arms, fx=0.18, out=14)
    if k == 'S':
        return lift((0.0, 0.18, 0.48), 22, arms, fx=0.2, out=22)
    if k == 'J':
        return split_lift(arms)
    return lift((0.0, 0.02, 0.895), 2, arms, fx=0.18, out=12)    # 'T': Stand


KB_TXT = {
    'G': 'Hüfte nach hinten, Knie gebeugt, Blick nach vorn: Griff der Kettlebell zwischen den Füßen gefasst.',
    'H': 'Kettlebell kräftig zwischen den Beinen nach hinten geschwungen, Rücken gerade.',
    'K': 'Leicht gebeugt, die Kettlebell hängt mit gestrecktem Arm vor den Knien.',
    'E': 'Beine und Hüfte explosiv gestreckt, die Kettlebell steigt dicht am Körper.',
    'R': 'Kettlebell in der Rack-Position an der Schulter: Handgelenk gedreht, Handfläche nach vorn, die Kugel liegt außen auf dem Unterarm, Ellbogen am Körper.',
    'D': 'Dip: Knie kurz gebeugt, Oberkörper aufrecht, Kettlebell bleibt an der Schulter.',
    'Q': 'Sofort wieder leicht in die Knie unter die Kettlebell, Arm gestreckt über dem Kopf.',
    'O': 'Aufrecht, Arm gestreckt über dem Kopf (Lockout).',
    'J': 'In einen Ausfallschritt gesprungen (ein Bein vorn, eines hinten), Arm gestreckt über dem Kopf.',
    'P': 'Aus der Schulter gestreckt über den Kopf gedrückt.',
}
KB_CAM = {'cam': [3.0, -2.3, 1.3], 'target': [0, 0, 0.85], 'lens': 44}   # von links vorn: die arbeitende linke Hand ist sichtbar


def kb_set(one=True, keys='GHKERDQOJP', free='free'):
    """Posen für eine (links) bzw. zwei Kettlebells."""
    r = lambda k: (k, free) if one else (k, k)
    P_ = {}
    for k in keys:
        if k == 'G':
            P_[k] = kpose('G', k_arms(*r('floor')))
        elif k == 'H':
            P_[k] = kpose('H', k_arms(*r('swing')))
        elif k == 'K':
            P_[k] = kpose('K', k_arms(*r('knee')))
        elif k == 'E':
            P_[k] = kpose('E', k_arms(*r('thigh')))
        elif k == 'R':
            P_[k] = kpose('T', k_arms(*r('rack')))
        elif k == 'D':
            P_[k] = kpose('D', k_arms(*r('rack')))
        elif k == 'Q':
            P_[k] = kpose('Q', k_arms(*(('over', 'side') if one else ('over', 'over'))))
        elif k == 'O':
            P_[k] = kpose('T', k_arms(*(('over', 'side') if one else ('over', 'over'))))
        elif k == 'J':
            P_[k] = kpose('J', k_arms(*(('over', 'side') if one else ('over', 'over'))))
        elif k == 'P':
            P_[k] = kpose('T', k_arms(*(('over', 'free') if one else ('over', 'over'))))
    return P_


KB1, KB2 = kb_set(True), kb_set(False)


def kb(mid, two, seq, start, ruhig, txt=None, extra=None, src=None):
    P_ = src or (KB2 if two else KB1)
    used = []
    for s in seq:
        for k in (s[0], s[1]):
            if k not in used:
                used.append(k)
    t = dict(KB_TXT, **(txt or {}))
    if two:
        t = {k: v.replace('die Kettlebell', 'die Kettlebells').replace('Kettlebell ', 'Kettlebells ').replace('Arm gestreckt', 'Arme gestreckt')
             for k, v in t.items()}
    mv(mid, {k: P_[k] for k in used}, seq, (start, {k: t[k] for k in used}, ruhig, OL_BODEN), cam=KB_CAM, anchor=ROOT0,
       hold='both' if two else 'L', extra=extra)


_kc = [['G', 'G', 4], ['G', 'H', 10], ['H', 'E', 6], ['E', 'R', 6], ['R', 'R', 6], ['R', 'H', 10], ['H', 'E', 6], ['E', 'R', 6], ['R', 'R', 6], ['R', 'G', 14], ['G', 'G', 4]]
ONE = ' Danach Hand wechseln.'
kb('m-kb-clean', False, _kc, 'Kettlebell zwischen den Füßen, Füße etwas weiter als hüftbreit.',
   'Rücken gerade; die Kettlebell wickelt sich um den Unterarm, ohne gegen das Handgelenk zu schlagen.' + ONE)
kb('m-kb-clean-two', True, _kc, 'Zwei Kettlebells zwischen den Füßen, Füße etwas weiter als hüftbreit.',
   'Rücken gerade; beide Kettlebells landen gleichzeitig sanft in der Rack-Position.')
kb('m-kb-dead-clean', False, [['G', 'G', 5], ['G', 'E', 10], ['E', 'R', 6], ['R', 'R', 8], ['R', 'G', 14], ['G', 'G', 5]] * 2,
   'Kettlebell zwischen den Füßen, Hüfte nach hinten, Blick geradeaus.', 'Jede Wiederholung beginnt ruhig am Boden, ohne Schwung nach hinten.' + ONE,
   txt={'G': 'Kettlebell steht am Boden zwischen den Füßen, Griff gefasst.'})
kb('m-kb-hang-clean', False, [['K', 'K', 4], ['K', 'E', 7], ['E', 'R', 6], ['R', 'R', 6], ['R', 'K', 12]] * 3,
   'Kettlebell zwischen den Füßen aufgenommen, Hüfte zurück, Blick geradeaus; die Kettlebell hängt vor den Knien.',
   'Aus der Hängeposition ohne Bodenkontakt; die Kettlebell bleibt nah am Körper.' + ONE)
kb('m-kb-clean-bottoms-up', False, [['T', 'H', 9], ['H', 'E', 6], ['E', 'R', 7], ['R', 'R', 8], ['R', 'T', 10]] * 3 if False else
   [['K', 'H', 9], ['H', 'E', 6], ['E', 'R', 7], ['R', 'R', 8], ['R', 'K', 10]] * 3,
   'Aufrecht stehend, eine Kettlebell in einer Hand.', 'Den Griff so fest wie möglich drücken, damit die Kettlebell mit der Kugel nach oben steht.' + ONE,
   txt={'K': 'Aufrecht, die Kettlebell hängt am gestreckten Arm.', 'R': 'Kettlebell kopfüber (Kugel oben) vor der Schulter gefangen, Griff fest gedrückt, Ellbogen unten.'},
   extra={'equip': {'kettlebell': [{'t': 'kettlebell', 'hand': 'L', 'flip': True}]}})
kb('m-kb-jerk', False, [['R', 'R', 4], ['R', 'D', 6], ['D', 'E', 5], ['E', 'Q', 6], ['Q', 'O', 10], ['O', 'O', 5], ['O', 'R', 12]] * 2,
   'Kettlebell in der Rack-Position an der Schulter.', 'Die Beine treiben die Kettlebell nach oben; sofort darunter abtauchen, erst dann aufrichten.' + ONE,
   txt={'E': 'Knie und Hüfte schnell gestreckt, die Kettlebell steigt über den Kopf.'})
kb('m-kb-jerk-two', True, [['R', 'R', 4], ['R', 'D', 6], ['D', 'E', 5], ['E', 'Q', 6], ['Q', 'O', 10], ['O', 'O', 5], ['O', 'R', 12]] * 2,
   'Zwei Kettlebells umgesetzt in der Rack-Position, Handflächen nach vorn.', 'Ein paar Zentimeter in die Knie, explosiv hochtreiben, sofort wieder darunter abtauchen, dann aufrichten.',
   txt={'E': 'Knie und Hüfte schnell gestreckt, die Kettlebells steigen über den Kopf.'})
kb('m-kb-split-jerk', False, [['R', 'R', 4], ['R', 'D', 6], ['D', 'E', 5], ['E', 'J', 6], ['J', 'J', 4], ['J', 'O', 12], ['O', 'O', 4], ['O', 'R', 12]] * 2,
   'Kettlebell in der Rack-Position an der Schulter.', 'Im Ausfallschritt fangen, dann Füße zusammenführen und aufrichten.' + ONE,
   txt={'E': 'Knie und Hüfte schnell gestreckt, die Kettlebell steigt über den Kopf.'})
kb('m-kb-clean-jerk', False, [['G', 'G', 3], ['G', 'H', 9], ['H', 'E', 6], ['E', 'R', 6], ['R', 'D', 6], ['D', 'E', 5], ['E', 'Q', 6], ['Q', 'O', 9], ['O', 'O', 4], ['O', 'R', 10], ['R', 'H', 10], ['H', 'G', 8], ['G', 'G', 3]],
   'Kettlebell zwischen den Füßen.', 'Erst umsetzen, dann aus der Rack-Position stoßen; Rücken gerade.' + ONE,
   txt={'E': 'Beine und Hüfte explosiv gestreckt, die Kettlebell steigt dicht am Körper bzw. über den Kopf.'})
kb('m-kb-snatch', False, [['G', 'G', 3], ['G', 'H', 9], ['H', 'E', 6], ['E', 'O', 6], ['O', 'O', 6], ['O', 'H', 12], ['H', 'E', 6], ['E', 'O', 6], ['O', 'O', 6], ['O', 'G', 14], ['G', 'G', 3]],
   'Kettlebell zwischen den Füßen, Knie gebeugt, Gesäß zurück, Blick geradeaus.', 'Die Kettlebell bleibt nah am Körper, die Hand dreht darunter; kein Schlag auf den Unterarm.' + ONE,
   txt={'O': 'In einem Zug über den Kopf: Arm gestreckt, kurz halten.'})
kb('m-kb-snatch-two', True, [['G', 'G', 3], ['G', 'H', 9], ['H', 'E', 6], ['E', 'O', 6], ['O', 'O', 6], ['O', 'H', 12], ['H', 'E', 6], ['E', 'O', 6], ['O', 'O', 6], ['O', 'G', 14], ['G', 'G', 3]],
   'Zwei Kettlebells hinter den Füßen, Knie gebeugt, Gesäß zurück.', 'In einer ununterbrochenen Bewegung über den Kopf, Arme gestreckt.',
   txt={'O': 'In einem Zug über den Kopf: Arme gestreckt (Lockout).'})
kb('m-kb-split-snatch', False, [['K', 'K', 3], ['K', 'S', 9], ['S', 'E', 7], ['E', 'J', 6], ['J', 'J', 4], ['J', 'O', 12], ['O', 'O', 4], ['O', 'K', 14]] * 2,
   'Aufrecht, Kettlebell am Griff in einer Hand.', 'Erst Hüfte, Knie, dann Sprunggelenke strecken; in einer Bewegung über den Kopf.' + ONE,
   txt={'K': 'Aufrecht, die Kettlebell hängt am gestreckten Arm.', 'S': 'Tief Richtung Boden gehockt, Kettlebell zwischen den Beinen.'},
   src=dict(KB1, S=kpose('S', k_arms('knee', 'free'))))
kb('m-kb-clean-press', False, [['G', 'G', 3], ['G', 'H', 9], ['H', 'E', 6], ['E', 'R', 6], ['R', 'R', 4], ['R', 'P', 12], ['P', 'P', 4], ['P', 'R', 12], ['R', 'H', 10], ['H', 'G', 8], ['G', 'G', 3]],
   'Kettlebell zwischen den Füßen.', 'Gedrückt wird nur mit dem Arm (Beine gestreckt); danach Hand wechseln.')
kb('m-kb-clean-press-two', True, [['G', 'G', 3], ['G', 'H', 9], ['H', 'E', 6], ['E', 'R', 6], ['R', 'R', 4], ['R', 'P', 12], ['P', 'P', 4], ['P', 'R', 12], ['R', 'H', 10], ['H', 'G', 8], ['G', 'G', 3]],
   'Zwei Kettlebells zwischen den Füßen.', 'Gedrückt wird nur mit den Armen (Beine gestreckt).')


# Hang Clean im Wechsel mit zwei Kettlebells: eine an der Schulter, die andere hängt; im Fluss die Seiten tauschen
ALT = {'KK': kpose('K', k_arms('knee', 'knee')), 'LR': kpose('T', k_arms('rack', 'thigh')), 'RL': kpose('T', k_arms('thigh', 'rack')),
       'HL': kpose('K', k_arms('knee', 'rack')), 'HR': kpose('K', k_arms('rack', 'knee'))}
mv('m-kb-alt-hang-clean', ALT, [['KK', 'LR', 9], ['LR', 'LR', 4], ['LR', 'HL', 9], ['HL', 'RL', 9], ['RL', 'RL', 4], ['RL', 'HR', 9], ['HR', 'LR', 9], ['LR', 'LR', 4], ['LR', 'KK', 10]] * 1,
   ('Zwei Kettlebells zwischen den Füßen aufgenommen, Gesäß zurück, Blick geradeaus.',
    {'KK': 'Beide Kettlebells hängen vor den Knien.', 'LR': 'Linke Kettlebell an der Schulter umgesetzt, die rechte hängt.',
     'HL': 'Linke Kettlebell wird in die Hängeposition gesenkt, gleichzeitig holt die rechte Schwung.', 'RL': 'Rechte Kettlebell an der Schulter, die linke hängt.',
     'HR': 'Rechte gesenkt, linke wird umgesetzt.'},
    'Fließender Wechsel; Rücken gerade, die Kettlebells bleiben nah am Körper.', OL_BODEN), cam=KB_CAM, anchor=ROOT0, hold='both')

# Kurzhanteln: Umsetzen vom Boden (Fang in der Kniebeuge) und Hang Power Clean
DBC = {'T': kpose('T', k_arms('thigh', 'thigh')), 'G': lift((0.0, 0.28, 0.5), 50, k_arms('floor', 'floor'), fx=0.2, out=18),
       'E': kpose('E', k_arms('thigh', 'thigh')), 'S': kpose('S', B.carry('db_sh')), 'R': kpose('T', B.carry('db_sh')),
       'K': kpose('K', k_arms('knee', 'knee')), 'Q': kpose('Q', B.carry('db_sh'))}
DB_TXT = {'T': 'Aufrecht, die Kurzhanteln hängen vor bzw. neben den Oberschenkeln.', 'G': 'Hüfte zurück, Knie gebeugt, bis die Kurzhanteln den Boden berühren.',
          'E': 'Explosiv nach oben gesprungen: Hüfte, Knie und Sprunggelenke gestreckt, Arme gestreckt, Schultern hochgezogen.',
          'S': 'Wieder in die Kniebeuge, Arme beugen, Kurzhanteln auf den Schultern gefangen.', 'R': 'Aufgerichtet, Kurzhanteln auf den Schultern.',
          'K': 'Hüfte zurückgeschoben, die Kurzhanteln knapp über den Knien.', 'Q': 'Kurzhanteln mit den Ellbogen nach vorn auf die Schultern umgesetzt, in einer kleinen Kniebeuge gefangen.'}
mv('m-db-clean', {k: DBC[k] for k in 'TGESR'}, [['T', 'G', 12], ['G', 'G', 3], ['G', 'E', 9], ['E', 'S', 7], ['S', 'S', 3], ['S', 'R', 12], ['R', 'R', 4], ['R', 'T', 10]] * 2,
   ('Schulterbreit stehend, in jeder Hand eine Kurzhantel (neutraler Griff).', {k: DB_TXT[k] for k in 'TGESR'},
    'Arme bleiben bis zur vollen Streckung gestreckt; Rücken gerade.', OL_BODEN), cam=KB_CAM, anchor=ROOT0, hold='both', extra={'axis': 'y'})
mv('m-db-hang-power-clean', {k: DBC[k] for k in 'TKEQR'}, [['T', 'K', 9], ['K', 'E', 7], ['E', 'Q', 6], ['Q', 'Q', 3], ['Q', 'R', 9], ['R', 'R', 4], ['R', 'T', 10]] * 2,
   ('Aufrecht, in jeder Hand eine Kurzhantel vor den Oberschenkeln.', {k: DB_TXT[k] for k in 'TKEQR'},
    'Rücken gerade, Kurzhanteln nah am Körper; aufrichten nach dem Fangen.', OL_BODEN), cam=KB_CAM, anchor=ROOT0, hold='both')


# Devil Press und Man Maker (Kurzhanteln am Boden, Burpee-Teil aus dem Stütz auf den Hanteln)
def db_row(p, s):
    r = fk(p, ROOT0)
    sh = r['upperarm' + s][0]
    sx = 1 if s == 'L' else -1
    return merge(p, reach(p, ROOT0, s, [sx * 0.2, sh[1] + 0.24, sh[2] - 0.1], (sx * 0.3, 0.4, 1)))


_dq = crouch()
_dp = plank_top(near=_dq)
DV = {'Q': _dq, 'P': _dp, 'D': plank_low(near=_dp), 'H': kpose('H', k_arms('swing', 'swing')), 'O': kpose('T', k_arms('over', 'over')),
      'E': kpose('E', k_arms('thigh', 'thigh'))}
DV['RL'], DV['RR'] = db_row(_dp, 'R'), db_row(_dp, 'L')
DV['S'] = kpose('S', B.carry('db_sh'))
DV_TXT = {'Q': 'Hocke, Hände auf den Kurzhanteln am Boden.', 'P': 'Füße nach hinten in den Stütz gesprungen, Hände auf den Hanteln, Körper gerade.',
          'D': 'Brust zum Boden gesenkt (Liegestütz).', 'H': 'Füße zu den Händen gesprungen, Kurzhanteln aus der Hüfte zwischen den Beinen nach hinten geschwungen.',
          'E': 'Hüfte explosiv gestreckt, die Hanteln schwingen nach vorn oben.', 'O': 'In einem Zug gestreckt über den Kopf gebracht.',
          'RL': 'Im Stütz die rechte Hantel zur Hüfte gerudert.', 'RR': 'Dann die linke Hantel zur Hüfte gerudert.',
          'S': 'Hanteln auf die Schultern umgesetzt, tief in die Kniebeuge.'}
mv('m-devil-press', {k: DV[k] for k in ('Q', 'P', 'D', 'H', 'E', 'O')},
   [['Q', 'P', 7], ['P', 'D', 8], ['D', 'P', 7], ['P', 'Q', 7], ['Q', 'H', 7], ['H', 'E', 6], ['E', 'O', 7], ['O', 'O', 4], ['O', 'Q', 14], ['Q', 'Q', 3]] * 2,
   ('Zwei Kurzhanteln schulterbreit am Boden.', {k: DV_TXT[k] for k in ('Q', 'P', 'D', 'H', 'E', 'O')},
    'Körper im Stütz gerade; der Schwung über den Kopf kommt aus der Hüfte.', 'Hände auf den Hanteln, Füße am Boden; nichts sinkt ein.'),
   cam=B.HIGH, anchor=ROOT0, hold='both')
mv('m-man-maker', {k: DV[k] for k in ('Q', 'P', 'D', 'RL', 'RR', 'S', 'O')},
   [['Q', 'P', 6], ['P', 'D', 7], ['D', 'P', 6], ['P', 'RL', 6], ['RL', 'P', 5], ['P', 'RR', 6], ['RR', 'P', 5], ['P', 'Q', 7], ['Q', 'S', 9], ['S', 'O', 9], ['O', 'O', 3], ['O', 'Q', 12]],
   ('Zwei Kurzhanteln am Boden.', {k: DV_TXT[k] for k in ('Q', 'P', 'D', 'RL', 'RR', 'S', 'O')},
    'Hüfte im Stütz ruhig beim Rudern; zum Schluss kraftvoll aus der Kniebeuge über den Kopf drücken (Thruster).',
    'Hände auf den Hanteln, Füße am Boden; nichts sinkt ein.'), cam=B.HIGH, anchor=ROOT0, hold='both')
DV_TXT['O'] = DV_TXT['O']
SPEC['m-man-maker']['pose']['O'] = 'Aus der Kniebeuge kraftvoll gestreckt und die Hanteln über den Kopf gedrückt.'


# Fahrrad-Crunch (Air Bike): Rückenlage, Hände seitlich am Kopf, Schultern gehoben; Ellbogen zum Gegenknie im Pedaltritt
def bike_legs(lead):
    o = 'R' if lead == 'L' else 'L'
    return merge(L(lead, 118, 30, -10), L(o, 22, 22, 10))


BC = {'L': R.twist_c(R.CRUNCH_HI, 28, bike_legs('L'), armsf=R.TEMPLE), 'R': R.twist_c(R.CRUNCH_HI, -28, bike_legs('R'), armsf=R.TEMPLE)}
mv('m-bicycle-crunch', BC, [['L', 'R', 14], ['R', 'L', 14]] * 5,
   ('Rückenlage, unterer Rücken am Boden, Hände seitlich am Kopf (nicht am Nacken ziehen); Schultern in die Crunch-Position gehoben, '
    'Knie über der Hüfte, Unterschenkel waagrecht.',
    {'L': 'Linkes Knie zur Brust, rechtes Bein gestreckt nach vorn; rechter Ellbogen dreht zum linken Knie.',
     'R': 'Rechtes Knie zur Brust, linkes Bein gestreckt; linker Ellbogen zum rechten Knie.'},
    'Langsame Pedalbewegung; der untere Rücken bleibt am Boden, die Schultern bleiben gehoben.', R.LIEGT),
   cam=R.SUP_CAM, anchor=R.SUP_AN, ground='floor')

# Hängendes Knieheben im Wechsel (Wind Sprints): gestreckter Hang, ein Knie schnell hoch, beim Senken das andere hoch
from lib import leg  # noqa: E402
_hk = lambda l, r: merge(leg(l[0], l[1], sides='L'), leg(r[0], r[1], sides='R'))
WS = {'L': R.hang(0.27, **R.DEAD, legs=_hk((112, 20), (2, -4))), 'R': R.hang(0.27, **R.DEAD, legs=_hk((2, -4), (112, 20)))}
R.hang_mv('m-hanging-knee-alt', WS, 'An der Klimmzugstange im Obergriff hängen, Arme und Beine gestreckt.',
          {'L': 'Linkes Knie schnell so hoch wie möglich gezogen, rechtes Bein gestreckt.', 'R': 'Linkes Bein zurück, gleichzeitig rechtes Knie hoch.'},
          'Kein Schwingen von Körper oder Beinen; zügig im Wechsel.', seq=[['L', 'R', 10], ['R', 'L', 10]] * 6)
M['m-hanging-knee-alt'] = R.M.pop('m-hanging-knee-alt')
SPEC['m-hanging-knee-alt'] = R.SPEC.pop('m-hanging-knee-alt')


# Burpee mit Sprung über die Box: Burpee vor der Box, beidbeinig auf die Box, oben aufrichten, auf der anderen Seite hinunter
def burpee_box(back=0.85, box_y=-0.15):
    fl = B.stance(0.15, 12)[1]
    fr = [-fl[0], fl[1], fl[2]]
    out = {k: dict(BURPEE[k], dy=BURPEE[k].get('dy', 0.0) + back) for k in 'SQPD'}
    c = fp((0.0, 0.25, 0.62), 40, (0.15, 0.0, ZS), (-0.15, 0.0, ZS), ARMS_BACK, fl=fl, fr=fr)
    out['C'] = dict(c, dy=c['dy'] + back)
    out['U'] = fp((0.0, 0.4, 1.25), 6, (0.13, 0.4, ZB + 0.12), (-0.13, 0.4, ZB + 0.12), ARMS_UP, fl=TOE, fr=TOE)
    out['T'] = fp((0.0, box_y + 0.02, 0.89 + 0.3), 2, (0.13, box_y, ZB), (-0.13, box_y, ZB), A('LR', [10, -8]))
    out['L'] = fp((0.0, -0.75, 0.66), 30, (0.15, -0.95, ZS), (-0.15, -0.95, ZS), ARMS_MID, fl=fl, fr=fr)
    return out


BBX = burpee_box()
mv('m-burpee-box-over', BBX, [['S', 'Q', 8], ['Q', 'P', 6], ['P', 'D', 7], ['D', 'P', 6], ['P', 'Q', 6], ['Q', 'C', 4], ['C', 'U', 6], ['U', 'T', 6],
                              ['T', 'T', 3], ['T', 'L', 9], ['L', 'L', 4], ['L', 'S', 1]],
   ('Vor einer Box stehend (etwa 50 cm Abstand).',
    {'S': 'Aufrecht vor der Box.', 'Q': 'Hocke, Hände flach am Boden.', 'P': 'Füße nach hinten in den Stütz gesprungen.', 'D': 'Brust zum Boden.',
     'C': 'Zurück in die Hocke gesprungen, Arme holen nach hinten aus.', 'U': 'Beidbeinig auf die Box gesprungen, Arme schwingen nach oben.',
     'T': 'Oben auf der Box kurz aufgerichtet.', 'L': 'Auf der anderen Seite hinuntergesprungen und weich gelandet; dort folgt der nächste Burpee.'},
    'Körper im Stütz gerade; weich landen.', 'Hände und Füße auf dem Boden bzw. der Box; nichts sinkt ein.'),
   cam={'cam': [-3.6, -1.2, 1.5], 'target': [0, -0.1, 0.7], 'lens': 40}, anchor=ROOT0,
   props=[{'t': 'box', 'loc': [0, -0.15, 0.15], 'scale': [0.3, 0.25, 0.15], 'color': '#2A3142'}])


# Kettlebell-Clean mit offener Hand: hochreißen, die Kettlebell kippt, die Kugel landet in der offenen Handfläche; nach vorn
# werfen und am Griff wieder fangen (Kettlebell aus Punkten: Kugel 'bell', Griff 'hdl')
OPEN_KB = [{'t': 'ball', 'r': 0.105, 'pt': 'bell', 'color': '#3A3F4A'}, {'t': 'line', 'from': 'p:bell', 'to': 'p:hdl', 'r': 0.016}]


def kb_pts(p, mode, at=None):
    g = at or grip_at(p, ROOT0, 'L')
    if mode == 'hang':     # am Griff hängend
        b, h = (g[0], g[1], g[2] - 0.15), g
    elif mode == 'palm':   # Kugel liegt in der offenen Hand, Griff zeigt nach oben vorn
        b, h = (g[0], g[1], g[2] + 0.1), (g[0], g[1] - 0.06, g[2] + 0.24)
    else:                  # frei in der Luft (geworfen), Griff oben
        b, h = g, (g[0], g[1] - 0.04, g[2] + 0.14)
    return dict(p, bellx=b[0], belly=b[1], bellz=b[2], hdlx=h[0], hdly=h[1], hdlz=h[2])


def open_palm():
    g, h, e = KB1['G'], KB1['H'], KB1['E']
    palm = kpose('T', k_arms('rack', 'free'))
    out = kpose('T', lambda p, an, near=None: B.hands_w(k_arm('free', 'R')(p, an), an, [0.12, -0.42, 1.08], (0.6, 0.3, -0.4), sides='L'))
    return {'G': kb_pts(g, 'hang'), 'H': kb_pts(h, 'hang'), 'E': kb_pts(e, 'hang'), 'P': kb_pts(palm, 'palm'),
            'X': kb_pts(out, 'air', at=(0.12, -0.58, 1.28)), 'C': kb_pts(out, 'hang')}


mv('m-kb-clean-open-palm', open_palm(), [['G', 'G', 3], ['G', 'H', 9], ['H', 'E', 6], ['E', 'P', 7], ['P', 'P', 4], ['P', 'X', 6], ['X', 'C', 6], ['C', 'C', 3], ['C', 'H', 10], ['H', 'E', 6], ['E', 'P', 7], ['P', 'X', 6], ['X', 'C', 6], ['C', 'G', 12]],
   ('Eine Kettlebell zwischen den Füßen.',
    {'G': 'Griff mit einer Hand gefasst, Hüfte zurück.', 'H': 'Kettlebell zwischen den Beinen nach hinten geschwungen.', 'E': 'Hüfte gestreckt, die Kettlebell wird schnell hochgerissen.',
     'P': 'Die Kettlebell kippt, die Kugel landet in der offenen Handfläche vor der Schulter.', 'X': 'Kettlebell nach vorn geworfen, die Hand lässt los.',
     'C': 'Am Griff wieder gefangen, Arm vor dem Körper.'},
    'Rücken gerade; die Kettlebell bleibt nah am Körper.' + ONE, OL_BODEN), cam=KB_CAM, anchor=ROOT0, hold='none',
   extra={'equip': {'kettlebell': OPEN_KB}})


# ======================================================================================================================
# Nach dem Abgleich der Texte mit Internetquellen (17.12.2026)
# ======================================================================================================================
# Arme mit Ball über den Kopf, dabei ein Knie auf Hüfthöhe (Front Wood Chop)
def reach_knee(arms_up, knee=None):
    if arms_up:
        load = lambda p, an, near: B.arm_dirs(p, an, (0.12, 1, 0.08), (0.12, 1, 0.02), (0.1, 1, 0))
    else:
        load = lambda p, an, near: B.hands_w(p, an, [0.06, -0.34, 0.82], (0.5, 0.4, -0.1), hand=(-0.3, -0.5, -1), near=near)
    l, r, pole, poler = (0.14, 0.0, 0.062), (-0.14, 0.0, 0.062), B.knees(8), None
    if knee == 'L':
        l, pole = (0.12, -0.2, 0.42), (0, -1, 0.2)
    if knee == 'R':
        r, poler = (-0.12, -0.2, 0.42), (0, -1, 0.2)
    return B.pose2((0.02, 0.9), 0, l, r, pole=pole, poler=poler, foot=B.stance(0.14, 8)[1], load=load, head=-4)


RK = {'A': reach_knee(False), 'L': reach_knee(True, 'L'), 'R': reach_knee(True, 'R')}
mv('m-reach-knee-raise', RK, [['A', 'L', 16], ['L', 'L', 4], ['L', 'A', 16], ['A', 'A', 4], ['A', 'R', 16], ['R', 'R', 4], ['R', 'A', 16], ['A', 'A', 4]],
   ('Aufrecht stehend, einen Ball zwischen den Händen (oder ein gespanntes Handtuch), Arme gestreckt vor der Hüfte.',
    {'A': 'Arme gestreckt vor der Hüfte, beide Füße am Boden.', 'L': 'Gestreckte Arme über den Kopf gehoben, gleichzeitig das linke Knie auf Hüfthöhe angehoben.',
     'R': 'Arme und Bein wieder gesenkt, nun mit dem rechten Knie: Arme über dem Kopf, rechtes Knie auf Hüfthöhe.'},
    'Rumpf bleibt aufrecht, die Arme bleiben gestreckt; Beine im Wechsel.', 'Das Standbein steht flach am Boden; nichts sinkt ein.'),
   cam=FRONT, anchor=ROOT0, props=[{'t': 'ball', 'r': 0.11}])


# Groiners: aus dem hohen Stütz einen Fuß außen neben die gleichseitige Hand stellen, Hüfte sinkt
def groiner(k, near=None):
    hy = HAND_Y
    ext = (0.12, hy + 1.25, 0.125)
    step = (0.34, hy + 0.02, 0.062)
    if k == 'L':
        l, r = step, (-ext[0], ext[1], ext[2])
        return support((0.0, hy + 0.55, 0.36), 58, l, r, near=near, pole=(1, -0.6, 0.3), foot=[0.2, -1, -0.09], head=20)
    l, r = ext, (-step[0], step[1], step[2])
    return support((0.0, hy + 0.55, 0.36), 58, l, r, near=near, pole=(0, -1, -0.6), footr=[-0.2, -1, -0.09], head=20)


GR = {'A': plank_top(), 'L': groiner('L'), 'R': groiner('R')}
mv('m-groiners', GR, [['A', 'L', 18], ['L', 'L', 10], ['L', 'A', 16], ['A', 'A', 4], ['A', 'R', 18], ['R', 'R', 10], ['R', 'A', 16], ['A', 'A', 4]],
   ('Hoher Stütz (Liegestützposition), Hände unter den Schultern, Körper gerade.',
    {'A': 'Hoher Stütz.', 'L': 'Linker Fuß nach vorn außen neben die linke Hand gesetzt, die Hüfte sinkt und dehnt die Leiste, Kopf oben.',
     'R': 'Linker Fuß zurück, dann der rechte Fuß außen neben die rechte Hand, Hüfte sinkt.'},
    'Hände bleiben am Boden; Beine im Wechsel, 10 bis 20 Wiederholungen.', 'Hände und Füße auf dem Boden; nichts sinkt ein.'),
   cam=B.HIGH, anchor=ROOT0)


# Scorpion Kick aus dem Liegestütz: Knie zur Brust, dann das Bein unter dem anderen hindurch zur Gegenseite schwingen
def scorpion(k, phase, near=None):
    hy = HAND_Y
    ext = (0.12, hy + 1.25, 0.125)
    tuck = (0.1, hy + 0.55, 0.15)
    cross = (0.42, hy + 1.05, 0.1)
    sx = 1 if k == 'L' else -1
    if phase == 'tuck':
        mv_, kp, hip, lean = (sx * tuck[0], tuck[1], tuck[2]), (0, -1, -0.6), (0.0, hy + 0.47, 0.47), 70
    else:
        mv_, kp, hip, lean = (-sx * cross[0], cross[1], cross[2]), (-sx, -0.3, -0.7), (0.0, hy + 0.5, 0.44), 66
    oth = (-sx * ext[0], ext[1], ext[2])
    if k == 'L':
        return _support2(hip, lean, mv_, oth, kp, (0, -1, -0.6), near)
    return _support2(hip, lean, oth, mv_, (0, -1, -0.6), kp, near)


def _support2(hip, lean, l, r, pole, poler, near):
    p, an = B.body(hip, lean, head=lean - 18)
    p = B.feet(p, an, l, r=r, pole=pole, poler=poler, foot=B.TOE_PLANK, footr=B.TOE_PLANK)
    p = B.hands_w(p, an, [0.17, HAND_Y, 0.072], (0.2, 0.3, 1), hand=FL, near=near)
    return dict(p, **B._shift(an))


SK = {'A': plank_top(), 'RK': scorpion('R', 'tuck'), 'RX': scorpion('R', 'cross'), 'LK': scorpion('L', 'tuck'), 'LX': scorpion('L', 'cross')}
mv('m-scorpion-kick', SK, [['A', 'RK', 12], ['RK', 'RX', 14], ['RX', 'RX', 4], ['RX', 'A', 14], ['A', 'LK', 12], ['LK', 'LX', 14], ['LX', 'LX', 4],
                           ['LX', 'A', 14]],
   ('Hoher Stütz (Liegestützposition), Hände unter den Schultern, Körper gerade.',
    {'A': 'Hoher Stütz.', 'RK': 'Rechtes Knie zur Brust gezogen.', 'RX': 'Rechtes Bein nach hinten unter dem linken Bein hindurch zur linken Seite geschwungen, die Hüfte dreht mit.',
     'LK': 'Zurück im Stütz, dann das linke Knie zur Brust.', 'LX': 'Linkes Bein unter dem rechten hindurch zur rechten Seite geschwungen.'},
    'Hände bleiben am Boden, Schultern über den Händen; Beine im Wechsel.', 'Hände und Füße auf dem Boden; nichts sinkt ein.'),
   cam=B.HIGH, anchor=ROOT0)


# Iron Cross: Kurzhanteln in T-Haltung, beim Absenken in die Kniebeuge die gestreckten Arme vorn zusammenführen
def iron(hip, lean, front, near=None):
    t = (0.55, -0.02, 0.14) if front else (0.06, -0.02, 0.72)
    pole = (-0.4, -0.3, 1) if front else (-0.6, 0.2, 0.6)
    load = lambda p, an, near_: B.arms_c(p, an, t, pole, near=near_)
    l, f = B.stance(0.16, 14)
    return B.pose2(hip, lean, (l[0], l[1], 0.05), None, pole=B.knees(14), foot=f, load=load, near=near, head=lean - 12)


IC_T = iron((0.02, 0.92), 2, False)
IC = {'T': IC_T, 'D': iron((0.17, 0.56), 28, True, near=IC_T)}
mv('m-iron-cross-raise', IC, [['T', 'D', 24], ['D', 'D', 4], ['D', 'T', 22], ['T', 'T', 6]],
   ('Aufrecht, Füße schulterbreit, in jeder Hand eine Kurzhantel, Arme gestreckt seitlich auf Schulterhöhe (T).',
    {'T': 'Aufrecht in T-Haltung.', 'D': 'In die Kniebeuge abgesenkt, die gestreckten Arme dabei vorn auf Schulterhöhe zusammengeführt; beim Aufstehen wieder zum T geöffnet.'},
    'Arme bleiben gestreckt und auf Schulterhöhe, Rücken gerade.', 'Beide Füße stehen flach am Boden; nichts sinkt ein.'),
   cam=FRONT_WIDE, anchor=ROOT0, hold='both')

