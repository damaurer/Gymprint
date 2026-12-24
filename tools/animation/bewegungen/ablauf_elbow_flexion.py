"""Neubau nach den Bewegungsabläufen (Epic #1861), Muster elbow_flexion (Curls und Unterarme, ab #2802). Helfer
anderer Ablauf-Module kommen über _load (nur Funktionen und Konstanten, ohne deren Posen zu rechnen).

Grundbaustein ist curl_arm: Oberarm in einer Weltrichtung, Ellbogen um flex Grad gebeugt (Unterarm dreht in der
Ebene aus Oberarm und Beugerichtung), Hand in Verlängerung des Unterarms, Handfläche exakt über turn gestellt
(0 = Untergriff, Handfläche in Beugerichtung; 90 = Neutralgriff, Handfläche zum Körper; 180 = Obergriff).
Die Figur steht etwas höher als die Bezugsfigur (Hüftgelenke 94 statt 90 cm, Schultergelenke 145 statt 141 cm, Griff
mit hängendem Arm 84 statt 80 cm); Höhen der Beschreibung prüft SOLL deshalb mit 5 cm Toleranz.
"""
import math

import geraete as G
from ablauf_lib import ROOT0, dir_to, joint, turn_about
from bildausschnitt import bildausschnitt


def _load(module):
    """Nur Importe, Funktionen und Konstanten (Großbuchstaben) eines Ablauf-Moduls ausführen."""
    import ast
    import os
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), module + '.py')
    tree = ast.parse(open(path, encoding='utf-8').read())

    def plain(node):
        return not any(isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id.endswith('_poses')
                       for n in ast.walk(node))

    def const(t):
        names = t.elts if isinstance(t, ast.Tuple) else [t]
        return all(isinstance(e, ast.Name) and ((e.id.isupper() and not e.id.startswith('_')) or e.id == '_GR')
                   for e in names)
    ns = {'__name__': module + '_helpers', '__file__': path}
    for n in tree.body:
        if isinstance(n, (ast.Import, ast.ImportFrom, ast.FunctionDef)) or (
                isinstance(n, ast.Assign) and plain(n) and all(const(t) for t in n.targets)):
            try:
                exec(compile(ast.Module(body=[n], type_ignores=[]), path, 'exec'), ns)
            except NameError:
                pass
    return ns


CX = _load('ablauf_chest_fly')
CA = _load('ablauf_carry')
CF = _load('ablauf_core_flexion')
timed, seq_of = CF['timed'], CF['seq_of']

M = {}
SPEC = {}
SOLL = {}


def mv(slug, poses, spec, seq, cam, props=(), ground='none', soll=None):
    mid = 'a-' + slug[3:]
    M[mid] = dict(cam, anchor=ROOT0, ground=ground, hold='none', props=list(props), poses=poses, seq=seq,
                  slug=slug)
    SPEC[mid] = {'start': spec[0], 'pose': spec[1], 'ruhig': spec[2], 'boden': spec[3]}
    SOLL[mid] = soll or {}


def _closest(ref, v):
    """Gleiche Drehung wie v (Rz·Ry·Rx), Winkel so nah wie möglich an ref: (x, y, z) ≡ (x+180, 180−y, z+180) und
    jeder Winkel modulo 360."""
    def near(a, r):
        return a + 360.0 * round((r - a) / 360.0)
    best = None
    for c in (v, [v[0] + 180.0, 180.0 - v[1], v[2] + 180.0]):
        w = [round(near(c[i], ref[i]), 2) for i in range(3)]
        d = max(abs(w[i] - ref[i]) for i in range(3))
        if best is None or d < best[0]:
            best = (d, w)
    return best[1]


def unwrap(poses, seq):
    """Der Renderer blendet die Winkel linear über; springt eine Darstellung zwischen zwei Posen (gleiche Drehung,
    andere Winkel), dreht sich der Knochen unterwegs. Darum entlang der Folge je Pose die Darstellung wählen, die der
    vorigen am nächsten liegt."""
    out = {k: dict(v) for k, v in poses.items()}
    done = {seq[0][0]}
    for a, b, *_ in seq:
        if b in done:
            continue
        done.add(b)
        for k, v in out[b].items():
            r = out[a].get(k)
            if isinstance(v, list) and len(v) == 3 and isinstance(r, list) and len(r) == 3:
                out[b][k] = _closest(r, v)
    return out


# ---------- Vektoren ----------
def _n(v):
    n = math.sqrt(sum(c * c for c in v))
    return [c / n for c in v]


def _cross(a, b):
    return [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]


def _dot(a, b):
    return sum(a[i] * b[i] for i in range(3))


def _ang(a, b):
    return math.degrees(math.atan2(_dot(_cross(a, b), _cross(a, b)) ** 0.5, _dot(a, b)))


# ---------- Hand ----------
def _hand_cols(p, sd):
    from lib import _matrix, _skeleton
    sk = _skeleton()['hand' + sd]
    R = _matrix('hand' + sd, p.get('hand' + sd, 0.0))
    return [[sum(R[i][k] * sk['m'][k][c] for k in range(3)) for i in range(3)] for c in range(3)]


def palm(p, sd):
    """Weltrichtung, in die die Handfläche zeigt (Spalte 2 der Hand ist der Handrücken; in Ruhe zeigt die Handfläche
    nach vorn, Daumen außen)."""
    return [-x for x in _hand_cols(p, sd)[2]]


def grip_axis(p, sd):
    """Weltrichtung der Griffachse in der Faust, vom Zeigefinger zum kleinen Finger."""
    c = _hand_cols(p, sd)[0]
    return c if sd == 'R' else [-x for x in c]


def set_palm(p, sd, want):
    """Unterarm und Hand um die Unterarmachse drehen, bis die Handfläche (senkrecht zum Unterarm) in Richtung want
    zeigt."""
    e, w = joint(p, 'forearm' + sd), joint(p, 'hand' + sd)
    f = _n([w[i] - e[i] for i in range(3)])
    cur = palm(p, sd)
    a = _n([want[i] - _dot(want, f) * f[i] for i in range(3)])
    c = _n([cur[i] - _dot(cur, f) * f[i] for i in range(3)])
    deg = math.degrees(math.atan2(_dot(_cross(c, a), f), _dot(c, a)))
    return forearm_like_hand(turn_about(p, ['forearm' + sd, 'hand' + sd], f, deg), sd)


def _medial(sd, f, sup):
    """Richtung zum Körper hin, senkrecht zu Unterarm f und Untergriff-Handfläche sup (rechts +x beim Stand)."""
    c = _cross(f, sup)
    return [-x for x in c] if sd == 'R' else c


def curl_arm(p, sd, flex, turn=0.0, upper=None, bend=None, fwd=0.0, out=0.0, wrist=0.0, axis=None):
    """Arm sd: Oberarm in Weltrichtung upper (Standard senkrecht nach unten, um fwd Grad nach vorn und out Grad nach
    außen geschwenkt), Ellbogen um flex Grad in Richtung bend gebeugt (Standard vorn); Handfläche über turn
    (0 Untergriff, 90 neutral, 180 Obergriff); wrist beugt das Handgelenk zur Handfläche hin (negativ: streckt).
    axis: Weltrichtung einer Stange; dann liegt die Griffachse genau entlang axis (Untergriff bei turn < 90, sonst
    Obergriff)."""
    sx = 1 if sd == 'L' else -1
    if upper is None:
        a, o = math.radians(fwd), math.radians(out)
        upper = [sx * math.sin(o), -math.sin(a) * math.cos(o), -math.cos(a) * math.cos(o)]
    u = _n(upper)
    b = [0.0, -1.0, 0.0] if bend is None else bend
    b = _n([b[i] - _dot(b, u) * u[i] for i in range(3)])
    c, s_ = math.cos(math.radians(flex)), math.sin(math.radians(flex))
    f = [c * u[i] + s_ * b[i] for i in range(3)]
    sup = [c * b[i] - s_ * u[i] for i in range(3)]
    m = _medial(sd, f, sup)
    t = math.radians(turn)
    want = [math.cos(t) * sup[i] + math.sin(t) * m[i] for i in range(3)]
    if axis is not None:
        c_ = _cross(f, axis)
        want = c_ if _dot(c_, want) >= 0 else [-x for x in c_]
    q = dict(p, **{'upperarm' + sd: dir_to('upperarm' + sd, u), 'forearm' + sd: dir_to('forearm' + sd, f),
                   'hand' + sd: dir_to('hand' + sd, f)})
    q = set_palm(q, sd, want)
    if wrist:
        q = bend_wrist(q, sd, wrist)
    return q


def _rot_between(a, b):
    """Kleinste Drehung (Matrix) von Richtung a nach b."""
    a, b = _n(a), _n(b)
    v, c = _cross(a, b), _dot(a, b)
    if c < -0.999999:
        raise ValueError('entgegengesetzt')
    K = [[0.0, -v[2], v[1]], [v[2], 0.0, -v[0]], [-v[1], v[0], 0.0]]
    K2 = [[sum(K[i][k] * K[k][j] for k in range(3)) for j in range(3)] for i in range(3)]
    return [[(1.0 if i == j else 0.0) + K[i][j] + K2[i][j] / (1.0 + c) for j in range(3)] for i in range(3)]


def forearm_like_hand(p, sd):
    """Unterarm in derselben Drehlage wie die Hand (wie in der Ruhelage zueinander), nur auf seine Richtung gebracht.
    dir_to wählt die Drehung um die Längsachse bei fast entgegengesetzter Richtung sprunghaft; ohne diesen Abgleich
    verdreht sich der Unterarm zwischen zwei Posen gegen die Hand (bis 140° in vier Bildern)."""
    from lib import _matrix, _skeleton, _angles
    e, w = joint(p, 'forearm' + sd), joint(p, 'hand' + sd)
    f = [w[i] - e[i] for i in range(3)]
    Rh = _matrix('hand' + sd, p['hand' + sd])
    m = _skeleton()['forearm' + sd]['m']
    d0 = [sum(Rh[i][k] * m[k][1] for k in range(3)) for i in range(3)]
    Q = _rot_between(d0, f)
    Rf = [[sum(Q[i][k] * Rh[k][j] for k in range(3)) for j in range(3)] for i in range(3)]
    q = dict(p, **{'forearm' + sd: _angles('forearm' + sd, Rf)})
    return q


def bend_wrist(p, sd, deg):
    """Handgelenk um deg Grad zur Handfläche hin beugen (negativ: zum Handrücken strecken)."""
    e, w = joint(p, 'forearm' + sd), joint(p, 'hand' + sd)
    f = _n([w[i] - e[i] for i in range(3)])
    pl = palm(p, sd)
    ax = _cross(f, pl)                 # Drehung um ax mit positivem Winkel führt f zur Handfläche
    return turn_about(p, ['hand' + sd], ax, deg)


def grip(p, sd):
    """Griffmitte der Hand (Welt)."""
    import messung
    g = messung.punkte(p, ROOT0)[0]['griff' + sd]
    return [g[0] / 100, -g[1] / 100, g[2] / 100]


# ---------- Stand ----------
EF_FEET = {'L': (0.125, 0.0), 'R': (-0.125, 0.0)}      # Fersen 25 cm
STAND_DZ = 4                   # cm, um so viel steht die Figur höher als die Bezugsfigur (SOLL: Beschreibung + STAND_DZ)


def ef_stand(knee=5.0, lean=0.0, feet=EF_FEET):
    return CX['stand'](lean, feet, knee)


# ---------- Geräte ----------
def dumbbell(sd, kg=12.5, color='#24272F'):
    """Kurzhantel in der Faust (Maße Geräteblatt Kurzhantel), geht starr mit der Hand."""
    total, head, r_head, r_grip = {5: (0.28, 0.065, 0.0425, 0.016), 8: (0.31, 0.08, 0.048, 0.016), 10: (0.33, 0.09, 0.0525, 0.0165),
                                   12: (0.34, 0.098, 0.054, 0.0165), 12.5: (0.34, 0.10, 0.055, 0.0165), 14: (0.35, 0.105, 0.0575, 0.0168),
                                   20: (0.38, 0.12, 0.065, 0.017)}[kg]
    from ablauf_lib import on
    from lib import _skeleton
    sk = _skeleton()['hand' + sd]
    h = [sk['m'][i][3] for i in range(3)]
    g = [h[i] + 0.45 * (sk['tail'][i] - h[i]) for i in range(3)]
    ax = [sk['m'][i][0] for i in range(3)]                             # Griffachse: Zeigefinger zu kleinem Finger

    def at(d):
        return on('hand' + sd, [g[i] + d * ax[i] for i in range(3)])
    a = total / 2
    return [G.rohr(at(-a + head), at(a - head), r_grip, '#8A8F99', 1.0),
            G.rohr(at(-a), at(-a + head), r_head, color), G.rohr(at(a - head), at(a), r_head, color)]


# ---------- Zeitverlauf ----------
def track(at, start, segs, step=4):
    """Posen entlang eines Verlaufs: start = (Name, Wert), segs = [(Name, Bilder, Wert)]; Werte sind Zahlen oder
    Tupel (je Arm), dazwischen Kosinus-Übergang mit Zwischenposen alle step Bilder. Endet der letzte Abschnitt beim
    Startwert, schließt die Schleife dort. Gibt (Posen, Folge) zurück."""
    def mix(a, b, t):
        if isinstance(a, tuple):
            return tuple(round(a[i] + (b[i] - a[i]) * t, 4) for i in range(len(a)))
        return round(a + (b - a) * t, 4)
    name0, v0 = start
    keys = [(0, name0, at(v0))]
    f, v = 0, v0
    for i, (name, n, w) in enumerate(segs):
        if w != v:
            k = max(1, round(n / step))
            for j in range(1, k):
                t = 0.5 - 0.5 * math.cos(math.pi * j / k)
                keys.append((f + round(n * j / k), '%s_%d' % (name, j), at(mix(v, w, t))))   # '_': nie gleich einem Haltenamen wie O2
        f += n
        last = i == len(segs) - 1
        if not (last and w == v0):
            keys.append((f, name, at(w)))
        v = w
    return timed(keys, f)


def cam_front_right(deg=30, z=1.20, dist=3.4, target=(0.0, -0.05, 1.10), lens=35):
    """Kamera vorn rechts (deg Grad aus der Blickrichtung nach rechts), Höhe z."""
    a = math.radians(deg)
    return {'cam': [round(-dist * math.sin(a), 3), round(-dist * math.cos(a), 3), z], 'target': list(target),
            'lens': lens}


# ---------- #2802 Hammer Curls im Wechsel ----------
# Stand, Fersen 25 cm, Knie 5°; Neutralgriff (Daumen oben), Hantelachsen nach vorn; Oberarme senkrecht und ruhig.
# Je Seite: Ellbogen 0 → 135° (0,8 s), oben 1 s halten, senken (1,0 s); dann links.
HC_FLEX = 135.0


def hc_pose(er, el, knee=5.0):
    p = ef_stand(knee)
    p = curl_arm(p, 'R', HC_FLEX * er, 90.0)
    return curl_arm(p, 'L', HC_FLEX * el, 90.0)


_AHC, _AHC_SEQ = track(lambda v: hc_pose(*v), ('A', (0.0, 0.0)),
                       [('RO', 19, (1.0, 0.0)), ('RO2', 24, (1.0, 0.0)), ('M', 24, (0.0, 0.0)),
                        ('LO', 19, (0.0, 1.0)), ('LO2', 24, (0.0, 1.0)), ('A', 24, (0.0, 0.0))])
mv('ex-alternate-hammer-curl', _AHC,
   ('Stand, Fersen 25 cm, Knie locker; zwei Kurzhanteln 14 kg im Neutralgriff (Handflächen zum Körper, Daumen oben), '
    'Arme hängen, Hanteln neben den Oberschenkeln, Achsen zeigen nach vorn.',
    {'RO': 'Rechts: Ellbogen beugt auf 135°, die Hantel steigt im Halbkreis um den Ellbogen vor die Schulter '
           '(138 cm), Daumen oben; 1 s halten.',
     'M': 'Rechte Hantel zurück, Arm gestreckt.',
     'LO': 'Links genauso.'},
    'Oberarme senkrecht, Handgelenke, Rumpf.',
    'Füße flach am Boden.'),
   seq_of(_AHC_SEQ), cam_front_right(0),
   props=dumbbell('L', 14) + dumbbell('R', 14),
   soll={'A': {'ellbogenR': (0, 3), 'ellbogenL': (0, 3), 'griffR': {'xyz': (None, None, 80), 'tol': 5}},
         'RO': {'ellbogenR': HC_FLEX, 'ellbogenL': (0, 3), 'griffR': {'xyz': (None, None, 138), 'tol': 5}},
         'LO': {'ellbogenL': HC_FLEX, 'ellbogenR': (0, 3)}})


# ---------- Kurzhantelcurl auf der Schrägbank 45° (#2803 und ex-incline-dumbbell-curl) ----------
# Hantelbank Lehne 45°, Sitz 15° (Drehpunkt 44 cm); Gesäß in der Ecke, Rücken und Hinterkopf an der Lehne, Füße flach.
# Arme hängen senkrecht hinter der Rumpflinie, Untergriff (Handflächen nach vorn); Ellbogen 0 → 135°, Oberarme
# bleiben senkrecht.
IB_PIVOT = (0.0, 0.44)
IB_FLEX = 135.0


def ib_base():
    return CX['lying'](45, IB_PIVOT, feet_x=0.22)


def ib_pose(er, el, flex=IB_FLEX, turn=0.0):
    p = ib_base()
    p = curl_arm(p, 'R', flex * er, turn)
    return curl_arm(p, 'L', flex * el, turn)


def ib_props(kg=10):
    return G.hantelbank(45, 15, IB_PIVOT) + dumbbell('L', kg) + dumbbell('R', kg)


IB_CAM = {'cam': [-3.4, -0.10, 0.90], 'target': [0.0, 0.10, 0.70], 'lens': 35}            # Profil von rechts

# ---------- #2803 Kurzhantelcurl auf der Schrägbank im Wechsel ----------
_AIB, _AIB_SEQ = track(lambda v: ib_pose(*v), ('A', (0.0, 0.0)),
                       [('RO', 24, (1.0, 0.0)), ('RO2', 7, (1.0, 0.0)), ('M', 41, (0.0, 0.0)),
                        ('LO', 24, (0.0, 1.0)), ('LO2', 7, (0.0, 1.0)), ('A', 41, (0.0, 0.0))])
mv('ex-alternate-incline-dumbbell-curl', _AIB,
   ('Hantelbank Lehne 45°, Sitz 15°: Gesäß in der Ecke, Rücken und Hinterkopf an der Lehne, Füße flach; zwei '
    'Kurzhanteln 10 kg im Untergriff (Handflächen nach vorn), Arme hängen senkrecht.',
    {'RO': 'Rechts: Ellbogen beugt auf 135°, die Hantel steigt im Halbkreis um den Ellbogen vor die Schulter; kurz '
           'halten.',
     'M': 'Rechte Hantel bis zur vollen Streckung zurück.',
     'LO': 'Links genauso.'},
    'Schultern an der Lehne, Oberarme senkrecht.',
    'Gesäß im Sitz, Rücken an der Lehne, Füße am Boden.'),
   seq_of(_AIB_SEQ), IB_CAM, props=ib_props(),
   soll={'A': {'ellbogenR': (0, 3), 'ellbogenL': (0, 3), 'rumpf': (-45, 3), 'schulterR': {'xyz': (None, None, 93), 'tol': 5},
               'griffR': {'xyz': (None, None, 31), 'tol': 5}},
         'RO': {'ellbogenR': IB_FLEX, 'ellbogenL': (0, 3), 'griffR': {'xyz': (None, None, 87), 'tol': 5}},
         'LO': {'ellbogenL': IB_FLEX, 'ellbogenR': (0, 3)}})


# ---------- Bizepscurl stehend (ex-curl, ex-standing-bicep-curl, Wechselformen) ----------
# Stand, Fersen 25 cm, Knie 5°; Arme hängen, Hanteln neben den Oberschenkeln. Ellbogen 0 → 140°, Hanteln im
# Halbkreis vor die Schultern (Radius 33 cm); Oberarm schwenkt dabei bis 10° nach vorn (Ellbogen 5 cm vor).
# turn0 → turn1: Handstellung unten → oben, gewechselt in den ersten 60° (ex-curl: neutral → Untergriff).
SC_FLEX = 140.0
SC_FWD = 10.0


SC_OUT = 12.0                  # Untergriff unten: Arm 12° abgespreizt, sonst steckt der innere Hantelkopf im Oberschenkel


def sc_arm(p, sd, v, flex=SC_FLEX, turn0=0.0, turn1=0.0, fwd=SC_FWD, out=None, **kw):
    f = flex * v
    t = turn0 + (turn1 - turn0) * min(1.0, f / 60.0)
    if out is None:                # Abspreizen nur, solange die Handfläche nach vorn zeigt und die Hantel unten ist
        out = SC_OUT * math.cos(math.radians(t)) ** 2 * max(0.0, 1 - f / 60.0) if t < 90 else 0.0
    return curl_arm(p, sd, f, t, fwd=fwd * v, out=out, **kw)


def sc_pose(vr, vl, knee=5.0, **kw):
    p = ef_stand(knee)
    p = sc_arm(p, 'R', vr, **kw)
    return sc_arm(p, 'L', vl, **kw)


def sc_soll(flex=SC_FLEX, top=140, sides='RL', low=80):
    """Messwerte: unten gestreckt (Griff low), oben flex und Griff top (Höhe ±5 cm, Modell steht 4 cm höher)."""
    a = {'ellbogen' + s: (0, 3) for s in 'RL'}
    a['griffR'] = {'xyz': (None, None, low), 'tol': 5}
    return a, {'ellbogen' + s: flex for s in sides} | {'griff' + sides[0]: {'xyz': (None, None, top), 'tol': 5}}


# ---------- #2804 Bizepscurls im Wechsel ----------
_ABC, _ABC_SEQ = track(lambda v: sc_pose(*v), ('A', (0.0, 0.0)),
                       [('RO', 24, (1.0, 0.0)), ('RO2', 7, (1.0, 0.0)), ('M', 29, (0.0, 0.0)),
                        ('LO', 24, (0.0, 1.0)), ('LO2', 7, (0.0, 1.0)), ('A', 29, (0.0, 0.0))])
_s0, _s1 = sc_soll(sides='R')
mv('ex-alternating-bicep-curls', _ABC,
   ('Stand, Fersen 25 cm, Knie locker; zwei Kurzhanteln 12,5 kg im Untergriff (Handflächen nach vorn), Arme hängen '
    '12° abgespreizt, die Hanteln frei neben den Oberschenkeln; Ellbogen nah an den Rippen.',
    {'RO': 'Rechts: Ellbogen beugt auf 140°, die Hantel steigt im Halbkreis um den Ellbogen vor die Schulter (140 cm); '
           'der Ellbogen wandert 5 cm nach vorn; kurz halten.',
     'M': 'Rechte Hantel bis zur vollen Streckung zurück.',
     'LO': 'Links genauso.'},
    'Oberarme, Rumpf, Knie.',
    'Füße flach am Boden.'),
   seq_of(_ABC_SEQ), cam_front_right(30), props=dumbbell('L') + dumbbell('R'),
   soll={'A': _s0, 'RO': _s1 | {'ellbogenL': (0, 3)}, 'LO': {'ellbogenL': SC_FLEX, 'ellbogenR': (0, 3)}})


# ---------- #2805 Hammercurls abwechselnd (Knie 10°) ----------
_ADH, _ADH_SEQ = track(lambda v: hc_pose(*v, knee=10.0), ('A', (0.0, 0.0)),
                       [('RO', 24, (1.0, 0.0)), ('RO2', 7, (1.0, 0.0)), ('M', 29, (0.0, 0.0)),
                        ('LO', 24, (0.0, 1.0)), ('LO2', 7, (0.0, 1.0)), ('A', 29, (0.0, 0.0))])
mv('ex-alternating-dumbbell-hammer-curl', _ADH,
   ('Stand, Fersen 25 cm, Knie 10°; zwei Kurzhanteln 14 kg im Neutralgriff (Daumen oben), Arme hängen, Hanteln neben '
    'den Oberschenkeln, Achsen nach vorn.',
    {'RO': 'Rechts: Ellbogen beugt auf 135°, die Hantel steigt ohne Drehen vor die Schulter (136 cm); kurz halten.',
     'M': 'Rechte Hantel zurück, Arm gestreckt.',
     'LO': 'Links genauso.'},
    'Oberarme senkrecht, Handgelenke, Knie 10°.',
    'Füße flach am Boden.'),
   seq_of(_ADH_SEQ), cam_front_right(0), props=dumbbell('L', 14) + dumbbell('R', 14),
   soll={'A': {'ellbogenR': (0, 3), 'knieR': 10, 'griffR': {'xyz': (None, None, 78), 'tol': 6}},
         'RO': {'ellbogenR': HC_FLEX, 'ellbogenL': (0, 3), 'griffR': {'xyz': (None, None, 136), 'tol': 5}},
         'LO': {'ellbogenL': HC_FLEX, 'ellbogenR': (0, 3)}})


# ---------- Stangen ----------
def bar_arms(p, flex, half, turn=0.0, fwd=0.0, pt='BB', axis=(1.0, 0.0, 0.0), out=None, bend=(0.0, -1.0, 0.0), **kw):
    """Beide Hände an einer starren Stange: Griffmitten bei x = ±half. Der Oberarm ist so weit abgespreizt, dass die
    gestreckten Arme die Griffbreite erreichen (out, sonst gerechnet); beim Beugen schwenkt die Beugerichtung um so viel
    nach außen, dass die Griffbreite gleich bleibt. Griffachse entlang axis; Stangenmitte als Pose-Punkt pt."""
    for sd, sx in (('R', -1), ('L', 1)):
        S = joint(p, 'upperarm' + sd)
        o = math.degrees(math.asin(max(-1.0, min(1.0, (half - abs(S[0])) / CA['_arm_len'](sd))))) if out is None else out

        def arm(beta):
            c, s_ = math.cos(math.radians(beta)), math.sin(math.radians(beta))
            bd = [sx * s_ * abs(bend[1]) + c * bend[0], c * bend[1], c * bend[2]]
            return curl_arm(p, sd, flex, turn, fwd=fwd, out=o, bend=bd, axis=axis, **kw)
        if flex < 1e-3:
            p = arm(0.0)
            continue
        lo, hi = -70.0, 70.0
        for _ in range(32):
            m = (lo + hi) / 2
            if sx * grip(arm(m), sd)[0] < half:
                lo = m
            else:
                hi = m
        p = arm((lo + hi) / 2)
    gl, gr = grip(p, 'L'), grip(p, 'R')
    return dict(p, **{pt + 'x': 0.0, pt + 'y': round((gl[1] + gr[1]) / 2, 4), pt + 'z': round((gl[2] + gr[2]) / 2, 4)})


PLATE_10 = (0.165, 0.025, '#2E8B57')         # Stahlscheibe 10 kg, Ø 33 cm, grün
PLATE_5 = (0.115, 0.02, '#24272F')


def barbell(plate=PLATE_10, pt='BB'):
    return G.langhantel(pt, scheibe=plate)


# ---------- Spider Curl: Bauchlage auf der Schrägbank 45° ----------
# Hantelbank umgedreht (Lehne steigt nach vorn, wie Rudern brustgestützt #2606), Brust auf dem Rückenpolster,
# Schultergelenke 115 cm vor der Oberkante (SP_S entlang der Lehne), Füße hinter der Bank am Boden, Knie 20°.
# Arme hängen senkrecht; Beugen bis die Stange 20 cm vor den Schultern ist (Ellbogen SP_FLEX).
HP = _load('ablauf_horizontal_pull')
SP_S = 1.01
SP_ANK = 0.10


def sp_body(sh_s=None, ank=None):
    from ablauf_lib import ankle_to, body
    deg = 45
    a = math.radians(deg)
    lean = 90.0 - deg
    p0 = body((0.0, 0.0, 1.0), lean, head=lean - 25)
    S0, H0 = joint(p0, 'upperarmR'), (0.0, 0.0, 1.0)
    u = (math.cos(a), math.sin(a))
    along = (-(S0[1] - H0[1])) * u[0] + (S0[2] - H0[2]) * u[1]
    py, pz = HP['ics_pad'](deg, (SP_S if sh_s is None else sh_s) - along)
    hip = (0.0, py + HP['ICS_D'] * math.sin(a), pz + HP['ICS_D'] * math.cos(a))
    p = body(hip, lean, head=lean - 25)
    ay = hip[1] + (SP_ANK if ank is None else ank)
    for sd, sx in (('R', -1), ('L', 1)):
        p = ankle_to(p, sd, [sx * HP['ICS_FOOT_X'], ay, 0.088], pole=(sx * 0.3, -1.0, 0.0))
        p['foot' + sd] = dir_to('foot' + sd, [sx * 0.1, -0.99, -0.12])
    return p


def sp_props():
    return [HP['_spiegel'](o) for o in G.hantelbank(45, 0.0, (-HP['ICS_PIVOT_Y'], 0.44))]


SP_CAM = cam_front_right(60, 1.00, target=(0.0, -0.30, 0.85))     # im Profil verdecken die Scheiben das Gesicht


# ---------- #2806 Langhantelcurl liegend auf der Schrägbank (Spider mit gerader Stange) ----------
SP_FLEX = 130.0


def spb_pose(v, half=0.24, flex=SP_FLEX):
    return bar_arms(sp_body(), flex * v, half, 0.0)


_SPB, _SPB_SEQ = track(spb_pose, ('A', 0.0), [('O', 24, 1.0), ('O2', 7, 1.0), ('A', 51, 0.0)])
mv('ex-barbell-curls-lying-against-an-incline', _SPB,
   ('Hantelbank umgedreht, Lehne 45°: Brust auf dem Polster, Schultergelenke knapp vor der Oberkante (124 cm), '
    'Beine fast gestreckt, Füße hinter der Bank am Boden; Langhantel im Untergriff, Handmitten 48 cm, Arme hängen '
    'senkrecht.',
    {'O': 'Ellbogen beugt auf 130°, die Stange steigt im Bogen nach vorn oben vor die Schultern; kurz halten.',
     'A': 'Langsam senken bis zur vollen Streckung.'},
    'Oberarme senkrecht, Brust auf dem Polster.',
    'Brust auf dem Polster, Füße am Boden.'),
   seq_of(_SPB_SEQ), SP_CAM, props=sp_props() + barbell(PLATE_5),
   soll={'A': {'ellbogenR': (0, 3), 'ellbogenL': (0, 3), 'schulterR': (None, None, 124), 'griffR': (None, None, 64)},
         'O': {'ellbogenR': SP_FLEX, 'ellbogenL': SP_FLEX, 'griffR': (None, None, 116)}})


# ---------- Arm zu einem Handgelenkpunkt ----------
def arm_wrist(p, sd, W, pole, palm_want, wrist=0.0):
    """Arm mit Handgelenk bei W (Welt), Ellbogen Richtung pole, Hand in Verlängerung des Unterarms, Handfläche Richtung
    palm_want (senkrecht zum Unterarm gestellt), dann Handgelenk um wrist Grad zur Handfläche gebeugt."""
    from lib import _blen, _two_bone
    S = joint(p, 'upperarm' + sd)
    E, W2 = _two_bone(S, list(W), _blen('upperarm' + sd), _blen('forearm' + sd), list(pole))
    fd = [W2[i] - E[i] for i in range(3)]
    q = dict(p, **{'upperarm' + sd: dir_to('upperarm' + sd, [E[i] - S[i] for i in range(3)]),
                   'forearm' + sd: dir_to('forearm' + sd, fd), 'hand' + sd: dir_to('hand' + sd, fd)})
    q = set_palm(q, sd, palm_want)
    return bend_wrist(q, sd, wrist) if wrist else q


# ---------- Sitz am Ende einer Flachbank ----------
def bench_sit(lean, hip_z=0.53, feet_x=0.17, ank_y=-0.46, head=None):
    """Sitz auf der Flachbank (44 cm) quer zum Ende: Hüftgelenke hip_z, Oberkörper lean nach vorn, Füße flach
    ank_y vor den Hüftgelenken, feet_x seitlich."""
    from ablauf_lib import ankle_to, body
    p = body((0.0, 0.0, hip_z), lean, head=lean if head is None else head)
    for sd, sx in (('R', -1), ('L', 1)):
        p = ankle_to(p, sd, [sx * feet_x, ank_y, 0.088], pole=(sx * 0.15, -1.0, 0.3))
        p['foot' + sd] = dir_to('foot' + sd, [0.0, -math.cos(math.radians(8.5)), -math.sin(math.radians(8.5))])
    return p


# ---------- Handgelenkcurls sitzend mit Langhantel (#2807, #2808 und weitere) ----------
# Sitz am Bankende, Füße 34 cm auseinander, Oberschenkel fast waagerecht; Unterarme liegen der Länge nach auf den
# Oberschenkeln, Handgelenke 3 cm vor den Knien auf der Oberseite der Oberschenkel (7 cm über der Achse). Damit die
# Ellbogen auf den Oberschenkeln liegen, ist der Oberkörper WC_LEAN vorgeneigt (bei 30° schweben sie 8 cm darüber).
WC_LEAN = 46.0
WC_UP = 0.07


def wc_body(lean=WC_LEAN):
    return bench_sit(lean)


def wc_wrist(p, sd, ahead=0.03, half=0.20):
    """Handgelenk ahead vor dem Knie auf der Oberseite des Oberschenkels, seitlich bei half (Griffbreite)."""
    K, H = joint(p, 'shin' + sd), joint(p, 'thigh' + sd)
    d = _n([K[i] - H[i] for i in range(3)])
    w = [K[i] + ahead * d[i] + (WC_UP if i == 2 else 0.0) for i in range(3)]
    return [(1 if sd == 'L' else -1) * half, w[1], w[2]]


def wc_pose(w, palm_up=True, body=None, pt='BB'):
    """w: Handgelenk zur Handfläche gebeugt (Grad), negativ gestreckt; palm_up Untergriff, sonst Obergriff."""
    p = wc_body() if body is None else body
    want = [0.0, 0.0, 1.0 if palm_up else -1.0]
    for sd in 'RL':
        p = arm_wrist(p, sd, wc_wrist(p, sd), [0.0, 0.4, -1.0], want, round(w, 3))
    if pt:
        gl, gr = grip(p, 'L'), grip(p, 'R')
        p = dict(p, **{pt + 'x': 0.0, pt + 'y': round((gl[1] + gr[1]) / 2, 4), pt + 'z': round((gl[2] + gr[2]) / 2, 4)})
    return p


def wc_props(plate=None):
    return G.flachbank(0.0, 0.50, laengs='y') + G.langhantel('BB', scheibe=plate)


WC_CAM = cam_front_right(40, 0.80, dist=2.6, target=(0.0, -0.40, 0.55))    # seitlich würde die Stange auf die Kamera zeigen

# ---------- #2807 Reverse-Handgelenkcurl mit Langhantel ----------
_BRW, _BRW_SEQ = track(lambda v: wc_pose(v, palm_up=False), ('A', 0.0),
                       [('D', 24, 60.0), ('U', 24, -50.0), ('U2', 10, -50.0), ('A', 14, 0.0)])
mv('ex-barbell-reverse-wrist-curl', _BRW,
   ('Sitz am Ende einer Flachbank, Füße 34 cm auseinander, Oberschenkel fast waagerecht; Oberkörper 46° vor; Unterarme '
    'liegen der Länge nach auf den Oberschenkeln, Handgelenke 3 cm vor den Knien; Langhantel 15 kg im Obergriff, '
    'Hände 40 cm.',
    {'D': 'Handgelenke beugen nach unten (60°), die Stange sinkt vor den Knien.',
     'U': 'Handgelenke strecken bis 50° nach oben, Handrücken zum Rumpf; kurz halten.',
     'A': 'Zurück in die gerade Stellung.'},
    'Unterarme auf den Oberschenkeln, Ellbogen, Rumpf.',
    'Gesäß auf der Bank, Füße flach am Boden.'),
   seq_of(_BRW_SEQ), WC_CAM, props=wc_props(),
   soll={'A': {'griffR': (None, None, 55)}, 'D': {'griffR': (None, None, 48)}, 'U': {'griffR': (None, None, 61)}})

# ---------- #2808 Handgelenkcurl mit Langhantel ----------
_BWC, _BWC_SEQ = track(lambda v: wc_pose(v, palm_up=True), ('A', 0.0),
                       [('D', 24, -60.0), ('U', 24, 70.0), ('U2', 10, 70.0), ('A', 14, 0.0)])
mv('ex-barbell-wrist-curl', _BWC,
   ('Sitz am Ende einer Flachbank, Füße 34 cm auseinander, Oberschenkel fast waagerecht; Oberkörper 46° vor; Unterarme '
    'liegen der Länge nach auf den Oberschenkeln, Handgelenke 3 cm vor den Knien; Langhantel 20 kg im Untergriff, '
    'Hände 40 cm über den Knien.',
    {'D': 'Handgelenke strecken nach unten (60°), die Stange sinkt 8 cm unter Kniehöhe.',
     'U': 'Handgelenke beugen bis 70° nach oben, Handflächen zum Rumpf; kurz halten.',
     'A': 'Zurück in die Mitte.'},
    'Unterarme auf den Oberschenkeln, Ellbogen, Rumpf.',
    'Gesäß auf der Bank, Füße flach am Boden.'),
   seq_of(_BWC_SEQ), WC_CAM, props=wc_props(),
   soll={'A': {'griffR': (None, None, 55)}, 'D': {'griffR': (None, None, 47)}, 'U': {'griffR': (None, None, 62)}})


# ---------- Langhantelcurl stehend (#2809, #2810) ----------
# Stand, Fersen 25 cm, Knie 5°; Untergriff, Handmitten 48 cm; Stange vor den Oberschenkeln: die Oberarme stehen 8°
# vor der Senkrechten (Ellbogen 4 cm vor den Rippen), sonst läge die Stange im Oberschenkel. Ellbogen 0 → 140°, die
# Stange steigt im Bogen vor das Schlüsselbein; Oberarme bleiben ruhig (bis 10° vor).
BC_HALF = 0.24
BC_FLEX = 140.0


def bc_pose(v, half=BC_HALF, flex=BC_FLEX, fwd0=8.0, fwd1=10.0, turn=0.0, knee=5.0, **kw):
    return bar_arms(ef_stand(knee), flex * v, half, turn, fwd=fwd0 + (fwd1 - fwd0) * v, **kw)


BC_CAM = cam_front_right(35)          # im Profil verdecken die Scheiben Arme und Gesicht
BC_TEXT = ('Stand, Fersen 25 cm, Knie locker; Langhantel 30 kg (zwei 5-kg-Scheiben) im Untergriff, Handmitten 48 cm; '
           'Arme gestreckt, Stange vor den Oberschenkeln (82 cm); Ellbogen nah an den Rippen.',
           {'O': 'Ellbogen beugt auf 140°, die Stange steigt im Bogen nach vorn oben bis vor das Schlüsselbein '
                 '(138 cm); die Ellbogen wandern kaum nach vorn; kurz halten.',
            'A': 'Senken bis zur vollen Streckung.'},
           'Oberarme, Rumpf, Knie.', 'Füße flach am Boden.')
BC_SOLL = {'A': {'ellbogenR': (0, 3), 'ellbogenL': (0, 3), 'griffR': {'xyz': (None, None, 78 + STAND_DZ), 'tol': 4}},
           'O': {'ellbogenR': BC_FLEX, 'ellbogenL': BC_FLEX, 'griffR': {'xyz': (None, None, 138 + STAND_DZ), 'tol': 4}}}

_BC, _BC_SEQ = track(bc_pose, ('A', 0.0), [('O', 24, 1.0), ('O2', 7, 1.0), ('A', 41, 0.0)])
for _slug in ('ex-barbellcurl', 'ex-biceps-curls-with-barbell'):
    mv(_slug, _BC, BC_TEXT, seq_of(_BC_SEQ), BC_CAM, props=barbell(PLATE_5), soll=BC_SOLL)


# ---------- SZ-Stange (#1916): starr an der rechten Hand ----------
# Die W-Kröpfung liegt in der Ebene aus Stangenachse und Griffachse; die Stange geht starr mit der rechten Hand (beide
# Hände bewegen sich gleich). Äußere Griffabschnitte: Mitte bei ±21,5 cm, 25° gegen die Achse geneigt; innere: ±11,5 cm.
SZ_W = [(-0.35, 0.0), (-0.28, 0.0), (-0.15, 0.06), (-0.08, 0.0), (0.08, 0.0), (0.15, 0.06), (0.28, 0.0), (0.35, 0.0)]
SZ_OUTER, SZ_INNER = 0.25, 0.15       # Griffmitten: äußere Knicke 50 cm, innere 30 cm (sz-stange.md)
SZ_TILT = 25.0


def sz_twist(p, deg=SZ_TILT, sides='RL'):
    """Unterarme um deg Grad aus dem Untergriff zum Neutralgriff drehen (Griff auf den schrägen Abschnitten)."""
    for sd in sides:
        sx = 1 if sd == 'L' else -1
        e, w = joint(p, 'forearm' + sd), joint(p, 'hand' + sd)
        p = turn_about(p, ['forearm' + sd, 'hand' + sd], [w[i] - e[i] for i in range(3)], sx * deg)
    return p


def sz_props(p, grip_half=SZ_OUTER, plates=True, bone='handR', pronated=False, band=None, plate=(0.225, 0.05, '#2E6B45'),
             sleeves=True):
    """SZ-Stange in Pose p (Hände schon an den Griffabschnitten), als Requisiten starr an bone."""
    from ablauf_lib import rest_of
    gl, gr = grip(p, 'L'), grip(p, 'R')
    x = _n([gl[i] - gr[i] for i in range(3)])
    g = grip_axis(p, 'R')
    q = _n([g[i] - _dot(g, x) * x[i] for i in range(3)])
    if pronated:
        q = [-c for c in q]
    a = abs(gl[0] - gr[0]) / 2
    qa = next(q0 + (q1 - q0) * (-a - a0) / (a1 - a0)                    # Kröpfung an der Griffstelle
              for (a0, q0), (a1, q1) in zip(SZ_W, SZ_W[1:]) if a0 <= -a <= a1)
    c = [(gl[i] + gr[i]) / 2 - qa * q[i] for i in range(3)]

    def at(a, qo=0.0):
        return on(bone, rest_of(p, bone, [c[i] + a * x[i] + qo * q[i] for i in range(3)]))
    # Die Hände liegen auf den äußeren Schrägen (15 bis 28 cm): an der Knickstelle nicht auf das Mittelstück greifen
    out = [dict(G.rohr(at(a0, q0), at(a1, q1), 0.014, G.METALL, 0.9), **({'frei': True} if abs(a0 + a1) < 0.24 else {}))
           for (a0, q0), (a1, q1) in zip(SZ_W, SZ_W[1:])]
    for sg in (-1, 1):
        if not sleeves:                      # SZ-Griff am Kabel: nur die gekröpfte Stange mit Endkappen
            out.append(G.rohr(at(sg * 0.33), at(sg * 0.35), 0.02, '#2B2F38'))
            continue
        out.append(G.rohr(at(sg * 0.35), at(sg * 0.375), 0.0375, G.METALL, 0.9))
        out.append(G.rohr(at(sg * 0.375), at(sg * 0.60), 0.025, G.METALL, 0.9))
        if plates:
            out.append({'t': 'line', 'from': at(sg * 0.38), 'to': at(sg * (0.38 + plate[1])), 'r': plate[0],
                        'color': plate[2]})
    if band:                     # band = (Farbe, {Seite: Bodenpunkt}): Band vom Boden unter dem Fuß zum Stangenende
        color, ground = band
        for sd, sg in (('R', -1), ('L', 1)):
            out.append({'t': 'line', 'from': ground[sd], 'to': at(sg * 0.36), 'r': 0.008, 'color': color})
    return out


from ablauf_lib import on  # noqa: E402


# ---------- SZ-Curl stehend (#2811 und ex-ez-bar-curl) ----------
# Wie Langhantelcurl, Hände an den äußeren Knicken (Griffmitten 50 cm), Unterarme 25° zum Neutralgriff gedreht.
def ezc_pose(v, half=SZ_OUTER, **kw):
    return sz_twist(bc_pose(v, half=half, **kw))


_EZC, _EZC_SEQ = track(ezc_pose, ('A', 0.0), [('O', 24, 1.0), ('O2', 14, 1.0), ('A', 44, 0.0)])
EZC_TEXT = ('Stand, Fersen 25 cm, Knie locker; SZ-Stange 30 kg an den äußeren Knicken (Griffmitten 50 cm), Handflächen '
            'nach vorn, leicht einwärts; Arme gestreckt, Stange vor den Oberschenkeln.',
            {'O': 'Ellbogen beugt auf 140°, die Stange steigt im Bogen vor das Schlüsselbein; 0,6 s halten.',
             'A': 'Langsam senken bis zur vollen Streckung.'},
            'Oberarme, Rumpf, Knie.', 'Füße flach am Boden.')
mv('ex-biceps-curls-with-ez-bar', _EZC, EZC_TEXT, seq_of(_EZC_SEQ), BC_CAM, props=sz_props(_EZC['A']), soll=BC_SOLL)


# ---------- #2812 Bizeps-Curls Trifecta ----------
# Stand, leichte Kurzhanteln 5 kg. 1) Querbeugen im Untergriff: Unterarm beugt schräg nach vorn innen (TF_IN) zur
# Gegenschulter, beide Arme zugleich, und zurück; 2) dasselbe im Obergriff; 3) No-Money: Ellbogen 90° am Körper,
# Untergriff, die Unterarme schwenken 45° nach außen (Außendrehung im Schultergelenk) und zurück.
TF_IN = 35.0                    # Beugerichtung so weit nach innen gedreht
TF_FLEX = 125.0                 # oben: Hanteln vor der Brust, 12 cm auseinander


def tf_arm(p, sd, phase, v):
    sx = 1 if sd == 'L' else -1
    if phase in ('up', 'pro'):
        a = math.radians(TF_IN)
        return curl_arm(p, sd, TF_FLEX * v, 0.0 if phase == 'up' else 180.0,
                        bend=[-sx * math.sin(a), -math.cos(a), 0.0], out=SC_OUT * (1 - v) if phase == 'up' else 0.0)
    a = math.radians(45.0 * v)
    return curl_arm(p, sd, 90.0, 0.0, bend=[sx * math.sin(a), -math.cos(a), 0.0])


def tf_pose(phase, vr, vl=None):
    """phase 'up' (Untergriff), 'pro' (Obergriff) mit v = Anteil der Beugung je Arm; 'nm' mit v = Anteil der 45°."""
    p = tf_arm(ef_stand(), 'R', phase, vr)
    return tf_arm(p, 'L', phase, vr if vl is None else vl)


def tf_turn():
    p = ef_stand()
    a = math.radians(TF_IN)
    for sd, sx in (('R', -1), ('L', 1)):
        p = curl_arm(p, sd, 0.0, 90.0, bend=[-sx * math.sin(a), -math.cos(a), 0.0], out=SC_OUT / 2)
    return p


def tf_keys():
    """Quer abwechselnd je Arm 1 s (beide zugleich träfen sich die Hanteln vor der Brust), dann No-Money mit beiden."""
    keys, f = [], 0
    for phase, name in (('up', 'U'), ('pro', 'P')):
        for sd in 'RL':
            for t, v in ((0, 0.0), (4, 0.35), (8, 0.85), (10, 1.0), (12, 1.0), (15, 0.7), (18, 0.15)):
                tag = {0: 'A', 10: 'O'}.get(t, str(t))
                keys.append((f + t, name + sd + tag, tf_pose(phase, v, 0.0) if sd == 'R' else tf_pose(phase, 0.0, v)))
            if sd == 'L':       # Griffwechsel mit hängenden Armen über den Neutralgriff (180° nicht in einem Schritt)
                keys.append((f + 21, name + 'X', tf_turn()))
            f += 24
    keys.append((f, 'N0', tf_pose('up', 0.0)))
    for t, name, v in ((8, 'N90', 0.0), (14, 'N1', 0.5), (20, 'NO', 1.0), (26, 'NO2', 1.0), (32, 'N2', 0.5),
                       (38, 'NB', 0.0)):
        keys.append((f + t, name, tf_pose('nm', v)))
    return timed(keys, 144)


_TF, _TF_SEQ = tf_keys()
mv('ex-bizeps-curls-trifecta', _TF,
   ('Stand, Fersen 25 cm, Knie locker; zwei leichte Kurzhanteln (5 kg), Arme hängen.',
    {'URO': 'Querbeugen im Untergriff: rechte Hantel schräg nach vorn innen zur Gegenschulter (Ellbogen 125°) und '
            'zurück, dann links (je 1 s).',
     'PRO': 'Ebenso im Obergriff (Handrücken oben), rechts, dann links.',
     'N90': 'No-Money: Ellbogen 90° am Körper, Handflächen oben.',
     'NO': 'Unterarme schwenken 45° nach außen, Ellbogen bleiben an den Rippen; zurück, dann Arme senken.'},
    'Oberarme am Körper, Rumpf.',
    'Füße flach am Boden.'),
   seq_of(_TF_SEQ), cam_front_right(0), props=dumbbell('L', 5) + dumbbell('R', 5),
   soll={'URO': {'ellbogenR': TF_FLEX, 'ellbogenL': (0, 3)}, 'ULO': {'ellbogenL': TF_FLEX},
         'PRO': {'ellbogenR': TF_FLEX}, 'PLO': {'ellbogenL': TF_FLEX},
         'N90': {'ellbogenR': 90, 'ellbogenL': 90}, 'NO': {'ellbogenR': 90}})


# ---------- #2813 Bizepscurl mit Körpergewicht (unter der Stange im Rack) ----------
# Stange im Rack auf 100 cm (BW_BAR, Griffmitte), Untergriff 48 cm. Körper gestreckt in Rückenlage auf den Fersen
# (Drehpunkt Sprunggelenke 7 cm über dem Boden, bei y = 0), Kopf zur Stange (+y intern). Start: Arme gestreckt
# senkrecht zum Körper; die Stange liegt damit über der Brust und die Körperneigung folgt aus der Stangenhöhe.
# Beim Beugen dreht der Körper starr um die Fersen; die Hände bleiben an der Stange.
BW_BAR_Z = 1.00
BW_ANK_Z = 0.06                                # Ferse des Modells auf dem Boden
BW_HALF = 0.24
BW_HEEL_Y = -0.70                              # Drehpunkt so, dass der Körper mittig im Bühnenlicht liegt


def bw_body(theta):
    """Gestreckter Körper unter theta Grad zum Boden, Kopf nach +y, Sprunggelenke bei (y 0, z BW_ANK_Z)."""
    from ablauf_lib import body
    from lib import tilt
    p = body((0.0, 0.0, 0.94), 0.0)
    for sd, sx in (('R', -1), ('L', 1)):
        p['thigh' + sd] = dir_to('thigh' + sd, [0.0, 0.0, -1.0])
        p['shin' + sd] = dir_to('shin' + sd, [0.0, 0.0, -1.0])
        p['foot' + sd] = dir_to('foot' + sd, [0.0, -1.0, -0.15])
    p = tilt(p, gx=-(90.0 - theta))
    a = [(joint(p, 'footL')[i] + joint(p, 'footR')[i]) / 2 for i in range(3)]
    return dict(p, dx=p['dx'] - a[0], dy=p['dy'] - a[1] + BW_HEEL_Y, dz=p['dz'] - a[2] + BW_ANK_Z)


def _bw_arm_len(sd):
    return CA['_arm_len'](sd) - 1e-4


def bw_start():
    """Körperneigung und Stangenlage (y) beim Start: Arme gestreckt senkrecht zum Körper, Griff auf BW_BAR_Z."""
    def bar(theta):
        p = bw_body(theta)
        S = joint(p, 'upperarmR')
        t = math.radians(theta)
        L = math.sqrt(_bw_arm_len('R') ** 2 - (BW_HALF - abs(S[0])) ** 2)
        return S[1] - L * math.sin(t), S[2] + L * math.cos(t)
    lo, hi = 0.0, 40.0
    for _ in range(40):
        m = (lo + hi) / 2
        if bar(m)[1] < BW_BAR_Z:
            lo = m
        else:
            hi = m
    return (lo + hi) / 2, bar((lo + hi) / 2)[0]


BW_THETA0, BW_BAR_Y = 15.189, 0.4541           # bw_start(), fest eingetragen


def bw_pose(flex):
    """Ellbogen flex: Körperneigung so, dass die Hände genau an der Stange bleiben."""
    from lib import _blen
    l1 = _blen('upperarmR')
    l2 = _bw_arm_len('R') - l1
    d = math.sqrt(l1 * l1 + l2 * l2 - 2 * l1 * l2 * math.cos(math.radians(180.0 - flex)))
    B = [-BW_HALF, BW_BAR_Y, BW_BAR_Z]

    def dist(theta):
        return math.dist(joint(bw_body(theta), 'upperarmR'), B)
    lo, hi = BW_THETA0 - 1.0, 70.0
    for _ in range(36):
        m = (lo + hi) / 2
        if dist(m) > d:
            lo = m
        else:
            hi = m
    theta = (lo + hi) / 2
    p = bw_body(theta)
    feet = [0.0, -math.cos(math.radians(theta)), -math.sin(math.radians(theta))]    # zu den Füßen
    for sd, sx in (('R', -1), ('L', 1)):
        p = CA['arm_exact'](p, sd, [sx * BW_HALF, BW_BAR_Y, BW_BAR_Z], [sx * 0.2, feet[1], feet[2] - 0.3])
        e, w = joint(p, 'forearm' + sd), joint(p, 'hand' + sd)
        c = _cross(_n([w[i] - e[i] for i in range(3)]), [1.0, 0.0, 0.0])
        p = set_palm(p, sd, c if _dot(c, feet) < 0 else [-x for x in c])        # Untergriff: zum Kopf
    return p


def bw_props():
    return G.rack(0.0, BW_BAR_Y, haken=round(BW_BAR_Z - 0.014, 3), ablage=0.12) + G.langhantel('BB', scheibe=None)


def bw_at(v):
    return dict(bw_pose(120.0 * v), BBx=0.0, BBy=BW_BAR_Y, BBz=BW_BAR_Z)


_BW, _BW_SEQ = track(bw_at, ('A', 0.0), [('O', 29, 1.0), ('O2', 7, 1.0), ('A', 46, 0.0)])
mv('ex-bodyweight-biceps-curl', _BW,
   ('Rack, Langhantel auf den Haken (Griff 100 cm); Rückenlage unter der Stange, Kopf zur Stange, Körper gestreckt auf '
    'den Fersen (Fersen 111 cm vor der Stange), 15° zum Boden; Untergriff 48 cm, Arme gestreckt senkrecht zum Körper; '
    'Schultergelenke 42 cm, Hüftgelenke 29 cm.',
    {'O': 'Ellbogen beugen auf 120°, die Oberarme bleiben fast in Zuglinie; der Körper dreht starr um die Fersen bis '
          'die Stirn vor der Stange ist (28°, Schultergelenke 71 cm, Kopf 85 cm); kurz halten.',
     'A': 'Langsam senken bis zur vollen Streckung.'},
    'Körperlinie, Fersen am Boden.',
    'Nur die Fersen am Boden.'),
   seq_of(_BW_SEQ), {'cam': [-3.0, -1.8, 1.10], 'target': [0.0, 0.10, 0.60], 'lens': 30}, props=bw_props(),
   soll={'A': {'ellbogenR': (0, 3), 'schulterR': (None, None, 42), 'becken': (None, None, 29)},
         'O': {'ellbogenR': 120, 'ellbogenL': 120, 'schulterR': (None, None, 71), 'kopf': (None, None, 85)}})
M['a-bodyweight-biceps-curl']['knoechel'] = (BW_ANK_Z - 0.005, 0.045)


# ---------- Kabelturm vor der Figur ----------
def _rot_front(o):
    """Requisite eines Turms 'links' (+x) um 90° um die Hochachse drehen: (x, y) → (y, −x); der Turm steht dann vorn
    (−y intern), die Schiene zeigt zur Figur."""
    o = dict(o)
    for k in ('loc', 'from', 'to'):
        v = o.get(k)
        if isinstance(v, list) and len(v) == 3 and all(isinstance(c, (int, float)) for c in v):
            o[k] = [v[1], -v[0], v[2]]
    if 'scale' in o:
        o['scale'] = [o['scale'][1], o['scale'][0], o['scale'][2]]
    return o


def turm_vorn(rolle, ziel, l0, last=4, seil_id='seil'):
    """Kabelturm vor der Figur, Rolle (Seilaustritt) bei rolle = (x, y, z) intern; Seil zu ziel mit Länge l0 in der
    Ausgangslage."""
    x, y, z = rolle
    out, seil, platten = G.kabelturm((-y, x, z), 'links', ziel, last=last, seil_id=seil_id)
    out, platten = [_rot_front(o) for o in out], [_rot_front(o) for o in platten]
    seil = dict(seil, **{'from': [x, y, z]})
    return G.mit_seil((out, seil, platten), l0)


def d_griff(sd):
    return CX['d_griff'](sd)


# ---------- Konzentrationscurl (Grundlage für #2814 und ex-dumbbell-concentration-curl) ----------
# Sitz auf der Flachbank (quer), Füße 80 cm auseinander. Der rechte Ellbogen liegt an der Innenseite des rechten
# Oberschenkels 8 cm vor dem Knie (CC_E: Punkt auf der Oberschenkelachse, 7 cm nach innen, 3 cm höher). Damit der
# Oberarm (29 cm) vom Schultergelenk bis dorthin reicht, ist der Oberkörper CC_LEAN vorgeneigt (gerechnet, nicht 40°).
# Linke Hand auf dem linken Oberschenkel. Rechts: Arm hängt gestreckt in Verlängerung des Oberarms, Beugen in der
# Ebene aus Oberarm und Richtung zur rechten Schulter, Handfläche zur Schulter.
CC_FEET = 0.40
CC_LEAN = 56.67                                # cc_solve()


def cc_body(lean=None):
    return bench_sit(CC_LEAN if lean is None else lean, feet_x=CC_FEET, ank_y=-0.40, head=None)


def cc_elbow(p, sd='R', ahead=0.08):
    K, H = joint(p, 'shin' + sd), joint(p, 'thigh' + sd)
    d = _n([K[i] - H[i] for i in range(3)])
    sx = 1 if sd == 'L' else -1
    return [K[0] - ahead * d[0] - sx * 0.07, K[1] - ahead * d[1], K[2] - ahead * d[2] + 0.03]


def cc_solve():
    from lib import _blen
    lo, hi = 30.0, 80.0
    for _ in range(36):
        m = (lo + hi) / 2
        p = cc_body(m)
        if math.dist(joint(p, 'upperarmR'), cc_elbow(p)) > _blen('upperarmR'):
            lo = m
        else:
            hi = m
    return (lo + hi) / 2


def cc_pose(v, flex=140.0, body=None):
    p = cc_body() if body is None else body
    S, E = joint(p, 'upperarmR'), cc_elbow(p)
    u = _n([E[i] - S[i] for i in range(3)])
    p = curl_arm(p, 'R', flex * v, 0.0, upper=u, bend=[0.0, 1.0, 0.0])          # zum Rumpf hin
    # linke Hand flach auf dem linken Oberschenkel, 10 cm vor dem Knie zurück
    K, H = joint(p, 'shinL'), joint(p, 'thighL')
    d = _n([K[i] - H[i] for i in range(3)])
    W = [K[i] - 0.14 * d[i] + (0.075 if i == 2 else 0.0) for i in range(3)]
    return arm_wrist(p, 'L', W, [0.6, 0.3, -0.2], [0.0, 0.0, -1.0], -15.0)

CC_TEXT = ('Sitz quer auf der Flachbank, Füße 80 cm auseinander; Oberkörper 57° vor (so reicht der Oberarm bis an den '
           'Oberschenkel), linke Hand auf dem linken Oberschenkel; rechter Ellbogen an der Innenseite des rechten '
           'Oberschenkels 8 cm vor dem Knie; der Arm hängt gestreckt zwischen den Füßen.')
CC_CAM = cam_front_right(30, 0.80, dist=3.0, target=(0.0, -0.20, 0.60))


def cc_soll(flex=140.0):
    return {'A': {'ellbogenR': (0, 3), 'rumpf': (CC_LEAN, 3), 'griffR': {'xyz': (None, None, 19), 'tol': 3}},
            'O': {'ellbogenR': flex, 'griffR': {'xyz': (None, None, 77), 'tol': 3}}}


# ---------- #2814 Konzentrationscurl am Kabelzug ----------
CCC_ROLLE = None


def ccc_rolle():
    g = grip(cc_pose(0.0), 'R')
    return [round(g[0], 4), -0.70, 0.10]


CCC_CAM = cam_front_right(75, 0.90, dist=3.2, target=(0.0, -0.35, 0.60))
_CCC, _CCC_SEQ = track(cc_pose, ('A', 0.0), [('O', 24, 1.0), ('O2', 7, 1.0), ('A', 51, 0.0)])
CCC_ROLLE = ccc_rolle()
mv('ex-cable-concentration-curl', _CCC,
   ('Flachbank quer, Kabelturm 60 cm vor der Bank, Rolle tief (10 cm), Einhandgriff. ' + CC_TEXT +
    ' Das Seil läuft schräg vom Turm zur Hand.',
    {'O': 'Unterarm hoch, Ellbogen 0 → 140°, der Griff steigt Richtung rechte Schulter (80 cm), Handfläche zur '
          'Schulter; kurz halten.',
     'A': 'Langsam senken bis zur vollen Streckung.'},
    'Oberarm am Oberschenkel, Oberkörper.',
    'Gesäß auf der Bank, Füße flach am Boden.'),
   seq_of(_CCC_SEQ), CCC_CAM,
   props=G.flachbank(0.0, 0.05, laengs='x') + turm_vorn(CCC_ROLLE, 'handR', round(math.dist(CCC_ROLLE, grip(_CCC['A'], 'R')), 4), last=2)
   + [d_griff('R')],
   soll=cc_soll())


# ---------- #2810 Bayesian Curl ----------
# Rücken zum Turm (Rolle tief hinter der Figur), Schrittstellung linker Fuß vorn; rechter Oberarm bleibt 20° hinter der
# Senkrechten, Beugen bis 140°, Handfläche zeigt nach vorn (Untergriff).
def turm_hinten(rolle, ziel, l0, last=4, seil_id='seil'):
    """Kabelturm hinter der Figur (wie turm_vorn, Turm reicht nach hinten)."""
    x, y, z = rolle
    out, seil, platten = G.kabelturm((-y, x, z), 'rechts', ziel, last=last, seil_id=seil_id)
    out, platten = [_rot_front(o) for o in out], [_rot_front(o) for o in platten]
    seil = dict(seil, **{'from': [x, y, z]})
    return G.mit_seil((out, seil, platten), l0)


BY_FEET = {'L': (0.10, -0.175), 'R': (-0.10, 0.175)}      # linker Fuß 35 cm vor dem rechten
BY_BACK, BY_FLEX = 20.0, 140.0
BY_BASE = CX['stand'](3.0, BY_FEET, 8.0, knee_leg='L')


def by_pose(v):
    p = curl_arm(BY_BASE, 'R', BY_FLEX * v, 0.0, fwd=-BY_BACK)
    return curl_arm(p, 'L', 8.0, 90.0, fwd=3.0, out=6.0)


def by_rolle():
    g = grip(by_pose(0.0), 'R')
    return [round(g[0], 4), 0.60, 0.10]


_BY, _BY_SEQ = track(by_pose, ('A', 0.0), [('O', 24, 1.0), ('O2', 7, 1.0), ('A', 41, 0.0)])
BY_ROLLE = by_rolle()
mv('ex-bayesian-curl', _BY,
   ('Kabelturm hinter der Figur, Rolle tief (10 cm), Einhandgriff. Schrittstellung mit dem Rücken zum Turm, Körpermitte '
    '60 cm davor, linker Fuß 35 cm vor dem rechten; der rechte Arm hängt gestreckt 20° hinter dem Körper, Handfläche '
    'nach vorn, das Seil läuft schräg von hinten unten zur Hand. Linker Arm hängt locker.',
    {'O': 'Unterarm hoch, Ellbogen 0 → 140°, der Griff steigt vor die Schulter; der Oberarm bleibt 20° hinter der '
          'Senkrechten; kurz halten.',
     'A': 'Langsam senken bis zur vollen Streckung.'},
    'Oberarm 20° hinten, Rumpf, Beine.', 'Füße flach am Boden.'),
   seq_of(_BY_SEQ), {'cam': [-3.4, 0.10, 1.20], 'target': [0.0, 0.20, 1.00], 'lens': 35},
   props=turm_hinten(BY_ROLLE, 'handR', round(math.dist(BY_ROLLE, grip(_BY['A'], 'R')), 4), last=2) + [d_griff('R')],
   soll={'A': {'ellbogenR': (0, 3), 'griffR': {'xyz': (None, None, 85), 'tol': 3}},
         'O': {'ellbogenR': BY_FLEX, 'griffR': {'xyz': (None, None, 130), 'tol': 3}}})


# ---------- #2816 Kabelcurl mit gerader Stange ----------
def kabel_stange(pt='BB', half=0.25):
    """Gerade Kabelstange (kabelzug.md): 50 cm, Ø 28 mm, verchromt, Öse in der Mitte; Mitte am Pose-Punkt pt."""
    def rel(a, z=0.0):
        return {'at': 'p:' + pt, 'off': [a, 0.0, z]}
    return [G.rohr(rel(-half), rel(half), 0.014, '#B8BEC8', 0.9),
            G.rohr(rel(-0.03), rel(0.03), 0.02, '#2B2F38', 0.6)]


KC_HALF = 0.20
KC_ROLLE = [0.0, -0.45, 0.10]          # Rolle tief, Füße 30 cm vor dem Turm
_KC, _KC_SEQ = track(lambda v: bc_pose(v, half=KC_HALF), ('A', 0.0), [('O', 24, 1.0), ('O2', 7, 1.0), ('A', 41, 0.0)])
mv('ex-cable-curl', _KC,
   ('Kabelturm vor der Figur, Rolle tief (10 cm), gerade Stange. Stand 30 cm vor dem Turm, Fersen 25 cm, Knie locker; '
    'Untergriff, Handmitten 40 cm; Arme gestreckt, Stange vor den Oberschenkeln (80 cm); das Seil läuft schräg nach '
    'vorn unten zur Rolle.',
    {'O': 'Ellbogen beugt auf 140°, die Stange steigt im Bogen bis vor das Schlüsselbein (138 cm); kurz halten.',
     'A': 'Senken bis zur vollen Streckung.'},
    'Oberarme, Rumpf, Knie.', 'Füße flach am Boden.'),
   seq_of(_KC_SEQ), cam_front_right(65, 1.20, target=(0.0, -0.25, 1.00)),
   props=turm_vorn(KC_ROLLE, 'p:BB', round(math.dist(KC_ROLLE, [_KC['A']['BB' + k] for k in 'xyz']), 4), last=3)
   + kabel_stange(),
   soll={'A': {'ellbogenR': (0, 3), 'ellbogenL': (0, 3), 'griffR': {'xyz': (None, None, 80 + STAND_DZ), 'tol': 4}},
         'O': {'ellbogenR': BC_FLEX, 'ellbogenL': BC_FLEX, 'griffR': {'xyz': (None, None, 138 + STAND_DZ), 'tol': 4}}})


# ---------- #2817 Hammercurl am Kabelzug mit Seil ----------
# Trizepsseil an der tiefen Rolle, Seilenden im Neutralgriff, unten 20 cm auseinander vor den Oberschenkeln; beim Beugen
# wandern die Enden neben die Schultern.
KH_ROLLE = (0.0, -0.45, 0.10)


def rope_faust(c='RC'):
    """Trizepsseil wie HP['rope_props'], die Enden liegen aber quer in der Faust: Das Seil knickt an der
    Kleinfingerseite und läuft von dort zur Öse c."""
    out = []
    for sd in 'LR':
        griff = dict(d_griff(sd), r=0.015)
        klein = griff['from' if (griff['from']['rest'][0] - griff['to']['rest'][0]) * (1 if sd == 'R' else -1) > 0 else 'to']
        out += [griff, {'t': 'line', 'from': 'p:' + c, 'to': klein, 'r': 0.015, 'color': griff['color'], 'frei': True}]
    return out + [{'t': 'ball', 'r': 0.025, 'pt': c, 'color': '#8C93A0'}]


KH_FLEX = 135.0


def kh_pose(v):
    p = ef_stand(5.0)
    for sd in 'RL':
        p = curl_arm(p, sd, KH_FLEX * v, 90.0, fwd=8.0 + 2.0 * v, out=-6.0 + 10.0 * v)
    return HP['rope_at'](p, rolle=KH_ROLLE, strand=0.30)


_KH, _KH_SEQ = track(kh_pose, ('A', 0.0), [('O', 24, 1.0), ('O2', 14, 1.0), ('A', 44, 0.0)])
mv('ex-cable-hammer-curls-rope-attachment', _KH,
   ('Kabelturm vor der Figur, Rolle tief (10 cm), Trizepsseil. Stand 30 cm vor dem Turm, Fersen 25 cm, Knie locker; '
    'Seilenden im Neutralgriff (Daumen oben), Arme gestreckt, Hände vor den Oberschenkeln (80 cm).',
    {'O': 'Ellbogen beugt auf 135°, die Seilenden steigen im Bogen bis neben die Schultern (136 cm); 0,6 s halten.',
     'A': 'Senken bis zur vollen Streckung.'},
    'Oberarme, Rumpf, Knie.', 'Füße flach am Boden.'),
   seq_of(_KH_SEQ), cam_front_right(65, 1.20, target=(0.0, -0.25, 1.00)),
   props=turm_vorn(list(KH_ROLLE), 'p:RC', round(math.dist(KH_ROLLE, [_KH['A']['RC' + k] for k in 'xyz']), 4), last=3)
   + rope_faust('RC'),
   soll={'A': {'ellbogenR': (0, 3), 'ellbogenL': (0, 3), 'griffR': {'xyz': (None, None, 80 + STAND_DZ), 'tol': 5}},
         'O': {'ellbogenR': KH_FLEX, 'ellbogenL': KH_FLEX, 'griffR': {'xyz': (None, None, 136 + STAND_DZ), 'tol': 4}}})


# ---------- Scott-Bank (geraet-scott-bank, #1912) und Preacher Curl ----------
# Sitz 25 cm hinter der Polsteroberkante, Oberkörper 20° vor; die Oberarme liegen 45° nach vorn unten auf dem Polster
# (Achse 5 cm über der Polsterfläche, Schultergelenk 2 cm über der Oberkante). Polster und Sitz werden an der Figur
# ausgerichtet (Oberkante 115 cm, Sitz 64 cm).
PR_LEAN, PR_HIP = 20.0, 0.733
PR_N = (0.0, -math.sqrt(0.5), math.sqrt(0.5))          # Polsterfläche: Normale nach vorn oben
PR_D = (0.0, -math.sqrt(0.5), -math.sqrt(0.5))         # entlang der Fläche nach vorn unten


def pr_body():
    return bench_sit(PR_LEAN, hip_z=PR_HIP, feet_x=0.20, ank_y=-0.30)


def pr_top():
    """Oberkante der Polsterfläche (y, z), aus dem rechten Schultergelenk."""
    S = joint(pr_body(), 'upperarmR')
    return (round(S[1] - 0.05 * PR_N[1] + 0.02 * PR_D[1], 4), round(S[2] - 0.05 * PR_N[2] + 0.02 * PR_D[2], 4))


def scott_bank(top, seat_z=0.64, mitte_x=0.0):
    """Scott-Bank (scott-bank.md): Armpolster 60 × 35 × 6 cm, 45° geneigt, Oberkante top = (y, z) der Fläche;
    Sitz 35 × 35 cm, Oberseite seat_z, Mitte 25 cm hinter der Oberkante; Stangenablage 85 cm, 70 cm auseinander."""
    ty, tz = top
    x = mitte_x
    c = [x, ty + 0.175 * PR_D[1] - 0.03 * PR_N[1], tz + 0.175 * PR_D[2] - 0.03 * PR_N[2]]
    out = [G.kipp_quader(c, (0.30, 0.03, 0.175), -45.0, '#1A1C22')]
    by, bz = ty + 0.35 * PR_D[1], tz + 0.35 * PR_D[2]          # Unterkante
    out.append(G.rohr([x, by + 0.12, 0.0], [x, c[1] + 0.03, c[2] - 0.03], 0.03))       # Stütze des Polsters
    out.append(G.quader(x - 0.30, x + 0.30, by + 0.05, by + 0.17, 0.0, 0.04, '#16181D'))
    for sx in (-1, 1):                                                                    # Stangenablage
        out.append(G.rohr([x + sx * 0.35, by + 0.02, 0.85], [x + sx * 0.35, by - 0.06, 0.85], 0.012))
        out.append(G.rohr([x + sx * 0.35, by - 0.06, 0.85], [x + sx * 0.35, by - 0.06, 0.90], 0.012))
        out.append(G.rohr([x + sx * 0.35, by + 0.02, 0.85], [x + sx * 0.30, by + 0.08, 0.90], 0.012))
    sy = ty + 0.25
    out.append(G.quader(x - 0.175, x + 0.175, sy - 0.175, sy + 0.175, seat_z - 0.06, seat_z, '#1A1C22'))
    out.append(G.rohr([x, sy, 0.0], [x, sy, seat_z - 0.06], 0.03))
    out.append(G.rohr([x, sy, 0.03], [x, by + 0.12, 0.03], 0.03))
    out.append(G.quader(x - 0.25, x + 0.25, sy - 0.04, sy + 0.04, 0.0, 0.04, '#16181D'))
    return out


PR_TOP = pr_top()
PR_SEAT = round(PR_HIP - 0.09, 3)
PR_FLEX0, PR_FLEX1 = 15.0, 125.0
PR_HALF = 0.18


def prb_pose(v, flex0=PR_FLEX0, flex1=PR_FLEX1, half=PR_HALF, turn=0.0):
    return bar_arms(pr_body(), flex0 + (flex1 - flex0) * v, half, turn, fwd=45.0)


# ---------- #2818 Preacher Curl am Kabelzug ----------
PRC_ROLLE = [0.0, round(PR_TOP[0] - 0.35 * math.sqrt(0.5) - 0.60, 4), 0.10]
_PRC, _PRC_SEQ = track(prb_pose, ('A', 0.0), [('O', 24, 1.0), ('O2', 7, 1.0), ('A', 51, 0.0)])
mv('ex-cable-preacher-curl', _PRC,
   ('Scott-Bank 60 cm vor dem Kabelturm, Rolle tief (10 cm), gerade Stange. Sitz 64 cm, Oberkörper 20° vor, Achseln '
    'an der Oberkante des Polsters (115 cm); die Oberarme liegen ganz auf dem Polster, 45° nach vorn unten, Ellbogen '
    '99 cm; Untergriff, Handmitten 36 cm; Ellbogen 15°, Stange 83 cm; das Seil läuft schräg von unten vorn zur Stange.',
    {'O': 'Ellbogen beugt 15 → 125°, die Stange steigt im Bogen um die Ellbogen bis 131 cm, die Unterarme stehen fast '
          'senkrecht; kurz halten.',
     'A': 'Langsam senken bis 15° vor der Streckung.'},
    'Oberarme auf dem Polster, Rumpf, Gesäß auf dem Sitz.', 'Füße flach am Boden.'),
   seq_of(_PRC_SEQ), cam_front_right(65, 1.10, target=(0.0, -0.40, 0.90)),
   props=scott_bank(PR_TOP, PR_SEAT)
   + turm_vorn(PRC_ROLLE, 'p:BB', round(math.dist(PRC_ROLLE, [_PRC['A']['BB' + k] for k in 'xyz']), 4), last=2)
   + kabel_stange(),
   soll={'A': {'ellbogenR': (15, 3), 'ellbogenL': (15, 3), 'griffR': {'xyz': (None, None, 83), 'tol': 3}},
         'O': {'ellbogenR': (125, 3), 'ellbogenL': (125, 3), 'griffR': {'xyz': (None, None, 131), 'tol': 3}}})


# ---------- #2819 Handgelenkcurl am Kabelzug ----------
# Kniestand hinter einer quer stehenden Flachbank, Blick zum Turm; die Unterarme liegen waagerecht auf dem Polster
# (Achse 3,5 cm über der Oberseite, 44 cm), Ellbogen an der hinteren Kante, Handgelenke an der vorderen Kante, Hände
# darüber hinaus; Untergriff 35 cm. Damit die Oberarme vom Schultergelenk bis zu den Ellbogen reichen, ist der
# Oberkörper KW_LEAN vorgeneigt (Schultergelenke 70 cm hoch).
from lib import _blen as _blen_lib
KW_THIGH = 10.0
KW_AX_Z = 0.475
KW_HALF = 0.175


def kw_body(lean):
    from ablauf_anti_extension import kneel
    return kneel(KW_THIGH, lean, head=lean - 25.0)


def kw_lean(sz=0.70):
    lo, hi = 0.0, 89.0
    for _ in range(40):
        m = (lo + hi) / 2
        if joint(kw_body(m), 'upperarmR')[2] > sz:
            lo = m
        else:
            hi = m
    return round((lo + hi) / 2, 3)


KW_LEAN = 55.0                     # wird unten aus kw_lean() gesetzt


def kw_points(p, sd, half=KW_HALF):
    """Ellbogen E und Handgelenk W (Welt) für Seite sd."""
    sx = 1 if sd == 'L' else -1
    S = joint(p, 'upperarm' + sd)
    l1, l2 = _blen_lib('upperarm' + sd), _blen_lib('forearm' + sd)
    ex = sx * 0.15
    h = math.sqrt(l1 * l1 - (S[2] - KW_AX_Z) ** 2 - (ex - S[0]) ** 2)
    E = [ex, S[1] - h, KW_AX_Z]
    dx = sx * half - ex
    W = [sx * half, E[1] - math.sqrt(l2 * l2 - dx * dx), KW_AX_Z]
    return S, E, W


def kw_pose(w, pt='BB'):
    p = kw_body(KW_LEAN)
    for sd in 'RL':
        S, E, W = kw_points(p, sd)
        pole = [E[i] - (S[i] + W[i]) / 2 for i in range(3)]
        p = arm_wrist(p, sd, W, pole, [0.0, 0.0, 1.0], round(w, 3))
    gl, gr = grip(p, 'L'), grip(p, 'R')
    return dict(p, **{pt + 'x': 0.0, pt + 'y': round((gl[1] + gr[1]) / 2, 4), pt + 'z': round((gl[2] + gr[2]) / 2, 4)})


KW_LEAN = kw_lean()
_kw_S, _kw_E, _kw_W = kw_points(kw_body(KW_LEAN), 'R')
KW_BENCH_Y = round((_kw_E[1] + _kw_W[1]) / 2, 4)              # Polster 29 cm tief: Ellbogen und Handgelenk an den Kanten
KW_ROLLE = [0.0, round(KW_BENCH_Y - 0.145 - 0.45, 4), 0.10]
_KW, _KW_SEQ = track(kw_pose, ('A', 0.0), [('D', 24, -60.0), ('U', 24, 60.0), ('U2', 10, 60.0), ('A', 14, 0.0)])
mv('ex-cable-wrist-curl', _KW,
   ('Flachbank quer vor dem Kabelturm (Rolle tief, 10 cm; gerade Stange), vordere Kante 45 cm vor dem Turm. Kniestand '
    'hinter der Bank, Blick zum Turm; Oberkörper %d° vor, die Unterarme liegen der Länge nach auf dem Polster '
    '(Ellbogen an der hinteren, Handgelenke an der vorderen Kante), Hände darüber hinaus; Untergriff, Handmitten 35 cm, '
    'Handgelenke gerade.' % round(KW_LEAN),
    {'D': 'Handgelenke 60° nach unten strecken, die Stange sinkt um 6 cm (41 cm).',
     'U': 'Handgelenke bis 60° nach oben beugen, die Stange steigt auf 54 cm; kurz halten.',
     'A': 'Zurück, Handgelenke gerade.'},
    'Unterarme auf dem Polster, Oberkörper.', 'Knie und Fußrücken am Boden.'),
   seq_of(_KW_SEQ), cam_front_right(60, 0.75, dist=2.8, target=(0.0, KW_BENCH_Y, 0.50)),
   props=G.flachbank(0.0, KW_BENCH_Y, laengs='x')
   + turm_vorn(KW_ROLLE, 'p:BB', round(math.dist(KW_ROLLE, [_KW['A']['BB' + k] for k in 'xyz']), 4), last=1)
   + kabel_stange(),
   soll={'A': {'griffR': {'xyz': (None, None, 47), 'tol': 3}},
         'D': {'griffR': {'xyz': (None, None, 41), 'tol': 2}},
         'U': {'griffR': {'xyz': (None, None, 54), 'tol': 2}}})


# ---------- #2820 Enger SZ-Curl mit Band, #2821 Enger SZ-Curl ----------
# Wie SZ-Curl, Hände an den inneren Abschnitten (Griffmitten 30 cm, sz-stange.md).
def sz_band_ground(p):
    """Bodenpunkte der Bänder: unter der Fußmitte (Gewölbe) beider Füße."""
    out = {}
    for sd in 'RL':
        a = joint(p, 'foot' + sd)
        out[sd] = [round(a[0], 4), round(a[1] - 0.06, 4), 0.005]
    return out


_CEB, _CEB_SEQ = track(lambda v: ezc_pose(v, half=SZ_INNER), ('A', 0.0),
                       [('O', 24, 1.0), ('O2', 7, 1.0), ('A', 41, 0.0)])
CEZ_SOLL = {'A': {'ellbogenR': (0, 3), 'ellbogenL': (0, 3), 'griffR': {'xyz': (None, None, 78 + STAND_DZ), 'tol': 4}},
            'O': {'ellbogenR': BC_FLEX, 'ellbogenL': BC_FLEX, 'griffR': {'xyz': (None, None, 138 + STAND_DZ), 'tol': 4}}}
mv('ex-close-grip-ez-bar-curl-with-band', _CEB,
   ('Stand, Fersen 25 cm, Knie locker, beide Füße auf zwei leichten Widerstandsbändern (rot), deren Enden an den '
    'Stangenenden hängen; leere SZ-Stange im engen Untergriff an den inneren Abschnitten (Griffmitten 30 cm), '
    'Handflächen nach vorn, leicht einwärts; Arme gestreckt, Stange vor den Oberschenkeln (83 cm; die weit abgespreizten Arme reichen nicht tiefer). Bänder leicht '
    'gespannt.',
    {'O': 'Ellbogen beugt auf 140°, die Stange steigt im Bogen vor das Schlüsselbein (138 cm), die Bänder dehnen sich '
          'mit; kurz halten.',
     'A': 'Senken bis zur vollen Streckung.'},
    'Oberarme, Rumpf, Knie, Füße auf den Bändern.', 'Füße flach am Boden.'),
   seq_of(_CEB_SEQ), cam_front_right(30),
   props=sz_props(_CEB['A'], plates=False, band=('#C8283A', sz_band_ground(_CEB['A']))), soll=CEZ_SOLL)

_CEZ, _CEZ_SEQ = track(lambda v: ezc_pose(v, half=SZ_INNER), ('A', 0.0),
                       [('O', 24, 1.0), ('O2', 14, 1.0), ('A', 44, 0.0)])
mv('ex-close-grip-ez-bar-curl', _CEZ,
   ('Stand, Fersen 25 cm, Knie locker; SZ-Stange 30 kg im engen Untergriff an den inneren Abschnitten (Griffmitten '
    '30 cm), Handflächen nach vorn, leicht einwärts; Arme gestreckt, Stange vor den Oberschenkeln (83 cm; die weit abgespreizten Arme reichen nicht tiefer).',
    {'O': 'Ellbogen beugt auf 140°, die Stange steigt im Bogen vor das Schlüsselbein (138 cm); die Ellbogen bleiben '
          'eng am Körper; 0,6 s halten.',
     'A': 'Langsam senken bis zur vollen Streckung.'},
    'Oberarme, Rumpf, Knie.', 'Füße flach am Boden.'),
   seq_of(_CEZ_SEQ), BC_CAM, props=sz_props(_CEZ['A']), soll=CEZ_SOLL)


# ---------- #2822 Enger Langhantelcurl ----------
_CGB, _CGB_SEQ = track(lambda v: bc_pose(v, half=0.075), ('A', 0.0), [('O', 24, 1.0), ('O2', 14, 1.0), ('A', 44, 0.0)])
mv('ex-close-grip-standing-barbell-curl', _CGB,
   ('Stand, Fersen 25 cm, Knie locker; Langhantel 30 kg (zwei 5-kg-Scheiben) im Untergriff, Handmitten 15 cm; Arme '
    'gestreckt, etwas nach innen, Stange vor den Oberschenkeln (83 cm; die weit abgespreizten Arme reichen nicht tiefer). Ellbogen nah an den Rippen.',
    {'O': 'Ellbogen beugt auf 140°, die Stange steigt im Bogen nach vorn oben bis vor das Schlüsselbein (138 cm); die '
          'Ellbogen bleiben eng; 0,6 s halten.',
     'A': 'Senken bis zur vollen Streckung.'},
    'Oberarme, Rumpf, Knie.', 'Füße flach am Boden.'),
   seq_of(_CGB_SEQ), cam_front_right(30), props=barbell(PLATE_5), soll=BC_SOLL)


# ---------- #2823 Konzentrationscurl (langsam hoch, ohne Halten) ----------
_CCU, _CCU_SEQ = track(cc_pose, ('A', 0.0), [('O', 29, 1.0), ('A', 53, 0.0)])
mv('ex-concentration-curl', _CCU,
   ('Flachbank quer, eine Kurzhantel 10 kg. ' + CC_TEXT,
    {'O': 'Langsam beugen, Ellbogen 0 → 140°, die Hantel steigt im Halbkreis um den Ellbogen Richtung rechte Schulter '
          '(77 cm), Handfläche zur Schulter.',
     'A': 'Vollständig senken bis zur Streckung.'},
    'Oberarm am Oberschenkel, Oberkörper.', 'Gesäß auf der Bank, Füße flach am Boden.'),
   seq_of(_CCU_SEQ), CC_CAM, props=G.flachbank(0.0, 0.05, laengs='x') + dumbbell('R', 10), soll=cc_soll())


# ---------- #2824 Hammercurl quer vor den Körper ----------
# Neutralgriff (turn 90 − XB_IN, weil die Beugeebene schon gedreht ist); der Unterarm beugt in einer um XB_IN nach innen gedrehten Ebene, der Oberarm schwenkt dabei 15° vor und
# 10° nach innen (bleibt am Körper); oben liegt die Hantel vor der Gegenbrust (130 cm).
XB_IN, XB_FLEX = 55.0, 110.0


def xb_arm(p, sd, v):
    sx = 1 if sd == 'L' else -1
    a = math.radians(XB_IN)
    return curl_arm(p, sd, XB_FLEX * v, 90.0 - XB_IN, fwd=15.0 * v, out=-10.0 * v, bend=[-sx * math.sin(a), -math.cos(a), 0.0])


def xb_pose(vr, vl):
    return xb_arm(xb_arm(ef_stand(), 'R', vr), 'L', vl)


_XB, _XB_SEQ = track(lambda v: xb_pose(*v), ('A', (0.0, 0.0)),
                     [('RO', 28, (1.0, 0.0)), ('M', 32, (0.0, 0.0)), ('LO', 28, (0.0, 1.0)), ('A', 32, (0.0, 0.0))])
mv('ex-cross-body-hammer-curl', _XB,
   ('Stand, Fersen 25 cm, Knie locker; zwei Kurzhanteln 10 kg im Neutralgriff (Handflächen zum Körper), Arme hängen '
    'seitlich, Hanteln neben den Oberschenkeln (80 cm).',
    {'RO': 'Rechts: der Unterarm beugt schräg nach innen oben, die Hantel wandert quer vor den Körper bis vor die linke '
           'Brust (130 cm), Daumen oben; der Oberarm bleibt am Körper (15° vor, 10° einwärts).',
     'M': 'Zurück, Arm hängt.',
     'LO': 'Links ebenso vor die rechte Brust.',
     'A': 'Zurück.'},
    'Oberarme am Körper, Rumpf ohne Drehung.', 'Füße flach am Boden.'),
   seq_of(_XB_SEQ), cam_front_right(0), props=dumbbell('L', 10) + dumbbell('R', 10),
   soll={'A': {'griffR': {'xyz': (None, None, 80 + STAND_DZ), 'tol': 5}},
         'RO': {'griffR': {'xyz': (None, None, 130 + STAND_DZ), 'tol': 3}},
         'LO': {'griffL': {'xyz': (None, None, 130 + STAND_DZ), 'tol': 3}}})


# ---------- #2825 Kettlebell-Curl mit beiden Händen ----------
# Beide Hände im Untergriff nebeneinander am Henkel (Griffmitten 9 cm auseinander); die Kugel hängt immer senkrecht
# unter dem Henkel. Damit die Kugel unten nicht in die Oberschenkel fährt, hängen die Arme 18° vor dem Körper.
KC2_FEET = {'L': (0.20, 0.0), 'R': (-0.20, 0.0)}


def kc2_pose(flex):
    from ablauf_lunge import kb_at
    p = bar_arms(CX['stand'](0.0, KC2_FEET, 5.0), flex, 0.045, 0.0, fwd=18.0 - 8.0 * min(flex, 90.0) / 90.0)
    return kb_at(p, [p['BBx'], p['BBy'], p['BBz']], [1.0, 0.0, 0.0])


KC2_FLEX = 112.7          # Henkel oben 130 cm (+ STAND_DZ): kc2_solve()


def kc2_solve(z=1.30 + STAND_DZ / 100):
    lo, hi = 90.0, 150.0
    for _ in range(30):
        m = (lo + hi) / 2
        if kc2_pose(m)['BBz'] < z:
            lo = m
        else:
            hi = m
    return round((lo + hi) / 2, 1)


def kc2_props():
    from ablauf_lunge import kb_props
    return kb_props('#1C1E24')


_KC2, _KC2_SEQ = track(lambda v: kc2_pose(KC2_FLEX * v), ('A', 0.0), [('O', 24, 1.0), ('O2', 7, 1.0), ('A', 41, 0.0)])
mv('ex-curl-with-kettlebell-two-hands', _KC2,
   ('Stand, Fersen 40 cm, Knie locker; Kettlebell 16 kg, beide Hände im Untergriff nebeneinander am Henkel, Arme '
    'gestreckt, etwas vor dem Körper, Kugel hängt vor dem Becken (Henkel 80 cm).',
    {'O': 'Ellbogen beugen bis %d°, der Henkel steigt im Bogen auf 130 cm, die Kugel hängt vor der Brust; kurz '
          'halten.' % round(KC2_FLEX),
     'A': 'Senken bis zur Streckung.'},
    'Oberarme, Rumpf, Knie.', 'Füße flach am Boden.'),
   seq_of(_KC2_SEQ), {'cam': [-3.4, -0.20, 1.20], 'target': [0.0, -0.20, 1.00], 'lens': 35}, props=kc2_props(),
   soll={'A': {'ellbogenR': (0, 3), 'griffR': {'xyz': (None, None, 80 + STAND_DZ), 'tol': 5}},
         'O': {'griffR': {'xyz': (None, None, 130 + STAND_DZ), 'tol': 2}}})


# ---------- #2826 Curl mit waagerechten Oberarmen ----------
# Oberarme waagerecht nach vorn (Ellbogen auf Schulterhöhe), Handflächen oben; der Unterarm kippt über dem Ellbogen
# nach oben hinten bis 150° (mehr lässt das Ellbogengelenk nicht zu), Hanteln an den Schultern.
SE_FLEX = 150.0


def se_pose(v):
    p = ef_stand()
    for sd in 'RL':
        p = curl_arm(p, sd, SE_FLEX * v, 0.0, upper=[0.0, -1.0, 0.0], bend=[0.0, 0.0, 1.0])
    return p


_SE, _SE_SEQ = track(se_pose, ('A', 0.0), [('O', 24, 1.0), ('O2', 7, 1.0), ('A', 41, 0.0)])
mv('ex-curl-with-shoulder-elevated', _SE,
   ('Stand, Fersen 25 cm, Knie locker; zwei leichte Kurzhanteln (5 kg); Arme gestreckt waagerecht vor dem Körper, '
    'Ellbogen auf Schulterhöhe 29 cm vor den Schultern, Handflächen nach oben.',
    {'O': 'Die Unterarme kippen über den Ellbogen nach oben hinten, Ellbogen 0 → 150°, Hanteln an die Schultern (16 cm '
          'über den Schultergelenken); kurz halten.',
     'A': 'Strecken bis die Arme wieder waagerecht sind.'},
    'Oberarme waagerecht, Rumpf.', 'Füße flach am Boden.'),
   seq_of(_SE_SEQ), {'cam': [-3.4, -0.20, 1.40], 'target': [0.0, -0.20, 1.20], 'lens': 35},
   props=dumbbell('L', 5) + dumbbell('R', 5),
   soll={'A': {'ellbogenR': (0, 3), 'griffR': {'xyz': (None, None, 141 + STAND_DZ), 'tol': 3}},
         'O': {'ellbogenR': SE_FLEX, 'griffR': {'xyz': (None, None, 157 + STAND_DZ), 'tol': 3}}})


# ---------- #2827 Kurzhantelcurl (beidarmig, aus dem Neutralgriff) ----------
_CU, _CU_SEQ = track(lambda v: sc_pose(v, v, turn0=90.0, turn1=0.0), ('A', 0.0),
                     [('O', 24, 1.0), ('O2', 7, 1.0), ('U', 36, 0.0), ('A', 5, 0.0)])
_s0, _s1 = sc_soll()
mv('ex-curl', _CU,
   ('Stand, Fersen 25 cm, Knie locker; zwei Kurzhanteln 12 kg; Arme hängen gestreckt neben dem Rumpf, Handflächen zu '
    'den Oberschenkeln (Neutralgriff), Hanteln 80 cm; Oberarme senkrecht, Ellbogen an den Rippen; Schultern unten.',
    {'O': 'Ellbogen beugt 0 → 140°, der Unterarm dreht in den ersten 60° nach außen, die Handflächen zeigen nach oben; '
          'die Hanteln steigen im Bogen um die Ellbogen bis 140 cm vor die Schultern, Ellbogen höchstens 5 cm vor; '
          'Bizeps fest, Handgelenke gerade.',
     'U': 'Derselbe Bogen zurück bis zur vollen Streckung, der Unterarm dreht zurück in den Neutralgriff.'},
    'Oberarme, Rumpf, Knie.', 'Füße flach am Boden.'),
   seq_of(_CU_SEQ), cam_front_right(30), props=dumbbell('L', 12) + dumbbell('R', 12),
   soll={'A': _s0, 'O': _s1})


# ---------- #2828 Drag Curl ----------
# Die Stange gleitet senkrecht am Körper hoch (Stangenmitte DC_Y vor der Körpermitte), die Ellbogen ziehen nach hinten;
# Handflächen nach vorn oben, Griffachse entlang der Stange.
DC_HALF, DC_Y = 0.20, -0.13
DC_Z0, DC_Z1 = 0.85, 1.22 + STAND_DZ / 100          # unten: Arme gestreckt (weiter reichen sie nicht)


def bar_palm(p, sd, axis=(1.0, 0.0, 0.0)):
    """Handfläche im Untergriff an einer Stange entlang axis: senkrecht zu Unterarm und Stange, zur Beugeseite des
    Ellbogens (bei gestrecktem Arm nach vorn)."""
    S, E, W = joint(p, 'upperarm' + sd), joint(p, 'forearm' + sd), joint(p, 'hand' + sd)
    u, f = _n([E[i] - S[i] for i in range(3)]), _n([W[i] - E[i] for i in range(3)])
    n = _cross(u, f)
    ref = _cross(n, f) if _dot(n, n) > 0.0025 else [0.0, -1.0, 0.0]
    c = _cross(f, list(axis))
    return c if _dot(c, ref) >= 0 else [-x for x in c]


def dc_pose(v):
    p = ef_stand()
    z = DC_Z0 + (DC_Z1 - DC_Z0) * v
    for sd, sx in (('R', -1), ('L', 1)):
        p = CA['arm_exact'](p, sd, [sx * DC_HALF, DC_Y, z], [sx * 0.3, 1.0, -0.2])
        p = set_palm(p, sd, bar_palm(p, sd))
    return dict(p, BBx=0.0, BBy=round(DC_Y, 4), BBz=round(z, 4))


_DC, _DC_SEQ = track(dc_pose, ('A', 0.0), [('O', 24, 1.0), ('O2', 7, 1.0), ('A', 41, 0.0)])
mv('ex-drag-curl', _DC,
   ('Stand, Fersen 25 cm, Knie locker; Langhantel 30 kg (zwei 5-kg-Scheiben) im Untergriff, Handmitten 40 cm '
    '(schulterbreit); Stange an den Oberschenkeln (78 cm).',
    {'O': 'Die Stange gleitet senkrecht am Körper hoch bis unter die Brust (122 cm), die Ellbogen ziehen dabei nach '
          'hinten; kurz halten.',
     'A': 'Ebenso am Körper zurück.'},
    'Rumpf, Knie.', 'Füße flach am Boden.'),
   seq_of(_DC_SEQ), cam_front_right(35), props=barbell(PLATE_5),
   soll={'A': {'griffR': {'xyz': (None, None, 85), 'tol': 2}},
         'O': {'griffR': {'xyz': (None, None, 122 + STAND_DZ), 'tol': 2}}})


# ---------- #2829 Drop Curl ----------
# Beide Ellbogen 90°, Hanteln vor dem Rumpf, Handflächen oben, 20° zueinander geneigt; abwechselnd senkt ein Arm bis
# zur Streckung und beugt zurück auf 90°, der andere hält.
def drc_pose(vr, vl):
    p = ef_stand()
    p = sc_arm(p, 'R', vr, flex=90.0, turn0=20.0, turn1=20.0, fwd=0.0)
    return sc_arm(p, 'L', vl, flex=90.0, turn0=20.0, turn1=20.0, fwd=0.0)


_DRC, _DRC_SEQ = track(lambda v: drc_pose(*v), ('A', (1.0, 1.0)),
                       [('RU', 34, (0.0, 1.0)), ('M', 34, (1.0, 1.0)), ('M2', 4, (1.0, 1.0)),
                        ('LU', 34, (1.0, 0.0)), ('A2', 34, (1.0, 1.0)), ('A', 4, (1.0, 1.0))])
mv('ex-drop-curl', _DRC,
   ('Stand, Fersen 25 cm, Knie locker; zwei Kurzhanteln 10 kg; beide Ellbogen 90° gebeugt, Oberarme am Rumpf, Hanteln '
    'vor dem Rumpf (115 cm), Handflächen oben, leicht zueinander geneigt.',
    {'RU': 'Rechts langsam senken bis zur Streckung (82 cm), die linke Hantel bleibt bei 90°.',
     'M': 'Rechts zurück auf 90°.',
     'LU': 'Links ebenso senken, rechts hält.',
     'A2': 'Links zurück auf 90°.'},
    'Haltende Hantel bei 90°, Oberarme, Rumpf.', 'Füße flach am Boden.'),
   seq_of(_DRC_SEQ), cam_front_right(0), props=dumbbell('L', 10) + dumbbell('R', 10),
   soll={'A': {'ellbogenR': 90, 'ellbogenL': 90, 'griffR': {'xyz': (None, None, 115 + STAND_DZ), 'tol': 4}},
         'RU': {'ellbogenR': (0, 3), 'ellbogenL': 90, 'griffR': {'xyz': (None, None, 82 + STAND_DZ), 'tol': 4}}})


# ---------- #2830 Kurzhantelcurl im Wechsel (mit Drehung, oben 1 s) ----------
_DAC, _DAC_SEQ = track(lambda v: sc_pose(*v, turn0=90.0, turn1=0.0), ('A', (0.0, 0.0)),
                       [('RO', 17, (1.0, 0.0)), ('RO2', 24, (1.0, 0.0)), ('M', 19, (0.0, 0.0)),
                        ('LO', 17, (0.0, 1.0)), ('LO2', 24, (0.0, 1.0)), ('A', 19, (0.0, 0.0))])
_s0, _s1 = sc_soll(sides='R')
mv('ex-dumbbell-alternate-bicep-curl', _DAC,
   ('Stand, Fersen 25 cm, Knie locker; zwei Kurzhanteln 12 kg; Arme hängen gestreckt neben dem Rumpf, Handflächen zu '
    'den Oberschenkeln (Neutralgriff), Hanteln 80 cm; Ellbogen an den Rippen.',
    {'RO': 'Rechts: Ellbogen beugt 0 → 140°, der Unterarm dreht in den ersten 60° nach außen (Handfläche oben), die '
           'Hantel steigt bis 140 cm vor die Schulter; 1 s halten.',
     'M': 'Rechts zurück bis zur Streckung, Neutralgriff.',
     'LO': 'Links ebenso, 1 s halten.',
     'A': 'Links zurück.'},
    'Oberarme, Rumpf, Knie.', 'Füße flach am Boden.'),
   seq_of(_DAC_SEQ), cam_front_right(0), props=dumbbell('L', 12) + dumbbell('R', 12), soll={'A': _s0, 'RO': _s1})


# ---------- #2831 Curl mit Schulterdrücken ----------
# s 0 → 1: Curl aus dem Neutralgriff bis 140° (Handflächen zu den Schultern); s 1 → 2: Drücken, die Griffe laufen
# gerade von vor den Schultern nach oben bis die Arme senkrecht gestreckt sind, Ellbogen dabei seitlich; die Hände drehen
# über den Neutralgriff (Handflächen zueinander) bis die Handflächen nach vorn zeigen.
CP_HALF = 0.20


def cp_top():
    p = ef_stand()
    S = joint(p, 'upperarmR')
    L = CA['_arm_len']('R') - 1e-4
    dx = CP_HALF - abs(S[0])
    return S[1], S[2] + math.sqrt(L * L - dx * dx)


def cp_pose(s):
    if s <= 1.0:
        return sc_pose(s, s, turn0=90.0, turn1=0.0)
    w = s - 1.0
    c = sc_pose(1.0, 1.0, turn0=90.0, turn1=0.0)
    ty, tz = cp_top()
    p = ef_stand()
    for sd, sx in (('R', -1), ('L', 1)):
        g0 = grip(c, sd)
        mid = [sx * 0.25, ty - 0.03, g0[2] + 0.18]                   # neben dem Kopf, Hantel längs (Neutralgriff)
        top = [sx * CP_HALF, ty, tz]
        if w <= CP_W1:
            t = w / CP_W1
            g = [g0[i] + (mid[i] - g0[i]) * t for i in range(3)]
            a = 0.5 * math.pi * t
        else:
            t = (w - CP_W1) / (1.0 - CP_W1)
            g = [mid[i] + (top[i] - mid[i]) * t for i in range(3)]
            a = 0.5 * math.pi * (1.0 + t)
        p = CA['arm_exact'](p, sd, g, [sx * 1.0, 0.3, -0.6])
        p = set_palm(p, sd, [-sx * math.sin(a), math.cos(a), 0.0])     # hinten → zur Mitte → vorn
    return p


CP_W1 = 0.35


_CP, _CP_SEQ = track(cp_pose, ('A', 0.0), [('C', 24, 1.0), ('P', 24, 2.0), ('C2', 29, 1.0), ('A', 34, 0.0)])
mv('ex-dumbbell-bicep-curl-to-press', _CP,
   ('Stand, Fersen 25 cm, Knie locker; zwei Kurzhanteln 10 kg; Arme hängen, Handflächen zueinander, Hanteln 80 cm.',
    {'C': 'Curl: Ellbogen beugt 0 → 140°, der Unterarm dreht in den Untergriff, die Hanteln steigen bis vor die '
          'Schultern (140 cm).',
     'P': 'Drücken: die Hanteln steigen senkrecht über den Kopf bis die Arme gestreckt sind (205 cm), die Hände drehen '
          'über den Neutralgriff, oben zeigen die Handflächen nach vorn.',
     'C2': 'Zurück vor die Schultern.',
     'A': 'Senken bis zur Streckung.'},
    'Beine, Rumpf.', 'Füße flach am Boden.'),
   seq_of(_CP_SEQ), cam_front_right(30, 1.40, target=(0.0, -0.05, 1.30)), props=dumbbell('L', 10) + dumbbell('R', 10),
   soll={'A': {'griffR': {'xyz': (None, None, 80 + STAND_DZ), 'tol': 5}},
         'C': {'ellbogenR': SC_FLEX, 'griffR': {'xyz': (None, None, 140 + STAND_DZ), 'tol': 5}},
         'P': {'ellbogenR': (0, 3), 'griffR': {'xyz': (None, None, 205), 'tol': 3}}})


# ---------- #2832 Cheat Curl mit Kurzhanteln ----------
# (Neigung des Oberkörpers, Anteil der Beugung): Schwung 15° vor, beim schnellen Aufrichten 5° zurück und hoch.
def chc_pose(lean, v):
    p = ef_stand(knee=5.0 + 0.5 * max(lean, 0.0), lean=lean)
    return sc_arm(sc_arm(p, 'R', v), 'L', v)


_CHC, _CHC_SEQ = track(lambda v: chc_pose(*v), ('A', (0.0, 0.0)),
                       [('S', 7, (15.0, 0.0)), ('O', 12, (-5.0, 1.0)), ('O2', 10, (-5.0, 1.0)), ('A', 53, (0.0, 0.0))])
_s0, _s1 = sc_soll()
mv('ex-dumbbell-cheat-curl', _CHC,
   ('Stand, Fersen 25 cm, Knie locker; zwei schwere Kurzhanteln (20 kg) im Untergriff, Handflächen nach vorn, Arme '
    'hängen, Ellbogen am Körper.',
    {'S': 'Schwung: Hüfte beugt 15°, der Oberkörper kippt leicht vor, die Arme bleiben gestreckt.',
     'O': 'Hüfte streckt schnell, der Oberkörper geht 5° zurück, die Arme beugen bis 140°, Hanteln vor die Schultern '
          '(140 cm); kurz halten.',
     'A': 'Langsam senken, der Oberkörper richtet sich ruhig auf.'},
    'Senken ohne Schwung.', 'Füße flach am Boden.'),
   seq_of(_CHC_SEQ), {'cam': [-3.4, -0.10, 1.20], 'target': [0.0, -0.10, 1.00], 'lens': 35},
   props=dumbbell('L', 20) + dumbbell('R', 20),
   soll={'A': _s0, 'S': {'rumpf': (15, 2)}, 'O': dict(_s1, rumpf=(-5, 2))})


# ---------- #2833 Konzentrationscurl mit Kurzhantel ----------
_DCC, _DCC_SEQ = track(cc_pose, ('A', 0.0), [('O', 24, 1.0), ('O2', 7, 1.0), ('A', 51, 0.0)])
mv('ex-dumbbell-concentration-curl', _DCC,
   ('Flachbank quer, eine Kurzhantel 10 kg. ' + CC_TEXT,
    {'O': 'Unterarm hoch, Ellbogen 0 → 140°, die Hantel steigt im Halbkreis um den Ellbogen Richtung rechte Schulter '
          '(77 cm), Handfläche zur Schulter; kurz halten.',
     'A': 'Senken bis zur vollen Streckung.'},
    'Oberarm am Oberschenkel, Oberkörper.', 'Gesäß auf der Bank, Füße flach am Boden.'),
   seq_of(_DCC_SEQ), CC_CAM, props=G.flachbank(0.0, 0.05, laengs='x') + dumbbell('R', 10), soll=cc_soll())


# ---------- #2834 Drag Curl mit Kurzhanteln ----------
# Hantelmitten 18 cm vor der Körpermitte (die Köpfe 2 cm vor Bauch und Brust), Griffmitten 40 cm auseinander, damit sich
# die inneren Hantelköpfe vor dem Körper nicht berühren; unten so tief, wie die gestreckten Arme reichen.
DDC_HALF, DDC_Y = 0.20, -0.18
DDC_Z0, DDC_Z1 = 0.87, 1.25 + STAND_DZ / 100


def ddc_pose(v):
    p = ef_stand()
    z = DDC_Z0 + (DDC_Z1 - DDC_Z0) * v
    for sd, sx in (('R', -1), ('L', 1)):
        p = CA['arm_exact'](p, sd, [sx * DDC_HALF, DDC_Y, z], [sx * 0.3, 1.0, -0.2])
        p = set_palm(p, sd, bar_palm(p, sd))
    return p


_DDC, _DDC_SEQ = track(ddc_pose, ('A', 0.0), [('O', 24, 1.0), ('O2', 7, 1.0), ('A', 41, 0.0)])
mv('ex-dumbbell-drag-curls', _DDC,
   ('Stand, Fersen 25 cm, Knie locker; zwei Kurzhanteln 10 kg im Untergriff (Handflächen nach vorn), Hanteln quer vor '
    'den Oberschenkeln, Arme gestreckt.',
    {'O': 'Die Ellbogen ziehen nach hinten, die Hanteln gleiten 2 cm vor dem Körper senkrecht hoch bis an die Brust '
          '(125 cm); kurz halten.',
     'A': 'Ebenso am Körper zurück.'},
    'Rumpf, Knie.', 'Füße flach am Boden.'),
   seq_of(_DDC_SEQ), {'cam': [-3.4, -0.10, 1.20], 'target': [0.0, -0.10, 1.00], 'lens': 35},
   props=dumbbell('L', 10) + dumbbell('R', 10),
   soll={'A': {'griffR': {'xyz': (None, None, 87), 'tol': 2}},
         'O': {'griffR': {'xyz': (None, None, 125 + STAND_DZ), 'tol': 2}}})


# ---------- #2835 Kurzhantelcurl bäuchlings auf der Schrägbank ----------
# Wie Spider Curl (Bank umgedreht, Lehne 45°), Kurzhanteln im Untergriff; die Arme hängen 8° abgespreizt, damit sich
# die inneren Hantelköpfe nicht berühren.
def dpi_pose(v, flex=SP_FLEX):
    p = sp_body()
    for sd in 'RL':
        p = curl_arm(p, sd, flex * v, 0.0, out=8.0)
    return p


_DPI, _DPI_SEQ = track(dpi_pose, ('A', 0.0), [('O', 24, 1.0), ('O2', 7, 1.0), ('A', 51, 0.0)])
mv('ex-dumbbell-prone-incline-curl', _DPI,
   ('Hantelbank umgedreht, Lehne 45°: Brust auf dem Polster, Schultergelenke knapp vor der Oberkante (124 cm), Beine '
    'fast gestreckt, Füße hinter der Bank am Boden; zwei Kurzhanteln 10 kg im Untergriff (Handflächen nach vorn), Arme '
    'hängen senkrecht, leicht abgespreizt (Hanteln 63 cm).',
    {'O': 'Ellbogen beugt auf 130°, die Hanteln steigen im Halbkreis um die Ellbogen bis vor die Schultern (116 cm); '
          'kurz halten.',
     'A': 'Langsam senken bis zur vollen Streckung.'},
    'Oberarme senkrecht, Brust auf dem Polster.', 'Füße am Boden.'),
   seq_of(_DPI_SEQ), SP_CAM, props=sp_props() + dumbbell('L', 10) + dumbbell('R', 10),
   soll={'A': {'ellbogenR': (0, 3), 'griffR': {'xyz': (None, None, 63), 'tol': 3}},
         'O': {'ellbogenR': SP_FLEX, 'griffR': {'xyz': (None, None, 116), 'tol': 3}}})


# ---------- #2836 Weite Bizepscurls ----------
# Arme 15° abgespreizt, Hanteln 65 cm auseinander; beim Beugen schwenkt die Beugeebene so weit nach außen, dass die
# Hanteln außen bleiben (wie bei einer Stange mit fester Griffbreite).
WBC_HALF = 0.325


def wbc_pose(v):
    p = bar_arms(ef_stand(), SC_FLEX * v, WBC_HALF, 0.0, fwd=SC_FWD * v, out=15.0)
    return {k: x for k, x in p.items() if not k.startswith('BB')}


_WBC, _WBC_SEQ = track(wbc_pose, ('A', 0.0), [('O', 24, 1.0), ('O2', 7, 1.0), ('A', 41, 0.0)])
_s0, _s1 = sc_soll(low=80 + STAND_DZ)
mv('ex-dumbbell-wide-bicep-curls', _WBC,
   ('Stand, Fersen 25 cm, Knie locker; zwei Kurzhanteln 10 kg im Untergriff, Arme hängen 15° abgespreizt, Hanteln '
    '65 cm auseinander (80 cm hoch).',
    {'O': 'Ellbogen beugt auf 140°, die Hanteln steigen im Halbkreis bis 140 cm und bleiben 65 cm auseinander, außerhalb '
          'der Schultern; kurz halten.',
     'A': 'Senken bis zur Streckung.'},
    'Oberarme 15° abgespreizt, Rumpf.', 'Füße flach am Boden.'),
   seq_of(_WBC_SEQ), cam_front_right(0), props=dumbbell('L', 10) + dumbbell('R', 10),
   soll={'A': _s0, 'O': dict(_s1, griffR={'xyz': (-WBC_HALF * 100, None, 140 + STAND_DZ), 'tol': 5})})


# ---------- #2837 Handgelenkstrecken mit Kurzhanteln ----------
_DWE, _DWE_SEQ = track(lambda v: wc_pose(v, palm_up=False, pt=None), ('A', 0.0),
                       [('D', 24, 60.0), ('U', 24, -50.0), ('U2', 10, -50.0), ('A', 14, 0.0)])
mv('ex-dumbbell-wrist-extension', _DWE,
   ('Sitz am Ende einer Flachbank, Füße 34 cm auseinander, Oberschenkel fast waagerecht; Oberkörper 46° vor; Unterarme '
    'liegen der Länge nach auf den Oberschenkeln, Handgelenke 3 cm vor den Knien; je Hand eine Kurzhantel 8 kg im '
    'Obergriff.',
    {'D': 'Handgelenke beugen nach unten 0 → 60°, die Hanteln sinken.',
     'U': 'Handgelenke strecken bis 50° nach oben, die Handrücken zeigen zum Rumpf; kurz halten.',
     'A': 'Zurück, Handgelenke gerade.'},
    'Unterarme auf den Oberschenkeln.', 'Füße flach am Boden.'),
   seq_of(_DWE_SEQ), WC_CAM, props=G.flachbank(0.0, 0.50, laengs='y') + dumbbell('L', 8) + dumbbell('R', 8))


# ---------- #2838 Kurzhantelcurl an der Scott-Bank ----------
# Wie Preacher Curl (pr_body, Oberarme 45° auf dem Polster), Kurzhanteln im Untergriff, Griffmitten 50 cm auseinander
# (bei 30 cm stießen die inneren Hantelköpfe zusammen).
PRD_HALF = 0.25


def prd_pose(v, flex0=PR_FLEX0, flex1=PR_FLEX1, half=PRD_HALF, turn=0.0):
    p = prb_pose(v, flex0, flex1, half, turn)
    return {k: x for k, x in p.items() if not k.startswith('BB')}


PRD_SOLL = {'A': {'ellbogenR': (15, 3), 'griffR': {'xyz': (None, None, 83), 'tol': 3}},
            'O': {'ellbogenR': (125, 3), 'griffR': {'xyz': (None, None, 131), 'tol': 3}}}
_PRD, _PRD_SEQ = track(prd_pose, ('A', 0.0), [('O', 24, 1.0), ('O2', 7, 1.0), ('A', 51, 0.0)])
mv('ex-dumbbells-on-scott-machine', _PRD,
   ('Scott-Bank: Sitz 64 cm, Oberkörper 20° vor, Achseln an der Oberkante des Polsters (115 cm); die Oberarme liegen '
    'ganz auf dem Polster, 45° nach vorn unten, Ellbogen 99 cm; zwei Kurzhanteln 10 kg im Untergriff, Griffmitten 50 cm '
    'auseinander; Ellbogen 15°, Hanteln 83 cm.',
    {'O': 'Ellbogen beugt 15 → 125°, die Hanteln steigen im Bogen um die Ellbogen bis 131 cm, die Unterarme stehen fast '
          'senkrecht; kurz halten.',
     'A': 'Langsam senken bis 15° vor der Streckung.'},
    'Oberarme auf dem Polster, Rumpf, Gesäß auf dem Sitz.', 'Füße flach am Boden.'),
   seq_of(_PRD_SEQ), cam_front_right(65, 1.10, target=(0.0, -0.40, 0.90)),
   props=scott_bank(PR_TOP, PR_SEAT) + dumbbell('L', 10) + dumbbell('R', 10), soll=PRD_SOLL)


# ---------- #2839 SZ-Curl ----------
_EZB, _EZB_SEQ = track(ezc_pose, ('A', 0.0), [('O', 24, 1.0), ('O2', 14, 1.0), ('A', 44, 0.0)])
mv('ex-ez-bar-curl', _EZB,
   ('Stand, Fersen 25 cm, Knie locker; SZ-Stange 25 kg an den äußeren Knicken (Griffmitten 50 cm), Handflächen nach '
    'vorn, leicht einwärts; Arme gestreckt, Stange vor den Oberschenkeln (83 cm; die weit abgespreizten Arme reichen nicht tiefer).',
    {'O': 'Ellbogen beugt auf 140°, die Stange steigt im Bogen vor das Schlüsselbein (138 cm); 0,6 s halten.',
     'A': 'Langsam senken bis zur vollen Streckung.'},
    'Oberarme, Rumpf, Knie.', 'Füße flach am Boden.'),
   seq_of(_EZB_SEQ), BC_CAM, props=sz_props(_EZB['A']), soll=BC_SOLL)


# ---------- #2840 Fingercurls ----------
# Wie Handgelenkcurl im Untergriff; Handgelenke 30° nach unten gestreckt. Die Figur kann die Finger nicht öffnen: beim
# Abrollen wandert die Stange (Pose-Punkt BB) um FC_ROLL an den Fingern entlang zu den Fingerspitzen und zurück in die
# Handfläche, dann beugt das Handgelenk 40° nach oben.
FC_ROLL = 0.06


def fc_pose(w, k):
    p = wc_pose(w, palm_up=True)
    W = joint(p, 'hand' + 'R')
    out = dict(p)
    for sd in 'R':
        g = grip(p, sd)
        d = _n([g[i] - W[i] for i in range(3)])
        out.update(BBy=round(p['BBy'] + k * FC_ROLL * d[1], 4), BBz=round(p['BBz'] + k * FC_ROLL * d[2], 4))
    return out


_FC, _FC_SEQ = track(lambda v: fc_pose(*v), ('A', (-30.0, 0.0)),
                     [('R', 24, (-30.0, 1.0)), ('I', 24, (-30.0, 0.0)), ('F', 14, (40.0, 0.0)), ('A', 10, (-30.0, 0.0))])
mv('ex-finger-curls', _FC,
   ('Sitz am Ende einer Flachbank, Füße 34 cm auseinander, Oberschenkel fast waagerecht; Oberkörper 46° vor; Unterarme '
    'liegen der Länge nach auf den Oberschenkeln, Handgelenke 3 cm vor den Knien; Langhantel 20 kg im Untergriff, '
    'Hände 40 cm; Handgelenke 30° nach unten gestreckt.',
    {'R': 'Abrollen: die Finger öffnen sich, die Stange rollt über die Fingerglieder bis an die vorderen Glieder und '
          'sinkt dabei.',
     'I': 'Einrollen: die Finger schließen sich zur Faust, die Stange rollt zurück in die Handfläche.',
     'F': 'Handgelenke beugen bis 40° nach oben, die Stange steigt.',
     'A': 'Zurück, Handgelenke 30° nach unten.'},
    'Unterarme auf den Oberschenkeln.', 'Gesäß auf der Bank, Füße flach am Boden.'),
   seq_of(_FC_SEQ), WC_CAM, props=wc_props())


# ---------- #2841 Curl auf der Schrägbank im Neutralgriff ----------
IB_SOLL = {'A': {'ellbogenR': (0, 3), 'ellbogenL': (0, 3), 'rumpf': (-45, 3),
                 'schulterR': {'xyz': (None, None, 93), 'tol': 5}, 'griffR': {'xyz': (None, None, 31), 'tol': 5}},
           'O': {'ellbogenR': IB_FLEX, 'ellbogenL': IB_FLEX, 'griffR': {'xyz': (None, None, 87), 'tol': 5}}}
_FIB, _FIB_SEQ = track(lambda v: ib_pose(v, v, turn=90.0), ('A', 0.0), [('O', 24, 1.0), ('O2', 7, 1.0), ('A', 51, 0.0)])
mv('ex-flexor-incline-dumbbell-curls', _FIB,
   ('Hantelbank Lehne 45°, Sitz 15°: Gesäß in der Ecke, Rücken und Hinterkopf an der Lehne, Füße flach; zwei '
    'Kurzhanteln 10 kg im Neutralgriff (Handflächen zueinander), Arme hängen senkrecht.',
    {'O': 'Beide Ellbogen beugen auf 135°, die Hanteln steigen im Halbkreis um die Ellbogen vor die Schultern (87 cm), '
          'die Hände drehen nicht; kurz halten.',
     'A': 'Langsam senken bis zur vollen Streckung.'},
    'Oberarme senkrecht, Rücken an der Lehne, Hand dreht nicht.', 'Füße flach am Boden.'),
   seq_of(_FIB_SEQ), IB_CAM, props=ib_props(), soll=IB_SOLL)


# ---------- #2842 Handgelenkcurl mit Kurzhanteln im Untergriff ----------
_FCU, _FCU_SEQ = track(lambda v: wc_pose(v, palm_up=True, pt=None), ('A', 0.0),
                       [('D', 24, -60.0), ('U', 24, 70.0), ('U2', 10, 70.0), ('A', 14, 0.0)])
mv('ex-forearm-curls-underhand-grip', _FCU,
   ('Sitz am Ende einer Flachbank, Füße 34 cm auseinander, Oberschenkel fast waagerecht; Oberkörper 46° vor; Unterarme '
    'liegen der Länge nach auf den Oberschenkeln, Handgelenke 3 cm vor den Knien; je Hand eine Kurzhantel 8 kg im '
    'Untergriff.',
    {'D': 'Handgelenke strecken nach unten (60°), die Hanteln sinken 8 cm unter Kniehöhe.',
     'U': 'Handgelenke beugen bis 70° nach oben, Handflächen zum Rumpf; kurz halten.',
     'A': 'Zurück in die Mitte.'},
    'Unterarme auf den Oberschenkeln, Ellbogen, Rumpf.', 'Gesäß auf der Bank, Füße flach am Boden.'),
   seq_of(_FCU_SEQ), WC_CAM, props=G.flachbank(0.0, 0.50, laengs='y') + dumbbell('L', 8) + dumbbell('R', 8),
   soll={'A': {'griffR': (None, None, 55)}, 'D': {'griffR': (None, None, 47)}, 'U': {'griffR': (None, None, 62)}})


# ---------- #2843 Hammercurl ----------
_HCB, _HCB_SEQ = track(lambda v: hc_pose(v, v), ('A', 0.0), [('O', 24, 1.0), ('O2', 7, 1.0), ('A', 41, 0.0)])
mv('ex-hammercurl', _HCB,
   ('Stand, Fersen 25 cm, Knie locker; zwei Kurzhanteln 14 kg im Neutralgriff (Handflächen zum Körper, Daumen oben), '
    'Arme hängen, Hanteln neben den Oberschenkeln (80 cm), Achsen zeigen nach vorn.',
    {'O': 'Beide Ellbogen beugen auf 135°, die Hanteln steigen im Halbkreis um die Ellbogen vor die Schultern (138 cm), '
          'Daumen oben; kurz halten.',
     'A': 'Senken bis zur vollen Streckung.'},
    'Oberarme, Handgelenke, Rumpf.', 'Füße flach am Boden.'),
   seq_of(_HCB_SEQ), cam_front_right(30), props=dumbbell('L', 14) + dumbbell('R', 14),
   soll={'A': {'ellbogenR': (0, 3), 'griffR': {'xyz': (None, None, 80 + STAND_DZ), 'tol': 5}},
         'O': {'ellbogenR': HC_FLEX, 'ellbogenL': HC_FLEX, 'griffR': {'xyz': (None, None, 138 + STAND_DZ), 'tol': 5}}})


# ---------- #2844 Hammercurl am Kabelzug ----------
_KH2, _KH2_SEQ = track(kh_pose, ('A', 0.0), [('O', 24, 1.0), ('A', 43, 0.0)])
mv('ex-hammercurls-on-cable', _KH2,
   ('Kabelturm vor der Figur, Rolle tief (10 cm), Trizepsseil. Stand 30 cm vor dem Turm, Fersen 25 cm, Knie locker; '
    'Seilenden im Neutralgriff (Daumen oben), Arme gestreckt, Hände vor den Oberschenkeln (80 cm).',
    {'O': 'Ellbogen beugt auf 135°, die Seilenden steigen im Bogen bis neben die Schultern (136 cm).',
     'A': 'Langsam senken bis zur vollen Streckung.'},
    'Oberarme, Rumpf, Knie.', 'Füße flach am Boden.'),
   seq_of(_KH2_SEQ), cam_front_right(65, 1.20, target=(0.0, -0.25, 1.00)),
   props=turm_vorn(list(KH_ROLLE), 'p:RC', round(math.dist(KH_ROLLE, [_KH2['A']['RC' + k] for k in 'xyz']), 4), last=3)
   + rope_faust('RC'),
   soll={'A': {'ellbogenR': (0, 3), 'griffR': {'xyz': (None, None, 80 + STAND_DZ), 'tol': 5}},
         'O': {'ellbogenR': KH_FLEX, 'griffR': {'xyz': (None, None, 136 + STAND_DZ), 'tol': 4}}})


# ---------- #2845 Handtrainer ----------
# Rechter Ellbogen 90°, Unterarm waagerecht nach vorn, Daumenseite oben. Handtrainer (kleingeraete.md): zwei Griffe
# 11 cm, oben (Daumenseite) über eine Feder verbunden; der Griff an der Handfläche bleibt, der Griff in den Fingern
# kommt beim Drücken von 6 cm Abstand bis an ihn heran; die Finger öffnen und schließen mit (faustR).
HG_R = 0.012
HG_OFFEN = 0.5


def hg_pose(gap):
    p = curl_arm(ef_stand(), 'R', 90.0, 90.0)
    g, n, a = grip(p, 'R'), palm(p, 'R'), grip_axis(p, 'R')
    p1 = [g[i] - 0.01 * n[i] for i in range(3)]
    p2 = [p1[i] + (gap + 2 * HG_R) * n[i] for i in range(3)]
    pts = {'HA1': [p1[i] - 0.055 * a[i] for i in range(3)], 'HA2': [p1[i] + 0.055 * a[i] for i in range(3)],
           'HB1': [p2[i] - 0.055 * a[i] for i in range(3)], 'HB2': [p2[i] + 0.055 * a[i] for i in range(3)]}
    pts['HC'] = [(pts['HA1'][i] + pts['HB1'][i]) / 2 - 0.03 * a[i] for i in range(3)]
    for k, v in pts.items():
        p.update({k + 'x': round(v[0], 4), k + 'y': round(v[1], 4), k + 'z': round(v[2], 4)})
    return dict(p, faustR=round(1.0 - HG_OFFEN * gap / 0.06, 3))


def hg_props():
    c, m = '#C8283A', '#8C93A0'
    return [G.rohr('p:HA1', 'p:HA2', HG_R, c), G.rohr('p:HB1', 'p:HB2', HG_R, c),
            G.rohr('p:HA1', 'p:HC', 0.004, m, 0.8), G.rohr('p:HB1', 'p:HC', 0.004, m, 0.8),
            {'t': 'ball', 'r': 0.012, 'pt': 'HC', 'color': m}]


_HG, _HG_SEQ = track(hg_pose, ('A', 0.06), [('Z', 14, 0.0), ('Z2', 14, 0.0), ('A', 29, 0.06)])
mv('ex-hand-grip', _HG,
   ('Stand, Fersen 25 cm, Knie locker; rechter Ellbogen 90°, Unterarm waagerecht vor dem Körper (Hand 110 cm), Daumenseite '
    'oben; Handtrainer in der Hand (Griffe 11 cm, offen 6 cm auseinander); linker Arm hängt.',
    {'Z': 'Drücken: die Finger schließen, die Griffe kommen von 6 cm bis aneinander; halten.',
     'A': 'Langsam öffnen.'},
    'Unterarm, Handgelenk gerade.', 'Füße flach am Boden.'),
   seq_of(_HG_SEQ), cam_front_right(30, 1.10, dist=2.2, target=(0.0, -0.25, 1.05)), props=hg_props(),
   soll={'A': {'ellbogenR': 90, 'griffR': {'xyz': (None, None, 110 + STAND_DZ), 'tol': 4}}})


# ---------- #2846 Curls am oberen Kabelzug ----------
# Doppelturm, Rollen 175 cm; Oberarme waagerecht seitlich (Schulterhöhe), Untergriff (Handflächen nach oben bzw. zum
# Kopf). Beugen nach oben innen bis 145°: Griffe 163 cm, 20 cm neben der Körpermitte (neben dem Kopf).
HCC_FLEX = 145.0


def hcc_pose(v):
    p = ef_stand()
    for sd, sx in (('L', 1), ('R', -1)):
        p = curl_arm(p, sd, HCC_FLEX * v, 0.0, upper=[sx, 0.0, 0.0], bend=[0.0, 0.0, 1.0])
    return p


_HCC, _HCC_SEQ = track(hcc_pose, ('A', 0.0), [('O', 24, 1.0), ('O2', 14, 1.0), ('A', 43, 0.0)])
mv('ex-high-cable-curls', _HCC,
   ('Doppelkabelzug, Rollen 175 cm, D-Griffe. Stand mittig, Fersen 25 cm, Knie locker; Arme seitlich gestreckt auf '
    'Schulterhöhe (145 cm, Griffe 77 cm seitlich), Untergriff.',
    {'O': 'Unterarme kippen nach innen oben, Ellbogen 145°; Griffe neben den Kopf (163 cm, 20 cm seitlich); 0,6 s halten.',
     'A': 'Strecken bis die Arme wieder gerade seitlich zeigen.'},
    'Oberarme waagerecht, Rumpf.', 'Füße flach am Boden.'),
   seq_of(_HCC_SEQ), cam_front_right(0, 1.50, dist=4.2, target=(0.0, 0.0, 1.30)),
   props=CX['cable_props'](_HCC['A'], 1.75, 0.0),
   soll={'A': {'ellbogenR': (0, 3), 'griffR': {'xyz': (-77, None, 141 + STAND_DZ), 'tol': 4}},
         'O': {'ellbogenR': HCC_FLEX, 'griffR': {'xyz': (-20, None, 160 + STAND_DZ), 'tol': 4}}})


# ---------- #2847 Kurzhantelcurl auf der Schrägbank ----------
_IDC, _IDC_SEQ = track(lambda v: ib_pose(v, v), ('A', 0.0), [('O', 24, 1.0), ('O2', 7, 1.0), ('A', 51, 0.0)])
mv('ex-incline-dumbbell-curl', _IDC,
   ('Hantelbank Lehne 45°, Sitz 15°: Gesäß in der Ecke, Rücken und Hinterkopf an der Lehne, Füße flach; zwei '
    'Kurzhanteln 10 kg, Handflächen nach vorn, Arme hängen senkrecht (Hanteln 31 cm).',
    {'O': 'Beide Ellbogen beugen auf 135°, die Hanteln steigen im Bogen nach vorn oben vor die Schultern (87 cm); kurz '
          'halten.',
     'A': 'Langsam senken bis zur vollen Streckung, Bizeps gedehnt.'},
    'Schultern an der Lehne, Oberarme senkrecht.', 'Füße flach am Boden.'),
   seq_of(_IDC_SEQ), IB_CAM, props=ib_props(), soll=IB_SOLL)


# ---------- #2848 Hammer Curls auf der Schrägbank ----------
_IHC, _IHC_SEQ = track(lambda v: ib_pose(v, v, turn=90.0), ('A', 0.0), [('O', 24, 1.0), ('O2', 7, 1.0), ('A', 41, 0.0)])
mv('ex-incline-hammer-curls', _IHC,
   ('Hantelbank Lehne 45°, Sitz 15°: Gesäß in der Ecke, Rücken und Hinterkopf an der Lehne, Füße flach; zwei '
    'Kurzhanteln 10 kg im Neutralgriff (Daumen oben), Arme hängen senkrecht.',
    {'O': 'Beide Ellbogen beugen auf 135°, die Hanteln steigen im Halbkreis vor die Schultern (87 cm), ohne dass die '
          'Hände drehen; kurz halten.',
     'A': 'Senken bis zur vollen Streckung.'},
    'Oberarme senkrecht, Hand dreht nicht.', 'Füße flach am Boden.'),
   seq_of(_IHC_SEQ), IB_CAM, props=ib_props(), soll=IB_SOLL)


# ---------- #2849 Curl auf der Schrägbank mit abgespreizten Armen ----------
# Oberarme 15° abgespreizt; gebeugt wird nach vorn außen (65° aus der Vorwärtsrichtung), bis 125°: Hanteln 86 cm,
# 25 cm außerhalb der Schultern.
IBI_FLEX, IBI_BEND = 125.0, 65.0


def ibi_pose(v):
    p = ib_base()
    a = math.radians(IBI_BEND)
    for sd, sx in (('R', -1), ('L', 1)):
        p = curl_arm(p, sd, IBI_FLEX * v, 0.0, out=15, bend=[sx * math.sin(a), -math.cos(a), 0.0])
    return p


_IBI, _IBI_SEQ = track(ibi_pose, ('A', 0.0), [('O', 24, 1.0), ('O2', 7, 1.0), ('A', 51, 0.0)])
mv('ex-incline-inner-biceps-curl', _IBI,
   ('Hantelbank Lehne 45°, Sitz 15°: Rücken und Hinterkopf an der Lehne, Füße flach; zwei Kurzhanteln 10 kg im '
    'Untergriff, Arme hängen 15° abgespreizt (Hanteln 32 cm, 16 cm außerhalb der Schultern).',
    {'O': 'Beide Ellbogen beugen auf 125°, die Hanteln steigen im Bogen nach vorn außen bis 86 cm, 25 cm außerhalb '
          'der Schultern; kurz halten.',
     'A': 'Langsam senken bis zur vollen Streckung.'},
    'Oberarme 15° abgespreizt, Schultern an der Lehne.', 'Füße flach am Boden.'),
   seq_of(_IBI_SEQ), cam_front_right(0, 0.90, dist=3.0, target=(0.0, 0.15, 0.70)), props=ib_props(),
   soll={'A': {'ellbogenR': (0, 3), 'griffR': {'xyz': (None, None, 33), 'tol': 4}},
         'O': {'ellbogenR': IBI_FLEX, 'griffR': {'xyz': (-16.5 - 25, None, 86), 'tol': 3}}})


# ---------- #2850 Kong Curl ----------
# Unterarme 45° einwärts gedreht (turn 135, zwischen Neutral- und Obergriff), Ellbogen 15° gebeugt. Der arbeitende
# Arm beugt nach vorn innen (35° aus der Vorwärtsrichtung) bis 115°, der Oberarm geht 10° vor: die Hantel kommt
# genau vor die Brustmitte (130 cm, 15 cm vor dem Brustbein).
KG_FLEX0, KG_FLEX, KG_IN = 15.0, 115.0, 35.0


def kg_arm(p, sd, v):
    sx = 1 if sd == 'L' else -1
    a = math.radians(KG_IN)
    return curl_arm(p, sd, KG_FLEX0 + (KG_FLEX - KG_FLEX0) * v, 135.0, fwd=10.0 * v,
                    bend=[-sx * math.sin(a), -math.cos(a), 0.0])


_KG, _KG_SEQ = track(lambda v: kg_arm(kg_arm(ef_stand(), 'R', v[0]), 'L', v[1]), ('A', (0.0, 0.0)),
                     [('RO', 24, (1.0, 0.0)), ('M', 36, (0.0, 0.0)), ('LO', 24, (0.0, 1.0)), ('A', 36, (0.0, 0.0))])
mv('ex-kong-curl', _KG,
   ('Stand, Fersen 25 cm, Knie locker; zwei Kurzhanteln 10 kg, Unterarme 45° einwärts gedreht (zwischen Hammer- und '
    'Obergriff), Ellbogen 15° gebeugt, Hanteln 82 cm.',
    {'RO': 'Rechte Hantel mit dem Daumen voran schräg zur Brustmitte: Ellbogen 115°, Hantel 130 cm, 15 cm vor dem '
           'Brustbein.',
     'M': 'Zurück in die Ausgangslage.',
     'LO': 'Links genauso.',
     'A': 'Zurück.'},
    'Rumpf, Oberarm der ruhenden Seite.', 'Füße flach am Boden.'),
   seq_of(_KG_SEQ), cam_front_right(0, 1.20, dist=3.0, target=(0.0, -0.05, 1.10)),
   props=dumbbell('L', 10) + dumbbell('R', 10),
   soll={'A': {'ellbogenR': KG_FLEX0, 'griffR': {'xyz': (None, None, 82 + STAND_DZ), 'tol': 4}},
         'RO': {'ellbogenR': KG_FLEX, 'griffR': {'xyz': (0, None, 130 + STAND_DZ), 'tol': 3}}})


# ---------- #2851 Bizepscurl liegend ----------
# Rückenlage auf der Flachbank (44 cm, längs, Kopf hinten); Oberarme hängen 45° seitlich nach unten neben der Bank
# (Ellbogen 35 cm), Arme gestreckt, Handflächen zur Decke. Unterarme drehen um die Ellbogen nach oben bis senkrecht
# (Ellbogen 135°).
LB_BASE = CX['lying'](0, (0.0, 0.44), feet_y=0.45)
LB_FLEX = 135.0


def lb_pose(v):
    p = LB_BASE
    for sd, sx in (('R', -1), ('L', 1)):
        p = curl_arm(p, sd, LB_FLEX * v, 0.0, upper=[sx * 0.7071, 0.0, -0.7071], bend=[0.0, 0.0, 1.0])
    return p


_LB, _LB_SEQ = track(lb_pose, ('A', 0.0), [('O', 24, 1.0), ('O2', 7, 1.0), ('A', 51, 0.0)])
mv('ex-lying-bicep-curl', _LB,
   ('Flachbank 44 cm, Rückenlage, Füße flach am Boden; Schultergelenke 56 cm am Bankrand; Oberarme hängen 45° seitlich '
    'nach unten neben der Bank (Ellbogen 35 cm); Arme gestreckt, Handflächen zur Decke, Kurzhanteln 8 kg 12 cm über dem '
    'Boden.',
    {'O': 'Unterarme drehen um die Ellbogen nach oben, bis sie senkrecht stehen (Ellbogen 135°); Hanteln 68 cm über den '
          'Ellbogen; kurz halten.',
     'A': 'Langsam zurück bis zur Streckung, Bizeps gedehnt.'},
    'Oberarme, Rücken auf der Bank.', 'Kopf, Schulterblätter, Gesäß auf der Bank, Füße am Boden.'),
   seq_of(_LB_SEQ), {'cam': [-0.9, -2.3, 1.3], 'target': [0.0, 0.35, 0.45], 'lens': 35}, ground='none',
   props=G.flachbank(0.0, 0.30) + dumbbell('L', 8) + dumbbell('R', 8),
   soll={'A': {'ellbogenR': (0, 3), 'schulterR': {'xyz': (None, None, 56), 'tol': 3},
               'griffR': {'xyz': (None, None, 12), 'tol': 4}},
         'O': {'ellbogenR': LB_FLEX, 'griffR': {'xyz': (None, None, 68), 'tol': 4}}})


# ---------- #2852 Curl liegend am Kabelzug ----------
# Rückenlage auf der Matte, Kopf hinten, Füße 45 cm vor der Hüfte und 40 cm vor dem Turm (Rolle 10 cm). Oberarme am
# Boden neben dem Rumpf (nach vorn zu den Füßen). Gestreckt läge die Stange in Becken und Oberschenkeln: sie beginnt bei
# Ellbogen 30° knapp über den Oberschenkeln (31 cm) und wandert im Bogen um die Ellbogen bis über die Schultern
# (Ellbogen 160°, 25 cm).
LC_BASE = CX['lying'](3.0, (0.0, 0.03), feet_y=0.45)   # Rücken des Modells auf dem Boden, nicht darin
LC_FLEX0, LC_FLEX, LC_HALF = 30.0, 160.0, 0.22
LC_ROLLE = [0.0, -0.85, 0.10]


def lc_pose(v, pt='BB'):
    p = LC_BASE
    flex = LC_FLEX0 + (LC_FLEX - LC_FLEX0) * v
    for sd, sx in (('R', -1), ('L', 1)):
        def arm(beta, q=p):
            b = math.radians(beta)
            return curl_arm(q, sd, flex, 0.0, fwd=90.0, out=8.0, bend=[sx * math.sin(b), 0.0, math.cos(b)],
                            axis=(1.0, 0.0, 0.0))
        lo, hi = -70.0, 70.0
        for _ in range(30):
            m = (lo + hi) / 2
            if sx * grip(arm(m), sd)[0] < LC_HALF:
                lo = m
            else:
                hi = m
        p = arm((lo + hi) / 2)
    gl, gr = grip(p, 'L'), grip(p, 'R')
    return dict(p, **{pt + 'x': 0.0, pt + 'y': round((gl[1] + gr[1]) / 2, 4), pt + 'z': round((gl[2] + gr[2]) / 2, 4)})


_LCC, _LCC_SEQ = track(lc_pose, ('A', 0.0), [('O', 24, 1.0), ('O2', 7, 1.0), ('A', 51, 0.0)])
mv('ex-lying-cable-curl', _LCC,
   ('Kabelturm am Fußende, Rolle tief (10 cm), gerade Stange. Rückenlage auf dem Boden, Füße flach 40 cm vor dem Turm, '
    'Knie gebeugt; Oberarme am Boden neben dem Rumpf; Untergriff, Handmitten 44 cm; Ellbogen 30° gebeugt, Stange knapp '
    'über Becken und Oberschenkeln (31 cm); das Seil läuft schräg zwischen den Knien zur Rolle.',
    {'O': 'Unterarme kippen nach oben hinten, die Stange steigt im Bogen über die Brust (höchster Punkt 47 cm) bis über '
          'die Schultern (Ellbogen 160°, 25 cm); kurz halten.',
     'A': 'Langsam zurück bis über die Oberschenkel.'},
    'Oberarme am Boden, Rumpf, Beine.', 'Kopf, Rücken und Füße am Boden.'),
   seq_of(_LCC_SEQ), {'cam': [-1.5, -1.3, 1.3], 'target': [0.0, 0.05, 0.20], 'lens': 35}, ground='none',
   props=turm_vorn(LC_ROLLE, 'p:BB', round(math.dist(LC_ROLLE, [_LCC['A']['BB' + k] for k in 'xyz']), 4), last=2)
   + kabel_stange(),
   soll={'A': {'ellbogenR': LC_FLEX0, 'griffR': {'xyz': (None, None, 31), 'tol': 3}},
         'O': {'ellbogenR': LC_FLEX, 'griffR': {'xyz': (None, None, 24), 'tol': 3}}})


# ---------- #2853 Enger Stangencurl liegend am oberen Kabelzug ----------
# Flachbank längs vor dem Turm (Kopfende), Kopf 30 cm vor dem Turm, Rolle hoch (210 cm). Oberarme senkrecht nach oben
# (leicht einwärts, Untergriff 20 cm), Arme gestreckt; Unterarme beugen zum Kopf, bis die Stange über der Stirn auf
# 65 cm steht (Ellbogen 132°). Die Schultern der Figur liegen 3 cm tiefer als in der Doku (53 statt 56 cm).
LP_FLEX, LP_HALF = 132.0, 0.10


def lp_pose(v, pt='BB'):
    p = LB_BASE
    for sd, sx in (('R', -1), ('L', 1)):
        S = joint(p, 'upperarm' + sd)
        k = (abs(S[0]) - LP_HALF) / CA['_arm_len'](sd)
        up = [-sx * k, 0.0, math.sqrt(1 - k * k)]

        def arm(beta, q=p, up=up, sx=sx, sd=sd):
            b = math.radians(beta)
            return curl_arm(q, sd, LP_FLEX * v, 0.0, upper=up, bend=[sx * math.sin(b), math.cos(b), 0.0],
                            axis=(1.0, 0.0, 0.0))
        if v < 1e-3:
            p = arm(0.0)
            continue
        lo, hi = -70.0, 70.0
        for _ in range(30):
            m = (lo + hi) / 2
            if sx * grip(arm(m), sd)[0] < LP_HALF:
                lo = m
            else:
                hi = m
        p = arm((lo + hi) / 2)
    gl, gr = grip(p, 'L'), grip(p, 'R')
    return dict(p, **{pt + 'x': 0.0, pt + 'y': round((gl[1] + gr[1]) / 2, 4), pt + 'z': round((gl[2] + gr[2]) / 2, 4)})


_LP, _LP_SEQ = track(lp_pose, ('A', 0.0), [('O', 24, 1.0), ('O2', 7, 1.0), ('A', 51, 0.0)])
LP_KOPF = joint(LB_BASE, 'head')[1] + 0.25
LP_ROLLE = [0.0, round(LP_KOPF + 0.30, 3), 2.10]
mv('ex-lying-close-grip-bar-curl-on-high-pulley', _LP,
   ('Flachbank 44 cm längs vor dem Kabelturm, Rolle hoch (210 cm), gerade Stange. Rückenlage, Kopf 30 cm vor dem Turm, '
    'Füße flach am Boden; Oberarme senkrecht nach oben (Ellbogen 85 cm); Arme gestreckt, Untergriff, Handmitten 20 cm, '
    'Stange 118 cm; das Seil läuft schräg nach oben hinten zur Rolle.',
    {'O': 'Unterarme beugen zum Kopf, die Stange kommt im Bogen um die Ellbogen über die Stirn (65 cm, Ellbogen 132°); '
          'kurz halten.',
     'A': 'Langsam strecken.'},
    'Oberarme senkrecht.', 'Kopf, Schulterblätter, Gesäß auf der Bank, Füße am Boden.'),
   seq_of(_LP_SEQ), {'cam': [-2.6, 0.45, 0.80], 'target': [0.0, 0.50, 0.85], 'lens': 35}, ground='none',
   props=G.flachbank(0.0, 0.30)
   + turm_hinten(LP_ROLLE, 'p:BB', round(math.dist(LP_ROLLE, [_LP['A']['BB' + k] for k in 'xyz']), 4), last=3)
   + kabel_stange(),
   soll={'A': {'ellbogenR': (0, 3), 'schulterR': {'xyz': (None, None, 56), 'tol': 3},
               'griffR': {'xyz': (None, None, 118 - 3), 'tol': 3}},
         'O': {'ellbogenR': LP_FLEX, 'griffR': {'xyz': (None, None, 65 - 3), 'tol': 3}}})


# ---------- #2854 Kurzhantelcurls liegend ----------
# Wie #2851; unten hängen die Arme gestreckt, die Hantelscheiben 5 cm über dem Boden (Griffmitte 10 cm).
_LDC, _LDC_SEQ = track(lb_pose, ('A', 0.0), [('O', 24, 1.0), ('O2', 7, 1.0), ('A', 51, 0.0)])
mv('ex-lying-dumbbell-curls', _LDC,
   ('Flachbank 44 cm, Rückenlage, Füße flach am Boden; Oberarme hängen 45° seitlich nach unten neben der Bank '
    '(Ellbogen 35 cm); Arme gestreckt, Handflächen zur Decke, Kurzhanteln 8 kg, Scheiben 5 cm über dem Boden.',
    {'O': 'Unterarme drehen um die Ellbogen nach oben bis senkrecht (Ellbogen 135°); Hanteln über den Ellbogen; kurz '
          'halten.',
     'A': 'Senken bis zur Streckung, die Hanteln setzen nicht auf.'},
    'Ellbogen, Rücken auf der Bank.', 'Kopf, Schulterblätter, Gesäß auf der Bank, Füße am Boden.'),
   seq_of(_LDC_SEQ), {'cam': [-0.9, -2.3, 1.3], 'target': [0.0, 0.35, 0.45], 'lens': 35}, ground='none',
   props=G.flachbank(0.0, 0.30) + dumbbell('L', 8) + dumbbell('R', 8),
   soll={'A': {'ellbogenR': (0, 3), 'griffR': {'xyz': (None, None, 5 + 5), 'tol': 2}},
         'O': {'ellbogenR': LB_FLEX, 'griffR': {'xyz': (None, None, 68 - 3), 'tol': 3}}})


# ---------- #2855 Langhantelcurl bäuchlings auf der hohen Bank ----------
# Bauchlage auf der hohen Flachbank (Polster oben 80 cm, wie #2623 mit 70 cm), Kopf nach vorn (−y) über dem Bankende,
# Schultergelenke 8 cm vor dem Polsterende und 11 cm über dem Polster (91 cm); Arme hängen senkrecht, Langhantel 20 kg
# ohne Scheiben im Untergriff 48 cm. Beugen nach vorn bis die Stange vor der Stirn 80 cm hoch steht.
HB_TOP, HB_BENCH_Y, HB_HALF = 0.80, 0.20, 0.24


def hb_body():
    from ablauf_lib import body
    from lib import tilt
    p = tilt(body((0.0, 0.0, 1.0), 0.0, head=0.0), gx=90.0)
    S = [(joint(p, 'upperarmL')[i] + joint(p, 'upperarmR')[i]) / 2 for i in range(3)]
    front = HB_BENCH_Y - 0.61
    return dict(p, dy=p['dy'] + (front - 0.08) - S[1], dz=p['dz'] + HB_TOP + 0.11 - S[2])


HB_BASE = hb_body()


def hb_flex(z):
    lo, hi = 60.0, 175.0
    for _ in range(40):
        m = (lo + hi) / 2
        if grip(bar_arms(HB_BASE, m, HB_HALF), 'R')[2] < z:
            lo = m
        else:
            hi = m
    return round((lo + hi) / 2, 1)


HB_FLEX = hb_flex(0.80)
_HB, _HB_SEQ = track(lambda v: bar_arms(HB_BASE, HB_FLEX * v, HB_HALF), ('A', 0.0),
                     [('O', 24, 1.0), ('O2', 7, 1.0), ('A', 51, 0.0)])
mv('ex-lying-high-bench-barbell-curl', _HB,
   ('Hohe Flachbank 80 cm; Bauchlage, Kopf über dem Bankende, Schultergelenke 8 cm vor dem Polsterende (91 cm hoch), '
    'Beine gestreckt auf der Bank; Langhantel 20 kg im Untergriff 48 cm, Arme hängen senkrecht (Stange 30 cm).',
    {'O': f'Stange im Bogen um die Ellbogen nach vorn oben bis vor die Stirn (80 cm, Ellbogen {HB_FLEX:.0f}°); kurz '
          'halten.',
     'A': 'Langsam senken bis zur Streckung.'},
    'Oberarme senkrecht, Brust auf der Bank.', 'Brust auf dem Polster.'),
   seq_of(_HB_SEQ), {'cam': [-2.6, -1.9, 0.90], 'target': [0.0, -0.30, 0.62], 'lens': 35}, ground='none',
   props=G.flachbank(0.0, HB_BENCH_Y, oben=HB_TOP) + barbell(None),
   soll={'A': {'ellbogenR': (0, 3), 'schulterR': {'xyz': (None, None, 91), 'tol': 2},
               'griffR': {'xyz': (None, None, 30), 'tol': 2}},
         'O': {'ellbogenR': HB_FLEX, 'griffR': {'xyz': (None, None, 80), 'tol': 2}}})


# ---------- #2856 Kurzhantelcurl in Rückenlage ----------
_LSD, _LSD_SEQ = track(lb_pose, ('A', 0.0), [('O', 24, 1.0), ('O2', 7, 1.0), ('A', 41, 0.0)])
mv('ex-lying-supine-dumbbell-curl', _LSD,
   ('Flachbank 44 cm, Rückenlage, Füße flach am Boden; Oberarme hängen 45° seitlich nach unten neben der Bank '
    '(Ellbogen 35 cm); Arme gestreckt, Handflächen zur Decke, Kurzhanteln 8 kg.',
    {'O': 'Unterarme drehen um die Ellbogen nach oben bis senkrecht (Ellbogen 135°), Hanteln über den Ellbogen; kurz '
          'halten.',
     'A': 'Ohne Schwung senken bis zur Streckung.'},
    'Oberarme, Rücken auf der Bank.', 'Kopf, Schulterblätter, Gesäß auf der Bank, Füße am Boden.'),
   seq_of(_LSD_SEQ), {'cam': [-0.9, -2.3, 1.3], 'target': [0.0, 0.35, 0.45], 'lens': 35}, ground='none',
   props=G.flachbank(0.0, 0.30) + dumbbell('L', 8) + dumbbell('R', 8),
   soll={'A': {'ellbogenR': (0, 3), 'griffR': {'xyz': (None, None, 12), 'tol': 3}},
         'O': {'ellbogenR': LB_FLEX, 'griffR': {'xyz': (None, None, 68 - 3), 'tol': 3}}})


# ---------- Bizepsmaschine (stapelmaschine-oberkoerper.md) für #2857 und #2858 ----------
# Sitz, Oberarme auf dem 45°-Pult wie an der Scott-Bank, aber 7 cm tiefer: Ellbogen auf der Drehachse 92 cm. Ein
# Hebel je Seite dreht um die Achse in Flucht der Ellbogen; zwischen den Hebeln die Griffstange (Untergriff 36 cm).
# Ellbogen 15° → Griffe 75 cm; Beugen bis die Griffe 120 cm hoch stehen.
BM_DROP = 0.07
BM_HALF = 0.18
BM_LEVER_X = 0.30


def bm_body():
    return bench_sit(PR_LEAN, hip_z=PR_HIP - BM_DROP, feet_x=0.20, ank_y=-0.30)


def bm_pose(flex):
    return bar_arms(bm_body(), flex, BM_HALF, 0.0, fwd=45.0)


BM_AXIS = [round((joint(bm_pose(15.0), 'forearmR')[i] + joint(bm_pose(15.0), 'forearmL')[i]) / 2, 4) for i in range(3)]


def bm_flex(z):
    lo, hi = 20.0, 160.0
    for _ in range(40):
        m = (lo + hi) / 2
        if grip(bm_pose(m), 'R')[2] < z:
            lo = m
        else:
            hi = m
    return round((lo + hi) / 2, 1)


BM_FLEX0 = 15.0
BM_FLEX1 = bm_flex(1.20)


def bizeps_maschine():
    top = (PR_TOP[0], PR_TOP[1] - BM_DROP)
    ty, tz = top
    c = [0.0, ty + 0.175 * PR_D[1] - 0.03 * PR_N[1], tz + 0.175 * PR_D[2] - 0.03 * PR_N[2]]
    out = [G.kipp_quader(c, (0.28, 0.03, 0.175), -45.0, '#1A1C22')]                  # Pult
    by, bz = ty + 0.35 * PR_D[1], tz + 0.35 * PR_D[2]
    out.append(G.rohr([0.0, by + 0.10, 0.0], [0.0, c[1] + 0.03, c[2] - 0.03], 0.035, G.TURM))
    sy, sz = ty + 0.25, PR_SEAT - BM_DROP                                                # Sitz
    out.append(G.quader(-0.175, 0.175, sy - 0.175, sy + 0.175, sz - 0.06, sz, '#1A1C22'))
    out.append(G.rohr([0.0, sy, 0.0], [0.0, sy, sz - 0.06], 0.035, G.TURM))
    out.append(G.quader(-0.40, 0.40, by - 0.30, sy + 0.25, 0.0, 0.05, '#16181D'))       # Grundrahmen
    ax, ay, az = BM_AXIS
    for sx in (-1, 1):
        x = sx * BM_LEVER_X
        out.append(G.rohr([x, ay, az], [sx * 0.42, ay, az], 0.03, G.TURM))             # Lagerbock außen
        out.append(G.rohr([sx * 0.42, ay, az], [sx * 0.42, ay, 0.0], 0.03, G.TURM))
        out.append({'t': 'line', 'from': [x - sx * 0.02, ay, az], 'to': [x + sx * 0.03, ay, az], 'r': 0.06,
                    'color': '#2A2E37'})                                                  # Nockenscheibe
        out.append(G.rohr([x, ay, az], {'at': 'p:BB', 'off': [x, 0.0, 0.0]}, 0.018, '#B8BEC8', 0.8))   # Hebel
    out.append(G.rohr({'at': 'p:BB', 'off': [-BM_LEVER_X, 0.0, 0.0]}, {'at': 'p:BB', 'off': [BM_LEVER_X, 0.0, 0.0]},
                      0.016, '#B8BEC8', 0.9))                                             # Griffstange
    for sx in (-1, 1):
        out.append(G.rohr({'at': 'p:BB', 'off': [sx * 0.22, 0.0, 0.0]}, {'at': 'p:BB', 'off': [sx * 0.12, 0.0, 0.0]},
                          0.019, '#2B2F38'))                                              # Griffbezug
    out.append(G.quader(0.45, 0.75, by - 0.20, by + 0.20, 0.0, 1.45, G.TURM))           # Gewichtsstapel (Abdeckung)
    return out


BM_CAM = {'cam': [-2.3, -1.93, 1.3], 'target': [0.0, -0.35, 0.90], 'lens': 40}     # rechts vorn 50°
BM_SOLL = {'A': {'ellbogenR': (15, 3), 'ellbogenL': (15, 3), 'griffR': {'xyz': (None, None, 75), 'tol': 3}},
           'O': {'ellbogenR': BM_FLEX1, 'ellbogenL': BM_FLEX1, 'griffR': {'xyz': (None, None, 120), 'tol': 2}}}


# ---------- #2857 Bizepsmaschine ----------
_BMC, _BMC_SEQ = track(lambda v: bm_pose(BM_FLEX0 + (BM_FLEX1 - BM_FLEX0) * v), ('A', 0.0),
                       [('O', 24, 1.0), ('O2', 7, 1.0), ('A', 41, 0.0)])
mv('ex-machine-bicep-curl', _BMC,
   ('Bizepsmaschine: Sitz, Oberkörper 20° vor, Oberarme auf dem 45°-Pult, Ellbogen auf der Drehachse (92 cm); '
    'Griffstange im Untergriff 36 cm, Ellbogen 15°, Griffe 75 cm.',
    {'O': f'Beugen: der Hebel dreht um die Achse, die Griffe steigen im Kreisbogen bis 120 cm (Ellbogen '
          f'{BM_FLEX1:.0f}°); kurz halten.',
     'A': 'Ohne Schwung senken bis Ellbogen 15°; der Stapel setzt nicht ab.'},
    'Oberarme auf dem Pult, Gesäß auf dem Sitz.', 'Füße flach am Boden.'),
   seq_of(_BMC_SEQ), BM_CAM, props=bizeps_maschine(), soll=BM_SOLL)


# ---------- #2858 Preacher Curls an der Maschine ----------
_BMP, _BMP_SEQ = track(lambda v: bm_pose(BM_FLEX0 + (BM_FLEX1 - BM_FLEX0) * v), ('A', 0.0),
                       [('O', 24, 1.0), ('O2', 7, 1.0), ('A', 51, 0.0)])
mv('ex-machine-preacher-curls', _BMP,
   ('Bizepsmaschine, Pult 45°: Sitz so, dass die Ellbogen auf der Drehachse liegen (92 cm), Oberkörper 20° vor; '
    'Griffstange im Untergriff 36 cm, Arme 15° gebeugt, Griffe 75 cm.',
    {'O': f'Griffe im Kreisbogen um die Drehachse bis 120 cm (Ellbogen {BM_FLEX1:.0f}°); kurz halten.',
     'A': 'Langsam senken bis Ellbogen 15°; der Gewichtsstapel setzt nicht ab.'},
    'Oberarme auf dem Pult, Gesäß auf dem Sitz.', 'Füße flach am Boden.'),
   seq_of(_BMP_SEQ), BM_CAM, props=bizeps_maschine(), soll=BM_SOLL)


# ---------- #2859 Einarmiger Kurzhantel-Preacher-Curl ----------
# Scott-Bank wie #2871; der rechte Oberarm liegt mittig auf dem Polster (in der Polsterebene nach innen geschwenkt,
# Ellbogen 3 cm rechts der Mitte), die linke Hand liegt auf dem rechten Ellbogen. Kurzhantel 10 kg im Untergriff,
# Ellbogen 15 → 125°: Hantel 88 → 131 cm (der nach innen geschwenkte Oberarm liegt flacher, der Ellbogen höher).
def osp_upper():
    S = joint(pr_body(), 'upperarmR')
    lo, hi = 0.0, 2.0
    for _ in range(40):
        a = (lo + hi) / 2
        u = _n([a, PR_D[1], PR_D[2]])
        if S[0] + 0.29 * u[0] < -0.03:
            lo = a
        else:
            hi = a
    return _n([(lo + hi) / 2, PR_D[1], PR_D[2]])


OSP_U = osp_upper()


def osp_pose(v, sd='R'):
    flex = PR_FLEX0 + (PR_FLEX1 - PR_FLEX0) * v
    p = curl_arm(pr_body(), 'R', flex, 0.0, upper=OSP_U, bend=list(PR_N))
    E = joint(p, 'forearmR')
    return CA['arm_exact'](p, 'L', [E[i] + 0.06 * PR_N[i] + (0.02 if i == 0 else 0.0) for i in range(3)],
                           [1.0, -0.2, -0.6])


_OSP, _OSP_SEQ = track(osp_pose, ('A', 0.0), [('O', 24, 1.0), ('O2', 7, 1.0), ('A', 51, 0.0)])
mv('ex-one-arm-dumbbell-preacher-curl', _OSP,
   ('Scott-Bank: Sitz 64 cm, Oberkörper 20° vor, Achsel an der Oberkante des Polsters; der rechte Oberarm liegt mittig '
    'auf dem Polster; die linke Hand liegt auf dem rechten Ellbogen; Kurzhantel 10 kg im Untergriff, Ellbogen 15°, '
    'Hantel 88 cm.',
    {'O': 'Ellbogen beugt 15 → 125°, die Hantel steigt im Bogen um den Ellbogen bis 131 cm; kurz halten.',
     'A': 'Ohne Schwung senken bis 15° vor der Streckung.'},
    'Oberarm auf dem Polster, linke Hand am Ellbogen, Rumpf.', 'Füße flach am Boden.'),
   seq_of(_OSP_SEQ), cam_front_right(65, 1.10, target=(0.0, -0.40, 0.90)),
   props=scott_bank(PR_TOP, PR_SEAT) + dumbbell('R', 10),
   soll={'A': {'ellbogenR': (15, 3), 'griffR': {'xyz': (None, None, 88), 'tol': 3}},
         'O': {'ellbogenR': (125, 3), 'griffR': {'xyz': (None, None, 131), 'tol': 3}}})


# ---------- #2860 Einarmiger Kettlebell-Curl ----------
# Stand, Fersen 40 cm; rechte Hand im Untergriff am Henkel (Henkel quer), die Kugel hängt unter der Hand. Oberarm 18°
# vor (die Kugel hängt vor dem Oberschenkel), beim Beugen 10°. Gebeugt wird bis 119°: dann liegt die hängende Kugel
# am Unterarm an (bei 138 cm Henkelhöhe stäke sie im Unterarm); Henkel 80 → 129 cm.
def okb_pose(flex):
    from ablauf_lunge import kb_at
    p = curl_arm(CX['stand'](0.0, KC2_FEET, 5.0), 'R', flex, 0.0, fwd=18.0 - 8.0 * min(flex, 90.0) / 90.0,
                 axis=(1.0, 0.0, 0.0))
    return kb_at(p, grip(p, 'R'), [1.0, 0.0, 0.0])


def okb_flex(z):
    lo, hi = 60.0, 150.0
    for _ in range(40):
        m = (lo + hi) / 2
        if okb_pose(m)['KBz'] + 0.0 < z - KB_DROP_EF:
            lo = m
        else:
            hi = m
    return round((lo + hi) / 2, 1)


from ablauf_lunge import KB_DROP as KB_DROP_EF
OKB_FLEX = 119.0
_OKB, _OKB_SEQ = track(lambda v: okb_pose(OKB_FLEX * v), ('A', 0.0), [('O', 24, 1.0), ('O2', 7, 1.0), ('A', 41, 0.0)])
mv('ex-one-handed-kettlebell-curls', _OKB,
   ('Stand, Fersen 40 cm, Knie locker; Kettlebell 12 kg in der rechten Hand, Untergriff am Henkel, Kugel hängt unter '
    'der Hand vor dem Oberschenkel (Henkel 80 cm); linker Arm hängt.',
    {'O': f'Ellbogen beugt auf {OKB_FLEX:.0f}°, der Henkel steigt im Halbkreis bis 129 cm, die Kugel hängt unter dem '
          'Handgelenk und liegt am Unterarm an; kurz halten.',
     'A': 'Langsam senken.'},
    'Rumpf, Oberarm.', 'Füße flach am Boden.'),
   seq_of(_OKB_SEQ), cam_front_right(30, 1.20), props=kc2_props(),
   soll={'A': {'ellbogenR': (0, 3), 'griffR': {'xyz': (None, None, 80 + STAND_DZ), 'tol': 5}},
         'O': {'ellbogenR': OKB_FLEX, 'griffR': {'xyz': (None, None, 129 + STAND_DZ), 'tol': 3}}})


# ---------- #2861 Curls am oberen Kabelzug im Obergriff ----------
def hco_pose(v):
    p = ef_stand()
    for sd, sx in (('L', 1), ('R', -1)):
        p = curl_arm(p, sd, HCC_FLEX * v, 180.0, upper=[sx, 0.0, 0.0], bend=[0.0, 0.0, 1.0])
    return p


_HCO, _HCO_SEQ = track(hco_pose, ('A', 0.0), [('O', 24, 1.0), ('O2', 7, 1.0), ('A', 41, 0.0)])
mv('ex-overhand-cable-curl', _HCO,
   ('Doppelkabelzug, Rollen 175 cm, D-Griffe. Stand mittig, Fersen 25 cm, Knie locker; Arme seitlich gestreckt auf '
    'Schulterhöhe (Griffe 77 cm seitlich), Obergriff (Handrücken nach oben).',
    {'O': 'Unterarme kippen nach innen oben, Ellbogen 145°; Hände neben die Schläfen (163 cm, 20 cm seitlich), '
          'Handgelenke gerade; kurz halten.',
     'A': 'Strecken, bis die Arme wieder gerade seitlich zeigen.'},
    'Oberarme waagerecht, Handgelenke gerade.', 'Füße flach am Boden.'),
   seq_of(_HCO_SEQ), cam_front_right(0, 1.50, dist=4.2, target=(0.0, 0.0, 1.30)),
   props=CX['cable_props'](_HCO['A'], 1.75, 0.0),
   soll={'A': {'ellbogenR': (0, 3), 'griffR': {'xyz': (-77, None, 141 + STAND_DZ), 'tol': 4}},
         'O': {'ellbogenR': HCC_FLEX, 'griffR': {'xyz': (-20, None, 160 + STAND_DZ), 'tol': 4}}})


# ---------- #2862 Curl am oberen Kabelzug über Kopf ----------
_OHC, _OHC_SEQ = track(hcc_pose, ('A', 0.0), [('O', 24, 1.0), ('O2', 14, 1.0), ('A', 43, 0.0)])
mv('ex-overhead-cable-curl', _OHC,
   ('Doppelkabelzug, Rollen 175 cm, D-Griffe. Stand mittig, Fersen 25 cm, Knie locker; Arme seitlich gestreckt auf '
    'Schulterhöhe (Griffe 77 cm seitlich), Untergriff.',
    {'O': 'Unterarme kippen nach innen oben, Ellbogen 145°; Griffe neben den Kopf (163 cm, 20 cm seitlich); 0,6 s halten.',
     'A': 'Strecken, bis die Arme wieder gerade seitlich zeigen.'},
    'Oberarme waagerecht.', 'Füße flach am Boden.'),
   seq_of(_OHC_SEQ), cam_front_right(0, 1.50, dist=4.2, target=(0.0, 0.0, 1.30)),
   props=CX['cable_props'](_OHC['A'], 1.75, 0.0),
   soll={'A': {'ellbogenR': (0, 3), 'griffR': {'xyz': (-77, None, 141 + STAND_DZ), 'tol': 4}},
         'O': {'ellbogenR': HCC_FLEX, 'griffR': {'xyz': (-20, None, 160 + STAND_DZ), 'tol': 4}}})


# ---------- #2863 Handgelenkstrecken mit Kurzhanteln über der Bank (Obergriff) ----------
# Kniestand wie #2819 (Unterarme der Länge nach auf dem Polster der quer stehenden Flachbank, Handgelenke an der vorderen
# Kante), Handrücken oben. Handgelenke 60° nach unten (zur Handfläche), dann 60° nach oben.
def kwo_pose(w, pt='BB', half=KW_HALF):
    p = kw_body(KW_LEAN)
    for sd in 'RL':
        S, E, W = kw_points(p, sd, half)
        pole = [E[i] - (S[i] + W[i]) / 2 for i in range(3)]
        p = arm_wrist(p, sd, W, pole, [0.0, 0.0, -1.0], round(w, 3))
    gl, gr = grip(p, 'L'), grip(p, 'R')
    return dict(p, **{pt + 'x': 0.0, pt + 'y': round((gl[1] + gr[1]) / 2, 4), pt + 'z': round((gl[2] + gr[2]) / 2, 4)})


KWO_SOLL = {'A': {'griffR': {'xyz': (None, None, 47), 'tol': 2}}, 'D': {'griffR': {'xyz': (None, None, 41), 'tol': 2}},
            'U': {'griffR': {'xyz': (None, None, 54), 'tol': 2}}}
KWO_CAM = cam_front_right(60, 0.75, dist=2.8, target=(0.0, KW_BENCH_Y, 0.50))
_KWD, _KWD_SEQ = track(lambda w: {k: x for k, x in kwo_pose(w).items() if not k.startswith('BB')}, ('A', 0.0),
                       [('D', 24, 60.0), ('U', 24, -60.0), ('U2', 10, -60.0), ('A', 14, 0.0)])
mv('ex-palms-down-dumbbell-wrist-curl-over-a-bench', _KWD,
   ('Flachbank quer, Kniestand dahinter, Gesäß über den Fersen; Oberkörper %d° vor, die Unterarme liegen parallel der '
    'Länge nach auf dem Polster (44 cm; Ellbogen an der hinteren, Handgelenke an der vorderen Kante); je Hand eine '
    'Kurzhantel 8 kg, Handrücken oben, Handgelenke gerade.' % round(KW_LEAN),
    {'D': 'Handgelenke sinken 60° nach unten, die Hanteln auf 41 cm.',
     'U': 'Handgelenke bis 60° nach oben strecken, die Hanteln auf 54 cm; kurz halten.',
     'A': 'Zurück, Handgelenke gerade.'},
    'Unterarme auf dem Polster, Oberkörper.', 'Knie und Fußrücken am Boden.'),
   seq_of(_KWD_SEQ), KWO_CAM,
   props=G.flachbank(0.0, KW_BENCH_Y, laengs='x') + dumbbell('L', 8) + dumbbell('R', 8),
   soll=KWO_SOLL)


# ---------- #2864 Handgelenkstrecken mit der Langhantel über der Bank (Obergriff) ----------
_KWB, _KWB_SEQ = track(lambda w: kwo_pose(w, half=0.20), ('A', 0.0),
                       [('D', 24, 60.0), ('U', 24, -60.0), ('U2', 10, -60.0), ('A', 14, 0.0)])
mv('ex-palms-down-wrist-curl-over-a-bench', _KWB,
   ('Flachbank quer, Kniestand dahinter, Gesäß über den Fersen; Oberkörper %d° vor, die Unterarme liegen parallel der '
    'Länge nach auf dem Polster (44 cm; Ellbogen an der hinteren, Handgelenke an der vorderen Kante); Langhantel 15 kg '
    'ohne Scheiben im Obergriff 40 cm, Handgelenke gerade.' % round(KW_LEAN),
    {'D': 'Handgelenke sinken 60° nach unten, die Stange auf 41 cm.',
     'U': 'Handgelenke bis 60° nach oben strecken, die Stange auf 54 cm; kurz halten.',
     'A': 'Zurück, Handgelenke gerade.'},
    'Unterarme auf dem Polster, Oberkörper.', 'Knie und Fußrücken am Boden.'),
   seq_of(_KWB_SEQ), KWO_CAM,
   props=G.flachbank(0.0, KW_BENCH_Y, laengs='x') + barbell(None),
   soll=KWO_SOLL)


# ---------- #2865 Handgelenkcurl mit der Langhantel über der Bank (Untergriff) ----------
def kwu_pose(w, pt='BB', half=KW_HALF):
    p = kw_body(KW_LEAN)
    for sd in 'RL':
        S, E, W = kw_points(p, sd, half)
        pole = [E[i] - (S[i] + W[i]) / 2 for i in range(3)]
        p = arm_wrist(p, sd, W, pole, [0.0, 0.0, 1.0], round(w, 3))
    gl, gr = grip(p, 'L'), grip(p, 'R')
    return dict(p, **{pt + 'x': 0.0, pt + 'y': round((gl[1] + gr[1]) / 2, 4), pt + 'z': round((gl[2] + gr[2]) / 2, 4)})


_KUB, _KUB_SEQ = track(lambda w: kwu_pose(w, half=0.20), ('A', 0.0),
                       [('D', 24, -60.0), ('U', 24, 60.0), ('U2', 10, 60.0), ('A', 14, 0.0)])
mv('ex-palms-up-barbell-wrist-curl-over-a-bench', _KUB,
   ('Flachbank quer, Kniestand dahinter, Gesäß über den Fersen; Oberkörper %d° vor, die Unterarme liegen parallel der '
    'Länge nach auf dem Polster (44 cm; Ellbogen an der hinteren, Handgelenke an der vorderen Kante); Langhantel ohne '
    'Scheiben im Untergriff 40 cm, Handgelenke gerade.' % round(KW_LEAN),
    {'D': 'Handgelenke sinken 60° nach unten, die Stange auf 41 cm.',
     'U': 'Handgelenke bis 60° nach oben beugen, die Stange auf 54 cm; kurz halten.',
     'A': 'Zurück, Handgelenke gerade.'},
    'Unterarme auf dem Polster, Oberkörper.', 'Knie und Fußrücken am Boden.'),
   seq_of(_KUB_SEQ), KWO_CAM,
   props=G.flachbank(0.0, KW_BENCH_Y, laengs='x') + barbell(None),
   soll=KWO_SOLL)


# ---------- #2866 Handgelenkcurl mit Kurzhanteln über der Bank (Untergriff) ----------
_KUD, _KUD_SEQ = track(lambda w: {k: x for k, x in kwu_pose(w).items() if not k.startswith('BB')}, ('A', 0.0),
                       [('D', 24, -60.0), ('U', 24, 60.0), ('U2', 10, 60.0), ('A', 14, 0.0)])
mv('ex-palms-up-dumbbell-wrist-curl-over-a-bench', _KUD,
   ('Flachbank quer, Kniestand dahinter, Gesäß über den Fersen; Oberkörper %d° vor, die Unterarme liegen parallel der '
    'Länge nach auf dem Polster (44 cm; Ellbogen an der hinteren, Handgelenke an der vorderen Kante); je Hand eine '
    'Kurzhantel 8 kg, Handflächen oben, Handgelenke gerade.' % round(KW_LEAN),
    {'D': 'Handgelenke sinken 60° nach unten, die Hanteln auf 41 cm.',
     'U': 'Handgelenke bis 60° nach oben beugen, die Hanteln auf 54 cm; kurz halten.',
     'A': 'Zurück, Handgelenke gerade.'},
    'Unterarme auf dem Polster, Oberkörper.', 'Knie und Fußrücken am Boden.'),
   seq_of(_KUD_SEQ), KWO_CAM,
   props=G.flachbank(0.0, KW_BENCH_Y, laengs='x') + dumbbell('L', 8) + dumbbell('R', 8),
   soll=KWO_SOLL)


# ---------- #2867 Scheiben-Kneifgriff ----------
# Stand; zwei 5-kg-Scheiben (Ø 23 cm, je 2 cm) aneinander auf einem Ständer neben dem rechten Bein, am oberen Rand
# gefasst: Finger außen, Daumen innen. Der rechte Arm hängt gestreckt, 10° abgespreizt, damit die Scheiben nicht am
# Oberschenkel schleifen. Angehoben wird 3 cm aus den Beinen (Knie 32 → 5°), gehalten, wieder abgesetzt.
PP_R, PP_D = 0.115, 0.02


def pp_pose(knee):
    p = curl_arm(ef_stand(knee), 'R', 0.0, 90.0, out=10.0)
    g = grip(p, 'R')
    return dict(p, PLx=round(g[0], 4), PLy=round(g[1], 4), PLz=round(g[2] + 0.01 - PP_R, 4))


_PP0 = pp_pose(32.0)


def pp_props():
    c = '#24272F'
    out = []
    for a, b in ((-PP_D, -0.001), (0.001, PP_D)):
        out.append({'t': 'line', 'from': {'at': 'p:PL', 'off': [a, 0.0, 0.0]}, 'to': {'at': 'p:PL', 'off': [b, 0.0, 0.0]},
                    'r': PP_R, 'color': c})
    x, y, z = _PP0['PLx'], _PP0['PLy'], _PP0['PLz'] - PP_R
    out.append(G.quader(x - 0.10, x + 0.10, y - 0.12, y + 0.12, z - 0.03, z, '#1A1C22'))          # Ablage
    out.append(G.rohr([x, y, 0.0], [x, y, z - 0.03], 0.025, G.TURM))
    out.append(G.quader(x - 0.15, x + 0.15, y - 0.15, y + 0.15, 0.0, 0.03, '#16181D'))
    return out


_PP, _PP_SEQ = track(pp_pose, ('A', 32.0), [('H', 19, 5.0), ('H2', 62, 5.0), ('A', 15, 32.0)])
mv('ex-plate-pinch', _PP,
   ('Stand, Knie 32° gebeugt; zwei Hantelscheiben 5 kg (Ø 23 cm) stehen aneinander auf einem Ständer neben dem '
    'rechten Bein; rechter Arm hängt gestreckt (10° abgespreizt), die Hand fasst die Scheiben am oberen Rand: Finger '
    'außen, Daumen innen (Rand 82 cm).',
    {'H': 'Aus den Beinen 3 cm hochheben (Knie 5°); Finger und Daumen pressen, Arm gestreckt; halten (im Clip 2,6 s).',
     'A': 'Absetzen.'},
    'Arm gestreckt, Rumpf.', 'Füße flach am Boden.'),
   seq_of(_PP_SEQ), cam_front_right(30, 0.80, dist=2.6, target=(-0.10, 0.0, 0.75)), props=pp_props(),
   soll={'A': {'ellbogenR': (0, 3), 'griffR': {'xyz': (None, None, 80), 'tol': 3}},
         'H': {'ellbogenR': (0, 3), 'griffR': {'xyz': (None, None, 83), 'tol': 3}}})


# ---------- #2868 Preacher Curl außenrotiert, #2869 innenrotiert ----------
# Scott-Bank, Sitz wie #2871; der Rumpf ist PRR_ROT nach links (außenrotiert) bzw. rechts (innenrotiert) gedreht, die
# Figur so verschoben, dass das rechte Schultergelenk an derselben Stelle über der Polsterkante bleibt. Der rechte
# Oberarm liegt der Länge nach auf dem Polster (45° nach vorn unten), um x_in nach innen bzw. außen in der
# Polsterebene geschwenkt; die Beugeebene ist um tilt aus der Polsternormalen gekippt (Unterarm leicht nach außen
# bzw. innen geneigt). Die linke Hand liegt flach oben auf der linken Polsterhälfte.
from ablauf_lib import turn as _turn
PRR_TRUNK = ['spine', 'chest', 'upperchest', 'neck', 'head'] + [b + s for s in 'LR' for b in ('clav', 'upperarm', 'forearm', 'hand')]


def prr_base(rot):
    p = pr_body()
    S0 = joint(p, 'upperarmR')
    q = _turn(p, PRR_TRUNK, rot, 'z')
    S1 = joint(q, 'upperarmR')
    return dict(q, dx=q['dx'] + S0[0] - S1[0], dy=q['dy'] + S0[1] - S1[1], dz=q['dz'] + S0[2] - S1[2])


def prr_pose(v, rot, swing, tilt):
    p = prr_base(rot)
    u = _n([swing, PR_D[1], PR_D[2]])
    t = math.radians(tilt)
    b = [-math.sin(t), PR_N[1] * math.cos(t), PR_N[2] * math.cos(t)]          # tilt > 0: nach außen (rechts = −x)
    p = curl_arm(p, 'R', PR_FLEX0 + (PR_FLEX1 - PR_FLEX0) * v, 0.0, upper=u, bend=b)
    tgt = [0.15, PR_TOP[0] + 0.12 * PR_D[1] + 0.04 * PR_N[1], PR_TOP[1] + 0.12 * PR_D[2] + 0.04 * PR_N[2]]
    return CA['arm_exact'](p, 'L', tgt, [1.0, 0.3, -0.5])


PRR_SOLL = {'A': {'ellbogenR': (15, 3), 'griffR': {'xyz': (None, None, 83), 'tol': 3}},
            'O': {'ellbogenR': (125, 3), 'griffR': {'xyz': (None, None, 129), 'tol': 3}}}
_PRE, _PRE_SEQ = track(lambda v: prr_pose(v, 20.0, 0.10, 15.0), ('A', 0.0), [('O', 24, 1.0), ('O2', 7, 1.0), ('A', 51, 0.0)])
mv('ex-preacher-curl-externally-rotated', _PRE,
   ('Scott-Bank: Sitz 64 cm, Oberkörper 20° vor und 20° nach links gedreht; rechter Oberarm der Länge nach auf der '
    'rechten Polsterhälfte, der Ellbogen zeigt etwas nach innen; linke Hand auf dem Polster; Kurzhantel 10 kg im '
    'Untergriff, Ellbogen 15°, Hantel 83 cm.',
    {'O': 'Ellbogen beugt 15 → 125°, der Unterarm leicht nach außen geneigt; die Hantel steigt im Bogen bis 129 cm; '
          'kurz halten.',
     'A': 'Senken bis 15° vor der Streckung; der Rumpf bleibt gedreht.'},
    'Drehung des Rumpfs, Oberarm auf dem Polster.', 'Füße flach am Boden.'),
   seq_of(_PRE_SEQ), cam_front_right(45, 1.10, target=(0.0, -0.40, 0.95)),
   props=scott_bank(PR_TOP, PR_SEAT) + dumbbell('R', 10),
   soll=PRR_SOLL)


# ---------- #2869 Preacher Curl innenrotiert ----------
_PRI, _PRI_SEQ = track(lambda v: prr_pose(v, -20.0, 0.30, -15.0), ('A', 0.0), [('O', 24, 1.0), ('O2', 7, 1.0), ('A', 51, 0.0)])
mv('ex-preacher-curl-internally-rotated', _PRI,
   ('Scott-Bank: Sitz 64 cm, Oberkörper 20° vor und 20° nach rechts gedreht; rechter Oberarm der Länge nach nahe der '
    'Polstermitte, der Ellbogen zeigt etwas nach außen; linke Hand auf dem Polster; Kurzhantel 10 kg im Untergriff, '
    'Ellbogen 15°, Hantel 85 cm.',
    {'O': 'Ellbogen beugt 15 → 125°, der Unterarm leicht nach innen geneigt; die Hantel steigt im Bogen bis 132 cm; '
          'kurz halten.',
     'A': 'Senken bis 15° vor der Streckung; der Rumpf bleibt gedreht.'},
    'Drehung des Rumpfs, Oberarm auf dem Polster.', 'Füße flach am Boden.'),
   seq_of(_PRI_SEQ), cam_front_right(45, 1.10, target=(0.0, -0.40, 0.95)),
   props=scott_bank(PR_TOP, PR_SEAT) + dumbbell('R', 10),
   soll={'A': {'ellbogenR': (15, 3), 'griffR': {'xyz': (None, None, 85), 'tol': 3}},
         'O': {'ellbogenR': (125, 3), 'griffR': {'xyz': (None, None, 132), 'tol': 3}}})


# ---------- #2870 Hammercurl an der Scott-Bank ----------
def osh_pose(v):
    flex = PR_FLEX0 + (PR_FLEX1 - PR_FLEX0) * v
    p = curl_arm(pr_body(), 'R', flex, 90.0, upper=OSP_U, bend=list(PR_N))
    E = joint(p, 'forearmR')
    return CA['arm_exact'](p, 'L', [E[i] + 0.06 * PR_N[i] + (0.02 if i == 0 else 0.0) for i in range(3)],
                           [1.0, -0.2, -0.6])


_OSH, _OSH_SEQ = track(osh_pose, ('A', 0.0), [('O', 24, 1.0), ('O2', 7, 1.0), ('A', 51, 0.0)])
mv('ex-preacher-hammer-dumbbell-curl', _OSH,
   ('Scott-Bank: Sitz 64 cm, Oberkörper 20° vor, Achsel an der Oberkante des Polsters; der rechte Oberarm liegt mittig '
    'auf dem Polster; die linke Hand liegt auf dem rechten Ellbogen; Kurzhantel 10 kg im Neutralgriff (Daumen oben), '
    'Ellbogen 15°.',
    {'O': 'Ellbogen beugt 15 → 125°, die Hantel steigt im Bogen um den Ellbogen, die Hand dreht nicht; kurz halten.',
     'A': 'Ohne Schwung senken bis 15° vor der Streckung.'},
    'Oberarm auf dem Polster, Hand dreht nicht.', 'Füße flach am Boden.'),
   seq_of(_OSH_SEQ), cam_front_right(65, 1.10, target=(0.0, -0.40, 0.90)),
   props=scott_bank(PR_TOP, PR_SEAT) + dumbbell('R', 10),
   soll={'A': {'ellbogenR': (15, 3), 'griffR': {'xyz': (None, None, 88), 'tol': 3}},
         'O': {'ellbogenR': (125, 3), 'griffR': {'xyz': (None, None, 131), 'tol': 3}}})


# ---------- #2871 Preacher Curl (SZ-Stange) ----------
# Scott-Bank wie #2818 (Sitz 64 cm, Ellbogen 99 cm); SZ-Stange an den äußeren Knicken (Griffmitten 50 cm), Ellbogen
# 15 → 125°: bei 45° Oberarm stehen die Unterarme dann fast senkrecht (140° läge über der Senkrechten zum Gesicht).
def psz_pose(v):
    return sz_twist(prb_pose(v, half=SZ_OUTER))


_PSZ, _PSZ_SEQ = track(psz_pose, ('A', 0.0), [('O', 29, 1.0), ('O2', 10, 1.0), ('A', 53, 0.0)])
mv('ex-preachercurl', _PSZ,
   ('Scott-Bank, Polster 45°, Oberkante 115 cm: Sitz 64 cm, Achseln an der Oberkante, Brust am Polster, Füße flach; '
    'Oberarme liegen ganz auf dem Polster (45° nach vorn unten), Ellbogen 99 cm; SZ-Stange 20 kg im Untergriff an den '
    'äußeren Knicken (Griffmitten 50 cm); Ellbogen 15°, Stange 83 cm.',
    {'O': 'Ellbogen beugt 15 → 125°, die Stange steigt im Bogen nach oben hinten bis 131 cm vor die Schultern, die '
          'Unterarme stehen fast senkrecht; 0,4 s halten.',
     'A': 'Langsam senken bis 15° vor der Streckung; die Oberarme heben sich nicht vom Polster.'},
    'Oberarme auf dem Polster, Rumpf, Gesäß auf dem Sitz.', 'Füße flach am Boden.'),
   seq_of(_PSZ_SEQ), cam_front_right(65, 1.10, target=(0.0, -0.40, 0.90)),
   props=scott_bank(PR_TOP, PR_SEAT) + sz_props(_PSZ['A'], plate=PLATE_5),
   soll={'A': {'ellbogenR': (15, 3), 'ellbogenL': (15, 3), 'griffR': {'xyz': (None, None, 83), 'tol': 3}},
         'O': {'ellbogenR': (125, 3), 'ellbogenL': (125, 3), 'griffR': {'xyz': (None, None, 131), 'tol': 3}}})


# ---------- #2872 Recruitment Pulls ----------
# Stand unter dem Griffbrett (Leiste 185 cm, Wandplatte davor). Rechter Oberarm 40° über der Waagerechten nach vorn
# oben (Ellbogen 160 cm, 22 cm vor der Schulter), Ellbogen 90°, Unterarm schräg nach oben hinten, die Finger an der
# Leiste (Handfläche zur Wand). 4 s isometrisch ziehen (nichts bewegt sich), dann loslassen: der Arm sinkt.
def rp_dir(th):
    t = math.radians(th)
    return [0.0, -math.sin(t), -math.cos(t)]


def rp_pose(v):
    phi = 130.0 * (1 - v)
    p = curl_arm(ef_stand(), 'R', 90.0 * (1 - v), 180.0 - 90.0 * v, upper=rp_dir(phi), bend=rp_dir(phi + 90.0))
    return p


_RP0 = rp_pose(0.0)
RP_G = grip(_RP0, 'R')
RP_WALL = round(RP_G[1] - 0.13, 3)


def rp_props():
    gx, gy, gz = RP_G
    return [G.quader(gx - 0.40, gx + 0.40, RP_WALL - 0.04, RP_WALL, 1.40, 2.30, '#2A2E37'),            # Wandplatte
            G.quader(gx - 0.30, gx + 0.30, RP_WALL, gy + 0.025, gz + 0.012, gz + 0.06, '#C9A46A'),   # Griffbrett
            G.quader(gx - 0.30, gx + 0.30, RP_WALL, RP_WALL + 0.05, gz - 0.06, gz + 0.012, '#B8935C')]


_RPL, _RPL_SEQ = track(rp_pose, ('A', 0.0), [('A2', 96, 0.0), ('R', 30, 1.0), ('A', 18, 0.0)])
mv('ex-recruitment-pulls', _RPL,
   ('Griffbrett an der Wand, Leiste 185 cm. Stand darunter, Fersen 25 cm; rechte Hand an der Leiste, Handfläche zur '
    'Wand, Ellbogen 90°, Oberarm 40° über der Waagerechten nach vorn oben (Ellbogen 160 cm, 22 cm vor der Schulter), '
    'Unterarm schräg nach oben; linker Arm hängt.',
    {'A2': 'Isometrisch mit aller Kraft nach unten ziehen, Unterarm und Bizeps fest, Schulter zieht nach unten; nichts '
           'bewegt sich (4 s).',
     'R': 'Loslassen: die Hand öffnet, der Arm sinkt.',
     'A': 'Wieder an die Leiste fassen.'},
    'Alles; nur Spannung.', 'Füße flach am Boden, Fersen bleiben unten.'),
   seq_of(_RPL_SEQ), cam_front_right(140, 2.00, dist=3.0, target=(0.0, -0.05, 1.35)), props=rp_props(),
   soll={'A': {'ellbogenR': (90, 2), 'griffR': {'xyz': (None, None, 185 + STAND_DZ), 'tol': 3}}})
M['a-recruitment-pulls']['auflage'] = {'y': round(RP_G[1] + 0.025, 4), 'z': round(RP_G[2] + 0.06, 4), 'hand': 'R',
                                       'posen': {'A': 1, 'A2': 1, 'R_1': 0.5}}


# ---------- #2873 Langhantelcurl im Obergriff (Grundlage auch für #2876) ----------
# Wie der Langhantelcurl, Obergriff 48 cm, Langhantel 20 kg ohne Scheiben; gebeugt wird, bis die Stange 135 cm hoch steht.
def rc_flex(z):
    lo, hi = 90.0, 160.0
    for _ in range(40):
        m = (lo + hi) / 2
        if grip(bc_pose(1.0, flex=m, turn=180.0), 'R')[2] < z:
            lo = m
        else:
            hi = m
    return round((lo + hi) / 2, 1)


RC_FLEX = rc_flex(1.35 + STAND_DZ / 100)


def rc_pose(v):
    return bc_pose(v, flex=RC_FLEX, turn=180.0)


RC_TEXT = ('Stand, Fersen 25 cm, Knie locker; Langhantel 20 kg im Obergriff (Handrücken nach vorn), Handmitten 48 cm; '
           'Arme gestreckt, Stange vor den Oberschenkeln (83 cm; die weit abgespreizten Arme reichen nicht tiefer).',
           {'O': f'Ellbogen beugt auf {RC_FLEX:.0f}°, die Stange steigt im Halbkreis bis 135 cm, die Handgelenke bleiben '
                 'gerade; kurz halten.',
            'A': 'Senken bis zur vollen Streckung.'},
           'Oberarme, Handgelenke, Rumpf.', 'Füße flach am Boden.')
RC_SOLL = {'A': {'ellbogenR': (0, 3), 'griffR': {'xyz': (None, None, 78 + STAND_DZ), 'tol': 4}},
           'O': {'ellbogenR': RC_FLEX, 'griffR': {'xyz': (None, None, 135 + STAND_DZ), 'tol': 2}}}
_RBC, _RBC_SEQ = track(rc_pose, ('A', 0.0), [('O', 24, 1.0), ('O2', 14, 1.0), ('A', 43, 0.0)])
mv('ex-reverse-barbell-curl', _RBC, RC_TEXT, seq_of(_RBC_SEQ), BC_CAM, props=barbell(None), soll=RC_SOLL)


# ---------- #2874 Preacher Curls im Obergriff (SZ-Stange) ----------
# Im Obergriff endet die Beugung 5 cm tiefer als im Untergriff (Doku: 115 statt 120 cm alter Zählung): Stange 126 cm.
def psr_pose(v, flex1=PR_FLEX1):
    return sz_twist(prb_pose(v, flex1=flex1, half=SZ_OUTER, turn=180.0), -SZ_TILT)


def psr_flex(z):
    lo, hi = 60.0, 125.0
    for _ in range(40):
        m = (lo + hi) / 2
        if grip(psr_pose(1.0, m), 'R')[2] < z:
            lo = m
        else:
            hi = m
    return round((lo + hi) / 2, 1)


PSR_FLEX = psr_flex(1.26)


_PSR, _PSR_SEQ = track(lambda v: psr_pose(v, PSR_FLEX), ('A', 0.0), [('O', 24, 1.0), ('O2', 7, 1.0), ('A', 51, 0.0)])
mv('ex-reverse-barbell-preacher-curls', _PSR,
   ('Scott-Bank, Polster 45°: Sitz 64 cm, Achseln an der Oberkante, Oberarme ganz auf dem Polster, Ellbogen 99 cm; '
    'SZ-Stange 20 kg im Obergriff an den äußeren Knicken (Griffmitten 50 cm); Ellbogen 15°.',
    {'O': f'Ellbogen beugt 15 → {PSR_FLEX:.0f}°, die Stange steigt im Bogen um die Ellbogen bis 126 cm, die '
          'Handgelenke bleiben gerade; kurz halten.',
     'A': 'Langsam senken bis 15° vor der Streckung.'},
    'Oberarme auf dem Polster, Handgelenke.', 'Füße flach am Boden.'),
   seq_of(_PSR_SEQ), cam_front_right(65, 1.10, target=(0.0, -0.40, 0.90)),
   props=scott_bank(PR_TOP, PR_SEAT) + sz_props(_PSR['A'], plate=PLATE_5, pronated=True),
   soll={'A': {'ellbogenR': (15, 3), 'griffR': {'xyz': (None, None, 84), 'tol': 3}},
         'O': {'ellbogenR': PSR_FLEX, 'griffR': {'xyz': (None, None, 126), 'tol': 2}}})


# ---------- #2875 Curl im Obergriff am Kabelzug ----------
_RCC, _RCC_SEQ = track(rc_pose, ('A', 0.0), [('O', 24, 1.0), ('O2', 7, 1.0), ('A', 41, 0.0)])
RCC_TEXT = ('Kabelturm vor der Figur, Rolle tief (10 cm), gerade Stange. Stand 30 cm vor dem Turm, Fersen 25 cm, Knie '
            'locker; Obergriff, Handmitten 48 cm; Arme gestreckt, Stange vor den Oberschenkeln (80 cm).',
            {'O': f'Ellbogen beugt auf {RC_FLEX:.0f}°, die Stange steigt im Halbkreis bis 135 cm, Handgelenke gerade; '
                  'kurz halten.',
             'A': 'Senken bis zur vollen Streckung.'},
            'Oberarme, Handgelenke, Rumpf.', 'Füße flach am Boden.')
mv('ex-reverse-cable-curl', _RCC, RCC_TEXT, seq_of(_RCC_SEQ), cam_front_right(65, 1.20, target=(0.0, -0.25, 1.00)),
   props=turm_vorn(KC_ROLLE, 'p:BB', round(math.dist(KC_ROLLE, [_RCC['A']['BB' + k] for k in 'xyz']), 4), last=3)
   + kabel_stange(),
   soll={'A': {'ellbogenR': (0, 3), 'griffR': {'xyz': (None, None, 80 + STAND_DZ), 'tol': 4}},
         'O': {'ellbogenR': RC_FLEX, 'griffR': {'xyz': (None, None, 135 + STAND_DZ), 'tol': 2}}})


# ---------- #2876 Reverse Curls ----------
_RVC, _RVC_SEQ = track(rc_pose, ('A', 0.0), [('O', 24, 1.0), ('O2', 7, 1.0), ('A', 41, 0.0)])
mv('ex-reverse-curl', _RVC, RC_TEXT, seq_of(_RVC_SEQ), BC_CAM, props=barbell(None), soll=RC_SOLL)


# ---------- #2877 SZ-Curl im Obergriff am Kabelzug ----------
# Wie #2875 mit SZ-Griff am Seil: Hände an den äußeren Knicken (Griffmitten 50 cm), Unterarme aus dem Obergriff um
# SZ_TILT zum Neutralgriff gedreht; Griff 80 → 135 cm.
def rcz_pose(v, flex):
    return sz_twist(bc_pose(v, half=SZ_OUTER, flex=flex, turn=180.0), -SZ_TILT)


def rcz_flex(z):
    lo, hi = 90.0, 160.0
    for _ in range(40):
        m = (lo + hi) / 2
        if grip(rcz_pose(1.0, m), 'R')[2] < z:
            lo = m
        else:
            hi = m
    return round((lo + hi) / 2, 1)


RCZ_FLEX = rcz_flex(1.35 + STAND_DZ / 100)
_RCZ, _RCZ_SEQ = track(lambda v: rcz_pose(v, RCZ_FLEX), ('A', 0.0), [('O', 24, 1.0), ('O2', 7, 1.0), ('A', 41, 0.0)])
mv('ex-reverse-ez-bar-cable-curls', _RCZ,
   ('Kabelturm vor der Figur, Rolle tief (10 cm), SZ-Griff. Stand 30 cm vor dem Turm, Fersen 25 cm, Knie locker; '
    'Obergriff an den äußeren Knicken (Griffmitten 50 cm); Arme gestreckt, Griff vor den Oberschenkeln (80 cm).',
    {'O': f'Ellbogen beugt auf {RCZ_FLEX:.0f}°, der Griff steigt im Halbkreis bis 135 cm, Handgelenke gerade; kurz '
          'halten.',
     'A': 'Senken bis zur vollen Streckung.'},
    'Oberarme, Handgelenke, Rumpf.', 'Füße flach am Boden.'),
   seq_of(_RCZ_SEQ), cam_front_right(65, 1.20, target=(0.0, -0.25, 1.00)),
   props=turm_vorn(KC_ROLLE, 'p:BB', round(math.dist(KC_ROLLE, [_RCZ['A']['BB' + k] for k in 'xyz']), 4), last=3)
   + sz_props(_RCZ['A'], plates=False, pronated=True, sleeves=False),
   soll={'A': {'ellbogenR': (0, 3), 'griffR': {'xyz': (None, None, 80 + STAND_DZ), 'tol': 4}},
         'O': {'ellbogenR': RCZ_FLEX, 'griffR': {'xyz': (None, None, 135 + STAND_DZ), 'tol': 2}}})


# ---------- #2878 Reverse Curls mit der Hantelscheibe ----------
# Hantelscheibe 10 kg (Ø 33 cm, 2,5 cm, hantelscheibe.md) seitlich bei 3 und 9 Uhr gefasst, Handrücken vorn: Griffmitten
# 33 cm auseinander. Die Scheibe geht starr mit den Händen (Fläche senkrecht zu Unterarm und Querachse).
RPC_R, RPC_D = 0.165, 0.025


def rpc_pose(v, flex):
    p = bc_pose(v, half=RPC_R, flex=flex, turn=180.0, fwd0=15.0)          # Scheibe frei vor den Oberschenkeln
    n = palm(p, 'R')
    c = [p['BB' + k] + (RPC_D / 2 + 0.013) * n[i] for i, k in enumerate('xyz')]       # Scheibe liegt an der Handfläche
    out = dict(p)
    for k, sg in (('PA', 1), ('PB', -1)):
        out.update({k + 'x': round(c[0] + sg * RPC_D / 2 * n[0], 4), k + 'y': round(c[1] + sg * RPC_D / 2 * n[1], 4),
                    k + 'z': round(c[2] + sg * RPC_D / 2 * n[2], 4)})
    return out


def rpc_flex(z):
    lo, hi = 90.0, 160.0
    for _ in range(40):
        m = (lo + hi) / 2
        if rpc_pose(1.0, m)['BBz'] < z:
            lo = m
        else:
            hi = m
    return round((lo + hi) / 2, 1)


RPC_FLEX = rpc_flex(1.30 + STAND_DZ / 100)
_RPC, _RPC_SEQ = track(lambda v: rpc_pose(v, RPC_FLEX), ('A', 0.0), [('O', 24, 1.0), ('O2', 7, 1.0), ('A', 41, 0.0)])
mv('ex-reverse-plate-curls', _RPC,
   ('Stand, Fersen 25 cm, Knie locker; Hantelscheibe 10 kg (Ø 33 cm), seitlich bei 3 und 9 Uhr gefasst, Handrücken vorn; '
    'Arme hängen, Scheibe vor den Oberschenkeln (Mitte 78 cm).',
    {'O': f'Ellbogen beugt auf {RPC_FLEX:.0f}°, die Scheibe steigt im Halbkreis um die Ellbogen bis vor die Brust (Mitte '
          '130 cm), Handgelenke gerade; kurz halten.',
     'A': 'Senken bis zur vollen Streckung.'},
    'Oberarme, Handgelenke.', 'Füße flach am Boden.'),
   seq_of(_RPC_SEQ), BC_CAM,
   props=[{'t': 'line', 'from': 'p:PA', 'to': 'p:PB', 'r': RPC_R, 'color': '#24272F'}],
   soll={'A': {'ellbogenR': (0, 3), 'griffR': {'xyz': (None, None, 78 + STAND_DZ), 'tol': 4}},
         'O': {'ellbogenR': RPC_FLEX, 'griffR': {'xyz': (None, None, 130 + STAND_DZ), 'tol': 2}}})


# ---------- #2879 Enger Preacher Curl im Obergriff ----------
def pcr_pose(v, flex1=PR_FLEX1):
    return sz_twist(prb_pose(v, flex1=flex1, half=SZ_INNER, turn=180.0), -SZ_TILT)


def pcr_flex(z):
    lo, hi = 60.0, 125.0
    for _ in range(40):
        m = (lo + hi) / 2
        if grip(pcr_pose(1.0, m), 'R')[2] < z:
            lo = m
        else:
            hi = m
    return round((lo + hi) / 2, 1)


PCR_FLEX = pcr_flex(1.26)
_PCR, _PCR_SEQ = track(lambda v: pcr_pose(v, PCR_FLEX), ('A', 0.0), [('O', 24, 1.0), ('O2', 7, 1.0), ('A', 51, 0.0)])
mv('ex-reverse-preacher-curl-close-grip', _PCR,
   ('Scott-Bank, Polster 45°: Sitz 64 cm, Achseln an der Oberkante, Oberarme ganz auf dem Polster, Ellbogen 99 cm; '
    'SZ-Stange 15 kg im Obergriff an den inneren Knicken (Griffmitten 30 cm); Ellbogen 15°.',
    {'O': f'Ellbogen beugt 15 → {PCR_FLEX:.0f}°, die Stange steigt im Bogen um die Ellbogen bis 126 cm, die '
          'Handgelenke bleiben gerade; kurz halten.',
     'A': 'Langsam senken bis 15° vor der Streckung.'},
    'Oberarme auf dem Polster, Handgelenke gerade.', 'Füße flach am Boden.'),
   seq_of(_PCR_SEQ), cam_front_right(65, 1.10, target=(0.0, -0.40, 0.90)),
   props=scott_bank(PR_TOP, PR_SEAT) + sz_props(_PCR['A'], grip_half=SZ_INNER, plate=PLATE_5, pronated=True),
   soll={'A': {'ellbogenR': (15, 3), 'griffR': {'xyz': (None, None, 84), 'tol': 3}},
         'O': {'ellbogenR': PCR_FLEX, 'griffR': {'xyz': (None, None, 126), 'tol': 2}}})


# ---------- #2880 Enger Konzentrationscurl mit der Stange im Sitz ----------
# Wie der Konzentrationscurl (Oberkörper 57° vor, Füße 80 cm), beide Ellbogen an den Oberschenkelinnenseiten; Untergriff
# 20 cm. Die Ellbogen liegen so eng, dass die gestreckten Arme die Griffbreite schon haben (Stange 19 cm über dem Boden).
# Eine 220-cm-Langhantel läge quer durch die Unterschenkel: kurze Hantelstange (50 cm, Ø 28 mm, zwei 5-kg-Scheiben).
SCC_HALF = 0.10


def scc_pose(v, pt='BB'):
    p = cc_body()
    flex = 140.0 * v
    for sd, sx in (('R', -1), ('L', 1)):
        S, E = joint(p, 'upperarm' + sd), cc_elbow(p, sd)
        u = _n([E[i] - S[i] for i in range(3)])

        def arm(b, q=p, u=u, sd=sd, sx=sx):
            a = math.radians(b)
            return curl_arm(q, sd, flex, 0.0, upper=u, bend=[-sx * math.sin(a), math.cos(a), 0.0], axis=(1.0, 0.0, 0.0))
        lo, hi = -60.0, 60.0
        for _ in range(30):
            m = (lo + hi) / 2
            if abs(grip(arm(m), sd)[0]) > SCC_HALF:
                lo = m
            else:
                hi = m
        p = arm((lo + hi) / 2)
    gl, gr = grip(p, 'L'), grip(p, 'R')
    return dict(p, **{pt + 'x': 0.0, pt + 'y': round((gl[1] + gr[1]) / 2, 4), pt + 'z': round((gl[2] + gr[2]) / 2, 4)})


def kurze_stange(pt='BB', half=0.25, plate=PLATE_5):
    def rel(a):
        return {'at': 'p:' + pt, 'off': [a, 0.0, 0.0]}
    out = [G.rohr(rel(-half), rel(half), 0.014, G.METALL, 0.9)]
    for sg in (-1, 1):
        out.append(G.rohr(rel(sg * 0.15), rel(sg * 0.17), 0.025, G.METALL, 0.9))
        out.append({'t': 'line', 'from': rel(sg * 0.17), 'to': rel(sg * (0.17 + plate[1])), 'r': plate[0],
                    'color': plate[2]})
    return out


_SCC, _SCC_SEQ = track(scc_pose, ('A', 0.0), [('O', 24, 1.0), ('O2', 7, 1.0), ('A', 51, 0.0)])
mv('ex-seated-close-grip-concentration-barbell-curl', _SCC,
   ('Sitz quer auf der Flachbank, Füße 80 cm auseinander; Oberkörper 57° vor; beide Ellbogen an den '
    'Oberschenkelinnenseiten 8 cm vor den Knien; kurze Hantelstange (50 cm, zwei 5-kg-Scheiben) im Untergriff 20 cm, '
    'Arme gestreckt, Stange 19 cm über dem Boden.',
    {'O': 'Ellbogen beugt 0 → 140°, die Stange steigt im Halbkreis Richtung Brust bis 77 cm; kurz halten.',
     'A': 'Langsam senken bis zur Streckung; die Stange setzt nicht ab.'},
    'Oberarme an den Beinen, Rumpf.', 'Füße flach am Boden.'),
   seq_of(_SCC_SEQ), CC_CAM, props=G.flachbank(0.0, 0.05, laengs='x') + kurze_stange(),
   soll={'A': {'ellbogenR': (0, 3), 'ellbogenL': (0, 3), 'griffR': {'xyz': (-10, None, 19), 'tol': 3}},
         'O': {'ellbogenR': 140, 'ellbogenL': 140, 'griffR': {'xyz': (-10, None, 77), 'tol': 3}}})


# ---------- #2881 Kurzhantelcurl im Sitz ----------
# Sitz am Ende der Flachbank (Bank längs nach hinten), Füße flach; Arme hängen neben der Bank, Handflächen nach vorn.
# Die Oberarme sind 15° abgespreizt: im Untergriff liegen die Hantelachsen quer, die inneren Köpfe stäken bei senkrecht
# hängenden Armen im Polster.
SD_OUT = 15.0


def sd_flex(z):
    lo, hi = 90.0, 160.0
    for _ in range(40):
        m = (lo + hi) / 2
        if grip(curl_arm(bench_sit(0.0), 'R', m, 0.0, out=SD_OUT), 'R')[2] < z:
            lo = m
        else:
            hi = m
    return round((lo + hi) / 2, 1)


def sd_pose(v, flex):
    p = bench_sit(0.0)
    for sd in 'RL':
        p = curl_arm(p, sd, flex * v, 0.0, out=SD_OUT)
    return p


SD_FLEX = sd_flex(1.01)
_SDC, _SDC_SEQ = track(lambda v: sd_pose(v, SD_FLEX), ('A', 0.0), [('O', 24, 1.0), ('O2', 7, 1.0), ('A', 41, 0.0)])
mv('ex-seated-dumbbell-curl', _SDC,
   ('Sitz am Ende der Flachbank (44 cm), Füße flach; Schultergelenke 105 cm; Arme hängen gestreckt neben der Bank, 15° '
    'abgespreizt, Handflächen nach vorn; Kurzhanteln 10 kg, Griffe 43 cm.',
    {'O': f'Beide Ellbogen beugen auf {SD_FLEX:.0f}°, die Hanteln steigen im Halbkreis bis 101 cm vor die Schultern; '
          'kurz halten.',
     'A': 'Senken bis zur vollen Streckung.'},
    'Oberarme, Rumpf.', 'Füße flach am Boden.'),
   seq_of(_SDC_SEQ), cam_front_right(30, 1.00, dist=3.0, target=(0.0, 0.0, 0.75)),
   props=G.flachbank(0.0, 0.50) + dumbbell('L', 10) + dumbbell('R', 10),
   soll={'A': {'ellbogenR': (0, 3), 'schulterR': {'xyz': (None, None, 105), 'tol': 3},
               'griffR': {'xyz': (None, None, 43), 'tol': 3}},
         'O': {'ellbogenR': SD_FLEX, 'griffR': {'xyz': (None, None, 101), 'tol': 2}}})


# ---------- #2882 Kurzhantelcurl im Sitz nach außen ----------
# Wie #2881; gebeugt wird fast in der Seitebene (80° aus der Vorwärtsrichtung nach außen) bis 123°: Hanteln 100 cm,
# 30 cm außerhalb der Schultern.
SDI_FLEX, SDI_BEND = 123.0, 80.0


def sdi_pose(v):
    p = bench_sit(0.0)
    a = math.radians(SDI_BEND)
    for sd, sx in (('R', -1), ('L', 1)):
        p = curl_arm(p, sd, SDI_FLEX * v, 0.0, out=SD_OUT, bend=[sx * math.sin(a), -math.cos(a), 0.0])
    return p


_SDI, _SDI_SEQ = track(sdi_pose, ('A', 0.0), [('O', 24, 1.0), ('O2', 7, 1.0), ('A', 41, 0.0)])
mv('ex-seated-dumbbell-inner-biceps-curl', _SDI,
   ('Sitz am Ende der Flachbank (44 cm), Füße flach; Arme hängen gestreckt neben der Bank, 15° abgespreizt, '
    'Handflächen nach vorn; Kurzhanteln 10 kg, Griffe 43 cm.',
    {'O': 'Beide Ellbogen beugen nach außen auf 123°, die Hanteln steigen im Bogen bis 100 cm, 30 cm außerhalb der '
          'Schultern; kurz halten.',
     'A': 'Senken bis zur vollen Streckung.'},
    'Ellbogen, Rumpf.', 'Füße flach am Boden.'),
   seq_of(_SDI_SEQ), cam_front_right(25, 1.00, dist=3.0, target=(0.0, 0.0, 0.75)),
   props=G.flachbank(0.0, 0.50) + dumbbell('L', 10) + dumbbell('R', 10),
   soll={'A': {'ellbogenR': (0, 3), 'griffR': {'xyz': (None, None, 43), 'tol': 3}},
         'O': {'ellbogenR': SDI_FLEX, 'griffR': {'xyz': (-16.5 - 30, None, 100), 'tol': 3}}})


# ---------- #2883 Handgelenkstrecken mit Kurzhanteln im Sitz ----------
_SDD, _SDD_SEQ = track(lambda v: wc_pose(v, palm_up=False, pt=None), ('A', 0.0),
                       [('D', 24, 60.0), ('U', 24, -50.0), ('U2', 10, -50.0), ('A', 14, 0.0)])
mv('ex-seated-dumbbell-palms-down-wrist-curl', _SDD,
   ('Sitz am Ende einer Flachbank, Füße 34 cm auseinander, Oberschenkel fast waagerecht; Oberkörper 46° vor; Unterarme '
    'liegen der Länge nach auf den Oberschenkeln, Handgelenke 3 cm vor den Knien; je Hand eine Kurzhantel 8 kg im '
    'Obergriff.',
    {'D': 'Handgelenke beugen nach unten 0 → 60°, die Hanteln sinken auf 48 cm.',
     'U': 'Handgelenke strecken bis 50° nach oben, die Handrücken zeigen zum Rumpf (61 cm); kurz halten.',
     'A': 'Zurück, Handgelenke gerade.'},
    'Unterarme auf den Oberschenkeln.', 'Füße flach am Boden; Finger bleiben geschlossen.'),
   seq_of(_SDD_SEQ), WC_CAM, props=G.flachbank(0.0, 0.50, laengs='y') + dumbbell('L', 8) + dumbbell('R', 8),
   soll={'A': {'griffR': (None, None, 55)}, 'D': {'griffR': (None, None, 48)}, 'U': {'griffR': (None, None, 61)}})


# ---------- #2884 Handgelenkcurl mit Kurzhanteln im Sitz ----------
_SDU, _SDU_SEQ = track(lambda v: wc_pose(v, palm_up=True, pt=None), ('A', 0.0),
                       [('D', 24, -60.0), ('U', 24, 70.0), ('U2', 10, 70.0), ('A', 14, 0.0)])
mv('ex-seated-dumbbell-palms-up-wrist-curl', _SDU,
   ('Sitz am Ende einer Flachbank, Füße 34 cm auseinander, Oberschenkel fast waagerecht; Oberkörper 46° vor; Unterarme '
    'liegen der Länge nach auf den Oberschenkeln, Handgelenke 3 cm vor den Knien; je Hand eine Kurzhantel 8 kg im '
    'Untergriff.',
    {'D': 'Handgelenke strecken nach unten (60°), die Hanteln sinken 8 cm unter Kniehöhe (47 cm).',
     'U': 'Handgelenke beugen bis 70° nach oben, Handflächen zum Rumpf (62 cm); kurz halten.',
     'A': 'Zurück in die Mitte.'},
    'Unterarme auf den Oberschenkeln, Ellbogen, Rumpf.', 'Gesäß auf der Bank, Füße flach am Boden.'),
   seq_of(_SDU_SEQ), WC_CAM, props=G.flachbank(0.0, 0.50, laengs='y') + dumbbell('L', 8) + dumbbell('R', 8),
   soll={'A': {'griffR': (None, None, 55)}, 'D': {'griffR': (None, None, 47)}, 'U': {'griffR': (None, None, 62)}})


# ---------- #2885/#2886 Handgelenkcurl einarmig im Sitz ----------
# Wie #2883/#2884, nur der rechte Unterarm liegt mit der Hantel auf dem rechten Oberschenkel; die linke Hand liegt
# flach oben auf dem rechten Unterarm (Mitte) und hält ihn fest.
def wco_pose(w, palm_up):
    p = wc_body()
    want = [0.0, 0.0, 1.0 if palm_up else -1.0]
    p = arm_wrist(p, 'R', wc_wrist(p, 'R'), [0.0, 0.4, -1.0], want, round(w, 3))
    E, W = joint(p, 'forearmR'), joint(p, 'handR')
    tgt = [(E[i] + W[i]) / 2 + (0.06 if i == 2 else 0.0) for i in range(3)]
    return arm_wrist(p, 'L', tgt, [0.6, 0.2, -0.6], [0.0, 0.0, -1.0], 0.0)


_SOD, _SOD_SEQ = track(lambda v: wco_pose(v, False), ('A', 0.0),
                       [('D', 24, 60.0), ('U', 24, -50.0), ('U2', 10, -50.0), ('A', 14, 0.0)])
mv('ex-seated-one-arm-dumbbell-palms-down-wrist-curl', _SOD,
   ('Sitz am Ende einer Flachbank, Füße 34 cm auseinander, Oberschenkel fast waagerecht; Oberkörper 46° vor; der rechte '
    'Unterarm liegt der Länge nach auf dem rechten Oberschenkel, Handgelenk 3 cm vor dem Knie; Kurzhantel 8 kg im '
    'Obergriff; die linke Hand hält den rechten Unterarm fest.',
    {'D': 'Handgelenk beugt nach unten 0 → 60°, die Hantel sinkt auf 48 cm.',
     'U': 'Handgelenk streckt bis 50° nach oben, der Handrücken zeigt zum Rumpf (61 cm); kurz halten.',
     'A': 'Zurück, Handgelenk gerade.'},
    'Unterarm auf dem Oberschenkel, linke Hand.', 'Füße flach am Boden.'),
   seq_of(_SOD_SEQ), WC_CAM, props=G.flachbank(0.0, 0.50, laengs='y') + dumbbell('R', 8),
   soll={'A': {'griffR': (None, None, 55)}, 'D': {'griffR': (None, None, 48)}, 'U': {'griffR': (None, None, 61)}})


_SOU, _SOU_SEQ = track(lambda v: wco_pose(v, True), ('A', 0.0),
                       [('D', 24, -60.0), ('U', 24, 70.0), ('U2', 10, 70.0), ('A', 14, 0.0)])
mv('ex-seated-one-arm-dumbbell-palms-up-wrist-curl', _SOU,
   ('Sitz am Ende einer Flachbank, Füße 34 cm auseinander, Oberschenkel fast waagerecht; Oberkörper 46° vor; der rechte '
    'Unterarm liegt der Länge nach auf dem rechten Oberschenkel, Handgelenk 3 cm vor dem Knie; Kurzhantel 8 kg im '
    'Untergriff; die linke Hand hält den rechten Unterarm am Oberschenkel.',
    {'D': 'Handgelenk streckt nach unten (60°), die Hantel sinkt 8 cm unter Kniehöhe (47 cm).',
     'U': 'Handgelenk beugt bis 70° nach oben, die Handfläche zeigt zum Rumpf (62 cm); kurz halten.',
     'A': 'Zurück in die Mitte.'},
    'Unterarm auf dem Oberschenkel, linke Hand.', 'Gesäß auf der Bank, Füße flach am Boden.'),
   seq_of(_SOU_SEQ), WC_CAM, props=G.flachbank(0.0, 0.50, laengs='y') + dumbbell('R', 8),
   soll={'A': {'griffR': (None, None, 55)}, 'D': {'griffR': (None, None, 47)}, 'U': {'griffR': (None, None, 62)}})


# ---------- #2887 Handgelenkcurl mit der Langhantel im Sitz ----------
_SPU, _SPU_SEQ = track(lambda v: wc_pose(v, palm_up=True), ('A', 0.0),
                       [('D', 24, -60.0), ('U', 24, 70.0), ('U2', 10, 70.0), ('A', 14, 0.0)])
mv('ex-seated-palm-up-barbell-wrist-curl', _SPU,
   ('Sitz am Ende einer Flachbank, Füße 34 cm auseinander, Oberschenkel fast waagerecht; Oberkörper 46° vor; Unterarme '
    'liegen der Länge nach auf den Oberschenkeln, Handgelenke 3 cm vor den Knien; Langhantel 20 kg im Untergriff, '
    'Hände 40 cm.',
    {'D': 'Handgelenke strecken nach unten (60°), die Stange sinkt 8 cm unter Kniehöhe (47 cm).',
     'U': 'Handgelenke beugen bis 70° nach oben, Handflächen zum Rumpf (62 cm); kurz halten.',
     'A': 'Zurück in die Mitte.'},
    'Unterarme auf den Oberschenkeln, Ellbogen, Rumpf.', 'Gesäß auf der Bank, Füße flach am Boden.'),
   seq_of(_SPU_SEQ), WC_CAM, props=wc_props(),
   soll={'A': {'griffR': (None, None, 55)}, 'D': {'griffR': (None, None, 47)}, 'U': {'griffR': (None, None, 62)}})


# ---------- #2888 Handgelenkstrecken mit der Langhantel im Sitz ----------
_SPD, _SPD_SEQ = track(lambda v: wc_pose(v, palm_up=False), ('A', 0.0),
                       [('D', 24, 60.0), ('U', 24, -50.0), ('U2', 10, -50.0), ('A', 14, 0.0)])
mv('ex-seated-palms-down-barbell-wrist-curl', _SPD,
   ('Sitz am Ende einer Flachbank, Füße 34 cm auseinander, Oberschenkel fast waagerecht; Oberkörper 46° vor; Unterarme '
    'liegen der Länge nach auf den Oberschenkeln, Handgelenke 3 cm vor den Knien; Langhantel 15 kg im Obergriff, '
    'Hände 40 cm.',
    {'D': 'Handgelenke beugen nach unten 0 → 60°, die Stange sinkt auf 48 cm.',
     'U': 'Handgelenke strecken bis 50° nach oben, Handrücken zum Rumpf (61 cm); kurz halten.',
     'A': 'Zurück, Handgelenke gerade.'},
    'Unterarme auf den Oberschenkeln.', 'Füße flach am Boden; Finger bleiben geschlossen.'),
   seq_of(_SPD_SEQ), WC_CAM, props=wc_props(),
   soll={'A': {'griffR': (None, None, 55)}, 'D': {'griffR': (None, None, 48)}, 'U': {'griffR': (None, None, 61)}})


# ---------- #2889 Handgelenkcurl im Sitz am Kabelzug ----------
# Sitz wie #2887 am Ende der Flachbank, die längs 60 cm vor dem Turm steht (Rolle tief, gerade Stange); Untergriff 35 cm.
def wcc_pose(w, pt='BB'):
    p = wc_body()
    for sd in 'RL':
        p = arm_wrist(p, sd, wc_wrist(p, sd, half=0.175), [0.0, 0.4, -1.0], [0.0, 0.0, 1.0], round(w, 3))
    gl, gr = grip(p, 'L'), grip(p, 'R')
    return dict(p, **{pt + 'x': 0.0, pt + 'y': round((gl[1] + gr[1]) / 2, 4), pt + 'z': round((gl[2] + gr[2]) / 2, 4)})


WCC_ROLLE = [0.0, round(0.50 - 0.61 - 0.60, 3), 0.10]
_WCC, _WCC_SEQ = track(wcc_pose, ('A', 0.0), [('D', 24, -60.0), ('U', 24, 70.0), ('U2', 10, 70.0), ('A', 14, 0.0)])
mv('ex-seated-two-arm-palms-up-low-pulley-wrist-curl', _WCC,
   ('Flachbank längs, vorderes Ende 60 cm vor dem Kabelturm (Rolle tief, 10 cm; gerade Stange). Sitz am Bankende mit '
    'Blick zum Turm, Füße 34 cm auseinander, Oberkörper 46° vor; Unterarme liegen der Länge nach auf den '
    'Oberschenkeln, Handgelenke 3 cm vor den Knien; Untergriff 35 cm; das Seil läuft schräg vom Turm zur Stange.',
    {'D': 'Handgelenke 60° nach unten, die Stange sinkt auf 47 cm; der Zug zieht sie leicht zum Turm.',
     'U': 'Handgelenke beugen bis 70° nach oben (62 cm); kurz halten.',
     'A': 'Zurück in die Mitte.'},
    'Unterarme auf den Oberschenkeln.', 'Gesäß auf der Bank, Füße flach am Boden.'),
   seq_of(_WCC_SEQ), {'cam': [-2.4, 0.6, 1.1], 'target': [0.0, -0.15, 0.6], 'lens': 40},
   props=G.flachbank(0.0, 0.50, laengs='y')
   + turm_vorn(WCC_ROLLE, 'p:BB', round(math.dist(WCC_ROLLE, [_WCC['A']['BB' + k] for k in 'xyz']), 4), last=1)
   + kabel_stange(),
   soll={'A': {'griffR': (None, None, 55)}, 'D': {'griffR': (None, None, 47)}, 'U': {'griffR': (None, None, 62)}})


# ---------- #2890 W-Curl an der Schrägbank ----------
# Schrägbank Lehne 60°, Sitz 48 cm: Schultern 103 cm. Arme hängen 20° abgespreizt (Hanteln 45 cm); gebeugt wird
# seitlich nach außen oben (85° aus der Vorwärtsrichtung) bis 110°: Hanteln 96 cm, 34 cm außerhalb der Schultern.
SW_PIVOT, SW_FLEX, SW_BEND = (0.0, 0.48), 110.0, 85.0


def sw_pose(v):
    p = CX['lying'](60, SW_PIVOT, feet_x=0.22)
    a = math.radians(SW_BEND)
    for sd, sx in (('R', -1), ('L', 1)):
        p = curl_arm(p, sd, SW_FLEX * v, 0.0, out=20, bend=[sx * math.sin(a), -math.cos(a), 0.0])
    return p


_SW, _SW_SEQ = track(sw_pose, ('A', 0.0), [('O', 24, 1.0), ('O2', 7, 1.0), ('A', 51, 0.0)])
mv('ex-seated-w-curl', _SW,
   ('Schrägbank, Lehne 60°, Sitz 48 cm: Gesäß in der Ecke, Rücken an der Lehne, Schultergelenke 103 cm; zwei '
    'Kurzhanteln 8 kg, Arme hängen 20° abgespreizt, Handflächen nach vorn außen (Hanteln 45 cm).',
    {'O': 'Beide Ellbogen beugen auf 110°, die Hanteln steigen schräg nach außen oben bis 96 cm, 34 cm außerhalb der '
          'Schultern (W-Form); kurz halten.',
     'A': 'Langsam senken bis zur vollen Streckung.'},
    'Rücken an der Lehne, Oberarme 20° abgespreizt.', 'Füße flach am Boden.'),
   seq_of(_SW_SEQ), {'cam': [-1.2, -2.2, 1.2], 'target': [0.0, 0.15, 0.8], 'lens': 40},
   props=G.hantelbank(60, 0, SW_PIVOT) + dumbbell('L', 8) + dumbbell('R', 8),
   soll={'A': {'ellbogenR': (0, 3), 'griffR': {'xyz': (None, None, 45), 'tol': 3}},
         'O': {'ellbogenR': SW_FLEX, 'griffR': {'xyz': (-16.5 - 34, None, 96), 'tol': 3}}})


# ---------- #2891 Einarmiger Scott-Curl ----------
# Wie #2859: rechter Oberarm mittig auf dem Polster, linke Hand auf dem rechten Ellbogen; Ellbogen 15 → 125°,
# Hantel 88 → 131 cm.
_SAP, _SAP_SEQ = track(osp_pose, ('A', 0.0), [('O', 24, 1.0), ('O2', 7, 1.0), ('A', 51, 0.0)])
mv('ex-single-arm-preacher-curl', _SAP,
   ('Scott-Bank: Sitz 64 cm, Oberkörper 20° vor, Achsel an der Oberkante des Polsters; der rechte Oberarm liegt mittig '
    'auf dem Polster; die linke Hand liegt auf dem rechten Ellbogen; Kurzhantel 10 kg im Untergriff, Ellbogen 15°, '
    'Hantel 88 cm.',
    {'O': 'Ellbogen beugt 15 → 125°, die Hantel steigt im Bogen um den Ellbogen bis 131 cm; kurz halten.',
     'A': 'Ohne Schwung senken bis 15° vor der Streckung.'},
    'Ellbogen, linke Hand.', 'Schulter dreht nicht mit.'),
   seq_of(_SAP_SEQ), cam_front_right(65, 1.10, target=(0.0, -0.40, 0.90)),
   props=scott_bank(PR_TOP, PR_SEAT) + dumbbell('R', 10),
   soll={'A': {'ellbogenR': (15, 3), 'griffR': {'xyz': (None, None, 88), 'tol': 3}},
         'O': {'ellbogenR': (125, 3), 'griffR': {'xyz': (None, None, 131), 'tol': 3}}})


# ---------- #2892 Spider Curl (SZ-Stange) ----------
def spz_pose(v):
    return sz_twist(spb_pose(v, half=SZ_OUTER))


_SPZ, _SPZ_SEQ = track(spz_pose, ('A', 0.0), [('O', 24, 1.0), ('O2', 7, 1.0), ('A', 51, 0.0)])
mv('ex-spider-curl', _SPZ,
   ('Hantelbank umgedreht, Lehne 45°: Brust auf dem Polster, Schultergelenke knapp vor der Oberkante (124 cm), '
    'Beine fast gestreckt, Füße hinter der Bank am Boden; SZ-Stange an den äußeren Knicken, Arme hängen senkrecht, '
    'Ellbogen 95 cm, Stange 64 cm.',
    {'O': 'Ellbogen beugt auf 130°, die Stange steigt im Bogen nach vorn oben bis 116 cm vor die Schultern; kurz '
          'halten.',
     'A': 'Langsam senken bis zur vollen Streckung.'},
    'Oberarme senkrecht.', 'Brust auf dem Polster, Füße am Boden.'),
   seq_of(_SPZ_SEQ), SP_CAM, props=sp_props() + sz_props(_SPZ['A'], plate=PLATE_5),
   soll={'A': {'ellbogenR': (0, 3), 'ellbogenL': (0, 3), 'schulterR': (None, None, 124), 'griffR': (None, None, 64)},
         'O': {'ellbogenR': SP_FLEX, 'ellbogenL': SP_FLEX, 'griffR': (None, None, 116)}})



# ---------- #2893 Bizepscurl im Stand (Untergriff von Anfang an) ----------
_SBC, _SBC_SEQ = track(lambda v: sc_pose(v, v), ('A', 0.0), [('O', 24, 1.0), ('O2', 7, 1.0), ('A', 41, 0.0)])
_s0, _s1 = sc_soll()
mv('ex-standing-bicep-curl', _SBC,
   ('Stand, Fersen 25 cm, Knie locker; zwei Kurzhanteln 12 kg; Arme hängen gestreckt neben dem Rumpf, Handflächen '
    'von Anfang an nach vorn, Hanteln 80 cm; Oberarme senkrecht.',
    {'O': 'Ellbogen beugt 0 → 140°, die Hanteln steigen im Halbkreis um die Ellbogen bis 140 cm vor die Schultern; '
          'kurz halten.',
     'A': 'Langsam senken bis zur vollen Streckung.'},
    'Oberarme, Rumpf.', 'Füße flach am Boden.'),
   seq_of(_SBC_SEQ), cam_front_right(30), props=dumbbell('L', 12) + dumbbell('R', 12),
   soll={'A': _s0, 'O': _s1})


# ---------- #2894 Kabelcurl im Stand (Hände 48 cm) ----------
_SCC2, _SCC2_SEQ = track(lambda v: bc_pose(v, half=0.24), ('A', 0.0),
                         [('O', 24, 1.0), ('O2', 14, 1.0), ('A', 43, 0.0)])
mv('ex-standing-biceps-cable-curl', _SCC2,
   ('Kabelturm vor der Figur, Rolle tief (10 cm), gerade Stange. Stand 30 cm vor dem Turm, Fersen 25 cm, Knie locker; '
    'Untergriff, Handmitten 48 cm; Arme gestreckt, Stange vor den Oberschenkeln (80 cm).',
    {'O': 'Ellbogen beugt auf 140°, die Stange steigt im Bogen bis vor das Schlüsselbein (138 cm); 0,6 s halten.',
     'A': 'Senken bis zur vollen Streckung.'},
    'Oberarme, Rumpf.', 'Füße flach am Boden.'),
   seq_of(_SCC2_SEQ), cam_front_right(65, 1.20, target=(0.0, -0.25, 1.00)),
   props=turm_vorn(KC_ROLLE, 'p:BB', round(math.dist(KC_ROLLE, [_SCC2['A']['BB' + k] for k in 'xyz']), 4), last=3)
   + kabel_stange(),
   soll={'A': {'ellbogenR': (0, 3), 'ellbogenL': (0, 3), 'griffR': {'xyz': (None, None, 80 + STAND_DZ), 'tol': 4}},
         'O': {'ellbogenR': BC_FLEX, 'ellbogenL': BC_FLEX, 'griffR': {'xyz': (None, None, 138 + STAND_DZ), 'tol': 4}}})



# ---------- #2895 Konzentrationscurl im Stand ----------
# Stand, Füße 50 cm, Knie 20°, Oberkörper 70° vor: Schultern 104 cm. Der rechte Oberarm hängt senkrecht (Ellbogen
# 75 cm), die linke Hand stützt sich auf den linken Oberschenkel über dem Knie. Ellbogen 0 → 145°: Hantel 43 → 101 cm.
CCS_FEET = {'L': (0.25, 0.0), 'R': (-0.25, 0.0)}
CCS_FLEX = 145.0


def ccs_pose(v):
    p = curl_arm(ef_stand(20.0, 70.0, feet=CCS_FEET), 'R', CCS_FLEX * v, 0.0)
    K, H = joint(p, 'shinL'), joint(p, 'thighL')
    t = [K[i] + 0.25 * (H[i] - K[i]) - (0.085 if i == 1 else 0.0) for i in range(3)]         # vorn auf dem Oberschenkel
    return CA['arm_exact'](p, 'L', t, [1.0, 0.3, 0.2])


_CCS, _CCS_SEQ = track(ccs_pose, ('A', 0.0), [('O', 24, 1.0), ('O2', 7, 1.0), ('A', 51, 0.0)])
mv('ex-standing-concentration-curl', _CCS,
   ('Stand, Füße 50 cm, Knie 20° gebeugt, Oberkörper 70° vor (Schultern 104 cm); die linke Hand stützt sich auf den '
    'linken Oberschenkel; Kurzhantel 10 kg rechts im Untergriff, der Arm hängt senkrecht (Ellbogen 75 cm, Hantel 43 cm).',
    {'O': 'Ellbogen beugt 0 → 145°, die Hantel steigt im Halbkreis um den Ellbogen zur Schulter (101 cm); kurz '
          'halten.',
     'A': 'Langsam senken bis zur vollen Streckung.'},
    'Oberarm senkrecht, Oberkörper 70° vor.', 'Oberkörper richtet sich nicht auf.'),
   seq_of(_CCS_SEQ), cam_front_right(70, 0.90, target=(0.0, -0.35, 0.75)), props=dumbbell('R', 10),
   soll={'A': {'ellbogenR': (0, 3), 'schulterR': (None, None, 104), 'griffR': {'xyz': (None, None, 43), 'tol': 3}},
         'O': {'ellbogenR': CCS_FLEX, 'griffR': {'xyz': (None, None, 101), 'tol': 3}}})


# ---------- #2896 Reverse Curl mit Kurzhanteln ----------
def rdc_flex(z):
    lo, hi = 100.0, 160.0
    for _ in range(40):
        m = (lo + hi) / 2
        if grip(sc_arm(ef_stand(), 'R', 1.0, flex=m, turn0=180.0, turn1=180.0), 'R')[2] < z:
            lo = m
        else:
            hi = m
    return round((lo + hi) / 2, 1)


RDC_FLEX = rdc_flex(1.38 + STAND_DZ / 100)


def rdc_pose(v):
    return sc_pose(v, v, flex=RDC_FLEX, turn0=180.0, turn1=180.0)


_RDC, _RDC_SEQ = track(rdc_pose, ('A', 0.0), [('O', 24, 1.0), ('O2', 7, 1.0), ('A', 41, 0.0)])
mv('ex-standing-dumbbell-reverse-curl', _RDC,
   ('Stand, Fersen 25 cm, Knie locker; zwei Kurzhanteln 10 kg im Obergriff (Handrücken nach vorn), Hanteln vor den '
    'Oberschenkeln (78 cm).',
    {'O': f'Ellbogen beugt auf {RDC_FLEX:.0f}°, die Hanteln steigen im Halbkreis bis 138 cm, Handgelenke gerade; kurz '
          'halten.',
     'A': 'Langsam senken bis zur vollen Streckung.'},
    'Oberarme, Handgelenke gerade.', 'Füße flach am Boden.'),
   seq_of(_RDC_SEQ), cam_front_right(30), props=dumbbell('L', 10) + dumbbell('R', 10),
   soll={'A': {'ellbogenR': (0, 3), 'griffR': {'xyz': (None, None, 78 + STAND_DZ), 'tol': 4}},
         'O': {'ellbogenR': RDC_FLEX, 'griffR': {'xyz': (None, None, 138 + STAND_DZ), 'tol': 2}}})


# ---------- #2897 Curl im Stand nach außen (Inner Biceps Curl) ----------
# Oberarme 10° abgespreizt, Ellbogen an den Rippen; gebeugt wird nach außen oben (80° aus der Vorwärtsrichtung) bis
# 125°: Hanteln 134 cm, 27 cm außerhalb der Schultern (weiter außen geht es nur mit abgespreizten Ellbogen).
SIB_FLEX, SIB_BEND, SIB_OUT = 125.0, 80.0, 10.0


def sib_pose(v):
    p = ef_stand()
    a = math.radians(SIB_BEND)
    for sd, sx in (('R', -1), ('L', 1)):
        p = curl_arm(p, sd, SIB_FLEX * v, 0.0, out=SIB_OUT, bend=[sx * math.sin(a), -math.cos(a), 0.0])
    return p


_SIB, _SIB_SEQ = track(sib_pose, ('A', 0.0), [('O', 24, 1.0), ('O2', 7, 1.0), ('A', 41, 0.0)])
mv('ex-standing-inner-biceps-curl', _SIB,
   ('Stand, Fersen 25 cm, Knie locker; zwei Kurzhanteln 10 kg im Untergriff, Handflächen nach vorn; Arme hängen 10° '
    'abgespreizt, Ellbogen an den Rippen.',
    {'O': 'Ellbogen beugt 0 → 125°, die Hanteln steigen schräg nach außen oben bis 134 cm, 27 cm außerhalb der '
          'Schultern; kurz halten.',
     'A': 'Langsam senken bis zur vollen Streckung.'},
    'Ellbogen am Körper.', 'Füße flach am Boden.'),
   seq_of(_SIB_SEQ), cam_front_right(15, 1.20), props=dumbbell('L', 10) + dumbbell('R', 10),
   soll={'A': {'ellbogenR': (0, 3), 'griffR': {'xyz': (None, None, 80 + STAND_DZ), 'tol': 5}},
         'O': {'ellbogenR': SIB_FLEX, 'griffR': {'xyz': (-16.5 - 27, None, 134 + STAND_DZ), 'tol': 3}}})


# ---------- #2898 Scheiben-Kneifgriff mit 10-kg-Scheiben ----------
# Wie #2867 mit zwei 10-kg-Scheiben (Ø 45 cm, je 3 cm); Rand 82 cm, Scheiben unten 37 cm; der Arm ist 12° abgespreizt.
PP2_R, PP2_D = 0.225, 0.03


def pp2_pose(knee):
    p = curl_arm(ef_stand(knee), 'R', 0.0, 90.0, out=12.0)
    g = grip(p, 'R')
    return dict(p, PLx=round(g[0] + 0.01, 4), PLy=round(g[1], 4), PLz=round(g[2] + 0.01 - PP2_R, 4))


_PP2_0 = pp2_pose(32.0)


def pp2_props():
    c = '#24272F'
    out = [{'t': 'line', 'from': {'at': 'p:PL', 'off': [a, 0.0, 0.0]}, 'to': {'at': 'p:PL', 'off': [b, 0.0, 0.0]},
            'r': PP2_R, 'color': c} for a, b in ((-PP2_D, -0.001), (0.001, PP2_D))]
    x, y, z = _PP2_0['PLx'], _PP2_0['PLy'], _PP2_0['PLz'] - PP2_R
    out.append(G.quader(x - 0.10, x + 0.10, y - 0.14, y + 0.14, z - 0.03, z, '#1A1C22'))
    out.append(G.rohr([x, y, 0.0], [x, y, z - 0.03], 0.025, G.TURM))
    out.append(G.quader(x - 0.15, x + 0.15, y - 0.15, y + 0.15, 0.0, 0.03, '#16181D'))
    return out


_PP2, _PP2_SEQ = track(pp2_pose, ('A', 32.0), [('H', 19, 5.0), ('H2', 62, 5.0), ('A', 15, 32.0)])
mv('ex-standing-olympic-plate-hand-squeeze', _PP2,
   ('Stand, Knie 32° gebeugt; zwei Hantelscheiben 10 kg (Ø 45 cm) stehen aneinander auf einem Ständer neben dem '
    'rechten Bein; rechter Arm hängt gestreckt (12° abgespreizt), die Hand fasst die Scheiben am oberen Rand: Finger '
    'außen, Daumen innen (Rand 82 cm, Scheiben unten 37 cm).',
    {'H': 'Aus den Beinen 3 cm hochheben (Knie 5°); Finger und Daumen pressen, Arm gestreckt; halten (im Clip 2,6 s).',
     'A': 'Absetzen.'},
    'Arm gestreckt, Rumpf aufrecht.', 'Kein Seitneigen zur Last.'),
   seq_of(_PP2_SEQ), cam_front_right(30, 0.80, dist=2.8, target=(-0.10, 0.0, 0.70)), props=pp2_props(),
   soll={'A': {'ellbogenR': (0, 3), 'griffR': {'xyz': (None, None, 80), 'tol': 3}},
         'H': {'ellbogenR': (0, 3), 'griffR': {'xyz': (None, None, 83), 'tol': 3}}})


# ---------- #2899 Einarmiger Kabelcurl im Stand ----------
# Kabelturm rechts neben der Figur (Schiene 40 cm neben dem rechten Fuß), Rolle tief, Einhandgriff; der rechte Arm
# beugt wie beim Kurzhantelcurl (Untergriff, Ellbogen 0 → 140°), der linke hängt.
OAC_ROLLE = [-0.53, -0.05, 0.10]


def oac_pose(v):
    return sc_arm(ef_stand(), 'R', v)


_OAC, _OAC_SEQ = track(oac_pose, ('A', 0.0), [('O', 24, 1.0), ('O2', 7, 1.0), ('A', 41, 0.0)])
mv('ex-standing-one-arm-cable-curl', _OAC,
   ('Kabelturm rechts neben der Figur, Rolle tief (10 cm), Einhandgriff. Stand, Fersen 25 cm, der rechte Fuß 40 cm '
    'neben dem Turm; rechter Arm gestreckt, Untergriff, Griff 80 cm; das Seil läuft schräg nach außen unten zur Rolle.',
    {'O': 'Ellbogen beugt 0 → 140°, der Griff steigt im Halbkreis bis vor die Schulter (138 cm); kurz halten.',
     'A': 'Langsam senken bis zur vollen Streckung.'},
    'Rumpf aufrecht, Oberarm.', 'Kein Seitneigen zum Turm.'),
   seq_of(_OAC_SEQ), cam_front_right(-20, 1.20, target=(-0.15, -0.05, 1.05)),
   props=G.mit_seil(G.kabelturm(OAC_ROLLE, 'rechts', 'handR', last=2),
                    round(math.dist(OAC_ROLLE, grip(_OAC['A'], 'R')), 4)) + [d_griff('R')],
   soll={'A': {'ellbogenR': (0, 3), 'griffR': {'xyz': (None, None, 80 + STAND_DZ), 'tol': 4}},
         'O': {'ellbogenR': SC_FLEX, 'griffR': {'xyz': (None, None, 138 + STAND_DZ), 'tol': 3}}})



# ---------- #2900 Einarmiger Curl über der Schrägbank im Stand ----------
# Stand hinter der Lehne (60°), Knie 15°, Oberkörper 40° vor: Schultergelenk 129 cm. Der rechte Oberarm liegt auf dem
# Polster, 60° nach vorn unten; die Lehne ist so gestellt, dass die Achsel an der Oberkante liegt (Oberkante 124 cm,
# die Figur steht 4 cm höher als die Bezugsfigur). Ellbogen 0 → OBC_FLEX: Hantel 76 → 129 cm, vor die Schulter.
OBC_A = math.radians(60.0)
OBC_U = [0.0, -math.cos(OBC_A), -math.sin(OBC_A)]
OBC_B = [0.0, -math.sin(OBC_A), math.cos(OBC_A)]
OBC_BODY = ef_stand(15.0, 40.0)


def obc_pose(flex):
    p = curl_arm(OBC_BODY, 'R', flex, 0.0, upper=OBC_U, bend=OBC_B)
    S, E = joint(OBC_BODY, 'upperarmR'), joint(OBC_BODY, 'thighL')
    return CA['arm_exact'](p, 'L', [0.10, S[1] + 0.02, 1.20], [1.0, 0.0, -0.3])


def obc_flex(z):
    lo, hi = 60.0, 160.0
    for _ in range(40):
        m = (lo + hi) / 2
        if grip(obc_pose(m), 'R')[2] < z:
            lo = m
        else:
            hi = m
    return round((lo + hi) / 2, 1)


OBC_S = joint(OBC_BODY, 'upperarmR')
OBC_FLEX = obc_flex(OBC_S[2])
_obc_d = [0.0, math.cos(OBC_A), math.sin(OBC_A)]            # entlang der Lehne nach oben
_obc_n = [0.0, -math.sin(OBC_A), math.cos(OBC_A)]
_obc_top = [OBC_S[i] - 0.065 * OBC_U[i] * 0 - 0.06 * _obc_n[i] - 0.02 * _obc_d[i] for i in range(3)]
OBC_PIVOT = (round(_obc_top[1] - 0.85 * _obc_d[1], 3), round(_obc_top[2] - 0.85 * _obc_d[2], 3))
_OBC, _OBC_SEQ = track(lambda v: obc_pose(OBC_FLEX * v), ('A', 0.0), [('O', 24, 1.0), ('O2', 7, 1.0), ('A', 51, 0.0)])
mv('ex-standing-one-arm-dumbbell-curl-over-incline-bench', _OBC,
   ('Schrägbank, Lehne 60°, Oberkante 124 cm. Stand hinter der Lehne, Knie 15°, Oberkörper 40° vor; die rechte Achsel '
    'liegt an der Oberkante, der Oberarm liegt auf der Lehne (60° nach vorn unten); die linke Hand hält die Oberkante; '
    'Kurzhantel 10 kg im Untergriff, Arm gestreckt (Hantel 76 cm).',
    {'O': f'Ellbogen beugt 0 → {OBC_FLEX:.0f}°, die Hantel steigt im Bogen um den Ellbogen vor die Schulter (129 cm); '
          'kurz halten.',
     'A': 'Langsam senken bis zur vollen Streckung.'},
    'Oberarm auf der Lehne, Beine.', 'Kein Schwung aus den Beinen.'),
   seq_of(_OBC_SEQ), cam_front_right(60, 1.10, target=(0.0, -0.45, 1.00)),
   props=G.hantelbank(60, 0, OBC_PIVOT) + dumbbell('R', 10),
   soll={'A': {'ellbogenR': (0, 3), 'griffR': {'xyz': (None, None, 76), 'tol': 3}},
         'O': {'ellbogenR': OBC_FLEX, 'griffR': {'xyz': (None, None, round(100 * OBC_S[2])), 'tol': 2}}})


# ---------- #2901 Handgelenkcurl hinter dem Rücken im Stand ----------
# Stand, Fersen 30 cm; Arme hängen gestreckt, 10° nach hinten, Langhantel 30 kg hinter dem Gesäß, Handflächen nach
# hinten, schulterbreit. Abrollen wie bei den Fingercurls (#2840): die Stange wandert BB_ROLL an den Fingern entlang
# bis an die Fingerspitzen (84 → 77 cm); dann schließen die Finger und das Handgelenk beugt 65° nach hinten oben (90 cm).
BTB_FEET = {'L': (0.15, 0.0), 'R': (-0.15, 0.0)}
BTB_ROLL, BTB_W = 0.07, 65.0


def btb_pose(w, k):
    p = bar_arms(ef_stand(feet=BTB_FEET), 0.0, 0.20, turn=180.0, fwd=-10.0, wrist=round(w, 3))
    W, g = joint(p, 'handR'), grip(p, 'R')
    d = _n([g[i] - W[i] for i in range(3)])
    return dict(p, BBy=round(p['BBy'] + k * BTB_ROLL * d[1], 4), BBz=round(p['BBz'] + k * BTB_ROLL * d[2], 4))


_BTB, _BTB_SEQ = track(lambda v: btb_pose(*v), ('A', (0.0, 0.0)),
                       [('R', 24, (0.0, 1.0)), ('F', 24, (BTB_W, 0.0)), ('F2', 10, (BTB_W, 0.0)), ('A', 14, (0.0, 0.0))])
mv('ex-standing-palms-up-barbell-behind-the-back-wrist-curl', _BTB,
   ('Stand, Fersen 30 cm; Arme hängen gestreckt, leicht hinter dem Körper; Langhantel 30 kg hinter dem Gesäß (84 cm), '
    'Griff schulterbreit, Handflächen nach hinten.',
    {'R': 'Abrollen: die Finger öffnen sich, die Stange sinkt bis an die Fingerspitzen (77 cm).',
     'F': 'Die Finger schließen, die Handgelenke beugen nach hinten oben; die Stange steigt auf 90 cm, hinter dem '
          'Gesäß; kurz halten.',
     'A': 'Zurück, Handgelenke gerade.'},
    'Arme gestreckt, Rumpf.', 'Ellbogen bleiben gestreckt, Schultern ruhig.'),
   seq_of(_BTB_SEQ), {'cam': [-1.8, 1.9, 0.90], 'target': [0.0, 0.10, 0.85], 'lens': 40},
   props=barbell(PLATE_10),
   soll={'A': {'ellbogenR': (0, 3), 'griffR': {'xyz': (None, None, 84), 'tol': 3}},
         'F': {'ellbogenR': (0, 3)}})


# ---------- Handgelenkroller (#2902, #2910) ----------
# Stand; Arme gestreckt waagerecht vor dem Körper auf Schulterhöhe, Hände 25 cm auseinander im Obergriff am Stab
# (40 cm, Ø 4 cm). Abwechselnd beugt ein Handgelenk von 40° gestreckt auf 40° gebeugt (Vierteldrehung, das Seil wickelt
# 3 cm auf), das andere geht zurück und greift nach. Mit 140 cm Seil unter einem Stab in 145 cm Höhe hinge die Scheibe
# erst nach vier Vierteldrehungen frei; der Clip zeigt die Mitte eines Durchgangs (Scheibenmitte 70 cm), vier
# Vierteldrehungen auf (+12 cm), dann langsam zurück.
WR_HALF, WR_LOW = 0.125, 0.70


def wr_straight():
    p = ef_stand()
    for sd in 'RL':
        S = joint(p, 'upperarm' + sd)
        o = math.degrees(math.asin((WR_HALF - abs(S[0])) / CA['_arm_len'](sd)))
        p = curl_arm(p, sd, 0.0, 180.0, fwd=90.0, out=o, bend=[0.0, 0.0, 1.0], axis=(1.0, 0.0, 0.0))
    return p


_WR0 = wr_straight()
WR_BAR = [round((grip(_WR0, 'L')[i] + grip(_WR0, 'R')[i]) / 2, 4) for i in range(3)]
WR_HAND = math.dist(grip(_WR0, 'R'), joint(_WR0, 'handR'))


def wr_pose(v):
    """Der Stab bleibt am Platz; die Hände drehen um ihn: das Handgelenk liegt WR_HAND hinter dem Griff entgegen der
    um w gekippten Handrichtung, der Arm reicht dorthin."""
    wr, wl, up = v
    p = ef_stand()
    for sd, sx, w in (('R', -1, wr), ('L', 1, wl)):
        a = math.radians(w)
        d = [0.0, -math.cos(a), -math.sin(a)]
        g = [grip(_WR0, sd)[0], WR_BAR[1], WR_BAR[2]]
        W = [g[i] - WR_HAND * d[i] for i in range(3)]
        p = arm_wrist(p, sd, W, [sx * 0.3, 0.0, -1.0], [0.0, 0.0, -1.0], round(w, 3))
    return dict(p, BBx=0.0, BBy=WR_BAR[1], BBz=WR_BAR[2], WTx=0.0, WTy=WR_BAR[1], WTz=round(WR_LOW + up, 4))


def wr_props():
    return [G.rohr({'at': 'p:BB', 'off': [-0.20, 0.0, 0.0]}, {'at': 'p:BB', 'off': [0.20, 0.0, 0.0]}, 0.02, '#3A3F4A'),
            G.rohr({'at': 'p:BB', 'off': [0.0, 0.0, 0.0]}, {'at': 'p:WT', 'off': [0.0, 0.0, 0.115]}, 0.004, '#C9C2B0'),
            {'t': 'line', 'from': {'at': 'p:WT', 'off': [-0.01, 0.0, 0.0]}, 'to': {'at': 'p:WT', 'off': [0.01, 0.0, 0.0]},
             'r': 0.115, 'color': '#24272F'}]


WR_SEQ = [('R1', 14, (40.0, -40.0, 0.03)), ('L1', 14, (-40.0, 40.0, 0.06)), ('R2', 14, (40.0, -40.0, 0.09)),
          ('L2', 14, (-40.0, 40.0, 0.12)), ('D1', 19, (40.0, -40.0, 0.09)), ('D2', 19, (-40.0, 40.0, 0.06)),
          ('D3', 19, (40.0, -40.0, 0.03)), ('A', 19, (-40.0, -40.0, 0.0))]
WR_TEXT = ('Stand, Fersen 25 cm, Knie locker; Arme gestreckt waagerecht vor dem Körper auf Schulterhöhe, Hände 25 cm '
           'auseinander im Obergriff am Stab des Handgelenkrollers (40 cm, Ø 4 cm); am Seil hängt eine 5-kg-Scheibe.',
           {'R1': 'Rechtes Handgelenk beugt von 40° gestreckt auf 40° gebeugt, der Stab dreht eine Vierteldrehung zum '
                  'Körper; die Scheibe steigt 3 cm.',
            'L1': 'Ebenso links, die rechte Hand greift nach.',
            'D1': 'Abwickeln: dieselben Bewegungen rückwärts, langsam; die Scheibe sinkt.'},
           'Arme gestreckt auf Schulterhöhe.', 'Arme sinken nicht, kein Drehen aus den Schultern.')
WR_SOLL = {'A': {'ellbogenR': (0, 3), 'ellbogenL': (0, 3), 'griffR': {'xyz': (None, None, 141 + STAND_DZ), 'tol': 3}}}
_WRF, _WRF_SEQ = track(wr_pose, ('A', (-40.0, -40.0, 0.0)), WR_SEQ)
mv('ex-standing-rope-forearm', _WRF, WR_TEXT, seq_of(_WRF_SEQ), cam_front_right(30, 1.20, target=(0.0, -0.30, 1.05)),
   props=wr_props(), soll=WR_SOLL)


# ---------- #2903 Kabelcurl mit gerader Stange ----------
# Wie #2816 (Stand 30 cm vor dem Turm, Rolle tief, Untergriff 40 cm, Ellbogen 0 → 140°, Stange 80 → 138 cm).
_SBK, _SBK_SEQ = track(lambda v: bc_pose(v, half=KC_HALF), ('A', 0.0), [('O', 24, 1.0), ('O2', 7, 1.0), ('A', 41, 0.0)])
mv('ex-straight-bar-cable-curls', _SBK,
   ('Kabelturm vor der Figur, Rolle tief (10 cm), gerade Stange. Stand 30 cm vor dem Turm, Fersen 25 cm, Knie locker; '
    'Untergriff, Handmitten 40 cm; Arme gestreckt, Stange vor den Oberschenkeln (80 cm).',
    {'O': 'Ellbogen beugt auf 140°, die Stange steigt im Halbkreis bis vor das Schlüsselbein (138 cm); kurz halten.',
     'A': 'Senken bis zur vollen Streckung.'},
    'Oberarme, Rumpf.', 'Kein Schwung.'),
   seq_of(_SBK_SEQ), cam_front_right(65, 1.20, target=(0.0, -0.25, 1.00)),
   props=turm_vorn(KC_ROLLE, 'p:BB', round(math.dist(KC_ROLLE, [_SBK['A']['BB' + k] for k in 'xyz']), 4), last=3)
   + kabel_stange(),
   soll={'A': {'ellbogenR': (0, 3), 'ellbogenL': (0, 3), 'griffR': {'xyz': (None, None, 80 + STAND_DZ), 'tol': 4}},
         'O': {'ellbogenR': BC_FLEX, 'ellbogenL': BC_FLEX, 'griffR': {'xyz': (None, None, 138 + STAND_DZ), 'tol': 4}}})



# ---------- Curls am Schlingentrainer (#2904–#2906) ----------
# Schlingentrainer an der hinteren oberen Querstange eines Racks (Anker 225 cm, 40 cm vor den Fersen), Körper gestreckt
# von den Fersen (wie Rudern am Schlingentrainer #2638), Start 30° zurückgelehnt (60° zum Boden), Arme gestreckt in
# Linie mit den Gurten (42° über der Waagerechten), Neutralgriff. Beim Beugen senken sich die Oberarme in die
# Waagerechte, die Ellbogen beugen 0 → 130°, die Fäuste kommen neben die Stirn. Die Hände bleiben auf dem Kreis der
# gespannten Gurte: der Körper richtet sich dabei so weit auf, wie die Gurte es verlangen (oben 78°, 12° zurück).
TC_A = [0.0, -0.40, 2.25]
TC_TH0, TC_FLEX = 60.0, 130.0


def _tc_setup():
    S0 = joint(HP['irs_body'](TC_TH0), 'upperarmR')
    L = CA['_arm_len']('R') - 1e-4
    v = [TC_A[1] - S0[1], TC_A[2] - S0[2]]
    e0 = math.atan2(v[1], -v[0])
    g0 = [S0[1] + L * math.cos(e0) * -1, S0[2] + L * math.sin(e0)]
    return e0, math.hypot(g0[0] - TC_A[1], g0[1] - TC_A[2])


TC_E0, TC_R = _tc_setup()


def tc_arm(p, sd, v, turn=90.0):
    el = TC_E0 * (1.0 - v)
    return curl_arm(p, sd, TC_FLEX * v, turn, upper=[0.0, -math.cos(el), math.sin(el)],
                    bend=[0.0, math.sin(el), math.cos(el)])


def tc_theta(v, turn=90.0):
    lo, hi = TC_TH0 - 5.0, 90.0
    for _ in range(36):
        m = (lo + hi) / 2
        g = grip(tc_arm(HP['irs_body'](m), 'R', v, turn), 'R')
        if math.hypot(g[1] - TC_A[1], g[2] - TC_A[2]) > TC_R:
            lo = m
        else:
            hi = m
    return round((lo + hi) / 2, 3)


def tc_pose(v, sides='RL', turn=90.0):
    v = round(v, 4)
    p = HP['irs_body'](tc_theta(v, turn) if v else TC_TH0)
    for sd in sides:
        p = tc_arm(p, sd, v, turn)
    if sides == 'R':
        p = curl_arm(p, 'L', 0.0, 90.0, out=75.0)
    return p


TC_TH1 = tc_theta(1.0)


def tc_props(sides='LR'):
    return (G.rack(0.0, TC_A[1] - 1.175, ablage=0.30)
            + [G.rohr([0.0, TC_A[1], 2.28], [0.0, TC_A[1], TC_A[2]], 0.012, G.SCHWARZ)]
            + G.schlingentrainer(tuple(TC_A), seiten=sides, stange=0))


TC_CAM = {'cam': [-3.2, 0.30, 1.30], 'target': [0.0, 0.10, 1.20], 'lens': 28}
TC_SOLL = {'A': {'ellbogenR': (0, 3)}, 'O': {'ellbogenR': (TC_FLEX, 3)}}
_TGC, _TGC_SEQ = track(tc_pose, ('A', 0.0), [('O', 29, 1.0), ('O2', 7, 1.0), ('A', 46, 0.0)])
mv('ex-trx-gorilla-biceps-curl', _TGC,
   ('Schlingentrainer an der Querstange eines Racks (Anker 225 cm, 40 cm vor den Fersen); Stand, Füße flach, Körper '
    'gestreckt 30° zurückgelehnt; Arme gestreckt schulterbreit nach vorn oben in Linie mit den Gurten, Neutralgriff.',
    {'O': f'Ellbogen beugen 0 → 130°, die Oberarme senken sich in die Waagerechte, die Fäuste kommen neben die Stirn; '
          f'der Körper richtet sich mit den gespannten Gurten auf {90 - TC_TH1:.0f}° auf; kurz halten.',
     'A': 'Langsam zurück, bis die Arme gestreckt sind.'},
    'Körperlinie, Oberarme oben waagerecht.', 'Ellbogen sinken nicht, Hüfte knickt nicht.'),
   seq_of(_TGC_SEQ), TC_CAM, props=tc_props(), soll=TC_SOLL)


# ---------- #2905 Hammercurl am Schlingentrainer ----------
_THC, _THC_SEQ = track(tc_pose, ('A', 0.0), [('O', 29, 1.0), ('O2', 7, 1.0), ('A', 46, 0.0)])
mv('ex-trx-hammer-curl', _THC,
   ('Schlingentrainer an der Querstange eines Racks (Anker 225 cm, 40 cm vor den Fersen); Stand, Füße flach, Körper '
    'gestreckt 30° zurückgelehnt; Arme gestreckt in Linie mit den Gurten, Hammergriff (Daumen oben).',
    {'O': f'Ellbogen beugen 0 → 130° im Hammergriff, die Oberarme senken sich in die Waagerechte, die Fäuste kommen '
          f'neben die Stirn; der Körper richtet sich mit den gespannten Gurten auf {90 - TC_TH1:.0f}° auf; kurz halten.',
     'A': 'Langsam zurück, bis die Arme gestreckt sind.'},
    'Oberarme, Körperlinie.', 'Hüfte knickt nicht.'),
   seq_of(_THC_SEQ), TC_CAM, props=tc_props(), soll=TC_SOLL)



# ---------- #2906 Einarmiger Curl am Schlingentrainer ----------
# Nur der rechte Gurt; der linke Arm ist seitlich abgespreizt. Der Rumpf dreht nicht auf.
_TSC, _TSC_SEQ = track(lambda v: tc_pose(v, 'R', 0.0), ('A', 0.0), [('O', 29, 1.0), ('O2', 7, 1.0), ('A', 46, 0.0)])
TC_TH1S = tc_theta(1.0, 0.0)
mv('ex-trx-single-arm-bicep-curl', _TSC,
   ('Schlingentrainer an der Querstange eines Racks (Anker 225 cm, 40 cm vor den Fersen), ein Griff; Stand mit Blick '
    'zum Anker, Körper gestreckt 30° zurückgelehnt; rechter Arm gestreckt nach vorn oben in Linie mit dem Gurt, '
    'Untergriff; linker Arm seitlich abgespreizt.',
    {'O': f'Ellbogen beugt 0 → 130°, der Oberarm senkt sich in die Waagerechte, die Hand kommt neben die Stirn; der '
          f'Körper kommt mit dem gespannten Gurt auf {90 - TC_TH1S:.0f}° hoch, der Rumpf dreht nicht; kurz halten.',
     'A': 'Langsam zurück, bis der Arm gestreckt ist.'},
    'Körperlinie.', 'Rumpf dreht nicht auf.'),
   seq_of(_TSC_SEQ), TC_CAM, props=tc_props('R'), soll=TC_SOLL)


# ---------- #2907 Scott-Curl mit zwei Kurzhanteln ----------
# Scott-Bank wie #2871; je Hand eine Kurzhantel 8 kg im Untergriff, Griffmitten 30 cm auseinander; Ellbogen 15 → 125°:
# Hanteln 83 → 131 cm.
def pdc_pose(v):
    p = prb_pose(v, half=0.15)
    return {k: x for k, x in p.items() if not k.startswith('BB')}


_PDC, _PDC_SEQ = track(pdc_pose, ('A', 0.0), [('O', 29, 1.0), ('O2', 10, 1.0), ('A', 53, 0.0)])
mv('ex-two-arm-dumbbell-preacher-curl', _PDC,
   ('Scott-Bank, Polster 45°: Sitz 64 cm, Achseln an der Oberkante, Brust am Polster, Füße flach; Oberarme liegen auf '
    'dem Polster, Ellbogen 99 cm; zwei Kurzhanteln 8 kg im Untergriff, 30 cm auseinander, Handflächen nach oben; '
    'Ellbogen 15°, Hanteln 83 cm.',
    {'O': 'Beide Ellbogen beugen 15 → 125°, die Hanteln steigen im Bogen bis 131 cm und bleiben 30 cm auseinander; '
          '0,4 s halten.',
     'A': 'Langsam senken bis 15° vor der Streckung.'},
    'Oberarme auf dem Polster.', 'Hanteln wandern nicht auseinander.'),
   seq_of(_PDC_SEQ), cam_front_right(65, 1.10, target=(0.0, -0.40, 0.90)),
   props=scott_bank(PR_TOP, PR_SEAT) + dumbbell('L', 8) + dumbbell('R', 8),
   soll={'A': {'ellbogenR': (15, 3), 'ellbogenL': (15, 3), 'griffR': {'xyz': (-15, None, 83), 'tol': 3}},
         'O': {'ellbogenR': (125, 3), 'ellbogenL': (125, 3), 'griffR': {'xyz': (-15, None, 131), 'tol': 3}}})



# ---------- #2908 Langhantelcurl im weiten Griff ----------
WGC_HALF = 0.35


def wgc_flex(z):
    lo, hi = 100.0, 160.0
    for _ in range(40):
        m = (lo + hi) / 2
        if grip(bc_pose(1.0, half=WGC_HALF, flex=m), 'R')[2] < z:
            lo = m
        else:
            hi = m
    return round((lo + hi) / 2, 1)


WGC_FLEX = wgc_flex(1.36 + STAND_DZ / 100)
_WGC, _WGC_SEQ = track(lambda v: bc_pose(v, half=WGC_HALF, flex=WGC_FLEX), ('A', 0.0),
                       [('O', 24, 1.0), ('O2', 14, 1.0), ('A', 43, 0.0)])
mv('ex-wide-grip-standing-barbell-curl', _WGC,
   ('Stand, Fersen 25 cm, Knie locker; Langhantel 20 kg im Untergriff, Hände 70 cm auseinander, Arme gestreckt, Stange '
    'vor den Oberschenkeln (83 cm; die weit abgespreizten Arme reichen nicht tiefer).',
    {'O': f'Ellbogen beugen auf {WGC_FLEX:.0f}°, die Stange steigt im Halbkreis bis 136 cm; 0,6 s halten.',
     'A': 'Senken bis zur vollen Streckung.'},
    'Oberarme, Rumpf.', 'Kein Schwung.'),
   seq_of(_WGC_SEQ), BC_CAM, props=barbell(PLATE_5),
   soll={'A': {'ellbogenR': (0, 3), 'ellbogenL': (0, 3), 'griffR': {'xyz': (-35, None, 83 + STAND_DZ), 'tol': 3}},
         'O': {'ellbogenR': WGC_FLEX, 'griffR': {'xyz': (-35, None, 136 + STAND_DZ), 'tol': 2}}})


# ---------- #2909 Handgelenkcurl mit Kurzhanteln ----------
# Wie #2884.
_WCD, _WCD_SEQ = track(lambda v: wc_pose(v, palm_up=True, pt=None), ('A', 0.0),
                       [('D', 24, -60.0), ('U', 24, 70.0), ('U2', 10, 70.0), ('A', 14, 0.0)])
mv('ex-wrist-curl-dumbbells', _WCD,
   ('Sitz am Ende einer Flachbank, Füße 34 cm auseinander, Oberschenkel fast waagerecht; Oberkörper 46° vor; Unterarme '
    'liegen der Länge nach auf den Oberschenkeln, Handgelenke 3 cm vor den Knien; je Hand eine Kurzhantel 8 kg im '
    'Untergriff.',
    {'D': 'Handgelenke strecken nach unten (60°), die Hanteln sinken 8 cm unter Kniehöhe (47 cm).',
     'U': 'Handgelenke beugen bis 70° nach oben, Handflächen zum Rumpf (62 cm); kurz halten.',
     'A': 'Zurück in die Mitte.'},
    'Unterarme auf den Oberschenkeln, Ellbogen, Rumpf.', 'Gesäß auf der Bank, Füße flach am Boden.'),
   seq_of(_WCD_SEQ), WC_CAM, props=G.flachbank(0.0, 0.50, laengs='y') + dumbbell('L', 8) + dumbbell('R', 8),
   soll={'A': {'griffR': (None, None, 55)}, 'D': {'griffR': (None, None, 47)}, 'U': {'griffR': (None, None, 62)}})


# ---------- #2910 Handgelenkroller ----------
# Wie #2902.
_WRL, _WRL_SEQ = track(wr_pose, ('A', (-40.0, -40.0, 0.0)), WR_SEQ)
mv('ex-wrist-roller', _WRL, WR_TEXT, seq_of(_WRL_SEQ), cam_front_right(30, 1.20, target=(0.0, -0.30, 1.05)),
   props=wr_props(), soll=WR_SOLL)



# ---------- #2911 Unterarmdrehen mit kurzer Stange ----------
# Sitz am Bankende wie #2885; der rechte Unterarm liegt auf dem rechten Oberschenkel, die Hand ragt über das Knie, die
# linke Hand hält den rechten Unterarm. Eine kurze Stange (40 cm, 1,5 kg) ist am unteren Ende gefasst und steht aus der
# Faust senkrecht nach oben (Daumen oben, Stangenende 35 cm über der Hand). Der Unterarm dreht 90° nach innen (Stange
# kippt nach links bis waagerecht) und 90° nach außen (nach rechts).
WRS_LEN = 0.35


def wrs_pose(a):
    p = wc_body()
    t = math.radians(a)
    p = arm_wrist(p, 'R', wc_wrist(p, 'R'), [0.0, 0.4, -1.0], [math.cos(t), 0.0, -math.sin(t)], 0.0)
    E, W = joint(p, 'forearmR'), joint(p, 'handR')
    tgt = [E[i] + 0.35 * (W[i] - E[i]) + (0.06 if i == 2 else 0.0) for i in range(3)]
    p = arm_wrist(p, 'L', tgt, [0.6, 0.2, -0.6], [0.0, 0.0, -1.0], 0.0)
    g, ax = grip(p, 'R'), grip_axis(p, 'R')
    tip = [g[i] - WRS_LEN * ax[i] for i in range(3)]
    low = [g[i] + 0.05 * ax[i] for i in range(3)]
    out = dict(p)
    for k, v in (('H0', low), ('H1', tip)):
        out.update({k + 'x': round(v[0], 4), k + 'y': round(v[1], 4), k + 'z': round(v[2], 4)})
    return out


def wrs_props():
    return [G.rohr({'at': 'p:H0'}, {'at': 'p:H1'}, 0.014, G.METALL, 0.9)]


_WRS, _WRS_SEQ = track(wrs_pose, ('A', 0.0), [('I', 36, 90.0), ('M', 12, 0.0), ('O', 36, -90.0), ('A', 12, 0.0)])
mv('ex-wrist-rotations-with-straight-bar', _WRS,
   ('Sitz am Ende einer Flachbank, Füße 34 cm auseinander, Oberkörper 46° vor; der rechte Unterarm liegt der Länge nach '
    'auf dem rechten Oberschenkel, die Hand ragt über das Knie; die linke Hand hält den Unterarm. Eine kurze Stange '
    '(1,5 kg) ist am unteren Ende gefasst und steht senkrecht nach oben, Daumen oben.',
    {'I': 'Der Unterarm dreht nach innen, die Stange kippt 90° nach links, bis sie waagerecht liegt.',
     'M': 'Zurück, die Stange steht wieder senkrecht.',
     'O': 'Der Unterarm dreht nach außen, die Stange kippt 90° nach rechts bis waagerecht.',
     'A': 'Zurück in die Senkrechte.'},
    'Unterarm auf dem Oberschenkel.', 'Der Ellbogen hebt nicht ab.'),
   seq_of(_WRS_SEQ), cam_front_right(10, 0.80, dist=2.4, target=(-0.10, -0.40, 0.65)),
   props=G.flachbank(0.0, 0.50, laengs='y') + wrs_props())


# ---------- #2912 Zottman Curl ----------
# Stand, Kurzhanteln 10 kg im Neutralgriff. Hoch im Untergriff (in den ersten 60° gedreht), oben 180° in den
# Obergriff, langsam im Obergriff senken, unten zurück in den Neutralgriff. (Anteil der Beugung, Drehung).
def zc_pose(v):
    f, t = v
    p = ef_stand()
    for sd in 'RL':
        p = curl_arm(p, sd, SC_FLEX * f, t, fwd=SC_FWD * f)
    return p


_ZC, _ZC_SEQ = track(zc_pose, ('A', (0.0, 90.0)),
                     [('Q', 10, (0.43, 0.0)), ('O', 14, (1.0, 0.0)), ('R', 10, (1.0, 180.0)), ('D', 58, (0.0, 180.0)),
                      ('A', 14, (0.0, 90.0))])
_s0, _s1 = sc_soll()
mv('ex-zottman-curl', _ZC,
   ('Stand, Fersen 25 cm, Knie locker; zwei Kurzhanteln 10 kg, Arme hängen, Handflächen zueinander; Hanteln 80 cm.',
    {'Q': 'Hoch im Untergriff: die Hände drehen in den ersten 60° nach außen, Handflächen nach oben.',
     'O': 'Ellbogen beugen bis 140°, die Hanteln steigen im Halbkreis bis 140 cm vor die Schultern.',
     'R': 'Oben drehen die Unterarme 180° in den Obergriff.',
     'D': 'Im Obergriff langsam senken bis zur Streckung.',
     'A': 'Unten zurück in den Neutralgriff.'},
    'Oberarme.', 'Nicht auf halbem Weg drehen.'),
   seq_of(_ZC_SEQ), cam_front_right(30), props=dumbbell('L', 10) + dumbbell('R', 10),
   soll={'A': _s0, 'O': _s1, 'R': _s1})



# ---------- #2913 Zottman Curl an der Scott-Bank ----------
# Wie #2891 (rechter Oberarm mittig auf dem Polster, linke Hand am Ellbogen, Ellbogen 15 → 125°, Hantel 88 → 131 cm);
# hoch im Untergriff, oben 180° in den Obergriff, im Obergriff senken, unten zurückdrehen.
def zp_pose(v):
    f, t = v
    flex = PR_FLEX0 + (PR_FLEX1 - PR_FLEX0) * f
    p = curl_arm(pr_body(), 'R', flex, t, upper=OSP_U, bend=list(PR_N))
    E = joint(p, 'forearmR')
    return CA['arm_exact'](p, 'L', [E[i] + 0.06 * PR_N[i] + (0.02 if i == 0 else 0.0) for i in range(3)],
                           [1.0, -0.2, -0.6])


_ZP, _ZP_SEQ = track(zp_pose, ('A', (0.0, 0.0)),
                     [('O', 24, (1.0, 0.0)), ('R', 16, (1.0, 180.0)), ('D', 52, (0.0, 180.0)), ('A', 18, (0.0, 0.0))], step=2)
mv('ex-zottman-preacher-curl', _ZP,
   ('Scott-Bank: Sitz 64 cm, Oberkörper 20° vor; der rechte Oberarm liegt mittig auf dem Polster, die linke Hand auf '
    'dem rechten Ellbogen; Kurzhantel 10 kg im Untergriff, Ellbogen 15°, Hantel 88 cm.',
    {'O': 'Hoch im Untergriff: Ellbogen 15 → 125°, die Hantel steigt bis 131 cm.',
     'R': 'Oben dreht der Unterarm 180° in den Obergriff.',
     'D': 'Im Obergriff langsam senken bis 15° vor der Streckung.',
     'A': 'Unten zurück in den Untergriff.'},
    'Oberarm auf dem Polster.', 'Nicht auf halbem Weg drehen.'),
   seq_of(_ZP_SEQ), cam_front_right(65, 1.10, target=(0.0, -0.40, 0.90)),
   props=scott_bank(PR_TOP, PR_SEAT) + dumbbell('R', 10),
   soll={'A': {'ellbogenR': (15, 3), 'griffR': {'xyz': (None, None, 88), 'tol': 3}},
         'O': {'ellbogenR': (125, 3), 'griffR': {'xyz': (None, None, 131), 'tol': 3}}})


# ---------- Arme anatomisch gedreht ----------
def arme_laengs(m):
    """Oberarm mit dem Bizeps zur Beugeseite des Ellbogens, Unterarm halb zwischen Oberarm und Hand gedreht. Richtungen und
    Hände bleiben (armdrehung.py; dort legt arme_drehen auch die Hand fest, hier tun das curl_arm und set_palm)."""
    import armdrehung as AD
    from lib import _matrix
    namen = AD._reihe(m)
    neu = {n: dict(m['poses'][n]) for n in namen}
    for sd, sg in (('R', 1), ('L', -1)):
        lage, dirs, vorn, _ = AD._ellbogen(m, sd, namen)
        if vorn is None:
            continue
        frei = ("'hand%s'" % sd) not in repr(m['props']) and all(
            AD._achse(m, m['poses'][n], lage[n], sd) is None for n in namen)
        for n in namen:
            u, f, h = dirs[n]
            vf = AD._mit(u, f, vorn[n])
            vh = AD._mit(f, h, vf)
            hand = AD.np.array(_matrix('hand' + sd, neu[n].get('hand' + sd, 0.0)))[:3, :3] @ AD.VORN
            w = (sg * AD._winkel(vh, hand, h) + 270.0) % 360.0 - 270.0     # 0 Untergriff, −90 neutral, −180 Obergriff
            if frei and not -190.0 < w < 30.0:          # aufgestützte Hand: Handfläche zur Unterlage statt nach außen verdreht
                w = -180.0
                neu[n]['hand' + sd] = AD._lage('hand' + sd, h, AD._um(h, sg * w, vh))
            neu[n]['upperarm' + sd] = AD._lage('upperarm' + sd, u, vorn[n])
            neu[n]['forearm' + sd] = AD._lage('forearm' + sd, f, AD._um(f, sg * w / 2, vf))
    m['poses'].update(neu)


for _m in M.values():
    arme_laengs(_m)


# ---------- Beine ohne Drehung um die eigene Achse ----------
def legs_untwisted(m):
    """Beine mit gleichen Richtungen, aber nicht um die eigene Achse gerollt: Bei gebeugter Hüfte wählt ankle_to sonst
    einen um rund 60 Grad verdrehten Oberschenkel, am Schlingentrainer gerollte Füße. Nur wo mehr als 25 Grad anliegen."""
    from lib import _matrix, feet_on_floor, fk
    legs = [b + sd for b in ('thigh', 'shin', 'foot') for sd in 'LR']
    poses = {k: feet_on_floor(p, ROOT0, *m.get('knoechel', (0.088, 0.045)))  # wie bauen.py
             for k, p in m['poses'].items()}
    if not any(abs(_matrix(b, p.get(b, 0.0))[2][0]) > math.sin(math.radians(25.0)) for p in poses.values() for b in legs):
        return
    for k, p in poses.items():
        r = fk(p, ROOT0)
        m['poses'][k] = dict(p, **{b: dir_to(b, [r[b][1][i] - r[b][0][i] for i in range(3)]) for b in legs})


for _m in M.values():
    legs_untwisted(_m)


# ---------- Sohle ----------
# Die Abläufe setzen das Sprunggelenk 8,8 cm über die Sohle, am Modell sind es 4,5 cm: Ohne Ausgleich schwebt die Figur.
for _m in M.values():
    _m['sole'] = 0.043


# ---------- Ohne Halt durch die Zwischenposen, Bildausschnitt ----------
for _m in M.values():
    _m['fluss'] = True
    bildausschnitt(_m)
