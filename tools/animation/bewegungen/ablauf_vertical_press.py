"""Neubau nach den Bewegungsabläufen (Epic #1861), Muster vertical_press (Drücken nach oben, ab #3354). Helfer
anderer Ablauf-Module kommen über _load (nur Funktionen und Konstanten, ohne deren Posen zu rechnen)."""
import math

import geraete as G
from ablauf_lib import ROOT0, dir_to, joint
from lib import fk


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
    _finish(M[mid])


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
HPR = _load('ablauf_horizontal_press')


def _finish(m):
    """Wie am Ende von ablauf_horizontal_press: Beine nicht um die eigene Achse gerollt, Sohle 4,3 cm (Sprunggelenk am
    Modell 4,5 statt 8,8 cm über der Sohle), Bildausschnitt näher heran, Fluss ohne Halt an Zwischenposen. Läuft in mv, damit angehängte Bewegungen es
    auch bekommen."""
    HPR['legs_untwisted'](m)
    m['sole'] = 0.043
    HPR['bildausschnitt'](m)
    m['fluss'] = True                             # ohne Halt durch die Zwischenposen (render.py)


# ---------- #3354 Schulterdrücken am Kabelzug im Wechsel ----------
# Doppelkabelzug, Rollen tief (10 cm), Stand mittig auf der Rollenlinie, Füße hüftbreit, Knie 5°. Unten Oberarme 45°
# unter der Waagerechten seitlich, Unterarme senkrecht, Griffe 156 cm (Ellbogen unter den Händen); oben Arm gestreckt,
# Griff 205 cm, 12,5 cm neben der Mitte (Hände 25 cm auseinander wie beim beidarmigen Drücken). Erst rechts, dann links.
ACS_FEET = {'L': (0.12, 0.0), 'R': (-0.12, 0.0)}
ACS_DOWN = 20.0                                  # Oberarm unten unter der Waagerechten
ACS_TOP_X, ACS_REACH = 0.125, 0.995          # oben 99,5 % der Armlänge (Ellbogen ~10°)
ACS_FWD = 0.03                                   # Griffe 3 cm vor den Schultergelenken


def acs_body():
    return CX['stand'](0.0, ACS_FEET, 5.0)


def acs_ends(p, sd):
    sx = 1 if sd == 'L' else -1
    S = joint(p, 'upperarm' + sd)
    l1 = CX['_blen']('upperarm' + sd)
    l2 = CX['_blen']('forearm' + sd) + 0.45 * CX['_blen']('hand' + sd)
    a = math.radians(ACS_DOWN)
    E = [S[0] + sx * l1 * math.cos(a), S[1] - ACS_FWD, S[2] - l1 * math.sin(a)]
    E[0] = S[0] + sx * math.sqrt(l1 * l1 - ACS_FWD ** 2) * math.cos(a)
    low = [E[0], E[1], E[2] + l2 - 1e-4]
    L = CA['_arm_len'](sd) * ACS_REACH
    dx = sx * ACS_TOP_X - S[0]
    top = [sx * ACS_TOP_X, S[1] - ACS_FWD, S[2] + math.sqrt(L * L - dx * dx - ACS_FWD ** 2)]
    return low, top


def acs_pose(eL, eR):
    p = acs_body()
    for sd, sx, e in (('L', 1, eL), ('R', -1, eR)):
        low, top = acs_ends(p, sd)
        t = [low[i] + (top[i] - low[i]) * e for i in range(3)]
        p = CA['arm_exact'](p, sd, t, [sx * 1.0, -0.15, -0.6])
    return p


def _acs_keys():
    keys, c = [(0, 'A', acs_pose(0, 0))], lambda f, n: 0.5 - 0.5 * math.cos(math.pi * f / n)
    for t0, name, sd in ((0, 'R', 'R'), (60, 'L', 'L')):
        for f in range(5, 24, 5):
            e = c(f, 24)
            keys.append((t0 + f, 'U%s%d' % (name, f), acs_pose(e if sd == 'L' else 0, e if sd == 'R' else 0)))
        keys.append((t0 + 24, name, acs_pose(1 if sd == 'L' else 0, 1 if sd == 'R' else 0)))
        for f in range(6, 36, 6):
            e = 1 - c(f, 36)
            keys.append((t0 + 24 + f, 'D%s%d' % (name, f), acs_pose(e if sd == 'L' else 0, e if sd == 'R' else 0)))
        if t0 == 0:
            keys.append((60, 'B', acs_pose(0, 0)))
    return timed(keys, 120)


_ACS, _ACS_KEYS = _acs_keys()
mv('ex-alternating-cable-shoulder-press', _ACS,
   ('Doppelkabelzug, Rollen tief (10 cm), Einhandgriffe; Stand mittig zwischen den Türmen, Füße hüftbreit, Knie 5°; '
    'Griffe neben den Schultern (166 cm), Oberarme 20° unter der Waagerechten seitlich, Ellbogen unter den Händen.',
    {'R': 'Rechts: Griff schräg nach innen oben bis 205 cm, Arm gestreckt; links bleibt an der Schulter.',
     'B': 'Rechts zurück an die Schulter.',
     'L': 'Links: Griff nach innen oben bis 205 cm, rechts bleibt an der Schulter.'},
    'Rumpf, der andere Griff.',
    'Seitneigen.'),
   seq_of(_ACS_KEYS),
   {'cam': [0.9, -3.2, 1.50], 'target': [0.0, 0.0, 1.30], 'lens': 30},
   props=CX['cable_props'](acs_pose(0, 0), 0.10, 0.0))


# ---------- #3355 Kettlebell-Drücken im Wechsel ----------
# Stand hüftbreit (Sprunggelenke 15 cm neben der Mitte, Fußspitzen 15° außen, Knie 4°), zwei 16-kg-Kettlebells im
# Rack (Griffe 141 cm vor der Brust, Kugeln außen auf den Unterarmen). Rechts drücken wie beim Clean and Press
# (#2283): die Kugel dreht außen um den Unterarm nach hinten, Arm gestreckt neben dem Ohr (Griff 205 cm); zurück ins
# Rack, dann links. Die ruhende Kettlebell bleibt im Rack.
AKP_X, AKP_OUT, AKP_KNEE = 0.15, 15.0, 4.0


def akp_rack():
    return OL['kp_both'](OL['st_body'](AKP_KNEE, 0.0, AKP_X, AKP_OUT), OL['kb_rack_arm'])


def akp_side(sd, t0):
    """Schlüssel einer Seite ab Bild t0: 1,0 s hoch, 2,0 s zurück."""
    R = akp_rack()
    sx = 1 if sd == 'L' else -1
    M1, M2, O = (OL['kb_up_arm'](R, sd, u) for u in (0.15, 0.35, 0.70))
    X = OL['lerp_pose'](R, M1, 0.5)
    X['KB%sx' % sd] += sx * OL['KP_SWING']
    return [(t0, 'R' + sd, R), (t0 + 6, 'X' + sd, X), (t0 + 12, 'M' + sd, M1), (t0 + 18, 'N' + sd, M2),
            (t0 + 24, 'O' + sd, O), (t0 + 36, 'P' + sd, M2), (t0 + 48, 'Q' + sd, M1), (t0 + 60, 'Y' + sd, X)]


_AKP, _AKP_KEYS = timed(akp_side('R', 0) + akp_side('L', 72), 144)
mv('ex-alternating-kettlebell-press', _AKP,
   ('Stand hüftbreit (Sprunggelenke 30 cm auseinander, Fußspitzen 15° außen), Knie 4°; zwei Kettlebells 16 kg im '
    'Rack: Griffe 141 cm vor der Brust, 15 cm auseinander, Kugeln außen auf den Unterarmen, Ellbogen an den Rippen.',
    {'XR': 'Rechts drücken: der Ellbogen löst sich von den Rippen, die Kugel dreht außen um den Unterarm nach hinten.',
     'OR': 'Arm gestreckt neben dem Ohr, Griff 205 cm, Kugel hinten auf dem Unterarm.',
     'QR': 'Langsam zurück ins Rack (2 s).',
     'OL': 'Dann links genauso; die rechte bleibt im Rack.'},
    'Ruhende Kettlebell im Rack, Rumpf, Beine.',
    'Seitneigen; Hohlkreuz.'),
   seq_of(_AKP_KEYS),
   {'cam': [-0.9, -3.4, 1.50], 'target': [0.0, 0.0, 1.20], 'lens': 32},
   props=OL['kb_rack_props']('L', OL['KB_YELLOW']) + OL['kb_rack_props']('R', OL['KB_YELLOW']),
   soll={'RR': {'griffR': {'xyz': (None, None, 141), 'tol': 3}},
         'OR': {'ellbogenR': (0, 4), 'griffR': {'xyz': (None, None, 205), 'tol': 3}},
         'OL': {'ellbogenL': (0, 4), 'griffL': {'xyz': (None, None, 205), 'tol': 3}}})


# ---------- #3356 Anti-Gravity Press ----------
# Bäuchlings auf der umgedrehten Hantelbank 45° wie #2606 (HP ics_body: Brust auf der Lehne, Kinn über der Oberkante,
# Füße breit hinter der Bank, Knie 20°). Leichte Langhantel im Obergriff 50 cm (Griffmitten ±25 cm). Unten liegt die
# Stange vor dem Kopf unter dem Kinn: 25 cm vor den Schultergelenken in Lehnenrichtung und 15 cm zur Lehnenseite
# (Ellbogen 120°). Gedrückt wird gerade in Verlängerung der Lehne (45° nach vorn oben), bis die Arme gestreckt sind.
AGP_DEG = 45
AGP_GX = 0.25
AGP_A = math.radians(AGP_DEG)
AGP_U = (0.0, -math.cos(AGP_A), math.sin(AGP_A))        # entlang der Lehne nach vorn oben
AGP_N = (0.0, -math.sin(AGP_A), -math.cos(AGP_A))       # von der Brust zur Lehnenseite
AGP_LOW = (0.25, 0.15)                                  # unten: entlang, zur Lehnenseite (Ellbogen 120°)
AGP_TOP = 0.604195                                      # _bis: beide Arme gestreckt
AGP_TOP_DX = 0.003535                                   # _bis: linker Arm etwas länger, Stangenmitte nach links


def agp_bar(p, e):
    """Stangenmitte: e = 0 unten unter dem Kinn, 1 oben gestreckt."""
    SR, SL = joint(p, 'upperarmR'), joint(p, 'upperarmL')
    mid = [(SR[i] + SL[i]) / 2 for i in range(3)]
    low = [mid[i] + AGP_LOW[0] * AGP_U[i] + AGP_LOW[1] * AGP_N[i] for i in range(3)]
    low[0] = 0.0
    top = [mid[i] + AGP_TOP * AGP_U[i] for i in range(3)]
    top[0] = mid[0] + AGP_TOP_DX
    return [low[i] + (top[i] - low[i]) * e for i in range(3)]


def agp_pose(e):
    e = round(e, 4)
    p = HP['ics_body'](AGP_DEG)
    bar = agp_bar(p, e)
    for sd, sx in (('R', -1), ('L', 1)):
        p = CA['arm_exact'](p, sd, [bar[0] + sx * AGP_GX, bar[1], bar[2]], [sx * 0.4, 0.3, -0.5])
    return dict(p, BBx=bar[0], BBy=bar[1], BBz=bar[2])


_AGP, _AGP_KEYS = _updown(agp_pose, 29, 10, 38)
mv('ex-anti-gravity-press', _AGP,
   ('Hantelbank umgedreht, Lehne 45°; bäuchlings, Brust auf der Lehne, Kinn über der Oberkante; Füße breit am Boden '
    'hinter der Bank, Knie 20°; leichte Langhantel im Obergriff 50 cm, Stange vor dem Kopf unter dem Kinn, '
    'Ellbogen 120°.',
    {'O': 'Drücken: Arme strecken in Verlängerung der Lehne nach vorn oben, die Stange geht gerade 45° schräg hoch '
          'bis 60 cm vor die Schultergelenke; kurz halten.',
     'D47': 'Zurück unter das Kinn.'},
    'Brust auf der Lehne, Kopf.',
    'Kopf hebt; Brust löst sich von der Lehne.'),
   seq_of(_AGP_KEYS),
   {'cam': [-2.4, -1.2, 1.30], 'target': [0.0, -0.45, 1.05], 'lens': 32},
   props=[HP['_spiegel'](o) for o in G.hantelbank(AGP_DEG, 0.0, (-HP['ICS_PIVOT_Y'], 0.44))] + G.langhantel('BB'),
   soll={'A': {'ellbogenR': (120, 6)}, 'O': {'ellbogenR': (0, 5), 'ellbogenL': (0, 5)}})


# ---------- #3357 Arnold Press sitzend ----------
# Hantelbank mit Lehne 85° (sit85: Schultergelenke 104 cm, Knie 90°), zwei 12-kg-Kurzhanteln (32 cm). Anfang: Griffe vor
# dem Gesicht auf 125 cm, Hantelachsen quer, innere Köpfe 4 cm auseinander, Handflächen zum Gesicht, Unterarme
# senkrecht, Ellbogen vorn. Beim Drücken schwenken die Ellbogen nach außen, die Unterarme drehen 180° (Handflächen nach
# vorn); oben Ellbogen 10°, Griffe 2,5 cm außerhalb der Schultergelenke.
ASP_LEN, ASP_HEAD, ASP_RHEAD = 0.32, 0.10, 0.06
ASP_X0 = 0.02 + ASP_LEN / 2                # Griffmitte unten: innere Köpfe 4 cm auseinander
ASP_Z0 = 1.25
ASP_TOP_ELBOW = 10.0


def asp_body():
    return CX['sit85']()


def asp_ends(p):
    """{sd: (Griff unten, Griff oben)}: unten Unterarm senkrecht, oben Ellbogen 10° über dem Schultergelenk."""
    from lib import _blen
    out = {}
    for sd, sx in (('L', 1), ('R', -1)):
        S = joint(p, 'upperarm' + sd)
        l1, l2 = _blen('upperarm' + sd), _blen('forearm' + sd) + 0.45 * _blen('hand' + sd)
        ez = ASP_Z0 - l2
        dx = sx * ASP_X0 - S[0]
        y0 = S[1] - math.sqrt(l1 * l1 - (ez - S[2]) ** 2 - dx * dx)
        c = math.cos(math.radians(ASP_TOP_ELBOW))
        d = math.sqrt(l1 * l1 + l2 * l2 + 2 * l1 * l2 * c) - 1e-4
        tx, ty = S[0] + sx * 0.025, S[1] - 0.04      # etwas außerhalb: innere Köpfe oben 6 cm auseinander
        top = [tx, ty, S[2] + math.sqrt(d * d - (tx - S[0]) ** 2 - (ty - S[1]) ** 2)]
        out[sd] = ([sx * ASP_X0, y0, ASP_Z0], top)
    return out


def _asp_s(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3 - 2 * t)


def asp_arms(p, ends, e):
    """e = 0 unten (Handflächen zum Gesicht) … 1 oben (Handflächen nach vorn)."""
    for sd, sx in (('L', 1), ('R', -1)):
        lo, hi = ends[sd]
        S = joint(p, 'upperarm' + sd)
        bulge = 0.10 * math.sin(math.pi * min(e / 0.8, 1.0))              # Spirale: nach außen über die Mitte
        g = [lo[0] + (hi[0] - lo[0]) * e + sx * bulge,
             lo[1] + (hi[1] - lo[1]) * _asp_s(e / 0.7),
             lo[2] + (hi[2] - lo[2]) * e]
        w = _asp_s(e / 0.6)                                                  # Ellbogen schwenken nach außen
        pole = [sx * w, -(1 - w), -0.4 * (1 - w) - 0.2 * w]
        p = CA['arm_exact'](p, sd, g, pole)
        r = math.pi * _asp_s(e / 0.9)                                        # Drehung über den ganzen Weg
        palm = (sx * math.sin(r), math.cos(r), 0.0)                          # +y = zum Gesicht, außen herum
        want = (math.cos(r), -sx * math.sin(r), 0.0)
        p = HPR['dbb_grip'](p, sd, want, palm)
    return p


def asp_props(p):
    out = G.hantelbank(85, 15, (0.0, 0.44))
    for sd in 'LR':
        out += CA['db_in_hand'](sd, total=ASP_LEN, head=ASP_HEAD, r_head=ASP_RHEAD)
    return out


_ASP_P = asp_body()
ASP_ENDS = asp_ends(_ASP_P)


def asp_pose(e):
    return asp_arms(_ASP_P, ASP_ENDS, round(e, 4))


_ASP, _ASP_KEYS = _updown(asp_pose, 34, 7, 45)
mv('ex-arnold-shoulder-press', _ASP,
   ('Sitz auf der Hantelbank, Lehne 85°, Rücken an der Lehne, Füße flach, Knie 90°; zwei 12-kg-Kurzhanteln vor dem '
    'Gesicht auf Kinnhöhe (125 cm), Hantelachsen quer, innere Köpfe 4 cm auseinander, Handflächen zum Gesicht; '
    'Unterarme senkrecht, Ellbogen vor dem Körper.',
    {'O': 'Drücken: Ellbogen schwenken nach außen, Unterarme drehen 180°, Handflächen nach vorn; Griffe über den '
          'Schultern auf 165 cm, Ellbogen 10°.',
     'O2': 'Oben kurz halten, nicht durchstrecken.',
     'D59': 'Zurück: senken, Ellbogen schwenken nach vorn, Handflächen drehen zum Gesicht.'},
    'Rücken an der Lehne, Beine.',
    'Durchstrecken; Drehung erst oben.'),
   seq_of(_ASP_KEYS),
   {'cam': [-1.4, -2.42, 1.30], 'target': [0.0, -0.10, 1.15], 'lens': 32},
   props=asp_props(_ASP_P),
   soll={'A': {'griffR': {'xyz': (None, None, 125), 'tol': 3}, 'knieR': (90, 3)},
         'O': {'ellbogenR': (10, 3), 'ellbogenL': (10, 3)}})


# ---------- #3358 Arnold Press ----------
# Hantelbank Lehne 85° (wie ex-seated-cable-chest-fly), zwei 12-kg-Kurzhanteln (34 cm). Unten vor dem Gesicht, Hantelachse
# quer, Handflächen zum Gesicht, Ellbogen vor dem Körper; beim Drücken schwenken die Ellbogen nach außen, die Unterarme
# drehen 180°, oben Handflächen nach vorn, Arme gestreckt über den Schultern.
ARN_LEN, ARN_HEAD, ARN_RHEAD = 0.34, 0.10, 0.06
ARN_LOW_X = 0.02 + ARN_LEN / 2           # innere Köpfe 4 cm auseinander
ARN_LOW_Z, ARN_LOW_Y = 1.25, -0.30
ARN_TOP_X = 0.20                         # innere Köpfe oben 6 cm auseinander
ARN_ELBOW_X = 0.13
_ARN_P = CX['sit85']()


def arn_top(sd):
    sx = 1 if sd == 'L' else -1
    S = joint(_ARN_P, 'upperarm' + sd)
    L = CA['_arm_len'](sd) - 1e-4
    dx, dy = sx * ARN_TOP_X - S[0], -0.02 - S[1]
    return [sx * ARN_TOP_X, -0.02, S[2] + math.sqrt(L * L - dx * dx - dy * dy)]


def arn_arm(p, sd, e):
    """e = 0 unten (vor dem Gesicht), 1 oben (gestreckt)."""
    sx = 1 if sd == 'L' else -1
    top = arn_top(sd)
    c = 0.5 - 0.5 * math.cos(math.pi * e)
    x = ARN_LOW_X + (ARN_TOP_X - ARN_LOW_X) * c + 0.06 * math.sin(math.pi * e)
    t = [sx * x, ARN_LOW_Y + (top[1] - ARN_LOW_Y) * min(1.0, 1.4 * c), ARN_LOW_Z + (top[2] - ARN_LOW_Z) * c]
    S = joint(p, 'upperarm' + sd)
    a = math.pi / 2 * min(1.0, 1.5 * c)                    # Ellbogen: vorn → seitlich
    if e == 0:
        pole = [sx * ARN_ELBOW_X - S[0], -1.0, -0.9]
    else:
        pole = [sx * math.sin(a) + (1 - math.sin(a)) * (sx * ARN_ELBOW_X - S[0]), -math.cos(a), -0.9 * math.cos(a) - 0.2]
    p = CA['arm_exact'](p, sd, t, pole)
    r = math.pi * c                                        # Handfläche: zum Gesicht → außen → vorn
    palm = (sx * math.sin(r), math.cos(r), 0.0)
    want = (abs(math.cos(r)), math.sin(r), 0.0) if abs(math.cos(r)) > 0.05 else (0.0, 1.0, 0.0)
    return HPR['dbb_grip'](p, sd, want, palm)


def arn_pose(e):
    e = round(e, 4)
    p = _ARN_P
    for sd in 'LR':
        p = arn_arm(p, sd, e)
    return p


def arn_props():
    out = G.hantelbank(85, 15, (0.0, 0.44))
    for sd in 'LR':
        out += CA['db_in_hand'](sd, total=ARN_LEN, head=ARN_HEAD, r_head=ARN_RHEAD)
    return out


_ARN, _ARN_KEYS = _updown(arn_pose, 34, 7, 45)
mv('ex-arnold', _ARN,
   ('Sitz auf der Hantelbank (Lehne 85°, Sitz 15°), Rücken an der Lehne, Füße flach, Knie 90°; zwei Kurzhanteln '
    '(12 kg, 34 cm) vor dem Gesicht auf Kinnhöhe (Griffmitten 125 cm, 38 cm auseinander, 25 cm vor den '
    'Schultergelenken), Hantelachse quer, Handflächen zum Gesicht; Ellbogen vor dem Körper, 34 cm auseinander, '
    'Unterarme senkrecht.',
    {'O': 'Öffnen und Drücken: Ellbogen schwenken nach außen, Unterarme drehen 180°, Handflächen nach vorn; Hanteln '
          'steigen 125 → 165 cm bis über die Schultern, Arme gestreckt, Griffmitten 40 cm auseinander.',
     'O2': 'Oben kurz halten.',
     'D': 'Zurück: Hanteln senken, Ellbogen schwenken nach vorn, Handflächen drehen zum Gesicht.'},
    'Rücken an der Lehne, Beine.', 'Gesäß im Sitz, Füße am Boden.'),
   seq_of(_ARN_KEYS), {'cam': [-1.6, -2.77, 1.30], 'target': [0.0, -0.10, 1.10], 'lens': 32},
   props=arn_props(),
   soll={'A': {'ellbogenR': (114, 4), 'rumpf': (-5, 2)}, 'O': {'ellbogenR': (2, 3), 'ellbogenL': (2, 3)}})


# ---------- #3359 Schulterdrücken LH sitzend im Rack ----------
# Hantelbank mit Lehne 80° (Schultergelenke 104 cm, Knie 90°) mittig im Rack, Obergriff 65 cm. Die Stange läuft
# senkrecht 15 cm vor den Schultergelenken (knapp vor dem Visier); oben Arme gestreckt, unten 120 cm vor dem Kinn,
# Ellbogen seitlich und etwas vor dem Rumpf, nie nach hinten.
BSP_GX = 0.325
BSP_DY = -0.15                              # Stange vor den Schultergelenken
BSP_LOW = 1.20


def bsp_body(knee=90.0):
    import messung
    lo, hi = 0.20, 0.80
    for _ in range(40):
        m = (lo + hi) / 2
        k = messung.winkel(CX['lying'](80, (0.0, 0.44), feet_y=m, feet_x=0.20), ROOT0)[0]['knieR']
        if k > knee:
            lo = m
        else:
            hi = m
    return CX['lying'](80, (0.0, 0.44), feet_y=(lo + hi) / 2, feet_x=0.20)


def _bsp_reach(p, x0):
    """Höhe, die jeder gestreckte Arm bei Stangenmitte x0 erreicht (Stange BSP_DY vor den Schultergelenken)."""
    z = []
    for sd, sx in (('L', 1), ('R', -1)):
        S = joint(p, 'upperarm' + sd)
        L = CA['_arm_len'](sd) - 1e-4
        dx = x0 + sx * BSP_GX - S[0]
        z.append(S[2] + math.sqrt(L * L - dx * dx - BSP_DY * BSP_DY))
    return z


def bsp_top(p):
    """Stangenmitte x0 und Höhe, bei der beide Arme gestreckt sind (linker Arm im Rig etwas länger)."""
    lo, hi = -0.05, 0.05
    for _ in range(40):
        m = (lo + hi) / 2
        zl, zr = _bsp_reach(p, m)
        if zl > zr:
            lo = m
        else:
            hi = m
    m = (lo + hi) / 2
    return m, min(_bsp_reach(p, m))


_BSP_P = bsp_body()
_BSP_S = [joint(_BSP_P, 'upperarm' + sd) for sd in 'LR']
BSP_Y = round((_BSP_S[0][1] + _BSP_S[1][1]) / 2 + BSP_DY, 4)
BSP_X0, BSP_TOP = bsp_top(_BSP_P)


def bsp_pose(e):
    """e = 0 oben (Arme gestreckt) … 1 unten (120 cm)."""
    e = round(e, 4)
    z = BSP_TOP + (BSP_LOW - BSP_TOP) * e
    x0 = BSP_X0 * (1 - e)
    p = _BSP_P
    for sd, sx in (('L', 1), ('R', -1)):
        p = CA['arm_exact'](p, sd, [x0 + sx * BSP_GX, BSP_Y, z], [sx * 1.0, -0.45, -0.5])
    return dict(p, BBx=x0, BBy=BSP_Y, BBz=z)


_BSP, _BSP_KEYS = _updown(bsp_pose, 34, 5, 24)
_BSP['P'] = bsp_pose(0.0)
_BSP_KEYS = _BSP_KEYS + [('P', 9)]
BSP_HOOK = round(BSP_TOP - 0.05, 3)         # J-Haken knapp unter der gestreckten Stange
mv('ex-barbell-shoulder-press', _BSP,
   ('Sitz auf der Hantelbank im Rack, Lehne 80°, Rücken an der Lehne, Füße flach, Knie 90°; Obergriff 65 cm, Stange '
    '40 kg aus den J-Haken gehoben, Arme gestreckt über dem Kopf (161 cm), 15 cm vor den Schultergelenken.',
    {'O': 'Senken: Stange senkrecht vor dem Gesicht vorbei bis 120 cm vor das Kinn, Ellbogen seitlich und etwas vor '
          'dem Rumpf.',
     'O2': 'Unten kurz halten.',
     'D44': 'Drücken: Stange senkrecht zurück über den Kopf, Arme gestreckt.',
     'P': 'Oben kurz halten.'},
    'Rücken an der Lehne, Beine.',
    'Ellbogen nach hinten; Hohlkreuz.'),
   seq_of(_BSP_KEYS),
   {'cam': [-2.3, -1.6, 1.40], 'target': [0.0, -0.10, 1.15], 'lens': 32},
   props=(G.rack(0.0, BSP_Y, haken=BSP_HOOK, ablage=0.95) + G.hantelbank(80, 15, (0.0, 0.44))
          + G.langhantel('BB', scheibe=(0.155, 0.03, '#24272F'))),
   soll={'A': {'ellbogenR': (0, 4), 'ellbogenL': (0, 4), 'knieR': (90, 3)},
         'O': {'griffR': {'xyz': (None, None, 120), 'tol': 2}}})


# ---------- #3360 Bent Press ----------
# Kettlebell 16 kg rechts im Rack; Stand wie beim Windmill (ablauf_rotation.windmill): Fersen 50 cm, Füße 45° nach
# links gedreht, rechtes Knie gestreckt. Unterdrehen: Becken nach rechts hinten, Rumpf neigt sich aus der Hüfte nach
# links vorn und dreht die Brust auf, die linke Hand gleitet am linken Oberschenkel bis zum Knie; der rechte Arm
# streckt sich, die Kettlebell bleibt fast an derselben Stelle (Griff 139 → 161 cm). Unten ist der Arm senkrecht
# gestreckt, der Rumpf darunter. Aufstehen mit senkrechtem Arm (Griff bis 203 cm), dann zurück ins Rack.
RT = _load('ablauf_rotation')
RT['WM_W'] = 0.25                                       # Fersen 50 cm auseinander
BNP_MIX = 0.4
BNP_LOW = (90.0, 55.0, 0.10, 40.0, -15.0)               # lean, roll, shift, head, tilt unten (Griff 161 cm)


def bnp_turn_pt(p, q, name, deg):
    """Pose-Punkt name von p mit der Figur um die Senkrechte durch die Hüftmitte drehen (wie RT turned) in q."""
    c = [(joint(p, 'thighL')[i] + joint(p, 'thighR')[i]) / 2 for i in range(2)]
    a = math.radians(deg)
    x, y = p[name + 'x'] - c[0], p[name + 'y'] - c[1]
    return dict(q, **{name + 'x': c[0] + x * math.cos(a) - y * math.sin(a),
                      name + 'y': c[1] + x * math.sin(a) + y * math.cos(a), name + 'z': p[name + 'z']})


def bnp_framed(p, fn, *a):
    """fn im Körperrahmen (Figur zurückgedreht) anwenden, danach wieder 45° nach links; Kugel (KBR) dreht mit."""
    q = fn(RT['turned'](p, -RT['WM_TURN']), *a)
    return bnp_turn_pt(q, RT['turned'](q, RT['WM_TURN']), 'KBR', RT['WM_TURN'])


def bnp_body(t):
    lean, roll, shift, head, tilt = BNP_LOW
    if t <= 0.0:
        return RT['windmill'](0.0, 0.0, 0.0, 'hang')
    return RT['windmill'](lean * t, roll * t, shift * t, 'hang', head=head * t, tilt=tilt * t)


def bnp_left(p, f):
    """Linke Hand auf dem linken Oberschenkel, Anteil f von der Hüfte zum Knie, so tief der Arm reicht."""
    S, H, K = joint(p, 'upperarmL'), joint(p, 'thighL'), joint(p, 'shinL')
    r = CA['_arm_len']('L') - 1e-3

    def pt(u):
        return [H[i] + u * (K[i] - H[i]) + (0.06 if i == 0 else 0.0) for i in range(3)]   # außen am Oberschenkel
    u = f
    if math.dist(S, pt(u)) > r:
        lo, hi = 0.0, u
        if math.dist(S, pt(lo)) > r:
            return p
        for _ in range(30):
            m = (lo + hi) / 2
            lo, hi = (m, hi) if math.dist(S, pt(m)) <= r else (lo, m)
        u = lo
    return CA['arm_exact'](p, 'L', pt(u), [1.0, 0.3, 0.0])


BNP_A = bnp_framed(bnp_body(0.0), OL['kb_rack_arm'], 'R')
BNP_GA = CA['_grip'](BNP_A, 'R')
BNP_B = RT['tg_kb'](RT['tg_arm_up'](bnp_left(bnp_body(1.0), 1.0)))
BNP_GB = CA['_grip'](BNP_B, 'R')


def bnp_under(t):
    """Unterdrehen, t 0 → 1: Körper zum Windmill unten. Griff zwischen ruhend im Raum (gerade von Rack zu senkrecht über
    der Schulter) und gleichmäßiger Streckung (Abstand Schulter–Griff wächst, Richtung dreht zur Senkrechten), Anteil
    BNP_MIX, damit der Ellbogen sich stetig streckt."""
    if t <= 0.0:
        return dict(BNP_A)
    if t >= 1.0:
        return dict(BNP_B)
    p = bnp_left(bnp_body(t), 0.3 + 0.7 * t)
    S0, S = joint(BNP_A, 'upperarmR'), joint(p, 'upperarmR')
    v0 = [BNP_GA[i] - S0[i] for i in range(3)]
    d0, L = math.sqrt(sum(c * c for c in v0)), CA['_arm_len']('R') - 1e-4
    v = [v0[i] / d0 * (1.0 - t) + (t if i == 2 else 0.0) for i in range(3)]      # Richtung zur Senkrechten
    n = math.sqrt(sum(c * c for c in v))
    d = d0 + (L - d0) * t                                                     # Arm streckt sich gleichmäßig
    g = [S[i] + d * v[i] / n for i in range(3)]
    lin = [BNP_GA[i] + (BNP_GB[i] - BNP_GA[i]) * t for i in range(3)]              # Kettlebell ruhend im Raum
    g = [BNP_MIX * g[i] + (1.0 - BNP_MIX) * lin[i] for i in range(3)]
    p = CA['arm_exact'](p, 'R', g, [-1.0, 0.4, -0.6])
    a, b = CA['kb_rack'](p, 'R'), RT['tg_kb'](p)
    return dict(p, **{'KBR' + c: a['KBR' + c] + (b['KBR' + c] - a['KBR' + c]) * t for c in 'xyz'})


def bnp_up(t):
    """Aufstehen, t 0 (unten) → 1 (aufrecht), Arm senkrecht; linke Hand zurück am Oberschenkel, oben hängend."""
    p = bnp_body(1.0 - t)
    p = bnp_left(p, 1.0 - 0.7 * t) if t < 0.95 else p
    return RT['tg_kb'](RT['tg_arm_up'](p))


def bnp_lower(u):
    """Ablassen: Griff u m über dem Schultergelenk im Körperrahmen (wie #3355), Kugel hinten auf dem Unterarm."""
    return bnp_framed(bnp_body(0.0), OL['kb_up_arm'], 'R', u)


def bnp_keys():
    s = lambda x: 0.5 - 0.5 * math.cos(math.pi * x)
    keys = [(f, 'A' if f == 0 else 'U%d' % f, bnp_under(s(f / 60))) for f in range(0, 60, 10)]
    keys += [(60, 'B', dict(BNP_B)), (72, 'B2', dict(BNP_B))]
    keys += [(f, 'S%d' % f, bnp_up(s((f - 72) / 48))) for f in range(80, 120, 8)]
    keys += [(120, 'O', bnp_up(1.0)), (128, 'M2', bnp_lower(0.35)), (134, 'M1', bnp_lower(0.15))]
    X = OL['lerp_pose'](BNP_A, keys[-1][2], 0.5)
    keys.append((139, 'X', X))
    return timed(keys, 144)


_BNP, _BNP_KEYS = bnp_keys()
mv('ex-bent-press', _BNP,
   ('Stand, Fersen 50 cm auseinander, Fußspitzen 45° nach links gedreht; Kettlebell 16 kg rechts im Rack (Griff 139 cm '
    'vor der Brust, Kugel außen auf dem Unterarm), Ellbogen an den Rippen; linker Arm hängt.',
    {'U20': 'Unterdrehen: Becken nach rechts hinten, Rumpf aus der Hüfte nach links vorn, Brust dreht auf; die linke '
            'Hand gleitet am linken Oberschenkel nach unten, der rechte Arm streckt sich, die Kettlebell bleibt fast '
            'an derselben Stelle.',
     'B': 'Unten: rechter Arm senkrecht gestreckt (Griff 161 cm), Rumpf darunter, linke Hand am Knie.',
     'S96': 'Aufstehen mit senkrechtem Arm, die Kettlebell steigt.',
     'O': 'Aufrecht, Kettlebell gestreckt über dem Kopf (Griff 203 cm).',
     'M1': 'Zurück ins Rack.'},
    'Kettlebell beim Unterdrehen fast ruhend im Raum, Füße, rechtes Knie gestreckt.',
    'Kettlebell wird aktiv gedrückt.'),
   seq_of(_BNP_KEYS),
   {'cam': [0.0, -3.6, 1.30], 'target': [0.0, 0.0, 1.10], 'lens': 34},
   props=CA['kb_rack_props']('R', OL['KB_YELLOW']),
   soll={'B': {'ellbogenR': (0, 4), 'knieR': (3, 4)}, 'O': {'ellbogenR': (0, 4)}})


# ---------- #3361 Bradford Press sitzend ----------
# Hantelbank Lehne 85° (sit85: Schultergelenke 104 cm) im Rack (Ablagen 140 cm vor der Bank), Obergriff 75 cm. Die
# Stange läuft im Bogen um den Kopf (Helm-Mitte 126 cm, Halbmesser 17 cm): vorn vor der Stirn und hinten auf Ohrhöhe
# mit Ober- und Unterarm 90°, dazwischen knapp über den Kopf (152 cm), die Arme strecken nie ganz.
BRP_GX = 0.375
BRP_C = (-0.02, 1.26)                        # Helm-Mitte (y, z)
BRP_P = CX['sit85']()


def _brp_bar90(y):
    """Stangenhöhe bei Stangenlage y, wenn das Ellbogengelenk 90° gebeugt ist (rechte Seite)."""
    from lib import _blen
    S = joint(BRP_P, 'upperarmR')
    l1, l2 = _blen('upperarmR'), _blen('forearmR') + 0.45 * _blen('handR')
    d2 = l1 * l1 + l2 * l2
    dx = BRP_GX - abs(S[0])
    return S[2] + math.sqrt(d2 - dx * dx - (y - S[1]) ** 2)


BRP_FRONT = (-0.22, _brp_bar90(-0.22))
BRP_BACK = (0.17, _brp_bar90(0.17))
BRP_TOP = (BRP_C[0], 1.52)


def _brp_polar(pt):
    dy, dz = pt[0] - BRP_C[0], pt[1] - BRP_C[1]
    return math.atan2(dz, dy), math.hypot(dy, dz)


def brp_bar(u):
    """u = 0 vorn … 1 oben … 2 hinten: Stange im Bogen um den Helm (Winkel und Abstand gleiten mit)."""
    a0, r0 = _brp_polar(BRP_FRONT)
    a1, r1 = _brp_polar(BRP_TOP)
    a2, r2 = _brp_polar(BRP_BACK)
    if u <= 1:
        t = 0.5 - 0.5 * math.cos(math.pi * u)
        a, r = a0 + (a1 - a0) * t, r0 + (r1 - r0) * t
    else:
        t = 0.5 - 0.5 * math.cos(math.pi * (u - 1))
        a, r = a1 + (a2 - a1) * t, r1 + (r2 - r1) * t
    return [0.0, BRP_C[0] + r * math.cos(a), BRP_C[1] + r * math.sin(a)]


def brp_pose(u):
    bar = brp_bar(u)
    back = max(0.0, u - 1.0)
    return OL['lb_set'](dict(BRP_P), bar, BRP_GX, pole=lambda sx: [sx * 1.0, 0.1 + 0.3 * back, -0.5])


def _brp_keys():
    """Vorn → oben (0,7 s) → hinten (0,7 s) → oben (1,0 s) → vorn (1,6 s); 96 Bilder."""
    segs = [(0, 17, 0.0, 1.0, 'U'), (17, 34, 1.0, 2.0, 'H'), (34, 58, 2.0, 1.0, 'R'), (58, 96, 1.0, 0.0, 'V')]
    keys = [(0, 'A', brp_pose(0.0))]
    for f0, f1, u0, u1, nm in segs:
        n = max(2, round((f1 - f0) / 4))
        for i in range(1, n + 1):
            f = f0 + round((f1 - f0) * i / n)
            if f == 96:
                break
            t = 0.5 - 0.5 * math.cos(math.pi * i / n)
            name = {17: 'O', 34: 'B', 58: 'O2'}.get(f, '%s%d' % (nm, f))
            keys.append((f, name, brp_pose(u0 + (u1 - u0) * t)))
    return timed(keys, 96)


_BRP, _BRP_KEYS = _brp_keys()
mv('ex-bradford-rocky-presses', _BRP,
   ('Sitz auf der Hantelbank im Rack, Lehne 85°, Rücken an der Lehne, Füße flach, Knie 90°; Langhantel im Obergriff '
    '75 cm vor der Stirn (%d cm), Ober- und Unterarm 90°, Ellbogen seitlich.' % round(BRP_FRONT[1] * 100),
    {'O': 'Im Bogen knapp über den Kopf drücken (152 cm), Arme nicht ganz strecken.',
     'B': 'Hinter den Kopf senken bis auf Ohrhöhe (%d cm), Ober- und Unterarm 90°.' % round(BRP_BACK[1] * 100),
     'O2': 'Wieder knapp über den Kopf.',
     'V62': 'Langsam nach vorn vor die Stirn senken.'},
    'Rücken an der Lehne, Beine.',
    'Hohlkreuz; Arme ganz strecken; Stange berührt Kopf oder Lehne.'),
   seq_of(_BRP_KEYS),
   {'cam': [-1.9, -2.5, 1.75], 'target': [0.0, 0.0, 1.10], 'lens': 32},
   props=G.hantelbank(85, 15, (0.0, 0.44)) + G.rack(0.0, -0.45, haken=1.40, ablage=0.80) + G.langhantel('BB'),
   soll={'A': {'knieR': (90, 3), 'ellbogenR': (90, 4)}, 'B': {'ellbogenR': (90, 4)}})


# ---------- #3362 Cable Press-Around ----------
# Kabelturm rechts, Rolle 125 cm; Schrittstellung (links vorn), Knie 10°; die ganze Figur 45° vom Turm nach links
# weggedreht (lib.tilt gz 45). Rechte Hand neben der rechten Brust auf 125 cm, Ellbogen gebeugt hinten am Rumpf; der Arm
# streckt und schwenkt waagrecht im Bogen um das Schultergelenk quer vor den Körper bis vor die linke Schulter (Ellbogen
# 10°). Linke Hand auf dem linken Oberschenkel. Bahn im gedrehten Rumpf gerechnet, danach die Haltung gedreht.
CPA_TURN = 45.0
CPA_Z = 1.25                                   # Griffhöhe, gleich der Rolle
CPA_FEET = {'L': (0.12, -0.20), 'R': (-0.12, 0.20)}
CPA_START = (0.02, -0.12)                      # Griff zum rechten Schultergelenk: außen, vorn (in der Figur)
CPA_END_X = 0.17                               # Griff am Ende vor der linken Schulter (x in der Figur)
CPA_REACH = 0.997                              # Ellbogen ~10°


def cpa_body():
    return CX['stand'](0.0, CPA_FEET, 10.0, knee_leg='L')


def cpa_ends(p):
    S = joint(p, 'upperarmR')
    st = [S[0] + CPA_START[0], S[1] + CPA_START[1], CPA_Z]
    L = CA['_arm_len']('R') * CPA_REACH
    dx, dz = CPA_END_X - S[0], CPA_Z - S[2]
    en = [CPA_END_X, S[1] - math.sqrt(L * L - dx * dx - dz * dz), CPA_Z]
    return S, st, en


def cpa_local(e):
    """Haltung in der Figur (vorn = −y), e = 0 an der Brust, 1 vorn vor der linken Schulter."""
    p = cpa_body()
    S, st, en = cpa_ends(p)
    a0, a1 = math.atan2(st[1] - S[1], st[0] - S[0]), math.atan2(en[1] - S[1], en[0] - S[0])
    r0, r1 = math.hypot(st[0] - S[0], st[1] - S[1]), math.hypot(en[0] - S[0], en[1] - S[1])
    a, r = a0 + (a1 - a0) * e, r0 + (r1 - r0) * e
    t = [S[0] + r * math.cos(a), S[1] + r * math.sin(a), CPA_Z]
    pole = [-0.3 - 0.2 * e, 1.0 - 1.2 * e, -0.6 - 0.4 * e]
    p = CA['arm_exact'](p, 'R', t, pole)
    th = joint(p, 'thighL'), joint(p, 'shinL')
    k = [th[0][i] + 0.6 * (th[1][i] - th[0][i]) for i in range(3)]
    p = CA['arm_exact'](p, 'L', [k[0] + 0.03, k[1] - 0.09, k[2] + 0.02], [1.0, 0.3, -0.2])
    return p


def cpa_pose(e):
    from lib import tilt
    return tilt(cpa_local(e), gz=CPA_TURN)


def cpa_props():
    from ablauf_carry import _grip
    a = cpa_pose(0.0)
    g = _grip(a, 'R')
    r = (-0.95, -0.30, CPA_Z)                   # Seil läuft vor der rechten Schulter vorbei
    return G.mit_seil(G.kabelturm(r, 'rechts', 'handR', last=2), round(math.dist(r, g), 4)) + [
        {'t': 'handle', 'hand': 'R', 'len': 0.13}]


_CPA, _CPA_KEYS = _updown(cpa_pose, 24, 7, 41)
mv('ex-cable-press-around', _CPA,
   ('Kabelturm rechts, Rolle 125 cm, Einhandgriff; Schrittstellung, linker Fuß vorn, Knie 10°; ganze Figur 45° vom '
    'Turm nach links weggedreht; rechte Hand neben der rechten Brust (125 cm), Ellbogen gebeugt am Rumpf; linke Hand '
    'auf dem linken Oberschenkel.',
    {'O': 'Rechten Arm strecken und waagrecht im Bogen quer vor den Körper schwenken, Hand vor der linken Schulter '
          '(125 cm).',
     'O2': 'Kurz halten.',
     'D39': 'Langsam im selben Bogen zurück an die Brust.'},
    'Drehung 45°, Becken, Beine, linke Hand.',
    'Rumpf dreht zurück; Hand steigt oder sinkt.'),
   seq_of(_CPA_KEYS),
   {'cam': [1.3, -2.6, 2.00], 'target': [0.0, -0.10, 1.10], 'lens': 30},
   props=cpa_props(),
   soll={'O': {'griffR': {'xyz': (None, None, 125), 'tol': 3}}, 'A': {'griffR': {'xyz': (None, None, 125), 'tol': 3}}})


# ---------- #3363 Schulterdrücken am Kabelzug ----------
# Wie #3354 (acs_*), beide Griffe zugleich: von den Schultern (166 cm) schräg nach innen oben auf 205 cm, Hände oben
# 25 cm auseinander; drücken 1,0 s, oben 0,3 s, zurück 1,7 s.
def csp_pose(e):
    return acs_pose(e, e)


_CSP = _updown(csp_pose, 24, 7, 41)
mv('ex-cable-shoulder-press', _CSP[0],
   ('Doppelkabelzug, Rollen tief (10 cm), Einhandgriffe; Stand mittig zwischen den Türmen, Füße hüftbreit, Knie 5°; '
    'Griffe neben den Schultern (166 cm), Oberarme 20° unter der Waagerechten seitlich, Ellbogen unter den Händen.',
    {'O': 'Beide Griffe schräg nach innen oben bis 205 cm, Hände 25 cm auseinander, Arme gestreckt.',
     'O2': 'Oben kurz halten.',
     'D39': 'Auf demselben Weg zurück an die Schultern.'},
    'Rumpf.',
    'Hohlkreuz.'),
   seq_of(_CSP[1]),
   {'cam': [0.6, -3.2, 1.50], 'target': [0.0, 0.0, 1.30], 'lens': 30},
   props=CX['cable_props'](csp_pose(0), 0.10, 0.0))


# ---------- #3364 Car Drivers (Scheibendrehen) ----------
# Stand, 10-kg-Scheibe (Ø 45 cm) senkrecht vor der Brust, Hände am Rand bei 3 und 9 Uhr (Griffmitte 23,5 cm von der
# Mitte), Arme fast gestreckt waagrecht nach vorn. Die Scheibe dreht wie ein Lenkrad bis 90° nach links (rechte Hand
# nach oben) und 90° nach rechts. Gedreht liegen die Hände weiter von den Schultern entfernt: mit gestreckten Armen kommt
# die Scheibe dafür näher an die Brust (Abstand je Winkel so, dass die fernere Hand gerade noch reicht).
CDR_FEET = {'L': (0.125, 0.0), 'R': (-0.125, 0.0)}
CDR_R = 0.2075                                 # Griffmitte vom Scheibenmittelpunkt: Mitte des Randes (Scheibe Ø 45 cm,
                                               # Rand 3,5 cm dick), die Faust liegt um den Rand wie um ein Lenkrad
CDR_PLATE_R, CDR_RIM = 0.225, 0.0175           # Halbmesser der Scheibe, halbe Randdicke
CDR_Z = 1.445                                  # Scheibenmitte auf Höhe der Schultergelenke (beide Arme gleich weit)
CDR_SHORT = 0.003                              # Griff so viel näher als die gestreckte Armlänge (Ellbogen ~10°)


def cdr_body():
    return CX['stand'](0.0, CDR_FEET, 5.0)


def cdr_grips(th, cy):
    t = math.radians(th)
    return {sd: [sx * CDR_R * math.cos(t), cy, CDR_Z - sx * CDR_R * math.sin(t)] for sd, sx in (('R', -1), ('L', 1))}


def cdr_y(p, th):
    """Scheibenmitte vorn: so weit, wie die fernere Hand bei fast gestreckten Armen reicht."""
    ys = []
    for sd, g in cdr_grips(th, 0.0).items():
        S = joint(p, 'upperarm' + sd)
        L = CA['_arm_len'](sd) - CDR_SHORT
        ys.append(S[1] - math.sqrt(L * L - (g[0] - S[0]) ** 2 - (g[2] - S[2]) ** 2))
    return max(ys)


def cdr_palm(p, sd, th):
    """Unterarm drehen, bis die Knöchelachse tangential zum Scheibenrand liegt (Handfläche zur Scheibenmitte)."""
    t = math.radians(th)
    sx = 1 if sd == 'L' else -1
    tan = (math.sin(t), 0.0, math.cos(t))
    return HPR['hand_grip'](p, sd, tan, (-sx * math.cos(t), 0.0, sx * math.sin(t)))


CDR_ARC = 0.3                                  # Griffstück des Randes je Hand: ±0,3 rad (±6 cm) um die Griffmitte


def cdr_rim_points(p, th, cy):
    """Mitte der Scheibe (CP) und je Hand 8 Punkte auf der Mittellinie des Randes (C<Seite><k>) als Pose-Werte."""
    t = math.radians(th)
    p['CPx'], p['CPy'], p['CPz'] = 0.0, cy, CDR_Z
    for sd, sx in (('R', -1), ('L', 1)):
        for k in range(8):
            f = t + (k / 7 - 0.5) * 2 * CDR_ARC
            p['C%s%dx' % (sd, k)] = sx * CDR_R * math.cos(f)
            p['C%s%dy' % (sd, k)] = cy
            p['C%s%dz' % (sd, k)] = CDR_Z - sx * CDR_R * math.sin(f)
    return p


def cdr_rim_props():
    """Scheibe um CP und je Hand ein Stück ihres Randes (Querschnitt wie der Rand) als Griff für haende.py: die Faust
    schließt sich um den Rand wie um ein Lenkrad, die Finger liegen vorn auf der Scheibe."""
    out = [{'t': 'plate', 'r': CDR_PLATE_R, 'w': 0.035, 'pt': 'CP'}]
    for sd in 'LR':
        for k in range(7):
            out.append(G.rohr('p:C%s%d' % (sd, k), 'p:C%s%d' % (sd, k + 1), CDR_RIM, '#1A1F2B'))
    return out


def cdr_pose(th):
    th = round(th, 3)
    p = cdr_body()
    gs = cdr_grips(th, cdr_y(p, th))
    for sd, sx in (('R', -1), ('L', 1)):   # Hand in Verlängerung des Unterarms: das Drehen verschiebt den Griff nicht
        p = CA['arm_exact'](p, sd, gs[sd], [sx * 0.6, 0.3, -0.8])
        p = cdr_palm(p, sd, th)
    return cdr_rim_points(p, th, gs['R'][1])


def _cdr_keys():
    """Mitte → 90° links (1,0 s) → 90° rechts (2,0 s) → Mitte (1,0 s): 96 Bilder."""
    segs = [(0, 24, 0.0, 90.0, 'L'), (24, 72, 90.0, -90.0, 'W'), (72, 96, -90.0, 0.0, 'M')]
    keys = [(0, 'A', cdr_pose(0.0))]
    for f0, f1, a0, a1, nm in segs:
        n = max(2, round((f1 - f0) / 4))
        for i in range(1, n + 1):
            f = f0 + round((f1 - f0) * i / n)
            if f == 96:
                break
            t = 0.5 - 0.5 * math.cos(math.pi * i / n)
            name = {24: 'O', 72: 'B'}.get(f, '%s%d' % (nm, f))
            keys.append((f, name, cdr_pose(a0 + (a1 - a0) * t)))
    return timed(keys, 96)


_CDR, _CDR_KEYS = _cdr_keys()
mv('ex-car-drivers', _CDR,
   ('Stand, Füße hüftbreit (Fersen 25 cm), Knie locker; 10-kg-Scheibe (Ø 45 cm) senkrecht vor der Brust, Mitte '
    '145 cm, 60 cm vor den Schultern, Fäuste um den Rand bei 3 und 9 Uhr, Arme fast gestreckt waagrecht nach vorn.',
    {'O': 'Wie ein Lenkrad 90° nach links drehen: rechte Hand oben, linke unten; die Scheibe kommt etwas näher.',
     'B': 'In einem Zug 180° zurück, bis die linke Hand oben ist.',
     'M84': 'Zurück in die Mitte, Hände wieder bei 3 und 9 Uhr.'},
    'Arme fast gestreckt, Rumpf, Füße.',
    'Arme sinken; Rumpf dreht mit.'),
   seq_of(_CDR_KEYS),
   {'cam': [-1.6, -2.8, 1.40], 'target': [0.0, -0.30, 1.20], 'lens': 40},
   props=cdr_rim_props())


# ---------- #3365 Stuhl-Dips ----------
# Wie die Bank-Dips (#2921, bdb_*), aber an der vorderen Sitzkante eines Stuhls (Sitz 45 cm, an der Wand) und mit
# gebeugten Knien: Füße flach 60 cm vor dem Stuhl (Sprunggelenke 60 cm vor der Kante), Hüftgelenke 15 cm vor der Kante
# (Gesäß gut 5 cm davor), sinken senkrecht. Hände neben der Hüfte auf der Kante (Griffmitte 4 cm auf dem Sitz, Finger
# nach vorn, 35 cm auseinander). Höhe der Hüftgelenke oben, wo die Arme gerade gestreckt sind, und unten bei 90° in den
# Ellbogen per Bisektion (47,5 → 28 cm); Schultergelenke 98 → 79 cm.
CHD_HAND = (0.175, 0.04, 0.50)
CHD_HY, CHD_AY = -0.15, -0.60
CHD_HZ = (0.475, 0.2813)


def chd_pose(e):
    from ablauf_lib import body, ankle_to, hand_to
    e = round(e, 4)
    p = body((0.0, CHD_HY, CHD_HZ[0] + (CHD_HZ[1] - CHD_HZ[0]) * e), 0.0)
    for sd, sx in (('L', 1), ('R', -1)):
        p = ankle_to(p, sd, [sx * 0.10, CHD_AY, 0.088], (0.0, -1, 0.3))
        p = hand_to(p, sd, [sx * CHD_HAND[0], CHD_HAND[1], CHD_HAND[2]], [sx * 0.15, 1.0, 0.2],
                    hand=[0.0, -1.0, -0.02])
    return p


def chd_props():
    """Stuhl hinter der Figur (Sitzvorderkante bei y = 0, Lehne hinten), an der Wand."""
    b, t = G.STUHL_B, 0.025
    xs, ys = [-b / 2, b / 2], [0.0, b]
    out = []
    for xi in xs:
        for yi in ys:
            out.append(G.quader(xi - t / 2, xi + t / 2, yi - t / 2, yi + t / 2, 0.0, G.STUHL_SITZ - 0.03, G.NEUTRAL_D))
    out.append(G.quader(xs[0] - t / 2, xs[1] + t / 2, -t / 2, b + t / 2, G.STUHL_SITZ - 0.03, G.STUHL_SITZ))
    for xi in xs:
        out.append(G.quader(xi - t / 2, xi + t / 2, b - t / 2, b + t / 2, G.STUHL_SITZ, G.STUHL_LEHNE - 0.06,
                            G.NEUTRAL_D))
    out.append(G.quader(xs[0] - t / 2, xs[1] + t / 2, b - 0.015, b + 0.015, G.STUHL_LEHNE - 0.08, G.STUHL_LEHNE))
    out.append(G.quader(xs[0], xs[1], b - 0.012, b + 0.012, G.STUHL_SITZ + 0.14, G.STUHL_SITZ + 0.19, G.NEUTRAL_D))
    out.append(G.quader(-1.2, 1.2, b + 0.03, b + 0.08, 0.0, 2.2, G.NEUTRAL_D))          # Wand
    return out


_CHD, _CHD_KEYS = _updown(chd_pose, 29, 5, 29)
_CHD['P'] = chd_pose(0.0)
mv('ex-chair-dips', _CHD,
   ('Rücken zum Stuhl (Sitz 45 cm, an der Wand), Hände neben der Hüfte auf der vorderen Sitzkante, Finger nach vorn, '
    '35 cm auseinander, Arme gestreckt; Knie 90°, Füße flach 60 cm vor dem Stuhl; Hüftgelenke 48 cm, 15 cm vor der '
    'Kante; Schultergelenke 98 cm.',
    {'O': 'Unten: Ellbogen 90° gerade nach hinten, Hüftgelenke senkrecht auf 28 cm, Schultergelenke 79 cm.',
     'O2': 'Kurz halten.',
     'D46': 'Hochdrücken, bis die Arme gestreckt sind.'},
    'Füße, Hände.',
    'Ellbogen nach außen; Schultern nach vorn gerollt.'),
   seq_of(_CHD_KEYS + [('P', 5)]),
   {'cam': [-2.6, -0.45, 0.80], 'target': [0.0, -0.25, 0.55], 'lens': 32},
   props=chd_props(),
   soll={'A': {'ellbogenR': (2, 4)}, 'O': {'ellbogenR': (90, 4), 'ellbogenL': (90, 4)}})


# ---------- #3366 Circus Bell ----------
# Circus-Hantel 50 kg: Köpfe Ø 25 cm (als Zylinder 25 cm lang), Griff Ø 6 cm und 24 cm lang; Achse über die Pose-Punkte
# CBA (vorderer Kopf) und CBB (hinterer Kopf), Griffmitte CBG. Am Boden liegt sie längs zwischen den Füßen (Griffmitte
# 12,5 cm hoch), rechte Hand vorn, linke Hand dahinter am Griff. Umsetzen an die rechte Schulter, die linke lässt los;
# Achse 45° schräg (hinterer Kopf auf der Schulter), Dip, Stoß über den Kopf, zurück an die Schulter und zum Boden.
CIB_R, CIB_HEAD, CIB_GRIP = 0.125, 0.25, 0.24
CIB_X, CIB_OUT = 0.22, 20.0             # Sprunggelenke 22 cm neben der Mitte (die Köpfe passen zwischen die Füße)
CIB_FLOOR = (0.0, -0.06, CIB_R)         # Griffmitte am Boden (Welt: −y vorn)


def cib_body(knee, lean, hy=None, heel=0.0):
    return OL['st_body'](knee, lean, CIB_X, CIB_OUT, hy, heel)


def cib_bell(p, g, ax):
    """Pose-Punkte der Hantel: Griffmitte g, Achse ax (vom hinteren zum vorderen Kopf); Enden des Griffs CBGA/CBGB,
    Außenenden der Köpfe CBHA/CBHB."""
    n = math.sqrt(sum(c * c for c in ax))
    ax = [c / n for c in ax]
    q = dict(p)
    for nm, s in (('CBGA', CIB_GRIP / 2), ('CBGB', -CIB_GRIP / 2), ('CBHA', CIB_GRIP / 2 + CIB_HEAD),
                  ('CBHB', -CIB_GRIP / 2 - CIB_HEAD)):
        for i, c in enumerate('xyz'):
            q[nm + c] = g[i] + s * ax[i]
    return q


def cib_two(p, g, ax, pole_r=(-0.6, 0.3, 0.2), pole_l=(0.6, 0.3, 0.2)):
    """Beide Hände am Griff: rechte 6 cm vor, linke 6 cm hinter der Griffmitte."""
    n = math.sqrt(sum(c * c for c in ax))
    ax = [c / n for c in ax]
    p = CA['arm_exact'](p, 'R', [g[i] + 0.06 * ax[i] for i in range(3)], list(pole_r))
    p = CA['arm_exact'](p, 'L', [g[i] - 0.06 * ax[i] for i in range(3)], list(pole_l))
    return cib_bell(p, g, ax)


def cib_left_free(p):
    """Linker Arm hängt locker neben dem Oberschenkel."""
    S = joint(p, 'upperarmL')
    return CA['arm_exact'](p, 'L', [S[0] + 0.06, S[1] - 0.03, S[2] - 0.60], [0.3, 1.0, 0.0])


CIB_TILT = (0.4, -0.65, -0.65)          # Achse 45° schräg: vorderer Kopf vorn unten zur Mitte, hinterer hinten oben außen


def cib_shoulder(p, fwd=0.15, up=0.03):
    """Griff vor der rechten Schulter, Ellbogen tief vorn unter dem Griff, hinterer Kopf liegt oben auf der Schulter."""
    S = joint(p, 'upperarmR')
    g = [S[0] - 0.02, S[1] - fwd, S[2] + up]
    p = CA['arm_exact'](p, 'R', g, [-0.3, -1.0, -0.8])
    return cib_bell(cib_left_free(p), g, CIB_TILT)


def cib_up(p, up, out=0.03):
    """Griff up über dem rechten Schultergelenk, Ellbogen außen; Achse 30° schräg (hinterer Kopf hinter dem Arm)."""
    S = joint(p, 'upperarmR')
    L = CA['_arm_len']('R') - 1e-4
    up = min(up, math.sqrt(L * L - out * out))
    g = [S[0] - out, S[1], S[2] + up]
    p = CA['arm_exact'](p, 'R', g, [-1.0, 0.1, -0.2])
    return cib_bell(cib_left_free(p), g, (0.0, -0.866, -0.5))


def cib_poses():
    F = cib_two(cib_body(108.0, 65.0, 0.22), list(CIB_FLOOR), (0.0, -1.0, 0.0))
    H = cib_body(5.0, -3.0, 0.0, heel=0.05)
    hp = [(joint(H, 'thighL')[i] + joint(H, 'thighR')[i]) / 2 for i in range(3)]
    X = cib_two(H, [hp[0], hp[1] - 0.12, hp[2] + 0.02], (0.0, -1.0, 0.0))
    P = cib_body(8.0, 0.0, 0.0, heel=0.03)
    hp = [(joint(P, 'thighL')[i] + joint(P, 'thighR')[i]) / 2 for i in range(3)]
    P = cib_two(P, [hp[0] - 0.08, hp[1] - 0.14, hp[2] + 0.36], (0.0, -0.9, -0.44), (-1.0, 0.3, 0.6), (1.0, 0.3, 0.6))
    C = cib_shoulder(cib_body(35.0, 4.0))
    R = cib_shoulder(cib_body(4.0, 2.0))
    D = cib_shoulder(cib_body(35.0, 2.0))
    J = cib_up(cib_body(3.0, 0.0, heel=0.05), 0.25)
    K = cib_up(cib_body(25.0, 0.0), 0.70)
    O = cib_up(cib_body(4.0, 0.0), 0.70)
    keys = [(0, 'F', F), (8, 'F1', F), (16, 'X', X), (21, 'P', P), (28, 'C', C), (40, 'R', R), (48, 'R1', R),
            (56, 'D', D), (61, 'J', J), (67, 'K', K), (76, 'O', O), (94, 'O1', O), (108, 'R2', R), (122, 'P2', P),
            (132, 'F2', F)]
    return timed(keys, 144)


def cib_props():
    def at(n):
        return {'at': 'p:' + n}
    return [G.rohr(at('CBGB'), at('CBGA'), 0.03, '#8A8F99', 1.0), G.rohr(at('CBGA'), at('CBHA'), CIB_R, '#24272F'),
            G.rohr(at('CBGB'), at('CBHB'), CIB_R, '#24272F')]


_CIB, _CIB_KEYS = cib_poses()
mv('ex-circus-bell', _CIB,
   ('Circus-Hantel 50 kg (Köpfe Ø 25 cm, Griff Ø 6 cm, 24 cm lang) längs zwischen den Füßen, Griffmitte 12,5 cm hoch; '
    'Stand 44 cm (Sprunggelenke), Fußspitzen 20° außen; Knie 108°, Rumpf 67° vor, Arme gestreckt: rechte Hand vorn, '
    'linke dahinter am Griff.',
    {'F': 'Unten: beide Hände am Griff, Rücken gerade.',
     'C': 'Umsetzen: Hüfte und Knie strecken explosiv (Fersen 5 cm hoch), Zug dicht am Körper, Fangen an der rechten '
          'Schulter in einer Viertelkniebeuge (Knie 35°); die linke Hand lässt los.',
     'R': 'Aufrichten: Griff vor der rechten Schulter (146 cm), Achse 45° schräg, der hintere Kopf liegt oben auf der '
          'Schulter, Ellbogen vorn unter dem Griff.',
     'D': 'Dip: Knie 35°, Rumpf aufrecht.',
     'O': 'Stoß: Beine strecken, Fersen hoch, der Arm stößt die Hantel hoch; Nachsetzen (Knie 25°) mit gestrecktem Arm, '
          'Aufrichten: Griff 204 cm über der rechten Schulter.',
     'R2': 'Zurück an die Schulter und mit beiden Händen zum Boden.'},
    'Füße; Rumpf aufrecht beim Stoß.',
    'Seitneigung beim Stoß.'),
   seq_of(_CIB_KEYS),
   {'cam': [-1.6, -2.8, 1.30], 'target': [0.0, 0.0, 1.00], 'lens': 30},
   props=cib_props(),
   soll={'F': {'knieR': (108, 3)}, 'D': {'knieR': (35, 3)}, 'O': {'ellbogenR': (0, 4), 'griffR': (None, None, 204)}})


# ---------- #3367 Klatschen über dem Kopf ----------
# Stand, Fersen 35 cm, Knie 3°. Gestreckte Arme seitlich in der Körperebene von 6° bis über den Kopf; die
# Schultergelenke liegen 16,5 cm neben der Mitte, deshalb treffen sich die Hände erst bei 193° (Arme über der Senkrechten
# leicht nach innen), Griffpunkte 3 cm neben der Mitte auf 204 cm. Unterwegs drehen die Unterarme 180° nach außen,
# damit oben die Handflächen zueinander zeigen.
CY = _load('ablauf_cardio')
COH_FEET = {'L': (0.175, 0.0), 'R': (-0.175, 0.0)}
COH_LOW, COH_TOP = 6.0, 193.0


def coh_body():
    return CX['stand'](0.0, COH_FEET, 3.0)


def coh_pose(e):
    p = CY['jj_arms'](coh_body(), COH_LOW + (COH_TOP - COH_LOW) * e)
    return CA['twist_arms'](p, 180.0 * e)


_COH = _updown(coh_pose, 17, 2, 19)
mv('ex-claps-over-the-head', _COH[0],
   ('Stand, Fersen 35 cm, Knie fast gestreckt; Arme hängen gestreckt seitlich, Handflächen zum Körper.',
    {'O': 'Gestreckte Arme seitlich in der Körperebene im Halbkreis nach oben, Unterarme drehen nach außen; über dem '
          'Kopf treffen sich die Handflächen (Griffmitten 204 cm).',
     'O2': 'Klatsch.',
     'D23': 'Auf demselben Halbkreis seitlich zurück nach unten.'},
    'Rumpf, Beine.',
    'Ellbogen beugen.'),
   seq_of(_COH[1]),
   {'cam': [0.0, -3.2, 1.40], 'target': [0.0, 0.0, 1.20], 'lens': 30},
   soll={'O': {'ellbogenR': (0, 3), 'griffR': {'xyz': (None, None, 204), 'tol': 3}}})


# ---------- #3368 Kurzhantel-Schulterdrücken sitzend ----------
# Hantelbank Lehne 85° (sit85, Schultergelenke 104 cm, Knie 90°), zwei 20-kg-Kurzhanteln. Unten neben den Ohren,
# Hantelachsen in einer Linie quer, Handflächen nach vorn, Unterarme senkrecht, Ellbogen unter den Hanteln etwas vor
# der Körperebene; gerade nach oben und leicht nach innen bis zum gestreckten Arm über den Schultern.
DOP_LEN, DOP_HEAD, DOP_RHEAD = 0.36, 0.11, 0.075
DOP_LOW_X, DOP_LOW_Z = 0.35, 1.18        # Griffmitten 70 cm auseinander
DOP_TOP_X = 0.23                          # oben 46 cm auseinander
DOP_LOW_DY = 0.12                         # Griff unten so weit vor dem Schultergelenk
_DOP_P = CX['sit85']()


def dop_ends(sd):
    sx = 1 if sd == 'L' else -1
    S = joint(_DOP_P, 'upperarm' + sd)
    L = CA['_arm_len'](sd) - 1e-4
    lo = [sx * DOP_LOW_X, S[1] - DOP_LOW_DY, DOP_LOW_Z]
    dx, dy = sx * DOP_TOP_X - S[0], -0.02
    hi = [sx * DOP_TOP_X, S[1] + dy, S[2] + math.sqrt(L * L - dx * dx - dy * dy)]
    return lo, hi


DOP_ENDS = {sd: dop_ends(sd) for sd in 'LR'}


def dop_pose(e):
    e = round(e, 4)
    p = _DOP_P
    for sd, sx in (('L', 1), ('R', -1)):
        lo, hi = DOP_ENDS[sd]
        g = [lo[i] + (hi[i] - lo[i]) * e for i in range(3)]
        p = CA['arm_exact'](p, sd, g, [sx, -0.55, -0.5])
        p = HPR['dbb_grip'](p, sd, (1.0, 0.0, 0.0), (0.0, -1.0, 0.0))
    return p


def dop_props():
    out = G.hantelbank(85, 15, (0.0, 0.44))
    for sd in 'LR':
        out += CA['db_in_hand'](sd, total=DOP_LEN, head=DOP_HEAD, r_head=DOP_RHEAD)
    return out


_DOP, _DOP_KEYS = _updown(dop_pose, 24, 7, 41)
mv('ex-db-ohp', _DOP,
   ('Sitz auf der Hantelbank (Lehne 85°, Sitz 15°), Rücken an der Lehne, Füße flach, Knie 90°; zwei 20-kg-Kurzhanteln '
    'neben den Ohren, Griffmitten 118 cm hoch und 70 cm auseinander, Hantelachsen in einer Linie, Handflächen nach '
    'vorn; Unterarme senkrecht, Ellbogen unter den Hanteln, 30° vor der Körperebene.',
    {'O': 'Drücken: Ellbogen strecken, die Hanteln steigen 118 → 165 cm und wandern nach innen (46 cm auseinander).',
     'O2': 'Oben kurz halten, Arme gestreckt über den Schultern, Hanteln berühren sich nicht.',
     'D39': 'Absenken auf derselben Bahn zurück.'},
    'Rücken an der Lehne, Füße.', 'Hanteln schlagen oben zusammen; Hohlkreuz.'),
   seq_of(_DOP_KEYS), {'cam': [-1.4, -2.42, 1.30], 'target': [0.0, -0.10, 1.15], 'lens': 32},
   props=dop_props(),
   soll={'A': {'griffR': {'xyz': (None, None, 118), 'tol': 3}, 'knieR': (90, 3)},
         'O': {'ellbogenR': (2, 3), 'ellbogenL': (2, 3)}})


# ---------- #3369 Diagonales Schulterdrücken ----------
# Schulterpresse mit gerader Griffstange (G.schulterpresse_diagonal), verstellbare Bank in der Maschine, Lehne 70°,
# Sitz 15°, Rücken an der Lehne, Knie 90°. Obergriff 60 cm; die Stange läuft auf Führungen 20° vor der Senkrechten:
# unten 30 cm vor den Schultergelenken auf 110 cm (20 cm vor der oberen Brust), oben, wo der kürzere rechte Arm
# gestreckt ist.
DSP_GX = 0.30
DSP_NEIG = 20.0
DSP_LOW_Z = 1.10
DSP_DY0 = 0.30                               # Stange unten vor den Schultergelenken
DSP_STACK_Y = 0.95


def dsp_body(knee=90.0):
    import messung
    lo, hi = 0.20, 0.80
    for _ in range(40):
        m = (lo + hi) / 2
        k = messung.winkel(CX['lying'](70, (0.0, 0.44), feet_y=m, feet_x=0.20), ROOT0)[0]['knieR']
        if k > knee:
            lo = m
        else:
            hi = m
    return CX['lying'](70, (0.0, 0.44), feet_y=(lo + hi) / 2, feet_x=0.20)


_DSP_P = dsp_body()
_DSP_S = [joint(_DSP_P, 'upperarm' + sd) for sd in 'LR']
DSP_Y0 = round((_DSP_S[0][1] + _DSP_S[1][1]) / 2 - DSP_DY0, 4)
_DSP_D = (-math.sin(math.radians(DSP_NEIG)), math.cos(math.radians(DSP_NEIG)))


def dsp_bar(t):
    return [0.0, DSP_Y0 + t * _DSP_D[0], DSP_LOW_Z + t * _DSP_D[1]]


def dsp_top():
    """Weg auf der Führung, bei dem der rechte (kürzere) Arm gestreckt ist."""
    S = joint(_DSP_P, 'upperarmR')
    L = CA['_arm_len']('R') - 1e-4
    lo, hi = 0.0, 0.8
    for _ in range(50):
        m = (lo + hi) / 2
        b = dsp_bar(m)
        if math.dist(S, [b[0] - DSP_GX, b[1], b[2]]) < L:
            lo = m
        else:
            hi = m
    return lo


DSP_T = dsp_top()


def dsp_left_gx():
    """Linke Griffmitte so weit außen, dass auch der (im Rig etwas längere) linke Arm oben gestreckt ist."""
    S = joint(_DSP_P, 'upperarmL')
    L = CA['_arm_len']('L') - 1e-4
    b = dsp_bar(DSP_T)
    lo, hi = DSP_GX, DSP_GX + 0.10
    for _ in range(50):
        m = (lo + hi) / 2
        if math.dist(S, [b[0] + m, b[1], b[2]]) < L:
            lo = m
        else:
            hi = m
    return lo


DSP_GXL = dsp_left_gx()


def dsp_pose(e):
    """e = 0 unten (110 cm) … 1 oben (Arme gestreckt)."""
    e = round(e, 4)
    b = dsp_bar(DSP_T * e)
    p = _DSP_P
    for sd, sx, gx in (('L', 1, DSP_GXL), ('R', -1, DSP_GX)):
        p = CA['arm_exact'](p, sd, [b[0] + sx * gx, b[1], b[2]], [sx * 1.0, -0.3, -0.6])
    return dict(p, BARx=b[0], BARy=b[1], BARz=b[2], STKx=0.0, STKy=DSP_STACK_Y + 0.16,
                STKz=0.08 + 14 * 0.026 + 0.20 * e)


_DSP, _DSP_KEYS = _updown(dsp_pose, 24, 7, 41)
DSP_TOP_Z = round(dsp_bar(DSP_T)[2], 3)
mv('ex-diagonal-shoulder-press', _DSP,
   ('Sitz an der Schulterpresse mit gerader Griffstange, Lehne 70°, Sitz 15°, Rücken an der Lehne, Füße flach, Knie '
    '90°; Obergriff 60 cm, Stange 110 cm, 20 cm vor der oberen Brust (30 cm vor den Schultergelenken), Ellbogen '
    'gebeugt unter und neben der Stange.',
    {'O': 'Drücken: Stange auf der Führung schräg nach vorn oben (20° vor der Senkrechten), bis die Arme gestreckt '
          'sind (%d cm).' % round(DSP_TOP_Z * 100),
     'O2': 'Oben kurz halten.',
     'D39': 'Zurück: Stange langsam auf derselben Bahn bis vor die obere Brust senken.'},
    'Rücken an der Lehne, Kopf an der Lehne, Beine.',
    'Hohlkreuz; Rücken löst sich von der Lehne.'),
   seq_of(_DSP_KEYS),
   {'cam': [-2.4, -1.0, 1.30], 'target': [0.0, -0.05, 1.10], 'lens': 32},
   props=(G.schulterpresse_diagonal((DSP_Y0, DSP_LOW_Z), DSP_NEIG, 0.75, stapel_y=DSP_STACK_Y)
          + G.hantelbank(70, 15, (0.0, 0.44))),
   soll={'A': {'knieR': (90, 3), 'griffR': {'xyz': (None, None, 110), 'tol': 2}},
         'O': {'ellbogenR': (0, 4), 'ellbogenL': (0, 4)}})


# ---------- #3370 Push Press mit zwei Kettlebells ----------
# Wie #3355: Stand hüftbreit, zwei 16-kg-Kettlebells im Rack (Griffe 141 cm). Dip: Knie 4 → 25°, Rumpf senkrecht;
# schnell umkehren, Fersen 3 cm hoch, der Schwung treibt beide Kettlebells hoch, die Arme drücken bis gestreckt
# (Griffe 205 cm, Kugeln hinten auf den Unterarmen); langsam zurück ins Rack.
DKP_DIP = 25.0


def dkp_body(knee, heel=0.0):
    return OL['st_body'](knee, 0.0, AKP_X, AKP_OUT, heel=heel)


def dkp_poses():
    R = OL['kp_both'](dkp_body(AKP_KNEE), OL['kb_rack_arm'])
    D = OL['kp_both'](dkp_body(DKP_DIP), OL['kb_rack_arm'])
    U = OL['kp_both'](dkp_body(AKP_KNEE), OL['kb_up_arm'], 0.15)
    X = OL['lerp_pose'](R, U, 0.5)
    for sd, sx in (('L', 1), ('R', -1)):
        X['KB%sx' % sd] += sx * OL['KP_SWING']
    T = OL['kp_both'](dkp_body(AKP_KNEE, heel=0.03), OL['kb_up_arm'], 0.35)
    M = OL['kp_both'](dkp_body(AKP_KNEE), OL['kb_up_arm'], 0.35)
    O = OL['kp_both'](dkp_body(AKP_KNEE), OL['kb_up_arm'], 0.70)
    keys = [(0, 'R', R), (7, 'D', D), (11, 'X', X), (15, 'T', T), (19, 'O', O), (26, 'O2', O), (36, 'M', M),
            (42, 'U', U), (48, 'X2', X), (54, 'R2', R)]
    return timed(keys, 58)


_DKP, _DKP_KEYS = dkp_poses()
mv('ex-double-kettlebell-push-press', _DKP,
   ('Stand hüftbreit (Sprunggelenke 30 cm auseinander, Fußspitzen 15° außen), Knie 4°; zwei Kettlebells 16 kg im '
    'Rack: Griffe 141 cm vor der Brust, 15 cm auseinander, Kugeln außen auf den Unterarmen, Ellbogen an den Rippen.',
    {'D': 'Dip: Knie 25°, Rumpf bleibt senkrecht, Kettlebells bleiben im Rack.',
     'T': 'Schnell umkehren: Beine strecken, Fersen 3 cm hoch, der Schwung treibt beide Kettlebells hoch.',
     'O': 'Arme gestreckt neben den Ohren, Griffe 205 cm, Kugeln hinten auf den Unterarmen.',
     'R2': 'Langsam zurück ins Rack.'},
    'Rumpf.',
    'Gesäß zurück; Hohlkreuz.'),
   seq_of(_DKP_KEYS),
   {'cam': [-3.4, -0.7, 1.40], 'target': [0.0, 0.0, 1.20], 'lens': 32},
   props=OL['kb_rack_props']('L', OL['KB_YELLOW']) + OL['kb_rack_props']('R', OL['KB_YELLOW']),
   soll={'R': {'griffR': {'xyz': (None, None, 141), 'tol': 3}, 'knieR': (4, 3)},
         'D': {'knieR': (25, 3)},
         'O': {'ellbogenR': (0, 4), 'ellbogenL': (0, 4), 'griffR': {'xyz': (None, None, 205), 'tol': 3}}})


# ---------- #3371 Bradford Press mit Kurzhanteln ----------
# Stand, Füße hüftbreit, Knie 5° (Schultergelenke 144 cm). Zwei 10-kg-Kurzhanteln quer, Handflächen nach vorn,
# Griffmitten 68 cm auseinander (die inneren Köpfe laufen außen am Helm vorbei). Die Griffe laufen im Bogen um den
# Kopf (Mitte 166,5 cm): vorn vor den Schultern (145 cm), knapp über den Kopf (192 cm, Arme nie ganz gestreckt),
# hinten auf Höhe der hinteren Schultern (150 cm), wieder hoch und vorn ab.
DBP_FEET = {'L': (0.13, 0.0), 'R': (-0.13, 0.0)}
DBP_GX = 0.34
DBP_LEN, DBP_HEAD, DBP_RHEAD = 0.30, 0.09, 0.06
DBP_C = (0.0, 1.665)                         # Kopfmitte (y, z)
DBP_FRONT = (-0.12, 1.45)
DBP_TOP = (0.0, 1.92)
DBP_BACK = (0.12, 1.50)
_DBP_P = CX['stand'](0.0, DBP_FEET, 5.0)


def _dbp_polar(pt):
    dy, dz = pt[0] - DBP_C[0], pt[1] - DBP_C[1]
    return math.atan2(dz, dy), math.hypot(dy, dz)


def dbp_grip(u):
    """u = 0 vorn … 1 oben … 2 hinten: Griff (y, z) im Bogen um den Kopf."""
    a0, r0 = _dbp_polar(DBP_FRONT)
    a1, r1 = _dbp_polar(DBP_TOP)
    a2, r2 = _dbp_polar(DBP_BACK)
    if u <= 1:
        t = 0.5 - 0.5 * math.cos(math.pi * u)
        a, r = a0 + (a1 - a0) * t, r0 + (r1 - r0) * t
    else:
        t = 0.5 - 0.5 * math.cos(math.pi * (u - 1))
        a, r = a1 + (a2 - a1) * t, r1 + (r2 - r1) * t
    return DBP_C[0] + r * math.cos(a), DBP_C[1] + r * math.sin(a)


def dbp_pose(u):
    y, z = dbp_grip(u)
    back = max(0.0, u - 1.0)
    p = _DBP_P
    for sd, sx in (('L', 1), ('R', -1)):
        p = CA['arm_exact'](p, sd, [sx * DBP_GX, y, z], [sx, -0.3 + 0.5 * back, -0.6])
        p = HPR['dbb_grip'](p, sd, (1.0, 0.0, 0.0), (0.0, -1.0, 0.0))
    return p


def dbp_props():
    out = []
    for sd in 'LR':
        out += CA['db_in_hand'](sd, total=DBP_LEN, head=DBP_HEAD, r_head=DBP_RHEAD)
    return out


def _dbp_keys():
    """Vorn → oben (0,7 s) → hinten (0,7 s) → oben (1,0 s) → vorn (1,6 s); 96 Bilder."""
    segs = [(0, 17, 0.0, 1.0, 'U'), (17, 34, 1.0, 2.0, 'H'), (34, 58, 2.0, 1.0, 'R'), (58, 96, 1.0, 0.0, 'V')]
    keys = [(0, 'A', dbp_pose(0.0))]
    for f0, f1, u0, u1, nm in segs:
        n = max(2, round((f1 - f0) / 4))
        for i in range(1, n + 1):
            f = f0 + round((f1 - f0) * i / n)
            if f == 96:
                break
            t = 0.5 - 0.5 * math.cos(math.pi * i / n)
            name = {17: 'O', 34: 'B', 58: 'O2'}.get(f, '%s%d' % (nm, f))
            keys.append((f, name, dbp_pose(u0 + (u1 - u0) * t)))
    return timed(keys, 96)


_DBP, _DBP_KEYS = _dbp_keys()
mv('ex-dumbbell-bradford-press', _DBP,
   ('Stand, Füße hüftbreit, Knie 5°; zwei 10-kg-Kurzhanteln quer vor den Schultern (Griffe 145 cm), Griffmitten 68 cm '
    'auseinander, Handflächen nach vorn, Ellbogen unten außen.',
    {'O': 'Im Bogen knapp über den Kopf drücken (192 cm), Arme nicht ganz strecken.',
     'B': 'Hinter den Kopf senken bis auf Höhe der hinteren Schultern (150 cm), Ellbogen außen.',
     'O2': 'Wieder knapp über den Kopf.',
     'V62': 'Langsam vorn vor die Schultern senken.'},
    'Rumpf, Beine.',
    'Arme ganz strecken; Hanteln berühren Kopf oder einander; Hohlkreuz.'),
   seq_of(_DBP_KEYS),
   {'cam': [-3.0, -0.4, 1.50], 'target': [0.0, 0.0, 1.30], 'lens': 32},
   props=dbp_props(),
   soll={'A': {'griffR': {'xyz': (None, None, 145), 'tol': 3}},
         'O': {'griffR': {'xyz': (None, None, 192), 'tol': 3}},
         'B': {'griffR': {'xyz': (None, None, 150), 'tol': 3}}})


# ---------- #3372 Einarmiges Kurzhantel-Schulterdrücken ----------
# Wie #3368 (Hantelbank Lehne 85°, sit85), nur rechts eine 20-kg-Kurzhantel auf der Bahn von dop_*; die linke Hand
# liegt am Beckenkamm (BECKENKAMM) und bleibt ruhig.
def oas_pose(e):
    from ablauf_lib import BECKENKAMM, hand_body
    e = round(e, 4)
    lo, hi = DOP_ENDS['R']
    g = [lo[i] + (hi[i] - lo[i]) * e for i in range(3)]
    p = CA['arm_exact'](_DOP_P, 'R', g, [-1, -0.55, -0.5])
    p = HPR['dbb_grip'](p, 'R', (1.0, 0.0, 0.0), (0.0, -1.0, 0.0))
    t, pole, hand = BECKENKAMM
    return hand_body(p, 'L', t, pole, hand=hand)


_OAS, _OAS_KEYS = _updown(oas_pose, 24, 7, 41)
mv('ex-dumbbell-one-arm-shoulder-press', _OAS,
   ('Sitz auf der Hantelbank (Lehne 85°, Sitz 15°), Rücken an der Lehne, Füße flach, Knie 90°; rechte 20-kg-Kurzhantel '
    'neben dem rechten Ohr, Griffmitte 118 cm hoch, 35 cm rechts der Mitte, Handfläche nach vorn, Unterarm senkrecht; '
    'linke Hand am linken Beckenkamm.',
    {'O': 'Drücken: rechter Ellbogen streckt, die Hantel steigt 118 → 165 cm und wandert 12 cm nach innen.',
     'O2': 'Oben kurz halten, Arm gestreckt über der Schulter.',
     'D39': 'Absenken auf derselben Bahn zurück.'},
    'Rumpf an der Lehne, linke Hand an der Hüfte, Füße.', 'Seitneigung; Hohlkreuz.'),
   seq_of(_OAS_KEYS), {'cam': [0.0, -2.8, 1.30], 'target': [0.0, -0.10, 1.15], 'lens': 32},
   props=G.hantelbank(85, 15, (0.0, 0.44)) + CA['db_in_hand']('R', total=DOP_LEN, head=DOP_HEAD, r_head=DOP_RHEAD),
   soll={'A': {'griffR': {'xyz': (None, None, 118), 'tol': 3}, 'knieR': (90, 3)},
         'O': {'ellbogenR': (2, 3)}})


# ---------- #3373 Frog Stand ----------
# Hände flach (Handmitten 50 cm auseinander, Griffmitte 36 cm vor den Sprunggelenken), Rumpf 96° geneigt (Schultern unter
# der Hüfte). frs_pose(hy, hz, lean, ank, foot): Hüftmitte (0, hy, hz), Sprunggelenk (±x, y, z); das Knie zeigt auf die
# Rückseite des Oberarms 20–35 % über dem Ellbogen und 7 cm außen, so dass die Knieinnenseite am Oberarm liegt
# (Abstand Kniegelenk–Oberarmachse 9–10 cm). A Hocke auf den Ballen, Arme fast gestreckt, B Ellbogen 62° gebeugt und
# Knie auf den Oberarmen (Schultern über den Händen), C vorgelehnt: Schultern 12 cm vor den Händen, Füße 10 cm hoch.
FRS_HX, FRS_HY = 0.25, 0.30
FRS_BALL = [0.0, -0.87, -0.49]                 # Fuß auf dem Ballen (Zehengelenk am Boden bei Sprunggelenk 13 cm)
FRS_A = (0.12, 0.40, 68.0, (0.15, 0.10, 0.13), FRS_BALL, 0.15)
FRS_B = (0.16, 0.575, 96.0, (0.15, 0.10, 0.13), FRS_BALL, 0.07)
FRS_C = (0.06, 0.55, 96.0, (0.12, 0.10, 0.23), FRS_BALL, 0.07)


def frs_pose(hy, hz, lean, ank, foot, kout, head=None):
    from ablauf_carry import palm
    from ablauf_lib import ankle_to, body
    from lib import fk
    p = body((0.0, hy, hz), lean, head=lean - 36 if head is None else head)
    for sd, sx in (('L', 1), ('R', -1)):
        p = palm(p, sd, sx * FRS_HX, FRS_HY)
    f = fk(p, ROOT0)
    for sd, sx in (('L', 1), ('R', -1)):
        S, E = f['upperarm' + sd][0], f['forearm' + sd][0]
        K = [E[i] + 0.25 * (S[i] - E[i]) for i in range(3)]
        K[0] += sx * kout
        K[2] += 0.03
        A = [sx * ank[0], ank[1], ank[2]]
        H = joint(p, 'thigh' + sd)
        p = ankle_to(p, sd, A, pole=[K[i] - (H[i] + A[i]) / 2 for i in range(3)], foot=foot)
    return p


def frs_at(a, b, t):
    """Zwischenstand der Parameter a → b (Kosinus)."""
    t = 0.5 - 0.5 * math.cos(math.pi * t)
    mix = lambda u, v: u + (v - u) * t
    return frs_pose(mix(a[0], b[0]), mix(a[1], b[1]), mix(a[2], b[2]),
                    [mix(a[3][i], b[3][i]) for i in range(3)], a[4], mix(a[5], b[5]))


def _frs_keys():
    keys = []
    for f0, n, a, b, d in ((0, 'A', FRS_A, FRS_B, 24), (24, 'B', FRS_B, FRS_C, 24)):
        keys += [(f0 + k, n if k == 0 else '%s%d' % (n, f0 + k), frs_at(a, b, k / d)) for k in range(0, d, 6)]
    keys += [(48, 'O', frs_pose(*FRS_C)), (120, 'O2', frs_pose(*FRS_C))]
    keys += [(120 + k, 'R%d' % (120 + k), frs_at(FRS_C, FRS_A, k / 24)) for k in range(6, 24, 6)]
    return timed(keys, 144)


_FRS, _FRS_KEYS = _frs_keys()
mv('ex-frog-stand', _FRS,
   ('Auf der Matte tiefe Hocke auf den Ballen, Knie weit (Hüftgelenke 41 cm); Hände flach, Finger gespreizt nach vorn, '
    'Handmitten 50 cm auseinander, 36 cm vor den Sprunggelenken; Arme fast gestreckt (Ellbogen 20°), Knie außen neben den Oberarmen.',
    {'B': 'Auflegen: Ellbogen beugen 62°, die Ellbogen zeigen nach hinten, die Knieinnenseiten legen sich hinten an die '
          'Oberarme knapp über den Ellbogen; Schultern über den Händen, Füße noch am Boden.',
     'O': 'Vorlehnen: Schultern wandern 12 cm vor die Hände, die Füße heben 10 cm ab (Fersen zum Gesäß).',
     'O2': 'Halten: Gewicht auf den Händen, Blick nach vorn, Füße in der Luft.',
     'R126': 'Ab: Füße zurück auf den Boden, Arme strecken, Hocke.'},
    'Hände, Knie am Oberarm.', 'Nach vorn kippen; Kopf auf den Boden; Knie rutschen vom Arm.'),
   seq_of(_FRS_KEYS), {'cam': [-2.6, -0.15, 0.50], 'target': [0.0, -0.10, 0.35], 'lens': 32},
   props=[G.matte((0.0, -0.10), laengs='y')],
   soll={'B': {'ellbogenR': (62, 4)}, 'O': {'ellbogenR': (59, 4)}})


# ---------- #3374 Handstand halten ----------
# Aus dem Stand (rechter Fuß vorn, linker 35 cm dahinter, Arme über dem Kopf) kippt der gestreckte Rumpf nach vorn,
# die Hände setzen 80 cm vor dem rechten Fuß flach auf (Handmitten 40 cm, Finger nach vorn); dann dreht der Körper um
# die Schultergelenke, die senkrecht über den Handgelenken bleiben (Arme gestreckt), bis in den Handstand (Rumpf 176°:
# Sprunggelenke über den Handgelenken). Ein Bein bleibt am
# Boden, solange die Hüfte es erreicht (Sprunggelenk fest), danach ist es gestreckt und richtet sich zur Körperlinie
# aus (Fuß gestreckt). Halten mit kleinem Pendeln von ±1,5°, zurück auf demselben Weg.
HSH_YH = -0.84                      # Handmitten 80 cm vor dem rechten Fuß
HSH_HX = {'L': 0.212, 'R': 0.20}    # Handgelenke 20 cm neben der Mitte; links 1,2 cm weiter außen (längerer Arm)
HSH_FEET = {'R': (-0.10, 0.0), 'L': (0.10, 0.35)}
HSH_HIP0 = (0.0, 0.175, 0.925)      # Stand: Hüftmitte zwischen den Füßen
HSH_LEAN_A = 100.0                  # Rumpf beim Aufsetzen der Hände
HSH_LEAN_H = 176.0                  # Handstand: Sprunggelenke senkrecht über den Handgelenken
HSH_SY = HSH_YH + 0.11              # Schultergelenke senkrecht über den Handgelenken
HSH_D_OFF, HSH_D_UP = 0.835, 0.25   # Bein löst sich ab diesem Abstand Hüfte–Sprunggelenk, ist 25 cm später in Linie


def _hsh_shoulders(p):
    a, b = joint(p, 'upperarmL'), joint(p, 'upperarmR')
    return [(a[i] + b[i]) / 2 for i in range(3)]


def hsh_trunk(lean, sh):
    """Gestreckter Rumpf um lean nach vorn, Mitte der Schultergelenke bei sh."""
    from ablauf_lib import body
    p = body((0.0, 0.0, 1.0), lean)
    c = _hsh_shoulders(p)
    for i, k in enumerate(('dx', 'dy', 'dz')):
        p[k] += sh[i] - c[i]
    return p


def _hsh_palms(p):
    from ablauf_carry import palm
    for sd, sx in (('L', 1), ('R', -1)):
        p = palm(p, sd, sx * HSH_HX[sd], -HSH_YH)
    return p


def _hsh_height():
    """Höhe der Schultergelenke, bei der das rechte Handgelenk mit gestrecktem Arm 5,2 cm über dem Boden ist."""
    from lib import fk
    lo, hi = 0.56, 0.60
    for _ in range(25):
        hs = (lo + hi) / 2
        f = fk(_hsh_palms(hsh_trunk(HSH_LEAN_H, [0.0, HSH_SY, hs])), ROOT0)
        lo, hi = (hs, hi) if f['forearmR'][1][2] < 0.052 else (lo, hs)
    return round(hs, 4)


HSH_HS = _hsh_height()


def _hsh_legs(p, lean):
    """Beine nach der Regel oben: Fuß am Boden, solange erreichbar, sonst gestreckt zur Körperlinie."""
    from ablauf_lib import FOOT_FLAT, ankle_to
    a = math.radians(lean)
    line = [0.0, math.sin(a), -math.cos(a)]          # Körperlinie von der Hüfte weg (von den Schultern weg)
    for sd in 'LR':
        x, y = HSH_FEET[sd]
        foot = [x, y, 0.088]
        h = joint(p, 'thigh' + sd)
        v = [foot[i] - h[i] for i in range(3)]
        d = math.sqrt(sum(c * c for c in v))
        if d <= HSH_D_OFF:
            p = ankle_to(p, sd, foot, near=p)
            continue
        k = min(1.0, (d - HSH_D_OFF) / HSH_D_UP)
        k = 0.5 - 0.5 * math.cos(math.pi * k)
        u = [c / d for c in v]
        w = [u[i] + (line[i] - u[i]) * k for i in range(3)]
        sx = 0.012 if sd == 'L' else -0.012                     # Beine leicht geschlossen, nicht überkreuzt
        w = [w[0] * (1 - k) + sx * k, w[1], w[2]]
        ft = [FOOT_FLAT[i] + (w[i] - FOOT_FLAT[i]) * k for i in range(3)]
        p['thigh' + sd] = dir_to('thigh' + sd, w)
        p['shin' + sd] = dir_to('shin' + sd, w)
        p['foot' + sd] = dir_to('foot' + sd, ft)
    return p


def _hsh_hip(p):
    a, b = joint(p, 'thighL'), joint(p, 'thighR')
    return [(a[i] + b[i]) / 2 for i in range(3)]


HSH_HIPA = _hsh_hip(hsh_trunk(HSH_LEAN_A, [0.0, HSH_SY, HSH_HS]))


def hsh_down(v):
    """v = 0 Stand, Arme über dem Kopf; 1 Hände am Boden (Rumpf 100°)."""
    from ablauf_lib import body
    v = round(v, 4)
    if v >= 1.0:
        return hsh_up(0.0)
    lean = HSH_LEAN_A * v
    hip = [HSH_HIP0[i] + (HSH_HIPA[i] - HSH_HIP0[i]) * v for i in range(3)]
    p = body(hip, lean)
    a = math.radians(lean + (180.0 - HSH_LEAN_A) * v)
    for sd, sx in (('L', 1), ('R', -1)):
        for b in ('upperarm', 'forearm', 'hand'):
            p[b + sd] = dir_to(b + sd, [sx * 0.06, -math.sin(a), math.cos(a)])
    return _hsh_legs(p, lean)


def hsh_up(u, sway=0.0):
    """u = 0 Hände gerade aufgesetzt (Rumpf 100°), 1 Handstand (176°); sway: Pendeln im Handstand (Grad)."""
    u = round(u, 4)
    lean = HSH_LEAN_A + (HSH_LEAN_H - HSH_LEAN_A) * u + sway
    p = _hsh_palms(hsh_trunk(lean, [0.0, HSH_SY, HSH_HS]))
    return _hsh_legs(p, lean)


def _hsh_keys():
    """Stand → Hände auf (0,6 s) → Handstand (0,8 s) → halten mit Pendeln (3,6 s) → zurück (0,6 + 0,4 s); 144 Bilder."""
    ease = lambda t: 0.5 - 0.5 * math.cos(math.pi * t)
    keys = [(0, 'S', hsh_down(0.0))]
    for f in range(3, 14, 3):
        keys.append((f, 'V%d' % f, hsh_down(ease(f / 14))))
    keys.append((14, 'A', hsh_up(0.0)))
    for f in range(17, 33, 3):
        keys.append((f, 'W%d' % f, hsh_up(ease((f - 14) / 19))))
    keys.append((33, 'H', hsh_up(1.0)))
    for f, sw in ((48, 1.5), (63, -1.0), (78, 1.2), (93, -1.5), (108, 0.8)):
        keys.append((f, 'P%d' % f, hsh_up(1.0, sw)))
    keys.append((120, 'Z', hsh_up(1.0)))
    for f in range(123, 133, 3):
        keys.append((f, 'B%d' % f, hsh_up(1.0 - ease((f - 120) / 14))))
    keys.append((134, 'E', hsh_up(0.0)))
    for f in range(136, 144, 3):
        keys.append((f, 'R%d' % f, hsh_down(1.0 - ease((f - 134) / 10))))
    return timed(keys, 144)


_HSH, _HSH_KEYS = _hsh_keys()
mv('ex-handstand-hold', _HSH,
   ('Stand auf der Matte, rechter Fuß vorn, linker 35 cm dahinter, Arme gestreckt über dem Kopf.',
    {'A': 'Gestreckter Rumpf kippt nach vorn, die Hände setzen 80 cm vor dem rechten Fuß flach auf (Handmitten 40 cm, '
          'Finger nach vorn); das linke Bein hebt gestreckt nach hinten ab.',
     'H': 'Hochschwingen: der Körper dreht um die Schultergelenke über den Händen, linkes Bein voraus, das rechte drückt '
          'ab und folgt; Beine schließen über den Händen.',
     'Z': 'Halten: Arme gestreckt, Schultergelenke %d cm über dem Boden, Körper eine Linie, Zehen gestreckt; kleines '
          'Pendeln wird mit den Fingern ausgeglichen.' % round(HSH_HS * 100),
     'E': 'Herunterkommen: auf demselben Weg, das rechte Bein setzt zuerst auf.',
     'R139': 'Aufrichten in den Stand.'},
    'Arme gestreckt, Hände, Körperlinie im Handstand.', 'Hohlkreuz (Bananenhaltung); Ellbogen beugen.'),
   seq_of(_HSH_KEYS),
   {'cam': [-4.0, -0.40, 1.10], 'target': [0.0, -0.40, 0.95], 'lens': 30},
   props=[G.matte((0.0, -0.40), 'y')],
   soll={'Z': {'ellbogenR': (2, 4)}})


# ---------- #3375 Handstand ----------
# Aus dem Stand (rechter Fuß vorn) die Hände 80 cm vor dem rechten Sprunggelenk flach aufsetzen (Finger nach vorn, −y),
# links gestreckt hochschwingen, rechts folgt; im Handstand stehen Schultergelenke, Hüftgelenke und Sprunggelenke
# senkrecht über den Griffmitten (Rumpfneigung 168: dort liegt die Linie Schulter–Hüfte senkrecht, Hüfte 0°).
# hst_hands stellt den Rumpf so, dass die Schultermitte um beta Grad Richtung +y über den Händen liegt und beide Arme
# gestreckt (Ellbogen 3°) die Griffpunkte erreichen.
HST_HY = -0.80
HST_HOLD = 168.0


def hst_dir(t):
    a = math.radians(t)
    return [0.0, -math.sin(a), math.cos(a)]


def hst_leg(p, sd, d, t):
    """Bein gestreckt in Weltrichtung d, Fuß gestreckt (30° aus der Beinlinie zur Bauchseite)."""
    m = math.sqrt(sum(c * c for c in d))
    d = [c / m for c in d]
    a = math.radians(t)
    n = [0.0, -math.cos(a), -math.sin(a)]
    f = [d[i] + 0.55 * n[i] for i in range(3)]
    p = dict(p)
    for b in ('thigh', 'shin'):
        p[b + sd] = dir_to(b + sd, d)
    p['foot' + sd] = dir_to('foot' + sd, f)
    return p


def hst_legs(p, legs, t):
    from ablauf_lib import ankle_to
    for sd, d in legs.items():
        p = ankle_to(p, sd, list(d[1]), pole=(0.0, -1.0, 0.0)) if isinstance(d, tuple) else hst_leg(p, sd, d, t)
    return p


def hst_hands(t, beta, legs):
    import messung
    from ablauf_lib import body, hand_to
    p0 = body((0.0, 0.0, 0.0), t)
    S = [(joint(p0, 'upperarmL')[i] + joint(p0, 'upperarmR')[i]) / 2 for i in range(3)]
    b = math.radians(beta)

    def make(L):
        q = dict(p0)
        tgt = [0.0, HST_HY + L * math.sin(b), 0.05 + L * math.cos(b)]
        for i, c in enumerate(('dx', 'dy', 'dz')):
            q[c] = p0[c] + tgt[i] - S[i]
        for sd, sx in (('L', 1), ('R', -1)):
            q = hand_to(q, sd, [joint(q, 'upperarm' + sd)[0], HST_HY, 0.05], [sx * 0.3, 1.0, 0.0],
                        hand=[0.0, -1.0, -0.02])
        return hst_legs(q, legs, t)
    lo, hi = 0.40, 0.75
    for _ in range(26):
        m = (lo + hi) / 2
        w = messung.winkel(make(m), ROOT0)[0]
        lo, hi = (m, hi) if max(w['ellbogenL'], w['ellbogenR']) > 3.0 else (lo, m)
    return make((lo + hi) / 2)


def hst_stand(t, hip, legs):
    """Ohne Handkontakt: Rumpf t Grad geneigt, Arme gestreckt in Rumpfrichtung über dem Kopf."""
    from ablauf_lib import body
    p = body(hip, t)
    d = hst_dir(t)
    for sd in 'LR':
        for b in ('upperarm', 'forearm', 'hand'):
            p[b + sd] = dir_to(b + sd, d)
    return hst_legs(p, legs, t)


HST_FR = ('a', (-0.09, 0.0, 0.088))      # rechtes Sprunggelenk am Boden (Standfuß)
HST_FL = ('a', (0.09, 0.40, 0.088))      # linkes Sprunggelenk 40 cm dahinter


def _hst_keys():
    up = [0.0, 0.0, 1.0]
    S = hst_stand(0.0, (0.0, 0.20, 0.895), {'L': HST_FL, 'R': HST_FR})
    S1 = hst_stand(70.0, (0.0, 0.08, 0.80), {'L': HST_FL, 'R': HST_FR})
    P = hst_hands(125.0, 35.0, {'L': hst_dir(125.0 + 192.0), 'R': HST_FR})
    K0 = hst_hands(145.0, 22.0, {'L': [0.0, 0.45, 0.9], 'R': [0.0, 0.5, -0.85]})
    K = hst_hands(160.0, 10.0, {'L': [0.0, 0.2, 1.0], 'R': [0.0, 0.9, 0.3]})
    K2 = hst_hands(165.0, 4.0, {'L': [0.0, 0.05, 1.0], 'R': [0.0, 0.45, 0.9]})
    H = hst_hands(HST_HOLD, 0.0, {'L': up, 'R': up})
    Ha = hst_hands(HST_HOLD, 1.5, {'L': up, 'R': up})
    Hb = hst_hands(HST_HOLD, -1.5, {'L': up, 'R': up})
    keys = [(0, 'A', S), (10, 'S1', S1), (19, 'P', P), (24, 'K0', K0), (29, 'K', K), (34, 'K2', K2), (38, 'H', H),
            (64, 'Ha', Ha), (90, 'Hb', Hb), (115, 'H2', H), (119, 'R2', K2), (124, 'R1', K), (128, 'R0', K0),
            (132, 'Z', P), (138, 'Z1', S1)]
    return timed(keys, 144)


_HST, _HST_KEYS = _hst_keys()
mv('ex-handstand', _HST,
   ('Stand auf der Matte, rechter Fuß 40 cm vor dem linken, Arme gestreckt über dem Kopf.',
    {'P': 'Aufsetzen: Rumpf kippt nach vorn, rechtes Knie beugt (51°), die Hände setzen flach 80 cm vor dem rechten '
          'Fuß auf, Finger nach vorn; das linke Bein hebt sich gestreckt in Linie mit dem Rumpf.',
     'K': 'Schwung: das linke Bein schwingt gestreckt nach oben, das rechte drückt ab und folgt.',
     'H': 'Halten: Beine geschlossen, Körper eine Linie senkrecht über den Händen, Schultergelenke 58 cm, '
          'Hüftgelenke 107 cm, Sprunggelenke 192 cm.',
     'Ha': 'Finger korrigieren: die Schultern pendeln 1–2 cm über den Händen.',
     'R2': 'Zurück: das rechte Bein senkt sich zuerst, dann das linke, zurück in den Stand.'},
    'Arme gestreckt, Hände.',
    'Hohlkreuz (Bananenhaltung); Ellbogen beugen.'),
   seq_of(_HST_KEYS), {'cam': [-4.0, -0.40, 1.10], 'target': [0.0, -0.40, 0.95], 'lens': 40},
   props=[G.matte((0.0, -0.40), 'y')],
   soll={'H': {'ellbogenR': (3, 3), 'ellbogenL': (3, 3), 'knieR': (0, 4), 'huefteR': (0, 5),
               'schulterR': {'xyz': (None, None, 58), 'tol': 3}},
         'P': {'knieR': (51, 6)}})


# ---------- #3376 Steiles Schrägbankdrücken an der Multipresse ----------
# Wie #2981/#3024 (ism_*, ssi_* in ablauf_horizontal_press), Lehne 55°, Sitz 15°, Obergriff 65 cm. Die Führung hält die
# Stange senkrecht über der oberen Brust unter dem Schlüsselbein (6 cm von den Schultergelenken zur Hüfte, 13 cm vor der
# Rumpfachse); oben so hoch, wie beide Arme gestreckt reichen; unten Ellbogen unter den Händen.
HIS_DEG = 55
HIS_GX = 0.325


def his_ends():
    p = CX['lying'](HIS_DEG, HPR['IBP2_PIVOT'], feet_x=0.25)
    H, S, u, n = HP['trunk_axes'](p)
    n = [0.0, -u[2], u[1]]
    low = [0.0] + [S[i] - HPR['IBP2_DOWN'] * u[i] + HPR['IBP2_FRONT'] * n[i] for i in (1, 2)]
    reach = HPR['bp_reach']
    lo, hi = -0.03, 0.03
    for _ in range(30):
        dx = (lo + hi) / 2
        d = reach(p, 'L', dx + HIS_GX, low[1]) - reach(p, 'R', dx - HIS_GX, low[1])
        lo, hi = (dx, hi) if d > 0 else (lo, dx)
    top = [dx, low[1], min(reach(p, 'L', dx + HIS_GX, low[1]), reach(p, 'R', dx - HIS_GX, low[1]))]
    return p, top, low


_HIS_P, HIS_TOP, HIS_LOW = his_ends()


def his_pose(e):
    e = round(e, 4)
    bar = [HIS_TOP[0] * (1 - e), HIS_LOW[1], HIS_TOP[2] + (HIS_LOW[2] - HIS_TOP[2]) * e]
    return HPR['bp_arms'](_HIS_P, bar, HIS_GX, HIS_LOW[1], low=HIS_LOW[2])


_HIS, _HIS_KEYS = _updown(his_pose, 34, 5, 24)
_HIS['P'] = his_pose(0.0)
_HIS_KEYS = _HIS_KEYS + [('P', 9)]
mv('ex-high-incline-smith-machine-press', _HIS,
   ('Hantelbank Lehne 55°, Sitz 15° in der Multipresse: Gesäß in der Ecke, Rücken an der Lehne, Füße flach; Obergriff '
    '65 cm, Stange aus den Haken gedreht senkrecht über der oberen Brust, Arme gestreckt (154 cm).',
    {'O': 'Senken: Stange senkrecht in der Führung auf die obere Brust unter dem Schlüsselbein (99 cm), Ellbogen unter '
          'den Händen.',
     'O2': 'Unten kurz.',
     'D44': 'Drücken: senkrecht nach oben, bis die Arme gestreckt sind; oben kurz halten.'},
    'Rücken an der Lehne.',
    'Abprallen; Gesäß hebt.'),
   seq_of(_HIS_KEYS),
   {'cam': [-2.4, -1.6, 1.5], 'target': [0.0, 0.25, 1.0], 'lens': 30},
   props=G.multipresse(round(HIS_LOW[1], 4), 'BB', scheiben=1) + G.hantelbank(HIS_DEG, 15, HPR['IBP2_PIVOT']),
   soll={'A': {'ellbogenR': (2, 4), 'griffR': {'xyz': (None, None, 154), 'tol': 3}},
         'O': {'griffR': {'xyz': (None, None, 99), 'tol': 3}}})


# ---------- #3377 Handstand-Liegestütz an der Wand ----------
# Handstand mit dem Rücken zur Wand (Finger zur Wand, −y): Griffmitten 20 cm vor der Wand (der Helm braucht Platz),
# Handgelenke 55 cm auseinander, Fersen an der Wand. Die Schultermitte wandert gerade schräg nach unten zur Bauchseite
# (+y), bis der Helm auf der gefalteten Matte (5 cm) aufsetzt: Kopf vor den Händen (Dreieck). Der gestreckte Körper lehnt
# dabei stärker an, die Fersen gleiten an der Wand hinunter (Rumpfneigung je Pose per Bisektion: Ferse an der Wand).
# Ellbogen nach außen und zu den Füßen. Der Kopf ist 15° zur Bauchseite geneigt (Blick auf den Boden vor den Händen).
HPU2_HX = 0.275                     # Handgelenke 27,5 cm neben der Mitte
HPU2_GY = -0.80                     # Griffmitten
HPU2_WALL = -1.00                   # Wandfläche 20 cm hinter den Griffmitten
HPU2_HEEL = 0.06                    # Ferse 6 cm hinter dem Sprunggelenk
HPU2_NECK = 15.0                    # Kopf zur Bauchseite


def _hpu2_mid(p, a, b):
    A, B = joint(p, a), joint(p, b)
    return [(A[i] + B[i]) / 2 for i in range(3)]


def hpu2_raw(sh, t):
    """Gestreckter Körper mit Rumpfneigung t, Schultermitte bei sh, Hände flach, Beine in der Körperlinie."""
    from ablauf_lib import body, hand_to
    p = body((0.0, 0.0, 1.0), t, head=t + HPU2_NECK)
    c = _hpu2_mid(p, 'upperarmL', 'upperarmR')
    for i, k in enumerate(('dx', 'dy', 'dz')):
        p[k] += sh[i] - c[i]
    for sd, sx in (('L', 1), ('R', -1)):
        p = hand_to(p, sd, [sx * HPU2_HX, HPU2_GY, 0.05], [sx * 0.6, 0.35, 1.0], hand=[0.0, -1.0, -0.02])
    S, H = _hpu2_mid(p, 'upperarmL', 'upperarmR'), _hpu2_mid(p, 'thighL', 'thighR')
    d = [H[i] - S[i] for i in range(3)]
    for sd in 'LR':
        p = hst_leg(p, sd, d, t)
    return p


def hpu2_pose(sh):
    """Rumpfneigung so, dass die Fersen die Wand berühren (größere Neigung: Füße näher zur Wand)."""
    lo, hi = 160.0, 200.0
    for _ in range(24):
        m = (lo + hi) / 2
        p = hpu2_raw(sh, m)
        y = min(joint(p, 'footL')[1], joint(p, 'footR')[1]) - HPU2_HEEL
        lo, hi = (m, hi) if y > HPU2_WALL else (lo, m)
    return hpu2_raw(sh, (lo + hi) / 2)


HPU2_TOP = [0.0, -0.68, 0.59]       # Schultermitte oben: Arme gestreckt (Ellbogen 2°), Kopf zwischen den Händen
HPU2_LOW = [0.0, -0.6242, 0.4713]   # unten: Scheitel des Helms auf der Matte (5 cm), per Bisektion


def hpu2_at(e):
    return hpu2_pose([HPU2_TOP[i] + (HPU2_LOW[i] - HPU2_TOP[i]) * e for i in range(3)])


_HPU2, _HPU2_KEYS = _updown(hpu2_at, 31, 5, 36)
mv('ex-hspu', _HPU2,
   ('Handstand mit dem Rücken zur Wand: Griffmitten 20 cm vor der Wand, Handgelenke 55 cm auseinander, Finger zur '
    'Wand; Fersen an der Wand, Arme gestreckt (Schultergelenke 59 cm), Körper gerade.',
    {'O': 'Senken: Ellbogen beugen nach außen bis 68°, die Schultern gehen 12 cm tiefer und 6 cm von der Wand weg, der '
          'Helm setzt 17 cm vor den Händen auf der gefalteten Matte auf (Dreieck); die Fersen gleiten an der Wand '
          'nach unten.',
     'O2': 'Unten kurz halten.',
     'D50': 'Zurück in den Handstand drücken.'},
    'Körper gerade, Hände, Fersen an der Wand.', 'Kopf schlägt auf; Hohlkreuz.'),
   seq_of(_HPU2_KEYS),
   {'cam': [-3.8, 0.40, 1.00], 'target': [0.0, -0.75, 0.95], 'lens': 30},
   props=[G.quader(-1.2, 1.2, HPU2_WALL - 0.15, HPU2_WALL, 0.0, 2.6, '#5A6070'),
          G.quader(-0.20, 0.20, -0.82, -0.47, 0.0, 0.05, '#3C4250')],
   soll={'A': {'ellbogenR': (2, 4)}, 'O': {'ellbogenR': (68, 5)}})


# ---------- #3378 Schräges Überkopfdrücken mit Kurzhanteln ----------
# Hantelbank Lehne 45°, Sitz 15° (Schultergelenke 91 cm), zwei 12-kg-Kurzhanteln. Wie #3368, nur im Bezug der Lehne:
# unten neben den Schultern (Griffmitten 70 cm auseinander, 12 cm vor und 14 cm kopfwärts der Schultergelenke),
# Hantelachsen quer, Handflächen von der Lehne weg; senkrecht zur Lehne drücken bis zum gestreckten Arm.
IOP_INC = 45
IOP_LEN, IOP_HEAD, IOP_RHEAD = 0.32, 0.10, 0.065
IOP_LOW_X, IOP_TOP_X = 0.35, 0.23
IOP_LOW_N, IOP_LOW_U = 0.12, 0.14
_IOP_P = CX['lying'](IOP_INC, (0.0, 0.44), feet_x=0.25)
_IOP_U = [0.0, math.cos(math.radians(IOP_INC)), math.sin(math.radians(IOP_INC))]      # Lehne hinauf
_IOP_N = [0.0, -math.sin(math.radians(IOP_INC)), math.cos(math.radians(IOP_INC))]     # senkrecht zur Lehne


def iop_ends(sd):
    sx = 1 if sd == 'L' else -1
    S = joint(_IOP_P, 'upperarm' + sd)
    L = CA['_arm_len'](sd) - 1e-4
    lo = [sx * IOP_LOW_X] + [S[i] + IOP_LOW_N * _IOP_N[i] + IOP_LOW_U * _IOP_U[i] for i in (1, 2)]
    dx = sx * IOP_TOP_X - S[0]
    r = math.sqrt(L * L - dx * dx)
    hi = [sx * IOP_TOP_X] + [S[i] + r * _IOP_N[i] for i in (1, 2)]
    return lo, hi


IOP_ENDS = {sd: iop_ends(sd) for sd in 'LR'}


def iop_pose(e):
    e = round(e, 4)
    p = _IOP_P
    for sd, sx in (('L', 1), ('R', -1)):
        lo, hi = IOP_ENDS[sd]
        g = [lo[i] + (hi[i] - lo[i]) * e for i in range(3)]
        pole = [sx] + [0.55 * _IOP_N[i] - 0.5 * _IOP_U[i] for i in (1, 2)]
        p = CA['arm_exact'](p, sd, g, pole)
        p = HPR['dbb_grip'](p, sd, (1.0, 0.0, 0.0), tuple(_IOP_N))
    return p


def iop_props():
    out = G.hantelbank(IOP_INC, 15, (0.0, 0.44))
    for sd in 'LR':
        out += CA['db_in_hand'](sd, total=IOP_LEN, head=IOP_HEAD, r_head=IOP_RHEAD)
    return out


_IOP, _IOP_KEYS = _updown(iop_pose, 24, 7, 41)
mv('ex-incline-overhead-press-dumbbell', _IOP,
   ('An die Hantelbank gelehnt (Lehne 45°, Sitz 15°), Rücken an der Lehne, Füße flach; Schultergelenke 91 cm. Zwei '
    '12-kg-Kurzhanteln neben den Schultern, Griffmitten 109 cm hoch und 70 cm auseinander, Hantelachsen quer, '
    'Handflächen von der Lehne weg; Ellbogen etwa 45° vom Körper, 130° gebeugt.',
    {'O': 'Drücken senkrecht zur Lehne: die Hanteln steigen 109 → 134 cm, bis die Arme gestreckt sind (43 cm vor den '
          'Schultergelenken, 46 cm auseinander).',
     'O2': 'Oben kurz halten, Hanteln berühren sich nicht.',
     'D39': 'Absenken auf derselben Bahn zurück neben die Schultern.'},
    'Rücken an der Lehne, Füße.', 'Hohlkreuz; Hanteln schlagen oben zusammen.'),
   seq_of(_IOP_KEYS), {'cam': [-3.0, -0.7, 1.20], 'target': [0.0, 0.05, 1.00], 'lens': 34},
   props=iop_props(),
   soll={'A': {'griffR': {'xyz': (None, None, 109), 'tol': 3}},
         'O': {'ellbogenR': (2, 3), 'ellbogenL': (2, 3), 'griffR': {'xyz': (None, None, 133), 'tol': 3}}})


# ---------- #3379 Iron Cross mit Kurzhanteln ----------
# Stand, Fersen 35 cm (sq_body aus ablauf_squat), zwei 4-kg-Kurzhanteln, Arme gestreckt seitlich waagrecht (T),
# Handflächen nach vorn, Hantelachsen senkrecht. In die Kniebeuge (Hüftgelenke 93 → 50 cm, Knie 115°, Rumpf 40° vor)
# und dabei die gestreckten Arme waagrecht auf Schulterhöhe nach vorn zusammenführen (Griffmitten 10 cm auseinander);
# die Handflächen zeigen dann zueinander. Beim Aufstehen wieder öffnen.
IRC_SQ = _load('ablauf_squat')
IRC_TOP = (4.0, 2.0)
IRC_LOW = (115.18, 40.0)                 # Hüftgelenke 50 cm (Bisektion)
IRC_HY = (0.03, 0.14)                    # Becken hinter den Sprunggelenken oben, unten
IRC_GX = 0.05                            # Griffmitte unten 5 cm von der Mitte
IRC_LEN, IRC_HEAD, IRC_RHEAD = 0.28, 0.07, 0.05


def irc_pose(e):
    e = round(e, 4)
    k = IRC_TOP[0] + (IRC_LOW[0] - IRC_TOP[0]) * e
    lean = IRC_TOP[1] + (IRC_LOW[1] - IRC_TOP[1]) * e
    p = IRC_SQ['sq_body'](k, lean, IRC_HY[0] + (IRC_HY[1] - IRC_HY[0]) * e)
    for sd, sx in (('L', 1), ('R', -1)):
        S = joint(p, 'upperarm' + sd)
        L = CA['_arm_len'](sd) - 1e-4
        te = math.acos((IRC_GX - abs(S[0])) / L)
        t = te * e
        g = [S[0] + sx * L * math.cos(t), S[1] - L * math.sin(t), S[2]]
        p = CA['arm_exact'](p, sd, g, [0.0, 0.3, -1.0])
        p = HPR['dbb_grip'](p, sd, (0.0, 0.0, 1.0), (-sx * math.sin(t), -math.cos(t), 0.0))
    return p


def irc_props():
    out = []
    for sd in 'LR':
        out += CA['db_in_hand'](sd, total=IRC_LEN, head=IRC_HEAD, r_head=IRC_RHEAD)
    return out


_IRC, _IRC_KEYS = _updown(irc_pose, 38, 5, 43)
mv('ex-iron-cross', _IRC,
   ('Stand, Fersen 35 cm, Füße leicht nach außen; in jeder Hand eine 4-kg-Kurzhantel, Arme gestreckt seitlich '
    'waagrecht auf Schulterhöhe (T, Griffe 143 cm), Handflächen nach vorn, Hantelachsen senkrecht.',
    {'O': 'In die Kniebeuge (Hüftgelenke 93 → 50 cm, Knie 115°, Rumpf 40° vor); zugleich schwenken die gestreckten '
          'Arme waagrecht nach vorn zusammen, bis die Hanteln vor der Brust 10 cm auseinander sind (83 cm hoch).',
     'O2': 'Unten kurz halten.',
     'D52': 'Aufstehen und die Arme wieder seitlich in die T-Haltung öffnen.'},
    'Ellbogen gestreckt, Arme auf Schulterhöhe.', 'Arme sinken unter die Schultern; Fersen heben ab.'),
   seq_of(_IRC_KEYS), {'cam': [-1.5, -2.6, 1.20], 'target': [0.0, -0.10, 0.95], 'lens': 30},
   props=irc_props(),
   soll={'A': {'ellbogenR': (2, 4), 'ellbogenL': (2, 4)},
         'O': {'ellbogenR': (2, 4), 'ellbogenL': (2, 4), 'knieR': (115, 3)}})


# ---------- #3380 Kettlebell Press ----------
# Stand wie #3355, aber nur die rechte Kettlebell (16 kg) im Rack; die linke Hand hängt locker neben dem Oberschenkel.
# Drücken wie akp_side (Kugel dreht außen um den Unterarm nach hinten, Griff 205 cm), 1,0 s hoch, 0,3 s oben,
# 1,7 s zurück: eine Wiederholung rechts (beidseitig = rechts arbeitet).
def kbp_rack():
    return OL['kb_rack_arm'](OL['st_body'](AKP_KNEE, 0.0, AKP_X, AKP_OUT), 'R')


def kbp_keys():
    R = kbp_rack()
    M1, M2, O = (OL['kb_up_arm'](R, 'R', u) for u in (0.15, 0.35, 0.70))
    X = OL['lerp_pose'](R, M1, 0.5)
    X['KBRx'] -= OL['KP_SWING']
    return [(0, 'R', R), (6, 'X', X), (12, 'M', M1), (18, 'N', M2), (24, 'O', O), (31, 'O2', O),
            (42, 'P', M2), (52, 'Q', M1), (62, 'Y', X)]


_KBP, _KBP_KEYS = timed(kbp_keys(), 72)
mv('ex-kb-press', _KBP,
   ('Stand hüftbreit (Sprunggelenke 30 cm auseinander, Fußspitzen 15° außen), Knie 4°; rechte Kettlebell 16 kg im '
    'Rack: Griff 141 cm vor dem Schlüsselbein, Kugel außen auf dem Unterarm, Ellbogen an den Rippen; linke Hand locker.',
    {'X': 'Der Ellbogen löst sich von den Rippen und schwenkt nach außen, die Kugel dreht außen um den Unterarm.',
     'O': 'Arm gestreckt neben dem Ohr, Griff 205 cm über der Schulter, Kugel hinten auf dem Unterarm.',
     'P': 'Langsam denselben Weg zurück ins Rack (1,7 s).'},
    'Rumpf, Beine, linke Hand.',
    'Seitneigen; Handgelenk knickt nach hinten.'),
   seq_of(_KBP_KEYS),
   {'cam': [-1.7, -2.9, 1.50], 'target': [0.0, 0.0, 1.20], 'lens': 32},
   props=OL['kb_rack_props']('R', OL['KB_YELLOW']),
   soll={'R': {'griffR': {'xyz': (None, None, 141), 'tol': 3}},
         'O': {'ellbogenR': (0, 4), 'griffR': {'xyz': (None, None, 205), 'tol': 3}}})


# ---------- #3381 Arnold Press mit Kettlebell ----------
# Stand hüftbreit wie #3355 (Sprunggelenke 15 cm neben der Mitte, Fußspitzen 15° außen, Knie 4°), eine 16-kg-
# Kettlebell rechts. Anfang im Rack (Oberarm 20° vor, Ellbogen vorn, Griff 141 cm vor der Brust), aber Handfläche zum
# Gesicht: die Kugel liegt vorn am Handrücken. Beim Drücken schwenkt der Ellbogen nach außen, der Unterarm dreht 180°
# außen herum; oben Arm gestreckt neben dem Ohr (Griff 205 cm), Handfläche nach vorn, Kugel hinten auf dem Unterarm.
# Die Kugel liegt immer auf der Handrückenseite am Handgelenk (wie kb_rack / kb_up_arm). Linker Arm hängt.
def kap_body():
    return OL['st_body'](AKP_KNEE, 0.0, AKP_X, AKP_OUT)


def kap_ends(p):
    """(Griff unten im Rack, Griff oben gestreckt) rechts."""
    R = OL['kb_rack_arm'](p, 'R')
    O = OL['kb_up_arm'](p, 'R', 0.70)
    return OL['_grip'](R, 'R'), OL['_grip'](O, 'R')


def kap_bell(q, sd='R'):
    """Kugelmitte auf der Handrückenseite am Handgelenk."""
    from lib import fk
    sx = 1 if sd == 'L' else -1
    e, w = fk(q, ROOT0)['forearm' + sd]
    f = [w[i] - e[i] for i in range(3)]
    n = math.sqrt(sum(c * c for c in f))
    f = [c / n for c in f]
    a = HPR['dbb_axis'](q, sd)
    pal = [-sx * c for c in (f[1] * a[2] - f[2] * a[1], f[2] * a[0] - f[0] * a[2], f[0] * a[1] - f[1] * a[0])]
    k = sum(pal[i] * f[i] for i in range(3))
    back = [-(pal[i] - k * f[i]) for i in range(3)]
    m = math.sqrt(sum(c * c for c in back))
    c = [w[i] - 0.09 * f[i] + 0.11 * back[i] / m for i in range(3)]
    return dict(q, **{'KB' + sd + 'x': c[0], 'KB' + sd + 'y': c[1], 'KB' + sd + 'z': c[2]})


def _kap_s(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3 - 2 * t)


def kap_arm(p, ends, e):
    """e = 0 Rack (Handfläche zum Gesicht) … 1 oben (Handfläche nach vorn)."""
    sd, sx = 'R', -1
    lo, hi = ends
    bulge = 0.08 * math.sin(math.pi * min(e / 0.8, 1.0))                  # Spirale: nach außen über die Mitte
    g = [lo[0] + (hi[0] - lo[0]) * e + sx * bulge,
         lo[1] + (hi[1] - lo[1]) * e,
         lo[2] + (hi[2] - lo[2]) * e]
    w = _kap_s(e / 0.6)                                                      # Ellbogen schwenkt nach außen
    pole = [sx * (0.25 + 0.75 * w), -0.3 * (1 - w) + 0.1 * w, -1.0 * (1 - w) - 0.2 * w]
    q = CA['arm_exact'](p, sd, g, pole)
    r = math.pi * _kap_s(e / 0.9)                                            # Drehung über den ganzen Weg
    palm = (sx * math.sin(r), math.cos(r), 0.0)                              # +y = zum Gesicht, außen herum
    want = (math.cos(r), -sx * math.sin(r), 0.0)
    q = HPR['dbb_grip'](q, sd, want, palm)
    return kap_bell(q, sd)


_KAP_P = kap_body()
KAP_ENDS = kap_ends(_KAP_P)


def kap_pose(e):
    return kap_arm(_KAP_P, KAP_ENDS, round(e, 4))


_KAP, _KAP_KEYS = _updown(kap_pose, 29, 7, 41)
mv('ex-kettlebell-arnold-press', _KAP,
   ('Stand hüftbreit (Sprunggelenke 30 cm auseinander, Fußspitzen 15° außen), Knie 4°; eine Kettlebell 16 kg rechts '
    'vor der Schulter: Griff 141 cm vor der Brust, Oberarm 20° vor, Ellbogen vorn, Handfläche zum Gesicht, Kugel vorn '
    'am Handrücken; linker Arm hängt.',
    {'O': 'Drücken mit Drehung: der Ellbogen schwenkt nach außen, der Unterarm dreht 180° außen herum; oben Arm '
          'gestreckt neben dem Ohr, Griff 205 cm, Handfläche nach vorn, Kugel hinten auf dem Unterarm.',
     'O2': 'Oben kurz halten.',
     'D52': 'Zurück: senken, Ellbogen schwenkt nach vorn, Handfläche dreht zum Gesicht.'},
    'Rumpf, Beine, linker Arm.',
    'Drehung erst oben; Seitneigen.'),
   seq_of(_KAP_KEYS),
   {'cam': [-1.7, -2.95, 1.50], 'target': [0.0, 0.0, 1.30], 'lens': 32},
   props=OL['kb_rack_props']('R', OL['KB_YELLOW']),
   soll={'A': {'griffR': {'xyz': (None, None, 141), 'tol': 3}},
         'O': {'ellbogenR': (0, 4), 'griffR': {'xyz': (None, None, 205), 'tol': 3}}})


# ---------- #3382 Kettlebell Halo mit Überkopfstrecken ----------
# Stand hüftbreit wie #3355; Kettlebell 12 kg kopfüber an den Hörnern (Hände 19 cm auseinander), Kugel über den Händen.
# Kreis: die Griffmitte wandert rechts herum um die Kopfachse (vorn 30 cm vor der Achse auf 141 cm, hinten 24 cm
# dahinter auf 160 cm), die Henkelachse dreht an den Seiten 45° mit; die Kugel liegt in Verlängerung der Unterarme
# (vorn oben, hinten hängt sie hinter dem Nacken). Der Helm (Halbmesser 17 cm) bleibt frei. Danach vorn über den Kopf
# strecken, bis die Arme gestreckt sind, und zurück vor die Brust.
KHE_HALF = 0.095                       # halbe Fensterbreite: Hände an den Hörnern
KHE_BALL = 0.14                        # Kugelmitte vor der Griffmitte entlang der Unterarme


def khe_body():
    return OL['st_body'](AKP_KNEE, 0.0, AKP_X, AKP_OUT)


def _khe_set(p, mid, axis, poles, hang=0.0, out=(0.0, 0.0)):
    """Hände an den Hörnern um mid (Henkelachse axis), Ellbogen Richtung poles; Kettlebell in Verlängerung der Unterarme,
    mit hang (0 bis 1) nach unten und um out nach außen hängend (Pose-Punkte KB, HL/HR am Fuß der Hörner, BL/BR Bügel)."""
    from ablauf_lib import hand_to
    from lib import fk
    for sd, sx in (('L', 1), ('R', -1)):
        p = hand_to(p, sd, [mid[i] + sx * KHE_HALF * axis[i] for i in range(3)], poles[sd])
    f = fk(p, ROOT0)
    el = [(f['forearmL'][0][i] + f['forearmR'][0][i]) / 2 for i in range(3)]
    d = [mid[i] - el[i] for i in range(3)]
    n = math.sqrt(sum(c * c for c in d))
    d = [c / n for c in d]
    d = [(1 - hang) * d[0] + hang * out[0], (1 - hang) * d[1] + hang * out[1], (1 - hang) * d[2] - hang]
    n = math.sqrt(sum(c * c for c in d))
    d = [c / n for c in d]
    q = dict(p, KBx=mid[0] + KHE_BALL * d[0], KBy=mid[1] + KHE_BALL * d[1], KBz=mid[2] + KHE_BALL * d[2])
    for sd, sx in (('L', 1), ('R', -1)):
        h = [mid[i] + sx * KHE_HALF * axis[i] for i in range(3)]
        for k, s in (('H', 0.045), ('B', -0.04)):
            for i, c in enumerate('xyz'):
                q[k + sd + c] = h[i] + s * d[i]
    return q


def khe_circle(phi):
    """phi 0 vorn, rechts herum (pi hinter dem Kopf). Hinten liegen die Hände 34 cm hinter der Kopfachse in Höhe des
    Scheitels, die Kugel hängt darunter; an den hinteren Seiten senkt sich die innere Hand, damit die Henkelachse am
    Kopf vorbeikommt. Ellbogen vorn unten, hinten vorn und außen;
    der Arm, der über die andere Seite greift, führt den Ellbogen vor dem Gesicht und hinten nach außen."""
    p = khe_body()
    hd = joint(p, 'head')
    b = 0.5 - 0.5 * math.cos(phi)
    r, z = 0.30 + 0.04 * b, 1.41 + 0.31 * b
    u = (-math.sin(phi), -math.cos(phi))
    mid = [r * u[0], hd[1] + r * u[1], z]
    psi = math.pi / 3 * math.sin(phi)
    ah = (math.cos(psi), -math.sin(psi))
    axis = [ah[0], ah[1], 2.0 * (ah[0] * u[0] + ah[1] * u[1])]
    n = math.sqrt(sum(c * c for c in axis))
    axis = [c / n for c in axis]
    t = max(0.0, 2.0 * b - 1.0)
    poles = {}
    for sd, sx in (('L', 1), ('R', -1)):
        c = max(0.0, sx * math.sin(phi))                                 # Arm greift über die andere Seite
        near = (sx * (0.5 + 0.5 * b), -0.3 - 0.7 * b, -1.0 + b)
        cross = (sx * 1.0, -1.0 + 1.8 * t, -1.0 + b)
        poles[sd] = tuple(near[i] * (1 - c) + cross[i] * c for i in range(3))
    return _khe_set(p, mid, axis, poles, hang=b * b, out=(0.4 * u[0], 0.4 * u[1]))


KHE_TOP = 2.06                          # Arme gestreckt (Ellbogen etwa 3°)


def khe_up(e):
    """e 0 vorn (wie phi 0), 1 Arme gestreckt über dem Kopf."""
    p = khe_body()
    hd = joint(p, 'head')
    a = [0.0, hd[1] - 0.30, 1.41]
    t = [0.0, hd[1] - 0.02, KHE_TOP]
    mid = [a[i] + (t[i] - a[i]) * e for i in range(3)]
    poles = {sd: (sx * 0.5, -0.3 - 0.6 * e, -1.0 + 0.5 * e) for sd, sx in (('L', 1), ('R', -1))}
    return _khe_set(p, mid, [1.0, 0.0, 0.0], poles)


def _khe_keys():
    keys = [(f, 'A' if f == 0 else 'K%d' % f, khe_circle(2 * math.pi * f / 72)) for f in range(0, 72, 6)]
    keys.append((72, 'S', khe_up(0.0)))
    keys += [(72 + f, 'U%d' % (72 + f), khe_up(0.5 - 0.5 * math.cos(math.pi * f / 24))) for f in (6, 12, 18)]
    keys.append((96, 'O', khe_up(1.0)))
    keys += [(96 + f, 'D%d' % (96 + f), khe_up(0.5 + 0.5 * math.cos(math.pi * f / 24))) for f in (6, 12, 18)]
    return timed(keys, 120)


def khe_props():
    c = '#2A2E37'
    return [{'t': 'ball', 'r': 0.105, 'pt': 'KB', 'color': OL['KB_BLUE']},
            G.rohr('p:BL', 'p:BR', 0.0165, c), G.rohr('p:HL', 'p:BL', 0.0165, c), G.rohr('p:HR', 'p:BR', 0.0165, c)]


_KHE, _KHE_KEYS = _khe_keys()
mv('ex-kettlebell-halo-with-overhead-extension', _KHE,
   ('Stand hüftbreit (Sprunggelenke 30 cm auseinander, Fußspitzen 15° außen), Knie 4°; eine Kettlebell 12 kg kopfüber '
    'an den Hörnern (Hände 19 cm auseinander), Griffe 141 cm, 30 cm vor der Kopfachse, Ellbogen unten, Kugel oben vor '
    'der Brust auf 152 cm.',
    {'K18': 'Kreis rechts herum: die Kettlebell rechts neben dem Kopf, rechter Ellbogen am Ohr, der linke Unterarm vor '
            'dem Gesicht.',
     'K36': 'Hinter dem Kopf: Griffe 34 cm hinter der Kopfachse auf 172 cm, Kugel hängt hinter dem Nacken auf 159 cm, '
            'Ellbogen zeigen nach vorn und außen.',
     'K54': 'Links neben dem Kopf, linker Ellbogen am Ohr; dann wieder vor die Brust.',
     'O': 'Strecken: vor der Brust senkrecht über den Kopf, Arme gestreckt, Griffe 205 cm, Kugel 220 cm.',
     'D102': 'Zurück vor die Brust.'},
    'Rumpf, Becken, Kopf, Beine.',
    'Kopf weicht aus; Hohlkreuz beim Strecken.'),
   seq_of(_KHE_KEYS),
   {'cam': [-1.7, -2.95, 1.60], 'target': [0.0, 0.0, 1.55], 'lens': 32},
   props=khe_props(),
   soll={'A': {'griffL': {'xyz': (None, None, 141), 'tol': 3}, 'griffR': {'xyz': (None, None, 141), 'tol': 3}},
         'O': {'ellbogenL': (0, 4), 'ellbogenR': (0, 4), 'griffL': {'xyz': (None, None, 205), 'tol': 3}}})


# ---------- #3383 Kettlebell Halo ----------
# Stand hüftbreit wie #3355 (Knie 4°). Kettlebell 12 kg kopfüber: beide Hände an den Hörnern, Kugel oben. Die Kugel
# kreist um den Kopf, rechts herum nach hinten und links zurück, danach in Gegenrichtung. Der Helm (Halbmesser 17 cm
# um die Mitte des Kopfknochens) braucht Platz: Kugelmitte vorn 27 cm vor, seitlich 29 cm neben, hinten 24 cm hinter
# der Kopfachse; Höhe vorn 155, seitlich 160, hinten 150 cm. Die Hände greifen 16 cm unter der Kugelmitte, 12 cm
# auseinander, quer zur Bahn.
# Bahn der Kugelmitte je Winkel |φ| (symmetrisch): Abstand von der Kopfachse, Höhe, Kippung der Glocke um die
# Hörnerlinie (0 = Kugel oben, 180 = Kugel hängt unter den Händen). Die Glocke kippt erst hinter der Schulter, wo
# sie weit genug vom Kopf weg ist, damit die Griffe nicht in den Helm geraten.
KLH_PATH = [(0, 0.27, 1.55, 0.0), (45, 0.28, 1.565, 5.0), (90, 0.29, 1.575, 20.0), (135, 0.35, 1.49, 95.0),
            (158, 0.36, 1.47, 125.0), (180, 0.30, 1.50, 180.0)]
KLH_DROP, KLH_HW = 0.16, 0.06           # Griffe unter der Kugelmitte, halber Abstand der Hände
KLH_BALL = 0.105


def _klh_path(deg):
    a = abs((deg + 180.0) % 360.0 - 180.0)
    for (d0, *v0), (d1, *v1) in zip(KLH_PATH, KLH_PATH[1:]):
        if a <= d1:
            s = (a - d0) / (d1 - d0)
            s = s * s * (3 - 2 * s)
            return [v0[i] + s * (v1[i] - v0[i]) for i in range(3)]
    return list(KLH_PATH[-1][1:])


def klh_body():
    return OL['st_body'](AKP_KNEE, 0.0, AKP_X, AKP_OUT)


_KLH_P = klh_body()
_KLH_HEAD = [0.0, 0.017, 1.669]          # Helmmitte (Mitte des Kopfknochens) in diesem Stand


def klh_pose(deg):
    """Kugel bei deg Grad um den Kopf (0 vorn, 90 rechts, 180 hinten, 270 links). Die Glocke dreht sich um die
    Linie der Hörner: vorn Kugel oben, seitlich schräg nach oben außen, hinten hängt die Kugel unter den Händen."""
    p = dict(_KLH_P)
    phi = math.radians(deg)
    R, z, th = _klh_path(deg)
    th = math.radians(th)
    hx, hy = _KLH_HEAD[0], _KLH_HEAD[1]
    n = [-math.sin(phi), -math.cos(phi), 0.0]                     # nach außen
    C = [hx + R * n[0], hy + R * n[1], z]
    t = [-math.cos(phi), math.sin(phi), 0.0]                      # Bahnrichtung (rechts herum)
    u = [math.sin(th) * n[0], math.sin(th) * n[1], math.cos(th)]  # Griff -> Kugel
    g = [C[i] - KLH_DROP * u[i] for i in range(3)]
    up = 0.5 - 0.5 * math.cos(phi)                                # 0 vorn, 1 hinten
    for sd, s in (('R', 1), ('L', -1)):
        sx = 1 if sd == 'L' else -1
        T = [g[i] + s * KLH_HW * t[i] for i in range(3)]
        c = max(0.0, sx * math.sin(phi))                           # Arm greift über die andere Seite
        ns = max(0.0, -sx * math.sin(phi))                         # Kugel auf dieser Seite
        tt = min(1.0, max(0.0, (up - 0.45) / 0.5))                 # Ellbogen wandert nach hinten: erst vor dem
        near = (sx * (0.3 + 1.1 * up + 0.7 * ns), -0.8 + 0.1 * up, -1.0 + 1.1 * up + 1.2 * ns)
        cross = (sx * 1.0, -1.0 + 1.8 * tt, -1.0 + up - 4.0 * tt * (1.0 - tt))  # Gesicht, dann unten außen
        pole = [near[i] * (1 - c) + cross[i] * c for i in range(3)]
        p = CA['arm_exact'](p, sd, T, pole)
    for i, k in enumerate('xyz'):
        p['KLHC' + k] = C[i]
        for nm, d, w in (('A', 0.085, 0.055), ('B', 0.20, 0.06)):
            p['KLH' + nm + 'L' + k] = C[i] - d * u[i] - w * t[i]
            p['KLH' + nm + 'R' + k] = C[i] - d * u[i] + w * t[i]
    return p


def _klh_keys():
    """Erster Kreis rechts herum (5° je Bild), zweiter links herum; ein Schlüssel je Bild, damit der Ellbogen des
    übergreifenden Arms gleichmäßig von vor dem Gesicht über außen hinter den Nacken wandert."""
    names = {0: 'A', 18: 'R', 36: 'B', 54: 'L', 90: 'L2', 108: 'B2', 126: 'R2'}
    frames = range(144)
    keys = []
    for f in frames:
        deg = 5 * f if f <= 72 else 360 - 5 * (f - 72)
        keys.append((f, names.get(f, 'K%d' % f), klh_pose(deg)))
    return timed(keys, 144)


def klh_props():
    def at(n):
        return {'at': 'p:' + n}
    c = '#2A2E37'
    return [{'t': 'ball', 'r': KLH_BALL, 'pt': 'KLHC', 'color': OL['KB_BLUE']},
            G.rohr(at('KLHBL'), at('KLHBR'), 0.0165, c), G.rohr(at('KLHAL'), at('KLHBL'), 0.0165, c),
            G.rohr(at('KLHAR'), at('KLHBR'), 0.0165, c)]


_KLH, _KLH_KEYS = _klh_keys()
mv('ex-kettlebell-halo', _KLH,
   ('Stand hüftbreit (Sprunggelenke 30 cm auseinander, Fußspitzen 15° außen), Knie 4°; eine Kettlebell 12 kg kopfüber '
    'an den Hörnern (Hände 12 cm auseinander), Kugel oben vor der Brust auf 155 cm, 27 cm vor der Kopfachse, Griffe '
    '139 cm, Ellbogen unten.',
    {'R': 'Kreis rechts herum: Kugel rechts neben dem Kopf auf 158 cm, 29 cm neben der Kopfachse, rechter Ellbogen am '
          'Ohr, der linke Unterarm vor dem Kinn.',
     'B': 'Hinter dem Kopf: die Glocke hat sich um die Hörner gedreht, Kugel hängt hinter dem Nacken auf 150 cm, 30 cm '
          'hinter der Kopfachse, Griffe 166 cm; Ellbogen zeigen nach außen oben.',
     'L': 'Links neben dem Kopf, linker Ellbogen am Ohr; zurück vor die Brust.',
     'L2': 'Zweiter Kreis links herum: links neben dem Kopf.',
     'B2': 'Hinter dem Kopf.',
     'R2': 'Rechts neben dem Kopf; zurück vor die Brust.'},
    'Rumpf, Becken, Kopf, Beine.',
    'Kopf weicht aus; Hohlkreuz.'),
   seq_of(_KLH_KEYS),
   {'cam': [-1.7, -2.95, 1.60], 'target': [0.0, 0.0, 1.50], 'lens': 32},
   props=klh_props(),
   soll={'A': {'griffL': {'xyz': (None, None, 139), 'tol': 3}, 'griffR': {'xyz': (None, None, 139), 'tol': 3}},
         'B': {'griffL': {'xyz': (None, None, 166), 'tol': 3}, 'griffR': {'xyz': (None, None, 166), 'tol': 3}}})


# ---------- #3384 Kettlebell Pirate Ships ----------
# Breiter Stand (Fersen 70 cm, Fußspitzen 20° außen, Knie 10°), beide Hände am Henkel (Griffmitten 9 cm auseinander),
# Arme gestreckt. Die Arme schwingen in der Richtung des gedrehten Oberkörpers phi° vor der Senkrechten; der Oberkörper
# (Becken bis Kopf) dreht yaw° um die Senkrechte, die Füße bleiben stehen, die Ferse des hinteren Fußes dreht mit. Die
# Kugel liegt in Verlängerung der Arme (Schwung). Mitte: phi KPS_LOW, Seite: yaw 45°, phi KPS_HIGH.
KH = _load('ablauf_hinge')
KPS_X, KPS_OUT, KPS_KNEE = 0.35, 20.0, 10.0
KPS_LOW, KPS_YAW = 10.0, 45.0
KPS_HIGH = 112.0


def kps_body():
    return OL['st_body'](KPS_KNEE, 3.0, KPS_X, KPS_OUT, 0.0)


def kps_pose(yaw, phi, heel_turn=0.0):
    """yaw > 0 dreht nach links (Blick zur linken Seite), < 0 nach rechts."""
    from ablauf_lib import ankle_to, turn_about
    from lib import BONES
    from ablauf_carry import _arm_len, arm_exact
    p = kps_body()
    ank = {sd: joint(p, 'foot' + sd) for sd in 'LR'}
    up = [b for b in BONES if not b.startswith(('thigh', 'shin', 'foot'))]
    p = turn_about(p, up, [0.0, 0.0, 1.0], yaw)
    for sd, sx in (('L', 1), ('R', -1)):
        fy = sx * KPS_OUT + (heel_turn if (yaw < 0) == (sd == 'L') else 0.0) * (1 if yaw > 0 else -1)
        a = math.radians(fy)
        p = ankle_to(p, sd, ank[sd], pole=(math.sin(a), -math.cos(a), 0.0))
        p['foot' + sd] = dir_to('foot' + sd, [math.sin(a), -math.cos(a), -0.15])
    y, f = math.radians(yaw), math.radians(phi)
    d = [math.sin(y) * math.sin(f), -math.cos(y) * math.sin(f), -math.cos(f)]   # vorn = (sin y, -cos y)
    side = [math.cos(y), math.sin(y), 0.0]                                       # nach links
    SL, SR = joint(p, 'upperarmL'), joint(p, 'upperarmR')
    S = [(SL[i] + SR[i]) / 2 for i in range(3)]
    for sd, sx, Sj in (('L', 1, SL), ('R', -1, SR)):
        b = [S[i] + sx * KH['KS_GX'] * side[i] for i in range(3)]               # Griffpunkt auf Höhe der Schulter
        off = [b[i] - Sj[i] for i in range(3)]
        L = _arm_len(sd) - 1e-4
        k = sum(off[i] * d[i] for i in range(3))
        m = sum(c * c for c in off)
        t = -k + math.sqrt(max(k * k - m + L * L, 0.0))
        g = [b[i] + t * d[i] for i in range(3)]
        p = arm_exact(p, sd, g, [sx * side[0] * 0.6 - d[0] * 0.2, sx * side[1] * 0.6 - d[1] * 0.2, 0.3])
    gl, gr = KH['ks_grips'](p)
    g = [(gl[i] + gr[i]) / 2 for i in range(3)]
    return KH['ks_set'](p, [g[i] + KH['KS_DROP'] * d[i] for i in range(3)], g)


def kps_at(s):
    """s von -1 (links oben) über 0 (Mitte unten) bis 1 (rechts oben)."""
    a = abs(s)
    return kps_pose(-math.copysign(KPS_YAW * a, s) if a else 0.0, KPS_LOW + (KPS_HIGH - KPS_LOW) * a, 15.0 * a)


def kps_poses():
    c = lambda t: 0.5 - 0.5 * math.cos(math.pi * t)
    keys = [(0, 'M', kps_at(0.0))]
    keys += [(f, 'R%d' % f, kps_at(math.sin(0.5 * math.pi * f / 19))) for f in (5, 10, 14)]
    keys.append((19, 'R', kps_at(1.0)))
    keys += [(f, 'F%d' % f, kps_at(math.cos(0.5 * math.pi * (f - 19) / 17))) for f in (24, 29, 33)]
    keys.append((36, 'M2', kps_at(0.0)))
    keys += [(f, 'L%d' % f, kps_at(-math.sin(0.5 * math.pi * (f - 36) / 19))) for f in (41, 46, 50)]
    keys.append((55, 'L', kps_at(-1.0)))
    keys += [(f, 'G%d' % f, kps_at(-math.cos(0.5 * math.pi * (f - 55) / 17))) for f in (60, 65, 69)]
    return timed(keys, 72)


_KPS, _KPS_KEYS = kps_poses()
mv('ex-kettlebell-pirate-ships', _KPS,
   ('Breiter Stand: Fersen 70 cm, Fußspitzen 20° außen, Knie 10°; Kettlebell 12 kg mit beiden Händen am Henkel '
    '(Griffmitten 9 cm auseinander), Arme gestreckt, hängt vor dem Becken: Henkel 81 cm, Kugel 60 cm.',
    {'R10': 'Rechts hoch: Oberkörper dreht 45° nach rechts, die linke Ferse dreht mit; die gestreckten Arme schwingen '
            'die Kettlebell im Bogen nach rechts oben bis auf Kopfhöhe (Kugel 170 cm).',
     'F29': 'Fallen: im Bogen zurück durch die Mitte nach unten.',
     'L46': 'Links hoch: dasselbe zur linken Seite.',
     'G65': 'Fallen zurück in die Mitte.'},
    'Arme gestreckt, Füße am Boden, Rücken gerade.',
    'Ellbogen beugen; Kettlebell mit den Armen hochziehen statt schwingen.'),
   seq_of(_KPS_KEYS),
   {'cam': [0.0, -4.0, 1.30], 'target': [0.0, -0.20, 1.10], 'lens': 30},
   props=KH['ks_props'](OL['KB_YELLOW']),
   soll={'M': {'ellbogenR': (2, 4), 'ellbogenL': (2, 4)},
         'R': {'ellbogenR': (2, 4), 'ellbogenL': (2, 4)},
         'L': {'ellbogenR': (2, 4), 'ellbogenL': (2, 4)}})


# ---------- #3385 Kettlebell-Drücken sitzend ----------
# Grätschsitz auf der Matte (Beine gestreckt, je 45° zur Seite), Rumpf senkrecht; rechte Kettlebell im Rack und
# Drücken wie #3380 (OL kb_rack_arm/kb_up_arm), linke Hand liegt auf dem linken Oberschenkel.
KSP2_ABD = 45.0


def ksp2_body():
    from ablauf_lib import body
    from ablauf_calf_raise import LS_ANK_Z, LS_HIP
    p = body((0.0, -LS_HIP[0], LS_HIP[1]), 0.0, head=0.0)
    L = 0.45 + 0.402
    for sd, sx in (('L', 1), ('R', -1)):
        h = joint(p, 'thigh' + sd)
        hor = math.sqrt(L ** 2 - (h[2] - LS_ANK_Z) ** 2)
        a = math.radians(KSP2_ABD)
        v = [sx * hor * math.sin(a), -hor * math.cos(a), LS_ANK_Z - h[2]]
        p['thigh' + sd] = dir_to('thigh' + sd, v)
        p['shin' + sd] = dir_to('shin' + sd, v)
        p['foot' + sd] = dir_to('foot' + sd, [0.0, -0.15, 1.0])
    h = joint(p, 'thighL')
    k = joint(p, 'shinL')
    t = [h[i] + 0.40 * (k[i] - h[i]) + (0.10 if i == 2 else 0.0) for i in range(3)]
    return CA['arm_exact'](p, 'L', t, [1.0, 0.3, -0.3])


def ksp2_keys():
    R = OL['kb_rack_arm'](ksp2_body(), 'R')
    M1, M2, O = (OL['kb_up_arm'](R, 'R', u) for u in (0.15, 0.35, 0.70))
    X = OL['lerp_pose'](R, M1, 0.5)
    X['KBRx'] -= OL['KP_SWING']
    return [(0, 'R', R), (6, 'X', X), (12, 'M', M1), (18, 'N', M2), (24, 'O', O), (31, 'O2', O),
            (42, 'P', M2), (52, 'Q', M1), (62, 'Y', X)]


_KSP2, _KSP2_KEYS = timed(ksp2_keys(), 72)
mv('ex-kettlebell-seated-press', _KSP2,
   ('Grätschsitz auf der Matte: Beine gestreckt, 90° auseinander, Rumpf senkrecht; rechte Kettlebell 12 kg im Rack '
    '(Oberarm 20° vor, Ellbogen 120°), linke Hand auf dem linken Oberschenkel.',
    {'X': 'Die Kugel dreht außen um den Unterarm.',
     'N': 'Drücken: die Faust steigt senkrecht über das Schultergelenk, Ellbogen außen.',
     'O': 'Oben: Arm gestreckt, Kugel liegt hinten auf dem Unterarm; kurz halten.',
     'Q': 'Zurück: langsam ins Rack senken.'},
    'Rumpf senkrecht, Beine gestreckt am Boden, linke Hand.',
    'Zurücklehnen.'),
   seq_of(_KSP2_KEYS),
   {'cam': [-1.5, -2.6, 0.80], 'target': [0.0, -0.10, 0.65], 'lens': 32},
   props=[G.matte((0.0, -0.30), laengs='x')] + OL['kb_rack_props']('R', OL['KB_YELLOW']), ground='floor',
   soll={'O': {'ellbogenR': (0, 4)}})


# ---------- #3386 Kettlebell Seesaw Press ----------
# Wie #3355 (Stand hüftbreit, zwei 16-kg-Kettlebells, Rack mit Griffen 141 cm); rechts beginnt oben (Griff 205 cm).
# Gegenläufig: die rechte senkt sich auf demselben Weg wie in akp_side zurück ins Rack, die linke drückt gleichzeitig
# hoch; auf halber Höhe kreuzen sie sich. Je Seite dieselben Stufen wie akp_side (Rack, Schwung, 0,15/0,35/0,70 m).
def kss_stages(sd):
    """Stufen einer Seite von unten nach oben: Rack, Ansatz, drei Höhen über dem Schultergelenk."""
    R = akp_rack()
    sx = 1 if sd == 'L' else -1
    M1, M2, O = (OL['kb_up_arm'](R, sd, u) for u in (0.15, 0.35, 0.70))
    X = OL['lerp_pose'](R, M1, 0.5)
    X['KB%sx' % sd] += sx * OL['KP_SWING']
    return [R, X, M1, M2, O]


def kss_merge(r, l):
    """Rechte Seite aus r, linke aus l (beide gehen vom selben Rack aus)."""
    R = akp_rack()
    q = dict(R)
    for src in (r, l):
        for k, v in src.items():
            if R.get(k) != v:
                q[k] = v
    return q


def kss_poses():
    sr, sl = kss_stages('R'), kss_stages('L')
    t = [0, 7, 14, 22, 29]
    keys = [(t[i], 'S%d' % i, kss_merge(sr[4 - i], sl[i])) for i in range(5)]
    keys += [(29 + t[i], 'T%d' % i, kss_merge(sr[i], sl[4 - i])) for i in range(1, 4)]
    return timed(keys, 58)


_KSS, _KSS_KEYS = kss_poses()
mv('ex-kettlebell-seesaw-press', _KSS,
   ('Stand hüftbreit (Sprunggelenke 30 cm auseinander, Fußspitzen 15° außen), Knie 4°; zwei Kettlebells 16 kg: '
    'rechte oben, Arm gestreckt neben dem Ohr (Griff 205 cm, Kugel hinten auf dem Unterarm), linke im Rack (Griff '
    '141 cm vor der Brust, Kugel außen auf dem Unterarm).',
    {'S0': 'Gegenläufig: rechte senkt sich zurück ins Rack, gleichzeitig drückt die linke hoch.',
     'S2': 'Auf halber Höhe kreuzen sich die Kettlebells.',
     'S4': 'Linke oben (205 cm), rechte im Rack (141 cm).',
     'T2': 'Gegenläufig zurück: rechte hoch, linke ins Rack.'},
    'Rumpf, Beine.',
    'Seitneigen; Hohlkreuz.'),
   seq_of(_KSS_KEYS),
   {'cam': [-0.9, -3.4, 1.50], 'target': [0.0, 0.0, 1.20], 'lens': 32},
   props=OL['kb_rack_props']('L', OL['KB_YELLOW']) + OL['kb_rack_props']('R', OL['KB_YELLOW']),
   soll={'S0': {'ellbogenR': (0, 4), 'griffR': {'xyz': (None, None, 205), 'tol': 3},
                'griffL': {'xyz': (None, None, 141), 'tol': 3}},
         'S4': {'ellbogenL': (0, 4), 'griffL': {'xyz': (None, None, 205), 'tol': 3},
                'griffR': {'xyz': (None, None, 141), 'tol': 3}}})


# ---------- #3387 Kreisdrücken mit Kurzhanteln ----------
# Hantelbank Lehne 45°, Sitz 15°, Rücken an der Lehne, Füße flach. Zwei leichte Kurzhanteln (5 kg, 30 cm). Die Arme
# bleiben gestreckt (Griff auf der Kugel um das Schultergelenk); gerechnet im Rumpfrahmen (u entlang der Lehne zum
# Kopf, n senkrecht zur Lehne nach vorn). Oben Arme in Verlängerung des Rumpfes, Hanteln 5 cm auseinander, Handflächen
# nach vorn; seitlich ab bis T (quer, Schulterhöhe); dabei bleibt die Handfläche bei n. Nach vorn: Arme schwenken um u
# bis vor die Brust (senkrecht zur Lehne), die Handflächen drehen dabei nach oben (zu u), die Hanteln treffen sich.
KRP_LEN, KRP_HEAD, KRP_RHEAD = 0.30, 0.08, 0.055
KRP_TOP_X = 0.05 / 2 + KRP_LEN / 2         # innere Köpfe oben 5 cm auseinander
KRP_FRONT_X = KRP_LEN / 2 + 0.002          # vorn berühren sich die inneren Köpfe
KRP_PIVOT = (0.0, 0.44)
_KRP_P = CX['lying'](45, KRP_PIVOT)


def _krp_unit(v):
    m = math.sqrt(sum(c * c for c in v))
    return [c / m for c in v]


def krp_frame():
    _, _, u, n = HP['trunk_axes'](_KRP_P)
    return u, n


def krp_dirs(sd):
    """Richtungen Schulter → Griff: oben, T, vorn (Einheitsvektoren)."""
    sx = 1 if sd == 'L' else -1
    u, n = krp_frame()
    S = joint(_KRP_P, 'upperarm' + sd)
    L = CA['_arm_len'](sd) - 1e-4
    dx = sx * KRP_TOP_X - S[0]
    top = _krp_unit([dx * (i == 0) + math.sqrt(L * L - dx * dx) * u[i] for i in range(3)])
    lat = [sx * 1.0, 0.0, 0.0]
    dx = sx * KRP_FRONT_X - S[0]
    front = _krp_unit([dx * (i == 0) + math.sqrt(L * L - dx * dx) * n[i] for i in range(3)])
    return top, lat, front


def _krp_slerp(a, b, t):
    c = max(-1.0, min(1.0, sum(a[i] * b[i] for i in range(3))))
    w = math.acos(c)
    if w < 1e-6:
        return list(a)
    s = math.sin(w)
    return [(math.sin((1 - t) * w) * a[i] + math.sin(t * w) * b[i]) / s for i in range(3)]


def krp_arm(p, sd, s):
    """s = 0 oben, 1 T, 2 vorn."""
    sx = 1 if sd == 'L' else -1
    u, n = krp_frame()
    top, lat, front = krp_dirs(sd)
    S = joint(p, 'upperarm' + sd)
    L = CA['_arm_len'](sd) - 1e-4
    if s <= 1.0:
        d = _krp_slerp(top, lat, s)
        palm = n
        pole = [-u[i] + n[i] * 0.0 for i in range(3)]
        pole = [pole[i] - 0.4 * n[i] for i in range(3)]
    else:
        b = s - 1.0
        d = _krp_slerp(lat, front, b)
        c = math.cos(math.pi / 2 * b)
        w = [-sx * math.sin(math.pi / 2 * b) * (i == 0) + c * n[i] for i in range(3)]
        palm = _krp_unit([math.cos(math.pi / 2 * b) * w[i] + math.sin(math.pi / 2 * b) * u[i] for i in range(3)])
        pole = [-u[i] for i in range(3)]
    g = [S[i] + L * d[i] for i in range(3)]
    p = CA['arm_exact'](p, sd, g, pole)
    ax = [d[1] * palm[2] - d[2] * palm[1], d[2] * palm[0] - d[0] * palm[2], d[0] * palm[1] - d[1] * palm[0]]
    return HPR['dbb_grip'](p, sd, _krp_unit(ax), palm)


def krp_pose(s):
    s = round(s, 4)
    p = _KRP_P
    for sd in 'LR':
        p = krp_arm(p, sd, s)
    return p


def krp_props():
    out = G.hantelbank(45, 15, KRP_PIVOT)
    for sd in 'LR':
        out += CA['db_in_hand'](sd, total=KRP_LEN, head=KRP_HEAD, r_head=KRP_RHEAD)
    return out


def krp_s(f):
    """0–38 oben → T (1,6 s), 38–72 T → vorn (3,0 s), 72–144 auf demselben Weg zurück; hin als Hermite-Kurve
    ohne Ruck an den Enden, zurück Kosinus."""
    if f <= 72:
        v = 1.5 * 2.0 / 72

        def herm(t, h, p0, p1, v0, v1):
            x = t / h
            return ((2 * x ** 3 - 3 * x ** 2 + 1) * p0 + (x ** 3 - 2 * x ** 2 + x) * h * v0
                    + (-2 * x ** 3 + 3 * x ** 2) * p1 + (x ** 3 - x ** 2) * h * v1)
        return herm(f, 38, 0.0, 1.0, 0.0, v) if f <= 38 else herm(f - 38, 34, 1.0, 2.0, v, 0.0)
    return 1.0 + math.cos(math.pi * (f - 72) / 72)


def krp_poses():
    fr = [0, 6, 12, 19, 25, 32, 38, 44, 50, 56, 62, 67, 72, 80, 88, 96, 104, 112, 120, 128, 136]
    names = {0: 'A', 38: 'T', 72: 'O', 108: 'R'}
    keys = []
    for f in fr:
        keys.append((f, names.get(f, ('U%d' if f < 72 else 'D%d') % f), krp_pose(krp_s(f))))
    return timed(keys, 144)


_KRP, _KRP_KEYS = krp_poses()
mv('ex-kreis-press-dumbbell', _KRP,
   ('Hantelbank Lehne 45°, Sitz 15°: Rücken an der Lehne, Füße flach am Boden; zwei leichte Kurzhanteln (5 kg, '
    '30 cm), Arme gestreckt über dem Kopf in Verlängerung des Rumpfes, Hanteln 5 cm auseinander, Handflächen nach '
    'vorn.',
    {'A': 'Seitlich ab: gestreckte Arme schwenken im weiten Bogen seitlich nach unten bis auf Schulterhöhe (T).',
     'T': 'Nach vorn: Handflächen drehen nach oben, Arme schwenken nach vorn, bis sich die Hanteln vor der Brust '
          'treffen (Arme senkrecht zur Lehne).',
     'O': 'Rückwärts: derselbe Weg zurück über T bis über den Kopf.'},
    'Ellbogen gestreckt, Rücken an der Lehne, Beine.',
    'Gesäß im Sitz, Füße am Boden.'),
   seq_of(_KRP_KEYS), {'cam': [-1.5, -2.6, 1.20], 'target': [0.0, 0.15, 1.00], 'lens': 32},
   props=krp_props(),
   soll={'A': {'ellbogenR': (0, 4), 'ellbogenL': (0, 4)}, 'T': {'ellbogenR': (0, 4)},
         'O': {'ellbogenR': (0, 4), 'ellbogenL': (0, 4)}})


# ---------- #3388 Landmine Linear Jammer ----------
# Landmine vor der Figur, Langhantel mit 20-kg-Scheibe; am Hülsenende ein V-Griff (zwei parallele Griffe 15 cm, 15 cm
# auseinander, Neutralgriff, Streben zur Öse über der Hülse), Griffmitte 5 cm unter der Stangenachse. Öse 2,17 m vom
# Drehpunkt (Stangenende 3 cm dahinter). Stand, Sprunggelenke 40 cm auseinander, Knie 8°; Griffe an den Schultern
# (138 cm). Dip: Knie 50°, Hüfte zurück, Rumpf 8° vor; explosiv: Beine strecken, Fersen 5 cm hoch, Körper 10° nach vorn
# in einer Linie, Arme gestreckt; die Griffe laufen auf der Kugel um den Drehpunkt bis 178 cm.
LLJ_X, LLJ_OUT = 0.20, 15.0
LLJ_EYE = 2.17                          # Öse des V-Griffs auf der Hülse, Abstand zum Drehpunkt
LLJ_DROP = 0.05                         # Griffmitte unter der Stangenachse
LLJ_HALF = 0.075                        # Griffe 15 cm auseinander, je 15 cm lang
LLJ_G0 = (-0.24, 1.38)                  # Griffmitte am Anfang (y, z)
LLJ_TOPZ = 1.78
LLJ_START = (8.0, 0.0, None, 0.0)       # Knie, Rumpf, Becken hinten, Fersen
LLJ_DIP = (50.0, 8.0, 0.08, 0.0)
LLJ_TOP = (3.0, 10.0)


def llj_unit(v):
    n = math.sqrt(sum(c * c for c in v))
    return [c / n for c in v]


def llj_frame(E, P):
    """Stangenrichtung u (vom Drehpunkt zur Öse) und Normale n (senkrecht dazu, nach oben)."""
    u = llj_unit([E[i] - P[i] for i in range(3)])
    return u, [0.0, -u[2], u[1]]


def llj_pivot():
    """Drehpunkt 5 cm über dem Boden, so dass die Öse über der Anfangsgriffmitte im Abstand LLJ_EYE liegt."""
    gy, gz = LLJ_G0

    def eye(py):
        P = [0.0, py, 0.05]
        u = llj_unit([0.0, gy - py, gz - 0.05])
        for _ in range(20):
            n = [0.0, -u[2], u[1]]
            E = [0.0, gy + LLJ_DROP * n[1], gz + LLJ_DROP * n[2]]
            u = llj_unit([E[i] - P[i] for i in range(3)])
        return E
    lo, hi = -3.0, -1.0
    for _ in range(60):
        m = (lo + hi) / 2
        if math.dist(eye(m), [0.0, m, 0.05]) > LLJ_EYE:
            lo = m
        else:
            hi = m
    return [0.0, (lo + hi) / 2, 0.05]


LLJ_P = llj_pivot()


def llj_eye(gz):
    """Öse auf der Kugel um den Drehpunkt, Griffmitte auf Höhe gz."""
    P = LLJ_P
    lo, hi = 0.0, LLJ_EYE
    for _ in range(60):          # Abstand nach hinten (y) der Öse vom Drehpunkt
        h = (lo + hi) / 2
        E = [0.0, P[1] + h, P[2] + math.sqrt(max(LLJ_EYE ** 2 - h * h, 0.0))]
        if E[2] - LLJ_DROP * llj_frame(E, P)[1][2] > gz:
            lo = h
        else:
            hi = h
    return E


def llj_grip(E):
    n = llj_frame(E, LLJ_P)[1]
    return [E[i] - LLJ_DROP * n[i] for i in range(3)]


def llj_body(knee, lean, hy, heel):
    return OL['st_body'](knee, lean, LLJ_X, LLJ_OUT, hy=hy, heel=heel)


def llj_arms(p, E):
    u, n = llj_frame(E, LLJ_P)
    g = llj_grip(E)
    for sd, sx in (('L', 1), ('R', -1)):
        p = CA['arm_exact'](p, sd, [g[0] + sx * LLJ_HALF, g[1], g[2]], [sx * 0.35, 0.10, -1.0])
        p = HPR['hand_grip'](p, sd, tuple(u), (-sx, 0.0, 0.0))            # Neutralgriff, Handflächen zueinander
    p = HP['lm_points'](p, E, LLJ_P)
    for nm, r in (('LJF', LLJ_EYE - 0.12), ('LJE', LLJ_EYE)):
        p.update({nm + ax: LLJ_P[i] + r * u[i] for i, ax in enumerate('xyz')})
    return p


def llj_top_body():
    """Oberste Lage: Körper 10° vor, Becken so weit vor, dass die gestreckten Arme die Griffe auf 178 cm erreichen."""
    E = llj_eye(LLJ_TOPZ)
    g = llj_grip(E)
    T = [g[0] - LLJ_HALF, g[1], g[2]]
    L = CA['_arm_len']('R') - 2e-4
    lo, hi = -0.40, 0.20
    for _ in range(50):
        hy = (lo + hi) / 2
        S = joint(llj_body(LLJ_TOP[0], LLJ_TOP[1], hy, 0.05), 'upperarmR')
        if math.dist(S, T) > L:
            hi = hy
        else:
            lo = hy
    return (LLJ_TOP[0], LLJ_TOP[1], lo, 0.05), E


LLJ_TOPB, LLJ_TOPE = llj_top_body()


def llj_at(body, gz):
    return llj_arms(llj_body(*body), llj_eye(gz))


def llj_poses():
    s0 = llj_body(*LLJ_START)
    dz = joint(llj_body(*LLJ_DIP), 'upperarmR')[2] - joint(s0, 'upperarmR')[2]
    z0, zd = LLJ_G0[1], LLJ_G0[1] + dz
    hy0 = 0.14 * LLJ_START[1] / 45.0

    def mix(t, e):
        a, b = (LLJ_START[0], LLJ_START[1], hy0, 0.0), (LLJ_DIP if t == 'd' else LLJ_TOPB)
        return tuple(a[i] + (b[i] - a[i]) * e for i in range(4))

    def smooth(x):
        return x * x * (3 - 2 * x)

    def drive(e):              # vom Dip nach oben: Beine zuerst, Arme strecken am Ende; beide sanft an und aus (ohne Ruck)
        b = tuple(LLJ_DIP[i] + (LLJ_TOPB[i] - LLJ_DIP[i]) * smooth(min(1.0, 1.25 * e)) for i in range(4))
        return llj_at(b, zd + (LLJ_TOPZ - zd) * smooth(e))

    keys = [(0, 'A', llj_at(mix('d', 0.0), z0))]
    for f in (4, 8):
        e = 0.5 - 0.5 * math.cos(math.pi * f / 12)
        keys.append((f, 'S%d' % f, llj_at(mix('d', e), z0 + (zd - z0) * e)))
    keys.append((12, 'D', llj_at(LLJ_DIP, zd)))
    for f in (14, 16, 18, 20):
        keys.append((f, 'X%d' % f, drive((f - 12) / 10)))
    keys.append((22, 'O', llj_at(LLJ_TOPB, LLJ_TOPZ)))
    for f in (28, 34, 40, 46, 52):
        e = 0.5 + 0.5 * math.cos(math.pi * (f - 22) / 36)
        keys.append((f, 'R%d' % f, llj_at(mix('t', e), z0 + (LLJ_TOPZ - z0) * e)))
    return timed(keys, 58)


def llj_props():
    """V-Griff: zwei Griffrollen starr in den Fäusten, Streben von beiden Enden zur Hülse über LJF und LJE."""
    from lib import _skeleton
    from ablauf_lib import on
    out = []
    for sd in 'LR':
        sk = _skeleton()['hand' + sd]
        h = [sk['m'][i][3] for i in range(3)]
        g = [h[i] + 0.45 * (sk['tail'][i] - h[i]) for i in range(3)]
        ax = [sk['m'][i][0] for i in range(3)]                              # Griffachse der Hand
        a = on('hand' + sd, [g[i] - LLJ_SIGN[sd] * LLJ_HALF * ax[i] for i in range(3)])   # Ende zum Drehpunkt
        b = on('hand' + sd, [g[i] + LLJ_SIGN[sd] * LLJ_HALF * ax[i] for i in range(3)])
        out += [G.rohr(a, b, 0.016, '#2A2E37'), G.rohr(a, 'p:LJF', 0.010, G.METALL, 0.8),
                G.rohr(b, 'p:LJE', 0.010, G.METALL, 0.8)]
    return out + [G.rohr('p:LJF', 'p:LJE', 0.033, '#2A2E37', 0.4)]


def llj_sign(p):
    """+1, wenn die Achse Zeigefinger → kleiner Finger vom Drehpunkt weg zeigt."""
    u = llj_frame([p['LJE' + a] for a in 'xyz'], LLJ_P)[0]
    return {sd: 1 if sum(a * b for a, b in zip(HPR['hand_frame'](p, sd)[0], u)) > 0 else -1 for sd in 'LR'}


_LLJ, _LLJ_KEYS = llj_poses()
LLJ_SIGN = llj_sign(_LLJ['A'])
mv('ex-landmine-linear-jammer', _LLJ,
   ('Landmine 196 cm vor der Figur (Drehpunkt 5 cm über dem Boden), Langhantel mit 20-kg-Scheibe, am Hülsenende ein '
    'V-Griff (zwei parallele Griffe 15 cm auseinander, Neutralgriff). Athletischer Stand, Sprunggelenke 40 cm '
    'auseinander, Knie 8°, Blick zur Landmine; Griffe an den Schultern (138 cm, 24 cm vor dem Becken), Ellbogen unten.',
    {'D': 'Dip: Knie 50°, Hüfte zurück, Rumpf 8° vor; Griffe sinken mit den Schultern auf 128 cm.',
     'X18': 'Explosiv: Beine strecken, Fersen heben 5 cm, die Arme drücken das Stangenende im Bogen um die Landmine '
            'nach vorn oben.',
     'O': 'Körper 10° nach vorn in einer Linie, Arme gestreckt; Griffe 178 cm, 40 cm weiter vorn als am Anfang.',
     'R40': 'Langsam zurück: Fersen ab, Stange im Bogen zurück an die Schultern.'},
    'Rücken gerade.',
    'Rundrücken.'),
   seq_of(_LLJ_KEYS),
   {'cam': [-3.6, -0.9, 1.30], 'target': [0.0, -0.75, 1.00], 'lens': 28},
   props=G.landmine(tuple(LLJ_P), scheibe=HP['LM_PLATE']) + llj_props(),
   soll={'A': {'griffR': {'xyz': (None, None, 138), 'tol': 3}, 'knieR': (8, 3)},
         'D': {'knieR': (50, 3), 'griffR': {'xyz': (None, None, 128), 'tol': 3}},
         'O': {'ellbogenR': (0, 5), 'griffR': {'xyz': (None, 64, 178), 'tol': 3}}})


# ---------- #3389 Landmine-Press, einarmig ----------
# Schrittstellung (links vorn, Fersen 60 cm in Längsrichtung), Knie 10°, Oberkörper 10° vor. Die rechte Hand hält das
# Ende der Langhantel (Hülse hinter einer 10-kg-Scheibe) direkt vor der rechten Schulter auf 140 cm, Ellbogen unten am
# Rumpf. Drücken: die Hand läuft auf der Kugel um den Drehpunkt schräg nach vorn oben, bis der Arm 40° über der
# Waagerechten gestreckt ist (Hand 176 cm, 39 cm vor). Die Landmine steht so weit vorn, dass Anfangs- und Endpunkt auf
# derselben Kugel liegen (Griff 2,10 m vom Drehpunkt, Stangenende 2,20 m); mit 45° läge der Griff jenseits des
# Stangenendes.
LMP_FEET = {'L': (0.12, -0.30), 'R': (-0.12, 0.30)}
LMP_LEAN = 10.0
LMP_KNEE = 10.0
LMP_Z = (1.40, None)                           # Hand unten; oben aus Armlänge und Winkel
LMP_ANG = 40.0                                 # Arm oben über der Waagerechten
LMP_FRONT = 0.08                               # Hand unten so weit vor dem Schultergelenk
LMP_REACH = 0.996                              # Ellbogen oben ~5°
LMP_PLATE = (0.165, 0.03, '#24272F')


def lmp_body():
    return CX['stand'](LMP_LEAN, LMP_FEET, LMP_KNEE, knee_leg='L')


def lmp_ends():
    p = lmp_body()
    S = joint(p, 'upperarmR')
    x = S[0] + 0.01
    st = [x, S[1] - LMP_FRONT, LMP_Z[0]]
    L = CA['_arm_len']('R') * LMP_REACH
    dx = x - S[0]
    L = math.sqrt(L * L - dx * dx)
    a = math.radians(LMP_ANG)
    en = [x, S[1] - L * math.cos(a), S[2] + L * math.sin(a)]
    return st, en


def lmp_pivot():
    """Drehpunkt (5 cm hoch, vorn) mit Anfang und Ende im Abstand LMP_R."""
    st, en = lmp_ends()
    a, b = st[2] - 0.05, en[2] - 0.05
    # (yp - st_y)^2 + a^2 = (yp - en_y)^2 + b^2
    yp = (b * b - a * a + en[1] ** 2 - st[1] ** 2) / (2 * (en[1] - st[1]))
    r = math.sqrt((yp - st[1]) ** 2 + a * a)
    return [st[0], yp, 0.05], r


LMP_P, LMP_RR = lmp_pivot()


def lmp_pose(e):
    e = round(e, 4)
    st, en = lmp_ends()
    P = LMP_P
    a0 = math.atan2(st[2] - P[2], P[1] - st[1])
    a1 = math.atan2(en[2] - P[2], P[1] - en[1])
    a = a0 + (a1 - a0) * e
    g = [st[0], P[1] - LMP_RR * math.cos(a), P[2] + LMP_RR * math.sin(a)]
    pole = [-0.4, 0.3 - 0.2 * e, -1.0]
    p = CA['arm_exact'](lmp_body(), 'R', g, pole)
    return HP['lm_points'](p, g, P, LMP_PLATE)


_LMP, _LMP_KEYS = _updown(lmp_pose, 22, 7, 38)
mv('ex-landmine-press', _LMP,
   ('Landmine 1,6 m vor der Figur, Langhantel mit 10-kg-Scheibe; Schrittstellung, linker Fuß vorn, Fersen 60 cm in '
    'Längsrichtung, Knie 10°, Oberkörper 10° vor; rechte Hand hält das Stangenende vor der rechten Schulter (140 cm), '
    'Ellbogen unten am Rumpf; linker Arm hängt.',
    {'O': 'Drücken: Arm streckt schräg nach vorn oben (40°), Stangenende im Bogen um die Landmine auf 176 cm, 39 cm '
          'vor.',
     'O2': 'Oben kurz halten.',
     'D37': 'Im selben Bogen zurück an die Schulter.'},
    'Becken, Füße, Oberkörper 10° vor.',
    'Zurücklehnen.'),
   seq_of(_LMP_KEYS),
   {'cam': [-3.4, -0.6, 1.40], 'target': [0.0, -0.70, 0.95], 'lens': 30},
   props=G.landmine(tuple(LMP_P), scheibe=LMP_PLATE),
   soll={'A': {'griffR': {'xyz': (None, None, 140), 'tol': 3}},
         'O': {'griffR': {'xyz': (None, None, 176), 'tol': 3}, 'ellbogenR': (10, 5)}})


# ---------- #3390 Schulterpresse an der Hebelmaschine ----------
# Sitz 40 cm, Lehne 10° zurück (wie die Brustpresse der Hebelmaschine, cpm_body), Schultergelenke 100 cm. Obergriff an
# waagerechten Griffen 118 cm, 5 cm vor den Schultergelenken, 27 cm neben der Mitte. Je Seite ein Hebel um ein Lager
# hinter dem Kopf über Schulterhöhe: die Griffe laufen im Kreisbogen nach oben und 10 cm vor, bis der Ellbogen etwa
# 10° gebeugt ist. Scheibenhorn 80 % des Wegs vom Griff zum Lager (Scheiben hinter dem Kopf, verdecken nichts).
LSP_LOW_Z, LSP_LOW_DY, LSP_LOW_X, LSP_TOP_X = 1.18, 0.05, 0.27, 0.24
LSP_FWD = 0.10
LSP_PIV_Y = 0.45                        # Lager (Drehachse) so weit hinter … (Weltkoordinate y)
LSP_HORN = 0.80
_LSP_P = HPR['cpm_body']()


def lsp_ends(sx):
    S = joint(_LSP_P, 'upperarmR')
    a = [sx * LSP_LOW_X, S[1] - LSP_LOW_DY, LSP_LOW_Z]
    L = CA['_arm_len']('R') - 0.002
    dx, dy = sx * LSP_TOP_X - sx * abs(S[0]), -LSP_LOW_DY - LSP_FWD
    b = [sx * LSP_TOP_X, S[1] + dy, S[2] + math.sqrt(L * L - dx * dx - dy * dy)]
    if sx > 0:                          # linker Arm im Rig etwas länger: Griff oben etwas weiter außen, gleich hoch
        SL = joint(_LSP_P, 'upperarmL')
        LL = CA['_arm_len']('L') - 0.002
        b[0] = SL[0] + math.sqrt(LL * LL - (b[1] - SL[1]) ** 2 - (b[2] - SL[2]) ** 2)
    return a, b


def lsp_pivot(sx):
    """Drehpunkt in der Ebene x = Mitte der Griffe, y = LSP_PIV_Y, z gleich weit von Anfang und Ende."""
    a, b = lsp_ends(sx)
    px = (a[0] + b[0]) / 2
    lo, hi = 0.8, 2.2
    for _ in range(60):
        z = (lo + hi) / 2
        P = [px, LSP_PIV_Y, z]
        if math.dist(P, a) > math.dist(P, b):
            hi = z
        else:
            lo = z
    return [px, LSP_PIV_Y, (lo + hi) / 2], a, b


def lsp_grip(sx, e):
    P, a, b = lsp_pivot(sx)
    va, vb = [a[i] - P[i] for i in range(3)], [b[i] - P[i] for i in range(3)]
    r = math.dist(P, a)
    om = math.acos(max(-1.0, min(1.0, sum(va[i] * vb[i] for i in range(3)) / (r * math.dist(P, b)))))
    s = math.sin(om)
    wa, wb = math.sin((1 - e) * om) / s, math.sin(e * om) / s
    return [P[i] + wa * va[i] + wb * vb[i] for i in range(3)]


def lsp_bearing(sx):
    P, _, _ = lsp_pivot(sx)
    return [P[0] + sx * 0.20, P[1], P[2]]


def lsp_horn(sx, g):
    A = lsp_bearing(sx)
    s = [g[0] + sx * 0.11, g[1], g[2]]
    return [s[i] + LSP_HORN * (A[i] - s[i]) for i in range(3)]


def lsp_pose(e):
    e = round(e, 4)
    p = _LSP_P
    pts = {}
    for sd, sx in (('L', 1), ('R', -1)):
        g = lsp_grip(sx, e)
        p = CA['arm_exact'](p, sd, g, [sx * 1.0, -0.3, -0.6])
        h = lsp_horn(sx, g)
        pts.update({'G%sx' % sd: g[0], 'G%sy' % sd: g[1], 'G%sz' % sd: g[2],
                    'H%sx' % sd: h[0], 'H%sy' % sd: h[1], 'H%sz' % sd: h[2]})
    return dict(p, **pts)


_LSP, _LSP_KEYS = _updown(lsp_pose, 24, 7, 41)
LSP_TOP_Z = round(lsp_ends(-1)[1][2], 3)
LSP_PIV_Z = round(lsp_pivot(-1)[0][2], 3)
mv('ex-leverage-shoulder-press', _LSP,
   ('Schulterpresse an der Hebelmaschine, je Hebel eine 20-kg-Scheibe: Sitz 40 cm, Füße flach, Rücken und Kopf an der '
    'Lehne (80°, 10° zurück), Brust hoch; Obergriff an den waagerechten Griffen knapp über den Schultern (118 cm), '
    'Ellbogen unter den Griffen.',
    {'O': 'Drücken: Griffe im Bogen um das Lager hinter dem Kopf nach oben und 10 cm vor, bis die Arme fast gestreckt '
          'sind (%d cm).' % round(LSP_TOP_Z * 100),
     'O2': 'Oben kurz halten.',
     'D39': 'Zurück: langsam auf demselben Bogen bis knapp über die Schultern; Scheiben setzen nicht ab.'},
    'Rücken und Kopf an der Lehne, Beine.',
    'Ruck; Hohlkreuz; Rücken löst sich von der Lehne.'),
   seq_of(_LSP_KEYS),
   {'cam': [-1.35, -2.35, 1.30], 'target': [0.0, 0.0, 1.15], 'lens': 32},
   props=G.hebel_schulterpresse(0.0, HPR['CPM_SEAT'], HPR['cpm_back'](), 10.0,
                                {'L': [round(v, 4) for v in lsp_bearing(1)],
                                 'R': [round(v, 4) for v in lsp_bearing(-1)]}),
   soll={'A': {'griffR': {'xyz': (None, None, 118), 'tol': 2}},
         'O': {'ellbogenR': (9, 5)}})


# ---------- #3391 Baumstamm-Heben (Log Lift) ----------
# Log (Stahlrohr Ø 30 cm, 200 cm lang, Griffe innen 60 cm auseinander in Aussparungen 16 cm breit, Hülsen Ø 5 cm an den
# Enden) quer vor den Schienbeinen, Achse 15 cm hoch und 25 cm vor den Sprunggelenken; Füße hüftbreit. Unten Knie 120°,
# Rumpf 45° vor, Arme gestreckt an den Neutralgriffen. Hochziehen vor die Knie (38 cm), auf die Oberschenkel legen
# (Achse 70 cm, Knie 70°, Rumpf 35° vor), Hüfte stößt nach vorn, der Log rollt den Bauch hinauf, Ellbogen schnell unter
# den Log: Fangen auf der Brust (Knie 30°), aufrichten (Achse 135 cm, 27 cm vor den Schultergelenken). Dip (Knie 25°),
# Beine strecken (Fersen 5 cm hoch), der Kopf weicht zurück, der Log steigt vor dem Gesicht und im Bogen um den Helm
# (Abstand Achse–Helm-Mitte ≥ 33 cm) über den Kopf, Arme gestreckt (Achse 204 cm). Zurück auf die Brust, über die
# Oberschenkel zum Boden. Länge 6,0 s.
LGL_GX = 0.30
LGL_R = 0.15
LGL_FLOOR = (120.0, 45.0)                 # Knie, Rumpf unten
LGL_Y0 = -0.25                            # Achse vor den Sprunggelenken am Boden
LGL_RACK_FWD = 0.27                       # Achse vor den Schultergelenken auf der Brust
LGL_HELM = (0.01, 1.68)                   # Helm-Mitte (y, z) im aufrechten Stand
LGL_COL, LGL_GRIP_COL = '#2B2E36', '#8A8F99'


def lgl_body(knee, lean, hy, head=None, heel=0.0):
    return OL['lb_body'](knee, lean, hy, heel=heel, head=head)


def lgl_log(p, c):
    """Pose-Punkte des Logs um die Achsmitte c: Rohrstücke außen, Mittelstück, Griffe in den Aussparungen, Hülsen."""
    q = dict(p, BBx=c[0], BBy=c[1], BBz=c[2])
    for i, dx in enumerate((-1.15, -1.00, -0.38, -0.22, 0.22, 0.38, 1.00, 1.15)):
        q['LG%dx' % i], q['LG%dy' % i], q['LG%dz' % i] = c[0] + dx, c[1], c[2]
    # Neutralgriffe quer zur Achse, sie rollen mit der Hand: senkrecht zu deren Längsachse
    hand = fk(q, ROOT0)['handR']
    hy, hz = hand[1][1] - hand[0][1], hand[1][2] - hand[0][2]
    d = math.hypot(hy, hz)
    for sd, gx in (('L', LGL_GX), ('R', -LGL_GX)):
        for e, w in (('A', 0.10), ('B', -0.10)):
            q['LGG' + sd + e + 'x'] = c[0] + gx
            q['LGG' + sd + e + 'y'], q['LGG' + sd + e + 'z'] = c[1] - w * hz / d, c[2] + w * hy / d
    return q


def lgl_hold(p, c, pole):
    return lgl_log(OL['lb_set'](p, list(c), LGL_GX, pole=pole), c)


def lgl_floor_hy():
    k, l = LGL_FLOOR
    return OL['_bisect'](lambda h: OL['lb_hang'](lgl_body(k, l, h), LGL_Y0, LGL_GX)['BBz'] - LGL_R, -0.2, 0.5)


def lgl_hang(knee, lean, hy, y=LGL_Y0):
    q = OL['lb_hang'](lgl_body(knee, lean, hy), y, LGL_GX)
    return lgl_log(q, [q['BBx'], q['BBy'], q['BBz']])


def lgl_lap(knee, lean, hy, z=0.70):
    """Log liegt auf den Oberschenkeln: Achse 22,5 cm (Oberschenkel 7,5 + Log 15) über der Oberschenkelachse."""
    from lib import fk
    p = lgl_body(knee, lean, hy)
    a, e = fk(p, ROOT0)['thighR']
    d = [e[i] - a[i] for i in range(3)]
    n = math.sqrt(sum(c * c for c in d))
    d = [c / n for c in d]
    nr = [0.0, d[2], -d[1]]
    if nr[2] < 0:
        nr = [-c for c in nr]
    t = min((i / 100 for i in range(101)), key=lambda t: abs(a[2] + d[2] * n * t + nr[2] * (LGL_R + 0.075) - z))
    c = [0.0] + [a[j] + d[j] * n * t + nr[j] * (LGL_R + 0.075) for j in (1, 2)]
    return lgl_hold(p, c, lambda sx: [sx * 0.8, 0.2, -0.6])


def lgl_rack(knee, lean, hy=0.0, heel=0.0, head=None, z=None):
    """Log auf der Brust, Achse LGL_RACK_FWD vor den Schultergelenken, 9,5 cm unter ihnen; Ellbogen vorn unten."""
    p = lgl_body(knee, lean, hy, head=head, heel=heel)
    S = [joint(p, 'upperarm' + sd) for sd in 'LR']
    m = [(S[0][i] + S[1][i]) / 2 for i in range(3)]
    c = [m[0], m[1] - LGL_RACK_FWD, m[2] - 0.095 if z is None else z]
    return lgl_hold(p, c, lambda sx: [sx * 0.5, -1.0, -1.0])


def lgl_press(knee, lean, hy, u, heel=0.0, head=0.0):
    """Drücken: u 0 → 1 vom Gesicht (Achse 33 cm vor der Helm-Mitte auf ihrer Höhe) im Bogen bis über den Kopf."""
    p = lgl_body(knee, lean, hy, head=head, heel=heel)
    hy0, hz0 = LGL_HELM
    a = math.radians(90.0 * u)
    c = [0.0, hy0 - 0.34 * math.cos(a) + 0.0 * u, hz0 + 0.34 * math.sin(a) + heel]
    return lgl_hold(p, c, lambda sx: [sx * (0.4 + 0.6 * u), -1.0 + 1.2 * u, -0.3])


def lgl_over(head=0.0):
    q = OL['lb_over'](lgl_body(4.0, 0.0, 0.0, head=head), bar_y=-0.02, gx=LGL_GX)
    return lgl_log(q, [q['BBx'], q['BBy'], q['BBz']])


def lgl_poses():
    F = lgl_hang(*LGL_FLOOR, lgl_floor_hy())
    K = lgl_hang(95.0, 45.0, 0.26, y=-0.33)
    L = lgl_lap(70.0, 35.0, 0.20)
    X = lgl_hold(lgl_body(12.0, -6.0, 0.0), [0.0, -0.27, 1.02], lambda sx: [sx * 0.8, 0.4, -0.2])
    C = lgl_rack(30.0, 4.0, 0.05)
    R = lgl_rack(4.0, 2.0)
    D = lgl_rack(25.0, 2.0, 0.04)
    J1 = lgl_press(3.0, -3.0, 0.02, 0.0, heel=0.05, head=-12.0)
    J2 = lgl_press(4.0, -3.0, 0.01, 0.5, head=-8.0)
    O = lgl_over()
    keys = [(0, 'F', F), (4, 'F1', F), (14, 'K', K), (24, 'L', L), (36, 'X', X), (46, 'C', C), (56, 'R', R),
            (64, 'D', D), (70, 'J1', J1), (76, 'J2', J2), (82, 'O', O), (92, 'O1', O), (100, 'J3', J2),
            (108, 'R2', R), (120, 'L2', L), (132, 'K2', K), (142, 'F2', F)]
    return timed(keys, 144)


def lgl_props():
    def at(i):
        return {'at': 'p:LG%d' % i}
    griffe = [G.rohr('p:LGG%sA' % sd, 'p:LGG%sB' % sd, 0.018, LGL_GRIP_COL, 1.0) for sd in 'LR']
    # Holme der Aussparungen: tragen die Griffe und verbinden die Rohrstücke
    holme = [G.rohr({'at': 'p:LGG%s%s' % (sd, e), 'off': [-0.085, 0.0, 0.0]},
                    {'at': 'p:LGG%s%s' % (sd, e), 'off': [0.085, 0.0, 0.0]}, 0.012, LGL_COL) for sd in 'LR' for e in 'AB']
    return [G.rohr(at(1), at(2), LGL_R, LGL_COL), G.rohr(at(3), at(4), LGL_R, LGL_COL),
            G.rohr(at(5), at(6), LGL_R, LGL_COL), G.rohr(at(0), at(1), 0.025, LGL_GRIP_COL, 1.0),
            G.rohr(at(6), at(7), 0.025, LGL_GRIP_COL, 1.0)] + griffe + holme


_LGL, _LGL_KEYS = lgl_poses()
mv('ex-log-lift', _LGL,
   ('Log (Stahlrohr Ø 30 cm, 200 cm lang, Neutralgriffe 60 cm auseinander in Aussparungen) quer vor den Schienbeinen, '
    'Achse 15 cm hoch, 25 cm vor den Sprunggelenken; Füße hüftbreit, Knie 120°, Rumpf 45° vor, Rücken gerade, Arme '
    'gestreckt an den Griffen.',
    {'K': 'Abheben: Hüfte streckt teilweise, Log vor die Knie (Achse 38 cm).',
     'L': 'Auf die Oberschenkel: Log liegt auf den Oberschenkeln (Achse 70 cm), Knie 70°, Rumpf 35° vor.',
     'X': 'Hüfte stößt nach vorn, der Log rollt den Bauch hinauf.',
     'C': 'Ellbogen schnell unter den Log, Fangen auf der Brust (Knie 30°).',
     'R': 'Aufgerichtet: Log auf der Brust (Achse 135 cm), Ellbogen vorn.',
     'D': 'Dip: Knie 25°, Rumpf aufrecht.',
     'J1': 'Stoß: Beine strecken explosiv, Fersen 5 cm hoch, Kopf zurück; der Log steigt vor dem Gesicht.',
     'O': 'Oben: Arme gestreckt, Achse 204 cm über dem Mittelfuß, Kopf wieder vorn.',
     'R2': 'Ablassen auf die Brust, dann über die Oberschenkel zum Boden.'},
    'Füße.',
    'Rundrücken beim Abheben.'),
   seq_of(_LGL_KEYS),
   {'cam': [-3.0, -2.6, 1.30], 'target': [0.0, -0.10, 1.00], 'lens': 30},       # vorn rechts 40° (Log verdeckt im Profil)
   props=lgl_props(),
   soll={'F': {'knieR': (120, 3)}, 'D': {'knieR': (25, 3)}, 'O': {'ellbogenR': (2, 4)}})


# ---------- #3392 Schulterpresse an der Maschine ----------
# Gleiche Stapelmaschine wie die Brustpresse (geraete.brustpresse, #1914, cpm_* aus ablauf_horizontal_press): Sitz 40 cm,
# Füße flach, Lehne 10° zurück (80°), Schultergelenke 100 cm. Waagerechte Griffe (Obergriff) unten 117 cm, 60 cm
# auseinander, 6 cm vor den Schultergelenken; oben zusammen 5 cm weiter innen und 8 cm vor den Schultergelenken, so hoch, dass
# der rechte Arm 10° gebeugt ist (der im Rig längere linke Arm greift dafür etwas weiter außen). Jeder Griff hängt an
# einem Hebel von einem Lager hinter dem Kopf; die Griffe laufen auf dem Kreisbogen um dieses Lager.
MOP_X0, MOP_Y0, MOP_Z0 = 0.30, 0.04, 1.17
MOP_X1, MOP_Y1 = 0.26, 0.02
MOP_BACK = 0.42                                    # Lager so weit hinter der Mitte des Griffwegs
_MOP_P = HPR['cpm_body']()


def mop_top(sd='R', x=MOP_X1):
    sx = 1 if sd == 'L' else -1
    lo, hi = 1.40, 1.70
    for _ in range(30):
        z = (lo + hi) / 2
        q = CA['arm_exact'](_MOP_P, sd, [sx * x, MOP_Y1, z], [sx, -0.3, -0.5])
        lo, hi = (z, hi) if messung.winkel(q, ROOT0)[0]['ellbogen' + sd] > 10 else (lo, z)
    return round(lo, 4)


import messung  # noqa: E402
MOP_Z1 = mop_top()


def mop_left_x():
    lo, hi = MOP_X1, MOP_X1 + 0.08
    for _ in range(30):
        x = (lo + hi) / 2
        q = CA['arm_exact'](_MOP_P, 'L', [x, MOP_Y1, MOP_Z1], [1, -0.3, -0.5])
        lo, hi = (lo, x) if messung.winkel(q, ROOT0)[0]['ellbogenL'] < 10 else (x, hi)
    return round(lo, 4)


MOP_X1L = mop_left_x()


def mop_arc(sx):
    """Kreis um das Lager: Mittelpunkt P, Radius, Einheitsvektoren der Sehne (unten → oben) und zum Lager."""
    a = [sx * MOP_X0, MOP_Y0, MOP_Z0]
    b = [sx * (MOP_X1L if sx > 0 else MOP_X1), MOP_Y1, MOP_Z1]
    m = [(a[i] + b[i]) / 2 for i in range(3)]
    c = math.dist(a, b) / 2
    d = [(b[i] - a[i]) / (2 * c) for i in range(3)]
    n = [0.0, d[2], -d[1]]                           # senkrecht zur Sehne, nach hinten
    k = math.hypot(*n)
    n = [v / k for v in n]
    if n[1] < 0:
        n = [-v for v in n]
    P = [m[i] + MOP_BACK * n[i] for i in range(3)]
    return P, math.hypot(c, MOP_BACK), d, n, c


def mop_grip(sx, e):
    P, R, d, n, c = mop_arc(sx)
    t = math.asin(c / R) * (2 * e - 1)
    return [P[i] + R * math.sin(t) * d[i] - R * math.cos(t) * n[i] for i in range(3)]


def mop_pose(e):
    e = round(e, 4)
    p = _MOP_P
    pts = {}
    for sd, sx in (('L', 1), ('R', -1)):
        g = mop_grip(sx, e)
        p = CA['arm_exact'](p, sd, g, [sx, -0.3, -0.5])
        p = HPR['dbb_grip'](p, sd, (1.0, 0.0, 0.0), (0.0, -1.0, 0.0))
        pts.update({'G%sx' % sd: g[0], 'G%sy' % sd: g[1], 'G%sz' % sd: g[2]})
    pts.update({'STKx': 0.0, 'STKy': HPR['cpm_stack_y'](), 'STKz': 0.08 + 14 * 0.026 + 0.20 * e})
    return dict(p, **pts)


def mop_bearing(sx):
    P = mop_arc(sx)[0]
    return [round(P[0] + sx * 0.11, 4), round(P[1], 4), round(P[2], 4)]


_MOP, _MOP_KEYS = _updown(mop_pose, 24, 7, 41)
mv('ex-machine-ohp', _MOP,
   ('Schulterpresse (Stapelmaschine), 6 Platten (30 kg): Sitz 40 cm, Füße flach, Rücken an der Lehne (80°); Obergriff '
    'an den waagerechten Griffen 117 cm hoch, 60 cm auseinander, knapp vor den Schultern; Ellbogen seitlich unter den '
    'Griffen.',
    {'O': 'Drücken: Griffe auf dem Bogen fast senkrecht nach oben (in der Mitte 6 cm vor der geraden Linie), zusammen 5 cm nach innen, bis %d cm, Ellbogen 10° gebeugt.'
          % round(MOP_Z1 * 100),
     'O2': 'Oben kurz halten.',
     'D39': 'Kontrolliert auf derselben Bahn zurück bis 117 cm; Stapel setzt nicht ab.'},
    'Rücken und Kopf an der Lehne, Gesäß, Füße.',
    'Gesäß rutscht vor; Ellbogen durchgestreckt.'),
   seq_of(_MOP_KEYS),
   {'cam': [-1.45, -2.4, 1.30], 'target': [0.0, 0.05, 1.10], 'lens': 32},
   props=G.brustpresse(0.0, HPR['CPM_SEAT'], HPR['cpm_back'](), 10.0,
                       {'L': mop_bearing(1), 'R': mop_bearing(-1)}),
   soll={'A': {'griffR': {'xyz': (None, None, 117), 'tol': 2}},
         'O': {'ellbogenR': (10, 3), 'ellbogenL': (10, 3)}})


# ---------- #3393 Schulterdrücken ----------
# Stand, Fersen 30 cm, Knie 3°; Langhantel 40 kg im Obergriff (Handmitten 55 cm) vorn auf den Schultern (147 cm), 10 cm
# vor den Sprunggelenken über dem Mittelfuß. Beim Drücken weicht der Kopf zurück und die Stange geht knapp vor dem Helm
# (Halbmesser 17 cm) vorbei, höchstens 2 cm vor der Mittelfußlinie; über dem Helm schiebt sich der Kopf nach vorn unter
# die Stange, der Körper rückt dabei 5 cm vor (Schultern unter die Stange) und die Schultern heben sich 3 cm, oben Arme
# gestreckt.
OHP2_GX = 0.275
OHP2_Y = -0.10                                   # Stange über dem Mittelfuß
OHP2_Z0 = 1.475                                  # auf den vorderen Schultern
OHP2_HY = -0.05                                  # oben: Körper 5 cm vor
OHP2_HEAD = (-22.0, 10.0)                        # Kopf zurück, oben vor


def _ohp2_s(u, a, b):
    """Weicher Übergang 0 → 1 zwischen u = a und u = b."""
    t = min(1.0, max(0.0, (u - a) / (b - a)))
    return 0.5 - 0.5 * math.cos(math.pi * t)


def ohp2_body(u):
    head = OHP2_HEAD[0] * _ohp2_s(u, 0.0, 0.3) + (OHP2_HEAD[1] - OHP2_HEAD[0]) * _ohp2_s(u, 0.62, 1.0)
    p = OL['lb_body'](3.0, 0.0, OHP2_HY * _ohp2_s(u, 0.55, 1.0), x=0.15, head=head)
    return OL['shrug'](p, 0.03 * _ohp2_s(u, 0.6, 1.0))              # Schulterblätter drehen nach oben


OHP2_TOP = OL['lb_over'](ohp2_body(1.0), bar_y=OHP2_Y, gx=OHP2_GX)['BBz']


def ohp2_pose(u):
    """u = 0 Stange auf den Schultern … 1 Arme gestreckt über dem Kopf."""
    u = round(u, 4)
    p = ohp2_body(u)
    if u >= 1.0:
        return OL['lb_over'](p, bar_y=OHP2_Y, gx=OHP2_GX)
    z = OHP2_Z0 + (OHP2_TOP - OHP2_Z0) * u
    y = OHP2_Y - 0.02 * math.sin(math.pi * min(1.0, u / 0.6))     # vor dem Helm etwas vor
    w = _ohp2_s(u, 0.0, 0.6)

    def pole(sx):
        a, b = [sx * 0.25, -1.0, -0.4], [sx * 0.35, 0.05, -1.0]
        return [a[i] + (b[i] - a[i]) * w for i in range(3)]
    return OL['lb_set'](p, [0.0, y, z], OHP2_GX, pole=pole)


_OHP2, _OHP2_KEYS = _updown(ohp2_pose, 22, 7, 34)
_OHP2['P'] = ohp2_pose(0.0)
_OHP2_KEYS = _OHP2_KEYS + [('P', 5)]
mv('ex-ohp', _OHP2,
   ('Stand, Fersen 30 cm, Knie fast gestreckt, Gesäß und Bauch fest; Langhantel 40 kg im Obergriff (Handmitten 55 cm) '
    'vorn auf den Schultern am Schlüsselbein (147 cm), über dem Mittelfuß; Unterarme fast senkrecht, Ellbogen etwas vor '
    'der Stange.',
    {'O': 'Drücken: Kopf weicht zurück, die Stange steigt senkrecht knapp vor dem Gesicht vorbei; über dem Kopf schiebt '
          'sich der Kopf nach vorn unter die Stange, Arme gestreckt (%d cm).' % round(OHP2_TOP * 100),
     'O2': 'Oben kurz halten, Stange über dem Mittelfuß.',
     'D36': 'Absenken: Kopf weicht wieder aus, Stange senkrecht zurück auf die Schultern.',
     'P': 'Unten kurz halten.'},
    'Beine gestreckt, Becken, Lendenwirbelsäule.',
    'Zurücklehnen; Knie beugen (Schwung); Stange im Bogen um den Kopf.'),
   seq_of(_OHP2_KEYS),
   {'cam': [-1.55, -2.6, 1.50], 'target': [0.0, -0.05, 1.30], 'lens': 32},
   props=G.langhantel('BB', scheibe=(0.155, 0.03, '#24272F')),
   soll={'A': {'griffR': {'xyz': (None, None, 147), 'tol': 2}, 'knieR': (3, 3)},
         'O': {'ellbogenR': (0, 5), 'ellbogenL': (0, 7)}})


# ---------- #3394 Einarmiges Kettlebell-Drücken zur Seite ----------
# Stand wie #3380 (kbp_rack): rechte Kettlebell 16 kg im Rack, linke Hand hängt. Kopf 30° nach rechts gedreht und 15°
# gehoben (Blick zur Kettlebell). Drücken wie kbp (Kugel dreht außen um den Unterarm nach hinten), aber der Griff geht
# schräg nach außen: oben Arm gestreckt 30° von der Senkrechten zur Seite. Gleichzeitig neigt sich der Oberkörper um
# das Becken 10° nach links (Becken bleibt ruhig). 1,2 s hoch, 0,3 s oben, 1,7 s zurück.
KMS_TILT, KMS_OUT = 10.0, 0.30
KMS_TORSO = ['spine', 'chest', 'upperchest', 'neck', 'head']


def kms_body(f):
    from ablauf_lib import turn
    p = turn(OL['st_body'](AKP_KNEE, 0.0, AKP_X, AKP_OUT), KMS_TORSO, KMS_TILT * f, 'y')
    return turn(turn(p, ['head'], -30.0, 'z'), ['head'], -15.0, 'x')


def kms_up(f, u):
    return OL['kb_up_arm'](OL['kb_rack_arm'](kms_body(f), 'R'), 'R', u, out=0.03 + (KMS_OUT - 0.03) * f)


def kms_keys():
    R = OL['kb_rack_arm'](kms_body(0.0), 'R')
    M1, M2, O = kms_up(0.2, 0.15), kms_up(0.5, 0.35), kms_up(1.0, 0.70)
    X = OL['lerp_pose'](R, M1, 0.5)
    X['KBRx'] -= OL['KP_SWING']
    return [(0, 'R', R), (7, 'X', X), (14, 'M', M1), (21, 'N', M2), (29, 'O', O), (36, 'O2', O),
            (50, 'P', M2), (62, 'Q', M1), (70, 'Y', X)]


_KMS, _KMS_KEYS = timed(kms_keys(), 77)
mv('ex-one-arm-kettlebell-military-press-to-the-side', _KMS,
   ('Stand hüftbreit (Sprunggelenke 30 cm auseinander, Fußspitzen 15° außen), Knie 4°; rechte Kettlebell 16 kg im '
    'Rack: Griff 141 cm vor dem Schlüsselbein, Handfläche nach innen, Kugel außen auf dem Unterarm; linke Hand locker; '
    'Kopf 30° nach rechts gedreht, Blick schräg nach oben.',
    {'X': 'Der Ellbogen löst sich von den Rippen und schwenkt nach außen, die Kugel dreht außen um den Unterarm.',
     'N': 'Die Faust steigt schräg nach außen oben, der Oberkörper beginnt sich nach links zu neigen.',
     'O': 'Arm gestreckt 30° von der Senkrechten zur Seite: Griff 197 cm, 41 cm rechts der Mitte; Oberkörper 10° '
          'nach links geneigt, Becken ruhig.',
     'P': 'Langsam denselben Weg zurück ins Rack (1,7 s), der Oberkörper richtet sich auf.'},
    'Becken, Beine, linke Hand, Blickrichtung.',
    'Ellbogen bleibt oben gebeugt; Becken schiebt zur Seite.'),
   seq_of(_KMS_KEYS),
   {'cam': [-0.3, -3.6, 1.50], 'target': [-0.12, 0.0, 1.25], 'lens': 32},
   props=OL['kb_rack_props']('R', OL['KB_YELLOW']),
   soll={'R': {'griffR': {'xyz': (None, None, 141), 'tol': 3}},
         'O': {'ellbogenR': (0, 4), 'griffR': {'xyz': (None, None, 197), 'tol': 3}}})


# ---------- #3395 Einarmiger Kettlebell-Para-Press ----------
# Stand wie #3380 (kbp_rack ohne Rack), rechte Kettlebell 16 kg. Start in der W-Haltung: Oberarm waagrecht zur Seite
# (Ellbogen 4 cm vor der Schulterachse), Ellbogen 90°, Unterarm senkrecht, Kugel hinten auf dem Unterarm. Drücken: die
# Faust steigt und wandert nach innen über die Schulter, bis der Arm neben dem Ohr gestreckt ist (Griff 205 cm);
# zurück, bis der Oberarm wieder waagrecht ist. Linke Hand hängt locker.
def kpp_ball(q, side):
    from lib import fk
    e, w = fk(q, ROOT0)['forearm' + side]
    f = [w[i] - e[i] for i in range(3)]
    n = math.sqrt(sum(v * v for v in f))
    c = [w[i] - 0.09 * f[i] / n + (0.11 if i == 1 else 0.0) for i in range(3)]
    return dict(q, **{'KB' + side + k: c[i] for i, k in enumerate('xyz')})


def kpp_w(p, side='R'):
    """W-Haltung: Oberarm waagrecht zur Seite, Ellbogen 90°, Unterarm senkrecht."""
    from lib import _blen
    sx = 1 if side == 'L' else -1
    S = joint(p, 'upperarm' + side)
    l1 = _blen('upperarm' + side)
    l2 = _blen('forearm' + side) + 0.45 * _blen('hand' + side)
    g = [S[0] + sx * l1, S[1] - 0.04, S[2] + l2]
    return kpp_ball(OL['arm_exact'](p, side, g, [sx * 1.0, 0.1, -0.2]), side)


def kpp_at(e):
    """e = 0 W-Haltung, 1 Arm gestreckt über der Schulter (Griff 3 cm außen); Faust auf gerader Linie."""
    p = OL['st_body'](AKP_KNEE, 0.0, AKP_X, AKP_OUT)
    if e <= 0:
        return kpp_w(p)
    W = OL['_grip'](kpp_w(p), 'R')
    T = OL['_grip'](OL['kb_up_arm'](p, 'R', 0.70), 'R')
    g = [W[i] + (T[i] - W[i]) * e for i in range(3)]
    return kpp_ball(OL['arm_exact'](p, 'R', g, [-1.0, 0.1, -0.2]), 'R')


_KPP, _KPP_KEYS = _updown(kpp_at, 24, 7, 41)
mv('ex-one-arm-kettlebell-para-press', _KPP,
   ('Stand hüftbreit (Sprunggelenke 30 cm auseinander, Fußspitzen 15° außen), Knie 4°; rechte Kettlebell 16 kg in der '
    'W-Haltung: Oberarm waagrecht zur Seite, Ellbogen 90°, Unterarm senkrecht, Faust 173 cm, Handfläche nach vorn, '
    'Kugel hinten auf dem Unterarm; linke Hand locker.',
    {'U10': 'Drücken: die Faust steigt und wandert dabei nach innen über die Schulter.',
     'O': 'Arm gestreckt neben dem Ohr, Griff 205 cm.',
     'D47': 'Langsam zurück, bis der Oberarm wieder waagrecht zur Seite steht (1,7 s).'},
    'Rumpf, Beine, linke Hand.',
    'Ellbogen sinkt unter die Schulter; Seitneigen.'),
   seq_of(_KPP_KEYS),
   {'cam': [-0.5, -3.4, 1.50], 'target': [0.0, 0.0, 1.30], 'lens': 32},
   props=OL['kb_rack_props']('R', OL['KB_YELLOW']),
   soll={'A': {'ellbogenR': (90, 4)},
         'O': {'ellbogenR': (0, 4), 'griffR': {'xyz': (None, None, 205), 'tol': 3}}})


# ---------- #3396 Einarmiger Kettlebell-Push-Press ----------
# Stand wie #3380 (kbp_rack): rechte Kettlebell 16 kg im Rack, linke Hand hängt. Dip wie #3370 (Knie 4 → 25°, Rumpf
# senkrecht), schnell umkehren, Fersen 3 cm hoch, der Schwung treibt die Kettlebell hoch, der Arm drückt bis gestreckt
# (Griff 205 cm, Kugel hinten auf dem Unterarm); langsam zurück ins Rack. 2,4 s.
def kpu_body(knee, heel=0.0):
    return OL['st_body'](knee, 0.0, AKP_X, AKP_OUT, heel=heel)


def kpu_keys():
    R = OL['kb_rack_arm'](kpu_body(AKP_KNEE), 'R')
    D = OL['kb_rack_arm'](kpu_body(DKP_DIP), 'R')
    U = OL['kb_up_arm'](R, 'R', 0.15)
    X = OL['lerp_pose'](R, U, 0.5)
    X['KBRx'] -= OL['KP_SWING']
    T = OL['kb_up_arm'](OL['kb_rack_arm'](kpu_body(AKP_KNEE, heel=0.03), 'R'), 'R', 0.35)
    M = OL['kb_up_arm'](R, 'R', 0.35)
    O = OL['kb_up_arm'](R, 'R', 0.70)
    return [(0, 'R', R), (7, 'D', D), (11, 'X', X), (15, 'T', T), (19, 'O', O), (26, 'O2', O), (36, 'M', M),
            (42, 'U', U), (48, 'X2', X), (54, 'R2', R)]


_KPU, _KPU_KEYS = timed(kpu_keys(), 58)
mv('ex-one-arm-kettlebell-push-press', _KPU,
   ('Stand hüftbreit (Sprunggelenke 30 cm auseinander, Fußspitzen 15° außen), Knie 4°; rechte Kettlebell 16 kg im '
    'Rack: Griff 141 cm vor dem Schlüsselbein, Kugel außen auf dem Unterarm, Ellbogen an den Rippen; linke Hand locker.',
    {'D': 'Dip: Knie 25°, Rumpf bleibt senkrecht, die Kettlebell bleibt im Rack.',
     'T': 'Schnell umkehren: Beine strecken, Fersen 3 cm hoch, der Schwung treibt die Kettlebell hoch.',
     'O': 'Arm gestreckt neben dem Ohr, Griff 205 cm, Kugel hinten auf dem Unterarm.',
     'R2': 'Langsam zurück ins Rack.'},
    'Rumpf, linke Hand.',
    'Gesäß zurück im Dip; Hohlkreuz.'),
   seq_of(_KPU_KEYS),
   {'cam': [-3.6, -0.6, 1.40], 'target': [0.0, 0.0, 1.20], 'lens': 32},
   props=OL['kb_rack_props']('R', OL['KB_YELLOW']),
   soll={'R': {'griffR': {'xyz': (None, None, 141), 'tol': 3}, 'knieR': (4, 3)},
         'D': {'knieR': (25, 3)},
         'O': {'ellbogenR': (0, 4), 'griffR': {'xyz': (None, None, 205), 'tol': 3}}})


# ---------- #3397 Überkopfdrücken ----------
# Wie #3393 (ohp2_*), nur Fersen schulterbreit 35 cm; Langhantel vorn auf den Schultern (147 cm), Kopf weicht zurück,
# Stange senkrecht knapp vor dem Helm vorbei, oben schiebt sich der Kopf unter die Stange, Arme gestreckt.
def ovp_body(u):
    head = OHP2_HEAD[0] * _ohp2_s(u, 0.0, 0.3) + (OHP2_HEAD[1] - OHP2_HEAD[0]) * _ohp2_s(u, 0.62, 1.0)
    p = OL['lb_body'](3.0, 0.0, OHP2_HY * _ohp2_s(u, 0.55, 1.0), x=0.175, head=head)
    return OL['shrug'](p, 0.03 * _ohp2_s(u, 0.6, 1.0))


OVP_TOP = OL['lb_over'](ovp_body(1.0), bar_y=OHP2_Y, gx=OHP2_GX)['BBz']


def ovp_pose(u):
    """u = 0 Stange auf den Schultern … 1 Arme gestreckt über dem Kopf."""
    u = round(u, 4)
    p = ovp_body(u)
    if u >= 1.0:
        return OL['lb_over'](p, bar_y=OHP2_Y, gx=OHP2_GX)
    z = OHP2_Z0 + (OVP_TOP - OHP2_Z0) * u
    y = OHP2_Y - 0.02 * math.sin(math.pi * min(1.0, u / 0.6))
    w = _ohp2_s(u, 0.0, 0.6)

    def pole(sx):
        a, b = [sx * 0.25, -1.0, -0.4], [sx * 0.35, 0.05, -1.0]
        return [a[i] + (b[i] - a[i]) * w for i in range(3)]
    return OL['lb_set'](p, [0.0, y, z], OHP2_GX, pole=pole)


_OVP, _OVP_KEYS = _updown(ovp_pose, 22, 7, 34)
_OVP['P'] = ovp_pose(0.0)
_OVP_KEYS = _OVP_KEYS + [('P', 5)]
mv('ex-overhead-press', _OVP,
   ('Stand, Fersen schulterbreit (35 cm), Knie fast gestreckt; Langhantel im Obergriff knapp weiter als schulterbreit '
    'vorn auf den Schultern (147 cm), über dem Mittelfuß.',
    {'O': 'Drücken: Kopf geht leicht zurück, die Stange steigt senkrecht vor dem Gesicht vorbei; dann schiebt sich der '
          'Kopf unter die Stange, Arme gestreckt (%d cm).' % round(OVP_TOP * 100),
     'O2': 'Oben kurz halten.',
     'D36': 'Absenken: senkrecht zurück auf die Schultern.',
     'P': 'Unten kurz halten.'},
    'Beine, Becken.',
    'Zurücklehnen.'),
   seq_of(_OVP_KEYS),
   {'cam': [-1.55, -2.6, 1.50], 'target': [0.0, -0.05, 1.30], 'lens': 32},
   props=G.langhantel('BB', scheibe=(0.155, 0.03, '#24272F')),
   soll={'A': {'griffR': {'xyz': (None, None, 147), 'tol': 2}, 'knieR': (3, 3)},
         'O': {'ellbogenR': (0, 5), 'ellbogenL': (0, 7)}})


# ---------- #3398 Stützhalten am Barren ----------
# Dip-Barren wie #2950 (dip_*, G.dip_barren), Holme 125 cm, Mitten 50 cm auseinander (PBH_GX). Start im Stand (Sprung-
# gelenke 8,8 cm) zwischen den Holmen, Hände auf den Holmen, Ellbogen nach hinten gebeugt. Hochdrücken: der Rumpf steigt
# senkrecht, bis die Arme gestreckt sind (Schultergelenke auf der Höhe von HPR dip_ends oben); dabei beugen sich die
# Knie auf 90° nach hinten (Oberschenkel senkrecht, Unterschenkel waagrecht), die Füße lösen sich vom Boden. Halten,
# dann denselben Weg zurück in den Stand.
PBH_GX = 0.25


def pbh_pose(e):
    """e = 0 Stand mit Händen auf den Holmen, 1 Stütz mit gestreckten Armen, Knie 90°."""
    from ablauf_lib import body
    from lib import fk
    e = round(e, 4)
    base = body((0.0, 0.0, 0.90), 0.0)
    base = dict(base, dz=base['dz'] + 0.088 - min(fk(base, ROOT0)['shin' + sd][1][2] for sd in 'LR'))
    S0 = [(joint(base, 'upperarmL')[i] + joint(base, 'upperarmR')[i]) / 2 for i in range(3)]
    top = HPR['dip_ends'](PBH_GX)[0]
    p = dict(base, dz=base['dz'] + (top[2] - S0[2]) * e)
    r = fk(base, ROOT0)
    k = math.radians(87.0 * e)
    for sd in 'LR':
        for b in ('thigh', 'shin', 'foot'):
            h, t = r[b + sd]
            x, y, z = t[0] - h[0], t[1] - h[1], t[2] - h[2]
            if b != 'thigh':                    # Unterschenkel und Fuß um die Querachse nach hinten drehen
                y, z = y * math.cos(k) - z * math.sin(k), y * math.sin(k) + z * math.cos(k)
            p[b + sd] = dir_to(b + sd, [x, y, z])
    for sd, sx in (('L', 1), ('R', -1)):
        p = CA['arm_exact'](p, sd, [sx * PBH_GX, 0.0, HPR['DIP_GZ']], [sx * 0.15, 1.0, 0.0])
    return p


_PBH, _PBH_KEYS = timed([(0, 'A', pbh_pose(0.0)), (7, 'U7', pbh_pose(0.5)), (19, 'O', pbh_pose(1.0)),
                         (125, 'O2', pbh_pose(1.0)), (137, 'D137', pbh_pose(0.5))], 144)
mv('ex-parallel-bar-hold', _PBH,
   ('Dip-Barren, Holme 125 cm hoch, Mitten 50 cm auseinander; Stand zwischen den Holmen, Hände auf den Holmen neben '
    'der Brust, Ellbogen nach hinten gebeugt.',
    {'U7': 'Kräftig nach unten drücken: die Arme strecken sich, der Körper steigt senkrecht, die Knie beugen sich '
           'nach hinten und die Füße lösen sich vom Boden.',
     'O': 'Stütz: Arme gestreckt, Schultern tief (Schultergelenke 183 cm), Körper senkrecht, Knie 90° nach hinten.',
     'O2': 'Ruhig halten.',
     'D137': 'Langsam absteigen in den Stand.'},
    'Rumpf und Beine, kein Pendeln.',
    'Schultern zu den Ohren.'),
   seq_of(_PBH_KEYS),
   {'cam': [-1.6, -2.8, 1.40], 'target': [0.0, 0.0, 1.15], 'lens': 32},
   props=G.dip_barren(PBH_GX, 0.0),
   soll={'O': {'ellbogenL': (0, 8), 'ellbogenR': (0, 8), 'knieR': (90, 5), 'rumpf': (0, 3),
               'schulterR': {'xyz': (None, None, 183), 'tol': 2}},
         'A': {'knieR': (0, 8), 'griffR': {'xyz': (None, None, 123), 'tol': 2}}})


# ---------- #3399 Hecht-Liegestütz ----------
# Umgekehrtes V auf der Matte: Füße auf den Fußballen (Sprunggelenke 10 cm, anti_extension.pike), Beine gestreckt;
# Hände flach, Griffmitten 50 cm auseinander, 111 cm vor den Sprunggelenken, Finger nach vorn. Oben Beine 60° über der
# Waagerechten und Arme gestreckt in der Rumpflinie (Hüfte 110°). Senken: Ellbogen nach hinten außen beugen, das Becken
# sinkt mit (Beine 45°), bis der Helm (Halbmesser 17 cm) 3 cm über der Matte knapp vor den Händen ankommt (Rumpfbeugung
# per Bisektion). Der Kopf bleibt in der Rumpflinie.
PKP_GX, PKP_GY = 0.25, -1.11
PKP_TOP = (60.0, 100.0)             # Beinwinkel, Beugung des Rumpfs zur Beinlinie
PKP_LOW_A = 45.0
PKP_HELM = 0.03                     # Helm unten über der Matte


def pkp_raw(alpha, h):
    from ablauf_anti_extension import pike
    from ablauf_lib import hand_to
    p = pike(alpha, h)
    for sd, sx in (('L', 1), ('R', -1)):
        p = hand_to(p, sd, [sx * PKP_GX, PKP_GY, 0.05], [sx * 1.0, 1.0, 0.2], hand=[0.0, -1.0, -0.02])
    return p


def pkp_helm(p):
    from lib import fk
    a, b = fk(p, ROOT0)['head']
    return [(a[i] + b[i]) / 2 for i in range(3)]


def pkp_low_h():
    lo, hi = 70.0, 120.0
    for _ in range(30):
        m = (lo + hi) / 2
        lo, hi = (m, hi) if pkp_helm(pkp_raw(PKP_LOW_A, m))[2] - 0.17 > PKP_HELM else (lo, m)
    return round((lo + hi) / 2, 3)


PKP_LOW = (PKP_LOW_A, pkp_low_h())


def pkp_at(e):
    return pkp_raw(*[PKP_TOP[i] + (PKP_LOW[i] - PKP_TOP[i]) * e for i in range(2)])


_PKP, _PKP_KEYS = _updown(pkp_at, 29, 5, 34)
mv('ex-pike-push-ups', _PKP,
   ('Umgekehrtes V auf der Matte: Hände flach 50 cm auseinander, Finger nach vorn; Füße auf den Fußballen 111 cm hinter '
    'den Griffmitten, Beine gestreckt; Becken 84 cm hoch, Hüfte 110° gebeugt, Arme gestreckt in der Rumpflinie, Kopf '
    'zwischen den Armen.',
    {'O': 'Senken: Ellbogen nach hinten außen bis 100° beugen, das Becken sinkt auf 71 cm; der Helm kommt zwischen den '
          'Händen bis 3 cm über die Matte, knapp vor den Händen.',
     'O2': 'Unten kurz.',
     'D41': 'Zurück drücken, bis die Arme gestreckt sind.'},
    'Füße, Hände, Beine gestreckt, Kopf in der Rumpflinie.',
    'Hüfte sinkt in den Liegestütz.'),
   seq_of(_PKP_KEYS),
   {'cam': [-3.4, -0.55, 0.60], 'target': [0.0, -0.55, 0.45], 'lens': 30},
   props=[G.matte((0.0, -0.55), laengs='y')],
   soll={'A': {'ellbogenR': (2, 4), 'becken': {'xyz': (None, None, 84), 'tol': 2}},
         'O': {'ellbogenR': (100, 6), 'becken': {'xyz': (None, None, 71), 'tol': 2}}})


# ---------- #3400 Pin-Überkopfdrücken ----------
# Wie #3393 (ohp2_pose, Fersen 30 cm, Obergriff Handmitten 55 cm), aber im Power Rack: die Stange liegt still auf den
# Sicherheitsablagen in Kinnhöhe (Stangenmitte 158 cm, Ablagen POP_PIN), Kopf schon etwas zurück, Ellbogen vor der
# Stange. Drücken von den Ablagen bis Arme gestreckt, oben halten, absetzen auf die Ablagen, kurz liegen lassen
# (Hände bleiben an der Stange). Rack vorn 70 cm vor den Sprunggelenken, Stange 10 cm vor ihnen.
POP_Z0 = 1.58
POP_U0 = (POP_Z0 - OHP2_Z0) / (OHP2_TOP - OHP2_Z0)
POP_PIN = POP_Z0 - 0.014 - 0.02                 # Rohr der Ablage Ø 4 cm unter der Griffstange Ø 28 mm


def pop_pose(v):
    """v = 0 Stange auf den Ablagen (158 cm) … 1 Arme gestreckt über dem Kopf."""
    return ohp2_pose(POP_U0 + (1.0 - POP_U0) * v)


_POP, _POP_KEYS = _updown(pop_pose, 19, 7, 26)
_POP['P'] = pop_pose(0.0)
_POP_KEYS = _POP_KEYS + [('P', 20)]
mv('ex-pin-overhead-press', _POP,
   ('Stand im Power Rack, Fersen 30 cm, Knie fast gestreckt; Langhantel liegt still auf den Sicherheitsablagen in '
    'Kinnhöhe (158 cm), Obergriff Handmitten 55 cm, Ellbogen vor und unter der Stange, Kopf leicht zurück.',
    {'O': 'Drücken aus dem Stillstand: die Stange steigt senkrecht vor dem Gesicht vorbei; über dem Kopf schiebt sich '
          'der Kopf nach vorn unter die Stange, Arme gestreckt (%d cm).' % round(OHP2_TOP * 100),
     'O2': 'Oben kurz halten.',
     'D31': 'Absenken: senkrecht zurück, bis die Stange ruhig auf den Ablagen liegt.',
     'P': 'Stange liegt auf den Ablagen, Hände bleiben dran.'},
    'Beine, Becken.',
    'Abprallen von den Ablagen; Zurücklehnen.'),
   seq_of(_POP_KEYS),
   {'cam': [-1.55, -2.6, 1.50], 'target': [0.0, -0.05, 1.35], 'lens': 32},
   props=G.langhantel('BB', scheibe=(0.155, 0.03, '#24272F')) + G.rack(0.0, -0.70, ablage=POP_PIN),
   soll={'A': {'griffR': {'xyz': (None, None, 158), 'tol': 2}, 'knieR': (3, 3)},
         'O': {'ellbogenR': (0, 5), 'ellbogenL': (0, 7)}})


# ---------- #3401 Push Press hinter dem Nacken ----------
# Langhantel 40 kg hinten auf dem oberen Trapez (147 cm), Obergriff 75 cm, Füße hüftbreit, Rumpf aufrecht. Dip: Knie
# 4 → 25° (Stange 2 cm tiefer), schnell umkehren, Fersen 3 cm hoch, der Schwung treibt die Stange vom Rücken; der Kopf
# neigt sich etwas vor, die Stange steigt hinter dem Helm (Halbmesser 17 cm) vorbei und endet mit gestreckten Armen
# über dem Hinterkopf. Langsam zurück auf den Nacken.
PPN_GX = 0.375
PPN_FEET = OL['CP_FEET']
PPN_HY = (-0.1275, -0.1103)                      # Becken: Stange über der Fußmitte (Stand, Dip)
PPN_TOP_Y = -0.11                               # oben über dem Hinterkopf
PPN_CTRL = ((0.03, 1.50), (0.09, 1.90))         # Bézier-Stützpunkte: erst nach hinten, dann hinter dem Helm hoch


def ppn_s(u, a, b):
    t = min(1.0, max(0.0, (u - a) / (b - a)))
    return 0.5 - 0.5 * math.cos(math.pi * t)


def ppn_body(knee=4.0, lean=4.0, hy=PPN_HY[0], heel=0.0, head=None):
    return OL['lb_body'](knee, lean, hy, heel=heel, head=head, **PPN_FEET)


def ppn_head(u):
    """Kopf neigt sich beim Vorbeiziehen 15° vor, oben wieder neutral."""
    return -2.4 + 17.4 * ppn_s(u, 0.0, 0.25) - 15.0 * ppn_s(u, 0.6, 1.0)


PPN_RACK = OL['lb_back'](ppn_body(), PPN_GX)
PPN_DIP = OL['lb_back'](ppn_body(25.0, 6.0, PPN_HY[1]), PPN_GX)
PPN_TOP = OL['lb_over'](ppn_body(head=0.0), bar_y=PPN_TOP_Y, gx=PPN_GX)


def ppn_bar(u):
    """Stange u = 0 auf dem Nacken … 1 oben, kubischer Bogen hinter dem Helm vorbei."""
    p0, (c1, c2) = (PPN_RACK['BBy'], PPN_RACK['BBz']), PPN_CTRL
    p3 = (PPN_TOP['BBy'], PPN_TOP['BBz'])
    v = 1 - u
    return [v ** 3 * p0[i] + 3 * u * v * v * c1[i] + 3 * u * u * v * c2[i] + u ** 3 * p3[i] for i in range(2)]


def ppn_pose(u, heel=0.0):
    u = round(u, 4)
    if u <= 0.0:
        return PPN_RACK
    if u >= 1.0:
        return OL['lb_over'](ppn_body(head=0.0, heel=heel), bar_y=PPN_TOP_Y, gx=PPN_GX)
    y, z = ppn_bar(u)
    return OL['lb_bar'](ppn_body(head=ppn_head(u), heel=heel), [PPN_RACK['BBx'], y, z], PPN_GX, 'out')


def ppn_poses():
    R, D = PPN_RACK, PPN_DIP
    keys = [(0, 'R', R), (7, 'D', D), (9, 'T', ppn_pose(0.06, heel=0.03))]
    for f in range(11, 19, 2):                                   # Antrieb: schnell, dann auslaufen
        t = (f - 9) / 10
        keys.append((f, 'U%d' % f, ppn_pose(0.06 + 0.94 * math.sin(math.pi / 2 * t), heel=0.03 * max(0.0, 1 - 2 * t))))
    O = ppn_pose(1.0)
    keys += [(19, 'O', O), (26, 'O2', O)]
    for f in range(31, 60, 5):                                   # langsam zurück auf den Nacken
        t = (f - 26) / 34
        keys.append((f, 'L%d' % f, ppn_pose(0.5 + 0.5 * math.cos(math.pi * t))))
    keys.append((60, 'R2', R))
    return timed(keys, 62)


_PPN, _PPN_KEYS = ppn_poses()
mv('ex-push-press-behind-the-neck', _PPN,
   ('Stand, Füße hüftbreit (Sprunggelenke 25 cm auseinander, Fußspitzen 10° außen), Knie 4°; Langhantel 40 kg hinten '
    'auf dem oberen Trapez (147 cm) über dem Mittelfuß, Obergriff 75 cm, Ellbogen unten hinten; Rumpf aufrecht.',
    {'D': 'Dip: Knie 25°, Rumpf bleibt senkrecht, Stange 145 cm.',
     'T': 'Schnell umkehren: Beine strecken, Fersen 3 cm hoch, der Schwung löst die Stange vom Rücken.',
     'U13': 'Drücken: der Kopf neigt sich etwas vor, die Stange steigt hinter dem Helm vorbei.',
     'O': 'Arme gestreckt, Stange über dem Hinterkopf (%d cm).' % round(PPN_TOP['BBz'] * 100),
     'L41': 'Langsam hinter dem Kopf zurück auf den Nacken.'},
    'Rumpf senkrecht, Füße.',
    'Kopf nach vorn gestoßen; Hohlkreuz.'),
   seq_of(_PPN_KEYS),
   {'cam': [-2.0, -2.3, 1.45], 'target': [0.0, -0.05, 1.30], 'lens': 32},
   props=G.langhantel('BB', scheibe=(0.155, 0.03, '#24272F')),
   soll={'R': {'griffR': {'xyz': (None, None, 147), 'tol': 2}, 'knieR': (4, 3)},
         'D': {'knieR': (25, 3)},
         'O': {'ellbogenR': (0, 5), 'ellbogenL': (0, 7)}})


# ---------- #3402 Push Press ----------
# Wie #3393 (ohp2_*): Langhantel 50 kg im Obergriff (Handmitten 55 cm) vorn auf den Schultern (147 cm) über dem
# Mittelfuß, Fersen 30 cm. Dip wie #3396/#3401: Knie 3 → 25°, Rumpf senkrecht (Stange nur 2 cm tiefer), schnell
# umkehren, Fersen 3 cm hoch; der Schwung löst die Stange von den Schultern, dann drücken die Arme wie beim
# Schulterdrücken (Kopf weicht zurück, oben unter die Stange). Absenken zurück auf die Schultern, Knie federn leicht.
def bpp_body(u, knee=3.0, heel=0.0):
    head = OHP2_HEAD[0] * _ohp2_s(u, 0.0, 0.3) + (OHP2_HEAD[1] - OHP2_HEAD[0]) * _ohp2_s(u, 0.62, 1.0)
    p = OL['lb_body'](knee, 0.0, OHP2_HY * _ohp2_s(u, 0.55, 1.0), x=0.15, heel=heel, head=head)
    return OL['shrug'](p, 0.03 * _ohp2_s(u, 0.6, 1.0))


def _bpp_sh(p):
    S = [joint(p, 'upperarm' + sd) for sd in 'LR']
    return (S[0][2] + S[1][2]) / 2


BPP_RACK_DZ = OHP2_Z0 - _bpp_sh(ohp2_body(0.0))          # Stange über den Schultergelenken (Rack)


def bpp_pose(u, knee=3.0, heel=0.0):
    """u = 0 Stange auf den Schultern … 1 Arme gestreckt; Knie und Fersen frei."""
    u = round(u, 4)
    p = bpp_body(u, knee, heel)
    if u >= 1.0:
        return OL['lb_over'](p, bar_y=OHP2_Y, gx=OHP2_GX)
    zr = _bpp_sh(bpp_body(0.0, knee, heel)) + BPP_RACK_DZ
    zt = OL['lb_over'](bpp_body(1.0, knee, heel), bar_y=OHP2_Y, gx=OHP2_GX)['BBz']
    z = zr + (zt - zr) * u
    y = OHP2_Y - 0.02 * math.sin(math.pi * min(1.0, u / 0.6))
    w = _ohp2_s(u, 0.0, 0.6)

    def pole(sx):
        a, b = [sx * 0.25, -1.0, -0.4], [sx * 0.35, 0.05, -1.0]
        return [a[i] + (b[i] - a[i]) * w for i in range(3)]
    return OL['lb_set'](p, [0.0, y, z], OHP2_GX, pole=pole)


def bpp_keys():
    R = bpp_pose(0.0)
    keys = [(0, 'R', R)]
    for f in (3, 5):                                              # Dip
        keys.append((f, 'D%d' % f, bpp_pose(0.0, 3.0 + 22.0 * _ohp2_s(f / 7, 0.0, 1.0))))
    keys += [(7, 'D', bpp_pose(0.0, 25.0)), (10, 'T', bpp_pose(0.12, 3.0, 0.03))]
    for f in (13, 16):                                            # Drücken, Fersen zurück
        t = (f - 10) / 9
        keys.append((f, 'U%d' % f, bpp_pose(0.12 + 0.88 * math.sin(math.pi / 2 * t), 3.0, 0.03 * (1 - t))))
    O = bpp_pose(1.0)
    keys += [(19, 'O', O), (26, 'O2', O)]
    for f in range(32, 56, 6):                                    # langsam zurück auf die Schultern
        t = (f - 26) / 30
        keys.append((f, 'L%d' % f, bpp_pose(0.5 + 0.5 * math.cos(math.pi * t))))
    keys += [(56, 'F', bpp_pose(0.0, 12.0)), (62, 'R2', R)]
    return timed(keys, 63)


_BPP, _BPP_KEYS = bpp_keys()
mv('ex-pushpress', _BPP,
   ('Stand, Fersen 30 cm, Knie fast gestreckt; Langhantel 50 kg im Obergriff (Handmitten 55 cm) vorn auf den Schultern '
    'am Schlüsselbein (147 cm), über dem Mittelfuß; Ellbogen etwas vor der Stange.',
    {'D': 'Dip: Knie 25°, Rumpf bleibt senkrecht, Stange 145 cm.',
     'T': 'Explosiv strecken, Fersen 3 cm hoch: der Schwung löst die Stange von den Schultern.',
     'O': 'Arme drücken bis gestreckt (%d cm), Kopf unter der Stange, Fersen wieder am Boden.' % round(OHP2_TOP * 100),
     'L38': 'Absenken zurück auf die Schultern.',
     'F': 'Knie federn beim Auffangen leicht.'},
    'Rumpf senkrecht im Dip.',
    'Gesäß nach hinten im Dip; zu tief.'),
   seq_of(_BPP_KEYS),
   {'cam': [-1.55, -2.6, 1.50], 'target': [0.0, -0.05, 1.30], 'lens': 32},
   props=G.langhantel('BB', scheibe=(0.225, 0.04, '#24272F')),
   soll={'R': {'griffR': {'xyz': (None, None, 147), 'tol': 2}, 'knieR': (3, 3)},
         'D': {'knieR': (25, 3)},
         'O': {'ellbogenR': (0, 5), 'ellbogenL': (0, 7)}})


# ---------- #3403 Military Press sitzend mit Langhantel ----------
# Military-Press-Bank: Sitz 45 cm, Lehne senkrecht (90°), J-Haken an zwei Ständern hinter der Lehne. Rücken an der
# Lehne, Füße flach, Knie 90°; Obergriff 70 cm. Die Stange läuft senkrecht 17 cm vor den Schultergelenken (knapp vor
# dem Visier) von 120 cm vor dem Kinn bis über den Kopf, oben Arme gestreckt; Ellbogen seitlich und etwas vor dem Rumpf.
# Der Kopf ist unten 20° zurückgeneigt und kommt nach vorn, sobald die Stange über dem Helm ist.
SBM_GX = 0.35
SBM_DY = -0.17
SBM_LOW = 1.20
SBM_SEAT = 0.45
SBM_HEAD = 20.0                             # Kopf unten 20° zurückgeneigt


def sbm_body(knee=90.0):
    lo, hi = 0.20, 0.80
    for _ in range(40):
        m = (lo + hi) / 2
        k = messung.winkel(CX['lying'](90, (0.0, SBM_SEAT), feet_y=m, feet_x=0.20), ROOT0)[0]['knieR']
        lo, hi = (m, hi) if k > knee else (lo, m)
    return CX['lying'](90, (0.0, SBM_SEAT), feet_y=(lo + hi) / 2, feet_x=0.20)


_SBM_P = sbm_body()
_SBM_S = [joint(_SBM_P, 'upperarm' + sd) for sd in 'LR']
SBM_Y = round((_SBM_S[0][1] + _SBM_S[1][1]) / 2 + SBM_DY, 4)


def _sbm_reach(x0):
    z = []
    for sd, sx, S in (('L', 1, _SBM_S[0]), ('R', -1, _SBM_S[1])):
        L = CA['_arm_len'](sd) - 1e-4
        dx = x0 + sx * SBM_GX - S[0]
        z.append(S[2] + math.sqrt(L * L - dx * dx - (SBM_Y - S[1]) ** 2))
    return z


def _sbm_top():
    lo, hi = -0.05, 0.05
    for _ in range(40):
        m = (lo + hi) / 2
        zl, zr = _sbm_reach(m)
        lo, hi = (m, hi) if zl > zr else (lo, m)
    m = (lo + hi) / 2
    return m, min(_sbm_reach(m))


SBM_X0, SBM_TOP = _sbm_top()


def sbm_pose(e):
    """e = 0 unten (120 cm vor dem Kinn) … 1 oben (Arme gestreckt)."""
    e = round(e, 4)
    z = SBM_LOW + (SBM_TOP - SBM_LOW) * e
    x0 = SBM_X0 * e
    t = min(1.0, max(0.0, (1.52 - z) / 0.12))            # Kopf zurück, bis die Stange über dem Helm ist
    a = math.radians(SBM_HEAD * (3 * t * t - 2 * t ** 3))
    p = dict(_SBM_P, head=dir_to('head', [0.0, math.sin(a), math.cos(a)]))
    for sd, sx in (('L', 1), ('R', -1)):
        p = CA['arm_exact'](p, sd, [x0 + sx * SBM_GX, SBM_Y, z], [sx * 1.0, -0.45, -0.5])
    return dict(p, BBx=x0, BBy=SBM_Y, BBz=z)


def sbm_props():
    hook = round(SBM_TOP - 0.05, 3)
    out = G.hantelbank(90, 0, (0.0, SBM_SEAT))
    for sx in (-1, 1):                                   # Ständer hinter der Lehne mit J-Haken
        x = sx * 0.55
        out.append(G.rohr([x, 0.30, 0.0], [x, 0.30, hook + 0.10], 0.025))
        out.append(G.rohr([x, 0.30, hook], [x, SBM_Y, hook], 0.015))
        out.append(G.rohr([x, SBM_Y, hook], [x, SBM_Y, hook + 0.04], 0.015))
        out.append(G.rohr([x, 0.30, 0.02], [x, 0.05, 0.02], 0.03))
    return out + G.langhantel('BB', scheibe=(0.155, 0.03, '#24272F'))


_SBM, _SBM_KEYS = _updown(sbm_pose, 24, 7, 41)
mv('ex-seated-barbell-military-press', _SBM,
   ('Sitz auf der Military-Press-Bank (Sitz 45 cm, Lehne senkrecht), Rücken an der Lehne, Füße flach, Knie 90°; '
    'Obergriff 70 cm, Langhantel 30 kg vor den Schultern auf 120 cm vor dem Kinn, Ellbogen seitlich und etwas vor '
    'dem Rumpf.',
    {'U10': 'Drücken: Stange senkrecht vor dem Gesicht vorbei nach oben.',
     'O': 'Arme gestreckt über dem Kopf (%d cm), 17 cm vor den Schultergelenken.' % round(SBM_TOP * 100),
     'O2': 'Oben kurz halten.',
     'D47': 'Absenken: Stange senkrecht zurück bis 120 cm vor das Kinn.'},
    'Rücken an der Lehne, Beine.',
    'Hohlkreuz; Ellbogen nach hinten.'),
   seq_of(_SBM_KEYS),
   {'cam': [-2.3, -1.6, 1.30], 'target': [0.0, -0.10, 1.10], 'lens': 32},
   props=sbm_props(),
   soll={'A': {'griffR': {'xyz': (None, None, 120), 'tol': 2}, 'knieR': (90, 3)},
         'O': {'ellbogenR': (0, 4), 'ellbogenL': (0, 4)}})


# ---------- #3404 Schulterdrücken sitzend am Kabelzug ----------
# Hantelbank Lehne 85° (CX sit85: Schultergelenke 104 cm, Knie 90°) mittig zwischen den Türmen eines Doppelkabelzugs,
# Rollen tief (10 cm) auf Höhe der Schultergelenke. Anfang: Oberarme waagrecht seitlich, Ellbogen 90°, Unterarme
# senkrecht, Griffe 3 cm vor den Schultergelenken auf 136 cm. Drücken schräg nach innen oben, bis die Arme gestreckt
# sind (Ellbogen ~10°): Griffe 12,5 cm neben der Mitte auf 164 cm.
SCS_FWD = 0.03
_SCS_P = CX['sit85']()


def scs_ends(sd):
    sx = 1 if sd == 'L' else -1
    S = joint(_SCS_P, 'upperarm' + sd)
    l1 = CX['_blen']('upperarm' + sd)
    l2 = CX['_blen']('forearm' + sd) + 0.45 * CX['_blen']('hand' + sd)
    ex = S[0] + sx * math.sqrt(l1 * l1 - SCS_FWD ** 2)
    low = [ex, S[1] - SCS_FWD, S[2] + l2 - 1e-4]
    L = CA['_arm_len'](sd) * ACS_REACH
    dx = sx * ACS_TOP_X - S[0]
    top = [sx * ACS_TOP_X, S[1] - SCS_FWD, S[2] + math.sqrt(L * L - dx * dx - SCS_FWD ** 2)]
    return low, top


SCS_ENDS = {sd: scs_ends(sd) for sd in 'LR'}


def scs_pose(e):
    e = round(e, 4)
    p = _SCS_P
    for sd, sx in (('L', 1), ('R', -1)):
        low, top = SCS_ENDS[sd]
        t = [low[i] + (top[i] - low[i]) * e for i in range(3)]
        p = CA['arm_exact'](p, sd, t, [sx * 1.0, -0.1, -0.4])
    return p


_SCS, _SCS_KEYS = _updown(scs_pose, 24, 7, 41)
mv('ex-seated-cable-shoulder-press', _SCS,
   ('Hantelbank mit Lehne 85° (Sitz 15°) mittig zwischen den Türmen eines Doppelkabelzugs, Rollen tief (10 cm), '
    'Einhandgriffe; Rücken an der Lehne, Füße flach, Knie 90°. Oberarme waagrecht seitlich, Ellbogen 90°, Unterarme '
    'senkrecht, Griffe neben dem Kopf auf 136 cm.',
    {'O': 'Drücken: Ellbogen strecken, die Griffe steigen schräg nach innen oben auf 164 cm, 25 cm auseinander.',
     'O2': 'Oben kurz halten, Arme gestreckt.',
     'D39': 'Auf demselben Weg zurück, bis die Oberarme wieder waagrecht sind.'},
    'Rücken an der Lehne, Füße.', 'Hohlkreuz.'),
   seq_of(_SCS_KEYS), {'cam': [0.5, -3.0, 1.30], 'target': [0.0, 0.0, 1.20], 'lens': 30},
   props=G.hantelbank(85, 15, (0.0, 0.44)) + CX['cable_props'](scs_pose(0), 0.10, round(SCS_ENDS['R'][0][1], 2)),
   soll={'A': {'griffR': {'xyz': (None, None, 136), 'tol': 3}, 'knieR': (90, 3), 'ellbogenR': (90, 5)},
         'O': {'griffR': {'xyz': (None, None, 164), 'tol': 3}}})


# ---------- #3405 Kurzhanteldrücken sitzend ----------
# Wie #3368 (dop_*: Lehne 85°, Sitz 15°, zwei 20-kg-Kurzhanteln, unten 118 cm neben den Ohren), nur oben enger:
# die inneren Hantelköpfe kommen sich bis auf 5 cm nahe (Griffmitten 41 cm auseinander), Arme gestreckt.
SDP_TOP_X = 0.025 + DOP_LEN / 2


def sdp_ends(sd):
    sx = 1 if sd == 'L' else -1
    S = joint(_DOP_P, 'upperarm' + sd)
    L = CA['_arm_len'](sd) - 1e-4
    lo = DOP_ENDS[sd][0]
    dx, dy = sx * SDP_TOP_X - S[0], -0.02
    hi = [sx * SDP_TOP_X, S[1] + dy, S[2] + math.sqrt(L * L - dx * dx - dy * dy)]
    return lo, hi


SDP_ENDS = {sd: sdp_ends(sd) for sd in 'LR'}


def sdp_pose(e):
    e = round(e, 4)
    p = _DOP_P
    for sd, sx in (('L', 1), ('R', -1)):
        lo, hi = SDP_ENDS[sd]
        g = [lo[i] + (hi[i] - lo[i]) * e for i in range(3)]
        p = CA['arm_exact'](p, sd, g, [sx, -0.55, -0.5])
        p = HPR['dbb_grip'](p, sd, (1.0, 0.0, 0.0), (0.0, -1.0, 0.0))
    return p


_SDP, _SDP_KEYS = _updown(sdp_pose, 24, 7, 41)
mv('ex-seated-dumbbell-press', _SDP,
   ('Sitz auf der Hantelbank (Lehne 85°, Sitz 15°), Rücken an der Lehne, Füße flach, Knie 90°; zwei 20-kg-Kurzhanteln '
    'neben den Ohren, Griffmitten 118 cm hoch und 70 cm auseinander, Handflächen nach vorn; Unterarme senkrecht.',
    {'O': 'Drücken: Ellbogen strecken, die Hanteln steigen 118 → %d cm und wandern nach innen, bis die inneren '
          'Hantelköpfe nur noch 5 cm auseinander sind.' % round(SDP_ENDS['R'][1][2] * 100),
     'O2': 'Oben kurz halten, Arme gestreckt, Hanteln berühren sich nicht.',
     'D39': 'Absenken auf derselben Bahn zurück.'},
    'Rücken an der Lehne.', 'Hanteln schlagen zusammen.'),
   seq_of(_SDP_KEYS), {'cam': [-1.4, -2.42, 1.30], 'target': [0.0, -0.10, 1.15], 'lens': 32},
   props=dop_props(),
   soll={'A': {'griffR': {'xyz': (None, None, 118), 'tol': 3}, 'knieR': (90, 3)},
         'O': {'ellbogenR': (2, 3), 'ellbogenL': (2, 3)}})


# ---------- #3406 Seesaw Press (seitliches Drücken im Wechsel) ----------
# Stand wie #3380 (st_body, hüftbreit, Knie 4°), zwei 10-kg-Kurzhanteln vor den Schultern, Hantelachsen von vorn nach
# hinten, Handflächen zueinander (zum Gesicht). Gegengleich: ein Arm drückt bis zum gestreckten Arm über der Schulter
# und dreht die Handfläche nach vorn, der andere senkt sich zur Schulter; der Rumpf neigt sich dabei um das Becken
# 15° zur Seite des unteren Arms. 0 Mitte, 1,0 s links oben, 2,0 s rechts oben, 3,0 s links oben, 4,0 s zurück.
SSP_LEAN = 15.0
SSP_LEN, SSP_HEAD, SSP_RHEAD = 0.30, 0.09, 0.06
SSP_LOW_Z, SSP_LOW_DY, SSP_LOW_DX = 1.45, 0.11, 0.03     # Griff vor der Schulter, etwas innen
SSP_TOP_DIR = (0.10, -0.03, 1.0)                          # gestreckter Arm, oben leicht nach innen
SSP_TORSO = ['spine', 'chest', 'upperchest', 'neck', 'head']
_SSP_B0 = OL['st_body'](AKP_KNEE, 0.0, AKP_X, AKP_OUT)


def ssp_body(lean):
    from ablauf_lib import turn
    return turn(_SSP_B0, SSP_TORSO, lean, 'y')


def ssp_pose(eL, eR):
    eL, eR = round(eL, 4), round(eR, 4)
    p = ssp_body(-SSP_LEAN * (eL - eR))          # negativ = nach rechts (Gegenseite von kms_body)
    for sd, sx, e in (('L', 1, eL), ('R', -1, eR)):
        S = joint(p, 'upperarm' + sd)
        S0 = joint(_SSP_B0, 'upperarm' + sd)
        L = CA['_arm_len'](sd) - 1e-4
        lo = [-sx * SSP_LOW_DX, -SSP_LOW_DY, SSP_LOW_Z - S0[2]]
        d = [sx * SSP_TOP_DIR[0], SSP_TOP_DIR[1], SSP_TOP_DIR[2]]
        n = math.sqrt(sum(c * c for c in d))
        hi = [L * c / n for c in d]
        g = [S[i] + lo[i] + (hi[i] - lo[i]) * e for i in range(3)]
        p = CA['arm_exact'](p, sd, g, [sx * 0.6, -1.0, -0.8])
        f = min(1.0, e / 0.7)
        want = (f, 1.0 - f, 0.0)
        palm = (-sx * (1.0 - f), -f, 0.0)
        p = HPR['dbb_grip'](p, sd, want, palm)
    return p


def ssp_keys():
    pts = [(0, 0.0, 0.0), (24, 1.0, 0.0), (48, 0.0, 1.0), (72, 1.0, 0.0), (96, 0.0, 0.0)]
    names = ['A', 'L', 'R', 'L2', 'E']
    keys = []
    for k in range(4):
        (f0, a0, b0), (f1, a1, b1) = pts[k], pts[k + 1]
        for j in range(0, f1 - f0, 3):
            w = 0.5 - 0.5 * math.cos(math.pi * j / (f1 - f0))
            nm = names[k] if j == 0 else 'S%d' % (f0 + j)
            keys.append((f0 + j, nm, ssp_pose(a0 + (a1 - a0) * w, b0 + (b1 - b0) * w)))
    return timed(keys, 96)


def ssp_props():
    out = []
    for sd in 'LR':
        out += CA['db_in_hand'](sd, total=SSP_LEN, head=SSP_HEAD, r_head=SSP_RHEAD)
    return out


_SSP, _SSP_KEYS = ssp_keys()
mv('ex-see-saw-press-alternating-side-press', _SSP,
   ('Stand hüftbreit (Sprunggelenke 30 cm auseinander, Fußspitzen 15° außen), Knie 4°; zwei 10-kg-Kurzhanteln vor '
    'den Schultern, Griffmitten 145 cm hoch, 11 cm vor den Schultergelenken, Hantelachsen von vorn nach hinten, '
    'Handflächen zum Gesicht; Ellbogen vorn unten.',
    {'L': 'Links hoch: der linke Arm drückt bis zum gestreckten Arm über der Schulter und dreht die Handfläche nach '
          'vorn; der Rumpf neigt sich 15° nach rechts.',
     'R': 'Wechsel: links ab zur Schulter, rechts hoch; die Neigung pendelt 15° nach links.',
     'L2': 'Wieder gegengleich: links hoch, rechts ab, Neigung nach rechts.',
     'S84': 'Links zurück zur Schulter, Rumpf aufrecht.'},
    'Becken, Beine.',
    'Beide Arme gleichzeitig oben; Becken schiebt zur Seite.'),
   seq_of(_SSP_KEYS),
   {'cam': [0.0, -3.6, 1.50], 'target': [0.0, 0.0, 1.30], 'lens': 32},
   props=ssp_props(),
   soll={'A': {'griffR': {'xyz': (None, None, 145), 'tol': 3}, 'griffL': {'xyz': (None, None, 145), 'tol': 3}},
         'L': {'ellbogenL': (0, 5)}, 'R': {'ellbogenR': (0, 5)}})


# ---------- #3407 Schultermaschine ----------
# Gleiche Maschine und Bahn wie #3392 (G.brustpresse, Lager hinter dem Kopf): Sitz 40 cm, Lehne 80°, Obergriff an den
# waagerechten Griffen 117 cm, 60 cm auseinander; drücken bis die Arme fast gestreckt sind (Ellbogen 10°).
_SPM, _SPM_KEYS = _updown(mop_pose, 24, 7, 41)
mv('ex-shoulder-press-on-machine', _SPM,
   ('Schultermaschine (Stapel): Sitz 40 cm, Füße flach, Rücken an der Lehne (80°); Obergriff an den waagerechten '
    'Griffen auf Schulterhöhe (117 cm), 60 cm auseinander, 6 cm vor den Schultergelenken.',
    {'O': 'Drücken: Griffe fast senkrecht nach oben bis %d cm, Arme fast gestreckt (Ellbogen 10°).'
          % round(MOP_Z1 * 100),
     'O2': 'Oben kurz halten.',
     'D39': 'Kontrolliert zurück bis 117 cm.'},
    'Rücken an der Lehne.',
    'Hohlkreuz.'),
   seq_of(_SPM_KEYS),
   {'cam': [-1.45, -2.4, 1.30], 'target': [0.0, 0.05, 1.10], 'lens': 32},
   props=G.brustpresse(0.0, HPR['CPM_SEAT'], HPR['cpm_back'](), 10.0,
                       {'L': mop_bearing(1), 'R': mop_bearing(-1)}),
   soll={'A': {'griffR': {'xyz': (None, None, 117), 'tol': 2}},
         'O': {'ellbogenR': (10, 3), 'ellbogenL': (10, 3)}})


# ---------- #3408 Frontdrücken an der Multipresse ----------
# Hantelbank Lehne 85°, Sitz 15° (CX sit85: Schultergelenke 104 cm, Knie 90°) in der Multipresse; Obergriff 50 cm. Die
# Führung hält die Stange senkrecht vor dem Gesicht (so weit vor den Schultergelenken, dass sie den zurückgeneigten
# Helm frei passiert). Oben 10° vor der Streckung, unten 120 cm vor der vorderen Schulter. Der Kopf neigt sich unten
# zurück und kommt nach vorn, sobald die Stange über dem Helm ist.
SMP_GX = 0.25
SMP_DY = -0.15
SMP_LOW = 1.20
SMP_HEAD = 20.0
SMP_BEND = 10.0
_SMP_P = CX['sit85']()
_SMP_S = [joint(_SMP_P, 'upperarm' + sd) for sd in 'LR']
SMP_Y = round((_SMP_S[0][1] + _SMP_S[1][1]) / 2 + SMP_DY, 4)


def _smp_reach(x0, sd):
    sx, S = (1, _SMP_S[0]) if sd == 'L' else (-1, _SMP_S[1])
    l1 = CX['_blen']('upperarm' + sd)
    l2 = CA['_arm_len'](sd) - l1
    L = math.sqrt(l1 * l1 + l2 * l2 + 2 * l1 * l2 * math.cos(math.radians(SMP_BEND)))
    dx = x0 + sx * SMP_GX - S[0]
    return S[2] + math.sqrt(L * L - dx * dx - (SMP_Y - S[1]) ** 2)


def _smp_top():
    lo, hi = -0.05, 0.05
    for _ in range(40):
        m = (lo + hi) / 2
        lo, hi = (m, hi) if _smp_reach(m, 'L') > _smp_reach(m, 'R') else (lo, m)
    m = (lo + hi) / 2
    return m, min(_smp_reach(m, 'L'), _smp_reach(m, 'R'))


SMP_X0, SMP_TOP = _smp_top()


def smp_pose(e):
    """e = 0 oben (Ellbogen 10°) … 1 unten (120 cm vor der Schulter)."""
    e = round(e, 4)
    z = SMP_TOP + (SMP_LOW - SMP_TOP) * e
    x0 = SMP_X0 * (1 - e)
    t = min(1.0, max(0.0, (1.40 - z) / 0.12))
    a = math.radians(SMP_HEAD * (3 * t * t - 2 * t ** 3))
    p = dict(_SMP_P, head=dir_to('head', [0.0, math.sin(a), math.cos(a)]))
    for sd, sx in (('L', 1), ('R', -1)):
        p = CA['arm_exact'](p, sd, [x0 + sx * SMP_GX, SMP_Y, z], [sx * 1.0, -0.45, -0.5])
    return dict(p, BBx=x0, BBy=SMP_Y, BBz=z)


def smp_props():
    return (G.multipresse(SMP_Y, 'BB', scheiben=1) + G.hantelbank(85, 15, (0.0, 0.44)))


_SMP, _SMP_KEYS = _updown(smp_pose, 34, 5, 24)
_SMP['P'] = smp_pose(0.0)
_SMP_KEYS = _SMP_KEYS + [('P', 9)]
mv('ex-shoulder-press-on-multi-press', _SMP,
   ('Hantelbank Lehne 85°, Sitz 15° in der Multipresse, Rücken an der Lehne, Füße flach, Knie 90°; Obergriff 50 cm, '
    'Stange aus den Haken gedreht senkrecht vor dem Gesicht, oben %d cm, Ellbogen 10° gebeugt.' % round(SMP_TOP * 100),
    {'U7': 'Senken: Stange senkrecht in der Führung vor dem Gesicht nach unten, Kopf leicht zurück.',
     'O': 'Unten: Stange auf 120 cm vor der vorderen Schulter, Ellbogen unter der Stange.',
     'O2': 'Unten kurz.',
     'D44': 'Drücken: senkrecht nach oben, bis die Ellbogen nur noch 10° gebeugt sind; Kopf wieder gerade.',
     'P': 'Oben kurz halten, nicht durchstrecken.'},
    'Rücken an der Lehne.',
    'Durchstrecken; Hohlkreuz.'),
   seq_of(_SMP_KEYS),
   {'cam': [-2.4, -1.6, 1.40], 'target': [0.0, 0.0, 1.20], 'lens': 30},
   props=smp_props(),
   soll={'A': {'ellbogenR': (10, 3), 'knieR': (90, 3)},
         'O': {'griffR': {'xyz': (None, None, 120), 'tol': 2}}})


# ---------- #3409 Schulterdrücken mit Widerstandsband ----------
# Stand wie #3380 (st_body, Sprunggelenke 30 cm, Knie 4°), langes Loop-Band (schwarz, mittel, flach 104 cm) mittig
# unter beiden Fußballen, die Schlaufenenden in den Fäusten. Fäuste vor den Schultern, Handflächen nach vorn,
# Unterarme senkrecht, Oberarme 50° unter der Waagerechten nach außen vorn (Fäuste dann 154 cm hoch); drücken bis zum
# gestreckten Arm über der Schulter (Fäuste leicht innen), das Band dehnt sich gerade zwischen Fuß und Faust.
SBP_UPPER = 50.0                                         # Oberarm unten: Grad unter der Waagerechten
SBP_OUT, SBP_FWD = 0.8, 0.6                              # Richtung des Oberarms in der Waagerechten
SBP_TOP_DIR = (-0.06, -0.03, 1.0)                        # gestreckter Arm, oben leicht innen und vor
SBP_BAND = '#16181D'
_SBP_B0 = OL['st_body'](AKP_KNEE, 0.0, AKP_X, AKP_OUT)


def sbp_low():
    """Faust relativ zum Schultergelenk: Oberarm SBP_UPPER° nach unten außen vorn, Unterarm senkrecht darüber."""
    from lib import fk
    f = fk(_SBP_B0, ROOT0)
    out = {}
    for sd, sx in (('L', 1), ('R', -1)):
        S = joint(_SBP_B0, 'upperarm' + sd)
        E = f['forearm' + sd][0]
        h0, h1 = f['hand' + sd]
        g = [h0[i] + 0.45 * (h1[i] - h0[i]) for i in range(3)]
        lu, lf = math.dist(S, E), math.dist(E, g)
        a = math.radians(SBP_UPPER)
        hd = lu * math.cos(a)
        out[sd] = [round(sx * hd * SBP_OUT, 4), round(-hd * SBP_FWD, 4), round(lf - lu * math.sin(a), 4)]
    return out


SBP_LOW = sbp_low()


def sbp_pose(e):
    e = round(e, 4)
    p = dict(_SBP_B0)
    for sd, sx in (('L', 1), ('R', -1)):
        S = joint(p, 'upperarm' + sd)
        L = CA['_arm_len'](sd) - 1e-4
        lo = SBP_LOW[sd]
        d = [sx * SBP_TOP_DIR[0], SBP_TOP_DIR[1], SBP_TOP_DIR[2]]
        n = math.sqrt(sum(c * c for c in d))
        hi = [L * c / n for c in d]
        g = [S[i] + lo[i] + (hi[i] - lo[i]) * e for i in range(3)]
        p = CA['arm_exact'](p, sd, g, [sx * SBP_OUT, -SBP_FWD, -0.5])
        p = HPR['dbb_grip'](p, sd, (1.0, 0.0, 0.0), (0.0, -1.0, 0.0))
    return p


def sbp_feet():
    from lib import fk
    f = fk(_SBP_B0, ROOT0)
    out = {}
    for sd in 'LR':
        a, b = f['foot' + sd]
        out[sd] = [round(a[0] + 0.6 * (b[0] - a[0]), 4), round(a[1] + 0.6 * (b[1] - a[1]), 4), 0.004]
    return out


def sbp_props():
    ft = sbp_feet()
    out = [G.rohr(ft['L'], ft['R'], 0.011, SBP_BAND)]
    for sd in 'LR':
        out.append(G.rohr(ft[sd], 'hand' + sd, 0.011, SBP_BAND))
    return out


_SBP, _SBP_KEYS = _updown(sbp_pose, 24, 7, 41)
mv('ex-shoulder-press-with-bands', _SBP,
   ('Stand hüftbreit (Sprunggelenke 30 cm auseinander, Fußspitzen 15° außen), Knie 4°; langes Loop-Band (schwarz) '
    'mittig unter beiden Fußballen, die Enden in den Fäusten; Fäuste vor den Schultern auf %d cm, Handflächen nach '
    'vorn, Unterarme senkrecht, Ellbogen außen vorn unter den Fäusten.' % round((SBP_LOW['R'][2] + 1.445) * 100),
    {'O': 'Drücken: Fäuste nach oben bis zum gestreckten Arm über der Schulter (205 cm), leicht nach innen; das Band '
          'dehnt sich gerade zwischen Fuß und Faust.',
     'O2': 'Oben kurz halten.',
     'D39': 'Kontrolliert zurück vor die Schultern, das Band bleibt leicht gespannt.'},
    'Füße auf dem Band, Becken, Rumpf aufrecht.',
    'Band rutscht unter den Füßen weg; Hohlkreuz.'),
   seq_of(_SBP_KEYS),
   {'cam': [0.0, -3.6, 1.50], 'target': [0.0, 0.0, 1.20], 'lens': 32},
   props=sbp_props(),
   soll={'A': {'griffR': {'xyz': (None, None, 154), 'tol': 3}, 'griffL': {'xyz': (None, None, 154), 'tol': 3}},
         'O': {'ellbogenR': (0, 5), 'ellbogenL': (0, 5)}})


# ---------- #3410 Einarmiger Linear Jammer ----------
# Breiter Stand (Fersen 60 cm quer, Füße parallel) mit Blick zur Landmine, Knie 10°, Oberkörper 5° vor. Die rechte Hand
# hält das Stangenende (Hülse hinter einer 10-kg-Scheibe) vor der rechten Schulter auf 140 cm, Ellbogen unten am Rumpf.
# Drücken: die Hand läuft auf der Kugel um den Drehpunkt nach vorn oben, bis der Arm gestreckt ist (Hand 177 cm, 41 cm
# vor dem Anfang, Arm 37° über der Waagerechten). Der Drehpunkt liegt 1,7 m vor der Figur, so dass Anfang und Ende auf
# derselben Kugel liegen (Griff 2,10 m vom Drehpunkt auf der Hülse, Stangenende 2,20 m); bei 180 cm läge der Griff
# jenseits des Stangenendes. Der Rumpf bleibt ruhig.
import copy  # noqa: E402
SJL_FEET = {'L': (0.30, 0.0), 'R': (-0.30, 0.0)}
SJL_LEAN, SJL_KNEE = 5.0, 10.0
SJL_Z = (1.40, 1.77)
SJL_FRONT = 0.08
SJL_REACH = 0.996


def sjl_body():
    return CX['stand'](SJL_LEAN, SJL_FEET, SJL_KNEE)


def sjl_ends():
    p = sjl_body()
    S = joint(p, 'upperarmR')
    x = S[0] + 0.01
    st = [x, S[1] - SJL_FRONT, SJL_Z[0]]
    L = CA['_arm_len']('R') * SJL_REACH
    dx = x - S[0]
    L = math.sqrt(L * L - dx * dx)
    en = [x, S[1] - math.sqrt(L * L - (SJL_Z[1] - S[2]) ** 2), SJL_Z[1]]
    return st, en


def sjl_pivot():
    st, en = sjl_ends()
    a, b = st[2] - 0.05, en[2] - 0.05
    yp = (b * b - a * a + en[1] ** 2 - st[1] ** 2) / (2 * (en[1] - st[1]))
    return [st[0], yp, 0.05], math.sqrt((yp - st[1]) ** 2 + a * a)


SJL_P, SJL_RR = sjl_pivot()
_SJL_BODY = sjl_body()
_SJL_ENDS = sjl_ends()


def sjl_pose(e):
    e = round(e, 4)
    st, en = _SJL_ENDS
    P = SJL_P
    a0 = math.atan2(st[2] - P[2], P[1] - st[1])
    a1 = math.atan2(en[2] - P[2], P[1] - en[1])
    a = a0 + (a1 - a0) * e
    g = [st[0], P[1] - SJL_RR * math.cos(a), P[2] + SJL_RR * math.sin(a)]
    pole = [-0.4, 0.3 - 0.2 * e, -1.0]
    p = CA['arm_exact'](copy.deepcopy(_SJL_BODY), 'R', g, pole)
    return HP['lm_points'](p, g, P, LMP_PLATE)


_SJL, _SJL_KEYS = _updown(sjl_pose, 19, 0, 39)
mv('ex-single-arm-linear-jammer', _SJL,
   ('Landmine 1,7 m vor der Figur, Langhantel mit 10-kg-Scheibe; breiter Stand mit Blick zur Landmine, Fersen 60 cm, Knie '
    '10°, Oberkörper 5° vor; rechte Hand hält das Stangenende vor der rechten Schulter (140 cm), Ellbogen unten am '
    'Rumpf; linker Arm hängt.',
    {'O': 'Drücken: Ellbogen strecken, Stangenende im Bogen um die Landmine nach vorn oben auf 177 cm, 41 cm vor.',
     'D35': 'Im selben Bogen zurück an die Schulter.'},
    'Rumpf, Becken, Füße.',
    'Rumpf dreht.'),
   seq_of(_SJL_KEYS),
   {'cam': [-3.4, -0.6, 1.40], 'target': [0.0, -0.70, 0.95], 'lens': 30},
   props=G.landmine(tuple(SJL_P), scheibe=LMP_PLATE),
   soll={'A': {'griffR': {'xyz': (None, None, 140), 'tol': 3}},
         'O': {'griffR': {'xyz': (None, None, 177), 'tol': 3}, 'ellbogenR': (5, 6)}})


# ---------- #3411 Schulterdrücken an der Multipresse ----------
# Hantelbank Lehne 80°, Sitz 15° (bsp_body, Knie 90°) in der Multipresse; Obergriff 60 cm. Die Stange läuft senkrecht
# in der Führung 15 cm vor den Schultergelenken (knapp vor dem Visier); oben Arme gestreckt (Ellbogen 2°), unten
# 122 cm vor dem Kinn. Der Kopf neigt sich unten zurück, damit die Stange frei am Helm vorbeigeht (wie #3408).
SMO_GX = 0.30
SMO_DY = -0.15
SMO_LOW = 1.22
SMO_HEAD = 20.0
SMO_BEND = 0.0
_SMO_P = bsp_body()
_SMO_S = [joint(_SMO_P, 'upperarm' + sd) for sd in 'LR']
SMO_Y = round((_SMO_S[0][1] + _SMO_S[1][1]) / 2 + SMO_DY, 4)


def _smo_reach(x0, sd):
    sx, S = (1, _SMO_S[0]) if sd == 'L' else (-1, _SMO_S[1])
    l1 = CX['_blen']('upperarm' + sd)
    l2 = CA['_arm_len'](sd) - l1
    L = math.sqrt(l1 * l1 + l2 * l2 + 2 * l1 * l2 * math.cos(math.radians(SMO_BEND)))
    dx = x0 + sx * SMO_GX - S[0]
    return S[2] + math.sqrt(L * L - dx * dx - (SMO_Y - S[1]) ** 2)


def _smo_top():
    lo, hi = -0.05, 0.05
    for _ in range(40):
        m = (lo + hi) / 2
        lo, hi = (m, hi) if _smo_reach(m, 'L') > _smo_reach(m, 'R') else (lo, m)
    m = (lo + hi) / 2
    return m, min(_smo_reach(m, 'L'), _smo_reach(m, 'R')) - 0.0005


SMO_X0, SMO_TOP = _smo_top()


def smo_pose(e):
    """e = 0 oben (Arme gestreckt) … 1 unten (122 cm vor dem Kinn)."""
    e = round(e, 4)
    z = SMO_TOP + (SMO_LOW - SMO_TOP) * e
    x0 = SMO_X0 * (1 - e)
    t = min(1.0, max(0.0, (1.40 - z) / 0.12))
    a = math.radians(SMO_HEAD * (3 * t * t - 2 * t ** 3))
    p = dict(_SMO_P, head=dir_to('head', [0.0, math.sin(a), math.cos(a)]))
    for sd, sx in (('L', 1), ('R', -1)):
        p = CA['arm_exact'](p, sd, [x0 + sx * SMO_GX, SMO_Y, z], [sx * 1.0, -0.45, -0.5])
    return dict(p, BBx=x0, BBy=SMO_Y, BBz=z)


_SMO, _SMO_KEYS = _updown(smo_pose, 34, 5, 29)
_SMO['P'] = smo_pose(0.0)
_SMO_KEYS = _SMO_KEYS + [('P', 10)]
mv('ex-smith-machine-overhead-shoulder-press', _SMO,
   ('Hantelbank Lehne 80°, Sitz 15° in der Multipresse, Rücken an der Lehne, Füße flach, Knie 90°; Obergriff 60 cm, '
    'Stange senkrecht in der Führung knapp vor dem Gesicht, oben %d cm mit gestreckten Armen.' % round(SMO_TOP * 100),
    {'U7': 'Senken: Stange senkrecht in der Führung vor dem Gesicht nach unten, Kopf leicht zurück.',
     'O': 'Unten: Stange auf 122 cm vor dem Kinn, Ellbogen unter der Stange.',
     'O2': 'Unten kurz.',
     'D45': 'Drücken: senkrecht nach oben bis zu gestreckten Armen; Kopf wieder gerade.',
     'P': 'Oben kurz halten.'},
    'Rücken an der Lehne.',
    'Stange stößt ans Kinn; Hohlkreuz.'),
   seq_of(_SMO_KEYS),
   {'cam': [-2.4, -1.6, 1.40], 'target': [0.0, 0.0, 1.20], 'lens': 30},
   props=(G.multipresse(SMO_Y, 'BB', scheiben=1) + G.hantelbank(80, 15, (0.0, 0.44))),
   soll={'A': {'ellbogenR': (4, 3), 'ellbogenL': (4, 3), 'knieR': (90, 3)},
         'O': {'griffR': {'xyz': (None, None, 122), 'tol': 2}}})


# ---------- #3412 Kurzhanteldrücken stehend im Wechsel ----------
# Stand wie #3406 (st_body, hüftbreit, Knie 4°, Rumpf aufrecht), zwei 10-kg-Kurzhanteln an den Schultern, Griffe 148 cm,
# Hantelachsen quer, Handflächen nach vorn, Unterarme senkrecht, Ellbogen seitlich unter Schulterhöhe. Erst drückt
# rechts bis zum gestreckten Arm über der Schulter und senkt zurück, dann links; die ruhende Hantel bleibt an der
# Schulter. 0–1,0 s rechts hoch, 1,0–2,0 s zurück, 2,0–3,0 s links hoch, 3,0–4,0 s zurück.
SAD_LOW_Z, SAD_LOW_DX, SAD_LOW_DY = 1.48, 0.20, -0.02    # Griff neben dem Kopf, 20 cm außerhalb der Schulter
SAD_TOP_DIR = (0.04, -0.03, 1.0)                          # gestreckter Arm, fast senkrecht über der Schulter


def sad_pose(eL, eR):
    eL, eR = round(eL, 4), round(eR, 4)
    p = _SSP_B0
    for sd, sx, e in (('L', 1, eL), ('R', -1, eR)):
        S = joint(_SSP_B0, 'upperarm' + sd)
        L = CA['_arm_len'](sd) - 1e-4
        lo = [S[0] + sx * SAD_LOW_DX, S[1] + SAD_LOW_DY, SAD_LOW_Z]
        d = [sx * SAD_TOP_DIR[0], SAD_TOP_DIR[1], SAD_TOP_DIR[2]]
        n = math.sqrt(sum(c * c for c in d))
        hi = [S[i] + L * d[i] / n for i in range(3)]
        w = (e ** 2.5, e, e)                                # erst senkrecht hoch, oben nach innen über die Schulter
        g = [lo[i] + (hi[i] - lo[i]) * w[i] for i in range(3)]
        p = CA['arm_exact'](p, sd, g, [sx * 1.0, 0.1, -0.5])
        p = sad_grip(p, sd)
    return p


def sad_grip(p, sd):
    """Unterarm drehen, bis die Hantelachse waagerecht quer liegt (stark gewichtet) und die Handfläche nach vorn zeigt."""
    S, W = joint(p, 'forearm' + sd), joint(p, 'hand' + sd)
    fd = [W[i] - S[i] for i in range(3)]
    sx = 1 if sd == 'L' else -1

    def score(deg):
        q = CA['twist_arms'](p, deg, sd)
        a = HPR['dbb_axis'](q, sd)
        n = [fd[1] * a[2] - fd[2] * a[1], fd[2] * a[0] - fd[0] * a[2], fd[0] * a[1] - fd[1] * a[0]]
        m = math.sqrt(sum(c * c for c in n)) or 1.0
        return 4.0 * (1 - abs(a[0])) + 0.5 * sx * n[1] / m
    best = min((score(d), d) for d in range(-180, 180, 4))[1]
    best = min((score(best + d / 4), best + d / 4) for d in range(-8, 9))[1]
    return CA['twist_arms'](p, best, sd)


def sad_keys():
    pts = [(0, 0.0, 0.0), (24, 0.0, 1.0), (48, 0.0, 0.0), (72, 1.0, 0.0), (96, 0.0, 0.0)]
    names = ['A', 'R', 'M', 'L', 'E']
    keys = []
    for k in range(4):
        (f0, a0, b0), (f1, a1, b1) = pts[k], pts[k + 1]
        for j in range(0, f1 - f0, 3):
            w = 0.5 - 0.5 * math.cos(math.pi * j / (f1 - f0))
            nm = names[k] if j == 0 else 'S%d' % (f0 + j)
            keys.append((f0 + j, nm, sad_pose(a0 + (a1 - a0) * w, b0 + (b1 - b0) * w)))
    return timed(keys, 96)


_SAD, _SAD_KEYS = sad_keys()
mv('ex-standing-alternating-dumbbell-press', _SAD,
   ('Stand hüftbreit (Sprunggelenke 30 cm auseinander, Fußspitzen 15° außen), Knie 4°; zwei 10-kg-Kurzhanteln an den '
    'Schultern, Griffmitten 148 cm hoch, 20 cm außerhalb der Schultergelenke, Hantelachsen quer, Handflächen nach '
    'vorn, Unterarme senkrecht, Ellbogen außen.',
    {'R': 'Rechts drücken: der rechte Arm streckt sich, die Hantel steigt 148 → 205 cm und rückt über die Schulter; '
          'die linke Hantel bleibt an der Schulter.',
     'M': 'Rechts zurück zur Schulter.',
     'L': 'Links drücken: dieselbe Bahn mit dem linken Arm, die rechte Hantel ruht an der Schulter.',
     'S84': 'Links zurück zur Schulter.'},
    'Ruhende Hantel, Rumpf, Becken, Beine.',
    'Seitneigen; beide Arme gleichzeitig oben.'),
   seq_of(_SAD_KEYS),
   {'cam': [0.0, -3.6, 1.50], 'target': [0.0, 0.0, 1.30], 'lens': 32},
   props=ssp_props(),
   soll={'A': {'griffR': {'xyz': (None, None, 148), 'tol': 3}, 'griffL': {'xyz': (None, None, 148), 'tol': 3}},
         'R': {'ellbogenR': (0, 5), 'griffR': {'xyz': (None, None, 205), 'tol': 3}},
         'L': {'ellbogenL': (0, 5)}})


# ---------- #3413 Nackendrücken stehend mit Langhantel ----------
# Wie #3401 (ppn_*), aber ohne Dip und Beinschwung: Langhantel 30 kg hinten auf dem oberen Trapez (147 cm), Obergriff
# 80 cm, Füße hüftbreit, Knie 4°, Rumpf aufrecht; der Kopf neigt sich etwas vor, die Arme drücken die Stange auf dem
# Bogen hinter dem Helm vorbei bis zu gestreckten Armen über dem Hinterkopf; langsam zurück auf den Nacken.
SBN_GX = 0.40
SBN_RACK = OL['lb_back'](ppn_body(), SBN_GX)
SBN_TOP = OL['lb_over'](ppn_body(head=0.0), bar_y=PPN_TOP_Y, gx=SBN_GX)


def sbn_bar(u):
    """Stange u = 0 auf dem Nacken … 1 oben, Bogen hinter dem Helm vorbei (Stützpunkte wie #3401)."""
    p0, (c1, c2) = (SBN_RACK['BBy'], SBN_RACK['BBz']), PPN_CTRL
    p3 = (SBN_TOP['BBy'], SBN_TOP['BBz'])
    v = 1 - u
    return [v ** 3 * p0[i] + 3 * u * v * v * c1[i] + 3 * u * u * v * c2[i] + u ** 3 * p3[i] for i in range(2)]


def sbn_pose(u):
    u = round(u, 4)
    if u <= 0.0:
        return SBN_RACK
    if u >= 1.0:
        return SBN_TOP
    y, z = sbn_bar(u)
    return OL['lb_bar'](ppn_body(head=ppn_head(u)), [SBN_RACK['BBx'], y, z], SBN_GX, 'out')


def sbn_poses():
    keys = [(0, 'A', SBN_RACK)]
    for f in range(3, 24, 3):                                    # Drücken 1,0 s
        keys.append((f, 'U%d' % f, sbn_pose(ppn_s(f / 24, 0.0, 1.0))))
    keys += [(24, 'O', SBN_TOP), (31, 'O2', SBN_TOP)]
    for f in range(36, 72, 5):                                   # Absenken 1,7 s
        keys.append((f, 'D%d' % f, sbn_pose(1 - ppn_s((f - 31) / 41, 0.0, 1.0))))
    keys.append((72, 'P', SBN_RACK))
    return timed(keys, 72)


_SBN, _SBN_KEYS = sbn_poses()
mv('ex-standing-barbell-press-behind-neck', _SBN,
   ('Stand, Füße hüftbreit (Sprunggelenke 25 cm auseinander, Fußspitzen 10° außen), Knie 4°; leichte Langhantel 30 kg '
    'hinten auf dem oberen Trapez (147 cm) über dem Mittelfuß, Obergriff 80 cm, Ellbogen unten hinten; Rumpf aufrecht, '
    'Kopf leicht vor.',
    {'U12': 'Drücken ohne Schwung aus den Beinen: der Kopf neigt sich etwas vor, die Stange steigt auf einem Bogen '
            'hinter dem Helm vorbei.',
     'O': 'Arme gestreckt, Stange über dem Hinterkopf (%d cm).' % round(SBN_TOP['BBz'] * 100),
     'D41': 'Langsam hinter dem Kopf zurück auf den Nacken.'},
    'Beine, Rumpf.',
    'Stange schlägt in den Nacken; Schwung aus den Knien.'),
   seq_of(_SBN_KEYS),
   {'cam': [-1.25, 2.20, 1.50], 'target': [0.0, -0.05, 1.30], 'lens': 32},
   props=G.langhantel('BB', scheibe=(0.155, 0.03, '#24272F')),
   soll={'A': {'griffR': {'xyz': (None, None, 147), 'tol': 2}, 'knieR': (4, 3)},
         'O': {'ellbogenR': (0, 5), 'ellbogenL': (0, 7), 'knieR': (4, 3)}})


# ---------- #3414 Bradford Press stehend ----------
# Stand wie #3393 (Fersen 30 cm, Knie 3°), Langhantel 40 kg im Obergriff 60 cm. Die Stange läuft in einem flachen Bogen
# um den Helm (Halbmesser 17 cm): vorn von den Schultern (147 cm) knapp vor dem Gesicht hoch, der Kopf weicht dabei
# zurück; über dem Kopf (195 cm) Arme nicht ganz gestreckt; hinten hinab auf den Nacken (oberes Trapez), der Kopf neigt
# sich dabei etwas vor. Rumpf und Beine bleiben ruhig.
SBF_GX = 0.30
SBF_C = (0.0, 1.66)                              # Bezugspunkt der Bahn (Helm-Mitte bei geradem Kopf, y, z)
SBF_TOP_Z = 1.95


def sbf_body(head=0.0):
    return OL['lb_body'](3.0, 0.0, 0.0, x=0.15, head=head)


def _sbf_ends():
    p = sbf_body()
    S = [joint(p, 'upperarm' + sd) for sd in 'LR']
    m = [(S[0][i] + S[1][i]) / 2 for i in range(3)]
    return (OHP2_Y, OHP2_Z0), (m[1] + 0.05, m[2] + 0.04)          # vorn wie #3393, hinten wie lb_back


SBF_FRONT, SBF_BACK = _sbf_ends()


def _sbf_polar(pt):
    dy, dz = pt[0] - SBF_C[0], pt[1] - SBF_C[1]
    return math.degrees(math.atan2(dz, dy)) % 360.0, math.hypot(dy, dz)


SBF_A = (_sbf_polar(SBF_FRONT), (180.0, 0.215), (90.0, SBF_TOP_Z - SBF_C[1]), (0.0, 0.215),
         (_sbf_polar(SBF_BACK)[0] - 360.0, _sbf_polar(SBF_BACK)[1]))


def sbf_bar(u):
    """u = 0 vorn auf den Schultern … 2 oben … 4 hinten auf dem Nacken; Winkel und Abstand stückweise weich."""
    k = min(3, int(u))
    t = 0.5 - 0.5 * math.cos(math.pi * (u - k))
    (a0, r0), (a1, r1) = SBF_A[k], SBF_A[k + 1]
    a, r = math.radians(a0 + (a1 - a0) * t), r0 + (r1 - r0) * t
    return [0.0, SBF_C[0] + r * math.cos(a), SBF_C[1] + r * math.sin(a)]


def sbf_head(u):
    """Vorn: Kopf 22° zurück, solange die Stange vor dem Gesicht ist; hinten 15° vor."""
    return -22.0 * (_ohp2_s(u, 0.0, 0.6) - _ohp2_s(u, 1.2, 1.9)) + 15.0 * (_ohp2_s(u, 2.1, 2.8) - _ohp2_s(u, 3.6, 4.0))


def sbf_pose(u):
    u = round(u, 4)
    w = min(1.0, u / 2.0)
    v = max(0.0, (u - 2.0) / 2.0)

    def pole(sx):
        a, b, c = [sx * 0.25, -1.0, -0.4], [sx * 1.0, 0.05, -0.6], [sx * 0.5, 0.6, -1.0]
        return [a[i] + (b[i] - a[i]) * w + (c[i] - b[i]) * v for i in range(3)]
    return OL['lb_set'](sbf_body(sbf_head(u)), sbf_bar(u), SBF_GX, pole=pole)


def _sbf_keys():
    """Vorn → oben (0,7 s) → hinten (0,7 s) → oben (1,0 s) → vorn (1,6 s); 96 Bilder."""
    segs = [(0, 17, 0.0, 2.0, 'U'), (17, 34, 2.0, 4.0, 'H'), (34, 58, 4.0, 2.0, 'R'), (58, 96, 2.0, 0.0, 'V')]
    keys = [(0, 'A', sbf_pose(0.0))]
    for f0, f1, u0, u1, nm in segs:
        n = f1 - f0
        for i in range(1, n + 1):
            f = f0 + i
            if f == 96:
                break
            t = 0.5 - 0.5 * math.cos(math.pi * i / n)
            name = {17: 'O', 34: 'B', 58: 'O2'}.get(f, '%s%d' % (nm, f))
            keys.append((f, name, sbf_pose(u0 + (u1 - u0) * t)))
    return timed(keys, 96)


_SBF, _SBF_KEYS = _sbf_keys()
mv('ex-standing-bradford-press', _SBF,
   ('Stand, Fersen 30 cm, Knie fast gestreckt, Rumpf aufrecht; Langhantel 40 kg im Obergriff 60 cm vorn auf den '
    'Schultern (%d cm), über dem Mittelfuß.' % round(SBF_FRONT[1] * 100),
    {'O': 'Im flachen Bogen knapp über den Kopf drücken (%d cm), der Kopf weicht vorn kurz zurück; Ellbogen '
          'etwa 60° gebeugt.' % round(SBF_TOP_Z * 100),
     'B': 'Hinter dem Kopf auf den Nacken senken (%d cm), der Kopf neigt sich etwas vor.' % round(SBF_BACK[1] * 100),
     'O2': 'Wieder knapp über den Kopf.',
     'V62': 'Nach vorn vor die Schultern senken.'},
    'Rumpf, Beine.',
    'Arme ganz durchstrecken; Stange berührt den Kopf; Zurücklehnen.'),
   seq_of(_SBF_KEYS),
   {'cam': [-1.55, -2.6, 1.50], 'target': [0.0, -0.02, 1.35], 'lens': 32},
   props=G.langhantel('BB', scheibe=(0.155, 0.03, '#24272F')),
   soll={'A': {'griffR': {'xyz': (None, None, 147), 'tol': 2}, 'knieR': (3, 3)},
         'O': {'griffR': {'xyz': (None, None, 195), 'tol': 2}, 'ellbogenR': (61, 5)}})


# ---------- #3415 Schulterdrücken stehend mit Stab ----------
# Stand wie #3414 (Fersen 30 cm, Knie 3°), Holzstab 150 cm (Ø 25 mm) im Obergriff 60 cm (schulterbreit). Der Stab läuft
# auf einem Bogen um den Helm (Halbmesser 17 cm): vorn von den Schultern (147 cm) knapp vor dem Gesicht hoch, der Kopf
# weicht dabei zurück; oben Arme gestreckt über den Schultergelenken; hinten hinab auf den Nacken (oberes Trapez), der
# Kopf neigt sich dabei etwas vor; wieder hoch und vorn ab. Rumpf und Beine bleiben ruhig.
SDW_GX = SBF_GX
SDW_TOP = OL['lb_over'](sbf_body(), bar_y=0.0, gx=SDW_GX)
SDW_A = (SBF_A[0], SBF_A[1], (90.0, SDW_TOP['BBz'] - SBF_C[1]), SBF_A[3], SBF_A[4])


def sdw_bar(u):
    """u = 0 vorn auf den Schultern … 2 oben (Arme gestreckt) … 4 hinten auf dem Nacken."""
    k = min(3, int(u))
    t = 0.5 - 0.5 * math.cos(math.pi * (u - k))
    (a0, r0), (a1, r1) = SDW_A[k], SDW_A[k + 1]
    a, r = math.radians(a0 + (a1 - a0) * t), r0 + (r1 - r0) * t
    return [0.0, SBF_C[0] + r * math.cos(a), SBF_C[1] + r * math.sin(a)]


def sdw_pose(u):
    u = round(u, 4)
    if abs(u - 2.0) < 1e-6:
        return SDW_TOP
    w = min(1.0, u / 2.0)
    v = max(0.0, (u - 2.0) / 2.0)

    def pole(sx):
        a, b, c = [sx * 0.25, -1.0, -0.4], [sx * 1.0, 0.05, -0.6], [sx * 0.5, 0.6, -1.0]
        return [a[i] + (b[i] - a[i]) * w + (c[i] - b[i]) * v for i in range(3)]
    return OL['lb_set'](sbf_body(sbf_head(u)), sdw_bar(u), SDW_GX, pole=pole)


def _sdw_keys():
    """Hoch (0,8 s) → hinten ab (1,0 s) → hoch (1,0 s) → vorn ab (1,2 s); 96 Bilder."""
    segs = [(0, 19, 0.0, 2.0, 'U'), (19, 43, 2.0, 4.0, 'H'), (43, 67, 4.0, 2.0, 'R'), (67, 96, 2.0, 0.0, 'V')]
    keys = [(0, 'A', sdw_pose(0.0))]
    for f0, f1, u0, u1, nm in segs:
        n = f1 - f0
        for i in range(1, n + 1):
            f = f0 + i
            if f == 96:
                break
            t = 0.5 - 0.5 * math.cos(math.pi * i / n)
            name = {19: 'O', 43: 'B', 67: 'O2'}.get(f, '%s%d' % (nm, f))
            keys.append((f, name, sdw_pose(u0 + (u1 - u0) * t)))
    return timed(keys, 96)


def sdw_props():
    """Holzstab 150 cm, Ø 25 mm, Mitte am Pose-Punkt BB, quer (x)."""
    return [G.rohr({'at': 'p:BB', 'off': [-0.75, 0.0, 0.0]}, {'at': 'p:BB', 'off': [0.75, 0.0, 0.0]}, 0.0125, G.HOLZ)]


_SDW, _SDW_KEYS = _sdw_keys()
mv('ex-standing-dowel-shoulder-press', _SDW,
   ('Stand, Fersen 30 cm, Knie fast gestreckt, Rumpf aufrecht; Holzstab 150 cm im Obergriff schulterbreit (60 cm) vorn '
    'auf den Schultern (%d cm), über dem Mittelfuß.' % int(SBF_FRONT[1] * 100),
    {'O': 'Knapp vor dem Gesicht vorbei über den Kopf drücken, der Kopf weicht kurz zurück; Arme gestreckt, Stab über '
          'den Schultergelenken (%d cm).' % round(SDW_TOP['BBz'] * 100),
     'B': 'Hinter dem Kopf auf den Nacken senken (%d cm), der Kopf neigt sich etwas vor.' % round(SBF_BACK[1] * 100),
     'O2': 'Wieder hoch, Arme gestreckt.',
     'V81': 'Vorn vor die Schultern senken.'},
    'Rumpf, Beine.',
    'Hohlkreuz; Stab berührt den Kopf.'),
   seq_of(_SDW_KEYS),
   {'cam': [-2.63, -1.23, 1.50], 'target': [0.0, -0.02, 1.35], 'lens': 32},
   props=sdw_props(),
   soll={'A': {'griffR': {'xyz': (None, None, 147), 'tol': 2}, 'knieR': (3, 3)},
         'O': {'ellbogenR': (0, 5), 'ellbogenL': (0, 7)},
         'O2': {'ellbogenR': (0, 5), 'ellbogenL': (0, 7)}})


# ---------- #3416 Kurzhanteldrücken stehend ----------
# Stand mit Sprunggelenken 35 cm auseinander (Fußspitzen 15° außen), Knie 4°, Rumpf aufrecht; zwei 10-kg-Kurzhanteln
# (#3406) neben dem Kopf, Oberarme waagerecht auf Schulterhöhe (30° vor der Schulterebene), Ellbogen 90°, Unterarme
# senkrecht: Griffmitten 176 cm hoch, 84 cm auseinander, Hantelachsen quer, Handflächen nach vorn. Beide Arme drücken gleichzeitig (Bahn wie #3412: erst senkrecht, oben nach innen über die Schulter)
# bis zu gestreckten Armen, Griffmitten 205 cm, 35 cm auseinander (Hanteln innen 5 cm auseinander).
SDB_B0 = OL['st_body'](AKP_KNEE, 0.0, 0.175, AKP_OUT)
SDB_FWD = 30.0                                              # Oberarm unten waagerecht, 30° vor der Schulterebene
SDB_TOP_X = 0.175


def sdb_low(sd):
    """Griffmitte unten: Oberarm waagerecht seitlich (30° nach vorn), Ellbogen 90°, Unterarm senkrecht."""
    sx = 1 if sd == 'L' else -1
    S, E0 = joint(SDB_B0, 'upperarm' + sd), joint(SDB_B0, 'forearm' + sd)
    ua = math.dist(S, E0)
    fa = CA['_arm_len'](sd) - ua
    a = math.radians(SDB_FWD)
    return [S[0] + sx * ua * math.cos(a), S[1] - ua * math.sin(a), S[2] + fa]


def sdb_pose(e):
    e = round(e, 4)
    p = SDB_B0
    for sd, sx in (('L', 1), ('R', -1)):
        S = joint(SDB_B0, 'upperarm' + sd)
        L = CA['_arm_len'](sd) - 1e-4
        lo = sdb_low(sd)
        dx, dy = sx * SDB_TOP_X - S[0], -0.02
        hi = [S[0] + dx, S[1] + dy, S[2] + math.sqrt(L * L - dx * dx - dy * dy)]
        w = (e ** 2.5, e, e)                                # erst senkrecht hoch, oben nach innen über die Schulter
        g = [lo[i] + (hi[i] - lo[i]) * w[i] for i in range(3)]
        p = CA['arm_exact'](p, sd, g, [sx * 1.0, -0.6, -0.2])
        p = sad_grip(p, sd)
    return p


_SDB, _SDB_KEYS = _updown(sdb_pose, 24, 7, 41)
mv('ex-standing-dumbbell-press', _SDB,
   ('Stand, Sprunggelenke 35 cm auseinander, Fußspitzen 15° außen, Knie 4°, Rumpf aufrecht; zwei 10-kg-Kurzhanteln '
    'neben dem Kopf, Oberarme waagerecht auf Schulterhöhe, Ellbogen 90°, Unterarme senkrecht, Griffmitten 176 cm '
    'hoch und 84 cm auseinander, Hantelachsen quer, Handflächen nach vorn.',
    {'O': 'Beide Arme drücken gleichzeitig ohne Beinschwung und ohne Zurücklehnen: die Hanteln steigen erst senkrecht, '
          'oben rücken sie nach innen über die Schultern, bis die Arme gestreckt sind (Griffe 205 cm, Hanteln innen '
          '5 cm auseinander).',
     'O2': 'Kurz oben halten.',
     'D39': 'Langsam auf demselben Weg zurück neben den Kopf.'},
    'Beine, Becken, Rumpf, Kopf.',
    'Zurücklehnen; Hanteln oben zusammenschlagen.'),
   seq_of(_SDB_KEYS),
   {'cam': [-1.8, -3.1, 1.50], 'target': [0.0, 0.0, 1.30], 'lens': 32},
   props=ssp_props(),
   soll={'A': {'ellbogenR': (85, 95), 'griffR': {'xyz': (None, None, 176), 'tol': 3}, 'griffL': {'xyz': (None, None, 176), 'tol': 3}},
         'O': {'ellbogenR': (0, 5), 'ellbogenL': (0, 5), 'griffR': {'xyz': (None, None, 205), 'tol': 3}}})


# ---------- #3417 Einarmiges Kurzhanteldrücken stehend im Neutralgriff ----------
# Stand wie #3406 (st_body, hüftbreit, Knie 4°, Rumpf aufrecht); links neben der Figur eine Schrägbank (Lehne 45°,
# steigt nach hinten), die linke Hand liegt oben auf dem Lehnenende. Rechte 10-kg-Kurzhantel vor der Schulter (Griff
# 142 cm, 11 cm vor dem Schultergelenk), Hantelachse von vorn nach hinten, Handfläche nach innen, Ellbogen vorn unten;
# drücken bis zum gestreckten Arm über der Schulter, Handfläche bleibt innen. 1,0 s hoch, 0,3 s oben, 1,7 s ab.
SPI_LOW_Z, SPI_LOW_DY, SPI_LOW_DX = 1.42, 0.11, 0.03
SPI_TOP_DIR = (0.04, -0.03, 1.0)
SPI_BENCH_X, SPI_BENCH_Y0, SPI_BENCH_DEG = 0.50, -0.45, 45.0
_SPI_END = (SPI_BENCH_Y0 + 0.86 * math.cos(math.radians(SPI_BENCH_DEG)),
            0.44 + 0.85 * math.sin(math.radians(SPI_BENCH_DEG)))          # Oberfläche am oberen Lehnenende


def spi_left(p):
    """Linke Hand flach oben auf dem Lehnenende (Handballen auf der Kante, Finger nach hinten unten)."""
    g = [SPI_BENCH_X - 0.04, _SPI_END[0] - 0.03, _SPI_END[1] + 0.035]
    return CA['arm_exact'](p, 'L', g, [1.0, 0.3, -0.6])


def spi_pose(e):
    e = round(e, 4)
    p = spi_left(_SSP_B0)
    S = joint(_SSP_B0, 'upperarmR')
    L = CA['_arm_len']('R') - 1e-4
    lo = [S[0] + SPI_LOW_DX, S[1] - SPI_LOW_DY, SPI_LOW_Z]
    d = [-SPI_TOP_DIR[0], SPI_TOP_DIR[1], SPI_TOP_DIR[2]]
    n = math.sqrt(sum(c * c for c in d))
    hi = [S[i] + L * d[i] / n for i in range(3)]
    w = (e, e ** 2.5, e)                                    # erst senkrecht hoch, oben über die Schulter zurück
    g = [lo[i] + (hi[i] - lo[i]) * w[i] for i in range(3)]
    p = CA['arm_exact'](p, 'R', g, [-1.0, -0.3, -0.6])         # Ellbogen vorn außen, Unterarm fast senkrecht
    return spi_grip(p)


def spi_grip(p):
    """Unterarm drehen, bis die Hantelachse möglichst genau von vorn nach hinten zeigt (Handfläche innen)."""
    def score(d):
        q = CA['twist_arms'](p, d, 'R')
        a = HPR['dbb_axis'](q, 'R')
        return abs(a[1]) - (0.0 if a[1] < 0 else 0.01)
    best = max(range(-180, 180, 5), key=score)
    best = max([best + d / 2 for d in range(-5, 6)], key=score)
    return CA['twist_arms'](p, best, 'R')


_SPI, _SPI_KEYS = _updown(spi_pose, 24, 7, 41)
mv('ex-standing-palm-in-one-arm-dumbbell-press', _SPI,
   ('Stand hüftbreit (Sprunggelenke 30 cm auseinander, Fußspitzen 15° außen), Knie 4°; links neben der Figur eine '
    'Schrägbank (Lehne 45°), die linke Hand liegt oben auf dem Lehnenende (104 cm); rechte 10-kg-Kurzhantel vor der '
    'Schulter, Griff 142 cm, 11 cm vor dem Schultergelenk, Hantelachse von vorn nach hinten, Handfläche nach innen, '
    'Ellbogen vorn außen unten.',
    {'O': 'Drücken: die Hantel steigt senkrecht 142 → 205 cm, oben rückt sie über die Schulter; Arm gestreckt, '
          'Handfläche bleibt innen.',
     'O2': 'Oben kurz halten.',
     'D39': 'Langsam zurück vor die Schulter.'},
    'Rumpf, Becken, linke Hand auf der Lehne.',
    'Seitneigen.'),
   seq_of(_SPI_KEYS),
   {'cam': [-1.8, -3.1, 1.50], 'target': [0.0, 0.0, 1.30], 'lens': 32},
   props=CA['db_in_hand']('R', total=SSP_LEN, head=SSP_HEAD, r_head=SSP_RHEAD)
   + G.hantelbank(SPI_BENCH_DEG, 0.0, (SPI_BENCH_Y0, 0.44), SPI_BENCH_X),
   soll={'A': {'griffR': {'xyz': (None, None, 142), 'tol': 3}},
         'O': {'ellbogenR': (0, 5), 'griffR': {'xyz': (None, None, 205), 'tol': 3}}})


# ---------- #3418 Kurzhanteldrücken stehend im Neutralgriff ----------
# Stand wie #3406 (st_body, hüftbreit, Knie 4°, Rumpf aufrecht), zwei 10-kg-Kurzhanteln vor den Schultern (Griff 142 cm,
# 11 cm vor dem Schultergelenk), Hantelachsen von vorn nach hinten, Handflächen zueinander, Ellbogen vorn außen unten;
# beide Arme drücken gleichzeitig bis gestreckt über den Schultern (wie #3417 je Seite gespiegelt); auf Kopfhöhe laufen
# die Hanteln 10 cm weiter außen am Helm vorbei. 1,0 s hoch,
# 0,3 s oben, 1,7 s ab.
SPN_SIGN = {'R': 1.0, 'L': -1.0}
SPN_OUT, SPN_BACK = 0.10, 0.03


def spn_arm(p, sd, e):
    s = SPN_SIGN[sd]
    S = joint(_SSP_B0, 'upperarm' + sd)
    L = CA['_arm_len'](sd) - 1e-4
    lo = [S[0] + s * SPI_LOW_DX, S[1] - SPI_LOW_DY, SPI_LOW_Z]
    d = [-s * SPI_TOP_DIR[0], SPI_TOP_DIR[1], SPI_TOP_DIR[2]]
    n = math.sqrt(sum(c * c for c in d))
    hi = [S[i] + L * d[i] / n for i in range(3)]
    w = (e, e ** 2.5, e)                                    # erst senkrecht hoch, oben über die Schulter zurück
    g = [lo[i] + (hi[i] - lo[i]) * w[i] for i in range(3)]
    bb = spn_bump(e)                                        # am Helm vorbei: 10 cm nach außen, 3 cm zurück
    g[0] -= s * SPN_OUT * bb
    g[1] += SPN_BACK * bb
    return CA['arm_exact'](p, sd, g, [-s * 1.0, -0.3, -0.6])  # Ellbogen vorn außen, Unterarm fast senkrecht


def spn_bump(e):
    """0 unten, bis e 0,3 auf 1 (Hanteln neben dem Helm), ab e 0,55 weich zurück auf 0 (oben über den Schultern)."""
    up = math.sin(math.pi / 2 * min(1.0, e / 0.3))
    dn = 1.0 if e < 0.55 else 0.5 * (1 + math.cos(math.pi * (e - 0.55) / 0.45))
    return up * dn


def spn_grip(p, sd):
    """Unterarm drehen, bis die Hantelachse möglichst genau von vorn nach hinten zeigt (Handfläche innen)."""
    def score(d):
        a = HPR['dbb_axis'](CA['twist_arms'](p, d, sd), sd)
        return abs(a[1]) - (0.0 if a[1] < 0 else 0.01)
    best = max(range(-180, 180, 5), key=score)
    best = max([best + d / 2 for d in range(-5, 6)], key=score)
    return CA['twist_arms'](p, best, sd)


def spn_pose(e):
    e = round(e, 4)
    p = _SSP_B0
    for sd in 'RL':
        p = spn_grip(spn_arm(p, sd, e), sd)
    return p


_SPN, _SPN_KEYS = _updown(spn_pose, 24, 7, 41)
mv('ex-standing-palms-in-dumbbell-press', _SPN,
   ('Stand hüftbreit (Sprunggelenke 30 cm auseinander, Fußspitzen 15° außen), Knie 4°; zwei 10-kg-Kurzhanteln vor den '
    'Schultern, Griffe 142 cm, 11 cm vor den Schultergelenken, Hantelachsen von vorn nach hinten, Handflächen '
    'zueinander, Ellbogen vorn außen unten, Unterarme fast senkrecht.',
    {'O': 'Drücken: beide Hanteln steigen 142 → 205 cm, auf Kopfhöhe 10 cm weiter außen am Helm vorbei, oben über '
          'die Schultern; Arme gestreckt, Handflächen bleiben zueinander.',
     'O2': 'Oben kurz halten.',
     'D39': 'Langsam zurück vor die Schultern.'},
    'Rumpf, Becken.',
    'Hohlkreuz.'),
   seq_of(_SPN_KEYS),
   {'cam': [-1.8, -3.1, 1.50], 'target': [0.0, 0.0, 1.30], 'lens': 32},
   props=CA['db_in_hand']('R', total=SSP_LEN, head=SSP_HEAD, r_head=SSP_RHEAD)
   + CA['db_in_hand']('L', total=SSP_LEN, head=SSP_HEAD, r_head=SSP_RHEAD),
   soll={'A': {'griffR': {'xyz': (None, None, 142), 'tol': 3}, 'griffL': {'xyz': (None, None, 142), 'tol': 3}},
         'O': {'ellbogenR': (0, 5), 'ellbogenL': (0, 6), 'griffR': {'xyz': (None, None, 205), 'tol': 3}}})


# ---------- #3419 Turkish Get-Up ----------
# Gleicher Ablauf wie der Turkish Get-up (Ausfallschritt-Variante, #2072): Posen über tg_poses aus ablauf_lunge
# (unverändert). _load lässt Konstanten mit Unterstrich weg, die Kniestand-Höhe wird daher hier nachgetragen.
# Die Beschreibung braucht 16 s (8 s hoch, 8 s zurück); der Clip läuft in 6 s, je 3 s hoch und zurück.
TGU_LU = _load('ablauf_lunge')
TGU_LU['_TG_KZ'] = 0.06 + math.sqrt(TGU_LU['LG_THIGH'] ** 2 - 0.05 ** 2)
TGU_LU['TG_K_PELVIS'] = (-0.01, 0.0, TGU_LU['_TG_KZ'])
TGU_LU['TG_K_SIDE'] = TGU_LU['_tg_side'](TGU_LU['TG_K_PELVIS'], 15.0, 0.0)
_TGU = TGU_LU['tg_poses']()
mv('ex-tgu', _TGU,
   ('Rückenlage auf der Matte (Hüftgelenke 10 cm, Schultern 9,5 cm); rechter Arm senkrecht gestreckt, Kettlebell 12 kg '
    'auf der Außenseite des Unterarms (Griff 70 cm über dem Boden); rechtes Knie aufgestellt, Fuß flach 45 cm fußwärts '
    'und 20 cm rechts; linkes Bein gestreckt 45° zur Seite; linker Arm 45° vom Körper am Boden; Blick zur Kettlebell.',
    {'E': 'Auf den Ellbogen: der rechte Fuß drückt, der Rumpf rollt 25° nach links auf den linken Unterarm, Schultern '
          '35 cm hoch.',
     'H': 'Auf die Hand: linker Arm gestreckt, Hand 42 cm links neben dem Becken, Rumpf aufrecht im Sitz; Griff 125 cm.',
     'B': 'Hohe Brücke: Hüftgelenke 40 cm, Stütz auf linker Hand, rechtem Fuß und linker Ferse.',
     'V': 'Linkes Bein zieht gebeugt unter dem Körper nach hinten.',
     'K': 'Linkes Knie setzt unter der Hüfte ab, 50 cm hinter dem rechten Sprunggelenk; linke Hand noch am Boden.',
     'U': 'Kniestand: Hand vom Boden, Rumpf aufrecht, linker Unterschenkel parallel nach hinten gedreht, Zehen '
          'aufgestellt; Griff 162 cm.',
     'S': 'Aus dem Ausfallschritt in den Stand, Füße 18 cm auseinander; Griff 205 cm. Danach alles rückwärts.'},
    'Rechter Arm senkrecht gestreckt, Kettlebell über der rechten Schulter; Blick zur Kettlebell bis zum Kniestand.',
    'Rücken, Unterarm, Hand, Fuß und Knie liegen jeweils auf dem Boden auf; Ellbogen beugt nicht, Kettlebell kippt '
    'nicht.'),
   [['A', 'E', 13], ['E', 'H', 9], ['H', 'B', 9], ['B', 'K', 14, ['V']], ['K', 'U', 13], ['U', 'S', 14],
    ['S', 'U', 14], ['U', 'K', 13], ['K', 'B', 14, ['V']], ['B', 'H', 9], ['H', 'E', 9], ['E', 'A', 13]],
   {'cam': [-2.83, -2.83, 1.00], 'target': [0.0, -0.15, 0.60], 'lens': 46},
   props=TGU_LU['kb_rack_props']('R', TGU_LU['TG_KB_COLOR']) + [G.matte((0.10, -0.10), 'y')],
   soll={'A': {'griffR': (None, None, 70), 'becken': (None, None, 10), 'ellbogenR': (0, 1)},
         'H': {'griffR': (None, None, 125.6), 'ellbogenR': (0, 1)},
         'B': {'becken': (None, 20, 40), 'ellbogenR': (0, 1)},
         'U': {'rumpf': (0, 2), 'griffR': (None, None, 162.4)},
         'S': {'knieR': (2, 3), 'griffR': (None, None, 205)}})


# ---------- #3420 Trap Press (Schulterblatt vorschieben in Rückenlage) ----------
# Rückenlage auf der Flachbank wie #2940 (bp_body, Bank 44 cm, Schultergelenke 54 cm), rechte 10-kg-Kurzhantel (Maße
# wie #3406) mit gestrecktem Arm senkrecht über dem Schultergelenk, Hantelachse quer, Handfläche zu den Füßen. Nur das
# rechte Schlüsselbein dreht um die Rumpfachse nach oben (Schulterblatt löst sich von der Bank), bis das Schultergelenk
# 8 cm höher liegt; der Arm bleibt gestreckt und senkrecht. Linke Hand liegt auf der Bank neben der Hüfte.
TRP_RISE = 0.08
_TRP_B0 = HPR['bp_body']()


def trp_protract(p, deg):
    """Rechtes Schlüsselbein um die Rumpfachse deg° nach oben drehen (Schultergelenk steigt)."""
    from lib import fk
    f = fk(p, ROOT0)
    a, b = f['clavR']
    v = [b[i] - a[i] for i in range(3)]
    u = [0.0, 1.0, 0.0]                                       # Rumpfachse in Rückenlage (Hüfte → Kopf, +y)
    best = None
    for sg in (1, -1):
        w = HP['_rot'](v, u, sg * math.radians(deg))
        if best is None or w[2] > best[2]:
            best = w
    q = dict(p)
    q['clavR'] = dir_to('clavR', best)
    return q


def _trp_deg():
    z0 = joint(_TRP_B0, 'upperarmR')[2]
    lo, hi = 0.0, 80.0
    for _ in range(30):
        mid = (lo + hi) / 2
        if joint(trp_protract(_TRP_B0, mid), 'upperarmR')[2] - z0 < TRP_RISE:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


TRP_DEG = _trp_deg()


def trp_left(p):
    """Linke Hand flach auf der Bank neben der Hüfte, Ellbogen leicht gebeugt nach außen."""
    H = joint(p, 'thighL')
    return CA['arm_exact'](p, 'L', [0.20, H[1] + 0.05, HPR['BP_BENCH'] + 0.03], [1.0, 0.0, 0.3])


def trp_pose(u):
    p = trp_protract(_TRP_B0, TRP_DEG * u) if u > 1e-6 else dict(_TRP_B0)
    S = joint(p, 'upperarmR')
    top = [S[0], S[1], HPR['bp_reach'](p, 'R', S[0], S[1]) - 1e-4]
    p = CA['arm_exact'](p, 'R', top, [-1.0, 0.0, 0.0])
    p = HPR['dbb_grip'](p, 'R')
    return trp_left(p)


_TRP, _TRP_KEYS = _updown(trp_pose, 19, 5, 34)
mv('ex-trap-press', _TRP,
   ('Rückenlage auf der Flachbank (44 cm), Füße flach, Knie 90°; rechte 10-kg-Kurzhantel mit gestrecktem Arm '
    'senkrecht über dem Schultergelenk (Griff 115 cm), Hantelachse quer, Handfläche zu den Füßen; linke Hand liegt '
    'auf der Bank neben der Hüfte.',
    {'O': 'Vorschieben: das rechte Schulterblatt löst sich von der Bank, Schulter und Hantel steigen 8 cm, der Arm '
          'bleibt gestreckt.',
     'O2': 'Oben kurz halten.',
     'D38': 'Langsam sinken lassen, bis das Schulterblatt wieder auf der Bank liegt.'},
    'Ellbogen gestreckt, Rumpf, Kopf, Becken.',
    'Ellbogen beugen.'),
   seq_of(_TRP_KEYS),
   {'cam': [-2.6, 0.45, 0.85], 'target': [0.0, 0.45, 0.80], 'lens': 32},
   props=G.flachbank(0.0, round(joint(_TRP_B0, 'head')[1] + 0.25 - 0.61, 4), oben=HPR['BP_BENCH'])
   + CA['db_in_hand']('R', total=SSP_LEN, head=SSP_HEAD, r_head=SSP_RHEAD),
   soll={'A': {'griffR': {'xyz': (None, None, 115), 'tol': 3}, 'ellbogenR': (0, 5)},
         'O': {'griffR': {'xyz': (None, None, 123), 'tol': 3}, 'ellbogenR': (0, 5)}})


# ---------- #3421 Planche gehockt ----------
# Hände flach auf der Matte (palm: Handmitten 50 cm, Finger nach vorn), Arme gestreckt. A Hocke auf den Ballen,
# Sprunggelenke 8 cm hinter den Griffen, Schultern über den Händen (58 cm), Becken tief (43 cm). F Vorlehnen: Rumpf
# rund und fast waagerecht, Schultern 14 cm vor den Händen, Füße noch am Boden. O Abheben: die Knie ziehen an die
# Brust (Oberschenkel 25° unter der Waagerechten nach vorn, Schienbeine 22° nach hinten unten, Fußspitzen gestreckt),
# Becken auf Schulterhöhe. Schulter-Vorlage so gewählt, dass der Körperschwerpunkt (Segmentmassen) über den Griffen
# liegt; mehr Vorlage kippt nach vorn. Die Pose wird über die Höhe der Schultern gelöst, bis die Hände genau am Boden
# liegen (Arme gestreckt).
TPL_HX, TPL_HY = 0.25, 0.30                     # palm(): Griffmitte Welt y = −0,26
TPL_ANK = (0.12, -0.18, 0.13)                   # Sprunggelenk auf dem Ballen (Welt)
TPL_ANG_A = (40.0, 65.0, 85.0, 65.0)            # Becken, Lende, Brust, Kopf (Grad Vorneigung)
TPL_ANG_O = (65.0, 90.0, 105.0, 80.0)
TPL_D = 0.14                                    # Schultern vor den Griffen
TPL_LEGS = (25.0, 22.0)
TPL_TUCK_FOOT = (0.0, 1.0, -0.4)                # Fußspitzen gestreckt nach hinten


def tpl_raw(hip, ang, legs):
    from ablauf_carry import palm
    from ablauf_lib import R, ankle_to
    from lib import torso
    a = math.radians(ang[0])
    p = dict(torso(ang[0], spine=ang[1], chest=ang[2], head=ang[3]),
             dx=hip[0], dy=hip[1] - R * math.sin(a), dz=hip[2] + R * math.cos(a))
    for sd, sx in (('L', 1), ('R', -1)):
        p = palm(p, sd, sx * TPL_HX, TPL_HY)
    return legs(p)


def tpl_floor(p):
    """Füße auf den Ballen am Platz, Knie zwischen den Armen leicht außen."""
    from ablauf_lib import ankle_to
    for sd, sx in (('L', 1), ('R', -1)):
        p = ankle_to(p, sd, [sx * TPL_ANK[0], TPL_ANK[1], TPL_ANK[2]], pole=[sx * 0.12, -1.0, -0.5],
                     foot=FRS_BALL)
    return p


def tpl_shoulders(p):
    from lib import fk
    f = fk(p, ROOT0)
    return [(f['upperarmL'][0][i] + f['upperarmR'][0][i]) / 2 for i in range(3)]


def tpl_pose(ang, d, legs):
    """Schultermitte d vor den Griffen; Höhe per Bisektion, bis die Griffe am Boden liegen (Arme gestreckt)."""
    import messung
    from ablauf_lib import R
    from lib import torso
    a = math.radians(ang[0])
    t = dict(torso(ang[0], spine=ang[1], chest=ang[2], head=ang[3]), dx=0.0, dy=0.0, dz=0.0)
    sh = tpl_shoulders(t)
    off = [sh[0], sh[1] - R * math.sin(a), sh[2] + R * math.cos(a)]
    gy = -TPL_HY + 0.04
    lo, hi = 0.30, 0.75
    for _ in range(25):
        z = (lo + hi) / 2
        p = tpl_raw([0.0, gy - d - off[1], z - off[2]], ang, legs)
        lo, hi = (lo, z) if messung.winkel(p, ROOT0)[1]['griffR'][2] > 4.6 else (z, hi)
    return p


def tpl_tuck(p):
    a, b = (math.radians(v) for v in TPL_LEGS)
    for sd, sx in (('L', 1), ('R', -1)):
        p['thigh' + sd] = dir_to('thigh' + sd, [sx * 0.12, -math.cos(a), -math.sin(a)])
        p['shin' + sd] = dir_to('shin' + sd, [sx * 0.02, math.cos(b), -math.sin(b)])
        p['foot' + sd] = dir_to('foot' + sd, list(TPL_TUCK_FOOT))
    return p


TPL_A = tpl_pose(TPL_ANG_A, 0.0, tpl_floor)
TPL_F = tpl_pose(TPL_ANG_O, TPL_D, tpl_floor)
TPL_O = tpl_pose(TPL_ANG_O, TPL_D, tpl_tuck)
TPL_KNEE = {sd: joint(TPL_O, 'shin' + sd) for sd in 'LR'}
TPL_FOOT = {sd: joint(TPL_O, 'foot' + sd) for sd in 'LR'}


def tpl_lift(t):
    """Füße heben ab: Sprunggelenk vom Boden zur Hockstellung, Knie zur Brust (t 0 … 1)."""
    from ablauf_lib import ankle_to

    def legs(p):
        for sd, sx in (('L', 1), ('R', -1)):
            A0 = [sx * TPL_ANK[0], TPL_ANK[1], TPL_ANK[2]]
            A = [A0[i] + (TPL_FOOT[sd][i] - A0[i]) * t for i in range(3)]
            H = joint(p, 'thigh' + sd)
            K0 = joint(TPL_F, 'shin' + sd)
            K = [K0[i] + (TPL_KNEE[sd][i] - K0[i]) * t for i in range(3)]
            ft = [FRS_BALL[i] + (TPL_TUCK_FOOT[i] - FRS_BALL[i]) * t for i in range(3)]
            p = ankle_to(p, sd, A, pole=[K[i] - (H[i] + A[i]) / 2 for i in range(3)], foot=ft)
        return p
    return tpl_pose(TPL_ANG_O, TPL_D, legs)


def tpl_lean(t):
    """Vorlehnen aus der Hocke: Rumpf und Schulter-Vorlage gemischt, Füße am Platz."""
    ang = tuple(TPL_ANG_A[i] + (TPL_ANG_O[i] - TPL_ANG_A[i]) * t for i in range(4))
    return tpl_pose(ang, TPL_D * t, tpl_floor)


def _tpl_keys():
    c = lambda u: 0.5 - 0.5 * math.cos(math.pi * u)
    keys = [(0, 'A', TPL_A)]
    keys += [(f, 'V%d' % f, tpl_lean(c(f / 29))) for f in range(6, 29, 6)]
    keys += [(29, 'F', TPL_F)]
    keys += [(29 + f, 'L%d' % (29 + f), tpl_lift(c(f / 14))) for f in (4, 7, 10)]
    keys += [(43, 'O', TPL_O), (120, 'O2', TPL_O)]
    keys += [(120 + f, 'R%d' % (120 + f), tpl_lift(c(1 - f / 10))) for f in (3, 6)]
    keys += [(130, 'F2', TPL_F)]
    keys += [(130 + f, 'B%d' % (130 + f), tpl_lean(c(1 - f / 14))) for f in (4, 7, 10)]
    return timed(keys, 144)


_TPL, _TPL_KEYS = _tpl_keys()
mv('ex-tuck-planche', _TPL,
   ('Auf der Matte Hocke auf den Ballen; Hände flach, Finger nach vorn, Handmitten 50 cm auseinander, Füße 8 cm hinter '
    'den Händen dazwischen; Arme gestreckt, Schultern über den Händen (58 cm).',
    {'V12': 'Vorlehnen: Rücken rund, Schultern wandern 14 cm vor die Hände, Arme bleiben gestreckt.',
     'L36': 'Abheben: Knie an die Brust, Füße heben ab, Fußspitzen gestreckt; Becken auf Schulterhöhe.',
     'O2': 'Halten: Gewicht über den Händen, Schultern 54 cm hoch, Füße 13 cm über der Matte.',
     'B137': 'Ab: Füße zurück auf die Ballen, Schultern zurück über die Hände.'},
    'Hände, Arme gestreckt.', 'Ellbogen beugen; nach vorn kippen.'),
   seq_of(_TPL_KEYS), {'cam': [-2.6, -0.20, 0.50], 'target': [0.0, -0.20, 0.35], 'lens': 32},
   props=[G.matte((0.0, -0.15), laengs='y')],
   soll={'A': {'ellbogenR': (2, 3), 'schulterR': {'xyz': (None, None, 58), 'tol': 2}},
         'O': {'ellbogenR': (2, 3), 'ellbogenL': (2, 5), 'becken': {'xyz': (None, None, 57), 'tol': 2}}})


# ---------- #3422 Turkish Get-Up mit Kurzhantel ----------
# Ablauf wie #3419 (tg_poses aus ablauf_lunge über TGU_LU, unverändert), statt der Kettlebell eine 10-kg-Kurzhantel
# (Maße wie #3406) quer in der rechten Faust. Clip 6 s (je 3 s hoch und zurück) statt 16 s.
_TGX = TGU_LU['tg_poses']()
mv('ex-turkish-get-up', _TGX,
   ('Rückenlage auf der Matte (Hüftgelenke 10 cm, Schultern 9,5 cm); rechter Arm senkrecht gestreckt, Kurzhantel 10 kg '
    'quer in der Faust (Griff 70 cm über dem Boden); rechtes Knie aufgestellt, Fuß flach 45 cm fußwärts und 20 cm '
    'rechts; linkes Bein gestreckt 45° zur Seite; linker Arm 45° vom Körper am Boden; Blick zur Hantel.',
    {'E': 'Auf den Ellbogen: der rechte Fuß drückt, der Rumpf rollt 25° nach links auf den linken Unterarm, Schultern '
          '35 cm hoch.',
     'H': 'Auf die Hand: linker Arm gestreckt, Hand 42 cm links neben dem Becken, Rumpf aufrecht im Sitz; Griff 125 cm.',
     'B': 'Hohe Brücke: Hüftgelenke 40 cm, Stütz auf linker Hand, rechtem Fuß und linker Ferse.',
     'V': 'Linkes Bein zieht gebeugt unter dem Körper nach hinten.',
     'K': 'Linkes Knie setzt unter der Hüfte ab, 50 cm hinter dem rechten Sprunggelenk; linke Hand noch am Boden.',
     'U': 'Kniestand: Hand vom Boden, Rumpf aufrecht, linker Unterschenkel parallel nach hinten gedreht, Zehen '
          'aufgestellt; Griff 162 cm.',
     'S': 'Aus dem Ausfallschritt in den Stand, Füße 18 cm auseinander; Griff 205 cm. Danach alles rückwärts.'},
    'Rechter Arm senkrecht gestreckt, Hantel über der rechten Schulter; Blick zur Hantel bis zum Kniestand.',
    'Rücken, Unterarm, Hand, Fuß und Knie liegen jeweils auf dem Boden auf; Ellbogen beugt nicht.'),
   [['A', 'E', 13], ['E', 'H', 9], ['H', 'B', 9], ['B', 'K', 14, ['V']], ['K', 'U', 13], ['U', 'S', 14],
    ['S', 'U', 14], ['U', 'K', 13], ['K', 'B', 14, ['V']], ['B', 'H', 9], ['H', 'E', 9], ['E', 'A', 13]],
   {'cam': [-2.83, -2.83, 1.00], 'target': [0.0, -0.15, 0.60], 'lens': 46},
   props=CA['db_in_hand']('R', total=SSP_LEN, head=SSP_HEAD, r_head=SSP_RHEAD) + [G.matte((0.10, -0.10), 'y')],
   soll={'A': {'griffR': (None, None, 70), 'becken': (None, None, 10), 'ellbogenR': (0, 1)},
         'H': {'griffR': (None, None, 125.6), 'ellbogenR': (0, 1)},
         'B': {'becken': (None, 20, 40), 'ellbogenR': (0, 1)},
         'U': {'rumpf': (0, 2), 'griffR': (None, None, 162.4)},
         'S': {'knieR': (2, 3), 'griffR': (None, None, 205)}})


# ---------- #3423 Beidarmiges Kettlebell-Drücken ----------
# Stand und Rack wie #3355 (akp_rack: zwei 16-kg-Kettlebells, Griffe 141 cm vor der Brust, 15 cm auseinander). Beide
# Seiten gleichzeitig über dieselben Stufen wie kss_stages (Rack, Schwung, 0,15/0,35/0,70 m über dem Schultergelenk):
# oben Arme gestreckt neben den Ohren (Griffe 205 cm, Kugeln hinten auf den Unterarmen); 1,0 s hoch, 0,3 s halten,
# 1,7 s zurück ins Rack.
def tkm_both(i):
    return kss_merge(kss_stages('R')[i], kss_stages('L')[i])


def tkm_poses():
    st = [tkm_both(i) for i in range(5)]
    keys = [(0, 'A', st[0]), (6, 'U6', st[1]), (12, 'U12', st[2]), (18, 'U18', st[3]), (24, 'O', st[4]),
            (31, 'O2', st[4]), (45, 'D45', st[3]), (59, 'D59', st[2]), (66, 'D66', st[1])]
    return timed(keys, 72)


_TKM, _TKM_KEYS = tkm_poses()
mv('ex-two-arm-kettlebell-military-press', _TKM,
   ('Stand hüftbreit (Sprunggelenke 30 cm auseinander, Fußspitzen 15° außen), Knie 4°; zwei Kettlebells 16 kg im '
    'Rack: Griffe 141 cm vor der Brust, 15 cm auseinander, Kugeln außen auf den Unterarmen, Ellbogen an den Rippen.',
    {'U6': 'Beide drücken gleichzeitig: die Ellbogen lösen sich von den Rippen, die Kugeln drehen außen um die '
           'Unterarme nach hinten.',
     'O': 'Arme gestreckt neben den Ohren, Griffe 205 cm, Kugeln hinten auf den Unterarmen.',
     'D45': 'Langsam zurück ins Rack (1,7 s).'},
    'Rumpf, Beine.',
    'Hohlkreuz.'),
   seq_of(_TKM_KEYS),
   {'cam': [-0.6, -3.5, 1.50], 'target': [0.0, 0.0, 1.20], 'lens': 32},
   props=OL['kb_rack_props']('L', OL['KB_YELLOW']) + OL['kb_rack_props']('R', OL['KB_YELLOW']),
   soll={'A': {'griffL': {'xyz': (None, None, 141), 'tol': 3}, 'griffR': {'xyz': (None, None, 141), 'tol': 3}},
         'O': {'ellbogenL': (0, 4), 'ellbogenR': (0, 4), 'griffL': {'xyz': (None, None, 205), 'tol': 3},
               'griffR': {'xyz': (None, None, 205), 'tol': 3}}})


# ---------- #3424 Wall Balls ----------
# Medizinball 9 kg (Ø 35 cm), Wand mit Ziel (Mitte 305 cm) vor der Figur. Stand wie sq_body (ablauf_squat), Fersen
# 40 cm, Fußspitzen 20° außen; Hände unten seitlich am Ball, Ellbogen unter dem Ball, Ball vor der Brust. Tief in die
# Beuge (Hüftgelenke 45 cm, Rumpf 30° vor), explosiv aufstehen und den Ball mit gestreckten Armen nach oben vorn
# abwerfen; er fliegt im Wurfbogen zum Ziel (dort oben, senkrecht in Ruhe), fällt zurück und wird mit hohen Armen
# gefangen, dann zur Brust. Der Ball folgt nur der Schwerkraft (Flugzeiten aus den Höhen).
WLB_SQ = _load('ablauf_squat')
WLB_R = 0.175                              # Ball Ø 35 cm
WLB_WALL = -0.80                           # Wandfläche (60 cm vor den Fußspitzen)
WLB_TARGET = 3.05
WLB_FEET = dict(x=0.20, out=20.0)
WLB_TOP = (3.0, 0.0, 0.03)                 # Knie, Rumpf vor, Becken hinter den Sprunggelenken
WLB_LOW = (120.93, 30.0, 0.16)            # Knie per wlb_solve: Hüftgelenke 45 cm
WLB_HAND = (0.165, -0.085)                 # Griffmitte zur Ballmitte: seitlich, darunter
WLB_CHEST = 0.275                          # Ballmitte vor der Schulterlinie (quer zum Rumpf)
WLB_UP = -0.135                            # Ballmitte entlang des Rumpfes unter den Schultergelenken
WLB_REL, WLB_CATCH = 2.10, 1.90            # Abwurf, Fang (Ballmitte)
WLB_F = dict(low=19, rel=29, catch=51, end=66)
WLB_G = 9.81


def wlb_body(e):
    """e 0 = Stand, 1 = tiefe Beuge."""
    k, lean, hy = (WLB_TOP[i] + (WLB_LOW[i] - WLB_TOP[i]) * e for i in range(3))
    return WLB_SQ['sq_body'](round(k, 3), round(lean, 3), round(hy, 4), **WLB_FEET)


def wlb_chest(p):
    """Ballmitte vor der Brust im Rahmen des Rumpfes (Schulterlinie, Rumpfachse aus Hüft- und Schultergelenken)."""
    S = [joint(p, 'upperarm' + sd) for sd in 'LR']
    H = [joint(p, 'thigh' + sd) for sd in 'LR']
    s = [(S[0][i] + S[1][i]) / 2 for i in range(3)]
    h = [(H[0][i] + H[1][i]) / 2 for i in range(3)]
    u = [s[i] - h[i] for i in range(3)]
    n = math.sqrt(u[1] ** 2 + u[2] ** 2)
    u = [0.0, u[1] / n, u[2] / n]
    f = [0.0, -u[2], u[1]]                                        # nach vorn, quer zum Rumpf
    return [0.0, s[1] + WLB_CHEST * f[1] + WLB_UP * u[1], s[2] + WLB_CHEST * f[2] + WLB_UP * u[2]]


def wlb_hold(p, c, up=0.0):
    """Hände unten seitlich am Ball (Mitte c); up 0 = Ellbogen unter dem Ball, 1 = Arme über Kopf (Ellbogen außen)."""
    from ablauf_lib import hand_to
    for sd, sx in (('L', 1), ('R', -1)):
        pole = [sx * (0.3 + 0.7 * up), 0.3 * up, -1.0 + 1.0 * up]
        p = hand_to(p, sd, [c[0] + sx * WLB_HAND[0], c[1], c[2] + WLB_HAND[1]], pole)
    return dict(p, BALLx=c[0], BALLy=c[1], BALLz=c[2])


def wlb_overhead_y(z):
    """y der Ballmitte, bei der die Arme im Stand mit Ballmitte auf Höhe z gestreckt sind."""
    import messung
    p0 = wlb_body(0.0)

    def bend(y):
        return messung.winkel(wlb_hold(p0, [0.0, y, z], 1.0), ROOT0)[0]['ellbogenR'] - 4.0
    lo, hi = -0.60, -0.05                               # weit vorn gestreckt, nah über dem Kopf gebeugt
    for _ in range(30):
        mid = (lo + hi) / 2
        if bend(mid) > 0:
            hi = mid
        else:
            lo = mid
    return round((lo + hi) / 2, 4)


def wlb_solve():
    import messung
    lo, hi = 90.0, 140.0
    for _ in range(30):
        k = (lo + hi) / 2
        p = WLB_SQ['sq_body'](k, WLB_LOW[1], WLB_LOW[2], **WLB_FEET)
        if joint(p, 'thighR')[2] > 0.45:
            lo = k
        else:
            hi = k
    return round((lo + hi) / 2, 2), wlb_overhead_y(WLB_REL), wlb_overhead_y(WLB_CATCH)


WLB_Y_REL, WLB_Y_CATCH = -0.1476, -0.38   # Abwurf gestreckt (wlb_solve), Fang leicht gebeugt
WLB_CLEAR = WLB_R + 0.17 + 0.015           # Ballmitte zur Helmmitte (Helm 17 cm)


def _wlb_ss(t):
    t = min(max(t, 0.0), 1.0)
    return t * t * (3 - 2 * t)


def wlb_helmet(p):
    from lib import fk
    a, b = fk(p, ROOT0)['head']
    return [(a[i] + b[i]) / 2 for i in range(3)]


def wlb_clear(p, c):
    """Ball vor dem Gesicht nach vorn schieben, bis er den Helm nicht berührt."""
    h = wlb_helmet(p)
    dz = c[2] - h[2]
    if abs(dz) < WLB_CLEAR:
        c = [c[0], min(c[1], h[1] - math.sqrt(WLB_CLEAR ** 2 - dz * dz)), c[2]]
    return c


def wlb_flight():
    """Ballmitte im Flug je Bild: Abwurf → Ziel (dort senkrecht in Ruhe) → Fang."""
    F = WLB_F
    yw = WLB_WALL + 0.012 + WLB_R
    t1 = math.sqrt(2 * (WLB_TARGET - WLB_REL) / WLB_G)
    f_hit = F['rel'] + t1 * 24
    t2 = (F['catch'] - f_hit) / 24
    vy1, vz1 = (yw - WLB_Y_REL) / t1, WLB_G * t1
    vy2, vz2 = (WLB_Y_CATCH - yw) / t2, (WLB_CATCH - WLB_TARGET + WLB_G * t2 * t2 / 2) / t2

    def at(f):
        if f <= f_hit:
            t = (f - F['rel']) / 24
            return [0.0, WLB_Y_REL + vy1 * t, WLB_REL + vz1 * t - WLB_G * t * t / 2]
        t = (f - f_hit) / 24
        return [0.0, yw + vy2 * t, WLB_TARGET + vz2 * t - WLB_G * t * t / 2]
    return at, f_hit


def wlb_frame(f):
    F = WLB_F
    rel, cat = [0.0, WLB_Y_REL, WLB_REL], [0.0, WLB_Y_CATCH, WLB_CATCH]
    if f <= F['low']:                                         # in die Beuge
        e = 0.5 - 0.5 * math.cos(math.pi * f / F['low'])
        p = wlb_body(e)
        return wlb_hold(p, wlb_clear(p, wlb_chest(p)), 0.0)
    if f <= F['rel']:                                         # aufstehen und abwerfen
        s = (f - F['low']) / (F['rel'] - F['low'])
        p = wlb_body(1.0 - _wlb_ss(s / 0.7))
        u = _wlb_ss((s - 0.35) / 0.65)
        c0 = wlb_chest(p)
        c = [c0[i] + (rel[i] - c0[i]) * u for i in range(3)]
        return wlb_hold(p, wlb_clear(p, c), u)
    p = wlb_body(0.0)
    if f <= F['catch']:                                       # Flug: Arme bleiben oben, gehen zur Fangstelle
        at, _ = wlb_flight()
        u = _wlb_ss((f - F['rel']) / (F['catch'] - F['rel']))
        c = [rel[i] + (cat[i] - rel[i]) * u for i in range(3)]
        q = wlb_hold(p, c, 1.0)
        b = at(f)
        return dict(q, BALLx=b[0], BALLy=b[1], BALLz=b[2])
    s = (f - F['catch']) / (F['end'] - F['catch'])            # Fang und zur Brust
    u = _wlb_ss(s)
    c0 = wlb_chest(p)
    c = [cat[i] + (c0[i] - cat[i]) * u for i in range(3)]
    return wlb_hold(p, wlb_clear(p, c), 1.0 - u)


def wlb_poses():
    F = WLB_F
    names = {0: 'A', F['low']: 'S', F['rel']: 'R', F['catch']: 'C'}
    keys = []
    for f in range(F['end']):
        n = names.get(f) or ('D%d' % f if f < F['low'] else 'U%d' % f if f < F['rel'] else
                             'F%d' % f if f < F['catch'] else 'B%d' % f)
        keys.append((f, n, wlb_frame(f)))
    return timed(keys, F['end'])


_WLB, _WLB_KEYS = wlb_poses()
mv('ex-wall-balls', _WLB,
   ('Stand 60 cm vor der Wand (Fußspitzen), Fersen 40 cm, Fußspitzen 20° außen; Medizinball 9 kg (Ø 35 cm) vor der '
    'Brust (Mitte 130 cm), Hände unten seitlich am Ball, Ellbogen unter dem Ball. Ziel an der Wand, Mitte 305 cm.',
    {'S': 'In die tiefe Beuge: Hüftgelenke 93 → 45 cm, Knie 121°, Rumpf 30° vor; der Ball bleibt vor der Brust '
          '(Mitte 61 cm).',
     'R': 'Explosiv aufstehen, dabei die Arme nach oben vorn strecken; der Ball verlässt die Hände bei 210 cm, '
          '19 cm vor den Schultergelenken, und weicht am Gesicht vorbei.',
     'F40': 'Der Ball fliegt im Bogen zur Wand und trifft das Ziel oben im Bogen (305 cm), dann fällt er zurück.',
     'C': 'Fangen mit hohen, leicht gebeugten Armen bei 190 cm.',
     'B59': 'Den Ball vor dem Gesicht vorbei zur Brust führen; von dort in die nächste Beuge.'},
    'Füße, Abstand zur Wand.', 'Ball fällt ins Gesicht; Fersen heben.'),
   seq_of(_WLB_KEYS), {'cam': [-2.9, 2.9, 1.90], 'target': [0.0, -0.40, 1.70], 'lens': 42},
   props=[{'t': 'ball', 'r': WLB_R, 'pt': 'BALL', 'color': '#3B4A6B'},
          {'t': 'box', 'loc': [0.0, WLB_WALL - 0.05, 1.9], 'scale': [1.6, 0.05, 1.9], 'color': '#3A3F4A'},
          {'t': 'box', 'loc': [0.0, WLB_WALL + 0.006, WLB_TARGET], 'scale': [0.25, 0.006, 0.25], 'color': '#D0D4DC'},
          {'t': 'box', 'loc': [0.0, WLB_WALL + 0.0125, WLB_TARGET], 'scale': [0.15, 0.0005, 0.15],
           'color': '#C2185B'}],
   soll={'A': {'knieR': (3, 2)}, 'S': {'knieR': (121, 2)}, 'R': {'ellbogenR': (4, 3), 'knieR': (3, 2)}})
# Ball im Flug bis 3,2 m: Bildausschnitt nicht auf die Figur allein zuschneiden.
M['a-wall-balls'].update(target=[0.0, -0.40, 1.70], lens=42)


# ---------- #3425 Handstand gegen die Wand ----------
# Brust zur Wand (Wand bei y = WHS_WALL, +y): aus dem Liegestütz (Hände 140 cm vor der Wand, Zehen am Wandfuß) laufen
# die Füße die Wand hoch und die Hände zur Wand, Schritt für Schritt im Kreuzgang, bis der gestreckte Körper senkrecht
# über den Händen steht (Hände 15 cm vor der Wand, Zehen an der Wand). Der Körper bleibt eine Linie (Hüfte 0°, Beine
# gestreckt); whs_body sucht Rumpfneigung t und Armwinkel beta so, dass Schultergelenke, Hände (Arme gestreckt) und
# Fußballen (Zehengelenk 4,5 cm vor der Wand bzw. über dem Boden) zusammenpassen. Geht eine Hand oder ein Fuß, trägt
# der Körper auf den übrigen (die Grundlage ist der Mittelwert der Ziele ohne das Anheben).
WHS_WALL = 0.70                     # Wandfläche
WHS_HX = 0.22                       # Handmitten 44 cm auseinander
WHS_FX = 0.08                       # Fußballen 16 cm auseinander
WHS_TOE = 0.045                     # Zehengelenk 4,5 cm vor der Wand bzw. über dem Boden


def whs_k(t):
    """Fuß: flach an der Wand fast senkrecht zum Bein (0,3), oben im Handstand gestreckt (Zehen zur Wand)."""
    u = min(1.0, max(0.0, (t - 110.0) / 55.0))
    return 0.3 + 1.5 * (0.5 - 0.5 * math.cos(math.pi * u))
WHS_WY, WHS_WZ = 0.072, 0.055       # Handgelenk 7 cm hinter der Handmitte (zur Wand), 5,5 cm hoch
WHS_R = 0.538                       # Schultermitte – Handgelenke bei gestreckten Armen (Ellbogen ~2°)


def whs_n(t):
    a = math.radians(t)
    return [0.0, -math.cos(a), -math.sin(a)]          # Bauchseite


def _whs_mid(p, a, b):
    A, B = joint(p, a), joint(p, b)
    return [(A[i] + B[i]) / 2 for i in range(3)]


def whs_straight(t):
    """Gestreckter Körper mit Rumpfneigung t, Beine in der Linie Schulter–Hüfte, Fuß senkrecht dazu (Bauchseite)."""
    from ablauf_lib import body
    p = body((0.0, 0.0, 1.0), t)
    S, H = _whs_mid(p, 'upperarmL', 'upperarmR'), _whs_mid(p, 'thighL', 'thighR')
    d = [H[i] - S[i] for i in range(3)]
    m = math.sqrt(sum(c * c for c in d))
    d = [c / m for c in d]
    n = whs_n(t)
    f = [n[i] + whs_k(t) * d[i] for i in range(3)]
    for sd in 'LR':
        for b in ('thigh', 'shin'):
            p[b + sd] = dir_to(b + sd, d)
        p['foot' + sd] = dir_to('foot' + sd, f)
    return p, S, f


def _whs_table():
    from lib import fk
    out = {}
    for t in range(60, 186):
        p, S, _ = whs_straight(t)
        k = fk(p, ROOT0)
        out[t] = [(k['footL'][1][i] + k['footR'][1][i]) / 2 - S[i] for i in range(3)]
    return out


WHS_B0 = _whs_table()                # Fußballen relativ zur Schultermitte je Rumpfneigung


def whs_b0(t):
    a = int(math.floor(t))
    u = t - a
    return [WHS_B0[a][i] + (WHS_B0[a + 1][i] - WHS_B0[a][i]) * u for i in range(3)]


WHS_MISS = []


def whs_solve(hy, by, bz):
    """Rumpfneigung t und Armwinkel beta (Grad, + = Schultern zur Wand, gemessen am Handgelenk) für Handmitten bei
    y = hy (Boden) und
    Fußballen bei (by, bz)."""
    def err(t):
        b = whs_b0(t)
        return math.hypot(by - hy - WHS_WY - b[1], bz - WHS_WZ - b[2]) - WHS_R

    def beta(t):
        b = whs_b0(t)
        return math.degrees(math.atan2(by - hy - WHS_WY - b[1], bz - WHS_WZ - b[2]))
    roots = []
    ts = [60 + 0.5 * i for i in range(249)]
    for a, c in zip(ts, ts[1:]):
        if err(a) * err(c) <= 0:
            lo, hi = a, c
            for _ in range(30):
                m = (lo + hi) / 2
                lo, hi = (lo, m) if err(lo) * err(m) <= 0 else (m, hi)
            r = (lo + hi) / 2
            roots.append((abs(beta(r)), r, beta(r)))
    if not roots:                       # nicht erreichbar: nächstliegende Lage, die Arme beugen etwas
        r = min(ts, key=lambda x: abs(err(x)))
        WHS_MISS.append((round(hy, 3), round(by, 3), round(bz, 3), round(err(r), 3)))
        roots.append((0.0, r, beta(r)))
    _, t, b = min(roots)
    return t, b


def whs_body(hands, feet):
    """hands = {Seite: (y, Anheben)}, feet = {Seite: (y, z, Abstand von der Wand beim Anheben)} der Fußballen."""
    from ablauf_lib import ankle_to, hand_to
    from lib import _blen
    hy = sum(v[0] for v in hands.values()) / 2
    by = sum(v[0] for v in feet.values()) / 2
    bz = sum(v[1] for v in feet.values()) / 2
    t, b = whs_solve(hy, by, bz)
    p, S, f = whs_straight(t)
    br = math.radians(b)
    tgt = [0.0, hy + WHS_WY + WHS_R * math.sin(br), WHS_WZ + WHS_R * math.cos(br)]
    for i, k in enumerate(('dx', 'dy', 'dz')):
        p[k] += tgt[i] - S[i]
    S2, H2 = _whs_mid(p, 'upperarmL', 'upperarmR'), _whs_mid(p, 'thighL', 'thighR')
    d = [H2[i] - S2[i] for i in range(3)]
    for sd, sx in (('L', 1), ('R', -1)):
        y, lift = hands[sd]
        p = hand_to(p, sd, [sx * WHS_HX, y, 0.05 + lift], [sx * 0.3 + d[0], d[1], d[2]], hand=[0.0, -1.0, -0.02])
    m = math.sqrt(sum(c * c for c in f))
    fu = [c / m for c in f]
    lf = _blen('footR')
    for sd, sx in (('L', 1), ('R', -1)):
        y, z, off = feet[sd]
        B = [sx * WHS_FX, y - off, z]
        A = [B[i] - lf * fu[i] for i in range(3)]
        p = ankle_to(p, sd, A, pole=whs_n(t), foot=fu)
        p['foot' + sd] = dir_to('foot' + sd, fu)
    return p


# Schrittfolge im Kreuzgang, in Takten von WHS_SLOT Bildern: Füße je Schritt erst rechts, dann links (Ballen am Boden,
# dann an der Wand in den Höhen WHS_FEET_Z, zuletzt WHS_ZF); ab dem dritten Fußschritt geht gleichzeitig die Hand der
# Gegenseite (Abstand der Handmitten von der Wand WHS_HANDS_D). So bleiben die Schultern nahe über den Händen.
WHS_FEET_Z = [None, 0.45, 0.90, 1.30, 1.62, 1.86, 2.00, 2.06]   # None: Ballen am Boden
WHS_HANDS_D = [1.40, 1.25, 1.02, 0.78, 0.52, 0.30, 0.15]
WHS_SLOT = 4.2


def _whs_zf():
    """Zehengelenk oben: Handmitten 15 cm vor der Wand, Schultern senkrecht über den Handgelenken (beta 0)."""
    lo, hi = 150.0, 180.0
    for _ in range(30):
        m = (lo + hi) / 2
        lo, hi = (m, hi) if whs_b0(m)[1] > WHS_HANDS_D[-1] - WHS_TOE - WHS_WY else (lo, m)
    t = (lo + hi) / 2
    return round(WHS_WZ + WHS_R + whs_b0(t)[2], 4)


WHS_ZF = _whs_zf()


def _whs_events():
    ev = []                             # (Glied, Seite, Start, alter Wert, neuer Wert)
    fz, hd = list(WHS_FEET_Z) + [WHS_ZF], WHS_HANDS_D
    for k in range(len(fz) - 1):
        ev.append(('F', 'R', 2 * k * WHS_SLOT, fz[k], fz[k + 1]))
        ev.append(('F', 'L', (2 * k + 1) * WHS_SLOT, fz[k], fz[k + 1]))
        m = k - 2
        if 0 <= m < len(hd) - 1:
            ev.append(('H', 'L', 2 * k * WHS_SLOT, hd[m], hd[m + 1]))
            ev.append(('H', 'R', (2 * k + 1) * WHS_SLOT, hd[m], hd[m + 1]))
    return ev, math.ceil(max(e[2] for e in ev) + WHS_SLOT)
WHS_EV, WHS_UP = _whs_events()


def _whs_foot(v):
    return (WHS_WALL - WHS_TOE, WHS_TOE) if v is None else (WHS_WALL - WHS_TOE, v)


def whs_at(u):
    """Stand nach u Bildern des Hochlaufens (0 … WHS_UP)."""
    ease = lambda s: 0.5 - 0.5 * math.cos(math.pi * s)
    hands = {sd: (WHS_WALL - WHS_HANDS_D[0], 0.0) for sd in 'LR'}
    feet = {sd: _whs_foot(None) + (0.0,) for sd in 'LR'}
    for g, sd, st, a, b in WHS_EV:
        if u <= st:
            continue
        s = min(1.0, (u - st) / WHS_SLOT)
        e, lift = ease(s), math.sin(math.pi * s)
        if g == 'H':
            hands[sd] = (WHS_WALL - (a + (b - a) * e), 0.025 * lift)
        else:
            A, B = _whs_foot(a), _whs_foot(b)
            feet[sd] = (A[0], A[1] + (B[1] - A[1]) * e, (0.08 if a is None else 0.05) * lift)
    return whs_body(hands, feet)


def _whs_keys():
    keys = [(f, 'A' if f == 0 else 'W%d' % f, whs_at(f)) for f in range(0, WHS_UP)]
    top = whs_at(WHS_UP)
    keys.append((WHS_UP, 'O', top))
    keys.append((96, 'O2', top))
    down = 144 - 96
    for f in range(97, 144):
        keys.append((f, 'D%d' % f, whs_at(WHS_UP * (1 - (f - 96) / down))))
    return timed(keys, 144)


_WHS, _WHS_KEYS = _whs_keys()
mv('ex-wall-handstand', _WHS,
   ('Liegestütz auf der Matte mit den Füßen zur Wand: Handmitten 140 cm vor der Wand, 44 cm auseinander, Finger von '
    'der Wand weg; Fußballen am Boden, Zehen am Wandfuß; Arme gestreckt, Körper eine Linie.',
    {'W3': 'Hochlaufen: erst die Füße, rechts und links im Wechsel, mit den Fußballen an die Wand (45, dann 90 cm).',
     'W17': 'Ab dem dritten Fußschritt geht im Kreuzgang die Hand der Gegenseite mit zur Wand (140 → 15 cm in sechs '
            'Schritten), die Füße steigen weiter; der gestreckte Körper richtet sich auf, die Schultern bleiben '
            'über den Händen (59 cm hoch).',
     'O': 'Halten: Hände 15 cm vor der Wand, Schultergelenke senkrecht über den Handgelenken (%d cm hoch), Körper '
          'eine Linie leicht zur Wand geneigt, Brust zur Wand, Zehen an der Wand (Zehengelenk %d cm hoch).'
          % (round((WHS_WZ + WHS_R) * 100), round(WHS_ZF * 100)),
     'D97': 'Herunterlaufen: auf demselben Weg zurück, erst die Füße, dann die Hände von der Wand weg.'},
    'Arme gestreckt, Körperlinie.', 'Hohlkreuz; Ellbogen der stützenden Hand beugen.'),
   seq_of(_WHS_KEYS),
   {'cam': [-4.5, -0.10, 1.10], 'target': [0.0, -0.10, 0.95], 'lens': 32},
   props=[G.quader(-1.2, 1.2, WHS_WALL, WHS_WALL + 0.15, 0.0, 2.6, '#5A6070'), G.matte((0.0, -0.30), 'y')],
   soll={'A': {'ellbogenR': (2, 3), 'ellbogenL': (2, 3), 'knieR': (2, 4)},
         'O': {'ellbogenR': (2, 3), 'ellbogenL': (2, 3), 'knieR': (2, 4), 'huefteR': (1, 4),
               'schulterR': {'xyz': (None, None, 59), 'tol': 3}}})


# ---------- #3426 Wall Walk ----------
# Liegestütz mit den Zehen an der Wand (Wand hinter den Füßen, +y; Finger von der Wand weg, −y). Die Hände gehen in
# Schritten zur Wand, die Füße steigen in Schritten an der Wand hoch, bis zum Handstand mit der Brust zur Wand; derselbe
# Weg zurück. Die Zehen eines aufgesetzten Fußes bleiben an ihrem Punkt der Wand (wwk_foot). wwk_pose stellt den Rumpf
# (Neigung t per Bisektion) so, dass das längere Bein gestreckt seinen Zehenpunkt erreicht; die Schultermitte liegt über
# den Händen, die Arme sind gestreckt (Ellbogen 3°).
WWK_WALL = 0.75                     # Wandfläche
WWK_HX = 0.20                       # Handgelenke 20 cm neben der Mitte
WWK_AX = 0.07                       # Füße 7 cm neben der Mitte
WWK_TOE = 0.03                      # Zehenende 3 cm vor der Wand (Schuhdicke)
WWK_SOLE = 0.043                    # die Sohle rückt am Modell um 4,3 cm nach außen (render.py, sole)
WWK_LF = 0.171                      # Sprunggelenk bis Zehenende


def wwk_foot(H, toe):
    """(Sprunggelenk, Fußrichtung) zum festen Zehenpunkt toe: der Fuß steht 40° zur Bauchseite aus der Beinlinie
    (Fußballen an der Wand), höchstens 60° nach unten oder oben."""
    e = 0.0
    for _ in range(40):
        a = math.radians(max(-60.0, min(60.0, e - 40.0)))
        d = [0.0, math.cos(a), math.sin(a)]
        n = [0.0, -d[2], d[1]]                      # Richtung der Sohle
        ank = [toe[i] - WWK_LF * d[i] - WWK_SOLE * n[i] for i in range(3)]
        e = 0.75 * e + 0.25 * math.degrees(math.atan2(ank[2] - H[2], ank[1] - H[1]))
    return ank, d


def wwk_upper(t, hands):
    """hands: {'L': (y, Hebung)}; Rumpf t Grad geneigt, Schultermitte über den Händen, Arme gestreckt."""
    import messung
    from ablauf_lib import body, hand_to
    p0 = body((0.0, 0.0, 0.0), t)
    S = [(joint(p0, 'upperarmL')[i] + joint(p0, 'upperarmR')[i]) / 2 for i in range(3)]
    hy = sum(h[0] for h in hands.values()) / 2

    def make(L):
        q = dict(p0)
        tgt = [0.0, hy, 0.05 + L]
        for i, c in enumerate(('dx', 'dy', 'dz')):
            q[c] = p0[c] + tgt[i] - S[i]
        for sd, sx in (('L', 1), ('R', -1)):
            y, lift = hands[sd]
            q = hand_to(q, sd, [sx * WWK_HX, y, 0.05 + lift], [sx * 0.3, 1.0, 0.0], hand=[0.0, -1.0, -0.02])
        return q
    planted = [sd for sd in 'LR' if hands[sd][1] == 0] or ['L', 'R']
    lo, hi = 0.40, 0.75
    for _ in range(22):
        m = (lo + hi) / 2
        w = messung.winkel(make(m), ROOT0)[0]
        lo, hi = (m, hi) if max(w['ellbogen' + sd] for sd in planted) > 3.0 else (lo, m)
    return make((lo + hi) / 2)


def wwk_targets(q, feet):
    """feet: {'L': (Höhe der Zehen, Abstand der Zehen zur Wand)} → {'L': (Sprunggelenk, Fußrichtung)}."""
    return {sd: wwk_foot(joint(q, 'thigh' + sd), [sx * WWK_AX, WWK_WALL - WWK_TOE - feet[sd][1], feet[sd][0]])
            for sd, sx in (('L', 1), ('R', -1))}


def wwk_excess(q, feet):
    """Größter Abstand Hüftgelenk–Ziel des Sprunggelenks minus Beinlänge (> 0: Bein reicht nicht)."""
    from lib import _blen
    T = wwk_targets(q, feet)
    return max(math.dist(joint(q, 'thigh' + sd), T[sd][0]) - (_blen('thigh' + sd) + _blen('shin' + sd))
               for sd in 'LR')


def wwk_legs(q, t, feet):
    from ablauf_lib import ankle_to
    a = math.radians(t)
    n = [0.0, -math.cos(a), -math.sin(a)]          # Bauchseite: Knie beugen dorthin
    T = wwk_targets(q, feet)
    for sd in 'LR':
        q = ankle_to(q, sd, T[sd][0], pole=n, foot=T[sd][1])
    return q


def wwk_side(q, t, feet):
    """Lage der Hüftmitte zur Linie Schultermitte–Sprunggelenke, zur Bauchseite positiv (> 0: Hohlkreuz)."""
    T = wwk_targets(q, feet)
    S = [(joint(q, 'upperarmL')[i] + joint(q, 'upperarmR')[i]) / 2 for i in range(3)]
    H = [(joint(q, 'thighL')[i] + joint(q, 'thighR')[i]) / 2 for i in range(3)]
    A = [(T['L'][0][i] + T['R'][0][i]) / 2 for i in range(3)]
    u = [A[i] - S[i] for i in range(3)]
    m = math.sqrt(sum(c * c for c in u))
    u = [c / m for c in u]
    h = [H[i] - S[i] for i in range(3)]
    k = sum(h[i] * u[i] for i in range(3))
    off = [h[i] - k * u[i] for i in range(3)]
    a = math.radians(t)
    n = [0.0, -math.cos(a), -math.sin(a)]
    return sum(off[i] * n[i] for i in range(3))


def wwk_pose(hands, feet, t0):
    """Rumpfneigung nahe t0 so, dass das längere Bein gestreckt die Wand erreicht (Knie etwa 5°); von den zwei
    Lösungen die am wenigsten gebeugte ohne Hohlkreuz (Hüfte höchstens 2 cm zur Bauchseite)."""
    f = lambda t: wwk_excess(wwk_upper(t, hands), feet) + 0.0012
    ts = [t0 + d for d in range(-40, 42, 2)]
    vs = [f(t) for t in ts]
    roots = []
    for i in range(len(ts) - 1):
        if (vs[i] < 0) != (vs[i + 1] < 0):
            a, b, fa = ts[i], ts[i + 1], vs[i]
            for _ in range(12):
                m = (a + b) / 2
                fm = f(m)
                a, b, fa = (m, b, fm) if (fm < 0) == (fa < 0) else (a, m, fa)
            roots.append((a + b) / 2)
    side = {t: wwk_side(wwk_upper(t, hands), t, feet) for t in roots}
    ok = [t for t in roots if side[t] <= 0.02]
    if ok:                                          # am wenigsten gebeugt, ohne Hohlkreuz
        t = max(ok, key=lambda r: side[r])
    else:                                           # Bein reicht knapp nicht: Körper gerade (kleinster Abstand)
        t = min(ts, key=f)
        for h in (1.0, 0.5, 0.25):
            t = min((t - h, t, t + h), key=f)
    return wwk_legs(wwk_upper(t, hands), t, feet), t


WWK_D = [1.39, 0.97, 0.56, 0.15]                    # Hände vor der Wand je Stufe
WWK_Z = [0.95, 1.60, 1.88, 2.07]                    # Zehen an der Wand am Ende jeder Stufe (Vorgabe)
WWK_Z0 = 0.075                                      # Liegestütz: Zehen am Boden an der Wand
WWK_LIFT, WWK_AWAY = 0.06, 0.06                     # Hand 6 cm angehoben, Fuß 6 cm von der Wand


def wwk_states():
    """Zustände hoch: (Name, Hände {L,R}: (Abstand, Hebung), Füße {L,R}: (Zehenhöhe, Abstand)). Erst steigen die
    Füße bei festen Händen, dann je Stufe: linke Hand und linker Fuß, rechte Hand und rechter Fuß, linker Fuß nach."""
    D0, Z0 = WWK_D[0], WWK_Z0
    st = [('A', {'L': (D0, 0), 'R': (D0, 0)}, {'L': (Z0, 0), 'R': (Z0, 0)})]

    def step(name, hands, feet):
        ph, pf = st[-1][1], st[-1][2]
        st.append((name + 'm', {sd: ((ph[sd][0] + hands[sd]) / 2, WWK_LIFT if hands[sd] != ph[sd][0] else 0)
                                for sd in 'LR'},
                   {sd: ((pf[sd][0] + feet[sd]) / 2, WWK_AWAY if feet[sd] != pf[sd][0] else 0) for sd in 'LR'}))
        st.append((name, {sd: (hands[sd], 0) for sd in 'LR'}, {sd: (feet[sd], 0) for sd in 'LR'}))
    step('F1', {'L': D0, 'R': D0}, {'L': Z0, 'R': 0.30})
    step('F2', {'L': D0, 'R': D0}, {'L': WWK_Z[0], 'R': 0.30})
    step('F3', {'L': D0, 'R': D0}, {'L': WWK_Z[0], 'R': WWK_Z[0]})
    for k in range(1, 4):
        d0, d1, z0, z1 = WWK_D[k - 1], WWK_D[k], WWK_Z[k - 1], WWK_Z[k]
        zm = z0 + (0.6 if k < 3 else 0.75) * (z1 - z0)     # zuletzt weiter: das Knie bliebe sonst in der Wand
        step('S%da' % k, {'L': d1, 'R': d0}, {'L': zm, 'R': z0})
        step('S%db' % k, {'L': d1, 'R': d1}, {'L': zm, 'R': z1})
        step('O' if k == 3 else 'S%dc' % k, {'L': d1, 'R': d1}, {'L': z1, 'R': z1})
    return st


def wwk_top():
    """Handstand mit der Brust zur Wand: Körper gerade über den Händen, Beine in der Rumpflinie, Füße gestreckt; die
    Neigung so, dass die Zehen die Wand berühren."""
    from lib import fk
    hy = WWK_WALL - WWK_D[-1]
    hands = {'L': (hy, 0), 'R': (hy, 0)}

    def make(t):
        q = wwk_upper(t, hands)
        S = [(joint(q, 'upperarmL')[i] + joint(q, 'upperarmR')[i]) / 2 for i in range(3)]
        H = [(joint(q, 'thighL')[i] + joint(q, 'thighR')[i]) / 2 for i in range(3)]
        for sd in 'LR':
            q = hst_leg(q, sd, [H[i] - S[i] for i in range(3)], t)
        return q
    toe = lambda q: max(fk(q, ROOT0)['foot' + sd][1][1] for sd in 'LR') - (WWK_WALL + 0.015)
    a, b = 150.0, 175.0
    for _ in range(18):
        m = (a + b) / 2
        a, b = (m, b) if toe(make(m)) > 0 else (a, m)
    return make((a + b) / 2), (a + b) / 2


WWK_T = [75.58, 75.95, 75.95, 98.54, 98.54, 120.02, 119.68, 137.36, 143.66, 158.36, 157.16, 157.16,
         157.16, 170.93, 166.24, 176.68, 176.73, 176.74, 176.73, 183.11, 164.05, 172.48, 173.1, 173.1, 165.13]


def wwk_build(solve=False):
    """[(Name, Pose, Neigung)]; solve: Neigungen neu suchen (dauert Minuten), sonst aus WWK_T."""
    out, t = [], WWK_T[0]
    for i, (name, h, f) in enumerate(wwk_states()):
        hands = {sd: (WWK_WALL - h[sd][0], h[sd][1]) for sd in 'LR'}
        if solve:
            p, t = wwk_pose(hands, f, t)
        else:
            t = WWK_T[i]
            p = wwk_legs(wwk_upper(t, hands), t, f)
        out.append((name, p, t))
    out[-1] = ('O',) + wwk_top()
    return out


def wwk_keys():
    """Hoch in 12 Schritten bis Bild 69, oben halten bis 77, auf demselben Weg zurück bis 144."""
    B = wwk_build()
    steps = [(B[2 * i + 1], B[2 * i + 2]) for i in range(12)]
    keys = [(0, 'A', B[0][1])]
    for i, (m, e) in enumerate(steps):
        keys.append((round(69 * (i + 0.5) / 12), m[0], m[1]))
        keys.append((round(69 * (i + 1) / 12), e[0], e[1]))
    keys.append((77, 'O2', B[-1][1]))
    back = [B[0]] + [e for _, e in steps]
    for j in range(12):
        i = 11 - j
        keys.append((77 + round(67 * (j + 0.5) / 12), 'D' + steps[i][0][0], steps[i][0][1]))
        if i > 0:
            keys.append((77 + round(67 * (j + 1) / 12), 'D' + back[i][0], back[i][1]))
    return timed(keys, 144)


_WWK, _WWK_KEYS = wwk_keys()
mv('ex-wall-walk', _WWK,
   ('Liegestütz auf der Matte mit den Zehen an der Wand: Griffmitten 139 cm vor der Wand, 40 cm auseinander, Finger '
    'von der Wand weg, Arme gestreckt, Schultergelenke 58 cm, Körper gerade.',
    {'F3': 'Füße hoch: rechts, links, rechts steigen die Füße an der Wand auf 94 cm (Zehen), die Hände bleiben '
           'stehen, die Hüfte beugt leicht (32°).',
     'S1c': 'Erste Stufe: linke Hand mit linkem Fuß, rechte Hand mit rechtem Fuß, linker Fuß nach; Hände 97 cm vor der '
            'Wand, Zehen 155 cm.',
     'S2c': 'Zweite Stufe ebenso: Hände 56 cm vor der Wand, Zehen 183 cm.',
     'O': 'Dritte Stufe: Hände 15 cm vor der Wand, Handstand mit der Brust zur Wand, Körper gerade, Zehen an der Wand, '
          'Hüftgelenke 107 cm, Zehen 209 cm.',
     'O2': 'Oben kurz halten (0,3 s), dann in denselben Schritten zurück.',
     'DF3': 'Hände wieder 139 cm vor der Wand; zuletzt gehen die Füße hinunter in den Liegestütz.'},
    'Stützarm gestreckt; je Schritt lösen sich höchstens eine Hand und ein Fuß.',
    'Hohlkreuz.'),
   seq_of(_WWK_KEYS),
   {'cam': [-4.6, 0.0, 1.10], 'target': [0.0, 0.0, 0.98], 'lens': 34},
   props=[G.quader(-1.2, 1.2, WWK_WALL, WWK_WALL + 0.15, 0.0, 2.6, '#5A6070'), G.matte((0.0, -0.15), 'y')],
   soll={'A': {'ellbogenR': (2, 3), 'knieR': (6, 3)},
         'S1c': {'ellbogenR': (3, 3), 'knieR': (6, 4)},
         'O': {'ellbogenR': (3, 3), 'knieR': (0, 3), 'huefteR': (0, 5)}})
