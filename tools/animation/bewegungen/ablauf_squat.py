"""Neubau nach den Bewegungsabläufen (Epic #1861), Muster squat. Je Übung eine Bewegung a-<slug> nach
docs/bewegungsablaeufe/squat/<slug>.md; SOLL hält die Werte der Beschreibung fest, bauen.py misst nach.
"""
import ast
import math
import os

from ablauf_lib import ROOT0, joint
from lib import fk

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


# Zwischenspeicher für teure Posen (nur zum schnelleren Bauen; ANIM_CACHE=<Datei> schaltet ihn ein, sonst aus).
_CACHE_FILE = os.environ.get('ANIM_CACHE')
_CACHE = {}
if _CACHE_FILE and os.path.exists(_CACHE_FILE):
    import pickle
    with open(_CACHE_FILE, 'rb') as _fh:
        _CACHE = pickle.load(_fh)
_CACHE_N = [len(_CACHE)]


def _memo(fn):
    import copy
    if not _CACHE_FILE:
        return fn

    def wrapped(*a, **kw):
        key = (fn.__name__, repr(a), repr(sorted(kw.items())))
        if key not in _CACHE:
            _CACHE[key] = fn(*a, **kw)
        return copy.deepcopy(_CACHE[key])
    return wrapped


def _save_cache():
    if _CACHE_FILE and len(_CACHE) != _CACHE_N[0]:
        import pickle
        with open(_CACHE_FILE, 'wb') as fh:
            pickle.dump(_CACHE, fh)


if _CACHE_FILE:
    import atexit
    atexit.register(_save_cache)


OL = _helpers('ablauf_olympic')
_GR = __import__('geraete')
lb_body, lb_set, lb_bar, lb_back, lb_hang = OL['lb_body'], OL['lb_set'], OL['lb_bar'], OL['lb_back'], OL['lb_hang']
lerp_pose, seq_of, timed, _bisect = OL['lerp_pose'], OL['seq_of'], OL['timed'], OL['_bisect']
LB_Y = OL['LB_Y']


def knee_at(build, knee, side, lo, hi):
    """Wie ablauf_olympic.knee_at (Beckenhöhe, bei der das Knie side den Winkel knee hat), aber mit Regula falsi
    (Illinois) statt 40 Halbierungen: gleiches Ergebnis auf 1e-9 m, rund siebenmal schneller."""
    import messung

    def f(z):
        return messung.winkel(build(z), ROOT0)[0]['knie' + side] - knee
    a, b, fa, fb = lo, hi, f(lo), f(hi)
    if fa * fb > 0:
        return OL['knee_at'](build, knee, side, lo, hi)
    side_ = 0
    for _ in range(60):
        c = b - fb * (b - a) / (fb - fa)
        fc = f(c)
        if abs(fc) < 1e-9 or abs(b - a) < 1e-10:
            break
        if fc * fb > 0:
            b, fb = c, fc
            if side_ == -1:
                fa /= 2
            side_ = -1
        else:
            a, fa = c, fc
            if side_ == 1:
                fb /= 2
            side_ = 1
    return build(c), c


SQ_FEET = dict(x=0.20, out=15.0)
SQ_GX = 0.375
SQ_PLATE = (0.225, 0.03, '#24272F')   # 20 kg Guss, Ø 45 cm
SQ_Y = -0.06           # Fußmitte: 6 cm vor den Sprunggelenken (docs/bewegungsablaeufe/squat/ex-squat.md)


def sq_body(knee, lean, hy, heel=0.0, head=None, x=SQ_FEET['x'], out=SQ_FEET['out']):
    """Wie ablauf_olympic.lb_body, aber das Becken darf bis 15 cm hinunter (tiefe Kniebeuge)."""
    legs = {sd: ('g', 0.0, heel, 0.0, 0.0, x, out) for sd in 'LR'}
    h = -lean * 0.6 if head is None else head
    return knee_at(lambda z: OL['gs_pose'](hy, z, lean, legs, head=h), knee, 'R', 0.15, 1.20)[0]


sq_body = _memo(sq_body)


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


HK_FEET = dict(x=0.175, out=10.0)
HK_GX = 0.25
HK_R = {'thigh': 0.085, 'shin': 0.05}


def hk_hang(p, gap=0.03, gx=HK_GX):
    """Stange hinter den Beinen an gestreckten Armen: der Arm schwenkt von senkrecht nach hinten, bis die Stange gap vor
    Oberschenkel- und Wadenrückseite frei ist (Handflächen nach hinten, Ellbogen zeigen nach hinten)."""
    f = fk(p, ROOT0)
    S_ = [joint(p, 'upperarm' + sd) for sd in 'LR']
    m = [(S_[0][i] + S_[1][i]) / 2 for i in range(3)]
    L = OL['_arm_len']('L') - 1e-4
    R = math.sqrt(max(L * L - (gx - abs(S_[0][0] - m[0])) ** 2, 0.0))

    def clear(y, z):
        d = 9.0
        for b, r in HK_R.items():
            for sd in 'LR':
                a, e = f[b + sd]
                for k in range(21):
                    t = k / 20
                    d = min(d, math.hypot(a[1] + (e[1] - a[1]) * t - y, a[2] + (e[2] - a[2]) * t - z) - r - 0.014)
        return d
    for i in range(0, 181):
        phi = math.radians(i * 0.5)
        y, z = m[1] + R * math.sin(phi), m[2] - R * math.cos(phi)
        if clear(y, z) >= gap:
            break
    return lb_set(p, [m[0], y, z], gx, pole=lambda sx: [sx * 0.4, 1.0, 0.0])


def hk_body(knee, lean, hy):
    return sq_body(knee, lean, hy, **HK_FEET)


# ---------- #2317 Hackenschmidt-Kniebeuge mit Langhantel ----------
# Fersen 35 cm, Fußspitzen 10° außen; Stange hinter dem Körper an gestreckten Armen (Hände 50 cm, Handflächen nach
# hinten): mit diesen Armen hängt sie 85 cm hoch. Absenken in 2,0 s bis Knie 115°, Rumpf 12° vor: das Hüftgelenk
# sinkt auf 49 cm und liegt dann 18 cm weiter hinten (mit nur 4 cm stünde das Schienbein 60° schräg); die Stange
# gleitet 3 cm hinter Oberschenkeln und Waden auf 37 cm. Aufstehen in 1,4 s, oben 0,4 s.
HK_TOP = (4.0, 0.0, 0.0)
HK_LOW = (115.0, 12.0, 0.18)


def hk_path(f0, f1, a, b, step=6, name='D'):
    out = []
    for f in range(f0, f1, step):
        s = 0.5 - 0.5 * math.cos(math.pi * (f - f0) / (f1 - f0))
        out.append((f, '%s%d' % (name, f), hk_hang(hk_body(*[a[i] + (b[i] - a[i]) * s for i in range(3)]))))
    return out


def hk_poses():
    T = hk_hang(hk_body(*HK_TOP))
    B = hk_hang(hk_body(*HK_LOW))
    keys = [(0, 'T', T)] + hk_path(0, 48, HK_TOP, HK_LOW, name='D')[1:] + [(48, 'B', B), (53, 'B1', B)] + \
        hk_path(53, 86, HK_LOW, HK_TOP, step=6, name='U')[1:] + [(86, 'T1', T)]
    return timed(keys, 96)


_HK, _HK_KEYS = hk_poses()
mv('ex-barbell-hack-squat', _HK,
   ('Langhantel 2 × 20 kg (Ø 45 cm) hinter dem Körper, vom Boden hinter den Fersen aufgenommen; Fersen 35 cm, '
    'Fußspitzen 10° außen; Arme gestreckt, Hände 50 cm, Handflächen nach hinten; Stange 85 cm, hinter dem Gesäß; Rumpf '
    'senkrecht, Blick geradeaus.',
    {'D30': 'Absenken: Knie nach vorn, Becken zurück, Rumpf neigt sich 12° vor; die Stange gleitet hinter den '
            'Oberschenkeln nach unten.',
     'B': 'Unten: Knie 115°, Oberschenkel fast waagerecht, Hüftgelenk 49 cm; Stange 41 cm, 3 cm hinter den Beinen.',
     'U71': 'Aufstehen mit Druck über die Ferse.',
     'T1': 'Oben: Stand.'},
    'Arme gestreckt, Rumpf aufrecht, Fersen am Boden.',
    'Rumpf kippt vor (dann wäre es Kreuzheben); Arme beugen.'),
   seq_of(_HK_KEYS),
   {'cam': [-2.6, -3.2, 0.90], 'target': [0.0, 0.0, 0.75], 'lens': 30},
   props=_GR.langhantel('BB', scheibe=SQ_PLATE),
   soll={'B': {'knieR': (115, 2), 'rumpf': (12, 2), 'ellbogenR': (2, 3)}, 'T': {'knieR': (4, 2)}})


# ---------- #2318 Kniebeuge auf eine Bank ----------
# Wie #2316 mit Stange 2 × 20 kg im Power Rack; Flachbank quer hinter der Figur (Polster 44 cm, Vorderkante 15 cm
# hinter den Sprunggelenken). Absenken in 2,0 s bis Knie 111°, Rumpf 42° vor: Hüftgelenk 50 cm, 21 cm hinter den
# Sprunggelenken; das Gesäß (tiefster Punkt 44 cm, Netzprüfung) tippt auf das Polster; Stange 89 cm. Kurz tippen,
# aufrichten in 1,4 s.
SB_LOW = (111.0, 42.0)
SB_PAD_Y = 0.15 + 0.145
SB_CAM = {'cam': [-2.4, -3.4, 1.00], 'target': [0.0, 0.0, 0.80], 'lens': 30}


def sb_poses():
    T = sq_back(*FS_TOP)
    B = sq_back(*SB_LOW)
    keys = [(0, 'T', T)] + sq_path(0, 48, FS_TOP, SB_LOW, step=6, name='D')[1:] + [(48, 'B', B), (53, 'B1', B)] + \
        sq_path(53, 86, SB_LOW, FS_TOP, step=6, name='U')[1:] + [(86, 'T1', T)]
    return timed(keys, 96)


_SB, _SB_KEYS = sb_poses()
mv('ex-barbell-squat-to-a-bench', _SB,
   ('Langhantel 2 × 20 kg im Power Rack (Haken 137 cm), Flachbank quer hinter der Figur (Polster 44 cm, Vorderkante '
    '15 cm hinter den Sprunggelenken); Fersen 40 cm auseinander, Fußspitzen 15° außen; Stange auf dem oberen Trapez '
    'über der Fußmitte (147 cm), Hände 75 cm.',
    {'D24': 'Absenken: Becken nach hinten, Knie in Richtung der Fußspitzen, Rumpf neigt sich vor.',
     'B': 'Unten: Knie 111°, Rumpf 42° vor, Hüftgelenk 50 cm; das Gesäß tippt auf das Polster, ohne sich zu setzen; '
          'Stange 89 cm.',
     'U71': 'Sofort aufrichten, Umkehrung des Absenkens.'},
    'Füße, Bank.',
    'Hinsetzen; Abfedern vom Polster.'),
   seq_of(_SB_KEYS),
   SB_CAM,
   props=_GR.langhantel('BB', scheibe=SQ_PLATE) + _GR.rack(0.0, -0.55, haken=1.37, ablage=0.60) +
   _GR.flachbank(0.0, SB_PAD_Y, laengs='x'),
   soll={'B': {'knieR': (SB_LOW[0], 2), 'rumpf': (42, 2)}, 'T': {'knieR': (4, 2)}})


# ---------- #2319 Belt Squat ----------
# Belt-Squat-Maschine (#1889): Plattform 20 cm, Fersen 45 cm auseinander, Fußspitzen 20° außen; Hüftgurt auf Höhe der
# Hüftgelenke, Karabiner 30 cm darunter, Kette senkrecht in den Schlitz. Hände locker am Bügel (105 cm über der
# Plattform, 35 cm vor den Sprunggelenken: 50 cm wären mit dem Arm nicht zu erreichen). Absenken in 2,0 s bis Knie
# 130°, Hüfte 108°, Rumpf 10° vor: Hüftgelenk 90 → 35 cm über der Plattform, Becken 18 cm zurück; aufstehen in 1,4 s.
BS_PLATE = 0.20
BS_FEET = dict(x=0.225, out=20.0)
BS_TOP = (4.0, 0.0, 0.0)
BS_LOW = (130.0, 10.0, 0.18)
BS_GRIP = (0.25, -0.35, 1.25)


def bs_pose(knee, lean, hy, grip_y):
    p = sq_body(knee, lean, hy, **BS_FEET)
    p['dz'] = p.get('dz', 0.0) + BS_PLATE
    for sd, sx in (('L', 1), ('R', -1)):
        p = OL['arm_exact'](p, sd, [sx * BS_GRIP[0], grip_y, BS_GRIP[2]], [sx * 0.6, 0.6, -0.4])
    f = fk(p, ROOT0)
    c = [(f['thighL'][0][i] + f['thighR'][0][i]) / 2 for i in range(3)]
    s = f['spine'][0]
    u = [s[i] - c[i] for i in range(3)]
    n = math.sqrt(sum(v * v for v in u))
    u = [v / n for v in u]
    fw = [0.0, -u[2], u[1]]                       # vorn, senkrecht zur Beckenachse (Welt −y = vorn)
    pts = {'BELTT': [c[i] + 0.05 * u[i] for i in range(3)], 'BELTB': [c[i] - 0.05 * u[i] for i in range(3)],
           'BELTF': [c[i] + 0.15 * fw[i] - 0.05 * u[i] for i in range(3)],
           'BELTH': [c[i] - 0.15 * fw[i] - 0.05 * u[i] for i in range(3)],
           'CHK': [c[0], c[1], c[2] - 0.30], 'CHS': [0.0, 0.0, BS_PLATE]}
    for k, v in pts.items():
        p.update({k + 'x': v[0], k + 'y': v[1], k + 'z': v[2]})
    return p


def bs_path(f0, f1, a, b, ga, gb, step=6, name='D'):
    out = []
    for f in range(f0, f1, step):
        s = 0.5 - 0.5 * math.cos(math.pi * (f - f0) / (f1 - f0))
        out.append((f, '%s%d' % (name, f), bs_pose(*[a[i] + (b[i] - a[i]) * s for i in range(3)], ga + (gb - ga) * s)))
    return out


def bs_poses():
    g0, g1 = BS_GRIP[1], BS_GRIP[1] + 0.05
    T = bs_pose(*BS_TOP, g0)
    B = bs_pose(*BS_LOW, g1)
    keys = [(0, 'T', T)] + bs_path(0, 48, BS_TOP, BS_LOW, g0, g1)[1:] + [(48, 'B', B), (53, 'B1', B)] + \
        bs_path(53, 86, BS_LOW, BS_TOP, g1, g0, name='U')[1:] + [(86, 'T1', T)]
    return timed(keys, 96)


_BS, _BS_KEYS = bs_poses()
mv('ex-belt-squat', _BS,
   ('Belt-Squat-Maschine: Plattform 20 cm hoch mit Schlitz in der Mitte; Fersen 45 cm auseinander links und rechts vom '
    'Schlitz, Fußspitzen 20° außen; Hüftgurt (10 cm breit) auf Höhe der Hüftgelenke, Karabiner 30 cm darunter zwischen '
    'den Oberschenkeln, Kette senkrecht durch den Schlitz; Hände locker am Bügel (105 cm über der Plattform); Rumpf '
    'senkrecht.',
    {'D30': 'Absenken: Knie nach vorn und außen, Becken zurück, Rumpf 10° vor; Kette und Karabiner sinken senkrecht.',
     'B': 'Unten: Knie 130°, Hüfte 108°, Hüftgelenk 35 cm über der Plattform; Karabiner 5 cm über dem Schlitz; die '
          'Hände gleiten 5 cm am Bügel zurück, die Ellbogen beugen sich (der Bügel liegt jetzt über den Schultern).',
     'U71': 'Aufstehen mit Druck über die Fußmitte, die Kette hebt sich.'},
    'Rumpf aufrecht, Füße, Gurt sitzt fest am Becken.',
    'Ziehen am Bügel; Gewicht auf dem Rücken.'),
   seq_of(_BS_KEYS),
   {'cam': [-2.6, -3.0, 1.10], 'target': [0.0, 0.0, 0.85], 'lens': 30},
   props=_GR.belt_squat(BS_PLATE, BS_GRIP[1], BS_GRIP[2], 2 * BS_GRIP[0] + 0.20),
   soll={'B': {'knieR': (130, 2), 'rumpf': (10, 2)}, 'T': {'knieR': (4, 2)}})


# ---------- Box Squat (#2320–#2322) ----------
# Langhantel 2 × 20 kg im Power Rack, Box 40 cm hoch, Vorderkante 25 cm hinter den Fersen. Fersen 70 cm auseinander,
# Fußspitzen 30° außen, Stange auf dem oberen Trapez, Hände 85 cm. Absenken in 2,2 s: Becken zurück, Knie nach außen
# (Schienbeine senkrecht), Rumpf 50° vor bis Knie 95°, Hüfte 115°, das Gesäß sitzt auf der Box; 0,8 s sitzen,
# aufstehen in 1,4 s, oben 0,6 s.
def bx_body(knee, lean, hy, kx, heel=0.0, head=None, x=0.35, out=30.0):
    """Wie sq_body, Knie über den Pol kx (seitlich, Betrag) zusätzlich nach außen."""
    from ablauf_lib import ankle_to
    legs = {sd: ('g', 0.0, heel, 0.0, 0.0, x, out) for sd in 'LR'}
    h = -lean * 0.6 if head is None else head

    def build(z):
        p = OL['gs_pose'](hy, z, lean, legs, head=h)
        f = fk(p, ROOT0)
        for sd, sx in (('L', 1), ('R', -1)):
            ft = p['foot' + sd]
            p = ankle_to(p, sd, f['shin' + sd][1], pole=(sx * kx, -1.0, 0.0))
            p['foot' + sd] = ft
        return p
    return knee_at(build, knee, 'R', 0.15, 1.20)[0]

bx_body = _memo(bx_body)


BX_GX = 0.425
BX_Y = SQ_Y + 0.03       # Stange unten 3 cm hinter der Fußmitte


def bx_back(knee, lean, kx, ty=SQ_Y):
    """Box Squat: Stange auf dem oberen Trapez, Becken per Sekante so, dass die Stange über ty liegt."""
    def f(h):
        return lb_back(bx_body(knee, lean, h, kx), BX_GX, 0.05, 0.04)
    h0, h1 = 0.10, 0.14
    e0, e1 = f(h0)['BBy'] - ty, f(h1)['BBy'] - ty
    for _ in range(6):
        if abs(e1) < 1e-4 or e1 == e0:
            break
        h0, h1, e0 = h1, h1 - e1 * (h1 - h0) / (e1 - e0), e1
        e1 = f(h1)['BBy'] - ty
    return f(h1)


BX_TOP = (4.0, 2.0, 0.6)
BX_LOW = (95.0, 50.0, 1.5)
BX_BOX_Y = 0.20           # Vorderkante der Box: 15 cm hinter den Fersen (5 cm hinter den Sprunggelenken)
BX_BOX_H = 0.435          # Oberkante = Gesäß bei Knie 95°, Hüfte 115°
BX_CAM = {'cam': [-1.9, -2.9, 0.80], 'target': [0.0, 0.05, 0.75], 'lens': 30}


def bx_at(a, b, s):
    v = [a[i] + (b[i] - a[i]) * s for i in range(3)]
    return bx_back(v[0], v[1], v[2], SQ_Y + (BX_Y - SQ_Y) * s)


def bx_path(f0, f1, a, b, step=6, name='D'):
    out = []
    for f in range(f0, f1, step):
        t = (f - f0) / (f1 - f0)
        out.append((f, '%s%d' % (name, f), bx_at(a, b, 0.5 - 0.5 * math.cos(math.pi * t))))
    return out


def bx_poses():
    T = bx_at(BX_TOP, BX_LOW, 0.0)
    B = bx_at(BX_TOP, BX_LOW, 1.0)
    keys = [(0, 'T', T)] + bx_path(0, 53, BX_TOP, BX_LOW, name='D')[1:] + [(53, 'B', B), (72, 'B1', B)] + \
        bx_path(72, 106, BX_LOW, BX_TOP, name='U')[1:] + [(106, 'T1', T)]
    return timed(keys, 120)


def bx_props(*extra, innen=0.69):
    return _GR.langhantel('BB', scheibe=SQ_PLATE, innen=innen) + _GR.rack(0.0, -0.55, haken=1.37, ablage=0.60) + \
        _GR.kasten(0.0, BX_BOX_Y + 0.40, hoehe=BX_BOX_H, breit=0.60, tief=0.40) + list(extra)


_BX, _BX_KEYS = bx_poses()


# ---------- #2320 Box Squat mit Bändern ----------
# Wie Box Squat; je Seite ein Loop-Band (leicht, rot) vom Bandhaken des Racks (10 cm hoch) zur Hülse innen an der
# Scheibe, senkrecht und gespannt.
mv('ex-box-squat-with-bands', _BX,
   ('Langhantel 2 × 20 kg im Power Rack (Haken 137 cm), Box 40 cm hoch hinter der Figur (Vorderkante 25 cm hinter den '
    'Fersen); je Seite ein rotes Loop-Band vom Bandhaken (10 cm hoch) zur Hülse innen an der Scheibe, senkrecht und '
    'gespannt; Fersen 70 cm auseinander, Fußspitzen 30° außen; Stange auf dem oberen Trapez, Hände 85 cm.',
    {'D24': 'Absenken: Becken zuerst nach hinten, Knie schieben nach außen, Schienbeine bleiben senkrecht; das Band '
            'wird kürzer, bleibt aber gespannt.',
     'B': 'Auf der Box: Knie 95°, Hüfte 115°, Rumpf 50° vor; das Gesäß sitzt auf, Hüftbeuger locker.',
     'U78': 'Explosiv aufstehen, Knie nach außen, Hüfte vor; das Band zieht oben am stärksten.'},
    'Schienbeine senkrecht, Bandhaken.',
    'Band erschlafft; Abfedern von der Box.'),
   seq_of(_BX_KEYS),
   BX_CAM,
   props=bx_props(*_GR.rack_band('BB', 0.70), innen=0.71),
   soll={'B': {'knieR': (BX_LOW[0], 2), 'huefteR': (115, 2), 'rumpf': (50, 2)}, 'T': {'knieR': (4, 2)}})


# ---------- #2321 Box Squat mit Ketten ----------
# Wie Box Squat; je Hülse eine Führungskette (außen an der Hülse, 28 cm) und eine schwere Kette 10 kg, 150 cm, Glieder
# 2 cm: oben hängt sie senkrecht ab 115 cm, 37 cm liegen am Boden; unten liegen 97 cm in Schlaufen am Boden.
CH_X = 0.85               # Führungskette außen an der Hülse
CH_GUIDE = 0.285          # Stangenmitte bis Ring der schweren Kette
CH_LEN = 1.50
CH_N = 50                 # Punkte je Kette (3 cm)
CH_R = 0.016              # halbe Gliedbreite (am Boden liegt die Mitte so hoch)
CH_FOLD = 0.16            # Schlaufen am Boden: 16 cm lang, je 4 cm weiter außen


def ch_floor(d):
    """Punkt nach d Metern Kette am Boden: Schlaufen nach hinten und vorn, jede 4 cm weiter außen."""
    k, r = int(d // CH_FOLD), d % CH_FOLD
    off = r if k % 2 == 0 else CH_FOLD - r
    return 0.04 * k, off - CH_FOLD / 2


def chain_pose(p, y0=SQ_Y, guide=CH_GUIDE):
    """Pose-Punkte der Führungsketten (CGxyz) und der schweren Ketten (C<Seite><k>) aus der Stangenlage."""
    p = dict(p)
    for sd, sx in (('L', 1), ('R', -1)):
        top = [sx * CH_X, p['BBy'], p['BBz'] - guide]
        p.update({'CG%sx' % sd: top[0], 'CG%sy' % sd: top[1], 'CG%sz' % sd: top[2]})
        hang = top[2] - CH_R
        for k in range(CH_N):
            s = CH_LEN * k / (CH_N - 1)
            if s <= hang:
                t = s / hang
                q = [top[0], top[1] + (y0 - top[1]) * t, top[2] - s]
            else:
                ox, oy = ch_floor(s - hang)
                q = [sx * (CH_X + ox), y0 + oy + CH_FOLD / 2, CH_R]
            p.update({'C%s%dx' % (sd, k): q[0], 'C%s%dy' % (sd, k): q[1], 'C%s%dz' % (sd, k): q[2]})
    return p


def chain_props():
    out = []
    for sd, sx in (('L', 1), ('R', -1)):
        for dx in (-0.012, 0.012):
            out.append(_GR.rohr({'at': 'p:BB', 'off': [sx * (CH_X + dx), 0.0, 0.0]},
                                {'at': 'p:CG' + sd}, 0.004, _GR.METALL, 0.9))
        out.append(_GR.rohr({'at': 'p:CG' + sd, 'off': [0.0, 0.0, 0.015]}, {'at': 'p:CG' + sd, 'off': [0.0, 0.0, -0.015]},
                            0.02, _GR.METALL, 0.9))
        for k in range(CH_N - 1):
            out.append(_GR.rohr({'at': 'p:C%s%d' % (sd, k)}, {'at': 'p:C%s%d' % (sd, k + 1)}, CH_R, '#5A5F69', 0.9))
    return out


_BC = {n: chain_pose(p) for n, p in _BX.items()}
mv('ex-box-squat-with-chains', _BC,
   ('Langhantel 2 × 20 kg im Power Rack (Haken 137 cm), Box 43,5 cm hoch hinter der Figur (Vorderkante 15 cm hinter '
    'den Fersen); je Hülse außen eine Führungskette mit einer schweren Kette (10 kg, 150 cm): sie hängt senkrecht ab '
    '115 cm, 37 cm liegen am Boden; Fersen 70 cm auseinander, Fußspitzen 30° außen; Stange auf dem oberen Trapez, '
    'Hände 85 cm.',
    {'D24': 'Absenken: Becken zuerst nach hinten, Knie nach außen, Schienbeine senkrecht; die Kette legt sich Glied '
            'für Glied auf den Boden.',
     'B': 'Auf der Box: Knie 95°, Hüfte 115°, Rumpf 50° vor; 97 cm Kette liegen am Boden, die Ketten ruhen.',
     'U78': 'Explosiv aufstehen; die Kette hebt sich Glied für Glied, oben hängen wieder 115 cm.'},
    'Schienbeine senkrecht, Ketten schwingen nicht.',
    'Ketten hängen ganz frei; Abfedern.'),
   seq_of(_BX_KEYS),
   BX_CAM,
   props=bx_props(*chain_props()),
   soll={'B': {'knieR': (BX_LOW[0], 2), 'huefteR': (115, 2), 'rumpf': (50, 2)}, 'T': {'knieR': (4, 2)}})


# ---------- #2322 Box Squat ----------
mv('ex-box-squat', _BX,
   ('Langhantel 2 × 20 kg im Power Rack (Haken 137 cm), Box 43,5 cm hoch hinter der Figur (Vorderkante 15 cm hinter '
    'den Fersen); Fersen 70 cm auseinander, Fußspitzen 30° außen; Stange auf dem oberen Trapez über der Fußmitte '
    '(143 cm), Hände 85 cm, Ellbogen nach vorn gedreht.',
    {'D24': 'Absenken: Becken zuerst nach hinten, Knie schieben nach außen und bleiben über den Sprunggelenken, Rumpf '
            'neigt sich vor.',
     'B': 'Auf der Box: Knie 95°, Hüfte 115°, Rumpf 50° vor, Schienbeine senkrecht, Knie 88 cm auseinander; '
          'Hüftgelenk 50 cm, Stange 84 cm; Hüftbeuger locker, Rumpf und Stange bleiben unverändert.',
     'U78': 'Explosiv aufstehen, Kopf führt nach oben, Knie nach außen, Hüfte vor; das Gesäß hebt sofort ab.'},
    'Schienbeine senkrecht, Füße, Rumpfwinkel auf der Box.',
    'Fallen auf die Box; Abfedern; Zurückschaukeln auf der Box.'),
   seq_of(_BX_KEYS),
   BX_CAM,
   props=bx_props(),
   soll={'B': {'knieR': (BX_LOW[0], 2), 'huefteR': (115, 2), 'rumpf': (50, 2)}, 'T': {'knieR': (4, 2)}})


# ---------- #2323 Kniebeuge mit Gegengewicht ----------
# Hantelscheibe 10 kg (Ø 33 cm) senkrecht zwischen den Händen (3 und 9 Uhr), Arme gestreckt waagrecht nach vorn;
# Fersen 50 cm, Fußspitzen 20° außen. Absenken in 2,0 s bis Knie 140°, Rumpf 25° vor, Becken 12 cm zurück; halten
# 0,8 s, aufstehen 1,2 s, oben 0,4 s.
BR_FEET = dict(x=0.25, out=20.0)
BR_R = 0.165              # Scheibe 10 kg, Ø 33 cm
BR_T = 0.025
BR_ARM = 0.6085           # Schulter bis Griffmitte, Arm fast gestreckt


def br_pose(knee, lean, hy):
    """Kniebeuge mit Gegengewicht: Arme waagrecht nach vorn, Hände bei 3 und 9 Uhr an einer senkrechten Scheibe."""
    p = sq_body(knee, lean, hy, **BR_FEET)
    f = fk(p, ROOT0)
    for sd, sx in (('L', 1), ('R', -1)):
        S = f['upperarm' + sd][0]
        dx = sx * (BR_R + 0.02) - S[0]
        t = [sx * (BR_R + 0.02), S[1] - math.sqrt(BR_ARM ** 2 - dx * dx), S[2]]
        p = OL['arm_exact'](p, sd, t, [sx * 0.3, 0.0, -1.0])
    f = fk(p, ROOT0)
    sh = [(f['upperarmL'][0][i] + f['upperarmR'][0][i]) / 2 for i in range(3)]
    c = [0.0, sh[1] - math.sqrt(BR_ARM ** 2 - (BR_R + 0.02 - abs(f['upperarmL'][0][0])) ** 2), sh[2]]
    for k, dy in (('PLA', -BR_T / 2), ('PLB', BR_T / 2)):
        p.update({k + 'x': c[0], k + 'y': c[1] + dy, k + 'z': c[2]})
    return p

BR_TOP = (4.0, 0.0, 0.0)
BR_LOW = (140.0, 25.0, 0.12)


def br_path(f0, f1, a, b, step=6, name='D'):
    out = []
    for f in range(f0, f1, step):
        s = 0.5 - 0.5 * math.cos(math.pi * (f - f0) / (f1 - f0))
        out.append((f, '%s%d' % (name, f), br_pose(*[a[i] + (b[i] - a[i]) * s for i in range(3)])))
    return out


def br_poses():
    T, B = br_pose(*BR_TOP), br_pose(*BR_LOW)
    keys = [(0, 'T', T)] + br_path(0, 48, BR_TOP, BR_LOW)[1:] + [(48, 'B', B), (67, 'B1', B)] + \
        br_path(67, 96, BR_LOW, BR_TOP, name='U')[1:] + [(96, 'T1', T)]
    return timed(keys, 106)


_BR, _BR_KEYS = br_poses()
mv('ex-braced-squat', _BR,
   ('Hantelscheibe 10 kg (Ø 33 cm) senkrecht zwischen den Händen, an den Seiten gefasst (3 und 9 Uhr); Arme gestreckt '
    'waagrecht nach vorn, Scheibenmitte 143 cm hoch; Fersen 50 cm auseinander, Fußspitzen 20° außen.',
    {'D24': 'Absenken: Hüfte nach hinten, Knie vor und außen, Rumpf neigt sich vor; die Arme bleiben waagrecht.',
     'B': 'Unten: Knie 140°, Rumpf 25° vor, Hüftgelenk 28 cm, Becken 12 cm zurück; Scheibe 72 cm hoch, 9 cm weiter '
          'vorn.',
     'U79': 'Aufstehen, die Scheibe steigt senkrecht.'},
    'Arme gestreckt waagrecht, Fersen.',
    'Arme sinken; Fersen heben.'),
   seq_of(_BR_KEYS),
   {'cam': [-3.2, -1.25, 0.90], 'target': [0.0, -0.20, 0.80], 'lens': 35},
   props=[{'t': 'line', 'from': 'p:PLA', 'to': 'p:PLB', 'r': BR_R, 'color': '#24272F', 'metal': 0.4},
          {'t': 'line', 'from': 'p:PLA', 'to': 'p:PLB', 'r': 0.03, 'color': '#8C93A0', 'metal': 0.9}],
   soll={'B': {'knieR': (140, 2), 'rumpf': (25, 2)}, 'T': {'knieR': (4, 2)}})


# ---------- #2324 Kniebeuge ohne Gewicht ----------
# Fersen 40 cm, Fußspitzen 15° außen, Arme hängen. Absenken in 1,6 s bis Knie 120°, Hüfte 105°, Rumpf 30° vor, Becken
# 12 cm zurück; die Arme heben gestreckt bis waagrecht, Hände 40 cm auseinander. Umkehr 0,1 s, aufstehen 1,2 s.
BW_FEET = dict(x=0.20, out=15.0)


def bw_arms(p, a):
    """Beide Arme gestreckt, a Grad aus dem Hängen nach vorn (Welt), Hände oben 40 cm auseinander."""
    f = fk(p, ROOT0)
    for sd, sx in (('L', 1), ('R', -1)):
        S = f['upperarm' + sd][0]
        r = math.radians(a)
        L = 0.6085
        y, z = -math.sin(r) * L, -math.cos(r) * L
        x = sx * 0.20 if a >= 89.9 else S[0] + sx * 0.06 + (sx * 0.20 - S[0] - sx * 0.06) * (a / 90.0)
        d = x - S[0]
        k = math.sqrt(max(L * L - d * d, 1e-6)) / L
        p = OL['arm_exact'](p, sd, [x, S[1] + y * k, S[2] + z * k], [sx * 0.4, 0.6, -0.6])
    return p


def bw_pose(knee, lean, hy, a):
    return bw_arms(sq_body(knee, lean, hy, **BW_FEET), a)

BW_TOP = (4.0, 0.0, 0.0, 0.0)
BW_LOW = (120.0, 30.0, 0.12, 90.0)


def bw_path(f0, f1, a, b, step=5, name='D'):
    out = []
    for f in range(f0, f1, step):
        s = 0.5 - 0.5 * math.cos(math.pi * (f - f0) / (f1 - f0))
        out.append((f, '%s%d' % (name, f), bw_pose(*[a[i] + (b[i] - a[i]) * s for i in range(4)])))
    return out


def bw_poses():
    T, B = bw_pose(*BW_TOP), bw_pose(*BW_LOW)
    keys = [(0, 'T', T)] + bw_path(0, 38, BW_TOP, BW_LOW)[1:] + [(38, 'B', B), (41, 'B1', B)] + \
        bw_path(41, 70, BW_LOW, BW_TOP, name='U')[1:] + [(70, 'T1', T)]
    return timed(keys, 77)


_BW, _BW_KEYS = bw_poses()
mv('ex-bw-squat', _BW,
   ('Ohne Gerät; Fersen 40 cm auseinander, Fußspitzen 15° außen; Arme hängen neben dem Körper, Rumpf senkrecht, Blick '
    'geradeaus.',
    {'D20': 'Absenken: Becken nach hinten, Knie vor und leicht nach außen, Rumpf neigt sich vor; beide Arme heben '
            'gestreckt nach vorn.',
     'B': 'Unten: Knie 120°, Hüfte 105°, Rumpf 30° vor, Oberschenkel waagrecht; Arme waagrecht, Hände 40 cm '
          'auseinander, Handflächen nach unten.',
     'U56': 'Aufstehen mit Druck über die ganze Sohle, die Arme sinken zurück.'},
    'Fersen am Boden, Rücken gerade.',
    'Knie nach innen; Fersen heben; Rundrücken.'),
   seq_of(_BW_KEYS),
   {'cam': [-2.4, -2.9, 0.90], 'target': [0.0, -0.10, 0.80], 'lens': 35},
   soll={'B': {'knieR': (120, 2), 'huefteR': (105, 2), 'rumpf': (30, 2)}, 'T': {'knieR': (4, 2)}})


# ---------- #2325 Stuhl-Kniebeuge an der Multipresse ----------
# Multipresse, 20 kg je Seite; Stange auf dem oberen Trapez, Hände 75 cm; Sprunggelenke 45 cm vor der Stangenlinie,
# Fersen 40 cm, Fußspitzen 15° außen; oben lehnt der Körper schräg (Rumpf 10° zurück). Absenken in 2,0 s bis Knie
# 100°, Schienbeine senkrecht, Rumpf 5° vor; Umkehr 0,2 s, aufstehen 1,4 s, oben 0,4 s.
CS_BAR = 0.45             # Stangenlinie der Multipresse 45 cm hinter den Sprunggelenken


def cs_back(knee, lean, ty=CS_BAR):
    """Stange auf dem oberen Trapez genau über der Führungslinie ty: Becken per Sekante."""
    def f(h):
        return lb_back(sq_body(knee, lean, h, **SQ_FEET), SQ_GX, 0.05, 0.04)
    h0, h1 = 0.30, 0.40
    e0, e1 = f(h0)['BBy'] - ty, f(h1)['BBy'] - ty
    for _ in range(8):
        if abs(e1) < 1e-4 or e1 == e0:
            break
        h0, h1, e0 = h1, h1 - e1 * (h1 - h0) / (e1 - e0), e1
        e1 = f(h1)['BBy'] - ty
    p = f(h1)
    p.update({'BARx': p['BBx'], 'BARy': p['BBy'], 'BARz': p['BBz']})
    return p

CS_TOP = (4.0, -10.0)
CS_LOW = (100.0, 5.0)


def cs_path(f0, f1, a, b, step=6, name='D'):
    out = []
    for f in range(f0, f1, step):
        s = 0.5 - 0.5 * math.cos(math.pi * (f - f0) / (f1 - f0))
        out.append((f, '%s%d' % (name, f), cs_back(*[a[i] + (b[i] - a[i]) * s for i in range(2)])))
    return out


def cs_poses():
    T, B = cs_back(*CS_TOP), cs_back(*CS_LOW)
    keys = [(0, 'T', T)] + cs_path(0, 48, CS_TOP, CS_LOW)[1:] + [(48, 'B', B), (53, 'B1', B)] + \
        cs_path(53, 86, CS_LOW, CS_TOP, name='U')[1:] + [(86, 'T1', T)]
    return timed(keys, 96)


_CS, _CS_KEYS = cs_poses()
mv('ex-chair-squat', _CS,
   ('Multipresse mit 20 kg je Seite; Stange ausgehakt quer auf dem oberen Trapez (142 cm), Hände 75 cm im Obergriff; '
    'Sprunggelenke 45 cm vor der Stangenlinie, Fersen 40 cm auseinander, Fußspitzen 15° außen; der Körper lehnt schräg '
    'gegen die Stange, Rumpf 10° zurück, Blick geradeaus.',
    {'D24': 'Absenken wie zum Hinsetzen auf einen Stuhl: die Stange läuft senkrecht in der Führung, das Becken sinkt '
            'nach hinten unten unter die Stange, die Knie bleiben über den Sprunggelenken.',
     'B': 'Unten: Knie 100°, Hüfte 108°, Schienbeine senkrecht, Rumpf 5° vor; Hüftgelenk 38 cm, genau unter der '
          'Stange; Stange 92 cm.',
     'U71': 'Aufstehen mit Druck über die Fersen, der Rumpf lehnt sich wieder zurück.'},
    'Füße, Schienbeine senkrecht, Rücken gerade.',
    'Fersen heben; Stange läuft schräg.'),
   seq_of(_CS_KEYS),
   {'cam': [-1.8, -2.7, 1.00], 'target': [0.0, 0.22, 0.78], 'lens': 30},
   props=_GR.multipresse(CS_BAR, 'BAR', scheiben=1),
   soll={'B': {'knieR': (100, 2), 'rumpf': (5, 2)}, 'T': {'knieR': (4, 2), 'rumpf': (-10, 2)}})


# ---------- #2326 Kosaken-Kniebeuge ----------
# Sprunggelenke 120 cm auseinander, Fußspitzen 20° außen, Hände vor der Brust gefaltet. Nach rechts in 1,8 s: rechtes
# Knie 145°, Rumpf 25° vor, rechte Ferse am Boden; das linke Bein bleibt gestreckt, der linke Fuß dreht auf der Ferse
# (Zehen 20° hoch, 80° außen). Zurück zur Mitte 0,7 s, nach links gespiegelt, Mitte 0,7 s.
import importlib
LU = importlib.import_module('ablauf_lunge')
import messung
CK_X = 0.60               # Sprunggelenke 120 cm auseinander
CK_OUT = 20.0
CK_LEG = 0.851


def _rot(d, deg):
    a = math.radians(deg)
    return [d[0] * math.cos(a) - d[1] * math.sin(a), d[0] * math.sin(a) + d[1] * math.cos(a), d[2]]


def ck_foot(side, up, out):
    """Fußrichtung: Fußspitze out Grad nach außen gedreht, Zehen up Grad über der Standneigung gehoben."""
    sx = 1 if side == 'L' else -1
    a = math.radians(8.5 - up)
    d = [0.0, -math.cos(a), -math.sin(a)]
    return _rot(d, -sx * out)


def ck_pose(x, y, z, lean, side='R', t=1.0):
    """Becken (x, y hinten, z), Rumpf lean vor; side = gebeugtes Bein (Fuß flach, 20° außen), anderes Bein mit dem
    Fuß auf der Ferse (t: 0 flach, 1 Zehen 20° hoch und 80° außen)."""
    sx = 1 if side == 'L' else -1
    o = 'L' if side == 'R' else 'R'
    ox = -sx
    feet = {side: ((sx * CK_X, 0.0, LU.LG_ANK), ck_foot(side, 0.0, CK_OUT), (sx * 0.6, -1.0, 0.0)),
            o: ((ox * CK_X, 0.0, LU.LG_ANK + 0.012 * t), ck_foot(o, 28.5 * t, CK_OUT + 60.0 * t), (ox * 0.3, -1.0, 0.3))}
    return LU.lat_pose((x, -y, z), lean, feet)


def ck_xz(knee, lean, y, side='R', t=1.0):
    """Becken (x, z) so, dass das gebeugte Bein den Kniewinkel knee hat und das andere Bein gerade gestreckt ist
    (teuer: Bisektion in einer Bisektion)."""
    sx = 1 if side == 'L' else -1
    o = 'L' if side == 'R' else 'R'

    def x_for(z):
        lo, hi = 0.0, CK_X
        for _ in range(30):
            m = (lo + hi) / 2
            p = ck_pose(sx * m, y, z, lean, side, t)
            H, A = joint(p, 'thigh' + o), [-sx * CK_X, 0.0, LU.LG_ANK + 0.012 * t]
            if math.dist(H, [A[0], -A[1], A[2]]) > CK_LEG:
                hi = m
            else:
                lo = m
        return sx * lo
    lo, hi = 0.10, 0.95
    for _ in range(30):
        z = (lo + hi) / 2
        p = ck_pose(x_for(z), y, z, lean, side, t)
        if messung.winkel(p, ROOT0)[0]['knie' + side] > knee:
            lo = z
        else:
            hi = z
    return x_for(z), z


CK_TAB = {                # Kniewinkel → (Becken seitlich zum gebeugten Bein, Höhe); aus ck_xz (solve=True)
    5.0: (0.00161, 0.75377),
    11.618623: (0.00485, 0.75146),
    30.222888: (0.02563, 0.73490),
    32.815575: (0.02983, 0.73136),
    57.294663: (0.08228, 0.68241),
    87.71458: (0.16865, 0.57814),
    106.201685: (0.22322, 0.48839),
    115.730124: (0.24956, 0.43335),
    136.043459: (0.29751, 0.28767),
    144.81326: (0.31331, 0.19672),
    145.0: (0.31360, 0.19422),
}


def ck_solve(knee, lean, y, side='R', t=1.0, solve=False):
    sx = 1 if side == 'L' else -1
    if solve or round(knee, 6) not in CK_TAB:
        x, z = ck_xz(knee, lean, y, side, t)
        x = abs(x)
    else:
        x, z = CK_TAB[round(knee, 6)]
    return ck_pose(sx * x, y, z, lean, side, t)


CK_LOW = (145.0, 25.0, 0.08)
CK_MID = (5.0, 0.0, 0.0)


def ck_path(f0, f1, a, b, side, step=6, name='R'):
    out = []
    for f in range(f0, f1, step):
        s = 0.5 - 0.5 * math.cos(math.pi * (f - f0) / (f1 - f0))
        v = [a[i] + (b[i] - a[i]) * s for i in range(3)]
        t = (v[0] - CK_MID[0]) / (CK_LOW[0] - CK_MID[0])
        out.append((f, '%s%d' % (name, f), ck_solve(v[0], v[1], v[2], side, t)))
    return out


def ck_poses():
    M = ck_solve(*CK_MID, 'R', 0.0)
    R, L = ck_solve(*CK_LOW, 'R'), ck_solve(*CK_LOW, 'L')
    keys = [(0, 'M', M)] + ck_path(0, 43, CK_MID, CK_LOW, 'R', name='DR')[1:] + [(43, 'BR', R)] + \
        ck_path(43, 60, CK_LOW, CK_MID, 'R', name='UR')[1:] + [(60, 'M1', M)] + \
        ck_path(60, 103, CK_MID, CK_LOW, 'L', name='DL')[1:] + [(103, 'BL', L)] + \
        ck_path(103, 120, CK_LOW, CK_MID, 'L', name='UL')[1:]
    return timed(keys, 120)


_CK, _CK_KEYS = ck_poses()
mv('ex-cossack-squat', _CK,
   ('Ohne Gerät; Sprunggelenke 120 cm auseinander, Fußspitzen 20° außen, Beine gestreckt; Hände vor der Brust gefaltet.',
    {'DR24': 'Nach rechts: Gewicht auf das rechte Bein, rechtes Knie beugt sich über die Fußspitzen; der linke Fuß dreht '
             'auf der Ferse, die Zehen gehen nach oben.',
     'BR': 'Unten rechts: rechtes Knie 145°, Rumpf 25° vor, rechte Ferse am Boden; Becken 31 cm rechts, Hüftgelenke '
           '21 cm hoch; linkes Bein gestreckt, Zehen 20° hoch, Fuß 80° außen.',
     'M1': 'Über die rechte Ferse zurück in den breiten Stand.',
     'BL': 'Gespiegelt nach links.'},
    'Rechte Ferse, gestrecktes Bein, Hände vor der Brust.',
    'Gebeugtes Knie fällt nach innen; Ferse hebt.'),
   seq_of(_CK_KEYS),
   {'cam': [0.0, -5.0, 0.80], 'target': [0.0, 0.0, 0.62], 'lens': 45},
   soll={'BR': {'knieR': (145, 2), 'rumpf': (25, 2)}, 'BL': {'knieL': (145, 2), 'rumpf': (25, 2)}})


# ---------- #2327 Kniebeuge mit Kurzhanteln ----------
# Zwei Kurzhanteln 12,5 kg (34 cm) hängen im Neutralgriff gestreckt neben dem Körper; Fersen 40 cm, Fußspitzen 15°
# außen. Absenken in 1,8 s bis Knie 110°, Rumpf 20° vor, Becken 10 cm zurück; Umkehr 0,2 s, aufstehen 1,2 s.
DQ_OUT = 0.10             # Griffe 10 cm außen neben dem Schultergelenk: Hanteln außen an Knien und Knöcheln vorbei
DQ_TOP = (4.0, 0.0, 0.0)
DQ_LOW = (110.0, 20.0, 0.10)


def dq_pose(knee, lean, hy):
    return LU.hanging_dumbbells(sq_body(knee, lean, hy), DQ_OUT)


def dq_path(f0, f1, a, b, step=6, name='D'):
    out = []
    for f in range(f0, f1, step):
        s = 0.5 - 0.5 * math.cos(math.pi * (f - f0) / (f1 - f0))
        out.append((f, '%s%d' % (name, f), dq_pose(*[a[i] + (b[i] - a[i]) * s for i in range(3)])))
    return out


def dq_poses():
    T, B = dq_pose(*DQ_TOP), dq_pose(*DQ_LOW)
    keys = [(0, 'T', T)] + dq_path(0, 43, DQ_TOP, DQ_LOW)[1:] + [(43, 'B', B), (48, 'B1', B)] + \
        dq_path(48, 77, DQ_LOW, DQ_TOP, name='U')[1:] + [(77, 'T1', T)]
    return timed(keys, 86)


def dq_props():
    from ablauf_carry import db_in_hand
    return [o for sd in 'LR' for o in db_in_hand(sd, 0.34, 0.10, 0.055, 0.0165)]


_DQ, _DQ_KEYS = dq_poses()
mv('ex-db-squat', _DQ,
   ('Zwei Kurzhanteln 12,5 kg (34 cm) hängen an gestreckten Armen neben dem Körper, Neutralgriff, Hantelachsen längs; '
    'Griffe 83 cm hoch, 10 cm außen neben den Schultergelenken; Fersen 40 cm auseinander, Fußspitzen 15° außen.',
    {'D24': 'Absenken: Becken zurück, Knie vor, Rumpf neigt sich vor; die Hanteln sinken senkrecht.',
     'B': 'Unten: Knie 110°, Hüfte 87°, Rumpf 20° vor, Hüftgelenk 55 cm; Griffe 40 cm hoch außen neben den Knöcheln.',
     'U66': 'Aufstehen, die Hanteln steigen senkrecht.'},
    'Arme gestreckt und senkrecht, Hanteln parallel.',
    'Hanteln schwingen; Schultern ziehen hoch.'),
   seq_of(_DQ_KEYS),
   {'cam': [-2.2, -2.2, 0.80], 'target': [0.0, 0.0, 0.70], 'lens': 35},
   props=dq_props(),
   soll={'B': {'knieR': (110, 2), 'rumpf': (20, 2)}, 'T': {'knieR': (4, 2)}})


# ---------- #2328 Dragon Squat ----------
# Stand, Fersen 30 cm, Hände an den Hüften. Der rechte Fuß kreuzt hinter dem linken nach links hinten auf den Ballen
# (0,8 s), beide Knie beugen in 1,2 s auf 100°, das rechte Knie sinkt hinter dem linken Unterschenkel bis 10 cm über
# den Boden; Becken frontal, Rumpf senkrecht. Aufstehen 0,8 s, Fuß zurück 0,8 s.
from ablauf_lib import ankle_to, body, dir_to
DG_X = 0.15               # Fersen 30 cm
DG_BACK = (0.45, 0.70)    # rechter Ballen: 30 cm links vom linken Fuß, 70 cm dahinter


def dg_pose(px, py, pz, t=1.0, lift=0.0):
    """Becken (px, py hinten, pz) frontal, Rumpf senkrecht; linker Fuß flach am Platz, rechter Fuß auf dem Ballen
    (t: 0 = neben dem linken, 1 = hinten links gekreuzt)."""
    p = body((px, py, pz), 0.0, head=0.0)
    p = ankle_to(p, 'L', [DG_X, 0.0, LU.LG_ANK], pole=(0.3, -1.0, 0.0))
    p['footL'] = dir_to('footL', LU.FOOT_STAND)
    a = math.radians(LU.LG_FOOT_DEG)
    bx, by = -DG_X + (DG_BACK[0] + DG_X) * t, DG_BACK[1] * t
    if t == 0.0 and lift == 0.0:
        p = ankle_to(p, 'R', [-DG_X, 0.0, LU.LG_ANK], pole=(-0.3, -1.0, 0.0))
        p['footR'] = dir_to('footR', LU.FOOT_STAND)
        return LU.hands_on_hips(p)
    ank = [bx, by + 0.173 * math.cos(a), LU.LG_BALL + 0.173 * math.sin(a) + lift]
    p = ankle_to(p, 'R', ank, pole=(0.0, -0.3, -1.0))
    p['footR'] = dir_to('footR', [0.0, -math.cos(a), -math.sin(a)])
    return LU.hands_on_hips(p)


def dg_err(px, py, pz, t, knee=100.0, kz=0.10):
    p = dg_pose(px, py, pz, t)
    w = messung.winkel(p, ROOT0)[0]
    return [w['knieL'] - knee, w['knieR'] - knee, (joint(p, 'shinR')[2] - kz) * 100.0]


def dg_solve(px, guess=(0.40, 0.45, 0.9), knee=100.0, kz=0.10):
    import numpy as np
    h = np.array(guess, dtype=float)
    f = np.array(dg_err(px, *h, knee, kz))
    for _ in range(30):
        if np.max(np.abs(f)) < 0.02:
            break
        J = np.zeros((3, 3))
        for c in range(3):
            g = h.copy(); g[c] += 1e-4
            J[:, c] = (np.array(dg_err(px, *g, knee, kz)) - f) / 1e-4
        d = np.linalg.solve(J, -f)
        d *= min(1.0, 0.05 / max(1e-9, np.max(np.abs(d))))
        h = h + d
        f = np.array(dg_err(px, *h, knee, kz))
    return [round(float(v), 5) for v in h]


# dg_solve(0.15) für Knie 100°/100° und rechtes Knie 10 cm über dem Boden: (Becken y, z, Anteil des Kreuzwegs)
DG_T = 0.79257
DG_LOW = (0.15, 0.28372, 0.54384)
DG_UP = (0.15, 0.28372, 0.9293)  # gleiches Becken, rechtes Bein gestreckt (Knie 8°), linkes Knie 2°


def dg_poses():
    A = dg_pose(0.0, 0.0, LU.LG_STAND, 0.0)
    V = dg_pose(0.08, 0.14, 0.90, 0.45, lift=0.12)
    C, B = dg_pose(*DG_UP, DG_T), dg_pose(*DG_LOW, DG_T)
    keys = [(0, 'A', A), (10, 'V', V), (19, 'C', C)]
    for f in range(25, 48, 6):
        s = 0.5 - 0.5 * math.cos(math.pi * (f - 19) / 29)
        keys.append((f, 'D%d' % f, dg_pose(0.15, DG_LOW[1], DG_UP[2] + (DG_LOW[2] - DG_UP[2]) * s, DG_T)))
    keys.append((48, 'B', B))
    for f in range(53, 67, 5):
        s = 0.5 - 0.5 * math.cos(math.pi * (f - 48) / 19)
        keys.append((f, 'U%d' % f, dg_pose(0.15, DG_LOW[1], DG_LOW[2] + (DG_UP[2] - DG_LOW[2]) * s, DG_T)))
    keys += [(67, 'C1', C), (77, 'V1', V)]
    return timed(keys, 86)


_DG, _DG_KEYS = dg_poses()
mv('ex-dragon-squat', _DG,
   ('Ohne Gerät; Stand, Fersen 30 cm auseinander, Hände an den Hüften, Rumpf senkrecht.',
    {'V': 'Der rechte Fuß hebt ab und schwingt hinter dem linken Bein nach links hinten.',
     'C': 'Gekreuzt: rechter Ballen 55 cm hinter und 17 cm links vom linken Fuß; Becken frontal 28 cm zurück, Beine fast '
          'gestreckt.',
     'B': 'Unten: beide Knie 100°, das rechte Knie 10 cm über dem Boden hinter dem linken Unterschenkel; Hüftgelenke '
          '54 cm, Becken frontal, Rumpf senkrecht.',
     'C1': 'Über die linke Ferse aufstehen, dann den rechten Fuß zurück in den Stand.'},
    'Becken und Schultern frontal, Hände an den Hüften, linke Ferse.',
    'Becken dreht mit; linkes Knie fällt nach innen.'),
   seq_of(_DG_KEYS),
   {'cam': [0.0, -3.6, 0.80], 'target': [0.08, 0.15, 0.62], 'lens': 40},
   soll={'B': {'knieL': (100, 2), 'knieR': (100, 2), 'rumpf': (0, 2)}})


# ---------- #2329 Frontkniebeuge mit Kurzhanteln ----------
# Zwei Kurzhanteln 12,5 kg im Neutralgriff, hinterer Kopf auf dem vorderen Deltamuskel, Hantel 30° nach vorn unten,
# Griffe 20 cm vor den Schultern; Fersen 40 cm, Fußspitzen 15° außen. Absenken in 1,8 s bis Knie 125°, Rumpf 15° vor,
# Becken 6 cm zurück; Umkehr 0,2 s, aufstehen 1,4 s, oben 0,4 s.
DF_DB = (0.34, 0.10, 0.055, 0.0165)   # 12,5 kg: 34 cm, Köpfe 10 × Ø 11 cm
DF_TILT = 30.0                        # Hantel zeigt 30° nach vorn unten


def df_pose(knee, lean, hy, fwd=0.20, up=-0.03):
    p = sq_body(knee, lean, hy)
    a = math.radians(DF_TILT)
    u = [0.0, -math.cos(a), -math.sin(a)]          # Welt: vorn unten
    L, H = DF_DB[0] / 2, DF_DB[1]
    for sd, sx in (('L', 1), ('R', -1)):
        S = joint(p, 'upperarm' + sd)
        g = [S[0] - sx * 0.01, S[1] - fwd, S[2] + up]
        p = OL['arm_exact'](p, sd, g, [sx * 0.3, -1.0, -0.6])
        for k, d in (('A', -L), ('B', -L + H), ('C', L - H), ('D', L)):
            q = [g[i] + d * u[i] for i in range(3)]
            p.update({'D%s%sx' % (sd, k): q[0], 'D%s%sy' % (sd, k): q[1], 'D%s%sz' % (sd, k): q[2]})
    return p


def df_props():
    out = []
    for sd in 'LR':
        def q(k):
            return {'at': 'p:D%s%s' % (sd, k)}
        out += [_GR.rohr(q('B'), q('C'), DF_DB[3], '#8A8F99', 1.0), _GR.rohr(q('A'), q('B'), DF_DB[2], '#24272F'),
                _GR.rohr(q('C'), q('D'), DF_DB[2], '#24272F')]
    return out


DF_TOP = (4.0, 0.0, 0.0)
DF_LOW = (125.0, 15.0, 0.06)


def df_path(f0, f1, a, b, step=6, name='D'):
    out = []
    for f in range(f0, f1, step):
        s = 0.5 - 0.5 * math.cos(math.pi * (f - f0) / (f1 - f0))
        out.append((f, '%s%d' % (name, f), df_pose(*[a[i] + (b[i] - a[i]) * s for i in range(3)])))
    return out


def df_poses():
    T, B = df_pose(*DF_TOP), df_pose(*DF_LOW)
    keys = [(0, 'T', T)] + df_path(0, 43, DF_TOP, DF_LOW)[1:] + [(43, 'B', B), (48, 'B1', B)] + \
        df_path(48, 82, DF_LOW, DF_TOP, name='U')[1:] + [(82, 'T1', T)]
    return timed(keys, 91)


_DF, _DF_KEYS = df_poses()
mv('ex-dumbbell-front-squat', _DF,
   ('Zwei Kurzhanteln 12,5 kg im Neutralgriff, der hintere Kopf liegt auf dem vorderen Deltamuskel, die Hantel zeigt 30° '
    'nach vorn unten; Ellbogen vorn unten (Oberarme 52° unter der Waagrechten), Griffe 141 cm hoch, 20 cm vor den '
    'Schultern; Fersen 40 cm auseinander, Fußspitzen 15° außen.',
    {'D24': 'Absenken: Knie vor, Becken leicht zurück, Rumpf bleibt fast aufrecht; die Hanteln sinken senkrecht.',
     'B': 'Unten: Knie 125°, Hüfte 87°, Rumpf 15° vor, Hüftgelenk 45 cm; Griffe 90 cm.',
     'U72': 'Aufstehen, Ellbogen bleiben vorn.'},
    'Hanteln auf den Schultern, Ellbogen vorn.',
    'Ellbogen fallen; Rumpf kippt.'),
   seq_of(_DF_KEYS),
   {'cam': [-2.4, -2.4, 1.00], 'target': [0.0, 0.0, 0.80], 'lens': 35},
   props=df_props(),
   soll={'B': {'knieR': (125, 2), 'rumpf': (15, 2)}, 'T': {'knieR': (4, 2)}})


# ---------- #2330 Seitliche Kniebeuge mit Kurzhantel ----------
# Stand, Fersen 20 cm; Kurzhantel 12,5 kg hängt rechts im Neutralgriff, linke Hand an der Hüfte. Rechter Fuß 90 cm nach
# rechts (0,6 s), absenken in 1,2 s bis rechtes Knie 100°, Becken 15 cm zurück, Rumpf 35° vor, linkes Bein gestreckt;
# zurück in 1,0 s, Hantel in die linke Hand, gespiegelt.
from ablauf_lib import hand_body
DS_X = 0.10               # Fersen 20 cm
DS_STEP = 0.90            # Schritt nach rechts
DS_DB = (0.34, 0.10, 0.055, 0.0165)
DS_ARM = 0.6085


def ds_hang(p, sd, inside=None, t=1.0):
    """Arm sd hängt gestreckt; inside = Griff so weit innen neben dem Knie (sonst 4,5 cm außen neben der Schulter).
    Setzt die Hantelpunkte DSA–DSD längs (Neutralgriff)."""
    from lib import fk
    sx = 1 if sd == 'L' else -1
    f = fk(p, ROOT0)
    S = f['upperarm' + sd][0]
    x = S[0] + sx * 0.045
    if inside is not None:
        x += (f['shin' + sd][0][0] - sx * inside - x) * t
    d = x - S[0]
    g = [x, S[1], S[2] - math.sqrt(DS_ARM ** 2 - d * d)]
    p = OL['arm_exact'](p, sd, g, [sx * 0.3, 0.6, -0.6])
    return ds_db(p, g, [0.0, 1.0, 0.0])


def ds_db(p, g, u):
    L, H = DS_DB[0] / 2, DS_DB[1]
    for k, dd in (('A', -L), ('B', -L + H), ('C', L - H), ('D', L)):
        q = [g[i] + dd * u[i] for i in range(3)]
        p.update({'DS%sx' % k: q[0], 'DS%sy' % k: q[1], 'DS%sz' % k: q[2]})
    return p


def ds_props():
    def q(k):
        return {'at': 'p:DS' + k}
    return [_GR.rohr(q('B'), q('C'), DS_DB[3], '#8A8F99', 1.0), _GR.rohr(q('A'), q('B'), DS_DB[2], '#24272F'),
            _GR.rohr(q('C'), q('D'), DS_DB[2], '#24272F')]


def ds_free(p, sd):
    return hand_body(p, sd, *LU.BECKENKAMM)


def ds_side(side, shin):
    """Unten (lat_low mit Knie 100°, Becken 15 cm zurück, Rumpf 35°) und Schritt aufgesetzt (Beine gestreckt)."""
    sf = -1 if side == 'R' else 1
    o = 'L' if side == 'R' else 'R'
    B, ax = LU.lat_low(side, 0.15, shin, 35.0, DS_X, 100.0)
    flat = LU.FOOT_STAND
    other = ((-sf * DS_X, 0.0, LU.LG_ANK), flat, (0.0, -1.0, 0.0))
    span = abs(ax + sf * DS_X)
    tz = LU.LG_ANK + math.sqrt(0.849 ** 2 - ((span - 2 * 0.09) / 2) ** 2) - 0.003
    T = LU.lat_pose((sf * (span / 2 - DS_X), 0.0, tz), 10.0,
                    {o: other, side: ((ax, 0.0, LU.LG_ANK), flat, (sf * 0.6, -1.0, 0.0))})
    V = LU.lat_pose((sf * 0.08, 0.0, LU.LG_STAND - 0.02), 3.0,
                    {o: other, side: ((sf * (DS_X + 0.45), 0.0, LU.LG_ANK + 0.05), flat, (sf * 0.5, -1.0, 0.0))})
    A = LU.lat_pose((0.0, 0.0, LU.LG_STAND), 0.0,
                    {o: other, side: ((sf * DS_X, 0.0, LU.LG_ANK), flat, (0.0, -1.0, 0.0))})
    out = dir_to('foot' + side, ck_foot(side, 0.0, 15.0))     # Fußspitze des Schrittbeins 15° außen
    return A, dict(V, **{'foot' + side: out}), dict(T, **{'foot' + side: out}), dict(B, **{'foot' + side: out}), ax


def ds_hold(p, side, inside=None, t=1.0):
    o = 'L' if side == 'R' else 'R'
    return ds_free(ds_hang(p, side, inside, t), o)


def ds_handover(p):
    """Beide Hände fassen den Griff vor dem Becken, Hantel quer."""
    from lib import fk
    f = fk(p, ROOT0)
    S = [(f['upperarmL'][0][i] + f['upperarmR'][0][i]) / 2 for i in range(3)]
    g = [0.0, S[1] - 0.30, S[2] - 0.50]
    for sd, sx in (('L', 1), ('R', -1)):
        p = OL['arm_exact'](p, sd, [sx * 0.035, g[1], g[2]], [sx * 0.6, 0.6, -0.4])
    return ds_db(p, g, [1.0, 0.0, 0.0])


DS_SHIN = 30.0            # rechtes Schienbein 30° vor: Schritt 90 cm (lat_low)
DS_IN = 0.12              # Griff unten 12 cm innen neben dem Knie


def ds_poses():
    keys = []
    for side, f0 in (('R', 0), ('L', 67)):
        o = 'L' if side == 'R' else 'R'
        A, V, T, B, _ = ds_side(side, DS_SHIN)
        keys += [(f0, 'A' + side, ds_hold(A, side)), (f0 + 6, 'V' + side, ds_hold(V, side)),
                 (f0 + 12, 'T' + side, ds_hold(T, side))]
        for k, f in enumerate(range(f0 + 19, f0 + 41, 7)):
            s = 0.5 - 0.5 * math.cos(math.pi * (f - f0 - 12) / 29)
            keys.append((f, 'D%s%d' % (side, k), ds_hold(lerp_pose(T, B, s), side, DS_IN, s)))
        keys += [(f0 + 41, 'B' + side, ds_hold(B, side, DS_IN)), (f0 + 51, 'U' + side, ds_hold(T, side)),
                 (f0 + 57, 'W' + side, ds_hold(V, side)), (f0 + 62, 'H' + side, ds_handover(A))]
    return timed(keys, 134)


_DS, _DS_KEYS = ds_poses()
mv('ex-dumbbell-side-squat', _DS,
   ('Stand, Fersen 20 cm auseinander; Kurzhantel 12,5 kg hängt in der rechten Hand seitlich im Neutralgriff, linke Hand '
    'an der Hüfte.',
    {'VR': 'Schritt: rechter Fuß flach 5 cm hoch 90 cm nach rechts, Fußspitze 15° außen.',
     'BR': 'Unten: rechtes Knie 100°, Schienbein 30° vor, Hüfte 104°, Rumpf 35° vor, Becken 15 cm zurück und 67 cm '
           'rechts, Hüftgelenke 55 cm; linkes Bein gestreckt; Hantel hängt senkrecht 12 cm innen neben dem rechten Knie, '
           'Griff 33 cm.',
     'UR': 'Über die rechte Ferse abdrücken und den Fuß zurück neben den linken setzen.',
     'HR': 'Hantel vor dem Becken in die linke Hand.',
     'BL': 'Gespiegelt nach links.'},
    'Linker Fuß, Rumpf zeigt nach vorn.',
    'Rechtes Knie fällt nach innen; Rundrücken.'),
   seq_of(_DS_KEYS),
   {'cam': [0.0, -4.6, 0.80], 'target': [0.0, 0.0, 0.62], 'lens': 40},
   props=ds_props(),
   soll={'BR': {'knieR': (100, 2), 'knieL': (0, 3), 'rumpf': (35, 2)}, 'BL': {'knieL': (100, 2), 'rumpf': (35, 2)}})


# ---------- #2331 Kurzhantel-Kniebeuge auf eine Bank ----------
# Wie #2327, Flachbank quer hinter der Figur (Polster 44 cm); absenken in 1,8 s, Becken 16 cm zurück, Rumpf 25° vor,
# bis das Gesäß das Polster antippt (Knie 114°, Hüftgelenk 50 cm); 0,2 s, aufstehen 1,2 s.
DB_LOW = (114.0, 25.0, 0.16)
DB_EDGE = 0.18            # Vorderkante des Polsters hinter den Sprunggelenken
DB_PAD_Y = DB_EDGE + 0.145


def dbb_poses():
    T, B = dq_pose(*DQ_TOP), dq_pose(*DB_LOW)
    keys = [(0, 'T', T)] + dq_path(0, 43, DQ_TOP, DB_LOW)[1:] + [(43, 'B', B), (48, 'B1', B)] + \
        dq_path(48, 77, DB_LOW, DQ_TOP, name='U')[1:] + [(77, 'T1', T)]
    return timed(keys, 86)


_DBB, _DBB_KEYS = dbb_poses()
mv('ex-dumbbell-squat-to-a-bench', _DBB,
   ('Zwei Kurzhanteln 12,5 kg hängen an gestreckten Armen im Neutralgriff, Griffe 83 cm; Fersen 40 cm, Fußspitzen 15° '
    'außen; Flachbank quer hinter der Figur, Polster 44 cm, Vorderkante 13 cm hinter den Fersen.',
    {'D24': 'Absenken: Becken zurück, Rumpf neigt sich vor, die Hanteln sinken senkrecht.',
     'B': 'Unten: das Gesäß tippt auf das Polster, ohne sich zu setzen; Knie 114°, Hüfte 102°, Rumpf 25° vor, '
          'Hüftgelenk 50 cm, 16 cm zurück; Griffe 34 cm.',
     'U66': 'Sofort aufstehen.'},
    'Arme, Füße, Bank.',
    'Hinsetzen.'),
   seq_of(_DBB_KEYS),
   {'cam': [-3.4, -0.9, 0.80], 'target': [0.0, 0.08, 0.65], 'lens': 35},
   props=dq_props() + _GR.flachbank(0.0, DB_PAD_Y, laengs='x'),
   soll={'B': {'knieR': (DB_LOW[0], 2), 'rumpf': (25, 2)}, 'T': {'knieR': (4, 2)}})


# ---------- #2332 Thruster mit Kurzhanteln ----------
# Zwei Kurzhanteln 12,5 kg auf den Schultern (Neutralgriff, Achse längs, 20° nach vorn unten, Griffe 145 cm); Fersen
# 40 cm. Absenken in 1,2 s bis Knie 120°, Rumpf 18° vor; explosiv aufstehen 0,7 s, im Zug über den Kopf drücken 0,5 s
# (Griffe 204 cm, 40 cm auseinander); in 1,0 s zurück auf die Schultern.
TH_TILT = 20.0
TH_UP = 0.013             # Griffe 145 cm


def th_pose(knee, lean, hy, press=0.0):
    """Hanteln auf den Schultern (Neutralgriff, Achse längs, 20° nach vorn unten) bzw. über dem Kopf (press 1:
    Arme gestreckt, Griffe 40 cm auseinander senkrecht über den Schultern)."""
    p = sq_body(knee, lean, hy)
    s = 0.5 - 0.5 * math.cos(math.pi * press)
    a = math.radians(TH_TILT * (1.0 - s))
    u = [0.0, -math.cos(a), -math.sin(a)]
    L, H = DF_DB[0] / 2, DF_DB[1]
    for sd, sx in (('L', 1), ('R', -1)):
        S = joint(p, 'upperarm' + sd)
        g0 = [S[0] - sx * 0.01, S[1] - 0.20, S[2] + TH_UP]
        dx = 0.20 - abs(S[0])
        g1 = [sx * 0.20, S[1], S[2] + math.sqrt(0.6085 ** 2 - dx * dx)]
        g = [g0[i] + (g1[i] - g0[i]) * s for i in range(3)]
        g[0] += sx * 0.06 * math.sin(math.pi * s)                # an den Ohren vorbei
        pole = [sx * (0.3 + 0.5 * s), -1.0 + 0.8 * s, -0.6]
        p = OL['arm_exact'](p, sd, g, pole)
        for k, d in (('A', -L), ('B', -L + H), ('C', L - H), ('D', L)):
            q = [g[i] + d * u[i] for i in range(3)]
            p.update({'D%s%sx' % (sd, k): q[0], 'D%s%sy' % (sd, k): q[1], 'D%s%sz' % (sd, k): q[2]})
    return p


TH_LOW = (120.0, 18.0, 0.08)


def th_poses():
    T = th_pose(*DQ_TOP)
    keys = [(0, 'T', T)]
    for f in range(5, 29, 5):
        s = 0.5 - 0.5 * math.cos(math.pi * f / 29)
        keys.append((f, 'D%d' % f, th_pose(*[DQ_TOP[i] + (TH_LOW[i] - DQ_TOP[i]) * s for i in range(3)])))
    keys.append((29, 'B', th_pose(*TH_LOW)))
    for f in range(33, 46, 4):
        s = 0.5 - 0.5 * math.cos(math.pi * (f - 29) / 17)
        keys.append((f, 'U%d' % f, th_pose(*[TH_LOW[i] + (DQ_TOP[i] - TH_LOW[i]) * s for i in range(3)])))
    keys.append((46, 'S', T))
    for f in (49, 52, 55):
        keys.append((f, 'P%d' % f, th_pose(*DQ_TOP, (f - 46) / 12)))
    keys.append((58, 'O', th_pose(*DQ_TOP, 1.0)))
    for f in (64, 70, 76):
        keys.append((f, 'R%d' % f, th_pose(*DQ_TOP, 1.0 - (f - 58) / 24)))
    return timed(keys, 82)


_TH, _TH_KEYS = th_poses()
mv('ex-dumbbell-thruster', _TH,
   ('Zwei Kurzhanteln 12,5 kg auf den Schultern: Neutralgriff, Achse längs 20° nach vorn unten, der hintere Kopf liegt '
    'auf dem Deltamuskel, Ellbogen vorn unten; Griffe 145 cm; Fersen 40 cm auseinander, Fußspitzen 15° außen.',
    {'D15': 'Absenken: Becken zurück und tief, Rumpf bleibt aufrecht.',
     'B': 'Unten: Knie 120°, Rumpf 18° vor, Hüftgelenk 48 cm; Griffe 97 cm.',
     'U37': 'Explosiv aufstehen.',
     'P52': 'Im Zug drücken: die Hanteln steigen an den Ohren vorbei senkrecht über die Schultern.',
     'O': 'Oben: Arme gestreckt, Griffe 204 cm, 40 cm auseinander, Neutralgriff.',
     'R70': 'Zurück auf die Schultern, direkt in die nächste Hocke.'},
    'Fersen, Rumpf aufrecht.',
    'Hohlkreuz; Hanteln vor dem Kopf.'),
   seq_of(_TH_KEYS),
   {'cam': [-3.5, -3.5, 1.20], 'target': [0.0, 0.0, 1.05], 'lens': 38},
   props=df_props(),
   soll={'B': {'knieR': (120, 2), 'rumpf': (18, 2)}, 'O': {'ellbogenR': (5, 4)}})


# ---------- #2333 Frankenstein-Kniebeuge ----------
# Langhantel mit 2 × 10-kg-Bumpern vorn auf den Deltamuskeln, beide Arme gestreckt waagrecht nach vorn (Hände 35 cm);
# Fersen 35 cm, Fußspitzen 15° außen. Absenken in 2,2 s bis Knie 140° (Oberschenkel auf den Waden), Rumpf 12° vor,
# Stange über der Fußmitte; unten 0,2 s, aufrichten 1,6 s, oben 0,4 s.
FR_GX = 0.175             # Hände 35 cm auseinander
FR_FEET = dict(x=0.175, out=15.0)


def fr_arms(p, fwd=0.11, up=0.03):
    """Stange auf den vorderen Deltamuskeln (fwd vor, up über der Schultermitte); Arme gestreckt waagrecht nach vorn,
    Hände FR_GX neben der Mitte."""
    f = fk(p, ROOT0)
    S = [f['upperarm' + sd][0] for sd in 'LR']
    m = [(S[0][i] + S[1][i]) / 2 for i in range(3)]
    for sd, sx, Sd in (('L', 1, S[0]), ('R', -1, S[1])):
        dx = sx * FR_GX - Sd[0]
        p = OL['arm_exact'](p, sd, [sx * FR_GX, Sd[1] - math.sqrt(0.6085 ** 2 - dx * dx), Sd[2]], [sx * 0.3, 0.0, -1.0])
    return dict(p, BBx=m[0], BBy=m[1] - fwd, BBz=m[2] + up)


def fr_front(knee, lean, ty=SQ_Y):
    def f(h):
        return fr_arms(sq_body(knee, lean, h, **FR_FEET))
    h0, h1 = 0.0, 0.05
    e0, e1 = f(h0)['BBy'] - ty, f(h1)['BBy'] - ty
    for _ in range(8):
        if abs(e1) < 1e-4 or e1 == e0:
            break
        h0, h1, e0 = h1, h1 - e1 * (h1 - h0) / (e1 - e0), e1
        e1 = f(h1)['BBy'] - ty
    return f(h1)


FR_TOP = (4.0, 0.0)
FR_LOW = (140.0, 12.0)
FR_PLATE = (0.225, 0.045, '#2E7D4F')    # 10-kg-Bumper, grün


def fr_poses():
    T, B = fr_front(*FR_TOP), fr_front(*FR_LOW)
    keys = [(0, 'T', T)]
    for f in range(6, 53, 6):
        s = 0.5 - 0.5 * math.cos(math.pi * f / 53)
        keys.append((f, 'D%d' % f, fr_front(*[FR_TOP[i] + (FR_LOW[i] - FR_TOP[i]) * s for i in range(2)])))
    keys += [(53, 'B', B), (58, 'B1', B)]
    for f in range(64, 96, 6):
        s = 0.5 - 0.5 * math.cos(math.pi * (f - 58) / 38)
        keys.append((f, 'U%d' % f, fr_front(*[FR_LOW[i] + (FR_TOP[i] - FR_LOW[i]) * s for i in range(2)])))
    keys.append((96, 'T1', T))
    return timed(keys, 106)


_FR, _FR_KEYS = fr_poses()
mv('ex-frankenstein-squat', _FR,
   ('Langhantel mit 2 × 10-kg-Bumpern (Ø 45 cm) vorn auf den Deltamuskeln am Hals, 147 cm, über der Fußmitte; beide '
    'Arme gestreckt waagrecht nach vorn, Hände 35 cm auseinander, Handflächen nach unten; Fersen 35 cm, Fußspitzen 15° '
    'außen.',
    {'D24': 'Absenken zwischen die Beine: Knie vor, Becken leicht zurück, Rumpf fast aufrecht; die Arme bleiben '
            'waagrecht und halten die Stange auf der Ablage.',
     'B': 'Unten: Knie 140°, Oberschenkel auf den Waden, Rumpf 12° vor, Hüftgelenk 32 cm; Stange 84 cm, Hände 80 cm.',
     'U76': 'Aufrichten mit Druck über die vordere Ferse.'},
    'Arme waagrecht, Stange liegt still am Hals.',
    'Arme sinken; Stange rollt vor; Rumpf kippt.'),
   seq_of(_FR_KEYS),
   {'cam': [-2.3, -2.9, 0.90], 'target': [0.0, -0.10, 0.85], 'lens': 33},
   props=_GR.langhantel('BB', scheibe=FR_PLATE),
   soll={'B': {'knieR': (140, 2), 'rumpf': (12, 2)}, 'T': {'knieR': (4, 2)}})


# ---------- #2334 Frontkniebeuge im Kreuzgriff auf eine Bank ----------
# Langhantel 2 × 20 kg aus dem Power Rack (Haken 135 cm) vorn auf den Deltamuskeln, Kreuzgriff mit waagrechten Oberarmen;
# Flachbank quer hinter der Figur (Polster 44 cm). Absenken in 2,0 s, Rumpf 20° vor, Stange über der Fußmitte, bis das
# Gesäß das Polster antippt; 0,2 s, aufrichten 1,4 s, oben 0,4 s.
def cx_arms(p, fwd=0.11, up=0.03, hx=0.12):
    """Kreuzgriff: Stange auf den vorderen Deltamuskeln, die rechte Hand liegt auf der Stange über der linken Schulter,
    die linke über der rechten; Oberarme waagrecht nach vorn."""
    f = fk(p, ROOT0)
    S = [f['upperarm' + sd][0] for sd in 'LR']
    m = [(S[0][i] + S[1][i]) / 2 for i in range(3)]
    bar = [m[0], m[1] - fwd, m[2] + up]
    for sd, sx, dz in (('L', 1, 0.045), ('R', -1, 0.065)):
        p = OL['arm_exact'](p, sd, [-sx * hx, bar[1] - 0.01, bar[2] + dz], [sx * 0.2, -1.0, -0.1])
    return dict(p, BBx=bar[0], BBy=bar[1], BBz=bar[2])


def cx_front(knee, lean, ty=SQ_Y):
    def f(h):
        return cx_arms(sq_body(knee, lean, h))
    h0, h1 = 0.0, 0.05
    e0, e1 = f(h0)['BBy'] - ty, f(h1)['BBy'] - ty
    for _ in range(8):
        if abs(e1) < 1e-4 or e1 == e0:
            break
        h0, h1, e0 = h1, h1 - e1 * (h1 - h0) / (e1 - e0), e1
        e1 = f(h1)['BBy'] - ty
    return f(h1)


CX_TOP = (4.0, 0.0)
CX_LOW = (110.0, 20.0)
CX_EDGE = 0.20            # Vorderkante des Polsters hinter den Sprunggelenken


def cx_poses():
    T, B = cx_front(*CX_TOP), cx_front(*CX_LOW)
    keys = [(0, 'T', T)]
    for f in range(6, 48, 6):
        s = 0.5 - 0.5 * math.cos(math.pi * f / 48)
        keys.append((f, 'D%d' % f, cx_front(*[CX_TOP[i] + (CX_LOW[i] - CX_TOP[i]) * s for i in range(2)])))
    keys += [(48, 'B', B), (53, 'B1', B)]
    for f in range(59, 86, 6):
        s = 0.5 - 0.5 * math.cos(math.pi * (f - 53) / 33)
        keys.append((f, 'U%d' % f, cx_front(*[CX_LOW[i] + (CX_TOP[i] - CX_LOW[i]) * s for i in range(2)])))
    keys.append((86, 'T1', T))
    return timed(keys, 96)


_CX, _CX_KEYS = cx_poses()
mv('ex-front-barbell-squat-to-a-bench', _CX,
   ('Langhantel 2 × 20 kg im Power Rack (Haken 135 cm), ausgehakt vorn auf den Deltamuskeln (147 cm) über der Fußmitte; '
    'Kreuzgriff: Unterarme vor der Brust überkreuzt, die rechte Hand auf der Stange über der linken Schulter, die linke '
    'über der rechten, Oberarme waagrecht (Ellbogen 144 cm); Flachbank quer hinter der Figur, Polster 44 cm; Fersen '
    '40 cm, Fußspitzen 15° außen.',
    {'D24': 'Absenken: Knie vor, Becken zurück, Rumpf neigt sich leicht vor; die Oberarme bleiben waagrecht.',
     'B': 'Unten: das Gesäß tippt auf das Polster; Knie 110°, Hüfte 100°, Rumpf 20° vor, Hüftgelenk 51 cm; Stange 100 cm.',
     'U71': 'Aufrichten, Ellbogen hoch.'},
    'Kreuzgriff, Oberarme waagrecht.',
    'Hinsetzen; Ellbogen fallen.'),
   seq_of(_CX_KEYS),
   SB_CAM,
   props=_GR.langhantel('BB', scheibe=SQ_PLATE) + _GR.rack(0.0, -0.55, haken=1.35, ablage=0.60) +
   _GR.flachbank(0.0, CX_EDGE + 0.145, laengs='x'),
   soll={'B': {'knieR': (CX_LOW[0], 2), 'rumpf': (20, 2)}, 'T': {'knieR': (4, 2)}})


# ---------- #2335 Frontkniebeuge im Clean-Griff ----------
# Langhantel 2 × 20 kg (Bumper) aus dem Power Rack (Haken 135 cm) auf den vorderen Schultern, Clean-Griff 55 cm, Ellbogen
# hoch (Oberarme waagrecht); Fersen 40 cm, Fußspitzen 15° außen. Absenken in 2,0 s zwischen die Beine bis Knie 150°
# (Oberschenkel auf den Waden), Knie vor und außen, Rumpf 15° vor, Becken 12 cm zurück; Umkehr 0,2 s, aufrichten 1,4 s, oben 0,4 s.
def rack_arm(p, side, bar, gx, pole, wrist=(0.8, 0.6)):
    """Frontgriff mit gestrecktem Handgelenk: Handgelenk vor und unter der Stange, Hand zeigt zur Stange (Finger
    darunter), Ellbogen Richtung pole."""
    from lib import _two_bone
    from ablauf_carry import _blen
    from ablauf_lib import dir_to
    sx = 1 if side == 'L' else -1
    B = [bar[0] + sx * gx, bar[1], bar[2]]
    d = 0.45 * _blen('hand' + side)
    W = [B[0], B[1] - d * wrist[0], B[2] - d * wrist[1]]
    S = joint(p, 'upperarm' + side)
    E, W2 = _two_bone(S, W, _blen('upperarm' + side), _blen('forearm' + side), list(pole))
    hd = [B[i] - W2[i] for i in range(3)]
    return dict(p, **{'upperarm' + side: dir_to('upperarm' + side, [E[i] - S[i] for i in range(3)]),
                      'forearm' + side: dir_to('forearm' + side, [W2[i] - E[i] for i in range(3)]),
                      'hand' + side: dir_to('hand' + side, hd)})


def fq_rack(p, fwd=0.11, up=0.03, gx=0.275, pole=(0.3, -1.0, -0.05)):
    S = [joint(p, 'upperarm' + sd) for sd in 'LR']
    m = [(S[0][i] + S[1][i]) / 2 for i in range(3)]
    bar = [m[0], m[1] - fwd, m[2] + up]
    for sd, sx in (('L', 1), ('R', -1)):
        p = rack_arm(p, sd, bar, gx, [sx * pole[0], pole[1], pole[2]])
    return dict(p, BBx=bar[0], BBy=bar[1], BBz=bar[2])


FQ_TOP = (4.0, 0.0, 0.0)
FQ_LOW = (150.0, 15.0, 0.12)
FQ_KX = 0.65                           # Knie über den Pol nach außen
FQ_PLATE = (0.225, 0.06, '#24272F')     # 20-kg-Bumper


def fq_pose(knee, lean, hy):
    return fq_rack(bx_body(knee, lean, hy, FQ_KX, x=SQ_FEET['x'], out=SQ_FEET['out']))


def fq_poses():
    T, B = fq_pose(*FQ_TOP), fq_pose(*FQ_LOW)
    keys = [(0, 'T', T)]
    for f in range(6, 48, 6):
        s = 0.5 - 0.5 * math.cos(math.pi * f / 48)
        keys.append((f, 'D%d' % f, fq_pose(*[FQ_TOP[i] + (FQ_LOW[i] - FQ_TOP[i]) * s for i in range(3)])))
    keys += [(48, 'B', B), (53, 'B1', B)]
    for f in range(59, 86, 6):
        s = 0.5 - 0.5 * math.cos(math.pi * (f - 53) / 33)
        keys.append((f, 'U%d' % f, fq_pose(*[FQ_LOW[i] + (FQ_TOP[i] - FQ_LOW[i]) * s for i in range(3)])))
    keys.append((86, 'T1', T))
    return timed(keys, 96)


_FQ, _FQ_KEYS = fq_poses()
mv('ex-front-squat-clean-grip', _FQ,
   ('Langhantel 2 × 20 kg (Bumper) im Power Rack (Haken 135 cm), ausgehakt auf den vorderen Deltamuskeln am Hals '
    '(147 cm); Clean-Griff 55 cm, die Stange liegt auf den Fingern, Handflächen offen; Ellbogen hoch, Oberarme '
    'waagrecht; Fersen 40 cm, Fußspitzen 15° außen.',
    {'D24': 'Absenken zwischen die Beine: Knie vor und außen, Becken leicht zurück, Rumpf fast aufrecht.',
     'B': 'Unten: Knie 150°, Oberschenkel auf den Waden, Knie 23 cm vor und 4 cm außen, Rumpf 15° vor, Hüftgelenk 22 cm; Stange 73 cm.',
     'B1': 'Umkehr: die Ellbogen drücken nach oben.',
     'U71': 'Aufrichten.'},
    'Ellbogen hoch, Fersen am Boden, Stange am Hals.',
    'Ellbogen sinken; Rücken rundet.'),
   seq_of(_FQ_KEYS),
   SB_CAM,
   props=_GR.langhantel('BB', scheibe=FQ_PLATE) + _GR.rack(0.0, -0.55, haken=1.35, ablage=0.60),
   soll={'B': {'knieR': (150, 2), 'rumpf': (15, 2)}, 'T': {'knieR': (4, 2)}})


# ---------- #2336 Frontkniebeuge mit zwei Kettlebells ----------
# Zwei Kettlebells 16 kg stehen 30 cm vor den Sprunggelenken (14 cm vor den Fußspitzen), 30 cm auseinander. Fersen
# 45 cm, Fußspitzen 20° außen. Umsetzen vom Boden ins Rack (1,6 s, einmal zu Satzbeginn), dann im Rack zwischen die
# Beine bis Knie 140° (Rumpf 15° vor, Knie über den Pol nach außen), 0,8 s halten, aufstehen.
KF_X, KF_OUT = 0.225, 20.0
KF_GX, KF_Y = 0.15, 0.30
KF_LOW = (140.0, 15.0, 0.12)


def kf_body(knee, lean, hy, kx=0.65, heel=0.0):
    return bx_body(knee, lean, hy, kx, heel=heel, x=KF_X, out=KF_OUT)


def kf_both(p, fn, *a, **kw):
    for sd in 'LR':
        p = fn(p, sd, *a, **kw)
    return p


def kf_pose(knee, lean, hy):
    return kf_both(kf_body(knee, lean, hy), OL['kb_rack_arm'])


def kf_props():
    from ablauf_carry import kb_rack_props
    return kb_rack_props('L', OL['KB_YELLOW']) + kb_rack_props('R', OL['KB_YELLOW'])


def kf_poses():
    st = lambda kn, ln, heel=0.0: OL['st_body'](kn, ln, KF_X, KF_OUT, heel=heel)
    S = kf_both(st(60.0, 70.0), OL['kb_floor_arm'], KF_GX, KF_Y)
    L = kf_both(st(45.0, 55.0), OL['kb_hang_arm'], 12.0, KF_GX)
    H = kf_both(st(18.0, 22.0), OL['kb_hang_arm'], 8.0, KF_GX)
    P = kf_both(st(8.0, 6.0, heel=0.03), OL['kb_pull_arm'], 0.32, fwd=0.14, gx=0.14)
    T = kf_pose(4.0, 0.0, 0.0)
    keys = [(0, 'S', S), (7, 'L', L), (15, 'H', H), (22, 'P', P), (30, 'R', T)]
    for f in range(44, 86, 6):
        s = 0.5 - 0.5 * math.cos(math.pi * (f - 38) / 48)
        keys.append((f, 'D%d' % f, kf_pose(*[KF_LOW[i] * s for i in range(3)])))
    B = kf_pose(*KF_LOW)
    keys += [(86, 'B', B), (105, 'B1', B)]
    for f in range(110, 134, 5):
        s = 0.5 - 0.5 * math.cos(math.pi * (f - 105) / 29)
        keys.append((f, 'U%d' % f, kf_pose(*[KF_LOW[i] * (1 - s) for i in range(3)])))
    keys.append((134, 'T1', T))
    return timed(keys, 144)


_KF, _KF_KEYS = kf_poses()
mv('ex-front-squats-with-two-kettlebells', _KF,
   ('Zwei Kettlebells 16 kg stehen 30 cm vor den Sprunggelenken, 30 cm auseinander; Fersen 45 cm, Fußspitzen 20° '
    'außen; Hüfte gebeugt (Knie 60°, Rumpf 70° vor), Hände an den Henkeln.',
    {'P': 'Umsetzen (einmal zu Satzbeginn): Hüfte und Knie strecken, Ellbogen ziehen hoch, die Kugeln bleiben dicht '
          'am Körper.',
     'R': 'Rack: Kugeln außen an Unterarm und Brust, Hände vor dem Schlüsselbein 140 cm, 15 cm auseinander, Ellbogen '
          'am Rumpf.',
     'B': 'Unten (0,8 s still): Knie 140°, Knie 25 cm vor und 6 cm außen, Rumpf 15° vor, Hüftgelenk 30 cm, Hände '
          '75 cm.',
     'U115': 'Aufstehen über die Fersen.'},
    'Rack-Position, Blick geradeaus.',
    'Kettlebells rutschen von den Unterarmen; Ellbogen spreizen weit ab.'),
   seq_of(_KF_KEYS),
   {'cam': [-1.9, -3.0, 0.90], 'target': [0.0, -0.05, 0.75], 'lens': 30},
   props=kf_props(),
   soll={'B': {'knieR': (140, 2), 'rumpf': (15, 2)}, 'R': {'knieR': (4, 2)}})


# ---------- #2337 Front Kniebeuge bis zur Waagrechten ----------
# Wie #2335 (Frontgriff, Ellbogen hoch), Absenken bis Knie 115°, Rumpf 18° vor; Becken 18 cm hinter die Sprunggelenke,
# damit die Stange über der Fußmitte bleibt.
FS_LOW = (115.0, 18.0, 0.18)
FS_KX = 0.4


def fs_pose(knee, lean, hy):
    return fq_rack(bx_body(knee, lean, hy, FS_KX, x=SQ_FEET['x'], out=SQ_FEET['out']))


def fs_poses():
    T, B = fs_pose(*FQ_TOP), fs_pose(*FS_LOW)
    keys = [(0, 'T', T)]
    for f in range(6, 43, 6):
        s = 0.5 - 0.5 * math.cos(math.pi * f / 43)
        keys.append((f, 'D%d' % f, fs_pose(*[FQ_TOP[i] + (FS_LOW[i] - FQ_TOP[i]) * s for i in range(3)])))
    keys += [(43, 'B', B), (48, 'B1', B)]
    for f in range(54, 82, 6):
        s = 0.5 - 0.5 * math.cos(math.pi * (f - 48) / 34)
        keys.append((f, 'U%d' % f, fs_pose(*[FS_LOW[i] + (FQ_TOP[i] - FS_LOW[i]) * s for i in range(3)])))
    keys.append((82, 'T1', T))
    return timed(keys, 91)


_FS, _FS_KEYS = fs_poses()
mv('ex-front-squats', _FS,
   ('Langhantel 2 × 20 kg aus dem Power Rack (Haken 135 cm), im Frontgriff auf den vorderen Deltamuskeln (147 cm), '
    'Hände 55 cm, Ellbogen hoch, Oberarme waagrecht; Fersen 40 cm, Fußspitzen 15° außen.',
    {'D24': 'Absenken: Becken nach hinten, Knie vor und leicht außen.',
     'B': 'Oberschenkel waagrecht: Knie 115°, Hüfte 99°, Rumpf 18° vor, Hüftgelenk 48 cm, Knie 22 cm vor; Stange 98 cm '
          'über der Fußmitte.',
     'U66': 'Aufrichten über die ganze Sohle.'},
    'Ellbogen auf Schulterhöhe, Fersen.',
    'Ellbogen fallen; Rundrücken.'),
   seq_of(_FS_KEYS),
   SB_CAM,
   props=_GR.langhantel('BB', scheibe=SQ_PLATE) + _GR.rack(0.0, -0.55, haken=1.35, ablage=0.60),
   soll={'B': {'knieR': (115, 2), 'rumpf': (18, 2)}, 'T': {'knieR': (4, 2)}})


# ---------- #2338 Frontkniebeuge ----------
# Frontgriff (Hände 55 cm, Stange auf den Fingern, Handgelenke gestreckt, Ellbogen vorn), Fersen 40 cm. Absenken bis
# Knie 130°, Rumpf 0 → 20° vor; das Becken geht 20 cm hinter die Sprunggelenke, damit die Stange über der Fußmitte
# bleibt.
FX_LOW = (130.0, 20.0, 0.205)
FX_KX = 0.45


def fx_pose(knee, lean, hy):
    return fq_rack(bx_body(knee, lean, hy, FX_KX, x=SQ_FEET['x'], out=SQ_FEET['out']))


def fx_poses():
    T, B = fx_pose(*FQ_TOP), fx_pose(*FX_LOW)
    keys = [(0, 'T', T)]
    for f in range(6, 48, 6):
        s = 0.5 - 0.5 * math.cos(math.pi * f / 48)
        keys.append((f, 'D%d' % f, fx_pose(*[FQ_TOP[i] + (FX_LOW[i] - FQ_TOP[i]) * s for i in range(3)])))
    keys += [(48, 'B', B), (53, 'B1', B)]
    for f in range(59, 86, 6):
        s = 0.5 - 0.5 * math.cos(math.pi * (f - 53) / 33)
        keys.append((f, 'U%d' % f, fx_pose(*[FX_LOW[i] + (FQ_TOP[i] - FX_LOW[i]) * s for i in range(3)])))
    keys.append((86, 'T1', T))
    return timed(keys, 96)


_FX, _FX_KEYS = fx_poses()
mv('ex-frontsq', _FX,
   ('Langhantel 2 × 20 kg aus dem Power Rack (Haken 135 cm) auf den vorderen Deltamuskeln am Hals (147 cm), senkrecht '
    'über der Fußmitte; Hände 55 cm, Stange auf den Fingern, Handgelenke gestreckt; Oberarme waagrecht, Ellbogen '
    '137° gebeugt, 140 cm hoch; Fersen 40 cm, Fußspitzen 15° außen; Rumpf senkrecht.',
    {'D24': 'Absenken: Knie vor und außen, Becken nach hinten, Rumpf neigt sich.',
     'B': 'Unten: Knie 130°, Hüfte 120°, Rumpf 20° vor, Hüftgelenk 34 cm und 20 cm hinter den Sprunggelenken, Knie '
          '18 cm vor; Stange 84 cm über der Fußmitte, Oberarme waagrecht.',
     'U71': 'Aufrichten: Ellbogen führen nach oben, Brust hoch.'},
    'Stange auf den Schultern, Oberarme waagrecht, Fersen.',
    'Ellbogen sinken (Stange rollt nach vorn); Rumpf kippt über 25°; Stange in den Händen getragen.'),
   seq_of(_FX_KEYS),
   SB_CAM,
   props=_GR.langhantel('BB', scheibe=SQ_PLATE) + _GR.rack(0.0, -0.55, haken=1.35, ablage=0.60),
   soll={'B': {'knieR': (130, 2), 'rumpf': (20, 2)}, 'T': {'knieR': (4, 2)}})


# ---------- #2339 Goblet-Kniebeuge ----------
# Kurzhantel 20 kg (38 cm) senkrecht am Brustbein, oberer Kopf 135 cm, Handflächen darunter; Fersen 45 cm, Fußspitzen
# 20° außen. Absenken zwischen die Beine bis Knie 145°, Rumpf 15° vor; die Ellbogen wandern an die Innenseite der Knie
# und schieben sie unten je 3 cm nach außen (0,6 s), aufstehen.
GB_DB = (0.38, 0.11, 0.065)    # 20 kg: Länge, Kopf, Kopf-Radius
GB_X, GB_OUT = 0.225, 20.0


def gb_body(knee, lean, hy, kx=0.65):
    return bx_body(knee, lean, hy, kx, x=GB_X, out=GB_OUT)


def gb_db(p, fwd=0.135, up=-0.27, t=0.0, push=0.0):
    """Hantel senkrecht am Brustbein: Pose-Punkt DB (Griffmitte), Handflächen unter dem oberen Kopf. t (0–1) dreht die
    Ellbogen von unten zu den Knien (Innenseite, 6 cm neben der Kniemitte); push schiebt die Knie nach außen."""
    from ablauf_lib import hand_to
    from lib import at, chest_frame
    fr = chest_frame(p, ROOT0)
    c = at(fr, fwd, up, 0.0)
    q = dict(p, DBx=c[0], DBy=c[1], DBz=c[2])
    z = c[2] + GB_DB[0] / 2 - GB_DB[1] - 0.035
    f = fk(q, ROOT0)
    for sd, sx in (('L', 1), ('R', -1)):
        S = joint(q, 'upperarm' + sd)
        K = f['shin' + sd][0]
        k = [K[0] - sx * 0.06, K[1], K[2] + 0.04]
        d = [k[i] - S[i] for i in range(3)]
        n = math.sqrt(sum(v * v for v in d))
        pole = [(1 - t) * v0 + t * v1 / n for v0, v1 in zip([0.0, -1.0, -1.0], d)]
        q = hand_to(q, sd, [c[0] + sx * 0.04, c[1] + 0.01, z], pole, hand=[-sx * 0.3, -0.2, 0.9])
    return q


GB_LOW = (145.0, 15.0, 0.12)
GB_KX, GB_PUSH = 0.65, 0.76


def gb_pose(knee, lean, hy, t=0.0, kx=GB_KX):
    return gb_db(gb_body(knee, lean, hy, kx), t=t)


def gb_props():
    a, h, r = GB_DB[0] / 2, GB_DB[1], GB_DB[2]

    def at(d):
        return {'at': 'p:DB', 'off': [0.0, 0.0, d]}
    return [_GR.rohr(at(-a + h), at(a - h), 0.0165, '#8A8F99', 1.0), _GR.rohr(at(-a), at(-a + h), r, '#24272F'),
            _GR.rohr(at(a - h), at(a), r, '#24272F')]


def gb_poses():
    T = gb_pose(*FQ_TOP)
    keys = [(0, 'T', T)]
    for f in range(6, 48, 6):
        s = 0.5 - 0.5 * math.cos(math.pi * f / 48)
        keys.append((f, 'D%d' % f, gb_pose(*[GB_LOW[i] * s for i in range(3)], t=s * s)))
    keys += [(48, 'B', gb_pose(*GB_LOW, t=1.0)), (55, 'P', gb_pose(*GB_LOW, t=1.0, kx=GB_PUSH)),
             (62, 'P1', gb_pose(*GB_LOW, t=1.0, kx=GB_PUSH))]
    for f in range(67, 86, 5):
        s = 0.5 - 0.5 * math.cos(math.pi * (f - 62) / 24)
        keys.append((f, 'U%d' % f, gb_pose(*[GB_LOW[i] * (1 - s) for i in range(3)], t=(1 - s) ** 2,
                                          kx=GB_PUSH + (GB_KX - GB_PUSH) * s)))
    keys.append((86, 'T1', T))
    return timed(keys, 96)


_GB, _GB_KEYS = gb_poses()
mv('ex-goblet', _GB,
   ('Kurzhantel 20 kg senkrecht am Brustbein, oberer Kopf 135 cm, Handflächen unter dem oberen Kopf; Ellbogen unten '
    'vorn (128 cm, 43 cm auseinander); Fersen 45 cm, Fußspitzen 20° außen.',
    {'D24': 'Absenken zwischen die Beine, die Ellbogen wandern zu den Knien.',
     'B': 'Unten: Knie 145°, Rumpf 15° vor, Hüftgelenk 25 cm, 13 cm hinter den Sprunggelenken; Knie 25 cm vor; '
          'Hantelkopf 62 cm; Ellbogen innen an den Knien.',
     'P': 'Die Ellbogen schieben die Knie je 3 cm nach außen (0,6 s).',
     'U72': 'Aufstehen.'},
    'Hantel an der Brust, Fersen.',
    'Hantel weg von der Brust; Rundrücken.'),
   seq_of(_GB_KEYS),
   {'cam': [-1.8, -2.8, 0.80], 'target': [0.0, 0.0, 0.70], 'lens': 32},
   props=gb_props(),
   soll={'B': {'knieR': (145, 2), 'rumpf': (15, 2)}, 'T': {'knieR': (4, 2)}})


# ---------- #2340 Hack Squat (Hackenschmidt-Maschine) ----------
# Rücken am Schlittenpolster, 45° zurück wie die Schiene, Schultern unter den Polstern, Hände an den Seitengriffen;
# Füße fest auf der 20° geneigten Platte (Fersen 40 cm, Fußspitzen 15° außen). Oben liegen die Beine in Flucht des
# Rumpfs (Knie 5°). Der Schlitten gleitet 31 cm die Schiene hinab (je 22 cm tiefer und nach vorn), bis die Knie 100°
# gebeugt sind; die Hüfte beugt dabei 51°.
from ablauf_lib import ankle_to, body, dir_to, hand_to
HM_H0 = (0.0, 0.92)            # Hüftgelenke oben (y, z)
HM_X, HM_OUT = 0.20, 15.0
HM_PLATE = 20.0
HM_LEAN = -48.0
_C = math.sqrt(0.5)
HM_U = (-_C, -_C)              # Schiene: nach vorn unten (Welt-y, z)


def hm_foot(sx):
    a = math.radians(HM_PLATE - math.degrees(math.atan(0.15)))
    o = math.radians(HM_OUT)
    return [sx * math.sin(o) * math.cos(a), -math.cos(o) * math.cos(a), math.sin(a)]


def hm_ankles():
    """Sprunggelenke oben: Bein in Flucht des Rumpfs (Hüfte 0°), Knie 5°."""
    p = body((0.0, HM_H0[0], HM_H0[1]), HM_LEAN, head=-30)
    T_, S_ = 0.45, 0.402
    dist = math.sqrt(T_ * T_ + S_ * S_ + 2 * T_ * S_ * math.cos(math.radians(5.0)))
    out = {}
    for sd, sx in (('L', 1), ('R', -1)):
        h = joint(p, 'thigh' + sd)
        dp = math.sqrt(dist ** 2 - (sx * HM_X - h[0]) ** 2)
        out[sd] = [sx * HM_X, h[1] + dp * HM_U[0], h[2] + dp * HM_U[1]]
    return out


HM_ANK = hm_ankles()


def hm_pose(s):
    """Schlitten s m die Schiene hinab; Füße fest auf der Platte, Hände an den Griffen."""
    hy, hz = HM_H0[0] + s * HM_U[0], HM_H0[1] + s * HM_U[1]
    p = body((0.0, hy, hz), HM_LEAN, head=-30)
    for sd, sx in (('L', 1), ('R', -1)):
        fd = hm_foot(sx)
        p = ankle_to(p, sd, HM_ANK[sd], pole=(sx * 0.3, -_C, _C), foot=fd)
        p['foot' + sd] = dir_to('foot' + sd, fd)
    return hm_grip(dict(p, SLEDx=0.0, SLEDy=hy, SLEDz=hz), (hy, hz))


def hm_grip(p, sled):
    y, z = sled
    for sd, sx in (('L', 1), ('R', -1)):
        g = [sx * 0.30, y + _C * 0.52 + _C * -0.02, z + _C * 0.52 - _C * -0.02]
        p = hand_to(p, sd, g, (sx * 0.6, 0.6, -0.3), hand=[0.0, -_C, _C])
    return p


HM_TOP, HM_LOW = 0.002, 0.31


def hm_props():
    """Hackenschmidt-Maschine (Gerät #1893): Schlitten am Pose-Punkt SLED (Hüftgelenke) mit Rückenpolster,
    Schulterpolstern, Griffen, Gleitschuhen und Scheibenhörnern (je 2 × 20 kg); Schienen 45°, Fußplatte 20°."""
    t, n = (_C, _C), (_C, -_C)

    def rel(a, b, x=0.0):
        return {'at': 'p:SLED', 'off': [x, t[0] * a + n[0] * b, t[1] * a + n[1] * b]}
    out = [{'t': 'box', 'loc': [0.0, t[0] * 0.35 + n[0] * 0.14, t[1] * 0.35 + n[1] * 0.14], 'scale': [0.175, 0.03, 0.45],
            'rot': -45, 'color': _GR.POLSTER, 'pt': 'SLED'}]
    for x in (-0.11, 0.11):
        out.append(_GR.rohr(rel(0.62, 0.06, x), rel(0.62, -0.10, x), 0.06, _GR.POLSTER))
        out.append(_GR.rohr(rel(0.62, 0.12, x), rel(0.62, 0.06, x), 0.03))
    for x in (-0.30, 0.30):
        out.append(_GR.rohr(rel(0.52, -0.06, x), rel(0.52, 0.17, x), 0.016, '#2A2E37'))
        out.append(_GR.rohr(rel(0.52, 0.17, x), rel(0.52, 0.17, x * 0.55), 0.016, '#2A2E37'))
    out.append(_GR.rohr(rel(0.52, 0.05, -0.30), rel(0.46, 0.09, -0.36), 0.008, '#C03030'))      # Sicherungshebel
    for x in (-0.20, 0.20):
        out.append(_GR.rohr(rel(-0.05, 0.20, x), rel(0.85, 0.20, x), 0.03, _GR.METALL, 0.6))
        out.append(_GR.rohr(rel(0.30, 0.17, x), rel(0.30, 0.24, x), 0.03))
    for sx in (-1, 1):                                                                          # Scheibenhörner
        out.append(_GR.rohr(rel(0.0, 0.30, sx * 0.20), rel(0.0, 0.30, sx * 0.48), 0.025, _GR.METALL, 0.7))
        for k in range(2):
            out.append(_GR.rohr(rel(0.0, 0.30, sx * (0.27 + 0.06 * k)), rel(0.0, 0.30, sx * (0.32 + 0.06 * k)),
                                0.225, '#24272F'))
    hy, hz = HM_H0
    for x in (-0.20, 0.20):                                                                     # Schienen 160 cm
        a = [x, hy + t[0] * -0.75 + n[0] * 0.26, hz + t[1] * -0.75 + n[1] * 0.26]
        b = [x, a[1] + t[0] * 1.60, a[2] + t[1] * 1.60]
        out.append(_GR.rohr(a, b, 0.03, _GR.METALL, 0.7))
        out.append(_GR.rohr(a, [x, a[1], 0.03], 0.035))
        out.append(_GR.rohr(b, [x, b[1], 0.03], 0.04))
    A = HM_ANK['R']
    pa = math.radians(HM_PLATE)
    d, nn = (-math.cos(pa), math.sin(pa)), (math.sin(pa), math.cos(pa))      # längs nach vorn oben, Normale
    c = [0.0, A[1] + d[0] * 0.06 - nn[0] * 0.095, A[2] + d[1] * 0.06 - nn[1] * 0.095]
    out.append({'t': 'box', 'loc': c, 'scale': [0.35, 0.30, 0.02], 'rot': -HM_PLATE, 'color': '#3A3F4A'})
    lo = c[2] - 0.30 * math.sin(pa) - 0.03
    out.append(_GR.quader(-0.35, 0.35, c[1] - 0.28, c[1] + 0.28, 0.0, max(lo, 0.05), _GR.SCHWARZ))
    out.append(_GR.rohr([0.0, c[1], 0.03], [0.0, a[1], 0.03], 0.04))
    return out


def hm_poses():
    keys = []
    for f in range(0, 48, 4):
        s = 0.5 - 0.5 * math.cos(math.pi * f / 48)
        keys.append((f, 'T' if f == 0 else 'D%d' % f, hm_pose(HM_TOP + (HM_LOW - HM_TOP) * s)))
    B = hm_pose(HM_LOW)
    keys += [(48, 'B', B), (53, 'B1', B)]
    for f in range(57, 86, 4):
        s = 0.5 - 0.5 * math.cos(math.pi * (f - 53) / 33)
        keys.append((f, 'U%d' % f, hm_pose(HM_LOW + (HM_TOP - HM_LOW) * s)))
    keys.append((86, 'T1', keys[0][2]))
    return timed(keys, 96)


_HM, _HM_KEYS = hm_poses()
mv('ex-hacksquat', _HM,
   ('Hackenschmidt-Maschine, je 2 × 20 kg auf den Hörnern: Rücken flach am Polster, 45° zurück wie die Schiene, '
    'Schultern unter den Polstern, Hände an den Seitengriffen (Sicherung gelöst); Füße in der Plattenmitte (Platte '
    '20° geneigt), Fersen 40 cm, Fußspitzen 15° außen; Beine in Flucht des Rumpfs, Knie 5°.',
    {'D24': 'Absenken: der Schlitten gleitet die Schiene hinab, die Knie wandern nach vorn.',
     'B': 'Unten: Schlitten 31 cm tiefer auf der Schiene (je 22 cm tiefer und nach vorn), Knie 100°, Hüfte 51°.',
     'U69': 'Hochdrücken über Ferse und Fußmitte.'},
    'Rücken und Kopf am Polster, Füße auf der Platte, Hände an den Griffen.',
    'Gesäß hebt vom Polster; Knie durchgestreckt; Fersen heben.'),
   seq_of(_HM_KEYS),
   {'cam': [-2.5, -2.5, 1.40], 'target': [0.0, -0.10, 0.75], 'lens': 30},
   props=hm_props(), ground='none',
   soll={'B': {'knieR': (100, 2), 'rumpf': (-45, 2)}, 'T': {'knieR': (5, 2)}})


# ---------- #2341 Hindu-Kniebeugen ----------
# Fersen 40 cm, Fußspitzen 10° außen; Arme gestreckt 20° hinter dem Körper. Absenken auf die Ballen (Fersen 8 cm hoch)
# bis Knie 150°, Rumpf 10° vor, Gesäß über den Fersen; die Fäuste streifen außen an den Fersen vorbei, so tief die
# gestreckten Arme reichen. Aufstehen, Arme schwingen gestreckt nach vorn bis fast waagrecht, ziehen gebeugt an die
# Rippen und gehen gestreckt zurück nach hinten (2,4 s, fließend).
HD_LOW = (150.0, 10.0, 0.05)
HD_HEEL = 0.08


def hd_arm(p, side, phi, out=8.0, bend=None):
    """Arm gestreckt, phi Grad vor der Senkrechten nach unten (negativ = hinten, 90 = waagrecht vor), out° seitlich."""
    from ablauf_carry import arm_exact, _arm_len
    sx = 1 if side == 'L' else -1
    S = joint(p, 'upperarm' + side)
    L = _arm_len(side) - 1e-4
    a, o = math.radians(phi), math.radians(out)
    d = [sx * math.sin(o), -math.sin(a) * math.cos(o), -math.cos(a) * math.cos(o)]
    return arm_exact(p, side, [S[i] + L * d[i] for i in range(3)], [sx * 0.3, 0.6 if phi < 45 else 0.2, -0.4 if phi < 45 else -1.0])


def hd_heel_hand(p, side):
    """Fingerknöchel außen neben der Ferse, so tief der gestreckte Arm reicht."""
    from ablauf_carry import arm_exact, _arm_len
    sx = 1 if side == 'L' else -1
    S = joint(p, 'upperarm' + side)
    L = _arm_len(side) - 1e-3
    f = fk(p, ROOT0)
    hz = f['foot' + side][0]
    x, y = sx * 0.28, hz[1] + 0.06
    z = S[2] - math.sqrt(max(L * L - (x - S[0]) ** 2 - (y - S[1]) ** 2, 0.0))
    return arm_exact(p, side, [x, y, z], [sx * 0.3, 1.0, 0.0])


def hd_ribs(p, side):
    """Hand an den Rippen, Ellbogen hinter dem Körper."""
    from ablauf_carry import arm_exact
    sx = 1 if side == 'L' else -1
    S = joint(p, 'upperarm' + side)
    return arm_exact(p, side, [S[0] + sx * 0.02, S[1] - 0.06, S[2] - 0.28], [sx * 0.2, 1.0, -0.2])


def hd_both(p, fn, *a):
    for sd in 'LR':
        p = fn(p, sd, *a)
    return p


HD_TOP = (4.0, 0.0, 0.0)


def hd_body(s):
    return sq_body(*[HD_TOP[i] + (HD_LOW[i] - HD_TOP[i]) * s for i in range(3)], heel=HD_HEEL * s)


def hd_poses():
    T = hd_both(hd_body(0.0), hd_arm, -20.0)
    keys = [(0, 'T', T),
            (6, 'D6', hd_both(hd_body(0.25), hd_arm, -26.0)),
            (12, 'D12', hd_both(hd_body(0.65), hd_arm, -30.0)),
            (18, 'D18', hd_both(hd_body(0.92), hd_heel_hand)),
            (24, 'B', hd_both(hd_body(1.0), hd_heel_hand)),
            (30, 'U30', hd_both(hd_body(0.7), hd_arm, -2.0)),
            (36, 'U36', hd_both(hd_body(0.3), hd_arm, 40.0)),
            (43, 'F', hd_both(hd_body(0.0), hd_arm, 82.0)),
            (49, 'R', hd_both(hd_body(0.0), hd_ribs)),
            (54, 'R2', hd_both(hd_body(0.0), hd_arm, -8.0))]
    return timed(keys, 58)


_HD, _HD_KEYS = hd_poses()
mv('ex-hindu-squats', _HD,
   ('Fersen 40 cm, Fußspitzen 10° außen; Arme gestreckt 20° hinter dem Körper, lockere Fäuste 87 cm hoch.',
    {'D12': 'Absenken auf die Ballen, die Arme pendeln weiter nach hinten unten.',
     'B': 'Unten: Fersen 8 cm hoch, Knie 150°, Rumpf 10° vor, Hüftgelenk 31 cm über den Fersen; Fäuste außen neben den '
          'Fersen 21 cm hoch.',
     'U36': 'Aufstehen, Fersen setzen ab, die Arme schwingen gestreckt nach vorn.',
     'F': 'Arme vorn fast waagrecht, Fäuste 135 cm, 60 cm vor der Brust.',
     'R': 'Arme ziehen gebeugt an die Rippen zurück, Ellbogen hinter dem Körper; dann gestreckt nach hinten.'},
    'Rumpf aufrecht, Blick geradeaus.',
    'Rumpf kippt vor; Fersen bleiben unten am Boden.'),
   seq_of(_HD_KEYS),
   {'cam': [-3.3, -0.9, 0.90], 'target': [0.0, -0.05, 0.75], 'lens': 36},
   soll={'B': {'knieR': (150, 2), 'rumpf': (10, 2)}, 'T': {'knieR': (4, 2)}})


# ---------- #2342 Isometrische Kniebeuge bis zur Erschöpfung ----------
# Fersen 40 cm, Fußspitzen 15° außen, Arme vor der Brust verschränkt. In 1,2 s auf Knie 100°, Rumpf 30° vor (Becken
# 13 cm hinter den Sprunggelenken: Schwerpunkt über der Fußmitte), halten bis 5,0 s; ab 3,5 s zittern die
# Oberschenkel (Knie 100 ± 1°, Becken ± 0,5 cm); aufstehen in 1,0 s.
def iso_arms(p):
    """Arme vor der Brust verschränkt: Unterarme waagrecht, Hände an den Oberarmen der Gegenseite."""
    from ablauf_lib import hand_body
    for sd in 'LR':
        p = hand_body(p, sd, (0.20, -0.17, -0.12), (0.2, -0.6, 1.0), hand=(0.0, 0.0, -1.0))
    return p


IS_TOP, IS_LOW = (4.0, 0.0, 0.0), (100.0, 30.0, 0.13)


def is_pose(s, dk=0.0):
    k = [IS_TOP[i] + (IS_LOW[i] - IS_TOP[i]) * s for i in range(3)]
    return iso_arms(sq_body(k[0] + dk, k[1], k[2]))


def is_poses():
    keys = [(0, 'T', is_pose(0.0))]
    for f in range(6, 29, 6):
        keys.append((f, 'D%d' % f, is_pose(0.5 - 0.5 * math.cos(math.pi * f / 29))))
    H = is_pose(1.0)
    keys += [(29, 'H', H), (84, 'H1', H)]
    for i, f in enumerate(range(86, 120, 2)):
        keys.append((f, 'Z%d' % f, is_pose(1.0, 1.0 if i % 2 == 0 else -1.0)))
    keys.append((120, 'H2', H))
    for f in range(126, 144, 6):
        keys.append((f, 'U%d' % f, is_pose(0.5 + 0.5 * math.cos(math.pi * (f - 120) / 24))))
    return timed(keys, 144)


_IS, _IS_KEYS = is_poses()
mv('ex-isometric-squat-to-failure', _IS,
   ('Fersen 40 cm, Fußspitzen 15° außen, Arme vor der Brust verschränkt (Unterarme waagrecht).',
    {'H': 'Halten: Knie 100°, Hüfte 93°, Rumpf 30° vor, Hüftgelenk 60 cm und 14 cm hinter den Sprunggelenken, Knie '
          '23 cm vor; keine Bewegung.',
     'Z86': 'Ab 3,5 s zittern die Oberschenkel (Knie 100 ± 1°).',
     'U126': 'Aufstehen.'},
    'Alles während des Haltens.',
    'Hände auf den Oberschenkeln abstützen; langsam höher rutschen.'),
   seq_of(_IS_KEYS),
   {'cam': [-3.3, -0.9, 0.80], 'target': [0.0, -0.05, 0.70], 'lens': 36},
   soll={'H': {'knieR': (100, 2), 'rumpf': (30, 2)}, 'T': {'knieR': (4, 2)}})


# ---------- #2343 Jefferson-Kniebeuge ----------
# Langhantel 2 × 20 kg längs zwischen den Beinen (von vorn nach hinten), rechte Hand 15 cm vor, linke 15 cm hinter der
# Stangenmitte, Arme gestreckt, Schultern tief gezogen; Fersen 50 cm, Fußspitzen 20° außen. Absenken bis Knie 115°,
# Rumpf 10° vor, Knie nach außen. Mit gestreckten Armen hängt die Stange nur so knapp unter dem Schritt (Netzprüfung:
# oben 5 cm frei, unten berührt sie ihn fast).
JF_X, JF_OUT, JF_KX = 0.25, 20.0, 0.6
JF_HALF = 0.15                  # Hände 15 cm vor bzw. hinter der Stangenmitte
JF_CLAV = 25.0                  # Schultern tief gezogen (Schlüsselbeine gesenkt)


def jf_body(knee, lean, hy):
    return bx_body(knee, lean, hy, JF_KX, x=JF_X, out=JF_OUT)


def jf_bar(p):
    """Stange längs (y) unter der Körpermitte, rechte Hand vorn, linke hinten, Arme gestreckt (der kürzere Arm
    bestimmt die Höhe, der andere beugt minimal)."""
    from ablauf_carry import arm_exact, _arm_len
    from ablauf_lib import turn
    p = turn(turn(p, ['clavL'], JF_CLAV, 'y'), ['clavR'], -JF_CLAV, 'y')
    S = {sd: joint(p, 'upperarm' + sd) for sd in 'LR'}
    yc = (S['L'][1] + S['R'][1]) / 2
    hand = {'R': yc - JF_HALF, 'L': yc + JF_HALF}
    z = max(S[sd][2] - math.sqrt(max((_arm_len(sd) - 1e-4) ** 2 - S[sd][0] ** 2 - (hand[sd] - S[sd][1]) ** 2, 0.0))
            for sd in 'LR')
    for sd, sx in (('L', 1), ('R', -1)):
        p = arm_exact(p, sd, [0.0, hand[sd], z], [sx * 1.0, 0.0, 0.3])
    return dict(p, BBx=0.0, BBy=yc, BBz=z)


JF_TOP, JF_LOW = (4.0, 0.0, 0.0), (115.0, 10.0, 0.06)


def jf_pose(knee, lean, hy):
    return jf_bar(jf_body(knee, lean, hy))


def jf_poses():
    T, B = jf_pose(*JF_TOP), jf_pose(*JF_LOW)
    keys = [(0, 'T', T)]
    for f in range(6, 48, 6):
        s = 0.5 - 0.5 * math.cos(math.pi * f / 48)
        keys.append((f, 'D%d' % f, jf_pose(*[JF_TOP[i] + (JF_LOW[i] - JF_TOP[i]) * s for i in range(3)])))
    keys += [(48, 'B', B), (53, 'B1', B)]
    for f in range(59, 86, 6):
        s = 0.5 - 0.5 * math.cos(math.pi * (f - 53) / 33)
        keys.append((f, 'U%d' % f, jf_pose(*[JF_LOW[i] + (JF_TOP[i] - JF_LOW[i]) * s for i in range(3)])))
    keys.append((86, 'T1', T))
    return timed(keys, 96)


_JF, _JF_KEYS = jf_poses()
mv('ex-jefferson-squats', _JF,
   ('Langhantel 2 × 20 kg (Ø 45 cm) längs zwischen den Füßen; Fersen 50 cm, Fußspitzen 20° außen; rechte Hand 15 cm '
    'vor, linke 15 cm hinter der Stangenmitte (Neutralgriff), Arme gestreckt, Schultern tief gezogen; stehend hängt die '
    'Stange 79 cm hoch, knapp unter dem Schritt; Rumpf senkrecht.',
    {'D24': 'Senkrecht absenken: Knie vor und außen, Becken leicht zurück.',
     'B': 'Unten: Knie 115°, Rumpf 10° vor, Hüftgelenk 50 cm; Stange 36 cm (Scheiben 13 cm über dem Boden).',
     'U71': 'Aufstehen aus den Beinen, Arme bleiben gestreckt.'},
    'Arme gestreckt, Stange waagrecht, Rumpf aufrecht, kein Verdrehen.',
    'Rumpf dreht sich zur Seite; Arme ziehen.'),
   seq_of(_JF_KEYS),
   {'cam': [-2.3, -2.3, 0.80], 'target': [0.0, 0.0, 0.65], 'lens': 32},
   props=_GR.langhantel('BB', achse='y', scheibe=SQ_PLATE),
   soll={'B': {'knieR': (115, 2), 'rumpf': (10, 2)}, 'T': {'knieR': (4, 2)}})


# ---------- #2344 Goblet-Kniebeuge mit Kettlebell ----------
# Kettlebell 16 kg aufrecht an den Hörnern, Kugel am Brustbein; Fersen 45 cm, Fußspitzen 20° außen. Absenken wie die
# Goblet-Kniebeuge #2339 bis Knie 145°, Rumpf 15° vor; die Knie gehen weiter nach außen, die Ellbogen liegen unten innen
# an den Knien (0,4 s).
KG_R = 0.105
KG_FWD, KG_Z = 0.22, 1.35          # Griffmitten vor der Schultermitte, Höhe im Stand (Schultern 143,7)


def kg_goblet(p, t=0.0, half=0.075):
    """Kettlebell aufrecht an den Hörnern vor dem Brustbein (folgt den Schultern); t (0–1) dreht die Ellbogen zu den
    Knien (Innenseite)."""
    from ablauf_lib import hand_to
    sm = [(joint(p, 'upperarmL')[i] + joint(p, 'upperarmR')[i]) / 2 for i in range(3)]
    y, z = sm[1] - KG_FWD, KG_Z + (sm[2] - 1.437)
    f = fk(p, ROOT0)
    for sd, sx in (('L', 1), ('R', -1)):
        S = joint(p, 'upperarm' + sd)
        K = f['shin' + sd][0]
        d = [K[0] - sx * 0.06 - S[0], K[1] - S[1], K[2] + 0.04 - S[2]]
        n = math.sqrt(sum(v * v for v in d))
        pole = [(1 - t) * v0 + t * v1 / n for v0, v1 in zip([sx * 0.5, 0.0, -1.0], d)]
        p = hand_to(p, sd, [sx * half, y, z], pole)
    q = dict(p, KBx=0.0, KBy=y, KBz=z - 0.03 - KG_R + 0.01)
    for sd, sx in (('L', 1), ('R', -1)):
        q.update({'H' + sd + 'x': sx * half, 'H' + sd + 'y': y, 'H' + sd + 'z': z + 0.035,
                  'B' + sd + 'x': sx * half * 0.8, 'B' + sd + 'y': y, 'B' + sd + 'z': z - 0.035})
    return q


KG_LOW = (145.0, 15.0, 0.12)
KG_KX = (0.65, 1.0)


def kg_pose(s, t=None):
    k = [GB_TOP_K[i] + (KG_LOW[i] - GB_TOP_K[i]) * s for i in range(3)]
    return kg_goblet(gb_body(*k, kx=KG_KX[0] + (KG_KX[1] - KG_KX[0]) * s), t=s * s if t is None else t)


GB_TOP_K = (4.0, 0.0, 0.0)


def kg_poses():
    T = kg_pose(0.0)
    keys = [(0, 'T', T)]
    for f in range(6, 48, 6):
        keys.append((f, 'D%d' % f, kg_pose(0.5 - 0.5 * math.cos(math.pi * f / 48))))
    B = kg_pose(1.0)
    keys += [(48, 'B', B), (58, 'B1', B)]
    for f in range(64, 86, 6):
        keys.append((f, 'U%d' % f, kg_pose(0.5 + 0.5 * math.cos(math.pi * (f - 58) / 28))))
    keys.append((86, 'T1', T))
    return timed(keys, 96)


_KG, _KG_KEYS = kg_poses()
mv('ex-kb-goblet', _KG,
   ('Kettlebell 16 kg aufrecht (Kugel unten), beide Hände an den Hörnern, Kugel am Brustbein, Henkel 141 cm; Ellbogen '
    'unten; Fersen 45 cm, Fußspitzen 20° außen.',
    {'D24': 'Absenken zwischen die Beine, die Knie gehen nach außen.',
     'B': 'Unten (0,4 s): Knie 145°, Rumpf 15° vor, Hüftgelenk 25 cm; Henkel 71 cm; Ellbogen innen an den Knien.',
     'U70': 'Aufstehen.'},
    'Kettlebell an der Brust, Fersen.',
    'Kettlebell schaukelt.'),
   seq_of(_KG_KEYS),
   {'cam': [-1.8, -2.8, 0.80], 'target': [0.0, 0.0, 0.70], 'lens': 32},
   props=LU.horns_props(KG_R, OL['KB_YELLOW']),
   soll={'B': {'knieR': (145, 2), 'rumpf': (15, 2)}, 'T': {'knieR': (4, 2)}})


# ---------- #2345 Kettlebell-Thruster ----------
# Zwei Kettlebells 16 kg im Rack (Hände 140 cm), Fersen 45 cm, Fußspitzen 20° außen. Absenken in 1,4 s bis Knie 135°,
# Rumpf 15° vor; explosiv aufstehen (0,7 s), ab Händen 130 cm strecken die Arme: beide Kettlebells senkrecht über die
# Schultern (Hände 204 cm, 30 cm auseinander, Kugeln hinten auf den Unterarmen); zurück ins Rack, die Knie fangen ab.
KT_LOW = (135.0, 15.0, 0.12)


def kt_body(s, knee=None):
    k = [FQ_TOP[i] + (KT_LOW[i] - FQ_TOP[i]) * s for i in range(3)]
    if knee is not None:
        k = [knee, 0.0, 0.0]
    return kf_body(*k)


def kt_up(p, up):
    return kf_both(p, OL['kb_up_arm'], up, out=-0.015)


def kt_poses():
    rack = lambda b: kf_both(b, OL['kb_rack_arm'])
    T = rack(kt_body(0.0))
    keys = [(0, 'T', T)]
    for f in range(6, 34, 6):
        keys.append((f, 'D%d' % f, rack(kt_body(0.5 - 0.5 * math.cos(math.pi * f / 34)))))
    keys.append((34, 'B', rack(kt_body(1.0))))
    for f, sv in ((38, 0.75), (42, 0.42), (46, 0.15)):
        keys.append((f, 'U%d' % f, rack(kt_body(sv))))
    M1 = kt_up(kt_body(0.0), 0.15)
    X = lerp_pose(rack(kt_body(0.0)), M1, 0.5)                    # Kugel dreht außen um den Unterarm
    for sd, sx in (('L', 1), ('R', -1)):
        X['KB%sx' % sd] += sx * 0.08
    keys += [(50, 'X', X), (53, 'M1', M1), (57, 'M2', kt_up(kt_body(0.0), 0.42)), (62, 'O', kt_up(kt_body(0.0), 0.70)),
             (68, 'N2', kt_up(kt_body(0.0), 0.42)), (72, 'N1', kt_up(kt_body(0.0, 15.0), 0.15))]
    X2 = lerp_pose(rack(kt_body(0.0, 20.0)), kt_up(kt_body(0.0, 20.0), 0.15), 0.5)
    for sd, sx in (('L', 1), ('R', -1)):
        X2['KB%sx' % sd] += sx * 0.08
    keys += [(75, 'X2', X2), (78, 'C', rack(kt_body(0.0, 25.0))), (82, 'C1', rack(kt_body(0.0, 10.0)))]
    return timed(keys, 86)


_KT, _KT_KEYS = kt_poses()
mv('ex-kettlebell-thruster', _KT,
   ('Zwei Kettlebells 16 kg im Rack: Kugeln außen an Unterarm und Brust, Hände vor dem Schlüsselbein 140 cm, Ellbogen am '
    'Rumpf; Fersen 45 cm, Fußspitzen 20° außen.',
    {'B': 'Unten: Knie 135°, Rumpf 15° vor, Hüftgelenk 35 cm; Hände 80 cm.',
     'U42': 'Explosiv aufstehen.',
     'X': 'Ab Händen 130 cm strecken die Arme, die Kugeln drehen außen um die Unterarme.',
     'O': 'Oben: Arme gestreckt, Hände 204 cm, 30 cm auseinander, Handflächen nach vorn, Kugeln hinten an den '
          'Unterarmen.',
     'C': 'Zurück ins Rack, die Knie fangen ab (25°).'},
    'Fersen, Kettlebells drehen nicht um den Unterarm.',
    'Hohlkreuz oben; Pause zwischen Aufstehen und Drücken.'),
   seq_of(_KT_KEYS),
   {'cam': [-2.4, -3.6, 1.20], 'target': [0.0, 0.0, 1.00], 'lens': 30},
   props=kf_props(),
   soll={'B': {'knieR': (135, 2), 'rumpf': (15, 2)}, 'O': {'griffR': (None, None, 204)}})


# ---------- #2346 Turkish Get-up (Kniebeuge-Variante) ----------
# Wie #2072 bis zum Halbkniestand (LU._TG: Rückenlage, Unterarm, Hand, Brücke, Knie); dann schwingt das linke Bein nach
# vorn neben das rechte (Fersen 40 cm) in die tiefe Hocke (Knie 128°, Rumpf 20° vor, Hüftgelenk 40 cm) und die Figur
# steht auf; die Kettlebell bleibt senkrecht über der rechten Schulter. Aufstehen 5,0 s, zurück 1,0 s (gerafft).
TS_LOW = (128.0, 20.0, 0.15)


def ts_squat(knee, lean, hy, arm_l=(0.12, 0.0, -1.0)):
    """Kniebeuge-Stand mit dem rechten Sprunggelenk am Platz des Get-ups, rechter Arm senkrecht, Kettlebell oben."""
    p = sq_body(knee, lean, hy)
    p = dict(p, dx=p['dx'] + LU.TG_FOOT_R[0] + SQ_FEET['x'], dy=p['dy'] + LU.TG_FOOT_R[1])
    for b in ('upperarmL', 'forearmL', 'handL'):
        p[b] = dir_to(b, list(arm_l))
    return LU.tg_kb(LU.tg_arm_up(p))


def ts_poses():
    P = dict(LU._TG)
    Q = ts_squat(*TS_LOW, arm_l=(0.10, -0.5, -0.85))
    S = ts_squat(4.0, 0.0, 0.0)
    W = lerp_pose(P['U'], Q, 0.5)                                   # linker Fuß schwingt nach vorn
    W['thighL'] = dir_to('thighL', [0.15, -0.55, -0.82])
    W['shinL'] = dir_to('shinL', [0.05, 0.35, -0.94])
    W['footL'] = dir_to('footL', [0.25, -0.65, -0.3])
    W = dict(W, dz=W['dz'] + 0.05)
    P.update({'Q': Q, 'W': W, 'S2': S})
    return P


_TS = ts_poses()
mv('ex-kettlebell-turkish-get-up-squat-style', _TS,
   ('Rückenlage; rechter Arm senkrecht gestreckt, Kettlebell 12 kg auf der Außenseite des Unterarms; rechtes Knie '
    'aufgestellt, Fuß flach 45 cm fußwärts und 20 cm rechts; linkes Bein gestreckt 45° zur Seite; linker Arm 45° vom '
    'Körper am Boden.',
    {'E': 'Auf dem linken Unterarm, Rumpf nach links gerollt.',
     'H': 'Auf der linken Hand, Arm gestreckt, Sitz.',
     'B': 'Hohe Brücke auf linker Hand und rechtem Fuß (Hüftgelenke 40 cm).',
     'K': 'Linkes Bein unter dem Körper durch, linkes Knie unter der Hüfte am Boden.',
     'U': 'Halbkniestand, Rumpf aufrecht, linke Hand löst sich.',
     'W': 'Das linke Bein schwingt nach vorn neben das rechte.',
     'Q': 'Tiefe Hocke: Fersen 40 cm, Knie 128°, Rumpf 20° vor, Hüftgelenk 40 cm.',
     'S2': 'Stand; Kettlebell senkrecht über der rechten Schulter (Griff 205 cm).'},
    'Rechter Arm gestreckt und senkrecht, Blick zur Kettlebell bis zum Halbkniestand, danach geradeaus.',
    'Arm beugt; Kettlebell kippt vor den Kopf.'),
   [['A', 'E', 24], ['E', 'H', 19], ['H', 'B', 19], ['B', 'K', 11, ['V']], ['K', 'U', 8], ['U', 'Q', 19, ['W']],
    ['Q', 'S2', 19], ['S2', 'Q', 4], ['Q', 'U', 4, ['W']], ['U', 'K', 3], ['K', 'B', 4, ['V']], ['B', 'H', 3],
    ['H', 'E', 3], ['E', 'A', 4]],
   {'cam': [-2.6, -2.4, 1.00], 'target': [0.0, -0.15, 0.60], 'lens': 40},
   props=LU.kb_rack_props('R', LU.TG_KB_COLOR) if hasattr(LU, 'kb_rack_props') else (),
   soll={'Q': {'knieR': (128, 2), 'rumpf': (20, 2)}, 'S2': {'griffR': (None, None, 205)}})


# ---------- #2347 Kniebeuge im Kniestand ----------
# Langhantel 2 × 20 kg aus dem Power Rack (Haken 88 cm) auf dem oberen Trapez, Hände 75 cm. Kniestand auf der Matte,
# Unterschenkel und Fußrücken flach, Oberschenkel senkrecht. Zurücksetzen um die Knie: Oberschenkel 63° nach hinten
# (Knie 150°), Rumpf 40° vor (Hüfte 100°), Gesäß an den Waden; aufrichten.
KS_X, KS_Z = 0.15, 0.07           # Kniegelenke 30 cm auseinander, 7 cm hoch (Matte 1 cm)


def ks_body(a, lean):
    """Kniestand mit flachen Unterschenkeln und Fußrücken: Oberschenkel a Grad aus der Senkrechten nach hinten (Knie
    90 + a), Rumpf lean vor."""
    from ablauf_lib import body
    r = math.radians(a)
    p = body((0.0, 0.45 * math.sin(r), KS_Z + 0.45 * math.cos(r)), lean, head=-lean * 0.6)
    for sd, sx in (('L', 1), ('R', -1)):
        h = joint(p, 'thigh' + sd)
        p['thigh' + sd] = dir_to('thigh' + sd, [sx * KS_X - h[0], -h[1], KS_Z - h[2]])
        p['shin' + sd] = dir_to('shin' + sd, [0.0, 1.0, -0.02])
        p['foot' + sd] = dir_to('foot' + sd, [0.0, 1.0, -0.25])
    return p


KS_TOP, KS_LOW = (0.0, 0.0), (63.0, 40.0)


def ks_pose(s):
    return OL['lb_back'](ks_body(*[KS_TOP[i] + (KS_LOW[i] - KS_TOP[i]) * s for i in range(2)]), SQ_GX, 0.05, 0.04)


def ks_poses():
    T = ks_pose(0.0)
    keys = [(0, 'T', T)]
    for f in range(5, 38, 5):
        keys.append((f, 'D%d' % f, ks_pose(0.5 - 0.5 * math.cos(math.pi * f / 38))))
    B = ks_pose(1.0)
    keys += [(38, 'B', B), (43, 'B1', B)]
    for f in range(48, 72, 5):
        keys.append((f, 'U%d' % f, ks_pose(0.5 + 0.5 * math.cos(math.pi * (f - 43) / 29))))
    keys.append((72, 'T1', T))
    return timed(keys, 82)


_KS, _KS_KEYS = ks_poses()
mv('ex-kneeling-squat', _KS,
   ('Kniestand auf der Matte: Knie 30 cm auseinander, Unterschenkel und Fußrücken flach, Oberschenkel senkrecht '
    '(Hüftgelenk 52 cm); Langhantel 2 × 20 kg aus dem Rack (Haken 88 cm) auf dem oberen Trapez (107 cm), Hände 75 cm.',
    {'D20': 'Zurücksetzen: Gesäß sinkt nach hinten unten, der Rumpf neigt sich.',
     'B': 'Unten: Knie 150°, Hüfte 100°, Rumpf 40° vor; Hüftgelenk 30 cm, 40 cm hinter den Knien, Gesäß an den Waden; '
          'Stange 70 cm.',
     'U58': 'Aufrichten: Hüfte streckt nach vorn oben, bis die Oberschenkel senkrecht sind.'},
    'Knie und Unterschenkel am Boden, Rücken gerade.',
    'Hohlkreuz oben; Knie heben ab.'),
   seq_of(_KS_KEYS),
   {'cam': [-2.3, -1.5, 1.50], 'target': [0.0, 0.12, 0.45], 'lens': 32},
   props=_GR.langhantel('BB', scheibe=SQ_PLATE) + _GR.rack(0.0, -0.55, haken=0.88, ablage=0.60) +
   [_GR.quader(-0.35, 0.35, -0.20, 0.60, 0.0, 0.01, '#2A2F3A')],
   ground='clamp',
   soll={'B': {'knieR': (150, 2), 'rumpf': (40, 2), 'huefteR': (100, 3)}, 'T': {'knieR': (90, 2)}})


# ---------- #2348 Landmine-Kniebeuge mit Drücken ----------
# Landmine 196 cm vor den Sprunggelenken (Drehpunkt 5 cm hoch), Langhantel mit 10-kg-Bumper, Hände übereinander am
# Hülsenende (215 cm vom Drehpunkt). Fersen 50 cm, Fußspitzen 20° außen. Absenken: Hüfte nach hinten unten (39 cm hinter
# die Sprunggelenke, Hüftgelenk 48 cm, Knie 95°, Schienbeine fast senkrecht), Rumpf 25° vor; das Stangenende folgt dem
# Kreisbogen 128 → 87 cm. Aufstehen, ab halber Höhe drücken die Arme schräg nach vorn oben bis gestreckt (Griff 172 cm),
# Rumpf 10° vor; zurück vor die Brust.
LP_P = (0.0, -1.96, 0.05)       # Drehpunkt 196 cm vor den Sprunggelenken
LP_R = 2.15                     # Griff am Hülsenende


def lp_grip(z):
    h = math.sqrt(LP_R ** 2 - (z - LP_P[2]) ** 2)
    return [0.0, LP_P[1] + h, z]


def lp_arms(p, g):
    """Beide Hände übereinander am Stangenende (rechte unten, linke darüber)."""
    from ablauf_carry import arm_exact
    u = [g[i] - LP_P[i] for i in range(3)]
    n = math.sqrt(sum(v * v for v in u))
    up = [0.0, u[2] / n, -u[1] / n]                   # senkrecht zur Stange, nach oben
    if up[2] < 0:
        up = [-v for v in up]
    for sd, sx, o in (('R', -1, -0.02), ('L', 1, 0.025)):
        p = arm_exact(p, sd, [g[i] + o * up[i] for i in range(3)], [sx * 0.7, 0.2, -1.0])
    return p


def lp_top_z(p):
    """Höchster Griff auf dem Kreisbogen, den die gestreckten Arme erreichen."""
    from ablauf_carry import _arm_len
    S = [(joint(p, 'upperarmL')[i] + joint(p, 'upperarmR')[i]) / 2 for i in range(3)]
    L = _arm_len('R') - 1e-4
    return OL['_bisect'](lambda z: math.dist(S, lp_grip(z)) - L, 1.3, 2.1)


LP_X, LP_OUT = 0.25, 20.0
LP_TOP, LP_LOW, LP_UP = (4.0, 0.0, 0.0), (95.0, 25.0, 0.39), (4.0, 10.0, 0.0)
LP_Z = (1.28, 0.88, 1.715)


def lp_body(k):
    return sq_body(*k, x=LP_X, out=LP_OUT)


def lp_mix(a, b, s):
    return [a[i] + (b[i] - a[i]) * s for i in range(len(a))]


def lp_with(p, z):
    g = lp_grip(z)
    q = lp_arms(p, g)
    return LM_POINTS(q, g)


def LM_POINTS(q, g):
    u = [g[i] - LP_P[i] for i in range(3)]
    n = math.sqrt(sum(v * v for v in u))
    u = [v / n for v in u]
    for k, r in enumerate((0.0, 0.30, 0.415, 0.445, 1.755, 1.785, 1.79, 1.85, 2.20)):
        q.update({'LM%d%s' % (k, ax): LP_P[i] + r * u[i] for i, ax in enumerate('xyz')})
    return q


def lp_poses():
    cs = lambda t: 0.5 - 0.5 * math.cos(math.pi * t)
    keys = []
    for f in range(0, 38, 5):
        s_ = cs(f / 38)
        keys.append((f, 'T' if f == 0 else 'D%d' % f, lp_with(lp_body(lp_mix(LP_TOP, LP_LOW, s_)),
                                                              LP_Z[0] + (LP_Z[1] - LP_Z[0]) * s_)))
    keys.append((38, 'B', lp_with(lp_body(LP_LOW), LP_Z[1])))
    for f in range(42, 62, 4):
        s_ = cs((f - 38) / 24)
        z = LP_Z[1] + (LP_Z[0] - LP_Z[1]) * min(1.0, s_ * 2) + (LP_Z[2] - LP_Z[0]) * max(0.0, s_ * 2 - 1)
        keys.append((f, 'U%d' % f, lp_with(lp_body(lp_mix(LP_LOW, LP_UP, s_)), z)))
    keys.append((62, 'O', lp_with(lp_body(LP_UP), LP_Z[2])))
    for f in range(68, 91, 6):
        s_ = cs((f - 62) / 29)
        keys.append((f, 'R%d' % f, lp_with(lp_body(lp_mix(LP_UP, LP_TOP, s_)), LP_Z[2] + (LP_Z[0] - LP_Z[2]) * s_)))
    return timed(keys, 91)


_LP, _LP_KEYS = lp_poses()
mv('ex-landmine-squat-to-press', _LP,
   ('Landmine 196 cm vor den Sprunggelenken (Drehpunkt 5 cm hoch), Langhantel mit 10-kg-Bumper; Hände übereinander am '
    'Hülsenende vor dem Brustbein (128 cm, Stange 35° steigend); Fersen 50 cm, Fußspitzen 20° außen, Körper aufrecht.',
    {'D20': 'Absenken: Hüfte nach hinten unten, der Rumpf lehnt sich in die Stange, das Stangenende folgt dem Bogen.',
     'B': 'Unten: Hüftgelenk 48 cm, 40 cm hinter den Sprunggelenken, Oberschenkel waagrecht, Knie 95° (2 cm vor den '
          'Sprunggelenken), Rumpf 25° vor; Stangenende 87 cm, 4 cm vor der Brust, Stange 23°.',
     'U54': 'Aufstehen, ab halber Höhe drücken die Arme schräg nach vorn oben.',
     'O': 'Beine und Arme gestreckt, Rumpf 10° vor; Stangenende 172 cm, Stange 51°.',
     'R74': 'Zurück vor die Brust, Rumpf aufrichten.'},
    'Füße, Drehpunkt der Landmine; die Stange bleibt in der Mittelebene.',
    'Stange schwenkt seitlich; Hohlkreuz beim Strecken; Stangenende auf einer senkrechten Linie.'),
   seq_of(_LP_KEYS),
   {'cam': [-3.4, -0.6, 1.10], 'target': [0.0, -0.75, 0.70], 'lens': 32},
   props=_GR.landmine(LP_P, scheibe=(0.225, 0.06, '#24272F')),
   soll={'B': {'knieR': (95, 2), 'rumpf': (25, 2)}, 'O': {'griffR': (None, None, 172)}})


# ---------- #2349 Beinpresse an der Hackenschmidt-Maschine ----------
# Wie #2340 (hm_pose), aber nur zwischen Knie 10° und 90°: der Schlitten gleitet 25 cm die Schiene hinab (3,6 s).
HP_TOP, HP_LOW = 0.0045, 0.253


def hp_poses():
    keys = []
    for f in range(0, 38, 4):
        s_ = 0.5 - 0.5 * math.cos(math.pi * f / 38)
        keys.append((f, 'T' if f == 0 else 'D%d' % f, hm_pose(HP_TOP + (HP_LOW - HP_TOP) * s_)))
    B = hm_pose(HP_LOW)
    keys += [(38, 'B', B), (43, 'B1', B)]
    for f in range(47, 77, 4):
        s_ = 0.5 - 0.5 * math.cos(math.pi * (f - 43) / 34)
        keys.append((f, 'U%d' % f, hm_pose(HP_LOW + (HP_TOP - HP_LOW) * s_)))
    keys.append((77, 'T1', keys[0][2]))
    return timed(keys, 86)


_HP, _HP_KEYS = hp_poses()
mv('ex-leg-press-on-hackenschmidt-machine', _HP,
   ('Hackenschmidt-Maschine, je 2 × 20 kg: Rücken am Polster, 45° zurück, Schultern unter den Polstern, Hände an den '
    'Griffen; Füße in der Plattenmitte, Fersen 40 cm; Knie 10° gebeugt.',
    {'D20': 'Absenken: der Schlitten gleitet die Schiene hinab.',
     'B': 'Unten: Schlitten 25 cm tiefer (je 18 cm tiefer und nach vorn), Knie 90°, Hüfte 46°.',
     'U63': 'Hochdrücken bis Knie 10°, nicht durchgestreckt.'},
    'Rücken, Füße.',
    'Knie oben verriegelt.'),
   seq_of(_HP_KEYS),
   {'cam': [-2.5, -2.5, 1.40], 'target': [0.0, -0.10, 0.75], 'lens': 30},
   props=hm_props(), ground='none',
   soll={'B': {'knieR': (90, 2), 'rumpf': (-45, 2)}, 'T': {'knieR': (10, 2)}})


# ---------- #2350 Beinpresse eng ----------
# Beinpresse 45° (geraete.beinpresse, Haltung aus ablauf_calf_raise.lp_pose), je 2 × 20 kg; Füße parallel, Mitten 20 cm
# auseinander. Knie 5 → 90°: die Platte fährt 25 cm die Schiene hinab, die Füße bleiben flach auf ihr; die Knie weichen je 5 cm nach außen
# (20 → 30 cm). 3,4 s ohne Pause unten.
import ablauf_calf_raise as C
from ablauf_lib import turn_about
from lib import fk


def lpr_base(knee, x):
    """lp_pose mit Platte auf der Schiene: Sprunggelenke wandern parallel zur Schiene (45°), Füße bleiben flach."""
    p0, _ = C.leg_line(0, 5.0, x, C.LP_R, C.LP_HIP, -45, -35, (0.30, C.LP_HIP[0] - 0.08, C.LP_HIP[1] - 0.08))
    f0 = fk(p0, ROOT0)
    H, A0 = f0['thighR'][0], f0['shinR'][1]
    T_, S_ = C.BONE['R']
    dist = math.sqrt(T_ * T_ + S_ * S_ + 2 * T_ * S_ * math.cos(math.radians(knee)))
    c = math.sqrt(0.5)
    r = (0.0, c, -c)
    d0 = [A0[i] - H[i] for i in range(3)]
    b = sum(d0[i] * r[i] for i in range(3))
    cc = sum(v * v for v in d0) - dist * dist
    t = -b - math.sqrt(b * b - cc)
    A = [A0[i] + t * r[i] for i in range(3)]
    line = math.degrees(math.atan2(A[2] - H[2], H[1] - A[1]))
    d = C.LP_R - 2.5 - line + knee / 2
    p, ball = C.leg_line(d, knee, x, line, C.LP_HIP, -45, -35, (0.30, C.LP_HIP[0] - 0.08, C.LP_HIP[1] - 0.08))
    off = 0.02 + 0.025                              # wie lp_pose: Sohle 2 cm vor dem Ballen, halbe Plattendicke
    sled = [0.0, ball[1] - c * off + c * 0.29, ball[2] + c * off + c * 0.29]
    return dict(p, SLEDx=sled[0], SLEDy=sled[1], SLEDz=sled[2])


lpr_base = _memo(lpr_base)


def lpn_pose(s, x=0.10, kx=(0.10, 0.15), toe=0.0):
    """Beinpresse 45° (ablauf_calf_raise.lp_pose): Knie 5 + 85 s, Sprunggelenke x neben der Mitte; die Knie drehen um
    die Linie Hüfte–Sprunggelenk, bis sie kx[0] + (kx[1] − kx[0]) s neben der Mitte liegen (kx[0] None: wo die
    Beinlinie sie hinlegt); toe dreht die Füße auf der Platte um so viele Grad nach außen."""
    p = lpr_base(5.0 + 85.0 * s, x)
    f = fk(p, ROOT0)
    for sd, sx in (('L', 1), ('R', -1)):
        H, A = f['thigh' + sd][0], f['shin' + sd][1]
        k0 = sx * f['shin' + sd][0][0] if kx[0] is None else kx[0]   # None: Knie, wo die Beinlinie sie hinlegt
        want = k0 + (kx[1] - k0) * s
        u = [A[i] - H[i] for i in range(3)]
        n = math.sqrt(sum(v * v for v in u))
        u = [v / n for v in u]

        def knee(th):
            return fk(turn_about(p, ['thigh' + sd, 'shin' + sd], u, th), ROOT0)['shin' + sd][0]

        def err(th):
            return sx * knee(th)[0] - want
        best = None                                  # von zwei Lösungen die mit dem höheren Knie
        for i in range(-180, 180, 5):
            lo, hi = float(i), float(i + 5)
            if err(lo) * err(hi) > 0:
                continue
            for _ in range(30):
                m = (lo + hi) / 2
                if err(lo) * err(m) <= 0:
                    hi = m
                else:
                    lo = m
            if best is None or knee(lo)[2] > knee(best)[2]:
                best = lo
        p = turn_about(p, ['thigh' + sd, 'shin' + sd], u, best)
    if toe:                                          # Fußspitzen auf der Platte nach außen (um die Plattennormale)
        c = math.sqrt(0.5)
        for sd, sx in (('L', 1), ('R', -1)):
            p = turn_about(p, ['foot' + sd], [0.0, -c, c], -sx * toe)
    return p


lpn_pose = _memo(lpn_pose)


def lpn_poses():
    keys = []
    for f in range(0, 38, 4):
        keys.append((f, 'T' if f == 0 else 'D%d' % f, lpn_pose(0.5 - 0.5 * math.cos(math.pi * f / 38))))
    keys.append((38, 'B', lpn_pose(1.0)))
    for f in range(42, 72, 4):
        keys.append((f, 'U%d' % f, lpn_pose(0.5 + 0.5 * math.cos(math.pi * (f - 38) / 34))))
    keys.append((72, 'T1', keys[0][2]))
    return timed(keys, 82)


# Von rechts, leicht hinten und erhöht: von vorn verdecken Platte und Scheiben die Beine.
LPN_CAM = {'cam': [-2.4, 0.4, 1.7], 'target': [0.0, -0.2, 0.85], 'lens': 38}
_LPN, _LPN_KEYS = lpn_poses()
mv('ex-leg-presses-narrow', _LPN,
   ('Beinpresse 45°, je 2 × 20 kg: Rücken an der Lehne (45°), Hände an den Seitengriffen; Füße parallel in der '
    'Plattenmitte, Mitten 20 cm auseinander (10 cm Lücke); Knie 5°.',
    {'D20': 'Absenken: die Platte kommt die Schiene herab, die Knie weichen nach außen.',
     'B': 'Unten: Platte 25 cm tiefer, Knie 90°, Knie 30 cm auseinander.',
     'U58': 'Drücken ohne Pause, gleichmäßig.'},
    'Becken, Füße.',
    'Knie berühren sich.'),
   seq_of(_LPN_KEYS),
   LPN_CAM,
   props=_GR.beinpresse(C.LP_HIP, C.sled_u(lpn_pose(0.0))), ground='none',
   soll={'B': {'knieR': (90, 2), 'knieabstand': (30, 2)}, 'T': {'knieR': (5, 2)}})


# ---------- #2351 Beinpresse breit ----------
# Wie #2350, Sprunggelenke 60 cm auseinander, Fußspitzen 30° außen. Knie 5 → 90°, Hüfte 91 → 127° mit Abduktion 30°:
# dafür liegen die Knie unten 60 cm auseinander (über den Füßen; oben legt die Beinlinie sie auf 35 cm).
LPW = dict(x=0.30, kx=(None, 0.30), toe=30.0)


def lpw_poses():
    keys = []
    for f in range(0, 43, 4):
        keys.append((f, 'T' if f == 0 else 'D%d' % f, lpn_pose(0.5 - 0.5 * math.cos(math.pi * f / 43), **LPW)))
    keys.append((43, 'B', lpn_pose(1.0, **LPW)))
    for f in range(47, 77, 4):
        keys.append((f, 'U%d' % f, lpn_pose(0.5 + 0.5 * math.cos(math.pi * (f - 43) / 34), **LPW)))
    keys.append((77, 'T1', keys[0][2]))
    return timed(keys, 86)


# Von hinten rechts oben über die Schulter: so sieht man die Breite der Füße und die Knie über den Fußspitzen.
LPW_CAM = {'cam': [-1.6, 1.0, 2.4], 'target': [0.0, -0.25, 0.9], 'lens': 34}
_LPW, _LPW_KEYS = lpw_poses()
mv('ex-leg-presses-wide', _LPW,
   ('Beinpresse 45°, je 2 × 20 kg: Rücken an der Lehne (45°), Hände an den Seitengriffen; Füße breit auf der Platte, '
    'Sprunggelenke 60 cm auseinander, Fußspitzen 30° nach außen; Knie 5°.',
    {'D20': 'Absenken: die Platte kommt die Schiene herab, die Knie gehen über die Fußspitzen nach außen.',
     'B': 'Unten: Platte 25 cm tiefer, Knie 90°, Hüfte 127° mit 30° Abduktion, Knie 60 cm auseinander.',
     'U63': 'Drücken.'},
    'Becken, Füße.',
    'Knie nach innen.'),
   seq_of(_LPW_KEYS), LPW_CAM,
   props=_GR.beinpresse(C.LP_HIP, C.sled_u(lpn_pose(0.0, **LPW))), ground='none',
   soll={'B': {'knieR': (90, 2), 'abduktionR': (30, 3), 'knieabstand': (60, 2)}, 'T': {'knieR': (5, 2)}})


# ---------- #2352 Beinpresse ----------
# Wie #2350, Sprunggelenke 35 cm auseinander, Fußspitzen 10° außen; Knie 5 → 90°, Hüfte 90 → 127°, die Knie unten
# über den zweiten Zehen (40 cm auseinander). 4,0 s mit kurzer Umkehr.
LPS = dict(x=0.175, kx=(None, 0.20), toe=10.0)
LPS_CAM = {'cam': [-3.1, -0.35, 1.15], 'target': [0.0, -0.35, 0.95], 'lens': 36}


def lps_poses():
    keys = []
    for f in range(0, 48, 4):
        keys.append((f, 'T' if f == 0 else 'D%d' % f, lpn_pose(0.5 - 0.5 * math.cos(math.pi * f / 48), **LPS)))
    keys.append((48, 'B', lpn_pose(1.0, **LPS)))
    keys.append((53, 'B1', keys[-1][2]))
    for f in range(57, 86, 4):
        keys.append((f, 'U%d' % f, lpn_pose(0.5 + 0.5 * math.cos(math.pi * (f - 53) / 33), **LPS)))
    keys.append((86, 'T1', keys[0][2]))
    return timed(keys, 96)


_LPS, _LPS_KEYS = lps_poses()
mv('ex-legpress', _LPS,
   ('Beinpresse 45°, je 2 × 20 kg: Rücken, Gesäß und Kopf an Lehne und Sitz, Hände an den Seitengriffen; Füße mittig '
    'auf der Platte, Sprunggelenke 35 cm auseinander, Fußspitzen 10° außen; Knie 5°, Hüfte 90°.',
    {'D24': 'Absenken: die Platte gleitet die Schiene herab, die Knie wandern zur Brust.',
     'B': 'Unten: Platte 25 cm tiefer, Knie 90°, Hüfte 127°, Knie über den zweiten Zehen; kurze Umkehr.',
     'U69': 'Drücken über die ganze Sohle bis Knie 5°.'},
    'Gesäß und unterer Rücken am Polster, Füße flach.',
    'Becken rollt hoch; Knie nach innen; Knie oben überstreckt.'),
   seq_of(_LPS_KEYS), LPS_CAM,
   props=_GR.beinpresse(C.LP_HIP, C.sled_u(lpn_pose(0.0, **LPS))), ground='none',
   soll={'B': {'knieR': (90, 2), 'huefteR': (127, 3)}, 'T': {'knieR': (5, 2), 'huefteR': (90, 3)}})


# ---------- #2353 Box Squat tief, breiter Stand ----------
# Wie Box Squat (#2322), Fersen 80 cm auseinander, Fußspitzen 30° außen, Hände 90 cm. Absenken in 2,4 s: Becken 28 cm
# zurück, Knie je 18 cm nach außen, Schienbeine senkrecht, Rumpf 55° vor bis Knie 110°, Hüfte 125°; das Gesäß sitzt
# auf der Box (Vorderkante 13 cm hinter den Fersen, Höhe so, dass es bei Knie 110° aufsitzt). 0,8 s sitzen,
# aufstehen in 1,4 s, oben 0,4 s.
LW_X, LW_GX = 0.40, 0.45
LW_TOP = (4.0, 10.0, 0.6)
LW_LOW = (110.0, 55.0, 1.5)
LW_BOX_Y = 0.18           # Vorderkante 13 cm hinter den Fersen: dort liegt das Gesäß bei Knie 110° (Hüfte 28 cm zurück)
LW_BOX_H = 0.245          # Oberkante = tiefster Punkt des Gesäßes (Mesh-Prüfung)


def lw_back(knee, lean, kx):
    """Wie bx_back mit breitem Stand: Becken per Sekante, bis die Stange über der Fußmitte liegt."""
    def f(h):
        return lb_back(bx_body(knee, lean, h, kx, x=LW_X), LW_GX, 0.05, 0.04)
    h0, h1 = 0.10, 0.14
    e0, e1 = f(h0)['BBy'] - SQ_Y, f(h1)['BBy'] - SQ_Y
    for _ in range(6):
        if abs(e1) < 1e-4 or e1 == e0:
            break
        h0, h1, e0 = h1, h1 - e1 * (h1 - h0) / (e1 - e0), e1
        e1 = f(h1)['BBy'] - SQ_Y
    return f(h1)


lw_back = _memo(lw_back)


def lw_path(f0, f1, a, b, step=6, name='D'):
    out = []
    for f in range(f0, f1, step):
        t = 0.5 - 0.5 * math.cos(math.pi * (f - f0) / (f1 - f0))
        out.append((f, '%s%d' % (name, f), lw_back(*[a[i] + (b[i] - a[i]) * t for i in range(3)])))
    return out


def lw_poses():
    T, B = lw_back(*LW_TOP), lw_back(*LW_LOW)
    keys = [(0, 'T', T)] + lw_path(0, 58, LW_TOP, LW_LOW)[1:] + [(58, 'B', B), (77, 'B1', B)] + \
        lw_path(77, 110, LW_LOW, LW_TOP, name='U')[1:] + [(110, 'T1', T)]
    return timed(keys, 120)


_LW, _LW_KEYS = lw_poses()
mv('ex-low-box-squat-wide-stance', _LW,
   ('Langhantel 2 × 20 kg im Power Rack (Haken 137 cm), niedrige Box 24,5 cm hoch hinter der Figur (Vorderkante '
    '13 cm hinter den Fersen); Fersen 80 cm auseinander, Fußspitzen 30° außen; Stange auf dem oberen Trapez über der '
    'Fußmitte (141 cm), Hände 90 cm.',
    {'D30': 'Absenken: Becken 28 cm nach hinten, Knie nach außen, Schienbeine senkrecht, Rumpf neigt sich 55° vor.',
     'B': 'Auf der Box: Knie 110°, Hüfte 125°, Rumpf 55° vor, Knie 88 cm auseinander; Hüftgelenk 32 cm, Stange '
          '62 cm; sitzen ohne Abfedern, der Rumpfwinkel bleibt.',
     'U89': 'Explosiv aufstehen, oberer Rücken zuerst, Knie nach außen.'},
    'Schienbeine senkrecht, Füße.',
    'Fallen; Knie nach innen; Rundrücken.'),
   seq_of(_LW_KEYS),
   {'cam': [-2.2, -2.6, 0.80], 'target': [0.0, 0.10, 0.65], 'lens': 30},
   props=_GR.langhantel('BB', scheibe=SQ_PLATE, innen=0.69) + _GR.rack(0.0, -0.55, haken=1.37, ablage=0.60) +
   _GR.kasten(0.0, LW_BOX_Y + 0.40, hoehe=LW_BOX_H, breit=0.60, tief=0.40),
   soll={'B': {'knieR': (110, 2), 'huefteR': (125, 3), 'rumpf': (55, 2)}, 'T': {'knieR': (4, 2)}})


# ---------- #2354 Liegende Maschinen-Kniebeuge ----------
# Hebelmaschine „liegende Kniebeuge“: Rückenpolster auf einem Schlitten, der auf einer 20° steigenden Schiene gleitet,
# Schulterpolster, feste Fußplatte senkrecht zur Schiene am unteren Ende; je 2 × 20 kg. Unten Knie 100°, Hüfte 100°
# (Rumpf 70° zurück am Polster). Die Füße stehen fest: gestreckt (Knie 5°) bleibt die Hüfte 34° gebeugt, der Schlitten
# fährt 40 cm die Schiene hinauf. Strecken 1,6 s, oben 0,4 s, zurück 2,0 s.
LM_ANG = 20.0
_la = math.radians(LM_ANG)
LM_T = (math.cos(_la), math.sin(_la))          # Schiene hinauf (zum Kopf): Welt (y, z)
LM_N = (-math.sin(_la), math.cos(_la))         # Körpervorderseite (vom Polster weg)
LM_H0 = (0.30, 0.42)                            # Hüftgelenke unten (y, z)
LM_X, LM_OUT = 0.20, 15.0
LM_LEAN = -75.4


def lm_foot(sx):
    o = math.radians(LM_OUT)
    return [sx * math.sin(o), math.cos(o) * LM_N[0], math.cos(o) * LM_N[1]]


def lm_body(s, ank):
    hy, hz = LM_H0[0] + s * LM_T[0], LM_H0[1] + s * LM_T[1]
    p = body((0.0, hy, hz), LM_LEAN, head=0)
    for sd, sx in (('L', 1), ('R', -1)):
        fd = lm_foot(sx)
        p = ankle_to(p, sd, ank[sd], pole=(sx * 0.3, LM_N[0], LM_N[1]), foot=fd)
        p['foot' + sd] = dir_to('foot' + sd, fd)
    return dict(p, SLEDx=0.0, SLEDy=hy, SLEDz=hz)


def lm_ankles(a, b):
    """Sprunggelenke: a längs (zu den Füßen) und b vor der Hüftlinie unten."""
    p = body((0.0, LM_H0[0], LM_H0[1]), LM_LEAN, head=0)
    out = {}
    for sd, sx in (('L', 1), ('R', -1)):
        h = joint(p, 'thigh' + sd)
        out[sd] = [sx * LM_X, h[1] - a * LM_T[0] + b * LM_N[0], h[2] - a * LM_T[1] + b * LM_N[1]]
    return out


LM_ANK = lm_ankles(0.32305, 0.42287)            # Knie 100°, Hüfte 100° bei s = 0
LM_TOP = 0.4018                                 # Knie 5°


def lm_pose(s):
    p = lm_body(s, LM_ANK)
    hy, hz = p['SLEDy'], p['SLEDz']
    for sd, sx in (('L', 1), ('R', -1)):
        g = [sx * 0.30, hy + 0.46 * LM_T[0] + 0.10 * LM_N[0], hz + 0.46 * LM_T[1] + 0.10 * LM_N[1]]
        p = hand_to(p, sd, g, (sx * 0.6, -0.3, -0.6), hand=[0.0, LM_N[0], LM_N[1]])
    return p


def lm_props():
    """Schlitten am Pose-Punkt SLED (Hüftgelenke): Rückenpolster, Schulterpolster, Griffe, Hörner mit je 2 × 20 kg,
    Gleitschuhe; Schienen 20°, Fußplatte senkrecht zur Schiene auf einem Ständer, Grundrahmen."""
    T, N = LM_T, LM_N

    def rel(a, b, x=0.0):
        return {'at': 'p:SLED', 'off': [x, T[0] * a + N[0] * b, T[1] * a + N[1] * b]}
    out = [{'t': 'box', 'loc': [0.0, T[0] * 0.33 + N[0] * -0.145, T[1] * 0.33 + N[1] * -0.145],
            'scale': [0.22, 0.035, 0.52], 'rot': -(90 - LM_ANG), 'color': _GR.POLSTER, 'pt': 'SLED'}]
    for x in (-0.11, 0.11):                                                     # Schulterpolster
        out.append(_GR.rohr(rel(0.64, -0.03, x), rel(0.64, 0.13, x), 0.06, _GR.POLSTER))
        out.append(_GR.rohr(rel(0.64, -0.18, x), rel(0.64, -0.03, x), 0.03))
    for x in (-0.30, 0.30):                                                     # Griffe
        out.append(_GR.rohr(rel(0.46, -0.18, x), rel(0.46, 0.13, x), 0.016, '#2A2E37'))
    for x in (-0.20, 0.20):                                                     # Schlittenträger
        out.append(_GR.rohr(rel(-0.20, -0.25, x), rel(0.85, -0.25, x), 0.03, _GR.METALL, 0.6))
        out.append(_GR.rohr(rel(0.30, -0.25, x), rel(0.30, -0.18, x), 0.03))
    for sx in (-1, 1):                                                          # Hörner mit Scheiben
        out.append(_GR.rohr(rel(0.10, -0.25, sx * 0.20), rel(0.10, -0.25, sx * 0.52), 0.025, _GR.METALL, 0.7))
        for k in range(2):
            out.append(_GR.rohr(rel(0.10, -0.25, sx * (0.30 + 0.06 * k)), rel(0.10, -0.25, sx * (0.35 + 0.06 * k)),
                                0.225, '#24272F'))
    hy, hz = LM_H0
    for x in (-0.20, 0.20):                                                     # Schienen 170 cm
        a = [x, hy - 0.45 * T[0] - 0.29 * N[0], hz - 0.45 * T[1] - 0.29 * N[1]]
        b = [x, a[1] + 1.70 * T[0], a[2] + 1.70 * T[1]]
        out.append(_GR.rohr(a, b, 0.03, _GR.METALL, 0.7))
        out.append(_GR.rohr(a, [x, a[1], 0.03], 0.035))
        out.append(_GR.rohr(b, [x, b[1], 0.03], 0.04))
        out.append(_GR.rohr([x, a[1], 0.03], [x, b[1], 0.03], 0.035))
    A = LM_ANK['R']                                                             # Fußplatte
    c = [0.0, A[1] - 0.075 * T[0] + 0.07 * N[0], A[2] - 0.075 * T[1] + 0.07 * N[1]]
    out.append({'t': 'box', 'loc': c, 'scale': [0.33, 0.02, 0.22], 'rot': LM_ANG, 'color': '#3A3F4A'})
    for x in (-0.22, 0.22):
        foot = [x, c[1] - 0.10, 0.03]
        out.append(_GR.rohr([x, c[1] - 0.03 * T[0], c[2] - 0.03 * T[1] - 0.10], foot, 0.035))
        out.append(_GR.rohr(foot, [x, hy - 0.45 * T[0] - 0.29 * N[0], 0.03], 0.035))
    return out


def lm_poses():
    keys = []
    for f in range(0, 38, 4):
        keys.append((f, 'B' if f == 0 else 'E%d' % f, lm_pose(LM_TOP * (0.5 - 0.5 * math.cos(math.pi * f / 38)))))
    T = lm_pose(LM_TOP)
    keys += [(38, 'T', T), (48, 'T1', T)]
    for f in range(52, 96, 4):
        keys.append((f, 'R%d' % f, lm_pose(LM_TOP * (0.5 + 0.5 * math.cos(math.pi * (f - 48) / 48)))))
    keys.append((96, 'B1', keys[0][2]))
    return timed(keys, 96)


_LM, _LM_KEYS = lm_poses()
mv('ex-lying-machine-squat', _LM,
   ('Hebelmaschine „liegende Kniebeuge“, je 2 × 20 kg: Rücken und Kopf am Polster (70° zurück, Schiene 20° steigend), '
    'Schultern unter den Polstern, Hände an den Griffen; Füße schulterbreit (Sprunggelenke 40 cm), Fußspitzen 15° außen '
    'auf der festen Platte; Knie 100°, Hüfte 100°.',
    {'E20': 'Strecken über die Fußballen: der Schlitten fährt die Schiene hinauf.',
     'T': 'Oben: Schlitten 40 cm höher auf der Schiene, Knie 5°, Hüfte 34°; Quadrizeps fest, Knie nicht verriegelt.',
     'R72': 'Langsam zurück bis Knie 100°.'},
    'Rücken am Polster, Füße auf der Platte.',
    'Gesäß hebt vom Polster.'),
   seq_of(_LM_KEYS),
   {'cam': [-2.6, 0.9, 1.70], 'target': [0.0, 0.20, 0.60], 'lens': 38},
   props=lm_props(), ground='none',
   soll={'B': {'knieR': (100, 2), 'huefteR': (100, 2), 'rumpf': (-70, 2)}, 'T': {'knieR': (5, 2), 'huefteR': (34, 2)}})


# ---------- #2355 Hack Squat eng ----------
# Wie #2340, Fersen 15 cm auseinander, Fußspitzen 10° außen, Füße 5 cm tiefer auf der Platte. Knie 5 → 110°: der
# Schlitten fährt 36 cm hinab, die Hüfte beugt 45°, die Knie bleiben parallel und kommen bis 3 cm hinter die
# Zehenspitzen. 4,0 s mit kurzer Umkehr.
HN_X, HN_OUT, HN_LOWER = 0.075, 10.0, 0.05


def hn_foot(sx, out):
    a = math.radians(HM_PLATE - math.degrees(math.atan(0.15)))
    o = math.radians(out)
    return [sx * math.sin(o) * math.cos(a), -math.cos(o) * math.cos(a), math.sin(a)]


def hn_ankles(x, lower):
    """Sprunggelenke wie HM_ANK, x neben der Mitte und lower m auf der Platte (20°) tiefer."""
    pa = math.radians(HM_PLATE)
    return {sd: [sx * x, HM_ANK[sd][1] + lower * math.cos(pa), HM_ANK[sd][2] - lower * math.sin(pa)]
            for sd, sx in (('L', 1), ('R', -1))}


HN_ANK = hn_ankles(HN_X, HN_LOWER)


def hn_pose(s, ank=HN_ANK, out=HN_OUT, pole=0.0):
    hy, hz = HM_H0[0] + s * HM_U[0], HM_H0[1] + s * HM_U[1]
    p = body((0.0, hy, hz), HM_LEAN, head=-30)
    for sd, sx in (('L', 1), ('R', -1)):
        fd = hn_foot(sx, out)
        p = ankle_to(p, sd, ank[sd], pole=(sx * pole, -_C, _C), foot=fd)
        p['foot' + sd] = dir_to('foot' + sd, fd)
    return hm_grip(dict(p, SLEDx=0.0, SLEDy=hy, SLEDz=hz), (hy, hz))


HN_TOP, HN_LOW = -0.0277, 0.3330          # Knie 5° bzw. 110° (Bisektion)


def hn_poses():
    keys = []
    for f in range(0, 48, 4):
        keys.append((f, 'T' if f == 0 else 'D%d' % f,
                     hn_pose(HN_TOP + (HN_LOW - HN_TOP) * (0.5 - 0.5 * math.cos(math.pi * f / 48)))))
    B = hn_pose(HN_LOW)
    keys += [(48, 'B', B), (53, 'B1', B)]
    for f in range(57, 86, 4):
        keys.append((f, 'U%d' % f,
                     hn_pose(HN_LOW + (HN_TOP - HN_LOW) * (0.5 - 0.5 * math.cos(math.pi * (f - 53) / 33)))))
    keys.append((86, 'T1', keys[0][2]))
    return timed(keys, 96)


_HN, _HN_KEYS = hn_poses()
mv('ex-narrow-stance-hack-squats', _HN,
   ('Hackenschmidt-Maschine, je 2 × 20 kg: Rücken flach am Polster (45° zurück), Schultern unter den Polstern, Hände an '
    'den Seitengriffen; Füße eng und 5 cm tiefer auf der Platte, Fersen 15 cm auseinander, Fußspitzen 10° außen; '
    'Knie 5°.',
    {'D24': 'Absenken: der Schlitten gleitet die Schiene hinab, die Knie wandern parallel nach vorn.',
     'B': 'Unten: Schlitten 36 cm tiefer, Knie 110°, Hüfte 45°, Knie 3 cm hinter den Zehenspitzen; kurze Umkehr.',
     'U69': 'Hochdrücken.'},
    'Rücken am Polster, Knie parallel.',
    'Knie fallen nach innen; Fersen heben.'),
   seq_of(_HN_KEYS),
   {'cam': [-2.5, -2.5, 1.40], 'target': [0.0, -0.10, 0.75], 'lens': 30},
   props=hm_props(), ground='none',
   soll={'B': {'knieR': (110, 2), 'huefteR': (45, 3), 'knieabstand': (16, 2)}, 'T': {'knieR': (5, 2)}})


# ---------- #2356 Beinpresse mit engem Stand ----------
# Wie #2352, Fußinnenkanten 8 cm auseinander (Sprunggelenke 18 cm), Fußspitzen 10° außen; Knie 5 → 90° (Schlitten
# 25 cm), die Knie bleiben über den Füßen. 4,0 s mit kurzer Umkehr.
LNS = dict(x=0.09, kx=(None, 0.10), toe=10.0)


def lns_poses():
    keys = []
    for f in range(0, 48, 4):
        keys.append((f, 'T' if f == 0 else 'D%d' % f, lpn_pose(0.5 - 0.5 * math.cos(math.pi * f / 48), **LNS)))
    keys.append((48, 'B', lpn_pose(1.0, **LNS)))
    keys.append((53, 'B1', keys[-1][2]))
    for f in range(57, 86, 4):
        keys.append((f, 'U%d' % f, lpn_pose(0.5 + 0.5 * math.cos(math.pi * (f - 53) / 33), **LNS)))
    keys.append((86, 'T1', keys[0][2]))
    return timed(keys, 96)


_LNS, _LNS_KEYS = lns_poses()
mv('ex-narrow-stance-leg-press', _LNS,
   ('Beinpresse 45°, je 2 × 20 kg: Rücken an der Lehne, Hände an den Seitengriffen; Füße eng, Innenkanten 8 cm '
    'auseinander, Fußspitzen 10° außen; Rumpf und Beine bilden 90°, Knie 5°.',
    {'D24': 'Absenken: die Platte gleitet die Schiene herab.',
     'B': 'Unten: Platte 25 cm tiefer, Knie 90°; kurze Umkehr.',
     'U69': 'Drücken über die Fersen.'},
    'Rücken, Füße.',
    'Fersen heben ab.'),
   seq_of(_LNS_KEYS), LPS_CAM,
   props=_GR.beinpresse(C.LP_HIP, C.sled_u(lpn_pose(0.0, **LNS))), ground='none',
   soll={'B': {'knieR': (90, 2)}, 'T': {'knieR': (5, 2), 'huefteR': (90, 3)}})


# ---------- #2357 Kniebeuge mit engem Stand ----------
# Fersen 20 cm auseinander, Fußspitzen 5° außen, Stange auf dem oberen Trapez, Hände 70 cm. Knie 4 → 120°, Rumpf 30°
# vor; die Knie gehen parallel über den zweiten Zeh nach vorn (je höchstens 2 cm nach außen), die Stange bleibt über
# der Fußmitte. 4,0 s mit kurzer Umkehr.
NQ = dict(x=0.10, out=5.0, gx=0.35)
NQ_TOP = (4.0, 3.0, 0.05)
NQ_LOW = (120.0, 30.0, 0.05)


def nq_back(knee, lean, kx, x=0.35, out=30.0, gx=BX_GX):
    """Stange auf dem oberen Trapez über der Fußmitte, Knie über den Pol kx (bx_body); Stand x, out, Griff gx."""
    def f(h):
        return lb_back(bx_body(knee, lean, h, kx, x=x, out=out), gx, 0.05, 0.04)
    h0, h1 = 0.10, 0.14
    e0, e1 = f(h0)['BBy'] - SQ_Y, f(h1)['BBy'] - SQ_Y
    for _ in range(6):
        if abs(e1) < 1e-4 or e1 == e0:
            break
        h0, h1, e0 = h1, h1 - e1 * (h1 - h0) / (e1 - e0), e1
        e1 = f(h1)['BBy'] - SQ_Y
    return f(h1)


nq_back = _memo(nq_back)


def nq_poses(top, low, cfg, down=48, turn=5, up=33, total=96):
    def at(a, b, t):
        return nq_back(*[a[i] + (b[i] - a[i]) * t for i in range(3)], **cfg)
    T, B = at(top, low, 0.0), at(top, low, 1.0)
    keys = [(0, 'T', T)]
    for f in range(6, down, 6):
        keys.append((f, 'D%d' % f, at(top, low, 0.5 - 0.5 * math.cos(math.pi * f / down))))
    keys += [(down, 'B', B), (down + turn, 'B1', B)]
    for f in range(down + turn + 6, down + turn + up, 6):
        keys.append((f, 'U%d' % f, at(low, top, 0.5 - 0.5 * math.cos(math.pi * (f - down - turn) / up))))
    keys.append((down + turn + up, 'T1', T))
    return timed(keys, total)


_NQ, _NQ_KEYS = nq_poses(NQ_TOP, NQ_LOW, NQ)
mv('ex-narrow-stance-squats', _NQ,
   ('Langhantel 2 × 20 kg im Power Rack (Haken 137 cm); Fersen 20 cm auseinander, Fußspitzen 5° außen; Stange auf dem '
    'oberen Trapez über der Fußmitte (148 cm), Hände 70 cm.',
    {'D24': 'Absenken: die Knie gehen genau über den zweiten Zeh nach vorn, das Becken nach hinten.',
     'B': 'Unten: Knie 120°, Hüfte 103°, Rumpf 30° vor; Knie 24 cm nach vorn (12 cm über die Zehen), Becken 22 cm '
          'zurück, Hüftgelenk 49 cm, Stange 95 cm; kurze Umkehr.',
     'U71': 'Aufrichten, Druck über die Fußmitte.'},
    'Fersen; Knie bleiben parallel (je höchstens 2 cm nach außen).',
    'Fersen heben; Knie kippen nach innen.'),
   seq_of(_NQ_KEYS),
   {'cam': [-2.4, -3.4, 1.0], 'target': [0.0, 0.0, 0.85], 'lens': 30},
   props=_GR.langhantel('BB', scheibe=SQ_PLATE) + _GR.rack(0.0, -0.55, haken=1.37, ablage=0.60),
   soll={'B': {'knieR': (120, 2), 'rumpf': (30, 2), 'knieabstand': (20, 3)}, 'T': {'knieR': (4, 2)}})


# ---------- #2358 Olympische Kniebeuge ----------
# Fersen 30 cm, Fußspitzen 20° außen, Stange hoch auf dem Trapez, Hände 70 cm. Knie zuerst und weit nach vorn bis Knie
# 150°, Sprunggelenk 40° (Schienbein 40° vor), Knie je 5 cm nach außen; mit der Stange über der Fußmitte steht der
# Rumpf dann 33° vor (Hüfte 142°). 3,6 s, Umkehr federnd aus dem Kontakt Oberschenkel–Wade.
OQ = dict(x=0.15, out=20.0, gx=0.35)
OQ_TOP = (4.0, 3.0, 0.30)
OQ_LOW = (150.0, 32.56, 0.3187)           # Sprunggelenk 40°, Knie 34 cm auseinander (Newton)

_OQ, _OQ_KEYS = nq_poses(OQ_TOP, OQ_LOW, OQ, down=43, turn=2, up=31, total=86)
mv('ex-olympic-squat', _OQ,
   ('Langhantel 2 × 20 kg (Bumper) im Power Rack (Haken 137 cm); Fersen 30 cm (hüftbreit), Fußspitzen 20° außen; '
    'Stange hoch auf dem Trapez über der Fußmitte (148 cm), Hände 70 cm; Brust hoch, Blick geradeaus.',
    {'D24': 'Absenken: Knie zuerst und weit nach vorn, leicht nach außen; das Becken sinkt.',
     'B': 'Unten: Knie 150°, Sprunggelenk 40°, Hüfte 142°, Rumpf 33° vor; Knie 20 cm vor (10 cm über die Zehen), '
          'Hüftgelenk 24 cm, Stange 68 cm; Oberschenkel an den Waden, federnd heraus.',
     'U57': 'Aufrichten mit Druck über die vordere Ferse, der Rumpf bleibt steil.'},
    'Fersen, Rumpfneigung.',
    'Fersen heben; Rumpf kippt weiter vor.'),
   seq_of(_OQ_KEYS),
   {'cam': [-2.4, -3.4, 1.0], 'target': [0.0, 0.0, 0.80], 'lens': 30},
   props=_GR.langhantel('BB', scheibe=OL['CN_PLATE']) + _GR.rack(0.0, -0.55, haken=1.37, ablage=0.60),
   soll={'B': {'knieR': (150, 2), 'rumpf': (33, 2), 'knieabstand': (34, 2)}, 'T': {'knieR': (4, 2)}})


# ---------- #2359 Einarmige Überkopf-Kniebeuge mit Kettlebell ----------
# Kettlebell 12 kg rechts über dem Kopf (Arm senkrecht, Kugel hinten am Unterarm), links seitlich 30° abgespreizt;
# Fersen 45 cm, Fußspitzen 20° außen. Absenken bis Knie 130°, Rumpf 15° vor und 5° nach links; die rechte Hand bleibt
# senkrecht über der Fußmitte (Becken per Sekante), die Knie gehen über die Zehen; der linke Arm hängt unten locker
# vor dem linken Knie. 2 s ab, 1 s Pause, 1,2 s auf, 0,4 s oben.
OA_X, OA_OUT = 0.225, 20.0


def roll_chest(p, rho):
    """Wie ablauf_anti_extension.roll_chest: Brust, Hals, Kopf und Schlüsselbeine rho Grad zur Seite, Lende halb."""
    from lib import tilt
    t, th = tilt(p, gy=rho), tilt(p, gy=rho / 2)
    q = dict(p)
    for b in ('chest', 'upperchest', 'neck', 'head', 'clavL', 'clavR'):
        q[b] = t[b]
    q['spine'] = th['spine']
    return q


def oa_arms(p, t):
    """Rechts Kettlebell gestreckt senkrecht über der Schulter; links t = 0 seitlich 30° abgespreizt, t = 1 locker
    vor dem linken Knie."""
    p = OL['kb_up_arm'](p, 'R', 0.70, out=0.0)
    f = fk(p, ROOT0)
    S = f['upperarmL'][0]
    a = math.radians(30.0)
    side = [S[0] + 0.58 * math.sin(a), S[1], S[2] - 0.58 * math.cos(a)]
    K = f['shinL'][0]
    knee = [K[0] + 0.02, K[1] - 0.10, K[2] + 0.02]
    g = [side[i] + (knee[i] - side[i]) * t for i in range(3)]
    return hand_to(p, 'L', g, (0.6, 0.3, -0.3), hand=[0.3, 0.0, -1.0])


def oa_pose(knee, lean, kx, roll, t):
    def f(h):
        p = bx_body(knee, lean, h, kx, x=OA_X, out=OA_OUT, head=-lean)
        p = roll_chest(p, roll)
        return oa_arms(p, t)

    def err(q):
        return fk(q, ROOT0)['handR'][0][1] - SQ_Y
    h0, h1 = 0.0, 0.10
    e0, e1 = err(f(h0)), err(f(h1))
    for _ in range(8):
        if abs(e1) < 1e-4 or e1 == e0:
            break
        h0, h1, e0 = h1, h1 - e1 * (h1 - h0) / (e1 - e0), e1
        e1 = err(f(h1))
    return f(h1)


oa_pose = _memo(oa_pose)


OA_TOP = (4.0, 0.0, 0.40, 0.0)
OA_LOW = (130.0, 15.0, 0.55, 5.0)


def oa_at(s):
    return oa_pose(*[OA_TOP[i] + (OA_LOW[i] - OA_TOP[i]) * s for i in range(4)], s)


def oa_poses():
    keys = [(0, 'T', oa_at(0.0))]
    for f in range(6, 48, 6):
        keys.append((f, 'D%d' % f, oa_at(0.5 - 0.5 * math.cos(math.pi * f / 48))))
    B = oa_at(1.0)
    keys += [(48, 'B', B), (72, 'B1', B)]
    for f in range(78, 101, 6):
        keys.append((f, 'U%d' % f, oa_at(0.5 + 0.5 * math.cos(math.pi * (f - 72) / 29))))
    keys.append((101, 'T1', keys[0][2]))
    return timed(keys, 110)


_OA, _OA_KEYS = oa_poses()
mv('ex-one-arm-overhead-kettlebell-squats', _OA,
   ('Kettlebell 12 kg (blau) rechts über dem Kopf: Arm senkrecht über der Schulter, Handfläche nach vorn, Kugel hinten '
    'am Unterarm; linker Arm seitlich 30° abgespreizt; Fersen 45 cm, Fußspitzen 20° außen.',
    {'D24': 'Absenken: Knie nach vorn über die Zehen, Becken nach hinten, Rumpf neigt sich vor und leicht nach links; '
            'die Kettlebell bleibt senkrecht über der Fußmitte.',
     'B': 'Unten: Knie 130°, Rumpf 15° vor und 5° nach links, Hüftgelenk 41 cm, Hand 144 cm; linker Arm locker vor '
          'dem linken Knie; 1 s Pause.',
     'U84': 'Aufstehen, der Arm bleibt senkrecht.'},
    'Arm gestreckt, Ellbogen verriegelt, Handgelenk gerade, Blick geradeaus.',
    'Arm wandert vor den Kopf; Ellbogen beugt.'),
   seq_of(_OA_KEYS),
   {'cam': [-1.6, -2.9, 1.20], 'target': [0.0, 0.0, 1.00], 'lens': 30},
   props=__import__('ablauf_carry').kb_rack_props('R', OL['KB_BLUE']),
   soll={'B': {'knieR': (130, 2), 'rumpf': (15, 2), 'schultern_quer': (5, 1.5)}, 'T': {'knieR': (4, 2)}})


# ---------- #2360 Bulgarische Kniebeuge mit Langhantel ----------
# Langhantel 2 × 10 kg auf dem oberen Trapez, Hände 75 cm; Rücken zur Flachbank (44 cm), linker Spann auf dem Polster
# (ablauf_lunge.bulgarian_low). Senkrecht nach unten bis rechtes Knie 95° (Oberschenkel waagerecht), Rumpf 0 → 10° vor,
# linkes Knie 12 cm über dem Boden; die Füße bleiben, das Becken sinkt senkrecht (bulgarian_top je Kniewinkel).
OB_LOW, OB_ANK = LU.bulgarian_low('R', knee=95.0, gap=0.12, lean=10.0)
OB_EDGE = OB_ANK[1] - 0.04            # Vorderkante des Polsters 4 cm vor dem linken Sprunggelenk
OB_PLATE = (0.225, 0.02, '#24272F')   # 10 kg Guss, Ø 45 cm


def ob_at(s):
    if s >= 1.0:
        p = OB_LOW
    else:
        k = 5.0 + 90.0 * s
        p = LU.bulgarian_top(OB_LOW, 'R', k, lean=10.0 * s)
    return LU.with_back_bar(p, 'BB', 0.375)


def ob_poses():
    keys = [(0, 'T', ob_at(0.0))]
    for f in range(6, 48, 6):
        keys.append((f, 'D%d' % f, ob_at(0.5 - 0.5 * math.cos(math.pi * f / 48))))
    B = ob_at(1.0)
    keys += [(48, 'B', B), (53, 'B1', B)]
    for f in range(59, 86, 6):
        keys.append((f, 'U%d' % f, ob_at(0.5 + 0.5 * math.cos(math.pi * (f - 53) / 33))))
    keys.append((86, 'T1', keys[0][2]))
    return timed(keys, 96)


_OB, _OB_KEYS = ob_poses()
mv('ex-one-leg-barbell-squat', _OB,
   ('Langhantel 2 × 10 kg auf dem oberen Trapez, Hände 75 cm; Rücken zur Flachbank (44 cm): rechter Fuß vorn, Ferse '
    '89 cm vor der Polsterkante; linker Spann auf dem Polster; Rumpf senkrecht, Becken gerade.',
    {'D24': 'Absenken senkrecht nach unten, der Rumpf neigt sich leicht vor.',
     'B': 'Unten: rechtes Knie 95° (Oberschenkel waagerecht), Rumpf 10° vor, linkes Knie 96° und 12 cm über dem Boden; '
          'Hüftgelenk 49 cm, Stange 102 cm.',
     'U65': 'Aufstehen mit Druck über die rechte Ferse.'},
    'Hinterer Fuß auf der Bank, vordere Ferse, Becken waagrecht.',
    'Vorderes Knie nach innen; Rumpf dreht.'),
   seq_of(_OB_KEYS),
   {'cam': [-3.0, -1.6, 0.90], 'target': [0.0, 0.40, 0.75], 'lens': 32},
   props=_GR.langhantel('BB', scheibe=OB_PLATE) + _GR.flachbank(0.0, OB_EDGE + 0.61, 0.44),
   soll={'B': {'knieR': (95, 2), 'rumpf': (10, 2)}, 'T': {'knieR': (5, 2)}})


# ---------- #2361 Überkopfkniebeuge ----------
# Langhantel mit 2 × 10-kg-Bumpern im Reißgriff (Hände 120 cm) gestreckt über dem Kopf, über der Fußmitte; Fersen 50 cm,
# Fußspitzen 20° außen. Absenken bis Knie 120°, Rumpf 22° vor; die Knie gehen über die Zehen, die Arme weiter nach
# hinten, bis die Schultergelenke 2 cm vor der Stange stehen. 2,2 s ab, 0,2 s Umkehr, 1,6 s auf, 0,4 s oben.
OV_X, OV_OUT = 0.25, 20.0


def ov_pose(knee, lean, kx, fwd):
    """Überkopfkniebeuge: Stange mit gestreckten Armen über der Fußmitte, Schultergelenke fwd vor ihr (Becken per
    Sekante)."""
    def f(h):
        return OL['lb_over'](bx_body(knee, lean, h, kx, x=OV_X, out=OV_OUT, head=-lean * 0.5), SQ_Y, OL['SN_GX'])

    def err(q):
        S = [joint(q, 'upperarm' + sd) for sd in 'LR']
        return (S[0][1] + S[1][1]) / 2 - (SQ_Y - fwd)
    h0, h1 = 0.0, 0.10
    e0, e1 = err(f(h0)), err(f(h1))
    for _ in range(8):
        if abs(e1) < 1e-4 or e1 == e0:
            break
        h0, h1, e0 = h1, h1 - e1 * (h1 - h0) / (e1 - e0), e1
        e1 = err(f(h1))
    return f(h1)


ov_pose = _memo(ov_pose)


OV_TOP = (4.0, 0.0, 0.40, 0.0)
OV_LOW = (120.0, 22.0, 0.60, 0.02)


def ov_at(s):
    return ov_pose(*[OV_TOP[i] + (OV_LOW[i] - OV_TOP[i]) * s for i in range(4)])


def ov_poses():
    keys = [(0, 'T', ov_at(0.0))]
    for f in range(6, 53, 6):
        keys.append((f, 'D%d' % f, ov_at(0.5 - 0.5 * math.cos(math.pi * f / 53))))
    B = ov_at(1.0)
    keys += [(53, 'B', B), (58, 'B1', B)]
    for f in range(64, 96, 6):
        keys.append((f, 'U%d' % f, ov_at(0.5 + 0.5 * math.cos(math.pi * (f - 58) / 38))))
    keys.append((96, 'T1', keys[0][2]))
    return timed(keys, 106)


_OV, _OV_KEYS = ov_poses()
mv('ex-overhead-squat', _OV,
   ('Langhantel mit 2 × 10-kg-Bumpern gestreckt über dem Kopf, Reißgriff (Hände 120 cm), Stange 186 cm über der '
    'Fußmitte, knapp hinter der Ohrlinie; Fersen 50 cm, Fußspitzen 20° außen.',
    {'D24': 'Absenken: Knie nach vorn über die Zehen, Becken nach hinten, Rumpf neigt sich vor; die Arme gehen im '
            'Schultergelenk weiter nach hinten, die Stange bleibt über der Fußmitte.',
     'B': 'Unten: Knie 120°, Rumpf 22° vor, Hüftgelenk 46 cm, Stange 135 cm (Schultergelenke 92 cm); kurze Umkehr.',
     'U76': 'Aufrichten, die Stange drückt nach oben und bleibt über der Fußmitte.'},
    'Arme gestreckt, Ellbogen verriegelt, Fersen.',
    'Stange wandert vor den Kopf; Ellbogen beugen; Rumpf kippt.'),
   seq_of(_OV_KEYS),
   {'cam': [-2.6, -3.8, 1.30], 'target': [0.0, 0.0, 1.05], 'lens': 30},
   props=_GR.langhantel('BB', scheibe=OL['CP_PLATE']),
   soll={'B': {'knieR': (120, 2), 'rumpf': (22, 2), 'ellbogenR': (2, 3)}, 'T': {'knieR': (4, 2)}})


# ---------- #2362 Hack Squat mit Pause ----------
# Wie #2340, unten Knie 110° (Schlitten 37 cm tiefer), 1,6 s völlig still. 5,6 s.
HP2_LOW = 0.3696                       # Knie 110° (Bisektion)


def hq_at(s):
    return hn_pose(HM_TOP + (HP2_LOW - HM_TOP) * s, HM_ANK, HM_OUT, 0.3)


def hq_poses():
    keys = [(0, 'T', hq_at(0.0))]
    for f in range(4, 48, 4):
        keys.append((f, 'D%d' % f, hq_at(0.5 - 0.5 * math.cos(math.pi * f / 48))))
    B = hq_at(1.0)
    keys += [(48, 'B', B), (86, 'B1', B)]
    for f in range(90, 125, 4):
        keys.append((f, 'U%d' % f, hq_at(0.5 + 0.5 * math.cos(math.pi * (f - 86) / 39))))
    keys.append((125, 'T1', keys[0][2]))
    return timed(keys, 134)


_HQ, _HQ_KEYS = hq_poses()
mv('ex-pause-hack-squats', _HQ,
   ('Hackenschmidt-Maschine, je 2 × 20 kg: Rücken flach am Polster (45° zurück), Schultern unter den Polstern, Hände an '
    'den Seitengriffen; Füße in der Plattenmitte, Fersen 40 cm, Fußspitzen 15° außen; Knie 5°.',
    {'D24': 'Absenken: der Schlitten gleitet die Schiene hinab.',
     'B': 'Unten: Schlitten 37 cm tiefer, Knie 110°, Hüfte 56°; 1,6 s völlig still, die Spannung bleibt.',
     'U106': 'Hochdrücken.'},
    'Alles in der Pause.',
    'Wippen in der Pause.'),
   seq_of(_HQ_KEYS),
   {'cam': [-2.5, -2.5, 1.40], 'target': [0.0, -0.10, 0.75], 'lens': 30},
   props=hm_props(), ground='none',
   soll={'B': {'knieR': (110, 2)}, 'T': {'knieR': (5, 2)}})



# ---------- #2363 Pendel-Kniebeuge ----------
# Pendel-Kniebeuge: Rücken- und Schulterpolster sitzen am langen Pendelarm, der sich um eine Achse unten vor der Person
# dreht; der Rumpf liegt am Polster und dreht sich mit dem Arm (15° → 30° zurück). Fußplatte 25 cm hoch, 15° geneigt,
# Fersen 40 cm, Fußspitzen 15° außen. Die Achse liegt so, dass die Drehung um 15° die Hüfte von Knie 5° bis Knie 125°
# (Hüftgelenk 40 cm über der Platte) führt: 56 cm hoch, 181 cm vor den Sprunggelenken; Hüfte auf dem Bogen 2,0 m.
PD_PLATE_Z, PD_TILT = 0.25, 15.0
PD_X, PD_OUT = 0.20, 15.0
PD_PHI = 15.0


def pd_rot(pt, A, phi):
    """Punkt (y, z) um A um phi Grad drehen (positiv: Polster nach unten hinten)."""
    a = math.radians(phi)
    dy, dz = pt[0] - A[0], pt[1] - A[1]
    return (A[0] + dy * math.cos(a) + dz * math.sin(a), A[1] - dy * math.sin(a) + dz * math.cos(a))
PD_ANK_Z = PD_PLATE_Z + 0.088
PD_HT = (0.10, 1.17378)                    # Hüfte oben: 10 cm hinter dem Sprunggelenk, Knie 5° (Bisektion)
PD_A = (-1.8141, 0.5618)                   # Drehachse: unten Knie 125°, Hüfte 40 cm über der Platte (Newton)


def pd_foot(sx):
    a = math.radians(PD_TILT)
    o = math.radians(PD_OUT)
    return [sx * math.sin(o) * math.cos(a), -math.cos(o) * math.cos(a), math.sin(a)]


def pd_body(t, lean0=-15.6, k=1.05):
    phi = PD_PHI * t
    hy, hz = pd_rot(PD_HT, PD_A, phi)
    p = body((0.0, hy, hz), lean0 - k * phi, head=lean0 - k * phi)
    for sd, sx in (('L', 1), ('R', -1)):
        fd = pd_foot(sx)
        p = ankle_to(p, sd, [sx * PD_X, 0.0, PD_ANK_Z], pole=(sx * 0.3, -1.0, 0.3), foot=fd)
        p['foot' + sd] = dir_to('foot' + sd, fd)
    return p


def pd_frame_points():
    """Teile des Pendelarms in der oberen Lage (Welt), aus der Lage von Hüfte und Schultern abgeleitet."""
    p = pd_body(0.0)
    H = [(joint(p, 'thighL')[i] + joint(p, 'thighR')[i]) / 2 for i in range(3)]
    S = [(joint(p, 'upperarmL')[i] + joint(p, 'upperarmR')[i]) / 2 for i in range(3)]
    u = [0.0, S[1] - H[1], S[2] - H[2]]
    n_ = math.hypot(u[1], u[2])
    u = [0.0, u[1] / n_, u[2] / n_]
    n = [0.0, u[2], -u[1]]                      # nach hinten (vom Rücken weg)

    def at(base, a, b, x=0.0):
        return [x, base[1] + u[1] * a + n[1] * b, base[2] + u[2] * a + n[2] * b]
    pts = {'PDT': at(S, 0.10, 0.14), 'PDB': at(H, -0.10, 0.14), 'ARM': at(H, 0.15, 0.24),
           'HN': at(H, 0.05, 0.40)}
    for sd, sx in (('L', 1), ('R', -1)):
        pts['SP%s0' % sd] = at(S, 0.09, 0.10, sx * 0.11)
        pts['SP%s1' % sd] = at(S, 0.09, -0.08, sx * 0.11)
        pts['GR%s0' % sd] = at(S, -0.10, 0.12, sx * 0.30)
        pts['GR%s1' % sd] = at(S, -0.10, -0.06, sx * 0.30)
    return pts


PD_PTS = pd_frame_points()


def pd_pose(t):
    p = pd_body(t)
    phi = PD_PHI * t
    for k, v in PD_PTS.items():
        y, z = pd_rot((v[1], v[2]), PD_A, phi)
        p.update({k + 'x': v[0], k + 'y': y, k + 'z': z})
    for sd, sx in (('L', 1), ('R', -1)):
        g = [p['GR%s1x' % sd], (p['GR%s0y' % sd] + p['GR%s1y' % sd]) / 2, (p['GR%s0z' % sd] + p['GR%s1z' % sd]) / 2]
        p = hand_to(p, sd, g, (sx * 0.6, 0.3, -0.6), hand=[-sx * 0.3, 0.0, 1.0])
    return p


def pd_props():
    out = []
    for x in (-0.10, 0.0, 0.10):                                                # Rückenpolster
        out.append(_GR.rohr({'at': 'p:PDT', 'off': [x, 0.0, 0.0]}, {'at': 'p:PDB', 'off': [x, 0.0, 0.0]}, 0.055,
                            _GR.POLSTER))
    for sd in 'LR':                                                             # Schulterpolster, Griffe
        out.append(_GR.rohr({'at': 'p:SP%s0' % sd}, {'at': 'p:SP%s1' % sd}, 0.055, _GR.POLSTER))
        out.append(_GR.rohr({'at': 'p:GR%s0' % sd}, {'at': 'p:GR%s1' % sd}, 0.016, '#2A2E37'))
    for x in (-0.40, 0.40):                                                     # Pendelarm: zwei Rohre außen
        out.append(_GR.rohr({'at': 'p:ARM', 'off': [x, 0.0, 0.0]}, [x, PD_A[0], PD_A[1]], 0.035, _GR.METALL, 0.6))
    out.append(_GR.rohr({'at': 'p:ARM', 'off': [-0.40, 0.0, 0.0]}, {'at': 'p:ARM', 'off': [0.40, 0.0, 0.0]}, 0.035))
    out.append(_GR.rohr({'at': 'p:PDT'}, {'at': 'p:ARM'}, 0.03))
    for sx in (-1, 1):                                                          # Horn mit 2 × 20 kg
        out.append(_GR.rohr({'at': 'p:HN', 'off': [sx * 0.12, 0.0, 0.0]}, {'at': 'p:HN', 'off': [sx * 0.40, 0.0, 0.0]},
                            0.025, _GR.METALL, 0.7))
        for k in range(2):
            out.append(_GR.rohr({'at': 'p:HN', 'off': [sx * (0.22 + 0.05 * k), 0.0, 0.0]},
                                {'at': 'p:HN', 'off': [sx * (0.26 + 0.05 * k), 0.0, 0.0]}, 0.225, '#24272F'))
    out.append(_GR.rohr([-0.46, PD_A[0], PD_A[1]], [0.46, PD_A[0], PD_A[1]], 0.04, _GR.METALL, 0.7))   # Achse
    for x in (-0.46, 0.46):                                                     # Ständer und Rahmen
        out.append(_GR.rohr([x, PD_A[0], PD_A[1]], [x, PD_A[0], 0.03], 0.04))
        out.append(_GR.rohr([x, PD_A[0], 0.03], [x, 0.35, 0.03], 0.035))
    a = math.radians(PD_TILT)                                                   # Fußplatte 60 × 50 cm, 15° geneigt
    c = [0.0, -0.06, PD_PLATE_Z - 0.01]
    out.append({'t': 'box', 'loc': c, 'scale': [0.30, 0.25, 0.02], 'rot': PD_TILT, 'color': '#3A3F4A'})
    out.append(_GR.quader(-0.30, 0.30, -0.28, 0.16, 0.0, PD_PLATE_Z - 0.10, _GR.SCHWARZ))
    return out


def pd_poses():
    keys = [(0, 'T', pd_pose(0.0))]
    for f in range(4, 53, 4):
        keys.append((f, 'D%d' % f, pd_pose(0.5 - 0.5 * math.cos(math.pi * f / 53))))
    B = pd_pose(1.0)
    keys += [(53, 'B', B), (58, 'B1', B)]
    for f in range(62, 96, 4):
        keys.append((f, 'U%d' % f, pd_pose(0.5 + 0.5 * math.cos(math.pi * (f - 58) / 38))))
    keys.append((96, 'T1', keys[0][2]))
    return timed(keys, 106)


_PD, _PD_KEYS = pd_poses()
mv('ex-pendular-hack', _PD,
   ('Pendel-Kniebeuge, je 2 × 20 kg am Horn: Rücken am Polster, Rumpf 15° zurück, Schulterpolster auf den Schultern, '
    'Hände an den Griffen neben den Schultern; Füße mittig auf der Fußplatte (25 cm hoch, 15° geneigt), Fersen 40 cm, '
    'Fußspitzen 15° außen; Knie 5°.',
    {'D28': 'Absenken: das Polster schwingt auf dem Bogen um die Achse vorn unten nach unten und hinten; der Rumpf '
            'neigt sich mit.',
     'B': 'Unten: Knie 125°, Rumpf 30° zurück, Hüftgelenk 40 cm über der Platte; Schultern 56 cm tiefer und 22 cm '
          'weiter hinten.',
     'U78': 'Hochdrücken, das Polster schwingt zurück.'},
    'Rücken am Polster, Füße.',
    'Gerade Schlittenbahn; Fersen heben.'),
   seq_of(_PD_KEYS),
   {'cam': [-3.6, -1.0, 1.20], 'target': [0.0, -0.70, 0.85], 'lens': 30},
   props=pd_props(), ground='none',
   soll={'B': {'knieR': (125, 2), 'rumpf': (-30, 2)}, 'T': {'knieR': (5, 2), 'rumpf': (-15, 2)}})


# ---------- #2364 Pendel-Kniebeuge (Pendulum Squat) ----------
# Gleiche Maschine wie #2363; der Arm dreht 13,85°: Knie 5 → 120°, Rumpf 15 → 28,6° zurück. 4,0 s mit kurzer Umkehr.
PS2_T = 13.85 / PD_PHI                   # Knie 120° (Bisektion)


def ps2_poses():
    keys = [(0, 'T', pd_pose(0.0))]
    for f in range(4, 48, 4):
        keys.append((f, 'D%d' % f, pd_pose(PS2_T * (0.5 - 0.5 * math.cos(math.pi * f / 48)))))
    B = pd_pose(PS2_T)
    keys += [(48, 'B', B), (53, 'B1', B)]
    for f in range(57, 86, 4):
        keys.append((f, 'U%d' % f, pd_pose(PS2_T * (0.5 + 0.5 * math.cos(math.pi * (f - 53) / 33)))))
    keys.append((86, 'T1', keys[0][2]))
    return timed(keys, 96)


_PS2, _PS2_KEYS = ps2_poses()
mv('ex-pendulum-squat', _PS2,
   ('Pendel-Kniebeuge, je 2 × 20 kg am Horn: Rücken und Kopf am Polster, Rumpf 15° zurück, Schulterpolster auf den '
    'Schultern, Hände an den Griffen; Füße in der Plattenmitte, Fersen 40 cm; Knie 5°.',
    {'D24': 'Absenken: das Polster schwingt auf dem Bogen nach unten und hinten.',
     'B': 'Unten: Knie 120°, Rumpf 28,6° zurück; Schultern 52 cm tiefer und 21 cm weiter hinten; kurze Umkehr.',
     'U69': 'Hochdrücken.'},
    'Kopf an der Stütze, Rücken am Polster.',
    'Kopf vor gezogen; Fersen heben.'),
   seq_of(_PS2_KEYS),
   {'cam': [-3.6, -1.0, 1.20], 'target': [0.0, -0.70, 0.85], 'lens': 30},
   props=pd_props(), ground='none',
   soll={'B': {'knieR': (120, 2), 'rumpf': (-28.6, 2)}, 'T': {'knieR': (5, 2), 'rumpf': (-15, 2)}})


# ---------- #2365 Pin Squat ----------
# Kniebeuge im Power Rack (Haken 137 cm) bis auf die Sicherheitsablagen: Knie 110°, Rumpf 40° vor, Hüftgelenk 52 cm;
# die Stange (Mitte 92 cm) liegt dann auf den Ablagen (Oberkante 90 cm). 2 s halten, aus dem Stillstand aufrichten.
PN_LOW = (110.0, 40.0)
PN_ABLAGE = 0.916 - 0.014 - 0.02      # Stangenmitte unten − Stangenradius − Ablagenradius


def pn_poses():
    T = sq_back(*FS_TOP)
    B = sq_back(*PN_LOW)
    keys = [(0, 'T', T)] + sq_path(0, 48, FS_TOP, PN_LOW, step=6, name='D')[1:] + [(48, 'B', B), (96, 'B1', B)] + \
        sq_path(96, 120, PN_LOW, FS_TOP, step=6, name='U')[1:] + [(120, 'T1', T)]
    return timed(keys, 130)


_PN, _PN_KEYS = pn_poses()
mv('ex-pin-squat', _PN,
   ('Langhantel 2 × 20 kg im Power Rack (Haken 137 cm, Sicherheitsablagen 88 cm); Fersen 40 cm auseinander, '
    'Fußspitzen 15° außen; Stange auf dem oberen Trapez über der Fußmitte (147 cm), Obergriff, Hände 75 cm.',
    {'D24': 'Absenken wie bei der Kniebeuge: Becken nach hinten, Knie in Richtung der Fußspitzen.',
     'B': 'Unten: Knie 110°, Rumpf 40° vor, Hüftgelenk 52 cm; die Stange (92 cm) setzt ohne Schlag auf beiden '
          'Ablagen auf.',
     'B1': 'Halten 2 s: Stange liegt auf, bleibt aber auf dem Rücken, der Körper bleibt gespannt.',
     'U108': 'Aus dem Stillstand ohne Schwung aufrichten, die Stange hebt senkrecht ab.'},
    'Rumpfwinkel während des Haltens, Füße.',
    'Stange fällt auf die Ablagen; Körper löst sich von der Stange.'),
   seq_of(_PN_KEYS),
   {'cam': [-2.0, -3.4, 1.00], 'target': [0.0, 0.0, 0.85], 'lens': 30},
   props=_GR.langhantel('BB', scheibe=SQ_PLATE) + _GR.rack(0.0, -0.55, haken=1.37, ablage=PN_ABLAGE),
   soll={'B': {'knieR': (110, 2), 'rumpf': (40, 2)}, 'T': {'knieR': (4, 2)}})


# ---------- #2366 Plié-Kniebeuge mit Kurzhantel ----------
# Fersen 80 cm, Fußspitzen 45° außen; eine Kurzhantel 20 kg (38 cm) hängt senkrecht zwischen den Beinen, beide Hände
# umfassen den oberen Kopf von unten, Arme gestreckt. Absenken in 2,0 s bis Knie 100° (Oberschenkel waagrecht), Rumpf
# 10° vor, Knie über die Fußspitzen nach außen: Hüftgelenk 87 → 52 cm; die Hantel sinkt 36 cm (Unterkante 54 → 18 cm).
PL_X, PL_OUT, PL_KX = 0.40, 45.0, 2.5
PL_DB = (0.38, 0.11, 0.065)


def pl_db(p, fwd=0.0):
    from ablauf_carry import arm_exact, _arm_len
    SL, SR = joint(p, 'upperarmL'), joint(p, 'upperarmR')
    y = (SL[1] + SR[1]) / 2 - fwd
    q = dict(p)
    zs = []
    for sd, sx, S in (('L', 1, SL), ('R', -1, SR)):
        r = _arm_len(sd) - 1e-4
        hx = sx * 0.035
        dz = math.sqrt(r * r - (S[0] - hx) ** 2 - (S[1] - y) ** 2)
        zs.append(S[2] - dz)
    z = max(zs)
    for sd, sx in (('L', 1), ('R', -1)):
        q = arm_exact(q, sd, [sx * 0.035, y, z], [sx * 1.0, -0.3, 0.0])
    q.update(DBx=0.0, DBy=y, DBz=z + 0.03 - (PL_DB[0] / 2 - PL_DB[1]))
    return q


def pl_pose(knee, lean, hy):
    return pl_db(bx_body(knee, lean, hy, PL_KX, x=PL_X, out=PL_OUT))


pl_pose = _memo(pl_pose)
PL_TOP, PL_LOW = (10.0, 0.0, 0.0), (100.0, 10.0, 0.0)


def pl_path(f0, f1, a, b, step=6, name='D'):
    out = []
    for f in range(f0, f1, step):
        s = 0.5 - 0.5 * math.cos(math.pi * (f - f0) / (f1 - f0))
        out.append((f, '%s%d' % (name, f), pl_pose(*[a[i] + (b[i] - a[i]) * s for i in range(3)])))
    return out


def pl_poses():
    T, B = pl_pose(*PL_TOP), pl_pose(*PL_LOW)
    keys = [(0, 'T', T)] + pl_path(0, 48, PL_TOP, PL_LOW)[1:] + [(48, 'B', B), (53, 'B1', B)] + \
        pl_path(53, 86, PL_LOW, PL_TOP, name='U')[1:] + [(86, 'T1', T)]
    return timed(keys, 96)


def pl_props():
    a, h, r = PL_DB[0] / 2, PL_DB[1], PL_DB[2]

    def at(d):
        return {'at': 'p:DB', 'off': [0.0, 0.0, d]}
    return [_GR.rohr(at(-a + h), at(a - h), 0.0165, '#8A8F99', 1.0), _GR.rohr(at(-a), at(-a + h), r, '#24272F'),
            _GR.rohr(at(a - h), at(a), r, '#24272F')]


_PL, _PL_KEYS = pl_poses()
mv('ex-plie-dumbbell-squat', _PL,
   ('Fersen 80 cm auseinander, Fußspitzen 45° außen, Knie 10°; eine Kurzhantel 20 kg (38 cm) hängt senkrecht zwischen '
    'den Beinen, beide Hände umfassen den oberen Kopf von unten, Arme gestreckt; Unterkante 54 cm über dem Boden.',
    {'D24': 'Senkrecht absenken, die Knie gehen über die Fußspitzen nach außen.',
     'B': 'Unten: Knie 100°, Oberschenkel waagrecht, Rumpf 10° vor, Hüftgelenk 52 cm; Knie 98 cm auseinander; '
          'Hantel-Unterkante 18 cm über dem Boden.',
     'U71': 'Über die Fersen aufstehen bis Knie 10°.'},
    'Arme gestreckt (Haken), Rumpf aufrecht.',
    'Hantel berührt den Boden; Knie nach innen.'),
   seq_of(_PL_KEYS),
   {'cam': [-1.0, -3.6, 0.80], 'target': [0.0, 0.0, 0.65], 'lens': 35},
   props=pl_props(),
   soll={'B': {'knieR': (100, 2), 'rumpf': (10, 2)}, 'T': {'knieR': (10, 2)}})


# ---------- #2367 Prisoner Squat ----------
# Ohne Gerät: Fersen 30 cm, Fußspitzen gerade; Finger am Hinterkopf verschränkt, Ellbogen seitlich in der
# Schulterlinie. Absenken in 1,6 s bis Knie 115°, Rumpf 20° vor, Becken 10 cm zurück, Knie 6 cm nach außen:
# Hüftgelenk 93 → 52 cm; aufstehen in 1,2 s.
PR_X, PR_OUT, PR_KX = 0.15, 0.0, 0.3
PR_TOP, PR_LOW = (4.0, 0.0, 0.0), (115.0, 20.0, 0.10)


def pr_hands(p):
    from ablauf_lib import hand_body
    for sd in 'LR':
        p = hand_body(p, sd, (-0.09, 0.22, 0.03), (-0.2, 0.0, 1.0), hand=(0.2, 0.5, -0.8))
    return p


def pr_pose(knee, lean, hy):
    return pr_hands(bx_body(knee, lean, hy, PR_KX, x=PR_X, out=PR_OUT))


pr_pose = _memo(pr_pose)


def pr_path(f0, f1, a, b, step=5, name='D'):
    out = []
    for f in range(f0, f1, step):
        s = 0.5 - 0.5 * math.cos(math.pi * (f - f0) / (f1 - f0))
        out.append((f, '%s%d' % (name, f), pr_pose(*[a[i] + (b[i] - a[i]) * s for i in range(3)])))
    return out


def pr_poses():
    T, B = pr_pose(*PR_TOP), pr_pose(*PR_LOW)
    keys = [(0, 'T', T)] + pr_path(0, 38, PR_TOP, PR_LOW)[1:] + [(38, 'B', B), (41, 'B1', B)] + \
        pr_path(41, 70, PR_LOW, PR_TOP, name='U')[1:] + [(70, 'T1', T)]
    return timed(keys, 77)


_PR, _PR_KEYS = pr_poses()
mv('ex-prisoner-squat', _PR,
   ('Ohne Gerät: Fersen 30 cm (hüftbreit), Fußspitzen gerade; Finger hinter dem Hinterkopf verschränkt, Ellbogen '
    'seitlich in der Schulterlinie, Brust hoch.',
    {'D20': 'Absenken: Becken zurück, Knie nach vorn und leicht nach außen, Rumpf neigt sich vor.',
     'B': 'Unten: Knie 115°, Rumpf 20° vor, Hüftgelenk 52 cm, Becken 10 cm zurück; Ellbogen bleiben seitlich.',
     'U56': 'Aufstehen, Hände bleiben am Kopf.'},
    'Hände am Kopf, Ellbogen hinten in der Schulterlinie, Fersen.',
    'Kopf nach vorn ziehen; Rundrücken.'),
   seq_of(_PR_KEYS),
   {'cam': [-1.6, -2.8, 1.00], 'target': [0.0, 0.0, 0.85], 'lens': 40},
   soll={'B': {'knieR': (115, 2), 'rumpf': (20, 2)}, 'T': {'knieR': (4, 2)}})


# ---------- #2368 Box Squat mit Bändern von oben ----------
# Wie Box Squat (#2322); je Seite ein schwarzes Loop-Band um den oberen Längsholm des Racks (228 cm), senkrecht über
# der Hülse hinunter: oben 85 cm lang, gerade gespannt; auf der Box (Stange 84 cm) 144 cm, zieht nach oben.
mv('ex-reverse-band-box-squat', _BX,
   ('Langhantel 2 × 20 kg im Power Rack (Haken 137 cm), Box 43,5 cm hoch hinter der Figur; je Seite ein schwarzes '
    'Loop-Band vom oberen Holm des Racks (228 cm) senkrecht hinunter um die Hülse, oben gerade gespannt; Fersen 70 cm '
    'auseinander, Fußspitzen 30° außen; Stange auf dem oberen Trapez über der Fußmitte (143 cm), Hände 85 cm.',
    {'D24': 'Absenken auf die Box: Becken nach hinten, Knie nach außen, Schienbeine senkrecht; die Bänder dehnen sich '
            'und ziehen die Stange nach oben.',
     'B': 'Auf der Box: Knie 95°, Hüfte 115°, Rumpf 50° vor; Stange 84 cm, Bänder 144 cm lang.',
     'U78': 'Aufstehen: unten leichter und schneller, oben voll belastet.'},
    'Schienbeine senkrecht, Bänder bleiben senkrecht.',
    'Band seitlich schräg; Federn von der Box.'),
   seq_of(_BX_KEYS),
   {'cam': [-2.0, -3.6, 1.20], 'target': [0.0, 0.0, 1.05], 'lens': 28},
   props=bx_props(*_GR.rack_band_oben('BB'), innen=0.69),
   soll={'B': {'knieR': (BX_LOW[0], 2), 'huefteR': (115, 2), 'rumpf': (50, 2)}, 'T': {'knieR': (4, 2)}})


# ---------- #2369 Power-Kniebeuge mit Bändern von oben ----------
# Low Bar (Stange 6 cm hinter und 1 cm unter der Mitte der Schultergelenke, auf dem hinteren Deltamuskel), Fersen 70 cm,
# Fußspitzen 30° außen, Hände 85 cm; Stange über der Fußmitte (Becken per Sekante). Absenken in 2,2 s bis Knie 105°,
# Rumpf 50° vor, Hüfte 120°: Hüftgelenk 89 → 45 cm, 24 cm zurück, Stange 137 → 73 cm. Bänder wie #2368.
PW_X, PW_OUT, PW_GX, PW_UP = 0.35, 30.0, 0.425, -0.01


def pw_back(knee, lean, kx):
    def f(h):
        return lb_back(bx_body(knee, lean, h, kx, x=PW_X, out=PW_OUT), PW_GX, 0.06, PW_UP)
    h0, h1 = 0.10, 0.14
    e0, e1 = f(h0)['BBy'] - SQ_Y, f(h1)['BBy'] - SQ_Y
    for _ in range(6):
        if abs(e1) < 1e-4 or e1 == e0:
            break
        h0, h1, e0 = h1, h1 - e1 * (h1 - h0) / (e1 - e0), e1
        e1 = f(h1)['BBy'] - SQ_Y
    return f(h1)


pw_back = _memo(pw_back)
PW_TOP, PW_LOW = (4.0, 10.0, 0.6), (105.0, 50.0, 1.3)


def pw_path(f0, f1, a, b, step=6, name='D'):
    out = []
    for f in range(f0, f1, step):
        t = 0.5 - 0.5 * math.cos(math.pi * (f - f0) / (f1 - f0))
        out.append((f, '%s%d' % (name, f), pw_back(*[a[i] + (b[i] - a[i]) * t for i in range(3)])))
    return out


def pw_poses():
    T, B = pw_back(*PW_TOP), pw_back(*PW_LOW)
    keys = [(0, 'T', T)] + pw_path(0, 53, PW_TOP, PW_LOW)[1:] + [(53, 'B', B), (58, 'B1', B)] + \
        pw_path(58, 96, PW_LOW, PW_TOP, name='U')[1:] + [(96, 'T1', T)]
    return timed(keys, 106)


_PW, _PW_KEYS = pw_poses()
mv('ex-reverse-band-power-squat', _PW,
   ('Langhantel 2 × 20 kg im Power Rack (Haken 132 cm, Sicherheitsablagen 60 cm); je Seite ein schwarzes Loop-Band vom '
    'oberen Holm (228 cm) senkrecht hinunter um die Hülse; Fersen 70 cm, Fußspitzen 30° außen; Stange tief auf dem '
    'hinteren Deltamuskel (Low Bar, 137 cm) über der Fußmitte, Hände 85 cm, Handgelenke gerade.',
    {'D24': 'Absenken: Becken weit nach hinten, Knie nach außen, Rumpf neigt sich vor; die Bänder dehnen sich.',
     'B': 'Unten: Knie 105°, Hüfte 120°, Rumpf 50° vor; Hüftgelenk 45 cm, 24 cm zurück; Stange 73 cm über der '
          'Fußmitte; Schienbeine fast senkrecht.',
     'U76': 'Aufrichten: Hüfte und Schultern steigen gemeinsam, Knie nach außen.'},
    'Schienbeine fast senkrecht, Füße.',
    'Knie weit vor; Rundrücken.'),
   seq_of(_PW_KEYS),
   {'cam': [-2.0, -3.6, 1.20], 'target': [0.0, 0.0, 1.0], 'lens': 28},
   props=_GR.langhantel('BB', scheibe=SQ_PLATE) + _GR.rack(0.0, -0.55, haken=1.32, ablage=0.60) +
   _GR.rack_band_oben('BB'),
   soll={'B': {'knieR': (105, 2), 'huefteR': (120, 4), 'rumpf': (50, 2)}, 'T': {'knieR': (4, 2)}})


# ---------- #2370 Sandsack laden ----------
# Sandsack 60 kg (Ø 40 cm, 70 cm) liegt quer 2 cm vor den Fußspitzen, Füße schulterbreit (Fersen 34 cm). Aus der Hocke
# (Hüftgelenk 51 cm, Rumpf 45° vor) umschlingen, auf die Oberschenkel rollen (Hüftgelenk 66 cm), an die Brust (Mitte
# 130 cm); sechs Schritte zu 50 cm, Rumpf 10° zurück (Bauteile aus ablauf_carry, Sack als Linie SBA–SBB). Vor der
# Plattform (120 cm hoch) 20 cm in die Knie, explosiv strecken (Fersen 8 cm hoch, Sack 145 cm) und nach vorn auflegen;
# loslassen, zwei Schritte zurück. Feste Kamera im Profil; die Figur geht 3 m.
CA = importlib.import_module('ablauf_carry')
SD_FX = 0.17
SD_F0 = {'L': (SD_FX, 0.0), 'R': (-SD_FX, 0.0)}
SD_WALK_LEAN = -10
SD_PLAT_H = 1.20
SD_DIST = 3.0
SD_HIP = 0.925
SD_PUSH = (0.06, 0.06, 15, 20)   # Becken vor, höher, Rumpf vor, Fersen (Grad): Arme schieben den Sack auf die Plattform
SD_EDGE = 0.48           # Vorderkante der Plattform vor den Sprunggelenken: Sack in der Hocke (vorn 47 cm) frei
SD_OFF = -1.9            # ganze Szene 1,9 m zurück: Mitte des Wegs im Bühnenlicht


def sd_move(p, yv):
    """Pose um yv nach vorn (Welt −y) verschieben, Sackpunkte mit."""
    yv += SD_OFF
    q = dict(p, dy=p['dy'] - yv)
    for k in ('SBAy', 'SBBy'):
        if k in q:
            q[k] -= yv
    return q


def sd_chest(p, z=None, fwd=0.27):
    S = joint(p, 'upperarmR')
    return CA.sb_hug(p, (0.0, -S[1] + fwd, S[2] - 0.13 if z is None else z))


def sd_hang(p):
    for side, sx in (('L', 1), ('R', -1)):
        S = joint(p, 'upperarm' + side)
        r = CA._arm_len(side) - 1e-4
        p = CA.arm_exact(p, side, [S[0] + sx * 0.05, S[1], S[2] - math.sqrt(r * r - 0.0025)], [sx * 0.3, 1.0, 0.0])
    return p


def sd_start():
    s = CA.figure((0.0, -0.05, 0.50), 40, 50, SD_F0, head=35)
    for side, sx in (('L', 1), ('R', -1)):
        S = joint(s, 'upperarm' + side)
        t = CA._w((sx * 0.12, CA.SB_Y0 + 0.10, 0.10))
        d = CA._norm([t[i] - S[i] for i in range(3)])
        s = CA.arm_exact(s, side, [S[i] + 0.60 * d[i] for i in range(3)], [sx * 1.0, 0.0, -0.3])
    s = CA.sandbag(s, (0.0, CA.SB_Y0, CA.SB_R))
    lap = CA.figure((0.0, -0.05, 0.66), 25, 35, SD_F0, head=10)
    k = fk(lap, ROOT0)['thighR'][1]
    lap = CA.sb_hug(lap, (0.0, -k[1] - 0.04, k[2] + 0.20), under=0.0, fwd=0.06)
    ch = sd_chest(CA.figure((0.0, 0.0, SD_HIP), SD_WALK_LEAN, SD_WALK_LEAN, SD_F0, head=-5))
    return s, lap, ch


def sd_walk():
    return CA.walk4(0.0, 0.50, 0.89, SD_HIP, 0.05, 0.125, lean=SD_WALK_LEAN, head=-5, arms=sd_chest)


def sd_load():
    dip = sd_chest(CA.figure((0.0, -0.03, SD_HIP - 0.20), 5, 5, SD_F0, head=-5))
    ext0 = CA.figure((0.0, 0.0, SD_HIP + 0.075), -5, -5, SD_F0, heel=30, head=-5)
    S = joint(ext0, 'upperarmR')
    yx = -S[1] + 0.27
    ext = CA.sb_hug(ext0, (0.0, yx, 1.45))
    push0 = CA.figure((0.0, SD_PUSH[0], SD_HIP + SD_PUSH[1]), SD_PUSH[2], SD_PUSH[2], SD_F0, heel=SD_PUSH[3], head=-5)
    yp = SD_EDGE + 0.17
    push = dict(push0)
    for side, sx in (('L', 1), ('R', -1)):      # Handflächen hinten am Sack, Ellbogen fast gestreckt
        push = CA.arm_exact(push, side, CA._w((sx * 0.14, yp - CA.SB_R + 0.01, SD_PLAT_H + CA.SB_R)),
                            [sx * 0.6, 0.0, -1.0])
    push = CA.sandbag(push, (0.0, yp, SD_PLAT_H + CA.SB_R + 0.02))
    rest = CA.sandbag(sd_hang(CA.figure((0.0, 0.0, SD_HIP), 0, 0, SD_F0, head=-5)), (0.0, yp, SD_PLAT_H + CA.SB_R))
    return dip, ext, push, rest, yp


def sd_step(hip_y, z, feet, swing=None, lift=0.05):
    """Stand mit hängenden Armen: Becken bei hip_y (vorn +), Füße feet = {Seite: y_vorn}; swing = (Seite, y_vorn)
    hebt diesen Fuß lift hoch."""
    from ablauf_lib import ankle_to, dir_to
    p = CA.figure((0.0, hip_y, z), 0, 0, {sd: (SD_FX if sd == 'L' else -SD_FX, y) for sd, y in feet.items()},
                  head=-5)
    if swing:
        sd, y = swing
        x = SD_FX if sd == 'L' else -SD_FX
        p = ankle_to(p, sd, [x, -y, CA.ANKLE_Z + lift], pole=(0.0, -1.0, 0.0))
        p['foot' + sd] = dir_to('foot' + sd, CA.foot_dir(0.0, out=0.0, down=0))
    return sd_hang(p)


def sd_poses():
    s, lap, ch = sd_start()
    w = sd_walk()
    dip, ext, push, rest, yp = sd_load()
    put = CA.sandbag(push, (0.0, yp, SD_PLAT_H + CA.SB_R))
    bag = {k: rest[k] for k in ('SBAx', 'SBAy', 'SBAz', 'SBBx', 'SBBy', 'SBBz')}
    walk = [('D', 0.0), ('A', 0.25), ('B', 0.5), ('C', 0.75), ('D', 1.0), ('A', 1.25), ('B', 1.5), ('C', 1.75),
            ('D', 2.0), ('A', 2.25), ('B', 2.5), ('C', 2.75), ('D', 3.0)]
    keys = [(0, 'S', sd_move(s, 0.0)), (5, 'S1', sd_move(s, 0.0)), (14, 'L', sd_move(lap, 0.0)),
            (29, 'CH', sd_move(ch, 0.0))]
    for i, (k, yv) in enumerate(walk):
        keys.append((33 + 4 * i, 'W%d' % i, sd_move(w[k], yv)))
    back = [(127, 'K1', sd_step(0.0, SD_HIP, {'L': 0.0}, ('R', -0.12))),
            (132, 'K2', sd_step(-0.15, 0.90, {'L': 0.0, 'R': -0.30})),
            (137, 'K3', sd_step(-0.30, SD_HIP, {'R': -0.30}, ('L', -0.25))),
            (141, 'K4', sd_step(-0.30, SD_HIP, {'L': -0.30, 'R': -0.30}))]
    keys += [(86, 'E', sd_move(ch, SD_DIST)), (94, 'DIP', sd_move(dip, SD_DIST)), (102, 'X', sd_move(ext, SD_DIST)),
             (110, 'P', sd_move(push, SD_DIST)), (115, 'P1', sd_move(put, SD_DIST)),
             (121, 'R', sd_move(rest, SD_DIST))]
    keys += [(f, n, sd_move(dict(p, **bag), SD_DIST)) for f, n, p in back]
    return timed(keys, 144), yp


def sd_props(yp):
    e = -(SD_DIST + SD_OFF + SD_EDGE)
    return [_GR.quader(-0.30, 0.30, e - 0.60, e, 0.0, SD_PLAT_H - 0.03, '#2A2D33'),
            _GR.quader(-0.32, 0.32, e - 0.62, e + 0.02, SD_PLAT_H - 0.03, SD_PLAT_H, '#14161A')] + CA.sb_props()


(_SD, _SD_KEYS), _SD_YP = sd_poses()
mv('ex-sandbag-load', _SD,
   ('Sandsack 60 kg (Ø 40 cm, 70 cm) liegt quer 2 cm vor den Fußspitzen; Füße schulterbreit; Ladeplattform 120 cm '
    'hoch, 3 m entfernt (im Wettkampf 15 m).',
    {'S': 'Tiefe Hocke: Hüftgelenk 51 cm, Rumpf 45° vor, Rücken leicht rund; beide Arme umschlingen den Sack unten.',
     'L': 'Hüfte und Knie strecken, der Sack rollt auf die Oberschenkel (Hüftgelenk 66 cm).',
     'CH': 'Hüftstreckung, der Sack wird an die Brust gezogen (Mitte 130 cm), Unterarme darunter gekreuzt.',
     'W6': 'Sechs kurze Schritte zu je 50 cm zur Plattform, Rumpf 10° zurückgelehnt.',
     'DIP': 'Vor der Plattform 20 cm in die Knie.',
     'X': 'Explosiv Hüfte, Knie und Sprunggelenke strecken (Fersen 8 cm hoch), der Sack steigt auf 145 cm.',
     'P1': 'Nach vorn auf die Plattform schieben: Sackunterseite liegt auf 120 cm.',
     'K2': 'Loslassen, zurücktreten.'},
    'Sack bleibt eng am Körper, Rücken möglichst gerade.',
    'Sack auf der Schulter; Sack fällt wieder herunter.'),
   seq_of(_SD_KEYS),
   {'cam': [-5.8, 0.0, 1.10], 'target': [0.0, 0.0, 0.90], 'lens': 32},
   props=sd_props(_SD_YP),
   soll={'S': {'knieR': (118, 3), 'rumpf': (47, 3)}, 'CH': {'rumpf': (-10, 2)}})


# ---------- #2371 Shrimp Squat ----------
# Auf dem linken Bein (Sprunggelenk 5 cm links der Mitte); der rechte Unterschenkel ist nach hinten oben geklappt
# (Knie 145°, unten 160°), die rechte Hand hält den Rist. Absenken in 2,0 s: linkes Knie 3 → 118°, Rumpf 40° vor,
# Hüftgelenk 94 → 46 cm; der rechte Oberschenkel geht von 10° hinten in die Senkrechte, das rechte Knie tippt 19 cm
# hinter der linken Ferse auf (Netzprüfung: 4 mm über dem Boden); linker Arm hebt gestreckt bis waagrecht.
SH_ANK, SH_TH, SH_SH = 0.088, 0.449, 0.402
SH_X = 0.05
SH_FOOT = [0.0, -math.cos(math.radians(8.5)), -math.sin(math.radians(8.5))]


def sh_pose(knee, shin, lean, th_r, k_r, arm=0.0):
    """Auf dem linken Bein (Schienbein shin vor, Knie knee); rechter Oberschenkel th_r Grad hinter der Senkrechten,
    rechtes Knie k_r gebeugt (Unterschenkel nach hinten oben), rechte Hand am rechten Rist; linker Arm arm Grad vor."""
    from ablauf_carry import arm_exact
    from ablauf_lib import body, dir_to
    rs = math.radians(shin)
    tf = math.radians(knee - 90.0 - shin)
    hip_z = SH_ANK + SH_SH * math.cos(rs) - SH_TH * math.sin(tf)
    p = body((0.0, 0.3, hip_z), lean, head=lean * 0.5)
    h = joint(p, 'thighL')
    out = SH_X - h[0]
    hor = math.sqrt(max(SH_TH ** 2 * math.cos(tf) ** 2 - out * out, 0.0))
    p['thighL'] = dir_to('thighL', [out, -hor, SH_TH * math.sin(tf)])
    p['shinL'] = dir_to('shinL', [0.0, math.sin(rs), -math.cos(rs)])
    p['footL'] = dir_to('footL', SH_FOOT)
    a = joint(p, 'footL')
    p['dx'] += SH_X - a[0]
    p['dy'] += -a[1]
    p['dz'] += SH_ANK - a[2]
    t, s2 = math.radians(th_r), math.radians(th_r + k_r)
    p['thighR'] = dir_to('thighR', [0.0, math.sin(t), -math.cos(t)])
    sd = [0.0, math.sin(s2), -math.cos(s2)]
    p['shinR'] = dir_to('shinR', sd)
    f2 = math.radians(th_r + k_r + 25.0)
    p['footR'] = dir_to('footR', [0.0, math.sin(f2), -math.cos(f2)])
    A = joint(p, 'footR')
    p = arm_exact(p, 'R', [A[0] - 0.02, A[1] - 0.03, A[2] + 0.02], [-0.3, 1.0, -0.2])
    S = joint(p, 'upperarmL')
    r = 0.60
    ar = math.radians(arm)
    p = arm_exact(p, 'L', [S[0] + 0.02, S[1] - r * math.sin(ar), S[2] - r * math.cos(ar)], [0.3, 1.0, 0.0])
    return p


sh_pose = _memo(sh_pose)
SH_TOP = (2.0, 1.0, 0.0, 10.0, 145.0, 0.0)
SH_LOW = (118.0, 32.0, 40.0, 0.0, 160.0, 90.0)


def sh_path(f0, f1, a, b, step=6, name='D'):
    out = []
    for f in range(f0, f1, step):
        t = 0.5 - 0.5 * math.cos(math.pi * (f - f0) / (f1 - f0))
        out.append((f, '%s%d' % (name, f), sh_pose(*[a[i] + (b[i] - a[i]) * t for i in range(6)])))
    return out


def sh_poses():
    T, B = sh_pose(*SH_TOP), sh_pose(*SH_LOW)
    keys = [(0, 'T', T)] + sh_path(0, 48, SH_TOP, SH_LOW)[1:] + [(48, 'B', B), (53, 'B1', B)] + \
        sh_path(53, 86, SH_LOW, SH_TOP, name='U')[1:] + [(86, 'T1', T)]
    return timed(keys, 96)


_SH, _SH_KEYS = sh_poses()
mv('ex-shrimp-squad', _SH,
   ('Ohne Gerät: Stand auf dem linken Bein, Fußspitze gerade; rechtes Knie 145° gebeugt, der Unterschenkel nach '
    'hinten oben, die rechte Hand hält den rechten Rist hinter dem Gesäß; rechtes Knie zeigt nach unten neben dem '
    'linken. Linker Arm hängt.',
    {'D24': 'Auf dem linken Bein absenken, der Rumpf neigt sich vor, der linke Arm hebt nach vorn.',
     'B': 'Unten: linkes Knie 118°, Rumpf 40° vor, Hüftgelenk 46 cm; das rechte Knie tippt 19 cm hinter der linken '
          'Ferse auf den Boden; linker Arm waagrecht vorn.',
     'U71': 'Über die linke Ferse aufstehen.'},
    'Rechter Fuß in der Hand, linke Ferse am Boden.',
    'Knie schlägt auf; Standknie fällt nach innen.'),
   seq_of(_SH_KEYS),
   {'cam': [-3.0, -1.0, 0.70], 'target': [0.0, 0.0, 0.65], 'lens': 35},
   soll={'B': {'knieL': (118, 2), 'rumpf': (40, 2)}, 'T': {'knieL': (3, 2)}})


# ---------- #2372 Seitschritte mit Kniebeuge ----------
# Verteidigungshaltung: Fersen 60 cm, Knie 70° (Hüftgelenk 73 cm), Rumpf 30° vor, Hände seitlich vor den Hüften. Drei
# Seitschritte nach rechts (je 0,8 s: rechter Fuß 50 cm hinaus, linker zieht nach, Becken gleitet 50 cm), auf dem
# rechten Fuß 180° nach rechts drehen (Becken landet 60 cm weiter), Kniebeuge bis Knie 118° (Hüftgelenk 45 cm), dann
# zwei Seitschritte zurück. Kamera fest von vorn; die ganze Szene 1,2 m nach links ins Bühnenlicht.
SS_HY, SS_LEAN, SS_KX = 0.06, 30.0, 0.8
SS_Z, SS_LOW = 0.73, 0.45
SS_W = 0.30
SS_OFF = 1.2


def ss_pose(px, hz, feet, lean=SS_LEAN):
    """Becken bei x = px, Höhe hz; feet = {Seite: (x, Hub)}; Sprunggelenke bei y 0, Füße 15° außen, Knie über die
    Fußspitzen; Arme seitlich gebeugt, Hände vor den Hüften (90 cm)."""
    from ablauf_lib import ankle_to, body, dir_to, hand_body
    p = body((px, SS_HY, hz), lean, head=-lean * 0.7)
    for sd, (x, lift) in feet.items():
        sx = 1 if sd == 'L' else -1
        p = ankle_to(p, sd, [x, 0.0, 0.088 + lift], pole=(sx * SS_KX, -1.0, 0.0))
        a = math.radians(15.0)
        p['foot' + sd] = dir_to('foot' + sd, [sx * math.sin(a), -math.cos(a), -0.15 if lift < 0.01 else 0.0])
    for sd in 'LR':
        p = hand_body(p, sd, (0.22, -0.15, 0.30), (-0.3, -0.2, 1.0), hand=(0.6, 0.6, 0.2))
    return p


ss_pose = _memo(ss_pose)


def ss_shuffle(p0, f0, steps, name):
    """Seitschritte nach rechts (−x) ab Becken p0: je Schritt 19 Bilder."""
    keys = []
    for k in range(steps):
        P = p0 - 0.5 * k
        keys += [(f0 + 19 * k, '%s%d' % (name, 4 * k), ss_pose(P, SS_Z, {'L': (P + SS_W, 0.0), 'R': (P - SS_W, 0.0)})),
                 (f0 + 19 * k + 5, '%s%d' % (name, 4 * k + 1),
                  ss_pose(P - 0.15, SS_Z, {'L': (P + SS_W, 0.0), 'R': (P - SS_W - 0.25, 0.04)})),
                 (f0 + 19 * k + 9, '%s%d' % (name, 4 * k + 2),
                  ss_pose(P - 0.25, SS_Z, {'L': (P + SS_W, 0.0), 'R': (P - SS_W - 0.50, 0.0)})),
                 (f0 + 19 * k + 14, '%s%d' % (name, 4 * k + 3),
                  ss_pose(P - 0.40, SS_Z, {'L': (P + SS_W - 0.25, 0.03), 'R': (P - SS_W - 0.50, 0.0)}))]
    return keys


def ss_turn(p, deg, ank=None):
    """Figur um deg (− = nach rechts) drehen; ank = (x, y): das rechte Sprunggelenk dorthin, sonst nur y zurück."""
    q = LU.turned(p, deg)
    if ank is None:                  # Sprunggelenke wieder auf y 0
        q['dy'] -= joint(q, 'footR')[1]
        return q
    a = joint(q, 'footR')
    q['dx'] += ank[0] - a[0]
    q['dy'] += -ank[1] - a[1]
    return q


def ss_poses():
    keys = ss_shuffle(0.0, 0, 3, 'S')
    P = -1.5
    piv = (P - SS_W, 0.0)
    lifted = ss_pose(P, SS_Z, {'L': (P + SS_W, 0.06), 'R': (P - SS_W, 0.0)})
    keys += [(57, 'R0', ss_pose(P, SS_Z, {'L': (P + SS_W, 0.0), 'R': (P - SS_W, 0.0)}))]
    keys += [(57 + 5 * i, 'R%d' % i, ss_turn(lifted, -45.0 * i, piv)) for i in (1, 2, 3)]
    for i, f in enumerate(range(76, 106, 5)):
        t = 0.5 - 0.5 * math.cos(2 * math.pi * (f - 76) / 30)
        z = SS_Z + (SS_LOW - SS_Z) * t
        keys.append((f, 'Q%d' % i, ss_turn(ss_pose(P, z, {'L': (P + SS_W, 0.0), 'R': (P - SS_W, 0.0)}), -180.0, piv)))
    Q = P - 2 * SS_W                          # Becken nach der Drehung
    # Zurück nach +x mit Blick nach hinten: Seitschritte gespiegelt bauen (Becken bei −Q, nach −x), 180° drehen und
    # an x = 0 spiegeln (Becken a → −a).
    for f, n, p in ss_shuffle(-Q, 0, 2, 'B') + [(38, 'E', None)]:
        if p is None:
            p = ss_pose(-Q - 1.0, SS_Z, {'L': (-Q - 1.0 + SS_W, 0.0), 'R': (-Q - 1.0 - SS_W, 0.0)})
        a = (joint(p, 'thighL')[0] + joint(p, 'thighR')[0]) / 2
        q = ss_turn(p, -180.0)
        q['dx'] -= 2 * a
        keys.append((105 + f, n, q))
    return timed([(f, n, dict(p, dx=p['dx'] + SS_OFF)) for f, n, p in keys], 144)


_SS, _SS_KEYS = ss_poses()
mv('ex-side-slides-squats', _SS,
   ('Ohne Gerät, Bahn 3 m. Verteidigungshaltung: Fersen 60 cm, Knie 70°, Hüftgelenk 73 cm, Rumpf 30° vor, Arme '
    'seitlich gebeugt, Hände vor den Hüften (90 cm); Blick nach vorn.',
    {'S5': 'Seitschritt: der rechte Fuß gleitet 50 cm nach rechts, der linke zieht nach; das Becken bleibt auf '
           'gleicher Höhe und gleitet waagrecht.',
     'R2': 'Auf dem rechten Fuß 180° nach rechts drehen, der linke Fuß setzt auf der anderen Seite auf.',
     'Q3': 'Kniebeuge: Hüftgelenk 73 → 45 cm, Knie 118°, zurück.',
     'B5': 'Zwei Seitschritte zurück (Blick jetzt nach hinten).'},
    'Beckenhöhe beim Gleiten, Füße kreuzen nie.',
    'Aufrichten zwischen den Schritten; Füße überkreuzt.'),
   seq_of(_SS_KEYS),
   {'cam': [0.0, -6.0, 0.80], 'target': [0.0, 0.0, 0.70], 'lens': 40},
   soll={'S0': {'knieR': (70, 3), 'rumpf': (30, 2)}, 'Q3': {'knieR': (118, 3)}})


# ---------- #2373 Einbeinige Kniebeuge auf hohe Box ----------
# Box 61 cm hoch im Power Rack (Vorderkante 27 cm vor den Sprunggelenken, 51 cm tief); ein schwarzes Loop-Band hängt
# von der Klimmzugstange (225 cm, 72 cm vor den Sprunggelenken) bis 150 cm herunter. Rechter Fuß auf der Box (Knie
# 110°, Hüftgelenk 98 cm), linker Fuß am Boden, Hände am Bandende. Hochsteigen in 1,8 s bis zum Stand auf der Box
# (Hüftgelenk 155 cm, 38 cm vor); das linke Bein hängt locker hinter der Boxkante (Knie 20°, Sprunggelenk 75 cm),
# die Hände greifen am Band 18 cm höher. Absenken in 1,8 s, der linke Fuß setzt wieder auf.
HB_BOX, HB_EDGE, HB_DEPTH = 0.61, -0.27, 0.51
HB_RA = (-0.06, -0.40)                 # rechtes Sprunggelenk auf der Box (Welt)
HB_BAND = -0.72                         # Band an der Klimmzugstange (Welt-y), unteres Ende 150 cm
HB_LOW = (-0.02, 0.98, 20.0, 1.50)      # Becken y, z, Rumpf, Griffhöhe
HB_TOP = (-0.40, 1.55, 0.0, 1.68)
HB_L0 = ((0.09, 0.0, 0.13), (0.0, -0.89, -0.46))      # linkes Sprunggelenk, Fußrichtung: auf der Fußspitze
HB_L1 = ((0.09, -0.15, 0.75), (0.0, -0.5, -0.87))     # hängend


def hb_pose(t):
    """t = 0 unten (rechtes Knie 110°), 1 oben im Stand auf der Box."""
    from ablauf_lib import ankle_to, body, dir_to, hand_to
    hy, hz, lean, gz = [HB_LOW[i] + (HB_TOP[i] - HB_LOW[i]) * t for i in range(4)]
    p = body((-0.03, hy, hz), lean, head=-lean * 0.6)
    p = ankle_to(p, 'R', [HB_RA[0], HB_RA[1], HB_BOX + 0.088], pole=(-0.1, -1.0, 0.0))
    rel = [HB_L0[0][i] - (HB_LOW[0] if i == 1 else HB_LOW[1] if i == 2 else 0.0) for i in range(3)]
    rel1 = [HB_L1[0][i] - (HB_TOP[0] if i == 1 else HB_TOP[1] if i == 2 else 0.0) for i in range(3)]
    a = [(0.0, hy, hz)[i] + rel[i] + (rel1[i] - rel[i]) * t for i in range(3)]
    a[0] = HB_L0[0][0]
    p = ankle_to(p, 'L', a, pole=(0.0, -1.0, 0.0))
    fd = [HB_L0[1][i] + (HB_L1[1][i] - HB_L0[1][i]) * min(1.0, 2.5 * t) for i in range(3)]
    p['footL'] = dir_to('footL', fd)
    for sd, sx in (('L', 1), ('R', -1)):
        p = hand_to(p, sd, [sx * 0.04, HB_BAND, gz], [sx * 0.6, 0.2, -1.0], hand=[0.0, -0.3, 1.0])
    return p


hb_pose = _memo(hb_pose)


def hb_poses():
    keys = [(0, 'T', hb_pose(0.0))]
    for f in range(4, 43, 4):
        keys.append((f, 'U%d' % f, hb_pose(0.5 - 0.5 * math.cos(math.pi * f / 43))))
    keys += [(43, 'O', hb_pose(1.0)), (53, 'O1', hb_pose(1.0))]
    for f in range(57, 96, 4):
        keys.append((f, 'D%d' % f, hb_pose(0.5 + 0.5 * math.cos(math.pi * (f - 53) / 43))))
    return timed(keys, 96)


def hb_props():
    band = [_GR.rohr([dx, HB_BAND, 2.25], [dx, HB_BAND, 1.50], 0.007, '#16181D') for dx in (-0.015, 0.015)]
    return _GR.rack(0.0, HB_BAND, haken=1.37, ablage=0.60) + \
        _GR.kasten(0.0, HB_EDGE, hoehe=HB_BOX, breit=0.76, tief=HB_DEPTH) + band


_HB, _HB_KEYS = hb_poses()
mv('ex-single-leg-high-box-squat', _HB,
   ('Box 61 cm hoch im Power Rack, ein schwarzes Loop-Band hängt von der Klimmzugstange bis 150 cm herunter; rechter '
    'Fuß ganz auf der Box (Knie 110°), linker Fuß am Boden 10 cm vor der Boxkante, beide Hände am Bandende.',
    {'U20': 'Über das rechte Bein strecken, der Rumpf richtet sich auf; der linke Fuß löst sich ohne Abstoßen.',
     'O': 'Oben: voller Stand auf der Box (Hüftgelenk 155 cm); das linke Bein hängt locker hinter der Boxkante, '
          'Fuß 75 cm über dem Boden; die Hände halten das Band.',
     'D77': 'Rechtes Knie beugt bis 110°, der linke Fuß setzt wieder auf.'},
    'Rechter Fuß auf der Box, Becken waagrecht.',
    'Abstoßen mit dem linken Fuß; Ziehen am Band.'),
   seq_of(_HB_KEYS),
   {'cam': [-3.4, -1.2, 1.10], 'target': [0.0, -0.30, 1.05], 'lens': 30},
   props=hb_props(),
   soll={'T': {'knieR': (110, 2), 'rumpf': (20, 2)}, 'O': {'knieR': (2, 2)}})


# ---------- #2374 Einbeinige Beinpresse ----------
# Beinpresse 45° wie #2352, nur der rechte Fuß mittig vor der rechten Hüfte (Sprunggelenk 8,5 cm neben der Mitte,
# Fußspitze 10° außen); der linke Fuß steht gebeugt flach am Boden vor dem Sitz, neben dem Grundrahmen. Rechtes Knie
# 10 → 90° (Schlitten 25 cm), Knie über dem zweiten Zeh; 4,0 s.
SL = dict(x=0.085, kx=(None, 0.11), toe=10.0)
SL_S0 = 5.0 / 85.0                       # Knie 10°


def sl_pose(s):
    from ablauf_lib import ankle_to
    p = lpn_pose(s, **SL)
    return ankle_to(p, 'L', [0.22, -0.30, 0.088], pole=(0.3, -0.5, 1.0))


def sl_poses():
    def at(u):
        return sl_pose(SL_S0 + (1.0 - SL_S0) * u)
    keys = [(0, 'T', at(0.0))]
    for f in range(4, 48, 4):
        keys.append((f, 'D%d' % f, at(0.5 - 0.5 * math.cos(math.pi * f / 48))))
    keys += [(48, 'B', at(1.0)), (53, 'B1', at(1.0))]
    for f in range(57, 86, 4):
        keys.append((f, 'U%d' % f, at(0.5 + 0.5 * math.cos(math.pi * (f - 53) / 33))))
    keys.append((86, 'T1', keys[0][2]))
    return timed(keys, 96)


_SL, _SL_KEYS = sl_poses()
mv('ex-single-leg-leg-press', _SL,
   ('Beinpresse 45°, je 1 × 20 kg: Rücken, Gesäß und Kopf an Lehne und Sitz, Hände an den Seitengriffen; nur der '
    'rechte Fuß mittig vor der rechten Hüfte, Fußspitze 10° außen; der linke Fuß steht gebeugt flach am Boden vor dem '
    'Sitz. Rechtes Knie 10°.',
    {'D24': 'Absenken: die Platte gleitet die Schiene herab, das rechte Knie wandert zur Brust.',
     'B': 'Unten: rechtes Knie 90°, über dem zweiten Zeh; Platte 25 cm tiefer; kurze Umkehr.',
     'U69': 'Über die Ferse drücken bis Knie 10°.'},
    'Becken waagrecht, linkes Bein.',
    'Becken kippt; Knie nach innen.'),
   seq_of(_SL_KEYS), LPN_CAM,
   props=_GR.beinpresse(C.LP_HIP, C.sled_u(sl_pose(SL_S0))), ground='none',
   soll={'B': {'knieR': (90, 2)}, 'T': {'knieR': (10, 2)}})


# ---------- #2375 Einbeiniges seitliches Gesäßdrücken an der Beinpresse ----------
# Beinpresse 45° wie #2374, der Oberkörper 20° nach links gedreht (um die Rumpfachse, Becken bleibt im Sitz), Hände an
# den Griffen. Rechter Fuß hoch auf der Platte (Ballen 1 cm unter der Oberkante: Platte 58 cm tiefer als beim
# Standardstand), 10 cm rechts der Mitte, Fußspitze 20° außen; das Knie wandert beim Absenken zur Mitte (Richtung
# linke Schulter). Knie 10 → 90 → 15°, Schlitten 25 cm; linker Fuß am Boden. 4,4 s.
SG = dict(x=0.10, kx=(None, 0.0), toe=20.0)
SG_HIGH = 0.58


def sg_pose(s):
    from ablauf_lib import ankle_to, hand_to, turn_about
    p = lpn_pose(s, **SG)
    p = ankle_to(p, 'L', [0.22, -0.30, 0.088], pole=(0.3, -0.5, 1.0))
    c = math.sqrt(0.5)
    up = ['spine', 'chest', 'upperchest', 'neck', 'head'] + [b + sd for sd in 'LR' for b in
                                                          ('clav', 'upperarm', 'forearm', 'hand')]
    p = turn_about(p, up, [0.0, c, c], 20.0)
    for sd, sgn in (('L', 1), ('R', -1)):
        p = hand_to(p, sd, [sgn * 0.30, C.LP_HIP[0] - 0.08, C.LP_HIP[1] - 0.08], (sgn * 0.6, 0.6, -0.3),
                    hand=[0.0, -1.0, 0.0])
    p['SLEDy'] -= c * SG_HIGH
    p['SLEDz'] -= c * SG_HIGH
    return p


sg_pose = _memo(sg_pose)
SG_S0, SG_S1 = 5.0 / 85.0, 10.0 / 85.0          # Knie 10° bzw. 15°


def sg_poses():
    def at(a, b, u):
        return sg_pose(a + (b - a) * u)
    keys = [(0, 'T', at(SG_S0, 1.0, 0.0))]
    for f in range(4, 48, 4):
        keys.append((f, 'D%d' % f, at(SG_S0, 1.0, 0.5 - 0.5 * math.cos(math.pi * f / 48))))
    keys += [(48, 'B', sg_pose(1.0)), (58, 'B1', sg_pose(1.0))]
    for f in range(62, 96, 4):
        keys.append((f, 'U%d' % f, at(1.0, SG_S1, 0.5 - 0.5 * math.cos(math.pi * (f - 58) / 38))))
    keys.append((96, 'O', sg_pose(SG_S1)))
    return timed(keys, 106)


_SG, _SG_KEYS = sg_poses()
mv('ex-single-leg-side-glute-press', _SG,
   ('Beinpresse 45°, je 1 × 20 kg: Oberkörper 20° nach links gedreht, unterer Rücken am Polster, Hände an den '
    'Seitengriffen; rechter Fuß hoch auf der Platte (Ballen an der Oberkante), 10 cm rechts der Mitte, Fußspitze 20° '
    'außen; linker Fuß gebeugt am Boden vor dem Sitz. Knie 10°.',
    {'D24': 'Absenken: die Platte gleitet herab, das rechte Knie wandert schräg nach innen Richtung linke Schulter.',
     'B': 'Unten: rechtes Knie 90°, Hüfte stark gebeugt und nach innen geführt; Platte 25 cm tiefer.',
     'U78': 'Über die Ferse drücken bis Knie 15°, nicht durchstrecken.'},
    'Unterer Rücken am Polster, Drehung des Rumpfs.',
    'Becken hebt ab; Knie oben durchgestreckt.'),
   seq_of(_SG_KEYS), LPN_CAM,
   props=_GR.beinpresse(C.LP_HIP, C.sled_u(sg_pose(SG_S0))), ground='none',
   soll={'B': {'knieR': (90, 2)}, 'T': {'knieR': (10, 2)}, 'O': {'knieR': (15, 2)}})


# ---------- #2376 Beinpresse liegend an der Multipresse ----------
# Rückenlage auf der Matte, Füße waagrecht mit der Sohle nach oben unter der Stange (Fußmitten 33 cm auseinander). Die
# Stange läuft senkrecht: die Fußmitte bleibt über demselben Punkt (sm_at löst die Hüfte zum Unterschenkelwinkel).
# Unten Hüfte 120°, Knie 85°, Stange 77 cm (auf den Stoppern); oben Hüfte 88°, Knie 10°, Stange 99 cm. 3,6 s.
SM_SHOULDER_Z = 0.095


def sm_supine():
    """Rückenlage auf dem Boden wie ablauf_knee_flexion.supine(0): Füße nach −y, Arme gestreckt neben dem Körper."""
    from ablauf_lib import body, dir_to
    from lib import tilt
    p = body((0.0, 0.0, 0.9), 0, head=0.0)
    p = tilt(p, gx=-90)
    p = dict(p, dx=0.0, dy=0.0, dz=0.0)
    sh = joint(p, 'upperarmR')
    p = dict(p, dy=-sh[1], dz=SM_SHOULDER_Z - sh[2])
    for side, out in (('L', 1), ('R', -1)):
        for b in ('upperarm', 'forearm'):
            p[b + side] = dir_to(b + side, [out * 0.16, -1.0, -0.04])
        p['hand' + side] = dir_to('hand' + side, [out * 0.12, -1.0, -0.06])
    return p


def sm_legs(h, s, x=0.15):
    """Rückenlage: Hüfte h Grad gebeugt, Unterschenkel s Grad über der Richtung zu den Füßen; Füße waagrecht zum
    Kopf, Sohle oben."""
    from ablauf_lib import dir_to
    p = sm_supine()
    a, b = math.radians(h), math.radians(s)
    for sd, sx in (('L', 1), ('R', -1)):
        H = joint(p, 'thigh' + sd)
        p['thigh' + sd] = dir_to('thigh' + sd, [sx * x * 0.3, -math.cos(a), math.sin(a)])
        p['shin' + sd] = dir_to('shin' + sd, [sx * x * 0.15, -math.cos(b), math.sin(b)])
        p['foot' + sd] = dir_to('foot' + sd, [sx * 0.15, 1.0, 0.05])
    return p


def sm_mid(p):
    f = fk(p, ROOT0)
    A = f['shinR'][1]
    T = f['footR'][1]
    m = [A[i] + 0.45 * (T[i] - A[i]) for i in range(3)]
    return m, f


SM_X = 0.45
SM_LOW, SM_TOP = (120.0, 35.0), (88.0, 78.0)
SM_BAR = 0.06                            # Stangenmitte über der Fußlinie (Sohle 4,5 cm, Stange Ø 2,8 cm)


def sm_at(s):
    """Unterschenkelwinkel s; Hüfte so, dass die Fußmitte über dem Punkt der unteren Lage bleibt."""
    y0 = sm_mid(sm_legs(*SM_LOW, x=SM_X))[0][1]
    lo, hi = 70.0, 140.0
    for _ in range(40):
        m = (lo + hi) / 2
        if sm_mid(sm_legs(m, s, x=SM_X))[0][1] > y0:
            hi = m
        else:
            lo = m
    p = sm_legs(lo, s, x=SM_X)
    mid = sm_mid(p)[0]
    return dict(p, BARx=0.0, BARy=y0, BARz=mid[2] + SM_BAR)


sm_at = _memo(sm_at)


def sm_poses():
    a, b = SM_LOW[1], SM_TOP[1]
    keys = [(0, 'B', sm_at(a))]
    for f in range(4, 34, 4):
        keys.append((f, 'U%d' % f, sm_at(a + (b - a) * (0.5 - 0.5 * math.cos(math.pi * f / 34)))))
    keys += [(34, 'T', sm_at(b)), (43, 'T1', sm_at(b))]
    for f in range(48, 86, 5):
        keys.append((f, 'D%d' % f, sm_at(b + (a - b) * (0.5 - 0.5 * math.cos(math.pi * (f - 43) / 43)))))
    return timed(keys, 86)


def sm_props(bar_y, stop):
    out = _GR.multipresse(bar_y) + [_GR.matte((0.0, -0.15), 'y')]
    for x in (-0.62, 0.62):                   # Sicherheitsstopper an den Führungen
        out.append(_GR.quader(x - 0.03, x + 0.03, bar_y - 0.03, bar_y + 0.03, stop - 0.06, stop, _GR.SCHWARZ))
    return out


_SM, _SM_KEYS = sm_poses()
mv('ex-smith-machine-leg-press', _SM,
   ('Multipresse mit 2 × 20 kg; Rückenlage auf der Matte, Hüfte unter der Stange; Knie zur Brust (Hüfte 120°, Knie '
    '85°), Füße waagrecht mit der Sohle nach oben, Fußmitten auf der Stange, 33 cm auseinander; Stange 77 cm auf den '
    'Stoppern; Arme neben dem Körper, Hände am Boden.',
    {'U16': 'Hüfte und Knie strecken, die Stange steigt senkrecht.',
     'T': 'Oben: Knie 10°, Hüfte 88°, Stange 99 cm; kurze Pause, Knie nicht verriegelt.',
     'D63': 'Zurück, bis die Knie zur Brust kommen; die Stange bleibt knapp über den Stoppern.'},
    'Becken und Rücken am Boden, Füße auf der Stange.',
    'Becken hebt ab; Knie verriegelt.'),
   seq_of(_SM_KEYS),
   {'cam': [-1.6, -2.9, 1.50], 'target': [0.0, -0.50, 0.55], 'lens': 32},
   props=sm_props(_SM['B']['BARy'], _SM['B']['BARz'] - 0.016), ground='none',
   soll={'B': {'knieR': (85, 2), 'huefteR': (120, 2)}, 'T': {'knieR': (10, 2), 'huefteR': (88, 2)}})


# ---------- #2377 Kniebeuge an der Multipresse ----------
# Multipresse mit 20 kg je Seite; Stange auf dem oberen Trapez (148 cm), Hände 75 cm; Fersen 40 cm, 10 cm vor der
# Stangenlinie (Sprunggelenke 15 cm davor), Fußspitzen 15° außen; oben Rumpf 5° zurück an die Stange gelehnt.
# Absenken in 2,0 s bis Knie 115°, Rumpf 30° vor: Hüftgelenk 36 cm, 34 cm hinter den Sprunggelenken; Stange 82 cm.
SMQ_BAR = 0.15
SMQ_TOP, SMQ_LOW = (4.0, -5.0), (115.0, 30.0)


def smq_poses():
    def at(a, b, s):
        return cs_back(*[a[i] + (b[i] - a[i]) * s for i in range(2)], ty=SMQ_BAR)
    keys = [(0, 'T', at(SMQ_TOP, SMQ_LOW, 0.0))]
    for f in range(6, 48, 6):
        keys.append((f, 'D%d' % f, at(SMQ_TOP, SMQ_LOW, 0.5 - 0.5 * math.cos(math.pi * f / 48))))
    keys += [(48, 'B', at(SMQ_TOP, SMQ_LOW, 1.0)), (53, 'B1', at(SMQ_TOP, SMQ_LOW, 1.0))]
    for f in range(59, 86, 6):
        keys.append((f, 'U%d' % f, at(SMQ_LOW, SMQ_TOP, 0.5 - 0.5 * math.cos(math.pi * (f - 53) / 33))))
    keys.append((86, 'T1', keys[0][2]))
    return timed(keys, 96)


_SMQ, _SMQ_KEYS = smq_poses()
mv('ex-smith-machine-squat', _SMQ,
   ('Multipresse mit 20 kg je Seite (Sicherheitsstopper 75 cm); Stange ausgehakt auf dem oberen Trapez (148 cm), Hände '
    '75 cm im Obergriff; Fersen 40 cm, 10 cm vor der Stangenlinie, Fußspitzen 15° außen; Rumpf leicht an die Stange '
    'gelehnt.',
    {'D24': 'Absenken: die Stange läuft senkrecht in der Führung, das Becken geht nach hinten unten.',
     'B': 'Unten: Knie 115°, Rumpf 30° vor, Oberschenkel waagrecht; Hüftgelenk 36 cm, Stange 82 cm.',
     'U71': 'Aufstehen, die Stange steigt senkrecht.'},
    'Füße, Rücken gerade.',
    'Stange läuft schräg.'),
   seq_of(_SMQ_KEYS),
   {'cam': [-1.8, -2.7, 1.00], 'target': [0.0, 0.10, 0.80], 'lens': 30},
   props=_GR.multipresse(SMQ_BAR, 'BAR', scheiben=1) +
   [_GR.quader(x - 0.03, x + 0.03, SMQ_BAR - 0.03, SMQ_BAR + 0.03, 0.69, 0.75, _GR.SCHWARZ) for x in (-0.62, 0.62)],
   soll={'B': {'knieR': (115, 2), 'rumpf': (30, 2)}, 'T': {'knieR': (4, 2)}})


# ---------- #2378 Spanische Kniebeuge ----------
# Schweres Loop-Band um die vorderen Pfosten des Racks (40 cm hoch, 120 cm auseinander), Figur mit dem Rücken zum Rack,
# Band in beiden Kniekehlen, Sprunggelenke 100 cm vor den Pfosten; Fersen 30 cm, Fußspitzen gerade, Arme verschränkt.
# Absenken in 2,0 s: Schienbeine bleiben senkrecht (Knie fest über den Sprunggelenken), Knie 0 → 90°, Rumpf 0 → 10°
# vor; Hüftgelenk 92 → 48 cm und 45 cm nach hinten. Umkehr 0,2 s, aufstehen 1,4 s, oben 0,4 s.
SP_POST_Y = 1.00
SP_LOW = (90.0, 10.0)


def sp_arms(p):
    """Arme vor der Brust verschränkt, rechter Unterarm oben, Hände auf der jeweils anderen Schulter."""
    p = hand_body(p, 'L', (0.07, -0.07, -0.15), (1.0, -0.4, 0.5), hand=(0.0, 0.3, -1.0))
    return hand_body(p, 'R', (0.11, -0.02, -0.15), (1.0, -0.3, 0.5), hand=(0.0, 0.3, -1.0))


def sp_pose(knee, lean):
    """Schienbeine senkrecht: Becken so weit zurück, dass das Knie genau über dem Sprunggelenk bleibt."""
    def body(h):
        return sq_body(knee, lean, h, x=0.15, out=0.0)
    if knee < 3.0:
        p = body(0.0)
    else:
        lo, hi = -0.1, 0.7
        for _ in range(30):
            m = (lo + hi) / 2
            if messung.winkel(body(m), ROOT0)[1]['knieR'][1] > 0:
                lo = m
            else:
                hi = m
        p = body((lo + hi) / 2)
    f = fk(p, ROOT0)
    for sd in 'LR':                                   # Kniekehle: 6 cm hinter, 3 cm unter der Kniemitte
        k = f['shin' + sd][0]
        p.update({'KH%sx' % sd: k[0], 'KH%sy' % sd: k[1] + 0.06, 'KH%sz' % sd: k[2] - 0.03})
    return sp_arms(p)

sp_pose = _memo(sp_pose)


def sp_poses():
    def at(a, b, s):
        return sp_pose(*[round(a[i] + (b[i] - a[i]) * s, 3) for i in range(2)])
    top = (0.0, 0.0)
    keys = [(0, 'T', at(top, SP_LOW, 0.0))]
    for f in range(6, 48, 6):
        keys.append((f, 'D%d' % f, at(top, SP_LOW, 0.5 - 0.5 * math.cos(math.pi * f / 48))))
    keys += [(48, 'B', at(top, SP_LOW, 1.0)), (53, 'B1', at(top, SP_LOW, 1.0))]
    for f in range(59, 86, 6):
        keys.append((f, 'U%d' % f, at(SP_LOW, top, 0.5 - 0.5 * math.cos(math.pi * (f - 53) / 33))))
    keys.append((86, 'T1', keys[0][2]))
    return timed(keys, 96)


def sp_props():
    """Rack hinter der Figur; Loop-Band (schwer, schwarz) um beide vorderen Pfosten und hinter beiden Knien entlang."""
    band, r = '#16181D', 0.008
    out = _GR.rack(0.0, SP_POST_Y)
    px = 0.6375 - 0.0375
    for dz in (-0.012, 0.012):
        z = 0.40 + dz
        out += [_GR.rohr([-px - 0.075, SP_POST_Y + 0.04, z], [px + 0.075, SP_POST_Y + 0.04, z], r, band),
                _GR.rohr([px, SP_POST_Y - 0.04, z], {'at': 'p:KHL', 'off': [0.0, 0.0, dz]}, r, band),
                _GR.rohr({'at': 'p:KHL', 'off': [0.0, 0.0, dz]}, {'at': 'p:KHR', 'off': [0.0, 0.0, dz]}, r, band),
                _GR.rohr({'at': 'p:KHR', 'off': [0.0, 0.0, dz]}, [-px, SP_POST_Y - 0.04, z], r, band)]
    return out


_SP, _SP_KEYS = sp_poses()
mv('ex-spanish-squat', _SP,
   ('Schweres Loop-Band um die vorderen Pfosten des Racks (40 cm hoch, 120 cm auseinander); Figur steht mit dem Rücken '
    'zum Rack, das Band liegt gespannt in beiden Kniekehlen, Sprunggelenke 100 cm vor den Pfosten; Fersen 30 cm, '
    'Fußspitzen gerade; Arme vor der Brust verschränkt.',
    {'D24': 'Absenken: das Becken sinkt nach hinten unten, das Band hält die Knie, die Schienbeine bleiben senkrecht.',
     'B': 'Unten: Knie 90°, Oberschenkel waagrecht, Rumpf 10° vor; Hüftgelenk 48 cm, 45 cm hinter den Sprunggelenken.',
     'U71': 'Aufstehen: Knie strecken, das Becken kommt nach vorn oben.'},
    'Schienbeine senkrecht, Füße, Rumpf aufrecht.',
    'Knie gehen nach vorn; Rumpf kippt.'),
   seq_of(_SP_KEYS),
   {'cam': [-3.4, -0.9, 0.95], 'target': [0.0, 0.25, 0.60], 'lens': 32},
   props=sp_props(),
   soll={'B': {'knieR': (90, 2), 'rumpf': (10, 2)}, 'T': {'knieR': (0, 3)}})


# ---------- #2379 Speed Box Squat ----------
# Wie Box Squat (Box 43,5 cm), Langhantel 2 × 15 kg, je Seite ein leichtes lila Loop-Band vom Bandhaken (10 cm) zur
# Hülse. Absenken gebremst in 1,2 s auf die Box, 0,3 s sitzen, explosiv aufstehen in 0,6 s, am Ende Fersen 2 cm hoch;
# oben 0,7 s, Fersen wieder ab.
SB_PLATE = (0.200, 0.025, '#24272F')   # 15 kg Guss, Ø 40 cm


def sbx_at(a, b, s, heel=0.0):
    v = [a[i] + (b[i] - a[i]) * s for i in range(3)]
    ty = SQ_Y + (BX_Y - SQ_Y) * s

    def f(h):
        return lb_back(bx_body(v[0], v[1], h, v[2], heel=heel), BX_GX, 0.05, 0.04)
    h0, h1 = 0.10, 0.14
    e0, e1 = f(h0)['BBy'] - ty, f(h1)['BBy'] - ty
    for _ in range(6):
        if abs(e1) < 1e-4 or e1 == e0:
            break
        h0, h1, e0 = h1, h1 - e1 * (h1 - h0) / (e1 - e0), e1
        e1 = f(h1)['BBy'] - ty
    return f(h1)


def sbx_poses():
    T, B = bx_at(BX_TOP, BX_LOW, 0.0), bx_at(BX_TOP, BX_LOW, 1.0)
    keys = [(0, 'T', T)]
    for f in range(5, 29, 5):
        keys.append((f, 'D%d' % f, bx_at(BX_TOP, BX_LOW, 0.5 - 0.5 * math.cos(math.pi * f / 29))))
    keys += [(29, 'B', B), (36, 'B1', B)]
    for f in range(39, 50, 3):                       # schnell: gleichmäßig, am Ende Fersen hoch
        s = (f - 36) / 14
        keys.append((f, 'U%d' % f, sbx_at(BX_LOW, BX_TOP, s, heel=0.02 * max(0.0, (s - 0.6) / 0.4))))
    keys += [(50, 'H', sbx_at(BX_LOW, BX_TOP, 1.0, heel=0.02)), (58, 'T1', T)]
    return timed(keys, 67)


_SBX, _SBX_KEYS = sbx_poses()
mv('ex-speed-box-squat', _SBX,
   ('Langhantel 2 × 15 kg im Power Rack, Box 43,5 cm hoch hinter der Figur (Vorderkante 15 cm hinter den Fersen); je '
    'Seite ein leichtes lila Loop-Band vom Bandhaken (10 cm hoch) zur Hülse; Fersen 70 cm auseinander, Fußspitzen 30° '
    'außen; Stange auf dem oberen Trapez über der Fußmitte (143 cm), Hände 85 cm.',
    {'D15': 'Absenken gebremst wie beim Box Squat: Becken zurück, Knie nach außen, Schienbeine senkrecht.',
     'B': 'Kurz auf der Box: Knie 95°, Hüfte 115°, Rumpf 50° vor; Stange 84 cm; kein Aufprall.',
     'U42': 'So schnell wie möglich aufstehen, die Bänder ziehen nach unten.',
     'H': 'Oben: Fersen kurz 2 cm hoch, dann wieder ab.'},
    'Schienbeine senkrecht, Stange auf dem Rücken.',
    'Auf die Box fallen; Springen.'),
   seq_of(_SBX_KEYS),
   BX_CAM,
   props=_GR.langhantel('BB', scheibe=SB_PLATE, innen=0.71) + _GR.rack(0.0, -0.55, haken=1.37, ablage=0.60) +
   _GR.kasten(0.0, BX_BOX_Y + 0.40, hoehe=BX_BOX_H, breit=0.60, tief=0.40) +
   _GR.rack_band('BB', 0.70, farbe='#7A4FC4', breit=0.018),
   soll={'B': {'knieR': (BX_LOW[0], 2), 'huefteR': (115, 2), 'rumpf': (50, 2)}, 'T': {'knieR': (4, 2)}})


# ---------- #2380 Schnelle Kniebeugen ----------
# Langhantel 2 × 10 kg (Bumper Ø 45 cm) im Power Rack; wie Kniebeuge: Fersen 40 cm, Fußspitzen 15° außen, Stange auf
# dem oberen Trapez über der Fußmitte (147 cm), Hände 75 cm. Absenken gebremst in 1,2 s bis Knie 115°, Rumpf 40° vor
# (Hüftgelenk 48 cm, Stange 88 cm), sofort umkehren, explosiv aufrichten in 0,6 s, am Ende Fersen 2 cm hoch (Stange
# 149 cm), in 0,3 s wieder ab.
SPQ_TOP, SPQ_LOW = (4.0, 2.0), (115.0, 40.0)
SPQ_PLATE = (0.225, 0.045, '#1C1E24')   # 10 kg Bumper, Ø 45 cm


def spq_poses():
    def at(a, b, s, heel=0.0):
        return sq_back(*[a[i] + (b[i] - a[i]) * s for i in range(2)], heel=heel)
    T = at(SPQ_TOP, SPQ_LOW, 0.0)
    keys = [(0, 'T', T)]
    for f in range(5, 29, 5):
        keys.append((f, 'D%d' % f, at(SPQ_TOP, SPQ_LOW, 0.5 - 0.5 * math.cos(math.pi * f / 29))))
    keys += [(29, 'B', at(SPQ_TOP, SPQ_LOW, 1.0))]
    for f in range(32, 46, 3):
        s = math.sin(0.5 * math.pi * (f - 29) / 17)
        keys.append((f, 'U%d' % f, at(SPQ_LOW, SPQ_TOP, s, heel=0.02 * max(0.0, (s - 0.8) / 0.2))))
    keys += [(46, 'H', at(SPQ_LOW, SPQ_TOP, 1.0, heel=0.02)), (53, 'T1', T)]
    return timed(keys, 53)


_SPQ, _SPQ_KEYS = spq_poses()
mv('ex-speed-squats', _SPQ,
   ('Langhantel 2 × 10 kg (Bumper) aus dem Power Rack; Stange auf dem oberen Trapez über der Fußmitte (147 cm), Hände '
    '75 cm im Obergriff; Fersen 40 cm, Fußspitzen 15° außen.',
    {'D15': 'Zügig, aber gebremst absenken: Becken zurück und hinunter, Knie über die Fußspitzen.',
     'B': 'Unten: Knie 115°, Rumpf 40° vor, Hüftgelenk 48 cm; Stange 88 cm; sofort umkehren.',
     'U38': 'Explosiv aufrichten, die Stange bleibt auf dem Rücken.',
     'H': 'Oben: Fersen kurz 2 cm hoch, Fußballen am Boden; Stange 149 cm.'},
    'Stange auf dem Rücken, Griff.',
    'Abspringen; Stange hebt vom Rücken ab.'),
   seq_of(_SPQ_KEYS),
   {'cam': [-1.9, -2.9, 1.00], 'target': [0.0, 0.05, 0.85], 'lens': 30},
   props=_GR.langhantel('BB', scheibe=SPQ_PLATE) + _GR.rack(0.0, 0.45, haken=1.37, ablage=0.60),
   soll={'B': {'knieR': (115, 2), 'rumpf': (40, 2)}, 'T': {'knieR': (4, 2)}})


# ---------- #2381 Squat Thrust ----------
# Wie der Burpee mit vier Zählzeiten (#2147, ablauf_gang): Stand mit Sprunggelenken 30 cm auseinander, Hocke mit
# flachen Händen 40 cm auseinander 30 cm vor den Sprunggelenken, Füße springen gemeinsam in den hohen Stütz (Hände am
# Platz, Körper gerade) und zurück, aufstehen. Hocke 0,6 s, zurück 0,3 s, vor 0,5 s, aufstehen 1,0 s; zwei
# Wiederholungen.
ST_G = _helpers('ablauf_gang')
ST_G['LG_X'] = 0.15


def st_poses():
    g = ST_G
    q = g['bp_squat'](*g['BP_SQ'], hx=0.20)
    stand = g['lg_pose']((0.0, g['LG_STAND']), 'R', hands=False, x=0.15)
    air = g['bp_air'](0.30, 0.55, 75, 0.50, 0.30)
    from ablauf_carry import palm
    for sd, sx in (('L', 1), ('R', -1)):
        air = palm(air, sd, sx * 0.20, g['BP_HAND'])
    import ablauf_anti_extension as A
    pl = A.hands_flat(A.pike(A.HP_ALPHA, 0, head=90 - A.HP_ALPHA + 12))
    gq, gp = messung.winkel(q, ROOT0)[1]['griffR'], messung.winkel(pl, ROOT0)[1]['griffR']
    return {'S': stand, 'Q': q, 'J': air, 'P': g['shift'](pl, (0.0, (gp[1] - gq[1]) / 100.0, 0.0))}


_ST = st_poses()
_ST_S = importlib.import_module('ablauf_lib').s
mv('ex-squat-thrust', _ST,
   ('Stand, Sprunggelenke 30 cm auseinander, Arme hängen.',
    {'Q': 'Hocke: Füße flach, Hände flach 40 cm auseinander, 30 cm vor den Sprunggelenken, Arme gestreckt, Schultern '
          'über den Händen; Knie 133°, Becken 41 cm.',
     'P': 'Füße gemeinsam zurückgesprungen, Landung auf den Ballen: hoher Stütz, Hände am selben Platz, Körper gerade; '
          'Sprunggelenke 98 cm weiter hinten, Hüfte 44 cm, Schultern 59 cm.',
     'J': 'Flacher Sprung: Füße gemeinsam knapp über dem Boden, Gewicht auf den Händen.'},
    'Hände am Boden, solange die Füße springen.',
    'Hüfte hängt im Stütz durch; Füße landen nacheinander.'),
   [['S', 'Q', _ST_S(0.6)], ['Q', 'P', _ST_S(0.3), ['J']], ['P', 'Q', _ST_S(0.5), ['J']], ['Q', 'S', _ST_S(1.0)]] * 2,
   {'cam': [-3.4, 0.30, 0.90], 'target': [0.0, 0.30, 0.50], 'lens': 32},
   soll={'Q': {'knieR': (133, 3), 'ellbogenR': (2, 3), 'becken': (None, None, 41)},
         'P': {'huefteR': (0, 4), 'knieR': (0, 3), 'ellbogenR': (0, 4), 'schulterR': (None, None, 59)}})


# ---------- #2382 Kniebeuge mit Bändern ----------
# Wie die Kniebeuge (sq_back, Stange über der Fußmitte, 147 cm), Langhantel 2 × 20 kg im Power Rack; je Seite ein
# rotes Loop-Band vom Bandhaken am Bodenrahmen (10 cm, senkrecht unter der Hülse) zur Hülse innen an der Scheibe.
# Absenken in 2,2 s bis Knie 115°, Rumpf 40° (Hüftgelenk 48 cm, Stange 88 cm), Umkehr 0,2 s, aufrichten 1,4 s, oben
# 0,4 s.
SWB_TOP, SWB_LOW = (4.0, 2.0), (115.0, 40.0)


def swb_poses():
    def at(a, b, s):
        return sq_back(*[a[i] + (b[i] - a[i]) * s for i in range(2)])
    T = at(SWB_TOP, SWB_LOW, 0.0)
    keys = [(0, 'T', T)]
    for f in range(6, 53, 6):
        keys.append((f, 'D%d' % f, at(SWB_TOP, SWB_LOW, 0.5 - 0.5 * math.cos(math.pi * f / 53))))
    keys += [(53, 'B', at(SWB_TOP, SWB_LOW, 1.0)), (58, 'B1', at(SWB_TOP, SWB_LOW, 1.0))]
    for f in range(64, 91, 6):
        keys.append((f, 'U%d' % f, at(SWB_LOW, SWB_TOP, 0.5 - 0.5 * math.cos(math.pi * (f - 58) / 33))))
    keys.append((91, 'T1', T))
    return timed(keys, 101)


_SWB, _SWB_KEYS = swb_poses()
mv('ex-squat-with-bands', _SWB,
   ('Langhantel 2 × 20 kg im Power Rack; je Seite ein rotes Loop-Band vom Bandhaken am Bodenrahmen (10 cm hoch, '
    'senkrecht unter der Hülse) zur Hülse innen an der Scheibe, gespannt; Fersen 40 cm, Fußspitzen 15° außen; Stange '
    'auf dem oberen Trapez über der Fußmitte (147 cm), Hände 75 cm.',
    {'D24': 'Absenken wie bei der Kniebeuge: das Band wird kürzer und bleibt gespannt, es läuft senkrecht.',
     'B': 'Unten: Knie 115°, Rumpf 40° vor, Hüftgelenk 48 cm; Stange 88 cm, Band 76 cm lang.',
     'U76': 'Aufrichten: das Band dehnt sich wieder, oben wird die Bewegung langsamer.'},
    'Bandhaken, Füße, Band senkrecht.',
    'Band erschlafft unten; Band schräg nach vorn.'),
   seq_of(_SWB_KEYS),
   {'cam': [-1.9, -2.9, 0.90], 'target': [0.0, 0.05, 0.80], 'lens': 30},
   props=_GR.langhantel('BB', scheibe=SQ_PLATE, innen=0.71) + _GR.rack(0.0, -0.55, haken=1.37, ablage=0.70) +
   _GR.rack_band('BB', 0.70),
   soll={'B': {'knieR': (115, 2), 'rumpf': (40, 2)}, 'T': {'knieR': (4, 2)}})


# ---------- #2383 Kniebeuge mit Ketten ----------
# Kniebeuge wie #2382 (Knie 115°, Rumpf 40°, Stange 147 → 88 cm); je Hülse außen eine Führungskette (32 cm) und daran
# eine schwere Kette 10 kg, 150 cm: oben hängt sie senkrecht ab 115 cm, 37 cm liegen am Boden; unten hängen nur 56 cm,
# 94 cm liegen in Schlaufen unter der Hülse.
SWC_GUIDE = 0.32
_SWC = {n: chain_pose(p, guide=SWC_GUIDE) for n, p in _SWB.items()}
mv('ex-squat-with-chains', _SWC,
   ('Langhantel 2 × 20 kg im Power Rack; je Hülse außen eine Führungskette mit einer schweren Kette (10 kg, 150 cm): sie '
    'hängt senkrecht ab 115 cm, 37 cm liegen am Boden; Fersen 40 cm, Fußspitzen 15° außen; Stange auf dem oberen '
    'Trapez über der Fußmitte (147 cm), Hände 75 cm.',
    {'D24': 'Absenken wie bei der Kniebeuge; die Kette legt sich Glied für Glied auf den Boden.',
     'B': 'Unten: Knie 115°, Rumpf 40° vor, Hüftgelenk 48 cm; Stange 88 cm; 94 cm Kette liegen am Boden, 56 cm hängen.',
     'U76': 'Aufrichten; die Kette hebt sich Glied für Glied vom Boden, oben wird es schwerer.'},
    'Füße; Ketten schwingen nicht.',
    'Kette hängt ganz frei in der Luft; Kette schleift seitlich.'),
   seq_of(_SWB_KEYS),
   {'cam': [-1.9, -2.9, 0.80], 'target': [0.0, 0.05, 0.70], 'lens': 30},
   props=_GR.langhantel('BB', scheibe=SQ_PLATE, innen=0.69) + _GR.rack(0.0, -0.55, haken=1.37, ablage=0.70) +
   chain_props(),
   soll={'B': {'knieR': (115, 2), 'rumpf': (40, 2)}, 'T': {'knieR': (4, 2)}})


# ---------- #2384 Kniebeuge mit Seitschritten über eine Hantelscheibe ----------
# Hantelscheibe 20 kg (Ø 45 cm, 3 cm) flach am Boden, 60 cm hinter dem Rack. Fersen 70 cm, Fußspitzen 25° außen, der
# rechte Fuß mittig auf der Scheibe (3 cm höher); Stange auf dem oberen Trapez über der Fußmitte, Hände 85 cm.
# Kniebeuge bis rechtes Knie 95° (linkes 99°), Rumpf 42° vor, Hüftgelenk 57 cm; dann Seitschritte nach rechts: links neben den rechten auf die Scheibe
# (10 cm), rechts 70 cm nach rechts auf den Boden. Gespiegelt zurück. Je Hälfte 2,8 s statt 5,6 s (gerafft, damit
# beide Seiten in 6 s passen): absenken 1,1 s, aufrichten 0,8 s, Schritte 0,4 und 0,5 s.
PM_W, PM_OUT, PM_UP = 0.70, 25.0, 0.03
PM_SHIFT = 0.045
PM_TOP, PM_LOW = (4.0, 2.0), (99.0, 42.0)   # Knie des Fußes am Boden; auf der Scheibe dann 95°


def pm_pose(knee, lean, feet, c=None, side='R'):
    """feet = {Seite: (x des Sprunggelenks, Höhe der Standfläche)}; Becken bei x c (sonst Mitte); Stange über der
    Fußmitte (Becken-y per Sekante); side = Bein, dessen Knie den Winkel knee hat."""
    xl, xr = feet['L'][0], feet['R'][0]
    c = (xl + xr) / 2 if c is None else c
    legs = {'L': ('g', 0.0, 0.0, feet['L'][1], 0.0, xl - c, PM_OUT),
            'R': ('g', 0.0, 0.0, feet['R'][1], 0.0, c - xr, PM_OUT)}
    h = -lean * 0.6

    def f(hy):
        p = knee_at(lambda z: OL['gs_pose'](hy, z, lean, legs, head=h), knee, side, 0.15, 1.20)[0]
        return lb_back(p, BX_GX, 0.05, 0.04)
    h0, h1 = 0.10, 0.14
    e0, e1 = f(h0)['BBy'] - SQ_Y, f(h1)['BBy'] - SQ_Y
    for _ in range(6):
        if abs(e1) < 1e-4 or e1 == e0:
            break
        h0, h1, e0 = h1, h1 - e1 * (h1 - h0) / (e1 - e0), e1
        e1 = f(h1)['BBy'] - SQ_Y
    p = f(h1)
    p['dx'] = p.get('dx', 0.0) + c
    p['BBx'] += c
    return p


pm_pose = _memo(pm_pose)


def pm_half(f0, xr0, sg, name):
    """Eine Hälfte: Fuß auf der Scheibe bei xr0 (sg 1: rechter Fuß, Schritte nach rechts; sg −1 gespiegelt)."""
    on, off = ('R', 'L') if sg > 0 else ('L', 'R')
    x_on, x_off = xr0, xr0 + sg * PM_W
    st = {on: (x_on, PM_UP), off: (x_off, 0.0)}
    xc = (x_on + x_off) / 2 + sg * PM_SHIFT    # Becken etwas über dem Fuß am Boden: beide Beine oben gestreckt

    def at(a, b, s):
        return pm_pose(*[round(a[i] + (b[i] - a[i]) * s, 4) for i in range(2)], dict(st), c=xc, side=off)
    keys = [(f0, name + 'T', at(PM_TOP, PM_LOW, 0.0))]
    for f in range(4, 26, 4):
        keys.append((f0 + f, '%sD%d' % (name, f), at(PM_TOP, PM_LOW, 0.5 - 0.5 * math.cos(math.pi * f / 26))))
    keys.append((f0 + 26, name + 'B', at(PM_TOP, PM_LOW, 1.0)))
    for f in range(30, 45, 4):
        keys.append((f0 + f, '%sU%d' % (name, f), at(PM_LOW, PM_TOP, 0.5 - 0.5 * math.cos(math.pi * (f - 26) / 19))))
    keys.append((f0 + 45, name + 'S', at(PM_LOW, PM_TOP, 1.0)))
    # Schritt 1: der freie Fuß setzt 10 cm neben den Fuß auf der Scheibe
    x1 = x_on + sg * 0.10
    keys.append((f0 + 50, name + 'A', pm_pose(*PM_TOP, {on: (x_on, PM_UP), off: ((x_off + x1) / 2, 0.08)},
                                              c=x_on + sg * 0.10, side=on)))
    keys.append((f0 + 55, name + 'C', pm_pose(*PM_TOP, {on: (x_on, PM_UP), off: (x1, PM_UP)}, side=on)))
    # Schritt 2: der Fuß von der Scheibe tritt 70 cm weiter auf den Boden
    x2 = x1 - sg * PM_W
    keys.append((f0 + 61, name + 'E', pm_pose(*PM_TOP, {off: (x1, PM_UP), on: ((x_on + x2) / 2, 0.08)},
                                              c=x1 - sg * 0.10, side=off)))
    return keys, x2


def pm_poses():
    k1, x2 = pm_half(0, 0.0, 1, 'a')
    k2, x3 = pm_half(67, 0.10, -1, 'b')       # linker Fuß auf der Scheibe bei 0,10
    keys = k1 + k2 + [(134, 'aT1', k1[0][2])]
    return timed(keys, 134)


def pm_props():
    return _GR.langhantel('BB', scheibe=SQ_PLATE, innen=0.69) + _GR.rack(0.05, -1.78, haken=1.37, ablage=0.70) + \
        [_GR.rohr([0.05, SQ_Y, 0.0], [0.05, SQ_Y, 0.03], 0.225, '#24272F'),
         _GR.rohr([0.05, SQ_Y, 0.03], [0.05, SQ_Y, 0.031], 0.03, _GR.METALL, 0.8)]


_PM, _PM_KEYS = pm_poses()
mv('ex-squat-with-plate-movers', _PM,
   ('Hantelscheibe 20 kg (Ø 45 cm, 3 cm) flach am Boden, 60 cm hinter dem Rack; Langhantel 2 × 20 kg auf dem oberen '
    'Trapez über der Fußmitte, Hände 85 cm; Fersen 70 cm, Fußspitzen 25° außen; der rechte Fuß steht mittig auf der '
    'Scheibe (3 cm höher), der linke am Boden.',
    {'aD12': 'Breite Kniebeuge: Becken zurück und hinunter, Knie in Richtung der Fußspitzen, Stange über der Fußmitte.',
     'aB': 'Unten: rechtes Knie 95°, linkes 99°, Rumpf 42° vor, Hüftgelenk 55 cm; Stange 96 cm.',
     'aA': 'Seitschritt 1: der linke Fuß hebt ab und setzt 10 cm neben den rechten auf die Scheibe.',
     'aE': 'Seitschritt 2: der rechte Fuß tritt 70 cm nach rechts auf den Boden; jetzt steht der linke auf der Scheibe.',
     'bB': 'Gespiegelt: Kniebeuge mit dem linken Fuß auf der Scheibe, danach Seitschritte nach links zurück.'},
    'Scheibe am Boden, Stange waagrecht beim Seitschritt.',
    'Scheibe verrutscht; Stange kippt.'),
   seq_of(_PM_KEYS),
   {'cam': [0.6, -5.2, 1.30], 'target': [0.05, 0.0, 0.85], 'lens': 35},
   props=pm_props(),
   soll={'aB': {'knieR': (95, 2), 'rumpf': (42, 2)}, 'bB': {'knieL': (95, 2), 'rumpf': (42, 2)}})


# ---------- #2385 Kniebeuge ----------
# Langhantel 2 × 20 kg im Power Rack (J-Haken 137 cm, Ablagen 70 cm), die Figur 70 cm hinter den Haken. Fersen 40 cm,
# Fußspitzen 15° außen, Stange auf dem oberen Trapez über der Fußmitte (147 cm), Hände 75 cm. Spannen 0,3 s ohne
# Gelenkbewegung, absenken in 2,0 s bis Knie 115°, Rumpf 40° (Hüftgelenk 48 cm, Stange 88 cm), Umkehr 0,2 s ohne
# Pause; aufrichten in 1,3 s: erst bei gleichem Rumpfwinkel bis der Oberschenkel 45° steht (Knie 60°), dann richtet
# sich der Rumpf auf; oben 0,2 s.
SQ_TOP, SQ_LOW, SQ_MID = (4.0, 2.0), (115.0, 40.0), (60.0, 40.0)


def sqm_poses():
    def at(a, b, s):
        return sq_back(*[a[i] + (b[i] - a[i]) * s for i in range(2)])
    T = at(SQ_TOP, SQ_LOW, 0.0)
    keys = [(0, 'T', T), (7, 'T0', T)]
    for f in range(13, 55, 6):
        keys.append((f, 'D%d' % f, at(SQ_TOP, SQ_LOW, 0.5 - 0.5 * math.cos(math.pi * (f - 7) / 48))))
    keys += [(55, 'B', at(SQ_TOP, SQ_LOW, 1.0)), (59, 'B1', at(SQ_TOP, SQ_LOW, 1.0))]
    for f in (63, 67, 71):                            # Rumpfwinkel bleibt 40°, Oberschenkel bis 45°
        keys.append((f, 'U%d' % f, at(SQ_LOW, SQ_MID, math.sin(0.5 * math.pi * (f - 59) / 16))))
    keys.append((75, 'M', at(SQ_LOW, SQ_MID, 1.0)))
    for f in (79, 83, 87):
        keys.append((f, 'V%d' % f, at(SQ_MID, SQ_TOP, 0.5 - 0.5 * math.cos(math.pi * (f - 75) / 16))))
    keys += [(91, 'T1', T)]
    return timed(keys, 96)


_SQM, _SQM_KEYS = sqm_poses()
mv('ex-squat', _SQM,
   ('Langhantel 2 × 20 kg im Power Rack (J-Haken 137 cm, Sicherheitsablagen 70 cm), die Figur 70 cm hinter den Haken; '
    'Fersen 40 cm, Fußspitzen 15° außen; Stange quer auf dem oberen Trapez über der Fußmitte (147 cm), Obergriff 75 cm, '
    'Unterarme senkrecht; Rumpf aufrecht, Blick schräg voraus auf den Boden.',
    {'T0': 'Einatmen und spannen, keine Gelenkbewegung.',
     'D31': 'Absenken: Hüfte und Knie beugen gleichzeitig, Becken nach hinten, Knie nach vorn und außen in Richtung der '
            'Fußspitzen, Stange senkrecht über der Fußmitte.',
     'B': 'Unten: Knie 115°, Hüfte 120°, Rumpf 40° vor, Oberschenkel waagrecht; Hüftgelenk 48 cm, 29 cm weiter hinten; '
          'Stange 88 cm; Fersen am Boden.',
     'M': 'Aufrichten: Hüfte und Schultern steigen gleich schnell, der Rumpf bleibt bei 40°, bis der Oberschenkel 45° '
          'steht; dann richtet sich der Rumpf auf.'},
    'Füße ganz am Boden, Griff, Stange auf dem Rücken, Kopf in Verlängerung der Wirbelsäule.',
    'Knie fallen nach innen; Fersen heben ab; Rücken rundet sich; Stange vor den Zehen; Hüfte steigt zuerst.'),
   seq_of(_SQM_KEYS),
   {'cam': [-1.69, -3.63, 1.00], 'target': [0.0, -0.05, 0.85], 'lens': 30},
   props=_GR.langhantel('BB', scheibe=SQ_PLATE) + _GR.rack(0.0, -0.76, haken=1.37, ablage=0.70),
   soll={'B': {'knieR': (115, 2), 'huefteR': (120, 2), 'rumpf': (40, 2)}, 'M': {'knieR': (60, 2), 'rumpf': (40, 2)},
         'T': {'knieR': (4, 2)}})


# ---------- #2386 Kniebeuge an der Multipresse, enger Stand ----------
# Multipresse mit 20 kg je Seite; Stange auf dem oberen Trapez (148 cm), Hände 70 cm; Fersen 25 cm (Sprunggelenke
# 25 cm), Fußspitzen gerade, Fersen 15 cm vor der Stangenlinie (Sprunggelenke 20 cm davor); oben Rumpf 5° zurück.
# Absenken in 2,0 s bis Knie 110°, Rumpf 15° vor: Hüftgelenk 49 cm, Stange 101 cm. Umkehr 0,2 s, aufstehen 1,4 s,
# oben 0,4 s.
SMP_BAR = 0.20
SMP_TOP, SMP_LOW = (4.0, -5.0), (110.0, 15.0)


def smp_back(knee, lean):
    """Enger Stand, Stange auf dem oberen Trapez genau über der Führungslinie SMP_BAR (Becken per Sekante)."""
    def f(h):
        return lb_back(sq_body(knee, lean, h, x=0.125, out=0.0), 0.35, 0.05, 0.04)
    h0, h1 = 0.30, 0.40
    e0, e1 = f(h0)['BBy'] - SMP_BAR, f(h1)['BBy'] - SMP_BAR
    for _ in range(10):
        if abs(e1) < 1e-4 or e1 == e0:
            break
        h0, h1, e0 = h1, h1 - e1 * (h1 - h0) / (e1 - e0), e1
        e1 = f(h1)['BBy'] - SMP_BAR
    p = f(h1)
    p.update({'BARx': p['BBx'], 'BARy': p['BBy'], 'BARz': p['BBz']})
    return p


def smp_poses():
    def at(a, b, s):
        return smp_back(*[a[i] + (b[i] - a[i]) * s for i in range(2)])
    T = at(SMP_TOP, SMP_LOW, 0.0)
    keys = [(0, 'T', T)]
    for f in range(6, 48, 6):
        keys.append((f, 'D%d' % f, at(SMP_TOP, SMP_LOW, 0.5 - 0.5 * math.cos(math.pi * f / 48))))
    keys += [(48, 'B', at(SMP_TOP, SMP_LOW, 1.0)), (53, 'B1', at(SMP_TOP, SMP_LOW, 1.0))]
    for f in range(59, 86, 6):
        keys.append((f, 'U%d' % f, at(SMP_LOW, SMP_TOP, 0.5 - 0.5 * math.cos(math.pi * (f - 53) / 33))))
    keys.append((86, 'T1', T))
    return timed(keys, 96)


_SMP, _SMP_KEYS = smp_poses()
mv('ex-squats-on-multipress', _SMP,
   ('Multipresse mit 20 kg je Seite; Stange ausgehakt auf dem oberen Trapez (148 cm), Hände 70 cm im Obergriff; Fersen '
    '25 cm (hüftbreit), Fußspitzen gerade, Fersen 15 cm vor der Stangenlinie; Rumpf 5° nach hinten gelehnt.',
    {'D24': 'Absenken: die Stange läuft senkrecht in der Führung, das Becken sinkt, die Knie gehen parallel nach vorn.',
     'B': 'Unten: Knie 110°, Rumpf 15° vor; Hüftgelenk 49 cm, Knie 20 cm weiter vorn; Stange 101 cm.',
     'U71': 'Aufstehen, die Knie bleiben parallel.'},
    'Füße, Knie parallel.',
    'Knie nach innen; Fersen heben.'),
   seq_of(_SMP_KEYS),
   {'cam': [-1.8, -2.7, 1.00], 'target': [0.0, 0.10, 0.85], 'lens': 30},
   props=_GR.multipresse(SMP_BAR, 'BAR', scheiben=1),
   soll={'B': {'knieR': (110, 2), 'rumpf': (15, 2)}, 'T': {'knieR': (4, 2)}})


# ---------- #2387 Kniebeugen (mit Herausnehmen) ----------
# Langhantel 2 × 20 kg im Power Rack; Fersen 50 cm, Fußspitzen 20° außen, Hände 85 cm. Die Figur steht unter der Stange
# (Füße 30 cm), Knie 15°: die Stange liegt auf den J-Haken (146 cm). Knie strecken (0,6 s), die Stange hebt 1 cm ab;
# drei Schritte (je 0,4 s): rechts 25 cm zurück, links 25 cm zurück, rechts 20 cm zur Seite. Dann eine Kniebeuge in
# 4,2 s: absenken 2,2 s bis Knie 120°, Rumpf 42° (Hüftgelenk 41 cm, knapp unter der Kniehöhe), aufrichten 1,6 s, oben
# 0,4 s. Herausnehmen und Zurücktreten sind auf 1,8 s gerafft, damit alles in 6 s passt.
def sqw_pose(knee, lean, feet, c=0.0, side='R', ty=None, out=20.0, gx=0.425):
    """feet = {Seite: (x, y, Höhe über dem Boden)} der Sprunggelenke; Becken bei x c; Stange über ty (sonst über der
    Fußmitte der Standfüße); side = Knie mit dem Winkel knee."""
    ys = [feet[s][1] for s in 'LR' if feet[s][2] < 0.01] or [feet[side][1]]
    ty = (sum(ys) / len(ys) + SQ_Y) if ty is None else ty
    h = -lean * 0.6

    def g(hy):
        legs = {sd: ('g', feet[sd][1], 0.0, feet[sd][2], 0.0, abs(feet[sd][0] - c), out) for sd in 'LR'}
        p = knee_at(lambda z: OL['gs_pose'](hy, z, lean, legs, head=h), knee, side, 0.15, 1.20)[0]
        return lb_back(p, gx, 0.05, 0.04)
    h0, h1 = 0.10, 0.14
    e0, e1 = g(h0)['BBy'] - ty, g(h1)['BBy'] - ty
    for _ in range(8):
        if abs(e1) < 1e-4 or e1 == e0:
            break
        h0, h1, e0 = h1, h1 - e1 * (h1 - h0) / (e1 - e0), e1
        e1 = g(h1)['BBy'] - ty
    p = g(h1)
    p['dx'] = p.get('dx', 0.0) + c
    p['BBx'] += c
    return p


sqw_pose = _memo(sqw_pose)
SQW_TOP, SQW_LOW = (4.0, 2.0), (120.0, 42.0)


def sqw_poses():
    F0 = {'L': (0.15, 0.0, 0.0), 'R': (-0.15, 0.0, 0.0)}
    F1 = {'L': (0.15, 0.0, 0.0), 'R': (-0.15, 0.25, 0.0)}
    F2 = {'L': (0.15, 0.25, 0.0), 'R': (-0.15, 0.25, 0.0)}
    F3 = {'L': (0.15, 0.25, 0.0), 'R': (-0.35, 0.25, 0.0)}
    U = sqw_pose(15.0, 2.0, F0)
    S = sqw_pose(*SQW_TOP, F0)
    keys = [(0, 'U', U), (3, 'U1', U), (14, 'S', S),
            (19, 'R1', sqw_pose(4.0, 2.0, {'L': F0['L'], 'R': (-0.15, 0.125, 0.06)}, c=0.06, side='L')),
            (24, 'S1', sqw_pose(*SQW_TOP, F1)),
            (29, 'L1', sqw_pose(4.0, 2.0, {'L': (0.15, 0.125, 0.06), 'R': F1['R']}, c=-0.06)),
            (34, 'S2', sqw_pose(*SQW_TOP, F2)),
            (38, 'R2', sqw_pose(4.0, 2.0, {'L': F2['L'], 'R': (-0.25, 0.25, 0.06)}, c=0.08, side='L')),
            (43, 'T', sqw_pose(*SQW_TOP, F3, c=-0.10))]

    def at(a, b, s):
        return sqw_pose(*[round(a[i] + (b[i] - a[i]) * s, 4) for i in range(2)], F3, c=-0.10)
    for f in range(49, 96, 6):
        keys.append((f, 'D%d' % f, at(SQW_TOP, SQW_LOW, 0.5 - 0.5 * math.cos(math.pi * (f - 43) / 53))))
    keys.append((96, 'B', at(SQW_TOP, SQW_LOW, 1.0)))
    for f in range(102, 134, 6):
        keys.append((f, 'V%d' % f, at(SQW_LOW, SQW_TOP, 0.5 - 0.5 * math.cos(math.pi * (f - 96) / 38))))
    keys += [(134, 'T1', at(SQW_TOP, SQW_LOW, 0.0)), (143, 'T2', at(SQW_TOP, SQW_LOW, 0.0))]
    return timed(keys, 144)


_SQW, _SQW_KEYS = sqw_poses()
mv('ex-squats', _SQW,
   ('Langhantel 2 × 20 kg im Power Rack auf den J-Haken (146 cm); die Figur steht unter der Stange, Füße 30 cm, Knie 15°, '
    'Stange auf dem oberen Trapez, Hände 85 cm im Obergriff.',
    {'S': 'Knie strecken: die Stange hebt von den Haken ab.',
     'R1': 'Zurücktreten: rechter Fuß 25 cm zurück, dann der linke, dann der rechte 20 cm zur Seite; Fersen 50 cm, '
           'Fußspitzen 20° außen; die Stange bleibt waagrecht.',
     'D73': 'Absenken: Becken nach hinten, Knie nach vorn und außen, Stange senkrecht über der Fußmitte.',
     'B': 'Unten: Knie 120°, Rumpf 42° vor, Hüftbeuge knapp unter der Kniehöhe (Hüftgelenk 41 cm); Stange 80 cm.',
     'V114': 'Aufrichten, Brust zuerst hoch, Fersen am Boden.'},
    'Füße während der Wiederholung, Griff, Kopf neutral.',
    'Federn unten; Knie nach innen; Rundrücken.'),
   seq_of(_SQW_KEYS),
   {'cam': [-2.57, -3.06, 1.00], 'target': [0.0, 0.10, 0.85], 'lens': 30},
   props=_GR.langhantel('BB', scheibe=SQ_PLATE) + _GR.rack(0.0, SQ_Y, haken=round(_SQW['U']['BBz'] - 0.014, 3), ablage=0.70),
   soll={'B': {'knieR': (120, 2), 'rumpf': (42, 2)}, 'U': {'knieR': (15, 2)}, 'T': {'knieR': (4, 2)}})


# ---------- #2388 Sumo-Kniebeuge ----------
# Langhantel 2 × 20 kg aus dem Power Rack; Fersen 85 cm, Fußspitzen 45° außen, Stange auf dem oberen Trapez über der
# Fußmitte, Hände 90 cm. Absenken in 2,2 s bis Knie 105°, Rumpf 25° vor; die Knie gehen in Richtung der Fußspitzen nach
# außen (Pol SU_KX), das Becken sinkt fast senkrecht. Umkehr 0,2 s, aufrichten 1,4 s, oben 0,4 s.
SU_TOP, SU_LOW, SU_KX = (4.0, 2.0), (105.0, 25.0), 2.8


def su_back(knee, lean):
    def f(h):
        return lb_back(bx_body(knee, lean, h, SU_KX, x=0.425, out=45.0), 0.45, 0.05, 0.04)
    h0, h1 = 0.05, 0.10
    e0, e1 = f(h0)['BBy'] - SQ_Y, f(h1)['BBy'] - SQ_Y
    for _ in range(8):
        if abs(e1) < 1e-4 or e1 == e0:
            break
        h0, h1, e0 = h1, h1 - e1 * (h1 - h0) / (e1 - e0), e1
        e1 = f(h1)['BBy'] - SQ_Y
    return f(h1)


def su_poses():
    def at(a, b, s):
        return su_back(*[round(a[i] + (b[i] - a[i]) * s, 4) for i in range(2)])
    T = at(SU_TOP, SU_LOW, 0.0)
    keys = [(0, 'T', T)]
    for f in range(6, 53, 6):
        keys.append((f, 'D%d' % f, at(SU_TOP, SU_LOW, 0.5 - 0.5 * math.cos(math.pi * f / 53))))
    keys += [(53, 'B', at(SU_TOP, SU_LOW, 1.0)), (58, 'B1', at(SU_TOP, SU_LOW, 1.0))]
    for f in range(64, 91, 6):
        keys.append((f, 'U%d' % f, at(SU_LOW, SU_TOP, 0.5 - 0.5 * math.cos(math.pi * (f - 58) / 33))))
    keys.append((91, 'T1', T))
    return timed(keys, 101)


_SU, _SU_KEYS = su_poses()
mv('ex-sumo-squats', _SU,
   ('Langhantel 2 × 20 kg auf dem oberen Trapez über der Fußmitte, Hände 90 cm im Obergriff; Fersen 85 cm auseinander, '
    'Fußspitzen 45° nach außen; Power Rack hinter der Figur.',
    {'D24': 'Absenken: die Knie schieben in Richtung der Fußspitzen nach außen, das Becken sinkt fast senkrecht, der '
            'Rumpf bleibt aufrecht.',
     'B': 'Unten: Knie 105°, Rumpf 25° vor, Hüfte 100° gebeugt und weit abgespreizt; Hüftgelenk 45 cm, Knie 98 cm '
          'auseinander; Stange 94 cm.',
     'U76': 'Aufrichten, die Knie bleiben außen.'},
    'Füße, Rumpf aufrecht.',
    'Knie nach innen; Fußinnenkante rollt ein.'),
   seq_of(_SU_KEYS),
   {'cam': [0.0, -4.0, 0.90], 'target': [0.0, 0.0, 0.85], 'lens': 32},
   props=_GR.langhantel('BB', scheibe=SQ_PLATE, innen=0.71) + _GR.rack(0.0, 0.60, haken=1.37, ablage=0.70),
   soll={'B': {'knieR': (105, 2), 'rumpf': (25, 2)}, 'T': {'knieR': (4, 2)}})


# ---------- #2389 Thruster ----------
# Langhantel mit 2 × 10-kg-Bumpern im Frontgriff mit voller Hand (Hände 50 cm, Handgelenk gestreckt, Oberarme 18° unter
# der Waagrechten), Fersen 40 cm, Fußspitzen 15° außen, Stange über der Fußmitte. Absenken in 1,2 s bis Knie 120°,
# Rumpf 18° vor; explosiv aufstehen (0,7 s), ab Stange 130 cm drücken die Arme schon (bis 2,4 s), der Kopf weicht
# 4 cm zurück; Arme gestreckt über der Fußmitte. In 1,0 s zurück auf die Schultern.
TR_GX = 0.25
TR_TOP, TR_LOW = (4.0, 0.0), (120.0, 18.0)


def tr_rack(p):
    S = [joint(p, 'upperarm' + sd) for sd in 'LR']
    m = [(S[0][i] + S[1][i]) / 2 for i in range(3)]
    bar = [m[0], m[1] - 0.11, m[2] + 0.03]
    for sd, sx in (('L', 1), ('R', -1)):
        p = rack_arm(p, sd, bar, TR_GX, [sx * 0.3, -1.0, -0.25], (0.5, 0.85))
    return dict(p, BBx=bar[0], BBy=bar[1], BBz=bar[2])


def tr_body(knee, lean):
    """Frontgriff, Becken per Sekante so, dass die Stange über der Fußmitte liegt; gibt Pose und Beckenlage."""
    def f(h):
        return tr_rack(bx_body(knee, lean, h, 0.45, x=0.20, out=15.0))
    h0, h1 = 0.05, 0.10
    e0, e1 = f(h0)['BBy'] - SQ_Y, f(h1)['BBy'] - SQ_Y
    for _ in range(8):
        if abs(e1) < 1e-4 or e1 == e0:
            break
        h0, h1, e0 = h1, h1 - e1 * (h1 - h0) / (e1 - e0), e1
        e1 = f(h1)['BBy'] - SQ_Y
    return f(h1), h1


def tr_pose(knee, lean, s=0.0):
    """s: Anteil des Drückens (0 Frontgriff, 1 Arme gestreckt über der Fußmitte); der Kopf weicht dabei zurück."""
    from ablauf_lib import turn
    r, hy = tr_body(knee, lean)
    if s <= 0.0:
        return r
    b = bx_body(knee, lean, hy, 0.45, x=0.20, out=15.0)
    b = turn(b, ['neck', 'head'], -15.0 * math.sin(math.pi * min(s * 1.6, 1.0)), 'x')
    o = OL['lb_over'](b, SQ_Y, TR_GX)
    bar = [0.0, r['BBy'] + (o['BBy'] - r['BBy']) * s, r['BBz'] + (o['BBz'] - r['BBz']) * s]
    return OL['lb_set'](b, bar, TR_GX, pole=lambda sx: [sx * (0.3 + 0.7 * s), -1.0 + 1.25 * s, -0.25 + 0.1 * s])


tr_pose = _memo(tr_pose)


def tr_poses():
    def at(a, b, s, press=0.0):
        return tr_pose(*[round(a[i] + (b[i] - a[i]) * s, 4) for i in range(2)], round(press, 4))
    T = at(TR_TOP, TR_LOW, 0.0)
    keys = [(0, 'T', T)]
    for f in range(5, 29, 5):
        keys.append((f, 'D%d' % f, at(TR_TOP, TR_LOW, 0.5 - 0.5 * math.cos(math.pi * f / 29))))
    keys.append((29, 'B', at(TR_TOP, TR_LOW, 1.0)))
    for f, pr in ((33, 0.0), (37, 0.0), (41, 0.08), (44, 0.25)):
        keys.append((f, 'U%d' % f, at(TR_LOW, TR_TOP, 0.5 - 0.5 * math.cos(math.pi * (f - 29) / 17), pr)))
    for f, pr in ((46, 0.38), (50, 0.65), (54, 0.9)):
        keys.append((f, 'P%d' % f, at(TR_TOP, TR_LOW, 0.0, pr)))
    keys.append((58, 'O', at(TR_TOP, TR_LOW, 0.0, 1.0)))
    for f, pr in ((64, 0.75), (70, 0.45), (76, 0.15)):
        keys.append((f, 'R%d' % f, at(TR_TOP, TR_LOW, 0.0, pr)))
    keys.append((82, 'T1', T))
    return timed(keys, 82)


_TR, _TR_KEYS = tr_poses()
mv('ex-thruster', _TR,
   ('Langhantel mit 2 × 10-kg-Bumpern im Frontgriff: Hände 50 cm, ganze Hand um die Stange, Handgelenke gestreckt, '
    'Oberarme 18° unter der Waagrechten; Stange auf den vorderen Schultern über der Fußmitte; Fersen 40 cm, '
    'Fußspitzen 15° außen; Rumpf aufrecht.',
    {'D15': 'Frontkniebeuge: Becken zurück und tief, Ellbogen vorn.',
     'B': 'Unten: Knie 120°, Rumpf 18° vor, Hüftgelenk 44 cm; Stange 94 cm.',
     'U41': 'Explosiv aufstehen; ab Stange 130 cm beginnen die Arme zu drücken.',
     'P50': 'Die Stange steigt senkrecht, der Kopf weicht 4 cm zurück.',
     'O': 'Oben: Arme gestreckt, Stange über der Fußmitte (203 cm), Kopf wieder unter der Stange.',
     'R70': 'Zurück auf die Schultern und direkt in die nächste Hocke.'},
    'Fersen am Boden, Rumpf aufrecht.',
    'Pause zwischen Aufstehen und Drücken; Stange vor dem Gesicht; Hohlkreuz oben.'),
   seq_of(_TR_KEYS),
   {'cam': [-3.5, -3.5, 1.20], 'target': [0.0, 0.0, 1.05], 'lens': 38},
   props=_GR.langhantel('BB', scheibe=(0.225, 0.045, '#1C1E24'), innen=0.69),
   soll={'B': {'knieR': (120, 2), 'rumpf': (18, 2)}, 'O': {'ellbogenR': (3, 3)}})


# ---------- #2390 Reifen-Flip ----------
# Reifen Ø 150 cm, 40 cm breit, flach (Mitte der Lauffläche 55 cm von der Mitte, Wulst Ø 40 cm); vordere Kante 60 cm vor
# den Sprunggelenken. Der Reifen kippt um seine ferne Kante am Boden (TF_P1), ab 90° um die andere Kante (TF_P2) und
# liegt danach 190 cm weiter vorn. Die Figur: tiefe Hocke (Knie 115°, Rumpf 68° vor), Hände im Untergriff unter der
# Lauffläche, Arme gestreckt; Anheben bis 38° mit zwei kurzen Schritten; rechtes Knie stößt gegen die Unterseite
# (Reifen 38 → 52°); Fuß ab, Hände in den Obergriff auf die Unterseite (120 cm); Umstoßen mit Schritt vor; nachgehen
# in drei Schritten bis 60 cm vor die neue Kante und wieder in die Hocke. Die Ansicht läuft gleichmäßig mit (TF_GO).
TF_EDGE, TF_D, TF_H, TF_R, TF_TUBE, TF_N = -0.60, 1.50, 0.40, 0.55, 0.20, 36
TF_P1 = (TF_EDGE - TF_D, 0.0)
TF_P2 = (TF_EDGE - TF_D - TF_H, 0.0)
TF_GO = TF_D + TF_H             # Weg je Wiederholung
TF_T = 120
TF_X = 0.20


def tf_rot(rel, th):
    """rel = (dy, dz) relativ zur fernen Kante im flach liegenden Reifen; th 0–180°."""
    a = math.radians(min(th, 90.0))
    y = TF_P1[0] + rel[0] * math.cos(a) - rel[1] * math.sin(a)
    z = TF_P1[1] + rel[0] * math.sin(a) + rel[1] * math.cos(a)
    if th > 90.0:
        b = math.radians(th - 90.0)
        dy, dz = y - TF_P2[0], z - TF_P2[1]
        y, z = TF_P2[0] + dy * math.cos(b) - dz * math.sin(b), TF_P2[1] + dy * math.sin(b) + dz * math.cos(b)
    return y, z


def tf_ring(th):
    """Mittellinie des Wulstes (TF_N Punkte) beim Kippwinkel th, als Weltpunkte."""
    cy = TF_EDGE - TF_D / 2 - TF_P1[0]
    out = []
    for k in range(TF_N):
        a = 2 * math.pi * k / TF_N
        y, z = tf_rot((cy + TF_R * math.sin(a), TF_TUBE), th)
        out.append([TF_R * math.cos(a), y, z])
    return out


def tf_grip(th, sx):
    """Griff im Untergriff unter der Wulst an der nahen Kante (2 cm innen, 6 cm hoch), x = sx·25 cm."""
    y, z = tf_rot((TF_D - 0.02, 0.06), th)
    return [sx * 0.25, y, z]


def tf_face(th, z, sx):
    """Punkt auf der Unterseite (zur Figur) in Höhe z, 3 cm davor."""
    a = math.radians(th)
    d = z / math.sin(a)
    y = TF_P1[0] + d * math.cos(a)
    return [sx * 0.22, y + 0.03 * math.sin(a), z - 0.03 * math.cos(a)]


def tf_legs(feet):
    out = {}
    for sd in 'LR':
        f = feet[sd]
        out[sd] = f if f[0] == 't' else ('g', f[1], 0.0, f[2], 0.0, abs(f[0]), 0.0)
    return out


def tf_reach(hz, lean, feet, th):
    """Becken-y so, dass der gestreckte rechte Arm den Griff erreicht (Hände im Untergriff am Reifen)."""
    from ablauf_carry import _arm_len
    arm = _arm_len('R') - 1e-4
    legs = tf_legs(feet)
    g = tf_grip(th, -1)

    def f(hy):
        p = OL['gs_pose'](hy, hz, lean, legs, head=-lean * 0.6)
        return math.dist(joint(p, 'upperarmR'), g) - arm, p
    lo, hi = g[1] + 0.05, g[1] + 1.6
    for _ in range(40):
        m = (lo + hi) / 2
        lo, hi = (lo, m) if f(m)[0] > 0 else (m, hi)
    p = f((lo + hi) / 2)[1]
    for sd, sx in (('L', 1), ('R', -1)):
        p = OL['arm_exact'](p, sd, tf_grip(th, sx), [sx * 0.3, 0.3, -1.0])
    return p


tf_reach = _memo(tf_reach)


def tf_free(hy, hz, lean, feet, hands=None, pole=(0.5, 0.2, -1.0)):
    """Becken frei bei (0, hy, hz); hands = (links, rechts) als Weltpunkte, sonst hängende Arme."""
    p = OL['gs_pose'](hy, hz, lean, tf_legs(feet), head=-lean * 0.6)
    if hands:
        for (sd, sx), h in zip((('L', 1), ('R', -1)), hands):
            p = OL['arm_exact'](p, sd, list(h), [sx * pole[0], pole[1], pole[2]])
    return p


tf_free = _memo(tf_free)


def tf_knee_gap(p, th):
    """Abstand des rechten Knies zur Unterseite des Reifens (positiv = davor)."""
    k = joint(p, 'shinR')
    a = math.radians(th)
    return (k[1] - TF_P1[0]) * math.sin(a) - k[2] * math.cos(a) - TF_TUBE


def tf_shift(p, dy):
    q = dict(p, dy=p['dy'] + dy)
    for k in p:
        if len(k) > 1 and k.endswith('y') and k[:-1] + 'x' in p and k[:-1] + 'z' in p:
            q[k] = p[k] + dy
    return q


def tf_anchors():
    X = TF_X

    def ft(l, r):
        return {'L': (X,) + tuple(l), 'R': (-X,) + tuple(r)}

    def kneeup(l, th_r):
        return {'L': (X,) + tuple(l), 'R': ('t', th_r, 90.0, 0.0)}

    def grips(th):
        return (tuple(tf_grip(th, 1)), tuple(tf_grip(th, -1)))

    def face(th, z):
        return (tuple(tf_face(th, z, 1)), tuple(tf_face(th, z, -1)))
    A = []
    # Anheben: gestreckte Arme, Becken steigt, kurzer Schritt rechts (30 cm) und links (50 cm)
    for f, hz, lean, l, r, th in ((0, 0.50, 70.0, (0, 0), (0, 0), 0.0), (5, 0.56, 66.0, (0, 0), (0, 0), 4.0),
                                  (9, 0.64, 60.0, (0, 0), (0, 0), 10.0),
                                  (12, 0.70, 55.0, (0, 0), (-0.15, 0.07), 15.0),
                                  (15, 0.76, 50.0, (0, 0), (-0.30, 0), 20.0),
                                  (18, 0.81, 44.0, (0, 0), (-0.30, 0), 25.0),
                                  (21, 0.84, 38.0, (-0.25, 0.07), (-0.30, 0), 30.0),
                                  (25, 0.86, 32.0, (-0.50, 0), (-0.30, 0), 35.0),
                                  (29, 0.88, 28.0, (-0.50, 0), (-0.30, 0), 38.0)):
        A.append((f, 'reach', dict(hz=hz, lean=lean, feet=ft(l, r), th=th)))
    # Knie stoßen: rechter Oberschenkel bis waagrecht (Knie 90°), das Knie drückt die Unterseite
    for f, th, hy, tr in TF_KNEE:
        if th is None:
            th = tf_touch(tf_free(hy, 0.90, 26.0, kneeup((-0.50, 0), tr)))
        A.append((f, 'free', dict(hy=hy, hz=0.90, lean=26.0, feet=kneeup((-0.50, 0), tr), hands=grips(th),
                                  pole=(0.4, 0.3, -1.0), th=th)))
    # Umgreifen: rechter Fuß setzt auf, Hände in den Obergriff auf die Unterseite (bis 120 cm)
    for f, th, hy, r, h in ((47, 53.0, -0.74, (-0.85, 0.06), None), (51, 56.0, -0.78, (-0.95, 0), 1.10),
                            (55, 59.0, -0.80, (-0.95, 0), 1.18), (58, 62.0, -0.82, (-0.95, 0), 1.20)):
        hands = grips(th) if h is None else face(th, h)
        A.append((f, 'free', dict(hy=hy, hz=0.90, lean=25.0, feet=ft((-0.50, 0), r), hands=hands,
                                  pole=(0.6, 0.0, -1.0), th=th)))
    # Umstoßen: rechts tritt vor (145), links folgt (110), Arme strecken nach vorn, Reifen kippt über 90°
    for f, th, hy, l, r, lean in ((61, 66.0, -0.95, (-0.50, 0), (-1.20, 0.07), 27.0),
                                  (64, 74.0, -1.12, (-0.75, 0.08), (-1.45, 0), 29.0),
                                  (66, 82.0, -1.25, (-0.95, 0.06), (-1.45, 0), 30.0),
                                  (68, 90.0, -1.33, (-1.10, 0), (-1.45, 0), 30.0)):
        A.append((f, 'free', dict(hy=hy, hz=0.89, lean=lean, feet=ft(l, r), hands=face(th, 1.25),
                                  pole=(0.6, 0.0, -1.0), th=th)))
    for f, th in ((71, 110.0), (74, 145.0), (77, 180.0)):
        A.append((f, 'free', dict(hy=-1.33, hz=0.89, lean=30.0, feet=ft((-1.10, 0), (-1.45, 0)),
                                  hands=((0.22, -2.13, 1.25), (-0.22, -2.13, 1.25)), pole=(0.6, 0.0, -1.0), th=th)))
    # Nachgehen: rechts, links bis 60 cm vor die neue Kante, dann wieder in die Hocke
    for f, hy, hz, lean, l, r in ((82, -1.36, 0.92, 12.0, (-1.10, 0), (-1.45, 0)),
                                  (86, -1.55, 0.93, 6.0, (-1.10, 0), (-1.70, 0.10)),
                                  (90, -1.70, 0.92, 6.0, (-1.10, 0), (-1.90, 0)),
                                  (94, -1.80, 0.93, 6.0, (-1.50, 0.10), (-1.90, 0)),
                                  (98, -1.90, 0.92, 6.0, (-1.90, 0), (-1.90, 0)),
                                  (104, -1.91, 0.80, 30.0, (-1.90, 0), (-1.90, 0)),
                                  (110, -1.93, 0.64, 52.0, (-1.90, 0), (-1.90, 0))):
        A.append((f, 'free', dict(hy=hy, hz=hz, lean=lean, feet=ft(l, r), th=180.0)))
    nxt = tuple((sx * 0.25, tf_grip(0.0, sx)[1] - TF_GO, 0.10) for sx in (1, -1))
    A.append((115, 'free', dict(hy=-1.95, hz=0.54, lean=67.0, feet=ft((-1.90, 0), (-1.90, 0)), hands=nxt,
                                pole=(0.3, 0.3, -1.0), th=180.0)))
    A.append((TF_T, 'shift', dict(hz=0.50, lean=70.0, feet=ft((0, 0), (0, 0)), th=0.0)))
    return A


TF_KNEE = ((33, 39.0, -0.40, 45.0), (37, None, -0.52, 70.0), (40, None, -0.62, 85.0), (43, None, -0.68, 90.0))


def tf_touch(p):
    """Kippwinkel, bei dem die Unterseite das rechte Knie berührt."""
    lo, hi = 20.0, 89.0
    for _ in range(30):
        m = (lo + hi) / 2
        lo, hi = (m, hi) if tf_knee_gap(p, m) < 0 else (lo, m)
    return round((lo + hi) / 2, 2)


def tf_key(kind, a):
    a = dict(a)
    th = a.pop('th')
    if kind == 'reach':
        p = tf_reach(th=th, **a)
    elif kind == 'shift':
        p = tf_shift(tf_reach(th=th, **a), -TF_GO)
        th = 180.0
    else:
        p = tf_free(**a)
    return p, th


tf_free = _memo(tf_free)


def tf_poses():
    keys = []
    for f, kind, a in tf_anchors():
        p, th = tf_key(kind, a)
        for k, pt in enumerate(tf_ring(th)):
            p['TI%dx' % k], p['TI%dy' % k], p['TI%dz' % k] = pt
        p = tf_shift(p, TF_GO * f / TF_T)
        name = {0: 'A', 29: 'H', 43: 'K', 58: 'G', 68: 'S', 77: 'U', 98: 'N', TF_T: 'A1'}.get(f, 'F%d' % f)
        keys.append((f, name, p))
    return timed(keys, TF_T)


def tf_props():
    out = []
    for k in range(TF_N):
        a, b = 'TI%d' % k, 'TI%d' % ((k + 1) % TF_N)
        out.append(_GR.rohr('p:' + a, 'p:' + b, TF_TUBE, '#15171C'))
        out.append({'t': 'ball', 'r': TF_TUBE, 'pt': a, 'color': '#15171C'})
    return out


_TF, _TF_KEYS = tf_poses()
mv('ex-tire-flip', _TF,
   ('Traktorreifen (Ø 150 cm, 40 cm breit) liegt flach, die nahe Kante 60 cm vor den Sprunggelenken; tiefe Hocke, '
    'Füße hüftbreit, Knie 117°, Rumpf 70° vor, Brust am Reifen; Hände im Untergriff unter der Lauffläche, Arme '
    'gestreckt.',
    {'F15': 'Beine und Hüfte strecken, der Reifen hebt sich; kurzer Schritt rechts.',
     'H': 'Reifen 38° gekippt, Griff auf Hüfthöhe; links ist nachgesetzt.',
     'K': 'Rechtes Knie stößt gegen die Unterseite, Oberschenkel waagrecht, der Reifen kippt auf 51°.',
     'G': 'Fuß ab, die Hände greifen um und drücken flach gegen die Unterseite (120 cm).',
     'S': 'Schritt vor, Arme strecken, der Reifen steht senkrecht.',
     'U': 'Der Reifen fällt nach vorn und liegt 190 cm weiter vorn.',
     'N': 'Nachgehen bis vor die neue Kante, dann wieder in die Hocke.'},
    'Rücken gerade, Arme beim Anheben gestreckt, der Reifen bleibt nah am Körper.',
    'Bizepsbeugen am Reifen; runder Rücken; Reifen nur mit den Armen stoßen.'),
   seq_of(_TF_KEYS),
   {'cam': [-6.2, -1.4, 1.35], 'target': [0.0, -1.1, 0.80], 'lens': 35},
   props=tf_props(),
   soll={'A': {'knieR': (117, 3), 'rumpf': (70, 3), 'ellbogenR': (2, 3)}, 'K': {'knieR': (90, 2)}})


# ---------- #2391 Kniebeuge mit Trap Bar ----------
# Fersen 30 cm, Fußspitzen gerade; Griffe (x ±32 cm) über den Sprunggelenken, die Schultern senkrecht darüber, Arme
# gestreckt. Unten Knie 110°: der Rumpf neigt sich so weit, dass die gestreckten Arme die Griffe bei 22,5 cm (Scheiben
# am Boden) erreichen (TB_LOW, gelöst).
TB_X, TB_GX, TB_Z0 = 0.15, 0.32, 0.225
TB_TOP = (5.0, 4.0)


def tb_body(knee, lean):
    """Becken so weit hinter den Sprunggelenken, dass das rechte Schultergelenk senkrecht über der Griffachse liegt."""
    lo, hi = -0.6, 0.4
    p = None
    for _ in range(30):
        m = (lo + hi) / 2
        p = sq_body(knee, lean, m, x=TB_X, out=0.0)
        lo, hi = (lo, m) if joint(p, 'upperarmR')[1] > 0 else (m, hi)
    return p


tb_body = _memo(tb_body)


def tb_pose(knee, lean):
    """Hände um die Griffe, Arme gestreckt; Pose-Punkt TB = Griffmitte."""
    from ablauf_carry import _arm_len
    arm = _arm_len('R') - 1e-4
    p = tb_body(knee, lean)
    s = joint(p, 'upperarmR')
    z = s[2] - math.sqrt(arm ** 2 - (TB_GX + s[0]) ** 2 - s[1] ** 2)
    for sd, sx in (('L', 1), ('R', -1)):
        p = OL['arm_exact'](p, sd, [sx * TB_GX, 0.0, z], [sx * 0.3, 0.2, -1.0])
    return dict(p, TBx=0.0, TBy=0.0, TBz=z)


def tb_low(knee):
    """Rumpfneigung, bei der die Griffe auf TB_Z0 stehen."""
    lo, hi = 20.0, 60.0
    for _ in range(25):
        m = (lo + hi) / 2
        lo, hi = (m, hi) if tb_pose(knee, m)['TBz'] > TB_Z0 else (lo, m)
    return round((lo + hi) / 2, 3)


TB_LOW = (110.0, 40.265)


def tb_poses():
    def at(s):
        return tb_pose(*[round(TB_LOW[i] + (TB_TOP[i] - TB_LOW[i]) * s, 4) for i in range(2)])
    keys = [(0, 'U', at(0.0))]
    for f in (7, 14, 21, 28):
        keys.append((f, 'A%d' % f, at(0.5 - 0.5 * math.cos(math.pi * f / 34))))
    keys.append((34, 'O', at(1.0)))
    keys.append((43, 'O2', at(1.0)))
    for f in (51, 59, 67, 75):
        keys.append((f, 'S%d' % f, at(0.5 + 0.5 * math.cos(math.pi * (f - 43) / 39))))
    keys.append((82, 'B', at(0.0)))
    keys.append((86, 'U1', at(0.0)))
    return timed(keys, 86)


_TB, _TB_KEYS = tb_poses()
mv('ex-trap-bar-squat', _TB,
   ('Trap Bar mit 2 × 20 kg (Ø 45 cm), Figur steht in der Mitte, Griffe neben der Fußmitte, Fersen 30 cm; unten Knie '
    '110°, Rumpf 40° vor, Hüftgelenk 46 cm, Arme gestreckt, Hände um die Griffe (Neutralgriff), Schultern über den '
    'Griffen.',
    {'A14': 'Knie und Hüfte strecken gleichzeitig, der Rumpf richtet sich auf.',
     'O': 'Oben: Stand, Arme hängen gestreckt, Griffe 85 cm, Rahmen waagrecht.',
     'S59': 'Absenken auf demselben Weg, Schultern bleiben über den Griffen.',
     'B': 'Die Scheiben tippen den Boden an.'},
    'Arme gestreckt, Rahmen waagrecht, Schultern über den Griffen.',
    'Rumpf kippt weit vor; Scheiben prallen auf.'),
   seq_of(_TB_KEYS),
   {'cam': [-2.6, -2.9, 0.80], 'target': [0.0, 0.0, 0.65], 'lens': 38},
   props=_GR.trap_bar('TB'),
   soll={'U': {'knieR': (110, 2), 'rumpf': (40, 2), 'ellbogenR': (2, 3)}, 'O': {'knieR': (5, 2)}})


# ---------- #2392 Wand-Drills ----------
# Stand auf dem linken Bein (Sprunggelenk 8 cm links der Mitte, Knie gestreckt), Körper lehnt 5° zur Wand (links);
# linke Hand flach an der Wand auf Schulterhöhe, Arm waagrecht gestreckt; rechtes Bein: Knie bis Hüfthöhe (Hüfte
# 90°, Knie 90°, Fuß angezogen), dann drehen (−60° = Knie nach rechts außen, +25° = quer nach links).
WL_X, WL_LEAN = 0.08, 5.0


def wl_pose(lift, rot):
    from lib import tilt
    from ablauf_lib import turn
    legs = {'L': ('g', 0.0, 0.0, 0.0, 0.0, WL_X, 0.0), 'R': ('t', 90.0 * lift, 90.0 * lift, 0.0)}
    build = lambda z: OL['gs_pose'](0.0, z, 0.0, legs, head=0.0)
    p, _ = OL['knee_at'](build, 2.0, 'L', 0.80, 1.00)
    if rot:
        p = turn(p, ['thighR', 'shinR', 'footR'], rot, 'z')
    a = joint(p, 'footL')
    p = tilt(p, gy=WL_LEAN)
    b = joint(p, 'footL')
    p = dict(p, dx=p.get('dx', 0.0) + a[0] - b[0], dy=p.get('dy', 0.0) + a[1] - b[1], dz=p.get('dz', 0.0) + a[2] - b[2])
    s = joint(p, 'upperarmL')
    from ablauf_carry import _arm_len
    hand = [s[0] + _arm_len('L') - 1e-4, s[1], s[2]]
    p = OL['arm_exact'](p, 'L', hand, [0.0, 0.0, -1.0])
    from ablauf_lib import dir_to
    p['handL'] = dir_to('handL', [0.0, 0.0, 1.0])       # Hand flach an der Wand, Finger nach oben
    return dict(p, WLx=hand[0], WLy=hand[1], WLz=hand[2])


wl_pose = _memo(wl_pose)


def wl_poses():
    S = wl_pose(0.0, 0.0)
    seq = [(0, 'S', 0.0, 0.0)]
    # Marschieren: 0,7 s hoch, 0,3 s oben, 0,7 s ab, 0,3 s stehen
    seq += [(6, 'M6', 0.45, 0.0), (11, 'M11', 0.85, 0.0), (17, 'M', 1.0, 0.0), (24, 'Mh', 1.0, 0.0),
            (30, 'M30', 0.6, 0.0), (35, 'M35', 0.2, 0.0), (41, 'S1', 0.0, 0.0)]
    # Öffnen: hoch, 60° nach außen, zurück, ab
    seq += [(48, 'O0', 0.45, 0.0), (55, 'O1', 1.0, 0.0), (61, 'O61', 1.0, -35.0), (66, 'O', 1.0, -60.0),
            (71, 'O71', 1.0, -30.0), (76, 'O2', 1.0, 0.0), (83, 'O83', 0.4, 0.0), (89, 'S2', 0.0, 0.0)]
    # Kreuzen: hoch, 25° quer nach links, zurück, ab
    seq += [(96, 'K0', 0.45, 0.0), (103, 'K1', 1.0, 0.0), (110, 'K', 1.0, 25.0), (116, 'K2', 1.0, 0.0),
            (123, 'K123', 0.5, 0.0), (130, 'K130', 0.1, 0.0), (137, 'S3', 0.0, 0.0)]
    keys = [(f, n, wl_pose(round(l, 3), r)) for f, n, l, r in seq]
    return timed(keys, 144), S


_WL, _WL_KEYS = wl_poses()[0]
WL_WALL = _WL['S']['WLx'] + 0.03
mv('ex-wall-drills', _WL,
   ('Linke Seite zur Wand: Stand auf dem linken Bein, Körper lehnt 5° zur Wand, linke Hand flach an der Wand auf '
    'Schulterhöhe (144 cm), Arm waagrecht gestreckt; rechtes Bein ist das Arbeitsbein.',
    {'M': 'Marschieren: rechtes Knie auf Hüfthöhe, Hüfte 90°, Knie 90°, Fuß angezogen.',
     'O': 'Öffnen: Knie auf Hüfthöhe 60° nach außen, das Knie zeigt nach rechts.',
     'K': 'Kreuzen: Knie 25° quer vor den Körper nach links.',
     'S2': 'Zwischen den Drills absetzen.'},
    'Becken waagrecht, Standbein gestreckt, Hand an der Wand.',
    'Rumpf kippt nach hinten; Becken dreht mit.'),
   seq_of(_WL_KEYS),
   {'cam': [-1.7, -2.9, 1.00], 'target': [0.1, 0.0, 0.95], 'lens': 35},
   props=[_GR.quader(WL_WALL, WL_WALL + 0.10, -1.2, 1.2, 0.0, 2.4, '#5A6070')],
   soll={'M': {'huefteR': (90, 2), 'knieR': (90, 2), 'knieL': (2, 2)}})


# ---------- #2393 Wall Squat ----------
# Fersen 50 cm vor der Wand (Sprunggelenke 55 cm), 40 cm auseinander, Fußspitzen gerade; Rumpf senkrecht, Rücken,
# Gesäß und Hinterkopf an der Wand: das Becken bleibt in festem Abstand zur Wand (WQ_HY, per Netzprüfung) und gleitet
# nur hinab; oben sind die Knie gestreckt und die Beine schräg.
WQ_WALL, WQ_HY = 0.55, 0.44
WQ_TOP = 3.0                   # oben Knie fast gestreckt, Beine schräg (Hüftgelenk 80 cm)


def wq_pose(knee):
    return sq_body(knee, 0.0, WQ_HY, head=0.0, x=0.20, out=0.0)


def wq_poses():
    def k(s):
        return round(WQ_TOP + (90.0 - WQ_TOP) * s, 3)
    keys = [(0, 'O', wq_pose(WQ_TOP))]
    for f in (6, 12, 18, 24, 30):
        keys.append((f, 'D%d' % f, wq_pose(k(0.5 - 0.5 * math.cos(math.pi * f / 36)))))
    keys.append((36, 'U', wq_pose(90.0)))
    keys.append((108, 'U2', wq_pose(90.0)))
    for f in (114, 120, 126, 132, 138):
        keys.append((f, 'H%d' % f, wq_pose(k(0.5 + 0.5 * math.cos(math.pi * (f - 108) / 36)))))
    return timed(keys, 144)


_WQ, _WQ_KEYS = wq_poses()
mv('ex-wall-squat', _WQ,
   ('Rücken, Gesäß und Hinterkopf an der Wand; Fersen 50 cm vor der Wand, 40 cm auseinander, Fußspitzen gerade; '
    'Arme hängen.',
    {'D18': 'Der Rücken gleitet an der Wand hinab, die Knie beugen sich.',
     'U': 'Unten: Knie 90°, Oberschenkel waagrecht, Unterschenkel senkrecht; Hüftgelenk 46 cm.',
     'U2': 'Halten (im Training 30 s).',
     'H120': 'Wieder hochgleiten.'},
    'Füße und Rücken an der Wand.',
    'Hände auf den Knien; Fersen heben.'),
   seq_of(_WQ_KEYS),
   {'cam': [-3.4, -1.3, 0.70], 'target': [0.0, 0.2, 0.75], 'lens': 35},
   props=[_GR.quader(-1.2, 1.2, WQ_WALL, WQ_WALL + 0.10, 0.0, 2.4, '#5A6070')],
   soll={'U': {'knieR': (90, 2)}})


# ---------- #2394 Wandsitzen ----------
# Wie #2393, Fersen 30 cm auseinander; Schienbeine unten senkrecht → Sprunggelenke 56 cm, Fersen 51 cm vor der Wand.
# Hineingleiten 1,2 s, halten, für die Schleife in den letzten 0,8 s wieder hoch.
def ws_pose(knee):
    return sq_body(knee, 0.0, WQ_HY, head=0.0, x=0.15, out=0.0)


def ws_poses():
    def k(s):
        return round(WQ_TOP + (90.0 - WQ_TOP) * s, 3)
    keys = [(0, 'O', ws_pose(WQ_TOP))]
    for f in (6, 12, 18, 24):
        keys.append((f, 'D%d' % f, ws_pose(k(0.5 - 0.5 * math.cos(math.pi * f / 29)))))
    keys.append((29, 'U', ws_pose(90.0)))
    keys.append((101, 'U2', ws_pose(90.0)))
    for f in (106, 111, 116):
        keys.append((f, 'H%d' % f, ws_pose(k(0.5 + 0.5 * math.cos(math.pi * (f - 101) / 19)))))
    return timed(keys, 120)


_WS, _WS_KEYS = ws_poses()
mv('ex-wallsit', _WS,
   ('Rücken an der Wand, Fersen 51 cm vor der Wand, 30 cm auseinander; Beine schräg, Knie fast gestreckt.',
    {'D12': 'Der Rücken gleitet an der Wand hinab.',
     'U': 'Gesäß und ganzer Rücken an der Wand, Hüftgelenk 46 cm, Oberschenkel waagrecht, Schienbeine senkrecht, '
          'Knie 90°; Arme hängen neben dem Körper.',
     'U2': 'Position halten.',
     'H111': 'Für die Schleife wieder hochgleiten.'},
    'Alles außer der Atmung.',
    'Hände auf den Oberschenkeln; Knie vor den Zehen.'),
   seq_of(_WS_KEYS),
   {'cam': [-3.4, -1.3, 0.70], 'target': [0.0, 0.2, 0.75], 'lens': 35},
   props=[_GR.quader(-1.2, 1.2, WQ_WALL, WQ_WALL + 0.10, 0.0, 2.4, '#5A6070')],
   soll={'U': {'knieR': (90, 2), 'huefteR': (90, 3)}})


# ---------- #2395 Sissy Squat mit Zusatzgewicht ----------
# Beine wie #1882 (ablauf_knee_extension.sissy: Fußballen fest, Füße 20 cm, 10° außen); hier Knie 0 → 85°,
# Unterschenkel 0 → 40° vor, damit Oberschenkel und Rumpf als Linie 45° nach hinten; Fersen 5 → 8 cm. Rechte Hand
# umfasst den Pfosten (35 cm rechts) auf 110 cm, linker Arm hält die 10-kg-Scheibe (Ø 33 cm) flach vor dem Brustbein.
WSS_POST = (-0.35, None)
WSS_POST_Y = -0.10            # Griffseite des Pfostens 2 cm vor den Fußballen
WSS_HAND_Z = 1.10
WSS_K = 83.0                  # Kniewinkel der Beinkette; gemessen 85° (Fuß schräg)
WSS_PLATE = (0.165, 0.03, '#2A2D33')


def wss_pose(tau, k, beta):
    import ablauf_knee_extension as KE
    from lib import at, chest_frame
    p = KE.sissy(tau, k, beta, 1.0)
    y = WSS_POST_Y
    p = OL['arm_exact'](p, 'R', [WSS_POST[0] + 0.045, y, WSS_HAND_Z], [-0.6, 0.6, -0.4])
    fr = chest_frame(p, ROOT0)
    c0 = at(fr, 0.13, -0.10, 0.0)
    c1 = at(fr, 0.13 + WSS_PLATE[1], -0.10, 0.0)
    h = at(fr, 0.13 + WSS_PLATE[1] + 0.035, -0.10, -0.04)
    p = OL['arm_exact'](p, 'L', h, [1.0, -0.2, -0.3])
    return dict(p, PL0x=c0[0], PL0y=c0[1], PL0z=c0[2], PL1x=c1[0], PL1y=c1[1], PL1z=c1[2])


def wss_poses():
    def at_(s):
        return wss_pose(round(40.0 * s, 3), round(WSS_K * s, 3), round(26.0 + (37.0 - 26.0) * s, 3))
    keys = [(0, 'A', at_(0.0))]
    for f in (9, 18, 27, 36, 45):
        keys.append((f, 'D%d' % f, at_(0.5 - 0.5 * math.cos(math.pi * f / 53))))
    keys.append((53, 'B', at_(1.0)))
    keys.append((77, 'B2', at_(1.0)))
    for f in (85, 93, 101):
        keys.append((f, 'U%d' % f, at_(0.5 + 0.5 * math.cos(math.pi * (f - 77) / 33))))
    return timed(keys, 110)


def wss_props():
    import ablauf_knee_extension as KE
    return KE.rack_strebe(WSS_POST[0], WSS_POST_Y + 0.0375) + [
        {'t': 'line', 'from': 'p:PL0', 'to': 'p:PL1', 'r': WSS_PLATE[0], 'color': WSS_PLATE[2]},
        {'t': 'line', 'from': 'p:PL0', 'to': 'p:PL1', 'r': 0.026, 'color': '#0E0F12'}]


_WSS, _WSS_KEYS = wss_poses()
mv('ex-weighted-sissy-squat', _WSS,
   ('Stand auf den Fußballen (Fersen 5 cm hoch), Füße 20 cm auseinander, 10° außen; rechte Hand umfasst den Pfosten '
    'rechts auf 110 cm; linker Arm hält die 10-kg-Scheibe flach vor dem Brustbein, Unterarm quer davor; Körper gerade.',
    {'D27': 'Knie schieben nach vorn unten, der gerade Körper neigt sich nach hinten.',
     'B': 'Unten: Knie 85°, Unterschenkel 40° vor, Oberschenkel und Rumpf eine Linie 45° nach hinten; Fersen 8 cm; '
          'Knie 44 cm hoch, 27 cm vor.',
     'B2': 'Halten.',
     'U93': 'Als Brett zurück nach oben.'},
    'Hüfte gestreckt, Scheibe vor der Brust, Hand am Pfosten.',
    'Hüfte beugt; Ziehen am Pfosten.'),
   seq_of(_WSS_KEYS),
   {'cam': [3.6, -0.35, 0.90], 'target': [0.0, 0.05, 0.90], 'lens': 40},
   props=wss_props(), ground='clamp',
   soll={'A': {'knieR': (2, 3), 'huefteR': (1, 4)}, 'B': {'knieR': (85, 2), 'rumpf': (-46, 3), 'huefteR': (8, 4)}})


# ---------- #2396 Kniebeuge mit Zusatzgewicht (Gewichtsgürtel zwischen zwei Flachbänken) ----------
# Füße auf zwei Flachbänken (Polster 44 cm, Innenkanten 30 cm auseinander, um ±6 cm längs versetzt, damit die T-Füße
# frei bleiben), Sprunggelenke ±22,5 cm, Fußspitzen 20° außen. Gürtel um die Hüfte (Ellipse 34 × 26 cm, 3 cm über den
# Hüftgelenken), Kette von zwei Ringen vorn (±8 cm, 12 cm vor) je 55 cm zum Loch der 20-kg-Scheibe (Ø 45 cm, quer
# zwischen den Bänken). Becken so weit zurück, dass Becken und Schultern im Mittel über den Sprunggelenken liegen.
WSQ_UP, WSQ_X, WSQ_OUT = 0.44, 0.225, 20.0
WSQ_LOW = (120.0, 15.0, 0.08)
WSQ_TOP = (2.0, 2.0, 0.0)
WSQ_CHAIN = 0.55
WSQ_PLATE = (0.225, 0.05, '#1C1E24')


def wsq_body(knee, lean, hy):
    legs = {sd: ('g', 0.0, 0.0, WSQ_UP, 0.0, WSQ_X, WSQ_OUT) for sd in 'LR'}
    return knee_at(lambda z: OL['gs_pose'](hy, z, lean, legs, head=-lean * 0.6), knee, 'R', 0.55, 1.65)[0]


wsq_body = _memo(wsq_body)


def wsq_pose(knee, lean, hy):
    p = dict(wsq_body(knee, lean, hy))
    hl, hr = joint(p, 'thighL'), joint(p, 'thighR')
    c = [(hl[i] + hr[i]) / 2 for i in range(3)]
    z = c[2] + 0.03
    for k in range(16):
        a = 2 * math.pi * k / 16
        p['GU%dx' % k], p['GU%dy' % k], p['GU%dz' % k] = 0.17 * math.sin(a), c[1] + 0.02 - 0.13 * math.cos(a), z
    rings = [(sx * 0.08, c[1] - 0.12, z - 0.02) for sx in (1, -1)]
    dz = math.sqrt(WSQ_CHAIN ** 2 - 0.08 ** 2)
    hole = (0.0, c[1] - 0.12, z - 0.02 - dz)
    for n, r in zip(('RL', 'RR'), rings):
        p[n + 'x'], p[n + 'y'], p[n + 'z'] = r
    p['WPx'], p['WPy'], p['WPz'] = hole
    return p


def wsq_props():
    out = []
    for sx, dy in ((1, 0.06), (-1, -0.06)):
        out += _GR.flachbank(sx * (0.15 + 0.145), dy, oben=WSQ_UP)
    for k in range(16):
        out.append(_GR.rohr('p:GU%d' % k, 'p:GU%d' % ((k + 1) % 16), 0.03, '#2A1E16'))
    for n in ('RL', 'RR'):
        out.append({'t': 'ball', 'r': 0.018, 'pt': n, 'color': _GR.METALL})
        out.append(_GR.rohr('p:' + n, 'p:WP', 0.006, _GR.METALL, 0.9))
    r, d, col = WSQ_PLATE
    out.append({'t': 'line', 'from': {'at': 'p:WP', 'off': [-d / 2, 0.0, -0.0]},
                'to': {'at': 'p:WP', 'off': [d / 2, 0.0, 0.0]}, 'r': r, 'color': col})
    return out


def wsq_poses():
    def at(s):
        return wsq_pose(*[round(WSQ_TOP[i] + (WSQ_LOW[i] - WSQ_TOP[i]) * s, 4) for i in range(3)])
    keys = [(0, 'O', at(0.0))]
    for f in (8, 16, 24, 32, 40):
        keys.append((f, 'D%d' % f, at(0.5 - 0.5 * math.cos(math.pi * f / 48))))
    keys.append((48, 'U', at(1.0)))
    keys.append((53, 'U2', at(1.0)))
    for f in (60, 67, 74, 81):
        keys.append((f, 'A%d' % f, at(0.5 + 0.5 * math.cos(math.pi * (f - 53) / 33))))
    keys.append((86, 'O2', at(0.0)))
    return timed(keys, 96)


_WSQ, _WSQ_KEYS = wsq_poses()
mv('ex-weighted-squat', _WSQ,
   ('Füße auf zwei parallelen Flachbänken (Innenkanten 30 cm), Fersen 45 cm, Fußspitzen 20° außen; Gürtel um die '
    'Hüfte, die 20-kg-Scheibe hängt an der Kette zwischen den Bänken; Arme hängen gestreckt seitlich.',
    {'D24': 'Absenken: Knie vor, Becken zurück, Rumpf neigt sich; die Scheibe sinkt zwischen die Bänke.',
     'U': 'Unten: Knie 120°, Rumpf 15° vor, Hüftgelenk 48 cm über dem Polster; Scheibe 16 cm über dem Boden.',
     'A67': 'Aufstehen, die Scheibe steigt senkrecht mit.'},
    'Füße auf den Bänken, Scheibe pendelt nicht.',
    'Scheibe schlägt auf den Boden; Scheibe streift die Bänke.'),
   seq_of(_WSQ_KEYS),
   {'cam': [-1.9, -3.1, 0.90], 'target': [0.0, 0.0, 0.95], 'lens': 35},
   props=wsq_props(),
   soll={'U': {'knieR': (120, 2), 'rumpf': (15, 2)}, 'O': {'knieR': (2, 3)}})


# ---------- #2397 Langhantel-Kniebeuge mit breitem Stand ----------
# Wie #2388 (su_back), aber Fersen 75 cm, Fußspitzen 30° außen; unten Knie 100°, Rumpf 45° vor; Knie über den Pol WB_KX
# in Richtung der Fußspitzen nach außen.
WB_TOP, WB_LOW, WB_KX = (4.0, 2.0), (100.0, 45.0), 1.18


def wb_back(knee, lean):
    def f(h):
        return lb_back(bx_body(knee, lean, h, WB_KX, x=0.375, out=30.0), 0.45, 0.05, 0.04)
    h0, h1 = 0.10, 0.20
    e0, e1 = f(h0)['BBy'] - SQ_Y, f(h1)['BBy'] - SQ_Y
    for _ in range(8):
        if abs(e1) < 1e-4 or e1 == e0:
            break
        h0, h1, e0 = h1, h1 - e1 * (h1 - h0) / (e1 - e0), e1
        e1 = f(h1)['BBy'] - SQ_Y
    return f(h1)


def wb_poses():
    def at(a, b, s):
        return wb_back(*[round(a[i] + (b[i] - a[i]) * s, 4) for i in range(2)])
    T = at(WB_TOP, WB_LOW, 0.0)
    keys = [(0, 'T', T)]
    for f in range(6, 53, 6):
        keys.append((f, 'D%d' % f, at(WB_TOP, WB_LOW, 0.5 - 0.5 * math.cos(math.pi * f / 53))))
    keys += [(53, 'B', at(WB_TOP, WB_LOW, 1.0)), (58, 'B1', at(WB_TOP, WB_LOW, 1.0))]
    for f in range(64, 91, 6):
        keys.append((f, 'U%d' % f, at(WB_LOW, WB_TOP, 0.5 - 0.5 * math.cos(math.pi * (f - 58) / 33))))
    keys.append((91, 'T1', T))
    return timed(keys, 101)


_WB, _WB_KEYS = wb_poses()
mv('ex-wide-stance-barbell-squat', _WB,
   ('Langhantel 2 × 20 kg auf dem oberen Trapez über der Fußmitte, Hände 90 cm im Obergriff; Fersen 75 cm auseinander, '
    'Fußspitzen 30° nach außen; Power Rack hinter der Figur.',
    {'D24': 'Absenken: Becken nach hinten, die Knie schieben in Richtung der Fußspitzen nach außen.',
     'B': 'Unten: Knie 100°, Rumpf 45° vor, Hüftgelenk 48 cm und 23 cm hinter den Sprunggelenken; Knie über den '
          'Fußspitzen; Stange 85 cm.',
     'U76': 'Aufrichten, die Knie drücken weiter nach außen, Hüfte vor.'},
    'Füße, Schienbeine fast senkrecht.',
    'Knie nach innen; Fußaußenkante hebt ab.'),
   seq_of(_WB_KEYS),
   {'cam': [-2.0, -3.5, 0.90], 'target': [0.0, 0.0, 0.85], 'lens': 32},
   props=_GR.langhantel('BB', scheibe=SQ_PLATE, innen=0.71) + _GR.rack(0.0, 0.60, haken=1.37, ablage=0.70),
   soll={'B': {'knieR': (100, 2), 'rumpf': (45, 2)}, 'T': {'knieR': (4, 2)}})


# ---------- #2398 Zercher-Kniebeuge ----------
# Fersen 40 cm, Fußspitzen 15° außen. Arme fest im Brustrahmen: Hände ineinander vor dem Brustbein (ZC_HAND), Ellbogen
# über den Pol ZC_POLE vorn unten; die Stange liegt in beiden Ellenbeugen (auf der Winkelhalbierenden, ZC_CREASE vom
# Ellbogengelenk). Das Becken steht so, dass die Stange über der Fußmitte liegt (Sekante wie sq_back).
ZC_TOP, ZC_LOW = (3.0, 2.0), (120.0, 20.0)
ZC_UP, ZC_ELX, ZC_ELB = 20.0, 0.14, 135.0
ZC_CREASE = 0.045


def zc_arms(p):
    """Oberarme ZC_UP vor dem Rumpf, Ellbogen ZC_ELX von der Mitte, Ellbogen ZC_ELB gebeugt, Unterarme zur Mitte."""
    from lib import chest_frame
    from ablauf_carry import _blen
    fr = chest_frame(p, ROOT0)
    O, u, n, x = fr
    f = fk(p, ROOT0)
    for sd, sx in (('L', 1), ('R', -1)):
        S = f['upperarm' + sd][0]
        lu, lf = _blen('upperarm' + sd), _blen('forearm' + sd) + 0.45 * _blen('hand' + sd)
        a = math.radians(ZC_UP)
        side = sx * ZC_ELX - sum((S[i] - O[i]) * x[i] for i in range(3))
        d = [-u[i] * math.cos(a) + n[i] * math.sin(a) for i in range(3)]
        e = [S[i] + d[i] * lu for i in range(3)]
        e = [e[i] + x[i] * side for i in range(3)]
        dd = [e[i] - S[i] for i in range(3)]
        k = math.sqrt(sum(v * v for v in dd))
        E = [S[i] + dd[i] / k * lu for i in range(3)]
        dn = [dd[i] / k for i in range(3)]
        # Unterarm: um ZC_ELB gegen die Verlängerung des Oberarms, um dessen Achse so gedreht, dass die Griffmitte
        # 3,5 cm neben der Mitte liegt (Hände ineinander)
        b = math.radians(ZC_ELB)

        def hand(fw):
            m = [O[i] + n[i] * fw for i in range(3)]
            w = [m[i] - E[i] for i in range(3)]
            w = [w[i] - sum(w[j] * dn[j] for j in range(3)) * dn[i] for i in range(3)]
            nw = math.sqrt(sum(v * v for v in w))
            return [E[i] + (dn[i] * math.cos(b) + w[i] / nw * math.sin(b)) * lf for i in range(3)]

        def off(fw):
            return sx * sum((hand(fw)[i] - O[i]) * x[i] for i in range(3)) - 0.035
        lo, hi = -0.10, 0.40
        for _ in range(30):
            mid = (lo + hi) / 2
            lo, hi = (lo, mid) if off(mid) > 0 else (mid, hi)
        H = hand((lo + hi) / 2)
        p = OL['arm_exact'](p, sd, H, [E[i] - (S[i] + H[i]) / 2 for i in range(3)])
        f = fk(p, ROOT0)
    pts = []
    for sd in 'LR':
        S, E = f['upperarm' + sd][0], f['forearm' + sd][0]
        H = f['hand' + sd][0]
        a = [S[i] - E[i] for i in range(3)]
        b = [H[i] - E[i] for i in range(3)]
        na, nb = math.sqrt(sum(v * v for v in a)), math.sqrt(sum(v * v for v in b))
        m = [a[i] / na + b[i] / nb for i in range(3)]
        nm = math.sqrt(sum(v * v for v in m))
        pts.append([E[i] + ZC_CREASE * m[i] / nm for i in range(3)])
    return dict(p, BBx=0.0, BBy=(pts[0][1] + pts[1][1]) / 2, BBz=(pts[0][2] + pts[1][2]) / 2)


def zc_body(knee, lean, hy):
    return zc_arms(sq_body(knee, lean, hy, x=0.20, out=15.0))


zc_body = _memo(zc_body)


def zc_pose(knee, lean):
    def f(h):
        return zc_body(knee, lean, h)
    h0, h1 = 0.0, 0.10
    e0, e1 = f(h0)['BBy'] - SQ_Y, f(h1)['BBy'] - SQ_Y
    for _ in range(8):
        if abs(e1) < 1e-4 or e1 == e0:
            break
        h0, h1, e0 = h1, round(h1 - e1 * (h1 - h0) / (e1 - e0), 6), e1
        e1 = f(h1)['BBy'] - SQ_Y
    return f(h1)


def zc_poses():
    def at(s):
        return zc_pose(*[round(ZC_TOP[i] + (ZC_LOW[i] - ZC_TOP[i]) * s, 4) for i in range(2)])
    keys = [(0, 'O', at(0.0))]
    for f in (8, 16, 24, 32, 40):
        keys.append((f, 'D%d' % f, at(0.5 - 0.5 * math.cos(math.pi * f / 48))))
    keys.append((48, 'U', at(1.0)))
    keys.append((53, 'U2', at(1.0)))
    for f in (60, 67, 74, 81):
        keys.append((f, 'A%d' % f, at(0.5 + 0.5 * math.cos(math.pi * (f - 53) / 33))))
    keys.append((86, 'O2', at(0.0)))
    return timed(keys, 96)


_ZC, _ZC_KEYS = zc_poses()
mv('ex-zercher-squats', _ZC,
   ('Langhantel 2 × 20 kg in beiden Ellenbeugen über der Fußmitte (120 cm), Ellbogen 135° gebeugt und 28 cm '
    'auseinander, Oberarme 20° vor, Hände ineinander vor dem oberen Brustbein; Fersen 40 cm, Fußspitzen 15° außen; '
    'Rumpf senkrecht; Power Rack (Haken 100 cm) hinter der Figur.',
    {'D24': 'Absenken: Knie vor, Becken zurück, der Rumpf neigt sich leicht; die Arme bleiben fest.',
     'U': 'Unten: Knie 120°, Rumpf 20° vor, Hüftgelenk 48 cm; Ellbogen zwischen den Knien; Stange 69 cm über der '
          'Fußmitte.',
     'A67': 'Aufrichten, die Stange steigt senkrecht.'},
    'Arme und Hände, Stange in der Ellenbeuge.',
    'Rücken rundet nach vorn; Stange rutscht zu den Händen.'),
   seq_of(_ZC_KEYS),
   {'cam': [-2.4, -3.0, 0.90], 'target': [0.0, 0.0, 0.85], 'lens': 32},
   props=_GR.langhantel('BB', scheibe=SQ_PLATE, innen=0.69) + _GR.rack(0.0, 0.60, haken=1.00, ablage=0.70),
   soll={'U': {'knieR': (120, 2), 'rumpf': (20, 2), 'ellbogenR': (135, 3)}, 'O': {'knieR': (3, 2)}})
