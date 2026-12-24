"""Neubau nach den Bewegungsabläufen (Epic #1861), Muster hinge (Hüftbeuge, ab #2488). Helfer anderer Ablauf-Module
kommen über _load (nur Funktionen und Konstanten, ohne deren Posen zu rechnen)."""
import math

import geraete as G
from ablauf_lib import ROOT0, dir_to, joint


def _load(module):
    """Nur Importe, Funktionen und Konstanten (Großbuchstaben) eines Ablauf-Moduls ausführen; Konstanten, die auf
    berechnete Posen verweisen, fallen weg."""
    import ast
    import os
    from ablauf_lib import HELFER              # jedes Modul nur einmal laden, auch verschachtelt
    if module in HELFER:
        return HELFER[module]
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
    HELFER[module] = ns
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


# ---------- Kettlebell-Swing (beidhändig) ----------
# Kettlebell 16 kg frei als Requisite (Kugel KBR Ø 21 cm, Henkelenden KHA/KHB, Kugelmitte KS_DROP unter der Griffmitte).
# Stand über ablauf_olympic.st_body (Sprunggelenke KS_X neben der Mitte, Fußspitzen 10° außen). Beide Arme gestreckt,
# Griffe KS_GX neben der Mitte (kb_hang_arm, phi vor der Senkrechten); im Schwung liegt die Kugel in Verlängerung der
# Arme (Fliehkraft).
KS_X, KS_OUT = 0.225, 10.0
KS_GX = 0.045
KS_R, KS_DROP = 0.105, 0.21


def ks_body(knee, lean, hy=None):
    return OL['st_body'](knee, lean, KS_X, KS_OUT, hy)


def ks_grips(p):
    from ablauf_carry import _grip
    return _grip(p, 'L'), _grip(p, 'R')


def ks_set(p, c, h):
    """Kugelmitte c, Henkelmitte h; Henkel quer (Achse der beiden Griffe)."""
    gl, gr = ks_grips(p)
    ax = [gl[i] - gr[i] for i in range(3)]
    n = math.sqrt(sum(v * v for v in ax)) or 1.0
    ax = [v / n for v in ax]
    return dict(p, KBRx=c[0], KBRy=c[1], KBRz=c[2],
                KHAx=h[0] - 0.075 * ax[0], KHAy=h[1] - 0.075 * ax[1], KHAz=h[2] - 0.075 * ax[2],
                KHBx=h[0] + 0.075 * ax[0], KHBy=h[1] + 0.075 * ax[1], KHBz=h[2] + 0.075 * ax[2])


def ks_swing(p, phi):
    """Beide Arme gestreckt phi° vor der Senkrechten; Kugel in Verlängerung der Arme."""
    for sd in 'LR':
        p = OL['kb_hang_arm'](p, sd, phi, KS_GX)
    gl, gr = ks_grips(p)
    g = [(gl[i] + gr[i]) / 2 for i in range(3)]
    S = [(joint(p, 'upperarmL')[i] + joint(p, 'upperarmR')[i]) / 2 for i in range(3)]
    d = [g[i] - S[i] for i in range(3)]
    n = math.sqrt(sum(v * v for v in d))
    return ks_set(p, [g[i] + KS_DROP * d[i] / n for i in range(3)], g)


def ks_props(color=None):
    color = color or OL['KB_YELLOW']
    return [{'t': 'ball', 'r': KS_R, 'pt': 'KBR', 'color': color},
            G.rohr('p:KHA', 'p:KHB', 0.0165, '#2A2E37'), G.rohr('p:KHA', 'p:KBR', 0.0165, '#2A2E37'),
            G.rohr('p:KHB', 'p:KBR', 0.0165, '#2A2E37')]


def ks_floor(knee, lean, c, tilt):
    """Kugel am Boden bei c, Henkel tilt° zum Körper gekippt; beide Hände am Henkel."""
    from ablauf_carry import arm_exact
    p = ks_body(knee, lean)
    t = math.radians(tilt)
    h = [c[0], c[1] + KS_DROP * math.sin(t), c[2] + KS_DROP * math.cos(t)]
    for sd, sx in (('L', 1), ('R', -1)):
        p = arm_exact(p, sd, [h[0] + sx * KS_GX, h[1], h[2]], [sx * 0.6, 0.3, 0.0])
    return ks_set(p, c, h)


def ks_floor_knee(lean, c, tilt):
    """Kniewinkel, mit dem die gestreckten Arme den Henkel am Boden erreichen."""
    from ablauf_carry import _arm_len
    t = math.radians(tilt)
    h = [c[0] - KS_GX, c[1] + KS_DROP * math.sin(t), c[2] + KS_DROP * math.cos(t)]
    return _bis(lambda k: math.dist(joint(ks_body(k, lean), 'upperarmR'), h) - (_arm_len('R') - 0.002), 30.0, 120.0)


# ---------- #2488 Kettlebell Swing beidhändig ----------
# Ansetzen: Kugel 25 cm vor den Zehen am Boden (Zehen 17 cm vor den Sprunggelenken), Rumpf 60° vor, Henkel 30° zum
# Körper gekippt; mit gestreckten Armen braucht das Knie KS2_SK. Hike zwischen die Beine, dann zwei Schwünge (Rückschwung
# Rumpf 70°/Knie 25°/Becken 35 cm zurück, Hüftstoß, oben aufrecht mit Armen 85° vor), zuletzt zurück auf den Boden.
KS2_C = (0.0, -0.42, KS_R)
KS2_SK = 85.99                                 # ks_floor_knee(60, KS2_C, 30)


def ks2_poses(S=None):
    S = S or ks_floor(KS2_SK, 60.0, KS2_C, 30.0)
    H = ks_swing(ks_body(50.0, 64.0, 0.27), -5.0)
    B = ks_swing(ks_body(25.0, 70.0, 0.35), -35.0)
    C = ks_swing(ks_body(18.0, 45.0, 0.22), -12.0)
    D = ks_swing(ks_body(8.0, 15.0, 0.08), 12.0)
    U = ks_swing(ks_body(3.0, 2.0, 0.02), 45.0)
    T = ks_swing(ks_body(2.0, 0.0, 0.0), 85.0)
    V = ks_swing(ks_body(2.0, 0.0, 0.0), 50.0)
    F = ks_swing(ks_body(3.0, 3.0, 0.02), 15.0)
    Gp = ks_swing(ks_body(15.0, 40.0, 0.20), -12.0)
    rep = [('C', C), ('D', D), ('U', U), ('T', T), ('V', V), ('F', F), ('G', Gp)]
    keys = [(0, 'S', S), (10, 'H', H), (19, 'B', B)]
    for r, f0 in ((1, 19), (2, 57)):
        for (n, p), df in zip(rep, (4, 7, 10, 14, 20, 26, 32)):
            keys.append((f0 + df, n + str(r), p))
        keys.append((f0 + 38, 'B' + str(r + 1), B))
    keys.append((105, 'H2', H))
    return timed(keys, 114)


_KS2, _KS2_KEYS = ks2_poses()
mv('ex-2-handed-kettlebell-swing', _KS2,
   ('Fersen 45 cm, Fußspitzen 10° außen; Kettlebell 16 kg 25 cm vor den Zehen am Boden. Hüftbeuge, Rumpf 60° vor, '
    'beide Hände am Henkel, Arme gestreckt, Kettlebell zum Körper gekippt.',
    {'H': 'Ansetzen: die Kettlebell kippt zum Körper und schwingt zwischen die Beine zurück.',
     'B': 'Rückschwung: Rumpf 70° vor, Knie 25°, Becken 35 cm zurück; Unterarme an den Oberschenkelinnenseiten.',
     'D1': 'Hüftstoß: Hüfte und Knie strecken explosiv, die Arme bleiben gestreckt und locker.',
     'T1': 'Oben: Körper aufrecht, Arme 85° vor, Kettlebell auf Schulterhöhe (136 cm), Boden nach vorn.',
     'F1': 'Die Kettlebell fällt; erst wenn die Unterarme die Hüfte erreichen, beugt die Hüfte.',
     'H2': 'Nach dem Satz zurück auf den Boden vor die Füße.'},
    'Arme gestreckt, Rücken gerade, Fersen am Boden.',
    'Hocke statt Hüftbeuge; Arme heben die Kettlebell; Hohlkreuz oben.'),
   seq_of(_KS2_KEYS),
   {'cam': [-4.0, -0.6, 1.00], 'target': [0.0, -0.20, 0.85], 'lens': 32},
   props=ks_props(), ground='none',
   soll={'S': {'rumpf': (60, 3)}, 'B': {'rumpf': (70, 4), 'knieR': (25, 3)}, 'T1': {'knieR': (2, 3)}})


# ---------- #2489 Arabeske ----------
# Stand auf dem linken Bein (Sprunggelenk unter dem linken Hüftgelenk, Knie 5° über die Beckenhöhe gesucht). Rumpf
# kippt um das Standbein 0 → 85° vor, das rechte Bein bleibt gestreckt in der Rumpflinie (Kopf bis Ferse eine Linie),
# das Becken weicht AR_BACK zurück. Arme seitlich in Schulterhöhe ausgebreitet (quer zur Rumpfachse).
AR_BACK = 0.10
AR_LEAN = 81.3                                 # gemessen Rumpf 85°
AR_ANK = (0.085, 0.0, 0.088)


def ar_build(lean, hz, back):
    from ablauf_lib import ankle_to, body
    p = body((0.0, back, hz), lean, head=lean)
    p = ankle_to(p, 'L', list(AR_ANK), pole=(0.0, -1.0, 0.0))
    a = math.radians(lean)
    d = [-0.02 * math.cos(a), math.sin(a), -math.cos(a)]
    for b in ('thigh', 'shin', 'foot'):              # gestreckt, Fuß in der Linie (am Anfang hebt feet_on_floor ihn)
        p[b + 'R'] = dir_to(b + 'R', d)
    for sd, sx in (('L', 1), ('R', -1)):
        for b in ('upperarm', 'forearm', 'hand'):
            p[b + sd] = dir_to(b + sd, [sx * 1.0, 0.0, 0.0])
    return p


def ar_pose(e):
    import messung
    e = round(e, 4)
    lean, back = AR_LEAN * e, AR_BACK * e
    hz = _bis(lambda z: messung.winkel(ar_build(lean, z, back), ROOT0)[0]['knieL'] - 5.0, 0.80, 0.97)
    return ar_build(lean, hz, back)


_AR, _AR_KEYS = _updown(ar_pose, 48, 24, 48)
mv('ex-arabesque', _AR,
   ('Stand auf dem linken Bein, Knie 5°; der rechte Fuß tippt neben dem linken; Arme seitlich in Schulterhöhe.',
    {'U20': 'Der Rumpf kippt nach vorn, das rechte Bein hebt gestreckt nach hinten.',
     'O': 'Rumpf 85° vor, rechtes Bein waagrecht nach hinten: Kopf bis Ferse eine Linie; Arme ausgebreitet; halten.',
     'D92': 'Das linke Gesäß zieht zurück in den Stand.'},
    'Standbein (Knie 5°), Becken waagrecht, Arme ausgebreitet.',
    'Rundrücken; Becken dreht auf.'),
   seq_of(_AR_KEYS),
   {'cam': [-3.6, -1.6, 1.10], 'target': [0.0, 0.05, 0.95], 'lens': 32},
   ground='none',
   soll={'A': {'knieL': (5, 2)}, 'O': {'knieL': (5, 2), 'rumpf': (85, 3), 'knieR': (0, 3)}})


# ---------- #2490 Stein-Trainer ----------
# Senkrechter Ladepin 40 cm (Ø 5 cm) mit zwei 20-kg-Scheiben (Ø 45 cm, je 5 cm) übereinander; Pose-Punkt ST = Mitte des
# Scheibenpakets, der Pin reicht 25 cm darunter und 15 cm darüber. Ablauf wie die Atlas-Steine #1997
# (ablauf_carry.figure/stone_hands): Arme umschlingen die Scheiben am Rand, über die Knie, Schoß (Pin zwischen den
# Oberschenkeln), an die Brust, zurück.
ST_FX = 0.30
ST_RIM = 0.235


def st_props():
    pt = lambda dz: {'at': 'p:ST', 'off': [0.0, 0.0, dz]}
    return [G.rohr(pt(-0.25), pt(0.15), 0.025, G.METALL, 0.8), G.rohr(pt(-0.05), pt(0.05), 0.225, G.SCHWARZ),
            G.rohr(pt(-0.002), pt(0.002), 0.226, '#3A3D44')]


def st_hold(hip, lean, back, c, normals, hand, pole, heel=0.0):
    from ablauf_carry import figure, stone, stone_hands
    p = figure(hip, lean, back, {'L': (ST_FX, 0.0), 'R': (-ST_FX, 0.0)}, heel=heel)
    return stone(stone_hands(p, c, normals, hand, pole, r=ST_RIM), 'ST', c)


def st_poses():
    A = st_hold((0.0, -0.34, 0.50), 45, 64, [0.0, -0.05, 0.25], (0.8, -0.4, -0.3), (-0.45, 0.0, -0.9), (1.0, 0.6, 0.6))
    B = st_hold((0.0, -0.24, 0.76), 45, 62, [0.0, -0.30, 0.55], (0.8, -0.4, -0.3), (-0.45, 0.0, -0.9), (1.0, 0.6, 0.4))
    lap = ((0.0, -0.198, 0.546), 20, 30, [0.0, -0.18, 0.70])
    C1 = st_hold(*lap, (1.0, 0.1, 0.5), None, (1.0, 0.2, 0.6))
    C = st_hold(*lap, (0.45, -0.85, 0.1), (0.0, -0.3, -1.0), (1.0, 0.0, 1.0))
    D = st_hold((0.0, 0.0, 0.93), 0, 0, [0.0, -0.36, 1.20], (1.0, -0.15, -0.25), (0.0, -0.5, -1.0), (1.0, 0.3, -0.4))
    keys = [(0, 'A', A), (29, 'B', B), (40, 'C1', C1), (48, 'C', C), (77, 'D', D), (98, 'C2', C), (108, 'B2', B)]
    return timed(keys, 120)


_ST, _ST_KEYS = st_poses()
mv('ex-atlas-stone-trainer', _ST,
   ('Füße links und rechts des Stein-Trainers (Ladepin mit zwei 20-kg-Scheiben), Fersen 60 cm; tief gebeugt, Rumpf '
    '60° vor, beide Arme umschlingen die Scheiben, Hände unten an der Rückseite.',
    {'B': 'Über die Knie: die Hüfte streckt teilweise, das Gerät steigt auf 55 cm.',
     'C1': 'Schoß: zurücksetzen (Hüftgelenk 55 cm), das Gerät liegt auf den Oberschenkeln, die Arme fassen oben nach.',
     'D': 'Hochstrecken: Hüfte und Knie strecken, das Gerät an der Brust (120 cm).',
     'C2': 'Zurück auf den Schoß, dann auf den Boden.'},
    'Gerät nah am Körper, Füße.',
    'Mit gestrecktem Rundrücken ziehen; Gerät vom Körper weg.'),
   seq_of(_ST_KEYS),
   {'cam': [-3.2, -2.4, 1.20], 'target': [0.0, -0.15, 0.75], 'lens': 32},
   props=st_props(), ground='none',
   soll={'A': {'rumpf': (60, 4)}, 'D': {'knieR': (2, 3)}})


# ---------- Kreuzheben (Langhantel vom Boden) ----------
# Baukasten aus ablauf_olympic: lb_pull (Stange an den gestreckten Armen über der Fußmitte LB_Y, liegt an Schienbeinen
# und Oberschenkeln an). Sprunggelenke DL_X neben der Mitte (Fersen 30 cm). Start mit Rumpf 55°: Stange 22,5 cm
# erst mit Knie 90° und Becken 34 cm hinter den Sprunggelenken (DL_START). Über die Knie mit gleichem Rumpf (DL_KNEE),
# Stand (DL_TOP); Senken: Hüfte zuerst zurück bis über die Knie, dann die Knie beugen.
DL_X = 0.15
DL_START = (90.0, 55.0, 0.34, 0.0)
DL_KNEE = (25.0, 55.0, 0.311, 0.0)
DL_TOP = (2.0, 0.0, 0.0, 0.0)


def dl_pull(v, gx, mixed=False, x=DL_X, out=10.0):
    from ablauf_carry import twist_arms
    p = OL['lb_pull'](v[0], v[1], v[2], gx=gx, x=x, heel=v[3], out=out)
    return twist_arms(p, -150.0, 'L') if mixed else p


def dl_path(f0, f1, a, b, gx, name, step=3, mixed=False, **kw):
    out = []
    for f in range(f0, f1, step):
        t = (f - f0) / (f1 - f0)
        out.append((f, '%s%d' % (name, f), dl_pull([a[i] + (b[i] - a[i]) * t for i in range(4)], gx, mixed, **kw)))
    return out


def dl_cycle(gx, mixed=False, t_lift=24, t_up=19, t_hold=10, t_down1=22, t_down2=31, start=None, **kw):
    """Ein Kreuzheben: [(Bild, Name, Pose)], Gesamtlänge. kw: Stand (x, out) für dl_pull."""
    st = start or DL_START
    f1 = t_lift
    f2 = f1 + t_up
    f3 = f2 + t_hold
    f4 = f3 + t_down1
    f5 = f4 + t_down2
    keys = dl_path(0, f1, st, DL_KNEE, gx, 'A', mixed=mixed, **kw) + dl_path(f1, f2, DL_KNEE, DL_TOP, gx, 'B',
                                                                            mixed=mixed, **kw)
    keys += [(f2, 'T', dl_pull(DL_TOP, gx, mixed, **kw))]
    keys += dl_path(f3, f4, DL_TOP, DL_KNEE, gx, 'C', mixed=mixed, **kw) + dl_path(f4, f5, DL_KNEE, st, gx, 'D',
                                                                                   mixed=mixed, **kw)
    return keys, f5


def axle(pt='BB', color='#2456B8'):
    """Dicke Stange (Axle) Ø 50 mm, 210 cm, durchgehend gleich dick; zwei 20-kg-Bumper Ø 45 cm, 6,5 cm, mit Klemmen."""
    rel = lambda a: {'at': 'p:' + pt, 'off': [a, 0.0, 0.0]}
    out = [G.rohr(rel(-1.05), rel(1.05), 0.025, G.METALL, 0.8)]
    for sg in (-1, 1):
        out.append({'t': 'line', 'from': rel(sg * 0.80), 'to': rel(sg * 0.865), 'r': 0.225, 'color': color})
        out.append(G.rohr(rel(sg * 0.865), rel(sg * 0.90), 0.04, '#3A3D44'))
    return out


# ---------- #2491 Kreuzheben mit dicker Stange ----------
_AX_K, _AX_END = dl_cycle(0.25, mixed=True)
_AX, _AX_KEYS = timed(_AX_K, _AX_END)
mv('ex-axle-deadlift', _AX,
   ('Dicke Stange (Ø 50 mm) mit zwei 20-kg-Bumpern, 22,5 cm hoch über der Fußmitte; Fersen 30 cm; Kreuzgriff, Hände '
    '50 cm auseinander; Rumpf 55° vor, Knie 90°, Arme gestreckt.',
    {'A12': 'Abheben: Knie strecken, der Rumpfwinkel bleibt, die Stange gleitet an den Schienbeinen bis über die Knie.',
     'B24': 'Hüfte schiebt vor, der Rumpf richtet sich auf, die Stange gleitet an den Oberschenkeln hoch.',
     'T': 'Oben: aufrecht, Hüfte und Knie gestreckt; Schulterblätter zurück.',
     'C53': 'Absenken: Hüfte zuerst zurück, unter den Knien beugen die Knie.'},
    'Rücken gerade, Arme gestreckt, Stange nah am Körper.',
    'Rundrücken; mit den Armen ziehen; Zurücklehnen oben.'),
   seq_of(_AX_KEYS),
   {'cam': [-3.4, -2.6, 0.90], 'target': [0.0, -0.05, 0.70], 'lens': 30},
   props=axle(), ground='none',
   soll={'A0': {'rumpf': (55, 2), 'knieR': (90, 2)}, 'T': {'knieR': (2, 2)}})


# ---------- #2492 Brücke (Rad) ----------
# Gebaut wie ein Stand mit nach hinten gebogenem Rumpf: Becken (root) BR_ROOT, Lende bis Brust b, Kopf hd (Grad vor der
# Senkrechten, negativ = nach hinten), Gesicht nach oben. Füße und Hände liegen fest am Boden (Sprunggelenke BR_ANK,
# Hände HL/HR flach, Finger zu den Füßen); Knie über ankle_to, Arme über hand_to.
def br_build(hip, root, back, head, ank, hands, arms=True):
    from ablauf_lib import ankle_to, body, hand_to
    p = body(hip, root, back=back, head=head)
    for sd, sx in (('L', 1), ('R', -1)):
        p = ankle_to(p, sd, [sx * ank[0], ank[1], ank[2]], pole=(0.0, -1.0, 0.6))
        if arms:
            p = hand_to(p, sd, [sx * hands[0], hands[1], hands[2]], [sx * 0.4, 1.0, 0.3], hand=[0.0, -1.0, -0.02])
    return p


BR_ROOT = -78.5                                # Rad: Schultergelenke über den Händen auf Armlänge (58 cm)
BR_ANK = (0.15, -0.434, 0.088)                 # Knie 45° im Rad
BR_HANDS = (0.16, 0.469, 0.05)


def br_poses():
    a, b = BR_ANK, BR_HANDS
    A = br_build((0.0, -0.20, 0.10), -90.0, -90.0, -90.0, a, b)                       # Rückenlage, Hände an den Ohren
    H = br_build((0.0, -0.16, 0.28), -112.0, -112.0, -90.0, a, b)                     # Hüfte hoch, Becken 28
    K = br_build((0.0, -0.08, 0.55), -100.0, -135.0, -160.0, a, b)                    # Scheitel am Boden
    Mk = br_build((0.0, -0.04, 0.66), -90.0, -137.0, -165.0, a, b)
    W = br_build((0.0, 0.0, 0.75), BR_ROOT, BR_ROOT - 60.0, BR_ROOT - 90.0, a, b)    # Rad
    keys = [(0, 'A', A), (24, 'H', H), (38, 'K', K), (55, 'M', Mk), (72, 'W', W), (96, 'W2', W), (108, 'M2', Mk),
            (118, 'K2', K), (131, 'H2', H)]
    return timed(keys, 144)


_BR, _BR_KEYS = br_poses()
mv('ex-back-bridge', _BR,
   ('Rückenlage auf der Matte, Fersen 20 cm vor dem Gesäß, 30 cm auseinander; Hände neben den Ohren flach, Finger zu '
    'den Schultern, Ellbogen zeigen nach oben.',
    {'H': 'Hüfte hoch: Becken 28 cm.',
     'K': 'Die Hände drücken, der Scheitel setzt kurz ab.',
     'W': 'Arme und Knie strecken (Knie 45°): Becken 75 cm, Brustkorb im Bogen, Schultern über den Händen; halten.',
     'M2': 'Ablegen: Arme beugen, Kopf, Schultern und Rücken Wirbel für Wirbel ab.'},
    'Hände und Füße am Boden.',
    'Knie fallen nach außen; Gewicht nur auf dem Kopf.'),
   seq_of(_BR_KEYS),
   {'cam': [-3.0, -1.2, 1.20], 'target': [0.0, 0.05, 0.45], 'lens': 32},
   props=[G.matte((0.0, 0.0), 'y')], ground='none',
   soll={'W': {'knieR': (45, 2)}})


# ---------- #2493 Rückenstrecker-Maschine (sitzend) ----------
# Sitz 45 cm, Hüftgelenk (0, 0, 53) über dem Sitz; Gurt über den Oberschenkeln; Füße auf der Stütze (Knie 90°). Der
# Rumpf schwenkt um die Hüfte 30° vor → 15° zurück, das Rückenpolster (Rolle an den Schulterblättern, Punkte PBL/PBR)
# hängt an zwei Hebeln um die Achse BM_AXIS in Hüfthöhe; der Stapel (Punkt STK) hebt sich um BM_LIFT je 45°.
BM_HIP = (0.0, 0.53)
BM_AXIS = (0.0, 0.53)
BM_LIFT = 0.22


def bm_pose(e):
    from ablauf_lib import ankle_to, body
    from lib import chest_frame
    e = round(e, 4)
    lean = 30.0 - 45.0 * e
    p = body((0.0, BM_HIP[0], BM_HIP[1]), lean, head=lean)
    for sd, sx in (('L', 1), ('R', -1)):
        p = ankle_to(p, sd, [sx * 0.11, BM_HIP[0] - 0.47, 0.15], (sx * 0.1, -1.0, 0.0))
    p = CF['bf_arms'](p, 0.0)
    O, u, n, x = chest_frame(p, ROOT0)
    c = [O[i] - 0.13 * n[i] + 0.04 * u[i] for i in range(3)]       # Rolle hinter den Schulterblättern
    for sd, sx in (('L', 1), ('R', -1)):
        p.update({'PB%s%s' % (sd, a): c[i] + (sx * 0.30 if i == 0 else 0.0) for i, a in enumerate('xyz')})
    return dict(p, STKx=0.0, STKy=0.86, STKz=0.08 + 14 * 0.026 + 0.156 + BM_LIFT * e)


def bm_props():
    ay, az = BM_AXIS
    y1 = BM_HIP[0] + 0.12                      # Hinterkante Sitz
    y0 = y1 - 0.40
    out = [G.quader(-0.20, 0.20, y0, y1, 0.38, 0.45, G.POLSTER),                       # Sitz
           G.quader(-0.04, 0.04, y0 + 0.10, y1 - 0.05, 0.05, 0.38, G.SCHWARZ),
           G.quader(-0.40, 0.40, -0.80, 1.00, 0.0, 0.05, G.SCHWARZ),                   # Rahmen am Boden
           G.quader(-0.20, 0.20, -0.62, -0.30, 0.05, 0.07, G.SCHWARZ),                 # Fußstütze
           G.rohr([0.0, -0.46, 0.07], [0.0, y0 + 0.05, 0.25], 0.025, G.SCHWARZ, 0.3)]
    gy, gz = BM_HIP[0] - 0.20, 0.65                                                     # Gurt über den Oberschenkeln
    out.append(G.quader(-0.21, 0.21, gy - 0.035, gy + 0.035, gz - 0.008, gz, '#1C1F26'))
    for sx in (-1, 1):
        out.append(G.quader(sx * 0.21 - 0.008, sx * 0.21, gy - 0.035, gy + 0.035, 0.45, gz, '#1C1F26'))
        out.append(G.quader(sx * 0.30 - 0.03, sx * 0.30 + 0.03, ay - 0.04, ay + 0.04, 0.05, az, G.SCHWARZ))
        out.append(G.rohr([sx * 0.27, ay, az], [sx * 0.34, ay, az], 0.05, G.METALL, 0.8))
    sy = 0.86 + 0.13                                                                    # Säule und Stapel hinten
    out.append(G.quader(-0.20, 0.20, sy - 0.10, sy + 0.15, 0.05, 1.80, '#16181E'))
    for i in range(14):
        z0 = 0.08 + i * 0.026
        out.append(G.quader(-0.12, 0.12, sy - 0.19, sy - 0.07, z0, z0 + 0.025, '#24272F'))
    out.append({'t': 'box', 'loc': [0.0, 0.0, -0.078], 'scale': [0.12, 0.06, 0.078], 'color': '#24272F', 'pt': 'STK'})
    for xx in (-0.06, 0.06):
        out.append(G.rohr([xx, sy - 0.13, 0.05], [xx, sy - 0.13, 1.75], 0.0125, G.METALL, 0.8))
    for sd, sx in (('L', 1), ('R', -1)):
        out.append(G.rohr([sx * 0.30, ay, az], 'p:PB' + sd, 0.022, G.SCHWARZ, 0.3))
    out.append(G.rohr('p:PBL', 'p:PBR', 0.07, G.POLSTER))
    return out


_BM, _BM_KEYS = _updown(bm_pose, 34, 10, 43)
mv('ex-back-extension-machine', _BM,
   ('Sitz an der Rückenstrecker-Maschine, Gurt über den Oberschenkeln, Füße auf der Stütze, Knie 90°; Polster an den '
    'Schulterblättern; Rumpf 30° vorgeneigt, Arme vor der Brust gekreuzt.',
    {'U14': 'Der Rumpf schwenkt um die Hüfte nach hinten, das Polster dreht mit.',
     'O': 'Hinten: Rumpf 15° hinter der Senkrechten; kurz halten.',
     'D62': 'Langsam zurück bis 30° vor.'},
    'Becken und Oberschenkel unter dem Gurt, Füße.',
    'Schwung; Hohlkreuz.'),
   seq_of(_BM_KEYS),
   {'cam': [-3.2, -1.4, 1.20], 'target': [0.0, 0.10, 0.80], 'lens': 32},
   props=bm_props(), ground='none',
   soll={'A': {'rumpf': (30, 3), 'knieR': (90, 5)}, 'O': {'rumpf': (-15, 3)}})


# ---------- #2494 Rückenstrecken an der 45°-Bank ----------
# 45°-Hyperextensionsbank (rueckenstrecker.md): Körper gestreckt in einer Linie 45° gegen den Boden, Sprunggelenke
# 37 cm, Hüftgelenke 97 cm (60 cm vor den Sprunggelenken). Die Beine bleiben in der Linie, die Füße flach auf der
# Fußplatte (senkrecht zum Bein); der Rumpf beugt in der Hüfte 0 → 85° (Rumpf hx_lean = 45 + Beugung vor der
# Senkrechten), Rücken gerade, Arme vor der Brust gekreuzt.
HX_HIP = (0.0, 0.97)
HX_LEG = (0.0, math.sqrt(0.5), -math.sqrt(0.5))           # Hüfte → Sprunggelenk


def hx_pose(flex, arms=True):
    from ablauf_lib import body
    lean = 45.0 + flex
    p = body((0.0, HX_HIP[0], HX_HIP[1]), lean, head=lean)
    for sd, sx in (('L', 1), ('R', -1)):
        p['thigh' + sd] = dir_to('thigh' + sd, [sx * 0.02, HX_LEG[1], HX_LEG[2]])
        p['shin' + sd] = dir_to('shin' + sd, [sx * 0.02, HX_LEG[1], HX_LEG[2]])
        p['foot' + sd] = dir_to('foot' + sd, [0.0, -HX_LEG[1], HX_LEG[2]])
    return CF['bf_arms'](p, 0.0) if arms else p


def hx_props(p):
    """45°-Bank zur Pose p (Ausgangslage): Hüftpolster unter den Oberschenkeln ab 3 cm unter dem Hüftgelenk,
    Fußplatte (Riffelblech als Lamellen) unter den Sohlen, Fersenrollen hinter den Achillessehnen, Gestell und
    Haltegriffe."""
    from lib import fk
    f = fk(p, ROOT0)
    d = HX_LEG
    w = math.sqrt(0.5)
    nrm = (0.0, -w, -w)                                            # Vorderseite der Oberschenkel (vorn unten)
    out = []
    for sx in (-1, 1):
        h = f['thigh' + ('R' if sx < 0 else 'L')][0]
        a = [sx * 0.10, h[1] + 0.03 * d[1] + 0.155 * nrm[1], h[2] + 0.03 * d[2] + 0.155 * nrm[2]]
        b = [a[0], a[1] + 0.30 * d[1], a[2] + 0.30 * d[2]]
        out.append(G.rohr(a, b, 0.075, G.POLSTER))
    an, s0 = f['shinR'][1], f['footR'][1]
    c = [0.0, (an[1] + s0[1]) / 2 - 0.045 * w, (an[2] + s0[2]) / 2 - 0.045 * w]   # Mitte der Fußplatte
    for k in range(6):
        t = -0.15 + k * 0.06
        out.append(G.rohr([-0.225, c[1] + t * w, c[2] + t * w], [0.225, c[1] + t * w, c[2] + t * w], 0.022, '#5A5E66'))
    r = [0.0, an[1] + 0.08 * w + 0.02, an[2] - 0.03]
    out.append(G.rohr([-0.12, r[1], r[2]], [0.12, r[1], r[2]], 0.05, G.POLSTER))     # Fersenrollen
    out.append(G.quader(-0.30, 0.30, -0.70, an[1] + 0.45, 0.0, 0.05, G.SCHWARZ))
    for sx in (-1, 1):
        x = sx * 0.24
        out.append(G.rohr([x, c[1] + 0.12, 0.05], [x, c[1] + 0.05, c[2]], 0.03, G.SCHWARZ))          # Stütze Platte
        out.append(G.rohr([x, c[1] + 0.12, 0.05], [x, -0.35, 0.80], 0.035, G.SCHWARZ))               # Holm
        out.append(G.rohr([x, -0.35, 0.80], [x, -0.35, 0.05], 0.035, G.SCHWARZ))
        out.append(G.rohr([x, -0.35, 0.80], [sx * 0.10, -0.28, 0.80], 0.025, G.SCHWARZ))
        out.append(G.rohr([x, -0.38, 0.80], [sx * 0.32, -0.45, 0.80], 0.025, G.SCHWARZ))
        out.append(G.rohr([sx * 0.32, -0.45, 0.80], [sx * 0.32, -0.45, 1.00], 0.016, '#2A2D33'))     # Haltegriff
    return out


HX_FLEX = 75.0                                 # gemessen Hüfte 85°


def hx_poses():
    at = lambda e: hx_pose(HX_FLEX * round(e, 4))
    keys = [(f, 'A' if f == 0 else 'U%d' % f, at(0.5 - 0.5 * math.cos(math.pi * f / 43))) for f in (0, 9, 18, 27, 35)]
    keys.append((43, 'O', at(1.0)))
    keys += [(f, 'D%d' % f, at(0.5 + 0.5 * math.cos(math.pi * (f - 43) / 34))) for f in (50, 57, 64, 71)]
    keys.append((77, 'T', at(0.0)))
    return timed(keys, 87)


_HX, _HX_KEYS = hx_poses()
mv('ex-backext', _HX,
   ('An der 45°-Hyperextensionsbank: Körper gestreckt in einer Linie 45° zum Boden, Hüfte an der Polsterkante, Füße '
    'auf der Fußplatte unter den Fersenrollen; Arme vor der Brust verschränkt.',
    {'U18': 'Die Hüfte beugt, der Rücken bleibt gerade.',
     'O': 'Unten: Hüfte 85° gebeugt, der Kopf 46 cm über dem Boden.',
     'D57': 'Zurück in die Linie.',
     'T': 'Oben kurz halten.'},
    'Beine, Rücken gerade.',
    'Rundrücken; Überstrecken oben.'),
   seq_of(_HX_KEYS),
   {'cam': [-3.2, -1.0, 1.10], 'target': [0.0, -0.10, 0.80], 'lens': 32},
   props=hx_props(_HX['A']), ground='none',
   soll={'A': {'rumpf': (45, 2), 'huefteR': (0, 3)}, 'O': {'huefteR': (85, 3)}})


# ---------- #2495 Good Morning mit Band ----------
# Loop-Band um den Pfosten eines Power Racks (40 cm hoch, 100 cm hinter der Figur), läuft zwischen den Beinen nach vorn
# hoch zu den Händen vor den Schultern und um den Nacken (Pose-Punkte NK, SL/SR, HL/HR, CR zwischen den Beinen).
# Stand Fersen 45 cm, Knie 10°; Hüftbeuge: Gesäß 30 cm zurück, Rumpf 0 → 90° vor.
GB_POST = (0.0, 1.0, 0.40)
GB_LEAN = 85.5                                  # gemessen Rumpf 90°


def gb_pose(e):
    return gb_body(GB_LEAN * round(e, 4), 0.30 * round(e, 4))


def gb_body(lean, hy, hand=(0.10, -0.07, 0.06), feet=False, gx=KS_X):
    """Stand Knie 10°, Rumpf lean vor, Gesäß hy zurück; Band um den Nacken, Hände halten es vor (hand: vor, unter,
    innen) den Schultern. Bandpunkte NK, SL/SR, HL/HR und CR (zwischen den Beinen) bzw. FL/FR (unter den Füßen)."""
    from ablauf_carry import arm_exact
    from lib import chest_frame, fk
    p = OL['st_body'](10.0, round(lean, 3), gx, KS_OUT, round(hy, 4))
    O, u, n, x = chest_frame(p, ROOT0)
    for sd, sx in (('L', 1), ('R', -1)):
        S = joint(p, 'upperarm' + sd)
        t = [S[i] + hand[0] * n[i] + hand[1] * u[i] - sx * hand[2] * x[i] for i in range(3)]
        p = arm_exact(p, sd, t, [sx * 0.4 * x[i] - u[i] + 0.5 * n[i] for i in range(3)])
    f = fk(p, ROOT0)
    S = {sd: f['upperarm' + sd][0] for sd in 'LR'}
    m = [(S['L'][i] + S['R'][i]) / 2 for i in range(3)]
    pts = {'NK': [m[i] - 0.07 * n[i] + 0.09 * u[i] for i in range(3)]}
    for sd in 'LR':
        pts['S' + sd] = [S[sd][i] + 0.07 * u[i] - 0.01 * n[i] for i in range(3)]
        h0, h1 = f['hand' + sd]
        pts['H' + sd] = [h0[i] + 0.45 * (h1[i] - h0[i]) for i in range(3)]
        if feet:
            a, b = f['foot' + sd]
            pts['F' + sd] = [(a[0] + b[0]) / 2, (a[1] + b[1]) / 2, 0.005]
    hc = [(f['thighL'][0][i] + f['thighR'][0][i]) / 2 for i in range(3)]
    pts['CR'] = [0.0, hc[1], hc[2] - 0.22]
    for k, v in pts.items():
        p.update({k + a: v[i] for i, a in enumerate('xyz')})
    return p


def gb_props():
    band = '#2F6FD0'
    out = G.rack(0.6375, GB_POST[1] - 0.0375)
    for a, b in (('NK', 'SL'), ('NK', 'SR'), ('SL', 'HL'), ('SR', 'HR'), ('HL', 'CR'), ('HR', 'CR')):
        out.append(G.rohr('p:' + a, 'p:' + b, 0.010, band))
    out.append(G.rohr('p:CR', list(GB_POST), 0.012, band))
    return out


def gb_poses():
    c = lambda t: 0.5 - 0.5 * math.cos(math.pi * t)
    keys = [(f, 'A' if f == 0 else 'U%d' % f, gb_pose(c(f / 34))) for f in (0, 7, 14, 21, 28)]
    keys.append((34, 'O', gb_pose(1.0)))
    keys += [(f, 'D%d' % f, gb_pose(1 - c((f - 34) / 34))) for f in (41, 48, 55, 62)]
    keys.append((68, 'T', gb_pose(0.0)))
    return timed(keys, 78)


_GB, _GB_KEYS = gb_poses()
mv('ex-band-good-morning-pull-through', _GB,
   ('Stand mit dem Rücken zum Rack, Fersen 45 cm, Knie 10°; das Band läuft vom Pfosten (40 cm) zwischen den Beinen '
    'nach vorn und um den Nacken, die Hände halten es vor den Schultern.',
    {'U14': 'Gesäß nach hinten, der Rumpf neigt sich mit geradem Rücken vor.',
     'O': 'Unten: Rumpf 90° vor, Gesäß 30 cm zurück.',
     'D48': 'Hüfte nach vorn strecken, das Band dehnt sich.',
     'T': 'Oben aufrecht.'},
    'Knie leicht gebeugt, Rücken gerade.',
    'Kniebeuge.'),
   seq_of(_GB_KEYS),
   {'cam': [-3.2, 0.10, 0.95], 'target': [0.0, 0.10, 0.85], 'lens': 32},
   props=gb_props(), ground='floor',
   soll={'A': {'knieR': (10, 3), 'rumpf': (0, 3)}, 'O': {'rumpf': (90, 3), 'knieR': (10, 3)}})


# ---------- #2496 Good Morning mit Band ----------
# Loop-Band unter beiden Füßen, oben hinter dem Nacken, Hände neben den Schultern; Start vorgebeugt Rumpf 80°, Knie
# 10°; Hüfte streckt bis Rumpf 5° vor, oben 0,4 s, zurück.
def bgm_pose(e):
    e = round(e, 4)
    lean = 80.0 + (5.0 - 80.0) * e
    return bgm_body(lean)


def bgm_body(lean):
    return gb_body(lean * 0.95, 0.30 * lean / 90.0, hand=(0.04, -0.02, -0.06), feet=True, gx=0.125)


def bgm_props():
    band = '#C8303A'
    out = []
    for a, b in (('NK', 'SL'), ('NK', 'SR'), ('SL', 'HL'), ('SR', 'HR'), ('HL', 'FL'), ('HR', 'FR')):
        out.append(G.rohr('p:' + a, 'p:' + b, 0.010, band))
    return out


def bgm_poses():
    c = lambda t: 0.5 - 0.5 * math.cos(math.pi * t)
    keys = [(f, 'A' if f == 0 else 'U%d' % f, bgm_pose(c(f / 34))) for f in (0, 7, 14, 21, 28)]
    keys.append((34, 'O', bgm_pose(1.0)))
    keys.append((44, 'O2', bgm_pose(1.0)))
    keys += [(f, 'D%d' % f, bgm_pose(1 - c((f - 44) / 34))) for f in (51, 58, 65, 72)]
    return timed(keys, 78)


_BGM, _BGM_KEYS = bgm_poses()
mv('ex-band-good-morning', _BGM,
   ('Fersen 25 cm auf dem Band, vorgebeugt mit Rumpf 80° vor und Knie 10°; das obere Bandende liegt hinter dem Nacken, '
    'die Hände halten es neben den Schultern.',
    {'U14': 'Die Hüfte streckt, das Band dehnt sich.',
     'O': 'Oben: Rumpf 5° vor.',
     'D58': 'Mit geradem Rücken zurück vorbeugen.'},
    'Füße auf dem Band, Rücken gerade, Knie.',
    'Rundrücken; Kniebeuge.'),
   seq_of(_BGM_KEYS),
   {'cam': [-3.2, 0.10, 0.95], 'target': [0.0, 0.10, 0.85], 'lens': 32},
   props=bgm_props(), ground='floor',
   soll={'A': {'knieR': (10, 3), 'rumpf': (80, 3)}, 'O': {'rumpf': (5, 3), 'knieR': (10, 3)}})


# ---------- #2497 Glute Bridge mit Langhantel ----------
# Rückenlage, Schultergelenke fest 9,5 cm über dem Boden (y = 0, Kopf nach +y); Hüftgelenk gbr_hz hoch, der Rumpf
# zeigt gerade von der Hüfte zu den Schultern. Füße flach (Sprunggelenke GBR_ANK), Knie 90° unten. Stange (Pose-Punkt
# BB) über den Hüftbeugen, 12,5 cm über den Hüftgelenken; Hände 60 cm auseinander.
GBR_SH = 0.150
GBR_HEAD = -70.0                                # Kopf liegt mit dem Hinterkopf auf
GBR_BAR = (-0.02, 0.125)
GBR_PLATE = (0.225, 0.065, '#2456B8')
GBR_FROG_UP = 0.20                              # Knie außen, 16 cm über dem Boden


def gbr_trunk(hz, lean):
    from ablauf_lib import body
    p = body((0.0, 0.0, 0.9), lean, head=GBR_HEAD)
    h, sh = joint(p, 'thighR'), joint(p, 'upperarmR')
    return dict(p, dy=p.get('dy', 0.0) - sh[1], dz=p.get('dz', 0.0) + hz - h[2]), sh[2] - h[2]


def gbr_body(hz, ank_y, arms=True, ax=0.14, frog=False, gx=0.30):
    from ablauf_carry import arm_exact
    from ablauf_lib import ankle_to
    lean = _bis(lambda l: gbr_trunk(hz, l)[1] + hz - GBR_SH, -150.0, -60.0)
    p = gbr_trunk(hz, lean)[0]
    hy = joint(p, 'thighR')[1]
    for sd, sx in (('L', 1), ('R', -1)):
        if frog:                                # Fußsohlen aneinander, Knie nach außen
            p = ankle_to(p, sd, [sx * ax, ank_y, 0.07], pole=(sx * 1.0, -0.2, GBR_FROG_UP), foot=[sx * 0.25, -1.0, -0.25])
        else:
            p = ankle_to(p, sd, [sx * ax, ank_y, 0.088], pole=(sx * 0.1, -1.0, 0.8))
    bar = [0.0, hy + GBR_BAR[0], hz + GBR_BAR[1]]
    if arms == 'floor':                         # Arme gestreckt neben dem Körper, Handflächen unten
        sh = joint(p, 'upperarmR')
        for sd, sx in (('L', 1), ('R', -1)):
            d = [sx * 0.16, -1.0, -(sh[2] - 0.035) / 0.60]
            for b in ('upperarm', 'forearm'):
                p[b + sd] = dir_to(b + sd, d)
            p['hand' + sd] = dir_to('hand' + sd, [sx * 0.12, -1.0, -0.06])
    elif arms:
        for sd, sx in (('L', 1), ('R', -1)):
            p = arm_exact(p, sd, [sx * gx, bar[1], bar[2]], [sx * 0.8, 0.3, 0.5])
    return dict(p, BBx=0.0, BBy=bar[1], BBz=bar[2])


GBR_ANK_Y = -1.1472                             # Knie 90° bei Becken 10 cm (gelöst)


def gbr_pose(e):
    return gbr_body(round(0.10 + 0.18 * e, 4), GBR_ANK_Y)


def gbr_props():
    rel = lambda a: {'at': 'p:BB', 'off': [a, 0.0, 0.0]}
    return ([G.matte((0.0, -0.45), 'y')] + G.langhantel("BB", scheibe=GBR_PLATE)
            + [G.rohr(rel(-0.20), rel(0.20), 0.045, G.SCHWARZ, 0.6)])


_GBR, _GBR_KEYS = _updown(gbr_pose, 24, 10, 43)
mv('ex-barbell-glute-bridge', _GBR,
   ('Rückenlage zwischen den Scheiben, Langhantel mit Polster über den Hüftbeugen (Stangenmitte 22,5 cm); Knie 90°, '
    'Füße flach; die Hände halten die Stange 60 cm auseinander.',
    {'U10': 'Das Becken hebt, die Stange hebt mit.',
     'O': 'Oben: Becken 28 cm, Stange 40 cm; Scheiben 18 cm über dem Boden.',
     'D61': 'Langsam senken, die Scheiben setzen weich auf.'},
    'Schultern, Füße, Stange waagrecht.',
    'Hohlkreuz oben; Abheben der Schultern.'),
   seq_of(_GBR_KEYS),
   {'cam': [-2.3, -1.7, 1.45], 'target': [0.0, -0.50, 0.20], 'lens': 32},
   props=gbr_props(), ground='floor',
   soll={'A': {'knieR': (90, 3)}})


# ---------- #2498 Butt Lift (Brücke) ----------
# Wie die Glute Bridge ohne Last: Arme neben dem Körper, Fersen 40 cm auseinander; 1,0 s hoch, 1,0 s halten, 1,4 s ab.
BL_ANK_Y = GBR_ANK_Y


def blb_pose(e):
    return gbr_body(round(0.10 + 0.18 * e, 4), BL_ANK_Y, arms='floor', ax=0.20)


_BLB, _BLB_KEYS = _updown(blb_pose, 24, 24, 34)
mv('ex-butt-lift-bridge', _BLB,
   ('Rückenlage auf der Matte, Knie 90°, Füße flach, Fersen 40 cm auseinander; Arme neben dem Körper, Handflächen '
    'unten.',
    {'U10': 'Das Becken hebt.',
     'O': 'Oben: Becken 28 cm, Schultern, Hüfte und Knie fast in einer Linie.',
     'O2': 'Eine Sekunde halten.',
     'D62': 'Senken.'},
    'Schultern, Füße.',
    'Hohlkreuz oben.'),
   seq_of(_BLB_KEYS),
   {'cam': [-3.0, -0.65, 0.40], 'target': [0.0, -0.55, 0.20], 'lens': 32},
   props=[G.matte((0.0, -0.45), 'y')], ground='floor',
   soll={'A': {'knieR': (90, 4)}})


# ---------- #2499 Kreuzheben am Doppelkabelzug ----------
# Figur mittig zwischen den Türmen (Rollen 5 cm hoch auf der Linie der Sprunggelenke). Hocke Knie 100°, Rumpf 35° vor,
# Hüftgelenk 55 cm; Arme hängen gestreckt neben den Beinen (Neutralgriff), die Kabel laufen flach nach außen zu den
# Rollen. Aufstehen bis Knie und Hüfte gestreckt.
CX = _load('ablauf_chest_fly')
CD_START = (100.0, 35.0, 0.26)
CD_ROLLE = (0.05, 0.0)


def cd_pose(e):
    from ablauf_carry import _arm_len, arm_exact
    e = round(e, 4)
    k, l, hy = (v * (1.0 - e) for v in CD_START)
    p = OL['st_body'](2.0 + k * 0.98, l, 0.175, 10.0, hy)
    for sd, sx in (('L', 1), ('R', -1)):
        S = joint(p, 'upperarm' + sd)
        L = _arm_len(sd) - 1e-4
        p = arm_exact(p, sd, [S[0] + sx * 0.12, S[1], S[2] - math.sqrt(L * L - 0.12 ** 2)], [sx * 0.2, 1.0, 0.0])
    return p


def cd_poses():
    c = lambda t: 0.5 - 0.5 * math.cos(math.pi * t)
    keys = [(f, 'A' if f == 0 else 'U%d' % f, cd_pose(c(f / 34))) for f in (0, 7, 14, 21, 28)]
    keys.append((34, 'O', cd_pose(1.0)))
    keys.append((44, 'O2', cd_pose(1.0)))
    keys += [(f, 'D%d' % f, cd_pose(1 - c((f - 44) / 43))) for f in (53, 62, 70, 79)]
    return timed(keys, 87)


_CD, _CD_KEYS = cd_poses()
mv('ex-cable-deadlifts', _CD,
   ('Mittig zwischen den Türmen des Doppelkabelzugs, beide Rollen unten; Fersen 35 cm; Hocke mit Knie 100°, Rumpf 35° '
    'vor, Hüftgelenk 55 cm; Arme gestreckt, Einzelgriffe im Neutralgriff neben den Beinen.',
    {'U14': 'Aufstehen: Knie und Hüfte strecken, die Arme hängen an den Seiten.',
     'O': 'Oben: aufrecht, Gewichtsstapel gehoben.',
     'D62': 'Zurück in die Hocke.'},
    'Brust hoch, Arme gestreckt.',
    'Rundrücken; mit den Armen ziehen.'),
   seq_of(_CD_KEYS),
   {'cam': [-0.6, -6.0, 0.80], 'target': [0.0, 0.0, 0.85], 'lens': 30},
   props=CX['cable_props'](_CD['A'], CD_ROLLE[0], CD_ROLLE[1], last=4), ground='none',
   soll={'A': {'knieR': (100, 3), 'rumpf': (35, 3)}, 'O': {'knieR': (2, 3)}})


# ---------- #2500 Glute Kickback am Kabelzug ----------
# Gebaut mit Blick −y, dann tilt gz +90: Blick +x zum Turm (Schiene 60 cm vor dem linken Sprunggelenk, Rolle 5 cm
# hoch). Stand auf dem linken Bein, Knie 10°, Rumpf 20° vor; rechtes Bein gestreckt von 10° vor bis 30° hinter die
# Senkrechte. Hände an den vorderen Säulen des Turms auf 110 cm; Manschette am rechten Sprunggelenk (Pose-Punkt CUF).
GK_LEAN = 20.0
GK_TOWER = 0.60


def gk_body(z, leg):
    from ablauf_lib import ankle_to, body
    p = body((0.0, 0.03, z), GK_LEAN, head=GK_LEAN * 0.4)
    p = ankle_to(p, 'L', [0.09, 0.0, 0.088], pole=(0.1, -1.0, 0.0))
    r = math.radians(leg)
    d = [-0.02, -math.sin(r), -math.cos(r)]
    p['thighR'] = dir_to('thighR', d)
    p['shinR'] = dir_to('shinR', d)
    p['footR'] = dir_to('footR', [0.0, -math.cos(r + math.radians(20)), math.sin(r + math.radians(20)) * 0.3 - 0.2])
    return p


GK_Z = None


def gk_pose(e):
    import messung
    from ablauf_carry import arm_exact
    from lib import fk, tilt
    global GK_Z
    leg = 10.0 - 40.0 * round(e, 4)
    if GK_Z is None:
        GK_Z = round(_bis(lambda z: messung.winkel(gk_body(z, 10.0), ROOT0)[0]['knieL'] - 10.0, 0.80, 0.98), 4)
    p = tilt(gk_body(GK_Z, leg), gz=90.0)
    a = fk(p, ROOT0)['shinL'][1]
    p = dict(p, dx=p.get('dx', 0.0) - a[0], dy=p.get('dy', 0.0) - a[1])
    for sd, sy in (('L', 1), ('R', -1)):
        p = arm_exact(p, sd, [GK_TOWER - 0.02, sy * 0.25, 1.10], [-0.3, sy * 0.8, -0.5])
    k, an = fk(p, ROOT0)['shinR']
    d = [(k[i] - an[i]) / 0.402 for i in range(3)]
    pts = {'CUF': [an[0] + 0.05, an[1], an[2] + 0.02], 'CU0': [an[i] + 0.03 * d[i] for i in range(3)],
           'CU1': [an[i] + 0.11 * d[i] for i in range(3)]}
    for n, v in pts.items():
        p.update({n + c: v[i] for i, c in enumerate('xyz')})
    return p


def gk_poses():
    c = lambda t: 0.5 - 0.5 * math.cos(math.pi * t)
    keys = [(f, 'A' if f == 0 else 'U%d' % f, gk_pose(c(f / 24))) for f in (0, 6, 12, 18)]
    keys.append((24, 'O', gk_pose(1.0)))
    keys.append((34, 'O2', gk_pose(1.0)))
    keys += [(f, 'D%d' % f, gk_pose(1 - c((f - 34) / 33))) for f in (41, 48, 54, 61)]
    return timed(keys, 67)


_GK, _GK_KEYS = gk_poses()
_GK_ROLLE = (GK_TOWER - 0.025, -0.18, 0.05)
mv('ex-cable-glute-kickback', _GK,
   ('Vor dem unteren Kabelzug (Rolle 5 cm), 60 cm vor dem Turm; Manschette um das rechte Sprunggelenk; Stand auf dem '
    'linken Bein, Knie 10°, Rumpf 20° vor; Hände an den Säulen des Turms auf 110 cm; rechtes Bein gestreckt 10° vor '
    'der Senkrechten.',
    {'U12': 'Die rechte Hüfte streckt, das gestreckte Bein schwingt nach hinten.',
     'O': 'Hinten: Bein 30° hinter der Senkrechten, Sprunggelenk 20 cm hoch.',
     'D48': 'Langsam zurück.'},
    'Rumpf, Becken, Standbein.',
    'Hohlkreuz; Schwung.'),
   seq_of(_GK_KEYS),
   {'cam': [-0.2, -3.6, 0.80], 'target': [0.10, 0.0, 0.75], 'lens': 34},
   props=G.mit_seil(G.kabelturm(_GK_ROLLE, 'links', 'p:CUF', last=3),
                    round(math.dist(_GK_ROLLE, (_GK['A']['CUFx'], _GK['A']['CUFy'], _GK['A']['CUFz'])), 4))
   + [G.rohr('p:CU0', 'p:CU1', 0.045, '#202329')],
   ground='none', soll={'A': {'knieL': (10, 2), 'knieR': (0, 3)}, 'O': {'knieL': (10, 2), 'knieR': (0, 3)}})


# ---------- #2501 Pull-Through am Kabelzug ----------
# Gebaut mit Blick −y, dann tilt gz −90: Blick −x, Rücken zum Turm (+x; Schiene 100 cm hinter den Fersen, Rolle 5 cm).
# Fersen 50 cm, Fußspitzen 15° außen. Hüftbeuge bis Rumpf 70°, Knie 25°, Becken 30 cm zurück; Arme gestreckt, die
# Hände (Pose-Punkt PH, Seilenden) zieht das Kabel zwischen den Beinen nach hinten.
PT_END = (25.0, 70.0, 0.30)


def pt_pose(e):
    from ablauf_carry import _arm_len, arm_exact
    from lib import fk, tilt
    e = round(e, 4)
    k, l, hy = 2.0 + (PT_END[0] - 2.0) * e, PT_END[1] * e, PT_END[2] * e
    p = OL['st_body'](k, l, 0.25, 15.0, hy)
    heel_y = joint(p, 'footR')[1]
    for sd, sx in (('L', 1), ('R', -1)):
        S = joint(p, 'upperarm' + sd)
        L = _arm_len(sd) - 1e-4
        q = [sx * 0.04, heel_y + 0.20 * e - 0.10 * (1 - e), 0.40 if e > 0 else 0.0]
        v = [q[i] - S[i] for i in range(3)]
        n = math.sqrt(sum(c * c for c in v))
        t = [S[i] + v[i] / n * min(L, n) for i in range(3)] if e > 0 else [sx * 0.05, S[1] - 0.05, S[2] - math.sqrt(L * L - 0.05 ** 2 - (S[0] - sx * 0.05) ** 2)]
        p = arm_exact(p, sd, t, [sx * 0.6, 1.0, -0.2])
    p = tilt(p, gz=-90.0)
    a = fk(p, ROOT0)['footR'][0]
    p = dict(p, dx=p.get('dx', 0.0) - a[0], dy=p.get('dy', 0.0) - a[1] + 0.25)
    f = fk(p, ROOT0)
    hs = []
    for sd in 'LR':
        h0, h1 = f['hand' + sd]
        hs.append([h0[i] + 0.45 * (h1[i] - h0[i]) for i in range(3)])
    ph = [(hs[0][i] + hs[1][i]) / 2 for i in range(3)]
    p.update({'PH' + c: ph[i] for i, c in enumerate('xyz')})
    p.update({'PL' + c: hs[0][i] for i, c in enumerate('xyz')})
    p.update({'PR' + c: hs[1][i] for i, c in enumerate('xyz')})
    return p


def pt_poses():
    c = lambda t: 0.5 - 0.5 * math.cos(math.pi * t)
    keys = [(f, 'A' if f == 0 else 'U%d' % f, pt_pose(c(f / 34))) for f in (0, 7, 14, 21, 28)]
    keys.append((34, 'O', pt_pose(1.0)))
    keys += [(f, 'D%d' % f, pt_pose(1 - c((f - 34) / 29))) for f in (40, 46, 52, 57)]
    keys.append((63, 'T', pt_pose(0.0)))
    return timed(keys, 77)


_PT, _PT_KEYS = pt_poses()
_PT_ROLLE = (1.0 - 0.025, 0.0, 0.05)
mv('ex-cable-pullthrough', _PT,
   ('Rücken zum unteren Kabelzug (Rolle 5 cm), Fersen 100 cm vor dem Turm, 50 cm auseinander, Fußspitzen 15° außen; '
    'aufrecht, die Arme gestreckt nach unten, die Hände halten die Seilenden vor dem Schritt; das Kabel läuft zwischen '
    'den Beinen nach hinten.',
    {'U14': 'Hüfte zurück, der Rumpf neigt sich vor; das Kabel zieht die Hände zwischen die Beine.',
     'O': 'Unten: Rumpf 70° vor, Knie 25°, Becken 30 cm zurück; Hände 17 cm hinter den Fersen.',
     'D46': 'Hüfte nach vorn strecken, Gesäß fest; die Hände kommen vor den Schritt.',
     'T': 'Oben kurz halten.'},
    'Arme gestreckt (ziehen nicht), Rücken gerade.',
    'Mit den Armen ziehen; Rundrücken.'),
   seq_of(_PT_KEYS),
   {'cam': [0.3, 3.6, 0.80], 'target': [0.25, 0.0, 0.75], 'lens': 32},
   props=G.mit_seil(G.kabelturm(_PT_ROLLE, 'links', 'p:PH', last=4),
                    round(math.dist(_PT_ROLLE, (_PT['O']['PHx'], _PT['O']['PHy'], _PT['O']['PHz'])) - 0.10, 4))
   + [G.rohr('p:PH', 'p:PL', 0.012, '#15171C'), G.rohr('p:PH', 'p:PR', 0.012, '#15171C')],
   ground='none', soll={'O': {'knieR': (25, 3)}})


# ---------- #2502 Auto-Kreuzheben ----------
# Hebelgestell (strongman.md): zwei Längsrohre 300 cm, 60 cm auseinander, vorn die Neutralgriffe, hinten (hinter der
# Figur, +y) die Drehachse am Boden (5 cm), in der Mitte die Auflage mit dem Auto. Griffe auf dem Bogen um die Achse
# (Pose-Punkte GRL/GRR), Auto kippt mit (Pose-Punkt CAR auf der Auflage, Winkel CARa um die Querachse).
CAR_R = 3.0
CAR_Z = (0.34, 0.85)                             # Griffhöhe unten (Knie 90°, Rumpf 45°) und oben (gestreckt)
CAR_PIV = (2.936, 0.05)
CAR_GX = 0.30
CAR_WB = 2.40                                    # Radstand; Vorderräder auf der Auflage, Hinterräder am Boden


def car_grip(zg):
    return CAR_PIV[0] - math.sqrt(CAR_R ** 2 - (zg - CAR_PIV[1]) ** 2), zg


def car_pose(e):
    from ablauf_carry import _arm_len, arm_exact
    e = round(e, 4)
    gy, gz = car_grip(CAR_Z[0] + (CAR_Z[1] - CAR_Z[0]) * e)
    k, l = 2.0 + 88.0 * (1 - e), 45.0 * (1 - e)
    L = _arm_len('R') - 1e-4

    def gap(hy):
        S = joint(OL['st_body'](k, l, 0.15, 0.0, hy), 'upperarmR')
        return math.dist(S, [-CAR_GX, gy, gz]) - L
    hy = _bis(gap, -0.05, 0.45) if e < 1 else 0.0
    p = OL['st_body'](k, l, 0.15, 0.0, hy)
    for sd, sx in (('L', 1), ('R', -1)):
        p = arm_exact(p, sd, [sx * CAR_GX, gy, gz], [sx * 0.5, 0.3, 0.0])
    th = math.degrees(math.asin((gz - CAR_PIV[1]) / CAR_R))
    u = [0.0, -math.cos(math.radians(th)), math.sin(math.radians(th))]
    mid = [0.0, CAR_PIV[0] + 1.5 * u[1], CAR_PIV[1] + 1.5 * u[2]]
    fz = mid[2] + 0.06 + 0.31                                   # Vorderachse: Rad (r 31 cm) auf der Auflage
    ry, rz = mid[1] + CAR_WB, 0.31                              # Hinterachse am Boden (Räder stehen)
    pitch = math.degrees(math.atan2(fz - rz, ry - mid[1]))
    p.update({'SUPx': 0.0, 'SUPy': mid[1], 'SUPz': mid[2], 'SUPa': -th,
              'CARx': 0.0, 'CARy': ry, 'CARz': rz, 'CARa': -pitch})
    for n, sx in (('GRL', 1), ('GRR', -1)):
        p.update({n + 'x': sx * CAR_GX, n + 'y': gy, n + 'z': gz})
    return p


def car_props():
    """Rahmen (Längsrohre mit Griffen, Achse), Auflage und ein Kleinwagen (Karosserie, Kabine, Fenster, Räder)."""
    out = []
    piv = [0.0, CAR_PIV[0], CAR_PIV[1]]
    for n, sx in (('GRL', 1), ('GRR', -1)):
        out.append(G.rohr('p:' + n, [sx * CAR_GX, piv[1], piv[2]], 0.035, G.SCHWARZ))           # Längsrohr
        out.append(G.rohr({'at': 'p:' + n, 'off': [0.0, -0.12, 0.0]}, 'p:' + n, 0.019, '#2A2D33'))  # Griff
        out.append(G.quader(sx * CAR_GX - 0.06, sx * CAR_GX + 0.06, piv[1] - 0.06, piv[1] + 0.06, 0.0, 0.10, G.SCHWARZ))
    out.append(G.rohr([-0.40, piv[1], piv[2]], [0.40, piv[1], piv[2]], 0.03, G.SCHWARZ))           # Drehachse
    car = '#B3261E'
    out.append({'t': 'box', 'loc': [0.0, 0.0, 0.03], 'scale': [0.42, 0.35, 0.03], 'color': G.SCHWARZ, 'pt': 'SUP',
                'tilt': 'SUPa'})                                                   # Auflage zwischen den Rohren
    box = lambda loc, sc, c: {'t': 'box', 'loc': loc, 'scale': sc, 'color': c, 'pt': 'CAR', 'tilt': 'CARa'}
    # Kleinwagen 380 × 170 × 145 cm, Bezug Hinterachse (CAR), Vorderachse 240 cm weiter zur Figur (−y)
    out += [box([0.0, -1.30, 0.25], [0.85, 1.90, 0.30], car),                     # Karosserie (Unterkante 20 cm)
            box([0.0, -1.05, 0.77], [0.78, 1.00, 0.24], '#1C2430'),                # Kabine mit Scheiben
            box([0.0, -1.05, 1.03], [0.74, 0.95, 0.03], car),                      # Dach
            box([0.0, -3.21, 0.12], [0.80, 0.02, 0.09], '#D9DDE3'),                # Stoßfänger vorn
            box([0.0, 0.61, 0.12], [0.80, 0.02, 0.09], '#D9DDE3'),
            box([0.0, -3.19, 0.32], [0.70, 0.02, 0.06], '#F2F2E6')]                # Scheinwerfer
    for wy in (0.0, -CAR_WB):
        for sx in (-1, 1):
            out.append(box([sx * 0.78, wy, 0.0], [0.10, 0.31, 0.31], '#15171C'))
            out.append(box([sx * 0.86, wy, 0.0], [0.02, 0.17, 0.17], '#9AA3B2'))   # Felge
    return out


def car_poses():
    c = lambda t: 0.5 - 0.5 * math.cos(math.pi * t)
    keys = [(f, 'A' if f == 0 else 'U%d' % f, car_pose(c(f / 48))) for f in (0, 8, 16, 24, 32, 40)]
    keys.append((48, 'O', car_pose(1.0)))
    keys.append((58, 'O2', car_pose(1.0)))
    keys += [(f, 'D%d' % f, car_pose(1 - c((f - 58) / 48))) for f in (66, 74, 82, 90, 98)]
    return timed(keys, 106)


_CAR, _CAR_KEYS = car_poses()
mv('ex-car-deadlift', _CAR,
   ('Zwischen den Griffen des Hebelgestells, das Auto steht hinter der Figur auf der Auflage; Fersen 30 cm, Griffe '
    'neben der Fußmitte (34 cm hoch, 60 cm auseinander, Neutralgriff); Hüftgelenk 62 cm, Knie 90°, Rumpf 45°, Arme '
    'gestreckt, Brust hoch.',
    {'U24': 'Hüfte und Knie strecken; die Griffe steigen auf dem Bogen um die Achse, das Auto hebt sich hinten.',
     'O': 'Oben: aufrecht, Griffe 85 cm, das Auto vorn 25 cm angehoben.',
     'D82': 'Langsam absenken.'},
    'Rücken gerade, Arme lang.',
    'Rundrücken; Zurücklehnen oben.'),
   seq_of(_CAR_KEYS),
   {'cam': [-3.4, -3.6, 1.30], 'target': [0.0, 0.9, 0.55], 'lens': 30},
   props=car_props(), ground='none',
   soll={'A': {'knieR': (90, 2), 'rumpf': (45, 2)}})


# ---------- #2503 Rumänisches Kreuzheben mit Kurzhanteln ----------
# Stand Fersen 25 cm, Knie 15° → 18°; Rumpf 0 → 70° vor, Becken 25 cm zurück. Arme gestreckt, die Kurzhanteln
# (Obergriff, Griffe 28 cm auseinander) gleiten mit 2 cm Abstand an den Beinen (Scheiben Ø 15 cm).
DR_GX = 0.14


def db_hang(knee, lean, hy, gx=DR_GX, clear=0.055):
    """Lange Arme, Hantelgriffe über der Fußmitte oder, wo die Beine im Weg sind, Scheiben 2 cm vor den Beinen."""
    keep = OL['LB_R']
    OL['LB_R'] = {k: v + clear for k, v in keep.items()}
    try:
        return OL['lb_pull'](knee, lean, hy, gx=gx)
    finally:
        OL['LB_R'] = keep


def dr_pose(e):
    e = round(e, 4)
    return db_hang(15.0 + 3.0 * e, 70.0 * e, 0.25 * e)


def dr_poses():
    c = lambda t: 0.5 - 0.5 * math.cos(math.pi * t)
    keys = [(f, 'A' if f == 0 else 'U%d' % f, dr_pose(c(f / 48))) for f in (0, 8, 16, 24, 32, 40)]
    keys.append((48, 'O', dr_pose(1.0)))
    keys.append((53, 'O2', dr_pose(1.0)))
    keys += [(f, 'D%d' % f, dr_pose(1 - c((f - 53) / 34))) for f in (60, 67, 73, 80)]
    keys.append((87, 'T', dr_pose(0.0)))
    return timed(keys, 97)


_DR, _DR_KEYS = dr_poses()
mv('ex-db-rdl', _DR,
   ('Stand, Fersen 25 cm, Knie 15°; zwei Kurzhanteln im Obergriff vor den Oberschenkeln, Griffe 28 cm auseinander, Arme '
    'gestreckt.',
    {'U16': 'Hüfte zurück, der Rumpf neigt sich mit geradem Rücken vor; die Hanteln gleiten an den Beinen hinab.',
     'O': 'Unten: Rumpf 70° vor, Becken 25 cm zurück, Knie 18°; Hanteln knapp unter den Knien.',
     'D67': 'Hüfte nach vorn, aufrichten.',
     'T': 'Oben kurz halten.'},
    'Knie, Rücken, Arme.',
    'Rundrücken; Kniebeuge.'),
   seq_of(_DR_KEYS),
   {'cam': [-3.2, -0.30, 0.90], 'target': [0.0, 0.0, 0.75], 'lens': 32},
   props=[{'t': 'dumbbells'}], ground='none',
   soll={'A': {'knieR': (15, 2), 'rumpf': (0, 2)}, 'O': {'knieR': (18, 2), 'rumpf': (70, 4)}})


# ---------- #2504 Kreuzheben mit Bändern ----------
# Kreuzheben wie #2491 ohne Kreuzgriff (Hände 52 cm, Obergriff), Langhantel mit zwei 20-kg-Bumpern. Mini-Bänder je
# über die Stange außen neben der Hand (±31 cm) und unter den hinteren Teil des gleichseitigen Fußes; oben langsamer.
DB_PLATE = (0.225, 0.065, '#2456B8')


def bands_props():
    out = G.langhantel('BB', scheibe=DB_PLATE)
    for sx in (-1, 1):
        foot = [sx * (DL_X + 0.02), -0.01, 0.006]
        out.append(G.rohr({'at': 'p:BB', 'off': [sx * 0.31, 0.0, 0.0]}, foot, 0.009, '#C8303A'))
        out.append(G.rohr([foot[0] - 0.03, foot[1], 0.006], [foot[0] + 0.03, foot[1], 0.006], 0.006, '#C8303A'))
    return out


_DB_K, _DB_END = dl_cycle(0.26, t_lift=24, t_up=22, t_hold=10, t_down1=22, t_down2=28)
_DBD, _DBD_KEYS = timed(_DB_K, _DB_END)
mv('ex-deadlift-with-bands', _DBD,
   ('Langhantel mit zwei 20-kg-Bumpern über der Fußmitte (22,5 cm); Fersen 30 cm; Obergriff, Hände 52 cm; Rumpf 55° vor, '
    'Knie 90°, Arme gestreckt. Je ein Mini-Band läuft von der Stange außen neben der Hand unter den hinteren Teil des '
    'Fußes.',
    {'A12': 'Abheben: Knie strecken, der Rumpfwinkel bleibt, die Bänder spannen sich.',
     'B36': 'Hüfte vor, aufrichten; gegen den wachsenden Zug der Bänder wird die Bewegung langsamer.',
     'T': 'Oben: aufrecht, Bänder gedehnt.',
     'C65': 'Absenken: Hüfte zuerst zurück, unter den Knien beugen die Knie.'},
    'Füße auf den Bändern, Rücken gerade.',
    'Rundrücken; Zurücklehnen oben.'),
   seq_of(_DBD_KEYS),
   {'cam': [-1.7, -3.2, 0.70], 'target': [0.0, 0.0, 0.60], 'lens': 32},
   props=bands_props(), ground='none',
   soll={'A0': {'rumpf': (55, 2), 'knieR': (90, 2)}, 'T': {'knieR': (2, 2)}})


# ---------- #2505 Kreuzheben mit Ketten ----------
# Wie #2504 ohne Bänder; je Seite eine 10-kg-Kette (Glieder 13 mm) mit der Mitte innen an der Scheibe (±0,63) über die
# Stange gelegt: zwei Stränge hängen vorn und hinten senkrecht bis zum Boden (Glieder unter dem Boden sind verdeckt),
# der Rest liegt in Schlaufen neben der Scheibe.
CH_X = 0.63


def chain_links(a, b, pitch=0.04, w=None):
    """Kettenglieder von a nach b (Standard flach am Boden): abwechselnd hochkant (ein Strich) und flach (zwei Striche,
    quer in Richtung w)."""
    d = math.dist(a, b)
    n = max(1, int(d / pitch))
    u = [(b[i] - a[i]) / d for i in range(3)]
    w = w or [-u[1], u[0], 0.0]
    out = []
    for k in range(n):
        p0 = [a[i] + u[i] * (k * pitch + 0.004) for i in range(3)]
        p1 = [a[i] + u[i] * ((k + 1) * pitch - 0.004) for i in range(3)]
        if k % 2:
            out.append(G.rohr(p0, p1, 0.007, G.METALL, 0.6))
        else:
            for e in (-0.011, 0.011):
                out.append(G.rohr([p0[i] + e * w[i] for i in range(3)], [p1[i] + e * w[i] for i in range(3)], 0.005,
                                  G.METALL, 0.6))
    return out


def chain_props(cx=CH_X):
    out = G.langhantel('BB', scheibe=DB_PLATE)
    for sd, sx in (('L', 1), ('R', -1)):
        for n, dy in (('F', -0.035), ('B', 0.035)):
            for k in range(26):                     # Glieder 4 cm, abwechselnd quer und längs; unter dem Boden verdeckt
                z0 = 0.012 - k * 0.04
                if k % 2:
                    out.append(G.rohr({'at': 'p:BB', 'off': [sx * cx, dy, z0 - 0.006]},
                                      {'at': 'p:BB', 'off': [sx * cx, dy, z0 - 0.034]}, 0.007, G.METALL, 0.6))
                else:
                    for ex in (-0.011, 0.011):
                        out.append(G.rohr({'at': 'p:BB', 'off': [sx * cx + ex, dy, z0 - 0.004]},
                                          {'at': 'p:BB', 'off': [sx * cx + ex, dy, z0 - 0.036]}, 0.005, G.METALL, 0.6))
        out.append(G.rohr({'at': 'p:BB', 'off': [sx * cx, -0.035, 0.012]},
                          {'at': 'p:BB', 'off': [sx * cx, 0.035, 0.012]}, 0.011, G.METALL, 0.6))
        loop = [(-0.05, -0.06), (0.06, -0.10), (0.02, -0.20), (-0.07, -0.16), (-0.05, -0.06)]      # Schlaufe am Boden
        for side in (-1, 1):
            pts = [[sx * (cx + 0.02 + px), side * (0.05 - py) - 0.0, 0.009] for px, py in loop]
            for a, b in zip(pts, pts[1:]):
                out += chain_links(a, b)
    return out


_DC_K, _DC_END = dl_cycle(0.26, t_lift=24, t_up=22, t_hold=10, t_down1=22, t_down2=28)
_DCH, _DCH_KEYS = timed(_DC_K, _DC_END)
mv('ex-deadlift-with-chains', _DCH,
   ('Langhantel mit zwei 20-kg-Bumpern über der Fußmitte (22,5 cm), je Seite eine 10-kg-Kette innen an der Scheibe über '
    'die Stange gelegt, die Enden liegen am Boden; Fersen 30 cm; Obergriff, Hände 52 cm; Rumpf 55° vor, Knie 90°.',
    {'A12': 'Abheben: die Ketten heben sich Glied für Glied vom Boden.',
     'B36': 'Hüfte vor, aufrichten; immer mehr Kette hängt frei.',
     'T': 'Oben: je zwei Stränge hängen frei bis zum Boden.',
     'C65': 'Absenken: die Ketten legen sich wieder ab.'},
    'Ketten schwingen nicht, Rücken gerade.',
    'Rundrücken; Zurücklehnen oben.'),
   seq_of(_DCH_KEYS),
   {'cam': [-1.7, -3.2, 0.70], 'target': [0.0, 0.0, 0.60], 'lens': 32},
   props=chain_props(), ground='none',
   soll={'A0': {'rumpf': (55, 2), 'knieR': (90, 2)}, 'T': {'knieR': (2, 2)}})


# ---------- #2506 Kreuzheben ----------
# Ablauf wie #2491 (dl_cycle) im Obergriff, Hände 52 cm; zuerst 0,4 s Spannen in der Ausgangslage, dann 0,8 s bis über
# die Knie, 0,6 s bis zum Stand, 0,4 s oben, 2,0 s Absenken.
_DL_K, _DL_END = dl_cycle(0.26, t_lift=19, t_up=14, t_hold=10, t_down1=22, t_down2=26)
_DLS, _DLS_KEYS = timed([(0, 'S', _DL_K[0][2])] + [(f + 10, n, p) for f, n, p in _DL_K], _DL_END + 10)
mv('ex-deadlift', _DLS,
   ('Langhantel mit zwei 20-kg-Bumpern (Ø 45 cm) über der Fußmitte, Stange 22,5 cm hoch; Fersen 30 cm, Fußspitzen 10° '
    'außen; Obergriff, Hände 52 cm direkt außen neben den Beinen; Knie 90°, Rumpf 55° vor, Arme gestreckt, Brust hoch.',
    {'S': 'Spannen: Arme ziehen die Stange an die Schienbeine.',
     'A9': 'Abheben bis über die Knie: Knie strecken, der Rumpfwinkel bleibt 55°, die Stange gleitet an den Schienbeinen.',
     'B25': 'Hüfte schiebt zur Stange, der Rumpf richtet sich auf, die Stange gleitet an den Oberschenkeln.',
     'T': 'Oben: aufrecht, Hüfte und Knie gestreckt, kein Zurücklehnen.',
     'C52': 'Absenken: Hüfte zuerst zurück, unter den Knien beugen die Knie; Scheiben setzen weich auf.'},
    'Rücken gerade (keine Rundung der Lende), Arme gestreckt, Füße.',
    'Rundrücken; Zurücklehnen oben; Stange weg vom Körper.'),
   seq_of(_DLS_KEYS),
   {'cam': [-3.6, -1.9, 0.90], 'target': [0.0, 0.0, 0.70], 'lens': 32},
   props=G.langhantel('BB', scheibe=DB_PLATE), ground='none',
   soll={'S': {'rumpf': (55, 2), 'knieR': (90, 2)}, 'T': {'knieR': (2, 2)}})


# ---------- #2507 Kreuzheben mit Kreuzgriff, oben gehalten ----------
# Fersen 40 cm, Fußspitzen 15° außen; Kreuzgriff 52 cm (links Untergriff). 1,8 s heben, 1,6 s halten, 1,8 s absenken.
_DLX_K, _DLX_END = dl_cycle(0.26, mixed=True, t_lift=24, t_up=19, t_hold=38, t_down1=22, t_down2=21,
                            start=(90.0, 55.0, 0.325, 0.0), x=0.20, out=15.0)
_DLX, _DLX_KEYS = timed(_DLX_K, _DLX_END)
mv('ex-deadlifts', _DLX,
   ('Langhantel mit zwei 20-kg-Bumpern über der Fußmitte (22,5 cm); Fersen 40 cm, Fußspitzen 15° außen; Kreuzgriff, '
    'Hände 52 cm (rechte Handfläche zum Körper, linke nach vorn); Knie 90°, Rumpf 55° vor, Arme gestreckt.',
    {'A12': 'Abheben: Knie strecken, der Rumpfwinkel bleibt, die Stange gleitet an den Schienbeinen.',
     'B33': 'Hüfte vor, aufrichten; die Stange gleitet an den Oberschenkeln.',
     'T': 'Oben 1,6 s halten: aufrecht, Schulterblätter zurück.',
     'C90': 'Absenken: Hüfte nach hinten, die Stange an den Beinen hinab.'},
    'Rücken, Arme gestreckt, Griff.',
    'Rundrücken; Zurücklehnen oben.'),
   seq_of(_DLX_KEYS),
   {'cam': [-2.6, -3.1, 0.80], 'target': [0.0, 0.0, 0.70], 'lens': 32},
   props=G.langhantel('BB', scheibe=DB_PLATE), ground='none',
   soll={'A0': {'rumpf': (55, 2), 'knieR': (90, 2)}, 'T': {'knieR': (2, 2)}})


# ---------- #2508 Defizit-Kreuzheben ----------
# Stand auf einem Podest 5 cm (70 × 50 cm); gebaut über der Standfläche, dann 5 cm angehoben. Ausgangslage Knie 85°,
# Rumpf 58°, Becken so weit hinten, dass die gestreckten Arme die Stange 17,5 cm über der Standfläche (22,5 cm über
# dem Boden) erreichen. Danach wie #2506.
DF_H = 0.05
DF_START = (85.0, 58.0, 0.432, 0.0)


def raised(keys, dz):
    out = []
    for f, n, p in keys:
        q = dict(p, dz=p.get('dz', 0.0) + dz)
        out.append((f, n, dict(q, BBz=q['BBz'] + dz) if 'BBz' in q else q))
    return out


_DF_K, _DF_END = dl_cycle(0.26, t_lift=34, t_up=14, t_hold=10, t_down1=22, t_down2=26, start=DF_START)
_DF, _DF_KEYS = timed(raised(_DF_K, DF_H), _DF_END)
mv('ex-deficit-deadlift', _DF,
   ('Auf einem 5 cm hohen Podest vor der Langhantel (zwei 20-kg-Bumper, Stange 22,5 cm über dem Boden = 17,5 cm über der '
    'Standfläche); Fersen 30 cm; Obergriff 52 cm; Knie 85°, Rumpf 58° vor, Arme gestreckt.',
    {'A15': 'Abheben: Knie strecken zuerst, die Stange gleitet an den Schienbeinen.',
     'B40': 'Ab Knie: Hüfte nach vorn, Schulterblätter zurück.',
     'T': 'Oben aufrecht.',
     'C67': 'Absenken: Hüfte zuerst zurück, unter den Knien beugen die Knie.'},
    'Rücken gerade, Füße auf dem Podest.',
    'Rundrücken; Zurücklehnen oben.'),
   seq_of(_DF_KEYS),
   {'cam': [-3.6, -1.9, 0.80], 'target': [0.0, 0.0, 0.65], 'lens': 32},
   props=G.langhantel('BB', scheibe=DB_PLATE) + [G.quader(-0.35, 0.35, -0.30, 0.20, 0.0, DF_H, '#22252C')],
   ground='none',
   soll={'A0': {'rumpf': (58, 2), 'knieR': (85, 2)}, 'T': {'knieR': (2, 2)}})


# ---------- #2509 Balance bauchwärts auf dem Ball ----------
# Gebaut mit pike (ablauf_anti_extension): Sprunggelenke bei y 0, Körper nach −y. S: Bauch auf der Ballkuppe, Zehen
# am Boden (Sprunggelenke 10 cm), Hände flach unter den Schultern; H: Körper gerade, Oberschenkel auf dem Ball, Füße
# gestreckt, Arme senkrecht. Hände gehen in zwei Schritten je Hand 20 cm vor (zusammen 40 cm), der Ball rollt mit.
AE = _load('ablauf_anti_extension')
DFB_FOOT_H = [0.0, 1.0, -0.2]


def dfb_body(alpha, h, ank, foot=None):
    return AE['pike'](alpha, h, ank=ank, foot=foot)


def dfb_arm_gap(p):
    from lib import _blen
    q = AE['hands_flat'](p)
    return math.dist(joint(q, 'upperarmR'), joint(q, 'handR')) - (_blen('upperarmR') + _blen('forearmR') - 2e-4)


DFB_S = (55.0, 0.10)                   # Beinwinkel, Sprunggelenke: Bauch auf der Kuppe
DFB_H = (-7.82, 0.80)                  # Körper gerade, Oberschenkel auf dem Ball (Arme senkrecht gestreckt)
DFB_HS = None


def _dfb_hs():
    global DFB_HS
    if DFB_HS is None:
        DFB_HS = _bis(lambda x: dfb_arm_gap(dfb_body(DFB_S[0], x, DFB_S[1])), -40.0, 110.0)
    return DFB_HS


def _toe_dir(ank):
    dz = ank - 0.047
    return [0.0, -math.sqrt(max(0.0, 0.173 ** 2 - dz ** 2)), -dz]


def dfb_frame(s):
    """s 0 … 1: Körper vom Bauch auf der Kuppe bis gerade; ohne Hände. Gibt Pose (verschoben) und Ballmitte."""
    from lib import fk
    hs = _dfb_hs()
    ank = DFB_S[1] + (DFB_H[1] - DFB_S[1]) * s
    t0 = _toe_dir(0.10)
    fd = [t0[i] * (1 - s) + DFB_FOOT_H[i] * s for i in range(3)]
    if 0.0 < s < 1.0:                  # Schultern bleiben 59 cm hoch (Arme reichen gestreckt zum Boden)
        al = _bis(lambda a: joint(dfb_body(a, hs * (1 - s), ank, fd), 'upperarmR')[2] - 0.5925 + 0.035 * math.sin(math.pi * s), -30.0, 80.0)
    else:
        al = DFB_S[0] if s == 0.0 else DFB_H[0]
    p = dfb_body(al, hs * (1 - s), ank, fd)
    f = fk(p, ROOT0)
    h, k = f['thighR'][0], f['shinR'][0]
    ball_s = [0.0, h[1] - 0.06, 0.325]
    ball_h = [0.0, (h[1] + k[1]) / 2, 0.325]
    return p, [ball_s[i] * (1 - s) + ball_h[i] * s for i in range(3)]


def dfb_pose(t, hands=None):
    """t 0 … 1 Vorlaufen: Körper folgt s(t), Hände setzen je zweimal 20 cm vor (links, rechts, links, rechts)."""
    from ablauf_carry import palm
    s = 0.5 - 0.5 * math.cos(math.pi * t)
    p, ball = dfb_frame(s)
    import messung
    g0 = messung.winkel(AE['hands_flat'](dfb_frame(0.0)[0]), ROOT0)[1]
    out = {}
    for sd, sx, seg in (('L', 1, (0, 2)), ('R', -1, (1, 3))):
        y0 = 0.04 + g0['griff' + sd][1] / 100.0
        step, up = 0.0, 0.0
        for k, sg in enumerate(seg):
            a = min(1.0, max(0.0, t * 4 - sg))
            step += 0.20 * (0.5 - 0.5 * math.cos(math.pi * a))
            if 0 < a < 1:
                up = 0.05 * math.sin(math.pi * a)
        out[sd] = (sx * 0.165, y0 + step, up)
    for sd, (x, y, up) in out.items():
        p = palm(p, sd, x, y, up)
    return dict(p, BALLx=ball[0], BALLy=ball[1], BALLz=ball[2])


def dfb_poses():
    keys = [(6 * k, 'W%d' % (6 * k) if k else 'A', dfb_pose(k / 8.0)) for k in range(8)]
    keys.append((48, 'H', dfb_pose(1.0)))
    keys.append((120, 'H2', dfb_pose(1.0)))
    keys += [(120 + 6 * k, 'Z%d' % (120 + 6 * k), dfb_pose(1.0 - k / 4.0)) for k in (1, 2, 3)]
    return timed(keys, 144)


_DFB, _DFB_KEYS = dfb_poses()
mv('ex-downward-facing-balance', _DFB,
   ('Bauch auf der Kuppe eines Gymnastikballs (Ø 65 cm), Hände flach unter den Schultern und Zehen am Boden.',
    {'W12': 'Die Hände laufen vor, je Hand zwei Schritte zu 20 cm; der Ball rollt unter die Oberschenkel.',
     'H': 'Körper gerade von Kopf bis Fuß, Oberschenkel auf dem Ball, Sprunggelenke 80 cm hoch; Arme senkrecht.',
     'H2': '3 s halten.',
     'Z132': 'Mit den Händen zurücklaufen.'},
    'Körper gerade.',
    'Durchhängen in der Lende; Ball rutscht weg.'),
   seq_of(_DFB_KEYS),
   {'cam': [-3.2, -0.80, 0.60], 'target': [0.0, -0.75, 0.45], 'lens': 32},
   props=[{'t': 'ball', 'r': 0.325, 'pt': 'BALL', 'color': '#3A6FD8'}], ground='none',
   soll={'H': {'ellbogenR': (2, 3), 'huefteR': (7, 4)}})


# ---------- #2510 Kreuzheben mit Kurzhanteln ----------
# Stand Fersen 30 cm (Sprunggelenke ±0,125); Absenken bis Knie 70°, Rumpf 55° vor, Becken 20 cm zurück. Kurzhanteln
# quer im Obergriff, Griffe 28 cm auseinander, an Oberschenkeln und Schienbeinen entlang (db_hang).
def dd_pose(e):
    e = round(e, 4)
    return db_hang(2.0 + 68.0 * e, 55.0 * e, 0.20 * e)


def dd_poses():
    c = lambda t: 0.5 - 0.5 * math.cos(math.pi * t)
    keys = [(f, 'A' if f == 0 else 'U%d' % f, dd_pose(c(f / 48))) for f in (0, 8, 16, 24, 32, 40)]
    keys.append((48, 'O', dd_pose(1.0)))
    keys.append((53, 'O2', dd_pose(1.0)))
    keys += [(f, 'D%d' % f, dd_pose(1 - c((f - 53) / 34))) for f in (60, 67, 73, 80)]
    keys.append((87, 'T', dd_pose(0.0)))
    return timed(keys, 97)


_DD, _DD_KEYS = dd_poses()
mv('ex-dumbbell-deadlift', _DD,
   ('Stand, Fersen 30 cm; zwei Kurzhanteln quer vor den Oberschenkeln im Obergriff, Griffe 28 cm auseinander, Arme '
    'gestreckt.',
    {'U16': 'Hüfte zurück, die Knie beugen; die Hanteln gleiten an Oberschenkeln und Schienbeinen hinab.',
     'O': 'Unten: Knie 70°, Rumpf 55° vor, Becken 20 cm zurück; Griffe 40 cm hoch.',
     'D67': 'Aufrichten: Hüfte und Knie strecken.',
     'T': 'Oben kurz halten.'},
    'Rücken gerade, Arme gestreckt.',
    'Rundrücken; Hanteln weit vor dem Körper.'),
   seq_of(_DD_KEYS),
   {'cam': [-3.2, -0.60, 0.80], 'target': [0.0, 0.0, 0.70], 'lens': 32},
   props=[{'t': 'dumbbells'}], ground='none',
   soll={'A': {'knieR': (2, 2), 'rumpf': (0, 2)}, 'O': {'knieR': (70, 2), 'rumpf': (55, 3)}})


# ---------- #2511 Frog Press mit Kurzhantel ----------
# Rückenlage wie die Glute Bridge, Fußsohlen aneinander 30 cm vor dem Becken, Knie außen; eine Kurzhantel quer auf dem
# Becken (Griff 12,5 cm über den Hüftgelenken), beide Hände halten sie. Becken 10 → 30 cm.
def fp_pose(e):
    return gbr_body(round(0.10 + 0.20 * e, 4), -0.85, True, 0.04, True, 0.05)


_FP, _FP_KEYS = _updown(fp_pose, 24, 10, 38)
mv('ex-dumbbell-frog-press', _FP,
   ('Rückenlage auf der Matte, Fußsohlen aneinander, Fersen 30 cm vor dem Becken, Knie nach außen; eine Kurzhantel liegt '
    'quer auf dem Becken über den Hüftbeugen, beide Hände halten sie.',
    {'U10': 'Das Becken steigt, Gesäß fest; die Knie bleiben außen.',
     'O': 'Oben: Becken 30 cm, Hantel 42 cm.',
     'D50': 'Senken.'},
    'Fußsohlen aneinander, Schultern.',
    'Knie fallen zusammen; Hohlkreuz.'),
   seq_of(_FP_KEYS),
   {'cam': [0.0, -2.8, 0.60], 'target': [0.0, -0.45, 0.25], 'lens': 34},
   props=[G.matte((0.0, -0.45), 'y'), {'t': 'dumbbells', 'hand': 'M'}], ground='floor',
   soll={'A': {'abduktionR': (54, 4)}})


# ---------- #2512 Beckenheben mit Kurzhantel (Schultern auf der Bank) ----------
# Schultergelenke fest über der Polsterkante einer Flachbank (Polster 44 cm, quer hinter der Figur): HT_SH hoch, so dass
# der Rücken oben waagrecht auf dem Polster liegt. Becken HT_Z0 → gestreckt; Füße flach, Schienbeine oben senkrecht.
HT_SH = 0.56
HT_Z0 = 0.15
HT_Z1 = 0.52                                   # oben: Schulter, Hüfte und Knie in einer Linie


def ht_body(hz, ank_y, hands=('bar', 0.30), lift=None, ax=0.14, sh=None, ank_z=0.088):
    """lift = 'L': linkes Bein angehoben (Oberschenkel senkrecht, Knie 90°, Unterschenkel waagrecht), rechter Fuß in
    der Mitte unter dem Becken."""
    from ablauf_carry import arm_exact
    from ablauf_lib import ankle_to
    sh = HT_SH if sh is None else sh
    lean = _bis(lambda l: gbr_trunk(hz, l)[1] + hz - sh, -150.0, -20.0)
    p = gbr_trunk(hz, lean)[0]
    hy = joint(p, 'thighR')[1]
    for sd, sx in (('L', 1), ('R', -1)):
        if sd == lift:
            p['thigh' + sd] = dir_to('thigh' + sd, [sx * 0.02, 0.0, 1.0])
            p['shin' + sd] = dir_to('shin' + sd, [0.0, -1.0, 0.0])
            p['foot' + sd] = dir_to('foot' + sd, [0.0, -0.15, 1.0])
        else:
            p = ankle_to(p, sd, [sx * (0.08 if lift else ax), ank_y, ank_z], pole=(sx * 0.1, -1.0, 0.8))
    bar = [0.0, hy + GBR_BAR[0], hz + GBR_BAR[1]]
    for sd, sx in (('L', 1), ('R', -1)):
        p = arm_exact(p, sd, [sx * hands[1], bar[1], bar[2]], [sx * 0.8, 0.3, 0.5])
    return dict(p, BBx=0.0, BBy=bar[1], BBz=bar[2])


HT_ANK_Y = -1.0                                # Schienbeine oben senkrecht


def htd_pose(e):
    return ht_body(round(HT_Z0 + (HT_Z1 - HT_Z0) * e, 4), HT_ANK_Y, ('db', 0.15))


def ht_bench():
    return G.flachbank(0.0, 0.125, laengs='x')


_HTD, _HTD_KEYS = _updown(htd_pose, 24, 14, 38)
mv('ex-dumbbell-hip-thrust', _HTD,
   ('Sitz am Boden, Unterkante der Schulterblätter an der Polsterkante einer quer stehenden Flachbank (44 cm); Füße '
    'flach, Fersen 28 cm; eine Kurzhantel quer auf den Hüftbeugen, beide Hände an den Köpfen; Kinn zur Brust.',
    {'U10': 'Über die Fersen drücken: die Hüfte streckt, der Rumpf schwenkt über die Polsterkante.',
     'O': 'Oben: Rumpf waagrecht auf dem Polster, Schienbeine senkrecht; Gesäß fest.',
     'D54': 'Senken.'},
    'Hantel liegt, Schultern an der Polsterkante.',
    'Hohlkreuz oben; Kopf in den Nacken.'),
   seq_of(_HTD_KEYS),
   {'cam': [-3.0, -0.70, 0.55], 'target': [0.0, -0.45, 0.40], 'lens': 32},
   props=ht_bench() + [{'t': 'dumbbells', 'hand': 'M'}], ground='none',
   soll={'A': {'huefteR': (81, 3)}, 'O': {'huefteR': (7, 3)}})


# ---------- #2513 Einbeiniges Beckenheben mit Kurzhantel ----------
def hts_pose(e):
    return ht_body(round(HT_Z0 + (HT_Z1 - HT_Z0) * e, 4), HT_ANK_Y, ('db', 0.15), lift='L')


_HTS, _HTS_KEYS = _updown(hts_pose, 24, 14, 43)
mv('ex-dumbbell-single-leg-hip-thrust', _HTS,
   ('Schulterblätter an der Polsterkante einer quer stehenden Flachbank; rechter Fuß flach in der Mitte, linkes Knie 90° '
    'angehoben (Oberschenkel senkrecht); Kurzhantel quer auf der Hüfte, beide Hände an den Köpfen.',
    {'U10': 'Über das rechte Bein drücken, das linke bleibt angehoben.',
     'O': 'Oben: Schulter, Hüfte und rechtes Knie in einer Linie, Becken waagrecht.',
     'D56': 'Senken.'},
    'Becken waagrecht, linkes Bein angehoben.',
    'Becken kippt zur Seite; Hohlkreuz.'),
   seq_of(_HTS_KEYS),
   {'cam': [-2.4, -2.0, 0.55], 'target': [0.0, -0.45, 0.40], 'lens': 32},
   props=ht_bench() + [{'t': 'dumbbells', 'hand': 'M'}], ground='none',
   soll={'O': {'huefteR': (4, 3), 'knieL': (90, 4)}})


# ---------- #2514 Sumo-Kreuzheben mit Kurzhantel ----------
# Fersen 75 cm, Fußspitzen 40° außen; Knie 2 → 100° über den Fußspitzen, Rumpf 0 → 30° vor, Becken 10 cm zurück. Arme
# gestreckt nach unten, beide Hände am Griff unter dem oberen Kopf; die Hantel hängt senkrecht, im Stand vor dem Becken.
SD_VOR = 0.16


def sd_pose(e):
    from ablauf_carry import _arm_len, arm_exact
    e = round(e, 4)
    p = OL['st_body'](2.0 + 98.0 * e, 30.0 * e, 0.375, 40.0, 0.10 * e)
    S = [joint(p, 'upperarm' + sd) for sd in 'LR']
    m = [(S[0][i] + S[1][i]) / 2 for i in range(3)]
    L = _arm_len('R') - 1e-4
    for sd, sx in (('L', 1), ('R', -1)):
        dx, vor = abs(S[0][0] - m[0]) - 0.03, SD_VOR * (1.0 - 0.7 * e)
        p = arm_exact(p, sd, [m[0] + sx * 0.03, m[1] - vor, m[2] - math.sqrt(L * L - dx * dx - vor * vor)], [sx * 0.6, 0.3, 0.0])
    return p


def sd_poses():
    c = lambda t: 0.5 - 0.5 * math.cos(math.pi * t)
    keys = [(f, 'A' if f == 0 else 'U%d' % f, sd_pose(c(f / 48))) for f in (0, 8, 16, 24, 32, 40)]
    keys.append((48, 'O', sd_pose(1.0)))
    keys.append((53, 'O2', sd_pose(1.0)))
    keys += [(f, 'D%d' % f, sd_pose(1 - c((f - 53) / 34))) for f in (60, 67, 73, 80)]
    keys.append((87, 'T', sd_pose(0.0)))
    return timed(keys, 97)


_SD, _SD_KEYS = sd_poses()
mv('ex-dumbbell-sumo-deadlift', _SD,
   ('Breiter Stand, Fersen 75 cm, Fußspitzen 40° außen; eine Kurzhantel hängt senkrecht zwischen den Beinen, beide Hände '
    'am Griff unter dem oberen Kopf, Arme gestreckt.',
    {'U16': 'Hüfte zurück und tief, die Knie gehen über die Fußspitzen nach außen; die Hantel sinkt senkrecht.',
     'O': 'Unten: Knie 100°, Rumpf 30° vor, Hüftgelenk 53 cm.',
     'D67': 'Aufstehen.',
     'T': 'Oben kurz halten.'},
    'Arme gestreckt, Knie über den Füßen.',
    'Knie fallen nach innen; Rundrücken.'),
   seq_of(_SD_KEYS),
   {'cam': [-1.6, -3.0, 0.80], 'target': [0.0, 0.0, 0.60], 'lens': 32},
   props=[{'t': 'dumbbells', 'hand': 'M', 'axis': 'z'}], ground='none',
   soll={'O': {'knieR': (100, 2), 'rumpf': (30, 2)}})


# ---------- #2515 Elephant Walks ----------
# Stand Fersen 25 cm, Rumpf 90° vor, Arme hängen senkrecht. s = +1: rechtes Knie 30°, rechte Ferse 3 cm gehoben,
# Becken rechts tiefer (5° gekippt); s = −1 gespiegelt. Becken so hoch, dass das gebeugte Knie seinen Winkel hat.
EW_X = 0.125
EW_HY = 0.30
EW_ROLL = 5.0


def ew_build(hz, s, roll=0.0):
    from ablauf_lib import ankle_to, body
    from lib import tilt
    p = body((0.0, EW_HY, hz), 90.0, head=80.0)
    if roll:
        p = tilt(p, gy=-roll)
    for sd, sx in (('L', 1), ('R', -1)):
        bent = (sd == 'R' and s > 0) or (sd == 'L' and s < 0)
        lift = 0.03 * abs(s) if bent else 0.0
        foot = [0.0, -1.0, -0.06 - lift * 3.0]
        p = ankle_to(p, sd, [sx * EW_X, 0.0, 0.088 + lift], pole=(0.0, -1.0, 0.0), foot=foot)
    for sd, sx in (('L', 1), ('R', -1)):
        for b in ('upperarm', 'forearm', 'hand'):
            p[b + sd] = dir_to(b + sd, [sx * 0.05, -0.08, -1.0])
    return p


def ew_pose(s, roll=EW_ROLL):
    """Gestrecktes Bein Knie 4° (Becken so hoch); das Becken kippt roll·s Grad zur gebeugten Seite."""
    import messung
    s = round(s, 4)
    straight = 'L' if s >= 0 else 'R'
    hz = _bis(lambda z: messung.winkel(ew_build(z, s, roll * s), ROOT0)[0]['knie' + straight] - 4.0, 0.95, 0.75)
    return ew_build(hz, s, roll * s)


def ew_poses():
    keys = []
    for c in (0, 48):
        keys += [(c, 'N' if c == 0 else 'N%d' % c, ew_pose(0.0)), (c + 6, 'r%d' % (c + 6), ew_pose(0.7)),
                 (c + 12, 'R' if c == 0 else 'R%d' % c, ew_pose(1.0)), (c + 18, 'r%d' % (c + 18), ew_pose(0.7)),
                 (c + 24, 'M' if c == 0 else 'M%d' % c, ew_pose(0.0)), (c + 30, 'l%d' % (c + 30), ew_pose(-0.7)),
                 (c + 36, 'L' if c == 0 else 'L%d' % c, ew_pose(-1.0)), (c + 42, 'l%d' % (c + 42), ew_pose(-0.7))]
    return timed(keys, 96)


_EW, _EW_KEYS = ew_poses()
mv('ex-elephant-walks', _EW,
   ('Stand, Fersen 25 cm, Beine gestreckt, Rumpf 90° vor; die Arme hängen locker, Hände 15 cm über dem Boden.',
    {'R': 'Rechtes Knie beugt, die rechte Ferse hebt 3 cm, das Becken kippt rechts 5° tiefer; links Dehnung.',
     'M': 'Beide Beine gestreckt.',
     'L': 'Gespiegelt: linkes Knie beugt.'},
    'Rumpf hängt, Füße.',
    'Aufrichten; Rundrücken mit Zug in den Armen.'),
   seq_of(_EW_KEYS),
   {'cam': [-3.0, -0.40, 0.70], 'target': [0.0, 0.0, 0.55], 'lens': 32},
   ground='none', soll={'R': {'knieL': (4, 2), 'becken_quer': (-4, 2)}, 'L': {'knieR': (4, 2)}})


# ---------- #2516 Flutter Kicks auf der Flachbank ----------
# Bauchlage längs auf der Flachbank (Polster 44 cm), Hüftgelenke über dem hinteren Polsterende, Beine frei dahinter.
# Rumpf waagrecht (FK_Z), Hände fassen die Polsterseiten vor dem Kopf. Beine gestreckt, gegenläufig ±10° um die
# Waagrechte (Füße ±15 cm).
FK_Z = 0.55
FK_BENCH_Y = -0.61                             # Bankmitte: hinteres Polsterende bei y 0 (Hüftgelenke)


def fk_pose(a):
    from ablauf_lib import body, hand_to
    p = body((0.0, 0.0, FK_Z), 90.0, head=70.0)
    h = joint(p, 'thighR')
    p = dict(p, dy=p.get('dy', 0.0) - h[1] + 0.02, dz=p.get('dz', 0.0) + FK_Z - h[2])
    for sd, sx, sg in (('L', 1, 1), ('R', -1, -1)):
        r = math.radians(a * sg)
        d = [sx * 0.03, math.cos(r), math.sin(r)]
        p['thigh' + sd] = dir_to('thigh' + sd, d)
        p['shin' + sd] = dir_to('shin' + sd, d)
        p['foot' + sd] = dir_to('foot' + sd, [0.0, math.cos(r) * 0.25, -1.0])
    sh = joint(p, 'upperarmR')
    for sd, sx in (('L', 1), ('R', -1)):
        p = hand_to(p, sd, [sx * 0.165, sh[1] - 0.42, 0.40], [sx * 1.0, 0.2, -0.3], hand=[-sx * 1.0, -0.3, -0.3])
    return p


def fk_poses():
    keys = []
    for c in range(4):
        b = 24 * c
        keys += [(b, 'N' if c == 0 else 'N%d' % b, fk_pose(0.0)), (b + 6, 'L' if c == 0 else 'L%d' % b, fk_pose(10.0)),
                 (b + 12, 'M' if c == 0 else 'M%d' % b, fk_pose(0.0)), (b + 18, 'R' if c == 0 else 'R%d' % b, fk_pose(-10.0))]
    return timed(keys, 96)


_FK, _FK_KEYS = fk_poses()
mv('ex-flutter-kicks', _FK,
   ('Bauchlage längs auf der Flachbank, Hüftgelenke über dem Polsterende, Beine gestreckt waagrecht dahinter; die Hände '
    'fassen die Polsterseiten vor dem Kopf.',
    {'L': 'Linkes Bein 15 cm über, rechtes 15 cm unter die Waagrechte.',
     'R': 'Gespiegelt.'},
    'Oberkörper, Becken auf dem Polster.',
    'Knie beugen; Becken hebt ab.'),
   seq_of(_FK_KEYS),
   {'cam': [-3.0, 0.10, 0.70], 'target': [0.0, 0.0, 0.50], 'lens': 30},
   props=G.flachbank(0.0, FK_BENCH_Y), ground='none', soll={'N': {'knieR': (0, 3)}})


# ---------- #2517 Glute Bridge mit einarmigem Drücken ----------
# Brücke oben (gbr_body, Becken 28 cm, linker Arm am Boden); rechter Arm drückt eine Kurzhantel (Neutralgriff) senkrecht
# über der Schulter. Unten: Oberarm 45° vom Rumpf zur Seite, Ellbogen am Boden, Unterarm senkrecht.
def bsp_pose(e):
    from ablauf_carry import _arm_len, arm_exact
    from lib import _blen
    e = round(e, 4)
    p = gbr_body(0.28, GBR_ANK_Y, arms='floor')
    S = joint(p, 'upperarmR')
    top = [S[0], S[1], S[2] + _arm_len('R') - 1e-4]
    ua = _blen('upperarmR')
    el = [S[0] - ua * 0.70, S[1] - ua * 0.69, 0.06]
    u = [el[i] - S[i] for i in range(3)]
    n = math.sqrt(sum(c * c for c in u))
    u = [c / n for c in u]
    f = [-u[2] * u[0], -u[2] * u[1], 1.0 - u[2] * u[2]]                 # senkrecht zum Oberarm, nach oben (Ellbogen 90°)
    n = math.sqrt(sum(c * c for c in f))
    low = [el[i] + f[i] / n * (_blen('forearmR') + 0.07) for i in range(3)]
    t = [top[i] + (low[i] - top[i]) * e for i in range(3)]
    return arm_exact(p, 'R', t, [-0.8, -0.6, -0.8])


def bsp_poses():
    c = lambda t: 0.5 - 0.5 * math.cos(math.pi * t)
    keys = [(f, 'A' if f == 0 else 'U%d' % f, bsp_pose(c(f / 34))) for f in (0, 7, 14, 21, 28)]
    keys.append((34, 'O', bsp_pose(1.0)))
    keys += [(f, 'D%d' % f, bsp_pose(1 - c((f - 34) / 29))) for f in (40, 46, 52, 57)]
    keys.append((63, 'T', bsp_pose(0.0)))
    return timed(keys, 73)


_BSP, _BSP_KEYS = bsp_poses()
mv('ex-glute-bridge-single-arm-press', _BSP,
   ('Glute Bridge oben (Becken 28 cm) auf der Matte; rechter Arm senkrecht gestreckt über der Schulter, Kurzhantel im '
    'Neutralgriff; linker Arm am Boden.',
    {'U14': 'Absenken: der Ellbogen beugt, der Oberarm geht 45° vom Rumpf zur Seite.',
     'O': 'Unten: Ellbogen 90° am Boden.',
     'D46': 'Drücken, bis der Arm gestreckt ist.',
     'T': 'Oben kurz halten.'},
    'Becken oben und waagrecht, Füße.',
    'Becken sinkt; Ellbogen schlägt auf.'),
   seq_of(_BSP_KEYS),
   {'cam': [-2.2, -1.9, 0.60], 'target': [0.0, -0.35, 0.30], 'lens': 32},
   props=[G.matte((0.0, -0.45), 'y'), {'t': 'dumbbells', 'hand': 'R', 'axis': 'y'}], ground='floor',
   soll={'O': {'ellbogenR': (90, 3)}, 'A': {'ellbogenR': (2, 3)}})


# ---------- #2518 Glute Drive (Hip-Thrust-Maschine) ----------
# Schultern auf dem waagrechten Rückenpolster (40 cm), Füße auf der Plattform (3 cm), Knie 100°; Hüftpolster am Hebel
# über dem Becken (Pose-Punkt BB), Hände an den Griffen am Polster; Becken 30 → 55 cm. Stapel seitlich vorn, hebt
# sich halb so weit wie das Becken (Pose-Punkt STK).
GD_SH = 0.52
GD_ANK = (-1.0149, 0.118)
GD_Z = (0.30, 0.55)
GD_PIV = (0.42, -1.30, 0.40)


def gd_pose(e):
    e = round(e, 4)
    hz = GD_Z[0] + (GD_Z[1] - GD_Z[0]) * e
    p = ht_body(hz, GD_ANK[0], ('bar', 0.31), sh=GD_SH, ax=0.17, ank_z=GD_ANK[1])
    return dict(p, STKx=0.75, STKy=-1.05, STKz=0.5 * (hz - GD_Z[0]))


def gd_props():
    out = [G.quader(-0.45, 0.45, -1.45, 0.30, 0.0, 0.04, G.SCHWARZ),                                  # Grundrahmen
           G.quader(-0.35, 0.35, GD_ANK[0] - 0.22, GD_ANK[0] + 0.16, 0.04, 0.03 + 0.03, '#3A3D44'),   # Fußplattform
           G.quader(-0.30, 0.30, -0.02, 0.26, 0.34, 0.40, G.POLSTER)]                                 # Rückenpolster
    for sx in (-1, 1):
        out.append(G.rohr([sx * 0.22, 0.12, 0.04], [sx * 0.22, 0.12, 0.34], 0.03, G.SCHWARZ))
        pv = [sx * GD_PIV[0], GD_PIV[1], GD_PIV[2]]
        out.append(G.rohr([sx * GD_PIV[0], GD_PIV[1], 0.04], pv, 0.035, G.SCHWARZ))                  # Lagerbock
        out.append(G.rohr(pv, {'at': 'p:BB', 'off': [sx * 0.42, 0.0, 0.0]}, 0.03, G.SCHWARZ))           # Hebelarm
        out.append(G.rohr({'at': 'p:BB', 'off': [sx * 0.27, 0.0, 0.0]}, {'at': 'p:BB', 'off': [sx * 0.42, 0.0, 0.0]},
                          0.022, '#2A2D33'))                                                           # Griff
    out.append(G.rohr({'at': 'p:BB', 'off': [-0.25, 0.0, 0.0]}, {'at': 'p:BB', 'off': [0.25, 0.0, 0.0]}, 0.07,
                      G.POLSTER))                                                                      # Hüftpolster
    x, y = 0.75, -1.05                                                                                 # Stapelturm (links, hinter der Figur)
    for dx in (-0.20, 0.20):
        for dy in (-0.12, 0.12):
            out.append(G.quader(x + dx - 0.025, x + dx + 0.025, y + dy - 0.025, y + dy + 0.025, 0.0, 1.30, G.SCHWARZ))
    out.append(G.quader(x - 0.225, x + 0.225, y - 0.145, y + 0.145, 1.30, 1.36, G.SCHWARZ))
    out.append({'t': 'box', 'loc': [0.0, 0.0, 0.27], 'scale': [0.15, 0.08, 0.20], 'color': '#3A3D44', 'pt': 'STK'})
    for k in range(2):
        out.append(G.rohr([x + (k - 0.5) * 0.12, y, 0.02], [x + (k - 0.5) * 0.12, y, 1.30], 0.008, G.METALL))
    return out


_GD, _GD_KEYS = _updown(gd_pose, 24, 14, 38)
mv('ex-glute-drive', _GD,
   ('An der Hip-Thrust-Maschine: Schultern auf dem waagrechten Rückenpolster (40 cm), Hüftpolster über dem Becken, Hände '
    'an den Griffen; Füße schulterbreit auf der Plattform, Knie 100°.',
    {'U10': 'Über die Fersen drücken, das Becken steigt, das Polster hebt den Hebel.',
     'O': 'Oben: Becken 25 cm höher, Schulter, Hüfte und Knie in einer Linie; Stapel gehoben.',
     'D54': 'Senken.'},
    'Rücken, Füße.',
    'Hohlkreuz oben; Fersen heben.'),
   seq_of(_GD_KEYS),
   {'cam': [-2.6, -2.6, 0.90], 'target': [0.0, -0.55, 0.45], 'lens': 30},
   props=gd_props(), ground='none',
   soll={'A': {'knieR': (100, 3)}})


# ---------- #2519 Glute-Kickback-Maschine ----------
# Linkes Knie auf dem Kniepolster (50 cm), Oberschenkel senkrecht, Schienbein waagrecht auf dem Polster; Unterarme auf
# dem Polster (100 cm), Rumpf 50° vorgeneigt (Schultern 130 cm, sonst erreichen die Ellbogen das Polster nicht). Der
# rechte Fuß drückt die Platte am Hebel (Achse KM_PIV auf Hüfthöhe neben der Figur) auf einem Kreisbogen nach hinten
# oben: Hüfte 90 → 0° zum Rumpf, Knie 90 → 20°.
KM_LEAN = 50.0
KM_PAD = (1.00, 0.50)


def km_base():
    from ablauf_lib import body
    from lib import fk
    p = body((0.0, 0.0, 1.0), KM_LEAN, head=KM_LEAN * 0.5)
    p['thighL'] = dir_to('thighL', [0.0, 0.0, -1.0])
    p['shinL'] = dir_to('shinL', [0.0, 1.0, 0.0])
    p['footL'] = dir_to('footL', [0.0, 0.3, -1.0])
    k = fk(p, ROOT0)['shinL'][0]
    return dict(p, dz=p['dz'] + KM_PAD[1] + 0.055 - k[2])


def km_leg(hip, knee):
    """Fußgelenk rechts bei Hüftbeugung hip und Kniebeugung knee in der Sagittalebene (Winkel zum Rumpf)."""
    p = km_base()
    H = joint(p, 'thighR')
    tt = math.radians(-KM_LEAN + hip)
    ts = tt - math.radians(knee)
    return [H[0], H[1] - 0.45 * math.sin(tt) - 0.402 * math.sin(ts), H[2] - 0.45 * math.cos(tt) - 0.402 * math.cos(ts)]


def km_pivot():
    """Achse auf Hüfthöhe, gleich weit vom Fuß am Anfang und am Ende."""
    a, b = km_leg(90.0, 90.0), km_leg(0.0, 20.0)
    z = joint(km_base(), 'thighR')[2]
    y = _bis(lambda y: math.hypot(y - a[1], z - a[2]) - math.hypot(y - b[1], z - b[2]), -1.0, 1.0)
    return [a[0], y, z]


KM_PIV = None


def km_pose(e):
    from ablauf_lib import ankle_to
    from ablauf_carry import arm_exact
    global KM_PIV
    e = round(e, 4)
    if KM_PIV is None:
        KM_PIV = km_pivot()
    p = km_base()
    a, b = km_leg(90.0, 90.0), km_leg(0.0, 20.0)
    r = math.hypot(a[1] - KM_PIV[1], a[2] - KM_PIV[2])
    w0 = math.atan2(a[2] - KM_PIV[2], a[1] - KM_PIV[1])
    w1 = math.atan2(b[2] - KM_PIV[2], b[1] - KM_PIV[1])
    w = w0 + (w1 - w0) * e
    t = [a[0], KM_PIV[1] + r * math.cos(w), KM_PIV[2] + r * math.sin(w)]
    p = ankle_to(p, 'R', t, pole=(0.0, -1.0, -0.6 + 0.9 * e))
    k = joint(p, 'shinR')
    sd = [(t[i] - k[i]) / 0.402 for i in range(3)]
    f = [0.0, sd[2] * 0.94 + sd[1] * 0.34, -sd[1] * 0.94 + sd[2] * 0.34]          # Fuß ~90° zum Schienbein (leicht gestreckt)
    p['footR'] = dir_to('footR', f)
    c = [t[i] + sd[i] * 0.075 + f[i] * 0.07 for i in range(3)]                     # Mitte der Sohle an der Platte
    S = joint(p, 'upperarmR')
    for sd_, sx in (('L', 1), ('R', -1)):
        p = arm_exact(p, sd_, [sx * 0.16, S[1] - 0.30, KM_PAD[0] + 0.06], [sx * 0.3, 0.2, -1.0])
    return dict(p, KPx=c[0], KPy=c[1], KPz=c[2], KWa=math.degrees(math.atan2(sd[2], sd[1])))


def km_props():
    P = KM_PIV
    pz = KM_PAD[0] - 0.05
    out = [G.quader(-0.40, 0.30, -0.80, 0.60, 0.0, 0.04, G.SCHWARZ),                                   # Grundrahmen
           G.quader(-0.03, 0.17, -0.02, 0.42, KM_PAD[1] - 0.06, KM_PAD[1], G.POLSTER),                   # Kniepolster
           G.quader(-0.30, 0.30, -0.62, -0.22, pz - 0.07, pz, G.POLSTER)]                                # Unterarmpolster
    out.append(G.rohr([0.07, 0.20, 0.04], [0.07, 0.20, KM_PAD[1] - 0.06], 0.035, G.SCHWARZ))
    out.append(G.rohr([0.0, -0.42, 0.04], [0.0, -0.42, pz - 0.07], 0.04, G.SCHWARZ))
    for sx in (-1, 1):                                                                                  # Griffe vorn
        out.append(G.rohr([sx * 0.20, -0.60, pz + 0.01], [sx * 0.20, -0.66, pz + 0.12], 0.016, '#2A2D33'))
    pv = [-0.34, P[1], P[2]]
    out.append(G.rohr([-0.34, P[1], 0.04], pv, 0.04, G.SCHWARZ))                                        # Lagerbock
    out.append(G.rohr([-0.38, P[1], P[2]], [-0.26, P[1], P[2]], 0.05, G.METALL))                        # Achse
    out.append(G.rohr([-0.28, P[1], P[2]], {'at': 'p:KP', 'off': [-0.17, 0.0, 0.0]}, 0.03, G.SCHWARZ))   # Hebel
    out.append(G.rohr({'at': 'p:KP', 'off': [-0.17, 0.0, 0.0]}, {'at': 'p:KP', 'off': [-0.08, 0.0, 0.0]}, 0.025,
                      G.SCHWARZ))
    out.append({'t': 'box', 'loc': [0.0, 0.025, 0.0], 'scale': [0.08, 0.012, 0.11], 'color': '#3A3D44', 'pt': 'KP',
                'tilt': 'KWa'})                                                                          # Fußplatte
    return out


_KM, _KM_KEYS = _updown(km_pose, 29, 10, 34)
mv('ex-glute-kickback-machine', _KM,
   ('An der Kickback-Maschine: Unterarme auf dem Polster, Rumpf 50° vorgeneigt; linkes Knie auf dem Kniepolster; rechter '
    'Fuß flach an der Platte, Hüfte und Knie 90°.',
    {'U12': 'Die Platte mit dem rechten Fuß nach hinten oben drücken, Hüfte streckt.',
     'O': 'Oben: Hüfte in Linie mit dem Rumpf, Knie 20°.',
     'D53': 'Zurück unter die Hüfte.'},
    'Rumpf, Unterarme, Becken.',
    'Hohlkreuz über die Hüftstreckung hinaus.'),
   seq_of(_KM_KEYS),
   {'cam': [-3.0, -0.6, 0.85], 'target': [0.0, 0.05, 0.70], 'lens': 32},
   props=km_props(), ground='none',
   soll={'A': {'huefteR': (90, 3), 'knieR': (90, 3)}, 'O': {'huefteR': (0, 3), 'knieR': (20, 3)}})


# ---------- #2520 Glute Kickback (Vierfüßlerstand) ----------
# Vierfüßlerstand wie Bird Dog (quad_stance: Schultern 58, Hüfte 50 cm); das rechte Bein hebt mit Knie 90° nach hinten
# oben, Hüfte 90 → 0° zum Rumpf (Rumpf 77° geneigt: Oberschenkel oben 13° unter der Waagrechten), der Fuß geht aus
# dem Fußrücken-Aufsatz in Neutralstellung, Sohle oben.
def gkq_pose(e):
    from ablauf_hip_abduction import QA_LEAN, quad_stance
    e = round(e, 4)
    p = quad_stance(0)
    if e == 0:
        return p
    k = joint(p, 'shinR')
    H = joint(p, 'thighR')
    th0 = math.atan2(-(k[1] - H[1]), -(k[2] - H[2]))                  # Winkel aus der Senkrechten, + nach vorn
    tt = th0 + (math.radians(-QA_LEAN - 4.0) - th0) * e                 # oben Hüfte 0° gemessen
    ts = tt - math.radians(90.0)
    d = lambda a: [0.0, -math.sin(a), -math.cos(a)]
    p['thighR'] = dir_to('thighR', [-0.02 * (1 - e)] + d(tt)[1:])
    s = d(ts)
    al = math.radians(90.0 * e)
    n = [0.0, s[2], -s[1]]
    p['shinR'] = dir_to('shinR', s)
    p['footR'] = dir_to('footR', [0.0, math.cos(al) * s[1] + math.sin(al) * n[1],
                                  math.cos(al) * s[2] + math.sin(al) * n[2] - 0.25 * (1 - e)])
    return p


_GKQ, _GKQ_KEYS = _updown(gkq_pose, 24, 14, 34)
mv('ex-glute-kickback', _GKQ,
   ('Vierfüßlerstand auf der Matte: Hände schulterbreit unter den Schultern, Arme gestreckt, Knie unter der Hüfte, Knie '
    '90°, Rücken waagrecht, Blick nach vorn unten.',
    {'U10': 'Rechtes Knie hebt nach hinten oben, Kniewinkel bleibt 90°.',
     'O': 'Oben: Hüfte gestreckt, Oberschenkel fast waagrecht, Fußsohle oben; halten.',
     'D52': 'Senken, bis das Knie knapp über dem Boden ist.'},
    'Rücken waagrecht, Becken, Kniewinkel 90°.',
    'Hohlkreuz; Becken dreht auf.'),
   seq_of(_GKQ_KEYS),
   {'cam': [-2.6, 0.05, 0.70], 'target': [0.0, 0.0, 0.40], 'lens': 32},
   props=[G.matte((0.0, -0.10), laengs='y')], ground='floor',
   soll={'O': {'huefteR': (0, 3), 'knieR': (90, 3), 'becken_quer': (0, 3)}})


# ---------- #2521 Glute Bridge ----------
# Wie Butt Lift Bridge (#2498), Fersen 25 cm auseinander; Becken 10 → 28 cm.
def gbl_pose(e):
    return gbr_body(round(0.10 + 0.18 * e, 4), BL_ANK_Y, arms='floor', ax=0.125)


_GBL, _GBL_KEYS = _updown(gbl_pose, 24, 19, 38)
mv('ex-glutebridge', _GBL,
   ('Rückenlage auf der Matte, Arme neben dem Körper, Handflächen unten; Knie 90°, Fersen 25 cm auseinander, '
    'Fußspitzen gerade.',
    {'U10': 'Über die Fersen drücken, das Becken steigt.',
     'O': 'Oben: Becken 28 cm, Schulter, Hüfte und Knie in einer Linie; Gesäß fest.',
     'D59': 'Senken, bis das Gesäß absetzt.'},
    'Schultern und Kopf am Boden, Füße, Knie hüftbreit.',
    'Hohlkreuz über die Linie hinaus; Knie fallen auseinander; Fersen heben.'),
   seq_of(_GBL_KEYS),
   {'cam': [-3.0, -0.65, 0.40], 'target': [0.0, -0.55, 0.20], 'lens': 32},
   props=[G.matte((0.0, -0.45), 'y')], ground='floor',
   soll={'A': {'knieR': (90, 4)}})


# ---------- #2522 Good Morning von den Ablagen ----------
# Stand Knie 15°, Rumpf lean vor, Gesäß hy zurück (st_body); Langhantel tief auf den hinteren Deltamuskeln
# (Pose-Punkt BB im Brustrahmen 7,5 cm hinter und 1 cm über der Schulterachse), Hände 85 cm auseinander.
def gm_body(lean, hy, knee=15.0, gx=0.15, hands=0.425, bb=(0.075, 0.01)):
    from ablauf_carry import arm_exact
    from lib import chest_frame, fk
    p = OL['st_body'](knee, round(lean, 3), gx, KS_OUT, round(hy, 4))
    O, u, n, x = chest_frame(p, ROOT0)
    f = fk(p, ROOT0)
    m = [(f['upperarmL'][0][i] + f['upperarmR'][0][i]) / 2 for i in range(3)]
    bar = [m[i] - bb[0] * n[i] + bb[1] * u[i] for i in range(3)]
    for sd, sx in (('L', 1), ('R', -1)):
        t = [bar[0] + sx * hands, bar[1], bar[2]]
        p = arm_exact(p, sd, t, [sx * 0.2 - 0.6 * n[0] - u[0], -0.6 * n[1] - u[1], -0.6 * n[2] - u[2]])
    return dict(p, BBx=bar[0], BBy=bar[1], BBz=bar[2])


def gm_bal(lean, by=-0.06, **kw):
    """Gesäß so weit zurück, dass die Stange über der Fußmitte (by) steht."""
    hy = _bis(lambda h: gm_body(lean, h, **kw)['BBy'] - by, -0.20, 0.60)
    return gm_body(lean, round(hy, 4), **kw)


GMP_LEAN = (76.0, 5.0)


def gmp_pose(e):
    e = round(e, 4)
    return gm_bal(GMP_LEAN[0] + (GMP_LEAN[1] - GMP_LEAN[0]) * e)


_GMP, _GMP_KEYS = _updown(gmp_pose, 38, 10, 48)
mv('ex-good-morning-off-pins', _GMP,
   ('Im Power Rack vorgebeugt unter der Langhantel (2 × 20 kg) auf den Sicherheitsablagen in 99 cm: Rumpf 80° vor, Knie '
    '15°, Stange tief auf den hinteren Schultern, Hände 85 cm, Rücken gespannt.',
    {'U16': 'Hüfte streckt, die Stange hebt von den Ablagen.',
     'O': 'Oben: aufrecht, Stange 144 cm.',
     'D68': 'Langsam vorbeugen, bis die Stange auf den Ablagen liegt.'},
    'Rücken gerade, Knie.',
    'Stange schlägt auf die Ablagen.'),
   seq_of(_GMP_KEYS),
   {'cam': [-2.9, -1.3, 2.40], 'target': [0.0, 0.0, 0.80], 'lens': 30},
   props=G.langhantel('BB', scheibe=DB_PLATE) + G.rack(0.0, -0.55, ablage=0.975), ground='floor',
   soll={'A': {'knieR': (15, 3), 'rumpf': (80, 3)}, 'O': {'rumpf': (5, 3)}})


# ---------- #2523 Good Morning (Langhantel) ----------
# Stange hoch auf dem oberen Trapez (5 cm hinter, 6 cm über der Schulterachse), Hände 80 cm, Fersen 35 cm; Rumpf
# 0 → 80° vor, Knie 10 → 20°, Gesäß 25 cm zurück.
GMH_BB = (0.05, 0.06)


def gmh_pose(e):
    e = round(e, 4)
    return gm_body(2.0 + 76.0 * e, -0.05 + 0.27 * e, knee=10.0 + 10.0 * e, gx=0.175, hands=0.40, bb=GMH_BB)


def gmh_poses():
    c = lambda t: 0.5 - 0.5 * math.cos(math.pi * t)
    keys = [(f, 'A' if f == 0 else 'U%d' % f, gmh_pose(c(f / 53))) for f in (0, 11, 21, 32, 42)]
    keys.append((53, 'O', gmh_pose(1.0)))
    keys.append((58, 'O2', gmh_pose(1.0)))
    keys += [(f, 'D%d' % f, gmh_pose(1 - c((f - 58) / 38))) for f in (66, 77, 87)]
    keys.append((96, 'T', gmh_pose(0.0)))
    return timed(keys, 106)


_GMH, _GMH_KEYS = gmh_poses()
mv('ex-goodmorning', _GMH,
   ('Langhantel (2 × 10 kg) hoch auf dem oberen Trapez, Hände 80 cm, Ellbogen unten; Fersen 35 cm, Knie 10°, Rumpf '
    'aufrecht.',
    {'U21': 'Hüfte nach hinten schieben, Rumpf neigt mit geradem Rücken vor.',
     'O': 'Unten: Rumpf 80° vor, Knie 20°, Stange 101 cm über den Zehen.',
     'D77': 'Hüfte nach vorn, aufrichten.',
     'T': 'Oben kurz stehen.'},
    'Rücken gerade, Stange auf dem Rücken, Kopf in Verlängerung.',
    'Rundrücken; Knie beugen tief.'),
   seq_of(_GMH_KEYS),
   {'cam': [-2.7, -2.0, 2.10], 'target': [0.0, 0.05, 0.85], 'lens': 30},
   props=G.langhantel('BB', scheibe=(0.225, 0.045, '#2E7D4F')) + G.rack(0.0, 0.95), ground='floor',
   soll={'A': {'knieR': (10, 3), 'rumpf': (2, 3)}, 'O': {'rumpf': (80, 3), 'knieR': (20, 3)}})


# ---------- #2524 Hamstring Chokes ----------
# Langsitz (long_sit, Hüftgelenke 10 cm), Rumpf aufrecht; rechter Oberschenkel 42° aufgerichtet (Hüfte 132°, mehr gibt
# das Hüftgelenk nicht her), Hände fassen ihn hinten kurz vor dem Knie; das Knie streckt 92 → 10° (bei 92° steht die
# Ferse am Boden), die Fußspitze zeigt zum Kopf.
HC_THIGH = 42.0
HC_LEAN = 0.0


def hc_pose(e):
    from ablauf_calf_raise import long_sit
    from ablauf_carry import arm_exact
    from lib import fk
    e = round(e, 4)
    p = long_sit(0.0, lean=HC_LEAN)
    k = 92.0 + (10.0 - 92.0) * e
    v = lambda a: [0.0, -math.cos(math.radians(a)), math.sin(math.radians(a))]
    p['thighR'] = dir_to('thighR', [0.02] + v(HC_THIGH)[1:])
    p['shinR'] = dir_to('shinR', v(HC_THIGH - k))
    p['footR'] = dir_to('footR', v(HC_THIGH - k + 80.0))
    H, K = fk(p, ROOT0)['thighR']
    for sd, sx in (('L', 1), ('R', -1)):
        t = [K[0] + sx * 0.055 + (H[0] - K[0]) * 0.25, H[1] + (K[1] - H[1]) * 0.75 + 0.03,
             H[2] + (K[2] - H[2]) * 0.75 - 0.065]
        p = arm_exact(p, sd, t, [sx * 0.5, 0.3, -1.0])
    return p


_HC, _HC_KEYS = _updown(hc_pose, 38, 10, 38)
mv('ex-hamstring-chokes', _HC,
   ('Langsitz auf der Matte, linkes Bein gestreckt, Rumpf aufrecht; rechter Oberschenkel 42° aufgerichtet nah an der '
    'Brust, die Hände umfassen ihn hinten; Knie 92°, Ferse am Boden.',
    {'U16': 'Das rechte Knie streckt, der Fuß hebt, Fußspitze zum Kopf.',
     'O': 'Oben: Knie fast gestreckt (10°), Fuß 77 cm hoch; halten.',
     'D64': 'Knie beugen.'},
    'Oberschenkel in den Händen, Rumpf aufrecht.',
    'Rumpf lehnt zurück.'),
   seq_of(_HC_KEYS),
   {'cam': [-2.6, -0.55, 0.60], 'target': [0.0, -0.40, 0.35], 'lens': 32},
   props=[G.matte((0.0, -0.40), 'y')], ground='floor',
   soll={'A': {'knieR': (92, 3), 'huefteR': (132, 3)}, 'O': {'knieR': (10, 3)}})


# ---------- #2525 Hamstring Kicks ----------
# Stand, Sprunggelenke 12,5 cm neben der Mitte; der Arm der Kickseite zeigt gestreckt waagrecht nach vorn, der andere
# waagrecht zur Seite. Das Kickbein schwingt gestreckt nach vorn oben, Hüfte 0 → 110°, Zehen angezogen.
HK_BASE = None


def hk_pose(side, e):
    from ablauf_carry import _arm_len, arm_exact
    global HK_BASE
    e = round(e, 4)
    if HK_BASE is None:
        HK_BASE = OL['st_body'](2.0, 0.0, 0.125, 0.0, 0.0)
    p = dict(HK_BASE)
    sx = 1 if side == 'L' else -1
    for sd in 'LR':
        S = joint(p, 'upperarm' + sd)
        o = 1 if sd == 'L' else -1
        al = _arm_len(sd) - 1e-4
        t = [S[0], S[1] - al, S[2]] if sd == side else [S[0] + o * al, S[1], S[2]]
        p = arm_exact(p, sd, t, [o * 0.3, 0.2, -1.0] if sd == side else [0.0, 0.3, -1.0])
    if e > 0:
        h = math.radians(110.0 * e)
        d = [sx * 0.03 * e, -math.sin(h), -math.cos(h)]
        p['thigh' + side] = dir_to('thigh' + side, d)
        p['shin' + side] = dir_to('shin' + side, d)
        f = math.radians(110.0 * e - 90.0 + 15.0 * (1 - e))
        p['foot' + side] = dir_to('foot' + side, [0.0, -math.sin(f + math.pi), -math.cos(f + math.pi)])
    return p


mv('ex-hamstring-kicks',
   {'A': hk_pose('R', 0.0), 'RM': hk_pose('R', 0.5), 'RT': hk_pose('R', 1.0),
    'B': hk_pose('L', 0.0), 'LM': hk_pose('L', 0.5), 'LT': hk_pose('L', 1.0)},
   ('Stand, Fersen 25 cm; rechter Arm gestreckt waagrecht nach vorn (Hand 145 cm), linker Arm waagrecht zur Seite.',
    {'RT': 'Rechtes Bein gestreckt nach vorn oben gekickt, Hüfte 110°, Zehen angezogen, Fuß unter der Hand.',
     'B': 'Arme wechseln: linker Arm nach vorn, rechter zur Seite.',
     'LT': 'Gespiegelt: linkes Bein zur linken Hand.'},
    'Standbein gestreckt, Rumpf aufrecht.',
    'Rumpf beugt sich dem Fuß entgegen; Knie beugt.'),
   [['A', 'RM', 9], ['RM', 'RT', 8], ['RT', 'RM', 8], ['RM', 'A', 9], ['A', 'B', 14],
    ['B', 'LM', 9], ['LM', 'LT', 8], ['LT', 'LM', 8], ['LM', 'B', 9], ['B', 'A', 14]],
   {'cam': [-3.2, -1.2, 1.10], 'target': [0.0, -0.35, 0.95], 'lens': 30},
   ground='floor',
   soll={'RT': {'huefteR': (110, 3), 'knieR': (0, 3)}, 'LT': {'huefteL': (110, 3), 'knieL': (0, 3)}})


# ---------- #2526 Good Morning an hängender Stange ----------
# Bewegung wie #2522 (gmp_pose); die Stange liegt unten in zwei Kettenschlaufen, die vom oberen Längsholm des Racks
# hängen (Unterkante der Schlaufe 97,5 cm); beim Aufrichten hebt sie heraus, die leeren Schlaufen hängen weiter.
def hbg_props():
    out = G.langhantel('BB', scheibe=DB_PLATE) + G.rack(0.0, -0.55, ablage=0.30)
    y, z0 = -0.06, gmp_pose(0.0)['BBz']
    for sx in (-1, 1):
        x = sx * 0.62
        out += chain_links([x, y, 2.25], [x, y, z0 + 0.05], w=[1.0, 0.0, 0.0])
        for a, b in (([x, y - 0.025, z0 + 0.05], [x, y - 0.025, z0 - 0.016]),
                     ([x, y - 0.025, z0 - 0.016], [x, y + 0.025, z0 - 0.016]),
                     ([x, y + 0.025, z0 - 0.016], [x, y + 0.025, z0 + 0.05])):
            out.append(G.rohr(a, b, 0.008, G.METALL, 0.6))                          # Schlaufe aus Ketten
    return out


mv('ex-hanging-bar-good-morning', _GMP,
   ('Im Power Rack vorgebeugt unter der Langhantel (2 × 20 kg), die in zwei Kettenschlaufen vom oberen Holm hängt '
    '(Stange 99 cm): Rumpf 80° vor, Knie 15°, Stange tief auf den hinteren Schultern, Hände 85 cm.',
    {'U16': 'Hüfte streckt, die Stange hebt aus den Schlaufen.',
     'O': 'Oben: aufrecht, Stange 144 cm, die leeren Schlaufen hängen.',
     'D68': 'Langsam vorbeugen, bis die Stange wieder in den Schlaufen liegt.'},
    'Rücken.',
    'Stange pendelt in den Ketten.'),
   seq_of(_GMP_KEYS),
   {'cam': [-2.9, -1.3, 2.40], 'target': [0.0, 0.0, 0.80], 'lens': 30},
   props=hbg_props(), ground='floor',
   soll={'A': {'knieR': (15, 3), 'rumpf': (80, 3)}, 'O': {'rumpf': (5, 3)}})


# ---------- #2527 Hüftstrecken mit Band ----------
# Stand vor dem hinteren rechten Pfosten des Racks (Pfostenmitte 60 cm vor den Sprunggelenken), rechte Hand am Pfosten;
# Loop-Band (leicht, rot) vom Pfosten auf 10 cm um das rechte Sprunggelenk (Pose-Punkt ANK). Das gestreckte rechte Bein
# geht bis 25° hinter die Senkrechte.
HE_POST = (-0.125, -0.60)


def he_pose(e):
    from ablauf_carry import arm_exact
    from lib import fk
    global HK_BASE
    e = round(e, 4)
    if HK_BASE is None:
        HK_BASE = OL['st_body'](2.0, 0.0, 0.125, 0.0, 0.0)
    p = dict(HK_BASE)
    p = arm_exact(p, 'R', [HE_POST[0] + 0.01, HE_POST[1] + 0.07, 1.20], [-0.6, 0.3, -1.0])
    S = joint(p, 'upperarmL')
    p = arm_exact(p, 'L', [S[0] + 0.06, S[1] - 0.03, S[2] - 0.60], [0.2, 0.3, 0.0])
    if e > 0:
        h = math.radians(25.0 * e)
        d = [-0.01 * e, math.sin(h), -math.cos(h)]
        p['thighR'] = dir_to('thighR', d)
        p['shinR'] = dir_to('shinR', d)
        f = h + math.radians(25.0 * e)
        p['footR'] = dir_to('footR', [0.0, -math.cos(f), -math.sin(f) - 0.05])
    a = fk(p, ROOT0)['shinR'][1]
    return dict(p, ANKx=a[0], ANKy=a[1], ANKz=a[2])


def he_props():
    x, y = HE_POST
    out = G.rack(x + 0.6375, y - 1.1375 + 0.0375, ablage=0.30)
    for dz in (-0.01, 0.01):
        out.append(G.rohr([x, y + 0.04, 0.10 + dz], {'at': 'p:ANK', 'off': [0.0, -0.01, dz]}, 0.006, '#C8283A'))
    return out


_HE, _HE_KEYS = _updown(he_pose, 24, 10, 34)
mv('ex-hip-extension-with-bands', _HE,
   ('Stand 60 cm vor dem Pfosten des Power Racks, rechte Hand am Pfosten; leichtes Loop-Band vom Pfosten (10 cm hoch) um '
    'das rechte Sprunggelenk, leicht gespannt.',
    {'U10': 'Das gestreckte rechte Bein zieht nach hinten.',
     'O': 'Hüfte 25° hinter der Senkrechten, Knie gestreckt; halten.',
     'D55': 'Zurück in den Stand.'},
    'Rumpf aufrecht, Becken.',
    'Hohlkreuz.'),
   seq_of(_HE_KEYS),
   {'cam': [-3.2, -0.50, 0.85], 'target': [0.0, -0.20, 0.75], 'lens': 30},
   props=he_props(), ground='floor',
   soll={'O': {'huefteR': (25, 3), 'knieR': (0, 3), 'rumpf': (0, 3)}})


# ---------- #2528 Hip Hinge mit Langhantel ohne Scheiben ----------
# Fersen 30 cm, Knie 15°; Stange mit gestreckten Armen an den Oberschenkeln (lb_pull), Rumpf 0 → 75° vor, Gesäß 25 cm
# zurück; die Stange gleitet an den Beinen bis unter die Knie.
def hh_pose(e):
    e = round(e, 4)
    return OL['lb_pull'](15.0, 72.0 * e, 0.25 * e, gx=0.26)


def hh_poses():
    c = lambda t: 0.5 - 0.5 * math.cos(math.pi * t)
    keys = [(f, 'A' if f == 0 else 'U%d' % f, hh_pose(c(f / 48))) for f in (0, 10, 19, 29, 38)]
    keys.append((48, 'O', hh_pose(1.0)))
    keys.append((53, 'O2', hh_pose(1.0)))
    keys += [(f, 'D%d' % f, hh_pose(1 - c((f - 53) / 43))) for f in (62, 70, 79, 87)]
    return timed(keys, 96)


_HH, _HH_KEYS = hh_poses()
mv('ex-hip-hinge', _HH,
   ('Fersen 30 cm, Knie 15°; Langhantel (20 kg, ohne Scheiben) im Obergriff 52 cm mit gestreckten Armen an den '
    'Oberschenkeln.',
    {'U19': 'Gesäß nach hinten schieben, Rumpf neigt mit geradem Rücken vor; Stange gleitet an den Oberschenkeln.',
     'O': 'Unten: Rumpf 75° vor, Knie 15°, Stange knapp unter den Knien.',
     'D70': 'Hüfte nach vorn, aufrichten.'},
    'Kniewinkel, Rücken gerade.',
    'Knie beugen weiter (wird Kniebeuge); Rundrücken.'),
   seq_of(_HH_KEYS),
   {'cam': [-3.2, -0.70, 0.95], 'target': [0.0, -0.05, 0.75], 'lens': 30},
   props=G.langhantel('BB', scheibe=None), ground='floor',
   soll={'A': {'knieR': (15, 3)}, 'O': {'rumpf': (75, 3), 'knieR': (15, 3)}})


# ---------- #2529 Hip Lift mit Band ----------
# Brücke wie #2521 (gbr_body), mittig im Power Rack; starkes Loop-Band über den Hüftbeugen (Pose-Punkt BB, 11 cm über
# den Hüftgelenken) zu den Bandhaken links und rechts (10 cm hoch, 120 cm auseinander); die Hände halten das Band
# neben dem Becken (Pose-Punkte HL/HR auf dem Bandstrang).
HL_HOOK = 0.60


def hl_pose(e):
    from ablauf_carry import arm_exact
    e = round(e, 4)
    p = gbr_body(round(0.10 + 0.18 * e, 4), BL_ANK_Y, arms='floor', ax=0.125)
    by, bz = p['BBy'], p['BBz'] - 0.015
    pts = {}
    for sd, sx in (('L', 1), ('R', -1)):
        a = [sx * 0.17, by, bz - 0.03]
        b = [sx * HL_HOOK, by, 0.10]
        t = 0.22
        h = [a[i] + (b[i] - a[i]) * t for i in range(3)]
        p = arm_exact(p, sd, [h[0], h[1] + 0.01, h[2] + 0.01], [sx * 0.6, 0.5, -0.4])
        pts['E' + sd] = a
    pts['BB'] = [0.0, by, bz]
    for k, v in pts.items():
        p.update({k + c: v[i] for i, c in enumerate('xyz')})
    return p


def hl_props(by):
    band = '#6A3FB5'                                   # stark: violett (band.md)
    out = G.rack(0.0, by - 0.55)
    for sx in (-1, 1):
        out.append(G.quader(sx * 0.6375 - 0.0375, sx * 0.6375 + 0.0375, by - 0.30, by + 0.30, 0.0, 0.05, G.SCHWARZ))
        out.append(G.rohr([sx * 0.675, by, 0.10], [sx * (HL_HOOK - 0.03), by, 0.10], 0.012, G.METALL, 0.8))
        for dy in (-0.015, 0.015):
            out.append(G.rohr([sx * HL_HOOK, by + dy, 0.112], {'at': 'p:E' + ('L' if sx > 0 else 'R'), 'off': [0.0, dy, 0.0]},
                              0.006, band))
    for dy in (-0.015, 0.015):
        out.append(G.rohr({'at': 'p:ER', 'off': [0.0, dy, 0.0]}, {'at': 'p:BB', 'off': [-0.08, dy, 0.0]}, 0.006, band))
        out.append(G.rohr({'at': 'p:BB', 'off': [-0.08, dy, 0.0]}, {'at': 'p:BB', 'off': [0.08, dy, 0.0]}, 0.006, band))
        out.append(G.rohr({'at': 'p:BB', 'off': [0.08, dy, 0.0]}, {'at': 'p:EL', 'off': [0.0, dy, 0.0]}, 0.006, band))
    return out


_HL, _HL_KEYS = _updown(hl_pose, 24, 10, 38)
mv('ex-hip-lift-with-band', _HL,
   ('Rückenlage mittig im Power Rack, starkes Loop-Band über den Hüftbeugen, beide Enden an den Bandhaken links und '
    'rechts (10 cm hoch); Knie 90°, Füße flach; die Hände halten das Band neben dem Becken.',
    {'U10': 'Becken gegen das Band heben.',
     'O': 'Oben: Becken 28 cm, das Band ist gedehnt; kurz halten.',
     'D58': 'Senken.'},
    'Schultern, Füße.',
    'Band rutscht zum Bauch.'),
   seq_of(_HL_KEYS),
   {'cam': [-1.4, -3.0, 1.40], 'target': [0.0, -0.50, 0.20], 'lens': 30},
   props=[G.matte((0.0, -0.45), 'y')] + hl_props(hl_pose(0.0)['BBy']), ground='floor',
   soll={'A': {'knieR': (90, 4)}})


# ---------- #2530 Hip Raise liegend ----------
# Wie Glute Bridge (#2521, gbl_pose), länger oben gehalten.
_HRL, _HRL_KEYS = _updown(gbl_pose, 24, 34, 38)
mv('ex-hip-raise-lying', _HRL,
   ('Rückenlage auf der Matte, Arme neben dem Körper, Handflächen unten; Knie 90°, Fersen 25 cm auseinander.',
    {'U10': 'Becken heben.',
     'O': 'Oben: Becken 28 cm, Schulter, Hüfte und Knie fast in einer Linie.',
     'O2': 'Halten.',
     'D74': 'Ablegen.'},
    'Schultern, Füße, Arme.',
    'Hohlkreuz.'),
   seq_of(_HRL_KEYS),
   {'cam': [-3.0, -0.65, 0.40], 'target': [0.0, -0.55, 0.20], 'lens': 32},
   props=[G.matte((0.0, -0.45), 'y')], ground='floor',
   soll={'A': {'knieR': (90, 4)}})


# ---------- #2531 Hip-Thrust-Maschine ----------
# Gerät und Bewegung wie Glute Drive (#2518, gd_pose, gd_props).
mv('ex-hip-thrust-machine', _GD,
   ('An der Hip-Thrust-Maschine: Schulterblätter am Polster (40 cm), Gurt über den Hüftbeugen, Hände an den Griffen; '
    'Füße schulterbreit auf der Plattform, Knie 100°.',
    {'U10': 'Becken steigt, der Hebel hebt mit.',
     'O': 'Oben: Becken 25 cm höher, Knie, Hüfte und Schultern fast in einer Linie.',
     'D54': 'Senken.'},
    'Schultern am Polster, Füße.',
    'Hohlkreuz.'),
   seq_of(_GD_KEYS),
   {'cam': [-2.6, -2.6, 0.90], 'target': [0.0, -0.55, 0.45], 'lens': 30},
   props=gd_props(), ground='none',
   soll={'A': {'knieR': (100, 3)}})


# ---------- #2532 Hip Thrust mit Langhantel ----------
# Wie #2512 (ht_body) mit Langhantel (2 × 20-kg-Bumper) und Stangenpolster über den Hüftbeugen, Hände 60 cm.
def htb_pose(e):
    return ht_body(round(HT_Z0 + (HT_Z1 - HT_Z0) * e, 4), HT_ANK_Y, ('bar', 0.30))


_HTB, _HTB_KEYS = _updown(htb_pose, 24, 14, 38)
mv('ex-hip-thrust', _HTB,
   ('Sitz am Boden, Unterkante der Schulterblätter an der Polsterkante einer quer stehenden Flachbank (44 cm); '
    'Langhantel mit Polster über den Hüftbeugen, Hände 60 cm; Füße flach, Fersen 28 cm; Kinn zur Brust.',
    {'U10': 'Über die Fersen drücken: die Hüfte streckt, der Rumpf schwenkt über die Polsterkante.',
     'O': 'Oben: Rumpf waagrecht auf dem Polster, Schienbeine senkrecht; Gesäß fest.',
     'D54': 'Senken.'},
    'Schulterblätter auf der Kante, Füße, Kopf (Kinn zur Brust).',
    'Hohlkreuz oben; Kopf in den Nacken; Schultern rutschen über die Bank.'),
   seq_of(_HTB_KEYS),
   {'cam': [-2.3, -2.7, 1.05], 'target': [0.0, -0.45, 0.40], 'lens': 32},
   props=ht_bench() + G.langhantel('BB', scheibe=DB_PLATE)
   + [G.rohr({'at': 'p:BB', 'off': [-0.20, 0.0, 0.0]}, {'at': 'p:BB', 'off': [0.20, 0.0, 0.0]}, 0.045, G.POLSTER)],
   ground='none',
   soll={'A': {'huefteR': (81, 3)}, 'O': {'huefteR': (7, 3)}})


# ---------- #2533 Hip Thrust explosiv ----------
# Wie #2532 (htb_pose), explosiv hoch, langsam ab.
_HTX, _HTX_KEYS = _updown(htb_pose, 14, 14, 43)
mv('ex-hipthrust', _HTX,
   ('Sitz am Boden, Schulterblätter an der Polsterkante einer quer stehenden Flachbank (44 cm); Langhantel mit Polster '
    'über den Hüftbeugen, Hände 60 cm; Füße flach, Fersen 28 cm.',
    {'U6': 'Explosiv über die Fersen drücken.',
     'O': 'Oben: Rumpf waagrecht, Becken 52 cm; halten.',
     'D46': 'Langsam senken.'},
    'Schultern auf der Kante, Füße.',
    'Hohlkreuz.'),
   seq_of(_HTX_KEYS),
   {'cam': [-2.3, -2.7, 1.05], 'target': [0.0, -0.45, 0.40], 'lens': 32},
   props=ht_bench() + G.langhantel('BB', scheibe=DB_PLATE)
   + [G.rohr({'at': 'p:BB', 'off': [-0.20, 0.0, 0.0]}, {'at': 'p:BB', 'off': [0.20, 0.0, 0.0]}, 0.045, G.POLSTER)],
   ground='none',
   soll={'A': {'huefteR': (81, 3)}, 'O': {'huefteR': (7, 3)}})


# ---------- #2534 Pferdestand (Horse Stance) ----------
# Sprunggelenke 50 cm neben der Mitte, Fußspitzen 20° außen, Rumpf 10° vor; Knie 2 → 115° (Becken 82 → 25 cm), Knie
# zeigen über die Fußspitzen. Hände vor der Brust zusammen.
HS_Z = (0.82, 0.247)                     # Knie 2° bzw. 115°
def hs_body(hz, lean=10.0):
    from ablauf_carry import arm_exact
    from ablauf_lib import ankle_to, body
    from lib import chest_frame
    p = body((0.0, 0.0, hz), lean, head=-lean * 0.6)
    o = math.radians(20.0)
    for sd, sx in (('L', 1), ('R', -1)):
        p = ankle_to(p, sd, [sx * 0.50, 0.0, 0.088], pole=(sx * 0.9, -0.45, 0.1),
                     foot=[sx * math.sin(o), -math.cos(o), -0.22])
    O, u, n, x = chest_frame(p, ROOT0)
    S = [(joint(p, 'upperarmL')[i] + joint(p, 'upperarmR')[i]) / 2 for i in range(3)]
    for sd, sx in (('L', 1), ('R', -1)):
        t = [S[i] + 0.27 * n[i] - 0.17 * u[i] + sx * 0.01 * x[i] for i in range(3)]
        p = arm_exact(p, sd, t, [sx * 0.8 * x[i] - 0.6 * u[i] for i in range(3)])
    return p


def hs_pose(e):
    return hs_body(round(HS_Z[0] + (HS_Z[1] - HS_Z[0]) * e, 4))


_HS, _HS_KEYS = _updown(hs_pose, 48, 48, 36)
mv('ex-horse-stance-side-splits', _HS,
   ('Fersen 100 cm auseinander, Fußspitzen 20° außen, Hände vor der Brust zusammen.',
    {'U20': 'Absenken, die Knie gehen nach außen über die Fußspitzen.',
     'O': 'Unten: Knie 115°, Becken 25 cm, Rumpf 10° vor; halten.',
     'D110': 'Aufrichten.'},
    'Füße, Rumpf.',
    'Knie nach innen.'),
   seq_of(_HS_KEYS),
   {'cam': [-1.0, -3.2, 0.80], 'target': [0.0, 0.0, 0.55], 'lens': 30},
   ground='floor',
   soll={'O': {'knieR': (115, 3), 'knieL': (115, 3), 'rumpf': (10, 3)}})


# ---------- #2535 Hyperextensions auf der Flachbank ----------
# Bauchlage auf der Flachbank (Polster 44 cm, lang in y), Hüftgelenke 54 cm knapp hinter der Polsterkante, Beine fast
# waagrecht auf dem Polster; der Rumpf hängt 35° unter die Waagrechte und hebt bis waagrecht; Arme vor der Brust
# verschränkt. Die Partnerfigur (grau) steht hinter der Bank vorgebeugt und drückt die Unterschenkel aufs Polster.
GA = _load('ablauf_gang')
HN_BENCH_Y = 0.56
HN_LEAN = (113.1, 81.0)                         # gemessen Hüfte 35° bzw. 0° (Beine 4° geneigt)


def hn_partner():
    from ablauf_carry import arm_exact
    q = OL['st_body'](35.0, 62.0, 0.15, 10.0)
    q = dict(q, dy=q['dy'] + 1.42)
    for sd, sx in (('L', 1), ('R', -1)):
        q = arm_exact(q, sd, [sx * 0.10, 0.74, 0.535], [sx * 0.7, 0.3, -0.5])
    return GA['partner_points'](q)


HN_PARTNER = None


def hn_pose(e):
    from ablauf_lib import body
    global HN_PARTNER
    e = round(e, 4)
    if HN_PARTNER is None:
        HN_PARTNER = hn_partner()
    lean = HN_LEAN[0] + (HN_LEAN[1] - HN_LEAN[0]) * e
    p = body((0.0, 0.0, 0.54), lean, head=lean - 20.0)
    for sd, sx in (('L', 1), ('R', -1)):
        d = [sx * 0.02, 1.0, -0.07]
        p['thigh' + sd] = dir_to('thigh' + sd, d)
        p['shin' + sd] = dir_to('shin' + sd, d)
        p['foot' + sd] = dir_to('foot' + sd, [0.0, 0.55, -0.6])
    p = CF['bf_arms'](p, 0.0)
    return dict(p, **HN_PARTNER)


_HN, _HN_KEYS = _updown(hn_pose, 38, 10, 38)
mv('ex-hyperextensions-with-no-hyperextension-bench', _HN,
   ('Bauchlage auf der Flachbank, Becken am Polsterende, Beine auf dem Polster; eine Partnerin oder ein Partner hält die '
    'Unterschenkel; der Oberkörper hängt 35° unter der Waagrechten, Arme vor der Brust verschränkt.',
    {'U16': 'Rücken gerade, Hüfte streckt, der Oberkörper hebt.',
     'O': 'Oben: Oberkörper waagrecht in Linie mit den Beinen.',
     'D64': 'Senken.'},
    'Beine, Rücken gerade.',
    'Über die Waagrechte hinaus; Schwung.'),
   seq_of(_HN_KEYS),
   {'cam': [-3.2, -0.40, 0.85], 'target': [0.0, 0.25, 0.55], 'lens': 30},
   props=G.flachbank(0.0, HN_BENCH_Y) + GA['partner_props'](), ground='none',
   soll={'A': {'huefteR': (35, 3)}, 'O': {'huefteR': (0, 3)}})


# ---------- #2536 Hyperextensions (45°-Bank) ----------
# Gerät und Haltung wie #2494 (hx_pose, hx_props); Start unten mit Hüfte 90° (gemessen), heben bis in die Beinlinie.
HY_FLEX = 80.77                                 # gemessen Hüfte 90°


def hy_pose(e):
    return hx_pose(HY_FLEX * round(1.0 - e, 4))


_HY, _HY_KEYS = _updown(hy_pose, 34, 10, 43)
mv('ex-hyperextensions', _HY,
   ('An der 45°-Hyperextensionsbank: Fersen unter der Rolle, Beine gestreckt, Polsterkante in der Leiste; der Rumpf '
    'hängt nach vorn unten (Hüfte 90°), Arme vor der Brust gekreuzt.',
    {'U14': 'Hüfte streckt, der Rumpf schwenkt um die Polsterkante.',
     'O': 'Oben: Rumpf in Verlängerung der Beine (45° zum Boden).',
     'D62': 'Senken.'},
    'Beine, Fersen unter der Rolle, Rücken gerade.',
    'Überstrecken über die Beinlinie; Schwung.'),
   seq_of(_HY_KEYS),
   {'cam': [-3.2, -1.0, 1.10], 'target': [0.0, -0.10, 0.80], 'lens': 32},
   props=hx_props(_HX['A']), ground='none',
   soll={'A': {'huefteR': (90, 3)}, 'O': {'rumpf': (45, 2), 'huefteR': (0, 3)}})


# ---------- #2537 Kettlebell Swing ----------
# Ablauf wie #2488 (ks2_poses), die Kettlebell steht zu Beginn 30 cm vor den Zehen; mit gestreckten Armen braucht das
# Ansetzen Knie KSW_SK.
KSW_C = (0.0, -0.47, KS_R)
KSW_SK = 87.96                                 # ks_floor_knee(60, KSW_C, 30)
_KSW, _KSW_KEYS = ks2_poses(ks_floor(KSW_SK, 60.0, KSW_C, 30.0))
mv('ex-kb-swing', _KSW,
   ('Fersen 45 cm, Fußspitzen 10° außen; Kettlebell 16 kg 30 cm vor den Zehen am Boden. Hüftbeuge, Rumpf 60° vor, '
    'beide Hände am Henkel (Obergriff), Kettlebell zum Körper gekippt.',
    {'H': 'Ansetzen: die Kettlebell schwingt zwischen die Beine zurück.',
     'B': 'Zurückschwingen: Unterarme an den Oberschenkelinnenseiten, Rumpf 70° vor, Knie 25°, Hüfte 35 cm zurück.',
     'D1': 'Hüftstoß: Hüfte und Knie strecken explosiv, Gesäß fest; Arme gestreckt und locker.',
     'T1': 'Oben: Körper aufrecht, Kettlebell auf Schulterhöhe, Boden der Kettlebell nach vorn.',
     'F1': 'Fallen: erst wenn die Unterarme die Hüfte erreichen, beugt die Hüfte.',
     'H2': 'Nach dem Satz zurück auf den Boden vor die Füße.'},
    'Arme gestreckt, Rücken gerade, Fersen am Boden.',
    'Hocke statt Hüftbeuge; Arme heben die Kettlebell; Hohlkreuz oben.'),
   seq_of(_KSW_KEYS),
   {'cam': [-4.0, -0.6, 1.00], 'target': [0.0, -0.20, 0.85], 'lens': 32},
   props=ks_props(), ground='none',
   soll={'S': {'rumpf': (60, 3)}, 'B': {'rumpf': (70, 4), 'knieR': (25, 3)}, 'T1': {'knieR': (2, 3)}})


# ---------- #2538 Kreuzheben mit Kettlebell ----------
# Kettlebell 24 kg (grün) mittig zwischen den Fußgewölben (Fersen 35 cm), Henkel quer. Die gestreckten Arme hängen
# senkrecht über dem Henkel (Linie KD_Y); unten Rumpf 55° vor, Becken 20 cm zurück, das Knie so tief, dass die Hände
# den Henkel am Boden erreichen (KD_K). Die Kugel hängt immer senkrecht unter dem Henkel.
KD_Y = -0.05
KD_GREEN = '#2E7D4F'


def kd_body(knee, lean, hy):
    return OL['st_body'](knee, lean, 0.175, 10.0, hy)


def kd_hands(p, y=KD_Y):
    from ablauf_carry import _arm_len, arm_exact
    for sd, sx in (('L', 1), ('R', -1)):
        S = joint(p, 'upperarm' + sd)
        x = sx * KS_GX
        L = _arm_len(sd) - 1e-4
        z = S[2] - math.sqrt(max(L * L - (x - S[0]) ** 2 - (y - S[1]) ** 2, 0.0))
        p = arm_exact(p, sd, [x, y, z], [sx * 0.6, 0.3, 0.0])
    gl, gr = ks_grips(p)
    h = [(gl[i] + gr[i]) / 2 for i in range(3)]
    return ks_set(p, [h[0], h[1], h[2] - KS_DROP], h)


def kd_handle_z(knee, lean=55.0, hy=0.20):
    from ablauf_carry import _arm_len
    S = joint(kd_body(knee, lean, hy), 'upperarmR')
    L = _arm_len('R') - 1e-4
    return S[2] - math.sqrt(max(L * L - (-KS_GX - S[0]) ** 2 - (KD_Y - S[1]) ** 2, 0.0))


KD_K = 89.78                                   # Hände am Henkel am Boden (Henkel 31,5 cm)


def kd_pose(e):
    e = round(e, 4)
    return kd_hands(kd_body(KD_K + (2.0 - KD_K) * e, 55.0 * (1 - e), 0.20 * (1 - e)), KD_Y - 0.11 * e)


def kd_stand():
    """Stand ohne Kettlebell, Arme hängen; die Kugel steht am Boden."""
    p = kd_body(2.0, 0.0, 0.0)
    for sd in 'LR':
        p = OL['kb_hang_arm'](p, sd, 0.0, 0.20)
    h = [0.0, KD_Y, KS_R + KS_DROP]
    p = {k: v for k, v in p.items() if not k.startswith('KB')}
    q = dict(p, KBRx=0.0, KBRy=KD_Y, KBRz=KS_R)
    return dict(q, KHAx=-0.075, KHAy=KD_Y, KHAz=h[2], KHBx=0.075, KHBy=KD_Y, KHBz=h[2])


def kd_poses():
    c = lambda t: 0.5 - 0.5 * math.cos(math.pi * t)
    A = kd_stand()
    keys = [(0, 'A', A), (15, 'G1', lerp_kd(A, kd_pose(0.0), 0.5)), (29, 'G', kd_pose(0.0))]
    keys += [(f, 'U%d' % f, kd_pose(c((f - 29) / 29))) for f in (36, 43, 51)]
    keys += [(58, 'O', kd_pose(1.0)), (67, 'O2', kd_pose(1.0))]
    keys += [(f, 'D%d' % f, kd_pose(1 - c((f - 67) / 29))) for f in (74, 81, 89)]
    keys.append((96, 'G2', kd_pose(0.0)))
    return timed(keys, 120)


def lerp_kd(a, b, t):
    p = OL['lerp_pose'](a, b, t)
    return dict(p, **{k: b[k] for k in b if k.startswith('KB') or k.startswith('KH')})


_KD, _KD_KEYS = kd_poses()
mv('ex-kettlebell-deadlifts', _KD,
   ('Fersen 35 cm; Kettlebell 24 kg mittig zwischen den Fußgewölben, Henkel quer.',
    {'G': 'Hüfte zurück, Rumpf 55° vor, Knie beugen, bis beide Hände den Henkel fassen (Obergriff, Hände nebeneinander).',
     'U43': 'Aufrichten: der Henkel steigt nah an den Beinen.',
     'O': 'Oben: aufrecht, die Kettlebell hängt vor den Oberschenkeln.',
     'D81': 'Absetzen.',
     'G2': 'Loslassen und aufrichten.'},
    'Rücken gerade, Arme gestreckt.',
    'Rundrücken; Kettlebell schwingt.'),
   seq_of(_KD_KEYS),
   {'cam': [-3.4, -0.80, 0.85], 'target': [0.0, -0.05, 0.65], 'lens': 32},
   props=ks_props(KD_GREEN), ground='none',
   soll={'G': {'rumpf': (55, 3), 'ellbogenR': (2, 3)}, 'O': {'knieR': (2, 3)}})


# ---------- #2539 Einbeiniges Kreuzheben mit Kettlebell ----------
# Stand auf dem rechten Bein (Sprunggelenk unter dem rechten Hüftgelenk, Knie 15° über die Beckenhöhe gesucht); der
# Rumpf kippt um das Standbein, das linke Bein bleibt gestreckt in der Rumpflinie. Kettlebell 16 kg in der rechten Hand,
# der Arm hängt senkrecht unter der Schulter; die Kugel hängt unter dem Henkel (Pose-Punkte KBR, KHA, KHB).
SK_ANK = (-0.085, 0.0, 0.088)


def sk_build(lean, hz, back):
    from ablauf_lib import ankle_to, body
    p = body((0.0, back, hz), lean, head=lean * 0.8)
    p = ankle_to(p, 'R', list(SK_ANK), pole=(0.0, -1.0, 0.0))
    a = math.radians(lean)
    d = [0.02 * math.cos(a), math.sin(a), -math.cos(a)]
    for b in ('thigh', 'shin'):
        p[b + 'L'] = dir_to(b + 'L', d)
    p['footL'] = dir_to('footL', [0.0, -0.35 * math.cos(a) - 0.2, -1.0 + 0.6 * math.sin(a)])
    return p


def sk_hold(p):
    from ablauf_carry import _arm_len, _grip, arm_exact
    S = joint(p, 'upperarmR')
    p = arm_exact(p, 'R', [S[0] + 0.01, S[1], S[2] - _arm_len('R') + 1e-4], [-0.6, 0.3, 0.0])
    S = joint(p, 'upperarmL')
    p = arm_exact(p, 'L', [S[0] + 0.03, S[1] - 0.05, S[2] - _arm_len('L') + 0.04], [0.6, 0.3, 0.0])
    h = _grip(p, 'R')
    return dict(p, KBRx=h[0], KBRy=h[1], KBRz=h[2] - KS_DROP, KHAx=h[0] - 0.075, KHAy=h[1], KHAz=h[2],
                KHBx=h[0] + 0.075, KHBy=h[1], KHBz=h[2])


def sk_at(lean, back):
    import messung
    hz = _bis(lambda z: messung.winkel(sk_build(lean, z, back), ROOT0)[0]['knieR'] - 15.0, 0.75, 0.97)
    return sk_hold(sk_build(lean, round(hz, 4), back))


SK_LEAN = 76.0                                  # Kugel 8 cm über dem Boden


def sk_pose(e):
    e = round(e, 4)
    return sk_at(SK_LEAN * e, 0.10 * e)


def sk_poses():
    c = lambda t: 0.5 - 0.5 * math.cos(math.pi * t)
    keys = [(f, 'A' if f == 0 else 'U%d' % f, sk_pose(c(f / 43))) for f in (0, 9, 17, 26, 34)]
    keys.append((43, 'O', sk_pose(1.0)))
    keys += [(f, 'D%d' % f, sk_pose(1 - c((f - 43) / 43))) for f in (52, 60, 69, 77)]
    keys.append((86, 'T', sk_pose(0.0)))
    return timed(keys, 96)


_SK, _SK_KEYS = sk_poses()
mv('ex-kettlebell-one-legged-deadlift', _SK,
   ('Stand auf dem rechten Bein, Knie 15°; Kettlebell 16 kg in der rechten Hand am Henkel neben dem Oberschenkel.',
    {'U17': 'Rumpf neigt vor, das linke Bein geht gestreckt nach hinten; die Kettlebell sinkt senkrecht unter der '
            'Schulter.',
     'O': 'Unten: Rumpf 78° vor, linkes Bein in der Rumpflinie; Kugel 8 cm über dem Boden.',
     'D60': 'Aufrichten.',
     'T': 'Oben kurz stehen.'},
    'Becken waagrecht, rechter Fuß.',
    'Becken dreht.'),
   seq_of(_SK_KEYS),
   {'cam': [-3.4, -1.0, 1.00], 'target': [0.0, 0.05, 0.75], 'lens': 32},
   props=ks_props(), ground='none',
   soll={'A': {'knieR': (15, 2)}, 'O': {'knieR': (15, 2), 'rumpf': (78, 3), 'knieL': (0, 3)}})


# ---------- #2540 Sumo-Kreuzheben mit Kettlebell ----------
# Wie #2538 (kd_hands), Fersen 75 cm, Fußspitzen 40° außen (st_body x 0,375); die Kugel passt zwischen die Beine, der
# Henkel steigt senkrecht über KD_Y. Unten Rumpf 30° vor, Knie so tief, dass die gestreckten Arme den Henkel fassen.
def ksd_body(knee, lean, hy):
    return OL['st_body'](knee, lean, 0.375, 40.0, hy)


def ksd_handle_z(knee, lean=30.0, hy=0.08):
    from ablauf_carry import _arm_len
    S = joint(ksd_body(knee, lean, hy), 'upperarmR')
    L = _arm_len('R') - 1e-4
    return S[2] - math.sqrt(max(L * L - (-KS_GX - S[0]) ** 2 - (KD_Y - S[1]) ** 2, 0.0))


KSD_K, KSD_HY = 106.51, 0.08                   # Hände am Henkel am Boden


def ksd_pose(e):
    e = round(e, 4)
    return kd_hands(ksd_body(KSD_K + (2.0 - KSD_K) * e, 30.0 * (1 - e), KSD_HY * (1 - e)))


def ksd_stand():
    p = ksd_body(2.0, 0.0, 0.0)
    for sd in 'LR':
        p = OL['kb_hang_arm'](p, sd, 0.0, 0.20)
    h = KS_R + KS_DROP
    p = {k: v for k, v in p.items() if not k.startswith('KB')}
    return dict(p, KBRx=0.0, KBRy=KD_Y, KBRz=KS_R, KHAx=-0.075, KHAy=KD_Y, KHAz=h, KHBx=0.075, KHBy=KD_Y, KHBz=h)


def ksd_poses():
    c = lambda t: 0.5 - 0.5 * math.cos(math.pi * t)
    A = ksd_stand()
    keys = [(0, 'A', A), (17, 'G1', lerp_kd(A, ksd_pose(0.0), 0.5)), (34, 'G', ksd_pose(0.0))]
    keys += [(f, 'U%d' % f, ksd_pose(c((f - 34) / 29))) for f in (41, 48, 56)]
    keys += [(63, 'O', ksd_pose(1.0)), (73, 'O2', ksd_pose(1.0))]
    keys += [(f, 'D%d' % f, ksd_pose(1 - c((f - 73) / 24))) for f in (79, 85, 91)]
    keys.append((97, 'G2', ksd_pose(0.0)))
    return timed(keys, 121)


_KSD, _KSD_KEYS = ksd_poses()
mv('ex-kettlebell-sumo-deadlift', _KSD,
   ('Fersen 75 cm, Fußspitzen 40° außen; Kettlebell 24 kg mittig zwischen den Füßen.',
    {'G': 'Absenken: Knie nach außen über die Füße, Rumpf 30° vor; beide Hände fassen den Henkel.',
     'U48': 'Aufrichten, der Henkel steigt senkrecht.',
     'O': 'Oben: Gesäß fest, die Kettlebell hängt zwischen den Beinen.',
     'D85': 'Absetzen.',
     'G2': 'Loslassen und aufrichten.'},
    'Knie über den Füßen, Brust hoch.',
    'Knie nach innen.'),
   seq_of(_KSD_KEYS),
   {'cam': [-1.7, -3.0, 0.90], 'target': [0.0, -0.05, 0.60], 'lens': 32},
   props=ks_props(KD_GREEN), ground='none',
   soll={'G': {'rumpf': (30, 3), 'ellbogenR': (2, 3)}, 'O': {'knieR': (2, 3)}})


# ---------- #2541 Kickstand-RDL ----------
# Wie Hip Hinge (#2528, lb_pull: Stange mit gestreckten Armen über der Fußmitte), Langhantel 2 × 10 kg (Ø 33 cm). Der
# linke Fuß steht nur auf dem Ballen (Pose-Punkt-frei über ankle_to): Ballen 20 cm hinter der rechten Ferse und 15 cm
# links vom rechten Fuß, Fuß steil.
KK_BALL = (0.025, 0.26, 0.030)
KK_PLATE = (0.165, 0.035, '#2E7D4F')


def kk_pose(e):
    from ablauf_lib import ankle_to
    e = round(e, 4)
    p = OL['lb_pull'](15.0, 72.0 * e, 0.25 * e, gx=0.26)
    a = math.radians(60.0)
    d = [0.0, -math.cos(a), -math.sin(a)]
    t = [KK_BALL[i] - 0.15 * d[i] for i in range(3)]
    return ankle_to(p, 'L', t, pole=(0.1, -1.0, 0.0), foot=d)


def kk_poses():
    c = lambda t: 0.5 - 0.5 * math.cos(math.pi * t)
    keys = [(f, 'A' if f == 0 else 'U%d' % f, kk_pose(c(f / 53))) for f in (0, 11, 21, 32, 42)]
    keys.append((53, 'O', kk_pose(1.0)))
    keys += [(f, 'D%d' % f, kk_pose(1 - c((f - 53) / 43))) for f in (62, 70, 79, 87)]
    keys.append((96, 'T', kk_pose(0.0)))
    return timed(keys, 106)


_KK, _KK_KEYS = kk_poses()
mv('ex-kickstand-rdl', _KK,
   ('Rechter Fuß flach, Knie 15°; linker Fuß 20 cm hinter der rechten Ferse und 15 cm seitlich, nur auf dem Ballen. '
    'Langhantel 2 × 10 kg mit gestreckten Armen an den Oberschenkeln, Obergriff 52 cm.',
    {'U21': 'Wie das rumänische Kreuzheben auf dem rechten Bein: Hüfte zurück, Rumpf neigt vor, Stange gleitet an den '
            'Beinen.',
     'O': 'Unten: Rumpf 75° vor, Stange unter den Knien; der linke Fuß bleibt auf dem Ballen.',
     'D70': 'Aufrichten.',
     'T': 'Oben kurz stehen.'},
    'Becken waagrecht, linker Fuß.',
    'Becken dreht auf.'),
   seq_of(_KK_KEYS),
   {'cam': [-3.2, -1.0, 0.95], 'target': [0.0, 0.0, 0.70], 'lens': 30},
   props=G.langhantel('BB', scheibe=KK_PLATE), ground='none',
   soll={'A': {'knieR': (15, 3)}, 'O': {'rumpf': (75, 3), 'knieR': (15, 3)}})


# ---------- #2542 Kickbacks im Vierfüßlerstand ----------
# Vierfüßlerstand (quad_stance, Rumpf 77° geneigt); ein Knie zieht zur Brust (Hüfte 120° zum Rumpf, Knie 120°), dann
# streckt das Bein gestreckt waagrecht nach hinten; erst rechts, dann links.
def kq_leg(sd, hip, knee, foot=None):
    from ablauf_hip_abduction import QA_LEAN, quad_stance
    p = quad_stance(0)
    if hip is None:
        return p
    sx = 1 if sd == 'L' else -1
    tt = math.radians(-QA_LEAN + hip)
    ts = tt - math.radians(knee)
    d = lambda a: [0.0, -math.sin(a), -math.cos(a)]
    p['thigh' + sd] = dir_to('thigh' + sd, [sx * 0.02] + d(tt)[1:])
    p['shin' + sd] = dir_to('shin' + sd, d(ts))
    f = foot if foot is not None else ts + math.radians(30.0)
    p['foot' + sd] = dir_to('foot' + sd, d(f))
    return p


def kq_set(sd):
    from ablauf_hip_abduction import QA_LEAN
    tuck = kq_leg(sd, 116.0, 120.0, foot=math.radians(-77.0 + 116.0 - 120.0 + 5.0))
    return {'T': tuck, 'M': kq_leg(sd, 30.0, 60.0), 'E': kq_leg(sd, QA_LEAN - 94.0, 0.0),
            'R': kq_leg(sd, 45.0, 95.0)}


def kq_poses():
    from ablauf_hip_abduction import quad_stance
    A = quad_stance(0)
    keys = []
    for sd, f0 in (('R', 0), ('L', 53)):
        q = kq_set(sd)
        keys += [(f0, 'A' if sd == 'R' else 'B', A), (f0 + 10, 'T' + sd, q['T']), (f0 + 17, 'M' + sd, q['M']),
                 (f0 + 24, 'E' + sd, q['E']), (f0 + 38, 'H' + sd, q['E']), (f0 + 45, 'R' + sd, q['R'])]
    return timed(keys, 106)


_KQ, _KQ_KEYS = kq_poses()
mv('ex-kneeling-kickbacks', _KQ,
   ('Vierfüßlerstand auf der Matte: Hände unter den Schultern, Knie unter der Hüfte, Rücken waagrecht.',
    {'TR': 'Rechtes Knie zieht zur Brust.',
     'ER': 'Das Bein streckt gestreckt nach hinten bis waagrecht; Fuß 50 cm hoch.',
     'HR': 'Kurz halten.',
     'RR': 'Zurück in den Vierfüßlerstand.',
     'TL': 'Dasselbe links.'},
    'Rücken und Becken waagrecht.',
    'Hohlkreuz.'),
   seq_of(_KQ_KEYS),
   {'cam': [-2.6, -0.6, 0.75], 'target': [0.0, 0.05, 0.40], 'lens': 30},
   props=[G.matte((0.0, -0.05), laengs='y')], ground='floor',
   soll={'TR': {'huefteR': (120, 4), 'knieR': (120, 3)}, 'ER': {'knieR': (0, 3)},
         'TL': {'huefteL': (120, 4)}})


# ---------- #2543 Superman im Vierfüßlerstand ----------
# Wie Bird Dog (#2043, bird_dog), aber Bein waagrecht auf Hüfthöhe (kq_leg, Hüfte = Rumpfneigung − 90°) und Arm
# gestreckt waagrecht nach vorn mit dem Daumen oben (Unterarm 90° nach außen gedreht).
AR = _load('ablauf_anti_rotation')
CA = _load('ablauf_carry')
AB = _load('ablauf_hip_abduction')


def ksm_pose(leg):
    from ablauf_hip_abduction import QA_LEAN
    arm = 'L' if leg == 'R' else 'R'
    p = AR['bird_dog'](arm, None)
    q = kq_leg(leg, QA_LEAN - 90.0, 0.0)
    for b in ('thigh', 'shin', 'foot'):
        p[b + leg] = q[b + leg]
    return CA['twist_arms'](p, 90.0, arm)


def ksm_poses():
    from ablauf_hip_abduction import quad_stance
    A = quad_stance(0)
    keys = []
    for leg, f0 in (('R', 0), ('L', 72)):
        S = ksm_pose(leg)
        keys += [(f0, 'A' if leg == 'R' else 'B', A), (f0 + 24, 'S' + leg, S), (f0 + 62, 'H' + leg, S)]
    return timed(keys, 144)


_KSM, _KSM_KEYS = ksm_poses()
mv('ex-kneeling-superman', _KSM,
   ('Vierfüßlerstand auf der Matte: Hände unter den Schultern, Knie unter der Hüfte, Rücken waagrecht.',
    {'SR': 'Rechtes Bein gestreckt waagrecht nach hinten auf Hüfthöhe, linker Arm gestreckt waagrecht nach vorn, '
           'Daumen oben.',
     'HR': 'Halten, dann zurück.',
     'SL': 'Andere Seite: linkes Bein und rechter Arm.',
     'HL': 'Halten, dann zurück.'},
    'Becken waagrecht, Rücken flach.',
    'Becken dreht; Hohlkreuz.'),
   seq_of(_KSM_KEYS),
   {'cam': [-2.6, -0.6, 0.75], 'target': [0.0, -0.05, 0.45], 'lens': 30},
   props=[G.matte((0.0, -0.05), laengs='y')], ground='floor',
   soll={'SR': {'knieR': (0, 3), 'ellbogenL': (0, 3)}, 'SL': {'knieL': (0, 3), 'ellbogenR': (0, 3)}})


# ---------- #2544 Seitschritt mit Miniband (Lateral Walk) ----------
# Halbe Hocke wie Monster Walk (#1868, Becken über body, Sprunggelenke über ankle_to), Rumpf 30° vor, Knie 60°
# (Schienbein 25° vor, Oberschenkel 35° vor): Sprunggelenke 9 cm vor den Hüftgelenken, Hüftgelenke 82 cm. Seitschritt
# rechts 40 cm (Sprunggelenke 30 → 70 cm), Nachziehen links; Becken geht je Halbschritt 20 cm mit.
LW_LEAN = 30.0
LW_AY = -0.088
LW_HZ = 0.808


def lw_pose(xb, feet, swing=None, hz=LW_HZ):
    from ablauf_lib import ankle_to, body, hand_body
    p = body((xb, 0.0, hz), LW_LEAN, head=40)
    for sd, sx in (('L', 1), ('R', -1)):
        x, z = feet[sd], 0.088
        if swing and swing[0] == sd:
            u = swing[1]
            x = swing[2] + (swing[3] - swing[2]) * u
            z += 0.04 * math.sin(math.pi * u)
        p = ankle_to(p, sd, [x, LW_AY, z], (sx * 0.15, -1, 0))
    for sd in 'LR':
        p = hand_body(p, sd, (0.30, -0.02, 0.04), (-0.2, -0.4, 1), hand=(0.15, 0.0, -1))
    return p


def lw_poses():
    feet, xb, f = {'L': 0.15, 'R': -0.15}, 0.0, 0
    keys = [(0, 'A', lw_pose(xb, feet))]
    plan = [('R', -0.4), ('L', -0.4)] * 2 + [('L', 0.4), ('R', 0.4)] * 2
    for i, (sd, dx) in enumerate(plan):
        x0 = feet[sd]
        for k, u in ((1, 1 / 3), (2, 2 / 3)):
            keys.append((f + 6 * k, 'W%d%d' % (i, k), lw_pose(xb + dx / 2 * u, feet, (sd, u, x0, x0 + dx))))
        feet = dict(feet, **{sd: x0 + dx})
        xb += dx / 2
        f += 18
        if f < 144:
            keys.append((f, 'S%d' % i, lw_pose(xb, feet)))
    return timed(keys, 144)


_LW, _LW_KEYS = lw_poses()
mv('ex-lateral-walk', _LW,
   ('Halbe Hocke mit Miniband knapp über den Knien: Sprunggelenke 30 cm auseinander, Knie 60°, Rumpf 30° vor, Hände '
    'vor der Brust.',
    {'S0': 'Rechter Fuß setzt 40 cm nach rechts (Abstand 70 cm), das Band dehnt sich.',
     'S1': 'Linker Fuß zieht 40 cm nach (Abstand 30 cm); zwei Doppelschritte nach rechts.',
     'S5': 'Dann zwei Doppelschritte zurück nach links.'},
    'Beckenhöhe, Fußspitzen nach vorn.',
    'Aufrichten; Füße schleifen; Knie fallen nach innen.'),
   seq_of(_LW_KEYS),
   {'cam': [-0.6, -3.6, 0.80], 'target': [-0.40, 0.0, 0.55], 'lens': 30},
   props=AB['miniband'](_LW['A'], 'thighL', 'thighR', 1, 0.05, 0.064), ground='clamp',
   soll={'A': {'knieR': (60, 3), 'knieL': (60, 3), 'rumpf': (30, 2), 'fussabstand': (30, 1)},
         'S0': {'fussabstand': (70, 1)}, 'S1': {'fussabstand': (30, 1)}})


# ---------- #2545 Kreuzheben an der Hebelmaschine ----------
# Wie Trap-Bar-Kniebeuge (#ablauf_squat tb_pose: Schultern über den Griffen, Neutralgriff neben der Fußmitte, Arme
# gestreckt), auf einer Plattform 5 cm (Pose dz). Unten Knie 85°, Rumpf 45°; oben Stand. Die Griffe sitzen an zwei
# Hebelarmen, die hinter der Figur am Boden lagern (Achse LV_AX, auf gleichem Abstand zu den Griffen unten und oben).
SQ = _load('ablauf_squat')
LV_PL = 0.05
LV_LOW, LV_TOP = (85.0, 45.0), (2.0, 0.0)
LV_GX = 0.30
LV_HY = (-0.08, 0.05)     # Griffe unten über dem Vorfuß, oben 5 cm hinter den Sprunggelenken
LV_AX, LV_R = (1.932, 0.12), 2.036


def lv_body(knee, lean, hy):
    """Becken so weit verschoben, dass das rechte Schultergelenk senkrecht über y = hy liegt."""
    lo, hi = -0.6, 0.4
    p = None
    for _ in range(30):
        m = (lo + hi) / 2
        p = SQ['sq_body'](knee, lean, m, x=SQ['TB_X'], out=0.0)
        lo, hi = (lo, m) if joint(p, 'upperarmR')[1] > hy else (m, hi)
    return p


def lv_at(knee, lean, hy):
    from ablauf_carry import _arm_len
    arm = _arm_len('R') - 1e-4
    p = lv_body(knee, lean, hy)
    sh = joint(p, 'upperarmR')
    z = sh[2] - math.sqrt(arm ** 2 - (LV_GX + sh[0]) ** 2)
    for sd, sx in (('L', 1), ('R', -1)):
        p = OL['arm_exact'](p, sd, [sx * LV_GX, hy, z], [sx * 0.3, 0.2, -1.0])
    return dict(p, dz=p.get('dz', 0.0) + LV_PL, TBx=0.0, TBy=hy, TBz=z + LV_PL)


def lv_arc(z):
    return LV_AX[0] - math.sqrt(LV_R ** 2 - (z - LV_AX[1]) ** 2)


def lv_pose(e):
    e = round(e, 4)
    k, l = [LV_LOW[i] + (LV_TOP[i] - LV_LOW[i]) * e for i in range(2)]
    hy = LV_HY[0] + (LV_HY[1] - LV_HY[0]) * e
    for _ in range(3):
        p = lv_at(k, l, hy)
        hy = lv_arc(p['TBz'])
    return lv_at(k, l, hy)


def lv_props():
    """Standplattform 5 cm (80 × 70 cm), Grundrahmen nach hinten zu den Lagern (Achse 12 cm hoch, 1,93 m hinter den
    Sprunggelenken); je Seite ein Hebelarm (Rohr Ø 6 cm) vom Lager zum Griffstück: senkrechter Neutralgriff bei
    x ±30 cm, Querstück nach außen, Scheibenhorn mit einer 20-kg-Scheibe (Ø 45 cm)."""
    rel = lambda x, y, z=0.0: {'at': 'p:TB', 'off': [x, y, z]}
    ax, az = LV_AX
    out = [{'t': 'box', 'loc': [0.0, -0.05, LV_PL / 2], 'scale': [0.40, 0.35, LV_PL / 2], 'color': G.SCHWARZ},
           {'t': 'box', 'loc': [0.0, -0.05, LV_PL + 0.002], 'scale': [0.38, 0.33, 0.002], 'color': '#2A2D33'}]
    for sx in (1, -1):
        out += [G.rohr([sx * 0.45, 0.25, 0.04], [sx * 0.45, ax, 0.04], 0.04, G.SCHWARZ),
                G.rohr([sx * 0.45, ax, 0.0], [sx * 0.45, ax, az], 0.05, G.SCHWARZ),
                G.rohr([sx * 0.42, ax, az], [sx * 0.48, ax, az], 0.06, G.METALL, 0.8),
                G.rohr([sx * 0.42, ax, az], rel(sx * 0.42, 0.0, -0.08), 0.03, G.SCHWARZ, 0.3),
                G.rohr(rel(sx * 0.30, 0.0, -0.08), rel(sx * 0.42, 0.0, -0.08), 0.025, G.SCHWARZ, 0.3),
                G.rohr(rel(sx * 0.30, 0.0, -0.08), rel(sx * 0.30, 0.0, 0.08), 0.016, '#2B2B2B', 0.1),
                G.rohr(rel(sx * 0.42, 0.0, -0.08), rel(sx * 0.70, 0.0, -0.08), 0.025, G.METALL, 0.8),
                G.rohr(rel(sx * 0.48, 0.0, -0.08), rel(sx * 0.54, 0.0, -0.08), 0.225, '#1C1E24')]
    out.append(G.rohr([0.45, ax, 0.04], [-0.45, ax, 0.04], 0.04, G.SCHWARZ))
    return out


def lv_poses():
    c = lambda t: 0.5 - 0.5 * math.cos(math.pi * t)
    keys = [(f, 'A' if f == 0 else 'U%d' % f, lv_pose(c(f / 38))) for f in (0, 10, 19, 29)]
    keys.append((38, 'O', lv_pose(1.0)))
    keys += [(f, 'D%d' % f, lv_pose(1 - c((f - 48) / 48))) for f in (60, 72, 84)]
    return timed(keys, 96)


_LV, _LV_KEYS = lv_poses()
mv('ex-leverage-deadlift', _LV,
   ('Hebelmaschine Kreuzheben, je Arm 20 kg: Figur steht auf der Plattform (5 cm), Fersen 30 cm, Neutralgriffe neben den '
    'Füßen, Knie 85°, Rumpf 45° vor, Arme gestreckt.',
    {'U19': 'Heben wie beim Kreuzheben: Knie und Hüfte strecken, die Griffe laufen auf einem Bogen um die hintere Achse '
            'nach oben und leicht nach hinten.',
     'O': 'Oben: aufrecht, Arme hängen gestreckt.',
     'D72': 'Langsam absenken.'},
    'Rücken gerade, Arme lang.',
    'Mit den Armen ziehen.'),
   seq_of(_LV_KEYS),
   {'cam': [-2.9, -1.6, 1.10], 'target': [0.0, 0.25, 0.60], 'lens': 30},
   props=lv_props(), ground='none',
   soll={'A': {'knieR': (85, 3), 'rumpf': (45, 3), 'ellbogenR': (0, 4)}, 'O': {'knieR': (2, 3), 'rumpf': (0, 3)}})


# ---------- #2546 Rückenstrecken an der 45°-Bank, Hände an den Schläfen ----------
# Wie Hyperextensions (#2536, hy_pose: Hüfte 90° → Beinlinie), Fingerspitzen an den Schläfen, Ellbogen offen zur Seite.
def lbe_pose(e):
    from ablauf_lib import hand_body
    p = hx_pose(HY_FLEX * round(1.0 - e, 4), arms=False)
    for sd in 'LR':
        p = hand_body(p, sd, (0.02, 0.17, 0.16), (-0.1, 0.1, 1.0), hand=(0.15, 1.0, -0.35))
    return p


_LBE, _LBE_KEYS = _updown(lbe_pose, 43, 10, 43)
mv('ex-lower-back-extensions', _LBE,
   ('An der 45°-Hyperextensionsbank: Fersen unter der Rolle, Beine gestreckt, Polsterkante in der Leiste; der Rumpf '
    'hängt nach vorn unten (Hüfte 90°), Fingerspitzen an den Schläfen, Ellbogen offen.',
    {'U18': 'Ohne Schwung heben: der Rumpf schwenkt um die Polsterkante in die Beinlinie.',
     'O': 'Oben: Rumpf in Verlängerung der Beine (45° zum Boden); kurz halten.',
     'D62': 'Senken.'},
    'Beine, Ellbogen offen.',
    'Hohlkreuz oben.'),
   seq_of(_LBE_KEYS),
   {'cam': [-3.2, -1.0, 1.10], 'target': [0.0, -0.10, 0.80], 'lens': 32},
   props=hx_props(_HX['A']), ground='none',
   soll={'A': {'huefteR': (90, 3)}, 'O': {'rumpf': (45, 2), 'huefteR': (0, 3)}})


# ---------- #2547 Einarmiger Kettlebell Swing ----------
# Ablauf wie #2488 (ks2_poses), Kettlebell 12 kg (blau), nur die rechte Hand mittig am Henkel (Griff 2 cm rechts der
# Mitte); der linke Arm hängt locker neben dem Oberschenkel und schwingt gegengleich leicht mit. Der Henkel liegt quer zur
# Handachse und dreht im Rückschwung 45° (Daumen nach hinten). Oben steigt die Kugel bis Brusthöhe (Arm 77° vor).
OS_GX = 0.02


def os_set(p, c, h, rot):
    r = math.radians(rot)
    ax = [math.cos(r), math.sin(r), 0.0]
    return dict(p, KBRx=c[0], KBRy=c[1], KBRz=c[2],
                KHAx=h[0] - 0.075 * ax[0], KHAy=h[1] - 0.075 * ax[1], KHAz=h[2] - 0.075 * ax[2],
                KHBx=h[0] + 0.075 * ax[0], KHBy=h[1] + 0.075 * ax[1], KHBz=h[2] + 0.075 * ax[2])


def os_swing(p, phi, lphi=None, rot=0.0):
    from ablauf_carry import _grip
    p = OL['kb_hang_arm'](p, 'R', phi, OS_GX)
    p = OL['kb_hang_arm'](p, 'L', -0.3 * phi if lphi is None else lphi, 0.20)
    g = _grip(p, 'R')
    S = joint(p, 'upperarmR')
    d = [g[i] - S[i] for i in range(3)]
    n = math.sqrt(sum(v * v for v in d))
    return os_set(p, [g[i] + KS_DROP * d[i] / n for i in range(3)], g, rot)


def os_floor(knee, lean, c, tilt):
    from ablauf_carry import arm_exact
    p = ks_body(knee, lean)
    t = math.radians(tilt)
    h = [c[0], c[1] + KS_DROP * math.sin(t), c[2] + KS_DROP * math.cos(t)]
    p = arm_exact(p, 'R', [h[0] - OS_GX, h[1], h[2]], [-0.6, 0.3, 0.0])
    p = OL['kb_hang_arm'](p, 'L', 5.0, 0.20)
    return os_set(p, c, h, 0.0)


def os_floor_knee(lean, c, tilt):
    from ablauf_carry import _arm_len
    t = math.radians(tilt)
    h = [c[0] - OS_GX, c[1] + KS_DROP * math.sin(t), c[2] + KS_DROP * math.cos(t)]
    return _bis(lambda k: math.dist(joint(ks_body(k, lean), 'upperarmR'), h) - (_arm_len('R') - 0.002), 30.0, 120.0)


OS_SK = 88.98                                  # os_floor_knee(60, KSW_C, 30)


def os_poses():
    S = os_floor(OS_SK, 60.0, KSW_C, 30.0)
    H = os_swing(ks_body(50.0, 64.0, 0.27), -5.0, rot=20.0)
    B = os_swing(ks_body(25.0, 70.0, 0.35), -35.0, rot=45.0)
    C = os_swing(ks_body(18.0, 45.0, 0.22), -12.0, rot=30.0)
    D = os_swing(ks_body(8.0, 15.0, 0.08), 12.0, rot=10.0)
    U = os_swing(ks_body(3.0, 2.0, 0.02), 45.0)
    T = os_swing(ks_body(2.0, 0.0, 0.0), 77.0)
    V = os_swing(ks_body(2.0, 0.0, 0.0), 45.0)
    F = os_swing(ks_body(3.0, 3.0, 0.02), 15.0, rot=10.0)
    Gp = os_swing(ks_body(15.0, 40.0, 0.20), -12.0, rot=30.0)
    rep = [('C', C), ('D', D), ('U', U), ('T', T), ('V', V), ('F', F), ('G', Gp)]
    keys = [(0, 'S', S), (10, 'H', H), (19, 'B', B)]
    for r, f0 in ((1, 19), (2, 57)):
        for (n, p), df in zip(rep, (4, 7, 10, 14, 20, 26, 32)):
            keys.append((f0 + df, n + str(r), p))
        keys.append((f0 + 38, 'B' + str(r + 1), B))
    keys.append((105, 'H2', H))
    return timed(keys, 114)


_OS, _OS_KEYS = os_poses()
mv('ex-one-arm-kettlebell-swings', _OS,
   ('Fersen 45 cm, Fußspitzen 10° außen; Kettlebell 12 kg 30 cm vor den Zehen am Boden. Hüftbeuge, Rumpf 60° vor, '
    'rechte Hand mittig am Henkel (Obergriff), linker Arm locker neben dem Körper.',
    {'H': 'Ansetzen: die Kettlebell schwingt zwischen die Beine zurück.',
     'B': 'Zurückschwingen: Unterarm an der Oberschenkelinnenseite, Kettlebell dreht 45° (Daumen nach hinten).',
     'D1': 'Hüftstoß: Hüfte und Knie strecken explosiv, Gesäß fest.',
     'T1': 'Oben: Kettlebell auf Brusthöhe (125 cm) vor der Körpermitte; der linke Arm schwingt leicht gegengleich.',
     'F1': 'Fallen; erst wenn der Unterarm die Hüfte erreicht, beugt die Hüfte.',
     'H2': 'Nach dem Satz zurück auf den Boden; danach Hand wechseln.'},
    'Schultern waagrecht, Rumpf dreht nicht.',
    'Rumpf verdreht; Schulter zieht hoch.'),
   seq_of(_OS_KEYS),
   {'cam': [-2.6, -3.0, 1.00], 'target': [0.0, -0.20, 0.85], 'lens': 32},
   props=ks_props(OL['KB_BLUE']), ground='none',
   soll={'S': {'rumpf': (60, 3)}, 'B': {'rumpf': (70, 4), 'knieR': (25, 3)}, 'T1': {'knieR': (2, 3)}})


# ---------- #2548 Einarmiges seitliches Kreuzheben (Langhantel längs) ----------
# Langhantel 2 × 10 kg (Bumper Ø 45 cm) längs rechts neben der Figur, Stangenmitte 10 cm rechts neben dem rechten Fuß auf
# Höhe der Fußmitte. Becken wie lv_body so verschoben, dass das rechte Schultergelenk über der Griffmitte liegt; der
# rechte Arm hängt gestreckt zur Stange, der linke ist 30° seitlich abgespreizt. Rumpf 30° vor, das Knie folgt aus der
# Reichweite bis zur Stange am Boden (22,5 cm).
SD_BAR = (-0.31, -0.06)
SD_PLATE = (0.225, 0.045, '#2E7D4F')


def sd_at(knee, lean):
    from ablauf_carry import _arm_len
    arm = _arm_len('R') - 1e-4
    p = lv_body(knee, lean, SD_BAR[1])
    sh = joint(p, 'upperarmR')
    z = sh[2] - math.sqrt(arm ** 2 - (SD_BAR[0] - sh[0]) ** 2)
    p = OL['arm_exact'](p, 'R', [SD_BAR[0], SD_BAR[1], z], [-0.6, 0.3, 0.0])
    a = math.radians(30.0)
    for b in ('upperarm', 'forearm', 'hand'):
        p[b + 'L'] = dir_to(b + 'L', [math.sin(a), 0.0, -math.cos(a)])
    from ablauf_carry import _grip
    g = _grip(p, 'R')
    return dict(p, BBx=g[0], BBy=g[1], BBz=g[2])


SD_LOW = (100.0, 50.9)                          # Knie 100°: Stange am Boden erst mit Rumpf 51° vor


def sd_pose(e):
    e = round(e, 4)
    return sd_at(*[SD_LOW[i] + ((2.0, 0.0)[i] - SD_LOW[i]) * e for i in range(2)])


def sd_poses():
    c = lambda t: 0.5 - 0.5 * math.cos(math.pi * t)
    keys = [(f, 'A' if f == 0 else 'U%d' % f, sd_pose(c(f / 34))) for f in (0, 9, 17, 26)]
    keys.append((34, 'O', sd_pose(1.0)))
    keys += [(f, 'D%d' % f, sd_pose(1 - c((f - 43) / 48))) for f in (55, 67, 79)]
    return timed(keys, 91)


_SD, _SD_KEYS = sd_poses()
mv('ex-one-arm-side-deadlift', _SD,
   ('Langhantel 2 × 10 kg (Ø 45 cm) längs rechts neben der Figur, 10 cm neben dem rechten Fuß; Fersen 30 cm. Hocke: '
    'Hüftgelenk 55 cm, Knie 100°, Rumpf 51° vor; die rechte Hand greift die Stange mittig, Arm gestreckt; linker Arm '
    '30° seitlich abgespreizt.',
    {'U17': 'Aus den Beinen aufstehen, ohne seitliches Kippen; die Stange steigt senkrecht neben dem Bein.',
     'O': 'Oben: Stand, Stange 85 cm, waagrecht.',
     'D67': 'Knie beugen, die Scheiben setzen auf.'},
    'Stange waagrecht, Schultern waagrecht.',
    'Rumpf neigt zur Stange; Stange kippt nach vorn.'),
   seq_of(_SD_KEYS),
   {'cam': [1.9, -2.9, 1.70], 'target': [-0.15, 0.0, 0.55], 'lens': 30},
   props=G.langhantel('BB', achse='y', scheibe=SD_PLATE), ground='none',
   soll={'A': {'knieR': (100, 3), 'ellbogenR': (0, 4)}, 'O': {'knieR': (2, 3)}})


# ---------- #2549 Einbeiniger Kickback am Kabelzug ----------
# Wie Glute Kickback am Kabelzug (#2500, gk_pose: Blick zum Turm, Hände an den Säulen, Rumpf 20° vor), aber Standknie
# 15° und das rechte Bein bleibt im Knie 10° gebeugt: von unter dem Körper (Oberschenkel 12° vor der Senkrechten) im
# Bogen nach hinten oben, bis die Hüfte 35° gegen die Rumpflinie gestreckt ist (Oberschenkel OK_BACK hinter der
# Senkrechten).
OK_BACK = -55.0
OK_START = 12.0                                # Sprunggelenk knapp über dem Boden
OK_Z = None


def ok_body(z, thigh):
    from ablauf_lib import ankle_to, body
    p = body((0.0, 0.03, z), GK_LEAN, head=GK_LEAN * 0.4)
    p = ankle_to(p, 'L', [0.09, 0.0, 0.088], pole=(0.1, -1.0, 0.0))
    d = lambda a: [-0.02, -math.sin(math.radians(a)), -math.cos(math.radians(a))]
    p['thighR'] = dir_to('thighR', d(thigh))
    p['shinR'] = dir_to('shinR', d(thigh - 10.0))
    s = math.radians(thigh - 10.0 + 85.0)
    p['footR'] = dir_to('footR', [0.0, -math.sin(s), -math.cos(s)])
    return p


def ok_pose(e):
    import messung
    from ablauf_carry import arm_exact
    from lib import fk, tilt
    global OK_Z
    thigh = OK_START + (OK_BACK - OK_START) * round(e, 4)
    if OK_Z is None:
        OK_Z = round(_bis(lambda z: messung.winkel(ok_body(z, OK_START), ROOT0)[0]['knieL'] - 15.0, 0.80, 0.98), 4)
    p = tilt(ok_body(OK_Z, thigh), gz=90.0)
    a = fk(p, ROOT0)['shinL'][1]
    p = dict(p, dx=p.get('dx', 0.0) - a[0], dy=p.get('dy', 0.0) - a[1])
    for sd, sy in (('L', 1), ('R', -1)):
        p = arm_exact(p, sd, [GK_TOWER - 0.02, sy * 0.25, 1.10], [-0.3, sy * 0.8, -0.5])
    k, an = fk(p, ROOT0)['shinR']
    d = [(k[i] - an[i]) / 0.402 for i in range(3)]
    pts = {'CUF': [an[0] + 0.05 * d[0], an[1], an[2] + 0.02], 'CU0': [an[i] + 0.03 * d[i] for i in range(3)],
           'CU1': [an[i] + 0.11 * d[i] for i in range(3)]}
    for n, v in pts.items():
        p.update({n + c: v[i] for i, c in enumerate('xyz')})
    return p


def ok_poses():
    c = lambda t: 0.5 - 0.5 * math.cos(math.pi * t)
    keys = [(f, 'A' if f == 0 else 'U%d' % f, ok_pose(c(f / 29))) for f in (0, 7, 14, 22)]
    keys.append((29, 'O', ok_pose(1.0)))
    keys.append((39, 'O2', ok_pose(1.0)))
    keys += [(f, 'D%d' % f, ok_pose(1 - c((f - 39) / 34))) for f in (47, 56, 64)]
    return timed(keys, 73)


_OK, _OK_KEYS = ok_poses()
mv('ex-one-legged-cable-kickback', _OK,
   ('Vor dem unteren Kabelzug (Rolle 5 cm), 60 cm vor dem Turm; Manschette um das rechte Sprunggelenk; Stand auf dem '
    'linken Bein, Knie 15°, Rumpf 20° vor; Hände an den Säulen des Turms; rechtes Bein unter dem Körper, Knie 10°.',
    {'U14': 'Das rechte Bein schwingt im Bogen nach hinten oben, das Knie bleibt leicht gebeugt.',
     'O': 'Hinten: Hüfte 35° gegen die Rumpflinie gestreckt, Sprunggelenk 50 cm hoch; kurz halten.',
     'D56': 'Langsam zurück.'},
    'Rumpf, Standbein.',
    'Hohlkreuz.'),
   seq_of(_OK_KEYS),
   {'cam': [-0.2, -3.6, 0.80], 'target': [0.0, 0.0, 0.75], 'lens': 34},
   props=G.mit_seil(G.kabelturm(_GK_ROLLE, 'links', 'p:CUF', last=3),
                    round(math.dist(_GK_ROLLE, (_OK['A']['CUFx'], _OK['A']['CUFy'], _OK['A']['CUFz'])), 4))
   + [G.rohr('p:CU0', 'p:CU1', 0.045, '#202329')],
   ground='none', soll={'A': {'knieL': (15, 2), 'knieR': (10, 3)}, 'O': {'knieL': (15, 2), 'huefteR': (35, 3)}})


# ---------- #2550 Beckenheben mit Schultern auf dem Gymnastikball ----------
# Wie Beckenheben mit Schultern auf der Bank (#2512, ht_body): Gymnastikball Ø 65 cm (63 cm hoch, unter dem Rücken 5 cm
# eingedrückt), Schulterblätter auf der Kuppe (60 cm), Schultergelenke PB_SH; Arme vor der Brust gekreuzt. Oben Knie
# 90° und Schulter, Hüfte und Knie fast in einer Linie (Hüfte 5°); der Rumpf fällt dabei 14° zur Hüfte (waagrecht ginge
# nur mit Knie 60°). Unten Knie 100°.
PB_SH = 0.72
PB_R = 0.315
PB_Z = (0.33, 0.585)
PB_ANK_Y = -0.877                               # Knie 90° oben (gelöst)


def pb_pose(hz):
    p = CF['bf_arms'](ht_body(round(hz, 4), PB_ANK_Y, sh=PB_SH, ax=0.10), 0.0)
    S = joint(p, 'upperarmR')
    return dict(p, BALLx=0.0, BALLy=S[1] + 0.13, BALLz=PB_R)     # Rücken liegt unten und oben am Ball an


_PB, _PB_KEYS = _updown(lambda e: pb_pose(PB_Z[0] + (PB_Z[1] - PB_Z[0]) * e), 24, 14, 39)
mv('ex-physioball-hip-bridge', _PB,
   ('Schulterblätter auf der Kuppe eines Gymnastikballs (Ø 65 cm), Füße flach hüftbreit, Hüfte hängt (Hüftgelenk 33 '
    'cm), Knie 100°; Hände vor der Brust gekreuzt.',
    {'U10': 'Über die Fersen drücken: das Becken steigt, der Ball bleibt liegen.',
     'O': 'Oben: Knie 90°, Schulter, Hüfte und Knie in einer Linie; kurz halten.',
     'D54': 'Senken.'},
    'Ball (rollt nicht), Füße.',
    'Ball rollt weg.'),
   seq_of(_PB_KEYS),
   {'cam': [-3.2, -0.9, 0.60], 'target': [0.0, -0.40, 0.45], 'lens': 32},
   props=[{'t': 'ball', 'r': PB_R, 'pt': 'BALL', 'color': '#3B4A6B'}], ground='none',
   soll={'A': {'knieR': (100, 3)}, 'O': {'knieR': (90, 3), 'huefteR': (5, 3)}})


# ---------- #2551 Beinbeuger-Gleiten einbeinig (Gleitscheibe) ----------
# Rückenlage wie #1926 (supine aus ablauf_knee_flexion), Arme neben dem Körper, linkes Bein gestreckt am Boden. Die
# rechte Ferse liegt auf der Gleitscheibe (Sprunggelenk 8,5 cm hoch) und gleitet zum Gesäß, das Knie beugt 0 → 130°;
# der Fuß steht senkrecht zum Schienbein, die Scheibe (Pose-Punkt SLD) folgt der Ferse.
KF = _load('ablauf_knee_flexion')
PS_ANK = 0.085


def ps_pose(knee):
    from ablauf_lib import ankle_to
    p = KF['supine'](0)
    H = joint(p, 'thighR')
    k = math.radians(180.0 - knee)
    D = math.sqrt(0.45 ** 2 + 0.402 ** 2 - 2 * 0.45 * 0.402 * math.cos(k)) - 1e-4
    dz = H[2] - PS_ANK
    y = H[1] - math.sqrt(max(D * D - dz * dz, 0.0))
    p = ankle_to(p, 'R', [H[0], y, PS_ANK], pole=(0.0, -0.3, 1.0))
    from lib import fk
    kn, an = fk(p, ROOT0)['shinR']
    s = [an[i] - kn[i] for i in range(3)]
    p['footR'] = dir_to('footR', [0.0, s[2], -s[1]])
    return dict(p, SLDx=an[0], SLDy=an[1] - 0.01, SLDz=0.0)


PS_KNEE = (3.0, 130.0)


def ps_poses():
    c = lambda t: 0.5 - 0.5 * math.cos(math.pi * t)
    at = lambda e: ps_pose(round(PS_KNEE[0] + (PS_KNEE[1] - PS_KNEE[0]) * e, 3))
    keys = [(f, 'A' if f == 0 else 'U%d' % f, at(c(f / 34))) for f in (0, 9, 17, 26)]
    keys.append((34, 'O', at(1.0)))
    keys += [(f, 'D%d' % f, at(1 - c((f - 34) / 43))) for f in (45, 56, 66)]
    return timed(keys, 77)


_PS, _PS_KEYS = ps_poses()
mv('ex-platform-hamstring-slides', _PS,
   ('Rückenlage auf glattem Boden, beide Beine gestreckt, rechte Ferse auf der Gleitscheibe; Arme neben dem Körper.',
    {'U17': 'Die rechte Ferse gleitet zum Gesäß, das Knie beugt; das Becken bleibt am Boden.',
     'O': 'Knie 130°, Ferse nah am Gesäß.',
     'D56': 'Zurückgleiten, bis das Bein gestreckt ist.'},
    'Linkes Bein, Becken.',
    'Ferse hebt ab.'),
   seq_of(_PS_KEYS),
   {'cam': [-3.0, -0.75, 0.40], 'target': [0.0, -0.75, 0.15], 'lens': 34},
   props=[{'t': 'line', 'from': {'at': 'p:SLD', 'off': [0.0, 0.0, 0.0]}, 'to': {'at': 'p:SLD', 'off': [0.0, 0.0, 0.01]},
           'r': 0.09, 'color': '#C9CDD6'}], ground='floor',
   soll={'O': {'knieR': (130, 3)}})


# ---------- #2552 Rack-Kreuzheben (Stange auf den Sicherheitsablagen) ----------
# Start wie Rack Pulls: Stange über der Fußmitte am Schienbein, Knie 30°, Arme gestreckt (lb_pull); mit der Stange auf
# RD_BAR braucht das Rumpf RD_LEAN (Hüftgelenke 38 cm hinter der Stange, Schultern knapp vor ihr). Ziehen bis in den
# Stand; Langhantel 2 × 20 kg (Ø 45 cm) liegt mit den Hülsen auf den Ablagen des Power Racks (Figur im Rack).
RD_HY = 0.28
RD_PLATE = (0.225, 0.065, '#2456B8')


def rd_lean(bar):
    return round(_bis(lambda l: OL['lb_pull'](30.0, l, RD_HY, gx=0.26)['BBz'] - bar, 40.0, 85.0), 2)


def rd_pose(e, lean):
    e = round(e, 4)
    return OL['lb_pull'](30.0 - 28.0 * e, lean * (1 - e), RD_HY * (1 - e), gx=0.26)


def rd_poses(lean, up, hold, down):
    c = lambda t: 0.5 - 0.5 * math.cos(math.pi * t)
    st = max(4, up // 4)
    keys = [(f, 'A' if f == 0 else 'U%d' % f, rd_pose(c(f / up), lean)) for f in range(0, up - st // 2, st)]
    keys.append((up, 'O', rd_pose(1.0, lean)))
    sd = max(5, down // 5)
    keys += [(f, 'D%d' % f, rd_pose(1 - c((f - up - hold) / down), lean))
             for f in range(up + hold, up + hold + down - sd // 2, sd)]
    return timed(keys, up + hold + down)


def rd_props(bar):
    return G.rack(0.0, -0.60, ablage=bar - 0.034) + G.langhantel('BB', scheibe=RD_PLATE)


RD_LEAN = 65.96                                 # rd_lean(0.42)
_RD, _RD_KEYS = rd_poses(RD_LEAN, 24, 14, 48)
mv('ex-rack-deadlift', _RD,
   ('Im Power Rack: Langhantel 2 × 20 kg auf den Sicherheitsablagen (42 cm, knapp unter den Knien), über der Fußmitte am '
    'Schienbein; Fersen 30 cm, Knie 30°, Rumpf 68° vor, Arme gestreckt, Obergriff 52 cm.',
    {'U12': 'Über Gesäß und Fersen ziehen: Hüfte und Knie strecken, die Stange gleitet am Oberschenkel.',
     'O': 'Oben: Stand, Stange 85 cm.',
     'D65': 'In 2 s zurück auf die Ablagen.'},
    'Rücken.',
    'Fallenlassen.'),
   seq_of(_RD_KEYS),
   {'cam': [-2.9, -1.7, 1.50], 'target': [0.0, 0.05, 0.70], 'lens': 30},
   props=rd_props(0.42), ground='none',
   soll={'A': {'knieR': (30, 3), 'ellbogenR': (0, 4)}, 'O': {'knieR': (2, 3), 'rumpf': (0, 3)}})


# ---------- #2553 Rack Pull mit Bändern ----------
# Wie Rack Pulls (Ablage 40 cm: rd_pose mit RP_LEAN); je Seite ein Loop-Band (mittel, schwarz) vom Bandhaken am Fuß des
# Racks (10 cm hoch, außen neben dem Pfosten unter der Hülse) senkrecht zur Hülse außen an der Scheibe.
RP_LEAN = 68.42                                 # rd_lean(0.40)
RP_HOOK = (0.80, 0.10)


def rp_bands(bar_y=-0.10, farbe='#16181D', breit=0.03):
    hx, hz = RP_HOOK
    out = []
    for sx in (-1, 1):
        out.append(G.quader(sx * 0.6375 - 0.03, sx * 0.6375 + 0.03, -0.60, 0.575, 0.0, 0.05, G.SCHWARZ))   # Fußholm
        out.append(G.rohr([sx * 0.6375, bar_y, hz], [sx * (hx + 0.03), bar_y, hz], 0.012, G.METALL, 0.8))  # Haken
        for dy in (-breit / 2, breit / 2):
            out.append(G.rohr([sx * hx, bar_y + dy, hz + 0.012], {'at': 'p:BB', 'off': [sx * hx, dy, 0.022]}, 0.007,
                              farbe))
    return out


_RPB, _RPB_KEYS = rd_poses(RP_LEAN, 29, 10, 48)
mv('ex-rack-pull-with-bands', _RPB,
   ('Im Power Rack: Langhantel 2 × 20 kg auf den Sicherheitsablagen (40 cm), über der Fußmitte am Schienbein; je Seite '
    'ein Loop-Band vom Haken am Rackfuß um die Hülse, gespannt. Fersen 30 cm, Knie 30°, Rumpf 71° vor, Arme gestreckt.',
    {'U14': 'Ziehen: Hüfte und Knie strecken, die Bänder dehnen sich.',
     'O': 'Oben: Stand, Stange 85 cm, Bänder 75 cm lang.',
     'D66': 'Gegen den Zug der Bänder kontrolliert zurück auf die Ablagen.'},
    'Bandhaken, Füße.',
    'Band erschlafft.'),
   seq_of(_RPB_KEYS),
   {'cam': [-2.9, -1.7, 1.50], 'target': [0.0, 0.05, 0.70], 'lens': 30},
   props=rd_props(0.40) + rp_bands(), ground='none',
   soll={'A': {'knieR': (30, 3), 'ellbogenR': (0, 4)}, 'O': {'knieR': (2, 3), 'rumpf': (0, 3)}})


# ---------- #2554 Rack Pulls ----------
# Wie #2553 ohne Bänder (rd_pose mit RP_LEAN, Ablage 40 cm).
_RPL, _RPL_KEYS = rd_poses(RP_LEAN, 24, 10, 48)
mv('ex-rack-pulls', _RPL,
   ('Im Power Rack: Langhantel 2 × 20 kg auf den Sicherheitsablagen (40 cm, knapp unter den Knien), über der Fußmitte am '
    'Schienbein; Fersen 30 cm, Knie 30°, Rumpf 71° vor, Arme gestreckt, Obergriff 52 cm; Rücken gespannt.',
    {'U12': 'Hüfte und Knie strecken, die Stange gleitet am Oberschenkel.',
     'O': 'Oben: Stand, Stange 85 cm.',
     'D61': 'Hüfte nach hinten, die Stange setzt ruhig auf den Ablagen auf.'},
    'Rücken gerade, Arme.',
    'Stange schlägt auf die Ablagen; Zurücklehnen.'),
   seq_of(_RPL_KEYS),
   {'cam': [-2.9, -1.7, 1.50], 'target': [0.0, 0.05, 0.70], 'lens': 30},
   props=rd_props(0.40), ground='none',
   soll={'A': {'knieR': (30, 3), 'ellbogenR': (0, 4)}, 'O': {'knieR': (2, 3), 'rumpf': (0, 3)}})


# ---------- #2555 Rumänisches Kreuzheben (RDL) ----------
# Wie Hip Hinge (#2528, lb_pull): Stange mit gestreckten Armen über der Fußmitte, Langhantel 2 × 20-kg-Bumper; Knie
# 15 → 18°, Becken 28 cm zurück, Rumpf 0 → 80° vor (gemessen; Parameter RL_LEAN).
RL_LEAN = 76.5


def rl_pose(e):
    e = round(e, 4)
    return OL['lb_pull'](15.0 + 3.0 * e, RL_LEAN * e, 0.28 * e, gx=0.26)


def rl_poses():
    c = lambda t: 0.5 - 0.5 * math.cos(math.pi * t)
    keys = [(f, 'A' if f == 0 else 'U%d' % f, rl_pose(c(f / 53))) for f in (0, 11, 21, 32, 42)]
    keys.append((53, 'O', rl_pose(1.0)))
    keys.append((58, 'O2', rl_pose(1.0)))
    keys += [(f, 'D%d' % f, rl_pose(1 - c((f - 58) / 38))) for f in (66, 73, 81, 88)]
    keys.append((96, 'T', rl_pose(0.0)))
    return timed(keys, 106)


_RL, _RL_KEYS = rl_poses()
mv('ex-rdl', _RL,
   ('Stand, Fersen 30 cm, Knie 15°; Langhantel 2 × 20 kg mit gestreckten Armen vor den Oberschenkeln, Obergriff 52 cm, '
    'Schulterblätter zurück.',
    {'U21': 'Hüfte nach hinten, der Rumpf neigt vor; die Stange gleitet an den Oberschenkeln und Knien.',
     'O': 'Unten: Rumpf 80° vor, Stange an der Mitte des Schienbeins über der Fußmitte; Rücken gerade.',
     'D73': 'Hüfte nach vorn, die Stange gleitet am Bein hoch.',
     'T': 'Oben kurz stehen.'},
    'Kniewinkel, Rücken gerade, Stange am Bein.',
    'Rundrücken; Stange schwebt weg vom Bein; Scheiben berühren den Boden.'),
   seq_of(_RL_KEYS),
   {'cam': [-2.9, -1.6, 1.10], 'target': [0.0, 0.0, 0.70], 'lens': 30},
   props=G.langhantel('BB', scheibe=RD_PLATE), ground='none',
   soll={'A': {'knieR': (15, 3)}, 'O': {'rumpf': (80, 3), 'knieR': (18, 3)}})


# ---------- #2556 Kreuzheben mit Bändern von oben (Reverse Band) ----------
# Kreuzheben wie #2491 (dl_cycle, Griff 52 cm) im Power Rack; je Seite ein Loop-Band (stark) vom oberen Längsholm
# (230 cm) senkrecht zur Stange innen an der Hülse (rack_band_oben).
_RBD_K, _RBD_END = dl_cycle(0.26, t_lift=19, t_up=19, t_hold=10, t_down1=22, t_down2=31)
_RBD, _RBD_KEYS = timed(_RBD_K, _RBD_END)
mv('ex-reverse-band-deadlift', _RBD,
   ('Im Power Rack: Langhantel 2 × 20 kg (Ø 45 cm) 22,5 cm hoch über der Fußmitte; je Seite ein starkes Loop-Band vom '
    'oberen Holm senkrecht zur Stange, gedehnt. Fersen 30 cm, Obergriff 52 cm, Rumpf 55° vor, Knie 90°, Arme gestreckt.',
    {'A12': 'Abheben: die Bänder tragen unten am meisten, der Start ist leichter und schneller.',
     'B25': 'Hüfte schiebt vor, die Stange gleitet an den Oberschenkeln hoch; die Bänder verkürzen sich.',
     'T': 'Oben: aufrecht, Stange 85 cm.',
     'C54': 'Absenken: Hüfte zuerst zurück, unter den Knien beugen die Knie.'},
    'Bänder senkrecht.',
    'Bänder schräg.'),
   seq_of(_RBD_KEYS),
   {'cam': [-1.9, -3.1, 1.70], 'target': [0.0, 0.0, 0.85], 'lens': 28},
   props=G.rack(0.0, -0.60, ablage=0.15) + G.langhantel('BB', scheibe=RD_PLATE) + G.rack_band_oben('BB', y=-0.10),
   ground='none', soll={'A0': {'rumpf': (55, 2), 'knieR': (90, 2)}, 'T': {'knieR': (2, 2)}})


# ---------- Sumo-Kreuzheben mit Langhantel (Baukasten) ----------
# Fersen SU_X·2 auseinander, Fußspitzen 45° außen (Sprunggelenke auf y = 0), Knie über den Fußspitzen (Pol entlang der
# Füße). Stange über der Fußmitte (SU_BAR_Y) an den Schienbeinen, Hände 35 cm auseinander innen an den Beinen; das
# Becken ist so verschoben, dass die Schultergelenke senkrecht über der Stange liegen, die Arme hängen gestreckt.
SU_BAR_Y = -0.06
SU_GX = 0.175


def su_body(hz, lean, hy, x):
    from ablauf_carry import foot_dir
    from ablauf_lib import ankle_to, body
    p = body((0.0, hy, hz), lean, head=-lean * 0.6)
    for sd, sx in (('L', 1), ('R', -1)):
        p = ankle_to(p, sd, [sx * x, 0.0, 0.088], pole=(sx * 0.70, -0.70, 0.15), foot=foot_dir(sx, 1.0))
    return p


def su_at(hz, lean, x):
    from ablauf_carry import _arm_len, _grip
    lo, hi = -0.4, 0.4
    for _ in range(26):
        m = (lo + hi) / 2
        p = su_body(hz, lean, m, x)
        lo, hi = (lo, m) if joint(p, 'upperarmR')[1] > SU_BAR_Y else (m, hi)
    arm = _arm_len('R') - 1e-4
    sh = joint(p, 'upperarmR')
    z = sh[2] - math.sqrt(arm ** 2 - (sh[0] + SU_GX) ** 2)
    for sd, sx in (('L', 1), ('R', -1)):
        p = OL['arm_exact'](p, sd, [sx * SU_GX, SU_BAR_Y, z], [sx * 0.6, 0.3, 0.0])
    g = _grip(p, 'R')
    return dict(p, BBx=0.0, BBy=g[1], BBz=g[2])


def su_pose(e, low, top=(0.8336, 0.0), x=0.475):
    e = round(e, 4)
    return su_at(low[0] + (top[0] - low[0]) * e, low[1] * (1 - e), x)


def su_poses(low, up, hold, down, top=(0.8336, 0.0), x=0.475):
    c = lambda t: 0.5 - 0.5 * math.cos(math.pi * t)
    st = max(4, up // 5)
    keys = [(f, 'A' if f == 0 else 'U%d' % f, su_pose(c(f / up), low, top, x)) for f in range(0, up - st // 2, st)]
    keys.append((up, 'O', su_pose(1.0, low, top, x)))
    sd = max(5, down // 6)
    keys += [(f, 'D%d' % f, su_pose(1 - c((f - up - hold) / down), low, top, x))
             for f in range(up + hold, up + hold + down - sd // 2, sd)]
    return timed(keys, up + hold + down)


# ---------- #2557 Sumo-Kreuzheben mit Bändern von oben ----------
# Fersen 95 cm, Fußspitzen 45° außen; mit Rumpf 35° und gestreckten Armen liegt die Stange (22,5 cm) erst bei Becken
# 44 cm (Knie 94°) in den Händen (SU95_LOW); oben steht die Stange 73 cm hoch. Rack und Bänder wie #2556.
SU95_LOW = (0.4374, 35.0)
_RBS, _RBS_KEYS = su_poses(SU95_LOW, 38, 10, 53)
mv('ex-reverse-band-sumo-deadlift', _RBS,
   ('Im Power Rack: Langhantel 2 × 20 kg 22,5 cm hoch über der Fußmitte; je Seite ein starkes Loop-Band vom oberen Holm '
    'senkrecht zur Stange. Sehr breiter Stand, Fersen 95 cm, Fußspitzen 45° außen; Hände 35 cm auseinander innen an '
    'den Beinen, Arme senkrecht, Rumpf 35° vor, Knie über den Füßen.',
    {'U14': 'Knie und Hüfte strecken gleichzeitig, die Hüfte kommt zur Stange; die Bänder verkürzen sich.',
     'O': 'Oben: aufrecht, Stange 73 cm.',
     'D72': 'Absenken, die Knie bleiben über den Füßen.'},
    'Bänder senkrecht.',
    'Knie nach innen.'),
   seq_of(_RBS_KEYS),
   {'cam': [-1.9, -3.1, 1.70], 'target': [0.0, 0.0, 0.85], 'lens': 28},
   props=G.rack(0.0, -0.60, ablage=0.15) + G.langhantel('BB', scheibe=RD_PLATE) + G.rack_band_oben('BB', y=SU_BAR_Y),
   ground='none', soll={'A': {'rumpf': (35, 2), 'knieR': (94, 3)}, 'O': {'knieR': (3, 3)}})


# ---------- #2558 Reverse Hyperextension ----------
# Bauchlage auf dem Polster (rueckenstrecker.md: 60 × 40 cm, Oberkante 110 cm), Rumpf waagrecht, Hüftgelenke über der
# Hinterkante 8 cm über dem Polster; Hände an den Griffen vorn. Die gestreckten Beine pendeln um die Hüfte: rh_leg = 0
# senkrecht hängend (Hüfte 90°), 90 waagrecht nach hinten (Hüfte 0°), −10 unter das Polster (Hüfte 100°). Pendelarm
# (0,70 m) um die Achse 15 cm unter der Hinterkante zeigt zu den Füßen, ein Riemen führt zur Fußschlaufe (Pose-Punkte).
RH_HIP = (0.0, 1.18)
RH_AX = (0.03, 0.95)
RH_ARM = 0.70


def rh_pose(leg):
    from ablauf_lib import body, hand_to
    from lib import fk
    p = body((0.0, RH_HIP[0], RH_HIP[1]), 85.0, head=60.0)          # Rumpf gemessen waagrecht
    a = math.radians(leg)
    for sd, sx in (('L', 1), ('R', -1)):
        d = [sx * 0.02, math.sin(a), -math.cos(a)]
        p['thigh' + sd] = dir_to('thigh' + sd, d)
        p['shin' + sd] = dir_to('shin' + sd, d)
        p['foot' + sd] = dir_to('foot' + sd, [0.0, -math.cos(a), -math.sin(a)])
    h = joint(p, 'thighR')
    for sd, sx in (('L', 1), ('R', -1)):
        p = hand_to(p, sd, [sx * 0.20, h[1] - 0.66, 1.00], [sx * 0.8, 0.2, 0.3])
    F = fk(p, ROOT0)
    an = [(F['shinL'][1][i] + F['shinR'][1][i]) / 2 for i in range(3)]
    ax = [0.0, h[1] + RH_AX[0], RH_AX[1]]
    v = [an[i] - ax[i] for i in range(3)]
    n = math.sqrt(sum(c * c for c in v))
    e = [ax[i] + RH_ARM * v[i] / n for i in range(3)]
    return dict(p, PENx=e[0], PENy=e[1], PENz=e[2], ANKx=an[0], ANKy=an[1], ANKz=an[2] + 0.02)


def rh_props():
    hy = RH_HIP[0]
    pad = lambda x0, x1, y0, y1, z0, z1, c: G.quader(x0, x1, y0, y1, z0, z1, c)
    out = [pad(-0.20, 0.20, hy - 0.62, hy - 0.02, 1.02, 1.10, G.POLSTER)]
    out.append(pad(-0.25, 0.25, hy - 0.66, hy + 0.02, 0.97, 1.02, G.SCHWARZ))                 # Rahmen unter dem Polster
    for sx in (-1, 1):
        out.append(G.rohr([sx * 0.22, hy - 0.60, 0.0], [sx * 0.22, hy - 0.60, 0.97], 0.035))       # vordere Stützen
        out.append(G.rohr([sx * 0.22, hy + 0.03, 0.0], [sx * 0.22, hy + 0.03, 0.97], 0.035))       # hintere Stützen
        out.append(G.rohr([sx * 0.22, hy - 0.70, 0.02], [sx * 0.22, hy + 0.30, 0.02], 0.03))       # Fußholm
        out.append(G.rohr([sx * 0.20, hy - 0.66, 0.97], [sx * 0.20, hy - 0.66, 1.03], 0.016, '#2A2D33'))  # Griff
        out.append(G.rohr([sx * 0.04, hy + RH_AX[0], RH_AX[1]], [sx * 0.22, hy + 0.03, RH_AX[1]], 0.02))  # Lager
    out.append(G.rohr([0.0, hy + RH_AX[0], RH_AX[1]], 'p:PEN', 0.03, G.SCHWARZ, 0.3))         # Pendelarm
    out.append(G.rohr({'at': 'p:PEN', 'off': [-0.13, 0.0, 0.0]}, {'at': 'p:PEN', 'off': [0.13, 0.0, 0.0]}, 0.02))
    for sx in (-1, 1):                                                                          # Riemen zur Schlaufe
        out.append(G.rohr({'at': 'p:PEN', 'off': [sx * 0.12, 0.0, 0.0]}, {'at': 'p:ANK', 'off': [sx * 0.12, 0.0, 0.0]},
                          0.012, '#2B2B2B'))
    out.append(G.rohr({'at': 'p:ANK', 'off': [-0.14, 0.0, 0.0]}, {'at': 'p:ANK', 'off': [0.14, 0.0, 0.0]}, 0.045,
                      '#202329'))
    return out


def rh_poses():
    c = lambda t: 0.5 - 0.5 * math.cos(math.pi * t)
    keys = []
    for r, f0 in ((1, 0), (2, 58)):
        keys.append((f0, 'A' if r == 1 else 'A2', rh_pose(0.0)))
        keys += [(f0 + f, 'U%d' % (f0 + f), rh_pose(90.0 * c(f / 22))) for f in (6, 11, 17)]
        keys.append((f0 + 22, 'O%d' % r, rh_pose(90.0)))
        keys.append((f0 + 27, 'H%d' % r, rh_pose(90.0)))
        keys += [(f0 + f, 'D%d' % (f0 + f), rh_pose(90.0 - 100.0 * c((f - 27) / 25))) for f in (33, 40, 46)]
        keys.append((f0 + 52, 'B%d' % r, rh_pose(-10.0)))
    return timed(keys, 116)


_RH, _RH_KEYS = rh_poses()
mv('ex-reverse-hyperextension', _RH,
   ('Bauchlage auf dem Polster der Reverse-Hyper-Maschine (110 cm), Becken an der Hinterkante, Hände an den Griffen vorn; '
    'Füße in der Schlaufe des Pendels, Beine hängen gestreckt senkrecht.',
    {'U11': 'Die Hüfte streckt, die gestreckten Beine schwingen nach hinten oben; das Pendel schwingt mit.',
     'O1': 'Oben: Beine waagrecht in Verlängerung des Rumpfs, nicht überstrecken.',
     'D40': 'Die Beine schwingen zurück unter das Polster, Hüfte bis 100° gebeugt.'},
    'Oberkörper auf dem Polster.',
    'Überstrecken; Rumpf hebt ab.'),
   seq_of(_RH_KEYS),
   {'cam': [-3.2, -0.8, 1.30], 'target': [0.0, 0.10, 0.80], 'lens': 30},
   props=rh_props(), ground='none',
   soll={'A': {'huefteR': (90, 3), 'knieR': (0, 3)}, 'O1': {'huefteR': (0, 3)}, 'B1': {'huefteR': (100, 3)}})


# ---------- #2559 Rickshaw-Kreuzheben ----------
# Wie Trap-Bar-Kniebeuge (tb_pose: Neutralgriffe neben der Fußmitte, Schultern über den Griffen, Arme gestreckt);
# Knie 90°, mit den Griffen auf 25 cm steht der Rumpf RK_LEAN. Der Rickshaw-Rahmen (200 × 64 cm, Griffe auf den
# Seitenholmen) hängt am Pose-Punkt TB und hebt waagrecht mit; Scheiben auf Hörnern hinter der Figur.
RK_LEAN = 51.089                                # Griffe 25 cm bei Knie 90°


def rk_pose(e):
    e = round(e, 4)
    return SQ['tb_pose'](90.0 - 88.0 * e, RK_LEAN * (1 - e))


def rk_props():
    rel = lambda x, y, z=0.0: {'at': 'p:TB', 'off': [x, y, z]}
    gx, low = 0.32, -0.20
    out = []
    for sx in (-1, 1):
        out += [G.rohr(rel(sx * gx, -0.40, low), rel(sx * gx, 1.60, low), 0.03, G.SCHWARZ, 0.3),      # Seitenholm
                G.rohr(rel(sx * gx, -0.30, low), rel(sx * gx, -0.30, 0.0), 0.03, G.SCHWARZ, 0.3),      # Stütze vorn
                G.rohr(rel(sx * gx, 0.20, low), rel(sx * gx, 0.20, 0.0), 0.03, G.SCHWARZ, 0.3),        # Stütze hinten
                G.rohr(rel(sx * gx, -0.30, 0.0), rel(sx * gx, 0.20, 0.0), 0.02, G.SCHWARZ, 0.3),       # Griffholm
                G.rohr(rel(sx * gx, -0.12, 0.0), rel(sx * gx, 0.12, 0.0), 0.0175, G.METALL, 0.9),     # Griff
                G.rohr(rel(sx * gx, 1.20, low), rel(sx * gx, 1.20, 0.01), 0.03, G.SCHWARZ, 0.3),        # Hornstütze
                G.rohr(rel(sx * gx, 1.20, 0.01), rel(sx * (gx + 0.30), 1.20, 0.01), 0.025, G.METALL, 0.9),
                G.rohr(rel(sx * (gx + 0.03), 1.20, 0.01), rel(sx * (gx + 0.10), 1.20, 0.01), 0.225, RD_PLATE[2])]
    for y in (-0.40, 1.20, 1.60):
        out.append(G.rohr(rel(-gx, y, low), rel(gx, y, low), 0.03, G.SCHWARZ, 0.3))                  # Querstreben
    return out


def rk_poses():
    c = lambda t: 0.5 - 0.5 * math.cos(math.pi * t)
    keys = [(f, 'A' if f == 0 else 'U%d' % f, rk_pose(c(f / 38))) for f in (0, 10, 19, 29)]
    keys.append((38, 'O', rk_pose(1.0)))
    keys += [(f, 'D%d' % f, rk_pose(1 - c((f - 53) / 48))) for f in (53, 65, 77, 89)]
    return timed(keys, 101)


_RK, _RK_KEYS = rk_poses()
mv('ex-rickshaw-deadlift', _RK,
   ('Im Rickshaw-Rahmen: Fersen 30 cm, Griffe neben der Fußmitte 25 cm hoch; Knie 90°, Rumpf 52° vor, Neutralgriff, '
    'Arme gestreckt.',
    {'U19': 'Heben wie beim Kreuzheben: die Griffe steigen senkrecht, der Rahmen hebt waagrecht.',
     'O': 'Oben: aufrecht, Griffe 85 cm; Rahmen ruhig halten.',
     'D77': 'Absenken, bis der Rahmen aufsetzt.'},
    'Rahmen waagrecht, Rücken gerade.',
    'Rahmen kippt nach vorn.'),
   seq_of(_RK_KEYS),
   {'cam': [-2.6, -2.6, 1.20], 'target': [0.0, 0.30, 0.55], 'lens': 30},
   props=rk_props(), ground='none',
   soll={'A': {'knieR': (90, 3), 'ellbogenR': (0, 4)}, 'O': {'knieR': (2, 3)}})


# ---------- #2560 Roll Down ----------
# Stand (st_body, Fersen 25 cm, Knie bis 10°). Abrollen in Reihenfolge: Kopf zur Brust (Hals 35°), Brustwirbelsäule 40°
# (Drehung am Ansatz von upperchest), Lendenwirbelsäule 40° (am Ansatz von chest), zuletzt die Hüfte 70° (st_body lean)
# mit dem Becken RO_HY zurück, bis die senkrecht hängenden Arme mit den Fingerspitzen den Boden erreichen (Hüfte 100°
# statt 70°). Aufrollen umgekehrt: Becken zuerst, Kopf zuletzt. Zeiten gekürzt (2,6 s ab, 0,5 s unten, 2,6 s auf).
RO_SEG = {'neck': 35.0, 'tho': 40.0, 'lum': 40.0, 'hip': 100.0}     # Hüfte: Fingerspitzen bis an den Boden
RO_HY = 0.14
RO_ARMS = [b + s for s in 'LR' for b in ('clav', 'upperarm', 'forearm', 'hand')]


def ro_pose(g):
    """g = Anteile je Abschnitt (0–1)."""
    from ablauf_lib import turn
    p = OL['st_body'](2.0 + 8.0 * g['hip'], RO_SEG['hip'] * g['hip'], 0.125, 0.0, RO_HY * g['hip'])
    up = ['upperchest', 'neck', 'head'] + RO_ARMS
    p = turn(p, ['chest'] + up, RO_SEG['lum'] * g['lum'], 'x')
    p = turn(p, up, RO_SEG['tho'] * g['tho'], 'x')
    p = turn(p, ['neck', 'head'], RO_SEG['neck'] * g['neck'], 'x')
    for sd, sx in (('L', 1), ('R', -1)):
        for b in ('upperarm', 'forearm', 'hand'):
            p[b + sd] = dir_to(b + sd, [sx * 0.04, -0.02, -1.0])
    return p


def ro_poses():
    def ramp(t, a, b):
        x = min(1.0, max(0.0, (t - a) / (b - a)))
        return round(0.5 - 0.5 * math.cos(math.pi * x), 4)
    down = {'neck': (0.0, 0.25), 'tho': (0.15, 0.55), 'lum': (0.35, 0.75), 'hip': (0.55, 1.0)}
    up = {'hip': (0.0, 0.45), 'lum': (0.30, 0.65), 'tho': (0.50, 0.85), 'neck': (0.70, 1.0)}
    keys = []
    for f in range(0, 62, 6):
        t = f / 62
        keys.append((f, 'A' if f == 0 else 'R%d' % f, ro_pose({k: ramp(t, *v) for k, v in down.items()})))
    keys.append((62, 'O', ro_pose({k: 1.0 for k in down})))
    for f in range(74, 136, 6):
        t = (f - 74) / 62
        keys.append((f, 'U%d' % f, ro_pose({k: 1.0 - ramp(t, *v) for k, v in up.items()})))
    return timed(keys, 136)


_RO, _RO_KEYS = ro_poses()
mv('ex-roll-down', _RO,
   ('Stand, Fersen 25 cm, Arme hängen locker.',
    {'R12': 'Kinn zur Brust, dann rollt die Brustwirbelsäule ein.',
     'R36': 'Die Lendenwirbelsäule rollt ein, zuletzt beugt die Hüfte; Knie leicht gebeugt.',
     'O': 'Unten: die Fingerspitzen berühren den Boden vor den Zehen; locker hängen.',
     'U86': 'Aufrollen: das Becken richtet sich zuerst auf, Wirbel für Wirbel, der Kopf zuletzt.'},
    'Füße, Knie fast gestreckt.',
    'Flacher Rücken (es soll rollen).'),
   seq_of(_RO_KEYS),
   {'cam': [-3.2, -0.6, 0.90], 'target': [0.0, -0.05, 0.75], 'lens': 32},
   ground='none',
   soll={'A': {'knieR': (2, 3)}, 'O': {'knieR': (10, 3)}})


# ---------- #2561 RDL aus dem Defizit ----------
# Wie RDL (#2555, lb_pull) auf einer Box 15 cm (Fußspitzen an der Vorderkante, Pose dz); Langhantel 2 × 10 kg (Ø 33 cm
# Stahl). Knie 15 → 18°, Becken 30 cm zurück, Rumpf 0 → 95° (Parameter RDF_LEAN): Stange 22,5 cm über der Standfläche.
RDF_LEAN = 90.0
RDF_H = 0.15


def rdf_pose(e):
    e = round(e, 4)
    p = OL['lb_pull'](15.0 + 3.0 * e, RDF_LEAN * e, 0.30 * e, gx=0.26)
    return dict(p, dz=p.get('dz', 0.0) + RDF_H, BBz=p['BBz'] + RDF_H)


def rdf_poses():
    c = lambda t: 0.5 - 0.5 * math.cos(math.pi * t)
    keys = [(f, 'A' if f == 0 else 'U%d' % f, rdf_pose(c(f / 58))) for f in (0, 12, 23, 35, 46)]
    keys.append((58, 'O', rdf_pose(1.0)))
    keys.append((62, 'O2', rdf_pose(1.0)))
    keys += [(f, 'D%d' % f, rdf_pose(1 - c((f - 62) / 43))) for f in (71, 79, 88, 96)]
    keys.append((105, 'T', rdf_pose(0.0)))
    return timed(keys, 115)


_RDF, _RDF_KEYS = rdf_poses()
mv('ex-romanian-deadlift-from-deficit', _RDF,
   ('Auf einer Box (15 cm), Fußspitzen an der Vorderkante; Stand, Fersen 30 cm, Knie 15°; Langhantel 2 × 10 kg mit '
    'gestreckten Armen vor den Oberschenkeln, Obergriff 52 cm.',
    {'U23': 'Hüfte nach hinten, der Rumpf neigt vor; die Stange gleitet an den Beinen.',
     'O': 'Unten: Rumpf 95° vor, Stange 22 cm über der Standfläche; die Scheiben hängen tiefer als die Box.',
     'D79': 'Aufrichten, die Stange gleitet am Bein hoch.',
     'T': 'Oben kurz stehen.'},
    'Rücken gerade, Stange am Bein.',
    'Rundrücken am Ende.'),
   seq_of(_RDF_KEYS),
   {'cam': [-2.9, -1.6, 1.00], 'target': [0.0, 0.0, 0.70], 'lens': 30},
   props=G.kasten(0.0, 0.44, hoehe=RDF_H) + G.langhantel('BB', scheibe=(0.165, 0.03, '#24272F')), ground='none',
   soll={'A': {'knieR': (15, 3)}, 'O': {'rumpf': (95, 3), 'knieR': (18, 3)}})


# ---------- #2562 Einbeiniges RDL mit Kurzhantel ----------
# Gespiegelt zu #2539 (sk_build): Stand auf dem linken Bein, Knie 15°; das rechte Bein bleibt gestreckt in der
# Rumpflinie. Kurzhantel 12,5 kg in der rechten Hand (Neutralgriff), der Arm hängt senkrecht unter der Schulter.
SL_ANK = (0.085, 0.0, 0.088)


def sl_build(lean, hz, back):
    from ablauf_lib import ankle_to, body
    p = body((0.0, back, hz), lean, head=lean * 0.8)
    p = ankle_to(p, 'L', list(SL_ANK), pole=(0.0, -1.0, 0.0))
    a = math.radians(lean)
    d = [-0.02 * math.cos(a), math.sin(a), -math.cos(a)]
    for b in ('thigh', 'shin'):
        p[b + 'R'] = dir_to(b + 'R', d)
    p['footR'] = dir_to('footR', [0.0, -0.35 * math.cos(a) - 0.2, -1.0 + 0.6 * math.sin(a)])
    return p


def sl_at(lean, back):
    import messung
    from ablauf_carry import _arm_len, _grip, arm_exact
    hz = _bis(lambda z: messung.winkel(sl_build(lean, z, back), ROOT0)[0]['knieL'] - 15.0, 0.75, 0.97)
    p = sl_build(lean, round(hz, 4), back)
    S = joint(p, 'upperarmR')
    p = arm_exact(p, 'R', [S[0] - 0.01, S[1], S[2] - _arm_len('R') + 1e-4], [-0.6, 0.3, 0.0])
    S = joint(p, 'upperarmL')
    p = arm_exact(p, 'L', [S[0] - 0.03, S[1] - 0.05, S[2] - _arm_len('L') + 0.04], [0.6, 0.3, 0.0])
    g = _grip(p, 'R')
    return dict(p, DBx=g[0], DBy=g[1], DBz=g[2])


SL_LEAN = 77.0                                  # gemessen Rumpf 80°


def sl_pose(e):
    e = round(e, 4)
    return sl_at(SL_LEAN * e, 0.10 * e)


def sl_poses():
    c = lambda t: 0.5 - 0.5 * math.cos(math.pi * t)
    keys = [(f, 'A' if f == 0 else 'U%d' % f, sl_pose(c(f / 43))) for f in (0, 9, 17, 26, 34)]
    keys.append((43, 'O', sl_pose(1.0)))
    keys += [(f, 'D%d' % f, sl_pose(1 - c((f - 43) / 43))) for f in (52, 60, 69, 77)]
    keys.append((86, 'T', sl_pose(0.0)))
    return timed(keys, 96)


_SL, _SL_KEYS = sl_poses()
mv('ex-romanian-deadlift-single-leg', _SL,
   ('Stand auf dem linken Bein, Knie 15°; Kurzhantel 12,5 kg in der rechten Hand neben dem Oberschenkel.',
    {'U17': 'Rumpf neigt vor, das rechte Bein geht gestreckt nach hinten; die Hantel sinkt senkrecht unter der '
            'Schulter.',
     'O': 'Unten: Rumpf 80° vor, rechtes Bein in der Rumpflinie.',
     'D60': 'Aufrichten.',
     'T': 'Oben kurz stehen.'},
    'Becken waagrecht.',
    'Hüfte dreht auf.'),
   seq_of(_SL_KEYS),
   {'cam': [-3.4, -1.0, 1.00], 'target': [0.0, 0.05, 0.75], 'lens': 32},
   props=[{'t': 'dumbbells', 'hand': 'R', 'axis': 'y'}], ground='none',
   soll={'A': {'knieL': (15, 2)}, 'O': {'knieL': (15, 2), 'rumpf': (80, 3), 'knieR': (0, 3)}})


# ---------- #2563 Glute Kickback mit Miniband im Vierfüßlerstand ----------
# Vierfüßlerstand (kq_leg/quad_stance); das rechte Bein streckt aus Knie 90° unter der Hüfte nach hinten oben, bis es
# gestreckt waagrecht steht (Hüfte = Rumpfneigung − 90°). Miniband um den rechten Mittelfuß (Pose-Punkt MF), beide
# Enden unter den Handflächen.
def rbk_pose(e):
    from ablauf_hip_abduction import QA_LEAN
    from lib import fk
    e = round(e, 4)
    p = kq_leg('R', QA_LEAN - 90.0 * e, 90.0 * (1 - e))
    a, t = fk(p, ROOT0)['footR']
    m = [a[i] + 0.45 * (t[i] - a[i]) for i in range(3)]
    return dict(p, MFx=m[0], MFy=m[1], MFz=m[2])


def rbk_poses():
    c = lambda t: 0.5 - 0.5 * math.cos(math.pi * t)
    keys = [(f, 'A' if f == 0 else 'U%d' % f, rbk_pose(c(f / 19))) for f in (0, 5, 10, 14)]
    keys.append((19, 'O', rbk_pose(1.0)))
    keys.append((29, 'O2', rbk_pose(1.0)))
    keys += [(f, 'D%d' % f, rbk_pose(1 - c((f - 29) / 34))) for f in (37, 46, 54)]
    return timed(keys, 63)


_RBK, _RBK_KEYS = rbk_poses()
mv('ex-rubber-band-glute-kickback', _RBK,
   ('Vierfüßlerstand auf der Matte; Miniband um den rechten Mittelfuß, beide Enden unter den Handflächen, leicht '
    'gespannt.',
    {'U10': 'Die rechte Ferse stößt nach hinten oben, das Knie streckt; das Band dehnt sich.',
     'O': 'Oben: Bein gestreckt waagrecht auf Hüfthöhe; kurz halten.',
     'D46': 'Zurück unter die Hüfte.'},
    'Rücken, Becken.',
    'Hohlkreuz.'),
   seq_of(_RBK_KEYS),
   {'cam': [-2.6, -0.6, 0.75], 'target': [0.0, 0.05, 0.40], 'lens': 30},
   props=[G.matte((0.0, -0.05), laengs='y')] + [{'t': 'line', 'from': 'p:MF', 'to': 'hand' + sd, 'r': 0.007,
                                                  'color': '#C8323A'} for sd in 'LR'],
   ground='floor',
   soll={'A': {'knieR': (90, 3)}, 'O': {'knieR': (0, 3)}})


# ---------- #2564 Good Morning im Sitzen ----------
# Sitz auf einer Box (45 cm) im Power Rack: Hüftgelenke SG_HZ (gemessen 54 cm) bleiben fest, Fersen 70 cm, Schienbeine
# senkrecht (Sprunggelenke unter den Knien). Stange tief auf den hinteren Schultern (3 cm unter, 5 cm hinter den
# Schultergelenken, Hände 85 cm) wie gm_body; der Rumpf neigt 0 → 70° zwischen die Knie.
SG_HZ = 0.535
SG_AX = 0.35
SG_STEEL = (0.165, 0.03, '#24272F')


def sg_pose(lean):
    from ablauf_carry import arm_exact, foot_dir
    from ablauf_lib import ankle_to, body
    from lib import chest_frame, fk
    p = body((0.0, 0.0, SG_HZ), round(lean, 3), head=-lean * 0.6)
    for sd, sx in (('L', 1), ('R', -1)):
        h = joint(p, 'thigh' + sd)
        ky = h[1] - math.sqrt(0.45 ** 2 - (SG_AX - abs(h[0])) ** 2)
        p = ankle_to(p, sd, [sx * SG_AX, ky, 0.088], pole=(sx * 0.5, -1.0, 0.3), foot=foot_dir(sx, 0.3))
    O, u, n, x = chest_frame(p, ROOT0)
    f = fk(p, ROOT0)
    m = [(f['upperarmL'][0][i] + f['upperarmR'][0][i]) / 2 for i in range(3)]
    bar = [m[i] - 0.05 * n[i] - 0.03 * u[i] for i in range(3)]
    for sd, sx in (('L', 1), ('R', -1)):
        t = [bar[0] + sx * 0.425, bar[1], bar[2]]
        p = arm_exact(p, sd, t, [sx * 0.2 - 0.6 * n[0] - u[0], -0.6 * n[1] - u[1], -0.6 * n[2] - u[2]])
    return dict(p, BBx=bar[0], BBy=bar[1], BBz=bar[2])


SG_LEAN = 67.0                                  # gemessen Rumpf 70°
_SG, _SG_KEYS = _updown(lambda e: sg_pose(SG_LEAN * e), 48, 10, 38)
mv('ex-seated-good-mornings', _SG,
   ('Im Power Rack auf einer Box (45 cm): Füße breit (Fersen 70 cm), Schienbeine senkrecht; Langhantel 2 × 10 kg tief '
    'auf den hinteren Schultern, Hände 85 cm; Rumpf aufrecht.',
    {'U20': 'Der Rumpf neigt sich mit geradem Rücken zwischen die Knie; die Stange beschreibt einen Bogen um die Hüfte.',
     'O': 'Unten: Rumpf 70° vor, Stange 8 cm über den Sicherheitsablagen; kurz halten.',
     'D74': 'Aufrichten.'},
    'Gesäß auf der Box, Füße, Rücken gerade.',
    'Rundrücken.'),
   seq_of(_SG_KEYS),
   {'cam': [-1.05, -3.0, 1.55], 'target': [0.0, -0.10, 0.62], 'lens': 30},
   props=G.kasten(0.0, 0.20, hoehe=0.45, breit=0.40, tief=0.40) + G.rack(0.0, -0.70, ablage=0.65)
   + G.langhantel('BB', scheibe=SG_STEEL), ground='none',
   soll={'A': {'rumpf': (0, 3)}, 'O': {'rumpf': (70, 3)}})


# ---------- #2565 Pancake Good Morning im Grätschsitz ----------
# Grätschsitz am Boden (Hüftgelenke 10 cm hoch wie long_sit), Beine gestreckt je 55° abgespreizt, Zehen nach oben,
# Fersen auf der Matte; Hände hinter dem Nacken, Ellbogen offen. Das Becken kippt, der gerade Rumpf neigt 0 → 45° vor.
PG_ABD = 55.0


def pg_pose(lean):
    from ablauf_lib import body, hand_body
    from ablauf_calf_raise import LS_ANK_Z, LS_HIP
    p = body((0.0, -LS_HIP[0], LS_HIP[1]), round(lean, 3), head=lean)
    L = 0.45 + 0.402
    for sd, sx in (('L', 1), ('R', -1)):
        h = joint(p, 'thigh' + sd)
        hor = math.sqrt(L ** 2 - (h[2] - LS_ANK_Z) ** 2)
        a = math.radians(PG_ABD)
        v = [sx * hor * math.sin(a), -hor * math.cos(a), LS_ANK_Z - h[2]]
        p['thigh' + sd] = dir_to('thigh' + sd, v)
        p['shin' + sd] = dir_to('shin' + sd, v)
        p['foot' + sd] = dir_to('foot' + sd, [0.0, -0.15, 1.0])
        p = hand_body(p, sd, (-0.10, 0.17, 0.04), (0.0, 0.3, 1.0), hand=(0.1, 0.2, -1.0))
    return p


_PG, _PG_KEYS = _updown(lambda e: pg_pose(45.0 * e), 43, 10, 43)
mv('ex-seated-pancake-good-morning', _PG,
   ('Grätschsitz auf der Matte: Beine gestreckt 110° auseinander, Zehen nach oben; Rumpf aufrecht, Hände hinter dem '
    'Nacken, Ellbogen offen.',
    {'U18': 'Das Becken kippt nach vorn, der gerade Rumpf neigt sich zwischen die Beine.',
     'O': 'Unten: Rumpf 45° vor, Rücken gerade; kurz halten.',
     'D71': 'Aufrichten.'},
    'Beine, Knie gestreckt, Ellbogen offen.',
    'Rundrücken.'),
   seq_of(_PG_KEYS),
   {'cam': [-1.75, -1.75, 0.60], 'target': [0.0, -0.25, 0.35], 'lens': 30},
   props=[G.matte((0.0, -0.30), laengs='x')], ground='floor',
   soll={'A': {'rumpf': (0, 3), 'knieR': (0, 3)}, 'O': {'rumpf': (45, 3), 'knieR': (0, 3)}})


# ---------- #2566 Einbeinige Glute Bridge ----------
# Rückenlage wie gbr_body (Knie 90° bei Becken 10 cm, Arme neben dem Körper); das linke Bein gestreckt in Verlängerung
# des rechten Oberschenkels und hebt mit ihm.
def sgb_pose(e):
    from lib import fk
    p = gbr_body(round(0.10 + 0.18 * e, 4), GBR_ANK_Y, arms='floor')
    f = fk(p, ROOT0)
    a, b = f['thighR']
    v = [b[i] - a[i] for i in range(3)]
    p['thighL'] = dir_to('thighL', v)
    p['shinL'] = dir_to('shinL', v)
    p['footL'] = dir_to('footL', [0.0, -0.25 * v[2], 1.0])
    return p


_SGB, _SGB_KEYS = _updown(sgb_pose, 24, 19, 38)
mv('ex-single-glutebridge', _SGB,
   ('Rückenlage auf der Matte: rechtes Knie 90°, rechter Fuß flach; linkes Bein gestreckt in Verlängerung des rechten '
    'Oberschenkels; Arme neben dem Körper.',
    {'U10': 'Die rechte Ferse drückt, das Becken hebt; das linke Bein bleibt in der Linie des rechten Oberschenkels.',
     'O': 'Oben: Schultern, Hüfte und rechtes Knie in einer Linie, Becken waagrecht; halten.',
     'D59': 'Langsam senken.'},
    'Becken waagrecht (keine Seite sinkt), Schultern.',
    'Becken kippt zur freien Seite.'),
   seq_of(_SGB_KEYS),
   {'cam': [-1.2, -2.3, 0.50], 'target': [0.0, -0.55, 0.25], 'lens': 30},
   props=[G.matte((0.0, -0.45), 'y')], ground='floor',
   soll={'A': {'knieR': (90, 3), 'knieL': (0, 3)}, 'O': {'knieL': (0, 3)}})


# ---------- #2567 Einbeiniges Kreuzheben mit Kurzhantel ----------
# Wie sl_build (Stand links, Knie 15°), aber der rechte Fuß hängt am Anfang 5 cm über dem Boden (rechtes Knie SDL_KR
# gebeugt, streckt mit der Neigung); Hüfte des Standbeins 0 → 80°. Die rechte Hand führt die Hantel vor die Mitte,
# zuletzt vor das linke Schienbein, Arm hängt senkrecht.
SDL_KR = 32.0


def sdl_build(lean, hz, back, kr):
    p = sl_build(lean, hz, back)
    a = math.radians(lean)
    d = [-0.02 * math.cos(a), math.sin(a), -math.cos(a)]
    k = -math.radians(kr)
    s = [d[0], d[1] * math.cos(k) + d[2] * math.sin(k), d[2] * math.cos(k) - d[1] * math.sin(k)]
    p['shinR'] = dir_to('shinR', s)
    return p


def sdl_at(lean, back, e):
    import messung
    from ablauf_carry import _arm_len, _grip, arm_exact
    kr = SDL_KR * (1 - min(1.0, e * 3))
    hz = _bis(lambda z: messung.winkel(sdl_build(lean, z, back, kr), ROOT0)[0]['knieL'] - 15.0, 0.75, 0.97)
    p = sdl_build(lean, round(hz, 4), back, kr)
    S = joint(p, 'upperarmR')
    L = _arm_len('R') - 1e-4
    dx = 0.13 + 0.07 * e
    dy = 0.08 * (1 - e)
    p = arm_exact(p, 'R', [S[0] + dx, S[1] - dy, S[2] - math.sqrt(L ** 2 - dx ** 2 - dy ** 2)], [-0.6, 0.3, 0.0])
    S = joint(p, 'upperarmL')
    p = arm_exact(p, 'L', [S[0] - 0.03, S[1] - 0.05, S[2] - _arm_len('L') + 0.04], [0.6, 0.3, 0.0])
    g = _grip(p, 'R')
    return dict(p, DBx=g[0], DBy=g[1], DBz=g[2])


SDL_LEAN = 64.0                                 # gemessen Hüfte links 80°


def sdl_pose(e):
    e = round(e, 4)
    return sdl_at(SDL_LEAN * e, 0.10 * e, e)


def sdl_poses():
    c = lambda t: 0.5 - 0.5 * math.cos(math.pi * t)
    keys = [(f, 'A' if f == 0 else 'U%d' % f, sdl_pose(c(f / 48))) for f in (0, 10, 19, 29, 38)]
    keys.append((48, 'O', sdl_pose(1.0)))
    keys += [(f, 'D%d' % f, sdl_pose(1 - c((f - 53) / 43))) for f in (53, 62, 70, 79, 87)]
    keys.append((96, 'T', sdl_pose(0.0)))
    return timed(keys, 106)


_SDL, _SDL_KEYS = sdl_poses()
mv('ex-single-leg-deadlift-with-dumbbell', _SDL,
   ('Stand auf dem linken Bein, Knie 15°; rechter Fuß 5 cm über dem Boden neben dem linken; Kurzhantel 12,5 kg in der '
    'rechten Hand vor dem Oberschenkel, Neutralgriff.',
    {'U19': 'Die linke Hüfte beugt, das rechte Bein hebt gestreckt nach hinten in die Rumpflinie; die Hantel sinkt '
            'senkrecht vor das linke Schienbein.',
     'O': 'Unten: Hüfte links 80° gebeugt, Becken waagrecht.',
     'D70': 'Gesäß und hinterer Oberschenkel links ziehen zurück in den Stand.',
     'T': 'Oben kurz stehen.'},
    'Linker Fuß, Becken waagrecht, Rücken gerade.',
    'Becken dreht auf; Rundrücken; Standknie streckt durch.'),
   seq_of(_SDL_KEYS),
   {'cam': [-3.4, -1.0, 1.00], 'target': [0.0, 0.05, 0.80], 'lens': 32},
   props=[{'t': 'dumbbells', 'hand': 'R', 'axis': 'y'}], ground='none',
   soll={'A': {'knieL': (15, 2)}, 'O': {'knieL': (15, 2), 'huefteL': (80, 3), 'knieR': (0, 3)}})


# ---------- #2568 Sit and Reach ----------
# Langsitz (long_sit, Fußsohlen senkrecht); das Becken kippt um lean, der Rücken rundet zusätzlich um bis zu SR_ROUND
# (Brustwirbelsäule), der Kopf folgt. Arme gestreckt, die Fingerspitzen (Ende der Hand) gleiten von Schulterhöhe nach
# vorn unten bis knapp über die Zehenspitzen.
SR_ROUND = 20.0


def sr_body(lean, rnd):
    from ablauf_calf_raise import long_sit
    p = long_sit(0.0, lean=round(lean, 3))
    p.update(spine=lean + rnd * 0.5, chest=lean + rnd, upperchest=lean + rnd, neck=lean + rnd, head=lean + rnd * 0.6)
    return p


def sr_arms(p, tip_z):
    from lib import fk
    f = fk(p, ROOT0)
    out = {}
    for sd, sx in (('L', 1), ('R', -1)):
        S = f['upperarm' + sd][0]
        La = sum(math.dist(*f[b + sd]) for b in ('upperarm', 'forearm', 'hand'))
        s = max(-1.0, min(1.0, (S[2] - tip_z) / La))
        d = [-sx * 0.03, -math.sqrt(1 - s * s), -s]
        for b in ('upperarm', 'forearm', 'hand'):
            p[b + sd] = dir_to(b + sd, d)
    return p


def sr_tip(p):
    from lib import fk
    return fk(p, ROOT0)['handR'][1]


SR_LEAN = 35.0                                  # gemessen Hüfte 134°
SR_TIP_Z = (0.61, 0.30)                         # Fingerspitzen: waagrechte Arme im Sitz, vorn über den Zehen (24 cm)


def sr_pose(e):
    e = round(e, 4)
    return sr_arms(sr_body(SR_LEAN * e, SR_ROUND * e), SR_TIP_Z[0] + (SR_TIP_Z[1] - SR_TIP_Z[0]) * e)


_SR, _SR_KEYS = _updown(sr_pose, 43, 14, 38)
mv('ex-sit-reach', _SR,
   ('Langsitz auf der Matte: Beine gestreckt geschlossen, Fußsohlen senkrecht; Rumpf aufrecht, Arme gestreckt waagrecht '
    'nach vorn.',
    {'U18': 'Die Hüfte beugt, der Rücken rundet sich; die Fingerspitzen gleiten nach vorn zu den Zehen.',
     'O': 'Vorn: Fingerspitzen über die Zehen hinaus; halten, ohne zu wippen.',
     'D73': 'Zurück in den aufrechten Sitz.'},
    'Knie gestreckt am Boden.',
    'Knie beugen; Wippen.'),
   seq_of(_SR_KEYS),
   {'cam': [-2.6, -0.55, 0.50], 'target': [0.0, -0.45, 0.35], 'lens': 30},
   props=[G.matte((0.0, -0.45), 'y')], ground='floor',
   soll={'A': {'huefteR': (90, 3), 'knieR': (0, 3)}, 'O': {'huefteR': (135, 3), 'knieR': (0, 3)}})


# ---------- #2569 Kreuzheben mit gestreckten Beinen an der Multipresse ----------
# lb_pull mit Knie 10° und Obergriff 52 cm: die Stange bleibt exakt senkrecht 10 cm vor den Sprunggelenken (Führung der
# Multipresse); Gesäß 25 cm zurück, Rumpf 0 → 80°. Scheiben 2 × 10 kg (Ø 33 cm).
SM_LEAN = 76.48                                 # gemessen Rumpf 80°


def sm_pose(e):
    e = round(e, 4)
    return OL['lb_pull'](10.0, SM_LEAN * e, 0.25 * e, gx=0.26)


def sm_props():
    rel = lambda x: {'at': 'p:BB', 'off': [x, 0.0, 0.0]}
    return (G.multipresse(-0.10, 'BB', scheiben=0)
            + [{'t': 'line', 'from': rel(s * 0.785), 'to': rel(s * 0.815), 'r': 0.165, 'color': '#24272F'}
               for s in (-1, 1)])


def sm_poses():
    c = lambda t: 0.5 - 0.5 * math.cos(math.pi * t)
    keys = [(f, 'A' if f == 0 else 'U%d' % f, sm_pose(c(f / 48))) for f in (0, 10, 19, 29, 38)]
    keys.append((48, 'O', sm_pose(1.0)))
    keys += [(f, 'D%d' % f, sm_pose(1 - c((f - 53) / 38))) for f in (53, 61, 68, 76, 84)]
    keys.append((91, 'T', sm_pose(0.0)))
    return timed(keys, 101)


_SM, _SM_KEYS = sm_poses()
mv('ex-smith-machine-stiff-legged-deadlift', _SM,
   ('An der Multipresse (2 × 10 kg): Stand, Fersen 25 cm, Stange über der Fußmitte; Obergriff 52 cm, Stange '
    'ausgehakt, Arme gestreckt, Knie 10°.',
    {'U19': 'Gesäß nach hinten, der Rumpf neigt sich vor; die Stange gleitet in der Führung senkrecht nach unten.',
     'O': 'Unten: Rumpf 80° vor, Gesäß 25 cm zurück, Knie weiter 10°.',
     'D68': 'Aufrichten.',
     'T': 'Oben kurz stehen.'},
    'Knie 10°, Rücken.',
    'Rundrücken.'),
   seq_of(_SM_KEYS),
   {'cam': [-2.6, -1.9, 1.30], 'target': [0.0, -0.05, 0.75], 'lens': 30},
   props=sm_props(), ground='none',
   soll={'A': {'knieR': (10, 2)}, 'O': {'knieR': (10, 2), 'rumpf': (80, 2)}})


# ---------- #2570 Snap Down ----------
# Stand auf den Ballen (Fersen 8 cm hoch, Sprunggelenke ±12,5 cm), Arme gestreckt über dem Kopf; kleiner Sprung (5 cm),
# Landung mit Sprunggelenken ±17,5 cm in Knie 70°, Hüfte 80°, Rumpf 45° vor, Arme gestreckt hinter der Hüfte
# (bj_stand aus ablauf_jump); halten, aufrichten und zurück auf die Ballen.
JP = _load('ablauf_jump')


def snd_poses():
    bs = JP['bj_stand']
    S, _ = bs(0.0, 0.0, 3.0, 2.0, (180.0, 10.0), heel=0.08, x=0.125)
    U = dict(S, dz=S.get('dz', 0) + 0.05)
    for sd in 'LR':
        U['foot' + sd] = S['foot' + sd]
    T, _ = bs(0.0, 0.0, 20.0, 15.0, (40.0, 15.0), x=0.175)
    L, _ = bs(0.0, 0.0, 70.0, 45.0, (-40.0, 10.0), x=0.175)
    M, _ = bs(0.0, 0.0, 30.0, 15.0, (90.0, 10.0), x=0.175)
    E, _ = bs(0.0, 0.0, 3.0, 2.0, (180.0, 10.0), heel=0.08, x=0.175)
    keys = [('S', 4), ('U', 3), ('T', 4), ('L', 3), ('L2', 14), ('M', 10), ('E', 10)]
    poses = {'S': S, 'U': U, 'T': T, 'L': L, 'L2': L, 'M': M, 'E': E}
    return poses, keys


_SND, _SND_KEYS = snd_poses()
mv('ex-snap-down', _SND,
   ('Stand auf den Ballen (Fersen 8 cm hoch), Fersen 25 cm auseinander, Arme gestreckt senkrecht über dem Kopf.',
    {'U': 'Kleiner Sprung: 5 cm abheben.',
     'T': 'Landung mit den Füßen 35 cm auseinander; die Arme schwingen gestreckt nach unten.',
     'L': 'Gelandet: Knie 70°, Hüfte 80°, Rumpf 45° vor, Hände hinter der Hüfte; Fersen am Boden, halten.',
     'M': 'Aufrichten, die Arme schwingen vorn herum nach oben.',
     'E': 'Zurück auf die Ballen, Arme über dem Kopf.'},
    'Landung leise, Fersen setzen ab.',
    'Knie fallen nach innen bei der Landung.'),
   seq_of(_SND_KEYS),
   {'cam': [-3.4, -1.0, 1.10], 'target': [0.0, 0.0, 0.95], 'lens': 32}, ground='none',
   soll={'S': {'knieR': (3, 2)}, 'L': {'knieR': (70, 2), 'huefteR': (80, 3), 'rumpf': (45, 2), 'fussabstand': (35, 2)}})


# ---------- #2571 Speed Deadlift ----------
# Bahn wie Kreuzheben (dl_cycle, Obergriff 52 cm), aber explosiv: 0,7 s heben, 0,2 s oben, 1,1 s absetzen, 0,6 s
# Pause mit den Händen am Griff. 15-kg-Bumper Ø 45 cm, gelb.
SPD_PLATE = (0.225, 0.05, '#D8A520')
_SPD_K, _SPD_END = dl_cycle(0.26, t_lift=9, t_up=8, t_hold=5, t_down1=11, t_down2=15)
_SPD, _SPD_KEYS = timed(_SPD_K + [(_SPD_END, 'P', _SPD_K[0][2])], _SPD_END + 14)
mv('ex-speed-deadlift', _SPD,
   ('Langhantel mit zwei 15-kg-Bumpern (Ø 45 cm) über der Fußmitte, Stange 22,5 cm hoch; Ausgangslage wie beim '
    'Kreuzheben: Fersen 30 cm, Obergriff 52 cm, Knie 90°, Rumpf 55° vor, Arme gestreckt.',
    {'A3': 'Explosiv abheben, gleiche Bahn wie beim Kreuzheben.',
     'T': 'Oben: aufrecht, kurz.',
     'C28': 'Kontrolliert absetzen.',
     'P': 'Scheiben stehen; die Hände bleiben am Griff, kurze Pause.'},
    'Rücken gerade.',
    'Stange springt vom Boden zurück (Touch and Go).'),
   seq_of(_SPD_KEYS),
   {'cam': [-3.6, -1.9, 0.90], 'target': [0.0, 0.0, 0.70], 'lens': 32},
   props=G.langhantel('BB', scheibe=SPD_PLATE), ground='none',
   soll={'A0': {'knieR': (90, 2)}, 'T': {'knieR': (2, 2)}})


# ---------- #2572 Pancake Good Morning im Stand ----------
# Weiter Stand (Fersen 90 cm, Fußspitzen 15° außen, Knie gestreckt; st_body mit Knie 2°), Hände am Hinterkopf wie
# pg_pose; Gesäß 25 cm zurück, Rumpf 0 → 90°.
def spg_pose(lean, hy):
    from ablauf_lib import hand_body
    p = OL['st_body'](2.0, round(lean, 3), 0.45, 15.0, round(hy, 4))
    for sd in 'LR':
        p = hand_body(p, sd, (-0.10, 0.17, 0.04), (0.0, 0.3, 1.0), hand=(0.1, 0.2, -1.0))
    return p


SPG_LEAN = 85.46                                # gemessen Rumpf 90°
_SPG, _SPG_KEYS = _updown(lambda e: spg_pose(SPG_LEAN * e, 0.25 * e), 43, 10, 43)
mv('ex-standing-pancake-good-morning', _SPG,
   ('Weiter Stand: Fersen 90 cm, Fußspitzen 15° außen, Knie gestreckt; Hände am Hinterkopf, Ellbogen seitlich.',
    {'U18': 'Gesäß nach hinten, der gerade Rumpf neigt sich zwischen die Beine.',
     'O': 'Unten: Rumpf waagrecht (90° vor), Gesäß 25 cm zurück; kurz halten.',
     'D71': 'Aufrichten.'},
    'Rücken gerade, Füße.',
    'Rundrücken.'),
   seq_of(_SPG_KEYS),
   {'cam': [-2.4, -2.4, 1.00], 'target': [0.0, 0.0, 0.85], 'lens': 32}, ground='none',
   soll={'A': {'knieR': (2, 2), 'fussabstand': (90, 2)}, 'O': {'rumpf': (90, 2), 'knieR': (2, 2)}})


# ---------- #2573 Pancake-Dehnung im Stand ----------
# Sehr weiter Stand (Fersen 120 cm, Fußspitzen gerade, Knie gestreckt; st_body mit Knie 2°); der Rumpf neigt bis 100°
# vor, die Hände legen 30 cm vor der Fußlinie flach auf den Boden; zum Aufrichten schieben sich die Hände an den
# Oberschenkeln hoch.
def stp_body(lean, hy):
    return OL['st_body'](2.0, round(lean, 3), 0.60, 0.0, round(hy, 4))


STP_LEAN = 101.0                                # Rumpf 107°: Hände flach am Boden 30 cm vor der Fußlinie


def stp_hang(p):
    """Arme hängen gestreckt senkrecht."""
    for sd, sx in (('L', 1), ('R', -1)):
        for b in ('upperarm', 'forearm'):
            p[b + sd] = dir_to(b + sd, [sx * 0.05, 0.0, -1.0])
        p['hand' + sd] = dir_to('hand' + sd, [sx * 0.05, -0.05, -1.0])
    return p


def stp_floor(e):
    from ablauf_lib import hand_to
    p = stp_body(STP_LEAN * e, 0.10 * e)
    if e < 1.0:
        return stp_hang(p)
    for sd, sx in (('L', 1), ('R', -1)):
        p = hand_to(p, sd, [sx * 0.18, -0.30, 0.072], (sx * 0.6, 0.4, 0.2), hand=[sx * 0.05, -1.0, -0.03])
    return p


def stp_thigh(e, u):
    """Aufrichten mit den Händen am Oberschenkel, u = Stelle am Oberschenkel (0 Knie, 1 Hüfte)."""
    from ablauf_lib import hand_to
    from lib import fk
    p = stp_body(STP_LEAN * e, 0.10 * e)
    f = fk(p, ROOT0)
    for sd, sx in (('L', 1), ('R', -1)):
        h, k = f['thigh' + sd]
        m = [k[i] + u * (h[i] - k[i]) for i in range(3)]
        p = hand_to(p, sd, [m[0] - sx * 0.02, m[1] - 0.08, m[2]], (sx * 0.8, 0.5, 0.0), hand=[sx * 0.3, -0.3, -1.0])
    return p


def stp_poses():
    c = lambda t: 0.5 - 0.5 * math.cos(math.pi * t)
    keys = [(f, 'A' if f == 0 else 'U%d' % f, stp_floor(min(0.97, c(f / 44)))) for f in (0, 12, 24, 36)]
    keys += [(48, 'O', stp_floor(1.0)), (108, 'O2', stp_floor(1.0)),
             (118, 'R1', stp_thigh(0.6, 0.3)), (130, 'R2', stp_thigh(0.25, 0.7))]
    return timed(keys, 144)


_STP, _STP_KEYS = stp_poses()
mv('ex-standing-pancake', _STP,
   ('Sehr weiter Stand: Fersen 120 cm, Fußspitzen gerade, Knie gestreckt; Arme hängen.',
    {'U24': 'Der Rumpf neigt sich mit geradem Rücken zwischen die Beine.',
     'O': 'Unten: Rumpf 107° vor, Hände flach auf dem Boden 30 cm vor der Fußlinie; halten.',
     'R1': 'Aufrichten: die Hände an die Oberschenkel und hochschieben.'},
    'Füße, Knie gestreckt.',
    'Wippen.'),
   seq_of(_STP_KEYS),
   {'cam': [-2.4, -2.4, 0.80], 'target': [0.0, -0.05, 0.65], 'lens': 32}, ground='none',
   soll={'A': {'knieR': (2, 2), 'fussabstand': (120, 2)}, 'O': {'rumpf': (107, 3), 'knieR': (2, 2)}})


# ---------- #2574 Good Morning mit gestreckten Beinen ----------
# Wie #2523 (gm_body, Stange hoch auf dem Trapez, Hände 80 cm), aber Knie fest 3°, Fersen 40 cm; Gesäß 18 cm zurück,
# Rumpf 2 → 90°.
SLG_LEAN = 85.46                                # gemessen Rumpf 90°


def slg_pose(e):
    e = round(e, 4)
    return gm_body(2.0 + (SLG_LEAN - 2.0) * e, -0.05 + 0.18 * e, knee=3.0, gx=0.20, hands=0.40, bb=GMH_BB)


def slg_poses():
    c = lambda t: 0.5 - 0.5 * math.cos(math.pi * t)
    keys = [(f, 'A' if f == 0 else 'U%d' % f, slg_pose(c(f / 53))) for f in (0, 11, 21, 32, 42)]
    keys.append((53, 'O', slg_pose(1.0)))
    keys.append((58, 'O2', slg_pose(1.0)))
    keys += [(f, 'D%d' % f, slg_pose(1 - c((f - 58) / 48))) for f in (68, 77, 87, 96)]
    return timed(keys, 106)


_SLG, _SLG_KEYS = slg_poses()
mv('ex-stiff-leg-barbell-good-morning', _SLG,
   ('Langhantel (2 × 10 kg) hoch auf dem oberen Trapez, Hände 80 cm, Ellbogen unten; Fersen 40 cm, Knie 3°, Rumpf '
    'aufrecht.',
    {'U21': 'Hüfte nach hinten schieben, der gerade Rumpf neigt sich vor; die Knie bleiben fast gestreckt.',
     'O': 'Unten: Rumpf waagrecht (90° vor), Gesäß 18 cm zurück.',
     'D77': 'Aufrichten.'},
    'Beine, Rücken gerade.',
    'Knie beugen.'),
   seq_of(_SLG_KEYS),
   {'cam': [-2.7, -2.0, 2.10], 'target': [0.0, 0.05, 0.85], 'lens': 30},
   props=G.langhantel('BB', scheibe=(0.225, 0.045, '#2E7D4F')) + G.rack(0.0, 0.95), ground='floor',
   soll={'A': {'knieR': (3, 2), 'rumpf': (2, 3)}, 'O': {'rumpf': (90, 2), 'knieR': (3, 2)}})


# ---------- #2575 Kreuzheben mit gestreckten Beinen (Langhantel) ----------
# lb_pull mit Knie 10° und Obergriff 52 cm: die gestreckten Arme halten die Stange über dem Fußrücken (10 cm vor den
# Sprunggelenken), Hüftgelenk 15 cm zurück, Hüfte 7 → 97° (90° Beugung). Scheiben 2 × 10 kg Stahl Ø 33 cm.
SLD_LEAN = 79.0                                 # gemessen Hüfte 97°, Rumpf 83°
SLD_PLATE = (0.165, 0.03, '#24272F')


def sld_pose(e):
    e = round(e, 4)
    return OL['lb_pull'](10.0, SLD_LEAN * e, 0.15 * e, gx=0.26)


def sld_poses():
    c = lambda t: 0.5 - 0.5 * math.cos(math.pi * t)
    keys = [(f, 'A' if f == 0 else 'U%d' % f, sld_pose(c(f / 53))) for f in (0, 11, 21, 32, 42)]
    keys.append((53, 'O', sld_pose(1.0)))
    keys += [(f, 'D%d' % f, sld_pose(1 - c((f - 58) / 38))) for f in (58, 66, 73, 81, 88)]
    keys.append((96, 'T', sld_pose(0.0)))
    return timed(keys, 106)


_SLD, _SLD_KEYS = sld_poses()
mv('ex-stiff-legged-barbell-deadlift', _SLD,
   ('Stand, Fersen 25 cm, Knie 10°; Langhantel (2 × 10 kg) im Obergriff 52 cm, Arme gestreckt, Stange am Oberschenkel.',
    {'U21': 'Hüfte nach hinten, der gerade Rumpf neigt sich vor; die Stange senkt sich vor den Beinen.',
     'O': 'Unten: Hüfte 90° gebeugt, Stange über den Fußrücken; Knie weiter 10°.',
     'D73': 'Aufrichten.',
     'T': 'Oben kurz stehen.'},
    'Knie, Rücken gerade.',
    'Rundrücken; Knie beugen stark.'),
   seq_of(_SLD_KEYS),
   {'cam': [-3.6, -1.9, 0.90], 'target': [0.0, 0.0, 0.70], 'lens': 32},
   props=G.langhantel('BB', scheibe=SLD_PLATE), ground='none',
   soll={'A': {'knieR': (10, 2)}, 'O': {'knieR': (10, 2), 'huefteR': (97, 3)}})


# ---------- #2576 Kreuzheben mit gestreckten Beinen (Kurzhanteln) ----------
# Körper wie #2575 (lb_pull, Knie 10°, Hüftgelenk 15 cm zurück, Hüfte 90° gebeugt). Die gestreckten Arme führen die
# Kurzhanteln (Neutralgriff) von seitlich an den Oberschenkeln (±20 cm) vor die Schienbeine bis über die Fußrücken
# (±13 cm, 10 cm vor den Sprunggelenken).
def sdd_pose(e):
    from ablauf_carry import _arm_len, _grip, arm_exact
    e = round(e, 4)
    p = sld_pose(e)
    for sd, sx in (('L', 1), ('R', -1)):
        S = joint(p, 'upperarm' + sd)
        L = _arm_len(sd) - 1e-4
        x = sx * (0.20 - 0.07 * e)
        y = S[1] + (-0.10 - S[1]) * e
        z = S[2] - math.sqrt(L ** 2 - (x - S[0]) ** 2 - (y - S[1]) ** 2)
        p = arm_exact(p, sd, [x, y, z], [sx * 0.6, 0.4, 0.0])
    return p


def sdd_poses():
    c = lambda t: 0.5 - 0.5 * math.cos(math.pi * t)
    keys = [(f, 'A' if f == 0 else 'U%d' % f, sdd_pose(c(f / 53))) for f in (0, 11, 21, 32, 42)]
    keys.append((53, 'O', sdd_pose(1.0)))
    keys += [(f, 'D%d' % f, sdd_pose(1 - c((f - 53) / 43))) for f in (61, 70, 78, 87)]
    keys.append((96, 'T', sdd_pose(0.0)))
    return timed(keys, 106)


_SDD, _SDD_KEYS = sdd_poses()
mv('ex-stiff-legged-dumbbell-deadlift', _SDD,
   ('Stand, Fersen 25 cm, Knie 10°; zwei Kurzhanteln (12,5 kg) seitlich an den Oberschenkeln, Neutralgriff, Arme hängen '
    'gestreckt.',
    {'U21': 'Hüfte nach hinten, der gerade Rumpf neigt sich vor; die Hanteln wandern vor die Schienbeine.',
     'O': 'Unten: Hüfte 90° gebeugt, Hanteln über den Fußrücken; Knie weiter 10°.',
     'D70': 'Aufrichten, die Hanteln gleiten zurück an die Oberschenkel.',
     'T': 'Oben kurz stehen.'},
    'Knie, Rücken gerade.',
    'Rundrücken.'),
   seq_of(_SDD_KEYS),
   {'cam': [-3.4, -1.0, 1.00], 'target': [0.0, 0.0, 0.75], 'lens': 32},
   props=[{'t': 'dumbbells', 'axis': 'y'}], ground='none',
   soll={'A': {'knieR': (10, 2)}, 'O': {'knieR': (10, 2), 'huefteR': (97, 3)}})


# ---------- #2577 Suitcase Deadlift ----------
# Kurzhantel 20 kg steht auf einem Kopf neben dem rechten Fuß (Mitte bei x SC_DX, Griffmitte SC_GZ hoch: halbe Länge
# 34 cm, Kopf 4,5 cm). Stand Fersen 30 cm (st_body, Fußspitzen 10° außen); die rechte Hand fasst den senkrechten Griff
# mit gestrecktem Arm. Das Gesäß geht 25 cm zurück; die Rumpfneigung ergibt sich aus der Reichweite des Arms (sc_low).
SC_DX = -0.30
SC_GZ = 0.1425
SC_KNEE = 110.0


def sc_body(knee, lean, hy):
    return OL['st_body'](round(knee, 3), round(lean, 3), 0.15, 10.0, round(hy, 4))


def sc_arm(p, gz=None):
    """Rechter Arm gestreckt zum Griff neben dem Fuß (gz None: senkrecht hängend unter der Schulter)."""
    from ablauf_carry import _arm_len, arm_exact
    S = joint(p, 'upperarmR')
    L = _arm_len('R') - 1e-4
    dx = SC_DX - S[0]
    z = S[2] - math.sqrt(L ** 2 - dx ** 2) if gz is None else gz
    return arm_exact(p, 'R', [SC_DX, S[1], z], [-0.6, 0.3, 0.0])


def sc_left(p):
    for b in ('upperarm', 'forearm'):
        p[b + 'L'] = dir_to(b + 'L', [0.25, 0.0, -1.0])
    p['handL'] = dir_to('handL', [0.25, -0.05, -1.0])
    return p


SC_LEAN = 56.69                                 # Griff mit gestrecktem Arm bei Knie 110° (gelöst)


def sc_pose(e, held):
    """e = 0 Stand, 1 unten; held: Hand am Griff (Hantel folgt), sonst steht die Hantel am Boden."""
    from ablauf_carry import _grip
    e = round(e, 4)
    p = sc_left(sc_body(3.0 + (SC_KNEE - 3.0) * e, 2.0 + (SC_LEAN - 2.0) * e, 0.25 * e))
    if held:
        p = sc_arm(p, SC_GZ if e >= 1.0 else None)
        g = _grip(p, 'R')
    else:
        p = sc_arm(p, SC_GZ if e >= 1.0 else None)
        g = [SC_DX, SC_FLOOR_Y, SC_GZ]
    return dict(p, DBx=g[0], DBy=g[1], DBz=g[2])


SC_FLOOR_Y = joint(sc_body(SC_KNEE, SC_LEAN, 0.25), 'upperarmR')[1]


def sc_props():
    rel = lambda z: {'at': 'p:DB', 'off': [0.0, 0.0, z]}
    out = [G.rohr(rel(-0.17), rel(0.17), 0.015, G.METALL, 0.9)]
    for s in (-1, 1):
        out.append({'t': 'line', 'from': rel(s * 0.0975), 'to': rel(s * 0.1425), 'r': 0.075, 'color': '#24272F'})
    return out


def sc_poses():
    c = lambda t: 0.5 - 0.5 * math.cos(math.pi * t)
    keys = [(f, 'A' if f == 0 else 'S%d' % f, sc_pose(c(f / 34), False)) for f in (0, 9, 17, 26)]
    keys.append((34, 'G', sc_pose(1.0, True)))
    keys += [(f, 'U%d' % f, sc_pose(1 - c((f - 34) / 29), True)) for f in (41, 48, 56)]
    keys.append((63, 'O', sc_pose(0.0, True)))
    keys += [(f, 'D%d' % f, sc_pose(c((f - 73) / 34), True)) for f in (73, 81, 90, 98)]
    keys.append((107, 'B', sc_pose(1.0, True)))
    keys += [(f, 'R%d' % f, sc_pose(1 - c((f - 107) / 18), False)) for f in (111, 116, 120)]
    return timed(keys, 125)


_SC, _SC_KEYS = sc_poses()
mv('ex-suitcase-deadlift', _SC,
   ('Stand, Fersen 30 cm; eine Kurzhantel (20 kg) steht auf einem Kopf neben dem rechten Fuß.',
    {'S17': 'Absenken: Gesäß zurück, Knie beugen, Rumpf neigt vor, ohne zur Seite zu kippen.',
     'G': 'Unten: die rechte Hand fasst den Griff mit gestrecktem Arm; linker Arm locker.',
     'U48': 'Aufrichten aus den Beinen, die Hantel hängt senkrecht am gestreckten Arm.',
     'O': 'Oben: Schultern und Becken waagrecht.',
     'D90': 'Auf der gleichen Bahn absetzen; die Hand lässt los, aufrichten.'},
    'Schultern und Becken waagrecht, Rumpf ohne Seitneigung.',
    'Rumpf kippt zur Hantel; Schulter hängt.'),
   seq_of(_SC_KEYS),
   {'cam': [-1.2, -3.2, 1.00], 'target': [-0.05, 0.0, 0.70], 'lens': 32},
   props=sc_props(), ground='none',
   soll={'A': {'knieR': (3, 2)}, 'G': {'knieR': (110, 2), 'ellbogenR': (2, 3)}})


# ---------- #2578 Sumo-Kreuzheben mit Bändern ----------
# Sumo mit Fersen 85 cm (su_poses, x 0,425): mit Rumpf 35° und gestreckten Armen liegt die Stange (22,5 cm) bei Becken
# 44 cm (Knie 100°) in den Händen; oben steht sie 76 cm hoch (Becken 86 cm, Knie 3°). Je Seite ein kurzes Band
# (schwarz, mittel) über die Stange 40 cm neben der Mitte und unter die hintere Hälfte des gleichseitigen Fußes.
SU85_LOW = (0.4374, 35.0)
SU85_TOP = (0.8586, 0.0)


def sub_bands():
    return [{'t': 'line', 'from': {'at': 'p:BB', 'off': [sx * 0.40, 0.0, 0.0]}, 'to': [sx * 0.425, 0.03, 0.005],
             'r': 0.008, 'color': '#1E2026'} for sx in (-1, 1)]


_SUB, _SUB_KEYS = su_poses(SU85_LOW, 46, 10, 50, top=SU85_TOP, x=0.425)
mv('ex-sumo-deadlift-with-bands', _SUB,
   ('Langhantel 2 × 20 kg 22,5 cm hoch über der Fußmitte; je Seite ein kurzes Band über die Stange und unter die '
    'hintere Hälfte des gleichseitigen Fußes, locker. Breiter Stand, Fersen 85 cm, Fußspitzen 45° außen; Hände 35 cm '
    'auseinander innen an den Beinen, Arme senkrecht, Rumpf 35° vor, Knie über den Füßen.',
    {'U18': 'Knie und Hüfte strecken gleichzeitig, die Hüfte kommt zur Stange; die Bänder dehnen sich, oben langsamer.',
     'O': 'Oben: aufrecht, Stange 76 cm, Bänder gespannt.',
     'D72': 'Absenken, die Knie bleiben über den Füßen.'},
    'Füße auf den Bändern.',
    'Knie nach innen.'),
   seq_of(_SUB_KEYS),
   {'cam': [-1.9, -3.1, 1.50], 'target': [0.0, 0.0, 0.70], 'lens': 28},
   props=G.langhantel('BB', scheibe=RD_PLATE) + sub_bands(),
   ground='none', soll={'A': {'rumpf': (35, 2), 'knieR': (100, 3)}, 'O': {'knieR': (3, 3)}})


# ---------- #2579 Sumo-Kreuzheben mit Ketten ----------
# Bewegung wie #2578 (Sumo, Fersen 85 cm, su_poses); je Seite eine 10-kg-Kette mit der Mitte über die Hülse außen an
# der Scheibe (±0,90) wie chain_props: zwei Stränge hängen bis zum Boden, der Rest liegt in Schlaufen daneben.
_SCH, _SCH_KEYS = su_poses(SU85_LOW, 46, 10, 50, top=SU85_TOP, x=0.425)
mv('ex-sumo-deadlift-with-chains', _SCH,
   ('Langhantel 2 × 20 kg 22,5 cm hoch über der Fußmitte; je Seite eine 10-kg-Kette mit der Mitte über die Hülse außen '
    'an der Scheibe, die Enden liegen am Boden. Breiter Stand, Fersen 85 cm, Fußspitzen 45° außen; Hände 35 cm '
    'auseinander innen an den Beinen, Arme senkrecht, Rumpf 35° vor.',
    {'U18': 'Knie und Hüfte strecken gleichzeitig; die Ketten heben sich Glied für Glied vom Boden.',
     'O': 'Oben: aufrecht, Stange 76 cm; je zwei Stränge hängen frei.',
     'D72': 'Absenken: die Ketten legen sich wieder ab.'},
    'Ketten außen.',
    'Ketten schlagen gegen die Scheiben.'),
   seq_of(_SCH_KEYS),
   {'cam': [-1.9, -3.1, 1.20], 'target': [0.0, 0.0, 0.60], 'lens': 28},
   props=chain_props(0.90),
   ground='none', soll={'A': {'rumpf': (35, 2), 'knieR': (100, 3)}, 'O': {'knieR': (3, 3)}})


# ---------- #2580 Sumo-Kreuzheben ----------
# Wie #2578 ohne Bänder (su_poses, Fersen 85 cm, Start Knie 100°, Rumpf 35°); vorweg 0,4 s Spannen in der Ausgangslage.
_SUK, _SUK_END = su_poses(SU85_LOW, 34, 10, 48, top=SU85_TOP, x=0.425)
_SUM, _SUM_KEYS = timed([(0, 'S', _SUK['A'])] + [(f + 10, n, _SUK[n]) for n, f in
                                                 zip([k for k, _ in _SUK_END],
                                                     [sum(d for _, d in _SUK_END[:i]) for i in range(len(_SUK_END))])],
                        10 + sum(d for _, d in _SUK_END))
mv('ex-sumo', _SUM,
   ('Langhantel 2 × 20 kg (Bumper) 22,5 cm hoch über der Fußmitte, an den Schienbeinen. Breiter Stand, Fersen 85 cm, '
    'Fußspitzen 45° außen; Hände 35 cm auseinander innen an den Beinen, Obergriff, Arme senkrecht; Knie über den '
    'Fußspitzen nach außen, Rumpf 35° vor, Schultern über der Stange.',
    {'S': 'Spannen: Knie drücken nach außen, Arme gestreckt.',
     'U12': 'Knie und Hüfte strecken gleichzeitig, die Hüfte kommt zur Stange.',
     'O': 'Oben: aufrecht, Stange 76 cm.',
     'D60': 'Absenken, die Knie folgen den Fußspitzen.'},
    'Füße, Knie folgen den Fußspitzen, Rücken.',
    'Knie fallen nach innen; Rumpf kippt flach.'),
   seq_of(_SUM_KEYS),
   {'cam': [-1.9, -3.1, 1.20], 'target': [0.0, 0.0, 0.60], 'lens': 28},
   props=G.langhantel('BB', scheibe=RD_PLATE),
   ground='none', soll={'S': {'rumpf': (35, 2), 'knieR': (100, 3)}, 'O': {'knieR': (3, 3)}})


# ---------- #2581 Superman ----------
# Bauchlage auf der Matte (wie prone_floor: aufrecht gebaut, dann mit tilt gx 90 hingelegt, Becken 11 cm). Arme
# gestreckt über dem Kopf (nach vorn), 30 cm auseinander, Handflächen unten; Beine gestreckt hüftbreit. Heben: die
# Wirbelsäule streckt (Lende ext, Brust weiter ext2), Arme um ah und Beine um lh Grad nach oben.
def sup_pose(ext, ext2, ah, lh):
    from ablauf_lib import body
    from lib import tilt
    p = body((0.0, 0.0, 0.9), 0.0)
    p.update(spine=-ext, chest=-ext - ext2, upperchest=-ext - ext2, neck=-(ext + ext2) * 0.3 - 12.0, head=-(ext + ext2) * 0.3 - 12.0)
    a = math.radians(ah)
    for sd, sx in (('L', 1), ('R', -1)):
        d = [sx * 0.08, math.sin(a), math.cos(a)]
        for b in ('upperarm', 'forearm'):
            p[b + sd] = dir_to(b + sd, d)
        p['hand' + sd] = dir_to('hand' + sd, [sx * 0.05, math.sin(a) + 0.15, math.cos(a)])
        l = math.radians(lh)
        v = [sx * 0.03, math.sin(l), -math.cos(l)]
        p['thigh' + sd] = dir_to('thigh' + sd, v)
        p['shin' + sd] = dir_to('shin' + sd, v)
        p['foot' + sd] = dir_to('foot' + sd, [0.0, math.sin(l) - 0.25, -math.cos(l)])
    p = tilt(p, gx=90)
    p = dict(p, dx=0.0, dy=0.0, dz=0.0)
    return dict(p, dz=0.11 - joint(p, 'thighR')[2])


SUP_REST = (0.0, 0.0, -8.0, 0.0)
SUP_UP = (15.0, 25.0, -12.0, 11.0)


def sup_at(e):
    e = round(e, 4)
    return sup_pose(*[a + (b - a) * e for a, b in zip(SUP_REST, SUP_UP)])


_SUP, _SUP_KEYS = _updown(sup_at, 19, 24, 29)
mv('ex-superman', _SUP,
   ('Bauchlage auf der Matte: Arme gestreckt nach vorn, Handflächen unten, 30 cm auseinander; Beine gestreckt, '
    'hüftbreit; Stirn knapp über der Matte.',
    {'U8': 'Arme, Brust und Beine heben gleichzeitig; die Lende streckt.',
     'O': 'Oben: Hände und Füße 15 cm, Brustbein 10 cm über dem Boden, Becken am Boden; halten.',
     'D55': 'Langsam ablegen.'},
    'Becken am Boden, Blick zum Boden.',
    'Kopf in den Nacken.'),
   seq_of(_SUP_KEYS),
   {'cam': [-2.6, -0.3, 0.45], 'target': [0.0, 0.0, 0.18], 'lens': 32},
   props=[G.matte((0.0, 0.0), laengs='y')], ground='floor')


# ---------- #2582 Toe Touch ----------
# Stand (Fersen 25 cm, Knie gestreckt; st_body mit Knie 2°); das Becken kippt um lean, die Wirbelsäule rundet
# zusätzlich bis 30° (Lende 10°, Brust 20°), Gesäß wenig zurück (hy). Die gestreckten Arme zeigen von den Schultern zu
# den Zehenspitzen; unten berühren die Fingerspitzen (Ende der Hand) die Zehen.
def tt_body(lean, rnd, hy):
    p = OL['st_body'](2.0, round(lean, 3), 0.125, 10.0, round(hy, 4))
    p.update(spine=lean + rnd / 3, chest=lean + rnd, upperchest=lean + rnd, neck=lean + rnd, head=lean + rnd)
    return p


def tt_arms(p, e):
    from lib import fk
    f = fk(p, ROOT0)
    for sd, sx in (('L', 1), ('R', -1)):
        S = f['upperarm' + sd][0]
        t = f['foot' + sd][1]
        dn = [sx * 0.04, 0.0, -1.0]
        to = [t[i] - S[i] for i in range(3)]
        n = math.sqrt(sum(c * c for c in to))
        d = [dn[i] * (1 - e) + to[i] / n * e for i in range(3)]
        for b in ('upperarm', 'forearm', 'hand'):
            p[b + sd] = dir_to(b + sd, d)
    return p


def tt_tip_gap(p):
    from lib import fk
    f = fk(p, ROOT0)
    return math.dist(f['handR'][1], f['footR'][1])


TT_LEAN = 91.09                                 # Fingerspitzen an den Zehen (gelöst)


def tt_pose(e):
    e = round(e, 4)
    return tt_arms(tt_body(TT_LEAN * e, 30.0 * e, 0.10 * e), e)


_TT, _TT_KEYS = _updown(tt_pose, 43, 10, 43)
mv('ex-toe-touch', _TT,
   ('Stand, Fersen 25 cm, Knie gestreckt; Arme hängen.',
    {'U18': 'Die Hüfte beugt, die Wirbelsäule rundet sich; die Fingerspitzen gleiten nach vorn unten.',
     'O': 'Unten: Fingerspitzen berühren die Zehen, Knie gestreckt; kurz halten.',
     'D71': 'Aufrichten, Wirbel für Wirbel.'},
    'Knie gestreckt, Füße.',
    'Wippen.'),
   seq_of(_TT_KEYS),
   {'cam': [-3.2, -0.6, 0.80], 'target': [0.0, -0.05, 0.75], 'lens': 32}, ground='none',
   soll={'A': {'knieR': (2, 2)}, 'O': {'knieR': (2, 2)}})


# ---------- #2583 Trap-Bar-Kreuzheben ----------
# Wie die Trap-Bar-Kniebeuge (SQ tb_pose, Fersen 30 cm, Griffe ±32 cm über den Sprunggelenken, Schultern senkrecht
# darüber), aber Start mit Knie 90°: die gestreckten Arme erreichen die Griffe (22,5 cm) bei Rumpf 55° (TBD_LOW,
# gelöst mit tb_low); oben Knie 5°, Rumpf 4°.
TBD_LOW = (90.0, 53.328)


def tbd_pose(e):
    e = round(e, 4)
    return SQ['tb_pose'](*[round(TBD_LOW[i] + ((5.0, 4.0)[i] - TBD_LOW[i]) * e, 4) for i in range(2)])


_TBD, _TBD_KEYS = _updown(tbd_pose, 38, 10, 48)
mv('ex-trap-bar-deadlift', _TBD,
   ('Trap Bar mit 2 × 20 kg, Figur steht in der Rahmenmitte, Griffe neben der Fußmitte, Fersen 30 cm; Knie 90°, Rumpf '
    '55° vor, Arme gestreckt senkrecht, Neutralgriff, Schultern über den Griffen; Blick nach vorn.',
    {'U16': 'Hüfte und Knie strecken gleichzeitig, der Rahmen steigt senkrecht.',
     'O': 'Oben: Stand, Arme hängen gestreckt, Griffe 85 cm, Rahmen waagrecht.',
     'D68': 'Kontrolliert absenken, bis die Scheiben aufsetzen.'},
    'Rahmen waagrecht, Rücken gerade.',
    'Rundrücken; Rahmen kippt.'),
   seq_of(_TBD_KEYS),
   {'cam': [-2.6, -2.9, 0.80], 'target': [0.0, 0.0, 0.65], 'lens': 38},
   props=G.trap_bar('TB'), ground='none',
   soll={'A': {'knieR': (90, 2), 'ellbogenR': (2, 3)}, 'O': {'knieR': (5, 2)}})


# ---------- #2584 Einbeiniger Hip Thrust am Boden ----------
# Wie die einbeinige Glute Bridge (#2566, sgb_pose); 1,0 s heben, 0,4 s oben, 1,8 s senken.
_UHT, _UHT_KEYS = _updown(sgb_pose, 24, 10, 43)
mv('ex-unilateral-hip-thrust', _UHT,
   ('Rückenlage auf der Matte: rechtes Knie 90°, rechter Fuß flach; linkes Bein gestreckt in Verlängerung des rechten '
    'Oberschenkels; Arme neben dem Körper.',
    {'U10': 'Die rechte Ferse drückt, das Becken hebt; das linke Bein bleibt in der Linie des rechten Oberschenkels.',
     'O': 'Oben: Becken 28 cm, waagrecht; kurz halten.',
     'D52': 'Langsam senken.'},
    'Becken waagrecht.',
    'Linkes Bein sinkt.'),
   seq_of(_UHT_KEYS),
   {'cam': [-1.2, -2.3, 0.50], 'target': [0.0, -0.55, 0.25], 'lens': 30},
   props=[G.matte((0.0, -0.45), 'y')], ground='floor',
   soll={'A': {'knieR': (90, 3), 'knieL': (0, 3)}, 'O': {'knieL': (0, 3)}})


# ---------- #2585 Walking Bridge (Inchworm) ----------
# Füße bleiben am Platz (Sprunggelenke ±12,5 cm). Die fast gestreckten Beine (Knie WB_KNEE) kippen um die Sprunggelenke
# um alpha nach vorn (Hüftgelenk auf dem Kreis um das Sprunggelenk); der Rumpf neigt sich so weit, dass die gestreckten
# Arme die Hände flach auf den Boden D vor den Füßen setzen (wb_pose löst die Neigung). Ab alpha 30° gehen die Füße
# auf die Ballen.
WB_KNEE = 10.0
WB_LEG = 0.849                                  # Hüft- bis Sprunggelenk bei Knie 10°


def wb_body(alpha, lean):
    from ablauf_carry import foot_dir
    from ablauf_lib import ankle_to, body
    s = max(0.0, min(1.0, (alpha - 30.0) / 40.0))
    az = 0.088 + 0.045 * s
    a = math.radians(alpha)
    hip = (0.0, -WB_LEG * math.sin(a), az + WB_LEG * math.cos(a))
    p = body(hip, round(lean, 3), head=min(lean, 70.0))
    for sd, sx in (('L', 1), ('R', -1)):
        fd = foot_dir(sx, 0.0)
        fd = [fd[0], fd[1] * (1 - s) - 0.55 * s, fd[2] * (1 - s) - 1.0 * s]
        p = ankle_to(p, sd, [sx * 0.125, 0.012 * s, az], pole=(0.0, -1.0, 0.0), foot=fd)
    return p


WB_D = (0.20, 1.10)                             # Hände vor den Füßen: aufgesetzt, Liegestütz
WB_ALPHA = (5.0, 72.0)                          # Beinkippung dazu (72°: Körper im Stütz gerade)


def wb_pose(dr, dl, lift=None):
    """Hände dr/dl vor den Füßen; lift = ('R'|'L', Höhe) hebt eine Hand zum Schritt. Neigung so, dass der Arm zum
    weiter entfernten Handgelenk gestreckt ist."""
    from ablauf_lib import hand_to
    from lib import _blen
    D = (dr + dl) / 2
    alpha = WB_ALPHA[0] + (WB_ALPHA[1] - WB_ALPHA[0]) * (D - WB_D[0]) / (WB_D[1] - WB_D[0])
    L = _blen('upperarmR') + _blen('forearmR') - 1e-3
    g = 0.45 * _blen('handR')                   # Handgelenk hinter der Griffmitte, die Hand liegt flach

    def gap(lean):
        S = joint(wb_body(alpha, lean), 'upperarmR')
        return max(math.dist(S, [-0.17, g - d, 0.051]) for d in (dr, dl)) - L
    lean = _bis(gap, 20.0, 170.0)
    p = wb_body(alpha, round(lean, 3))
    for sd, sx, d in (('L', 1, dl), ('R', -1, dr)):
        z = 0.049 + (lift[1] if lift and lift[0] == sd else 0.0)
        p = hand_to(p, sd, [sx * 0.17, -d, z], (sx * 0.5, 0.6, 0.2), hand=[sx * 0.05, -1.0, -0.03])
    return p


def wb_poses():
    st = OL['st_body'](10.0, 2.0, 0.125, 0.0, 0.0)
    A = stp_hang(dict(st))
    F1 = stp_hang(wb_body(3.0, 70.0))
    d0, d1 = WB_D
    step = (d1 - d0) / 4
    keys = [(0, 'A', A), (12, 'F1', F1), (24, 'F', wb_pose(d0, d0))]
    f = 24
    dr = dl = d0
    for k in range(4):                          # vor: rechts, dann links
        for sd in 'RL':
            n0 = dr if sd == 'R' else dl
            n1 = n0 + step
            m = (n0 + n1) / 2
            keys.append((f + 3, 'V%d%s' % (k, sd), wb_pose(m if sd == 'R' else dr, m if sd == 'L' else dl,
                                                         (sd, 0.05))))
            if sd == 'R':
                dr = n1
            else:
                dl = n1
            keys.append((f + 6, 'W%d%s' % (k, sd), wb_pose(dr, dl)))
            f += 6
    for k in range(4):                          # zurück
        for sd in 'RL':
            n0 = dr if sd == 'R' else dl
            n1 = n0 - step
            m = (n0 + n1) / 2
            keys.append((f + 3, 'X%d%s' % (k, sd), wb_pose(m if sd == 'R' else dr, m if sd == 'L' else dl,
                                                         (sd, 0.05))))
            if sd == 'R':
                dr = n1
            else:
                dl = n1
            keys.append((f + 6, 'Y%d%s' % (k, sd), wb_pose(dr, dl)))
            f += 6
    keys.append((f + 12, 'F2', F1))
    return timed(keys, 144)


_WB, _WB_KEYS = wb_poses()
mv('ex-walking-bridge', _WB,
   ('Stand, Fersen 25 cm, Knie 10°, Arme hängen.',
    {'F': 'Vorbeugen, bis die Hände 20 cm vor den Füßen flach aufliegen.',
     'W1L': 'Handschritte nach vorn, je 22,5 cm, abwechselnd rechts und links.',
     'W3L': 'Hoher Liegestütz: Hände 110 cm vor den Füßen, Körper gerade.',
     'Y1L': 'Handschritte zurück zu den Füßen.',
     'F2': 'Aufrichten.'},
    'Füße am Platz, Knie fast gestreckt.',
    'Hüfte hängt im Stütz durch.'),
   seq_of(_WB_KEYS),
   {'cam': [-3.0, -0.7, 0.70], 'target': [0.0, -0.55, 0.50], 'lens': 30}, ground='none')


# ---------- #2586 Hyperextension auf dem Ball mit Scheibe ----------
# Bauch und Becken auf der Kuppe des Gymnastikballs (Ø 65 cm): Hüftgelenke WBH_HIP über dem Boden, die Ballmitte
# 10 cm vor den Hüftgelenken; Beine gestreckt nach hinten unten, Fußballen 30 cm auseinander am Boden. Der Rumpf
# hängt 40° unter der Waagrechten (lean 130) und hebt bis 10° darüber (lean 80). Hände halten die 5-kg-Scheibe hinter
# dem Nacken (Pose-Punkte PL Mitte, PN Achse).
WBH_HIP = (0.0, 0.74)


def wbh_pose(lean):
    from ablauf_lib import ankle_to, body, hand_body
    from lib import chest_frame
    p = body((0.0, WBH_HIP[0], WBH_HIP[1]), round(lean, 3), head=lean - 20.0)
    dz = WBH_HIP[1] - 0.12
    back = math.sqrt(0.848 ** 2 - dz ** 2)
    for sd, sx in (('L', 1), ('R', -1)):
        p = ankle_to(p, sd, [sx * 0.15, WBH_HIP[0] + back, 0.12], pole=(0.0, -1.0, -0.3), foot=[0.0, -0.156, -0.075])
    for sd in 'LR':
        p = hand_body(p, sd, (-0.12, 0.15, 0.07), (0.0, 0.3, 1.0), hand=(0.1, 0.2, -1.0))
    O, u, n, x = chest_frame(p, ROOT0)
    hl, hr = joint(p, 'handL'), joint(p, 'handR')
    c = [(hl[i] + hr[i]) / 2 - 0.03 * n[i] for i in range(3)]
    return dict(p, PLx=c[0], PLy=c[1], PLz=c[2], PNx=c[0] + n[0] * 0.0125, PNy=c[1] + n[1] * 0.0125,
                PNz=c[2] + n[2] * 0.0125, PMx=c[0] - n[0] * 0.0125, PMy=c[1] - n[1] * 0.0125, PMz=c[2] - n[2] * 0.0125)


WBH_LEAN = (121.25, 76.48)                      # gemessen Rumpf 130° (40° unter waagrecht) und 80° (10° darüber)


def wbh_at(e):
    e = round(e, 4)
    p = wbh_pose(WBH_LEAN[0] + (WBH_LEAN[1] - WBH_LEAN[0]) * e)
    return dict(p, BALLx=0.0, BALLy=WBH_HIP[0] - 0.10, BALLz=0.325)


_WBH, _WBH_KEYS = _updown(wbh_at, 29, 19, 34)
mv('ex-weighted-ball-hyperextension', _WBH,
   ('Bauch und Becken auf der Kuppe des Gymnastikballs (Ø 65 cm), Beine gestreckt, Fußballen 30 cm auseinander am '
    'Boden; der Rumpf hängt 40° unter der Waagrechten nach vorn; beide Hände halten eine 5-kg-Scheibe hinter dem Nacken.',
    {'U12': 'Der Rumpf hebt sich mit geradem Rücken um den Ball.',
     'O': 'Oben: Rumpf 10° über der Waagrechten; halten.',
     'D62': 'Langsam senken.'},
    'Ball, Füße.',
    'Ball rollt; Hohlkreuz.'),
   seq_of(_WBH_KEYS),
   {'cam': [-3.0, -0.2, 0.75], 'target': [0.0, -0.10, 0.55], 'lens': 32}, ground='none',
   props=[{'t': 'ball', 'r': 0.325, 'pt': 'BALL', 'color': '#3B4A6B'},
          {'t': 'line', 'from': 'p:PM', 'to': 'p:PN', 'r': 0.10, 'color': '#24272F'}],
   soll={'A': {'rumpf': (130, 2), 'knieR': (2, 3)}, 'O': {'rumpf': (80, 2)}})


# ---------- #2587 Kreuzheben breit mit gestreckten Beinen ----------
# lb_pull im breiten Stand (Fersen 70 cm, Fußspitzen 20° außen), Obergriff 52 cm zwischen den Beinen, Knie fest 15°.
# Mit dem Gesäß 30 cm hinten erreichen die gestreckten Arme die Stange auf 22,5 cm bei Rumpf 89° (WSL_LOW, gelöst);
# oben Rumpf 4°. Absenken bis 26 cm (Scheiben knapp über dem Boden), dann kurz aufsetzen.
WSL_LOW = (84.96, 0.30)
WSL_E26 = 0.0414                                # wsl_hover(): Stange 26 cm


def wsl_pose(lean, hy):
    return OL['lb_pull'](15.0, round(lean, 3), round(hy, 4), gx=0.26, x=0.35, out=20.0)


def wsl_at(e):
    e = round(e, 4)
    return wsl_pose(WSL_LOW[0] + (4.0 - WSL_LOW[0]) * e, WSL_LOW[1] * (1 - e))


def wsl_hover():
    """e, bei dem die Stange 26 cm hoch steht."""
    return round(_bis(lambda e: wsl_at(e)['BBz'] - 0.26, 0.0, 0.3), 4)


def wsl_poses():
    c = lambda t: 0.5 - 0.5 * math.cos(math.pi * t)
    h = WSL_E26
    keys = [(f, 'A' if f == 0 else 'U%d' % f, wsl_at(c(f / 38))) for f in (0, 8, 15, 23, 30)]
    keys.append((38, 'O', wsl_at(1.0)))
    keys += [(f, 'D%d' % f, wsl_at(1 - (1 - h) * c((f - 48) / 48))) for f in (48, 58, 67, 77, 86)]
    keys.append((96, 'H', wsl_at(h)))
    return timed(keys, 100)


_WSL, _WSL_KEYS = wsl_poses()
mv('ex-wide-stance-stiff-legs', _WSL,
   ('Langhantel mit 2 × 20-kg-Bumpern (Stange 22,5 cm); breiter Stand, Fersen 70 cm, Fußspitzen 20° außen; Gesäß weit '
    'hinten, Knie 15°, Rumpf fast waagrecht; Obergriff 52 cm zwischen den Beinen, Arme gestreckt.',
    {'U15': 'Hüfte nach vorn, aufrichten; die Arme hängen gestreckt, die Stange steigt senkrecht.',
     'O': 'Oben: aufrecht, Knie weiter 15°, Stange 79 cm.',
     'D67': 'Gesäß zurück, absenken bis knapp über den Boden.',
     'H': 'Scheiben 3 cm über dem Boden, kurz aufsetzen.'},
    'Kniewinkel, Rücken.',
    'Knie beugen zur Kniebeuge.'),
   seq_of(_WSL_KEYS),
   {'cam': [-2.4, -2.4, 0.90], 'target': [0.0, 0.0, 0.60], 'lens': 32},
   props=G.langhantel('BB', scheibe=DB_PLATE), ground='none',
   soll={'A': {'knieR': (15, 2), 'fussabstand': (70, 2)}, 'O': {'knieR': (15, 2)}})
