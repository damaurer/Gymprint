"""Neubau nach den Bewegungsabläufen (Epic #1861), Muster horizontal_press (horizontales Drücken, ab #2914). Helfer
anderer Ablauf-Module kommen über _load (nur Funktionen und Konstanten, ohne deren Posen zu rechnen)."""
import math

import geraete as G
from ablauf_lib import ROOT0, dir_to, joint


def _load(module):
    """Nur Importe, Funktionen und Konstanten (Großbuchstaben) eines Ablauf-Moduls ausführen; Konstanten, die auf
    berechnete Posen verweisen, fallen weg."""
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


OL = _load('ablauf_olympic')
CF = _load('ablauf_core_flexion')
timed, seq_of, _bis = CF['timed'], CF['seq_of'], CF['_bis']

M = {}
SPEC = {}
SOLL = {}


def mv(slug, poses, spec, seq, cam, props=(), ground='none', soll=None):
    mid = 'a-' + slug[3:]
    M[mid] = dict(cam, anchor=ROOT0, ground=ground, hold='none', props=list(props), poses=poses, seq=seq, slug=slug)
    SPEC[mid] = {'start': spec[0], 'pose': spec[1], 'ruhig': spec[2], 'boden': spec[3]}
    SOLL[mid] = soll or {}


def _updown(at, up, hold, down):
    """Schlüssel hin (Kosinus), halten, zurück: [(Bild, Name, Pose)] und Gesamtlänge."""
    step_u, step_d = max(1, round(up / 5)), max(1, round(down / 5))
    keys = [(f, 'A' if f == 0 else 'U%d' % f, at(0.5 - 0.5 * math.cos(math.pi * f / up)))
            for f in range(0, up - step_u // 2, step_u)]
    keys.append((up, 'O', at(1.0)))
    if hold:
        keys.append((up + hold, 'O2', at(1.0)))
    t0 = up + hold
    keys += [(f, 'D%d' % f, at(0.5 + 0.5 * math.cos(math.pi * (f - t0) / down)))
             for f in range(t0 + step_d, t0 + down - step_d // 2, step_d)]
    return timed(keys, t0 + down)


CX = _load('ablauf_chest_fly')
CA = _load('ablauf_carry')
HP = _load('ablauf_horizontal_pull')


# ---------- Floor Press mit Kettlebells (#2914 und folgende) ----------
# Rückenlage auf der Matte (1 cm), Knie gebeugt, Füße flach; Schultergelenke 12 cm über dem Boden. Kettlebell im
# Neutralgriff, die Kugel liegt außen auf dem Unterarm (Kugelmitte KR_DROP vom Griff, schräg nach außen unten).
# Oben Arm gestreckt senkrecht über dem Schultergelenk; unten liegt der Oberarm 45° vom Rumpf am Boden, der Unterarm
# steht senkrecht, Griff über der Brust.
AFP_MAT = 0.01
AFP_FEET_Y = 0.50
AFP_PIVOT_Z = 0.026                      # Schultergelenke 12 cm
AFP_ABD = 45.0                           # Oberarm unten 45° vom Rumpf
AFP_ELBOW_Z = 0.06                       # Ellbogengelenk am Boden (Ellbogen liegt auf der Matte)


def afp_body():
    return CX['lying'](0.0, (0.0, AFP_PIVOT_Z), feet_y=AFP_FEET_Y)


def _afp_ends(p, sd):
    """Griff oben und unten für die Seite sd."""
    sx = 1 if sd == 'L' else -1
    S = joint(p, 'upperarm' + sd)
    L1 = CX['_blen']('upperarm' + sd)
    L = CA['_arm_len'](sd) - 1e-4
    top = [S[0], S[1], S[2] + L]
    a = math.radians(AFP_ABD)
    dz = AFP_ELBOW_Z - S[2]
    h = math.sqrt(max(L1 * L1 - dz * dz, 0.0))
    E = [S[0] + sx * h * math.sin(a), S[1] - h * math.cos(a), AFP_ELBOW_Z]
    l2 = CX['_blen']('forearm' + sd) + 0.45 * CX['_blen']('hand' + sd)
    low = [E[0], E[1], E[2] + l2 - 1e-4]
    return top, low, E


def afp_arm(p, sd, e):
    """e = 0 oben (gestreckt), 1 unten (Oberarm am Boden)."""
    sx = 1 if sd == 'L' else -1
    S = joint(p, 'upperarm' + sd)
    top, low, E = _afp_ends(p, sd)
    t = [top[i] + (low[i] - top[i]) * e for i in range(3)]
    pole = [E[i] - S[i] for i in range(3)]
    pole = [pole[0], pole[1], pole[2] - 0.3 * (1 - e)]
    return CA['arm_exact'](p, sd, t, pole)


def afp_bell(p, sd, name):
    """Kettlebell name: Henkel im Neutralgriff (quer zum Unterarm, entlang des Körpers), Kugel außen auf dem Unterarm."""
    from lib import fk
    sx = 1 if sd == 'L' else -1
    f = fk(p, ROOT0)
    e, w = f['forearm' + sd]
    h, t = f['hand' + sd]
    g = [h[i] + 0.45 * (t[i] - h[i]) for i in range(3)]
    u = [w[i] - e[i] for i in range(3)]
    n = math.sqrt(sum(c * c for c in u))
    u = [c / n for c in u]
    out = [sx, 0.0, 0.0]
    k = sum(out[i] * u[i] for i in range(3))
    d = [out[i] - k * u[i] for i in range(3)]
    m = math.sqrt(sum(c * c for c in d))
    d = [c / m for c in d]
    r = [-0.45 * u[i] + 0.89 * d[i] for i in range(3)]
    m = math.sqrt(sum(c * c for c in r))
    R = [g[i] + HP['KR_DROP'] * r[i] / m for i in range(3)]
    ax = [u[1] * r[2] - u[2] * r[1], u[2] * r[0] - u[0] * r[2], u[0] * r[1] - u[1] * r[0]]   # Henkelachse ⟂ u, r
    m = math.sqrt(sum(c * c for c in ax))
    ax = [c / m * HP['KR_HW'] for c in ax]
    q = dict(p)
    for i, c in enumerate('xyz'):
        q[name + 'R' + c] = R[i]
        q[name + 'A' + c] = g[i] - ax[i]
        q[name + 'B' + c] = g[i] + ax[i]
    return q


def afp_pose(er, el):
    p = afp_body()
    p = afp_arm(p, 'R', round(er, 4))
    p = afp_arm(p, 'L', round(el, 4))
    p = afp_bell(p, 'R', 'KR')
    return afp_bell(p, 'L', 'KL')


# ---------- #2914 Floor Press im Wechsel ----------
# Beide Kettlebells oben; rechts senken (1,4 s), Oberarm ruht am Boden (0,4 s), drücken (1,0 s), oben (0,2 s);
# dann links, die andere bleibt oben. 6,0 s = 144 Bilder.
def afpa_poses():
    dn = lambda t: 0.5 - 0.5 * math.cos(math.pi * t)
    keys = []
    for o, side in ((0, 'R'), (72, 'L')):
        at = (lambda e: afp_pose(e, 0.0)) if side == 'R' else (lambda e: afp_pose(0.0, e))
        keys.append((o, 'A' if side == 'R' else 'M', at(0.0)))
        keys += [(o + f, '%s%d' % (side, o + f), at(dn(f / 34))) for f in (8, 17, 26)]
        keys.append((o + 34, side + 'U', at(1.0)))
        keys.append((o + 44, side + 'U2', at(1.0)))
        keys += [(o + f, '%s%d' % (side, o + f), at(dn(1 - (f - 44) / 24))) for f in (50, 56, 62)]
        keys.append((o + 68, side + 'O', at(0.0)))
    return timed(keys, 144)


_AFPA, _AFPA_KEYS = afpa_poses()
mv('ex-alternating-floor-press', _AFPA,
   ('Rückenlage auf der Matte, Knie gebeugt, Füße flach; zwei Kettlebells 16 kg im Neutralgriff, Kugel außen auf dem '
    'Unterarm, beide Arme gestreckt senkrecht über den Schultern (Griffe 73 cm).',
    {'RU': 'Rechts gesenkt: Oberarm 45° vom Rumpf am Boden, Unterarm senkrecht, Griff über der Brust; links bleibt oben.',
     'RU2': 'Oberarm ruht kurz am Boden, keine Federung.',
     'M': 'Rechts wieder gestreckt oben.',
     'LU': 'Links gesenkt, rechts bleibt oben.'},
    'Füße, Rücken, Kopf.',
    'Ellbogen prallen auf.'),
   seq_of(_AFPA_KEYS),
   {'cam': [-1.9, -1.5, 1.0], 'target': [0.0, 0.40, 0.25], 'lens': 35},
   props=[G.matte((0.0, 0.35), laengs='y')] + HP['kr_props'](('KR', 'KL'), OL['KB_YELLOW']))
