"""Charge 3: Drücken und Flys (horizontal_press, chest_fly). Jede Bewegung folgt dem Ausführungstext ihrer Übungen.

Hände und Füße werden über Ziele gestellt (lib.reach, lib.stand_on): Griffe liegen genau dort, wo der Text sie
verlangt (Stange an der Brust, Hände am Boden unter den Schultern), und bleiben bei Stütz-Übungen in allen Posen am
selben Punkt. Ziele am Oberkörper über lib.chest_frame/at (front = aus der Brust, up = Richtung Kopf, side = links).
"""
from lib import (at, bench, point, both_reach, both_stand, chest_frame, fk, frame_dir, leg, merge, pad, reach, seat,
                 stand_on, torso)

M = {}

# ---------- Kameras und Abläufe ----------
LYING = {'cam': [2.6, -2.2, 1.5], 'target': [0, 0.3, 0.6], 'lens': 46}
LYING_SIDE = {'cam': [2.3, -2.7, 1.75], 'target': [0, 0.25, 0.75], 'lens': 44}
FLOOR = {'cam': [2.8, -1.9, 1.3], 'target': [0, 0.25, 0.25], 'lens': 44}
PUSH = {'cam': [2.5, -1.7, 0.95], 'target': [0, 0.08, 0.28], 'lens': 46}
FRONT = {'cam': [2.7, -2.6, 1.15], 'target': [0, 0, 0.95], 'lens': 50}
HIGH_FRONT = {'cam': [2.6, -2.8, 1.9], 'target': [0, 0, 1.0], 'lens': 46}
DECL_CAM = {'cam': [2.9, -1.6, 1.9], 'target': [0, 0.15, 0.6], 'lens': 44}
DIP = {'cam': [2.8, -2.6, 1.5], 'target': [0, 0, 1.05], 'lens': 46}
PRESS = [['A', 'B', 22], ['B', 'B', 4], ['B', 'A', 16], ['A', 'A', 6]]     # A oben, B unten: senken, kurz halten, drücken
PAUSE = [['A', 'B', 22], ['B', 'B', 48], ['B', 'A', 16], ['A', 'A', 6]]    # zwei Sekunden Pause unten
FLY = [['A', 'B', 26], ['B', 'B', 4], ['B', 'A', 22], ['A', 'A', 8]]       # A zusammen, B geöffnet
SQUEEZE = [['A', 'B', 22], ['B', 'B', 30], ['B', 'A', 22], ['A', 'A', 4]]  # A offen, B zusammen mit 1 bis 2 s Halten
HOLD = [['A', 'B', 24], ['B', 'B', 96], ['B', 'A', 24]]
PUSHUP = [['A', 'B', 20], ['B', 'B', 4], ['B', 'A', 14], ['A', 'A', 6]]


def ik_arms(pose, anchor, targets, pole, near=None, hand=None, sides='LR'):
    """Arme auf Ziele (links; rechts gespiegelt), Ellbogen Richtung pole (Weltvektor für links)."""
    if sides == 'LR':
        return both_reach(pose, anchor, targets, pole, near=near, hand=hand)
    out = dict(pose)
    out.update(reach(out, anchor, sides, targets, pole, near=near, hand=hand))
    return out


def chest_targets(pose, anchor, front, up, side):
    return at(chest_frame(pose, anchor), front=front, up=up, side=side)


# ---------- Rückenlage auf der Flachbank ----------
FLAT = {'anchor': ['root', [0, 0.2, 0.52]], 'ground': 'none'}
LIE_LEGS = leg(80, -8, spread=12)  # Füße flach am Boden
LIE = merge(torso(-90), LIE_LEGS)
# Höhe der Brustoberfläche über der Schulterlinie (Griff über der Stange eingerechnet) und Lage am Brustbein
TOUCH = {'neck': (0.13, 0.08), 'upper': (0.15, -0.02), 'mid': (0.17, -0.10), 'lower': (0.17, -0.16)}
GRIP = {'close': 0.19, 'medium': 0.36, 'wide': 0.44, 'db': 0.30, 'together': 0.07}
POLE_OUT = [1, 0, -1]          # Ellbogen seitlich (45 bis 75 Grad vom Körper)
POLE_TUCK = [0.35, -1, -0.9]   # Ellbogen eng am Körper, Richtung Füße
POLE_45 = [0.8, -0.6, -1]


def press_poses(body, anchor, grip='medium', touch='mid', top=None, pole=POLE_OUT, depth=0.0, hand=None):
    """A: Arme gestreckt über der Brust (bzw. über dem Hals bei top='neck'), B: Stange bzw. Hanteln an der Brust;
    depth hebt den Berührpunkt an (Pause über den Ablagen, Hanteln knapp über der Brust)."""
    w = GRIP[grip]
    h, u = TOUCH[touch]
    tu = TOUCH[top][1] if top else u
    a = ik_arms(body, anchor, chest_targets(body, anchor, 0.60, tu, w), pole, hand=hand)
    b = ik_arms(body, anchor, chest_targets(body, anchor, h + depth, u, w + 0.02), pole, near=a, hand=hand)
    return a, b


def flat(mid, hold='both', grip='medium', touch='mid', pole=POLE_OUT, seq=PRESS, legs=None, extra=None, **kw):
    body = merge(torso(-90), legs or LIE_LEGS)
    a, b = press_poses(body, FLAT['anchor'], grip, touch, pole=pole, **kw)
    M[mid] = merge(LYING, FLAT, {'hold': hold, 'props': [bench()], 'poses': {'A': a, 'B': b}, 'seq': seq}, extra or {})


flat('m-bench-press')                                   # Langhantel, mittlerer Griff, zur Brustmitte
flat('m-bench-press-wide', grip='wide')
flat('m-bench-press-close', grip='close', touch='mid', pole=POLE_TUCK)
flat('m-bench-press-narrow-low', grip='close', touch='lower', pole=POLE_TUCK)
flat('m-bench-press-nipple', touch='lower', grip='wide')  # Brust auf Höhe der Brustwarzen, Griff weiter als schulterbreit
flat('m-bench-press-pause', seq=PAUSE)
flat('m-bench-press-neck', touch='neck', top='neck')     # Stange über dem Hals, bis an den Hals
flat('m-bench-press-guillotine', touch='neck', top='neck', depth=0.03)  # bis etwa 2,5 cm über dem Hals
flat('m-bench-press-pins', depth=0.03, extra={'props': [bench()] + [
    {'t': 'box', 'loc': [x, 0.45, 0.78], 'scale': [0.03, 0.35, 0.02], 'color': '#3A4256'} for x in (-0.55, 0.55)] + [
    {'t': 'box', 'loc': [x * 0.62, y, 0.9], 'scale': [0.03, 0.03, 0.9], 'color': '#252B3A'} for x in (-1, 1) for y in (0.12, 0.8)]})
# Larsen: Beine gestreckt vom Boden gehoben, keine Beinarbeit
flat('m-larsen-press', legs=leg(78, 78, 20, spread=8))
# Powerlifting: Hohlkreuz, Füße unter dem Körper, zur unteren Brust, Pause an der Brust
ARCH = merge(torso(-90, spine=-75, chest=-100), leg(55, -40, -10, spread=20))
flat('m-bench-press-arch', touch='lower', pole=POLE_45, seq=PAUSE, legs=leg(55, -40, -10, spread=20))
M['m-bench-press-arch']['poses'] = {k: merge(v, {'spine': -75, 'chest': -100}) for k, v in M['m-bench-press-arch']['poses'].items()}
# mit Ketten an den Stangenenden: Ketten hängen bis zum Boden und liegen unten teilweise auf
CHAINS = [{'t': 'line', 'from': {'at': 'hand' + s, 'off': [sx * 0.55, 0, 0]}, 'to': [sx * 0.95, 0.47, 0.0], 'r': 0.012}
          for s, sx in (('L', 1), ('R', -1))]
flat('m-bench-press-chains', touch='lower', pole=POLE_45, seq=PAUSE, legs=leg(55, -40, -10, spread=20),
     extra={'props': [bench()] + CHAINS})
# umgekehrte Bänder: von oben am Rack an die Stange, entlasten unten
RACK_TOP = [{'t': 'box', 'loc': [x * 0.62, y, 1.1], 'scale': [0.03, 0.03, 1.1], 'color': '#252B3A'} for x in (-1, 1) for y in (0.12, 0.8)]
BANDS_TOP = [{'t': 'line', 'from': [sx * 0.6, 0.47, 2.2], 'to': {'at': 'hand' + s, 'off': [sx * 0.5, 0, 0]}, 'band': True, 'r': 0.009}
             for s, sx in (('L', 1), ('R', -1))]
flat('m-bench-press-reverse-band', touch='lower', pole=POLE_45, seq=PAUSE, legs=leg(55, -40, -10, spread=20),
     extra={'props': [bench()] + RACK_TOP + BANDS_TOP})
# Bankdrücken mit Bändern: Band unter dem Bankbein am Kopfende, Griffe in den Händen, unten 90 Grad im Ellbogen
BANDS_BENCH = [{'t': 'line', 'from': [sx * 0.15, 1.0, 0.02], 'to': 'hand' + s, 'band': True, 'r': 0.009} for s, sx in (('L', 1), ('R', -1))]
flat('m-bench-press-bands', hold='none', grip='medium', depth=0.06, extra={'props': [bench()] + BANDS_BENCH + [
    {'t': 'handle', 'hand': 'L'}, {'t': 'handle', 'hand': 'R'}]})
# Untergriff eng (Reverse Triceps): Ellbogen eng
flat('m-bench-press-reverse-close', grip='close', pole=POLE_TUCK)
# Kurzhanteln
flat('m-db-bench')                                         # Obergriff, Hanteln seitlich an der Brust
flat('m-db-bench-neutral', extra={'axis': 'y'}, pole=POLE_45)
flat('m-db-bench-tucked', grip='db', pole=POLE_TUCK)
flat('m-db-bench-underhand', grip='db', pole=POLE_TUCK)
flat('m-db-bench-together', grip='together', touch='lower', pole=POLE_TUCK, extra={'axis': 'y'})  # Hex/eng: Hanteln aneinander
flat('m-chain-press', grip='db', depth=0.05, extra={'hold': 'none', 'props': [bench()] + [
    {'t': 'handle', 'hand': 'L'}, {'t': 'handle', 'hand': 'R'}] + [
    {'t': 'line', 'from': 'hand' + s, 'to': [sx * 0.42, 0.47, 0.0], 'r': 0.014} for s, sx in (('L', 1), ('R', -1))]})

# einarmig mit Kurzhantel: die freie Hand hält die Bank
FREE_L = {'upperarmL': [10, -20], 'forearmL': [10, -20], 'handL': [10, -20]}
body = merge(LIE, FREE_L)
a = merge(body, reach(body, FLAT['anchor'], 'R', chest_targets(body, FLAT['anchor'], 0.60, -0.10, -0.30), [-1, 0, -1]))
b = merge(body, reach(body, FLAT['anchor'], 'R', chest_targets(body, FLAT['anchor'], 0.17, -0.10, -0.32), [-1, 0, -1], near=a))
M['m-db-bench-one'] = merge(LYING, FLAT, {'hold': 'R', 'props': [bench()], 'poses': {'A': a, 'B': b}, 'seq': PRESS})


# ---------- Schräg- und Negativbank ----------
def incline_body(deg):
    """Schrägbank mit Lehne deg Grad über der Waagrechten; Gesäß auf dem Sitz, Füße flach am Boden vor der Bank."""
    t = -(90 - deg)
    anchor = ['root', [0, 0.12, 0.56]]
    body = merge(torso(t, head=t + 10), leg(80, 0, spread=10))
    body = both_stand(body, anchor, [0.2, -0.42, 0.09], [0.3, -1, 0.3])
    import math
    r = math.radians(90 - deg)
    d = (0, math.sin(r), math.cos(r))          # entlang der Lehne zum Kopf
    back = (0, math.cos(r), -math.sin(r))       # hinter dem Rücken
    c = [0, 0.12 + d[1] * 0.42 + back[1] * 0.16, 0.56 + d[2] * 0.42 + back[2] * 0.16]
    props = [seat(y=0.1, top=0.44), pad(c, [0.15, 0.05, 0.42], rot=-(90 - deg)),
             {'t': 'box', 'loc': [0, 0.35, 0.22], 'scale': [0.1, 0.25, 0.22], 'color': '#252B3A'}]
    return body, anchor, props


INC_POLE = [1, -0.2, -0.8]


def incline(mid, deg=35, hold='both', grip='medium', touch='upper', pole=INC_POLE, seq=PRESS, extra=None, depth=0.0, hand=None):
    body, anchor, props = incline_body(deg)
    a, b = press_poses(body, anchor, grip, touch, pole=pole, depth=depth, hand=hand)
    M[mid] = merge(LYING_SIDE, {'anchor': anchor, 'ground': 'none', 'hold': hold, 'props': props,
                               'target': [0, 0.2, 0.8], 'poses': {'A': a, 'B': b}, 'seq': seq}, extra or {})


incline('m-incline-press')                                  # Langhantel, Bank 30 bis 45 Grad, zur oberen Brust
incline('m-incline-press-close', grip='close', pole=POLE_TUCK)
incline('m-incline-db')                                     # Kurzhanteln, Obergriff
incline('m-incline-db-neutral', pole=[1, 0, -0.9], extra={'axis': 'y'})  # Neutralgriff, Ellbogen seitlich
incline('m-incline-db-45', grip='db', pole=[0.8, -0.6, -0.8])  # Ellbogen 45 bis 60 Grad, Hanteln zueinander
incline('m-incline-db-hold', grip='db', depth=0.08, seq=HOLD)  # Mitte des Drückens halten

def decline_body():
    """Negativbank (Kopf tiefer), Beine an der Fußrolle eingehakt."""
    anchor = ['root', [0, 0.15, 0.66]]
    body = merge(torso(-104, head=-100), leg(120, 0, spread=10))
    body = both_stand(body, anchor, [0.11, -0.36, 0.30], [0, -0.4, 1], foot=[0, -0.6, -0.8])
    props = [bench(y0=-0.1, y1=1.05, top=0.55, rot=-14),
             {'t': 'box', 'loc': [0, -0.43, 0.36], 'scale': [0.2, 0.045, 0.045], 'color': '#33405A'},
             {'t': 'box', 'loc': [0, -0.33, 0.17], 'scale': [0.04, 0.04, 0.17], 'color': '#252B3A'}]
    return body, anchor, props


def decline(mid, hold='both', grip='medium', touch='lower', pole=POLE_OUT, extra=None):
    body, anchor, props = decline_body()
    a, b = press_poses(body, anchor, grip, touch, pole=pole)
    M[mid] = merge(DECL_CAM, {'anchor': anchor, 'ground': 'none', 'hold': hold, 'props': props,
                             'poses': {'A': a, 'B': b}, 'seq': PRESS}, extra or {})


decline('m-decline-press')
decline('m-decline-press-wide', grip='wide')
decline('m-decline-db', pole=POLE_45)


# ---------- Bodendrücken (Rückenlage am Boden, Knie gebeugt) ----------
FLOOR_AN = ['root', [0, 0.2, 0.11]]
FLOOR_BODY = both_stand(merge(torso(-90, head=-85), leg(120, 30, spread=8)), FLOOR_AN, [0.13, -0.22, 0.09], [0, -0.3, 1],
                        foot=[0, -1, -0.1])


def floor_press(mid, hold='both', grip='medium', pole=POLE_TUCK, seq=PAUSE, extra=None, body=None, sides='LR', hand=None):
    """A: Arme gestreckt über der Brust, B: Oberarme liegen am Boden (Pause, kein Aufprallen)."""
    body = body or FLOOR_BODY
    w = GRIP[grip]
    a = ik_arms(body, FLOOR_AN, chest_targets(body, FLOOR_AN, 0.60, -0.10, w), pole, hand=hand, sides=sides)
    b = ik_arms(body, FLOOR_AN, chest_targets(body, FLOOR_AN, 0.22, -0.14, w + 0.03), [0.6, -0.5, -1], near=a, hand=hand,
                sides=sides)
    M[mid] = merge(FLOOR, {'anchor': FLOOR_AN, 'ground': 'floor', 'hold': hold, 'poses': {'A': a, 'B': b}, 'seq': seq},
                   extra or {})


floor_press('m-floor-press')
floor_press('m-floor-press-chains', extra={'props': [
    {'t': 'line', 'from': {'at': 'hand' + s, 'off': [sx * 0.55, 0, 0]}, 'to': [sx * 0.9, 0.45, 0.0], 'r': 0.012}
    for s, sx in (('L', 1), ('R', -1))]})
floor_press('m-db-floor-press', grip='db', seq=PAUSE)
# einarmig: freie Hand liegt seitlich am Körper, Neutralgriff (Handfläche zum Körper)
FREE_FLOOR_L = {'upperarmL': [-10, -60], 'forearmL': [-10, -60], 'handL': [-10, -60]}
for mid, hold in (('m-floor-press-one', 'R'), ('m-kb-floor-press-one', 'R')):
    floor_press(mid, hold=hold, grip='db', body=merge(FLOOR_BODY, FREE_FLOOR_L), sides='R', seq=PRESS,
                extra={'axis': 'y'})
# Bein der Druckseite über das andere Bein gestreckt, freier Arm seitlich zur Stütze
def dirs(**kw):
    return {k: point(k, v) for k, v in kw.items()}


STRAIGHT_L = dirs(thighL=[0.03, -1, 0.02], shinL=[0.03, -1, 0.0], footL=[0, -0.25, 1])
LEG_OVER = merge(torso(-90, head=-85), STRAIGHT_L, dirs(thighR=[0.1, -1, 0.1], shinR=[0.13, -1, 0.06], footR=[0.1, -0.25, 1]),
                 dirs(upperarmL=[1, 0, -0.15], forearmL=[1, 0, -0.1], handL=[1, 0, -0.1]))
floor_press('m-kb-floor-press-leg-over', hold='R', grip='db', body=LEG_OVER, sides='R', seq=PRESS)
# erweiterter Bereich: Knie der Druckseite gebeugt über die Körpermitte gelegt
KNEE_ACROSS = merge(torso(-90, head=-85), STRAIGHT_L, dirs(thighR=[0.45, -0.75, 0.48], shinR=[0.25, -0.45, -0.86], footR=[0.2, -1, 0]),
                    dirs(upperarmL=[1, 0, -0.15], forearmL=[1, 0, -0.1], handL=[1, 0, -0.1]))
floor_press('m-kb-floor-press-extended', hold='R', grip='db', body=KNEE_ACROSS, sides='R', seq=PRESS)
# abwechselnd: ein Arm oben, der andere senkt die Kettlebell zur Brust
fb = FLOOR_BODY
up = ik_arms(fb, FLOOR_AN, chest_targets(fb, FLOOR_AN, 0.60, -0.10, GRIP['db']), POLE_TUCK)
dl = merge(up, reach(up, FLOOR_AN, 'L', chest_targets(fb, FLOOR_AN, 0.22, -0.12, GRIP['db'] + 0.03), [0.6, -0.5, -1], near=up))
dr = merge(up, reach(up, FLOOR_AN, 'R', chest_targets(fb, FLOOR_AN, 0.22, -0.12, -GRIP['db'] - 0.03), [-0.6, -0.5, -1], near=up))
M['m-kb-floor-press-alt'] = merge(FLOOR, {'anchor': FLOOR_AN, 'ground': 'floor', 'hold': 'both', 'poses': {'A': up, 'L': dl, 'R': dr},
                                          'seq': [['A', 'L', 18], ['L', 'L', 4], ['L', 'A', 14], ['A', 'R', 18], ['R', 'R', 4], ['R', 'A', 14]]})


# ---------- Multipresse (Stange in Führungsschienen) ----------
SMITH = [{'t': 'box', 'loc': [x, 0.47, 1.1], 'scale': [0.035, 0.035, 1.1], 'color': '#252B3A'} for x in (-0.75, 0.75)] + [
    {'t': 'box', 'loc': [0, 0.47, 2.2], 'scale': [0.8, 0.04, 0.03], 'color': '#252B3A'}]
flat('m-smith-bench', extra={'props': [bench()] + SMITH})
flat('m-smith-bench-close', grip='close', pole=POLE_TUCK, extra={'props': [bench()] + SMITH})
for mid, deg in (('m-smith-incline', 35), ('m-smith-incline-slight', 20)):
    incline(mid)
    body, anchor, props = incline_body(deg)
    M[mid] = merge(M[mid], {'props': props + [dict(p, loc=[p['loc'][0], 0.25, p['loc'][2]]) for p in SMITH]})
    if deg != 35:
        a, b = press_poses(body, anchor, 'medium', 'upper', pole=INC_POLE)
        M[mid]['poses'] = {'A': a, 'B': b}
decline('m-smith-decline')
M['m-smith-decline']['props'] = decline_body()[2] + [dict(p, loc=[p['loc'][0], 0.5, p['loc'][2]]) for p in SMITH]


# ---------- Brustpresse und Kabel im Sitzen ----------
SEAT_AN = ['root', [0, 0.12, 0.56]]
UPRIGHT = merge(torso(-12, head=-5), leg(85, 0, spread=10))
UPRIGHT = both_stand(UPRIGHT, SEAT_AN, [0.18, -0.38, 0.09], [0.3, -1, 0.4])
MACHINE_SEAT = [seat(y=0.1, top=0.44), pad([0, 0.27, 1.0], [0.18, 0.05, 0.42], rot=-12),
                {'t': 'box', 'loc': [0, 0.25, 0.22], 'scale': [0.12, 0.2, 0.22], 'color': '#252B3A'}]
HANDLES = [{'t': 'handle', 'hand': 'L', 'axis': 'y'}, {'t': 'handle', 'hand': 'R', 'axis': 'y'}]
MACH_POLE = [1, 0.4, -0.5]


def seated_press(mid, start=(0.12, -0.10, 0.30), end=(0.56, -0.10, 0.22), pole=MACH_POLE, extra=None, seq=None, hand=None,
                 body=None):
    """B: Griffe an der Brust (Start), A: Arme fast gestreckt nach vorn. Ablauf beginnt an der Brust."""
    body = body or UPRIGHT
    a = ik_arms(body, SEAT_AN, chest_targets(body, SEAT_AN, *end), pole, hand=hand)
    b = ik_arms(body, SEAT_AN, chest_targets(body, SEAT_AN, *start), pole, near=a, hand=hand)
    M[mid] = merge(FRONT, {'anchor': SEAT_AN, 'ground': 'none', 'hold': 'none', 'props': MACHINE_SEAT + HANDLES,
                           'target': [0, -0.1, 0.95], 'poses': {'B': b, 'A': a},
                           'seq': seq or [['B', 'A', 16], ['A', 'A', 6], ['A', 'B', 22], ['B', 'B', 4]]}, extra or {})


seated_press('m-machine-press')                                   # Griffe auf Brusthöhe, nach vorn drücken
seated_press('m-machine-press-low', start=(0.12, -0.16, 0.30))   # Griffe auf Höhe der unteren Brust
seated_press('m-machine-press-incline', start=(0.12, 0.0, 0.28), end=(0.50, 0.25, 0.22))   # nach vorn oben
seated_press('m-machine-press-decline', start=(0.12, -0.18, 0.30), end=(0.50, -0.38, 0.22))  # nach vorn unten
# Brustpresse mit Hebel für die Füße: Griffe vorn übernehmen, Ellbogen hoch (Oberarme waagrecht seitlich)
seated_press('m-machine-press-wide', start=(0.02, -0.02, 0.42), end=(0.55, -0.02, 0.24), pole=[1, 0.2, 0.1])
# Kabel-Brustpresse im Sitzen: Kabel von hinten, Griffe vor der Brust zusammen
CABLE_BACK = [{'t': 'line', 'from': [sx * 0.55, 0.55, 1.25], 'to': 'hand' + s} for s, sx in (('L', 1), ('R', -1))] + [
    {'t': 'box', 'loc': [sx * 0.6, 0.65, 1.05], 'scale': [0.08, 0.06, 1.05], 'color': '#252B3A'} for sx in (-1, 1)]
seated_press('m-cable-press-seated', start=(0.10, -0.08, 0.36), end=(0.55, -0.08, 0.06), pole=[1, 0.5, -0.4],
             extra={'props': MACHINE_SEAT + HANDLES + CABLE_BACK})
seated_press('m-cable-press-incline', start=(0.10, -0.04, 0.36), end=(0.50, 0.2, 0.06), pole=[1, 0.5, -0.4],
             extra={'props': MACHINE_SEAT + HANDLES + CABLE_BACK})

# ---------- Stehend ----------
STAND_AN = ['ankles', None]
STAGGER = merge(torso(8, head=-6), leg(18, 0, spread=4, sides='L'), leg(-14, -14, 12, spread=4, sides='R'))
CABLE_BACK_STAND = [{'t': 'line', 'from': [sx * 0.6, 0.75, 1.35], 'to': 'hand' + s} for s, sx in (('L', 1), ('R', -1))] + [
    {'t': 'box', 'loc': [sx * 0.65, 0.85, 1.05], 'scale': [0.08, 0.06, 1.05], 'color': '#252B3A'} for sx in (-1, 1)]


def standing(mid, a_t, b_t, pole, hold='none', props=None, seq=None, body=None, hand=None, sides='LR', extra=None):
    body = body or STAGGER
    a = ik_arms(body, STAND_AN, chest_targets(body, STAND_AN, *a_t), pole, hand=hand, sides=sides)
    b = ik_arms(body, STAND_AN, chest_targets(body, STAND_AN, *b_t), pole, near=a, hand=hand, sides=sides)
    M[mid] = merge(FRONT, {'anchor': STAND_AN, 'ground': 'clamp', 'hold': hold, 'props': props or [],
                           'poses': {'A': a, 'B': b}, 'seq': seq or [['B', 'A', 16], ['A', 'A', 6], ['A', 'B', 22], ['B', 'B', 4]]},
                   extra or {})


# stehende Kabel-Brustpresse: Oberarme 90 Grad, Griffe nach vorn zusammenführen
standing('m-cable-press-standing', (0.55, -0.08, 0.05), (0.08, -0.08, 0.38), [1, 0.6, -0.3], props=HANDLES + CABLE_BACK_STAND)
# einarmig schräg nach unten zur Brustmitte, freier Arm stützt (Hand an der Hüfte)
standing('m-cable-press-decline-one', (0.50, -0.30, -0.02), (0.08, -0.06, -0.22), [-1, 0.5, -0.4], sides='R',
         body=merge(STAGGER, {'upperarmL': [-20, -35], 'forearmL': [60, -40], 'handL': [60, -40]}),
         props=[{'t': 'handle', 'hand': 'R', 'axis': 'y'}, {'t': 'line', 'from': [-0.6, 0.75, 1.35], 'to': 'handR'},
                {'t': 'box', 'loc': [-0.65, 0.85, 1.05], 'scale': [0.08, 0.06, 1.05], 'color': '#252B3A'}])
# Svend-Press: zwei Scheiben zwischen den Handflächen an der Brust, Arme gerade nach vorn strecken
standing('m-svend-press', (0.58, -0.08, 0.0), (0.10, -0.08, 0.0), [1, 0.3, -0.6],
         body=merge(torso(0), leg(0, 0, spread=6)), hand=[0, -0.15, 1],
         props=[{'t': 'plate', 'r': 0.11}, {'t': 'plate', 'r': 0.11}])


# ---------- Liegestütz (Hände und Füße fest am Boden bzw. auf der Ablage) ----------
# Der Körper bleibt eine gerade Linie (lib.tilt der stehenden Haltung) und dreht um die Fußspitzen; die Hände stehen in
# allen Posen am selben Punkt (reach), Zwischenposen halten sie auch während der Bewegung dort.
STRAIGHT = merge(torso(0, head=-14), leg(0))  # Kopf in Verlängerung, Blick leicht nach vorn
ARM_LEN = 0.57          # Schulter bis Handfläche bei fast gestrecktem Arm (Ellbogen nicht durchgedrückt)
FINGERS_FWD = [0, -1, -0.04]
POLE_PUSH = [1, 0.7, 0.7]      # Ellbogen etwa 45 Grad vom Körper nach hinten außen
POLE_PUSH_TUCK = [0.3, 1, 0.6]  # Ellbogen eng am Körper nach hinten
POLE_PUSH_WIDE = [1, 0.15, 0.6]


def _shoulders(pose, anchor):
    r = fk(pose, anchor)
    a, b = r['upperarmL'][0], r['upperarmR'][0]
    return [(a[i] + b[i]) / 2 for i in range(3)]


def plank(depth, hz, anchor, base=STRAIGHT, lo=0.0, hi=150.0, extra=None, vert=1.0, twist=0.0):
    """Gerader Körper, so weit nach vorn gekippt, dass der Punkt depth Meter vor der Brust (senkrecht zum Körper, von
    der Schulterlinie aus) auf Höhe hz liegt: depth = Armlänge heißt Arme senkrecht zum Körper auf Boden, Bank oder
    Stange; kleines depth heißt Brust an Boden bzw. Ablage. vert = 1: Richtung senkrecht nach unten (Arme senkrecht
    am Boden), 0: senkrecht zum Körper (erhöhte Hände). Gibt Pose und diesen Punkt zurück."""
    from lib import tilt
    for _ in range(40):
        g = (lo + hi) / 2
        p = merge(tilt(base, gx=g, gz=twist), extra or {})
        O, u, n, x = chest_frame(p, anchor)
        d = [n[0] * (1 - vert), n[1] * (1 - vert), n[2] * (1 - vert) - vert]
        k = sum(c * c for c in d) ** 0.5
        q = [O[i] + d[i] / k * depth for i in range(3)]
        if q[2] > hz:
            lo = g
        else:
            hi = g
    return p, q


def _mx(v):
    return [-v[0], v[1], v[2]] if v else None


def pushup(mid, half=0.25, hz=0.072, toe=(0, 0.8, 0.065), low=0.19, hy=0.0, pole=POLE_PUSH, hand=FINGERS_FWD,
           base=STRAIGHT, anchor=None, props=None, seq=None, cam=None, ground='clamp', hold='none', extra=None, top=None,
           hands=None, legs=None, sides='LR', vert=1.0, twist=0.0, depths=None):
    """A: Arme gestreckt, Schultern über den Händen; B: Brust knapp über dem Boden bzw. an der Ablage (Schultern low über
    den Händen). half: halber Abstand der Hände, hz: Höhe der Handflächen (Boden, Bank, Stange), hy: Hände vor (−) oder
    hinter (+) der Schulterlinie von A. hands: eigene Ziele (links, rechts) statt symmetrischer Griffe."""
    anchor = anchor or ['toes', list(toe)]
    from lib import grip_at
    top = top or ARM_LEN
    for _ in range(8):  # Höhe von A so, dass beide Arme die Hände gerade erreichen (fast gestreckt)
        a_body, q = plank(top, hz, anchor, base, extra=legs, vert=vert, twist=twist)
        tl, tr = hands or ([half, q[1] + hy, hz], [-half, q[1] + hy, hz])
        err = 0.0
        for k in sides:
            t = tl if k == 'L' else tr
            a = merge(a_body, reach(a_body, anchor, k, t, pole if k == 'L' else _mx(pole), hand=hand if k == 'L' else _mx(hand)))
            ga = grip_at(a, anchor, k)
            err = max(err, sum((ga[i] - t[i]) ** 2 for i in range(3)) ** 0.5)
        if err < 0.004:
            break
        top -= err + 0.002
    poses = {}
    # depths: weitere Posen {Name: Tiefe}; negative Tiefe = so viel höher als A (Hände lösen sich, z. B. Klatschen)
    for name, dpt in (('A', top), ('V1', top * 0.66 + low * 0.34), ('V2', top * 0.33 + low * 0.67), ('B', low)) + tuple(
            (depths or {}).items()):
        body, _ = plank(dpt if dpt > 0 else top - dpt, hz, anchor, base, extra=legs, vert=vert, twist=twist)
        out = dict(body)
        if 'L' in sides:
            out.update(reach(out, anchor, 'L', tl, pole, hand=hand, near=poses.get('A')))
        if 'R' in sides:
            out.update(reach(out, anchor, 'R', tr, _mx(pole), hand=_mx(hand), near=poses.get('A')))
        poses[name] = out
    props = props(tl, tr) if callable(props) else props
    M[mid] = merge(cam or PUSH, {'anchor': anchor, 'ground': ground, 'hold': hold, 'props': props or [], 'poses': poses,
                                 'seq': seq or [['A', 'B', 20, ['V1', 'V2']], ['B', 'B', 4], ['B', 'A', 14, ['V2', 'V1']],
                                                ['A', 'A', 6]]}, extra or {})
    return poses


pushup('m-pushup')                                            # Hände etwas weiter als schulterbreit
pushup('m-pushup-wide', half=0.36, pole=POLE_PUSH_WIDE)
pushup('m-pushup-close', half=0.14, pole=POLE_PUSH_TUCK)      # enger als schulterbreit, Ellbogen am Körper
pushup('m-pushup-diamond', half=0.05, hy=0.10, pole=POLE_PUSH_TUCK, hand=[0.25, -0.95, -0.04])  # Hände als Raute unter der Brust
# Knie am Boden: Knie, Hüfte und Schultern in einer Linie, Unterschenkel liegen hinten, Füße leicht angehoben
KNEES = merge(dirs(shinL=[0, 1, 0.05], shinR=[0, 1, 0.05], footL=[0, 1, -0.15], footR=[0, 1, -0.15]))
pushup('m-pushup-knee', anchor=['knees', [0, 0.25, 0.075]], legs=KNEES)


def bench_under(top, y0, y1, w=0.45):
    """Kasten bzw. Bank quer unter Händen oder Füßen, Oberkante top, von y0 bis y1."""
    return {'t': 'box', 'loc': [0, (y0 + y1) / 2, top / 2], 'scale': [w, abs(y1 - y0) / 2, top / 2], 'color': '#2A3142'}


# erhöht (Hände auf Bank oder Kasten): Brust zur Kante
pushup('m-pushup-incline', half=0.28, hz=0.45 + 0.072, low=0.12, vert=0.4, props=lambda l, r: [bench_under(0.45, l[1] + 0.05, l[1] - 0.32)])
# erhöht an der Stange (Multipresse): Hände eng, schulterbreit, weit, Untergriff; Brust zur Stange
SMITH_BAR = lambda l, r: [{'t': 'box', 'loc': [0, l[1], 0.78], 'scale': [0.75, 0.016, 0.016], 'color': '#B8BEC9'}] + [
    {'t': 'box', 'loc': [x, l[1] + 0.02, 1.1], 'scale': [0.035, 0.035, 1.1], 'color': '#252B3A'} for x in (-0.8, 0.8)]
for mid, half, pole in (('m-pushup-bar-close', 0.07, POLE_PUSH_TUCK), ('m-pushup-bar', 0.22, POLE_PUSH),
                        ('m-pushup-bar-wide', 0.36, POLE_PUSH_WIDE), ('m-pushup-bar-reverse', 0.22, POLE_PUSH_TUCK)):
    pushup(mid, half=half, hz=0.80, low=0.10, pole=pole, hand=None, vert=0.4,
           props=SMITH_BAR, cam={'cam': [2.6, -1.9, 1.2], 'target': [0, 0.1, 0.55], 'lens': 44})
# Füße erhöht auf der Bank (je höher, desto schwerer)
pushup('m-pushup-decline', toe=(0, 0.85, 0.45 + 0.05), props=[bench_under(0.45, 0.62, 1.05, w=0.2)])
# Füße auf dem Gymnastikball
pushup('m-pushup-ball', toe=(0, 0.85, 0.62), props=[{'t': 'ball', 'r': 0.31, 'loc': [0, 0.88, 0.31]}])
# Defizit: Hände auf zwei Blöcken, eineinhalb Schulterbreiten, Brust unter Handhöhe zwischen die Blöcke
BLOCK_H = 0.14
pushup('m-pushup-deficit', half=0.34, hz=BLOCK_H + 0.072, low=-0.02, pole=POLE_PUSH,
       props=lambda l, r: [{'t': 'box', 'loc': [x[0], x[1], BLOCK_H / 2], 'scale': [0.07, 0.11, BLOCK_H / 2], 'color': '#33405A'}
                           for x in (l, r)])
# auf Kurzhanteln: Hände an den Griffen der am Boden stehenden Hanteln, Brust tiefer als normal
pushup('m-pushup-db', half=0.25, hz=0.075, low=0.13, hand=[0, -1, 0.0], props=[{'t': 'dumbbells', 'axis': 'y'}])
# Parallettes: Griffe längs, Ellbogen am Körper
pushup('m-pushup-parallettes', half=0.24, hz=0.20, low=0.10, pole=POLE_PUSH_TUCK, hand=[0, -1, 0.0],
       props=lambda l, r: [{'t': 'box', 'loc': [x[0], x[1], 0.09], 'scale': [0.016, 0.2, 0.016], 'color': '#B8BEC9'} for x in (l, r)] +
       [{'t': 'box', 'loc': [x[0], x[1] + dy, 0.05], 'scale': [0.02, 0.02, 0.05], 'color': '#252B3A'} for x in (l, r) for dy in (-0.17, 0.17)])
# eng auf einer senkrecht stehenden Kurzhantel
UPRIGHT_DB = lambda l, r: [{'t': 'box', 'loc': [0, l[1], z], 'scale': [0.075, 0.075, 0.022], 'color': '#1A1F2B'} for z in (0.022, 0.318)] + [
    {'t': 'box', 'loc': [0, l[1], 0.17], 'scale': [0.016, 0.016, 0.13], 'color': '#B8BEC9'}]
pushup('m-pushup-on-db', half=0.06, hz=0.34 + 0.072, low=0.12, vert=0.7, pole=POLE_PUSH_TUCK, hand=[0.35, -0.9, -0.04], props=UPRIGHT_DB)
# auf den Fingerspitzen, Hände unter den Schultern
pushup('m-pushup-finger', half=0.2, hz=0.11, hand=[0, -0.25, -1])
# Pseudo-Planche: Hände neben der Hüfte, Finger leicht nach außen, Schultern bleiben vor den Händen
pushup('m-pushup-planche', half=0.22, hy=0.22, pole=POLE_PUSH_TUCK, hand=[0.45, -0.88, -0.04])
# mit Hantelscheibe auf dem oberen Rücken
pushup('m-pushup-weighted', props=[{'t': 'plate', 'at': 'chest', 'off': [0, 0.0, 0.12], 'side': True, 'r': 0.2}])
# an der Wand: stehend, Hände auf Schulterhöhe an der Wand, gerader Körper lehnt bis die Nase fast die Wand berührt


def rot_about(p, c, deg):
    """Punkt p um die Hochachse durch c drehen (Grad, gegen den Uhrzeigersinn von oben)."""
    import math
    r = math.radians(deg); dx, dy = p[0] - c[0], p[1] - c[1]
    return [c[0] + dx * math.cos(r) - dy * math.sin(r), c[1] + dx * math.sin(r) + dy * math.cos(r), p[2]]


def _floor_hands(half=0.25, twist=0.0, toe=(0, 0.8, 0.065)):
    """Handziele einer Liegestützposition, um die Fußspitzen gedreht."""
    ref = M['m-pushup']['poses']['A']
    y = grip_at(ref, ['toes', list(toe)], 'L')[1]
    return rot_about([half, y, 0.072], toe, twist), rot_about([-half, y, 0.072], toe, twist)


from lib import grip_at  # noqa: E402

# Klatsch-Liegestütz: explosiv hoch, Hände lösen sich, Klatschen vor der Brust, weich landen
P = pushup('m-pushup-clap', half=0.3, depths={'C': -0.10})
c = P['C']
M['m-pushup-clap']['poses']['C'] = merge(c, both_reach(c, M['m-pushup-clap']['anchor'],
                                                     chest_targets(c, M['m-pushup-clap']['anchor'], 0.30, -0.06, 0.03),
                                                     [1, 0.3, 0.2], near=c))
M['m-pushup-clap']['seq'] = [['A', 'B', 18, ['V1', 'V2']], ['B', 'B', 2], ['B', 'C', 7], ['C', 'C', 3], ['C', 'A', 7],
                             ['A', 'A', 8]]


# Uhr: aus der unteren Position abspringen, Hände 30 bis 45 cm zur Seite versetzen (Körper dreht um die Füße)
def _turned(mid, deg, half=0.25):
    tl, tr = _floor_hands(half, deg)
    return pushup(mid + '-tmp', hands=(tl, tr), twist=deg, depths={'C': -0.08})


P0, P30 = _turned('m-pushup-clock', 0), _turned('m-pushup-clock', 18)
PM = _turned('m-pushup-clock', 9)
M['m-pushup-clock'] = merge(M['m-pushup-clock-tmp'], {'poses': {
    'A': P0['A'], 'V1': P0['V1'], 'V2': P0['V2'], 'B': P0['B'], 'C': merge(PM['C'], {}),
    'A2': P30['A'], 'W1': P30['V1'], 'W2': P30['V2'], 'B2': P30['B']}, 'seq': [
    ['A', 'B', 16, ['V1', 'V2']], ['B', 'C', 7], ['C', 'A2', 7], ['A2', 'A2', 4], ['A2', 'B2', 16, ['W1', 'W2']],
    ['B2', 'C', 7], ['C', 'A', 7], ['A', 'A', 4]]})
for k in ('m-pushup-clock-tmp',):
    M.pop(k)
for k in [k for k in M if k.endswith('-tmp')]:
    M.pop(k)
# Hände in der Luft mittig unter der Brust
c = M['m-pushup-clock']['poses']['C']
M['m-pushup-clock']['poses']['C'] = merge(c, both_reach(c, M['m-pushup-clock']['anchor'],
                                                      chest_targets(c, M['m-pushup-clock']['anchor'], 0.40, -0.05, 0.22),
                                                      [1, 0.6, 0.6], near=c))

# von Seite zu Seite: Gewicht nach rechts, Brust über der rechten Hand senken; zurück zur Mitte; dann links
SIDE_HALF = 0.40
Lp = pushup('m-pushup-side-tmp', hands=_floor_hands(SIDE_HALF), twist=9)
Rp = pushup('m-pushup-side-tmp', hands=_floor_hands(SIDE_HALF), twist=-9)
Cp = pushup('m-pushup-side-tmp', hands=_floor_hands(SIDE_HALF))
M['m-pushup-side'] = merge(M.pop('m-pushup-side-tmp'), {'poses': {
    'A': Cp['A'], 'RA': Rp['A'], 'RV1': Rp['V1'], 'RV2': Rp['V2'], 'RB': Rp['B'],
    'LA': Lp['A'], 'LV1': Lp['V1'], 'LV2': Lp['V2'], 'LB': Lp['B']}, 'seq': [
    ['A', 'RA', 8], ['RA', 'RB', 16, ['RV1', 'RV2']], ['RB', 'RA', 12, ['RV2', 'RV1']], ['RA', 'A', 8],
    ['A', 'LA', 8], ['LA', 'LB', 16, ['LV1', 'LV2']], ['LB', 'LA', 12, ['LV2', 'LV1']], ['LA', 'A', 8]]})
# Scheibenwischer: Gewicht weit zu einer Seite, nur dieser Ellbogen beugt, der andere Arm bleibt gestreckt
Wl = pushup('m-wipers-tmp', hands=_floor_hands(0.33), twist=10, depths={'W': 0.36})
Wr = pushup('m-wipers-tmp', hands=_floor_hands(0.33), twist=-10, depths={'W': 0.36})
Wc = pushup('m-wipers-tmp', hands=_floor_hands(0.33))
M['m-pushup-wipers'] = merge(M.pop('m-wipers-tmp'), {'poses': {'A': Wc['A'], 'L': Wl['W'], 'R': Wr['W']}, 'seq': [
    ['A', 'L', 20], ['L', 'L', 8], ['L', 'A', 16], ['A', 'R', 20], ['R', 'R', 8], ['R', 'A', 16]]})

# drei Punkte: ein Fuß etwa 5 cm angehoben (Zehen zeigen nach unten), Hüfte ruhig; dann der andere Fuß
toes_ref = fk(M['m-pushup']['poses']['A'], M['m-pushup']['anchor'])
FOOT = {s: list(toes_ref['foot' + s][1]) for s in 'LR'}
up_r = pushup('m-3p-tmp', anchor=['foot' + 'L', FOOT['L']], base=merge(STRAIGHT, leg(-4, sides='R')))
up_l = pushup('m-3p-tmp', anchor=['foot' + 'R', FOOT['R']], base=merge(STRAIGHT, leg(-4, sides='L')))
for p in up_l.values():  # gleiche Befestigung am linken Fuß wie oben, rechter Fuß bleibt an seinem Punkt
    f = fk(p, ['footL', FOOT['L']])['footR'][1]
    p.update(dx=FOOT['R'][0] - f[0], dy=FOOT['R'][1] - f[1], dz=FOOT['R'][2] - f[2])
M['m-pushup-three-point'] = merge(M.pop('m-3p-tmp'), {'anchor': ['footL', FOOT['L']], 'poses': {
    'A': up_r['A'], 'V1': up_r['V1'], 'V2': up_r['V2'], 'B': up_r['B'],
    'C': up_l['A'], 'W1': up_l['V1'], 'W2': up_l['V2'], 'D': up_l['B']}, 'seq': [
    ['A', 'B', 20, ['V1', 'V2']], ['B', 'A', 14, ['V2', 'V1']], ['A', 'C', 10],
    ['C', 'D', 20, ['W1', 'W2']], ['D', 'C', 14, ['W2', 'W1']], ['C', 'A', 10]]})

# einarmig: Füße weiter auseinander, Arbeitshand unter der Schulter, freie Hand auf dem Rücken
BEHIND_L = dirs(upperarmL=[0.15, 0.45, -0.88], forearmL=[-1, 0.35, 0.05], handL=[-1, 0.3, 0])
pushup('m-pushup-one-arm', half=0.12, sides='R', low=0.17, base=merge(torso(0, head=-14), leg(0, spread=12), BEHIND_L),
       anchor=['toes', [0, 0.8, 0.065]], pole=[0.6, 0.8, 0.5])

# eng und weit im Wechsel: eine Wiederholung mit weiten, eine mit engen Händen
Wd = pushup('m-cw-tmp', half=0.38, pole=POLE_PUSH_WIDE)
Cl = pushup('m-cw-tmp', half=0.13, pole=POLE_PUSH_TUCK)
M['m-pushup-close-wide'] = merge(M.pop('m-cw-tmp'), {'poses': {
    'A': Wd['A'], 'V1': Wd['V1'], 'V2': Wd['V2'], 'B': Wd['B'], 'C': Cl['A'], 'W1': Cl['V1'], 'W2': Cl['V2'], 'D': Cl['B']},
    'seq': [['A', 'B', 18, ['V1', 'V2']], ['B', 'A', 13, ['V2', 'V1']], ['A', 'C', 10],
            ['C', 'D', 18, ['W1', 'W2']], ['D', 'C', 13, ['W2', 'W1']], ['C', 'A', 10]]})

# an Ringen knapp über dem Boden bzw. an Schlingen: Gurte von oben zu den Händen
def straps(top_y, h=2.3, band=False):
    return lambda l, r: [{'t': 'line', 'from': [x[0], top_y if top_y is not None else x[1], h], 'to': 'hand' + s, 'r': 0.012}
                         for x, s in ((l, 'L'), (r, 'R'))] + [{'t': 'handle', 'hand': 'L'}, {'t': 'handle', 'hand': 'R'}]


pushup('m-pushup-rings', half=0.25, hz=0.14, low=0.17, hand=None, pole=POLE_PUSH, props=straps(None),
       cam={'cam': [2.6, -1.9, 1.3], 'target': [0, 0.1, 0.5], 'lens': 40})
# Schlingentrainer: Körper möglichst waagrecht, Arme gestreckt, senken bis die Ellbogen über 90 Grad beugen
pushup('m-pushup-suspended', half=0.26, hz=0.42, low=0.10, vert=0.7, hand=None, pole=POLE_PUSH, props=straps(None),
       cam={'cam': [2.6, -1.9, 1.3], 'target': [0, 0.1, 0.55], 'lens': 40})


# ---------- Pike, Hindu, Handstand und Wand ----------
def bent(t, l, head=None, extra=None):
    """Körper an der Hüfte geknickt: Rumpf t Grad nach vorn geneigt, Beine l Grad (negativ = nach hinten), Füße
    auf den Fußballen."""
    return merge(torso(t, head=t - 25 if head is None else head), leg(l), dirs(footL=[0, -0.45, -0.9], footR=[0, -0.45, -0.9]),
                 extra or {})


def with_hands(body, anchor, tl, tr, pole, hand=FINGERS_FWD, near=None):
    out = dict(body)
    out.update(reach(out, anchor, 'L', tl, pole, hand=hand, near=near))
    out.update(reach(out, anchor, 'R', tr, _mx(pole), hand=_mx(hand), near=near))
    return out


def search(f, lo, hi, goal, n=36):
    """Wert x in [lo, hi], bei dem f(x) = goal (f monoton)."""
    up = f(hi) > f(lo)
    for _ in range(n):
        m = (lo + hi) / 2
        if (f(m) < goal) == up:
            lo = m
        else:
            hi = m
    return (lo + hi) / 2


def _dist(a, b):
    return sum((a[i] - b[i]) ** 2 for i in range(3)) ** 0.5


PIKE_AN = ['toes', [0, 0.42, 0.065]]
PIKE_HANDS = ([0.24, -0.45, 0.072], [-0.24, -0.45, 0.072])


def pike_pose(l, goal_arm=None, head_z=None, pole=[0.8, 0.9, 0.4], hands=PIKE_HANDS, anchor=PIKE_AN, near=None):
    """Beine l Grad nach hinten, Rumpf so geneigt, dass die Arme gestreckt die Hände erreichen (goal_arm) bzw. der
    Scheitel auf Höhe head_z steht (Ellbogen gebeugt)."""
    tl, tr = hands
    if head_z is None:
        f = lambda t: _dist(fk(bent(t, l), anchor)['upperarmL'][0], tl)
        tmin = min(range(95, 178, 3), key=f)  # zwei Lösungen: die mit dem flacheren Rumpf (Kopf über dem Boden)
        t = search(f, 95, tmin, goal_arm or 0.555)
    else:
        f = lambda t: fk(bent(t, l), anchor)['head'][1][2]
        t = search(f, 95, 179, head_z)
    return with_hands(bent(t, l), anchor, tl, tr, pole, near=near)


PK_A = pike_pose(-32)
PK_B = pike_pose(-32, head_z=0.19, near=PK_A)
PK_V = pike_pose(-32, head_z=0.40, near=PK_A)
PIKE_CAM = {'cam': [2.7, -2.1, 1.25], 'target': [0, 0.05, 0.5], 'lens': 44}
M['m-pike-pushup'] = merge(PIKE_CAM, {'anchor': PIKE_AN, 'ground': 'clamp', 'hold': 'none', 'poses': {'A': PK_A, 'V': PK_V, 'B': PK_B},
                                   'seq': [['A', 'B', 22, ['V']], ['B', 'B', 4], ['B', 'A', 16, ['V']], ['A', 'A', 6]]})

# Hindu: V, Brust nah am Boden nach vorn schwingen, Arme strecken, Brust hoch und Blick nach oben (Hüfte knapp über
# dem Boden), zurück in den V; Hände und Füße bleiben stehen
HN_AN = ['toes', [0, 0.8, 0.065]]
HN_HANDS = _floor_hands(0.27)
HN_V = pike_pose(-49, hands=HN_HANDS, anchor=HN_AN)
HN_DIVE = pike_pose(-55, head_z=0.22, hands=HN_HANDS, anchor=HN_AN, near=HN_V, pole=[1, 0.8, 0.5])
LOW = merge(torso(88, head=60), leg(-84), dirs(footL=[0, -0.3, -0.95], footR=[0, -0.3, -0.95]))
HN_SWOOP = with_hands(LOW, HN_AN, *HN_HANDS, [1, 0.8, 0.6], near=HN_DIVE)


def cobra(t):
    return merge(torso(t, spine=t + 12, chest=t - 8, head=t - 45), leg(-84), dirs(footL=[0, -0.3, -0.95], footR=[0, -0.3, -0.95]))


ct = search(lambda t: _dist(fk(cobra(t), HN_AN)['upperarmL'][0], HN_HANDS[0]), 20, 85, 0.555)
HN_UP = with_hands(cobra(ct), HN_AN, *HN_HANDS, [0.6, 1, 0], near=HN_SWOOP)
M['m-hindu-pushup'] = merge(PUSH, {'anchor': HN_AN, 'ground': 'clamp', 'hold': 'none',
                                   'poses': {'A': HN_V, 'D': HN_DIVE, 'S': HN_SWOOP, 'C': HN_UP},
                                   'seq': [['A', 'D', 18], ['D', 'S', 12], ['S', 'C', 14], ['C', 'C', 10], ['C', 'A', 26, ['S']],
                                           ['A', 'A', 8]]})

# Handstand-Liegestütz: Rücken zur Wand, kopfüber mit gestreckten Armen, Fersen an der Wand; langsam senken, bis der
# Kopf fast den Boden berührt, und wieder hochdrücken
from lib import arm, tilt  # noqa: E402
HS_BASE = merge(torso(0, head=12), leg(0), arm(180, spread=-8))
HS_HANDS = ([0.24, -0.05, 0.072], [-0.24, -0.05, 0.072])


def handstand(depth):
    """Kopfüber (Gesicht zeigt nach +y, Wand hinter dem Rücken bei −y), Schultern depth über den Händen."""
    body = tilt(HS_BASE, gx=182)
    r = fk(body, ['hands', [0, -0.05, 0.072]])
    sh = r['upperarmL'][0]
    root = list(r['root'][1])  # Befestigung 'root' = Ende des Beckenknochens
    root[2] -= (sh[2] - 0.072) - depth
    return body, ['root', root]


hs_a, an_a = handstand(0.53)
M['m-hspu'] = merge({'cam': [2.6, 1.6, 1.2], 'target': [0, -0.05, 0.85], 'lens': 44}, {
    'anchor': an_a, 'ground': 'clamp', 'hold': 'none', 'props': [
        {'t': 'box', 'loc': [0, -0.34, 1.3], 'scale': [0.9, 0.05, 1.3], 'color': '#2A3142'}]})
HS = {}
for name, dpt in (('A', None), ('V', 0.42), ('B', 0.31)):
    body, an = handstand(0.53 if dpt is None else dpt)
    shift = [an[1][i] - an_a[1][i] for i in range(3)]
    p = merge(body, {'dx': shift[0], 'dy': shift[1], 'dz': shift[2]})
    HS[name] = with_hands(p, an_a, *HS_HANDS, [0.7, 1, 0], hand=[0, 1, -0.06], near=HS.get('A'))
M['m-hspu']['poses'] = HS
M['m-hspu']['seq'] = [['A', 'B', 30, ['V']], ['B', 'B', 4], ['B', 'A', 24, ['V']], ['A', 'A', 8]]

# an der Wand: stehend eine Armlänge vor der Wand, Hände schulterbreit auf Schulterhöhe; gerader Körper lehnt zur Wand,
# bis die Nase sie fast berührt
WALL_AN = ['toes', [0, -0.05, 0.045]]
FLAT_FEET = dirs(footL=[0, -1, -0.12], footR=[0, -1, -0.12])


def wall_body(g):
    return merge(tilt(STRAIGHT, gx=g), FLAT_FEET)


wa = wall_body(6)
sh = fk(wa, WALL_AN)['upperarmL'][0]
WALL_Y = sh[1] - 0.58
W_HANDS = ([0.22, WALL_Y + 0.03, sh[2] - 0.03], [-0.22, WALL_Y + 0.03, sh[2] - 0.03])
gb = search(lambda g: fk(wall_body(g), WALL_AN)['head'][0][1], 6, 50, WALL_Y + 0.17)
WALL = {}
for name, g in (('A', 6), ('V', (6 + gb) / 2), ('B', gb)):
    WALL[name] = with_hands(wall_body(g), WALL_AN, *W_HANDS, [0.7, 0.5, -0.8], hand=[0, -0.2, 1], near=WALL.get('A'))
M['m-pushup-wall'] = merge(FRONT, {'anchor': WALL_AN, 'ground': 'clamp', 'hold': 'none', 'poses': WALL,
                                   'cam': [2.7, -1.0, 1.3], 'target': [0, -0.2, 0.95], 'lens': 44,
                                   'props': [{'t': 'box', 'loc': [0, WALL_Y - 0.04, 1.2], 'scale': [0.9, 0.04, 1.2], 'color': '#2A3142'}],
                                   'seq': [['A', 'B', 22, ['V']], ['B', 'B', 4], ['B', 'A', 16, ['V']], ['A', 'A', 6]]})


# ---------- Dips ----------
# Hände fest auf Holmen, Ringen, Griffen oder der Bankkante; der Körper wird über die Lage der Schultern gestellt
# (Befestigung am Becken, Verschiebung je Pose über dx/dy/dz), die Arme über reach.
def place(body, anchor0, shoulders):
    """Pose so verschieben, dass die Mitte der Schultern bei shoulders liegt (Befestigung anchor0 bleibt gleich)."""
    s = _shoulders(body, anchor0)
    return merge(body, {'dx': shoulders[0] - s[0], 'dy': shoulders[1] - s[1], 'dz': shoulders[2] - s[2]})


DIP_AN = ['root', [0, 0, 1.0]]
BAR_Z = 1.22
DIP_HANDS = ([0.25, 0.0, BAR_Z + 0.03], [-0.25, 0.0, BAR_Z + 0.03])
DIP_LEGS = leg(-8, -75, -60)  # Knie gebeugt, Füße hinten, frei in der Luft
BARS = [{'t': 'box', 'loc': [sx * 0.25, 0.0, BAR_Z], 'scale': [0.022, 0.42, 0.022], 'color': '#B8BEC9'} for sx in (-1, 1)] + [
    {'t': 'box', 'loc': [sx * 0.25, y, BAR_Z / 2], 'scale': [0.03, 0.03, BAR_Z / 2], 'color': '#252B3A'} for sx in (-1, 1)
    for y in (-0.38, 0.38)]


def dips(mid, lean=5, lean_b=None, pole=[0.3, 1, 0.1], drop=0.30, fwd=0.0, props=BARS, hands=DIP_HANDS, hand=None,
         legs=DIP_LEGS, seq=None, cam=None, poses=None, extra=None):
    """A: Arme gestreckt, Schultern über den Händen; B: so weit gesenkt, dass der Ellbogen etwa 90 Grad hat (drop),
    Rumpf um lean bzw. lean_b nach vorn geneigt, Schultern fwd vor den Händen."""
    tl, tr = hands
    out = {}
    for name, t, d, f in (('A', lean, 0.0, 0.0), ('V', (lean + (lean_b or lean)) / 2, drop / 2, fwd / 2),
                          ('B', lean_b or lean, drop, fwd)):
        body = merge(torso(t, head=t - 8), legs)
        sh = [0, (tl[1] + tr[1]) / 2 - f, tl[2] + (0.53 if name == 'A' else 0.53 - d)]
        if name == 'A':
            sh[1] += 0.02
        p = place(body, DIP_AN, sh)
        out[name] = with_hands(p, DIP_AN, tl, tr, pole, hand=hand, near=out.get('A'))
    M[mid] = merge(cam or DIP, {'anchor': DIP_AN, 'ground': 'clamp', 'hold': 'none', 'props': props, 'poses': poses or out,
                                'seq': seq or [['A', 'B', 22, ['V']], ['B', 'B', 4], ['B', 'A', 16, ['V']], ['A', 'A', 8]]},
                   extra or {})
    return out


dips('m-dip-chest', lean=18, lean_b=32, pole=[0.8, 1, 0.1], fwd=0.10)   # Brust: etwa 30 Grad vorgeneigt, Ellbogen leicht außen
dips('m-dip-triceps', lean=4, pole=[0.25, 1, 0.05])                       # Trizeps: aufrecht, Ellbogen eng
dips('m-dip-bars', lean=10, lean_b=14, pole=[0.4, 1, 0.1], fwd=0.04)     # an parallelen Holmen, ruhig ohne Schwung
# Ringe: Gurte von oben, Ringe frei; Halten: gestreckte Arme, Ringe leicht nach außen gedreht, leichte Hohlkörperspannung
RINGS = [{'t': 'line', 'from': [sx * 0.27, 0.0, 2.6], 'to': 'hand' + s, 'r': 0.012} for s, sx in (('L', 1), ('R', -1))] + [
    {'t': 'handle', 'hand': 'L', 'axis': 'y'}, {'t': 'handle', 'hand': 'R', 'axis': 'y'}]
dips('m-dip-rings', lean=10, lean_b=16, pole=[0.4, 1, 0.1], fwd=0.04, props=RINGS, hand=[0.1, -0.2, -1])
HOLLOW = merge(leg(10, 10, 20, spread=2))
P = dips('m-ring-support', lean=-4, props=RINGS, hand=[0.25, -0.1, -1], legs=HOLLOW)
M['m-ring-support']['poses'] = {'A': P['A']}
M['m-ring-support']['seq'] = [['A', 'A', 120]]
# Dip-Maschine mit Unterstützung: kniend auf dem Polster, das mit dem Körper mitgeht
KNEEL_LEGS = merge(leg(0, -90, -100))
KNEE_PAD = [{'t': 'line', 'from': {'at': 'thighL', 'off': [0.16, 0.12, -0.07]}, 'to': {'at': 'thighR', 'off': [-0.16, 0.12, -0.07]},
             'r': 0.07}, {'t': 'line', 'from': {'at': 'thighL', 'off': [0.0, 0.12, -0.07]}, 'to': [0, 0.6, 0.0], 'r': 0.03}]
MACH_POSTS = [{'t': 'box', 'loc': [sx * 0.3, 0.05, 0.7], 'scale': [0.035, 0.035, 0.7], 'color': '#252B3A'} for sx in (-1, 1)] + [
    {'t': 'box', 'loc': [sx * 0.28, -0.05, BAR_Z], 'scale': [0.02, 0.12, 0.02], 'color': '#B8BEC9'} for sx in (-1, 1)]
MACH_HANDS = ([0.28, -0.08, BAR_Z + 0.03], [-0.28, -0.08, BAR_Z + 0.03])
dips('m-dip-assisted', lean=10, lean_b=16, pole=[0.5, 1, 0.1], fwd=0.04, legs=KNEEL_LEGS, hands=MACH_HANDS,
     props=MACH_POSTS + KNEE_PAD)
dips('m-dip-assisted-triceps', lean=3, pole=[0.25, 1, 0.05], legs=KNEEL_LEGS, hands=([0.24, -0.08, BAR_Z + 0.03], [-0.24, -0.08, BAR_Z + 0.03]),
     props=MACH_POSTS + KNEE_PAD)


# Bank-Dips: Hände hinter dem Gesäß auf der Bankkante (Finger nach vorn), Fersen vorn am Boden bzw. auf einer zweiten
# Bank; Ellbogen beugen nach hinten, Hüfte senkt sich vor der Bank
def bench_dip(mid, edge=0.45, heel=(0.11, -0.84, 0.08), drop=0.26, knee_pole=(0, -0.2, 1), props=None, extra=None,
              hand_y=0.08, top=0.52, lean=-4, hands=None):
    tl, tr = hands or ([0.2, hand_y, edge + 0.03], [-0.2, hand_y, edge + 0.03])
    out = {}
    for name, d in (('A', 0.0), ('V', drop / 2), ('B', drop)):
        body = merge(torso(lean, head=lean + 5), leg(80))
        sh = [0, tl[1] - 0.06 + d * 0.15, tl[2] + top - d]
        p = place(body, DIP_AN, sh)
        p = both_stand(p, DIP_AN, list(heel), list(knee_pole), foot=[0, -0.3, 1])
        out[name] = with_hands(p, DIP_AN, tl, tr, [0.2, 1, 0.1], hand=[0, -1, -0.1], near=out.get('A'))
    M[mid] = merge(BENCH_DIP_CAM, {'anchor': DIP_AN, 'ground': 'clamp', 'hold': 'none', 'props': props or [], 'poses': out,
                                   'seq': [['A', 'B', 22, ['V']], ['B', 'B', 4], ['B', 'A', 16, ['V']], ['A', 'A', 8]]},
                   extra or {})
    return out


BENCH_DIP_CAM = {'cam': [2.8, -2.0, 1.2], 'target': [0, -0.25, 0.5], 'lens': 44}
BENCH_BEHIND = {'t': 'box', 'loc': [0, 0.35, 0.225], 'scale': [0.6, 0.25, 0.225], 'color': '#2A3142'}
bench_dip('m-bench-dip', props=[BENCH_BEHIND])
bench_dip('m-bench-dip-benches', heel=(0.1, -0.86, 0.49), drop=0.30, props=[BENCH_BEHIND, {'t': 'box', 'loc': [0, -0.95, 0.21],
                                                                                         'scale': [0.6, 0.15, 0.21], 'color': '#2A3142'}])
bench_dip('m-bench-dip-weighted', heel=(0.1, -0.86, 0.49), drop=0.28, props=[BENCH_BEHIND, {
    't': 'box', 'loc': [0, -0.95, 0.21], 'scale': [0.6, 0.15, 0.21], 'color': '#2A3142'}, {
    't': 'plate', 'at': 'thighL', 'off': [-0.11, 0.2, 0.09], 'side': True, 'r': 0.16}])
# am Boden: Hände hinter dem Körper am Boden, Knie gebeugt, Füße zusammen; Hüfte heben und senken, ohne aufzusetzen
bench_dip('m-floor-dip', edge=0.04, heel=(0.05, -0.55, 0.09), drop=0.12, top=0.55, lean=-40, hand_y=0.16,
          knee_pole=(0, -0.6, 1), extra={'cam': [2.6, -1.9, 0.9], 'target': [0, -0.2, 0.3]})
# Schlingentrainer: Griffe unter den Schultern, Füße vorn am Boden, Knie gebeugt; Hüfte zwischen die Griffe senken
TRX_H = 0.62
bench_dip('m-trx-dip', edge=TRX_H - 0.03, heel=(0.1, -0.70, 0.09), drop=0.28, hand_y=0.0, knee_pole=(0, -0.6, 1),
          hands=([0.24, 0.0, TRX_H], [-0.24, 0.0, TRX_H]),
          props=[{'t': 'line', 'from': [sx * 0.2, 0.05, 2.5], 'to': 'hand' + s, 'r': 0.012} for s, sx in (('L', 1), ('R', -1))] + [
              {'t': 'handle', 'hand': 'L', 'axis': 'y'}, {'t': 'handle', 'hand': 'R', 'axis': 'y'}])


# ---------- Flys (Arme leicht gebeugt auf einem Bogen) ----------
# Hände über Ziele im Rahmen der Brust (front, up, side je Pose); der Ellbogen bleibt leicht gebeugt und zeigt nach
# hinten unten (pole im Rahmen der Brust), so dass der Winkel im Ellbogen gleich bleibt.
def fly(mid, body, anchor, path, pole=(-1, -0.2, 0.4), cam=LYING, props=None, hold='none', seq=None, sides='LR',
        extra=None, ground='none', hand=None, order=None):
    fr = chest_frame(body, anchor)
    out = {}
    for name, (f, u, s) in path.items():
        p = dict(body)
        for k in sides:
            sx = 1 if k == 'L' else -1
            pl = frame_dir(fr, pole[0], pole[1], pole[2] * sx)
            hd = None if hand is None else frame_dir(fr, hand[0], hand[1], hand[2] * sx)
            p.update(reach(p, anchor, k, at(fr, f, u, s * sx), pl, hand=hd, near=out.get(next(iter(path)))))
        out[name] = p
    keys = list(path)
    M[mid] = merge(cam, {'anchor': anchor, 'ground': ground, 'hold': hold, 'props': props or [], 'poses': out,
                         'seq': seq or [[keys[0], keys[-1], 26, keys[1:-1]], [keys[-1], keys[-1], 4],
                                        [keys[-1], keys[0], 22, keys[-2:0:-1]], [keys[0], keys[0], 8]]}, extra or {})
    return out


def arc(a, b, n=1):
    """Zwischenpunkte auf dem Bogen um die Schulter zwischen zwei Handzielen (gleicher Abstand von der Schulterlinie)."""
    import math
    def norm(v):
        k = math.sqrt(sum(c * c for c in v)); return [c / k for c in v], k
    (da, ra), (db, rb) = norm(a), norm(b)
    out = []
    for i in range(1, n + 1):
        t = i / (n + 1)
        d, _ = norm([da[j] * (1 - t) + db[j] * t for j in range(3)])
        out.append([c * (ra * (1 - t) + rb * t) for c in d])
    return out


SHOULDER = 0.17  # halber Abstand der Schultergelenke


def path(*pts, mid=1):
    """Posen A, V…, B aus Start und Ende eines Bogens um das Schultergelenk. Punkte: front aus der Brust, up zum Kopf
    (beides ab der Schulterlinie), side ab der Körpermitte (0 = Hände treffen sich, negativ = kreuzen)."""
    a, b = [(p[0], p[1], p[2] - SHOULDER) for p in pts]
    names = ['A'] + ['V%d' % i for i in range(1, mid + 1)] + ['B']
    vals = [a] + arc(a, b, mid) + [b]
    return {n: (v[0], v[1], v[2] + SHOULDER) for n, v in zip(names, vals)}


# Hände: front, up ab der Schulterlinie, side ab der Körpermitte (Meter; Arm leicht gebeugt, etwa 0,52 lang)
TOP = (0.52, -0.06, 0.15)            # über der Brust, Hände etwa schulterbreit
OPEN = (0.02, -0.06, 0.67)           # seitlich geöffnet, Hände auf Höhe der Brust
FLY_DB = {'hold': 'both', 'axis': 'y'}
fly('m-fly-db', LIE, FLAT['anchor'], path(TOP, OPEN), props=[bench()], extra=merge(FLY_DB, FLAT))
fly('m-fly-db-one', merge(LIE, FREE_L), FLAT['anchor'], path(TOP, OPEN), sides='R', props=[bench()],
    extra={'hold': 'R', 'axis': 'y', **FLAT})
inc_body, inc_an, inc_props = incline_body(30)
fly('m-fly-incline', inc_body, inc_an, path(TOP, OPEN), props=inc_props, cam=LYING_SIDE,
    extra={'hold': 'both', 'axis': 'y', 'target': [0, 0.2, 0.8]})
dec_body, dec_an, dec_props = decline_body()
fly('m-fly-decline', dec_body, dec_an, path(TOP, OPEN), props=dec_props, cam=DECL_CAM, extra=FLY_DB)
# Around the World: Handflächen oben, Arme leicht gebeugt neben den Oberschenkeln, im Halbkreis seitlich über den Kopf
fly('m-around-world', LIE, FLAT['anchor'], {'A': (0.12, -0.48, 0.47), 'V1': (0.08, -0.25, 0.66), 'V2': (0.08, 0.15, 0.66),
                                            'B': (0.12, 0.50, 0.47)},
    props=[bench()], extra=merge({'hold': 'both'}, FLAT))


# Kabel liegend bzw. auf der Schrägbank: Züge unten neben der Bank auf Höhe der Brust
def low_pulleys(y, x=0.95):
    return [{'t': 'line', 'from': [sx * x, y, 0.08], 'to': 'hand' + s} for s, sx in (('L', 1), ('R', -1))] + [
        {'t': 'box', 'loc': [sx * (x + 0.08), y, 1.05], 'scale': [0.08, 0.12, 1.05], 'color': '#252B3A'} for sx in (-1, 1)] + [
        {'t': 'handle', 'hand': 'L', 'axis': 'y'}, {'t': 'handle', 'hand': 'R', 'axis': 'y'}]


fly('m-fly-cable-flat', LIE, FLAT['anchor'], path(TOP, OPEN), props=[bench()] + low_pulleys(0.45),
    extra=merge(FLAT, {'cam': [2.9, -2.6, 1.9], 'target': [0, 0.3, 0.6], 'lens': 42}))
inc45, an45, props45 = incline_body(45)
fly('m-fly-cable-incline', inc45, an45, path((0.52, 0.10, 0.0), (0.02, -0.08, 0.67)), props=props45 + low_pulleys(0.25),
    cam={'cam': [2.9, -2.6, 1.9], 'target': [0, 0.2, 0.8], 'lens': 42})
# im Sitzen mit Rückenlehne: Kabel auf Schulterhöhe, Neutralgriff
SIDE_PULLEYS = lambda z, y=0.25, x=1.0: [{'t': 'line', 'from': [sx * x, y, z], 'to': 'hand' + s} for s, sx in (('L', 1), ('R', -1))] + [
    {'t': 'box', 'loc': [sx * (x + 0.08), y, 1.1], 'scale': [0.08, 0.12, 1.1], 'color': '#252B3A'} for sx in (-1, 1)] + [
    {'t': 'handle', 'hand': 'L', 'axis': 'z'}, {'t': 'handle', 'hand': 'R', 'axis': 'z'}]
SEAT_POLE = (-0.3, -1, 0.5)
fly('m-fly-cable-seated', UPRIGHT, SEAT_AN, path((0.03, -0.02, 0.67), (0.52, -0.06, 0.0)), pole=SEAT_POLE,
    props=MACHINE_SEAT + SIDE_PULLEYS(1.35), cam=HIGH_FRONT, seq=SQUEEZE, extra={'target': [0, -0.1, 1.0]})
# Butterfly (Pec Deck): sitzen, Oberarme waagrecht, Griffe der Hebelarme vor der Brust zusammenführen
LEVERS = [{'t': 'line', 'from': [sx * 0.12, 0.30, 1.75], 'to': 'hand' + s, 'r': 0.02} for s, sx in (('L', 1), ('R', -1))] + [
    {'t': 'handle', 'hand': 'L', 'axis': 'z'}, {'t': 'handle', 'hand': 'R', 'axis': 'z'},
    {'t': 'box', 'loc': [0, 0.36, 1.2], 'scale': [0.12, 0.05, 0.6], 'color': '#252B3A'}]
fly('m-pec-deck', UPRIGHT, SEAT_AN, path((0.02, -0.02, 0.65), (0.48, -0.04, 0.04)), pole=SEAT_POLE,
    props=MACHINE_SEAT + LEVERS, cam=HIGH_FRONT, seq=SQUEEZE, extra={'target': [0, -0.1, 1.0]})
fly('m-pec-deck-narrow', UPRIGHT, SEAT_AN, path((0.02, -0.02, 0.65), (0.50, -0.04, -0.07)), pole=SEAT_POLE,
    props=MACHINE_SEAT + LEVERS, cam=HIGH_FRONT, seq=FLY[::-1], extra={'target': [0, -0.1, 1.0]})
M['m-pec-deck-narrow']['seq'] = [['A', 'B', 22, ['V1']], ['B', 'B', 6], ['B', 'A', 26, ['V1']], ['A', 'A', 2]]

# stehend am Kabelzug: Schrittstellung, Rumpf leicht vorgeneigt
STAND_FLY = merge(torso(12, head=0), leg(18, 0, spread=4, sides='L'), leg(-14, -14, 12, spread=4, sides='R'))
LEAN_FLY = merge(torso(45, head=20), leg(12, 0, spread=6))
SPOLE = (-0.6, -1, 0.5)


def cable_fly(mid, a, b, pulley_z, body=STAND_FLY, seq=SQUEEZE, pole=SPOLE, y=0.35, mid_n=1, sides='LR', extra=None):
    fly(mid, body, STAND_AN, path(a, b, mid=mid_n), pole=pole, props=SIDE_PULLEYS(pulley_z, y=y), cam=HIGH_FRONT, seq=seq,
        ground='clamp', sides=sides, extra=merge({'target': [0, 0, 1.0]}, extra or {}))


cable_fly('m-cable-cross-high', (0.12, 0.18, 0.65), (0.42, -0.30, 0.0), 2.15)          # hoch: von oben seitlich vor den Körper
cable_fly('m-cable-cross-over', (0.04, -0.04, 0.67), (0.50, -0.10, -0.06), 1.45)       # Schulterhöhe, Hände kreuzen
cable_fly('m-cable-high-low', (0.04, -0.02, 0.67), (0.32, -0.42, 0.0), 1.65)           # von Schulterhöhe nach unten zur Hüfte
cable_fly('m-cable-fly-lower', (0.06, 0.28, 0.59), (0.45, -0.24, 0.0), 2.15)           # aus dem Y vor die untere Brust
cable_fly('m-cable-fly-middle', (0.04, -0.04, 0.67), (0.51, -0.08, 0.0), 1.45)         # aus dem T vor die Brustmitte
cable_fly('m-cable-fly-upper', (-0.08, -0.48, 0.41), (0.47, 0.10, 0.0), 0.12)          # von unten vor die obere Brust
cable_fly('m-cable-fly-low', (0.02, -0.46, 0.41), (0.50, -0.06, 0.0), 0.12, seq=FLY[::-1] and None)  # tiefe Züge, vor die Brust
cable_fly('m-cable-fly-bent', (0.06, -0.06, 0.67), (0.46, -0.20, 0.0), 2.15, body=LEAN_FLY)  # weit vorgebeugt
# eiserne Kreuz: aus dem T mit gestreckten Armen seitlich nach unten an den Körper
cable_fly('m-cable-iron-cross', (0.0, 0.02, 0.72), (0.04, -0.52, 0.27), 2.15, body=merge(torso(2), leg(0, spread=8)),
          pole=(-0.2, -0.3, -1))
# einarmig: linke Hand bleibt vorn, rechter Arm öffnet zur Seite und kommt zurück
P = fly('m-cable-fly-single', STAND_FLY, STAND_AN, {'A': (0.50, -0.10, 0.0), 'V1': (0.36, -0.08, 0.53), 'B': (0.04, -0.04, 0.67)},
        pole=SPOLE, props=SIDE_PULLEYS(2.15), cam=HIGH_FRONT, ground='clamp', extra={'target': [0, 0, 1.0]})
for k in ('V1', 'B'):  # links bleibt vorn
    M['m-cable-fly-single']['poses'][k].update({b: P['A'][b] for b in ('upperarmL', 'forearmL', 'handL')})
# Omni: links vom oberen Zug nach unten über den Körper, rechts vom unteren Zug nach oben über den Körper
fr = chest_frame(STAND_FLY, STAND_AN)
OM = {}
for name, l, r in (('A', (0.10, 0.25, 0.60), (0.06, -0.45, -0.52)), ('B', (0.42, -0.30, -0.06), (0.42, 0.10, 0.08))):
    p = dict(STAND_FLY)
    p.update(reach(p, STAND_AN, 'L', at(fr, *l), frame_dir(fr, *SPOLE), near=OM.get('A')))
    p.update(reach(p, STAND_AN, 'R', at(fr, *r), frame_dir(fr, SPOLE[0], SPOLE[1], -SPOLE[2]), near=OM.get('A')))
    OM[name] = p
M['m-cable-omni'] = merge(HIGH_FRONT, {'anchor': STAND_AN, 'ground': 'clamp', 'hold': 'none', 'target': [0, 0, 1.0], 'poses': OM,
                                       'props': [{'t': 'line', 'from': [1.0, 0.35, 2.15], 'to': 'handL'},
                                                 {'t': 'line', 'from': [-1.0, 0.35, 0.12], 'to': 'handR'}] + SIDE_PULLEYS(1.1)[2:],
                                       'seq': FLY[:]})
# Band vom Pfosten hinter dem Körper: aus dem T vor die Brust (Cross-over mit Band)
BAND_POST_BEHIND = [{'t': 'box', 'loc': [0, 0.75, 1.0], 'scale': [0.05, 0.05, 1.0], 'color': '#252B3A'}] + [
    {'t': 'line', 'from': [0, 0.72, 1.35], 'to': 'hand' + s, 'band': True, 'r': 0.009} for s in 'LR'] + [
    {'t': 'handle', 'hand': 'L', 'axis': 'z'}, {'t': 'handle', 'hand': 'R', 'axis': 'z'}]
fly('m-band-cross-over', merge(torso(4), leg(0, spread=8)), STAND_AN, path((0.0, -0.04, 0.69), (0.52, -0.08, 0.0)), pole=SPOLE,
    props=BAND_POST_BEHIND, cam=HIGH_FRONT, ground='clamp', seq=SQUEEZE, extra={'target': [0, 0, 1.0]})
# Reverse Fly mit Band: Gesicht zum Pfosten, gestreckte Arme vorn auf Schulterhöhe nach außen und hinten führen
BAND_POST_FRONT = [{'t': 'box', 'loc': [0, -1.05, 1.0], 'scale': [0.05, 0.05, 1.0], 'color': '#252B3A'}] + [
    {'t': 'line', 'from': [0, -1.0, 1.4], 'to': 'hand' + s, 'band': True, 'r': 0.009} for s in 'LR'] + [
    {'t': 'handle', 'hand': 'L', 'axis': 'z'}, {'t': 'handle', 'hand': 'R', 'axis': 'z'}]
fly('m-band-reverse-fly', merge(torso(2), leg(0, spread=10)), STAND_AN, path((0.55, 0.0, 0.0), (0.0, 0.0, 0.73)),
    pole=(-0.2, -1, 0.1), props=BAND_POST_FRONT, cam=HIGH_FRONT, ground='clamp',
    seq=[['A', 'B', 20, ['V1']], ['B', 'B', 14], ['B', 'A', 24, ['V1']], ['A', 'A', 6]], extra={'target': [0, -0.2, 1.0]})


# Fliegende Bewegung mit Körpergewicht: Liegestützposition auf zwei rollenden SZ-Stangen, Hände rollen nach außen,
# die Brust sinkt zum Boden; zurück bis die Hände wieder schulterbreit sind
EZ_Z = 0.13
EZ_A = pushup('m-ez-tmp', half=0.18, hz=EZ_Z, hand=[0, -1, 0.0])
EZ_B = pushup('m-ez-tmp', half=0.52, hz=EZ_Z, hand=[0, -1, 0.0], low=0.24, pole=POLE_PUSH_WIDE)
EZ_BARS = []
for s, sx in (('L', 1), ('R', -1)):
    EZ_BARS += [{'t': 'line', 'from': {'at': 'hand' + s, 'off': [0, -0.42, -0.025]}, 'to': {'at': 'hand' + s, 'off': [0, 0.42, -0.025]},
                 'r': 0.014}]
    EZ_BARS += [{'t': 'line', 'from': {'at': 'hand' + s, 'off': [0, y, -0.025]}, 'to': {'at': 'hand' + s, 'off': [0, y + 0.04 * (1 if y > 0 else -1), -0.025]},
                 'r': 0.10} for y in (-0.36, 0.36)]
M['m-pushup-roll-fly'] = merge(M.pop('m-ez-tmp'), {'props': EZ_BARS, 'poses': {
    'A': EZ_A['A'], 'V': merge(EZ_A['A'], {}), 'B': EZ_B['B']}, 'seq': [['A', 'B', 30], ['B', 'B', 4], ['B', 'A', 26], ['A', 'A', 8]]})
M['m-pushup-roll-fly']['poses'].pop('V')

# ---------- Bauch- und Rückenlage am Boden ----------
from mobilitaet import T, A as ARM, L as LEG, FLOOR_LONG, HOLD as M_HOLD  # noqa: E402


def rx(v, a):
    """Richtung im Stand um die Querachse mitneigen (a wie die Rumpfneigung: + = nach vorn)."""
    import math
    r = math.radians(-a)
    return [v[0], v[1] * math.cos(r) - v[2] * math.sin(r), v[1] * math.sin(r) + v[2] * math.cos(r)]


def behind_head(lean):
    """Finger hinter dem Kopf verschränkt, Ellbogen zur Seite (Richtungen im Stand, mit dem Oberkörper geneigt)."""
    d = {'upperarmL': [1, 0.2, 0.12], 'forearmL': [-0.78, 0.32, 0.52], 'handL': [-0.9, 0.25, 0.3]}
    out = {}
    for k, v in d.items():
        out[k] = point(k, rx(v, lean))
        out[k[:-1] + 'R'] = point(k[:-1] + 'R', rx([-v[0], v[1], v[2]], lean))
    return out


PR = lambda *parts: tilt(merge(*parts), gx=90)
M['m-butterfly-superman'] = merge(FLOOR_LONG, {'anchor': ['root', [0, 0.1, 0.15]], 'ground': 'floor', 'hold': 'none', 'poses': {
    'A': PR(T(-4, head=-15), LEG('LR', 0, 0, -80), behind_head(-4)),
    'B': PR(T(-30, root=-6, chest=-38, head=-44), LEG('LR', 0, 0, -80), behind_head(-38))},
    'seq': [['A', 'B', 18], ['B', 'B', 24], ['B', 'A', 18], ['A', 'A', 8]]})
# Hüftkreuzen: Rückenlage, Arme seitlich, Knie gebeugt und geschlossen; beide Knie langsam zu einer Seite, Schultern
# bleiben liegen; kurz halten, zur Mitte, dann zur anderen Seite
ARMS_T_FLOOR = ARM('LR', [90, 0, 88])
KNEES_MID = dirs(thighL=[0.05, -0.55, 0.83], thighR=[-0.05, -0.55, 0.83], shinL=[0.03, -0.55, -0.83], shinR=[-0.03, -0.55, -0.83],
                 footL=[0, -1, -0.1], footR=[0, -1, -0.1])


def knees_to(sx):
    return merge({'root': [-90, -28 * sx, 0]}, dirs(
        thighL=[0.72 * sx + 0.05, -0.55, 0.42 - 0.08 * sx], thighR=[0.72 * sx - 0.05, -0.55, 0.42 + 0.08 * sx],
        shinL=[0.55 * sx, -0.55, -0.62], shinR=[0.55 * sx, -0.55, -0.62], footL=[0.2 * sx, -1, -0.1], footR=[0.2 * sx, -1, -0.1]))


SUPINE = merge(torso(-90, head=-85), ARMS_T_FLOOR)
M['m-hip-crossover'] = merge(FLOOR_LONG, {'anchor': ['root', [0, 0.15, 0.12]], 'ground': 'floor', 'hold': 'none', 'poses': {
    'A': merge(SUPINE, KNEES_MID), 'L': merge(SUPINE, knees_to(1)), 'R': merge(SUPINE, knees_to(-1))},
    'seq': [['A', 'L', 26], ['L', 'L', 20], ['L', 'A', 22], ['A', 'R', 26], ['R', 'R', 20], ['R', 'A', 22]]})


# ---------- Spezifikation je Bewegung (Text der Issues) ----------
def sp(start, pose, ruhig, boden):
    return {'start': start, 'pose': pose, 'ruhig': ruhig, 'boden': boden}


BANK = 'Kopf, Schultern und Gesäß liegen auf der Bank, Füße flach am Boden; nichts sinkt in Bank oder Boden ein.'
SCHRAEG = 'Rücken liegt an der Lehne, Gesäß auf dem Sitz, Füße flach am Boden; nichts sinkt ein.'
NEG = 'Rücken liegt auf der Negativbank, Unterschenkel unter der Fußrolle eingehakt; nichts sinkt ein.'
BODEN_RL = 'Kopf, Schultern, Becken und Füße liegen auf dem Boden; die Oberarme setzen unten auf, sinken nicht ein.'
SITZ = 'Gesäß und Rücken am Polster, Füße flach am Boden.'
STEH = 'Beide Füße stehen flach (hinterer Fuß in Schrittstellung auf dem Ballen); nichts sinkt in den Boden.'
STUETZ = 'Hände und Fußspitzen bleiben während der ganzen Bewegung an derselben Stelle; Hände und Füße sinken nicht in den Boden.'
GERADE = 'Körper bleibt eine gerade Linie von Kopf bis Ferse (Hüfte hängt nicht durch und knickt nicht ein).'
DIP_RUHIG = 'Hände bleiben fest auf den Holmen bzw. Griffen; Beine hängen ruhig, kein Schwung.'
FREI = 'Der Körper hängt frei; die Füße berühren den Boden nicht.'
V_TEXT = 'Zwischenstellung auf dem Weg; Hände und Füße bleiben an ihrem Platz.'

press = lambda grip, to: {'A': f'Arme gestreckt, {grip} über der Brust (Schultergelenk).', 'B': f'Ellbogen gebeugt, {to}.'}
SPEC = {
    'm-bench-press': sp('Rückenlage auf der Flachbank, Langhantel etwas weiter als schulterbreit im Obergriff.', press('Stange', 'Stange berührt die Brustmitte, Ellbogen etwa 45 bis 75 Grad vom Körper'), 'Kopf, Gesäß und Füße bleiben liegen; Stange bewegt sich senkrecht.', BANK),
    'm-bench-press-wide': sp('Rückenlage auf der Flachbank, Langhantel deutlich weiter als schulterbreit.', press('Stange', 'Stange an der Brustmitte, Ellbogen weit außen'), 'Gesäß bleibt auf der Bank.', BANK),
    'm-bench-press-close': sp('Rückenlage auf der Flachbank, Langhantel eng (Hände etwa 20 cm auseinander).', press('Stange', 'Stange an der Brustmitte, Ellbogen eng am Körper Richtung Füße'), 'Ellbogen gehen nicht nach außen.', BANK),
    'm-bench-press-narrow-low': sp('Rückenlage auf der Flachbank, enger Griff.', press('Stange', 'Stange an der unteren Brust, Ellbogen eng am Körper'), 'Ellbogen bleiben eng.', BANK),
    'm-bench-press-nipple': sp('Rückenlage auf der Flachbank, Griff weiter als schulterbreit.', press('Stange', 'Stange auf Höhe der Brustwarzen an der Brust'), 'Gesäß bleibt auf der Bank.', BANK),
    'm-bench-press-pause': sp('Rückenlage auf der Flachbank, Griff etwas weiter als schulterbreit.', press('Stange', 'Stange liegt an der Brust; etwa 2 s Pause ohne Abfedern'), 'Während der Pause bewegt sich nichts.', BANK),
    'm-bench-press-neck': sp('Rückenlage auf der Flachbank, Griff weit; Stange über dem Hals.', press('Stange über dem Hals', 'Stange bis knapp an den Hals gesenkt, Ellbogen weit außen'), 'Kopf bleibt liegen.', BANK),
    'm-bench-press-guillotine': sp('Rückenlage auf der Flachbank, Griff weit, Stange über dem Hals.', press('Stange über dem Hals', 'Stange etwa 2,5 cm über dem Hals, Ellbogen weit außen'), 'Kopf bleibt liegen.', BANK),
    'm-bench-press-pins': sp('Rückenlage in einem Rack, Sicherheitsablagen knapp über der Brust.', press('Stange', 'Stange liegt kurz auf den Ablagen knapp über der Brust auf'), 'Gesäß bleibt auf der Bank.', BANK),
    'm-larsen-press': sp('Rückenlage auf der Flachbank, Beine gestreckt vom Boden gehoben.', press('Stange', 'Stange an der Brustmitte'), 'Beine bleiben gestreckt in der Luft, keine Beinarbeit.', 'Kopf, Schultern und Gesäß liegen auf der Bank; Füße frei.'),
    'm-bench-press-arch': sp('Rückenlage mit Hohlkreuz, Füße unter dem Körper aufgestellt, Schulterblätter zusammen.', press('Stange', 'Stange an der unteren Brust, 1 bis 2 s Pause'), 'Hohlkreuz und Fußstellung bleiben.', BANK),
    'm-bench-press-chains': sp('Rückenlage wie beim Bankdrücken, an den Stangenenden hängen Ketten bis zum Boden.', press('Stange', 'Stange an der unteren Brust, Ketten liegen unten zum Teil auf dem Boden'), 'Ketten hängen senkrecht.', BANK),
    'm-bench-press-reverse-band': sp('Rückenlage im Rack, Bänder von oben an den Stangenenden (entlasten unten).', press('Stange', 'Stange an der unteren Brust, Bänder gedehnt'), 'Bänder laufen senkrecht nach oben.', BANK),
    'm-bench-press-bands': sp('Rückenlage, ein Band läuft unter der Bank, Griffe in den Händen.', press('Griffe', 'Griffe an der Brust, Ellbogen etwa 90 Grad'), 'Band bleibt unter der Bank.', BANK),
    'm-bench-press-reverse-close': sp('Rückenlage, enger Untergriff.', press('Stange', 'Stange an der Brustmitte, Ellbogen eng am Körper'), 'Ellbogen bleiben eng.', BANK),
    'm-db-bench': sp('Rückenlage auf der Flachbank, je Hand eine Kurzhantel im Obergriff.', press('Hanteln', 'Hanteln seitlich an der Brust'), 'Hanteln bewegen sich gleichzeitig.', BANK),
    'm-db-bench-neutral': sp('Rückenlage, Kurzhanteln im Neutralgriff (Handflächen zueinander).', press('Hanteln', 'Hanteln seitlich an der Brust, Ellbogen etwa 45 Grad'), 'Griff bleibt neutral.', BANK),
    'm-db-bench-tucked': sp('Rückenlage, Kurzhanteln.', press('Hanteln', 'Hanteln an der Brust, Ellbogen eng am Körper'), 'Ellbogen bleiben eng.', BANK),
    'm-db-bench-underhand': sp('Rückenlage, Kurzhanteln im Untergriff.', press('Hanteln', 'Hanteln an der unteren Brust, Ellbogen eng'), 'Untergriff bleibt.', BANK),
    'm-db-bench-together': sp('Rückenlage, zwei Kurzhanteln aneinandergedrückt.', press('Hanteln aneinander', 'Hanteln aneinander an der unteren Brust'), 'Hanteln bleiben aneinander.', BANK),
    'm-chain-press': sp('Rückenlage auf der Flachbank, Griffe an Ketten in den Händen.', press('Griffe', 'Griffe knapp über der Brust, Ketten liegen teils am Boden'), 'Ketten hängen senkrecht.', BANK),
    'm-db-bench-one': sp('Rückenlage, eine Kurzhantel rechts, linke Hand hält die Bank.', {'A': 'Rechter Arm gestreckt über der Schulter.', 'B': 'Hantel seitlich an der Brust.'}, 'Linke Hand bleibt an der Bank, Rumpf dreht nicht.', BANK),
    'm-incline-press': sp('Schrägbank 30 bis 45 Grad, Langhantel etwas weiter als schulterbreit.', press('Stange', 'Stange an der oberen Brust'), 'Gesäß bleibt auf dem Sitz.', SCHRAEG),
    'm-incline-press-close': sp('Schrägbank, enger Griff.', press('Stange', 'Stange an der oberen Brust, Ellbogen eng'), 'Ellbogen bleiben eng.', SCHRAEG),
    'm-incline-db': sp('Schrägbank, Kurzhanteln im Obergriff.', press('Hanteln', 'Hanteln seitlich an der oberen Brust'), 'Gesäß bleibt auf dem Sitz.', SCHRAEG),
    'm-incline-db-neutral': sp('Schrägbank, Kurzhanteln im Neutralgriff.', press('Hanteln', 'Hanteln seitlich an der oberen Brust, Ellbogen seitlich'), 'Griff bleibt neutral.', SCHRAEG),
    'm-incline-db-45': sp('Schrägbank, Kurzhanteln leicht zueinander gedreht.', press('Hanteln', 'Hanteln an der oberen Brust, Ellbogen 45 bis 60 Grad vom Körper'), 'Gesäß bleibt auf dem Sitz.', SCHRAEG),
    'm-incline-db-hold': sp('Schrägbank, Kurzhanteln.', {'A': 'Arme gestreckt.', 'B': 'Hanteln in der Mitte des Weges (Ellbogen etwa 90 Grad); lange gehalten.'}, 'Während des Haltens bewegt sich nichts.', SCHRAEG),
    'm-decline-press': sp('Negativbank (Kopf tiefer), Beine eingehakt, Langhantel etwas weiter als schulterbreit.', press('Stange', 'Stange an der unteren Brust'), 'Beine bleiben eingehakt.', NEG),
    'm-decline-press-wide': sp('Negativbank, weiter Griff.', press('Stange', 'Stange an der unteren Brust, Ellbogen weit außen'), 'Beine bleiben eingehakt.', NEG),
    'm-decline-db': sp('Negativbank, Kurzhanteln.', press('Hanteln', 'Hanteln seitlich an der unteren Brust'), 'Beine bleiben eingehakt.', NEG),
    'm-floor-press': sp('Rückenlage am Boden, Knie gebeugt, Füße flach; Langhantel.', {'A': 'Arme gestreckt über der Brust.', 'B': 'Oberarme liegen am Boden auf, kurze Pause ohne Aufprallen.'}, 'Becken und Füße bleiben liegen.', BODEN_RL),
    'm-floor-press-chains': sp('Rückenlage am Boden, Langhantel mit Ketten an den Enden.', {'A': 'Arme gestreckt.', 'B': 'Oberarme am Boden, Pause.'}, 'Ketten hängen seitlich zum Boden.', BODEN_RL),
    'm-db-floor-press': sp('Rückenlage am Boden, Kurzhanteln.', {'A': 'Arme gestreckt.', 'B': 'Oberarme am Boden, Pause.'}, 'Becken bleibt liegen.', BODEN_RL),
    'm-floor-press-one': sp('Rückenlage am Boden, ein Gewicht rechts im Neutralgriff, linker Arm liegt seitlich.', {'A': 'Rechter Arm gestreckt.', 'B': 'Rechter Oberarm am Boden.'}, 'Linker Arm bleibt liegen.', BODEN_RL),
    'm-kb-floor-press-one': sp('Rückenlage am Boden, Kettlebell rechts, linker Arm liegt seitlich.', {'A': 'Rechter Arm gestreckt.', 'B': 'Rechter Oberarm am Boden, Kettlebell an der Brust.'}, 'Linker Arm bleibt liegen.', BODEN_RL),
    'm-kb-floor-press-leg-over': sp('Rückenlage, rechtes Bein über das linke gestreckt, linker Arm seitlich zur Stütze; Kettlebell rechts.', {'A': 'Rechter Arm gestreckt.', 'B': 'Rechter Oberarm am Boden.'}, 'Beine und linker Arm bleiben liegen.', 'Rücken, Becken, Beine und linker Arm liegen am Boden.'),
    'm-kb-floor-press-extended': sp('Rückenlage, rechtes Knie gebeugt über die Körpermitte gelegt, linker Arm seitlich; Kettlebell rechts.', {'A': 'Rechter Arm gestreckt.', 'B': 'Rechter Oberarm am Boden.'}, 'Beine bleiben in ihrer Lage.', 'Rücken, Becken und linker Arm liegen am Boden.'),
    'm-kb-floor-press-alt': sp('Rückenlage am Boden, Knie gebeugt, je Hand eine Kettlebell, beide Arme gestreckt.', {'A': 'Beide Arme gestreckt.', 'L': 'Linker Oberarm am Boden, rechter Arm bleibt oben.', 'R': 'Rechter Oberarm am Boden, linker Arm bleibt oben.'}, 'Der jeweils andere Arm bleibt gestreckt oben.', BODEN_RL),
    'm-smith-bench': sp('Rückenlage auf der Flachbank unter der Stange der Multipresse.', press('Stange', 'Stange an der Brustmitte'), 'Stange läuft senkrecht in der Führung.', BANK),
    'm-smith-bench-close': sp('Wie Multipresse Bankdrücken, enger Griff.', press('Stange', 'Stange an der Brustmitte, Ellbogen eng'), 'Ellbogen bleiben eng.', BANK),
    'm-smith-incline': sp('Schrägbank (30 bis 45 Grad) unter der Stange der Multipresse.', press('Stange', 'Stange an der oberen Brust'), 'Stange läuft in der Führung.', SCHRAEG),
    'm-smith-incline-slight': sp('Leicht schräge Bank (etwa 20 Grad) in der Multipresse.', press('Stange', 'Stange an der oberen Brust'), 'Stange läuft in der Führung.', SCHRAEG),
    'm-smith-decline': sp('Negativbank in der Multipresse, Beine eingehakt.', press('Stange', 'Stange an der unteren Brust'), 'Stange läuft in der Führung.', NEG),
    'm-machine-press': sp('Sitzend an der Brustpresse, Griffe auf Brusthöhe.', {'B': 'Griffe an der Brust (Start).', 'A': 'Arme nach vorn fast gestreckt.'}, 'Rücken bleibt am Polster.', SITZ),
    'm-machine-press-low': sp('Sitzend an der Brustpresse, Griffe auf Höhe der unteren Brust.', {'B': 'Griffe an der unteren Brust.', 'A': 'Arme nach vorn fast gestreckt.'}, 'Rücken bleibt am Polster.', SITZ),
    'm-machine-press-incline': sp('Sitzend an der Schrägbrustpresse.', {'B': 'Griffe an der oberen Brust.', 'A': 'Arme schräg nach vorn oben gestreckt.'}, 'Rücken bleibt am Polster.', SITZ),
    'm-machine-press-decline': sp('Sitzend an der Negativ-Brustpresse.', {'B': 'Griffe an der unteren Brust.', 'A': 'Arme schräg nach vorn unten gestreckt.'}, 'Rücken bleibt am Polster.', SITZ),
    'm-machine-press-wide': sp('Sitzend an der Hebel-Brustpresse, Oberarme waagrecht zur Seite.', {'B': 'Griffe seitlich auf Brusthöhe, Ellbogen hoch.', 'A': 'Arme nach vorn gestreckt.'}, 'Rücken bleibt am Polster.', SITZ),
    'm-cable-press-seated': sp('Sitzend mit Rückenlehne, Kabel kommen von hinten auf Schulterhöhe.', {'B': 'Griffe neben der Brust.', 'A': 'Arme nach vorn gestreckt, Griffe vor der Brust zusammen.'}, 'Rücken bleibt an der Lehne.', SITZ),
    'm-cable-press-incline': sp('Sitzend mit Rückenlehne, Kabel von hinten.', {'B': 'Griffe neben der Brust.', 'A': 'Arme schräg nach vorn oben gestreckt.'}, 'Rücken bleibt an der Lehne.', SITZ),
    'm-cable-press-standing': sp('Schrittstellung zwischen zwei Kabeltürmen, Kabel von hinten, Oberarme etwa waagrecht.', {'B': 'Griffe neben der Brust.', 'A': 'Arme nach vorn gestreckt, Griffe vor der Brust zusammen.'}, 'Rumpf und Beine bleiben ruhig.', STEH),
    'm-cable-press-decline-one': sp('Schrittstellung, ein Kabel von hinten oben in der rechten Hand, linke Hand an der Hüfte.', {'B': 'Griff neben der Brust.', 'A': 'Arm schräg nach vorn unten zur Körpermitte gestreckt.'}, 'Linke Hand bleibt an der Hüfte.', STEH),
    'm-svend-press': sp('Aufrecht stehend, zwei Hantelscheiben zwischen den Handflächen vor der Brust zusammengedrückt.', {'B': 'Scheiben an der Brust.', 'A': 'Arme gerade nach vorn gestreckt.'}, 'Handflächen drücken die Scheiben die ganze Zeit zusammen.', 'Füße flach am Boden.'),
}
push = lambda grip, low='Brust knapp über dem Boden, Ellbogen etwa 45 Grad vom Körper': {'A': f'Arme gestreckt, {grip}.', 'B': low + '.'}
SPEC.update({
    'm-pushup': sp('Liegestützposition: Hände etwas weiter als schulterbreit unter den Schultern, Körper gestreckt auf Händen und Fußspitzen.', push('Schultern über den Händen'), GERADE, STUETZ),
    'm-pushup-wide': sp('Liegestützposition mit deutlich weiter als schulterbreiten Händen.', push('Schultern über den Händen', 'Brust knapp über dem Boden, Ellbogen weit außen'), GERADE, STUETZ),
    'm-pushup-close': sp('Liegestützposition, Hände enger als schulterbreit.', push('Schultern über den Händen', 'Brust knapp über dem Boden, Ellbogen eng am Körper'), GERADE, STUETZ),
    'm-pushup-diamond': sp('Liegestützposition, Hände unter der Brust zusammen (Daumen und Zeigefinger bilden eine Raute).', push('Hände unter der Brust', 'Brust an den Händen, Ellbogen eng am Körper'), GERADE, STUETZ),
    'm-pushup-knee': sp('Liegestützposition auf den Knien, Unterschenkel liegen hinten am Boden.', push('Knie, Hüfte und Schultern in einer Linie'), 'Körper gerade von Knie bis Kopf.', 'Hände und Knie bleiben am Platz, Unterschenkel liegen auf.'),
    'm-pushup-incline': sp('Hände auf der Kante einer Bank, etwas weiter als schulterbreit, Füße hinten auf den Ballen.', push('Arme etwa senkrecht zum Körper', 'Brust an der Kante der Bank'), GERADE, 'Hände auf der Bank, Fußballen am Boden bleiben am Platz.'),
    'm-pushup-bar-close': sp('Hände eng nebeneinander auf der Stange der Multipresse, Füße hinten.', push('Körper schräg gestreckt', 'Brust an der Stange'), GERADE, 'Hände an der Stange, Fußballen am Boden bleiben am Platz.'),
    'm-pushup-bar': sp('Hände schulterbreit auf der Stange der Multipresse, Füße hinten.', push('Körper schräg gestreckt', 'Brust an der Stange'), GERADE, 'Hände an der Stange, Fußballen am Boden bleiben am Platz.'),
    'm-pushup-bar-wide': sp('Hände weiter als schulterbreit auf der Stange, Füße hinten.', push('Arme etwa senkrecht zum Körper', 'Brust an der Stange'), GERADE, 'Hände an der Stange, Fußballen am Boden bleiben am Platz.'),
    'm-pushup-bar-reverse': sp('Hände schulterbreit im Untergriff (Handflächen oben) an der Stange, Füße hinten.', push('Körper schräg gestreckt', 'Brust an der Stange, Ellbogen eng'), GERADE, 'Hände an der Stange, Fußballen am Boden bleiben am Platz.'),
    'm-pushup-decline': sp('Liegestütz mit den Fußspitzen auf einer Flachbank, Hände am Boden.', push('Schultern über den Händen'), GERADE, 'Hände am Boden und Fußspitzen auf der Bank bleiben am Platz.'),
    'm-pushup-ball': sp('Liegestütz mit den Fußspitzen auf dem Gymnastikball.', push('Schultern über den Händen'), GERADE, 'Hände am Boden und Fußspitzen auf dem Ball bleiben am Platz.'),
    'm-pushup-deficit': sp('Hände auf zwei Blöcken, eineinhalb Schulterbreiten auseinander.', push('Schultern über den Händen', 'Brust zwischen den Blöcken unter Handhöhe, Ellbogen etwa 45 Grad'), GERADE, 'Hände auf den Blöcken, Fußspitzen am Boden bleiben am Platz.'),
    'm-pushup-db': sp('Hände an den Griffen zweier am Boden stehender Kurzhanteln, schulterbreit.', push('Schultern über den Händen', 'Brust tiefer als beim normalen Liegestütz'), GERADE, 'Hanteln und Fußspitzen bleiben am Platz.'),
    'm-pushup-parallettes': sp('Hände an den Griffen der Parallettes.', push('Schultern über den Händen', 'Brust tief, Ellbogen eng am Körper'), GERADE, 'Parallettes und Fußspitzen bleiben am Platz.'),
    'm-pushup-on-db': sp('Beide Hände eng auf einer senkrecht stehenden Kurzhantel.', push('Hände unter der Brust', 'Brust an den Händen, Ellbogen eng'), GERADE, 'Hantel und Fußspitzen bleiben am Platz.'),
    'm-pushup-finger': sp('Liegestütz auf den Fingerspitzen, Hände unter den Schultern, Finger gespreizt.', push('Gewicht auf Fingerspitzen und Daumen'), GERADE, 'Fingerspitzen und Fußspitzen bleiben am Platz.'),
    'm-pushup-planche': sp('Liegestütz mit den Händen neben der Hüfte, Finger leicht nach außen, Schultern weit vor den Händen.', push('Schultern vor den Händen', 'Brust knapp über dem Boden, Schultern bleiben vor den Händen'), GERADE, STUETZ),
    'm-pushup-weighted': sp('Liegestützposition, eine Hantelscheibe liegt auf dem oberen Rücken.', push('Schultern über den Händen'), GERADE + ' Die Scheibe bleibt liegen.', STUETZ),
    'm-pushup-clap': sp('Liegestützposition, Hände etwas weiter als schulterbreit.', {'A': 'Arme gestreckt.', 'B': 'Brust knapp über dem Boden.', 'C': 'Explosiv abgedrückt: Hände in der Luft, klatschen vor der Brust; danach weich landen.'}, GERADE, 'Fußspitzen bleiben am Platz; die Hände landen wieder an ihrer Stelle.'),
    'm-pushup-clock': sp('Liegestützposition.', {'A': 'Arme gestreckt, Ausgangsstellung.', 'B': 'Brust knapp über dem Boden.', 'C': 'In der Luft: Hände lösen sich, Körper dreht um die Füße.', 'A2': 'Gelandet, Hände etwa 30 bis 45 cm zur Seite versetzt.', 'B2': 'Unten in der neuen Stellung.'}, GERADE, 'Fußspitzen bleiben am Platz; die Hände landen an neuer Stelle.'),
    'm-pushup-side': sp('Liegestützposition mit weiten Händen.', {'A': 'Mitte, Arme gestreckt.', 'RA': 'Gewicht nach rechts verlagert.', 'RB': 'Brust über der rechten Hand gesenkt.', 'LA': 'Gewicht nach links verlagert.', 'LB': 'Brust über der linken Hand gesenkt.'}, GERADE, STUETZ),
    'm-pushup-wipers': sp('Liegestützposition, Hände knapp weiter als schulterbreit.', {'A': 'Mitte, Arme gestreckt.', 'L': 'Gewicht weit nach links, linker Ellbogen gebeugt, rechter Arm gestreckt.', 'R': 'Gewicht weit nach rechts, rechter Ellbogen gebeugt, linker Arm gestreckt.'}, GERADE, STUETZ),
    'm-pushup-three-point': sp('Liegestützposition, Füße hüftbreit; ein Fuß etwa 5 cm angehoben (Zehen nach unten).', {'A': 'Rechter Fuß angehoben, Arme gestreckt.', 'B': 'Brust am Boden, rechter Fuß bleibt oben.', 'C': 'Linker Fuß angehoben.', 'D': 'Brust am Boden, linker Fuß bleibt oben.'}, GERADE + ' Hüfte bleibt ruhig.', 'Hände und der stehende Fuß bleiben am Platz.'),
    'm-pushup-one-arm': sp('Liegestütz auf dem rechten Arm, Hand unter der Schulter, Füße weiter auseinander, linke Hand auf dem Rücken.', push('rechter Arm gestreckt', 'Brust berührt fast den Boden'), GERADE + ' Linke Hand bleibt auf dem Rücken.', 'Rechte Hand und Fußspitzen bleiben am Platz.'),
    'm-pushup-close-wide': sp('Liegestützposition.', {'A': 'Hände weit, Arme gestreckt.', 'B': 'Brust knapp über dem Boden (weit).', 'C': 'Hände eng, Arme gestreckt.', 'D': 'Brust knapp über dem Boden (eng).'}, GERADE, 'Fußspitzen bleiben am Platz; die Hände wechseln zwischen den Wiederholungen ihre Stelle.'),
    'm-pushup-rings': sp('Ringe knapp über dem Boden, schulterbreit; Liegestützposition an den Ringen.', push('Ringe unter den Schultern', 'Brust knapp über den Ringen, Ellbogen etwa 45 Grad'), GERADE + ' Ringe wandern nicht nach außen.', 'Ringe und Fußspitzen bleiben am Platz.'),
    'm-pushup-suspended': sp('Schlingentrainer, je Hand ein Griff, Körper möglichst waagrecht.', push('Körper gestreckt', 'Ellbogen etwas mehr als 90 Grad gebeugt'), GERADE, 'Griffe und Fußspitzen bleiben am Platz.'),
    'm-pike-pushup': sp('Umgekehrtes V: Hände schulterbreit am Boden, Hüfte hoch, Beine gestreckt.', {'A': 'Arme gestreckt.', 'B': 'Kopf zwischen den Händen zum Boden gesenkt, Ellbogen gebeugt.'}, 'Hüfte bleibt hoch, Beine gestreckt.', STUETZ),
    'm-hindu-pushup': sp('Umgekehrtes V aus der Liegestützposition.', {'A': 'Hüfte hoch, Arme und Beine gestreckt.', 'D': 'Ellbogen gebeugt, Kopf und Brust nah am Boden nach vorn.', 'S': 'Brust schwingt knapp über dem Boden nach vorn.', 'C': 'Arme gestreckt, Brust hoch, Blick nach oben, Hüfte knapp über dem Boden.'}, 'Beine bleiben gestreckt.', STUETZ),
    'm-hspu': sp('Kopfüber im Handstand, Rücken zur Wand, Hände schulterbreit am Boden, Fersen an der Wand.', {'A': 'Arme fast gestreckt.', 'B': 'Langsam gesenkt, bis der Kopf fast den Boden berührt.'}, 'Körper bleibt gestreckt.', 'Hände bleiben am Platz; der Kopf berührt den Boden nicht.'),
    'm-pushup-wall': sp('Eine Armlänge vor der Wand, Füße hüftbreit, Hände schulterbreit auf Schulterhöhe an der Wand.', {'A': 'Arme gestreckt.', 'B': 'Gerader Körper zur Wand gelehnt, bis die Nase sie fast berührt.'}, GERADE, 'Füße flach am Boden, Hände an der Wand bleiben am Platz.'),
    'm-dip-chest': sp('Stütz auf parallelen Holmen, Arme gestreckt.', {'A': 'Arme gestreckt.', 'B': 'Rumpf etwa 30 Grad vorgeneigt, Ellbogen leicht nach außen, gesenkt bis zur Dehnung der Brust.'}, DIP_RUHIG, FREI),
    'm-dip-triceps': sp('Stütz auf parallelen Holmen, Arme gestreckt.', {'A': 'Arme gestreckt.', 'B': 'Rumpf aufrecht, Ellbogen eng, gesenkt bis 90 Grad im Ellbogen.'}, DIP_RUHIG, FREI),
    'm-dip-bars': sp('Stütz auf parallelen Holmen, Arme gestreckt.', {'A': 'Arme gestreckt.', 'B': 'Gesenkt, bis der Ellbogen etwas unter 90 Grad beugt, Rumpf leicht vorgeneigt.'}, DIP_RUHIG, FREI),
    'm-dip-rings': sp('Stütz an den Ringen, Arme gestreckt.', {'A': 'Arme gestreckt.', 'B': 'Gesenkt, bis der Ellbogen etwas unter 90 Grad beugt.'}, 'Ringe bleiben nah am Körper, kein Schwung.', FREI),
    'm-ring-support': sp('Stütz an den Ringen, Arme gestreckt seitlich am Körper, Ringe leicht nach außen gedreht.', {'A': 'Leichte Hohlkörperspannung; gehalten.'}, 'Alles bleibt ruhig.', FREI),
    'm-dip-assisted': sp('Kniend auf dem Polster der Dip-Maschine mit Unterstützung, Griffe etwas weiter als schulterbreit.', {'A': 'Arme gestreckt, Rumpf leicht vorgeneigt.', 'B': 'Gesenkt, bis die Oberarme etwa waagrecht sind.'}, 'Knie bleiben auf dem Polster, das mitgeht.', 'Füße frei; Knie auf dem Polster.'),
    'm-dip-assisted-triceps': sp('Kniend auf dem Polster der Dip-Maschine mit Unterstützung, Rumpf aufrecht.', {'A': 'Arme gestreckt.', 'B': 'Ellbogen eng nach hinten gebeugt, bis die Oberarme etwa waagrecht sind.'}, 'Knie bleiben auf dem Polster.', 'Füße frei; Knie auf dem Polster.'),
    'm-bench-dip': sp('Rücken zur Bank, Hände schulterbreit auf der Kante hinter dem Gesäß (Finger nach vorn), Beine gestreckt nach vorn, Fersen am Boden.', {'A': 'Arme gestreckt.', 'B': 'Ellbogen nach hinten gebeugt, Hüfte vor der Bank gesenkt, bis die Oberarme etwa waagrecht sind.'}, 'Fersen bleiben am Platz, Ellbogen eng.', 'Hände auf der Bank, Fersen am Boden; das Gesäß setzt nicht auf.'),
    'm-bench-dip-benches': sp('Hände auf einer Bank hinter dem Körper, Fersen auf einer zweiten Bank, Beine gestreckt.', {'A': 'Arme gestreckt.', 'B': 'So tief wie möglich gesenkt.'}, 'Fersen bleiben auf der Bank.', 'Hände und Fersen auf den Bänken; das Gesäß setzt nicht auf.'),
    'm-bench-dip-weighted': sp('Wie Dips zwischen zwei Bänken, ein Gewicht liegt auf dem Schoß.', {'A': 'Arme gestreckt.', 'B': 'Gesenkt, bis der Ellbogen etwa 90 Grad hat.'}, 'Gewicht bleibt auf den Oberschenkeln.', 'Hände und Fersen auf den Bänken.'),
    'm-floor-dip': sp('Sitzend am Boden, Hände hinter dem Körper (Finger nach vorn), Knie gebeugt, Füße zusammen.', {'A': 'Hüfte angehoben, Arme gestreckt.', 'B': 'Ellbogen gebeugt, Hüfte gesenkt, ohne den Boden zu berühren.'}, 'Hände und Füße bleiben am Platz.', 'Hände und Füße am Boden; das Gesäß setzt nicht auf.'),
    'm-trx-dip': sp('Hände an den Griffen des Schlingentrainers unter den Schultern, Füße etwas vor dem Körper am Boden.', {'A': 'Arme gestreckt.', 'B': 'Hüfte zwischen den Griffen gesenkt, Ellbogen gebeugt.'}, 'Füße bleiben am Platz.', 'Füße flach am Boden; das Gesäß setzt nicht auf.'),
})
fly_t = {'A': 'Arme über der Brust, Ellbogen leicht gebeugt.', 'B': 'Arme im Halbkreis seitlich geöffnet bis zur Dehnung der Brust, Ellbogenwinkel unverändert.'}
SPEC.update({
    'm-fly-db': sp('Rückenlage auf der Flachbank, Kurzhanteln über der Brust, Handflächen zueinander.', fly_t, 'Ellbogenwinkel bleibt gleich.', BANK),
    'm-fly-db-one': sp('Rückenlage, eine Kurzhantel rechts im Neutralgriff, linke Hand hält die Bank.', fly_t, 'Linke Hand bleibt an der Bank.', BANK),
    'm-fly-incline': sp('Schrägbank höchstens 30 Grad, Kurzhanteln über der Brust.', fly_t, 'Ellbogenwinkel bleibt gleich.', SCHRAEG),
    'm-fly-decline': sp('Negativbank, Beine eingehakt, Kurzhanteln über der Brust.', fly_t, 'Beine bleiben eingehakt.', NEG),
    'm-around-world': sp('Rückenlage, Kurzhanteln neben den Oberschenkeln, Handflächen nach oben, Ellbogen leicht gebeugt.', {'A': 'Hanteln neben den Oberschenkeln.', 'B': 'Im Halbkreis seitlich bis über den Kopf geführt.'}, 'Arme bleiben fast gestreckt, Bewegung nur im Schultergelenk.', BANK),
    'm-fly-cable-flat': sp('Rückenlage auf der Flachbank zwischen zwei tiefen Kabelzügen, Griffe im Untergriff.', fly_t, 'Ellbogenwinkel bleibt gleich.', BANK),
    'm-fly-cable-incline': sp('Schrägbank 45 Grad zwischen zwei tiefen Kabelzügen.', {'A': 'Griffe vor dem Gesicht zusammen.', 'B': 'Arme seitlich geöffnet.'}, 'Ellbogenwinkel bleibt gleich.', SCHRAEG),
    'm-fly-cable-seated': sp('Sitzend mit Rückenlehne zwischen zwei Kabelzügen auf Schulterhöhe, Neutralgriff.', {'A': 'Arme seitlich geöffnet.', 'B': 'Arme im Bogen vor der Brust zusammen; kurz gehalten.'}, 'Rücken bleibt an der Lehne.', SITZ),
    'm-pec-deck': sp('Sitzend am Butterfly, Oberarme waagrecht, Griffe seitlich.', {'A': 'Arme seitlich geöffnet.', 'B': 'Griffe vor der Brust zusammengeführt; eine Sekunde gehalten.'}, 'Rücken bleibt am Polster, Oberarme bleiben waagrecht.', SITZ),
    'm-pec-deck-narrow': sp('Sitzend am Butterfly, Oberarme waagrecht.', {'A': 'Arme seitlich geöffnet.', 'B': 'Griffe vorn, bis sie sich fast berühren.'}, 'Das Gewicht setzt zwischen den Wiederholungen nicht ab.', SITZ),
    'm-cable-cross-high': sp('Schrittstellung zwischen zwei hohen Kabelzügen, Rumpf leicht vorgeneigt.', {'A': 'Arme seitlich oben geöffnet, Ellbogen leicht gebeugt.', 'B': 'Hände im Bogen vor dem Körper zusammen.'}, 'Rumpf bleibt ruhig.', STEH),
    'm-cable-cross-over': sp('Schrittstellung zwischen zwei Kabelzügen auf Schulterhöhe.', {'A': 'Arme seitlich geöffnet.', 'B': 'Hände vor der Brust einige Zentimeter überkreuzt.'}, 'Rumpf bleibt ruhig.', STEH),
    'm-cable-high-low': sp('Schrittstellung, Züge auf oder über Schulterhöhe.', {'A': 'Arme auf Schulterhöhe seitlich.', 'B': 'Hände vor der Hüfte zusammen.'}, 'Rumpf bleibt ruhig.', STEH),
    'm-cable-fly-lower': sp('Zwischen zwei hohen Kabelzügen, Arme als Y nach oben außen.', {'A': 'Arme im Y.', 'B': 'Hände vor der unteren Brust zusammen; 1 bis 2 s gehalten.'}, 'Ellbogen bleiben leicht gebeugt.', STEH),
    'm-cable-fly-middle': sp('Zwischen zwei Kabelzügen auf Schulterhöhe, Arme als T.', {'A': 'Arme im T.', 'B': 'Hände vor der Brustmitte zusammen; gehalten.'}, 'Ellbogen bleiben leicht gebeugt.', STEH),
    'm-cable-fly-upper': sp('Zwischen zwei tiefen Kabelzügen, Arme unten leicht hinter dem Körper.', {'A': 'Arme unten.', 'B': 'Hände im Bogen vor der oberen Brust (zwischen Kinn und Schlüsselbein); 1 bis 2 s gehalten.'}, 'Ellbogen bleiben leicht gebeugt.', STEH),
    'm-cable-fly-low': sp('Tiefe Kabelzüge, Schritt nach vorn, Arme unten.', {'A': 'Hände unter der Hüfte seitlich.', 'B': 'Hände vor der Brust zusammen.'}, 'Ellbogen bleiben leicht gebeugt.', STEH),
    'm-cable-fly-bent': sp('Zwischen zwei hohen Kabelzügen, Oberkörper mit geradem Rücken weit vorgebeugt.', {'A': 'Arme seitlich.', 'B': 'Hände vor dem Körper unten zusammen.'}, 'Rücken bleibt gerade, Rumpf bleibt vorgebeugt.', STEH),
    'm-cable-iron-cross': sp('Zwischen zwei hohen Kabelzügen, Arme als T.', {'A': 'Arme im T.', 'B': 'Gestreckte Arme seitlich nach unten an den Körper gezogen.'}, 'Brust und Kopf bleiben aufrecht.', STEH),
    'm-cable-fly-single': sp('Hohe Kabelzüge, Schrittstellung, beide Hände vorn zusammen.', {'A': 'Beide Hände vorn.', 'B': 'Rechter Arm zur Seite geöffnet, linker bleibt vorn.'}, 'Linker Arm bleibt vorn.', STEH),
    'm-cable-omni': sp('Links ein hoher, rechts ein tiefer Kabelzug, Schrittstellung.', {'A': 'Links oben außen, rechts unten außen.', 'B': 'Linke Hand nach unten über den Körper, rechte nach oben über den Körper; danach Seiten tauschen.'}, 'Rumpf bleibt ruhig.', STEH),
    'm-band-cross-over': sp('Rücken zum Pfosten, Band um den Pfosten, Griffe in den Händen, Arme als T.', {'A': 'Arme im T, Handflächen nach vorn.', 'B': 'Arme vor der Brust zusammen.'}, 'Ellbogen bleiben leicht gebeugt.', 'Füße flach am Boden.'),
    'm-band-reverse-fly': sp('Gesicht zum Pfosten, Band um den Pfosten, gestreckte Arme vorn auf Schulterhöhe.', {'A': 'Arme vorn.', 'B': 'Arme zur Seite und nach hinten geführt; kurz gehalten.'}, 'Arme bleiben gestreckt und waagrecht.', 'Füße schulterbreit flach am Boden.'),
    'm-pushup-roll-fly': sp('Liegestützposition, Hände auf zwei rollenden SZ-Stangen.', {'A': 'Hände schulterbreit.', 'B': 'Stangen nach außen gerollt, Brust tief.'}, GERADE, 'Fußspitzen bleiben am Platz, die Stangen rollen am Boden.'),
    'm-butterfly-superman': sp('Bauchlage, Finger hinter dem Kopf verschränkt, Ellbogen zur Seite.', {'A': 'Flach liegend.', 'B': 'Kopf, Brust und Ellbogen angehoben; kurz gehalten.'}, 'Becken und Beine bleiben liegen.', 'Becken und Beine liegen auf dem Boden.'),
    'm-hip-crossover': sp('Rückenlage, Arme seitlich, Knie gebeugt und geschlossen.', {'A': 'Knie oben.', 'L': 'Beide Knie zur linken Seite gesenkt; gehalten.', 'R': 'Beide Knie zur rechten Seite gesenkt; gehalten.'}, 'Schultern und Arme bleiben am Boden.', 'Schultern, Arme und Füße liegen auf dem Boden.'),
})
for _mid, _m in M.items():  # Zwischenstellungen bekommen einen gemeinsamen Text
    for _p in _m['poses']:
        if _p not in SPEC[_mid]['pose']:
            assert _p[0] in 'VW' or _p in ('RA', 'LA', 'RV1', 'RV2', 'LV1', 'LV2'), (_mid, _p)
            SPEC[_mid]['pose'][_p] = V_TEXT
