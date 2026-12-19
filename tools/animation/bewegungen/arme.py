"""Bewegungen für Bizeps, Trizeps und Unterarme (Charge 1)."""
from lib import arm, bench, leg, merge, pad, seat, side, torso

FRONT = {'cam': [2.7, -2.6, 1.15], 'target': [0, 0, 0.9], 'lens': 52}
LOW = {'cam': [2.8, -2.5, 1.1], 'target': [0, 0.1, 0.72], 'lens': 50}
SIDE_FLOOR = {'cam': [2.6, -2.0, 1.5], 'target': [0, -0.25, 0.3], 'lens': 42}
LYING = {'cam': [2.6, -2.2, 1.5], 'target': [0, 0.3, 0.6], 'lens': 46}
SEQ = [['A', 'B', 16], ['B', 'B', 6], ['B', 'A', 22], ['A', 'A', 4]]
SLOW = [['A', 'B', 20], ['B', 'B', 6], ['B', 'A', 24], ['A', 'A', 6]]
SEAT_LEGS = leg(88, 0, spread=8)
STAND = {'anchor': ['ankles', None]}
HIGH = [0, -0.75, 2.05]  # oberer Kabelzug vor der Person
LOW_FRONT = [0, -0.6, 0.12]  # unterer Kabelzug vor der Person
LOW_BACK = [0, 0.6, 0.12]


def curl(upper=-6, fore=140, sides='LR', spread=-6):
    return arm(upper, fore, fore + 10, sides=sides, spread=spread)


def down(sides='LR', spread=-6):
    return arm(0, spread=spread, sides=sides)


def seated(**kw):
    """Sitzend auf Bank oder Hocker, Füße am Boden."""
    return merge(LOW, {'anchor': ['root', [0, 0.05, 0.49]], 'ground': 'none', 'props': [seat(y=0.08, top=0.42)]}, kw)


def lying(top=0.42, **kw):
    """Rückenlage auf der Flachbank (Kopf hinten), Füße am Boden."""
    return merge(LYING, {'anchor': ['root', [0, 0.2, top + 0.1]], 'ground': 'none',
                         'props': [bench(top=top)]}, kw)


LIE = merge(torso(-90), leg(80, -8, spread=12))
LIE_FLOOR = merge(torso(-90), leg(135, 0, spread=6))  # Knie aufgestellt, Füße flach am Boden
M = {}

# ---------- Bizeps ----------
M['m-curl-stand'] = merge(FRONT, STAND, {'hold': 'both', 'pull': LOW_FRONT, 'band_from': [0, -0.02, 0.03],
                                         'poses': {'A': down(), 'B': curl()}, 'seq': SEQ})
M['m-curl-alternate'] = merge(FRONT, STAND, {
    'hold': 'both',
    'poses': {'A': down(), 'L': merge(down('R'), curl(sides='L')), 'R': merge(down('L'), curl(sides='R'))},
    'seq': [['A', 'L', 14], ['L', 'L', 4], ['L', 'A', 14], ['A', 'R', 14], ['R', 'R', 4], ['R', 'A', 14]]})
M['m-curl-stand-one'] = merge(FRONT, STAND, {'hold': 'R', 'pull': [-0.2, -0.6, 0.12],
                                             'poses': {'A': down('LR'), 'B': merge(down('L'), curl(sides='R'))}, 'seq': SEQ})
M['m-curl-wide'] = merge(FRONT, STAND, {'hold': 'both', 'pull': LOW_FRONT,
                                        'poses': {'A': down(spread=-14), 'B': curl(spread=-14)}, 'seq': SEQ})
# Drop-Curl: beide Unterarme oben vor der Brust, ein Arm senkt sich und kommt zurück, dann der andere
UP_CHEST = arm(-4, 105, 110, spread=4)
M['m-curl-drop'] = merge(FRONT, STAND, {'hold': 'both', 'poses': {
    'A': UP_CHEST, 'L': merge(arm(-4, 105, 110, spread=4, sides='R'), arm(-2, 8, 12, spread=-4, sides='L')),
    'R': merge(arm(-4, 105, 110, spread=4, sides='L'), arm(-2, 8, 12, spread=-4, sides='R'))},
    'seq': [['A', 'L', 22], ['L', 'L', 2], ['L', 'A', 16], ['A', 'A', 4], ['A', 'R', 22], ['R', 'R', 2], ['R', 'A', 16], ['A', 'A', 4]]})
M['m-curl-drag'] = merge(FRONT, STAND, {'hold': 'both', 'poses': {
    'A': down(), 'B': arm(-55, 85, 90, spread=-8)}, 'seq': SEQ})
M['m-curl-to-press'] = merge(FRONT, STAND, {'hold': 'both', 'poses': {
    'A': down(), 'B': curl(), 'C': arm(175, 178, 180, spread=10)},
    'seq': [['A', 'B', 14], ['B', 'C', 14], ['C', 'C', 4], ['C', 'B', 14], ['B', 'A', 14], ['A', 'A', 4]]})
M['m-curl-seated'] = seated(hold='both', poses={'A': merge(SEAT_LEGS, down(spread=-8)), 'B': merge(SEAT_LEGS, curl(spread=-8))}, seq=SEQ)
M['m-curl-incline'] = merge(LOW, {
    'anchor': ['root', [0, 0.1, 0.5]], 'ground': 'none', 'hold': 'both',
    'props': [seat(y=0.12, top=0.43), pad([0, 0.43, 0.68], [0.16, 0.04, 0.36], rot=-45)],
    'poses': {'A': merge(torso(-45, head=-35), SEAT_LEGS, arm(0, spread=-4)),
              'B': merge(torso(-45, head=-35), SEAT_LEGS, arm(0, 130, 140, spread=-4))}, 'seq': SLOW})
# W-Curl: Schrägbank etwa 60 Grad, Arme hängen leicht abgespreizt, Handflächen nach außen gedreht
M['m-curl-incline-w'] = merge(LOW, {
    'anchor': ['root', [0, 0.1, 0.5]], 'ground': 'none', 'hold': 'both',
    'props': [seat(y=0.12, top=0.43), pad([0, 0.32, 0.74], [0.16, 0.04, 0.36], rot=-30)],
    'poses': {'A': merge(torso(-30, head=-22), SEAT_LEGS, arm(0, spread=-16)),
              'B': merge(torso(-30, head=-22), SEAT_LEGS, arm(0, 130, 140, spread=-16))}, 'seq': SLOW})
# Scott-Curl: Oberarme liegen schräg auf dem Pult vor der Brust
PREACHER_PAD = pad([0, -0.1, 0.84], [0.22, 0.17, 0.03], rot=45)
M['m-curl-preacher'] = merge(LOW, {
    'anchor': ['root', [0, 0.08, 0.52]], 'ground': 'none', 'hold': 'both',
    'props': [seat(y=0.1, top=0.45), PREACHER_PAD, {'t': 'box', 'loc': [0, -0.22, 0.38], 'scale': [0.04, 0.04, 0.38], 'color': '#252B3A'}],
    'poses': {'A': merge(torso(10), SEAT_LEGS, arm(45, 50, 55, spread=-4)),
              'B': merge(torso(10), SEAT_LEGS, arm(45, 170, 175, spread=-4))}, 'seq': SLOW})
M['m-curl-preacher-one'] = merge(M['m-curl-preacher'], {
    'hold': 'R', 'poses': {'A': merge(torso(10), SEAT_LEGS, arm(0, spread=-6, sides='L'), arm(45, 50, 55, spread=-4, sides='R')),
                           'B': merge(torso(10), SEAT_LEGS, arm(0, spread=-6, sides='L'), arm(45, 170, 175, spread=-4, sides='R'))}})
# Scott-Curl einarmig mit gedrehtem Körper (Textabgleich 17.12.2026): Schulter nach außen bzw. innen rotiert
for _mid, _tw in (('m-curl-preacher-one-out', 18), ('m-curl-preacher-one-in', -18)):
    M[_mid] = merge(M['m-curl-preacher'], {
        'hold': 'R', 'poses': {'A': merge(torso(10, twist=_tw), SEAT_LEGS, arm(0, spread=-6, sides='L'), arm(45, 50, 55, spread=-4, sides='R')),
                               'B': merge(torso(10, twist=_tw), SEAT_LEGS, arm(0, spread=-6, sides='L'), arm(45, 170, 175, spread=-4, sides='R'))}})
# Konzentrationscurl: sitzend vorgebeugt, Ellbogen an der Innenseite des Oberschenkels
CONC_LEGS = leg(85, 0, spread=22)
M['m-curl-concentration'] = seated(hold='R', poses={
    'A': merge(torso(40, head=30), CONC_LEGS, arm(25, spread=-2, sides='L'), arm(12, 12, 12, spread=6, sides='R')),
    'B': merge(torso(40, head=30), CONC_LEGS, arm(25, spread=-2, sides='L'), arm(12, 150, 160, spread=6, sides='R'))}, seq=SLOW)
M['m-curl-concentration-stand'] = merge(FRONT, STAND, {'hold': 'R', 'target': [0, 0, 0.75], 'poses': {
    'A': merge(torso(70, head=55), leg(8, -4), arm(0, spread=-4, sides='LR')),
    'B': merge(torso(70, head=55), leg(8, -4), arm(0, spread=-4, sides='L'), arm(0, 140, 150, spread=-4, sides='R'))}, 'seq': SLOW})
# Spider-Curl: Brust auf der Schrägbank, Arme hängen senkrecht
M['m-curl-prone-incline'] = merge(LOW, {
    'anchor': ['root', [0, 0.25, 0.72]], 'ground': 'none', 'hold': 'both',
    'props': [pad([0, -0.03, 0.74], [0.16, 0.04, 0.3], rot=48), {'t': 'box', 'loc': [0, 0.22, 0.25], 'scale': [0.16, 0.22, 0.25]}],
    'poses': {'A': merge(torso(48, head=35), leg(-20, -5), arm(0, spread=-4)),
              'B': merge(torso(48, head=35), leg(-20, -5), arm(0, 135, 145, spread=-4))}, 'seq': SLOW})
M['m-curl-lying-supine'] = lying(top=0.5, hold='both', poses={
    'A': merge(LIE, arm(0, 0, 0, spread=-10)), 'B': merge(LIE, arm(0, 120, 130, spread=-10))}, seq=SLOW)
M['m-curl-lying-cable'] = merge(LYING, {'anchor': ['root', [0, 0.3, 0.12]], 'ground': 'floor', 'hold': 'both',
                                        'pull': [0, -0.9, 0.12], 'poses': {
    'A': merge(torso(-90), leg(90, 90, -0, spread=4), arm(80, 80, 80, spread=-8)),
    'B': merge(torso(-90), leg(90, 90, 0, spread=4), arm(80, 200, 205, spread=-8))}, 'seq': SLOW})
# Curls am oberen Kabelzug: Oberarme seitlich waagrecht, Hände zu den Ohren
M['m-curl-high-cable'] = merge(FRONT, STAND, {'hold': 'none', 'equip': {
    'cable': [{'t': 'handle', 'hand': 'L'}, {'t': 'handle', 'hand': 'R'}, {'t': 'line', 'from': [1.2, 0, 1.9], 'to': 'handL'},
              {'t': 'line', 'from': [-1.2, 0, 1.9], 'to': 'handR'}]},
    'poses': {'A': arm(90, 90, 90, spread=0, turn=88), 'B': arm(90, 210, 215, spread=0, turn=88)}, 'seq': SEQ})
M['m-curl-bayesian'] = merge(FRONT, STAND, {'hold': 'R', 'pull': [-0.2, 0.75, 0.3], 'poses': {
    'A': merge(leg(-6, -6, sides='R'), leg(10, 4, sides='L'), down('L'), arm(-25, -25, -25, sides='R')),
    'B': merge(leg(-6, -6, sides='R'), leg(10, 4, sides='L'), down('L'), arm(-25, 115, 125, sides='R'))}, 'seq': SLOW})
# Curl mit dem eigenen Körper an Schlingen: schräg nach hinten gelehnt, Körper wird zu den Händen gezogen
M['m-curl-suspension'] = merge(FRONT, {'anchor': ['ankles', None], 'hold': 'none', 'equip': {
    'suspension_trainer': [{'t': 'line', 'from': [0.15, -1.2, 2.3], 'to': 'handL'}, {'t': 'line', 'from': [-0.15, -1.2, 2.3], 'to': 'handR'}],
    'bodyweight': [{'t': 'line', 'from': [0.15, -1.2, 2.3], 'to': 'handL'}, {'t': 'line', 'from': [-0.15, -1.2, 2.3], 'to': 'handR'}]},
    'target': [0, -0.2, 0.9],
    'poses': {'A': merge(torso(-30), leg(30, 30, -30), arm(65, 65, 65, spread=-8)),
              'B': merge(torso(-20), leg(20, 20, -20), arm(65, 190, 195, spread=-8))}, 'seq': SLOW})

# ---------- Unterarme und Griff ----------
WRIST_SEAT = merge(torso(25, head=20), leg(85, 0, spread=10))
M['m-wrist-curl-seated'] = seated(hold='both', light=True, poses={
    'A': merge(WRIST_SEAT, arm(30, 90, 60, spread=-2)), 'B': merge(WRIST_SEAT, arm(30, 90, 130, spread=-2))}, seq=SEQ)
M['m-wrist-curl-bench'] = merge(LOW, {'anchor': ['knees', [0, 0.1, 0.05]], 'ground': 'floor', 'hold': 'both',
    'props': [bench(y0=-0.75, y1=-0.15, top=0.42)], 'poses': {
    'A': merge(torso(68, head=50), leg(0, -90, -90), arm(40, 90, 50, spread=-2)),
    'B': merge(torso(68, head=50), leg(0, -90, -90), arm(40, 90, 135, spread=-2))}, 'seq': SEQ, 'light': True})
M['m-wrist-curl-behind'] = merge(FRONT, STAND, {'hold': 'both', 'light': True, 'poses': {
    'A': arm(-8, -8, 0, spread=-4), 'B': arm(-8, -8, -60, spread=-4)}, 'seq': SEQ})
M['m-grip-hold'] = merge(FRONT, STAND, {'hold': 'both', 'poses': {
    'A': arm(0, 0, 0, spread=-6), 'B': arm(0, 0, 0, spread=-6)}, 'seq': [['A', 'B', 24], ['B', 'A', 24]]})
M['m-grip-squeeze'] = merge(FRONT, STAND, {'hold': 'none', 'poses': {
    'A': arm(0, 80, 80, spread=-8), 'B': arm(0, 80, 95, spread=-8)}, 'seq': SEQ})
M['m-dead-hang'] = merge(FRONT, {'anchor': ['hands', [0, 0, 2.45]], 'ground': 'clamp', 'hold': 'none',
                                 'props': [{'t': 'pullbar'}], 'cam': [3.0, -2.6, 1.7], 'target': [0, 0, 1.5], 'lens': 44,
                                 'poses': {'A': merge(arm(180, spread=20), leg(4, -12)),
                                           'B': merge(arm(180, spread=20), leg(2, -8))}, 'seq': [['A', 'B', 24], ['B', 'A', 24]]})
M['m-wrist-roller'] = merge(FRONT, STAND, {'hold': 'none', 'props': [], 'equip': {
    'bodyweight': [{'t': 'pullbar', 'len': 0.45}], 'other': [{'t': 'pullbar', 'len': 0.45}]},
    'poses': {'A': arm(85, 85, 60, spread=-4), 'B': arm(85, 85, 120, spread=-4)},
    'seq': [['A', 'B', 10], ['B', 'A', 10], ['A', 'B', 10], ['B', 'A', 10]]})
M['m-arm-circles'] = merge(FRONT, STAND, {'hold': 'none', 'poses': {
    'A': arm(90, spread=0, turn=88), 'B': arm(105, spread=0, turn=88), 'C': arm(90, spread=0, turn=88), 'D': arm(75, spread=0, turn=88)},
    'seq': [['A', 'B', 6], ['B', 'C', 6], ['C', 'D', 6], ['D', 'A', 6], ['A', 'B', 6], ['B', 'C', 6], ['C', 'D', 6], ['D', 'A', 6]]})
M['m-wall-slides'] = merge(FRONT, STAND, {'hold': 'none', 'props': [{'t': 'box', 'loc': [0, 0.2, 1.1], 'scale': [0.8, 0.04, 1.1]}],
    'poses': {'A': arm(10, 100, 100, spread=-45), 'B': arm(170, 175, 175, spread=30)}, 'seq': SLOW})

# ---------- Trizeps ----------
M['m-tri-pushdown'] = merge(FRONT, STAND, {'hold': 'both', 'pull': HIGH, 'poses': {
    'A': merge(torso(8), arm(-5, 95, 100, spread=-4)), 'B': merge(torso(8), arm(-5, -5, -5, spread=-4))}, 'seq': SEQ})
M['m-tri-pushdown-one'] = merge(FRONT, STAND, {'hold': 'R', 'pull': [-0.2, -0.7, 2.05], 'poses': {
    'A': merge(torso(6), down('L'), arm(-5, 95, 100, sides='R', spread=-4)),
    'B': merge(torso(6), down('L'), arm(-5, -5, -5, sides='R', spread=-4))}, 'seq': SEQ})
OVERHEAD_A = merge(side('upperarm', [170, -4]), side('forearm', [330, -14]), side('hand', [330, -14]))
OVERHEAD_B = merge(side('upperarm', [172, -4]), side('forearm', [180, -16]), side('hand', [180, -16]))
M['m-tri-overhead'] = merge(FRONT, STAND, {'hold': 'both', 'axis': 'z', 'pull': LOW_BACK,
                                           'poses': {'A': OVERHEAD_A, 'B': OVERHEAD_B}, 'seq': SLOW})
M['m-tri-overhead-one'] = merge(FRONT, STAND, {'hold': 'R', 'pull': [-0.2, 0.6, 0.12], 'poses': {
    'A': merge(down('L'), arm(170, 330, 330, sides='R', spread=6)), 'B': merge(down('L'), arm(170, 178, 180, sides='R', spread=6))}, 'seq': SLOW})
M['m-tri-overhead-seated'] = seated(hold='both', axis='z', poses={
    'A': merge(SEAT_LEGS, OVERHEAD_A), 'B': merge(SEAT_LEGS, OVERHEAD_B)}, seq=SLOW)
# Über Kopf am Kabel: mit dem Rücken zum oberen Zug, vorgebeugt, Arme strecken nach vorn oben
M['m-tri-overhead-cable'] = merge(FRONT, STAND, {'hold': 'both', 'pull': [0, 0.8, 1.9], 'poses': {
    'A': merge(torso(35), leg(12, 0, sides='L'), leg(-8, -8, sides='R'), arm(150, 280, 285, spread=4)),
    'B': merge(torso(35), leg(12, 0, sides='L'), leg(-8, -8, sides='R'), arm(150, 150, 150, spread=4))}, 'seq': SLOW})
SKULL_A = arm(195, 195, 195, spread=6)
SKULL_B = arm(205, 335, 335, spread=6)
M['m-tri-skull'] = lying(hold='both', pull=[0, 1.3, 0.3], poses={'A': merge(LIE, SKULL_A), 'B': merge(LIE, SKULL_B)}, seq=SLOW)
M['m-tri-skull-floor'] = merge(LYING, {'anchor': ['root', [0, 0.25, 0.12]], 'ground': 'floor', 'hold': 'both',
                                       'poses': {'A': merge(LIE_FLOOR, SKULL_A), 'B': merge(LIE_FLOOR, SKULL_B)}, 'seq': SLOW})
M['m-tri-skull-incline'] = merge(LOW, {
    'anchor': ['root', [0, 0.1, 0.5]], 'ground': 'none', 'hold': 'both',
    'props': [seat(y=0.12, top=0.43), pad([0, 0.43, 0.68], [0.16, 0.04, 0.36], rot=-45)], 'pull': [0, 0.9, 2.0],
    'poses': {'A': merge(torso(-45, head=-35), SEAT_LEGS, arm(160, 160, 160, spread=6)),
              'B': merge(torso(-45, head=-35), SEAT_LEGS, arm(170, 300, 300, spread=6))}, 'seq': SLOW})
DECLINE = [bench(y0=-0.1, y1=1.05, top=0.42, rot=-12)]
M['m-tri-skull-decline'] = lying(hold='both', props=DECLINE, anchor=['root', [0, 0.2, 0.55]], poses={
    'A': merge(torso(-100), leg(100, 10, spread=10), arm(195, 195, 195, spread=6)),
    'B': merge(torso(-100), leg(100, 10, spread=10), arm(205, 335, 335, spread=6))}, seq=SLOW)
M['m-tri-close-press'] = lying(hold='both', poses={
    'A': merge(LIE, arm(180, 180, 180, spread=4)), 'B': merge(LIE, arm(120, 255, 255, spread=-4))}, seq=SLOW)
M['m-tri-tate'] = lying(hold='both', poses={
    'A': merge(LIE, arm(180, 180, 180, spread=30)), 'B': merge(LIE, arm(180, 120, 120, spread=30, turn=60))}, seq=SLOW)
KICK = merge(torso(70, head=55), leg(12, 0))
M['m-tri-kickback'] = merge(FRONT, STAND, {'hold': 'both', 'axis': 'y', 'target': [0, 0, 0.75], 'poses': {
    'A': merge(KICK, arm(-75, 0, 0, spread=-4)), 'B': merge(KICK, arm(-80, -80, -80, spread=-4))}, 'seq': SEQ})
M['m-tri-kickback-one'] = merge(FRONT, STAND, {'hold': 'R', 'axis': 'y', 'pull': [-0.2, -0.7, 0.3], 'target': [0, 0, 0.75], 'poses': {
    'A': merge(KICK, arm(35, spread=-4, sides='L'), arm(-75, 0, 0, spread=-4, sides='R')),
    'B': merge(KICK, arm(35, spread=-4, sides='L'), arm(-80, -80, -80, spread=-4, sides='R'))}, 'seq': SEQ})
M['m-tri-kickback-seated'] = seated(hold='both', axis='y', poses={
    'A': merge(torso(65, head=50), leg(85, 0, spread=12), arm(-60, 10, 10, spread=-4)),
    'B': merge(torso(65, head=50), leg(85, 0, spread=12), arm(-65, -65, -65, spread=-4))}, seq=SEQ)
M['m-tri-high-cross'] = merge(FRONT, STAND, {'hold': 'none', 'equip': {
    'cable': [{'t': 'handle', 'hand': 'L'}, {'t': 'handle', 'hand': 'R'}, {'t': 'line', 'from': [-1.1, -0.2, 2.0], 'to': 'handL'},
              {'t': 'line', 'from': [1.1, -0.2, 2.0], 'to': 'handR'}]},
    'poses': {'A': arm(90, 160, 160, spread=0, turn=70), 'B': arm(90, 90, 90, spread=0, turn=70)}, 'seq': SEQ})
M['m-tri-suspension'] = merge(FRONT, {'anchor': ['toes', None], 'hold': 'none', 'equip': {
    'suspension_trainer': [{'t': 'line', 'from': [0.15, -1.3, 2.3], 'to': 'handL'}, {'t': 'line', 'from': [-0.15, -1.3, 2.3], 'to': 'handR'}],
    'bodyweight': []},
    'target': [0, -0.2, 0.9],
    'poses': {'A': merge(torso(35), leg(-35, -35, 35), arm(170, 280, 285, spread=4)),
              'B': merge(torso(25), leg(-25, -25, 25), arm(140, 140, 140, spread=4))}, 'seq': SLOW})
M['m-tri-body-up'] = merge(SIDE_FLOOR, {'anchor': ['toes', [0, 0.55, 0.0]], 'ground': 'clamp', 'hold': 'none', 'poses': {
    'A': merge(torso(78), leg(-78, -78, -10), arm(0, 90, 90, spread=-4)),
    'B': merge(torso(68), leg(-68, -68, -10), arm(0, 0, 90, spread=-4))}, 'seq': SLOW})
M['m-tri-dip-machine'] = seated(hold='none', equip={'machine': [{'t': 'pullbar', 'len': 0.7}]}, poses={
    'A': merge(SEAT_LEGS, arm(-35, 60, 60, spread=-6)), 'B': merge(SEAT_LEGS, arm(-8, -8, 0, spread=-6))}, seq=SEQ)

# Einarmig liegend (Trizepsstrecken in Rückenlage mit einer Kurzhantel)
M['m-tri-skull-one'] = lying(hold='R', poses={
    'A': merge(LIE, arm(0, spread=-8, sides='L'), arm(180, 180, 180, sides='R', spread=4)),
    'B': merge(LIE, arm(0, spread=-8, sides='L'), arm(185, 320, 320, sides='R', spread=4))}, seq=SLOW)
# Kickback mit Knie und Hand auf der Bank
M['m-tri-kickback-bench'] = merge(LOW, {'anchor': ['thighL', [0.08, 0.1, 0.5]], 'ground': 'none', 'hold': 'R', 'axis': 'y',
    'target': [0, -0.3, 0.7],
    'props': [pad([0.12, -0.35, 0.225], [0.13, 0.6, 0.225], color='#2A3142')], 'poses': {
    'A': merge(torso(78, head=65), leg(0, -90, -60, sides='L'), leg(0, 0, sides='R'), arm(28, 28, 28, sides='L', spread=-10), arm(-80, 0, 0, sides='R', spread=-4)),
    'B': merge(torso(78, head=65), leg(0, -90, -60, sides='L'), leg(0, 0, sides='R'), arm(28, 28, 28, sides='L', spread=-10), arm(-85, -85, -85, sides='R', spread=-4))},
    'seq': SEQ})
# Handgelenkcurl sitzend mit einer Hand, Unterarm auf dem rechten Oberschenkel
M['m-wrist-curl-seated-one'] = seated(hold='R', light=True, poses={
    'A': merge(WRIST_SEAT, arm(30, 90, 60, spread=-2, sides='R'), arm(30, 80, 80, spread=-2, sides='L')),
    'B': merge(WRIST_SEAT, arm(30, 90, 130, spread=-2, sides='R'), arm(30, 80, 80, spread=-2, sides='L'))}, seq=SEQ)
# Stehend hinter der Schrägbank, Oberarm liegt auf der Lehne
M['m-curl-preacher-stand-one'] = merge(LOW, STAND, {'hold': 'R', 'target': [0, -0.1, 0.95],
    'props': [pad([0, -0.12, 1.02], [0.18, 0.17, 0.03], rot=45), {'t': 'box', 'loc': [0, -0.3, 0.45], 'scale': [0.16, 0.12, 0.45]}],
    'poses': {'A': merge(torso(25, head=15), arm(0, spread=-6, sides='L'), arm(55, 60, 65, spread=-4, sides='R')),
              'B': merge(torso(25, head=15), arm(0, spread=-6, sides='L'), arm(55, 180, 185, spread=-4, sides='R'))}, 'seq': SLOW})

# ---------- Nach Online-Recherche (14.12.2026): Übungen ohne oder mit unklarem Text im Grundbestand ----------
# Axe Hold: gestreckte Arme seitlich bis Schulterhöhe heben und halten
M['m-axe-hold'] = merge(FRONT, STAND, {'hold': 'both', 'axis': 'y', 'poses': {
    'A': down(spread=-6), 'B': arm(0, spread=-88)},
    'seq': [['A', 'B', 18], ['B', 'B', 72], ['B', 'A', 18], ['A', 'A', 8]]})
# Herkules-Säulen: zwischen zwei Kabeltürmen, je Hand ein Griff, Arme leicht seitlich gegen den Zug halten
PILLARS = [{'t': 'box', 'loc': [x, 0, 1.05], 'scale': [0.08, 0.12, 1.05], 'color': '#252B3A'} for x in (-1.25, 1.25)]
M['m-hercules-hold'] = merge(FRONT, STAND, {'hold': 'none', 'props': PILLARS, 'cam': [2.9, -3.2, 1.3], 'equip': {
    'cable': [{'t': 'handle', 'hand': 'L'}, {'t': 'handle', 'hand': 'R'}, {'t': 'line', 'from': [1.17, 0, 1.3], 'to': 'handL'},
              {'t': 'line', 'from': [-1.17, 0, 1.3], 'to': 'handR'}]},
    'poses': {'A': arm(0, spread=-12), 'B': arm(0, spread=-35)},
    'seq': [['A', 'B', 18], ['B', 'B', 72], ['B', 'A', 18], ['A', 'A', 8]]})
# Kong Curl: Unterarme etwa 45° einwärts gedreht, abwechselnd mit dem Daumen voran zur Brustmitte
KONG_A = arm(0, 8, 8, spread=-6)
M['m-curl-kong'] = merge(FRONT, STAND, {'hold': 'both', 'equip': {'dumbbell': [{'t': 'dumbbells', 'yaw': 45}]}, 'poses': {
    'A': KONG_A,
    'L': merge(arm(0, 8, 8, spread=-6, sides='R'), merge(side('upperarm', [35, 0, -15], 'L'), side('forearm', [125, 0, -75], 'L'), side('hand', [125, 0, -75], 'L'))),
    'R': merge(arm(0, 8, 8, spread=-6, sides='L'), merge(side('upperarm', [35, 0, -15], 'R'), side('forearm', [125, 0, -75], 'R'), side('hand', [125, 0, -75], 'R')))},
    'seq': [['A', 'L', 14], ['L', 'L', 4], ['L', 'A', 16], ['A', 'R', 14], ['R', 'R', 4], ['R', 'A', 16]]})
# Curl mit angehobener Schulter: Ellbogen auf Schulterhöhe vor dem Körper, Hand zur Schulter, langsam ablassen
M['m-curl-shoulder-high'] = merge(FRONT, STAND, {'hold': 'both', 'poses': {
    'A': arm(90, 90, 90, spread=-6), 'B': arm(90, 225, 230, spread=-6)},
    'seq': [['A', 'B', 14], ['B', 'B', 6], ['B', 'A', 34], ['A', 'A', 4]]})
# Curl mit Körpergewicht an einer Stange auf Hüft- bis Brusthöhe (Untergriff), Körper schräg nach hinten
# Hände bleiben an der Stange, Füße am Boden: Winkel je Pose so gelöst, dass Griff und Knöchel in allen Posen gleich
# liegen; die Zwischenposen M1 bis M4 halten die Hände auch unterwegs an der Stange (Abweichung höchstens 2,5 cm).
def body_lean(lean, foot, upper, fore, hand=None, spread=-4):
    return merge(torso(lean), leg(-lean, -lean, foot), arm(upper, fore, fore if hand is None else hand, spread=spread))


BODY_CURL = {'A': body_lean(-70.5, 40, 159.6, 159.6), 'M1': body_lean(-66.75, 40, 137.0, 183.9), 'M2': body_lean(-63, 40, 126.8, 199.4),
             'M3': body_lean(-59.25, 40, 122.0, 214.3), 'M4': body_lean(-55.5, 40, 123.2, 231.2), 'B': body_lean(-52, 40, 132.6, 250.8, 255)}
M['m-curl-body-bar'] = merge(FRONT, {'anchor': ['ankles', None], 'ground': 'floor', 'hold': 'none', 'target': [0, 0.6, 0.8],
    'cam': [3.0, -1.6, 1.4], 'lens': 42, 'equip': {'bodyweight': [{'t': 'pullbar', 'len': 1.1}]},
    'props': [{'t': 'box', 'loc': [x, 1.2, 0.57], 'scale': [0.03, 0.03, 0.57], 'color': '#252B3A'} for x in (-0.6, 0.6)],
    'poses': BODY_CURL,
    'seq': [['A', 'B', 22, ['M1', 'M2', 'M3', 'M4']], ['B', 'B', 6], ['B', 'A', 26, ['M4', 'M3', 'M2', 'M1']], ['A', 'A', 6]]})
# Trizeps-Kickback liegend: Brust auf der 60°-Schrägbank, Oberarme waagrecht hinter dem Rumpf
M['m-tri-kickback-prone'] = merge(FRONT, {
    'anchor': ['ankles', [0, 0.04, 0.06]], 'ground': 'clamp', 'hold': 'both', 'axis': 'y',
    'cam': [2.7, 1.9, 1.45], 'target': [0, -0.35, 0.85], 'lens': 46,
    'props': [pad([0, -0.76, 0.95], [0.16, 0.04, 0.42], rot=30), {'t': 'box', 'loc': [0, -0.62, 0.3], 'scale': [0.14, 0.1, 0.3], 'color': '#252B3A'}],
    'poses': {'A': merge(torso(30, head=25), leg(-30, -30, -6), arm(-90, 0, 0, spread=-4)),
              'B': merge(torso(30, head=25), leg(-30, -30, -6), arm(-92, -92, -92, spread=-4))}, 'seq': SEQ})
# Trizepsdrücken mit dem eigenen Körper: Hände auf einer Stange in Brusthöhe, Körper schräg nach vorn
BODY_PRESS = {'A': body_lean(24, -2, 77, 77, spread=4), 'M1': body_lean(31, -2, 51.5, 117.0, spread=4),
              'M2': body_lean(38, -2, 54.6, 148.0, spread=4), 'M3': body_lean(45, -2, 79.8, 180.3, spread=4),
              'B': body_lean(52, -2, 114.2, 198.7, spread=4)}
M['m-tri-body-bar'] = merge(FRONT, {'anchor': ['ankles', None], 'ground': 'clamp', 'hold': 'none', 'target': [0, -0.55, 0.9],
    'cam': [3.3, -1.5, 1.35], 'lens': 42, 'equip': {'bodyweight': [{'t': 'pullbar', 'len': 1.1}]},
    'props': [{'t': 'box', 'loc': [x, -1.106, 0.6], 'scale': [0.03, 0.03, 0.6], 'color': '#252B3A'} for x in (-0.6, 0.6)],
    'poses': BODY_PRESS,
    'seq': [['A', 'B', 24, ['M1', 'M2', 'M3']], ['B', 'B', 6], ['B', 'A', 22, ['M3', 'M2', 'M1']], ['A', 'A', 6]]})
# Enges Kurzhanteldrücken quer zur Bank: nur die Schultern liegen auf, Becken tiefer, Füße am Boden
M['m-tri-press-across'] = merge(LYING, {'anchor': ['root', [0, 0.2, 0.36]], 'ground': 'none', 'hold': 'both', 'axis': 'z',
    'props': [{'t': 'box', 'loc': [0, 0.62, 0.21], 'scale': [0.6, 0.15, 0.21]}],
    'poses': {'A': merge(torso(-75, head=-80), leg(110, 8, 0, spread=10), arm(180, 180, 180, spread=4)),
              'B': merge(torso(-75, head=-80), leg(110, 8, 0, spread=10), arm(125, 255, 255, spread=-4))}, 'seq': SLOW})
# Fingercurls: Stange im Untergriff vor den Oberschenkeln, rollt in die Finger und wird wieder eingerollt
M['m-finger-curl'] = merge(FRONT, STAND, {'hold': 'both', 'light': True, 'cam': [1.9, -1.9, 1.05], 'target': [0, 0, 0.85], 'lens': 50, 'poses': {
    'A': merge(arm(0, 0, 0, spread=-6), {'grip': 0.45}), 'B': merge(arm(0, 0, -12, spread=-6), {'grip': 0.85}),
    'C': merge(arm(0, 0, 25, spread=-6), {'grip': 0.4})},
    'seq': [['A', 'B', 18], ['B', 'B', 4], ['B', 'C', 20], ['C', 'C', 8], ['C', 'A', 12]]})
# Trizepsstrecken kniend am oberen Kabelzug: Rücken zum Zug, Kopf und Oberarme auf der Bank davor
M['m-tri-kneel-cable'] = merge(LOW, {'anchor': ['knees', [0, 0.1, 0.05]], 'ground': 'floor', 'hold': 'both', 'pull': [0, 0.9, 2.0],
    'target': [0, -0.3, 0.7],
    'props': [{'t': 'box', 'loc': [0, -0.72, 0.31], 'scale': [0.6, 0.15, 0.31]}],
    'poses': {'A': merge(torso(68, head=70), leg(0, -90, -90, spread=6), arm(112, 235, 235, spread=4)),
              'B': merge(torso(68, head=70), leg(0, -90, -90, spread=6), arm(112, 112, 112, spread=4))}, 'seq': SLOW})
# Enger Curl liegend unter dem oberen Kabelzug: Kopf zum Zug, Oberarme senkrecht, Stange zum Kinn
M['m-curl-lying-high-cable'] = lying(hold='both', pull=[0, 1.15, 2.2], poses={
    'A': merge(LIE, arm(180, 180, 180, spread=4)), 'B': merge(LIE, arm(180, 300, 305, spread=4))}, seq=SLOW)
# Einarmiges Trizepsstrecken über Kopf, Rücken zum oberen Kabelzug
M['m-tri-overhead-cable-one'] = merge(FRONT, STAND, {'hold': 'R', 'pull': [-0.2, 0.8, 1.9], 'poses': {
    'A': merge(torso(25), leg(12, 0, sides='L'), leg(-8, -8, sides='R'), down('L'), arm(155, 285, 290, sides='R', spread=4)),
    'B': merge(torso(25), leg(12, 0, sides='L'), leg(-8, -8, sides='R'), down('L'), arm(155, 155, 155, sides='R', spread=4))}, 'seq': SLOW})
# Pullback: vor dem Kabelzug vorgebeugt, gleichzeitig ziehen und den Rücken aufrichten
M['m-pullback'] = merge(FRONT, STAND, {'hold': 'both', 'pull': [0, -1.5, 0.7], 'target': [0, -0.2, 0.9], 'poses': {
    'A': merge(torso(60, head=45), leg(-15, -35), arm(70, 70, 70, spread=-6)),
    'B': merge(torso(5), leg(-3, -6), arm(-40, 70, 75, spread=-6))}, 'seq': SLOW})
# Recruitment Pulls: an einer Griffleiste über Kopf, Füße am Boden, einarmig wenige Sekunden mit aller Kraft ziehen
BOARD = [{'t': 'box', 'loc': [0, 0.0, 1.935], 'scale': [0.45, 0.06, 0.03], 'color': '#3A4256'}]
M['m-recruitment-pull'] = merge(FRONT, STAND, {'hold': 'none', 'props': BOARD, 'cam': [3.0, -2.6, 1.6], 'target': [0, 0, 1.3],
    'poses': {'N': down(), 'R': merge(down('L'), arm(155, 192, 192, sides='R', spread=8))},
    'seq': [['N', 'R', 14], ['R', 'R', 96], ['R', 'N', 12]]})  # höchstens 6 s je Clip: eine Seite, die andere gleich
# Außenrotation liegend: bäuchlings, Oberarm waagrecht zur Seite, Ellbogen 90°, Unterarm von senkrecht nach vorn
PRONE = merge(torso(90, head=80), leg(-90, -90, -90, spread=4))
M['m-external-rotation-prone'] = merge(LYING, {'anchor': ['root', [0, -0.15, 0.52]], 'ground': 'none', 'hold': 'L',
    'props': [bench(y0=-0.55, y1=0.95, top=0.42)], 'cam': [2.1, -2.3, 1.25], 'target': [0, -0.35, 0.45], 'lens': 40,
    'poses': {'A': merge(PRONE, arm(150, 20, 20, sides='R', spread=60), side('upperarm', [0, -90], 'L'), side('forearm', 0, 'L'), side('hand', 0, 'L')),
              'B': merge(PRONE, arm(150, 20, 20, sides='R', spread=60), side('upperarm', [0, -90], 'L'), side('forearm', 90, 'L'), side('hand', 90, 'L'))},
    'seq': [['A', 'B', 20], ['B', 'B', 24], ['B', 'A', 26], ['A', 'A', 6]]})
# Außenrotation in Seitlage: Oberarm am Rumpf, Ellbogen 90°, Unterarm von vorn waagrecht nach oben zur Decke
# Seitlage links: Rumpf erst auf den Rücken (vor −90), dann um die Längsachse auf die linke Seite gerollt (seitlich −90);
# Beine und Arme mit derselben Drehung, je Seite mit eigenem Vorzeichen (render.py spiegelt "seitlich" für rechts).
SIDE_LIE = merge(torso([-90, -90]), {'thighL': [90, 90], 'shinL': [90, 90], 'footL': [0, 90], 'thighR': [90, -90], 'shinR': [90, -90], 'footR': [0, -90]},
                 {'upperarmL': -90, 'forearmL': [0, -90], 'handL': [0, -90]})
M['m-external-rotation-side'] = merge(LYING, {'anchor': ['root', [0, 0.25, 0.58]], 'ground': 'none', 'hold': 'R',
    'props': [bench(y0=-1.0, y1=1.1, top=0.42, width=0.24)], 'cam': [2.4, -1.6, 1.35], 'target': [0, 0.2, 0.65], 'lens': 40,
    'poses': {'A': merge(SIDE_LIE, {'upperarmR': [90, -90], 'forearmR': [0, 90], 'handR': [0, 90]}),
              'B': merge(SIDE_LIE, {'upperarmR': [90, -90], 'forearmR': [0, 180], 'handR': [0, 180]})},
    'seq': [['A', 'B', 20], ['B', 'B', 24], ['B', 'A', 26], ['A', 'A', 6]]})

# ---------- Spezifikation je Bewegung (für die Issues und die Abnahme) ----------
# start: Ausgangslage; pose: was jede Pose zeigt; ruhig: was sich nicht bewegt; boden: Kontaktpunkte; ablauf: Tempo
SPEC = {
    'm-curl-stand': {
        'start': 'Aufrecht stehend, Füße hüftbreit, Knie locker gestreckt. Gewicht in beiden Händen vor den Oberschenkeln, Arme gestreckt, Ellbogen dicht am Rumpf.',
        'pose': {'A': 'Arme gestreckt, Gewicht hängt vor den Oberschenkeln.', 'B': 'Ellbogen maximal gebeugt (etwa 145°), Gewicht vor den Schultern, Oberarme bleiben senkrecht am Rumpf (höchstens 6° nach hinten).'},
        'ruhig': 'Rumpf, Hüfte, Knie, Füße und Oberarme; kein Schwung aus dem Rücken, die Ellbogen wandern nicht nach vorn.',
        'boden': 'Beide Füße ganz am Boden, ohne zu rutschen.'},
    'm-curl-alternate': {
        'start': 'Aufrecht stehend, Füße hüftbreit, in jeder Hand ein Gewicht, Arme gestreckt neben dem Körper.',
        'pose': {'A': 'Beide Arme gestreckt.', 'L': 'Linker Ellbogen maximal gebeugt (etwa 145°), rechter Arm bleibt gestreckt.', 'R': 'Rechter Ellbogen maximal gebeugt, linker Arm bleibt gestreckt.'},
        'ruhig': 'Rumpf, Beine und beide Oberarme; der jeweils ruhende Arm bleibt gestreckt hängen.',
        'boden': 'Beide Füße ganz am Boden.'},
    'm-curl-stand-one': {
        'start': 'Aufrecht stehend, Füße hüftbreit, Gewicht oder Griff in der rechten Hand, linker Arm hängt locker.',
        'pose': {'A': 'Rechter Arm gestreckt.', 'B': 'Rechter Ellbogen maximal gebeugt (etwa 145°), Oberarm bleibt am Rumpf.'},
        'ruhig': 'Rumpf, Beine, linker Arm, rechter Oberarm.',
        'boden': 'Beide Füße ganz am Boden.'},
    'm-curl-wide': {
        'start': 'Aufrecht stehend, Hände weiter als schulterbreit, Arme gestreckt und leicht abgespreizt.',
        'pose': {'A': 'Arme gestreckt, Hände außerhalb der Oberschenkel.', 'B': 'Ellbogen maximal gebeugt, Hände außen vor den Schultern.'},
        'ruhig': 'Rumpf, Beine, Oberarme.', 'boden': 'Beide Füße ganz am Boden.'},
    'm-curl-drag': {
        'start': 'Aufrecht stehend, Gewicht vor den Oberschenkeln, Arme gestreckt.',
        'pose': {'A': 'Arme gestreckt.', 'B': 'Ellbogen nach hinten gezogen (Oberarme etwa 55° hinter der Senkrechten), Gewicht dicht am Körper bis zur unteren Brust hochgezogen.'},
        'ruhig': 'Rumpf und Beine; das Gewicht bleibt während der ganzen Bewegung dicht am Körper.',
        'boden': 'Beide Füße ganz am Boden.'},
    'm-curl-to-press': {
        'start': 'Aufrecht stehend, in jeder Hand eine Kurzhantel, Arme gestreckt.',
        'pose': {'A': 'Arme gestreckt.', 'B': 'Curl: Ellbogen gebeugt, Hanteln vor den Schultern.', 'C': 'Drücken: Arme senkrecht über dem Kopf gestreckt.'},
        'ruhig': 'Rumpf und Beine.', 'boden': 'Beide Füße ganz am Boden.'},
    'm-curl-seated': {
        'start': 'Aufrecht sitzend auf einer Bank, Oberschenkel waagrecht, Füße flach am Boden, Arme hängen gestreckt neben der Bank.',
        'pose': {'A': 'Arme gestreckt neben der Bank.', 'B': 'Ellbogen maximal gebeugt, Gewichte vor den Schultern.'},
        'ruhig': 'Rumpf, Becken auf der Bank, Beine, Oberarme.', 'boden': 'Becken auf der Bank, Füße flach am Boden.'},
    'm-curl-incline': {
        'start': 'Rücklings auf einer 45°-Schrägbank, Kopf an der Lehne, Füße am Boden. Arme hängen senkrecht hinter der Rumpflinie.',
        'pose': {'A': 'Arme senkrecht hängend (Schulter etwa 45° gestreckt gegenüber dem Rumpf).', 'B': 'Ellbogen gebeugt bis etwa 130°, Oberarme bleiben senkrecht.'},
        'ruhig': 'Rumpf an der Lehne, Beine, Oberarme.', 'boden': 'Rücken an der Lehne, Becken auf dem Sitz, Füße am Boden.'},
    'm-curl-preacher': {
        'start': 'Sitzend am Scott-Pult, Rückseite der Oberarme liegt auf dem schrägen Polster (45°), Achseln am oberen Rand.',
        'pose': {'A': 'Arme fast gestreckt auf dem Polster (Ellbogen etwa 5° gebeugt).', 'B': 'Ellbogen gebeugt bis etwa 125°, Gewicht vor den Schultern.'},
        'ruhig': 'Rumpf, Beine, Oberarme liegen ständig auf dem Polster.', 'boden': 'Becken auf dem Sitz, Füße am Boden.'},
    'm-curl-preacher-one': {
        'start': 'Wie am Scott-Pult, nur der rechte Oberarm liegt auf dem Polster, der linke hängt locker.',
        'pose': {'A': 'Rechter Arm fast gestreckt auf dem Polster.', 'B': 'Rechter Ellbogen gebeugt bis etwa 125°.'},
        'ruhig': 'Rumpf, Beine, linker Arm, rechter Oberarm auf dem Polster.', 'boden': 'Becken auf dem Sitz, Füße am Boden.'},
    'm-curl-preacher-one-out': {
        'start': 'Sitzend am Scott-Pult, Kurzhantel in der rechten Hand, rechter Oberarm auf dem Polster; der Oberkörper ist leicht vom arbeitenden Arm weg nach links gedreht, sodass die rechte Schulter nach außen rotiert ist. Der linke Arm hängt locker.',
        'pose': {'A': 'Rechter Arm fast gestreckt auf dem Polster.', 'B': 'Rechter Ellbogen gebeugt bis etwa 125°, Hantel vor der Schulter.'},
        'ruhig': 'Gedrehter Rumpf, Beine, linker Arm, rechter Oberarm auf dem Polster.', 'boden': 'Becken auf dem Sitz, Füße am Boden.'},
    'm-curl-preacher-one-in': {
        'start': 'Sitzend am Scott-Pult, Kurzhantel in der rechten Hand, rechter Oberarm auf dem Polster; der Oberkörper ist leicht zum arbeitenden Arm hin nach rechts gedreht, sodass die rechte Schulter nach innen rotiert ist. Der linke Arm hängt locker.',
        'pose': {'A': 'Rechter Arm fast gestreckt auf dem Polster.', 'B': 'Rechter Ellbogen gebeugt bis etwa 125°, Hantel vor der Schulter.'},
        'ruhig': 'Gedrehter Rumpf, Beine, linker Arm, rechter Oberarm auf dem Polster.', 'boden': 'Becken auf dem Sitz, Füße am Boden.'},
    'm-curl-drop': {
        'start': 'Aufrecht stehend, in jeder Hand eine Kurzhantel; beide Unterarme sind vor der Brust angehoben (Ellbogen etwa 105° gebeugt) und zeigen leicht zueinander, Oberarme am Rumpf.',
        'pose': {'A': 'Beide Unterarme oben auf Brusthöhe.', 'L': 'Linke Hantel langsam abgesenkt, bis der Arm fast gestreckt ist; die rechte bleibt oben.', 'R': 'Linke Hantel wieder oben, nun die rechte langsam abgesenkt; die linke bleibt oben.'},
        'ruhig': 'Rumpf, Beine, Oberarme; der jeweils andere Unterarm bleibt oben.', 'boden': 'Beide Füße ganz am Boden.'},
    'm-curl-incline-w': {
        'start': 'Rücklings auf einer etwa 60° steilen Schrägbank, Kopf an der Lehne, Füße am Boden; in jeder Hand eine Kurzhantel, Arme hängen gestreckt und leicht abgespreizt, Handflächen nach außen gedreht, sodass die Arme ein W bilden.',
        'pose': {'A': 'Arme gestreckt hängend, leicht nach außen.', 'B': 'Ellbogen gebeugt bis etwa 130°, Hanteln außen vor den Schultern; Oberarme bleiben, kein Schwung.'},
        'ruhig': 'Rumpf an der Lehne, Beine, Oberarme.', 'boden': 'Rücken an der Lehne, Becken auf dem Sitz, Füße am Boden.'},
    'm-curl-concentration': {
        'start': 'Auf der Bankkante sitzend, Beine weit gegrätscht, Oberkörper etwa 40° vorgebeugt. Rechter Ellbogen an der Innenseite des rechten Oberschenkels, Arm hängt gestreckt nach unten. Der linke Arm hängt locker vor dem linken Bein.',
        'pose': {'A': 'Rechter Arm gestreckt zwischen den Beinen.', 'B': 'Rechter Ellbogen gebeugt bis etwa 140°, Hantel vor der Schulter.'},
        'ruhig': 'Rumpf, Beine, linker Arm, rechter Oberarm am Oberschenkel.', 'boden': 'Becken auf der Bank, Füße flach am Boden.'},
    'm-curl-concentration-stand': {
        'start': 'Stehend, Oberkörper etwa 70° vorgebeugt, Knie leicht gebeugt; rechter Arm hängt senkrecht unter der Schulter.',
        'pose': {'A': 'Rechter Arm gestreckt hängend.', 'B': 'Rechter Ellbogen gebeugt bis etwa 140°, Oberarm bleibt senkrecht.'},
        'ruhig': 'Rumpf, Beine, linker Arm, rechter Oberarm.', 'boden': 'Beide Füße ganz am Boden.'},
    'm-curl-prone-incline': {
        'start': 'Bäuchlings auf einer Schrägbank (etwa 45°), Brust an der Lehne, Arme hängen senkrecht vor der Lehne nach unten.',
        'pose': {'A': 'Arme senkrecht hängend, gestreckt.', 'B': 'Ellbogen gebeugt bis etwa 135°, Oberarme bleiben senkrecht.'},
        'ruhig': 'Rumpf an der Lehne, Beine, Oberarme.', 'boden': 'Brust an der Lehne, Fußspitzen am Boden.'},
    'm-curl-lying-supine': {
        'start': 'Rücklings auf einer hohen Flachbank, Füße am Boden; Arme hängen gestreckt seitlich neben der Bank senkrecht nach unten.',
        'pose': {'A': 'Arme gestreckt nach unten.', 'B': 'Ellbogen gebeugt bis etwa 120°, Oberarme bleiben senkrecht.'},
        'ruhig': 'Körper auf der Bank, Beine, Oberarme.', 'boden': 'Rücken auf der Bank, Füße am Boden.'},
    'm-curl-lying-cable': {
        'start': 'Rücklings auf dem Boden, Beine gestreckt, Füße zum unteren Kabelzug. Stange mit Untergriff, Arme gestreckt, Oberarme neben dem Rumpf etwas angehoben.',
        'pose': {'A': 'Arme gestreckt Richtung Füße.', 'B': 'Ellbogen maximal gebeugt, Stange zur Brust.'},
        'ruhig': 'Rumpf und Beine am Boden, Oberarme.', 'boden': 'Ganzer Rücken, Gesäß und Beine liegen am Boden, nichts sinkt ein.'},
    'm-curl-high-cable': {
        'start': 'Stehend zwischen zwei oberen Kabelzügen, Oberarme seitlich waagrecht auf Schulterhöhe, Handflächen zeigen nach oben bzw. zum Körper.',
        'pose': {'A': 'Arme seitlich waagrecht gestreckt.', 'B': 'Ellbogen gebeugt bis etwa 120°, Hände neben den Ohren; Oberarme bleiben waagrecht.'},
        'ruhig': 'Rumpf, Beine, Oberarme.', 'boden': 'Beide Füße ganz am Boden.'},
    'm-curl-bayesian': {
        'start': 'Mit dem Rücken zum unteren Kabelzug in Schrittstellung (links vorn), rechter Arm zieht schräg hinter den Körper (Oberarm etwa 25° hinter der Senkrechten).',
        'pose': {'A': 'Rechter Arm gestreckt hinter dem Körper.', 'B': 'Rechter Ellbogen gebeugt bis etwa 140°, Oberarm bleibt hinten.'},
        'ruhig': 'Rumpf, Beine, linker Arm, rechter Oberarm.', 'boden': 'Beide Füße ganz am Boden.'},
    'm-curl-suspension': {
        'start': 'Schräg nach hinten gelehnt (etwa 30°), Körper gestreckt, Füße am Boden, Hände in den Schlingen vor dem Körper, Arme gestreckt.',
        'pose': {'A': 'Arme gestreckt, Körper schräg.', 'B': 'Ellbogen maximal gebeugt, Hände neben der Stirn, Körper dadurch etwas aufgerichtet (etwa 20°).'},
        'ruhig': 'Körper bleibt eine gerade Linie von Kopf bis Fuß.', 'boden': 'Fersen am Boden, ohne zu rutschen.'},
    'm-wrist-curl-seated': {
        'start': 'Sitzend auf der Bank, leicht vorgebeugt, Unterarme liegen waagrecht auf den Oberschenkeln, Hände ragen über die Knie hinaus.',
        'pose': {'A': 'Handgelenk nach unten gesenkt (etwa 30° unter der Unterarmlinie).', 'B': 'Handgelenk nach oben gebeugt (etwa 40° über der Unterarmlinie).'},
        'ruhig': 'Alles außer den Handgelenken; Unterarme bleiben auf den Oberschenkeln.', 'boden': 'Becken auf der Bank, Füße am Boden.'},
    'm-wrist-curl-bench': {
        'start': 'Kniend vor einer Flachbank, Unterarme liegen waagrecht auf der Bank, Hände ragen über die Bankkante.',
        'pose': {'A': 'Handgelenk nach unten gesenkt.', 'B': 'Handgelenk nach oben gebeugt.'},
        'ruhig': 'Alles außer den Handgelenken.', 'boden': 'Knie und Fußrücken am Boden, Unterarme auf der Bank.'},
    'm-wrist-curl-behind': {
        'start': 'Aufrecht stehend, Langhantel hinter dem Körper auf Gesäßhöhe, Arme gestreckt, Handflächen nach hinten.',
        'pose': {'A': 'Handgelenk gestreckt, Stange hängt.', 'B': 'Handgelenk nach hinten oben gebeugt (etwa 60°).'},
        'ruhig': 'Alles außer den Handgelenken.', 'boden': 'Beide Füße ganz am Boden.'},
    'm-grip-hold': {
        'start': 'Aufrecht stehend, Arme gestreckt neben dem Körper, in jeder Hand das Gewicht bzw. die Scheibe.',
        'pose': {'A': 'Halten.', 'B': 'Halten (gleiche Position).'},
        'ruhig': 'Ganzer Körper; Halteübung.', 'boden': 'Beide Füße ganz am Boden.'},
    'm-grip-squeeze': {
        'start': 'Aufrecht stehend, Ellbogen am Körper 80° gebeugt, Unterarme waagrecht nach vorn.',
        'pose': {'A': 'Hände geöffnet.', 'B': 'Hände drücken zu (Handgelenk leicht gebeugt).'},
        'ruhig': 'Alles außer den Händen.', 'boden': 'Beide Füße ganz am Boden.'},
    'm-dead-hang': {
        'start': 'Hängend an einer Stange, Hände etwas weiter als schulterbreit, Arme gestreckt über dem Kopf, Füße frei über dem Boden.',
        'pose': {'A': 'Hängen, Knie leicht gebeugt.', 'B': 'Hängen, Beine fast gestreckt.'},
        'ruhig': 'Arme und Schultern; Halteübung.', 'boden': 'Kein Bodenkontakt, die Füße hängen frei.'},
    'm-wrist-roller': {
        'start': 'Aufrecht stehend, Arme waagrecht vor dem Körper gestreckt, Hände halten die Wickelstange.',
        'pose': {'A': 'Handgelenke nach unten.', 'B': 'Handgelenke nach oben (Aufwickeln im Wechsel).'},
        'ruhig': 'Rumpf, Beine, Arme bleiben waagrecht.', 'boden': 'Beide Füße ganz am Boden.'},
    'm-arm-circles': {
        'start': 'Aufrecht stehend, Arme seitlich waagrecht gestreckt.',
        'pose': {'A': 'Arme waagrecht.', 'B': 'Arme etwa 15° nach oben.', 'C': 'Arme waagrecht.', 'D': 'Arme etwa 15° nach unten (kleine Kreise).'},
        'ruhig': 'Rumpf und Beine.', 'boden': 'Beide Füße ganz am Boden.'},
    'm-wall-slides': {
        'start': 'Mit dem Rücken an der Wand stehend, Oberarme seitlich, Ellbogen 90° gebeugt (W-Haltung), Handrücken an der Wand.',
        'pose': {'A': 'W-Haltung.', 'B': 'Arme an der Wand entlang nach oben gestreckt (Y-Haltung).'},
        'ruhig': 'Rücken, Becken und Kopf bleiben an der Wand, Beine ruhig.', 'boden': 'Beide Füße ganz am Boden.'},
    'm-tri-pushdown': {
        'start': 'Aufrecht stehend vor dem oberen Kabelzug, Oberkörper leicht vorgeneigt (etwa 8°), Oberarme am Rumpf, Ellbogen etwa 100° gebeugt, Unterarme schräg nach oben.',
        'pose': {'A': 'Ellbogen gebeugt, Griff vor der Brust.', 'B': 'Arme ganz nach unten gestreckt, Griff vor den Oberschenkeln.'},
        'ruhig': 'Rumpf, Beine, Oberarme bleiben am Rumpf.', 'boden': 'Beide Füße ganz am Boden.'},
    'm-tri-pushdown-one': {
        'start': 'Wie beim Trizepsdrücken am Kabel, nur mit der rechten Hand an einem Einzelgriff.',
        'pose': {'A': 'Rechter Ellbogen gebeugt.', 'B': 'Rechter Arm gestreckt nach unten.'},
        'ruhig': 'Rumpf, Beine, linker Arm, rechter Oberarm.', 'boden': 'Beide Füße ganz am Boden.'},
    'm-tri-overhead': {
        'start': 'Aufrecht stehend, beide Hände halten ein Gewicht über dem Kopf, Oberarme senkrecht neben dem Kopf.',
        'pose': {'A': 'Ellbogen maximal gebeugt, Gewicht hinter dem Nacken.', 'B': 'Arme senkrecht über dem Kopf gestreckt.'},
        'ruhig': 'Rumpf, Beine, Oberarme zeigen ständig nach oben.', 'boden': 'Beide Füße ganz am Boden.'},
    'm-tri-overhead-one': {
        'start': 'Aufrecht stehend, rechter Oberarm senkrecht neben dem Kopf, linker Arm hängt.',
        'pose': {'A': 'Rechter Ellbogen maximal gebeugt, Gewicht hinter dem Kopf.', 'B': 'Rechter Arm senkrecht gestreckt.'},
        'ruhig': 'Rumpf, Beine, rechter Oberarm.', 'boden': 'Beide Füße ganz am Boden.'},
    'm-tri-overhead-seated': {
        'start': 'Aufrecht sitzend auf der Bank, beide Hände halten ein Gewicht über dem Kopf.',
        'pose': {'A': 'Ellbogen maximal gebeugt, Gewicht hinter dem Nacken.', 'B': 'Arme senkrecht gestreckt.'},
        'ruhig': 'Rumpf, Becken, Beine, Oberarme.', 'boden': 'Becken auf der Bank, Füße flach am Boden.'},
    'm-tri-overhead-cable': {
        'start': 'Mit dem Rücken zum Kabelzug in Schrittstellung, Oberkörper etwa 35° vorgebeugt, Oberarme neben dem Kopf schräg nach vorn oben, Griff hinter dem Kopf.',
        'pose': {'A': 'Ellbogen maximal gebeugt, Hände hinter dem Kopf.', 'B': 'Arme in Verlängerung der Oberarme schräg nach vorn oben gestreckt.'},
        'ruhig': 'Rumpf, Beine, Oberarme.', 'boden': 'Beide Füße ganz am Boden.'},
    'm-tri-skull': {
        'start': 'Rücklings auf der Flachbank, Füße am Boden, Arme senkrecht nach oben gestreckt, leicht Richtung Kopf geneigt.',
        'pose': {'A': 'Arme gestreckt über der Brust.', 'B': 'Ellbogen gebeugt bis etwa 130°, Gewicht neben bzw. über der Stirn.'},
        'ruhig': 'Körper auf der Bank, Beine, Oberarme (nur wenig nach hinten).', 'boden': 'Rücken auf der Bank, Füße am Boden.'},
    'm-tri-skull-floor': {
        'start': 'Rücklings auf dem Boden, Knie angewinkelt, Füße flach; Arme senkrecht nach oben gestreckt.',
        'pose': {'A': 'Arme gestreckt über der Brust.', 'B': 'Ellbogen gebeugt bis etwa 130°, Gewicht über der Stirn.'},
        'ruhig': 'Körper am Boden, Beine, Oberarme.', 'boden': 'Rücken, Gesäß und Füße am Boden, nichts sinkt ein.'},
    'm-tri-skull-incline': {
        'start': 'Rücklings auf der 45°-Schrägbank, Füße am Boden, Arme senkrecht nach oben.',
        'pose': {'A': 'Arme gestreckt.', 'B': 'Ellbogen gebeugt bis etwa 130°, Gewicht hinter dem Kopf.'},
        'ruhig': 'Körper an der Lehne, Beine, Oberarme.', 'boden': 'Rücken an der Lehne, Becken auf dem Sitz, Füße am Boden.'},
    'm-tri-skull-decline': {
        'start': 'Rücklings auf der Negativbank (Kopf tiefer als Becken), Beine eingehakt, Arme senkrecht nach oben.',
        'pose': {'A': 'Arme gestreckt.', 'B': 'Ellbogen gebeugt bis etwa 130°, Gewicht über der Stirn.'},
        'ruhig': 'Körper auf der Bank, Beine, Oberarme.', 'boden': 'Rücken auf der Bank.'},
    'm-tri-close-press': {
        'start': 'Rücklings auf der Flachbank, enger Griff (etwa schulterbreit), Arme senkrecht über der Brust gestreckt.',
        'pose': {'A': 'Arme gestreckt.', 'B': 'Gewicht zur unteren Brust gesenkt, Ellbogen dicht am Körper.'},
        'ruhig': 'Körper auf der Bank, Beine.', 'boden': 'Rücken auf der Bank, Füße am Boden.'},
    'm-tri-tate': {
        'start': 'Rücklings auf der Flachbank, Kurzhanteln über der Brust, Ellbogen zeigen nach außen.',
        'pose': {'A': 'Arme gestreckt.', 'B': 'Ellbogen nach außen gebeugt, Hanteln zur Brust gesenkt.'},
        'ruhig': 'Körper, Beine, Oberarme.', 'boden': 'Rücken auf der Bank, Füße am Boden.'},
    'm-tri-kickback': {
        'start': 'Stehend, Oberkörper etwa 70° vorgebeugt, Knie leicht gebeugt, Oberarme waagrecht neben dem Rumpf nach hinten, Unterarme hängen senkrecht.',
        'pose': {'A': 'Ellbogen 75° gebeugt, Unterarme senkrecht.', 'B': 'Arme nach hinten gestreckt in Verlängerung der Oberarme.'},
        'ruhig': 'Rumpf, Beine, Oberarme.', 'boden': 'Beide Füße ganz am Boden.'},
    'm-tri-kickback-one': {
        'start': 'Stehend vorgebeugt (etwa 70°), linker Arm hängt locker nach vorn, rechter Oberarm waagrecht neben dem Rumpf nach hinten.',
        'pose': {'A': 'Rechter Ellbogen gebeugt, Unterarm senkrecht.', 'B': 'Rechter Arm nach hinten gestreckt.'},
        'ruhig': 'Rumpf, Beine, linker Arm, rechter Oberarm.', 'boden': 'Beide Füße ganz am Boden.'},
    'm-tri-kickback-seated': {
        'start': 'Auf der Bankkante sitzend, Oberkörper weit vorgebeugt (etwa 65°), Oberarme neben dem Rumpf nach hinten.',
        'pose': {'A': 'Ellbogen gebeugt, Unterarme hängen.', 'B': 'Arme nach hinten gestreckt.'},
        'ruhig': 'Rumpf, Becken, Beine, Oberarme.', 'boden': 'Becken auf der Bank, Füße am Boden.'},
    'm-tri-high-cross': {
        'start': 'Stehend zwischen zwei oberen Kabelzügen, Griffe über Kreuz, Oberarme seitlich waagrecht, Ellbogen gebeugt, Hände vor dem Kopf.',
        'pose': {'A': 'Ellbogen gebeugt.', 'B': 'Arme seitlich gestreckt.'},
        'ruhig': 'Rumpf, Beine, Oberarme.', 'boden': 'Beide Füße ganz am Boden.'},
    'm-tri-suspension': {
        'start': 'Schräg nach vorn gelehnt (etwa 35°), Körper gestreckt, Füße am Boden, Hände in den Schlingen bzw. an der Stange, Ellbogen gebeugt, Hände über dem Kopf.',
        'pose': {'A': 'Ellbogen maximal gebeugt, Körper schräg nach vorn.', 'B': 'Arme gestreckt, Körper dadurch aufgerichtet (etwa 25°).'},
        'ruhig': 'Körper bleibt eine gerade Linie.', 'boden': 'Fußballen am Boden, ohne zu rutschen.'},
    'm-tri-body-up': {
        'start': 'Unterarmstütz: Körper gestreckt, Ellbogen unter den Schultern, Fußspitzen am Boden.',
        'pose': {'A': 'Auf den Unterarmen.', 'B': 'Auf die Hände hochgedrückt, Arme gestreckt.'},
        'ruhig': 'Körper bleibt gerade.', 'boden': 'Fußspitzen und Unterarme bzw. Hände am Boden.'},
    'm-tri-dip-machine': {
        'start': 'Aufrecht sitzend an der Dip-Maschine, Griffe seitlich neben dem Rumpf, Ellbogen gebeugt.',
        'pose': {'A': 'Ellbogen gebeugt, Griffe auf Brusthöhe.', 'B': 'Arme nach unten gestreckt.'},
        'ruhig': 'Rumpf, Becken, Beine.', 'boden': 'Becken auf dem Sitz, Füße am Boden.'},
    'm-tri-skull-one': {
        'start': 'Rücklings auf der Flachbank, Füße am Boden, rechter Arm senkrecht nach oben gestreckt, linker Arm hängt neben der Bank.',
        'pose': {'A': 'Rechter Arm gestreckt über der Schulter.', 'B': 'Rechter Ellbogen gebeugt bis etwa 135°, Hantel neben dem Kopf.'},
        'ruhig': 'Körper auf der Bank, Beine, linker Arm, rechter Oberarm.', 'boden': 'Rücken auf der Bank, Füße am Boden.'},
    'm-tri-kickback-bench': {
        'start': 'Linkes Knie und linke Hand auf der Flachbank, rechter Fuß am Boden, Rücken waagrecht. Rechter Oberarm liegt waagrecht neben dem Rumpf, Unterarm hängt senkrecht.',
        'pose': {'A': 'Rechter Ellbogen etwa 80° gebeugt, Unterarm senkrecht.', 'B': 'Rechter Arm nach hinten gestreckt in Verlängerung des Oberarms.'},
        'ruhig': 'Rumpf, Beine, linker Arm, rechter Oberarm.', 'boden': 'Linkes Knie und linke Hand auf der Bank, rechter Fuß am Boden.'},
    'm-wrist-curl-seated-one': {
        'start': 'Sitzend auf der Bank, leicht vorgebeugt, rechter Unterarm liegt waagrecht auf dem rechten Oberschenkel, Hand ragt über das Knie.',
        'pose': {'A': 'Rechtes Handgelenk nach unten gesenkt.', 'B': 'Rechtes Handgelenk nach oben gebeugt.'},
        'ruhig': 'Alles außer dem rechten Handgelenk.', 'boden': 'Becken auf der Bank, Füße am Boden.'},
    'm-curl-preacher-stand-one': {
        'start': 'Stehend hinter einer Schrägbank, Oberkörper leicht vorgeneigt, rechter Oberarm liegt schräg auf der Lehne, linker Arm hängt.',
        'pose': {'A': 'Rechter Arm fast gestreckt auf der Lehne.', 'B': 'Rechter Ellbogen gebeugt bis etwa 125°, Hantel vor der Schulter.'},
        'ruhig': 'Rumpf, Beine, linker Arm, rechter Oberarm auf der Lehne.', 'boden': 'Beide Füße ganz am Boden.'},
    # Nach Online-Recherche (14.12.2026)
    'm-axe-hold': {
        'start': 'Aufrecht stehend, Füße hüftbreit, in jeder Hand eine Kurzhantel im Neutralgriff, Arme hängen neben dem Körper.',
        'pose': {'A': 'Arme hängen gestreckt neben dem Körper.', 'B': 'Gestreckte Arme seitlich bis auf Schulterhöhe gehoben (Körper bildet ein T), Ellbogen gestreckt.'},
        'ruhig': 'Rumpf, Beine und Ellbogen (bleiben gestreckt); in B wird drei Sekunden gehalten.',
        'boden': 'Beide Füße ganz am Boden.'},
    'm-hercules-hold': {
        'start': 'Aufrecht stehend genau zwischen zwei Kabeltürmen, je Hand ein Griff, beide Seile laufen etwas unter Schulterhöhe nach außen und sind gespannt.',
        'pose': {'A': 'Arme hängen leicht abgespreizt (etwa 12°), Seile gespannt.', 'B': 'Arme gestreckt etwa 35° seitlich vom Körper gehalten, gegen den Zug nach außen.'},
        'ruhig': 'Rumpf, Beine und Ellbogen; in B wird drei Sekunden gehalten (Halteübung).',
        'boden': 'Beide Füße ganz am Boden.'},
    'm-curl-kong': {
        'start': 'Aufrecht stehend, in jeder Hand eine Kurzhantel, Ellbogen leicht gebeugt, Unterarme etwa 45° einwärts gedreht (zwischen Hammer- und Obergriff).',
        'pose': {'A': 'Beide Arme hängen, Ellbogen leicht gebeugt.', 'L': 'Linker Arm gebeugt, die Hantel ist mit dem Daumen voran schräg zur Mitte der oberen Brust geführt; rechter Arm hängt.', 'R': 'Rechter Arm ebenso zur Brustmitte, linker Arm hängt.'},
        'ruhig': 'Rumpf und Beine; der jeweils ruhende Arm bleibt hängen.',
        'boden': 'Beide Füße ganz am Boden.'},
    'm-curl-shoulder-high': {
        'start': 'Aufrecht stehend, in jeder Hand eine Kurzhantel, Oberarme waagrecht nach vorn gehoben (Ellbogen auf Schulterhöhe), Arme gestreckt.',
        'pose': {'A': 'Arme waagrecht nach vorn gestreckt.', 'B': 'Ellbogen etwa 135° gebeugt, Hanteln an den Schultern, Oberarme bleiben waagrecht.'},
        'ruhig': 'Rumpf, Beine, Oberarme bleiben auf Schulterhöhe; das Strecken (B → A) dauert gut doppelt so lang wie das Beugen.',
        'boden': 'Beide Füße ganz am Boden.'},
    'm-curl-body-bar': {
        'start': 'Stange auf Brusthöhe in einem Gestell, Untergriff schulterbreit. Körper gerade und etwa 70° nach hinten geneigt, Fersen am Boden, Arme gestreckt zur Stange.',
        'pose': {'A': 'Arme gestreckt, Körper etwa 70° schräg.', 'B': 'Ellbogen etwa 120° gebeugt, Stange vor der Stirn, Körper dadurch auf etwa 52° aufgerichtet.',
                 'M1': 'Zwischenstellung (Hände an der Stange).', 'M2': 'Zwischenstellung (Hände an der Stange).', 'M3': 'Zwischenstellung (Hände an der Stange).', 'M4': 'Zwischenstellung (Hände an der Stange).'},
        'ruhig': 'Körper bleibt eine gerade Linie von Kopf bis Fuß; Hände bleiben an der Stange, Fersen am Boden (Drehpunkt).',
        'boden': 'Fersen am Boden, ohne zu rutschen; Hände an der Stange.'},
    'm-tri-kickback-prone': {
        'start': 'Bäuchlings an einer etwa 60° steilen Schräglehne, Brust und Oberkörper liegen an, Körper fast gestreckt, Fußballen am Boden. Oberarme waagrecht hinter dem Rumpf, Unterarme hängen senkrecht, je Hand eine Kurzhantel.',
        'pose': {'A': 'Ellbogen 90° gebeugt, Unterarme senkrecht.', 'B': 'Arme nach hinten gestreckt in Verlängerung der Oberarme.'},
        'ruhig': 'Rumpf an der Lehne, Beine, Oberarme bleiben waagrecht.',
        'boden': 'Brust an der Lehne, Fußballen am Boden.'},
    'm-tri-body-bar': {
        'start': 'Stange in einem Gestell auf Brusthöhe. Schulterbreit fassen, einen großen Schritt zurück, Füße zusammen; Körper gerade und etwa 24° nach vorn gelehnt, Arme gestreckt auf der Stange.',
        'pose': {'A': 'Arme gestreckt, Körper lehnt an der Stange.', 'B': 'Ellbogen etwa 85° gebeugt, Körper gesenkt, Stirn kommt unter die Stange (Körper etwa 52° geneigt).',
                 'M1': 'Zwischenstellung (Hände an der Stange).', 'M2': 'Zwischenstellung (Hände an der Stange).', 'M3': 'Zwischenstellung (Hände an der Stange).'},
        'ruhig': 'Körper bleibt eine gerade Linie; Hände an der Stange, Fußballen am Boden.',
        'boden': 'Fußballen am Boden, ohne zu rutschen; Hände an der Stange.'},
    'm-tri-press-across': {
        'start': 'Quer über einer Flachbank, nur die Schultern liegen auf, Becken tiefer als die Bank, Knie gebeugt, Füße flach am Boden. Eine Kurzhantel senkrecht mit beiden Händen (Handflächen an der Unterseite der oberen Scheibe) über der Brust, Arme gestreckt.',
        'pose': {'A': 'Arme senkrecht über der Brust gestreckt.', 'B': 'Hantel zur Brust gesenkt, Ellbogen dicht am Körper.'},
        'ruhig': 'Schultern auf der Bank, Becken, Beine.', 'boden': 'Schultern auf der Bank, Füße flach am Boden.'},
    'm-finger-curl': {
        'start': 'Aufrecht stehend, Füße etwas weiter als schulterbreit, Langhantel im Untergriff (Handflächen nach vorn) schulterbreit, Arme gestreckt vor den Oberschenkeln.',
        'pose': {'A': 'Stange liegt in der Handfläche.', 'B': 'Finger geöffnet, die Stange ist bis in die Fingerspitzen gerollt (Handgelenk leicht gestreckt).', 'C': 'Finger geschlossen und Handgelenk eingerollt, Stange so hoch wie möglich; kurz halten.'},
        'ruhig': 'Rumpf, Beine, Ober- und Unterarme; nur Finger und Handgelenk arbeiten.',
        'boden': 'Beide Füße ganz am Boden.'},
    'm-tri-kneel-cable': {
        'start': 'Kniend mit dem Rücken zum oberen Kabelzug, eine Bank quer davor. Kopf und Rückseite der Oberarme liegen auf der Bank, Oberarme neben dem Kopf; Stange im Obergriff (Hände etwa 15 cm auseinander), Ellbogen gebeugt, Unterarme zeigen zum Kabelzug.',
        'pose': {'A': 'Ellbogen etwa 120° gebeugt, Stange hinter dem Kopf.', 'B': 'Ellbogen gestreckt, Arme waagrecht nach vorn in Verlängerung der Oberarme.'},
        'ruhig': 'Rumpf, Knie, Kopf und Oberarme auf der Bank.',
        'boden': 'Knie und Fußrücken am Boden, Oberarme und Kopf auf der Bank.'},
    'm-curl-lying-high-cable': {
        'start': 'Rücklings auf einer Flachbank, Kopf zum oberen Kabelzug am Bankende, Füße am Boden. Gerade Stange im Untergriff schulterbreit, Arme senkrecht über den Schultern gestreckt (90° zum Rumpf), Ellbogen eng.',
        'pose': {'A': 'Arme senkrecht gestreckt.', 'B': 'Nur die Unterarme bewegt: Ellbogen etwa 120° gebeugt, Stange am Kinn.'},
        'ruhig': 'Körper auf der Bank, Beine; die Oberarme bleiben senkrecht.',
        'boden': 'Rücken auf der Bank, Füße am Boden.'},
    'm-tri-overhead-cable-one': {
        'start': 'Mit dem Rücken zum oberen Kabelzug in Schrittstellung, Oberkörper etwa 25° vorgeneigt, rechter Oberarm neben dem Kopf, Griff mit der rechten Hand hinter dem Kopf; linker Arm hängt.',
        'pose': {'A': 'Rechter Ellbogen maximal gebeugt, Hand hinter dem Kopf.', 'B': 'Rechter Arm nach vorn oben gestreckt in Verlängerung des Oberarms.'},
        'ruhig': 'Rumpf, Beine, linker Arm, rechter Oberarm.', 'boden': 'Beide Füße ganz am Boden.'},
    'm-pullback': {
        'start': 'Einige Schritte vor dem unteren Kabelzug, Griffe in beiden Händen, in der Hüfte etwa 60° vorgebeugt, Knie leicht gebeugt, Rücken gerade, Arme gestreckt zum Kabelzug.',
        'pose': {'A': 'Vorgebeugt, Arme gestreckt nach vorn unten.', 'B': 'Oberkörper aufgerichtet und gleichzeitig die Griffe zum Bauch gezogen, Ellbogen hinter dem Körper.'},
        'ruhig': 'Füße; Rücken bleibt gerade (Aufrichten nur aus der Hüfte).', 'boden': 'Beide Füße ganz am Boden.'},
    'm-recruitment-pull': {
        'start': 'Aufrecht unter einem Griffbrett über dem Kopf, Füße bleiben am Boden, Arme hängen.',
        'pose': {'N': 'Beide Arme hängen.', 'R': 'Rechte Hand fasst eine Leiste über dem Kopf, Ellbogen etwa 37° gebeugt (rund 140° zwischen Ober- und Unterarm); vier Sekunden mit aller Kraft ziehen, ohne dass sich der Körper bewegt. Danach dasselbe mit der linken Hand (im Clip nur rechts gezeigt).'},
        'ruhig': 'Rumpf, Beine und der freie Arm; beim Ziehen bewegt sich nichts (Halteübung).', 'boden': 'Beide Füße ganz am Boden.'},
    'm-external-rotation-prone': {
        'start': 'Bäuchlings auf einer Flachbank, Kopf liegt auf dem rechten Unterarm. Linker Oberarm waagrecht zur Seite (90° zum Rumpf), Ellbogen 90° gebeugt, Unterarm mit der Kurzhantel hängt senkrecht nach unten.',
        'pose': {'A': 'Unterarm senkrecht nach unten.', 'B': 'Unterarm nach vorn gedreht, bis er waagrecht Richtung Kopf zeigt (Außenrotation der Schulter); eine Sekunde halten.'},
        'ruhig': 'Körper auf der Bank, Beine, rechter Arm; linker Oberarm bleibt waagrecht, Ellbogen bleibt 90° gebeugt.',
        'boden': 'Körper auf der Bank, Fußspitzen am Bankende.'},
    'm-external-rotation-side': {
        'start': 'In Seitlage links auf einer Flachbank, Kopf auf dem linken Arm. Rechter Oberarm liegt am Rumpf, Ellbogen 90° gebeugt, Unterarm mit der Kurzhantel waagrecht vor dem Bauch.',
        'pose': {'A': 'Unterarm waagrecht vor dem Körper.', 'B': 'Unterarm in einem Halbkreis nach oben gedreht, bis er senkrecht zur Decke zeigt (Außenrotation der Schulter); eine Sekunde halten.'},
        'ruhig': 'Körper in Seitlage, Beine, linker Arm; rechter Oberarm bleibt am Rumpf, Ellbogen bleibt 90° gebeugt.',
        'boden': 'Körper liegt auf der Bank.'},
}

