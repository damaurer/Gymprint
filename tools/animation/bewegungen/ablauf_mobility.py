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


# ---------- #3041 Gesäßdehnung mit Knöchel auf dem Knie ----------
# Gemeinsame Helfer ab hier: aok_arm und aok_bein legen auch die Drehung um die Längsachse fest (Handfläche, Kniescheibe),
# aok_mv setzt die Posen nach mv ein, damit legs_untwisted sie nicht zurückdreht; griffseite lässt diese Arme in Ruhe.
def aok_arm(p, sd, ziel, hand, flaeche, pole, bis=0.45):
    """Arm so, dass der Punkt bei bis (Anteil der Handlänge) auf ziel liegt; hand = Richtung der Finger, flaeche =
    Richtung der Handfläche; Oberarm mit dem Bizeps zur Beuge, Unterarm nimmt die halbe Drehung der Hand."""
    import armdrehung as A
    import numpy as np
    from lib import _blen, _two_bone
    h, f = A._norm(np.array(hand, float)), np.array(flaeche, float)
    W = np.array(ziel, float) - bis * _blen('hand' + sd) * h
    S = np.array(joint(p, 'upperarm' + sd))
    E, W = (np.array(x) for x in _two_bone(list(S), list(W), _blen('upperarm' + sd), _blen('forearm' + sd), list(pole)))
    u, v = A._norm(E - S), A._norm(W - E)
    quer = v - (v @ u) * u
    if np.linalg.norm(quer) < 0.05:
        quer = -np.array(pole, float)
    vorn = -u + (u @ v) * v if np.linalg.norm(u - (u @ v) * v) > 0.05 else quer
    ziel_f = f - (f @ v) * v
    dreh = A._winkel(A._norm(vorn), A._norm(ziel_f), v) if np.linalg.norm(ziel_f) > 0.05 else 0.0
    return dict(p, **{'upperarm' + sd: A._lage('upperarm' + sd, u, quer),
                      'forearm' + sd: A._lage('forearm' + sd, v, A._um(v, dreh / 2, A._norm(vorn))),
                      'hand' + sd: A._lage('hand' + sd, h, f)})


def aok_bein(p, sd, knoechel, pole, fuss=0.0):
    """Bein zum Sprunggelenk knoechel, Knie Richtung pole, Kniescheibe auf der Streckseite; der Fuß steht 90° zum
    Schienbein, fuss = Grad Streckung (Zehen weg vom Schienbein)."""
    import armdrehung as A
    import numpy as np
    from ablauf_lib import turn_about
    from lib import _angles, _blen, _matrix, _two_bone
    H = np.array(joint(p, 'thigh' + sd))
    K, F = (np.array(x) for x in _two_bone(list(H), list(knoechel), _blen('thigh' + sd), _blen('shin' + sd), list(pole)))
    t, s_ = A._norm(K - H), A._norm(F - K)
    vorn = (t @ s_) * t - s_
    if np.linalg.norm(vorn) < 0.05:
        vorn = np.array(pole, float)
    vs = t - (t @ s_) * s_
    p = dict(p, **{'thigh' + sd: A._lage('thigh' + sd, t, vorn),
                   'shin' + sd: A._lage('shin' + sd, s_, vs if np.linalg.norm(vs) > 0.05 else vorn)})
    m = _matrix('shin' + sd, p['shin' + sd])
    p['foot' + sd] = _angles('foot' + sd, m)
    return turn_about(p, ['foot' + sd], [m[i][0] for i in range(3)], fuss) if fuss else p


def aok_mv(slug, poses, spec, seq, cam, props=(), ground='none', soll=None):
    mv(slug, dict(poses), spec, seq, cam, props, ground, soll)
    M['a-' + slug[3:]]['poses'] = dict(poses)
    griffseite.EIGEN.add(slug[3:])


def aok_halten(at, ein=36, halt=84, aus=24):
    """Einnehmen, Halten, Lösen: at(u) mit u von 0 bis 1; Zwischenposen etwa alle 6 Bilder."""
    keys = [(f, 'A' if f == 0 else 'U%d' % f, at(0.5 - 0.5 * math.cos(math.pi * f / ein))) for f in range(0, ein - 2, 6)]
    keys += [(ein, 'O', at(1.0)), (ein + halt, 'O2', at(1.0))]
    t0 = ein + halt
    keys += [(t0 + f, 'D%d' % (t0 + f), at(0.5 + 0.5 * math.cos(math.pi * f / aus))) for f in range(6, aus - 2, 6)]
    return timed(keys, t0 + aus)


AOK_ZUG = 0.38                            # Weg des linken Knies zur Brust


def aok_pose(base, u):
    """u = 0 linker Fuß am Boden, 1 linkes Knie 20 cm näher an der Brust; das Knie bleibt 90° gebeugt. Die Hände liegen
    anfangs seitlich am linken Oberschenkel und schließen sich beim Ziehen dahinter."""
    import numpy as np
    from ablauf_lib import turn
    p = CF['cf_sit'](base, 0.0)
    y0 = joint(p, 'shinL')[1]
    beine = ['thighL', 'shinL', 'footL']

    def auf(d):
        return turn(p, beine, d, 'x')
    vz = 1 if joint(auf(5.0), 'shinL')[1] > y0 else -1
    d = _bis(lambda x: joint(auf(vz * x), 'shinL')[1] - y0 - AOK_ZUG * u, 0.0, 60.0)
    p = auf(vz * d)
    H, K = np.array(joint(p, 'thighL')), np.array(joint(p, 'shinL'))
    t = (K - H) / np.linalg.norm(K - H)
    hinten = np.cross([1.0, 0, 0], t)
    if hinten[2] > 0 and hinten[1] > 0:
        hinten = -hinten
    p = aok_bein(p, 'R', K - 0.045 * t + 0.105 * (-hinten) + np.array([0.035, 0, 0]), (-1.0, -0.35, 0.10), 10.0)
    for sd, sx in (('L', 1), ('R', -1)):
        S = np.array(joint(p, 'upperarm' + sd))

        def griff(w):
            """Hand um w Grad um den Oberschenkel gelegt: 0 seitlich, 90 dahinter."""
            w = math.radians(w)
            n = np.array([sx * math.cos(w), 0, 0]) + math.sin(w) * hinten
            tang = np.array([-sx * math.sin(w), 0, 0]) + math.cos(w) * hinten
            ziel = H + (0.34 + (0.08 + 0.02 * sx) * u) * np.linalg.norm(K - H) * t + (0.088 + 0.006 * (1 + sx) * u) * n
            return ziel, tang + 0.35 * t, -n

        def weit(w):
            ziel, h, _ = griff(w)
            return float(np.linalg.norm(ziel - 0.45 * 0.161 * h / np.linalg.norm(h) - S)) - 0.530
        w = 78.0 if weit(78.0) < 0 else _bis(weit, -60.0, 78.0)      # so weit herum, wie der Arm reicht
        p = aok_arm(p, sd, *griff(w), (sx * 1.0, 0.0, -0.25))
    return p


def aok_poses():
    base = CF['cf_base']()
    poses, seq = aok_halten(lambda u: aok_pose(base, u))
    return poses, seq, base


_AOK, _AOK_SEQ, _AOK_B = aok_poses()
aok_mv('ex-ankle-on-the-knee', _AOK,
       ('Rückenlage auf der Matte, linkes Knie 90°, Fuß flach; das rechte Sprunggelenk liegt auf dem linken Knie, das '
        'rechte Knie zeigt nach außen; Hände seitlich am linken Oberschenkel.',
        {'U18': 'Linker Fuß hebt sich, die Hände greifen hinter den linken Oberschenkel.',
         'O': 'Linkes Knie 38 cm näher an der Brust, Dehnung im rechten Gesäß; halten.',
         'D132': 'Langsam zurück, bis der linke Fuß wieder steht.'},
        'Kopf und Schultern am Boden, linkes Knie 90°.', 'Kopf heben.'),
       seq_of(_AOK_SEQ), {'cam': [-2.5, -1.3, 1.05], 'target': [0.0, -0.15, 0.30], 'lens': 40},
       props=[CF['mat'](_AOK_B)],
       soll={'A': {'knieL': (90, 3)}, 'O': {'knieL': (90, 3)},
             'Weg': {'knieL': ('A', 'O', (None, -38, None))}})


# ---------- #3042 Fußgelenkrollen ----------
# Sitz auf dem Stuhl (Sitz 45 cm), das rechte Sprunggelenk liegt auf dem linken Knie, der Fuß ragt frei darüber hinaus.
# Der Fuß kreist um das Sprunggelenk (Fußspitze auf einem Kreis von 12 cm): Zehen hoch (zum Schienbein), außen, unten, innen.
def akr_standbein(p, sd):
    """Fuß im Sitz flach am Boden (Sprunggelenk 8,8 cm), Knie 90°; Hüfte und Fußabstand bleiben."""
    import sitzfuss
    p = sitzfuss.bein(p, fk(p, ROOT0), sd)
    return aok_bein(p, sd, joint(p, 'foot' + sd), (0.0, -1.0, 0.0))


def akr_sitz():
    import numpy as np
    p = akr_standbein(CX['seated_upright'](0.45, 0.12, 4.0), 'L')
    K = np.array(joint(p, 'shinL'))
    p['footL'] = dir_to('footL', [0.0, -math.cos(math.radians(8.5)), -math.sin(math.radians(8.5))])
    p = aok_bein(p, 'R', K + np.array([0.075, 0.075, 0.105]), (-1.0, -0.55, 0.05), 12.0)
    KR = np.array(joint(p, 'shinR'))
    F = np.array(joint(p, 'footR'))
    s_ = (F - KR) / np.linalg.norm(F - KR)
    p = aok_arm(p, 'R', KR + np.array([0.05, 0.04, 0.058]), (-0.25, -1.0, -0.15), (0.0, 0.0, -1.0), (-1.0, 0.4, -0.2))
    oben = np.array([0.0, 0.0, 1.0]) - s_[2] * s_
    return aok_arm(p, 'L', KR + 0.76 * (F - KR) + 0.055 * oben, -0.45 * s_ + np.array([0.0, -1.0, -0.2]), -oben, (1.0, 0.5, -0.3))


def akr_poses():
    from ablauf_lib import turn_about
    from lib import _matrix
    ruhe = akr_sitz()
    m = _matrix('shinR', ruhe['shinR'])
    quer, hoch = [r[0] for r in m], [r[2] for r in m]     # Achsen des Fußes: nach innen, entlang des Schienbeins
    a = math.degrees(math.asin(0.06 / 0.21))              # Fußspitze 21 cm vor dem Sprunggelenk

    def at(phi):
        w = math.radians(phi)
        return turn_about(turn_about(ruhe, ['footR'], quer, -a * math.cos(w)), ['footR'], hoch, -a * math.sin(w))

    def weg(t):
        """0 → 720 Grad in 72 Bildern, am Anfang und Ende 9 Bilder weich."""
        b, T = 9.0, 72.0
        v = 720.0 / (T - b)
        return v * t * t / (2 * b) if t < b else 720.0 - v * (T - t) ** 2 / (2 * b) if t > T - b else v * (t - b / 2)
    keys = [(f, 'A' if f == 0 else 'R%d' % f, at(weg(f))) for f in range(0, 72, 4)]
    keys += [(72 + f, 'L%d' % f, at(-weg(f))) for f in range(0, 72, 4)]
    return timed(keys, 144)


_AKR, _AKR_SEQ = akr_poses()
aok_mv('ex-ankle-roll', _AKR,
       ('Aufrechter Sitz auf dem Stuhl, linker Fuß flach; das rechte Sprunggelenk liegt auf dem linken Knie, der Fuß ist '
        'frei. Rechte Hand auf dem rechten Knie, linke Hand hält den Unterschenkel.',
        {'R20': 'Zwei große Kreise rechtsherum nur aus dem Sprunggelenk: Zehen hoch, außen, unten, innen.',
         'L20': 'Zwei Kreise linksherum.'},
        'Unterschenkel, Knie, Rumpf.', 'Kreisen aus dem Knie.'),
       seq_of(_AKR_SEQ), {'cam': [0.95, -2.4, 0.95], 'target': [0.0, -0.1, 0.70], 'lens': 45},
       props=G.stuhl_vorn((0.0, 0.17)), soll={'A': {'knieL': (90, 4), 'rumpf': (4, 4)}})


# ---------- #3043 Schienbeinmuskel auf der Faszienrolle ----------
# Vierfüßlerstand auf den Händen, Rolle (Ø 14 cm, 33 cm lang) quer unter der Außenseite des rechten Schienbeins, das linke
# Bein liegt darüber gekreuzt. Der Körper schiebt sich 50 cm nach hinten, die Rolle rollt dabei halb so weit mit: Sie
# wandert am Schienbein 25 cm vom Knöchel bis unter das Knie. Die Hände bleiben stehen, die Arme schwenken gestreckt.
ATS_R = 0.07
ATS_KZ = 2 * ATS_R + 0.050                # Kniegelenk über dem Boden: Rolle und Schienbein


def ats_pose(u):
    import numpy as np
    from ablauf_lib import body, turn_about
    from lib import _blen
    y = 0.50 * u
    knie = np.array([-0.10, y, ATS_KZ])
    v = math.radians(8.0)
    hip = (0.0, y - 0.449 * math.sin(v), ATS_KZ + 0.449 * math.cos(v))
    haende = {sd: np.array([sx * 0.19, -0.30, 0.033]) for sd, sx in (('L', 1), ('R', -1))}
    arm = _blen('upperarmR') + _blen('forearmR') - 2e-4

    def rumpf(lean):
        return body(hip, lean, head=lean - 8.0)

    def lang(lean):
        return float(np.linalg.norm(np.array(joint(rumpf(lean), 'upperarmR')) - haende['R'])) - arm
    p = rumpf(_bis(lang, 118.0, 80.0))
    hr, hl = np.array(joint(p, 'thighR')), np.array(joint(p, 'thighL'))
    s_ = np.array([0.055, 0.397, 0.0])
    p = aok_bein(p, 'R', knie + s_, knie - hr, 62.0)
    achse = [float(x) for x in s_]
    p = turn_about(p, ['shinR', 'footR'], achse, ATS_DREH)              # Außenseite zur Rolle
    kl = np.array([0.085, y + 0.01, ATS_KZ + 0.035])
    p = aok_bein(p, 'L', kl + np.array([-0.125, 0.365, 0.095]), kl - hl, 55.0)
    for sd, sx in (('L', 1), ('R', -1)):
        p = aok_arm(p, sd, haende[sd], (0.0, -1.0, -0.12), (0.0, 0.0, -1.0), (sx * 0.4, 1.0, 0.0), bis=0.0)
    return dict(p, ROx=-0.075, ROy=round(y / 2 + 0.33, 4), ROz=ATS_R)


ATS_DREH = 25.0


def ats_poses():
    keys = [(f, 'A' if f == 0 else 'U%d' % f if f < 48 else 'O' if f == 48 else 'D%d' % f,
             ats_pose(0.5 - 0.5 * math.cos(math.pi * f / 48.0))) for f in range(0, 96, 6)]
    return timed(keys, 96)


_ATS, _ATS_SEQ = ats_poses()
aok_mv('ex-anterior-tibialis-smr', _ATS,
       ('Vierfüßlerstand auf den Händen, Knie frei; Faszienrolle quer unter der Außenseite des rechten Schienbeins knapp '
        'über dem Knöchel, linkes Bein darüber gekreuzt.',
        {'U24': 'Körper schiebt sich nach hinten, die Rolle wandert am Schienbein zum Knie.',
         'O': 'Rolle unter dem Knie.',
         'D72': 'Zurück, bis die Rolle wieder über dem Knöchel liegt.'},
        'Rumpf fest, Arme gestreckt, Hände am Platz.', 'Rollen über Gelenke oder Knochen.'),
       seq_of(_ATS_SEQ), {'cam': [-2.7, -0.75, 0.75], 'target': [0.0, 0.0, 0.40], 'lens': 40},
       ground='clamp', props=[dict(G.rohr({'at': 'p:RO', 'off': [-0.165, 0, 0]}, {'at': 'p:RO', 'off': [0.165, 0, 0]}, ATS_R, '#1B1D22'))],
       soll={'A': {'ellbogenR': (2, 4)}, 'O': {'ellbogenR': (2, 4)},
             'Weg': {'knieR': ('A', 'O', (0, -50, 0))}})


# ---------- #3044 Armkreisen ----------
# Stand hüftbreit, Arme gestreckt seitlich. Die Hände laufen auf Kreisen in der Seitenebene um die waagrechte Armlage,
# vorwärts (oben, vorn, unten, hinten): 4 Kreise mit 15 cm in 2 s, dann 4 Kreise mit 1 je Sekunde, die bis 50 cm wachsen;
# der letzte wird wieder klein, damit der Clip ohne Sprung von vorn beginnt.
def amk_arm(p, sd, r, w):
    import numpy as np
    from lib import _blen
    sx = 1 if sd == 'L' else -1
    lang = _blen('upperarm' + sd) + _blen('forearm' + sd) + 0.45 * _blen('hand' + sd) - 1e-4
    S = np.array(joint(p, 'upperarm' + sd))
    q = np.array([0.0, -r * math.sin(w), r * math.cos(w)])
    d = np.array([sx * math.sqrt(lang ** 2 - r * r), q[1], q[2]])
    return aok_arm(p, sd, S + d, d, (0.0, 0.0, -1.0), (0.0, 0.6, -1.0))


def amk_poses():
    stand = SR['srh_stand']()

    def at(f):
        if f < 48:
            r, w = 0.075, 2 * math.pi * f / 12.0
        else:
            r = 0.075 + 0.175 * (0.5 - 0.5 * math.cos(math.pi * ((f - 48) / 66.0 if f < 114 else (144 - f) / 30.0)))
            # von 2 auf 1 Kreis je Sekunde gleitend, am Ende zurück; zusammen 4 Kreise
            t = (f - 48) / 96.0
            w = 2 * math.pi * (4 * t + 0.32 * math.sin(2 * math.pi * t) + 0.16 * math.sin(4 * math.pi * t))
        p = stand
        for sd in 'LR':
            p = amk_arm(p, sd, r, w)
        return p
    keys = [(f, 'A' if f == 0 else 'K%d' % f, at(f)) for f in list(range(0, 48, 2)) + list(range(48, 144, 3))]
    return timed(keys, 144)


_AMK, _AMK_SEQ = amk_poses()
aok_mv('ex-arm-circles', _AMK,
       ('Stand, Füße hüftbreit, Knie locker, Rumpf aufrecht; Arme gestreckt seitlich auf Schulterhöhe, Handflächen unten.',
        {'K12': 'Kleine Kreise vorwärts, 15 cm Durchmesser, 2 je Sekunde.',
         'K114': 'Die Kreise werden größer, bis 50 cm Durchmesser, 1 je Sekunde.'},
        'Rumpf, Kopf, Ellbogen gestreckt.', 'Arme sinken; Oberkörper schwingt.'),
       seq_of(_AMK_SEQ), {'cam': [-2.4, -2.4, 1.40], 'target': [0.0, 0.0, 0.92], 'lens': 50},
       soll={'A': {'ellbogenR': (0, 3), 'rumpf': (0, 3)}, 'K114': {'ellbogenR': (0, 3), 'ellbogenL': (0, 3)}})


# ---------- #3045 Nackendehnung mit den Händen am Hinterkopf ----------
# Aufrechter Sitz auf dem Stuhl; Hände verschränkt am Hinterkopf. Der Nacken beugt, das Kinn sinkt zur Brust; Hände und
# Kopf gehen starr zusammen, die Ellbogen kommen dabei nach vorn unten.
BNS_HAND = (0.028, 0.152, 1.625)          # Griffmitte am Hinterkopf in der Ruhepose (links, hinten, hoch)


def bns_pose(u, hals=22.0, kopf=48.0):
    import numpy as np
    from ablauf_lib import carried, turn
    from lib import _matrix
    p = CX['seated_upright'](0.45, 0.12, 4.0)
    p = turn(turn(p, ['neck'], hals * u, 'x'), ['head'], kopf * u, 'x')
    m = np.array(_matrix('head', p['head']))
    for sd, sx in (('L', 1), ('R', -1)):
        ziel = carried(p, 'head', [sx * BNS_HAND[0], BNS_HAND[1] + (0.014 if sd == 'L' else 0.0), BNS_HAND[2]])
        p = aok_arm(p, sd, ziel, m @ np.array([-sx * 1.0, 0.12, 0.45]), m @ np.array([0.0, -1.0, 0.0]),
                    (sx * 1.0, -0.40 - 0.4 * u, -0.10 - 0.5 * u))
    return p


_BNS, _BNS_SEQ = aok_halten(bns_pose)
aok_mv('ex-back-neck-stretch', _BNS,
       ('Aufrechter Sitz auf dem Stuhl, Füße flach; Hände hinter dem Kopf verschränkt, Ellbogen seitlich.',
        {'U18': 'Kinn sinkt zur Brust.',
         'O': 'Hände ziehen sanft weiter, Dehnung hinten im Nacken; halten.',
         'D132': 'Langsam aufrichten.'},
        'Rücken aufrecht, Becken, Füße.', 'Rundrücken.'),
       seq_of(_BNS_SEQ), {'cam': [-2.6, -0.45, 1.20], 'target': [0.0, -0.12, 0.72], 'lens': 48},
       props=G.stuhl_vorn((0.0, 0.17)), soll={'A': {'knieL': (90, 4), 'rumpf': (4, 4)}, 'O': {'rumpf': (4, 4)}})


# ---------- #3046 Armkreisen rückwärts ----------
# Arme gestreckt zur Seite, Hände auf Schulterhöhe. Rückwärts: oben nach hinten, unten nach vorn. 6,0 s: vier kleine
# Kreise (Ø 15 cm) in 2,0 s, dann vier Kreise in 4,0 s; der Durchmesser wächst bis 50 cm und geht im letzten Kreis für
# den Schleifenanschluss zurück.
BAC_KLEIN, BAC_GROSS = 0.075, 0.25


def bac_kreis(f):
    """(Winkel, Halbmesser) beim Bild f: 0 = oben, 90 = hinten."""
    if f <= 48:
        return 30.0 * f, BAC_KLEIN
    u = (f - 48) / 96.0
    g = min(1.0, u / 0.78) if u <= 0.78 else 0.5 + 0.5 * math.cos(math.pi * (u - 0.78) / 0.22)
    return 15.0 * (f - 48), BAC_KLEIN + (BAC_GROSS - BAC_KLEIN) * g


def bac_pose(w, r, richtung=1):
    """Arme gestreckt seitlich, Griffmitte auf einem Kreis (Halbmesser r) in der Seitenebene; richtung +1 rückwärts."""
    import numpy as np
    p = SR['srh_stand']()
    for sd, sx in (('L', 1), ('R', -1)):
        n = CA['_arm_len'](sd)
        y, z = richtung * r * math.sin(math.radians(w)), r * math.cos(math.radians(w))
        d = np.array([sx * math.sqrt(n * n - r * r), y, z]) / n
        q = np.array([0.0, 0.0, -1.0]) + d[2] * d
        p = SR['srh_arm'](p, sd, d, q / np.linalg.norm(q))
    return p


def bac_keys(richtung=1):
    bilder = list(range(0, 48, 2)) + list(range(48, 144, 3))
    return timed([(f, 'A' if f == 0 else 'K%d' % f, bac_pose(*bac_kreis(f), richtung)) for f in bilder], 144)


_BAC, _BAC_KEYS = bac_keys()
mv('ex-backward-arm-circles', _BAC,
   ('Stand, Füße hüftbreit (Fersen 25 cm), Knie locker, Rumpf aufrecht; Arme gestreckt seitlich auf Schulterhöhe, '
    'Handflächen nach unten.',
    {'K12': 'Kleine Kreise (15 cm): oben nach hinten, unten nach vorn, 2 je Sekunde.',
     'K123': 'Die Kreise wachsen bis 50 cm Durchmesser, 1 je Sekunde.'},
    'Rumpf, Kopf.',
    'Arme sinken; Oberkörper schwingt.'),
   seq_of(_BAC_KEYS), {'cam': [-2.5, -2.5, 1.40], 'target': [0.0, 0.0, 1.10], 'lens': 32},
   soll={'A': {'ellbogenR': (0, 3), 'ellbogenL': (0, 3), 'rumpf': (0, 3)},
         'K120': {'griffR': {'xyz': (-73, None, 166), 'tol': 5}}, 'K132': {'ellbogenR': (0, 3)}})


# ---------- #3047 Balance-Board ----------
# Rundes Brett Ø 40 cm, 2 cm dick, auf einer Halbkugel Ø 15 cm, 6 cm hoch (baelle-rollen.md). Füße 22 cm, Knie 15°.
# Anfang: die linke Kante liegt auf; aufrichten, 4,5 s ausgleichen (bis 5° nach links und rechts), wieder ablegen. Die
# Halbkugel rollt, ohne zu rutschen.
BBO_R = (0.075 ** 2 + 0.06 ** 2) / 0.12          # Kugelhalbmesser der 6 cm hohen Kappe Ø 15 cm
BBO_RAND, BBO_X, BBO_Y = 0.20, 0.11, 0.055       # Brettrand, Füße links und rechts, Sprunggelenk hinter der Brettmitte
BBO_N = 12                                       # Scheiben, aus denen die Halbkugel besteht


def bbo_kante():
    """Kippwinkel, bei dem die Unterkante des Bretts den Boden berührt."""
    lo, hi = 5.0, 30.0
    for _ in range(40):
        a = math.radians((lo + hi) / 2)
        if BBO_R + (0.06 - BBO_R) * math.cos(a) - BBO_RAND * math.sin(a) > 0.0:
            lo = math.degrees(a)
        else:
            hi = math.degrees(a)
    return lo


BBO_AUF = bbo_kante()


def bbo_punkt(a, x, h):
    """Punkt des Bretts (x nach links, h über dem tiefsten Punkt der Kugel) beim Kippwinkel a (links tiefer positiv)."""
    r = math.radians(a)
    return [BBO_R * r + x * math.cos(r) + (h - BBO_R) * math.sin(r), BBO_R + (h - BBO_R) * math.cos(r) - x * math.sin(r)]


def bbo_pose(a):
    import messung
    from ablauf_lib import ankle_to, body, turn
    tief = 'L' if a >= 0 else 'R'
    knie = max(4.0, 15.0 - 1.3 * abs(a))
    lo, hi = 0.75, 1.10
    for _ in range(40):
        z = (lo + hi) / 2
        p = body((BBO_R * math.radians(a), 0.0, z), 0.0, head=0.0)
        for sd, sx in (('L', 1), ('R', -1)):
            x, h = bbo_punkt(a, sx * BBO_X, 0.08 + 0.088)
            p = ankle_to(p, sd, [x, BBO_Y, h], pole=(0.0, -1.0, 0.0))
            p['foot' + sd] = dir_to('foot' + sd, [0.0, -math.cos(math.radians(8.5)), -math.sin(math.radians(8.5))])
            p = turn(p, ['foot' + sd], a, 'y')
        if messung.winkel(p, ROOT0)[0]['knie' + tief] > knie:
            lo = z
        else:
            hi = z
    for sd, sx in (('L', 1), ('R', -1)):          # Arme leicht seitlich, auf der steigenden Seite etwas tiefer
        w = math.radians(30.0 + sx * 0.9 * max(-10.0, min(10.0, a)))
        p = SR['srh_arm'](p, sd, [sx * math.sin(w), -0.12, -math.cos(w)], [-sx * math.cos(w), 0.0, -math.sin(w)])
    for i in range(BBO_N + 1):
        x, h = bbo_punkt(a, 0.0, 0.06 * i / BBO_N)
        p.update({'BB%dx' % i: x, 'BB%dy' % i: 0.0, 'BB%dz' % i: h})
    x, h = bbo_punkt(a, 0.0, 0.08)
    return dict(p, BBTx=x, BBTy=0.0, BBTz=h)


BBO_WEG = ((0, BBO_AUF), (24, -5.0), (41, 4.0), (58, -4.5), (74, 3.0), (90, -5.0), (106, 4.0), (120, -4.0), (144, BBO_AUF))


def bbo_winkel(f):
    for (f0, a0), (f1, a1) in zip(BBO_WEG, BBO_WEG[1:]):
        if f <= f1:
            return a0 + (a1 - a0) * (0.5 - 0.5 * math.cos(math.pi * (f - f0) / (f1 - f0)))


def bbo_props():
    out = [dict(G.rohr('p:BB%d' % BBO_N, 'p:BBT', BBO_RAND, G.HOLZ), frei=True)]
    for i in range(BBO_N):
        h = 0.06 * (i + 0.5) / BBO_N
        out.append(dict(G.rohr('p:BB%d' % i, 'p:BB%d' % (i + 1), math.sqrt(BBO_R ** 2 - (BBO_R - h) ** 2), G.NEUTRAL),
                        frei=True))
    return out


_BBO, _BBO_KEYS = timed([(f, 'A' if f == 0 else 'K%d' % f, bbo_pose(bbo_winkel(f))) for f in range(0, 144, 4)], 144)
mv('ex-balance-board', _BBO,
   ('Stand auf dem runden Balance-Board (Ø 40 cm), Füße 22 cm auseinander, Knie 15°; die linke Kante liegt am Boden, '
    'Arme leicht seitlich.',
    {'K24': 'Aufrichten: Das Brett kommt in die Waage, die Kante löst sich vom Boden.',
     'K92': 'Ausgleichen: Das Brett kippt bis 5° nach links und rechts, Sprunggelenke und Knie gleichen aus.'},
    'Oberkörper aufrecht, Blick nach vorn.',
    'Kante setzt dauerhaft auf.'),
   seq_of(_BBO_KEYS), {'cam': [0.0, -3.6, 0.80], 'target': [0.0, 0.0, 0.85], 'lens': 32}, props=bbo_props(),
   soll={'A': {'rumpf': (0, 3)}, 'K92': {'rumpf': (0, 3), 'fussabstand': (22, 2)}})


# ---------- #3048 Sprunggelenk-Mobilisation mit Widerstandsband ----------
# Halbkniestand, rechtes Knie auf der Matte, linker Fuß flach vorn. Das Knie schiebt vom Sprunggelenk aus 10 cm über die
# Zehenspitzen; Becken auf den Kreisen um beide Knie. Band am Pfosten hinten (10 cm hoch) vorn um das Sprunggelenk.
BAM_ANK, BAM_KNIE = (0.09, -0.36, 0.088), (-0.09, 0.0, 0.06)
BAM_WINKEL = 46.0                                # Schienbein nach vorn: Knie 10 cm vor den Zehenspitzen
BAM_PFOSTEN = (0.09, 1.10)


def bam_arm(p, sd, griff, pole, richtung, flaeche):
    """Arm mit vorgegebener Hand: Griffmitte bei griff (Welt), Hand in richtung, Handfläche nach flaeche, Ellbogen
    Richtung pole. Anders als arm_exact bleibt die Griffmitte auch bei abgewinkelter Hand am Ziel."""
    import armdrehung as AD
    import numpy as np
    from lib import _two_bone
    d = np.array(richtung, float) / np.linalg.norm(richtung)
    S = joint(p, 'upperarm' + sd)
    ziel = [griff[i] - 0.45 * CX['_blen']('hand' + sd) * d[i] for i in range(3)]
    E, W = _two_bone(S, ziel, CX['_blen']('upperarm' + sd), CX['_blen']('forearm' + sd), list(pole))
    return dict(p, **{'upperarm' + sd: dir_to('upperarm' + sd, [E[i] - S[i] for i in range(3)]),
                      'forearm' + sd: dir_to('forearm' + sd, [W[i] - E[i] for i in range(3)]),
                      'hand' + sd: AD._lage('hand' + sd, d, np.array(flaeche, float))})


def bam_pose(d):
    import numpy as np
    from ablauf_lib import body
    thigh, shin = CX['_blen']('thighL'), CX['_blen']('shinL')
    r = math.radians(d)
    k = np.array([BAM_ANK[1] - shin * math.sin(r), BAM_ANK[2] + shin * math.cos(r)])   # linkes Knie (y, z)
    b = np.array(BAM_KNIE[1:])
    v = b - k
    m, n = (k + b) / 2, np.linalg.norm(v)
    q = np.array([-v[1], v[0]]) / n
    q = q if q[1] > 0 else -q
    hy, hz = m + math.sqrt(thigh ** 2 - n * n / 4) * q
    p = body((0.0, float(hy), float(hz)), 4.0, head=0.0)
    h = joint(p, 'thighR')
    p['thighR'] = dir_to('thighR', [BAM_KNIE[i] - h[i] for i in range(3)])
    p['shinR'] = dir_to('shinR', [0.0, 1.0, 0.0])
    p['footR'] = dir_to('footR', [0.0, 1.0, -0.12])
    h, K = joint(p, 'thighL'), [BAM_ANK[0], float(k[0]), float(k[1])]
    p['thighL'] = dir_to('thighL', [K[i] - h[i] for i in range(3)])
    K = joint(p, 'shinL')
    p['shinL'] = dir_to('shinL', [BAM_ANK[i] - K[i] for i in range(3)])
    p['footL'] = dir_to('footL', [0.0, -math.cos(math.radians(8.5)), -math.sin(math.radians(8.5))])
    t = [h[i] - K[i] for i in range(3)]
    lt = math.sqrt(sum(x * x for x in t))
    u = np.array(t) / lt                          # Knie → Hüfte
    oben = np.cross(u, [1.0, 0.0, 0.0])
    oben = oben if oben[2] > 0 else -oben
    for sd, sx in (('L', 1), ('R', -1)):          # Hände flach auf dem Oberschenkel gleich hinter dem Knie
        g = np.array(K) + (0.10 if sd == 'L' else 0.05) * u + BAM_HAND * oben + sx * 0.035 * np.array([1.0, 0, 0])
        p = bam_arm(p, sd, list(g), [sx * 0.8, 0.5, -0.4], -u + np.array([-sx * 0.45, 0.0, 0.0]), -oben)
    return p


BAM_HAND = 0.055                                 # Handmitte über der Achse des Oberschenkels


def bam_props():
    from ablauf_lib import rest_of
    p = bam_pose(0.0)
    a = joint(p, 'footL')
    farbe = SR['BFB_BAND']
    pt = [on('shinL', rest_of(p, 'shinL', [a[0] + 0.048 * math.sin(w), a[1] - 0.055 * math.cos(w), a[2] + 0.055]))
          for w in (math.radians(d) for d in (-90, -60, -30, 0, 30, 60, 90))]
    x, y = BAM_PFOSTEN
    out = SR['aro_pfosten'](x, y, 1.20) + [G.matte((0.0, -0.05), laengs='y'),
                                          G.rohr([x, y, 0.088], [x, y, 0.112], 0.044, farbe)]
    out += [dict(G.rohr(u, v, 0.009, farbe), frei=True) for u, v in zip(pt, pt[1:])]
    return out + [dict(G.rohr([x - 0.044, y, 0.10], pt[0], 0.009, farbe), frei=True),
                  dict(G.rohr([x + 0.044, y, 0.10], pt[-1], 0.009, farbe), frei=True)]


def bam_halten(at, hin=36, halt=84, zurueck=24):
    """Einnehmen, Halten, Lösen als dichte Posen: [(Bild, Name, Pose)] über 6 s."""
    n = hin + halt
    keys = [(f, 'A' if f == 0 else 'U%d' % f, at(0.5 - 0.5 * math.cos(math.pi * f / hin))) for f in range(0, hin, 6)]
    keys += [(hin, 'O', at(1.0)), (n, 'O2', at(1.0))]
    keys += [(n + f, 'D%d' % (n + f), at(0.5 + 0.5 * math.cos(math.pi * f / zurueck))) for f in range(6, zurueck, 6)]
    return timed(keys, n + zurueck)


_BAM, _BAM_KEYS = bam_halten(lambda e: bam_pose(BAM_WINKEL * e))
mv('ex-banded-ankle-mobility', _BAM,
   ('Halbkniestand: linker Fuß flach vorn, rechtes Knie auf der Matte, Hände auf dem linken Oberschenkel; Band 10 cm '
    'hoch hinten am Pfosten, vorn um das linke Sprunggelenk.',
    {'O': 'Das linke Knie schiebt über die Zehen nach vorn, 10 cm vor die Zehenspitzen; Ferse am Boden, halten.',
     'D132': 'Langsam zurück, Knie über dem Sprunggelenk.'},
    'Linke Ferse am Boden, rechtes Knie auf der Matte, Rumpf.',
    'Ferse hebt.'),
   seq_of(_BAM_KEYS), {'cam': [-3.0, -0.10, 0.50], 'target': [0.0, -0.05, 0.50], 'lens': 40}, props=bam_props(),
   soll={'O': {'knoechelL': {'xyz': (9, 36, 8.8), 'tol': 1}, 'rumpf': (4, 3)},
         'A': {'knoechelL': {'xyz': (9, 36, 8.8), 'tol': 1}}})


# ---------- #3049 Schulter-Drills mit Widerstandsband ----------
# Rücken zum Pfosten (1 m), Band auf 100 cm. Der rechte Arm bleibt gestreckt und führt den Neutralgriff im Halbkreis von
# der Hüfte über vorn bis über den Kopf. Der Pfosten steht 40 cm rechts, damit das Band frei am Körper vorbeiläuft.
BSD_PFOSTEN, BSD_WEG = (-0.40, 1.0), (-4.0, 172.0)


def bsd_pose(e):
    w = math.radians(BSD_WEG[0] + (BSD_WEG[1] - BSD_WEG[0]) * e)
    p = SR['srh_stand']()
    lift = math.radians(6.0 + 14.0 * max(0.0, (e - 0.4) / 0.6))
    p['clavR'] = dir_to('clavR', [-math.cos(lift), 0.06, math.sin(lift)])
    ab = 0.13 * (1 - e) + 0.04 * e
    p = SR['srh_arm'](p, 'R', [-ab, -math.sin(w), -math.cos(w)], [1.0, 0.0, 0.0])
    return SR['srh_arm'](p, 'L', [0.10, 0.0, -1.0], [-1.0, 0.0, 0.0])


def bsd_props():
    x, y = BSD_PFOSTEN
    steg, enden = SR['band_faust']('R')
    f = SR['BFB_BAND']
    return SR['aro_pfosten'](x, y) + [G.rohr([x, y, 0.988], [x, y, 1.012], 0.044, f), steg] + [
        dict(G.rohr([x, y - 0.04, 1.0 + dz], p, 0.008, f), frei=True) for dz, p in zip((-0.008, 0.008), enden)]


_BSD, _BSD_KEYS = _updown(bsd_pose, 48, 0, 48)
mv('ex-banded-shoulder-drills', _BSD,
   ('Stand hüftbreit 1 m vor dem Pfosten, Rücken dazu, Band dort auf 100 cm; rechte Hand hält das Band im Neutralgriff '
    'neben der Hüfte, Arm gestreckt, linker Arm hängt.',
    {'U20': 'Der gestreckte Arm hebt nach vorn.',
     'O': 'Arm über dem Kopf, das Band zieht nach hinten.',
     'D91': 'Auf demselben Weg zurück.'},
    'Rumpf, Rippen unten.',
    'Hohlkreuz.'),
   seq_of(_BSD_KEYS), {'cam': [-3.4, -0.6, 1.40], 'target': [0.0, 0.25, 1.05], 'lens': 32}, props=bsd_props(),
   soll={'A': {'ellbogenR': (0, 3), 'rumpf': (0, 3)}, 'O': {'ellbogenR': (0, 3), 'rumpf': (0, 3)}})


# ---------- #3050 Brustdehnung mit Händen hinter dem Kopf ----------
# Finger am Hinterkopf verschränkt, Schultern anfangs vorgezogen. Die Ellbogen schwenken von schräg vorn, so weit der
# Helm die Unterarme vorbeilässt, nach außen bis hinter die Kopfebene; die Schulterblätter ziehen zusammen.
BHC_POL = (62.0, 112.0)                          # Ellbogen: Schwenk (0 = vorn, 90 = seitlich)
BHC_BLATT = (-14.0, 18.0)                        # Schulterblätter vorgezogen, zusammen


def bhc_hand(p, sd):
    h0, h1 = fk(p, ROOT0)['head']
    sx = 1 if sd == 'L' else -1
    return [h0[0] + sx * BHC_HAND[0], h0[1] + BHC_HAND[1], h0[2] + BHC_HAND[2]]


BHC_HAND = (0.05, 0.160, 0.07)                   # Handmitten gegen das Kopfgelenk: außen, hinten, oben


def bhc_pose(e):
    p = SR['srh_stand']()
    p = HP['retract'](p, BHC_BLATT[0] + (BHC_BLATT[1] - BHC_BLATT[0]) * e)
    for sd, sx in (('L', 1), ('R', -1)):
        w = math.radians(BHC_POL[0] + (BHC_POL[1] - BHC_POL[0]) * e)
        p = bam_arm(p, sd, bhc_hand(p, sd), [sx * math.sin(w), -math.cos(w), 0.25], [-sx * 0.95, 0.15, 0.28],
                     [0.0, -1.0, 0.0])
    return p


_BHC, _BHC_KEYS = bam_halten(bhc_pose)
mv('ex-behind-head-chest-stretch', _BHC,
   ('Stand, Füße hüftbreit, Knie locker, Rumpf aufrecht; Finger am Hinterkopf verschränkt, Ellbogen schräg nach vorn außen.',
    {'O': 'Die Ellbogen öffnen sich nach außen und hinten bis hinter die Kopfebene, Schulterblätter zusammen; halten.',
     'D132': 'Langsam zurück nach vorn.'},
    'Kopf neutral, Rumpf.',
    'Kopf nach vorn drücken.'),
   seq_of(_BHC_KEYS), {'cam': [-1.5, -1.9, 2.10], 'target': [0.0, 0.0, 1.35], 'lens': 40},
   soll={'O': {'rumpf': (-5, 3), 'schulterR': {'xyz': (-14, -6, 145), 'tol': 2}}, 'A': {'rumpf': (4, 3)}})


# ---------- #3051 Beinbeuger-Dehnung mit gebeugtem Bein ----------
# Rückenlage, beide Beine gestreckt. Die rechte Ferse gleitet erst über den Boden heran, ab Oberschenkel 45° hebt der Fuß
# ab und der Oberschenkel geht bis 120° (30° über die Senkrechte zur Brust, Knie 50 cm hoch). Die Hände gehen vom Boden
# außen um den Oberschenkel und fassen ihn hinten.
BLH_HUEFTE, BLH_KNIE = 120.0, 112.0


def blh_pose(e):
    import numpy as np
    e = round(e, 4)
    p = KF['supine'](0.0)
    H = joint(p, 'thighL')
    v = [0.02, -math.sqrt(0.85 ** 2 - (H[2] - 0.09) ** 2), 0.09 - H[2]]
    p.update(thighL=dir_to('thighL', v), shinL=dir_to('shinL', v), footL=dir_to('footL', [0.12, -0.25, 0.97]))
    H = np.array(joint(p, 'thighR'))
    l1, l2 = CX['_blen']('thighR'), CX['_blen']('shinR')

    def knie(w):                                  # Unterschenkel unter der Waagrechten, Ferse am Boden
        return math.degrees(math.asin(min(1.0, (H[2] + l1 * math.sin(math.radians(w)) - 0.09) / l2)))
    w0 = -math.degrees(math.asin((H[2] - 0.09) / (l1 + l2)))
    w = w0 + (BLH_HUEFTE - w0) * e
    t = max(0.0, (w - 45.0) / (BLH_HUEFTE - 45.0))
    b = w + knie(w) if w <= 45.0 else 45.0 + knie(45.0) + (BLH_KNIE - 45.0 - knie(45.0)) * t
    th, sh = math.radians(w), math.radians(w - b)
    d = np.array([0.0, -math.cos(th), math.sin(th)])
    p['thighR'] = dir_to('thighR', [-0.02 * (1 - e)] + list(d[1:]))
    p['shinR'] = dir_to('shinR', [-0.02 * (1 - e), -math.cos(sh), math.sin(sh)])
    f = sh + math.radians(76.0 - 26.0 * math.sin(math.pi * min(1.0, w / 60.0)) if 0 < w < 60 else 76.0)
    p['footR'] = dir_to('footR', [-0.12 * (1 - e), -math.cos(f), math.sin(f)])
    hinten = np.array([0.0, -math.sin(th), -math.cos(th)])
    u = max(0.0, min(1.0, (e - 0.25) / 0.75))
    u = 0.5 - 0.5 * math.cos(math.pi * u)
    for sd, sx, dz in (('L', 1, 0.0), ('R', -1, 0.035)):
        S = np.array(joint(p, 'upperarm' + sd))
        a = S + np.array([sx * 0.13, -0.57, 0.035 - S[2]])
        z = H + np.array([sx * 0.035, 0, 0]) + (0.24 + dz) * d + (0.095 + (0.012 if sd == 'R' else 0.0)) * hinten
        g = a + u * (z - a) + np.array([sx * (0.10 if sd == 'R' else 0.16) * math.sin(math.pi * u), 0.0, 0.0])
        n = np.array([-sx * 0.95 * u, -(1 - u) - 0.12 * u, 0.25 * u])
        fl = -hinten * u + np.array([-sx * 1.2 * u * (1 - u), 0.0, -(1 - u)])
        p = mob_hand(p, sd, g, [sx * 1.0, 0.2, 0.3 * (1 - u) - 0.1 * u], n, fl)
    return p


_BLH, _BLH_KEYS = mob_halten(blh_pose)
mv('ex-bent-leg-hamstring-stretch', _BLH,
   ('Rückenlage auf der Matte, beide Beine gestreckt, Arme neben dem Körper.',
    {'U14': 'Die rechte Ferse gleitet heran, das Knie beugt sich.',
     'O': 'Rechtes Knie über der Brust (50 cm hoch), beide Hände hinter dem Oberschenkel; halten, Dehnung im Gesäß und oben '
          'hinten im Oberschenkel.',
     'D132': 'Langsam zurück in die Ausgangsposition.'},
    'Linkes Bein gestreckt am Boden, Kopf liegt.', 'Kopf hebt.'),
   seq_of(_BLH_KEYS),
   {'cam': [-3.3, -0.25, 0.50], 'target': [0.0, 0.0, 0.30], 'lens': 32}, props=[G.matte((0.0, 0.0), 'y')],
   soll={'A': {'knieR': (0, 4), 'knieL': (0, 3)}, 'O': {'huefteR': (120, 5), 'knieR': (112, 3), 'knieL': (0, 3)},
         'Weg': {'knieR': ('A', 'O', (None, None, 41))}})


# ---------- #3052 Faszienrolle seitlicher Rücken ----------
# Rechte Seitlage auf der Rolle, Becken knapp über dem Boden, beide Füße fest. Die Beine strecken sich und schieben den
# Körper 40 cm zum Kopf; die Rolle rollt halb so weit mit und wandert so 20 cm von der Achsel zur Rückenmitte.
BLR_R, BLR_SEITE = 0.075, ((-0.150, 1.32), (-0.140, 1.12))       # Rumpfseite in Ruhe (quer, hoch): Achsel, Rückenmitte


def blr_rolle(p, x, y, w, breit=0.225, laengs='y'):
    """Rolle mit sechs Rippen als Posenpunkte: Mitte (x, y), um w gedreht; Achse in y."""
    pts = {'RA': (x, y - breit, BLR_R), 'RB': (x, y + breit, BLR_R)}
    for k in range(6):
        c, s_ = math.cos(w + k * math.pi / 3), math.sin(w + k * math.pi / 3)
        for n, dy in (('A', 0.01 - breit), ('B', breit - 0.01)):
            pts['R%d%s' % (k, n)] = (x + BLR_R * s_, y + dy, BLR_R + BLR_R * c)
    return dict(p, **{n + c: round(float(v[i]), 4) for n, v in pts.items() for i, c in enumerate('xyz')})


def blr_props():
    return [G.rohr('p:RA', 'p:RB', BLR_R, '#1B1D22')] + [G.rohr('p:R%dA' % k, 'p:R%dB' % k, 0.007, '#3A3F4A')
                                                        for k in range(6)]


def blr_pose(e):
    from lib import tilt
    from ablauf_lib import carried, turn
    e = round(e, 4)
    p = dict(tilt(CX['body']((0.0, 0.0, 0.9), 0.0, head=0.0), gy=-78.0), dx=0.0, dy=0.0, dz=0.0)
    p = turn(p, ['neck', 'head'], -8.0, 'y')
    x, zr = -0.20 - 0.20 * e, [a + (b - a) * e for a, b in zip(*BLR_SEITE)]
    c = carried(p, 'chest', [zr[0], 0.02, zr[1]])
    n = (math.sin(math.radians(12.0)), math.cos(math.radians(12.0)))
    p.update(dx=x + BLR_R * n[0] - c[0], dy=-c[1], dz=BLR_R + BLR_R * n[1] - c[2])
    p = aok_bein(p, 'R', (0.66, -0.10, 0.055), (0.0, -1.0, -0.15))
    p = mob_fuss(p, 'R', [0.45, -1.0, 0.0], [1.0, 0.45, -0.1])
    p = aok_bein(p, 'L', (0.58, -0.36, 0.088), (-0.1, -0.7, 1.0))
    p = mob_fuss(p, 'L', [0.25, -1.0, -0.15], [0.0, -0.15, -1.0])
    S = joint(p, 'upperarmR')
    lang = CX['_blen']('upperarmR') + CX['_blen']('forearmR')
    h = (S[2] - 0.055) / lang
    d = [-math.sqrt(1 - h * h - 0.01), -0.10, -h]
    p = aok_arm(p, 'R', [S[i] + (lang - 1e-4) * d[i] for i in range(3)], [-1.0, -0.1, 0.0], [0.0, -0.5, 1.0],
                (0.0, -0.3, 1.0), bis=0.0)
    p = aok_arm(p, 'L', (-0.66, -0.36, 0.030), (-0.35, -1.0, -0.10), (0.0, 0.0, -1.0), (0.3, -0.2, 1.0), bis=0.2)
    return blr_rolle(p, x, 0.02, -0.20 * e / BLR_R)


_BLR, _BLR_KEYS = _updown(blr_pose, 48, 0, 48)
aok_mv('ex-blackroll', _BLR,
       ('Rechte Seitlage, Faszienrolle quer unter der rechten Achsel, Becken knapp über dem Boden; rechter Arm gestreckt '
        'über dem Kopf, linke Hand stützt vor der Brust; Knie gebeugt, linker Fuß vor dem rechten am Boden.',
        {'U30': 'Die Beine strecken sich und schieben den Körper zum Kopf, die Rolle wandert den seitlichen Rücken hinab.',
         'O': 'Rolle an der Rückenmitte, 20 cm unter der Achsel.',
         'D77': 'Zurück, bis die Rolle wieder unter der Achsel liegt.'},
        'Rumpf fest, Füße und linke Hand am Platz.', 'Rollen über Gelenke oder Knochen.'),
       seq_of(_BLR_KEYS),
       {'cam': [-0.2, -3.0, 0.60], 'target': [0.0, 0.0, 0.28], 'lens': 34, 'knoechel': (0.045, 0.03)},
       props=[G.matte((-0.1, -0.05), 'x')] + blr_props(), soll={'Weg': {'hueftR': ('A', 'O', (None, 0, None))}})


# ---------- #3053 Brachialis auf der Faszienrolle ----------
# Kniestand, die rechte Schulter ist unter dem Körper abgelegt: Der rechte Oberarm liegt mit der Außenseite quer unter der
# Brust auf der Rolle, die linke Hand stützt. Der Oberkörper schiebt sich über den festen Knien 30 cm nach links, die
# Rolle rollt halb so weit mit und wandert am Oberarm 15 cm zur Schulter.
BRS_Z, BRS_TIEF = 0.075, 0.075 + 0.075 + 0.045            # Rollenmitte; Oberarmachse über dem Boden


def brs_rumpf(hx, hy, lean, psi, e):
    from ablauf_lib import turn_about
    from lib import tilt
    p = dict(tilt(CX['body']((0.0, 0.0, 0.9), lean, head=lean - 42.0), gz=psi), dx=0.0, dy=0.0, dz=0.0)
    H, C = joint(p, 'root'), joint(p, 'neck')
    ax = [C[i] - H[i] for i in range(3)]
    p = turn_about(p, ['root'], ax, BRS_ROLL[0])
    p = turn_about(p, ['spine'], ax, BRS_ROLL[0] + 14.0)
    p = turn_about(p, CF['UPPER'], ax, BRS_ROLL[1])
    m = [(joint(p, 'thighL')[i] + joint(p, 'thighR')[i]) / 2 for i in range(3)]
    hz = 0.055 + math.sqrt(0.449 ** 2 - hy * hy - hx * hx)
    return dict(p, dx=hx - m[0], dy=hy - m[1], dz=hz - m[2])


BRS_ROLL = (18.0, 58.0)


def brs_pose(e):
    import numpy as np
    e = round(e, 4)
    sx, hx, hy = -0.24 + 0.30 * e, -0.03 + 0.06 * e, 0.06
    lean, psi = 100.0, 0.0
    for _ in range(5):
        lean = _bis(lambda a: BRS_TIEF - joint(brs_rumpf(hx, hy, a, psi, e), 'upperarmR')[2], 80.0, 135.0)
        psi = _bis(lambda a: joint(brs_rumpf(hx, hy, lean, a, e), 'upperarmR')[0] - sx, -50.0, 50.0)
    p = brs_rumpf(hx, hy, lean, psi, e)
    for sd, x in (('L', 0.10), ('R', -0.10)):
        H = joint(p, 'thigh' + sd)
        p['thigh' + sd] = dir_to('thigh' + sd, [x - H[0], 0.0 - H[1], 0.055 - H[2]])
        p['shin' + sd] = dir_to('shin' + sd, [0.0, 1.0, 0.0])
        p['foot' + sd] = dir_to('foot' + sd, [0.0, 1.0, -0.12])
    import armdrehung as A
    S = np.array(joint(p, 'upperarmR'))
    p['upperarmR'] = A._lage('upperarmR', np.array([1.0, 0.0, 0.0]), np.array([0.0, -1.0, 0.0]))
    v = A._norm(np.array([0.10, -1.0, -0.32]))
    p['forearmR'] = A._lage('forearmR', v, A._norm(np.array([-1.0, -0.1, 0.0])))
    p['handR'] = A._lage('handR', A._norm(np.array([0.05, -1.0, -0.15])), np.array([-0.5, 0.0, -1.0]))
    p = aok_arm(p, 'L', (0.50, -0.52, 0.030), (0.15, -1.0, -0.10), (0.0, 0.0, -1.0), (1.0, 0.5, 0.6), bis=0.2)
    x = float(S[0]) + 0.24 - 0.15 * e
    return blr_rolle(p, x, float(S[1]) - 0.06 if e == 0 else BRS_Y[0], 0.15 * e / BLR_R)


BRS_Y = [0.0]
_BRS_A = brs_pose(0.0)
BRS_Y[0] = _BRS_A['RAy'] + 0.225
_BRS, _BRS_KEYS = _updown(brs_pose, 48, 0, 48)
aok_mv('ex-brachialis-smr', _BRS,
       ('Kniestand, rechte Schulter abgelegt; der rechte Oberarm liegt quer unter der Brust mit der Außenseite knapp über '
        'dem Ellbogen auf der Faszienrolle, Unterarm nach vorn, linke Hand stützt am Boden.',
        {'U30': 'Der Oberkörper schiebt sich nach links, die Rolle wandert zur Schulter.',
         'O': 'Rolle unter dem Deltamuskel.',
         'D77': 'Zurück bis knapp über den Ellbogen.'},
        'Knie und linke Hand am Platz, Oberarm waagrecht.', 'Rollen über den Ellbogen.'),
       seq_of(_BRS_KEYS),
       {'cam': [2.0, -2.1, 0.90], 'target': [0.05, -0.15, 0.28], 'lens': 40, 'knoechel': (0.05, 0.03)},
       props=[G.matte((0.0, -0.15), 'y')] + blr_props(),
       soll={'A': {'ellbogenR': (90, 12)}, 'O': {'ellbogenR': (90, 12)},
             'Weg': {'schulterR': ('A', 'O', (30, None, 0)), 'knieR': ('A', 'O', (0, 0, 0))}})


# ---------- #3054 Brezel-Dehnung ----------
# Rechte Seitlage. Linkes Knie vor dem Körper auf Hüfthöhe am Boden, die rechte Hand hält es; rechtes Knie gebeugt, der
# Fuß hinter dem Gesäß in der linken Hand. Der Oberkörper dreht nach links hinten, bis die Brust fast zur Decke zeigt.
BRZ_DREH = (0.0, 72.0)
BRZ_BOGEN = ['spine', 'chest', 'upperchest', 'neck', 'head'] + [b + sd for sd in 'LR' for b in ('clav', 'upperarm', 'forearm', 'hand')]


def brz_pose(e):
    import numpy as np
    from ablauf_lib import turn, turn_about
    from lib import tilt
    e = round(e, 4)
    p = dict(tilt(CX['body']((0.0, 0.0, 0.9), 0.0, head=0.0), gy=-90.0), dx=0.0, dy=0.0, dz=0.0)
    w = BRZ_DREH[0] + (BRZ_DREH[1] - BRZ_DREH[0]) * e
    p = turn_about(p, ['root'], [-1.0, 0, 0], 14.0 * e)
    for i, b in enumerate(['spine', 'chest']):
        p = turn_about(p, [b], [-1.0, 0, 0], 14.0 * e + (w - 14.0 * e) * (i + 1) / 3)
    p = turn_about(p, CF['UPPER'][1:], [-1.0, 0, 0], w)
    p = turn_about(p, ['neck'], [-1.0, 0, 0], 4.0 * e)
    p = turn_about(p, ['head'], [-1.0, 0, 0], 8.0 * e)
    p['dz'] = 0.115 - joint(p, 'thighR')[2]

    def neig(a):
        return turn(p, BRZ_BOGEN, a, 'y')
    a = _bis(lambda a: min(joint(neig(a), 'upperarm' + sd)[2] for sd in 'LR') - 0.115, -35.0, 35.0)
    p = neig(a)
    p = turn(p, ['neck', 'head'], -12.0 * (1 - e) - a * e, 'y')
    H = np.array(joint(p, 'thighL'))
    p = aok_bein(p, 'L', H + np.array([0.40, -0.405, 0.075 - H[2]]), (-1.0, -1.0, -0.4))
    H = np.array(joint(p, 'thighR'))
    a = math.radians(24.0)
    K = H + 0.449 * np.array([math.cos(a), math.sin(a), -0.10])
    b = math.radians(172.0)
    F = K + 0.401 * np.array([math.cos(b) * 0.96, math.sin(b), 0.24 - 0.06 * e])
    p = aok_bein(p, 'R', F, K - H, 60.0)
    f0, f1 = (np.array(x) for x in fk(p, ROOT0)['footR'])
    f = (f1 - f0) / np.linalg.norm(f1 - f0)
    g = f0 + 0.35 * (f1 - f0) + np.array([0.0, 0.045, 0.0])
    p = aok_arm(p, 'L', g, (0.35, -0.2, -1.0), (0.2, -1.0, 0.0), (0.2, 1.0, 0.3))
    p['faustL'] = 0.6
    K, F = np.array(joint(p, 'shinL')), np.array(joint(p, 'footL'))
    p = aok_arm(p, 'R', K + np.array([0.01, 0.0, 0.085]), (0.75, -0.65, -0.1), (0.0, 0.0, -1.0), (-0.3, -0.6, 0.6), bis=0.45)
    return p


_BRZ, _BRZ_KEYS = mob_halten(brz_pose)
aok_mv('ex-bretzel-stretch', _BRZ,
       ('Rechte Seitlage auf der Matte; linkes Knie 90° vor dem Körper auf Hüfthöhe am Boden, rechte Hand darauf; rechtes '
        'Knie gebeugt, Fuß hinter dem Gesäß in der linken Hand.',
        {'U21': 'Der Oberkörper dreht nach links hinten auf, der Kopf folgt.',
         'O': 'Oberkörper fast offen zur Decke, linke Schulter 22 cm über dem Boden; halten, Dehnung im Brustkorb und vorn am rechten Oberschenkel.',
         'D132': 'Langsam zurück in die Ausgangsposition.'},
        'Linkes Knie am Boden.', 'Linkes Knie hebt ab.'),
       seq_of(_BRZ_KEYS),
       {'cam': [0.0, -0.75, 2.90], 'target': [0.0, -0.05, 0.10], 'lens': 40, 'knoechel': (0.05, 0.03)},
       props=[G.matte((0.0, -0.10), 'x')], soll={'A': {'knieL': (90, 6)}, 'O': {'knieL': (90, 6)}})


# ---------- #3055 Butcher's-Block-Dehnung ----------
# Kniestand vor der quer stehenden Flachbank, Ellbogen fest auf dem Polster. Die Hüfte schiebt nach hinten, die Brust
# sinkt vor der Bank, der Kopf taucht zwischen die Arme; die Unterarme klappen über die Ellbogen nach hinten.
BCB_ELL, BCB_KANTE = (0.17, -0.62, 0.485), -0.612
BCB_LEAN = (62.0, 97.0)
BCB_KOPF, BCB_BLATT = (62.0, 86.0), -28.0        # Nacken und Kopf zur Brust, Schulterblätter mit den Armen


def bcb_pose(e):
    import numpy as np
    import armdrehung as A
    e = round(e, 4)
    lean = BCB_LEAN[0] + (BCB_LEAN[1] - BCB_LEAN[0]) * e

    def rumpf(hy):
        from ablauf_lib import turn
        q = CX['body']((0.0, hy, 0.055 + math.sqrt(0.449 ** 2 - hy * hy)), lean, head=lean)
        k = min(1.0, e / 0.35)                    # der Kopf neigt sich zuerst, damit er vor der Bankkante vorbeigeht
        k = 0.5 - 0.5 * math.cos(math.pi * k)
        for sd in 'LR':                           # Schultern gehen mit den Armen nach vorn oben
            q['clav' + sd] = turn(q, ['clav' + sd], -BCB_BLATT * e, 'x')['clav' + sd]
        b = math.sin(math.pi * e) ** 2             # an der Kante am stärksten
        return turn(turn(q, ['neck'], BCB_KOPF[0] * k + 10.0 * b, 'x'), ['head'], -8.0 + (BCB_KOPF[1] + 8.0) * k + 16.0 * b, 'x')
    E = {'L': np.array(BCB_ELL), 'R': np.array(BCB_ELL) * [-1, 1, 1]}
    hy = _bis(lambda y: np.linalg.norm(np.array(joint(rumpf(y), 'upperarmL')) - E['L']) - CX['_blen']('upperarmL'), -0.10, 0.35)
    p = rumpf(hy)
    for sd, sx in (('L', 1), ('R', -1)):
        H = joint(p, 'thigh' + sd)
        p['thigh' + sd] = dir_to('thigh' + sd, [sx * 0.09 - H[0], -H[1], 0.055 - H[2]])
        p['shin' + sd] = dir_to('shin' + sd, [0.0, 1.0, 0.0])
        p['foot' + sd] = dir_to('foot' + sd, [0.0, 1.0, -0.12])
        S = np.array(joint(p, 'upperarm' + sd))
        u = A._norm(E[sd] - S)
        w = math.radians(-42.0 + 92.0 * e)
        l2, quer = CX['_blen']('forearm' + sd), 0.17 - 0.011
        lang = math.sqrt(l2 ** 2 - quer ** 2)
        s_ = np.array([0.0, math.sin(w), math.cos(w)])
        v = A._norm(np.array([-sx * quer, 0, 0]) + lang * s_)
        p['upperarm' + sd] = A._lage('upperarm' + sd, u, A._norm(v - (v @ u) * u))
        p['forearm' + sd] = A._lage('forearm' + sd, v, A._norm(-u + (u @ v) * v))
        p['hand' + sd] = A._lage('hand' + sd, s_, np.array([-sx, 0.0, 0.0]))
    return p


_BCB, _BCB_KEYS = mob_halten(bcb_pose)
aok_mv('ex-butchers-block-stretch', _BCB,
       ('Kniestand vor der quer stehenden Flachbank, Ellbogen schulterbreit auf dem Polster, Handflächen vor dem Gesicht '
        'zusammen.',
        {'U21': 'Die Hüfte schiebt nach hinten, die Brust sinkt; Ellbogen beugen.',
         'O': 'Brust tief, Kopf zwischen den Armen, Hände hinter dem Kopf; halten, Dehnung in Trizeps und Latissimus.',
         'D132': 'Langsam zurück in die Ausgangsposition.'},
        'Ellbogen auf der Bank, Rücken gerade.', 'Hohlkreuz.'),
       seq_of(_BCB_KEYS),
       {'cam': [-2.9, -0.5, 0.60], 'target': [0.0, -0.15, 0.42], 'lens': 36, 'knoechel': (0.05, 0.03)},
       props=[G.matte((0.0, 0.15), 'y')] + G.flachbank(0.0, BCB_KANTE - 0.145, laengs='x'),
       soll={'Weg': {'ellbogenR': ('A', 'O', (0, 0, 0))}})


# ---------- #3056 Schmetterlings-Dehnung ----------
# Sitz am Boden, Fußsohlen aneinander. Die Hände fassen die Füße und ziehen sie 15 cm zur Leiste, der Rumpf neigt sich dabei mit
# geradem Rücken 15° weiter vor, die Knie sinken nach außen auf 20 cm.
BFS_KNOECHEL, BFS_LEAN, BFS_KNIE = (-0.33, -0.18), (22.0, 37.0), (0.35, 0.20)


def bfs_bein(p, sd, y, z):
    """Fußsohle an der Mitte, Sprunggelenk y vor den Hüftgelenken, Knie nach außen in Höhe z."""
    sx = 1 if sd == 'L' else -1
    H = joint(p, 'thigh' + sd)

    def bein(phi):
        return ankle_adg(p, sd, H, [sx * 0.045, y, 0.06], [sx * math.cos(math.radians(phi)), 0.0, math.sin(math.radians(phi))])
    q = bein(_bis(lambda f: joint(bein(f), 'shin' + sd)[2] - z, -10.0, 85.0))
    return mob_fuss(q, sd, [sx * 0.06, -1.0, 0.03], [-sx, 0.0, 0.0])


def bfs_pose(e):
    e = round(e, 4)
    y, lean, z = (a + (b - a) * e for a, b in (BFS_KNOECHEL, BFS_LEAN, BFS_KNIE))
    p = CX['body']((0.0, 0.0, 0.10), lean, head=lean - 12.0)
    for sd, sx in (('L', 1), ('R', -1)):
        p = bfs_bein(p, sd, y, z)
        p = mob_hand(p, sd, [sx * 0.085, y - 0.11, 0.085], [sx * 1.0, 0.35, 0.25 + 0.35 * e],
                     [-sx * 0.25, -0.75, -0.6], [-sx, 0.0, -0.3])
        p['faust' + sd] = 0.35
    return p


_BFS, _BFS_KEYS = mob_halten(bfs_pose)
mv('ex-butterfly-stretch', _BFS,
   ('Sitz auf der Matte, Rücken lang, Rumpf 22° vorgeneigt; Fußsohlen aneinander, Fersen 30 cm vor dem Becken, Knie 35 cm '
    'hoch; Hände um die Füße.',
    {'U21': 'Die Hände ziehen die Füße zur Leiste, der Oberkörper neigt sich mit geradem Rücken vor.',
     'O': 'Fersen 15 cm vor dem Becken, Rumpf 37° vor, Knie 20 cm hoch; halten, Dehnung innen an den Oberschenkeln.',
     'D132': 'Langsam zurück in die Ausgangsposition.'},
    'Rücken gerade.', 'Wippen.'),
   seq_of(_BFS_KEYS),
   {'cam': [0.0, -3.1, 0.50], 'target': [0.0, 0.0, 0.36], 'lens': 32, 'knoechel': (0.055, 0.04)},
   props=[G.matte((0.0, 0.0), 'x')],
   soll={'A': {'rumpf': (22, 3)}, 'O': {'rumpf': (37, 3)}, 'Weg': {'knieR': ('A', 'O', (None, None, -15))}})


# ---------- #3057 Butterfly-Superman ----------
# Bauchlage, Hände am Hinterkopf (gehen starr mit dem Kopf), Ellbogen seitlich am Boden. Der Oberkörper streckt sich, bis das
# Brustbein 12 cm und die Ellbogen 15 cm höher sind; Becken und Beine liegen auf. 1 s hoch, 1 s halten, 1 s ablegen.
BSM_EXT, BSM_ELL = 1.35, (0.072, 0.222)


def bsm_pose(e):
    import numpy as np
    from ablauf_lib import carried
    from lib import _matrix
    e = round(e, 4)
    p = HP['retract'](SR['upb_body'](BSM_EXT * e), 10.0 * e)
    m = np.array(_matrix('head', p['head']))
    for sd, sx in (('L', 1), ('R', -1)):
        ziel = carried(p, 'head', [sx * 0.062, 0.140, 1.60])

        def arm(phi):
            a = math.radians(phi)
            return aok_arm(p, sd, ziel, m @ np.array([-sx * 1.0, 0.55, 0.30]), m @ np.array([-sx * 0.5, -1.0, 0.0]),
                           (sx * math.cos(a), 0.0, math.sin(a)))
        z = BSM_ELL[0] + (BSM_ELL[1] - BSM_ELL[0]) * e
        phi = min(range(-110, 61, 5), key=lambda f: abs(joint(arm(f), 'forearm' + sd)[2] - z))
        phi = min((phi + d / 2 for d in range(-10, 11)), key=lambda f: abs(joint(arm(f), 'forearm' + sd)[2] - z))
        p = arm(phi)
    return p


_BSM, _BSM_KEYS = _updown(bsm_pose, 24, 24, 24)
aok_mv('ex-butterfly-superman', _BSM,
       ('Bauchlage auf der Matte, Beine lang, Blick zum Boden; Finger hinter dem Kopf verschränkt, Ellbogen seitlich am Boden.',
        {'O': 'Heben: Brustbein 12 cm und Ellbogen 15 cm höher, Schulterblätter zusammen.',
         'O2': '1 s halten.',
         'D62': 'Langsam ablegen.'},
        'Beine und Becken am Boden.', 'Kopf in den Nacken.'),
       seq_of(_BSM_KEYS), {'cam': [-2.6, -1.0, 0.65], 'target': [0.0, 0.0, 0.15], 'lens': 32},
       props=[G.matte((0.0, 0.0), laengs='y')], ground='floor',
       soll={'Weg': {'ellbogenR': ('A', 'O', (None, None, 15))}})


# ---------- Wadendehnung an der Wand: #3058 Unterarme, #3059 Hände ----------
# Schrittstellung, linker Fuß vorn, rechter 70 cm dahinter, beide Sohlen flach. Das hintere Bein bleibt gestreckt: Schiebt die
# Hüfte 15 cm zur Wand, kippt es von 24 auf 36° und die Hüftgelenke sinken von 87 auf 78 cm; das vordere Knie beugt.
WDW_SCHRITT, WDW_HUEFTE = 0.70, (0.35, 0.20)      # Abstand der Füße; Hüftgelenke hinter dem linken Sprunggelenk
WDW_BEIN = CX['_blen']('thighR') + CX['_blen']('shinR') - 2e-4


def wdw_body(e, lean, kopf):
    y = WDW_HUEFTE[0] + (WDW_HUEFTE[1] - WDW_HUEFTE[0]) * e

    def weit(z):
        q = CX['body']((0.0, y, z), lean, head=kopf)
        return math.dist(joint(q, 'thighR'), [joint(q, 'thighR')[0], WDW_SCHRITT, 0.088]) - WDW_BEIN
    p = CX['body']((0.0, y, _bis(weit, 0.6, 1.0)), lean, head=kopf)
    p = aok_bein(p, 'R', [joint(p, 'thighR')[0], WDW_SCHRITT, 0.088], (0.0, -1.0, 0.0))
    p = aok_bein(p, 'L', [joint(p, 'thighL')[0], 0.0, 0.088], (0.0, -1.0, 0.0))
    return dict(p, footL=dir_to('footL', [0.0, -0.989, -0.148]), footR=dir_to('footR', [0.0, -0.989, -0.148]))


def wdw_wand(d):
    return [G.quader(-1.0, 1.0, -d - 0.10, -d, 0.0, 2.2, '#5A6070')]


# ---------- #3058 Wadendehnung mit Unterarmen an der Wand ----------
WDE_WAND = 0.30                                  # Wand vor dem linken Sprunggelenk
WDE_STIRN = (0.0, -0.165, 1.70)                  # Punkt vorn am Helm in der Ruhepose


def wde_pose(e, suche=False):
    import numpy as np
    from ablauf_lib import carried
    e = round(e, 4)
    ziel_y = -WDE_WAND + WDE_HAND + 0.02

    def rumpf(lean):
        return HP['retract'](wdw_body(e, lean, WDE_KOPF), -16.0)
    lean = _bis(lambda x: carried(rumpf(x), 'head', WDE_STIRN)[1] - ziel_y, 0.0, 60.0)
    p = rumpf(lean)
    if suche:
        return lean, carried(p, 'head', WDE_STIRN), joint(p, 'upperarmR')
    for sd, sx in (('L', 1), ('R', -1)):
        S = np.array(joint(p, 'upperarm' + sd))
        yh = -WDE_WAND + (0.022 if sd == 'L' else WDE_HAND - 0.005)
        W = np.array([sx * 0.075, yh, WDE_Z - 0.02])
        ye = -WDE_WAND + 0.045
        l1, l2 = CX['_blen']('upperarm' + sd), CX['_blen']('forearm' + sd)
        r = math.sqrt(l2 * l2 - (ye - W[1]) ** 2)

        def ell(a):
            return np.array([W[0] + sx * r * math.cos(a), ye, W[2] - r * math.sin(a)])
        a = min((math.radians(k / 4) for k in range(0, 361)), key=lambda x: abs(np.linalg.norm(ell(x) - S) - l1))
        E = ell(a)
        p.update({'upperarm' + sd: dir_to('upperarm' + sd, list(E - S))})
        E = np.array(joint(p, 'forearm' + sd))
        p = aok_arm(p, sd, W, (-sx * 0.95, 0.0, 0.32), (0.0, -1.0, 0.0), E - (S + W) / 2, bis=0.0)
    return p


WDE_HAND, WDE_KOPF, WDE_Z = 0.055, 12.0, 1.50       # Dicke der Hände, Neigung des Helms, Höhe der Stirn


_WDE, _WDE_KEYS = mob_halten(wde_pose)
aok_mv('ex-calf-stretch-elbows-against-wall', _WDE,
       ('Schrittstellung vor der Wand, linkes Sprunggelenk 30 cm davor, rechter Fuß 70 cm dahinter, beide Sohlen flach, rechtes '
        'Bein gestreckt; Unterarme auf Kopfhöhe an der Wand, Hände übereinander, Stirn auf den Händen.',
        {'O': 'Hüfte schiebt 15 cm zur Wand, das linke Knie beugt; Dehnung in der rechten Wade, halten.',
         'D132': 'Langsam zurück in die Ausgangsposition.'},
        'Rechte Ferse am Boden, rechtes Knie gestreckt.', 'Ferse hebt.'),
       seq_of(_WDE_KEYS), {'cam': [-3.3, 0.1, 0.90], 'target': [0.0, 0.15, 0.80], 'lens': 32}, props=wdw_wand(WDE_WAND),
       soll={'A': {'knieR': (0, 4)}, 'O': {'knieR': (0, 4)}, 'Weg': {'hueftR': ('A', 'O', (0, 15, None))}})


# ---------- #3059 Wadendehnung mit Händen an der Wand ----------
WDH_WAND, WDH_LEAN, WDH_Z = 0.40, (22.0, 27.0), 1.36


def wdh_pose(e):
    e = round(e, 4)
    p = wdw_body(e, WDH_LEAN[0] + (WDH_LEAN[1] - WDH_LEAN[0]) * e, 8.0)
    for sd, sx in (('L', 1), ('R', -1)):            # Handfläche an der Wand, Finger nach oben
        p = aok_arm(p, sd, (sx * 0.19, -WDH_WAND + 0.020, WDH_Z), (sx * 0.08, -0.13, 1.0), (0.0, -1.0, 0.0),
                    (sx * 0.45, 0.2, -1.0))
    return p


_WDH, _WDH_KEYS = mob_halten(wdh_pose)
aok_mv('ex-calf-stretch-hands-against-wall', _WDH,
       ('Schrittstellung vor der Wand, linkes Sprunggelenk 40 cm davor, rechter Fuß 70 cm dahinter, beide Sohlen flach, rechtes '
        'Bein gestreckt; Hände flach auf Schulterhöhe an der Wand.',
        {'O': 'Linkes Knie beugt, Hüfte schiebt 15 cm zur Wand; Dehnung in der rechten Wade, halten.',
         'D132': 'Langsam zurück in die Ausgangsposition.'},
        'Rechte Ferse am Boden, Hände.', 'Ferse hebt; Fuß dreht aus.'),
       seq_of(_WDH_KEYS), {'cam': [-3.3, 0.1, 0.90], 'target': [0.0, 0.12, 0.80], 'lens': 32}, props=wdw_wand(WDH_WAND),
       soll={'A': {'knieR': (0, 4)}, 'O': {'knieR': (0, 4)}, 'Weg': {'hueftR': ('A', 'O', (0, 15, None))}})


# ---------- #3060 Waden-Faszienrolle ----------
# Stütz rücklings auf gestreckten Armen, Gesäß 10 cm hoch, Rolle (Ø 14 cm, 33 cm lang) quer unter beiden Waden. Der Körper
# schiebt sich 50 cm zu den Füßen; die Rolle rollt halb so weit mit und wandert so 25 cm von über der Achillessehne bis
# unter die Kniekehlen. Die Hände bleiben stehen, die Arme schwenken gestreckt darüber.
CSM_R, CSM_HZ, CSM_HAND = 0.07, 0.20, 0.44


def csm_pose(e):
    import numpy as np
    e = round(e, 4)
    y = 0.25 - 0.50 * e
    haende = {sd: np.array([sx * 0.23, CSM_HAND, 0.033]) for sd, sx in (('L', 1), ('R', -1))}
    arm = CX['_blen']('upperarmR') + CX['_blen']('forearmR') - 2e-4

    def rumpf(lean):
        return CX['body']((0.0, y, CSM_HZ), lean, head=-12.0)
    p = rumpf(_bis(lambda x: np.linalg.norm(np.array(joint(rumpf(x), 'upperarmR')) - haende['R']) - arm, -75.0, -15.0))
    ry = y - 0.75 + 0.25 * e                       # Rolle: Abstand zum Hüftgelenk 75 → 50 cm
    z = 2 * CSM_R + 0.032 + 0.020 * e              # Mitte des Unterschenkels darüber, die Wade ist dicker als die Fessel
    for sd in 'LR':
        H = joint(p, 'thigh' + sd)
        k = 0.8495 / (H[1] - ry)
        ziel = [H[0] * 0.9, H[1] - 0.8495, H[2] + (z - H[2]) * k]
        p = aok_bein(p, sd, ziel, (0.0, 0.0, 1.0), 12.0)
    for sd, sx in (('L', 1), ('R', -1)):
        p = aok_arm(p, sd, haende[sd], (sx * 0.35, 1.0, -0.10), (0.0, 0.0, -1.0), (sx * 0.3, 1.0, 0.0), bis=0.0)
    w = (ry + 0.50) / CSM_R
    pts = {'RO': (0.0, ry, CSM_R)}
    for k in range(6):
        a = w + k * math.pi / 3
        pts['R%d' % k] = (0.0, ry - CSM_R * math.sin(a), CSM_R + CSM_R * math.cos(a))
    for n, v in pts.items():
        p.update({n + c: round(float(v[i]), 4) for i, c in enumerate('xyz')})
    return p


def csm_rolle():
    def quer(n, r, farbe, h):
        return G.rohr({'at': 'p:' + n, 'off': [-h, 0, 0]}, {'at': 'p:' + n, 'off': [h, 0, 0]}, r, farbe)
    return [quer('RO', CSM_R, '#1B1D22', 0.165)] + [quer('R%d' % k, 0.007, '#5A6070', 0.167) for k in range(6)]


_CSM, _CSM_KEYS = _updown(csm_pose, 48, 0, 48)
aok_mv('ex-calves-smr', _CSM,
       ('Stütz rücklings: Hände hinter dem Körper auf der Matte, Arme gestreckt, Gesäß 10 cm hoch, Beine gestreckt; '
        'Faszienrolle quer unter beiden Waden knapp über den Achillessehnen.',
        {'O': 'Der Körper schiebt sich zu den Füßen, die Rolle wandert bis unter die Kniekehlen.',
         'D77': 'Zurück, bis die Rolle wieder über den Achillessehnen liegt.'},
        'Rumpf fest, Arme und Beine gestreckt, Hände am Platz.', 'Rollen über Gelenke oder Knochen.'),
       seq_of(_CSM_KEYS), {'cam': [-3.2, -0.4, 0.60], 'target': [0.0, -0.1, 0.35], 'lens': 32},
       props=[G.matte((0.0, 0.0), laengs='y')] + csm_rolle(), ground='clamp',
       soll={'A': {'ellbogenR': (0, 4), 'knieR': (0, 4)}, 'O': {'ellbogenR': (0, 4), 'knieR': (0, 4)},
             'Weg': {'hueftR': ('A', 'O', (0, 50, 0))}})


# ---------- #3061 Katzenbuckel-Dehnung ----------
# Vierfüßlerstand: Hände und Knie bleiben am Platz, die Arme gestreckt und senkrecht. Die Wirbelsäule biegt sich über die
# Winkel ihrer Knochen; Hüfte (auf dem Kreis um das Knie) und Gesamtneigung folgen so, dass die Schultern über den Händen
# bleiben. kbk_pose(k): k = 1 Katze (Rundrücken), 0 neutral, −1 Kuh (Hohlkreuz).
KBK_RUHE = (81.0, 81.0, 81.0, 81.0, 84.0, 92.0)               # Becken, Lende, Brust, obere Brust, Hals, Kopf (Neigung)
KBK_KATZE = (-36.0, -17.0, 24.0, 40.0, 54.0, 62.0)
KBK_KUH = (21.0, 13.0, -11.0, -18.0, -32.0, -46.0)


def kbk_pose(k):
    import numpy as np
    from lib import _blen
    k = round(k, 4)
    dazu = KBK_KATZE if k > 0 else KBK_KUH
    w = [a + abs(k) * b for a, b in zip(KBK_RUHE, dazu)]
    arm = sum(_blen(n + sd) for n in ('upperarm', 'forearm') for sd in 'LR') / 2 - 3e-4
    hx, hy, hz = 0.165, -0.46, 0.033

    def rumpf(v, d):
        from lib import torso
        a = [x + d for x in w]
        t = torso(a[0], spine=a[1], chest=a[2], head=a[5])
        t = dict(t, upperchest=a[3], neck=a[4], dx=0.0, dy=0.0, dz=0.0)
        m = [(joint(t, 'thighL')[i] + joint(t, 'thighR')[i]) / 2 for i in range(3)]
        return dict(t, dx=-m[0], dy=0.449 * math.sin(v) - m[1], dz=0.05 + 0.449 * math.cos(v) - m[2])

    def fehler(x):
        p = rumpf(*x)
        a, b = joint(p, 'upperarmL'), joint(p, 'upperarmR')
        s_ = [(a[i] + b[i]) / 2 for i in range(3)]
        return np.array([s_[1] - hy + 0.01, math.hypot(s_[2] - hz, (a[0] - b[0]) / 2 - hx) - arm])
    x = np.array([0.0, 0.0])
    for _ in range(12):
        f = fehler(x)
        J = np.stack([(fehler(x + d) - f) / 1e-3 for d in (np.array([1e-3, 0]), np.array([0, 1e-3]))], 1)
        x = x - np.linalg.solve(J, f)
        if abs(f).max() < 1e-6:
            break
    p = rumpf(*x)
    for sd, sx in (('L', 1), ('R', -1)):
        H = joint(p, 'thigh' + sd)
        K = [sx * 0.09, 0.0, 0.05]
        p['thigh' + sd] = dir_to('thigh' + sd, [K[i] - H[i] for i in range(3)])
        p['shin' + sd] = dir_to('shin' + sd, [0.0, 1.0, 0.0])
        p = mob_fuss(p, sd, [0.0, 1.0, -0.12], [0.0, 0.0, 1.0])
        p = aok_arm(p, sd, (sx * hx, hy, hz), (0.0, -1.0, -0.12), (0.0, 0.0, -1.0), (sx * 0.4, 1.0, 0.0), bis=0.0)
    return p


KBK_CAM = {'cam': [-3.1, -0.15, 0.60], 'target': [0.0, -0.15, 0.38], 'lens': 40, 'knoechel': (0.05, 0.03)}
KBK_FEST = {'ellbogenR': (3, 6), 'ellbogenL': (3, 6), 'griffR': (None, 53, None), 'knieR': (90, 25)}
_KST, _KST_SEQ = aok_halten(kbk_pose)
aok_mv('ex-cat-stretch', _KST,
       ('Vierfüßlerstand auf der Matte: Hände unter den Schultern, Knie unter der Hüfte, Arme gestreckt, Rücken gerade.',
        {'U18': 'Der Rücken wölbt sich rund nach oben, das Becken rollt ein, das Kinn geht zur Brust.',
         'O': 'Rückenmitte am höchsten; halten, Dehnung im ganzen Rücken.',
         'D132': 'Langsam lösen, bis der Rücken wieder gerade ist.'},
        'Hände, Knie, Arme gestreckt.', 'Arme beugen.'),
       seq_of(_KST_SEQ), KBK_CAM, ground='clamp', props=[G.matte((0.0, 0.0), 'y')], soll={'A': KBK_FEST, 'O': KBK_FEST})


# ---------- #3062 Cat-Cow ----------
def cco_poses():
    """Kuh bis 1,6 s, halten bis 2 s, Katze bis 3,75 s, halten bis 4 s, zurück bis 5 s: Die Schleife beginnt und endet neutral."""
    def weich(t):
        return 0.5 - 0.5 * math.cos(math.pi * t)
    keys = [(f, 'A' if f == 0 else 'K%d' % f, kbk_pose(-weich(f / 38))) for f in range(0, 38, 5)]
    keys += [(38, 'KUH', kbk_pose(-1.0)), (48, 'KUH2', kbk_pose(-1.0))]
    keys += [(48 + f, 'W%d' % f, kbk_pose(-1.0 + 2.0 * weich(f / 42))) for f in range(5, 40, 5)]
    keys += [(90, 'KATZE', kbk_pose(1.0)), (96, 'KATZE2', kbk_pose(1.0))]
    keys += [(96 + f, 'Z%d' % f, kbk_pose(1.0 - weich(f / 24))) for f in range(4, 24, 4)]
    return timed(keys, 120)


_CCO, _CCO_SEQ = cco_poses()
aok_mv('ex-catcow', _CCO,
       ('Vierfüßlerstand auf der Matte: Hände unter den Schultern, Knie unter der Hüfte, Arme gestreckt, Rücken neutral.',
        {'KUH': 'Kuh: Bauch sinkt, Brust und Blick heben sich, das Becken kippt vor.',
         'KATZE': 'Katze: Rücken wölbt sich hoch, Kinn zur Brust, das Becken rollt ein.',
         'Z12': 'Zurück in den neutralen Rücken.'},
        'Hände, Knie, Arme gestreckt.', 'Arme beugen.'),
       seq_of(_CCO_SEQ), KBK_CAM, ground='clamp', props=[G.matte((0.0, 0.0), 'y')],
       soll={'A': KBK_FEST, 'KUH': KBK_FEST, 'KATZE': KBK_FEST})


# ---------- #3063 Dehnung mit gestrecktem Bein auf dem Stuhl ----------
# Sitz vorn auf dem Stuhl, rechtes Bein gestreckt auf der Ferse, linkes Knie 90°. Der Rumpf neigt sich gerade um 30° vor,
# beide Hände gleiten auf dem rechten Oberschenkel bis zum Knie.
CLE_H = 0.535


def cle_pose(u):
    import numpy as np
    u = round(u, 4)
    p = CX['body']((0.0, 0.0, CLE_H), 30.0 * u, head=4.0 + 22.0 * u)
    H = joint(p, 'thighL')
    p = aok_bein(p, 'L', (H[0] + 0.03, H[1] - 0.405, 0.088), (0.0, -1.0, 0.6))
    p = mob_fuss(p, 'L', [0.08, -1.0, -0.15], [0.0, 0.0, -1.0])
    H = np.array(joint(p, 'thighR'))
    z = 0.082
    y = math.sqrt(0.8498 ** 2 - (H[2] - z) ** 2 - 0.03 ** 2)
    p = aok_bein(p, 'R', (H[0] - 0.03, H[1] - y, z), (0.0, -1.0, 1.5))
    p = mob_fuss(p, 'R', [-0.08, -0.42, 1.0], [0.0, -1.0, -0.42])
    K = np.array(joint(p, 'shinR'))
    t = (K - H) / np.linalg.norm(K - H)
    oben = np.array([0.0, 0.0, 1.0]) - t[2] * t
    oben /= np.linalg.norm(oben)
    for sd, sx, weit, seit in (('R', -1, 0.20 + 0.20 * u, -0.030), ('L', 1, 0.13 + 0.17 * u, 0.040)):
        n = oben * math.cos(math.asin(seit / 0.085)) + np.array([seit / 0.085, 0, 0])
        dick = 0.092 - 0.045 * weit
        p = aok_arm(p, sd, H + weit * t + dick * n, t + np.array([-sx * 0.25, 0.0, 0.0]), -n, (sx * 1.0, 0.55, -0.2))
    return p


_CLE, _CLE_SEQ = aok_halten(cle_pose)
aok_mv('ex-chair-leg-extended-stretch', _CLE,
       ('Sitz vorn auf dem Stuhl, Rücken gerade; rechtes Bein gestreckt nach vorn, Ferse am Boden, Zehen hoch; linkes Knie '
        '90°, Fuß flach; beide Hände auf dem rechten Oberschenkel.',
        {'U18': 'Der Oberkörper neigt sich mit geradem Rücken vor, die Hände gleiten zum Knie.',
         'O': 'Rumpf 30° vor; halten, Dehnung hinten im rechten Oberschenkel.',
         'D132': 'Langsam zurück in die Ausgangsposition.'},
        'Rechtes Knie gestreckt, Gesäß auf dem Stuhl.', 'Rundrücken.'),
       seq_of(_CLE_SEQ), {'cam': [-3.1, -0.75, 0.90], 'target': [0.0, -0.2, 0.68], 'lens': 40, 'knoechel': (0.08, 0.04)},
       props=G.stuhl_vorn((0.0, 0.30)),
       soll={'A': {'knieR': (0, 3), 'knieL': (90, 4), 'rumpf': (0, 4)}, 'O': {'knieR': (0, 3), 'rumpf': (30, 4)}})


# ---------- #3064 Dehnung des unteren Rückens auf dem Stuhl ----------
# Sitz, Füße 60 cm auseinander, Knie 90°. Der Oberkörper rollt vom Kopf her zwischen die Knie, die Hände gehen von den
# Oberschenkeln vor den Knien nach unten auf den Boden; das Gesäß bleibt sitzen.
CLB_ENDE = (52.0, 82.0, 112.0, 126.0, 146.0, 160.0)


def clb_pose(u):
    import numpy as np
    from lib import torso
    u = round(u, 4)
    v = [min(1.0, u * f) for f in (1.0, 1.0, 1.0, 1.06, 1.12, 1.18)]
    a = [e * x for e, x in zip(CLB_ENDE, v)]
    a[5] += 4.0 * (1.0 - u)
    p = dict(torso(a[0], spine=a[1], chest=a[2], head=a[5]), upperchest=a[3], neck=a[4], dx=0.0, dy=0.0, dz=0.0)
    m = [(joint(p, 'thighL')[i] + joint(p, 'thighR')[i]) / 2 for i in range(3)]
    p = dict(p, dx=-m[0], dy=-m[1], dz=CLE_H - m[2])
    for sd, sx in (('L', 1), ('R', -1)):
        H = joint(p, 'thigh' + sd)
        dx = 0.30 - abs(H[0])
        fuss = (sx * 0.30, H[1] - math.sqrt(0.405 ** 2 - dx ** 2), 0.088)
        p = aok_bein(p, sd, fuss, (sx * 0.3, -1.0, 0.6))
        p = mob_fuss(p, sd, [sx * 0.35, -1.0, -0.15], [0.0, 0.0, -1.0])
        H, K = np.array(joint(p, 'thigh' + sd)), np.array(joint(p, 'shin' + sd))
        t = (K - H) / np.linalg.norm(K - H)
        g0 = H + 0.27 * t + np.array([0.0, 0.0, 0.083])
        g1 = np.array([sx * 0.13, -0.50, 0.024])
        b = math.sin(math.pi * u)
        g = g0 + u * (g1 - g0) + np.array([-sx * 0.05 * b, -0.17 * b, 0.10 * b])
        h = (1 - u) * (t + np.array([-sx * 0.15, 0, 0])) + u * np.array([0.0, -1.0, -0.12]) + b * np.array([0, 0, -0.9])
        f = (1 - u) * np.array([0, 0, -1.0]) + u * np.array([0, 0, -1.0]) + b * np.array([0, 0.9, 0])
        p = aok_arm(p, sd, g, h, f, (sx * 1.0, 0.35, 0.1))
    return p


_CLB, _CLB_SEQ = aok_halten(clb_pose)
aok_mv('ex-chair-lower-back-stretch', _CLB,
       ('Aufrechter Sitz auf dem Stuhl, Füße 60 cm auseinander, Knie 90°, Hände auf den Oberschenkeln.',
        {'U18': 'Der Oberkörper rollt vom Kopf her zwischen die Knie, die Hände gehen zum Boden.',
         'O': 'Kopf und Rumpf hängen zwischen den Knien, Hände am Boden; halten, Dehnung im unteren Rücken.',
         'D132': 'Langsam wieder aufrollen, bis der Rumpf aufrecht ist.'},
        'Gesäß auf dem Stuhl, Füße flach.', 'Aufspringen beim Aufrichten.'),
       seq_of(_CLB_SEQ), {'cam': [-2.6, -1.8, 0.95], 'target': [0.0, -0.1, 0.65], 'lens': 40},
       ground='clamp', props=G.stuhl_vorn((0.0, 0.17)),
       soll={'A': {'knieR': (90, 4), 'rumpf': (0, 4), 'fussabstand': (60, 2)}, 'O': {'knieR': (90, 4), 'fussabstand': (60, 2)}})


# ---------- #3065 Oberkörperdehnung am Stuhl ----------
# Stand 100 cm hinter der Stuhllehne, gestreckte Beine, Hände oben auf der Lehne (90 cm). Die Hüfte geht nach hinten, der
# Rumpf sinkt mit geradem Rücken, bis Arme und Rücken eine waagrechte Linie bilden.
def cub_pose(u):
    import numpy as np
    from lib import _blen
    u = round(u, 4)
    lean = 55.0 + 30.0 * u
    griff = {sd: np.array([sx * 0.16, -1.0, 0.925]) for sd, sx in (('L', 1), ('R', -1))}
    reicht = (_blen('upperarmR') + _blen('forearmR')) * (0.985 + 0.0145 * u)

    def rumpf(hy):
        return CX['body']((0.0, hy, 0.088 + math.sqrt(0.848 ** 2 - hy ** 2)), lean, head=lean - 8.0 + 8.0 * u)

    def weit(hy):
        S = np.array(joint(rumpf(hy), 'upperarmR'))
        W = griff['R'] + np.array([0.0, 0.45 * _blen('handR'), 0.02])
        return float(np.linalg.norm(S - W)) - reicht
    p = rumpf(_bis(weit, -0.25, 0.30))
    for sd, sx in (('L', 1), ('R', -1)):
        H = joint(p, 'thigh' + sd)
        p = aok_bein(p, sd, (sx * 0.11, 0.0, 0.088), (0.0, -1.0, 0.0))
        p = mob_fuss(p, sd, [sx * 0.10, -1.0, -0.15], [0.0, 0.0, -1.0])
        p = aok_arm(p, sd, griff[sd], (0.0, -1.0, -0.22), (0.0, 0.10, -1.0), (sx * 1.0, 0.0, -0.3))
        p['faust' + sd] = 0.35
    return p


_CUB, _CUB_SEQ = aok_halten(cub_pose)
aok_mv('ex-chair-upper-body-stretch', _CUB,
       ('Stand hüftbreit 100 cm hinter dem Stuhl, Beine gestreckt, Rücken gerade vorgeneigt; Hände schulterbreit oben auf '
        'der Lehne.',
        {'U18': 'Die Hüfte geht nach hinten, der Oberkörper sinkt mit geradem Rücken.',
         'O': 'Arme und Rücken bilden eine waagrechte Linie, Kopf zwischen den Armen; halten, Dehnung in Schultern und Brust.',
         'D132': 'Langsam zurück in die Ausgangsposition.'},
        'Hände auf der Lehne, Beine gestreckt.', 'Rundrücken.'),
       seq_of(_CUB_SEQ), {'cam': [-3.6, -0.5, 1.00], 'target': [0.0, -0.5, 0.72], 'lens': 40},
       props=G.stuhl_vorn((0.0, -1.0)),
       soll={'A': {'knieR': (0, 5), 'ellbogenR': (12, 10)}, 'O': {'knieR': (0, 5), 'rumpf': (90, 5), 'ellbogenR': (0, 8)}})


# ---------- #3066 Dehnung von Brust und vorderer Schulter ----------
# Stand hüftbreit, Stock (120 cm) hinter dem Gesäß im Obergriff 60 cm. Die gestreckten Arme heben nach hinten oben, bis
# der Stock auf 105 cm steht (Arme 51° hinter der Senkrechten); die Schulterblätter ziehen zusammen, der Rumpf bleibt aufrecht.
CFS_GX, CFS_Y, CFS_Z = 0.30, 0.20, (0.865, 1.05)


def cfs_flaeche(h, sg=1, t=0.0):
    return [0.0, -h[2], h[1]]


def cfs_pose(e):
    e = round(e, 4)
    p = HP['retract'](SR['srh_stand'](), 14.0 * e)
    z, lang = CFS_Z[0] + (CFS_Z[1] - CFS_Z[0]) * e, CA['_arm_len']('R')
    S = joint(p, 'upperarmR')
    y = S[1] + math.sqrt(max(0.0, lang ** 2 - (S[2] - z) ** 2 - (CFS_GX + S[0]) ** 2))
    for sd, sx in (('L', 1), ('R', -1)):
        S = joint(p, 'upperarm' + sd)
        d = [sx * CFS_GX - S[0], max(y, CFS_Y * (1 - e)) - S[1], z - S[2]]
        n = math.sqrt(sum(c * c for c in d))
        p = SR['srh_arm'](p, sd, d, cfs_flaeche([c / n for c in d]))
    import armdrehung as A
    a, b = (A.griffpunkt(fk(p, ROOT0), sd) for sd in 'RL')
    v, m = (b - a) / float(math.dist(a, b)), (a + b) / 2
    for n, pt in (('SA', m - 0.60 * v), ('SB', m + 0.60 * v)):
        p.update({n + c: round(float(pt[i]), 4) for i, c in enumerate('xyz')})
    return p


griffseite.FLAECHE['chest-and-front-of-shoulder-stretch'] = cfs_flaeche
_CFS, _CFS_KEYS = mob_halten(cfs_pose)
mv('ex-chest-and-front-of-shoulder-stretch', _CFS,
   ('Stand, Füße hüftbreit, Knie locker, Rumpf aufrecht, Schultern unten; Stock hinter dem Gesäß, Obergriff 60 cm, '
    'Handflächen nach hinten, Arme gestreckt.',
    {'U21': 'Die gestreckten Arme heben den Stock nach hinten oben, die Schulterblätter ziehen zusammen.',
     'O': 'Stock auf 105 cm, Brust hoch; halten, Dehnung vorn in Brust und Schultern.',
     'D132': 'Langsam zurück in die Ausgangsposition.'},
    'Oberkörper aufrecht, Arme gestreckt.', 'Vorbeugen.'),
   seq_of(_CFS_KEYS), {'cam': [-2.85, 1.70, 1.35], 'target': [0.0, 0.1, 0.95], 'lens': 32},
   props=[G.rohr('p:SA', 'p:SB', 0.014, '#B98A55')],
   soll={'A': {'ellbogenR': (0, 4), 'rumpf': (0, 4)}, 'O': {'ellbogenR': (0, 4), 'rumpf': (-4, 3)}})


# ---------- #3067 Brustdehnung auf dem Gymnastikball ----------
# Kniestand, Oberkörper weit vorgeneigt, linke Hand am Boden. Der rechte Arm liegt gestreckt seitlich auf dem Ball (Unterarm
# und Hand). Der Oberkörper sinkt 20 cm und dreht nach links; der Arm schwenkt um den Ball nach oben, dafür rückt die
# Schulter etwas vom Ball weg.
CSB_R, CSB_ARM, CSB_AUF = 0.325, 0.045, 0.50     # Ball, halbe Dicke des Unterarms, Auflage auf der Armlänge
CSB_Z, CSB_BALL, CSB_ROLL = (0.578, 0.378), [0.0, 0.0], 14.0


def csb_rumpf(hx, lean, rolle):
    from ablauf_lib import turn_about
    hy = -0.02
    p = CX['body']((hx, hy, 0.05 + math.sqrt(0.449 ** 2 - hy * hy - hx * hx)), lean, head=lean + 6.0)
    H, C = joint(p, 'root'), joint(p, 'neck')
    ax = [C[i] - H[i] for i in range(3)]
    p = turn_about(p, ['spine'], ax, rolle * 0.4)
    return turn_about(p, CF['UPPER'], ax, rolle)


def csb_pose(e):
    import armdrehung as A
    import numpy as np
    e = round(e, 4)
    z, r = CSB_Z[0] + (CSB_Z[1] - CSB_Z[0]) * e, CSB_R + CSB_ARM
    D = math.hypot(CSB_AUF, r)
    dx = math.sqrt(D * D - (z - CSB_R) ** 2)       # Schulter – Ballmitte, sodass der Arm den Ball berührt
    hx, lean = 0.0, 80.0
    for _ in range(4):
        lean = _bis(lambda a: z - joint(csb_rumpf(hx, a, CSB_ROLL * e), 'upperarmR')[2], 55.0, 125.0)
        if CSB_BALL[0]:
            hx += CSB_BALL[0] + dx - joint(csb_rumpf(hx, lean, CSB_ROLL * e), 'upperarmR')[0]
    p = csb_rumpf(hx, lean, CSB_ROLL * e)
    for sd, x in (('L', 0.09), ('R', -0.09)):
        H = joint(p, 'thigh' + sd)
        p['thigh' + sd] = dir_to('thigh' + sd, [x - H[0], -H[1], 0.05 - H[2]])
        p['shin' + sd] = dir_to('shin' + sd, [0.0, 1.0, 0.0])
        p = mob_fuss(p, sd, [0.0, 1.0, -0.12], [0.0, 0.0, 1.0])
    S = np.array(joint(p, 'upperarmR'))
    if not CSB_BALL[0]:
        CSB_BALL[:] = [float(S[0]) - dx, float(S[1])]
    dy = CSB_BALL[1] - S[1]
    w = math.asin(r / D) - math.asin((z - CSB_R) / D)
    u = A._norm(np.array([-math.cos(w), dy / CSB_AUF, math.sin(w)]))
    unten = np.array([-math.sin(w), 0.0, -math.cos(w)])
    p['upperarmR'] = A._lage('upperarmR', u, np.array([0.0, -1.0, 0.0]))
    p['forearmR'] = A._lage('forearmR', u, A._norm(np.array([0.0, -1.0, 0.0]) + 0.8 * unten))
    hw = w - math.radians(30.0)
    p['handR'] = A._lage('handR', np.array([-math.cos(hw), 0.0, math.sin(hw)]), np.array([-math.sin(hw), 0.0, -math.cos(hw)]))
    p = aok_arm(p, 'L', CSB_HAND, (0.12, -1.0, -0.12), (0.0, 0.0, -1.0), (1.0, 0.55, 0.3), bis=0.0)
    return p


CSB_HAND = (0.20, -0.46, 0.033)
_CSB, _CSB_KEYS = mob_halten(csb_pose)
aok_mv('ex-chest-stretch-on-stability-ball', _CSB,
       ('Kniestand neben dem Ball, Oberkörper weit vorgeneigt, linke Hand unter der Schulter am Boden; rechter Arm gestreckt '
        'zur Seite, Unterarm und Hand auf dem Ball.',
        {'U21': 'Der Oberkörper sinkt und dreht leicht nach links, der linke Ellbogen beugt.',
         'O': 'Rechte Schulter 20 cm tiefer; halten, Dehnung vorn in der rechten Brust und Schulter.',
         'D132': 'Langsam zurück in die Ausgangsposition.'},
        'Arm auf dem Ball, Ball, Knie und linke Hand am Platz.', 'Ball rollt weg.'),
       seq_of(_CSB_KEYS),
       {'cam': [1.25, -2.75, 1.25], 'target': [-0.2, 0.0, 0.40], 'lens': 32, 'knoechel': (0.05, 0.03)},
       props=[G.matte((0.12, 0.05), 'y'), {'t': 'ball', 'r': CSB_R, 'loc': [CSB_BALL[0], CSB_BALL[1], CSB_R], 'color': '#7C8494'}],
       ground='clamp',
       soll={'A': {'ellbogenR': (0, 4)}, 'O': {'ellbogenR': (0, 4)}, 'Weg': {'schulterR': ('A', 'O', (None, None, -20))}})


# ---------- #3068 Kinderpose ----------
# Aus dem Kniestand kippen die Oberschenkel nach hinten, bis das Gesäß auf den Fersen sitzt; der Rumpf rollt nach vorn auf die
# Oberschenkel, die Stirn legt sich auf die Matte, die gestreckten Arme schwenken vor den Kopf.
CPO_OBER = 69.0                                  # Oberschenkel hinter der Senkrechten
CPO_RUMPF = (66.0, 76.0, 97.0, 106.0, 108.0, 112.0)            # Becken, Lende, Brust, obere Brust, Hals, Kopf


def cpo_pose(e):
    import numpy as np
    from lib import torso
    e = round(e, 4)
    a = [x * e for x in CPO_RUMPF]
    t = dict(torso(a[0], spine=a[1], chest=a[2], head=a[5]), upperchest=a[3], neck=a[4], dx=0.0, dy=0.0, dz=0.0)
    m = [(joint(t, 'thighL')[i] + joint(t, 'thighR')[i]) / 2 for i in range(3)]
    w = math.radians(CPO_OBER * e)
    p = dict(t, dx=-m[0], dy=0.449 * math.sin(w) - m[1], dz=0.05 + 0.449 * math.cos(w) - m[2])
    for sd, sx in (('L', 1), ('R', -1)):
        H = joint(p, 'thigh' + sd)
        p['thigh' + sd] = dir_to('thigh' + sd, [sx * 0.11 - H[0], -H[1], 0.05 - H[2]])
        p['shin' + sd] = dir_to('shin' + sd, [0.0, 1.0, 0.0])
        p = mob_fuss(p, sd, [0.0, 1.0, -0.12], [0.0, 0.0, 1.0])
        S = np.array(joint(p, 'upperarm' + sd))
        lang = CX['_blen']('upperarm' + sd) + CX['_blen']('forearm' + sd) - 1e-4
        ende = math.degrees(math.acos(max(-1.0, min(1.0, (S[2] - 0.033) / lang)))) if e == 1.0 else 72.0
        v = math.radians(4.0 + (ende - 4.0) * e)
        d = np.array([sx * (0.10 * (1 - e) + 0.09 * e), -math.sin(v), -math.cos(v)])
        d /= np.linalg.norm(d)
        hand = np.array([d[0], d[1], d[2] * (1 - e) - 0.10 * e])
        p = aok_arm(p, sd, S + lang * d, hand, [-sx * (1 - e), -0.2 * (1 - e), -1.2 * e], (sx * 0.6, 0.6, 0.5), bis=0.0)
    return p


_CPO, _CPO_KEYS = mob_halten(cpo_pose)
aok_mv('ex-childs-pose', _CPO,
       ('Kniestand auf der Matte, Knie hüftbreit, Fußrücken am Boden, Rumpf aufrecht, Arme hängen.',
        {'U21': 'Das Gesäß sinkt auf die Fersen, der Oberkörper rollt nach vorn.',
         'O': 'Oberkörper auf den Oberschenkeln, Stirn auf der Matte, Arme gestreckt vor dem Kopf; halten.',
         'D132': 'Langsam zurück in den Kniestand.'},
        'Knie und Fußrücken am Boden.', 'Gesäß hebt von den Fersen.'),
       seq_of(_CPO_KEYS),
       {'cam': [-3.2, 0.0, 0.50], 'target': [0.0, 0.0, 0.45], 'lens': 32, 'knoechel': (0.05, 0.03)},
       props=[G.matte((0.0, -0.15), 'y')], ground='clamp',
       soll={'A': {'knieR': (90, 5), 'rumpf': (0, 4)}, 'O': {'ellbogenR': (0, 5)}})


# ---------- Nacken im Stand: #3069 Kinn zur Brust, #3070 Kinn zurückziehen ----------
CTC_KINN = (0.0, -0.10, 1.555)                   # Kinnkante des Helms in der Ruhepose


def ctc_pose(hals, kopf):
    """Stand, Arme hängen; Hals um hals und Kopf gegen den Rumpf um hals + kopf Grad nach vorn geneigt."""
    from ablauf_lib import turn
    p = SR['srh_stand']()
    for sd, sx in (('L', 1), ('R', -1)):
        p = SR['srh_arm'](p, sd, [sx * 0.10, 0.0, -1.0], [-sx, 0.0, 0.0])
    return turn(turn(p, ['neck', 'head'], hals, 'x'), ['head'], kopf, 'x')


CTC_CAM = {'cam': [-1.7, -0.02, 1.60], 'target': [0.0, -0.02, 1.42], 'lens': 60}

# ---------- #3069 Nackendehnung Kinn zur Brust ----------
_CTC, _CTC_KEYS = mob_halten(lambda e: ctc_pose(26.0 * e, 26.0 * e))
mv('ex-chin-to-chest-stretch', _CTC,
   ('Stand, Füße hüftbreit, Knie locker, Rumpf aufrecht, Schultern unten, Arme hängen, Blick geradeaus.',
    {'U21': 'Das Kinn sinkt langsam zur Brust.',
     'O': 'Kinn auf der Brust; halten, Dehnung hinten im Nacken.',
     'D132': 'Langsam aufrichten.'},
    'Schultern, Rumpf aufrecht.', 'Rundrücken.'),
   seq_of(_CTC_KEYS), dict(CTC_CAM), soll={'A': {'rumpf': (0, 4)}, 'O': {'rumpf': (0, 4)}})


# ---------- #3070 Kinn zurückziehen ----------
# Der Hals kippt nach hinten, der Kopf gegengleich nach vorn: Er bleibt waagrecht und schiebt 3 cm zurück.
def cht_pose(e):
    from ablauf_lib import carried
    ruhe = carried(ctc_pose(0.0, 0.0), 'head', CTC_KINN)[1]
    w = _bis(lambda x: carried(ctc_pose(-x, x), 'head', CTC_KINN)[1] - ruhe - 0.03, 0.0, 40.0)
    return ctc_pose(-w * e, w * e)


_CHT, _CHT_KEYS = _updown(cht_pose, 24, 72, 24)
mv('ex-chin-tuck', _CHT,
   ('Stand, Füße hüftbreit, Knie locker, Rumpf aufrecht, Schultern unten, Arme hängen, Blick geradeaus.',
    {'O': 'Kinn 3 cm waagrecht nach hinten geschoben (Doppelkinn), Blick geradeaus; 3 s halten.',
     'D111': 'Lösen, Kopf wieder neutral.'},
    'Blick geradeaus, Rumpf und Schultern.', 'Kopf nickt.'),
   seq_of(_CHT_KEYS), dict(CTC_CAM), soll={'A': {'rumpf': (0, 4)}, 'O': {'rumpf': (0, 4)}})


# ---------- Halskreise: #3071 im, #3074 gegen den Uhrzeigersinn ----------
# Stand hüftbreit. Der Kopf neigt aus der Mitte zur Seite, kreist mit 30° Neigung einmal ganz herum (von oben gesehen im
# Uhrzeigersinn: rechte Schulter, hinten, linke Schulter, Brust) und kommt zur Mitte zurück. Hals 12°, Kopf 30°; Blick
# geradeaus, der Kopf dreht sich nicht um die Hochachse.
NCK_HALS, NCK_KOPF = 12.0, 30.0
NCK_EIN = 26                                     # Bilder zum Neigen und zum Aufrichten


def nck_pose(f, richtung):
    from ablauf_lib import turn_about
    p = SR['srh_stand']()
    for sd, sx in (('L', 1), ('R', -1)):
        p = SR['srh_arm'](p, sd, (sx * 0.13, 0.0, -1.0), (-sx, 0.0, 0.0))
    k = min(1.0, f / NCK_EIN, (144 - f) / NCK_EIN)
    k = 0.5 - 0.5 * math.cos(math.pi * k)
    w = math.radians(-50.0 + 360.0 * f / 144)     # 0 rechts, 90 hinten, 180 links, 270 vorn
    achse = [-math.sin(w), -richtung * math.cos(w), 0.0]     # z × Richtung der Neigung
    p = turn_about(p, ['neck'], achse, k * NCK_HALS)
    return turn_about(p, ['head'], achse, k * NCK_KOPF)


def nck_mv(slug, richtung, erst, dann, sinn):
    poses, seq = timed([(f, 'A' if f == 0 else 'K%d' % f, nck_pose(f, richtung)) for f in range(0, 144, 6)], 144)
    mv(slug, poses,
       ('Stand hüftbreit, Knie locker, Rumpf aufrecht, Blick geradeaus; Arme hängen, Schultern locker und tief.',
        {'K30': f'Kopf neigt sich 30° zur {erst} Schulter und kreist langsam {sinn}.',
         'K54': 'Über hinten weiter.',
         'K90': f'Zur {dann} Schulter.',
         'K126': 'Kinn zur Brust, dann zurück zur Mitte.'},
        'Schultern, Rumpf.', 'Schnell kreisen; Schultern ziehen hoch.'),
       seq_of(seq), {'cam': [0.0, -3.2, 1.60], 'target': [0.0, 0.0, 1.45], 'lens': 60},
       soll={'A': {'rumpf': (0, 3)}, 'K54': {'rumpf': (0, 3)}})
    M['a-' + slug[3:]].update(cam=[0.0, -3.2, 1.60], target=[0.0, 0.0, 1.42], lens=95)  # nah an Kopf und Schultern


nck_mv('ex-clockwise-neck-circles', 1, 'rechten', 'linken', 'im Uhrzeigersinn')


# ---------- #3072 Kobra-Dehnung ----------
# Bauchlage, Hände flach neben den Schultern, bleiben am Platz. Die Arme strecken bis 15° Ellbogen; die Wirbelsäule biegt
# sich so weit nach hinten, dass die Schultergelenke genau um die Armlänge über den Händen liegen. Becken bleibt liegen.
COB_BIEGE = (8.0, 38.0, 61.0, 66.0, 58.0, 62.0)            # Becken, Lende, Brust, obere Brust, Hals, Kopf bei k = 1
COB_HAND = (0.235, 0.033)


def cob_rumpf(k):
    p = SR['upb_body'](0.0)
    for b, w in zip(('root', 'spine', 'chest', 'upperchest', 'neck', 'head'), COB_BIEGE):
        from ablauf_lib import turn
        p[b] = turn(p, [b], -w * k, 'x')[b]
    for sd in 'LR':
        from ablauf_lib import turn
        p['clav' + sd] = turn(p, ['clav' + sd], -COB_BIEGE[3] * k, 'x')['clav' + sd]
    return dict(p, dz=p['dz'] + 0.138 - joint(p, 'thighR')[2])


def cob_weit(k, hy):
    p = cob_rumpf(k)
    S = joint(p, 'upperarmR')
    return math.dist(S, [-COB_HAND[0], hy, COB_HAND[1]])


COB_Y = [joint(cob_rumpf(0.0), 'upperarmR')[1]]
_l1, _l2 = CX['_blen']('upperarmR'), CX['_blen']('forearmR')
COB_ARM = math.sqrt(_l1 ** 2 + _l2 ** 2 + 2 * _l1 * _l2 * math.cos(math.radians(15.0)))
COB_K = _bis(lambda k: COB_ARM - cob_weit(k, COB_Y[0]), 0.3, 1.6)


def cob_pose(e):
    p = cob_rumpf(COB_K * round(e, 4))
    for sd, sx in (('L', 1), ('R', -1)):
        p = aok_arm(p, sd, (sx * COB_HAND[0], COB_Y[0], COB_HAND[1]), (sx * 0.06, -1.0, -0.12), (0.0, 0.0, -1.0),
                    (sx * 0.45, 1.0, 0.5), bis=0.0)
    return p


_COB, _COB_SEQ = aok_halten(cob_pose)
aok_mv('ex-cobra-stretch', _COB,
       ('Bauchlage auf der Matte, Beine lang, Fußrücken am Boden; Hände flach neben den Schultern, Ellbogen am Körper.',
        {'U18': 'Die Arme drücken den Oberkörper hoch, Wirbel für Wirbel.',
         'O': 'Ellbogen 15° gebeugt, Dehnung im Bauch; halten, Schultern tief.',
         'D132': 'Langsam ablegen.'},
        'Becken und Beine am Boden, Hände.', 'Schultern zu den Ohren.'),
       seq_of(_COB_SEQ), {'cam': [-3.3, 0.0, 0.45], 'target': [0.0, 0.0, 0.30], 'lens': 32}, ground='floor',
       props=[G.matte((0.0, 0.32), 'y')], soll={'O': {'ellbogenR': (15, 3), 'ellbogenL': (15, 6)}})


# ---------- #3073 Couch Stretch ----------
# Halbkniestand vor der quer stehenden Flachbank: rechtes Knie auf dem 5-cm-Kissen, Unterschenkel fast senkrecht vor der
# Bankkante, Spann auf dem Polster; linker Fuß 60 cm vor dem Knie. Der Rumpf richtet sich auf, die Hüfte schiebt 5 cm vor;
# die Hände bleiben auf dem linken Knie.
COU_KNIE = (-0.09, 0.0, 0.105)
COU_FUSS = 0.485                                 # rechtes Sprunggelenk: Spann auf dem Polster (44 cm)


def cou_pose(e):
    import numpy as np
    e = round(e, 4)
    lean, hy = 41.0 * (1.0 - e), -0.15 - 0.05 * e
    hz = COU_KNIE[2] + math.sqrt(CX['_blen']('thighR') ** 2 - hy * hy)
    p = CX['body']((0.0, hy, hz), lean, head=0.35 * lean)
    H = np.array(joint(p, 'thighR'))
    fuss = [COU_KNIE[0], math.sqrt(CX['_blen']('shinR') ** 2 - (COU_FUSS - COU_KNIE[2]) ** 2), COU_FUSS]
    p = aok_bein(p, 'R', fuss, (0.0, -1.0, -0.5))
    p = mob_fuss(p, 'R', [0.0, 1.0, -0.10], [0.0, 0.1, 1.0])
    p = aok_bein(p, 'L', [0.10, -0.57, 0.088], (0.0, -1.0, 0.4))
    p['footL'] = dir_to('footL', [0.0, -0.989, -0.148])
    K, H = np.array(joint(p, 'shinL')), np.array(joint(p, 'thighL'))
    t = (K - H) / np.linalg.norm(K - H)
    oben = np.cross([1.0, 0, 0], t)
    oben = oben if oben[2] > 0 else -oben
    for sd, sx, l in (('L', 1, 0.045), ('R', -1, 0.140)):   # hintereinander auf dem Knie
        p = aok_arm(p, sd, K - l * t + 0.074 * oben + np.array([sx * 0.012, 0, 0]), t * 0.9 - 0.2 * oben + np.array([-sx * 0.35, 0, 0]),
                    -oben, (sx * 1.0, 0.4, -0.3))
    return p


_COU, _COU_SEQ = aok_halten(cou_pose)
aok_mv('ex-couch-stretch', _COU,
       ('Halbkniestand mit dem Rücken zur Bank: rechtes Knie auf dem Kissen, Unterschenkel steil an der Bank, Spann auf dem '
        'Polster; linker Fuß flach 60 cm davor, Knie 90°; Rumpf 41° vorgeneigt, Hände auf dem linken Knie.',
        {'U18': 'Der Oberkörper richtet sich auf, die Hüfte schiebt nach vorn.',
         'O': 'Rumpf senkrecht, Gesäß rechts fest; halten, Dehnung vorn an Oberschenkel und Hüfte.',
         'D132': 'Langsam zurück in die Ausgangsposition.'},
        'Becken gerade, beide Füße, rechtes Knie.', 'Hohlkreuz.'),
       seq_of(_COU_SEQ), {'cam': [-3.2, -0.25, 0.80], 'target': [0.0, -0.2, 0.60], 'lens': 32, 'knoechel': (0.05, 0.03)},
       props=G.flachbank(0.0, 0.10 + 0.145, laengs='x')
       + [G.quader(COU_KNIE[0] - 0.17, COU_KNIE[0] + 0.11, -0.13, 0.09, 0.0, 0.05, '#5A6070')],
       soll={'A': {'rumpf': (41, 3), 'knieL': (90, 6)}, 'O': {'rumpf': (0, 3)},
             'Weg': {'hueftR': ('A', 'O', (None, 5, None))}})


# ---------- #3074 Halskreise gegen den Uhrzeigersinn ----------
nck_mv('ex-counterclockwise-neck-circles', -1, 'linken', 'rechten', 'gegen den Uhrzeigersinn')


# ---------- #3075 Überkreuz-Dehnung der Oberschenkelrückseite ----------
# Stand, linker Fuß 26 cm hinter und rechts neben dem rechten; beide Beine gestreckt und gekreuzt. Der Rumpf beugt aus Hüfte
# und rundem Rücken vor (CHS_LEAN gelöst), bis die Fingerspitzen beiderseits an den linken Zehen liegen.
CHS_FUSS = {'L': (-0.10, 0.23), 'R': (0.08, -0.03)}


def chs_rumpf(e, lean):
    rnd = 34.0 * e
    hy = 0.10                                   # so sind beide gekreuzten Beine gleich lang

    def hoch(z):
        return CX['body']((0.0, hy, z), lean, head=lean)

    def frei(z):
        q = hoch(z)
        return max(math.dist(joint(q, 'thigh' + sd), [x, y, 0.088]) - CX['_blen']('thigh' + sd) - CX['_blen']('shin' + sd)
                   for sd, (x, y) in CHS_FUSS.items())
    p = hoch(_bis(lambda z: frei(z) + 2e-4, 0.6, 1.0))
    p.update(spine=lean + rnd / 3, chest=lean + rnd, upperchest=lean + rnd, neck=lean + rnd, head=lean + rnd)
    for sd, (x, y) in CHS_FUSS.items():
        p = aok_bein(p, sd, [x, y, 0.088], (0.0, -1.0, 0.0))
        p['foot' + sd] = dir_to('foot' + sd, [0.0, -0.989, -0.148])
    from ablauf_lib import turn
    return turn(p, CHS_OBEN, CHS_NEIGE * e, 'y')  # der hängende Oberkörper neigt sich nach rechts, zum linken Fuß


CHS_NEIGE = 6.3
CHS_OBEN = ['spine', 'chest', 'upperchest', 'neck', 'head'] + [b + sd for sd in 'LR' for b in ('clav', 'upperarm', 'forearm', 'hand')]


def chs_ziel(sd):
    sx = 1 if sd == 'L' else -1
    return [CHS_FUSS['L'][0] + sx * 0.062, CHS_FUSS['L'][1] - 0.175, 0.045]


def chs_weit(lean):
    p = chs_rumpf(1.0, lean)
    return max(math.dist(joint(p, 'upperarm' + sd), chs_ziel(sd)) for sd in 'LR')


CHS_LEAN = _bis(lambda a: CA['_arm_len']('R') + 0.55 * CX['_blen']('handR') - 0.004 - chs_weit(a), 60.0, 125.0)


def chs_pose(e):
    import numpy as np
    e = round(e, 4)
    p = chs_rumpf(e, CHS_LEAN * e)
    for sd, sx in (('L', 1), ('R', -1)):
        S = np.array(joint(p, 'upperarm' + sd))
        d = np.array(chs_ziel(sd)) - S
        r = np.linalg.norm(d)
        a = np.array([sx * 0.13, -0.02, -1.0])
        a = a / np.linalg.norm(a) * (1 - e) + d / r * e
        a = a / np.linalg.norm(a)
        voll = CA['_arm_len'](sd) + 0.55 * CX['_blen']('hand' + sd) - 1e-3
        p = aok_arm(p, sd, S + a * (voll + (min(voll, r) - voll) * e), a, (-sx * 1.0, 0.0, 0.0), (sx * 0.6, -0.4, 0.3), bis=1.0)
    return p


_CHS, _CHS_SEQ = aok_halten(chs_pose)
aok_mv('ex-crossbody-hamstring-stretch', _CHS,
       ('Stand, linker Fuß gekreuzt hinter dem rechten, beide Knie gestreckt; Arme hängen neben dem Körper.',
        {'U18': 'Der Oberkörper beugt vor, die Hände gleiten an den Beinen nach unten.',
         'O': 'Fingerspitzen an den linken Zehen; halten, Dehnung hinten am linken Bein.',
         'D132': 'Langsam aufrichten.'},
        'Knie gestreckt, Füße.', 'Ruck.'),
       seq_of(_CHS_SEQ), {'cam': [-3.0, -1.1, 0.90], 'target': [0.0, 0.0, 0.70], 'lens': 32},
       soll={'A': {'knieL': (2, 4), 'knieR': (2, 6)}, 'O': {'knieL': (2, 5), 'knieR': (2, 6)}})


# ---------- #3076 Beinschwünge über Kreuz ----------
# Blick zur Wand, Hände auf Schulterhöhe daran, Rumpf 12° vorgeneigt. Das gestreckte rechte Bein pendelt 100 cm breit: links
# läuft es 27° nach vorn versetzt vor dem Standbein vorbei, rechts außen in der Körperebene.
CBS_WAND, CBS_LEAN, CBS_Z = 0.70, 12.0, 1.36
CBS_BEIN_L = CX['_blen']('thighL') + CX['_blen']('shinL') - 2e-4
CBS_X = (0.41, -0.59)                            # Sprunggelenk rechts: Umkehrpunkt links, Umkehrpunkt außen


def cbs_pose(e):
    """e = 0 links über Kreuz, 1 rechts außen."""
    e = round(e, 4)
    hz = 0.088 + math.sqrt(CBS_BEIN_L ** 2 - 0.017 ** 2)
    p = CX['body']((-0.01, 0.0, hz), CBS_LEAN, head=2.0)
    p = aok_bein(p, 'L', [0.045, 0.0, 0.088], (0.0, -1.0, 0.0))
    p['footL'] = dir_to('footL', [0.06, -0.989, -0.148])
    H, x = joint(p, 'thighR'), CBS_X[0] + (CBS_X[1] - CBS_X[0]) * e
    y = -0.38 * (1.0 - e) ** 0.8 - 0.03 * e
    v = [x - H[0], y, 0.0]
    v[2] = -math.sqrt(WDW_BEIN ** 2 - v[0] ** 2 - v[1] ** 2)
    p = aok_bein(p, 'R', [H[i] + v[i] for i in range(3)], (0.0, -1.0, 0.0), 25.0)
    for sd, sx in (('L', 1), ('R', -1)):            # Handfläche an der Wand, Finger nach oben
        p = aok_arm(p, sd, (sx * 0.27, -CBS_WAND + 0.020, CBS_Z), (sx * 0.08, -0.13, 1.0), (0.0, -1.0, 0.0),
                    (sx * 0.45, 0.2, -1.0))
    return p


_CBS, _CBS_KEYS = _updown(cbs_pose, 19, 0, 19)
aok_mv('ex-crossbody-leg-swings', _CBS,
       ('Stand mit Blick zur Wand, Fuß 70 cm davor, beide Hände auf Schulterhöhe an der Wand; das gestreckte rechte Bein ist '
        'links vor dem Standbein.',
        {'O': 'Das rechte Bein ist nach rechts außen geschwungen, Knöchel 26 cm hoch.',
         'D34': 'Zurück vor dem linken Bein vorbei nach links.'},
        'Oberkörper, Standbein.', 'Rumpf dreht mit.'),
       seq_of(_CBS_KEYS), {'cam': [0.0, 3.4, 0.80], 'target': [-0.05, 0.0, 0.85], 'lens': 32}, props=wdw_wand(CBS_WAND),
       soll={'A': {'knieR': (0, 3), 'knieL': (0, 6)}, 'O': {'knieR': (0, 3)},
             'Weg': {'knoechelR': ('A', 'O', (-100, None, None))}})


# ---------- #3077 Überkreuz-Ausfallschritt rückwärts ----------
# Der rechte Fuß wandert 70 cm schräg hinter den linken (45 cm nach links, 54 cm nach hinten) und setzt auf dem Ballen auf;
# das rechte Knie sinkt bis 10 cm über den Boden, der Rumpf bleibt aufrecht. Hände an den Hüften.
LU = _load('ablauf_lunge')
CRL_WEG, CRL_BALLEN = (0.44, 0.545), 0.165       # Weg des rechten Fußes, Höhe des Sprunggelenks auf dem Ballen


def crl_pose(e):
    import numpy as np
    e = round(e, 4)
    st, b = min(1.0, e / 0.55), max(0.0, (e - 0.25) / 0.75)              # zuerst der Schritt, dann die Tiefe
    st = 0.5 - 0.5 * math.cos(math.pi * st)
    hub = 0.05 * math.sin(math.pi * st)
    fuss = [-0.125 + CRL_WEG[0] * st, CRL_WEG[1] * st, 0.088 + (CRL_BALLEN - 0.088) * st + hub]
    hx, hy = 0.055 * st, 0.02 + 0.20 * st

    def pose(hz):
        p = LU['hands_on_hips'](CX['body']((hx, hy, hz), 6.0 * b, head=2.0 * b))
        p = aok_bein(p, 'L', [0.125, 0.0, 0.088], (0.10, -1.0, 0.0))
        return aok_bein(p, 'R', fuss, (0.05, -1.0, -0.25 * b))
    tief = _bis(lambda z: joint(pose(z), 'shinR')[2] - 0.155, 0.35, 0.80) if CRL_TIEF is None else CRL_TIEF
    p = pose(CRL_OBEN + (tief - CRL_OBEN) * b)
    p['footL'] = dir_to('footL', [0.0, -0.989, -0.148])
    w = math.radians(8.5 + 46.5 * st)
    p['footR'] = dir_to('footR', [-0.10 * st, -math.cos(w), -math.sin(w)])
    return p


CRL_OBEN, CRL_TIEF = 0.930, None
_CRL, _CRL_KEYS = _updown(crl_pose, 34, 0, 38)
aok_mv('ex-crossover-reverse-lunge', _CRL,
       ('Stand hüftbreit, Knie locker, Rumpf aufrecht, Hände an den Hüften.',
        {'U20': 'Der rechte Fuß setzt schräg hinter dem linken auf dem Ballen auf.',
         'O': 'Beide Knie gebeugt, rechtes Knie 10 cm über dem Boden; der linke Fuß bleibt flach.',
         'D66': 'Über das linke Bein aufrichten, rechter Fuß zurück neben den linken.'},
        'Oberkörper aufrecht.', 'Knie fällt nach innen.'),
       seq_of(_CRL_KEYS), {'cam': [0.0, -3.5, 0.80], 'target': [0.05, 0.1, 0.80], 'lens': 32},
       soll={'O': {'rumpf': (6, 3)}, 'Weg': {'knoechelR': ('A', 'O', (44, -54.5, None))}})


# ---------- #3078 Tänzer-Dehnung ----------
# Rückenlage, linkes Bein gestreckt. Das rechte Knie sinkt 90° gebeugt über den Körper nach links bis auf die Matte, das
# Becken rollt 60° mit, beide Schultern bleiben liegen. Die linke Hand kommt aus der T-Lage auf das Knie.
DNS_ROLL = 60.0


def dns_pose(e):
    import numpy as np
    from ablauf_lib import turn, turn_about
    e = round(e, 4)
    p = KF['supine'](0.0)
    sz = joint(p, 'upperarmR')[2]
    b0 = [(joint(p, 'thighL')[i] + joint(p, 'thighR')[i]) / 2 for i in range(3)]
    r = DNS_ROLL * e
    for n, k in (('root', 1.0), ('spine', 0.66), ('chest', 0.33), ('upperchest', 0.08)):
        p = turn_about(p, [n], [0.0, 1.0, 0.0], r * k)
    p = turn_about(p, ['neck'], [0.0, 1.0, 0.0], -18.0 * e)
    p = turn_about(p, ['head'], [0.0, 1.0, 0.0], -50.0 * e)
    b1 = [(joint(p, 'thighL')[i] + joint(p, 'thighR')[i]) / 2 for i in range(3)]
    z = b0[2] + 0.055 * math.sin(math.radians(r))
    p['dy'] += b0[1] - b1[1]

    def neig(a):
        q = turn(p, ['root', 'spine', 'chest', 'upperchest'], a, 'x')
        return dict(q, dz=q['dz'] + z - (joint(q, 'thighL')[2] + joint(q, 'thighR')[2]) / 2)

    def hoch(a):
        q = neig(a)
        return (joint(q, 'upperarmL')[2] + joint(q, 'upperarmR')[2]) / 2 - sz
    p = neig(_bis(hoch, -25.0, 25.0))
    H = np.array(joint(p, 'thighL'))
    v = np.array([0.03 + 0.02 * e, 0.0, 0.085 - H[2]])
    v[1] = -math.sqrt(CBS_BEIN_L ** 2 - v[0] ** 2 - v[2] ** 2)
    p = aok_bein(p, 'L', H + v, (0.7 * e, 0.0, 1.0))
    p = mob_fuss(p, 'L', [0.10 + 0.55 * e, -0.35, 0.90 - 0.3 * e], [0.0, -1.0, -0.3])
    H = np.array(joint(p, 'thighR'))
    lt, ls = CX['_blen']('thighR'), CX['_blen']('shinR')
    w1 = math.degrees(math.pi / 2 + math.asin(min(1.0, (H[2] - 0.075) / lt)))      # Knie auf der Matte
    w = math.radians(w1 * e)
    K = H + lt * np.array([math.sin(w), 0.0, math.cos(w)])
    fz = -0.02 * e
    p = aok_bein(p, 'R', K + ls * np.array([0.0, -math.sqrt(1 - fz * fz), fz]), K - H, 25.0 * e)
    for sd, sx in (('L', 1), ('R', -1)):
        S = np.array(joint(p, 'upperarm' + sd))
        ziel, h, f = np.array([S[0] + sx * 0.575, S[1] + 0.0, 0.035]), np.array([sx * 1.0, 0.0, -0.02]), np.array([0, 0, 1.0])
        pol = np.array([sx * 0.2, 0.5, -0.1])
        if sd == 'L':                              # Hand von der Matte auf das Knie
            g = min(1.0, max(0.0, (e - 0.05) / 0.75))
            g = g * g * (3 - 2 * g)
            nor = np.array([-math.cos(w), 0.0, math.sin(w)])            # außen am Oberschenkel, am Umkehrpunkt oben
            knie = H + 0.90 * (K - H) + 0.075 * nor
            f1 = -nor
            ziel = (1 - g) * ziel + g * knie + np.array([0, 0, 0.10 * math.sin(math.pi * g)])
            h = (1 - g) * h + g * np.array([0.25, -0.95, 0.0])
            a = math.radians(180.0 * g)                               # Handfläche dreht über vorn nach unten
            f = np.array([0.0, -math.sin(a), math.cos(a)]) if g < 1 else f1
            pol = np.array([1.0, 0.3, 0.3])
        p = aok_arm(p, sd, ziel, h, f, pol)
    return p


_DNS, _DNS_KEYS = mob_halten(dns_pose)
aok_mv('ex-dancers-stretch', _DNS,
       ('Rückenlage auf der Matte, linkes Bein gestreckt, rechtes Knie 90° über der Hüfte, Arme in T.',
        {'U21': 'Das rechte Knie sinkt quer über den Körper, die linke Hand legt sich darauf.',
         'O': 'Rechtes Knie links auf der Matte, linke Hand drückt darauf, Kopf nach rechts gedreht, beide Schultern liegen; halten.',
         'D132': 'Langsam zurück in die Ausgangsposition.'},
        'Schultern.', 'Schulter hebt.'),
       seq_of(_DNS_KEYS), {'cam': [0.0, -1.1, 2.90], 'target': [0.0, -0.45, 0.10], 'lens': 32, 'knoechel': (0.05, 0.03)},
       props=[G.matte((0.0, -0.45), 'y')], soll={'A': {'knieR': (90, 3), 'knieL': (0, 3)}, 'O': {'knieR': (90, 5), 'knieL': (0, 3)}})


# ---------- #3079 Tiefe Hocke halten ----------
# Fersen 45 cm auseinander, Zehen 20° nach außen. Aus dem Stand sinken die Hüftgelenke auf 33 cm (Gesäß dicht über den
# Fersen), Knie über den Zehen; die Hände liegen vor der Brust aneinander, die Ellbogen drücken innen gegen die Knie.
DSH = {'x': 0.225, 'aus': 20.0, 'hy': (0.02, 0.17), 'hz': (0.915, 0.33), 'lean': (0.0, 30.0)}


def dsh_pose(e):
    import numpy as np
    from ablauf_lib import carried
    from lib import _matrix
    e = round(e, 4)
    hy = DSH['hy'][0] + (DSH['hy'][1] - DSH['hy'][0]) * math.sin(math.pi / 2 * e)
    lean = DSH['lean'][1] * math.sin(math.pi / 2 * e)
    p = CX['body']((0.0, hy, DSH['hz'][0] + (DSH['hz'][1] - DSH['hz'][0]) * e), lean, head=0.35 * lean)
    a = math.radians(DSH['aus'])
    for sd, sx in (('L', 1), ('R', -1)):
        p = aok_bein(p, sd, [sx * DSH['x'], 0.0, 0.088], (sx * (0.36 + 0.47 * e), -1.0, 0.0))
        p['foot' + sd] = dir_to('foot' + sd, [sx * math.sin(a) * 0.989, -math.cos(a) * 0.989, -0.148])
    m = np.array(_matrix('chest', p['chest']))
    for sd, sx in (('L', 1), ('R', -1)):
        ziel = np.array(carried(p, 'chest', [sx * 0.019, -0.27 - 0.03 * e, 1.32 - 0.03 * e]))
        p = aok_arm(p, sd, ziel, m @ np.array([0.0, -0.30, 1.0]), (-sx * 1.0, 0.0, 0.0), (sx * (0.9 - 0.75 * e), -0.15 - 0.2 * e, -0.8 - 0.2 * e))
    return p


_DSH, _DSH_KEYS = mob_halten(dsh_pose)
aok_mv('ex-deep-squat-hold', _DSH,
       ('Stand, Fersen 45 cm auseinander, Zehen 20° außen, Rumpf aufrecht; Hände vor der Brust aneinander.',
        {'O': 'Tiefste Hocke: Fersen am Boden, Knie über den Zehen, Ellbogen drücken innen gegen die Knie; halten.',
         'D132': 'Langsam zurück in den Stand.'},
        'Fersen am Boden.', 'Fersen heben; Rundrücken.'),
       seq_of(_DSH_KEYS), {'cam': [-2.4, -2.4, 0.70], 'target': [0.0, 0.0, 0.80], 'lens': 32},
       soll={'O': {'rumpf': (30, 3), 'becken': (None, None, 33)}})


# ---------- #3080 Schulterdehnung (Deltamuskel) ----------
# Stand hüftbreit. Der linke Arm geht gestreckt auf Schulterhöhe waagrecht von der Seite quer vor die Brust; die rechte Hand
# fasst ihn von vorn am Oberarm kurz über dem Ellbogen und zieht ihn 10 cm an die Brust.
DLS_QUER = (120.0, 146.0)                        # Winkel des linken Arms von der Seite über vorn: gefasst, herangezogen


def dls_pose(e):
    import numpy as np
    e = round(e, 4)
    a, z = min(1.0, e / 0.65), max(0.0, (e - 0.65) / 0.35)
    g = a * a * (3 - 2 * a)
    zug = z * z * (3 - 2 * z)
    p = SR['srh_stand']()
    q = HP['retract'](p, -18.0)
    p['clavL'] = [u + (v - u) * g for u, v in zip(p['clavL'], q['clavL'])] if isinstance(p.get('clavL'), list) else (
        q['clavL'] if g > 0.999 else dir_to('clavL', [0.159, 0.053 - 0.05 * g, 0.015]))
    w = math.radians(DLS_QUER[0] * g + (DLS_QUER[1] - DLS_QUER[0]) * zug)
    d = np.array([math.cos(w), -math.sin(w), 0.0])
    p = SR['srh_arm'](p, 'L', d, (0.0, 0.0, -1.0))
    S = np.array(joint(p, 'upperarmL'))
    vorn = np.array([math.sin(w), math.cos(w), 0.0])                 # weg von der Brust
    fass = S + 0.215 * d + 0.066 * vorn
    haengt = np.array(joint(p, 'upperarmR')) + np.array([-0.10, -0.10, -0.57])
    b = min(1.0, max(0.0, (e - 0.10) / 0.55))
    b = b * b * (3 - 2 * b)
    ziel = (1 - b) * haengt + b * fass + np.array([-0.05, -0.16, 0.0]) * math.sin(math.pi * b)
    c = math.radians(180.0 * b)
    h = np.array([0.35 * b, -math.sin(c) * 0.7, -math.cos(c)])
    f = (1 - b) * np.array([1.0, 0.2, 0.0]) + b * -vorn
    return aok_arm(p, 'R', ziel, h, f, (-0.7, 0.2 - 0.6 * b, -1.0))


_DLS, _DLS_KEYS = mob_halten(dls_pose)
aok_mv('ex-delt-stretch', _DLS,
       ('Stand hüftbreit, Knie locker, Rumpf aufrecht; linker Arm gestreckt auf Schulterhöhe zur Seite, rechter Arm hängt.',
        {'U24': 'Der linke Arm ist quer vor der Brust, die rechte Hand fasst ihn von vorn über dem Ellbogen.',
         'O': 'Die rechte Hand zieht den gestreckten linken Arm 10 cm an die Brust; halten, Schultern bleiben unten.',
         'D132': 'Langsam zurück in die Ausgangsposition.'},
        'Schultern unten.', 'Rumpf dreht.'),
       seq_of(_DLS_KEYS), {'cam': [0.0, -3.2, 1.40], 'target': [0.0, 0.0, 1.10], 'lens': 40},
       soll={'A': {'ellbogenL': (0, 3)}, 'O': {'ellbogenL': (0, 3), 'rumpf': (0, 3)}})


# ---------- #3081 Brustdehnung im Türrahmen ----------
# Der linke Unterarm liegt senkrecht hinten am Pfosten und bleibt am Platz (Ellbogen 147 cm). Der linke Fuß geht 40 cm vor, der
# Oberkörper schiebt sich 15 cm durch den Rahmen und dreht 10° nach rechts; so bleibt der Oberarm gleich lang.
DPS_ELL = (0.0, 1.47)                            # linker Ellbogen: y, Höhe
DPS_OBEN = ['spine', 'chest', 'upperchest', 'neck', 'head'] + [b + sd for sd in 'LR' for b in ('clav', 'upperarm', 'forearm', 'hand')]


def dps_rumpf(e, dx):
    from ablauf_lib import turn
    hy = -0.15 * e

    def hoch(z):
        return CX['body']((dx, hy, z), 0.0, head=0.0)
    lang = WDW_BEIN - 0.003

    def weit(z):
        q = hoch(z)
        return max(math.dist(joint(q, 'thighR'), [-0.125, 0.0, 0.088]), math.dist(joint(q, 'thighL'), [0.125, -0.40 * e, 0.088])) - lang
    p = turn(hoch(_bis(weit, 0.6, 1.0)), DPS_OBEN, -10.0 * e, 'z')
    v = min(1.0, e / 0.85)
    p = aok_bein(p, 'R', [-0.125, 0.0, 0.088], (0.0, -1.0, 0.0))
    p = aok_bein(p, 'L', [0.125, -0.40 * v, 0.088 + 0.06 * math.sin(math.pi * v)], (0.0, -1.0, 0.0))
    for sd in 'LR':
        p['foot' + sd] = dir_to('foot' + sd, [0.0, -0.989, -0.148])
    return p


def dps_ellbogen(p):
    """Ellbogen links auf DPS_ELL, so weit außen, wie der Oberarm reicht."""
    S = joint(p, 'upperarmL')
    a, b = DPS_ELL[0] - S[1], DPS_ELL[1] - S[2]
    return [S[0] + math.sqrt(CX['_blen']('upperarmL') ** 2 - a * a - b * b), DPS_ELL[0], DPS_ELL[1]]


DPS_X = dps_ellbogen(dps_rumpf(0.0, 0.0))[0]


def dps_pose(e):
    e = round(e, 4)
    p = dps_rumpf(e, _bis(lambda dx: dps_ellbogen(dps_rumpf(e, dx))[0] - DPS_X, -0.05, 0.25))
    E = dps_ellbogen(p)
    W = [E[0], E[1], E[2] + CX['_blen']('forearmL')]
    p = aok_arm(p, 'L', W, (0.0, 0.0, 1.0), (0.0, -1.0, 0.0), (1.0, 0.0, -1.0), bis=0.0)
    R = joint(p, 'upperarmR')
    return aok_arm(p, 'R', [R[0] - 0.07, R[1] - 0.05, R[2] - 0.60], (0.0, -0.06, -1.0), (1.0, 0.0, 0.0), (-0.4, 0.8, 0.0))


def dps_rahmen():
    y1 = DPS_ELL[0] - 0.045
    a, b = DPS_X - 0.055, DPS_X - 0.055 - 0.95
    return [G.quader(a, a + 0.09, y1 - 0.10, y1, 0.0, 2.12, '#5A6070'), G.quader(b - 0.09, b, y1 - 0.10, y1, 0.0, 2.12, '#5A6070'),
            G.quader(b - 0.09, a + 0.09, y1 - 0.10, y1, 2.12, 2.21, '#5A6070')]


_DPS, _DPS_KEYS = mob_halten(dps_pose)
aok_mv('ex-doorway-pectoral-stretch', _DPS,
       ('Aufrechter Stand hüftbreit im Türrahmen, linker Oberarm seitlich, Ellbogen knapp 90°, Unterarm senkrecht hinten am linken '
        'Pfosten (Ellbogen 147 cm); rechter Arm hängt.',
        {'O': 'Linker Fuß 40 cm vorn, der Oberkörper ist 15 cm durch den Rahmen geschoben und 10° nach rechts gedreht; halten, '
              'Dehnung in Brust und vorderer Schulter.',
         'D130': 'Langsam zurück in die Ausgangsposition.'},
        'Unterarm am Rahmen.', 'Hohlkreuz.'),
       seq_of(_DPS_KEYS), {'cam': [-2.9, -1.7, 1.90], 'target': [0.0, -0.05, 1.02], 'lens': 32}, props=dps_rahmen(),
       soll={'A': {'ellbogenL': (86, 4), 'rumpf': (0, 3)},
             'O': {'ellbogenL': (78, 5), 'rumpf': (0, 4)},
             'Weg': {'knoechelL': ('A', 'O', (0, 40, 0))}})


# ---------- #3082 Herabschauender Hund ----------
# Hände und Fußballen bleiben am Platz. Aus dem Vierfüßlerstand mit aufgestellten Zehen lösen sich die Knie, die Hüfte geht auf
# geradem Weg nach oben hinten, bis Beine gestreckt sind und Arme und Rücken eine Linie bilden (DWD_ENDE gelöst).
DWD_HAND = {'L': (0.18, -0.46, 0.033), 'R': (-0.18, -0.46, 0.033)}
DWD_FUSS = (42.0, 7.0)                           # Ferse gegen die flache Sohle angehoben: Zehen aufgestellt, Ferse 3 cm hoch
DWD_ARM = sum(CX['_blen'](n + sd) for n in ('upperarm', 'forearm') for sd in 'LR') / 2 - 3e-4


def dwd_knoechel(h):
    """Sprunggelenk (y, z), wenn der Fuß um die Zehenspitzen h Grad angehoben ist; die Zehenspitzen bleiben am Platz."""
    f = CX['_blen']('footR') * math.cos(math.radians(8.5)) + 0.055

    def lage(g):
        g = math.radians(g)
        return f * math.cos(g) - 0.088 * math.sin(g), f * math.sin(g) + 0.088 * math.cos(g)
    y0, z0 = lage(DWD_FUSS[0])
    y, z = lage(h)
    return math.sqrt(CX['_blen']('shinR') ** 2 - (z0 - 0.05) ** 2) - y0 + y, z + 0.004


def dwd_rumpf(hy, hz, zu=0.0):
    """Rumpf zur Hüfte so geneigt, dass die Schultern eine Armlänge über den Händen sind; dazu Rest bis zur Streckung."""
    def frei(lean):
        p = CX['body']((0.0, hy, hz), lean, head=lean - 4.0)
        return sum(math.dist(joint(p, 'upperarm' + sd), DWD_HAND[sd]) for sd in 'LR') / 2 - DWD_ARM
    linie = 90.0 + math.degrees(math.atan2(hz - 0.033, hy + 0.46))
    best = min((linie - 12 + k for k in range(25)), key=frei)
    return (CX['body']((0.0, hy, hz), _bis(frei, best - 90.0, best), head=None), frei(best))


def dwd_ende():
    ky, kz = dwd_knoechel(DWD_FUSS[1])

    def hip(a):
        a = math.radians(a)
        r = WDW_BEIN - 0.002
        return ky - r * math.cos(a), kz + r * math.sin(a)
    return hip(_bis(lambda a: dwd_rumpf(*hip(a))[1] + 0.002, 40.0, 100.0))


DWD_ENDE = dwd_ende()


def dwd_pose(e):
    e = round(e, 4)
    p = dwd_rumpf(DWD_ENDE[0] * e, 0.499 + (DWD_ENDE[1] - 0.499) * e)[0]
    w = DWD_FUSS[0] + (DWD_FUSS[1] - DWD_FUSS[0]) * e
    y, z = dwd_knoechel(w)
    for sd, sx in (('L', 1), ('R', -1)):
        p = aok_bein(p, sd, (sx * 0.09, y, z), (0.0, -1.0, -0.6))
        p['foot' + sd] = dir_to('foot' + sd, [0.0, -math.cos(math.radians(w + 8.5)), -math.sin(math.radians(w + 8.5))])
        p = aok_arm(p, sd, DWD_HAND[sd], (sx * 0.05, -1.0, -0.12), (0.0, 0.0, -1.0), (sx * 0.5, 1.0, 0.0), bis=0.0)
    return p


_DWD, _DWD_KEYS = mob_halten(dwd_pose)
aok_mv('ex-downward-dog', _DWD,
       ('Vierfüßlerstand auf der Matte, Hände schulterbreit unter den Schultern, Knie unter der Hüfte, Zehen aufgestellt.',
        {'U21': 'Die Knie lösen sich, die Hüfte schiebt nach oben hinten.',
         'O': 'Beine gestreckt, Fersen 3 cm über dem Boden, Arme und Rücken in einer Linie, Kopf zwischen den Armen; halten.',
         'D135': 'Langsam zurück in den Vierfüßlerstand.'},
        'Hände, Fußballen.', 'Rundrücken; Knie gebeugt bei hohen Fersen.'),
       seq_of(_DWD_KEYS), {'cam': [-3.4, 0.0, 0.70], 'target': [0.0, 0.0, 0.48], 'lens': 40, 'knoechel': (0.05, 0.03)},
       ground='clamp', props=[G.matte((0.0, 0.0), 'y')],
       soll={'A': {'knieR': (110, 6), 'ellbogenR': (0, 9)}, 'O': {'knieR': (0, 6), 'knieL': (0, 6), 'ellbogenR': (0, 12)}})


# ---------- #3083 Dynamische Rückendehnung ----------
# Stand 40 cm breit, Arme über dem Kopf. Der Rücken rollt vom Kopf her ab, die gestreckten Arme schwingen in großem Bogen nach
# vorn unten zwischen den Beinen hindurch bis 20 cm hinter die Fersen; die Hüfte weicht dabei nach hinten aus.
DYB_ENDE = (82.0, 106.0, 132.0, 143.0, 156.0, 164.0)         # Becken, Lende, Brust, obere Brust, Hals, Kopf
DYB_HAND = (0.065, 0.27, 0.22)                               # Griffmitte am Umkehrpunkt


def dyb_pose(e):
    import numpy as np
    from lib import torso
    e = round(e, 4)
    v = [min(1.0, e * f) for f in (1.0, 1.0, 1.06, 1.1, 1.16, 1.2)]
    a = [x * f for x, f in zip(DYB_ENDE, v)]

    def rumpf(z):
        p = dict(torso(a[0], spine=a[1], chest=a[2], head=a[5]), upperchest=a[3], neck=a[4], dx=0.0, dy=0.0, dz=0.0)
        m = [(joint(p, 'thighL')[i] + joint(p, 'thighR')[i]) / 2 for i in range(3)]
        p = dict(p, dx=-m[0], dy=0.14 * e - m[1], dz=z - m[2])
        for sd, sx in (('L', 1), ('R', -1)):
            p = aok_bein(p, sd, (sx * 0.20, 0.0, 0.088), (sx * 0.12, -1.0, 0.0))
            p['foot' + sd] = dir_to('foot' + sd, [sx * 0.12, -0.982, -0.148])
        return p
    import messung
    p = rumpf(_bis(lambda z: messung.winkel(rumpf(z), ROOT0)[0]['knieR'] - (15.0 + 15.0 * e), 0.6, 0.94))
    for sd, sx in (('L', 1), ('R', -1)):
        S = np.array(joint(p, 'upperarm' + sd))
        q = np.array([sx * DYB_HAND[0], DYB_HAND[1], DYB_HAND[2]]) - S
        voll = CA['_arm_len'](sd) - 1e-4
        ende = math.degrees(math.atan2(q[1], -q[2]))                 # 0 = unten, positiv hinten, −180 = oben
        w = math.radians(-176.0 + (ende + 176.0) * e)
        x = q[0] / np.linalg.norm(q) * e + sx * 0.10 * (1 - e)
        d = np.array([x, math.sin(w) * math.sqrt(1 - x * x), -math.cos(w) * math.sqrt(1 - x * x)])
        quer = np.cross([1.0, 0, 0], d)
        p = aok_arm(p, sd, S + d * voll, d, (-sx * 1.0, 0.0, 0.0), -quer)
    return p


_DYB, _DYB_KEYS = _updown(dyb_pose, 34, 0, 38)
aok_mv('ex-dynamic-back-stretch', _DYB,
       ('Stand, Füße 40 cm auseinander, Knie 15°, Arme gestreckt über dem Kopf.',
        {'U21': 'Der Rücken rollt vom Kopf her ab, die Arme schwingen gestreckt nach vorn unten.',
         'O': 'Rücken rund, Knie 30°, Hände zwischen den Beinen 20 cm hinter den Fersen.',
         'D58': 'Wirbel für Wirbel aufrollen, bis die Arme wieder über dem Kopf sind.'},
        'Füße.', 'Schwung ohne Kontrolle.'),
       seq_of(_DYB_KEYS), {'cam': [-3.9, -0.5, 1.00], 'target': [0.0, -0.10, 1.00], 'lens': 32},
       soll={'A': {'knieR': (15, 2), 'ellbogenR': (0, 3), 'fussabstand': (40, 1), 'rumpf': (0, 3)},
             'O': {'knieR': (30, 2), 'ellbogenR': (0, 3), 'ellbogenL': (0, 3), 'griffR': {'xyz': (None, -27, 22), 'tol': 6}}})


# ---------- #3084 Dynamische Brustdehnung ----------
# Arme gestreckt auf Schulterhöhe. Sie schwingen zwischen dem Kreuzen vor der Brust (rechter Arm oben) und 20° hinter der
# Körperebene; Bild 0 ist die Ausgangslage mit 10 cm Handabstand auf dem Weg nach außen, so läuft der Clip ohne Halt.
DYC_KREUZ, DYC_AUF, DYC_LANG = -25.0, 110.0, 38   # Winkel der Arme von vorn nach außen; Bilder je Schwung


def dyc_pose(w):
    import numpy as np
    k = max(0.0, min(1.0, (12.0 - w) / 37.0))
    k = k * k * (3 - 2 * k)                       # 1 = gekreuzt
    g = (w - DYC_KREUZ) / (DYC_AUF - DYC_KREUZ)
    p = HP['retract'](SR['srh_stand'](), -12.0 + 28.0 * g)
    for sd, sx in (('L', 1), ('R', -1)):
        a, h = math.radians(w), math.radians((7.0 if sd == 'R' else -7.0) * k)
        d = np.array([sx * math.sin(a) * math.cos(h), -math.cos(a) * math.cos(h), math.sin(h)])
        innen = np.array([-sx * math.cos(a), -math.sin(a), 0.0])
        c = math.radians(10.0 + 70.0 * g)
        f = math.sin(c) * innen + math.cos(c) * np.array([0.0, 0.0, -1.0])
        S = np.array(joint(p, 'upperarm' + sd))
        p = aok_arm(p, sd, S + d * (CA['_arm_len'](sd) - 1e-4), d, f, -innen)
    return p


def dyc_keys():
    m, r = (DYC_AUF + DYC_KREUZ) / 2, (DYC_AUF - DYC_KREUZ) / 2
    t0 = math.acos((m + 11.5) / r)                # Bild 0: Hände 10 cm auseinander
    return timed([(f, 'A' if f == 0 else 'K%d' % f, dyc_pose(m - r * math.cos(t0 + 2 * math.pi * f / DYC_LANG)))
                  for f in range(0, DYC_LANG, 2)], DYC_LANG)


_DYC, _DYC_KEYS = dyc_keys()
aok_mv('ex-dynamic-chest-stretch', _DYC,
       ('Stand hüftbreit, Knie locker, Rumpf aufrecht; Arme gestreckt waagrecht vor der Brust, Hände 10 cm auseinander.',
        {'K16': 'Die Arme sind weit offen, 20° hinter der Körperebene, Handflächen nach vorn, Brust hoch.',
         'K34': 'Die Arme kreuzen vor der Brust, rechter Arm oben.'},
        'Rumpf, Kopf.', 'Hohlkreuz; Arme sinken.'),
       seq_of(_DYC_KEYS), {'cam': [-1.6, -2.7, 1.90], 'target': [0.0, -0.1, 1.30], 'lens': 50},
       soll={'A': {'ellbogenR': (0, 3), 'ellbogenL': (0, 3), 'rumpf': (0, 3)}, 'K16': {'ellbogenR': (0, 3), 'griffR': (None, None, 144)}})


# ---------- #3085 Ellbogenkreisen ----------
# Oberarme ruhen an den Rippen. Die Unterarme kreisen um die Ellbogen, die Hände auf Kreisen von 25 cm vor dem Körper:
# zweimal nach innen, zweimal nach außen, am Wechsel und an der Schleife läuft der Kreis weich aus.
def ebc_pose(w):
    """w: 0 = unten, 90 = innen."""
    import numpy as np
    p = SR['srh_stand']()
    for sd, sx in (('L', 1), ('R', -1)):
        S = np.array(joint(p, 'upperarm' + sd))
        u = np.array([sx * 0.16, 0.04, -1.0])
        E = S + u / np.linalg.norm(u) * CX['_blen']('upperarm' + sd)
        n = CX['_blen']('forearm' + sd) + 0.45 * CX['_blen']('hand' + sd)
        x, z = -sx * 0.125 * math.sin(math.radians(w)), -0.125 * math.cos(math.radians(w))
        d = np.array([x, -math.sqrt(n * n - 0.125 ** 2), z]) / n
        p = aok_arm(p, sd, E + d * n, d, (-sx * 1.0, 0.0, 0.0), E - S - 0.5 * d * n)
        p['faust' + sd] = 0.7
    return p


def ebc_keys():
    def weg(f, n=48, r=8):
        """Zwei Umläufe in n Bildern, je r Bilder an- und auslaufen."""
        v = 720.0 / (n - r)
        if f < r:
            return v * f * f / (2 * r)
        return v * (f - r / 2) if f <= n - r else 720.0 - v * (n - f) ** 2 / (2 * r)
    return timed([(f, 'A' if f == 0 else 'K%d' % f, ebc_pose(weg(f) if f <= 48 else 720.0 - weg(f - 48))) for f in range(0, 96, 2)], 96)


_EBC, _EBC_KEYS = ebc_keys()
aok_mv('ex-elbow-circles', _EBC,
       ('Stand hüftbreit, Knie locker, Rumpf aufrecht; Ellbogen 90° an den Rippen, lockere Fäuste vor dem Körper.',
        {'K24': 'Die Unterarme kreisen 2-mal nach innen um die Ellbogen, Kreise 25 cm.',
         'K72': 'Dann 2-mal nach außen.'},
        'Oberarme.', 'Schultern kreisen mit.'),
       seq_of(_EBC_KEYS), {'cam': [-0.9, -2.9, 1.30], 'target': [0.0, 0.0, 1.27], 'lens': 62},
       soll={'A': {'ellbogenR': (90, 28), 'rumpf': (0, 3)}, 'K48': {'ellbogenR': (90, 28)}})


# ---------- #3086 Ellbogen zurück ----------
# Fingerspitzen an den Schläfen. Die Ellbogen schwenken von schräg vorn nach außen bis hinter die Kopfebene, die
# Schulterblätter ziehen zusammen; die Fingerspitzen bleiben am Helm.
ELB_POL, ELB_BLATT = (46.0, 112.0), (-14.0, 18.0)


def elb_pose(e):
    from ablauf_lib import carried
    e = round(e, 4)
    p = HP['retract'](SR['srh_stand'](), ELB_BLATT[0] + (ELB_BLATT[1] - ELB_BLATT[0]) * e)
    for sd, sx in (('L', 1), ('R', -1)):
        t = carried(p, 'head', (sx * 0.160, -0.035, 1.655))
        w = math.radians(ELB_POL[0] + (ELB_POL[1] - ELB_POL[0]) * e)
        p = aok_arm(p, sd, t, (-sx * 0.42, 0.35 - 0.65 * e, 0.8), (-sx * 1.0, 0.0, -0.4),
                    (sx * math.sin(w), -math.cos(w), -0.1), bis=1.0)
    return p


_ELB, _ELB_KEYS = mob_halten(elb_pose)
aok_mv('ex-elbows-back', _ELB,
       ('Stand hüftbreit, Knie locker, Rumpf aufrecht; Fingerspitzen an den Schläfen, Ellbogen nach vorn.',
        {'O': 'Die Ellbogen ziehen 35 cm nach hinten bis hinter die Kopfebene, Schulterblätter zusammen; halten.',
         'D130': 'Langsam zurück nach vorn.'},
        'Kopf.', 'Kopf nach vorn.'),
       seq_of(_ELB_KEYS), {'cam': [-1.5, -1.9, 2.00], 'target': [0.0, 0.0, 1.48], 'lens': 58},
       soll={'A': {'rumpf': (4, 3)}, 'O': {'rumpf': (-5, 3)}, 'Weg': {'ellbogenR': ('A', 'O', (None, -35, None))}})


# ---------- #3087 Erhöhte Gebetsdehnung ----------
# Rumpf und Ellbogen wie bei #3055 (bcb_pose), aber nur bis zur Brusthöhe 35 cm; die Handflächen bleiben zusammen, die
# Finger zeigen anfangs nach oben, dann klappen die Unterarme weiter bis über den Nacken Richtung Schultern.
EPS_WEIT = 0.90


def eps_pose(e):
    import numpy as np
    import armdrehung as A
    e = round(e, 4)
    p = bcb_pose(EPS_WEIT * e)
    k = max(0.0, 2 * e - 1.0)                     # erst wenn der Kopf vorbei ist, klappen die Hände weiter zum Nacken
    w = math.radians(-47.0 + 88.0 * e + 27.0 * k * k * (3 - 2 * k))
    s_ = np.array([0.0, math.sin(w), math.cos(w)])
    for sd, sx in (('L', 1), ('R', -1)):
        S, E = np.array(joint(p, 'upperarm' + sd)), np.array(joint(p, 'forearm' + sd))
        u, quer = A._norm(E - S), 0.17 - 0.011
        v = A._norm(np.array([-sx * quer, 0, 0]) + math.sqrt(CX['_blen']('forearm' + sd) ** 2 - quer ** 2) * s_)
        p['upperarm' + sd] = A._lage('upperarm' + sd, u, A._norm(v - (v @ u) * u))
        p['forearm' + sd] = A._lage('forearm' + sd, v, A._norm(-u + (u @ v) * v))
        p['hand' + sd] = A._lage('hand' + sd, s_, np.array([-sx, 0.0, 0.0]))
    return p


_EPS, _EPS_KEYS = mob_halten(eps_pose)
aok_mv('ex-elevated-prayer-stretch', _EPS,
       ('Kniestand vor der quer stehenden Flachbank, Ellbogen schulterbreit auf dem Polster, Handflächen zusammen, Finger '
        'nach oben.',
        {'U21': 'Die Hüfte schiebt nach hinten, die Brust sinkt; die Hände klappen zu den Schultern.',
         'O': 'Brust tief, Kopf zwischen den Armen, Hände über dem Nacken; halten, Dehnung in Trizeps und Latissimus.',
         'D132': 'Langsam zurück in die Ausgangsposition.'},
        'Ellbogen auf der Bank, Rücken gerade.', 'Hohlkreuz.'),
       seq_of(_EPS_KEYS),
       {'cam': [-2.9, -0.5, 0.60], 'target': [0.0, -0.15, 0.42], 'lens': 36, 'knoechel': (0.05, 0.03)},
       props=[G.matte((0.0, 0.15), 'y')] + G.flachbank(0.0, BCB_KANTE - 0.145, laengs='x'),
       soll={'Weg': {'ellbogenR': ('A', 'O', (0, 0, 0))}})


# ---------- #3088 Außenrotation sitzend mit Kurzhantel ----------
# Sitz am Boden, Rumpf etwas zurückgelehnt, linke Hand auf dem linken Oberschenkel. Der rechte Ellbogen liegt auf dem aufgestellten Knie,
# der Oberarm zeigt fast waagrecht nach vorn; der 90° gebeugte Unterarm dreht um den Oberarm von waagrecht vor dem Körper
# (nach links) bis senkrecht.
ERS_ELL = 0.090                                  # Ellbogengelenk über dem Kniegelenk


def ers_sitz(lean):
    """Rumpf, rechter Ellbogen und Kniegelenk bei senkrechtem Schienbein; der Ellbogen liegt auf dem Knie."""
    import numpy as np
    p = CX['body']((0.0, 0.0, 0.095), lean, head=-2.0)
    H, lt, z = np.array(joint(p, 'thighR')), CX['_blen']('thighR'), 0.088 + CX['_blen']('shinR') - 1e-3
    x = joint(p, 'upperarmR')[0]
    K = np.array([x, H[1] - math.sqrt(lt ** 2 - (x - H[0]) ** 2 - (z - H[2]) ** 2), z])
    return p, K + np.array([0.0, 0.015, ERS_ELL]), K


ERS_LEAN = _bis(lambda x: math.dist(joint(ers_sitz(-x)[0], 'upperarmR'), ers_sitz(-x)[1]) - CX['_blen']('upperarmR'), 0.0, 30.0)


def ers_pose(e):
    import numpy as np
    import armdrehung as A
    p, E, K = ers_sitz(-ERS_LEAN)
    p = aok_bein(p, 'R', (K[0], K[1], 0.088), (0.0, -0.3, 1.0))
    p = mob_fuss(p, 'R', [0.0, -1.0, -0.15], [0.0, -0.15, -1.0])
    H = joint(p, 'thighL')
    p = aok_bein(p, 'L', (0.16, H[1] - 0.846, 0.075), (0.0, 0.0, 1.0), 12.0)
    p = aok_arm(p, 'L', (0.115, -0.24, 0.175), (-0.15, -1.0, -0.15), (0.0, 0.0, -1.0), (1.0, 0.3, 0.0))
    u = A._norm(E - np.array(joint(p, 'upperarmR')))
    hoch = A._norm(np.array([0, 0, 1.0]) - u[2] * u)
    w = math.radians(90.0 * e)
    v = math.cos(w) * np.array([1.0, 0, 0]) + math.sin(w) * hoch            # Unterarm rechtwinklig zum Oberarm
    v = A._norm(v - (v @ u) * u)
    ziel = E + (CX['_blen']('forearmR') + 0.45 * CX['_blen']('handR')) * v
    return aok_arm(p, 'R', ziel, v, math.sin(w) * np.array([1.0, 0, 0]) - math.cos(w) * hoch, u)


_ERS, _ERS_KEYS = _updown(ers_pose, 36, 24, 36)
aok_mv('ex-external-rotation-stretch', _ERS,
       ('Sitz auf der Matte, rechtes Knie aufgestellt, linkes Bein gestreckt, linke Hand auf dem linken Oberschenkel; rechter '
        'Ellbogen auf dem Knie, Oberarm fast waagrecht nach vorn, Ellbogen 90°, Unterarm waagrecht vor dem Körper, '
        '2-kg-Kurzhantel im Neutralgriff.',
        {'O': 'Der Unterarm dreht um den Oberarm nach oben, bis er senkrecht steht; kurz halten.',
         'D88': 'Langsam zurück, bis der Unterarm wieder waagrecht ist.'},
        'Ellbogen auf dem Knie, Rumpf.', 'Ellbogen rutscht.'),
       seq_of(_ERS_KEYS), {'cam': [-2.75, -1.55, 0.95], 'target': [0.0, -0.15, 0.42], 'lens': 38, 'knoechel': (0.07, 0.03)},
       props=[G.matte((0.0, -0.15), 'y')] + SR['srh_db']('R', 0.20, 0.05, 0.035),
       soll={'A': {'ellbogenR': (90, 2)}, 'O': {'ellbogenR': (90, 2)}, 'Weg': {'ellbogenR': ('A', 'O', (0, 0, 0))}})


# ---------- #3089 Intensive Lat-Dehnung ----------
# Hang im Obergriff (50 cm), Arme gestreckt. Die Schultergelenke bleiben durch die gestreckten Arme auf ihrer Höhe; vom
# aktiven zum passiven Hang lassen die Schulterblätter los und der Körper sinkt darunter um 4 cm.
ELS_GX, ELS_AKTIV = 0.25, 0.04


def els_pose(e):
    e = round(e, 4)
    arm = CA['_arm_len']('R') - 2e-5

    def rumpf(hz):
        p = CX['body']((0.0, 0.0, hz), 0.0, head=0.0)
        p = SR['heben'](p, [0.0, 0.0, -ELS_AKTIV * (1.0 - e)])
        for sd in 'LR':
            p['thigh' + sd] = dir_to('thigh' + sd, [0.0, 0.02, -1.0])
            p['shin' + sd] = dir_to('shin' + sd, [0.0, 0.05, -1.0])
            p['foot' + sd] = dir_to('foot' + sd, [0.0, -0.75, -0.65])
        return p

    def weit(hz):
        S = joint(rumpf(hz), 'upperarmR')
        return arm - math.dist(S, [-ELS_GX, 0.0, CF['GC_BAR']])
    p = rumpf(_bis(weit, 0.95, 1.30))
    for sd, sx in (('L', 1), ('R', -1)):
        S = joint(p, 'upperarm' + sd)
        dz = CF['GC_BAR'] - S[2]                     # der linke Arm ist im Modell 4 mm länger: Hand etwas weiter außen
        g = [S[0] + sx * math.sqrt(max(0.0, (CA['_arm_len'](sd) - 2e-5) ** 2 - dz * dz - S[1] ** 2)), 0.0, CF['GC_BAR']]
        p = aok_arm(p, sd, g, [g[i] - S[i] for i in range(3)], (0.0, -1.0, 0.0), (sx * 1.0, 0.2, 0.0))
    return p


_ELS, _ELS_KEYS = mob_halten(els_pose)
aok_mv('ex-extreme-lat-stretch', _ELS,
       ('Aktiver Hang an der Klimmzugstange, Obergriff schulterbreit, Arme gestreckt, Schulterblätter nach unten gezogen, '
        'Beine lang.',
        {'U21': 'Die Schulterblätter lassen los, der Körper sinkt 4 cm.',
         'O': 'Passiver Hang, Schultern an den Ohren; halten, Dehnung seitlich am Rücken.',
         'D132': 'Schulterblätter wieder nach unten ziehen.'},
        'Beine ruhig, Arme gestreckt.', 'Schwingen.'),
       seq_of(_ELS_KEYS), {'cam': [0.0, -4.2, 1.50], 'target': [0.0, 0.0, 1.25], 'lens': 34},
       props=G.klimmzugstange(0.0),
       soll={'A': {'ellbogenR': (0, 4), 'ellbogenL': (0, 5)}, 'O': {'ellbogenR': (0, 4), 'ellbogenL': (0, 5)},
             'Weg': {'hueftR': ('A', 'O', (0, 0, -4))}})


# ---------- #3090 Intensive Brustdehnung ----------
# Rückenlage auf der Flachbank, unterste Lage des Kurzhanteldrückens im Neutralgriff. Die Ellbogen sinken von Bankhöhe
# 12 cm tiefer; der Unterarm bleibt in der Ebene des Oberarms und fast senkrecht.
EPE_AUS, EPE_BEUGE = 48.0, (90.0, 104.0)


def epe_pose(e):
    import numpy as np
    import armdrehung as A
    from ablauf_lib import turn
    e = round(e, 4)
    p = HPR['bp_body']()
    p = turn(turn(turn(p, ['spine', 'chest', 'upperchest'], EPE_HUB * e, 'x'), ['clavL', 'clavR'], EPE_HUB * e, 'x'),
             ['upperchest', 'clavL', 'clavR'], -0.5 * EPE_HUB * e, 'x')
    z = 0.44 - 0.12 * e
    a, b = math.radians(EPE_AUS), EPE_BEUGE[0] + (EPE_BEUGE[1] - EPE_BEUGE[0]) * e
    for sd, sx in (('L', 1), ('R', -1)):
        S = np.array(joint(p, 'upperarm' + sd))
        lo = CX['_blen']('upperarm' + sd)
        t = math.asin((S[2] - z) / lo)
        aus = np.array([sx * math.sin(a), -math.cos(a), 0.0])
        u = math.cos(t) * aus - math.sin(t) * np.array([0, 0, 1.0])
        n = math.sin(t) * aus + math.cos(t) * np.array([0, 0, 1.0])          # senkrecht zum Oberarm nach oben
        v = math.cos(math.radians(b)) * u + math.sin(math.radians(b)) * n
        ziel = S + lo * u + (CX['_blen']('forearm' + sd) + 0.45 * CX['_blen']('hand' + sd)) * v
        innen = np.array([-sx, 0.0, 0.0])
        p = aok_arm(p, sd, ziel, v, A._norm(innen - (innen @ v) * v), u)
    return p


EPE_HUB = -6.0
_EPE, _EPE_KEYS = mob_halten(epe_pose)
aok_mv('ex-extreme-pec-stretch', _EPE,
       ('Rückenlage auf der Flachbank, Füße flach; zwei 6-kg-Kurzhanteln im Neutralgriff neben der Brust, Ellbogen 90° '
        'gebeugt auf Bankhöhe.',
        {'U21': 'Die Ellbogen sinken neben der Bank, die Brust hebt sich, Schulterblätter zusammen.',
         'O': 'Ellbogen 12 cm unter Bankhöhe; halten, Dehnung in der Brust.',
         'D132': 'Langsam zurück in die Ausgangsposition.'},
        'Gesäß, Füße.', 'Arme strecken.'),
       seq_of(_EPE_KEYS), {'cam': [-2.6, -1.3, 1.10], 'target': [0.0, 0.25, 0.55], 'lens': 38},
       props=G.flachbank(0.0, round(joint(HPR['bp_body'](), 'head')[1] + 0.25 - 0.61, 4), oben=HPR['BP_BENCH'])
       + SR['srh_db']('L', 0.26, 0.075, 0.045) + SR['srh_db']('R', 0.26, 0.075, 0.045),
       soll={'A': {'ellbogenR': (90, 3), 'knieR': (90, 4)}, 'O': {'ellbogenR': (104, 3)},
             'Weg': {'ellbogenR': ('A', 'O', (None, None, -12))}})


# ---------- #3091 Intensive Schulterdehnung ----------
# Aufrechter Sitz am Ende der Flachbank, Hanteln in der untersten Lage des Schulterdrückens, Unterarme senkrecht. Die
# Ellbogen sinken 25° vor der Körperebene von Schulterhöhe 10 cm tiefer.
ESS_VOR = 25.0


def ess_pose(e):
    import numpy as np
    p, a = SR['ssl_body'](), math.radians(ESS_VOR)
    for sd, sx in (('L', 1), ('R', -1)):
        S = np.array(joint(p, 'upperarm' + sd))
        lo = CX['_blen']('upperarm' + sd)
        t = math.asin(0.10 * round(e, 4) / lo)
        E = S + lo * np.array([sx * math.cos(t) * math.cos(a), -math.cos(t) * math.sin(a), -math.sin(t)])
        ziel = E + np.array([0, 0, CX['_blen']('forearm' + sd) + 0.45 * CX['_blen']('hand' + sd)])
        p = aok_arm(p, sd, ziel, (0.0, 0.0, 1.0), (0.0, -1.0, 0.0), E - S)
    return p


_ESS, _ESS_KEYS = mob_halten(ess_pose)
aok_mv('ex-extreme-shoulder-stretch', _ESS,
       ('Aufrechter Sitz am Ende der Flachbank, Füße flach; zwei 6-kg-Kurzhanteln im Obergriff über den Ellbogen, Ellbogen auf '
        'Schulterhöhe, Unterarme senkrecht.',
        {'U21': 'Die Ellbogen sinken seitlich, die Hanteln gehen auf Ohrhöhe.',
         'O': 'Ellbogen 10 cm unter Schulterhöhe; halten, Dehnung vorn an den Schultern.',
         'D132': 'Langsam zurück in die Ausgangsposition.'},
        'Rücken aufrecht.', 'Hohlkreuz.'),
       seq_of(_ESS_KEYS), {'cam': [-1.6, -2.77, 1.10], 'target': [0.0, 0.0, 0.80], 'lens': 34},
       props=G.flachbank(0.0, 0.46) + SR['srh_db']('L', 0.26, 0.075, 0.045) + SR['srh_db']('R', 0.26, 0.075, 0.045),
       soll={'A': {'rumpf': (0, 3)}, 'O': {'rumpf': (0, 3)}, 'Weg': {'ellbogenR': ('A', 'O', (None, None, -10))}})


# ---------- #3092 Gesäß-Faszienrolle ----------
# Sitz auf der Rolle (Ø 14 cm), Rumpf 53° zurückgelehnt, Hände fest hinter dem Körper, linker Fuß fest am Boden, rechtes
# Sprunggelenk auf dem linken Knie. Der Körper schiebt sich 24 cm nach hinten, die Rolle rollt halb so weit mit und
# wandert so vom Kreuzbein 12 cm bis zur Gesäßfalte.
FRG_HZ, FRG_LEAN, FRG_HAND, FRG_FUSS = 0.235, -53.0, 0.51, -0.42


def frg_pose(e):
    import numpy as np
    from lib import tilt
    e = round(e, 4)
    y = 0.24 * e
    p = CX['body']((0.0, y, FRG_HZ), FRG_LEAN, head=-12.0)
    p = aok_bein(p, 'L', (0.10, FRG_FUSS, 0.088), (0.0, -0.3, 1.0))
    p = mob_fuss(p, 'L', [0.05, -1.0, -0.15], [0.0, -0.15, -1.0])
    H, K = np.array(joint(p, 'thighL')), np.array(joint(p, 'shinL'))
    t = (K - H) / np.linalg.norm(K - H)
    oben = np.cross([1.0, 0, 0], t)
    oben = oben if oben[2] > 0 else -oben
    p = aok_bein(p, 'R', K - 0.045 * t + 0.105 * oben + np.array([0.035, 0, 0]), (-1.0, -0.35, 0.10), 10.0)
    for sd, sx in (('L', 1), ('R', -1)):
        p = aok_arm(p, sd, (sx * 0.24, FRG_HAND, 0.033), (sx * 0.35, 1.0, -0.10), (0.0, 0.0, -1.0), (sx * 0.5, 1.0, 0.0), bis=0.0)
    ry = 0.06 + 0.12 * e
    w = -0.12 * e / CSM_R
    pts = {'RO': (0.0, ry, CSM_R)}
    for k in range(6):
        a = w + k * math.pi / 3
        pts['R%d' % k] = (0.0, ry - CSM_R * math.sin(a), CSM_R + CSM_R * math.cos(a))
    for n, v in pts.items():
        p.update({n + c: round(float(v[i]), 4) for i, c in enumerate('xyz')})
    return p


_FRG, _FRG_KEYS = _updown(frg_pose, 48, 0, 48)
aok_mv('ex-foam-roller-gluteus', _FRG,
       ('Sitz auf der quer liegenden Faszienrolle, Rumpf zurückgelehnt, Hände hinter dem Körper auf der Matte; linker Fuß '
        'flach, rechtes Sprunggelenk auf dem linken Knie.',
        {'O': 'Hände und Fuß schieben den Körper nach hinten, die Rolle wandert vom Kreuzbein bis zur Gesäßfalte.',
         'D77': 'Zurück, bis die Rolle wieder unter dem Kreuzbein liegt.'},
        'Rumpf fest, Hände und linker Fuß am Platz.', 'Rollen über Gelenke oder Knochen.'),
       seq_of(_FRG_KEYS), {'cam': [-2.6, -1.5, 0.80], 'target': [0.0, 0.05, 0.38], 'lens': 38},
       props=[G.matte((0.0, 0.0), laengs='y')] + csm_rolle(), ground='clamp',
       soll={'Weg': {'hueftR': ('A', 'O', (0, -24, 0))}})


# ---------- #3093 Faszienrolle oberer Rücken ----------
# Rückenlage auf der Rolle (Ø 14 cm, 33 cm lang), Hüftgelenke 25 cm hoch, Füße fest, Hände am Hinterkopf. Der Körper schiebt
# sich 30 cm zu den Füßen; die Rolle rollt halb so weit mit und wandert so 15 cm von den unteren Schulterblattspitzen bis zu
# den oberen Rändern.
FRU_HZ, FRU_FUSS, FRU_RUECKEN = 0.25, 0.73, ((0.112, 1.17), (0.122, 1.32))   # Rücken in Ruhe (hinten, hoch)


def fru_pose(e):
    import numpy as np
    from ablauf_lib import carried, turn
    from lib import _matrix, tilt
    e = round(e, 4)
    stelle = [0.0] + [a + (b - a) * e for a, b in zip(*FRU_RUECKEN)]

    def rumpf(g):
        p = dict(tilt(CX['body']((0.0, 0.0, 0.9), 0.0, head=0.0), gx=-g), dx=0.0, dy=0.0, dz=0.0)
        H = joint(p, 'thighR')
        return dict(p, dy=-0.30 * e - H[1], dz=FRU_HZ - H[2])
    p = rumpf(_bis(lambda g: carried(rumpf(g), 'chest', stelle)[2] - 2 * CSM_R, 70.0, 110.0))
    ry = carried(p, 'chest', stelle)[1]
    p = turn(turn(p, ['neck', 'head'], 14.0, 'x'), ['head'], 10.0, 'x')
    for sd, sx in (('L', 1), ('R', -1)):
        p = aok_bein(p, sd, (sx * 0.12, -FRU_FUSS, 0.088), (0.0, -0.3, 1.0))
        p['foot' + sd] = dir_to('foot' + sd, [0.0, -0.989, -0.148])
    m = np.array(_matrix('head', p['head']))
    for sd, sx in (('L', 1), ('R', -1)):
        p = aok_arm(p, sd, carried(p, 'head', [sx * 0.062, 0.150, 1.60]), m @ np.array([-sx * 1.0, 0.45, 0.40]),
                    m @ np.array([-sx * 0.4, -1.0, 0.0]), (sx * 1.0, 0.25, 0.35))
    pts = {'RO': (0.0, ry, CSM_R)}
    for k in range(6):
        a = -0.15 * e / CSM_R + k * math.pi / 3
        pts['R%d' % k] = (0.0, ry + CSM_R * math.sin(a), CSM_R + CSM_R * math.cos(a))
    return dict(p, **{n + c: round(float(v[i]), 4) for n, v in pts.items() for i, c in enumerate('xyz')})


_FRU, _FRU_KEYS = _updown(fru_pose, 48, 0, 48)
aok_mv('ex-foam-roller-upper-back', _FRU,
       ('Rückenlage, Faszienrolle quer unter den unteren Schulterblattspitzen; Hände hinter dem Kopf, Gesäß abgehoben, Knie '
        'gebeugt, Füße flach.',
        {'O': 'Die Beine ziehen den Körper zu den Füßen, die Rolle wandert bis zu den oberen Schulterblatträndern.',
         'D77': 'Zurück, bis die Rolle wieder unter den Schulterblattspitzen liegt.'},
        'Rumpf fest, Füße am Platz, Hände am Kopf.', 'Rollen über Gelenke oder Knochen.'),
       seq_of(_FRU_KEYS), {'cam': [-3.1, -0.9, 0.60], 'target': [0.0, -0.10, 0.24], 'lens': 38},
       props=[G.matte((0.0, 0.0), laengs='y')] + csm_rolle(), ground='clamp',
       soll={'A': {'knieR': (57, 6)}, 'O': {'knieR': (115, 6)}, 'Weg': {'hueftR': ('A', 'O', (0, 30, 0))}})


# ---------- #3094 Fußsohle auf der Massagekugel ----------
# Sitz auf dem Stuhl, rechte Sohle waagrecht auf der Kugel (Ø 8 cm). Der Fuß zieht 30 cm zurück; die Kugel rollt halb so
# weit mit und wandert 15 cm von der Ferse bis zum Zehenballen.
FSM_R, FSM_Y = 0.04, -0.63


def fsm_pose(e):
    import numpy as np
    e = round(e, 4)
    p = akr_standbein(CX['seated_upright'](0.45, 0.12, 4.0), 'L')
    y = FSM_Y + 0.30 * e
    p = aok_bein(p, 'R', (-0.12, y, 0.088 + 2 * FSM_R), (0.0, -1.0, 0.6))
    for sd in 'LR':
        p['foot' + sd] = dir_to('foot' + sd, [0.0, -0.989, -0.148])
    for sd, sx in (('L', 1), ('R', -1)):
        H, K = (np.array(joint(p, n + sd)) for n in ('thigh', 'shin'))
        t = (K - H) / np.linalg.norm(K - H)
        oben = np.array([0.0, 0.0, 1.0]) - t[2] * t
        oben /= np.linalg.norm(oben)
        p = aok_arm(p, sd, H + 0.72 * (K - H) + 0.078 * oben, t - 0.10 * oben, -oben, (sx * 0.8, 1.0, -0.3))
    by = y + 0.01 - 0.15 * e
    return dict(p, Bx=-0.125, By=round(by, 4), Bz=FSM_R)


_FSM, _FSM_KEYS = _updown(fsm_pose, 48, 0, 48)
aok_mv('ex-foot-smr', _FSM,
       ('Aufrechter Sitz auf dem Stuhl, linker Fuß flach; rechte Ferse auf der Massagekugel, Sohle waagrecht, leichter Druck '
        'nach unten; Hände auf den Oberschenkeln.',
        {'O': 'Der Fuß zieht zurück, die Kugel wandert unter der Sohle bis zum Zehenballen.',
         'D77': 'Der Fuß schiebt vor, bis die Kugel wieder unter der Ferse liegt.'},
        'Rumpf, Hände und linker Fuß.', 'Rollen über Gelenke oder Knochen.'),
       seq_of(_FSM_KEYS), {'cam': [-2.8, -1.1, 0.50], 'target': [0.0, -0.25, 0.55], 'lens': 40},
       props=G.stuhl_vorn((0.0, 0.17)) + [{'t': 'ball', 'r': FSM_R, 'pt': 'B', 'color': '#D9622B'}],
       soll={'A': {'knieL': (90, 4), 'rumpf': (4, 4)}, 'Weg': {'knoechelR': ('A', 'O', (0, -30, 0))}})


# ---------- #3095 Armkreisen vorwärts ----------
_FAC, _FAC_KEYS = bac_keys(-1)
mv('ex-forward-arm-circles', _FAC,
   ('Stand, Füße hüftbreit (Fersen 25 cm), Knie locker, Rumpf aufrecht; Arme gestreckt seitlich auf Schulterhöhe, '
    'Handflächen nach unten.',
    {'K12': 'Kleine Kreise (15 cm): oben nach vorn, unten nach hinten, 2 je Sekunde.',
     'K123': 'Die Kreise wachsen bis 50 cm Durchmesser, 1 je Sekunde.'},
    'Rumpf, Kopf.',
    'Arme sinken; Oberkörper schwingt.'),
   seq_of(_FAC_KEYS), {'cam': [-2.5, -2.5, 1.40], 'target': [0.0, 0.0, 1.10], 'lens': 32},
   soll={'A': {'ellbogenR': (0, 3), 'ellbogenL': (0, 3), 'rumpf': (0, 3)},
         'K120': {'griffR': {'xyz': (-73, None, 166), 'tol': 5}}, 'K132': {'ellbogenR': (0, 3)}})


# ---------- #3096 Frosch-Dehnung ----------
# Unterarmstütz, Knie 84 cm auseinander, Unterschenkel parallel nach hinten, Füße auswärts. Das Gesäß schiebt 15 cm nach
# hinten; die Oberschenkel schwenken um die festen Knie, die Hüftgelenke sinken von 34 auf 29 cm. Ellbogen bleiben am Platz.
FRG_KNIE, FRG_Z, FRG_ELL = 0.42, 0.055, (0.18, -0.47, 0.050)


def fro_pose(e):
    e = round(e, 4)
    y = 0.15 * e

    def rumpf(lean):
        q = CX['body']((0.0, y, 0.5), lean, head=lean - 25.0)
        H = joint(q, 'thighL')
        return dict(q, dz=q['dz'] - H[2] + FRG_Z + math.sqrt(CX['_blen']('thighL') ** 2 - (FRG_KNIE - H[0]) ** 2 - y * y))

    def weit(lean):
        q = rumpf(lean)
        return sum(math.dist(joint(q, 'upperarm' + sd), [sx * FRG_ELL[0], *FRG_ELL[1:]]) - CX['_blen']('upperarm' + sd)
                   for sd, sx in (('L', 1), ('R', -1)))
    p = rumpf(_bis(lambda a: -weit(a), 60.0, 100.0))
    for sd, sx in (('L', 1), ('R', -1)):
        K = [sx * FRG_KNIE, 0.0, FRG_Z]
        p = aok_bein(p, sd, [K[0], K[1] + CX['_blen']('shin' + sd), 0.050],
                     [a - b for a, b in zip(K, joint(p, 'thigh' + sd))])
        p = mob_fuss(p, sd, [sx * 1.0, 0.15, -0.05], [0.0, 1.0, 0.0])
        l = CX['_blen']('forearm' + sd)
        p = aok_arm(p, sd, [sx * FRG_ELL[0] * 0.92, FRG_ELL[1] - l + 0.001, 0.034], (0.0, -1.0, -0.08), (0.0, 0.0, -1.0),
                    (sx * 0.2, 1.0, -1.0), bis=0.0)
    return p


_FRG, _FRG_KEYS = mob_halten(fro_pose)
aok_mv('ex-frog-stretch', _FRG,
       ('Unterarmstütz auf der Matte, Ellbogen unter den Schultern; Knie 84 cm auseinander, Knie 90°, Unterschenkel parallel '
        'nach hinten, Füße auswärts gedreht, Rücken gerade.',
        {'U21': 'Das Gesäß schiebt nach hinten und sinkt.',
         'O': 'Gesäß 15 cm weiter hinten, Dehnung innen an den Oberschenkeln; halten.',
         'D132': 'Langsam wieder vor in die Ausgangsposition.'},
        'Unterarme, Knie.', 'Hohlkreuz.'),
       seq_of(_FRG_KEYS), {'cam': [-1.7, 2.5, 1.35], 'target': [0.0, -0.10, 0.20], 'lens': 36, 'knoechel': (0.045, 0.02)},
       props=[G.matte((-0.30, -0.10), 'y'), G.matte((0.30, -0.10), 'y')], ground='clamp',
       soll={'A': {'knieR': (90, 4), 'knieabstand': (84, 2)}, 'O': {'knieabstand': (84, 2)},
             'Weg': {'hueftR': ('A', 'O', (0, -15, None)), 'ellbogenR': ('A', 'O', (0, 0, 0))}})


# ---------- #3097 Beinheben nach vorn ----------
# Stand neben der Wand, linke Hand auf 125 cm daran. Das gestreckte rechte Bein schwingt vom Boden 80° nach vorn und zurück.
FLR_WAND = 0.50


def flr_pose(e):
    import numpy as np
    e = round(e, 4)
    p = CX['stand'](0.0, {'L': (0.09, 0.0), 'R': (-0.09, 0.0)}, 3.0, knee_leg='L')
    p = aok_bein(p, 'L', joint(p, 'footL'), (0.0, -1.0, 0.0))
    p['footL'] = dir_to('footL', [0.0, -0.989, -0.148])
    A_, H = np.array(joint(p, 'footR')), np.array(joint(p, 'thighR'))
    v = A_ - H
    w = math.atan2(-v[1], -v[2]) * (1 - e) + math.radians(80.0) * e
    r = math.hypot(v[1], v[2]) * (1 - e) + math.sqrt(WDW_BEIN ** 2 - v[0] ** 2) * e
    p = aok_bein(p, 'R', H + np.array([v[0], -r * math.sin(w), -r * math.cos(w)]), (0.0, -1.0, 0.3))
    from ablauf_lib import turn_about
    p['footR'] = dir_to('footR', [0.0, -0.989, -0.148])
    p = turn_about(p, ['footR'], [1.0, 0.0, 0.0], -80.0 * e)
    p = SR['srh_arm'](p, 'R', [-0.16, 0.04, -1.0], [1.0, 0.0, 0.0])
    return aok_arm(p, 'L', (FLR_WAND - 0.020, -0.18, 1.25), (-0.10, -0.45, 1.0), (1.0, 0.0, 0.0), (0.3, 0.5, -1.0))


_FLR, _FLR_KEYS = _updown(flr_pose, 19, 0, 19)
aok_mv('ex-front-leg-raises', _FLR,
       ('Stand neben der Wand, linke Hand auf 125 cm daran, rechter Arm hängt, Füße nebeneinander, Rumpf aufrecht.',
        {'O': 'Das rechte Bein ist gestreckt nach vorn geschwungen, 80°, Zehen knapp 1 m hoch.',
         'D34': 'Zurück bis neben das Standbein.'},
        'Standbein, Oberkörper aufrecht.', 'Rundrücken.'),
       seq_of(_FLR_KEYS), {'cam': [-3.3, -0.35, 0.85], 'target': [0.0, -0.25, 0.86], 'lens': 32},
       props=[G.quader(FLR_WAND, FLR_WAND + 0.10, -1.2, 1.0, 0.0, 2.2, '#5A6070')],
       soll={'A': {'rumpf': (0, 3), 'knieL': (0, 5)}, 'O': {'knieR': (0, 3), 'rumpf': (0, 3), 'beugungR': (80, 3)}})


# ---------- #3098 Dehnung der vorderen Halsseite ----------
_FNS, _FNS_KEYS = mob_halten(lambda e: ctc_pose(-12.0 * e, -28.0 * e))
mv('ex-front-neck-stretch', _FNS,
   ('Stand, Füße hüftbreit, Knie locker, Rumpf aufrecht, Schultern unten, Arme hängen, Blick geradeaus.',
    {'U21': 'Der Kopf neigt langsam nach hinten, der Mund ist leicht offen.',
     'O': 'Kopf 40° nach hinten geneigt; Mund schließen und halten, Dehnung vorn am Hals.',
     'D132': 'Langsam zurück in die Ausgangsposition.'},
    'Schultern, Rumpf aufrecht.', 'Ruck.'),
   seq_of(_FNS_KEYS), dict(CTC_CAM), soll={'A': {'rumpf': (0, 4)}, 'O': {'rumpf': (0, 4)}})


# ---------- #3099 Leisten- und Rückendehnung ----------
# Sitz wie #3038 (Fußsohlen aneinander, Hände um die Füße). Der Rücken rollt vom Kopf her rund ein, der Helm sinkt bis dicht über
# die Hände; die Knie sinken von 35 auf 20 cm, die Ellbogen gehen nach außen über die Unterschenkel.
H3099_A, H3099_O = (20.0, 20.0, 20.0, 20.0, 14.0, 8.0), (16.0, 52.0, 86.0, 100.0, 122.0, 138.0)


def h3099_rumpf(e):
    from lib import torso
    a = [x + (y - x) * e for x, y in zip(H3099_A, H3099_O)]
    p = dict(torso(a[0], spine=a[1], chest=a[2], head=a[5]), upperchest=a[3], neck=a[4], dx=0.0, dy=0.0, dz=0.0)
    m = [(joint(p, 'thighL')[i] + joint(p, 'thighR')[i]) / 2 for i in range(3)]
    return dict(p, dx=-m[0], dy=-m[1], dz=0.10 - m[2])


def h3099_helm(e):
    """Luft unter dem Helm (Halbmesser 16,5 cm): zu den Händen an den Füßen und zur Höhe 13 cm."""
    from ablauf_lib import carried
    m = carried(h3099_rumpf(e), 'head', (0.0, 0.014, 1.645))
    return min(math.dist(m, (0.0, -0.39, 0.10)) - 0.225, m[2] - 0.295)


H3099_E = min((k / 100 for k in range(40, 121)), key=lambda k: abs(h3099_helm(k)))      # Helm dicht über den Händen


def h3099_pose(e):
    e = round(e, 4)
    p = h3099_rumpf(H3099_E * e)
    for sd, sx in (('L', 1), ('R', -1)):
        p = adg_bein(p, sd, 0.35 - 0.15 * e)
        p = aok_arm(p, sd, [sx * 0.085, -0.39, 0.085], [-sx * 0.25, -0.75, -0.6], [-sx, 0.0, -0.3],
                    [sx * 1.0, 0.10, 0.25 + 0.55 * e])
        p['faust' + sd] = 0.35
    return p


_H3099, _H3099_KEYS = mob_halten(h3099_pose)
aok_mv('ex-groin-and-back-stretch', _H3099,
       ('Sitz auf der Matte, Rumpf 20° vorgeneigt; Fußsohlen aneinander, Fersen 25 cm vor dem Becken, Knie 35 cm hoch; '
        'Hände um die Füße.',
        {'U21': 'Der Rücken rundet sich, der Kopf sinkt zu den Füßen.',
         'O': 'Rücken rund, Kopf dicht über den Händen, Knie 20 cm hoch; halten, Dehnung in Leiste und Rücken.',
         'D132': 'Langsam zurück in die Ausgangsposition.'},
        'Füße zusammen.', 'Ruck.'),
       seq_of(_H3099_KEYS),
       {'cam': [-1.6, -2.6, 0.60], 'target': [0.0, -0.05, 0.36], 'lens': 32, 'knoechel': (0.055, 0.04)},
       ground='clamp', props=[G.matte((0.0, 0.0), 'x')],
       soll={'A': {'rumpf': (20, 3)}, 'Weg': {'knieR': ('A', 'O', (None, None, -15))}})


# ---------- #3100 Groiners ----------
# Liegestütz, Hände 44 cm auseinander, Arme gestreckt senkrecht. Ein Fuß tritt im flachen Bogen außen neben die Hand auf die ganze
# Sohle, die Hüfte sinkt dabei auf 35 cm; das andere Bein bleibt gestreckt auf dem Fußballen. Zurück, dann die andere Seite.
H3100_X, H3100_HAND, H3100_W, H3100_HZ = 0.22, -0.55, 62.0, 0.35


def h3100_rumpf(hz, dy):
    """Hüfte auf hz, Schultern eine Armlänge über den Händen und dy dahinter."""
    oben = 0.033 + math.sqrt(DWD_ARM ** 2 - dy ** 2 - 0.04 ** 2)

    def b(lean):
        return CX['body']((0.0, 0.0, hz), lean, head=lean - 14.0)
    p = b(_bis(lambda x: oben - joint(b(x), 'upperarmR')[2], 45.0, 95.0))
    return dict(p, dy=p['dy'] + H3100_HAND + dy - joint(p, 'upperarmR')[1])


H3100_KZ = dwd_knoechel(H3100_W)[1]


def h3100_linie(hz):
    p = h3100_rumpf(hz, 0.0)
    H, S = joint(p, 'thighR'), joint(p, 'upperarmR')
    return (S[2] - H[2]) / math.dist(S[1:], H[1:]) - (H[2] - H3100_KZ) / WDW_BEIN


H3100_HZ0 = _bis(lambda z: -h3100_linie(z), 0.30, 0.50) if h3100_linie(0.30) * h3100_linie(0.50) < 0 else 0.43
H3100_Y0 = joint(h3100_rumpf(H3100_HZ0, 0.0), 'thighR')[1] + math.sqrt((WDW_BEIN - 1e-3) ** 2 - (H3100_HZ0 - H3100_KZ) ** 2)


def h3100_pose(e, vor):
    """e = 0 Liegestütz, 1 Fuß der Seite vor neben der Hand."""
    import numpy as np
    e = round(e, 4)
    hz = H3100_HZ0 + (H3100_HZ - H3100_HZ0) * e

    def weit(dy):
        H = joint(h3100_rumpf(hz, dy), 'thighR')
        return math.dist(H[1:], (H3100_Y0, H3100_KZ)) - (WDW_BEIN - 1e-3)
    p = h3100_rumpf(hz, _bis(weit, -0.05, 0.15) if weit(-0.05) * weit(0.15) < 0 else 0.0)
    for sd, sx in (('L', 1), ('R', -1)):
        t = e if sd == vor else 0.0
        b = math.sin(math.pi * t)
        x0 = 0.09
        hinten, vorn = np.array([sx * x0, H3100_Y0, H3100_KZ]), np.array([sx * 0.40, H3100_HAND + 0.09, 0.090])
        A_ = hinten + t * (vorn - hinten) + np.array([sx * 0.07 * b, 0.0, 0.05 * b])
        p = aok_bein(p, sd, A_, (sx * 1.2 * t, -1.0 + 0.6 * t, -0.6 + 1.6 * t))
        w = math.radians((H3100_W + 8.5) * (1 - t) + 8.5 * t)
        a = math.radians(18.0 * t)
        p['foot' + sd] = dir_to('foot' + sd, [sx * math.sin(a) * math.cos(w), -math.cos(a) * math.cos(w), -math.sin(w)])
        p = aok_arm(p, sd, (sx * H3100_X, H3100_HAND, 0.033), (sx * 0.05, -1.0, -0.12), (0.0, 0.0, -1.0),
                    (sx * 0.5, 1.0, 0.0), bis=0.0)
    return p


def h3100_keys():
    keys = []
    for t0, sd in ((0, 'R'), (36, 'L')):
        for f in (0, 3, 6, 9, 12, 15, 18, 22, 25, 28, 31, 34):
            e = 0.5 - 0.5 * math.cos(math.pi * f / 18) if f <= 18 else 0.5 + 0.5 * math.cos(math.pi * (f - 18) / 18)
            n = 'A' if (t0, f) == (0, 0) else 'S' if f == 0 else 'O' + sd if f == 18 else '%s%d' % (sd, t0 + f)
            keys.append((t0 + f, n, h3100_pose(e, sd)))
    return timed(keys, 72)


_H3100, _H3100_KEYS = h3100_keys()
aok_mv('ex-groiners', _H3100,
       ('Liegestütz: Hände flach unter den Schultern, Arme gestreckt, Körper gerade auf den Fußballen.',
        {'OR': 'Rechter Fuß flach außen neben der rechten Hand, Knie nach außen, Hüfte tief (35 cm).',
         'S': 'Zurück in den Liegestütz.',
         'OL': 'Linker Fuß außen neben der linken Hand, Hüfte tief; danach zurück.'},
        'Hände, Schultern über den Händen.', 'Fuß landet innen.'),
       seq_of(_H3100_KEYS), {'cam': [-2.3, -2.6, 0.75], 'target': [0.0, 0.05, 0.30], 'lens': 32, 'knoechel': (0.05, 0.03)},
       ground='clamp',
       soll={'A': {'knieR': (0, 6), 'knieL': (0, 8), 'ellbogenR': (0, 9), 'huefteR': (0, 6)},
             'OR': {'knieL': (0, 8), 'ellbogenR': (0, 9), 'hueftR': (None, None, 35)},
             'OL': {'knieR': (0, 6), 'ellbogenR': (0, 9), 'hueftL': (None, None, 35)}})


# ---------- #3101 Faszienrolle Oberschenkelrückseite ----------
# Stütz rücklings wie #3060, Rolle (Ø 14 cm, 33 cm lang) quer unter beiden Oberschenkeln. Der Körper schiebt sich 50 cm nach hinten
# über die Hände, die Rolle rollt halb so weit mit und wandert so 25 cm von unter dem Gesäß bis über die Kniekehlen.
def h3101_pose(e):
    import numpy as np
    e = round(e, 4)
    y, hz = -0.35 + 0.50 * e, 0.232 - 0.012 * e
    haende = {sd: np.array([sx * 0.25, 0.34, 0.033]) for sd, sx in (('L', 1), ('R', -1))}
    arm = CX['_blen']('upperarmR') + CX['_blen']('forearmR') - 2e-4

    def rumpf(lean):
        return CX['body']((0.0, y, hz), lean, head=min(-6.0, 0.35 * lean))
    p = rumpf(_bis(lambda x: np.linalg.norm(np.array(joint(rumpf(x), 'upperarmR')) - haende['R']) - arm, -75.0, -2.0))
    d = 0.10 + 0.25 * e
    ry, z = y - d, 2 * CSM_R + 0.088 - 0.022 * e   # Oberschenkelmitte über der Rolle, zum Knie hin dünner
    for sd in 'LR':
        H = joint(p, 'thigh' + sd)
        p = aok_bein(p, sd, [H[0] * 0.9, H[1] - 0.8495, H[2] + (z - H[2]) * 0.8495 / d], (0.0, 0.0, 1.0), 12.0)
    for sd, sx in (('L', 1), ('R', -1)):
        p = aok_arm(p, sd, haende[sd], (sx * 0.35, 1.0, -0.10), (0.0, 0.0, -1.0), (sx * 0.3, 1.0, 0.0), bis=0.0)
    w = ry / CSM_R
    pts = {'RO': (0.0, ry, CSM_R)}
    for k in range(6):
        a = w + k * math.pi / 3
        pts['R%d' % k] = (0.0, ry - CSM_R * math.sin(a), CSM_R + CSM_R * math.cos(a))
    for n, v in pts.items():
        p.update({n + c: round(float(v[i]), 4) for i, c in enumerate('xyz')})
    return p


_H3101, _H3101_KEYS = _updown(h3101_pose, 48, 0, 48)
aok_mv('ex-hamstring-smr', _H3101,
       ('Stütz rücklings: Hände hinter dem Körper auf der Matte, Arme gestreckt, Gesäß schwebt, Beine gestreckt; '
        'Faszienrolle quer unter beiden Oberschenkeln dicht am Gesäß.',
        {'O': 'Der Körper schiebt sich nach hinten, die Rolle wandert bis über die Kniekehlen.',
         'D77': 'Zurück, bis die Rolle wieder am Gesäß liegt.'},
        'Rumpf fest, Arme und Beine gestreckt, Hände am Platz.', 'Rollen über Gelenke oder Knochen.'),
       seq_of(_H3101_KEYS), {'cam': [-3.2, -0.7, 0.60], 'target': [0.0, -0.25, 0.38], 'lens': 32},
       props=[G.matte((0.0, -0.20), laengs='y')] + csm_rolle(), ground='clamp',
       soll={'A': {'ellbogenR': (0, 4), 'knieR': (0, 4)}, 'O': {'ellbogenR': (0, 4), 'knieR': (0, 4)},
             'Weg': {'hueftR': ('A', 'O', (0, -50, None))}})


# ---------- #3102 Dehnung der Oberschenkelrückseite ----------
# Rückenlage, Gurt um den rechten Fußballen, je ein Ende um eine Hand gewickelt. Das gestreckte rechte Bein steigt vom Boden auf 80°;
# der Gurt bleibt gleich lang und gespannt, dafür ziehen die Hände von der Hüfte zur Brust, die Ellbogen gehen zum Boden.
H3102_SOHLE = {'L': (-0.045, -0.115, -0.004), 'R': (-0.135, -0.115, -0.004)}     # Gurt am Fußballen, Ruhepose


def h3102_koerper(e):
    p = KF['supine'](0.0)
    lang = {sd: CX['_blen']('thigh' + sd) + CX['_blen']('shin' + sd) - 1e-4 for sd in 'LR'}
    H = joint(p, 'thighL')
    p = aok_bein(p, 'L', [H[0], H[1] - math.sqrt(lang['L'] ** 2 - (H[2] - 0.09) ** 2), 0.09], (0.0, 0.0, 1.0), 8.0)
    H = joint(p, 'thighR')
    a0 = math.asin((0.09 - H[2]) / lang['R'])
    a = a0 + (math.radians(80.0) - a0) * e
    return aok_bein(p, 'R', [H[0], H[1] - lang['R'] * math.cos(a), H[2] + lang['R'] * math.sin(a)],
                    (0.0, math.sin(a), math.cos(a)), 2.0)


def h3102_gurt(p, sd):
    from ablauf_lib import carried
    return carried(p, 'footR', H3102_SOHLE[sd])


def h3102_hand(w, sx):
    """Weg der Hand: 0 neben der Hüfte, 1 neben der Brust tief."""
    b = math.sin(math.pi * w)
    return [sx * (0.16 + 0.14 * w), -0.50 + 0.42 * w, 0.27 - 0.08 * w + 0.06 * b]


H3102_L = {sd: math.dist(h3102_gurt(h3102_koerper(0.0), sd), h3102_hand(0.0, sx)) for sd, sx in (('L', 1), ('R', -1))}


def h3102_pose(e):
    import numpy as np
    e = round(e, 4)
    p = h3102_koerper(e)
    for sd, sx in (('L', 1), ('R', -1)):
        g = h3102_gurt(p, sd)

        def frei(w):
            return math.dist(g, h3102_hand(w, sx)) - H3102_L[sd]
        w = 0.0 if e == 0 else min((k / 200 for k in range(0, 261)), key=lambda k: abs(frei(k)))
        z = np.array(h3102_hand(w, sx))
        S = np.array(joint(p, 'upperarm' + sd))
        d = np.array(g) - z
        d /= np.linalg.norm(d)
        # Handrücken-Verlauf: Finger zum Zug hin, quer dazu die Faust mit dem aufgewickelten Ende
        def arm(tief):                             # Ellbogen nach außen unten, aber nie in den Boden
            return aok_arm(p, sd, z, d + np.array([0.0, 0.0, 0.10]), [-sx * (1.0 - 0.5 * w), 0.45 * w, -0.6 * (1.0 - w)],
                           (sx * 1.0, 0.0, tief))
        if joint(arm(-1.2), 'forearm' + sd)[2] > 0.06:
            p = arm(-1.2)
        else:
            p = arm(_bis(lambda x: joint(arm(x), 'forearm' + sd)[2] - 0.06, -1.2, 2.0))
        p['faust' + sd] = 1.0
        for i, c in enumerate('xyz'):
            p['S' + sd + c] = round(float(g[i]), 4)
    return p


def h3102_props():
    out = []
    for sd in 'LR':
        h0, u, q = griffseite._griffachse(sd)
        from lib import _skeleton
        m = h0 + 0.45 * (_skeleton()['hand' + sd]['tail'] - h0)
        out.append(G.rohr(on('hand' + sd, [float(v) for v in m - 0.048 * q]), on('hand' + sd, [float(v) for v in m + 0.048 * q]),
                          0.013, '#C2410C'))
        out.append(dict(G.rohr(on('hand' + sd, [float(v) for v in m]), 'p:S' + sd, 0.008, '#C2410C'), frei=True))
    out.append(dict(G.rohr('p:SL', 'p:SR', 0.008, '#C2410C'), frei=True))
    return out


_H3102, _H3102_KEYS = aok_halten(h3102_pose)
aok_mv('ex-hamstring-stretch', _H3102,
       ('Rückenlage auf der Matte, beide Beine gestreckt; Gurt um den rechten Fußballen, die Enden um beide Hände gewickelt, '
        'Hände neben der Hüfte.',
        {'U18': 'Die Hände ziehen den Gurt zur Brust, das rechte Bein steigt gestreckt.',
         'O': 'Rechtes Bein gestreckt auf 80°; halten, Dehnung hinten im Oberschenkel.',
         'D132': 'Langsam zurück in die Ausgangsposition.'},
        'Linkes Bein und Becken am Boden.', 'Knie beugt; Kopf hebt.'),
       seq_of(_H3102_KEYS), {'cam': [-3.3, -0.5, 0.60], 'target': [0.0, -0.05, 0.42], 'lens': 32},
       ground='clamp', props=[G.matte((0.0, 0.0), 'y')] + h3102_props(),
       soll={'A': {'knieR': (0, 3), 'knieL': (0, 3)}, 'O': {'knieR': (0, 3), 'knieL': (0, 3), 'huefteR': (80, 5)}})


# ---------- Kopf im Stand: #3103 neigen, #3104 drehen ----------
def h3103_mv(slug, achse, hals, kopf, spec):
    """Kopf um achse: rechts (1,0 s), halten bis 2,5 s, Mitte bei 3,0 s, dann links genauso."""
    from ablauf_lib import turn_about

    def pose(k):
        p = SR['srh_stand']()
        for sd, sx in (('L', 1), ('R', -1)):
            p = SR['srh_arm'](p, sd, (sx * 0.13, 0.0, -1.0), (-sx, 0.0, 0.0))
        return turn_about(turn_about(p, ['neck', 'head'], achse, k * hals), ['head'], achse, k * kopf)
    keys = []
    for t0, s, n in ((0, 1, 'R'), (72, -1, 'L')):
        for f in (0, 5, 10, 15, 20, 24, 60, 63, 66, 69):
            k = 0.5 - 0.5 * math.cos(math.pi * f / 24) if f <= 24 else 0.5 + 0.5 * math.cos(math.pi * (f - 60) / 12)
            name = {(0, 0): 'A', (72, 0): 'M'}.get((t0, f)) or {24: 'O' + n, 60: 'O2' + n}.get(f, '%s%d' % (n, t0 + f))
            keys.append((t0 + f, name, pose(s * k)))
    poses, seq = timed(keys, 144)
    mv(slug, poses, spec, seq_of(seq), {'cam': [0.0, -3.2, 1.60], 'target': [0.0, 0.0, 1.45], 'lens': 60},
       soll={'A': {'rumpf': (0, 3)}, 'OR': {'rumpf': (0, 3), 'schultern_quer': (0, 2)}, 'OL': {'schultern_quer': (0, 2)}})
    M['a-' + slug[3:]].update(cam=[0.0, -3.2, 1.60], target=[0.0, 0.0, 1.42], lens=95)  # nah an Kopf und Schultern


H3103_START = 'Stand hüftbreit, Knie locker, Rumpf aufrecht, Blick geradeaus; Arme hängen, Schultern tief.'
# ---------- #3103 Kopf neigen ----------
h3103_mv('ex-head-tilts', (0.0, -1.0, 0.0), 12.0, 28.0,
         (H3103_START,
          {'OR': 'Kopf 40° zur rechten Schulter geneigt; halten.', 'M': 'Zurück zur Mitte.',
           'OL': 'Kopf 40° zur linken Schulter geneigt; halten, danach zur Mitte.'},
          'Schultern unten.', 'Schulter zieht hoch.'))
# ---------- #3104 Kopf drehen ----------
h3103_mv('ex-head-turns', (0.0, 0.0, -1.0), 25.0, 45.0,
         (H3103_START,
          {'OR': 'Kopf 70° nach rechts gedreht; halten.', 'M': 'Zurück zur Mitte.',
           'OL': 'Kopf 70° nach links gedreht; halten, danach zur Mitte.'},
          'Schultern.', 'Kopf neigt.'))


# ---------- #3105 Hüftkreisen im Vierfüßlerstand ----------
# Vierfüßlerstand; das rechte Knie hebt 90° gebeugt seitlich fast bis Hüfthöhe und zieht dann einen Kreis von 40 cm um die
# Mitte bei 58° Abspreizung: erst nach vorn, unten, hinten, danach andersherum.
H3105_MITTE, H3105_WEIT = 58.0, 26.0


def h3105_pose(heben, w):
    """heben: 0 Knie am Boden, 1 auf dem Kreis; w: Winkel auf dem Kreis (0 oben, 90° vorn)."""
    import numpy as np
    p = kbk_pose(0.0)
    if heben < 1.0:
        a = math.radians(3.0 + (H3105_MITTE + H3105_WEIT - 3.0) * heben)
        t = np.array([-math.sin(a), 0.0, -math.cos(a)])
    else:
        m, r = math.radians(H3105_MITTE), math.radians(H3105_WEIT)
        c, oben = np.array([-math.sin(m), 0.0, -math.cos(m)]), np.array([-math.cos(m), 0.0, math.sin(m)])
        t = math.cos(r) * c + math.sin(r) * (math.cos(w) * oben + math.sin(w) * np.array([0.0, -1.0, 0.0]))
    if heben <= 0.0:
        return p
    s_ = np.array([0.0, 1.0, 0.0]) - t[1] * t
    s_ /= np.linalg.norm(s_)
    H = np.array(joint(p, 'thighR'))
    p = aok_bein(p, 'R', list(H + CX['_blen']('thighR') * t + CX['_blen']('shinR') * s_), list(t))
    return mob_fuss(p, 'R', s_ + 0.12 * t, -t)


def h3105_keys():
    def k(f, n):
        return 0.5 - 0.5 * math.cos(math.pi * f / n)
    keys = [(f, 'A' if f == 0 else 'H%d' % f, h3105_pose(k(f, 18), 0.0)) for f in range(0, 18, 3)]
    keys += [(18 + f, 'V%d' % f, h3105_pose(1.0, 2 * math.pi * k(f, 54))) for f in range(0, 54, 3)]
    keys += [(72 + f, 'R%d' % f, h3105_pose(1.0, -2 * math.pi * k(f, 54))) for f in range(0, 55, 3)]
    keys += [(126 + f, 'D%d' % f, h3105_pose(1.0 - k(f, 18), 0.0)) for f in range(3, 18, 3)]
    return timed(keys, 144)


_H3105, _H3105_KEYS = h3105_keys()
aok_mv('ex-hip-circles-prone', _H3105,
       ('Vierfüßlerstand auf der Matte: Hände unter den Schultern, Knie unter der Hüfte.',
        {'V0': 'Das rechte Knie ist 90° gebeugt seitlich bis knapp unter Hüfthöhe gehoben.',
         'V27': 'Kreis vorwärts: Das Knie zieht nach vorn, unten und hinten wieder nach oben (Ø 40 cm).',
         'R27': 'Derselbe Kreis rückwärts.',
         'D9': 'Knie zurück unter die Hüfte.'},
        'Hände, Rumpf, Becken gerade.', 'Becken kippt.'),
       seq_of(_H3105_KEYS),
       {'cam': [-2.3, 2.2, 0.80], 'target': [-0.1, -0.1, 0.38], 'lens': 34, 'knoechel': (0.05, 0.03)}, ground='clamp',
       props=[G.matte((0.0, 0.0), 'y')],
       soll={'A': {'knieR': (90, 4)}, 'V0': {'knieR': (90, 2), 'abduktionR': (84, 5)}, 'V27': {'knieR': (90, 2)},
             'Weg': {'knieR': ('V0', 'V27', (None, 0, -33))}})


# ---------- #3106 Hüftkreisen im Stand ----------
# Stand, Füße 40 cm auseinander, Hände an den Hüften. Das Becken kreist waagrecht mit 8 cm Halbmesser, der Rumpf neigt sich
# dagegen, sodass Schultern und Kopf über den Füßen bleiben. Zwei Kreise rechtsherum, zwei linksherum; dazwischen läuft das
# Becken durch die Mitte.
H3106_QUER = 0.20 - abs(joint(CX['body']((0.0, 0.0, 0.9), 0.0, head=0.0), 'thighL')[0])      # Fuß außerhalb der Hüfte
H3106_LANG = CX['_blen']('thighR') + CX['_blen']('shinR')
H3106_Z = 0.088 + math.sqrt((H3106_LANG * math.cos(math.radians(5.0))) ** 2 - H3106_QUER ** 2)
H3106_TIEF = H3106_Z - 0.088 - math.sqrt((H3106_LANG - 0.0005) ** 2 - (H3106_QUER + 0.08) ** 2)       # so reicht das ferne Bein


def h3106_pose(r, w):
    """r: Halbmesser (m); w: Winkel (0 vorn, 90° rechts)."""
    import numpy as np
    from ablauf_lib import turn_about
    x, y, z = -r * math.sin(w), -r * math.cos(w), H3106_Z - H3106_TIEF * r / 0.08
    p = CX['body']((x, y, z), 0.0, head=0.0)
    S0 = np.array(joint(p, 'spine'))
    S = (np.array(joint(p, 'upperarmL')) + np.array(joint(p, 'upperarmR'))) / 2
    von, nach = S - S0, S - np.array([x, y, 0.0]) - S0
    ax, w_ = np.cross(von, nach), math.degrees(math.acos(float(von @ nach) / np.linalg.norm(von) / np.linalg.norm(nach)))
    if w_ > 0.01:
        p = turn_about(p, ['spine', 'chest', 'upperchest', 'clavL', 'clavR'], list(ax), w_)
    for sd, sx in (('L', 1), ('R', -1)):
        p = aok_bein(p, sd, [sx * 0.20, 0.0, 0.088], (sx * 0.12, -1.0, 0.0))
        p['foot' + sd] = dir_to('foot' + sd, [sx * 0.10, -0.989, -0.148])
    return LU['hands_on_hips'](p)


def h3106_keys():
    def at(f):                                    # f: 0 bis 72, zwei Kreise mit sanftem Weg aus der Mitte und zurück
        u = min(1.0, f / 12.0, (72 - f) / 12.0)
        return 0.08 * (0.5 - 0.5 * math.cos(math.pi * u)), 4 * math.pi * f / 72.0
    keys = [(f, 'A' if f == 0 else 'R%d' % f, h3106_pose(*at(f))) for f in range(0, 72, 3)]
    keys += [(72 + f, 'M' if f == 0 else 'L%d' % f, h3106_pose(at(f)[0], -at(f)[1])) for f in range(0, 72, 3)]
    return timed(keys, 144)


_H3106, _H3106_KEYS = h3106_keys()
aok_mv('ex-hip-circles', _H3106,
       ('Stand, Füße 40 cm auseinander, Knie 10°, Rumpf aufrecht, Hände an den Hüften.',
        {'R36': 'Das Becken kreist rechtsherum: vorn, rechts, hinten, links (Ø 16 cm), zwei Kreise.',
         'M': 'Durch die Mitte in die andere Richtung.',
         'L36': 'Zwei Kreise linksherum.'},
        'Kopf und Schultern über den Füßen, beide Füße am Boden.', 'Oberkörper kreist mit.'),
       seq_of(_H3106_KEYS), {'cam': [-2.5, -2.5, 1.00], 'target': [0.0, 0.0, 0.90], 'lens': 34},
       soll={'A': {'knieR': (10, 4), 'fussabstand': 40, 'rumpf': (0, 2)}, 'M': {'becken': (0, 0, None)},
             'Weg': {'hueftR': ('R18', 'R36', (0, 16, 0)), 'schulterR': ('R18', 'R36', (0, 0, 0))}})


# ---------- #3107 Hüftbeugerdehnung, #3108 kniend ----------
# Halbkniestand: rechtes Knie auf der Matte, linkes Sprunggelenk 45 cm davor (Knie 90°). Das Becken kippt 10° zurück und
# schiebt 10 cm vor; der Oberschenkel dreht dabei um das rechte Knie, die Hüftgelenke sinken von 50 auf 49 cm.
H3107_KNIE, H3107_FUSS = (-0.09, 0.0, 0.05), (0.09, -0.45, 0.088)


def h3107_pose(e):
    from lib import torso
    e = round(e, 4)
    t = dict(torso(-10.0 * e, spine=-3.0 * e, chest=0.0, head=0.0), upperchest=0.0, neck=0.0, dx=0.0, dy=0.0, dz=0.0)
    m = [(joint(t, 'thighL')[i] + joint(t, 'thighR')[i]) / 2 for i in range(3)]
    hy = -0.10 * e
    p = dict(t, dx=-m[0], dy=hy - m[1], dz=H3107_KNIE[2] + math.sqrt(CX['_blen']('thighR') ** 2 - hy * hy) - m[2])
    H, fuss = joint(p, 'thighR'), [H3107_KNIE[0], CX['_blen']('shinR'), 0.05]
    p = aok_bein(p, 'R', fuss, (0.0, -1.0, -1.0))
    d = [H3107_KNIE[i] - H[i] for i in range(3)]
    p['thighR'] = p['thighR'] if math.dist(joint(p, 'shinR'), H3107_KNIE) < 0.01 else dir_to('thighR', d)
    p = mob_fuss(p, 'R', [0.0, 1.0, -0.12], [0.0, 0.0, 1.0])
    p = aok_bein(p, 'L', H3107_FUSS, (0.0, -1.0, 0.4))
    p['footL'] = dir_to('footL', [0.0, -0.989, -0.148])
    return LU['hands_on_hips'](p)


H3107_CAM = {'cam': [-3.2, -0.2, 0.80], 'target': [0.0, -0.1, 0.60], 'lens': 34, 'knoechel': (0.05, 0.03)}
H3107_SOLL = {'A': {'knieL': (90, 4), 'becken': (None, 0, 50)}, 'O': {'knieL': (105, 4), 'rumpf': (0, 5)},
              'Weg': {'hueftR': ('A', 'O', (0, 10, -1)), 'knieR': ('A', 'O', (0, 0, 0))}}
_H3107, _H3107_KEYS = mob_halten(h3107_pose)
aok_mv('ex-hip-flexor-stretch', _H3107,
       ('Halbkniestand: rechtes Knie auf der Matte unter der Hüfte, linker Fuß flach davor (Sprunggelenk 45 cm), linkes Knie '
        '90°; Rumpf aufrecht, Hände in den Hüften.',
        {'U21': 'Das rechte Gesäß spannt an, das Becken rollt ein und schiebt nach vorn.',
         'O': 'Hüfte 10 cm vor dem rechten Knie; halten, Dehnung vorn an der rechten Hüfte.',
         'D132': 'Langsam zurück in die Ausgangsposition.'},
        'Oberkörper aufrecht, linker Fuß flach.', 'Hohlkreuz.'),
       seq_of(_H3107_KEYS), H3107_CAM, props=[G.matte((0.0, 0.0), 'y')], soll=H3107_SOLL)


# ---------- #3108 Hüftbeuger-Dehnung kniend ----------
aok_mv('ex-hipflex', _H3107,
       ('Halbkniestand: rechtes Knie auf der Matte unter der Hüfte, linker Fuß flach davor (Sprunggelenk 45 cm), linkes Knie '
        '90°; Rumpf aufrecht, Hände in den Hüften.',
        {'O': 'Hüfte 10 cm nach vorn geschoben; halten, Dehnung vorn an Hüfte und Oberschenkel.',
         'D132': 'Langsam zurück in die Ausgangsposition.'},
        'Oberkörper aufrecht.', 'Hohlkreuz.'),
       seq_of(_H3107_KEYS), H3107_CAM, props=[G.matte((0.0, 0.0), 'y')], soll=H3107_SOLL)


# ---------- #3109 Dehnung in horizontaler Schulterflexion ----------
# Stand mit der linken Seite zur Wand, linker Arm gestreckt auf Schulterhöhe nach hinten außen, Hand flach an der Wand. Der
# Oberkörper dreht 30° nach rechts (die Lende 12°, das Becken bleibt); die Hand bleibt am Platz, die Schulter geht auf dem Kreis um sie.
H3109_HAND, H3109_VOR = [0.0, 0.0, 1.45], 20.0       # Handmitte (x gelöst); Arm am Anfang hinter der Körperebene
H3109_BRUST = ['chest', 'upperchest', 'neck', 'head', 'clavL', 'clavR', 'upperarmR', 'forearmR', 'handR']


def h3109_pose(e):
    import numpy as np
    from ablauf_lib import turn
    e = round(e, 4)

    def rumpf(dx, dy):
        p = CX['body']((dx, dy, 0.936), 0.0, head=0.0)
        S = joint(p, 'upperarmR')
        p = aok_arm(p, 'R', [S[0] - 0.05, S[1] - 0.03, S[2] - 0.60], (0.0, -0.05, -1.0), (1.0, 0.0, 0.0), (-0.4, 0.8, 0.0))
        return turn(turn(p, ['spine'], -12.0 * e, 'z'), H3109_BRUST, -30.0 * e, 'z')
    lang = CX['_blen']('upperarmL') + CX['_blen']('forearmL') - 1e-4
    if H3109_HAND[0] == 0.0:                       # Handgelenk am Anfang: Arm gestreckt 20° hinter der Körperebene
        S, a = joint(rumpf(0.0, 0.0), 'upperarmL'), math.radians(H3109_VOR)
        dz = H3109_HAND[2] - S[2]
        w = math.sqrt(lang * lang - dz * dz)
        H3109_HAND[:2] = [S[0] + w * math.cos(a), S[1] + w * math.sin(a)]
    W = np.array(H3109_HAND)
    p = rumpf(_bis(lambda x: lang - math.dist(joint(rumpf(-x, 0.0), 'upperarmL'), W), -0.15, 0.15) * -1.0 if e else 0.0, 0.0)
    for sd, sx in (('L', 1), ('R', -1)):
        p = aok_bein(p, sd, [sx * 0.125, 0.0, 0.088], (sx * 0.05, -1.0, 0.0))
        p['foot' + sd] = dir_to('foot' + sd, [0.0, -0.989, -0.148])
    return aok_arm(p, 'L', W, (0.10, 0.75, 0.62), (1.0, 0.0, 0.0), (0.0, 0.3, -1.0), bis=0.0)


_H3109, _H3109_KEYS = mob_halten(h3109_pose)
H3109_WAND = H3109_HAND[0] + 0.030
aok_mv('ex-horizontal-shoulder-flexion-stretch', _H3109,
       ('Aufrechter Stand mit der linken Seite zur Wand, Füße hüftbreit; linker Arm gestreckt auf Schulterhöhe seitlich nach '
        'hinten, Hand flach an der Wand (145 cm); rechter Arm hängt.',
        {'U21': 'Der Oberkörper dreht langsam nach rechts von der Wand weg.',
         'O': '30° gedreht; halten, Dehnung vorn in linker Brust und Schulter.',
         'D132': 'Langsam zurück in die Ausgangsposition.'},
        'Hand an der Wand, linker Arm gestreckt, Schultern tief.', 'Schulter zieht hoch.'),
       seq_of(_H3109_KEYS), {'cam': [-2.1, -2.5, 2.00], 'target': [0.1, 0.0, 1.0], 'lens': 32},
       props=[G.quader(H3109_WAND, H3109_WAND + 0.10, -0.8, 1.2, 0.0, 2.2, '#5A6070')],
       soll={'A': {'ellbogenL': (0, 3), 'rumpf': (0, 2)}, 'O': {'ellbogenL': (0, 3), 'rumpf': (0, 3)},
             'Weg': {'handgelenkL': ('A', 'O', (0, 0, 0)), 'knoechelL': ('A', 'O', (0, 0, 0))}})


# ---------- #3110 Ball umarmen ----------
# Kniestand vor dem Gymnastikball, Brust am Ball, Arme außen herum. Der Rücken rundet sich über dem Ball, der Kopf hängt; die
# Hüfte geht mit, der Ball rollt 15 cm nach vorn. Die Ballmitte folgt aus der Auflage der Brust.
H3110_R, H3110_BRUST = 0.325, 0.100                 # Ball; Abstand Brustwirbelsäule – Brust (Ball gibt etwas nach)
H3110_RUMPF = ((44.0, 48.0, 52.0, 54.0, 50.0, 42.0), (14.0, 45.0, 64.0, 66.0, 78.0, 113.0))


def h3110_rumpf(e):
    from lib import torso
    a = [u + (v - u) * e for u, v in zip(*H3110_RUMPF)]
    t = dict(torso(a[0], spine=a[1], chest=a[2], head=a[5]), upperchest=a[3], neck=a[4], dx=0.0, dy=0.0, dz=0.0)
    m = [(joint(t, 'thighL')[i] + joint(t, 'thighR')[i]) / 2 for i in range(3)]
    hy = 0.06 - 0.24 * e
    return dict(t, dx=-m[0], dy=hy - m[1], dz=0.05 + math.sqrt(0.449 ** 2 - hy * hy) - m[2])


def h3110_ball(p):
    """Ballmitte y, sodass die Wirbelsäule den Ball gerade mit der Dicke der Brust berührt."""
    import numpy as np
    pts = [np.array(joint(p, b)) for b in ('spine', 'chest', 'upperchest', 'neck')]
    fein = [a + (b - a) * k / 12 for a, b in zip(pts, pts[1:]) for k in range(13)]
    d = H3110_R + H3110_BRUST
    return min(float(q[1]) - math.sqrt(max(0.0, d * d - (q[2] - H3110_R) ** 2)) for q in fein)


def h3110_pose(e):
    import numpy as np
    e = round(e, 4)
    p = h3110_rumpf(e)
    C = np.array([0.0, h3110_ball(p), H3110_R])
    for sd, sx in (('L', 1), ('R', -1)):
        H = joint(p, 'thigh' + sd)
        p = aok_bein(p, sd, [sx * 0.12, CX['_blen']('shin' + sd), 0.05], (0.0, -1.0, -1.0))
        p = mob_fuss(p, sd, [0.0, 1.0, -0.12], [0.0, 0.0, 1.0])
        n = np.array([sx * H3110_HAND[0], H3110_HAND[1], H3110_HAND[2]])
        n /= np.linalg.norm(n)
        f = np.array([-sx * 0.75, -0.55, -0.25])
        f = f - (f @ n) * n
        p = aok_arm(p, sd, C + (H3110_R + 0.030) * n, f / np.linalg.norm(f), -n, (sx * 1.0, 0.0, H3110_POL))
    return dict(p, BMx=0.0, BMy=round(float(C[1]), 4), BMz=H3110_R)


H3110_HAND, H3110_POL = (0.62, -0.72, 0.05), 0.1


_H3110, _H3110_KEYS = mob_halten(h3110_pose)
aok_mv('ex-hug-a-ball', _H3110,
       ('Kniestand vor dem Gymnastikball (Ø 65 cm), Oberkörper vorgeneigt, Brust am Ball, die Arme umschließen ihn.',
        {'U21': 'Der Rücken rundet sich über dem Ball, der Ball rollt nach vorn.',
         'O': 'Rücken rund, Kopf hängt; halten, Dehnung zwischen den Schulterblättern.',
         'D132': 'Langsam zurück in die Ausgangsposition.'},
        'Knie am Platz, Arme um den Ball.', 'Ball rollt weg.'),
       seq_of(_H3110_KEYS), {'cam': [-3.0, -0.5, 0.70], 'target': [0.0, -0.2, 0.45], 'lens': 32, 'knoechel': (0.05, 0.03)},
       ground='clamp', props=[G.matte((0.0, 0.1), 'y'), {'t': 'ball', 'r': H3110_R, 'pt': 'BM', 'color': '#7C8494'}],
       soll={'Weg': {'knieR': ('A', 'O', (0, 0, 0))}})


# ---------- #3111 Knie zur Brust ziehen ----------
# Rückenlage, beide Füße flach. Die Oberschenkel schwenken zur Brust, das Becken rollt ein und hebt sich 3 cm; die Arme kommen
# außen herum und umfassen die Schienbeine dicht unter den Knien.
def h3111_becken(hub):
    from ablauf_lib import turn
    p = KF['supine'](0.0)
    z0 = joint(p, 'thighR')[2]

    def rollen(a):
        return turn(turn(p, ['root'], -a, 'x'), ['spine'], -0.5 * a, 'x')
    return rollen(_bis(lambda a: joint(rollen(a), 'thighR')[2] - z0 - hub, 0.0, 40.0)) if hub else p


def h3111_pose(e):
    import numpy as np
    e = round(e, 4)
    p = h3111_becken(0.03 * e)
    w = math.radians(55.0 + 93.0 * e)
    for sd, sx in (('L', 1), ('R', -1)):
        H = np.array(joint(p, 'thigh' + sd))
        t = np.array([0.0, -math.cos(w), math.sin(w)])
        K = H + CX['_blen']('thigh' + sd) * t
        ab = -math.asin((K[2] - 0.088) / CX['_blen']('shin' + sd)) if e == 0 else math.radians(-75.0 + 83.0 * e)
        F = K + CX['_blen']('shin' + sd) * np.array([0.0, -math.cos(ab), math.sin(ab)])
        F[2] = max(F[2], 0.088)
        p = aok_bein(p, sd, F, K - H, 0.0)
        g = min(1.0, e / 0.35)
        p = mob_fuss(p, sd, [sx * 0.05, -1.0, -0.15 * (1 - g) + 0.55 * g], [0.0, -0.55 * g, -1.0])
        K, F = np.array(joint(p, 'shin' + sd)), np.array(joint(p, 'foot' + sd))
        s_ = (F - K) / np.linalg.norm(F - K)
        n = t - (t @ s_) * s_
        n /= np.linalg.norm(n)
        S = np.array(joint(p, 'upperarm' + sd))
        an = np.array([S[0] + sx * 0.10, S[1] - 0.56, 0.035])
        zu = np.array([sx * 0.055, *(K + (0.10 if sd == 'L' else 0.17) * s_ + 0.078 * n)[1:]])
        g = e * e * (3 - 2 * e)
        b = math.sin(math.pi * g)
        ziel = (1 - g) * an + g * zu + np.array([sx * 0.16 * b, 0.0, 0.10 * b])
        finger = (1 - g) * np.array([sx * 0.12, -1.0, -0.05]) + g * np.array([-sx * 1.0, 0.0, 0.0]) + np.array([0, 0, 0.6 * b])
        flaeche = (1 - g) * np.array([0.0, 0.0, -1.0]) - g * n + np.array([-sx * 0.5 * b, 0, 0])
        p = aok_arm(p, sd, ziel, finger, flaeche, (sx * 1.0, 0.1, -0.15))
    return p


_H3111, _H3111_KEYS = mob_halten(h3111_pose)
aok_mv('ex-hug-knees-to-chest', _H3111,
       ('Rückenlage auf der Matte, Knie gebeugt (46 cm hoch), Füße flach, Arme neben dem Körper.',
        {'U21': 'Beide Knie schwenken zur Brust, die Arme kommen außen herum.',
         'O': 'Arme umfassen die Schienbeine unter den Knien, Becken 3 cm angehoben; halten, Dehnung im unteren Rücken.',
         'D132': 'Langsam zurück, bis die Füße wieder stehen.'},
        'Kopf und Schultern am Boden.', 'Kopf hebt.'),
       seq_of(_H3111_KEYS), {'cam': [-3.0, -1.1, 0.75], 'target': [0.0, -0.2, 0.25], 'lens': 36},
       props=[G.matte((0.0, -0.35), 'y')], soll={'Weg': {'hueftR': ('A', 'O', (0, None, 3))}})


# ---------- #3112 Faszienrolle Oberschenkelaußenseite ----------
# Rechte Seitlage im Unterarmstütz, Ellbogen und linker Fuß fest. Der Körper schiebt sich 46 cm zum Kopf, die Rolle rollt halb
# so weit (23 cm) mit und wandert so 23 cm am Oberschenkel entlang. Der Oberarm pendelt dabei um den festen Ellbogen.
H3112_WEG, H3112_T, H3112_ELL = 0.46, (0.09, 0.32), (-0.52, -0.02, 0.05)


def h3112_pose(e):
    import numpy as np
    from ablauf_lib import turn
    from lib import tilt
    e = round(e, 4)
    hx, t, steig = 0.5 * H3112_WEG - H3112_WEG * e, H3112_T[0] + (H3112_T[1] - H3112_T[0]) * e, -0.07

    def lage(b):
        q = dict(tilt(CX['body']((0.0, 0.0, 0.9), 0.0, head=0.0), gy=-(90.0 - b)), dx=0.0, dy=0.0, dz=0.0)
        q = turn(q, ['neck', 'head'], 0.75 * b, 'y')
        H = joint(q, 'thighR')
        return dict(q, dx=hx - H[0], dy=-H[1], dz=2 * BLR_R + 0.068 - steig * t - H[2])
    oben = CX['_blen']('upperarmR')
    b = _bis(lambda x: math.dist(joint(lage(x), 'upperarmR'), H3112_ELL) - oben, 0.0, 50.0)
    p = lage(b)
    H = np.array(joint(p, 'thighR'))
    v = np.array([1.0, 0.0, steig])
    p = aok_bein(p, 'R', H + (CX['_blen']('thighR') + CX['_blen']('shinR') - 2e-4) * v / np.linalg.norm(v), (0.0, -1.0, 0.0))
    p = aok_bein(p, 'L', (0.47, -0.34, 0.088), (0.0, -0.8, 1.0))
    p = mob_fuss(p, 'L', [0.35, -1.0, -0.15], [0.0, -0.15, -1.0])
    l = CX['_blen']('forearmR')
    p = aok_arm(p, 'R', (H3112_ELL[0], H3112_ELL[1] - l + 0.001, 0.034), (0.0, -1.0, -0.08), (0.0, 0.0, -1.0),
                np.array(H3112_ELL) - joint(p, 'upperarmR'), bis=0.0)
    p = aok_arm(p, 'L', np.array(joint(p, 'thighL')) + [-0.13, -0.03, 0.105], (1.0, -0.15, -0.15), (0.0, 0.0, -1.0), (0.0, -0.5, 1.0))
    return blr_rolle(p, hx + t, 0.0, -0.5 * H3112_WEG * e / BLR_R, breit=0.165)


_H3112, _H3112_KEYS = _updown(h3112_pose, 48, 0, 48)
aok_mv('ex-iliotibial-tract-smr', _H3112,
       ('Rechte Seitlage, Faszienrolle quer unter der Außenseite des rechten Oberschenkels knapp unter dem Hüftknochen; rechter '
        'Unterarm stützt, linke Hand auf der Hüfte, linker Fuß vor dem rechten Bein am Boden.',
        {'U29': 'Der Körper schiebt sich über dem festen Ellbogen zum Kopf, die Rolle wandert zum Knie.',
         'O': 'Rolle 13 cm über dem Knie.',
         'D77': 'Zurück, bis die Rolle wieder unter dem Hüftknochen liegt.'},
        'Rumpf fest, Ellbogen und linker Fuß am Platz.', 'Rollen über Gelenke oder Knochen.'),
       seq_of(_H3112_KEYS), {'cam': [0.0, -3.1, 0.75], 'target': [0.0, 0.0, 0.32], 'lens': 34}, ground='clamp',
       props=[G.matte((0.0, 0.0), 'x')] + blr_props(),
       soll={'A': {'knieR': (0, 3)}, 'O': {'knieR': (0, 3)}, 'Weg': {'hueftR': ('A', 'O', (-46, 0, None)), 'ellbogenR': ('A', 'O', (0, 0, 0))}})


# ---------- #3113 Raupengang ----------
# Vorbeugen, Hände 30 cm vor die Füße; Handschritte bis 140 cm (Liegestütz), dann Fußschritte zu den Händen, aufrichten. Die
# Ansicht fährt die 110 cm mit, damit Anfang und Ende gleich sind (wie beim Gehen, walk4).
H3113_BEIN = CX['_blen']('thighR') + CX['_blen']('shinR') - 4e-4
H3113_D, H3113_ALPHA = (0.30, 1.40), (-6.0, 73.0)
H3113_FUSS = [0.0, -0.989, -0.148]


def h3113_pose(hr, hl, fr, fl, lift=None):
    """Handgelenke hr/hl und Sprunggelenke fr/fl als Strecke nach vorn; lift = (Glied, Höhe) hebt eines davon an."""
    import numpy as np
    d = min(max((hr + hl) / 2 - (fr + fl) / 2, 0.0), H3113_D[1])
    alpha = H3113_ALPHA[0] + (H3113_ALPHA[1] - H3113_ALPHA[0]) * (d - H3113_D[0]) / (H3113_D[1] - H3113_D[0])
    s = max(0.0, min(1.0, (alpha - 30.0) / 40.0))
    a, m = math.radians(alpha), -(fr + fl) / 2
    g = math.radians(50.0 * s)                          # Ferse hebt sich, die Zehenspitzen bleiben am Platz
    f0 = CX['_blen']('footR') * 0.989 + 0.055
    fy, fz = f0 * math.cos(g) - 0.088 * math.sin(g) - f0, f0 * math.sin(g) + 0.088 * math.cos(g)
    fuss = {sd: [sx * 0.125, -f + fy, fz + (lift[1] if lift and lift[0] == 'f' + sd else 0.0)]
            for sd, sx, f in (('L', 1, fl), ('R', -1, fr))}
    r = np.array([0.0, -math.sin(a), math.cos(a)])

    def huefte(x):
        return np.array([0.0, m + fy, fz]) + x * r
    beinx = _bis(lambda x: max(math.dist(huefte(x) + np.array([sx * 0.09, 0, 0]), fuss[sd]) for sd, sx in (('L', 1), ('R', -1)))
                 - H3113_BEIN, 0.6, 0.87)
    hand = {sd: [sx * 0.17, -h, 0.033 + (lift[1] if lift and lift[0] == 'h' + sd else 0.0)] for sd, sx, h in (('L', 1, hl), ('R', -1, hr))}
    arm = CX['_blen']('upperarmR') + CX['_blen']('forearmR') - 1e-3

    def rumpf(lean):
        return CX['body'](tuple(huefte(beinx)), lean, head=min(lean + 8.0, 78.0 + 0.45 * max(0.0, lean - 78.0)))
    p = rumpf(_bis(lambda x: arm - max(math.dist(joint(rumpf(x), 'upperarm' + sd), hand[sd]) for sd in 'LR'), 60.0, 150.0))
    for sd, sx in (('L', 1), ('R', -1)):
        p = aok_bein(p, sd, fuss[sd], (0.0, -1.0, 0.1))
        p['foot' + sd] = dir_to('foot' + sd, [0.0, -math.cos(g + 0.1484), -math.sin(g + 0.1484)])
        p = aok_arm(p, sd, hand[sd], (sx * 0.05, -1.0, -0.12), (0.0, 0.0, -1.0), (sx * 0.5, 0.9, 0.2), bis=0.0)
    return p


def h3113_beuge(e, unten, vor):
    """e = 0 Stand, 1 Vorbeuge mit den Händen am Boden (unten); vor = Strecke der Füße nach vorn."""
    import numpy as np
    e = round(e, 4)
    if e == 1.0:
        return unten
    lean1 = math.degrees(math.atan2(joint(unten, 'thighR')[1] - joint(unten, 'upperarmR')[1],
                                    joint(unten, 'upperarmR')[2] - joint(unten, 'thighR')[2]))
    lean, a = lean1 * e, math.radians(H3113_ALPHA[0] * math.sin(math.pi / 2 * e))
    knie = 0.0012 * (1 - e)
    H = (0.0, -vor - (H3113_BEIN - knie) * math.sin(a),
         0.088 + (H3113_BEIN - knie) * math.cos(a) - 0.0008)
    p = CX['body'](H, lean, head=min(lean + 8.0 * e, 78.0 + 0.45 * max(0.0, lean - 78.0)))
    for sd, sx in (('L', 1), ('R', -1)):
        p = aok_bein(p, sd, [sx * 0.125, -vor, 0.088], (0.0, -1.0, 0.1))
        p['foot' + sd] = dir_to('foot' + sd, H3113_FUSS)
        S, S1, W1 = (np.array(joint(q, n + sd)) for q, n in ((p, 'upperarm'), (unten, 'upperarm'), (unten, 'hand')))
        d1 = (W1 - S1) / np.linalg.norm(W1 - S1)
        d0 = np.array([sx * 0.10, -0.03, -1.0])
        d = (1 - e) * d0 + e * d1
        d /= np.linalg.norm(d)
        g = min(1.0, max(0.0, (e - 0.5) / 0.4))
        h = (1 - g) * d + g * np.array([sx * 0.05, -1.0, -0.12])
        f = (1 - e) * np.array([-sx * 1.0, 0.1, 0.0]) + e * ((1 - g) * np.array([0, 1.0, 0.0]) + g * np.array([0, 0, -1.0]))
        p = aok_arm(p, sd, S + (np.linalg.norm(W1 - S1) - 0.004 * (1 - e)) * d, h, f, (sx * 0.5, 0.9, 0.2), bis=0.0)
    return p


def h3113_keys():
    a, b = H3113_D
    v = b - a
    hr = hl = a
    fr = fl = 0.0
    unten0, unten1 = h3113_pose(a, a, 0.0, 0.0), h3113_pose(b, b, v, v)

    def k(x):
        return 0.5 - 0.5 * math.cos(math.pi * x)
    keys = [(f, 'A' if f == 0 else 'V%d' % f, h3113_beuge(k(f / 24), unten0, 0.0)) for f in range(0, 24, 4)] + [(24, 'F', unten0)]
    f = 24
    for i, (sd, ziel) in enumerate((('R', a + v / 4), ('L', a + v / 2), ('R', a + 3 * v / 4), ('L', b), ('R', b))):
        n0 = hr if sd == 'R' else hl
        for t, h in ((3, 0.03), (6, 0.03), (9, 0.0)):
            x = n0 + (ziel - n0) * t / 9
            hr, hl = (x, hl) if sd == 'R' else (hr, x)
            keys.append((f + t, 'O' if (i, t) == (4, 9) else 'H%d_%d' % (i, t), h3113_pose(hr, hl, fr, fl, ('h' + sd, h))))
        f += 9
    for i, (sd, ziel) in enumerate((('R', v / 5), ('L', 2 * v / 5), ('R', 3 * v / 5), ('L', 4 * v / 5), ('R', v), ('L', v))):
        n0 = fr if sd == 'R' else fl
        for t, h in ((3, 0.025), (5, 0.025), (8, 0.0)):
            x = n0 + (ziel - n0) * t / 8
            fr, fl = (x, fl) if sd == 'R' else (fr, x)
            keys.append((f + t, 'G' if (i, t) == (5, 8) else 'N%d_%d' % (i, t), h3113_pose(hr, hl, fr, fl, ('f' + sd, h))))
        f += 8
    keys += [(f + t, 'D%d' % (f + t), h3113_beuge(1 - k(t / 24), unten1, v)) for t in range(4, 24, 4)]

    def fahrt(x):
        x = max(0.0, min(1.0, (x - 20.0) / 101.0))
        return v * x * x * (3 - 2 * x)
    keys = [(x, n, dict(q, dy=q['dy'] + fahrt(x))) for x, n, q in keys]
    keys.append((f + 24, 'E', dict(keys[0][2])))
    return timed(keys, 144)


_H3113, _H3113_KEYS = h3113_keys()
aok_mv('ex-inchworm', _H3113,
       ('Stand, Fersen 25 cm, Knie locker, Rumpf aufrecht, Arme hängen.',
        {'F': 'Vorbeugen mit gestreckten Knien, bis die Hände 30 cm vor den Füßen flach aufliegen.',
         'O': 'In Handschritten von je 27 cm vor bis zum Liegestütz: Hände 140 cm vor den Füßen, Körper gerade.',
         'G': 'Mit gestreckten Beinen in kleinen Schritten zu den Händen gehen.',
         'D133': 'Aufrichten.'},
        'Knie möglichst gestreckt.', 'Hüfte hängt im Liegestütz.'),
       seq_of(_H3113_KEYS), {'cam': [-3.6, -0.2, 0.75], 'target': [0.0, -0.2, 0.75], 'lens': 32, 'knoechel': (0.08, 0.03)}, ground='clamp',
       soll={'F': {'knieR': (0, 6)}, 'O': {'knieR': (0, 6), 'ellbogenR': (0, 15)}, 'G': {'knieR': (0, 6)}})


# ---------- #3114 Leistendehnung für Fortgeschrittene ----------
# Grätschstand 110 cm, Hände vor dem Körper am Boden. Das rechte Knie beugt tief, die Hüftgelenke sinken auf 35 cm und wandern
# mit dem gestreckten linken Bein nach rechts; der linke Fuß dreht auf der Ferse, bis die Zehen nach oben zeigen.
H3114_W, H3114_HY, H3114_HAND = 0.55, 0.12, (-0.16, -0.42, 0.033)


def h3114_pose(e):
    import numpy as np
    e = round(e, 4)
    lang = CX['_blen']('thighL') + CX['_blen']('shinL') - 4e-4
    q = CX['body']((0.0, 0.0, 0.9), 0.0)
    b = joint(q, 'thighL')[0]
    za = 0.088 - 0.006 * e
    z0 = 0.088 + math.sqrt(lang ** 2 - (H3114_W - b) ** 2 - H3114_HY ** 2)
    z = z0 + (0.35 - z0) * e
    x = H3114_W - math.sqrt(lang ** 2 - (z - za) ** 2 - H3114_HY ** 2) - b
    hand = {sd: np.array([H3114_HAND[0] + sx * 0.14, *H3114_HAND[1:]]) for sd, sx in (('L', 1), ('R', -1))}
    arm = CX['_blen']('upperarmR') + CX['_blen']('forearmR') - 0.004

    def rumpf(lean):
        return CX['body']((x, H3114_HY, z), lean, head=lean - 25.0)
    p = rumpf(_bis(lambda a: arm - max(math.dist(joint(rumpf(a), 'upperarm' + sd), hand[sd]) for sd in 'LR'), 25.0, 160.0))
    p = aok_bein(p, 'L', (H3114_W, 0.0, za), (0.0, -1.0 + 0.7 * e, 0.2 + 0.8 * e))
    p = mob_fuss(p, 'L', [0.40 * (1 - e) + 0.10 * e, -0.92 * (1 - e) - 0.25 * e, -0.14 * (1 - e) + 1.0 * e], [1.0 * e, 0.0, -1.0 + 0.7 * e])
    p = aok_bein(p, 'R', (-H3114_W, 0.0, 0.088), (-0.65, -1.0, 0.15))
    p['footR'] = dir_to('footR', [-0.50, -0.853, -0.148])
    for sd, sx in (('L', 1), ('R', -1)):
        p = aok_arm(p, sd, hand[sd], (sx * 0.08, -1.0, -0.12), (0.0, 0.0, -1.0), (sx * 0.6, 0.9, 0.2), bis=0.0)
    return p


_H3114, _H3114_KEYS = mob_halten(h3114_pose)
aok_mv('ex-intermediate-groin-stretch', _H3114,
       ('Grätschstand, Sprunggelenke 110 cm auseinander, Zehen leicht außen; Rumpf vorgebeugt, Hände vor dem Körper am Boden.',
        {'U21': 'Das rechte Knie beugt sich, die Hüfte sinkt nach rechts; das linke Bein bleibt gestreckt.',
         'O': 'Hüftgelenke 35 cm hoch, linke Zehen nach oben; halten, Dehnung innen am linken Oberschenkel.',
         'D132': 'Langsam zurück in den Grätschstand.'},
        'Rechte Ferse am Boden, Hände.', 'Rundrücken.'),
       seq_of(_H3114_KEYS), {'cam': [0.0, -3.4, 0.80], 'target': [0.0, 0.0, 0.50], 'lens': 32, 'knoechel': (0.08, 0.04)}, ground='clamp',
       soll={'A': {'knieL': (0, 4), 'knieR': (0, 5)}, 'O': {'knieL': (0, 4), 'becken': (None, None, 35)}})


# ---------- #3115 Hüftbeuger- und Quadrizepsdehnung für Fortgeschrittene ----------
# Halbkniestand, das rechte Knie bleibt auf der Matte. Die rechte Hand hält den Fußrücken schon am Anfang, der Unterschenkel ist
# dafür angehoben; die Schulter zieht nach hinten. Die Hüfte schiebt 8 cm vor, die Ferse kommt näher ans Gesäß.
H3115_KNIE, H3115_HY, H3115_W = (-0.09, 0.0, 0.055), (0.0, -0.08), (54.0, 58.0)


def h3115_pose(e):
    import numpy as np
    from ablauf_lib import turn_about
    e = round(e, 4)
    hy = H3115_HY[0] + (H3115_HY[1] - H3115_HY[0]) * e
    hz = H3115_KNIE[2] + math.sqrt(CX['_blen']('thighR') ** 2 - hy * hy)

    def rumpf(d):
        q = turn_about(CX['body']((0.0, hy, hz), 0.0, head=0.0), ['chest', 'upperchest'] + ['clav' + s for s in 'LR'], [0, 0, 1.0], -d)
        q = turn_about(q, ['spine'], [0, 0, 1.0], -0.5 * d)
        return turn_about(q, ['clavR'], [0, 0, 1.0], -0.7 * d)

    def bein(q):
        w = math.radians(H3115_W[0] + (H3115_W[1] - H3115_W[0]) * e)
        s_ = np.array([0.0, math.cos(w), math.sin(w)])
        K = np.array(joint(dict(q, thighR=dir_to('thighR', np.array(H3115_KNIE) - joint(q, 'thighR'))), 'shinR'))
        q = aok_bein(q, 'R', K + CX['_blen']('shinR') * s_, np.array([0.0, -1.0, -0.6]))
        rist = np.array([0.0, math.sin(w), -math.cos(w)])                 # Vorderseite des Unterschenkels: hinten unten
        f = s_ + 0.12 * rist
        return mob_fuss(q, 'R', f, -rist), s_, rist

    def griff(q):
        q, s_, rist = bein(q)
        A_ = np.array(joint(q, 'footR'))
        return q, A_ + 0.075 * s_ + 0.058 * rist, s_, rist
    arm = CX['_blen']('upperarmR') + CX['_blen']('forearmR')

    def weit(d):
        q, g, s_, rist = griff(rumpf(d))
        h = h3115_hand(s_)
        return math.dist(joint(q, 'upperarmR'), g - 0.45 * CX['_blen']('handR') * h) - (arm - 0.006 - 0.012 * e)
    d = _bis(lambda x: -weit(x), 0.0, 45.0)
    p, g, s_, rist = griff(rumpf(d))
    p = dict(aok_arm(p, 'R', g, h3115_hand(s_), -rist, (-0.5, 0.8, 0.1)), faustR=0.6)
    p = aok_bein(p, 'L', [0.10, -0.52, 0.088], (0.0, -1.0, 0.4))
    p['footL'] = dir_to('footL', [0.0, -0.989, -0.148])
    K, H = np.array(joint(p, 'shinL')), np.array(joint(p, 'thighL'))
    t = (K - H) / np.linalg.norm(K - H)
    oben = np.cross([1.0, 0, 0], t)
    oben = oben if oben[2] > 0 else -oben
    return aok_arm(p, 'L', K - 0.10 * t + 0.078 * oben, t - 0.25 * oben + np.array([-0.2, 0, 0]), -oben, (1.0, 0.5, -0.2))


def h3115_hand(s_):
    """Finger quer über den Fußrücken nach innen, leicht nach unten."""
    import numpy as np
    h = np.array([0.75, 0.0, 0.0]) - 0.65 * s_
    return h / np.linalg.norm(h)


_H3115, _H3115_KEYS = mob_halten(h3115_pose)
aok_mv('ex-intermediate-hip-flexor-and-quad-stretch', _H3115,
       ('Halbkniestand auf der Matte: rechtes Knie am Boden, linker Fuß flach davor, Rumpf aufrecht, linke Hand auf dem linken '
        'Oberschenkel; die rechte Hand hält den rechten Fußrücken, der Unterschenkel ist angehoben.',
        {'U21': 'Die Hüfte schiebt nach vorn, die Hand zieht die Ferse zum Gesäß.',
         'O': 'Hüfte 8 cm weiter vorn, Knie eng gebeugt; halten, Dehnung vorn am rechten Oberschenkel.',
         'D132': 'Langsam zurück in die Ausgangsposition.'},
        'Oberkörper aufrecht.', 'Hohlkreuz.'),
       seq_of(_H3115_KEYS), {'cam': [-3.1, 0.35, 0.85], 'target': [0.0, -0.05, 0.62], 'lens': 34, 'knoechel': (0.05, 0.03)},
       props=[G.matte((0.0, -0.15), 'y')], soll={'O': {'rumpf': (0, 6)}, 'Weg': {'hueftR': ('A', 'O', (None, 8, None))}})


# ---------- #3116 Iron Cross (Dehnung) ----------
# Bauchlage, Arme in T. Das rechte Knie beugt sich, der Fuß schwenkt im Bogen über den Rücken nach links neben die Hüfte, das
# Becken rollt 45° mit; Brust und Arme bleiben liegen. Die linke Seite ist das Spiegelbild.
RO = _load('ablauf_rotation')
RO['_UPB'] = ('root', 'spine', 'chest', 'upperchest', 'neck', 'head')


def h3116_pose(e):
    import numpy as np
    from ablauf_lib import turn_about
    e = round(e, 4)
    p = SR['upb_body'](0.0)
    m0 = [(joint(p, 'thighL')[i] + joint(p, 'thighR')[i]) / 2 for i in range(3)]
    S0 = [(joint(p, 'upperarmL')[i] + joint(p, 'upperarmR')[i]) / 2 for i in range(3)]
    ank = {sd: np.array(joint(p, 'foot' + sd)) for sd in 'LR'}
    r = 45.0 * e
    for n, k in (('root', 1.0), ('spine', 0.6), ('chest', 0.2)):
        p = turn_about(p, [n], [0.0, 1.0, 0.0], r * k)
    S = [(joint(p, 'upperarmL')[i] + joint(p, 'upperarmR')[i]) / 2 for i in range(3)]
    p = dict(p, dx=p['dx'] + S0[0] - S[0], dy=p['dy'] + S0[1] - S[1], dz=p['dz'] + S0[2] - S[2])
    H = np.array(joint(p, 'thighL'))
    v = ank['L'] - H
    p = aok_bein(p, 'L', H + v / np.linalg.norm(v) * (CX['_blen']('thighL') + CX['_blen']('shinL') - 2e-4), (0.0, 0.0, -1.0))
    p = mob_fuss(p, 'L', [0.03, 1.0, -0.25], [0.0, 0.25, 1.0])
    H = np.array(joint(p, 'thighR'))
    lang = CX['_blen']('thighR') + CX['_blen']('shinR') - 2e-4
    P0, P1, P2 = ank['R'], np.array([-0.12, m0[1] + 0.62, 0.72]), np.array([0.30, m0[1] + 0.03, 0.50])
    F = (1 - e) ** 2 * P0 + 2 * e * (1 - e) * P1 + e * e * P2
    if e == 0 or np.linalg.norm(F - H) > lang:
        F = H + (F - H) / np.linalg.norm(F - H) * lang
    pol = np.array([0.15 * e, 1.6 * e, -1.0 + 0.8 * e])
    p = aok_bein(p, 'R', F, pol, 75.0 - 45.0 * e)
    for sd, sx in (('L', 1), ('R', -1)):
        S = np.array(joint(p, 'upperarm' + sd))
        p = aok_arm(p, sd, (S[0] + sx * 0.550, S[1], 0.033), (sx * 1.0, 0.0, -0.10), (0.0, 0.0, -1.0), (0.0, 1.0, 0.4), bis=0.0)
    return p


def h3116_keys():
    def k(f):
        return 0.5 - 0.5 * math.cos(math.pi * f / 36)
    r = {f: h3116_pose(k(f) if f <= 36 else 1 - k(f - 36)) for f in range(0, 73, 4)}
    keys = [(f, 'A' if f == 0 else 'O' if f == 36 else 'R%d' % f, q) for f, q in r.items() if f < 72]
    keys += [(72 + f, 'M' if f == 0 else 'P' if f == 36 else 'L%d' % f, RO['mirror'](q)) for f, q in r.items() if f < 72]
    return timed(keys, 144)


_H3116, _H3116_KEYS = h3116_keys()
aok_mv('ex-iron-crosses-stretch', _H3116,
       ('Bauchlage auf der Matte, Arme seitlich gestreckt, Handflächen unten, Beine lang.',
        {'O': 'Rechtes Knie gebeugt, der Fuß ist im Bogen über den Rücken nach links geschwenkt, Becken 45° gedreht.',
         'M': 'Zurück in die Bauchlage.',
         'P': 'Dasselbe mit dem linken Bein nach rechts.'},
        'Brust und Arme am Boden.', 'Schulter hebt.'),
       seq_of(_H3116_KEYS), {'cam': [0.0, 1.6, 2.60], 'target': [0.0, 0.15, 0.10], 'lens': 32, 'knoechel': (0.045, 0.02)}, ground='floor',
       props=[G.matte((0.0, 0.32), 'y')], soll={'A': {'knieR': (0, 5)}})


# ---------- #3117 Isometrische Nackenübung vorn und hinten ----------
# Stand. Beide Handflächen drücken gegen die Stirn, gleiten dann seitlich um den Helm an den Hinterkopf und am Ende zurück;
# der Kopf bleibt dabei stehen. Die Hände laufen auf einer Kugel um den Helm.
H3117_HELM = (0.0, 0.014, 1.645)                 # Mitte des Helms in der Ruhepose


def h3117_pose(u):
    """u: 0 Hände an der Stirn, 1 am Hinterkopf."""
    import numpy as np
    from ablauf_lib import carried
    u = round(u, 4)
    p = SR['srh_stand']()
    m = np.array(carried(p, 'head', H3117_HELM))
    phi, hoch = math.radians(20.0 + 141.0 * u), math.radians(18.0 - 8.0 * u)
    r = 0.172 - 0.018 * u + 0.055 * math.sin(math.pi * u)
    for sd, sx in (('L', 1), ('R', -1)):
        n = np.array([sx * math.sin(phi) * math.cos(hoch), -math.cos(phi) * math.cos(hoch), math.sin(hoch)])
        p = aok_arm(p, sd, m + r * n, (-sx * (0.45 + 0.35 * u), 0.0, 0.9 - 0.35 * u), -n,
                    (sx * (0.55 + 0.45 * math.sin(math.pi * u / 2)), -0.8 + 0.5 * u, -0.75 + 0.45 * u))
    return p


def h3117_keys():
    """Vorn bis 2,1 s, umgreifen bis 3,1 s, hinten bis 5,1 s, zurück an die Stirn bis 6 s."""
    def weich(t):
        return 0.5 - 0.5 * math.cos(math.pi * t)
    keys = [(0, 'A', h3117_pose(0.0)), (50, 'V', h3117_pose(0.0))]
    keys += [(50 + f, 'W%d' % f, h3117_pose(weich(f / 24))) for f in range(3, 24, 3)]
    keys += [(74, 'O', h3117_pose(1.0)), (122, 'O2', h3117_pose(1.0))]
    keys += [(122 + f, 'Z%d' % f, h3117_pose(1.0 - weich(f / 22))) for f in range(3, 21, 3)]
    return timed(keys, 144)


_H3117, _H3117_KEYS = h3117_keys()
aok_mv('ex-isometric-neck-exercise-front-and-back', _H3117,
       ('Stand, Füße hüftbreit, Knie locker, Rumpf aufrecht, Schultern unten; beide Handflächen an der Stirn.',
        {'V': 'Der Kopf drückt nach vorn gegen die Hände, nichts bewegt sich.',
         'W12': 'Die Hände wechseln seitlich am Kopf vorbei an den Hinterkopf.',
         'O': 'Der Kopf drückt nach hinten gegen die Hände, nichts bewegt sich.',
         'Z12': 'Lösen, Hände zurück an die Stirn.'},
        'Kopf.', 'Kopf nickt.'),
       seq_of(_H3117_KEYS), {'cam': [-2.6, -0.9, 1.65], 'target': [0.0, -0.06, 1.42], 'lens': 58},
       soll={'A': {'rumpf': (0, 3)}, 'O': {'rumpf': (0, 3)}})
M['a-isometric-neck-exercise-front-and-back'].update(cam=[-2.6, -0.9, 1.65], target=[0.0, -0.03, 1.45], lens=78)


# ---------- #3118 Isometrische Nackenübung seitlich ----------
# Stand. Die rechte Handfläche drückt gegen die rechte Schläfe, dann senkt sich dieser Arm und der linke hebt sich an die linke
# Schläfe; der Kopf bleibt stehen.
def h3118_arm(p, sd, u):
    """u: 0 Arm hängt, 1 Handfläche an der Schläfe."""
    import numpy as np
    from ablauf_lib import carried
    sx = 1 if sd == 'L' else -1
    a = SR['srh_arm'](p, sd, [sx * 0.10, 0.0, -1.0], [-sx, 0.0, 0.0])
    g0 = np.array(joint(a, 'hand' + sd)) + 0.45 * CX['_blen']('hand' + sd) * np.array([sx * 0.10, 0.0, -1.0]) + [0.0, 0.0, 0.01]
    n = np.array([sx * 0.89, -0.44, 0.12])
    g1 = np.array(carried(p, 'head', H3117_HELM)) + H3118_R * n
    b = np.array([sx * 0.52, -0.42, 1.22])
    g = (1 - u) ** 2 * g0 + 2 * u * (1 - u) * b + u * u * g1
    w = math.radians(165.0 * u)
    return aok_arm(p, sd, g, (sx * 0.10 * (1 - u), -math.sin(w), -math.cos(w)),
                   (-sx * (1.0 - 0.11 * u), 0.44 * u * u, 0.0),
                   (sx * (0.15 + 0.85 * u), 0.9 - 1.2 * u, -0.3))


H3118_R = 0.172


def h3118_pose(r, li):
    return h3118_arm(h3118_arm(SR['srh_stand'](), 'R', round(r, 4)), 'L', round(li, 4))


def h3118_keys():
    """Rechts bis 2 s, Wechsel bis 3 s, links bis 5 s, Wechsel bis 6 s."""
    def weich(t):
        return 0.5 - 0.5 * math.cos(math.pi * t)
    keys = []
    for t0, von, n in ((0, (1.0, 0.0), 'A'), (72, (0.0, 1.0), 'O')):
        keys += [(t0, n, h3118_pose(*von)), (t0 + 48, n + '2', h3118_pose(*von))]
        for f in range(2, 24, 2):
            k = weich(f / 24)
            keys.append((t0 + 48 + f, '%s%d' % ('W' if n == 'A' else 'Z', f),
                         h3118_pose(von[0] + (von[1] - von[0]) * k, von[1] + (von[0] - von[1]) * k)))
    return timed(keys, 144)


_H3118, _H3118_KEYS = h3118_keys()
aok_mv('ex-isometric-neck-exercise-sides', _H3118,
       ('Stand, Füße hüftbreit, Knie locker, Rumpf aufrecht, Schultern unten; rechte Handfläche an der rechten Schläfe, linker '
        'Arm hängt.',
        {'A2': 'Der Kopf drückt gegen die rechte Hand, nichts bewegt sich.',
         'W12': 'Rechter Arm senkt sich, linke Hand geht an die linke Schläfe.',
         'O2': 'Der Kopf drückt gegen die linke Hand, nichts bewegt sich.',
         'Z12': 'Wechsel zurück nach rechts.'},
        'Kopf.', 'Kopf neigt.'),
       seq_of(_H3118_KEYS), {'cam': [0.0, -3.2, 1.60], 'target': [0.0, 0.0, 1.32], 'lens': 60},
       soll={'A': {'rumpf': (0, 3), 'schultern_quer': (0, 2)}, 'O': {'rumpf': (0, 3), 'schultern_quer': (0, 2)}})
M['a-isometric-neck-exercise-sides'].update(cam=[0.0, -3.2, 1.60], target=[0.0, 0.0, 1.36], lens=78)


# ---------- #3119 Dehnung von Tractus und Gesäß ----------
# Rückenlage, linkes Bein gestreckt. Das rechte Bein kippt gestreckt quer nach links, bis der Fuß 40 cm links der Mitte steht. Der
# Gurt liegt um die rechte Sohle, beide Enden in der linken Hand; er bleibt gleich lang, die Hand zieht nach außen.
def h3119_koerper(e):
    p = KF['supine'](0.0)
    lang = {sd: CX['_blen']('thigh' + sd) + CX['_blen']('shin' + sd) - 1e-4 for sd in 'LR'}
    H = joint(p, 'thighL')
    p = aok_bein(p, 'L', [H[0], H[1] - math.sqrt(lang['L'] ** 2 - (H[2] - 0.09) ** 2), 0.09], (0.0, 0.0, 1.0), 8.0)
    H = joint(p, 'thighR')
    w = math.asin((0.40 - H[0]) / lang['R']) * e
    a = math.radians(70.0)
    d = (math.sin(w), -math.cos(w) * math.cos(a), math.cos(w) * math.sin(a))
    k = (-math.sin(w) * math.sin(a) * 0.0, math.sin(a), math.cos(a))
    p = aok_bein(p, 'R', [H[i] + lang['R'] * d[i] for i in range(3)], k, 2.0)
    S = joint(p, 'upperarmR')
    return aok_arm(p, 'R', (S[0] - 0.57, S[1] - 0.02, 0.035), (-1.0, 0.0, -0.02), (0.0, 0.0, 1.0), (-0.2, 0.5, -0.1))


def h3119_hand(w):
    """Weg der linken Hand: 0 über der Brust links, 1 außen neben der Schulter tief."""
    return [0.20 + 0.42 * w, H3119_Y - 0.12 + 0.10 * w, 0.42 - 0.26 * w]


H3119_Y = joint(KF['supine'](0.0), 'upperarmL')[1]


def h3119_gurt(p, sd):
    from ablauf_lib import carried
    return carried(p, 'footR', H3102_SOHLE[sd])


H3119_L = math.dist(h3119_gurt(h3119_koerper(0.0), 'L'), h3119_hand(0.0))


def h3119_pose(e):
    import numpy as np
    e = round(e, 4)
    p = h3119_koerper(e)
    g = h3119_gurt(p, 'L')
    w = 0.0 if e == 0 else min((k / 400 for k in range(0, 521)), key=lambda k: abs(math.dist(g, h3119_hand(k)) - H3119_L))
    z = np.array(h3119_hand(w))
    d = np.array(g) - z
    d /= np.linalg.norm(d)

    # Faust erst in Zugrichtung, am Umkehrpunkt in Verlängerung des Unterarms mit der Handfläche zum Zug des Gurts
    h = (1 - e) * np.array([-0.35, -0.10, 0.93]) + e * np.array([0.95, -0.25, 0.10])
    f = (1 - e) * np.array([-0.93, -0.35, -0.35]) + e * d

    def arm(tief):
        return aok_arm(p, 'L', z, h, f, (1.0, 0.3, tief))
    tief = -0.5
    while joint(arm(tief), 'forearmL')[2] < 0.075 and tief < 2.0:             # Ellbogen nie in den Boden
        tief += 0.05
    p = arm(tief)
    p['faustL'] = 1.0
    for sd in 'LR':
        for i, c in enumerate('xyz'):
            p['S' + sd + c] = round(float(h3119_gurt(p, sd)[i]), 4)
    return p


def h3119_props():
    h0, u, q = griffseite._griffachse('L')
    from lib import _skeleton
    m = h0 + 0.45 * (_skeleton()['handL']['tail'] - h0)

    def hand(x):
        return on('handL', [float(v) for v in m + x * q])
    return [G.rohr(hand(-0.048), hand(0.048), 0.013, '#C2410C'),
            dict(G.rohr(hand(-0.012), 'p:SL', 0.008, '#C2410C'), frei=True),
            dict(G.rohr(hand(0.012), 'p:SR', 0.008, '#C2410C'), frei=True),
            dict(G.rohr('p:SL', 'p:SR', 0.008, '#C2410C'), frei=True)]


_H3119, _H3119_KEYS = aok_halten(h3119_pose)
aok_mv('ex-it-band-and-glute-stretch', _H3119,
       ('Rückenlage auf der Matte, linkes Bein gestreckt; rechtes Bein gestreckt auf 70°, Gurt um die Sohle, beide Enden in der '
        'linken Hand, rechter Arm seitlich am Boden.',
        {'U18': 'Die linke Hand zieht den Gurt nach außen, das rechte Bein kippt gestreckt quer über den Körper.',
         'O': 'Rechter Fuß 40 cm links der Mitte; halten, Dehnung außen an Hüfte und Oberschenkel.',
         'D132': 'Langsam zurück in die Ausgangsposition.'},
        'Schultern und linkes Bein am Boden.', 'Rechte Schulter hebt.'),
       seq_of(_H3119_KEYS), {'cam': [-0.35, -1.75, 2.65], 'target': [0.10, -0.30, 0.20], 'lens': 32},
       ground='clamp', props=[G.matte((0.0, 0.0), 'y')] + h3119_props(),
       soll={'A': {'knieR': (0, 3), 'knieL': (0, 3), 'huefteR': (70, 5)}, 'O': {'knieR': (0, 3), 'knieL': (0, 3)}})


# ---------- #3120 Knie über den Körper ----------
# Wie #3078, aber das Becken dreht 80° und beide Arme bleiben in T am Boden.
def h3120_pose(e):
    global DNS_ROLL
    alt, DNS_ROLL = DNS_ROLL, 80.0
    try:
        p = dns_pose(e)
    finally:
        DNS_ROLL = alt
    S = joint(p, 'upperarmL')
    return aok_arm(p, 'L', (S[0] + 0.575, S[1], 0.035), (1.0, 0.0, -0.02), (0.0, 0.0, 1.0), (0.2, 0.5, -0.1))


_H3120, _H3120_KEYS = mob_halten(h3120_pose)
aok_mv('ex-knee-across-the-body', _H3120,
       ('Rückenlage auf der Matte, linkes Bein gestreckt, rechtes Knie 90° über der Hüfte, Arme seitlich in T.',
        {'U21': 'Das rechte Knie sinkt quer über den Körper nach links, das Becken dreht mit, der Kopf dreht nach rechts.',
         'O': 'Rechtes Knie links auf der Matte, beide Schultern liegen; halten, Dehnung im Gesäß und unteren Rücken.',
         'D132': 'Langsam zurück in die Ausgangsposition.'},
        'Schultern am Boden.', 'Schulter hebt.'),
       seq_of(_H3120_KEYS), {'cam': [0.0, -1.1, 2.90], 'target': [0.0, -0.45, 0.10], 'lens': 32, 'knoechel': (0.05, 0.03)},
       props=[G.matte((0.0, -0.45), 'y')], soll={'A': {'knieR': (90, 3), 'knieL': (0, 3)}, 'O': {'knieR': (90, 5), 'knieL': (0, 3)}})


# ---------- #3121 Kniekreisen ----------
# Stand, Füße zusammen, Oberkörper vorgebeugt, Hände auf den Knien. Die Knie kreisen zusammen waagrecht (Ø 10 cm): nach vorn sinkt
# das Becken, zur Seite kippen beide Beine. Zwei Kreise rechtsherum, zwei linksherum, dazwischen durch die Mitte.
H3121_LEAN = 62.0


def h3121_beine(tief, kipp):
    """tief: Beckenhöhe (m); kipp: Knie zur Seite (rad, + = links)."""
    p = CX['body']((0.0, 0.10, tief), H3121_LEAN, head=-30.0)
    for sd, sx in (('L', 1), ('R', -1)):
        p = aok_bein(p, sd, [sx * 0.055, 0.0, 0.088], (math.sin(kipp), -math.cos(kipp), 0.0))
        p['foot' + sd] = dir_to('foot' + sd, [0.0, -0.989, -0.148])
    return p


def h3121_knie(p):
    a, b = joint(p, 'shinL'), joint(p, 'shinR')
    return [(a[i] + b[i]) / 2 for i in range(2)]


H3121_Z = _bis(lambda z: math.degrees(math.acos(min(1.0, sum(
    (joint(q, 'shinR')[i] - joint(q, 'thighR')[i]) * (joint(q, 'footR')[i] - joint(q, 'shinR')[i]) for i in range(3))
    / CX['_blen']('thighR') / CX['_blen']('shinR')))) - 30.0 if (q := h3121_beine(z, 0.0)) else 0.0, 0.75, 0.925)
H3121_K = h3121_knie(h3121_beine(H3121_Z, 0.0))


def h3121_pose(r, w):
    """r: Halbmesser (m); w: Winkel (0 vorn, 90° rechts)."""
    import numpy as np
    ziel = np.array([-r * math.sin(w), H3121_K[1] - r * math.cos(w)])
    x = np.array([H3121_Z, 0.0])
    for _ in range(12):
        f = np.array(h3121_knie(h3121_beine(*x))) - ziel
        if abs(f).max() < 1e-5:
            break
        J = np.stack([(np.array(h3121_knie(h3121_beine(*(x + d)))) - ziel - f) / 1e-3 for d in (np.array([1e-3, 0]), np.array([0, 1e-3]))], 1)
        x = x - np.linalg.solve(J, f)
    p = h3121_beine(*x)
    for sd, sx in (('L', 1), ('R', -1)):
        H, K = np.array(joint(p, 'thigh' + sd)), np.array(joint(p, 'shin' + sd))
        t = (K - H) / np.linalg.norm(K - H)
        n = np.array([sx * 0.25, -0.85, 0.75])
        n = n - (n @ t) * t
        n /= np.linalg.norm(n)
        p = aok_arm(p, sd, K - 0.035 * t + H3121_HAND * n, t + np.array([-sx * 0.35, 0.0, 0.0]), -n, (sx * 1.0, 0.1, 0.1))
    return p


H3121_HAND = 0.075                                # Handmitte über dem Kniegelenk


def h3121_keys():
    def at(f):                                    # f: 0 bis 72, zwei Kreise mit sanftem Weg aus der Mitte und zurück
        u = min(1.0, f / 12.0, (72 - f) / 12.0)
        return 0.05 * (0.5 - 0.5 * math.cos(math.pi * u)), 4 * math.pi * f / 72.0
    keys = [(f, 'A' if f == 0 else 'R%d' % f, h3121_pose(*at(f))) for f in range(0, 72, 3)]
    keys += [(72 + f, 'M' if f == 0 else 'L%d' % f, h3121_pose(at(f)[0], -at(f)[1])) for f in range(0, 72, 3)]
    return timed(keys, 144)


_H3121, _H3121_KEYS = h3121_keys()
aok_mv('ex-knee-circles', _H3121,
       ('Stand, Füße zusammen, Knie 30° gebeugt, Oberkörper vorgebeugt, Hände auf den Knien.',
        {'R36': 'Beide Knie kreisen zusammen rechtsherum: vorn, rechts, hinten, links (Ø 10 cm), zwei Kreise.',
         'M': 'Durch die Mitte in die andere Richtung.',
         'L36': 'Zwei Kreise linksherum.'},
        'Füße am Boden, Hände auf den Knien.', 'Füße heben.'),
       seq_of(_H3121_KEYS), {'cam': [-2.3, -2.3, 0.85], 'target': [0.0, -0.10, 0.62], 'lens': 36},
       soll={'A': {'knieR': (30, 3), 'knieL': (30, 3)},
             'Weg': {'knieR': ('R18', 'R36', (0, 10, None)), 'hueftR': ('R18', 'R36', (0, 0, None))}})


# ---------- #3122 Unterarmdehnung im Knien ----------
# Vierfüßlerstand wie #3061, aber die Hände sind nach außen gedreht, die Finger zeigen zu den Knien. Das Gesäß schiebt 15 cm
# zurück; Handflächen und Knie bleiben, die Arme bleiben gestreckt.
def h3122_pose(e):
    import numpy as np
    from lib import _blen, torso
    e = round(e, 4)
    arm = sum(_blen(n + sd) for n in ('upperarm', 'forearm') for sd in 'LR') / 2 - 3e-4
    hx, hy, hz = 0.165, -0.46, 0.033

    def rumpf(v, d):
        a = [w + d for w in KBK_RUHE]
        t = dict(torso(a[0], spine=a[1], chest=a[2], head=a[5]), upperchest=a[3], neck=a[4], dx=0.0, dy=0.0, dz=0.0)
        m = [(joint(t, 'thighL')[i] + joint(t, 'thighR')[i]) / 2 for i in range(3)]
        return dict(t, dx=-m[0], dy=0.449 * math.sin(v) - m[1], dz=0.05 + 0.449 * math.cos(v) - m[2])

    def fehler(x):
        p = rumpf(*x)
        a, b = joint(p, 'upperarmL'), joint(p, 'upperarmR')
        s_ = [(a[i] + b[i]) / 2 for i in range(3)]
        return np.array([s_[1] - hy + 0.01 - 0.16 * e,
                         math.hypot(math.hypot(s_[2] - hz, (a[0] - b[0]) / 2 - hx), s_[1] - hy) - arm])
    x = np.array([0.0, 0.0])
    for _ in range(12):
        f = fehler(x)
        if abs(f).max() < 1e-6:
            break
        J = np.stack([(fehler(x + d) - f) / 1e-3 for d in (np.array([1e-3, 0]), np.array([0, 1e-3]))], 1)
        x = x - np.linalg.solve(J, f)
    p = rumpf(*x)
    for sd, sx in (('L', 1), ('R', -1)):
        H = joint(p, 'thigh' + sd)
        p['thigh' + sd] = dir_to('thigh' + sd, [sx * 0.09 - H[0], -H[1], 0.05 - H[2]])
        p['shin' + sd] = dir_to('shin' + sd, [0.0, 1.0, 0.0])
        p = mob_fuss(p, sd, [0.0, 1.0, -0.12], [0.0, 0.0, 1.0])
        p = aok_arm(p, sd, (sx * hx, hy, hz), (0.0, 1.0, -0.22), (0.0, 0.0, -1.0), (sx * 0.2, 1.0, 0.0), bis=0.0)
    return p


_H3122, _H3122_KEYS = aok_halten(h3122_pose)
aok_mv('ex-kneeling-forearm-stretch', _H3122,
       ('Vierfüßlerstand auf der Matte: Hände unter den Schultern, Finger zeigen zu den Knien, Arme gestreckt, Rücken gerade.',
        {'U18': 'Das Gesäß schiebt langsam nach hinten.',
         'O': 'Gesäß 15 cm weiter hinten, Handflächen am Boden; halten, Dehnung innen am Unterarm.',
         'D132': 'Langsam zurück in die Ausgangsposition.'},
        'Handflächen und Knie am Boden, Arme gestreckt.', 'Handflächen heben.'),
       seq_of(_H3122_KEYS), dict(KBK_CAM), ground='clamp', props=[G.matte((0.0, 0.0), 'y')],
       soll={'A': {'ellbogenR': (3, 6), 'ellbogenL': (3, 6)}, 'O': {'ellbogenR': (3, 6), 'ellbogenL': (3, 6)},
             'Weg': {'hueftR': ('A', 'O', (None, -15, None)), 'schulterR': ('A', 'O', (None, -15, None))}})


# ---------- #3123 Hüftbeugerdehnung im Knien ----------
# Halbkniestand wie #3107, der rechte Arm steht gestreckt über dem Kopf. Beim Vorschieben neigt sich der Oberkörper ab der
# Lende 10° nach links, der rechte Arm geht als Verlängerung der Flanke mit.
H3123_OBEN = ['spine', 'chest', 'upperchest', 'neck', 'head', 'clavL', 'clavR']


def h3123_pose(e):
    from ablauf_lib import turn
    e = round(e, 4)
    p = h3107_pose(e)
    for i, b in enumerate(H3123_OBEN[:3]):                           # Bogen über Lende, Brust und obere Brust, zusammen 10° am Rumpf
        p = turn(p, H3123_OBEN[i:], (5.0, 5.0, 3.0)[i] * e, 'y')
    p = turn(turn(p, ['neck', 'head'], 8.0 * e, 'y'), ['clavR'], 6.0, 'y')      # der Kopf macht dem Arm Platz
    p = LU['hands_on_hips'](p)
    a = math.radians(8.0 - 16.0 * e)
    return SR['srh_arm'](p, 'R', [-math.sin(a), 0.0, math.cos(a)], [1.0, 0.0, 0.0])


_H3123, _H3123_KEYS = mob_halten(h3123_pose)
aok_mv('ex-kneeling-hip-flexor', _H3123,
       ('Halbkniestand: rechtes Knie auf der Matte unter der Hüfte, linker Fuß flach davor (Sprunggelenk 45 cm), linkes Knie '
        '90°; Oberkörper aufrecht, rechter Arm gestreckt über dem Kopf, linke Hand an der Hüfte.',
        {'U21': 'Das Becken rollt ein und schiebt nach vorn, der Oberkörper neigt sich nach links.',
         'O': 'Hüfte 10 cm vor dem rechten Knie, Oberkörper 10° nach links; halten, Dehnung vorn rechts bis in die Flanke.',
         'D132': 'Langsam zurück in die Ausgangsposition.'},
        'Becken eingerollt, linker Fuß flach.', 'Hohlkreuz.'),
       seq_of(_H3123_KEYS), {'cam': [-2.5, -2.5, 0.80], 'target': [0.0, -0.1, 0.85], 'lens': 34, 'knoechel': (0.05, 0.03)},
       props=[G.matte((0.0, 0.0), 'y')],
       soll={'A': {'knieL': (90, 4), 'becken': (None, 0, 50), 'ellbogenR': (0, 3)}, 'O': {'knieL': (105, 4), 'ellbogenR': (0, 3)},
             'Weg': {'hueftR': ('A', 'O', (0, 10, -1)), 'knieR': ('A', 'O', (0, 0, 0))}})


# ---------- #3124 Latissimus auf der Faszienrolle ----------
# Dieselbe Seitlage und derselbe Weg wie #3052, mit der 33 cm langen Rolle aus dem Geräteblatt.
def h3124_pose(e):
    e = round(e, 4)
    return blr_rolle(blr_pose(e), -0.20 - 0.20 * e, 0.02, -0.20 * e / BLR_R, breit=0.165)


_H3124, _H3124_KEYS = _updown(h3124_pose, 48, 0, 48)
aok_mv('ex-latissimus-dorsi-smr', _H3124,
       ('Rechte Seitlage, Faszienrolle quer unter der rechten Achsel, Becken knapp über dem Boden; rechter Arm gestreckt '
        'über dem Kopf, linke Hand stützt vor der Brust; Knie gebeugt, linker Fuß vor dem rechten am Boden.',
        {'U30': 'Die Beine strecken sich und schieben den Körper zum Kopf, die Rolle wandert am Latissimus hinab.',
         'O': 'Rolle an der Rückenmitte, 20 cm unter der Achsel.',
         'D77': 'Zurück, bis die Rolle wieder unter der Achsel liegt.'},
        'Rumpf fest, Füße und linke Hand am Platz.', 'Rollen über Gelenke oder Knochen.'),
       seq_of(_H3124_KEYS),
       {'cam': [-0.2, -3.0, 0.60], 'target': [0.0, 0.0, 0.28], 'lens': 34, 'knoechel': (0.045, 0.03)},
       props=[G.matte((-0.1, -0.05), 'x')] + blr_props(), soll={'Weg': {'hueftR': ('A', 'O', (None, 0, None))}})


# ---------- #3125 Beinbeugerdehnung mit erhöhtem Bein ----------
# Stand auf dem linken Bein vor der quer stehenden Bank (44 cm), die rechte Ferse liegt mittig auf dem Polster, beide Beine
# gestreckt. Der Rumpf neigt sich gerade aus den Hüftgelenken 30° vor, die Hände bleiben an den Hüften.
H3125_FERSE = 0.44 + 0.082                       # Sprunggelenk über dem Polster, Zehen hoch


def h3125_pose(e):
    e = round(e, 4)
    p = CX['body']((0.0, 0.0, 0.930), 30.0 * e, head=24.0 * e)
    H = joint(p, 'thighL')
    lang = CX['_blen']('thighL') + CX['_blen']('shinL') - 0.0003
    fy = math.sqrt(lang ** 2 - (H[2] - 0.088) ** 2 - 0.02 ** 2)
    p = aok_bein(p, 'L', (H[0] + 0.02, H[1] + fy, 0.088), (0.0, -1.0, 0.0))
    p = mob_fuss(p, 'L', [0.06, -1.0, -0.15], [0.0, 0.0, -1.0])
    H = joint(p, 'thighR')
    y = math.sqrt(lang ** 2 - (H[2] - H3125_FERSE) ** 2)
    p = aok_bein(p, 'R', (H[0], H[1] - y, H3125_FERSE), (0.0, -0.4, 1.0))
    p = mob_fuss(p, 'R', [-0.06, -0.30, 1.0], [0.0, -1.0, -0.30])
    return LU['hands_on_hips'](p)


_H3125, _H3125_KEYS = mob_halten(h3125_pose)
aok_mv('ex-leg-up-hamstring-stretch', _H3125,
       ('Stand auf dem linken Bein, rechte Ferse mittig auf der Flachbank, beide Beine gestreckt, Zehen hoch; Rumpf aufrecht, '
        'Hände an den Hüften.',
        {'U21': 'Der Oberkörper neigt sich mit geradem Rücken aus der Hüfte vor.',
         'O': 'Rumpf 30° vor; halten, Dehnung hinten im rechten Oberschenkel.',
         'D132': 'Langsam zurück in die Ausgangsposition.'},
        'Standbein gestreckt, rechte Ferse auf der Bank.', 'Rundrücken.'),
       seq_of(_H3125_KEYS), {'cam': [-3.4, -0.3, 1.00], 'target': [0.0, -0.3, 0.85], 'lens': 34},
       props=G.flachbank(0.25, joint(h3125_pose(0.0), 'footR')[1], laengs='x'),
       soll={'A': {'knieR': (0, 4), 'knieL': (0, 4), 'rumpf': (0, 4)},
             'O': {'knieR': (0, 4), 'knieL': (0, 4), 'rumpf': (30, 4)}, 'Weg': {'hueftR': ('A', 'O', (0, 0, 0))}})


# ---------- #3126 Dehnung des Schulterblatthebers ----------
# Aufrechter Sitz, die rechte Hand hält die Sitzkante und hält die Schulter unten. Der Kopf dreht 45° nach links und neigt sich in
# Blickrichtung 30° nach unten; die linke Hand liegt am Hinterkopf, geht mit und zieht die letzten 10°.
H3126_HAND = (0.030, 0.150, 1.635)               # Griffmitte links am Hinterkopf in der Ruhepose


def h3126_pose(e):
    import numpy as np
    from ablauf_lib import carried, turn, turn_about
    from lib import _matrix
    e = round(e, 4)
    p = CX['seated_upright'](0.45, 0.12, 4.0)
    p = turn(turn(p, ['neck', 'head'], 15.0 * e, 'z'), ['head'], 30.0 * e, 'z')
    w = math.radians(45.0)
    quer = [math.cos(w), math.sin(w), 0.0]
    p = turn_about(turn_about(p, ['neck', 'head'], quer, 12.0 * e), ['head'], quer, 18.0 * e)
    m = np.array(_matrix('head', p['head']))
    p = aok_arm(p, 'L', carried(p, 'head', list(H3126_HAND)), m @ np.array([-1.0, 0.10, 0.45]), m @ np.array([-0.1, -1.0, 0.0]),
                (1.0, -0.55, 0.05 - 0.4 * e))
    return aok_arm(p, 'R', (-0.232, 0.045, 0.432), (0.20, -0.25, -1.0), (1.0, 0.0, 0.10), (-0.6, 1.0, 0.0))


_H3126, _H3126_KEYS = mob_halten(h3126_pose)
aok_mv('ex-levator-scapulae-stretch', _H3126,
       ('Aufrechter Sitz auf dem Stuhl, Füße flach, Blick geradeaus; rechte Hand hält seitlich die Sitzfläche, linke Hand liegt '
        'locker am Hinterkopf, Ellbogen seitlich.',
        {'U21': 'Der Kopf dreht nach links, das Kinn sinkt zur Brust.',
         'O': 'Kopf 45° nach links gedreht und 30° geneigt, die linke Hand zieht sanft; halten, Dehnung hinten rechts am Nacken.',
         'D132': 'Langsam zurück in die Ausgangsposition.'},
        'Rechte Schulter unten, rechte Hand an der Sitzfläche, Rumpf aufrecht.', 'Schulter zieht hoch.'),
       seq_of(_H3126_KEYS), {'cam': [-2.0, -2.0, 1.20], 'target': [0.0, -0.10, 0.75], 'lens': 40},
       props=G.stuhl_vorn((0.0, 0.17)),
       soll={'A': {'knieL': (90, 4), 'rumpf': (4, 4)}, 'O': {'rumpf': (4, 4), 'schultern_quer': (0, 2)}})


# ---------- #3127 Kamelhaltung ----------
# Kniestand mit aufgestellten Zehen. Die Hüfte schiebt 10 cm vor, der Oberkörper legt sich Wirbel für Wirbel zurück (Anteil k gelöst),
# bis die gestreckten Arme mit den Händen auf den Fersen stehen; der Blick geht zur Decke.
H3127_BIEGE = (14.0, 36.0, 62.0, 72.0, 82.0, 92.0)            # Becken, Lende, Brust, obere Brust, Hals, Kopf bei k = 1
H3127_ZEHEN = 58.0                               # Ferse gegen die flache Sohle angehoben


def h3127_koerper(e, k):
    from lib import torso
    a = [-x * k for x in H3127_BIEGE]
    t = dict(torso(a[0], spine=a[1], chest=a[2], head=a[5]), upperchest=a[3], neck=a[4], dx=0.0, dy=0.0, dz=0.0)
    m = [(joint(t, 'thighL')[i] + joint(t, 'thighR')[i]) / 2 for i in range(3)]
    hy = -0.10 * e
    p = dict(t, dx=-m[0], dy=hy - m[1], dz=0.05 + math.sqrt(0.449 ** 2 - hy * hy) - m[2])
    w = math.radians(H3127_ZEHEN)
    f = CX['_blen']('footR') * math.cos(math.radians(8.5)) + 0.055
    z = f * math.sin(w) + 0.088 * math.cos(w)
    for sd, sx in (('L', 1), ('R', -1)):
        H = joint(p, 'thigh' + sd)
        p['thigh' + sd] = dir_to('thigh' + sd, [sx * 0.10 - H[0], -H[1], 0.05 - H[2]])
        K = joint(p, 'shin' + sd)
        ls = CX['_blen']('shin' + sd)
        p['shin' + sd] = dir_to('shin' + sd, [0.0, math.sqrt(ls ** 2 - (z - K[2]) ** 2), z - K[2]])
        p = mob_fuss(p, sd, [0.0, -math.cos(w), -math.sin(w)], [0.0, math.sin(w), -math.cos(w)])
    return p


def h3127_ferse(p, sd):
    """Griffmitte der Hand auf der Ferse: über und hinter dem Sprunggelenk."""
    F = joint(p, 'foot' + sd)
    return [F[0], F[1] + 0.040, F[2] + 0.030]


H3127_FINGER = (0.0, 0.75, -0.66)                # Richtung der Finger auf der Ferse (Länge 1)


def h3127_rest(k):
    """Fehlende Armlänge bis zum Handgelenk bei der Hand auf der Ferse; positiv = zu weit weg."""
    p = h3127_koerper(1.0, k)
    return max(math.dist(joint(p, 'upperarm' + sd), [z - 0.45 * CX['_blen']('hand' + sd) * h
                                                     for z, h in zip(h3127_ferse(p, sd), H3127_FINGER)])
               - CX['_blen']('upperarm' + sd) - CX['_blen']('forearm' + sd) for sd in 'LR')


H3127_K = next(k / 1000 for k in range(600, 1601, 2) if h3127_rest(k / 1000) < -0.0004)


def h3127_pose(e):
    import numpy as np
    from ablauf_lib import carried
    from lib import _matrix
    e = round(e, 4)
    p = h3127_koerper(e, H3127_K * e)
    m = np.array(_matrix('root', p.get('root', 0.0)))
    w = max(0.0, min(1.0, (e - 0.10) / 0.90))
    for sd, sx in (('L', 1), ('R', -1)):
        a = np.array(carried(p, 'root', [sx * 0.075, 0.115, 1.02]))
        b = np.array(h3127_ferse(p, sd))
        bogen = np.array([sx * 0.10, 0.10, 0.0]) * 4 * w * (1 - w) * 0.6
        finger = (1 - w) * (m @ np.array([-sx * 0.25, 0.0, -1.0])) + w * np.array(H3127_FINGER)
        flaeche = (1 - w) * (m @ np.array([0.0, -1.0, 0.0])) + w * np.array([0.0, -0.45, -0.85])
        p = aok_arm(p, sd, a + (b - a) * w + bogen, finger, flaeche, (sx * 0.7, 1.0, 0.1))
    return p


_H3127, _H3127_KEYS = mob_halten(h3127_pose)
aok_mv('ex-looking-at-ceiling', _H3127,
       ('Kniestand auf der Matte, Knie hüftbreit, Zehen aufgestellt, Rumpf aufrecht; Hände am unteren Rücken, Finger nach unten.',
        {'U21': 'Die Hüfte schiebt vor, der Oberkörper legt sich Wirbel für Wirbel zurück, die Hände gehen zu den Fersen.',
         'O': 'Hüfte 10 cm vor den Knien, Hände auf den Fersen, Brust hoch, Blick zur Decke; halten.',
         'D132': 'Langsam zurück in den Kniestand.'},
        'Knie und Zehen am Platz.', 'Hüfte sinkt nach hinten.'),
       seq_of(_H3127_KEYS), {'cam': [-3.2, 0.0, 0.80], 'target': [0.0, 0.10, 0.65], 'lens': 34, 'knoechel': (0.05, 0.02)},
       props=[G.matte((0.0, 0.15), 'y')],
       soll={'A': {'rumpf': (0, 4)}, 'O': {'ellbogenR': (10, 10)},
             'Weg': {'hueftR': ('A', 'O', (0, 10, None)), 'knieR': ('A', 'O', (0, 0, 0))}})


# ---------- #3128 Rückenstrecken in Bauchlage ----------
# Bauchlage wie #3072, die Hände bleiben neben den Schultern stehen. Kopf und Hals gehen etwas voraus, dann rollt die Brust auf, bis das
# Brustbein 35 cm hoch ist (Anteil gelöst); das Becken bleibt liegen.
def h3128_brust(e):
    from ablauf_lib import carried
    return carried(cob_pose(e), 'chest', [0.0, -0.095, 1.30])[2]


H3128_E = _bis(lambda e: h3128_brust(e) - 0.35, 0.4, 1.0)


def h3128_pose(e):
    from ablauf_lib import turn
    return turn(cob_pose(H3128_E * e), ['neck', 'head'], -12.0 * math.sin(math.pi * e), 'x')


_H3128, _H3128_KEYS = _updown(h3128_pose, 36, 24, 36)
aok_mv('ex-lower-back-curl', _H3128,
       ('Bauchlage auf der Matte, Beine lang, Fußrücken am Boden; Hände flach neben den Schultern, Ellbogen am Körper.',
        {'U21': 'Erst hebt sich der Kopf, dann rollt die Brust Wirbel für Wirbel auf.',
         'O': 'Brustbein 35 cm hoch; 1 s halten.',
         'D81': 'Wirbel für Wirbel ablegen, der Kopf zuletzt.'},
        'Becken und Beine am Boden, Hände am Platz.', 'Ruck.'),
       seq_of(_H3128_KEYS), {'cam': [-3.3, 0.0, 0.40], 'target': [0.0, 0.0, 0.30], 'lens': 32}, ground='floor',
       props=[G.matte((0.0, 0.32), 'y')], soll={'Weg': {'hueftR': ('A', 'O', (0, 0, 0))}})


# ---------- #3129 Faszienrolle unterer Rücken ----------
# Rückenlage auf der Rolle (Ø 14 cm, 33 cm lang), Oberkörper 10° angehoben, Hände gekreuzt auf der Brust, Füße fest. Die Beine
# schieben den Körper 24 cm zum Kopf; die Rolle rollt halb so weit mit und wandert so 12 cm von den untersten Rippen zum Becken.
H3129_RUECKEN, H3129_FUSS = ((0.108, 1.155), (0.108, 1.035)), 0.46


def h3129_pose(e):
    import numpy as np
    from ablauf_lib import carried, turn
    from lib import _matrix, tilt
    e = round(e, 4)
    stelle = [0.0] + [a + (b - a) * e for a, b in zip(*H3129_RUECKEN)]
    p = dict(tilt(CX['body']((0.0, 0.0, 0.9), 0.0, head=0.0), gx=-80.0), dx=0.0, dy=0.0, dz=0.0)
    p['dy'] = 0.24 * e - joint(p, 'thighR')[1]
    p['dz'] = 2 * CSM_R - carried(p, 'root', stelle)[2]
    ry = carried(p, 'root', stelle)[1]
    p = turn(turn(p, ['neck', 'head'], 8.0, 'x'), ['head'], 8.0, 'x')
    for sd, sx in (('L', 1), ('R', -1)):
        p = aok_bein(p, sd, (sx * 0.11, -H3129_FUSS, 0.088), (0.0, -0.3, 1.0))
        p['foot' + sd] = dir_to('foot' + sd, [0.0, -0.989, -0.148])
    m = np.array(_matrix('chest', p['chest']))
    for sd, sx, z, y in (('L', 1, 1.265, -0.135), ('R', -1, 1.335, -0.150)):
        p = aok_arm(p, sd, carried(p, 'chest', [-sx * 0.045, y, z]), m @ np.array([-sx * 1.0, -0.05, 0.28]),
                    m @ np.array([0.0, 1.0, 0.0]), m @ np.array([sx * 1.0, -0.2, -0.7]))
    pts = {'RO': (0.0, ry, CSM_R)}
    for k in range(6):
        a = 0.12 * e / CSM_R + k * math.pi / 3
        pts['R%d' % k] = (0.0, ry + CSM_R * math.sin(a), CSM_R + CSM_R * math.cos(a))
    return dict(p, **{n + c: round(float(v[i]), 4) for n, v in pts.items() for i, c in enumerate('xyz')})


_H3129, _H3129_KEYS = _updown(h3129_pose, 48, 0, 48)
aok_mv('ex-lower-back-smr', _H3129,
       ('Rückenlage, Faszienrolle quer unter den untersten Rippen, Oberkörper leicht angehoben; Hände gekreuzt auf der '
        'Brust, Knie gebeugt, Füße flach.',
        {'O': 'Die Beine schieben den Körper sanft zum Kopf, die Rolle wandert bis zum Becken.',
         'D77': 'Zurück, bis die Rolle wieder unter den untersten Rippen liegt.'},
        'Bauch fest, Becken leicht eingerollt, Füße am Platz.', 'Rollen über Gelenke oder Knochen.'),
       seq_of(_H3129_KEYS), {'cam': [-3.1, -0.9, 0.60], 'target': [0.0, 0.10, 0.28], 'lens': 38},
       props=[G.matte((0.0, 0.10), laengs='y')] + csm_rolle(), ground='clamp',
       soll={'Weg': {'hueftR': ('A', 'O', (0, -24, None))}})


# ---------- #3130 Ausfallschritt-Dehnung mit Drehung ----------
# Schritt links 90 cm nach vorn, Hüfte 92 → 51 cm, beide Knie 90°; dann dreht der Oberkörper 45° nach links, Hände vor der Brust
# aneinander. Der rechte Fuß rollt um den Ballen, der Ballen bleibt am Platz.
H3130_OBEN, H3130_X = 0.930, 0.125


def h3130_ballen(w):
    """Sprunggelenk (y, z) des rechten Fußes, w Grad Neigung des Fußes: Der Ballen bleibt am Platz."""
    f = CX['_blen']('footR') * 0.80
    a, b = math.radians(8.5), math.radians(w)
    return f * (math.cos(b) - math.cos(a)) * -1.0, 0.088 + f * (math.sin(b) - math.sin(a))


def h3130_pose(s_, t, dreh):
    """s_ = Schritt, t = Tiefe (beide 0–1), dreh = Drehung in Grad."""
    import numpy as np
    from ablauf_lib import carried, turn
    from lib import _matrix
    w = 8.5 + 56.5 * max(0.55 * s_, t)
    hz = H3130_OBEN + (H3130_TIEF - H3130_OBEN) * t
    p = CX['body']((0.0, -0.47 * s_, hz), 0.0, head=0.0)
    p = aok_bein(p, 'L', [H3130_X, -0.90 * s_, 0.088 + 0.07 * math.sin(math.pi * s_)], (0.0, -1.0, 0.0))
    p['footL'] = dir_to('footL', [0.0, -0.989, -0.148])
    y, z = h3130_ballen(w)
    p = aok_bein(p, 'R', [-H3130_X, y, z], (0.0, -1.0, 0.0))
    p['footR'] = dir_to('footR', [0.0, -math.cos(math.radians(w)), -math.sin(math.radians(w))])
    for n, k in (('spine', 0.3), ('chest', 0.65), ('upperchest', 1.0), ('neck', 1.0), ('head', 1.0), ('clavL', 1.0), ('clavR', 1.0)):
        p = turn(p, [n], dreh * k, 'z')
    m = np.array(_matrix('upperchest', p['upperchest']))
    for sd, sx in (('L', 1), ('R', -1)):
        p = aok_arm(p, sd, carried(p, 'upperchest', [sx * 0.019, -0.26, 1.33]), m @ np.array([0.0, -0.45, 1.0]),
                    m @ np.array([-sx * 1.0, 0.0, 0.0]), m @ np.array([sx * 1.0, -0.1, -0.45]))
    return p


H3130_TIEF = 0.51


def h3130_keys():
    def sm(x):
        x = min(1.0, max(0.0, x))
        return x * x * (3 - 2 * x)

    def bei(f):
        if f <= 72:
            return h3130_pose(sm(f / 22), sm((f - 5) / 24), 45.0 * sm((f - 29) / 33))
        r = f - 86
        return h3130_pose(1 - sm((r - 34) / 23), 1 - sm((r - 26) / 26), 45.0 * (1 - sm(r / 26)))
    b = list(range(0, 29, 4)) + [29] + list(range(35, 60, 6)) + [62, 86] + list(range(92, 141, 4))
    namen = {0: 'A', 29: 'S', 62: 'O', 86: 'O2'}
    keys = [(f, namen.get(f, ('U%d' if f < 62 else 'D%d') % f), bei(f)) for f in b]
    return timed(keys, 144)


_H3130, _H3130_KEYS = h3130_keys()
aok_mv('ex-lunge-with-twist-stretch', _H3130,
       ('Stand hüftbreit, Knie locker, Rumpf aufrecht; Hände vor der Brust gefaltet.',
        {'S': 'Linker Fuß 90 cm nach vorn, beide Knie 90°, rechtes Knie 5 cm über dem Boden.',
         'O': 'Der Oberkörper dreht 45° nach links zum vorderen Bein.',
         'O2': 'Eine Sekunde halten.',
         'D112': 'Zurückdrehen, dann aufstehen.'},
        'Knie über dem Fuß, Becken gerade.', 'Knie fällt nach innen; Becken dreht mit.'),
       seq_of(_H3130_KEYS), {'cam': [-1.9, -3.4, 1.00], 'target': [0.0, -0.30, 0.80], 'lens': 32},
       soll={'S': {'knieL': (90, 5), 'knieR': (90, 6), 'rumpf': (0, 3)}, 'O': {'knieL': (90, 5), 'knieR': (90, 6)},
             'Weg': {'knoechelL': ('A', 'O', (0, 90, 0))}})


# ---------- #3131 Leistendehnung liegend mit gebeugtem Bein ----------
# Rückenlage. Der rechte Fuß gleitet über die Matte neben das linke Knie (rechtes Knie 45 cm hoch), dann sinkt das Knie nach außen
# auf 15 cm; die Fußsohle liegt innen am linken Knie, die rechte Hand drückt innen auf den Oberschenkel.
def h3131_pose(e):
    import numpy as np
    e = round(e, 4)
    p = KF['supine'](0.0)
    H = np.array(joint(p, 'thighL'))
    v = np.array([0.03, 0.0, 0.085 - H[2]])
    v[1] = -math.sqrt(CBS_BEIN_L ** 2 - v[0] ** 2 - v[2] ** 2)
    p = aok_bein(p, 'L', H + v, (0.0, 0.0, 1.0))
    p = mob_fuss(p, 'L', [0.10, -0.35, 0.90], [0.0, -1.0, -0.3])
    KL = np.array(joint(p, 'shinL'))
    H = np.array(joint(p, 'thighR'))
    g = min(1.0, e / 0.6)                                         # Fuß heranziehen
    g = g * g * (3 - 2 * g)
    k = min(1.0, max(0.0, (e - 0.38) / 0.62))                     # Knie nach außen sinken
    k = k * k * (3 - 2 * k)
    an = np.array([H[0] - 0.03, H[1] - math.sqrt(WDW_BEIN ** 2 - 0.0009 - (H[2] - 0.085) ** 2), 0.085])
    zu = np.array([KL[0] - 0.135 + 0.03 * k, KL[1] + 0.03, 0.088 - 0.018 * k])
    F = (1 - g) * an + g * zu

    def bein(phi):
        return aok_bein(p, 'R', F, (-math.cos(math.radians(phi)), 0.0, math.sin(math.radians(phi))))
    if k:
        phi1 = _bis(lambda f: joint(bein(f), 'shinR')[2] - 0.15, 0.0, 85.0)
        q = bein(90.0 + (phi1 - 90.0) * k)
    else:
        q = bein(90.0)
    w = min(1.0, g / 0.5)
    zeh = (1 - w) * np.array([-0.10, -0.35, 0.90]) + w * np.array([0.05, -1.0, -0.15 + 0.15 * k])
    soh = (1 - w) * np.array([0.0, -1.0, -0.3]) + w * np.array([math.sin(math.radians(80 * k)), 0.0, -math.cos(math.radians(80 * k))])
    p = mob_fuss(q, 'R', zeh, soh)
    H, K = np.array(joint(p, 'thighR')), np.array(joint(p, 'shinR'))
    t = (K - H) / np.linalg.norm(K - H)
    innen = np.array([math.sin(math.radians(70 * (1 - k))), 0.0, math.cos(math.radians(70 * (1 - k)))])
    innen -= (innen @ t) * t
    innen /= np.linalg.norm(innen)
    S = np.array(joint(p, 'upperarmR'))
    lage = np.array([S[0] - 0.10, S[1] - 0.56, 0.05])
    druck = H + H3131_AUF * (K - H) + 0.093 * innen
    b = max(0.0, min(1.0, (e - 0.30) / 0.70))
    b = b * b * (3 - 2 * b)
    ziel = (1 - b) * lage + b * druck + np.array([0.0, 0.0, 0.10 * math.sin(math.pi * b)])
    p = aok_arm(p, 'R', ziel, (1 - b) * np.array([-0.12, -1.0, -0.05]) + b * t,
                (1 - b) * np.array([0.0, 0.0, -1.0]) - b * innen, (-1.0, 0.3, 0.35))
    S = joint(p, 'upperarmL')
    return aok_arm(p, 'L', [S[0] + 0.10, S[1] - 0.56, 0.05], (0.12, -1.0, -0.05), (0.0, 0.0, -1.0), (1.0, 0.1, 0.0))


H3131_AUF = 0.52
_H3131, _H3131_KEYS = aok_halten(h3131_pose)
aok_mv('ex-lying-bent-leg-groin', _H3131,
       ('Rückenlage auf der Matte, Beine gestreckt, Arme neben dem Körper.',
        {'U18': 'Der rechte Fuß gleitet neben das linke Knie, das rechte Knie steht 45 cm hoch.',
         'O': 'Das rechte Knie sinkt nach außen auf 15 cm, die rechte Hand drückt sanft; halten, Dehnung innen rechts.',
         'D132': 'Knie wieder hoch, Bein langsam ausstrecken.'},
        'Becken gerade.', 'Becken dreht.'),
       seq_of(_H3131_KEYS), {'cam': [-0.12, -1.35, 2.90], 'target': [-0.08, -0.47, 0.10], 'lens': 32, 'knoechel': (0.05, 0.03)},
       props=[G.matte((0.0, -0.45), 'y')], soll={'A': {'knieR': (0, 5), 'knieL': (0, 4)}, 'O': {'knieL': (0, 4)}, 'Weg': {'knieR': ('A', 'O', (None, None, 6))}})


# ---------- #3132 Überkreuz-Dehnung liegend ----------
# Rückenlage, Arme in T. Das rechte Bein hebt gestreckt bis fast senkrecht und sinkt nach links über den Körper, bis der Fuß neben
# der Hüfte auf der Matte liegt; das Becken rollt 60° mit, die Schultern bleiben liegen.
def h3132_rumpf(e):
    from ablauf_lib import turn, turn_about
    p = KF['supine'](0.0)
    sz = joint(p, 'upperarmR')[2]
    b0 = [(joint(p, 'thighL')[i] + joint(p, 'thighR')[i]) / 2 for i in range(3)]
    r = DNS_ROLL * e
    for n, k in (('root', 1.0), ('spine', 0.66), ('chest', 0.33), ('upperchest', 0.08)):
        p = turn_about(p, [n], [0.0, 1.0, 0.0], r * k)
    b1 = [(joint(p, 'thighL')[i] + joint(p, 'thighR')[i]) / 2 for i in range(3)]
    z = b0[2] + 0.055 * math.sin(math.radians(r))
    p['dy'] += b0[1] - b1[1]

    def neig(a):
        q = turn(p, ['root', 'spine', 'chest', 'upperchest'], a, 'x')
        return dict(q, dz=q['dz'] + z - (joint(q, 'thighL')[2] + joint(q, 'thighR')[2]) / 2)

    def hoch(a):
        q = neig(a)
        return (joint(q, 'upperarmL')[2] + joint(q, 'upperarmR')[2]) / 2 - sz
    return neig(_bis(hoch, -25.0, 25.0))


def h3132_pose(e):
    import numpy as np
    e = round(e, 4)
    k = min(1.0, max(0.0, (e - 0.30) / 0.70))                    # Bein über den Körper
    k = k * k * (3 - 2 * k)
    hub = min(1.0, e / 0.62)
    hub = hub * hub * (3 - 2 * hub)
    p = h3132_rumpf(k)
    H = np.array(joint(p, 'thighL'))
    v = np.array([0.03 + 0.02 * k, 0.0, 0.085 - H[2]])
    v[1] = -math.sqrt(CBS_BEIN_L ** 2 - v[0] ** 2 - v[2] ** 2)
    p = aok_bein(p, 'L', H + v, (0.7 * k, 0.0, 1.0))
    p = mob_fuss(p, 'L', [0.10 + 0.55 * k, -0.35, 0.90 - 0.3 * k], [0.0, -1.0, -0.3])
    H = np.array(joint(p, 'thighR'))
    L = WDW_BEIN
    a0 = math.asin((0.085 - H[2]) / L)
    vor = a0 + (math.radians(H3132_VOR) - a0) * hub              # Winkel über der Waagrechten in der Körperlängsebene
    ende = math.pi / 2 + math.asin((H[2] - 0.075) / (L * math.sin(math.radians(H3132_VOR))))
    q = ende * k                                                 # Schwenk nach links um die Längsachse
    d = np.array([math.sin(vor) * math.sin(q) - 0.03 * (1 - hub), -math.cos(vor), math.sin(vor) * math.cos(q)])
    d /= np.linalg.norm(d)
    n = np.array([math.cos(vor) * math.sin(q), math.sin(vor), math.cos(vor) * math.cos(q)])       # Streckseite des Beins
    p = aok_bein(p, 'R', H + L * d, n)
    p = mob_fuss(p, 'R', n + 0.35 * d, d - 0.3 * n)
    for sd, sx in (('L', 1), ('R', -1)):
        S = np.array(joint(p, 'upperarm' + sd))
        p = aok_arm(p, sd, [S[0] + sx * 0.575, S[1], 0.035], (sx * 1.0, 0.0, -0.02), (0, 0, 1.0), (sx * 0.2, 0.5, -0.1))
    return p


H3132_VOR = 80.0
_H3132, _H3132_KEYS = aok_halten(h3132_pose)
aok_mv('ex-lying-crossover', _H3132,
       ('Rückenlage auf der Matte, Arme in T, Beine gestreckt.',
        {'U18': 'Das rechte Bein hebt sich gestreckt und schwenkt über den Körper nach links, das Becken dreht mit.',
         'O': 'Rechter Fuß liegt links neben der Hüfte auf dem Boden, beide Schultern liegen; halten.',
         'D132': 'Langsam zurück in die Ausgangsposition.'},
        'Schultern.', 'Schulter hebt.'),
       seq_of(_H3132_KEYS), {'cam': [0.10, -1.35, 2.95], 'target': [0.10, -0.45, 0.10], 'lens': 32, 'knoechel': (0.05, 0.03)},
       props=[G.matte((0.0, -0.45), 'y')], soll={'A': {'knieR': (0, 4), 'knieL': (0, 4)}, 'O': {'knieR': (0, 4), 'knieL': (0, 4)}})


# ---------- Nackenwiderstand auf der Bank mit 2,5-kg-Scheibe (Ø 17 cm): #3133 Bauchlage, #3134 Rückenlage ----------
H3133_R = 0.085


def h3133_scheibe(n):
    """Scheibe auf einem Handtuch am Helm; n = Richtung vom Helm weg in der Ruhepose. Liefert (Punkt bei Abstand d, Requisiten)."""
    def pkt(d):
        return [0.0, 0.014 + (0.165 + d) * n[1], 1.645 + (0.165 + d) * n[2]]

    def rohr(a, b, r, farbe, metall=0.0):
        return G.rohr(on('head', pkt(a)), on('head', pkt(b)), r, farbe, metall)
    return pkt, [dict(rohr(-0.012, 0.006, 0.07, '#C9CED8')), rohr(0.006, 0.026, H3133_R, '#A3272F', 0.1),
                 rohr(0.0055, 0.0275, 0.045, '#3A3F4A', 0.3), rohr(0.005, 0.0285, 0.026, '#8C93A0', 0.8)]


def h3133_haende(p, n, pole):
    """Beide Hände außen am Rand der Scheibe, Finger zum Scheitel."""
    import numpy as np
    from ablauf_lib import carried
    from lib import _matrix
    m, pkt, n = np.array(_matrix('head', p['head'])), h3133_scheibe(n)[0], np.array(n, float)
    t = np.array([0.0, -n[2], n[1]]) if n[1] > 0 else np.array([0.0, n[2], -n[1]])       # am Helm entlang zum Scheitel
    for sd, sx in (('L', 1), ('R', -1)):
        c = np.array(pkt(0.030)) + np.array([sx * (H3133_R + 0.004), 0.0, 0.0])
        p = aok_arm(p, sd, carried(p, 'head', list(c)), m @ (t + np.array([-sx * 0.35, 0.0, 0.0])),
                    m @ (-0.75 * n + np.array([-sx * 0.65, 0.0, 0.0])), pole(sx))
        p['faust' + sd] = 0.35
    return p


# ---------- #3133 Nackenwiderstand in Bauchlage ----------
# Bauchlage auf der Flachbank, Schultergelenke knapp vor dem Bankende, Kopf frei. Der Kopf hebt sich vom Kinn an der Brust (40°
# gebeugt) bis 15° über die Rückenlinie; die Hände halten die Scheibe am Hinterkopf und gehen mit.
H3133_N, H3133_WEG = (0.0, 0.94, 0.342), (40.0, -15.0)


def h3133_pose(e):
    from ablauf_lib import turn
    e = round(e, 4)
    p = HP['lcr_body']()
    p = dict(p, dz=p['dz'] + 0.44 - HP['LCR_TOP'])
    w = H3133_WEG[0] + (H3133_WEG[1] - H3133_WEG[0]) * e
    p = turn(turn(p, ['neck'], 0.45 * w, 'x'), ['head'], w, 'x')
    return h3133_haende(p, H3133_N, lambda sx: (sx * 1.0, 0.1, 0.10))


_H3133, _H3133_KEYS = _updown(h3133_pose, 29, 0, 43)
aok_mv('ex-lying-face-down-plate-neck-resistance', _H3133,
       ('Bauchlage auf der Flachbank, Schultern am Bankende, Kopf hängt frei, Kinn zur Brust; beide Hände halten eine '
        '2,5-kg-Scheibe auf einem Handtuch am Hinterkopf.',
        {'O': 'Der Kopf hebt sich langsam bis 15° über die Rückenlinie.',
         'D51': 'Langsam senken, bis das Kinn wieder zur Brust zeigt.'},
        'Rumpf, Schultern.', 'Ruck; schwere Last.'),
       seq_of(_H3133_KEYS), {'cam': [-1.8, -2.4, 1.50], 'target': [0.0, -0.25, 0.52], 'lens': 40},
       props=G.flachbank(0.0, HP['LCR_BENCH_Y'], oben=0.44) + h3133_scheibe(H3133_N)[1],
       soll={'A': {'knieR': (5, 3)}, 'O': {'knieR': (5, 3)}})


# ---------- #3134 Nackenwiderstand in Rückenlage ----------
# Rückenlage auf der Flachbank, Schultergelenke am Bankende, Kopf frei. Der Kopf geht von 15° unter der Rückenlinie bis das Kinn
# zur Brust zeigt (45°); die Hände halten die Scheibe auf der Stirn und gehen mit.
H3134_N, H3134_WEG = (0.0, -0.80, 0.60), (15.0, -45.0)


def h3134_pose(e):
    from ablauf_lib import turn
    e = round(e, 4)
    p = HPR['bp_body']()
    w = H3134_WEG[0] + (H3134_WEG[1] - H3134_WEG[0]) * e
    p = turn(turn(p, ['neck'], H3134_SINN * 0.45 * w, 'x'), ['head'], H3134_SINN * w, 'x')
    return h3133_haende(p, H3134_N, lambda sx: (sx * 1.0, -0.2, 0.35))


H3134_SINN = -1.0
_H3134, _H3134_KEYS = _updown(h3134_pose, 29, 0, 43)
aok_mv('ex-lying-face-up-plate-neck-resistance', _H3134,
       ('Rückenlage auf der Flachbank, Schultern am Bankende, Kopf frei und 15° unter der Rückenlinie, Füße flach; beide '
        'Hände halten eine 2,5-kg-Scheibe auf einem Handtuch auf der Stirn.',
        {'O': 'Der Kopf hebt sich langsam, das Kinn geht zur Brust.',
         'D51': 'Langsam senken bis 15° unter die Rückenlinie.'},
        'Rumpf, Schultern.', 'Ruck; schwere Last.'),
       seq_of(_H3134_KEYS), {'cam': [-1.6, 2.2, 1.50], 'target': [0.0, 0.10, 0.52], 'lens': 40},
       props=G.flachbank(0.0, round(HPR['bp_shoulders'](HPR['bp_body']())[1] + 0.02 - 0.61, 4), oben=HPR['BP_BENCH'])
       + h3133_scheibe(H3134_N)[1],
       soll={'A': {'knieR': (90, 4)}, 'O': {'knieR': (90, 4)}})


# ---------- #3135 Vierer-Dehnung liegend ----------
# Dieselbe Bewegung wie #3041: rechtes Sprunggelenk auf dem linken Knie, die Hände ziehen den linken Oberschenkel heran.
aok_mv('ex-lying-figure-four-stretch', _AOK,
       ('Rückenlage auf der Matte, linkes Knie 90°, Fuß flach; das rechte Sprunggelenk liegt auf dem linken Knie, das '
        'rechte Knie zeigt nach außen; Hände seitlich am linken Oberschenkel.',
        {'U18': 'Linker Fuß hebt sich, die Hände greifen hinter den linken Oberschenkel.',
         'O': 'Linkes Knie 38 cm näher an der Brust, Dehnung im rechten Gesäß; halten.',
         'D132': 'Langsam zurück, bis der linke Fuß wieder steht.'},
        'Kopf und Schultern am Boden, linkes Knie 90°.', 'Kopf heben.'),
       seq_of(_AOK_SEQ), {'cam': [-2.5, -1.3, 1.05], 'target': [0.0, -0.15, 0.30], 'lens': 40},
       props=[CF['mat'](_AOK_B)],
       soll={'A': {'knieL': (90, 3)}, 'O': {'knieL': (90, 3)},
             'Weg': {'knieL': ('A', 'O', (None, -38, None))}})


# ---------- #3136 Gesäßdehnung liegend ----------
# Rückenlage, linkes Bein gestreckt. Das rechte Knie beugt sich, geht über den Bauch zur linken Schulter (40 cm hoch) und
# wird dort von der linken Hand gehalten; der rechte Arm bleibt am Boden.
def h3136_beine(e, ziel, unter, senk):
    """Rückenlage, links gestreckt am Boden; rechter Oberschenkel schwenkt vom Boden zur Richtung ziel, der Unterschenkel zur
    Richtung unter, unterwegs um senk Grad gesenkt, das Sprunggelenk nie unter 9 cm."""
    import armdrehung as A
    import numpy as np
    bl = CX['_blen']
    p = KF['supine'](0.0)
    lang = {sd: bl('thigh' + sd) + bl('shin' + sd) - 1e-4 for sd in 'LR'}
    H = joint(p, 'thighL')
    p = aok_bein(p, 'L', [H[0], H[1] - math.sqrt(lang['L'] ** 2 - (H[2] - 0.09) ** 2), 0.09], (0.0, 0.0, 1.0), 8.0)
    H = np.array(joint(p, 'thighR'))
    a0 = math.asin((0.09 - H[2]) / lang['R'])
    if e == 0:
        return aok_bein(p, 'R', H + lang['R'] * np.array([0.0, -math.cos(a0), math.sin(a0)]), (0.0, 0.0, 1.0), 8.0)
    t1, s1 = A._norm(np.array(ziel, float)), A._norm(np.array(unter, float))
    a1, b1 = math.atan2(t1[2], -t1[1]), math.atan2(s1[2], -s1[1])
    a = a0 + (a1 - a0) * e
    t = A._norm(np.array([t1[0] / math.hypot(t1[1], t1[2]) * e, -math.cos(a), math.sin(a)]))
    K = H + bl('thighR') * t
    b = a0 + (b1 - a0) * e - math.radians(senk) * math.sin(math.pi * e)
    b = max(b, math.asin(max(-1.0, (0.09 - K[2]) / bl('shinR'))))
    s_ = A._norm(np.array([s1[0] / math.hypot(s1[1], s1[2]) * e, -math.cos(b), math.sin(b)]))
    F = K + bl('shinR') * s_
    F[2] = max(F[2], 0.09)
    return aok_bein(p, 'R', F, t - (t @ s_) * s_, 8.0 + 10.0 * e)


def h3136_arm(p, sd, e, zu, finger, flaeche, bogen=(0.10, 0.12), pole=(1.0, 0.0, -0.3)):
    """Hand vom Boden neben dem Körper im Bogen (außen, oben) nach zu; pole mit x nach außen."""
    import numpy as np
    sx = 1 if sd == 'L' else -1
    S = np.array(joint(p, 'upperarm' + sd))
    an = np.array([S[0] + sx * 0.10, S[1] - 0.56, 0.05])
    g = e * e * (3 - 2 * e)
    b = math.sin(math.pi * g)
    z = (1 - g) * an + g * np.array(zu, float) + np.array([sx * bogen[0] * b, 0.0, bogen[1] * b])
    f = (1 - g) * np.array([sx * 0.12, -1.0, -0.05]) + g * np.array(finger, float) + np.array([0, 0, 0.5 * b])
    n = (1 - g) * np.array([0.0, 0.0, -1.0]) + g * np.array(flaeche, float) + np.array([-sx * 0.5 * b, 0, 0])
    return aok_arm(p, sd, z, f, n, (sx * pole[0], pole[1], pole[2]))


def h3136_pose(e):
    import numpy as np
    e = round(e, 4)
    p = h3136_beine(e, (0.34, 0.63, 0.67), (0.30, -0.95, 0.10), 45.0)
    H, K, F = (np.array(joint(p, b + 'R')) for b in ('thigh', 'shin', 'foot'))
    t, s_ = (K - H) / np.linalg.norm(K - H), (F - K) / np.linalg.norm(F - K)
    vorn = t - s_                                  # Kniespitze
    vorn /= max(1e-6, np.linalg.norm(vorn))
    zu = K + 0.046 * vorn
    p = h3136_arm(p, 'L', e, zu, (-0.85, 0.0, 0.35), -vorn, bogen=(0.10, 0.10), pole=(1.0, 0.0, -0.2))
    return h3136_arm(p, 'R', 0.0, zu, (0, -1, 0), (0, 0, -1))


_H3136, _H3136_KEYS = mob_halten(h3136_pose)
aok_mv('ex-lying-glute', _H3136,
       ('Rückenlage auf der Matte, beide Beine gestreckt, Arme neben dem Körper.',
        {'U21': 'Das rechte Knie beugt sich und geht über den Bauch nach links.',
         'O': 'Die linke Hand zieht das Knie Richtung linke Schulter (40 cm hoch); halten, Dehnung im rechten Gesäß.',
         'D132': 'Langsam zurück in die Ausgangsposition.'},
        'Schultern und linkes Bein am Boden.', 'Schulter hebt.'),
       seq_of(_H3136_KEYS), {'cam': [0.0, -0.75, 2.90], 'target': [0.0, -0.10, 0.12], 'lens': 32}, ground='clamp',
       props=[G.matte((0.0, 0.0), 'y')], soll={'A': {'knieL': (0, 3), 'knieR': (0, 4)}, 'O': {'knieL': (0, 3)}})


# ---------- #3137 Dehnung der Oberschenkelrückseite mit Band ----------
# Wie #3102, statt des Gurts ein rotes Band, das gespannt bleibt.
aok_mv('ex-lying-hamstring-stretch-with-band', _H3102,
       ('Rückenlage auf der Matte, beide Beine gestreckt; Band um den rechten Fußballen, die Enden um beide Hände gewickelt, '
        'Hände neben der Hüfte.',
        {'U18': 'Die Hände ziehen das Band zur Brust, das rechte Bein steigt gestreckt.',
         'O': 'Rechtes Bein gestreckt auf 80°, Band gespannt; halten, Dehnung hinten im Oberschenkel.',
         'D132': 'Langsam zurück in die Ausgangsposition.'},
        'Linkes Bein und Becken am Boden.', 'Knie beugt; Kopf hebt.'),
       seq_of(_H3102_KEYS), {'cam': [-3.3, -0.5, 0.60], 'target': [0.0, -0.05, 0.42], 'lens': 32}, ground='clamp',
       props=[G.matte((0.0, 0.0), 'y')] + [{**q, 'color': SR['BFB_BAND']} if 'color' in q else q for q in h3102_props()],
       soll={'A': {'knieR': (0, 3), 'knieL': (0, 3)}, 'O': {'knieR': (0, 3), 'knieL': (0, 3), 'huefteR': (80, 5)}})


# ---------- #3138 Dehnung der Oberschenkelrückseite liegend ----------
# Rückenlage, Kopf und Schultern angehoben, sonst reichen die Hände nicht um das Bein. Das gestreckte rechte Bein geht
# von 70 auf 100°, die Hände wandern dabei vom Oberschenkel zum oberen Ende der Wade.
def h3138_pose(e):
    import numpy as np
    from ablauf_lib import turn
    e = round(e, 4)
    p = KF['supine'](0.0)
    for b, w in (('spine', 24.0), ('chest', 18.0), ('upperchest', 12.0), ('neck', 6.0)):
        p = turn(p, [b], w, 'x')
    lang = {sd: CX['_blen']('thigh' + sd) + CX['_blen']('shin' + sd) - 1e-4 for sd in 'LR'}
    H = joint(p, 'thighL')
    p = aok_bein(p, 'L', [H[0], H[1] - math.sqrt(lang['L'] ** 2 - (H[2] - 0.09) ** 2), 0.09], (0.0, 0.0, 1.0), 8.0)
    H, a = np.array(joint(p, 'thighR')), math.radians(70.0 + 30.0 * e)
    d, hinten = np.array([0.0, -math.cos(a), math.sin(a)]), np.array([0.0, -math.sin(a), -math.cos(a)])
    p = aok_bein(p, 'R', H + lang['R'] * d, -hinten, 0.0)
    for sd, sx in (('L', 1), ('R', -1)):
        S, dick = np.array(joint(p, 'upperarm' + sd)), 0.088 - 0.020 * e
        r = 0.26 + 0.24 * e + (0.03 if sd == 'R' else 0.0)

        def griff(w):
            """Hand um w Grad um das Bein gelegt: 0 seitlich, 90 dahinter."""
            w = math.radians(w)
            n = np.array([sx * math.cos(w), 0, 0]) + math.sin(w) * hinten
            tang = np.array([-sx * math.sin(w), 0, 0]) + math.cos(w) * hinten
            return H + r * d + (dick + (0.010 if sd == 'R' else 0.0)) * n, tang + 0.35 * d, -n

        def weit(w):
            ziel, h, _ = griff(w)
            return float(np.linalg.norm(ziel - 0.45 * 0.161 * h / np.linalg.norm(h) - S)) - 0.575
        w = 80.0 if weit(80.0) < 0 else _bis(weit, -60.0, 80.0)       # so weit herum, wie der Arm reicht
        p = aok_arm(p, sd, *griff(w), (sx * 1.0, 0.2, -0.3))
    return p


_H3138, _H3138_KEYS = aok_halten(h3138_pose)
aok_mv('ex-lying-hamstring', _H3138,
       ('Rückenlage auf der Matte, Kopf und Schultern angehoben, linkes Bein gestreckt am Boden; rechtes Bein gestreckt '
        'auf 70°, beide Hände seitlich um den Oberschenkel.',
        {'U18': 'Die Hände wandern zur Wade und ziehen das gestreckte Bein zum Kopf.',
         'O': 'Rechtes Bein gestreckt 10° über der Senkrechten, Hände oben an der Wade; halten, Dehnung hinten im Oberschenkel.',
         'D132': 'Langsam zurück in die Ausgangsposition.'},
        'Becken und linkes Bein am Boden.', 'Knie beugt.'),
       seq_of(_H3138_KEYS), {'cam': [-3.3, -0.5, 0.60], 'target': [0.0, -0.05, 0.42], 'lens': 32}, ground='clamp',
       props=[G.matte((0.0, 0.0), 'y')],
       soll={'A': {'knieR': (0, 3), 'knieL': (0, 3)}, 'O': {'knieR': (0, 3), 'knieL': (0, 3)}})


# ---------- #3139 Knie-zur-Brust-Dehnung liegend ----------
# Rückenlage, linkes Bein gestreckt. Das rechte Knie kommt über die Brust (35 cm hoch), beide Hände fassen übereinander hinter
# den Oberschenkel dicht am Knie; der Unterschenkel zeigt schräg nach oben, damit die Hände in die Kniekehle passen.
def h3139_pose(e):
    import numpy as np
    e = round(e, 4)
    w = math.radians(145.0)
    p = h3136_beine(e, (0.05, -math.cos(w), math.sin(w)), (0.0, -math.cos(math.radians(40)), math.sin(math.radians(40))), 60.0)
    H, K = np.array(joint(p, 'thighR')), np.array(joint(p, 'shinR'))
    t = (K - H) / np.linalg.norm(K - H)
    hinten = np.cross([1.0, 0, 0], t)
    hinten /= np.linalg.norm(hinten)
    if hinten[1] > 0 and e > 0.3:
        hinten = -hinten
    for sd, sx in (('L', 1), ('R', -1)):
        zu = K - (0.13 if sd == 'L' else 0.095) * t + (0.080 + (0.012 if sd == 'R' else 0.0)) * hinten
        zu = zu + np.array([sx * 0.035, 0, 0])
        p = h3136_arm(p, sd, e, zu, np.array([-sx * 0.95, 0, 0]) + 0.25 * hinten, -hinten, bogen=(0.16, 0.16),
                      pole=(1.0, 0.0, -0.1))
    return p


_H3139, _H3139_KEYS = mob_halten(h3139_pose)
aok_mv('ex-lying-knee-to-chest-stretch', _H3139,
       ('Rückenlage auf der Matte, beide Beine gestreckt, Arme neben dem Körper.',
        {'U21': 'Das rechte Knie beugt sich zur Brust, die Hände kommen außen herum.',
         'O': 'Beide Hände hinter dem Knie ziehen es über die Brust (35 cm hoch); halten, Dehnung im Gesäß.',
         'D132': 'Langsam zurück in die Ausgangsposition.'},
        'Linkes Bein, Kopf und Schultern am Boden.', 'Kopf hebt.'),
       seq_of(_H3139_KEYS), {'cam': [-3.0, -1.1, 0.75], 'target': [0.0, -0.1, 0.30], 'lens': 34}, ground='clamp',
       props=[G.matte((0.0, 0.0), 'y')], soll={'A': {'knieL': (0, 3), 'knieR': (0, 4)}, 'O': {'knieL': (0, 3)}})


# ---------- #3140 Quadrizepsdehnung in Bauchlage ----------
# Bauchlage, Stirn auf dem linken Unterarm. Das rechte Knie beugt von 90° weiter, die rechte Hand kommt neben dem Körper nach
# hinten, fasst den Fußrücken und zieht die Ferse die letzten Grad an das Gesäß.
H3140_W = (90.0, 140.0, 149.0)                   # Kniebeugung: Anfang, beim Greifen, am Umkehrpunkt
H3140_GRIFF = 0.72


def h3140_pose(e):
    import numpy as np
    from ablauf_lib import turn
    e = round(e, 4)
    b = min(1.0, e / H3140_GRIFF)
    b = b * b * (3 - 2 * b)
    zug = max(0.0, (e - H3140_GRIFF) / (1 - H3140_GRIFF))
    p = SR['upb_body'](0.0)
    p = HP['retract'](p, 9.0 * b)
    p = turn(turn(p, ['neck'], -10.0, 'x'), ['head'], -20.0, 'x')

    def links(z):
        return aok_arm(p, 'L', (-0.03, -0.55, 0.045), (-1.0, -0.05, 0.0), (0.0, 0.0, -1.0), (1.0, -0.7, z))
    p = links(_bis(lambda z: joint(links(z), 'forearmL')[2] - 0.055, -3.0, 1.0))
    w = math.radians(H3140_W[0] + (H3140_W[1] - H3140_W[0]) * b + (H3140_W[2] - H3140_W[1]) * zug)
    s_, rist = np.array([0.0, math.cos(w), math.sin(w)]), np.array([0.0, math.sin(w), -math.cos(w)])
    K = np.array(joint(p, 'shinR'))
    A_ = K + CX['_blen']('shinR') * s_
    p = aok_bein(p, 'R', A_, K - (np.array(joint(p, 'thighR')) + A_) / 2)
    p = mob_fuss(p, 'R', s_ + 0.12 * rist, -rist)
    A_, S = np.array(joint(p, 'footR')), np.array(joint(p, 'upperarmR'))
    fuss = A_ + 0.055 * s_ + 0.056 * rist
    ruhe = np.array([S[0] - 0.075, S[1] + 0.60, 0.06])
    bogen = math.sin(math.pi * b)
    ziel = (1 - b) * ruhe + b * fuss + np.array([-0.06, 0.0, 0.05]) * bogen
    h = (1 - b) * np.array([-0.05, 1.0, 0.0]) + b * h3115_hand(s_)
    f = (1 - b) * np.array([1.0, 0.0, 0.2]) - b * rist
    p = aok_arm(p, 'R', ziel, h, f, (-0.8, -0.3, 0.6))
    return dict(p, faustR=round(0.15 + 0.5 * max(0.0, (b - 0.7) / 0.3), 3))


_H3140, _H3140_KEYS = mob_halten(h3140_pose)
aok_mv('ex-lying-prone-quadriceps', _H3140,
       ('Bauchlage auf der Matte, Stirn auf dem linken Unterarm; rechtes Knie 90° gebeugt, Ferse über dem Knie, rechter Arm '
        'liegt neben dem Körper.',
        {'U21': 'Das Knie beugt weiter, die rechte Hand fasst den Fußrücken.',
         'O': 'Die Hand zieht die Ferse an das Gesäß; halten, Dehnung vorn am rechten Oberschenkel.',
         'D132': 'Lösen, langsam zurück in die Ausgangsposition.'},
        'Hüfte und linkes Bein am Boden, Kopf auf dem Unterarm.', 'Hüfte hebt ab.'),
       seq_of(_H3140_KEYS), {'cam': [-3.3, 0.15, 0.55], 'target': [0.0, 0.12, 0.25], 'lens': 34}, ground='floor',
       props=[G.matte((0.0, 0.15), 'y')],
       soll={'A': {'knieR': (90, 4)}, 'O': {'knieR': (149, 4)}, 'Weg': {'hueftR': ('A', 'O', (0, 0, 0))}})


# ---------- #3141 Dehnung des mittleren Rückens ----------
# Stand. Die Hände sind vor der Brust verschränkt; beim Strecken drehen die Handflächen über unten nach vorn, das Becken
# kippt nach hinten, der obere Rücken rundet, die Schulterblätter gehen auseinander und der Kopf sinkt.
H3141_RUND = (('root', -8.0), ('spine', -2.0), ('chest', 12.0), ('upperchest', 24.0), ('neck', 36.0), ('head', 48.0))
H3141_AN = (-0.235, 1.33)


def h3141_koerper(e):
    from ablauf_lib import turn
    p = SR['srh_stand']()
    F = joint(p, 'footR')
    for b, w in H3141_RUND:
        p = turn(p, [b], w * e, 'x')
    p = HP['retract'](turn(p, ['clavL', 'clavR'], 24.0 * e, 'x'), -16.0 * e)
    G_ = joint(p, 'footR')
    return dict(p, dy=p.get('dy', 0.0) + F[1] - G_[1], dz=p.get('dz', 0.0) + F[2] - G_[2])


def h3141_arme(p, y, z, w):
    import numpy as np
    for sd, sx in (('L', 1), ('R', -1)):
        f = np.array([0.0, math.cos(w), -math.sin(w)])
        p = aok_arm(p, sd, np.array([sx * 0.032, y, z]) + sx * 0.011 * f, (-sx * 1.0, 0.0, 0.0), f, (sx * 1.0, 0.15, -0.55))
        p['faust' + sd] = 0.3
    return p


def h3141_weit():
    """Weiteste Lage der Hände: Ellbogen am Umkehrpunkt 5° gebeugt."""
    p = h3141_koerper(1.0)
    z = joint(p, 'upperarmR')[2] - 0.02
    l1, l2 = CX['_blen']('upperarmR'), CX['_blen']('forearmR')
    lang = math.sqrt(l1 ** 2 + l2 ** 2 + 2 * l1 * l2 * math.cos(math.radians(5.0)))

    def rest(y):
        return math.dist(joint(p, 'upperarmR'), joint(h3141_arme(p, y, z, math.pi), 'handR')) - lang
    ziel = min((-0.40 - 0.002 * i for i in range(200)), key=lambda y: abs(rest(y)))
    return ziel, z


H3141_ZU = h3141_weit()


def h3141_pose(e):
    e = round(e, 4)
    y, z = (a + (b - a) * e for a, b in zip(H3141_AN, H3141_ZU))
    return h3141_arme(h3141_koerper(e), y, z, math.pi * e)


_H3141, _H3141_KEYS = mob_halten(h3141_pose)
aok_mv('ex-middle-back-stretch', _H3141,
       ('Stand, Füße hüftbreit, Knie locker, Rumpf aufrecht, Schultern unten; Hände vor der Brust verschränkt, Handflächen zum '
        'Körper.',
        {'U21': 'Die Arme strecken nach vorn, die Handflächen drehen nach außen.',
         'O': 'Arme gestreckt, oberer Rücken rund, Schulterblätter auseinander, Kopf gesenkt; halten.',
         'D132': 'Langsam zurück in die Ausgangsposition.'},
        'Beine.', 'Hohlkreuz.'),
       seq_of(_H3141_KEYS), {'cam': [-3.4, -0.35, 1.20], 'target': [0.0, -0.20, 1.00], 'lens': 34},
       soll={'O': {'ellbogenR': (5, 4)}})


# ---------- #3142 Nacken-Halbkreise ----------
# Stand wie bei den Halskreisen. Der Kopf rollt von der rechten Schulter über die Brust zur linken und zurück; das Kinn zeigt
# dabei zur jeweiligen Schulter, nach hinten geht der Kopf nie.
def h3142_pose(t):
    """t: 0 rechte Schulter, 0,5 Kinn zur Brust, 1 linke Schulter."""
    from ablauf_lib import turn_about
    p = SR['srh_stand']()
    for sd, sx in (('L', 1), ('R', -1)):
        p = SR['srh_arm'](p, sd, (sx * 0.13, 0.0, -1.0), (-sx, 0.0, 0.0))
    w = math.pi * t
    s_, c = math.sin(w), math.cos(w)
    p = turn_about(turn_about(p, ['neck', 'head'], [0, 0, -1.0], 8.0 * c), ['head'], [0, 0, -1.0], 17.0 * c)
    achse = [s_, -c, 0.0]
    return turn_about(turn_about(p, ['neck'], achse, 13.0 + 13.0 * s_), ['head'], achse, 34.0 + 18.0 * s_)


_H3142, _H3142_KEYS = timed([(f, {0: 'A', 72: 'O'}.get(f, '%s%d' % ('U' if f < 72 else 'D', f)),
                              h3142_pose(0.5 - 0.5 * math.cos(math.pi * f / 72))) for f in range(0, 144, 6)], 144)
mv('ex-neck-half-circles', _H3142,
   ('Stand, Füße hüftbreit, Knie locker, Rumpf aufrecht, Schultern unten, Arme hängen; Kopf zur rechten Schulter geneigt, Kinn '
    'zeigt zu ihr.',
    {'U36': 'Der Kopf rollt nach vorn, das Kinn liegt auf der Brust.',
     'O': 'Weiter bis zur linken Schulter.',
     'D108': 'Zurück über die Brust zur rechten Schulter.'},
    'Schultern.', 'Kopf nach hinten.'),
   seq_of(_H3142_KEYS), {'cam': [0.0, -3.2, 1.60], 'target': [0.0, 0.0, 1.45], 'lens': 60},
   soll={'A': {'rumpf': (0, 3), 'schultern_quer': (0, 2)}, 'O': {'rumpf': (0, 3), 'schultern_quer': (0, 2)}})
M['a-neck-half-circles'].update(cam=[0.0, -3.2, 1.60], target=[0.0, 0.0, 1.42], lens=95)  # nah an Kopf und Schultern


# ---------- #3143 Nacken-Faszienrolle ----------
# Rückenlage, Füße flach, Arme neben dem Körper. Eine kleine Rolle (Ø 10 cm) liegt quer unter dem Nackenansatz (weiter oben säße
# sie im Helm), der Helm lehnt an ihr. Der Kopf dreht langsam von 45° links nach 45° rechts und zurück; die Rolle bleibt liegen.
H3143_R, H3143_STELLE = 0.05, (0.0, 0.083, 1.458)


def h3143_liegen():
    import numpy as np
    from ablauf_lib import carried, turn
    p = KF['supine'](0.0)
    for sd, sx in (('L', 1), ('R', -1)):
        K = np.array(joint(p, 'thigh' + sd))
        p = aok_bein(p, sd, (sx * 0.12, K[1] - 0.50, 0.088), (0.0, -0.3, 1.0))
        p['foot' + sd] = dir_to('foot' + sd, [0.0, -0.989, -0.148])

    def heben(a):
        q = turn(turn(p, ['chest'], 0.35 * a, 'x'), ['upperchest', 'clavL', 'clavR'], 0.8 * a, 'x')
        return turn(q, ['neck'], 1.6 * a, 'x')
    def kopf(q, a):
        return turn(q, ['neck'], -a, 'x')

    def luft(q):
        h, n = np.array(carried(q, 'head', H3117_HELM)), carried(q, 'neck', H3143_STELLE)
        return min(h[2] - 0.167, np.linalg.norm(h - [0.0, n[1], H3143_R]) - H3143_R - 0.168)
    a, b = 10.0, 0.0
    for _ in range(4):                           # Rumpf hebt den Nacken auf die Rolle, der Kopf sinkt bis an sie
        a = _bis(lambda w: carried(kopf(heben(w), b), 'neck', H3143_STELLE)[2] - 2 * H3143_R, 0.0, 40.0)
        b = max(range(-30, 31, 2), key=lambda w: min(0.0, luft(kopf(heben(a), w))) - 1e-4 * abs(w))
    q = kopf(heben(a), b)
    for sd, sx in (('L', 1), ('R', -1)):
        S = joint(q, 'upperarm' + sd)
        q = aok_arm(q, sd, (sx * 0.25, S[1] - 0.62, 0.045), (sx * 0.08, -1.0, 0.0), (0.0, 0.0, -1.0), (sx * 1.0, 0.2, 0.1))
    return q


H3143_LAGE = h3143_liegen()


def h3143_pose(t):
    """t: 0 Kopf nach links, 1 nach rechts."""
    from ablauf_lib import turn_about
    w = 45.0 - 90.0 * t
    p = turn_about(H3143_LAGE, ['neck'], [0.0, 1.0, 0.0], 0.15 * w)
    return turn_about(p, ['head'], [0.0, 1.0, 0.0], w)


def h3143_props():
    from ablauf_lib import carried
    y = carried(H3143_LAGE, 'neck', H3143_STELLE)[1]
    return [G.matte((0.0, -0.35), 'y'),
            G.rohr([-0.15, y, H3143_R], [0.15, y, H3143_R], H3143_R, '#2B4A6B')]


_H3143, _H3143_KEYS = _updown(h3143_pose, 48, 0, 48)
aok_mv('ex-neck-smr', _H3143,
       ('Rückenlage auf der Matte, Knie gebeugt, Füße flach, Arme neben dem Körper; kleine Faszienrolle quer unter dem Nacken, '
        'Kopf 45° nach links gedreht.',
        {'U24': 'Der Kopf dreht langsam über die Mitte.',
         'O': 'Kopf 45° nach rechts gedreht.',
         'D77': 'Langsam zurück nach links.'},
        'Rumpf, Schultern und Rolle.', 'Kopf hebt von der Rolle ab; Rollen über Knochen.'),
       seq_of(_H3143_KEYS), {'cam': [-1.9, 0.35, 1.50], 'target': [0.0, -0.05, 0.10], 'lens': 40},
       props=h3143_props(), ground='clamp', soll={'Weg': {'schulterR': ('A', 'O', (0, 0, 0))}})


# ---------- #3144 Seitliche Nackendehnung ----------
# Stand. Der Kopf neigt 35° nach links, die linke Hand kommt seitlich hoch über den Kopf, legt sich oben auf die rechte Kopfhälfte
# und zieht 10° weiter; der rechte Arm hängt.
H3144_N = (-0.42, -0.06, 0.90)                   # Stelle der Hand am Helm (Ruhepose)


def h3144_pose(k):
    """k: 0 aufrecht, 0,75 Kopf 35° geneigt und Hand liegt an, 1 Kopf 45°."""
    import numpy as np
    from ablauf_lib import carried, turn_about
    from lib import _matrix
    u, zug = min(1.0, k / 0.75), max(0.0, (k - 0.75) / 0.25)
    neig = 35.0 * u * u * (3 - 2 * u) + 10.0 * zug * zug * (3 - 2 * zug)
    p = SR['srh_stand']()
    p = SR['srh_arm'](p, 'R', (-0.10, 0.0, -1.0), (1.0, 0.0, 0.0))
    p = turn_about(turn_about(p, ['neck', 'head'], (0.0, 1.0, 0.0), 0.3 * neig), ['head'], (0.0, 1.0, 0.0), 0.7 * neig)
    m = np.array(_matrix('head', p['head']))
    n = np.array(H3144_N) / np.linalg.norm(H3144_N)
    g1 = np.array(carried(p, 'head', H3117_HELM)) + H3118_R * (m @ n)
    a = SR['srh_arm'](p, 'L', [0.10, 0.0, -1.0], [-1.0, 0.0, 0.0])
    g0 = np.array(joint(a, 'handL')) + 0.45 * CX['_blen']('handL') * np.array([0.10, 0.0, -1.0]) + [0.0, 0.0, 0.01]
    v = u * u * (3 - 2 * u)
    b1, b2 = np.array([0.72, -0.16, 1.20]), np.array([0.52, -0.10, 1.98])
    g = (1 - v) ** 3 * g0 + 3 * v * (1 - v) ** 2 * b1 + 3 * v * v * (1 - v) * b2 + v ** 3 * g1
    t = m @ np.array([-0.90, 0.0, -0.42])
    ende = 360.0 + math.degrees(math.atan2(t[0], -t[2]))
    w, d = math.radians(5.7 + (ende - 5.7) * v), math.radians(180.0 * v)
    h = np.array([math.sin(w), 0.0, -math.cos(w)])
    quer = np.array([-math.cos(w), 0.0, -math.sin(w)])
    f = math.cos(d) * quer + math.sin(d) * np.array([0.0, -1.0, 0.0])
    p = aok_arm(p, 'L', g, h, f, (1.0, 0.7 - 0.9 * v, -0.3 + 0.7 * v - 6.0 * v * (1 - v)))  # Ellbogen unterwegs unter der Hand
    return dict(p, faustL=round(0.1 + 0.15 * v, 3))


def h3144_keys():
    """Einnehmen 1,5 s, halten bis 5 s, lösen 1 s; dichte Zwischenposen für den Arm."""
    keys = [(f, 'A' if f == 0 else 'U%d' % f, h3144_pose(f / 36)) for f in range(0, 36, 3)]
    keys += [(36, 'O', h3144_pose(1.0)), (120, 'O2', h3144_pose(1.0))]
    keys += [(120 + f, 'D%d' % (120 + f), h3144_pose(1 - f / 24)) for f in range(2, 24, 2)]
    return timed(keys, 144)


_H3144, _H3144_KEYS = h3144_keys()
aok_mv('ex-neck-stretch', _H3144,
       ('Stand, Füße hüftbreit, Knie locker, Rumpf aufrecht, Schultern unten, Arme hängen, Blick geradeaus.',
        {'U27': 'Der Kopf neigt 35° nach links, die linke Hand legt sich über den Kopf auf die rechte Kopfhälfte.',
         'O': 'Die Hand zieht sanft bis 45°; halten, Dehnung rechts am Hals.',
         'D132': 'Hand lösen und Kopf langsam aufrichten.'},
        'Rechte Schulter unten, Blick geradeaus.', 'Schulter hebt.'),
       seq_of(_H3144_KEYS), {'cam': [0.0, -3.2, 1.60], 'target': [0.0, 0.0, 1.40], 'lens': 60},
       soll={'A': {'rumpf': (0, 3)}, 'O': {'rumpf': (0, 3), 'schultern_quer': (0, 2)}})
M['a-neck-stretch'].update(cam=[0.0, -3.2, 1.60], target=[0.08, 0.0, 1.46], lens=62)


# ---------- #3145 Quadrizepsdehnung in Rückenlage ----------
# Sitz, linkes Bein lang, rechte Ferse neben dem Gesäß, Knie auf der Matte. Der Oberkörper lehnt aus 15° Rücklage zurück, bis
# der Rücken liegt; die Hände bleiben seitlich hinter dem Becken stehen, die Ellbogen gehen dabei nach hinten zum Boden.
H3145_LEAN, H3145_HAND = (18.0, 90.0), (0.29, 0.20)
H3145_HZ = joint(KF['supine'](0.0), 'thighR')[2]


def h3145_pose(e):
    import numpy as np
    from ablauf_lib import turn
    from lib import tilt
    e = round(e, 4)
    w = H3145_LEAN[0] + (H3145_LEAN[1] - H3145_LEAN[0]) * e
    p = CX['body']((0.0, 0.0, 0.9), 0.0, head=0.0)
    p = tilt(p, gx=-w)
    for b, k in (('neck', 8.0), ('head', 14.0)):                 # Kinn leicht zur Brust, solange der Rumpf schräg ist
        p = turn(p, [b], k * math.sin(math.pi * e) ** 2 + (0.6 * w * (1 - e) if b == 'head' else 0.0), 'x')
    p = dict(p, dx=0.0, dy=0.0, dz=0.0)
    H = joint(p, 'thighR')
    p = dict(p, dy=-H[1], dz=0.105 + (H3145_HZ - 0.105) * e - H[2])
    H = np.array(joint(p, 'thighL'))
    p = aok_bein(p, 'L', [H[0] + 0.05, H[1] - math.sqrt(CBS_BEIN_L ** 2 - 0.0025 - (H[2] - 0.075) ** 2), 0.075], (0.0, 0.0, 1.0))
    p = mob_fuss(p, 'L', [0.10, -0.35, 0.90], [0.0, -1.0, -0.3])
    H = np.array(joint(p, 'thighR'))
    ferse = [H[0] - 0.135, H[1] + 0.02, 0.055]
    k = _bis(lambda z: joint(aok_bein(p, 'R', ferse, (-0.18, -1.0, z)), 'shinR')[2] - 0.062, -0.6, 0.6)   # Knie auf der Matte
    p = aok_bein(p, 'R', ferse, (-0.18, -1.0, k))
    p = mob_fuss(p, 'R', [-0.12, 1.0, -0.08], [0.0, 0.1, 1.0])
    for sd, sx in (('L', 1), ('R', -1)):
        g = [sx * H3145_HAND[0], H3145_HAND[1] + 0.03 * e, 0.046]
        p = aok_arm(p, sd, g, (sx * 0.35, -1.0, -0.06), (0.0, 0.0, -1.0), (sx * (0.25 + 0.9 * e), 1.0 - 0.6 * e, 0.12 - 0.05 * e))
    return p


_H3145, _H3145_KEYS = mob_halten(h3145_pose)
aok_mv('ex-on-your-back-quad-stretch', _H3145,
       ('Sitz auf der Matte, linkes Bein gestreckt; rechtes Bein im Fersensitz gebeugt, Ferse neben dem Gesäß, Knie am Boden; '
        'Hände seitlich hinter dem Becken, Rumpf leicht zurückgelehnt.',
        {'U18': 'Der Oberkörper lehnt sich über die Unterarme zurück, die Ellbogen gehen zum Boden.',
         'O': 'Der Rücken liegt auf der Matte; halten, Dehnung vorn am rechten Oberschenkel.',
         'D132': 'Über die Unterarme langsam zurück in den Sitz.'},
        'Rechtes Knie am Boden, Hände am Platz.', 'Knie hebt ab.'),
       seq_of(_H3145_KEYS), {'cam': [-2.7, -1.1, 0.95], 'target': [0.0, -0.05, 0.30], 'lens': 32, 'knoechel': (0.05, 0.03)},
       props=[G.matte((0.0, -0.1), 'y')],
       soll={'Weg': {'knieR': ('A', 'O', (0, 0, 0))}})


# ---------- #3146 Quadrizepsdehnung in Seitlage ----------
# Linke Seitlage, der Kopf liegt auf dem gestreckten linken Arm. Das rechte Knie beugt von 60 auf 145°, die rechte Hand geht
# vom Oberschenkel zum Fuß, fasst ihn ab 65 % des Wegs und zieht die Ferse ans Gesäß; der Oberschenkel geht 14° nach hinten.
H3146_KNIE, H3146_HINTEN = (60.0, 146.0), (-12.0, 14.0)


def h3146_pose(e):
    import numpy as np
    e = round(e, 4)
    p = SR['dls_body']()
    H = np.array(joint(p, 'thighL'))
    p = aok_bein(p, 'L', H + np.array([-0.80, -0.16, 0.075 - H[2]]), (0.0, -1.0, 0.0), 35.0)
    H = np.array(joint(p, 'thighR'))
    a = math.radians(H3146_HINTEN[0] + (H3146_HINTEN[1] - H3146_HINTEN[0]) * e)
    t = np.array([-math.cos(a), math.sin(a), -0.05])
    t /= np.linalg.norm(t)
    b = math.radians(H3146_KNIE[0] + (H3146_KNIE[1] - H3146_KNIE[0]) * e)
    q = np.array([math.sin(a), math.cos(a), 0.0])
    s_ = math.cos(b) * t + math.sin(b) * q + np.array([0.0, 0.0, 0.03])
    s_ /= np.linalg.norm(s_)
    K = H + CX['_blen']('thighR') * t
    p = aok_bein(p, 'R', K + CX['_blen']('shinR') * s_, K - H + 0.001 * np.array([0, -1.0, 0]), 25.0 + 35.0 * e)
    f0, f1 = (np.array(x) for x in fk(p, ROOT0)['footR'])
    f = (f1 - f0) / np.linalg.norm(f1 - f0)
    rist = -(s_ - (s_ @ f) * f)                                   # vom Fußrücken weg zeigt nach außen
    rist /= np.linalg.norm(rist)
    fuss = f0 + 0.45 * (f1 - f0) - 0.045 * rist
    lage = H + 0.16 * t + np.array([0.0, -0.01, 0.085])
    u = min(1.0, e / 0.65)
    u = u * u * (3 - 2 * u)
    ziel = (1 - u) * lage + u * fuss + np.array([0.0, 0.05, 0.07]) * math.sin(math.pi * u)
    p = aok_arm(p, 'R', ziel, (1 - u) * t + u * np.array([-0.55, 0.15, -0.75]),
                (1 - u) * np.array([0.0, 0.0, -1.0]) + u * rist, (0.1, 1.0, 0.9))
    p['faustR'] = round(0.65 * max(0.0, (u - 0.75) / 0.25), 3)
    return p


_H3146, _H3146_KEYS = mob_halten(h3146_pose)
aok_mv('ex-on-your-side-quad-stretch', _H3146,
       ('Linke Seitlage auf der Matte, der Kopf liegt auf dem gestreckten linken Arm; linkes Bein lang, rechtes Knie leicht '
        'gebeugt, rechte Hand auf dem Oberschenkel.',
        {'U18': 'Der rechte Unterschenkel klappt nach hinten, die rechte Hand fasst den Fuß.',
         'O': 'Die Hand zieht die Ferse ans Gesäß, das Knie zeigt nach unten hinten; halten, Dehnung vorn am Oberschenkel.',
         'D132': 'Langsam lösen, Bein und Hand zurück.'},
        'Seitlage, Kopf auf dem Arm.', 'Knie wandert nach vorn.'),
       seq_of(_H3146_KEYS), {'cam': [-0.2, 1.2, 2.75], 'target': [0.0, 0.0, 0.10], 'lens': 34, 'knoechel': (0.05, 0.03)},
       props=[G.matte((0.0, 0.0), 'x')], soll={'O': {'knieR': (146, 4)}})


# ---------- #3147 Lat-Dehnung mit einem Arm an der Wand ----------
# Pfosten 70 cm vor den Füßen, die rechte Hand hält ihn auf 100 cm. Die Hüfte schiebt nach hinten und 4 cm nach rechts, der
# Rumpf sinkt auf 80°; der Arm bleibt gestreckt (die Hüftstellung folgt aus der Armlänge), die Knie auch.
H3147_POST, H3147_LEAN = (-0.17, -0.70), (28.5, 76.5)
H3147_R = 0.035


def h3147_pose(e):
    import numpy as np
    e = round(e, 4)
    lean = H3147_LEAN[0] + (H3147_LEAN[1] - H3147_LEAN[0]) * e
    hand = [H3147_POST[0] - H3147_R - 0.012, H3147_POST[1], 1.00]
    lang = CX['_blen']('upperarmR') + CX['_blen']('forearmR') + 0.45 * CX['_blen']('handR') - 2e-4

    def rumpf(hy):
        z = 0.088 + math.sqrt((WDW_BEIN - 0.002) ** 2 - hy * hy)
        p = CX['body']((-0.04 * e, hy, z), lean, head=0.55 * lean)
        return p
    hy = _bis(lambda y: math.dist(joint(rumpf(y), 'upperarmR'), hand) - lang, 0.0, 0.62)
    p = rumpf(hy)
    for sd, sx in (('L', 1), ('R', -1)):
        p = aok_bein(p, sd, [sx * 0.10, 0.0, 0.088], (0.0, -1.0, 0.0))
        p['foot' + sd] = dir_to('foot' + sd, [0.0, -0.989, -0.148])
    S = np.array(joint(p, 'upperarmR'))
    v = np.array(hand) - S
    p = aok_arm(p, 'R', hand, v / np.linalg.norm(v), (1.0, 0.0, 0.0), (-0.3, 0.0, -1.0))
    p['faustR'] = 0.6
    S = joint(p, 'upperarmL')
    return aok_arm(p, 'L', [S[0] + 0.03, S[1] - 0.02, S[2] - 0.62], (0.0, -0.05, -1.0), (-1.0, 0.0, 0.0), (0.3, 0.8, 0.0))


_H3147, _H3147_KEYS = mob_halten(h3147_pose)
aok_mv('ex-one-arm-against-wall', _H3147,
       ('Stand 70 cm vor dem Pfosten, Füße hüftbreit, Oberkörper 28° vorgeneigt; die rechte Hand hält den Pfosten auf 100 cm, '
        'Arm gestreckt, Daumen oben; der linke Arm hängt.',
        {'U18': 'Die Hüfte schiebt nach hinten und etwas nach rechts, der Oberkörper sinkt.',
         'O': 'Oberkörper fast waagrecht, rechter Arm lang; halten, Dehnung rechts am Rücken.',
         'D132': 'Langsam zurück in die Ausgangsposition.'},
        'Hand am Pfosten, Arm gestreckt, Füße am Platz.', 'Arm beugen.'),
       seq_of(_H3147_KEYS), {'cam': [-3.1, -1.0, 1.25], 'target': [0.0, -0.15, 0.75], 'lens': 32},
       props=[G.rohr([*H3147_POST, 0.0], [*H3147_POST, 1.90], H3147_R, G.SCHWARZ),
              G.quader(H3147_POST[0] - 0.20, H3147_POST[0] + 0.20, H3147_POST[1] - 0.20, H3147_POST[1] + 0.20, 0.0, 0.02, G.SCHWARZ)],
       soll={'A': {'ellbogenR': (0, 5), 'rumpf': (28, 3)}, 'O': {'ellbogenR': (0, 5), 'rumpf': (80, 3), 'knieR': (0, 5)}})


# ---------- #3148 Halbe Heuschrecke ----------
# Bauchlage, Arme gestreckt unter dem Körper, die Handflächen liegen unter den Oberschenkeln. Erst das rechte, dann das linke
# Bein hebt gestreckt 25 cm (1,0 s heben, 1,4 s halten, 0,6 s senken); die andere Seite ist genau gleich.
H3148_HUB = 0.25


def h3148_pose(r, li):
    from ablauf_lib import turn
    p = SR['upb_body'](0.0)
    p = dict(p, dz=p['dz'] + 0.025)
    for sd, k in (('R', r), ('L', li)):
        kette = ['thigh' + sd, 'shin' + sd, 'foot' + sd]
        z0 = joint(p, 'foot' + sd)[2]
        p = turn(p, kette, _bis(lambda a: joint(turn(p, kette, a, 'x'), 'foot' + sd)[2] - z0 - H3148_HUB * k, 0.0, 40.0) if k else 0.0, 'x')
    for sd, sx in (('L', 1), ('R', -1)):
        S = joint(p, 'upperarm' + sd)
        p = aok_arm(p, sd, [sx * 0.09, S[1] + 0.625, 0.03], (-sx * 0.05, 1.0, 0.0), (0.0, 0.0, -1.0), (sx * 1.0, 0.0, 0.1))
    return p


def h3148_keys():
    def hub(f):
        f %= 144
        if f <= 24:
            return 0.5 - 0.5 * math.cos(math.pi * f / 24)
        return 1.0 if f <= 58 else 0.5 + 0.5 * math.cos(math.pi * (f - 58) / 14) if f < 72 else 0.0
    keys = []
    for t0, sd in ((0, 'R'), (72, 'L')):
        for f in (0, 4, 8, 12, 16, 20, 24, 58, 62, 65, 68):
            h = hub(f)
            name = {0: 'A' if sd == 'R' else 'M', 24: 'O' if sd == 'R' else 'P'}.get(f, '%s%d' % (sd, t0 + f))
            keys.append((t0 + f, name, h3148_pose(h, 0.0) if sd == 'R' else h3148_pose(0.0, h)))
    return timed(keys, 144)


_H3148, _H3148_KEYS = h3148_keys()
aok_mv('ex-one-half-locust', _H3148,
       ('Bauchlage auf der Matte, Kopf in Verlängerung der Wirbelsäule; Arme gestreckt unter dem Körper, Handflächen nach unten '
        'unter den Oberschenkeln.',
        {'O': 'Rechtes Bein gestreckt 25 cm gehoben; halten.',
         'M': 'Rechtes Bein abgesenkt, beide Beine liegen.',
         'P': 'Linkes Bein gestreckt 25 cm gehoben; halten, dann senken.'},
        'Becken und Brust auf der Matte.', 'Becken dreht.'),
       seq_of(_H3148_KEYS), {'cam': [-3.0, 0.9, 0.75], 'target': [0.0, 0.1, 0.15], 'lens': 32, 'knoechel': (0.045, 0.02)}, ground='floor',
       props=[G.matte((0.0, 0.1), 'y')],
       soll={'O': {'knieR': (0, 4)}, 'Weg': {'knoechelR': ('A', 'O', (None, None, 25)), 'knoechelL': ('A', 'P', (None, None, 25))}})


# ---------- #3149 Einarmiges Hängen ----------
# Hang im Obergriff; die linke Hand löst sich (1 s) und bleibt 20 cm vor der Stange bereit. Der Körper hängt dann senkrecht unter
# der rechten Hand, dreht sich langsam 20° um sie und zurück; zum Schluss greift die linke Hand wieder zu.
H3149_GX, H3149_ROLL = 0.20, 11.0


def h3149_pose(s_, dreh):
    """s_ = 0 beide Hände, 1 nur rechts; dreh = Grad um die Hochachse durch die rechte Hand."""
    import numpy as np
    from ablauf_lib import turn
    from lib import BONES
    g = np.array([-H3149_GX, 0.0, CF['GC_BAR']])
    lang = CA['_arm_len']('R') - 2e-5
    ganz = list(BONES)

    def rumpf(x, z):
        p = SR['heben'](CX['body']((0.0, 0.0, 1.0), 0.0, head=0.0), [0.0, 0.0, -0.02])
        for sd in 'LR':
            p['thigh' + sd] = dir_to('thigh' + sd, [0.0, 0.02, -1.0])
            p['shin' + sd] = dir_to('shin' + sd, [0.0, 0.05, -1.0])
            p['foot' + sd] = dir_to('foot' + sd, [0.0, -0.75, -0.65])
        p = turn(turn(p, ganz, H3149_ROLL * s_, 'y'), ganz, dreh, 'z')
        S = joint(p, 'upperarmR')
        return dict(p, dx=p.get('dx', 0.0) + x - S[0], dy=p.get('dy', 0.0) - S[1], dz=p.get('dz', 0.0) + z - S[2])
    x = -0.172 + (-H3149_GX - 0.015 + 0.172) * s_
    p = rumpf(x, g[2] - math.sqrt(lang ** 2 - (x - g[0]) ** 2))
    S = np.array(joint(p, 'upperarmR'))
    p = aok_arm(p, 'R', g, g - S, (0.0, -1.0, 0.0), (-1.0, 0.2, 0.0))
    S = np.array(joint(p, 'upperarmL'))
    stange = np.array([H3149_GX + 0.01, 0.0, CF['GC_BAR']])
    frei = np.array([H3149_GX - 0.02, -0.20, CF['GC_BAR'] - 0.10])
    w = 0.5 - 0.5 * math.cos(math.pi * s_)
    ziel = (1 - w) * stange + w * frei + np.array([0.0, -0.03, 0.05]) * math.sin(math.pi * s_)
    d = ziel - S
    if np.linalg.norm(d) > CA['_arm_len']('L') - 2e-4:
        ziel = S + d / np.linalg.norm(d) * (CA['_arm_len']('L') - 2e-4)
    p = aok_arm(p, 'L', ziel, (1 - w) * (ziel - S) / np.linalg.norm(ziel - S) + w * np.array([-0.1, 0.1, 1.0]), (0.0, -1.0, 0.0),
                (1.0, -0.3, -0.3))
    p['faustL'] = 0.0 if s_ > 0.0 else 1.0
    return p


def h3149_keys():
    def k(f, n):
        return 0.5 - 0.5 * math.cos(math.pi * f / n)
    keys = [(f, 'A' if f == 0 else 'U%d' % f, h3149_pose(k(f, 24), 0.0)) for f in range(0, 24, 4)]
    keys += [(f, {24: 'H', 72: 'O', 120: 'H2'}.get(f, 'T%d' % f), h3149_pose(1.0, 20.0 * k(f - 24, 48))) for f in range(24, 121, 8)]
    keys += [(120 + f, 'D%d' % (120 + f), h3149_pose(1.0 - k(f, 24), 0.0)) for f in range(4, 24, 4)]
    return timed(keys, 144)


_H3149, _H3149_KEYS = h3149_keys()
aok_mv('ex-one-handed-hang', _H3149,
       ('Hang an der Klimmzugstange im Obergriff schulterbreit, Arme gestreckt, Beine zusammen.',
        {'H': 'Die linke Hand hat sich gelöst und bleibt 20 cm vor der Stange bereit; der Körper hängt unter der rechten Hand.',
         'O': 'Hang rechts mit gestrecktem Arm, Schulter leicht nach unten gezogen; der Körper hat sich 20° um die Hand gedreht.',
         'H2': 'Körper wieder gerade.',
         'D132': 'Die linke Hand greift nach.'},
        'Beine zusammen, rechter Arm gestreckt.', 'Schwingen.'),
       seq_of(_H3149_KEYS), {'cam': [0.0, -4.2, 1.50], 'target': [0.0, 0.0, 1.25], 'lens': 34},
       props=G.klimmzugstange(0.0),
       soll={'A': {'ellbogenR': (0, 4)}, 'H': {'ellbogenR': (0, 4)}, 'O': {'ellbogenR': (0, 4)}})


# ---------- #3150 Ein Knie zur Brust ----------
# Rückenlage wie #3111, das linke Bein bleibt gestreckt liegen. Die rechte Ferse gleitet erst am Boden heran, dann schwenkt das
# Knie bis über die Brust (35 cm); beide Hände umfassen das Schienbein dicht unter dem Knie.
def h3150_pose(e):
    import numpy as np
    e = round(e, 4)
    p = h3111_becken(0.012 * e)
    H = np.array(joint(p, 'thighL'))
    p = aok_bein(p, 'L', [H[0] + 0.02, H[1] - math.sqrt((CX['_blen']('thighL') + CX['_blen']('shinL') - 2e-4) ** 2 - 0.0004 - (H[2] - 0.088) ** 2), 0.088], (0.0, 0.0, 1.0))
    H, w = np.array(joint(p, 'thighR')), math.radians(-1.0 + 149.0 * e)
    t = np.array([0.0, -math.cos(w), math.sin(w)])
    K = H + CX['_blen']('thighR') * t
    fz = 0.088 + 0.32 * e * e
    ab = math.asin(max(-0.97, (fz - K[2]) / CX['_blen']('shinR')))
    F = K + CX['_blen']('shinR') * np.array([0.0, -math.cos(ab), math.sin(ab)])
    p = aok_bein(p, 'R', F, K - H if e > 0.03 else (0.0, 0.0, 1.0), 25.0 * (1 - e))
    K, F = np.array(joint(p, 'shinR')), np.array(joint(p, 'footR'))
    s_ = (F - K) / np.linalg.norm(F - K)
    n = t - (t @ s_) * s_ if e > 0.03 else np.array([0.0, 0.0, 1.0])
    n /= np.linalg.norm(n)
    g = max(0.0, (e - 0.12) / 0.88)
    g = g * g * (3 - 2 * g)
    b = math.sin(math.pi * g)
    for sd, sx in (('L', 1), ('R', -1)):
        S = np.array(joint(p, 'upperarm' + sd))
        an = np.array([S[0] + sx * 0.10, S[1] - 0.56, 0.05])
        zu = K + (0.10 if sd == 'L' else 0.17) * s_ + 0.078 * n + np.array([sx * 0.035, 0.0, 0.0])
        ziel = (1 - g) * an + g * zu + np.array([sx * 0.10 * b, 0.0, 0.20 * b])
        finger = (1 - g) * np.array([sx * 0.12, -1.0, -0.05]) + g * np.array([-sx * 1.0, 0.0, 0.0]) + np.array([0, 0, 0.6 * b])
        flaeche = (1 - g) * np.array([0.0, 0.0, -1.0]) - g * n + np.array([-sx * 0.5 * b, 0, 0])
        p = aok_arm(p, sd, ziel, finger, flaeche, (sx * 1.0, 0.1, -0.15))
    return p


_H3150, _H3150_KEYS = mob_halten(h3150_pose)
aok_mv('ex-one-knee-to-chest', _H3150,
       ('Rückenlage auf der Matte, beide Beine gestreckt, Arme neben dem Körper.',
        {'U21': 'Das rechte Knie schwenkt zur Brust, beide Hände greifen zum Schienbein.',
         'O': 'Knie über der Brust (35 cm), Hände auf dem Schienbein dicht unter dem Knie; halten, Dehnung in Gesäß und unterem Rücken.',
         'D132': 'Langsam zurück, bis das Bein wieder gestreckt liegt.'},
        'Linkes Bein gestreckt am Boden, Kopf liegt.', 'Kopf hebt.'),
       seq_of(_H3150_KEYS), {'cam': [-3.2, -0.8, 0.75], 'target': [0.0, -0.05, 0.22], 'lens': 32},
       props=[G.matte((0.0, 0.0), 'y')], soll={'A': {'knieR': (0, 4), 'knieL': (0, 4)}, 'O': {'knieL': (0, 4)}})


# ---------- #3151 Open Book im Halbkniestand ----------
# Halbkniestand wie #3107, die Wand steht rechts. Der linke Arm schwenkt gestreckt waagrecht nach links hinten, der Brustkorb
# dreht 70° mit (Lende ein Drittel, Brust zwei Drittel), das Becken bleibt; der Blick folgt der Hand.
H3151_OBEN = ['upperchest', 'neck', 'head', 'clavL', 'clavR']


def h3151_pose(e):
    import numpy as np
    from ablauf_lib import turn
    e = round(e, 4)
    p = h3107_pose(0.0)
    w = 70.0 * e
    p = turn(turn(turn(p, ['spine'], w / 3, 'z'), ['chest'], 2 * w / 3, 'z'), H3151_OBEN, w, 'z')
    p = turn(p, ['head'], 12.0 * e, 'z')
    z = joint(h3107_pose(0.0), 'upperarmL')[2]
    lang = CX['_blen']('upperarmL') + CX['_blen']('forearmL') - 1e-4
    for sd, sx in (('L', 1), ('R', -1)):
        S = np.array(joint(p, 'upperarm' + sd))
        x0 = sx * 0.016                                               # Handflächen aneinander
        a = math.asin((x0 - joint(h3107_pose(0.0), 'upperarm' + sd)[0]) / lang)
        if sd == 'L':
            a += (math.radians(160.0) - a) * e
        dz = z - S[2]
        q = math.sqrt(lang * lang - dz * dz)
        d = np.array([math.sin(a) * q, -math.cos(a) * q, dz]) / lang
        h = np.array([math.sin(a * (sd == 'L') * e), -math.cos(a * (sd == 'L') * e), 0.0])
        p = aok_arm(p, sd, S + lang * d, h, (-sx * math.cos(a), -sx * math.sin(a), 0.0), (sx * 0.3, 0.0, -1.0), bis=0.0)
    return p


def h3151_keys():
    """Öffnen bis 2 s, Halten bis 3 s, Schließen bis 5 s."""
    def weich(f):
        return 0.5 - 0.5 * math.cos(math.pi * f / 48)
    keys = [(f, 'A' if f == 0 else 'U%d' % f, h3151_pose(weich(f))) for f in range(0, 48, 6)]
    keys += [(48, 'O', h3151_pose(1.0)), (72, 'O2', h3151_pose(1.0))]
    return timed(keys + [(72 + f, 'D%d' % (72 + f), h3151_pose(1 - weich(f))) for f in range(6, 48, 6)], 120)


_H3151, _H3151_KEYS = h3151_keys()
aok_mv('ex-open-book', _H3151,
       ('Halbkniestand mit der rechten Seite zur Wand: rechtes Knie auf der Matte, linker Fuß flach davor; beide Arme '
        'gestreckt auf Schulterhöhe nach vorn (101 cm), Handflächen aneinander.',
        {'U24': 'Der linke Arm schwenkt waagrecht nach links außen, Brustkorb und Blick folgen.',
         'O': 'Brustkorb 70° aufgedreht, linke Hand hinten links auf Schulterhöhe; kurz halten.',
         'D96': 'Im selben Bogen zurück, bis die Handflächen wieder aneinander liegen.'},
        'Becken, Knie, rechter Arm zeigt nach vorn.', 'Becken dreht mit.'),
       seq_of(_H3151_KEYS), {'cam': [1.0, -1.9, 2.55], 'target': [0.05, -0.05, 0.65], 'lens': 32, 'knoechel': (0.05, 0.03)},
       props=[G.matte((0.0, 0.0), 'y'), G.quader(-0.45, -0.35, -1.0, 1.0, 0.0, 2.0, '#5A6070')],
       soll={'A': {'knieL': (90, 4), 'ellbogenL': (0, 3), 'ellbogenR': (0, 3)}, 'O': {'ellbogenL': (0, 3), 'ellbogenR': (0, 3)},
             'Weg': {'hueftR': ('A', 'O', (0, 0, 0)), 'hueftL': ('A', 'O', (0, 0, 0))}})


# ---------- #3152 Lat-Dehnung über Kopf ----------
# Stand. Der rechte Arm schwenkt seitlich über den Kopf, die linke Hand fasst sein Handgelenk; der Oberkörper neigt sich 20°
# nach links (Lende, Brust, obere Brust), das Becken bleibt gerade.
def h3152_arm(p, sd, u, ziel, hand, flaeche, pole, bis=0.45, heben=8.0):
    """Arm vom Hängen (u = 0) seitlich in weitem Bogen nach oben (u = 1): Handpunkt auf ziel, Finger nach hand,
    Handfläche nach flaeche, Ellbogen Richtung pole; der Schultergürtel hebt um heben Grad mit."""
    import armdrehung as A
    import numpy as np
    from ablauf_lib import turn
    sx = 1 if sd == 'L' else -1
    p = turn(p, ['clav' + sd], -sx * heben * u, 'y')
    S = np.array(joint(p, 'upperarm' + sd))
    lang = CX['_blen']('upperarm' + sd) + CX['_blen']('forearm' + sd) + bis * CX['_blen']('hand' + sd)

    def winkel(v):
        """Winkel in der Körperebene von unten über außen (0 bis 360)."""
        return math.degrees(math.atan2(sx * v[0], -v[2])) % 360.0

    def richtung(w):
        w = math.radians(w)
        return np.array([sx * math.sin(w), 0.0, -math.cos(w)])
    d, h1, f1 = np.array(ziel, float) - S, A._norm(np.array(hand, float)), np.array(flaeche, float)
    r1 = math.hypot(d[0], d[2])
    a, h = 6.0 + (winkel(d) - 6.0) * u, 6.0 + (winkel(h1) - 6.0) * u
    v = max(0.0, (u - 0.45) / 0.55)
    v = v * v * (3 - 2 * v)
    r = (1 - v) * (lang - 0.004 - 0.03 * u) + v * r1
    G_ = S + r * richtung(a) + np.array([0.0, d[1] * u, 0.0])
    hh = A._norm(richtung(h) * math.hypot(h1[0], h1[2]) ** u + np.array([0.0, h1[1] * u, 0.0]))

    def grund(w):
        w = math.radians(w)
        return np.array([-sx * math.cos(w), 0.0, -math.sin(w)])
    b1 = A._norm(grund(winkel(h1)) - (grund(winkel(h1)) @ h1) * h1)
    dreh = A._winkel(b1, A._norm(f1 - (f1 @ h1) * h1), h1)          # Drehung um die Hand gegenüber dem reinen Schwenken
    if abs(dreh) > 90 and A._um(h1, dreh / 2, b1)[1] > 0:
        dreh -= math.copysign(360.0, dreh)                           # unterwegs zeigt die Handfläche nach vorn, nicht nach hinten
    f = A._um(hh, dreh * u, A._norm(grund(h) - (grund(h) @ hh) * hh))
    pol = (1 - u) * np.array([0.2 * sx, 1.0, 0.0]) + u * np.array(pole, float)
    return aok_arm(p, sd, G_, hh, f, pol, bis=bis)


def h3152_frei(p):
    """Abstand der Arme zur Helmmitte in cm: {Glied: Abstand}; unter 20 berühren sie den Helm."""
    import numpy as np
    from ablauf_lib import carried
    r, c = fk(p, ROOT0), np.array(carried(p, 'head', H3117_HELM))
    out = {}
    for b in ('upperarmL', 'forearmL', 'handL', 'upperarmR', 'forearmR', 'handR'):
        a, z = (np.array(x) for x in r[b])
        t = min(1.0, max(0.0, (c - a) @ (z - a) / ((z - a) @ (z - a))))
        out[b] = round(100 * float(np.linalg.norm(c - a - t * (z - a))), 1)
    return out


def h3152_pose(e, w=(0.18, 0.16, 0.40), kopf=12.0):
    import numpy as np
    from ablauf_lib import turn
    e = round(e, 4)
    p = SR['srh_stand']()
    for i in range(3):
        p = turn(p, H3123_OBEN[i:], (8.0, 7.0, 5.0)[i] * e, 'y')
    p = turn(p, ['neck', 'head'], -kopf * e, 'y')
    S = np.array(joint(p, 'upperarmR'))
    W = S + np.array(w)                           # rechtes Handgelenk über dem Kopf
    p = h3152_arm(p, 'R', e, W, (0.75, 0.0, 0.66), (0.4, -0.7, -0.45), (-1.0, 0.2, 0.2), bis=0.0)
    g = min(1.0, e / 0.98)
    F = np.array(fk(p, ROOT0)['forearmR'])
    d = (F[1] - F[0]) / np.linalg.norm(F[1] - F[0])
    ziel = W + np.array([0.02, -0.02, 0.0]) if e < 1 else F[1] - 0.02 * d + np.array([0.03, -0.02, 0.0])
    p = h3152_arm(p, 'L', g, ziel, (-0.85, -0.1, 0.5), (-0.4, 0.75, -0.5), (1.0, 0.1, 0.1))
    p['faustL'] = 0.7 * max(0.0, 2 * e - 1)
    return p

_H3152, _H3152_KEYS = mob_halten(h3152_pose)
aok_mv('ex-overhead-lat', _H3152,
       ('Stand, Füße hüftbreit, Knie locker, Rumpf aufrecht, Arme neben dem Körper.',
        {'U21': 'Der rechte Arm schwenkt seitlich über den Kopf, die linke Hand kommt von links und fasst das rechte Handgelenk.',
         'O': 'Oberkörper 20° nach links geneigt, die linke Hand zieht am rechten Handgelenk; halten, Dehnung rechts am Rücken.',
         'D132': 'Oberkörper richtet sich auf, beide Arme gehen im Bogen zurück.'},
        'Becken gerade.', 'Vorbeugen.'),
       seq_of(_H3152_KEYS), {'cam': [0.0, -3.9, 1.4], 'target': [0.0, 0.0, 1.08], 'lens': 40})


# ---------- #3153 Überkopf-Dehnung ----------
# Stand. Beide Arme gehen seitlich über den Kopf, die Finger liegen ineinander, Handflächen zur Decke; die Hände stehen etwas
# hinter dem Kopf. Der Helm hält die Ellbogen auseinander.
def h3153_pose(e, w=(0.115, 0.10, 0.46)):
    import numpy as np
    e = round(e, 4)
    p = SR['srh_stand']()
    y0, z0 = joint(p, 'upperarmL')[1:]
    for sd, sx in (('L', 1), ('R', -1)):
        W = np.array([sx * w[0], y0 + w[1] + (0.012 if sd == 'L' else 0.0), z0 + w[2]])
        p = h3152_arm(p, sd, e, W, (-sx * 0.95, 0.0, 0.25), (0.0, 0.0, 1.0), (sx * 1.0, 0.25, 0.1), bis=0.0, heben=14.0)
    return p

_H3153, _H3153_KEYS = mob_halten(h3153_pose)
aok_mv('ex-overhead-stretch', _H3153,
       ('Stand, Füße hüftbreit, Knie locker, Rumpf aufrecht, Arme neben dem Körper.',
        {'U21': 'Beide Arme gehen seitlich im Bogen über den Kopf, die Finger greifen ineinander.',
         'O': 'Hände verschränkt über und etwas hinter dem Kopf, Handflächen zur Decke; halten, Dehnung in Schultern und Brust.',
         'D132': 'Hände lösen sich, die Arme gehen im Bogen zurück.'},
        'Rumpf.', 'Hohlkreuz.'),
       seq_of(_H3153_KEYS), {'cam': [-3.7, -1.2, 1.5], 'target': [0.0, 0.0, 1.05], 'lens': 40})


# ---------- #3154 Trizepsdehnung über Kopf ----------
# Stand. Der rechte Oberarm schwenkt seitlich nach oben, der Unterarm klappt dabei nach hinten unten, bis die Hand am oberen
# Rücken liegt; die linke Hand fasst über den Kopf den Ellbogen und zieht ihn 5 cm nach hinten.
def h3154_rahmen(u, zug, beta, innen):
    """Rahmen des rechten Arms (Zeilen): Richtung des Oberarms, Beugerichtung des Unterarms, Beugeachse. u = 0 hängt,
    u = 1 zeigt nach oben (innen Grad über die Senkrechte), der Ellbogen steht zug Meter weiter hinten. Der Oberarm dreht
    dabei nach außen: Beugerichtung zuerst nach vorn, auf halber Höhe nach oben, am Ende nach hinten innen (beta)."""
    import numpy as np
    a, b = math.radians(6.0 + (174.0 + innen) * u), math.radians(-90.0 + (beta + 90.0) * u * u * (3 - 2 * u))
    o = np.array([-math.sin(a), math.tan(math.asin(zug / CX['_blen']('upperarmR'))), -math.cos(a)])
    o /= np.linalg.norm(o)
    m = math.cos(b) * np.array([-math.cos(a), 0.0, math.sin(a)]) + math.sin(b) * np.array([0.0, 1.0, 0.0])
    m -= (m @ o) * o
    m /= np.linalg.norm(m)
    return np.array([o, m, np.cross(o, m)])


def h3154_hand(rahmen, finger, flaeche):
    """Handlage im Rahmen des Arms (Spalten: Finger, Handfläche, quer)."""
    import armdrehung as A
    import numpy as np
    h = A._norm(np.array(finger, float))
    f = A._norm(np.array(flaeche, float) - (np.array(flaeche, float) @ h) * h)
    return rahmen @ np.array([h, f, np.cross(h, f)]).T


def h3154_rechts(p, u, zug, beta=60.0, beuge=146.0, innen=-10.0, finger=(0.25, -0.4, -1.0)):
    """Rechter Arm vom Hängen (u = 0) bis zur Hand am oberen Rücken (u = 1); die Hand dreht gleichmäßig mit."""
    import armdrehung as A
    import numpy as np
    from ablauf_lib import turn
    p = turn(p, ['clavR'], 10.0 * u, 'y')
    S = np.array(joint(p, 'upperarmR'))
    F = h3154_rahmen(u, zug, beta, innen)
    v = max(0.0, (u - 0.25) / 0.75)
    s = v * v * (3 - 2 * v)
    f = math.radians(4.0 + (beuge - 4.0) * s)
    E = S + CX['_blen']('upperarmR') * F[0]
    W = E + CX['_blen']('forearmR') * (math.cos(f) * F[0] + math.sin(f) * F[1])
    q0 = h3154_hand(h3154_rahmen(0.0, 0.0, beta, innen), (-0.1, 0.0, -1.0), (1.0, 0.2, 0.0))
    q1 = h3154_hand(h3154_rahmen(1.0, 0.0, beta, innen), finger, (0.0, -1.0, 0.0))
    R = q1 @ q0.T                                                    # eine Drehung um eine feste Achse
    w = math.degrees(math.acos(max(-1.0, min(1.0, (np.trace(R) - 1) / 2))))
    achse = np.array([R[2, 1] - R[1, 2], R[0, 2] - R[2, 0], R[1, 0] - R[0, 1]])
    H = F.T @ np.array([A._um(achse / np.linalg.norm(achse), w * s, q0[:, i]) for i in range(3)]).T
    pol = E - S - ((E - S) @ (W - S)) / ((W - S) @ (W - S)) * (W - S)
    return aok_arm(p, 'R', W, H[:, 0], H[:, 1], pol, bis=0.0)


def h3154_pose(e, beta=60.0, beuge=146.0, innen=-10.0, legen=(0.015, 0.01, 0.027), kopf=14.0):
    import numpy as np
    from ablauf_lib import turn
    e = round(e, 4)
    p = turn(SR['srh_stand'](), ['neck', 'head'], kopf * e, 'x')
    u, y = min(1.0, e / 0.8), 0.05 * max(0.0, (e - 0.8) / 0.2)
    p = h3154_rechts(p, u, 0.08 * u + y, beta, beuge, innen)
    E = np.array(joint(h3154_rechts(p, 1.0, 0.08 + y, beta, beuge, innen), 'forearmR'))
    p = h3152_arm(p, 'L', e, E + np.array(legen), (-0.92, 0.0, -0.4), (-0.4, 0.0, -0.92), (1.0, 0.8, 0.3), heben=12.0)
    p['faustL'] = 0.45 * max(0.0, 2 * e - 1)
    return p


_H3154, _H3154_KEYS = mob_halten(h3154_pose)
aok_mv('ex-overhead-triceps', _H3154,
       ('Stand, Füße hüftbreit, Knie locker, Rumpf aufrecht, Arme neben dem Körper.',
        {'U21': 'Der rechte Ellbogen geht seitlich nach oben, der Unterarm klappt hinter den Rücken; die linke Hand kommt an den Ellbogen.',
         'O': 'Rechter Ellbogen oben, rechte Hand am oberen Rücken, linke Hand zieht den Ellbogen 5 cm nach hinten; halten, Dehnung im Trizeps.',
         'D132': 'Linke Hand lässt los, beide Arme gehen zurück.'},
        'Rumpf und Becken.', 'Hohlkreuz.'),
       seq_of(_H3154_KEYS), {'cam': [-2.65, 2.65, 1.5], 'target': [0.0, 0.0, 1.05], 'lens': 40})


# ---------- #3155 Beckenkippen in die Brücke ----------
# Rückenlage, Füße flach. Erst rollt nur das Becken ein (8°, die Lende liegt auf), dann folgen Lende, Brust und obere Brust
# nacheinander, bis die Hüftgelenke 30 cm hoch sind; zurück in umgekehrter Reihenfolge. Schultern, Arme und Füße bleiben am Platz.
H3155_ROLLE = (('root', 0.0, 1.0), ('spine', 0.18, 0.95), ('chest', 0.42, 0.85), ('upperchest', 0.65, 0.42))


def h3155_rumpf(u, w):
    """u = 0 bis 1: Becken einrollen, 1 bis 2: hochrollen; w = Winkel des Rumpfs oben. Die Schultern bleiben liegen."""
    from ablauf_lib import turn
    p = KF['supine'](0.0)
    s0 = joint(p, 'upperarmR')
    kipp, t = 8.0 * min(1.0, u), max(0.0, u - 1.0)
    for n, ab, teil in H3155_ROLLE:
        v = min(1.0, max(0.0, (t - ab) / (1.0 - ab)))
        v = v * v * (3 - 2 * v) if ab else t
        a = kipp + (w * teil - 8.0) * v if n == 'root' else (0.4 * kipp * (1 - v) if n == 'spine' else 0.0) + w * teil * v
        p = turn(p, [n], -a, 'x')
    s1 = joint(p, 'upperarmR')
    return dict(p, dy=p['dy'] + s0[1] - s1[1], dz=p['dz'] + s0[2] - s1[2])


H3155_W = _bis(lambda w: joint(h3155_rumpf(2.0, w), 'thighR')[2] - 0.30, 10.0, 50.0)


def h3155_pose(u):
    p = h3155_rumpf(round(u, 4), H3155_W)
    H = joint(KF['supine'](0.0), 'thighR')
    t, s_ = CX['_blen']('thighR'), CX['_blen']('shinR')
    weit = _bis(lambda y: y - math.sqrt(max(0.0, t * t + s_ * s_ - (0.088 - H[2]) ** 2)), 0.1, 0.8)      # Knie 90° in der Ausgangslage
    for sd, sx in (('L', 1), ('R', -1)):
        p = aok_bein(p, sd, (sx * 0.10, H[1] - weit, 0.088), (0.0, -0.4, 1.0))
        p = mob_fuss(p, sd, [sx * 0.05, -1.0, -0.15], [0.0, 0.0, -1.0])
        S = joint(p, 'upperarm' + sd)
        lang = CX['_blen']('upperarm' + sd) + CX['_blen']('forearm' + sd) - 1e-4
        h = (S[2] - 0.035) / lang
        d = [sx * 0.16, -math.sqrt(1 - h * h - 0.16 ** 2), -h]
        p = aok_arm(p, sd, [S[i] + lang * d[i] for i in range(3)], (sx * 0.12, -1.0, -0.05), (0.0, 0.0, -1.0), (sx * 1.0, 0.0, 0.2), bis=0.0)
    return p


def h3155_keys():
    """Einrollen 1 s, hochrollen 1,5 s, halten 0,5 s, abrollen 3 s."""
    def weich(x):
        return 0.5 - 0.5 * math.cos(math.pi * x)
    keys = [(f, 'A' if f == 0 else 'K%d' % f, h3155_pose(weich(f / 24))) for f in range(0, 24, 6)]
    keys += [(f, 'U%d' % f, h3155_pose(1.0 + weich((f - 24) / 36))) for f in range(24, 60, 4)]
    keys += [(60, 'O', h3155_pose(2.0)), (72, 'O2', h3155_pose(2.0))]
    keys += [(f, 'D%d' % f, h3155_pose(1.0 + weich((124 - f) / 52))) for f in range(77, 125, 6)]
    keys += [(f, 'D%d' % f, h3155_pose(weich((144 - f) / 20))) for f in range(129, 144, 5)]
    return timed(keys, 144)


_H3155, _H3155_KEYS = h3155_keys()
aok_mv('ex-pelvic-tilt-into-bridge', _H3155,
       ('Rückenlage auf der Matte, Knie 90°, Füße flach hüftbreit, Arme neben dem Körper.',
        {'U24': 'Zuerst rollt nur das Becken ein, die Lendenwirbelsäule liegt am Boden.',
         'O': 'Wirbel für Wirbel hochgerollt, bis die Hüfte 30 cm hoch ist, Knie, Hüfte und Schultern auf einer Linie.',
         'D101': 'Langsam abrollen, vom oberen Rücken bis zum Becken.'},
        'Füße und Schultern am Boden.', 'Hohlkreuz oben.'),
       seq_of(_H3155_KEYS), {'cam': [-3.1, -0.5, 0.60], 'target': [0.0, -0.5, 0.25], 'lens': 38},
       props=[G.matte((0.0, -0.45), 'y')],
       soll={'A': {'knieR': (90, 3), 'knieL': (90, 3)}, 'O': {'hueftR': (None, None, 30)}, 'Weg': {'schulterR': ('A', 'O', (0, 0, 0))}})


# ---------- #3156 Faszienrolle Wadenbeinmuskulatur ----------
# Stütz rücklings wie #3060, Becken nach rechts gerollt, das rechte Bein liegt gestreckt mit der Außenseite des Unterschenkels
# auf der Rolle, der linke Fuß steht. Der Körper schiebt sich 46 cm nach hinten; die Rolle rollt halb so weit mit und wandert
# so 23 cm von unter dem Knie bis über den Außenknöchel.
H3156_WEG, H3156_X = 0.46, -0.15


def h3156_pose(e):
    import numpy as np
    from ablauf_lib import turn
    e = round(e, 4)
    y = H3156_WEG * (e - 0.5)
    haende = {'L': np.array([0.21, 0.48, 0.033]), 'R': np.array([-0.25, 0.48, 0.033])}
    arm = CX['_blen']('upperarmR') + CX['_blen']('forearmR') - 2e-4

    def rumpf(lean):
        p = CX['body']((0.0, y, 0.215), lean, head=-10.0)
        return turn(turn(p, ['root'], -24.0, 'y'), ['spine'], -10.0, 'y')
    p = rumpf(_bis(lambda x: max(np.linalg.norm(np.array(joint(rumpf(x), 'upperarm' + sd)) - haende[sd]) for sd in 'LR') - arm, -75.0, -15.0))
    ry = y - 0.55 - 0.5 * H3156_WEG * e
    H = np.array(joint(p, 'thighR'))
    z = 2 * CSM_R + 0.048 - 0.012 * e                               # Mitte des Unterschenkels über der Rolle
    v = np.array([H3156_X - H[0], ry - H[1], z - H[2]])
    p = aok_bein(p, 'R', H + 0.8495 * v / np.linalg.norm(v), (-1.0, 0.0, 0.25), 15.0)
    p = aok_bein(p, 'L', (0.17, -0.56, 0.088), (0.25, -0.3, 1.0))
    p = mob_fuss(p, 'L', [0.15, -1.0, -0.15], [0.0, -0.15, -1.0])
    for sd, sx in (('L', 1), ('R', -1)):
        p = aok_arm(p, sd, haende[sd], (sx * 0.35, 1.0, -0.10), (0.0, 0.0, -1.0), (sx * 0.3, 1.0, 0.0), bis=0.0)
    w = ry / CSM_R
    pts = {'RO': (H3156_X, ry, CSM_R)}
    for k in range(6):
        a = w + k * math.pi / 3
        pts['R%d' % k] = (H3156_X, ry - CSM_R * math.sin(a), CSM_R + CSM_R * math.cos(a))
    for n, q in pts.items():
        p.update({n + c: round(float(q[i]), 4) for i, c in enumerate('xyz')})
    return p


_H3156, _H3156_KEYS = _updown(h3156_pose, 48, 0, 48)
aok_mv('ex-peroneals-smr', _H3156,
       ('Stütz rücklings, Hände hinter dem Körper, Becken nach rechts gerollt; die Außenseite des rechten Unterschenkels liegt '
        'knapp unter dem Knie auf der Faszienrolle, der linke Fuß steht daneben.',
        {'O': 'Der Körper schiebt sich nach hinten, die Rolle wandert bis über den Außenknöchel.',
         'D77': 'Zurück, bis die Rolle wieder unter dem Knie liegt.'},
        'Rumpf fest, Hände und linker Fuß am Platz, rechtes Bein gestreckt.', 'Rollen über Gelenke oder Knochen.'),
       seq_of(_H3156_KEYS), {'cam': [-2.8, -1.5, 0.75], 'target': [0.0, -0.25, 0.30], 'lens': 36},
       props=[G.matte((0.0, -0.15), laengs='y')] + csm_rolle(), ground='clamp',
       soll={'A': {'knieR': (0, 8), 'ellbogenR': (8, 9), 'ellbogenL': (8, 9)}, 'O': {'knieR': (0, 8), 'ellbogenR': (8, 9), 'ellbogenL': (8, 9)},
             'Weg': {'hueftR': ('A', 'O', (0, -46, 0)), 'knoechelL': ('A', 'O', (0, 0, 0))}})


# ---------- #3157 Dehnung der Wadenbeinmuskulatur ----------
# Sitz wie #3042, rechtes Sprunggelenk auf dem linken Knie. Die rechte Hand liegt auf dem Rist und um die Außenkante des
# Vorfußes; sie dreht die Sohle 30° nach oben (Supination) und streckt den Fuß 10°. Die linke Hand hält den Unterschenkel.
def h3157_pose(e):
    import numpy as np
    from ablauf_lib import turn_about
    from lib import _matrix
    e = round(e, 4)
    p = akr_sitz()
    m = np.array(_matrix('shinR', p['shinR']))
    k = fk(p, ROOT0)['footR']
    lang = np.array(k[1]) - np.array(k[0])
    p = turn_about(p, ['footR'], list(lang), H3157_SINN[0] * 30.0 * e)
    p = turn_about(p, ['footR'], [float(x) for x in m[:, 0]], H3157_SINN[1] * 10.0 * e)
    k = fk(p, ROOT0)['footR']
    F, Z = np.array(k[0]), np.array(k[1])
    zehen = (Z - F) / np.linalg.norm(Z - F)
    f0, f1 = np.array(_matrix('footR', 0.0)), np.array(_matrix('footR', p['footR']))
    R = f1 @ f0.T
    sohle, aussen = R @ np.array([0, 0, -1.0]), R @ np.array([-1.0, 0, 0])        # Richtungen des Fußes aus der Ruhelage
    sohle = sohle - (sohle @ zehen) * zehen
    sohle /= np.linalg.norm(sohle)
    KR = np.array(joint(p, 'shinR'))                          # linke Hand weiter zum Knie, damit der Fuß frei bleibt
    s_ = (F - KR) / np.linalg.norm(F - KR)
    oben = np.array([0.0, 0.0, 1.0]) - s_[2] * s_
    p = aok_arm(p, 'L', KR + 0.60 * (F - KR) + 0.058 * oben, -0.45 * s_ + np.array([0.0, -1.0, -0.2]), -oben, (1.0, 0.5, -0.3))
    return aok_arm(p, 'R', F + 0.115 * zehen - 0.046 * sohle + 0.012 * aussen, aussen + 0.25 * zehen + 0.15 * sohle, sohle, (-1.0, 0.3, -0.5))


H3157_SINN = (1.0, 1.0)
_H3157, _H3157_KEYS = mob_halten(h3157_pose)
aok_mv('ex-peroneals-stretch', _H3157,
       ('Aufrechter Sitz auf dem Stuhl, linker Fuß flach; das rechte Sprunggelenk liegt auf dem linken Knie. Linke Hand hält den '
        'Unterschenkel, rechte Hand den Vorfuß.',
        {'U21': 'Die rechte Hand dreht die Fußsohle nach innen oben und zieht die Zehen leicht nach unten.',
         'O': 'Sohle 30° gedreht; halten, Dehnung außen am Unterschenkel.',
         'D132': 'Langsam zurück in die Ausgangsposition.'},
        'Unterschenkel, Knie, Rumpf.', 'Ruckartig ziehen.'),
       seq_of(_H3157_KEYS), {'cam': [1.75, -1.95, 1.05], 'target': [0.02, -0.18, 0.72], 'lens': 54},
       props=G.stuhl_vorn((0.0, 0.17)), soll={'A': {'knieL': (90, 4), 'rumpf': (4, 4)}, 'O': {'knieL': (90, 4), 'rumpf': (4, 4)}})


# ---------- #3158 Tauben-Pose ----------
# Aus dem Vierfüßlerstand gleitet das rechte Knie nach hinten, bis das Bein liegt. Das linke Bein schwingt unter dem Körper
# nach vorn, der Unterschenkel legt sich quer vor das Becken: Knie links außen, Sprunggelenk vor der rechten Hüfte. Die Hüfte
# sinkt von 50 auf 20 cm, der Rumpf auf die Unterarme (Ellbogen unter den Schultern).
H3158_ENDE = (0.20, (-0.07, -0.23, 0.060), 0.060)                          # Hüfte, linkes Sprunggelenk, linkes Knie


def h3158_mitte(a, b, t):
    """Fußlage zwischen a und b auf dem kürzesten Weg."""
    import numpy as np
    from ablauf_lib import turn_about
    from lib import _matrix
    R = np.array(_matrix('footL', b)) @ np.array(_matrix('footL', a)).T
    w = math.degrees(math.acos(max(-1.0, min(1.0, (np.trace(R) - 1) / 2))))
    achse = [R[2, 1] - R[1, 2], R[0, 2] - R[2, 0], R[1, 0] - R[0, 1]]
    return b if w < 0.1 or t >= 1 else turn_about({'footL': a}, ['footL'], achse, w * t)['footL']


def h3158_pose(e):
    import numpy as np
    from lib import torso
    e = round(e, 4)
    ober, unter, fuss_l = CX['_blen']('thighL'), CX['_blen']('shinL'), np.array(H3158_ENDE[1])
    g = min(1.0, e / 0.75)
    g = g * g * (3 - 2 * g)
    hz = 0.05 + ober - 2e-4 + (H3158_ENDE[0] - 0.05 - ober) * e ** 1.6
    schulter = CX['_blen']('upperarmL') + 0.066

    def rumpf(lean, z):
        w = [lean, lean - 1.0 * e, lean + 2.0 * e, lean + 4.0 * e, lean + 5.0, lean + 12.0 + 6.0 * e]
        t = dict(torso(w[0], spine=w[1], chest=w[2], head=w[5]), upperchest=w[3], neck=w[4], dx=0.0, dy=0.0, dz=0.0)
        m = [(joint(t, 'thighL')[i] + joint(t, 'thighR')[i]) / 2 for i in range(3)]
        return dict(t, dx=-m[0], dy=-m[1], dz=z - m[2])
    ende = _bis(lambda x: schulter - joint(rumpf(x, hz if e == 1 else H3158_ENDE[0]), 'upperarmL')[2], 50.0, 100.0)
    p = rumpf(81.0 + (ende - 81.0) * e, hz)
    H = np.array(joint(p, 'thighR'))                                        # rechts: Knie gleitet am Boden nach hinten
    ky = math.sqrt(max(0.0, ober ** 2 - (H[2] - 0.05) ** 2))
    K = np.array([H[0], H[1] + ky, 0.05])
    p['thighR'] = dir_to('thighR', K - H)
    p['shinR'] = dir_to('shinR', [0.0, 1.0, 0.0])
    p = mob_fuss(p, 'R', [0.0, 1.0, -0.12], [0.0, 0.0, 1.0])
    H = np.array(joint(p, 'thighL'))
    a0 = np.array([0.09, unter, 0.05])
    A_ = a0 + g * (fuss_l - a0) + np.array([0.03 * math.sin(math.pi * g), 0.0, 0.16 * math.sin(math.pi * g)])
    n = (A_ - H) / np.linalg.norm(A_ - H)                                    # Knie auf dem Kreis um Hüfte – Sprunggelenk
    vor = np.array([1.2 * g, -1.0, 0.0])
    ab = np.array([0.0, 0.0, -1.0])
    pole = (1 - g) * np.array([0.0, -1.0, -1.0]) + g * vor

    def knie(k):
        q = aok_bein(p, 'L', A_, pole + k * ab, 80.0 - 45.0 * g)
        return q, joint(q, 'shinL')[2]
    k = 0.0
    kz = H3158_ENDE[2] + 0.04 * math.sin(math.pi * g)                         # unterwegs streift das Knie den Boden nicht
    if knie(0.0)[1] < kz or e == 1.0:
        k = _bis(lambda x: kz - knie(x)[1], -3.0, 3.0)
    p = knie(k)[0]
    f = max(0.0, min(1.0, (e - 0.2) / 0.4))                                            # der Fuß dreht unterwegs auf die Außenkante
    if f:
        s_ = np.array(joint(p, 'footL')) - np.array(joint(p, 'shinL'))
        s_ /= np.linalg.norm(s_)
        vorn = np.array([s_[1], -s_[0], 0.0])
        vorn = vorn if vorn[1] < 0 else -vorn
        z = p['footL']
        q = mob_fuss(p, 'L', 0.75 * s_ + 0.65 * vorn + np.array([0, 0, -0.03]), 0.65 * s_ - 0.75 * vorn)
        p['footL'] = h3158_mitte(z, q['footL'], f)
    for sd, sx in (('L', 1), ('R', -1)):
        S = np.array(joint(p, 'upperarm' + sd))
        h0 = np.array([sx * 0.165, -0.46, 0.033])
        S1 = np.array(joint(rumpf(ende, H3158_ENDE[0]), 'upperarm' + sd))
        h1 = np.array([sx * 0.17, S1[1] - CX['_blen']('forearm' + sd) + 0.004, 0.045])
        W = h0 + e * (h1 - h0) + np.array([0.0, 0.0, 0.03 * math.sin(math.pi * e)])
        p = aok_arm(p, sd, W, (0.0, -1.0, -0.12 + 0.02 * e), (0.0, 0.0, -1.0), (sx * 0.25 * (1 - e), 0.6, -1.0 * e), bis=0.0)
    return p


_H3158, _H3158_KEYS = mob_halten(h3158_pose)
aok_mv('ex-pigeonpose', _H3158,
       ('Vierfüßlerstand auf der Matte: Hände unter den Schultern, Knie unter den Hüften.',
        {'U21': 'Das linke Knie schwingt nach vorn außen, das rechte Bein gleitet gestreckt nach hinten.',
         'O': 'Linker Unterschenkel liegt quer vor dem Becken, Hüfte 20 cm hoch, Oberkörper auf den Unterarmen; halten, Dehnung im '
              'linken Gesäß.',
         'D132': 'Langsam zurück in den Vierfüßlerstand.'},
        'Becken gerade.', 'Becken kippt zur Seite.'),
       seq_of(_H3158_KEYS), {'cam': [2.2, -2.5, 1.10], 'target': [0.0, 0.0, 0.30], 'lens': 34, 'knoechel': (0.05, 0.03)},
       props=[G.matte((0.0, 0.0), 'y')], ground='clamp',
       soll={'A': {'hueftR': (None, None, 50)}, 'O': {'hueftR': (None, None, 20), 'knieR': (20, 6), 'becken_quer': (0, 3)}})


# ---------- #3159 Piriformis-Faszienrolle ----------
# Wie #3092, Körper 20° zur rechten Seite gekippt, Gewicht auf der rechten Gesäßhälfte. Der Körper schiebt sich 16 cm nach
# hinten, die Rolle rollt 8 cm mit und wandert so 8 cm von der Gesäßmitte zur Hüfte.
H3159_X = -0.06


def h3159_pose(e):
    import numpy as np
    from lib import tilt
    e = round(e, 4)
    y = 0.06 + 0.16 * e
    p = tilt(CX['body']((0.0, y, 0.232), FRG_LEAN, head=-12.0), gy=-20.0)
    m = [(joint(p, 'thighL')[i] + joint(p, 'thighR')[i]) / 2 for i in range(3)]
    p = dict(p, dx=p.get('dx', 0.0) - m[0], dy=p['dy'] + y - m[1], dz=p['dz'] + 0.232 - m[2])
    p = aok_bein(p, 'L', (0.12, FRG_FUSS, 0.088), (0.0, -0.3, 1.0))
    p = mob_fuss(p, 'L', [0.05, -1.0, -0.15], [0.0, -0.15, -1.0])
    H, K = np.array(joint(p, 'thighL')), np.array(joint(p, 'shinL'))
    t = (K - H) / np.linalg.norm(K - H)
    oben = np.cross([1.0, 0, 0], t)
    oben = oben if oben[2] > 0 else -oben
    p = aok_bein(p, 'R', K - 0.045 * t + 0.105 * oben + np.array([0.035, 0, 0]), (-1.0, -0.35, 0.10), 10.0)
    for sd, sx in (('L', 1), ('R', -1)):
        S = joint(p, 'upperarm' + sd)
        p = aok_arm(p, sd, (sx * 0.24 - 0.09, FRG_HAND + 0.02, 0.033), (sx * 0.35, 1.0, -0.10), (0.0, 0.0, -1.0),
                    (sx * 0.5, 1.0, 0.0), bis=0.0)
    ry = 0.10 + 0.08 * e
    pts = {'RO': (H3159_X, ry, CSM_R)}
    for k in range(6):
        a = ry / CSM_R + k * math.pi / 3
        pts['R%d' % k] = (H3159_X, ry - CSM_R * math.sin(a), CSM_R + CSM_R * math.cos(a))
    for n, v in pts.items():
        p.update({n + c: round(float(v[i]), 4) for i, c in enumerate('xyz')})
    return p


_H3159, _H3159_KEYS = _updown(h3159_pose, 48, 0, 48)
aok_mv('ex-piriformis-smr', _H3159,
       ('Sitz auf der quer liegenden Faszienrolle, Körper 20° nach rechts gekippt, Hände hinter dem Körper auf der Matte; linker '
        'Fuß flach, rechtes Sprunggelenk auf dem linken Knie, Gewicht auf der rechten Gesäßhälfte.',
        {'O': 'Der Körper schiebt sich ein kleines Stück nach hinten, die Rolle wandert 8 cm zur Hüfte.',
         'D77': 'Zurück, bis die Rolle wieder unter der Gesäßmitte liegt.'},
        'Rumpf fest, Hände und linker Fuß am Platz.', 'Rollen über Gelenke oder Knochen.'),
       seq_of(_H3159_KEYS), {'cam': [-2.6, -1.5, 0.80], 'target': [0.0, 0.05, 0.38], 'lens': 38},
       props=[G.matte((0.0, 0.0), laengs='y')] + csm_rolle(), ground='clamp',
       soll={'Weg': {'hueftR': ('A', 'O', (0, -16, 0)), 'knoechelL': ('A', 'O', (0, 0, 0))}})


# ---------- #3160 Plantarflexions-Dehnung mit Widerstandsband ----------
# Sitz, rechtes Bein gestreckt auf der Ferse. Das Band liegt über dem Fußrücken, läuft beidseits unter die Ferse und von dort zu
# den Händen: So zieht es die Ferse zum Körper und die Zehen nach unten. Die Hände gehen mit, das Band bleibt gespannt.
H3160_BAND = {'RL': (-0.068, -0.045, 0.062), 'RR': (-0.142, -0.045, 0.050),       # Fußrücken innen und außen (Ruhepose)
              'KL': (-0.066, 0.035, 0.022), 'KR': (-0.128, 0.035, 0.022),         # unter dem Knöchel
              'FL': (-0.076, 0.070, 0.000), 'FR': (-0.114, 0.070, 0.000)}         # unter der Ferse


def h3160_pose(e):
    import numpy as np
    from ablauf_lib import carried
    e = round(e, 4)
    p = CX['body']((0.0, 0.0, 0.105), -4.0, head=8.0)
    H = joint(p, 'thighL')
    p = aok_bein(p, 'L', [H[0] + 0.05, H[1] - 0.44, 0.088], (0.15, -0.3, 1.0))
    p = mob_fuss(p, 'L', [0.10, -1.0, -0.15], [0.0, 0.0, -1.0])
    H = np.array(joint(p, 'thighR'))
    p = aok_bein(p, 'R', [H[0] - 0.03, H[1] - math.sqrt(CBS_BEIN_L ** 2 - 0.0009 - (H[2] - 0.078) ** 2), 0.078], (0.0, 0.0, 1.0))
    w = math.radians(82.0 - 45.0 * e)                       # Zehen über der Waagrechten
    p = mob_fuss(p, 'R', [-0.10, -math.cos(w), math.sin(w)], [0.0, -math.sin(w), -math.cos(w)])
    for n, r in H3160_BAND.items():
        for c, v in zip('xyz', carried(p, 'footR', r)):
            p[n + c] = round(float(v), 4)
    for sd, sx in (('L', 1), ('R', -1)):
        g = np.array([-0.09 + sx * 0.155, -0.30 + 0.09 * e, 0.27 + 0.02 * e])
        d = np.array([p['F%s%s' % (sd, c)] for c in 'xyz']) - g
        d /= np.linalg.norm(d)
        p = aok_arm(p, sd, g, d + np.array([0.0, 0.0, 0.25]), (-sx * 1.0, 0.0, 0.0), (sx * 0.5, 1.0, -0.2))
        p['faust' + sd] = 1.0
    return p


def h3160_props():
    from lib import _skeleton
    farbe, out = SR['BFB_BAND'], []
    for a, b in (('RL', 'RR'), ('RL', 'KL'), ('KL', 'FL'), ('FL', 'FR'), ('FR', 'KR'), ('KR', 'RR')):
        out.append(dict(G.rohr('p:' + a, 'p:' + b, 0.008, farbe), frei=True))
    for sd in 'LR':
        h0, u, q = griffseite._griffachse(sd)
        m = h0 + 0.45 * (_skeleton()['hand' + sd]['tail'] - h0)
        out.append(G.rohr(on('hand' + sd, [float(v) for v in m - 0.055 * q]), on('hand' + sd, [float(v) for v in m + 0.055 * q]),
                          0.012, farbe))
        out.append(dict(G.rohr(on('hand' + sd, [float(v) for v in m]), 'p:F' + sd, 0.008, farbe), frei=True))
    return out


_H3160, _H3160_KEYS = aok_halten(h3160_pose)
aok_mv('ex-plantarflexion-stretch-with-band', _H3160,
       ('Sitz auf der Matte, rechtes Bein gestreckt, Zehen nach oben, linker Fuß aufgestellt; Band über dem rechten Fußrücken '
        'und unter der Ferse durch, je ein Ende in jeder Hand.',
        {'U18': 'Der Fuß streckt sich, die Hände ziehen das Band nach hinten.',
         'O': 'Zehen 45° nach unten; halten, Dehnung vorn am Sprunggelenk.',
         'D132': 'Langsam zurück, bis die Zehen wieder nach oben zeigen.'},
        'Rechtes Knie gestreckt, Rumpf.', 'Ruck.'),
       seq_of(_H3160_KEYS), {'cam': [-2.7, -1.35, 0.75], 'target': [0.0, -0.40, 0.33], 'lens': 34, 'knoechel': (0.05, 0.03)},
       props=[G.matte((0.0, -0.35), 'y')] + h3160_props(),
       soll={'A': {'knieR': (0, 3), 'rumpf': (-4, 4)}, 'O': {'knieR': (0, 3), 'rumpf': (-4, 4)},
             'Weg': {'knoechelR': ('A', 'O', (0, 0, 0))}})


# ---------- #3161 Dehnung des hinteren Schienbeinmuskels ----------
# Sitz auf dem Stuhl wie #3040, rechtes Sprunggelenk auf dem linken Knie. Die linke Hand hält den Unterschenkel, die rechte den
# Vorfuß: Die Sohle dreht 20° nach außen (hier: nach unten), die Zehen gehen 15° zum Schienbein.
def h3161_pose(e):
    import numpy as np
    from ablauf_lib import carried
    e = round(e, 4)
    p = CX['body']((0.0, 0.0, 0.535), H3161_LEAN, head=H3161_LEAN + 12.0)
    p = CX['ankle_to'](p, 'L', [0.10, -0.43, 0.088], pole=(0.0, -1.0, 0.3))
    p = mob_fuss(p, 'L', [0.08, -1.0, -0.15], [0.0, 0.0, -1.0])
    K = joint(p, 'shinL')
    p = ankle_adg(p, 'R', joint(p, 'thighR'), [K[0] + 0.065, K[1] + 0.05, K[2] + 0.105], [-1.0, -0.35, 0.15])
    k, a = np.array(joint(p, 'shinR')), np.array(joint(p, 'footR'))
    s_ = (a - k) / np.linalg.norm(a - k)
    d = np.array([0.0, -1.0, 0.0]) - (np.array([0.0, -1.0, 0.0]) @ s_) * s_
    d /= np.linalg.norm(d)
    innen = np.cross(d, s_)                                  # Großzehenseite, hier oben
    innen = innen if innen[2] > 0 else -innen
    w, r = math.radians(-10.0 + 25.0 * e), math.radians(20.0 * e)
    zehen = math.cos(w) * d - math.sin(w) * s_               # zum Schienbein hin
    sohle = math.cos(w) * s_ + math.sin(w) * d
    sohle = math.cos(r) * sohle - math.sin(r) * innen        # Sohle nach außen (von der Großzehenseite weg)
    p = mob_fuss(p, 'R', zehen, sohle)
    oben = -np.cross(zehen, sohle)
    oben = oben if oben[2] > 0 else -oben
    b = np.array(carried(p, 'footR', (-0.125, -0.105, 0.030)))
    p = aok_arm(p, 'R', b + 0.052 * oben - 0.012 * sohle, 0.95 * sohle + 0.25 * zehen + 0.10 * oben, -oben, (-1.0, 0.2, -0.1))
    p['faustR'] = 0.55
    g = a + 0.30 * (k - a)
    p = aok_arm(p, 'L', [g[0], g[1] - 0.005, g[2] + 0.050], (-0.75, -0.65, -0.15), (0.0, -0.2, -1.0), (1.0, 0.4, -0.2))
    return dict(p, faustL=0.4)


H3161_LEAN = 14.0

_H3161, _H3161_KEYS = aok_halten(h3161_pose)
aok_mv('ex-posterior-tibialis-stretch', _H3161,
       ('Sitz auf dem Stuhl, linker Fuß flach; rechter Knöchel auf dem linken Knie, linke Hand hält den Unterschenkel, rechte '
        'Hand den Vorfuß.',
        {'U18': 'Die rechte Hand dreht die Sohle nach außen und zieht die Zehen zum Schienbein.',
         'O': 'Sohle 20° nach außen gedreht, Zehen hochgezogen; halten, Dehnung innen hinten am Unterschenkel.',
         'D132': 'Langsam zurück in die Ausgangsposition.'},
        'Unterschenkel.', 'Ruckartig.'),
       seq_of(_H3161_KEYS), {'cam': [-0.9, -2.5, 1.35], 'target': [0.0, -0.2, 0.68], 'lens': 40}, props=G.stuhl_vorn((0.0, 0.17)),
       soll={'A': {'knieL': (90, 6)}, 'O': {'knieL': (90, 6)}, 'Weg': {'knoechelR': ('A', 'O', (0, 0, 0))}})


# ---------- #3162 Pyramide mit Gymnastikball ----------
# Stand 80 cm hinter dem Ball, Beine gestreckt. Der Ball rollt 25 cm nach vorn, die Hände bleiben an derselben Stelle des Balls
# und wandern mit seiner Drehung von hinten oben auf den Scheitel. Die Hüfte folgt aus den gestreckten Armen.
H3162_R, H3162_Y, H3162_W, H3162_LEAN = 0.325, (-0.80, -1.05), -34.0, (74.0, 97.0)
H3162_EXP = 2.0                                  # erst rollen, dann sinken: Die Hüfte pendelt kaum


def h3162_pose(e):
    import numpy as np
    e = round(e, 4)
    y = H3162_Y[0] + (H3162_Y[1] - H3162_Y[0]) * e
    w = math.radians(H3162_W) + (H3162_Y[0] - y) / H3162_R
    n = np.array([0.0, -math.sin(w), math.cos(w)])           # vom Ballmittelpunkt zur Hand
    t = np.array([0.0, -math.cos(w), -math.sin(w)])          # am Ball entlang nach vorn
    lean = H3162_LEAN[0] + (H3162_LEAN[1] - H3162_LEAN[0]) * e ** H3162_EXP
    griff = {sd: np.array([sx * 0.13, y, H3162_R]) + math.sqrt((H3162_R + 0.022) ** 2 - 0.13 ** 2) * n
             for sd, sx in (('L', 1), ('R', -1))}
    lang = CX['_blen']('upperarmR') + CX['_blen']('forearmR') - 0.004

    def rumpf(hy):
        z = 0.088 + math.sqrt((WDW_BEIN - 0.001) ** 2 - hy * hy)
        return CX['body']((0.0, hy, z), lean, head=lean - 4.0 + 16.0 * e)

    def weit(hy):
        W = griff['R'] - 0.45 * CX['_blen']('handR') * t
        return math.dist(joint(rumpf(hy), 'upperarmR'), W) - lang
    p = rumpf(_bis(weit, -0.14, 0.30))
    for sd, sx in (('L', 1), ('R', -1)):
        p = aok_bein(p, sd, [sx * 0.11, 0.0, 0.088], (0.0, -1.0, 0.0))
        p['foot' + sd] = dir_to('foot' + sd, [0.0, -0.989, -0.148])
        nn = griff[sd] - np.array([0.0, y, H3162_R])
        p = aok_arm(p, sd, griff[sd], t + np.array([sx * 0.10, 0.0, 0.0]), -nn, (sx * 1.0, 0.0, -0.4))
    return dict(p, BMx=0.0, BMy=round(y, 4), BMz=H3162_R)


_H3162, _H3162_KEYS = aok_halten(h3162_pose)
aok_mv('ex-pyramid', _H3162,
       ('Stand hüftbreit 80 cm hinter dem Gymnastikball (Ø 65 cm), Beine gestreckt, Rücken gerade vorgeneigt, beide Hände auf '
        'dem Ball.',
        {'U18': 'Der Ball rollt nach vorn, die Hüfte bleibt hoch, der Oberkörper sinkt.',
         'O': 'Oberkörper fast waagrecht, Kopf zwischen den Armen; halten, Dehnung in Schultern und Rückseite der Beine.',
         'D132': 'Langsam zurück in die Ausgangsposition.'},
        'Beine gestreckt, Füße am Platz.', 'Hohlkreuz.'),
       seq_of(_H3162_KEYS), {'cam': [-3.4, -0.6, 0.90], 'target': [0.0, -0.55, 0.60], 'lens': 32},
       props=[{'t': 'ball', 'r': H3162_R, 'pt': 'BM', 'color': '#7C8494'}],
       soll={'A': {'knieR': (0, 5), 'rumpf': (77, 5), 'ellbogenR': (0, 14)},
             'O': {'knieR': (0, 5), 'rumpf': (101, 5), 'ellbogenR': (0, 14)}, 'Weg': {'knoechelR': ('A', 'O', (0, 0, 0))}})


# ---------- #3163 Quadrizepsdehnung ----------
# Stand vor der Wand, linke Hand daran. Die rechte Ferse geht um das Knie zum Gesäß, die rechte Hand fasst unterwegs den Fußrücken
# und zieht die letzten Grad; das Knie bleibt neben dem linken.
H3163_W, H3163_GRIFF, H3163_WAND = (5.0, 138.0, 149.0), 0.72, 0.50


def h3163_pose(e):
    import numpy as np
    e = round(e, 4)
    b = min(1.0, e / H3163_GRIFF)
    b = b * b * (3 - 2 * b)
    zug = max(0.0, (e - H3163_GRIFF) / (1 - H3163_GRIFF))
    p = SR['srh_stand']()
    p = HP['retract'](p, 8.0 * b)
    p = aok_arm(p, 'L', (0.16, -H3163_WAND + 0.020, 1.32), (0.05, -0.13, 1.0), (0.0, -1.0, 0.0), (0.45, 0.2, -1.0))
    w = math.radians(H3163_W[0] + (H3163_W[1] - H3163_W[0]) * b + (H3163_W[2] - H3163_W[1]) * zug)
    s_, rist = np.array([0.0, math.sin(w), -math.cos(w)]), np.array([0.0, -math.cos(w), -math.sin(w)])
    K0 = np.array(joint(p, 'shinR'))
    H = np.array(joint(p, 'thighR'))
    v = np.array([-0.095, 0.0 * b + K0[1] * (1 - b), K0[2]]) - H
    K = H + CX['_blen']('thighR') * v / np.linalg.norm(v)
    if b:
        q = aok_bein(p, 'R', K + CX['_blen']('shinR') * s_, np.array([0.0, -1.0, 0.0]) if w < 1.5 else np.array([0.0, -1.0, -0.6]))
        a = math.radians(90.0 * min(1.0, 1.6 * b))           # Fuß streckt beim Anheben
        zehen = math.cos(a) * rist + math.sin(a) * s_ + 0.12 * rist * b
        p = mob_fuss(q, 'R', zehen, np.cross([1.0, 0.0, 0.0], zehen) * -1.0)
    A_, S = np.array(joint(p, 'footR')), np.array(joint(p, 'upperarmR'))
    fuss = A_ + 0.060 * s_ + 0.056 * rist
    ruhe = np.array([S[0] - 0.045, S[1] - 0.02, S[2] - 0.60])
    bogen = math.sin(math.pi * b)
    ziel = (1 - b) * ruhe + b * fuss + np.array([-0.10, 0.05, 0.0]) * bogen
    h = (1 - b) * np.array([0.0, -0.05, -1.0]) + b * np.array([0.55, 0.45, -0.70])
    f = (1 - b) * np.array([1.0, 0.0, 0.0]) - b * rist
    p = aok_arm(p, 'R', ziel, h, f, (-0.5, 1.0, 0.0))
    return dict(p, faustR=round(0.15 + 0.5 * max(0.0, (b - 0.7) / 0.3), 3))


_H3163, _H3163_KEYS = mob_halten(h3163_pose)
aok_mv('ex-quad-stretch', _H3163,
       ('Stand vor der Wand, Füße hüftbreit, Knie locker, Rumpf aufrecht; linke Hand an der Wand, rechter Arm hängt.',
        {'U21': 'Die rechte Ferse geht zum Gesäß, die rechte Hand fasst den Fußrücken.',
         'O': 'Ferse am Gesäß, rechtes Knie neben dem linken nach unten; halten, Dehnung vorn am rechten Oberschenkel.',
         'D132': 'Lösen, Fuß langsam zurück auf den Boden.'},
        'Standbein, Oberkörper aufrecht, Hand an der Wand.', 'Knie wandert nach vorn; Hohlkreuz.'),
       seq_of(_H3163_KEYS), {'cam': [-3.4, 0.35, 0.90], 'target': [0.0, -0.05, 0.88], 'lens': 36}, props=wdw_wand(H3163_WAND),
       soll={'A': {'rumpf': (0, 3)}, 'O': {'rumpf': (0, 3), 'knieR': (149, 4)}, 'Weg': {'knieR': ('A', 'O', (None, 0, None))}})


# ---------- #3164 Quadrizeps-Faszienrolle ----------
# Unterarmstütz, Rolle quer unter beiden Oberschenkeln. Die Ellbogen bleiben fest, der Körper schiebt sich 46 cm zum Kopf, die
# Rolle rollt halb so weit mit und wandert so 23 cm von unter der Hüfte bis über die Knie. Die Füße schweben.
H3164_WEG, H3164_T, H3164_ELL = 0.46, (0.10, 0.33), -0.445


def h3164_pose(e):
    import numpy as np
    from lib import tilt
    e = round(e, 4)
    hy, t, steig = 0.5 * H3164_WEG - H3164_WEG * e, H3164_T[0] + (H3164_T[1] - H3164_T[0]) * e, -0.05
    hz = 2 * CSM_R + 0.080 - 0.022 * e - steig * t
    ell = {'L': [0.18, H3164_ELL, 0.05], 'R': [-0.18, H3164_ELL, 0.05]}

    def rumpf(lean):
        return CX['body']((0.0, hy, hz), lean, head=lean - 24.0)

    def weit(lean):
        return math.dist(joint(rumpf(lean), 'upperarmR'), ell['R']) - CX['_blen']('upperarmR')
    p = rumpf(_bis(lambda x: -weit(x), 45.0, 95.0))
    for sd, sx in (('L', 1), ('R', -1)):
        H = np.array(joint(p, 'thigh' + sd))
        v = np.array([sx * 0.02, 1.0, steig])
        p = aok_bein(p, sd, H + 0.8495 * v / np.linalg.norm(v), (0.0, 0.0, -1.0), 55.0)
        S, l = np.array(joint(p, 'upperarm' + sd)), CX['_blen']('forearm' + sd)
        p = aok_arm(p, sd, (ell[sd][0] - sx * 0.05, H3164_ELL - math.sqrt(l * l - 0.0025 - 0.016 ** 2), 0.034), (-sx * 0.10, -1.0, -0.06),
                    (0.0, 0.0, -1.0), np.array(ell[sd]) - S, bis=0.0)
    ry = hy + t
    w = ry / CSM_R
    pts = {'RO': (0.0, ry, CSM_R)}
    for k in range(6):
        a = w + k * math.pi / 3
        pts['R%d' % k] = (0.0, ry - CSM_R * math.sin(a), CSM_R + CSM_R * math.cos(a))
    for n, v in pts.items():
        p.update({n + c: round(float(v[i]), 4) for i, c in enumerate('xyz')})
    return p


_H3164, _H3164_KEYS = _updown(h3164_pose, 48, 0, 48)
aok_mv('ex-quadriceps-smr', _H3164,
       ('Unterarmstütz auf der Matte, Beine gestreckt; Faszienrolle quer unter beiden Oberschenkeln knapp unter der Hüfte.',
        {'U29': 'Der Körper schiebt sich über den festen Ellbogen zum Kopf, die Rolle wandert zu den Knien.',
         'O': 'Rolle 12 cm über den Knien.',
         'D77': 'Zurück, bis die Rolle wieder unter der Hüfte liegt.'},
        'Rumpf fest, Ellbogen am Platz.', 'Rollen über Gelenke oder Knochen.'),
       seq_of(_H3164_KEYS), {'cam': [-3.1, -0.3, 0.60], 'target': [0.0, 0.05, 0.25], 'lens': 32, 'knoechel': (0.05, 0.03)}, ground='clamp',
       props=[G.matte((0.0, 0.0), 'y')] + csm_rolle(),
       soll={'A': {'knieR': (0, 4)}, 'O': {'knieR': (0, 4)},
             'Weg': {'hueftR': ('A', 'O', (0, 46, None)), 'ellbogenR': ('A', 'O', (0, 0, 0))}})


# ---------- #3165 Beinheben nach hinten ----------
# Stand hinter dem Stuhl, beide Hände oben auf der Lehne (90 cm), Rumpf 10° vor. Das gestreckte rechte Bein hebt 30° gegen die
# Senkrechte nach hinten; das Sprunggelenk läuft auf dem Kreis um die Hüfte und steht oben 20 cm hoch.
H3165_LEHNE = -0.44


def h3165_pose(e):
    import numpy as np
    from ablauf_lib import turn_about
    e = round(e, 4)
    p = CX['stand'](10.0, {'L': (0.09, 0.0), 'R': (-0.09, 0.0)}, 3.0, knee_leg='L')
    p = aok_bein(p, 'L', joint(p, 'footL'), (0.0, -1.0, 0.0))
    p['footL'] = dir_to('footL', [0.0, -0.989, -0.148])
    A_, H = np.array(joint(p, 'footR')), np.array(joint(p, 'thighR'))
    v = A_ - H
    w = math.atan2(v[1], -v[2]) * (1 - e) + math.radians(30.0) * e
    r = math.hypot(v[1], v[2]) * (1 - e) + math.sqrt(WDW_BEIN ** 2 - v[0] ** 2) * e
    p = aok_bein(p, 'R', H + np.array([v[0], r * math.sin(w), -r * math.cos(w)]), (0.0, -1.0, 0.0))
    p['footR'] = dir_to('footR', [0.0, -0.989, -0.148])
    p = turn_about(p, ['footR'], [1.0, 0.0, 0.0], 45.0 * e)
    for sd, sx in (('L', 1), ('R', -1)):
        p = aok_arm(p, sd, (sx * 0.17, H3165_LEHNE, 0.925), (0.0, -1.0, -0.22), (0.0, 0.10, -1.0), (sx * 0.8, 0.6, -0.5))
        p['faust' + sd] = 0.35
    return p


_H3165, _H3165_KEYS = _updown(h3165_pose, 24, 10, 24)
aok_mv('ex-rear-leg-raises', _H3165,
       ('Stand hinter dem Stuhl, beide Hände oben auf der Lehne, Oberkörper 10° vor, Füße nebeneinander.',
        {'O': 'Das rechte Bein ist gestreckt 30° nach hinten gehoben, Gesäß angespannt; kurz halten.',
         'D44': 'Langsam senken, bis der Fuß wieder neben dem Standbein steht.'},
        'Becken gerade, Oberkörper, Standbein.', 'Hohlkreuz; Becken dreht auf.'),
       seq_of(_H3165_KEYS), {'cam': [-3.4, 0.0, 0.80], 'target': [0.0, 0.0, 0.82], 'lens': 32},
       props=G.stuhl_vorn((0.0, H3165_LEHNE)),
       soll={'A': {'rumpf': (10, 3), 'knieL': (3, 4)}, 'O': {'rumpf': (10, 3), 'knieR': (0, 3), 'knieL': (3, 4)},
             'Weg': {'knoechelR': ('A', 'O', (0, -44, 11)), 'hueftR': ('A', 'O', (0, 0, 0))}})


# ---------- #3166 Rhomboiden-Faszienrolle ----------
# Rückenlage auf der Rolle (Ø 15 cm, 45 cm lang), Hüftgelenke 25 cm hoch, Füße fest, Arme vor der Brust gekreuzt. Der Körper
# schiebt sich 24 cm zu den Füßen; die Rolle rollt halb so weit mit und wandert so 12 cm vom unteren zum oberen Rand der
# Schulterblätter.
H3166_HZ, H3166_FUSS, H3166_RUECKEN = 0.25, 0.71, ((0.113, 1.185), (0.122, 1.305))   # Rücken in Ruhe (hinten, hoch)


def h3166_pose(e):
    import numpy as np
    from ablauf_lib import carried, turn
    from lib import _matrix, tilt
    e = round(e, 4)
    stelle = [0.0] + [a + (b - a) * e for a, b in zip(*H3166_RUECKEN)]

    def rumpf(g):
        p = dict(tilt(CX['body']((0.0, 0.0, 0.9), 0.0, head=0.0), gx=-g), dx=0.0, dy=0.0, dz=0.0)
        H = joint(p, 'thighR')
        return dict(p, dy=-0.24 * e - H[1], dz=H3166_HZ - H[2])
    p = rumpf(_bis(lambda g: carried(rumpf(g), 'chest', stelle)[2] - 2 * BLR_R, 70.0, 110.0))
    ry = carried(p, 'chest', stelle)[1]
    p = turn(turn(p, ['neck', 'head'], 14.0, 'x'), ['head'], 10.0, 'x')
    for sd, sx in (('L', 1), ('R', -1)):
        p = aok_bein(p, sd, (sx * 0.12, -H3166_FUSS, 0.088), (0.0, -0.3, 1.0))
        p['foot' + sd] = dir_to('foot' + sd, [0.0, -0.989, -0.148])
    m = np.array(_matrix('upperchest', p['upperchest']))
    for sd, sx, vorn in (('L', 1, -0.085), ('R', -1, -0.120)):       # Hände auf der Gegenschulter, rechter Arm oben
        p = aok_arm(p, sd, carried(p, 'upperchest', [-sx * 0.150, vorn, 1.415]), m @ np.array([-sx * 1.0, 0.25, 0.50]),
                    m @ np.array([-sx * 0.15, 1.0, -0.25]), m @ np.array([sx * 0.6, -1.0, -0.8]))
    return h3166_rolle(p, ry, -0.12 * e / BLR_R)


def h3166_rolle(p, y, w):
    """Rolle quer (Achse x) bei y, um w gedreht: Mitte und sechs Rippen als Posenpunkte."""
    pts = {'RO': (0.0, y, BLR_R)}
    for k in range(6):
        a = w + k * math.pi / 3
        pts['R%d' % k] = (0.0, y + BLR_R * math.sin(a), BLR_R + BLR_R * math.cos(a))
    return dict(p, **{n + c: round(float(v[i]), 4) for n, v in pts.items() for i, c in enumerate('xyz')})


def h3166_props():
    def quer(n, r, farbe, h):
        return G.rohr({'at': 'p:' + n, 'off': [-h, 0, 0]}, {'at': 'p:' + n, 'off': [h, 0, 0]}, r, farbe)
    return [quer('RO', BLR_R, '#1B1D22', 0.225)] + [quer('R%d' % k, 0.007, '#5A6070', 0.227) for k in range(6)]


_H3166, _H3166_KEYS = _updown(h3166_pose, 48, 0, 48)
aok_mv('ex-rhomboids-smr', _H3166,
       ('Rückenlage, Faszienrolle quer unter dem unteren Rand der Schulterblätter; Arme vor der Brust gekreuzt, Hände an den '
        'Gegenschultern, Gesäß 25 cm hoch, Knie gebeugt, Füße flach.',
        {'O': 'Die Beine ziehen den Körper zu den Füßen, die Rolle wandert 12 cm bis zum oberen Rand der Schulterblätter.',
         'D77': 'Zurück, bis die Rolle wieder am unteren Rand liegt.'},
        'Rumpf fest, Füße am Platz, Arme gekreuzt.', 'Rollen über Gelenke oder Knochen.'),
       seq_of(_H3166_KEYS), {'cam': [-3.1, -0.9, 0.60], 'target': [0.0, -0.10, 0.24], 'lens': 38},
       props=[G.matte((0.0, 0.0), laengs='y')] + h3166_props(), ground='clamp',
       soll={'Weg': {'hueftR': ('A', 'O', (0, 24, 0)), 'knoechelR': ('A', 'O', (0, 0, 0))}})


# ---------- #3167 Schulterdehnung rund um die Welt ----------
# Stand, Holzstab 150 cm (Ø 25 mm) über dem Kopf, Hände 120 cm auseinander. Der rechte Arm schwenkt gestreckt nach hinten unten,
# bis die Hand hinter der Schulter 130 cm hoch steht; der linke bleibt oben und gibt so weit nach, dass der Griffabstand
# gleich bleibt. Der Stab läuft hinter dem Helm.
H3167_GRIFF, H3167_ENDE = 1.20, (-0.78, 0.55, -0.32)


def h3167_griff(S, sd, d, s_):
    """Arm gestreckt von der Schulter S in Richtung d, Stab von der linken zur rechten Hand s_: Griffmitte und Hand."""
    import numpy as np
    import armdrehung as A
    d = A._norm(np.array(d, float))
    W = np.array(S) + (CX['_blen']('upperarm' + sd) + CX['_blen']('forearm' + sd) - 2e-4) * d
    h = A._norm(d - 0.85 * (d @ s_) * s_)                     # Hand fast quer zum Stab
    return W + 0.45 * CX['_blen']('hand' + sd) * h, h, W


def h3167_pose(e):
    import numpy as np
    import armdrehung as A
    from ablauf_lib import turn
    e = round(e, 4)
    p = SR['srh_stand']()
    p = turn(turn(p, ['clavL'], -14.0, 'y'), ['clavR'], 14.0 * (1 - 0.8 * e), 'y')
    S = {sd: joint(p, 'upperarm' + sd) for sd in 'LR'}

    def seite(sx, w, hinten):
        return np.array([sx * math.sin(w), math.cos(w) * math.sin(hinten), math.cos(w) * math.cos(hinten)])

    def paar(wl, dr=None):
        s_ = np.array([-1.0, 0.0, 0.0])
        for _ in range(30):
            gl, hl, WL = h3167_griff(S['L'], 'L', seite(1, wl, math.radians(4 + 16 * e)), s_)
            gr, hr, WR = h3167_griff(S['R'], 'R', seite(-1, wl, math.radians(4)) if dr is None else dr, s_)
            s_ = A._norm(gr - gl)
        return gl, gr, hl, hr, WL, WR, s_
    f = lambda w, dr=None: float(np.linalg.norm(np.subtract(*paar(w, dr)[:2]))) - H3167_GRIFF  # noqa: E731
    if 'w0' not in H3167:
        H3167['w0'] = _bis(f, 0.1, 1.2)             # die erste Pose ist A (e = 0)
    a, b = seite(-1, H3167['w0'], math.radians(4)), A._norm(np.array(H3167_ENDE))
    achse = np.cross(a, b)
    dr = A._um(achse, math.degrees(math.acos(a @ b)) * e, a)
    gl, gr, hl, hr, WL, WR, s_ = paar(_bis(lambda w: f(w, dr), -0.3, 1.3), dr)
    for sd, h, W, aus in (('L', hl, WL, -s_), ('R', hr, WR, s_)):
        d = A._norm(W - np.array(S[sd]))
        q = A._norm(aus - (aus @ d) * d)                       # Ellbogen zeigt nach außen, die Beuge nach innen
        p = aok_arm(p, sd, W, h, np.cross(h, aus) * (1 if sd == 'R' else -1), q, bis=0.0)
    m = (gl + gr) / 2
    return dict(p, **{n + c: round(float(v[i]), 4) for n, v in (('SA', m - 0.75 * s_), ('SB', m + 0.75 * s_))
                      for i, c in enumerate('xyz')})


H3167 = {}
_H3167, _H3167_KEYS = _updown(h3167_pose, 48, 0, 48)
aok_mv('ex-round-the-world-shoulder-stretch', _H3167,
       ('Stand, Füße hüftbreit, Knie locker, Rumpf aufrecht; Holzstab 150 cm gestreckt über dem Kopf, Hände 120 cm '
        'auseinander.',
        {'O': 'Die rechte Hand ist gestreckt nach hinten unten geführt (130 cm), die linke bleibt oben; der Stab steht schräg '
              'hinter dem Kopf.',
         'D77': 'Auf demselben Bogen zurück über den Kopf.'},
        'Rumpf, Arme gestreckt.', 'Arme beugen.'),
       seq_of(_H3167_KEYS), {'cam': [-1.2, 3.4, 1.50], 'target': [0.0, 0.0, 1.12], 'lens': 32},
       props=[G.rohr('p:SA', 'p:SB', 0.0125, G.HOLZ)],
       soll={'A': {'ellbogenR': (0, 4), 'ellbogenL': (0, 4), 'rumpf': (0, 2)},
             'O': {'ellbogenR': (0, 4), 'ellbogenL': (0, 4), 'rumpf': (0, 2), 'griffR': {'xyz': (None, None, 130), 'tol': 3}}})


# ---------- #3168 Läufer-Ausfallschritt-Dehnung ----------
# Liegestütz, Hände 58 cm auseinander, Arme gestreckt. Der linke Fuß tritt im flachen Bogen zwischen die Hände auf die ganze
# Sohle, das Knie geht außen am Rumpf vorbei; die Hüfte sinkt auf 40 cm. Das rechte Bein bleibt gestreckt auf dem Ballen.
H3168_X, H3168_HZ, H3168_FUSS = 0.29, 0.40, (0.195, H3100_HAND + 0.18, 0.090)


def h3168_pose(e):
    import numpy as np
    e = round(e, 4)
    hz = H3100_HZ0 + (H3168_HZ - H3100_HZ0) * e

    def weit(dy):
        H = joint(h3100_rumpf(hz, dy), 'thighR')
        return math.dist(H[1:], (H3100_Y0, H3100_KZ)) - (WDW_BEIN - 1e-3)
    p = h3100_rumpf(hz, _bis(weit, -0.05, 0.15) if weit(-0.05) * weit(0.15) < 0 else 0.0)
    hinten, b = np.array([0.09, H3100_Y0, H3100_KZ]), math.sin(math.pi * e)
    p = aok_bein(p, 'R', [-0.09, H3100_Y0, H3100_KZ], (0.0, -1.0, -0.6))
    p['footR'] = dir_to('footR', [0.0, -math.cos(math.radians(H3100_W)), -math.sin(math.radians(H3100_W))])
    p = aok_bein(p, 'L', hinten + e * (np.array(H3168_FUSS) - hinten) + np.array([0.10 * b, 0.0, 0.05 * b]),
                 (0.44 * e + 0.35 * b, -1.0 + 0.6 * e, -0.6 + 1.6 * e))
    w, a = math.radians(H3100_W + (8.5 - H3100_W) * e), math.radians(6.0 * e)
    p['footL'] = dir_to('footL', [math.sin(a) * math.cos(w), -math.cos(a) * math.cos(w), -math.sin(w)])
    for sd, sx in (('L', 1), ('R', -1)):
        p = aok_arm(p, sd, (sx * H3168_X, H3100_HAND, 0.033), (sx * 0.05, -1.0, -0.12), (0.0, 0.0, -1.0),
                    (sx * 0.5, 1.0, 0.0), bis=0.0)
    return p


_H3168, _H3168_KEYS = mob_halten(h3168_pose)
aok_mv('ex-runners-lunge-stretch', _H3168,
       ('Liegestütz: Hände flach auf der Matte, Arme gestreckt, Körper gerade auf den Fußballen.',
        {'U21': 'Der linke Fuß tritt nach vorn, die Hüfte sinkt.',
         'O': 'Linker Fuß flach zwischen den Händen, Knie über dem Fuß, Hüfte 40 cm hoch; rechtes Bein gestreckt auf dem '
              'Ballen; halten, Dehnung vorn in der rechten Hüfte.',
         'D132': 'Langsam zurück in den Liegestütz.'},
        'Hände am Boden, rechtes Bein gestreckt.', 'Rechtes Knie am Boden.'),
       seq_of(_H3168_KEYS), {'cam': [2.9, -1.7, 0.80], 'target': [0.0, 0.05, 0.32], 'lens': 40, 'knoechel': (0.05, 0.03)},
       ground='clamp', props=[G.matte((0.0, 0.0), 'y')],
       soll={'A': {'knieR': (0, 6), 'knieL': (0, 8), 'ellbogenR': (0, 9), 'huefteR': (0, 6)},
             'O': {'knieL': (122, 5), 'knieR': (0, 6), 'ellbogenR': (0, 9), 'hueftR': (None, None, 40)},
             'Weg': {'handgelenkR': ('A', 'O', (0, 0, 0))}})


# ---------- #3169 Läuferdehnung ----------
# Aus dem tiefen Ausfallschritt (#3168) schiebt die Hüfte nach hinten über das rechte Knie, das sich dabei auf die Matte legt;
# rechter Fußballen und linke Ferse bleiben am Platz, das linke Bein streckt, die Zehen kommen hoch. Die Hände wandern flach
# mit zurück unter die Schultern, sonst reichen die Arme nicht. Der Rücken bleibt gerade.
H3169_HAND = (H3100_HAND, -0.13)                  # Handgelenke (y) am Anfang und am Umkehrpunkt


def h3169_hueft():
    """Hüfte (y, z) am Umkehrpunkt: eine Oberschenkellänge über dem rechten Knie am Boden, linkes Bein gestreckt."""
    a = h3168_pose(1.0)
    xr, L = joint(a, 'thighR')[0], joint(a, 'thighL')
    dy, dz = L[1] - joint(a, 'thighR')[1], L[2] - joint(a, 'thighR')[2]
    ky = H3100_Y0 - math.sqrt(CX['_blen']('shinR') ** 2 - (H3100_KZ - 0.052) ** 2 - 0.01 ** 2)
    t = math.sqrt((CX['_blen']('thighR') - 3e-4) ** 2 - (xr + 0.08) ** 2)

    def hueft(w):
        return ky - t * math.sin(w), 0.052 + t * math.cos(w)

    def weit(w):
        y, z = hueft(w)
        return WDW_BEIN + 2.0e-3 - math.dist((L[0], y + dy, z + dz), (H3168_FUSS[0], H3168_FUSS[1] + 0.012, 0.084))
    return hueft(_bis(weit, -0.6, 0.6))


H3169_ENDE = h3169_hueft()


def h3169_pose(e):
    e = round(e, 4)
    H0, b = joint(h3168_pose(1.0), 'thighR'), math.sin(math.pi * e)
    hy, hz = H0[1] + (H3169_ENDE[0] - H0[1]) * e, H0[2] + (H3169_ENDE[1] - H0[2]) * e + 0.03 * b
    gy, gz = H3169_HAND[0] + (H3169_HAND[1] - H3169_HAND[0]) * e, 0.033 + 0.04 * b

    def rumpf(lean):
        p = CX['body']((0.0, 0.0, hz), lean, head=lean - 14.0 + 10.0 * e)
        return dict(p, dy=p['dy'] + hy - joint(p, 'thighR')[1], dz=p['dz'] + hz - joint(p, 'thighR')[2])

    def frei(lean):
        return math.dist(joint(rumpf(lean), 'upperarmR'), (-H3168_X, gy, gz)) - DWD_ARM
    p = rumpf(_bis(frei, 50.0, 105.0))
    p = aok_bein(p, 'R', [-0.09, H3100_Y0, H3100_KZ], (0.0, -0.5, -1.0))
    p['footR'] = dir_to('footR', [0.0, -math.cos(math.radians(H3100_W)), -math.sin(math.radians(H3100_W))])
    p = aok_bein(p, 'L', (H3168_FUSS[0], H3168_FUSS[1] + 0.012 * e, 0.090 - 0.006 * e), (0.44 * (1 - e) ** 2, -0.4, 1.0))
    w, a = math.radians(-8.5 + 76.0 * e), math.radians(6.0)
    p['footL'] = dir_to('footL', [math.sin(a) * math.cos(w), -math.cos(a) * math.cos(w), math.sin(w)])
    for sd, sx in (('L', 1), ('R', -1)):
        p = aok_arm(p, sd, (sx * H3168_X, gy, gz), (sx * 0.05, -1.0, -0.12), (0.0, 0.0, -1.0), (sx * 0.5, 1.0, 0.0), bis=0.0)
    return p


_H3169, _H3169_KEYS = mob_halten(h3169_pose)
aok_mv('ex-runners-stretch', _H3169,
       ('Tiefer Ausfallschritt: linker Fuß flach zwischen den Händen, rechtes Bein gestreckt auf dem Ballen, Hände am Boden.',
        {'U21': 'Die Hüfte schiebt nach hinten, das rechte Knie senkt sich, die Hände wandern mit zurück.',
         'O': 'Hüfte über dem rechten Knie am Boden, linkes Bein gestreckt auf der Ferse, Zehen hoch, Rücken gerade; halten, '
              'Dehnung hinten im linken Oberschenkel.',
         'D132': 'Langsam wieder nach vorn in den Ausfallschritt.'},
        'Rechter Fußballen, linke Ferse, gerader Rücken.', 'Rundrücken.'),
       seq_of(_H3169_KEYS), {'cam': [2.9, -1.7, 0.80], 'target': [0.0, 0.10, 0.32], 'lens': 40, 'knoechel': (0.05, 0.03)},
       ground='clamp', props=[G.matte((0.0, 0.0), 'y')],
       soll={'A': {'knieL': (122, 5), 'knieR': (0, 6)}, 'O': {'knieL': (0, 5), 'ellbogenR': (0, 9), 'knieR': (120, 5)}})


# ---------- #3170 Bizepsdehnung im Sitzen ----------
# Sitz, Hände flach hinter dem Gesäß, Finger nach hinten, Füße flach. Das Gesäß rutscht 15 cm vor; die Rumpfneigung ergibt
# sich daraus, dass die Arme gestreckt bleiben und die Hände liegen.
H3170_FUSS = -0.62


def h3170_lang(sd):
    return CX['_blen']('upperarm' + sd) + CX['_blen']('forearm' + sd) - 0.0004


def h3170_rumpf(e, lean, brust):
    """brust: Grad, um die sich der Brustkorb gegen das Becken aufrichtet (Brust heben)."""
    p = CX['body']((0.0, -0.15 * e, 0.10), lean, head=lean * 0.35)
    if brust:
        p.update(chest=lean - 0.4 * brust, upperchest=lean - brust)
        p = HP['retract'](p, 0.8 * brust)
        p['head'] = lean * 0.35 - 0.3 * brust
    return p


def h3170_pose(e, hinten=0.35, breit=0.05, brust=0.0):
    """hinten: Handgelenke hinter den Hüftgelenken der Ausgangsposition (Gesäßkante 10 cm hinter dem Hüftgelenk)."""
    e = round(e, 4)

    def ziel(p, sd):
        sx = 1 if sd == 'L' else -1
        return [joint(h3170_rumpf(0.0, -20.0, 0.0), 'upperarm' + sd)[0] + sx * breit, hinten, 0.050]

    def weit(lean):
        p = h3170_rumpf(e, -lean, brust * e)
        return sum(math.dist(joint(p, 'upperarm' + sd), ziel(p, sd)) - h3170_lang(sd) for sd in 'LR')
    p = h3170_rumpf(e, -_bis(lambda a: -weit(a), 0.0, 65.0), brust * e)
    for sd, sx in (('L', 1), ('R', -1)):
        p = aok_bein(p, sd, (sx * 0.12, H3170_FUSS, 0.088), (0.0, -0.3, 1.0))
        p['foot' + sd] = dir_to('foot' + sd, [0.0, -0.989, -0.148])
        p = aok_arm(p, sd, ziel(p, sd), (sx * 0.08, 1.0, -0.12), (0.0, 0.0, -1.0), (sx * 0.5, 1.0, 0.0), bis=0.0)
    return p


_H3170, _H3170_KEYS = mob_halten(h3170_pose)
aok_mv('ex-seated-biceps', _H3170,
       ('Sitz auf der Matte, Knie gebeugt, Füße flach; Hände 25 cm hinter dem Gesäß flach am Boden, Finger nach hinten, Arme '
        'gestreckt.',
        {'U21': 'Das Gesäß rutscht nach vorn, die Hände bleiben liegen.',
         'O': 'Gesäß 15 cm weiter vorn, Arme gestreckt weit hinter dem Körper; halten, Dehnung vorn in Oberarm und Schulter.',
         'D132': 'Langsam zurück in die Ausgangsposition.'},
        'Hände am Boden, Arme gestreckt, Füße.', 'Ellbogen beugen.'),
       seq_of(_H3170_KEYS), {'cam': [-2.9, 0.0, 0.50], 'target': [0.0, -0.10, 0.36], 'lens': 40, 'knoechel': (0.07, 0.03)},
       props=[G.matte((0.0, -0.10), 'y')],
       soll={'A': {'ellbogenR': (0, 6), 'ellbogenL': (0, 8)}, 'O': {'ellbogenR': (0, 6), 'ellbogenL': (0, 8)},
             'Weg': {'hueftR': ('A', 'O', (0, 15, 0)), 'knoechelR': ('A', 'O', (0, 0, 0))}})


# ---------- #3171 Wadendehnung im Sitzen ----------
# Langsitz, Rumpf mit geradem Rücken aus der Hüfte vor, bis die Hände die Zehen fassen (erste zwei Drittel); dann ziehen sie
# die Zehen 15° zum Körper.
def h3171_sitz(lean, fuss):
    p = CX['body']((0.0, 0.0, 0.10), lean, head=lean * 0.75)
    for sd, sx in (('L', 1), ('R', -1)):
        H = joint(p, 'thigh' + sd)
        L = CX['_blen']('thigh' + sd) + CX['_blen']('shin' + sd) - 3e-4
        x, z = sx * 0.085, 0.075
        p = aok_bein(p, sd, [x, H[1] - math.sqrt(L * L - (x - H[0]) ** 2 - (H[2] - z) ** 2), z], (0.0, 0.0, 1.0), fuss)
    return p


def h3171_schenkel(p, sd, anteil=0.55):
    """Hand flach auf dem Oberschenkel: Punkt, Finger, Handfläche."""
    import numpy as np
    sx = 1 if sd == 'L' else -1
    H, K = np.array(joint(p, 'thigh' + sd)), np.array(joint(p, 'shin' + sd))
    return H + anteil * (K - H) + np.array([sx * 0.02, 0.0, 0.088]), np.array([-sx * 0.15, -1.0, -0.12]), np.array([0.0, 0.0, -1.0])


def h3171_gleiten(p, sd, u, ende, bogen=0.05):
    """Hand vom Oberschenkel (u = 0) über das Bein zum Ende (Punkt, Finger, Handfläche; u = 1)."""
    import numpy as np
    sx = 1 if sd == 'L' else -1
    a = h3171_schenkel(p, sd)
    g, h, f = ((1 - u) * np.array(x) + u * np.array(y) for x, y in zip(a, ende))
    return aok_arm(p, sd, g + np.array([0.0, 0.0, bogen * 4 * u * (1 - u)]), h, f, (sx * 1.0, 0.35, -0.35))


H3171_LEAN = 46.0


def h3171_pose(e):
    import numpy as np
    from lib import _matrix
    e = round(e, 4)
    u, zug = min(1.0, e / 0.7), max(0.0, (e - 0.7) / 0.3)
    u, zug = 0.5 - 0.5 * math.cos(math.pi * u), 0.5 - 0.5 * math.cos(math.pi * zug)
    p = h3171_sitz(H3171_LEAN * u, -15.0 * zug)
    for sd, sx in (('L', 1), ('R', -1)):
        A_, Z = (np.array(x) for x in fk(p, ROOT0)['foot' + sd])
        z = (Z - A_) / np.linalg.norm(Z - A_)
        ende = A_ + H3171_ZEH * z + np.array([sx * 0.030, -0.045, 0.0]), np.array([-sx * 0.05, -0.85, -0.52]), np.array([0.0, 0.3, -1.0])
        p = dict(h3171_gleiten(p, sd, u, ende, 0.09), **{'faust' + sd: round(0.1 + 0.5 * max(0.0, u - 0.6) / 0.4, 3)})
    return p


H3171_ZEH = 0.215                                 # Griffmitte über den Zehenspitzen, ab Sprunggelenk; Finger greifen auf die Sohle

_H3171, _H3171_KEYS = mob_halten(h3171_pose)
aok_mv('ex-seated-calf-stretch', _H3171,
       ('Sitz auf der Matte, Beine gestreckt nebeneinander, Zehen nach oben, Rücken lang, Hände auf den Oberschenkeln.',
        {'U21': 'Der Oberkörper neigt sich mit geradem Rücken aus der Hüfte vor, die Hände gleiten zu den Zehen.',
         'O': 'Die Hände halten die Zehen und ziehen sie 15° zum Körper; halten, Dehnung in den Waden.',
         'D132': 'Zehen loslassen und langsam aufrichten.'},
        'Knie gestreckt, Rücken gerade.', 'Rundrücken.'),
       seq_of(_H3171_KEYS), {'cam': [-2.9, -0.40, 0.50], 'target': [0.0, -0.40, 0.36], 'lens': 40, 'knoechel': (0.07, 0.03)},
       props=[G.matte((0.0, -0.45), 'y')],
       soll={'A': {'knieR': (0, 4), 'rumpf': (0, 3)}, 'O': {'knieR': (0, 4), 'knieL': (0, 4), 'rumpf': (H3171_LEAN, 3)}})


# ---------- #3172 Vierer-Dehnung im Sitzen ----------
# Sitz am Ende der Flachbank, linkes Sprunggelenk auf dem rechten Knie. Das linke Knie sinkt von 55 auf 47 cm unter dem Druck
# der linken Hand, der Rumpf neigt sich mit geradem Rücken 20° vor.
H3172_Y = 0.42                                    # Bankmitte


def h3172_pose(e):
    import numpy as np
    e = round(e, 4)
    p = CX['seated_upright'](0.44, 0.12, 0.0)
    q = CX['body']((0.0, 0.0, 0.53), 20.0 * e, head=14.0 * e)
    p.update({k: q[k] for k in q if not k.startswith(('thigh', 'shin', 'foot'))})
    H, z = joint(p, 'thighR'), 0.088 + CX['_blen']('shinR')            # Schienbein senkrecht, Sohle am Boden
    y = H[1] - math.sqrt(CX['_blen']('thighR') ** 2 - (H[2] - z) ** 2 - (0.10 + H[0]) ** 2)
    p = aok_bein(p, 'R', (-0.10, y, 0.088), (0.0, -1.0, 0.0))
    p['footR'] = dir_to('footR', [0.0, -0.989, -0.148])
    K = np.array(joint(p, 'shinR'))
    kn = K + np.array([-0.055, 0.075, 0.105])

    def bein(w):
        w = math.radians(w)
        return aok_bein(p, 'L', kn, (math.cos(w), -0.35 * math.cos(w), math.sin(w)), 8.0)
    z = 0.55 - 0.08 * e
    p = bein(_bis(lambda w: joint(bein(w), 'shinL')[2] - z, -80.0, 60.0))
    KL, F = np.array(joint(p, 'shinL')), np.array(joint(p, 'footL'))
    s_ = (F - KL) / np.linalg.norm(F - KL)
    oben = np.array([0.0, 0.0, 1.0]) - s_[2] * s_
    oben /= np.linalg.norm(oben)
    p = aok_arm(p, 'L', KL + 0.02 * s_ + 0.072 * oben, (0.35, -1.0, -0.25), -oben, (1.0, 0.5, 0.1))
    return aok_arm(p, 'R', KL + 0.80 * (F - KL) + 0.060 * oben, 0.45 * s_ * -1.0 + np.array([0.0, -1.0, -0.2]), -oben, (-1.0, 0.5, -0.3))


_H3172, _H3172_KEYS = mob_halten(h3172_pose)
aok_mv('ex-seated-figure-four', _H3172,
       ('Aufrechter Sitz am Ende der Flachbank, rechter Fuß flach; das linke Sprunggelenk liegt auf dem rechten Knie, linke '
        'Hand auf dem linken Knie, rechte Hand auf dem linken Unterschenkel.',
        {'U21': 'Die linke Hand drückt das Knie sanft nach unten, der Oberkörper neigt sich mit geradem Rücken vor.',
         'O': 'Linkes Knie 8 cm tiefer, Rumpf 20° vor; halten, Dehnung im linken Gesäß.',
         'D132': 'Langsam zurück in die Ausgangsposition.'},
        'Rücken gerade, rechter Fuß.', 'Rundrücken.'),
       seq_of(_H3172_KEYS), {'cam': [0.0, -3.0, 0.80], 'target': [0.0, 0.0, 0.66], 'lens': 36},
       props=G.flachbank(0.0, H3172_Y),
       soll={'A': {'rumpf': (0, 3), 'knieR': (85, 4)}, 'O': {'rumpf': (20, 3), 'knieR': (85, 4)},
             'Weg': {'knieL': ('A', 'O', (None, None, -8))}})


# ---------- #3173 Dehnung der Oberschenkelrückseite im Sitzen am Boden ----------
# Langsitz wie #3171; der Rumpf neigt sich mit geradem Rücken vor, die Hände gleiten über die Beine zu den Knöcheln.
H3173_LEAN = 50.0


def h3173_pose(e):
    import numpy as np
    e = round(e, 4)
    p = h3171_sitz(H3173_LEAN * e, 0.0)
    for sd, sx in (('L', 1), ('R', -1)):
        K, F = np.array(joint(p, 'shin' + sd)), np.array(joint(p, 'foot' + sd))
        ende = F + 0.12 * (K - F) + np.array([sx * 0.025, 0.0, 0.065]), np.array([-sx * 0.10, -1.0, -0.30]), np.array([-sx * 0.35, 0.0, -1.0])
        p = dict(h3171_gleiten(p, sd, e, ende, 0.02), **{'faust' + sd: round(0.1 + 0.2 * e, 3)})
    return p


_H3173, _H3173_KEYS = mob_halten(h3173_pose)
aok_mv('ex-seated-floor-hamstring-stretch', _H3173,
       ('Sitz auf der Matte, Beine gestreckt nebeneinander, Zehen nach oben, Rücken lang, Hände auf den Oberschenkeln.',
        {'U21': 'Der Oberkörper neigt sich mit geradem Rücken aus der Hüfte vor, die Hände gleiten über die Schienbeine.',
         'O': 'Hände an den Knöcheln, Rumpf 50° vor; halten, Dehnung hinten in den Oberschenkeln.',
         'D132': 'Langsam aufrichten.'},
        'Knie gestreckt, Rücken gerade.', 'Rundrücken.'),
       seq_of(_H3173_KEYS), {'cam': [-2.9, -0.40, 0.50], 'target': [0.0, -0.40, 0.36], 'lens': 40, 'knoechel': (0.07, 0.03)},
       props=[G.matte((0.0, -0.45), 'y')],
       soll={'A': {'knieR': (0, 4), 'rumpf': (0, 3)}, 'O': {'knieR': (0, 4), 'knieL': (0, 4), 'rumpf': (H3173_LEAN, 3)}})


# ---------- #3174 Dehnung der vorderen Schulter im Sitzen ----------
# Wie #3170, die Hände liegen 10 cm weiter hinten und schulterbreit; die Schulterblätter ziehen zusammen, die Brust hebt sich.
def h3174_pose(e):
    return h3170_pose(e, hinten=0.45, breit=0.0, brust=14.0)


_H3174, _H3174_KEYS = mob_halten(h3174_pose)
aok_mv('ex-seated-front-deltoid', _H3174,
       ('Sitz auf der Matte, Knie gebeugt, Füße flach; Hände 35 cm hinter dem Gesäß schulterbreit am Boden, Finger nach '
        'hinten, Arme gestreckt.',
        {'U21': 'Das Gesäß rutscht nach vorn, die Schultern sinken nach hinten unten.',
         'O': 'Gesäß 15 cm weiter vorn, Brust gehoben; halten, Dehnung vorn an den Schultern.',
         'D132': 'Langsam zurück in die Ausgangsposition.'},
        'Hände am Boden, Arme gestreckt, Füße.', 'Ellbogen beugen.'),
       seq_of(_H3174_KEYS), {'cam': [-2.9, 0.0, 0.50], 'target': [0.0, -0.05, 0.36], 'lens': 40, 'knoechel': (0.07, 0.03)},
       props=[G.matte((0.0, -0.10), 'y')],
       soll={'A': {'ellbogenR': (0, 6), 'ellbogenL': (0, 8)}, 'O': {'ellbogenR': (0, 6), 'ellbogenL': (0, 8)},
             'Weg': {'hueftR': ('A', 'O', (0, 15, 0)), 'knoechelR': ('A', 'O', (0, 0, 0))}})


# ---------- #3175 Gesäßdehnung im Sitzen ----------
# Langsitz, rechter Fuß außen neben dem linken Knie. Der Fuß bleibt stehen, das rechte Knie kippt um die Achse Hüfte–Sprunggelenk
# 15 cm nach links hinten zur Brust; der linke Arm legt sich außen um das Knie und zieht.
H3175_FUSS = (0.185, -0.43, 0.088)
H3175_KNIE = (-18.0, 9.0)                         # Kippung des rechten Knies aus der Senkrechten (Grad)


def h3175_pose(e):
    import numpy as np
    e = round(e, 4)
    p = CX['body']((0.0, 0.0, 0.10), -3.0, head=0.0)
    H, L = joint(p, 'thighL'), CX['_blen']('thighL') + CX['_blen']('shinL') - 3e-4
    p = aok_bein(p, 'L', [0.075, H[1] - math.sqrt(L * L - (0.075 - H[0]) ** 2 - (H[2] - 0.075) ** 2), 0.075], (0.0, 0.0, 1.0))
    H = np.array(joint(p, 'thighR'))
    d = np.array(H3175_FUSS) - H
    d /= np.linalg.norm(d)
    oben = np.array([0.0, 0.0, 1.0]) - d[2] * d
    oben /= np.linalg.norm(oben)
    quer = np.cross(d, oben)
    quer = quer if quer[0] > 0 else -quer                                        # nach links hinten, zur linken Brust
    w = math.radians(H3175_KNIE[0] + (H3175_KNIE[1] - H3175_KNIE[0]) * e)
    p = aok_bein(p, 'R', H3175_FUSS, math.cos(w) * oben + math.sin(w) * quer)
    p = mob_fuss(p, 'R', [0.18, -0.97, -0.15], [0.0, 0.0, -1.0])
    K, F = np.array(joint(p, 'shinR')), np.array(joint(p, 'footR'))
    s_ = (F - K) / np.linalg.norm(F - K)
    vorn = -d - (-d @ s_) * s_                                                   # vom Schienbein weg nach vorn
    vorn = -vorn / np.linalg.norm(vorn)
    aussen = np.cross(s_, vorn)
    aussen = aussen if aussen[0] < 0 else -aussen
    # linke Hand: anfangs vorn oben auf dem Knie, dann außen herum
    v = min(1.0, e / 0.8)
    v = v * v * (3 - 2 * v)
    a = math.radians(20.0 + 65.0 * v)
    n = math.cos(a) * vorn + math.sin(a) * aussen
    t = -math.sin(a) * vorn + math.cos(a) * aussen
    p = aok_arm(p, 'L', K + 0.055 * s_ + 0.080 * n, t + 0.15 * s_, -n, (0.9, -0.6, -0.5))
    p['faustL'] = 0.25
    S = np.array(joint(p, 'upperarmR'))
    return aok_arm(p, 'R', [S[0] - 0.05, H3175_HAND, 0.050], (-0.45, 1.0, -0.12), (0.0, 0.0, -1.0), (-0.6, 1.0, 0.0), bis=0.0)


H3175_HAND = 0.21                                 # rechtes Handgelenk hinter den Hüftgelenken

_H3175, _H3175_KEYS = mob_halten(h3175_pose)
aok_mv('ex-seated-glute', _H3175,
       ('Sitz auf der Matte, linkes Bein gestreckt, rechter Fuß außen neben dem linken Knie aufgestellt; rechte Hand hinter dem '
        'Gesäß am Boden, linke Hand am rechten Knie.',
        {'U21': 'Der linke Arm legt sich außen um das rechte Knie und zieht es zur linken Brust.',
         'O': 'Rechtes Knie 15 cm näher an der Brust, Oberkörper aufrecht; halten, Dehnung im rechten Gesäß.',
         'D132': 'Langsam zurück in die Ausgangsposition.'},
        'Rücken gerade, rechter Fuß am Boden, linkes Bein gestreckt.', 'Rundrücken.'),
       seq_of(_H3175_KEYS), {'cam': [-2.1, -2.1, 0.60], 'target': [0.0, -0.20, 0.38], 'lens': 40, 'knoechel': (0.07, 0.03)},
       props=[G.matte((0.0, -0.35), 'y')],
       soll={'A': {'rumpf': (-3, 3), 'knieL': (0, 4)}, 'O': {'rumpf': (-3, 3), 'knieL': (0, 4)},
             'Weg': {'knoechelR': ('A', 'O', (0, 0, 0))}})


# ---------- #3176 Dehnung von Oberschenkelrückseite und Wade im Sitzen ----------
# Langsitz, Handtuch um beide Fußballen. Der Rumpf neigt sich mit geradem Rücken 30° vor, das gespannte Handtuch zieht die Zehen
# 15° zum Körper; es bleibt gleich lang, darum gehen die Hände mit den Füßen.
H3176_SOHLE = {'L': (0.150, -0.112, -0.002), 'R': (-0.150, -0.112, -0.002)}        # Handtuch außen am Fußballen, Ruhepose
H3176_TUCH, H3176_ENDE, H3176_FARBE = 0.36, 1, '#C9CED8'


def h3176_pose(e):
    import numpy as np
    from ablauf_lib import carried
    e = round(e, 4)
    p = h3171_sitz(30.0 * e, -15.0 * e)
    for sd, sx in (('L', 1), ('R', -1)):
        b = np.array(carried(p, 'foot' + sd, H3176_SOHLE[sd]))
        innen = np.array(carried(p, 'foot' + sd, (sx * 0.045,) + H3176_SOHLE[sd][1:]))
        S = np.array(joint(p, 'upperarm' + sd))
        r = S + np.array([0.0, -0.05, -0.16 - 0.06 * e]) - b                     # zum Bauch hin
        d = r / np.linalg.norm(r)
        p = aok_arm(p, sd, b + H3176_TUCH * d, -d + np.array([0.0, 0.0, 0.20]), (-sx * 1.0, 0.0, -0.2), (sx * 0.7, 0.6, -0.8))
        p['faust' + sd] = 1.0
        for n, v in (('S', b), ('I', innen)):
            for i, c in enumerate('xyz'):
                p[n + sd + c] = round(float(v[i]), 4)
    return p


def h3176_props():
    from lib import _skeleton
    out = [dict(G.rohr('p:SL', 'p:IL', 0.014, H3176_FARBE), frei=True), dict(G.rohr('p:SR', 'p:IR', 0.014, H3176_FARBE), frei=True),
           dict(G.rohr('p:IL', 'p:IR', 0.014, H3176_FARBE), frei=True)]
    for sd in 'LR':
        h0, u, q = griffseite._griffachse(sd)
        m = h0 + 0.45 * (_skeleton()['hand' + sd]['tail'] - h0)
        q = q if sd == 'L' else -q                                                # das freie Ende hängt unten aus der Faust
        out.append(G.rohr(on('hand' + sd, [float(v) for v in m - H3176_ENDE * 0.040 * q]),
                          on('hand' + sd, [float(v) for v in m + H3176_ENDE * 0.100 * q]), 0.0145, H3176_FARBE))
        out.append(dict(G.rohr(on('hand' + sd, [float(v) for v in m]), 'p:S' + sd, 0.014, H3176_FARBE), frei=True))
    return out


_H3176, _H3176_KEYS = mob_halten(h3176_pose)
aok_mv('ex-seated-hamstring-and-calf-stretch', _H3176,
       ('Sitz auf der Matte, Beine gestreckt nebeneinander, Rücken lang; Handtuch um beide Fußballen, je ein Ende in jeder '
        'Hand.',
        {'U21': 'Der Oberkörper neigt sich mit geradem Rücken vor, das Handtuch zieht die Zehen zum Körper.',
         'O': 'Rumpf 30° vor, Zehen 15° angezogen; halten, Dehnung in Wade und Oberschenkelrückseite.',
         'D132': 'Zug lösen und langsam aufrichten.'},
        'Knie gestreckt, Rücken gerade.', 'Rundrücken.'),
       seq_of(_H3176_KEYS), {'cam': [-2.8, -0.95, 0.70], 'target': [0.0, -0.45, 0.36], 'lens': 40, 'knoechel': (0.07, 0.03)},
       props=[G.matte((0.0, -0.45), 'y')] + h3176_props(),
       soll={'A': {'knieR': (0, 4), 'rumpf': (0, 3)}, 'O': {'knieR': (0, 4), 'knieL': (0, 4), 'rumpf': (30, 3)}})


# ---------- #3177 Dehnung der Oberschenkelrückseite im Sitzen ----------
# Wie #3173, nur 35° vor; die Hände gleiten bis auf die Schienbeine.
def h3177_pose(e):
    import numpy as np
    e = round(e, 4)
    p = h3171_sitz(35.0 * e, 0.0)
    for sd, sx in (('L', 1), ('R', -1)):
        K, F = np.array(joint(p, 'shin' + sd)), np.array(joint(p, 'foot' + sd))
        ende = K + 0.33 * (F - K) + np.array([sx * 0.018, 0.0, 0.066]), np.array([-sx * 0.12, -1.0, -0.15]), np.array([-sx * 0.25, 0.0, -1.0])
        p = dict(h3171_gleiten(p, sd, e, ende, 0.02), **{'faust' + sd: round(0.1 + 0.15 * e, 3)})
    return p


_H3177, _H3177_KEYS = mob_halten(h3177_pose)
aok_mv('ex-seated-hamstring', _H3177,
       ('Sitz auf der Matte, Beine gestreckt zusammen, Zehen nach oben, Rücken lang, Hände auf den Oberschenkeln.',
        {'U21': 'Der Oberkörper neigt sich mit langem Rücken aus der Hüfte vor, die Hände gleiten zu den Schienbeinen.',
         'O': 'Rumpf 35° vor, Hände auf den Schienbeinen; halten, Dehnung hinten in den Oberschenkeln.',
         'D132': 'Langsam aufrichten.'},
        'Knie gestreckt, Rücken gerade.', 'Rundrücken; Wippen.'),
       seq_of(_H3177_KEYS), {'cam': [-2.9, -0.40, 0.50], 'target': [0.0, -0.40, 0.36], 'lens': 40, 'knoechel': (0.07, 0.03)},
       props=[G.matte((0.0, -0.45), 'y')],
       soll={'A': {'knieR': (0, 4), 'rumpf': (0, 3)}, 'O': {'knieR': (0, 4), 'knieL': (0, 4), 'rumpf': (35, 3)}})


# ---------- #3178 Nackenwiderstand sitzend mit Kopfgeschirr ----------
# Sitz am Bankende, Rumpf 30° vor, Hände auf den Knien. Kopfgeschirr: Stirnring über dem Visier, Scheitelriemen und zwei
# Seitenriemen vor den Ohren mit Ringen; daran hängt senkrecht die Kette durch die Bohrung einer 5-kg-Scheibe (Ø 23 cm). Der
# Kopf hebt sich vom Kinn an der Brust (40° gebeugt) bis 15° über die Rückenlinie.
H3178_WEG, H3178_RING, H3178_KETTE = (40.0, -15.0), 0.176, 0.47                   # Ring am Helm (halbe Breite), Kette bis zum Rand
H3178_VORN = (-0.055, -0.060)                     # Ringe am Helm: y und z gegen die Helmmitte
H3178_GURT, H3178_STAHL = '#8A5A2B', '#B8BEC9'


def h3178_sitz(lean, breit=0.12):
    """Sitz auf 44 cm Höhe, Rumpf lean Grad vor, Füße flach am Boden unter den Knien (Mitten 2 × breit)."""
    p = CX['body']((0.0, 0.0, 0.53), lean, head=lean)
    for sd, sx in (('L', 1), ('R', -1)):
        H, z, x = joint(p, 'thigh' + sd), 0.088 + CX['_blen']('shin' + sd), sx * breit
        y = H[1] - math.sqrt(CX['_blen']('thigh' + sd) ** 2 - (H[2] - z) ** 2 - (x - H[0]) ** 2)
        p = aok_bein(p, sd, (x, y, 0.088), (x - H[0], y - H[1], 0.0))
        w = math.radians(100.0 * (breit - 0.12))
        p['foot' + sd] = dir_to('foot' + sd, [sx * 0.989 * math.sin(w), -0.989 * math.cos(w), -0.148])
    return p


def h3178_pose(e):
    import numpy as np
    from ablauf_lib import carried, turn
    e = round(e, 4)
    p = h3178_sitz(30.0, 0.24)
    w = H3178_WEG[0] + (H3178_WEG[1] - H3178_WEG[0]) * e
    p = turn(turn(p, ['neck'], 0.45 * w, 'x'), ['head'], w, 'x')
    for sd, sx in (('L', 1), ('R', -1)):
        H, K = (np.array(joint(p, n + sd)) for n in ('thigh', 'shin'))
        t = (K - H) / np.linalg.norm(K - H)
        oben = np.array([0.0, 0.0, 1.0]) - t[2] * t
        oben /= np.linalg.norm(oben)
        p = aok_arm(p, sd, H + 0.90 * (K - H) + 0.078 * oben, t - 0.15 * oben, -oben, (sx * 1.0, 0.5, 0.1))
        p['faust' + sd] = 0.2
    a = np.array(carried(p, 'head', h3178_ring(1)))
    for c, v in zip('xyz', (0.0, a[1], a[2] - H3178_KETTE - 0.115)):              # Scheibenmitte lotrecht unter den Ringen
        p['HS' + c] = round(float(v), 4)
    return p


def h3178_ring(sx):
    return [sx * H3178_RING, H3117_HELM[1] + H3178_VORN[0], H3117_HELM[2] + H3178_VORN[1]]


def h3178_props():
    """Riemen auf dem Helm, Ringe, Kette aus abwechselnd hochkanten Gliedern, Scheibe."""
    import numpy as np
    c, r = np.array(H3117_HELM), 0.172

    def auf(v):
        v = np.array(v, float)
        return on('head', [round(float(x), 4) for x in c + r * v / np.linalg.norm(v)])

    def riemen(pts, b=0.0075):
        return [dict(G.rohr(auf(u), auf(v), b, H3178_GURT), frei=True) for u, v in zip(pts, pts[1:])]
    ringel = [(math.cos(math.radians(w)), math.sin(math.radians(w)), 0.62) for w in range(0, 361, 6)]
    out = riemen(ringel)
    out += riemen([(math.cos(math.radians(w)), 0.0, math.sin(math.radians(w))) for w in range(38, 143, 8)])
    for sx in (1, -1):
        ende = np.array(h3178_ring(sx)) - c
        oben = np.array([sx * 0.80, -0.28, 0.45])
        out += riemen([(1 - t) * oben / np.linalg.norm(oben) + t * ende / np.linalg.norm(ende) for t in np.linspace(0.0, 1.0, 9)])
        rg = np.array(h3178_ring(sx))
        out.append(dict(G.rohr(on('head', list(rg + [sx * -0.004, 0, 0])), on('head', list(rg + [sx * 0.010, 0, 0])), 0.016,
                               H3178_STAHL, 0.9), frei=True))
        u, v = np.array([sx * H3178_RING, 0.0, 0.115 + H3178_KETTE]), np.array([sx * 0.016, 0.0, 0.115])
        n = 16
        for k in range(n):
            a, b = u + (v - u) * (k - 0.1) / n, u + (v - u) * (k + 1.1) / n
            for dy in ((-0.007, 0.007) if k % 2 else (0.0,)):
                out.append(dict(G.rohr({'at': 'p:HS', 'off': [round(float(x), 4) for x in a + [0, dy, 0]]},
                                       {'at': 'p:HS', 'off': [round(float(x), 4) for x in b + [0, dy, 0]]}, 0.0035, H3178_STAHL, 0.9),
                                frei=True))
        out.append(dict(G.rohr({'at': 'p:HS', 'off': [sx * 0.016, 0.0, 0.12]}, {'at': 'p:HS', 'off': [sx * 0.016, 0.0, 0.0]}, 0.005,
                               H3178_STAHL, 0.9), frei=True))
    for b, r_, farbe, metall in ((0.010, 0.115, '#3A3F4A', 0.4), (0.012, 0.095, '#6B7280', 0.5), (0.0135, 0.045, '#3A3F4A', 0.4),
                                 (0.0145, 0.025, H3178_STAHL, 0.9)):
        out.append(dict(G.rohr({'at': 'p:HS', 'off': [-b, 0.0, 0.0]}, {'at': 'p:HS', 'off': [b, 0.0, 0.0]}, r_, farbe, metall), frei=True))
    return out


_H3178, _H3178_KEYS = _updown(h3178_pose, 29, 0, 43)
aok_mv('ex-seated-head-harness-neck-resistance', _H3178,
       ('Sitz am Bankende, Füße breit und flach, Oberkörper 30° vor, Hände auf den Knien; Kopfgeschirr am Kopf, Kinn zur Brust, '
        'eine 5-kg-Scheibe hängt an der Kette zwischen den Knien.',
        {'O': 'Der Kopf richtet sich langsam bis 15° über die Rückenlinie auf, die Scheibe steigt.',
         'D51': 'Langsam senken, bis das Kinn wieder zur Brust zeigt.'},
        'Rumpf, Hände auf den Knien.', 'Ruck; schwere Last.'),
       seq_of(_H3178_KEYS), {'cam': [-2.6, -1.6, 0.95], 'target': [0.0, -0.20, 0.68], 'lens': 40},
       props=G.flachbank(0.0, H3172_Y) + h3178_props(),
       soll={'A': {'rumpf': (30, 3)}, 'O': {'rumpf': (30, 3)}, 'Weg': {'schulterR': ('A', 'O', (0, 0, 0))}})


# ---------- #3179 Überkopf-Dehnung im Sitzen ----------
# Aufrechter Sitz auf dem Stuhl. Die Hände gehen von den Oberschenkeln vorn im Bogen nach oben, die Finger verschränken sich
# unterwegs, die Handflächen drehen dabei über vorn nach oben.
def h3179_pose(e):
    import numpy as np
    from ablauf_lib import turn
    e = round(e, 4)
    p = h3178_sitz(2.0)
    for sd, sx in (('L', 1), ('R', -1)):
        q = turn(p, ['clav' + sd], -sx * 14.0 * e, 'y')
        S0, S = np.array(joint(p, 'upperarm' + sd)), np.array(joint(q, 'upperarm' + sd))
        H, K = (np.array(joint(p, n + sd)) for n in ('thigh', 'shin'))
        t = (K - H) / np.linalg.norm(K - H)
        g0 = H + 0.62 * (K - H) + np.array([0.0, 0.0, 0.082]) - S0
        W1 = np.array([sx * 0.115, 0.045 + (0.012 if sd == 'L' else 0.0), 0.0]) + np.array([-S[0], 0.0, 0.505])
        a0, a1 = math.atan2(-g0[1], -g0[2]), math.pi + math.atan2(W1[1], W1[2])
        # Winkel im Profil von unten über vorn nach oben, Abstand und seitliche Lage gehen mit
        a = a0 + (a1 - a0) * e
        r = math.hypot(g0[1], g0[2]) + (math.hypot(W1[1], W1[2]) - math.hypot(g0[1], g0[2])) * e
        r += 0.05 * math.sin(math.pi * e)
        x0, x1 = S0[0] + g0[0], S[0] + W1[0]
        v = min(1.0, e / 0.6)
        x = x0 + (x1 - x0) * v * v * (3 - 2 * v)
        f = math.pi * e
        b = math.radians(80.0) * v * v * (3 - 2 * v)
        finger = math.cos(b) * np.array([0.0, -math.cos(f), math.sin(f)]) + math.sin(b) * np.array([-sx, 0.0, 0.0])
        flaeche = np.array([0.0, -math.sin(f), -math.cos(f)])
        z = np.array([x, S[1] - r * math.sin(a), S[2] - r * math.cos(a)])
        p = aok_arm(q, sd, z, finger, flaeche, (sx * 1.0, 0.8 * (1 - e) + 0.25 * e, -0.4 * (1 - e) + 0.1 * e), bis=0.45 * (1 - v))
    return p


_H3179, _H3179_KEYS = mob_halten(h3179_pose)
aok_mv('ex-seated-overhead-stretch', _H3179,
       ('Aufrechter Sitz auf dem Stuhl, Füße flach, Hände auf den Oberschenkeln.',
        {'U21': 'Die Hände verschränken sich und gehen im Bogen vorn nach oben, die Handflächen drehen nach oben.',
         'O': 'Hände verschränkt über dem Kopf, Handflächen zur Decke; lang nach oben strecken und halten.',
         'D132': 'Im Bogen zurück auf die Oberschenkel.'},
        'Rücken gerade, Füße flach.', 'Hohlkreuz.'),
       seq_of(_H3179_KEYS), {'cam': [-3.2, -1.2, 1.20], 'target': [0.0, -0.10, 0.80], 'lens': 38},
       props=G.stuhl_vorn((0.0, 0.17)),
       soll={'A': {'rumpf': (2, 3)}, 'O': {'rumpf': (2, 3), 'schultern_quer': (0, 2)}})


# ---------- #3180 Schulterstreckungs-Dehnung im Sitzen ----------
# Wie #3170, aber die Hände liegen schulterbreit 30 cm hinter dem Gesäß und die Hüfte rutscht 20 statt 15 cm vor.
def h3180_pose(e):
    return h3170_pose(e * 0.20 / 0.15, hinten=0.40, breit=0.0, brust=6.0)


_H3180, _H3180_KEYS = mob_halten(h3180_pose)
aok_mv('ex-seated-shoulder-extension-stretch', _H3180,
       ('Sitz auf der Matte, Knie gebeugt, Füße flach; Hände 30 cm hinter dem Gesäß schulterbreit am Boden, Finger nach '
        'hinten, Arme gestreckt.',
        {'U21': 'Die Hüfte rutscht nach vorn, die Schultern sinken nach hinten unten.',
         'O': 'Hüfte 20 cm weiter vorn, Arme gestreckt weit hinter dem Körper; halten, Dehnung vorn an den Schultern.',
         'D132': 'Langsam zurück in die Ausgangsposition.'},
        'Hände am Boden, Arme gestreckt, Füße.', 'Ellbogen beugen.'),
       seq_of(_H3180_KEYS), {'cam': [-2.9, 0.0, 0.50], 'target': [0.0, -0.10, 0.36], 'lens': 40, 'knoechel': (0.07, 0.03)},
       props=[G.matte((0.0, -0.10), 'y')],
       soll={'A': {'ellbogenR': (0, 6), 'ellbogenL': (0, 8)}, 'O': {'ellbogenR': (0, 6), 'ellbogenL': (0, 8)},
             'Weg': {'hueftR': ('A', 'O', (0, 20, 0)), 'knoechelR': ('A', 'O', (0, 0, 0)), 'griffR': ('A', 'O', (0, 0, 0))}})


# ---------- #3181 Shinbox-Innenrotations-Dehnung ----------
# 90/90-Sitz: linker Unterschenkel quer vor dem Körper, rechter Oberschenkel zur Seite, Unterschenkel nach hinten. Becken und
# Beine liegen still; der Rumpf dreht von der Wirbelsäule aus zum rechten Bein und neigt sich 20° darüber. Die Hände gehen
# von den Oberschenkeln auf die Matte vor und hinter dem rechten Oberschenkel.
H3181_DREH, H3181_NEIG = 55.0, 20.0


def h3181_sitz():
    p = CX['body']((0.0, 0.0, 0.115), 0.0, head=2.0)
    p = aok_bein(p, 'L', (-0.27, -0.48, 0.055), (1.0, -0.55, -0.06))
    p = mob_fuss(p, 'L', (-0.35, -0.94, -0.05), (-0.94, 0.35, 0.0))
    p = aok_bein(p, 'R', (-0.54, 0.39, 0.055), (-1.0, -0.55, -0.06))
    return mob_fuss(p, 'R', (-0.80, 0.60, -0.05), (0.60, 0.80, 0.0))


def h3181_pose(e):
    import numpy as np
    from ablauf_lib import turn, turn_about
    e = round(e, 4)
    p = h3181_sitz()
    w = math.radians(H3181_DREH)
    quer = (-math.cos(w), math.sin(w), 0.0)                     # Achse waagrecht, quer zur Blickrichtung am Ende
    for bones, d, n in ((['spine'], 0.30, 1.05), (['chest'], 0.65, 1.45), ([b for b in CF['UPPER'] if b != 'chest'], 1.0, 1.6)):
        p = turn_about(turn(p, bones, -H3181_DREH * d * e, 'z'), bones, quer, H3181_NEIG * n * e)
    bogen = 0.06 * math.sin(math.pi * e)
    for sd, sx, a, b in (('L', 1, H3181_L, (-0.29, -0.25, 0.035)), ('R', -1, H3181_R, (-0.33, 0.17, 0.035))):
        g = np.array(a) + e * (np.array(b) - np.array(a)) + np.array([0.0, 0.0, bogen])
        f0 = np.array([-0.15, -1.0, -0.20]) if sd == 'L' else np.array([-1.0, -0.25, -0.20])
        f1 = np.array([-0.9, -0.5, -0.06]) if sd == 'L' else np.array([-0.95, 0.1, -0.06])
        p = aok_arm(p, sd, g, (1 - e) * f0 + e * f1, (0.0, 0.0, -1.0), (sx * 1.0, 0.7, -0.1))
        p['faust' + sd] = 0.1
    return p


H3181_L, H3181_R = (0.13, -0.24, 0.185), (-0.33, -0.05, 0.185)
_H3181, _H3181_KEYS = mob_halten(h3181_pose)
aok_mv('ex-shinbox-ir-stretch', _H3181,
       ('Sitz auf der Matte: linker Unterschenkel quer vor dem Körper, Knie 90°; rechtes Bein seitlich hinten, Knie 90°; Rumpf '
        'aufrecht, Hände auf den Oberschenkeln.',
        {'U21': 'Der Oberkörper dreht zum rechten Bein.',
         'O': 'Der Oberkörper ist 20° über den rechten Oberschenkel geneigt, die Hände stützen davor und dahinter; halten, '
              'Dehnung in der rechten Hüfte.',
         'D132': 'Langsam zurück in die Ausgangsposition.'},
        'Knie am Boden, Becken.', 'Becken kippt.'),
       seq_of(_H3181_KEYS), {'cam': [-1.5, -2.2, 2.00], 'target': [-0.10, -0.03, 0.30], 'lens': 40, 'knoechel': (0.05, 0.03)},
       props=[G.matte((-0.1, -0.03), 'x')],
       soll={'A': {'knieL': (90, 8), 'knieR': (90, 8), 'rumpf': (0, 4), 'becken_quer': (0, 2)},
             'O': {'knieL': (90, 8), 'knieR': (90, 8), 'rumpf': (-20, 5), 'becken_quer': (0, 2)}})


# ---------- #3182 Schulterkreisen ----------
# Stand, Arme hängen. Die Schultergelenke laufen auf Kreisen von 8 cm in der Seitenebene, Anfang unten: 2 s rückwärts (vorn hoch,
# hinten tief), 2 s vorwärts. Die Schlüsselbeine führen, die Arme hängen senkrecht mit.
H3182_R = 0.04


def h3182_pose(w):
    """w: Winkel auf dem Kreis (0 unten, 90 vorn, 180 oben, 270 hinten)."""
    p = SR['srh_stand']()
    f, w = fk(p, ROOT0), math.radians(w)
    for sd, sx in (('L', 1), ('R', -1)):
        a, b = f['clav' + sd]
        y, z = b[1] - a[1] - H3182_R * math.sin(w), b[2] - a[2] + H3182_R * (1 - math.cos(w))
        p['clav' + sd] = dir_to('clav' + sd, [sx * math.sqrt(math.dist(a, b) ** 2 - y * y - z * z), y, z])
        p = SR['srh_arm'](p, sd, (sx * 0.13, 0.0, -1.0), (-sx * 1.0, 0.0, -0.13))
        p['faust' + sd] = 0.2
    return p


def h3182_keys():
    u = lambda t: 360.0 * (0.5 - 0.5 * math.cos(math.pi * t / 48))  # noqa: E731
    return timed([(f, 'A' if f == 0 else 'K%d' % f, h3182_pose(u(f) if f <= 48 else 360.0 - u(f - 48))) for f in range(0, 96, 3)], 96)


_H3182, _H3182_KEYS = h3182_keys()
aok_mv('ex-shoulder-circles', _H3182,
       ('Stand, Füße hüftbreit (Fersen 25 cm), Knie locker, Rumpf aufrecht, Schultern unten, Arme hängen.',
        {'K24': 'Rückwärts: Schultern vorn hoch, nach hinten und wieder tief, Kreis 8 cm.',
         'K72': 'Vorwärts: hinten hoch, nach vorn und wieder tief.'},
        'Arme hängen locker, Rumpf und Kopf.', 'Arme schwingen.'),
       seq_of(_H3182_KEYS), {'cam': [-2.4, -0.9, 1.50], 'target': [0.0, 0.0, 1.38], 'lens': 72},
       soll={'A': {'ellbogenR': (0, 4), 'rumpf': (0, 3)}, 'K24': {'ellbogenR': (0, 4), 'rumpf': (0, 3)},
             'Weg': {'schulterR': ('A', 'K24', (None, 0, 8))}})


# ---------- #3183 Schulter-Dislocates ----------
# Stand, Holzstab 150 cm (Ø 25 mm) im Obergriff 120 cm. Die gestreckten Arme kreisen um die Querachse der Schultern: vor der
# Hüfte, über den Kopf, bis hinter das Gesäß und zurück. Über dem Kopf heben sich die Schultern etwas.
H3183_WEG = (20.0, 335.0)                         # Winkel ab der Senkrechten nach unten, 90 = vorn, 180 = oben


def h3183_pose(e):
    import numpy as np
    import armdrehung as A
    from ablauf_lib import turn
    phi = math.radians(H3183_WEG[0] + (H3183_WEG[1] - H3183_WEG[0]) * round(e, 4))
    hoch = 14.0 * max(0.0, -math.cos(phi))
    p = SR['srh_stand']()
    p = turn(turn(p, ['clavL'], -hoch, 'y'), ['clavR'], hoch, 'y')

    def griff(sd, w):
        sx = 1 if sd == 'L' else -1
        d = [sx * math.sin(w), -math.cos(w) * math.sin(phi), -math.cos(w) * math.cos(phi)]
        return h3167_griff(joint(p, 'upperarm' + sd), sd, d, np.array([-1.0, 0.0, 0.0]))
    lage = {sd: griff(sd, _bis(lambda w: abs(griff(sd, w)[0][0]) - 0.60, 0.1, 1.2)) for sd in 'LR'}  # noqa: B023
    gl, gr = lage['L'][0], lage['R'][0]
    s_ = A._norm(gr - gl)
    for sd, sx in (('L', 1), ('R', -1)):
        _, h, W = lage[sd]
        d, aus = A._norm(W - np.array(joint(p, 'upperarm' + sd))), np.array([float(sx), 0.0, 0.0])
        p = aok_arm(p, sd, W, h, np.cross([1.0, 0.0, 0.0], h), A._norm(aus - (aus @ d) * d), bis=0.0)
    m = (gl + gr) / 2
    return dict(p, **{n + c: round(float(v[i]), 4) for n, v in (('SA', m - 0.75 * s_), ('SB', m + 0.75 * s_))
                      for i, c in enumerate('xyz')})


def h3183_keys():
    return timed([(f, 'A' if f == 0 else 'K%d' % f, h3183_pose(0.5 - 0.5 * math.cos(math.pi * f / 48))) for f in range(0, 96, 2)], 96)


_H3183, _H3183_KEYS = h3183_keys()
aok_mv('ex-shoulder-dislocates', _H3183,
       ('Stand, Füße hüftbreit, Knie locker, Rumpf aufrecht, Schultern unten; Holzstab 150 cm vor der Hüfte, Obergriff '
        '120 cm, Arme gestreckt.',
        {'K24': 'Der Stab geht mit gestreckten Armen im Halbkreis über den Kopf.',
         'K48': 'Der Stab ist hinter dem Gesäß angekommen.',
         'K72': 'Auf demselben Weg über den Kopf zurück.'},
        'Arme gestreckt, Rumpf.', 'Ellbogen beugen; Hohlkreuz.'),
       seq_of(_H3183_KEYS), {'cam': [-3.0, -2.2, 1.40], 'target': [0.0, 0.0, 1.02], 'lens': 32},
       props=[G.rohr('p:SA', 'p:SB', 0.0125, G.HOLZ)],
       soll={n: {'ellbogenR': (0, 4), 'ellbogenL': (0, 4), 'rumpf': (0, 3)} for n in ('A', 'K24', 'K48')})


# ---------- #3184 Schulterpendeln mit Kurzhantel ----------
# Stand, Oberkörper 80° vorgebeugt, linke Hand auf der Stuhllehne. Der Rumpf schaukelt auf einem Kreis von 3 cm, der rechte Arm
# hängt gestreckt und pendelt im gleichen Takt mit: 3 Kreise zu je 2 s, Hantel 2 kg auf 25 cm Durchmesser.
H3184_STUHL = (0.27, -0.81)


def h3184_pose(w):
    import numpy as np
    w = math.radians(w)
    k = np.array([math.cos(w), math.sin(w), 0.0])
    p = CX['body']((0.015 * k[0], 0.07 + 0.015 * k[1], 0.895), 80.0, head=72.0)
    for sd, sx in (('L', 1), ('R', -1)):
        p = aok_bein(p, sd, (sx * 0.125, 0.0, 0.088), (0.0, -1.0, 0.0))
        p = mob_fuss(p, sd, [sx * 0.10, -1.0, -0.15], [0.0, 0.0, -1.0])
    p = aok_arm(p, 'L', (H3184_STUHL[0] - 0.02, H3184_STUHL[1] + 0.01, 0.925), (0.0, -1.0, -0.15), (0.0, 0.10, -1.0), (1.0, 0.3, -0.5))
    S, lang = np.array(joint(p, 'upperarmR')), CA['_arm_len']('R') - 0.003
    x, y = 0.115 * k[0], 0.115 * k[1]                            # dazu 1,5 cm Rumpf: Kreis der Hantel 25 cm
    d = np.array([x, y, -math.sqrt((lang + 0.045) ** 2 - x * x - y * y)]) / (lang + 0.045)
    p = aok_arm(p, 'R', S + lang * d, d, (1.0, 0.0, 0.0), (-0.2, 1.0, 0.0), bis=0.0)
    return dict(p, faustL=0.35, faustR=1.0)


_H3184, _H3184_KEYS = timed([(f, 'A' if f == 0 else 'K%d' % f, h3184_pose(7.5 * f)) for f in range(0, 144, 4)], 144)
aok_mv('ex-shoulder-dumbbell-pendular-exercise', _H3184,
       ('Stand, Oberkörper 80° vorgebeugt, linke Hand auf der Stuhllehne; der rechte Arm hängt locker und hält eine '
        '2-kg-Kurzhantel.',
        {'K12': 'Der Oberkörper schaukelt 3 cm, der Arm pendelt passiv mit: Kreis mit 25 cm Durchmesser.',
         'K72': 'Drei Kreise, einer alle 2 Sekunden.'},
        'Arm locker, linke Hand auf der Lehne, Füße.', 'Kreise aus Muskelkraft.'),
       seq_of(_H3184_KEYS), {'cam': [-2.9, -0.9, 0.80], 'target': [0.0, -0.25, 0.55], 'lens': 36},
       props=G.stuhl_vorn(H3184_STUHL) + SR['srh_db']('R', 0.20, 0.05, 0.035),
       soll={'A': {'rumpf': (80, 5), 'ellbogenR': (5, 6)},
             'Weg': {'griffR': ('A', 'K24', (-25, 0, 0)), 'hueftR': ('A', 'K24', (-3, 0, 0))}})


# ---------- #3185 Schulterheben (Dehnung) ----------
# Stand, Arme hängen. Nur der Schultergürtel arbeitet: Die Schultern steigen 8 cm zu den Ohren, halten kurz und fallen.
def h3185_pose(e):
    e = round(e, 4)
    p = SR['heben'](SR['srh_stand'](), [0.0, 0.0, 0.08 * e])
    for sd, sx in (('L', 1), ('R', -1)):
        p = SR['srh_arm'](p, sd, [sx * (0.13 + 0.05 * e), -0.03, -1.0], [-sx * 1.0, 0.0, 0.0])
    return p


_H3185, _H3185_KEYS = _updown(h3185_pose, 19, 24, 29)
aok_mv('ex-shoulder-raise', _H3185,
       ('Stand, Füße hüftbreit, Knie locker, Rumpf aufrecht, Schultern unten, Arme hängen.',
        {'O': 'Die Schultern sind 8 cm hoch zu den Ohren gezogen; kurz halten.',
         'D49': 'Schultern fallen lassen.'},
        'Arme hängen, Kopf und Rumpf aufrecht.', 'Kopf nach vorn.'),
       seq_of(_H3185_KEYS), {'cam': [0.0, -3.0, 1.50], 'target': [0.0, 0.0, 1.25], 'lens': 40},
       soll={'A': {'rumpf': (0, 3), 'ellbogenR': (0, 3)}, 'O': {'rumpf': (0, 3), 'ellbogenR': (0, 3)},
             'Weg': {'schulterR': ('A', 'O', (None, None, 8)), 'schulterL': ('A', 'O', (None, None, 8)),
                     'kopf': ('A', 'O', (0, 0, 0))}})
M['a-shoulder-raise'].update(cam=[0.0, -3.0, 1.50], target=[0.0, 0.0, 1.36], lens=58)     # nah, die 8 cm sollen auffallen


# ---------- #3186 Schulterdehnung ----------
# Dieselbe Bewegung wie #3080: linker Arm quer vor die Brust, die rechte Hand zieht ihn am Oberarm heran.
_H3186, _H3186_KEYS = mob_halten(dls_pose)
aok_mv('ex-shoulder-stretch', _H3186,
       ('Stand hüftbreit, Knie locker, Rumpf aufrecht; linker Arm gestreckt auf Schulterhöhe zur Seite, rechter Arm hängt.',
        {'U24': 'Der linke Arm ist quer vor der Brust, die rechte Hand fasst ihn von vorn über dem Ellbogen.',
         'O': 'Die rechte Hand zieht den gestreckten linken Arm heran; halten, Dehnung hinten an der linken Schulter.',
         'D132': 'Langsam zurück in die Ausgangsposition.'},
        'Rumpf, Schultern unten.', 'Rumpf dreht.'),
       seq_of(_H3186_KEYS), {'cam': [0.0, -3.2, 1.40], 'target': [0.0, 0.0, 1.10], 'lens': 40},
       soll={'A': {'ellbogenL': (0, 3)}, 'O': {'ellbogenL': (0, 3), 'rumpf': (0, 3)}})


# ---------- #3187 Seitliches Beinheben ----------
# Stand neben der Wand, linke Hand auf 125 cm daran, rechte Hand an der Hüfte (ein hängender Arm wäre dem Bein im Weg). Das
# gestreckte rechte Bein hebt sich 40° zur Seite; Becken und Rumpf bleiben.
def h3187_pose(e):
    import numpy as np
    from ablauf_lib import turn_about
    e = round(e, 4)
    p = CX['stand'](0.0, {'L': (0.09, 0.0), 'R': (-0.09, 0.0)}, 3.0, knee_leg='L')
    p = LU['hands_on_hips'](p)
    p = aok_bein(p, 'L', joint(p, 'footL'), (0.0, -1.0, 0.0))
    p['footL'] = dir_to('footL', [0.0, -0.989, -0.148])
    A_, H = np.array(joint(p, 'footR')), np.array(joint(p, 'thighR'))
    v = A_ - H
    w0 = math.atan2(-v[0], -v[2])
    w = w0 + (math.radians(40.0) - w0) * e
    r = math.hypot(v[0], v[2]) * (1 - e) + math.sqrt(WDW_BEIN ** 2 - v[1] ** 2) * e
    p = aok_bein(p, 'R', H + np.array([-r * math.sin(w), v[1], -r * math.cos(w)]), (0.0, -1.0, 0.0))
    p['footR'] = dir_to('footR', [0.0, -0.989, -0.148])
    p = turn_about(p, ['footR'], [0.0, 1.0, 0.0], math.degrees(w - w0))
    return aok_arm(p, 'L', (FLR_WAND - 0.020, -0.18, 1.25), (-0.10, -0.45, 1.0), (1.0, 0.0, 0.0), (0.3, 0.5, -1.0))


_H3187, _H3187_KEYS = _updown(h3187_pose, 19, 0, 29)
aok_mv('ex-side-leg-raises', _H3187,
       ('Stand neben der Wand, linke Hand auf 125 cm daran, rechte Hand an der Hüfte, Füße nebeneinander, Rumpf aufrecht.',
        {'O': 'Das rechte Bein ist gestreckt 40° zur Seite gehoben, Zehen nach vorn.',
         'D37': 'Langsam senken bis neben das Standbein.'},
        'Oberkörper aufrecht, Standbein.', 'Seitneigung.'),
       seq_of(_H3187_KEYS), {'cam': [-0.5, -3.4, 0.80], 'target': [-0.05, 0.0, 0.86], 'lens': 32},
       props=[G.quader(FLR_WAND, FLR_WAND + 0.10, -0.9, 0.9, 0.0, 2.2, '#5A6070')],
       soll={'A': {'rumpf': (0, 3), 'knieL': (0, 5)},
             'O': {'rumpf': (0, 3), 'knieR': (0, 3), 'abduktionR': (40, 3), 'becken_quer': (0, 2)}})


# ---------- #3188 Dehnung in Seitlage am Boden ----------
# Linke Seitlage, der Kopf liegt auf dem gestreckten linken Arm. Der rechte Arm schwingt von der Hüfte im Halbkreis über den
# Kopf, der rechte Fuß schiebt gestreckt nach hinten; Rumpf und Bein bilden einen flachen Bogen nach hinten.
def h3188_pose(e):
    import numpy as np
    from ablauf_lib import turn_about
    e = round(e, 4)
    p = SR['dls_body']()
    for b in (CF['UPPER'], CF['UPPER'][1:]):
        p = turn_about(p, ['spine'] + b if b is CF['UPPER'] else b, [0.0, 0.0, 1.0], 9.0 * e)
    H = np.array(joint(p, 'thighL'))
    p = aok_bein(p, 'L', H + np.array([-math.sqrt(CBS_BEIN_L ** 2 - 0.05 ** 2 - (H[2] - 0.075) ** 2), -0.05, 0.075 - H[2]]),
                 (0.0, -1.0, 0.0), 35.0)
    H = np.array(joint(p, 'thighR'))
    y = 0.15 + 0.15 * e
    p = aok_bein(p, 'R', H + np.array([-math.sqrt(WDW_BEIN ** 2 - y ** 2 - (H[2] - 0.085) ** 2), y, 0.085 - H[2]]),
                 (0.0, -1.0, 0.0), 35.0 + 10.0 * e)
    S = np.array(joint(p, 'upperarmR'))
    w = math.radians(180.0 - 167.0 * e)
    d = np.array([math.cos(w), 0.16 * e, math.sin(w)])
    d /= np.linalg.norm(d)
    m = math.sin(math.pi * e)
    return aok_arm(p, 'R', S + 0.600 * d, d - np.array([0.0, 0.0, 0.15 * e * e]),
                   np.array([0.0, -m, 0.0]) + (1 - m) * np.array([0.0, 0.0, -1.0]), (0.0, 0.6 * (1 - e), 1.0))


_H3188, _H3188_KEYS = mob_halten(h3188_pose)
aok_mv('ex-side-lying-floor-stretch', _H3188,
       ('Linke Seitlage auf der Matte, der Kopf liegt auf dem gestreckten linken Arm; linkes Bein lang, rechtes Bein gestreckt '
        'hinter dem linken, rechte Hand an der Hüfte.',
        {'U18': 'Der rechte Arm geht im Halbkreis nach oben, der rechte Fuß schiebt nach hinten.',
         'O': 'Der rechte Arm streckt über den Kopf, der Körper bildet einen flachen Bogen; halten, Dehnung an der rechten Seite.',
         'D132': 'Arm und Bein langsam zurück.'},
        'Seitlage, Kopf auf dem Arm.', 'Rumpf rollt.'),
       seq_of(_H3188_KEYS), {'cam': [-0.1, -0.8, 2.90], 'target': [0.0, 0.0, 0.12], 'lens': 34, 'knoechel': (0.05, 0.03)},
       props=[G.matte((0.0, 0.0), 'x')],
       soll={'A': {'knieR': (0, 5), 'knieL': (0, 5)}, 'O': {'knieR': (0, 5), 'knieL': (0, 5), 'ellbogenR': (15, 12)},
             'Weg': {'hueftL': ('A', 'O', (0, 0, 0))}})


# ---------- #3189 Leistendehnung in Seitlage ----------
# Linke Seitlage, der Kopf liegt auf dem gestreckten linken Arm. Das rechte Bein hebt sich gestreckt vom linken bis 90°; die
# rechte Hand gleitet dabei außen am Bein vom Oberschenkel bis unter das Knie. Weiter hinauf an die Wade reicht der Arm in
# Seitlage erst ab diesem Winkel.
H3189_HAND = (0.16, 0.50)                         # Hand am Bein ab der Hüfte (m)


def h3189_pose(e):
    import numpy as np
    e = round(e, 4)
    p = SR['dls_body']()
    H = np.array(joint(p, 'thighL'))
    p = aok_bein(p, 'L', H + np.array([-math.sqrt(CBS_BEIN_L ** 2 - 0.05 ** 2 - (H[2] - 0.075) ** 2), -0.05, 0.075 - H[2]]),
                 (0.0, -1.0, 0.0), 35.0)
    H = np.array(joint(p, 'thighR'))
    w = math.radians(-5.5 + 95.5 * e)
    d = np.array([-math.cos(w), -0.05, math.sin(w)])
    d /= np.linalg.norm(d)
    p = aok_bein(p, 'R', H + WDW_BEIN * d, (0.8 * e, -1.0 + 0.4 * e, 0.0), 35.0 - 15.0 * e)
    n = np.array([math.sin(w), 0.0, math.cos(w)])                       # Außenseite des Beins
    r = H3189_HAND[0] + (H3189_HAND[1] - H3189_HAND[0]) * e
    seite = np.array([0.0, -1.0, 0.0])
    nn = n + 0.6 * e * seite
    nn /= np.linalg.norm(nn)
    p = aok_arm(p, 'R', H + r * d + (0.095 - 0.030 * e) * nn, d + 0.5 * e * np.array([0.0, 1.0, 0.0]), -nn, (0.2, 0.5 - 1.2 * e, 1.0 - 1.4 * e))
    p['faustR'] = round(0.15 + 0.35 * e, 3)
    return p


_H3189, _H3189_KEYS = mob_halten(h3189_pose)
aok_mv('ex-side-lying-groin-stretch', _H3189,
       ('Linke Seitlage auf der Matte, der Kopf liegt auf dem gestreckten linken Arm; beide Beine lang aufeinander, rechte Hand '
        'auf dem Oberschenkel.',
        {'U18': 'Das rechte Bein hebt sich gestreckt zur Seite, die rechte Hand gleitet am Bein entlang.',
         'O': 'Das Bein steht senkrecht, die Hand hält es unter dem Knie; halten, Dehnung innen am rechten Oberschenkel.',
         'D132': 'Bein langsam senken.'},
        'Rumpf, Kopf auf dem Arm.', 'Rumpf rollt.'),
       seq_of(_H3189_KEYS), {'cam': [-0.3, -3.3, 0.60], 'target': [0.0, 0.0, 0.50], 'lens': 32, 'knoechel': (0.05, 0.03)},
       props=[G.matte((0.0, 0.0), 'x')],
       soll={'A': {'knieR': (0, 4)}, 'O': {'knieR': (0, 4)}, 'Weg': {'schulterR': ('A', 'O', (0, 0, 0))}})


# ---------- #3190 Seitliche Nackendehnung, Seite gegenüber #3144 ----------
# Spiegelbild von #3144: Der Kopf neigt 40° nach rechts (30° allein, 10° mit dem Zug), die rechte Hand liegt oben auf der linken
# Kopfhälfte, der linke Arm hängt.
H3190_K = 0.875                                  # h3144_pose neigt hier 40°


def h3190_pose(k):
    """h3144_pose an der Körpermitte gespiegelt; Beine und Rumpf stehen ohnehin symmetrisch und bleiben."""
    import numpy as np
    from lib import _angles, _matrix
    q = h3144_pose(H3190_K * k)
    p, s_ = {n: v for n, v in q.items() if not n.startswith('faust')}, np.diag([-1.0, 1.0, 1.0])
    for n in ('neck', 'head', 'upperarmL', 'forearmL', 'handL', 'upperarmR', 'forearmR', 'handR'):
        z = n if n[-1] not in 'LR' else n[:-1] + ('R' if n[-1] == 'L' else 'L')
        p[z] = _angles(z, (s_ @ np.array(_matrix(n, q[n])) @ s_).tolist())
    return dict(p, faustR=q['faustL'])


def h3190_keys():
    """Einnehmen 1,5 s, halten bis 5 s, lösen 1 s; dichte Zwischenposen für den Arm."""
    keys = [(f, 'A' if f == 0 else 'U%d' % f, h3190_pose(f / 36)) for f in range(0, 36, 3)]
    keys += [(36, 'O', h3190_pose(1.0)), (120, 'O2', h3190_pose(1.0))]
    keys += [(120 + f, 'D%d' % (120 + f), h3190_pose(1 - f / 24)) for f in range(2, 24, 2)]
    return timed(keys, 144)


_H3190, _H3190_KEYS = h3190_keys()
aok_mv('ex-side-neck-stretch', _H3190,
       ('Stand, Füße hüftbreit, Knie locker, Rumpf aufrecht, Schultern unten, Arme hängen, Blick geradeaus.',
        {'U27': 'Der Kopf neigt nach rechts, die rechte Hand legt sich über den Kopf auf die linke Kopfhälfte.',
         'O': 'Die Hand zieht sanft bis 40°; halten, Dehnung links am Hals.',
         'D132': 'Hand lösen und Kopf langsam aufrichten.'},
        'Linke Schulter unten, Blick geradeaus.', 'Schulter hebt.'),
       seq_of(_H3190_KEYS), {'cam': [0.0, -3.2, 1.60], 'target': [0.0, 0.0, 1.40], 'lens': 60},
       soll={'A': {'rumpf': (0, 3)}, 'O': {'rumpf': (0, 3), 'schultern_quer': (0, 2)}})
M['a-side-neck-stretch'].update(cam=[0.0, -3.2, 1.60], target=[-0.08, 0.0, 1.46], lens=62)


# ---------- #3191 Seitdehnung ----------
# Stand, rechte Hand am Beckenkamm. Der linke Arm schwenkt seitlich über den Kopf, der Oberkörper neigt sich 25° nach rechts
# (Lende, Brust, obere Brust; die Schulterlinie steht mit der gehobenen linken Schulter 31° schräg); das Becken bleibt gerade. Der Arm bleibt gestreckt neben dem Helm.
def h3191_pose(e, w=26.0, kopf=10.0):
    import numpy as np
    from ablauf_lib import turn
    e = round(e, 4)
    p = SR['srh_stand']()
    H = np.array(joint(p, 'thighR'))
    for i in range(3):
        p = turn(p, H3123_OBEN[i:], -(10.0, 9.0, 6.0)[i] * e, 'y')
    p = turn(p, ['neck', 'head'], -kopf * e, 'y')                    # der Helm macht dem gestreckten Arm Platz
    p = aok_arm(p, 'R', H + np.array([-0.075, -0.045, 0.10]), (0.45, -0.75, -0.45), (0.85, 0.5, 0.0), (-1.0, 0.45, 0.0))
    q = turn(p, ['clavL'], -12.0, 'y')
    d = np.array([-math.sin(math.radians(w)), 0.0, math.cos(math.radians(w))])
    lang = CX['_blen']('upperarmL') + CX['_blen']('forearmL') + 0.45 * CX['_blen']('handL') - 0.002
    return h3152_arm(p, 'L', e, np.array(joint(q, 'upperarmL')) + lang * d, d, (-math.cos(math.radians(w)), 0.0, -math.sin(math.radians(w))),
                     (1.0, 0.2, 0.2), heben=12.0)


_H3191, _H3191_KEYS = mob_halten(h3191_pose)
aok_mv('ex-side-stretch', _H3191,
       ('Stand, Füße hüftbreit, Knie locker, Rumpf aufrecht, Schultern unten; rechte Hand in der Hüfte, linker Arm hängt.',
        {'U21': 'Der linke Arm schwenkt gestreckt seitlich über den Kopf, der Oberkörper neigt sich nach rechts.',
         'O': 'Oberkörper 25° nach rechts geneigt, linke Hand über dem Kopf; halten, Dehnung links an der Rumpfseite.',
         'D132': 'Aufrichten, der Arm geht im Bogen zurück.'},
        'Becken gerade.', 'Vorbeugen.'),
       seq_of(_H3191_KEYS), {'cam': [0.0, -3.9, 1.4], 'target': [0.0, 0.0, 1.08], 'lens': 40},
       soll={'A': {'rumpf': (0, 3)}, 'O': {'schultern_quer': (-31, 2), 'becken_quer': (0, 1), 'ellbogenL': (10, 3)}})


# ---------- #3192 Seitlicher Handgelenkzug ----------
# Stand. Der rechte Arm zeigt gestreckt waagrecht nach vorn, 20° zur Mitte, damit die linke Hand ihn erreicht; Daumen oben. Die
# linke Hand liegt von oben über Daumenseite und Fingern und kippt die Hand 30° zur Kleinfingerseite nach unten.
H3192_W = 20.0


def h3192_pose(e):
    import numpy as np
    e = round(e, 4)
    p = HP['retract'](SR['srh_stand'](), -14.0)
    w, k = math.radians(H3192_W), math.radians(30.0 * e)
    d, innen, oben = np.array([math.sin(w), -math.cos(w), 0.0]), np.array([math.cos(w), math.sin(w), 0.0]), np.array([0.0, 0.0, 1.0])
    p = SR['srh_arm'](p, 'R', d, innen)
    W = np.array(joint(p, 'handR'))
    h, o = math.cos(k) * d - math.sin(k) * oben, math.sin(k) * d + math.cos(k) * oben     # Finger und Daumenseite der Hand
    p = aok_arm(p, 'R', W + 0.45 * CX['_blen']('handR') * h, h, innen, (-0.4, 0.3, -1.0))
    g = W + 0.095 * h + 0.052 * o + 0.012 * innen
    p = aok_arm(p, 'L', g, -0.92 * innen + 0.15 * h - 0.25 * o, -o, (1.0, 0.2, -0.7))
    return dict(p, faustL=0.55)


_H3192, _H3192_KEYS = mob_halten(h3192_pose)
aok_mv('ex-side-wrist-pull', _H3192,
       ('Stand, Füße hüftbreit, Knie locker, Rumpf aufrecht; rechter Arm gestreckt waagrecht nach vorn, Daumen oben, die linke '
        'Hand liegt von oben auf der rechten Hand.',
        {'U21': 'Die linke Hand kippt die rechte Hand zur Kleinfingerseite nach unten.',
         'O': 'Rechte Hand 30° nach unten geknickt; halten, Dehnung an der Daumenseite des Unterarms.',
         'D132': 'Langsam zurück in die Ausgangsposition.'},
        'Rechter Arm gestreckt und waagrecht.', 'Ruck.'),
       seq_of(_H3192_KEYS), {'cam': [-1.7, -2.0, 1.75], 'target': [0.0, -0.25, 1.30], 'lens': 50},
       soll={'A': {'ellbogenR': (0, 4)}, 'O': {'ellbogenR': (0, 4)}, 'Weg': {'handgelenkR': ('A', 'O', (0, 0, 0))}})
M['a-side-wrist-pull'].update(cam=[-2.3, -1.2, 1.65], target=[-0.02, -0.25, 1.33], lens=58)


# ---------- #3193 Einbeinige Dehnung der Oberschenkelrückseite ----------
# Sitz wie #3171, linkes Knie nach außen abgelegt, linke Sohle innen am rechten Oberschenkel. Der Rumpf dreht sich etwas zum
# rechten Bein und neigt sich mit geradem Rücken vor, die Hände gleiten zum rechten Knöchel.
H3193_LEAN, H3193_DREH = 50.0, 9.0


def h3193_pose(e):
    import numpy as np
    from ablauf_lib import turn
    e = round(e, 4)
    p = turn(h3171_sitz(H3193_LEAN * e, 0.0), H3123_OBEN, -H3193_DREH * e, 'z')
    p = aok_bein(p, 'L', (0.045, -0.31, 0.075), (1.0, 0.0, 0.06))
    p = mob_fuss(p, 'L', (-0.12, -1.0, 0.05), (-1.0, 0.12, 0.0))
    K, F = np.array(joint(p, 'shinR')), np.array(joint(p, 'footR'))
    for sd, sx in (('L', 1), ('R', -1)):
        ende = F + 0.12 * (K - F) + np.array([sx * 0.035, 0.0, 0.062]), np.array([-sx * 0.12, -1.0, -0.30]), np.array([-sx * 0.45, 0.0, -1.0])
        p = dict(h3171_gleiten(p, sd, e, ende, 0.03), **{'faust' + sd: round(0.1 + 0.2 * e, 3)})
    return p


_H3193, _H3193_KEYS = mob_halten(h3193_pose)
aok_mv('ex-single-leg-hamstring-stretch', _H3193,
       ('Sitz auf der Matte, rechtes Bein gestreckt, Zehen nach oben; linkes Knie nach außen abgelegt, linke Sohle innen am '
        'rechten Oberschenkel; Rücken lang, Hände auf den Oberschenkeln.',
        {'U21': 'Der Oberkörper neigt sich mit geradem Rücken über das rechte Bein, die Hände gleiten zum rechten Knöchel.',
         'O': 'Hände am rechten Knöchel, Rumpf 50° vor; halten, Dehnung hinten im rechten Oberschenkel.',
         'D132': 'Langsam aufrichten.'},
        'Rechtes Knie gestreckt, Rücken gerade.', 'Rundrücken.'),
       seq_of(_H3193_KEYS), {'cam': [-2.7, -1.2, 0.80], 'target': [0.0, -0.40, 0.36], 'lens': 40, 'knoechel': (0.07, 0.03)},
       props=[G.matte((0.0, -0.45), 'y')],
       soll={'A': {'knieR': (0, 5), 'rumpf': (0, 3)}, 'O': {'knieR': (0, 5), 'rumpf': (H3193_LEAN, 3)},
             'Weg': {'knoechelR': ('A', 'O', (0, 0, 0)), 'knoechelL': ('A', 'O', (0, 0, 0))}})


# ---------- #3194 Sitz-Kniebeugen ----------
# Stand 10 cm vor dem Stuhl (Sitz 45 cm, Lehne hinten), Arme vor der Brust gekreuzt. Die Hüfte geht schräg nach hinten unten auf
# den Sitz, der Rumpf neigt sich dabei bis 36° vor, damit der Körper über den Füßen bleibt, und richtet sich im Sitz auf 28° auf.
H3194_SITZ = (0.36, 0.54)                         # Hüftgelenke im Sitz: hinter den Sprunggelenken, Höhe
H3194_LEHNE = 0.57                                # Lehne hinter den Sprunggelenken; Vorderkante des Sitzes bei 15 cm


def h3194_pose(e):
    import numpy as np
    from ablauf_lib import turn_about
    e = round(e, 4)
    s = SR['srh_stand']()
    y0, z0 = joint(s, 'root')[1] * 0.0, 0.5 * (joint(s, 'thighL')[2] + joint(s, 'thighR')[2])
    lean = 36.0 * math.sin(math.pi / 2 * min(1.0, e / 0.8)) - 8.0 * max(0.0, (e - 0.8) / 0.2) ** 2
    p = CX['body']((0.0, y0 + H3194_SITZ[0] * e, z0 + (H3194_SITZ[1] - z0) * e), lean, head=lean * 0.45)
    for sd, sx in (('L', 1), ('R', -1)):
        p = aok_bein(p, sd, (sx * 0.125, 0.0, 0.088), (sx * 0.12, -1.0, 0.0))
        p['foot' + sd] = dir_to('foot' + sd, [sx * 0.08, -0.986, -0.148])
    r = math.radians(lean)
    vor, hoch = np.array([0.0, -math.cos(r), -math.sin(r)]), np.array([0.0, -math.sin(r), math.cos(r)])
    m = 0.5 * (np.array(joint(p, 'upperarmL')) + np.array(joint(p, 'upperarmR')))
    for sd, sx, d in (('L', 1, 0.150), ('R', -1, 0.115)):              # linker Unterarm außen
        g = m + np.array([-sx * 0.115, 0.0, 0.0]) - 0.065 * hoch + d * vor
        p = aok_arm(p, sd, g, np.array([-sx * 0.80, 0.0, 0.0]) + 0.55 * hoch - 0.10 * vor, -vor, np.array([sx * 0.55, 0.0, 0.0]) - 1.0 * hoch + 0.25 * vor)
    return p


_H3194, _H3194_KEYS = _updown(h3194_pose, 34, 10, 28)
aok_mv('ex-sit-squats', _H3194,
       ('Stand 10 cm vor dem Stuhl, Füße hüftbreit, Arme vor der Brust gekreuzt.',
        {'U21': 'Die Hüfte geht nach hinten, die Knie beugen, der Rumpf neigt sich gerade vor.',
         'O': 'Kurzer Sitz auf dem Stuhl, Füße flach, Arme bleiben vor der Brust.',
         'D56': 'Aufstehen ohne Abstützen der Hände, Druck über die ganze Sohle.'},
        'Füße; Knie über den Füßen.', 'Knie fallen nach innen; Hände stützen sich ab.'),
       seq_of(_H3194_KEYS), {'cam': [-3.3, -0.9, 0.95], 'target': [0.0, 0.15, 0.80], 'lens': 36},
       props=G.stuhl_vorn((0.0, H3194_LEHNE)),
       soll={'A': {'knieR': (5, 5), 'rumpf': (0, 3)}, 'O': {'rumpf': (28, 3), 'becken': (None, -36, 54)},
             'Weg': {'knoechelR': ('A', 'O', (0, 0, 0))}})
