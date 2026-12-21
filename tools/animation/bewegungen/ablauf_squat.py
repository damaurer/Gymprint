"""Neubau nach den Bewegungsabläufen (Epic #1861), Muster squat. Je Übung eine Bewegung a-<slug> nach
docs/bewegungsablaeufe/squat/<slug>.md; SOLL hält die Werte der Beschreibung fest, bauen.py misst nach.
"""
import ast
import math
import os

from ablauf_lib import ROOT0, joint

M = {}
SPEC = {}
SOLL = {}
FPS = 24.0


def mv(slug, poses, spec, seq, cam, props=(), ground='none', soll=None):
    mid = 'a-' + slug[3:]
    M[mid] = dict(cam, anchor=ROOT0, ground=ground, hold='none', props=list(props), poses=poses, seq=seq, slug=slug)
    SPEC[mid] = {'start': spec[0], 'pose': spec[1], 'ruhig': spec[2], 'boden': spec[3]}
    SOLL[mid] = soll or {}


def _helpers(module):
    """Nur Funktionen und Konstanten eines anderen Ablauf-Moduls laden (ohne dessen Bewegungen zu rechnen: der Import
    von ablauf_olympic dauert Minuten)."""
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), module + '.py')
    tree = ast.parse(open(path, encoding='utf-8').read())

    def plain(node):
        return not any(isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id.endswith('_poses')
                       for n in ast.walk(node))
    keep = []
    for node in tree.body:
        if isinstance(node, (ast.Import, ast.ImportFrom, ast.FunctionDef)):
            keep.append(node)
        elif isinstance(node, ast.Assign) and plain(node) and all(
                isinstance(t, ast.Name) and (t.id.isupper() or t.id == '_GR') for t in node.targets):
            keep.append(node)
    ns = {'__name__': module + '_helpers', '__file__': path}
    exec(compile(ast.Module(body=keep, type_ignores=[]), path, 'exec'), ns)
    return ns


OL = _helpers('ablauf_olympic')
_GR = __import__('geraete')
lb_body, lb_set, lb_bar, lb_back, lb_hang = OL['lb_body'], OL['lb_set'], OL['lb_bar'], OL['lb_back'], OL['lb_hang']
lerp_pose, seq_of, timed, _bisect = OL['lerp_pose'], OL['seq_of'], OL['timed'], OL['_bisect']
LB_Y = OL['LB_Y']


SQ_FEET = dict(x=0.20, out=15.0)
SQ_GX = 0.375
SQ_PLATE = (0.225, 0.03, '#24272F')   # 20 kg Guss, Ø 45 cm
SQ_Y = -0.06           # Fußmitte: 6 cm vor den Sprunggelenken (docs/bewegungsablaeufe/squat/ex-squat.md)


def sq_body(knee, lean, hy, heel=0.0, head=None, x=SQ_FEET['x'], out=SQ_FEET['out']):
    """Wie ablauf_olympic.lb_body, aber das Becken darf bis 15 cm hinunter (tiefe Kniebeuge)."""
    legs = {sd: ('g', 0.0, heel, 0.0, 0.0, x, out) for sd in 'LR'}
    h = -lean * 0.6 if head is None else head
    return OL['knee_at'](lambda z: OL['gs_pose'](hy, z, lean, legs, head=h), knee, 'R', 0.15, 1.20)[0]


def sq_back(knee, lean, heel=0.0, head=None, back=0.05, up=0.04, hy=None, **kw):
    """Stange hinten auf dem Trapez über der Fußmitte (SQ_Y): Becken hy hinter den Sprunggelenken, sonst per Sekante
    so gewählt, dass die Stange über der Fußmitte liegt."""
    def f(h):
        return lb_back(sq_body(knee, lean, h, heel, head, **kw), SQ_GX, back, up)
    if hy is not None:
        return f(hy)
    h0, h1 = 0.10, 0.14
    e0, e1 = f(h0)['BBy'] - SQ_Y, f(h1)['BBy'] - SQ_Y
    for _ in range(6):
        if abs(e1) < 1e-4 or e1 == e0:
            break
        h0, h1, e0 = h1, h1 - e1 * (h1 - h0) / (e1 - e0), e1
        e1 = f(h1)['BBy'] - SQ_Y
    return f(h1)


def sq_path(f0, f1, a, b, step=4, name='D'):
    out = []
    for f in range(f0, f1, step):
        t = (f - f0) / (f1 - f0)
        s = 0.5 - 0.5 * math.cos(math.pi * t)
        out.append((f, '%s%d' % (name, f), sq_back(*[a[i] + (b[i] - a[i]) * s for i in range(2)])))
    return out


# ---------- #2316 Tiefe Langhantel-Kniebeuge ----------
# Fersen 40 cm, Fußspitzen 15° außen, Stange auf dem oberen Trapez über der Fußmitte (147 cm), Hände 75 cm. Absenken in
# 2,4 s bis Knie 145° (Oberschenkel auf den Waden), Rumpf 30° vor: Becken 27 cm, 13 cm hinter den Sprunggelenken,
# Stange 73 cm über der Fußmitte. Aufrichten in 1,6 s, oben 0,4 s.
FS_TOP = (4.0, 2.0)
FS_LOW = (145.0, 30.0)


def fs_poses():
    T = sq_back(*FS_TOP)
    B = sq_back(*FS_LOW)
    keys = [(0, 'T', T)] + sq_path(2, 58, FS_TOP, FS_LOW, step=6, name='D')[1:] + [(58, 'B', B), (62, 'B1', B)] + \
        sq_path(62, 101, FS_LOW, FS_TOP, step=6, name='U')[1:] + [(101, 'T1', T)]
    return timed(keys, 110)


_FS, _FS_KEYS = fs_poses()
mv('ex-barbell-full-squat', _FS,
   ('Langhantel 2 × 20 kg im Power Rack (Haken 137 cm, Sicherheitsablagen 60 cm); Fersen 40 cm auseinander, '
    'Fußspitzen 15° außen; Stange auf dem oberen Trapez über der Fußmitte (147 cm), Obergriff, Hände 75 cm; Rumpf '
    'aufrecht, Blick voraus.',
    {'D32': 'Absenken: Knie und Hüfte beugen gleichzeitig, Knie in Richtung der Fußspitzen, Becken nach hinten; die '
            'Stange bleibt über der Fußmitte.',
     'B': 'Unten: Knie 145°, Oberschenkel auf den Waden, Becken 27 cm, Rumpf 30° vor, Rücken gerade; Stange 73 cm.',
     'U80': 'Aufrichten über Ferse und Fußmitte, Hüfte und Brust steigen gleich schnell.',
     'T1': 'Oben: Stand, ausatmen.'},
    'Fersen am Boden, Stange auf dem Rücken, Kopf neutral.',
    'Fersen heben; Becken rollt unten ein; Knie fallen nach innen.'),
   seq_of(_FS_KEYS),
   {'cam': [-2.4, -3.4, 1.00], 'target': [0.0, 0.0, 0.80], 'lens': 30},
   props=_GR.langhantel('BB', scheibe=SQ_PLATE) + _GR.rack(0.0, -0.55, haken=1.37, ablage=0.60),
   soll={'B': {'knieR': (145, 2), 'rumpf': (30, 2)}, 'T': {'knieR': (4, 2)}})
