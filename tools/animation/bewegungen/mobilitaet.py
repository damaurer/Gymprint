"""Bewegungen für Dehnen und Mobilität (Charge 2). Dehnungen zeigen das Einnehmen der Dehnstellung, das Halten und das
Lösen; Partnerdehnungen (anspannen, dann vom Partner weiter gedehnt) zeigen nur die übende Person: erst die
Ausgangsstellung (Anspannen ohne Bewegung), danach die tiefere Dehnstellung."""
from lib import arm, bench, leg, merge, pad, seat, side

FRONT = {'cam': [2.7, -2.6, 1.15], 'target': [0, 0, 0.9], 'lens': 52}
FACE = {'cam': [0.6, -3.8, 1.2], 'target': [0, 0, 0.95], 'lens': 50}  # von vorn (Seitneigung, Arme seitlich)
SIDE = {'cam': [-3.4, -1.3, 1.2], 'target': [0, 0, 0.85], 'lens': 48}  # von der rechten Seite, leicht von vorn
BACK = {'cam': [1.6, 3.4, 1.3], 'target': [0, 0, 1.0], 'lens': 50}  # von hinten
FLOOR_CAM = {'cam': [3.0, -1.6, 1.5], 'target': [0, -0.1, 0.35], 'lens': 40}
FLOOR_LONG = {'cam': [3.2, -1.2, 1.7], 'target': [0, -0.2, 0.25], 'lens': 36}
STAND = {'anchor': ['ankles', None]}
HOLD = [['A', 'B', 18], ['B', 'B', 72], ['B', 'A', 18], ['A', 'A', 8]]  # einnehmen, 3 s halten, lösen
HOLD2 = [['A', 'B', 18], ['B', 'B', 36], ['B', 'C', 18], ['C', 'C', 36], ['C', 'A', 20], ['A', 'A', 6]]
PNF = [['A', 'A', 40], ['A', 'B', 24], ['B', 'B', 60], ['B', 'A', 20]]  # anspannen (ohne Bewegung), Partner dehnt weiter
REPS = [['A', 'B', 16], ['B', 'B', 4], ['B', 'A', 16], ['A', 'A', 4], ['A', 'B', 16], ['B', 'B', 4], ['B', 'A', 16], ['A', 'A', 4]]
SWING = [['A', 'B', 12], ['B', 'C', 20], ['C', 'B', 20], ['B', 'A', 12]]


def T(fwd=0, side_=0, twist=0, spine=None, chest=None, neck=None, head=None, root=None):
    """Rumpf: Neigung nach vorn, Seitneigung (+ = nach links), Drehung (+ = nach links); Abschnitte einzeln überschreibbar
    (Zahl = Neigung, Liste = [vor, seitlich, Drehung])."""
    def v(x, s, t):
        return x if isinstance(x, list) else [x, s, t]
    s = fwd if spine is None else spine
    c = s if chest is None else chest
    n = c if neck is None else neck
    h = n if head is None else head
    r = fwd if root is None else root
    return {'root': r if isinstance(r, list) else [r, 0, 0], 'spine': v(s, side_, twist), 'chest': v(c, side_, twist),
            'upperchest': v(c, side_, twist), 'neck': v(n, side_, twist), 'head': v(h, side_, twist)}


def A(sides, up, fore=None, hand=None):
    """Arm mit vollen Winkeln [vor, seitlich (− = außen), Hochachse (+ = außen)] je Abschnitt."""
    fore = up if fore is None else fore
    hand = fore if hand is None else hand
    return merge(side('upperarm', up, sides), side('forearm', fore, sides), side('hand', hand, sides))


def L(sides, thigh, shin=None, foot=0):
    """Bein mit vollen Winkeln je Abschnitt (Zahl oder Liste [vor, seitlich (− = außen), Hochachse])."""
    shin = thigh if shin is None else shin
    return merge(side('thigh', thigh, sides), side('shin', shin, sides), side('foot', foot, sides))


HIPS = A('LR', [-20, -40, 0], [-20, 75, 0], [-20, 75, 0])  # Hände in die Hüften gestützt
NECK_HANDS = A('LR', [100, 0, 85], [95, 0, -125], [95, 0, -125])  # Hände hinter dem Kopf, Ellbogen seitlich
DOWN = arm(0, spread=-6)
CHAIR = {'t': 'box', 'loc': [-0.5, -0.05, 0.45], 'scale': [0.2, 0.2, 0.45], 'color': '#252B3A'}  # Stütze rechts
WALL_FRONT = {'t': 'box', 'loc': [0, -0.95, 1.2], 'scale': [0.9, 0.04, 1.2], 'color': '#1E2433'}
M = {}

# ---------- Stehend: Rumpf und Becken ----------
M['m-stand-vacuum'] = merge(FRONT, STAND, {'poses': {
    'A': merge(T(), HIPS), 'B': merge(T(-3, chest=-6), HIPS, side('clav', [0, -4]))},
    'seq': [['A', 'B', 24], ['B', 'B', 72], ['B', 'A', 24]]})
M['m-pelvic-tilt-stand'] = merge(SIDE, STAND, {'poses': {
    'A': merge(T(0, root=-12, spine=4), L('LR', 14, -8), HIPS), 'B': merge(T(0, root=12, spine=-6), L('LR', 14, -8), HIPS)},
    'seq': [['A', 'B', 18], ['B', 'A', 18], ['A', 'B', 18], ['B', 'B', 40]]})
M['m-twist-hips'] = merge(FACE, STAND, {'poses': {
    'A': merge(T(), HIPS, L('LR', [0, -6])), 'B': merge(T(0, twist=45, root=[0, 0, 6]), HIPS, L('LR', [0, -6])),
    'C': merge(T(0, twist=-45, root=[0, 0, -6]), HIPS, L('LR', [0, -6]))}, 'seq': HOLD2})
M['m-twist-ball'] = merge(FACE, STAND, {'hold': 'none', 'props': [{'t': 'ball', 'r': 0.24}], 'poses': {
    'A': merge(T(), arm(88, spread=12), L('LR', [0, -6])),
    'B': merge(T(0, twist=55, root=[0, 0, 8]), A('L', [88, 12, 55]), A('R', [88, 12, -55]), L('LR', [0, -6])),
    'C': merge(T(0, twist=-55, root=[0, 0, -8]), A('L', [88, 12, -55]), A('R', [88, 12, 55]), L('LR', [0, -6]))},
    'seq': [['A', 'B', 18], ['B', 'C', 30], ['C', 'B', 30], ['B', 'A', 18]]})
M['m-side-bend-head'] = merge(FACE, STAND, {'poses': {
    'A': merge(T(), L('LR', [6, -10], [-4, -10]), A('R', [-20, -40, 0], [-20, 75, 0]), A('L', [170, -20], [-20, 40], [-20, 40])),
    'B': merge(T(0, -35), L('LR', [6, -10], [-4, -10]), A('R', [-20, -40, 0], [-20, 75, 0]), A('L', [150, -50], [-40, 20], [-40, 20]))},
    'seq': HOLD})
M['m-side-bend-reach'] = merge(FACE, STAND, {'poses': {
    'A': merge(T(), L('LR', [0, -6]), A('R', [-20, -40, 0], [-20, 75, 0]), A('L', [175, -6])),
    'B': merge(T(0, -32), L('LR', [0, -6]), A('R', [-20, -40, 0], [-20, 75, 0]), A('L', [175, 30]))},
    'seq': HOLD})

# ---------- Stehend: Arme und Schultern ----------
M['m-biceps-behind'] = merge(SIDE, STAND, {'poses': {
    'A': merge(T(), A('LR', [-25, 10])), 'B': merge(T(8), A('LR', [-60, 10]))}, 'seq': HOLD})
M['m-upper-back-reach'] = merge(SIDE, STAND, {'poses': {
    'A': merge(T(), A('LR', [90, 14])), 'B': merge(T(8, chest=18, head=10), A('LR', [88, 14]), side('clav', [0, 0, -18]))}, 'seq': HOLD})
M['m-stick-over'] = merge(SIDE, STAND, {'hold': 'none', 'props': [{'t': 'pullbar', 'len': 1.2}], 'poses': {
    'A': merge(T(), A('LR', [20, -12])), 'B': merge(T(), A('LR', [100, -14])), 'C': merge(T(-4), A('LR', [200, -16]))},
    'seq': [['A', 'B', 16], ['B', 'C', 18], ['C', 'C', 40], ['C', 'B', 18], ['B', 'A', 16]]})
M['m-stick-behind'] = merge(SIDE, STAND, {'hold': 'none', 'props': [{'t': 'pullbar', 'len': 1.2}], 'poses': {
    'A': merge(T(), A('LR', [-20, -12])), 'B': merge(T(10), A('LR', [-60, -14]))}, 'seq': HOLD})
M['m-chest-swing'] = merge(FACE, STAND, {'poses': {
    'A': A('LR', [90, 8]), 'B': A('LR', [90, 0, 115])},
    'seq': [['A', 'B', 10], ['B', 'A', 10], ['A', 'B', 9], ['B', 'A', 9], ['A', 'B', 8], ['B', 'A', 8], ['A', 'A', 4]]})
M['m-arm-swing-up'] = merge(SIDE, STAND, {'poses': {
    'A': A('LR', [-10, -6]), 'B': A('LR', [100, -6]), 'C': A('LR', [175, -6])},
    'seq': [['A', 'B', 12], ['B', 'A', 12], ['A', 'C', 16], ['C', 'A', 16], ['A', 'C', 16], ['C', 'A', 16]]})
M['m-elbows-back'] = merge(BACK, STAND, {'poses': {
    'A': A('LR', [-25, -35], [-20, 70], [-40, 70]), 'B': A('LR', [-45, -20], [-20, 70], [-40, 70])}, 'seq': HOLD})
M['m-elbow-circles'] = merge(FACE, STAND, {'poses': {
    'A': A('LR', [90, 0, 80], [100, 0, -105]), 'B': A('LR', [110, 0, 60], [110, 0, -105]),
    'C': A('LR', [90, 0, 100], [100, 0, -105]), 'D': A('LR', [70, 0, 75], [90, 0, -105])},
    'seq': [['A', 'B', 8], ['B', 'C', 8], ['C', 'D', 8], ['D', 'A', 8]] * 2})
M['m-wrist-circles'] = merge(FACE, STAND, {'poses': {
    'A': A('LR', [90, 0, 88], [90, 0, 88], [70, 0, 88]), 'B': A('LR', [90, 0, 88], [90, 0, 88], [90, 0, 110]),
    'C': A('LR', [90, 0, 88], [90, 0, 88], [110, 0, 88]), 'D': A('LR', [90, 0, 88], [90, 0, 88], [90, 0, 66])},
    'seq': [['A', 'B', 7], ['B', 'C', 7], ['C', 'D', 7], ['D', 'A', 7]] * 3})
M['m-cross-body'] = merge(FACE, STAND, {'poses': {
    'A': DOWN, 'B': merge(A('L', [90, 0, -55]), A('R', [30, 0, 0], [90, 0, -75], [90, 0, -75]))}, 'seq': HOLD})
M['m-tri-cross'] = merge(FACE, STAND, {'poses': {
    'A': DOWN, 'B': merge(A('L', [95, 0, -60], [150, 0, -100]), A('R', [40, 0, 0], [95, 0, -70], [95, 0, -70]))}, 'seq': HOLD})
M['m-tri-overhead-pull'] = merge(BACK, STAND, {'poses': {
    'A': DOWN, 'B': merge(A('L', [170, 8], [-10, 25]), A('R', [160, -30], [190, -60]))}, 'seq': HOLD})
M['m-overhead-reach'] = merge(SIDE, STAND, {'poses': {'A': A('LR', [90, 12]), 'B': A('LR', [180, 6])}, 'seq': HOLD})
M['m-upward-back'] = merge(SIDE, STAND, {'poses': {'A': A('LR', [175, 8]), 'B': merge(T(-3), A('LR', [195, 8]))},
                                         'seq': HOLD})
M['m-side-wrist-pull'] = merge(FACE, STAND, {'poses': {
    'A': merge(A('L', [20, 0, -40], [60, 0, -80]), A('R', [10, 0, 0], [50, 0, -40])),
    'B': merge(A('L', [80, 0, -65]), A('R', [60, 0, -10], [80, 0, -50])), }, 'seq': HOLD})
M['m-shrug-mob'] = merge(FACE, STAND, {'poses': {'A': DOWN, 'B': merge(DOWN, side('clav', [0, -25]))},
                                       'seq': [['A', 'B', 14], ['B', 'B', 6], ['B', 'A', 14], ['A', 'A', 6]] * 2})
M['m-shoulder-roll'] = merge(SIDE, STAND, {'poses': {
    'A': DOWN, 'B': merge(DOWN, side('clav', [0, 0, -20])), 'C': merge(DOWN, side('clav', [0, -25])),
    'D': merge(DOWN, side('clav', [0, 0, 20]))}, 'seq': [['A', 'B', 8], ['B', 'C', 8], ['C', 'D', 8], ['D', 'A', 8]] * 2})

# ---------- Stehend: Beine ----------
ON_R = {'anchor': ['shinR', None]}  # Stand auf dem rechten Bein (linkes bewegt sich)
HOLD_CHAIR = merge(A('R', [12, -32], [12, -32]), A('L', [0, -6]))
M['m-leg-swing-front'] = merge(SIDE, ON_R, {'props': [CHAIR], 'poses': {
    'A': HOLD_CHAIR, 'B': merge(HOLD_CHAIR, L('L', 65, 65, 20)), 'C': merge(HOLD_CHAIR, T(6), L('L', -35, -35, -10))},
    'seq': SWING + SWING})
M['m-leg-swing-side'] = merge(FACE, ON_R, {'props': [CHAIR], 'poses': {
    'A': HOLD_CHAIR, 'B': merge(HOLD_CHAIR, T(0, -8), L('L', [0, -45], [0, -45])), 'C': merge(HOLD_CHAIR, L('L', [18, 22], [18, 22]))},
    'seq': SWING + SWING})
M['m-hip-circle-stand'] = merge(FRONT, ON_R, {'props': [CHAIR], 'poses': {
    'A': HOLD_CHAIR, 'B': merge(HOLD_CHAIR, L('L', 90, 0)), 'C': merge(HOLD_CHAIR, L('L', [88, 0, 70], [0, 0, 70])),
    'D': merge(HOLD_CHAIR, L('L', [35, -45], [0, -20]))},
    'seq': [['A', 'B', 14], ['B', 'C', 14], ['C', 'D', 14], ['D', 'B', 14], ['B', 'C', 14], ['C', 'D', 14], ['D', 'A', 14]]})
M['m-ankle-circles'] = merge(FRONT, ON_R, {'props': [CHAIR], 'target': [0, 0, 0.5], 'poses': {
    'A': merge(HOLD_CHAIR, L('L', 14, 4, 20)), 'B': merge(HOLD_CHAIR, L('L', 14, 4, [0, 0, 30])),
    'C': merge(HOLD_CHAIR, L('L', 14, 4, -30)), 'D': merge(HOLD_CHAIR, L('L', 14, 4, [0, 0, -25]))},
    'seq': [['A', 'B', 7], ['B', 'C', 7], ['C', 'D', 7], ['D', 'A', 7]] * 3})
KNEES = L('LR', 32, -14, 0)
M['m-knee-circles'] = merge(FRONT, STAND, {'poses': {
    'A': merge(T(12), KNEES, HIPS), 'B': merge(T(12), L('L', [32, 0, 16], [-14, 0, 10]), L('R', [32, 0, -16], [-14, 0, -10]), HIPS),
    'C': merge(T(16), L('LR', 42, -20, 0), HIPS), 'D': merge(T(12), L('L', [32, 0, -16], [-14, 0, -10]), L('R', [32, 0, 16], [-14, 0, 10]), HIPS)},
    'seq': [['A', 'B', 8], ['B', 'C', 8], ['C', 'D', 8], ['D', 'A', 8]] * 2})
SPLIT_UP = merge(L('L', 22, 0, 0), L('R', -18, -18, 0))
M['m-hip-flexor-stand'] = merge(SIDE, STAND, {'poses': {
    'A': merge(T(), SPLIT_UP, HIPS), 'B': merge(T(0, root=-10), L('L', 34, -12, 0), L('R', -28, -55, -30), HIPS)}, 'seq': HOLD})
M['m-hip-flexor-reach'] = merge(SIDE, STAND, {'poses': {
    'A': merge(T(), SPLIT_UP, DOWN), 'B': merge(T(-4, 12, root=-10), L('L', 34, -12, 0), L('R', -28, -55, -30),
                                               A('R', [175, 25]), A('L', [0, -6]))}, 'seq': HOLD})
M['m-it-band-stand'] = merge(FACE, STAND, {'props': [{**CHAIR, 'loc': [-0.62, -0.05, 0.45]}], 'poses': {
    'A': merge(A('R', [10, -40], [10, -40]), L('R', [-6, 12], [-6, 12]), L('L', [0, -4])),
    'B': merge(T(0, 14), A('R', [20, -32], [20, -32]), L('R', [-6, 6], [-6, 6]), L('L', [0, -14]), {'root': [0, -12, 0]})},
    'seq': HOLD})
# Wade an der Wand: Hände in Schulterhöhe an der Wand, hinteres Bein gestreckt (Gastrocnemius) oder gebeugt (Soleus)
WALL = {'t': 'box', 'loc': [0, -0.74, 1.2], 'scale': [0.9, 0.04, 1.2], 'color': '#1E2433'}
M['m-calf-wall-straight'] = merge(SIDE, STAND, {'props': [WALL], 'poses': {
    'A': merge(T(12), L('L', 30, 4, 0), L('R', -10, -10, 0), A('LR', [78, -4], [78, -4], [130, -4])),
    'B': merge(T(18), L('L', 42, -2, 0), L('R', -22, -22, 0), A('LR', [70, -4], [70, -4], [125, -4]))}, 'seq': HOLD})
M['m-calf-wall-bent'] = merge(SIDE, STAND, {'props': [WALL], 'poses': {
    'A': merge(T(12), L('L', 30, 4, 0), L('R', -10, -10, 0), A('LR', [78, -4], [78, -4], [130, -4])),
    'B': merge(T(10), L('L', 38, -8, 0), L('R', 12, -28, 0), A('LR', [74, -4], [74, -4], [128, -4]))}, 'seq': HOLD})
M['m-calf-wall-elbows'] = merge(SIDE, STAND, {'props': [{**WALL, 'loc': [0, -0.72, 1.2]}], 'poses': {
    'A': merge(T(10), L('LR', -6, -6, 0), A('LR', [120, -8], [175, -8])),
    'B': merge(T(18), L('LR', -18, -18, 0), A('LR', [112, -8], [178, -8]))}, 'seq': HOLD})
M['m-soleus-free'] = merge(SIDE, STAND, {'poses': {
    'A': merge(T(), L('L', 18, 0, 0), L('R', -12, -12, 0), HIPS),
    'B': merge(T(4), L('L', 34, -14, 0), L('R', 16, -26, 0), HIPS)}, 'seq': HOLD})
STEP = {'t': 'box', 'loc': [0, -0.62, 0.1], 'scale': [0.3, 0.16, 0.1], 'color': '#2A3142'}
M['m-gastro-step-toe'] = merge(SIDE, {'anchor': ['shinL', None], 'props': [STEP], 'poses': {
    'A': merge(T(), L('R', 32, 32, 40), L('L', 6, -6, 0), DOWN),
    'B': merge(T(72, head=55), L('R', 32, 32, 40), L('L', 28, -22, 0), A('R', [40, -6], [30, -6]), A('L', [20, 10], [40, 20]))},
    'seq': HOLD})
M['m-ham-calf-belt-stand'] = merge(SIDE, STAND, {'poses': {
    'A': merge(T(), L('L', 28, 28, 30), L('R', -6, -18, 0), A('LR', [20, 6], [40, 6])),
    'B': merge(T(45, head=35), L('L', 28, 28, 45), L('R', 8, -30, 0), A('LR', [60, 6], [60, 6]))},
    'equip': {'band': [{'t': 'line', 'from': [0.07, -0.62, 0.09], 'to': 'hands', 'band': True, 'r': 0.009}],
              'other': [{'t': 'line', 'from': [0.07, -0.62, 0.09], 'to': 'hands', 'band': True, 'r': 0.009}]},
    'seq': HOLD})
BENCH_BACK = {'t': 'box', 'loc': [0, 0.85, 0.22], 'scale': [0.2, 0.3, 0.22], 'color': '#2A3142'}
M['m-quad-elevated'] = merge(SIDE, {'anchor': ['shinL', None], 'props': [BENCH_BACK], 'poses': {
    'A': merge(T(), L('L', 0, 0, 0), L('R', -8, -100, -150), HIPS),
    'B': merge(T(4, root=-6), L('L', 14, -10, 0), L('R', -22, -115, -160), HIPS)}, 'seq': HOLD})
M['m-toe-touch-hang'] = merge(SIDE, STAND, {'poses': {
    'A': merge(T(), DOWN), 'B': merge(T(100, chest=115, head=140, root=95), L('LR', -10, -10, 0), A('LR', [0, 4]))}, 'seq': HOLD})
M['m-ham-cross-reach'] = merge(SIDE, STAND, {'poses': {
    'A': merge(T(), L('L', [-6, 14], [-6, 14]), L('R', [6, -6], [-4, -6]), DOWN),
    'B': merge(T(85, chest=95, head=110, root=80, twist=-10), L('L', [-12, 14], [-12, 14]), L('R', [8, -6], [-14, -6]), A('LR', [10, 10]))},
    'seq': HOLD})

# ---------- Nacken ----------
def seated_chair(**kw):
    """Aufrecht auf Stuhl oder Bank, Füße am Boden."""
    return merge(FRONT, {'anchor': ['root', [0, 0.05, 0.49]], 'ground': 'none', 'props': [seat(y=0.08, top=0.45)]}, kw)


SEAT_LEGS = L('LR', [88, -8], [0, -8], 0)
HAND_SEAT = A('LR', [5, -22], [5, -22])  # Hände am Sitz neben den Oberschenkeln
M['m-neck-side-tilt'] = merge(FACE, STAND, {'poses': {
    'A': DOWN, 'B': merge(T(0, neck=[0, 15, 0], head=[0, 38, 0]), A('L', [135, 0, -30], [150, 0, -125]), A('R', [-6, -8]))},
    'seq': HOLD})
M['m-neck-iso-side'] = merge(FACE, STAND, {'poses': {
    'A': DOWN, 'L': merge(A('L', [45, -55], [165, -50]), A('R', [0, -6])),
    'R': merge(A('R', [45, -55], [165, -50]), A('L', [0, -6]))},
    'seq': [['A', 'L', 16], ['L', 'L', 44], ['L', 'A', 14], ['A', 'R', 16], ['R', 'R', 44], ['R', 'A', 14]]})
M['m-neck-iso-front'] = merge(FRONT, STAND, {'poses': {
    'A': DOWN, 'F': A('LR', [75, 0, 30], [150, 0, -40]), 'K': NECK_HANDS},
    'seq': [['A', 'F', 16], ['F', 'F', 44], ['F', 'A', 14], ['A', 'K', 16], ['K', 'K', 44], ['K', 'A', 14]]})
M['m-neck-extend'] = merge(SIDE, STAND, {'poses': {'A': DOWN, 'B': merge(T(0, neck=-22, head=-48), DOWN)}, 'seq': HOLD})
M['m-neck-flex-chair'] = seated_chair(poses={
    'A': merge(T(), SEAT_LEGS, NECK_HANDS), 'B': merge(T(4, neck=28, head=50), SEAT_LEGS, A('LR', [108, 0, 80], [112, 0, -125]))},
    seq=HOLD, cam=[-3.0, -1.8, 1.3], target=[0, 0, 0.85])
M['m-neck-flex-floor'] = merge(FLOOR_CAM, {'anchor': ['root', [0, 0.1, 0.2]], 'ground': 'floor', 'poses': {
    'A': merge(T(), L('L', [60, -25], [-60, -10], 0), L('R', [60, -25], [-60, -10], 0), NECK_HANDS),
    'B': merge(T(6, neck=28, head=50), L('L', [60, -25], [-60, -10], 0), L('R', [60, -25], [-60, -10], 0), A('LR', [108, 0, 80], [112, 0, -125]))},
    'seq': HOLD, 'target': [0, 0, 0.6]})
M['m-levator'] = seated_chair(poses={
    'A': merge(T(), SEAT_LEGS, HAND_SEAT),
    'B': merge(T(0, neck=[20, 0, 20], head=[38, 0, 45]), SEAT_LEGS, A('R', [5, -22], [5, -22]), A('L', [150, 0, -20], [150, 0, -125]))},
    seq=HOLD)
M['m-neck-harness'] = seated_chair(poses={
    'A': merge(T(20, neck=10, head=-10), L('LR', [80, -30], [0, -20], 0), A('LR', [60, -10], [60, -10])),
    'B': merge(T(20, neck=40, head=60), L('LR', [80, -30], [0, -20], 0), A('LR', [60, -10], [60, -10]))},
    props=[seat(y=0.08, top=0.45), {'t': 'plate', 'r': 0.12, 'flat': True, 'at': 'head', 'off': [0, -0.3, -0.8]}],
    seq=REPS, cam=[-3.0, -1.8, 1.2], target=[0, 0, 0.8])

# ---------- Wand, Türrahmen, Stange ----------
FRAME_L = {'t': 'box', 'loc': [0.5, -0.1, 1.1], 'scale': [0.05, 0.08, 1.1], 'color': '#1E2433'}
M['m-doorway-pec'] = merge(FRONT, {'anchor': ['shinR', None], 'props': [FRAME_L], 'poses': {
    'A': merge(A('L', [105, 0, 90], [180, 0, 90]), A('R', [0, -6])),
    'B': merge(T(4), A('L', [105, 0, 118], [180, 0, 118]), A('R', [0, -6]), L('L', 26, 0, 0), L('R', -10, -10, 0))}, 'seq': HOLD})
WALL_L = {'t': 'box', 'loc': [0.86, -0.1, 1.2], 'scale': [0.04, 0.9, 1.2], 'color': '#1E2433'}
M['m-wall-chest-turn'] = merge(FACE, STAND, {'props': [WALL_L], 'poses': {
    'A': merge(A('L', [90, 0, 90]), A('R', [0, -6])),
    'B': merge(T(0, twist=-40, root=[0, 0, -12]), A('L', [90, 0, 90]), A('R', [0, -6]))}, 'seq': HOLD})
WALL_NEAR = {'t': 'box', 'loc': [0, -0.62, 1.2], 'scale': [0.9, 0.04, 1.2], 'color': '#1E2433'}
M['m-lat-wall-arm'] = merge(SIDE, STAND, {'props': [WALL_NEAR], 'poses': {
    'A': merge(T(6), A('L', [150, -4], [178, -4]), A('R', [0, -6])),
    'B': merge(T(22, root=18), L('LR', -6, -6, 0), A('L', [158, -4], [182, -4]), A('R', [0, -6]))}, 'seq': HOLD})
BAR_HIGH = {'t': 'box', 'loc': [0, 0.02, 2.06], 'scale': [0.7, 0.016, 0.016], 'color': '#B8BEC9'}
M['m-hang-one-feet'] = merge(FRONT, {'anchor': ['handR', [-0.19, 0.02, 2.06]], 'ground': 'clamp', 'props': [BAR_HIGH], 'poses': {
    'A': merge(A('R', [180, 6]), A('L', [0, -6]), L('LR', 8, -8, 0)),
    'B': merge(A('R', [180, 2]), A('L', [10, -6]), T(-4), L('LR', 20, -2, 10))}, 'seq': HOLD})

# ---------- Ausfallschritte, Kniebeugen, Sprünge ----------
LUNGE_L = merge(L('L', 86, 0, 0), L('R', -8, -92, -50))  # links vorn, rechtes Knie knapp über dem Boden
CLASP = A('LR', [88, 12])
M['m-lunge-twist'] = merge(FRONT, {'anchor': ['footR', None], 'poses': {
    'A': merge(CLASP, L('R', 0, 0, 0)), 'B': merge(CLASP, LUNGE_L),
    'C': merge(T(0, twist=50, root=[0, 0, 8]), A('L', [88, 12, 50]), A('R', [88, 12, -50]), LUNGE_L)},
    'seq': [['A', 'B', 18], ['B', 'C', 18], ['C', 'C', 40], ['C', 'B', 16], ['B', 'A', 18], ['A', 'A', 6]]})
M['m-reverse-lunge-twist'] = merge(M['m-lunge-twist'], {'anchor': ['shinL', None], 'poses': {
    'A': CLASP, 'B': merge(CLASP, LUNGE_L),
    'C': merge(T(0, twist=50, root=[0, 0, 8]), A('L', [88, 12, 50]), A('R', [88, 12, -50]), LUNGE_L)},
    'seq': [['A', 'B', 16], ['B', 'C', 14], ['C', 'C', 10], ['C', 'B', 14], ['B', 'A', 16], ['A', 'A', 6]]})
M['m-sit-squat'] = merge(SIDE, STAND, {'poses': {
    'A': merge(A('LR', [10, -6])), 'B': merge(T(32), L('LR', 58, -28, 0), A('LR', [80, -4]))},
    'seq': [['A', 'B', 12], ['B', 'A', 10], ['A', 'A', 4]] * 3})
FROG = merge(T(28, head=10), L('LR', [100, -22], [-42, -12], 0), NECK_HANDS)
AIR = merge(T(10), L('LR', [-8, -10], [-12, -10], -50), NECK_HANDS)
M['m-frog-hop'] = merge(SIDE, STAND, {'cam': [-3.6, -2.4, 1.3], 'target': [0, -0.4, 0.7], 'poses': {
    'A': FROG, 'B': merge(AIR, {'dy': -0.35, 'dz': 0.28}), 'C': merge(FROG, {'dy': -0.7})},
    'seq': [['A', 'A', 10], ['A', 'B', 12], ['B', 'C', 12], ['C', 'C', 14]]})
LUNGE_R = merge(L('R', 70, -6, 0), L('L', -18, -80, -50))
LUNGE_L2 = merge(L('L', 70, -6, 0), L('R', -18, -80, -50))
M['m-split-jump'] = merge(SIDE, STAND, {'poses': {
    'L': merge(LUNGE_L2, A('L', [-25, -6]), A('R', [30, -6])), 'U': merge(L('LR', 6, -10, -40), DOWN, {'dz': 0.25}),
    'R': merge(LUNGE_R, A('R', [-25, -6]), A('L', [30, -6]))},
    'seq': [['L', 'U', 12], ['U', 'R', 12], ['R', 'R', 4], ['R', 'U', 12], ['U', 'L', 12], ['L', 'L', 4]] * 2})
