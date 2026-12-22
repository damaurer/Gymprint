"""Neubau nach den Bewegungsabläufen (Epic #1861), Muster core_flexion, zweiter Teil (ab #2446). Die Helfer kommen aus
ablauf_core_flexion (nur Funktionen und Konstanten, ohne die Posen dort neu zu rechnen)."""
import math

import geraete as G
from ablauf_lib import ROOT0, dir_to, joint


def _load(module='ablauf_core_flexion'):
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
        return all(isinstance(e, ast.Name) and e.id.isupper() and not e.id.startswith('_') for e in names)
    ns = {'__name__': module + '_helpers', '__file__': path}
    for n in tree.body:
        if isinstance(n, (ast.Import, ast.ImportFrom, ast.FunctionDef)) or (
                isinstance(n, ast.Assign) and plain(n) and all(const(t) for t in n.targets)):
            try:
                exec(compile(ast.Module(body=[n], type_ignores=[]), path, 'exec'), ns)
            except NameError:
                pass
    return ns


_NS = _load()
globals().update({k: v for k, v in _NS.items() if not k.startswith('__') and k not in ('M', 'SPEC', 'SOLL', 'mv')})

M = {}
SPEC = {}
SOLL = {}


def mv(slug, poses, spec, seq, cam, props=(), ground='none', soll=None):
    mid = 'a-' + slug[3:]
    M[mid] = dict(cam, anchor=ROOT0, ground=ground, hold='none', props=list(props), poses=poses, seq=seq, slug=slug)
    SPEC[mid] = {'start': spec[0], 'pose': spec[1], 'ruhig': spec[2], 'boden': spec[3]}
    SOLL[mid] = soll or {}


# ---------- #2446 Landmine 180s ----------
# Wie #2120 (ablauf_rotation.lm_pose), aber breiter Stand (Sprunggelenke L1_AX neben der Mitte, Knie 15°) und die Hände
# L1_R vom Drehpunkt; Mitte: Griff 140 cm hoch; Umkehr: Becken 30°, Brust 60° gedreht, Griff 87 cm. Die Rumpfneigung,
# mit der der Griff auf der Kugel um den Drehpunkt bleibt, wird je Stellung gesucht.
_R = _load('ablauf_rotation')
L1_AX = 0.35
L1_R = 2.15
L1_MID, L1_LOW = 1.40, 0.87


def l1_pose(total, gz, lean, hz):
    from ablauf_carry import _arm_len, arm_exact
    from ablauf_lib import ankle_to, body, turn_about
    from lib import BONES
    rotz, hip_mid = _R['_rotz'], _R['_hip_mid']
    pd = total / 2.0
    p = body((0.0, 0.0, hz), lean, head=0)
    up = [b for b in BONES if not b.startswith(('thigh', 'shin', 'foot'))]
    p = turn_about(p, up, [0.0, 0.0, 1.0], pd)
    p = turn_about(p, _R['UPPER'], [0.0, 0.0, 1.0], total - pd)
    c = hip_mid(p)
    p['dx'] -= c[0]
    p['dy'] -= c[1]
    p['dz'] += hz - c[2]
    for sd, sx in (('L', 1), ('R', -1)):
        spin = pd if (sd == 'L') == (pd < 0) else 0.0
        p = ankle_to(p, sd, [sx * L1_AX, 0.0, _R['LG_ANK']], pole=rotz([sx * 0.6, -1.0, 0.0], pd * 0.6))
        p['foot' + sd] = dir_to('foot' + sd, rotz(_R['FOOT_STAND'], spin + sx * 15.0))
    S = {'L': joint(p, 'upperarmL'), 'R': joint(p, 'upperarmR')}
    M_ = [(S['L'][i] + S['R'][i]) / 2 for i in range(3)]
    a = math.radians(total)
    f, lat = [math.sin(a), -math.cos(a)], [math.cos(a), math.sin(a)]
    g = {}
    for sd, sx in (('L', 1), ('R', -1)):
        off = [sx * 0.012 * lat[0], sx * 0.012 * lat[1], 0.02 if sd == 'L' else -0.02]
        d = [M_[i] + off[i] - S[sd][i] for i in range(3)]
        L = _arm_len(sd) - 1e-4
        sd_ = d[0] * lat[0] + d[1] * lat[1]
        reach = math.sqrt(max(L * L - sd_ ** 2 - (S[sd][2] - gz - off[2]) ** 2, 0.0)) - (d[0] * f[0] + d[1] * f[1])
        g[sd] = [M_[0] + off[0] + f[0] * reach, M_[1] + off[1] + f[1] * reach, gz + off[2]]
        p = arm_exact(p, sd, g[sd], [sx * lat[0] * 0.6, sx * lat[1] * 0.6, -1.0])
    return p, [(g['L'][i] + g['R'][i]) / 2 for i in range(3)]


def l1_hz():
    import messung
    return _bis(lambda z: messung.winkel(l1_pose(0.0, L1_MID, 0.0, z)[0], ROOT0)[0]['knieR'] - 15.0, 0.80, 0.95)


def l1_pivot(hz):
    g = l1_pose(0.0, L1_MID, 0.0, hz)[1]
    return (0.0, g[1] - math.sqrt(L1_R ** 2 - (L1_MID - 0.05) ** 2), 0.05)


def l1_at(t, sg, hz, P):
    total, gz = sg * 60.0 * t, L1_MID - (L1_MID - L1_LOW) * t
    lean = _bis(lambda l: math.dist(l1_pose(total, gz, l, hz)[1], P) - L1_R, -15.0, 60.0) if t else 0.0
    return _R['with_landmine'](*l1_pose(total, gz, lean, hz), P), lean


def l1_poses():
    hz = round(l1_hz(), 4)
    P = l1_pivot(hz)
    st = {0.0: l1_at(0.0, 1, hz, P)[0]}
    keys = [(0, 'M', st[0.0])]
    for sg, x, f0 in ((-1, 'R', 0), (1, 'L', 43)):
        ts = [0.25, 0.5, 0.75, 1.0, 0.75, 0.5, 0.25]
        for i, t in enumerate(ts):
            f = f0 + round(21.5 * (i + 1) / 4) if i < 3 else f0 + (22 if i == 3 else 22 + round(21 * (i - 3) / 4))
            keys.append((f, x if t == 1.0 else '%s%d' % (x, i), l1_at(t, sg, hz, P)[0]))
        keys.append((f0 + 43, 'M%d' % (f0 + 43), st[0.0]))
    keys = keys[:-1]
    return timed(keys, 86), P


(_L1, _L1_KEYS), _L1_P = l1_poses()
mv('ex-landmine-180s', _L1,
   ('Breiter Stand (Fersen 70 cm), Knie 15°, 226 cm vor dem Drehpunkt der Landmine; Langhantel mit 10-kg-Scheibe, '
    'beide Hände übereinander am Stangenende, Arme gestreckt, Griff 140 cm hoch vor der Brust.',
    {'R': 'Becken 30°, Brust 60° nach rechts gedreht, die linke Ferse dreht ein; die gestreckten Arme führen das '
          'Stangenende im Bogen neben die rechte Hüfte (89 cm hoch), der Rumpf neigt sich dabei 27° vor.',
     'M43': 'Über die Mitte (140 cm).',
     'L': 'Gespiegelt nach links.'},
    'Arme gestreckt, Rücken gerade.',
    'Ellbogen beugen.'),
   seq_of(_L1_KEYS),
   {'cam': [-2.4, -2.9, 1.60], 'target': [-0.10, -0.90, 0.85], 'lens': 31},
   props=G.landmine(_L1_P, scheibe=(0.165, 0.035, '#24272F')),
   soll={'M': {'knieR': (15, 3), 'ellbogenR': (0, 4)}, 'R': {'ellbogenR': (0, 4), 'ellbogenL': (0, 4)}})
