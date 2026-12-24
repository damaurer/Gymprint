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


# ---------- Kettlebell-Rudern vorgebeugt (#2589 und folgende) ----------
# Fersen 35 cm, Knie 25°, Becken 20 cm hinter den Sprunggelenken; damit die gestreckten Arme den Henkel einer
# Kettlebell am Boden (Bügelmitte 28 cm, Geräteblatt) erreichen, steht der Rücken gerade und fast waagerecht (KR_LEAN,
# gemessen Rumpf 89°). Kettlebells hängen senkrecht unter dem Griff (Kugelmitte KR_DROP tiefer), Henkel quer.
# Zug: Griff vom Boden schräg nach hinten oben an den Bauch (78 cm), Ellbogen nach hinten oben.
KR_LEAN = 85.07                                # _bis: Arm gestreckt zum Henkel am Boden 12,5 cm neben der Mitte
KR_HY = 0.20
KR_R, KR_DROP, KR_HW = 0.105, 0.175, 0.09
KR_FLOOR = KR_R + KR_DROP                      # Bügelmitte am Boden 28 cm
KR_VIOLET = '#6B3FA0'


def kr_body():
    return OL['lb_body'](25.0, KR_LEAN, KR_HY, x=0.175, out=10.0)


def kr_target(p, sd, e, gx, low=KR_FLOOR):
    """e = 0 unten (Bügelmitte low senkrecht unter der Schulter, gx neben der Mitte), 1 am Bauch (78 cm)."""
    sx = 1 if sd == 'L' else -1
    S = joint(p, 'upperarm' + sd)
    H = joint(p, 'thigh' + sd)
    b = [sx * gx, S[1], low]
    t = [sx * 0.19, H[1] + 0.40 * (S[1] - H[1]), 0.78]
    return [b[i] + (t[i] - b[i]) * e for i in range(3)]


def kr_arm(p, sd, e, gx, low=KR_FLOOR):
    sx = 1 if sd == 'L' else -1
    return CA['arm_exact'](p, sd, kr_target(p, sd, e, gx, low), [sx * 0.35, 0.5 + 0.4 * e, 0.3 + 0.5 * e])


def kr_bell(p, sd, name):
    """Kettlebell name hängt senkrecht unter dem Griff der Hand sd (Henkel quer)."""
    from ablauf_carry import _grip
    g = _grip(p, sd)
    return dict(p, **{name + 'Rx': g[0], name + 'Ry': g[1], name + 'Rz': g[2] - KR_DROP,
                      name + 'Ax': g[0] - KR_HW, name + 'Ay': g[1], name + 'Az': g[2],
                      name + 'Bx': g[0] + KR_HW, name + 'By': g[1], name + 'Bz': g[2]})


def kr_props(names, color=KR_VIOLET):
    out = []
    for n in names:
        out += [{'t': 'ball', 'r': KR_R, 'pt': n + 'R', 'color': color},
                G.rohr('p:%sA' % n, 'p:%sB' % n, 0.0165, '#2A2E37'),
                G.rohr('p:%sA' % n, 'p:%sR' % n, 0.0165, '#2A2E37'),
                G.rohr('p:%sB' % n, 'p:%sR' % n, 0.0165, '#2A2E37')]
    return out


# ---------- #2589 Wechselseitiges Kettlebell-Rudern ----------
# Zwei Kettlebells 16 kg (gelb), 25 cm auseinander (Griffe 12,5 cm neben der Mitte). Rechts vom Boden an den Bauch und zurück
# auf den Boden, die linke Hand hält ihre Kettlebell am Boden; dann links.
def akr_pose(er, el):
    p = kr_body()
    p = kr_arm(p, 'R', round(er, 4), 0.125)
    p = kr_arm(p, 'L', round(el, 4), 0.125)
    return kr_bell(kr_bell(p, 'R', 'KR'), 'L', 'KL')


def akr_poses():
    up = lambda t: 0.5 - 0.5 * math.cos(math.pi * t)
    keys = [(0, 'A', akr_pose(0.0, 0.0))]
    keys += [(f, 'R%d' % f, akr_pose(up(f / 22), 0.0)) for f in (7, 14)]
    keys.append((22, 'RO', akr_pose(1.0, 0.0)))
    keys.append((29, 'RB29', akr_pose(up(1 - 7 / 14), 0.0)))
    keys.append((36, 'M', akr_pose(0.0, 0.0)))
    keys += [(f, 'L%d' % f, akr_pose(0.0, up((f - 36) / 22))) for f in (43, 50)]
    keys.append((58, 'LO', akr_pose(0.0, 1.0)))
    keys.append((65, 'LB65', akr_pose(0.0, up(1 - 7 / 14))))
    return timed(keys, 72)


_AKR, _AKR_KEYS = akr_poses()
mv('ex-alternating-kettlebell-row', _AKR,
   ('Zwei Kettlebells 16 kg 25 cm auseinander; Fersen 35 cm, Knie 25°, Rücken gerade fast waagerecht; beide Hände am '
    'Henkel, Kettlebells am Boden.',
    {'RO': 'Rechts: Kettlebell vom Boden (Bügelmitte 28 cm) an den Bauch (78 cm), Schulterblatt zurück; links hält am Boden.',
     'M': 'Rechts absetzen.',
     'LO': 'Links genauso.'},
    'Becken und Rumpf bleiben ruhig.',
    'Rumpfdrehung.'),
   seq_of(_AKR_KEYS),
   {'cam': [-1.75, 1.75, 0.80], 'target': [0.0, -0.15, 0.55], 'lens': 30},
   props=kr_props(('KR', 'KL'), OL['KB_YELLOW']))


# ---------- #2590 Gorilla-Rudern wechselseitig mit Kurzhanteln ----------
# Fersen 80 cm, Fußspitzen 20° außen, Hüftgelenk 65 cm (Knie 59°); damit die gestreckten Arme die Griffe der liegenden
# Hanteln (Griffmitte 5,5 cm, Geräteblatt) erreichen, steht der Rücken fast waagerecht (GR_LEAN, gemessen Rumpf 88°).
# Hanteln 30 cm auseinander, Griffe längs (neutral), unter den Schultern 10 cm vor den Sprunggelenken. Zug: erst
# senkrecht, oben nach hinten an die Hüfte (70 cm); die andere Hand drückt auf die liegende Hantel.
GR_KNEE = 58.82                                # _bis: Hüftgelenk 65 cm (Becken 35 cm zurück)
GR_LEAN = 83.73                                # _bis: Arm gestreckt zum Griff am Boden 15 cm neben der Mitte
GR_HY = 0.35
GR_LOW = 0.055


def gr_body():
    return OL['st_body'](GR_KNEE, GR_LEAN, 0.40, 20.0, GR_HY)


def gr_target(p, sd, e):
    sx = 1 if sd == 'L' else -1
    S = joint(p, 'upperarm' + sd)
    H = joint(p, 'thigh' + sd)
    b = [sx * 0.15, S[1], GR_LOW]
    t = [sx * 0.19, H[1] - 0.10, 0.70]
    c = [b[0], b[1], t[2]]
    return [(1 - e) ** 2 * b[i] + 2 * e * (1 - e) * c[i] + e * e * t[i] for i in range(3)]


def gr_pose(er, el):
    p = gr_body()
    for sd, e in (('R', er), ('L', el)):
        sx = 1 if sd == 'L' else -1
        p = CA['arm_exact'](p, sd, gr_target(p, sd, round(e, 4)), [sx * 0.35, 0.5 + 0.4 * e, 0.3 + 0.5 * e])
    return p


def gr_poses():
    up = lambda t: 0.5 - 0.5 * math.cos(math.pi * t)
    keys = [(0, 'A', gr_pose(0.0, 0.0))]
    keys += [(f, 'R%d' % f, gr_pose(up(f / 19), 0.0)) for f in (6, 13)]
    keys.append((19, 'RO', gr_pose(1.0, 0.0)))
    keys += [(f, 'RB%d' % f, gr_pose(up(1 - (f - 19) / 17), 0.0)) for f in (25, 31)]
    keys.append((36, 'M', gr_pose(0.0, 0.0)))
    keys += [(f, 'L%d' % f, gr_pose(0.0, up((f - 36) / 19))) for f in (42, 49)]
    keys.append((55, 'LO', gr_pose(0.0, 1.0)))
    keys += [(f, 'LB%d' % f, gr_pose(0.0, up(1 - (f - 55) / 17))) for f in (61, 67)]
    return timed(keys, 72)


_GR, _GR_KEYS = gr_poses()
mv('ex-alternative-dumbbell-gorilla-rows', _GR,
   ('Zwei Kurzhanteln längs zwischen den Füßen, 30 cm auseinander; Fersen 80 cm, Fußspitzen 20° außen, Hüftgelenk '
    '65 cm, Rücken fast waagerecht; beide Hände an den Griffen.',
    {'RO': 'Rechts: Hantel erst senkrecht, oben nach hinten an die rechte Hüfte (70 cm); die linke Hand drückt auf die '
           'liegende Hantel.',
     'M': 'Absetzen.',
     'LO': 'Links gespiegelt.'},
    'Becken waagerecht, Rumpf dreht höchstens 10°.',
    'Rumpf dreht mit.'),
   seq_of(_GR_KEYS),
   {'cam': [-1.75, -1.75, 0.80], 'target': [0.0, -0.10, 0.45], 'lens': 30},
   props=[{'t': 'dumbbells', 'axis': 'y'}])


# ---------- #2591 Schulterblatt zurückziehen mit Band ----------
# Pfosten (Stahlrohr Ø 8 cm) 70 cm vor dem Körper vor der rechten Schulter, langes Loop-Band (rot) auf 145 cm um den
# Pfosten und um den rechten Oberarm über dem Ellbogen. Stand; rechter Oberarm waagerecht nach vorn, Ellbogen 90°,
# Unterarm senkrecht. Der Zug zieht die Schulter nach vorn (Schlüsselbein 25° vor); Zurückziehen bis zur Ruhelage
# (Schlüsselbein 18° hinter der Querachse), Ellbogen 12 cm zurück; Ellbogenwinkel und Rumpf bleiben.
from ablauf_lib import on, rest_of  # noqa: E402

BSR_POST = (-0.165, -0.70)
BSR_CLAV = (-25.0, 18.0)


def bsr_pose(e):
    p = CX['stand'](0.0, {'L': (0.10, 0.0), 'R': (-0.10, 0.0)}, 3.0)
    phi = math.radians(BSR_CLAV[0] + (BSR_CLAV[1] - BSR_CLAV[0]) * e)
    p['clavR'] = dir_to('clavR', [-0.162 * math.cos(phi), 0.162 * math.sin(phi), 0.011])
    p['upperarmR'] = dir_to('upperarmR', [0.0, -1.0, 0.0])
    p['forearmR'] = dir_to('forearmR', [0.0, 0.0, 1.0])
    p['handR'] = dir_to('handR', [0.0, 0.08, 1.0])
    return p


def bsr_band(pa):
    """Loop-Band (band.md) um den Pfosten auf 145 cm und um den rechten Oberarm 4 cm über dem Ellbogen."""
    from lib import fk
    s, el = fk(pa, ROOT0)['upperarmR']
    d = [el[i] - s[i] for i in range(3)]
    n = math.sqrt(sum(x * x for x in d))
    c0 = [el[i] - d[i] / n * 0.06 for i in range(3)]
    c1 = [el[i] - d[i] / n * 0.03 for i in range(3)]
    out = [{'t': 'line', 'from': on('upperarmR', rest_of(pa, 'upperarmR', c0)),
            'to': on('upperarmR', rest_of(pa, 'upperarmR', c1)), 'r': 0.05, 'band': True}]
    m = [el[i] - d[i] / n * 0.045 for i in range(3)]
    for dz in (-0.012, 0.012):
        end = [m[0], m[1], m[2] + dz + (0.045 if dz > 0 else -0.045)]
        out.append({'t': 'line', 'from': [BSR_POST[0], BSR_POST[1] + 0.04, 1.45 + dz],
                    'to': on('upperarmR', rest_of(pa, 'upperarmR', end)), 'r': 0.006, 'band': True})
    return out


def bsr_props():
    x, y = BSR_POST
    return [G.rohr([x, y, 0.0], [x, y, 1.80], 0.04, G.SCHWARZ),
            G.quader(x - 0.20, x + 0.20, y - 0.20, y + 0.20, 0.0, 0.02, G.SCHWARZ)] + bsr_band(bsr_pose(0.0))


_BSR, _BSR_KEYS = _updown(bsr_pose, 19, 15, 33)
mv('ex-banded-scapular-retraction', _BSR,
   ('Pfosten 70 cm vor dem Körper, langes Loop-Band auf 145 cm (Schulterhöhe) um den Pfosten und um den rechten '
    'Oberarm über dem Ellbogen; Stand, rechter Oberarm waagerecht nach vorn, Ellbogen 90°, Unterarm senkrecht; das gespannte Band zieht '
    'die Schulter nach vorn.',
    {'O': 'Schulterblatt zur Wirbelsäule ziehen: Ellbogen 12 cm nach hinten, waagerecht; halten.',
     'D48': 'Langsam lösen, die Schulter geht wieder nach vorn.'},
    'Ellbogenwinkel, Rumpf.',
    'Rumpf dreht.'),
   seq_of(_BSR_KEYS),
   {'cam': [-2.3, 0.3, 1.90], 'target': [0.0, -0.25, 1.25], 'lens': 35},
   props=bsr_props())


# ---------- Langhantelrudern vorgebeugt (#2592 und folgende) ----------
# Fersen 30 cm, Fußspitzen gerade, Knie 20°, Oberkörper 45° vor (BR_LEAN, gemessen), Hüfte zurück; Arme hängen
# senkrecht, Stange über dem Mittelfuß (lb_hang_clear). Zug: Stange fast senkrecht an den Bauch unter dem Nabel (oben
# 3 cm zum Körper), Ellbogen nach hinten oben, Schulterblätter rücken zusammen (Schlüsselbeine drehen um die
# Rumpfachse nach hinten).
BR_KNEE = 20.0
BR_LEAN = 44.4                                 # gemessen Rumpf 45°
BR_HY = 0.21                                   # Schultergelenke über der Stange (10 cm vor den Sprunggelenken)
BR_PLATE = (0.225, 0.065, '#2456B8')           # 2 × 20 kg, Ø 45 cm: 60 kg
BR_BELLY = 0.125                               # Stangenmitte vor der Rumpfachse am Bauch


def br_body(lean=BR_LEAN, hy=BR_HY):
    return OL['lb_body'](BR_KNEE, lean, hy, x=0.15, out=0.0)


def _rot(v, k, a):
    c, s_ = math.cos(a), math.sin(a)
    d = sum(v[i] * k[i] for i in range(3))
    kx = [k[1] * v[2] - k[2] * v[1], k[2] * v[0] - k[0] * v[2], k[0] * v[1] - k[1] * v[0]]
    return [v[i] * c + kx[i] * s_ + k[i] * d * (1 - c) for i in range(3)]


def trunk_axes(p):
    """Rumpfachse u (Hüftgelenke → Schultergelenke, normiert) und Bauchrichtung n (senkrecht dazu, nach vorn)."""
    H = [(joint(p, 'thighL')[i] + joint(p, 'thighR')[i]) / 2 for i in range(3)]
    S = [(joint(p, 'upperarmL')[i] + joint(p, 'upperarmR')[i]) / 2 for i in range(3)]
    u = [S[i] - H[i] for i in range(3)]
    n_ = math.sqrt(sum(c * c for c in u))
    u = [c / n_ for c in u]
    f = [0.0, -1.0, 0.0]
    d = sum(f[i] * u[i] for i in range(3))
    n = [f[i] - d * u[i] for i in range(3)]
    m = math.sqrt(sum(c * c for c in n))
    return H, S, u, [c / m for c in n]


def retract(p, deg):
    """Schulterblätter zusammen: beide Schlüsselbeine um die Rumpfachse deg° nach hinten drehen (negativ: nach vorn,
    Schultern vorgezogen)."""
    from lib import fk
    H, S, u, n = trunk_axes(p)
    f = fk(p, ROOT0)
    q = dict(p)
    for sd in 'LR':
        a, b = f['clav' + sd]
        v = [b[i] - a[i] for i in range(3)]
        for sg in (1, -1):
            w = _rot(v, u, sg * math.radians(abs(deg)))
            if (sum((w[i] - v[i]) * n[i] for i in range(3)) <= 0) == (deg >= 0):
                break
        q['clav' + sd] = dir_to('clav' + sd, w)
    return q


def belly_bar(p, a):
    """Stangenmitte am Bauch: a über den Hüftgelenken entlang der Rumpfachse, BR_BELLY davor."""
    H, S, u, n = trunk_axes(p)
    return [0.0] + [H[i] + a * u[i] + BR_BELLY * n[i] for i in (1, 2)]


def br_row(p, e, top, gx, ret=6.0, pole=(0.25, 0.7, 0.6), twist=0.0):
    """e = 0 Arme hängen (Stange lb_hang_clear), 1 Stange am Bauch (top über den Hüftgelenken entlang der Rumpfachse);
    erst steigt die Stange, oben geht sie zum Körper."""
    p = retract(p, ret * e)
    b = OL['lb_hang_clear'](p, bar_y=OL['LB_Y'], gx=gx)
    b0 = [b['BBx'], b['BBy'], b['BBz']]
    if e > 0:
        t = belly_bar(p, top)
        bar = [0.0, b0[1] + (t[1] - b0[1]) * e ** 3, b0[2] + (t[2] - b0[2]) * e]
        b = OL['lb_set'](p, bar, gx, pole=lambda sx: [sx * pole[0], pole[1], pole[2]])
    return CA['twist_arms'](b, twist) if twist else b


def br_pose(e, top=0.16, gx=OL['LB_GX'], body=None, **kw):
    return br_row(br_body(*(body or ())), round(e, 4), top, gx, **kw)


# ---------- #2592 Langhantelrudern im Obergriff ----------
# Wie Rudern mit Langhantel, Obergriff schulterbreit (Handmitten 50 cm); Stange 62 → 91 cm an den unteren Bauch.
_BRO, _BRO_KEYS = _updown(lambda e: br_pose(e, 0.14, 0.25), 22, 7, 43)
mv('ex-barbell-row-overhand', _BRO,
   ('Langhantel 60 kg (Scheiben Ø 45 cm); Fersen 30 cm, Knie 20°, Oberkörper 45° vor, Rücken gerade; Obergriff '
    'schulterbreit (Handmitten 50 cm), Arme hängen senkrecht, Stange über dem Mittelfuß.',
    {'O': 'Ziehen: Stange fast senkrecht an den unteren Bauch (91 cm), Ellbogen nach hinten oben am Rumpf vorbei; '
          'kurz halten.',
     'D47': 'Absenken auf derselben Bahn, bis die Arme gestreckt sind.'},
    'Oberkörper 45°.',
    'Schwung.'),
   seq_of(_BRO_KEYS),
   {'cam': [-2.6, -1.6, 0.95], 'target': [0.0, -0.05, 0.80], 'lens': 32},
   props=G.langhantel('BB', scheibe=BR_PLATE))


# ---------- #2593 Langhantelrudern im Untergriff ----------
# Wie Rudern mit Langhantel, Untergriff 50 cm (Handflächen nach vorn, Unterarme 180° gedreht); Ellbogen dicht am Rumpf,
# Stange an den Bauchnabel.
_BRU, _BRU_KEYS = _updown(lambda e: br_pose(e, 0.20, 0.25, pole=(0.05, 0.8, 0.5), twist=180.0), 22, 7, 43)
mv('ex-barbell-row-underhand', _BRU,
   ('Langhantel 60 kg (Scheiben Ø 45 cm); Fersen 30 cm, Knie 20°, Oberkörper 45° vor, Rücken gerade; Untergriff '
    '50 cm (Handflächen nach vorn), Arme hängen senkrecht, Stange über dem Mittelfuß.',
    {'O': 'Ziehen: Ellbogen dicht am Rumpf nach hinten, Stange an den Bauchnabel; kurz halten.',
     'D47': 'Absenken, bis die Arme gestreckt sind.'},
    'Oberkörper, Handgelenke gerade.',
    'Bizepscurl statt Rudern.'),
   seq_of(_BRU_KEYS),
   {'cam': [-2.6, -1.6, 0.95], 'target': [0.0, -0.05, 0.80], 'lens': 32},
   props=G.langhantel('BB', scheibe=BR_PLATE))


# ---------- Kurzhantelrudern vorgebeugt (#2594 und folgende) ----------
# Fersen 30 cm, Knie 20°, Oberkörper 75° vor (DR_LEAN, gemessen), Becken 30 cm zurück; Neutralgriff, Arme hängen unter
# den Schultern. Zug: erst senkrecht, dann nach hinten oben, Hanteln neben die Hüfte (78 cm, 5 cm neben dem Rumpf).
DR_LEAN = 72.0                                 # gemessen Rumpf 75°
DR_HY = 0.30


def dr_body(lean=DR_LEAN, hy=DR_HY):
    return OL['lb_body'](20.0, lean, hy, x=0.15, out=0.0)


def dr_target(p, sd, e, top=0.78, side=0.20, fwd=0.05):
    """e = 0 Arm gestreckt senkrecht unter der Schulter, 1 Hantel neben der Hüfte (Höhe top, side neben der Mitte,
    fwd vor dem Hüftgelenk)."""
    sx = 1 if sd == 'L' else -1
    S = joint(p, 'upperarm' + sd)
    H = joint(p, 'thigh' + sd)
    b = [S[0], S[1], S[2] - CA['_arm_len'](sd) + 1e-4]
    t = [sx * side, H[1] - fwd, top]
    c = [b[0], b[1], t[2]]
    return [(1 - e) ** 2 * b[i] + 2 * e * (1 - e) * c[i] + e * e * t[i] for i in range(3)]


def dr_pose(er, el=None, **kw):
    p = dr_body()
    for sd, e in (('R', er), ('L', er if el is None else el)):
        sx = 1 if sd == 'L' else -1
        e = round(e, 4)
        p = CA['arm_exact'](p, sd, dr_target(p, sd, e, **kw), [sx * 0.3, 0.6 + 0.3 * e, 0.4 + 0.4 * e])
    return p


# ---------- #2594 Vorgebeugtes Kurzhantelrudern ----------
_DRB, _DRB_KEYS = _updown(dr_pose, 22, 7, 43)
mv('ex-bent-over-dumbbell-rows', _DRB,
   ('Zwei Kurzhanteln 16 kg; Fersen 30 cm, Knie 20°, Oberkörper 75° vor, Rücken gerade; Neutralgriff, Arme hängen '
    'unter den Schultern.',
    {'O': 'Ziehen: Ellbogen nach hinten, Hanteln im Bogen neben die Hüfte (78 cm, 5 cm neben dem Rumpf); kurz halten.',
     'D47': 'Absenken, bis die Arme gestreckt sind.'},
    'Oberkörper.',
    'Aufrichten.'),
   seq_of(_DRB_KEYS),
   {'cam': [-3.0, 0.0, 0.80], 'target': [0.0, -0.05, 0.70], 'lens': 35},
   props=[{'t': 'dumbbells', 'axis': 'y'}])


# ---------- Landmine (Langhantel mit einem Ende in der Bodenhülse) ----------
# Drehpunkt 5 cm über dem Boden; Pose-Punkte LM0 (Drehpunkt) … LM8 (Stangenende) wie ablauf_rotation.with_landmine,
# Scheibe 20 kg (Ø 45 cm, 6,5 cm) an der äußeren Hülse.
LM_PLATE = (0.225, 0.065, '#2456B8')


def lm_points(p, g, P, plate=LM_PLATE):
    """Stange vom Drehpunkt P durch den Punkt g."""
    d = [g[i] - P[i] for i in range(3)]
    n = math.sqrt(sum(c * c for c in d))
    u = [c / n for c in d]
    q = dict(p)
    for k, r in enumerate((0.0, 0.30, 0.415, 0.445, 1.755, 1.785, 1.79, 1.79 + plate[1], 2.20)):
        q.update({'LM%d%s' % (k, ax): P[i] + r * u[i] for i, ax in enumerate('xyz')})
    return q


def lm_on_sphere(P, r, x, z, front=True):
    """Punkt mit x und z im Abstand r vom Drehpunkt P (vor oder hinter dem Drehpunkt)."""
    h = math.sqrt(max(r * r - (x - P[0]) ** 2 - (z - P[2]) ** 2, 0.0))
    return [x, P[1] - h if front else P[1] + h, z]


# ---------- #2595 Einarmiges Langhantelrudern an der Landmine, vorgebeugt ----------
# Landmine 1,66 m hinter der rechten Hand, Stange 15° nach außen (läuft außen am rechten Bein vorbei), Scheibe vorn.
# Schrittstellung links vorn (Knie links 36°, rechts 41°), Oberkörper 70° vor; die rechte Hand greift die Stange 1,70 m
# vom Drehpunkt (kurz vor dem Bund) senkrecht unter der Schulter auf 40 cm; linke Hand auf dem linken Knie.
# Zug: Hand im Bogen um den Drehpunkt an die Hüfte (80 cm), Ellbogen nach hinten oben.
OLB_FEET = {'L': (0.15, -0.35), 'R': (-0.15, 0.10)}
OLB_KNEE = 36.05                               # _bis: Griff gestreckt senkrecht unter der Schulter auf 40 cm
OLB_LEAN = 67.5                                # gemessen Rumpf 70°
OLB_HY = -0.10
OLB_R = 1.70
OLB_OUT = 15.0


def olb_body():
    p = CX['stand'](OLB_LEAN, OLB_FEET, OLB_KNEE, hip_y=OLB_HY, knee_leg='L')
    K = joint(p, 'shinL')
    return CA['arm_exact'](p, 'L', [K[0] - 0.01, K[1] - 0.05, K[2] + 0.07], [0.6, 0.3, 0.2])


def olb_pivot():
    p = olb_body()
    S = joint(p, 'upperarmR')
    g = [S[0], S[1], S[2] - CA['_arm_len']('R') + 1e-4]
    h = math.sqrt(OLB_R ** 2 - (g[2] - 0.05) ** 2)
    a = math.radians(OLB_OUT)
    return [g[0] - h * math.sin(a), g[1] + h * math.cos(a), 0.05]


OLB_P = olb_pivot()


def olb_pose(e, P=None):
    P = P or OLB_P
    p = olb_body()
    S = joint(p, 'upperarmR')
    H = joint(p, 'thighR')
    z = S[2] - CA['_arm_len']('R') + 1e-4 + (0.80 - (S[2] - CA['_arm_len']('R') + 1e-4)) * e
    x = S[0] + (-0.21 - S[0]) * e
    g = lm_on_sphere(P, OLB_R, x, z, front=True)
    p = CA['arm_exact'](p, 'R', g, [-0.2, 0.6 + 0.3 * e, 0.4 + 0.4 * e])
    return lm_points(p, g, P)


_OLB, _OLB_KEYS = _updown(lambda e: olb_pose(round(e, 4)), 19, 7, 41)
mv('ex-bent-over-one-arm-long-bar-row', _OLB,
   ('Landmine hinter der Figur, Langhantel mit 20-kg-Scheibe vorn, läuft außen am rechten Bein vorbei; Schrittstellung '
    'links vorn, Oberkörper 70° vor, linke Hand auf dem linken Knie; rechte Hand an der Stange kurz vor dem Bund, Arm '
    'gestreckt, Hand 40 cm.',
    {'O': 'Ziehen: Hand im Bogen um den Drehpunkt an die Hüfte (80 cm), Ellbogen nach hinten oben; kurz halten.',
     'D42': 'Absenken, bis der Arm gestreckt ist.'},
    'Rumpf.',
    'Aufdrehen.'),
   seq_of(_OLB_KEYS),
   {'cam': [-2.0, 2.0, 0.90], 'target': [0.0, -0.20, 0.60], 'lens': 30},
   props=G.landmine(tuple(OLB_P), scheibe=LM_PLATE))


# ---------- #2596 Langhantelrudern im Untergriff, Oberkörper 60° ----------
# Wie #2593, Oberkörper 60° vor (BRR_BODY: gemessen Rumpf 60°, Schultergelenke über der Stange); Stange an den Bauch.
BRR_BODY = (58.5, 0.295)

_BRR, _BRR_KEYS = _updown(lambda e: br_pose(e, 0.18, 0.25, body=BRR_BODY, pole=(0.05, 0.8, 0.5), twist=180.0),
                          22, 7, 43)
mv('ex-bent-over-rowing-reverse', _BRR,
   ('Langhantel 60 kg (Scheiben Ø 45 cm); Fersen 30 cm, Knie 20°, Oberkörper 60° vor, Rücken gerade; Untergriff '
    '50 cm (Handflächen nach vorn), Arme hängen senkrecht, Stange über dem Mittelfuß.',
    {'O': 'Ziehen: Stange senkrecht an den Bauch, Ellbogen dicht am Rumpf nach hinten; kurz halten.',
     'D47': 'Absenken, bis die Arme gestreckt sind.'},
    'Oberkörper 60°.',
    'Aufrichten.'),
   seq_of(_BRR_KEYS),
   {'cam': [-2.6, -1.6, 0.95], 'target': [0.0, -0.05, 0.75], 'lens': 32},
   props=G.langhantel('BB', scheibe=BR_PLATE))


# ---------- #2597 Vorgebeugtes Rudern im Obergriff ----------
# Wie Vorgebeugtes Rudern im Untergriff (Knie 20°, Oberkörper 75° vor), Obergriff 60 cm; Ellbogen 45° vom Körper nach
# hinten oben, Stange senkrecht unter den Schultern an die untere Brust.
BRW_BODY = (DR_LEAN, 0.335)

_BRW, _BRW_KEYS = _updown(lambda e: br_pose(e, 0.38, 0.30, body=BRW_BODY, pole=(0.7, 0.4, 0.6)), 22, 7, 43)
mv('ex-bent-over-rowing', _BRW,
   ('Langhantel 60 kg (Scheiben Ø 45 cm); Fersen 30 cm, Knie 20°, Oberkörper 75° vor, Rücken gerade; Obergriff '
    '60 cm, Arme hängen senkrecht unter den Schultern.',
    {'O': 'Ziehen: Ellbogen 45° vom Körper nach hinten oben, Stange senkrecht an die untere Brust; kurz halten.',
     'D47': 'Absenken, bis die Arme gestreckt sind.'},
    'Oberkörper.',
    'Aufrichten.'),
   seq_of(_BRW_KEYS),
   {'cam': [-2.6, -1.6, 0.90], 'target': [0.0, -0.05, 0.70], 'lens': 32},
   props=G.langhantel('BB', scheibe=BR_PLATE))


# ---------- #2598 Beidarmiges Rudern an der Landmine (T-Stange ohne Griff) ----------
# Stange zwischen den Füßen (Fersen 40 cm), Drehpunkt hinter der Figur, Scheibe 10 kg (Stahl, Ø 33 cm) vorn. Knie 25°,
# Oberkörper 70° vor; beide Hände hintereinander an der Stange kurz hinter der Scheibe (rechts 1,70 m, links 1,745 m vom
# Drehpunkt), Arme gestreckt (Hände 47 cm). Zug im Bogen um den Drehpunkt, bis die Scheibe an der Brust anliegt
# (Hände 71 cm, TLB_TOP: Scheibenrand 12 cm vor der Rumpfachse).
TLB_LEAN = 67.0                                # gemessen Rumpf 70°
TLB_HY = 0.15
TLB_R = (1.70, 1.745)
TLB_PLATE = (0.165, 0.03, '#24272F')
TLB_TOP = 0.71


def tlb_body():
    return OL['lb_body'](25.0, TLB_LEAN, TLB_HY, x=0.20, out=10.0)


def _tlb_grip(p):
    S = [(joint(p, 'upperarmL')[i] + joint(p, 'upperarmR')[i]) / 2 for i in range(3)]
    dz = math.sqrt((CA['_arm_len']('R') - 1e-4) ** 2 - 0.165 ** 2)
    return [0.0, S[1], S[2] - dz]


def tlb_pivot():
    g = _tlb_grip(tlb_body())
    return [0.0, g[1] + math.sqrt(TLB_R[0] ** 2 - (g[2] - 0.05) ** 2), 0.05]


TLB_P = tlb_pivot()


def tlb_pose(e, top=TLB_TOP, P=None):
    P = P or TLB_P
    p = tlb_body()
    g0 = _tlb_grip(p)
    z = g0[2] + (top - g0[2]) * e
    gr = lm_on_sphere(P, TLB_R[0], 0.0, z)
    u = [gr[i] - P[i] for i in range(3)]
    n = math.sqrt(sum(c * c for c in u))
    gl = [P[i] + u[i] / n * TLB_R[1] for i in range(3)]
    p = CA['arm_exact'](p, 'R', [gr[0] - 0.01, gr[1], gr[2]], [-0.5, 0.5 + 0.3 * e, 0.3 + 0.4 * e])
    p = CA['arm_exact'](p, 'L', [gl[0] + 0.01, gl[1], gl[2]], [0.5, 0.5 + 0.3 * e, 0.3 + 0.4 * e])
    return lm_points(p, gr, P, TLB_PLATE)


_TLB, _TLB_KEYS = _updown(lambda e: tlb_pose(round(e, 4)), 19, 7, 41)
mv('ex-bent-over-two-arm-long-bar-row', _TLB,
   ('Langhantel mit einem Ende in der Landmine hinter der Figur, 10-kg-Scheibe vorn; Stand über der Stange (Fersen '
    '40 cm), Knie 25°, Oberkörper 70° vor; beide Hände hintereinander an der Stange kurz hinter der Scheibe, Arme '
    'gestreckt.',
    {'O': 'Ziehen: Hände im Bogen um den Drehpunkt von 47 auf 71 cm, bis die Scheibe an der Brust anliegt; kurz '
          'halten.',
     'D42': 'Absenken, bis die Arme gestreckt sind.'},
    'Oberkörper.',
    'Aufrichten.'),
   seq_of(_TLB_KEYS),
   {'cam': [-2.6, -1.0, 0.90], 'target': [0.0, -0.20, 0.70], 'lens': 32},
   props=G.landmine(tuple(TLB_P), scheibe=TLB_PLATE))


# ---------- #2599 Vorgebeugtes Kurzhantelrudern, Handflächen innen ----------
# Wie #2594; Ellbogen eng am Körper (Hanteln 4 cm neben dem Rumpf an die Hüfte), oben 0,7 s halten.
_DRP, _DRP_KEYS = _updown(lambda e: dr_pose(e, side=0.19), 22, 17, 43)
mv('ex-bent-over-two-dumbbell-row-with-palms-in', _DRP,
   ('Zwei Kurzhanteln; Fersen 30 cm, Knie 20°, Oberkörper 75° vor, Rücken gerade; Handflächen zueinander, Arme hängen '
    'unter den Schultern.',
    {'O': 'Ziehen: Ellbogen eng am Körper nach hinten, Hanteln im Bogen an die Hüfte (78 cm).',
     'O2': 'Oben halten.',
     'D57': 'Absenken, bis die Arme gestreckt sind.'},
    'Oberkörper.',
    'Ellbogen abgespreizt.'),
   seq_of(_DRP_KEYS),
   {'cam': [-3.0, 0.0, 0.80], 'target': [0.0, -0.05, 0.70], 'lens': 35},
   props=[{'t': 'dumbbells', 'axis': 'y'}])


# ---------- #2600 Vorgebeugtes Kurzhantelrudern im Obergriff ----------
# Wie #2594, Handrücken nach vorn (Unterarme 90° nach innen gedreht, Hantelachsen in einer Linie); Ellbogen 60°
# abgespreizt, Hanteln senkrecht unter den Schultern bis unter die Brust (72 cm).
def dro_pose(e):
    p = dr_body()
    e = round(e, 4)
    for sd in 'RL':
        sx = 1 if sd == 'L' else -1
        S = joint(p, 'upperarm' + sd)
        z0 = S[2] - CA['_arm_len'](sd) + 1e-4
        p = CA['arm_exact'](p, sd, [S[0], S[1], z0 + (0.72 - z0) * e], [sx * 0.87, 0.2, 0.45])
    return CA['twist_arms'](p, -90.0)


_DRO, _DRO_KEYS = _updown(dro_pose, 22, 17, 43)
mv('ex-bent-over-two-dumbbell-row', _DRO,
   ('Zwei Kurzhanteln; Fersen 30 cm, Knie 20°, Oberkörper 75° vor, Rücken gerade; Handrücken nach vorn, '
    'Hantelachsen in einer Linie, Arme hängen unter den Schultern.',
    {'O': 'Ziehen: Ellbogen 60° abgespreizt nach hinten oben, Hanteln senkrecht bis unter die Brust (72 cm).',
     'O2': 'Oben halten.',
     'D57': 'Absenken, bis die Arme gestreckt sind.'},
    'Oberkörper, Kopf.',
    'Schwung.'),
   seq_of(_DRO_KEYS),
   {'cam': [-3.0, 0.0, 0.80], 'target': [0.0, -0.05, 0.70], 'lens': 35},
   props=[{'t': 'dumbbells'}])


# ---------- #2601 Rudern im Kniehang an der Klimmzugstange ----------
# Klimmzugstange 225 cm; Kniekehlen über der Stange (Kniegelenke 5 cm über der Oberkante, 20 cm auseinander),
# Unterschenkel hängen jenseits der Stange; Obergriff 70 cm. Der Rumpf hängt mit der Brust nach oben schräg unter die
# Stange, Arme gestreckt (Schultergelenke 165 cm unter den Händen). Zug: Ellbogen beugen, Schultern steigen im Bogen um
# die Knie, bis die Hüfte 125° gebeugt ist (mehr lässt der Oberschenkel am Bauch nicht zu).
HMR_K = 2.30
HMR_SHIN = (0.25, -0.97)


def _circle_hip(K, S, a=0.45, b=0.452):
    """Hüfte (y, z) mit Abstand a zum Knie K und b zu den Schultern S, auf der Seite −y."""
    dy, dz = S[0] - K[0], S[1] - K[1]
    d = math.hypot(dy, dz)
    t = (a * a - b * b + d * d) / (2 * d)
    h = math.sqrt(max(a * a - t * t, 0.0))
    m = (K[0] + t * dy / d, K[1] + t * dz / d)
    c = [(m[0] + h * dz / d, m[1] - h * dy / d), (m[0] - h * dz / d, m[1] + h * dy / d)]
    return min(c, key=lambda q: q[0])


def hmr_pose(sy, sz):
    from ablauf_lib import body
    from lib import fk, tilt
    H = _circle_hip((0.0, HMR_K), (sy, sz))
    a = math.atan2(-(sy - H[0]), sz - H[1])
    p = tilt(body((0.0, 0.0, 0.95), 0.0), gx=math.degrees(a))
    f = fk(p, ROOT0)
    hm = [(f['thighL'][0][i] + f['thighR'][0][i]) / 2 for i in range(3)]
    p = dict(p, dy=p['dy'] + H[0] - hm[1], dz=p['dz'] + H[1] - hm[2], dx=p['dx'] - hm[0])
    for sd, sx in (('L', 1), ('R', -1)):
        hp = joint(p, 'thigh' + sd)
        p['thigh' + sd] = dir_to('thigh' + sd, [sx * 0.10 - hp[0], -hp[1], HMR_K - hp[2]])
        p['shin' + sd] = dir_to('shin' + sd, [0.0, HMR_SHIN[0], HMR_SHIN[1]])
        p['foot' + sd] = dir_to('foot' + sd, [0.0, -HMR_SHIN[1] * 0.9, HMR_SHIN[0] + 0.3])
    for sd, sx in (('L', 1), ('R', -1)):
        p = CA['arm_exact'](p, sd, [sx * 0.35, 0.0, 2.234], [sx * 0.5, 0.4, -1.0])
    return p


HMR_START = (0.0, 1.693)                       # Arme gestreckt: Schultergelenke 165 cm
HMR_TOP = (0.08, 1.90)                         # Hüfte 125°: Schultergelenke 188 cm


def hmr_at(e):
    e = round(e, 4)
    return hmr_pose(*[HMR_START[i] + (HMR_TOP[i] - HMR_START[i]) * e for i in range(2)])


_HMR, _HMR_KEYS = _updown(hmr_at, 24, 7, 41)
mv('ex-bodyweight-mid-row', _HMR,
   ('Klimmzugstange 225 cm; Kniekehlen über der Stange zwischen den Händen, Unterschenkel hängen jenseits der Stange; '
    'Obergriff 70 cm; der Rumpf hängt mit der Brust nach oben schräg unter der Stange (45°), Arme gestreckt, '
    'Schultergelenke 165 cm.',
    {'O': 'Ziehen: Ellbogen beugen, Schulterblätter zurück; die Schultern steigen im Bogen um die Knie auf 188 cm, '
          'bis der Oberschenkel am Bauch ist.',
     'D47': 'Absenken, bis die Arme gestreckt sind.'},
    'Kniekehlen an der Stange.',
    'Mit den Beinen ziehen.'),
   seq_of(_HMR_KEYS),
   {'cam': [-2.6, 1.4, 1.90], 'target': [0.0, -0.05, 1.95], 'lens': 40},
   props=G.klimmzugstange(0.0))


# ---------- Ruderzug sitzend (#1907, geraete.ruderzug) ----------
# Hüftgelenke über der Bank (Sitz 45 cm, Hüftgelenk 53,5 cm), 12 cm hinter dem vorderen Bankende; Fußballen an den
# Fußplatten (Sprunggelenke 22 cm hoch, RZ_ANK: Knie 20°), Umlenkrolle zwischen den Füßen auf 40 cm.
RZ_HIP = (0.0, 0.0, 0.535)
RZ_ANK = (0.12, -0.7606, 0.22)                 # _bis: Knie 20°
RZ_ROLLE = (0.0, -0.80, 0.40)
RZ_FRONT = -0.12


def rz_body(lean=0.0, head=None):
    from ablauf_lib import ankle_to, body
    p = body(RZ_HIP, lean, head=head)
    for sd, sx in (('L', 1), ('R', -1)):
        p = ankle_to(p, sd, [sx * RZ_ANK[0], RZ_ANK[1], RZ_ANK[2]], pole=(0.0, -1.0, 1.0))
        p['foot' + sd] = dir_to('foot' + sd, [0.0, -math.sin(math.radians(25)), math.cos(math.radians(25))])
    return p


def rz_props(pa, ziel, pt=None, last=6):
    """Station mit Seil zum Griff; ziel = Ende des Seils (Pose-Punkt 'p:…' oder 'handR' usw.), pt = dessen Lage in
    der Ausgangspose pa (Welt) für die Seillänge."""
    out = G.ruderzug(RZ_FRONT, ziel, rolle=RZ_ROLLE, last=last)
    r = [RZ_ROLLE[0], RZ_ROLLE[1] + 0.05, RZ_ROLLE[2]]
    return G.mit_seil(out, round(math.dist(r, pt), 4))


def rope_props(c='RC'):
    """Trizepsseil (kabelzug.md): zwei Stränge Ø 3 cm von der Öse (Pose-Punkt c) zu den Händen."""
    return [{'t': 'line', 'from': 'p:' + c, 'to': h, 'r': 0.015, 'color': '#2A2E37'} for h in ('handL', 'handR')] + \
        [{'t': 'ball', 'r': 0.025, 'pt': c, 'color': '#8C93A0'}]


def rope_at(p, rolle=RZ_ROLLE, strand=0.35):
    """Öse des Seils: von der Mitte der Hände Richtung Rolle, so dass die Stränge (strand) gespannt sind."""
    from ablauf_carry import _grip
    gl, gr = _grip(p, 'L'), _grip(p, 'R')
    m = [(gl[i] + gr[i]) / 2 for i in range(3)]
    h = math.dist(gl, gr) / 2
    d = [rolle[i] - m[i] for i in range(3)]
    n = math.sqrt(sum(c * c for c in d))
    k = math.sqrt(max(strand * strand - h * h, 0.0))
    c = [m[i] + k * d[i] / n for i in range(3)]
    return dict(p, RCx=c[0], RCy=c[1], RCz=c[2])


# ---------- #2602 Rudern für die hintere Schulter am Seil ----------
# Sitz am Ruderzug, Rumpf senkrecht; Trizepsseil im Obergriff, Arme gestreckt waagerecht vor der Brust (Hände 10 cm
# auseinander), Ellbogen nach außen gedreht. Zug: Ellbogen auf Schulterhöhe im waagerechten Bogen nach außen hinten bis
# 10 cm hinter die Schultern, Seil zum Hals (Enden 20 cm auseinander).
def rdr_top(p, sd):
    """Oben: Ellbogen auf Schulterhöhe 27 cm außen und 10 cm hinter dem Schultergelenk; Unterarm schräg nach vorn
    innen, Hände neben dem Kopf (Seilenden etwa 50 cm auseinander, mehr lassen die Stränge nicht zu)."""
    sx = 1 if sd == 'L' else -1
    S = joint(p, 'upperarm' + sd)
    E = [S[0] + sx * 0.27, S[1] + 0.10, S[2]]
    lf = CA['_blen']('forearm' + sd) + 0.45 * CA['_blen']('hand' + sd) - 1e-4
    d = [-sx * 0.5, -0.85, 0.15]
    n = math.sqrt(sum(c * c for c in d))
    return E, [E[i] + lf * d[i] / n for i in range(3)]


def rdr_pose(e):
    p = rz_body()
    e = round(e, 4)
    for sd, sx in (('L', 1), ('R', -1)):
        S = joint(p, 'upperarm' + sd)
        L = CA['_arm_len'](sd) - 1e-4
        a = [sx * 0.05, S[1] - math.sqrt(L * L - (abs(S[0]) - 0.05) ** 2), S[2]]
        E, b = rdr_top(p, sd)
        c = [b[0] + sx * 0.20, (a[1] + b[1]) / 2, S[2] + 0.02]        # Bogen nach außen
        t = [(1 - e) ** 2 * a[i] + 2 * e * (1 - e) * c[i] + e * e * b[i] for i in range(3)]
        m = [(S[i] + b[i]) / 2 for i in range(3)]
        pe = [E[i] - m[i] for i in range(3)]
        pole = [sx * 1.0 * (1 - e) + pe[0] * 4 * e, 0.25 * (1 - e) + pe[1] * 4 * e, -0.15 * (1 - e) + pe[2] * 4 * e]
        p = CA['arm_exact'](p, sd, t, pole)
    return rope_at(CA['twist_arms'](p, -90.0))


_RDR, _RDR_KEYS = _updown(rdr_pose, 24, 14, 44)
_RDR_C = [_RDR['A']['RCx'], _RDR['A']['RCy'], _RDR['A']['RCz']]
mv('ex-cable-rope-rear-delt-rows', _RDR,
   ('Ruderzug sitzend mit Trizepsseil; Sitz, Fußballen an den Platten, Rumpf senkrecht; Seil im Obergriff, Arme '
    'gestreckt waagerecht vor der Brust, Ellbogen nach außen gedreht.',
    {'O': 'Ziehen: Ellbogen auf Schulterhöhe im waagerechten Bogen nach außen hinten bis hinter die Schultern, Seil '
          'zum Hals (Enden 20 cm auseinander).',
     'O2': 'Halten.',
     'D56': 'Zurück, bis die Arme gestreckt sind.'},
    'Rumpf.',
    'Ellbogen sinken.'),
   seq_of(_RDR_KEYS),
   {'cam': [-1.9, 1.2, 1.80], 'target': [0.0, -0.30, 0.85], 'lens': 30},
   props=rz_props(_RDR['A'], 'p:RC', _RDR_C) + rope_props())


def vgrip_props(c='VC'):
    """V-Griff (ruderzug.md): zwei Neutralgriffe 15 cm auseinander (in den Händen), Bügel zur Öse c vor den Händen."""
    out = []
    for h in ('handL', 'handR'):
        out.append({'t': 'line', 'from': {'at': h, 'off': [0.0, 0.0, -0.06]}, 'to': {'at': h, 'off': [0.0, 0.0, 0.06]},
                    'r': 0.016, 'color': '#2A2E37'})
        out.append({'t': 'line', 'from': {'at': h, 'off': [0.0, 0.0, -0.06]}, 'to': 'p:' + c, 'r': 0.012,
                    'color': '#8C93A0', 'metal': 0.8})
    return out + [{'t': 'ball', 'r': 0.02, 'pt': c, 'color': '#8C93A0'}]


def vgrip_at(p, fwd=0.13):
    from ablauf_carry import _grip
    gl, gr = _grip(p, 'L'), _grip(p, 'R')
    m = [(gl[i] + gr[i]) / 2 for i in range(3)]
    d = [RZ_ROLLE[i] - m[i] for i in range(3)]
    n = math.sqrt(sum(c * c for c in d))
    return dict(p, VCx=m[0] + fwd * d[0] / n, VCy=m[1] + fwd * d[1] / n, VCz=m[2] - 0.06 + fwd * d[2] / n)


# ---------- #2603 Rudern am Kabelzug sitzend (V-Griff) ----------
# Sitz am Ruderzug, Knie 20°; Rumpf 10° vor, Schultern vorgezogen, Arme gestreckt, Hände am V-Griff (15 cm, Neutral-
# griff) 68 cm hoch. Aufrichten, ziehen: Griff waagerecht bis 3 cm vor den Bauch, Ellbogen dicht am Rumpf nach hinten,
# Schulterblätter zusammen; halten; zurück; Schultern und Rumpf gehen wieder vor.
CR_Z = 0.68
CR_BELLY = -0.16                              # Griffmitte 3 cm vor dem Bauch


def cr_pose(lean, e, sh, belly=None):
    """lean Rumpf vor, e Zug 0…1, sh Schlüsselbeine (−8 vorgezogen … +10 zusammen); belly = Griffmitte am Ende (y)."""
    belly = CR_BELLY if belly is None else belly
    p = retract(rz_body(lean), sh)
    for sd, sx in (('L', 1), ('R', -1)):
        S = joint(p, 'upperarm' + sd)
        L = CA['_arm_len'](sd) - 1e-4
        y0 = S[1] - math.sqrt(L * L - (S[2] - CR_Z) ** 2 - (abs(S[0]) - 0.075) ** 2)
        t = [sx * 0.075, y0 + (belly - y0) * e, CR_Z]
        p = CA['arm_exact'](p, sd, t, [sx * 0.25, 1.0, -0.3])
    return vgrip_at(p)


def cr_poses():
    c = lambda t: 0.5 - 0.5 * math.cos(math.pi * t)
    keys = [(0, 'A', cr_pose(10.0, 0.0, -8.0)), (4, 'A4', cr_pose(5.0, 0.0, -4.0)), (7, 'B', cr_pose(0.0, 0.0, 0.0))]
    keys += [(f, 'Z%d' % f, cr_pose(0.0, c((f - 7) / 19), 10.0 * c((f - 7) / 19))) for f in (12, 17, 22)]
    keys += [(26, 'O', cr_pose(0.0, 1.0, 10.0)), (34, 'O2', cr_pose(0.0, 1.0, 10.0))]
    keys += [(f, 'D%d' % f, cr_pose(0.0, c(1 - (f - 34) / 38), 10.0 * c(1 - (f - 34) / 38))) for f in (44, 53, 63)]
    keys += [(72, 'V', cr_pose(0.0, 0.0, 0.0))]
    return timed(keys, 77)


_CR, _CR_KEYS = cr_poses()
mv('ex-cablerow', _CR,
   ('Ruderzug sitzend mit V-Griff; Sitz, Fußballen an den Platten, Knie 20°; Rumpf 10° vor, Schultern vorgezogen; '
    'Arme gestreckt, Hände am V-Griff 68 cm hoch.',
    {'B': 'Aufrichten: Rumpf senkrecht, Brust hebt sich.',
     'O': 'Ziehen: Ellbogen dicht am Rumpf nach hinten, Griff waagerecht bis 3 cm vor den Bauch, Schulterblätter '
          'zusammen; kurz halten.',
     'D53': 'Zurück: Arme strecken, Griff waagerecht nach vorn.',
     'V': 'Schultern und Rumpf gehen wieder 10° vor.'},
    'Beine, Lendenwirbelsäule.',
    'Zurücklehnen mit Schwung; Schultern zu den Ohren.'),
   seq_of(_CR_KEYS),
   {'cam': [-3.0, 0.0, 0.90], 'target': [0.0, -0.35, 0.65], 'lens': 32},
   props=rz_props(_CR['A'], 'p:VC', [_CR['A'][k] for k in ('VCx', 'VCy', 'VCz')]) + vgrip_props())


# ---------- Rudermaschine mit Brustpolster (#2604 und folgende, geraete.rudermaschine, #1914) ----------
# Sitz 55 cm (Hüftgelenke 63,5 cm), Füße flach am Boden; Rumpf rm_lean vor, Brust am Polster (Polster parallel zur
# Brust, Mitte 30 cm über den Hüftgelenken entlang der Rumpfachse). Griffe senkrecht 40 cm auseinander auf einem Bogen
# um die Hebelachse: vorn mit gestreckten Armen 28° unter der Waagerechten, hinten neben den Rippen.
RM_HIP = (0.0, 0.0, 0.635)
RM_GX = 0.20
RM_AZ = 1.55


def rm_body(lean):
    from ablauf_lib import ankle_to, body
    p = body(RM_HIP, lean, head=lean * 0.5)
    for sd, sx in (('L', 1), ('R', -1)):
        p = ankle_to(p, sd, [sx * 0.13, -0.42, 0.088], pole=(0.0, -1.0, 0.3))
        p['foot' + sd] = dir_to('foot' + sd, [0.0, -math.cos(math.radians(8.5)), -math.sin(math.radians(8.5))])
    return p


def rm_ends(lean, drop=28.0, rib=0.28):
    """Griffmitte rechts vorn (Arm gestreckt drop° unter der Waagerechten) und hinten neben den Rippen."""
    p = rm_body(lean)
    S = joint(p, 'upperarmR')
    H, _, u, n = trunk_axes(p)
    L = CA['_arm_len']('R') - 1e-4
    d = math.radians(drop)
    r = math.sqrt(L * L - (abs(S[0]) - RM_GX) ** 2)
    a = [-RM_GX, S[1] - r * math.cos(d), S[2] - r * math.sin(d)]
    b = [-RM_GX, H[1] + rib * u[1], H[2] + rib * u[2]]
    return a, b


def rm_axis(a, b, az=RM_AZ):
    """Achse (y, z) auf der Mittelsenkrechten von a und b in Höhe az; Griffe laufen 7 cm unter der Achse im Kreis."""
    my, mz = (a[1] + b[1]) / 2, (a[2] + b[2]) / 2
    dy, dz = b[1] - a[1], b[2] - a[2]
    zc = az - 0.07
    yc = my - (zc - mz) * dz / dy
    return yc, az


def rm_pose(lean, e, ends, axis, pole=(0.5, 0.8, 0.2), stack0=0.60):
    a, b = ends
    yc, zc = axis[0], axis[1] - 0.07
    r = math.hypot(a[1] - yc, a[2] - zc)
    t0, t1 = math.atan2(a[2] - zc, a[1] - yc), math.atan2(b[2] - zc, b[1] - yc)
    t = t0 + (t1 - t0) * e
    g = [0.0, yc + r * math.cos(t), zc + r * math.sin(t)]
    p = rm_body(lean)
    for sd, sx in (('L', 1), ('R', -1)):
        p = CA['arm_exact'](p, sd, [sx * RM_GX, g[1], g[2]], [sx * pole[0], pole[1], pole[2]])
    q = dict(p, GLx=RM_GX, GLy=g[1], GLz=g[2], GRx=-RM_GX, GRy=g[1], GRz=g[2])
    return dict(q, STKx=0.0, STKy=axis[0] - 0.45 + 0.16, STKz=stack0 + 0.5 * r * abs(t - t0))


def rm_props(lean, axis, rib=0.30):
    p = rm_body(lean)
    H, _, u, n = trunk_axes(p)
    c = [H[i] + rib * u[i] + 0.15 * n[i] for i in range(3)]
    return G.rudermaschine(RM_HIP[1], 0.55, (c[1], c[2]), lean, axis, breit=RM_GX)


# ---------- #2604 Brustgestütztes Rudern an der Maschine ----------
RMC_LEAN = 20.0
RMC_ENDS = rm_ends(RMC_LEAN)
RMC_AXIS = rm_axis(*RMC_ENDS)
_RMC, _RMC_KEYS = _updown(lambda e: rm_pose(RMC_LEAN, round(e, 4), RMC_ENDS, RMC_AXIS), 24, 10, 43)
mv('ex-chest-supported-row-machine', _RMC,
   ('Rudermaschine, Brustpolster 20° vorgeneigt; Sitz 55 cm, Brust am Polster, Füße flach am Boden; Arme gestreckt '
    'schräg nach vorn unten an den senkrechten Griffen.',
    {'O': 'Ziehen: Griffe im Bogen nach hinten oben bis neben die Rippen, Ellbogen nach hinten; halten.',
     'D43': 'Zurück, bis die Arme gestreckt sind.'},
    'Brust am Polster.',
    'Brust hebt ab.'),
   seq_of(_RMC_KEYS),
   {'cam': [-2.4, 1.5, 1.50], 'target': [0.0, -0.30, 0.90], 'lens': 32},
   props=rm_props(RMC_LEAN, RMC_AXIS))


# ---------- #2605 Einarmiges Kurzhantelrudern auf der Flachbank ----------
# Flachbank 44 cm längs unter der linken Körperseite (Mitte x 0,10). Linkes Knie auf der Bank (Kniegelenk 49 cm, 18 cm
# hinter den Hüftgelenken, Hüftgelenke 90 cm), linkes Schienbein liegt nach hinten auf dem Polster; linke Hand flach
# 60 cm vor dem Knie auf dem Polster, Arm gestreckt (DBR_LEAN); rechter Fuß flach am Boden neben der Bank, Knie 15°.
# Rechter Arm hängt, Kurzhantel 26 kg im Neutralgriff; Zug nach hinten oben neben die Hüfte.
DBR_HIP = (0.0, 0.0, 0.90)
DBR_KNEE_Z = 0.49
DBR_BENCH = (0.10, -0.05)
DBR_RANK = (-0.25, 0.0)                        # rechtes Sprunggelenk: Knie 15° bei Hüftgelenk 91 cm
DBR_LEAN = 73.36                               # _bis: linker Arm gestreckt zur Hand auf dem Polster


def dbr_body(lean=None, rank_y=None):
    from ablauf_lib import ankle_to, body
    lean = DBR_LEAN if lean is None else lean
    p = body(DBR_HIP, lean, head=lean - 20)
    h = joint(p, 'thighL')
    dz = h[2] - DBR_KNEE_Z
    dx = DBR_BENCH[0] - h[0]
    dy = math.sqrt(0.45 ** 2 - dz * dz - dx * dx)
    p['thighL'] = dir_to('thighL', [dx, dy, -dz])
    p['shinL'] = dir_to('shinL', [0.0, 1.0, 0.02])
    p['footL'] = dir_to('footL', [0.0, 0.5, -0.87])
    rx, ry = DBR_RANK if rank_y is None else rank_y
    p = ankle_to(p, 'R', [rx, ry, 0.088], pole=(-0.2, -1.0, 0.2))
    p['footR'] = dir_to('footR', [-0.15, -0.99, -0.15])
    return p


def dbr_hand_y(p):
    """Linke Hand 60 cm vor dem Knie."""
    return joint(p, 'shinL')[1] - 0.60


def dbr_left(p):
    from ablauf_carry import palm
    return palm(p, 'L', DBR_BENCH[0], -dbr_hand_y(p), up=0.44)


def dbr_pose(e):
    e = round(e, 4)
    p = dbr_body()
    if e:
        p = dict(p, clavR=retract(p, 6.0 * e)['clavR'])     # nur das rechte Schulterblatt rückt zur Wirbelsäule
    p = dbr_left(p)
    return CA['arm_exact'](p, 'R', dr_target(p, 'R', e, top=0.82, side=0.21, fwd=0.04),
                           [-0.3, 0.6 + 0.3 * e, 0.4 + 0.4 * e])


_DBR, _DBR_KEYS = _updown(dbr_pose, 22, 7, 43)
mv('ex-db-row', _DBR,
   ('Flachbank 44 cm; linkes Knie und Schienbein auf der Bank, linke Hand flach 60 cm vor dem Knie, Arm gestreckt; '
    'rechter Fuß flach am Boden neben der Bank, Knie 15°; Rücken gerade; rechter Arm hängt senkrecht, Kurzhantel '
    '26 kg im Neutralgriff.',
    {'O': 'Ziehen: rechter Ellbogen nach hinten oben am Rumpf vorbei, Hantel im Bogen neben die Hüfte (82 cm), '
          'Schulterblatt zur Wirbelsäule; kurz halten.',
     'D47': 'Absenken, bis der Arm gestreckt ist.'},
    'Rücken, Becken.',
    'Rumpf dreht auf; Hantel zur Brust.'),
   seq_of(_DBR_KEYS),
   {'cam': [-1.8, 1.8, 0.90], 'target': [0.0, -0.20, 0.65], 'lens': 30},
   props=G.flachbank(DBR_BENCH[0], DBR_BENCH[1]) + [{'t': 'dumbbells', 'hand': 'R', 'axis': 'y'}])


# ---------- #2606 Kurzhantelrudern brustgestützt auf der Schrägbank (auch ex-incline-chest-supported-dumbbell-row) ----------
# Hantelbank umgedreht (Lehne steigt nach vorn, Drehpunkt 44 cm), Brust liegt auf dem Rückenpolster, Rumpf parallel zum
# Polster (Abstand Rumpfachse – Polster ICS_D); Kinn über der Oberkante; Füße breit beidseits des Sitzes am Boden
# hinter der Bank, Knie 20°.
ICS_PIVOT_Y = 0.20                             # Drehpunkt der Lehne (Weltlage y, Lehne steigt nach −y)
ICS_D = 0.12
ICS_SH_S = 0.78                                # Schultergelenke so weit entlang der Lehne (Oberkante 0,86)
ICS_FOOT_X = 0.22
ICS_ANK = {30: 0.5405, 45: 0.4954}                        # _bis: Sprunggelenk so weit hinter der Hüfte für Knie 20°


def ics_pad(deg, s):
    a = math.radians(deg)
    return (ICS_PIVOT_Y - s * math.cos(a), 0.44 + s * math.sin(a))


def ics_body(deg, ank_y=None):
    from ablauf_lib import ankle_to, body
    a = math.radians(deg)
    lean = 90.0 - deg
    p0 = body((0.0, 0.0, 1.0), lean, head=lean - 25)
    S0, H0 = joint(p0, 'upperarmR'), (0.0, 0.0, 1.0)
    u = (math.cos(a), math.sin(a))             # entlang der Lehne nach vorn oben (−y, z) als (−dy, dz)
    along = (-(S0[1] - H0[1])) * u[0] + (S0[2] - H0[2]) * u[1]
    py, pz = ics_pad(deg, ICS_SH_S - along)
    hip = (0.0, py + ICS_D * math.sin(a), pz + ICS_D * math.cos(a))
    p = body(hip, lean, head=lean - 25)
    ay = hip[1] + ICS_ANK[deg] if ank_y is None else ank_y
    for sd, sx in (('R', -1), ('L', 1)):
        p = ankle_to(p, sd, [sx * ICS_FOOT_X, ay, 0.088], pole=(sx * 0.3, -1.0, 0.0))
        p['foot' + sd] = dir_to('foot' + sd, [sx * 0.1, -0.99, -0.12])
    return p


def ics_target(p, sd, e, top, back=0.24, side=0.22):
    """e = 0 Arm hängt senkrecht unter der Schulter, 1 Hantel neben dem Rumpf (Höhe top, back hinter der Schulter)."""
    sx = 1 if sd == 'L' else -1
    S = joint(p, 'upperarm' + sd)
    b = [S[0], S[1], S[2] - CA['_arm_len'](sd) + 1e-4]
    t = [sx * side, S[1] + back, top]
    c = [b[0], b[1], t[2]]
    return [(1 - e) ** 2 * b[i] + 2 * e * (1 - e) * c[i] + e * e * t[i] for i in range(3)]


def ics_pose(deg, e, top, r=None):
    """r: Anteil der Schulterblattbewegung (Standard wie e)."""
    e = round(e, 4)
    r = e if r is None else round(r, 4)
    p = ics_body(deg)
    if r:
        p = retract(p, 6.0 * r)
    for sd, sx in (('R', -1), ('L', 1)):
        p = CA['arm_exact'](p, sd, ics_target(p, sd, e, top), [sx * 0.3, 0.6 + 0.3 * e, 0.4 + 0.4 * e])
    return p


def ics_props(deg):
    return [_spiegel(o) for o in G.hantelbank(deg, 0.0, (-ICS_PIVOT_Y, 0.44))] + [{'t': 'dumbbells', 'axis': 'y'}]


def _spiegel(o):
    o = dict(o)
    for k in ('loc', 'from', 'to'):
        if isinstance(o.get(k), list):
            o[k] = [o[k][0], -o[k][1], o[k][2]]
    if 'rot' in o and isinstance(o['rot'], (int, float)):
        o['rot'] = -o['rot']
    return o




def ics_keys(deg, top, sb, up, hold, down):
    """Erst sb Bilder nur die Schulterblätter, dann up Bilder ziehen, halten, down Bilder zurück."""
    cos = lambda f, n: 0.5 - 0.5 * math.cos(math.pi * f / n)
    keys = [(0, 'A', ics_pose(deg, 0.0, top, 0.0)), (sb, 'S', ics_pose(deg, 0.0, top, 1.0))]
    st = max(1, round(up / 4))
    keys += [(sb + f, 'U%d' % (sb + f), ics_pose(deg, cos(f, up), top, 1.0)) for f in range(st, up - st // 2, st)]
    keys.append((sb + up, 'O', ics_pose(deg, 1.0, top)))
    t0 = sb + up + hold
    keys.append((t0, 'O2', ics_pose(deg, 1.0, top)))
    sd = max(1, round(down / 5))
    keys += [(f, 'D%d' % f, ics_pose(deg, 1.0 - cos(f - t0, down), top)) for f in range(t0 + sd, t0 + down - sd // 2, sd)]
    return timed(keys, t0 + down)


_IDR, _IDR_KEYS = ics_keys(30, 0.70, 5, 19, 10, 43)
mv('ex-dumbbell-incline-row', _IDR,
   ('Schrägbank 30°, Sitz 0°; bäuchlings, Brust auf der Lehne, Kinn über der Oberkante; Füße breit am Boden hinter '
    'der Bank, Knie 20°; Arme hängen senkrecht, Kurzhanteln im Neutralgriff.',
    {'S': 'Schulterblätter zur Wirbelsäule.',
     'O': 'Ziehen: Ellbogen nach hinten oben, Hanteln neben den Rumpf (70 cm); halten.',
     'D52': 'Absenken, bis die Arme gestreckt hängen.'},
    'Brust am Polster.',
    'Schwung.'),
   seq_of(_IDR_KEYS),
   {'cam': [-2.6, -0.10, 0.80], 'target': [0.0, -0.10, 0.65], 'lens': 32},
   props=ics_props(30))


# ---------- #2607 Kurzhantel-Dead-Row im Untergriff ----------
# Jede Wiederholung vom Boden: Kurzhanteln liegen außen neben den Füßen (Griffmitte 5,5 cm, 6 cm vor den
# Sprunggelenken). Oberkörper 80° vor (UDR_LEAN gemessen); damit die gestreckten Arme die Griffe erreichen, beugen die
# Knie auf 82° (UDR_KNEE, _bis), Becken 40 cm zurück. Untergriff: Handflächen nach vorn. Explosiv senkrecht hoch und
# oben nach hinten neben die Hüfte (75 cm), absetzen, Pause.
UDR_LEAN = 76.48                               # _bis: Rumpf 80°
UDR_KNEE = 81.85                               # _bis: Arm gestreckt zum Griff am Boden
UDR_HY = 0.40
UDR_GX = 0.25


def udr_body():
    return OL['lb_body'](UDR_KNEE, UDR_LEAN, UDR_HY, x=0.15, out=10.0)


def udr_target(p, sd, e):
    sx = 1 if sd == 'L' else -1
    A = joint(p, 'foot' + sd)
    H = joint(p, 'thigh' + sd)
    b = [sx * UDR_GX, A[1] - 0.06, 0.055]
    t = [sx * 0.20, H[1] - 0.05, 0.75]
    c = [b[0], b[1], t[2]]
    return [(1 - e) ** 2 * b[i] + 2 * e * (1 - e) * c[i] + e * e * t[i] for i in range(3)]


def udr_pose(e):
    e = round(e, 4)
    p = udr_body()
    for sd, sx in (('R', -1), ('L', 1)):
        p = CA['arm_exact'](p, sd, udr_target(p, sd, e), [sx * 0.4, 0.5 + 0.4 * e, 0.2 + 0.5 * e])
    return CA['twist_arms'](p, 180)


_UDR_P, _UDR_K = _updown(udr_pose, 12, 0, 17)
_UDR = (_UDR_P, _UDR_K + [('P', 29)])
_UDR[0]['P'] = udr_pose(0.0)
mv('ex-dumbbell-underhand-dead-row', _UDR[0],
   ('Kurzhanteln liegen außen neben den Füßen; Oberkörper 80° vor, Knie 82°, Becken weit zurück; Untergriff '
    '(Handflächen nach vorn), Arme gestreckt.',
    {'O': 'Explosiv: Hanteln senkrecht hoch und oben nach hinten neben die Hüfte (75 cm), Ellbogen eng.',
     'D24': 'Hanteln zurück auf den Boden.',
     'P': 'Pause am Boden.'},
    'Oberkörper.',
    'Hüfte streckt mit.'),
   seq_of(_UDR[1]),
   {'cam': [-2.6, -0.10, 0.70], 'target': [0.0, -0.10, 0.50], 'lens': 32},
   props=[{'t': 'dumbbells'}])


# ---------- #2608 Rudern am Kabelzug sitzend erhöht ----------
# Ruderzug mit 12-cm-Stufe auf dem Sitzpolster (Sitz 57 cm, Hüftgelenke 65,5 cm); Füße an den Platten wie #2603,
# Becken so weit zurück, dass die Knie 20° gebeugt sind (ER_HY, _bis). Start Rumpf 40° vor, Arme gestreckt, V-Griff
# 75 cm hoch; Aufrichten und Ziehen zugleich: Griff waagerecht zum Bauch, Rumpf senkrecht, Schulterblätter zusammen.
ER_STEP = 0.12
ER_HY = -0.0604                                # _bis: Hüftgelenke 6 cm vor der Sitzmitte für Knie 20°
ER_Z = 0.75


def er_body(lean, hy=None):
    from ablauf_lib import ankle_to, body
    hy = ER_HY if hy is None else hy
    p = body((RZ_HIP[0], hy, RZ_HIP[2] + ER_STEP), lean)
    for sd, sx in (('L', 1), ('R', -1)):
        p = ankle_to(p, sd, [sx * RZ_ANK[0], RZ_ANK[1], RZ_ANK[2]], pole=(0.0, -1.0, 1.0))
        p['foot' + sd] = dir_to('foot' + sd, [0.0, -math.sin(math.radians(25)), math.cos(math.radians(25))])
    return p


def _er_reach(p, sd):
    S = joint(p, 'upperarm' + sd)
    L = CA['_arm_len'](sd) - 1e-4
    return S[1] - math.sqrt(L * L - (S[2] - ER_Z) ** 2 - (abs(S[0]) - 0.075) ** 2)


def er_pose(e):
    e = round(e, 4)
    p = retract(er_body(40.0 * (1 - e)), -8.0 + 18.0 * e)
    y0 = _er_reach(retract(er_body(40.0), -8.0), 'R')
    for sd, sx in (('L', 1), ('R', -1)):
        y = max(y0 + (ER_HY + CR_BELLY - y0) * e, _er_reach(p, sd))
        p = CA['arm_exact'](p, sd, [sx * 0.075, y, ER_Z], [sx * 0.25, 1.0, -0.3])
    return vgrip_at(p)


_ER, _ER_KEYS = _updown(er_pose, 29, 10, 43)
mv('ex-elevated-cable-rows', _ER,
   ('Ruderzug, 12-cm-Stufe auf dem Sitz (Sitz 57 cm); Füße an den Platten, Knie 20°; Rumpf 40° vor, Schultern '
    'vorgezogen; Arme gestreckt, V-Griff 75 cm hoch.',
    {'O': 'Aufrichten und Ziehen: Rumpf senkrecht, Ellbogen nach hinten, Griff waagerecht zum Bauch, Schulterblätter '
          'zusammen; halten.',
     'D57': 'Zurück: Arme strecken, Rumpf 40° vor.'},
    'Lendenwirbelsäule gerade.',
    'Rundrücken.'),
   seq_of(_ER_KEYS),
   {'cam': [-3.0, 0.0, 0.90], 'target': [0.0, -0.35, 0.70], 'lens': 32},
   props=rz_props(_ER['A'], 'p:VC', [_ER['A'][k] for k in ('VCx', 'VCy', 'VCz')]) + vgrip_props() +
   [G.quader(-0.15, 0.15, RZ_FRONT, RZ_FRONT + 0.40, 0.45, 0.45 + ER_STEP, '#2B2F38')])


# ---------- #2609 Helms-Rudern ----------
# Stand hinter der Hantelbank, Brustbein an der Stirnseite der Lehne; Oberkörper 50° vor (HR_LEAN gemessen), Knie 10°.
# Lehne 45°: deren Oberkante liegt (Drehpunkt 44 cm, Polster 85 cm) auf der Höhe des Brustbeins; bei 60° läge sie 12 cm
# darüber. Die Bank steht so, dass die Stirnseite das Brustbein berührt (hr_pivot). Arme hängen, Hanteln im Neutral-
# griff etwas außen am Polster vorbei; Zug nach hinten an die Hüfte (88 cm).
HR_LEAN = 48.97                                # _bis: Rumpf 50°
HR_DEG = 45.0


def hr_body():
    return OL['lb_body'](10.0, HR_LEAN, 0.10, x=0.15, out=5.0)


def hr_sternum(p):
    from lib import fk
    f = fk(p, ROOT0)
    c, u = f['chest'][0], f['upperchest'][0]
    m = [(c[i] + u[i]) / 2 for i in range(3)]
    ax = [u[i] - c[i] for i in range(3)]
    n = math.sqrt(ax[1] ** 2 + ax[2] ** 2)
    front = [0.0, -ax[2] / n, ax[1] / n]        # senkrecht zur Rumpfachse nach vorn unten
    if front[2] > 0:
        front = [0.0, -front[1], -front[2]]
    return [m[0], m[1] + 0.10 * front[1], m[2] + 0.10 * front[2]]


def hr_pivot(p):
    """Drehpunkt (y, z) der Lehne, so dass die Mitte der Stirnseite 1 cm vor dem Brustbein liegt."""
    a = math.radians(HR_DEG)
    s = hr_sternum(p)
    d, n = (math.cos(a), math.sin(a)), (-math.sin(a), math.cos(a))
    ez = 0.44 + 0.86 * d[1] - 0.03 * n[1]              # Höhe der Mitte der Stirnseite
    lean = math.radians(HR_LEAN)
    y = s[1] + (s[2] - ez) * math.tan(lean)            # Brustlinie (parallel zur Rumpfachse) auf dieser Höhe
    return (y - 0.01 * d[0] + 0.03 * n[0] - 0.86 * d[0], 0.44)


def hr_target(p, sd, e, top=0.88):
    sx = 1 if sd == 'L' else -1
    S = joint(p, 'upperarm' + sd)
    H = joint(p, 'thigh' + sd)
    L = CA['_arm_len'](sd) - 1e-4
    bx = sx * 0.21
    b = [bx, S[1], S[2] - math.sqrt(L * L - (bx - S[0]) ** 2)]
    t = [sx * 0.21, H[1] - 0.05, top]
    c = [b[0], b[1], t[2]]
    return [(1 - e) ** 2 * b[i] + 2 * e * (1 - e) * c[i] + e * e * t[i] for i in range(3)]


def hr_pose(e):
    e = round(e, 4)
    p = hr_body()
    if e:
        p = retract(p, 6.0 * e)
    for sd, sx in (('R', -1), ('L', 1)):
        p = CA['arm_exact'](p, sd, hr_target(p, sd, e), [sx * 0.4, 0.6 + 0.3 * e, 0.4 + 0.4 * e])
    return p


_HR, _HR_KEYS = _updown(hr_pose, 22, 7, 43)
mv('ex-helms-row', _HR,
   ('Hantelbank, Lehne 45°; Stand hinter der Bank, Knie 10°, Oberkörper 50° vor, Brust an der Stirnseite der Lehne; '
    'Arme hängen, Kurzhanteln im Neutralgriff.',
    {'O': 'Ziehen: Ellbogen nach hinten, Hanteln im Bogen an die Hüfte (88 cm), Schulterblätter zusammen; kurz halten.',
     'D47': 'Absenken, bis die Arme gestreckt hängen.'},
    'Brust bleibt angelehnt.',
    'Brust löst sich.'),
   seq_of(_HR_KEYS),
   {'cam': [-2.6, 0.30, 1.00], 'target': [0.0, -0.10, 0.80], 'lens': 32},
   props=G.hantelbank(HR_DEG, 0.0, hr_pivot(hr_body())) + [{'t': 'dumbbells', 'axis': 'y'}])


# ---------- #2610 High Row im halben Kniestand ----------
# Halber Kniestand (ablauf_sprint.half_kneel: linkes Bein vorn, rechtes Knie am Boden, Hüftgelenke 51 cm, Schulter-
# gelenke 101 cm), linke Schulter zum Kabelturm (Schiene 50 cm neben dem linken Schultergelenk), Rolle 210 cm.
# Rechter Arm gestreckt zur Rolle nach links oben über dem Kopf; Zug: Ellbogen seitlich nach unten an die Taille, Griff
# neben die rechte Schulter (110 cm). Rumpf aufrecht.
SPR = _load('ablauf_sprint')
HRW_ROLLE_Z = 2.10
HRW_END = 1.10


def hrw_body():
    return SPR['half_kneel']()


def hrw_rolle(p):
    return [joint(p, 'upperarmL')[0] + 0.50, joint(p, 'upperarmL')[1], HRW_ROLLE_Z]


def hrw_pose(e):
    e = round(e, 4)
    p = hrw_body()
    S = joint(p, 'upperarmR')
    r = hrw_rolle(p)
    L = CA['_arm_len']('R') - 1e-4
    v = [r[i] - S[i] for i in range(3)]
    n = math.sqrt(sum(c * c for c in v))
    ext = [S[i] + L * v[i] / n for i in range(3)]
    end = [S[0] - 0.09, S[1] - 0.06, HRW_END]
    mid = [ext[0] - 0.10, ext[1] - 0.40, end[2] + 0.20]
    t = [(1 - e) ** 2 * ext[i] + 2 * e * (1 - e) * mid[i] + e * e * end[i] for i in range(3)]
    p = CA['arm_exact'](p, 'R', t, [-1.0, 0.1, -1.2 * e])
    p = CA['arm_exact'](p, 'L', [joint(p, 'thighL')[0] + 0.06, joint(p, 'thighL')[1] - 0.20, 0.57], [1.0, 0.0, 0.0])
    return p


def hrw_props():
    from ablauf_carry import _grip
    a = hrw_pose(0.0)
    r = hrw_rolle(a)
    return G.mit_seil(G.kabelturm(r, 'links', 'handR', last=2), round(math.dist(r, _grip(a, 'R')), 4)) + [
        {'t': 'handle', 'hand': 'R', 'len': 0.13}]


_HRW, _HRW_KEYS = _updown(hrw_pose, 24, 7, 41)
mv('ex-high-row', _HRW,
   ('Halber Kniestand, linkes Bein vorn, rechtes Knie am Boden; linke Schulter zum Kabelturm (Rolle 210 cm, 50 cm '
    'neben der Schulter); rechter Arm gestreckt nach links oben zur Rolle, Einhandgriff 150 cm; linke Hand am Knie.',
    {'O': 'Ziehen: rechter Ellbogen seitlich nach unten an die Taille, Griff neben die rechte Schulter (110 cm); kurz '
          'halten.',
     'D47': 'Zurück, bis der Arm gestreckt zur Rolle zeigt.'},
    'Oberkörper aufrecht.',
    'Seitneigung.'),
   seq_of(_HRW_KEYS),
   {'cam': [-0.9, -3.2, 1.10], 'target': [0.15, 0.0, 0.95], 'lens': 32},
   props=hrw_props())


# ---------- #2611 Incline Bench Pull ----------
# Lage wie #2606 (ics_body, Schrägbank 30°, Brust auf der Lehne). Obergriff, Hantelachsen quer in einer Linie,
# Ellbogen nach außen gedreht. Zug: Oberarme 90° abgespreizt seitlich hoch, bis die Ellbogen auf Höhe der Schultern
# stehen; Unterarme senkrecht, Hanteln unter den Ellbogen.
def ibp_pose(e):
    from lib import fk
    e = round(e, 4)
    p = ics_body(30.0)
    if e:
        p = retract(p, 6.0 * e)
    for sd, sx in (('R', -1), ('L', 1)):
        S = joint(p, 'upperarm' + sd)
        L = CA['_arm_len'](sd) - 1e-4
        ua = math.dist(*[fk(p, ROOT0)['upperarm' + sd][i] for i in (0, 1)])
        b = [S[0], S[1], S[2] - L]
        t = [S[0] + sx * ua, S[1], S[2] - (L - ua)]
        c = [t[0] - sx * 0.05, S[1], b[2] + 0.10]
        g = [(1 - e) ** 2 * b[i] + 2 * e * (1 - e) * c[i] + e * e * t[i] for i in range(3)]
        p = CA['arm_exact'](p, sd, g, [sx * 1.0, 0.0, 0.6])
    return CA['twist_arms'](p, -90)


_IBP, _IBP_KEYS = _updown(ibp_pose, 22, 7, 43)
mv('ex-incline-bench-pull', _IBP,
   ('Schrägbank 30°, Sitz 0°; bäuchlings, Brust auf der Lehne, Füße breit am Boden hinter der Bank, Knie 20°; Arme '
    'hängen senkrecht, Obergriff (Hantelachsen in einer Linie), Ellbogen nach außen gedreht.',
    {'O': 'Ziehen: Oberarme 90° abgespreizt seitlich hoch, Ellbogen auf Höhe der Schultern, Unterarme senkrecht, '
          'Hanteln unter den Ellbogen; kurz halten.',
     'D47': 'Absenken, bis die Arme senkrecht hängen.'},
    'Brust am Polster.',
    'Ellbogen nach hinten zur Hüfte.'),
   seq_of(_IBP_KEYS),
   {'cam': [-2.0, -1.9, 0.90], 'target': [0.0, -0.20, 0.70], 'lens': 32},
   props=ics_props(30)[:-1] + [{'t': 'dumbbells'}])


# ---------- #2612 Kurzhantelrudern brustgestützt auf der Schrägbank 45° ----------
# Wie #2606 (ics_*), Lehne 45° (Rumpf 45° vor, Schultergelenke 108 cm); Neutralgriff, Hanteln neben den Rumpf (75 cm).
_ICS, _ICS_KEYS = _updown(lambda e: ics_pose(45, e, 0.75), 22, 7, 43)
mv('ex-incline-chest-supported-dumbbell-row', _ICS,
   ('Schrägbank 45°, Sitz 0°; bäuchlings, Brust auf der Lehne, Kinn über der Oberkante; Füße breit am Boden hinter '
    'der Bank, Knie 20°; Arme hängen senkrecht, Kurzhanteln im Neutralgriff.',
    {'O': 'Ziehen: Ellbogen nach hinten oben, Hanteln neben den Rumpf (75 cm), Schulterblätter zusammen; kurz halten.',
     'D47': 'Absenken, bis die Arme gestreckt hängen.'},
    'Brust am Polster.',
    'Brust hebt ab.'),
   seq_of(_ICS_KEYS),
   {'cam': [-2.6, -0.10, 0.80], 'target': [0.0, -0.10, 0.70], 'lens': 32},
   props=ics_props(45))


# ---------- #2613 Inverted Row am Schlingentrainer ----------
# Rückenlage schräg unter den Griffen, Körper gestreckt in einer Linie von den Fersen (Drehpunkt, Sprunggelenke 7 cm,
# Zehen zeigen nach oben) bis zum Kopf, Kopf zum Anker (+y). Start Körper 20° zum Boden, Arme gestreckt zu den
# Griffen (Gurt und Arm in einer Linie); Zug: Brust zu den Händen, bis die Gurte senkrecht hängen (Körper 50°; die
# Hände bleiben auf dem Kreis der gespannten Gurte um den Anker, 200 cm am Rack).
IRS_ANK = (0.0, 0.0, 0.07)
IRS_FX = 0.10


def irs_body(theta):
    from ablauf_lib import body
    t = math.radians(theta)
    d = (0.0, math.cos(t), math.sin(t))
    leg = 0.45 + 0.402
    hip = [IRS_ANK[i] + leg * d[i] for i in range(3)]
    lean = -(90.0 - theta)
    p = body(tuple(hip), lean, head=lean)
    for sd, sx in (('L', 1), ('R', -1)):
        H = joint(p, 'thigh' + sd)
        v = [sx * IRS_FX - H[0], IRS_ANK[1] - H[1], IRS_ANK[2] - H[2]]
        p['thigh' + sd] = dir_to('thigh' + sd, v)
        p['shin' + sd] = dir_to('shin' + sd, v)
        p['foot' + sd] = dir_to('foot' + sd, [0.0, -math.sin(t) * 0.9, math.cos(t)])
    return p


IRS_TH = (20.0, 50.35)                         # _bis: Gurt beim Start in Linie mit dem gestreckten Arm, oben senkrecht
IRS_DOWN, IRS_UP = 0.20, 0.10                  # Griff am Ende: entlang des Körpers zu den Füßen, über der Brust
IRS_AZ = 2.00                                  # Anker: Ankerschlaufe an der oberen Querstange des Racks


def irs_grip_at(theta):
    """Griffmitte rechts bei Körperwinkel theta mit der Brust an den Händen (IRS_DOWN, IRS_UP vom Schultergelenk)."""
    S = joint(irs_body(theta), 'upperarmR')
    t = math.radians(theta)
    return [S[0] - 0.03, S[1] - IRS_DOWN * math.cos(t) - IRS_UP * math.sin(t),
            S[2] - IRS_DOWN * math.sin(t) + IRS_UP * math.cos(t)]


def irs_start(A):
    """Startgriff: gestreckter Arm in einer Linie mit dem gespannten Gurt zum Anker A."""
    S0 = joint(irs_body(IRS_TH[0]), 'upperarmR')
    L = CA['_arm_len']('R') - 1e-4
    v = [0.0, A[1] - S0[1], A[2] - S0[2]]
    n = math.hypot(v[1], v[2])
    return [S0[0] - 0.03, S0[1] + L * v[1] / n, S0[2] + L * v[2] / n]


def irs_anchor():
    """Anker senkrecht über dem Endgriff (Gurte oben senkrecht)."""
    return [0.0, irs_grip_at(IRS_TH[1])[1], IRS_AZ]


def irs_grips():
    A = irs_anchor()
    return irs_start(A), irs_grip_at(IRS_TH[1])


def irs_pose(e, A=None):
    e = round(e, 4)
    A = A or irs_anchor()
    g0, g1 = irs_grips()
    th = IRS_TH[0] + (IRS_TH[1] - IRS_TH[0]) * e
    p = irs_body(th)
    a0 = math.atan2(g0[2] - A[2], g0[1] - A[1])
    a1 = math.atan2(g1[2] - A[2], g1[1] - A[1])
    r = math.hypot(g0[1] - A[1], g0[2] - A[2])
    a = a0 + (a1 - a0) * e
    for sd, sx in (('R', -1), ('L', 1)):
        g = [sx * abs(g0[0]), A[1] + r * math.cos(a), A[2] + r * math.sin(a)]
        p = CA['arm_exact'](p, sd, g, [sx * 1.0, 0.3, -0.3])
    return retract(p, 8.0 * e) if e else p


def irs_props():
    A = irs_anchor()
    return G.rack(0.0, A[1], ablage=0.30) + [G.rohr([0.0, A[1], 2.25], [0.0, A[1], A[2] + 0.03], 0.012, G.SCHWARZ)] + \
        G.schlingentrainer(A, stange=0)


_IRS_A = irs_anchor()
_IRS, _IRS_KEYS = _updown(lambda e: irs_pose(e, _IRS_A), 24, 7, 41)
mv('ex-inverted-row-with-straps', _IRS,
   ('Schlingentrainer an der Klimmzugstange des Racks (Gurte bis 200 cm); Rückenlage schräg unter den Griffen, Fersen '
    'am Boden, Körper gestreckt 20° zum Boden; Arme gestreckt in Linie mit den Gurten, Neutralgriff.',
    {'O': 'Ziehen: Brust zu den Händen, Ellbogen dicht am Rumpf, bis die Gurte senkrecht hängen (Körper 50°); '
          'Schulterblätter zusammen; kurz halten.',
     'D47': 'Zurück, bis die Arme gestreckt sind.'},
    'Körperlinie.',
    'Becken sackt.'),
   seq_of(_IRS_KEYS),
   {'cam': [-3.0, 1.30, 0.90], 'target': [0.0, 0.70, 0.70], 'lens': 26},
   props=irs_props())


# ---------- #2614 Inverted Row an der Langhantel im Rack ----------
# Langhantel ohne Scheiben auf den J-Haken (Stangenmitte 100 cm). Körper wie #2613 (irs_body, Fersen als Drehpunkt).
# Oben liegt das obere Brustbein an der Stange (IVR_TH[1], _bis; Stange 1,5 cm Radius plus 1 cm), daraus die Lage der
# Stange; unten Arme gestreckt im Obergriff 60 cm (IVR_TH[0], _bis). Die Fersen drehen, die Brust wandert dabei 26 cm
# zu den Füßen: unten zeigen die Arme schräg zur Stange. Ellbogen 45° vom Körper nach unten hinten.
IVR_BAR_Z = 1.00
IVR_GX = 0.30


def ivr_sternum(theta):
    """Kontaktpunkt oben am Brustbein: halb zwischen Brustansatz und Hals, 10 cm vor der Rumpfachse."""
    from lib import fk
    f = fk(irs_body(theta), ROOT0)
    u, n = f['upperchest'][0], f['neck'][0]
    t = math.radians(theta)
    return [0.0, (u[1] + n[1]) / 2 - 0.10 * math.sin(t), (u[2] + n[2]) / 2 + 0.10 * math.cos(t)]


def ivr_reach(theta, bar_y):
    """Abstand Schultergelenk – Griff an der Stange minus Armlänge."""
    S = joint(irs_body(theta), 'upperarmR')
    return math.dist(S, [-IVR_GX, bar_y, IVR_BAR_Z]) - (CA['_arm_len']('R') - 1e-4)


IVR_TH = (18.10, 40.01)                        # _bis (Werte eingetragen)
IVR_BAR_Y = 0.9505


def ivr_pose(e):
    e = round(e, 4)
    p = irs_body(IVR_TH[0] + (IVR_TH[1] - IVR_TH[0]) * e)
    if e:
        p = retract(p, 8.0 * e)
    for sd, sx in (('R', -1), ('L', 1)):
        p = CA['arm_exact'](p, sd, [sx * IVR_GX, IVR_BAR_Y, IVR_BAR_Z], [sx * 0.7, -0.5, -0.5])
    return dict(p, BBx=0.0, BBy=IVR_BAR_Y, BBz=IVR_BAR_Z)


_IVR, _IVR_KEYS = _updown(ivr_pose, 24, 7, 41)
mv('ex-inverted-row', _IVR,
   ('Rack, Langhantel auf den J-Haken (Stange 100 cm); Rückenlage unter der Stange, Fersen am Boden, Körper gestreckt '
    '18° zum Boden; Obergriff 60 cm, Arme gestreckt schräg zur Stange.',
    {'O': 'Ziehen: Ellbogen 45° vom Körper nach unten hinten, oberes Brustbein an die Stange, Körper 40°; die Fersen '
          'drehen am Boden; kurz halten.',
     'D47': 'Absenken, bis die Arme gestreckt sind.'},
    'Körper gerade (Becken hängt nicht).',
    'Becken sackt durch; Kinn reckt zur Stange.'),
   seq_of(_IVR_KEYS),
   {'cam': [-3.0, 0.40, 0.85], 'target': [0.0, 0.70, 0.65], 'lens': 28},
   props=G.rack(0.0, IVR_BAR_Y, haken=IVR_BAR_Z - 0.015, ablage=0.30) + G.langhantel('BB', scheibe=None))


# ---------- #2615 Rudern am hohen Kabelzug kniend ----------
# Kniestand (ablauf_anti_extension.kneel, Oberschenkel senkrecht, Rumpf senkrecht), danach mit Blick zum Turm +x
# gedreht (tilt gz 90); Rolle oben 210 cm, 80 cm vor den Knien. Trizepsseil: Arme gestreckt in Linie mit dem Kabel zur
# Rolle; Zug: Ellbogen nach unten hinten, Seil zum oberen Bauch.
KHP_ROLLE_Z = 2.10
KHP_D = 0.80
KHP_END = 0.85                                 # Hände am oberen Bauch


def khp_base():
    from ablauf_anti_extension import kneel
    from lib import tilt
    return tilt(kneel(0.0, 0.0, head=0.0), gz=90.0)


def khp_rolle(p):
    return [joint(p, 'shinR')[0] + KHP_D, (joint(p, 'thighL')[1] + joint(p, 'thighR')[1]) / 2, KHP_ROLLE_Z]


def khp_pose(e):
    e = round(e, 4)
    p = khp_base()
    R = khp_rolle(p)
    if e:
        p = retract(p, 6.0 * e)
    for sd, sy in (('L', 1), ('R', -1)):           # nach der Drehung liegt links bei +y
        S = joint(p, 'upperarm' + sd)
        L = CA['_arm_len'](sd) - 1e-4
        aim = [R[0], R[1] + sy * 0.075, R[2]]
        v = [aim[i] - S[i] for i in range(3)]
        n = math.sqrt(sum(c * c for c in v))
        a = [S[i] + L * v[i] / n for i in range(3)]
        b = [S[0] + 0.20, R[1] + sy * 0.10, KHP_END]
        c = [b[0] + 0.05, b[1], a[2] - 0.05]
        t = [(1 - e) ** 2 * a[i] + 2 * e * (1 - e) * c[i] + e * e * b[i] for i in range(3)]
        p = CA['arm_exact'](p, sd, t, [-0.5, sy * 0.8, -1.0])
    return rope_at(p, R)


_KHP, _KHP_KEYS = _updown(khp_pose, 24, 7, 41)
_KHP_R = khp_rolle(khp_base())
mv('ex-kneeling-high-pulley-row', _KHP,
   ('Kniestand auf der Matte mit Blick zum Kabelturm (Rolle oben, 210 cm), Knie 80 cm vor dem Turm, Oberschenkel und '
    'Rumpf senkrecht; Trizepsseil, Arme gestreckt in Linie mit dem Kabel schräg nach vorn oben, Hände 150 cm.',
    {'O': 'Ziehen: Ellbogen nach unten hinten, Seil zum oberen Bauch (85 cm), Schulterblätter zusammen; kurz halten.',
     'D47': 'Zurück, bis die Arme gestreckt zur Rolle zeigen.'},
    'Knie, Rumpf.',
    'Zurücklehnen.'),
   seq_of(_KHP_KEYS),
   {'cam': [0.35, -3.3, 1.00], 'target': [0.35, 0.0, 0.95], 'lens': 32},
   props=[G.matte((0.05, round(_KHP_R[1], 3)), 'x')] + G.mit_seil(
       G.kabelturm([round(v, 4) for v in _KHP_R], 'links', 'p:RC', last=4),
       round(math.dist(_KHP_R, (_KHP['A']['RCx'], _KHP['A']['RCy'], _KHP['A']['RCz'])), 4)) + rope_props(),
   ground='floor')


# ---------- #2616 Einarmiges Rudern am hohen Kabelzug kniend ----------
# Wie #2615 (khp_base, Rolle 210 cm, 80 cm vor den Knien), Einhandgriff rechts: Arm gestreckt in Linie mit dem Kabel,
# Obergriff; Zug zur rechten Brustseite, die Hand dreht dabei 90° in den Neutralgriff. Linker Arm hängt.
KSP_END = 0.95


def ksp_pose(e):
    e = round(e, 4)
    p = khp_base()
    R = khp_rolle(p)
    S = joint(p, 'upperarmR')
    L = CA['_arm_len']('R') - 1e-4
    v = [R[i] - S[i] for i in range(3)]
    n = math.sqrt(sum(c * c for c in v))
    a = [S[i] + L * v[i] / n for i in range(3)]
    b = [S[0] + 0.18, S[1] + 0.02, KSP_END]
    c = [b[0] + 0.05, b[1], a[2] - 0.05]
    t = [(1 - e) ** 2 * a[i] + 2 * e * (1 - e) * c[i] + e * e * b[i] for i in range(3)]
    p = CA['arm_exact'](p, 'R', t, [-0.5, -0.8, -1.0])
    return CA['twist_arms'](p, -90.0 * (1 - e), 'R')


def ksp_props():
    from ablauf_carry import _grip
    R = khp_rolle(khp_base())
    return G.mit_seil(G.kabelturm([round(v, 4) for v in R], 'links', 'handR', last=2),
                      round(math.dist(R, _grip(ksp_pose(0.0), 'R')), 4)) + [
        {'t': 'handle', 'hand': 'R', 'len': 0.13}, G.matte((0.05, round(R[1], 3)), 'x')]


_KSP, _KSP_KEYS = _updown(ksp_pose, 24, 7, 41)
mv('ex-kneeling-single-arm-high-pulley-row', _KSP,
   ('Kniestand auf der Matte mit Blick zum Kabelturm (Rolle oben, 210 cm), Knie 80 cm vor dem Turm, Rumpf senkrecht; '
    'rechter Arm gestreckt in Linie mit dem Kabel schräg nach vorn oben, Einhandgriff im Obergriff.',
    {'O': 'Ziehen: Ellbogen nach unten hinten, Griff zur rechten Brustseite (95 cm), die Hand dreht 90° in den '
          'Neutralgriff; kurz halten.',
     'D47': 'Zurück, bis der Arm gestreckt zur Rolle zeigt.'},
    'Rumpf.',
    'Aufdrehen.'),
   seq_of(_KSP_KEYS),
   {'cam': [2.10, -2.40, 1.00], 'target': [0.20, 0.0, 0.95], 'lens': 32},
   props=ksp_props(), ground='floor')


# ---------- #2617 Kroc Row ----------
# Breiter Stand (Sprunggelenke 70 cm auseinander), Knie 30°, Oberkörper 20° über der Waagerechten (KROC_LEAN gemessen);
# linke Hand flach auf der Flachbank vor dem linken Fuß, Ellbogen leicht gebeugt; rechter Arm hängt mit der 50-kg-
# Kurzhantel (db_in_hand, Köpfe 17 cm, Ø 18 cm), Schulter nach unten gezogen. Zug schnell zur Hüfte (85 cm), der
# Oberkörper hebt sich dabei 10° und dreht 15° auf (rechte Schulter nach oben hinten); linke Hand bleibt liegen.
KROC_LEAN = 67.8
KROC_UP = ['chest', 'upperchest', 'neck', 'head'] + [b + sd for sd in 'LR' for b in ('clav', 'upperarm', 'forearm', 'hand')]
KROC_HAND = None


def kroc_body(e):
    from ablauf_lib import turn_about
    p = OL['lb_body'](30.0, KROC_LEAN - 10.0 * e, 0.25, x=0.35, out=15.0)
    if e:
        H, S, u, n = trunk_axes(p)
        p = turn_about(p, KROC_UP, u, -15.0 * e)
    return p


def kroc_pose(e):
    from ablauf_carry import palm
    global KROC_HAND
    e = round(e, 4)
    if KROC_HAND is None:
        p0 = kroc_body(0.0)
        S = joint(p0, 'upperarmL')
        KROC_HAND = (round(S[0] + 0.05, 3), round(-S[1] + 0.15, 3))
    p = kroc_body(e)
    if e:
        p = dict(p, clavR=retract(p, 8.0 * e)['clavR'])
    else:
        p = dict(p, clavR=retract(p, -6.0)['clavR'])        # Schulter lang nach unten
    p = palm(p, 'L', KROC_HAND[0], KROC_HAND[1], up=0.44)
    return CA['arm_exact'](p, 'R', dr_target(p, 'R', e, top=0.85, side=0.22, fwd=0.05),
                           [-0.3, 0.6 + 0.3 * e, 0.4 + 0.4 * e])


_KROC_P, _KROC_K = _updown(kroc_pose, 12, 0, 22)
_KROC_P['P'] = kroc_pose(0.0)
_KROC = (_KROC_P, _KROC_K + [('P', 5)])
mv('ex-kroc-row', _KROC[0],
   ('Breiter Stand, Sprunggelenke 70 cm auseinander, Knie 30°; Oberkörper 20° über der Waagerechten; linke Hand flach '
    'auf der Flachbank; rechter Arm hängt mit der 50-kg-Kurzhantel, Schulter nach unten gezogen.',
    {'O': 'Ziehen: Hantel schnell im Bogen zur Hüfte (85 cm); der Oberkörper hebt sich 10° und dreht 15° auf.',
     'D24': 'Absenken, Arm voll gestreckt, Schulter lang nach unten.',
     'P': 'Unten.'},
    'Füße, linker Arm.',
    'Rumpf richtet sich ganz auf.'),
   seq_of(_KROC[1]),
   {'cam': [-2.2, 2.0, 0.90], 'target': [0.0, -0.10, 0.60], 'lens': 32},
   props=G.flachbank(KROC_HAND[0], round(-KROC_HAND[1] - 0.45, 3)) + CA['db_in_hand']('R', 0.46, 0.17, 0.09))


# ---------- #2618 Einarmiges seitliches Rudern am Kabelzug ----------
# Stand hüftbreit, Knie 5°, linke Schulter zum Turm (Schiene 70 cm neben dem linken Schultergelenk), Rolle 95 cm,
# 15 cm vor den Fersen. Rechte Hand am Einhandgriff quer vor dem Bauch links, Arm leicht gebeugt. Zug waagerecht quer:
# Ellbogen beugt auf 90° und führt nach rechts außen hinten, Griff endet 20 cm rechts neben dem Rumpf; mit Ellbogen 90°
# liegt er dort 108 cm hoch.
LRC_FEET = {'L': (0.12, 0.0), 'R': (-0.12, 0.0)}


def lrc_body():
    return CX['stand'](0.0, LRC_FEET, 5.0)


def lrc_pose(e):
    e = round(e, 4)
    p = lrc_body()
    a = [0.11, -0.26, 0.98]                    # Ellbogen 13°
    b = [-0.40, 0.0, 1.085]                    # Ellbogen 90°: Griff 108 cm
    t = [a[i] + (b[i] - a[i]) * e for i in range(3)]
    p = CA['arm_exact'](p, 'R', t, [-0.4, 0.8, -0.6])
    return CA['twist_arms'](p, -90.0, 'R')


def lrc_rolle():
    return [round(joint(lrc_body(), 'upperarmL')[0] + 0.70, 3), -0.15, 0.95]


def lrc_props():
    from ablauf_carry import _grip
    r = lrc_rolle()
    return G.mit_seil(G.kabelturm(r, 'links', 'handR', last=2), round(math.dist(r, _grip(lrc_pose(0.0), 'R')), 4)) + [
        {'t': 'handle', 'hand': 'R', 'len': 0.13}]


_LRC, _LRC_KEYS = _updown(lrc_pose, 24, 7, 41)
mv('ex-lateral-rows-on-cable-one-armed', _LRC,
   ('Stand hüftbreit, Knie 5°, linke Schulter zum Kabelturm (70 cm), Rolle 95 cm; rechte Hand am Einhandgriff quer vor '
    'dem Bauch links, Arm leicht gebeugt (13°).',
    {'O': 'Ziehen: waagerecht quer, rechter Ellbogen beugt 90° und führt nach rechts außen hinten; Griff endet 20 cm '
          'rechts neben dem Rumpf (108 cm); kurz halten.',
     'D47': 'Zurück, bis der Griff wieder links vor dem Bauch ist.'},
    'Rumpf.',
    'Rumpf dreht.'),
   seq_of(_LRC_KEYS),
   {'cam': [0.25, -3.4, 1.00], 'target': [0.25, 0.0, 1.00], 'lens': 32},
   props=lrc_props())


# ---------- #2619 Rudern an der Hebelmaschine (Iso Row, geraete.hebel_rudern, #1895) ----------
# Sitz 45 cm (Hüftgelenke 53,5 cm), Füße flach am Boden, Knie etwa 90°; Rumpf senkrecht, Brust am senkrechten
# Polster. Griffe senkrecht (Neutralgriff) 24 cm neben der Mitte: vorn mit gestreckten Armen auf 110 cm, hinten vor dem
# Bauch auf 85 cm (26 cm vor den Schultergelenken, Ellbogen hinter dem Rumpf); beide laufen auf einem Kreis um die
# Achse (vorn unten, Hebel 100 cm, hm_axis).
HM_HIP = (0.0, 0.0, 0.535)
HM_GX = 0.24
HM_R = 1.00


def hm_body():
    from ablauf_lib import ankle_to, body
    p = body(HM_HIP, 0.0, head=0.0)
    for sd, sx in (('L', 1), ('R', -1)):
        p = ankle_to(p, sd, [sx * 0.15, -0.47, 0.088], pole=(0.0, -1.0, 0.3))
    return p


def hm_ends():
    p = hm_body()
    S = joint(p, 'upperarmR')
    L = CA['_arm_len']('R') - 1e-4
    dx = HM_GX - abs(S[0])
    a = [-HM_GX, S[1] - math.sqrt(L * L - dx * dx - (1.10 - S[2]) ** 2), 1.10]
    b = [-HM_GX, S[1] - 0.26, 0.85]             # vor dem Bauch, Ellbogen 114° hinter dem Rumpf
    return a, b


def hm_axis():
    a, b = hm_ends()
    my, mz = (a[1] + b[1]) / 2, (a[2] + b[2]) / 2
    dy, dz = b[1] - a[1], b[2] - a[2]
    c = math.hypot(dy, dz)
    h = math.sqrt(HM_R ** 2 - (c / 2) ** 2)
    ny, nz = -dz / c, dy / c                    # senkrecht zur Sehne
    if nz > 0:
        ny, nz = -ny, -nz
    return (my + h * ny, mz + h * nz)


def hm_pose(e):
    e = round(e, 4)
    p = hm_body()
    a, b = hm_ends()
    ay, az = hm_axis()
    a0, a1 = math.atan2(a[2] - az, a[1] - ay), math.atan2(b[2] - az, b[1] - ay)
    t = a0 + (a1 - a0) * e
    g = [HM_GX, ay + HM_R * math.cos(t), az + HM_R * math.sin(t)]
    if e:
        p = retract(p, 8.0 * e)
    pts = {}
    for sd, sx in (('L', 1), ('R', -1)):
        gs = [sx * HM_GX, g[1], g[2]]
        p = CA['arm_exact'](p, sd, gs, [sx * 0.3, 1.0, -0.5])
        h = [ay + 0.40 * (g[1] - ay), az + 0.40 * (g[2] - az)]
        pts.update({'G%sx' % sd: gs[0], 'G%sy' % sd: gs[1], 'G%sz' % sd: gs[2],
                    'H%sx' % sd: sx * (HM_GX + 0.08), 'H%sy' % sd: h[0], 'H%sz' % sd: h[1]})
    return dict(p, **pts)


_HM, _HM_KEYS = _updown(hm_pose, 24, 10, 43)
mv('ex-leverage-iso-row', _HM,
   ('Rudern an der Hebelmaschine (je Arm eine 20-kg-Scheibe): Sitz 45 cm, Füße flach am Boden, Rumpf senkrecht, Brust '
    'am Polster; Neutralgriff, Arme gestreckt, Griffe 110 cm.',
    {'O': 'Ziehen: Griffe im Bogen um die vordere untere Achse nach hinten vor den Bauch (85 cm), Ellbogen hinter den '
          'Rumpf, Schulterblätter zusammen; halten.',
     'D52': 'Zurück, bis die Arme gestreckt sind.'},
    'Brust am Polster.',
    'Ruck.'),
   seq_of(_HM_KEYS),
   {'cam': [-2.2, 1.6, 1.30], 'target': [0.0, -0.30, 0.80], 'lens': 32},
   props=G.hebel_rudern(0.0, 0.45, (-0.14, 0.88), tuple(round(v, 3) for v in hm_axis())))


# ---------- #2620 Rudern am langen Kabelzug, Rumpf senkrecht ----------
# Wie #2603 (cr_pose, V-Griff 68 cm), Rumpf bleibt die ganze Zeit senkrecht; Griff waagerecht vom gestreckten Arm bis
# 3 cm vor den Bauch, Schulterblätter zusammen.
_LPL, _LPL_KEYS = _updown(lambda e: cr_pose(0.0, e, 10.0 * e), 24, 10, 43)
mv('ex-long-pulley-low-row', _LPL,
   ('Ruderzug sitzend mit V-Griff; Fußballen an den Platten, Knie 20°; Rumpf senkrecht; Arme gestreckt, Hände am '
    'V-Griff 68 cm hoch.',
    {'O': 'Ziehen: Griff waagerecht heran bis 3 cm vor den Bauch, Ellbogen dicht am Rumpf nach hinten, '
          'Schulterblätter zusammen; halten.',
     'D52': 'Zurück, bis die Arme gestreckt sind; Rumpf bleibt senkrecht.'},
    'Oberkörper senkrecht.',
    'Schaukeln.'),
   seq_of(_LPL_KEYS),
   {'cam': [-3.0, 0.0, 0.90], 'target': [0.0, -0.35, 0.65], 'lens': 32},
   props=rz_props(_LPL['A'], 'p:VC', [_LPL['A'][k] for k in ('VCx', 'VCy', 'VCz')]) + vgrip_props())


# ---------- #2621 Enges Rudern am langen Kabelzug ----------
# Wie #2620, Ellbogen streifen die Rippen: Griff bis an den Bauch (Griffmitte 13 cm vor den Hüftgelenken, die Hände
# berühren den Bauch); Ellbogen enden 5 cm hinter dem Rücken, dicht neben dem Rumpf.
_LPN, _LPN_KEYS = _updown(lambda e: cr_pose(0.0, e, 10.0 * e, belly=-0.13), 24, 10, 43)
mv('ex-long-pulley-narrow', _LPN,
   ('Ruderzug sitzend mit V-Griff; Fußballen an den Platten, Knie 20°; Rumpf senkrecht; Arme gestreckt, Hände am '
    'V-Griff 68 cm hoch.',
    {'O': 'Ziehen: Ellbogen streifen die Rippen und gehen hinter den Rücken; Griff waagerecht bis an den Bauch, '
          'Schulterblätter zusammen; halten.',
     'D52': 'Zurück, bis die Arme gestreckt sind.'},
    'Oberkörper.',
    'Ellbogen abgespreizt.'),
   seq_of(_LPN_KEYS),
   {'cam': [-3.0, 0.0, 0.90], 'target': [0.0, -0.35, 0.65], 'lens': 32},
   props=rz_props(_LPN['A'], 'p:VC', [_LPN['A'][k] for k in ('VCx', 'VCy', 'VCz')]) + vgrip_props())


# ---------- #2622 Rudern zum Hals am unteren Kabelzug ----------
# Ruderzug wie #2602 (rz_body, Rumpf senkrecht), Trizepsseil im Obergriff; Start Arme gestreckt nach vorn unten, Hände
# 68 cm. Zug: Ellbogen heben seitlich auf Schulterhöhe und ziehen nach hinten (rdr_top), Hände neben den Kopf, die
# Seilmitte kommt vor den Hals.
RTN_Z = 0.68


def rtn_pose(e):
    p = rz_body()
    e = round(e, 4)
    for sd, sx in (('L', 1), ('R', -1)):
        S = joint(p, 'upperarm' + sd)
        L = CA['_arm_len'](sd) - 1e-4
        dx = abs(S[0]) - 0.05
        a = [sx * 0.05, S[1] - math.sqrt(L * L - dx * dx - (S[2] - RTN_Z) ** 2), RTN_Z]
        E, b = rdr_top(p, sd)
        c = [b[0], (a[1] + b[1]) / 2, (a[2] + b[2]) / 2 + 0.05]
        t = [(1 - e) ** 2 * a[i] + 2 * e * (1 - e) * c[i] + e * e * b[i] for i in range(3)]
        m = [(S[i] + b[i]) / 2 for i in range(3)]
        pe = [E[i] - m[i] for i in range(3)]
        pole = [sx * 1.0 * (1 - e) + pe[0] * 4 * e, 0.25 * (1 - e) + pe[1] * 4 * e, -0.5 * (1 - e) + pe[2] * 4 * e]
        p = CA['arm_exact'](p, sd, t, pole)
    return rope_at(CA['twist_arms'](p, -90.0))


_RTN, _RTN_KEYS = _updown(rtn_pose, 24, 10, 43)
_RTN_C = [_RTN['A']['RCx'], _RTN['A']['RCy'], _RTN['A']['RCz']]
mv('ex-low-pulley-row-to-neck', _RTN,
   ('Ruderzug sitzend, Knie 20°, Rumpf senkrecht; Trizepsseil im Obergriff, Arme gestreckt nach vorn unten, Hände '
    '68 cm hoch.',
    {'O': 'Ziehen: Ellbogen heben seitlich auf Schulterhöhe und ziehen nach hinten, Hände neben den Kopf, Seil vor den '
          'Hals; halten.',
     'D52': 'Zurück, bis die Arme gestreckt sind.'},
    'Oberkörper.',
    'Zurücklehnen.'),
   seq_of(_RTN_KEYS),
   {'cam': [-2.2, -2.2, 1.00], 'target': [0.0, -0.25, 0.85], 'lens': 32},
   props=rz_props(_RTN['A'], 'p:RC', _RTN_C) + rope_props())


# ---------- #2623 Rudern liegend mit gekröpfter Stange ----------
# Bauchlage auf der hohen Flachbank (Polster oben 70 cm), Kopf nach vorn (−y), Rumpfachse LCR_D über dem Polster,
# Schultergelenke 8 cm vor dem Polsterende; Beine gestreckt auf der Bank, Füße hängen hinten über. Gekröpfte Stange
# (Mitte 12 cm nach oben gekröpft, je Seite eine 5-kg-Scheibe) im Obergriff 65 cm; Arme hängen. Zug: Ellbogen nach oben
# außen, bis die Kröpfung unten am Polster anliegt.
LCR_TOP = 0.70
LCR_D = 0.11
LCR_GX = 0.325
LCR_KR = 0.12                                  # Kröpfung
LCR_BENCH_Y = 0.20                             # Mitte der Bank (unter dem Becken)


def lcr_body():
    from ablauf_lib import body
    from lib import tilt
    p = tilt(body((0.0, 0.0, 1.0), 0.0, head=0.0), gx=90.0)
    S = [(joint(p, 'upperarmL')[i] + joint(p, 'upperarmR')[i]) / 2 for i in range(3)]
    front = LCR_BENCH_Y - 0.61                  # vorderes Polsterende
    return dict(p, dy=p['dy'] + (front - 0.08) - S[1], dz=p['dz'] + LCR_TOP + LCR_D - S[2])


def lcr_pose(e, top):
    e = round(e, 4)
    p = lcr_body()
    S = joint(p, 'upperarmR')
    L = CA['_arm_len']('R') - 1e-4
    dx = LCR_GX - abs(S[0])
    z0 = S[2] - math.sqrt(L * L - dx * dx)
    z = z0 + (top - z0) * e
    if e:
        p = retract(p, 6.0 * e)
    for sd, sx in (('L', 1), ('R', -1)):
        p = CA['arm_exact'](p, sd, [sx * LCR_GX, S[1], z], [sx * 1.0, 0.0, 0.5])
    return dict(p, BBx=0.0, BBy=S[1], BBz=z)


LCR_UP = round(LCR_TOP - 0.06 - 0.014 - LCR_KR, 3)   # Griffe oben: Kröpfung liegt unten am Polster an


def cambered_bar(pt='BB', kr=LCR_KR, scheibe=(0.115, 0.02, '#24272F')):
    """Gekröpfte Stange am Pose-Punkt pt (Höhe der Griffe): Griffstücke bis x ±0,22, dann schräg bis ±0,15 um kr
    nach oben, Mittelstück gerade; Bünde, Hülsen und je eine Scheibe wie G.langhantel."""
    def rel(x, z=0.0):
        return {'at': 'p:' + pt, 'off': [x, 0.0, z]}
    out = [G.rohr(rel(-0.15, kr), rel(0.15, kr), 0.014, G.METALL, 0.9)]
    for sg in (-1, 1):
        out += [G.rohr(rel(sg * 0.22), rel(sg * 0.15, kr), 0.014, G.METALL, 0.9),
                G.rohr(rel(sg * 0.655), rel(sg * 0.22), 0.014, G.METALL, 0.9),
                G.rohr(rel(sg * 0.655), rel(sg * 0.685), 0.0375, G.METALL, 0.9),
                G.rohr(rel(sg * 0.685), rel(sg * 1.10), 0.025, G.METALL, 0.9)]
        r, d, c = scheibe
        out.append({'t': 'line', 'from': rel(sg * 0.69), 'to': rel(sg * (0.69 + d)), 'r': r, 'color': c})
    return out


_LCR, _LCR_KEYS = _updown(lambda e: lcr_pose(e, LCR_UP), 22, 7, 43)
mv('ex-lying-cambered-barbell-row', _LCR,
   ('Hohe Flachbank (70 cm); Bauchlage, Schultergelenke 8 cm vor dem Polsterende, Beine gestreckt, Füße hängen hinten '
    'über; gekröpfte Stange im Obergriff 65 cm, Arme hängen.',
    {'O': 'Ziehen: Ellbogen nach oben außen, Griffe senkrecht hoch, bis die Kröpfung unten am Polster anliegt; kurz '
          'halten.',
     'D47': 'Absenken, bis die Arme gestreckt hängen.'},
    'Brust auf dem Polster.',
    'Brust hebt ab.'),
   seq_of(_LCR_KEYS),
   {'cam': [-2.4, -1.4, 0.70], 'target': [0.0, -0.20, 0.50], 'lens': 32},
   props=G.flachbank(0.0, LCR_BENCH_Y, oben=LCR_TOP) + cambered_bar())


# ---------- #2624 T-Bar-Rudern liegend an der Hebelmaschine (geraete.hebel_tbar_liegend) ----------
# Lage wie #2612 (ics_body, Polster 45°), alles 10 cm höher: Füße auf der Fußplatte (Oberkante 10 cm). Quergriff mit
# zwei Neutralgriffen 40 cm auseinander am Hebel; Achse vorn am Boden (TBL_AX vor den Schultern, 15 cm hoch). Arme hängen
# senkrecht; Zug: Ellbogen nach oben hinten, der Griff läuft auf dem Kreis um die Achse 35 cm hoch.
TBL_LIFT = 0.10
TBL_GX = 0.20
TBL_AX = (-1.40, 0.40)                         # Achse: 140 cm vor den Schultergelenken, 40 cm hoch (Griffe fast senkrecht)
TBL_RISE = 0.35


def tbl_body():
    p = ics_body(45)
    return dict(p, dz=p['dz'] + TBL_LIFT)


def tbl_geo():
    p = tbl_body()
    S = joint(p, 'upperarmR')
    L = CA['_arm_len']('R') - 1e-4
    g0 = [S[1], S[2] - math.sqrt(L * L - (TBL_GX - abs(S[0])) ** 2)]
    ax = [S[1] + TBL_AX[0], TBL_AX[1]]
    r = math.hypot(g0[0] - ax[0], g0[1] - ax[1])
    a0 = math.atan2(g0[1] - ax[1], g0[0] - ax[0])
    a1 = math.asin(min(1.0, (g0[1] + TBL_RISE - ax[1]) / r))
    a1 = math.pi - a1 if a0 > math.pi / 2 else a1
    return ax, r, a0, a1


def tbl_pose(e):
    e = round(e, 4)
    p = tbl_body()
    ax, r, a0, a1 = tbl_geo()
    t = a0 + (a1 - a0) * e
    g = [ax[0] + r * math.cos(t), ax[1] + r * math.sin(t)]
    if e:
        p = retract(p, 6.0 * e)
    for sd, sx in (('L', 1), ('R', -1)):
        p = CA['arm_exact'](p, sd, [sx * TBL_GX, g[0], g[1]], [sx * 0.6, 1.0, 0.5])
    h = [ax[0] + 0.55 * (g[0] - ax[0]), ax[1] + 0.55 * (g[1] - ax[1])]
    return dict(p, TBx=0.0, TBy=g[0], TBz=g[1], THx=0.0, THy=h[0], THz=h[1])


def tbl_props():
    p = tbl_body()
    S = joint(p, 'upperarmR')
    A = joint(p, 'footR')
    return G.hebel_tbar_liegend((ICS_PIVOT_Y, 0.44 + TBL_LIFT), 45.0, (round(A[1] - 0.06, 3), TBL_LIFT),
                                (round(S[1] + TBL_AX[0], 3), TBL_AX[1]))


_TBL, _TBL_KEYS = _updown(tbl_pose, 24, 10, 43)
mv('ex-lying-t-bar-row', _TBL,
   ('T-Bar-Rudern liegend an der Hebelmaschine (je Seite eine 20-kg-Scheibe): Füße auf der Fußplatte, Brust auf dem '
    '45°-Polster; Arme hängen senkrecht, Neutralgriffe 40 cm auseinander, 57 cm hoch.',
    {'O': 'Ziehen: Ellbogen nach oben hinten, der Griff läuft auf dem Bogen um die vordere Achse 35 cm hoch (92 cm), '
          'Schulterblätter zusammen; halten.',
     'D52': 'Zurück, bis die Arme gestreckt hängen.'},
    'Brust am Polster.',
    'Brust hebt ab.'),
   seq_of(_TBL_KEYS),
   {'cam': [-2.8, -0.20, 0.90], 'target': [0.0, -0.20, 0.70], 'lens': 30},
   props=tbl_props())


# ---------- #2625 Rudern an der Rudermaschine ----------
MR_POLE = (0.25, 1.0, -0.3)                     # Neutralgriff: Ellbogen eng am Körper
MR_AZ = 1.85                                    # Achse hoch oben: Griffe laufen fast waagrecht (Bogen 3 cm)


def mr_ends(drop=0.13, way=0.45):
    """Griffmitte auf Brustwarzenhöhe (13 cm unter den Schultergelenken), Arme gestreckt; 45 cm waagrecht heran."""
    p = rm_body(0.0)
    S = joint(p, 'upperarmR')
    L = CA['_arm_len']('R') - 1e-4
    y = S[1] - math.sqrt(L * L - (abs(S[0]) - RM_GX) ** 2 - drop * drop)
    return [-RM_GX, y, S[2] - drop], [-RM_GX, y + way, S[2] - drop]


MR_ENDS = mr_ends()
MR_AXIS = ((MR_ENDS[0][1] + MR_ENDS[1][1]) / 2, MR_AZ)
_MR, _MR_KEYS = _updown(lambda e: rm_pose(0.0, round(e, 4), MR_ENDS, MR_AXIS, pole=MR_POLE), 24, 10, 43)
mv('ex-machine-row', _MR,
   ('Rudermaschine, Brustpolster senkrecht; Sitz 55 cm, Brust am Polster, Füße flach am Boden; Arme gestreckt nach '
    'vorn an den senkrechten Griffen (Neutralgriff) auf Brustwarzenhöhe.',
    {'O': 'Ziehen: Griffe 45 cm fast waagrecht heran bis neben die Rippen, Ellbogen eng nach hinten; halten.',
     'D43': 'Zurück, bis die Arme gestreckt sind.'},
    'Brust am Polster.',
    'Brust löst sich.'),
   seq_of(_MR_KEYS),
   {'cam': [-2.4, 1.5, 1.40], 'target': [0.0, -0.30, 0.90], 'lens': 32},
   props=rm_props(0.0, MR_AXIS))


# ---------- #2626 Meadows-Rudern ----------
MDR_FEET = {'L': (0.15, -0.40), 'R': (-0.15, 0.20)}
MDR_LEAN = 67.5                                 # gemessen Rumpf 70°
MDR_KNEE = 27.0                                 # Griff gestreckt senkrecht unter der Schulter auf 40 cm
MDR_HY = -0.10
MDR_R = 2.17                                    # Hand ganz am Ende der Hülse (2,20 m)
MDR_END = (-0.24, 0.82, -0.20)                  # Hand oben: x, z, y 20 cm vor dem rechten Hüftgelenk
MDR_POLE_UP = 1.5                               # Ellbogen oben 109 cm


def mdr_body():
    p = CX['stand'](MDR_LEAN, MDR_FEET, MDR_KNEE, hip_y=MDR_HY, knee_leg='L')
    K = joint(p, 'shinL')
    return CA['arm_exact'](p, 'L', [K[0] - 0.01, K[1] - 0.05, K[2] + 0.07], [0.6, 0.3, 0.2])


def mdr_ends():
    p = mdr_body()
    S = joint(p, 'upperarmR')
    H = joint(p, 'thighR')
    a = [S[0], S[1], S[2] - CA['_arm_len']('R') + 1e-4]
    b = [MDR_END[0], H[1] + MDR_END[2], MDR_END[1]]
    return a, b


def mdr_pivot():
    """Drehpunkt am Boden rechts (Stange quer), gleich weit (MDR_R) von Hand unten und oben."""
    a, b = mdr_ends()
    k = (sum(c * c for c in b) - sum(c * c for c in a) - 2 * 0.05 * (b[2] - a[2])) / 2
    dx, dy = b[0] - a[0], b[1] - a[1]                    # dx*Px + dy*Py = k
    lo, hi = -3.0, a[0]
    for _ in range(60):
        px = (lo + hi) / 2
        py = (k - dx * px) / dy
        d = math.sqrt((px - a[0]) ** 2 + (py - a[1]) ** 2 + (0.05 - a[2]) ** 2)
        lo, hi = (px, hi) if d > MDR_R else (lo, px)
    return [px, py, 0.05]


MDR_P = mdr_pivot()


def mdr_pose(e):
    a, b = mdr_ends()
    P = MDR_P
    g0 = [a[i] + (b[i] - a[i]) * e for i in range(3)]
    d = [g0[i] - P[i] for i in range(3)]
    n = math.sqrt(sum(c * c for c in d))
    g = [P[i] + MDR_R * d[i] / n for i in range(3)]
    p = CA['arm_exact'](mdr_body(), 'R', g, [-1.0, 0.2, 0.3 + MDR_POLE_UP * e])
    return lm_points(CA['twist_arms'](p, -90, sides='R'), g, P)


_MDR, _MDR_KEYS = _updown(lambda e: mdr_pose(round(e, 4)), 19, 7, 41)
mv('ex-meadows-row', _MDR,
   ('Meadows-Rudern: Landmine rechts, Langhantel mit 20-kg-Scheibe quer vor dem Körper, Ende mit der Scheibe vorn; '
    'Schrittstellung links vorn, Oberkörper 70° vor, linke Hand auf dem linken Knie; rechte Hand im Obergriff am Ende '
    'der Hülse, Arm gestreckt, Hand 40 cm.',
    {'O': 'Ziehen: Ellbogen abgespreizt nach außen oben (109 cm), Hand im Bogen um den Drehpunkt neben die Hüfte (82 cm); '
          'kurz halten.',
     'D42': 'Absenken, bis der Arm gestreckt ist.'},
    'Linker Arm stützt, Becken.',
    'Aufrichten.'),
   seq_of(_MDR_KEYS),
   {'cam': [0.6, 2.6, 1.90], 'target': [-0.20, -0.30, 0.60], 'lens': 30},
   props=G.landmine(tuple(MDR_P), scheibe=LM_PLATE))


# ---------- #2627 Einarmiges schweres Kurzhantelrudern, Hand auf der Bank ----------
OHR_FEET = {'L': (0.15, -0.30), 'R': (-0.15, 0.40)}  # rechter Fuß 70 cm hinter dem linken
OHR_LEAN = 72.0                                 # gemessen Rumpf 75°
OHR_KNEE = 44.0                                 # rechte Hand gestreckt auf 30 cm
OHR_HAND = 0.452                                # linke Hand flach so weit vor der Schulter: Arm gestreckt


def ohr_body():
    from ablauf_carry import palm
    p = CX['stand'](OHR_LEAN, OHR_FEET, OHR_KNEE, hip_y=0.05, knee_leg='L')
    return palm(p, 'L', 0.20, -(joint(p, 'upperarmL')[1] - OHR_HAND), up=0.44)


def ohr_pose(e):
    e = round(e, 4)
    p = ohr_body()
    if e:
        p = dict(p, clavR=retract(p, 6.0 * e)['clavR'])
    return CA['arm_exact'](p, 'R', dr_target(p, 'R', e, top=0.82, side=0.21, fwd=0.04),
                           [-0.3, 0.6 + 0.3 * e, 0.4 + 0.4 * e])


def ohr_bench_y():
    return joint(ohr_body(), 'upperarmL')[1] - OHR_HAND - 0.50


_OHR, _OHR_KEYS = _updown(ohr_pose, 22, 7, 43)
mv('ex-one-arm-heavy-row', _OHR,
   ('Flachbank 44 cm längs links vorn; linke Hand flach auf dem Polster, Arm gestreckt; Schrittstellung links vorn, '
    'rechter Fuß 70 cm dahinter, Knie 44°; Oberkörper 15° über der Waagrechten; rechter Arm hängt senkrecht, '
    'Kurzhantel 40 kg im Neutralgriff auf 30 cm.',
    {'O': 'Ziehen: rechter Ellbogen nach hinten oben am Rumpf vorbei, Hantel im Bogen neben die Hüfte (82 cm); kurz halten.',
     'D47': 'Absenken, bis der Arm gestreckt ist.'},
    'Oberkörper.',
    'Rumpfdrehung.'),
   seq_of(_OHR_KEYS),
   {'cam': [-1.8, 1.8, 0.90], 'target': [0.0, -0.25, 0.60], 'lens': 30},
   props=G.flachbank(0.20, round(ohr_bench_y(), 3)) + CA['db_in_hand']('R', total=0.45, head=0.155, r_head=0.08))


# ---------- #2628 Einarmiges Kettlebell-Rudern ----------
def okr_body():
    """kr_body, linke Hand auf der Mitte des linken Oberschenkels."""
    from lib import fk
    p = kr_body()
    h, t = fk(p, ROOT0)['thighL']
    m = [(h[i] + t[i]) / 2 for i in range(3)]
    return CA['arm_exact'](p, 'L', [m[0] + 0.01, m[1] - 0.04, m[2] + 0.08], [0.6, 0.3, 0.2])


def okr_pose(e):
    """Oben hängt die Kugel vor und neben dem rechten Oberschenkel (Henkel 24 cm neben der Mitte, 70 % von der Hüfte
    zur Schulter), damit sie den Oberschenkel nicht schneidet."""
    e = round(e, 4)
    p = okr_body()
    S, H = joint(p, 'upperarmR'), joint(p, 'thighR')
    b = [-0.125, S[1], KR_FLOOR]
    t = [-0.24, H[1] + 0.70 * (S[1] - H[1]), 0.78]
    g = [b[i] + (t[i] - b[i]) * e for i in range(3)]
    return kr_bell(CA['arm_exact'](p, 'R', g, [-0.45, 0.5 + 0.4 * e, 0.3 + 0.5 * e]), 'R', 'KR')


_OKR, _OKR_KEYS = _updown(okr_pose, 22, 7, 43)
mv('ex-one-arm-kettlebell-row', _OKR,
   ('Kettlebell 20 kg (violett); Fersen 35 cm, Knie 25°, Rücken gerade fast waagerecht; rechte Hand am Henkel, '
    'Kettlebell senkrecht unter der Schulter am Boden (Bügelmitte 28 cm); linke Hand auf dem linken Oberschenkel.',
    {'O': 'Ziehen: Henkel 28 → 78 cm an den Bauch, Ellbogen nach hinten; kurz halten.',
     'D47': 'Absenken, bis der Arm gestreckt ist und die Kettlebell den Boden berührt.'},
    'Rücken, Becken.',
    'Rumpf dreht.'),
   seq_of(_OKR_KEYS),
   {'cam': [-1.8, 1.8, 0.80], 'target': [0.0, -0.20, 0.50], 'lens': 30},
   props=kr_props(['KR']))


# ---------- #2629 Einarmiges Langhantelrudern an der Landmine, Füße parallel ----------
# Landmine hinter der Figur, die Stange läuft 30 cm rechts der Mitte am rechten Bein vorbei; Hand direkt hinter der Hülse
# (1,72 m vom Drehpunkt), Scheibe davor. Steigt die Hand, rückt sie auf der Kugel um den Drehpunkt 12 cm nach hinten.
OAL_FEET = {'L': (0.12, 0.0), 'R': (-0.12, 0.0)}
OAL_LEAN = 57.5                                 # gemessen Rumpf 60°
OAL_R = 1.72
OAL_X = (-0.30, -0.27)                          # Hand unten, oben (x)
OAL_PX = -0.32


def oal_body():
    return CX['stand'](OAL_LEAN, OAL_FEET, 25.0, hip_y=0.10, knee_leg='R')


def oal_low():
    """Hand bei OAL_X[0] mit gestrecktem Arm so tief wie möglich, senkrecht fast unter der Schulter."""
    S = joint(oal_body(), 'upperarmR')
    L = CA['_arm_len']('R') - 1e-4
    dx = abs(OAL_X[0] - S[0])
    z = round(S[2] - math.sqrt(L * L - dx * dx) + 0.005, 3)
    return [OAL_X[0], S[1] - math.sqrt(max(L * L - dx * dx - (S[2] - z) ** 2, 0.0)), z]


def oal_pivot():
    a = oal_low()
    h = math.sqrt(OAL_R ** 2 - (a[0] - OAL_PX) ** 2 - (a[2] - 0.05) ** 2)
    return [OAL_PX, a[1] + h, 0.05]


OAL_P = oal_pivot()


def oal_pose(e):
    e = round(e, 4)
    a = oal_low()
    z = a[2] + (0.85 - a[2]) * e
    x = OAL_X[0] + (OAL_X[1] - OAL_X[0]) * e
    g = lm_on_sphere(OAL_P, OAL_R, x, z, front=True)
    p = CA['arm_exact'](oal_body(), 'R', g, [-0.2, 0.6 + 0.3 * e, 0.4 + 0.4 * e])
    return lm_points(p, g, OAL_P)


_OAL, _OAL_KEYS = _updown(oal_pose, 19, 7, 41)
mv('ex-one-arm-long-bar-row', _OAL,
   ('Landmine hinter der Figur, Langhantel mit 20-kg-Scheibe vorn, läuft 30 cm rechts der Mitte am rechten Bein vorbei; '
    'Füße parallel zur Stange, Knie 25°, Oberkörper 60° vor; rechte Hand im Neutralgriff direkt hinter der Hülse, '
    'Arm gestreckt, Hand 55 cm.',
    {'O': 'Ziehen: rechter Ellbogen nach hinten, Hand im Bogen um den Drehpunkt auf 85 cm neben den Bauch; kurz halten.',
     'D42': 'Absenken, bis der Arm gestreckt ist.'},
    'Rumpf dreht nicht.',
    'Aufdrehen.'),
   seq_of(_OAL_KEYS),
   {'cam': [-2.0, 2.0, 0.90], 'target': [0.0, -0.20, 0.70], 'lens': 30},
   props=G.landmine(tuple(OAL_P), scheibe=LM_PLATE))


# ---------- #2630 Pendlay-Rudern ----------
PR_HY = 0.3664                                  # _bis: Arme gestreckt zur Stange am Boden (Mitte 22,5 cm)
PR_TOP = 0.41                                   # Stange oben an der unteren Brust: 41 cm über den Hüftgelenken


def pr_body():
    return OL['lb_body'](30.0, 85.0, PR_HY, x=0.15, out=0.0)


def pr_pose(e):
    """Stange senkrecht unter den Schultern vom Boden an die untere Brust."""
    e = round(e, 4)
    p = retract(pr_body(), 6.0 * e)
    S = [(joint(p, 'upperarmL')[i] + joint(p, 'upperarmR')[i]) / 2 for i in range(3)]
    b = [0.0, S[1], 0.225]
    t = belly_bar(p, PR_TOP)
    bar = [0.0, b[1] + (t[1] - b[1]) * e, b[2] + (t[2] - b[2]) * e]
    return OL['lb_set'](p, bar, 0.30, pole=lambda sx: [sx * 0.25, 0.7, 0.6])


_PR_P, _PR_K = _updown(pr_pose, 12, 2, 14)
_PR_P['P'] = pr_pose(0.0)
mv('ex-pendelay-rows', _PR_P,
   ('Langhantel mit Bumpern Ø 45 cm (Stange 22,5 cm); Fersen 30 cm, Knie 30°, Oberkörper waagrecht (Hüft- und '
    'Schultergelenke 82 cm), Rücken gerade; Obergriff 60 cm, Arme gestreckt bis zur Stange am Boden.',
    {'O': 'Explosiv: Stange senkrecht an die untere Brust (71 cm), Ellbogen nach hinten oben.',
     'D20': 'Kontrolliert zurück auf den Boden.',
     'P': 'Pause: Stange liegt, Spannung bleibt.'},
    'Oberkörper waagrecht.',
    'Hüfte streckt mit.'),
   seq_of(_PR_K + [('P', 29)]),
   {'cam': [-2.6, -1.6, 0.95], 'target': [0.0, -0.05, 0.55], 'lens': 32},
   props=G.langhantel('BB', scheibe=BR_PLATE))


# ---------- #2631 Einarmiges Rudern an der Landmine, quer ----------
# Landmine rechts, die Stange liegt quer (in x); Hand ganz am Ende der Hülse unter der rechten Schulter, Scheibe rechts
# davon. Steigt die Hand, rückt sie auf dem Kreis um den Drehpunkt 12 cm nach außen neben die Brust.
PUR_FEET = {'L': (0.30, 0.0), 'R': (-0.30, 0.0)}
PUR_LEAN = 57.5                                 # gemessen Rumpf 60°
PUR_R = 2.17


def pur_body():
    from lib import fk
    p = CX['stand'](PUR_LEAN, PUR_FEET, 30.0, hip_y=0.10, knee_leg='R')
    h, t = fk(p, ROOT0)['thighL']
    m = [(h[i] + t[i]) / 2 for i in range(3)]
    return CA['arm_exact'](p, 'L', [m[0] + 0.01, m[1] - 0.04, m[2] + 0.08], [0.6, 0.3, 0.2])


def pur_low():
    S = joint(pur_body(), 'upperarmR')
    return [S[0], S[1], S[2] - CA['_arm_len']('R') + 1e-4]


def pur_pivot():
    a = pur_low()
    return [a[0] - math.sqrt(PUR_R ** 2 - (a[2] - 0.05) ** 2), a[1], 0.05]


PUR_P = pur_pivot()


def pur_pose(e):
    e = round(e, 4)
    a = pur_low()
    z = a[2] + (0.85 - a[2]) * e
    g = [PUR_P[0] + math.sqrt(PUR_R ** 2 - (z - 0.05) ** 2), a[1], z]
    p = CA['arm_exact'](pur_body(), 'R', g, [-1.0, 0.1, 0.3 + 0.8 * e])
    return lm_points(CA['twist_arms'](p, -90, sides='R'), g, PUR_P)


_PUR, _PUR_KEYS = _updown(pur_pose, 19, 7, 41)
mv('ex-perpendicular-unilateral-landmine-row', _PUR,
   ('Landmine rechts, Langhantel mit 20-kg-Scheibe liegt quer; Fersen 60 cm, Knie 30°, Oberkörper 60° vor; rechte Hand '
    'im Obergriff ganz am Ende der Hülse unter der rechten Schulter, Arm gestreckt (49 cm); linke Hand auf dem '
    'Oberschenkel.',
    {'O': 'Ziehen: Ellbogen abgespreizt nach außen oben, Hand im Bogen um den Drehpunkt auf 85 cm neben die Brust; '
          'kurz halten.',
     'D42': 'Absenken, bis der Arm gestreckt ist.'},
    'Rumpf.',
    'Aufdrehen.'),
   seq_of(_PUR_KEYS),
   {'cam': [-2.0, -2.0, 0.90], 'target': [0.0, -0.20, 0.70], 'lens': 30},
   props=G.landmine(tuple(PUR_P), scheibe=LM_PLATE))


# ---------- #2632 Pullback (Rudern mit Aufrichten am tiefen Kabelzug) ----------
# Stand mit Blick zum Turm (+x, tilt gz 90), Rolle unten (10 cm) 120 cm vor den Sprunggelenken; zwei D-Griffe an einem
# Karabiner. Unten Oberkörper 60° vor, Knie 20°, Arme gestreckt in Linie mit dem Kabel; beim Ziehen streckt die Hüfte
# bis senkrecht (Knie 5°), die Griffe kommen an den Bauch.
PB_FEET = {'L': (0.12, 0.0), 'R': (-0.12, 0.0)}
PB_LEAN = 58.3                                  # gemessen Rumpf 60°
PB_D = 1.20
PB_END = 1.00                                   # Griffe am Bauch (Nabelhöhe)


def pb_body(e):
    from lib import tilt
    p = CX['stand'](PB_LEAN * (1 - e), PB_FEET, 20.0 - 15.0 * e, hip_y=0.10 * (1 - e))
    return tilt(p, gz=90.0)


def pb_rolle():
    p = pb_body(0.0)
    return [joint(p, 'footR')[0] + PB_D, 0.0, 0.10]


PB_ROLLE = pb_rolle()


def pb_start(sd):
    p = pb_body(0.0)
    S = joint(p, 'upperarm' + sd)
    sy = 1 if sd == 'L' else -1
    aim = [PB_ROLLE[0], sy * 0.075, PB_ROLLE[2]]
    v = [aim[i] - S[i] for i in range(3)]
    n = math.sqrt(sum(c * c for c in v))
    return [S[i] + (CA['_arm_len'](sd) - 1e-4) * v[i] / n for i in range(3)]


PB_A = {sd: pb_start(sd) for sd in 'LR'}


def pb_pose(e):
    e = round(e, 4)
    p = pb_body(e)
    H = [(joint(p, 'thighL')[i] + joint(p, 'thighR')[i]) / 2 for i in range(3)]
    if e:
        p = retract(p, 6.0 * e)
    for sd, sy in (('L', 1), ('R', -1)):
        a = PB_A[sd]
        b = [H[0] + 0.11, sy * 0.10, PB_END]
        t = [a[i] + (b[i] - a[i]) * e for i in range(3)]
        p = CA['arm_exact'](p, sd, t, [-1.0, sy * 0.5, -0.4])
    return rope_at(p, PB_ROLLE, strand=0.20)


def pb_props():
    a = pb_pose(0.0)
    return G.mit_seil(G.kabelturm([round(v, 4) for v in PB_ROLLE], 'links', 'p:RC', last=4),
                      round(math.dist(PB_ROLLE, (a['RCx'], a['RCy'], a['RCz'])), 4)) + rope_props() + [
        {'t': 'handle', 'hand': 'L', 'len': 0.13}, {'t': 'handle', 'hand': 'R', 'len': 0.13}]


_PB, _PB_KEYS = _updown(pb_pose, 29, 10, 43)
mv('ex-pullback', _PB,
   ('Stand mit Blick zum Kabelturm, Rolle unten (10 cm) 120 cm vor den Sprunggelenken, zwei D-Griffe am Karabiner; '
    'Knie 20°, Oberkörper 60° vor, Rücken gerade; Arme gestreckt in Linie mit dem Kabel schräg nach vorn unten.',
    {'O': 'Ziehen und Aufrichten: die Hüfte streckt bis senkrecht, zugleich ziehen die Ellbogen nach hinten; Griffe an '
          'den Bauch (100 cm); halten.',
     'D48': 'Zurück: Arme strecken, Oberkörper 60° vor.'},
    'Rücken gerade, Füße.',
    'Rundrücken.'),
   seq_of(_PB_KEYS),
   {'cam': [0.35, -3.3, 1.00], 'target': [0.35, 0.0, 0.85], 'lens': 32},
   props=pb_props())


# ---------- #2633 Vorgebeugtes Rudern im Untergriff, Oberkörper 75° ----------
# Wie #2596, Oberkörper 75° vor (BRV_BODY: gemessen Rumpf 75°, Schultergelenke über der Stange); Stange an den Bauch,
# eine Sekunde halten.
BRV_BODY = (72.0, 0.325)

_BRV, _BRV_KEYS = _updown(lambda e: br_pose(e, 0.18, 0.25, body=BRV_BODY, pole=(0.05, 0.8, 0.5), twist=180.0),
                          24, 24, 38)
mv('ex-reverse-grip-bent-over-rows', _BRV,
   ('Langhantel 60 kg (Scheiben Ø 45 cm); Knie 20°, Oberkörper 75° vor, Rücken gerade, Blick nach vorn; Untergriff '
    '50 cm (Handflächen nach vorn), Arme hängen senkrecht unter den Schultern, Stange 37 cm.',
    {'O': 'Ziehen: Stange senkrecht hoch und oben an den Bauch (79 cm), Ellbogen nach hinten oben.',
     'O2': 'Eine Sekunde halten.',
     'D56': 'Absenken, bis die Arme gestreckt sind.'},
    'Oberkörper, Kopf.',
    'Aufrichten.'),
   seq_of(_BRV_KEYS),
   {'cam': [-2.6, -1.6, 0.95], 'target': [0.0, -0.05, 0.70], 'lens': 32},
   props=G.langhantel('BB', scheibe=BR_PLATE))


# ---------- #2634 Rudern an den Turnringen ----------
# Wie #2613 (irs_body, Fersen Drehpunkt), Turnringe an der Klimmzugstange des Racks (Gurte bis 222 cm, Ringe 50 cm
# auseinander). Start Körper 16° zum Boden, Arme gestreckt in Linie mit den Gurten; Zug: Brust zwischen die Ringe, bis
# die Gurte senkrecht hängen (Körper 46°, Ringe 100 cm).
RR_TH = (16.0, 45.84)                           # _bis: Gurt beim Start in Linie mit dem gestreckten Arm, oben senkrecht
RR_AZ = 2.22
RR_GX, RR_AX = 0.22, 0.25


def rr_anchor(sd):
    sx = 1 if sd == 'L' else -1
    return [sx * RR_AX, irs_grip_at(RR_TH[1])[1], RR_AZ]


def rr_grips():
    S0 = joint(irs_body(RR_TH[0]), 'upperarmR')
    L = CA['_arm_len']('R') - 1e-4
    A = rr_anchor('R')
    v = [A[1] - S0[1], A[2] - S0[2]]
    n = math.hypot(v[0], v[1])
    g0 = [0.0, S0[1] + L * v[0] / n, S0[2] + L * v[1] / n]
    return g0, irs_grip_at(RR_TH[1])


def rr_pose(e):
    e = round(e, 4)
    A = rr_anchor('R')
    g0, g1 = rr_grips()
    p = irs_body(RR_TH[0] + (RR_TH[1] - RR_TH[0]) * e)
    a0 = math.atan2(g0[2] - A[2], g0[1] - A[1])
    a1 = math.atan2(g1[2] - A[2], g1[1] - A[1])
    r = math.hypot(g0[1] - A[1], g0[2] - A[2])
    a = a0 + (a1 - a0) * e
    for sd, sx in (('R', -1), ('L', 1)):
        p = CA['arm_exact'](p, sd, [sx * RR_GX, A[1] + r * math.cos(a), A[2] + r * math.sin(a)], [sx * 1.0, 0.3, -0.3])
    return retract(p, 8.0 * e) if e else p


_RR, _RR_KEYS = _updown(rr_pose, 24, 7, 41)
mv('ex-ring-row', _RR,
   ('Turnringe an der Klimmzugstange des Racks, 50 cm auseinander; Rückenlage schräg unter den Ringen, Fersen am Boden, '
    'Körper gestreckt 16° zum Boden; Arme gestreckt in Linie mit den Gurten, Neutralgriff.',
    {'O': 'Ziehen: Ellbogen am Körper nach hinten, Brust zwischen die Ringe, bis die Gurte senkrecht hängen (Körper 46°, '
          'Ringe 100 cm); kurz halten.',
     'D47': 'Zurück, bis die Arme gestreckt sind.'},
    'Körperlinie.',
    'Becken sackt.'),
   seq_of(_RR_KEYS),
   {'cam': [-3.0, 1.30, 0.90], 'target': [0.0, 0.70, 0.70], 'lens': 26},
   props=G.rack(0.0, rr_anchor('R')[1], ablage=0.30) + G.turnringe({sd: rr_anchor(sd) for sd in 'LR'}))


# ---------- #2635 Langhantelrudern ----------
# Wie #2592 (br_body, Oberkörper 45°), Obergriff 55 cm; Stange an den Bauch unter dem Nabel; unten lösen sich die
# Schulterblätter kurz.
_ROW_P, _ROW_K = _updown(lambda e: br_pose(e, 0.10, 0.275), 19, 7, 36)
_ROW_P['P'] = br_pose(0.0, 0.10, 0.275)
mv('ex-row', _ROW_P,
   ('Langhantel 60 kg (Scheiben Ø 45 cm); Fersen 30 cm, Knie 20°, Hüfte zurück, Oberkörper 45° vor, Rücken gerade; '
    'Obergriff 55 cm, Arme hängen senkrecht, Stange über dem Mittelfuß.',
    {'O': 'Ziehen: Ellbogen nach hinten oben am Rumpf vorbei, Schulterblätter zusammen; Stange fast senkrecht an den '
          'Bauch unter dem Nabel (88 cm); kurz halten.',
     'D33': 'Absenken auf derselben Bahn, bis die Arme gestreckt sind.',
     'P': 'Unten: Schulterblätter lösen sich, Stange hängt.'},
    'Oberkörper 45°, Knie, Füße, Kopf.',
    'Aufrichten; Rundrücken; Stange wippt über die Knie.'),
   seq_of(_ROW_K + [('P', 5)]),
   {'cam': [-2.6, -1.6, 0.95], 'target': [0.0, -0.05, 0.80], 'lens': 32},
   props=G.langhantel('BB', scheibe=BR_PLATE))


# ---------- #2636 Kurzhantelrudern bäuchlings auf der hohen Flachbank ----------
# Wie #2623 (Polster 70 cm), Kinn über dem Polsterende: Schultergelenke 18 cm dahinter auf dem Polster; Kurzhanteln
# (12,5 kg) im Neutralgriff hängen neben dem Polster (Hände 21 cm neben der Mitte, Köpfe außen an der Bankkante).
LRB_BACK = 0.18
LRB_GX = 0.21
LRB_TOP = 0.60


def lrb_body():
    p = lcr_body()
    return dict(p, dy=p['dy'] + LRB_BACK + 0.08)


def lrb_pose(e):
    e = round(e, 4)
    p = lrb_body()
    S = joint(p, 'upperarmR')
    L = CA['_arm_len']('R') - 1e-4
    z0 = S[2] - math.sqrt(L * L - (LRB_GX - abs(S[0])) ** 2)
    z = z0 + (LRB_TOP - z0) * e
    if e:
        p = retract(p, 6.0 * e)
    for sd, sx in (('L', 1), ('R', -1)):
        p = CA['arm_exact'](p, sd, [sx * LRB_GX, S[1], z], [sx * 0.6, 0.6, 0.5])
    return p


_LRB, _LRB_KEYS = _updown(lrb_pose, 22, 7, 43)
mv('ex-rowing-lying-on-bench', _LRB,
   ('Hohe Flachbank (70 cm); Bauchlage längs, Kinn über dem Polsterende, Beine gestreckt; Kurzhanteln im Neutralgriff, '
    'Arme hängen senkrecht neben dem Polster.',
    {'O': 'Ziehen: Ellbogen nach oben hinten, Hanteln senkrecht hoch neben die Bankkante (Griffe 60 cm); kurz halten.',
     'D38': 'Absenken, bis die Arme gestreckt hängen.'},
    'Brust, Beine.',
    'Kopf heben.'),
   seq_of(_LRB_KEYS),
   {'cam': [-2.4, -1.4, 0.70], 'target': [0.0, -0.10, 0.50], 'lens': 32},
   props=G.flachbank(0.0, LCR_BENCH_Y, oben=LCR_TOP) + [{'t': 'dumbbells', 'axis': 'y'}])


# ---------- #2637 Enges Rudern sitzend am Ruderzug ----------
# Wie #2621 (gleiche Posen und Zeiten).
mv('ex-rowing-seated-narrow-grip', _LPN,
   ('Ruderzug sitzend mit V-Griff; Fußballen an den Platten, Knie 20°; Rumpf senkrecht; Arme gestreckt, Hände am '
    'V-Griff 68 cm hoch.',
    {'O': 'Ziehen: Ellbogen streifen die Rippen und gehen hinter den Rücken; Griff waagerecht bis an den Bauch, '
          'Schulterblätter zusammen; halten.',
     'D52': 'Zurück, bis die Arme gestreckt sind.'},
    'Oberkörper.',
    'Zurücklehnen.'),
   seq_of(_LPN_KEYS),
   {'cam': [-3.0, 0.0, 0.90], 'target': [0.0, -0.35, 0.65], 'lens': 32},
   props=rz_props(_LPN['A'], 'p:VC', [_LPN['A'][k] for k in ('VCx', 'VCy', 'VCz')]) + vgrip_props())


# ---------- #2638 Rudern am Schlingentrainer im Stand ----------
# Wie #2613 (irs_body: gestreckt von den Fersen, Zehen hoch), steil: Anker 225 cm, 40 cm vor den Fersen (−y). Start
# Körper 50° zum Boden, Arme gestreckt in Linie mit den Gurten; Zug: Hände neben die Brust (12 cm entlang des Rumpfs
# zu den Füßen, 12 cm davor), dabei richtet sich der Körper auf, bis die gespannten Gurte die Hände dort halten (77°).
# Das Rack steht hinter dem Anker (vor der Figur), der Gurt hängt an seiner hinteren oberen Querstange.
TRX_A = (-0.40, 2.25)                          # Gurt um die hintere obere Querstange des Racks
TRX_TH = (50.0, 77.31)                         # _bis: Hände oben auf dem Kreis der gespannten Gurte
TRX_DN, TRX_UP = 0.12, 0.12


def trx_grip_end():
    S = joint(irs_body(TRX_TH[1]), 'upperarmR')
    t = math.radians(TRX_TH[1])
    return [S[0] - 0.03, S[1] - TRX_DN * math.cos(t) - TRX_UP * math.sin(t),
            S[2] - TRX_DN * math.sin(t) + TRX_UP * math.cos(t)]


def trx_grips():
    S0 = joint(irs_body(TRX_TH[0]), 'upperarmR')
    L = CA['_arm_len']('R') - 1e-4
    v = [TRX_A[0] - S0[1], TRX_A[1] - S0[2]]
    n = math.hypot(v[0], v[1])
    return [S0[0] - 0.03, S0[1] + L * v[0] / n, S0[2] + L * v[1] / n], trx_grip_end()


def trx_pose(e):
    e = round(e, 4)
    ay, az = TRX_A
    g0, g1 = trx_grips()
    p = irs_body(TRX_TH[0] + (TRX_TH[1] - TRX_TH[0]) * e)
    a0, a1 = math.atan2(g0[2] - az, g0[1] - ay), math.atan2(g1[2] - az, g1[1] - ay)
    r = math.hypot(g0[1] - ay, g0[2] - az)
    a = a0 + (a1 - a0) * e
    for sd, sx in (('R', -1), ('L', 1)):
        p = CA['arm_exact'](p, sd, [sx * abs(g0[0]), ay + r * math.cos(a), az + r * math.sin(a)], [sx * 1.0, 0.5, -0.6])
    return retract(p, 8.0 * e) if e else p


_TRX, _TRX_KEYS = _updown(trx_pose, 24, 7, 41)
mv('ex-rowing-with-trx-band', _TRX,
   ('Schlingentrainer an der hinteren Querstange des Racks, Anker 225 cm, 40 cm vor den Fersen; Fersen am Boden, Körper '
    'gestreckt 50° zum Boden nach hinten gelehnt; Arme gestreckt in Linie mit den Gurten, Neutralgriff.',
    {'O': 'Ziehen: Hände neben die Brust, Ellbogen nach hinten; der Körper richtet sich dabei auf 77° auf; '
          'Schulterblätter zusammen; kurz halten.',
     'D39': 'Zurück, bis die Arme gestreckt sind.'},
    'Körperlinie.',
    'Hüfte knickt.'),
   seq_of(_TRX_KEYS),
   {'cam': [-3.2, 0.30, 1.10], 'target': [0.0, 0.20, 1.10], 'lens': 28},
   props=G.rack(0.0, TRX_A[0] - 1.175, ablage=0.30) + [G.rohr([0.0, TRX_A[0], 2.28], [0.0, TRX_A[0], TRX_A[1]],
                                                               0.012, G.SCHWARZ)] +
   G.schlingentrainer((0.0, TRX_A[0], TRX_A[1]), stange=0))


# ---------- #2639 Einarmiges Rudern sitzend am Ruderzug (links) ----------
# Ruderzug wie #2620; Einhandgriff links im Obergriff, Rumpf 20° vor, linke Schulter vorgezogen, Arm gestreckt auf
# 68 cm. Zug: Rumpf richtet sich auf, Ellbogen dicht am Rumpf nach hinten, die Hand dreht 90° in den Neutralgriff,
# Griff neben den Bauch. Rechte Hand liegt auf dem rechten Oberschenkel.
OSC_GX = 0.12
OSC_END = (0.17, -0.12)                         # Griff am Ende: x, y (neben dem Bauch)


def osc_pose(e):
    from lib import fk
    e = round(e, 4)
    p = rz_body(20.0 * (1 - e))
    p = dict(p, clavL=retract(p, -8.0 * (1 - e) + 10.0 * e)['clavL'])
    L = CA['_arm_len']('L') - 1e-4
    p0 = rz_body(20.0)
    p0 = dict(p0, clavL=retract(p0, -8.0)['clavL'])
    S0 = joint(p0, 'upperarmL')
    a = [OSC_GX, S0[1] - math.sqrt(L * L - (S0[2] - CR_Z) ** 2 - (abs(S0[0]) - OSC_GX) ** 2), CR_Z]
    b = [OSC_END[0], OSC_END[1], CR_Z]
    t = [a[i] + (b[i] - a[i]) * e for i in range(3)]
    p = CA['arm_exact'](p, 'L', t, [0.25, 1.0, -0.3])
    h, k = fk(p, ROOT0)['thighR']
    m = [h[i] + 0.6 * (k[i] - h[i]) for i in range(3)]
    p = CA['arm_exact'](p, 'R', [m[0] - 0.01, m[1], m[2] + 0.08], [-0.6, 0.3, 0.2])
    return CA['twist_arms'](p, -90.0 * (1 - e), 'L')


def osc_props():
    from ablauf_carry import _grip
    return rz_props(None, 'handL', _grip(osc_pose(0.0), 'L')) + [{'t': 'handle', 'hand': 'L', 'len': 0.13}]


_OSC, _OSC_KEYS = _updown(osc_pose, 24, 10, 43)
mv('ex-seated-one-arm-cable-pulley-rows', _OSC,
   ('Ruderzug sitzend mit Einhandgriff; Fußballen an den Platten, Knie 20°; Rumpf 20° vor, linke Schulter vorgezogen; '
    'linke Hand im Obergriff, Arm gestreckt, Griff 68 cm hoch; rechte Hand auf dem rechten Oberschenkel.',
    {'O': 'Ziehen: Rumpf richtet sich auf, linker Ellbogen dicht am Rumpf nach hinten, die Hand dreht 90° in den '
          'Neutralgriff; Griff waagerecht neben den Bauch; halten.',
     'D43': 'Zurück: Arm strecken, Rumpf 20° vor, Schulter vorgezogen.'},
    'Beine.',
    'Rumpf dreht mit.'),
   seq_of(_OSC_KEYS),
   {'cam': [2.2, -2.2, 0.90], 'target': [0.0, -0.35, 0.65], 'lens': 32},
   props=osc_props())


# ---------- #2640 Rudern im Langsitz mit Band und V-Griff ----------
# Langsitz auf der Matte (ablauf_calf_raise.long_sit, Rumpf senkrecht, Schultergelenke 61 cm); Band (mittel, schwarz)
# um beide Fußsohlen (Fußballen, 18 cm hoch) zum V-Griff; Arme gestreckt nach vorn unten, Griffe 40 cm. Zug: Griff fast
# waagrecht an den Bauch (35 cm), Ellbogen hinter den Rücken, Schulterblätter zusammen.
LSV_SOLE = (0.10, -0.88, 0.18)
LSV_Z = (0.40, 0.35)
LSV_BELLY = -0.15


def lsv_band_mid():
    return [0.0, LSV_SOLE[1], LSV_SOLE[2]]


def lsv_pose(e):
    from ablauf_calf_raise import long_sit
    from ablauf_carry import _grip
    e = round(e, 4)
    p = retract(long_sit(0.0), 10.0 * e)
    for sd, sx in (('L', 1), ('R', -1)):
        S = joint(long_sit(0.0), 'upperarm' + sd)
        L = CA['_arm_len'](sd) - 1e-4
        y0 = S[1] - math.sqrt(L * L - (S[2] - LSV_Z[0]) ** 2 - (abs(S[0]) - 0.075) ** 2)
        t = [sx * 0.075, y0 + (LSV_BELLY - y0) * e, LSV_Z[0] + (LSV_Z[1] - LSV_Z[0]) * e]
        p = CA['arm_exact'](p, sd, t, [sx * 0.25, 1.0, -0.3])
    gl, gr = _grip(p, 'L'), _grip(p, 'R')
    m = [(gl[i] + gr[i]) / 2 for i in range(3)]
    b = lsv_band_mid()
    d = [b[i] - m[i] for i in range(3)]
    n = math.sqrt(sum(c * c for c in d))
    return dict(p, VCx=m[0] + 0.13 * d[0] / n, VCy=m[1] + 0.13 * d[1] / n, VCz=m[2] - 0.06 + 0.13 * d[2] / n)


def lsv_props():
    band = [G.rohr([sx * LSV_SOLE[0], LSV_SOLE[1], LSV_SOLE[2]], 'p:VC', 0.008, '#16181D') for sx in (-1, 1)]
    band.append(G.rohr([-LSV_SOLE[0], LSV_SOLE[1] - 0.01, LSV_SOLE[2]], [LSV_SOLE[0], LSV_SOLE[1] - 0.01, LSV_SOLE[2]],
                       0.008, '#16181D'))
    return [G.matte((0.0, -0.45), 'y')] + band + vgrip_props()


_LSV, _LSV_KEYS = _updown(lsv_pose, 22, 7, 43)
mv('ex-seated-v-grip-row', _LSV,
   ('Langsitz auf der Matte, Beine gestreckt; Widerstandsband um die Fußsohlen zum V-Griff; Rumpf senkrecht; Arme '
    'gestreckt nach vorn unten, Griffe 40 cm hoch.',
    {'O': 'Ziehen: Griff fast waagrecht an den Bauch (35 cm), Ellbogen hinter den Rücken, Schulterblätter zusammen; '
          'halten.',
     'D38': 'Zurück, bis die Arme gestreckt sind.'},
    'Rumpf senkrecht.',
    'Zurücklehnen.'),
   seq_of(_LSV_KEYS),
   {'cam': [-2.6, -0.45, 0.60], 'target': [0.0, -0.40, 0.35], 'lens': 30},
   props=lsv_props(), ground='floor')


# ---------- #2641 Shotgun Row am tiefen Kabelzug ----------
# Weite Schrittstellung mit Blick zum Turm (+x, tilt gz 90), linker Fuß vorn, Fersen 80 cm in Längsrichtung, vorderes
# Sprunggelenk 90 cm vor der Rolle (10 cm); Oberkörper 20° vor. Rechter Arm gestreckt in Linie mit dem Kabel, Schulter
# vorgeschoben, Obergriff (Handfläche unten). Zug: Schulter zurück, Ellbogen nah am Körper nach hinten, die Hand dreht
# 180° nach außen (Handfläche oben), Griff an die rechte Hüfte (90 cm).
SGR_FEET = {'L': (0.12, -0.40), 'R': (-0.12, 0.40)}
SGR_LEAN = 19.0                                 # gemessen Rumpf 20°
SGR_D = 0.90


def sgr_body(e):
    from lib import tilt
    p = CX['stand'](SGR_LEAN, SGR_FEET, 15.0, hip_y=0.0, knee_leg='L')
    p = dict(p, clavR=retract(p, -8.0 * (1 - e) + 6.0 * e)['clavR'])
    return tilt(p, gz=90.0)


def sgr_rolle():
    return [joint(sgr_body(0.0), 'footL')[0] + SGR_D, joint(sgr_body(0.0), 'thighR')[1], 0.10]


SGR_ROLLE = sgr_rolle()


def sgr_start():
    p = sgr_body(0.0)
    S = joint(p, 'upperarmR')
    v = [SGR_ROLLE[i] - S[i] for i in range(3)]
    n = math.sqrt(sum(c * c for c in v))
    return [S[i] + (CA['_arm_len']('R') - 1e-4) * v[i] / n for i in range(3)]


SGR_A = sgr_start()


def sgr_pose(e):
    e = round(e, 4)
    p = sgr_body(e)
    H = joint(p, 'thighR')
    b = [H[0] + 0.05, H[1] - 0.13, 0.90]
    c = [b[0] + 0.15, b[1], SGR_A[2]]
    t = [(1 - e) ** 2 * SGR_A[i] + 2 * e * (1 - e) * c[i] + e * e * b[i] for i in range(3)]
    p = CA['arm_exact'](p, 'R', t, [-1.0, -0.3, -0.5])
    return CA['twist_arms'](p, -90.0 + 180.0 * e, 'R')


def sgr_props():
    from ablauf_carry import _grip
    return G.mit_seil(G.kabelturm([round(v, 4) for v in SGR_ROLLE], 'links', 'handR', last=2),
                      round(math.dist(SGR_ROLLE, _grip(sgr_pose(0.0), 'R')), 4)) + [
        {'t': 'handle', 'hand': 'R', 'len': 0.13}]


_SGR, _SGR_KEYS = _updown(sgr_pose, 22, 7, 38)
mv('ex-shotgun-row', _SGR,
   ('Weite Schrittstellung mit Blick zum Kabelturm (Rolle unten), linker Fuß vorn, 90 cm vor der Rolle; Oberkörper 20° '
    'vor; rechter Arm gestreckt in Linie mit dem Kabel, Schulter vorgeschoben, Einhandgriff mit der Handfläche nach unten.',
    {'O': 'Ziehen: Schulter zurück, Ellbogen nah am Körper nach hinten, die Hand dreht 180° nach außen (Handfläche oben); '
          'Griff an die rechte Hüfte (90 cm); kurz halten.',
     'D37': 'Zurück, bis der Arm gestreckt zur Rolle zeigt.'},
    'Becken, Rumpf.',
    'Rumpf dreht weit mit.'),
   seq_of(_SGR_KEYS),
   {'cam': [0.35, -3.3, 1.00], 'target': [0.35, 0.0, 0.85], 'lens': 32},
   props=sgr_props())


# ---------- #2642 Schlittenrudern ----------
# Stand mit Blick zum Schlitten (40 kg) am Zugseil (5 m bis zur Öse), Füße hüftbreit, Knie 25°, Oberkörper 15° vor; Arme
# gestreckt in Linie mit dem Seil, zwei Griffe am Seilende. Rudern: Ellbogen nach hinten, Griffe an den Bauch (100 cm),
# der Schlitten rutscht 45 cm heran (Pose-Punkt SL = Öse, Schlitten über CA['moving']); Vorgreifen: Arme strecken, der
# Schlitten bleibt liegen (das Seil hängt etwas durch, als Linie gezeigt). Danach beginnt der Clip von vorn.
SRW_FEET = {'L': (0.12, 0.0), 'R': (-0.12, 0.0)}
SRW_LEAN = 15.0                                 # gemessen Rumpf 15°
SRW_ROPE = 5.0
SRW_STEP = 0.45


def srw_body():
    return CX['stand'](SRW_LEAN, SRW_FEET, 25.0)


def srw_eye0():
    S = joint(srw_body(), 'upperarmR')
    return [0.0, S[1] - SRW_ROPE, 0.10]


SRW_EYE = srw_eye0()


def srw_start(sd):
    p = srw_body()
    S = joint(p, 'upperarm' + sd)
    sx = 1 if sd == 'L' else -1
    aim = [sx * 0.05, SRW_EYE[1], SRW_EYE[2]]
    v = [aim[i] - S[i] for i in range(3)]
    n = math.sqrt(sum(c * c for c in v))
    return [S[i] + (CA['_arm_len'](sd) - 1e-4) * v[i] / n for i in range(3)]


def srw_pose(e, s):
    e = round(e, 4)
    p = srw_body()
    H = [(joint(p, 'thighL')[i] + joint(p, 'thighR')[i]) / 2 for i in range(3)]
    if e:
        p = retract(p, 8.0 * e)
    for sd, sx in (('L', 1), ('R', -1)):
        a = srw_start(sd)
        b = [sx * 0.10, H[1] - 0.17, 1.00]
        t = [a[i] + (b[i] - a[i]) * e for i in range(3)]
        p = CA['arm_exact'](p, sd, t, [sx * 0.5, 1.0, -0.4])
    eye = [SRW_EYE[0], SRW_EYE[1] + s, SRW_EYE[2]]
    return dict(rope_at(p, eye, strand=0.30), SLx=eye[0], SLy=eye[1], SLz=eye[2])


def srw_poses():
    c = lambda t: 0.5 - 0.5 * math.cos(math.pi * t)
    keys = [(f, 'A' if f == 0 else 'Z%d' % f, srw_pose(c(f / 19), SRW_STEP * c(f / 19))) for f in (0, 5, 10, 15)]
    keys.append((19, 'O', srw_pose(1.0, SRW_STEP)))
    keys += [(f, 'V%d' % f, srw_pose(c(1 - (f - 19) / 38), SRW_STEP)) for f in (27, 35, 43, 51)]
    keys.append((57, 'E', srw_pose(0.0, SRW_STEP)))
    return timed(keys, 57)


def srw_props():
    eye = G.schlitten_oese(-SRW_EYE[1] + 0.05)
    return CA['moving'](G.schlitten(-SRW_EYE[1] + 0.05), eye, 'SL') + [
        {'t': 'line', 'from': 'p:SL', 'to': 'p:RC', 'r': 0.015, 'color': '#C8B27A'}] + rope_props()


_SRW, _SRW_KEYS = srw_poses()
mv('ex-sled-row', _SRW,
   ('Stand mit Blick zum Schlitten (40 kg), Zugseil 5 m mit zwei Griffen, gespannt; Füße hüftbreit, Knie 25°, '
    'Oberkörper 15° vor; Arme gestreckt in Linie mit dem Seil.',
    {'O': 'Rudern: Ellbogen nach hinten, Griffe an den Bauch (100 cm); der Schlitten rutscht 45 cm heran.',
     'V35': 'Vorgreifen: Arme strecken, der Schlitten bleibt liegen.',
     'E': 'Arme gestreckt; der nächste Zug beginnt (nach einigen Zügen rückwärts gehen).'},
    'Füße, Rumpfneigung.',
    'Zurückfallen.'),
   seq_of(_SRW_KEYS),
   {'cam': [-6.0, -3.0, 1.30], 'target': [0.0, -3.0, 0.55], 'lens': 24},
   props=srw_props())


# ---------- #2643 Vorgebeugtes Rudern an der Multipresse ----------
# Haltung wie #2633 (BRV_BODY, Oberkörper 75°). Die Führung hält die Stange senkrecht: Bahn 4 cm vor den
# Sprunggelenken, so dass sie oben die untere Brust trifft (35 cm über den Hüftgelenken entlang der Rumpfachse) und
# unten mit gestreckten Armen 11 cm vor den Schienbeinen hängt.
SBR_TOP_A = 0.35


def sbr_line():
    p = br_body(*BRV_BODY)
    b = belly_bar(p, SBR_TOP_A)
    S = joint(p, 'upperarmR')
    L = CA['_arm_len']('R') - 1e-4
    z0 = S[2] - math.sqrt(L * L - (b[1] - S[1]) ** 2 - (0.30 - abs(S[0])) ** 2)
    return b[1], z0, b[2]


SBR_Y, SBR_Z0, SBR_Z1 = sbr_line()


def sbr_pose(e):
    e = round(e, 4)
    p = retract(br_body(*BRV_BODY), 6.0 * e)
    bar = [0.0, SBR_Y, SBR_Z0 + (SBR_Z1 - SBR_Z0) * e]
    return OL['lb_set'](p, bar, 0.30, pole=lambda sx: [sx * 0.25, 0.7, 0.6])


_SBR, _SBR_KEYS = _updown(sbr_pose, 24, 24, 38)
mv('ex-smith-machine-bent-over-row', _SBR,
   ('Multipresse, je Seite eine 20-kg-Scheibe; Knie 20°, Oberkörper 75° vor, Rücken gerade; Obergriff 60 cm, Arme '
    'gestreckt, Stange aus den Haken gedreht (38 cm), 4 cm vor den Sprunggelenken.',
    {'O': 'Ziehen: Stange senkrecht in der Führung an die untere Brust (82 cm), Ellbogen nach hinten oben.',
     'O2': 'Eine Sekunde halten.',
     'D56': 'Absenken, bis die Arme gestreckt sind.'},
    'Oberkörper.',
    'Aufrichten.'),
   seq_of(_SBR_KEYS),
   {'cam': [-2.6, -1.6, 0.95], 'target': [0.0, -0.05, 0.70], 'lens': 32},
   props=G.multipresse(round(SBR_Y, 4), 'BB', scheiben=1))


# ---------- #2644 Rudern auf der Bank mit gerader Stange ----------
# Stand auf der Flachbank (44 cm), Oberkörper waagrecht; mit gestreckten Armen reicht die Hand nur dann bis zur Stange
# auf dem Polster (46 cm, 2 cm über den Sohlen), wenn die Knie 98° gebeugt sind (Schultergelenke 106 cm). Die Stange
# liegt senkrecht unter den Schultergelenken (Fußspitzen 10 cm dahinter) und steigt senkrecht an die Brust (92 cm).
SBM_BENCH = 0.44
SBM_KNEE, SBM_LEAN, SBM_HY = 98.16, 84.0, 0.1786
SBM_LOW, SBM_TOP = 0.46, 0.92


def sbm_body():
    p = OL['lb_body'](SBM_KNEE, SBM_LEAN, SBM_HY, x=0.125, out=0.0)
    return dict(p, dz=p['dz'] + SBM_BENCH)


SBM_Y = round(sum(joint(sbm_body(), 'upperarm' + s)[1] for s in 'LR') / 2, 4)


def sbm_pose(e):
    e = round(e, 4)
    p = retract(sbm_body(), 8.0 * e)
    bar = [0.0, SBM_Y, SBM_LOW + (SBM_TOP - SBM_LOW) * e]
    return OL['lb_set'](p, bar, 0.25, pole=lambda sx: [sx * 0.6, 0.9, 0.7])


_SBM, _SBM_KEYS = _updown(sbm_pose, 22, 7, 43)
mv('ex-straight-bar-bench-mid-rows', _SBM,
   ('Stand auf der Flachbank (44 cm), Fußspitzen 10 cm hinter der Langhantel auf dem Polsterende; Knie 98°, Oberkörper '
    'waagrecht, Rücken gerade; Obergriff 50 cm, Arme gestreckt, Stange liegt auf (46 cm).',
    {'O': 'Ziehen: Ellbogen nach hinten oben, Stange senkrecht vom Polster an die Brust (92 cm).',
     'O2': 'Schulterblätter zusammen.',
     'D38': 'Absenken, bis die Stange wieder auf dem Polster aufsetzt.'},
    'Oberkörper.',
    'Aufrichten.'),
   seq_of(_SBM_KEYS),
   {'cam': [-2.6, 1.6, 1.25], 'target': [0.0, 0.0, 0.75], 'lens': 32},
   props=G.flachbank(0.0, round(SBM_Y + 0.59, 4)) + G.langhantel('BB', scheibe=BR_PLATE))


# ---------- #2645 Rudern am Schlingentrainer (Griffe 125 cm) ----------
# Wie #2638 (irs_body, Anker 225 cm an der hinteren oberen Querstange des Racks), Gurte so lang, dass die Griffe frei
# hängend 125 cm hoch sind (Gurt 100 cm): Anker 43 cm vor den Fersen. Start Körper 55° zum Boden, Arme gestreckt in
# Linie mit den Gurten; Zug: Hände neben die Brust (12 cm entlang des Rumpfs zu den Füßen, 12 cm davor). Die
# gespannten Gurte halten die Hände dort erst bei 88,7° (Bisektion), der Körper richtet sich also fast ganz auf.
SUS_A = (-0.4334, 2.25)                         # _bis: Gurt 100 cm bei Start 55°
SUS_TH = (55.0, 88.69)                          # _bis: Hände an der Brust auf dem Kreis der gespannten Gurte
SUS_DN, SUS_UP = 0.12, 0.12


def sus_grips():
    L = CA['_arm_len']('R') - 1e-4
    S0 = joint(irs_body(SUS_TH[0]), 'upperarmR')
    v = [SUS_A[0] - S0[1], SUS_A[1] - S0[2]]
    n = math.hypot(v[0], v[1])
    g0 = [S0[0] - 0.03, S0[1] + L * v[0] / n, S0[2] + L * v[1] / n]
    S = joint(irs_body(SUS_TH[1]), 'upperarmR')
    t = math.radians(SUS_TH[1])
    g1 = [S[0] - 0.03, S[1] - SUS_DN * math.cos(t) - SUS_UP * math.sin(t),
          S[2] - SUS_DN * math.sin(t) + SUS_UP * math.cos(t)]
    return g0, g1


def sus_pose(e):
    e = round(e, 4)
    ay, az = SUS_A
    g0, g1 = sus_grips()
    p = irs_body(SUS_TH[0] + (SUS_TH[1] - SUS_TH[0]) * e)
    a0, a1 = math.atan2(g0[2] - az, g0[1] - ay), math.atan2(g1[2] - az, g1[1] - ay)
    r = math.hypot(g0[1] - ay, g0[2] - az)
    a = a0 + (a1 - a0) * e
    for sd, sx in (('R', -1), ('L', 1)):
        p = CA['arm_exact'](p, sd, [sx * abs(g0[0]), ay + r * math.cos(a), az + r * math.sin(a)], [sx * 1.0, 0.5, -0.6])
    return retract(p, 8.0 * e) if e else p


_SUS, _SUS_KEYS = _updown(sus_pose, 24, 7, 41)
mv('ex-suspended-row', _SUS,
   ('Schlingentrainer an der hinteren Querstange des Racks, Anker 225 cm, 43 cm vor den Fersen, Griffe frei hängend '
    '125 cm; Fersen am Boden, Körper gestreckt 55° zum Boden nach hinten gelehnt; Arme gestreckt in Linie mit den '
    'Gurten, Neutralgriff.',
    {'O': 'Ziehen: Hände neben die Brust, Ellbogen nach hinten; der Körper richtet sich dabei fast ganz auf (89°); '
          'Schulterblätter zusammen; kurz halten.',
     'D39': 'Zurück, bis die Arme gestreckt sind.'},
    'Körperlinie.',
    'Hüfte knickt.'),
   seq_of(_SUS_KEYS),
   {'cam': [-3.2, 0.30, 1.10], 'target': [0.0, 0.20, 1.10], 'lens': 28},
   props=G.rack(0.0, SUS_A[0] - 1.175, ablage=0.30) + [G.rohr([0.0, SUS_A[0], 2.28], [0.0, SUS_A[0], SUS_A[1]],
                                                               0.012, G.SCHWARZ)] +
   G.schlingentrainer((0.0, SUS_A[0], SUS_A[1]), stange=0))
# ---------- #2647 T-Hantel-Rudern (Landmine, V-Griff unter der Stange) ----------
# Breitbeinig über der Stange (Fersen 50 cm), Knie 30°, Oberkörper 50° vor, Hüfte weit zurück (Schultergelenke über
# den Sprunggelenken). Der V-Griff hängt 10 cm unter der Stange, 1,72 m vom Drehpunkt (direkt hinter der Scheibe),
# 22 cm vor den Sprunggelenken; Arme gestreckt leicht nach vorn, Griffe 54 cm; Scheibe 10 kg (Stahl, Ø 33 cm) 16 cm vor
# den Fußspitzen. Zug im Bogen um den Drehpunkt, bis der Scheibenrand an der Brust anliegt (12 cm vor der Rumpfachse):
# Griffe 76 cm. Mit Scheiben Ø 45 cm stieße der Rand schon bei 66 cm an die Brust.
TBR_KNEE, TBR_LEAN, TBR_HY = 30.0, 49.0, 0.34
TBR_GY = -0.22
TBR_R = 1.72
TBR_HANG = 0.10
TBR_TOP = 0.755


def tbr_body():
    return OL['lb_body'](TBR_KNEE, TBR_LEAN, TBR_HY, x=0.25, out=10.0)


def _tbr_low(p):
    SR = joint(p, 'upperarmR')
    L = CA['_arm_len']('R') - 1e-4
    return SR[2] - math.sqrt(L * L - (abs(SR[0]) - 0.075) ** 2 - (SR[1] - TBR_GY) ** 2)


def tbr_pivot():
    bz = _tbr_low(tbr_body()) + TBR_HANG
    return [0.0, TBR_GY + math.sqrt(TBR_R ** 2 - (bz - 0.05) ** 2), 0.05]


TBR_P = tbr_pivot()


def tbr_pose(e):
    e = round(e, 4)
    p = retract(tbr_body(), 8.0 * e)
    z = _tbr_low(tbr_body()) + (TBR_TOP - _tbr_low(tbr_body())) * e
    B = lm_on_sphere(TBR_P, TBR_R, 0.0, z + TBR_HANG)
    for sd, sx in (('L', 1), ('R', -1)):
        p = CA['arm_exact'](p, sd, [sx * 0.075, B[1], z], [sx * 0.6, 0.6 + 0.3 * e, 0.3 + 0.5 * e])
    q = lm_points(p, B, TBR_P, TLB_PLATE)
    q.update({'TKx': B[0], 'TKy': B[1], 'TKz': B[2] - 0.02})
    for s, sx in (('L', 1), ('R', -1)):
        for k, dy in (('a', -0.06), ('b', 0.06)):
            q.update({'TH%s%sx' % (s, k): sx * 0.075, 'TH%s%sy' % (s, k): B[1] + dy, 'TH%s%sz' % (s, k): z})
    return q


def tbr_props():
    out = []
    for s in 'LR':
        out.append({'t': 'line', 'from': 'p:TH%sa' % s, 'to': 'p:TH%sb' % s, 'r': 0.016, 'color': '#2A2E37'})
        for k in 'ab':
            out.append({'t': 'line', 'from': 'p:TH%s%s' % (s, k), 'to': 'p:TK', 'r': 0.010, 'color': '#8C93A0',
                        'metal': 0.8})
    return out + [{'t': 'ball', 'r': 0.02, 'pt': 'TK', 'color': '#8C93A0'}]


_TBR, _TBR_KEYS = _updown(tbr_pose, 19, 7, 41)
mv('ex-tbar-row', _TBR,
   ('Langhantel mit einem Ende in der Landmine hinter der Figur, 10-kg-Scheibe vorn; breitbeinig über der Stange '
    '(Fersen 50 cm), Knie 30°, Oberkörper 50° vor; Hände am V-Griff unter der Stange direkt hinter der Scheibe, Arme '
    'gestreckt (Griffe 54 cm).',
    {'O': 'Ziehen: Ellbogen nach hinten oben, Griffe im Bogen um den Drehpunkt auf 76 cm, bis die Scheibe an der Brust anliegt.',
     'O2': 'Oben kurz halten, Schulterblätter zusammen.',
     'D42': 'Absenken, bis die Arme gestreckt sind.'},
    'Oberkörper 50°, Knie.',
    'Aufrichten.'),
   seq_of(_TBR_KEYS),
   {'cam': [-3.0, -0.3, 0.90], 'target': [0.0, -0.05, 0.65], 'lens': 32},
   props=G.landmine(tuple(TBR_P), scheibe=TLB_PLATE) + tbr_props())


# ---------- #2646 T-Bar-Rudern mit Doppelgriff ----------
# Gleicher Aufbau und Ablauf wie #2647 (V-Griff unter der Stange, 10-kg-Scheibe Ø 33 cm): mit der 20-kg-Scheibe
# Ø 45 cm stieße der Rand bei 50° Oberkörper schon nach 5 cm Zug an den Bauch.
mv('ex-t-bar-row-with-handle', _TBR,
   ('Langhantel in der Landmine hinter der Figur, 10-kg-Scheibe vorn, V-Griff direkt hinter der Scheibe unter die '
    'Stange gehängt; breitbeinig über der Stange (Fersen 50 cm), Knie 30°, Oberkörper 50° vor; Neutralgriff, Arme '
    'gestreckt (Griff 54 cm).',
    {'O': 'Ziehen: Ellbogen nach hinten oben, Griff im Bogen um die Landmine auf 76 cm, bis die Scheibe an der Brust '
          'anliegt.',
     'O2': 'Kurz halten.',
     'D42': 'Absenken, bis die Arme gestreckt sind.'},
    'Oberkörper 50°, Knie.',
    'Aufrichten.'),
   seq_of(_TBR_KEYS),
   {'cam': [-3.0, -0.3, 0.90], 'target': [0.0, -0.05, 0.65], 'lens': 32},
   props=G.landmine(tuple(TBR_P), scheibe=TLB_PLATE) + tbr_props())


# ---------- #2648 Beidarmiges Kettlebell-Rudern ----------
# Haltung wie #2589 (kr_body), beide Kettlebells 16 kg 25 cm auseinander unter den Schultern am Boden (Bügelmitte 28 cm).
# Oben hängen die Kugeln wie bei #2628 vor und neben den Oberschenkeln (Henkel 24 cm neben der Mitte, 70 % von der Hüfte
# zur Schulter), sonst schneiden sie die Oberschenkel.
def tkr_pose(e):
    e = round(e, 4)
    p = kr_body()
    for sd, sx in (('L', 1), ('R', -1)):
        S, H = joint(p, 'upperarm' + sd), joint(p, 'thigh' + sd)
        b = [sx * 0.125, S[1], KR_FLOOR]
        t = [sx * 0.24, H[1] + 0.70 * (S[1] - H[1]), 0.78]
        g = [b[i] + (t[i] - b[i]) * e for i in range(3)]
        p = CA['arm_exact'](p, sd, g, [sx * 0.45, 0.5 + 0.4 * e, 0.3 + 0.5 * e])
    return kr_bell(kr_bell(p, 'R', 'KR'), 'L', 'KL')


_TKR, _TKR_KEYS = _updown(tkr_pose, 22, 7, 43)
mv('ex-two-arm-kettlebell-row', _TKR,
   ('Zwei Kettlebells 16 kg (gelb) 25 cm auseinander; Fersen 35 cm, Knie 25°, Rücken gerade fast waagerecht; beide '
    'Hände am Henkel, Kettlebells senkrecht unter den Schultern am Boden (Bügelmitte 28 cm).',
    {'O': 'Ziehen: beide Henkel 28 → 78 cm an den Bauch, Ellbogen nach hinten oben; kurz halten.',
     'D47': 'Absenken, bis die Arme gestreckt sind und die Kettlebells den Boden berühren.'},
    'Rücken, Becken.',
    'Aufrichten.'),
   seq_of(_TKR_KEYS),
   {'cam': [-1.8, 1.8, 0.80], 'target': [0.0, -0.20, 0.50], 'lens': 30},
   props=kr_props(('KR', 'KL'), OL['KB_YELLOW']))
# ---------- #2649 Einarmiges Kabelrudern (rechts) ----------
# Ruderzug wie #2620/#2639, aber Rumpf bleibt aufrecht: Einhandgriff rechts im Neutralgriff, Arm gestreckt auf 68 cm,
# rechte Schulter leicht vorgezogen. Zug waagrecht, Ellbogen dicht am Rumpf nach hinten, Griff neben die rechte
# Taille über der Hüfte; Schulter bleibt unten (Schlüsselbein −8 → +10). Linke Hand auf dem linken Oberschenkel.
UCR_GX = 0.12
UCR_END = (-0.17, -0.12)


def _ucr_start():
    p0 = rz_body(0.0)
    p0 = dict(p0, clavR=retract(p0, -8.0)['clavR'])
    S0 = joint(p0, 'upperarmR')
    L = CA['_arm_len']('R') - 1e-4
    return [-UCR_GX, S0[1] - math.sqrt(L * L - (S0[2] - CR_Z) ** 2 - (abs(S0[0]) - UCR_GX) ** 2), CR_Z], S0


def ucr_pose(e):
    from lib import fk
    e = round(e, 4)
    p = rz_body(0.0)
    p = dict(p, clavR=retract(p, -8.0 * (1 - e) + 10.0 * e)['clavR'])
    a, _ = _ucr_start()
    b = [UCR_END[0], UCR_END[1], CR_Z]
    t = [a[i] + (b[i] - a[i]) * e for i in range(3)]
    p = CA['arm_exact'](p, 'R', t, [-0.25, 1.0, -0.3])
    h, k = fk(p, ROOT0)['thighL']
    m = [h[i] + 0.6 * (k[i] - h[i]) for i in range(3)]
    return CA['arm_exact'](p, 'L', [m[0] + 0.01, m[1], m[2] + 0.08], [0.6, 0.3, 0.2])


def ucr_props():
    from ablauf_carry import _grip
    return rz_props(None, 'handR', _grip(ucr_pose(0.0), 'R')) + [{'t': 'handle', 'hand': 'R', 'len': 0.13}]


_UCR, _UCR_KEYS = _updown(ucr_pose, 22, 7, 43)
mv('ex-unilateral-cable-row', _UCR,
   ('Ruderzug sitzend mit Einhandgriff; Fußballen an den Platten, Knie 20°; Rumpf aufrecht, rechte Schulter leicht '
    'vorgezogen; rechte Hand im Neutralgriff, Arm gestreckt, Griff 68 cm hoch; linke Hand auf dem linken Oberschenkel.',
    {'O': 'Ziehen: rechter Ellbogen dicht am Rumpf nach hinten, Griff waagrecht neben die rechte Taille über der Hüfte.',
     'O2': 'Halten, Schulter unten.',
     'D38': 'Zurück: Arm strecken, Schulter leicht vor.'},
    'Rumpf aufrecht, dreht höchstens 10°.',
    'Rumpf dreht weit auf.'),
   seq_of(_UCR_KEYS),
   {'cam': [-2.8, 0.7, 1.15], 'target': [0.0, -0.30, 0.70], 'lens': 32},
   props=ucr_props())
# ---------- #2650 Hochzug (Aufrechtes Rudern) ----------
# Stand (Fersen 25 cm, Knie 5°), Obergriff Handmitten 25 cm. Gestreckte Arme halten die Stange 84 cm hoch (nicht 75); sie
# gleitet senkrecht 3 cm vor dem Brustbein bis 125 cm, die Ellbogen führen seitlich nach oben außen.
UPR_GX = 0.125
UPR_TOP = 1.25


def upr_body():
    return OL['lb_body'](5.0, 2.0, 0.0, x=0.125, out=5.0)


def _upr_line():
    p = upr_body()
    H, S, u, n = trunk_axes(p)
    a = (UPR_TOP - H[2]) / u[2]
    y = H[1] + a * u[1] + (BR_BELLY - 0.01) * n[1]
    SR = joint(p, 'upperarmR')
    L = CA['_arm_len']('R') - 1e-4
    z0 = SR[2] - math.sqrt(L * L - (y - SR[1]) ** 2 - (UPR_GX - abs(SR[0])) ** 2)
    return y, z0


UPR_Y, UPR_Z0 = _upr_line()


def upr_pose(e):
    e = round(e, 4)
    p = upr_body()
    bar = [0.0, UPR_Y, UPR_Z0 + (UPR_TOP - UPR_Z0) * e]
    return OL['lb_set'](p, bar, UPR_GX, pole=lambda sx: [sx * 1.0, 0.25 - 0.15 * e, 0.3 + 0.9 * e])


_UPR, _UPR_KEYS = _updown(upr_pose, 24, 7, 41)
mv('ex-uprightrow', _UPR,
   ('Stand, Fersen 25 cm; Langhantel 30 kg im Obergriff, Handmitten 25 cm; Arme gestreckt, Stange vor den '
    'Oberschenkeln (84 cm).',
    {'O': 'Hochziehen: Ellbogen seitlich nach oben außen bis knapp unter Schulterhöhe (141 cm), Stange senkrecht dicht am Körper unter das Brustbein (125 cm).',
     'O2': 'Oben kurz halten.',
     'D39': 'Kontrolliert absenken, bis die Arme gestreckt sind.'},
    'Rumpf, Kopf.',
    'Ellbogen über Schulterhöhe; Schwung aus den Knien.'),
   seq_of(_UPR_KEYS),
   {'cam': [-1.6, -2.8, 1.30], 'target': [0.0, 0.0, 1.05], 'lens': 32},
   props=G.langhantel('BB', scheibe=(0.1675, 0.03, '#24272F')))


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
