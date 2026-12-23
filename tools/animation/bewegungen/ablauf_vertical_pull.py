"""Neubau nach den Bewegungsabläufen (Epic #1861), Muster vertical_pull (senkrechtes Ziehen, ab #2651). Helfer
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


CF = _load('ablauf_core_flexion')
timed, seq_of, _bis = CF['timed'], CF['seq_of'], CF['_bis']
CA = _load('ablauf_carry')
SPR = _load('ablauf_sprint')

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


def _straight(S, aim, sd):
    """Griffmitte bei gestrecktem Arm von der Schulter S in Richtung aim."""
    L = CA['_arm_len'](sd) - 1e-4
    v = [aim[i] - S[i] for i in range(3)]
    n = math.sqrt(sum(c * c for c in v))
    return [S[i] + L * v[i] / n for i in range(3)]


def _bez(a, c, b, e):
    return [(1 - e) ** 2 * a[i] + 2 * e * (1 - e) * c[i] + e * e * b[i] for i in range(3)]


def _rz90(v):
    """Punkt der ungedrehten Haltung (Blick −y) in die um 90° gedrehte (Blick +x, wie lib.tilt gz=90)."""
    return [-v[1], v[0], v[2]]


# ---------- #2651 Einarmiger Latzug im halben Kniestand ----------
# Halber Kniestand (ablauf_sprint.half_kneel: linkes Bein vorn, rechtes Knie am Boden, Hüftgelenke 51 cm, Schulter-
# gelenke 101 cm), gebaut mit Blick −y und danach mit Blick zum Kabelturm (+x) gedreht. Rolle oben 210 cm, 60 cm vor
# dem rechten Schultergelenk. Rechter Arm gestreckt in Linie mit dem Kabel; Zug: Ellbogen nach unten an die Hüfte,
# Griff neben die rechte Schulter (100 cm). Linker Arm hängt. Rumpf aufrecht.
KPD_ROLLE_Z, KPD_D, KPD_END = 2.10, 0.60, 1.00


def kpd_body():
    return SPR['half_kneel']()


def kpd_rolle0(p):
    S = joint(p, 'upperarmR')
    return [S[0], S[1] - KPD_D, KPD_ROLLE_Z]


def kpd_pose(e):
    from lib import tilt
    e = round(e, 4)
    p = kpd_body()
    S = joint(p, 'upperarmR')
    a = _straight(S, kpd_rolle0(p), 'R')
    b = [S[0] - 0.10, S[1] - 0.10, KPD_END]
    c = [b[0] - 0.12, b[1] - 0.05, a[2] - 0.15]
    p = CA['arm_exact'](p, 'R', _bez(a, c, b, e), [-0.7, -0.1, -1.0])
    p = CA['arm_exact'](p, 'L', [joint(p, 'thighL')[0] + 0.07, joint(p, 'thighL')[1] + 0.02, 0.50], [0.3, 1.0, 0.0])
    return tilt(p, gz=90.0)


def kpd_props():
    from ablauf_carry import _grip
    r = [round(v, 4) for v in _rz90(kpd_rolle0(kpd_body()))]
    return G.mit_seil(G.kabelturm(r, 'links', 'handR', last=3), round(math.dist(r, _grip(kpd_pose(0.0), 'R')), 4)) + [
        {'t': 'handle', 'hand': 'R', 'len': 0.13}]


_KPD, _KPD_KEYS = _updown(kpd_pose, 29, 7, 46)
mv('ex-1-arm-half-kneeling-lat-pulldown', _KPD,
   ('Halber Kniestand 60 cm vor dem Kabelturm (Rolle oben, 210 cm), rechtes Knie am Boden, linker Fuß vorn (Knie 90°); '
    'Rumpf senkrecht; rechter Arm gestreckt in Linie mit dem Kabel schräg nach vorn oben, Einhandgriff 154 cm; linke Hand auf dem linken Oberschenkel.',
    {'O': 'Ziehen: rechter Ellbogen nach unten an die Hüfte, Griff neben die rechte Schulter (100 cm).',
     'O2': 'Kurz unten.',
     'D55': 'Zurück, bis der Arm gestreckt zur Rolle zeigt.'},
    'Becken, Rumpf aufrecht.',
    'Rumpf dreht.'),
   seq_of(_KPD_KEYS),
   {'cam': [1.3, -3.3, 1.15], 'target': [0.30, 0.0, 1.05], 'lens': 30},
   props=kpd_props(), ground='floor',
   soll={'A': {'ellbogenR': (2, 3), 'griffR': (None, None, 154), 'rumpf': (0, 4)},
         'O': {'griffR': (None, None, 100)}})
