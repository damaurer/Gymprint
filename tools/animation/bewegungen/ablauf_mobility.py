"""Neubau nach den Bewegungsabläufen (Epic #1861), Muster mobility (Dehnen und Beweglichkeit, ab #3036). Helfer
anderer Ablauf-Module kommen über _load (nur Funktionen und Konstanten, ohne deren Posen zu rechnen)."""
import math

import geraete as G
import griffseite  # noqa: F401  (Ausnahmen je Übung: griffseite.FEST['<slug ohne ex->'] = …)
from ablauf_lib import ROOT0, dir_to, joint, on  # noqa: F401
from lib import fk  # noqa: F401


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
VP = _load('ablauf_vertical_press')
SR = _load('ablauf_shoulder_raise')


def _finish(m):
    """Wie am Ende von ablauf_horizontal_press: Beine nicht um die eigene Achse gerollt, Sohle 4,3 cm (Sprunggelenk am
    Modell 4,5 statt 8,8 cm über der Sohle), Bildausschnitt näher heran, Fluss ohne Halt an Zwischenposen. Läuft in mv, damit angehängte Bewegungen es
    auch bekommen."""
    HPR['legs_untwisted'](m)
    m['sole'] = 0.043
    HPR['bildausschnitt'](m)
    m['fluss'] = True                             # ohne Halt durch die Zwischenposen (render.py)


KF = _load('ablauf_knee_flexion')


# ---------- Gemeinsame Helfer: Dehnen ----------
def mob_hand(p, sd, griff, pol, finger, flaeche):
    """Hand mit Griffmitte bei griff, Fingern nach finger und Handfläche nach flaeche (Welt); Ellbogen Richtung pol."""
    import armdrehung as A
    import numpy as np
    from lib import _two_bone
    h = A._norm(np.array(finger, float))
    S, bl = joint(p, 'upperarm' + sd), CX['_blen']
    W = [float(griff[i] - 0.45 * bl('hand' + sd) * h[i]) for i in range(3)]
    E, W = _two_bone(S, W, bl('upperarm' + sd), bl('forearm' + sd), list(pol))
    return dict(p, **{'upperarm' + sd: dir_to('upperarm' + sd, [E[i] - S[i] for i in range(3)]),
                      'forearm' + sd: dir_to('forearm' + sd, [W[i] - E[i] for i in range(3)]),
                      'hand' + sd: A._lage('hand' + sd, h, np.array(flaeche, float))})


def mob_fuss(p, sd, zehen, sohle):
    """Fuß mit Zehen nach zehen und Sohle nach sohle (Welt)."""
    import armdrehung as A
    import numpy as np
    from lib import _angles

    def rahmen(u, v):
        v = A._norm(v - (v @ u) * u)
        return np.stack([u, v, np.cross(u, v)], 1)
    n, z, so = 'foot' + sd, A._norm(np.array(zehen, float)), np.array(sohle, float)
    return dict(p, **{n: _angles(n, (rahmen(z, so) @ rahmen(A._ruhe(n), np.array([0, 0, -1.0])).T).tolist())})


def mob_halten(at, ein=36, halt=84, los=24):
    """Dehnung: einnehmen 1,5 s, halten 3,5 s, lösen 1,0 s (6 s)."""
    return _updown(at, ein, halt, los)


# ---------- #3036 90/90-Dehnung der Oberschenkelrückseite ----------
# Rückenlage, linkes Bein gestreckt am Boden, rechter Oberschenkel senkrecht. Das rechte Knie streckt von 90 auf 20°;
# beide Hände liegen verschränkt hinter dem Oberschenkel.
def hs90_pose(e):
    e = round(e, 4)
    p = KF['supine'](0.0)
    H = joint(p, 'thighL')
    v = [0.02, -math.sqrt(0.85 ** 2 - (H[2] - 0.09) ** 2), 0.09 - H[2]]
    p.update(thighL=dir_to('thighL', v), shinL=dir_to('shinL', v), footL=dir_to('footL', [0.12, -0.25, 0.97]))
    knie = math.radians(90.0 - 70.0 * e)
    p['thighR'] = dir_to('thighR', [0.0, 0.0, 1.0])
    p['shinR'] = dir_to('shinR', [0.0, -math.sin(knie), math.cos(knie)])
    f = knie - math.radians(80.0 + 8.0 * e)
    p['footR'] = dir_to('footR', [0.0, -math.sin(f), math.cos(f)])
    H = joint(p, 'thighR')
    for sd, sx, dz in (('L', 1, 0.0), ('R', -1, 0.035)):
        p = mob_hand(p, sd, [H[0] + sx * 0.035, H[1] - 0.095 - (0.012 if sd == 'R' else 0.0), H[2] + 0.20 + dz],
                     [sx * 1.0, 0.2, -0.1], [-sx * 0.95, -0.12, 0.25], [0.0, 1.0, 0.0])
    return p


_HS90, _HS90_KEYS = mob_halten(hs90_pose)
mv('ex-90-90-hamstring', _HS90,
   ('Rückenlage auf der Matte, linkes Bein gestreckt am Boden; rechter Oberschenkel senkrecht, Knie 90°, Unterschenkel '
    'waagrecht; beide Hände verschränkt hinter dem Oberschenkel.',
    {'U21': 'Das rechte Knie streckt sich langsam, die Ferse steigt.',
     'O': 'Knie fast gestreckt (20°), Zug hinten im Oberschenkel; halten, Zehen locker zum Gesicht.',
     'D132': 'Langsam zurück in die Ausgangsposition.'},
    'Oberschenkel senkrecht, Becken und linkes Bein am Boden.',
    'Becken rollt ein; Kopf hebt.'),
   seq_of(_HS90_KEYS),
   {'cam': [-3.3, -0.25, 0.50], 'target': [0.0, 0.0, 0.42], 'lens': 32}, props=[G.matte((0.0, 0.0), 'y')],
   soll={'A': {'knieR': (90, 2), 'huefteR': (90, 5), 'knieL': (0, 3)}, 'O': {'knieR': (20, 2), 'huefteR': (90, 5)},
         'O2': {'knieR': (20, 2)}})


# ---------- #3037 Adduktoren-Faszienrolle ----------
# Unterarmstütz in Bauchlage, Ellbogen fest am Boden. Der Schultergürtel wandert 26 cm über den Ellbogen nach rechts, das
# Becken durch die Drehung des Rumpfs 50 cm: Die Rolle rollt dabei ohne zu rutschen halb so weit (25 cm) und wandert um
# 25 cm am quer liegenden rechten Oberschenkel entlang.
ADR_R = 0.075


def adr_pose(e):
    import armdrehung as A
    import numpy as np
    e = round(e, 4)
    u, psi = 1.0 - 2.0 * e, math.radians(-14.5 * (1.0 - 2.0 * e))          # Schultern +13 → −13 cm, Becken +25 → −25 cm
    hz, sx0, oben = 0.232, 0.13 * u, CX['_blen']('upperarmR')

    def rumpf(lean):
        from lib import tilt
        p = tilt(CX['body']((0.0, 0.0, 0.9), lean, head=lean - 25.0), gz=math.degrees(psi))
        p = dict(p, dx=0.0, dy=0.0, dz=0.0)
        a, b = joint(p, 'upperarmL'), joint(p, 'upperarmR')
        return dict(p, dx=sx0 - (a[0] + b[0]) / 2, dy=-0.45 - (a[1] + b[1]) / 2, dz=hz - joint(p, 'thighR')[2])
    ell = {'L': [0.17, -0.45, 0.07], 'R': [-0.17, -0.45, 0.07]}

    def weit(lean):
        p = rumpf(lean)
        return sum(math.dist(joint(p, 'upperarm' + sd), ell[sd]) for sd in 'LR') / 2
    p = rumpf(_bis(lambda x: oben - weit(x), 55.0, 88.0))
    for sd, sx in (('L', 1), ('R', -1)):
        S = joint(p, 'upperarm' + sd)
        p['upperarm' + sd] = dir_to('upperarm' + sd, [ell[sd][i] - S[i] for i in range(3)])
        v = np.array([-sx * 0.12, -1.0, -0.03])
        p['forearm' + sd] = A._lage('forearm' + sd, A._norm(v), np.array([0, 0, -1.0]))
        p['hand' + sd] = A._lage('hand' + sd, A._norm(np.array([0.0, -1.0, -0.06])), np.array([0, 0, -1.0]))
    H = joint(p, 'thighR')
    p['thighR'] = dir_to('thighR', [-1.0, 0.0, -0.05])
    p['shinR'] = dir_to('shinR', [0.0, 0.962, -0.272])
    p = mob_fuss(p, 'R', [-0.75, 0.66, 0.0], [0.6, 0.75, 0.0])
    H2 = joint(p, 'thighL')
    y = H2[1] + math.sqrt(0.8485 ** 2 - (0.30 - H2[0]) ** 2 - (H2[2] - 0.09) ** 2)
    v = [0.30 - H2[0], y - H2[1], 0.09 - H2[2]]
    p.update(thighL=dir_to('thighL', v), shinL=dir_to('shinL', v))
    p = mob_fuss(p, 'L', [0.1, 1.0, -0.22], [0.0, 0.2, 1.0])
    x, y, w = H[0] - (0.37 - 0.25 * e), H[1], -0.25 * e / ADR_R          # Rolle: Mitte und Drehung um ihre Achse
    pts = {'RA': (x, y - 0.225, ADR_R), 'RB': (x, y + 0.225, ADR_R)}
    for k in range(6):
        c, s_ = math.cos(w + k * math.pi / 3), math.sin(w + k * math.pi / 3)
        for n, dy in (('A', -0.215), ('B', 0.215)):
            pts['R%d%s' % (k, n)] = (x + ADR_R * s_, y + dy, ADR_R + ADR_R * c)
    for n, v in pts.items():
        p.update({n + c: round(v[i], 4) for i, c in enumerate('xyz')})
    return p


_ADR, _ADR_KEYS = _updown(adr_pose, 48, 0, 48)
mv('ex-adductor-2', _ADR,
   ('Unterarmstütz in Bauchlage auf der Matte; rechtes Bein 90° abgespreizt, Knie 90°; Faszienrolle längs unter der '
    'Innenseite des rechten Oberschenkels knapp über dem Knie; linkes Bein gestreckt.',
    {'U29': 'Der Körper schiebt sich über den Unterarmen nach rechts, die Rolle wandert zur Leiste.',
     'O': 'Rolle 5 cm vor der Leiste.',
     'D77': 'Zurück bis knapp über das Knie.'},
    'Rumpf im Stütz, Hüfte tief.', 'Rollen über das Knie.'),
   seq_of(_ADR_KEYS),
   {'cam': [-1.9, 2.5, 1.50], 'target': [-0.10, 0.0, 0.10], 'lens': 34},
   props=[G.matte((0.0, 0.05), 'y'), G.rohr('p:RA', 'p:RB', ADR_R, '#1B1D22')]
   + [G.rohr('p:R%dA' % k, 'p:R%dB' % k, 0.007, '#3A3F4A') for k in range(6)],
   soll={'A': {'knieR': (90, 6), 'knieL': (0, 3)}, 'O': {'knieR': (90, 6), 'knieL': (0, 3)},
         'Weg': {'hueftR': ('A', 'O', (-50, None, 0))}})


# ---------- #3038 Adduktoren- und Leistendehnung ----------
# Sitz am Boden, Fußsohlen aneinander, Sprunggelenke 28 cm vor den Hüftgelenken. Der Rumpf neigt mit geradem Rücken um 15°
# weiter vor, die Knie sinken von 35 auf 20 cm; Hände um die Füße, Ellbogen innen auf den Unterschenkeln dicht am Knie.
ADG_LEAN = (20.0, 35.0)


def adg_bein(p, sd, z):
    """Fußsohle an der Mitte, Knie nach außen in Höhe z."""
    sx = 1 if sd == 'L' else -1
    H, A_ = joint(p, 'thigh' + sd), [sx * 0.045, -0.28, 0.06]

    def bein(phi):
        return ankle_adg(p, sd, H, A_, [sx * math.cos(math.radians(phi)), 0.0, math.sin(math.radians(phi))])
    q = bein(_bis(lambda f: joint(bein(f), 'shin' + sd)[2] - z, 0.0, 85.0))
    return mob_fuss(q, sd, [sx * 0.06, -1.0, 0.03], [-sx, 0.0, 0.0])


def ankle_adg(p, sd, H, A_, pol):
    from lib import _two_bone
    K, F = _two_bone(H, A_, CX['_blen']('thigh' + sd), CX['_blen']('shin' + sd), pol)
    return dict(p, **{'thigh' + sd: dir_to('thigh' + sd, [K[i] - H[i] for i in range(3)]),
                      'shin' + sd: dir_to('shin' + sd, [F[i] - K[i] for i in range(3)])})


def adg_abstand(q, sd):
    """Abstand Ellbogen–Unterschenkelachse."""
    import numpy as np
    E, K, F = (np.array(joint(q, n + sd)) for n in ('forearm', 'shin', 'foot'))
    d = F - K
    t = float(np.clip((E - K) @ d / (d @ d), 0, 1))
    return float(np.linalg.norm(E - K - t * d)), t


def adg_pose(e):
    e = round(e, 4)
    p = CX['body']((0.0, 0.0, 0.10), ADG_LEAN[0] + (ADG_LEAN[1] - ADG_LEAN[0]) * e, head=8.0 + 12.0 * e)
    for sd, sx in (('L', 1), ('R', -1)):
        p = adg_bein(p, sd, 0.35 - 0.15 * e)

        def arm(phi):
            a = math.radians(phi)
            return mob_hand(p, sd, [sx * 0.085, -0.39, 0.085], [sx * math.cos(a), 0.0, math.sin(a)],
                            [-sx * 0.25, -0.75, -0.6], [-sx, 0.0, -0.3])
        phi = min(range(-60, 91, 3), key=lambda f: abs(adg_abstand(arm(f), sd)[0] - 0.085) - 0.0002 * f)
        phi = min((phi + d / 4 for d in range(-12, 13)), key=lambda f: abs(adg_abstand(arm(f), sd)[0] - 0.085) - 0.0002 * f)
        p = dict(arm(phi), **{'faust' + sd: 0.35})
    return p


_ADG, _ADG_KEYS = mob_halten(adg_pose)
mv('ex-adductor-groin', _ADG,
   ('Sitz auf der Matte, Rücken lang, Rumpf 20° vorgeneigt; Fußsohlen aneinander, Fersen 25 cm vor dem Becken, Knie 35 cm '
    'hoch; Hände um die Füße, Ellbogen innen auf den Unterschenkeln.',
    {'U21': 'Der Oberkörper neigt sich mit geradem Rücken weiter vor, die Ellbogen drücken die Beine nach unten.',
     'O': 'Rumpf 35° vor, Knie 20 cm hoch; halten, Dehnung innen an den Oberschenkeln.',
     'D132': 'Langsam zurück in die Ausgangsposition.'},
    'Füße zusammen, Rücken gerade.', 'Rundrücken; Wippen.'),
   seq_of(_ADG_KEYS),
   {'cam': [0.0, -3.1, 0.50], 'target': [0.0, 0.0, 0.36], 'lens': 32, 'knoechel': (0.055, 0.04)},
   props=[G.matte((0.0, 0.0), 'x')],
   soll={'A': {'rumpf': (20, 3)}, 'O': {'rumpf': (35, 3)}, 'Weg': {'knieR': ('A', 'O', (None, None, -15))}})


# ---------- #3039 Quadrizeps-Dehnung im Vierfüßlerstand ----------
# Vierfüßlerstand, das rechte Knie bleibt am Boden. Der Unterschenkel klappt hoch (Knie 90 → 155°) und lehnt zur
# Körpermitte, damit die linke Hand den Fuß erreicht; dafür zieht die linke Schulter nach hinten (Schultergürtel 8°), das
# Becken bleibt gerade. Ab 70 % des Wegs hält die Hand den Fuß und zieht ihn zum Gesäß.
HA = _load('ablauf_hip_abduction')
AFQ = {'hy': 0.05, 'lean': 82.0, 'dreh': 8.0, 'blatt': 12.0, 'mitte': 0.30}


def afq_pose(e):
    import numpy as np
    from ablauf_lib import turn_about
    e = round(e, 4)
    a, zug = min(1.0, e / 0.7), max(0.0, e - 0.7) / 0.3
    a = 0.5 - 0.5 * math.cos(math.pi * a)
    q0 = HA['quad_stance'](0)
    knie = {sd: joint(q0, 'shin' + sd) for sd in 'LR'}
    hy = AFQ['hy'] * a
    p = CX['body']((0.0, hy, 0.05 + math.sqrt(0.45 ** 2 - hy ** 2)), HA['QA_LEAN'] + (AFQ['lean'] - HA['QA_LEAN']) * a, head=95)
    p = turn_about(p, CF['UPPER'], [0, 0, 1.0], AFQ['dreh'] * a)
    p = HP['retract'](p, AFQ['blatt'] * a) if a else p
    for sd in 'LR':
        H = joint(p, 'thigh' + sd)
        p['thigh' + sd] = dir_to('thigh' + sd, [knie[sd][i] - H[i] for i in range(3)])
        p['shin' + sd], p['foot' + sd] = q0['shin' + sd], q0['foot' + sd]
    H, K = np.array(joint(p, 'thighR')), np.array(joint(p, 'shinR'))
    d = (H - K) / np.linalg.norm(H - K)
    y = np.array([0, 1.0, 0]) - d[1] * d
    y /= np.linalg.norm(y)
    w = math.radians(90.0 - 69.0 * a - 5.0 * zug)
    s_ = math.cos(w) * d + math.sin(w) * y + np.array([AFQ['mitte'] * a, 0, 0])
    s_ /= np.linalg.norm(s_)
    p['shinR'] = dir_to('shinR', s_)
    v = np.array([-math.sin(w) * d[i] + math.cos(w) * y[i] for i in range(3)])            # Rückseite des Unterschenkels → Rist
    f = s_ + (0.15 + 0.2 * a) * -v * -1.0 if a > 0.3 else s_ + np.array([0, 0, -0.10 * (1 - a / 0.3)])
    p = mob_fuss(p, 'R', f, -v if a > 0.0 else [0, 0, 1.0])
    A_, Z = np.array(joint(p, 'footR')), fk(p, ROOT0)['footR'][1]
    for sd in ('R', 'L'):
        g0 = fk(q0, ROOT0)['hand' + sd]
        g0 = np.array([g0[0][i] + 0.45 * (g0[1][i] - g0[0][i]) for i in range(3)])
        sx = 1 if sd == 'L' else -1
        if sd == 'R':
            p = mob_hand(p, sd, g0, [sx * 0.3, 1.0, 0.0], [0.0, -1.0, 0.0], [0.0, 0.0, -1.0])
            continue
        u = max(0.0, min(1.0, (e - 0.08) / 0.62))
        u = 0.5 - 0.5 * math.cos(math.pi * u)
        ziel = A_ + 0.45 * (np.array(Z) - A_) + np.array([0.05, 0.0, 0.0])
        b = math.sin(math.pi * u)
        g = g0 + u * (ziel - g0) + np.array([0.20 * b, 0.0, 0.10 * b])
        t = math.pi * u
        p = mob_hand(p, sd, g, [1.0, 0.3 * (1 - u) + 0.1, 0.35 * u],
                     [math.sin(t) * 0.9 - 0.25 * u, -math.cos(t), -0.5 * math.sin(t)],
                     [-u, 0.0, -(1.0 - u) - 0.02])
        if u > 0.6:
            p['faustL'] = round(min(0.75, (u - 0.6) * 2.0), 3)
    return p


def afq_keys():
    def k(f, n):
        return 0.5 - 0.5 * math.cos(math.pi * f / n)
    keys = [(f, 'A' if f == 0 else 'U%d' % f, afq_pose(k(f, 36))) for f in range(0, 36, 4)]
    keys += [(36, 'O', afq_pose(1.0)), (120, 'O2', afq_pose(1.0))]
    keys += [(120 + f, 'D%d' % (120 + f), afq_pose(1.0 - k(f, 24))) for f in range(3, 24, 3)]
    return timed(keys, 144)


_AFQ, _AFQ_KEYS = afq_keys()
mv('ex-all-fours-quad-stretch', _AFQ,
   ('Vierfüßlerstand auf der Matte: Hände unter den Schultern, Knie unter den Hüften.',
    {'U20': 'Der rechte Unterschenkel klappt hoch, die linke Hand greift nach hinten zum Fuß; das rechte Knie bleibt am '
            'Boden, die rechte Hand stützt.',
     'O': 'Die linke Hand zieht den rechten Fuß zum Gesäß; halten, Dehnung vorn am Oberschenkel.',
     'D132': 'Langsam lösen, Fuß und Hand zurück auf den Boden.'},
    'Becken gerade.', 'Rumpf dreht.'),
   seq_of(_AFQ_KEYS),
   {'cam': [-2.1, 2.1, 1.05], 'target': [0.0, 0.0, 0.36], 'lens': 32, 'knoechel': (0.05, 0.03)},
   props=[G.matte((0.0, -0.1), 'y')],
   soll={'A': {'knieR': (90, 4), 'ellbogenL': (8, 8)}, 'O': {'knieR': (155, 4), 'becken_quer': (0, 3)}})


# ---------- #3040 Fußkreisen ----------
# Sitz auf dem Stuhl, rechter Knöchel auf dem linken Oberschenkel knapp hinter dem Knie, Fuß frei. Der Fuß läuft auf einem
# Kegel um das Sprunggelenk (Großzehengelenk: Kreis Ø 12 cm), je 3 s zwei Kreise rechtsherum und zwei linksherum.
ANC_W = 20.2


def anc_sitz():
    p = CX['body']((0.0, 0.0, 0.535), 0.0, head=6.0)
    p = CX['ankle_to'](p, 'L', [0.10, -0.43, 0.088], pole=(0.0, -1.0, 0.3))
    K = joint(p, 'shinL')
    p = ankle_adg(p, 'R', joint(p, 'thighR'), [K[0] + 0.065, K[1] + 0.05, K[2] + 0.105], [-1.0, -0.35, 0.15])
    k = joint(p, 'shinR')
    p = mob_hand(p, 'R', [k[0] + 0.01, k[1] + 0.035, k[2] + 0.075], [-1.0, 0.3, 0.0], [0.15, -0.95, -0.3], [0.0, -0.15, -1.0])
    a = joint(p, 'footR')
    g = [a[i] + 0.30 * (k[i] - a[i]) for i in range(3)]
    return mob_hand(p, 'L', [g[0], g[1] - 0.005, g[2] + 0.048], [1.0, 0.3, -0.2], [-0.45, -0.85, -0.25], [0.0, -0.3, -1.0])


ANC_SITZ = anc_sitz()


def anc_pose(phi, amp=1.0):
    """phi: 0 Zehen oben (zum Schienbein), 90 außen, 180 unten, 270 innen."""
    import numpy as np
    p = dict(ANC_SITZ)
    schaft = np.array(joint(p, 'footR')) - np.array(joint(p, 'shinR'))
    schaft /= np.linalg.norm(schaft)
    d0 = np.array([0.22, -1.0, 0.08])
    d0 /= np.linalg.norm(d0)
    hoch = -schaft + (schaft @ d0) * d0
    hoch /= np.linalg.norm(hoch)
    aussen = -np.cross(d0, -hoch)                            # Zehen × Sohle = Innenseite
    a, w = math.radians(phi), math.radians(ANC_W * amp)
    d = math.cos(w) * d0 + math.sin(w) * (math.cos(a) * hoch + math.sin(a) * aussen)
    return mob_fuss(p, 'R', d, -hoch)


def anc_keys():
    keys = [(f, 'A' if f == 0 else 'R%d' % f, anc_pose(f * 10.0)) for f in range(0, 72, 4)]
    keys += [(72, 'W', anc_pose(0.0))] + [(72 + f, 'L%d' % f, anc_pose(-f * 10.0)) for f in range(4, 72, 4)]
    return timed(keys, 144)


_ANC, _ANC_KEYS = anc_keys()
mv('ex-ankle-circles', _ANC,
   ('Sitz auf dem Stuhl, linker Fuß flach; rechter Knöchel über dem linken Knie, Fuß frei; Hände locker auf dem rechten '
    'Knie und Unterschenkel.',
    {'R12': 'Zwei große Kreise nur aus dem Sprunggelenk: Zehen hoch, außen, unten, innen.',
     'L12': 'Dann zwei Kreise in die andere Richtung.'},
    'Unterschenkel.', 'Kreisen aus dem Knie.'),
   seq_of(_ANC_KEYS),
   {'cam': [0.35, -3.0, 0.75], 'target': [0.0, 0.0, 0.66], 'lens': 32}, props=G.stuhl_vorn((0.0, 0.17)),
   soll={'A': {'knieL': (90, 6), 'rumpf': (0, 4)}})
