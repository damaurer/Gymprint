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
