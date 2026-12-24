"""Gemeinsame Bausteine der Neubauten nach den Bewegungsabläufen (Epic #1861, Module ablauf_<muster>.py).

Wie beine.py, aber ohne dessen Bewegungen zu laden (beine.py baut beim Import alle Posen der alten Chargen).
Koordinaten intern: x nach links der Figur, vorn = −y, z nach oben, Meter. Zeiten: 24 Bilder je Sekunde.
"""
import math

from lib import at, chest_frame, fk, frame_dir, point, reach, stand_on, torso

FPS = 24
R = 0.18                   # Beckenknochen: Hüftgelenk bis Ende (wie beine.py)
ROOT0 = ['root', [0, 0, 0]]
FOOT_FLAT = [0.0, -1, -0.15]   # Fuß flach, Zehen nach vorn
HELFER = {}                                       # Helfer der Ablauf-Module je Name (_load)


def s(sec):
    """Bilder für eine Dauer in Sekunden."""
    return round(sec * FPS)


def body(hip, lean=0, back=None, head=None):
    """Rumpf mit Mitte der Hüftgelenke bei hip = (x, y, z), um lean Grad nach vorn geneigt; der Kopf folgt dem Rumpf
    (Blick geradeaus), sofern head nichts anderes sagt. Die Pose ist schon verschoben (dx, dy, dz)."""
    a = math.radians(lean)
    end = [hip[0], hip[1] - R * math.sin(a), hip[2] + R * math.cos(a)]
    t = torso(lean, spine=back, head=lean if head is None else head)
    return dict(t, dx=end[0], dy=end[1], dz=end[2])


def leg_dir(p, side, d, foot=None):
    """Bein gestreckt in Weltrichtung d."""
    p = dict(p)
    p['thigh' + side] = point('thigh' + side, d)
    p['shin' + side] = point('shin' + side, d)
    p['foot' + side] = point('foot' + side, foot or FOOT_FLAT)
    return p


def ankle_to(p, side, target, pole=(0.0, -1, 0), foot=None, near=None):
    """Sprunggelenk an target, Knie Richtung pole."""
    return dict(p, **stand_on(p, ROOT0, side, list(target), list(pole), foot=foot or FOOT_FLAT, near=near))


def hand_to(p, side, target, pole, hand=None, near=None):
    """Griffmitte der Hand an einen Weltpunkt, Ellbogen Richtung pole."""
    return dict(p, **reach(p, ROOT0, side, list(target), list(pole), hand=hand, near=near))


def hand_body(p, side, t, pole, hand=None, near=None):
    """Griffmitte im Rahmen des Oberkörpers (front, up, side; side nach außen positiv)."""
    fr = chest_frame(p, ROOT0)
    sx = 1 if side == 'L' else -1
    hd = None if hand is None else frame_dir(fr, hand[0], hand[1], hand[2] * sx)
    return dict(p, **reach(p, ROOT0, side, at(fr, t[0], t[1], t[2] * sx), frame_dir(fr, pole[0], pole[1], pole[2] * sx),
                           hand=hd, near=near))


def joint(p, name):
    """Gelenkpunkt einer Pose (Welt): Kopf bzw. Ende eines Knochens, z. B. joint(p, 'thighR')."""
    return fk(p, ROOT0)[name][0]


# Hand am Beckenkamm (im Rahmen des Oberkörpers)
BECKENKAMM = ((0.0, -0.36, 0.17), (-0.5, 0, 1), (0.2, -1, -0.2))


def _rest_head(bone):
    from lib import _skeleton
    m = _skeleton()[bone]['m']
    return [m[i][3] for i in range(3)]


def carried(p, bone, rest):
    """Weltlage eines Punktes, der in der Ruhepose bei rest liegt und starr mit dem Knochen geht (wie render.py
    {'at': Knochen, 'rest': …})."""
    from lib import _matrix
    R = _matrix(bone, p.get(bone, 0.0))
    h0 = _rest_head(bone)
    head = fk(p, ROOT0)[bone][0]
    d = [rest[i] - h0[i] for i in range(3)]
    return [sum(R[i][k] * d[k] for k in range(3)) + head[i] for i in range(3)]


def rest_of(p, bone, world):
    """Umkehrung von carried: Punkt der Ruhepose, der in Pose p bei world liegt."""
    from lib import _matrix
    R = _matrix(bone, p.get(bone, 0.0))
    h0 = _rest_head(bone)
    head = fk(p, ROOT0)[bone][0]
    d = [world[i] - head[i] for i in range(3)]
    return [sum(R[k][i] * d[k] for k in range(3)) + h0[i] for i in range(3)]


def on(bone, rest):
    """Ende einer Requisite, das mit dem Knochen geht."""
    return {'at': bone, 'rest': [round(x, 4) for x in rest]}


def turn(p, bones, deg, axis='z'):
    """Knochen starr um eine Weltachse drehen (Grad); die Gelenke folgen über fk. Anders als ein neues point() behält
    das die Drehung um die eigene Achse, so bleiben Polster und Griffe, die mit dem Knochen gehen, an ihrer Stelle."""
    from lib import _angles, _matrix, _mul, _rx, _ry, _rz
    import math as _mm
    G = {'x': _rx, 'y': _ry, 'z': _rz}[axis](_mm.radians(deg))
    out = dict(p)
    for n in bones:
        out[n] = _angles(n, _mul(G, _matrix(n, p.get(n, 0.0))))
    return out


def turn_about(p, bones, axis, deg):
    """Knochen starr um eine Achse in Richtung axis (Welt) drehen; liegt der Kopf des ersten Knochens auf der Achse,
    bleibt er stehen (z. B. Bein um die Achse Hüfte–Ferse)."""
    import math as _mm
    from lib import _angles, _matrix, _mul
    n = _mm.sqrt(sum(x * x for x in axis))
    x, y, z = (v / n for v in axis)
    a = _mm.radians(deg)
    c, s_, t = _mm.cos(a), _mm.sin(a), 1 - _mm.cos(a)
    G = [[t * x * x + c, t * x * y - s_ * z, t * x * z + s_ * y],
         [t * x * y + s_ * z, t * y * y + c, t * y * z - s_ * x],
         [t * x * z - s_ * y, t * y * z + s_ * x, t * z * z + c]]
    out = dict(p)
    for b in bones:
        out[b] = _angles(b, _mul(G, _matrix(b, p.get(b, 0.0))))
    return out


def dir_to(n, d):
    """Winkel, mit denen Knochen n genau in Weltrichtung d zeigt: kürzeste Drehung aus der Ruherichtung (drei Winkel,
    anders als point immer exakt, auch wo die Ruherichtung schräg liegt, z. B. Schienbein waagerecht)."""
    import math as _mm
    from lib import _angles, _norm, _rest_dir
    r = _rest_dir(n)
    d = _norm(d)
    c = sum(r[i] * d[i] for i in range(3))
    ax = [r[1] * d[2] - r[2] * d[1], r[2] * d[0] - r[0] * d[2], r[0] * d[1] - r[1] * d[0]]
    sn = _mm.sqrt(sum(x * x for x in ax))
    if sn < 1e-9:
        G = [[1, 0, 0], [0, 1, 0], [0, 0, 1]] if c > 0 else [[-1, 0, 0], [0, -1, 0], [0, 0, 1]]
    else:
        x, y, z = (v / sn for v in ax)
        a = _mm.atan2(sn, c)
        cc, s_, t = _mm.cos(a), _mm.sin(a), 1 - _mm.cos(a)
        G = [[t * x * x + cc, t * x * y - s_ * z, t * x * z + s_ * y],
             [t * x * y + s_ * z, t * y * y + cc, t * y * z - s_ * x],
             [t * x * z - s_ * y, t * y * z + s_ * x, t * z * z + cc]]
    return _angles(n, G)
