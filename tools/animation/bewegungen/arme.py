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
LIE_FLOOR = merge(torso(-90), leg(40, -45, spread=6))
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
}
