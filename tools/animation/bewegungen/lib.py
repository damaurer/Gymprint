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
    a0, a1, a2 = a
    b0, b1, b2 = b
    return [[r[0] * b0[j] + r[1] * b1[j] + r[2] * b2[j] for j in range(3)] for r in (a0, a1, a2)]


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


# ---------- Vorwärtskinematik ohne Blender (gleiche Rechnung wie render.py) ----------
import json as _json
import os as _os
_SK = None


def _skeleton():
    global _SK
    if _SK is None:
        _SK = _json.load(open(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), 'skelett.json')))
    return _SK


def _inv_rigid(m):
    r = [[m[j][i] for j in range(3)] for i in range(3)]
    t = [-(r[i][0] * m[0][3] + r[i][1] * m[1][3] + r[i][2] * m[2][3]) for i in range(3)]
    return r, t


def _apply(r, t, v):
    v0, v1, v2 = v
    return [r[i][0] * v0 + r[i][1] * v1 + r[i][2] * v2 + t[i] for i in range(3)]


def fk(pose, anchor=None):
    """Lage von Kopf und Ende jedes Knochens: {name: (kopf, ende)}; anchor wie in der Bewegung, z. B. ['hands', [0, -0.6, 0.03]].
    Rechnet wie render.py (ohne Bodenkorrektur); dx/dy/dz der Pose verschieben wie dort."""
    sk = _skeleton()

    def solve(off):
        posed = {}
        for n, b in sk.items():
            R = _matrix(n, pose.get(n, 0.0))
            rest = [row[:3] for row in b['m'][:3]]
            rt = [b['m'][i][3] for i in range(3)]
            if b['parent']:
                pm = sk[b['parent']]['m']
                pr, ptv = _inv_rigid(pm)
                local = _apply(pr, ptv, rt)
                PR, PT = posed[b['parent']]
                head = _apply(PR, PT, local)
            else:
                head = [rt[i] + off[i] for i in range(3)]
            posed[n] = (_mul(R, rest), head)
        return posed

    def tail(posed, n):
        b = sk[n]
        r, t = _inv_rigid(b['m'])
        local = _apply(r, t, b['tail'])
        R, T = posed[n]
        return _apply(R, T, local)

    posed = solve([0, 0, 0])
    if anchor:
        bones = {'ankles': ['shinL', 'shinR'], 'hands': ['handL', 'handR'], 'toes': ['footL', 'footR'],
                 'elbows': ['upperarmL', 'upperarmR'], 'knees': ['thighL', 'thighR']}.get(anchor[0], [anchor[0]])
        cur = [sum(tail(posed, n)[i] for n in bones) / len(bones) for i in range(3)]
        ref = [sum(sk[n]['tail'][i] for n in bones) / len(bones) for i in range(3)]
        tv = anchor[1] if anchor[1] else ref
        d = [pose.get('dx', 0.0), pose.get('dy', 0.0), pose.get('dz', 0.0)]
        posed = solve([tv[i] - cur[i] + d[i] for i in range(3)])
    return {n: (posed[n][1], tail(posed, n)) for n in sk}


def _rest_dir(n):
    sk = _skeleton()[n]
    h = [sk['m'][i][3] for i in range(3)]
    d = [sk['tail'][i] - h[i] for i in range(3)]
    k = _m.sqrt(sum(x * x for x in d)); return [x / k for x in d]


def _norm(v):
    k = _m.sqrt(sum(x * x for x in v)) or 1.0; return [x / k for x in v]


_POINT_CACHE = None


def _point_cache():
    """Ergebnisse von point zwischen Läufen merken (Datei in /tmp, Rechnung ist deterministisch)."""
    global _POINT_CACHE
    if _POINT_CACHE is None:
        import atexit
        import pickle
        path = _os.environ.get('POINT_CACHE', '/tmp/gymprint-point-cache.pkl')
        try:
            _POINT_CACHE = pickle.load(open(path, 'rb'))
        except Exception:
            _POINT_CACHE = {}
        size = len(_POINT_CACHE)

        def save():
            if len(_POINT_CACHE) > size:
                pickle.dump(_POINT_CACHE, open(path, 'wb'))
        atexit.register(save)
    return _POINT_CACHE


def point(n, d, fz=0.0, near=None):
    key = (n, tuple(round(x, 6) for x in d), fz,
           None if near is None else (tuple(near) if isinstance(near, (list, tuple)) else near))
    c = _point_cache()
    if key not in c:
        c[key] = _point(n, d, fz, near)
    return list(c[key])


def _point(n, d, fz=0.0, near=None):
    """Winkel [vor, seitlich, Drehung], mit denen Knochen n genau in Weltrichtung d zeigt (Ruherichtung des Modells
    berücksichtigt, anders als aim); fz dreht zusätzlich um die Hochachse der Formel. near: Winkel einer Nachbarpose;
    von mehreren Lösungen wird die nächstgelegene genommen, damit der Übergang keinen Umweg dreht."""
    d = _norm(d); r = _rest_dir(n)

    def err(a, b):
        R = _matrix(n, [a, b, fz]); v = [sum(R[i][k] * r[k] for k in range(3)) for i in range(3)]
        return sum((v[i] - d[i]) ** 2 for i in range(3))

    def descend(a, b, step=3.0):
        e = err(a, b)
        while step > 0.01:
            cand = min(((err(a + i * step, b + j * step), a + i * step, b + j * step) for i in (-1, 0, 1) for j in (-1, 0, 1)))
            if cand[1] == a and cand[2] == b:
                step /= 2
            e, a, b = cand
        return e, a, b
    if near is not None:
        nv = (list(near) + [0, 0])[:2] if isinstance(near, (list, tuple)) else [near, 0]
        e, a, b = descend(nv[0], nv[1], 8.0)
        if e < 1e-5 and abs(a - nv[0]) < 100 and abs(b - nv[1]) < 100:
            return [round(a, 2), round(b, 2), fz] if fz else [round(a, 2), round(b, 2)]
    grid = sorted((err(a, b), a, b) for a in range(-180, 181, 15) for b in range(-165, 166, 15))
    found = [descend(a0, b0, 6.0) for _, a0, b0 in grid[:6]]
    best = min(f[0] for f in found)
    sols = [(a, b) for e, a, b in found if e < max(1e-5, best * 1.5)]  # nicht genau erreichbar (Fuß ohne Drehung): beste Näherung
    if near is not None:
        nv = (list(near) + [0, 0])[:2] if isinstance(near, (list, tuple)) else [near, 0]
        a, b = min(sols, key=lambda s: (s[0] - nv[0]) ** 2 + (s[1] - nv[1]) ** 2)
    else:
        a, b = min(sols, key=lambda s: (abs(s[1]), abs(s[0])))
    return [round(a, 2), round(b, 2), fz] if fz else [round(a, 2), round(b, 2)]


def _sub(a, b): return [a[i] - b[i] for i in range(3)]
def _add(a, b): return [a[i] + b[i] for i in range(3)]
def _scale(a, s): return [x * s for x in a]
def _dot(a, b): return sum(a[i] * b[i] for i in range(3))
def _cross(a, b): return [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]
def _len(a): return _m.sqrt(_dot(a, a))


def _two_bone(S, T, l1, l2, pole):
    """Ellbogen bzw. Knie zwischen S und T bei Längen l1, l2, gebeugt in Richtung pole."""
    d = _sub(T, S); L = _len(d)
    L = max(min(L, l1 + l2 - 1e-4), abs(l1 - l2) + 1e-4)
    u = _norm(d)
    a = (l1 * l1 - l2 * l2 + L * L) / (2 * L); h = _m.sqrt(max(l1 * l1 - a * a, 0.0))
    p = _sub(pole, _scale(u, _dot(pole, u))); p = _norm(p)
    return _add(_add(S, _scale(u, a)), _scale(p, h)), _add(S, _scale(u, L))


def _blen(n):
    sk = _skeleton()[n]; h = [sk['m'][i][3] for i in range(3)]
    return _len(_sub(sk['tail'], h))


def reach(pose, anchor, side, target, pole, hand=None, grip=0.45, near=None):
    """Arm so stellen, dass der Griff (grip entlang der Hand, wie in render.py) bei target liegt; der Ellbogen zeigt
    in Richtung pole (Weltvektor). hand: Richtung der Hand, sonst in Verlängerung des Unterarms. Rumpf und anchor
    müssen schon in pose stehen. Gibt die drei Armknochen zurück."""
    s = side
    S = fk(pose, anchor)['upperarm' + s][0]
    l1, l2, lh = _blen('upperarm' + s), _blen('forearm' + s), _blen('hand' + s) * grip
    if hand is None:
        E, W = _two_bone(S, target, l1, l2 + lh, pole)
        fd = _sub(W, E); hd = fd
    else:
        hd = _norm(hand); W0 = _sub(target, _scale(hd, lh))
        E, W = _two_bone(S, W0, l1, l2, pole); fd = _sub(W, E)
    nb = lambda b: (near or {}).get(b + s)
    return {'upperarm' + s: point('upperarm' + s, _sub(E, S), near=nb('upperarm')),
            'forearm' + s: point('forearm' + s, fd, near=nb('forearm')), 'hand' + s: point('hand' + s, hd, near=nb('hand'))}


def stand_on(pose, anchor, side, target, pole, foot=None, near=None):
    """Bein so stellen, dass das Sprunggelenk (Ende des Schienbeins) bei target liegt, Knie Richtung pole; foot:
    Richtung des Fußes (Standard: flach nach vorn)."""
    s = side
    H = fk(pose, anchor)['thigh' + s][0]
    K, A = _two_bone(H, target, _blen('thigh' + s), _blen('shin' + s), pole)
    nb = lambda b: (near or {}).get(b + s)
    return {'thigh' + s: point('thigh' + s, _sub(K, H), near=nb('thigh')), 'shin' + s: point('shin' + s, _sub(A, K), near=nb('shin')),
            'foot' + s: point('foot' + s, foot or [0, -1, -0.15], near=nb('foot'))}


def both_reach(pose, anchor, target, pole, mirror=True, **kw):
    """reach für beide Arme; target und pole für links (x > 0), rechts gespiegelt."""
    out = dict(pose)
    out.update(reach(out, anchor, 'L', target, pole, **kw))
    t2 = [-target[0], target[1], target[2]]; p2 = [-pole[0], pole[1], pole[2]]
    kw2 = dict(kw)
    if kw.get('hand'): kw2['hand'] = [-kw['hand'][0], kw['hand'][1], kw['hand'][2]]
    out.update(reach(out, anchor, 'R', t2, p2, **kw2))
    return out


def both_stand(pose, anchor, target, pole, **kw):
    out = dict(pose)
    out.update(stand_on(out, anchor, 'L', target, pole, **kw))
    kw2 = dict(kw)
    if kw.get('foot'): kw2['foot'] = [-kw['foot'][0], kw['foot'][1], kw['foot'][2]]
    out.update(stand_on(out, anchor, 'R', [-target[0], target[1], target[2]], [-pole[0], pole[1], pole[2]], **kw2))
    return out


def grip_at(pose, anchor, side='L', grip=0.45):
    """Lage des Griffs einer Hand (zur Prüfung)."""
    r = fk(pose, anchor)[('hand' + side)]
    return [r[0][i] + (r[1][i] - r[0][i]) * grip for i in range(3)]


def chest_frame(pose, anchor):
    """Rahmen des Oberkörpers: Mitte zwischen den Schultergelenken, Richtungen zum Kopf (u), aus der Brust heraus (n)
    und zur linken Seite (x). Ziele für Hände lassen sich so unabhängig von Bank und Neigung angeben."""
    r = fk(pose, anchor)
    sl, sr = r['upperarmL'][0], r['upperarmR'][0]
    O = _scale(_add(sl, sr), 0.5)
    x = _norm(_sub(sl, sr))
    u = _norm(_sub(r['upperchest'][1], r['root'][0]))
    u = _norm(_sub(u, _scale(x, _dot(u, x))))
    n = _cross(x, u)  # vorn = −y bei aufrechtem Stand
    return O, u, n, x


def at(frame, front=0.0, up=0.0, side=0.0):
    """Punkt im Rahmen von chest_frame: front aus der Brust, up Richtung Kopf, side nach links (Meter)."""
    O, u, n, x = frame
    return _add(_add(_add(O, _scale(n, front)), _scale(u, up)), _scale(x, side))


def frame_dir(frame, front=0.0, up=0.0, side=0.0):
    O, u, n, x = frame
    return _add(_add(_scale(n, front), _scale(u, up)), _scale(x, side))


LEG_ANCHORS = ('ankles', 'toes', 'knees', 'thighL', 'thighR', 'shinL', 'shinR', 'footL', 'footR')


def feet_on_floor(pose, anchor, ankle=0.088, toe=0.045):
    """Hebt Füße, die unter den Boden reichen, über ein Strecken bzw. Beugen des Knies auf den Boden (Hüfte bleibt);
    für Bewegungen ohne Bodenkorrektur ("ground": "none", z. B. Bank, Maschine, Rolle). Sprunggelenk mindestens bei
    ankle, Zehengelenk bei toe (die Sohle liegt bis rund 4 cm unter dem Gelenk)."""
    if anchor and anchor[0] in LEG_ANCHORS:
        return pose
    out = dict(pose)
    for s in 'LR':
        r = fk(out, anchor)
        H, K, A, T = r['thigh' + s][0], r['shin' + s][0], r['shin' + s][1], r['foot' + s][1]
        lift = max(ankle - A[2], toe - T[2])
        if lift <= 0.002:
            continue
        pole = _sub(K, _scale(_add(H, A), 0.5))
        out.update(stand_on(out, anchor, s, [A[0], A[1], A[2] + lift], pole, foot=_sub(T, A), near=pose))
    return out


def hands_on_floor(pose, anchor, wrist=0.05, tip=0.025, elbow=0.06):
    """Wie feet_on_floor für die Arme: Hand bzw. Unterarm unter dem Boden wird auf den Boden gelegt (Schulter bleibt,
    Ellbogen nach oben ausweichend, Hand flach)."""
    if anchor and anchor[0] in ('hands', 'elbows', 'handL', 'handR', 'forearmL', 'forearmR', 'upperarmL', 'upperarmR'):
        return pose
    out = dict(pose)
    for s in 'LR':
        r = fk(out, anchor)
        S, E, W, T = r['upperarm' + s][0], r['forearm' + s][0], r['forearm' + s][1], r['hand' + s][1]
        if W[2] >= wrist - 0.002 and T[2] >= tip - 0.002 and E[2] >= elbow - 0.002:
            continue
        hd = _sub(T, W)
        if T[2] < tip:
            hd = [hd[0], hd[1], 0.0] if abs(hd[0]) + abs(hd[1]) > 1e-3 else [0, -1, 0]
        W2 = [W[0], W[1], max(W[2], wrist)]
        pole = _sub(E, _scale(_add(S, W2), 0.5)); pole = [pole[0], pole[1], abs(pole[2]) + 0.3]
        E2, W3 = _two_bone(S, W2, _blen('upperarm' + s), _blen('forearm' + s), pole)
        nb = lambda b: pose.get(b + s)
        out.update({'upperarm' + s: point('upperarm' + s, _sub(E2, S), near=nb('upperarm')),
                    'forearm' + s: point('forearm' + s, _sub(W3, E2), near=nb('forearm')),
                    'hand' + s: point('hand' + s, hd, near=nb('hand'))})
    return out


def _equivalents(n, v):
    """Gleichwertige Winkel eines Knochens (gleiche Drehung): ±360 je Achse und die zweite Euler-Lösung."""
    fx, fy, fz = (list(v) + [0.0, 0.0])[:3] if isinstance(v, (list, tuple)) else (v, 0.0, 0.0)
    sx, sy, sz = _signs(n)
    out = []
    for a, b, c in ((fx, fy, fz), (fx + 180 * sx, 180 * sy - fy, fz + 180 * sz)):
        for i in (-360, 0, 360):
            for j in (-360, 0, 360):
                for k in (-360, 0, 360):
                    out.append([a + i, b + j, c + k])
    return out


def _quat(R):
    t = R[0][0] + R[1][1] + R[2][2]
    if t > 0:
        S = _m.sqrt(t + 1.0) * 2
        q = [0.25 * S, (R[2][1] - R[1][2]) / S, (R[0][2] - R[2][0]) / S, (R[1][0] - R[0][1]) / S]
    elif R[0][0] > R[1][1] and R[0][0] > R[2][2]:
        S = _m.sqrt(1.0 + R[0][0] - R[1][1] - R[2][2]) * 2
        q = [(R[2][1] - R[1][2]) / S, 0.25 * S, (R[0][1] + R[1][0]) / S, (R[0][2] + R[2][0]) / S]
    elif R[1][1] > R[2][2]:
        S = _m.sqrt(1.0 + R[1][1] - R[0][0] - R[2][2]) * 2
        q = [(R[0][2] - R[2][0]) / S, (R[0][1] + R[1][0]) / S, 0.25 * S, (R[1][2] + R[2][1]) / S]
    else:
        S = _m.sqrt(1.0 + R[2][2] - R[0][0] - R[1][1]) * 2
        q = [(R[1][0] - R[0][1]) / S, (R[0][2] + R[2][0]) / S, (R[1][2] + R[2][1]) / S, 0.25 * S]
    return q


def _qangle(a, b):
    return 2 * _m.degrees(_m.acos(min(1.0, abs(sum(a[i] * b[i] for i in range(4))))))


def _detour(n, a, b):
    """Größte Abweichung (Grad) der Überblendung der Winkel a → b vom kürzesten Drehweg (bei 1/4, 1/2, 3/4)."""
    qa, qb = _quat(_matrix(n, a)), _quat(_matrix(n, b))
    if sum(qa[i] * qb[i] for i in range(4)) < 0:
        qb = [-x for x in qb]
    om = _m.acos(max(-1.0, min(1.0, sum(qa[i] * qb[i] for i in range(4)))))
    worst = 0.0
    for t in (0.25, 0.5, 0.75):
        if om < 1e-6:
            qs = qa
        else:
            wa, wb = _m.sin((1 - t) * om) / _m.sin(om), _m.sin(t * om) / _m.sin(om)
            qs = [wa * qa[i] + wb * qb[i] for i in range(4)]
        v = [a[i] + (b[i] - a[i]) * t for i in range(3)]
        worst = max(worst, _qangle(qs, _quat(_matrix(n, v))))
    return worst


def continuous(poses, seq):
    """Wählt je Knochen unter den gleichwertigen Darstellungen der Winkel die, deren Überblendung von der vorigen Pose im
    Ablauf dem kürzesten Drehweg folgt; sonst dreht ein Knochen über einen Umweg (z. B. Hand oder Bein einmal durch den
    Boden)."""
    order = []
    for s in seq:
        for k in [s[0]] + list(s[3] if len(s) > 3 else []) + [s[1]]:
            if k not in order:
                order.append(k)
    prev = {}
    for s in seq:
        keys = [s[0]] + list(s[3] if len(s) > 3 else []) + [s[1]]
        for a, b in zip(keys, keys[1:]):
            prev.setdefault(b, a)
    out = {k: dict(v) for k, v in poses.items()}
    for k in order:
        p = prev.get(k)
        if p is None or p == k or order.index(p) > order.index(k):
            continue
        for n in BONES:
            if n not in out[k] and n not in out[p]:
                continue
            ref = (list(out[p].get(n, 0.0)) + [0.0, 0.0])[:3] if isinstance(out[p].get(n, 0.0), (list, tuple)) else [out[p].get(n, 0.0), 0.0, 0.0]
            cur = out[k].get(n, 0.0)
            curl = (list(cur) + [0.0, 0.0])[:3] if isinstance(cur, (list, tuple)) else [cur, 0.0, 0.0]
            now = _detour(n, ref, curl)
            if now < 15:
                continue
            best = min(_equivalents(n, cur), key=lambda c: (round(_detour(n, ref, c)), sum(abs(c[i] - ref[i]) for i in range(3))))
            if _detour(n, ref, best) < now - 10:
                out[k][n] = [round(x, 2) for x in best]
    return out


def _lerp_pose(a, b, t):
    out = {}
    for k in set(a) | set(b):
        x, y = a.get(k, 0.0), b.get(k, 0.0)
        if isinstance(x, (list, tuple)) or isinstance(y, (list, tuple)):
            x = (list(x) if isinstance(x, (list, tuple)) else [x]) + [0.0, 0.0]
            y = (list(y) if isinstance(y, (list, tuple)) else [y]) + [0.0, 0.0]
            out[k] = [round(x[i] + (y[i] - x[i]) * t, 2) for i in range(3)]
        else:
            out[k] = round(x + (y - x) * t, 4)
    return out


def floor_vias(m, fix):
    """Ohne Bodenkorrektur: reicht ein Fuß oder eine Hand in der Überblendung zweier Posen unter den Boden, bekommt der
    Abschnitt eine Zwischenpose (Mitte der Überblendung, mit fix auf den Boden gestellt)."""
    def low(p):
        r = fk(p, m.get('anchor'))
        return min(min(r[n][1][2] for n in ('footL', 'footR', 'handL', 'handR')), min(r[n][1][2] for n in ('shinL', 'shinR')) - 0.04)
    poses, seq = dict(m['poses']), []
    for s in m['seq']:
        if len(s) > 3 or s[0] == s[1]:
            seq.append(s)
            continue
        a, b = poses[s[0]], poses[s[1]]
        if min(low(_lerp_pose(a, b, t)) for t in (0.25, 0.5, 0.75)) >= min(low(a), low(b), 0.02) - 0.005:
            seq.append(s)
            continue
        name = f'{s[0]}~{s[1]}'
        poses.setdefault(name, fix(_lerp_pose(a, b, 0.5)))
        seq.append([s[0], s[1], s[2], [name]])
    return {**m, 'poses': poses, 'seq': seq}
