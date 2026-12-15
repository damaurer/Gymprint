"""Bausteine für Bewegungsdateien (ADR 0118): Haltungen, Gliedmaßen und Geräte als kleine Wörterbücher, die eine
Bewegung zu Posen zusammensetzt. Winkel wie in render.py: absolute Neigung je Knochen in Grad, positiv = nach vorn
(vorn ist −y), 0 = Ruheposition (stehend, Arme hängend). Maße des Modells: Hüfte 0,90 m, Oberschenkel 0,45 m,
Unterschenkel bis Sohle 0,45 m, Schulter 1,41 m, Oberarm 0,29 m, Unterarm 0,24 m."""

TORSO = ('root', 'spine', 'chest', 'upperchest', 'neck', 'head')


def merge(*parts):
    out = {}
    for p in parts:
        out.update(p)
    return out


def torso(angle, spine=None, chest=None, head=None, twist=0):
    """Rumpf als Ganzes geneigt; einzelne Abschnitte optional anders (Rundrücken, Kopf)."""
    a = angle
    s = a if spine is None else spine
    c = s if chest is None else chest
    h = c if head is None else head
    vals = {'root': a, 'spine': s, 'chest': c, 'upperchest': c, 'neck': h, 'head': h}
    if twist:
        vals = {k: [v, 0, twist if k not in ('root',) else 0] for k, v in vals.items()}
    return vals


def side(bone, v, sides='LR'):
    return {bone + s: v for s in sides}


def arm(upper, fore=None, hand=None, sides='LR', spread=0, turn=None):
    """Arm: Oberarm, Unterarm, Hand als absolute Winkel; spread = seitlich (siehe README), turn = Hochachse."""
    fore = upper if fore is None else fore
    hand = fore if hand is None else hand
    def v(x):
        if turn is None:
            return [x, spread] if spread else x
        return [x, spread, turn]
    return merge(side('upperarm', v(upper), sides), side('forearm', v(fore), sides), side('hand', v(hand), sides))


def leg(thigh, shin=None, foot=0, sides='LR', spread=0):
    shin = thigh if shin is None else shin
    def v(x):
        return [x, spread] if spread else x
    return merge(side('thigh', v(thigh), sides), side('shin', v(shin), sides), side('foot', v(foot), sides))


HANG = arm(0, spread=-6)  # Arme locker hängend, leicht abgespreizt

# ---------- Geräte ----------

def bench(y0=-0.05, y1=1.05, top=0.42, width=0.15, rot=0):
    """Flachbank entlang y von y0 bis y1 mit Oberkante top."""
    h = top / 2
    return {'t': 'box', 'loc': [0, (y0 + y1) / 2, h], 'scale': [width, (y1 - y0) / 2, h], 'rot': rot}


def seat(y=0.1, top=0.42, depth=0.17, width=0.17):
    """Sitz (Bank quer oder Hocker) unter dem Becken."""
    return {'t': 'box', 'loc': [0, y, top / 2], 'scale': [width, depth, top / 2]}


def pad(loc, scale, rot=0, color='#33405A'):
    """Polster, Lehne oder Auflage (Scott-Pult, Rückenlehne), um rot Grad um die Querachse gekippt."""
    return {'t': 'box', 'loc': list(loc), 'scale': list(scale), 'rot': rot, 'color': color}


def tower(y=0.9, x=0.0, h=2.1):
    """Kabelturm hinter oder vor der Person (nur als Kulisse)."""
    return {'t': 'box', 'loc': [x, y, h / 2], 'scale': [0.12, 0.08, h / 2], 'color': '#252B3A'}


def cable(frm, to='hands'):
    return {'t': 'line', 'from': list(frm), 'to': to}


def band(frm, to='hands'):
    return {'t': 'line', 'from': list(frm), 'to': to, 'band': True, 'r': 0.009}


# Gerät der Übung → Requisite in der Hand (für Bewegungen mit "hold")
def held(equipment, hold='both', axis=None, light=False):
    """Requisite in den Händen je nach Gerät der Übung; hold: both, L, R, none; light = kleine Scheiben."""
    one = hold in ('L', 'R')
    h = {'hand': hold} if one else {}
    if equipment in ('barbell', 'ez_bar', 'trap_bar') and not one:
        return [{'t': 'barbell', **({'plates': 0.12} if light else {})}]
    if equipment == 'dumbbell' and axis == 'z' and not one:  # eine Kurzhantel mit beiden Händen, senkrecht
        return [{'t': 'dumbbells', 'hand': 'M', 'axis': 'z'}]
    if equipment == 'dumbbell':
        return [dict({'t': 'dumbbells'}, **h, **({'axis': axis} if axis else {}))]
    if equipment == 'kettlebell' and axis == 'z' and not one:  # eine Kettlebell an den Hörnern
        return [{'t': 'kettlebell', 'flip': True}]
    if equipment == 'kettlebell':
        return [dict({'t': 'kettlebell'}, **h)] if one or hold == 'one' else [{'t': 'kettlebell', 'hand': 'L'}, {'t': 'kettlebell', 'hand': 'R'}]
    if equipment in ('cable', 'machine') and not one:
        return [{'t': 'pullbar', 'len': 0.5}]
    if equipment in ('cable',) and one:
        return [dict({'t': 'handle'}, **h)]
    if equipment == 'plate':  # eine Scheibe mit beiden Händen
        return [{'t': 'plate'}]
    if equipment == 'plates':  # je Hand eine Scheibe, seitlich
        return [{'t': 'plate', 'hand': 'L', 'side': True}, {'t': 'plate', 'hand': 'R', 'side': True}]
    if equipment == 'other':
        return []
    if equipment in ('medicine_ball',):
        return [{'t': 'ball', 'r': 0.12}]
    return []


# ---------- Ganzen Körper drehen ----------
import math as _m

BONES = ['root', 'spine', 'chest', 'upperchest', 'neck', 'head'] + [b + s for s in 'LR' for b in (
    'clav', 'upperarm', 'forearm', 'hand', 'thigh', 'shin', 'foot')]
_UP = set(TORSO)


def _rx(a):
    c, s = _m.cos(a), _m.sin(a); return [[1, 0, 0], [0, c, -s], [0, s, c]]


def _ry(a):
    c, s = _m.cos(a), _m.sin(a); return [[c, 0, s], [0, 1, 0], [-s, 0, c]]


def _rz(a):
    c, s = _m.cos(a), _m.sin(a); return [[c, -s, 0], [s, c, 0], [0, 0, 1]]


def _mul(a, b):
    return [[sum(a[i][k] * b[k][j] for k in range(3)) for j in range(3)] for i in range(3)]


def _signs(n):
    """Vorzeichen von (Beugung, Seitwärts, Hochachse) wie in render.py."""
    if n in _UP:
        return 1, -1, 1
    return (-1, 1, 1) if n.endswith('L') else (-1, -1, -1)


def _matrix(n, v):
    fx, fy, fz = (list(v) + [0.0, 0.0])[:3] if isinstance(v, (list, tuple)) else (v, 0.0, 0.0)
    sx, sy, sz = _signs(n)
    return _mul(_rz(_m.radians(sz * fz)), _mul(_ry(_m.radians(sy * fy)), _rx(_m.radians(sx * fx))))


def _angles(n, R):
    b = -_m.asin(max(-1.0, min(1.0, R[2][0])))
    if abs(R[2][0]) > 0.9999:  # Gimbal: Drehung um z in x legen
        a = _m.atan2(-R[1][2], R[1][1]); c = 0.0
    else:
        a = _m.atan2(R[2][1], R[2][2]); c = _m.atan2(R[1][0], R[0][0])
    sx, sy, sz = _signs(n)
    return [round(_m.degrees(a) * sx, 2), round(_m.degrees(b) * sy, 2), round(_m.degrees(c) * sz, 2)]


def tilt(pose, gx=0, gy=0, gz=0):
    """Dreht die ganze Haltung starr im Raum (Grad): erst um x (gx = −90: auf den Rücken, +90: auf den Bauch), dann
    um y (gy = 90: auf die linke Seite rollen), dann um die Hochachse. So entstehen Liege- und Seitlagen aus einer
    stehend beschriebenen Haltung. Verschiebungen (dx, dy, dz, grip) bleiben."""
    G = _mul(_rz(_m.radians(gz)), _mul(_ry(_m.radians(gy)), _rx(_m.radians(gx))))
    out = {k: v for k, v in pose.items() if k not in BONES}
    for n in BONES:
        out[n] = _angles(n, _mul(G, _matrix(n, pose.get(n, 0.0))))
    return out


def aim(bone, x, y, z):
    """Absolute Winkel, mit denen ein Knochen in Richtung (x, y, z) der Welt zeigt (vorn = −y, links = +x, oben = +z),
    ohne Drehung um die eigene Achse; für Gliedmaßen in Liege- und Stützhaltungen."""
    n = _m.sqrt(x * x + y * y + z * z); x, y, z = x / n, y / n, z / n
    if bone in _UP:  # Rumpfknochen zeigen in Ruhe nach oben
        x, y, z = -x, -y, -z
    # v = Ry(b)·Rx(a)·(0, 0, −1) = (−cos a·sin b, sin a, −cos a·cos b) mit |b| ≤ 90°, a frei
    if abs(z) > 1e-9:
        b = _m.atan(x / z)
        ca = -z / _m.cos(b)
    else:
        b = -_m.copysign(_m.pi / 2, x) if abs(x) > 1e-9 else 0.0
        ca = -x / _m.sin(b) if abs(x) > 1e-9 else 0.0
    a = _m.atan2(y, ca)
    sx, sy, _ = _signs(bone)
    return [round(_m.degrees(a) * sx, 2), round(_m.degrees(b) * sy, 2), 0]
