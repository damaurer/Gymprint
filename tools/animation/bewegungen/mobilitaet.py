"""Bewegungen für Dehnen und Mobilität (Charge 2). Dehnungen zeigen das Einnehmen der Dehnstellung, das Halten und das
Lösen; Partnerdehnungen (anspannen, dann vom Partner weiter gedehnt) zeigen nur die übende Person: erst die
Ausgangsstellung (Anspannen ohne Bewegung), danach die tiefere Dehnstellung."""
from lib import aim, arm, bench, leg, merge, pad, seat, side, tilt

FRONT = {'cam': [2.7, -2.6, 1.15], 'target': [0, 0, 0.9], 'lens': 52}
FACE = {'cam': [0.6, -3.8, 1.2], 'target': [0, 0, 0.95], 'lens': 50}  # von vorn (Seitneigung, Arme seitlich)
SIDE = {'cam': [-3.4, -1.3, 1.2], 'target': [0, 0, 0.85], 'lens': 48}  # von der rechten Seite, leicht von vorn
BACK = {'cam': [1.6, 3.4, 1.3], 'target': [0, 0, 1.0], 'lens': 50}  # von hinten
FLOOR_CAM = {'cam': [-3.0, -1.7, 1.5], 'target': [0, -0.1, 0.4], 'lens': 40}
FLOOR_LONG = {'cam': [-2.5, -1.9, 1.4], 'target': [0, -0.05, 0.3], 'lens': 40}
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
    'seq': [['A', 'L', 16], ['L', 'L', 42], ['L', 'A', 14], ['A', 'R', 16], ['R', 'R', 42], ['R', 'A', 14]]})
M['m-neck-iso-front'] = merge(FRONT, STAND, {'poses': {
    'A': DOWN, 'F': A('LR', [75, 0, 30], [150, 0, -40]), 'K': NECK_HANDS},
    'seq': [['A', 'F', 16], ['F', 'F', 42], ['F', 'A', 14], ['A', 'K', 16], ['K', 'K', 42], ['K', 'A', 14]]})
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

# ---------- Rückenlage ----------
def supine(**kw):
    """Rückenlage am Boden (Kopf hinten, Füße vorn)."""
    return merge(FLOOR_LONG, {'anchor': ['root', [0, 0.15, 0.12]], 'ground': 'floor'}, kw)


SUP = T(-90)
LEGS_FLAT = L('LR', 90, 90, 160)
ARMS_SIDE = A('LR', [90, -8])
ARMS_T = A('LR', [90, 0, 88])
KNEES_UP = L('LR', 135, 0, 0)  # Knie gebeugt, Füße flach
M['m-ham-90-90'] = supine(poses={
    'A': merge(SUP, L('L', 90, 90, 160), L('R', 180, 90, 160), A('LR', [140, -8], [140, -8])),
    'B': merge(SUP, L('L', 90, 90, 160), L('R', 180, 180, 250), A('LR', [140, -8], [140, -8]))}, seq=REPS)
M['m-adductor-legs-up'] = supine(poses={
    'A': merge(SUP, L('LR', [180, 32], [180, 32], [250, 32]), ARMS_SIDE),
    'B': merge(SUP, L('LR', [180, 44], [180, 44], [250, 44]), ARMS_SIDE)}, seq=PNF)
LEG_UP_A = merge(SUP, L('L', 90, 90, 160), L('R', 170, 170, 230))
LEG_UP_B = merge(SUP, L('L', 90, 90, 160), L('R', 192, 192, 270))
M['m-leg-up-belt'] = supine(props=[{'t': 'line', 'from': 'footR', 'to': 'hands', 'band': True, 'r': 0.009}], poses={
    'A': merge(LEG_UP_A, A('LR', [150, -4], [175, -4])), 'B': merge(LEG_UP_B, A('LR', [150, -4], [200, -4]))}, seq=HOLD)
M['m-leg-up-partner'] = supine(poses={'A': merge(LEG_UP_A, ARMS_SIDE), 'B': merge(LEG_UP_B, ARMS_SIDE)}, seq=PNF)
M['m-leg-up-hands'] = supine(poses={
    'A': merge(SUP, L('L', 135, 0, 0), L('R', 170, 110, 180), A('LR', [150, -6], [170, -6])),
    'B': merge(SUP, L('L', 135, 0, 0), L('R', 192, 192, 270), A('LR', [158, -6], [190, -6]))}, seq=HOLD)
M['m-knee-to-chest-one'] = supine(poses={
    'A': merge(SUP, LEGS_FLAT, ARMS_SIDE),
    'B': merge(SUP, L('L', 90, 90, 160), L('R', 222, 100, 150), A('LR', [168, -6], [130, -6]))}, seq=HOLD)
M['m-knees-to-chest'] = supine(poses={
    'A': merge(SUP, KNEES_UP, ARMS_SIDE), 'B': merge(SUP, L('LR', 222, 100, 150), A('LR', [168, -8], [130, -8]))}, seq=HOLD)
FIG4_B = merge(SUP, L('L', 200, 110, 160), L('R', [165, 0, 55], [115, 0, -80], [120, 0, -80]), A('LR', [150, -6], [175, -6]))
M['m-figure-four'] = supine(poses={
    'A': merge(SUP, KNEES_UP, L('R', [150, 0, 55], [100, 0, -80], [100, 0, -80]), ARMS_SIDE), 'B': FIG4_B}, seq=HOLD)
M['m-knee-across'] = supine(poses={
    'A': merge(SUP, LEGS_FLAT, ARMS_T),
    'B': merge(SUP, {'root': [-90, -25, 0]}, L('R', 90, 90, 160), L('L', [150, 0, -70], [60, 0, -80], [60, 0, -80]),
               A('L', [90, 0, 88]), A('R', [90, 0, -10], [90, 0, -40]), {'neck': [-90, 0, 0], 'head': [-90, 0, 40]})}, seq=HOLD)
M['m-windmills'] = supine(poses={
    'A': merge(SUP, LEGS_FLAT, ARMS_T),
    'L': merge(SUP, {'root': [-90, -30, 0]}, L('R', 90, 90, 160), L('L', [95, 0, -82], [95, 0, -82], [160, 0, -82]), ARMS_T),
    'R': merge(SUP, {'root': [-90, 30, 0]}, L('L', 90, 90, 160), L('R', [95, 0, -82], [95, 0, -82], [160, 0, -82]), ARMS_T)},
    seq=[['A', 'L', 12], ['L', 'L', 4], ['L', 'A', 12], ['A', 'R', 12], ['R', 'R', 4], ['R', 'A', 12]] * 2)
M['m-scissor-kick'] = supine(poses={
    'A': merge(SUP, L('L', 138, 132, 190), L('R', 100, 96, 160), ARMS_T),
    'B': merge(SUP, L('R', 138, 132, 190), L('L', 100, 96, 160), ARMS_T)},
    seq=[['A', 'B', 12], ['B', 'A', 12]] * 3)
M['m-toe-touchers'] = supine(poses={
    'A': merge(SUP, L('LR', 172, 168, 250), A('LR', [135, 6])),
    'B': merge(T(-52, head=-35), L('LR', 172, 168, 250), A('LR', [168, 6]))}, seq=REPS)
M['m-groin-bent-supine'] = supine(poses={
    'A': merge(SUP, L('L', [135, 0, 40], [20, 0, -40], [20, 0, -60]), L('R', [135, 0, 40], [20, 0, -40], [20, 0, -60]), ARMS_SIDE),
    'B': merge(SUP, L('L', [118, 0, 72], [20, 0, -75], [20, 0, -90]), L('R', [118, 0, 72], [20, 0, -75], [20, 0, -90]), ARMS_SIDE)},
    seq=PNF)
M['m-pelvic-bridge'] = supine(anchor=['ankles', [0, -0.3, 0.07]], poses={
    'A': merge(SUP, L('LR', 128, 8, 0), ARMS_SIDE),
    'B': merge(T(-90, root=-72, spine=-84), L('LR', 120, 8, 0), ARMS_SIDE),
    'C': merge(T(-90, root=-55, spine=-60, chest=-78, neck=-100, head=-100), L('LR', 104, 8, 0), ARMS_SIDE)}, seq=HOLD2)

# ---------- Bauchlage (Haltung stehend beschrieben, dann auf den Bauch gedreht; vorn = zum Boden) ----------
def prone(**kw):
    return merge(FLOOR_LONG, {'anchor': ['root', [0, 0.1, 0.15]], 'ground': 'floor'}, kw)


def P(*parts):
    return tilt(merge(*parts), gx=90)


ARMS_T_UP = A('LR', [0, -88])  # stehend seitlich waagrecht = liegend seitlich am Boden
M['m-cobra'] = prone(poses={
    'A': P(T(-4, head=-15), L('LR', 0, 0, -80), A('LR', [-50, -25], [80, -10])),
    'B': P(T(-34, root=-6, chest=-46, head=-58), L('LR', 0, 0, -80), A('LR', [55, -16], [105, -12]))}, seq=HOLD)
M['m-lower-back-curl'] = prone(poses={
    'A': P(T(-4, head=-15), L('LR', 0, 0, -80), ARMS_T_UP), 'B': P(T(-30, root=-6, chest=-38, head=-48), L('LR', 0, 0, -80), ARMS_T_UP)},
    seq=REPS)
M['m-half-locust'] = prone(poses={
    'A': P(T(-4, head=-15), L('L', 0, 0, -80), L('R', -10, -120, -150), A('R', [-40, -12], [-50, -12]), A('L', [0, 6])),
    'B': P(T(-22, root=-6, chest=-28, head=-38), L('L', 0, 0, -80), L('R', -32, -128, -160), A('R', [-62, -12], [-66, -12]), A('L', [0, 6]))},
    seq=HOLD)
M['m-quad-prone-belt'] = prone(props=[{'t': 'line', 'from': 'footR', 'to': 'hands', 'band': True, 'r': 0.009}], poses={
    'A': P(T(-8, head=-20), L('L', 0, 0, -80), L('R', 0, -110, -150), A('LR', [-10, -30], [-150, -20])),
    'B': P(T(-12, head=-24), L('L', 0, 0, -80), L('R', -22, -145, -170), A('LR', [-20, -30], [-160, -20]))}, seq=HOLD)
M['m-quad-prone-partner'] = prone(poses={
    'A': P(T(-6, head=-25), L('L', 0, 0, -80), L('R', -4, -125, -160), A('LR', [175, -20], [200, -30])),
    'B': P(T(-6, head=-25), L('L', 0, 0, -80), L('R', -14, -160, -180), A('LR', [175, -20], [200, -30]))}, seq=PNF)
M['m-iron-cross'] = prone(poses={
    'A': P(T(-4, head=-15), L('LR', 0, 0, -80), ARMS_T_UP),
    'L': merge(P(T(-4, head=-15), {'root': [0, 0, -25]}, L('R', 0, 0, -80), ARMS_T_UP),
               {'thighL': aim('thighL', -0.5, 0.35, 0.8), 'shinL': aim('shinL', -0.8, -0.2, -0.55), 'footL': aim('footL', -0.9, -0.1, -0.4)}),
    'R': merge(P(T(-4, head=-15), {'root': [0, 0, 25]}, L('L', 0, 0, -80), ARMS_T_UP),
               {'thighR': aim('thighR', 0.5, 0.35, 0.8), 'shinR': aim('shinR', 0.8, -0.2, -0.55), 'footR': aim('footR', 0.9, -0.1, -0.4)})},
    seq=[['A', 'L', 12], ['L', 'L', 4], ['L', 'A', 12], ['A', 'R', 12], ['R', 'R', 4], ['R', 'A', 12]] * 2)

# ---------- Seitlage (auf der linken Seite: stehend beschrieben, dann gedreht; oben liegt die rechte Seite) ----------
def side_lying(**kw):
    return merge({'cam': [2.4, -2.0, 2.2], 'target': [0, 0.05, 0.25], 'lens': 40}, {'anchor': ['root', [0, 0.1, 0.2]], 'ground': 'floor'}, kw)


def S(*parts):
    return tilt(merge(*parts), gx=-90, gy=90)


def S_R(*parts):  # auf der rechten Seite (oben liegt die linke)
    return tilt(merge(*parts), gx=-90, gy=-90)


M['m-side-lying-reach'] = side_lying(poses={
    'A': S(L('L', 85, -5, 0), L('R', -12, -12, 0), A('R', [175, -10]), A('L', [170, 10], [175, 15])),
    'B': S(T(0, -14), L('L', 85, -5, 0), L('R', -20, -20, 0), A('R', [182, -24]), A('L', [175, 0], [182, -10]))}, seq=HOLD)
M['m-side-lying-groin'] = side_lying(poses={
    'A': S_R(L('R', 85, -5, 0), L('L', 0, 0, 0), A('R', [170, -10], [-10, 60]), A('L', [10, -6])),
    'B': S_R(L('R', 85, -5, 0), L('L', [120, 0, 55], [20, 0, 55], [20, 0, 55]), A('R', [170, -10], [-10, 60]), A('L', [95, 0, 40], [120, 0, 20]))},
    seq=HOLD)
M['m-quad-side-belt'] = side_lying(props=[{'t': 'line', 'from': 'footR', 'to': 'handR', 'band': True, 'r': 0.009}], poses={
    'A': S(L('L', 20, 0, 0), L('R', -5, -110, -150), A('R', [150, -10], [190, -10]), A('L', [90, 0], [130, 0])),
    'B': S(L('L', 20, 0, 0), L('R', -25, -150, -170), A('R', [160, -10], [200, -10]), A('L', [90, 0], [130, 0]))}, seq=HOLD)
M['m-quad-side'] = side_lying(poses={
    'A': S_R(L('R', 88, 0, 0), L('L', -5, -100, -140), A('L', [-30, -10], [-40, -10]), A('R', [170, -10], [-10, 60])),
    'B': S_R({'root': [-14, 0, 0]}, L('R', 88, 0, 0), L('L', -24, -140, -170), A('L', [-50, -10], [-60, -10]), A('R', [170, -10], [-10, 60]))},
    seq=HOLD)
M['m-sleeper'] = side_lying(poses={
    'A': S(L('LR', 45, -20, 0), A('L', [90, 0], [90, 0, -90]), A('R', [10, -6], [10, -6])),
    'B': S(L('LR', 45, -20, 0), A('L', [90, 0], [25, 0, -10]), A('R', [10, -6], [60, -6]))}, seq=HOLD)

# Brezel: rechte Seitlage, oberes Knie vorn am Boden (rechte Hand hält es), linke Hand fasst hinten den rechten Fuß,
# Oberkörper nach hinten aufgedreht
M['m-pretzel'] = side_lying(poses={
    'A': S_R(L('LR', 8, 8, 0), A('R', [60, 15], [60, 15]), A('L', [10, -6])),
    'B': S_R(T(0, twist=30, head=[0, 0, 45]), L('L', [88, 40, 0], [0, 40, 0], [0, 40, 0]), L('R', -20, -130, -160),
             A('R', [45, 25], [40, 25]), A('L', [-50, 28], [-60, 28]))}, seq=HOLD)

# ---------- Vierfüßlerstand und Knien ----------
def quad(**kw):
    return merge(FLOOR_CAM, {'anchor': ['knees', [0, 0.2, 0.06]], 'ground': 'floor', 'target': [0, -0.1, 0.4]}, kw)


Q_LEGS = L('LR', 0, -90, -95)
Q_ARMS = A('LR', [0, -6], [0, -6], [70, -6])
QUAD = merge(T(84, head=70), Q_LEGS, Q_ARMS)
M['m-cat-cow'] = quad(poses={
    'A': QUAD, 'B': merge(T(84, spine=104, chest=96, neck=60, head=45), Q_LEGS, Q_ARMS),
    'C': merge(T(84, spine=62, chest=88, neck=118, head=140), Q_LEGS, Q_ARMS)},
    seq=[['A', 'B', 20], ['B', 'B', 10], ['B', 'C', 28], ['C', 'C', 10], ['C', 'A', 20]])
M['m-cat'] = quad(poses={'A': QUAD, 'B': merge(T(84, spine=62, chest=88, neck=118, head=140), Q_LEGS, Q_ARMS)}, seq=HOLD)
THOR_UP = {'chest': [90, -45, 0], 'upperchest': [90, -55, 0], 'neck': [80, -55, 0], 'head': [70, -60, 0]}
M['m-thoracic-rot'] = quad(poses={
    'A': merge(QUAD, A('L', [100, 0, 80], [100, 0, -130]), {'chest': [90, 20, 0], 'upperchest': [92, 25, 0], 'head': [100, 25, 0]}),
    'B': merge(QUAD, THOR_UP, A('L', [160, 0, 85], [110, 0, -120]))}, seq=REPS)
M['m-rear-leg-raise'] = quad(poses={
    'A': QUAD, 'B': merge(QUAD, L('L', -100, -100, -150), {'head': 55})}, seq=REPS)
M['m-hip-circle-quad'] = quad(poses={
    'A': merge(QUAD, L('L', 20, -80, -95)),
    'B': merge(QUAD, {'thighL': aim('thighL', 0.15, -0.8, -0.3), 'shinL': aim('shinL', 0.1, 0.4, -0.9)}),
    'C': merge(QUAD, {'thighL': aim('thighL', 0.95, 0.0, 0.05), 'shinL': aim('shinL', 0.2, 1, 0.0)}),
    'D': merge(QUAD, {'thighL': aim('thighL', 0.4, 0.6, 0.2), 'shinL': aim('shinL', 0.2, 0.3, 0.9)})},
    seq=[['A', 'B', 12], ['B', 'C', 12], ['C', 'D', 12], ['D', 'A', 12]] * 2)
M['m-quad-all-fours'] = quad(poses={
    'A': QUAD, 'B': merge(QUAD, A('R', [0, 0], [0, 0], [70, 0]), {'thighL': aim('thighL', 0.05, 0.95, 0.3), 'shinL': aim('shinL', 0, -0.45, 0.9),
                                                                  'footL': aim('footL', 0, -0.8, 0.4)},
                          A('L', [-80, -10], [-80, -10])), 'C': None}, seq=HOLD)
del M['m-quad-all-fours']['poses']['C']
CHILD_ARMS = {**{f'upperarm{s}': aim('upperarm' + s, 0, -1, -0.15) for s in 'LR'}, **{f'forearm{s}': aim('forearm' + s, 0, -1, -0.2) for s in 'LR'},
              **{f'hand{s}': aim('hand' + s, 0, -1, -0.3) for s in 'LR'}}
CHILD = merge(T(115, root=120, spine=118, chest=110, head=150), L('LR', 50, -90, -95))
M['m-childs-pose'] = quad(poses={
    'A': QUAD, 'B': merge(CHILD, CHILD_ARMS),
    'C': merge(CHILD, {f'upperarm{s}': aim('upperarm' + s, 0, 1, -0.5) for s in 'LR'}, {f'forearm{s}': aim('forearm' + s, 0, 1, -0.2) for s in 'LR'})},
    seq=[['A', 'B', 22], ['B', 'B', 30], ['B', 'C', 22], ['C', 'C', 40], ['C', 'A', 22]])
FROG_LEGS = merge({'thighL': aim('thighL', 0.9, 0.1, -0.45), 'shinL': aim('shinL', 0, 1, -0.05), 'footL': aim('footL', 0, 1, -0.3),
                   'thighR': aim('thighR', -0.9, 0.1, -0.45), 'shinR': aim('shinR', 0, 1, -0.05), 'footR': aim('footR', 0, 1, -0.3)})
ELBOWS = A('LR', [0, -6], [90, -6], [95, -6])
M['m-frog-rock'] = quad(anchor=['knees', [0, 0.1, 0.06]], poses={
    'A': merge(T(88, head=75), FROG_LEGS, ELBOWS), 'B': merge(T(96, head=80), FROG_LEGS, ELBOWS, {'dy': 0.18})},
    seq=[['A', 'B', 22], ['B', 'A', 22], ['A', 'B', 22], ['B', 'B', 20]])
M['m-chest-ball'] = quad(props=[{'t': 'ball', 'r': 0.3, 'loc': [0.75, -0.25, 0.3]}], poses={
    'A': merge(QUAD, A('L', [90, 0, 90], [90, 0, 90])), 'B': merge(T(84, chest=100, head=95), Q_LEGS, A('R', [0, -6], [0, -6], [70, -6]),
                                                                  A('L', [100, 0, 90], [100, 0, 90]))}, seq=HOLD)
BACK_HANDS = {f'hand{s}': aim('hand' + s, 0, 1, -0.05) for s in 'LR'}
M['m-kneel-forearm'] = quad(poses={
    'A': merge(T(80, head=65), Q_LEGS, A('LR', [0, -6]), BACK_HANDS),
    'B': merge(T(45, head=35), L('LR', 30, -90, -95), {f'upperarm{s}': aim('upperarm' + s, 0, -0.5, -1) for s in 'LR'},
               {f'forearm{s}': aim('forearm' + s, 0, -0.5, -1) for s in 'LR'}, BACK_HANDS)}, seq=HOLD)


def dirs(**kw):
    """Knochen über Richtungen: dirs(thighL=(x, y, z), ...)."""
    return {k: aim(k, *v) for k, v in kw.items()}


def both(bone, x, y, z):
    """Gleiche Richtung für links und rechts, x für links angegeben (rechts gespiegelt)."""
    return {bone + 'L': aim(bone + 'L', x, y, z), bone + 'R': aim(bone + 'R', -x, y, z)}


# Hände am Boden vor dem Körper (Stütz), Beine nach hinten
PLANK = merge(T(76, head=62), L('LR', -76, -76, -110), A('LR', [0, -6], [0, -6], [70, -6]))
DOG = merge(T(140, root=135, head=150), both('thigh', 0.05, 0.45, -0.9), both('shin', 0.05, 0.45, -0.9), both('foot', 0.05, -0.6, -0.3),
            both('upperarm', 0.1, -0.6, -0.8), both('forearm', 0.1, -0.6, -0.8), both('hand', 0.1, -1, -0.15))
M['m-downward-dog'] = quad(anchor=['hands', [0, -0.55, 0.03]], poses={'A': QUAD, 'B': DOG}, seq=HOLD)
M['m-pyramid'] = merge(FLOOR_CAM, {'anchor': ['root', [0, 0.0, 0.7]], 'ground': 'none', 'props': [{'t': 'ball', 'r': 0.32, 'loc': [0, 0.08, 0.32]}],
                                   'target': [0, 0, 0.4], 'poses': {
    'A': merge(T(120, root=110, head=135), both('thigh', 0.05, 0.6, -0.8), both('shin', 0.05, 0.4, -0.9), both('foot', 0.05, -0.8, -0.3),
               both('upperarm', 0.05, -0.3, -1), both('forearm', 0.05, -0.3, -1), both('hand', 0.05, -1, -0.2)),
    'B': merge(T(130, root=120, head=140), both('thigh', 0.08, 0.5, -0.85), both('shin', 0.08, 0.35, -0.9), both('foot', 0.05, -0.8, -0.3),
               both('upperarm', 0.05, -0.2, -1), both('forearm', 0.05, -0.25, -1), both('hand', 0.05, -1, -0.2))}, 'seq': HOLD})
FOLD = merge(T(120, root=105, chest=125, head=150), L('LR', -12, -12, 0), both('upperarm', 0.05, -0.15, -1), both('forearm', 0.05, -0.15, -1),
             both('hand', 0.05, -1, -0.15))
M['m-inchworm'] = merge(SIDE, STAND, {'target': [0, -0.6, 0.5], 'cam': [-3.6, -2.0, 1.4], 'poses': {
    'S': DOWN, 'F': FOLD, 'P': PLANK, 'G': merge(FOLD, {'dy': -1.05}), 'H': merge(DOWN, {'dy': -1.05})},
    'seq': [['S', 'F', 16], ['F', 'P', 40, ['F']], ['P', 'P', 6], ['P', 'G', 40], ['G', 'H', 16], ['H', 'H', 6]]})
SQUAT_HANDS = merge(T(70, head=50), both('thigh', 0.25, -0.85, 0.35), both('shin', 0.05, 0.6, -0.8), both('foot', 0.05, -1, 0),
                    A('LR', [0, -6], [0, -6], [70, -6]))
RUN_LUNGE = merge(T(55, head=40), L('L', 95, 0, 0), L('R', -66, -66, -110),
                  both('upperarm', 0.2, 0, -1), both('forearm', 0.2, 0, -1), both('hand', 0.1, -1, -0.15))
M['m-runners-lunge'] = merge(SIDE, {'anchor': ['footR', [0, 0.6, 0.02]], 'ground': 'clamp', 'target': [0, -0.1, 0.4], 'poses': {
    'A': PLANK, 'B': RUN_LUNGE}, 'seq': [['A', 'B', 20], ['B', 'B', 76], ['B', 'A', 20]]})
M['m-runners-pump'] = merge(M['m-runners-lunge'], {'poses': {
    'A': RUN_LUNGE, 'B': merge(T(88, head=95), L('L', 112, 45, 60), L('R', -55, -55, -105),
                               both('upperarm', 0.2, -0.2, -1), both('forearm', 0.2, -0.2, -1), both('hand', 0.1, -1, -0.15))},
    'seq': [['A', 'A', 20], ['A', 'B', 24], ['B', 'B', 20], ['B', 'A', 30]]})
LUNGE_KNEE = merge(L('L', 85, 0, 0), L('R', -15, -95, -60))
M['m-worlds-greatest'] = merge(FRONT, {'anchor': ['footR', None], 'target': [0, -0.4, 0.5], 'poses': {
    'A': DOWN, 'B': merge(LUNGE_KNEE, HIPS),
    'C': merge(T(70, head=55), LUNGE_KNEE, A('L', [0, -6], [10, 10], [90, 10]), A('R', [0, -6], [0, -6], [70, -6])),
    'R': merge(T(55, twist=45, head=[30, 0, 60]), LUNGE_KNEE, A('L', [0, -170], [0, -170], [0, -170]), A('R', [0, -6], [0, -6], [70, -6])),
    'D': merge(T(95, head=110), L('L', 100, 90, 120), L('R', -20, -80, -60),
               both('upperarm', 0.2, -0.3, -1), both('forearm', 0.2, -0.3, -1), both('hand', 0.1, -1, -0.15))},
    'seq': [['A', 'B', 16], ['B', 'B', 10], ['B', 'C', 16], ['C', 'C', 14], ['C', 'R', 18], ['R', 'R', 16], ['R', 'C', 14],
            ['C', 'D', 16], ['D', 'D', 14], ['D', 'A', 20]]})
PIGEON_LEGS = dirs(thighL=(0.3, -1, -0.12), shinL=(-1, 0.1, -0.08), footL=(-0.4, 0, -1), thighR=(-0.05, 1, -0.1), shinR=(0, 1, -0.05),
                   footR=(0, 1, -0.4))
M['m-pigeon'] = merge(FLOOR_CAM, {'anchor': ['root', [0, 0.1, 0.2]], 'ground': 'floor', 'poses': {
    'A': merge(T(10, head=0), PIGEON_LEGS, both('upperarm', 0.1, -0.35, -1), both('forearm', 0.1, -0.3, -1), both('hand', 0, -1, -0.1)),
    'B': merge(T(78, head=70), PIGEON_LEGS, both('upperarm', 0.1, 0, -1), both('forearm', 0.05, -1, -0.05), both('hand', 0, -1, -0.1))},
    'seq': HOLD})
COUCH = {'t': 'box', 'loc': [0, 0.42, 0.25], 'scale': [0.3, 0.2, 0.25], 'color': '#2A3142'}
M['m-couch'] = merge(SIDE, {'anchor': ['knees', None], 'ground': 'floor', 'target': [0, 0, 0.6], 'props': [COUCH], 'poses': {
    'A': merge(T(25, head=15), L('L', 85, 0, 0), dirs(thighR=(0, 0.25, -1), shinR=(0, 0.1, 1), footR=(0, 1, 0.1)), A('LR', [20, -10])),
    'B': merge(T(0, root=-8), L('L', 70, -12, 0), dirs(thighR=(0, 0.45, -0.9), shinR=(0, 0.1, 1), footR=(0, 1, 0.1)), HIPS)}, 'seq': HOLD})
HALF_KNEEL = merge(L('L', 85, 0, 0), L('R', 0, -90, -95))
M['m-kneel-hip-flexor'] = merge(SIDE, {'anchor': ['knees', None], 'ground': 'floor', 'target': [0, 0, 0.6], 'poses': {
    'A': merge(HALF_KNEEL, HIPS), 'B': merge(T(0, root=-6), L('L', 62, -25, 0), L('R', -25, -95, -100), HIPS)}, 'seq': HOLD})
M['m-looking-ceiling'] = merge(SIDE, {'anchor': ['knees', None], 'ground': 'floor', 'target': [0, 0, 0.6], 'poses': {
    'A': merge(T(10), L('LR', 30, -90, -95), both('upperarm', 0.15, 0.6, -0.8), both('forearm', 0.1, 0.6, -0.8)),
    'B': merge(T(-30, root=-22, chest=-50, neck=-65, head=-80), L('LR', -20, -90, -95), both('upperarm', 0.15, 0.5, -0.85),
               both('forearm', 0.1, 0.4, -0.9))}, 'seq': HOLD})
M['m-banded-ankle'] = merge(SIDE, {'anchor': ['knees', None], 'ground': 'floor', 'target': [0, 0, 0.5],
                                   'props': [{'t': 'line', 'from': [0.07, 0.75, 0.08], 'to': 'shinL', 'band': True, 'r': 0.01}], 'poses': {
    'A': merge(HALF_KNEEL, A('LR', [40, -6], [70, -6])), 'B': merge(T(8), L('L', 62, -32, 0), L('R', 0, -90, -95), A('LR', [50, -6], [80, -6]))},
    'seq': [['A', 'B', 16], ['B', 'B', 6], ['B', 'A', 16], ['A', 'A', 4]] * 2})
BENCH_FRONT = {'t': 'box', 'loc': [0, -0.55, 0.22], 'scale': [0.3, 0.2, 0.22], 'color': '#2A3142'}
M['m-prayer-bench'] = merge(SIDE, {'anchor': ['knees', [0, 0.05, 0.05]], 'ground': 'floor', 'target': [0, -0.3, 0.4], 'props': [BENCH_FRONT], 'poses': {
    'A': merge(T(60, head=55), L('LR', 15, -90, -95), both('upperarm', 0.1, -0.9, 0.25), both('forearm', -0.3, 0, 1), both('hand', -0.3, 0, 1)),
    'B': merge(T(95, head=110), L('LR', 25, -90, -95), both('upperarm', 0.1, -1, 0.0), both('forearm', -0.2, 0.6, 0.8), both('hand', -0.2, 0.6, 0.8))},
    'seq': HOLD})

# ---------- Sitzen am Boden ----------
def sit(**kw):
    return merge(FLOOR_CAM, {'anchor': ['root', [0, 0.1, 0.12]], 'ground': 'floor', 'target': [0, -0.25, 0.35]}, kw)


LONG = L('LR', 90, 90, 160)  # Beine gestreckt nach vorn, Zehen oben
HANDS_BEHIND = merge(both('upperarm', 0.25, 0.5, -0.85), both('forearm', 0.2, 0.5, -0.85), both('hand', 0.1, 0.5, -0.6))
KNEES_BENT = L('LR', 135, 30, 60)  # sitzend, Knie gebeugt, Füße flach
M['m-straddle'] = sit(poses={
    'A': merge(T(), L('L', [90, 0, 38], [90, 0, 38], [160, 0, 38]), L('R', [90, 0, 38], [90, 0, 38], [160, 0, 38]), HANDS_BEHIND),
    'B': merge(T(55, head=45), L('L', [90, 0, 38], [90, 0, 38], [160, 0, 38]), L('R', [90, 0, 38], [90, 0, 38], [160, 0, 38]),
               both('upperarm', 0.1, -0.7, -0.7), both('forearm', 0.1, -0.8, -0.6), both('hand', 0.05, -1, -0.2))}, seq=HOLD)
BUTTER = dirs(thighL=(0.7, -0.6, 0.25), shinL=(-0.6, -0.75, -0.25), footL=(-0.2, -0.6, -0.8),
              thighR=(-0.7, -0.6, 0.25), shinR=(0.6, -0.75, -0.25), footR=(0.2, -0.6, -0.8))
FEET_HANDS = merge(both('upperarm', 0.1, -0.5, -0.85), both('forearm', 0.05, -0.6, -0.8))
M['m-butterfly'] = sit(poses={'A': merge(T(), BUTTER, FEET_HANDS), 'B': merge(T(28, head=20), BUTTER, FEET_HANDS)}, seq=HOLD)
M['m-groin-back'] = sit(poses={
    'A': merge(T(), BUTTER, NECK_HANDS), 'B': merge(T(62, head=80), BUTTER, A('LR', [150, 0, 60], [190, 0, -120]))}, seq=REPS)
ONE_BENT = merge(L('R', 90, 90, 160), dirs(thighL=(0.75, -0.6, 0.1), shinL=(-0.7, 0.6, -0.15), footL=(-0.6, -0.5, -0.5)))
M['m-seated-ham-one'] = sit(poses={
    'A': merge(T(), ONE_BENT, HANDS_BEHIND),
    'B': merge(T(52, head=40, twist=-8), ONE_BENT, both('upperarm', -0.25, -0.8, -0.5), both('forearm', -0.25, -0.9, -0.3))}, seq=HOLD)
M['m-seated-ham-partner'] = sit(poses={
    'A': merge(T(30, head=25), LONG, both('upperarm', 0.1, -0.6, -0.75), both('forearm', 0.1, -0.7, -0.6)),
    'B': merge(T(58, head=48), LONG, both('upperarm', 0.1, -0.85, -0.5), both('forearm', 0.1, -0.9, -0.3))}, seq=PNF)
CALF_ONE = merge(L('R', 90, 90, 160), L('L', 135, 30, 60))
M['m-seated-calf'] = sit(poses={
    'A': merge(T(10), CALF_ONE, A('L', [20, -10], [20, -10]), A('R', [60, -6], [70, -6])),
    'B': merge(T(45, head=35), L('R', 90, 90, 182), L('L', 135, 30, 60), A('L', [20, -10], [40, -10]), dirs(upperarmR=(0.1, -0.9, -0.3), forearmR=(0.1, -0.9, 0.0)))},
    seq=HOLD)
BELT_R = {'t': 'line', 'from': 'footR', 'to': 'hands', 'band': True, 'r': 0.009}
M['m-seated-ham-belt'] = sit(props=[BELT_R], poses={
    'A': merge(T(10), LONG, A('LR', [70, 4], [60, 4])), 'B': merge(T(30, head=20), L('L', 90, 90, 160), L('R', 90, 90, 185), A('LR', [55, 4], [30, 4]))},
    seq=HOLD)
M['m-foot-belt-invert'] = sit(props=[BELT_R], poses={
    'A': merge(T(10), L('L', 90, 90, 160), L('R', 96, 96, 165), A('LR', [70, 4], [60, 4])),
    'B': merge(T(14), L('L', 90, 90, 160), L('R', 96, 96, [165, 0, -35]), A('LR', [65, 4], [40, 4]))}, seq=HOLD)
M['m-foot-belt-evert'] = sit(props=[BELT_R], poses={
    'A': merge(T(10), L('L', 90, 90, 160), L('R', 96, 96, 165), A('LR', [70, 4], [60, 4])),
    'B': merge(T(14), L('L', 90, 90, 160), L('R', 96, 96, [165, 0, 35]), A('LR', [65, 4], [40, 4]))}, seq=HOLD)
M['m-plantarflex-band'] = sit(props=[BELT_R], poses={
    'A': merge(T(10), L('L', 135, 30, 60), L('R', 90, 90, 160), A('LR', [70, 4], [60, 4])),
    'B': merge(T(10), L('L', 135, 30, 60), L('R', 90, 90, 215), A('LR', [70, 4], [60, 4]))}, seq=HOLD)
DANCER_LEGS = merge(L('L', 90, 90, 160), dirs(thighR=(-0.35, -0.6, 0.7), shinR=(-0.15, 0.4, -0.9), footR=(0, -1, 0)))
M['m-dancer-twist'] = sit(poses={
    'A': merge(T(), DANCER_LEGS, HANDS_BEHIND),
    'B': merge(T(0, twist=-50, root=[0, 0, -8]), DANCER_LEGS, dirs(upperarmL=(-0.6, -0.7, -0.4), forearmL=(-0.4, -0.7, -0.6)),
               dirs(upperarmR=(-0.3, 0.8, -0.5), forearmR=(-0.2, 0.6, -0.8)))}, seq=HOLD)
M['m-seated-side-bend'] = sit(cam=[0.6, -3.4, 1.3], target=[0, 0, 0.5], poses={
    'A': merge(T(), BUTTER, A('R', [0, -30], [0, -30]), A('L', [100, 0, 80], [100, 0, -130])),
    'B': merge(T(0, -30), BUTTER, A('R', [0, -40], [0, -40]), A('L', [150, 0, 70], [130, 0, -130]))}, seq=HOLD)
M['m-leg-grab'] = sit(poses={
    'A': merge(T(10), LONG, A('LR', [40, -10], [60, -10])),
    'B': merge(T(80, head=90), L('LR', 90, 90, 160), dirs(upperarmL=(0.2, 0.1, -1), forearmL=(-0.6, 0.3, 0), upperarmR=(-0.2, 0.1, -1), forearmR=(0.6, 0.3, 0)))},
    seq=HOLD)
SIT_KNEES = L('LR', 130, 40, 70)
M['m-seated-biceps-partner'] = sit(poses={
    'A': merge(T(5), SIT_KNEES, both('upperarm', 0.15, 0.6, -0.8), both('forearm', 0.15, 0.6, -0.8)),
    'B': merge(T(12), SIT_KNEES, both('upperarm', 0.15, 0.8, -0.35), both('forearm', 0.15, 0.8, -0.35))}, seq=PNF)
M['m-seated-front-delt-partner'] = sit(poses={
    'A': merge(T(), SIT_KNEES, both('upperarm', 1, 0.35, 0), both('forearm', 1, 0.35, 0)),
    'B': merge(T(), SIT_KNEES, both('upperarm', 0.8, 0.6, 0), both('forearm', 0.8, 0.6, 0))}, seq=PNF)
M['m-seated-elbows-back-partner'] = sit(poses={
    'A': merge(T(), SIT_KNEES, A('LR', [100, 0, 90], [95, 0, -125])), 'B': merge(T(-4), SIT_KNEES, A('LR', [100, 0, 112], [95, 0, -110]))}, seq=PNF)
M['m-seated-overhead-partner'] = sit(poses={
    'A': merge(T(), SIT_KNEES, A('L', [170, 6], [-10, 30]), A('R', [10, -10])),
    'B': merge(T(), SIT_KNEES, A('L', [185, 10], [-25, 30]), A('R', [10, -10]))}, seq=PNF)
GLUTE_SIT = merge(L('L', 130, 40, 70), dirs(thighR=(-0.75, -0.6, 0.3), shinR=(0.95, -0.1, 0.15), footR=(0.3, -0.9, 0)))
M['m-seated-glute-partner'] = sit(poses={
    'A': merge(T(25, head=20), GLUTE_SIT, both('upperarm', 0.1, -0.5, -0.85), both('forearm', 0.1, -0.6, -0.75)),
    'B': merge(T(48, head=40), GLUTE_SIT, both('upperarm', 0.1, -0.7, -0.7), both('forearm', 0.1, -0.8, -0.5))}, seq=PNF)
M['m-seated-shoulder-ext'] = sit(poses={
    'A': merge(T(-5), L('LR', 120, 50, 80), both('upperarm', 0.25, 0.4, -0.9), both('forearm', 0.25, 0.4, -0.9), both('hand', 0.1, 1, -0.2)),
    'B': merge(T(-12), L('LR', 100, 80, 120), both('upperarm', 0.2, 0.85, -0.5), both('forearm', 0.2, 0.85, -0.5), both('hand', 0.1, 1, -0.2))},
    seq=HOLD)
M['m-ext-rot-seated'] = sit(hold='R', poses={
    'A': merge(T(), L('L', [95, 0, 30], [10, 0, -60], [60, 0, -60]), dirs(thighR=(-0.6, -0.55, 0.6), shinR=(0.2, 0.2, -1)),
               dirs(upperarmR=(-0.6, -0.5, -0.3), forearmR=(0, -1, 0.05), handR=(0, -1, 0.05)), A('L', [10, -10])),
    'B': merge(T(), L('L', [95, 0, 30], [10, 0, -60], [60, 0, -60]), dirs(thighR=(-0.6, -0.55, 0.6), shinR=(0.2, 0.2, -1)),
               dirs(upperarmR=(-0.6, -0.5, -0.3), forearmR=(0, -0.1, 1), handR=(0, -0.1, 1)), A('L', [10, -10]))}, seq=REPS)
SHINBOX = dirs(thighL=(0.0, -1, -0.1), shinL=(-1, 0, -0.08), footL=(-0.6, 0, -0.8), thighR=(-1, 0, -0.1), shinR=(0, 1, -0.08), footR=(0, 1, -0.5))
M['m-shinbox'] = sit(poses={
    'A': merge(T(), SHINBOX, both('upperarm', 0.2, 0.2, -1), both('forearm', 0.2, 0.2, -1)),
    'B': merge(T(45, head=35), SHINBOX, both('upperarm', 0.1, -0.6, -0.8), both('forearm', 0.1, -0.7, -0.7))}, seq=HOLD)
M['m-hug-ball'] = merge(FRONT, {'anchor': ['ankles', None], 'props': [{'t': 'ball', 'r': 0.3, 'loc': [0, -0.3, 0.3]}], 'target': [0, -0.1, 0.5],
                                'poses': {
    'A': merge(T(10), L('LR', [30, -12], [-15, -8], 0), A('LR', [60, -6], [80, 20])),
    'B': merge(T(28, head=20), L('LR', [100, -22], [-30, -12], 0), A('LR', [80, 0, 30], [90, 0, -70]))}, 'seq': HOLD})

# ---------- Stuhl ----------
M['m-chair-side-bend'] = seated_chair(cam=[0.6, -3.6, 1.2], target=[0, 0, 0.85], poses={
    'A': merge(T(), SEAT_LEGS, HAND_SEAT), 'B': merge(T(0, -32), SEAT_LEGS, A('R', [5, -22], [5, -22]), A('L', [175, 25]))}, seq=HOLD)
CHAIR_BACK = {'t': 'box', 'loc': [0, 0.28, 0.75], 'scale': [0.2, 0.03, 0.3], 'color': '#33405A'}
M['m-chair-chest'] = seated_chair(cam=[-3.2, -1.6, 1.2], props=[seat(y=0.08, top=0.45), CHAIR_BACK], poses={
    'A': merge(T(), SEAT_LEGS, both('upperarm', 0.3, 0.5, -0.8), both('forearm', 0.2, 0.6, -0.4)),
    'B': merge(T(18, head=5), SEAT_LEGS, both('upperarm', 0.25, 0.8, -0.3), both('forearm', 0.25, 0.8, -0.3))}, seq=HOLD)
M['m-chair-leg-ext'] = seated_chair(cam=[0.8, -3.4, 1.2], target=[0, -0.2, 0.6], poses={
    'A': merge(T(), SEAT_LEGS, HAND_SEAT), 'B': merge(T(), SEAT_LEGS, HAND_SEAT, L('L', 90, 90, 175)),
    'C': merge(T(), SEAT_LEGS, HAND_SEAT, L('L', [90, 0, 45], [90, 0, 45], [175, 0, 45]))},
    seq=[['A', 'B', 16], ['B', 'C', 18], ['C', 'C', 8], ['C', 'B', 18], ['B', 'A', 16], ['A', 'A', 4]])
M['m-chair-spinal'] = seated_chair(poses={
    'A': merge(T(), SEAT_LEGS, NECK_HANDS), 'B': merge(T(0, twist=40, root=[0, 0, 0]), SEAT_LEGS, A('LR', [100, 0, 85], [95, 0, -125])),
    'C': merge(T(55, twist=-25, head=60), SEAT_LEGS, A('R', [60, 0, 70], [140, 0, -120]), A('L', [140, 0, 70], [100, 0, -125]))},
    seq=[['A', 'B', 14], ['B', 'A', 14], ['A', 'B', 14], ['B', 'A', 12], ['A', 'C', 20], ['C', 'C', 16], ['C', 'A', 20]])

# ---------- Faszienrolle (Rolle liegt fest, der Körper rollt darüber: dy/dx verschieben ihn) ----------
def roller(loc, axis=None, r=0.075, length=0.9):
    return dict({'t': 'roller', 'loc': list(loc), 'r': r, 'len': length}, **({'axis': axis} if axis else {}))


ROLL = [['A', 'B', 30], ['B', 'B', 10], ['B', 'A', 30], ['A', 'A', 10]]
LEAN_HANDS = merge(both('upperarm', 0.25, 0.35, -0.9), both('forearm', 0.22, 0.3, -0.9), both('hand', 0.1, 0.5, -0.5))


def rolled(base, d, axis='dy'):
    return {'A': base, 'B': merge(base, {axis: d})}


def roll_on(roller_loc, anchor, poses, axis=None, cam=None, seq=ROLL):
    return merge(cam or FLOOR_CAM, {'anchor': anchor, 'ground': 'none', 'props': [roller(roller_loc, axis)], 'poses': poses,
                                    'seq': seq, 'target': [0, 0, 0.3]})


LONG_LEAN = merge(T(-30, head=-15), L('LR', 92, 92, 170), LEAN_HANDS)
M['m-roll-hamstring'] = roll_on([0, -0.12, 0.075], ['root', [0, 0.1, 0.25]], rolled(LONG_LEAN, 0.16))
M['m-roll-calves'] = roll_on([0, -0.55, 0.075], ['root', [0, 0.1, 0.225]], rolled(merge(T(-30, head=-15), L('LR', 96, 88, 170), LEAN_HANDS), 0.18))
SIT_ROLL = merge(T(-8), L('LR', 120, 30, 60), LEAN_HANDS)
M['m-roll-glute'] = roll_on([0, 0.08, 0.075], ['root', [0, 0.1, 0.22]], rolled(SIT_ROLL, 0.1))
M['m-roll-piriformis'] = roll_on([0, 0.08, 0.075], ['root', [0, 0.1, 0.22]], rolled(merge(T(-8, side_=-10), {'root': [0, -14, 0]}, L('L', 120, 30, 60),
    dirs(thighR=(-0.75, -0.6, 0.3), shinR=(0.95, -0.1, 0.15), footR=(0.3, -0.9, 0)), LEAN_HANDS), 0.08))
PRONE_FORE = merge(both('upperarm', 0.12, -0.15, -1), both('forearm', 0.05, -1, -0.05), both('hand', 0, -1, -0.1))
QUAD_ROLL = merge(P(T(-10, head=-30), L('LR', 0, 0, -80)), PRONE_FORE)
M['m-roll-quads'] = roll_on([0, 0.3, 0.075], ['root', [0, 0.05, 0.3]], rolled(QUAD_ROLL, -0.16))
M['m-roll-adductor'] = roll_on([0.42, 0.1, 0.075], ['root', [0, 0.05, 0.22]], rolled(merge(P(T(-10, head=-30), L('R', 0, 0, -80)), PRONE_FORE,
    dirs(thighL=(1, 0.1, -0.12), shinL=(0.15, 1, -0.1), footL=(0, 0.6, -0.8))), -0.16, 'dx'), axis='y')
SIDE_FORE = dirs(upperarmL=(0, -0.15, -1), forearmL=(0.15, -1, -0.05), handL=(0.2, -1, 0))
IT_BASE = merge(S(L('L', 0, 0, 0)), SIDE_FORE,
                dirs(thighR=(-0.2, -0.9, 0.25), shinR=(-0.1, 0.2, -1), footR=(0, -1, 0), upperarmR=(-0.3, 0.2, -1), forearmR=(-0.3, 0.2, -1)))
M['m-roll-it'] = roll_on([0, 0.3, 0.075], ['root', [0.05, 0.05, 0.36]], rolled(IT_BASE, -0.18), cam={'cam': [-0.6, -3.2, 1.4], 'target': [0, 0, 0.3], 'lens': 40})
PER_BASE = merge(S(L('L', 0, 0, 0)), SIDE_FORE, dirs(thighR=(-0.1, -0.7, 0.4), shinR=(-0.1, 0.3, -1), footR=(0, -1, 0)))
M['m-roll-peroneals'] = roll_on([0, 0.68, 0.075], ['root', [0.05, 0.05, 0.36]], rolled(PER_BASE, -0.18),
                                cam={'cam': [-0.6, -3.2, 1.4], 'target': [0, 0.2, 0.3], 'lens': 40})
CROSS = A('LR', [90, 0, -55], [90, 0, -80])  # Arme vor der Brust verschränkt
BACK_ROLL = merge(T(-70, head=-55), L('LR', 120, 10, 0))
M['m-roll-low-back'] = roll_on([0, 0.0, 0.075], ['spine', [0, 0.0, 0.2]], rolled(merge(T(-55, head=-40), L('LR', 115, 10, 0), CROSS), -0.08),
                               cam=FLOOR_LONG)
M['m-roll-upper-back'] = roll_on([0, 0.0, 0.075], ['chest', [0, 0.0, 0.185]], rolled(merge(BACK_ROLL, CROSS), -0.12), cam=FLOOR_LONG)
M['m-roll-upper-back-hands'] = roll_on([0, 0.0, 0.075], ['chest', [0, 0.0, 0.185]], rolled(merge(BACK_ROLL, NECK_HANDS), -0.12), cam=FLOOR_LONG)
M['m-roll-thoracic-ext'] = roll_on([0, 0.0, 0.075], ['chest', [0, 0.0, 0.185]], {
    'A': merge(BACK_ROLL, CROSS), 'B': merge(BACK_ROLL, CROSS, {'dy': -0.1}),
    'C': merge(T(-70, chest=-105, neck=-115, head=-115), L('LR', 120, 10, 0), CROSS, {'dy': -0.1})},
    cam=FLOOR_LONG, seq=[['A', 'B', 24], ['B', 'C', 18], ['C', 'C', 30], ['C', 'B', 18], ['B', 'A', 24]])
LAT_BASE = merge(S(L('LR', 60, -20, 0), A('L', [178, -10]), A('R', [60, -10], [90, -10])))
M['m-roll-lat'] = roll_on([0, 0.0, 0.075], ['upperchest', [0.02, 0.0, 0.22]], rolled(LAT_BASE, -0.08),
                          cam={'cam': [-0.6, -3.2, 1.4], 'target': [0, 0, 0.3], 'lens': 40})
M['m-roll-brachialis'] = roll_on([0, -0.15, 0.075], ['upperchest', [0.02, 0.05, 0.26]], rolled(merge(
    tilt(merge(L('LR', 0, 0, 0)), gx=-90, gy=72), dirs(upperarmL=(0, -1, -0.1), forearmL=(0, -1, -0.05))), -0.06),
    cam={'cam': [-0.6, -3.2, 1.4], 'target': [0, 0, 0.3], 'lens': 40})
# Kleine Rolle oder Stab in den Händen
STICK = [{'t': 'pullbar', 'len': 0.45}]
M['m-neck-stick'] = seated_chair(props=[seat(y=0.08, top=0.45)] + STICK, cam=[-2.6, 2.6, 1.4], target=[0, 0, 1.2], poses={
    'A': merge(T(), SEAT_LEGS, A('LR', [110, 0, 80], [110, 0, -150]), {'dz': 0}),
    'B': merge(T(), SEAT_LEGS, A('LR', [85, 0, 80], [70, 0, -150]))}, seq=ROLL)
M['m-shin-stick'] = sit(props=STICK, poses={
    'A': merge(T(30), L('LR', 130, 40, 70), A('LR', [70, -6], [100, -6])), 'B': merge(T(40), L('LR', 130, 40, 70), A('LR', [80, -6], [80, -6]))},
    seq=ROLL)
M['m-foot-roll'] = seated_chair(props=[seat(y=0.08, top=0.45), roller([0, -0.48, 0.03], r=0.03, length=0.25)], poses={
    'A': merge(T(), L('R', [88, -8], [0, -8], 0), L('L', [88, 8], [10, 8], 0), HAND_SEAT),
    'B': merge(T(), L('R', [88, -8], [0, -8], 0), L('L', [80, 8], [-15, 8], 0), HAND_SEAT)}, seq=ROLL)

# ---------- Bank ----------
ON_BENCH = {'anchor': ['root', [0, 0.25, 0.56]], 'ground': 'none'}
M['m-quad-bench-hang'] = merge(FLOOR_CAM, ON_BENCH, {'props': [bench(y0=-0.75, y1=1.1, top=0.45, width=0.16)], 'target': [0, 0, 0.4], 'cam': [-2.6, -2.2, 1.6],
                                                     'poses': {
    'A': merge(SUP, L('L', 90, 90, 160), dirs(thighR=(-0.55, -0.5, -0.65), shinR=(-0.2, 0.2, -1), upperarmR=(-0.5, -0.4, -0.6),
                                             forearmR=(-0.2, -0.3, -1)), A('L', [90, -8])),
    'B': merge(SUP, L('L', 90, 90, 160), dirs(thighR=(-0.5, -0.1, -0.85), shinR=(-0.15, 0.75, -0.6), footR=(0, 0.6, 0.6),
                                             upperarmR=(-0.45, -0.3, -0.75), forearmR=(-0.2, 0.2, -1)), A('L', [90, -8]))}, 'seq': HOLD})
PRONE_BENCH = {'anchor': ['root', [0, 0.45, 0.58]], 'ground': 'none', 'props': [bench(y0=-0.05, y1=1.4, top=0.45, width=0.16)],
               'cam': [-2.6, -2.0, 1.4], 'target': [0, -0.1, 0.6]}
NECK_PLATE_HANDS = merge(both('upperarm', 0.6, -0.5, 0.3), both('forearm', -0.6, -0.4, 0.3))
M['m-neck-plate-prone'] = merge(FLOOR_CAM, PRONE_BENCH, {'hold': 'none', 'poses': {
    'A': merge(P(T(0, neck=0, head=-15), L('LR', 0, 0, -80)), NECK_PLATE_HANDS),
    'B': merge(P(T(0, neck=35, head=55), L('LR', 0, 0, -80)), NECK_PLATE_HANDS)},
    'props': PRONE_BENCH['props'] + [{'t': 'plate', 'r': 0.12, 'flat': True, 'at': 'head', 'off': [0, 0.02, 0.06]}], 'seq': REPS})
SUP_BENCH = {'anchor': ['root', [0, -0.45, 0.58]], 'ground': 'none', 'props': [bench(y0=-1.4, y1=0.05, top=0.45, width=0.16)],
             'cam': [-2.6, -2.0, 1.4], 'target': [0, 0.1, 0.6]}
M['m-neck-plate-supine'] = merge(FLOOR_CAM, SUP_BENCH, {'hold': 'none', 'poses': {
    'A': merge(SUP, {'neck': -75, 'head': -60}, LEGS_FLAT, both('upperarm', 0.5, 0.4, 0.4), both('forearm', -0.6, 0.3, 0.6)),
    'B': merge(SUP, {'neck': -110, 'head': -130}, LEGS_FLAT, both('upperarm', 0.5, 0.4, 0.2), both('forearm', -0.6, 0.5, 0.3))},
    'props': SUP_BENCH['props'] + [{'t': 'plate', 'r': 0.12, 'flat': True, 'at': 'head', 'off': [0, -0.05, 0.05]}], 'seq': REPS})
M['m-pec-db-bench'] = merge(FLOOR_CAM, {'anchor': ['root', [0, 0.2, 0.55]], 'ground': 'none', 'hold': 'both', 'props': [bench(top=0.45)],
                                        'cam': [2.6, -2.2, 1.6], 'target': [0, 0.2, 0.6], 'poses': {
    'A': merge(SUP, L('LR', 80, -8, 0), both('upperarm', 1, 0.05, -0.45), both('forearm', 0.1, 0, 1), both('hand', 0.1, 0, 1)),
    'B': merge(T(-90, chest=-84), L('LR', 80, -8, 0), both('upperarm', 1, 0.05, -0.6), both('forearm', 0.12, 0, 1), both('hand', 0.12, 0, 1))},
    'seq': [['A', 'B', 20], ['B', 'B', 100]]})
M['m-db-press-bottom'] = seated_chair(hold='both', poses={
    'A': merge(T(), SEAT_LEGS, both('upperarm', 1, 0.05, -0.25), both('forearm', 0.1, 0, 1), both('hand', 0.1, 0, 1)),
    'B': merge(T(), SEAT_LEGS, both('upperarm', 1, 0.15, -0.45), both('forearm', 0.12, 0, 1), both('hand', 0.12, 0, 1))},
    seq=[['A', 'B', 20], ['B', 'B', 100]])

# ---------- Ergänzungen ----------
BELT_L = {'t': 'line', 'from': 'footL', 'to': 'hands', 'band': True, 'r': 0.009}
M['m-it-belt-supine'] = supine(props=[BELT_L], poses={
    'A': merge(SUP, {'root': [-90, -20, 0]}, L('R', 90, 90, 160), L('L', [95, 0, -55], [95, 0, -55], [160, 0, -55]), A('LR', [100, 0, -30], [110, 0, -40])),
    'B': merge(SUP, {'root': [-90, -20, 0]}, L('R', 90, 90, 160), L('L', [100, 0, -55], [100, 0, -55], [185, 0, -55]), A('LR', [115, 0, -25], [135, 0, -30]))},
    seq=HOLD)
M['m-groin-belt-supine'] = supine(props=[BELT_L], poses={
    'A': merge(SUP, L('R', 90, 90, 160), L('L', [95, 0, 55], [95, 0, 55], [160, 0, 55]), A('LR', [100, 0, 20], [110, 0, 30])),
    'B': merge(SUP, L('R', 90, 90, 160), L('L', [105, 0, 62], [105, 0, 62], [175, 0, 62]), A('LR', [110, 0, 25], [125, 0, 35]))}, seq=HOLD)
M['m-glute-supine-partner'] = supine(poses={
    'A': merge(SUP, L('L', 90, 90, 160), L('R', [170, 0, 30], [100, 0, -80], [110, 0, -80]), ARMS_SIDE),
    'B': merge(SUP, L('L', 90, 90, 160), L('R', [195, 0, 30], [115, 0, -80], [120, 0, -80]), ARMS_SIDE)}, seq=PNF)
M['m-deep-squat'] = merge(FRONT, STAND, {'target': [0, 0, 0.6], 'poses': {
    'A': A('LR', [10, -6]), 'B': merge(T(38, head=20), L('LR', [118, -18], [-38, -12], 0), A('LR', [70, 0, 30], [100, 0, -60]))},
    'seq': [['A', 'B', 24], ['B', 'B', 80], ['B', 'A', 24]]})

# ---------- Spezifikation ----------
FUSS = 'Beide Füße ganz am Boden, ohne zu rutschen.'
STAND_R = 'Der rechte Fuß steht ganz am Boden, das linke Bein ist frei.'
LIEGT = 'Rücken, Becken und Hinterkopf liegen auf dem Boden auf, nichts sinkt ein.'
BAUCH = 'Becken, Beine und Unterarme bzw. Hände liegen auf dem Boden auf, nichts sinkt ein.'
SEITE = 'Die untere Körperseite liegt auf dem Boden auf, nichts sinkt ein.'
VIER = 'Knie, Schienbeine und Hände stützen am Boden, nichts sinkt ein.'
SITZT = 'Gesäß und Beine liegen auf dem Boden auf, nichts sinkt ein.'
STUHL = 'Gesäß auf der Sitzfläche, beide Füße flach am Boden.'
ROLLE = 'Der beschriebene Körperteil liegt auf der Rolle, die Stützpunkte (Hände, Unterarme, Füße) am Boden; nichts sinkt in Boden oder Rolle.'
PARTNER = ' Der Partner wird nicht gezeigt; der Clip zeigt zuerst das Anspannen ohne Bewegung, dann die tiefere Dehnung.'


def sp(start, pose, ruhig, boden):
    return {'start': start, 'pose': pose, 'ruhig': ruhig, 'boden': boden}


SPEC = {
    'm-stand-vacuum': sp('Aufrecht stehend, Füße schulterbreit, Hände in die Hüften gestützt.', {'A': 'Aufrecht, normale Atmung.', 'B': 'Nach dem Ausatmen den Bauch maximal einziehen (Bauchnabel zur Wirbelsäule); Brustkorb sinkt leicht, Schultern bleiben unten; etwa 20 s halten.'}, 'Becken, Beine, Arme; keine Rumpfbeugung.', FUSS),
    'm-pelvic-tilt-stand': sp('Stehend, Füße hüftbreit, Knie leicht gebeugt, Hände in den Hüften.', {'A': 'Becken nach hinten gekippt (Hohlkreuz).', 'B': 'Becken nach vorn gekippt, Steißbein nach vorn unten; wird gehalten.'}, 'Oberkörper bleibt senkrecht, Knie bleiben weich.', FUSS),
    'm-twist-hips': sp('Stehend, Füße schulterbreit, Hände in den Hüften.', {'A': 'Aufrecht, Blick nach vorn.', 'B': 'Oberkörper in der Taille etwa 45° nach links gedreht, gehalten.', 'C': 'Oberkörper etwa 45° nach rechts gedreht, gehalten.'}, 'Becken (nur leicht mitdrehend), Beine und Füße.', FUSS),
    'm-twist-ball': sp('Stehend, Ball mit gestreckten Armen vor der Brust.', {'A': 'Ball gerade vor dem Körper.', 'B': 'Oberkörper mit Armen und Ball etwa 55° nach links gedreht, Blick folgt dem Ball.', 'C': 'Etwa 55° nach rechts gedreht.'}, 'Beine und Füße; Arme bleiben gestreckt vor der Brust.', FUSS),
    'm-side-bend-head': sp('Stand etwas breiter als hüftbreit, Knie leicht gebeugt, rechte Hand in der Hüfte, linke Hand hinter dem Kopf.', {'A': 'Aufrecht.', 'B': 'Oberkörper etwa 35° nach rechts geneigt, linker Ellbogen zeigt nach oben; gehalten.'}, 'Becken und Beine, Gewicht gleich auf beiden Beinen.', FUSS),
    'm-side-bend-reach': sp('Stehend, Füße hüftbreit, rechte Hand in der Hüfte, linker Arm gestreckt über dem Kopf.', {'A': 'Aufrecht, linker Arm senkrecht.', 'B': 'Oberkörper etwa 32° nach rechts geneigt, linker Arm reicht über den Kopf nach rechts; gehalten.'}, 'Becken und Beine.', FUSS),
    'm-biceps-behind': sp('Stehend, Hände hinter dem Rücken verschränkt, Arme gestreckt.', {'A': 'Arme gestreckt hinter dem Gesäß.', 'B': 'Gestreckte Arme hinter dem Rücken so weit wie möglich angehoben (etwa 60°), Oberkörper leicht vorgeneigt; gehalten.'}, 'Beine; Ellbogen bleiben gestreckt.', FUSS),
    'm-upper-back-reach': sp('Stehend, Hände vor dem Körper verschränkt, Arme gestreckt auf Schulterhöhe.', {'A': 'Arme waagrecht nach vorn.', 'B': 'Schultern nach vorn geschoben, oberer Rücken gerundet, Kopf leicht gesenkt, Hände reichen weiter nach vorn; gehalten.'}, 'Beine und Becken.', FUSS),
    'm-stick-over': sp('Stehend, Füße geschlossen, Stab mit Obergriff etwas weiter als schulterbreit vor den Oberschenkeln.', {'A': 'Stab vor den Oberschenkeln.', 'B': 'Stab mit gestreckten Armen auf Schulterhöhe.', 'C': 'Stab über und hinter den Kopf geführt (Arme etwa 200°); gehalten.'}, 'Beine und Rumpf; Arme bleiben gestreckt.', FUSS),
    'm-stick-behind': sp('Stehend, Füße geschlossen, Stab hinter der Hüfte, Obergriff weiter als schulterbreit.', {'A': 'Stab hinter dem Gesäß.', 'B': 'Gestreckte Arme mit dem Stab hinter dem Rücken langsam nach oben geführt (etwa 60°); gehalten, nicht erzwingen.'}, 'Beine; Arme bleiben gestreckt.', FUSS),
    'm-chest-swing': sp('Stehend, Arme gestreckt vor dem Körper, Handflächen aneinander.', {'A': 'Hände vorn zusammen.', 'B': 'Gestreckte Arme auf Schulterhöhe weit nach hinten geschwungen (übertriebenes Klatschen).'}, 'Beine und Rumpf.', FUSS),
    'm-arm-swing-up': sp('Stehend, Füße schulterbreit, Arme hängen gestreckt.', {'A': 'Arme unten.', 'B': 'Arme gestreckt bis Schulterhöhe geschwungen.', 'C': 'Arme gestreckt bis über den Kopf geschwungen; der Ausschlag wächst von Schwung zu Schwung.'}, 'Beine und Rumpf.', FUSS),
    'm-elbows-back': sp('Aufrecht stehend, beide Hände am unteren Rücken, Finger nach unten, Ellbogen seitlich.', {'A': 'Ellbogen seitlich.', 'B': 'Ellbogen sanft nach hinten zueinander gezogen; gehalten.'}, 'Beine und Rumpf; Hände bleiben am Rücken.', FUSS),
    'm-elbow-circles': sp('Stehend, Hände auf den Schultern, Ellbogen auf Schulterhöhe seitlich.', {'A': 'Ellbogen seitlich.', 'B': 'Ellbogen oben.', 'C': 'Ellbogen hinten.', 'D': 'Ellbogen unten vorn.'}, 'Hände bleiben auf den Schultern, Rumpf und Beine ruhig.', FUSS),
    'm-wrist-circles': sp('Stehend, Arme seitlich waagrecht gestreckt (T-Form), Handflächen unten.', {'A': 'Hand nach unten.', 'B': 'Hand nach außen.', 'C': 'Hand nach oben.', 'D': 'Hand nach innen; die Hände beschreiben Kreise.'}, 'Alles außer den Handgelenken.', FUSS),
    'm-cross-body': sp('Stehend, Arme hängen.', {'A': 'Arme hängen.', 'B': 'Linker Arm gestreckt quer vor der Brust, rechte Hand zieht ihn am Oberarm zur Brust; gehalten.'}, 'Rumpf und Beine; Schultern bleiben unten.', FUSS),
    'm-tri-cross': sp('Stehend, Arme hängen.', {'A': 'Arme hängen.', 'B': 'Linker Arm quer über die rechte Schulter geführt, rechte Hand hält den linken Ellbogen; gehalten.'}, 'Rumpf und Beine.', FUSS),
    'm-tri-overhead-pull': sp('Stehend, Arme hängen.', {'A': 'Arme hängen.', 'B': 'Linker Arm über dem Kopf, Ellbogen gebeugt, Hand hinter dem Kopf; rechte Hand zieht den linken Ellbogen sanft nach rechts; gehalten.'}, 'Rumpf und Beine.', FUSS),
    'm-overhead-reach': sp('Stehend, Finger verschränkt, Arme vor dem Körper.', {'A': 'Arme vorn.', 'B': 'Arme senkrecht über dem Kopf gestreckt, Handflächen zur Decke, Schultern unten; gehalten.'}, 'Becken (Steißbein nach unten) und Beine.', FUSS),
    'm-upward-back': sp('Stehend, Arme über dem Kopf, Handflächen aneinander.', {'A': 'Arme senkrecht.', 'B': 'Hände nach oben und etwas nach hinten geschoben, Rücken bleibt gerade; gehalten.'}, 'Beine und Becken.', FUSS),
    'm-side-wrist-pull': sp('Stehend, linker Arm quer vor dem Körper, rechte Hand hält das linke Handgelenk auf Hüfthöhe, linker Arm gebeugt.', {'A': 'Hände auf Hüfthöhe, linker Arm gebeugt.', 'B': 'Linker Arm gestreckt und quer bis auf Schulterhöhe gezogen; gehalten.'}, 'Beine und Rumpf.', FUSS),
    'm-shrug-mob': sp('Stehend, Arme locker an den Seiten.', {'A': 'Schultern unten.', 'B': 'Schultern zu den Ohren hochgezogen.'}, 'Arme bleiben locker, Kopf und Rumpf ruhig.', FUSS),
    'm-shoulder-roll': sp('Stehend, Arme locker an den Seiten.', {'A': 'Ausgangslage.', 'B': 'Schultern nach vorn.', 'C': 'Schultern nach oben.', 'D': 'Schultern nach hinten, dann wieder nach unten; die Schultern kreisen.'}, 'Arme hängen locker, Rumpf ruhig.', FUSS),
    'm-leg-swing-front': sp('Seitlich neben einer Stütze, rechte Hand hält sich fest, Stand auf dem rechten Bein.', {'A': 'Linkes Bein hängt.', 'B': 'Linkes Bein gestreckt nach vorn geschwungen (etwa 65°).', 'C': 'Linkes Bein gestreckt nach hinten geschwungen (etwa 35°).'}, 'Standbein, Rumpf; das Schwungbein bleibt gestreckt.', STAND_R),
    'm-leg-swing-side': sp('Neben einer Stütze, rechte Hand hält sich fest, Stand auf dem rechten Bein.', {'A': 'Linkes Bein hängt.', 'B': 'Linkes Bein gestreckt seitlich nach außen geschwungen (etwa 45°).', 'C': 'Linkes Bein vor dem Standbein nach innen geschwungen.'}, 'Standbein und Rumpf.', STAND_R),
    'm-hip-circle-stand': sp('Auf dem rechten Bein, rechte Hand an einer senkrechten Stütze.', {'A': 'Linkes Bein hängt.', 'B': 'Linkes Knie auf 90° gehoben.', 'C': 'Knie weit nach außen geöffnet.', 'D': 'Knie unten außen; dann wieder vorn: großer Kreis mit dem Knie.'}, 'Standbein und Rumpf.', STAND_R),
    'm-ankle-circles': sp('An einer Stütze festhalten, linkes Bein knapp über dem Boden angehoben.', {'A': 'Fuß gebeugt.', 'B': 'Fuß außen.', 'C': 'Fuß gestreckt.', 'D': 'Fuß innen; die große Zehe zeichnet Kreise.'}, 'Bein, Standbein und Rumpf; nur das Sprunggelenk bewegt sich.', STAND_R),
    'm-knee-circles': sp('Stehend, Beine geschlossen, Knie gebeugt, Hände in den Hüften.', {'A': 'Knie vorn.', 'B': 'Knie nach links.', 'C': 'Knie tiefer vorn.', 'D': 'Knie nach rechts; die Knie kreisen.'}, 'Füße bleiben am Boden.', FUSS),
    'm-hip-flexor-stand': sp('Aufrecht stehend, linker Fuß etwas vor dem rechten, Hände in den Hüften.', {'A': 'Schrittstellung aufrecht.', 'B': 'Beide Knie gebeugt, rechte Ferse angehoben, rechte Hüfte nach vorn geschoben; gehalten.'}, 'Oberkörper senkrecht.', 'Linker Fuß ganz, rechter Fußballen am Boden.'),
    'm-hip-flexor-reach': sp('Schrittstellung, linker Fuß vorn, rechtes Bein hinten gestreckt.', {'A': 'Aufrecht, Arme hängen.', 'B': 'Becken nach vorn geschoben, vorderes Knie leicht gebeugt, rechter Arm gestreckt über den Kopf und leicht nach links; gehalten.'}, 'Oberkörper aufrecht.', 'Linker Fuß ganz, rechter Fußballen am Boden.'),
    'm-it-band-stand': sp('Neben einem Stuhl, rechte Hand hält sich fest; rechtes Bein hinter dem linken gekreuzt.', {'A': 'Aufrecht, Beine gekreuzt.', 'B': 'Rechte Hüfte nach rechts geschoben, Oberkörper neigt leicht nach links; gehalten.'}, 'Kein Vorbeugen und kein Verdrehen in der Taille.', FUSS),
    'm-calf-wall-straight': sp('Vor einer Wand, Hände in Schulterhöhe an der Wand, rechtes Bein einen Schritt hinten.', {'A': 'Leichte Vorlage.', 'B': 'Vorderes Knie gebeugt, Hüfte und Brust zur Wand, hinteres Bein gestreckt, Ferse am Boden; gehalten.'}, 'Hände an der Wand, hintere Ferse am Boden.', FUSS),
    'm-calf-wall-bent': sp('Vor einer Wand, Hände an der Wand, rechtes Bein einen Schritt hinten.', {'A': 'Leichte Vorlage.', 'B': 'Beide Knie gebeugt, beide Fersen am Boden, Hüfte zur Wand; gehalten (Soleus).'}, 'Hände an der Wand, Fersen am Boden.', FUSS),
    'm-calf-wall-elbows': sp('Vor einer Wand, Unterarme an der Wand, Füße nebeneinander.', {'A': 'Leicht angelehnt.', 'B': 'Körper gestreckt schräg gegen die Wand gelehnt, Gewicht auf den Unterarmen, Fersen bleiben am Boden; gehalten.'}, 'Körper bleibt eine Linie.', FUSS),
    'm-soleus-free': sp('Stehend, Füße hüftbreit, linker Fuß etwas vor dem rechten, Hände in den Hüften.', {'A': 'Aufrecht.', 'B': 'Beide Knie gebeugt, hintere Ferse bleibt am Boden; gehalten.'}, 'Oberkörper aufrecht.', FUSS),
    'm-gastro-step-toe': sp('Rechte Ferse auf einer Stufe vor dem Körper, rechtes Knie gestreckt, linkes Knie leicht gebeugt.', {'A': 'Aufrecht.', 'B': 'Mit geradem Rücken vorgebeugt, rechte Hand greift die rechten Zehen und zieht sie zum Knie, linke Hand auf dem linken Oberschenkel; gehalten.'}, 'Rechtes Knie bleibt gestreckt.', 'Linker Fuß ganz am Boden, rechte Ferse auf der Stufe.'),
    'm-ham-calf-belt-stand': sp('Band um den linken Fuß, linker Fuß vorn, rechtes Knie gebeugt.', {'A': 'Aufrecht, Band locker.', 'B': 'Vorderes Bein gestreckt, Zehen angehoben, Oberkörper nach vorn geneigt, Band zieht den Fußrücken; gehalten.'}, 'Vorderes Knie gestreckt.', 'Vordere Ferse und hinterer Fuß am Boden.'),
    'm-quad-elevated': sp('Mit dem Rücken zu einer Bank, rechter Fußrücken auf der Bank hinter dem Körper.', {'A': 'Aufrecht auf dem linken Bein.', 'B': 'Standknie leicht gebeugt, Becken leicht nach vorn; gehalten.'}, 'Standknie bleibt hinter den Zehen.', 'Linker Fuß ganz am Boden, rechter Fuß auf der Bank.'),
    'm-toe-touch-hang': sp('Stehend, Beine gestreckt.', {'A': 'Aufrecht.', 'B': 'In der Hüfte vorgebeugt, Oberkörper und Arme hängen locker nach unten; gehalten.'}, 'Beine bleiben gestreckt.', FUSS),
    'm-ham-cross-reach': sp('Stehend, linkes Bein hinter dem rechten gekreuzt.', {'A': 'Aufrecht.', 'B': 'Vorgebeugt, Hände reichen zu den Zehen des gestreckten linken Beins, rechtes Knie leicht gebeugt; gehalten.'}, 'Linkes Bein gestreckt.', FUSS),
    'm-neck-side-tilt': sp('Stehend, Schultern locker.', {'A': 'Kopf gerade.', 'B': 'Kopf zur linken Schulter geneigt, linke Hand über dem Kopf zieht sanft; gehalten.'}, 'Schultern bleiben unten, Rumpf ruhig.', FUSS),
    'm-neck-iso-side': sp('Stehend, Kopf in Neutralstellung.', {'A': 'Arme hängen.', 'L': 'Linke Hand an der linken Kopfseite, Kopf drückt dagegen, ohne sich zu bewegen; gehalten.', 'R': 'Rechte Hand an der rechten Kopfseite, ebenso.'}, 'Kopf bewegt sich nicht (isometrisch).', FUSS),
    'm-neck-iso-front': sp('Stehend, Kopf in Neutralstellung.', {'A': 'Arme hängen.', 'F': 'Beide Hände an der Stirn, Kopf drückt nach vorn ohne Bewegung; gehalten.', 'K': 'Beide Hände am Hinterkopf, Kopf drückt nach hinten ohne Bewegung; gehalten.'}, 'Kopf bewegt sich nicht.', FUSS),
    'm-neck-extend': sp('Aufrecht stehend oder sitzend.', {'A': 'Kopf gerade.', 'B': 'Kopf langsam weit nach hinten geneigt (Mund geöffnet); gehalten, dann langsam zurück.'}, 'Rumpf und Schultern.', FUSS),
    'm-neck-flex-chair': sp('Aufrecht auf einem Stuhl, Hände hinter dem Kopf.', {'A': 'Kopf gerade.', 'B': 'Kinn zur Brust, die Hände ziehen den Kopf sanft nach unten; gehalten.'}, 'Rumpf aufrecht.', STUHL),
    'm-neck-flex-floor': sp('Am Boden sitzend, Hände hinter dem Kopf verschränkt, Ellbogen nach vorn.', {'A': 'Kopf gerade.', 'B': 'Kopf mit den Händen langsam zur Brust gezogen; gehalten.'}, 'Rumpf aufrecht.', SITZT),
    'm-levator': sp('Aufrecht auf einem Stuhl.', {'A': 'Kopf gerade.', 'B': 'Kopf etwa 45° nach links gedreht und Kinn gesenkt, linke Hand am Hinterkopf zieht sanft; gehalten.'}, 'Schultern unten, Rumpf ruhig.', STUHL),
    'm-neck-harness': sp('Am Ende einer Bank sitzend, Füße breit, Oberkörper leicht vorgeneigt, Hände auf den Knien, Gewicht am Kopfgeschirr.', {'A': 'Kopf in Verlängerung des Rumpfes, leicht angehoben.', 'B': 'Kinn zur Brust gesenkt.'}, 'Rumpf und Arme.', STUHL),
    'm-doorway-pec': sp('Im Türrahmen, linker Unterarm senkrecht am Rahmen, Ellbogen auf Kopfhöhe.', {'A': 'Aufrecht im Rahmen.', 'B': 'Mit dem linken Fuß einen Schritt nach vorn, Unterarm bleibt am Rahmen; gehalten.'}, 'Unterarm am Rahmen.', 'Füße am Boden; der linke Fuß setzt einen Schritt vor.'),
    'm-wall-chest-turn': sp('Seitlich zur Wand, linker Arm seitlich gestreckt, Hand in Schulterhöhe an der Wand.', {'A': 'Aufrecht.', 'B': 'Oberkörper von der Wand weg nach rechts gedreht (etwa 40°); gehalten.'}, 'Hand an der Wand.', FUSS),
    'm-lat-wall-arm': sp('Vor einer Wand, linker Unterarm über dem Kopf an der Wand.', {'A': 'Aufrecht.', 'B': 'Hüfte nach hinten, Oberkörper zum Arm gelehnt; gehalten.'}, 'Unterarm an der Wand.', FUSS),
    'm-hang-one-feet': sp('Unter einer Klimmzugstange, rechte Hand im Obergriff an der Stange, Füße am Boden.', {'A': 'Gewicht auf den Füßen.', 'B': 'Knie etwas gebeugt, der größte Teil des Gewichts hängt an der Hand; gehalten.'}, 'Füße bleiben am Boden.', FUSS),
    'm-lunge-twist': sp('Aufrecht stehend, Hände vor der Brust.', {'A': 'Stand.', 'B': 'Ausfallschritt mit links nach vorn, Knie etwa 90°.', 'C': 'Oberkörper zum vorderen Bein nach links gedreht; gehalten.'}, 'Oberkörper aufrecht.', 'Vorderer Fuß ganz, hinterer Fußballen am Boden.'),
    'm-reverse-lunge-twist': sp('Stehend, Füße schulterbreit.', {'A': 'Stand.', 'B': 'Rechter Fuß einen großen Schritt zurück, Knie gebeugt.', 'C': 'Oberkörper über das vordere Bein nach links gedreht.'}, 'Oberkörper aufrecht.', 'Vorderer Fuß ganz, hinterer Fußballen am Boden.'),
    'm-sit-squat': sp('Stehend, Füße schulterbreit.', {'A': 'Stand.', 'B': 'Hüfte nach hinten gesetzt, Knie gebeugt bis über die Waagrechte, dann zügig zurück.'}, 'Fersen am Boden.', FUSS),
    'm-frog-hop': sp('Hände hinter dem Kopf, tiefe Hocke, Oberkörper aufrecht.', {'A': 'Hocke.', 'B': 'Sprung nach vorn, nicht unnötig hoch.', 'C': 'Landung in der Hocke, Aufprall abgefangen.'}, 'Hände hinter dem Kopf.', 'Landung auf beiden Füßen; zwischen Absprung und Landung in der Luft.'),
    'm-split-jump': sp('Ausfallschritt, linkes Bein vorn.', {'L': 'Links vorn.', 'U': 'Absprung, Beine wechseln in der Luft.', 'R': 'Landung rechts vorn, Knie gebeugt.'}, 'Oberkörper aufrecht.', 'Landung auf beiden Füßen.'),
    'm-ham-90-90': sp('Rückenlage, linkes Bein gestreckt am Boden, rechtes Bein in Hüfte und Knie 90° gebeugt, Hände stützen den Oberschenkel.', {'A': '90/90-Stellung.', 'B': 'Rechtes Knie gestreckt, Bein zeigt zur Decke; kurz gehalten.'}, 'Oberschenkel bleibt senkrecht.', LIEGT),
    'm-adductor-legs-up': sp('Rückenlage, Beine senkrecht nach oben, weit gegrätscht.' + PARTNER, {'A': 'Beine gegrätscht, Anspannen nach innen.', 'B': 'Beine weiter gegrätscht; gehalten.'}, 'Rücken am Boden.', LIEGT),
    'm-leg-up-belt': sp('Rückenlage, Gurt um den rechten Fußballen, rechtes Bein gestreckt nach oben.', {'A': 'Bein senkrecht.', 'B': 'Bein mit dem Gurt über die Senkrechte zum Kopf gezogen; gehalten.'}, 'Linkes Bein bleibt flach.', LIEGT),
    'm-leg-up-partner': sp('Rückenlage, rechtes Bein gestreckt nach oben.' + PARTNER, {'A': 'Bein senkrecht, Anspannen.', 'B': 'Bein weiter zum Kopf; gehalten.'}, 'Linkes Bein flach.', LIEGT),
    'm-leg-up-hands': sp('Rückenlage, linkes Knie gebeugt, rechtes Bein nach oben, Hände an der Wade.', {'A': 'Bein gebeugt.', 'B': 'Bein gestreckt und zur Nase gezogen; gehalten.'}, 'Linker Fuß flach.', LIEGT),
    'm-knee-to-chest-one': sp('Rückenlage, Beine gestreckt.', {'A': 'Beine flach.', 'B': 'Rechtes Knie mit den Händen unter dem Knie zur Brust gezogen; gehalten.'}, 'Linkes Bein flach.', LIEGT),
    'm-knees-to-chest': sp('Rückenlage, Knie gebeugt.', {'A': 'Füße flach.', 'B': 'Beide Knie zur Brust gezogen, Hände unter den Knien; gehalten.'}, 'Kopf am Boden.', LIEGT),
    'm-figure-four': sp('Rückenlage, rechter Knöchel auf dem linken Knie.', {'A': 'Linker Fuß am Boden.', 'B': 'Linker Oberschenkel mit beiden Händen zur Brust gezogen; gehalten.'}, 'Kopf und Schultern am Boden.', LIEGT),
    'm-knee-across': sp('Rückenlage, Arme seitlich.', {'A': 'Gestreckt.', 'B': 'Linkes Knie gebeugt über den Körper nach rechts geführt, rechte Hand drückt es zum Boden, Kopf nach links; gehalten.'}, 'Linke Schulter bleibt am Boden.', LIEGT),
    'm-windmills': sp('Rückenlage, Arme seitlich, Beine gestreckt.', {'A': 'Ausgangslage.', 'L': 'Linkes Bein gestreckt über den Körper zur rechten Hand.', 'R': 'Rechtes Bein zur linken Hand.'}, 'Arme und Schultern bleiben am Boden.', LIEGT),
    'm-scissor-kick': sp('Rückenlage, Arme seitlich, Beine leicht angehoben.', {'A': 'Links oben (etwa 45°), rechts knapp über dem Boden.', 'B': 'Umgekehrt.'}, 'Arme und Rücken am Boden.', LIEGT),
    'm-toe-touchers': sp('Rückenlage, Beine fast senkrecht, Arme schräg zu den Füßen.', {'A': 'Ausgangslage.', 'B': 'Oberkörper angehoben, Hände zu den Zehen.'}, 'Beine bleiben oben, unterer Rücken am Boden.', 'Unterer Rücken und Becken am Boden.'),
    'm-groin-bent-supine': sp('Rückenlage, Knie gebeugt, Fußsohlen aneinander.' + PARTNER, {'A': 'Knie halb geöffnet, Anspannen.', 'B': 'Knie weiter zum Boden geöffnet; gehalten.'}, 'Fußsohlen aneinander.', LIEGT),
    'm-pelvic-bridge': sp('Rückenlage, Knie gebeugt, Fersen unter den Knien.', {'A': 'Flach.', 'B': 'Nur das Steißbein angehoben.', 'C': 'Ganze Wirbelsäule bis auf den Nacken angehoben (Brücke); gehalten.'}, 'Füße, Schultern und Kopf am Boden.', 'Füße, Schultern und Hinterkopf am Boden.'),
    'm-cobra': sp('Bauchlage, Hände unter den Schultern.', {'A': 'Flach.', 'B': 'Brust mit den Händen angehoben, Hüfte bleibt am Boden, Ellbogen leicht gebeugt; gehalten.'}, 'Becken und Beine am Boden.', BAUCH),
    'm-lower-back-curl': sp('Bauchlage, Arme seitlich.', {'A': 'Flach.', 'B': 'Brust ohne Hilfe der Arme angehoben, Kopf oben.'}, 'Beine am Boden.', BAUCH),
    'm-half-locust': sp('Bauchlage, linke Hand unter der Hüfte, rechte Hand hält den rechten Fuß.', {'A': 'Knie gebeugt.', 'B': 'Fuß und Schultern angehoben; gehalten.'}, 'Linkes Bein am Boden.', BAUCH),
    'm-quad-prone-belt': sp('Bauchlage, Gurt um den rechten Fuß.', {'A': 'Knie gebeugt.', 'B': 'Knie und Hüfte vom Boden gehoben, Fuß zum Gesäß; gehalten.'}, 'Oberkörper liegt.', BAUCH),
    'm-quad-prone-partner': sp('Bauchlage, rechtes Knie gebeugt.' + PARTNER, {'A': 'Anspannen.', 'B': 'Fuß weiter zum Gesäß; gehalten.'}, 'Becken am Boden.', BAUCH),
    'm-iron-cross': sp('Bauchlage, Arme seitlich.', {'A': 'Ausgangslage.', 'L': 'Linkes Bein gebeugt über den Rücken zur rechten Hand.', 'R': 'Rechtes Bein zur linken Hand.'}, 'Arme am Boden.', BAUCH),
    'm-side-lying-reach': sp('Linke Seitlage, linkes Knie vorn, rechtes Bein hinten, rechter Arm über dem Kopf.', {'A': 'Ausgangslage.', 'B': 'Linke Hand zieht am rechten Handgelenk; gehalten.'}, 'Becken ruhig.', SEITE),
    'm-pretzel': sp('Auf der rechten Seite liegend.', {'A': 'Seitlage, Beine leicht gebeugt.', 'B': 'Oberes (linkes) Knie vorn auf Hüfthöhe am Boden, von der rechten Hand gehalten; linke Hand fasst hinten den rechten Fuß, Oberkörper nach hinten aufgedreht, gehalten.'}, 'Linkes Knie bleibt am Boden, die linke Schulter sinkt nach hinten.', LIEGT),
    'm-side-lying-groin': sp('Rechte Seitlage, rechtes Knie vorn, Kopf auf der Hand.', {'A': 'Linkes Bein liegt.', 'B': 'Linkes Bein gehoben, Knie zur linken Schulter gezogen; gehalten.'}, 'Rechtes Bein ruhig.', SEITE),
    'm-quad-side-belt': sp('Linke Seitlage, Gurt um den rechten Fuß.', {'A': 'Knie gebeugt.', 'B': 'Fuß zum Gesäß gezogen, Hüfte gestreckt; gehalten.'}, 'Becken ruhig.', SEITE),
    'm-quad-side': sp('Rechte Seitlage, rechtes Knie 90° vorn, linke Hand hält den linken Fuß.', {'A': 'Fuß gefasst.', 'B': 'Linke Hüfte nach vorn, Fuß drückt in die Hand; gehalten.'}, 'Rumpf ruhig.', SEITE),
    'm-sleeper': sp('Linke Seitlage, linker Oberarm 90° vor dem Körper am Boden, Unterarm senkrecht.', {'A': 'Finger zur Decke.', 'B': 'Handfläche sanft zum Boden abgesenkt, Ellbogen bleibt liegen; gehalten.'}, 'Ellbogen und Schulterblatt.', SEITE),
    'm-cat-cow': sp('Vierfüßlerstand, Hände unter den Schultern, Knie unter der Hüfte.', {'A': 'Neutral.', 'B': 'Hohlkreuz, Brust und Blick nach oben.', 'C': 'Rundrücken, Kopf fällt.'}, 'Hände und Knie am Platz.', VIER),
    'm-cat': sp('Vierfüßlerstand.', {'A': 'Neutral.', 'B': 'Bauch eingezogen, Rücken rund, Kopf fällt; gehalten.'}, 'Hände und Knie am Platz.', VIER),
    'm-thoracic-rot': sp('Vierfüßlerstand, linke Hand hinter dem Kopf.', {'A': 'Ellbogen nach unten.', 'B': 'Oberkörper aufgedreht, Ellbogen zur Decke.'}, 'Becken ruhig.', 'Knie und rechte Hand am Boden.'),
    'm-rear-leg-raise': sp('Vierfüßlerstand, Knie 90°.', {'A': 'Ausgangslage.', 'B': 'Linkes Bein nach hinten oben gestreckt.'}, 'Rumpf ruhig.', 'Hände und rechtes Knie am Boden.'),
    'm-hip-circle-quad': sp('Vierfüßlerstand, linkes Knie angehoben.', {'A': 'Knie hinten.', 'B': 'Knie vorn.', 'C': 'Knie seitlich.', 'D': 'Knie hinten oben; großer Kreis.'}, 'Rumpf ruhig.', 'Hände und rechtes Knie am Boden.'),
    'm-quad-all-fours': sp('Vierfüßlerstand.', {'A': 'Ausgangslage.', 'B': 'Linkes Bein gehoben, linke Hand hält den Fuß, Hüfte zum Boden; gehalten.'}, 'Rechte Hand und rechtes Knie.', 'Rechte Hand und rechtes Knie am Boden.'),
    'm-childs-pose': sp('Vierfüßlerstand.', {'A': 'Ausgangslage.', 'B': 'Gesäß auf den Fersen, Arme lang nach vorn, Stirn am Boden.', 'C': 'Hände neben den Füßen; entspannt gehalten.'}, 'Knie am Platz.', VIER),
    'm-frog-rock': sp('Vierfüßlerstand mit weit geöffneten Knien, auf den Unterarmen.', {'A': 'Ausgangslage.', 'B': 'Gesäß nach hinten zu den Füßen geschaukelt.'}, 'Knie und Ellbogen am Platz.', VIER),
    'm-chest-ball': sp('Vierfüßlerstand neben einem Ball, linker Ellbogen seitlich auf dem Ball.', {'A': 'Ausgangslage.', 'B': 'Oberkörper zum Boden gesenkt; gehalten.'}, 'Ellbogen auf dem Ball.', VIER),
    'm-kneel-forearm': sp('Kniend, Handflächen flach, Finger zu den Knien.', {'A': 'Ausgangslage.', 'B': 'Nach hinten gelehnt, Handflächen bleiben flach; gehalten.'}, 'Hände flach.', VIER),
    'm-downward-dog': sp('Vierfüßlerstand, Zehen aufgestellt.', {'A': 'Ausgangslage.', 'B': 'Knie gehoben, Hüfte hoch, Beine gestreckt, Fersen zum Boden, Kopf zwischen den Armen; gehalten.'}, 'Hände am Platz.', 'Hände und Füße am Boden.'),
    'm-pyramid': sp('Hüfte auf einem Gymnastikball, Hände und Füße am Boden.', {'A': 'Ausgangslage.', 'B': 'Hüfte als höchster Punkt; gehalten.'}, 'Ball ruhig.', 'Hände und Füße am Boden, Hüfte auf dem Ball.'),
    'm-inchworm': sp('Stehend, Füße zusammen.', {'S': 'Stand.', 'F': 'Hände vor den Füßen am Boden, Beine gestreckt.', 'P': 'Hände nach vorn gelaufen bis zur Liegestützposition.', 'G': 'Füße in kleinen Schritten zu den Händen gelaufen.', 'H': 'Aufgerichtet.'}, 'Beine gestreckt.', 'Hände und Füße am Boden.'),
    'm-runners-lunge': sp('Liegestützposition.', {'A': 'Liegestütz.', 'B': 'Linker Fuß zwischen die Hände, Knie 90°; gehalten.'}, 'Hände am Boden.', 'Hände, linker Fuß und rechter Fußballen am Boden.'),
    'm-runners-pump': sp('Tiefer Ausfallschritt, Hände beidseits des vorderen Fußes.', {'A': 'Tief.', 'B': 'Gesäß nach oben geschoben.'}, 'Vordere Ferse am Boden.', 'Hände und Füße am Boden.'),
    'm-worlds-greatest': sp('Stehend.', {'A': 'Stand.', 'B': 'Langer Ausfallschritt, hinterer Fuß auf den Zehen, Oberkörper aufrecht.', 'C': 'Linker Ellbogen innen neben dem vorderen Fuß, rechte Hand am Boden.', 'R': 'Linken Arm aufgedreht, Hand zur Decke, Blick folgt.', 'D': 'Hände beidseits des vorderen Fußes, vorderes Bein gestreckt.'}, 'Jede Stellung kurz halten, hinterer Fuß bleibt auf den Zehen.', 'Vorderer Fuß, hinterer Fußballen und Hände am Boden.'),
    'm-pigeon': sp('Vorderes linkes Knie vorn außen, Schienbein quer, rechtes Bein hinten gestreckt.', {'A': 'Aufrecht auf den Händen.', 'B': 'Oberkörper auf die Unterarme abgelegt; gehalten.'}, 'Becken gerade.', 'Beine und Unterarme am Boden.'),
    'm-couch': sp('Rücken zur Bank, rechter Fußrücken auf der Bank, linker Fuß vorn.', {'A': 'Rechtes Knie am Boden, leicht vorgeneigt.', 'B': 'Oberkörper aufgerichtet, Gesäß angespannt; gehalten.'}, 'Knie am Boden.', 'Rechtes Knie und linker Fuß am Boden.'),
    'm-kneel-hip-flexor': sp('Halbkniestand, linker Fuß vorn, Hände in den Hüften.', {'A': 'Aufrecht.', 'B': 'Hüfte nach vorn geschoben; gehalten.'}, 'Oberkörper aufrecht.', 'Rechtes Knie und linker Fuß am Boden.'),
    'm-looking-ceiling': sp('Kniend, Hände an den Fersen.', {'A': 'Aufrecht.', 'B': 'Becken nach vorn oben, Kopf zurück, Bogen im Rücken; gehalten.'}, 'Hände an den Fersen.', 'Knie und Schienbeine am Boden.'),
    'm-banded-ankle': sp('Halbkniestand, Band hinten tief verankert, um den linken Knöchel.', {'A': 'Ausgangslage.', 'B': 'Knie über die Zehen geschoben, Ferse am Boden.'}, 'Ferse am Boden.', 'Rechtes Knie und linker Fuß am Boden.'),
    'm-prayer-bench': sp('Kniend vor einer Bank, Ellbogen auf der Bank, Handflächen zusammen.', {'A': 'Ausgangslage.', 'B': 'Brust zum Boden gesenkt, Hände zu den Schultern; gehalten.'}, 'Ellbogen auf der Bank.', 'Knie am Boden.'),
    'm-straddle': sp('Sitzend, Beine im V gegrätscht.', {'A': 'Aufrecht.', 'B': 'Weit nach vorn gelehnt, Hände am Boden; gehalten.'}, 'Beine gestreckt.', SITZT),
    'm-butterfly': sp('Sitzend, Fußsohlen aneinander, Hände an den Füßen.', {'A': 'Aufrecht.', 'B': 'Füße zur Leiste gezogen, leicht vorgeneigt; gehalten.'}, 'Fußsohlen aneinander.', SITZT),
    'm-groin-back': sp('Sitzend, Fußsohlen aneinander, Hände hinter dem Kopf.', {'A': 'Aufrecht.', 'B': 'Nach unten eingerollt, Ellbogen innen an die Oberschenkel.'}, 'Füße.', SITZT),
    'm-seated-ham-one': sp('Sitzend, rechtes Bein gestreckt, linker Fuß innen am rechten Oberschenkel.', {'A': 'Aufrecht.', 'B': 'Aus der Hüfte vorgebeugt, Hände zum Knöchel; gehalten.'}, 'Rechtes Bein gestreckt.', SITZT),
    'm-seated-ham-partner': sp('Sitzend, Beine gestreckt, vorgeneigt.' + PARTNER, {'A': 'Anspannen nach hinten.', 'B': 'Weiter nach vorn; gehalten.'}, 'Beine gestreckt.', SITZT),
    'm-seated-calf': sp('Sitzend, linkes Knie gebeugt, rechtes Bein gestreckt.', {'A': 'Aufrecht.', 'B': 'Zehen des rechten Fußes zum Körper gezogen; gehalten.'}, 'Rechtes Knie gestreckt.', SITZT),
    'm-seated-ham-belt': sp('Sitzend, Beine gestreckt, Gurt um den rechten Fuß.', {'A': 'Aufrecht.', 'B': 'Leicht vorgeneigt, Zehen mit dem Gurt zurückgezogen; gehalten.'}, 'Beine gestreckt.', SITZT),
    'm-foot-belt-invert': sp('Sitzend, Gurt um den rechten Fuß, Bein gestreckt, Ferse angehoben.', {'A': 'Fuß neutral.', 'B': 'Fußinnenseite zum Körper gezogen (Supination); gehalten.'}, 'Bein ruhig.', 'Gesäß und linkes Bein am Boden.'),
    'm-foot-belt-evert': sp('Sitzend, Gurt um den rechten Fuß, Bein gestreckt, Ferse angehoben.', {'A': 'Fuß neutral.', 'B': 'Fußaußenseite zum Körper gezogen (Pronation); gehalten.'}, 'Bein ruhig.', 'Gesäß und linkes Bein am Boden.'),
    'm-plantarflex-band': sp('Sitzend, rechtes Bein gestreckt, Band über dem Fußrücken.', {'A': 'Fuß neutral.', 'B': 'Fuß gestreckt, Zehen nach vorn unten; gehalten.'}, 'Bein ruhig.', SITZT),
    'm-dancer-twist': sp('Sitzend, linkes Bein gestreckt, rechtes Bein gebeugt darüber gekreuzt.', {'A': 'Aufrecht.', 'B': 'Linker Arm am rechten Bein, rechte Hand hinten am Boden, Oberkörper nach rechts gedreht; gehalten.'}, 'Beine.', SITZT),
    'm-seated-side-bend': sp('Sitzend, Fußsohlen aneinander, rechte Hand am Boden, linke Hand hinter dem Kopf.', {'A': 'Aufrecht.', 'B': 'Nach rechts geneigt, Ellbogen zur Decke; gehalten.'}, 'Becken.', SITZT),
    'm-leg-grab': sp('Sitzend, Beine gestreckt und geschlossen.', {'A': 'Aufrecht.', 'B': 'Vorgebeugt, Arme umfassen die Oberschenkel von unten, Brust zu den Knien; gehalten.'}, 'Knie zusammen.', SITZT),
    'm-seated-biceps-partner': sp('Sitzend, Knie gebeugt, Arme gestreckt hinter dem Körper.' + PARTNER, {'A': 'Anspannen.', 'B': 'Handgelenke nach oben geführt; gehalten.'}, 'Rumpf.', SITZT),
    'm-seated-front-delt-partner': sp('Sitzend, Arme seitlich gestreckt nach hinten.' + PARTNER, {'A': 'Anspannen nach vorn.', 'B': 'Arme weiter nach hinten; gehalten.'}, 'Ellbogen gestreckt.', SITZT),
    'm-seated-elbows-back-partner': sp('Sitzend, Hände hinter dem Kopf, Ellbogen nach hinten.' + PARTNER, {'A': 'Anspannen nach vorn.', 'B': 'Ellbogen weiter nach hinten; gehalten.'}, 'Hände am Kopf.', SITZT),
    'm-seated-overhead-partner': sp('Sitzend, linker Arm oben, Ellbogen gebeugt, Hand am Rücken.' + PARTNER, {'A': 'Anspannen.', 'B': 'Ellbogen weiter nach hinten; gehalten.'}, 'Rumpf.', SITZT),
    'm-seated-glute-partner': sp('Sitzend, Knie gebeugt, rechter Knöchel über dem linken Knie, vorgeneigt.' + PARTNER, {'A': 'Anspannen nach hinten.', 'B': 'Weiter nach vorn; gehalten.'}, 'Beine.', SITZT),
    'm-seated-shoulder-ext': sp('Sitzend, Hände hinten schulterbreit, Ellbogen gestreckt.', {'A': 'Ausgangslage.', 'B': 'Füße und Hüfte nach vorn geschoben, Schultern sinken; gehalten.'}, 'Hände am Platz.', SITZT),
    'm-ext-rot-seated': sp('Sitzend, rechtes Knie seitlich aufgestellt, rechter Ellbogen auf dem Knie, Unterarm nach vorn, Gewicht in der Hand.', {'A': 'Unterarm nach vorn.', 'B': 'Unterarm senkrecht nach oben gedreht.'}, 'Ellbogen auf dem Knie.', SITZT),
    'm-shinbox': sp('Sitzend in 90/90: linkes Bein vorn, rechtes Bein seitlich hinten.', {'A': 'Aufrecht.', 'B': 'Aus der Hüfte nach vorn geneigt; gehalten.'}, 'Becken gerade.', SITZT),
    'm-hug-ball': sp('Ball zwischen den Beinen, tiefe Hocke.', {'A': 'Stehend.', 'B': 'Tief, Arme um den Ball; gehalten.'}, 'Knie über den Knöcheln.', FUSS),
    'm-chair-side-bend': sp('Aufrecht auf einem Stuhl.', {'A': 'Aufrecht.', 'B': 'Zur Seite geneigt, linker Arm über dem Kopf; gehalten.'}, 'Becken.', STUHL),
    'm-chair-chest': sp('Auf der Stuhlkante, Hände an der Lehne hinten.', {'A': 'Aufrecht.', 'B': 'Arme gestreckt, Oberkörper nach vorn gezogen; gehalten.'}, 'Hände an der Lehne.', STUHL),
    'm-chair-leg-ext': sp('Aufrecht auf einem Stuhl, Hände am Sitz.', {'A': 'Ausgangslage.', 'B': 'Linkes Bein gestreckt, Fuß angezogen.', 'C': 'Bein nach außen geführt.'}, 'Rumpf.', STUHL),
    'm-chair-spinal': sp('Auf einem Stuhl, Hände hinter dem Kopf.', {'A': 'Aufrecht.', 'B': 'Oberkörper gedreht.', 'C': 'Vorgebeugt, Ellbogen zur Innenseite des Knies.'}, 'Füße.', STUHL),
    'm-roll-hamstring': sp('Sitzend, Rolle unter den Oberschenkeln, Hände hinten, Hüfte gehoben.', {'A': 'Rolle unter der Hüfte.', 'B': 'Rolle über dem Knie.'}, 'Beine entspannt.', ROLLE),
    'm-roll-calves': sp('Sitzend, Rolle unter den Waden, Hände hinten, Hüfte gehoben.', {'A': 'Unter dem Knie.', 'B': 'Über dem Knöchel.'}, 'Beine entspannt.', ROLLE),
    'm-roll-glute': sp('Auf der Rolle sitzend, Knie gebeugt, Hände hinten.', {'A': 'Vorn.', 'B': 'Hinten.'}, 'Füße.', ROLLE),
    'm-roll-piriformis': sp('Auf der Rolle sitzend, rechter Knöchel über dem linken Knie, zur rechten Seite geneigt.', {'A': 'Ausgangslage.', 'B': 'Weiter gerollt.'}, 'Beine.', ROLLE),
    'm-roll-quads': sp('Bauchlage auf den Unterarmen, Rolle unter den Oberschenkeln.', {'A': 'Über dem Knie.', 'B': 'Unter der Hüfte.'}, 'Beine entspannt.', ROLLE),
    'm-roll-adductor': sp('Bauchlage auf den Unterarmen, linkes Bein seitlich, Innenseite auf der Rolle.', {'A': 'Ausgangslage.', 'B': 'Weiter gerollt.'}, 'Rechtes Bein.', ROLLE),
    'm-roll-it': sp('Linke Seitlage auf dem Unterarm, Rolle unter dem Oberschenkel außen, rechtes Bein gekreuzt.', {'A': 'Hüfte.', 'B': 'Knie.'}, 'Rumpf.', ROLLE),
    'm-roll-peroneals': sp('Linke Seitlage auf dem Unterarm, Rolle unter dem Unterschenkel außen.', {'A': 'Knie.', 'B': 'Knöchel.'}, 'Rumpf.', ROLLE),
    'm-roll-low-back': sp('Rolle unter dem unteren Rücken, Arme verschränkt, Hüfte gehoben.', {'A': 'Ausgangslage.', 'B': 'Weiter gerollt.'}, 'Füße.', ROLLE),
    'm-roll-upper-back': sp('Rolle unter dem oberen Rücken, Arme verschränkt, Hüfte gehoben.', {'A': 'Ausgangslage.', 'B': 'Weiter gerollt.'}, 'Füße.', ROLLE),
    'm-roll-upper-back-hands': sp('Rolle unter dem oberen Rücken, Hände hinter dem Kopf, Hüfte gehoben.', {'A': 'Schulterblattunterkante.', 'B': 'Bis unter den Nacken.'}, 'Füße.', ROLLE),
    'm-roll-thoracic-ext': sp('Rolle unter der Brustwirbelsäule, Arme verschränkt.', {'A': 'Ausgangslage.', 'B': 'Gerollt.', 'C': 'Über die Rolle gestreckt; gehalten.'}, 'Becken.', ROLLE),
    'm-roll-lat': sp('Seitlage, Rolle unter der Achsel, Arm oben.', {'A': 'Ausgangslage.', 'B': 'Weiter gerollt.'}, 'Beine.', ROLLE),
    'm-roll-brachialis': sp('Seitlage, Oberarm auf der Rolle, Hüfte gehoben.', {'A': 'Ausgangslage.', 'B': 'Weiter gerollt.'}, 'Füße.', ROLLE),
    'm-neck-stick': sp('Sitzend, Stab hinter dem Nacken.', {'A': 'Oben.', 'B': 'Unten.'}, 'Rumpf.', STUHL),
    'm-shin-stick': sp('Sitzend, Knie gebeugt, Stab am Schienbein.', {'A': 'Unter dem Knie.', 'B': 'Über dem Knöchel.'}, 'Beine.', SITZT),
    'm-foot-roll': sp('Auf einem Stuhl, linker Fuß auf einer kleinen Rolle.', {'A': 'Ferse.', 'B': 'Fußballen.'}, 'Rumpf.', STUHL),
    'm-quad-bench-hang': sp('Rückenlage auf der Bank, rechtes Bein hängt seitlich.', {'A': 'Bein hängt.', 'B': 'Knie gebeugt, Hand hält den Fuß; gehalten.'}, 'Rumpf.', 'Rücken auf der Bank, linker Fuß am Boden.'),
    'm-neck-plate-prone': sp('Bauchlage auf der Bank, Kopf über dem Ende, Scheibe am Hinterkopf.', {'A': 'Kopf oben.', 'B': 'Kopf gesenkt.'}, 'Rumpf.', 'Rumpf auf der Bank.'),
    'm-neck-plate-supine': sp('Rückenlage auf der Bank, Kopf über dem Ende, Scheibe auf der Stirn.', {'A': 'Kopf oben.', 'B': 'Kopf zurück.'}, 'Rumpf.', 'Rumpf auf der Bank.'),
    'm-pec-db-bench': sp('Rückenlage auf der Flachbank, Kurzhanteln unten im Neutralgriff.', {'A': 'Unten.', 'B': 'Ellbogen tief, Brust hoch; gehalten.'}, 'Rumpf.', 'Rücken auf der Bank, Füße am Boden.'),
    'm-db-press-bottom': sp('Sitzend, Kurzhanteln auf Schulterhöhe.', {'A': 'Unten.', 'B': 'Ellbogen tief; gehalten.'}, 'Rumpf.', STUHL),
    'm-it-belt-supine': sp('Rückenlage, Gurt um den linken Fuß, Bein über den Körper.', {'A': 'Ausgangslage.', 'B': 'Zehen angezogen; gehalten.'}, 'Schultern.', LIEGT),
    'm-groin-belt-supine': sp('Rückenlage, Gurt um den linken Fuß, Bein seitlich.', {'A': 'Ausgangslage.', 'B': 'Weiter seitlich; gehalten.'}, 'Rechtes Bein.', LIEGT),
    'm-glute-supine-partner': sp('Rückenlage, rechtes Bein gebeugt, Fuß über der linken Hüfte.' + PARTNER, {'A': 'Anspannen.', 'B': 'Weiter zur Brust; gehalten.'}, 'Becken.', LIEGT),
    'm-deep-squat': sp('Stehend, Füße schulterbreit.', {'A': 'Stand.', 'B': 'Tiefe Hocke, Fersen am Boden; gehalten.'}, 'Fersen.', FUSS),
}
