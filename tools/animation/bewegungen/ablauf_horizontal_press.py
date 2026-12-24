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
# ---------- #2915 Around the World mit Kurzhanteln ----------
# Rückenlage auf der Flachbank wie beim Fliegen (fly_base, Knie 85°, Schultergelenke 53 cm). Arme gestreckt (Ellbogen
# 10°), Untergriff: Griffmitten liegen über den Oberschenkeln (66 cm hoch, 10 cm neben der Mitte). Die Hände ziehen
# einen flachen Halbkreis um die Schultergelenke: seitlich 5 cm unter Bankhöhe (39 cm), oben hinter dem Kopf 10 cm über
# Bankhöhe (54 cm), Griffmitten 60 cm, Hanteln 30 cm auseinander. Handflächen zeigen die ganze Zeit nach oben, die Hantelachse liegt waagrecht quer
# zum Arm.
ATW_ELBOW = 10.0
ATW_X0, ATW_Z0 = 0.10, 0.66
ATW_Z_SIDE, ATW_Z_TOP, ATW_X_TOP = 0.39, 0.54, 0.30


def atw_reach():
    l1 = CX['_blen']('upperarmR')
    l2 = CX['_blen']('forearmR') + 0.45 * CX['_blen']('handR')
    return math.sqrt(l1 * l1 + l2 * l2 + 2 * l1 * l2 * math.cos(math.radians(ATW_ELBOW)))


ATW_D = atw_reach()


def atw_db_axis(p, side):
    """Weltrichtung der Hantelachse in der Hand (wie db_in_hand: Zeigefinger → kleiner Finger)."""
    from lib import _matrix, _mul, _skeleton
    sk = _skeleton()['hand' + side]
    R = _mul(_matrix('hand' + side, p.get('hand' + side, 0.0)), [row[:3] for row in sk['m'][:3]])
    return [R[i][2] for i in range(3)]


def atw_palm_up(p, side):
    """Unterarm drehen, bis die Hantelachse waagrecht liegt und die Handfläche nach oben zeigt."""
    S, W = joint(p, 'forearm' + side), joint(p, 'hand' + side)
    fd = [W[i] - S[i] for i in range(3)]
    best = None
    for deg in range(-180, 180, 2):
        q = CA['twist_arms'](p, deg, side)
        a = atw_db_axis(q, side)
        n = [fd[1] * a[2] - fd[2] * a[1], fd[2] * a[0] - fd[0] * a[2], fd[0] * a[1] - fd[1] * a[0]]
        sx = 1 if side == 'L' else -1
        score = abs(a[2]) + 0.5 * sx * n[2]          # Handfläche = −sx · (Unterarm × Achse) zeigt nach oben
        if best is None or score < best[0]:
            best = (score, deg)
    lo = best[1]
    best2 = min(((abs(atw_db_axis(CA['twist_arms'](p, lo + d / 10, side), side)[2]), lo + d / 10)
                 for d in range(-20, 21)))
    return CA['twist_arms'](p, best2[1], side)


def _atw_targets(S, sx):
    """Griffmitte am Anfang (Oberschenkel), seitlich und oben (Welt) für ein Schultergelenk S."""
    def at(x, z, sign):
        dx, dz = x - S[0], z - S[2]
        return [x, S[1] + sign * math.sqrt(ATW_D ** 2 - dx * dx - dz * dz), z]
    start = at(sx * ATW_X0, ATW_Z0, -1)
    top = at(sx * ATW_X_TOP, ATW_Z_TOP, 1)
    return start, top


def atw_hand(p, side, e):
    """Griffmitte auf dem Halbkreis, e = 0 Oberschenkel … 1 hinter dem Kopf."""
    sx = 1 if side == 'L' else -1
    S = joint(p, 'upperarm' + side)
    start, top = _atw_targets(S, sx)
    th0 = math.atan2(sx * (start[0] - S[0]), -(start[1] - S[1]))
    th1 = math.atan2(sx * (top[0] - S[0]), -(top[1] - S[1])) % (2 * math.pi)   # über außen, oben leicht innen
    th = th0 + (th1 - th0) * e
    # Höhe: Oberschenkel → seitlich (bei 90°) → oben, glatt über cos
    if th <= math.pi / 2:
        u = (th - th0) / (math.pi / 2 - th0)
        z = ATW_Z0 + (ATW_Z_SIDE - ATW_Z0) * (0.5 - 0.5 * math.cos(math.pi * u))
    else:
        u = (th - math.pi / 2) / (th1 - math.pi / 2)
        z = ATW_Z_SIDE + (ATW_Z_TOP - ATW_Z_SIDE) * (0.5 - 0.5 * math.cos(math.pi * u))
    dz = z - S[2]
    hl = math.sqrt(max(ATW_D ** 2 - dz * dz, 0.0))
    return [S[0] + sx * math.sin(th) * hl, S[1] - math.cos(th) * hl, z]


def atw_pose(e):
    e = round(e, 4)
    p = CX['fly_base'](85.0)
    for sd, sx in (('L', 1), ('R', -1)):
        t = atw_hand(p, sd, e)
        p = CA['arm_exact'](p, sd, t, [sx * 0.3, 0.0, -1.0])
        p = atw_palm_up(p, sd)
    return p


_ATW, _ATW_KEYS = _updown(atw_pose, 48, 0, 48)
mv('ex-around-the-worlds', _ATW,
   ('Rückenlage auf der Flachbank: Kopf, Schulterblätter und Gesäß auf dem Polster, Füße flach, Knie 85°; Kurzhanteln '
    '2 × 5 kg im Untergriff, Arme gestreckt (Ellbogen 10°), Hanteln auf den Oberschenkeln (66 cm).',
    {'O': 'Arme seitlich im flachen Halbkreis (5 cm unter Bankhöhe, 39 cm) bis hinter den Kopf, Hanteln 10 cm über '
          'Bankhöhe (54 cm), Hanteln 30 cm auseinander.',
     'D68': 'Auf demselben Halbkreis zurück zu den Oberschenkeln.'},
    'Gesäß, Füße, Ellbogen 10°.',
    'Kopf, Schulterblätter, Gesäß auf der Bank, Füße am Boden.'),
   seq_of(_ATW_KEYS),
   {'cam': [-1.7, 0.2, 1.90], 'target': [0.0, 0.35, 0.50], 'lens': 30},
   props=G.flachbank(0.0, 0.30) + CA['db_in_hand']('L', 0.30, 0.09, 0.055) + CA['db_in_hand']('R', 0.30, 0.09, 0.055))
# ---------- #2916 Dips an der Maschine mit Unterstützung ----------
# Stütz an den Dipgriffen (Neutralgriff, Mitten 55 cm auseinander, 120 cm hoch), Knie 90° auf dem Kniepolster, Oberschenkel
# senkrecht, Unterschenkel waagrecht nach hinten. Oben stehen die Schultergelenke mit gestreckten Armen über den Griffen;
# unten Oberarme waagrecht nach hinten, Ellbogen 90°, Unterarme senkrecht über den Griffen: die Schultern wandern dabei
# 28 cm tiefer und um die Oberarmlänge nach vorn. Das Polster folgt den Knien, der Stapel hebt sich um denselben Weg.
ADM_GX, ADM_GY, ADM_GZ = 0.275, 0.0, 1.20
ADM_LEAN = (5.0, 15.0)


def _adm_len():
    from ablauf_carry import _blen
    ua = _blen('upperarmR')
    return ua, CA['_arm_len']('R') - 1e-4 - ua


def adm_shoulders(e):
    """Mitte der Schultergelenke (Welt) bei e = 0 oben, 1 unten."""
    ua, fa = _adm_len()
    dx = ADM_GX - 0.17
    top = [0.0, ADM_GY, ADM_GZ + math.sqrt((ua + fa) ** 2 - dx * dx)]
    low = [0.0, ADM_GY - math.sqrt(ua * ua - dx * dx), ADM_GZ + fa]
    return [top[i] + (low[i] - top[i]) * e for i in range(3)]


def adm_pose(e):
    from ablauf_lib import body
    from lib import point
    e = round(e, 4)
    lean = ADM_LEAN[0] + (ADM_LEAN[1] - ADM_LEAN[0]) * e
    p = body((0.0, 0.0, 1.0), lean)
    S = [(joint(p, 'upperarmL')[i] + joint(p, 'upperarmR')[i]) / 2 for i in range(3)]
    T = adm_shoulders(e)
    p = dict(p, dx=p['dx'] + T[0] - S[0], dy=p['dy'] + T[1] - S[1], dz=p['dz'] + T[2] - S[2])
    for sd in 'LR':
        p['thigh' + sd] = point('thigh' + sd, [0.0, 0.0, -1.0])
        p['shin' + sd] = point('shin' + sd, [0.0, 1.0, 0.0])
        p['foot' + sd] = point('foot' + sd, [0.0, 0.35, -1.0])
    for sd, sx in (('L', 1), ('R', -1)):
        p = CA['arm_exact'](p, sd, [sx * ADM_GX, ADM_GY, ADM_GZ], [sx * 0.15, 1.0, 0.15])
    k = [(joint(p, 'shinL')[i] + joint(p, 'shinR')[i]) / 2 for i in range(3)]
    return dict(p, KPx=0.0, KPy=k[1] + 0.20, KPz=k[2] - 0.055)


ADM_FRONT = -0.62
ADM_KP0 = adm_pose(0.0)['KPz']


def adm_poses():
    def at(e):
        q = adm_pose(e)
        return dict(q, STKx=0.0, STKy=ADM_FRONT - 0.25 + 0.16, STKz=0.60 + ADM_KP0 - q['KPz'])
    P, K = _updown(at, 34, 5, 24)
    P['P'] = at(0.0)
    return P, K + [('P', 9)]


_ADM, _ADM_KEYS = adm_poses()
mv('ex-assisted-dip-machine', _ADM,
   ('Unterstützte Dip-Maschine: Stütz an den Dipgriffen (Neutralgriff, 55 cm, 120 cm hoch), Arme gestreckt, Schultern '
    'tief (Schultergelenke 180 cm); Knie 90° auf dem Kniepolster (79 cm), Oberschenkel senkrecht, Unterschenkel '
    'waagrecht nach hinten; Oberkörper 5° vor.',
    {'O': 'Unten: Oberarme waagrecht nach hinten, Ellbogen 90°, Unterarme senkrecht; Schultergelenke 152 cm, '
          'Oberkörper 15° vor; das Polster folgt auf 53 cm, der Stapel hebt sich.',
     'O2': 'Kurz halten.',
     'D44': 'Hochdrücken bis zur Streckung, Schultern bleiben tief.',
     'P': 'Oben kurz halten.'},
    'Beine, Becken schwingt nicht.',
    'Schultern zu den Ohren; zu tief; Schwung aus den Beinen.'),
   seq_of(_ADM_KEYS),
   {'cam': [-3.2, -0.6, 1.40], 'target': [0.0, -0.10, 1.15], 'lens': 34},
   props=G.unterstuetzte_dip_maschine(ADM_GX, ADM_GY, ADM_GZ, ADM_FRONT))


# ---------- #2917 Langhantel-Bankdrücken mit mittlerem Griff (Vorlage bp_*) ----------
# Rückenlage auf der Flachbank (44 cm) im Rack, Knie 90°, Füße flach; Schultergelenke 54 cm. Oben Arme gestreckt über
# den Schultergelenken (Stange 113 cm, 8 cm über den J-Haken auf 105 cm). Unten liegt die Stange auf der unteren
# Brust (68 cm); bp_bottom_y sucht die Stelle, an der die Unterarme dabei senkrecht stehen (Ellbogen genau unter den
# Händen). Bahn: J-Form, die Stange wandert früh beim Senken Richtung Füße.
BP_BENCH = 0.44
BP_LOW = 0.68
BP_HOOK = 1.05


def bp_body(knee=90.0):
    return CX['fly_base'](knee)


def bp_shoulders(p):
    S = [joint(p, 'upperarm' + s) for s in 'LR']
    return [(S[0][i] + S[1][i]) / 2 for i in range(3)]


def bp_top(p, gx):
    """Stange oben: Arme gestreckt senkrecht über den Schultergelenken."""
    m = bp_shoulders(p)
    S = joint(p, 'upperarmR')
    L = CA['_arm_len']('R') - 1e-4
    return [0.0, m[1], S[2] + math.sqrt(L * L - (gx - abs(S[0])) ** 2)]


def bp_lengths(side='R'):
    """Oberarm und Unterarm bis Griffmitte (wie arm_exact)."""
    from lib import _blen
    return _blen('upperarm' + side), _blen('forearm' + side) + 0.45 * _blen('hand' + side)


def bp_bottom_y(p, gx, z=BP_LOW):
    """Stangen-y unten, bei dem die Unterarme senkrecht stehen (Ellbogen genau unter den Griffmitten)."""
    S = joint(p, 'upperarmR')
    l1, l2 = bp_lengths()
    return S[1] - math.sqrt(l1 * l1 - (gx - abs(S[0])) ** 2 - (z - l2 - S[2]) ** 2)


def bp_arms(p, bar, gx, yb, low=BP_LOW):
    """Hände an der Stange; Ellbogen in Richtung ihrer Lage unten (senkrecht unter den Händen)."""
    l1, l2 = bp_lengths()
    for sd, sx in (('L', 1), ('R', -1)):
        S = joint(p, 'upperarm' + sd)
        E = [sx * gx, yb, low - l2]
        p = CA['arm_exact'](p, sd, [bar[0] + sx * gx, bar[1], bar[2]], [E[i] - S[i] for i in range(3)])
    return dict(p, BBx=bar[0], BBy=bar[1], BBz=bar[2])


def bp_bar(p, gx, e, low=BP_LOW, yb=None):
    """e = 0 oben, 1 unten; J-Bahn: y wandert früh (Exponent 0,6), z gleichmäßig."""
    t = bp_top(p, gx)
    yb = bp_bottom_y(p, gx, low) if yb is None else yb
    return [0.0, t[1] + (yb - t[1]) * e ** 0.6, t[2] + (low - t[2]) * e]


def bp_reach(p, sd, x, y):
    """Höhe, bis zu der der gestreckte Arm sd die Griffmitte bei (x, y) hebt."""
    S = joint(p, 'upperarm' + sd)
    L = CA['_arm_len'](sd) - 1e-4
    return S[2] + math.sqrt(L * L - (x - S[0]) ** 2 - (y - S[1]) ** 2)


def bp_level_top(p, gx):
    """Stange oben waagrecht, beide Arme gestreckt: das linke Schultergelenk des Modells liegt etwas höher und der linke
    Arm ist etwas länger, mittig gegriffen bliebe der linke Ellbogen 20° gebeugt. Die Stangenmitte rückt deshalb so weit
    zur Seite (dx, etwa 2 cm nach links, höchstens 3 cm), bis beide Arme dieselbe Höhe erreichen; was dann noch fehlt,
    gleicht bp_level_dz an der linken Hand aus."""
    m = bp_shoulders(p)
    lo, hi = -0.03, 0.03
    for _ in range(30):
        dx = (lo + hi) / 2
        d = bp_reach(p, 'L', dx + gx, m[1]) - bp_reach(p, 'R', dx - gx, m[1])
        lo, hi = (dx, hi) if d > 0 else (lo, dx)
    return [dx, m[1], min(bp_reach(p, 'L', dx + gx, m[1]), bp_reach(p, 'R', dx - gx, m[1]))]


def bp_level_dz(p, gx):
    """Oben: so viel höher reicht die linke Hand gestreckt als die Stange bei bp_level_top (0 bis auf enge Griffe)."""
    t = bp_level_top(p, gx)
    return bp_reach(p, 'L', t[0] + gx, t[1]) - t[2]


def bp_bar_level(p, gx, e, low=BP_LOW, yb=None):
    """Wie bp_bar, oben über bp_level_top (beide Arme gestreckt); unten mittig."""
    t = bp_level_top(p, gx)
    yb = bp_bottom_y(p, gx, low) if yb is None else yb
    return [t[0] * (1 - e), t[1] + (yb - t[1]) * e ** 0.6, t[2] + (low - t[2]) * e]


def bp_props(p, bar_y_rack, ablage=0.60):
    """Rack mit J-Haken auf 105 cm (vordere Pfosten über den Augen), Sicherheitsablagen; Flachbank, Kopfende 5 cm hinter
    dem Kopf."""
    head = joint(p, 'head')
    return (G.rack(0.0, round(bar_y_rack, 4), haken=BP_HOOK, ablage=ablage)
            + G.flachbank(0.0, round(head[1] + 0.25 - 0.61, 4), oben=BP_BENCH))


BP_GX = 0.275
_BP_P = bp_body()
BP_YB = bp_bottom_y(_BP_P, BP_GX)


def bp_pose(e):
    e = round(e, 4)
    return bp_arms(_BP_P, bp_bar_level(_BP_P, BP_GX, e, yb=BP_YB), BP_GX, BP_YB)


_BP, _BP_KEYS = _updown(bp_pose, 34, 5, 24)
_BP['P'] = bp_pose(0.0)
_BP_KEYS = _BP_KEYS + [('P', 9)]
mv('ex-barbell-bench-press-medium-grip', _BP,
   ('Rückenlage auf der Flachbank im Rack, Augen unter der Stange; Füße flach, Knie 90°; Gesäß, Schulterblätter und '
    'Hinterkopf auf der Bank; Obergriff 55 cm, Stange 60 kg ausgehoben über den Schultergelenken, Arme gestreckt.',
    {'O': 'Senken: Stange leicht schräg zur unteren Brust (68 cm), Ellbogen 45–60° abgespreizt, Unterarme senkrecht.',
     'O2': 'Kurzer Kontakt ohne Abfedern.',
     'D44': 'Drücken: Stange schräg zurück über die Schultergelenke, Arme gestreckt.'},
    'Gesäß auf der Bank, Füße, Schulterblätter.',
    'Stange prallt von der Brust; Gesäß hebt ab; Ellbogen 90° abgespreizt.'),
   seq_of(_BP_KEYS),
   {'cam': [-2.0, -1.9, 1.7], 'target': [0.0, 0.30, 0.75], 'lens': 30},
   props=bp_props(_BP_P, bp_top(_BP_P, BP_GX)[1] + 0.12) + G.langhantel('BB', scheibe=HP['BR_PLATE']))
# ---------- #2918 Guillotine-Bankdrücken ----------
# Rückenlage auf der Flachbank wie beim Fliegen (fly_base, Schultergelenke 53 cm), im Rack (J-Haken auf Augenhöhe).
# Obergriff 80 cm. Oben Arme gestreckt senkrecht über den Schultergelenken (Stange 110 cm). Die Stange sinkt in einem
# leichten Bogen 4 cm Richtung Kopf über den Hals (64 cm); die Oberarme bleiben quer zum Rumpf (85° abgespreizt) und
# sinken neben der Bank 48° unter die Waagerechte, die Ellbogen stehen dann 12 cm unter Bankhöhe.
GBP_GX = 0.40
GBP_LOW = 0.64
GBP_HEAD = 0.04


def gbp_top():
    p = CX['fly_base'](85.0)
    S = [(joint(p, 'upperarmL')[i] + joint(p, 'upperarmR')[i]) / 2 for i in range(3)]
    L = CA['_arm_len']('R') - 1e-4
    dx = GBP_GX - abs(joint(p, 'upperarmR')[0] - S[0])
    return p, [S[0], S[1], S[2] + math.sqrt(L * L - dx * dx)]


GBP_BASE, GBP_BAR0 = gbp_top()


def gbp_pose(e):
    """e = 0 oben (Arme gestreckt), 1 unten über dem Hals."""
    e = round(e, 4)
    y = GBP_BAR0[1] + GBP_HEAD * math.sin(math.pi / 2 * e)
    z = GBP_BAR0[2] + (GBP_LOW - GBP_BAR0[2]) * e
    p = HP['retract'](GBP_BASE, 6.0)
    p = OL['lb_set'](p, [GBP_BAR0[0], y, z], GBP_GX, pole=lambda sx: [sx * 1.0, 0.05, -0.9])
    return CA['twist_arms'](p, -90.0, 'LR')


_GBP_P, _GBP_K = _updown(gbp_pose, 34, 5, 24)
_GBP_P['P'] = gbp_pose(0.0)
_GBP = (_GBP_P, _GBP_K + [('P', 9)])
mv('ex-barbell-guillotine-bench-press', _GBP[0],
   ('Rückenlage auf der Flachbank im Rack: Hinterkopf, Schulterblätter und Gesäß auf dem Polster, Füße flach, Knie 85°; '
    'Langhantel 30 kg im Obergriff 80 cm, Arme gestreckt senkrecht über den Schultergelenken (Stange 110 cm).',
    {'O': 'Senken: Stange im leichten Bogen 4 cm Richtung Kopf bis über den Hals (64 cm), Oberarme quer zum Rumpf, '
          'Ellbogen 12 cm unter Bankhöhe.',
     'O2': 'Kurz unten, ohne Abfedern.',
     'D44': 'Drücken: Stange im Bogen zurück über die Schultergelenke, Arme gestreckt.',
     'P': 'Oben.'},
    'Gesäß auf der Bank, Füße, Schulterblätter.',
    'Kopf, Schulterblätter, Gesäß auf der Bank, Füße am Boden.'),
   seq_of(_GBP[1]),
   {'cam': [-1.7, -1.3, 1.45], 'target': [0.0, 0.45, 0.62], 'lens': 32},
   props=G.flachbank(0.0, 0.30) + G.rack(0.0, round(GBP_BAR0[1] + 0.10, 3), haken=round(GBP_BAR0[2] - 0.084, 3),
                                         ablage=0.55) + G.langhantel('BB'))
# ---------- #2919 Schrägbankdrücken mit mittlerem Griff ----------
# Hantelbank Lehne 30°, Sitz 15° (wie chest_fly #1987): Gesäß in der Ecke, Schultergelenke 80 cm. Obergriff 55 cm.
# Oben Arme gestreckt senkrecht über den Schultergelenken (Stange 140 cm); unten liegt die Stange auf der oberen Brust
# unter dem Schlüsselbein (6 cm von den Schultergelenken zur Hüfte, 13 cm vor der Rumpfachse: 88 cm), Unterarme
# senkrecht, Ellbogen etwa 50° vom Rumpf.
IBP2_PIVOT = (0.0, 0.44)
IBP2_GX = 0.275
IBP2_DOWN, IBP2_FRONT = 0.06, 0.13


def ibp2_body():
    return CX['lying'](30, IBP2_PIVOT, feet_x=0.25)


def ibp2_ends():
    p = ibp2_body()
    H, S, u, n = HP['trunk_axes'](p)
    n = [0.0, -u[2], u[1]]                                   # senkrecht zur Lehne, nach vorn oben
    SR = joint(p, 'upperarmR')
    L = CA['_arm_len']('R') - 1e-4
    top = [0.0, S[1], SR[2] + math.sqrt(L * L - (IBP2_GX - abs(SR[0])) ** 2)]
    low = [0.0] + [S[i] - IBP2_DOWN * u[i] + IBP2_FRONT * n[i] for i in (1, 2)]
    return top, low


IBP2_TOP, IBP2_LOW = ibp2_ends()


def ibp2_pose(e):
    e = round(e, 4)
    bar = [IBP2_TOP[i] + (IBP2_LOW[i] - IBP2_TOP[i]) * e for i in range(3)]
    return OL['lb_set'](ibp2_body(), bar, IBP2_GX, pole=lambda sx: [sx * 1.0, -1.0, -0.3])


_IBP2, _IBP2_KEYS = _updown(ibp2_pose, 34, 5, 24)
_IBP2['P'] = ibp2_pose(0.0)
_IBP2_KEYS = _IBP2_KEYS + [('P', 9)]
mv('ex-barbell-incline-bench-press-medium-grip', _IBP2,
   ('Hantelbank Lehne 30°, Sitz 15°: Gesäß in der Ecke, Rücken an der Lehne, Füße flach am Boden; Obergriff 55 cm, '
    'Arme gestreckt senkrecht über den Schultergelenken (Stange 140 cm).',
    {'O': 'Senken: Stange zur oberen Brust unter dem Schlüsselbein (88 cm), Unterarme senkrecht, Ellbogen etwa 50° '
          'vom Rumpf.',
     'O2': 'Unten kurz.',
     'D44': 'Drücken, bis die Arme gestreckt über den Schultergelenken stehen; oben kurz halten.'},
    'Gesäß an der Lehne.',
    'Gesäß hebt; Hohlkreuz.'),
   seq_of(_IBP2_KEYS),
   {'cam': [-2.3, -1.9, 1.35], 'target': [0.0, 0.25, 0.85], 'lens': 32},
   props=G.hantelbank(30, 15, IBP2_PIVOT) + G.langhantel('BB', scheibe=HP['BR_PLATE']))


# ---------- #2920 Dips am Boden (Hände auf der Bank, Fersen am Boden) ----------
# Flachbank quer hinter der Figur (lange Kante bei y = 0), Hände flach auf der Kante (Handgelenk 5 cm über dem
# Polster), Finger nach vorn, 40 cm auseinander; Beine gestreckt, Fersen fest am Boden. Mit gestreckten Beinen und
# festen Fersen wandert die Hüfte auf einem Bogen um die Sprunggelenke: unten liegt sie 10 cm weiter vorn. Oben sind
# die Arme gestreckt (Oberkörper leicht vor), unten stehen die Unterarme senkrecht, die Oberarme waagrecht
# (Ellbogen 90°, gerade nach hinten), der Oberkörper senkrecht.
BDF_EDGE = 0.0
BDF_HX = 0.20
BDF_HAND = (BDF_EDGE - 0.02, 0.44 + 0.05)     # Griffmitte der flachen Hand (y, z); Finger greifen über die Kante
BDF_WRIST = 0.072                             # Handgelenk so weit hinter der Griffmitte
BDF_HIP0 = (BDF_EDGE - 0.15, 0.50)            # Hüftgelenke oben: Gesäß 5 cm vor der Bankkante
BDF_ANKLE_Z = 0.08
BDF_FOOT = [0.0, -0.55, 0.83]                 # auf der Ferse, Zehen schräg nach oben


def bdf_leg():
    """Abstand Hüftgelenk – Sprunggelenk bei fast gestrecktem Knie (3°)."""
    from lib import _blen
    a, b = _blen('thighR'), _blen('shinR')
    return math.sqrt(a * a + b * b + 2 * a * b * math.cos(math.radians(3.0)))


BDF_ANKLE_Y = (
    BDF_HIP0[0] - math.sqrt(bdf_leg() ** 2 - (BDF_HIP0[1] - BDF_ANKLE_Z) ** 2))


def bdf_hip(z):
    return [0.0, BDF_ANKLE_Y + math.sqrt(bdf_leg() ** 2 - (z - BDF_ANKLE_Z) ** 2), z]


def bdf_trunk(hz, lean):
    from ablauf_lib import body
    return body(bdf_hip(hz), lean)


def bdf_lean_for(hz, sy):
    """Neigung (vor +), bei der die Schultergelenke bei y = sy liegen."""
    lo, hi = -30.0, 40.0
    for _ in range(30):
        m = (lo + hi) / 2
        y = joint(bdf_trunk(hz, m), 'upperarmR')[1]
        lo, hi = (m, hi) if y > sy else (lo, m)
    return (lo + hi) / 2


def bdf_solve():
    """Oben: Neigung, bei der die Arme gestreckt bis zum Handgelenk reichen; unten: Hüfthöhe und Neigung, bei denen
    die Schultergelenke waagrecht vor den Ellbogen senkrecht über den Handgelenken liegen."""
    from lib import _blen
    l1, lf = _blen('upperarmR'), _blen('forearmR')
    L = l1 + lf - 1e-4
    W = (BDF_HAND[0] + BDF_WRIST, BDF_HAND[1])
    hz = BDF_HIP0[1]
    lo, hi = -20.0, 40.0
    for _ in range(30):
        m = (lo + hi) / 2
        S = joint(bdf_trunk(hz, m), 'upperarmR')
        d = math.sqrt((abs(S[0]) - BDF_HX) ** 2 + (S[1] - W[0]) ** 2 + (S[2] - W[1]) ** 2)
        lo, hi = (lo, m) if d > L else (m, hi)
    lean0 = (lo + hi) / 2
    S0 = joint(bdf_trunk(hz, 0.0), 'upperarmR')
    dx = abs(S0[0]) - BDF_HX
    sy = W[0] - math.sqrt(l1 * l1 - dx * dx)
    sz = W[1] + lf
    lo, hi = 0.12, 0.45
    for _ in range(30):
        m = (lo + hi) / 2
        ln = bdf_lean_for(m, sy)
        z = joint(bdf_trunk(m, ln), 'upperarmR')[2]
        lo, hi = (m, hi) if z < sz else (lo, m)
    hz1 = (lo + hi) / 2
    return lean0, hz1, bdf_lean_for(hz1, sy)


BDF_LEAN0, BDF_HZ1, BDF_LEAN1 = bdf_solve()


def bdf_pose(e):
    from ablauf_lib import ankle_to, hand_to
    e = round(e, 4)
    hz = BDF_HIP0[1] + (BDF_HZ1 - BDF_HIP0[1]) * e
    p = bdf_trunk(hz, BDF_LEAN0 + (BDF_LEAN1 - BDF_LEAN0) * e)
    for sd, sx in (('L', 1), ('R', -1)):
        p = ankle_to(p, sd, [sx * 0.11, BDF_ANKLE_Y, BDF_ANKLE_Z], pole=(sx * 0.05, -0.3, 1.0), foot=BDF_FOOT)
        p = hand_to(p, sd, [sx * BDF_HX, BDF_HAND[0], BDF_HAND[1]], [sx * 0.15, 1.0, 0.3 * (1 - e)],
                    hand=[0.0, -1.0, -0.02])
    return p


_BDF, _BDF_KEYS = _updown(bdf_pose, 34, 5, 24)
_BDF_KEYS = _BDF_KEYS + [('P', 9)]
_BDF['P'] = bdf_pose(0.0)
mv('ex-bench-dips-on-floor', _BDF,
   ('Rücken zur Flachbank (quer); Hände flach auf der Bankkante hinter der Hüfte, 40 cm auseinander, Finger nach vorn, '
    'Arme gestreckt; Beine gestreckt, Fersen am Boden; Gesäß 5 cm vor der Bank.',
    {'O': 'Senken: Ellbogen gerade nach hinten bis 90°, Oberarme waagrecht, Unterarme senkrecht.',
     'O2': 'Unten kurz halten.',
     'P': 'Oben, Arme gestreckt.'},
    'Beine gestreckt, Fersen.',
    'Ellbogen nach außen.'),
   seq_of(_BDF_KEYS),
   {'cam': [-2.6, -0.4, 0.70], 'target': [0.0, -0.30, 0.50], 'lens': 32},
   props=G.flachbank(0.0, BDF_EDGE + 0.145, laengs='x'))


# ---------- #2921 Bank-Dips ----------
# Rücken zur Flachbank (quer, Kante bei y = 0), Hände auf der Kante (Griffmitte 4 cm auf dem Polster, Finger nach
# vorn), Beine gestreckt, Fersen fest am Boden. Mit gestreckten Beinen läuft die Hüfte auf einem Kreis um die Fersen
# und rückt beim Senken zur Bank; damit das Gesäß unten dicht vor der Kante bleibt (Hüftgelenke 12 cm davor), stehen
# die Fersen 95 cm vor der Bank. Höhe der Hüftgelenke oben, wo die Arme gerade gestreckt sind, und unten, wo die
# Ellbogen 90° haben, per Bisektion (46 → 26 cm); Schultergelenke 97 → 76 cm.
BDB_LEG, BDB_AZ, BDB_AY = 0.849, 0.085, -0.95
BDB_HAND = (0.22, 0.04, 0.49)
BDB_HZ = (0.457, 0.2582)
BDB_LEAN = (-5.0, 5.0)


def bdb_pose(e):
    from ablauf_lib import body, ankle_to, hand_to
    e = round(e, 4)
    hz = BDB_HZ[0] + (BDB_HZ[1] - BDB_HZ[0]) * e
    hy = BDB_AY + math.sqrt(BDB_LEG ** 2 - (hz - BDB_AZ) ** 2)
    p = body((0.0, hy, hz), BDB_LEAN[0] + (BDB_LEAN[1] - BDB_LEAN[0]) * e)
    for sd, sx in (('L', 1), ('R', -1)):
        p = ankle_to(p, sd, [sx * 0.10, BDB_AY, BDB_AZ], (0.0, -1, 0.3))
        p = hand_to(p, sd, [sx * BDB_HAND[0], BDB_HAND[1], BDB_HAND[2]], [sx * 0.15, 1.0, 0.2],
                    hand=[0.0, -1.0, -0.02])
    return p


def bdb_poses():
    P, K = _updown(bdb_pose, 34, 5, 24)
    P['P'] = bdb_pose(0.0)
    return P, K + [('P', 9)]


_BDB, _BDB_KEYS = bdb_poses()
mv('ex-bench-dips', _BDB,
   ('Rücken zur Flachbank (44 cm), Hände hinter der Hüfte auf der Bankkante, Finger nach vorn, Arme gestreckt; Beine '
    'gestreckt, Fersen 95 cm vor der Bank am Boden; Hüftgelenke 46 cm, 21 cm vor der Kante; Schultergelenke 97 cm.',
    {'O': 'Unten: Ellbogen 90° gerade nach hinten, Hüftgelenke 26 cm dicht vor der Bankkante, Schultergelenke 76 cm.',
     'O2': 'Kurz halten.',
     'D44': 'Hochdrücken, bis die Arme gestreckt sind.'},
    'Beine gestreckt, Fersen.',
    'Ellbogen nach außen; Gesäß weit vor der Bank.'),
   seq_of(_BDB_KEYS),
   {'cam': [-2.6, -0.45, 0.70], 'target': [0.0, -0.25, 0.55], 'lens': 32},
   props=G.flachbank(0.0, 0.145, laengs='x'))


# ---------- #2922 Bankdrücken mit engem Griff ----------
# Wie #2917 (bp_*), Obergriff 40 cm. Ellbogen 20° vom Rumpf abgespreizt (Pol 25 cm neben der Mitte), Unterarme unten
# 8° nach innen geneigt; Stange unten auf der unteren Brust (68 cm), Ellbogen dabei 37 cm (unter Bankhöhe).
BPN_GX = 0.20
BPN_EX = 0.25
BPN_YB = bp_bottom_y(_BP_P, BPN_GX)
BPN_DZ = bp_level_dz(_BP_P, BPN_GX)            # enger Griff: linke Hand oben 6 mm höher, Stange kaum schräg


def bpn_pose(e):
    e = round(e, 4)
    bar = bp_bar_level(_BP_P, BPN_GX, e, yb=BPN_YB)
    l1, l2 = bp_lengths()
    p = _BP_P
    for sd, sx in (('L', 1), ('R', -1)):
        S = joint(p, 'upperarm' + sd)
        E = [sx * BPN_EX, BPN_YB, BP_LOW - l2]
        z = bar[2] + (BPN_DZ * (1 - e) if sd == 'L' else 0.0)
        p = CA['arm_exact'](p, sd, [bar[0] + sx * BPN_GX, bar[1], z], [E[i] - S[i] for i in range(3)])
    return dict(p, BBx=bar[0], BBy=bar[1], BBz=bar[2])


_BPN, _BPN_KEYS = _updown(bpn_pose, 34, 5, 24)
_BPN['P'] = bpn_pose(0.0)
_BPN_KEYS = _BPN_KEYS + [('P', 9)]
mv('ex-bench-press-narrow-grip', _BPN,
   ('Rückenlage auf der Flachbank im Rack, Augen unter der Stange; Füße flach, Knie 90°; Gesäß, Schulterblätter und '
    'Hinterkopf auf der Bank; Obergriff 40 cm, Stange 60 kg ausgehoben über den Schultergelenken, Arme gestreckt.',
    {'O': 'Senken: Stange leicht schräg zur unteren Brust (68 cm), Ellbogen nah am Körper (20° abgespreizt).',
     'O2': 'Kurzer Kontakt ohne Abfedern.',
     'D44': 'Drücken: Stange schräg zurück über die Schultergelenke, Arme gestreckt.'},
    'Gesäß auf der Bank, Füße, Schulterblätter.',
    'Stange prallt von der Brust; Gesäß hebt ab; Ellbogen weit abgespreizt.'),
   seq_of(_BPN_KEYS),
   {'cam': [-2.0, -1.9, 1.7], 'target': [0.0, 0.30, 0.75], 'lens': 30},
   props=bp_props(_BP_P, bp_top(_BP_P, BPN_GX)[1] + 0.12) + G.langhantel('BB', scheibe=HP['BR_PLATE']))


# ---------- #2923 Bankdrücken (Powerlifting) ----------
# Wie #2917 (bp_*), Obergriff 75 cm; Füße zurückgezogen (Knie 105°, Fersen am Boden). Brücke: Lendenteil (spine) 30°
# und Brustteil (chest) 20° angehoben, der obere Brustteil fällt wieder bis auf die Schulterblätter ab (Höhe der
# Schultergelenke wie flach, BPP_UC per Bisektion): Brustbein 8 cm höher, unterer Rücken 4 cm, Gesäß und Schulterblätter
# auf dem Polster. Die untere Brust liegt dadurch höher: Stange unten 76 cm.
BPP_GX = 0.375
BPP_SPINE, BPP_CHEST = 30.0, 20.0


def bpp_body():
    p = bp_body(105.0)
    from lib import fk
    z0 = fk(p, ROOT0)['upperchest'][1][2]
    q = dict(p, spine=p['spine'] + BPP_SPINE, chest=p['chest'] + BPP_CHEST)
    lo, hi = -80.0, 0.0
    for _ in range(30):
        c = (lo + hi) / 2
        z = fk(dict(q, upperchest=p['upperchest'] + c), ROOT0)['upperchest'][1][2]
        lo, hi = (c, hi) if z < z0 else (lo, c)
    return dict(q, upperchest=p['upperchest'] + (lo + hi) / 2)


def bpp_lift(y):
    """Wie weit die Brust bei y (Fußrichtung −y) durch die Brücke höher liegt (zwischen den Knochenenden linear)."""
    from lib import fk
    f0, f1 = fk(bp_body(105.0), ROOT0), fk(_BPP_P, ROOT0)
    pts = sorted((f1[b][1][1], f1[b][1][2] - f0[b][1][2]) for b in ('spine', 'chest', 'upperchest'))
    pts = [(f1['spine'][0][1], 0.0)] + pts
    pts.sort()
    for (y0, d0), (y1, d1) in zip(pts, pts[1:]):
        if y0 <= y <= y1:
            return d0 + (d1 - d0) * (y - y0) / (y1 - y0)
    return 0.0


_BPP_P = bpp_body()
_bpp_yb0 = bp_bottom_y(_BPP_P, BPP_GX)
BPP_LOW = round(BP_LOW + bpp_lift(_bpp_yb0), 4)
BPP_YB = bp_bottom_y(_BPP_P, BPP_GX, BPP_LOW)


def bpp_top():
    """Stange oben über den Schultergelenken, beide Arme gestreckt (bp_level_top)."""
    return bp_level_top(_BPP_P, BPP_GX)


BPP_TOP = bpp_top()


def bpp_pose(e):
    e = round(e, 4)
    t = BPP_TOP
    bar = [t[0] * (1 - e), t[1] + (BPP_YB - t[1]) * e ** 0.6, t[2] + (BPP_LOW - t[2]) * e]
    return bp_arms(_BPP_P, bar, BPP_GX, BPP_YB, low=BPP_LOW)


_BPP, _BPP_KEYS = _updown(bpp_pose, 34, 19, 24)
_BPP['P'] = bpp_pose(0.0)
_BPP_KEYS = _BPP_KEYS + [('P', 9)]
mv('ex-bench-press-powerlifting', _BPP,
   ('Rückenlage auf der Flachbank im Rack, Augen unter der Stange; Füße zurückgezogen, Fersen am Boden, Knie 105°; '
    'Brücke: Brustbein 8 cm höher, Gesäß und Schulterblätter auf dem Polster; Obergriff 75 cm, Stange 60 kg '
    'ausgehoben über den Schultergelenken, Arme gestreckt.',
    {'O': 'Senken: Stange leicht schräg zur unteren Brust, Unterarme senkrecht.',
     'O2': 'Pause: Stange liegt ruhig auf der Brust.',
     'D58': 'Drücken: Stange schräg zurück über die Schultergelenke, Arme gestreckt.'},
    'Gesäß auf der Bank, Füße, Schulterblätter, Brücke.',
    'Stange prallt von der Brust; Gesäß hebt ab; Ellbogen 90° abgespreizt.'),
   seq_of(_BPP_KEYS),
   {'cam': [-2.0, -1.9, 1.7], 'target': [0.0, 0.30, 0.75], 'lens': 30},
   props=bp_props(_BPP_P, BPP_TOP[1] + 0.12) + G.langhantel('BB', scheibe=HP['BR_PLATE']))


# ---------- #2924 Bankdrücken mit Widerstandsbändern ----------
# Aufbau und Bahn wie #2917 (bp_*), Obergriff 62 cm, Langhantel 40 kg (je Seite 10 kg, Ø 45 cm). Je Seite ein langes
# Loop-Band (schwarz, mittel) vom Bandhaken am Fuß des vorderen Rackpfostens (10 cm hoch, außen) senkrecht hinauf um
# die Hülse außen neben der Scheibe; die Schlaufe geht mit der Stange und ist oben am stärksten gedehnt.
BPB_GX = 0.31
BPB_YB = bp_bottom_y(_BP_P, BPB_GX)
BPB_SLEEVE = 0.80
BPB_PEG_Z = 0.10
BPB_PLATE = (0.225, 0.045, '#2A2E37')


def bpb_pose(e):
    e = round(e, 4)
    return bp_arms(_BP_P, bp_bar_level(_BP_P, BPB_GX, e, yb=BPB_YB), BPB_GX, BPB_YB)


def bpb_bands(peg_y, farbe='#16181D', breit=0.022):
    out = []
    for sx in (-1, 1):
        out.append(G.rohr([sx * 0.675, peg_y, BPB_PEG_Z], [sx * (BPB_SLEEVE + 0.03), peg_y, BPB_PEG_Z], 0.012, G.METALL,
                          0.8))
        for dy in (-breit / 2, breit / 2):
            out.append(G.rohr([sx * BPB_SLEEVE, peg_y + dy, BPB_PEG_Z + 0.012],
                              {'at': 'p:BB', 'off': [sx * BPB_SLEEVE, dy, 0.025]}, 0.0045, farbe))
    return out


_BPB_TOP = bp_top(_BP_P, BPB_GX)
_BPB_RACK_Y = round(_BPB_TOP[1] + 0.12, 4)
_BPB, _BPB_KEYS = _updown(bpb_pose, 34, 5, 24)
_BPB['P'] = bpb_pose(0.0)
_BPB_KEYS = _BPB_KEYS + [('P', 9)]
mv('ex-bench-press-with-bands', _BPB,
   ('Rückenlage auf der Flachbank im Rack, Augen unter der Stange; Füße flach, Knie 90°; Obergriff 62 cm, Langhantel '
    '40 kg über den Schultergelenken, Arme gestreckt; je Seite ein schwarzes Loop-Band vom Haken am Rackfuß um die '
    'Hülse, oben stark gedehnt.',
    {'O': 'Senken: Stange leicht schräg zur unteren Brust (68 cm), Ellbogen 45–60° abgespreizt, Unterarme senkrecht; '
          'die Bänder entspannen sich.',
     'O2': 'Kurzer Kontakt ohne Abfedern.',
     'D44': 'Drücken gegen den zunehmenden Zug der Bänder, schräg zurück über die Schultergelenke.'},
    'Gesäß auf der Bank, Füße, Schulterblätter.',
    'Stange prallt von der Brust; Gesäß hebt ab; Ellbogen 90° abgespreizt.'),
   seq_of(_BPB_KEYS),
   {'cam': [-2.0, -1.9, 1.7], 'target': [0.0, 0.30, 0.75], 'lens': 30},
   props=bp_props(_BP_P, _BPB_RACK_Y) + G.langhantel('BB', scheibe=BPB_PLATE) + bpb_bands(_BPB_RACK_Y))


# ---------- #2925 Bankdrücken mit Ketten ----------
# Wie #2917 (bp_*), Obergriff 62 cm, Stange 50 kg (je Seite eine 15-kg-Scheibe Ø 45 cm). Je Seite eine 10-kg-Kette
# außen an der Scheibe über die Hülse gelegt (zwei Stränge, außerhalb der Rack-Pfosten); die Stränge hängen senkrecht
# bis auf den Boden, der Rest liegt dort als Schlaufe. Sinkt die Stange, legt sich mehr Kette ab (unter dem Boden
# verdeckt), steigt sie, hebt sich die Kette Glied für Glied.
BPC_GX = 0.31
BPC_YB = bp_bottom_y(_BP_P, BPC_GX)
BPC_CX = 0.77
BPC_PLATE = (0.225, 0.05, '#2456B8')
HG = _load('ablauf_hinge')


def bpc_pose(e):
    e = round(e, 4)
    return bp_arms(_BP_P, bp_bar_level(_BP_P, BPC_GX, e, yb=BPC_YB), BPC_GX, BPC_YB)


def bpc_props(y_floor):
    out = G.langhantel('BB', scheibe=BPC_PLATE)
    for sx in (-1, 1):
        for dy in (-0.035, 0.035):
            for k in range(32):                     # Glieder 4 cm, abwechselnd quer und längs; unter dem Boden verdeckt
                z0 = 0.012 - k * 0.04
                if k % 2:
                    out.append(G.rohr({'at': 'p:BB', 'off': [sx * BPC_CX, dy, z0 - 0.006]},
                                      {'at': 'p:BB', 'off': [sx * BPC_CX, dy, z0 - 0.034]}, 0.007, G.METALL, 0.6))
                else:
                    for ex in (-0.011, 0.011):
                        out.append(G.rohr({'at': 'p:BB', 'off': [sx * BPC_CX + ex, dy, z0 - 0.004]},
                                          {'at': 'p:BB', 'off': [sx * BPC_CX + ex, dy, z0 - 0.036]}, 0.005, G.METALL,
                                          0.6))
        out.append(G.rohr({'at': 'p:BB', 'off': [sx * BPC_CX, -0.035, 0.012]},
                          {'at': 'p:BB', 'off': [sx * BPC_CX, 0.035, 0.012]}, 0.011, G.METALL, 0.6))
        loop = [(0.0, -0.06), (0.10, -0.10), (0.07, -0.20), (-0.02, -0.16), (0.0, -0.06)]    # Schlaufe am Boden
        for side in (-1, 1):
            pts = [[sx * (BPC_CX + px), y_floor + side * (0.05 - py), 0.009] for px, py in loop]
            for a, b in zip(pts, pts[1:]):
                out += HG['chain_links'](a, b)
    return out


_BPC, _BPC_KEYS = _updown(bpc_pose, 34, 5, 24)
_BPC['P'] = bpc_pose(0.0)
_BPC_KEYS = _BPC_KEYS + [('P', 9)]
mv('ex-bench-press-with-chains', _BPC,
   ('Rückenlage auf der Flachbank im Rack, Augen unter der Stange; Füße flach, Knie 90°; Obergriff 62 cm, Stange 50 kg '
    'mit je einer 10-kg-Kette außen an der Scheibe ausgehoben über den Schultergelenken; die Ketten hängen bis auf den '
    'Boden, 40 cm liegen dort.',
    {'O': 'Senken: Stange leicht schräg zur unteren Brust (68 cm), Ellbogen 45–60° abgespreizt, Unterarme senkrecht; '
          'mehr Kette legt sich auf den Boden.',
     'O2': 'Kurzer Kontakt ohne Abfedern.',
     'D44': 'Drücken: Stange schräg zurück über die Schultergelenke, die Kette hebt sich Glied für Glied.'},
    'Gesäß auf der Bank, Füße, Schulterblätter.',
    'Stange prallt von der Brust; Gesäß hebt ab; Ellbogen 90° abgespreizt.'),
   seq_of(_BPC_KEYS),
   {'cam': [-2.0, -1.9, 1.7], 'target': [0.0, 0.30, 0.75], 'lens': 30},
   props=bp_props(_BP_P, bp_top(_BP_P, BPC_GX)[1] + 0.12)
   + bpc_props(round((bp_top(_BP_P, BPC_GX)[1] + BPC_YB) / 2, 4)))


# ---------- #2926 Bankdrücken mit der Langhantel ----------
# Aufbau und Bahn wie #2917 (bp_*), Obergriff 62 cm, 60 kg. Der linke Arm des Modells ist 2 mm länger und das linke
# Schultergelenk 1 cm höher: mittig gegriffen bliebe der linke Ellbogen oben 21° gebeugt. Die Stange liegt deshalb
# 2 cm zur linken Seite versetzt in den Händen (Griff je Seite 31 cm von der Stangenmitte, Stangenmitte 2 cm links
# der Körpermitte), dann sind oben beide Arme gestreckt (Stange 113 cm).
BPX_GX = 0.31
BPX_DX = 0.02


def bpx_top_z(p, gx=BPX_GX, dx=BPX_DX):
    m = bp_shoulders(p)
    zs = []
    for sd, sx in (('L', 1), ('R', -1)):
        S = joint(p, 'upperarm' + sd)
        L = CA['_arm_len'](sd) - 1e-4
        zs.append(S[2] + math.sqrt(L * L - (dx + sx * gx - S[0]) ** 2 - (m[1] - S[1]) ** 2))
    return min(zs)


BPX_YB = bp_bottom_y(_BP_P, BPX_GX)
BPX_TOP = [BPX_DX, bp_shoulders(_BP_P)[1], bpx_top_z(_BP_P)]


def bpx_pose(e):
    e = round(e, 4)
    t = BPX_TOP
    bar = [BPX_DX, t[1] + (BPX_YB - t[1]) * e ** 0.6, t[2] + (BP_LOW - t[2]) * e]
    return bp_arms(_BP_P, bar, BPX_GX, BPX_YB)


_BPX, _BPX_KEYS = _updown(bpx_pose, 34, 5, 24)
_BPX['P'] = bpx_pose(0.0)
_BPX_KEYS = _BPX_KEYS + [('P', 9)]
mv('ex-bench-press', _BPX,
   ('Rückenlage auf der Flachbank im Rack, Augen unter der Stange; Füße flach, Knie 90°; Gesäß, Schulterblätter und '
    'Hinterkopf auf der Bank; Obergriff 62 cm, Stange 60 kg ausgehoben über den Schultergelenken, Arme gestreckt.',
    {'O': 'Senken: Stange leicht schräg zur unteren Brust (68 cm), Ellbogen 45–60° abgespreizt, Unterarme senkrecht.',
     'O2': 'Kurzer Kontakt ohne Abfedern.',
     'D44': 'Drücken: Stange schräg zurück über die Schultergelenke, Arme gestreckt.'},
    'Gesäß auf der Bank, Füße, Schulterblätter.',
    'Stange prallt von der Brust; Gesäß hebt ab; Ellbogen 90° abgespreizt.'),
   seq_of(_BPX_KEYS),
   {'cam': [-2.0, -1.9, 1.7], 'target': [0.0, 0.30, 0.75], 'lens': 30},
   props=bp_props(_BP_P, BPX_TOP[1] + 0.12) + G.langhantel('BB', scheibe=HP['BR_PLATE']))


# ---------- #2927 Bankdrücken ----------
# Wie #2917 (bp_*: Flachbank im Rack, Knie 90°, J-Bahn, Unterarme unten senkrecht), Obergriff 60 cm.
BPG_GX = 0.30
BPG_YB = bp_bottom_y(_BP_P, BPG_GX)


def bpg_reach(p, sd, bar, gx):
    """Höhe, bis zu der der Arm einer Seite gestreckt reicht (links und rechts sind am Modell 1 cm verschieden)."""
    S = joint(p, 'upperarm' + sd)
    L = CA['_arm_len'](sd) - 1e-4
    sx = 1 if sd == 'L' else -1
    return S[2] + math.sqrt(L * L - (bar[0] + sx * gx - S[0]) ** 2 - (bar[1] - S[1]) ** 2)


def bpg_pose(e):
    """Wie bp_arms; oben steht jede Hand so hoch, wie ihr Arm gestreckt reicht (Stange um 1 cm geneigt, beide Ellbogen
    gestreckt)."""
    e = round(e, 4)
    p = _BP_P
    bar = bp_bar(p, BPG_GX, e, yb=BPG_YB)
    l1, l2 = bp_lengths()
    for sd, sx in (('L', 1), ('R', -1)):
        S = joint(p, 'upperarm' + sd)
        z = bar[2] + (bpg_reach(p, sd, bar, BPG_GX) - bp_top(p, BPG_GX)[2]) * (1 - e)
        E = [sx * BPG_GX, BPG_YB, BP_LOW - l2]
        p = CA['arm_exact'](p, sd, [bar[0] + sx * BPG_GX, bar[1], z], [E[i] - S[i] for i in range(3)])
    return dict(p, BBx=bar[0], BBy=bar[1], BBz=bar[2])


_BPG, _BPG_KEYS = _updown(bpg_pose, 34, 5, 24)
_BPG['P'] = bpg_pose(0.0)
_BPG_KEYS = _BPG_KEYS + [('P', 9)]
mv('ex-bench', _BPG,
   ('Rückenlage auf der Flachbank im Rack, Augen unter der Stange; Füße flach, Knie 90°; Gesäß, Schulterblätter und '
    'Hinterkopf auf der Bank; Obergriff 60 cm, Stange 60 kg ausgehoben über den Schultergelenken, Arme gestreckt.',
    {'O': 'Senken: Stange leicht schräg zur unteren Brust (68 cm), Ellbogen 45–60° abgespreizt, Unterarme senkrecht.',
     'O2': 'Kurzer Kontakt ohne Abfedern.',
     'D44': 'Drücken: Stange schräg zurück über die Schultergelenke, Arme gestreckt.'},
    'Gesäß auf der Bank, Füße, Schulterblätter.',
    'Stange prallt von der Brust; Gesäß hebt ab; Ellbogen 90° abgespreizt.'),
   seq_of(_BPG_KEYS),
   {'cam': [-2.0, -1.9, 1.7], 'target': [0.0, 0.30, 0.75], 'lens': 30},
   props=bp_props(_BP_P, bp_top(_BP_P, BPG_GX)[1] + 0.12) + G.langhantel('BB', scheibe=HP['BR_PLATE']))


# ---------- #2928 Board Press ----------
# Aufbau und Bahn wie #2917 (bp_*), Obergriff 62 cm. Ein Brettstapel (10 cm, 30 × 9 cm) liegt längs auf der unteren
# Brust, ein Gurt hält ihn; die Stange setzt auf dem Brett auf (78 cm statt 68 cm), die Unterarme stehen dort senkrecht.
BBD_GX = 0.31
BBD_LOW = 0.78
BBD_BOARD = 0.10
BBD_YB = bp_bottom_y(_BP_P, BBD_GX, BBD_LOW)


def bbd_top(p, gx):
    """Stange oben, beide Arme gestreckt: das Modell hat links eine etwas höhere Schulter und einen längeren Arm, also
    rückt die Stangenmitte um dx nach links (Bisektion), bis beide Hände gleich hoch reichen."""
    S = {s: joint(p, 'upperarm' + s) for s in 'LR'}
    L = {s: CA['_arm_len'](s) - 1e-4 for s in 'LR'}

    def z(s, dx):
        sx = 1 if s == 'L' else -1
        return S[s][2] + math.sqrt(L[s] ** 2 - (gx + sx * dx - abs(S[s][0])) ** 2)
    lo, hi = -0.1, 0.1
    for _ in range(40):
        m = (lo + hi) / 2
        lo, hi = (m, hi) if z('L', m) > z('R', m) else (lo, m)
    return m, z('R', m)


BBD_DX, BBD_ZTOP = bbd_top(_BP_P, BBD_GX)


def bbd_pose(e):
    e = round(e, 4)
    bar = bp_bar(_BP_P, BBD_GX, e, low=BBD_LOW, yb=BBD_YB)
    bar = [BBD_DX * (1 - e), bar[1], BBD_ZTOP + (BBD_LOW - BBD_ZTOP) * e]
    return bp_arms(_BP_P, bar, BBD_GX, BBD_YB, low=BBD_LOW)


def bbd_board():
    """Brettstapel unter der Stange (Oberkante an der Stangenunterseite), schwarzer Gurt darüber und an den Flanken
    hinunter bis zur Bank."""
    top = BBD_LOW - 0.014
    y, z0 = BBD_YB, top - BBD_BOARD
    out = [G.quader(-0.045, 0.045, y - 0.15, y + 0.15, z0 + 0.033 * i, z0 + 0.033 * (i + 1) - 0.002, G.HOLZ)
           for i in range(3)]
    out.append(G.quader(-0.05, 0.05, y - 0.025, y + 0.025, top - 0.001, top + 0.004, G.SCHWARZ))
    for sx in (-1, 1):
        out.append(G.rohr([sx * 0.048, y, top + 0.001], [sx * 0.17, y, z0 - 0.02], 0.004, G.SCHWARZ))
        out.append(G.rohr([sx * 0.17, y, z0 - 0.02], [sx * 0.16, y, BP_BENCH - 0.02], 0.004, G.SCHWARZ))
    return out


_BBD_TOP = bp_top(_BP_P, BBD_GX)
_BBD, _BBD_KEYS = _updown(bbd_pose, 34, 5, 24)
_BBD['P'] = bbd_pose(0.0)
_BBD_KEYS = _BBD_KEYS + [('P', 9)]
mv('ex-board-press', _BBD,
   ('Rückenlage auf der Flachbank im Rack, Augen unter der Stange; Füße flach, Knie 90°; Brettstapel 10 cm längs auf '
    'der unteren Brust, mit einem Gurt gehalten; Obergriff 62 cm, Langhantel 60 kg über den Schultergelenken, Arme '
    'gestreckt.',
    {'O': 'Senken: Stange leicht schräg auf das Brett (78 cm), Ellbogen 45–60° abgespreizt, Unterarme senkrecht.',
     'O2': 'Kurzer Kontakt mit dem Brett ohne Abfedern.',
     'D44': 'Drücken: Stange schräg zurück über die Schultergelenke, Arme gestreckt.'},
    'Gesäß auf der Bank, Füße, Schulterblätter, Brett.',
    'Stange prallt vom Brett; Gesäß hebt ab; Ellbogen 90° abgespreizt.'),
   seq_of(_BBD_KEYS),
   {'cam': [-2.0, -1.9, 1.7], 'target': [0.0, 0.30, 0.75], 'lens': 30},
   props=bp_props(_BP_P, _BBD_TOP[1] + 0.12) + G.langhantel('BB', scheibe=HP['BR_PLATE']) + bbd_board())


# ---------- #2929 Negativ-Brustpresse am Kabelzug ----------
# Rücken zum Doppelkabelzug (Rollen 150 cm, Rollenlinie 50 cm hinter den Fersen), Schrittstellung links vorn, Rumpf 10°
# vor, Knie 15°. Beide D-Griffe dicht vor der Brust (125 cm, 24 cm vor den Sprunggelenken), Ellbogen hinten außen.
# Im Wechsel drückt ein Arm schräg nach vorn unten zur Mitte, bis er gestreckt ist (Griff 100 cm vor dem Nabel).
CCD_FEET = {'L': (0.12, -0.30), 'R': (-0.12, 0.30)}
CCD_ROLLE = (1.50, 0.80)                       # Rollenhöhe, Rollenlinie (y, hinter den Sprunggelenken)
CCD_CHEST = (0.14, -0.24, 1.25)                # Griff an der Brust (x je Seite, y, z)
CCD_END = (0.03, 1.00)                         # Griff gestreckt: x neben der Mitte, Höhe


def ccd_body():
    return CX['stand'](10.0, CCD_FEET, 15.0)


def ccd_hand(p, sd, e):
    sx = 1 if sd == 'L' else -1
    a = [sx * CCD_CHEST[0], CCD_CHEST[1], CCD_CHEST[2]]
    if e <= 0:
        return a
    S = joint(p, 'upperarm' + sd)
    L = CA['_arm_len'](sd) - 1e-4
    x, z = sx * CCD_END[0], CCD_END[1]
    b = [x, S[1] - math.sqrt(L * L - (x - S[0]) ** 2 - (z - S[2]) ** 2), z]
    return [a[i] + (b[i] - a[i]) * e for i in range(3)]


def ccd_pose(er, el):
    p = ccd_body()
    for sd, sx, e in (('L', 1, el), ('R', -1, er)):
        p = CA['arm_exact'](p, sd, ccd_hand(p, sd, round(e, 4)), [sx * 1.0, 0.5 - 0.9 * e, -0.5])
    return p


def ccd_poses():
    keys, f = [], 0
    for side in ('R', 'L'):
        for k in range(0, 24, 6):
            e = 0.5 - 0.5 * math.cos(math.pi * k / 24)
            keys.append((f + k, ('A' if side == 'R' else 'M') if k == 0 else '%s%d' % (side, f + k),
                         ccd_pose(e, 0.0) if side == 'R' else ccd_pose(0.0, e)))
        keys.append((f + 24, side, ccd_pose(1.0, 0.0) if side == 'R' else ccd_pose(0.0, 1.0)))
        for k in range(6, 24, 6):
            e = 0.5 + 0.5 * math.cos(math.pi * k / 24)
            keys.append((f + 24 + k, '%s%d' % (side, f + 24 + k),
                         ccd_pose(e, 0.0) if side == 'R' else ccd_pose(0.0, e)))
        f += 48
    return timed(keys, 96)


_CCD, _CCD_KEYS = ccd_poses()
mv('ex-cable-chest-press-decline', _CCD,
   ('Rücken zum Doppelkabelzug (Rollen 150 cm), Schrittstellung links vorn, Rumpf 10° vor, Knie leicht gebeugt; beide '
    'Einhandgriffe dicht vor der Brust (125 cm), Seile kommen von oben hinten außen, Ellbogen hinten außen.',
    {'R': 'Rechts drücken: Arm schräg nach vorn unten zur Mitte, gestreckt, Griff 100 cm vor dem Nabel.',
     'M': 'Rechts zurück an die Brust.',
     'L': 'Links drücken, rechts bleibt an der Brust.'},
    'Rumpf dreht nicht, Füße.',
    'Rumpf dreht.'),
   seq_of(_CCD_KEYS),
   {'cam': [-2.2, -2.2, 1.30], 'target': [0.0, 0.0, 1.05], 'lens': 30},
   props=CX['cable_props'](_CCD['A'], CCD_ROLLE[0], CCD_ROLLE[1], last=3))


# ---------- #2930 Brustpresse am Kabelzug ----------
# Doppelkabelzug, Rollen 120 cm, Rollenlinie 50 cm hinter den Sprunggelenken; Schrittstellung mittig (links vorn
# 50 cm), Rumpf aufrecht. Griffe beginnen neben der Brust (120 cm, Ellbogen 45° vom Rumpf nach hinten außen) und gehen
# waagrecht nach vorn innen zusammen, bis die Arme fast gestreckt sind (Ellbogen 10°, Hände 10 cm auseinander).
CCP_ROLLE = (1.20, 0.50)
CCP_FEET = {'L': (0.12, -0.25), 'R': (-0.12, 0.25)}
CCP_Z = 1.20
CCP_X0, CCP_X1 = 0.23, 0.05
CCP_REACH = 0.995                              # Anteil der Armlänge vorn (Ellbogen ~10°)


def ccp_body():
    return CX['stand'](0.0, CCP_FEET, 8.0)


def ccp_ends(p, sd):
    sx = 1 if sd == 'L' else -1
    S = joint(p, 'upperarm' + sd)
    L = CA['_arm_len'](sd) * CCP_REACH
    a = [sx * CCP_X0, S[1] + 0.02, CCP_Z]
    dx, dz = sx * CCP_X1 - S[0], CCP_Z - S[2]
    b = [sx * CCP_X1, S[1] - math.sqrt(L * L - dx * dx - dz * dz), CCP_Z]
    return a, b


def ccp_pose(e):
    e = round(e, 4)
    p = ccp_body()
    for sd, sx in (('L', 1), ('R', -1)):
        a, b = ccp_ends(p, sd)
        t = [a[i] + (b[i] - a[i]) * e for i in range(3)]
        p = CA['arm_exact'](p, sd, t, [sx * (0.7 - 0.4 * e), 0.7 - 0.5 * e, -0.3])
    return p


_CCP, _CCP_KEYS = _updown(ccp_pose, 24, 7, 41)
mv('ex-cable-chest-press', _CCP,
   ('Doppelkabelzug, Rollen 120 cm, Einhandgriffe; Schrittstellung mittig vor den Türmen, links 50 cm vorn, Rumpf '
    'aufrecht; Griffe neben der Brust (120 cm), Ellbogen 45° vom Rumpf nach hinten außen, Seile schräg nach hinten außen.',
    {'O': 'Drücken: Griffe waagrecht nach vorn zusammen, Arme fast gestreckt, Hände 10 cm auseinander.',
     'O2': 'Vorn kurz halten.',
     'D39': 'Zurück, bis die Griffe neben der Brust sind.'},
    'Schrittstellung, Rumpf.',
    'Rumpf kippt nach vorn.'),
   seq_of(_CCP_KEYS),
   {'cam': [-1.9, -2.3, 1.80], 'target': [0.0, -0.10, 1.05], 'lens': 30},
   props=CX['cable_props'](ccp_pose(0.0), CCP_ROLLE[0], CCP_ROLLE[1]))


# ---------- #2931 Iron Cross am Kabelzug ----------
# Doppelkabelzug mit Rollen auf 200 cm, Stand mittig auf der Rollenlinie in Schrittstellung (links 30 cm vor). Arme
# mit festem Ellbogen 10° in der Schulterebene 45° über der Waagerechten; im Bogen seitlich nach unten und nach vorn
# vor die Hüfte, bis sich die Hände 10 cm kreuzen (rechte Hand vorn).
CIC_ELBOW = 10.0
CIC_ROLLE_Z, CIC_ROLLE_Y = 2.00, 0.0
CIC_END = {'L': (-0.05, -0.22, 0.98), 'R': (0.05, -0.30, 0.95)}


def cic_base():
    return CX['stand'](0, CX['SPLIT_L30'], 10, knee_leg='L')


def cic_dirs(p, side):
    """Anfangs- und Endrichtung der Griffmitte vom Schultergelenk."""
    sx = 1 if side == 'L' else -1
    S = joint(p, 'upperarm' + side)
    a = [sx * math.cos(math.radians(45)), 0.0, math.sin(math.radians(45))]
    e = CIC_END[side]
    b = [e[0] - S[0], e[1] - S[1], e[2] - S[2]]
    n = math.sqrt(sum(c * c for c in b))
    return a, [c / n for c in b]


def _cic_slerp(a, b, t):
    om = math.acos(max(-1.0, min(1.0, sum(a[i] * b[i] for i in range(3)))))
    if om < 1e-6:
        return a
    return [(math.sin((1 - t) * om) * a[i] + math.sin(t * om) * b[i]) / math.sin(om) for i in range(3)]


def cic_pose(e):
    e = round(e, 4)
    p = cic_base()
    for side, sx in (('L', 1), ('R', -1)):
        a, b = cic_dirs(p, side)
        d = _cic_slerp(a, b, e)
        p = CX['fly_arm'](p, side, d, CIC_ELBOW, [sx * 0.2, 1.0, -0.6 + 0.4 * e])
    return p


_CIC, _CIC_KEYS = _updown(cic_pose, 29, 10, 43)
mv('ex-cable-iron-cross', _CIC,
   ('Zwischen zwei Kabeltürmen (Rollen 200 cm, Einhandgriffe): Stand mittig auf der Rollenlinie, Schrittstellung; '
    'Arme seitlich 45° über der Waagerechten, Ellbogen 10°.',
    {'O': 'Arme im Bogen seitlich nach unten vor die Hüfte, Hände kreuzen sich 10 cm (95 cm hoch).',
     'O2': 'Halten.',
     'D48': 'Zurück in die Ausgangslage.'},
    'Ellbogenwinkel, Rumpf.',
    'Füße flach am Boden.'),
   seq_of(_CIC_KEYS),
   {'cam': [-0.6, -3.2, 1.40], 'target': [0.0, 0.0, 1.30], 'lens': 30},
   props=CX['cable_props'](cic_pose(0), CIC_ROLLE_Z, CIC_ROLLE_Y, last=2))


# ---------- #2932 Enggriff-Bankdrücken ----------
# Gleiche Ausführung wie #2922 (Obergriff 40 cm, Ellbogen 20° vom Rumpf, bpn_*): Bewegung übernommen.
mv('ex-cgbench', _BPN,
   ('Rückenlage auf der Flachbank im Rack, Augen unter der Stange; Füße flach, Knie 90°; Gesäß, Schulterblätter und '
    'Hinterkopf auf der Bank; Obergriff 40 cm, Stange 60 kg ausgehoben über den Schultergelenken, Arme gestreckt.',
    {'O': 'Senken: Stange leicht schräg zur unteren Brust (68 cm), Ellbogen nah am Körper (20° abgespreizt).',
     'O2': 'Kurzer Kontakt ohne Abfedern.',
     'D44': 'Drücken: Stange schräg zurück über die Schultergelenke, Arme gestreckt.'},
    'Gesäß auf der Bank, Füße, Schulterblätter.',
    'Stange prallt von der Brust; Gesäß hebt ab; Ellbogen weit abgespreizt.'),
   seq_of(_BPN_KEYS),
   {'cam': [-2.0, -1.9, 1.7], 'target': [0.0, 0.30, 0.75], 'lens': 30},
   props=bp_props(_BP_P, bp_top(_BP_P, BPN_GX)[1] + 0.12) + G.langhantel('BB', scheibe=HP['BR_PLATE']))


# ---------- #2933 Drücken mit Ketten (Chain Press) ----------
# Bahn wie #2917 (bp_*, oben über bp_bar_level, beide Arme gestreckt), Obergriff 62 cm, Knie 80°. Stange 20 kg mit je
# einer 10-kg-Scheibe; je Seite eine dünne Vorlaufkette (30 cm) 10 cm innerhalb des Hülsenendes über die Hülse gelegt,
# daran die Hauptkette (Glieder 16 mm), die senkrecht herabhängt; was tiefer als der Boden reicht, liegt als Haufen
# darunter (unter dem Boden verdeckt, sichtbar bleibt der Haufen in Schlingen).
CHP_GX = 0.31
CHP_KNEE = 80.0
_CHP_P = bp_body(CHP_KNEE)
CHP_YB = bp_bottom_y(_CHP_P, CHP_GX)
CHP_CX = 1.00                                   # Vorlaufkette 10 cm innerhalb des Hülsenendes (1,10 m)
CHP_LEAD = 0.30
CHP_PLATE = (0.225, 0.04, '#2F7D4F')            # 10 kg, Ø 45 cm


def chp_pose(e):
    e = round(e, 4)
    return bp_arms(_CHP_P, bp_bar_level(_CHP_P, CHP_GX, e, yb=CHP_YB), CHP_GX, CHP_YB)


def chp_props(y_floor):
    out = G.langhantel('BB', scheibe=CHP_PLATE)
    for sx in (-1, 1):
        x = sx * CHP_CX
        # Vorlaufkette: über die Hülse gelegt, zwei dünne Stränge bis zum Ring
        out.append(G.rohr({'at': 'p:BB', 'off': [x, -0.03, 0.0]}, {'at': 'p:BB', 'off': [x, 0.03, 0.0]}, 0.006,
                          G.METALL, 0.6))
        for dy in (-0.03, 0.03):
            out.append(G.rohr({'at': 'p:BB', 'off': [x, dy, 0.0]}, {'at': 'p:BB', 'off': [x, 0.0, -CHP_LEAD]}, 0.004,
                              G.METALL, 0.6))
        out.append(G.rohr({'at': 'p:BB', 'off': [x - 0.015, 0.0, -CHP_LEAD]},
                          {'at': 'p:BB', 'off': [x + 0.015, 0.0, -CHP_LEAD]}, 0.006, G.METALL, 0.6))
        # Hauptkette: Glieder 6 cm, abwechselnd quer und längs, senkrecht bis unter den Boden
        for k in range(28):
            z0 = -CHP_LEAD - 0.005 - k * 0.055
            if k % 2:
                out.append(G.rohr({'at': 'p:BB', 'off': [x, -0.012, z0 - 0.008]},
                                  {'at': 'p:BB', 'off': [x, -0.012, z0 - 0.052]}, 0.008, G.METALL, 0.6))
                out.append(G.rohr({'at': 'p:BB', 'off': [x, 0.012, z0 - 0.008]},
                                  {'at': 'p:BB', 'off': [x, 0.012, z0 - 0.052]}, 0.008, G.METALL, 0.6))
            else:
                for ex in (-0.012, 0.012):
                    out.append(G.rohr({'at': 'p:BB', 'off': [x + ex, 0.0, z0 - 0.006]},
                                      {'at': 'p:BB', 'off': [x + ex, 0.0, z0 - 0.054]}, 0.008, G.METALL, 0.6))
        # Haufen am Boden: Schlingen in zwei Lagen um den Fußpunkt
        loops = [[(0.0, 0.0), (0.12, -0.05), (0.10, -0.16), (-0.04, -0.14), (-0.08, -0.02), (0.0, 0.0)],
                 [(0.0, 0.0), (-0.10, 0.06), (-0.02, 0.15), (0.11, 0.10), (0.06, 0.01)]]
        for lay, loop in enumerate(loops):
            pts = [[x + sx * px, y_floor + py, 0.009 + 0.016 * lay] for px, py in loop]
            for a, b in zip(pts, pts[1:]):
                out += HG['chain_links'](a, b)
    return out


_CHP, _CHP_KEYS = _updown(chp_pose, 34, 0, 29)
_CHP['P'] = chp_pose(0.0)
_CHP_KEYS = _CHP_KEYS + [('P', 9)]
mv('ex-chain-press', _CHP,
   ('Rückenlage auf der Flachbank im Rack, Augen unter der Stange; Füße flach, Knie 80°; Obergriff 62 cm, Stange 20 kg '
    'mit je einer 10-kg-Scheibe ausgehoben über den Schultergelenken (113 cm); je Seite hängt eine Kette an einer '
    '30-cm-Vorlaufkette von der Hülse, 82 cm frei, der Rest liegt am Boden.',
    {'O': 'Senken: Stange leicht schräg zur unteren Brust (68 cm), Unterarme senkrecht; die Kette legt sich Glied für '
          'Glied auf den Haufen.',
     'D46': 'Drücken: dieselbe Bahn zurück, die Kette hebt sich vom Boden.',
     'P': 'Oben, Arme gestreckt.'},
    'Gesäß auf der Bank, Füße.',
    'Ketten schwingen.'),
   seq_of(_CHP_KEYS),
   {'cam': [-2.0, -1.9, 1.7], 'target': [0.0, 0.30, 0.75], 'lens': 30},
   props=bp_props(_CHP_P, bp_top(_CHP_P, CHP_GX)[1] + 0.12)
   + chp_props(round((bp_top(_CHP_P, CHP_GX)[1] + CHP_YB) / 2, 4)))


# ---------- #2934 Brustpresse an der Maschine (geraete.brustpresse, #1914) ----------
# Sitz 40 cm (niedrigste Stufe: so stehen die Füße flach), Lehne 10° zurück, Schultergelenke 100 cm; waagerechte Griffe
# 13 cm unter den Schultergelenken (87 cm, 2 cm unter den Brustwarzen). Hinten 24 cm neben der Mitte, 3 cm vor der
# Brust, Ellbogen außen hinten unten; vorn 15 cm neben der Mitte (30 cm auseinander), Ellbogen 10° gebeugt: 45 cm vor
# der Brust. Jeder Griff hängt an einem Hebel (85 cm) von einem Lager über der Mitte seines Wegs (22 cm nach außen versetzt).
CPM_SEAT, CPM_LEAN = 0.40, -10.0
CPM_X0, CPM_X1 = 0.24, 0.15
CPM_DZ, CPM_R = 0.13, 0.85


def cpm_body():
    return CX['seated_upright'](CPM_SEAT, 0.12, CPM_LEAN)


def cpm_ends():
    p = cpm_body()
    H, S, u, n = HP['trunk_axes'](p)
    gz = S[2] - CPM_DZ
    a = (gz - H[2]) / u[2]
    y0 = H[1] + a * u[1] + 0.125 * n[1] - 0.03

    def put(y):
        q = p
        for sd, sx in (('L', 1), ('R', -1)):
            q = CA['arm_exact'](q, sd, [sx * CPM_X1, y, gz], [sx, 0.3, -1.0])
        return messung.winkel(q, ROOT0)[0]['ellbogenR']
    lo, hi = y0 - 0.9, y0
    for _ in range(25):
        y = (lo + hi) / 2
        lo, hi = (y, hi) if put(y) < 10 else (lo, y)
    return gz, y0, round(y, 4)


import messung  # noqa: E402
CPM_Z, CPM_Y0, CPM_Y1 = cpm_ends()


def cpm_pivot(sx):
    a = [sx * CPM_X0, CPM_Y0]
    b = [sx * CPM_X1, CPM_Y1]
    c = math.hypot(b[0] - a[0], b[1] - a[1]) / 2
    return [(a[0] + b[0]) / 2, (a[1] + b[1]) / 2, CPM_Z + math.sqrt(CPM_R ** 2 - c * c)], c


def cpm_bearing(sx):
    """Lager des Hebels: auf der Drehachse 22 cm nach außen versetzt, damit der Hebel neben Kopf und Schultern läuft."""
    P, c = cpm_pivot(sx)
    dx, dy = sx * (CPM_X1 - CPM_X0), CPM_Y1 - CPM_Y0
    m = math.hypot(dx, dy)
    ax = [-dy / m, dx / m] if sx > 0 else [dy / m, -dx / m]
    if ax[0] * sx < 0:
        ax = [-ax[0], -ax[1]]
    return [P[0] + 0.22 * ax[0], P[1] + 0.22 * ax[1], P[2]]


def cpm_grip(sx, e):
    P, c = cpm_pivot(sx)
    a = [sx * CPM_X0, CPM_Y0]
    b = [sx * CPM_X1, CPM_Y1]
    d = [(b[0] - a[0]) / (2 * c), (b[1] - a[1]) / (2 * c)]
    t = math.asin(c / CPM_R) * (2 * e - 1)
    return [P[0] + CPM_R * math.sin(t) * d[0], P[1] + CPM_R * math.sin(t) * d[1], P[2] - CPM_R * math.cos(t)]


def cpm_pose(e):
    e = round(e, 4)
    p = cpm_body()
    pts = {}
    for sd, sx in (('L', 1), ('R', -1)):
        g = cpm_grip(sx, e)
        pole = [sx * (1.0 - 0.0 * e), 0.6 * (1 - e) + 0.3 * e, -0.6 * (1 - e) - 1.0 * e]
        p = CA['arm_exact'](p, sd, g, pole)
        pts.update({'G%sx' % sd: g[0], 'G%sy' % sd: g[1], 'G%sz' % sd: g[2]})
    p = CA['twist_arms'](p, -90)
    pts.update({'STKx': 0.0, 'STKy': cpm_stack_y(), 'STKz': 0.08 + 14 * 0.026 + 0.20 * e})
    return dict(p, **pts)


def cpm_back():
    H, S, u, n = HP['trunk_axes'](cpm_body())
    m = [H[i] + 0.28 * u[i] - 0.14 * n[i] for i in range(3)]
    return m[1], m[2]


def cpm_stack_y():
    ly, _ = cpm_back()
    return ly + 0.03 * math.cos(math.radians(10.0)) + 0.30 + 0.16


_CPM, _CPM_KEYS = _updown(cpm_pose, 24, 5, 38)
_CPM['P'] = cpm_pose(0.0)
_CPM_KEYS = _CPM_KEYS + [('P', 5)]
mv('ex-chest-press', _CPM,
   ('Brustpresse, 6 Platten (30 kg): Sitz 40 cm, Füße flach, Rücken an der 10° geneigten Lehne, Schulterblätter '
    'zurück; Obergriff an den waagerechten Griffen neben der Brust (87 cm), Ellbogen außen.',
    {'O': 'Drücken: Griffe nach vorn und zueinander, 45 cm vor die Brust, bis die Arme fast gestreckt sind '
          '(Ellbogen 10°).',
     'O2': 'Kurz halten.',
     'D37': 'Zurück, bis die Griffe neben der Brust sind; Stapel setzt nicht ab.'},
    'Rücken an der Lehne, Schultern.',
    'Schultern rollen nach vorn.'),
   seq_of(_CPM_KEYS),
   {'cam': [-2.6, -0.9, 1.30], 'target': [0.0, -0.10, 0.90], 'lens': 32},
   props=G.brustpresse(0.0, CPM_SEAT, cpm_back(), 10.0,
                       {'L': [round(v, 4) for v in cpm_bearing(1)], 'R': [round(v, 4) for v in cpm_bearing(-1)]}))


# ---------- #2935 Brustpresse (Machine Chest Press) ----------
# Gleiche Maschine und gleicher Ablauf wie #2934 (cpm_*): Griffe 87 cm statt 115 cm (sonst Sitz 70 cm, Füße in der
# Luft), vorn 45 cm vor der Brust bei Ellbogen 10°.
mv('ex-chestpress', _CPM,
   ('Brustpresse: Sitz 40 cm, Füße flach, Rücken an der 10° geneigten Lehne, Schulterblätter zurück, Brust gehoben; '
    'Griffe neben der Brust (87 cm), Ellbogen 45° vom Rumpf.',
    {'O': 'Drücken: Griffe nach vorn, bis die Arme fast gestreckt sind (Ellbogen 10°), 45 cm vor der Brust.',
     'O2': 'Vorn kurz halten.',
     'D37': 'Zurück, bis die Griffe neben der Brust sind; Stapel setzt nicht ab.'},
    'Rücken an der Lehne, Schultern.',
    'Schultern rollen nach vorn; Ellbogen durchgestreckt.'),
   seq_of(_CPM_KEYS),
   {'cam': [-2.6, -0.9, 1.30], 'target': [0.0, -0.10, 0.90], 'lens': 32},
   props=G.brustpresse(0.0, CPM_SEAT, cpm_back(), 10.0,
                       {'L': [round(v, 4) for v in cpm_bearing(1)], 'R': [round(v, 4) for v in cpm_bearing(-1)]}))


# ---------- #2936 Liegestütz mit Klatschen ----------
# Liegestütz-Grundlage pu_*: hoher Stütz auf den Zehen (Sprunggelenke fest), Körper gerade als Brett um die
# Sprunggelenke gekippt (Winkel a über dem Boden, wie ablauf_jump.dp_pose), Hände flach am Boden (Handmitten ±hx),
# Finger nach vorn, Ellbogen nach hinten. Mit Handmitten 60 cm sind die Arme bei a = 22° gestreckt (Schultergelenke
# 58 cm); unten (a = 10°) Schultergelenke 31 cm, Brust 8 cm über dem Boden, Ellbogen 104°. Klatschen: Schultergelenke
# 75 cm (a = 30°), die Hände treffen sich vor der Brust.
JP = _load('ablauf_jump')
PU_HX = 0.30
PU_TOP, PU_LOW, PU_PUSH, PU_FLY, PU_LAND = 22.0, 10.0, 25.0, 30.0, 20.5
PU_CLAP = (0.022, -1.17, 0.42)                 # Griffmitte rechts gespiegelt: x, y (vorn −), z


def pu_pose(a, hx=PU_HX, up=0.0):
    """Liegestütz-Grundpose: Brettwinkel a, Hände flach am Boden (up = Hände angehoben)."""
    return JP['dp_pose'](a, hx, up)


def cl_clap(a, t=1.0):
    """t = 1: Hände vor der Brust zusammen (Handflächen zueinander), t = 0: Hände über ihrem Platz am Boden."""
    from ablauf_lib import hand_to
    p = pu_pose(a, PU_HX, 0.10)
    if t <= 0:
        return p
    for sd, sx in (('L', 1), ('R', -1)):
        g = joint(dict(p), 'hand' + sd)
        tgt = [sx * PU_CLAP[0], PU_CLAP[1], PU_CLAP[2]]
        base = [g[0], g[1], g[2]]
        q = [base[i] + (tgt[i] - base[i]) * t for i in range(3)]
        p = hand_to(p, sd, q, [sx * 1.0, 0.4, 0.4], hand=[0.0, -0.6, -0.8])
        p = CA['twist_arms'](p, 90.0 * t, sd)
    return p


def cl_poses():
    P = {'S': pu_pose(PU_TOP), 'D': pu_pose(PU_LOW), 'U': pu_pose(PU_PUSH, up=0.03),
         'C': cl_clap(PU_FLY), 'C2': cl_clap(PU_FLY), 'F': pu_pose(27.0, up=0.08), 'L': pu_pose(PU_LAND)}
    keys = [('S', 19), ('D', 4), ('U', 3), ('C', 3), ('C2', 4), ('F', 3), ('L', 2)]
    return P, keys


_CL, _CL_KEYS = cl_poses()
mv('ex-clap-push-up', _CL,
   ('Hoher Stütz: Hände flach 60 cm auseinander (Handmitten) unter den Schultern, Finger nach vorn, Arme gestreckt; '
    'auf den Fußballen, Körper gerade; Schultergelenke 58 cm.',
    {'D': 'Senken als Brett, bis die Brust 8 cm über dem Boden ist (Schultergelenke 31 cm).',
     'C': 'Explosiv hoch: die Hände verlassen den Boden, Schultergelenke 75 cm; die Hände klatschen vor der Brust.',
     'L': 'Hände zurück an ihren Platz, Landung mit Ellbogen 25°, weich abfangen.'},
    'Körperlinie, Füße, Kopf in Verlängerung.',
    'Hüfte knickt nicht; keine Landung auf gestreckten Armen.'),
   [[k, _CL_KEYS[(i + 1) % len(_CL_KEYS)][0], f] for i, (k, f) in enumerate(_CL_KEYS)],
   {'cam': [-2.6, -2.0, 0.60], 'target': [0.0, -0.80, 0.35], 'lens': 32})


# ---------- #2937 Uhr-Liegestütz ----------
# Liegestütz wie ex-pushup: Hände flach 55 cm auseinander (Handmitten), Handgelenke unter den Schultern, Körper als Brett
# von den Fußballen (pike); unten Schultergelenke 30 cm (Brust 8 cm über dem Boden). Danach dreht der Körper als Brett
# 20° um die Mitte der Füße nach rechts; die rechte Hand setzt zuerst um, dann die linke (je 6 cm angehoben).
CPU_HX = 0.275
CPU_TURN = -20.0                         # Grad um die Hochachse; negativ = Hände wandern zur rechten Seite (−x)
CPU_LIFT = 0.06
CPU_DIP = 0.12                           # Anteil des Liegestützes, um den der Körper beim Drehen nachgibt


def cpu_base(alpha):
    from ablauf_anti_extension import pike
    return pike(alpha, 0, head=90 - alpha + 12)


def _cpu_feet(p):
    a, b = joint(p, 'footL'), joint(p, 'footR')
    return [(a[i] + b[i]) / 2 for i in range(3)]


CPU_C = _cpu_feet(cpu_base(20.0))         # Drehpunkt: Mitte der Sprunggelenke (bleibt bei jeder Neigung)


def _cpu_rot(v, th, about=None):
    c, s = math.cos(math.radians(th)), math.sin(math.radians(th))
    o = about or [0.0, 0.0, 0.0]
    x, y = v[0] - o[0], v[1] - o[1]
    return [o[0] + c * x - s * y, o[1] + s * x + c * y, v[2]]


CPU_OFF = 0.072                          # Griffmitte vor dem Handgelenk bei flacher Hand (wie BDF_WRIST)


def cpu_grip(sd, hand_y):
    """Griffmitte der flachen Hand (Drehung 0), Handgelenk bei hand_y."""
    sx = 1 if sd == 'L' else -1
    return [sx * CPU_HX, hand_y - CPU_OFF, 0.05]


def cpu_place(alpha, th):
    """Brett mit Neigung alpha, um th um die Füße gedreht (Füße bleiben)."""
    from lib import tilt
    p = tilt(cpu_base(alpha), gz=th)
    f = _cpu_feet(p)
    return dict(p, dx=p['dx'] + CPU_C[0] - f[0], dy=p['dy'] + CPU_C[1] - f[1], dz=p['dz'] + CPU_C[2] - f[2])


def cpu_hands(p, th, hand_y, phi, lift, bend=0.0):
    from ablauf_lib import hand_to
    for sd, sx in (('L', 1), ('R', -1)):
        g = _cpu_rot(cpu_grip(sd, hand_y), phi[sd], CPU_C)
        g[2] += lift[sd]
        pole = _cpu_rot([sx * 1.0, 1.0, 1.0 + bend], th)
        hd = _cpu_rot([0.0, -1.0, -0.02], phi[sd])
        p = hand_to(p, sd, g, pole, hand=hd)
    return p


def cpu_top_alpha():
    """Neigung, bei der die Arme auf den flachen Händen gestreckt sind (Handgelenke unter den Schultergelenken)."""
    import messung
    lo, hi = 12.0, 32.0
    for _ in range(30):
        m = (lo + hi) / 2
        p = cpu_base(m)
        hy = joint(p, 'upperarmR')[1]
        q = cpu_hands(p, 0.0, hy, {'L': 0.0, 'R': 0.0}, {'L': 0.0, 'R': 0.0})
        w = messung.winkel(q, ROOT0)[0]
        e = max(w['ellbogenR'], w['ellbogenL'])
        lo, hi = (m, hi) if e > 4.0 else (lo, m)
    return lo


CPU_TOP = round(cpu_top_alpha(), 3)
CPU_HY = joint(cpu_base(CPU_TOP), 'upperarmR')[1]


def cpu_bottom_alpha():
    lo, hi = 3.0, CPU_TOP
    for _ in range(30):
        m = (lo + hi) / 2
        lo, hi = (lo, m) if joint(cpu_base(m), 'upperarmR')[2] > 0.30 else (m, hi)
    return m


CPU_BOT = round(cpu_bottom_alpha(), 3)


def cpu_pose(e=0.0, th=0.0, phi=None, lift=None):
    """e: 0 oben, 1 unten (Liegestütz); th: Drehung des Körpers; phi/lift je Hand."""
    a = CPU_TOP + (CPU_BOT - CPU_TOP) * e
    phi = phi or {'L': th, 'R': th}
    lift = lift or {'L': 0.0, 'R': 0.0}
    return cpu_hands(cpu_place(a, th), th, CPU_HY, phi, lift)


def cpu_poses():
    keys = [(0, 'A', cpu_pose())]
    for f in range(5, 29, 5):
        keys.append((f, 'D%d' % f, cpu_pose(0.5 - 0.5 * math.cos(math.pi * f / 29))))
    keys += [(29, 'B', cpu_pose(1.0)), (34, 'B2', cpu_pose(1.0))]
    for f in range(38, 53, 4):
        keys.append((f, 'U%d' % f, cpu_pose(0.5 + 0.5 * math.cos(math.pi * (f - 34) / 19))))
    keys.append((53, 'T', cpu_pose()))
    keys.append((58, 'T2', cpu_pose()))
    # 58–86 Drehen: der Körper dreht stetig, die Hände setzen in vier Schritten um (rechts, links, rechts, links, je 10°);
    # dabei sinkt der Körper leicht (Ellbogen geben nach), damit die Stützhand auch seitlich versetzt am Boden bleibt.
    steps = (('R', 0.0, 61, 67), ('L', 0.0, 66, 72), ('R', -10.0, 72, 78), ('L', -10.0, 77, 83))
    for f in range(60, 86, 2):
        u = (f - 58) / 28.0
        th = CPU_TURN * (0.5 - 0.5 * math.cos(math.pi * u))
        ph, lf = {}, {'L': 0.0, 'R': 0.0}
        for sd in 'LR':
            ph[sd] = 0.0
            for s_, a0, f0, f1 in steps:
                if s_ != sd or f < f0:
                    continue
                v = min(1.0, (f - f0) / (f1 - f0))
                ph[sd] = a0 - 10.0 * (0.5 - 0.5 * math.cos(math.pi * v))
                if v < 1.0:
                    lf[sd] = CPU_LIFT * math.sin(math.pi * v)
        keys.append((f, 'R%d' % f, cpu_pose(CPU_DIP * math.sin(math.pi * u), th, ph, lf)))
    keys.append((86, 'E', cpu_pose(0.0, CPU_TURN)))
    return timed(keys, 86)


_CPU, _CPU_KEYS = cpu_poses()
mv('ex-clock-push-up', _CPU,
   ('Liegestütz: Hände flach 55 cm auseinander, Handgelenke unter den Schultern, Arme gestreckt, Körper von den '
    'Fußballen bis zum Kopf eine Linie (Schultergelenke 58 cm).',
    {'B': 'Liegestütz: der Körper sinkt als Brett, bis die Brust 8 cm über dem Boden ist (Schultergelenke 30 cm), '
          'Ellbogen 45° vom Rumpf nach hinten außen; hoch.',
     'T': 'Oben, Arme gestreckt.',
     'E': 'Weiterdrehen: der Körper dreht als Brett 20° um die Füße nach rechts, die Hände setzen abwechselnd um '
          '(rechts, links, rechts, links), je Hand 42 cm auf einem Kreisbogen um die Füße.'},
    'Körperlinie, Füße, Kopf in Verlängerung.',
    'Hüfte hängt durch oder geht hoch.'),
   seq_of(_CPU_KEYS),
   {'cam': [-2.8, -0.70, 0.40], 'target': [0.0, -0.70, 0.30], 'lens': 32}, ground='floor')


# ---------- #2938 Enger Liegestütz auf einer Kurzhantel ----------
# Kurzhantel mit sechseckigen Köpfen (Schlüsselweite 20 cm) quer am Boden, Griffmitte 10 cm hoch. Brett von den
# Fußballen (anti_extension.pike), Hände nebeneinander am Griff (Griffmitten ±3,5 cm), Obergriff, Handgelenk gerade.
# Griff 15 cm fußwärts der Schultergelenke im Stütz (unter dem unteren Brustbein). Oben gestreckte Arme bei 27,4°
# Beinwinkel (Schultergelenke 69 cm); unten 9° (Schultergelenke 28 cm, Brustbein 4 cm über den Fäusten),
# Ellbogen 129°, Oberarme am Rumpf, Unterarme schräg.
CGD_GX, CGD_GY, CGD_GZ = 0.035, -1.15, 0.10
CGD_TOP, CGD_LOW = 27.36, 9.0
CGD_HEX = 0.10                                  # halbe Schlüsselweite der Köpfe (= Griffhöhe)


def cgd_pose(a):
    import ablauf_anti_extension as A
    p = A.pike(a, 0, head=90 - a + 12)
    for sd, sx in (('L', 1), ('R', -1)):
        p = CA['arm_exact'](p, sd, [sx * CGD_GX, CGD_GY, CGD_GZ], [sx * 0.4, 1.0, 0.2])
    return CA['twist_arms'](p, -90.0, 'LR')


def cgd_dumbbell():
    """Kurzhantel fest am Boden, Achse quer (x): Griff 13 cm, Köpfe sechseckig (drei gedrehte Quader), 6 cm breit."""
    r = CGD_HEX / math.cos(math.radians(30))
    out = [G.rohr([-0.068, CGD_GY, CGD_GZ], [0.068, CGD_GY, CGD_GZ], 0.016, '#8C93A0', 0.8)]
    for sx in (1, -1):
        for i, rot in enumerate((0.0, 60.0, 120.0)):     # Stirnflächen leicht versetzt (sonst flimmern sie)
            out.append({'t': 'box', 'loc': [sx * 0.098, CGD_GY, CGD_GZ], 'scale': [0.03 - 0.0004 * i, r / 2, CGD_HEX],
                        'rot': rot, 'color': '#1C1E22'})
    return out


def _cgd(e):
    return cgd_pose(CGD_TOP + (CGD_LOW - CGD_TOP) * round(e, 4))


_CGD, _CGD_KEYS = _updown(_cgd, 29, 5, 19)
_CGD['P'] = _cgd(0.0)
_CGD_KEYS = _CGD_KEYS + [('P', 5)]
mv('ex-close-grip-push-up-off-of-a-dumbbell', _CGD,
   ('Kurzhantel mit sechseckigen Köpfen quer am Boden (Griff 10 cm hoch); Liegestütz auf den Fußballen, Körper gerade; '
    'beide Hände nebeneinander am Griff unter dem unteren Brustbein, Obergriff, Arme gestreckt (Schultergelenke 69 cm).',
    {'O': 'Senken als Brett, Ellbogen am Körper, bis das Brustbein 4 cm über den Fäusten ist (Schultergelenke 28 cm).',
     'O2': 'Unten kurz halten.',
     'D38': 'Drücken bis zur Streckung.',
     'P': 'Oben kurz halten.'},
    'Körperlinie, Füße, Kopf in Verlängerung.',
    'Hüfte hängt durch oder geht hoch; Ellbogen 90° seitlich.'),
   seq_of(_CGD_KEYS),
   {'cam': [-2.6, -0.9, 0.55], 'target': [0.0, -0.70, 0.30], 'lens': 32},
   props=cgd_dumbbell())


# ---------- #2939 Crossover mit Widerstandsbändern ----------
# Rücken zum Rack, vordere Pfosten 60 cm hinter den Sprunggelenken (innen 120 cm breit); je Seite ein schwarzes
# Loop-Band (mittel) um den Pfosten auf Schulterhöhe, die Schlaufe in der Hand. Arme mit Ellbogen 15° von seitlich
# (waagrecht) in waagrechten Bögen nach vorn innen, bis sich die Hände vor dem Brustbein fast berühren. An einem
# einzigen Pfosten hinter der Körpermitte liefe das Band am Ende durch den Rumpf: daher die beiden Rackpfosten.
COB_FEET = {'L': (0.12, 0.0), 'R': (-0.12, 0.0)}
COB_ELBOW = 15.0
COB_POST_Y = 0.60
COB_POST_X = 0.6375
COB_GAP = 0.05


def cob_body():
    return CX['stand'](0.0, COB_FEET, 5.0)


def _cob_dir(sx, th):
    a = math.radians(th)
    return [sx * math.cos(a), -math.sin(a), 0.0]


def cob_end():
    """Winkel th (0 = seitlich, 90 = nach vorn), bei dem die Griffmitte COB_GAP neben der Mitte liegt."""
    p = cob_body()
    S = joint(p, 'upperarmR')
    r = CX['reach_len']('R', COB_ELBOW)
    lo, hi = 60.0, 130.0
    for _ in range(30):
        th = (lo + hi) / 2
        x = S[0] + _cob_dir(-1, th)[0] * r
        lo, hi = (th, hi) if x < -COB_GAP else (lo, th)
    return th


COB_TH0 = 0.0
COB_TH1 = round(cob_end(), 3)


def cob_pose(e):
    e = round(e, 4)
    p = cob_body()
    th = COB_TH0 + (COB_TH1 - COB_TH0) * e
    for sd, sx in (('L', 1), ('R', -1)):
        d = _cob_dir(sx, th)
        pole = [sx * 0.6 * e, 0.6 * (1 - e) + 0.2, -0.8]
        p = CX['fly_arm'](p, sd, d, COB_ELBOW, pole)
    q = dict(p)
    for sd, sx in (('L', 1), ('R', -1)):
        S = joint(p, 'upperarm' + sd)
        r = CX['reach_len'](sd, COB_ELBOW)
        d = _cob_dir(sx, th)
        q.update({'CB%sx' % sd: S[0] + d[0] * r, 'CB%sy' % sd: S[1] + d[1] * r, 'CB%sz' % sd: S[2] + d[2] * r})
    return q


def cob_props():
    S = joint(cob_body(), 'upperarmL')
    z = round(S[2], 3)
    out = G.rack(0.0, COB_POST_Y, haken=1.10, ablage=0.60)
    for sd, sx in (('L', 1), ('R', -1)):
        px = sx * COB_POST_X
        for dz in (-0.011, 0.011):
            out.append(G.rohr([px - sx * 0.04, COB_POST_Y - 0.04, z + dz], {'at': 'p:CB' + sd, 'off': [0.0, 0.0, dz]},
                              0.005, '#16181D'))
        out.append(G.rohr([px - sx * 0.045, COB_POST_Y - 0.045, z], [px + sx * 0.045, COB_POST_Y - 0.045, z],
                          0.008, '#16181D'))
    return out


_COB, _COB_KEYS = _updown(cob_pose, 24, 10, 38)
mv('ex-cross-over-with-bands', _COB,
   ('Rücken zum Rack, Sprunggelenke 60 cm vor den vorderen Pfosten; je Seite ein schwarzes Loop-Band um den Pfosten '
    'auf Schulterhöhe (145 cm), Schlaufe in der Hand; Arme seitlich waagrecht, Ellbogen 15°, Bänder gespannt.',
    {'O': 'Zusammen: Arme in waagrechten Bögen nach vorn innen, Hände vor dem Brustbein zusammen.',
     'O2': 'Halten.',
     'D42': 'Zurück, bis die Arme wieder seitlich sind.'},
    'Ellbogenwinkel 15°, Rumpf, Beine.',
    'Arme beugen.'),
   seq_of(_COB_KEYS),
   {'cam': [-1.4, -2.6, 1.9], 'target': [0.0, 0.0, 1.20], 'lens': 30},
   props=cob_props())


# ---------- #2940 Kurzhantel-Bankdrücken ----------
# Rückenlage auf der Flachbank wie #2917 (bp_body, Schultergelenke 54 cm), zwei 22-kg-Kurzhanteln (39 cm, Köpfe
# 13,5 × 12,5 cm) im Obergriff, Hantelachsen quer in einer Linie. Oben jeder Arm gestreckt (jede Hand so hoch, wie ihr
# Arm reicht, die Hanteln sind nicht verbunden), innere Köpfe 10 cm auseinander (Griffmitten 49 cm); unten Griffmitten
# 60 cm auseinander auf 70 cm neben der Brust, Unterarme senkrecht (Ellbogen genau unter den Händen).
DBB_LEN, DBB_HEAD, DBB_RHEAD = 0.39, 0.125, 0.068
DBB_TOP_X = 0.05 + DBB_LEN / 2
DBB_LOW_X, DBB_LOW = 0.30, 0.70


def dbb_ends(p, top_x=DBB_TOP_X, low_x=DBB_LOW_X, low=DBB_LOW):
    """Griffmitten je Seite oben (Arm gestreckt über dem Schultergelenk) und unten (Unterarm senkrecht) und der
    Ellbogen unten: {sd: (top, bottom, elbow)}."""
    m = bp_shoulders(p)
    out = {}
    for sd, sx in (('L', 1), ('R', -1)):
        top = [sx * top_x, m[1], bp_reach(p, sd, sx * top_x, m[1]) - 1e-4]
        S = joint(p, 'upperarm' + sd)
        from lib import _blen
        l1, l2 = _blen('upperarm' + sd), _blen('forearm' + sd) + 0.45 * _blen('hand' + sd)
        yb = S[1] - math.sqrt(l1 * l1 - (sx * low_x - S[0]) ** 2 - (low - l2 - S[2]) ** 2)
        out[sd] = (top, [sx * low_x, yb, low], [sx * low_x, yb, low - l2])
    return out


def dbb_axis(p, side):
    """Weltrichtung der Hantelachse in der Hand (Zeigefinger → kleiner Finger)."""
    from lib import _matrix, _mul, _skeleton
    sk = _skeleton()['hand' + side]
    R = _mul(_matrix('hand' + side, p.get('hand' + side, 0.0)), [row[:3] for row in sk['m'][:3]])
    return [R[i][2] for i in range(3)]


def dbb_grip(p, side, want=(1.0, 0.0, 0.0), palm=(0.0, -1.0, 0.0)):
    """Unterarm drehen, bis die Hantelachse in Richtung want liegt (Vorzeichen egal) und die Handfläche nach palm
    zeigt; Obergriff quer: want x, Handfläche zu den Füßen (−y)."""
    S, W = joint(p, 'forearm' + side), joint(p, 'hand' + side)
    fd = [W[i] - S[i] for i in range(3)]
    sx = 1 if side == 'L' else -1

    def score(deg):
        q = CA['twist_arms'](p, deg, side)
        a = dbb_axis(q, side)
        n = [fd[1] * a[2] - fd[2] * a[1], fd[2] * a[0] - fd[0] * a[2], fd[0] * a[1] - fd[1] * a[0]]
        pal = [-sx * c for c in n]
        m = math.sqrt(sum(c * c for c in pal)) or 1.0
        return (1 - abs(sum(a[i] * want[i] for i in range(3)))) - 0.5 * sum(pal[i] * palm[i] for i in range(3)) / m
    best = min((score(d), d) for d in range(-180, 180, 6))[1]
    best = min((score(best + d / 2), best + d / 2) for d in range(-6, 7))[1]
    return CA['twist_arms'](p, best, side)



def hand_frame(p, side):
    """Griffachse (Spalte 0 der Handmatrix, Zeigefinger ↔ kleiner Finger) und Richtung der Handfläche (Gegenrichtung
    der Spalte 2; in Ruhe nach vorn) in Weltrichtung, wie haende.py die Hand sieht."""
    from lib import _matrix, _mul, _skeleton
    sk = _skeleton()['hand' + side]
    R = _mul(_matrix('hand' + side, p.get('hand' + side, 0.0)), [row[:3] for row in sk['m'][:3]])
    return [R[i][0] for i in range(3)], [-R[i][2] for i in range(3)]


def hand_grip(p, side, want, palm):
    """Unterarm drehen, bis die Griffachse in Richtung want liegt (Vorzeichen egal) und die Handfläche nach palm zeigt."""
    def score(deg):
        a, n = hand_frame(CA['twist_arms'](p, deg, side), side)
        return (1 - abs(sum(a[i] * want[i] for i in range(3)))) - 0.5 * sum(n[i] * palm[i] for i in range(3))
    best = min((score(d), d) for d in range(-180, 180, 6))[1]
    best = min((score(best + d / 2), best + d / 2) for d in range(-6, 7))[1]
    return CA['twist_arms'](p, best, side)

def dbb_hand(ends, sd, e):
    """Griffmitte auf der Bahn, e = 0 oben … 1 unten: nach außen unten, y wandert früh (wie die J-Bahn)."""
    t, b, _ = ends[sd]
    return [t[0] + (b[0] - t[0]) * e, t[1] + (b[1] - t[1]) * e ** 0.6, t[2] + (b[2] - t[2]) * e]


def dbb_arms(p, ends, e, sides='LR'):
    """Arme zu den Griffmitten, Ellbogen zur Lage unten, Hanteln quer im Obergriff."""
    for sd in sides:
        S = joint(p, 'upperarm' + sd)
        E = ends[sd][2]
        p = CA['arm_exact'](p, sd, dbb_hand(ends, sd, e), [E[i] - S[i] for i in range(3)])
        p = dbb_grip(p, sd)
    return p


def dbb_props(p):
    """Flachbank (Kopfende 25 cm hinter dem Kopf) und zwei 22-kg-Kurzhanteln in den Händen."""
    head = joint(p, 'head')
    out = G.flachbank(0.0, round(head[1] + 0.25 - 0.61, 4), oben=BP_BENCH)
    for sd in 'LR':
        out += CA['db_in_hand'](sd, total=DBB_LEN, head=DBB_HEAD, r_head=DBB_RHEAD)
    return out


_DBB_P = bp_body()
DBB_ENDS = dbb_ends(_DBB_P)


def dbb_pose(e):
    e = round(e, 4)
    return dbb_arms(_DBB_P, DBB_ENDS, e)


_DBB, _DBB_KEYS = _updown(dbb_pose, 34, 5, 24)
_DBB['P'] = dbb_pose(0.0)
_DBB_KEYS = _DBB_KEYS + [('P', 9)]
mv('ex-db-bench', _DBB,
   ('Rückenlage auf der Flachbank (44 cm), Füße flach, Knie 90°; Gesäß, Schulterblätter und Hinterkopf auf der Bank; '
    'zwei 22-kg-Kurzhanteln im Obergriff über den Schultern, Arme gestreckt, Hantelachsen quer in einer Linie, innere '
    'Köpfe 10 cm auseinander.',
    {'O': 'Senken im Bogen nach außen unten neben die Brust (70 cm, Griffmitten 60 cm auseinander), Ellbogen '
          '45–60° abgespreizt, Unterarme senkrecht.',
     'O2': 'Unten kurz halten, Dehnung in der Brust.',
     'D44': 'Drücken im Bogen nach oben innen, bis die Arme gestreckt sind.'},
    'Gesäß, Füße.',
    'Hanteln schlagen oben zusammen; Ellbogen 90°.'),
   seq_of(_DBB_KEYS),
   {'cam': [-2.0, -1.9, 1.5], 'target': [0.0, 0.30, 0.75], 'lens': 32},
   props=dbb_props(_DBB_P))


# ---------- #2941 Negativ-Bankdrücken mit der Langhantel (Vorlage dcl_*) ----------
# Hantelbank in Negativstellung (−15°, Kopf tiefer, Drehpunkt wie beim Negativ-Fliegen #1977), Unterschenkel hinter den
# Fußrollen eingehakt (Knie 90°); Schultergelenke 39 cm. Oben Arme gestreckt senkrecht über den Schultergelenken
# (bp_level_top, beide Ellbogen gestreckt). Unten liegt die Stange auf der unteren Brust: dort, wo die Unterarme
# senkrecht stehen (bp_bottom_y) und die Stange 14 cm vor der Schulter-Hüft-Linie liegt (wie beim Flachbankdrücken).
# Die Brustlinie fällt zum Kopf hin ab, die Bahn läuft deshalb schräg (J-Form) Richtung Füße.
DCL_DEG = -15.0
DCL_PIVOT = (0.05, 0.44)
DCL_CHEST = 0.142
DCL_GX = 0.31


def dcl_body():
    return CX['lying'](DCL_DEG, DCL_PIVOT, feet='hook')


def dcl_axes(p):
    """Schultermitte S, Rumpfachse u (Hüfte → Schulter) und Brustnormale n (nach oben) der Rückenlage."""
    S = bp_shoulders(p)
    H = [(joint(p, 'thighL')[i] + joint(p, 'thighR')[i]) / 2 for i in range(3)]
    u = [S[i] - H[i] for i in range(3)]
    m = math.sqrt(sum(c * c for c in u))
    u = [c / m for c in u]
    n = [0.0, -u[2], u[1]]
    return S, u, (n if n[2] > 0 else [-c for c in n])


def dcl_low(p, gx, chest=DCL_CHEST):
    """Stangenhöhe unten: Unterarme senkrecht (bp_bottom_y) und Stange chest vor der Schulter-Hüft-Linie."""
    S, u, n = dcl_axes(p)
    lo, hi = 0.30, 0.90
    for _ in range(40):
        z = (lo + hi) / 2
        y = bp_bottom_y(p, gx, z)
        lo, hi = (lo, z) if (y - S[1]) * n[1] + (z - S[2]) * n[2] > chest else (z, hi)
    return z


def dcl_rolle(p):
    a = joint(p, 'footR')
    return (a[1] - 0.075, a[2] + 0.07)


_DCL_P = dcl_body()
DCL_LOW = dcl_low(_DCL_P, DCL_GX)
DCL_YB = bp_bottom_y(_DCL_P, DCL_GX, DCL_LOW)
DCL_TOP = bp_level_top(_DCL_P, DCL_GX)


def dcl_pose(e):
    e = round(e, 4)
    bar = bp_bar_level(_DCL_P, DCL_GX, e, low=DCL_LOW, yb=DCL_YB)
    return bp_arms(_DCL_P, bar, DCL_GX, DCL_YB, low=DCL_LOW)


def dcl_props(p, top, low, plate):
    """Hantelbank −15° mit Fußrollen im Rack: J-Haken 8 cm unter der Stange oben, Sicherheitsablagen 8 cm unter der
    Stange unten."""
    return (G.rack(0.0, round(top[1] + 0.12, 4), haken=round(top[2] - 0.08, 3), ablage=round(low - 0.08, 3))
            + G.hantelbank(DCL_DEG, 0.0, DCL_PIVOT, rollen=dcl_rolle(p)) + G.langhantel('BB', scheibe=plate))


_DCL, _DCL_KEYS = _updown(dcl_pose, 34, 5, 24)
_DCL['P'] = dcl_pose(0.0)
_DCL_KEYS = _DCL_KEYS + [('P', 9)]
mv('ex-decline-barbell-bench-press', _DCL,
   ('Rückenlage auf der Hantelbank in Negativstellung (−15°, Kopf tiefer) im Rack, Unterschenkel hinter den Fußrollen '
    'eingehakt (Knie 90°); Obergriff 62 cm, Stange 50 kg ausgehoben über den Schultergelenken, Arme gestreckt.',
    {'O': 'Senken: Stange schräg zur unteren Brust (60 cm), Ellbogen abgespreizt, Unterarme senkrecht.',
     'O2': 'Kurzer Kontakt ohne Abfedern.',
     'D44': 'Drücken: Stange schräg zurück über die Schultergelenke, Arme gestreckt.'},
    'Beine eingehakt, Gesäß auf der Bank.',
    'Gesäß hebt.'),
   seq_of(_DCL_KEYS),
   {'cam': [-2.0, -1.6, 1.5], 'target': [0.0, 0.25, 0.65], 'lens': 30},
   props=dcl_props(_DCL_P, DCL_TOP, DCL_LOW, (0.225, 0.045, '#2A2E37')))


# ---------- #2942 Negativ-Bankdrücken mit Kurzhanteln ----------
# Hantelbank in Negativstellung −15° wie ex-decline-dumbbell-flyes (#1981), Beine hinter den Fußrollen eingehakt; zwei
# 22-kg-Kurzhanteln im Obergriff wie #2940 (dbb_*). Oben Arme gestreckt über den Schultergelenken (100 cm), unten
# Griffmitten 60 cm auseinander neben der unteren Brust auf 58 cm, Unterarme senkrecht; Bahn im Bogen nach außen unten,
# 23 cm zu den Füßen.
DCD_PIVOT = (0.05, 0.44)
DCD_LOW = 0.58


def dcd_body():
    return CX['lying'](-15, DCD_PIVOT, feet='hook')


_DCD_P = dcd_body()
DCD_ENDS = dbb_ends(_DCD_P, low=DCD_LOW)


def dcd_pose(e):
    e = round(e, 4)
    return dbb_arms(_DCD_P, DCD_ENDS, e)


def dcd_props(p):
    a = joint(p, 'footR')
    out = G.hantelbank(-15, 0.0, DCD_PIVOT, rollen=(round(a[1] - 0.075, 4), round(a[2] + 0.07, 4)))
    for sd in 'LR':
        out += CA['db_in_hand'](sd, total=DBB_LEN, head=DBB_HEAD, r_head=DBB_RHEAD)
    return out


_DCD, _DCD_KEYS = _updown(dcd_pose, 34, 5, 24)
_DCD['P'] = dcd_pose(0.0)
_DCD_KEYS = _DCD_KEYS + [('P', 9)]
mv('ex-decline-dumbbell-bench-press', _DCD,
   ('Rückenlage auf der Hantelbank in Negativstellung (−15°, Kopf tiefer), Unterschenkel hinter den Fußrollen '
    'eingehakt; zwei 22-kg-Kurzhanteln im Obergriff über den Schultern, Arme gestreckt (100 cm), Hantelachsen quer.',
    {'O': 'Senken im Bogen nach außen unten neben die untere Brust (58 cm, Griffmitten 60 cm auseinander), Ellbogen '
          '45° abgespreizt, Unterarme senkrecht.',
     'O2': 'Unten kurz halten.',
     'D44': 'Drücken im Bogen nach oben innen, bis die Arme gestreckt sind.'},
    'Beine eingehakt.',
    'Gesäß hebt.'),
   seq_of(_DCD_KEYS),
   {'cam': [-2.0, -0.6, 1.25], 'target': [0.0, 0.30, 0.62], 'lens': 40},
   props=dcd_props(_DCD_P))


# ---------- #2943 Negativ-Liegestütz ----------
# Fußspitzen auf der Flachbank (44 cm), Sprunggelenke 54 cm; Körper als Brett um die Sprunggelenke (anti_extension.pike
# mit erhöhten Sprunggelenken), Hände flach am Boden 60 cm auseinander (Handmitten), Handgelenke unter den
# Schultergelenken. Oben gestreckte Arme bei 2,5° (Schultergelenke 57 cm, Körper fast waagrecht), unten −8,6°
# (Schultergelenke 31 cm, Brust 8 cm über dem Boden wie beim Liegestütz #2936, Ellbogen 115°).
DPU_ANK = 0.54
DPU_FOOT = [0.0, -math.sqrt(0.173 ** 2 - 0.053 ** 2), -0.053]
DPU_HX, DPU_HY = 0.30, 1.40
DPU_TOP, DPU_LOW = 2.538, -8.599


def dpu_pose(a):
    import ablauf_anti_extension as A
    from ablauf_carry import palm
    p = A.pike(a, 0, head=90 - a + 12, ank=DPU_ANK, foot=DPU_FOOT)
    for sd, sx in (('L', 1), ('R', -1)):
        p = palm(p, sd, sx * DPU_HX, DPU_HY, up=0.0)
    return p


def _dpu(e):
    return dpu_pose(DPU_TOP + (DPU_LOW - DPU_TOP) * round(e, 4))


_DPU, _DPU_KEYS = _updown(_dpu, 29, 5, 19)
_DPU['P'] = _dpu(0.0)
_DPU_KEYS = _DPU_KEYS + [('P', 5)]
mv('ex-decline-push-up', _DPU,
   ('Fußspitzen auf der Flachbank (44 cm), Körper gerade, fast waagrecht; Hände flach am Boden 60 cm auseinander unter '
    'den Schultern, Finger nach vorn, Arme gestreckt (Schultergelenke 57 cm).',
    {'O': 'Senken als Brett, Ellbogen 45° nach hinten außen, bis die Brust 8 cm über dem Boden ist (Schultergelenke 31 cm).',
     'O2': 'Unten kurz halten.',
     'D38': 'Drücken bis zur Streckung.',
     'P': 'Oben kurz halten.'},
    'Körperlinie, Füße, Kopf in Verlängerung.',
    'Hüfte hängt durch oder geht hoch; Ellbogen 90° seitlich.'),
   seq_of(_DPU_KEYS),
   {'cam': [-2.6, -0.9, 0.55], 'target': [0.0, -0.70, 0.35], 'lens': 32},
   props=G.flachbank(0.0, 0.41))


# ---------- #2944 Negativ-Bankdrücken an der Multipresse ----------
# Wie #2941 (dcl_*: Hantelbank −15°, Beine eingehakt, Obergriff 62 cm), aber die Führung hält die Stange senkrecht: Bahn
# über der unteren Brust, dort wo die Stange unten mit senkrechten Unterarmen aufliegt (DCL_YB, DCL_LOW). Oben so hoch,
# wie beide Arme gestreckt reichen (Stangenmitte etwas nach links wie bp_level_top).
def dsm_top():
    lo, hi = -0.03, 0.03
    for _ in range(30):
        dx = (lo + hi) / 2
        d = bp_reach(_DCL_P, 'L', dx + DCL_GX, DCL_YB) - bp_reach(_DCL_P, 'R', dx - DCL_GX, DCL_YB)
        lo, hi = (dx, hi) if d > 0 else (lo, dx)
    return [dx, DCL_YB, min(bp_reach(_DCL_P, 'L', dx + DCL_GX, DCL_YB), bp_reach(_DCL_P, 'R', dx - DCL_GX, DCL_YB))]


DSM_TOP = dsm_top()


def dsm_pose(e):
    e = round(e, 4)
    bar = [DSM_TOP[0] * (1 - e), DCL_YB, DSM_TOP[2] + (DCL_LOW - DSM_TOP[2]) * e]
    return bp_arms(_DCL_P, bar, DCL_GX, DCL_YB, low=DCL_LOW)


_DSM, _DSM_KEYS = _updown(dsm_pose, 34, 5, 24)
_DSM['P'] = dsm_pose(0.0)
_DSM_KEYS = _DSM_KEYS + [('P', 9)]
mv('ex-decline-smith-press', _DSM,
   ('Hantelbank in Negativstellung (−15°, Kopf tiefer) in der Multipresse, Unterschenkel hinter den Fußrollen '
    'eingehakt (Knie 90°); Obergriff 62 cm, Stange aus den Haken gedreht über der unteren Brust, Arme gestreckt.',
    {'O': 'Senken: Stange senkrecht in der Führung auf die untere Brust, Ellbogen abgespreizt, Unterarme senkrecht.',
     'O2': 'Kurzer Kontakt.',
     'D44': 'Drücken: senkrecht nach oben, bis die Arme gestreckt sind.'},
    'Beine eingehakt, Gesäß auf der Bank.',
    'Gesäß hebt.'),
   seq_of(_DSM_KEYS),
   {'cam': [-2.4, -1.3, 1.4], 'target': [0.0, 0.15, 0.65], 'lens': 30},
   props=G.multipresse(round(DCL_YB, 4), 'BB', scheiben=1)
   + G.hantelbank(DCL_DEG, 0.0, DCL_PIVOT, rollen=dcl_rolle(_DCL_P)))


# ---------- #2945 Defizit-Liegestütze ----------
# Zwei Blöcke 15 cm hoch (22 × 30 cm), Handmitten 70 cm auseinander; Hände flach auf den Blöcken (dp_pose mit
# angehobenen Händen), Brett von den Fußballen. Oben gestreckte Arme bei 27,9° (Schultergelenke 71 cm); unten wie
# #2936 bei 10° (Schultergelenke 31 cm, Brust 8 cm über dem Boden zwischen den Blöcken, 7 cm unter Blockhöhe),
# Ellbogen 121°.
DFP_HX, DFP_UP = 0.35, 0.15
DFP_TOP, DFP_LOW = 27.9, 10.0


def dfp_pose(e):
    return JP['dp_pose'](DFP_TOP + (DFP_LOW - DFP_TOP) * round(e, 4), DFP_HX, DFP_UP)


def dfp_blocks():
    y = JP['DP_HY']
    return [{'t': 'box', 'loc': [sx * DFP_HX, -y + 0.02, DFP_UP / 2], 'scale': [0.11, 0.15, DFP_UP / 2],
             'color': '#2A2E37'} for sx in (1, -1)]


_DFP, _DFP_KEYS = _updown(dfp_pose, 29, 5, 19)
_DFP['P'] = dfp_pose(0.0)
_DFP_KEYS = _DFP_KEYS + [('P', 5)]
mv('ex-deficit-push-ups', _DFP,
   ('Zwei Blöcke 15 cm; Liegestütz mit den Händen flach auf den Blöcken, Handmitten 70 cm auseinander, Arme gestreckt; '
    'auf den Fußballen, Körper gerade (Schultergelenke 71 cm).',
    {'O': 'Senken als Brett, bis die Brust zwischen den Blöcken 8 cm über dem Boden ist (unter Blockhöhe).',
     'O2': 'Unten kurz halten.',
     'D38': 'Drücken bis zur Streckung.',
     'P': 'Oben kurz halten.'},
    'Körperlinie, Füße, Kopf in Verlängerung.',
    'Hüfte hängt durch oder geht hoch; Ellbogen 90° seitlich; halber Weg.'),
   seq_of(_DFP_KEYS),
   {'cam': [-2.6, -0.9, 0.55], 'target': [0.0, -0.70, 0.30], 'lens': 32},
   props=dfp_blocks())


# ---------- #2946 Diamant-Liegestütze ----------
# Brett von den Fußballen (anti_extension.pike); Hände flach unter dem oberen Brustbein, Finger 45° nach vorn innen,
# Zeigefinger und Daumen berühren sich (Handgelenke 8,5 cm neben der Mitte, 7 cm fußwärts der Schultergelenke im
# Stütz). Ellbogen nah am Körper nach hinten. Oben gestreckte Arme bei 20,74° Beinwinkel (Schultergelenke 55 cm),
# unten 10° (Schultergelenke 31 cm, Brust 8 cm über dem Boden wie #2936, Ellbogen 90°).
DMP_WX, DMP_WY = 0.085, -1.07
DMP_TOP, DMP_LOW = 20.74, 10.0


def dmp_pose(a):
    import ablauf_anti_extension as A
    from ablauf_lib import hand_to
    p = A.pike(a, 0, head=90 - a + 12)
    for sd, sx in (('L', 1), ('R', -1)):
        p = hand_to(p, sd, [sx * DMP_WX, DMP_WY, 0.05], [sx * 0.05, 1.0, 0.3], hand=[-sx * 0.70, -0.70, -0.02])
    return p


def _dmp(e):
    return dmp_pose(DMP_TOP + (DMP_LOW - DMP_TOP) * round(e, 4))


_DMP, _DMP_KEYS = _updown(_dmp, 29, 5, 19)
_DMP['P'] = _dmp(0.0)
_DMP_KEYS = _DMP_KEYS + [('P', 5)]
mv('ex-diamond-push-ups', _DMP,
   ('Liegestütz auf den Fußballen, Körper gerade; Hände flach unter dem oberen Brustbein, Finger schräg nach innen, '
    'Zeigefinger und Daumen bilden eine Raute; Arme gestreckt (Schultergelenke 55 cm).',
    {'O': 'Senken als Brett, Ellbogen nah am Körper nach hinten, bis die Brust 8 cm über den Händen ist '
          '(Schultergelenke 31 cm).',
     'O2': 'Unten kurz halten.',
     'D38': 'Drücken bis zur Streckung.',
     'P': 'Oben kurz halten.'},
    'Körperlinie, Füße, Kopf in Verlängerung.',
    'Hüfte hängt durch oder geht hoch; Ellbogen 90° seitlich.'),
   seq_of(_DMP_KEYS),
   {'cam': [-2.4, -1.4, 0.55], 'target': [0.0, -0.75, 0.30], 'lens': 32})


# ---------- #2947 Diamant-Liegestütz ----------
# Dieselbe Übung wie #2946: Bewegung dmp_* unverändert übernommen.
mv('ex-diamond-pushup', _DMP,
   ('Liegestütz auf den Fußballen, Körper gerade; Hände flach unter dem oberen Brustbein, Finger schräg nach innen, '
    'Zeigefinger und Daumen bilden eine Raute; Arme gestreckt (Schultergelenke 55 cm).',
    {'O': 'Senken als Brett, Ellbogen streifen die Rippen nach hinten, bis die Brust 8 cm über den Händen ist '
          '(Schultergelenke 31 cm).',
     'O2': 'Unten kurz halten.',
     'D38': 'Drücken bis zur Streckung.',
     'P': 'Oben kurz halten.'},
    'Körperlinie, Füße, Kopf in Verlängerung.',
    'Hüfte hängt durch oder geht hoch; Ellbogen 90° seitlich.'),
   seq_of(_DMP_KEYS),
   {'cam': [-2.4, -1.4, 0.55], 'target': [0.0, -0.75, 0.30], 'lens': 32})


# ---------- #2948 Dip-Maschine sitzend (geraete.dip_maschine_sitzend, #1914) ----------
# Sitz 40 cm, Lehne 5° zurück, Schultergelenke 100 cm. Neutralgriffe 25 cm neben der Mitte. Oben (Anfang) Oberarm 20°
# unter der Waagerechten nach hinten, Ellbogen 90°, Unterarm nach vorn unten: Griffe neben der Taille, 18 cm hinter den
# Schultergelenken. Unten Arme gestreckt, 5° vor der Senkrechten: Griffe neben dem Sitz. Beide Griffe laufen auf einem
# Kreisbogen (Hebel 50 cm) um die Drehachse hinten unten.
DPM_SEAT, DPM_LEAN = 0.40, -5.0
DPM_GX, DPM_R, DPM_LX = 0.25, 0.50, 0.33


def dpm_body():
    return CX['seated_upright'](DPM_SEAT, 0.12, DPM_LEAN)


def dpm_ends():
    p = dpm_body()
    S = joint(p, 'upperarmR')
    L = CA['_arm_len']('R') - 1e-4
    dx = DPM_GX - abs(S[0])
    dy = -L * math.sin(math.radians(5.0))
    E = [S[1] + dy, S[2] - math.sqrt(L * L - dx * dx - dy * dy)]
    al = math.radians(20.0)
    U, F = 0.30, 0.31
    el = [S[1] + U * math.cos(al), S[2] - U * math.sin(al)]
    B = [el[0] - F * math.sin(al), el[1] - F * math.cos(al)]
    return B, E


DPM_B, DPM_E = dpm_ends()


def dpm_pivot():
    (by, bz), (ey, ez) = DPM_B, DPM_E
    my, mz = (by + ey) / 2, (bz + ez) / 2
    c = math.hypot(by - ey, bz - ez) / 2
    d = math.sqrt(DPM_R ** 2 - c * c)
    ny, nz = (bz - ez) / (2 * c), -(by - ey) / (2 * c)       # senkrecht zur Sehne
    if ny < 0:
        ny, nz = -ny, -nz                                   # nach hinten (unten)
    return [my + d * ny, mz + d * nz]


DPM_P = dpm_pivot()


def dpm_grip(e):
    py, pz = DPM_P
    a0 = math.atan2(DPM_B[1] - pz, DPM_B[0] - py)
    a1 = math.atan2(DPM_E[1] - pz, DPM_E[0] - py)
    a = a0 + (a1 - a0) * e
    return [py + DPM_R * math.cos(a), pz + DPM_R * math.sin(a)], a


def dpm_pose(e):
    e = round(e, 4)
    p = dpm_body()
    (gy, gz), a = dpm_grip(e)
    am = (math.atan2(DPM_B[1] - DPM_P[1], DPM_B[0] - DPM_P[0]) + math.atan2(DPM_E[1] - DPM_P[1], DPM_E[0] - DPM_P[0])) / 2
    t = a - am                                              # Griff dreht mit dem Hebel; in der Mitte waagerecht
    hd = [-math.cos(t), -math.sin(t)]                       # Griffrichtung nach vorn (−y)
    pts = {}
    for sd, sx in (('L', 1), ('R', -1)):
        g = [sx * DPM_GX, gy, gz]
        pole = [sx * 0.3, 1.0, 0.2 - 0.6 * e]
        p = CA['arm_exact'](p, sd, g, pole)
        for k, f in (('a', 0.07), ('b', -0.07)):
            pts.update({'G%s%sx' % (sd, k): g[0], 'G%s%sy' % (sd, k): gy + f * hd[0], 'G%s%sz' % (sd, k): gz + f * hd[1]})
        pts.update({'G%scx' % sd: sx * DPM_LX, 'G%scy' % sd: gy - 0.07 * hd[0], 'G%scz' % sd: gz - 0.07 * hd[1]})
    pts.update({'STKx': 0.0, 'STKy': dpm_stack_y(), 'STKz': 0.08 + 14 * 0.026 + 0.20 * e})
    return dict(p, **pts)


def dpm_back():
    H, S, u, n = HP['trunk_axes'](dpm_body())
    m = [H[i] + 0.28 * u[i] - 0.14 * n[i] for i in range(3)]
    return m[1], m[2]


def dpm_stack_y():
    ly, _ = dpm_back()
    return ly + 0.03 * math.cos(math.radians(5.0)) + 0.32 + 0.16


_DPM, _DPM_KEYS = _updown(dpm_pose, 24, 7, 41)
mv('ex-dip-machine', _DPM,
   ('Dip-Maschine sitzend, 6 Platten (30 kg): Sitz 40 cm, Füße flach, Rücken an der Lehne; Neutralgriffe neben der '
    'Taille, Ellbogen 90° nach hinten, Oberarm leicht unter der Waagerechten.',
    {'O': 'Drücken: Griffe auf dem Bogen nach unten, bis die Arme gestreckt neben dem Sitz sind.',
     'O2': 'Unten kurz halten.',
     'D39': 'Zurück, bis die Ellbogen 90° gebeugt sind; Stapel setzt nicht ab.'},
    'Rumpf an der Lehne.',
    'Rumpf beugt sich vor.'),
   seq_of(_DPM_KEYS),
   {'cam': [-2.6, -0.6, 1.00], 'target': [0.0, 0.05, 0.75], 'lens': 32},
   props=G.dip_maschine_sitzend(0.0, DPM_SEAT, dpm_back(), 5.0,
                                {'L': [DPM_LX, round(DPM_P[0], 4), round(DPM_P[1], 4)],
                                 'R': [-DPM_LX, round(DPM_P[0], 4), round(DPM_P[1], 4)]}))


# ---------- #2949 Dips zwischen zwei Bänken ----------
# Wie #2921 (Hände auf der Kante der hinteren Flachbank, Finger nach vorn), die Fersen liegen aber auf einer zweiten
# Flachbank (44 cm) 95 cm vor der Kante, Beine gestreckt. Die Hüfte läuft auf einem Kreis um die Sprunggelenke
# (52,5 cm hoch); bei fast waagrechten Beinen sinkt sie beinahe senkrecht. Höhe der Hüftgelenke oben (Arme gerade
# gestreckt) und unten (Ellbogen 90°) per Bisektion: 49 → 22 cm, 10 → 16 cm vor der Kante; Schultergelenke 100 → 73 cm.
DTB_AY, DTB_AZ = -0.95, 0.525
DTB_HZ = (0.4939, 0.2227)
DTB_LEAN = (-5.0, 5.0)


def dtb_pose(e):
    from ablauf_lib import body, ankle_to, hand_to
    e = round(e, 4)
    hz = DTB_HZ[0] + (DTB_HZ[1] - DTB_HZ[0]) * e
    hy = DTB_AY + math.sqrt(BDB_LEG ** 2 - (hz - DTB_AZ) ** 2)
    p = body((0.0, hy, hz), DTB_LEAN[0] + (DTB_LEAN[1] - DTB_LEAN[0]) * e)
    for sd, sx in (('L', 1), ('R', -1)):
        p = ankle_to(p, sd, [sx * 0.10, DTB_AY, DTB_AZ], (0.0, -1, 0.3))
        p = hand_to(p, sd, [sx * BDB_HAND[0], BDB_HAND[1], BDB_HAND[2]], [sx * 0.15, 1.0, 0.2],
                    hand=[0.0, -1.0, -0.02])
    return p


def dtb_poses():
    P, K = _updown(dtb_pose, 34, 5, 24)
    P['P'] = dtb_pose(0.0)
    return P, K + [('P', 9)]


_DTB, _DTB_KEYS = dtb_poses()
mv('ex-dips-between-two-benches', _DTB,
   ('Zwei Flachbänke (44 cm) quer, 95 cm Abstand; Rücken zur hinteren Bank, Hände hinter der Hüfte auf deren Kante, '
    'Finger nach vorn, Arme gestreckt; Beine gestreckt, Fersen auf der vorderen Bank; Hüftgelenke 49 cm, 10 cm vor der '
    'Kante; Schultergelenke 100 cm.',
    {'O': 'Unten: Ellbogen 90° gerade nach hinten, Hüftgelenke 22 cm dicht vor der Bankkante, Schultergelenke 73 cm.',
     'O2': 'Kurz halten.',
     'D44': 'Hochdrücken, bis die Arme gestreckt sind.'},
    'Beine gestreckt, Fersen.',
    'Ellbogen nach außen; Gesäß weit vor der Bank.'),
   seq_of(_DTB_KEYS),
   {'cam': [-2.6, -0.45, 0.80], 'target': [0.0, -0.40, 0.50], 'lens': 30},
   props=G.flachbank(0.0, 0.145, laengs='x') + G.flachbank(0.0, DTB_AY, laengs='x'))


# ---------- #2950 Dips (Brustvariante), Vorlage dip_* für Barren-Dips ----------
# Stütz am Dip-Barren (Holme 125 cm, Neutralgriff, Griffmitten bei x ±gx, y = 0). Oben stehen die Schultergelenke mit
# gestreckten Armen über den Händen. Unten sind die Oberarme waagrecht nach hinten, Ellbogen 90°, Unterarme senkrecht
# über den Händen: die Ellbogen stehen dann um gx − 17 cm seitlich (Abspreizung asin((gx − 0,17) / Oberarm)), die
# Schultergelenke um den Oberarm vor den Händen und Unterarm über dem Griff. Zwischen beiden Lagen wandern die Schultern
# geradlinig; der Oberkörper neigt sich von lean[0] auf lean[1] vor.
DIP_Z = 1.25
DIP_GZ = DIP_Z - 0.0225                       # Griffmitte = Holmachse


def dip_ends(gx):
    """Mitte der Schultergelenke oben und unten, dazu die Abspreizung der Oberarme unten (Grad)."""
    ua, fa = _adm_len()
    dx = gx - 0.17
    top = [0.0, 0.0, DIP_GZ + math.sqrt((ua + fa) ** 2 - dx * dx)]
    low = [0.0, -math.sqrt(ua * ua - dx * dx), DIP_GZ + fa]
    return top, low, math.degrees(math.asin(dx / ua))


def dip_pose(e, gx, lean=(10.0, 30.0), legs='straight'):
    """e = 0 oben, 1 unten. legs 'straight': Beine gestreckt in der Rumpflinie nach hinten unten; 'crossed': Knie 90°,
    Oberschenkel senkrecht, Unterschenkel nach hinten, Füße übereinander (rechter auf dem linken)."""
    from ablauf_lib import body
    from lib import point
    e = round(e, 4)
    ln = lean[0] + (lean[1] - lean[0]) * e
    top, low, _ = dip_ends(gx)
    T = [top[i] + (low[i] - top[i]) * e for i in range(3)]
    p = body((0.0, 0.0, 1.0), ln)
    S = [(joint(p, 'upperarmL')[i] + joint(p, 'upperarmR')[i]) / 2 for i in range(3)]
    p = dict(p, dx=p['dx'] + T[0] - S[0], dy=p['dy'] + T[1] - S[1], dz=p['dz'] + T[2] - S[2])
    a = math.radians(ln - 8.0)
    for sd, sx in (('L', 1), ('R', -1)):
        if legs == 'straight':
            d = [sx * -0.03, math.sin(a), -math.cos(a)]
            p['thigh' + sd] = point('thigh' + sd, d)
            p['shin' + sd] = point('shin' + sd, d)
            p['foot' + sd] = point('foot' + sd, [0.0, math.sin(a) + 0.4, -math.cos(a) + 0.3])
        else:
            p['thigh' + sd] = point('thigh' + sd, [sx * -0.06, 0.15, -1.0])
            p['shin' + sd] = point('shin' + sd, [sx * -0.10, 1.0, 0.04 if sd == 'R' else -0.04])
            p['foot' + sd] = point('foot' + sd, [0.0, 0.35, -1.0])
    for sd, sx in (('L', 1), ('R', -1)):
        p = CA['arm_exact'](p, sd, [sx * gx, 0.0, DIP_GZ], [sx * 0.6, 1.0, 0.1])
    return p


def dip_poses(gx, lean=(10.0, 30.0), legs='straight'):
    """Senken 1,4 s, unten 0,2 s, Drücken 1,0 s, oben 0,4 s (72 Bilder)."""
    P, K = _updown(lambda e: dip_pose(e, gx, lean, legs), 34, 5, 24)
    P['P'] = dip_pose(0.0, gx, lean, legs)
    return P, K + [('P', 9)]


DIPC_GX = 0.30                                 # Holmmitten 60 cm
_DIPC, _DIPC_KEYS = dip_poses(DIPC_GX, (10.0, 30.0), 'straight')
mv('ex-dips-chest-version', _DIPC,
   ('Dip-Barren, Holme 125 cm hoch, Mitten 60 cm auseinander; Stütz mit gestreckten Armen, Neutralgriff, Schultern '
    'tief (Schultergelenke 182 cm über den Händen), Oberkörper 10° vor, Beine gestreckt nach hinten unten.',
    {'O': 'Unten: Oberarme waagrecht nach hinten, Ellbogen 90° und 26° seitlich, Unterarme senkrecht über den Händen; '
          'Schultergelenke 154 cm, 26 cm vor den Händen; Oberkörper 30° vor.',
     'O2': 'Kurz halten.',
     'D44': 'Hochdrücken bis zur Streckung, Schultern bleiben tief.',
     'P': 'Oben kurz halten.'},
    'Beine, Becken schwingt nicht.',
    'Schultern zu den Ohren; zu tief; Schwung aus den Beinen.'),
   seq_of(_DIPC_KEYS),
   {'cam': [-3.0, -1.2, 1.40], 'target': [0.0, 0.0, 1.10], 'lens': 34},
   props=G.dip_barren(DIPC_GX, 0.0))


# ---------- #2953 Kurzhantel-Bankdrücken im Neutralgriff ----------
# Wie #2940 (dbb_*), aber Hantelachsen längs (Handflächen zueinander) und die Ellbogen nah am Rumpf: unten Griffmitten
# 58 cm auseinander auf 70 cm, Unterarme senkrecht, Oberarme 30° vom Rumpf abgespreizt; oben jeder Arm gestreckt
# senkrecht über seinem Schultergelenk (Griffmitten 33 cm, Köpfe 19 cm auseinander).
DBN_TOP_X, DBN_LOW_X = 0.165, 0.29
DBN_ENDS = dbb_ends(_DBB_P, top_x=DBN_TOP_X, low_x=DBN_LOW_X)


def dbn_pose(e):
    e = round(e, 4)
    p = _DBB_P
    for sd, sx in (('L', 1), ('R', -1)):
        S = joint(p, 'upperarm' + sd)
        E = DBN_ENDS[sd][2]
        p = CA['arm_exact'](p, sd, dbb_hand(DBN_ENDS, sd, e), [E[i] - S[i] for i in range(3)])
        p = dbb_grip(p, sd, want=(0.0, 1.0, 0.0), palm=(-sx * 1.0, 0.0, 0.0))
    return p


_DBN, _DBN_KEYS = _updown(dbn_pose, 34, 5, 24)
_DBN['P'] = dbn_pose(0.0)
_DBN_KEYS = _DBN_KEYS + [('P', 9)]
mv('ex-dumbbell-bench-press-with-neutral-grip', _DBN,
   ('Rückenlage auf der Flachbank (44 cm), Füße flach, Knie 90°; zwei 22-kg-Kurzhanteln im Neutralgriff '
    '(Handflächen zueinander, Hantelachsen längs) senkrecht über den Schultern, Arme gestreckt.',
    {'O': 'Senken im Bogen nach außen unten neben die Brust (70 cm, Griffmitten 58 cm auseinander), Ellbogen 30° '
          'abgespreizt, nah am Rumpf, Unterarme senkrecht.',
     'O2': 'Unten kurz halten, Dehnung in der Brust.',
     'D44': 'Drücken im Bogen nach oben innen, bis die Arme gestreckt sind.'},
    'Gesäß, Füße.',
    'Hanteln schlagen oben zusammen; Ellbogen 90°.'),
   seq_of(_DBN_KEYS),
   {'cam': [-2.0, -1.9, 1.5], 'target': [0.0, 0.30, 0.75], 'lens': 32},
   props=dbb_props(_DBB_P))


# ---------- #2954 Enges Kurzhantel-Bankdrücken ----------
# Rückenlage wie #2940 (bp_body), zwei 22-kg-Kurzhanteln im Neutralgriff, Hantelachsen längs (zu den Füßen), die Köpfe
# aneinander. Der Unterarm lässt sich nur so weit drehen, dass die Achsen 5° gegeneinander stehen: Griffmitten deshalb
# 16,6 cm auseinander, so bleiben zwischen den Köpfen 0,3–3 cm (dbc_gap). Oben jeder Arm gestreckt (Mitte wie
# bp_level_top seitlich versetzt, die linke Hand reicht 2 cm höher), unten Hanteln auf der unteren Brust (Griffmitten 74 cm: Kopf Ø 13,6 cm
# auf der Brust), Ellbogen eng am Körper (20° abgespreizt, neben dem Rumpf), Unterarme schräg nach innen.
DBC_GX = 0.083
DBC_LOW = 0.74
DBC_ELBOW = (0.24, 0.25, 0.50)


def dbc_ends(p):
    t = bp_level_top(p, DBC_GX)
    out = {}
    for sd, sx in (('L', 1), ('R', -1)):
        top = [t[0] + sx * DBC_GX, t[1], bp_reach(p, sd, t[0] + sx * DBC_GX, t[1]) - 1e-4]
        out[sd] = (top, [sx * DBC_GX, BP_YB, DBC_LOW], [sx * DBC_ELBOW[0], DBC_ELBOW[1], DBC_ELBOW[2]])
    return out


_DBC_P = bp_body()
DBC_ENDS = dbc_ends(_DBC_P)


def dbc_hand(sd, e):
    t, b, _ = DBC_ENDS[sd]
    return [t[0] + (b[0] - t[0]) * e, t[1] + (b[1] - t[1]) * e ** 0.6, t[2] + (b[2] - t[2]) * e]


def dbc_pose(e):
    e = round(e, 4)
    p = _DBC_P
    for sd, sx in (('L', 1), ('R', -1)):
        S = joint(p, 'upperarm' + sd)
        E = DBC_ENDS[sd][2]
        p = CA['arm_exact'](p, sd, dbc_hand(sd, e), [E[i] - S[i] for i in range(3)])
        p = dbb_grip(p, sd, want=(0.0, 1.0, 0.0), palm=(-sx, 0.0, 0.0))
    return p


def dbc_gap(e):
    """Kleinster Abstand der Kopfmitten beider Hanteln minus zwei Kopfradien (Überschneidung bei < 0)."""
    p = dbc_pose(e)
    d = DBB_LEN / 2 - DBB_HEAD / 2
    heads = {}
    for sd in 'LR':
        g, a = dbc_hand(sd, e), dbb_axis(p, sd)
        heads[sd] = [[g[i] + s * d * a[i] for i in range(3)] for s in (1, -1)]
    return min(math.dist(a, b) for a in heads['L'] for b in heads['R']) - 2 * DBB_RHEAD


_DBC, _DBC_KEYS = _updown(dbc_pose, 34, 5, 24)
_DBC['P'] = dbc_pose(0.0)
_DBC_KEYS = _DBC_KEYS + [('P', 9)]
mv('ex-dumbbell-close-grip-bench-press', _DBC,
   ('Rückenlage auf der Flachbank (44 cm), Füße flach, Knie 90°; zwei 22-kg-Kurzhanteln im Neutralgriff über den '
    'Schultern, Arme gestreckt, Hantelachsen längs, Köpfe aneinander.',
    {'O': 'Senken auf die untere Brust (74 cm), Hanteln bleiben aneinander; Ellbogen eng am Körper (20°), Unterarme '
          'schräg nach innen.',
     'O2': 'Unten kurz halten.',
     'D44': 'Drücken im Bogen nach oben, bis die Arme gestreckt sind, ohne die Hanteln zu trennen.'},
    'Gesäß, Füße.',
    'Hanteln schlagen oben zusammen; Ellbogen 90°.'),
   seq_of(_DBC_KEYS),
   {'cam': [-2.6, 0.40, 1.0], 'target': [0.0, 0.40, 0.80], 'lens': 40},
   props=dbb_props(_DBC_P))


# ---------- #2951 Dips (Trizepsvariante) ----------
# Wie #2950 (dip_*), aber Holme 50 cm: die Ellbogen stehen unten nur 8 cm seitlich (streifen die Rippen), Oberkörper
# fast senkrecht (3° → 8° vor), Beine gestreckt unter dem Körper.
DPT_GX = 0.25
DPT_LEAN = (3.0, 8.0)


def dpt_pose(e):
    """dip_pose, Arme mit dem Pol nach hinten statt nach außen: Ellbogen unten 6 cm außerhalb der Schultergelenke, eng
    an den Rippen, Unterarme senkrecht über den Händen."""
    p = dip_pose(e, DPT_GX, DPT_LEAN, 'straight')
    for sd, sx in (('L', 1), ('R', -1)):
        p = CA['arm_exact'](p, sd, [sx * DPT_GX, 0.0, DIP_GZ], [sx * 0.2, 1.0, 0.1])
    return p


_DPT, _DPT_KEYS = _updown(dpt_pose, 34, 5, 24)
_DPT['P'] = dpt_pose(0.0)
_DPT_KEYS = _DPT_KEYS + [('P', 9)]
mv('ex-dips-triceps-version', _DPT,
   ('Dip-Barren, Holme 125 cm hoch, Mitten 50 cm auseinander; Stütz mit gestreckten Armen, Neutralgriff, Schultern '
    'tief, Oberkörper senkrecht, Beine gestreckt unter dem Körper.',
    {'O': 'Unten: Oberarme waagrecht nach hinten, Ellbogen 90° eng an den Rippen, Unterarme senkrecht über den Händen; '
          'Oberkörper fast senkrecht (8° vor).',
     'O2': 'Kurz halten.',
     'D44': 'Hochdrücken bis zur Streckung, Schultern bleiben tief.',
     'P': 'Oben kurz halten.'},
    'Beine, Becken schwingt nicht.',
    'Schultern zu den Ohren; zu tief; Schwung aus den Beinen.'),
   seq_of(_DPT_KEYS),
   {'cam': [-3.0, -0.6, 1.40], 'target': [0.0, 0.0, 1.10], 'lens': 34},
   props=G.dip_barren(DPT_GX, 0.0))


# ---------- #2952 Dips ----------
# Barren-Dips wie #2950 (dip_*), Holmmitten 50 cm, Knie 90° gebeugt, Füße hinten gekreuzt; Oberkörper oben 5°, unten
# 15° vorgeneigt.
DPX_GX = 0.25
DPX_LEAN = (5.0, 15.0)
_DPX, _DPX_KEYS = dip_poses(DPX_GX, DPX_LEAN, 'crossed')
mv('ex-dips', _DPX,
   ('Dip-Barren, Holme 125 cm hoch, Mitten 50 cm auseinander; Stütz mit gestreckten Armen, Neutralgriff, Schultern '
    'tief (Schultergelenke 183 cm über den Händen), Oberkörper 5° vor; Knie 90° gebeugt, Füße hinten gekreuzt.',
    {'O': 'Unten: Oberarme waagrecht nach hinten, Ellbogen 90°, Unterarme senkrecht über den Händen; Schultergelenke '
          '154 cm, 28 cm vor den Händen; Oberkörper 15° vor.',
     'O2': 'Kurz halten.',
     'D44': 'Hochdrücken bis zur Streckung, Schultern bleiben tief.',
     'P': 'Oben kurz halten.'},
    'Beine, Becken schwingt nicht.',
    'Schultern zu den Ohren; zu tief; Schwung aus den Beinen.'),
   seq_of(_DPX_KEYS),
   {'cam': [-3.0, -1.2, 1.40], 'target': [0.0, 0.05, 1.10], 'lens': 34},
   props=G.dip_barren(DPX_GX, 0.0))


# ---------- #2955 Floor Press mit Kurzhanteln ----------
# Rückenlage auf der Matte wie #2914 (afp_body, Schultergelenke 12 cm, Knie gebeugt); zwei 20-kg-Kurzhanteln im
# Obergriff, Achsen quer. Oben Arme gestreckt, Griffmitten so weit außen, dass die inneren Köpfe 5 cm Abstand halten
# (sonst stoßen die Hanteln über der Brustmitte zusammen). Unten liegt der Oberarm 45° vom Rumpf auf der Matte, der
# Unterarm steht senkrecht (Griff wie #2914 aus _afp_ends). Senken 1,4 s, Ruhe 0,4 s, Drücken 1,0 s, oben 0,2 s.
DFL_TOP_X = 0.025 + DBB_LEN / 2


def dfl_ends(p):
    out = {}
    for sd, sx in (('L', 1), ('R', -1)):
        S = joint(p, 'upperarm' + sd)
        L = CA['_arm_len'](sd) - 1e-4
        dx = DFL_TOP_X - abs(S[0])
        top = [sx * DFL_TOP_X, S[1], S[2] + math.sqrt(L * L - dx * dx)]
        _, low, E = _afp_ends(p, sd)
        out[sd] = (top, low, E)
    return out


_DFL_P = afp_body()
DFL_ENDS = dfl_ends(_DFL_P)


def dfl_pose(e):
    e = round(e, 4)
    p = _DFL_P
    for sd in 'LR':
        S = joint(p, 'upperarm' + sd)
        top, low, E = DFL_ENDS[sd]
        t = [top[i] + (low[i] - top[i]) * e for i in range(3)]
        pole = [E[i] - S[i] for i in range(3)]
        pole[2] -= 0.3 * (1 - e)
        p = CA['arm_exact'](p, sd, t, pole)
        p = dbb_grip(p, sd)
    return p


_DFL, _DFL_KEYS = _updown(dfl_pose, 34, 10, 24)
_DFL['P'] = dfl_pose(0.0)
_DFL_KEYS = _DFL_KEYS + [('P', 4)]
mv('ex-dumbbell-floor-press', _DFL,
   ('Rückenlage auf der Matte, Knie gebeugt, Füße flach; zwei 20-kg-Kurzhanteln im Obergriff, Achsen quer, Arme '
    'gestreckt über den Schultern, innere Köpfe 5 cm auseinander.',
    {'O': 'Senken, bis die Oberarme 45° vom Rumpf auf der Matte liegen; Unterarme senkrecht, Hanteln neben der Brust.',
     'O2': 'Oberarme ruhen kurz am Boden, keine Federung.',
     'D49': 'Drücken, bis die Arme gestreckt sind.'},
    'Füße, Rücken, Kopf.',
    'Ellbogen prallen auf.'),
   seq_of(_DFL_KEYS),
   {'cam': [-1.9, -1.5, 1.0], 'target': [0.0, 0.40, 0.25], 'lens': 35},
   props=[G.matte((0.0, 0.35), laengs='y')] + [b for sd in 'LR' for b in CA['db_in_hand'](sd, total=DBB_LEN, head=DBB_HEAD, r_head=0.065)])


# ---------- #2956 Hex Press mit Kurzhanteln ----------
# Rückenlage auf der Flachbank wie #2940 (bp_body), zwei 22-kg-Kurzhanteln im Neutralgriff längs (Achsen Richtung Füße),
# Köpfe fest aneinandergedrückt: Griffmitten so weit auseinander, dass sich die Köpfe (Ø 13,6 cm) über die ganze Bahn
# gerade nicht durchdringen (dhx_gap). Oben jeder Arm gestreckt (bp_reach), unten liegen die Köpfe auf der Brust;
# Ellbogen 30° abgespreizt (zielen 30 cm neben die Mitte), die Unterarme laufen deshalb schräg nach innen zu den Händen.
DHX_LOW = 0.74
DHX_EX = 0.30


def dhx_ends(p, gx, low=DHX_LOW):
    m = bp_shoulders(p)
    yb = BP_YB
    from lib import _blen
    out = {}
    for sd, sx in (('L', 1), ('R', -1)):
        top = [sx * gx, m[1], bp_reach(p, sd, sx * gx, m[1]) - 1e-4]
        l2 = _blen('forearm' + sd) + 0.45 * _blen('hand' + sd)
        out[sd] = (top, [sx * gx, yb, low], [sx * DHX_EX, yb, low - 0.6 * l2])
    return out


def dhx_arms(p, ends, e):
    for sd, sx in (('L', 1), ('R', -1)):
        S = joint(p, 'upperarm' + sd)
        E = ends[sd][2]
        p = CA['arm_exact'](p, sd, dbb_hand(ends, sd, e), [E[i] - S[i] for i in range(3)])
        p = dbb_grip(p, sd, want=(0.0, 1.0, 0.0), palm=(-sx, 0.0, 0.0))
    return p


def dhx_gap(p):
    """Kleinster Abstand der beiden Hantelachsen (je 39 cm, um die Griffmitte) minus Kopfdurchmesser."""
    from lib import fk
    f = fk(p, ROOT0)
    seg = {}
    for sd in 'LR':
        a = dbb_axis(p, sd)
        w, t = f['hand' + sd]
        c = [w[i] + 0.45 * (t[i] - w[i]) for i in range(3)]
        seg[sd] = [[c[i] + s * DBB_LEN / 2 * a[i] for i in range(3)] for s in (-1, 1)]
    best = 9.0
    for i in range(21):
        P = [seg['L'][0][k] + (seg['L'][1][k] - seg['L'][0][k]) * i / 20 for k in range(3)]
        for j in range(21):
            Q = [seg['R'][0][k] + (seg['R'][1][k] - seg['R'][0][k]) * j / 20 for k in range(3)]
            best = min(best, math.dist(P, Q))
    return best - 2 * DBB_RHEAD


_DHX_P = bp_body()


def dhx_pose(e):
    """Griffmitten je Bahnpunkt so weit auseinander, dass die Köpfe 3 mm Luft haben (aneinandergedrückt)."""
    e = round(e, 4)
    lo, hi = 0.065, 0.11
    for _ in range(9):
        gx = (lo + hi) / 2
        q = dhx_arms(_DHX_P, dhx_ends(_DHX_P, gx), e)
        lo, hi = (lo, gx) if dhx_gap(q) > 0.003 else (gx, hi)
    return dhx_arms(_DHX_P, dhx_ends(_DHX_P, hi), e)


_DHX, _DHX_KEYS = _updown(dhx_pose, 34, 5, 24)
_DHX['P'] = dhx_pose(0.0)
_DHX_KEYS = _DHX_KEYS + [('P', 9)]
mv('ex-dumbbell-hex-press', _DHX,
   ('Rückenlage auf der Flachbank (44 cm), Füße flach, Knie 90°; Gesäß, Schulterblätter und Hinterkopf auf der Bank; '
    'zwei 22-kg-Kurzhanteln im Neutralgriff über der Brust, Achsen Richtung Füße, Köpfe fest aneinandergedrückt, Arme '
    'gestreckt.',
    {'O': 'Senken: Hanteln aneinandergedrückt senkrecht auf die Brust (74 cm), Ellbogen 30° abgespreizt, Unterarme '
          'schräg nach innen.',
     'O2': 'Unten kurz halten, Dehnung in der Brust.',
     'D44': 'Drücken, Hanteln weiter aneinandergedrückt, bis die Arme gestreckt sind.'},
    'Gesäß, Füße.',
    'Hanteln schlagen oben zusammen; Ellbogen 90°.'),
   seq_of(_DHX_KEYS),
   {'cam': [-2.6, 0.35, 1.0], 'target': [0.0, 0.25, 0.80], 'lens': 35},
   props=dbb_props(_DHX_P))


# ---------- #2957 Liegestütz auf Kurzhanteln ----------
# Zwei Kurzhanteln mit sechseckigen Köpfen (Schlüsselweite 20 cm) längs am Boden (Achse in Körperrichtung), Griffmitten
# 10 cm hoch, 56 cm auseinander (die Brust passt unten zwischen die Köpfe), 6 cm fußwärts der Schultergelenke im
# Stütz. Brett von den Fußballen (anti_extension.pike), Neutralgriff. Oben gestreckte Arme bei 27,5° Beinwinkel
# (Schultergelenke 70 cm), unten 10° wie #2936 (Schultergelenke 31 cm, Brust 8 cm über dem Boden), Ellbogen 130°,
# Oberarme 45° vom Rumpf nach hinten außen.
DPU2_GX, DPU2_GY, DPU2_GZ = 0.28, -1.18, 0.10
DPU2_TOP, DPU2_LOW = 27.5, 10.0


def dpu2_pose(a):
    import ablauf_anti_extension as A
    p = A.pike(a, 0, head=90 - a + 12)
    for sd, sx in (('L', 1), ('R', -1)):
        p = CA['arm_exact'](p, sd, [sx * DPU2_GX, DPU2_GY, DPU2_GZ], [sx * 0.8, 0.7, 0.3])
    return p


def dpu2_dumbbells():
    """Zwei Kurzhanteln fest am Boden, Achse längs (y): Griff 13 cm, Köpfe sechseckig (drei um y gedrehte Quader)."""
    r = CGD_HEX / math.cos(math.radians(30))
    out = []
    for gx in (DPU2_GX, -DPU2_GX):
        out.append(G.rohr([gx, DPU2_GY - 0.068, DPU2_GZ], [gx, DPU2_GY + 0.068, DPU2_GZ], 0.016, '#8C93A0', 0.8))
        for sy in (1, -1):
            for i, rot in enumerate((0.0, 60.0, 120.0)):
                out.append({'t': 'box', 'loc': [gx, DPU2_GY + sy * 0.098, DPU2_GZ],
                            'scale': [r / 2, 0.03 - 0.0004 * i, CGD_HEX], 'roty': rot, 'color': '#1C1E22'})
    return out


def _dpu2(e):
    return dpu2_pose(DPU2_TOP + (DPU2_LOW - DPU2_TOP) * round(e, 4))


_DPU2, _DPU2_KEYS = _updown(_dpu2, 29, 5, 19)
_DPU2['P'] = _dpu2(0.0)
_DPU2_KEYS = _DPU2_KEYS + [('P', 5)]
mv('ex-dumbbell-push-up', _DPU2,
   ('Zwei Kurzhanteln mit sechseckigen Köpfen längs am Boden, Griffmitten 56 cm auseinander; Liegestütz auf den '
    'Fußballen, Körper gerade; Hände an den Griffen, Neutralgriff, Arme gestreckt (Schultergelenke 70 cm).',
    {'O': 'Senken als Brett, Ellbogen 45° nach hinten außen, bis die Brust zwischen den Hanteln 8 cm über dem Boden '
          'ist (Schultergelenke 31 cm).',
     'O2': 'Unten kurz halten.',
     'D38': 'Drücken bis zur Streckung.',
     'P': 'Oben kurz halten.'},
    'Körperlinie, Füße, Kopf in Verlängerung.',
    'Hüfte hängt durch oder geht hoch; Ellbogen 90° seitlich; halber Weg.'),
   seq_of(_DPU2_KEYS),
   {'cam': [-2.4, -1.6, 0.55], 'target': [0.0, -0.75, 0.28], 'lens': 32},
   props=dpu2_dumbbells())


# ---------- #2958 Kurzhantel-Bankdrücken im Untergriff ----------
# Wie #2940 (dbb_*), aber Untergriff: Hantelachsen quer, Handflächen zum Kopf. Ellbogen 20° am Rumpf (in der Draufsicht)
# und Unterarme senkrecht: Griffmitten unten 50 cm auseinander auf 70 cm, innere Köpfe 11 cm auseinander.
DBU_LOW_X = 0.25
DBU_ENDS = dbb_ends(_DBB_P, low_x=DBU_LOW_X)


def dbu_pose(e):
    e = round(e, 4)
    p = _DBB_P
    for sd in 'LR':
        S = joint(p, 'upperarm' + sd)
        E = DBU_ENDS[sd][2]
        p = CA['arm_exact'](p, sd, dbb_hand(DBU_ENDS, sd, e), [E[i] - S[i] for i in range(3)])
        p = dbb_grip(p, sd, palm=(0.0, 1.0, 0.0))
    return p


_DBU, _DBU_KEYS = _updown(dbu_pose, 34, 5, 24)
_DBU['P'] = dbu_pose(0.0)
_DBU_KEYS = _DBU_KEYS + [('P', 9)]
mv('ex-dumbbell-underhand-bench-press', _DBU,
   ('Rückenlage auf der Flachbank (44 cm), Füße flach, Knie 90°; Gesäß, Schulterblätter und Hinterkopf auf der Bank; '
    'zwei 22-kg-Kurzhanteln im Untergriff (Handflächen zum Kopf) über den Schultern, Arme gestreckt, Hantelachsen quer, '
    'innere Köpfe 10 cm auseinander.',
    {'O': 'Senken neben die Brust (70 cm, Griffmitten 50 cm auseinander), Ellbogen 20° am Rumpf, Unterarme senkrecht.',
     'O2': 'Unten kurz halten, Dehnung in der Brust.',
     'D44': 'Drücken im Bogen nach oben innen, bis die Arme gestreckt sind.'},
    'Gesäß, Füße.',
    'Hanteln schlagen oben zusammen; Ellbogen 90°.'),
   seq_of(_DBU_KEYS),
   {'cam': [-2.0, -1.9, 1.5], 'target': [0.0, 0.30, 0.75], 'lens': 32},
   props=dbb_props(_DBB_P))


# ---------- #2959 Kurzhantel-Bankdrücken mit angelegten Ellbogen ----------
# Wie #2958 (Ellbogen 20° am Rumpf, Unterarme senkrecht, Griffmitten unten 50 cm auseinander auf 70 cm), aber im
# Obergriff wie #2940: Hantelachsen quer, Handflächen zu den Füßen.
def det_pose(e):
    e = round(e, 4)
    p = _DBB_P
    for sd in 'LR':
        S = joint(p, 'upperarm' + sd)
        E = DBU_ENDS[sd][2]
        p = CA['arm_exact'](p, sd, dbb_hand(DBU_ENDS, sd, e), [E[i] - S[i] for i in range(3)])
        p = dbb_grip(p, sd)
    return p


_DET, _DET_KEYS = _updown(det_pose, 34, 5, 24)
_DET['P'] = det_pose(0.0)
_DET_KEYS = _DET_KEYS + [('P', 9)]
mv('ex-elbows-tucked-dumbbell-bench-press', _DET,
   ('Rückenlage auf der Flachbank (44 cm), Füße flach, Knie 90°; Gesäß, Schulterblätter und Hinterkopf auf der Bank; '
    'zwei 22-kg-Kurzhanteln im Obergriff über den Schultern, Arme gestreckt, Hantelachsen quer, innere Köpfe 10 cm '
    'auseinander.',
    {'O': 'Senken neben die Brust (70 cm, Griffmitten 50 cm auseinander), Ellbogen 20° am Rumpf, Unterarme senkrecht.',
     'O2': 'Unten kurz halten, Dehnung in der Brust.',
     'D44': 'Drücken im Bogen nach oben innen, bis die Arme gestreckt sind.'},
    'Gesäß, Füße.',
    'Hanteln schlagen oben zusammen; Ellbogen 90°.'),
   seq_of(_DET_KEYS),
   {'cam': [-2.0, -1.9, 1.5], 'target': [0.0, 0.30, 0.75], 'lens': 32},
   props=dbb_props(_DBB_P))


# ---------- #2960 Einarmiger Kettlebell-Floor-Press mit erweitertem Bewegungsumfang ----------
# Wie #2914, aber Rücken und Kopf liegen auf einem 10 cm hohen Kasten (nur unter der linken Rückenhälfte und der Wirbelsäule,
# die rechte Kante 4 cm rechts der Mitte): das rechte Schulterblatt liegt über der Kante, der rechte Ellbogen sinkt
# neben dem Kasten bis auf den Boden, 10 cm unter Rückenhöhe. Die linke Hand liegt gestreckt seitlich auf dem Boden.
ERK_PAD = 0.10
ERK_EDGE = -0.04                         # rechte Kastenkante (x)


def erk_body():
    return CX['lying'](0.0, (0.0, AFP_PIVOT_Z + ERK_PAD), feet_y=AFP_FEET_Y)


def erk_left(p):
    S = joint(p, 'upperarmL')
    L = CA['_arm_len']('L') - 1e-4
    dy, z = -0.15, 0.07
    d = math.sqrt(L * L - dy * dy - (S[2] - z) ** 2)
    return CA['arm_exact'](p, 'L', [S[0] + d, S[1] + dy, z], [0.0, 0.0, 1.0])


def erk_pose(e):
    p = erk_left(erk_body())
    p = afp_arm(p, 'R', round(e, 4))
    return afp_bell(p, 'R', 'KR')


def erk_props():
    p = erk_body()
    H = joint(p, 'thighR')
    S = joint(p, 'upperarmR')
    return [G.quader(ERK_EDGE, 0.30, H[1] - 0.05, S[1] + 0.40, 0.0, ERK_PAD, '#2A2E37'),
            G.matte((0.0, 0.35), laengs='y')] + HP['kr_props'](('KR',), OL['KB_YELLOW'])


def erk_poses():
    dn = lambda t: 0.5 - 0.5 * math.cos(math.pi * t)
    keys = [(0, 'A', erk_pose(0.0))]
    keys += [(f, 'S%d' % f, erk_pose(dn(f / 34))) for f in (8, 17, 26)]
    keys += [(34, 'U', erk_pose(1.0)), (44, 'U2', erk_pose(1.0))]
    keys += [(f, 'D%d' % f, erk_pose(dn(1 - (f - 44) / 24))) for f in (50, 56, 62)]
    keys.append((68, 'O', erk_pose(0.0)))
    return timed(keys, 72)


_ERK, _ERK_KEYS = erk_poses()
mv('ex-extended-range-one-arm-kettlebell-floor-press', _ERK,
   ('Rückenlage mit dem Rücken auf einem 10 cm hohen Kasten, das rechte Schulterblatt über der rechten Kante; Knie '
    'gebeugt, Füße flach am Boden; Kettlebell 16 kg rechts im Neutralgriff, Arm gestreckt senkrecht über der Schulter; '
    'linker Arm seitlich am Boden.',
    {'U': 'Gesenkt: rechter Oberarm 45° vom Rumpf neben dem Kasten am Boden, 10 cm unter Rückenhöhe, Unterarm senkrecht.',
     'U2': 'Oberarm ruht kurz am Boden, keine Federung.',
     'O': 'Wieder gestreckt oben.'},
    'Füße, Rücken, linker Arm.',
    'Ellbogen prallen auf.'),
   seq_of(_ERK_KEYS),
   {'cam': [-1.9, -1.2, 0.9], 'target': [0.0, 0.40, 0.30], 'lens': 35},
   props=erk_props())


# ---------- #2961 Finger-Liegestütz ----------
# Liegestütz wie #2936 (pu_pose, Handmitten 60 cm), aber auf den Fingerspitzen: die Hand ist um die Fingerspitzen
# (fest am Boden, 12 cm vor der Griffmitte der flachen Hand) um FPU_TILT nach oben gekippt, so dass die Handfläche
# angehoben ist und das Handgelenk höher steht. Die Finger des Modells beugen sich nicht: die gestreckten Finger
# stehen schräg auf. Oben gestreckte Arme bei FPU_TOP (per Bisektion), unten wie #2936 bei 10°.
FPU_TILT = 40.0
FPU_TIP_Z = 0.01
FPU_TOP, FPU_LOW = 26.4, 10.0


def fpu_hands(p, hx=PU_HX, tilt=FPU_TILT):
    from ablauf_lib import hand_to
    y, r = JP['DP_HY'], math.radians(tilt)
    for sd, sx in (('L', 1), ('R', -1)):
        tip = (sx * hx, -y + 0.04 - 0.12, FPU_TIP_Z)
        v = (0.12 * math.cos(r) - 0.02 * math.sin(r), 0.02 * math.cos(r) + 0.12 * math.sin(r))
        p = hand_to(p, sd, [tip[0], tip[1] + v[0], tip[2] + v[1]], [sx * 0.3, 1.0, 0.0],
                    hand=[0.0, -math.cos(r), -math.sin(r)])
    return p


def fpu_pose(e):
    return fpu_hands(pu_pose(FPU_TOP + (FPU_LOW - FPU_TOP) * round(e, 4), PU_HX, 0.0))


_FPU, _FPU_KEYS = _updown(fpu_pose, 29, 5, 19)
_FPU['P'] = fpu_pose(0.0)
_FPU_KEYS = _FPU_KEYS + [('P', 5)]
mv('ex-finger-pushup', _FPU,
   ('Liegestütz auf den Fingerspitzen: Handmitten 60 cm auseinander unter den Schultern, Hände um die Fingerspitzen '
    '40° aufgekippt (Handflächen angehoben), Arme gestreckt; auf den Fußballen, Körper gerade (Schultergelenke 67 cm).',
    {'O': 'Senken als Brett, Ellbogen 45° nach hinten außen, bis die Brust 8 cm über dem Boden ist.',
     'O2': 'Unten kurz halten.',
     'D38': 'Drücken bis zur Streckung.',
     'P': 'Oben kurz halten.'},
    'Körperlinie, Füße, Fingerspitzen, Kopf in Verlängerung.',
    'Hüfte hängt durch oder geht hoch; Handflächen setzen auf; halber Weg.'),
   seq_of(_FPU_KEYS),
   {'cam': [-2.6, -0.9, 0.45], 'target': [0.0, -0.70, 0.30], 'lens': 32})


# ---------- #2962 Flaches Drücken an der Maschine ----------
# Gleiche Brustpresse und gleicher Ablauf wie #2934/#2935 (cpm_*): Sitz 40 cm, Griffe 87 cm neben der Brust, nach vorn
# innen bis Ellbogen 10°, 45 cm vor der Brust.
mv('ex-flat-machine-press', _CPM,
   ('Brustpresse: Sitz 40 cm, Füße flach, Rücken an der 10° geneigten Lehne, Schulterblätter zurück, Brust gehoben; '
    'Griffe neben der Brust (87 cm), Ellbogen 45° vom Rumpf.',
    {'O': 'Drücken: Griffe nach vorn, bis die Arme fast gestreckt sind (Ellbogen 10°), 45 cm vor der Brust.',
     'O2': 'Vorn kurz halten.',
     'D37': 'Zurück, bis die Griffe neben der Brust sind; Stapel setzt nicht ab.'},
    'Rücken an der Lehne, Schultern.',
    'Schultern rollen nach vorn; Ellbogen durchgestreckt.'),
   seq_of(_CPM_KEYS),
   {'cam': [-2.6, -0.9, 1.30], 'target': [0.0, -0.10, 0.90], 'lens': 32},
   props=G.brustpresse(0.0, CPM_SEAT, cpm_back(), 10.0,
                       {'L': [round(v, 4) for v in cpm_bearing(1)], 'R': [round(v, 4) for v in cpm_bearing(-1)]}))


# ---------- #2963 Bodensenken ----------
# Sitz auf der Matte, Hände flach 20 cm hinter dem Gesäß (Griffmitte 30 cm hinter den Hüftgelenken), Finger nach vorn,
# 40 cm auseinander; Füße flach zusammen, fest. Oben: Gesäß 10 cm über dem Boden (Hüftgelenke 19 cm), Arme gestreckt
# (Neigung per Bisektion, Schultergelenke 59 cm senkrecht über den Handgelenken). Unten: Gesäß 3 cm (Hüftgelenke 12 cm),
# Schultergelenke senkrecht darunter, Ellbogen 90° nach hinten (Hüftlage und Neigung per Bisektion).
FLD_HX = 0.20
FLD_HAND = (0.30, 0.05)                        # Griffmitte der flachen Hand (y, z)
FLD_WRIST = 0.072                              # Handgelenk hinter der Griffmitte
FLD_HZ = (0.20, 0.132)                       # Wurzel; Hüftgelenke dann 19 bzw. 12 cm
FLD_ANKLE = (0.07, -0.593, 0.088)              # Knie oben 90°


def _fld_trunk(hy, hz, lean):
    from ablauf_lib import body
    return body((0.0, hy, hz), lean)


def _fld_lean_for(hy, hz, sy):
    """Neigung (vor +), bei der die Schultergelenke bei y = sy liegen (zurück = weiter hinten)."""
    lo, hi = -85.0, 10.0
    for _ in range(30):
        m = (lo + hi) / 2
        lo, hi = (lo, m) if joint(_fld_trunk(hy, hz, m), 'upperarmR')[1] < sy else (m, hi)
    return (lo + hi) / 2


def _fld_full(hy, hz, lean):
    from ablauf_lib import ankle_to, hand_to
    p = _fld_trunk(hy, hz, lean)
    for sd, sx in (('L', 1), ('R', -1)):
        p = ankle_to(p, sd, [sx * FLD_ANKLE[0], FLD_ANKLE[1], FLD_ANKLE[2]], pole=(sx * 0.1, -1.0, 1.0))
        p = hand_to(p, sd, [sx * FLD_HX, FLD_HAND[0], FLD_HAND[1]], [sx * 0.15, 1.0, 0.3],
                    hand=[0.0, -1.0, -0.02])
    return p


def _fld_elbow(p, sd='R'):
    from lib import fk
    f = fk(p, ROOT0)
    a, b = f['upperarm' + sd], f['forearm' + sd]
    u = [a[1][i] - a[0][i] for i in range(3)]
    v = [b[1][i] - b[0][i] for i in range(3)]
    c = sum(u[i] * v[i] for i in range(3)) / math.sqrt(sum(x * x for x in u) * sum(x * x for x in v))
    return math.degrees(math.acos(max(-1.0, min(1.0, c))))


def fld_solve():
    """Oben: Neigung, bei der der rechte Ellbogen 3° hat; unten: Hüftlage (y) mit Schultergelenken senkrecht unter
    den oberen, bei der die Ellbogen 90° haben."""
    lo, hi = -85.0, 10.0
    for _ in range(24):
        m = (lo + hi) / 2
        lo, hi = (m, hi) if _fld_elbow(_fld_full(0.0, FLD_HZ[0], m)) > 3.0 else (lo, m)
    lean0 = (lo + hi) / 2
    sy = joint(_fld_trunk(0.0, FLD_HZ[0], lean0), 'upperarmR')[1]
    lo, hi = -0.25, 0.25
    for _ in range(24):
        m = (lo + hi) / 2
        ln = _fld_lean_for(m, FLD_HZ[1], sy)
        lo, hi = (m, hi) if _fld_elbow(_fld_full(m, FLD_HZ[1], ln)) > 90.0 else (lo, m)
    hy1 = (lo + hi) / 2
    return lean0, hy1, _fld_lean_for(hy1, FLD_HZ[1], sy)


FLD_LEAN0, FLD_HY1, FLD_LEAN1 = fld_solve()


def fld_pose(e):
    e = round(e, 4)
    return _fld_full(FLD_HY1 * e, FLD_HZ[0] + (FLD_HZ[1] - FLD_HZ[0]) * e, FLD_LEAN0 + (FLD_LEAN1 - FLD_LEAN0) * e)


_FLD, _FLD_KEYS = _updown(lambda e: fld_pose(1.0 - e), 19, 0, 29)
_FLD['P'] = fld_pose(1.0)
_FLD_KEYS = _FLD_KEYS + [('P', 10)]
mv('ex-floor-dips', _FLD,
   ('Sitz auf der Matte; Hände flach 20 cm hinter dem Gesäß, Finger nach vorn, 40 cm auseinander; Knie 90°, Füße flach '
    'zusammen.',
    {'O': 'Oben: Arme gestreckt, Gesäß 10 cm über dem Boden, Schultergelenke 59 cm.',
     'P': 'Unten: Ellbogen 90° nach hinten, Gesäß 3 cm über dem Boden, kurz halten.'},
    'Füße.',
    'Gesäß setzt ab.'),
   seq_of(_FLD_KEYS),
   {'cam': [-2.4, -0.30, 0.50], 'target': [0.0, -0.05, 0.30], 'lens': 32},
   props=[G.matte((0.0, -0.15), laengs='y')])


# ---------- #2964 Floor Press mit Ketten ----------
# Rückenlage auf der Matte wie #2914 (afp_body, Schultergelenke 12 cm, Knie gebeugt, Füße flach); Langhantel 50 kg
# (je Seite eine 15-kg-Scheibe Ø 45 cm), Obergriff 62 cm. Oben beide Arme gestreckt über den Schultergelenken
# (bp_level_top); unten liegt das Ellbogengelenk 6 cm über dem Boden senkrecht unter der Griffmitte, der Oberarm auf der
# Matte, der Unterarm senkrecht. Ketten wie #2925 (bpc_props) außen an den Scheiben, der Rest liegt als Schlaufe am Boden.
FPC_GX = 0.31
_FPC_P = afp_body()


def _fpc_low():
    l1, l2 = bp_lengths()
    return AFP_ELBOW_Z + l2


FPC_LOW = _fpc_low()
FPC_YB = bp_bottom_y(_FPC_P, FPC_GX, FPC_LOW)


def fpc_pose(e):
    e = round(e, 4)
    bar = bp_bar_level(_FPC_P, FPC_GX, e, low=FPC_LOW, yb=FPC_YB)
    return bp_arms(_FPC_P, bar, FPC_GX, FPC_YB, low=FPC_LOW)


_FPC, _FPC_KEYS = _updown(fpc_pose, 34, 10, 24)
_FPC['P'] = fpc_pose(0.0)
_FPC_KEYS = _FPC_KEYS + [('P', 4)]
mv('ex-floor-press-with-chains', _FPC,
   ('Rückenlage auf der Matte, Knie gebeugt, Füße flach; Obergriff 62 cm, Langhantel 50 kg mit je einer 10-kg-Kette '
    'außen an der Scheibe, Arme gestreckt senkrecht über den Schultergelenken; die Ketten hängen bis auf den Boden.',
    {'O': 'Senken, bis die Oberarme 45° vom Rumpf auf der Matte liegen; Unterarme senkrecht, Stange über der unteren '
          'Brust; mehr Kette legt sich auf den Boden.',
     'O2': 'Oberarme ruhen entspannt am Boden, keine Federung.',
     'D49': 'Drücken: Stange zurück über die Schultergelenke, die Kette hebt sich Glied für Glied.'},
    'Füße, Rücken.',
    'Ellbogen prallen auf.'),
   seq_of(_FPC_KEYS),
   {'cam': [-2.0, -1.4, 1.1], 'target': [0.0, 0.30, 0.30], 'lens': 32},
   props=[G.matte((0.0, 0.35), laengs='y')]
   + bpc_props(round((bp_level_top(_FPC_P, FPC_GX)[1] + FPC_YB) / 2, 4)))


# ---------- #2965 Floor Press ----------
# Bewegung wie #2964 (fpc_*, ohne Ketten): Rückenlage auf der Matte, Schultergelenke 12 cm, Obergriff 62 cm, Stange
# 72 → 38 cm, unten Oberarme auf der Matte, Unterarme senkrecht. Rack mit J-Haken auf 64 cm (8 cm unter der Stange oben,
# vordere Pfosten 12 cm hinter der Stange über dem Gesicht), Sicherheitsablagen auf 30 cm.
FLP_HOOK = 0.64
FLP_SAFETY = 0.30
_FLP_TOP_Y = bp_level_top(_FPC_P, FPC_GX)[1]
mv('ex-floor-press', _FPC,
   ('Rückenlage auf der Matte im Rack, Knie gebeugt, Füße flach; Obergriff 62 cm, Langhantel 50 kg aus den J-Haken '
    'ausgehoben, Arme gestreckt senkrecht über den Schultergelenken (72 cm).',
    {'O': 'Senken, bis die Oberarme 30° vom Rumpf auf der Matte liegen; Unterarme senkrecht, Stange über der unteren '
          'Brust (38 cm).',
     'O2': 'Oberarme ruhen entspannt am Boden, keine Federung.',
     'D49': 'Drücken: Stange zurück über die Schultergelenke.'},
    'Füße, Rücken.',
    'Ellbogen prallen auf.'),
   seq_of(_FPC_KEYS),
   {'cam': [-2.0, -1.4, 1.1], 'target': [0.0, 0.30, 0.30], 'lens': 32},
   props=[G.matte((0.0, 0.35), laengs='y')]
   + G.rack(0.0, round(_FLP_TOP_Y + 0.12, 4), haken=FLP_HOOK, ablage=FLP_SAFETY)
   + G.langhantel('BB', scheibe=BPC_PLATE))


# ---------- #2966 Schrägbankdrücken mit Kurzhanteln im Hammergriff (Vorlage idb_*) ----------
# Hantelbank Lehne 30°, Sitz 15° wie #2919 (ibp2_body, Schultergelenke 80 cm), zwei 22-kg-Kurzhanteln im Neutralgriff
# (Handflächen zueinander, Hantelachsen längs der Rumpfachse). Oben jeder Arm gestreckt senkrecht über seinem
# Schultergelenk (Griffmitten 33 cm auseinander, 141 cm). Unten liegen die Griffmitten 52 cm auseinander über der oberen
# Brust (6 cm unter den Schultergelenken entlang der Rumpfachse) so weit vor der Lehne, dass die Ellbogen 120° gebeugt
# sind (Hanteln 102 cm); die Ellbogen hängen darunter (Unterarme 18° aus der Senkrechten), Oberarme 42° vom Rumpf.
# Senkrechte Unterarme mit tieferen Hanteln ließen die Ellbogen 155° falten.
IDB_TOP_X, IDB_LOW_X, IDB_DOWN, IDB_BEND = 0.165, 0.26, 0.06, 120.0


def idb_axes(p):
    """Schultermitte S, Rumpfachse u (Hüfte → Schulter) und Normale n der Lehne (nach vorn oben)."""
    H, S, u, n = HP['trunk_axes'](p)
    return S, u, [0.0, -u[2], u[1]]


def idb_ends(p, top_x=IDB_TOP_X, low_x=IDB_LOW_X, down=IDB_DOWN, bend=IDB_BEND):
    """Griffmitten je Seite oben (Arm gestreckt senkrecht über dem Schultergelenk) und unten (down unter den
    Schultergelenken entlang der Rumpfachse, so weit vor der Lehne, dass der Ellbogen bend gebeugt ist) und die
    Richtung, in die der Ellbogen unten zeigt (nach außen unten): {sd: (top, bottom, pole)}."""
    from lib import _blen
    S, u, n = idb_axes(p)
    out = {}
    for sd, sx in (('L', 1), ('R', -1)):
        SS = joint(p, 'upperarm' + sd)
        top = [sx * top_x, SS[1], bp_reach(p, sd, sx * top_x, SS[1]) - 1e-4]
        l1, l2 = _blen('upperarm' + sd), _blen('forearm' + sd) + 0.45 * _blen('hand' + sd)
        d = math.sqrt(l1 * l1 + l2 * l2 - 2 * l1 * l2 * math.cos(math.radians(180.0 - bend)))
        dx = sx * low_x - SS[0]
        f = math.sqrt(max(d * d - dx * dx - down * down, 0.0))
        b = [sx * low_x] + [SS[i] - down * u[i] + f * n[i] for i in (1, 2)]
        out[sd] = (top, b, [sx * 0.3, 0.0, -1.0])
    return out


def idb_hand(ends, sd, e):
    t, b, _ = ends[sd]
    return [t[i] + (b[i] - t[i]) * e for i in range(3)]


def idb_arms(p, ends, e, neutral=True, sides='LR'):
    """Arme zu den Griffmitten, Ellbogen zur Lage unten; neutral: Hantelachsen längs der Rumpfachse, Handflächen
    zueinander, sonst Obergriff quer (Handflächen zu den Füßen)."""
    S0, u, n = idb_axes(p)
    for sd in sides:
        sx = 1 if sd == 'L' else -1
        p = CA['arm_exact'](p, sd, idb_hand(ends, sd, e), ends[sd][2])
        if neutral:
            p = dbb_grip(p, sd, want=(0.0, u[1], u[2]), palm=(-sx * 1.0, 0.0, 0.0))
        else:
            p = dbb_grip(p, sd, want=(1.0, 0.0, 0.0), palm=(0.0, -u[1], -u[2]))
    return p


def idb_props():
    out = G.hantelbank(30, 15, IBP2_PIVOT)
    for sd in 'LR':
        out += CA['db_in_hand'](sd, total=DBB_LEN, head=DBB_HEAD, r_head=DBB_RHEAD)
    return out


_IDB_P = ibp2_body()
IDB_ENDS = idb_ends(_IDB_P)


def idb_pose(e):
    return idb_arms(_IDB_P, IDB_ENDS, round(e, 4))


_IDB, _IDB_KEYS = _updown(idb_pose, 34, 5, 24)
_IDB['P'] = idb_pose(0.0)
_IDB_KEYS = _IDB_KEYS + [('P', 9)]
mv('ex-hammer-grip-incline-db-bench-press', _IDB,
   ('Hantelbank Lehne 30°, Sitz 15°: Gesäß in der Ecke, Rücken an der Lehne, Füße flach am Boden; zwei '
    '22-kg-Kurzhanteln im Hammergriff (Handflächen zueinander) senkrecht über den Schultergelenken, Arme gestreckt '
    '(141 cm).',
    {'O': 'Senken über die obere Brust (102 cm, Griffmitten 52 cm auseinander), Ellbogen 120° gebeugt, Oberarme '
          'etwa 45° vom Rumpf, Unterarme fast senkrecht.',
     'O2': 'Unten kurz.',
     'D44': 'Drücken fast senkrecht nach oben, bis die Arme gestreckt über den Schultergelenken stehen; oben kurz '
            'halten.'},
    'Gesäß an der Lehne.',
    'Gesäß hebt; Hohlkreuz.'),
   seq_of(_IDB_KEYS),
   {'cam': [-2.6, 0.2, 1.10], 'target': [0.0, 0.35, 0.95], 'lens': 32},
   props=idb_props())


# ---------- #2967 Negativ-Brustpresse an der Hebelmaschine (geraete.hebel_brustpresse_negativ, #1895) ----------
# Sitz wie #2934 (40 cm, Lehne 10° zurück, Schultergelenke 100 cm), Oberschenkelpolster über den Knien. Griffe hinten
# wie #2934 neben der unteren Brust (87 cm, 24 cm neben der Mitte); Bahn 20° fallend nach vorn und zueinander (vorn
# 15 cm neben der Mitte), bis die Ellbogen 10° gebeugt sind (Bisektion). Jeder Griff läuft auf einem Kreis (Hebel
# HSD_R) um ein Lager oben vor dem Kopf, 22 cm nach außen versetzt; die Verlängerung über das Lager trägt das Horn.
HSD_FALL = 20.0
HSD_X0, HSD_X1 = 0.24, 0.15
HSD_R, HSD_EXT = 0.95, 0.30


def hsd_line(s):
    """Griffmitte (rechts gespiegelt über sx) bei s Metern Weg auf der Sehne."""
    f = math.radians(HSD_FALL)
    return [0.0, CPM_Y0 - s * math.cos(f), CPM_Z - s * math.sin(f)]


def hsd_travel():
    p = cpm_body()

    def put(s):
        g = hsd_line(s)
        q = p
        for sd, sx in (('L', 1), ('R', -1)):
            q = CA['arm_exact'](q, sd, [sx * HSD_X1, g[1], g[2]], [sx, 0.3, -1.0])
        w = messung.winkel(q, ROOT0)[0]
        return max(w['ellbogenR'], w['ellbogenL'])
    lo, hi = 0.0, 0.9
    for _ in range(25):
        s = (lo + hi) / 2
        lo, hi = (s, hi) if put(s) > 10 else (lo, s)
    return round(s, 4)


HSD_S = hsd_travel()


def hsd_pivot(sx):
    a = [sx * HSD_X0] + hsd_line(0.0)[1:]
    b = [sx * HSD_X1] + hsd_line(HSD_S)[1:]
    v = [b[i] - a[i] for i in range(3)]
    c = math.sqrt(sum(x * x for x in v)) / 2
    m = [(a[i] + b[i]) / 2 for i in range(3)]
    d = [x / (2 * c) for x in v]
    up = [0.0, 0.0, 1.0]
    k = sum(up[i] * d[i] for i in range(3))
    nrm = [up[i] - k * d[i] for i in range(3)]
    nl = math.sqrt(sum(x * x for x in nrm))
    nrm = [x / nl for x in nrm]
    h = math.sqrt(HSD_R ** 2 - c * c)
    return [m[i] + h * nrm[i] for i in range(3)], a, b


def hsd_bearing(sx):
    P, a, b = hsd_pivot(sx)
    ax = [b[1] - a[1], -(b[0] - a[0]), 0.0]                         # waagerecht senkrecht zur Sehne
    ax = [ax[0], ax[1]]
    m = math.hypot(*ax)
    ax = [ax[0] / m, ax[1] / m]
    if ax[0] * sx < 0:
        ax = [-ax[0], -ax[1]]
    return [P[0] + 0.22 * ax[0], P[1] + 0.22 * ax[1], P[2]]


def hsd_grip(sx, e):
    P, a, b = hsd_pivot(sx)
    ra = [a[i] - P[i] for i in range(3)]
    rb = [b[i] - P[i] for i in range(3)]
    ang = math.acos(max(-1.0, min(1.0, sum(ra[i] * rb[i] for i in range(3)) / HSD_R ** 2)))
    t = ang * e
    # Kugel-Interpolation (Slerp) zwischen ra und rb: Kreisbogen um P
    s0, s1 = math.sin(ang - t) / math.sin(ang), math.sin(t) / math.sin(ang)
    return [P[i] + s0 * ra[i] + s1 * rb[i] for i in range(3)]


def hsd_horn(sx, g):
    B = hsd_bearing(sx)
    d = [B[i] - g[i] for i in range(3)]
    m = math.sqrt(sum(x * x for x in d))
    return [B[i] + HSD_EXT * d[i] / m for i in range(3)]


def hsd_knee():
    f = fk(cpm_body(), ROOT0)
    k = [(f['shinL'][0][i] + f['shinR'][0][i]) / 2 for i in range(3)]
    return round(k[1] + 0.06, 4), round(k[2] + 0.06, 4)


def hsd_pose(e):
    e = round(e, 4)
    p = cpm_body()
    pts = {}
    for sd, sx in (('L', 1), ('R', -1)):
        g = hsd_grip(sx, e)
        pole = [sx, 0.6 * (1 - e) + 0.3 * e, -0.6 * (1 - e) - 1.0 * e]
        p = CA['arm_exact'](p, sd, g, pole)
        h = hsd_horn(sx, g)
        pts.update({'G%sx' % sd: g[0], 'G%sy' % sd: g[1], 'G%sz' % sd: g[2],
                    'H%sx' % sd: h[0], 'H%sy' % sd: h[1], 'H%sz' % sd: h[2]})
    p = CA['twist_arms'](p, -90)
    return dict(p, **pts)


from lib import fk  # noqa: E402
_HSD, _HSD_KEYS = _updown(hsd_pose, 24, 5, 38)
_HSD['P'] = hsd_pose(0.0)
_HSD_KEYS = _HSD_KEYS + [('P', 5)]
mv('ex-hammerstrength-decline-chest-press', _HSD,
   ('Negativ-Brustpresse an der Hebelmaschine, je Arm eine 20-kg-Scheibe: Sitz 40 cm, Füße flach, Polster über den '
    'Knien; Kopf, Schultern und Gesäß an der 10° geneigten Lehne; Obergriff neben der unteren Brust (87 cm).',
    {'O': 'Drücken: Griffe nach vorn unten (20° fallend) und zueinander, bis die Arme fast gestreckt sind (Ellbogen '
          '10°).',
     'O2': 'Kurz halten.',
     'D37': 'Zurück, bis die Griffe neben der Brust sind; Scheiben setzen nicht ab.'},
    'Rücken an der Lehne, Schultern.',
    'Schultern rollen nach vorn; Ellbogen durchgestreckt.'),
   seq_of(_HSD_KEYS),
   {'cam': [-2.7, -0.7, 1.35], 'target': [0.0, -0.25, 0.95], 'lens': 32},
   props=G.hebel_brustpresse_negativ(0.0, CPM_SEAT, cpm_back(), 10.0,
                                     {'L': [round(v, 4) for v in hsd_bearing(1)],
                                      'R': [round(v, 4) for v in hsd_bearing(-1)]}, knie=hsd_knee()))


# ---------- #2968 Hindu-Liegestütz ----------
# Hände und Füße fest: Sprunggelenke ±30 cm bei y 0 (Zehen aufgestellt), Hände flach 120 cm davor (Handmitten ±25 cm,
# links 2,5 cm weiter außen, damit auch der etwas längere linke Arm gestreckt ist). Körper über anti_extension.pike:
# Beinwinkel a über der Waagerechten, Rumpf um h zur Beinlinie gebeugt, im Hund nach oben die Brustwirbelsäule um arch
# zurückgebogen. Umgekehrtes V: a 56°, Arme gestreckt in Verlängerung des Rumpfes (Hüftgelenke 79 cm). Abtauchen: die
# Schultergelenke sinken im Bogen 46 → 30 cm und gleiten zwischen die Hände (Brust 8 cm über dem Boden, Ellbogen 112°
# nach hinten). Kobra: a 12°, Hüftgelenke 28 cm, Arme gestreckt, Brust hoch, Blick nach vorn. Zurück ins V mit
# gestreckten Armen (h je Beinwinkel so, dass die Arme gerade reichen; gerechnet und fest eingetragen).
HPU_HY, HPU_HX, HPU_XL, HPU_AX = 1.20, 0.25, 0.025, 0.30
HPU_DIVE = ((48, 0.0, 74.514), (40, 0.0, 64.919), (30, 0.0, 47.7), (20, 0.0, 25.852))
HPU_BACK = ((12, 20.0, -17.444), (20, 16.36, 3.48), (28, 12.73, 21.388), (36, 9.09, 37.783), (44, 5.45, 54.09),
            (50, 2.73, 67.503), (56, 0.0, 85.377))


def hpu_body(a, h):
    """Wie anti_extension.pike mit Sprunggelenken bei x ±HPU_AX, y 0: das Bein liegt schräg nach außen, also rechnet der
    Hüftbogen mit seiner Länge in der Längsebene (sonst rutschen die Füße, wenn sich der Beinwinkel ändert)."""
    import ablauf_anti_extension as A
    ank = A.PK_ANK
    dx = HPU_AX - 0.0705
    lp = math.sqrt(A.LEG ** 2 - dx ** 2)
    r = math.radians(a)
    lean = 90 - a + h
    p = A.body((0.0, -lp * math.cos(r), ank + lp * math.sin(r)), lean, head=lean)
    dz = ank - 0.047
    for side, sx in (('L', 1), ('R', -1)):
        h0 = joint(p, 'thigh' + side)
        v = [sx * HPU_AX - h0[0], -h0[1], ank - h0[2]]
        p['thigh' + side] = dir_to('thigh' + side, v)
        p['shin' + side] = dir_to('shin' + side, v)
        p['foot' + side] = dir_to('foot' + side, [0.0, -math.sqrt(0.173 ** 2 - dz ** 2), -dz])
    return p


def hpu_pose(a, h, arch=0.0):
    from ablauf_carry import palm
    p = hpu_body(a, h)
    lean = 90 - a + h
    if arch:
        p.update(spine=lean - 0.5 * arch, chest=lean - arch, upperchest=lean - arch, neck=lean - 1.3 * arch,
                 head=lean - 1.3 * arch)
    for sd, sx, xx in (('L', 1, HPU_HX + HPU_XL), ('R', -1, HPU_HX)):
        p = palm(p, sd, sx * xx, HPU_HY)
    return p


def hpu_poses():
    dd = HPU_BACK[-1]
    up = HPU_BACK[0]
    mid = (15.0, 10.0, (HPU_DIVE[-1][2] + up[2]) / 2)
    keys = [(0, 'V', hpu_pose(dd[0], dd[2], dd[1]))]
    keys += [(f, 'A%d' % f, hpu_pose(a, h, r)) for f, (a, r, h) in zip((7, 14, 21), HPU_DIVE[:3])]
    keys.append((29, 'T', hpu_pose(HPU_DIVE[3][0], HPU_DIVE[3][2])))
    keys.append((38, 'K1', hpu_pose(mid[0], mid[2], mid[1])))
    keys.append((48, 'K', hpu_pose(up[0], up[2], up[1])))
    keys += [(f, 'B%d' % f, hpu_pose(a, h, r)) for f, (a, r, h) in zip((53, 58, 63, 68, 72, 75), HPU_BACK[1:])]
    poses, seq = timed(keys[:-1], 77)
    return poses, seq


_HPU, _HPU_KEYS = hpu_poses()
mv('ex-hindu-pushups', _HPU,
   ('Umgekehrtes V auf der Matte: Hände flach 120 cm vor den Sprunggelenken (Handmitten 50 cm), Füße 60 cm, auf den '
    'Zehen; Arme und Beine gestreckt, Gesäß oben (Hüftgelenke 79 cm).',
    {'T': 'Abtauchen: Ellbogen nach hinten beugen, Brust gleitet 8 cm über dem Boden zwischen die Hände.',
     'K': 'Kobra: Arme gestreckt, Brust hoch, Hüfte nah am Boden (Hüftgelenke 28 cm), Blick nach vorn.',
     'B63': 'Mit gestreckten Armen das Gesäß zurück nach oben ins V.'},
    'Hände, Füße, gestreckte Beine.',
    'Hüfte hängt im V durch; Ellbogen 90° seitlich; halber Weg.'),
   seq_of(_HPU_KEYS),
   {'cam': [-2.7, -0.9, 0.55], 'target': [0.0, -0.65, 0.40], 'lens': 32},
   props=[G.matte((0.0, -0.60), laengs='y')])


# ---------- #2969 Schrägbankdrücken mit Langhantel ----------
# Gleiche Übung wie #2919 (Lehne 30°, Obergriff 55 cm, Stange 140 → 88 cm): Bewegung und Aufbau übernommen.
mv('ex-incline-bar', _IBP2,
   ('Hantelbank Lehne 30°, Sitz 15°: Gesäß in der Ecke, Rücken an der Lehne, Füße flach am Boden; Obergriff 55 cm, '
    'Arme gestreckt senkrecht über den Schultergelenken (Stange 140 cm).',
    {'O': 'Senken: Stange zur oberen Brust unter dem Schlüsselbein (88 cm), Unterarme senkrecht, Ellbogen etwa 50° '
          'vom Rumpf.',
     'O2': 'Unten kurz.',
     'D44': 'Drücken, bis die Arme gestreckt über den Schultergelenken stehen; oben kurz halten.'},
    'Gesäß an der Lehne.',
    'Gesäß hebt; Hohlkreuz.'),
   seq_of(_IBP2_KEYS),
   {'cam': [-2.3, -1.9, 1.35], 'target': [0.0, 0.25, 0.85], 'lens': 32},
   props=G.hantelbank(30, 15, IBP2_PIVOT) + G.langhantel('BB', scheibe=HP['BR_PLATE']))


# ---------- #2970 Schrägbankdrücken mit Kurzhanteln ----------
# Wie #2966 (Lehne 30°, idb_*), aber Obergriff mit den Hanteln quer: oben Griffmitten 49 cm auseinander (Innenköpfe
# 10 cm, Arme gestreckt, 141 cm); unten Griffmitten 74 cm auseinander neben der oberen Brust (96 cm), Ellbogen 120°
# gebeugt, Oberarme 53° vom Rumpf, Unterarme 9° aus der Senkrechten.
IDP_TOP_X, IDP_LOW_X = 0.245, 0.37
IDP_ENDS = idb_ends(_IDB_P, top_x=IDP_TOP_X, low_x=IDP_LOW_X)


def idp_pose(e):
    return idb_arms(_IDB_P, IDP_ENDS, round(e, 4), neutral=False)


_IDP, _IDP_KEYS = _updown(idp_pose, 34, 5, 24)
_IDP['P'] = idp_pose(0.0)
_IDP_KEYS = _IDP_KEYS + [('P', 9)]
mv('ex-incline-bench-press-dumbbell', _IDP,
   ('Hantelbank Lehne 30°, Sitz 15°: Gesäß in der Ecke, Rücken an der Lehne, Füße flach am Boden; zwei '
    '22-kg-Kurzhanteln im Obergriff quer über den Schultergelenken, Arme gestreckt (141 cm, Innenköpfe 10 cm).',
    {'O': 'Senken neben die obere Brust (96 cm, Griffmitten 74 cm auseinander), Ellbogen 120° gebeugt, Oberarme '
          'etwa 50° vom Rumpf.',
     'O2': 'Unten kurz.',
     'D44': 'Drücken fast senkrecht nach oben, bis die Arme gestreckt über den Schultern stehen; oben kurz halten.'},
    'Gesäß an der Lehne.',
    'Gesäß hebt; Hohlkreuz.'),
   seq_of(_IDP_KEYS),
   {'cam': [-2.6, 0.2, 1.10], 'target': [0.0, 0.35, 0.95], 'lens': 32},
   props=idb_props())


# ---------- #2971 Schräge Brustpresse am Kabelzug ----------
# Wie #2930 (Schrittstellung links vorn, Rumpf aufrecht), aber Rollen tief (10 cm) 50 cm hinter den Sprunggelenken:
# Seile laufen von unten hinten außen. Griffe beginnen neben der Brust (115 cm) und gehen auf einer Geraden 30° nach
# vorn oben zusammen, bis die Arme fast gestreckt sind (Ellbogen ~10°, Hände 10 cm auseinander).
ICC_ROLLE = (0.10, 0.50)
ICC_Z0, ICC_X0, ICC_X1 = 1.15, 0.23, 0.05
ICC_RISE = math.tan(math.radians(30.0))


def icc_ends(p, sd):
    sx = 1 if sd == 'L' else -1
    S = joint(p, 'upperarm' + sd)
    L = CA['_arm_len'](sd) * CCP_REACH
    a = [sx * ICC_X0, S[1] + 0.02, ICC_Z0]
    lo, hi = 0.0, 1.0
    for _ in range(40):
        f = (lo + hi) / 2
        b = [sx * ICC_X1, a[1] - f, a[2] + ICC_RISE * f]
        lo, hi = (f, hi) if math.dist(b, S) < L else (lo, f)
    return a, b


def icc_pose(e):
    e = round(e, 4)
    p = ccp_body()
    for sd, sx in (('L', 1), ('R', -1)):
        a, b = icc_ends(p, sd)
        t = [a[i] + (b[i] - a[i]) * e for i in range(3)]
        p = CA['arm_exact'](p, sd, t, [sx * (0.7 - 0.4 * e), 0.7 - 0.5 * e, -0.5 + 0.2 * e])
    return p


_ICC, _ICC_KEYS = _updown(icc_pose, 24, 7, 41)
mv('ex-incline-cable-chest-press', _ICC,
   ('Doppelkabelzug, Rollen tief (10 cm), Einhandgriffe; Schrittstellung mittig vor den Türmen, links 50 cm vorn, Rumpf '
    'aufrecht; Griffe neben der Brust (115 cm), Seile schräg nach hinten unten außen.',
    {'O': 'Drücken: Griffe 30° nach vorn oben zusammen, Arme fast gestreckt, Hände 10 cm auseinander vor dem Gesicht.',
     'O2': 'Vorn kurz halten.',
     'D39': 'Zurück, bis die Griffe neben der Brust sind.'},
    'Schrittstellung, Rumpf.',
    'Rumpf kippt nach vorn.'),
   seq_of(_ICC_KEYS),
   {'cam': [-1.9, -2.3, 1.80], 'target': [0.0, -0.10, 1.05], 'lens': 30},
   props=CX['cable_props'](icc_pose(0.0), ICC_ROLLE[0], ICC_ROLLE[1]))


# ---------- #2972 Schräge Brustpresse an der Maschine ----------
# Gleiche Maschine wie #2934 (Sitz 40 cm, Lehne 10° zurück, Schultergelenke 100 cm). Griffe auf Höhe der oberen Brust
# (8 cm unter den Schultergelenken), 3 cm vor der Brust; Bahn 30° nach vorn oben und zueinander (vorn 15 cm neben der
# Mitte), bis der Ellbogen 10° gebeugt ist (Bisektion). Jeder Griff läuft auf einem Kreis (Hebel 85 cm) um ein Lager
# hinten über dem Kopf, dessen Hebel in der Mitte des Wegs senkrecht zur Bahn steht; Lager 22 cm nach außen versetzt.
ICM_DZ, ICM_RISE, ICM_R = 0.08, 30.0, 0.85


def _icm_add(a, b, k=1.0):
    return [a[i] + k * b[i] for i in range(3)]


def _icm_unit(v):
    m = math.sqrt(sum(c * c for c in v))
    return [c / m for c in v]


def icm_ends():
    p = cpm_body()
    H, S, u, n = HP['trunk_axes'](p)
    gz = S[2] - ICM_DZ
    a = (gz - H[2]) / u[2]
    y0 = H[1] + a * u[1] + 0.125 * n[1] - 0.03
    r = math.radians(ICM_RISE)

    def end(t):
        return [-CPM_X1, y0 - t * math.cos(r), gz + t * math.sin(r)]

    def bend(t):
        q = CA['arm_exact'](p, 'R', end(t), [-1.0, 0.3, -1.0])
        return messung.winkel(q, ROOT0)[0]['ellbogenR']
    lo, hi = 0.0, 0.9
    for _ in range(25):
        t = (lo + hi) / 2
        lo, hi = (t, hi) if bend(t) > 10 else (lo, t)
    b = end(t)
    return gz, y0, round(b[1], 4), round(b[2], 4)


ICM_Z0, ICM_Y0, ICM_Y1, ICM_Z1 = icm_ends()


def icm_path(sx):
    """Anfang a, Ende b und Lagermitte P (auf der Drehachse) einer Seite."""
    a = [sx * CPM_X0, ICM_Y0, ICM_Z0]
    b = [sx * CPM_X1, ICM_Y1, ICM_Z1]
    m = [(a[i] + b[i]) / 2 for i in range(3)]
    d = _icm_unit([b[i] - a[i] for i in range(3)])
    c = math.sqrt(sum((b[i] - a[i]) ** 2 for i in range(3))) / 2
    up = [0.0, 0.0, 1.0]
    k = sum(up[i] * d[i] for i in range(3))
    nrm = _icm_unit([up[i] - k * d[i] for i in range(3)])
    return a, b, _icm_add(m, nrm, math.sqrt(ICM_R ** 2 - c * c))


def icm_grip(sx, e):
    a, b, P = icm_path(sx)
    va, vb = [a[i] - P[i] for i in range(3)], [b[i] - P[i] for i in range(3)]
    om = math.acos(max(-1.0, min(1.0, sum(va[i] * vb[i] for i in range(3)) / ICM_R ** 2)))
    s = math.sin(om)
    wa, wb = math.sin((1 - e) * om) / s, math.sin(e * om) / s
    return [P[i] + wa * va[i] + wb * vb[i] for i in range(3)]


def icm_bearing(sx):
    a, b, P = icm_path(sx)
    va, vb = [a[i] - P[i] for i in range(3)], [b[i] - P[i] for i in range(3)]
    ax = _icm_unit([va[1] * vb[2] - va[2] * vb[1], va[2] * vb[0] - va[0] * vb[2], va[0] * vb[1] - va[1] * vb[0]])
    if ax[0] * sx < 0:
        ax = [-c for c in ax]
    return _icm_add(P, ax, 0.22)


def icm_pose(e):
    e = round(e, 4)
    p = cpm_body()
    pts = {}
    for sd, sx in (('L', 1), ('R', -1)):
        g = icm_grip(sx, e)
        p = CA['arm_exact'](p, sd, g, [sx, 0.6 * (1 - e) + 0.3 * e, -0.6 * (1 - e) - 1.0 * e])
        pts.update({'G%sx' % sd: g[0], 'G%sy' % sd: g[1], 'G%sz' % sd: g[2]})
    p = CA['twist_arms'](p, -90)
    pts.update({'STKx': 0.0, 'STKy': cpm_stack_y(), 'STKz': 0.08 + 14 * 0.026 + 0.20 * e})
    return dict(p, **pts)


_ICM, _ICM_KEYS = _updown(icm_pose, 24, 5, 38)
_ICM['P'] = icm_pose(0.0)
_ICM_KEYS = _ICM_KEYS + [('P', 5)]
mv('ex-incline-chest-press-machine', _ICM,
   ('Schräge Brustpresse, 6 Platten (30 kg): Sitz 40 cm, Füße flach, Rücken an der 10° geneigten Lehne, '
    'Schulterblätter zurück; Obergriff an den waagerechten Griffen neben der oberen Brust (92 cm), Ellbogen außen.',
    {'O': 'Drücken: Griffe 30° nach vorn oben und zueinander, bis die Arme fast gestreckt sind (Ellbogen 10°).',
     'O2': 'Vorn kurz halten.',
     'D37': 'Zurück, bis die Griffe neben der Brust sind; Stapel setzt nicht ab.'},
    'Rücken an der Lehne, Schultern.',
    'Schultern rollen nach vorn; Ellbogen durchgestreckt.'),
   seq_of(_ICM_KEYS),
   {'cam': [-2.6, -0.9, 1.35], 'target': [0.0, -0.10, 1.00], 'lens': 30},
   props=G.brustpresse(0.0, CPM_SEAT, cpm_back(), 10.0,
                       {'L': [round(v, 4) for v in icm_bearing(1)], 'R': [round(v, 4) for v in icm_bearing(-1)]}))


# ---------- #2973 Enges Schrägbankdrücken mit Langhantel ----------
# Wie #2919 (ibp2_*: Lehne 30°, Sitz 15°, Schultergelenke 80 cm), Obergriff 42 cm. Oben beide Arme gestreckt über den
# Schultergelenken (bp_level_top: Stangenmitte etwas nach links, weil der linke Arm des Modells länger ist); unten die
# Stange auf der oberen Brust wie #2919, Ellbogen nah am Körper (Pol 25 cm neben der Mitte unter der Stange).
ICG_GX = 0.21
ICG_EX = 0.25
_ICG_P = ibp2_body()
ICG_TOP = bp_level_top(_ICG_P, ICG_GX)
ICG_DZ = bp_level_dz(_ICG_P, ICG_GX)


def icg_pose(e):
    e = round(e, 4)
    bar = [ICG_TOP[0] * (1 - e)] + [ICG_TOP[i] + (IBP2_LOW[i] - ICG_TOP[i]) * e for i in (1, 2)]
    l1, l2 = bp_lengths()
    p = _ICG_P
    for sd, sx in (('L', 1), ('R', -1)):
        S = joint(p, 'upperarm' + sd)
        E = [sx * ICG_EX, IBP2_LOW[1], IBP2_LOW[2] - l2]
        z = bar[2] + (ICG_DZ * (1 - e) if sd == 'L' else 0.0)
        p = CA['arm_exact'](p, sd, [bar[0] + sx * ICG_GX, bar[1], z], [E[i] - S[i] for i in range(3)])
    return dict(p, BBx=bar[0], BBy=bar[1], BBz=bar[2])


_ICG, _ICG_KEYS = _updown(icg_pose, 34, 5, 24)
_ICG['P'] = icg_pose(0.0)
_ICG_KEYS = _ICG_KEYS + [('P', 9)]
mv('ex-incline-close-grip-barbell-bench-press', _ICG,
   ('Hantelbank Lehne 30°, Sitz 15°: Gesäß in der Ecke, Rücken an der Lehne, Füße flach am Boden; Obergriff 42 cm, '
    'Arme gestreckt senkrecht über den Schultergelenken (Stange 141 cm).',
    {'O': 'Senken: Stange zur oberen Brust unter dem Schlüsselbein (88 cm), Ellbogen nah am Körper neben der Lehne.',
     'O2': 'Unten kurz.',
     'D44': 'Drücken, bis die Arme gestreckt über den Schultergelenken stehen; oben kurz halten.'},
    'Gesäß an der Lehne.',
    'Gesäß hebt; Hohlkreuz; Ellbogen weit abgespreizt.'),
   seq_of(_ICG_KEYS),
   {'cam': [-2.3, -1.9, 1.35], 'target': [0.0, 0.25, 0.85], 'lens': 32},
   props=G.hantelbank(30, 15, IBP2_PIVOT) + G.langhantel('BB', scheibe=HP['BR_PLATE']))


# ---------- #2974 Schrägbankdrücken mit Kurzhanteln im Neutralgriff ----------
# Gleiche Übung wie #2966 (Hammergriff = Neutralgriff): Bewegung _IDB unverändert.
mv('ex-incline-dumbbell-bench-with-palms-facing-in', _IDB,
   ('Hantelbank Lehne 30°, Sitz 15°: Gesäß in der Ecke, Rücken an der Lehne, Füße flach am Boden; zwei '
    '22-kg-Kurzhanteln im Neutralgriff (Handflächen zueinander) senkrecht über den Schultergelenken, Arme gestreckt '
    '(141 cm).',
    {'O': 'Senken über die obere Brust (102 cm, Griffmitten 52 cm auseinander), Ellbogen 120° gebeugt, Oberarme '
          'etwa 45° vom Rumpf, Unterarme fast senkrecht.',
     'O2': 'Unten kurz.',
     'D44': 'Drücken fast senkrecht nach oben, bis die Arme gestreckt über den Schultergelenken stehen; oben kurz '
            'halten.'},
    'Gesäß an der Lehne.',
    'Gesäß hebt; Hohlkreuz.'),
   seq_of(_IDB_KEYS),
   {'cam': [-2.6, 0.2, 1.10], 'target': [0.0, 0.35, 0.95], 'lens': 32},
   props=idb_props())


# ---------- #2975 Erhöhter Liegestütz eng ----------
# Flachbank quer (44 cm), Hände flach auf dem Polster nahe der fußseitigen Kante, Handmitten 25 cm auseinander
# (dp_pose mit angehobenen Händen, Sprunggelenke fest, Körper als Brett). Oben gestreckte Arme bei 43,1° (Schulter-
# gelenke 101 cm); unten 26,85°: Brust (23 cm unter der Schulterlinie) 4 cm über dem Polster zwischen den Händen,
# Schultergelenke 68 cm, Ellbogen 137° nah am Körper nach hinten.
IPC_HX, IPC_UP = 0.125, 0.44
IPC_TOP, IPC_LOW = 43.1, 26.85
IPC_EDGE = -1.13                               # fußseitige Polsterkante (y)


def ipc_pose(e):
    return JP['dp_pose'](IPC_TOP + (IPC_LOW - IPC_TOP) * round(e, 4), IPC_HX, IPC_UP)


_IPC, _IPC_KEYS = _updown(ipc_pose, 29, 5, 19)
_IPC['P'] = ipc_pose(0.0)
_IPC_KEYS = _IPC_KEYS + [('P', 5)]
mv('ex-incline-push-up-close-grip', _IPC,
   ('Flachbank quer (44 cm); Hände flach auf dem Polster an der Kante, Handmitten 25 cm auseinander, Arme gestreckt; '
    'auf den Fußballen, Körper gerade, 43° geneigt (Schultergelenke 101 cm).',
    {'O': 'Senken als Brett, Ellbogen am Körper nach hinten, bis die Brust zwischen den Händen 4 cm über dem Polster '
          'ist (Schultergelenke 68 cm).',
     'O2': 'Unten kurz halten.',
     'D38': 'Drücken bis zur Streckung.',
     'P': 'Oben kurz halten.'},
    'Körperlinie, Füße, Kopf in Verlängerung.',
    'Hüfte hängt durch oder geht hoch; Ellbogen 90° seitlich; halber Weg.'),
   seq_of(_IPC_KEYS),
   {'cam': [-2.6, -0.9, 0.75], 'target': [0.0, -0.65, 0.55], 'lens': 32},
   props=G.flachbank(0.0, IPC_EDGE - 0.145, laengs='x'))


# ---------- #2976 Erhöhter Liegestütz mittel ----------
# Flachbank 44 cm quer; Hände flach auf dem Polster 4 cm hinter der fußseitigen Kante, Handmitten 45 cm (dp_pose mit
# angehobenen Händen), Brett von den Fußballen. Oben gestreckte Arme bei 43,1° (Schultergelenke 100 cm), unten 24,4°:
# Brust 4 cm über Kantenhöhe (48 cm) und 5 cm vor der Kante (Schultergelenke 63 cm).
IPM_HX, IPM_UP = 0.225, 0.44
IPM_TOP, IPM_LOW = 43.08, 24.44


def ipm_pose(e):
    return JP['dp_pose'](IPM_TOP + (IPM_LOW - IPM_TOP) * round(e, 4), IPM_HX, IPM_UP)


_IPM, _IPM_KEYS = _updown(ipm_pose, 29, 5, 19)
_IPM['P'] = ipm_pose(0.0)
_IPM_KEYS = _IPM_KEYS + [('P', 5)]
mv('ex-incline-push-up-medium', _IPM,
   ('Flachbank 44 cm quer; Hände flach auf dem Polster an der Kante, Handmitten 45 cm; auf den Fußballen, Körper gerade '
    '43° geneigt, Arme gestreckt (Schultergelenke 100 cm).',
    {'O': 'Senken als Brett, Ellbogen nach hinten außen, bis die Brust 4 cm über der Bankkante ist.',
     'O2': 'Unten kurz halten.',
     'D38': 'Drücken bis zur Streckung.',
     'P': 'Oben kurz halten.'},
    'Körperlinie, Füße, Kopf in Verlängerung.',
    'Hüfte hängt durch oder geht hoch; Ellbogen 90° seitlich; halber Weg.'),
   seq_of(_IPM_KEYS),
   {'cam': [-2.6, -0.9, 0.75], 'target': [0.0, -0.70, 0.55], 'lens': 32},
   props=G.flachbank(0.0, -(JP['DP_HY'] - 0.04) - 0.145, laengs='x'))


# ---------- #2977 Erhöhter Liegestütz im Rückgriff ----------
# Wie #2976 (Flachbank 44 cm quer, Handmitten 45 cm, Brett von den Fußballen), aber die Hände um 180° gedreht: Finger
# zeigen zu den Füßen, Fingerspitzen an der fußseitigen Polsterkante, Handgelenke 8 cm weiter zum Kopf; Ellbogen eng
# nach hinten. Oben gestreckte Arme, unten Brust 4 cm über Kantenhöhe (Neigungen per Bisektion).
IPR_HX, IPR_UP = 0.225, 0.44
IPR_HY = JP['DP_HY'] + 0.04                    # Handmitte 4 cm weiter zum Kopf als bei #2976


def ipr_pose_a(alpha):
    import ablauf_anti_extension as A
    from ablauf_lib import hand_to
    p = A.pike(alpha, 0, head=90 - alpha + 12)
    for sd, sx in (('L', 1), ('R', -1)):
        p = hand_to(p, sd, [sx * IPR_HX, -IPR_HY - 0.04, 0.05 + IPR_UP], [sx * 0.15, 1.0, 0.0], hand=[0.0, 1.0, -0.02])
    return p


def ipr_chest(p):
    S = [(joint(p, 'upperarmL')[i] + joint(p, 'upperarmR')[i]) / 2 for i in range(3)]
    H = [(joint(p, 'thighL')[i] + joint(p, 'thighR')[i]) / 2 for i in range(3)]
    u = [S[i] - H[i] for i in range(3)]
    n = math.sqrt(sum(c * c for c in u))
    u = [c / n for c in u]
    return [S[0], S[1] - 0.23 * u[2], S[2] + 0.23 * u[1]]


IPR_TOP, IPR_LOW = 37.7, 27.0          # gestreckte Arme erreichen die Hände; Brust 4 cm über dem Polster (48 cm)


def ipr_pose(e):
    return ipr_pose_a(IPR_TOP + (IPR_LOW - IPR_TOP) * round(e, 4))


_IPR, _IPR_KEYS = _updown(ipr_pose, 29, 5, 19)
_IPR['P'] = ipr_pose(0.0)
_IPR_KEYS = _IPR_KEYS + [('P', 5)]
mv('ex-incline-push-up-reverse-grip', _IPR,
   ('Flachbank 44 cm quer; Hände flach auf dem Polster, Finger zu den Füßen, Fingerspitzen an der Kante, Handmitten '
    '45 cm; auf den Fußballen, Körper gerade 38° geneigt, Arme gestreckt (Schultergelenke 90 cm).',
    {'O': 'Senken als Brett, Ellbogen eng am Körper nach hinten, bis die Brust 4 cm über dem Polster ist '
          '(Schultergelenke 69 cm).',
     'O2': 'Unten kurz halten.',
     'D38': 'Drücken bis zur Streckung.',
     'P': 'Oben kurz halten.'},
    'Körperlinie, Füße, Hände, Kopf in Verlängerung.',
    'Hüfte hängt durch oder geht hoch; Ellbogen seitlich; halber Weg.'),
   seq_of(_IPR_KEYS),
   {'cam': [-2.6, -0.9, 0.75], 'target': [0.0, -0.70, 0.55], 'lens': 32},
   props=G.flachbank(0.0, -(JP['DP_HY'] - 0.04) - 0.145, laengs='x'))


# ---------- #2978 Erhöhter Liegestütz breit ----------
# Wie #2976 (Flachbank 44 cm quer, Brett von den Fußballen), Handmitten 85 cm auseinander, die linke 1 cm weiter links
# (der linke Arm des Modells ist etwas länger, so sind oben beide Arme gestreckt). Oben 40,3° (Schultergelenke 95 cm),
# unten derselbe Winkel wie #2976 (24,4°: Brust 4 cm über Kantenhöhe, Schultergelenke 63 cm).
IPW_HX = {'L': 0.435, 'R': 0.415}
IPW_TOP, IPW_LOW = 40.28, IPM_LOW


def ipw_pose(e):
    import ablauf_anti_extension as A
    from ablauf_carry import palm
    a = IPW_TOP + (IPW_LOW - IPW_TOP) * round(e, 4)
    p = A.pike(a, 0, head=90 - a + 12)
    for sd, sx in (('L', 1), ('R', -1)):
        p = palm(p, sd, sx * IPW_HX[sd], JP['DP_HY'], up=0.44)
    return p


_IPW, _IPW_KEYS = _updown(ipw_pose, 29, 5, 19)
_IPW['P'] = ipw_pose(0.0)
_IPW_KEYS = _IPW_KEYS + [('P', 5)]
mv('ex-incline-push-up-wide', _IPW,
   ('Flachbank 44 cm quer; Hände flach auf dem Polster an der Kante, Handmitten 85 cm; auf den Fußballen, Körper gerade '
    '40° geneigt, Arme gestreckt (Schultergelenke 95 cm).',
    {'O': 'Senken als Brett, Ellbogen weit seitlich, bis die Brust 4 cm über der Bankkante ist (Schultergelenke 63 cm).',
     'O2': 'Unten kurz halten.',
     'D38': 'Drücken bis zur Streckung.',
     'P': 'Oben kurz halten.'},
    'Körperlinie, Füße, Kopf in Verlängerung.',
    'Hüfte hängt durch oder geht hoch; Ellbogen 90° seitlich; halber Weg.'),
   seq_of(_IPW_KEYS),
   {'cam': [-2.4, -1.4, 0.85], 'target': [0.0, -0.70, 0.55], 'lens': 32},
   props=G.flachbank(0.0, -(JP['DP_HY'] - 0.04) - 0.145, laengs='x'))


# ---------- #2979 Erhöhter Liegestütz ----------
# Wie #2976 (Flachbank 44 cm quer, Brett von den Fußballen, oben 43,1°, unten 24,4° mit der Brust 4 cm über der
# Bankkante), Handmitten 55 cm; die Arme sind oben auch so gestreckt (2°), unten 139°.
IPG_HX = 0.275


def ipg_pose(e):
    return JP['dp_pose'](IPM_TOP + (IPM_LOW - IPM_TOP) * round(e, 4), IPG_HX, IPM_UP)


_IPG, _IPG_KEYS = _updown(ipg_pose, 29, 5, 19)
_IPG['P'] = ipg_pose(0.0)
_IPG_KEYS = _IPG_KEYS + [('P', 5)]
mv('ex-incline-pushup', _IPG,
   ('Flachbank 44 cm quer; Hände flach auf dem Polster an der Kante, Handmitten 55 cm; auf den Fußballen, Körper gerade '
    '43° geneigt, Arme gestreckt (Schultergelenke 100 cm).',
    {'O': 'Senken als Brett, Ellbogen nach hinten außen, bis die Brust 4 cm über der Bankkante ist.',
     'O2': 'Unten kurz halten.',
     'D38': 'Drücken bis zur Streckung.',
     'P': 'Oben kurz halten.'},
    'Körperlinie, Füße, Kopf in Verlängerung.',
    'Hüfte hängt durch oder geht hoch; Ellbogen 90° seitlich; halber Weg.'),
   seq_of(_IPG_KEYS),
   {'cam': [-2.6, -0.9, 0.75], 'target': [0.0, -0.70, 0.55], 'lens': 32},
   props=G.flachbank(0.0, -(JP['DP_HY'] - 0.04) - 0.145, laengs='x'))


# ---------- #2980 Schräges Schulterdrücken (Press-up) ----------
# Aufbau wie #2979 (Flachbank 44 cm quer, Hände flach an der Kante, Handmitten 55 cm, Brett von den Fußballen), die
# Arme bleiben gestreckt. Nur die Schulterblätter bewegen sich: zusammen (Schlüsselbeine 27° zurück) sinkt der Rumpf
# zwischen die Schultern, auseinander (29° vor) drückt er sich von den Händen weg. Die Neigung des Bretts folgt so, dass
# die Arme gerade gestreckt bleiben (per Bisektion: 46,1° vorgezogen, 42,7° neutral, 39,4° zusammen).
ISP_RET, ISP_PRO = 27.0, -29.0
ISP_A = {-30.0: 46.314, 0.0: 42.719, 30.0: 39.078}


def isp_angle(c):
    (x0, y0), (x1, y1), (x2, y2) = sorted(ISP_A.items())
    return (y0 * (c - x1) * (c - x2) / ((x0 - x1) * (x0 - x2)) + y1 * (c - x0) * (c - x2) / ((x1 - x0) * (x1 - x2))
            + y2 * (c - x0) * (c - x1) / ((x2 - x0) * (x2 - x1)))


def isp_pose(e):
    import ablauf_anti_extension as A
    from ablauf_carry import palm
    c = ISP_RET + (ISP_PRO - ISP_RET) * round(e, 4)
    a = isp_angle(c)
    p = HP['retract'](A.pike(a, 0, head=90 - a + 12), c)
    for sd, sx in (('L', 1), ('R', -1)):
        p = palm(p, sd, sx * IPG_HX, JP['DP_HY'], up=IPM_UP)
    return p


_ISP, _ISP_KEYS = _updown(isp_pose, 19, 0, 19)
mv('ex-incline-shoulder-press-up', _ISP,
   ('Flachbank 44 cm quer; Hände flach auf dem Polster an der Kante, Handmitten 55 cm; auf den Fußballen, Körper gerade, '
    'Arme gestreckt; Schulterblätter zusammen, Rumpf zwischen die Schultern gesunken.',
    {'O': 'Wegdrücken: Schulterblätter auseinander, der Rumpf hebt sich entlang der Arme 12 cm von den Händen weg; '
          'Arme bleiben gestreckt.',
     'D23': 'Zusammen: Schulterblätter zusammen, der Rumpf sinkt 12 cm zwischen die Schultern.'},
    'Körperlinie, Füße, Hände, gestreckte Arme, Kopf in Verlängerung.',
    'Ellbogen beugen; Hüfte hängt durch oder geht hoch.'),
   seq_of(_ISP_KEYS),
   {'cam': [-2.6, -0.9, 0.75], 'target': [0.0, -0.70, 0.60], 'lens': 32},
   props=G.flachbank(0.0, -(JP['DP_HY'] - 0.04) - 0.145, laengs='x'))


# ---------- #2981 Schrägbankdrücken an der Multipresse ----------
# Hantelbank Lehne 35°, Sitz 15°, in der Multipresse; Obergriff 65 cm. Die Führung hält die Stange senkrecht: Bahn über
# der oberen Brust unter dem Schlüsselbein (Brustpunkt wie #2919: 6 cm von den Schultergelenken zur Hüfte, 13 cm vor der
# Rumpfachse). Oben so hoch, wie beide Arme gestreckt reichen (Stangenmitte etwas nach links wie bp_level_top); unten
# Ellbogen unter den Händen.
ISM_DEG = 35
ISM_GX = 0.325


def ism_body():
    return CX['lying'](ISM_DEG, IBP2_PIVOT, feet_x=0.25)


def ism_ends():
    p = ism_body()
    H, S, u, n = HP['trunk_axes'](p)
    n = [0.0, -u[2], u[1]]
    low = [0.0] + [S[i] - IBP2_DOWN * u[i] + IBP2_FRONT * n[i] for i in (1, 2)]
    lo, hi = -0.03, 0.03
    for _ in range(30):
        dx = (lo + hi) / 2
        d = bp_reach(p, 'L', dx + ISM_GX, low[1]) - bp_reach(p, 'R', dx - ISM_GX, low[1])
        lo, hi = (dx, hi) if d > 0 else (lo, dx)
    top = [dx, low[1], min(bp_reach(p, 'L', dx + ISM_GX, low[1]), bp_reach(p, 'R', dx - ISM_GX, low[1]))]
    return p, top, low


_ISM_P, ISM_TOP, ISM_LOW = ism_ends()


def ism_pose(e):
    e = round(e, 4)
    bar = [ISM_TOP[0] * (1 - e), ISM_LOW[1], ISM_TOP[2] + (ISM_LOW[2] - ISM_TOP[2]) * e]
    return bp_arms(_ISM_P, bar, ISM_GX, ISM_LOW[1], low=ISM_LOW[2])


_ISM, _ISM_KEYS = _updown(ism_pose, 34, 5, 24)
_ISM['P'] = ism_pose(0.0)
_ISM_KEYS = _ISM_KEYS + [('P', 9)]
mv('ex-incline-smith-press', _ISM,
   ('Hantelbank Lehne 35°, Sitz 15° in der Multipresse: Gesäß in der Ecke, Rücken an der Lehne, Füße flach; Obergriff '
    '65 cm, Stange aus den Haken gedreht über der oberen Brust, Arme gestreckt.',
    {'O': 'Senken: Stange senkrecht in der Führung auf die obere Brust unter dem Schlüsselbein, Ellbogen unter den '
          'Händen.',
     'O2': 'Unten kurz.',
     'D44': 'Drücken: senkrecht nach oben, bis die Arme gestreckt sind; oben kurz halten.'},
    'Gesäß an der Lehne.',
    'Gesäß hebt; Hohlkreuz.'),
   seq_of(_ISM_KEYS),
   {'cam': [-2.4, -1.6, 1.5], 'target': [0.0, 0.25, 0.95], 'lens': 30},
   props=G.multipresse(round(ISM_LOW[1], 4), 'BB', scheiben=1) + G.hantelbank(ISM_DEG, 15, IBP2_PIVOT))


# ---------- #2982 Statisches Halten auf der Schrägbank ----------
# Wie #2970 (Lehne 30°, Obergriff quer, idb_*): aus dem gestreckten Arm (141 cm) senken bis die Ellbogen 90° gebeugt
# sind (Griffmitten 66 cm auseinander, Hanteln 111 cm über der oberen Brust), dort ruhig halten, dann hochdrücken.
ISH_LOW_X = 0.33
ISH_ENDS = idb_ends(_IDB_P, top_x=IDP_TOP_X, low_x=ISH_LOW_X, bend=90.0)


def ish_pose(e):
    return idb_arms(_IDB_P, ISH_ENDS, round(e, 4), neutral=False)


_ISH, _ISH_KEYS = _updown(ish_pose, 24, 82, 14)
mv('ex-incline-static-hold', _ISH,
   ('Hantelbank Lehne 30°, Sitz 15°: Gesäß in der Ecke, Rücken an der Lehne, Füße flach am Boden; zwei '
    '22-kg-Kurzhanteln im Obergriff quer über den Schultergelenken, Arme gestreckt (141 cm).',
    {'O': 'Senken, bis die Ellbogen 90° gebeugt sind (Hanteln 111 cm, Griffmitten 66 cm auseinander).',
     'O2': 'Halten: nichts bewegt sich.',
     'D109': 'Hochdrücken, bis die Arme gestreckt sind.'},
    'Alles im Halten.',
    'Hanteln sinken.'),
   seq_of(_ISH_KEYS),
   {'cam': [-2.6, 0.2, 1.10], 'target': [0.0, 0.35, 0.95], 'lens': 32},
   props=idb_props())


# ---------- #2983 Schrägbankdrücken (Kurzhanteln) ----------
# Gleiche Bewegung wie #2970 (idp_pose), aber nach der Beschreibung von unten begonnen: Drücken 1,0 s, oben 0,3 s,
# Senken 1,5 s, unten 0,2 s.
_INC, _INC_KEYS = _updown(lambda e: idp_pose(1.0 - e), 24, 7, 36)
_INC['P'] = idp_pose(1.0)
_INC_KEYS = _INC_KEYS + [('P', 5)]
mv('ex-incline', _INC,
   ('Hantelbank Lehne 30°, Sitz 15°: Gesäß in der Ecke, Rücken an der Lehne, Füße flach am Boden; zwei '
    '22-kg-Kurzhanteln im Obergriff quer neben der oberen Brust (96 cm, Griffmitten 74 cm auseinander), Ellbogen 120°.',
    {'O': 'Drücken nach oben, bis die Arme gestreckt über den Schultergelenken stehen (141 cm, Innenköpfe 10 cm).',
     'O2': 'Oben kurz halten.',
     'D38': 'Senken neben die obere Brust, Oberarme etwa 50° vom Rumpf.'},
    'Gesäß an der Lehne.',
    'Gesäß hebt; Hohlkreuz.'),
   seq_of(_INC_KEYS),
   {'cam': [-2.6, 0.2, 1.10], 'target': [0.0, 0.35, 0.95], 'lens': 32},
   props=idb_props())


# ---------- #2984 Isometrisches Brustpressen ----------
# Stand, Handflächen vor dem Brustbein aneinander (Griffmitten 4 cm auseinander, 32 cm vor den Schultergelenken,
# Griffmitte 130 cm), Finger nach oben; Ellbogen seitlich-vorn auf 136 cm (um 77° gebeugt). Gepresst wird ohne
# Bewegung; beim Lösen gehen die Hände 3 cm auseinander, die Ellbogen sinken auf 129 cm.
ICS2_FEET = {'L': (0.125, 0.0), 'R': (-0.125, 0.0)}
ICS2_HY, ICS2_HZ, ICS2_GX = 0.32, 1.30, 0.02


def ics2_palm(p, sd):
    """Normale der Handfläche (Welt) über Fingerrichtung und Achse Zeigefinger → kleiner Finger."""
    sx = 1 if sd == 'L' else -1
    W, T = fk(p, ROOT0)['hand' + sd]
    fd = [T[i] - W[i] for i in range(3)]
    a = dbb_axis(p, sd)
    n = [fd[1] * a[2] - fd[2] * a[1], fd[2] * a[0] - fd[0] * a[2], fd[0] * a[1] - fd[1] * a[0]]
    m = math.sqrt(sum(c * c for c in n))
    return [-sx * c / m for c in n]


def ics2_pose(r):
    """r = 0 gepresst, 1 gelöst."""
    from ablauf_lib import hand_to, turn_about
    p = CX['stand'](0.0, ICS2_FEET, 5.0)
    for sd, sx in (('L', 1), ('R', -1)):
        p = hand_to(p, sd, [sx * (ICS2_GX + 0.015 * r), -ICS2_HY, ICS2_HZ - 0.01 * r],
                    [sx, 0.6, 0.8 - 0.35 * r], hand=[0, 0, 1])
        best = min((abs(ics2_palm(turn_about(p, ['hand' + sd], [0, 0, 1], d / 2), sd)[0] + sx), d / 2)
                   for d in range(-80, 81))[1]
        p = turn_about(p, ['hand' + sd], [0, 0, 1], best)
    return p


_ICS2_P, _ICS2_R = ics2_pose(0.0), ics2_pose(1.0)
_ICS2, _ICS2_KEYS = timed([(0, 'A', _ICS2_P), (96, 'O', _ICS2_P), (108, 'L', _ICS2_R)], 120)
mv('ex-isometric-chest-squeezes', _ICS2,
   ('Stand, Fersen 25 cm, Knie locker, Rumpf aufrecht; Handflächen vor dem Brustbein aneinander (Griffmitte 130 cm, '
    '32 cm vor den Schultergelenken), Finger nach oben, Ellbogen seitlich auf 136 cm.',
    {'O': 'Mit voller Kraft gegeneinanderdrücken, nichts bewegt sich.',
     'L': 'Lösen: Hände 3 cm auseinander, Ellbogen sinken auf 129 cm.'},
    'Alles.',
    'Hände wandern zur Seite.'),
   seq_of(_ICS2_KEYS),
   {'cam': [-1.1, -1.9, 1.30], 'target': [0.0, -0.1, 1.20], 'lens': 40})


# ---------- #2985 Isometric Wipers ----------
# Breiter Liegestütz (Handmitten 95 cm, Hände flach fest am Boden, Sprunggelenke fest). Oben: Brett 17,1° mit beiden
# Armen gerade gestreckt (Schultergelenke 47 cm). Zur Seite dreht die gerade Körperlinie um die Hochachse durch die
# Fußmitte und sinkt dabei: der rechte Ellbogen beugt bis 90°, der linke Arm bleibt gestreckt. Weiter als 6,8° (Schulter-
# mitte 15 cm nach rechts, Brett 13°, Schultergelenke 38 cm) reicht der gestreckte linke Arm nicht mehr zur Hand.
IWP_HX = 0.475
IWP_LX = 0.01             # linke Hand 1 cm weiter außen: der linke Arm des Modells ist etwas länger (sonst oben 17°)
IWP_TOP = 17.11            # Bisektion: Ellbogen 3° mittig
IWP_LOW, IWP_PSI = 13.0, 6.6    # Bisektion (6,84°) mit Rand: gestreckter Arm gerade noch an der Hand bei Brett 13°


def iwp_pose(e, side):
    """e = 0 mittig oben, 1 zur Seite side (−1 rechts, +1 links) gesenkt; Füße und Hände bleiben."""
    import lib
    import ablauf_anti_extension as A
    from ablauf_carry import palm
    e = round(e, 4)
    a = IWP_TOP + (IWP_LOW - IWP_TOP) * e
    p = A.pike(a, 0, head=90 - a + 12)
    m0 = [(joint(p, 'footL')[i] + joint(p, 'footR')[i]) / 2 for i in range(2)]
    q = lib.tilt(p, gz=side * IWP_PSI * e)
    m1 = [(joint(q, 'footL')[i] + joint(q, 'footR')[i]) / 2 for i in range(2)]
    q = dict(q, dx=q.get('dx', 0.0) + m0[0] - m1[0], dy=q.get('dy', 0.0) + m0[1] - m1[1])
    for sd, sx in (('L', 1), ('R', -1)):
        q = palm(q, sd, sx * IWP_HX + (IWP_LX if sd == 'L' else 0.0), JP['DP_HY'], up=0.0)
    return q


def iwp_poses():
    keys = [(0, 'A', iwp_pose(0, -1))]
    for side, t0, n in ((-1, 0, 'R'), (1, 60, 'L')):
        for f in (6, 12, 18, 24):
            keys.append((t0 + f, '%s%d' % (n, f), iwp_pose(0.5 - 0.5 * math.cos(math.pi * f / 29), side)))
        keys.append((t0 + 29, n, iwp_pose(1, side)))
        keys.append((t0 + 38, n + '2', iwp_pose(1, side)))
        for f in (43, 48, 53):
            keys.append((t0 + f, '%sU%d' % (n, f), iwp_pose(0.5 + 0.5 * math.cos(math.pi * (f - 38) / 22), side)))
        if n == 'R':
            keys.append((60, 'M', iwp_pose(0, -1)))
    return timed(keys, 120)


_IWP, _IWP_KEYS = iwp_poses()
mv('ex-isometric-wipers', _IWP,
   ('Breiter Liegestütz: Hände flach, Handmitten 95 cm auseinander, Finger nach vorn; auf den Fußballen, Körper gerade, '
    'beide Arme gestreckt (Brett 17°, Schultergelenke 47 cm).',
    {'R': 'Nach rechts: Körperlinie dreht um die Füße 7° nach rechts und sinkt, rechter Ellbogen 90°, linker Arm '
          'gestreckt; Schultermitte 15 cm nach rechts, Schultergelenke 38 cm.',
     'R2': 'Halten.',
     'M': 'Über die Mitte zurück nach oben.',
     'L': 'Nach links: gespiegelt, linker Ellbogen 90°, rechter Arm gestreckt.',
     'L2': 'Halten.'},
    'Füße, Hände, Körperlinie.',
    'Hüfte dreht.'),
   seq_of(_IWP_KEYS),
   {'cam': [-0.5, -3.3, 1.35], 'target': [0.0, -0.75, 0.25], 'lens': 32})


# ---------- #2986 Knie-Liegestütz ----------
# Kniegelenke fest 6 cm über der Matte (anti_extension.kneel), Oberschenkel und Rumpf eine Linie (Brettwinkel alpha über
# der Waagerechten, Drehpunkt Knie), Unterschenkel 40° nach hinten oben angehoben, Füße gestreckt. Hände flach
# (carry.palm) 76 cm vor den Knien, Handmitten 60 cm auseinander (links 2 cm weiter außen: der linke Arm des Modells ist
# etwas länger). Oben gestreckte Arme (Bisektion: 33,35°), unten Schultergelenke 31 cm, Brust 8 cm über dem Boden
# wie bei #2936 (17,00°).
AE = _load('ablauf_anti_extension')
KPU_SHIN = [0.0, 0.77, 0.64]
KPU_FOOT = [0.0, 0.55, 0.83]
KPU_HY = 0.7618
KPU_TOP, KPU_LOW = 33.348, 17.004


def kpu_pose(alpha):
    from ablauf_carry import palm
    p = AE['kneel'](90 - alpha, 90 - alpha, head=90 - alpha + 12, shin=KPU_SHIN, foot=KPU_FOOT)
    for sd, x in (('L', 0.32), ('R', -0.30)):
        p = palm(p, sd, x, KPU_HY)
    return p


def _kpu(e):
    return kpu_pose(KPU_TOP + (KPU_LOW - KPU_TOP) * round(e, 4))


_KPU, _KPU_KEYS = _updown(_kpu, 29, 5, 19)
_KPU['P'] = _kpu(0.0)
_KPU_KEYS = _KPU_KEYS + [('P', 5)]
mv('ex-knee-pushup', _KPU,
   ('Knie-Liegestütz auf der Matte: Knie hüftbreit am Boden, Unterschenkel angehoben, Füße gestreckt; Knie, Hüfte und '
    'Schultern eine Linie (33° über der Waagerechten, Hüftgelenke 32 cm); Hände flach 60 cm auseinander unter den '
    'Schultern, Arme gestreckt (Schultergelenke 56 cm).',
    {'O': 'Senken als Brett um die Knie, Ellbogen 45° vom Rumpf nach hinten außen, bis die Brust 8 cm über dem Boden ist '
          '(Schultergelenke 31 cm).',
     'O2': 'Unten kurz halten.',
     'D38': 'Drücken bis zur Streckung.',
     'P': 'Oben kurz halten.'},
    'Körperlinie, Füße, Kopf in Verlängerung.',
    'Hüfte hängt durch oder geht hoch; Ellbogen 90° seitlich; halber Weg.'),
   seq_of(_KPU_KEYS),
   {'cam': [-2.4, -1.0, 0.55], 'target': [0.0, -0.40, 0.30], 'lens': 32},
   props=[G.matte((0.0, -0.20), laengs='y')])


# ---------- #2987 Larsen Press ----------
# Bankdrücken wie #2917 (Oberkörper aus bp_body, Rack, J-Bahn, beide Arme oben gestreckt über bp_bar_level), aber die
# Beine gestreckt und frei schwebend, Fersen zusammen. Damit die gestreckten Beine von den Hüftgelenken (54 cm) bis
# 15 cm über den Boden schräg abfallen können, endet das Polster knapp vor den Hüftgelenken (Gesäß liegt am Fußende der
# Bank auf); bei der üblichen Lage stieße der Oberschenkel in die Polsterkante.
LSP_GX = 0.31
LSP_ANKLE_Z = 0.215          # Sprunggelenke; die Fersen schweben dann etwa 15 cm über dem Boden
LSP_ANKLE_X = 0.05           # Fersen zusammen
LSP_PAD_END = -0.06          # Fußende des Polsters vor den Hüftgelenken


def lsp_body():
    from lib import _blen
    from ablauf_lib import ankle_to
    p = bp_body()
    for sd, sx in (('L', 1), ('R', -1)):
        H = joint(p, 'thigh' + sd)
        L = _blen('thigh' + sd) + _blen('shin' + sd) - 1e-4
        dz = H[2] - LSP_ANKLE_Z
        dx = sx * LSP_ANKLE_X - H[0]
        dy = math.sqrt(L * L - dz * dz - dx * dx)
        p = ankle_to(p, sd, [sx * LSP_ANKLE_X, H[1] - dy, LSP_ANKLE_Z], pole=(0.0, -0.3, 1.0))
        p['foot' + sd] = dir_to('foot' + sd, [0.0, -math.cos(math.radians(30)), math.sin(math.radians(30))])  # locker, Zehen 30° hoch
    return p


_LSP_P = lsp_body()
LSP_YB = bp_bottom_y(_LSP_P, LSP_GX)


def lsp_pose(e):
    e = round(e, 4)
    return bp_arms(_LSP_P, bp_bar_level(_LSP_P, LSP_GX, e, yb=LSP_YB), LSP_GX, LSP_YB)


def lsp_props():
    H = joint(_LSP_P, 'thighR')
    rack_y = bp_top(_LSP_P, LSP_GX)[1] + 0.12
    return (G.rack(0.0, round(rack_y, 4), haken=BP_HOOK, ablage=0.60)
            + G.flachbank(0.0, round(H[1] + LSP_PAD_END + 0.61, 4), oben=BP_BENCH)
            + G.langhantel('BB', scheibe=HP['BR_PLATE']))


_LSP, _LSP_KEYS = _updown(lsp_pose, 34, 5, 24)
_LSP['P'] = lsp_pose(0.0)
_LSP_KEYS = _LSP_KEYS + [('P', 9)]
mv('ex-larsen-press', _LSP,
   ('Rückenlage auf der Flachbank im Rack, Gesäß am Fußende des Polsters; Beine gestreckt und frei schwebend, Fersen '
    'zusammen etwa 15 cm über dem Boden; Obergriff 62 cm, Stange 60 kg ausgehoben über den Schultergelenken, Arme '
    'gestreckt.',
    {'O': 'Senken: Stange leicht schräg zur unteren Brust (68 cm), Unterarme senkrecht.',
     'O2': 'Kurzer Kontakt ohne Abfedern.',
     'D44': 'Drücken: Stange schräg zurück über die Schultergelenke, Arme gestreckt.'},
    'Beine schweben ruhig, Gesäß auf der Bank.',
    'Beine schwingen; Brücke.'),
   seq_of(_LSP_KEYS),
   {'cam': [-2.3, -1.8, 1.5], 'target': [0.0, 0.05, 0.65], 'lens': 30},
   props=lsp_props())


# ---------- #2988 Floor Press mit übergeschlagenem Bein ----------
# Wie #2914 mit einer Kettlebell rechts. Das Becken dreht 30° um die Längsachse nach links (das rechte Hüftgelenk steht
# 7 cm über dem linken), der Rücken bleibt flach auf der Matte; das linke Bein liegt gestreckt am Boden, das rechte
# gestreckt darüber, das rechte Sprunggelenk liegt auf dem linken. Mehr als 30° verdreht die Lendenwirbelsäule bei
# flachem Oberkörper zu stark.
LOF_ROLL, LOF_PITCH = 30.0, -12.5
LOF_OVER = 0.11                          # rechtes Sprunggelenk über dem linken
LOF_HEEL = 0.07                          # linkes Sprunggelenk (Ferse am Boden)


def lof_body():
    import lib
    from lib import _angles, _matrix, _mul, _rx
    from ablauf_lib import ankle_to
    p0 = afp_body()
    q = lib.tilt(p0, gy=LOF_ROLL)
    for b in ('spine', 'chest', 'upperchest', 'neck', 'head', 'clavL', 'clavR', 'upperarmL', 'upperarmR',
              'forearmL', 'forearmR', 'handL', 'handR'):
        if b in p0:
            q[b] = p0[b]
        else:
            q.pop(b, None)
    q['root'] = _angles('root', _mul(_rx(math.radians(LOF_PITCH)), _matrix('root', q['root'])))
    L = CA['_leg_len']('L') if '_leg_len' in CA else 0.849
    HL = joint(q, 'thighL')
    dz = LOF_HEEL - HL[2]
    dl = [0.06, -math.sqrt(L * L - dz * dz - 0.06 ** 2), dz]
    dl = [c / L for c in dl]
    for b in ('thighL', 'shinL'):
        q[b] = dir_to(b, dl)
    from lib import fk
    A = fk(q, ROOT0)['shinL'][1]
    R = joint(q, 'thighR')
    d = [A[0] - R[0], A[1] + 0.06 - R[1], A[2] + LOF_OVER - R[2]]
    n = math.sqrt(sum(c * c for c in d))
    d = [c / n for c in d]
    q['thighR'] = dir_to('thighR', d)
    q['shinR'] = dir_to('shinR', d)
    for b, v in (('footL', dl), ('footR', d)):
        up = [0.0, 0.0, 1.0]
        k = sum(up[i] * v[i] for i in range(3))
        u = [up[i] - k * v[i] for i in range(3)]
        m = math.sqrt(sum(c * c for c in u))
        q[b] = dir_to(b, [0.35 * v[i] + 0.94 * u[i] / m for i in range(3)])
    return q


LOF_BODY = lof_body()


def lof_pose(e):
    p = afp_arm(erk_left(dict(LOF_BODY)), 'R', round(e, 4))
    return afp_bell(p, 'R', 'KR')


def lof_poses():
    dn = lambda t: 0.5 - 0.5 * math.cos(math.pi * t)
    keys = [(0, 'A', lof_pose(0.0))]
    keys += [(f, 'S%d' % f, lof_pose(dn(f / 34))) for f in (8, 17, 26)]
    keys += [(34, 'U', lof_pose(1.0)), (44, 'U2', lof_pose(1.0))]
    keys += [(f, 'D%d' % f, lof_pose(dn(1 - (f - 44) / 24))) for f in (50, 56, 62)]
    keys.append((68, 'O', lof_pose(0.0)))
    return timed(keys, 72)


_LOF, _LOF_KEYS = lof_poses()
mv('ex-leg-over-floor-press', _LOF,
   ('Rückenlage auf der Matte, Rücken flach; linkes Bein gestreckt am Boden, rechtes Bein gestreckt darüber geschlagen '
    '(Sprunggelenk auf dem linken), Becken 30° nach links gedreht (rechtes Hüftgelenk 7 cm höher); Kettlebell 16 kg rechts im Neutralgriff, '
    'Arm gestreckt senkrecht über der Schulter (Griff 73 cm); linker Arm gestreckt seitlich am Boden.',
    {'U': 'Gesenkt: rechter Oberarm 45° vom Rumpf am Boden, Unterarm senkrecht.',
     'U2': 'Oberarm ruht kurz am Boden, keine Federung.',
     'O': 'Wieder gestreckt oben.'},
    'Füße, Becken, Rücken, linker Arm.',
    'Ellbogen prallen auf.'),
   seq_of(_LOF_KEYS),
   {'cam': [-1.9, -1.2, 0.9], 'target': [0.0, 0.30, 0.25], 'lens': 35},
   props=[G.matte((0.0, 0.35), laengs='y')] + HP['kr_props'](('KR',), OL['KB_YELLOW']))


# ---------- #2989 Brustpresse an der Hebelmaschine (geraete.hebel_brustpresse, #1895) ----------
# Sitz wie #2934 (40 cm, Lehne 10° zurück, Schultergelenke 100 cm); Griffe hinten neben der unteren Brust (87 cm, 24 cm
# neben der Mitte). Sehne waagerecht nach vorn und zueinander (vorn 15 cm neben der Mitte), bis die Ellbogen 10°
# gebeugt sind (Bisektion). Jeder Griff läuft auf einem Kreis (Hebel LCP_R) um ein Lager senkrecht über der Mitte der
# Sehne (über dem Kopf), 22 cm nach außen versetzt: flacher Bogen, in der Mitte etwas tiefer.
LCP_X0, LCP_X1 = 0.24, 0.15
LCP_R, LCP_EXT = 0.95, 0.30


def lcp_line(s):
    return [0.0, CPM_Y0 - s, CPM_Z]


def lcp_travel():
    p = cpm_body()

    def put(s):
        g = lcp_line(s)
        q = p
        for sd, sx in (('L', 1), ('R', -1)):
            q = CA['arm_exact'](q, sd, [sx * LCP_X1, g[1], g[2]], [sx, 0.3, -1.0])
        w = messung.winkel(q, ROOT0)[0]
        return max(w['ellbogenR'], w['ellbogenL'])
    lo, hi = 0.0, 0.9
    for _ in range(25):
        s = (lo + hi) / 2
        lo, hi = (s, hi) if put(s) > 10 else (lo, s)
    return round(s, 4)


LCP_S = lcp_travel()


def lcp_pivot(sx):
    a = [sx * LCP_X0] + lcp_line(0.0)[1:]
    b = [sx * LCP_X1] + lcp_line(LCP_S)[1:]
    v = [b[i] - a[i] for i in range(3)]
    c = math.sqrt(sum(x * x for x in v)) / 2
    m = [(a[i] + b[i]) / 2 for i in range(3)]
    h = math.sqrt(LCP_R ** 2 - c * c)
    return [m[0], m[1], m[2] + h], a, b


def lcp_bearing(sx):
    P, a, b = lcp_pivot(sx)
    ax = [b[1] - a[1], -(b[0] - a[0])]
    m = math.hypot(*ax)
    ax = [ax[0] / m, ax[1] / m]
    if ax[0] * sx < 0:
        ax = [-ax[0], -ax[1]]
    return [P[0] + 0.22 * ax[0], P[1] + 0.22 * ax[1], P[2]]


def lcp_grip(sx, e):
    P, a, b = lcp_pivot(sx)
    ra = [a[i] - P[i] for i in range(3)]
    rb = [b[i] - P[i] for i in range(3)]
    ang = math.acos(max(-1.0, min(1.0, sum(ra[i] * rb[i] for i in range(3)) / LCP_R ** 2)))
    t = ang * e
    s0, s1 = math.sin(ang - t) / math.sin(ang), math.sin(t) / math.sin(ang)
    return [P[i] + s0 * ra[i] + s1 * rb[i] for i in range(3)]


def lcp_horn(sx, g):
    B = lcp_bearing(sx)
    d = [B[i] - g[i] for i in range(3)]
    m = math.sqrt(sum(x * x for x in d))
    return [B[i] + LCP_EXT * d[i] / m for i in range(3)]


def lcp_pose(e):
    e = round(e, 4)
    p = cpm_body()
    pts = {}
    for sd, sx in (('L', 1), ('R', -1)):
        g = lcp_grip(sx, e)
        pole = [sx, 0.6 * (1 - e) + 0.3 * e, -0.6 * (1 - e) - 1.0 * e]
        p = CA['arm_exact'](p, sd, g, pole)
        h = lcp_horn(sx, g)
        pts.update({'G%sx' % sd: g[0], 'G%sy' % sd: g[1], 'G%sz' % sd: g[2],
                    'H%sx' % sd: h[0], 'H%sy' % sd: h[1], 'H%sz' % sd: h[2]})
    p = CA['twist_arms'](p, -90)
    return dict(p, **pts)


_LCP, _LCP_KEYS = _updown(lcp_pose, 24, 5, 38)
_LCP['P'] = lcp_pose(0.0)
_LCP_KEYS = _LCP_KEYS + [('P', 5)]
mv('ex-leverage-chest-press', _LCP,
   ('Hebelmaschine Brustpresse mit je einer 20-kg-Scheibe: Sitz 40 cm, Rücken an der Lehne (10° zurück); Obergriff an '
    'den waagerechten Griffen neben der unteren Brust (87 cm, 24 cm neben der Mitte), Ellbogen hinten außen.',
    {'O': 'Drücken: Griffe im flachen Bogen nach vorn und zueinander (vorn 15 cm neben der Mitte), bis die Ellbogen '
          '10° gebeugt sind.',
     'O2': 'Kurz halten.',
     'D37': 'Zurück, bis die Griffe neben der Brust sind; Scheiben setzen nicht ab.'},
    'Rücken an der Lehne, Schultern.',
    'Schultern rollen nach vorn; Ellbogen durchgestreckt.'),
   seq_of(_LCP_KEYS),
   {'cam': [-2.7, -0.7, 1.35], 'target': [0.0, -0.25, 0.95], 'lens': 32},
   props=G.hebel_brustpresse(0.0, CPM_SEAT, cpm_back(), 10.0,
                             {'L': [round(v, 4) for v in lcp_bearing(1)],
                              'R': [round(v, 4) for v in lcp_bearing(-1)]}))


# ---------- #2990 Negativ-Brustpresse an der Hebelmaschine ----------
# Gleiche Übung wie #2967: Bewegung und Gerät unverändert übernommen.
mv('ex-leverage-decline-chest-press', _HSD,
   ('Negativ-Brustpresse an der Hebelmaschine, je Arm eine 20-kg-Scheibe: Sitz 40 cm, Füße flach, Polster über den '
    'Knien; Kopf, Schultern und Gesäß an der 10° geneigten Lehne; Obergriff neben der unteren Brust (87 cm).',
    {'O': 'Drücken: Griffe nach vorn unten (20° fallend) und zueinander, bis die Arme fast gestreckt sind (Ellbogen '
          '10°).',
     'O2': 'Kurz halten.',
     'D37': 'Zurück, bis die Griffe neben der Brust sind; Scheiben setzen nicht ab.'},
    'Rücken an der Lehne, Schultern.',
    'Schultern rollen nach vorn; Ellbogen durchgestreckt.'),
   seq_of(_HSD_KEYS),
   {'cam': [-2.7, -0.7, 1.35], 'target': [0.0, -0.25, 0.95], 'lens': 32},
   props=G.hebel_brustpresse_negativ(0.0, CPM_SEAT, cpm_back(), 10.0,
                                     {'L': [round(v, 4) for v in hsd_bearing(1)],
                                      'R': [round(v, 4) for v in hsd_bearing(-1)]}, knie=hsd_knee()))


# ---------- #2991 Schräge Brustpresse an der Hebelmaschine ----------
# Sitz, Haltung und Griffbahn wie #2972 (icm_*): Griffe neben der oberen Brust (92 cm), Kreisbogen 30° nach vorn oben
# und zueinander um je ein Lager oben über dem Kopf (175 cm), bis der Ellbogen 10° gebeugt ist. Statt des Stapels trägt
# jeder Hebel 30 % des Wegs vom Griff zum Lager ein Scheibenhorn mit einer 20-kg-Scheibe, die mit dem Hebel steigt.
LIC_HORN = 0.30


def lic_horn(sx, g):
    A = icm_bearing(sx)
    s = [g[0] + sx * 0.11, g[1], g[2]]
    return [s[i] + LIC_HORN * (A[i] - s[i]) for i in range(3)]


def lic_pose(e):
    q = icm_pose(e)
    q = {k: v for k, v in q.items() if not k.startswith('STK')}
    for sd, sx in (('L', 1), ('R', -1)):
        h = lic_horn(sx, icm_grip(sx, round(e, 4)))
        q.update({'H%sx' % sd: h[0], 'H%sy' % sd: h[1], 'H%sz' % sd: h[2]})
    return q


_LIC, _LIC_KEYS = _updown(lic_pose, 24, 5, 38)
_LIC['P'] = lic_pose(0.0)
_LIC_KEYS = _LIC_KEYS + [('P', 5)]
mv('ex-leverage-incline-chest-press', _LIC,
   ('Schräge Brustpresse an der Hebelmaschine, je Hebel eine 20-kg-Scheibe: Sitz 40 cm, Füße flach, Rücken an der '
    '10° geneigten Lehne, Schulterblätter zurück; Obergriff an den waagerechten Griffen neben der oberen Brust (92 cm), '
    'Ellbogen außen.',
    {'O': 'Drücken: Griffe im Bogen 30° nach vorn oben und zueinander, bis die Arme fast gestreckt sind (Ellbogen 10°).',
     'O2': 'Vorn kurz halten.',
     'D37': 'Zurück, bis die Griffe neben der Brust sind; Scheiben setzen nicht ab.'},
    'Rücken an der Lehne, Schultern.',
    'Schultern rollen nach vorn; Ellbogen durchgestreckt.'),
   seq_of(_LIC_KEYS),
   {'cam': [-1.2, -2.9, 1.45], 'target': [0.0, -0.10, 0.95], 'lens': 30},
   props=G.hebel_brustpresse_schraeg(0.0, CPM_SEAT, cpm_back(), 10.0,
                                     {'L': [round(v, 4) for v in icm_bearing(1)],
                                      'R': [round(v, 4) for v in icm_bearing(-1)]}))


# ---------- #2992 Bankdrücken an der Maschine ----------
# Gleiche Brustpresse und gleicher Ablauf wie #2934/#2935 (cpm_*): Sitz 40 cm, Griffe 87 cm neben der Brust statt 115 cm
# (sonst Sitz 70 cm, Füße in der Luft), nach vorn innen bis Ellbogen 10°, 45 cm vor der Brust (nicht 55 cm).
mv('ex-machine-bench-press', _CPM,
   ('Brustpresse: Sitz 40 cm, Füße flach, Rücken an der 10° geneigten Lehne, Schulterblätter zurück, Brust gehoben; '
    'Griffe neben der Brust (87 cm), Ellbogen 45° vom Rumpf.',
    {'O': 'Drücken: Griffe nach vorn, bis die Arme fast gestreckt sind (Ellbogen 10°), 45 cm vor der Brust.',
     'O2': 'Vorn kurz halten.',
     'D37': 'Zurück, bis die Griffe neben der Brust sind; Stapel setzt nicht ab.'},
    'Rücken an der Lehne, Schultern.',
    'Schultern rollen nach vorn; Ellbogen durchgestreckt.'),
   seq_of(_CPM_KEYS),
   {'cam': [-2.6, -0.9, 1.30], 'target': [0.0, -0.10, 0.90], 'lens': 32},
   props=G.brustpresse(0.0, CPM_SEAT, cpm_back(), 10.0,
                       {'L': [round(v, 4) for v in cpm_bearing(1)], 'R': [round(v, 4) for v in cpm_bearing(-1)]}))
# ---------- #2993 Nackendrücken ----------
# Gleicher Ablauf wie das Guillotine-Bankdrücken (#2918): Obergriff 80 cm, Stange 110 cm über den Schultergelenken,
# im leichten Bogen 4 cm Richtung Kopf bis über den Hals (64 cm), Oberarme 85° abgespreizt, Ellbogen 32 cm.
mv('ex-neck-press', _GBP[0],
   ('Rückenlage auf der Flachbank im Rack: Hinterkopf, Schulterblätter und Gesäß auf dem Polster, Füße flach, Knie 85°; '
    'Langhantel 30 kg im Obergriff 80 cm, Arme gestreckt senkrecht über den Schultergelenken (Stange 110 cm).',
    {'O': 'Senken: Stange im leichten Bogen 4 cm Richtung Kopf bis über den Hals (64 cm), Ellbogen außen, '
          '12 cm unter Bankhöhe.',
     'O2': 'Kurz unten, ohne Abfedern.',
     'D44': 'Drücken: Stange im Bogen zurück über die Schultergelenke, Arme gestreckt.',
     'P': 'Oben.'},
    'Gesäß auf der Bank, Füße, Schulterblätter.',
    'Stange berührt den Hals; Gesäß hebt ab; Ellbogen 90° abgespreizt.'),
   seq_of(_GBP[1]),
   {'cam': [-1.7, -1.3, 1.45], 'target': [0.0, 0.45, 0.62], 'lens': 32},
   props=G.flachbank(0.0, 0.30) + G.rack(0.0, round(GBP_BAR0[1] + 0.10, 3), haken=round(GBP_BAR0[2] - 0.084, 3),
                                         ablage=0.55) + G.langhantel('BB'))


# ---------- #2994 Einarmiges Kurzhantel-Bankdrücken ----------
# Rückenlage wie #2940 (bp_body, dbb_*), aber nur rechts eine 22-kg-Kurzhantel (Bahn wie #2940: oben gestreckt über
# der Schulter, unten Griffmitte 30 cm rechts der Mitte auf 70 cm neben der Brust, Unterarm senkrecht). Die linke Hand
# hält den linken Bankrand neben der Taille (Griff 1 cm außerhalb des Polsters, 2 cm unter der Polsteroberkante),
# Ellbogen seitlich nach unten; sie bleibt ruhig.
OAB_LEFT = (0.155, 0.20, BP_BENCH - 0.02)


def oab_left(p):
    return CA['arm_exact'](p, 'L', list(OAB_LEFT), [1.0, 0.0, -0.6])


_OAB_P = oab_left(bp_body())


def oab_pose(e):
    e = round(e, 4)
    return dbb_arms(_OAB_P, DBB_ENDS, e, sides='R')


def oab_props(p):
    head = joint(p, 'head')
    return (G.flachbank(0.0, round(head[1] + 0.25 - 0.61, 4), oben=BP_BENCH)
            + CA['db_in_hand']('R', total=DBB_LEN, head=DBB_HEAD, r_head=DBB_RHEAD))


_OAB, _OAB_KEYS = _updown(oab_pose, 34, 5, 24)
_OAB['P'] = oab_pose(0.0)
_OAB_KEYS = _OAB_KEYS + [('P', 9)]
mv('ex-one-arm-dumbbell-bench-press', _OAB,
   ('Rückenlage auf der Flachbank (44 cm), Füße flach, Knie 90°; eine 22-kg-Kurzhantel rechts im Obergriff über der '
    'rechten Schulter, Arm gestreckt, Hantelachse quer; die linke Hand hält den linken Bankrand neben der Taille.',
    {'O': 'Senken im Bogen nach außen unten neben die Brust (70 cm, Griffmitte 30 cm rechts der Mitte), Ellbogen '
          '45–60° abgespreizt, Unterarm senkrecht; der Rumpf bleibt flach.',
     'O2': 'Unten kurz halten, Dehnung in der Brust.',
     'D44': 'Drücken im Bogen nach oben innen, bis der Arm gestreckt ist.'},
    'Gesäß, Füße, Rumpf, linke Hand am Bankrand.',
    'Rumpf dreht zur Hantel; Ellbogen 90°.'),
   seq_of(_OAB_KEYS),
   {'cam': [-2.0, -1.9, 1.5], 'target': [0.0, 0.30, 0.75], 'lens': 32},
   props=oab_props(_OAB_P))


# ---------- #2995 Einarmiger Floor Press ----------
# Rückenlage auf der Matte wie #2914 (afp_body, Schultergelenke 12 cm, Knie gebeugt, Füße flach); leere Langhantel 20 kg
# (ohne Scheiben), rechts mittig im Obergriff, Stange quer. Bahn des rechten Arms wie #2914 (afp_arm): oben gestreckt
# senkrecht über dem Schultergelenk, unten liegt der Oberarm 45° vom Rumpf auf der Matte (Ellbogengelenk 6 cm hoch),
# Unterarm senkrecht, Griffmitte über dem Ellbogen. Die linke Hand liegt flach am Boden neben der Hüfte, 30 cm links der
# Mitte, und bleibt ruhig.
OAF_LEFT = (0.30, None, 0.03)


def oaf_left(p):
    hip = joint(p, 'thighL')
    return CA['arm_exact'](p, 'L', [OAF_LEFT[0], round(hip[1] - 0.05, 4), OAF_LEFT[2]], [1.0, 0.0, 0.3])


_OAF_P = oaf_left(afp_body())


def oaf_grip(p):
    from lib import fk
    h, t = fk(p, ROOT0)['handR']
    return [h[i] + 0.45 * (t[i] - h[i]) for i in range(3)]


def oaf_pose(e):
    p = afp_arm(_OAF_P, 'R', round(e, 4))
    g = oaf_grip(p)
    return dict(p, BBx=g[0], BBy=g[1], BBz=g[2])


_OAF, _OAF_KEYS = _updown(oaf_pose, 34, 10, 24)
_OAF['P'] = oaf_pose(0.0)
_OAF_KEYS = _OAF_KEYS + [('P', 4)]
mv('ex-one-arm-floor-press', _OAF,
   ('Rückenlage auf der Matte, Knie gebeugt, Füße flach; leere Langhantel 20 kg mittig in der rechten Hand im '
    'Obergriff, Stange quer, Arm gestreckt senkrecht über dem rechten Schultergelenk; die linke Hand liegt flach am '
    'Boden neben der Hüfte.',
    {'O': 'Senken, bis der rechte Oberarm 45° vom Rumpf auf der Matte liegt; Unterarm senkrecht, Stange über der '
          'unteren Brust.',
     'O2': 'Oberarm ruht entspannt am Boden, keine Federung.',
     'D49': 'Drücken: Stange zurück senkrecht über das Schultergelenk, ohne Kippen.'},
    'Füße, Rücken, linke Hand am Boden.',
    'Ellbogen prallen auf; Stange kippt.'),
   seq_of(_OAF_KEYS),
   {'cam': [-2.0, -1.4, 1.1], 'target': [0.0, 0.30, 0.30], 'lens': 32},
   props=[G.matte((0.0, 0.35), laengs='y')] + G.langhantel('BB', scheibe=None))


# ---------- #2996 Einarmiger Kettlebell-Floor-Press ----------
# Wie #2914 (afp_body, Schultergelenke 12 cm, Knie gebeugt, Füße flach), nur rechts eine Kettlebell 16 kg; der linke
# Arm liegt gestreckt am Boden, 45° vom Rumpf zu den Füßen hin (Hand 7 cm hoch). Senken 1,4 s, Ruhe 0,4 s, Drücken
# 1,0 s, oben 0,2 s.
OKF_ABD = 45.0


def okf_left(p):
    S = joint(p, 'upperarmL')
    L = CA['_arm_len']('L') - 1e-4
    z = 0.07
    h = math.sqrt(L * L - (S[2] - z) ** 2)
    a = math.radians(OKF_ABD)
    return CA['arm_exact'](p, 'L', [S[0] + h * math.sin(a), S[1] - h * math.cos(a), z], [0.0, 0.0, 1.0])


OKF_BODY = okf_left(afp_body())


def okf_pose(e):
    p = afp_arm(dict(OKF_BODY), 'R', round(e, 4))
    return afp_bell(p, 'R', 'KR')


def okf_poses():
    dn = lambda t: 0.5 - 0.5 * math.cos(math.pi * t)
    keys = [(0, 'A', okf_pose(0.0))]
    keys += [(f, 'S%d' % f, okf_pose(dn(f / 34))) for f in (8, 17, 26)]
    keys += [(34, 'U', okf_pose(1.0)), (44, 'U2', okf_pose(1.0))]
    keys += [(f, 'D%d' % f, okf_pose(dn(1 - (f - 44) / 24))) for f in (50, 56, 62)]
    keys.append((68, 'O', okf_pose(0.0)))
    return timed(keys, 72)


_OKF, _OKF_KEYS = okf_poses()
mv('ex-one-arm-kettlebell-floor-press', _OKF,
   ('Rückenlage auf der Matte, Knie gebeugt, Füße flach; Kettlebell 16 kg rechts im Neutralgriff, Kugel außen auf dem '
    'Unterarm, Arm gestreckt senkrecht über der Schulter (Griff 73 cm); linker Arm gestreckt 45° seitlich am Boden.',
    {'U': 'Gesenkt: rechter Oberarm 45° vom Rumpf am Boden, Unterarm senkrecht, Griff über der Brust.',
     'U2': 'Oberarm ruht kurz am Boden, keine Federung.',
     'O': 'Wieder gestreckt oben.'},
    'Füße, Rücken, linker Arm.',
    'Ellbogen prallen auf.'),
   seq_of(_OKF_KEYS),
   {'cam': [-1.9, -1.2, 0.9], 'target': [0.0, 0.40, 0.25], 'lens': 35},
   props=[G.matte((0.0, 0.35), laengs='y')] + HP['kr_props'](('KR',), OL['KB_YELLOW']))


# ---------- #2997 Barren-Dips ----------
# Gleiche Bewegung wie #2952 (_DPX: dip_*, Holmmitten 50 cm, Füße hinten gekreuzt, Oberkörper 5° → 15° vor).
mv('ex-parallel-bar-dip', _DPX,
   ('Dip-Barren, Holme 125 cm hoch, Mitten 50 cm auseinander; Stütz mit gestreckten Armen, Neutralgriff, Schultern '
    'tief (Schultergelenke 183 cm über den Händen), Oberkörper 5° vor; Knie 90° gebeugt, Füße hinten gekreuzt.',
    {'O': 'Unten: Oberarme waagrecht nach hinten, Ellbogen 90°, Unterarme senkrecht über den Händen; Schultergelenke '
          '154 cm, 28 cm vor den Händen; Oberkörper 15° vor.',
     'O2': 'Kurz halten.',
     'D44': 'Hochdrücken bis zur Streckung, Schultern bleiben tief.',
     'P': 'Oben kurz halten.'},
    'Beine, Becken schwingt nicht.',
    'Schultern zu den Ohren; zu tief; Schwung aus den Beinen.'),
   seq_of(_DPX_KEYS),
   {'cam': [-3.0, -1.2, 1.40], 'target': [0.0, 0.05, 1.10], 'lens': 34},
   props=G.dip_barren(DPX_GX, 0.0))


# ---------- #2998 Bankdrücken mit Pause ----------
# Wie #2917 (bp_*), Obergriff 62 cm, Stange 60 kg. Die Stange sinkt zur unteren Brust und bleibt 2 s 1 cm darüber
# stehen (Spannung bleibt, kein Ablegen), dann Drücken zurück über die Schultergelenke.
PBN_GX = 0.31
PBN_LOW = round(BP_LOW + 0.01, 4)
PBN_YB = bp_bottom_y(_BP_P, PBN_GX, PBN_LOW)


def pbn_pose(e):
    e = round(e, 4)
    return bp_arms(_BP_P, bp_bar_level(_BP_P, PBN_GX, e, low=PBN_LOW, yb=PBN_YB), PBN_GX, PBN_YB, low=PBN_LOW)


_PBN, _PBN_KEYS = _updown(pbn_pose, 34, 48, 24)
_PBN['P'] = pbn_pose(0.0)
_PBN_KEYS = _PBN_KEYS + [('P', 9)]
mv('ex-pause-bench', _PBN,
   ('Rückenlage auf der Flachbank im Rack, Augen unter der Stange; Füße flach, Knie 90°; Gesäß, Schulterblätter und '
    'Hinterkopf auf der Bank; Obergriff 62 cm, Stange 60 kg ausgehoben über den Schultergelenken, Arme gestreckt.',
    {'O': 'Senken: Stange leicht schräg zur unteren Brust, Unterarme senkrecht.',
     'O2': 'Pause 2 s: Stange steht 1 cm über der Brust, Spannung bleibt.',
     'D92': 'Drücken: Stange schräg zurück über die Schultergelenke, Arme gestreckt.'},
    'Gesäß auf der Bank, Füße, Schulterblätter.',
    'Stange prallt von der Brust; Gesäß hebt ab; Ellbogen 90° abgespreizt.'),
   seq_of(_PBN_KEYS),
   {'cam': [-2.0, -1.9, 1.7], 'target': [0.0, 0.30, 0.75], 'lens': 30},
   props=bp_props(_BP_P, bp_top(_BP_P, PBN_GX)[1] + 0.12) + G.langhantel('BB', scheibe=HP['BR_PLATE']))


# ---------- #2999 Pike-Liegestütz ----------
# Umgekehrtes V: Füße auf den Fußballen (anti_extension.pike, Sprunggelenke 10 cm bei y 0), Beine gestreckt, Hüfte
# fest 110° zur Beinlinie gebeugt (Hüftbeugung 120°), Kopf in Verlängerung des Rumpfs. Hände flach schulterbreit
# (Handmitten 33 cm), Griffmitten 86 cm vor den Sprunggelenken, Finger nach vorn, Ellbogen beugen nach hinten.
# Das V kippt als Ganzes um die Füße: oben Beine 69,6° (Arme gerade gestreckt, Hüftgelenke 91 cm, Kopf 38 cm, 7 cm vor
# den Händen), unten 49,8° (Kopf 5 cm über dem Boden, 11 cm vor den Griffmitten; Hüftgelenke 76 cm, Ellbogen 121°).
PIK_HX = 0.165
PIK_HY = 0.90
PIK_H = 110.0
PIK_TOP, PIK_LOW = 69.65, 49.82          # Bisektion: Ellbogen 3° bzw. Kopf 5 cm


def pik_pose(e):
    """e = 0 oben (Arme gestreckt), 1 unten (Kopf 5 cm über dem Boden)."""
    import ablauf_anti_extension as A
    a = PIK_TOP + (PIK_LOW - PIK_TOP) * round(e, 4)
    p = A.pike(a, PIK_H)
    for sd, sx in (('L', 1), ('R', -1)):
        p = CA['palm'](p, sd, sx * PIK_HX, PIK_HY)
    return p


_PIK, _PIK_KEYS = _updown(pik_pose, 29, 5, 24)
mv('ex-pike-pushup', _PIK,
   ('Umgekehrtes V: Hände flach schulterbreit am Boden (Handmitten 33 cm), Finger nach vorn, Arme gestreckt in '
    'Verlängerung des Rumpfs; Beine gestreckt auf den Fußballen, Sprunggelenke 86 cm hinter den Griffmitten; '
    'Hüftgelenke 91 cm, Hüfte 120° gebeugt; Kopf zwischen den Armen, 38 cm über dem Boden.',
    {'O': 'Senken: Ellbogen beugen nach hinten, das V kippt um die Fußballen nach vorn; Kopf schräg nach vorn unten '
          'bis 5 cm über den Boden, 11 cm vor den Händen; Hüftgelenke 76 cm, Ellbogen 121°.',
     'O2': 'Unten kurz halten.',
     'D39': 'Zurückdrücken bis die Arme gestreckt sind.'},
    'Hüftwinkel (V), Beine gestreckt, Hände und Füße am Platz, Kopf in Verlängerung.',
    'Hüfte hängt durch oder geht hoch; Ellbogen 90° seitlich; halber Weg.'),
   seq_of(_PIK_KEYS),
   {'cam': [-3.0, -0.45, 0.45], 'target': [0.0, -0.45, 0.40], 'lens': 40})


# ---------- #3000 Pin-Bankdrücken mit Langhantel ----------
# Aufbau und Bahn wie #2917 (bp_*), Obergriff 62 cm, oben wie #2939 (bbd_top: Stangenmitte etwas nach links, beide Arme
# gestreckt). Die Sicherheitsablagen des Racks liegen so, dass die Stange auf ihnen 74 cm hoch liegt (Ablagen-Oberkante
# 72,6 cm, 6 cm über der unteren Brust); unten stehen die Unterarme senkrecht. Senken 1,4 s, auf den Ablagen 0,8 s
# (Spannung bleibt, die Hände halten die Stange), Drücken 1,0 s, oben 0,4 s.
PIN_GX = 0.31
PIN_LOW = 0.74
PIN_YB = bp_bottom_y(_BP_P, PIN_GX, PIN_LOW)
PIN_DX, PIN_ZTOP = bbd_top(_BP_P, PIN_GX)


def pin_pose(e):
    e = round(e, 4)
    bar = bp_bar(_BP_P, PIN_GX, e, low=PIN_LOW, yb=PIN_YB)
    bar = [PIN_DX * (1 - e), bar[1], PIN_ZTOP + (PIN_LOW - PIN_ZTOP) * e]
    return bp_arms(_BP_P, bar, PIN_GX, PIN_YB, low=PIN_LOW)


_PIN_TOP = bp_top(_BP_P, PIN_GX)
_PIN, _PIN_KEYS = _updown(pin_pose, 34, 19, 24)
_PIN['P'] = pin_pose(0.0)
_PIN_KEYS = _PIN_KEYS + [('P', 9)]
mv('ex-pin-bench-press-barbell', _PIN,
   ('Rückenlage auf der Flachbank im Rack, Augen unter der Stange; Füße flach, Knie 90°; Sicherheitsablagen so '
    'eingestellt, dass die Stange auf ihnen 74 cm hoch liegt; Obergriff 62 cm, Langhantel 60 kg über den '
    'Schultergelenken, Arme gestreckt.',
    {'O': 'Senken: Stange leicht schräg auf die Ablagen (74 cm, 6 cm über der unteren Brust), Ellbogen 45–60° '
          'abgespreizt, Unterarme senkrecht.',
     'O2': 'Stange liegt auf den Ablagen, die Hände halten sie, Spannung bleibt.',
     'D58': 'Aus dem Stillstand drücken: Stange schräg zurück über die Schultergelenke, Arme gestreckt.',
     'P': 'Oben kurz halten.'},
    'Gesäß auf der Bank, Füße, Schulterblätter.',
    'Stange prallt von den Ablagen; Gesäß hebt ab; Ellbogen 90° abgespreizt.'),
   seq_of(_PIN_KEYS),
   {'cam': [-2.0, -1.9, 1.7], 'target': [0.0, 0.30, 0.75], 'lens': 30},
   props=bp_props(_BP_P, _PIN_TOP[1] + 0.12, ablage=round(PIN_LOW - 0.014 - 0.02, 4))
   + G.langhantel('BB', scheibe=HP['BR_PLATE']))


# ---------- #3001 Pseudo-Planche-Liegestütz ----------
# Brett um die Sprunggelenke wie pu_* (pike, Fußballen fest), Hände flach am Boden, Finger 45° nach außen gedreht,
# Handgelenke senkrecht unter den Schultergelenken in x und 20 cm hinter ihnen (Höhe der unteren Rippen). Oben
# gestreckte Arme bei PPP_TOP (per Bisektion: Schultergelenke 57 cm; das rechte Handgelenk hebt sich 0,5 cm, weil der linke Arm im Rig länger ist), unten wie #2936 bei 10° (Brust 8 cm über dem
# Boden, Schultergelenke 31 cm, 26 cm vor den Handgelenken); Ellbogen nach hinten am Körper.
PPP_TOP, PPP_LOW = 21.4, 10.0
PPP_OUT = 45.0
PPP_T = (0.216, -1.071, 0.06)                  # Zielpunkt der Hand (Griffmitte), Handgelenk 5 cm innen und dahinter


def ppp_pose(e):
    import ablauf_anti_extension as A
    from ablauf_lib import hand_to
    a = PPP_TOP + (PPP_LOW - PPP_TOP) * round(e, 4)
    p = A.pike(a, 0, head=90 - a + 12)
    r = math.radians(PPP_OUT)
    for sd, sx in (('L', 1), ('R', -1)):
        p = hand_to(p, sd, [sx * PPP_T[0], PPP_T[1], PPP_T[2]], [sx * 0.3, 1.0, 0.0],
                    hand=[sx * math.sin(r), -math.cos(r), -0.02])
    return p


_PPP, _PPP_KEYS = _updown(ppp_pose, 29, 5, 19)
_PPP['P'] = ppp_pose(0.0)
_PPP_KEYS = _PPP_KEYS + [('P', 5)]
mv('ex-pseudo-planche-push-up', _PPP,
   ('Hoher Stütz auf den Fußballen, Körper gerade; Hände flach auf Höhe der unteren Rippen, Finger 45° nach außen, '
    'Handgelenke 20 cm hinter den Schultergelenken; Arme gestreckt, Schultergelenke 57 cm, weit vor den Händen.',
    {'O': 'Senken als Brett, Ellbogen am Körper nach hinten, bis die Brust 8 cm über dem Boden ist '
          '(Schultergelenke 31 cm, 26 cm vor den Handgelenken).',
     'O2': 'Unten kurz halten.',
     'D38': 'Drücken bis zur Streckung, Schultern bleiben vor den Händen.',
     'P': 'Oben kurz halten.'},
    'Körperlinie, Füße, Hände, Kopf in Verlängerung.',
    'Hüfte hängt durch oder geht hoch; Ellbogen 90° seitlich; halber Weg.'),
   seq_of(_PPP_KEYS),
   {'cam': [-2.6, -0.9, 0.45], 'target': [0.0, -0.70, 0.30], 'lens': 32})


# ---------- #3002 Boxschläge (Punches) ----------
# Boxstellung aus #2150 (ablauf_cardio bx_pose, eigene Kopie der Helfer mit Schrittlänge 40 cm): linker Fuß vorn,
# rechter 40 cm dahinter und 25 cm rechts, Knie 15°; Becken 15°, Brust 20° nach rechts gedreht. Deckung: Fäuste 10–14 cm
# vor dem Kinn auf 150 cm, Ellbogen vor den Rippen. Schläge gerade nach vorn (−y) auf 145 cm, Arm bis Ellbogen 5°;
# beim rechten Schlag dreht das Becken 20° nach links, die rechte Ferse hebt 3 cm (Fuß dreht 25° auf dem Ballen). Faust im Schlag nach unten gedreht.
PCH = _load('ablauf_cardio')
PCH['BX_BACK'] = 0.40
PCH_HZ = 0.908
PCH_HZ_C = 0.902            # im rechten Schlag: vorderes Knie bleibt 15°
PCH_GUARD = (-15.0, -5.0)
PCH_CROSS = (5.0, -5.0)
PCH_FIST_Z = 1.50
PCH_HIT_Z = 1.45
PCH_ELBOW = 5.0


def pch_chin(p, yaw):
    H = joint(p, 'head')
    a = math.radians(yaw)
    return [H[0] + 0.06 * math.sin(a), H[1] - 0.06 * math.cos(a), H[2] - 0.02]


def pch_guard(p, yaw, sides='LR'):
    from ablauf_lib import hand_to
    a = math.radians(yaw)
    fw = [math.sin(a), -math.cos(a)]
    rt = [-math.cos(a), -math.sin(a)]
    c = pch_chin(p, yaw)
    for sd in sides:
        sx = 1 if sd == 'L' else -1
        g = [c[i] + 0.12 * fw[i] - sx * 0.07 * rt[i] for i in range(2)] + [PCH_FIST_Z]
        p = hand_to(p, sd, g, [sx * 0.3, 0.3, -1.0], hand=[0.0, 0.0, 1.0])
    return p


def pch_punch(p, side, yaw):
    """Faust gerade nach vorn (−y) vor dem Kinn auf 145 cm; Abstand so, dass der Ellbogen 5° gebeugt bleibt."""
    from ablauf_carry import _blen, arm_exact, twist_arms
    S = joint(p, 'upperarm' + side)
    l1, l2 = _blen('upperarm' + side), _blen('forearm' + side) + 0.45 * _blen('hand' + side)
    d = math.sqrt(l1 * l1 + l2 * l2 + 2 * l1 * l2 * math.cos(math.radians(PCH_ELBOW)))
    c = pch_chin(p, yaw)
    sx = 1 if side == 'L' else -1
    x = c[0] + sx * 0.04
    h = math.sqrt(d * d - (x - S[0]) ** 2 - (PCH_HIT_Z - S[2]) ** 2)
    p = arm_exact(p, side, [x, S[1] - h, PCH_HIT_Z], [sx * 1.0, 0.3, -0.6])
    return twist_arms(p, -90.0, side)


def pch_poses():
    yg, yc = sum(PCH_GUARD), sum(PCH_CROSS)
    base = PCH['bx_pose'](PCH_HZ, *PCH_GUARD, heel=0.0)
    cross = PCH['bx_pose'](PCH_HZ_C, *PCH_CROSS, r_yaw=20.0, heel=0.03)
    g = pch_guard(base, yg)
    j = pch_punch(pch_guard(base, yg, 'R'), 'L', yg)
    c = pch_punch(pch_guard(cross, yc, 'L'), 'R', yc)
    return {'G': g, 'J': j, 'G2': g, 'C': c}


_PCH = pch_poses()
mv('ex-punches', _PCH,
   ('Schrittstellung: linker Fuß vorn, rechter 40 cm dahinter und 25 cm rechts, Knie 15°; Becken 15°, Brust 20° nach '
    'rechts gedreht; Fäuste 10–14 cm vor dem Kinn auf 150 cm, Ellbogen vor den Rippen.',
    {'G': 'Deckung.',
     'J': 'Links: linker Arm schnellt gerade nach vorn, Faust auf 145 cm, 60 cm vor dem Kinn, nach unten gedreht, Ellbogen 5°; '
          'rechte Faust bleibt am Kinn.',
     'G2': 'Linke Faust sofort zurück vor das Kinn.',
     'C': 'Rechts: Becken dreht 20° nach links, rechte Ferse hebt 3 cm und dreht auf dem Ballen nach außen, rechtes Knie 32°, rechter Arm gerade nach vorn auf 145 cm (54 cm vor dem Kinn), '
          'Ellbogen 5°; linke Faust bleibt am Kinn.'},
    'Kopf, Deckung der anderen Hand.',
    'Arm überstreckt; Faust fällt nach dem Schlag.'),
   seq_of([('G', 5), ('J', 7), ('G2', 5), ('C', 7)] * 3),
   {'cam': [-2.2, -2.2, 1.40], 'target': [0.0, -0.20, 1.05], 'lens': 32},
   soll={'G': {'knieL': (15, 3), 'griffL': (None, None, 150), 'griffR': (None, None, 150)},
         'J': {'ellbogenL': (5, 2), 'griffL': (None, None, 145)},
         'C': {'knieL': (15, 3), 'ellbogenR': (5, 2), 'griffR': (None, None, 145)}})


# ---------- #3003 Breiter Liegestütz ----------
# Hoher Stütz am Boden wie #2978, nur ohne Bank: Brett von den Fußballen (pike), Hände flach am Boden, Handmitten
# 85 cm, die linke 1 cm weiter außen (der linke Arm des Modells ist etwas länger). Oben sind die Arme bei 18,8°
# gestreckt (Bisektion: Handgelenke gerade noch am Boden; Schultergelenke 51 cm), unten 10° wie ex-clap-push-up
# (Brust 8 cm über dem Boden, Schultergelenke 31 cm, Ellbogen 84°).
WPU_HX = {'L': 0.43, 'R': 0.42}
WPU_TOP, WPU_LOW = 18.83, 10.0


def wpu_pose(e):
    import ablauf_anti_extension as A
    from ablauf_carry import palm
    a = WPU_TOP + (WPU_LOW - WPU_TOP) * round(e, 4)
    p = A.pike(a, 0, head=90 - a + 12)
    for sd, sx in (('L', 1), ('R', -1)):
        p = palm(p, sd, sx * WPU_HX[sd], JP['DP_HY'], up=0.0)
    return p


_WPU, _WPU_KEYS = _updown(wpu_pose, 29, 5, 19)
_WPU['P'] = wpu_pose(0.0)
_WPU_KEYS = _WPU_KEYS + [('P', 5)]
mv('ex-push-up-wide', _WPU,
   ('Hoher Stütz am Boden: Hände flach, Handmitten 85 cm, Finger nach vorn; auf den Fußballen, Körper gerade, '
    'Arme gestreckt (Schultergelenke 51 cm).',
    {'O': 'Senken als Brett, Ellbogen weit seitlich, bis die Brust 8 cm über dem Boden ist (Schultergelenke 31 cm).',
     'O2': 'Unten kurz halten.',
     'D38': 'Drücken bis zur Streckung.',
     'P': 'Oben kurz halten.'},
    'Körperlinie, Füße, Kopf in Verlängerung.',
    'Hüfte hängt durch oder geht hoch; Ellbogen 90° seitlich; halber Weg.'),
   seq_of(_WPU_KEYS),
   {'cam': [-2.6, -2.0, 0.60], 'target': [0.0, -0.80, 0.35], 'lens': 32})


# ---------- #3004 Enger Trizeps-Liegestütz ----------
# Hoher Stütz am Boden wie #3003, Hände flach unter den Schultern, Handmitten 35 cm (die linke 3,5 cm weiter außen:
# der linke Arm des Modells ist etwas länger, sonst bleibt der linke Ellbogen oben 9° gebeugt). Oben sind die Arme bei
# 22,1° gestreckt (Bisektion: Handgelenke gerade noch am Boden; Schultergelenke 58 cm), unten 10° wie ex-clap-push-up
# (Brust 8 cm über dem Boden, Schultergelenke 31 cm). Die Ellbogen gehen eng am Rumpf nach hinten (112°).
CTP_HX = {'L': 0.21, 'R': 0.175}
CTP_TOP, CTP_LOW = 22.1, 10.0


def ctp_pose(e):
    import ablauf_anti_extension as A
    from ablauf_carry import palm
    a = CTP_TOP + (CTP_LOW - CTP_TOP) * round(e, 4)
    p = A.pike(a, 0, head=90 - a + 12)
    for sd, sx in (('L', 1), ('R', -1)):
        p = palm(p, sd, sx * CTP_HX[sd], JP['DP_HY'], up=0.0)
    return p


_CTP, _CTP_KEYS = _updown(ctp_pose, 29, 5, 19)
_CTP['P'] = ctp_pose(0.0)
_CTP_KEYS = _CTP_KEYS + [('P', 5)]
mv('ex-push-ups-close-triceps-position', _CTP,
   ('Hoher Stütz am Boden: Hände flach unter den Schultern, Handmitten 35 cm, Finger nach vorn; auf den Fußballen, '
    'Körper gerade, Arme gestreckt (Schultergelenke 58 cm).',
    {'O': 'Senken als Brett, Ellbogen eng am Rumpf nach hinten, bis die Brust 8 cm über dem Boden ist '
          '(Schultergelenke 31 cm).',
     'O2': 'Unten kurz halten.',
     'D38': 'Drücken bis zur Streckung.',
     'P': 'Oben kurz halten.'},
    'Körperlinie, Füße, Kopf in Verlängerung.',
    'Hüfte hängt durch oder geht hoch; Ellbogen 90° seitlich; halber Weg.'),
   seq_of(_CTP_KEYS),
   {'cam': [-2.6, -2.0, 0.60], 'target': [0.0, -0.80, 0.35], 'lens': 32})


# ---------- #3005 Liegestütz mit erhöhten Füßen (Decline) ----------
# Dieselbe Übung wie #2943 (Negativ-Liegestütz): Bewegung _DPU unverändert.
mv('ex-push-ups-decline', _DPU,
   ('Fußspitzen auf der Flachbank (44 cm), Körper gerade, fast waagrecht; Hände flach am Boden 60 cm auseinander unter '
    'den Schultern, Finger nach vorn, Arme gestreckt (Schultergelenke 57 cm).',
    {'O': 'Senken als Brett, Ellbogen 45° nach hinten außen, bis die Brust 8 cm über dem Boden ist (Schultergelenke 31 cm).',
     'O2': 'Unten kurz halten.',
     'D38': 'Drücken bis zur Streckung.',
     'P': 'Oben kurz halten.'},
    'Körperlinie, Füße, Kopf in Verlängerung.',
    'Hüfte hängt durch oder geht hoch; Ellbogen 90° seitlich; halber Weg.'),
   seq_of(_DPU_KEYS),
   {'cam': [-2.6, -0.9, 0.55], 'target': [0.0, -0.70, 0.35], 'lens': 32},
   props=G.flachbank(0.0, 0.41))


# ---------- #3006 Liegestütz auf Parallettes ----------
# Parallettes (kleingeraete.md) 20 cm hoch, Holmmitten x ±20 cm, längs; Neutralgriff, Griffmitte 3 cm vor den
# Schultergelenken der oberen Position (y −1,14). Brett um die Fußballen (pike). Oben Arme gestreckt bei PPL_TOP
# (Bisektion: Abstand Schultergelenk–Griffmitte = Armlänge; Schultergelenke 79 cm), unten bei PPL_LOW Schultergelenke
# 34 cm (Brust 12 cm über dem Boden, 8 cm unter der Holmoberkante); Ellbogen 45° vom Rumpf nach hinten außen.
PPL_X, PPL_Y, PPL_H = 0.20, -1.14, 0.20
PPL_GZ = PPL_H - 0.0175
PPL_TOP, PPL_LOW = 31.93, 11.6


def ppl_pose(e):
    import ablauf_anti_extension as A
    from ablauf_carry import arm_exact
    a = PPL_TOP + (PPL_LOW - PPL_TOP) * round(e, 4)
    p = A.pike(a, 0, head=90 - a + 12)
    for sd, sx in (('L', 1), ('R', -1)):
        p = arm_exact(p, sd, [sx * PPL_X, PPL_Y, PPL_GZ], [sx * 1.0, 1.0, 0.0])
    return p


_PPL, _PPL_KEYS = _updown(ppl_pose, 29, 5, 19)
_PPL['P'] = ppl_pose(0.0)
_PPL_KEYS = _PPL_KEYS + [('P', 5)]
mv('ex-push-ups-parallettes', _PPL,
   ('Hoher Stütz auf den Fußballen, Körper gerade; Hände im Neutralgriff an den Holmen zweier Parallettes (20 cm hoch, '
    'Holmmitten 40 cm auseinander), Arme gestreckt senkrecht, Schultergelenke 79 cm.',
    {'O': 'Senken als Brett, Ellbogen 45° vom Rumpf nach hinten außen, bis die Brust 8 cm unter der Holmhöhe ist '
          '(12 cm über dem Boden, Schultergelenke 34 cm).',
     'O2': 'Unten kurz halten.',
     'D38': 'Drücken bis zur Streckung.',
     'P': 'Oben kurz halten.'},
    'Körperlinie, Füße, Hände an den Holmen, Kopf in Verlängerung.',
    'Hüfte hängt durch oder geht hoch; Ellbogen 90° seitlich; halber Weg.'),
   seq_of(_PPL_KEYS),
   {'cam': [-2.6, -2.0, 0.60], 'target': [0.0, -0.80, 0.40], 'lens': 32},
   props=G.parallettes(PPL_X, PPL_Y, oben=PPL_H),
   soll={'A': {'ellbogenR': (2, 3), 'schulterR': (None, None, 79)},
         'O': {'schulterR': (None, None, 34)}})


# ---------- #3007 Liegestütz mit erhöhten Füßen ----------
# Dieselbe Übung wie #2943 (Negativ-Liegestütz): Bewegung _DPU unverändert.
mv('ex-push-ups-with-feet-elevated', _DPU,
   ('Fußspitzen auf der Flachbank (44 cm), Körper gerade, fast waagrecht; Hände flach am Boden 60 cm auseinander unter '
    'den Schultern, Finger nach vorn, Arme gestreckt (Schultergelenke 57 cm).',
    {'O': 'Senken als Brett, Ellbogen 45° nach hinten außen, bis die Brust 8 cm über dem Boden ist (Schultergelenke 31 cm).',
     'O2': 'Unten kurz halten.',
     'D38': 'Drücken bis zur Streckung.',
     'P': 'Oben kurz halten.'},
    'Körperlinie, Füße, Kopf in Verlängerung.',
    'Hüfte hängt durch oder geht hoch; Ellbogen 90° seitlich; halber Weg.'),
   seq_of(_DPU_KEYS),
   {'cam': [-2.6, -0.9, 0.55], 'target': [0.0, -0.70, 0.35], 'lens': 32},
   props=G.flachbank(0.0, 0.41))


# ---------- #3008 Liegestütz mit Füßen auf dem Gymnastikball ----------
# Schienbeine liegen oben auf einem Gymnastikball (Ø 65 cm, Mitte 20 cm vor den Sprunggelenken, Ball steht still);
# Körper als Brett, Beinlinie tangential am Ball (Schienbein 4,5 cm über der Knochenachse): je Beinwinkel liegt das
# Sprunggelenk so hoch, dass das Schienbein den Ball berührt (es gleitet beim Senken über die Kuppe). Hände flach am
# Boden 60 cm auseinander, unter den Schultern. Oben gestreckte Arme bei −5,2° (Bisektion; Schultergelenke 56 cm,
# Sprunggelenke 71 cm), unten −19,6° (Schultergelenke 31 cm, Brust 8 cm über dem Boden wie #2936, Ellbogen 115°,
# Sprunggelenke 79 cm).
BPU_R = 0.325 + 0.045
BPU_C = (-0.20, 0.325)
BPU_HY = 1.30
BPU_TOP, BPU_LOW = -5.206, -19.611


def bpu_pose(a):
    import ablauf_anti_extension as A
    from ablauf_carry import palm
    r = math.radians(a)
    ank = BPU_C[1] + (BPU_R + BPU_C[0] * math.sin(r)) / math.cos(r)
    p = A.pike(a, 0, head=90 - a + 12, ank=round(ank, 4), foot=[0.0, 1.0, -0.35])
    for sd, sx in (('L', 1), ('R', -1)):
        p = palm(p, sd, sx * DPU_HX, BPU_HY, up=0.0)
    return dict(p, BALLx=0.0, BALLy=BPU_C[0], BALLz=BPU_C[1])


def _bpu(e):
    return bpu_pose(BPU_TOP + (BPU_LOW - BPU_TOP) * round(e, 4))


_BPU, _BPU_KEYS = _updown(_bpu, 29, 5, 19)
_BPU['P'] = _bpu(0.0)
_BPU_KEYS = _BPU_KEYS + [('P', 5)]
mv('ex-push-ups-with-feet-on-an-exercise-ball', _BPU,
   ('Schienbeine oben auf einem Gymnastikball (Ø 65 cm), Füße gestreckt, Körper gerade, zum Kopf leicht abfallend; '
    'Hände flach am Boden 60 cm auseinander unter den Schultern, Finger nach vorn, Arme gestreckt '
    '(Schultergelenke 56 cm, Hüfte 65 cm, Sprunggelenke 71 cm).',
    {'O': 'Senken als Brett, Ellbogen 45° nach hinten außen, bis die Brust 8 cm über dem Boden ist (Schultergelenke '
          '31 cm); die Schienbeine gleiten über die Kuppe, die Sprunggelenke steigen auf 79 cm.',
     'O2': 'Unten kurz halten.',
     'D38': 'Drücken bis zur Streckung.',
     'P': 'Oben kurz halten.'},
    'Körperlinie, Ball, Hände, Kopf in Verlängerung.',
    'Hüfte hängt durch oder geht hoch; Ellbogen 90° seitlich; halber Weg; Ball rollt weg.'),
   seq_of(_BPU_KEYS),
   {'cam': [-2.6, -0.9, 0.55], 'target': [0.0, -0.70, 0.40], 'lens': 32},
   props=[{'t': 'ball', 'r': 0.325, 'pt': 'BALL', 'color': '#3B4A6B'}],
   soll={'A': {'ellbogenR': (2, 3), 'schulterR': (None, None, 56)},
         'O': {'schulterR': (None, None, 31), 'ellbogenR': (115, 4)}})


# ---------- #3009 Liegestütz ----------
# Hoher Stütz am Boden wie #3003, Hände flach, Handmitten 57 cm (die linke 2 cm weiter außen: der linke Arm des
# Modells ist etwas länger). Oben sind die Arme bei 21,5° gestreckt (Bisektion: Handgelenke gerade noch am Boden;
# Schultergelenke 57 cm, Hüftgelenke 42 cm), unten 10° wie ex-clap-push-up (Brust 8 cm über dem Boden,
# Schultergelenke 31 cm, Hüftgelenke 26 cm, Ellbogen 107°).
SPU_HX = {'L': 0.295, 'R': 0.275}
SPU_TOP, SPU_LOW = 21.5, 10.0


def spu_pose(e):
    import ablauf_anti_extension as A
    from ablauf_carry import palm
    a = SPU_TOP + (SPU_LOW - SPU_TOP) * round(e, 4)
    p = A.pike(a, 0, head=90 - a + 12)
    for sd, sx in (('L', 1), ('R', -1)):
        p = palm(p, sd, sx * SPU_HX[sd], JP['DP_HY'], up=0.0)
    return p


_SPU, _SPU_KEYS = _updown(spu_pose, 29, 5, 19)
_SPU['P'] = spu_pose(0.0)
_SPU_KEYS = _SPU_KEYS + [('P', 5)]
mv('ex-pushup', _SPU,
   ('Hoher Stütz am Boden: Hände flach, etwas weiter als schulterbreit (Handmitten 57 cm), Finger nach vorn; '
    'auf den Fußballen, Körper gerade, Arme gestreckt (Schultergelenke 57 cm).',
    {'O': 'Senken als Brett, Ellbogen 45° vom Rumpf nach hinten außen, bis die Brust 8 cm über dem Boden ist '
          '(Schultergelenke 31 cm).',
     'O2': 'Unten kurz halten.',
     'D38': 'Drücken bis zur Streckung.',
     'P': 'Oben kurz halten.'},
    'Körperlinie, Füße, Kopf in Verlängerung.',
    'Hüfte hängt durch oder geht hoch; Ellbogen 90° seitlich; halber Weg.'),
   seq_of(_SPU_KEYS),
   {'cam': [-2.6, -2.0, 0.60], 'target': [0.0, -0.80, 0.35], 'lens': 32})


# ---------- #3010 Liegestütz eng und breit im Wechsel ----------
# Ein enger Liegestütz wie #3004 (Handmitten 35 cm, oben 22,1°), dann senkt sich das Brett auf 18,83° (oberer Winkel
# des breiten, #3003), die rechte Hand hebt 5 cm ab und setzt 25 cm weiter außen auf, dann die linke (Handmitten
# 85 cm); ein breiter Liegestütz wie #3003; zurück in derselben Reihenfolge nach innen, dann hebt sich das Brett
# wieder auf 22,1°. 144 Bilder (6,0 s).
def cwp_pose(a, hx, up=None):
    import ablauf_anti_extension as A
    from ablauf_carry import palm
    up = up or {}
    p = A.pike(a, 0, head=90 - a + 12)
    for sd, sx in (('L', 1), ('R', -1)):
        p = palm(p, sd, sx * hx[sd], JP['DP_HY'], up=up.get(sd, 0.0))
    return p


def _cwp_keys():
    close, ck = _updown(ctp_pose, 29, 5, 19)
    wide, wk = _updown(wpu_pose, 29, 5, 19)
    keys, f = [], 0
    for n, d in ck:
        keys.append((f, n, close[n]))
        f += d
    keys.append((f, 'P', ctp_pose(0.0)))                               # 53: oben kurz halten
    a = WPU_TOP
    mid = {sd: (CTP_HX[sd] + WPU_HX[sd]) / 2 for sd in 'LR'}
    c, w = dict(CTP_HX), dict(WPU_HX)
    keys += [(58, 'T0', cwp_pose(a, c)),                                # Brett auf 18,83°
             (61, 'T1', cwp_pose(a, {'L': c['L'], 'R': mid['R']}, {'R': 0.05})),
             (64, 'T2', cwp_pose(a, {'L': c['L'], 'R': w['R']})),
             (67, 'T3', cwp_pose(a, {'L': mid['L'], 'R': w['R']}, {'L': 0.05}))]
    f = 72
    for n, d in wk:
        keys.append((f, 'B' + n, wide[n]))
        f += d
    keys.append((f, 'BP', wpu_pose(0.0)))                              # 125
    keys += [(130, 'R1', cwp_pose(a, {'L': w['L'], 'R': mid['R']}, {'R': 0.05})),
             (133, 'R2', cwp_pose(a, {'L': w['L'], 'R': c['R']})),
             (136, 'R3', cwp_pose(a, {'L': mid['L'], 'R': c['R']}, {'L': 0.05})),
             (139, 'R4', cwp_pose(a, c))]                               # dann zurück auf 22,1° (A)
    return timed(keys, 144)


_CWP, _CWP_KEYS = _cwp_keys()
mv('ex-pushups-close-and-wide-hand-positions', _CWP,
   ('Hoher Stütz am Boden: Hände flach unter den Schultern, Handmitten 35 cm, Finger nach vorn; auf den Fußballen, '
    'Körper gerade, Arme gestreckt (Schultergelenke 58 cm).',
    {'O': 'Eng: senken als Brett, Ellbogen am Rumpf nach hinten, bis die Brust 8 cm über dem Boden ist '
          '(Schultergelenke 31 cm), dann drücken bis zur Streckung.',
     'T0': 'Brett etwas tiefer (Schultergelenke 51 cm).',
     'T1': 'Rechte Hand hebt 5 cm ab und setzt 25 cm weiter außen auf, dann die linke: Handmitten 85 cm.',
     'BO': 'Breit: senken, Ellbogen weit seitlich, bis die Brust 8 cm über dem Boden ist, dann drücken.',
     'R1': 'Rechte, dann linke Hand zurück auf 35 cm; Brett wieder auf Schultergelenke 58 cm.'},
    'Körperlinie, Füße, Kopf in Verlängerung.',
    'Hüfte hängt durch oder geht hoch; Ellbogen 90° seitlich; halber Weg.'),
   seq_of(_CWP_KEYS),
   {'cam': [-2.6, -2.0, 0.60], 'target': [0.0, -0.80, 0.35], 'lens': 32})


# ---------- #3011 Bankdrücken mit Reverse Bands ----------
# Aufbau und Bahn wie #2917 (bp_*), Obergriff 62 cm, Langhantel 80 kg (je Seite 30 kg: 25 kg Ø 45 cm + 5 kg). Je Seite
# ein langes Loop-Band (schwarz, mittel) über den oberen Längsholm des Racks (230 cm), 6 cm hinter dem vorderen Pfosten,
# außen am Pfosten vorbei hinunter um die Hülse außen neben den Scheiben. Unten ist das Band am stärksten gedehnt und
# zieht die Stange nach oben (Entlastung an der Brust), oben ist es nur leicht gespannt.
RBB_GX = 0.31
RBB_YB = bp_bottom_y(_BP_P, RBB_GX)
RBB_SLEEVE = 0.80
RBB_PLATE = (0.225, 0.06, '#2A2E37')
RBB_PLATE5 = (0.115, 0.025, '#24272F')


def rbb_pose(e):
    e = round(e, 4)
    return bp_arms(_BP_P, bp_bar_level(_BP_P, RBB_GX, e, yb=RBB_YB), RBB_GX, RBB_YB)


def rbb_bands(rack_y, farbe='#16181D', breit=0.022, oben=2.28):
    """Loop-Band je Seite über den Längsholm (x 63,75 cm) hinter dem vorderen Pfosten, außen am Pfosten (x 69 cm)
    hinunter um die Hülse (x 80 cm)."""
    out = []
    ya = rack_y + 0.06
    for sx in (-1, 1):
        out.append(G.rohr([sx * 0.60, ya, oben + 0.035], [sx * 0.70, ya, oben + 0.035], 0.008, farbe))
        for dy in (-breit / 2, breit / 2):
            out.append(G.rohr([sx * 0.70, ya + dy, oben + 0.03],
                              {'at': 'p:BB', 'off': [sx * RBB_SLEEVE, dy, 0.025]}, 0.0045, farbe))
    return out


def rbb_bar(p, plates=((RBB_PLATE, 0.69), (RBB_PLATE5, 0.75))):
    out = G.langhantel('BB', scheibe=None)
    for (r, d, c), a in plates:
        for sg in (-1, 1):
            out.append({'t': 'line', 'from': {'at': 'p:BB', 'off': [sg * a, 0.0, 0.0]},
                        'to': {'at': 'p:BB', 'off': [sg * (a + d), 0.0, 0.0]}, 'r': r, 'color': c})
    return out


_RBB_TOP = bp_top(_BP_P, RBB_GX)
_RBB_RACK_Y = round(_RBB_TOP[1] + 0.12, 4)
_RBB, _RBB_KEYS = _updown(rbb_pose, 34, 5, 24)
_RBB['P'] = rbb_pose(0.0)
_RBB_KEYS = _RBB_KEYS + [('P', 9)]
mv('ex-reverse-band-bench-press', _RBB,
   ('Rückenlage auf der Flachbank im Rack, Augen unter der Stange; Füße flach, Knie 90°; Obergriff 62 cm, Langhantel '
    '80 kg über den Schultergelenken, Arme gestreckt; je Seite ein schwarzes Loop-Band oben über den Rackholm und um '
    'die Hülse, oben leicht gespannt.',
    {'O': 'Senken: Stange leicht schräg zur unteren Brust (68 cm), Ellbogen 45–60° abgespreizt, Unterarme senkrecht; '
          'die Bänder dehnen sich und tragen einen Teil des Gewichts.',
     'O2': 'Kurzer Kontakt ohne Abfedern.',
     'D44': 'Drücken: die Bänder helfen unten, oben trägt die Stange ihr volles Gewicht; schräg zurück über die '
            'Schultergelenke.'},
    'Gesäß auf der Bank, Füße, Schulterblätter.',
    'Stange prallt von der Brust; Gesäß hebt ab; Ellbogen 90° abgespreizt.'),
   seq_of(_RBB_KEYS),
   {'cam': [-2.0, -1.9, 1.7], 'target': [0.0, 0.30, 0.95], 'lens': 28},
   props=bp_props(_BP_P, _RBB_RACK_Y) + rbb_bar(None) + rbb_bands(_RBB_RACK_Y))


# ---------- #3012 Bankdrücken im Untergriff ----------
# Wie #2922 (bp_*, bpn_*), Untergriff 50 cm (Handflächen zum Kopf, Unterarme 180° gedreht). Ellbogen nah am Körper:
# Oberarme unten 15° vom Rumpf abgespreizt (Pol RTB_EX neben der Mitte), Unterarme senkrecht; Stange unten auf der
# unteren Brust (68 cm).
RTB_GX = 0.25
RTB_YB = bp_bottom_y(_BP_P, RTB_GX)
RTB_DZ = bp_level_dz(_BP_P, RTB_GX)


def rtb_ex():
    S = joint(_BP_P, 'upperarmR')
    return abs(S[0]) + math.tan(math.radians(15.0)) * (S[1] - RTB_YB)


RTB_EX = rtb_ex()


def rtb_pose(e):
    e = round(e, 4)
    bar = bp_bar_level(_BP_P, RTB_GX, e, yb=RTB_YB)
    l1, l2 = bp_lengths()
    p = _BP_P
    for sd, sx in (('L', 1), ('R', -1)):
        S = joint(p, 'upperarm' + sd)
        E = [sx * RTB_EX, RTB_YB, BP_LOW - l2]
        z = bar[2] + (RTB_DZ * (1 - e) if sd == 'L' else 0.0)
        p = CA['arm_exact'](p, sd, [bar[0] + sx * RTB_GX, bar[1], z], [E[i] - S[i] for i in range(3)])
    p = CA['twist_arms'](p, 180.0, 'LR')
    return dict(p, BBx=bar[0], BBy=bar[1], BBz=bar[2])


_RTB, _RTB_KEYS = _updown(rtb_pose, 34, 5, 24)
_RTB['P'] = rtb_pose(0.0)
_RTB_KEYS = _RTB_KEYS + [('P', 9)]
mv('ex-reverse-triceps-bench-press', _RTB,
   ('Rückenlage auf der Flachbank im Rack, Augen unter der Stange; Füße flach, Knie 90°; Gesäß, Schulterblätter und '
    'Hinterkopf auf der Bank; Untergriff 50 cm (Handflächen zum Kopf), Stange 60 kg ausgehoben über den '
    'Schultergelenken, Arme gestreckt.',
    {'O': 'Senken: Stange leicht schräg zur unteren Brust (68 cm), Ellbogen nah am Körper (15° vom Rumpf).',
     'O2': 'Kurzer Kontakt ohne Abfedern.',
     'D44': 'Drücken: Stange schräg zurück über die Schultergelenke, Arme gestreckt.'},
    'Gesäß auf der Bank, Füße, Schulterblätter.',
    'Stange prallt von der Brust; Gesäß hebt ab; Ellbogen 90° abgespreizt.'),
   seq_of(_RTB_KEYS),
   {'cam': [-2.0, -1.9, 1.7], 'target': [0.0, 0.30, 0.75], 'lens': 30},
   props=bp_props(_BP_P, bp_top(_BP_P, RTB_GX)[1] + 0.12) + G.langhantel('BB', scheibe=HP['BR_PLATE']))


# ---------- #3013 Liegestütz an den Ringen ----------
# Turnringe (#1909) an der Klimmzugstange eines Racks, Gurte gerade bis 222 cm, Ringe 10 cm über dem Boden (Griffmitte
# 11,5 cm), Ringe 48 cm auseinander (links 0,5 cm weiter: der linke Arm des Modells ist etwas länger). Körper als Brett
# um die Fußballen wie #3009; oben hängen die gestreckten Arme senkrecht über den Ringen (Bisektion: Beine 28,52°,
# Schultergelenke 72 cm), Ringe 30° nach außen gedreht; unten 10° wie #3009 (Brust 8 cm über dem Boden,
# Schultergelenke 31 cm, 13 cm vor den Ringen), Neutralgriff, Ellbogen 45° vom Rumpf nach hinten außen.
RPU_GZ = 0.115
RPU_GY = -1.1515
RPU_HX = {'L': 0.245, 'R': 0.240}
RPU_TOP, RPU_LOW = 28.52, 10.0
RPU_AZ = 2.22


def rpu_pose(e):
    import ablauf_anti_extension as A
    e = round(e, 4)
    a = RPU_TOP + (RPU_LOW - RPU_TOP) * e
    p = A.pike(a, 0, head=90 - a + 12)
    for sd, sx in (('L', 1), ('R', -1)):
        p = CA['arm_exact'](p, sd, [sx * RPU_HX[sd], RPU_GY, RPU_GZ], [sx * 0.8, 0.8, 0.4])
    return CA['twist_arms'](p, 30.0 * (1.0 - e)) if e < 1.0 else p


_RPU, _RPU_KEYS = _updown(rpu_pose, 29, 5, 19)
_RPU['P'] = rpu_pose(0.0)
_RPU_KEYS = _RPU_KEYS + [('P', 5)]
mv('ex-ring-push-up', _RPU,
   ('Turnringe an der Klimmzugstange des Racks, 10 cm über dem Boden, 48 cm auseinander; hoher Stütz auf den '
    'Fußballen, Hände in den Ringen, Körper gerade, Arme gestreckt senkrecht über den Ringen (Schultergelenke 72 cm), '
    'Ringe nach außen gedreht.',
    {'O': 'Senken als Brett, Ringe in den Neutralgriff drehen, Ellbogen 45° vom Rumpf nach hinten außen, bis die Brust '
          '8 cm über dem Boden ist (Schultergelenke 31 cm).',
     'O2': 'Unten kurz halten.',
     'D38': 'Drücken bis zur Streckung, oben die Ringe nach außen drehen.',
     'P': 'Oben kurz halten.'},
    'Körperlinie, Füße, Kopf in Verlängerung; Ringe schwanken nicht.',
    'Hüfte hängt durch oder geht hoch; Ellbogen 90° seitlich; halber Weg.'),
   seq_of(_RPU_KEYS),
   {'cam': [-1.9, -3.3, 0.85], 'target': [0.0, -0.85, 0.35], 'lens': 32},
   props=G.rack(0.0, RPU_GY, ablage=0.30)
   + G.turnringe({sd: [(1 if sd == 'L' else -1) * RPU_HX[sd], RPU_GY, RPU_AZ] for sd in 'LR'}),
   soll={'A': {'ellbogenR': (2, 3), 'schulterR': (None, None, 72)},
         'O': {'schulterR': (None, None, 31)}})


# ---------- #3014 Stützhalten an den Ringen ----------
# Turnringe an einer freistehenden Klimmzugstange (260 cm, über dem Kopf frei), Griffe auf Holmhöhe des Dip-Barrens (Griffmitten 122,75 cm, je
# 24 cm neben der Mitte), Gurte senkrecht. Stütz wie dip_* mit senkrechtem Rumpf: Arme gestreckt an den Seiten,
# Schultergelenke über den Händen; Beine gestreckt zusammen, leicht vor dem Körper (Hohlkörper), Fußspitzen gestreckt.
# Aufspringen aus dem Zehenstand mit gebeugten Armen (Oberarme waagrecht nach hinten, Unterarme senkrecht wie unten bei
# den Dips) in den Stütz, Absteigen umgekehrt. Ringe um 20° nach außen gedreht (Daumen zeigen nach außen vorn).
RSH_GX = 0.24
RSH_AZ = 2.60
RSH_TWIST = 20.0


def rsh_anchor(sd):
    return [(1 if sd == 'L' else -1) * (RSH_GX + 0.01), 0.0, RSH_AZ]


def rsh_pose(e):
    """e = 0 Stütz, 1 Zehenstand mit gebeugten Armen."""
    from ablauf_lib import body
    from lib import point
    e = round(e, 4)
    top, low, _ = dip_ends(RSH_GX)
    T = [top[i] + (low[i] - top[i]) * e for i in range(3)]
    p = body((0.0, 0.0, 1.0), 0.0)
    S = [(joint(p, 'upperarmL')[i] + joint(p, 'upperarmR')[i]) / 2 for i in range(3)]
    p = dict(p, dx=p['dx'] + T[0] - S[0], dy=p['dy'] + T[1] - S[1], dz=p['dz'] + T[2] - S[2])
    for sd, sx in (('L', 1), ('R', -1)):
        d = [sx * -0.01, -0.12, -1.0]
        p['thigh' + sd] = point('thigh' + sd, d)
        p['shin' + sd] = point('shin' + sd, d)
        p['foot' + sd] = point('foot' + sd, [0.0, -0.25, -1.0])
    for sd, sx in (('L', 1), ('R', -1)):
        p = CA['arm_exact'](p, sd, [sx * RSH_GX, 0.0, DIP_GZ], [sx * 0.3, 1.0, -0.6 + 0.7 * e])
    return CA['twist_arms'](p, RSH_TWIST, 'LR')


_RSH = {'A': rsh_pose(1.0), 'U': rsh_pose(0.5), 'O': rsh_pose(0.0), 'O2': rsh_pose(0.0), 'D': rsh_pose(0.5)}
_RSH_KEYS = [('A', 7), ('U', 7), ('O', 92), ('O2', 7), ('D', 7)]
mv('ex-ring-support-hold', _RSH,
   ('Turnringe an einer hohen Klimmzugstange (260 cm), Gurte senkrecht, Griffe 123 cm hoch, 48 cm auseinander; '
    'Zehenstand zwischen den Ringen, Hände in den Ringen, Arme gebeugt (Oberarme waagrecht nach hinten).',
    {'O': 'Aufspringen in den Stütz (0,6 s): Arme gestreckt an den Rumpf gedrückt, Schultergelenke 183 cm über den '
          'Händen, Ringe 20° nach außen gedreht; Beine gestreckt zusammen, leicht vor dem Körper, Füße 42 cm über dem '
          'Boden. Halten (3,8 s), Schultern tief.',
     'O2': 'Absteigen (0,6 s) in den Zehenstand.'},
    'Ringe, Rumpf und Beine im Halten.',
    'Ringe wandern auseinander; Schultern hoch.'),
   seq_of(_RSH_KEYS),
   {'cam': [-0.9, -3.2, 1.40], 'target': [0.0, 0.0, 1.30], 'lens': 32},
   props=G.klimmzugstange(0.0, oben=RSH_AZ + 0.016) + G.turnringe({sd: rsh_anchor(sd) for sd in 'LR'}))


# ---------- #3015 Ring Dips ----------
# Bewegung wie #2952 (_DPX: dip_*, Griffmitten 50 cm, Füße hinten gekreuzt, Oberkörper 5° → 15° vor); die Hände halten
# Turnringe (G.turnringe, #1909) statt der Holme, Griffmitten 123 cm hoch. Die Ringe hängen an der Klimmzugstange
# eines Racks (225 cm), die 10 cm vor den Ringen liegt, damit der Kopf oben nicht an die Stange stößt; die Gurte laufen
# gerade vom Anker zum oberen Ringrand und schwingen mit den Händen leicht (oberer Ringrand x 23 → 29 cm, y ±5 cm).
RDP_AY = -0.10
RDP_AX = 0.26


def rdp_anchor(sd):
    return [(1 if sd == 'L' else -1) * RDP_AX, RDP_AY, 2.25]


mv('ex-ringdips', _DPX,
   ('Turnringe an der Klimmzugstange eines Racks (225 cm), 50 cm auseinander, Griffe 123 cm hoch; Stütz in den Ringen '
    'mit gestreckten Armen, Neutralgriff, Schultern tief (Schultergelenke 183 cm), Oberkörper 5° vor; Knie 90° '
    'gebeugt, Füße hinten gekreuzt.',
    {'O': 'Unten: Oberarme waagrecht nach hinten, Ellbogen 90°, Unterarme senkrecht über den Händen; Schultergelenke '
          '154 cm, 28 cm vor den Händen; Oberkörper 15° vor.',
     'O2': 'Kurz halten.',
     'D44': 'Hochdrücken bis zur Streckung, Schultern bleiben tief.',
     'P': 'Oben kurz halten.'},
    'Beine, Becken schwingt nicht.',
    'Schultern zu den Ohren; zu tief; Schwung aus den Beinen.'),
   seq_of(_DPX_KEYS),
   {'cam': [-2.2, -2.2, 1.45], 'target': [0.0, 0.05, 1.30], 'lens': 30},
   props=G.rack(0.0, RDP_AY, ablage=0.30) + G.turnringe({sd: rdp_anchor(sd) for sd in 'LR'}))
# ---------- #3016 Bankdrücken sitzend ----------
# Gleicher Ablauf wie die Brustpresse (#2934) bzw. Bankdrücken an der Maschine (#2992).
mv('ex-seated-bench-press', _CPM,
   ('Brustpresse: Sitz 40 cm, Füße flach, Rücken an der 10° geneigten Lehne, Schulterblätter zurück, Brust gehoben; '
    'Griffe neben der Brust (87 cm), Ellbogen 45° vom Rumpf.',
    {'O': 'Drücken: Griffe nach vorn, bis die Arme fast gestreckt sind (Ellbogen 10°), 45 cm vor der Brust.',
     'O2': 'Vorn kurz halten.',
     'D37': 'Zurück, bis die Griffe neben der Brust sind; Stapel setzt nicht ab.'},
    'Rücken an der Lehne, Schultern.',
    'Schultern rollen nach vorn; Ellbogen durchgestreckt.'),
   seq_of(_CPM_KEYS),
   {'cam': [-2.6, -0.9, 1.30], 'target': [0.0, -0.10, 0.90], 'lens': 32},
   props=G.brustpresse(0.0, CPM_SEAT, cpm_back(), 10.0,
                       {'L': [round(v, 4) for v in cpm_bearing(1)], 'R': [round(v, 4) for v in cpm_bearing(-1)]}))


# ---------- #3017 Schulterbreite Dreipunkt-Liegestütze ----------
# Liegestütz wie #3009 (Hände, Winkel und Wege unverändert), das rechte Bein bleibt gestreckt in der Körperlinie, um
# das Hüftgelenk so gehoben, dass das Sprunggelenk 5 cm höher steht als links (Zehen 5 cm über dem Boden, Fuß
# unverändert nach unten gestreckt).
TPP_LIFT = 0.05


def tpp_pose(e):
    import ablauf_anti_extension as A
    p = spu_pose(e)
    h = joint(p, 'thighR')
    ank = joint(p, 'footR')
    dx, dz = ank[0] - h[0], ank[2] + TPP_LIFT - h[2]
    v = [dx, math.sqrt(A.LEG ** 2 - dx * dx - dz * dz), dz]
    p['thighR'] = dir_to('thighR', v)
    p['shinR'] = dir_to('shinR', v)
    return p


_TPP, _TPP_KEYS = _updown(tpp_pose, 29, 5, 19)
_TPP['P'] = tpp_pose(0.0)
_TPP_KEYS = _TPP_KEYS + [('P', 5)]
mv('ex-shoulder-width-three-point-push-up', _TPP,
   ('Hoher Stütz am Boden wie beim Liegestütz: Hände flach, Handmitten 57 cm, Finger nach vorn; auf dem linken '
    'Fußballen, das rechte Bein gestreckt in der Körperlinie, Fuß 5 cm über dem Boden; Arme gestreckt '
    '(Schultergelenke 57 cm).',
    {'O': 'Senken als Brett, Ellbogen 45° vom Rumpf nach hinten außen, bis die Brust 8 cm über dem Boden ist '
          '(Schultergelenke 31 cm); der rechte Fuß bleibt oben.',
     'O2': 'Unten kurz halten.',
     'D38': 'Drücken bis zur Streckung.',
     'P': 'Oben kurz halten.'},
    'Becken waagrecht, rechter Fuß oben, Kopf in Verlängerung.',
    'Hüfte hängt durch oder geht hoch; Becken kippt; Fuß setzt ab; Ellbogen 90° seitlich; halber Weg.'),
   seq_of(_TPP_KEYS),
   {'cam': [-2.6, -2.0, 0.60], 'target': [0.0, -0.80, 0.35], 'lens': 32},
   soll={'A': {'ellbogenR': (2, 3), 'knieR': (0, 3)},
         'O': {'ellbogenR': (107, 4), 'knieR': (0, 3)}})


# ---------- #3018 Liegestütz von Seite zu Seite ----------
# Hoher Stütz am Boden wie #3003 (Brett von den Fußballen, A.pike), Hände flach, Handmitten 80 cm (die linke 0,5 cm
# weiter außen: der linke Arm des Modells ist etwas länger). Oben Mitte bei 19,48° (Bisektion: Arme gerade gestreckt,
# Schultergelenke 52 cm). Beim Senken dreht das ganze Brett um die Mitte der Füße (Hochachse 9°), bis die Brust
# 20 cm zur Seite über der Hand ist; unten 10° wie ex-clap-push-up (Brust 8 cm, Schultergelenke 31 cm). Der Arm der
# Seite beugt 117°, der andere bleibt fast gestreckt (6–15°).
STS_HX = {'L': 0.405, 'R': 0.40}
STS_TOP, STS_LOW, STS_YAW = 19.48, 10.0, 9.0


def sts_pose(e, sx):
    """e 0 = oben Mitte, 1 = unten; sx −1 nach rechts, +1 nach links."""
    import ablauf_anti_extension as A
    from ablauf_carry import palm
    from lib import tilt
    e = round(e, 4)
    a = STS_TOP + (STS_LOW - STS_TOP) * e
    p = A.pike(a, 0, head=90 - a + 12)
    f0 = [(joint(p, 'footL')[i] + joint(p, 'footR')[i]) / 2 for i in range(2)]
    q = tilt(p, gz=sx * STS_YAW * e)
    f1 = [(joint(q, 'footL')[i] + joint(q, 'footR')[i]) / 2 for i in range(2)]
    q['dx'] += f0[0] - f1[0]
    q['dy'] += f0[1] - f1[1]
    for sd, s in (('L', 1), ('R', -1)):
        q = palm(q, sd, s * STS_HX[sd], JP['DP_HY'], up=0.0)
    return q


def sts_poses():
    keys = []
    for name, sx, t0 in (('R', -1, 0), ('L', 1, 58)):
        for f in range(0, 29, 6):
            keys.append((t0 + f, ('A' if name == 'R' else 'M') if f == 0 else '%s%d' % (name, f),
                         sts_pose(0.5 - 0.5 * math.cos(math.pi * f / 29), sx)))
        keys.append((t0 + 29, name, sts_pose(1.0, sx)))
        for f in range(6, 29, 6):
            keys.append((t0 + 29 + f, '%sU%d' % (name, f), sts_pose(0.5 + 0.5 * math.cos(math.pi * f / 29), sx)))
    return timed(keys, 116)


_STS, _STS_KEYS = sts_poses()
mv('ex-side-to-side-push-ups', _STS,
   ('Hoher Stütz am Boden: Hände flach, Handmitten 80 cm, Finger nach vorn; auf den Fußballen, Körper gerade, '
    'Arme gestreckt (Schultergelenke 52 cm).',
    {'A': 'Senken nach rechts: das Brett dreht um die Füße, die Brust wandert 20 cm nach rechts über die rechte Hand; '
          'rechter Ellbogen beugt, linker Arm streckt sich.',
     'R': 'Unten rechts: Brust 8 cm über dem Boden über der rechten Hand (Schultergelenke 31 cm), rechter Ellbogen '
          '117°, linker fast gestreckt; dann drücken zurück zur Mitte.',
     'M': 'Oben Mitte, dann gleich nach links senken.',
     'L': 'Unten links: Brust über der linken Hand, linker Ellbogen 117°; zurück zur Mitte.'},
    'Körperlinie, Füße, Kopf in Verlängerung.',
    'Hüfte hängt durch oder geht hoch; Ellbogen 90° seitlich; halber Weg.'),
   seq_of(_STS_KEYS),
   {'cam': [-1.3, -3.4, 0.75], 'target': [0.0, -0.85, 0.30], 'lens': 32},
   soll={'A': {'ellbogenL': (2, 4), 'ellbogenR': (2, 4), 'schulterR': (None, None, 52)},
         'R': {'ellbogenR': (117, 5), 'schulterR': (None, None, 31)},
         'L': {'ellbogenL': (117, 5), 'schulterL': (None, None, 31)}})


# ---------- #3019 Einarmiger Liegestütz ----------
# Brett von den Fußballen wie #3009 (A.pike), Sprunggelenke 90 cm auseinander (ax 45 cm, Beine gestreckt), das ganze
# Brett 10° um die Längsachse zur Arbeitsseite gerollt (linke Schulter höher), die Beine danach neu zu den Füßen
# ausgerichtet. Rechte Hand flach unter dem Brustbein leicht rechts (Handmitte 12 cm rechts der Mitte, Handgelenk
# 21 cm hinter den Schultergelenken), linke Hand auf dem Kreuz. Oben 22,87° (Bisektion: rechter Arm gerade gestreckt,
# Handgelenk am Boden; Schultergelenke rechts 57, links 63 cm), unten 10° (Schultergelenke rechts 28, links 34 cm, 7 cm weiter vorn,
# Mitte 31 cm wie #3009, Brust 8 cm über dem Boden; rechter Ellbogen 103°, Unterarm fast senkrecht).
OAP_AX = 0.45
OAP_HX, OAP_HY = -0.12, 1.15
OAP_ROLL = -10.0
OAP_TOP, OAP_LOW = 22.87, 10.0


def oap_pose(e):
    import ablauf_anti_extension as A
    from ablauf_carry import palm
    from ablauf_lib import hand_body
    from lib import tilt
    a = OAP_TOP + (OAP_LOW - OAP_TOP) * round(e, 4)
    q = tilt(A.pike(a, 0, head=90 - a + 12, ax=OAP_AX), gy=OAP_ROLL)
    dz_f = A.PK_ANK - 0.047
    for side, sx in (('L', 1), ('R', -1)):
        h0 = joint(q, 'thigh' + side)
        dx, dz = sx * OAP_AX - h0[0], A.PK_ANK - h0[2]
        v = [dx, math.sqrt(max(0.0, A.LEG ** 2 - dx * dx - dz * dz)), dz]
        q['thigh' + side] = dir_to('thigh' + side, v)
        q['shin' + side] = dir_to('shin' + side, v)
        q['foot' + side] = dir_to('foot' + side, [0.0, -math.sqrt(0.173 ** 2 - dz_f ** 2), -dz_f])
    q = palm(q, 'R', OAP_HX, OAP_HY, up=0.0)
    return hand_body(q, 'L', (-0.13, -0.36, 0.02), (-0.5, 0.0, 1.0))


_OAP, _OAP_KEYS = _updown(oap_pose, 29, 5, 19)
_OAP['P'] = oap_pose(0.0)
_OAP_KEYS = _OAP_KEYS + [('P', 5)]
mv('ex-single-arm-push-up', _OAP,
   ('Hoher Stütz auf dem rechten Arm: Füße 90 cm auseinander auf den Fußballen, Beine gestreckt; rechte Hand flach '
    'unter dem Brustbein leicht rechts, Finger nach vorn, Arm gestreckt; linke Hand auf dem Kreuz; Körper als Brett, '
    '10° zur Arbeitsseite gedreht (Schultergelenke rechts 57, links 63 cm).',
    {'O': 'Senken als Brett, rechter Ellbogen am Körper nach hinten, bis die Brust 8 cm über dem Boden ist '
          '(Schultergelenke rechts 28, links 34 cm, 7 cm weiter vorn, Ellbogen 103°).',
     'O2': 'Unten kurz halten.',
     'D38': 'Drücken bis zur Streckung.',
     'P': 'Oben kurz halten.'},
    'Körperlinie, Füße, linke Hand auf dem Kreuz, Kopf in Verlängerung.',
    'Hüfte hängt durch oder geht hoch; Ellbogen 90° seitlich; halber Weg.'),
   seq_of(_OAP_KEYS),
   {'cam': [-2.6, -2.0, 0.60], 'target': [0.0, -0.80, 0.35], 'lens': 32},
   soll={'A': {'ellbogenR': (2, 4), 'schulterR': (None, None, 57)},
         'O2': {'ellbogenR': (103, 4), 'schulterR': (None, None, 28)}})


# ---------- #3020 Bankdrücken an der Multipresse ----------
# Flachbank (44 cm) mittig in der Multipresse, Rückenlage wie #2915 (bp_body, Knie 90°, Füße flach); Obergriff 62 cm.
# Die Führung hält die Stange senkrecht: Bahn über der unteren Brust, dort wo die Stange unten (68 cm) mit senkrechten
# Unterarmen aufliegt (bp_bottom_y). Oben so hoch, wie beide Arme gestreckt reichen (Stangenmitte etwas nach links wie
# bp_level_top, gleiche Suche wie dsm_top).
FSM_GX = 0.31
_FSM_P = bp_body()
FSM_YB = bp_bottom_y(_FSM_P, FSM_GX)


def fsm_top():
    lo, hi = -0.03, 0.03
    for _ in range(30):
        dx = (lo + hi) / 2
        d = bp_reach(_FSM_P, 'L', dx + FSM_GX, FSM_YB) - bp_reach(_FSM_P, 'R', dx - FSM_GX, FSM_YB)
        lo, hi = (dx, hi) if d > 0 else (lo, dx)
    return [dx, FSM_YB, min(bp_reach(_FSM_P, 'L', dx + FSM_GX, FSM_YB), bp_reach(_FSM_P, 'R', dx - FSM_GX, FSM_YB))]


FSM_TOP = fsm_top()


def fsm_pose(e):
    e = round(e, 4)
    bar = [FSM_TOP[0] * (1 - e), FSM_YB, FSM_TOP[2] + (BP_LOW - FSM_TOP[2]) * e]
    return bp_arms(_FSM_P, bar, FSM_GX, FSM_YB)


_FSM, _FSM_KEYS = _updown(fsm_pose, 34, 5, 24)
_FSM['P'] = fsm_pose(0.0)
_FSM_KEYS = _FSM_KEYS + [('P', 9)]
mv('ex-smith-machine-bench-press', _FSM,
   ('Flachbank (44 cm) mittig in der Multipresse: Rückenlage, Füße flach, Knie 90°; Gesäß, Schulterblätter und '
    'Hinterkopf auf der Bank; Obergriff 62 cm, Stange aus den Haken gedreht über der unteren Brust, Arme gestreckt.',
    {'O': 'Senken: Stange senkrecht in der Führung auf die untere Brust (68 cm), Ellbogen 45–60° abgespreizt, '
          'Unterarme senkrecht.',
     'O2': 'Kurzer Kontakt ohne Abfedern.',
     'D44': 'Drücken: senkrecht nach oben, bis die Arme gestreckt sind; oben kurz halten.'},
    'Gesäß auf der Bank, Füße, Schulterblätter.',
    'Stange prallt von der Brust; Gesäß hebt ab.'),
   seq_of(_FSM_KEYS),
   {'cam': [-2.2, -1.6, 1.5], 'target': [0.0, 0.20, 0.70], 'lens': 30},
   props=G.multipresse(round(FSM_YB, 4), 'BB', scheiben=1)
   + G.flachbank(0.0, round(joint(_FSM_P, 'head')[1] + 0.25 - 0.61, 4), oben=BP_BENCH))


# ---------- #3021 Enges Bankdrücken an der Multipresse ----------
# Wie #2922 (bpn_*: Flachbank 44 cm, Obergriff 40 cm, Ellbogen 20° abgespreizt), aber in der Multipresse (#1904): die
# Führung hält die Stange senkrecht über der unteren Brust, dort wo sie unten mit senkrechten Unterarmen aufliegt
# (BPN_YB, 68 cm). Oben so hoch, wie beide Arme gestreckt reichen (Stangenmitte etwas nach links wie dsm_top); was der
# längere linke Arm dann noch höher reicht, gleicht die linke Hand aus (wie BPN_DZ).
def csm_top():
    lo, hi = -0.03, 0.03
    for _ in range(30):
        dx = (lo + hi) / 2
        d = bp_reach(_BP_P, 'L', dx + BPN_GX, BPN_YB) - bp_reach(_BP_P, 'R', dx - BPN_GX, BPN_YB)
        lo, hi = (dx, hi) if d > 0 else (lo, dx)
    zl = bp_reach(_BP_P, 'L', dx + BPN_GX, BPN_YB)
    zr = bp_reach(_BP_P, 'R', dx - BPN_GX, BPN_YB)
    return [dx, BPN_YB, min(zl, zr)], zl - min(zl, zr)


CSM_TOP, CSM_DZ = csm_top()


def csm_pose(e):
    e = round(e, 4)
    bar = [CSM_TOP[0] * (1 - e), BPN_YB, CSM_TOP[2] + (BP_LOW - CSM_TOP[2]) * e]
    l1, l2 = bp_lengths()
    p = _BP_P
    for sd, sx in (('L', 1), ('R', -1)):
        S = joint(p, 'upperarm' + sd)
        E = [sx * BPN_EX, BPN_YB, BP_LOW - l2]
        z = bar[2] + (CSM_DZ * (1 - e) if sd == 'L' else 0.0)
        p = CA['arm_exact'](p, sd, [bar[0] + sx * BPN_GX, bar[1], z], [E[i] - S[i] for i in range(3)])
    return dict(p, BBx=bar[0], BBy=bar[1], BBz=bar[2])


_CSM, _CSM_KEYS = _updown(csm_pose, 34, 5, 24)
_CSM['P'] = csm_pose(0.0)
_CSM_KEYS = _CSM_KEYS + [('P', 9)]
mv('ex-smith-machine-close-grip-bench-press', _CSM,
   ('Rückenlage auf der Flachbank (44 cm) mittig in der Multipresse; Füße flach, Knie 90°; Gesäß, Schulterblätter und '
    'Hinterkopf auf der Bank; Obergriff 40 cm, Stange aus den Haken gedreht senkrecht über der unteren Brust (110 cm), '
    'Arme gestreckt.',
    {'O': 'Senken: Stange senkrecht in der Führung auf die untere Brust (68 cm), Ellbogen nah am Körper (20° '
          'abgespreizt), Unterarme unten senkrecht.',
     'O2': 'Kurzer Kontakt ohne Abfedern.',
     'D44': 'Drücken: senkrecht nach oben, bis die Arme gestreckt sind.',
     'P': 'Oben kurz halten.'},
    'Gesäß auf der Bank, Füße, Schulterblätter.',
    'Stange prallt von der Brust; Gesäß hebt ab; Ellbogen weit abgespreizt.'),
   seq_of(_CSM_KEYS),
   {'cam': [-2.4, -1.3, 1.4], 'target': [0.0, 0.15, 0.65], 'lens': 30},
   props=G.multipresse(round(BPN_YB, 4), 'BB', scheiben=1)
   + G.flachbank(0.0, round(joint(_BP_P, 'head')[1] + 0.25 - 0.61, 4), oben=BP_BENCH))


# ---------- #3022 Negativdrücken an der Multipresse ----------
# Gleiche Übung wie #2944 (ex-decline-smith-press): Bewegung _DSM, Gerät und Kamera unverändert.
mv('ex-smith-machine-decline-press', _DSM,
   ('Hantelbank in Negativstellung (−15°, Kopf tiefer) in der Multipresse, Unterschenkel hinter den Fußrollen '
    'eingehakt (Knie 90°); Obergriff 62 cm, Stange aus den Haken gedreht über der unteren Brust, Arme gestreckt.',
    {'O': 'Senken: Stange senkrecht in der Führung auf die untere Brust, Ellbogen abgespreizt, Unterarme senkrecht.',
     'O2': 'Kurzer Kontakt.',
     'D44': 'Drücken: senkrecht nach oben, bis die Arme gestreckt sind.'},
    'Beine eingehakt, Gesäß auf der Bank.',
    'Gesäß hebt.'),
   seq_of(_DSM_KEYS),
   {'cam': [-2.4, -1.3, 1.4], 'target': [0.0, 0.15, 0.65], 'lens': 30},
   props=G.multipresse(round(DCL_YB, 4), 'BB', scheiben=1)
   + G.hantelbank(DCL_DEG, 0.0, DCL_PIVOT, rollen=dcl_rolle(_DCL_P)))


# ---------- #3023 Schrägbankdrücken an der Multipresse (Smith Machine Incline Bench Press) ----------
# Dieselbe Übung wie #2981 (Lehne 35°, Sitz 15°, Obergriff 65 cm, Stange senkrecht zur oberen Brust): Bewegung _ISM.
mv('ex-smith-machine-incline-bench-press', _ISM,
   ('Hantelbank Lehne 35°, Sitz 15° in der Multipresse: Gesäß in der Ecke, Rücken an der Lehne, Füße flach; Obergriff '
    '65 cm, Stange aus den Haken gedreht über der oberen Brust, Arme gestreckt.',
    {'O': 'Senken: Stange senkrecht in der Führung auf die obere Brust unter dem Schlüsselbein, Ellbogen unter den '
          'Händen.',
     'O2': 'Unten kurz.',
     'D44': 'Drücken: senkrecht nach oben, bis die Arme gestreckt sind; oben kurz halten.'},
    'Gesäß an der Lehne.',
    'Gesäß hebt; Hohlkreuz.'),
   seq_of(_ISM_KEYS),
   {'cam': [-2.4, -1.6, 1.5], 'target': [0.0, 0.25, 0.95], 'lens': 30},
   props=G.multipresse(round(ISM_LOW[1], 4), 'BB', scheiben=1) + G.hantelbank(ISM_DEG, 15, IBP2_PIVOT))


# ---------- #3024 Leicht schräges Drücken an der Multipresse ----------
# Wie #2981 (ism_*), aber Lehne 15° statt 35°, Obergriff 62 cm. Die Führung hält die Stange senkrecht über der oberen
# Brust unter dem Schlüsselbein (6 cm von den Schultergelenken zur Hüfte, 13 cm vor der Rumpfachse); oben so hoch, wie
# beide Arme gestreckt reichen; unten Ellbogen unter den Händen.
SSI_DEG = 15
SSI_GX = 0.31


def ssi_ends():
    p = CX['lying'](SSI_DEG, IBP2_PIVOT, feet_x=0.25)
    H, S, u, n = HP['trunk_axes'](p)
    n = [0.0, -u[2], u[1]]
    low = [0.0] + [S[i] - IBP2_DOWN * u[i] + IBP2_FRONT * n[i] for i in (1, 2)]
    lo, hi = -0.03, 0.03
    for _ in range(30):
        dx = (lo + hi) / 2
        d = bp_reach(p, 'L', dx + SSI_GX, low[1]) - bp_reach(p, 'R', dx - SSI_GX, low[1])
        lo, hi = (dx, hi) if d > 0 else (lo, dx)
    top = [dx, low[1], min(bp_reach(p, 'L', dx + SSI_GX, low[1]), bp_reach(p, 'R', dx - SSI_GX, low[1]))]
    return p, top, low


_SSI_P, SSI_TOP, SSI_LOW = ssi_ends()


def ssi_pose(e):
    e = round(e, 4)
    bar = [SSI_TOP[0] * (1 - e), SSI_LOW[1], SSI_TOP[2] + (SSI_LOW[2] - SSI_TOP[2]) * e]
    return bp_arms(_SSI_P, bar, SSI_GX, SSI_LOW[1], low=SSI_LOW[2])


_SSI, _SSI_KEYS = _updown(ssi_pose, 34, 5, 24)
_SSI['P'] = ssi_pose(0.0)
_SSI_KEYS = _SSI_KEYS + [('P', 9)]
mv('ex-smith-machine-slight-incline-press', _SSI,
   ('Hantelbank Lehne 15°, Sitz 15° in der Multipresse: Gesäß in der Ecke, Rücken an der Lehne, Füße flach; Obergriff '
    '62 cm, Stange aus den Haken gedreht über der oberen Brust, Arme gestreckt.',
    {'O': 'Senken: Stange senkrecht in der Führung auf die obere Brust unter dem Schlüsselbein, Ellbogen unter den '
          'Händen.',
     'O2': 'Unten kurz.',
     'D44': 'Drücken: senkrecht nach oben, bis die Arme gestreckt sind; oben kurz halten.'},
    'Gesäß an der Lehne.',
    'Gesäß hebt; Hohlkreuz.'),
   seq_of(_SSI_KEYS),
   {'cam': [-2.4, -1.6, 1.5], 'target': [0.0, 0.25, 0.85], 'lens': 30},
   props=G.multipresse(round(SSI_LOW[1], 4), 'BB', scheiben=1) + G.hantelbank(SSI_DEG, 15, IBP2_PIVOT))


# ---------- #3025 Brustpresse stehend am Kabelzug ----------
# Gleiche Übung wie #2930 (Brustpresse am Kabelzug): Bewegung _CCP unverändert.
mv('ex-standing-cable-chest-press', _CCP,
   ('Doppelkabelzug, Rollen 120 cm, Einhandgriffe; Rücken zu den Türmen, Schrittstellung mittig, links 50 cm vorn, '
    'Rumpf aufrecht; Griffe neben der Brust (120 cm), Ellbogen 45° vom Rumpf nach hinten außen.',
    {'O': 'Drücken: Griffe waagrecht nach vorn zusammen, Arme fast gestreckt, Hände 10 cm auseinander.',
     'O2': 'Vorn kurz halten.',
     'D39': 'Zurück, bis die Griffe neben der Brust sind.'},
    'Schrittstellung, Rumpf.',
    'Rumpf kippt nach vorn; Seile schleifen an den Armen.'),
   seq_of(_CCP_KEYS),
   {'cam': [-1.9, -2.3, 1.80], 'target': [0.0, -0.10, 1.05], 'lens': 30},
   props=CX['cable_props'](ccp_pose(0.0), CCP_ROLLE[0], CCP_ROLLE[1]))


# ---------- #3026 Drücken in Rückenlage (Supine Press) ----------
# Wie #2922 (bpn_*), Obergriff 30 cm (Griffmitten 15 cm neben der Mitte), Langhantel 30 kg (je Seite 5 kg). Oberarme
# unten 15° vom Rumpf abgespreizt (Pol SPR_EX neben der Mitte, wie rtb_ex), Unterarme senkrecht; Stange unten auf der
# unteren Brust (68 cm).
SPR_GX = 0.15
SPR_YB = bp_bottom_y(_BP_P, SPR_GX)
SPR_DZ = bp_level_dz(_BP_P, SPR_GX)


def spr_ex():
    S = joint(_BP_P, 'upperarmR')
    return abs(S[0]) + math.tan(math.radians(15.0)) * (S[1] - SPR_YB)


SPR_EX = spr_ex()


def spr_pose(e):
    e = round(e, 4)
    bar = bp_bar_level(_BP_P, SPR_GX, e, yb=SPR_YB)
    l1, l2 = bp_lengths()
    p = _BP_P
    for sd, sx in (('L', 1), ('R', -1)):
        S = joint(p, 'upperarm' + sd)
        E = [sx * SPR_EX, SPR_YB, BP_LOW - l2]
        z = bar[2] + (SPR_DZ * (1 - e) if sd == 'L' else 0.0)
        p = CA['arm_exact'](p, sd, [bar[0] + sx * SPR_GX, bar[1], z], [E[i] - S[i] for i in range(3)])
    return dict(p, BBx=bar[0], BBy=bar[1], BBz=bar[2])


_SPR, _SPR_KEYS = _updown(spr_pose, 34, 5, 24)
_SPR['P'] = spr_pose(0.0)
_SPR_KEYS = _SPR_KEYS + [('P', 9)]
mv('ex-supine-press', _SPR,
   ('Rückenlage auf der Flachbank im Rack, Augen unter der Stange; Füße flach, Knie 90°; Gesäß, Schulterblätter und '
    'Hinterkopf auf der Bank; Obergriff 30 cm, Stange 30 kg ausgehoben über den Schultergelenken, Arme gestreckt.',
    {'O': 'Senken: Stange leicht schräg zur unteren Brust (68 cm), Oberarme 15° vom Rumpf abgespreizt.',
     'O2': 'Kurzer Kontakt ohne Abfedern.',
     'D44': 'Drücken: Stange schräg zurück über die Schultergelenke, Arme gestreckt.'},
    'Gesäß auf der Bank, Füße, Schulterblätter.',
    'Stange prallt von der Brust; Gesäß hebt ab; Ellbogen 90° abgespreizt.'),
   seq_of(_SPR_KEYS),
   {'cam': [-2.0, -1.9, 1.7], 'target': [0.0, 0.30, 0.75], 'lens': 30},
   props=bp_props(_BP_P, bp_top(_BP_P, SPR_GX)[1] + 0.12) + G.langhantel('BB', scheibe=(0.115, 0.025, '#24272F')))


# ---------- #3027 Liegestütz am Schlingentrainer ----------
# Schlingentrainer (#1909) an der Klimmzugstange eines Racks (Ankerschlaufe 225 cm, beide Gurte aus einem Anker),
# Griffrohre 15 cm über dem Boden (Griffmitten 48 cm auseinander, links 0,5 cm weiter wie #3013). Körper als Brett um
# die Fußballen wie #3013; oben hängen die gestreckten Arme senkrecht über den Griffen (Bisektion: Beine 30,23°,
# Schultergelenke 75,5 cm); unten 10° wie #3009 (Brust 8 cm über dem Boden, Schultergelenke 31 cm), Neutralgriff,
# Ellbogen 45° vom Rumpf nach hinten außen.
SPP_GZ = 0.15
SPP_GY = -1.1328
SPP_TOP, SPP_LOW = 30.23, 10.0
SPP_AZ = 2.20


def spp_pose(e):
    import ablauf_anti_extension as A
    e = round(e, 4)
    a = SPP_TOP + (SPP_LOW - SPP_TOP) * e
    p = A.pike(a, 0, head=90 - a + 12)
    for sd, sx in (('L', 1), ('R', -1)):
        p = CA['arm_exact'](p, sd, [sx * RPU_HX[sd], SPP_GY, SPP_GZ], [sx * 0.8, 0.8, 0.4])
    return p


_SPP, _SPP_KEYS = _updown(spp_pose, 29, 5, 19)
_SPP['P'] = spp_pose(0.0)
_SPP_KEYS = _SPP_KEYS + [('P', 5)]
mv('ex-suspended-push-up', _SPP,
   ('Schlingentrainer an der Klimmzugstange des Racks, Griffe 15 cm über dem Boden, 48 cm auseinander; hoher Stütz '
    'auf den Fußballen, Hände in den Griffen (Neutralgriff), Körper gerade, Arme gestreckt senkrecht über den Griffen '
    '(Schultergelenke 75 cm).',
    {'O': 'Senken als Brett, Ellbogen 45° vom Rumpf nach hinten außen, bis die Brust 8 cm über dem Boden ist '
          '(Schultergelenke 31 cm); Unterarme fast senkrecht.',
     'O2': 'Unten kurz halten.',
     'D38': 'Drücken bis zur Streckung, oben Schulterblätter auseinander.',
     'P': 'Oben kurz halten.'},
    'Körperlinie, Füße, Kopf in Verlängerung; Griffe schwanken nicht.',
    'Hüfte hängt durch oder geht hoch; Ellbogen 90° seitlich; halber Weg.'),
   seq_of(_SPP_KEYS),
   {'cam': [-2.3, -3.1, 0.85], 'target': [0.0, -0.85, 0.35], 'lens': 32},
   props=G.rack(0.0, SPP_GY, ablage=0.30)
   + [G.rohr([0.0, SPP_GY, 2.27], [0.0, SPP_GY, SPP_AZ - 0.05], 0.012, G.SCHWARZ)]
   + G.schlingentrainer((0.0, SPP_GY, SPP_AZ), stange=0),
   soll={'A': {'ellbogenR': (0, 4), 'schulterR': (None, None, 75)},
         'O': {'schulterR': (None, None, 31)}})


# ---------- #3028 Svend Press ----------
# Stand, zwei 5-kg-Scheiben senkrecht zwischen den flachen Händen vor der Brust, waagrecht nach vorn gestreckt.
SVP_FEET = {'L': (0.125, 0.0), 'R': (-0.125, 0.0)}
SVP_Z = 1.25                                   # Scheibenmitte (Brustbein)
SVP_HX = 0.045                                 # Griffmitte seitlich: halbe Scheibenstärke + Hand
SVP_Y0 = -0.30                                 # Griffe vor den Schultergelenken am Anfang (Scheiben 6 cm vor der Brust)
SVP_REACH = 0.98


def svp_body():
    return CX['stand'](0.0, SVP_FEET, 5.0)


def svp_front(p):
    """Griffabstand vor den Schultergelenken bei fast gestreckten Armen (Ellbogen ~10°)."""
    ys = []
    for sd, sx in (('L', 1), ('R', -1)):
        S = joint(p, 'upperarm' + sd)
        L = CA['_arm_len'](sd) * SVP_REACH
        dx, dz = sx * SVP_HX - S[0], SVP_Z - S[2]
        ys.append(S[1] - math.sqrt(L * L - dx * dx - dz * dz))
    return max(ys)


def svp_pose(e):
    from ablauf_lib import hand_to
    e = round(e, 4)
    p = svp_body()
    S = joint(p, 'upperarmR')
    y = S[1] + SVP_Y0 + (svp_front(p) - S[1] - SVP_Y0) * e
    for sd, sx in (('L', 1), ('R', -1)):
        want = [sx * SVP_HX, y, SVP_Z]
        t = list(want)
        for _ in range(4):   # Drehen verschiebt die Griffmitte: Ziel nachführen
            p = hand_to(p, sd, t, [sx * (0.9 - 0.5 * e), 0.6 - 0.4 * e, -0.6], hand=[0.0, -1.0, 0.25])
            p = svp_palm(p, sd)
            g = svp_grip(p, sd)
            t = [t[i] + want[i] - g[i] for i in range(3)]
    return p


def svp_grip(p, sd):
    from lib import fk
    h, tl = fk(p, ROOT0)['hand' + sd]
    return [h[i] + 0.45 * (tl[i] - h[i]) for i in range(3)]


def svp_palm(p, sd):
    """Unterarm drehen, bis die Handfläche zur Mitte zeigt (Knöchelachse senkrecht, Daumen oben)."""
    sx = 1 if sd == 'L' else -1
    return hand_grip(p, sd, (0.0, 0.0, 1.0), (-sx, 0.0, 0.0))


_SVP, _SVP_KEYS = _updown(svp_pose, 24, 10, 38)
mv('ex-svend-press', _SVP,
   ('Stand, Füße hüftbreit (Fersen 25 cm), Knie locker, Rumpf aufrecht; zwei 5-kg-Scheiben senkrecht zwischen den '
    'flachen Handflächen vor dem Brustbein (125 cm), Finger nach vorn, Ellbogen gebeugt neben dem Rumpf.',
    {'O': 'Strecken: Scheiben waagrecht nach vorn, Arme fast gestreckt, weiter fest zusammengepresst.',
     'O2': 'Vorn kurz halten.',
     'D42': 'Zurück, bis die Scheiben wieder vor der Brust sind.'},
    'Rumpf, Füße.',
    'Scheiben rutschen; Arme sinken.'),
   seq_of(_SVP_KEYS),
   {'cam': [-2.3, -1.5, 1.45], 'target': [0.0, -0.25, 1.0], 'lens': 32},
   props=[{'t': 'plate', 'r': 0.115, 'w': 0.05, 'flat': True}])


# ---------- #3029 Trizeps-Dips mit Unterstützung (Vorlage adm_*) ----------
# Wie #2916 an der unterstützten Dip-Maschine, aber Oberkörper senkrecht (0°) und Ellbogen nach hinten am Körper.
# Unten Oberarme waagrecht nach hinten, Unterarme senkrecht über den Griffen: die Schultern wandern dabei wie bei #2916
# um die Oberarmlänge nach vorn (senkrecht geht mit senkrechten Unterarmen nicht).
def tda_pose(e):
    from ablauf_lib import body
    from lib import point
    e = round(e, 4)
    p = body((0.0, 0.0, 1.0), 0.0)
    S = [(joint(p, 'upperarmL')[i] + joint(p, 'upperarmR')[i]) / 2 for i in range(3)]
    T = adm_shoulders(e)
    p = dict(p, dx=p['dx'] + T[0] - S[0], dy=p['dy'] + T[1] - S[1], dz=p['dz'] + T[2] - S[2])
    for sd in 'LR':
        p['thigh' + sd] = point('thigh' + sd, [0.0, 0.0, -1.0])
        p['shin' + sd] = point('shin' + sd, [0.0, 1.0, 0.0])
        p['foot' + sd] = point('foot' + sd, [0.0, 0.35, -1.0])
    for sd, sx in (('L', 1), ('R', -1)):
        p = CA['arm_exact'](p, sd, [sx * ADM_GX, ADM_GY, ADM_GZ], [sx * 0.03, 1.0, 0.10])
    k = [(joint(p, 'shinL')[i] + joint(p, 'shinR')[i]) / 2 for i in range(3)]
    return dict(p, KPx=0.0, KPy=k[1] + 0.20, KPz=k[2] - 0.055)


TDA_KP0 = tda_pose(0.0)['KPz']


def tda_poses():
    def at(e):
        q = tda_pose(e)
        return dict(q, STKx=0.0, STKy=ADM_FRONT - 0.25 + 0.16, STKz=0.60 + TDA_KP0 - q['KPz'])
    P, K = _updown(at, 34, 5, 24)
    P['P'] = at(0.0)
    return P, K + [('P', 9)]


_TDA, _TDA_KEYS = tda_poses()
mv('ex-triceps-dips-assisted', _TDA,
   ('Unterstützte Dip-Maschine: Stütz an den Dipgriffen (Neutralgriff, 55 cm, 120 cm hoch), Arme gestreckt, Schultern '
    'tief (Schultergelenke 180 cm); Knie 90° auf dem Kniepolster (79 cm), Oberschenkel senkrecht, Unterschenkel '
    'waagrecht nach hinten; Oberkörper senkrecht.',
    {'O': 'Unten: Oberarme waagrecht nach hinten, eng am Körper, Ellbogen 90°, Unterarme senkrecht; Schultergelenke '
          '152 cm, 27 cm weiter vorn, Oberkörper bleibt senkrecht; das Polster folgt auf 50 cm, der Stapel hebt sich.',
     'O2': 'Kurz halten.',
     'D44': 'Hochdrücken bis zur Streckung, Schultern bleiben tief.',
     'P': 'Oben kurz halten.'},
    'Beine, Becken schwingt nicht; Oberkörper senkrecht.',
    'Schultern zu den Ohren; zu tief; Schwung aus den Beinen; Oberkörper kippt nach vorn.'),
   seq_of(_TDA_KEYS),
   {'cam': [-3.2, -0.6, 1.40], 'target': [0.0, -0.10, 1.15], 'lens': 34},
   props=G.unterstuetzte_dip_maschine(ADM_GX, ADM_GY, ADM_GZ, ADM_FRONT))

# ---------- #3030 Dips am TRX ----------
# Schlingentrainer (#1909) an der Klimmzugstange eines Racks hinter der Figur (vordere Pfosten 60 cm hinter den
# Hüftgelenken, Ankerschlaufe 220 cm, beide Gurte aus einem Anker); Rücken zum Rack, Griffe neben der Hüfte
# (Griffmitten 40 cm auseinander, Neutralgriff). Füße flach am Boden, Sprunggelenke 50 cm vor den Hüftgelenken, Knie
# oben 90° (Hüftgelenke 42 cm, Oberkörper senkrecht, Schultergelenke 93 cm über den Griffen mit gestreckten Armen).
# Senken: Rumpf senkrecht 25 cm nach unten, bis die Ellbogen 90° haben; die Griffe hängen an den Gurten und schwingen
# dabei auf dem Kreis um den Anker nach hinten (Ellbogen nach hinten).
TXD_GX = 0.20
TXD_AZ, TXD_AY = 0.085, -0.50                 # Sprunggelenke
TXD_RACK = 0.60
TXD_ANK = (0.0, TXD_RACK, 2.20)               # Ankerschlaufe an der Klimmzugstange (y hinter den Hüftgelenken)
TXD_DROP = 0.25


def txd_hip0():
    from lib import _blen
    a, b = _blen('thighR'), _blen('shinR')
    return TXD_AZ + math.sqrt(a * a + b * b - TXD_AY ** 2)


TXD_HZ = txd_hip0()


def txd_trunk(e):
    from ablauf_lib import body
    return body((0.0, 0.0, TXD_HZ - TXD_DROP * e), 0.0)


def txd_grip_at(sx, t):
    """Griffmitte am Gurt (Länge TXD_LEN) um t Grad vor der Senkrechten unter dem Anker (Ebene x = sx · TXD_GX)."""
    a = math.radians(t)
    return [sx * TXD_GX, TXD_ANK[1] - TXD_LEN * math.sin(a), TXD_ANK[2] - TXD_LEN * math.cos(a)]


def txd_t(S, sx, d):
    """Gurtwinkel, bei dem die Griffmitte den Abstand d zum Schultergelenk S hat (Griff hinter der Schulter)."""
    lo, hi = 0.0, TXD_T0
    for _ in range(40):
        m = (lo + hi) / 2
        g = txd_grip_at(sx, m)
        dd = math.sqrt(sum((g[i] - S[i]) ** 2 for i in range(3)))
        lo, hi = (m, hi) if dd > d else (lo, m)
    return (lo + hi) / 2


def txd_len():
    from lib import _blen
    S = joint(txd_trunk(0.0), 'upperarmR')
    L = _blen('upperarmR') + _blen('forearmR') + 0.45 * _blen('handR') - 1e-4
    dx = TXD_GX - abs(S[0])
    gz = S[2] - math.sqrt(L * L - dx * dx)
    gy = S[1]
    return math.sqrt((TXD_ANK[1] - gy) ** 2 + (TXD_ANK[2] - gz) ** 2)


TXD_LEN = txd_len()
TXD_T0 = math.degrees(math.asin((TXD_ANK[1] - joint(txd_trunk(0.0), 'upperarmR')[1]) / TXD_LEN))


def txd_pose(e):
    from ablauf_lib import ankle_to
    e = round(e, 4)
    p = txd_trunk(e)
    t = TXD_T0 + (TXD_T1 - TXD_T0) * e
    for sd, sx in (('L', 1), ('R', -1)):
        p = ankle_to(p, sd, [sx * 0.11, TXD_AY, TXD_AZ], pole=(0.0, -1.0, 1.0))
        p = CA['arm_exact'](p, sd, txd_grip_at(sx, t), [sx * 0.3, 1.0, 0.0])
    return p


def txd_t1():
    from lib import _blen
    l1, l2 = _blen('upperarmR'), _blen('forearmR') + 0.45 * _blen('handR')
    return txd_t(joint(txd_trunk(1.0), 'upperarmR'), -1, math.sqrt(l1 * l1 + l2 * l2))


TXD_T1 = txd_t1()
_TXD, _TXD_KEYS = _updown(txd_pose, 34, 5, 24)
_TXD['P'] = txd_pose(0.0)
_TXD_KEYS = _TXD_KEYS + [('P', 9)]
mv('ex-trx-dips', _TXD,
   ('Schlingentrainer an der Klimmzugstange eines Racks hinter der Figur, Griffe 32 cm hoch neben der Hüfte, 40 cm '
    'auseinander; Rücken zum Rack, Stütz in den Griffen mit gestreckten Armen (Neutralgriff), Oberkörper senkrecht; '
    'Füße flach 50 cm vor den Hüftgelenken, Knie 90°, Hüftgelenke 42 cm, Schultergelenke 93 cm.',
    {'O': 'Senken: Oberkörper senkrecht 25 cm nach unten, Ellbogen nach hinten bis 90°; die Griffe schwingen mit den '
          'Gurten 16 cm nach hinten; Hüftgelenke 17 cm, Knie 105°.',
     'O2': 'Unten kurz halten.',
     'D44': 'Hochdrücken bis zur Streckung.',
     'P': 'Oben kurz halten.'},
    'Füße, Oberkörper senkrecht; Griffe nah am Körper.',
    'Griffe schwingen nach außen; Schultern zu den Ohren; Gesäß setzt auf.'),
   seq_of(_TXD_KEYS),
   {'cam': [-2.7, -0.6, 0.80], 'target': [0.0, 0.0, 0.60], 'lens': 32},
   props=G.rack(0.0, TXD_RACK, ablage=0.30)
   + [G.rohr([0.0, TXD_RACK, 2.27], [0.0, TXD_RACK, TXD_ANK[2] - 0.05], 0.012, G.SCHWARZ)]
   + G.schlingentrainer(TXD_ANK, stange=0),
   soll={'A': {'ellbogenR': (0, 4), 'knieR': (85, 92), 'schulterR': (None, None, 93)},
         'O': {'ellbogenR': (85, 95), 'schulterR': (None, None, 68)}})


# ---------- #3031 Wand-Liegestütz ----------
# Sprunggelenke 92 cm vor der Wand, auf den Fußballen, Körper als Brett um die Füße gekippt (A.pike). Hände flach an
# der Wand auf 141 cm (Schulterhöhe im Stand), Handmitten 45 cm, Finger nach oben. Oben 15° Vorlage (Beine 75° über
# der Waagerechten): bei 92 cm sind beide Arme gestreckt (bei 70 cm bliebe der Ellbogen 104° gebeugt). Unten 62,64°
# (Bisektion): Gesicht 10 cm vor der Wand, Schultergelenke 129 cm, Ellbogen 120°, 45° vom Rumpf nach hinten außen.
WLP_W, WLP_HX, WLP_Z = 0.92, 0.225, 1.41
WLP_TOP, WLP_LOW = 75.0, 62.64


def wlp_pose(e):
    import ablauf_anti_extension as A
    from ablauf_lib import hand_to
    a = WLP_TOP + (WLP_LOW - WLP_TOP) * round(e, 4)
    p = A.pike(a, 0, head=90 - a)
    for sd, sx in (('L', 1), ('R', -1)):
        p = hand_to(p, sd, [sx * WLP_HX, -WLP_W + 0.05, WLP_Z - 0.04], [sx * 0.6, 0.3, -1.0], hand=[0.0, -0.02, 1.0])
    return p


_WLP, _WLP_KEYS = _updown(wlp_pose, 29, 5, 19)
_WLP['P'] = wlp_pose(0.0)
_WLP_KEYS = _WLP_KEYS + [('P', 5)]
mv('ex-wall-pushup', _WLP,
   ('Vor einer Wand, Sprunggelenke 92 cm davor, auf den Fußballen; Hände flach an der Wand auf Schulterhöhe (141 cm), '
    'Handmitten 45 cm, Finger nach oben; Körper gerade, 15° vorgeneigt, Arme gestreckt.',
    {'O': 'Senken als Brett zur Wand, Ellbogen 45° vom Rumpf nach hinten außen, bis das Gesicht 10 cm vor der Wand ist '
          '(Ellbogen 120°).',
     'O2': 'Unten kurz halten.',
     'D38': 'Zurückdrücken bis zur Streckung.',
     'P': 'Oben kurz halten.'},
    'Körperlinie, Füße, Hände, Kopf in Verlängerung.',
    'Hüfte hängt durch oder geht nach hinten; Ellbogen 90° seitlich; halber Weg.'),
   seq_of(_WLP_KEYS),
   {'cam': [-2.6, -0.55, 1.20], 'target': [0.0, -0.50, 1.00], 'lens': 32},
   props=[G.quader(-1.2, 1.2, -WLP_W - 0.10, -WLP_W, 0.0, 2.4, '#5A6070')],
   soll={'A': {'ellbogenR': (0, 4)}, 'O': {'ellbogenR': (120, 5)}})


# ---------- #3032 Bank-Dips mit Zusatzgewicht ----------
# Wie #2949 (dtb_*: Hände auf der hinteren Flachbank, Fersen auf der zweiten Bank 95 cm vor der Kante) mit einer
# 20-kg-Scheibe (Ø 45 cm) flach auf den Oberschenkeln. Die Scheibe liegt mitten auf beiden Oberschenkeln (62 % vom
# Hüftgelenk zum Knie), 10,5 cm über der Knochenachse, und kippt mit den Oberschenkeln (oben 3°, unten 20° zum Knie
# hin ansteigend); Pose-Werte WBDx/y/z und WBDa.
WBD_AT, WBD_UP = 0.62, 0.105


def wbd_pose(e):
    p = dict(dtb_pose(e))
    H = [(joint(p, 'thighL')[i] + joint(p, 'thighR')[i]) / 2 for i in range(3)]
    K = [(joint(p, 'shinL')[i] + joint(p, 'shinR')[i]) / 2 for i in range(3)]
    a = math.atan2(K[2] - H[2], H[1] - K[1])
    c = [H[i] + WBD_AT * (K[i] - H[i]) for i in range(3)]
    p.update(WBDx=0.0, WBDy=round(c[1] + WBD_UP * math.sin(a), 4), WBDz=round(c[2] + WBD_UP * math.cos(a), 4),
             WBDa=round(-math.degrees(a), 2))
    return p


def wbd_poses():
    P, K = _updown(wbd_pose, 34, 5, 24)
    P['P'] = wbd_pose(0.0)
    return P, K + [('P', 9)]


_WBD, _WBD_KEYS = wbd_poses()
mv('ex-weighted-bench-dip', _WBD,
   ('Zwei Flachbänke (44 cm) quer, 95 cm Abstand; Rücken zur hinteren Bank, Hände hinter der Hüfte auf deren Kante, '
    'Finger nach vorn, Arme gestreckt; Beine gestreckt, Fersen auf der vorderen Bank; Hantelscheibe 20 kg flach auf '
    'den Oberschenkeln; Hüftgelenke 49 cm, 10 cm vor der Kante; Schultergelenke 100 cm.',
    {'O': 'Unten: Ellbogen 90° gerade nach hinten, Hüftgelenke 22 cm dicht vor der Bankkante, Schultergelenke 73 cm; '
          'die Scheibe sinkt mit den Oberschenkeln.',
     'O2': 'Kurz halten.',
     'D44': 'Hochdrücken, bis die Arme gestreckt sind.'},
    'Beine gestreckt, Fersen, Scheibe auf den Oberschenkeln.',
    'Ellbogen nach außen; Gesäß weit vor der Bank; Scheibe rutscht.'),
   seq_of(_WBD_KEYS),
   {'cam': [-2.6, -0.45, 0.80], 'target': [0.0, -0.40, 0.50], 'lens': 30},
   props=G.flachbank(0.0, 0.145, laengs='x') + G.flachbank(0.0, DTB_AY, laengs='x')
   + [{'t': 'plate', 'r': 0.225, 'w': 0.035, 'lie': True, 'pt': 'WBD', 'tilt': 'WBDa'}])


# ---------- #3033 Liegestütze mit Zusatzgewicht ----------
# Liegestütz wie #3009 (spu_pose unverändert), dazu eine 20-kg-Griffscheibe (Ø 45 cm, 3 cm dick) flach auf dem oberen
# Rücken zwischen den Schulterblättern. Die Scheibe geht starr mit dem oberen Brustkorb (upperchest): ihre Lage ist
# in der Ruhepose angegeben, Unterseite auf der Rückenfläche, Achse senkrecht zum Rücken.
WPP_BACK = (0.0, 0.095, 1.22)          # Rückenfläche zwischen den Schulterblättern (Ruhepose)
WPP_T = 0.03                           # Dicke der Scheibe


def wpp_plate():
    from ablauf_lib import on
    x, y, z = WPP_BACK
    disc = {'t': 'line', 'from': on('upperchest', [x, y, z]), 'to': on('upperchest', [x, y + WPP_T, z]),
            'r': 0.225, 'color': '#1A1F2B', 'metal': 0.2}
    hole = {'t': 'line', 'from': on('upperchest', [x, y - 0.001, z]), 'to': on('upperchest', [x, y + WPP_T + 0.001, z]),
            'r': 0.025, 'color': '#07080B'}
    return [disc, hole]


mv('ex-weighted-push-ups', _SPU,
   ('Hoher Stütz am Boden wie beim Liegestütz: Hände flach, Handmitten 57 cm, Finger nach vorn; auf den Fußballen, '
    'Körper gerade, Arme gestreckt (Schultergelenke 57 cm); eine 20-kg-Scheibe liegt flach zwischen den '
    'Schulterblättern.',
    {'O': 'Senken als Brett, Ellbogen 45° vom Rumpf nach hinten außen, bis die Brust 8 cm über dem Boden ist '
          '(Schultergelenke 31 cm); die Scheibe bleibt flach auf dem Rücken.',
     'O2': 'Unten kurz halten.',
     'D38': 'Drücken bis zur Streckung.',
     'P': 'Oben kurz halten.'},
    'Körperlinie, Füße, Kopf in Verlängerung, Scheibe auf dem Rücken.',
    'Hüfte hängt durch oder geht hoch; Scheibe rutscht; Ellbogen 90° seitlich; halber Weg.'),
   seq_of(_SPU_KEYS),
   {'cam': [-2.6, -2.0, 0.60], 'target': [0.0, -0.80, 0.35], 'lens': 32},
   props=wpp_plate())


# ---------- #3034 Breites Langhantel-Bankdrücken ----------
# Aufbau wie #2917 (bp_*: Flachbank im Rack, Knie 90°), Obergriff 85 cm, 60 kg. Oben über bp_level_top (beide Arme
# gestreckt, Stange 109 cm über den Schultergelenken). Bei 85 cm Griff können die Unterarme unten nicht senkrecht unter
# den Händen stehen (Oberarm zu kurz, bp_bottom_y hat keine Lösung): die Stange sinkt in J-Form 12 cm Richtung Füße auf
# die Brustmitte (70 cm), die Ellbogen zeigen nach außen unten, Oberarme 69–70° vom Rumpf abgespreizt (Ellbogen 38 cm,
# neben der Bank), Ellbogen 115° gebeugt.
WGB_GX = 0.425
WGB_LOW = 0.70
WGB_YB = round(bp_shoulders(_BP_P)[1] - 0.12, 4)


def wgb_pose(e):
    e = round(e, 4)
    return bp_arms(_BP_P, bp_bar_level(_BP_P, WGB_GX, e, low=WGB_LOW, yb=WGB_YB), WGB_GX, WGB_YB, low=WGB_LOW)


_WGB, _WGB_KEYS = _updown(wgb_pose, 34, 5, 24)
_WGB['P'] = wgb_pose(0.0)
_WGB_KEYS = _WGB_KEYS + [('P', 9)]
mv('ex-wide-grip-barbell-bench-press', _WGB,
   ('Rückenlage auf der Flachbank im Rack, Augen unter der Stange; Füße flach, Knie 90°; Gesäß, Schulterblätter und '
    'Hinterkopf auf der Bank; Obergriff 85 cm, Stange 60 kg ausgehoben über den Schultergelenken, Arme gestreckt.',
    {'O': 'Senken: Stange leicht schräg zur Brustmitte (70 cm), Ellbogen 70° abgespreizt nach außen unten.',
     'O2': 'Kurzer Kontakt ohne Abfedern.',
     'D44': 'Drücken: Stange schräg zurück über die Schultergelenke, Arme gestreckt.'},
    'Gesäß auf der Bank, Füße, Schulterblätter.',
    'Stange prallt von der Brust; Gesäß hebt ab; Ellbogen 90° abgespreizt.'),
   seq_of(_WGB_KEYS),
   {'cam': [-2.0, -1.9, 1.7], 'target': [0.0, 0.30, 0.75], 'lens': 30},
   props=bp_props(_BP_P, bp_top(_BP_P, BPG_GX)[1] + 0.12) + G.langhantel('BB', scheibe=HP['BR_PLATE']))


# ---------- #3035 Breites Negativ-Bankdrücken mit der Langhantel (wdb_*) ----------
# Wie #2941 (dcl_*: Hantelbank −15°, Beine eingehakt, Stange unten auf der unteren Brust an derselben Stelle DCL_YB,
# DCL_LOW), aber Obergriff 85 cm. Mit so weitem Griff können die Unterarme unten nicht mehr senkrecht stehen (der
# Oberarm reicht dann nicht bis unter die Griffe); die Ellbogen liegen unten 5 cm innerhalb der Griffe, Oberarme etwa
# 45° vom Rumpf. Oben gestreckt über den Schultergelenken (bp_level_top), mit dem weiten Griff 95 cm hoch.
WDB_GX = 0.425
WDB_TOP = bp_level_top(_DCL_P, WDB_GX)


def wdb_pose(e):
    e = round(e, 4)
    bar = bp_bar_level(_DCL_P, WDB_GX, e, low=DCL_LOW, yb=DCL_YB)
    return bp_arms(_DCL_P, bar, WDB_GX, DCL_YB, low=DCL_LOW)


_WDB, _WDB_KEYS = _updown(wdb_pose, 34, 5, 24)
_WDB['P'] = wdb_pose(0.0)
_WDB_KEYS = _WDB_KEYS + [('P', 9)]
mv('ex-wide-grip-decline-barbell-bench-press', _WDB,
   ('Rückenlage auf der Hantelbank in Negativstellung (−15°, Kopf tiefer) im Rack, Unterschenkel hinter den Fußrollen '
    'eingehakt (Knie 90°); weiter Obergriff 85 cm, Stange 50 kg ausgehoben über den Schultergelenken, Arme gestreckt.',
    {'O': 'Senken: Stange schräg zur unteren Brust (60 cm), Ellbogen etwa 45° abgespreizt, knapp innerhalb der Griffe.',
     'O2': 'Kurzer Kontakt ohne Abfedern.',
     'D44': 'Drücken: Stange schräg zurück über die Schultergelenke, Arme gestreckt.'},
    'Beine eingehakt, Gesäß auf der Bank.',
    'Gesäß hebt.'),
   seq_of(_WDB_KEYS),
   {'cam': [-2.0, -1.6, 1.5], 'target': [0.0, 0.25, 0.65], 'lens': 30},
   props=dcl_props(_DCL_P, WDB_TOP, DCL_LOW, (0.225, 0.045, '#2A2E37')))


# ---------- Beine ohne Drehung um die eigene Achse ----------
from bildausschnitt import bildausschnitt  # noqa: E402


def legs_untwisted(m):
    """Beine mit gleichen Richtungen, aber nicht um die eigene Achse gerollt (sonst stehen die Füße auf der Außenkante
    und "sole" schiebt den Fuß seitwärts). Nur wo eine Rollung über 25 Grad anliegt (wie ablauf_elbow_flexion)."""
    from lib import _matrix, feet_on_floor, fk
    legs = [b + sd for b in ('thigh', 'shin', 'foot') for sd in 'LR']
    poses = {k: feet_on_floor(p, ROOT0, *m.get('knoechel', (0.088, 0.045))) for k, p in m['poses'].items()}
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


# ---------- Bildausschnitt ----------
for _m in M.values():
    bildausschnitt(_m)

# ---------- Fluss ----------
for _m in M.values():
    _m['fluss'] = True                            # ohne Halt durch die Zwischenposen (render.py)
