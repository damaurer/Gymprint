"""Neubau nach den Bewegungsabläufen (Epic #1861), Muster horizontal_pull (horizontales Ziehen, ab #2588). Helfer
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


# ---------- #2588 Wechselseitiges Rudern am hohen Kabelzug ----------
# Doppelkabelzug mit Rollen oben (210 cm), Rollenlinie 60 cm vor den Sprunggelenken; Schrittstellung (links vorn).
# Beide Arme gestreckt zu den Rollen (schräg nach vorn oben außen); abwechselnd zieht ein Arm den D-Griff mit dem
# Ellbogen nach hinten unten an die Schulter, der andere bleibt gestreckt. Rumpf aufrecht, dreht nicht.
AHC_ROLLE = (2.10, -0.60)
AHC_FEET = {'L': (0.12, -0.18), 'R': (-0.12, 0.17)}


def ahc_body():
    return CX['stand'](0.0, AHC_FEET, 5.0)


def ahc_arm(p, sd, e):
    """e = 0 gestreckt zur Rolle, 1 Griff an der Schulter (140 cm)."""
    S = joint(p, 'upperarm' + sd)
    sx = 1 if sd == 'L' else -1
    L = CA['_arm_len'](sd) - 1e-4
    r = [sx * 1.475, AHC_ROLLE[1], AHC_ROLLE[0]]
    v = [r[i] - S[i] for i in range(3)]
    n = math.sqrt(sum(c * c for c in v))
    ext = [S[i] + L * v[i] / n for i in range(3)]
    sh = [S[0] + sx * 0.04, S[1] - 0.13, 1.40]
    t = [ext[i] + (sh[i] - ext[i]) * e for i in range(3)]
    return CA['arm_exact'](p, sd, t, [sx * 0.6, 0.8 * e + 0.2, -0.5 * e - 0.3])


def ahc_pose(er, el):
    p = ahc_body()
    p = ahc_arm(p, 'R', round(er, 4))
    return ahc_arm(p, 'L', round(el, 4))


def ahc_poses():
    c = lambda t: 0.5 - 0.5 * math.cos(math.pi * t)
    keys = [(0, 'A', ahc_pose(0.0, 0.0))]
    keys += [(f, 'R%d' % f, ahc_pose(c(f / 19), 0.0)) for f in (6, 13)]
    keys.append((19, 'RO', ahc_pose(1.0, 0.0)))
    keys += [(f, 'RB%d' % f, ahc_pose(c(1 - (f - 19) / 19), 0.0)) for f in (25, 32)]
    keys.append((38, 'M', ahc_pose(0.0, 0.0)))
    keys += [(f, 'L%d' % f, ahc_pose(0.0, c((f - 38) / 19))) for f in (44, 51)]
    keys.append((57, 'LO', ahc_pose(0.0, 1.0)))
    keys += [(f, 'LB%d' % f, ahc_pose(0.0, c(1 - (f - 57) / 20))) for f in (64, 71)]
    return timed(keys, 77)


_AHC, _AHC_KEYS = ahc_poses()
mv('ex-alternating-high-cable-row', _AHC,
   ('Doppelkabelzug, Rollen oben, D-Griffe; Stand mittig 60 cm vor der Turmlinie in Schrittstellung (links vorn); beide '
    'Arme gestreckt schräg nach vorn oben außen, Hände 180 cm.',
    {'RO': 'Rechts: der Ellbogen zieht nach hinten unten, der Griff kommt an die rechte Schulter (140 cm).',
     'M': 'Zurück, beide Arme gestreckt.',
     'LO': 'Links genauso.'},
    'Rumpf dreht nicht.',
    'Mitdrehen.'),
   seq_of(_AHC_KEYS),
   {'cam': [-1.6, -3.4, 1.30], 'target': [0.0, -0.30, 1.20], 'lens': 30},
   props=CX['cable_props'](ahc_pose(0.0, 0.0), AHC_ROLLE[0], AHC_ROLLE[1]),
   soll={'A': {'ellbogenR': (2, 3), 'ellbogenL': (2, 3)}})
