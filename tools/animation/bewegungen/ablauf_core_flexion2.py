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


# ---------- #2447 Beine anziehen in Rückenlage ----------
# Rückenlage flach (roll_legs), Hände flach neben dem Gesäß; aus gestreckten Beinen knapp über dem Boden (Hüfte 5°)
# ziehen die Knie über den Bauch (Hüfte 110°, Knie 120°), das Becken bleibt liegen.
def arms_side(p):
    """Arme gestreckt neben dem Körper, Hände flach neben dem Gesäß."""
    from ablauf_carry import arm_exact
    h = joint(p, 'thighR')
    for sd, sx in (('L', 1), ('R', -1)):
        p = arm_exact(p, sd, [sx * 0.24, h[1] - 0.11, 0.03], [sx * 1.0, 0.0, 0.4])
    return p


def lp_pose(base, e):
    e = round(e, 4)
    p = roll_legs(base, 0.0, world=3.0 + 107.0 * e, knee=120.0 * e, foot=-60.0 + 20.0 * e)
    return arms_side(p)


def lp_poses():
    base = cf_base()
    keys = [(f, 'A' if f == 0 else 'U%d' % f, lp_pose(base, 0.5 - 0.5 * math.cos(math.pi * f / 24))) for f in (0, 6, 12, 18)]
    keys += [(24, 'O', lp_pose(base, 1.0)), (29, 'O2', lp_pose(base, 1.0))]
    keys += [(f, 'D%d' % f, lp_pose(base, 0.5 + 0.5 * math.cos(math.pi * (f - 29) / 33))) for f in (37, 45, 53)]
    return timed(keys, 62), base


(_LP, _LP_KEYS), _LP_B = lp_poses()
mv('ex-leg-pull-in', _LP,
   ('Rückenlage, Arme gestreckt neben dem Körper, Hände flach; Beine gestreckt, Fersen knapp über dem Boden.',
    {'U12': 'Knie beugen und ziehen zur Brust.',
     'O': 'Oben: Hüfte 110°, Knie 120°, Knie über dem Bauch; kurz halten.',
     'D45': 'Strecken, die Fersen bleiben knapp über dem Boden.'},
    'Rücken am Boden, Hände.',
    'Fersen nicht ablegen; kein Hohlkreuz.'),
   seq_of(_LP_KEYS),
   {'cam': [-2.4, -1.8, 1.10], 'target': [0.0, -0.50, 0.25], 'lens': 36},
   props=[mat(_LP_B)], ground='floor',
   soll={'A': {'knieR': (1, 3)}, 'O': {'huefteR': (110, 3), 'knieR': (120, 3)}})


# ---------- #2448 Beinheben in Rückenlage ----------
# Rückenlage, Arme neben dem Körper; gestreckte Beine heben von knapp über dem Boden bis senkrecht, am Ende kippt das
# Becken leicht nach hinten (roll_legs mit 1,5 cm Hub des Hüftgelenks).
def lr_pose(base, e):
    e = round(e, 4)
    lift = 0.015 * max(0.0, (e - 0.7) / 0.3)
    return arms_side(roll_legs(base, lift, world=3.0 + 87.0 * e, foot=-60.0))


def lr_poses():
    base = cf_base()
    keys = [(f, 'A' if f == 0 else 'U%d' % f, lr_pose(base, 0.5 - 0.5 * math.cos(math.pi * f / 38)))
            for f in (0, 8, 16, 24, 31)]
    keys += [(38, 'O', lr_pose(base, 1.0)), (43, 'O2', lr_pose(base, 1.0))]
    keys += [(f, 'D%d' % f, lr_pose(base, 0.5 + 0.5 * math.cos(math.pi * (f - 43) / 53))) for f in (53, 64, 75, 86)]
    return timed(keys, 96), base


(_LR, _LR_KEYS), _LR_B = lr_poses()
mv('ex-leg-raise', _LR,
   ('Rückenlage, Kopf liegt, Arme gestreckt neben dem Körper, Handflächen unten; Beine gestreckt und geschlossen, '
    'Fersen knapp über dem Boden.',
    {'U16': 'Die gestreckten Beine heben im Viertelkreis um die Hüfte.',
     'O': 'Oben: Beine senkrecht über der Hüfte, das Becken kippt leicht nach hinten; kurz halten.',
     'D64': 'Langsam senken bis knapp über den Boden.'},
    'Lendenwirbelsäule am Boden, Arme, Kopf.',
    'Fersen nicht ablegen; Knie nicht beugen.'),
   seq_of(_LR_KEYS),
   {'cam': [-2.6, -1.2, 1.10], 'target': [0.0, -0.45, 0.40], 'lens': 34},
   props=[mat(_LR_B)], ground='floor',
   soll={'A': {'knieR': (1, 3)}, 'O': {'knieR': (1, 3)}})


# ---------- #2449 Beinheben auf der Flachbank ----------
# Wie #2431 (fb_pose): Rückenlage auf der Flachbank, Gesäß am Fußende; die Hände fassen das Polster seitlich neben dem
# Kopf, Ellbogen gebeugt nach oben. Gestreckte Beine heben von waagrecht bis 45° (Weltrichtung).
def lb2_pose(base, w):
    from ablauf_carry import arm_exact
    p = roll_legs(base, 0.0, world=w, foot=-70.0)
    for sd, sx in (('L', 1), ('R', -1)):
        S = joint(p, 'upperarm' + sd)
        p = arm_exact(p, sd, [sx * 0.155, S[1] + 0.20, -0.03], [sx * 0.6, -0.2, 1.0])
    p['dz'] += FB_TOP
    return p


def lb2_poses():
    base = cf_base()

    def at(e):
        return lb2_pose(base, round(45.0 * e, 3))
    keys = [(f, 'A' if f == 0 else 'U%d' % f, at(0.5 - 0.5 * math.cos(math.pi * f / 34))) for f in (0, 7, 14, 21, 28)]
    keys += [(34, 'O', at(1.0)), (58, 'O2', at(1.0))]
    keys += [(f, 'D%d' % f, at(0.5 + 0.5 * math.cos(math.pi * (f - 58) / 38))) for f in (66, 74, 82, 90)]
    return timed(keys, 96), fb_end(base)


(_LB2, _LB2_KEYS), _LB2_END = lb2_poses()
mv('ex-leg-raises-lying', _LB2,
   ('Rückenlage längs auf der Flachbank (Polster 44 cm), Gesäß am Polsterende; Beine gestreckt waagrecht in der Luft; '
    'die Hände fassen das Polster seitlich neben dem Kopf, Ellbogen gebeugt nach oben.',
    {'U14': 'Die gestreckten Beine heben um die Hüfte.',
     'O': 'Oben: Hüfte 45°; 1 s halten.',
     'D74': 'Langsam senken bis waagrecht, nicht darunter.'},
    'Oberkörper auf der Bank, Hände.',
    'Beine nicht unter die Waagrechte; Knie nicht beugen.'),
   seq_of(_LB2_KEYS),
   {'cam': [-2.6, -1.4, 1.30], 'target': [0.0, -0.40, 0.70], 'lens': 34},
   props=G.flachbank(0.0, _LB2_END + 0.61, oben=FB_TOP), ground='none',
   soll={'A': {'knieR': (1, 3)}, 'O': {'huefteR': (45, 3), 'knieR': (1, 3)}})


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


# ---------- #2450 Beinheben an der Klimmzugstange ----------
_HL2, _HL2_KEYS = _updown(lambda e: hang_legs(hang_base(HK_GRIP), 90.0 * round(e, 4), 0.0, 0.0, foot=30.0), 34, 5, 43)
mv('ex-leg-raises-pull-up-bar', _HL2,
   ('Hang im Obergriff an der Klimmzugstange (225 cm), Hände 55 cm auseinander, Arme gestreckt; Beine gestreckt, '
    'Füße frei über dem Boden.',
    {'U14': 'Die gestreckten Beine heben im Viertelkreis nach vorn.',
     'O': 'Oben: Hüfte 90°, Füße auf Hüfthöhe; kurz halten.',
     'D57': 'Langsam senken.'},
    'Arme, Becken, kein Pendeln.',
    'Kein Pendeln.'),
   seq_of(_HL2_KEYS),
   {'cam': [-2.9, -2.0, 1.50], 'target': [0.0, -0.20, 1.35], 'lens': 32},
   props=G.klimmzugstange(0.0), ground='none',
   soll={'A': {'ellbogenR': (3, 3), 'knieR': (0, 3)}, 'O': {'huefteR': (90, 3), 'knieR': (0, 3)}})


# ---------- #2451 Beinheben im Captain's Chair, Becken rollt ein ----------
_SL, _SL_KEYS = _updown(lambda e: hang_legs(cc_pose(0.0), 110.0 * round(e, 4), 0.0, 15.0 * round(e, 4), foot=30.0),
                        19, 24, 43)
mv('ex-leg-raises-standing', _SL,
   ("Captain's Chair: Unterarme auf den Polstern (Ellbogen 90°), Hände an den Griffen, Rücken am Polster; Beine "
    'hängen gestreckt.',
    {'U8': 'Die gestreckten Beine heben zügig.',
     'O': 'Oben: Hüfte 110°, das Becken rollt vom Polster ein, Beine über der Waagrechten; 1 s halten.',
     'D61': 'Langsam senken.'},
    'Oberkörper, Unterarme.',
    'Beine nicht fallen lassen.'),
   seq_of(_SL_KEYS),
   {'cam': [-2.2, -2.6, 1.40], 'target': [0.0, -0.20, 1.05], 'lens': 36},
   props=cc_props(_SL['A']), ground='none',
   soll={'A': {'ellbogenR': (90, 3)}, 'O': {'huefteR': (110, 3), 'knieR': (0, 3)}})


# ---------- #2452 Beinkreisen in Rückenlage ----------
# Rückenlage flach, Arme gestreckt 45° seitlich am Boden. Die geschlossenen gestreckten Beine zeigen auf einen Punkt,
# der auf einem waagrechten Kreis (Ø 40 cm) über der Hüfte läuft: rechts, kopfwärts, links, fußwärts.
LW_R = 0.20


def arms_spread(p, deg=45.0):
    a = math.radians(deg)
    for sd, sx in (('L', 1), ('R', -1)):
        d = [sx * math.sin(a), -math.cos(a), -0.03]
        for b in ('upperarm', 'forearm', 'hand'):
            p[b + sd] = dir_to(b + sd, d)
    return p


def lw_pose(base, phi):
    from ablauf_lib import leg_dir
    p = cf_curl(base, 0.0, 0.0)
    h = [(joint(p, 'thighL')[i] + joint(p, 'thighR')[i]) / 2 for i in range(3)]
    a = math.radians(phi)
    c = [h[0] - LW_R * math.cos(a), h[1] + LW_R * math.sin(a), h[2] + 0.85]
    for sd, sx in (('L', 1), ('R', -1)):
        hs = joint(p, 'thigh' + sd)
        d = [c[0] + sx * 0.05 - hs[0], c[1] - hs[1], c[2] - hs[2]]
        p = leg_dir(p, sd, d, foot=[d[0], d[1] - 0.25, d[2]])
    return arms_spread(p)


def lw_poses():
    base = cf_base()
    keys = [(4 * i, 'A' if i == 0 else 'K%d' % (4 * i), lw_pose(base, 30.0 * i)) for i in range(12)]
    return timed(keys, 48), base


(_LW, _LW_KEYS), _LW_B = lw_poses()
mv('ex-leg-wheel', _LW,
   ('Rückenlage, Beine gestreckt senkrecht und geschlossen; Arme gestreckt 45° seitlich am Boden.',
    {'A': 'Die Füße beginnen rechts auf dem Kreis.',
     'K12': 'Kopfwärts.', 'K24': 'Links.', 'K36': 'Fußwärts; ein Kreis Ø 40 cm in 2 s.'},
    'Lendenwirbelsäule am Boden, Becken, Beine geschlossen.',
    'Das Becken kippt nicht mit.'),
   seq_of(_LW_KEYS),
   {'cam': [-2.4, -1.8, 1.40], 'target': [0.0, -0.40, 0.45], 'lens': 34},
   props=[mat(_LW_B)], ground='floor',
   soll={'A': {'knieR': (0, 3)}})


# ---------- #2453 Schwebender Crunch ----------
# Crunch wie #2419 (cr_curl_poses: Brustwirbelsäule 35°), Fingerspitzen am Hinterkopf (behind_head); oben 1 s schweben.
_LC_B = cf_base()
_LC, _LC_KEYS = cr_curl_poses(_LC_B, thor=35.0, head=10.0, arms=behind_head, up=29, hold=24, down=43)
mv('ex-levitation-crunch', _LC,
   ('Rückenlage, Knie 90°, Füße flach; Hände hinter dem Kopf, Fingerspitzen am Hinterkopf (nicht verschränkt).',
    {'U10': 'Die Brust rollt ein, Kopf und Schultern lösen sich vom Boden.',
     'O': 'Oben: Brustwirbelsäule 35°; 1 s unbewegt schweben.',
     'D73': 'Langsam ablegen.'},
    'Becken, Beine, Füße.',
    'Kein Schwung; das Becken rollt nicht mit.'),
   seq_of(_LC_KEYS),
   {'cam': [-2.4, -1.6, 1.20], 'target': [0.0, -0.35, 0.25], 'lens': 36},
   props=[mat(_LC_B)], ground='floor',
   soll={'A': {'knieR': (90, 3)}, 'O': {'knieR': (90, 3)}})


# ---------- #2454 Beinheben, Hände unter dem Gesäß ----------
def arms_under(p):
    """Arme gestreckt am Körper, Hände flach unter dem Gesäß."""
    from ablauf_carry import arm_exact
    h = joint(p, 'thighR')
    for sd, sx in (('L', 1), ('R', -1)):
        p = arm_exact(p, sd, [sx * 0.10, h[1] - 0.08, 0.03], [sx * 1.0, 0.0, 0.3])
    return p


def ll_pose(base, e):
    e = round(e, 4)
    return arms_under(roll_legs(base, 0.0, world=3.0 + 87.0 * e, knee=10.0, foot=-60.0))


_LL_B = cf_base()
_LL, _LL_KEYS = _updown(lambda e: ll_pose(_LL_B, e), 34, 5, 47)
mv('ex-lying-legraise', _LL,
   ('Rückenlage, Hände flach unter dem Gesäß; Beine gestreckt (Knie 10°), Fersen knapp über dem Boden.',
    {'U14': 'Die Beine heben im Viertelkreis.',
     'O': 'Oben: Beine senkrecht über der Hüfte; kurz halten.',
     'D57': 'Langsam senken, die Fersen schlagen nicht auf.'},
    'Rücken am Boden, Hände unter dem Gesäß.',
    'Kein Hohlkreuz.'),
   seq_of(_LL_KEYS),
   {'cam': [-2.6, -1.2, 1.10], 'target': [0.0, -0.45, 0.40], 'lens': 34},
   props=[mat(_LL_B)], ground='floor',
   soll={'A': {'knieR': (10, 3)}, 'O': {'knieR': (10, 3)}})


# ---------- #2455 Klappmesser mit Medizinball ----------
# Wie #2439 (jk_pose), die gestreckten Arme halten den Medizinball (Ø 30 cm) zwischen den Händen: über dem Kopf →
# senkrecht → oben parallel zu den Beinen über den Schienbeinen.
MBB_R = 0.15


MBB_TOP = 25.0                         # Arme oben MBB_TOP° über der Waagrechten: Ball über den Schienbeinen


def _arms_ball(p, d):
    """Gestreckte Arme in Richtung d, die Hände leicht zueinander (Ball Ø 30 cm dazwischen)."""
    for sd, sx in (('L', 1), ('R', -1)):
        v = [-sx * 0.035, d[1], d[2]]
        for b in ('upperarm', 'forearm', 'hand'):
            p[b + sd] = dir_to(b + sd, v)
    return p


def mbb_pose(base, e):
    from lib import fk
    e = round(e, 4)
    p = jk_pose(base, e, 'over')
    if e >= 0.8:
        a = math.radians(MBB_TOP)
        p = _arms_ball(p, [0.0, -math.cos(a), math.sin(a)])
    elif e >= 0.2:
        p = _arms_ball(p, [0.0, -0.25, 1.0])
    else:
        p = _arms_ball(p, [0.0, 1.0, 0.16])
    f = fk(p, ROOT0)
    c = [(f['handL'][0][i] + f['handR'][0][i] + f['handL'][1][i] + f['handR'][1][i]) / 4 for i in range(3)]
    p.update(BALLx=0.0, BALLy=c[1], BALLz=c[2])
    return p


_MBB_B = cf_base()
_MBB, _MBB_KEYS = timed([(0, 'A', mbb_pose(_MBB_B, 0.0)), (6, 'U6', mbb_pose(_MBB_B, 0.1)),
                         (14, 'U14', mbb_pose(_MBB_B, 0.5)), (29, 'O', mbb_pose(_MBB_B, 1.0)),
                         (36, 'O2', mbb_pose(_MBB_B, 1.0)), (49, 'D49', mbb_pose(_MBB_B, 0.5)),
                         (63, 'D63', mbb_pose(_MBB_B, 0.1))], 72)
mv('ex-medicine-ball-booklet-crunch', _MBB,
   ('Rückenlage, Beine gestreckt; Medizinball 4 kg mit gestreckten Armen über dem Kopf knapp über dem Boden.',
    {'U14': 'Arme mit dem Ball schwingen gestreckt nach vorn, Rumpf und Beine heben zugleich.',
     'O': 'Oben: Rumpf und Beine je 55°, nur das Gesäß liegt auf; der Ball ist über den Schienbeinen.',
     'D49': 'Langsam öffnen.'},
    'Arme gestreckt, Knie gestreckt.',
    'Der Ball fällt nicht.'),
   seq_of(_MBB_KEYS),
   {'cam': [-2.6, -1.5, 1.10], 'target': [0.0, -0.40, 0.30], 'lens': 36},
   props=[mat(_MBB_B), {'t': 'ball', 'r': MBB_R, 'pt': 'BALL', 'color': '#3A3F4A'}], ground='floor',
   soll={'A': {'knieR': (0, 3)}, 'O': {'huefteR': (110, 4), 'knieR': (0, 3)}})


# ---------- #2456 Crunch auf der Negativbank, Arme gekreuzt ----------
# Negativbank −15° (ng_base, Beine an den Rollen). Brust rollt 40° ein, der Rumpf richtet sich um die Hüftgelenke auf,
# bis die Linie Hüfte–Schulter 45° gegen das Polster steht; Arme vor der Brust gekreuzt (bf_arms 0). Ohne Pause.
def nc_pose(base, theta, thor):
    from ablauf_chest_fly import lean_for
    from ablauf_lib import body, turn
    ln = lean_for(-90.0 - 15.0 + theta)
    p = body((0.0, 0.0, 1.0), ln, head=ln)
    hb, h = joint(base, 'thighR'), joint(p, 'thighR')
    for i, k in enumerate(('dx', 'dy', 'dz')):
        p[k] += hb[i] - h[i]
    for b in ('thigh', 'shin', 'foot'):
        for sd in 'LR':
            p[b + sd] = base[b + sd]
    p = turn(p, UPPER, thor, 'x') if thor else p
    return bf_arms(p, 0.0)


def nc_poses():
    b, pv, ro = ng_base()
    top = round(_bis(lambda t: is_line(nc_pose(b, t, 40.0)) - 30.0, 0.0, 90.0), 3)

    def at(e):
        e = round(e, 4)
        return nc_pose(b, top * e, 40.0 * min(1.0, 2.0 * e))
    keys = [(f, 'A' if f == 0 else 'U%d' % f, at(0.5 - 0.5 * math.cos(math.pi * f / 29))) for f in (0, 6, 12, 18, 24)]
    keys.append((29, 'O', at(1.0)))
    keys += [(f, 'D%d' % f, at(0.5 + 0.5 * math.cos(math.pi * (f - 29) / 43))) for f in (38, 47, 56, 65)]
    return timed(keys, 72), pv, ro


(_NC, _NC_KEYS), _NC_PV, _NC_RO = nc_poses()
mv('ex-negative-crunches', _NC,
   ('Rückenlage auf der Negativbank (−15°, Kopf tiefer), Beine an den Rollen; Arme vor der Brust gekreuzt.',
    {'U12': 'Die Brust rollt ein, dann hebt der Rumpf vom Polster.',
     'O': 'Oben: Brustwirbelsäule 40°, Rumpf 45° gegen das Polster; ohne Pause zurück.',
     'D47': 'Langsam ab, bis die Schulterblätter das Polster berühren.'},
    'Kopf in Verlängerung, Beine.',
    'Keine Pause oben oder unten.'),
   seq_of(_NC_KEYS),
   {'cam': [-2.7, -0.4, 1.30], 'target': [0.0, 0.15, 0.70], 'lens': 36},
   props=G.hantelbank(-15, 0.0, _NC_PV, rollen=_NC_RO))


# ---------- #2457 Einarmiger Medizinball-Slam ----------
# Schrittstellung: linkes Sprunggelenk 20 cm vor, rechtes 20 cm hinter dem Becken, je 17,5 cm seitlich (Fersen 35 cm),
# Zehen 10° außen, Knie im Mittel 15°. Slam Ball 4 kg (Ø 25 cm) in der rechten Hand; die Ballmitte liegt in Richtung
# der Handfläche 14,5 cm vor der Griffmitte. Rechter Arm gestreckt über den Kopf hinter den Kopf (Griff 200 cm, Fersen
# 3 cm hoch), dann schlägt er gestreckt nach vorn unten; der Ball verlässt die Hand bei 120 cm und trifft 30 cm vor
# der linken Fußspitze auf (prallt nicht). Aufnehmen in tiefer Kniebeuge, Rumpf 35° nach links gedreht.
OS1_R = 0.125
OS1_FOOT = 0.175
OS1_HIT = (OS1_FOOT, -0.20 - 0.18 - 0.30 - OS1_R, OS1_R)
OS1_TRUNK = ['spine'] + UPPER


def os1_stance(hz, lean, thor=0.0, rot=0.0, heel=0.0):
    from ablauf_gang import gs_pose
    from ablauf_lib import turn
    legs = {sd: ('g', y, heel, 0.0, 0.0, OS1_FOOT, 10.0) for sd, y in (('L', -0.20), ('R', 0.20))}
    p = gs_pose(0.0, hz, lean, legs, head=lean * 0.5)
    if thor:
        p = turn(p, UPPER, thor, 'x')
    if rot:
        p = turn(p, OS1_TRUNK, rot, 'z')
    return p


def os1_k(knee, lean, **kw):
    """Beckenhöhe so, dass die Knie im Mittel knee Grad gebeugt sind."""
    import messung

    def m(z):
        a = messung.winkel(os1_stance(z, lean, **kw), ROOT0)[0]
        return (a['knieR'] + a['knieL']) / 2 - knee
    return os1_stance(_bis(m, 0.50, 1.04), lean, **kw)


def os1_hand(p, t, n, free=False):
    """Rechte Griffmitte bei t, Ball in Richtung n an der Handfläche; linker Arm hängt locker vor dem Körper."""
    from ablauf_carry import arm_exact
    p = arm_exact(dict(p), 'R', t, [-0.6, 0.3, -0.6])
    sl = joint(p, 'upperarmL')
    p = arm_exact(p, 'L', [sl[0] + 0.04, sl[1] - 0.20, sl[2] - 0.50], [1.0, 0.3, -0.5])
    if free:
        return p
    k = math.sqrt(sum(v * v for v in n))
    return dict(p, **{'BALL' + a: t[i] + n[i] / k * (OS1_R + 0.02) for i, a in enumerate('xyz')})


def os1_dir(a):
    """Richtung im Sagittalschnitt: a Grad vor der Senkrechten (0 oben, 90 vorn, 180 unten, negativ hinten oben)."""
    r = math.radians(a)
    return [0.0, -math.sin(r), math.cos(r)]


def os1_straight(p, a, ball=True):
    """Rechter Arm gestreckt a Grad vor der Senkrechten; der Ball liegt in Schlagrichtung vor der Handfläche."""
    from ablauf_carry import _arm_len
    S = joint(p, 'upperarmR')
    L = _arm_len('R') - 1e-4
    return os1_hand(p, [S[i] + L * os1_dir(a)[i] for i in range(3)], os1_dir(a + 90.0), free=not ball)


def _os1_lerp(a, b, t):
    o = {}
    for k in set(a) | set(b):
        x, y = a.get(k, 0.0), b.get(k, 0.0)
        if isinstance(x, (list, tuple)) or isinstance(y, (list, tuple)):
            x = (list(x) if isinstance(x, (list, tuple)) else [x]) + [0.0, 0.0]
            y = (list(y) if isinstance(y, (list, tuple)) else [y]) + [0.0, 0.0]
            o[k] = [x[i] + (y[i] - x[i]) * t for i in range(3)]
        else:
            o[k] = x + (y - x) * t
    return o


def os1_poses():
    hit = dict(zip(('BALLx', 'BALLy', 'BALLz'), OS1_HIT))
    S = os1_hand(os1_k(15.0, 0.0), [-0.20, -0.10, 0.86], [0.0, -1.0, 0.2])
    SU = os1_straight(os1_k(8.0, -3.0, heel=0.015), 70.0)
    U = os1_straight(os1_k(3.0, -8.0, heel=0.03), -20.0)
    W = os1_straight(os1_k(8.0, 10.0, heel=0.01), 25.0)
    R = os1_straight(os1_k(15.0, 30.0, thor=20.0), 95.0)
    D = dict(os1_straight(os1_k(20.0, 34.0, thor=40.0), 150.0, ball=False), **hit)
    gp = [OS1_HIT[0] - 0.145, OS1_HIT[1] + 0.02, OS1_HIT[2] + 0.02]
    P = os1_hand(os1_k(110.0, 60.0, thor=20.0, rot=35.0), gp, [1.0, -0.14, -0.14])
    PS = os1_hand(os1_k(55.0, 30.0, thor=10.0, rot=15.0), [-0.12, -0.45, 0.55], [0.6, -0.6, 0.1])
    rel = (R['BALLx'], R['BALLy'], R['BALLz'])
    fl = []
    for f in (25, 26):
        u = (f - 24) / 3.0
        q = _os1_lerp(R, {k: v for k, v in D.items() if not k.startswith('BALL')}, (f - 24) / 3.0)
        q.update({'BALL' + a: rel[i] + (OS1_HIT[i] - rel[i]) * u for i, a in enumerate('xyz')})
        fl.append((f, 'F%d' % f, q))
    keys = [(0, 'A', S), (8, 'SU', SU), (17, 'U', U), (21, 'W', W), (24, 'R', R)] + fl + \
        [(27, 'D', D), (31, 'D2', D), (42, 'P', P), (50, 'PS', PS)]
    return timed(keys, 58)


_OS1, _OS1_KEYS = os1_poses()
mv('ex-one-arm-medicine-ball-slam', _OS1,
   ('Schrittstellung: linker Fuß 40 cm vor dem rechten, Fersen 35 cm seitlich, Knie 15°; Slam Ball 4 kg (Ø 25 cm) in '
    'der rechten Hand vor der rechten Hüfte.',
    {'U': 'Ausholen: rechter Arm gestreckt über den Kopf, Hand 200 cm hinter dem Kopf; Körper gestreckt, Fersen 3 cm hoch.',
     'R': 'Schlag: Rumpf beugt explosiv, der Arm zieht gestreckt nach vorn unten; der Ball verlässt die Hand bei 120 cm.',
     'D': 'Der Ball trifft 30 cm vor dem linken Fuß auf und bleibt liegen; Wirbelsäule 40°, Hüfte 50°.',
     'P': 'In die Knie, Rumpf nach links gedreht: rechte Hand nimmt den Ball auf.',
     'PS': 'Aufrichten mit dem Ball zurück in die Ausgangsposition.'},
    'Füße.',
    'Ball springt nicht hoch zurück.'),
   seq_of(_OS1_KEYS),
   {'cam': [-2.4, -2.2, 1.10], 'target': [0.0, -0.30, 0.95], 'lens': 30},
   props=[{'t': 'ball', 'r': OS1_R, 'pt': 'BALL', 'color': '#2A2D33'}],
   soll={'A': {'knieR': (18, 4), 'knieL': (12, 4)}, 'R': {'griffR': (None, None, 121)}})


# ---------- #2458 Otis-Up ----------
# Rückenlage, Knie 90°, Füße unter der Rolle. Hantelscheibe 10 kg (Ø 33 cm) senkrecht auf der Brust (Fläche quer zur
# Wirbelsäule), Hände an 3 und 9 Uhr. Der Rumpf richtet sich von 20° (Linie Hüfte–Schulter) bis 75° auf (Brust 10°
# eingerollt); zugleich drücken die Arme die Scheibe bis senkrecht über die Schultern. Pose-Punkte PL0/PL1 (Dicke).
OT_R = 0.165
OT_THOR = 10.0


def ot_pose(base, line, u):
    """line: Linie Hüfte–Schulter in Grad; u: Armweg 0 (Scheibe auf der Brust) … 1 (Arme senkrecht)."""
    from ablauf_carry import _arm_len, arm_exact
    th = _bis(lambda t: bf_line(cf_curl(base, t, OT_THOR))[0] - line, -20.0, 110.0)
    p = cf_curl(base, th, OT_THOR)
    S = [(joint(p, 'upperarmL')[i] + joint(p, 'upperarmR')[i]) / 2 for i in range(3)]
    a = math.radians(line)
    sp, nf = [0.0, math.cos(a), math.sin(a)], [0.0, -math.sin(a), math.cos(a)]
    c0 = [S[i] - 0.12 * sp[i] + (0.10 + OT_R) * nf[i] for i in range(3)]
    gx = OT_R + 0.01
    zt = []
    for sd in 'LR':                    # Ziel knapp außer Reichweite beider Arme: beide gestreckt
        Ss = joint(p, 'upperarm' + sd)
        dx, dy = gx - abs(Ss[0]), S[1] - Ss[1]
        zt.append(Ss[2] + math.sqrt(_arm_len(sd) ** 2 - dx * dx - dy * dy) + 0.002)
    c1 = [0.0, S[1], max(zt)]
    w = 0.5 - 0.5 * math.cos(math.pi * u)
    c = [c0[i] + (c1[i] - c0[i]) * w for i in range(3)]
    n = [sp[i] * (1 - w) + (0.0, 1.0, 0.0)[i] * w for i in range(3)]
    k = math.sqrt(sum(v * v for v in n))
    n = [v / k for v in n]
    for sd, sx in (('L', 1), ('R', -1)):
        p = arm_exact(p, sd, [sx * gx, c[1], c[2]], [sx * 1.0, 0.0, -0.4])
    q = dict(p)
    for kk, sg in (('0', -1), ('1', 1)):
        q.update({'PL' + kk + ax: c[i] + sg * 0.0125 * n[i] for i, ax in enumerate('xyz')})
    return q


def ot_poses():
    base = cf_base()

    def at(e):
        e = round(e, 4)
        return ot_pose(base, 20.0 + 55.0 * e, e)
    keys = [(f, 'A' if f == 0 else 'U%d' % f, at(0.5 - 0.5 * math.cos(math.pi * f / 29))) for f in (0, 6, 12, 18, 24)]
    keys += [(29, 'O', at(1.0)), (36, 'O2', at(1.0))]
    keys += [(f, 'D%d' % f, at(0.5 + 0.5 * math.cos(math.pi * (f - 36) / 50))) for f in (46, 56, 66, 76)]
    return timed(keys, 86), base


(_OT, _OT_KEYS), _OT_B = ot_poses()
mv('ex-otis-up', _OT,
   ('Rückenlage auf der Matte, Knie 90°, Füße unter einer festen Rolle; Hantelscheibe 10 kg senkrecht auf der Brust, '
    'Hände an 3 und 9 Uhr; Rumpf 20° angehoben.',
    {'U12': 'Aufsitzen, zugleich strecken die Arme die Scheibe nach oben.',
     'O': 'Oben: Rumpf 75°, Arme senkrecht über den Schultern, Scheibe über dem Kopf.',
     'D56': 'Scheibe zurück zur Brust, Rumpf sinkt bis 20°; die Schulterblätter berühren den Boden nicht.'},
    'Füße, Gesäß.',
    'Ganz ablegen zwischen den Wiederholungen.'),
   seq_of(_OT_KEYS),
   {'cam': [-2.4, -2.2, 1.10], 'target': [0.0, 0.0, 0.50], 'lens': 35},
   props=[mat(_OT_B), {'t': 'line', 'from': 'p:PL0', 'to': 'p:PL1', 'r': OT_R, 'color': '#24272F'}] + foot_roll(_OT_B),
   ground='floor', soll={'O': {'ellbogenR': (2, 3)}})


# ---------- #2459 Sit-up mit Drücken ----------
# Negativbank −15° wie #2456 (ng_base, Beine an den Rollen); Langhantel 20 kg ohne Scheiben quer auf der Brust, Hände
# 55 cm auseinander. Der Rumpf rollt bis senkrecht auf (Linie Hüfte–Schulter 90° gegen den Boden, Brust 15° eingerollt),
# zugleich drücken die Arme die Stange senkrecht über die Schultern. Pose-Punkt BB = Stangenmitte.
PS_GX = 0.275
PS_THOR = 15.0


def ps_pose(base, line, u):
    from ablauf_carry import _arm_len, arm_exact
    th = _bis(lambda t: is_line(nc_pose(base, t, PS_THOR)) - line, 0.0, 120.0) if line > -14.99 else 0.0
    p = nc_pose(base, th, PS_THOR * min(1.0, 3.0 * u))
    S = [(joint(p, 'upperarmL')[i] + joint(p, 'upperarmR')[i]) / 2 for i in range(3)]
    H = [(joint(p, 'thighL')[i] + joint(p, 'thighR')[i]) / 2 for i in range(3)]
    sp = [S[i] - H[i] for i in range(3)]
    k = math.sqrt(sum(v * v for v in sp))
    sp = [v / k for v in sp]
    nf = [0.0, -sp[2], sp[1]] if sp[1] > 0 else [0.0, sp[2], -sp[1]]
    if nf[2] < 0:
        nf = [-v for v in nf]
    b0 = [S[i] - 0.12 * sp[i] + 0.11 * nf[i] for i in range(3)]
    zt = []
    for sd in 'LR':
        Ss = joint(p, 'upperarm' + sd)
        dx, dy = PS_GX - abs(Ss[0]), S[1] - Ss[1]
        zt.append(Ss[2] + math.sqrt(_arm_len(sd) ** 2 - dx * dx - dy * dy) + 0.002)
    b1 = [0.0, S[1], max(zt)]
    w = 0.5 - 0.5 * math.cos(math.pi * u)
    b = [b0[i] + (b1[i] - b0[i]) * w for i in range(3)]
    for sd, sx in (('L', 1), ('R', -1)):
        p = arm_exact(p, sd, [sx * PS_GX, b[1], b[2]], [sx * 1.0, 0.0, -0.6])
    return dict(p, BBx=b[0], BBy=b[1], BBz=b[2])


def ps_poses():
    b, pv, ro = ng_base()

    def at(e):
        e = round(e, 4)
        return ps_pose(b, -15.0 + 105.0 * e, e)
    keys = [(f, 'A' if f == 0 else 'U%d' % f, at(0.5 - 0.5 * math.cos(math.pi * f / 34))) for f in (0, 7, 14, 21, 28)]
    keys += [(34, 'O', at(1.0)), (43, 'O2', at(1.0))]
    keys += [(f, 'D%d' % f, at(0.5 + 0.5 * math.cos(math.pi * (f - 43) / 43))) for f in (52, 61, 70, 78)]
    return timed(keys, 86), pv, ro


(_PSU, _PSU_KEYS), _PSU_PV, _PSU_RO = ps_poses()
mv('ex-press-sit-up', _PSU,
   ('Rückenlage auf der Negativbank (−15°, Kopf tiefer), Beine an den Rollen, Knie 90°; Langhantel 20 kg ohne Scheiben '
    'quer auf der Brust, Obergriff 55 cm.',
    {'U14': 'Der Rumpf rollt auf, zugleich drücken die Arme die Stange nach oben.',
     'O': 'Oben: Rumpf senkrecht, Arme gestreckt, Stange senkrecht über den Schultern.',
     'D61': 'Stange zurück auf die Brust, Rumpf ab bis auf die Bank.'},
    'Beine an den Rollen.',
    'Schwung aus dem Rücken.'),
   seq_of(_PSU_KEYS),
   {'cam': [-2.6, -1.6, 1.30], 'target': [0.0, 0.10, 0.80], 'lens': 36},
   props=G.hantelbank(-15, 0.0, _PSU_PV, rollen=_PSU_RO) + G.langhantel('BB', scheibe=None),
   soll={'O': {'ellbogenR': (5, 6)}})


# ---------- #2460 Hochgreifen (Reach-ups) ----------
# Rückenlage wie cf_base, Arme gestreckt über dem Kopf am Boden. Die gestreckten Arme schwingen im Halbkreis bis
# senkrecht; zugleich rollt die Brust 40° ein und der Rumpf hebt um die Hüftgelenke, bis die Schultergelenke 30 cm hoch
# sind.
def _ru_sh(p):
    return (joint(p, 'upperarmL')[2] + joint(p, 'upperarmR')[2]) / 2


def ru_pose(base, th, e):
    e = round(e, 4)
    p = cf_curl(base, th * e, 40.0 * e, head=10.0 * e)
    a = math.radians(90.0 * e)
    return _arms_dir(p, [0.0, math.cos(a), math.sin(a) - 0.08 * (1.0 - e)])


_RU_B = cf_base()
_RU_TH = round(_bis(lambda t: _ru_sh(cf_curl(_RU_B, t, 40.0, head=10.0)) - 0.30, 0.0, 60.0), 3)
_RU, _RU_KEYS = _updown(lambda e: ru_pose(_RU_B, _RU_TH, e), 29, 7, 36)
mv('ex-reach-ups', _RU,
   ('Rückenlage auf der Matte, Knie 90°, Füße flach; Arme gestreckt über dem Kopf am Boden.',
    {'O': 'Oben: Arme senkrecht über den Schultern, Fingerspitzen zur Decke; Brustwirbelsäule 40°, Schulterblätter '
          'abgehoben (Schultergelenke 30 cm).',
     'D50': 'Arme im Bogen zurück über den Kopf ablegen.'},
    'Füße, Becken.',
    'Schwung aus den Armen, Kopf nach vorn ziehen.'),
   seq_of(_RU_KEYS),
   {'cam': [-3.4, -0.1, 0.70], 'target': [0.0, 0.0, 0.40], 'lens': 35},
   props=[mat(_RU_B)], ground='floor', soll={'O': {'knieR': (90, 2)}})


# ---------- #2461 Reverse Crunch ----------
# Rückenlage, Arme flach neben dem Körper (Armhaltung der Ausgangspose bleibt). Oberschenkel senkrecht, Knie 90°; das
# Becken rollt ein (roll_legs), bis das Gesäß 12 cm abhebt, die Hüfte beugt dabei von 90° auf 130°.
def rvc_pose(base, arms, e):
    e = round(e, 4)
    p = roll_legs(base, 0.12 * e, hip=90.0 + 40.0 * e, knee=90.0, foot=-30.0)
    for sd in 'LR':
        for b in ('upperarm', 'forearm', 'hand'):
            p[b + sd] = arms[b + sd]
    return p


_RVC_B = cf_base()
_RVC_ARMS = arms_side(roll_legs(_RVC_B, 0.0, hip=90.0, knee=90.0, foot=-30.0))
_RVC, _RVC_KEYS = _updown(lambda e: rvc_pose(_RVC_B, _RVC_ARMS, e), 29, 7, 41)
mv('ex-reverse-crunch', _RVC,
   ('Rückenlage auf der Matte, Arme neben dem Körper, Handflächen unten; Oberschenkel senkrecht, Knie 90°, '
    'Unterschenkel waagerecht, Füße geschlossen.',
    {'U12': 'Das Becken rollt ein, die Knie wandern zum Gesicht.',
     'O': 'Oben: Gesäß 12 cm abgehoben, Hüfte 130°; kurz halten.',
     'D52': 'Wirbel für Wirbel ab, bis die Oberschenkel wieder senkrecht stehen.'},
    'Schultern, Kopf und Arme am Boden; Kniewinkel 90°.',
    'Schwung, Füße ablegen.'),
   seq_of(_RVC_KEYS),
   {'cam': [-2.6, -1.0, 1.20], 'target': [0.0, -0.40, 0.40], 'lens': 36},
   props=[mat(_RVC_B)], ground='floor',
   soll={'A': {'huefteR': (90, 3), 'knieR': (90, 3)}, 'O': {'huefteR': (130, 3)}})


# ---------- #2462 Sit-up am Roman Chair ----------
# Roman Chair als Sitzbank: Sitzpolster 60 cm hoch, Oberschenkel waagerecht aufgelegt (Hüftgelenke 69 cm), Knie 60°,
# Füße unter den Rollen (20 cm unter der Polsteroberkante). Arme vor der Brust gekreuzt. Zurücklehnen bis waagerecht
# (Hüfte 0°), dann Brust 35° einrollen und aufrichten bis 10° vor der Senkrechten.
RCS_HIP = 0.69
RCS_KNEE = 60.0
RCS_BACK = -96.0                          # Rumpf waagerecht: Schultergelenke auf Hüfthöhe (Hüfte 1°)


def rcs_pose(lean, thor):
    from ablauf_lib import body, turn
    p = body((0.0, 0.0, RCS_HIP), lean)
    k = math.radians(RCS_KNEE)
    for sd in 'LR':
        p['thigh' + sd] = dir_to('thigh' + sd, [0.0, -1.0, 0.0])
        p['shin' + sd] = dir_to('shin' + sd, [0.0, -math.cos(k), -math.sin(k)])
        p['foot' + sd] = dir_to('foot' + sd, [0.0, -math.sin(k), math.cos(k) - 0.15])
    if thor:
        p = turn(p, UPPER, thor, 'x')
    return bf_arms(p, 0.0)


def rcs_props(p):
    from lib import fk
    f = fk(p, ROOT0)
    a, b = f['shinR']
    d = [b[i] - a[i] for i in range(3)]
    k = math.sqrt(sum(v * v for v in d))
    d = [v / k for v in d]
    nf = [0.0, d[2], -d[1]]                       # vor dem Schienbein (nach vorn oben)
    if nf[1] > 0:
        nf = [-v for v in nf]
    c = [b[i] - 0.06 * d[i] + 0.095 * nf[i] for i in range(3)]
    y, z = c[1], c[2]
    return [G.quader(-0.18, 0.18, -0.32, 0.18, 0.52, 0.60, G.POLSTER),
            G.quader(-0.12, 0.12, -0.30, 0.16, 0.49, 0.52, G.SCHWARZ),
            G.rohr([0.0, -0.05, 0.04], [0.0, -0.05, 0.49], 0.035),
            G.rohr([0.0, -0.05, 0.30], [0.0, y, 0.30], 0.035),
            G.rohr([0.0, y, 0.04], [0.0, y, z], 0.03),
            G.rohr([-0.12, y, z], [0.12, y, z], 0.05, G.POLSTER),
            G.quader(-0.03, 0.03, -0.35, 0.25, 0.0, 0.05, G.SCHWARZ),
            G.quader(-0.30, 0.30, y - 0.03, y + 0.03, 0.0, 0.05, G.SCHWARZ),
            G.quader(-0.30, 0.30, -0.08, -0.02, 0.0, 0.05, G.SCHWARZ)]


def rcs_poses():
    def back(e):
        return rcs_pose(RCS_BACK * (0.5 - 0.5 * math.cos(math.pi * e)), 0.0)

    def up(e):
        w = 0.5 - 0.5 * math.cos(math.pi * e)
        return rcs_pose(RCS_BACK + (10.0 - RCS_BACK) * max(0.0, (w - 0.2) / 0.8), 35.0 * min(1.0, w / 0.2))
    keys = [(0, 'A', back(0.0))] + [(f, 'B%d' % f, back(f / 38)) for f in (8, 16, 24, 31)] + [(38, 'W', back(1.0))]
    keys += [(f, 'U%d' % f, up((f - 38) / 43)) for f in (45, 52, 60, 68, 75)] + [(81, 'O', up(1.0))]
    return timed(keys, 96)


_RCS, _RCS_KEYS = rcs_poses()
mv('ex-roman-chair', _RCS,
   ('Roman Chair als Sitzbank (Polster 60 cm): Oberschenkel waagerecht aufgelegt, Füße unter den Rollen, Knie 60°; '
    'Arme vor der Brust gekreuzt, Rumpf senkrecht.',
    {'B16': 'Zurücklehnen: die Hüfte streckt, der Rumpf sinkt nach hinten.',
     'W': 'Rumpf waagerecht, Schultergelenke auf Hüfthöhe (69 cm), 51 cm hinter dem Becken.',
     'U52': 'Zuerst rollt die Brust ein (35°), Rippen zum Becken.',
     'O': 'Dann beugt die Hüfte, bis der Rumpf 10° vor der Senkrechten steht; kurz halten.'},
    'Oberschenkel auf dem Polster, Füße unter den Rollen.',
    'Hohlkreuz unten, Schwung aus den Armen.'),
   seq_of(_RCS_KEYS),
   {'cam': [-3.0, -0.6, 1.10], 'target': [0.0, -0.05, 0.75], 'lens': 32},
   props=rcs_props(_RCS['A']), ground='none',
   soll={'W': {'huefteR': (0, 3), 'knieR': (60, 2)}, 'O': {'knieR': (60, 2)}})


# ---------- #2463 Seil-Crunch kniend, Arme gestreckt ----------
# Kniestand wie #2413 (kneel, Blick zur Turmseite +x nach tilt gz 90), Knie 100 cm vor der Rolle (220 cm). Die
# Arme bleiben gestreckt und ziehen die Seilenden von schräg vorn oben (160 cm) im Bogen bis 30 cm hoch vor die Knie;
# dabei beugen Hüfte, Lende und Brust (Lende 20°, Brust 40°, Hüfte gelöst, bis die Hände reichen).
RPC_LUMB, RPC_THOR = 20.0, 40.0


def rpc_body(hip, lumb, thor):
    from ablauf_anti_extension import kneel
    from ablauf_lib import turn
    from ablauf_rotation import UPPER as RUP
    p = kneel(0.0, hip, head=hip)
    p = turn(p, RUP, lumb, 'x') if lumb else p
    return turn(p, UPPER, thor, 'x') if thor else p


def rpc_pose(e, hip_end):
    from ablauf_carry import _arm_len, arm_exact
    from lib import fk, tilt
    e = round(e, 4)
    w = 0.5 - 0.5 * math.cos(math.pi * e)
    p = rpc_body(5.0 + (hip_end - 5.0) * w, RPC_LUMB * w, RPC_THOR * w)
    S = [(joint(p, 'upperarmL')[i] + joint(p, 'upperarmR')[i]) / 2 for i in range(3)]
    T = [0.0, S[1] - 0.05, 0.30]                                  # unten: Arme fast senkrecht vor den Knien
    a1 = math.degrees(math.atan2(-(T[1] - S[1]), T[2] - S[2]))    # Winkel vor der Senkrechten zum Ziel
    a = math.radians(32.0 + (a1 - 32.0) * w)
    d = [0.0, -math.sin(a), math.cos(a)]
    for sd, sx in (('L', 1), ('R', -1)):
        Ss = joint(p, 'upperarm' + sd)
        L = _arm_len(sd) + 0.002
        p = arm_exact(p, sd, [sx * 0.05, Ss[1] + L * d[1], Ss[2] + L * d[2]], [sx * 1.0, 0.3, -0.5])
    p = tilt(p, gz=KC_GZ)
    r = fk(p, ROOT0)
    g = [(r['handL'][0][i] + r['handR'][0][i]) / 2 for i in range(3)]
    return dict(p, RPx=g[0], RPy=g[1], RPz=g[2])


def rpc_poses():
    he = 8.0                      # Hüfte bleibt fast fest: mit Lende 20° und Brust 40° reichen die Hände schon
    keys = [(f, 'A' if f == 0 else 'U%d' % f, rpc_pose(f / 34, he)) for f in (0, 7, 14, 21, 28)]
    keys += [(34, 'O', rpc_pose(1.0, he)), (38, 'O2', rpc_pose(1.0, he))]
    keys += [(f, 'D%d' % f, rpc_pose(1 - (f - 38) / 44, he)) for f in (47, 56, 65, 74)]
    P, K = timed(keys, 82)
    k = joint(P['A'], 'shinR')
    my = (joint(P['A'], 'thighL')[1] + joint(P['A'], 'thighR')[1]) / 2
    return P, K, (round(k[0] + 1.00, 3), round(my, 3), 2.20), round(my, 3)


_RPC, _RPC_KEYS, _RPC_ROLLE, _RPC_Y = rpc_poses()
mv('ex-rope-crunch', _RPC,
   ('Kniestand auf der Matte mit Blick zum Kabelturm (Rolle oben, 220 cm), Knie 100 cm vor der Rolle, Rumpf senkrecht; '
    'Arme gestreckt schräg nach vorn oben, Hände an den Seilenden 160 cm hoch.',
    {'U14': 'Die Wirbelsäule beugt, die gestreckten Arme ziehen im Bogen mit nach unten.',
     'O': 'Unten: Hände 30 cm hoch vor den Knien; kurz halten.',
     'D56': 'Langsam zurück, Arme gestreckt.'},
    'Arme gestreckt, Oberschenkel.',
    'Gesäß zu den Fersen; Arme beugen.'),
   seq_of(_RPC_KEYS),
   {'cam': [-0.4, -3.6, 1.25], 'target': [0.25, _RPC_Y, 0.85], 'lens': 34},
   props=[G.matte((0.05, _RPC_Y), 'x')] + G.mit_seil(
       G.kabelturm(_RPC_ROLLE, 'links', 'p:RP', last=4),
       round(math.dist(_RPC_ROLLE, (_RPC['A']['RPx'], _RPC['A']['RPy'], _RPC['A']['RPz'])), 4))
   + [{'t': 'line', 'from': 'handL', 'to': 'handR', 'r': 0.013, 'color': '#15171C'}],
   ground='floor', soll={'A': {'ellbogenR': (2, 3)}, 'O': {'ellbogenR': (2, 3)}})


# ---------- #2464 Scherenschlag (Scissor Kick) ----------
# Rückenlage, Arme 45° seitlich am Boden. Beine mit Knie 10°, Fuß locker gestreckt; die Fersen (6 cm unter dem
# Sprunggelenk) schlagen gegenläufig zwischen 8 und 45 cm, 0,5 s je Richtung.
SK_KNEE = 10.0
SK_HEEL = 0.06


def _sk_hip(base, sd, heel):
    return _bis(lambda h: joint(leg_set(dict(base), sd, h, SK_KNEE, -30.0), 'foot' + sd)[2] - SK_HEEL - heel, 0.0, 80.0)


def sk_pose(base, hr, hl):
    p = dict(base)
    for sd, z in (('R', hr), ('L', hl)):
        p = leg_set(p, sd, _sk_hip(base, sd, z), SK_KNEE, -30.0)
    return arms_spread(p, 45.0)


def sk_poses():
    base = cf_base()
    lo, hi = 0.08, 0.45
    keys = []
    for f in range(0, 24, 3):
        w = 0.5 + 0.5 * math.cos(math.pi * f / 12)            # 1 = rechts oben, 0 = links oben
        keys.append((f, 'A' if f == 0 else 'S%d' % f, sk_pose(base, lo + (hi - lo) * w, hi - (hi - lo) * w)))
    return timed(keys, 24), base


(_SK, _SK_KEYS), _SK_B = sk_poses()
mv('ex-scissor-kick', _SK,
   ('Rückenlage auf der Matte, Arme gestreckt 45° seitlich, Handflächen unten; Knie 10° gebeugt.',
    {'A': 'Rechtes Bein oben (Ferse 45 cm), linkes unten (8 cm).',
     'S12': 'Gespiegelt: linkes Bein oben, rechtes unten.'},
    'Rumpf, Arme, Kopf; Lendenwirbelsäule am Boden.',
    'Fersen setzen ab; Hohlkreuz.'),
   seq_of(_SK_KEYS),
   {'cam': [-2.6, -1.0, 1.10], 'target': [0.0, -0.45, 0.25], 'lens': 36},
   props=[mat(_SK_B)], ground='floor', soll={'A': {'knieR': (10, 3)}})


# ---------- #2465 Schere (Beine waagerecht kreuzen) ----------
# Rückenlage, Hände unter dem Gesäß, Brust eingerollt, bis die Schultergelenke 6 cm höher liegen. Gestreckte Beine
# (Fersen 6 cm unter dem Sprunggelenk) öffnen auf 40 cm Fersenabstand und kreuzen abwechselnd: das obere Bein 25 cm,
# das untere 15 cm hoch, Sprunggelenke je 7 cm über die Mitte.
SC_HEEL = 0.06


def sc_leg(p, sd, target):
    H = joint(p, 'thigh' + sd)
    d = [target[i] - H[i] for i in range(3)]
    k = math.sqrt(sum(v * v for v in d))
    d = [v / k for v in d]
    up = [-d[0] * d[2], -d[1] * d[2], 1.0 - d[2] * d[2]]
    ku = math.sqrt(sum(v * v for v in up))
    up = [v / ku for v in up]
    a = math.radians(40.0)
    p = dict(p, **{'thigh' + sd: dir_to('thigh' + sd, d), 'shin' + sd: dir_to('shin' + sd, d)})
    p['foot' + sd] = dir_to('foot' + sd, [d[i] * math.cos(a) + up[i] * math.sin(a) for i in range(3)])
    return p


def _sc_up(base):
    from lib import fk
    return (joint(base, 'upperarmR')[2] + joint(base, 'upperarmL')[2]) / 2


_SC_B = cf_base()
_SC_THOR = round(_bis(lambda t: _sc_up(cf_curl(_SC_B, 0.0, t, head=10.0)) - _sc_up(_SC_B) - 0.06, 0.0, 60.0), 3)


def sc_pose(xr, zr, xl, zl):
    """Sprunggelenke rechts/links bei x (Welt, + = links der Figur) und Fersenhöhe z; Abstand längs aus dem Bein."""
    from ablauf_carry import _blen
    p = cf_curl(_SC_B, 0.0, _SC_THOR, head=10.0)
    L = _blen('thighR') + _blen('shinR')
    for sd, x, z in (('R', xr, zr), ('L', xl, zl)):
        H = joint(p, 'thigh' + sd)
        dz, dx = z + SC_HEEL - H[2], x - H[0]
        p = sc_leg(p, sd, [x, H[1] - math.sqrt(L * L - dz * dz - dx * dx), z + SC_HEEL])
    return arms_under(p)


def sc_poses():
    op = (-0.20, 0.15, 0.20, 0.15)
    cr = (0.07, 0.25, -0.07, 0.15)                     # rechts oben über links
    cl = (0.07, 0.15, -0.07, 0.25)                     # links oben über rechts
    mid = lambda a, b: tuple((a[i] + b[i]) / 2 for i in range(4))
    keys = [(0, 'A', sc_pose(*op)), (5, 'M1', sc_pose(*mid(op, cr))), (10, 'CR', sc_pose(*cr)),
            (14, 'M2', sc_pose(*mid(cr, op))), (19, 'B', sc_pose(*op)), (24, 'M3', sc_pose(*mid(op, cl))),
            (29, 'CL', sc_pose(*cl)), (34, 'M4', sc_pose(*mid(cl, op)))]
    return timed(keys, 38)


_SCI, _SCI_KEYS = sc_poses()
mv('ex-scissors', _SCI,
   ('Rückenlage auf der Matte, Hände flach unter dem Gesäß, Schulterblätter 6 cm abgehoben; Beine gestreckt, Fersen '
    '15 cm über dem Boden.',
    {'A': 'Beine öffnen auf 40 cm Fersenabstand.',
     'CR': 'Kreuzen: rechtes Bein über dem linken (rechte Ferse 25 cm, linke 15 cm).',
     'B': 'Öffnen.',
     'CL': 'Kreuzen: linkes Bein oben.'},
    'Rumpf, Kopf, Hände unter dem Gesäß.',
    'Fersen setzen ab; Hohlkreuz.'),
   seq_of(_SCI_KEYS),
   {'cam': [-1.6, -2.6, 1.20], 'target': [0.0, -0.55, 0.20], 'lens': 34},
   props=[mat(_SC_B)], ground='floor', soll={'A': {'knieR': (0, 3)}})


# ---------- #2466 Knie anziehen im Sitz auf der Flachbank ----------
# Flachbank quer (Polster 44 cm, lang in x), Sitzbeinhöcker 6 cm hinter der Polstervorderkante (Hüftgelenke 53 cm);
# Hände fassen das Polster 5 cm hinter den Hüftgelenken. Rumpf 45° zurück, Beine gestreckt 5° unter waagerecht. Die
# Knie ziehen zur Brust (Oberschenkel 70° über waagerecht, Knie 120°), der Rumpf richtet sich bis 70° auf.
SF_HIP = 0.53


def sf_pose(e, w_top=70.0):
    """w_top: Oberschenkel oben (Grad über waagerecht)."""
    from ablauf_carry import arm_exact
    from ablauf_lib import body
    e = round(e, 4)
    p = body((0.0, 0.0, SF_HIP), -45.0 + 25.0 * e, head=-20.0 + 20.0 * e)
    w, k = math.radians(-5.0 + (w_top + 5.0) * e), math.radians(120.0 * e)
    f = math.radians(-60.0 + 20.0 * e)
    for sd in 'LR':
        p['thigh' + sd] = dir_to('thigh' + sd, [0.0, -math.cos(w), math.sin(w)])
        p['shin' + sd] = dir_to('shin' + sd, [0.0, -math.cos(w - k), math.sin(w - k)])
        p['foot' + sd] = dir_to('foot' + sd, [0.0, -math.cos(w - k - f), math.sin(w - k - f)])
    for sd, sx in (('L', 1), ('R', -1)):
        p = arm_exact(p, sd, [sx * 0.22, 0.05, FB_TOP + 0.03], [sx * 0.6, 0.8, 0.2])
    return p


_SF, _SF_KEYS = _updown(sf_pose, 29, 5, 33)
mv('ex-seated-flat-bench-leg-pull-in', _SF,
   ('Sitz quer am Rand der Flachbank (Polster 44 cm), Hände fassen das Polster neben dem Gesäß; Rumpf 45° zurück, '
    'Beine gestreckt knapp unter waagerecht.',
    {'U12': 'Knie beugen und zur Brust ziehen, der Rumpf kommt mit nach vorn.',
     'O': 'Oben: Knie 15 cm vor der Brust, Rumpf 70°; kurz halten.',
     'D48': 'Beine strecken, Rumpf zurück auf 45°.'},
    'Gesäß und Hände auf dem Polster.',
    'Füße setzen ab; Schwung.'),
   seq_of(_SF_KEYS),
   {'cam': [-2.6, -1.4, 1.10], 'target': [0.0, -0.20, 0.60], 'lens': 34},
   props=G.flachbank(0.0, -0.06 + 0.145, laengs='x'), ground='none',
   soll={'A': {'knieR': (0, 3)}, 'O': {'knieR': (120, 3)}})


# ---------- #2467 Knie anziehen im Sitz (Seated Knee Tuck) ----------
# Sitz auf der Matte (Hüftgelenke 10 cm), Hände flach 20 cm hinter dem Gesäß, Finger nach vorn (palm). Angezogen:
# Rumpf 45° zurück, Hüfte 120°, Knie 120°; gestreckt: Rumpf 55° zurück, Hüfte 45°, Knie 0°. Oberschenkel über
# waagerecht w = Hüfte − 90 + Rücklage.
ST_HIP = 0.10


def st_pose(e):
    from ablauf_carry import palm
    from ablauf_lib import body
    e = round(e, 4)
    back = 45.0 + 10.0 * e
    hip, knee = 120.0 - 75.0 * e, 120.0 - 120.0 * e
    p = body((0.0, 0.0, ST_HIP), -back, head=-back * 0.5)
    w, k = math.radians(hip - 90.0 + back), math.radians(knee)
    f = math.radians(-40.0 - 20.0 * e)
    for sd in 'LR':
        p['thigh' + sd] = dir_to('thigh' + sd, [0.0, -math.cos(w), math.sin(w)])
        p['shin' + sd] = dir_to('shin' + sd, [0.0, -math.cos(w - k), math.sin(w - k)])
        p['foot' + sd] = dir_to('foot' + sd, [0.0, -math.cos(w - k - f), math.sin(w - k - f)])
    for sd, sx in (('L', 1), ('R', -1)):
        p = palm(p, sd, sx * 0.20, -0.21)
    return p


def st_poses():
    keys = [(f, 'A' if f == 0 else 'S%d' % f, st_pose(0.5 - 0.5 * math.cos(math.pi * f / 24))) for f in (0, 6, 12, 18)]
    keys.append((24, 'G', st_pose(1.0)))
    keys += [(f, 'T%d' % f, st_pose(0.5 + 0.5 * math.cos(math.pi * (f - 24) / 34))) for f in (31, 38, 45, 52)]
    return timed(keys, 58)


_STK, _STK_KEYS = st_poses()
mv('ex-seated-knee-tuck', _STK,
   ('Sitz auf der Matte, Hände flach 20 cm hinter dem Gesäß, Finger nach vorn, Arme gebeugt; Rumpf 45° zurück, Knie '
    'angezogen (Hüfte 120°, Knie 120°), Füße in der Luft.',
    {'S12': 'Beine strecken nach vorn, der Rumpf lehnt weiter zurück.',
     'G': 'Gestreckt: Knie 0°, Hüfte 45°, Rumpf 55° zurück, Fersen 20 cm hoch.',
     'T38': 'Knie zur Brust ziehen, Rumpf zurück auf 45°.'},
    'Gesäß und Hände am Boden.',
    'Füße setzen ab.'),
   seq_of(_STK_KEYS),
   {'cam': [-2.6, -1.2, 0.90], 'target': [0.0, -0.20, 0.30], 'lens': 34},
   props=[G.matte((0.0, -0.25), 'y')], ground='floor',
   soll={'A': {'knieR': (120, 3), 'huefteR': (120, 4)}, 'G': {'knieR': (0, 3), 'huefteR': (45, 4)}})


# ---------- #2468 Beine anziehen im Sitz auf der Flachbank ----------
# Wie #2466 (sf_pose), oben Hüfte 120° bei Rumpf 70° (Oberschenkel 50° über waagerecht), Knie 120°; Fersen unten 40 cm.
def lt_poses():
    at = lambda e: sf_pose(e, 50.0)
    keys = [(f, 'A' if f == 0 else 'U%d' % f, at(0.5 - 0.5 * math.cos(math.pi * f / 24))) for f in (0, 6, 12, 18)]
    keys.append((24, 'O', at(1.0)))
    keys += [(f, 'D%d' % f, at(0.5 + 0.5 * math.cos(math.pi * (f - 24) / 38))) for f in (32, 40, 48, 56)]
    return timed(keys, 62)


_LT, _LT_KEYS = lt_poses()
mv('ex-seated-leg-tucks', _LT,
   ('Sitz quer am Rand der Flachbank (Polster 44 cm), Hände fassen das Polster neben dem Gesäß; Rumpf 45° zurück, '
    'Beine gestreckt knapp unter waagerecht (Fersen 40 cm über dem Boden).',
    {'U12': 'Knie zur Brust ziehen, der Rumpf richtet sich auf.',
     'O': 'Zusammengezogen: Hüfte 120°, Knie 120°, Rumpf 70°.',
     'D40': 'Strecken zurück in die Ausgangsposition.'},
    'Gesäß und Hände auf dem Polster.',
    'Füße setzen ab; Schwung.'),
   seq_of(_LT_KEYS),
   {'cam': [-2.6, -1.4, 1.10], 'target': [0.0, -0.20, 0.60], 'lens': 34},
   props=G.flachbank(0.0, -0.06 + 0.145, laengs='x'), ground='none',
   soll={'A': {'knieR': (0, 3)}, 'O': {'knieR': (120, 3), 'huefteR': (120, 4)}})


# ---------- #2469 Seitbeuge mit Kurzhantel (Side Crunch) ----------
# Stand, Sprunggelenke ±15 cm (ablauf_rotation.stand_trunk, Seitneigung nur Wirbelsäule); Kurzhantel 12,5 kg rechts im
# Neutralgriff, der gestreckte Arm gleitet außen am Oberschenkel (Griffmitte 20 cm neben der Mitte); linke Hand am
# Hinterkopf, Ellbogen seitlich.
SCR_X = -0.20


def _head_hand_l(p):
    from ablauf_carry import arm_exact
    from lib import chest_frame, fk
    fr = fk(p, ROOT0)
    h0, h1 = fr['head']
    O, u, n, x = chest_frame(p, ROOT0)
    t = [h0[i] + 0.35 * (h1[i] - h0[i]) - 0.09 * n[i] + 0.02 * x[i] for i in range(3)]
    return arm_exact(p, 'L', t, [x[i] + 0.3 * u[i] for i in range(3)])


def scr_pose(side):
    from ablauf_carry import _arm_len, arm_exact
    p = _R['stand_trunk'](side, x=0.15, hz=0.945, head=0.0)
    S = joint(p, 'upperarmR')
    r = _arm_len('R') + 0.002
    p = arm_exact(p, 'R', [SCR_X, S[1], S[2] - math.sqrt(r * r - (SCR_X - S[0]) ** 2)], [-1.0, 0.3, 0.0])
    return _head_hand_l(p)


_SCR = {'A': scr_pose(0.0), 'R': scr_pose(-25.0), 'L': scr_pose(10.0)}
mv('ex-side-crunch', _SCR,
   ('Stand, Fersen 30 cm auseinander; Kurzhantel 12,5 kg rechts im Neutralgriff, der Arm hängt außen neben dem '
    'Oberschenkel; linke Hand am Hinterkopf, Ellbogen seitlich.',
    {'R': 'Seitlich 25° nach rechts neigen; die Hantel gleitet außen am Bein hinab.',
     'L': 'Aufrichten über die Mitte bis 10° nach links.',
     'A': 'Zurück in die Mitte.'},
    'Becken, Beine; kein Vorbeugen.',
    'Füße flach am Boden.'),
   [['A', 'R', 34], ['R', 'L', 29], ['L', 'A', 9]],
   {'cam': [0.0, -3.4, 1.10], 'target': [0.0, 0.0, 0.95], 'lens': 34},
   props=__import__('ablauf_carry').db_in_hand('R', total=0.335, head=0.10, r_head=0.055),
   soll={'A': {'becken_quer': (0, 2), 'ellbogenR': (2, 3)}, 'R': {'becken_quer': (0, 2), 'ellbogenR': (2, 3)}})


# ---------- #2470 Seitliches Klappmesser ----------
# Rechte Seitlage: im Stand gebaut (Seitbeuge nach links über ablauf_rotation.side_bend, beide gestreckten Beine
# geschlossen um g nach links), dann tilt gy −90 (rechte Seite unten). Rechter Arm gestreckt vor dem Körper am Boden,
# linke Hand am Hinterkopf.
SJ_TILT = 13.0                        # Rumpf liegt auf Schulter und Becken: Gesamtkippung, Beine gleichen aus


def sj_pose(bend, g):
    from ablauf_carry import arm_exact
    from ablauf_lib import body
    from lib import tilt
    p = body((0.0, 0.0, 0.9), 0, head=0)
    a = math.radians(g + SJ_TILT)
    for sd in 'LR':
        p['thigh' + sd] = dir_to('thigh' + sd, [math.sin(a), 0.0, -math.cos(a)])
        p['shin' + sd] = dir_to('shin' + sd, [math.sin(a), 0.0, -math.cos(a)])
        p['foot' + sd] = dir_to('foot' + sd, [0.3 * math.sin(a), -0.95, -0.2])
    if bend:
        p = _R['side_bend'](p, -bend)
    p = _head_hand_l(p)
    p = tilt(p, gy=-90 + SJ_TILT)
    p = dict(p, dx=0.0, dy=0.0, dz=0.0)
    H = joint(p, 'thighR')
    p = dict(p, dx=-H[0], dy=-H[1], dz=0.10 - H[2])
    S = joint(p, 'upperarmR')
    return arm_exact(p, 'R', [S[0] + 0.05, S[1] - 0.58, 0.04], [0.0, 0.0, 1.0])


def sj_poses():
    at = lambda e: sj_pose(30.0 * e, 16.0 * e)
    keys = [(f, 'A' if f == 0 else 'U%d' % f, at(round(0.5 - 0.5 * math.cos(math.pi * f / 29), 4))) for f in (0, 7, 14, 21)]
    keys += [(29, 'O', at(1.0)), (34, 'O2', at(1.0))]
    keys += [(f, 'D%d' % f, at(round(0.5 + 0.5 * math.cos(math.pi * (f - 34) / 33), 4))) for f in (42, 50, 58)]
    return timed(keys, 67)


_SJK, _SJK_KEYS = sj_poses()
mv('ex-side-jackknife', _SJK,
   ('Rechte Seitlage auf der Matte, Beine gestreckt übereinander; rechter Arm gestreckt vor dem Körper am Boden, '
    'linke Hand hinter dem Kopf.',
    {'U14': 'Rumpf neigt seitlich hoch, beide Beine heben gestreckt und geschlossen ab.',
     'O': 'Oben: linker Ellbogen 20 cm näher an der Hüfte; kurz halten.',
     'D50': 'Langsam ablegen.'},
    'Rechtes Becken auf der Matte, Beine geschlossen.',
    'Nach vorn oder hinten kippen.'),
   seq_of(_SJK_KEYS),
   {'cam': [-0.30, -2.8, 0.70], 'target': [-0.30, 0.0, 0.25], 'lens': 32},
   props=[G.matte((-0.30, -0.05))], ground='floor', soll={'A': {'knieR': (0, 3)}})


# ---------- #2471 Sit-up mit Ellbogenstoß ----------
# Rückenlage wie cf_base, Fingerspitzen an den Schläfen. Aufsitzen bis Linie Hüfte–Schulter 75° (Brust 20° eingerollt),
# dann dreht der Oberkörper 35° (twist, BK_SIGN −1 = nach rechts): der Ellbogen schiebt außen am Knie der anderen Seite
# vorbei; Mitte, ablegen, andere Seite.
ET_THOR = 20.0
_ET_B = cf_base()
_ET_TH = round(_bis(lambda t: bf_line(cf_curl(_ET_B, t, ET_THOR))[0] - 75.0, 0.0, 110.0), 3)


def et_pose(e, rot):
    e = round(e, 4)
    p = temples(cf_curl(_ET_B, _ET_TH * e, ET_THOR * min(1.0, 2.0 * e)))
    return twist(p, BK_SIGN * rot) if rot else p


def et_poses():
    keys = []
    for side, f0, sg in (('R', 0, 1.0), ('L', 60, -1.0)):
        up = lambda f: et_pose(0.5 - 0.5 * math.cos(math.pi * f / 24), 0.0)
        keys += [(f0 + f, ('A' if f == 0 and side == 'R' else '%s%d' % (side, f)), up(f)) for f in (0, 6, 12, 18)]
        keys.append((f0 + 24, side + 'O', et_pose(1.0, 0.0)))
        keys.append((f0 + 31, side + 'T', et_pose(1.0, 35.0 * sg)))
        keys.append((f0 + 38, side + 'T2', et_pose(1.0, 35.0 * sg)))
        keys.append((f0 + 44, side + 'M', et_pose(1.0, 0.0)))
        keys += [(f0 + f, '%sD%d' % (side, f), et_pose(0.5 + 0.5 * math.cos(math.pi * (f - 44) / 16), 0.0))
                 for f in (49, 54)]
    return timed(keys, 120)


_ET, _ET_KEYS = et_poses()
mv('ex-sit-up-elbow-thrust', _ET,
   ('Rückenlage auf der Matte, Knie 90°, Füße flach; Fingerspitzen an den Schläfen.',
    {'RO': 'Aufsitzen: Rumpf 75°.',
     'RT': 'Oberkörper dreht 35° nach rechts, der linke Ellbogen schiebt außen am rechten Knie vorbei.',
     'RM': 'Zurück zur Mitte, dann ablegen.',
     'LT': 'Andere Seite: rechter Ellbogen am linken Knie vorbei.'},
    'Füße, Becken.',
    'Schwung; Kopf mit den Händen ziehen.'),
   seq_of(_ET_KEYS),
   {'cam': [-2.6, -1.4, 1.10], 'target': [0.0, -0.30, 0.35], 'lens': 36},
   props=[mat(_ET_B)], ground='floor', soll={'RO': {'knieR': (90, 2)}})


# ---------- #2472 Sit-up ----------
# Rückenlage wie cf_base, Füße unter der Rolle (foot_roll); Hände hinter dem Kopf, Ellbogen seitlich am Boden. Erst
# rollt die Brust 35° ein, dann richtet sich der Rumpf um die Hüftgelenke bis zur Linie Hüfte–Schulter 75° auf; die
# Ellbogen schwenken dabei nach vorn zu den Oberschenkeln.
SU_THOR = 35.0
_SU_B = cf_base()
_SU_TH = round(_bis(lambda t: bf_line(cf_curl(_SU_B, t, SU_THOR, head=10.0))[0] - 75.0, 0.0, 110.0), 3)


def su_hands(p, w):
    """Hände hinter dem Kopf; w = 0 Ellbogen seitlich, 1 Ellbogen nach vorn."""
    from ablauf_carry import arm_exact
    from lib import chest_frame, fk
    fr = fk(p, ROOT0)
    h0, h1 = fr['head']
    O, u, n, x = chest_frame(p, ROOT0)
    for sd, sx in (('L', 1), ('R', -1)):
        t = [h0[i] + 0.35 * (h1[i] - h0[i]) - 0.09 * n[i] + sx * 0.04 * x[i] for i in range(3)]
        pole = [sx * x[i] * (1.0 - 0.8 * w) + n[i] * (0.3 + 1.2 * w) + 0.3 * u[i] for i in range(3)]
        p = arm_exact(p, sd, t, pole)
    return p


def su_pose(c, e):
    """c: Einrollen 0…1 (Brust), e: Aufrichten 0…1 (Hüfte)."""
    c, e = round(c, 4), round(e, 4)
    return su_hands(cf_curl(_SU_B, _SU_TH * e, SU_THOR * c, head=10.0 * c), e)


def su_poses():
    cos = lambda t: 0.5 - 0.5 * math.cos(math.pi * t)
    keys = [(0, 'A', su_pose(0.0, 0.0)), (6, 'C6', su_pose(cos(0.5), 0.0)), (12, 'C', su_pose(1.0, 0.0))]
    keys += [(f, 'U%d' % f, su_pose(1.0, cos((f - 12) / 22))) for f in (18, 24, 29)]
    keys += [(34, 'O', su_pose(1.0, 1.0)), (39, 'O2', su_pose(1.0, 1.0))]
    keys += [(f, 'D%d' % f, su_pose(1.0, cos(1 - (f - 39) / 24))) for f in (45, 51, 57)]
    keys += [(63, 'R', su_pose(1.0, 0.0)), (68, 'R2', su_pose(cos(0.5), 0.0))]
    return timed(keys, 72)


_SU, _SU_KEYS = su_poses()
mv('ex-sit-up', _SU,
   ('Rückenlage auf der Matte, Knie 90°, Füße unter einer festen Rolle; Hände hinter dem Kopf verschränkt, Ellbogen '
    'seitlich am Boden.',
    {'C': 'Kopf, Schultern und Brustwirbelsäule rollen ein (35°).',
     'U24': 'Die Hüfte beugt, der Rumpf hebt; die Ellbogen kommen nach vorn.',
     'O': 'Oben: Rumpf 75°, Ellbogen zu den Oberschenkeln; ausatmen.',
     'D51': 'Wirbel für Wirbel ablegen, der Kopf zuletzt.'},
    'Füße, Gesäß.',
    'Mit den Händen am Kopf ziehen; Schwung.'),
   seq_of(_SU_KEYS),
   {'cam': [-3.0, -1.0, 0.90], 'target': [0.0, -0.15, 0.40], 'lens': 35},
   props=[mat(_SU_B)] + foot_roll(_SU_B), ground='floor', soll={'O': {'knieR': (90, 2)}})


# ---------- #2473 Becken heben an der Multipresse ----------
# Rückenlage auf der Flachbank (Polster 44 cm) quer unter der Stange; Beine senkrecht, Knie 10°, Fußsohlen waagerecht
# unter der Stange (Pose-Punkt BAR). Hände fassen die Säulen der Multipresse auf Schulterhöhe. Das Becken rollt ein
# (roll_legs), das Gesäß hebt 12 cm; die Stange steigt senkrecht, die Sprunggelenke bleiben über derselben Linie.
def smh_legs(world, lift):
    from ablauf_lib import ROOT0 as _r
    p = roll_legs(cf_base(), lift, world=world, knee=10.0, foot=-90.0)
    p['dz'] += FB_TOP
    return p


def smh_bar(p):
    from lib import fk
    f = fk(p, ROOT0)
    c = [sum(f['foot' + sd][j][i] for sd in 'LR' for j in (0, 1)) / 4 for i in range(3)]
    return [0.0, c[1], c[2] + 0.055]


_SMH_W0 = 90.0
_SMH_Y = smh_bar(smh_legs(_SMH_W0, 0.0))[1]


def smh_pose(e):
    from ablauf_carry import arm_exact
    e = round(e, 4)
    lift = 0.12 * e
    w = _bis(lambda w: smh_bar(smh_legs(w, lift))[1] - _SMH_Y, 60.0, 120.0) if e else _SMH_W0
    p = smh_legs(w, lift)
    for sd, sx in (('L', 1), ('R', -1)):
        S = joint(p, 'upperarm' + sd)
        p = arm_exact(p, sd, [sx * 0.66, _SMH_Y + 0.60, S[2] + 0.06], [sx * 0.3, 0.0, -1.0])
    b = smh_bar(p)
    return dict(p, BARx=0.0, BARy=b[1], BARz=b[2])


_SMH, _SMH_KEYS = _updown(smh_pose, 24, 10, 38)
mv('ex-smith-machine-hip-raise', _SMH,
   ('Rückenlage auf der Flachbank quer unter der Stange der Multipresse (2 × 10 kg), Becken unter der Stange; '
    'Fußsohlen an der Stange, Beine senkrecht, Knie 10°; Hände fassen die Säulen auf Schulterhöhe.',
    {'U10': 'Das Becken rollt ein, das Gesäß hebt vom Polster.',
     'O': 'Oben: Gesäß 12 cm über dem Polster, die Stange ist senkrecht mitgestiegen; Pause.',
     'D50': 'Langsam senken.'},
    'Beine senkrecht, Schultern auf der Bank.',
    'Schwung; Stange kippen.'),
   seq_of(_SMH_KEYS),
   {'cam': [-2.6, -1.6, 1.30], 'target': [0.0, -0.20, 0.80], 'lens': 32},
   props=G.flachbank(0.0, -0.20) + G.multipresse(round(_SMH_Y, 4), 'BAR', scheiben=0) +
   [{'t': 'line', 'from': {'at': 'p:BAR', 'off': [s * 0.80, 0.0, 0.0]},
     'to': {'at': 'p:BAR', 'off': [s * 0.84, 0.0, 0.0]}, 'r': 0.165, 'color': '#24272F'} for s in (-1, 1)],
   ground='none', soll={'A': {'knieR': (10, 3)}})


# ---------- #2474 Spell Caster ----------
# Breiter Stand (Sprunggelenke ±30 cm, ablauf_rotation.stand_trunk), zwei Kurzhanteln 5 kg im Obergriff nebeneinander.
# Die Hanteln laufen auf einem Bogen um die Körpermitte: Azimut th (+60° links … −60° rechts), Abstand 30 cm an den
# Hüften bis 55 cm vorn, Höhe 95 cm an den Hüften bis 125 cm vorn; der Rumpf dreht mit (45° je Seite). Achsen
# waagerecht längs des Bogens (Unterarme um ihre Achse gedreht, db_align).
def db_axis(p, sd):
    from lib import _matrix, _mul, _skeleton
    sk = _skeleton()['hand' + sd]
    rest = [r[:3] for r in sk['m'][:3]]
    M = _mul(_matrix('hand' + sd, p.get('hand' + sd, 0.0)), rest)
    return [M[i][2] for i in range(3)]


def db_align(p, sd, t):
    """Unterarm und Hand so um die Unterarmachse drehen, dass die Hantelachse waagerecht längs t liegt (Richtung mit
    Vorzeichen: so bleibt die Handhaltung zwischen den Posen stetig)."""
    from ablauf_carry import twist_arms

    def cost(deg):
        a = db_axis(twist_arms(dict(p), deg, sd), sd)
        return a[2] ** 2 + (1.0 - sum(a[i] * t[i] for i in range(3))) ** 2
    best = min(range(-180, 180, 10), key=cost)
    lo, hi = best - 10.0, best + 10.0
    for _ in range(25):
        m1, m2 = lo + (hi - lo) / 3, hi - (hi - lo) / 3
        if cost(m1) < cost(m2):
            hi = m2
        else:
            lo = m1
    return twist_arms(p, (lo + hi) / 2, sd)


def spc_pose(th):
    from ablauf_carry import arm_exact
    from ablauf_lib import turn
    p = _R['stand_trunk'](0.0, x=0.30, hz=0.92, head=0.0)
    p = turn(p, OS1_TRUNK, 45.0 * th / 60.0, 'z')
    a = math.radians(th)
    k = math.cos(math.radians(1.5 * th))
    r, z = 0.30 + 0.25 * k, 0.95 + 0.30 * k
    c = [r * math.sin(a), -r * math.cos(a), z]
    t = [math.cos(a), math.sin(a), 0.0]
    for sd, sx in (('L', 1), ('R', -1)):
        g = [c[i] + sx * 0.10 * t[i] for i in range(3)]
        p = arm_exact(p, sd, g, [sx * 0.6, 0.6, -0.6])
        p = db_align(p, sd, [sx * t[0], sx * t[1], 0.0])
    return p


def spc_poses():
    """Schleife: links (0) → Schwung nach rechts (24) → rechts ziehen (38) → Schwung nach links (62) → links (77)."""
    cs = lambda t: 0.5 - 0.5 * math.cos(math.pi * t)
    keys = [(0, 'L', spc_pose(60.0))]
    keys += [(f, 'S%d' % f, spc_pose(round(60.0 - 120.0 * cs(f / 24), 3))) for f in (5, 10, 14, 19)]
    keys += [(24, 'R', spc_pose(-60.0)), (31, 'R2', spc_pose(-60.0))]
    keys += [(f, 'S%d' % f, spc_pose(round(-60.0 + 120.0 * cs((f - 38) / 24), 3))) for f in (43, 48, 52, 57)]
    keys += [(38, 'R3', spc_pose(-60.0)), (62, 'L2', spc_pose(60.0)), (69, 'L3', spc_pose(60.0))]
    keys.sort(key=lambda k: k[0])
    return timed(keys, 77)


_SPC, _SPC_KEYS = spc_poses()
_SPC_DB = __import__('ablauf_carry').db_in_hand
mv('ex-spell-caster', _SPC,
   ('Breiter Stand (Fersen 60 cm), Knie fast gestreckt; zwei Kurzhanteln 5 kg im Obergriff nebeneinander vor den '
    'Oberschenkeln, Achsen waagerecht.',
    {'L': 'Rumpf 45° nach links, beide Hanteln an der linken Hüfte (95 cm), Ellbogen gebeugt.',
     'S10': 'Schwung nach rechts: die Arme strecken, die Hanteln ziehen vor dem Körper auf Brusthöhe (125 cm) vorbei.',
     'R': 'Rumpf 45° nach rechts, Hanteln an der rechten Hüfte.',
     'S48': 'Gegenrichtung zurück nach links.'},
    'Becken und Füße, Hanteln waagerecht.',
    'Füße drehen mit.'),
   seq_of(_SPC_KEYS),
   {'cam': [-0.8, -3.4, 1.30], 'target': [0.0, -0.10, 1.00], 'lens': 32},
   props=_SPC_DB('L', total=0.26, head=0.07, r_head=0.05) + _SPC_DB('R', total=0.26, head=0.07, r_head=0.05),
   soll={'L': {'knieR': (5, 4)}})


# ---------- #2475 Spider Crawl ----------
# Liegestütz unten (ablauf_anti_extension.pike + palm wie #2213): Hände 60 cm auseinander, Ellbogen 90°, Körper gerade.
# Ein Bein schwingt gebeugt außen herum nach vorn: Knie an den Ellbogen derselben Seite (8 cm außen, 5 cm dahinter).
SPI_X = 0.30
SPI_HY = 1.23                     # palm: Handgelenke unter den Schultern (wie DP_HY)


def spi_base(alpha):
    import ablauf_anti_extension as A
    from ablauf_carry import palm
    p = A.pike(alpha, 0, head=90 - alpha + 12)
    for sd, sx in (('L', 1), ('R', -1)):
        p = palm(p, sd, sx * SPI_X, SPI_HY)
    return p


_SPI_A = round(_bis(lambda a: __import__('messung').winkel(spi_base(a), ROOT0)[0]['ellbogenR'] - 90.0, 2.0, 30.0), 3)


def spi_pose(sd, e):
    """Bein sd: e = 0 gestreckt hinten, 1 Knie am Ellbogen."""
    e = round(e, 4)
    p = spi_base(_SPI_A)
    if not e:
        return p
    sx = 1 if sd == 'L' else -1
    H, E0 = joint(p, 'thigh' + sd), joint(p, 'forearm' + sd)
    K0, A0 = joint(p, 'shin' + sd), joint(p, 'foot' + sd)
    kt = [E0[0] + sx * 0.08, E0[1] + 0.05, 0.25]
    w = 0.5 - 0.5 * math.cos(math.pi * e)
    out = math.sin(math.pi * e) * 0.18                   # Bogen außen herum
    k = [K0[i] + (kt[i] - K0[i]) * w for i in range(3)]
    k[0] += sx * out
    k[2] = max(k[2], K0[2] + (0.25 - K0[2]) * min(1.0, 2 * e))
    d = [k[i] - H[i] for i in range(3)]
    n = math.sqrt(sum(v * v for v in d))
    d = [v / n for v in d]
    p['thigh' + sd] = dir_to('thigh' + sd, d)
    K = [H[i] + 0.45 * d[i] for i in range(3)]
    sh0 = [A0[i] - K0[i] for i in range(3)]
    sh1 = [sx * 0.35, 0.80, 0.25]
    s = [sh0[i] * (1 - w) + sh1[i] * w for i in range(3)]
    p['shin' + sd] = dir_to('shin' + sd, s)
    p['foot' + sd] = dir_to('foot' + sd, [sx * 0.2 * w, 0.2 + 0.7 * w, -0.9 + 0.6 * w])
    return p


def spi_poses():
    cs = lambda t: 0.5 - 0.5 * math.cos(math.pi * t)
    keys = []
    for sd, f0 in (('R', 0), ('L', 38)):
        keys += [(f0 + f, ('A' if f == 0 and sd == 'R' else '%s%d' % (sd, f)), spi_pose(sd, cs(f / 19)))
                 for f in (0, 5, 10, 14)]
        keys.append((f0 + 19, sd + 'K', spi_pose(sd, 1.0)))
        keys += [(f0 + f, '%sD%d' % (sd, f), spi_pose(sd, cs(1 - (f - 19) / 19))) for f in (24, 29, 33)]
    return timed(keys, 77)


_SPI, _SPI_KEYS = spi_poses()
mv('ex-spider-crawl', _SPI,
   ('Liegestütz unten: Hände flach 60 cm auseinander, Ellbogen 90°, Oberarme schräg nach hinten, Körper gerade, Füße '
    'geschlossen auf den Zehen.',
    {'R10': 'Der rechte Fuß hebt, das Bein schwingt gebeugt außen herum nach vorn.',
     'RK': 'Rechtes Knie außen neben dem rechten Ellbogen (Hüfte 115°).',
     'LK': 'Dann links.'},
    'Arme (Ellbogen 90°), Rumpf gerade.',
    'Becken hochschieben; Brust sinkt ab.'),
   seq_of(_SPI_KEYS),
   {'cam': [-2.2, -0.2, 1.90], 'target': [0.0, -0.80, 0.25], 'lens': 32},
   soll={'A': {'ellbogenR': (90, 3)}})


# ---------- #2476 Splinter-Sit-ups ----------
# Rückenlage, Beine gestreckt; Ellbogen 90° neben dem Körper, Unterarme senkrecht zur Brust (Hände zur Decke). Der Rumpf
# richtet sich bis Linie 70° auf (Brust 20° eingerollt) und dreht 40° (twist) zur Seite des angezogenen Knies: das Knie
# zieht zur Brust (Oberschenkel 70°, Knie 110°, Fuß 25 cm), der Ellbogen der anderen Seite geht zum Knie, der Arm der
# Kniesseite schwingt gebeugt 40° hinter den Rumpf.
SPL_THOR = 20.0
SPL_ELB = 62.0                          # Oberarm nach vorn: Ellbogen berührt das Gegenknie
SPL_THIGH = 70.0                        # Oberschenkel über waagerecht: Fuß 25 cm hoch bei Knie 110°


def _spl_base():
    p = cf_base()
    for sd in 'LR':
        p = leg_set(p, sd, 0.0, 0.0, -60.0)
    return p


_SPL_B = _spl_base()
_SPL_TH = round(_bis(lambda t: bf_line(cf_curl(_SPL_B, t, SPL_THOR))[0] - 70.0, 0.0, 110.0), 3)


def _spl_arm(p, sd, up_d, fore_d):
    for b, d in (('upperarm', up_d), ('forearm', fore_d), ('hand', fore_d)):
        p[b + sd] = dir_to(b + sd, d)
    return p


def spl_pose(knee_sd, e):
    """knee_sd: Seite des angezogenen Knies; e: 0 liegend … 1 oben."""
    import messung
    from lib import chest_frame
    e = round(e, 4)
    p = cf_curl(_SPL_B, _SPL_TH * e, SPL_THOR * e)
    sg = 1.0 if knee_sd == 'L' else -1.0                         # Drehung zur Kniesseite (+ = nach links)
    if e:
        p = twist(p, -BK_SIGN * sg * 40.0 * e)
        p = leg_set(p, knee_sd, SPL_THIGH * e, 110.0 * e, -60.0)
    O, u, n, x = chest_frame(p, ROOT0)
    for sd, sx in (('L', 1), ('R', -1)):
        up_d = [-u[i] + 0.15 * sx * x[i] for i in range(3)]
        if e and sd != knee_sd:                                  # Ellbogen zum Knie: Oberarm nach vorn unten
            a = SPL_ELB * e
            up_d = [-u[i] * math.cos(math.radians(a)) + n[i] * math.sin(math.radians(a)) - 0.25 * sx * x[i] * e
                    for i in range(3)]
        elif e:                                                  # Kniesseite: 40° hinter den Rumpf
            a = 40.0 * e
            up_d = [-u[i] * math.cos(math.radians(a)) - n[i] * math.sin(math.radians(a)) + 0.15 * sx * x[i]
                    for i in range(3)]
        fore = [n[i] * 0.9 + u[i] * 0.3 for i in range(3)] if not (e and sd != knee_sd) else \
            [u[i] * 0.9 + n[i] * 0.3 for i in range(3)]
        p = _spl_arm(p, sd, up_d, fore)
    return p


def spl_poses():
    cs = lambda t: 0.5 - 0.5 * math.cos(math.pi * t)
    keys = []
    for sd, f0 in (('L', 0), ('R', 36)):
        keys += [(f0 + f, ('A' if f == 0 and sd == 'L' else '%s%d' % (sd, f)), spl_pose(sd, cs(f / 19)))
                 for f in (0, 5, 10, 14)]
        keys.append((f0 + 19, sd + 'O', spl_pose(sd, 1.0)))
        keys += [(f0 + f, '%sD%d' % (sd, f), spl_pose(sd, cs(1 - (f - 19) / 17))) for f in (24, 28, 32)]
    return timed(keys, 72)


_SPL, _SPL_KEYS = spl_poses()
mv('ex-splinter-sit-ups', _SPL,
   ('Rückenlage auf der Matte, Beine gestreckt; Ellbogen 90° gebeugt neben dem Körper, Hände zeigen zur Decke.',
    {'L10': 'Der Rumpf richtet sich auf und dreht, das linke Knie zieht zur Brust.',
     'LO': 'Oben: Rumpf 70°, 40° nach links gedreht; der rechte Ellbogen trifft das linke Knie, der linke Arm schwingt '
           'hinter den Rumpf.',
     'LD28': 'Bein strecken, Rumpf ablegen.',
     'RO': 'Gespiegelt: linker Ellbogen zum rechten Knie.'},
    'Das gestreckte Bein bleibt am Boden.',
    'Schwung aus dem Nacken.'),
   seq_of(_SPL_KEYS),
   {'cam': [-2.6, -1.4, 1.10], 'target': [0.0, -0.35, 0.35], 'lens': 36},
   props=[mat(_SPL_B)], ground='floor', soll={'LO': {'knieL': (110, 3)}})


# ---------- #2477 Seil-Crunch im Stand ----------
# Stand mit dem Rücken zum Kabelturm (Rolle oben 220 cm, Fersen 50 cm davor), Sprunggelenke ±17,5 cm, Knie 15°. Das
# Seil hängt hinter dem Nacken (Pose-Punkt RP), die Enden laufen über die Schultern (SL/SR) zu den Händen (HL/HR) an der
# oberen Brust. Einrollen: Lende 20°, Brust 25°, Hüfte 15°. Gebaut mit Blick −y, dann tilt gz −90 (Blick −x, Turm +x).
def src_body(lean, lumb, thor):
    import messung
    from ablauf_gang import gs_pose
    from ablauf_lib import turn
    from ablauf_rotation import UPPER as RUP
    legs = {sd: ('g', 0.0, 0.0, 0.0, 0.0, OS1_FOOT, 10.0) for sd in 'LR'}

    def build(z):
        p = gs_pose(0.0, z, lean, legs, head=lean * 0.5)
        p = turn(p, RUP, lumb, 'x') if lumb else p
        return turn(p, UPPER, thor, 'x') if thor else p
    z = _bis(lambda z: messung.winkel(build(z), ROOT0)[0]['knieR'] - 15.0, 0.80, 1.00)
    return build(z)


def src_pose(e):
    from ablauf_carry import arm_exact
    from lib import chest_frame, fk, tilt
    e = round(e, 4)
    p = src_body(15.0 * e, 20.0 * e, 25.0 * e)
    O, u, n, x = chest_frame(p, ROOT0)
    for sd, sx in (('L', 1), ('R', -1)):
        S = joint(p, 'upperarm' + sd)
        t = [S[i] + 0.09 * n[i] - 0.06 * u[i] - sx * 0.07 * x[i] for i in range(3)]
        p = arm_exact(p, sd, t, [sx * 0.4 * x[i] - u[i] + 0.5 * n[i] for i in range(3)])
    p = tilt(p, gz=-90.0)
    f = fk(p, ROOT0)
    O, u, n, x = chest_frame(p, ROOT0)
    S = {sd: f['upperarm' + sd][0] for sd in 'LR'}
    m = [(S['L'][i] + S['R'][i]) / 2 for i in range(3)]
    pts = {'RP': [m[i] - 0.14 * n[i] + 0.10 * u[i] for i in range(3)]}
    for sd in 'LR':
        pts['S' + sd] = [S[sd][i] + 0.07 * u[i] - 0.01 * n[i] for i in range(3)]
        h0, h1 = f['hand' + sd]
        pts['H' + sd] = [h0[i] + 0.45 * (h1[i] - h0[i]) for i in range(3)]
    for k, v in pts.items():
        p.update({k + a: v[i] for i, a in enumerate('xyz')})
    return p


_SRC, _SRC_KEYS = _updown(src_pose, 29, 7, 41)
_SRC_ROLLE = (round(joint(_SRC['A'], 'shinR')[0] + 0.55, 3), 0.0, 2.20)
mv('ex-standing-rope-crunch', _SRC,
   ('Stand mit dem Rücken zum Kabelturm (Rolle oben, 220 cm), Fersen 50 cm davor und 35 cm auseinander, Knie 15°; das '
    'Seil hängt hinter dem Nacken, die Enden laufen über die Schultern, die Hände halten sie an der oberen Brust.',
    {'U12': 'Die Wirbelsäule beugt sich, die Hüfte beugt leicht.',
     'O': 'Unten: Lende 20°, Brust 25°, Hüfte 15° gebeugt; Hände 19 cm tiefer und weiter vorn; kurz halten.',
     'D52': 'Langsam aufrichten.'},
    'Knie 15°, Hände an der Brust.',
    'Mit den Armen ziehen; in die Knie gehen.'),
   seq_of(_SRC_KEYS),
   {'cam': [-3.0, -2.2, 1.40], 'target': [0.15, 0.0, 1.10], 'lens': 32},
   props=G.mit_seil(G.kabelturm(_SRC_ROLLE, 'links', 'p:RP', last=4),
                    round(math.dist(_SRC_ROLLE, (_SRC['A']['RPx'], _SRC['A']['RPy'], _SRC['A']['RPz'])), 4))
   + [{'t': 'line', 'from': 'p:' + a, 'to': 'p:' + b, 'r': 0.012, 'color': '#15171C'}
      for a, b in (('RP', 'SL'), ('SL', 'HL'), ('RP', 'SR'), ('SR', 'HR'))],
   ground='none', soll={'A': {'knieR': (15, 2)}, 'O': {'knieR': (15, 2)}})


# ---------- #2478 Seitliche Crunches im Stand ----------
# Stand, Sprunggelenke ±12,5 cm (stand_trunk); rechte Hand am Hinterkopf, Ellbogen seitlich; linker Arm hängt gestreckt.
# Seitliche Rumpfbeugung 25° nach rechts, der rechte Ellbogen sinkt zur Hüfte.
def _head_hand(p, sd):
    from ablauf_carry import arm_exact
    from lib import chest_frame, fk
    sx = 1 if sd == 'L' else -1
    fr = fk(p, ROOT0)
    h0, h1 = fr['head']
    O, u, n, x = chest_frame(p, ROOT0)
    t = [h0[i] + 0.35 * (h1[i] - h0[i]) - 0.09 * n[i] + sx * 0.02 * x[i] for i in range(3)]
    return arm_exact(p, sd, t, [sx * x[i] + 0.3 * u[i] for i in range(3)])


def ssc_pose(e):
    from ablauf_carry import _arm_len, arm_exact
    e = round(e, 4)
    p = _R['stand_trunk'](-25.0 * e, x=0.125, hz=0.935, head=0.0)
    p = _head_hand(p, 'R')
    S = joint(p, 'upperarmL')
    r = _arm_len('L') + 0.002
    tx = S[0] + 0.04
    return arm_exact(p, 'L', [tx, S[1], S[2] - math.sqrt(r * r - 0.04 ** 2)], [1.0, 0.3, 0.0])


_SSC, _SSC_KEYS = _updown(ssc_pose, 24, 0, 34)
mv('ex-standing-side-crunches', _SSC,
   ('Stand, Fersen 25 cm auseinander, Knie fast gestreckt; rechte Hand am Hinterkopf, Ellbogen seitlich; linker Arm '
    'hängt.',
    {'O': 'Seitliche Rumpfbeugung 25° nach rechts: der rechte Ellbogen sinkt zur Hüfte.',
     'D38': 'Aufrichten.'},
    'Becken, Beine.',
    'Vorbeugen; Becken kippt.'),
   seq_of(_SSC_KEYS),
   {'cam': [0.0, -3.4, 1.20], 'target': [0.0, 0.0, 1.05], 'lens': 32},
   soll={'A': {'knieR': (5, 4), 'becken_quer': (0, 2)}, 'O': {'becken_quer': (0, 2)}})


# ---------- #2479 Umgekehrter Crunch am Schlingentrainer ----------
# Hoher Stütz wie #2142 (ablauf_rotation.tx_plank), Fußrücken in den Schlaufen 30 cm über dem Boden (Sprunggelenke
# SRC_ANK), Anker 230 cm senkrecht darüber. Anziehen gerade: Becken und Beine beugen um die Lende (SRV_PHI), die
# Sprunggelenke pendeln SRV_SWING nach vorn auf dem Bogen um den Anker, die Knie beugen sich dabei.
SRV_ANK = 0.36
SRV_STRAP = 2.00
SRV_SWING = 0.58                               # Knie 120°, Hüfte 110° (Beschreibung 50 cm)
SRV_PHI = 64.0


def srv_plank(alpha):
    import ablauf_anti_extension as AE
    return AE.hands_flat(AE.pike(alpha, 0, head=90 - alpha + 12, ank=SRV_ANK, foot=_R['TX_FOOT']))


def srv_alpha():
    from lib import _blen
    L = _blen('upperarmR') + _blen('forearmR') - 2e-4
    return _bis(lambda m: math.dist(joint(srv_plank(m), 'upperarmR'), joint(srv_plank(m), 'handR')) - L, 0.0, 30.0)


SRV_ALPHA = 10.9593                            # srv_alpha(): Arme gestreckt, Schultern 59 cm


def srv_tuck(e, phi):
    from ablauf_lib import ankle_to, turn_about
    p0 = srv_plank(SRV_ALPHA)
    if e <= 0:
        return p0
    legs = ['root'] + [b + sd for sd in 'LR' for b in ('thigh', 'shin', 'foot')]
    p = turn_about(p0, legs, [1.0, 0.0, 0.0], phi * e)
    sw = SRV_SWING * e
    rise = SRV_STRAP - math.sqrt(SRV_STRAP ** 2 - sw ** 2)
    for sd, sx in (('L', 1), ('R', -1)):
        A0 = joint(p0, 'foot' + sd)
        p = ankle_to(p, sd, [A0[0], A0[1] - sw, A0[2] + rise], pole=[0.0, -1.0, -1.0])
        p['foot' + sd] = dir_to('foot' + sd, [0.0, 0.2, -1.0])
    return p


def srv_pose(e):
    return _R['tx_cradles'](srv_tuck(round(e, 4), SRV_PHI))


_SRV, _SRV_KEYS = _updown(srv_pose, 29, 0, 38)
SRV_ANCHOR = [0.0, _SRV['A']['CRy'], SRV_STRAP + _SRV['A']['CRz']]


def srv_props():
    ax, ay, az = SRV_ANCHOR
    out = [G.rohr([ax - 0.6, ay, az + 0.03], [ax + 0.6, ay, az + 0.03], 0.016, G.METALL, 0.8),
           G.rohr([ax, ay, az + 0.03], [ax, ay, az - 0.05], 0.012, G.SCHWARZ)]
    for sd in 'LR':
        out += [G.rohr([ax, ay, az - 0.05], 'p:C%sa' % sd, 0.008, G.SCHWARZ),
                G.rohr([ax, ay, az - 0.05], 'p:C%sb' % sd, 0.008, G.SCHWARZ),
                G.rohr('p:C%sa' % sd, 'p:C%sb' % sd, 0.022, '#1C1F26')]
    return out


mv('ex-suspended-reverse-crunch', _SRV,
   ('Hoher Stütz, Gesicht vom Anker weg, Hände flach unter den Schultern; Fußrücken in den Fußschlaufen 30 cm über '
    'dem Boden, Anker 230 cm senkrecht darüber; Körper gerade (Schultern 59 cm).',
    {'U12': 'Die Knie ziehen zur Brust, die Füße pendeln in den Schlaufen nach vorn.',
     'O': 'Hüfte 110°, Knie 120°; die Füße sind 58 cm nach vorn und 9 cm höher gependelt.',
     'D45': 'Die Beine strecken sich zurück.'},
    'Hände, Schultern, Arme gestreckt.',
    'Hände flach am Boden; Füße pendeln um den Anker.'),
   seq_of(_SRV_KEYS),
   {'cam': [-2.9, -1.6, 1.00], 'target': [0.0, -0.55, 0.45], 'lens': 32},
   props=srv_props(),
   soll={'A': {'ellbogenR': (3, 4), 'schulterR': (None, None, 59)},
         'O': {'knieR': (120, 3), 'huefteR': (110, 3), 'ellbogenR': (3, 4)}})


# ---------- #2480 Zehen tippen ----------
# Rückenlage, Arme neben dem Körper; Tischposition (Oberschenkel senkrecht, Knie 90°, Unterschenkel waagrecht). Ein Bein
# senkt sich bei gleichbleibendem Knie, bis die Zehen den Boden antippen (Oberschenkel TT_WORLD über dem Boden).
TT_FOOT = -30.0


def tt_pose(base, arms, world_r, world_l):
    from lib import fk
    p = roll_legs(base, 0.0, world=90.0, knee=90.0, foot=TT_FOOT)
    p = leg_set(p, 'R', world_r, 90.0, TT_FOOT)
    p = leg_set(p, 'L', world_l, 90.0, TT_FOOT)
    for sd in 'LR':
        for b in ('upperarm', 'forearm', 'hand'):
            p[b + sd] = arms[b + sd]
    return p


def tt_world(base, arms):
    from lib import fk
    return _bis(lambda w: fk(tt_pose(base, arms, w, 90.0), ROOT0)['footR'][1][2] - 0.025, 90.0, 20.0)


TT_WORLD = 40.72                               # tt_world(): Zehen tippen auf, Hüfte 41°
_TT_B = cf_base()
_TT_ARMS = arms_side(roll_legs(_TT_B, 0.0, world=90.0, knee=90.0, foot=TT_FOOT))
_TT = {'A': tt_pose(_TT_B, _TT_ARMS, 90.0, 90.0), 'R': tt_pose(_TT_B, _TT_ARMS, TT_WORLD, 90.0),
       'L': tt_pose(_TT_B, _TT_ARMS, 90.0, TT_WORLD)}
mv('ex-toe-taps', _TT,
   ('Rückenlage auf der Matte, Arme neben dem Körper; Oberschenkel senkrecht, Knie 90°, Unterschenkel waagrecht.',
    {'R': 'Das rechte Bein senkt sich mit gleichbleibendem Knie, bis die Zehen den Boden antippen (Hüfte 41°).',
     'L': 'Dasselbe links.'},
    'Rücken flach, linkes Bein in der Tischposition.',
    'Hohlkreuz; Knie strecken.'),
   [['A', 'R', 24], ['R', 'A', 24], ['A', 'L', 24], ['L', 'A', 24]],
   {'cam': [-2.6, -1.2, 1.10], 'target': [0.0, -0.45, 0.35], 'lens': 34},
   props=[mat(_TT_B)], ground='floor',
   soll={'A': {'knieR': (90, 2), 'huefteR': (90, 2)}, 'R': {'knieR': (90, 2), 'huefteR': (41, 2), 'huefteL': (90, 2)}})


# ---------- #2481 Zehen zur Stange ----------
# Wie #2436 (hp_pose, Hände 55 cm, Arme gestreckt): Hüfte 0 → 160°, Knie höchstens 10°, der Rumpf kippt 45° zurück;
# die Zehenspitzen kommen 5 cm an die Stangenmitte (Stange Ø 3,2 cm, Schuhspitze) zwischen den Händen.
def t2b_at(e):
    e = round(e, 4)
    return hp_pose(-45.0 * e, 160.0 * e, 10.0 * e, grip=0.55, foot=15.0)


def t2b_poses():
    keys = [(f, 'A' if f == 0 else 'U%d' % f, t2b_at(0.5 - 0.5 * math.cos(math.pi * f / 43)))
            for f in (0, 9, 18, 27, 35)]
    keys += [(43, 'O', t2b_at(1.0)), (48, 'O2', t2b_at(1.0))]
    keys += [(f, 'D%d' % f, t2b_at(0.5 + 0.5 * math.cos(math.pi * (f - 48) / 48))) for f in (58, 70, 82)]
    return timed(keys, 96)


_T2B, _T2B_KEYS = t2b_poses()
mv('ex-toes-to-bar', _T2B,
   ('Hang im Obergriff an der Klimmzugstange (225 cm), Hände 55 cm auseinander, Arme gestreckt, Schultern aktiv; '
    'Beine gestreckt geschlossen, Füße frei über dem Boden.',
    {'U18': 'Die gestreckten Beine heben, das Becken rollt ein, der Rumpf kippt zurück.',
     'O': 'Oben: Hüfte 160°, Knie 10°, Rumpf 45° zurück; die Zehen berühren die Stange zwischen den Händen.',
     'D70': 'Langsam senken, unten still hängen.'},
    'Arme gestreckt, Griff.',
    'Kein Schwung aus den Beinen, Arme nicht beugen.'),
   seq_of(_T2B_KEYS),
   {'cam': [-2.9, -2.0, 1.60], 'target': [0.0, -0.15, 1.55], 'lens': 32},
   props=G.klimmzugstange(0.0), ground='none',
   soll={'A': {'ellbogenR': (2, 3), 'knieR': (0, 3)},
         'O': {'ellbogenR': (2, 3), 'huefteR': (160, 3), 'knieR': (10, 3)}})


# ---------- #2482 Roll-out am Schlingentrainer ----------
# Stand hüftbreit, Körper gerade und geneigt (TRO_LEAN 20 → 45°): Beine und Rumpf in einer Linie über dem
# Sprunggelenk; die Fußballen bleiben am Boden, die Ferse hebt sich um die Neigung über 20° (Sprunggelenk bleibt 20°
# gebeugt). Arme fast gestreckt senkrecht zum Rumpf vor der Brust, öffnen sich auf Schulterhöhe, Hände 25 → 140 cm
# auseinander. Die Gurte laufen zum Anker 60 cm vor den Fußballen.
TRO_HX = 0.09
TRO_BETA = 14.4                                # Fuß flach: Sprunggelenk 8,8 cm, Zehengelenk 4,5 cm
TRO_ANCHOR_Z = 2.30


def tro_pose(e):
    from ablauf_carry import _arm_len, arm_exact
    from ablauf_lib import body
    from lib import fk
    e = round(e, 4)
    L = 20.0 + 25.0 * e
    lr = math.radians(L)
    br = math.radians(TRO_BETA + max(0.0, L - 20.0))
    ball_y = -0.173 * math.cos(math.radians(TRO_BETA))
    A = [0.0, ball_y + 0.173 * math.cos(br), 0.045 + 0.173 * math.sin(br)]
    leg = 0.45 + 0.402
    p = body((0.0, A[1] - leg * math.sin(lr), A[2] + leg * math.cos(lr)), L, head=L)
    for sd, sx in (('L', 1), ('R', -1)):
        H = joint(p, 'thigh' + sd)
        v = [sx * TRO_HX - H[0], A[1] - H[1], A[2] - H[2]]
        p['thigh' + sd] = dir_to('thigh' + sd, v)
        p['shin' + sd] = dir_to('shin' + sd, v)
        p['foot' + sd] = dir_to('foot' + sd, [0.0, ball_y - A[1], 0.045 - A[2]])
    an = fk(p, ROOT0)['shinR'][1]
    p.update(dy=p['dy'] + A[1] - an[1], dz=p['dz'] + A[2] - an[2])
    n = [0.0, -math.cos(lr), -math.sin(lr)]
    t = [0.0, -math.sin(lr), math.cos(lr)]
    sep = 0.25 + 1.15 * e
    for sd, sx in (('L', 1), ('R', -1)):
        S = joint(p, 'upperarm' + sd)
        r = _arm_len(sd) - 0.002
        th = math.asin(max(-1.0, min(1.0, (sep / 2 - abs(S[0])) / r)))
        d = [math.cos(th) * n[i] + (sx * math.sin(th) if i == 0 else 0.0) for i in range(3)]
        p = arm_exact(p, sd, [S[i] + r * d[i] for i in range(3)], [sx * 0.6 - 0.3 * t[0], -t[1], -t[2]])
    return p


_TRO, _TRO_KEYS = _updown(tro_pose, 38, 0, 48)
_TRO_BALL = -0.173 * math.cos(math.radians(TRO_BETA))
mv('ex-trx-roll-out', _TRO,
   ('Stand hüftbreit, Füße 60 cm hinter dem Ankerlot; Körper gerade, 20° nach vorn geneigt; Arme fast gestreckt vor '
    'der Brust, Hände an den Griffen 25 cm auseinander, Gurte gespannt.',
    {'U16': 'Der gerade Körper neigt sich nach vorn, die Arme öffnen sich seitlich.',
     'O': 'Unten: Körper 45° geneigt, Fersen leicht gehoben; Hände 140 cm auseinander auf Schulterhöhe.',
     'D58': 'Arme schließen, der Körper richtet sich bis 20° auf.'},
    'Körper gerade, Ellbogen fast gestreckt.',
    'Hüfte knickt; Hohlkreuz.'),
   seq_of(_TRO_KEYS),
   {'cam': [-1.8, -3.6, 1.60], 'target': [0.0, -0.70, 1.00], 'lens': 32},
   props=G.schlingentrainer([0.0, round(_TRO_BALL - 0.60, 3), TRO_ANCHOR_Z]), ground='none',
   soll={'A': {'rumpf': (20, 2), 'knieR': (0, 3), 'huefteR': (0, 3)},
         'O': {'rumpf': (45, 2), 'knieR': (0, 3), 'huefteR': (0, 3)}})


# ---------- #2483 Crunch mit angezogenen Beinen ----------
# Rückenlage, Oberschenkel senkrecht, Knie 100°, Unterschenkel fast waagrecht, das rechte Sprunggelenk liegt über dem
# linken (Unterschenkel zur Mitte, rechts 4 cm höher). Arme vor der Brust gekreuzt (bf_arms 0). Die Brustwirbelsäule
# rollt 35° ein (cf_curl), Becken und Beine bleiben.
TC_THOR = 35.0


def tc_legs(p):
    p = leg_set(leg_set(p, 'R', 90.0, 100.0, -60.0), 'L', 90.0, 100.0, -60.0)
    b = math.radians(-10.0)
    p['shinR'] = dir_to('shinR', [0.30, -math.cos(b), math.sin(b) + 0.015])
    p['shinL'] = dir_to('shinL', [-0.12, -math.cos(b), math.sin(b) - 0.065])
    return p


def tc_pose(base, e):
    e = round(e, 4)
    return bf_arms(tc_legs(cf_curl(base, 0.0, TC_THOR * e, head=10.0 * e)), 0.0)


_TC_B = cf_base()
_TC, _TC_KEYS = _updown(lambda e: tc_pose(_TC_B, e), 29, 7, 36)
mv('ex-tuck-crunch', _TC,
   ('Rückenlage auf der Matte, Oberschenkel senkrecht, Knie 100°, Unterschenkel fast waagrecht, rechtes Sprunggelenk '
    'über dem linken gekreuzt; Arme vor der Brust gekreuzt, Hände an den Schultern.',
    {'U12': 'Die Brustwirbelsäule rollt ein, die Schultern heben ab.',
     'O': 'Oben: Brust 35° eingerollt, Schultergelenke 24 cm über dem Boden; kurz halten.',
     'D50': 'Langsam ablegen.'},
    'Becken, Beine in der Tischposition.',
    'Am Kopf ziehen; Beine schwingen.'),
   seq_of(_TC_KEYS),
   {'cam': [-2.6, -1.2, 1.10], 'target': [0.0, -0.40, 0.35], 'lens': 34},
   props=[mat(_TC_B)], ground='floor',
   soll={'A': {'knieR': (100, 4), 'knieL': (100, 4), 'huefteR': (90, 2)}, 'O': {'knieR': (100, 4)}})


# ---------- #2484 W-Heben ----------
# Rückenlage, Arme neben dem Körper, Beine gestreckt geschlossen. Die Füße zeichnen ein W: senkrecht → 30° nach rechts
# geneigt (Becken dreht 20° mit) → Mitte unten (Hüfte 30°) → links wie rechts → senkrecht, danach rückwärts.
WR_LEGS = [b + s for s in 'LR' for b in ('thigh', 'shin', 'foot')]


def wr_pose(base, arms, world, side):
    """side: +1 rechts, −1 links, 0 Mitte (Neigung 30°, Becken 20°)."""
    from ablauf_lib import turn
    p = roll_legs(base, 0.0, world=world, knee=0.0, foot=-60.0)
    if side:
        p = turn(p, ['root'] + WR_LEGS, WR_SIGN * side * 20.0, 'y')
        p = turn(p, WR_LEGS, WR_SIGN * side * 10.0, 'y')
    for sd in 'LR':
        for b in ('upperarm', 'forearm', 'hand'):
            p[b + sd] = arms[b + sd]
    return p


WR_SIGN = -1.0                                 # + = Beine nach rechts (−x)


_WR_B = cf_base()
_WR_ARMS = arms_side(roll_legs(_WR_B, 0.0, world=90.0, knee=0.0, foot=-60.0))
_WR = {'A': wr_pose(_WR_B, _WR_ARMS, 90.0, 0), 'R': wr_pose(_WR_B, _WR_ARMS, 90.0, 1),
       'M': wr_pose(_WR_B, _WR_ARMS, 30.0, 0), 'L': wr_pose(_WR_B, _WR_ARMS, 90.0, -1)}
mv('ex-w-raise', _WR,
   ('Rückenlage auf der Matte, Arme neben dem Körper; Beine gestreckt, geschlossen und senkrecht.',
    {'R': 'Die Beine neigen sich 30° nach rechts, das Becken dreht 20° mit (Füße 85 cm hoch).',
     'M': 'Über die Mitte nach unten: Hüfte 30°, Füße 50 cm hoch.',
     'L': 'Zur linken Seite hoch, gespiegelt; danach senkrecht und dieselbe Linie rückwärts.'},
    'Schultern und Arme am Boden, Beine gestreckt.',
    'Knie beugen; Schultern heben ab.'),
   [['A', 'R', 24], ['R', 'M', 24], ['M', 'L', 24], ['L', 'A', 24],
    ['A', 'L', 12], ['L', 'M', 12], ['M', 'R', 12], ['R', 'A', 12]],
   {'cam': [-1.6, -3.0, 1.30], 'target': [0.0, -0.40, 0.45], 'lens': 32},
   props=[mat(_WR_B)], ground='floor',
   soll={'A': {'huefteR': (90, 2), 'knieR': (0, 3)}, 'R': {'becken_quer': (-20, 3)}, 'M': {'huefteR': (30, 2)}})


# ---------- #2485 Crunch mit Gewicht ----------
# Rückenlage, Waden auf der Flachbank (Polster 44 cm, quer), Hüfte 90°, Knie WCR_KNEE. Medizinball (Ø 30 cm) mit
# beiden Händen auf dem Brustbein (Mitte WCR_OFF über dem Brustrahmen), Ellbogen seitlich unten. Die Brustwirbelsäule
# rollt 35° ein (cf_curl), der Ball geht mit der Brust.
WCR_OFF = 0.2049                               # Ballmitte 30 cm über dem Boden
WCR_KNEE = 100.0                               # Waden liegen auf dem Polster


def wcr_pose(base, e):
    from ablauf_carry import arm_exact
    from lib import chest_frame
    e = round(e, 4)
    p = cf_curl(base, 0.0, 35.0 * e, head=10.0 * e)
    p = leg_set(leg_set(p, 'R', 90.0, WCR_KNEE, -70.0), 'L', 90.0, WCR_KNEE, -70.0)
    O, u, n, x = chest_frame(p, ROOT0)
    C = [O[i] + WCR_OFF * n[i] for i in range(3)]
    for sd, sx in (('L', 1), ('R', -1)):
        p = arm_exact(p, sd, [C[i] + sx * 0.14 * x[i] for i in range(3)], [sx * 0.3 * x[i] - n[i] for i in range(3)])
    p.update(BALLx=C[0], BALLy=C[1], BALLz=C[2])
    return p


_WCR_B = cf_base()
_WCR, _WCR_KEYS = _updown(lambda e: wcr_pose(_WCR_B, e), 29, 7, 36)
mv('ex-weighted-crunches', _WCR,
   ('Rückenlage auf der Matte, Waden auf der quer stehenden Flachbank, Oberschenkel senkrecht; Medizinball mit beiden '
    'Händen auf dem Brustbein, Ellbogen seitlich unten.',
    {'U12': 'Ausatmen, die Brustwirbelsäule rollt ein, der Ball steigt mit der Brust.',
     'O': 'Oben: Brust 35° eingerollt, Schultergelenke 24 cm über dem Boden; kurz halten.',
     'D50': 'Langsam ablegen.'},
    'Becken, Beine auf der Bank, Ball an der Brust.',
    'Mit dem Ball nach vorn stoßen; Nacken ziehen.'),
   seq_of(_WCR_KEYS),
   {'cam': [-2.6, -1.2, 1.10], 'target': [0.0, -0.40, 0.35], 'lens': 34},
   props=[mat(_WCR_B)] + G.flachbank(0.0, -0.75, laengs='x')
   + [{'t': 'ball', 'r': 0.15, 'pt': 'BALL', 'color': '#3A3F4A'}], ground='floor',
   soll={'A': {'huefteR': (90, 2), 'knieR': (100, 2)}, 'O': {'knieR': (100, 2)}})


# ---------- #2486 Sit-up mit Bändern auf der Negativbank ----------
# Negativbank −15° (ng_base, Beine an den Rollen), Rumpf gerade (nc_pose ohne Einrollen der Brust), Hände an den
# Schlüsselbeinen; die Bänder laufen von den Griffen an den Schultern vorbei zum Bankfuß am Kopfende (WSB_FOOT).
# Aufsitzen um die Hüftgelenke, bis die Linie Hüfte–Schulter senkrecht steht.
def wsb_pose(base, theta):
    from ablauf_carry import arm_exact
    from ablauf_chest_fly import lean_for
    from ablauf_lib import body
    from lib import chest_frame, fk
    ln = lean_for(-90.0 - 15.0 + theta)
    p = body((0.0, 0.0, 1.0), ln, head=ln)
    hb, h = joint(base, 'thighR'), joint(p, 'thighR')
    for i, k in enumerate(('dx', 'dy', 'dz')):
        p[k] += hb[i] - h[i]
    for b in ('thigh', 'shin', 'foot'):
        for sd in 'LR':
            p[b + sd] = base[b + sd]
    O, u, n, x = chest_frame(p, ROOT0)
    for sd, sx in (('L', 1), ('R', -1)):
        S = joint(p, 'upperarm' + sd)
        t = [S[i] + 0.09 * n[i] - sx * 0.07 * x[i] - 0.01 * u[i] for i in range(3)]
        p = arm_exact(p, sd, t, [sx * 0.5 * x[i] - u[i] + 0.3 * n[i] for i in range(3)])
    f = fk(p, ROOT0)
    for sd in 'LR':
        h0, h1 = f['hand' + sd]
        p.update({'H%s%s' % (sd, a): h0[i] + 0.45 * (h1[i] - h0[i]) for i, a in enumerate('xyz')})
    return p


WSB_TOP = 105.0                                # Linie Hüfte–Schulter senkrecht
WSB_FOOT = (0.18, 0.85, 0.06)                  # Bandschlaufe am Bankfuß (Kopfende), je Seite ±x
_WSB_B, _WSB_PV, _WSB_RO = ng_base()
_WSB, _WSB_KEYS = _updown(lambda e: wsb_pose(_WSB_B, round(WSB_TOP * e, 3)), 34, 19, 34)
mv('ex-weighted-sit-ups-with-bands', _WSB,
   ('Rückenlage auf der Negativbank (−15°, Kopf tiefer), Beine an den Rollen; Griffe an den Schlüsselbeinen, '
    'Handflächen zum Körper; die Bänder laufen an den Schultern vorbei zum Bankfuß am Kopfende.',
    {'U14': 'Der Rumpf richtet sich auf, die Bänder dehnen sich.',
     'O': 'Oben: Rumpf senkrecht, Hüfte 90°; halten.',
     'D67': 'Langsam zurück, bis der Rücken auf dem Polster liegt.'},
    'Hände an den Schlüsselbeinen, Beine an den Rollen.',
    'Schwung; Hände lösen sich vom Körper.'),
   seq_of(_WSB_KEYS),
   {'cam': [-2.7, -0.4, 1.30], 'target': [0.0, 0.20, 0.75], 'lens': 34},
   props=G.hantelbank(-15, 0.0, _WSB_PV, rollen=_WSB_RO)
   + [G.rohr('p:H%s' % sd, [sx * WSB_FOOT[0], WSB_FOOT[1], WSB_FOOT[2]], 0.011, '#C8283A')
      for sd, sx in (('L', 1), ('R', -1))],
   soll={'A': {'huefteR': (15, 3)}, 'O': {'huefteR': (90, 3)}})


# ---------- #2487 Wind Sprints im Hang ----------
# Hang im Obergriff 55 cm (hang_base), Arme und Beine gestreckt. Abwechselnd zieht ein Knie schnell hoch: Hüfte und
# Knie 0 → 110° (Unterschenkel senkrecht unter dem Knie), in 0,3 s hoch und 0,3 s zurück.
def ws_pose(sd, e):
    p = dict(_WS_BASE)
    a = math.radians(110.0 * e)
    br = math.radians(0.0)
    sx = 1 if sd == 'L' else -1
    p['thigh' + sd] = dir_to('thigh' + sd, [sx * 0.02, -math.sin(a), -math.cos(a)])
    p['shin' + sd] = dir_to('shin' + sd, [sx * 0.02, -math.sin(br), -math.cos(br)])
    cr = math.radians(20.0)
    p['foot' + sd] = dir_to('foot' + sd, [0.0, -math.sin(cr), -math.cos(cr)])
    return p


_WS_BASE = hang_legs(hang_base(0.55), 0.0, 0.0, 0.0, foot=20.0)
_WS = {'A': _WS_BASE, 'R': ws_pose('R', 1.0), 'L': ws_pose('L', 1.0)}
mv('ex-wind-sprints', _WS,
   ('Hang im Obergriff an der Klimmzugstange (225 cm), Hände 55 cm auseinander, Arme und Beine gestreckt, Füße frei '
    'über dem Boden.',
    {'R': 'Rechtes Knie schnell hoch: Hüfte und Knie 110°, Knie 42 cm vor der Hüfte; sofort zurück.',
     'L': 'Gespiegelt links.'},
    'Arme gestreckt, Rumpf ruhig, kein Pendeln.',
    'Schwung aus dem Oberkörper.'),
   [['A', 'R', 7], ['R', 'A', 7], ['A', 'L', 8], ['L', 'A', 7]] * 4,
   {'cam': [-2.9, -2.0, 1.50], 'target': [0.0, -0.10, 1.35], 'lens': 32},
   props=G.klimmzugstange(0.0), ground='none',
   soll={'A': {'ellbogenR': (3, 3), 'knieR': (0, 3)}, 'R': {'huefteR': (110, 3), 'knieR': (110, 3), 'knieL': (0, 3)}})
