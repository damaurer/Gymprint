"""Neubau nach den Bewegungsabläufen (Epic #1861), Muster shoulder_raise (Schulterheben, ab #3231). Helfer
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


def _finish(m):
    """Wie am Ende von ablauf_horizontal_press: Beine nicht um die eigene Achse gerollt, Sohle 4,3 cm (Sprunggelenk am
    Modell 4,5 statt 8,8 cm über der Sohle), Bildausschnitt näher heran, Fluss ohne Halt an Zwischenposen. Läuft in mv, damit angehängte Bewegungen es
    auch bekommen."""
    HPR['legs_untwisted'](m)
    m['sole'] = 0.043
    HPR['bildausschnitt'](m)
    m['fluss'] = True                             # ohne Halt durch die Zwischenposen (render.py)


# ---------- Gemeinsame Helfer: Heben mit gestreckten Armen ----------
def srh_stand():
    """Stand hüftbreit (Fersen 25 cm), Knie locker (5°), Rumpf aufrecht."""
    return CX['stand'](0.0, {'L': (0.125, 0.0), 'R': (-0.125, 0.0)}, 5.0)


def srh_arm(p, sd, d, palm):
    """Arm gestreckt in Richtung d (Welt), Handfläche nach palm (quer zu d)."""
    import armdrehung as A
    import numpy as np
    S, L = joint(p, 'upperarm' + sd), CA['_arm_len'](sd) - 1e-4
    d = A._norm(np.array(d, float))
    q = CA['arm_exact'](p, sd, [S[i] + L * d[i] for i in range(3)], [0.0, 0.3, -1.0])
    return dict(q, **{'hand' + sd: A._lage('hand' + sd, d, np.array(palm, float))})


def srh_db(sd, total=0.28, head=0.075, r_head=0.055):
    """Kurzhantel in der Faust, Achse von Zeigefinger zu kleinem Finger; geht starr mit der Hand."""
    h0, u, q = griffseite._griffachse(sd)
    from lib import _skeleton
    g = h0 + 0.45 * (_skeleton()['hand' + sd]['tail'] - h0)

    def at(x):
        return on('hand' + sd, [float(v) for v in g + x * q])
    a = total / 2
    return [G.rohr(at(-a + head), at(a - head), 0.0175, '#8A8F99', 1.0),
            G.rohr(at(-a), at(-a + head), r_head, '#24272F'), G.rohr(at(a - head), at(a), r_head, '#24272F')]


def srh_seitlich(h, sg, t=0.0):
    """Handfläche beim Heben zur Seite: unten zum Körper, auf Schulterhöhe nach unten."""
    import numpy as np
    return sg * np.cross(h, [0, 1.0, 0])


def srh_vorn(h, sg, t=0.0):
    """Handfläche beim Heben nach vorn: unten zum Körper, bis zur Schulterhöhe in den Obergriff gedreht."""
    import numpy as np
    a = min(1.0, math.degrees(math.acos(max(-1.0, min(1.0, -h[2])))) / 80.0) * math.pi / 2
    return math.cos(a) * np.array([sg, 0, 0.0]) + math.sin(a) * np.cross([1.0, 0, 0], h)


# ---------- #3231 Schulterheben im Wechsel ----------
# Stand hüftbreit, zwei 6-kg-Kurzhanteln neben den Oberschenkeln (Arme 6° abgespreizt). Der eine Arm hebt gestreckt nach
# vorn und dreht dabei in den Obergriff, der andere zugleich zur Seite, beide bis auf Schulterhöhe (Griffe 141 cm);
# 1,0 s hoch, 0,4 s halten, 1,6 s senken, danach mit getauschten Rollen. Ein Wechsel 6,0 s.
ADR_HANG, ADR_TOP = 6.0, 88.0


def adr_dir(sx, art, e):
    a = math.radians(ADR_HANG + (ADR_TOP - ADR_HANG) * e)
    if art == 'seite':
        return [sx * math.sin(a), 0.0, -math.cos(a)]
    x = sx * math.sin(math.radians(ADR_HANG)) * (1.0 - e)     # nach vorn: Arm schwenkt genau vor die Schulter
    b = math.radians(ADR_TOP * e)
    k = math.sqrt(1.0 - x * x)
    return [x, -k * math.sin(b), -k * math.cos(b)]


def adr_flaeche(h, sg, t=0.0):
    return srh_seitlich(h, sg) if abs(h[1]) < 1e-3 else srh_vorn(h, sg)


def adr_pose(p, vorn, e):
    for sd, sx in (('L', 1), ('R', -1)):
        d = adr_dir(sx, 'vorn' if sd == vorn else 'seite', e)
        p = srh_arm(p, sd, d, adr_flaeche(d, -sx))
    return p


def adr_keys():
    base, keys = srh_stand(), []
    for t0, vorn in ((0, 'R'), (72, 'L')):
        n = 'A' if vorn == 'R' else 'B'
        keys += [(t0 + f, n if f == 0 else 'U%s%d' % (vorn, f), adr_pose(base, vorn, 0.5 - 0.5 * math.cos(math.pi * f / 24)))
                 for f in range(0, 24, 4)]
        keys += [(t0 + 24, 'O' + vorn, adr_pose(base, vorn, 1.0)), (t0 + 34, 'H' + vorn, adr_pose(base, vorn, 1.0))]
        keys += [(t0 + f, 'D%s%d' % (vorn, f), adr_pose(base, vorn, 0.5 + 0.5 * math.cos(math.pi * (f - 34) / 38)))
                 for f in range(39, 71, 5)]
    return timed(keys, 144)


_ADR, _ADR_KEYS = adr_keys()
griffseite.FLAECHE['alternating-deltoid-raise'] = adr_flaeche
mv('ex-alternating-deltoid-raise', _ADR,
   ('Stand, Füße hüftbreit, Knie locker, Rumpf aufrecht, Schultern unten; Arme hängen gestreckt, je eine '
    '6-kg-Kurzhantel neben dem Oberschenkel, Handflächen zum Körper.',
    {'OR': 'Rechter Arm gestreckt nach vorn, linker Arm gestreckt zur Seite, beide bis auf Schulterhöhe; Handflächen '
           'zeigen nach unten.',
     'HR': 'Kurz halten, dann beide Arme kontrolliert senken.',
     'B': 'Arme hängen wieder, die Rollen werden getauscht.',
     'OL': 'Linker Arm nach vorn, rechter Arm zur Seite bis auf Schulterhöhe.',
     'HL': 'Kurz halten und senken.'},
    'Rumpf dreht nicht, Knie, Schultern unten.', 'Schwung aus dem Rumpf; Schultern zu den Ohren.'),
   seq_of(_ADR_KEYS), {'cam': [-1.26, -3.46, 1.50], 'target': [0.0, 0.0, 1.00], 'lens': 32},
   props=srh_db('L') + srh_db('R'),
   soll={'OR': {'griffR': {'xyz': (None, None, 141), 'tol': 4}, 'griffL': {'xyz': (None, None, 141), 'tol': 4},
                'ellbogenR': (2, 3), 'ellbogenL': (2, 3)}})


# ---------- #3232 Armheben T/Y/I ----------
# Stand hüftbreit, ohne Gerät. Drei Bögen mit gestreckten Armen, je 2,0 s: T seitlich bis Schulterhöhe, Y seitlich weiter
# bis 45° über die Waagrechte, I vor dem Körper über den Kopf. Bei T und Y drehen die Daumen beim Heben nach oben
# (Handflächen nach vorn), bei I zeigen die Handflächen zueinander.
ATY_I_X = 0.11                            # oben laufen die Arme knapp außen am Helm vorbei


def aty_dir(sx, art, e):
    x0 = math.sin(math.radians(ADR_HANG))
    if art != 'I':
        a = math.radians(ADR_HANG + ({'T': 88.0, 'Y': 135.0}[art] - ADR_HANG) * e)
        return [sx * math.sin(a), 0.0, -math.cos(a)]
    x = sx * (x0 + (ATY_I_X - x0) * e)
    b, k = math.radians(172.0 * e), math.sqrt(1.0 - x * x)
    return [x, -k * math.sin(b), -k * math.cos(b)]


def aty_flaeche(h, sg, t=0.0):
    import numpy as np
    if h[1] < -1e-3:
        return np.array([sg, 0, 0.0])
    a = min(1.0, math.degrees(math.acos(max(-1.0, min(1.0, -h[2])))) / 80.0) * math.pi / 2
    return math.cos(a) * sg * np.cross(h, [0, 1.0, 0]) + math.sin(a) * np.array([0, -1.0, 0])


def aty_pose(p, art, e):
    for sd, sx in (('L', 1), ('R', -1)):
        d = aty_dir(sx, art, e)
        p = srh_arm(p, sd, d, aty_flaeche(d, -sx))
    return p


def aty_keys():
    base, keys = srh_stand(), []
    for t0, art in ((0, 'T'), (48, 'Y'), (96, 'I')):
        keys += [(t0 + f, 'A' + art if f == 0 else 'U%s%d' % (art, f),
                  aty_pose(base, art, 0.5 - 0.5 * math.cos(math.pi * f / 21))) for f in range(0, 21, 3)]
        keys += [(t0 + 21, 'O' + art, aty_pose(base, art, 1.0)), (t0 + 25, 'H' + art, aty_pose(base, art, 1.0))]
        keys += [(t0 + 25 + f, 'D%s%d' % (art, f), aty_pose(base, art, 0.5 + 0.5 * math.cos(math.pi * f / 23)))
                 for f in range(3, 22, 3)]
    return timed(keys, 144)


_ATY, _ATY_KEYS = aty_keys()
griffseite.FLAECHE['arm-raises-t-y-i'] = aty_flaeche
mv('ex-arm-raises-t-y-i', _ATY,
   ('Stand, Füße hüftbreit, Knie locker, Rumpf aufrecht, Schultern unten; Arme hängen gestreckt neben dem Körper, '
    'Handflächen zum Körper.',
    {'OT': 'T: Arme gestreckt seitlich auf Schulterhöhe, Daumen nach oben.',
     'AY': 'Arme zurück neben den Körper.',
     'OY': 'Y: Arme gestreckt schräg nach oben, 45° über der Waagrechten, Daumen zeigen nach oben.',
     'AI': 'Arme zurück neben den Körper.',
     'OI': 'I: Arme vor dem Körper gestreckt über den Kopf geführt, Handflächen zueinander; auf gleichem Weg zurück.'},
    'Rumpf aufrecht, Rippen unten, Beine ruhig.', 'Hohlkreuz; gebeugte Ellbogen.'),
   seq_of(_ATY_KEYS), {'cam': [0.0, -4.1, 1.40], 'target': [0.0, 0.0, 1.05], 'lens': 32},
   soll={'OT': {'griffR': {'xyz': (None, None, 142), 'tol': 3}, 'ellbogenR': (2, 3)},
         'OY': {'griffR': {'xyz': (None, None, 188), 'tol': 4}, 'ellbogenR': (2, 3)},
         'OI': {'griffR': {'xyz': (None, None, 204), 'tol': 4}, 'ellbogenR': (2, 3)}})


# ---------- #3233 Axe Hold ----------
# Stand hüftbreit, zwei 5-kg-Kurzhanteln. Gestreckte Arme in 1,0 s seitlich auf Schulterhöhe (Griffe 141 cm), 3,4 s
# ruhig halten (im Bild 5 s statt 30 s), in 0,6 s senken. Handflächen oben nach unten.
def axh_pose(p, e):
    for sd, sx in (('L', 1), ('R', -1)):
        d = adr_dir(sx, 'seite', e)
        p = srh_arm(p, sd, d, srh_seitlich(d, -sx))
    return p


def axh_keys():
    b = srh_stand()
    keys = [(f, 'A' if f == 0 else 'U%d' % f, axh_pose(b, 0.5 - 0.5 * math.cos(math.pi * f / 24))) for f in range(0, 24, 4)]
    keys += [(24, 'O', axh_pose(b, 1.0)), (105, 'H', axh_pose(b, 1.0))]
    keys += [(105 + f, 'D%d' % f, axh_pose(b, 0.5 + 0.5 * math.cos(math.pi * f / 15))) for f in (3, 6, 9, 12)]
    return timed(keys, 120)


_AXH, _AXH_KEYS = axh_keys()
griffseite.FLAECHE['axe-hold'] = srh_seitlich
mv('ex-axe-hold', _AXH,
   ('Stand, Füße hüftbreit, Knie locker, Rumpf aufrecht, Schultern unten; Arme hängen gestreckt, je eine '
    '5-kg-Kurzhantel neben dem Oberschenkel, Handflächen zum Körper.',
    {'O': 'Arme gestreckt seitlich auf Schulterhöhe (T), Handflächen nach unten.',
     'H': 'Position so lange wie möglich halten, Schultern unten, weiteratmen; dann kontrolliert senken.'},
    'Arme waagrecht, Rumpf aufrecht, Schultern unten.', 'Arme sinken ab; Schultern zu den Ohren.'),
   seq_of(_AXH_KEYS), {'cam': [0.0, -3.7, 1.30], 'target': [0.0, 0.0, 0.98], 'lens': 32},
   props=srh_db('L', 0.27, 0.07, 0.052) + srh_db('R', 0.27, 0.07, 0.052),
   soll={'O': {'griffR': {'xyz': (-77, None, 141), 'tol': 3}, 'griffL': {'xyz': (77, None, 141), 'tol': 3},
               'ellbogenR': (2, 3)}})


# ---------- #3234 Reverse Flys mit Widerstandsband ----------
# Stand hüftbreit, Arme gestreckt waagrecht vor der Brust, Hände 40 cm auseinander im Obergriff, ein leichtes Band
# dazwischen. Beide Arme schwenken waagrecht nach außen, bis das Band dicht vor der Brust steht (Hände 154 cm
# auseinander, Arme 7° vor der Schulterlinie). Das Band verlässt die Fäuste an der Daumenseite und läuft vor den Armen.
BFB_IN, BFB_OUT = 3.5, 83.0               # Winkel des Arms aus der Vorwärtsrichtung nach außen
BFB_BAND = '#C8323C'


def bfb_flaeche(h, sg, t=0.0):
    import numpy as np
    return np.array([0, 0, -1.0])


def bfb_pose(p, e):
    a, k = math.radians(BFB_IN + (BFB_OUT - BFB_IN) * e), math.sin(math.radians(87.0))
    for sd, sx in (('L', 1), ('R', -1)):
        p = srh_arm(p, sd, [sx * k * math.sin(a), -k * math.cos(a), -math.cos(math.radians(87.0))], [0, 0, -1.0])
    return p


def bfb_props():
    from lib import _skeleton
    ende, out = {}, []
    for sd in 'LR':
        h0, u, q = griffseite._griffachse(sd)
        g = h0 + 0.45 * (_skeleton()['hand' + sd]['tail'] - h0)
        q = q if q[1] < 0 else -q                          # Daumenseite (Ruhelage: vorn)
        ende[sd] = on('hand' + sd, [float(v) for v in g + 0.05 * q])
        out.append(G.rohr(ende[sd], on('hand' + sd, [float(v) for v in g - 0.08 * q]), 0.010, BFB_BAND))
    return out + [dict(G.rohr(ende['L'], ende['R'], 0.010, BFB_BAND), frei=True)]


def bfb_keys():
    b = srh_stand()
    keys = [(f, 'A' if f == 0 else 'U%d' % f, bfb_pose(b, 0.5 - 0.5 * math.cos(math.pi * f / 24))) for f in range(0, 24, 3)]
    keys += [(24, 'O', bfb_pose(b, 1.0)), (34, 'H', bfb_pose(b, 1.0))]
    keys += [(34 + f, 'D%d' % f, bfb_pose(b, 0.5 + 0.5 * math.cos(math.pi * f / 38))) for f in range(4, 36, 4)]
    return timed(keys, 72)


_BFB, _BFB_KEYS = bfb_keys()
griffseite.FLAECHE['back-flyes-with-bands'] = bfb_flaeche
mv('ex-back-flyes-with-bands', _BFB,
   ('Stand, Füße hüftbreit, Knie locker, Rumpf aufrecht, Schultern unten; Band schulterbreit im Obergriff gefasst, '
    'Arme gestreckt waagrecht vor der Brust.',
    {'O': 'Arme gestreckt waagrecht zur Seite auseinandergezogen (T), Schulterblätter zusammen, Band dicht vor der Brust.',
     'H': 'Kurz halten, dann kontrolliert zurück vor die Brust.'},
    'Rumpf und Beine ruhig, Arme auf Schulterhöhe.', 'Ellbogen beugen; Schultern zu den Ohren.'),
   seq_of(_BFB_KEYS), {'cam': [0.0, -3.7, 1.40], 'target': [0.0, 0.0, 1.00], 'lens': 32},
   props=bfb_props(),
   soll={'A': {'griffL': {'xyz': (20, 60, 142), 'tol': 3}, 'ellbogenR': (2, 3)},
         'O': {'griffL': {'xyz': (77, 7, 142), 'tol': 3}, 'griffR': {'xyz': (-77, 7, 142), 'tol': 3},
               'ellbogenR': (2, 3)}})


# ---------- #3235 Rückwärtsdrehung der Schulter ----------
# Stand hüftbreit, Knie locker. Fingerspitzen der locker gekrümmten Finger oben auf den Schultern (Handgelenk gebeugt).
# Die Ellbogen laufen auf Kreisen um eine Achse, die 25° nach vorn zeigt (so weit nach hinten reicht das Schultergelenk):
# vorn, oben, hinten, unten; das Schlüsselbein hebt sich oben und geht vorn und hinten mit, zusammen rund 50 cm
# Durchmesser. Ein Kreis 2,0 s, gleichmäßig.
BSC_R = 0.22                                     # Halbmesser um das Schultergelenk
BSC_AXIS = 25.0                                  # Kreisachse nach vorn gedreht
BSC_TIP = (0.0, 0.0, 0.025)                     # Fingerspitzen über dem Schultergelenk: außen, hinten, oben
BSC_CHORD, BSC_CURL, BSC_FAUST = 0.137, 20.0, 0.4   # Handgelenk–Fingerspitzen bei gekrümmten Fingern, deren Winkel


def bsc_pose(w):
    """w = Kreiswinkel in Grad: 0 vorn, 90 oben, 180 hinten, 270 unten."""
    import armdrehung as AD
    import numpy as np
    from lib import _two_bone
    p = CX['stand'](0.0, {'L': (0.125, 0.0), 'R': (-0.125, 0.0)}, 5.0)
    c, s = math.cos(math.radians(w)), math.sin(math.radians(w))
    a = math.asin(BSC_R / CX['_blen']('upperarmR'))
    ax, cu = math.radians(BSC_AXIS), math.radians(BSC_CURL)
    for sd, sx in (('L', 1), ('R', -1)):
        lift, vor = math.radians(6.0 + 14.0 * s), math.radians(-4.0 + 12.0 * c)
        p['clav' + sd] = dir_to('clav' + sd, [sx * math.cos(vor) * math.cos(lift), -math.sin(vor), math.sin(lift)])
        aussen = np.array([sx * math.cos(ax), -math.sin(ax), 0.0])
        vorn = np.array([-sx * math.sin(ax), -math.cos(ax), 0.0])
        d = math.cos(a) * aussen + math.sin(a) * (c * vorn + s * np.array([0, 0, 1.0]))
        S = np.array(joint(p, 'upperarm' + sd))
        E = S + CX['_blen']('upperarm' + sd) * d
        T = S + np.array([sx * BSC_TIP[0], BSC_TIP[1], BSC_TIP[2]])
        ax_e = (T - E) / np.linalg.norm(T - E)                       # Handgelenk oben nach hinten außen, frei vom Helm
        hoch = np.array([0, 0, 1.0]) - ax_e[2] * ax_e
        hoch /= np.linalg.norm(hoch)
        ps = math.radians(-40.0 - 37.0 * math.cos(math.radians(w - 110.0)))
        W = np.array(_two_bone(list(E), list(T), CX['_blen']('forearm' + sd), BSC_CHORD,
                               list(math.cos(ps) * hoch - sx * math.sin(ps) * np.cross(ax_e, hoch)))[0])
        fa, ch = (W - E) / np.linalg.norm(W - E), (T - W) / np.linalg.norm(T - W)
        quer = fa - (fa @ ch) * ch
        h = math.cos(cu) * ch + math.sin(cu) * quer / np.linalg.norm(quer)
        flach = -fa + (fa @ h) * h
        p['upperarm' + sd] = dir_to('upperarm' + sd, list(d))
        p['forearm' + sd] = dir_to('forearm' + sd, list(fa))
        p['hand' + sd] = AD._lage('hand' + sd, h, flach / np.linalg.norm(flach))
        p['faust' + sd] = BSC_FAUST
    return p


_BSC, _BSC_KEYS = timed([(4 * i, 'A' if i == 0 else 'K%d' % (4 * i), bsc_pose(30.0 * i)) for i in range(12)], 48)
mv('ex-backward-shoulder-rotation', _BSC,
   ('Stand, Füße hüftbreit (Fersen 25 cm), Knie locker, Rumpf aufrecht; Fingerspitzen auf den Schultern, Ellbogen vorn.',
    {'K12': 'Die Ellbogen kreisen vorn hoch bis über die Schultern, die Schultern heben sich mit.',
     'K24': 'Weiter nach hinten, Schulterblätter zusammen.',
     'K36': 'Unten durch und wieder nach vorn.'},
    'Fingerspitzen auf den Schultern, Rumpf.',
    'Rumpf schwingt.'),
   seq_of(_BSC_KEYS), {'cam': [-3.2, -0.4, 1.40], 'target': [0.0, -0.05, 1.15], 'lens': 40},
   soll={'K12': {'ellbogenL': (149, 4), 'ellbogenR': (149, 4)}, 'K36': {'ellbogenL': (152, 4), 'ellbogenR': (152, 4)}})


# ---------- Bandziehen im Stand: #3236 mit Außenrotation, #3237 gestreckt ----------
def bpa_arm(p, sd, az, tief=None, ab=0.10, handfl=1.0):
    """Arm im Stand, az = Schwenk nach außen (0 = geradeaus vorn). tief=None: Oberarm hängt (ab nach außen), Unterarm
    waagrecht (90°). Sonst gestreckter Arm, Griff tief Meter unter dem Schultergelenk. handfl: Handfläche +1 oben,
    -1 unten."""
    import armdrehung as AD
    import numpy as np
    sx = 1 if sd == 'L' else -1
    a = math.radians(az)
    if tief is None:
        n = math.hypot(1.0, ab)
        oa, ua = [sx * ab / n, 0.0, -1.0 / n], [sx * math.sin(a), -math.cos(a), 0.0]
    else:
        s = tief / CA['_arm_len'](sd)
        w = math.sqrt(1.0 - s * s)
        oa = ua = [sx * math.sin(a) * w, -math.cos(a) * w, -s]
    return dict(p, **{'upperarm' + sd: dir_to('upperarm' + sd, oa), 'forearm' + sd: dir_to('forearm' + sd, ua),
                      'hand' + sd: AD._lage('hand' + sd, np.array(ua), np.array([0.0, 0.0, handfl])),
                      'faust' + sd: 1.0})


def bpa_pose(t, az, zurueck, **kw):
    """t = 0 vorn, 1 auseinander; az = (Schwenk vorn, auseinander), zurueck = Schulterblätter in Grad."""
    p = CX['stand'](0.0, {'L': (0.125, 0.0), 'R': (-0.125, 0.0)}, 5.0)
    p = HP['retract'](p, (1 - t) * zurueck[0] + t * zurueck[1])
    for sd in 'LR':
        p = bpa_arm(p, sd, (1 - t) * az[0] + t * az[1], **kw)
    return p


BPA_BAND = [{'t': 'line', 'from': 'handL', 'to': 'handR', 'r': 0.006, 'band': True}]

# ---------- #3236 Band Pull-Apart mit Außenrotation ----------
# Oberarme hängen an den Rippen, Ellbogen 90°, Handflächen oben; die Unterarme schwenken waagrecht nach außen, Hände von
# 30 auf 80 cm, das Band bleibt gerade und gespannt. 3,0 s: 1,0 auseinander, 0,4 halten, 1,6 zurück.
BPE_AZ, BPE_BACK = (-8.0, 45.0), (0.0, 12.0)
_BPE, _BPE_KEYS = _updown(lambda t: bpa_pose(t, BPE_AZ, BPE_BACK), 24, 10, 38)
mv('ex-band-pull-apart-with-external-rotation', _BPE,
   ('Stand, Füße hüftbreit, Knie locker; Ellbogen 90° an den Rippen, Hände vor dem Bauch 30 cm auseinander, Handflächen '
    'oben, Band gespannt.',
    {'O': 'Beide Unterarme sind nach außen geschwenkt, Hände 80 cm auseinander, Schulterblätter zusammen; kurz halten.'},
    'Ellbogen an den Rippen, Rumpf.',
    'Ellbogen lösen sich.'),
   seq_of(_BPE_KEYS), {'cam': [-1.6, -2.4, 1.80], 'target': [0.0, -0.1, 1.05], 'lens': 40}, props=BPA_BAND,
   soll={'A': {'griffL': (15, 30, 115.5), 'ellbogenR': 90}, 'O': {'griffL': (40, 18, 115.5), 'ellbogenR': 90}})

# ---------- #3237 Band Pull-Apart ----------
# Arme gestreckt, Griff knapp unter Schulterhöhe, Handrücken oben; waagrecht nach außen, bis das gerade Band die Brust
# berührt. 2,6 s: 0,8 auseinander, 0,4 halten, 1,4 zurück.
BPS_AZ, BPS_BACK, BPS_TIEF = (3.0, 77.0), (0.0, 12.0), 0.07
_BPS, _BPS_KEYS = _updown(lambda t: bpa_pose(t, BPS_AZ, BPS_BACK, tief=BPS_TIEF, handfl=-1.0), 19, 10, 33)
mv('ex-band-pull-apart', _BPS,
   ('Stand, Füße hüftbreit, Knie locker; Band schulterbreit im Obergriff, Arme gestreckt waagrecht vor der Brust.',
    {'O': 'Arme gestreckt zur Seite, das Band berührt die Brust, Schulterblätter zusammen; kurz halten.'},
    'Rumpf, Ellbogen gestreckt.',
    'Schultern zucken.'),
   seq_of(_BPS_KEYS), {'cam': [-0.5, -3.2, 1.40], 'target': [0.0, -0.1, 1.05], 'lens': 40}, props=BPA_BAND,
   soll={'A': {'griffL': (20, 59.5, 138), 'ellbogenR': 0}, 'O': {'griffL': (74.5, 9.5, 138), 'ellbogenR': 0}})


# ---------- #3238 Schulterheben mit Langhantel auf der Schrägbank ----------
# Rückenlage wie Schrägbankdrücken (Lehne 30°), 30 kg (Stange 20 kg, 2 × 5 kg), Obergriff 50 cm, Arme senkrecht und
# gestreckt. Nur der Schultergürtel arbeitet: die Schlüsselbeine heben die Schultergelenke senkrecht (Armachse) an, bis
# die Stange 7 cm höher steht. 2,6 s: 0,8 vor, 0,4 halten, 1,4 zurück.
BIS_GX, BIS_UP = 0.25, 0.07


def bis_shoulders(p, up):
    """Beide Schultergelenke um up nach oben, Schlüsselbeinlänge bleibt (die Schultern rücken dabei etwas zur Mitte)."""
    from lib import fk
    f = fk(p, ROOT0)
    q = dict(p)
    for sd, sx in (('L', 1), ('R', -1)):
        a, b = f['clav' + sd][:2]
        y, z = b[1] - a[1], b[2] - a[2] + up
        q['clav' + sd] = dir_to('clav' + sd, [sx * math.sqrt(CX['_blen']('clav' + sd) ** 2 - y * y - z * z), y, z])
    return q


def bis_bar(p):
    """Stangenmitte über den Schultergelenken bei gestreckten Armen."""
    S = joint(p, 'upperarmR')
    return [0.0, S[1], S[2] + math.sqrt((CA['_arm_len']('R') - 1e-4) ** 2 - (BIS_GX - abs(S[0])) ** 2)]


def bis_pose(t):
    p0 = HPR['ibp2_body']()
    ziel, lo, hi = bis_bar(p0)[2] + BIS_UP * t, 0.0, 0.10
    for _ in range(30):
        m = (lo + hi) / 2
        lo, hi = (m, hi) if bis_bar(bis_shoulders(p0, m))[2] < ziel else (lo, m)
    p = bis_shoulders(p0, (lo + hi) / 2)
    return OL['lb_set'](p, bis_bar(p), BIS_GX, pole=lambda sx: [sx * 1.0, -1.0, -0.3])


_BIS, _BIS_KEYS = _updown(bis_pose, 19, 10, 33)
mv('ex-barbell-incline-shoulder-raise', _BIS,
   ('Rückenlage auf der Schrägbank 30°, Füße flach neben der Bank; Langhantel (30 kg) im Obergriff 50 cm, Arme gestreckt '
    'senkrecht über den Schultern.',
    {'O': 'Schulterblätter von der Lehne gelöst, Stange 7 cm höher, Ellbogen gestreckt; kurz halten.'},
    'Ellbogen gestreckt, Rumpf auf der Lehne.',
    'Ellbogen beugen.'),
   seq_of(_BIS_KEYS), {'cam': [-3.2, -0.6, 1.20], 'target': [0.0, 0.1, 0.9], 'lens': 40},
   props=G.hantelbank(30, 15, HPR['IBP2_PIVOT']) + G.langhantel('BB'),
   soll={'A': {'ellbogenR': (0, 3), 'griffR': (-25, -43, 140)}, 'O': {'ellbogenR': (0, 3), 'griffR': (-25, -43, 147)}})


# ---------- #3239 Langhantelrudern für die hintere Schulter ----------
# Langhantel 30 kg (2 × 5 kg, Ø 23 cm). Stand hüftbreit, Knie 20°, Rumpf 80° vor (Schultergelenke 93 cm, senkrecht über
# der Stange), Obergriff 80 cm, Arme hängen: Stange 36 cm. Die Ellbogen gehen seitlich hoch (Oberarme 90° zum Rumpf),
# die Schulterblätter zusammen; die Stange steigt senkrecht bis 5 cm unter die obere Brust (75 cm).
BRD_GX = 0.40
BRD_TOP = 0.75


def brd_body():
    return OL['lb_body'](20.0, 77.0, 0.33, x=0.125, out=5.0)


def brd_pose(e):
    b = brd_body()
    y = (joint(b, 'upperarmL')[1] + joint(b, 'upperarmR')[1]) / 2
    p = HP['retract'](b, 8.0 * e)
    h = OL['lb_hang_clear'](p, bar_y=y, gx=BRD_GX)
    if e <= 0:
        return h
    return OL['lb_set'](p, [0.0, y, h['BBz'] + (BRD_TOP - h['BBz']) * e], BRD_GX, pole=lambda sx: [sx, 0.0, 0.6])


_BRD, _BRD_KEYS = _updown(brd_pose, 24, 7, 46)
mv('ex-barbell-rear-delt-row', _BRD,
   ('Langhantel 30 kg; Stand hüftbreit, Knie 20°, Oberkörper 80° vor, Obergriff 80 cm, Arme gestreckt: Stange hängt '
    'senkrecht unter den Schultergelenken (36 cm).',
    {'O': 'Ziehen: Ellbogen weit seitlich (90° zum Rumpf), Schulterblätter zusammen; Stange senkrecht bis 5 cm unter '
          'die obere Brust (75 cm); kurz halten.',
     'D68': 'Senken, bis die Arme wieder gestreckt sind.'},
    'Rumpf.',
    'Aufrichten.'),
   seq_of(_BRD_KEYS),
   {'cam': [-3.4, 0.0, 0.90], 'target': [0.0, 0.05, 0.62], 'lens': 32},
   props=G.langhantel('BB'),
   soll={'A': {'knieR': (20, 2), 'rumpf': (80, 3), 'ellbogenR': (0, 4)}, 'O': {'rumpf': (80, 3)}})


# ---------- #3240 Schulterzucken mit Langhantel hinter dem Rücken ----------
# Langhantel 60 kg aus dem Rack (steht hinter der Figur, Haken auf Stangenhöhe). Stand hüftbreit, Knie locker, Rumpf
# aufrecht; Stange hinter dem Gesäß im Obergriff 50 cm, Handflächen nach hinten, Arme gestreckt. Der Schultergürtel hebt
# sich senkrecht 10 cm (Schlüsselbeine kippen nach oben), die Stange steigt mit.
SBB_GX = 0.25
SBB_Y = 0.20


def heben(p, d):
    """Schultergelenke um d (m, Welt) verschieben: Schlüsselbeine drehen, bis die Verschiebung längs d stimmt."""
    f = fk(p, ROOT0)
    q = dict(p)
    n = math.sqrt(sum(c * c for c in d))
    if n < 1e-6:
        return q
    for sd in 'LR':
        a, b = f['clav' + sd]
        v = [b[i] - a[i] for i in range(3)]
        length = math.sqrt(sum(c * c for c in v))
        lo, hi = 0.0, 4.0
        for _ in range(40):
            k = (lo + hi) / 2
            w = [v[i] + k * d[i] for i in range(3)]
            s = length / math.sqrt(sum(c * c for c in w))
            if sum((w[i] * s - v[i]) * d[i] for i in range(3)) / n < n:
                lo = k
            else:
                hi = k
        q['clav' + sd] = dir_to('clav' + sd, w)
    return q


def sbb_pose(e):
    b = CX['stand'](0.0, {'L': (0.125, 0.0), 'R': (-0.125, 0.0)}, 4.0)
    return OL['lb_hang'](heben(b, [0.0, 0.0, 0.10 * e]), SBB_Y, SBB_GX)


# Arme gestreckt am Gesäß: Handflächen nach hinten (Obergriff)
griffseite.FLAECHE['barbell-shrug-behind-the-back'] = lambda h, sg, t: [0.0, -h[2], h[1]]
_SBB, _SBB_KEYS = _updown(sbb_pose, 19, 19, 34)
mv('ex-barbell-shrug-behind-the-back', _SBB,
   ('Langhantel 60 kg aus dem Rack; Stand hüftbreit, Knie locker, Rumpf aufrecht, Rücken zum Rack; Stange hinter dem '
    'Gesäß (87 cm), Obergriff 50 cm, Handflächen nach hinten, Arme gestreckt, Schultern tief.',
    {'O': 'Hochziehen: Schultern steigen senkrecht zu den Ohren um 10 cm, Arme bleiben gestreckt; Stange 98 cm; halten.',
     'D65': 'Senken, bis die Schultern tief hängen.'},
    'Arme gestreckt, Rumpf aufrecht.',
    'Vorbeugen.'),
   seq_of(_SBB_KEYS),
   {'cam': [-2.4, 2.4, 1.40], 'target': [0.0, 0.05, 1.00], 'lens': 32},
   props=G.langhantel('BB', scheibe=HP['BR_PLATE']) + G.rack(0.0, 0.30, haken=0.86, ablage=0.45),
   soll={'A': {'ellbogenR': (0, 4), 'rumpf': (0, 3)}, 'O': {'ellbogenR': (0, 4), 'rumpf': (0, 3)}})


# ---------- #3241 Silverback Shrug mit Langhantel ----------
# Langhantel 40 kg (2 × 10 kg). Stand hüftbreit, Knie 20°, Rumpf 45° vor, Obergriff 55 cm, Arme gestreckt: Stange hängt
# vor den Knien (62 cm). Die Schulterblätter ziehen nach hinten oben zusammen, die Arme bleiben gestreckt: Stange 6 cm
# höher; halten, lösen.
SIL_GX = 0.275
SIL_PLATE = (0.165, 0.03, '#24272F')


def sil_pose(e):
    b = OL['lb_body'](20.0, 45.0, 0.21, x=0.125, out=5.0)
    n = HP['trunk_axes'](b)[3]
    y = OL['lb_hang_clear'](b, gx=SIL_GX)['BBy']
    d = [-0.048 * n[i] for i in range(3)]                       # nach hinten (vom Bauch weg)
    d[2] += 0.014                                               # und oben
    return OL['lb_hang'](heben(b, [c * e for c in d]), y, SIL_GX)


# Arme gestreckt vor dem Körper: Handflächen zum Körper (Obergriff)
griffseite.FLAECHE['barbell-silverback-shrug'] = lambda h, sg, t: [0.0, -h[2], h[1]]
_SIL, _SIL_KEYS = _updown(sil_pose, 19, 14, 39)
mv('ex-barbell-silverback-shrug', _SIL,
   ('Langhantel 40 kg; Stand hüftbreit, Knie 20°, Oberkörper 45° vor, Rücken gerade, Obergriff 55 cm, Arme gestreckt: '
    'Stange hängt vor den Knien (62 cm).',
    {'O': 'Zusammenziehen: Schulterblätter nach hinten oben, Arme bleiben gestreckt; Stange 6 cm höher; kurz halten.',
     'D64': 'Lösen: Schultern sinken wieder nach vorn unten.'},
    'Arme gestreckt, Rumpfwinkel.',
    'Rudern.'),
   seq_of(_SIL_KEYS),
   {'cam': [-3.4, 0.0, 1.00], 'target': [0.0, 0.05, 0.75], 'lens': 32},
   props=G.langhantel('BB', scheibe=SIL_PLATE),
   soll={'A': {'knieR': (20, 2), 'rumpf': (45, 2), 'ellbogenR': (0, 4)}, 'O': {'ellbogenR': (0, 4)}})


# ---------- #3242 Seitheben am Kabelzug hinter dem Rücken ----------
# Kabelturm 30 cm neben der linken Körperseite, Rolle tief (17 cm) und hinter der Figur; das Seil läuft schräg hinter den
# Oberschenkeln zur rechten Hand am Einhandgriff neben der rechten Hüfte. Der leicht gebeugte Arm hebt seitlich im Viertelkreis
# auf Schulterhöhe (Griff 138 cm), Handfläche unten; linker Arm hängt.
BCL_ROLLE = [0.50, 0.32, 0.17]
BCL_R = 0.606


def bcl_pose(e):
    e = round(e, 4)
    p = CX['stand'](0.0, {'L': (0.10, 0.0), 'R': (-0.10, 0.0)}, 4.0)
    s = joint(p, 'upperarmR')
    a = math.radians(12.0 + 71.0 * e)
    y = 0.06 * (1 - e)                                          # unten knapp hinter der Hüfte, damit das Seil frei läuft
    r = math.sqrt(BCL_R ** 2 - y ** 2)
    return CA['arm_exact'](p, 'R', [s[0] - r * math.sin(a), s[1] + y, s[2] - r * math.cos(a)], [0.0, 1.0, 0.2])


def bcl_props():
    from ablauf_carry import _grip
    return G.mit_seil(G.kabelturm(BCL_ROLLE, 'links', 'handR', last=2),
                      round(math.dist(BCL_ROLLE, _grip(bcl_pose(0.0), 'R')), 4)) + [{'t': 'handle', 'hand': 'R', 'len': 0.13}]


# Handfläche unten zum Oberschenkel, oben zum Boden
griffseite.FLAECHE['behind-the-back-cable-lateral-raise'] = lambda h, sg, t: [-sg * h[2], 0.0, sg * h[0]]
_BCL, _BCL_KEYS = _updown(bcl_pose, 24, 7, 51)
mv('ex-behind-the-back-cable-lateral-raise', _BCL,
   ('Stand hüftbreit, linke Seite 30 cm neben dem Kabelturm, Rolle tief hinter der Figur; Seil läuft frei hinter den '
    'Oberschenkeln zum Einhandgriff in der rechten Hand neben der rechten Hüfte (86 cm), Arm leicht gebeugt.',
    {'O': 'Heben: rechter Arm seitlich im Viertelkreis bis auf Schulterhöhe (Griff 138 cm), Handfläche nach unten; '
          'kurz halten.',
     'D72': 'Langsam senken, bis der Griff wieder neben der Hüfte ist.'},
    'Rumpf, linker Arm.',
    'Seil schleift am Körper.'),
   seq_of(_BCL_KEYS),
   {'cam': [1.7, 2.95, 1.30], 'target': [-0.05, 0.05, 0.95], 'lens': 32},
   props=bcl_props(),
   soll={'A': {'rumpf': (0, 3), 'ellbogenR': (10, 6)}, 'O': {'rumpf': (0, 3), 'griffR': {'tol': 3, 'xyz': (None, None, 138)}}})


# ---------- #3243 Vorgebeugter High Pull ----------
# Zwei 8-kg-Kurzhanteln im Obergriff. Stand hüftbreit, Knie 15°, Rumpf 30° vor (Schultergelenke 133 cm): die Hanteln hängen
# vor den Oberschenkeln (72 cm). Ellbogen hoch nach außen bis 6 cm über die Schultergelenke, Hanteln nahe am Körper
# bis vor die untere Brust (115 cm). 3,2 s: 1,0 hoch, 0,3 halten, 1,9 senken.
BHP_TOP = (0.26, -0.22, 1.15)


def srh_db_quer(pt, total=0.30, head=0.075, r_head=0.05):
    """Kurzhantel (8 kg) waagrecht quer (Achse x), Mitte am Posenpunkt pt."""
    def at(x):
        return {'at': 'p:' + pt, 'off': [round(x, 4), 0, 0]}
    a = total / 2
    return [G.rohr(at(-a + head), at(a - head), 0.0175, '#8A8F99', 1.0),
            G.rohr(at(-a), at(-a + head), r_head, '#24272F'), G.rohr(at(a - head), at(a), r_head, '#24272F')]


def bhp_pose(e):
    e = round(e, 4)
    p = OL['lb_body'](15.0, 30.0, 0.15, x=0.125, out=5.0)
    for sd, sx in (('L', 1), ('R', -1)):
        S, y0 = joint(p, 'upperarm' + sd), -0.12
        z0 = S[2] - math.sqrt((CA['_arm_len'](sd) - 1e-4) ** 2 - (y0 - S[1]) ** 2 - (0.19 - abs(S[0])) ** 2)
        a = (0.19, y0, z0)
        t = [a[i] + (BHP_TOP[i] - a[i]) * e for i in range(3)]
        p = CA['arm_exact'](p, sd, [sx * t[0], t[1], t[2]], [sx, 0.0, 0.8 * e])
        p = dict(p, **{'DB%s%s' % (sd, c): v for c, v in zip('xyz', [sx * t[0], t[1], t[2]])})
    return p


_BHP, _BHP_KEYS = _updown(bhp_pose, 24, 7, 46)
mv('ex-bent-high-pulls', _BHP,
   ('Zwei Kurzhanteln 8 kg; Stand hüftbreit, Knie 15°, Oberkörper 30° vor, Rücken gerade; Obergriff, Arme hängen '
    'gestreckt, Hanteln vor den Oberschenkeln (72 cm).',
    {'O': 'Ziehen: Ellbogen hoch nach außen bis über Schulterhöhe, Hanteln nah am Körper bis vor die untere Brust '
          '(115 cm); kurz halten.',
     'D68': 'Langsam senken, bis die Arme gestreckt sind.'},
    'Rumpfwinkel.',
    'Aufrichten.'),
   seq_of(_BHP_KEYS),
   {'cam': [-3.3, -0.6, 1.10], 'target': [0.0, -0.02, 0.90], 'lens': 32},
   props=srh_db_quer('DBL') + srh_db_quer('DBR'),
   soll={'A': {'knieR': (15, 2), 'rumpf': (30, 2), 'ellbogenR': (0, 4), 'griffR': {'xyz': (None, None, 72), 'tol': 2}},
         'O': {'rumpf': (30, 2), 'griffR': (-26, 22, 115)}})


# ---------- Vorgebeugtes Seitheben (#3244 und folgende) ----------
def srh_beuge(p, sd, w, ell=15.0):
    """Arm in der Querebene durch das Schultergelenk, w Grad aus der Senkrechten nach außen, Ellbogen um ell Grad gebeugt;
    der Ellbogen zeigt unten nach außen und oben zur Decke."""
    sx = 1 if sd == 'L' else -1
    S, a = joint(p, 'upperarm' + sd), math.radians(w)
    l1, l2 = CX['_blen']('upperarm' + sd), CX['_blen']('forearm' + sd) + 0.45 * CX['_blen']('hand' + sd)
    r = math.sqrt(l1 * l1 + l2 * l2 + 2 * l1 * l2 * math.cos(math.radians(ell)))
    q = CA['arm_exact'](p, sd, [S[0] + sx * r * math.sin(a), S[1], S[2] - r * math.cos(a)],
                        [sx * math.cos(a), 0.0, math.sin(a)])
    return srh_hand(q, sd, srh_seitlich)


def srh_hand(p, sd, flaeche):
    """Handfläche nach flaeche(h, sg) legen; eine Hantel aus srh_db liegt dann schon richtig in der Faust."""
    import armdrehung as A
    import numpy as np
    k = fk(p, ROOT0)['hand' + sd]
    h = A._norm(np.array(k[1]) - np.array(k[0]))
    v = np.array(flaeche(h, 1 if sd == 'R' else -1), float)
    return dict(p, **{'hand' + sd: A._lage('hand' + sd, h, A._norm(v - (v @ h) * h))})


def srh_vorgebeugt(body, w0, w1, e, ell=15.0, ret=8.0):
    """Beide Arme heben e = 0 … 1 von w0 auf w1 Grad, die Schulterblätter rücken dabei ret Grad zusammen."""
    e = round(e, 4)
    p = HP['retract'](body, ret * e)
    for sd in 'LR':
        p = srh_beuge(p, sd, w0 + (w1 - w0) * e, ell)
    return p


# ---------- #3244 Vorgebeugtes Seitheben mit Kopf auf der Bank ----------
# Hantelbank mit Lehne 30° (Oberkante 87 cm), die Figur steht hinter dem hohen Ende. Knie 10°, Rumpf 80° vor, damit die Stirn
# auf der Oberkante liegt (Helm: Halbmesser 17 cm). Zwei 6-kg-Kurzhanteln, Ellbogen 15°: Viertelkreis seitlich um
# die Schultern, Griffe 36 → 97 cm.
BHB_LEAN = 77.0


def bhb_body():
    return OL['lb_body'](10.0, BHB_LEAN, 0.24, x=0.125, out=5.0, head=90.0)


def bhb_pivot():
    """Drehpunkt (y, z) der Lehne: die Oberkante liegt vorn unten am Helm (Stirn, 1 cm eingedrückt)."""
    a, b = fk(bhb_body(), ROOT0)['head']
    a30 = math.radians(30.0)
    kante = 0.44 + 0.86 * math.sin(a30)
    dz = (a[2] + b[2]) / 2 - kante
    return (round((a[1] + b[1]) / 2 - math.sqrt(0.16 ** 2 - dz ** 2) - 0.86 * math.cos(a30), 4), 0.44)


_BHB, _BHB_KEYS = _updown(lambda e: srh_vorgebeugt(bhb_body(), 2.0, 88.0, e), 24, 10, 48)
griffseite.FLAECHE['bent-over-dumbbell-rear-delt-raise-with-head-on-bench'] = srh_seitlich
mv('ex-bent-over-dumbbell-rear-delt-raise-with-head-on-bench', _BHB,
   ('Stand hinter dem hohen Ende einer Schrägbank (Lehne 30°, Oberkante 87 cm), Knie 10°, Oberkörper 80° vor, Stirn auf '
    'der Oberkante; zwei Kurzhanteln, Arme hängen mit leicht gebeugten Ellbogen, Handflächen zueinander.',
    {'O': 'Heben: Arme seitlich im Viertelkreis bis auf Schulterhöhe (97 cm), Schulterblätter zusammen, Handflächen '
          'nach unten; kurz halten.',
     'D72': 'Langsam senken, bis die Arme wieder hängen.'},
    'Stirn auf dem Polster, Rumpf, Ellbogenwinkel.',
    'Kopf hebt.'),
   seq_of(_BHB_KEYS),
   {'cam': [-1.0, -3.3, 1.30], 'target': [0.0, -0.25, 0.65], 'lens': 32},
   props=G.hantelbank(30, 15, bhb_pivot()) + srh_db('L') + srh_db('R'),
   soll={'A': {'knieR': (10, 2), 'rumpf': (80, 3), 'ellbogenR': (15, 2), 'griffR': {'xyz': (None, None, 36), 'tol': 2}},
         'O': {'rumpf': (80, 3), 'ellbogenR': (15, 2), 'griffR': {'xyz': (None, None, 96), 'tol': 2}}})


# ---------- #3245 Vorgebeugtes Seitheben im Sitz ----------
# Sitz am Bankende (44 cm, Hüftgelenke 53 cm), Füße zusammen und 20 cm vor den Knien, Rumpf 70° vor: die Brust liegt dicht über
# den Oberschenkeln, Schultergelenke 70 cm. Die Arme hängen neben den Knien hinter den Waden, Griffe 9 cm über
# dem Boden; Viertelkreis seitlich bis auf Schulterhöhe.
BLR_LEAN, BLR_VOR = 67.5, 0.20


def blr_body():
    p = CX['body']((0.0, 0.0, 0.53), BLR_LEAN, head=45.0)
    lt, ls = CX['_blen']('thighL'), CX['_blen']('shinL')
    zk = 0.088 + math.sqrt(ls * ls - BLR_VOR ** 2)
    for sd, sx in (('L', 1), ('R', -1)):
        h = joint(p, 'thigh' + sd)
        dz = zk - h[2]
        p['thigh' + sd] = dir_to('thigh' + sd, [0.0, -math.sqrt(lt * lt - dz * dz), dz])
        p['shin' + sd] = dir_to('shin' + sd, [-sx * 0.01, -BLR_VOR, 0.088 - zk])
        p['foot' + sd] = dir_to('foot' + sd, [0.0, -math.cos(math.radians(8.5)), -math.sin(math.radians(8.5))])
    return p


_BLR, _BLR_KEYS = _updown(lambda e: srh_vorgebeugt(blr_body(), 5.0, 88.0, e), 24, 10, 48)
griffseite.FLAECHE['bent-over-lateral-raises'] = srh_seitlich
mv('ex-bent-over-lateral-raises', _BLR,
   ('Sitz am Ende der Flachbank, Füße zusammen; Oberkörper 70° vor, Brust dicht über den Oberschenkeln; zwei 6-kg-Kurzhanteln '
    'im Neutralgriff, Arme hängen hinter den Waden (Griffe 9 cm über dem Boden), Ellbogen 15°.',
    {'O': 'Heben: Arme seitlich im Viertelkreis bis waagrecht auf Schulterhöhe, Schulterblätter zusammen, Handflächen '
          'nach unten; kurz halten.',
     'D72': 'Langsam senken, bis die Arme wieder hängen.'},
    'Rumpf auf den Oberschenkeln, Ellbogenwinkel.',
    'Aufrichten; Rudern.'),
   seq_of(_BLR_KEYS),
   {'cam': [-1.0, -3.0, 0.95], 'target': [0.0, -0.25, 0.48], 'lens': 34},
   props=G.flachbank(0.0, 0.46) + srh_db('L', 0.27, 0.07, 0.05) + srh_db('R', 0.27, 0.07, 0.05),
   soll={'A': {'rumpf': (70, 3), 'ellbogenR': (15, 2), 'griffR': {'xyz': (None, None, 9), 'tol': 2}},
         'O': {'rumpf': (70, 3), 'ellbogenR': (15, 2), 'griffR': {'xyz': (None, None, 70), 'tol': 3}}})


# ---------- #3246 Vorgebeugtes Seitheben am unteren Kabelzug ----------
# Kabelturm 50 cm neben der linken Seite, Rolle tief (17 cm) auf Höhe der Schultergelenke. Stand hüftbreit, Knie 20°, Rumpf
# 75° vor, linke Hand auf dem linken Oberschenkel. Rechter Arm (Ellbogen 15°) in der Querebene: Griff von vor dem linken
# Knie (44 cm) nach rechts außen auf Schulterhöhe (99 cm); das Seil läuft vor den Beinen unter dem Rumpf durch.
BLP_W0, BLP_W1 = -27.0, 88.0


def blp_body():
    p = OL['lb_body'](20.0, 72.5, 0.26, x=0.125, out=5.0)
    h, t = fk(p, ROOT0)['thighL']
    m = [h[i] + 0.62 * (t[i] - h[i]) for i in range(3)]
    return CA['arm_exact'](p, 'L', [m[0] + 0.02, m[1] - 0.075, m[2] + 0.055], [1.0, 0.1, 0.2])


def blp_pose(e):
    e = round(e, 4)
    p = blp_body()
    p = dict(p, clavR=HP['retract'](p, -4.0 + 12.0 * e)['clavR'])
    return srh_beuge(p, 'R', BLP_W0 + (BLP_W1 - BLP_W0) * e)


def blp_rolle():
    return [0.65, round(joint(blp_body(), 'upperarmR')[1], 3), 0.17]


def blp_props():
    from ablauf_carry import _grip
    r = blp_rolle()
    return G.mit_seil(G.kabelturm(r, 'links', 'handR', last=2),
                      round(math.dist(r, _grip(blp_pose(0.0), 'R')), 4)) + [{'t': 'handle', 'hand': 'R', 'len': 0.13}]


# Rechts wie beim Seitheben (unten zur Körpermitte, oben zum Boden), links flach auf dem Oberschenkel
griffseite.FLAECHE['bent-over-low-pulley-side-lateral'] = (
    lambda h, sg, t: srh_seitlich(h, sg) if sg > 0 else [0.0, 0.85, -0.5])
_BLP, _BLP_KEYS = _updown(blp_pose, 24, 10, 48)
mv('ex-bent-over-low-pulley-side-lateral', _BLP,
   ('Stand hüftbreit, linke Seite 50 cm neben dem Kabelturm, Rolle tief; Knie 20°, Oberkörper 75° vor; rechte Hand hängt '
    'mit dem Einhandgriff vor dem linken Knie, linke Hand auf dem linken Oberschenkel.',
    {'O': 'Heben: rechter Arm quer vor dem Körper nach rechts außen bis auf Schulterhöhe (99 cm), Handfläche nach '
          'unten; kurz halten.',
     'D72': 'Langsam senken, bis der Griff wieder vor dem linken Knie ist.'},
    'Rumpf dreht nicht, linker Arm, Ellbogenwinkel.',
    'Aufrichten.'),
   seq_of(_BLP_KEYS),
   {'cam': [-1.2, -3.3, 1.10], 'target': [0.05, -0.05, 0.75], 'lens': 32},
   props=blp_props(),
   soll={'A': {'knieR': (20, 2), 'rumpf': (75, 3), 'ellbogenR': (15, 2), 'griffR': (11, 18, 44)},
         'O': {'rumpf': (75, 3), 'ellbogenR': (15, 2), 'griffR': {'xyz': (None, None, 99), 'tol': 2}}})


# ---------- #3247 Vorgebeugtes Rudern mit Außenrotation ----------
# Ohne Gewicht, lockere Fäuste. Stand hüftbreit, Knie 20°, Rumpf 77° vor, Stirn auf der Oberkante einer Stuhllehne (90 cm; Helm:
# Halbmesser 17 cm). Rudern: Oberarme seitlich bis waagrecht, Unterarme bleiben senkrecht (Hände 37 → 67 cm);
# dann drehen die Oberarme um ihre Achse, die Unterarme klappen 90° nach vorn oben (Hände neben dem Kopf, 99 cm);
# auf demselben Weg zurück. 4,4 s: 1,0 rudern, 1,0 drehen, 1,0 zurück, 1,4 senken.
RER_W0, RER_W1 = 3.0, 88.0


def rer_body():
    return OL['lb_body'](20.0, 74.0, 0.27, x=0.125, out=5.0, head=90.0)


def rer_flaeche(h, sg, t=0.0):
    """Handfläche unten nach hinten (Obergriff), nach dem Drehen zum Boden."""
    return [0.0, -h[2], h[1]]


def rer_pose(e, r):
    """e = 0 Arme hängen, 1 Oberarme waagrecht; r = 0 Unterarme senkrecht, 1 waagrecht nach vorn."""
    p = HP['retract'](rer_body(), 8.0 * e)
    w, b = math.radians(RER_W0 + (RER_W1 - RER_W0) * e), math.radians(90.0 * r)
    for sd, sx in (('L', 1), ('R', -1)):
        d = [0.0, -math.sin(b), -math.cos(b)]
        p = dict(p, **{'upperarm' + sd: dir_to('upperarm' + sd, [sx * math.sin(w), 0.0, -math.cos(w)]),
                       'forearm' + sd: dir_to('forearm' + sd, d), 'hand' + sd: dir_to('hand' + sd, d),
                       'faust' + sd: 0.8})
        p = srh_hand(p, sd, rer_flaeche)
    return p


def rer_lehne():
    """Mitte der Stuhllehne (y): die Oberkante liegt vorn unten am Helm (Stirn, 1 cm eingedrückt)."""
    a, b = fk(rer_body(), ROOT0)['head']
    dz = (a[2] + b[2]) / 2 - G.STUHL_LEHNE
    return round((a[1] + b[1]) / 2 - math.sqrt(0.16 ** 2 - dz ** 2) - 0.015, 4)


def rer_keys():
    def k(f, n):
        return 0.5 - 0.5 * math.cos(math.pi * f / n)
    keys = [(f, 'A' if f == 0 else 'U%d' % f, rer_pose(k(f, 24), 0.0)) for f in range(0, 24, 4)]
    keys += [(24, 'O', rer_pose(1.0, 0.0))]
    keys += [(24 + f, 'R%d' % f, rer_pose(1.0, k(f, 24))) for f in range(4, 24, 4)]
    keys += [(48, 'V', rer_pose(1.0, 1.0))]
    keys += [(48 + f, 'Z%d' % f, rer_pose(1.0, 1.0 - k(f, 24))) for f in range(4, 24, 4)]
    keys += [(72, 'P', rer_pose(1.0, 0.0))]
    keys += [(72 + f, 'D%d' % f, rer_pose(1.0 - k(f, 34), 0.0)) for f in range(5, 32, 5)]
    return timed(keys, 106)


_RER, _RER_KEYS = rer_keys()
griffseite.FLAECHE['bent-over-row-to-external-rotation'] = rer_flaeche
mv('ex-bent-over-row-to-external-rotation', _RER,
   ('Stand hüftbreit, Knie 20°, Oberkörper 77° vor, Stirn auf der Oberkante einer Stuhllehne (90 cm); Arme hängen ohne '
    'Gewicht, Handflächen nach hinten.',
    {'O': 'Rudern: Ellbogen seitlich bis auf Schulterhöhe, 90° gebeugt, Unterarme senkrecht nach unten.',
     'V': 'Drehen: Unterarme klappen nach vorn oben bis waagrecht neben den Kopf (Außenrotation 90°), Ellbogen bleiben '
          'auf Schulterhöhe.',
     'P': 'Zurückdrehen, bis die Unterarme wieder senkrecht hängen.',
     'D102': 'Senken, bis die Arme gestreckt hängen.'},
    'Stirn auf der Lehne, Rumpf.',
    'Ellbogen sinken beim Drehen.'),
   seq_of(_RER_KEYS),
   {'cam': [-3.1, -1.1, 1.20], 'target': [0.0, -0.30, 0.65], 'lens': 32},
   props=G.stuhl_vorn((0.0, rer_lehne())),
   soll={'A': {'knieR': (20, 2), 'rumpf': (77, 3), 'ellbogenR': (0, 5)},
         'O': {'ellbogenR': (88, 3), 'griffR': {'xyz': (None, None, 67), 'tol': 3}},
         'V': {'ellbogenR': (90, 3), 'griffR': {'xyz': (None, None, 98), 'tol': 3}}})


# ---------- #3248 Butterfly Reverse ----------
# Butterfly-Gerät (#1914), umgestellt: Sitz 45 cm verkehrt herum, Brust am Polster, dessen Oberkante unter den Armen
# bleibt. Die senkrechten Griffe hängen an Hebeln, die um senkrechte Achsen über den Schultergelenken drehen: fast
# gestreckte Arme (Ellbogen 10°) laufen auf Schulterhöhe (105 cm) von vorn (Griffe 15 cm auseinander) waagrecht nach
# außen bis in die Schulterebene.
BRV_SEAT, BRV_TOP, BRV_R = 0.45, 1.62, 0.6045
BRV_SY = -1.02                                    # Säule mit Gewichtsstapel vor den Händen


def brv_achse(sx):
    s = joint(CX['seated_upright'](BRV_SEAT), 'upperarm' + ('L' if sx > 0 else 'R'))
    return [s[0], s[1], s[2]]


def brv_pose(e):
    p = HP['retract'](CX['seated_upright'](BRV_SEAT), 3.0 * e ** 3)
    for sd, sx in (('L', 1), ('R', -1)):
        a = brv_achse(sx)
        w0 = math.asin((abs(a[0]) - 0.075) / BRV_R)                   # vorn: Griffe 7,5 cm neben der Mitte
        w = -w0 + (math.pi / 2 + w0) * e
        g = [a[0] + sx * BRV_R * math.sin(w), a[1] - BRV_R * math.cos(w), a[2]]
        p = CA['arm_exact'](p, sd, g, [sx * math.cos(w), math.sin(w), -0.3])
        p.update({'G' + sd + c: round(v, 4) for c, v in zip('xyz', g)})
    return dict(p, STKx=0.0, STKy=BRV_SY, STKz=round(0.606 + 0.35 * e, 4))


def brv_maschine():
    """Sitz auf einer Säule, Brustpolster an einem Ausleger der Stapelsäule, oben zwei Träger zu den Achsen über den
    Schultern; je Arm ein Hebel, eine Stange hinab und der senkrechte Griff (20 cm, Ø 32 mm) am Pose-Punkt GL/GR."""
    sy, rahmen, hebel = BRV_SY, G.SCHWARZ, '#2A2E37'
    out = [G.quader(-0.20, 0.20, -0.19, 0.19, BRV_SEAT - 0.07, BRV_SEAT, G.POLSTER),
           G.quader(-0.04, 0.04, -0.05, 0.05, 0.05, BRV_SEAT - 0.07, rahmen),
           G.quader(-0.05, 0.05, sy, 0.30, 0.0, 0.05, rahmen), G.quader(-0.30, 0.30, 0.22, 0.30, 0.0, 0.05, rahmen),
           G.quader(-0.35, 0.35, sy - 0.12, sy + 0.12, 0.0, 0.05, rahmen),
           G.quader(-0.15, 0.15, BRV_PAD - 0.06, BRV_PAD, 0.60, 0.97, G.POLSTER),
           G.rohr([0.0, BRV_PAD - 0.05, 0.80], [0.0, sy + 0.24, 0.80], 0.03),
           G.rohr([0.0, sy + 0.24, 0.05], [0.0, sy + 0.24, 0.83], 0.035)]
    for sx in (-1, 1):
        a = brv_achse(sx)
        out += [G.quader(sx * 0.22 - 0.03, sx * 0.22 + 0.03, sy - 0.04, sy + 0.04, 0.05, BRV_TOP + 0.14, rahmen),
                G.quader(sx * 0.19 - 0.03, sx * 0.19 + 0.03, sy, a[1] + 0.05, BRV_TOP + 0.07, BRV_TOP + 0.14, rahmen),
                G.rohr([a[0], a[1], BRV_TOP - 0.04], [a[0], a[1], BRV_TOP + 0.09], 0.04, G.METALL, 0.8),
                G.rohr([sx * 0.10, sy, 0.05], [sx * 0.10, sy, BRV_TOP + 0.08], 0.0125, G.METALL, 0.8)]

        def rel(z, g='p:G' + ('L' if sx > 0 else 'R')):
            return {'at': g, 'off': [0.0, 0.0, z]}
        out += [G.rohr([a[0], a[1], BRV_TOP], rel(BRV_TOP - a[2]), 0.025, hebel),
                G.rohr(rel(BRV_TOP - a[2]), rel(0.10), 0.018, hebel), G.rohr(rel(-0.10), rel(0.10), 0.016, G.POLSTER)]
    out += [G.quader(-0.25, 0.25, sy - 0.04, sy + 0.04, BRV_TOP + 0.07, BRV_TOP + 0.14, rahmen),
            G.quader(-0.19, 0.19, sy - 0.13, sy - 0.11, 0.05, BRV_TOP + 0.07, '#1D2027'),
            {'t': 'line', 'from': 'p:STK', 'to': [0.0, sy, BRV_TOP + 0.08], 'r': 0.004, 'color': '#0E0F12'}]
    out += [G.quader(-0.15, 0.15, sy - 0.10, sy + 0.10, 0.06 + i * 0.026, 0.085 + i * 0.026, '#24272F') for i in range(17)]
    return out + [{'t': 'box', 'loc': [0.0, 0.0, -0.0126 - 0.026 * i], 'scale': [0.15, 0.10, 0.0125], 'color': '#24272F',
                   'pt': 'STK'} for i in range(4)]


BRV_PAD = -0.115
_BRV, _BRV_KEYS = _updown(brv_pose, 24, 10, 48)
mv('ex-butterfly-reverse', _BRV,
   ('Sitz verkehrt herum im Butterfly-Gerät (45 cm), Brust am Polster, Füße flach; Hände an den senkrechten Griffen vor '
    'der Brust 15 cm auseinander auf Schulterhöhe (105 cm), Ellbogen 10°.',
    {'O': 'Öffnen: Arme waagrecht nach außen hinten bis in die Schulterebene, Schulterblätter zusammen; kurz halten.',
     'D72': 'Langsam zurück, bis die Griffe wieder vor der Brust stehen.'},
    'Brust am Polster, Ellbogen 10°.',
    'Ellbogen beugen.'),
   seq_of(_BRV_KEYS),
   {'cam': [-2.35, 2.35, 1.80], 'target': [0.0, -0.30, 0.92], 'lens': 32},
   props=brv_maschine(),
   soll={'A': {'ellbogenR': (10, 5), 'rumpf': (0, 3), 'griffL': {'xyz': (7.5, None, 105), 'tol': 2}},
         'O': {'ellbogenR': (10, 6), 'rumpf': (0, 3), 'griffL': {'xyz': (77, None, 105), 'tol': 2}}})


# ---------- #3249 Frontheben am Kabelzug mit kurzer Stange ----------
# Rücken zum Kabelturm (40 cm), Blick nach −x, Füße 35 cm; das Seil läuft von der tiefen Rolle zwischen den Beinen zur
# Öse der kurzen Stange (50 cm). Obergriff 30 cm, Arme fast gestreckt (Ellbogen 10°): Viertelkreis um die Schultern von
# knapp vor den Oberschenkeln (Stange 86 cm) bis Schulterhöhe (141 cm).
CFR_ROLLE = [0.50, 0.0, 0.17]
CFR_GX, CFR_R, CFR_W = 0.15, 0.6067, (15.0, 88.0)


def cfr_pose(e):
    from ablauf_carry import _grip
    from lib import tilt
    p = CX['stand'](0.0, {'L': (0.175, 0.0), 'R': (-0.175, 0.0)}, 5.0)
    s = joint(p, 'upperarmL')
    w = math.radians(CFR_W[0] + (CFR_W[1] - CFR_W[0]) * e)
    r = math.sqrt(CFR_R ** 2 - (abs(s[0]) - CFR_GX) ** 2)
    for sd, sx in (('L', 1), ('R', -1)):
        p = CA['arm_exact'](p, sd, [sx * CFR_GX, s[1] - r * math.sin(w), s[2] - r * math.cos(w)],
                            [sx * 0.8, math.cos(w), -math.sin(w)])
    p = tilt(p, gz=-90.0)
    a, b = _grip(p, 'L'), _grip(p, 'R')
    return dict(p, **{'BAR' + c: round((a[i] + b[i]) / 2, 4) for i, c in enumerate('xyz')})


def cfr_props():
    def rel(y, x=0.0):
        return {'at': 'p:BAR', 'off': [x, y, 0.0]}
    a = cfr_pose(0.0)
    return G.mit_seil(G.kabelturm(CFR_ROLLE, 'links', 'p:BAR', last=3),
                      round(math.dist(CFR_ROLLE, [a['BAR' + c] for c in 'xyz']), 4)) + [
        G.rohr(rel(-0.25), rel(0.25), 0.014, G.METALL, 0.9), G.rohr(rel(-0.018), rel(0.018), 0.022, '#2A2E37'),
        G.rohr(rel(-0.25), rel(-0.24), 0.018, '#2A2E37'), G.rohr(rel(0.24), rel(0.25), 0.018, '#2A2E37')]


# Obergriff: unten zeigen die Handflächen zum Körper (+x), oben nach unten
griffseite.FLAECHE['cable-front-raise-with-a-small-bar'] = lambda h, sg, t: [-h[2], 0.0, h[0]]
_CFR, _CFR_KEYS = _updown(cfr_pose, 24, 12, 50)
mv('ex-cable-front-raise-with-a-small-bar', _CFR,
   ('Stand mit dem Rücken 40 cm vor dem Kabelturm (Rolle tief), Füße 35 cm auseinander, Knie locker, Rumpf aufrecht; '
    'das Seil läuft zwischen den Beinen nach vorn; kurze Stange im Obergriff (Hände 30 cm auseinander) vor den Oberschenkeln (86 cm).',
    {'O': 'Heben: Arme fast gestreckt vor dem Körper bis auf Schulterhöhe (Stange 141 cm); kurz halten.',
     'D76': 'Langsam senken, bis die Stange wieder vor den Oberschenkeln ist.'},
    'Rumpf.',
    'Zurücklehnen.'),
   seq_of(_CFR_KEYS),
   {'cam': [-0.05, 3.7, 1.30], 'target': [0.12, 0.0, 1.00], 'lens': 32},
   props=cfr_props(),
   soll={'A': {'ellbogenR': (10, 5), 'rumpf': (0, 3)},
         'O': {'ellbogenR': (10, 5), 'rumpf': (0, 3), 'griffR': {'xyz': (None, None, 141), 'tol': 3}}})


# ---------- #3250 Innenrotation am Kabelzug ----------
# Rechte Seite 60 cm neben dem Kabelturm, Rolle auf Unterarmhöhe (115 cm), Einhandgriff in der nahen rechten Hand.
# Ellbogen 90° an den Rippen: Der Unterarm schwenkt waagrecht um den Ellbogen von 45° außen bis quer vor den Bauch
# (Griff 6 cm links der Mitte); das Seil bleibt waagrecht vor dem Unterarm.
CIR_ROLLE = [-0.80, -0.25, 1.15]
CIR_AZ = (45.0, -56.0)


def cir_pose(e):
    p = CX['stand'](0.0, {'L': (0.125, 0.0), 'R': (-0.125, 0.0)}, 5.0)
    return bpa_arm(p, 'R', CIR_AZ[0] + (CIR_AZ[1] - CIR_AZ[0]) * e)


def cir_props():
    from ablauf_carry import _grip
    return G.mit_seil(G.kabelturm(CIR_ROLLE, 'rechts', 'handR', last=2),
                      round(math.dist(CIR_ROLLE, _grip(cir_pose(0.0), 'R')), 4)) + [{'t': 'handle', 'hand': 'R', 'len': 0.13}]


_CIR, _CIR_KEYS = _updown(cir_pose, 24, 10, 43)
mv('ex-cable-internal-rotation', _CIR,
   ('Stand hüftbreit, rechte Seite 60 cm neben dem Kabelturm, Rolle auf Unterarmhöhe (115 cm); Einhandgriff in der '
    'rechten Hand, Ellbogen 90° an den Rippen, Unterarm 45° nach außen gedreht.',
    {'O': 'Nach innen: Unterarm waagrecht quer vor den Bauch gedreht, Ellbogen bleibt an den Rippen; kurz halten.',
     'D68': 'Langsam zurück, bis der Unterarm wieder nach außen zeigt.'},
    'Ellbogen an den Rippen.',
    'Rumpf dreht.'),
   seq_of(_CIR_KEYS),
   {'cam': [1.35, -2.75, 1.80], 'target': [-0.25, -0.05, 1.00], 'lens': 32},
   props=cir_props(),
   soll={'A': {'ellbogenR': (90, 5), 'rumpf': (0, 3), 'griffR': {'xyz': (None, None, 115), 'tol': 2}},
         'O': {'ellbogenR': (90, 5), 'rumpf': (0, 3), 'griffR': {'xyz': (6, None, 115), 'tol': 3}}})


# ---------- #3251 Seitheben am Kabelzug ----------
# Linke Seite 40 cm neben dem Kabelturm, Rolle tief und etwas vor der Figur; das Seil läuft vor den Oberschenkeln zum
# Einhandgriff in der fernen rechten Hand. Sie beginnt 18 cm vor der linken Hüfte (92 cm hoch, weiter reicht der Arm
# nicht) und steigt mit fast gestrecktem Arm (Ellbogen 15°) quer vor dem Körper in einem Bogen seitlich auf
# Schulterhöhe. Die linke Hand hält einen senkrechten Haltegriff an der Turmsäule.
CLA_ROLLE = [0.60, -0.28, 0.17]
CLA_R = 0.6026
CLA_A, CLA_B = (0.238, -0.185, -0.523), (-0.993, -0.06, -0.115)      # Armrichtung unten und oben
CLA_HALT = [0.55, -0.03, 1.18]


def cla_pose(e):
    p = CX['stand'](0.0, {'L': (0.125, 0.0), 'R': (-0.125, 0.0)}, 5.0)
    a, b = ([c / math.sqrt(sum(x * x for x in v)) for c in v] for v in (CLA_A, CLA_B))
    w = math.acos(sum(x * y for x, y in zip(a, b)))
    d = [(math.sin((1 - e) * w) * x + math.sin(e * w) * y) / math.sin(w) for x, y in zip(a, b)]
    s = joint(p, 'upperarmR')
    p = CA['arm_exact'](p, 'R', [s[i] + CLA_R * d[i] for i in range(3)], [-0.5, 1.0, 0.1])
    return CA['arm_exact'](p, 'L', CLA_HALT, [0.2, 0.5, -1.0])


def cla_props():
    from ablauf_carry import _grip
    x, y, z = CLA_HALT
    sx = CLA_ROLLE[0] + 0.03
    return G.mit_seil(G.kabelturm(CLA_ROLLE, 'links', 'handR', last=2),
                      round(math.dist(CLA_ROLLE, _grip(cla_pose(0.0), 'R')), 4)) + [
        {'t': 'handle', 'hand': 'R', 'len': 0.13}, G.rohr([x, y, z - 0.11], [x, y, z + 0.11], 0.016, '#2A2E37'),
        G.rohr([x, y, z - 0.11], [sx, y, z - 0.11], 0.016, '#2A2E37'),
        G.rohr([x, y, z + 0.11], [sx, y, z + 0.11], 0.016, '#2A2E37')]


def cla_flaeche(h, sg, t=0.0):
    """Rechts: unten zeigt die Handfläche zum Oberschenkel, oben zum Boden. Links: am senkrechten Haltegriff nach vorn."""
    import numpy as np
    if sg < 0:
        return np.array([0.0, -1.0, 0.0])
    s = min(1.0, max(0.0, (0.4 - h[0]) / 1.39))
    return np.cross(h, (1 - s) * np.array([-0.8, 0.5, -0.3]) + s * np.array([0.0, 1.0, 0.0]))


griffseite.FLAECHE['cable-lateral'] = cla_flaeche
_CLA, _CLA_KEYS = _updown(cla_pose, 24, 7, 51)
mv('ex-cable-lateral', _CLA,
   ('Stand hüftbreit, linke Seite 40 cm neben dem Kabelturm, Rolle tief, linke Hand am Haltegriff des Turms; das Seil '
    'läuft vor den Oberschenkeln zum Einhandgriff in der rechten Hand vor der linken Hüfte (92 cm), Ellbogen 15°.',
    {'O': 'Heben: rechter Arm im Bogen quer vor dem Körper nach außen bis auf Schulterhöhe (Griff 138 cm), Handfläche '
          'nach unten; kurz halten.',
     'D72': 'Langsam senken, bis der Griff wieder vor der linken Hüfte ist.'},
    'Rumpf aufrecht, linker Arm.',
    'Seitneigung vom Turm weg.'),
   seq_of(_CLA_KEYS),
   {'cam': [-0.10, -4.0, 1.30], 'target': [0.12, 0.0, 1.00], 'lens': 32},
   props=cla_props(),
   soll={'A': {'ellbogenR': (15, 4), 'rumpf': (0, 3), 'griffR': {'xyz': (7, 18, 92), 'tol': 3}},
         'O': {'ellbogenR': (15, 4), 'rumpf': (0, 3), 'griffR': {'xyz': (None, None, 138), 'tol': 2}}})


# ---------- #3252 Einarmiger Reverse Fly am Kabelzug ----------
# Linke Seite 60 cm neben dem Kabelturm, Rolle auf Schulterhöhe (141 cm) und so weit vorn wie die Hand am Anfang, damit
# das Seil waagrecht vor der Brust läuft. Rechter Arm fast gestreckt, Griff vor der linken Schulter: waagrechter Bogen um
# die rechte Schulter nach außen bis seitlich in die Schulterebene; linker Arm hängt.
CRF_ROLLE = [0.80, -0.50, 1.41]
CRF_R, CRF_W = 0.6067, (-34.0, 90.0)              # Schwenk des Arms aus der Vorwärtsrichtung nach außen


def crf_pose(e):
    p = CX['stand'](0.0, {'L': (0.125, 0.0), 'R': (-0.125, 0.0)}, 5.0)
    s = joint(p, 'upperarmR')
    w = math.radians(CRF_W[0] + (CRF_W[1] - CRF_W[0]) * e)
    r = math.sqrt(CRF_R ** 2 - (s[2] - CRF_ROLLE[2]) ** 2)
    return CA['arm_exact'](p, 'R', [s[0] - r * math.sin(w), s[1] - r * math.cos(w), CRF_ROLLE[2]],
                           [-math.cos(w), math.sin(w), -0.5])


def crf_props():
    from ablauf_carry import _grip
    return G.mit_seil(G.kabelturm(CRF_ROLLE, 'links', 'handR', last=2),
                      round(math.dist(CRF_ROLLE, _grip(crf_pose(0.0), 'R')), 4)) + [{'t': 'handle', 'hand': 'R', 'len': 0.13}]


# Griff senkrecht: Handfläche vorn nach links, seitlich nach vorn
griffseite.FLAECHE['cable-rear-delt-fly-single-arm'] = lambda h, sg, t: [-h[1], h[0], 0.0]
_CRF, _CRF_KEYS = _updown(crf_pose, 24, 10, 48)
mv('ex-cable-rear-delt-fly-single-arm', _CRF,
   ('Stand hüftbreit, linke Seite 60 cm neben dem Kabelturm, Rolle auf Schulterhöhe (141 cm); Einhandgriff in der '
    'rechten Hand vor der linken Schulter, Arm fast gestreckt, Seil waagrecht.',
    {'O': 'Öffnen: rechter Arm waagrecht im Bogen nach außen bis seitlich auf Schulterhöhe; kurz halten.',
     'D72': 'Langsam zurück, bis der Griff wieder vor der linken Schulter ist.'},
    'Rumpf dreht nicht.',
    'Rumpf dreht auf.'),
   seq_of(_CRF_KEYS),
   {'cam': [-2.05, 2.75, 1.90], 'target': [0.10, -0.15, 1.05], 'lens': 32},
   props=crf_props(),
   soll={'A': {'ellbogenR': (10, 5), 'rumpf': (0, 3), 'griffR': {'xyz': (17, 49, 141), 'tol': 3}},
         'O': {'ellbogenR': (10, 5), 'rumpf': (0, 3), 'griffR': {'xyz': (-77, None, 141), 'tol': 2}}})


# ---------- #3253 Reverse Flys am Kabelzug ----------
# Mittig im Doppelkabelzug, Rollen auf Schulterhöhe 50 cm vor der Schulterlinie, damit die gekreuzten Seile vor Brust und
# Hals frei laufen: linke Hand am rechten Seil, rechte am linken (Einhandgriffe, Daumen oben). Die Arme sind vor der Brust
# gekreuzt (linker oben) und schwenken waagrecht in ein T; Ellbogen 10°.
CRF_ROLLE_Y, CRF_ELB, CRF_OUT, CRF_X, CRF_EPS = -0.50, 10.0, 4.0, 0.10, {'L': 4.5, 'R': -4.5}


def kreuz_props(pa, rolle_z, rolle_y, last=2):
    """Doppelkabelzug mit gekreuzten Seilen (linker Turm zur rechten Hand und umgekehrt), Einhandgriffe in den Händen."""
    from ablauf_carry import _grip
    zs = rolle_z if isinstance(rolle_z, (tuple, list)) else (rolle_z, rolle_z)
    l0 = [round(math.dist(_grip(pa, sd), [sx * 1.475, rolle_y, z]), 4) for sd, sx, z in (('R', 1, zs[0]), ('L', -1, zs[1]))]
    return G.doppelkabelzug(rolle_z, rolle_y, ('handR', 'handL'), l0, last=last) + [CX['d_griff']('L'), CX['d_griff']('R')]


def crf_base(e):
    return HP['retract'](srh_stand(), -4.0 + 12.0 * e)


CRF_IN = {sd: CX['solve_phi'](crf_base(0.0), sd, CRF_EPS[sd] - 3.0, CRF_ELB, -sx * CRF_X) for sd, sx in (('L', 1), ('R', -1))}


def crf_pose(e):
    arms = {sd: (CRF_IN[sd] + (CRF_OUT - CRF_IN[sd]) * e, CRF_EPS[sd] * (1.0 - e) - 3.0) for sd in 'LR'}
    return CX['set_arms'](crf_base(e), arms, CRF_ELB)


# Daumen oben: Handflächen vorn zueinander, im T nach vorn
griffseite.FLAECHE['cable-rear-delt-fly'] = lambda h, sg, t: [-sg * h[1], sg * h[0], 0.0]
_CRF, _CRF_KEYS = _updown(crf_pose, 24, 10, 48)
mv('ex-cable-rear-delt-fly', _CRF,
   ('Stand mittig zwischen zwei Kabeltürmen, Füße hüftbreit, Knie locker, Rumpf aufrecht; Rollen auf Schulterhöhe (141 cm), '
    '50 cm vor der Schulterlinie. Linke Hand am rechten Seil, rechte am linken, Einhandgriffe, Daumen oben; Arme '
    'waagrecht vor der Brust gekreuzt, Ellbogen 10°.',
    {'O': 'Öffnen: Arme waagrecht nach außen in ein T, Schulterblätter zusammen; kurz halten.',
     'D74': 'Langsam zurück, bis die Hände wieder gekreuzt sind.'},
    'Rumpf, Ellbogen 10°.', 'Zurücklehnen.'),
   seq_of(_CRF_KEYS), {'cam': [-1.9, 2.3, 2.20], 'target': [0.0, -0.10, 1.10], 'lens': 30},
   props=kreuz_props(crf_pose(0.0), (1.42, 1.40), CRF_ROLLE_Y),
   soll={'A': {'ellbogenR': (10, 2), 'ellbogenL': (10, 2), 'rumpf': (0, 3)},
         'O': {'ellbogenR': (10, 2), 'griffR': {'xyz': (None, None, 141), 'tol': 3}, 'griffL': {'xyz': (None, None, 141), 'tol': 3}}})


# ---------- #3254 Seitheben sitzend am Kabelzug ----------
# Sitz am Ende der Flachbank (44 cm), linke Seite zum Kabelturm (40 cm neben der Bank), Rolle tief (10 cm) und 90 cm vor der
# Bankkante: So läuft das Seil vor den Schienbeinen und Knien vorbei statt durch die Oberschenkel. Rechte Hand am
# Einhandgriff vor den Knien (Arm 15° gebeugt), sie schwenkt im Bogen zur Seite bis auf Schulterhöhe; linke Hand auf dem
# linken Oberschenkel. Arm 20° vor der Schulterebene.
CSL_ROLLE = [0.545, -0.95, 0.10]
CSL_ELB = 15.0
CSL_HAND = (0.03, -0.53, 0.76)                             # Griff unten: zwischen den Knien, knapp darüber


def csl_pose(e):
    p = CX['seated_upright'](0.44, 0.12)
    S = joint(p, 'upperarmR')
    a = CX['_norm']([CSL_HAND[i] - S[i] for i in range(3)])
    b = [-math.cos(math.radians(20.0)), -math.sin(math.radians(20.0)), 0.0]
    w = math.acos(sum(a[i] * b[i] for i in range(3)))
    d = [(math.sin((1 - e) * w) * a[i] + math.sin(e * w) * b[i]) / math.sin(w) for i in range(3)]
    p = CX['fly_arm'](p, 'R', d, CSL_ELB, [-0.5, 0.6 * e, -1.0 + 0.6 * e])
    k = joint(p, 'shinL')
    return CX['hand_to'](p, 'L', [k[0], k[1] + 0.27, k[2] + 0.08], (1.0, 0.5, -0.2), hand=[-0.05, -1.0, -0.18])


def csl_props():
    from ablauf_carry import _grip
    return (G.flachbank(0.0, 0.51) +
            G.mit_seil(G.kabelturm(CSL_ROLLE, 'links', 'handR', last=1), round(math.dist(CSL_ROLLE, _grip(csl_pose(0.0), 'R')), 4)) +
            [CX['d_griff']('R')])


def csl_flaeche(h, sg, t=0.0):
    """Links flach auf dem Oberschenkel; rechts unten zur Mitte, oben zum Boden."""
    if sg < 0:
        return [0.0, 0.0, -1.0]
    e = min(1.0, max(0.0, -h[0]))
    return [(1 - e), 0.0, -e - 0.3]


griffseite.FLAECHE['cable-seated-lateral-raise'] = csl_flaeche
_CSL, _CSL_KEYS = _updown(csl_pose, 24, 7, 51)
mv('ex-cable-seated-lateral-raise', _CSL,
   ('Sitz aufrecht am Ende der Flachbank, linke Seite zum Kabelturm, Füße flach, Knie 90°; Rolle tief vor den Füßen, das '
    'Seil läuft vor den Schienbeinen zum Einhandgriff in der rechten Hand knapp über den Knien; Arm 15° gebeugt, linke '
    'Hand auf dem Oberschenkel.',
    {'O': 'Heben: rechter Arm im Bogen zur Seite bis auf Schulterhöhe, Handfläche nach unten; kurz halten.',
     'D71': 'Langsam zurück vor die Knie senken.'},
    'Rumpf aufrecht, linker Arm, Beine.', 'Seitneigung.'),
   seq_of(_CSL_KEYS), {'cam': [-1.3, -3.2, 1.30], 'target': [0.0, -0.2, 0.75], 'lens': 32},
   props=csl_props(),
   soll={'A': {'ellbogenR': (15, 2), 'knieR': (90, 3), 'rumpf': (0, 3)},
         'O': {'ellbogenR': (15, 2), 'griffR': {'xyz': (None, None, 103), 'tol': 3}}})


# ---------- #3255 Schulterzucken am Kabelzug ----------
# Stand hüftbreit mit Blick zum Kabelturm (nach +x gedreht), Fußspitzen 20 cm vor dem Turm, Rolle tief (10 cm). Gerade
# Stange 50 cm im Obergriff (Hände 38 cm auseinander) vor den Oberschenkeln, Arme gestreckt. Der Schultergürtel hebt sich
# senkrecht 10 cm, die Stange steigt mit.
CSH_GX = 0.19
CSH_ROLLE = [0.42, 0.0, 0.10]


def csh_pose(e):
    from ablauf_carry import _grip
    from lib import tilt
    b = srh_stand()
    y = OL['lb_hang_clear'](b, gx=CSH_GX)['BBy']
    p = tilt(OL['lb_hang'](heben(b, [0.0, 0.0, 0.10 * e]), y, CSH_GX), gz=90.0)
    p.update({'dx': p.get('dx', 0.0) - joint(p, 'footR')[0], 'dy': p.get('dy', 0.0) - (joint(p, 'footL')[1] + joint(p, 'footR')[1]) / 2})
    a, c = _grip(p, 'L'), _grip(p, 'R')
    p.update({'BB' + k: round((a[i] + c[i]) / 2, 4) for i, k in enumerate('xyz')})
    return p


def csh_props():
    p = csh_pose(0.0)

    def rel(a, x=0.0, z=0.0):
        return {'at': 'p:BB', 'off': [x, a, z]}
    return (G.mit_seil(G.kabelturm(CSH_ROLLE, 'links', rel(0.0, 0.02, -0.05), last=8),
                       round(math.dist(CSH_ROLLE, [p['BBx'] + 0.02, 0.0, p['BBz'] - 0.05]), 4)) +
            [G.rohr(rel(-0.25), rel(0.25), 0.014, G.METALL, 0.9), G.rohr(rel(-0.02), rel(0.02), 0.022, '#2A2E37'),
             G.rohr(rel(0.0), rel(0.0, 0.02, -0.05), 0.008, '#2A2E37')])


# Arme gestreckt, Blick nach +x: Handflächen zum Körper (Obergriff)
griffseite.FLAECHE['cable-shrugs'] = lambda h, sg, t: [h[2], 0.0, -h[0]]
_CSH, _CSH_KEYS = _updown(csh_pose, 19, 19, 34)
mv('ex-cable-shrugs', _CSH,
   ('Stand hüftbreit mit Blick zum Kabelturm, Fußspitzen 20 cm davor, Rolle tief; Knie locker, Rumpf aufrecht; gerade '
    'Stange im Obergriff vor den Oberschenkeln, Arme gestreckt, Schultern tief.',
    {'O': 'Hochziehen: Schultern steigen senkrecht zu den Ohren um 10 cm, Arme bleiben gestreckt; halten.',
     'D65': 'Senken, bis die Schultern tief hängen.'},
    'Arme gestreckt, Rumpf aufrecht.', 'Kreisen.'),
   seq_of(_CSH_KEYS), {'cam': [-1.3, -3.1, 1.60], 'target': [0.25, 0.0, 1.00], 'lens': 32},
   props=csh_props(),
   soll={'A': {'ellbogenR': (0, 4), 'ellbogenL': (0, 4), 'rumpf': (0, 3)}, 'O': {'ellbogenR': (0, 4), 'rumpf': (0, 3)}})


# ---------- #3256 Y-Heben am Kabelzug ----------
# Mittig im Doppelkabelzug, Rollen tief (10 cm) und 40 cm vor der Schulterlinie, Seile gekreuzt: linke Hand am rechten Seil,
# rechte am linken (Einhandgriffe). Gestreckte Arme vor der Hüfte gekreuzt (linker vorn, Griffe 90 cm); sie heben auf
# schrägen Bögen vor dem Körper nach oben außen in ein Y (Griffe 180 cm), die Daumen drehen dabei nach oben.
CYR_ROLLE_Y = -0.40
CYR_X, CYR_Y, CYR_AUS = 0.08, {'L': -0.31, 'R': -0.20}, 42.0


def cyr_dirs(p, sd):
    """Armrichtungen unten (gekreuzt) und oben (Griff 180 cm, Y)."""
    sx = 1 if sd == 'L' else -1
    S, L = joint(p, 'upperarm' + sd), CA['_arm_len'](sd)
    x, y = -sx * CYR_X - S[0], CYR_Y[sd] - S[1]
    a = [x, y, -math.sqrt(L * L - x * x - y * y)]
    h = 1.80 - S[2]
    q = math.sqrt(L * L - h * h)
    w = math.radians(CYR_AUS)
    return CX['_norm'](a), CX['_norm']([sx * q * math.cos(w), -q * math.sin(w), h])


def cyr_flaeche(h, sg, t=0.0):
    """Unten zum Körper, über die Körpermitte gedreht, oben nach vorn innen (Daumen oben)."""
    import numpy as np
    e = min(1.0, max(0.0, (h[2] + 0.85) / 1.45))
    w = math.radians(10.0 + 130.0 * e)
    return np.array([sg * math.sin(w), math.cos(w), 0.0])


def cyr_pose(e):
    p = srh_stand()
    for sd, sg in (('L', -1), ('R', 1)):
        a, b = cyr_dirs(p, sd)
        w = math.acos(sum(a[i] * b[i] for i in range(3)))
        d = CX['_norm']([(math.sin((1 - e) * w) * a[i] + math.sin(e * w) * b[i]) / math.sin(w) for i in range(3)])
        p = srh_arm(p, sd, d, cyr_flaeche(d, sg))
    return p


griffseite.FLAECHE['cable-y-raise'] = cyr_flaeche
_CYR, _CYR_KEYS = _updown(cyr_pose, 24, 10, 48)
mv('ex-cable-y-raise', _CYR,
   ('Stand mittig zwischen zwei Kabeltürmen, Füße hüftbreit, Knie locker, Rumpf aufrecht; Rollen tief, 40 cm vor der '
    'Schulterlinie. Linke Hand am rechten Seil, rechte am linken, Einhandgriffe; Arme gestreckt vor der Hüfte gekreuzt, '
    'Handflächen zum Körper.',
    {'O': 'Heben: Arme gestreckt schräg nach oben außen in ein Y, Daumen drehen nach oben; kurz halten.',
     'D74': 'Langsam auf demselben Weg senken, bis die Hände wieder gekreuzt sind.'},
    'Rumpf, Rippen unten.', 'Hohlkreuz.'),
   seq_of(_CYR_KEYS), {'cam': [-0.6, -3.7, 1.40], 'target': [0.0, 0.0, 1.05], 'lens': 32},
   props=kreuz_props(cyr_pose(0.0), (0.12, 0.10), CYR_ROLLE_Y, last=1),
   soll={'A': {'ellbogenR': (0, 4), 'rumpf': (0, 3)},
         'O': {'ellbogenR': (0, 4), 'griffR': {'xyz': (None, None, 180), 'tol': 3}, 'griffL': {'xyz': (None, None, 180), 'tol': 3}}})


# ---------- #3257 Schulterzucken an der Wadenmaschine ----------
# Stehende Wadenmaschine (ablauf_calf_raise.waden_stehend, 40 kg) ohne Trittblock: Stand flach am Boden, Schultern unter
# den Polstern, Hände an den Griffen vorn an den Polstern. Nur der Schultergürtel hebt sich 10 cm und schiebt den Schlitten
# hoch; Fersen und Knie bleiben.
CR = _load('ablauf_calf_raise')
CMS_AUF = 0.060                                             # Polstermitte über den Schultergelenken
CMS_X, CMS_R, CMS_GX = 0.195, 0.045, 0.215                 # Polster außen auf den Schultern, neben dem Helm


def cms_pose(e):
    p = CR['with_pad'](heben(srh_stand(), [0.0, 0.0, 0.10 * e]))
    p['PADz'] = joint(p, 'upperarmR')[2] + CMS_AUF
    for sd, sx in (('L', 1), ('R', -1)):                     # Mitte des schrägen Griffs an den Polstern
        p = CA['arm_exact'](p, sd, [sx * (CMS_X + CMS_GX) / 2, p['PADy'] - 0.18, p['PADz'] - 0.072], [sx * 0.6, 0.2, -1.0])
    return p


def cms_props(p0):
    """Wadenmaschine mit weiter außen sitzenden, schmaleren Polstern: Beim Zucken steigen sie neben dem Helm hoch."""
    neu = {round(0.22 * 0.55, 3): CMS_X, round(0.22 * 0.80, 3): CMS_GX}

    def ende(e):
        if not (isinstance(e, dict) and 'off' in e and round(abs(e['off'][0]), 3) in neu):
            return e
        x = e['off'][0]
        return dict(e, off=[math.copysign(neu[round(abs(x), 3)], x)] + list(e['off'][1:]))
    out = [dict(q, **{'from': ende(q['from']), 'to': ende(q['to'])}) if q['t'] == 'line' else q
           for q in CR['waden_stehend'](p0)]
    return [dict(q, r=CMS_R) if q['t'] == 'line' and q.get('color') == G.POLSTER else q for q in out]


_CMS, _CMS_KEYS = _updown(cms_pose, 19, 19, 34)
mv('ex-calf-machine-shoulder-shrug', _CMS,
   ('Stehende Wadenmaschine, Stand flach auf dem Boden vor dem Gestell (nicht auf dem Block), Füße hüftbreit, Knie '
    'locker; Schultern tief unter den Polstern, Hände an den Griffen.',
    {'O': 'Hochdrücken: Die Schultern heben die Polster senkrecht um 10 cm, Fersen bleiben am Boden; halten.',
     'D65': 'Senken, bis die Schultern tief hängen.'},
    'Fersen, Knie, Rumpf.', 'Wadenheben statt Schulterheben.'),
   seq_of(_CMS_KEYS), {'cam': [-3.4, -0.5, 1.40], 'target': [0.0, 0.1, 1.05], 'lens': 32},
   props=cms_props(cms_pose(0.0)),
   soll={'A': {'rumpf': (0, 3)}, 'O': {'rumpf': (0, 3)}, 'Weg': {'schulterR': ('A', 'O', (None, None, 10))}})


# ---------- #3258 Heben für die hintere Schulter brustgestützt ----------
# Bäuchlings auf der Schrägbank 30° (Lage wie Kurzhantelrudern, ics_body: Schultergelenke 94 cm), zwei 5-kg-Kurzhanteln im
# Neutralgriff. Die gestreckten Arme heben von senkrecht hängend (Griffe 32 cm) im Bogen nach vorn außen in ein Y: 30° nach außen
# und in Rumpflinie. 3,4 s: 1,0 heben, 0,4 halten, 2,0 senken.
CSD_OUT = 30.0


def csd_flaeche(h, sg, t=0.0):
    """Handflächen zueinander, Daumen vorn und oben."""
    return [sg, 0.0, 0.0]


def csd_pose(e):
    import numpy as np
    p = HP['retract'](HP['ics_body'](30.0), 6.0 * e)
    w, a = math.radians(CSD_OUT), math.radians(30.0)
    for sd, sx in (('L', 1), ('R', -1)):
        x, y = math.sin(math.radians(3.0)), math.cos(math.radians(3.0))
        u, o = np.array([sx * x, 0.0, -y]), np.array([sx * math.sin(w), -math.cos(w) * math.cos(a), math.cos(w) * math.sin(a)])
        b = math.acos(float(u @ o))
        d = (math.sin((1 - e) * b) * u + math.sin(e * b) * o) / math.sin(b)
        f = np.array(csd_flaeche(d, -sx))
        p = srh_arm(p, sd, d, f - (f @ d) * d)
    return p


griffseite.FLAECHE['chest-supported-rear-delt-raise'] = csd_flaeche
_CSD, _CSD_KEYS = _updown(csd_pose, 24, 10, 48)
mv('ex-chest-supported-rear-delt-raise', _CSD,
   ('Bäuchlings auf der Schrägbank 30°, Brust auf der Lehne, Füße breit am Boden hinter der Bank, Knie 20°; zwei leichte '
    'Kurzhanteln im Neutralgriff, Arme hängen gestreckt, Daumen vorn.',
    {'O': 'Heben: Arme gestreckt nach vorn oben und 30° nach außen bis in Rumpflinie (Y), Daumen oben; kurz halten.',
     'D72': 'Langsam senken, bis die Arme wieder senkrecht hängen.'},
    'Brust auf der Lehne, Kopf, Ellbogen gestreckt.', 'Kopf hebt.'),
   seq_of(_CSD_KEYS), {'cam': [-3.5, -0.35, 1.00], 'target': [0.0, -0.25, 0.70], 'lens': 32},
   props=HP['ics_props'](30)[:-1] + srh_db('L', 0.27, 0.07, 0.05) + srh_db('R', 0.27, 0.07, 0.05),
   soll={'A': {'ellbogenR': (0, 3), 'rumpf': (60, 4)}, 'O': {'ellbogenR': (0, 3), 'rumpf': (60, 4)}})


# ---------- #3259 Y-Heben quer am Kabelzug ----------
# Linke Seite 40 cm neben dem Kabelturm, Rolle tief (17 cm) und 28 cm vor der Schulterlinie, Einhandgriff in der fernen
# rechten Hand. Der gestreckte Arm führt den Griff wie beim Schwertziehen von vor der linken Hüfte schräg vor dem Körper
# nach rechts oben außen (180 cm); unten zeigt die Handfläche zum Körper, oben nach vorn innen (Daumen oben).
XYR_ROLLE = [0.60, -0.28, 0.17]
XYR_X, XYR_Y, XYR_AUS = 0.08, -0.25, 35.0


def xyr_dirs(p):
    S, L = joint(p, 'upperarmR'), CA['_arm_len']('R')
    x, y = XYR_X - S[0], XYR_Y - S[1]
    h = 1.80 - S[2]
    q, w = math.sqrt(L * L - h * h), math.radians(XYR_AUS)
    return CX['_norm']([x, y, -math.sqrt(L * L - x * x - y * y)]), CX['_norm']([-q * math.cos(w), -q * math.sin(w), h])


def xyr_pose(e):
    p = srh_stand()
    a, b = xyr_dirs(p)
    w = math.acos(sum(a[i] * b[i] for i in range(3)))
    d = CX['_norm']([(math.sin((1 - e) * w) * a[i] + math.sin(e * w) * b[i]) / math.sin(w) for i in range(3)])
    p = srh_arm(p, 'L', [math.sin(math.radians(8.0)), 0.0, -math.cos(math.radians(8.0))], [-1.0, 0.0, 0.0])
    return srh_arm(p, 'R', d, cyr_flaeche(d, 1))


def xyr_props():
    from ablauf_carry import _grip
    return G.mit_seil(G.kabelturm(XYR_ROLLE, 'links', 'handR', last=1),
                      round(math.dist(XYR_ROLLE, _grip(xyr_pose(0.0), 'R')), 4)) + [CX['d_griff']('R')]


griffseite.FLAECHE['cross-body-cable-y-raise'] = lambda h, sg, t: cyr_flaeche(h, sg) if sg > 0 else [1.0, 0.0, 0.0]
_XYR, _XYR_KEYS = _updown(xyr_pose, 24, 10, 48)
mv('ex-cross-body-cable-y-raise', _XYR,
   ('Stand hüftbreit, linke Seite 40 cm neben dem Kabelturm, Rolle tief; Knie locker, Rumpf aufrecht; Einhandgriff in der '
    'rechten Hand vor der linken Hüfte, Arm gestreckt, Handfläche zum Körper; linker Arm hängt.',
    {'O': 'Heben: rechter Arm gestreckt wie beim Schwertziehen diagonal vor dem Körper nach rechts oben außen (Griff 180 cm), '
          'Daumen oben; kurz halten.',
     'D72': 'Langsam auf demselben Weg zurück vor die linke Hüfte.'},
    'Rumpf dreht nicht, linker Arm.', 'Rumpf dreht.'),
   seq_of(_XYR_KEYS), {'cam': [-0.10, -4.0, 1.40], 'target': [0.12, 0.0, 1.05], 'lens': 32},
   props=xyr_props(),
   soll={'A': {'ellbogenR': (0, 4), 'rumpf': (0, 3), 'griffR': {'xyz': (8, 25, None), 'tol': 2}},
         'O': {'ellbogenR': (0, 4), 'rumpf': (0, 3), 'griffR': {'xyz': (None, None, 180), 'tol': 2}}})


# ---------- #3260 Crucifix-Halten ----------
# Stand hüftbreit, zwei 5-kg-Scheiben (Ø 23 cm, 2 cm) am Rand gekniffen: Finger außen, Daumen innen, Fingerspitzen 6 cm über
# dem Rand. Gestreckte Arme in 1,0 s im Viertelkreis zur Seite auf Schulterhöhe, 3,4 s ruhig halten (im Bild 5 s statt
# 30 s), in 0,6 s senken. Die Scheiben gehen starr mit den Händen: unten senkrecht, oben flach mit der Handfläche nach unten.
CFX_HANG, CFX_TOP, CFX_R = 10.0, 88.0, 0.115


def cfx_pose(p, e):
    a = math.radians(CFX_HANG + (CFX_TOP - CFX_HANG) * e)
    for sd, sx in (('L', 1), ('R', -1)):
        d = [sx * math.sin(a), 0.0, -math.cos(a)]
        p = srh_arm(p, sd, d, srh_seitlich(d, -sx))
    return p


def cfx_scheibe(sd):
    import numpy as np
    from lib import _skeleton
    h0, u, q = griffseite._griffachse(sd)
    t = np.array(_skeleton()['hand' + sd]['tail'])
    u = (t - h0) / np.linalg.norm(t - h0)
    n = np.cross(q, u)
    n = n / np.linalg.norm(n) * (-1.0 if n[1] > 0 else 1.0)          # Handfläche (Ruhelage: vorn)
    c = t + (CFX_R - 0.06) * u + 0.024 * n

    def at(x, r=0.0):
        return on('hand' + sd, [float(v) for v in c + x * n + r * u])
    return [dict(G.rohr(at(-0.010), at(0.010), CFX_R, '#24272F'), metal=0.4),
            dict(G.rohr(at(-0.0115), at(0.0115), 0.045, '#3A3F4A'), metal=0.4),
            dict(G.rohr(at(-0.012), at(0.012), 0.025, '#0E0F12'))]


def cfx_keys():
    b = srh_stand()
    keys = [(f, 'A' if f == 0 else 'U%d' % f, cfx_pose(b, 0.5 - 0.5 * math.cos(math.pi * f / 24))) for f in range(0, 24, 4)]
    keys += [(24, 'O', cfx_pose(b, 1.0)), (105, 'H', cfx_pose(b, 1.0))]
    keys += [(105 + f, 'D%d' % f, cfx_pose(b, 0.5 + 0.5 * math.cos(math.pi * f / 15))) for f in (3, 6, 9, 12)]
    return timed(keys, 120)


_CFX, _CFX_KEYS = cfx_keys()
griffseite.FLAECHE['crucifix'] = srh_seitlich
mv('ex-crucifix', _CFX,
   ('Stand, Füße hüftbreit, Knie locker, Rumpf aufrecht, Schultern unten; Arme hängen gestreckt, je eine 5-kg-Scheibe '
    'senkrecht neben dem Oberschenkel, oben am Rand gekniffen.',
    {'O': 'Arme gestreckt seitlich auf Schulterhöhe (T), Handflächen nach unten, Scheiben flach vor den Fingerspitzen.',
     'H': 'Position so lange wie möglich halten, Schultern unten, weiteratmen; dann kontrolliert senken.'},
    'Arme waagrecht, Rumpf aufrecht.', 'Hohlkreuz.'),
   seq_of(_CFX_KEYS), {'cam': [-1.35, -3.70, 2.10], 'target': [0.0, 0.0, 1.00], 'lens': 32},
   props=cfx_scheibe('L') + cfx_scheibe('R'),
   soll={'O': {'griffR': {'xyz': (-78, None, 141), 'tol': 3}, 'griffL': {'xyz': (78, None, 141), 'tol': 3},
               'ellbogenR': (0, 3), 'rumpf': (0, 3)}, 'A': {'ellbogenR': (0, 3)}})


# ---------- #3261 Cuban Press ----------
# Stand hüftbreit, zwei 5-kg-Kurzhanteln im Obergriff, Hantelachsen immer quer. Rudern: Ellbogen seitlich auf Schulterhöhe, die
# Unterarme hängen senkrecht (Hanteln 113 cm). Drehen: Oberarme bleiben, die Unterarme klappen über vorn nach oben, bis
# sie senkrecht stehen (177 cm). Drücken bis über den Kopf (205 cm). Zurück auf demselben Weg in 3,0 s, zusammen 6,0 s.
CUP_X, CUP_Y, CUP_VOR = 0.20, -0.20, 10.0
CUP_OBEN = (0.20, 0.0, 2.08)


def cup_flaeche(h, sg, t=0.0):
    """Unten zum Körper, vorn zum Boden, oben nach vorn."""
    return [0.0, -h[2], h[1]]


def cup_pose(rudern, drehen=0.0, druecken=0.0):
    p = srh_stand()
    v = math.radians(CUP_VOR)
    for sd, sx in (('L', 1), ('R', -1)):
        S, L = joint(p, 'upperarm' + sd), CA['_arm_len'](sd)
        x, y = sx * CUP_X - S[0], CUP_Y - S[1]
        a = CX['_norm']([x, y, -math.sqrt(L * L - x * x - y * y)])
        o = [sx * math.cos(v), -math.sin(v), 0.0]
        w = math.acos(sum(a[i] * o[i] for i in range(3)))
        if druecken:
            l1, l2 = CX['_blen']('upperarm' + sd), CX['_blen']('forearm' + sd) + 0.45 * CX['_blen']('hand' + sd)
            t0 = [S[0] + l1 * o[0], S[1] + l1 * o[1], S[2] + l2]
            t1 = [sx * CUP_OBEN[0], S[1] + CUP_OBEN[1], CUP_OBEN[2]]
            r = min(1.0, (L - 1e-4) / math.dist(S, t1))
            t1 = [S[i] + (t1[i] - S[i]) * r for i in range(3)]
            z = [t0[i] + (t1[i] - t0[i]) * druecken for i in range(3)]
            p = CA['arm_exact'](p, sd, z, [sx, -math.tan(v), -1.0])
        else:
            u = [(math.sin((1 - rudern) * w) * a[i] + math.sin(rudern * w) * o[i]) / math.sin(w) for i in range(3)]
            b = math.pi * drehen
            f = CX['_norm']([a[i] * (1 - rudern) + [0.0, 0.0, -1.0][i] * rudern for i in range(3)])
            if drehen:
                f = [0.0, -math.sin(b), -math.cos(b)]
            p = dict(p, **{'upperarm' + sd: dir_to('upperarm' + sd, u), 'forearm' + sd: dir_to('forearm' + sd, f),
                           'hand' + sd: dir_to('hand' + sd, f)})
        p = srh_hand(p, sd, cup_flaeche)
    return p


def cup_keys():
    def k(f, n=24):
        return 0.5 - 0.5 * math.cos(math.pi * f / n)
    weg = [lambda e: cup_pose(e), lambda e: cup_pose(1.0, e), lambda e: cup_pose(1.0, 1.0, e)]
    ecken, keys = ('A', 'O', 'V', 'T', 'V2', 'O2'), []
    for i, (teil, hin) in enumerate(((0, 1), (1, 1), (2, 1), (2, 0), (1, 0), (0, 0))):
        keys.append((24 * i, ecken[i], weg[teil](0.0 if hin else 1.0)))
        keys += [(24 * i + f, 'K%d' % (24 * i + f), weg[teil](k(f) if hin else 1.0 - k(f))) for f in range(3, 24, 3)]
    return timed(keys, 144)


_CUP, _CUP_KEYS = cup_keys()
griffseite.FLAECHE['cuban-press'] = cup_flaeche
mv('ex-cuban-press', _CUP,
   ('Stand, Füße hüftbreit, Knie locker, Rumpf aufrecht, Schultern unten; zwei 5-kg-Kurzhanteln im Obergriff vor den '
    'Oberschenkeln, Arme gestreckt.',
    {'O': 'Rudern: Ellbogen seitlich auf Schulterhöhe, Unterarme hängen senkrecht darunter (Hanteln 113 cm).',
     'V': 'Drehen: Oberarme bleiben waagrecht, die Unterarme klappen über vorn nach oben, bis sie senkrecht stehen (177 cm).',
     'T': 'Drücken: Arme strecken, Hanteln über dem Kopf (205 cm).',
     'V2': 'Senken, bis die Oberarme wieder waagrecht sind.',
     'O2': 'Unterarme zurückdrehen, danach die Arme vor die Oberschenkel senken.'},
    'Rumpf, Ellbogen beim Drehen auf Schulterhöhe.', 'Ellbogen sinken beim Drehen.'),
   seq_of(_CUP_KEYS), {'cam': [-1.95, -3.38, 1.40], 'target': [0.0, 0.0, 1.08], 'lens': 32},
   props=srh_db('L', 0.27, 0.07, 0.05) + srh_db('R', 0.27, 0.07, 0.05),
   soll={'A': {'ellbogenR': (0, 3), 'rumpf': (0, 3)},
         'O': {'ellbogenR': (90, 3), 'griffR': {'xyz': (None, None, 113), 'tol': 3}},
         'V': {'ellbogenR': (90, 3), 'griffR': {'xyz': (None, None, 177), 'tol': 3}},
         'T': {'ellbogenR': (0, 6), 'griffR': {'xyz': (None, None, 205), 'tol': 3}}})


# ---------- #3262 Kurzhantel-Schulterzucken ----------
# Stand hüftbreit, zwei 25-kg-Kurzhanteln neben den Oberschenkeln, Neutralgriff, Arme gestreckt. Der Schultergürtel hebt sich
# senkrecht 10 cm, die Hanteln steigen auf einer senkrechten Linie mit. 3,0 s: 0,8 hoch, 0,8 halten, 1,4 senken.
DSH_X = 0.255


def dsh_pose(e):
    p = heben(srh_stand(), [0.0, 0.0, 0.10 * e])
    for sd, sx in (('L', 1), ('R', -1)):
        s = (sx * DSH_X - joint(p, 'upperarm' + sd)[0]) / CA['_arm_len'](sd)
        d = [s, 0.0, -math.sqrt(1.0 - s * s)]
        p = srh_arm(p, sd, d, srh_seitlich(d, -sx))
    return p


griffseite.FLAECHE['db-shrug'] = srh_seitlich
_DSH, _DSH_KEYS = _updown(dsh_pose, 19, 19, 34)
mv('ex-db-shrug', _DSH,
   ('Stand, Füße hüftbreit, Knie locker, Rumpf aufrecht, Schultern tief; je eine 25-kg-Kurzhantel neben dem Oberschenkel, '
    'Handflächen innen, Arme gestreckt.',
    {'O': 'Hochziehen: Schultern steigen senkrecht zu den Ohren um 10 cm, Arme bleiben gestreckt; halten.',
     'D65': 'Senken, bis die Schultern tief hängen.'},
    'Arme gestreckt, Rumpf aufrecht.', 'Kreisen.'),
   seq_of(_DSH_KEYS), {'cam': [0.0, -3.7, 1.40], 'target': [0.0, 0.0, 0.98], 'lens': 32},
   props=srh_db('L', 0.35, 0.105, 0.07) + srh_db('R', 0.35, 0.105, 0.07),
   soll={'A': {'ellbogenR': (0, 3), 'rumpf': (0, 3)}, 'O': {'ellbogenR': (0, 3), 'rumpf': (0, 3)},
         'Weg': {'schulterR': ('A', 'O', (None, None, 10))}})


# ---------- #3263 Vorgebeugter Face Pull mit Kurzhanteln ----------
# Zwei 5-kg-Kurzhanteln im Obergriff. Stand hüftbreit, Knie 20°, Rumpf 70° vor (Schultergelenke 104 cm): Arme hängen,
# Hanteln quer (43 cm). Die Oberarme gehen seitlich bis auf Schulterhöhe, die Unterarme klappen dabei nach vorn oben:
# Hanteln neben den Schläfen. 3,2 s: 1,0 hoch, 0,3 halten, 1,9 senken.
DBF_X = 0.34                                   # Griffe so weit neben der Mitte: der Hantelkopf bleibt neben dem Helm


def dbf_body():
    return OL['lb_body'](20.0, 67.5, 0.25, x=0.125, out=5.0, head=50.0)


def dbf_dirs(p, sd):
    """Richtungen von Ober- und Unterarm, wenn die Hantel neben der Schläfe steht."""
    sx = 1 if sd == 'L' else -1
    a, b = fk(p, ROOT0)['head']
    q = CA['arm_exact'](p, sd, [sx * DBF_X, (a[1] + b[1]) / 2, (a[2] + b[2]) / 2], [sx, 0.15, 0.25])
    f = fk(q, ROOT0)
    out = []
    for n in ('upperarm', 'forearm'):
        a, b = f[n + sd]
        n = math.dist(a, b)
        out.append([(b[i] - a[i]) / n for i in range(3)])
    return out


def dreh_weg(a, b, t):
    """Einheitsvektor auf dem kürzesten Bogen von a nach b."""
    w = math.acos(max(-1.0, min(1.0, sum(x * y for x, y in zip(a, b)))))
    return [(math.sin((1 - t) * w) * x + math.sin(t * w) * y) / math.sin(w) for x, y in zip(a, b)]


def dbf_pose(e):
    e = round(e, 4)
    p = HP['retract'](dbf_body(), 6.0 * e)
    for sd, sx in (('L', 1), ('R', -1)):
        u1, f1 = dbf_dirs(HP['retract'](dbf_body(), 6.0), sd)
        a = math.radians(3.0)
        down = [sx * math.sin(a), 0.0, -math.cos(a)]
        u = dreh_weg(down, u1, e)
        # Der Unterarm hängt zuerst und klappt über vorn nach oben, je höher der Ellbogen steht
        v = [0.0, -1.0, 0.0]
        f = dreh_weg(down, v, 2 * e ** 1.4) if e ** 1.4 <= 0.5 else dreh_weg(v, f1, 2 * e ** 1.4 - 1)
        p = dict(p, **{'upperarm' + sd: dir_to('upperarm' + sd, u), 'forearm' + sd: dir_to('forearm' + sd, f),
                       'hand' + sd: dir_to('hand' + sd, f)})
        g = CA['_grip'](p, sd)
        p = dict(p, **{'DB%s%s' % (sd, c): round(x, 4) for c, x in zip('xyz', g)})
    return p


_DBF, _DBF_KEYS = _updown(dbf_pose, 24, 7, 46)
mv('ex-dumbbell-bent-over-face-pull', _DBF,
   ('Zwei Kurzhanteln 5 kg im Obergriff; Stand hüftbreit, Knie 20°, Oberkörper 70° vor, Rücken gerade; Arme hängen '
    'gestreckt senkrecht (Hanteln 43 cm).',
    {'O': 'Ziehen: Ellbogen seitlich bis auf Schulterhöhe, Unterarme klappen nach vorn oben, Hanteln neben den '
          'Schläfen; kurz halten.',
     'D68': 'Senken, bis die Arme wieder gestreckt hängen.'},
    'Rumpf.',
    'Aufrichten.'),
   seq_of(_DBF_KEYS),
   {'cam': [-2.2, -2.3, 1.00], 'target': [0.0, -0.02, 0.72], 'lens': 32},
   props=srh_db_quer('DBL', 0.27, 0.07, 0.048) + srh_db_quer('DBR', 0.27, 0.07, 0.048),
   soll={'A': {'knieR': (20, 2), 'rumpf': (70, 3), 'ellbogenR': (0, 4), 'griffR': {'xyz': (None, None, 43), 'tol': 2}},
         'O': {'rumpf': (70, 3), 'griffR': (-34, 39, 122)}})


# ---------- #3264 Schulterheben mit Kurzhanteln auf der Schrägbank ----------
# Lage und Weg wie #3238 (Lehne 30°, nur der Schultergürtel schiebt die Schultergelenke senkrecht hoch), zwei 15-kg-Kurzhanteln
# quer im Obergriff, Griffe 44 cm auseinander, damit sich die Köpfe nicht berühren; Arme gestreckt über den Schultergelenken.
DIS_GX = 0.22


def dis_hand(p, sd):
    S, sx = joint(p, 'upperarm' + sd), 1 if sd == 'L' else -1
    return [sx * DIS_GX, S[1], S[2] + math.sqrt((CA['_arm_len'](sd) - 1e-4) ** 2 - (DIS_GX - abs(S[0])) ** 2)]


def dis_pose(t):
    p0 = HPR['ibp2_body']()
    ziel, lo, hi = dis_hand(p0, 'R')[2] + BIS_UP * t, 0.0, 0.10
    for _ in range(30):
        m = (lo + hi) / 2
        lo, hi = (m, hi) if dis_hand(bis_shoulders(p0, m), 'R')[2] < ziel else (lo, m)
    p = bis_shoulders(p0, (lo + hi) / 2)
    for sd, sx in (('L', 1), ('R', -1)):
        g = dis_hand(p, sd)
        p = CA['arm_exact'](p, sd, g, [sx, -1.0, -0.3])
        p = dict(p, **{'DB%s%s' % (sd, c): round(x, 4) for c, x in zip('xyz', g)})
    return p


griffseite.FEST['dumbbell-incline-shoulder-raise'] = 180
_DIS, _DIS_KEYS = _updown(dis_pose, 19, 10, 33)
mv('ex-dumbbell-incline-shoulder-raise', _DIS,
   ('Rückenlage auf der Schrägbank 30°, Füße flach neben der Bank; zwei Kurzhanteln (15 kg) quer im Obergriff, Arme '
    'gestreckt senkrecht über den Schultergelenken.',
    {'O': 'Schulterblätter von der Lehne gelöst, Hanteln 7 cm höher, Ellbogen gestreckt; kurz halten.'},
    'Ellbogen gestreckt, Rumpf auf der Lehne.',
    'Ellbogen beugen.'),
   seq_of(_DIS_KEYS), {'cam': [-2.7, -1.6, 1.30], 'target': [0.0, 0.1, 0.9], 'lens': 40},
   props=G.hantelbank(30, 15, HPR['IBP2_PIVOT']) + srh_db_quer('DBL', 0.34, 0.095, 0.06) + srh_db_quer('DBR', 0.34, 0.095, 0.06),
   soll={'A': {'ellbogenR': (0, 3), 'griffR': (-22, -43, 140)}, 'O': {'ellbogenR': (0, 3), 'griffR': (-22, -43, 147)}})


# ---------- #3265 Einarmiges Seitheben liegend für die hintere Schulter ----------
# Bauchlage auf der auf 60 cm erhöhten Flachbank (bei 44 cm läge die Hantel am Boden auf), Kopf ragt über das Polsterende,
# linke Hand am vorderen Bankbein. Rechter Arm mit 15° gebeugtem Ellbogen: Viertelkreis seitlich um die Schulter.
LYB_TOP = 0.60
LYB_BACK = 0.04                                # Schultergelenke so weit hinter dem Polsterende: der Helm bleibt davor


def lyb_body(top=LYB_TOP):
    """Bauchlage längs auf der Flachbank (Oberkante top), linke Hand am vorderen Bankbein."""
    p = HP['lcr_body']()
    p = dict(p, dy=p['dy'] + LYB_BACK + 0.08, dz=p['dz'] + top - HP['LCR_TOP'])
    from lib import _two_bone
    S, W = joint(p, 'upperarmL'), [0.055, HP['LCR_BENCH_Y'] - 0.435, top - 0.22]
    E, W = _two_bone(S, W, CX['_blen']('upperarmL'), CX['_blen']('forearmL'), [0.5, 1.0, 0.0])
    p = dict(p, upperarmL=dir_to('upperarmL', [E[i] - S[i] for i in range(3)]),
             forearmL=dir_to('forearmL', [W[i] - E[i] for i in range(3)]), handL=dir_to('handL', [-0.08, -1.0, -0.15]))
    return dict(srh_hand(p, 'L', lyb_flaeche), faustL=0.45)


def lyb_flaeche(h, sg, t=0.0):
    """Links: Handfläche außen am Bankbein (zur Mitte), Finger vorn herum; rechts wie beim Seitheben."""
    return srh_seitlich(h, sg) if sg > 0 else [-1.0, 0.0, 0.0]


def lor_pose(e):
    e = round(e, 4)
    p = lyb_body()
    if e:
        p = dict(p, clavR=HP['retract'](p, 8.0 * e)['clavR'])
    return srh_beuge(p, 'R', 5.0 + 83.0 * e)


griffseite.FLAECHE['dumbbell-lying-one-arm-rear-lateral-raise'] = lyb_flaeche
_LOR, _LOR_KEYS = _updown(lor_pose, 24, 10, 48)
mv('ex-dumbbell-lying-one-arm-rear-lateral-raise', _LOR,
   ('Bauchlage auf der erhöhten Flachbank (60 cm), Kopf ragt über das Polsterende, linke Hand am vorderen Bankbein; '
    'rechter Arm hängt mit leicht gebeugtem Ellbogen, Kurzhantel 5 cm über dem Boden, Handfläche zur Bank.',
    {'O': 'Heben: rechter Arm seitlich im Viertelkreis bis auf Schulterhöhe (67 cm), Handfläche nach unten; kurz halten.',
     'D72': 'Langsam senken, bis der Arm wieder hängt.'},
    'Rumpf, linke Hand, Ellbogenwinkel.',
    'Rumpf dreht.'),
   seq_of(_LOR_KEYS),
   {'cam': [-0.9, -3.2, 0.90], 'target': [-0.10, -0.20, 0.45], 'lens': 32},
   props=G.flachbank(0.0, HP['LCR_BENCH_Y'], oben=LYB_TOP) + srh_db('R'),
   soll={'A': {'ellbogenR': (15, 2), 'griffR': {'xyz': (None, None, 11), 'tol': 1.5}},
         'O': {'ellbogenR': (15, 2), 'griffR': {'xyz': (None, None, 67), 'tol': 2}}})


# ---------- #3266 Außenrotation in Bauchlage mit Kurzhantel ----------
# Bauchlage auf der Flachbank (44 cm), linke Hand am vorderen Bankbein. Rechter Oberarm steht frei waagrecht neben der Bank
# (90° abgespreizt), Ellbogen 90°: Der Unterarm hängt (Griff 23 cm) und klappt um die Oberarmachse nach vorn oben, bis er
# waagrecht steht (55 cm).
def dlp_flaeche(h, sg, t=0.0):
    return rer_flaeche(h, sg) if sg > 0 else lyb_flaeche(h, sg)


def dlp_pose(e):
    e = round(e, 4)
    p = lyb_body(0.44)
    b = math.radians(90.0 * e)
    d = [0.0, -math.sin(b), -math.cos(b)]
    p = dict(p, upperarmR=dir_to('upperarmR', [-1.0, 0.0, 0.0]), forearmR=dir_to('forearmR', d), handR=dir_to('handR', d))
    return srh_hand(p, 'R', dlp_flaeche)


griffseite.FLAECHE['dumbbell-lying-pronation'] = dlp_flaeche
_DLP, _DLP_KEYS = _updown(dlp_pose, 24, 10, 48)
mv('ex-dumbbell-lying-pronation', _DLP,
   ('Bauchlage auf der Flachbank, Kopf ragt über das Polsterende, linke Hand am vorderen Bankbein; rechter Oberarm frei '
    'waagrecht zur Seite, Ellbogen 90°, Unterarm hängt senkrecht, Kurzhantel 2 kg quer im Obergriff (23 cm).',
    {'O': 'Heben: Oberarm dreht nach außen, Unterarm schwenkt nach vorn oben, bis er waagrecht steht (55 cm); kurz halten.',
     'D72': 'Langsam zurückdrehen, bis der Unterarm wieder hängt.'},
    'Oberarm waagrecht, Ellbogen an seinem Platz, Rumpf.',
    'Ellbogen sinkt oder rutscht.'),
   seq_of(_DLP_KEYS),
   {'cam': [-2.6, -1.9, 0.90], 'target': [0.0, -0.10, 0.38], 'lens': 32},
   props=G.flachbank(0.0, HP['LCR_BENCH_Y']) + srh_db('R', 0.20, 0.05, 0.036),
   soll={'A': {'ellbogenR': (90, 2), 'griffR': {'xyz': (None, None, 23), 'tol': 2}},
         'O': {'ellbogenR': (90, 2), 'griffR': {'xyz': (None, None, 55), 'tol': 2}}})


# ---------- #3267 Seitheben liegend für die hintere Schulter ----------
# Bauchlage auf der Schrägbank 30° (Lage wie #2599: Kinn über der Oberkante, Schultergelenke 93 cm, Füße beidseits der Bank).
# Beide Arme mit 15° gebeugten Ellbogen: Viertelkreis seitlich um die Schultern, Griffe 33 → 93 cm.
_DLR, _DLR_KEYS = _updown(lambda e: srh_vorgebeugt(HP['ics_body'](30), 5.0, 88.0, e), 24, 10, 48)
griffseite.FLAECHE['dumbbell-lying-rear-lateral-raise'] = srh_seitlich
mv('ex-dumbbell-lying-rear-lateral-raise', _DLR,
   ('Bauchlage auf der Schrägbank 30°, Kinn über der Oberkante, Füße beidseits hinter der Bank; zwei 6-kg-Kurzhanteln im '
    'Neutralgriff, Arme hängen mit leicht gebeugten Ellbogen (Griffe 33 cm).',
    {'O': 'Heben: Arme seitlich im Viertelkreis bis auf Schulterhöhe (92 cm), Schulterblätter zusammen, Handflächen '
          'nach unten; kurz halten.',
     'D72': 'Langsam senken, bis die Arme wieder hängen.'},
    'Brust auf der Lehne, Ellbogenwinkel.',
    'Schwung.'),
   seq_of(_DLR_KEYS),
   {'cam': [-1.0, -3.3, 1.00], 'target': [0.0, -0.20, 0.65], 'lens': 32},
   props=[HP['_spiegel'](o) for o in G.hantelbank(30, 0.0, (-HP['ICS_PIVOT_Y'], 0.44))] + srh_db('L') + srh_db('R'),
   soll={'A': {'ellbogenR': (15, 2), 'griffR': {'xyz': (None, None, 33), 'tol': 2}},
         'O': {'ellbogenR': (15, 2), 'griffR': {'xyz': (None, None, 92), 'tol': 2}}})


# ---------- #3268 Außenrotation in Seitlage mit Kurzhantel ----------
# Linke Seitlage auf der Matte, Kopf auf dem gestreckten linken Arm, Hüften und Knie 45°. Rechter Oberarm liegt auf der
# Seite (zusammengerolltes Handtuch darunter), Ellbogen 90°, 3-kg-Kurzhantel im Neutralgriff (Achse längs zum Rumpf). Der
# Oberarm dreht 80° nach außen: Der Unterarm läuft als Bogen um den Ellbogen von vor dem Bauch (Hantel 8 cm hoch) bis
# 35° über die Waagrechte (48 cm).
DLS_OBEN = 80.0


def dls_body():
    from lib import point, tilt
    p = CX['body']((0.0, 0.0, 0.9), 0.0, head=0.0)
    a = math.radians(45.0)
    for sd in 'LR':
        p['thigh' + sd] = dir_to('thigh' + sd, [0.0, -math.sin(a), -math.cos(a)])
        p['shin' + sd] = dir_to('shin' + sd, [0.0, 0.0, -1.0])
        p['foot' + sd] = dir_to('foot' + sd, [0.0, -0.75, -0.66])
    for b in ('upperarmL', 'forearmL', 'handL'):                       # unterer Arm über Kopf, der Kopf liegt darauf
        p[b] = point(b, [-0.06, -math.sin(math.radians(10)), math.cos(math.radians(10))])
    p = dict(tilt(p, gy=90), dx=0.0, dy=0.0, dz=0.0)
    return dict(p, dz=round(0.11 - joint(p, 'thighL')[2], 4))


def dls_ellbogen(p):
    """Ellbogen an der Seite: Oberarm in Richtung der Füße, etwas nach vorn und unten auf die Rippen, damit der Unterarm vor dem Bauch frei bleibt."""
    S, l1 = joint(p, 'upperarmR'), CX['_blen']('upperarmR')
    d = [-0.95, -0.26, -0.165]
    n = math.sqrt(sum(x * x for x in d))
    return [S[i] + l1 * d[i] / n for i in range(3)], [x / n for x in d]


def dls_pose(e):
    e, p = round(e, 4), dls_body()
    E, u = dls_ellbogen(p)
    l2 = CX['_blen']('forearmR') + 0.45 * CX['_blen']('handR')
    vor = [u[0] * u[1], -(1.0 - u[1] ** 2), u[1] * u[2]]      # −y, quer zum Oberarm
    n = math.sqrt(sum(x * x for x in vor))
    vor = [x / n for x in vor]
    hoch = [u[1] * vor[2] - u[2] * vor[1], u[2] * vor[0] - u[0] * vor[2], u[0] * vor[1] - u[1] * vor[0]]
    hoch = hoch if hoch[2] > 0 else [-x for x in hoch]
    w0 = math.asin((0.08 - E[2]) / (l2 * math.hypot(vor[2], hoch[2]))) - math.atan2(vor[2], hoch[2])
    w = w0 + math.radians(DLS_OBEN) * e
    f = [math.cos(w) * vor[i] + math.sin(w) * hoch[i] for i in range(3)]
    p['upperarmR'], p['forearmR'], p['handR'] = dir_to('upperarmR', u), dir_to('forearmR', f), dir_to('handR', f)
    return p


# Daumen zum Kopf (+x): Die Handfläche zeigt unten zum Bauch, oben nach unten vorn; links liegt sie flach nach oben
griffseite.FLAECHE['dumbbell-lying-supination'] = (
    lambda h, sg, t: [0.0, -h[2], h[1]] if sg > 0 else [0.0, 0.0, 1.0])


def dls_tuch():
    """Zusammengerolltes Handtuch zwischen Ellbogen und Rippen."""
    E, _ = dls_ellbogen(dls_body())
    return [dict(G.rohr([round(E[0] + x, 3), round(E[1], 3), round(E[2] - 0.075, 3)],
                        [round(E[0] + x + 0.16, 3), round(E[1], 3), round(E[2] - 0.065, 3)], 0.028, '#D8DCE4'), frei=True)
            for x in (-0.05,)]


_DLS, _DLS_KEYS = _updown(dls_pose, 24, 10, 48)
mv('ex-dumbbell-lying-supination', _DLS,
   ('Linke Seitlage auf der Matte, Kopf auf dem gestreckten linken Arm, Knie 45° gebeugt, Beine übereinander; rechter '
    'Oberarm liegt an der Seite (Handtuch zwischen Ellbogen und Rippen), Ellbogen 90°, Unterarm vor dem Bauch, '
    '3-kg-Kurzhantel 8 cm über der Matte.',
    {'O': 'Heben: Oberarm dreht 80° nach außen, die Hantel läuft im Bogen um den Ellbogen nach vorn oben, bis der '
          'Unterarm 35° über der Waagrechten steht (48 cm); kurz halten.',
     'D72': 'Langsam senken, bis der Unterarm wieder vor dem Bauch ist.'},
    'Ellbogen an der Seite, Rumpf rollt nicht nach hinten.',
    'Rumpf dreht auf; Ellbogen hebt ab.'),
   seq_of(_DLS_KEYS),
   {'cam': [1.0, -2.6, 1.15], 'target': [0.0, -0.10, 0.22], 'lens': 32},
   props=[G.matte((-0.1, -0.12))] + dls_tuch() + srh_db('R', 0.24, 0.055, 0.042),
   soll={'A': {'knieR': (45, 2), 'ellbogenR': (90, 2), 'griffR': {'xyz': (None, None, 8), 'tol': 1}},
         'O': {'ellbogenR': (90, 2), 'griffR': {'xyz': (None, None, 48), 'tol': 2}},
         'Weg': {'ellbogenR': ('A', 'O', (0, 0, 0))}})


# ---------- #3269 Einarmiges aufrechtes Rudern mit Kurzhantel ----------
# Stand hüftbreit, 12-kg-Kurzhantel rechts im Obergriff vor dem Oberschenkel (85 cm, Arm gestreckt), linker Arm hängt. Der
# Ellbogen führt nach außen oben bis Schulterhöhe, die Hantel gleitet senkrecht 3 cm vor dem Körper bis vor die obere
# Brust (125 cm wie beim Hochzug mit der Langhantel): So bleibt das Handgelenk unter dem Ellbogen.
DOU_X, DOU_TOP = 0.17, 1.25
DOU_Y = round(HP['UPR_Y'] - 0.045, 4)


def dou_pose(e):
    e, p = round(e, 4), HP['upr_body']()
    p = srh_arm(p, 'L', adr_dir(1, 'seite', 0.0), [-1.0, 0.0, -0.1])
    S = joint(p, 'upperarmR')
    z0 = S[2] - math.sqrt((CA['_arm_len']('R') - 1e-4) ** 2 - (DOU_Y - S[1]) ** 2 - (DOU_X - abs(S[0])) ** 2)
    t = [-DOU_X, DOU_Y, z0 + (DOU_TOP - z0) * e]
    p = CA['arm_exact'](p, 'R', t, [-1.0, 0.25 + 0.25 * e, 0.3 + 0.9 * e])
    return dict(p, **{'DBR' + c: v for c, v in zip('xyz', t)})


_DOU, _DOU_KEYS = _updown(dou_pose, 24, 7, 46)
mv('ex-dumbbell-one-arm-upright-row', _DOU,
   ('Stand, Füße hüftbreit, Knie locker, Rumpf aufrecht, Schultern unten; rechte Hand hält eine 12-kg-Kurzhantel im '
    'Obergriff vor dem rechten Oberschenkel, Arm gestreckt; linker Arm hängt.',
    {'O': 'Ziehen: Ellbogen führt nach außen oben bis auf Schulterhöhe, die Hantel gleitet dicht am Körper bis vor die '
          'obere Brust (125 cm); Handgelenk unter dem Ellbogen, Schulter unten; kurz halten.',
     'D68': 'Auf demselben Weg senken, bis der Arm gestreckt ist.'},
    'Rumpf.',
    'Seitneigung.'),
   seq_of(_DOU_KEYS), {'cam': [0.0, -3.6, 1.30], 'target': [0.0, 0.0, 1.00], 'lens': 32},
   props=srh_db_quer('DBR', 0.34, 0.10, 0.052),
   soll={'A': {'ellbogenR': (0, 6), 'griffR': {'xyz': (-17, None, 85), 'tol': 2}, 'ellbogenL': (2, 3)},
         'O': {'griffR': {'xyz': (-17, None, 125), 'tol': 1}, 'rumpf': (2, 3)}})


# ---------- #3270 Kurzhantel-Heben ----------
# Seitheben mit zwei 8-kg-Kurzhanteln: Stand hüftbreit, Ellbogen 15°, Arme 15° vor der Körperebene; Viertelkreis bis die
# Griffe 138 cm hoch sind, die Ellbogen auf Schulterhöhe und etwas über den Händen. 3,0 s: 1,0 hoch, 0,2 halten,
# 1,8 senken.
DRA_VOR = 15.0


def srh_schraeg(p, sd, w, vor, ell=15.0):
    """Wie srh_beuge, aber in einer Ebene vor Grad vor der Körperebene."""
    sx, a, b = 1 if sd == 'L' else -1, math.radians(w), math.radians(vor)
    S, aus = joint(p, 'upperarm' + sd), [sx * math.cos(b), -math.sin(b)]
    l1, l2 = CX['_blen']('upperarm' + sd), CX['_blen']('forearm' + sd) + 0.45 * CX['_blen']('hand' + sd)
    r = math.sqrt(l1 * l1 + l2 * l2 + 2 * l1 * l2 * math.cos(math.radians(ell)))
    return CA['arm_exact'](p, sd, [S[0] + r * math.sin(a) * aus[0], S[1] + r * math.sin(a) * aus[1],
                                   S[2] - r * math.cos(a)],
                           [math.cos(a) * aus[0], math.cos(a) * aus[1], math.sin(a)])


def schraeg_flaeche(vor):
    """Handfläche in der Hebeebene: unten zum Körper, auf Schulterhöhe nach unten."""
    import numpy as np
    b = math.radians(vor)
    return lambda h, sg, t=0.0: sg * np.cross(h, [-sg * math.sin(b), math.cos(b), 0.0])


def dra_pose(e):
    p, w = srh_stand(), 8.0 + 75.0 * round(e, 4)
    for sd in 'LR':
        p = srh_hand(srh_schraeg(p, sd, w, DRA_VOR), sd, schraeg_flaeche(DRA_VOR))
    return p


_DRA, _DRA_KEYS = _updown(dra_pose, 24, 5, 43)
griffseite.FLAECHE['dumbbell-raise'] = schraeg_flaeche(DRA_VOR)
mv('ex-dumbbell-raise', _DRA,
   ('Stand, Füße hüftbreit, Knie locker, Rumpf aufrecht, Schultern unten; zwei 8-kg-Kurzhanteln neben den Oberschenkeln, '
    'Ellbogen 15° gebeugt, Handflächen zum Körper.',
    {'O': 'Heben: beide Arme gleichzeitig seitlich, 15° vor der Körperebene, bis auf Schulterhöhe (Hanteln 138 cm), '
          'Ellbogen etwas über den Händen; kurz halten.',
     'D67': 'Kontrolliert senken, bis die Hanteln wieder neben den Oberschenkeln hängen.'},
    'Rumpf.',
    'Schwung.'),
   seq_of(_DRA_KEYS), {'cam': [0.0, -3.7, 1.30], 'target': [0.0, 0.0, 0.98], 'lens': 32},
   props=srh_db('L', 0.30, 0.08, 0.05) + srh_db('R', 0.30, 0.08, 0.05),
   soll={'A': {'griffR': {'xyz': (None, None, 85), 'tol': 2}, 'ellbogenR': (15, 2)},
         'O': {'griffR': {'xyz': (-76, None, 138), 'tol': 2}, 'griffL': {'xyz': (76, None, 138), 'tol': 2},
               'ellbogenR': (15, 2)}})


# ---------- #3271 Kurzhantelrudern für die hintere Schulter ----------
# Haltung wie Langhantelrudern für die hintere Schulter (#3239): Knie 20°, Rumpf 80° vor, Schultergelenke 93 cm. Zwei
# 10-kg-Kurzhanteln im Obergriff. Die Oberarme heben 90° zum Rumpf seitlich bis waagrecht, die Unterarme bleiben
# senkrecht: Die Hanteln steigen von 32 auf 62 cm und wandern dabei unter den Ellbogen nach außen.
def drd_pose(e):
    e = round(e, 4)
    p = HP['retract'](brd_body(), 8.0 * e)
    a = math.radians(1.0 + 89.0 * e)
    for sd, sx in (('L', 1), ('R', -1)):
        S = joint(p, 'upperarm' + sd)
        l1, l2 = CX['_blen']('upperarm' + sd), CX['_blen']('forearm' + sd) + 0.45 * CX['_blen']('hand' + sd)
        t = [S[0] + sx * l1 * math.sin(a), S[1], S[2] - l1 * math.cos(a) - l2]
        p = dict(CA['arm_exact'](p, sd, t, [sx, 0.0, 0.0]), **{'DB%s%s' % (sd, c): v for c, v in zip('xyz', t)})
    return p


_DRD, _DRD_KEYS = _updown(drd_pose, 24, 7, 46)
mv('ex-dumbbell-rear-delt-row', _DRD,
   ('Stand hüftbreit, Knie 20°, Oberkörper 80° vor, Rücken gerade; zwei 10-kg-Kurzhanteln im Obergriff, Arme hängen '
    'gestreckt.',
    {'O': 'Ziehen: Ellbogen 90° seitlich bis auf Schulterhöhe, Oberarme waagrecht, Unterarme senkrecht, Schulterblätter '
          'zusammen; kurz halten.',
     'D68': 'Kontrolliert senken, bis die Arme gestreckt sind.'},
    'Rumpf.',
    'Ellbogen am Körper.'),
   seq_of(_DRD_KEYS), {'cam': [0.0, -3.4, 0.90], 'target': [0.0, -0.1, 0.65], 'lens': 32},
   props=srh_db_quer('DBL', 0.31, 0.08, 0.05) + srh_db_quer('DBR', 0.31, 0.08, 0.05),
   soll={'A': {'knieR': (20, 2), 'rumpf': (80, 3), 'ellbogenR': (0, 4), 'griffR': {'xyz': (None, None, 32), 'tol': 2}},
         'O': {'rumpf': (80, 3), 'ellbogenR': (90, 2), 'ellbogenL': (90, 2), 'griffR': {'xyz': (None, None, 62), 'tol': 2}}})


# ---------- #3272 Scaption mit Kurzhanteln ----------
# Stand hüftbreit, zwei 4-kg-Kurzhanteln. Gestreckte Arme in der Schulterblattebene (30° vor der Seite) bis auf
# Schulterhöhe (141 cm); unten zeigen die Daumen nach vorn, beim Heben drehen sie nach oben.
DSC_VOR = 30.0


def dsc_flaeche(h, sg, t=0.0):
    import numpy as np
    b = math.radians(DSC_VOR)
    a = min(1.0, math.degrees(math.acos(max(-1.0, min(1.0, -h[2])))) / 80.0) * math.pi / 2
    return math.cos(a) * schraeg_flaeche(DSC_VOR)(h, sg) + math.sin(a) * np.array([sg * math.sin(b), -math.cos(b), 0.0])


def dsc_pose(e):
    p, b = srh_stand(), math.radians(DSC_VOR)
    a = math.radians(ADR_HANG + (ADR_TOP - ADR_HANG) * round(e, 4))
    for sd, sx in (('L', 1), ('R', -1)):
        d = [sx * math.sin(a) * math.cos(b), -math.sin(a) * math.sin(b), -math.cos(a)]
        p = srh_arm(p, sd, d, dsc_flaeche(d, -sx))
    return p


_DSC, _DSC_KEYS = _updown(dsc_pose, 24, 10, 48)
griffseite.FLAECHE['dumbbell-scaption'] = dsc_flaeche
mv('ex-dumbbell-scaption', _DSC,
   ('Stand, Füße hüftbreit, Knie locker, Rumpf aufrecht, Schultern unten; zwei 4-kg-Kurzhanteln neben den Oberschenkeln, '
    'Arme gestreckt, Daumen vorn.',
    {'O': 'Heben: Arme gestreckt schräg 30° vor der Körperebene bis auf Schulterhöhe (141 cm), Daumen nach oben; kurz '
          'halten.',
     'D72': 'Langsam senken, bis die Hanteln wieder neben den Oberschenkeln hängen.'},
    'Rumpf.',
    'Schultern zucken.'),
   seq_of(_DSC_KEYS), {'cam': [0.0, -3.7, 1.30], 'target': [0.0, 0.0, 0.98], 'lens': 32},
   props=srh_db('L', 0.26, 0.06, 0.042) + srh_db('R', 0.26, 0.06, 0.042),
   soll={'A': {'griffR': {'xyz': (None, None, 84), 'tol': 2}, 'ellbogenR': (2, 3)},
         'O': {'griffR': {'xyz': (-70, 30, 141), 'tol': 3}, 'griffL': {'xyz': (70, 30, 141), 'tol': 3},
               'ellbogenR': (2, 3)}})


# ---------- #3273 Schulterrotationen mit Kurzhanteln ----------
# Stand hüftbreit, eine 3-kg-Kurzhantel rechts im Neutralgriff. Der Oberarm hängt an den Rippen, Ellbogen 90°: Der Unterarm
# schwenkt waagrecht (115 cm) von geradeaus 45° nach außen, zurück, quer vor den Bauch und zurück, je 1,0 s.
DSR_AUSSEN, DSR_INNEN = 45.0, -56.0


def daumen_oben(h, sg, t=0.0):
    """Neutralgriff bei waagrechtem Unterarm: Daumen oben, Handfläche zur Körpermitte."""
    return [-sg * h[1], sg * h[0], 0.0]


def dsr_keys():
    b = srh_stand()
    keys = []
    for t0, az, n in ((0, DSR_AUSSEN, 'U'), (48, DSR_INNEN, 'I')):
        for f in range(0, 48, 4):
            name = {0: 'A', 48: 'M', 24: 'OU', 72: 'OI'}.get(t0 + f, '%s%d' % (n, f))
            keys.append((t0 + f, name, srh_hand(bpa_arm(
                b, 'R', round(az * (0.5 - 0.5 * math.cos(math.pi * f / 24)), 3)), 'R', daumen_oben)))
    return timed(keys, 96)


_DSR, _DSR_KEYS = dsr_keys()
mv('ex-dumbbell-shoulder-rotations', _DSR,
   ('Stand, Füße hüftbreit, Knie locker, Rumpf aufrecht, Schultern unten; rechter Oberarm an den Rippen, Ellbogen 90°, '
    'Unterarm waagrecht nach vorn, 3-kg-Kurzhantel im Neutralgriff (Daumen oben) auf 115 cm.',
    {'OU': 'Nach außen: Unterarm waagrecht 45° nach außen gedreht, Ellbogen bleibt an den Rippen.',
     'M': 'Zurück, bis der Unterarm wieder nach vorn zeigt.',
     'OI': 'Nach innen: Unterarm quer vor den Bauch gedreht, dann zurück nach vorn.'},
    'Ellbogen an den Rippen, Rumpf.',
    'Ellbogen löst sich.'),
   seq_of(_DSR_KEYS),
   {'cam': [-1.55, -2.75, 1.80], 'target': [-0.08, -0.05, 1.00], 'lens': 40},
   props=srh_db('R', 0.24, 0.06, 0.045),
   soll={'A': {'ellbogenR': (90, 5), 'rumpf': (0, 3), 'griffR': {'xyz': (-19, 30, 115), 'tol': 3}},
         'OU': {'ellbogenR': (90, 5), 'griffR': {'xyz': (-42, 21, 115), 'tol': 3}},
         'OI': {'ellbogenR': (90, 5), 'griffR': {'xyz': (7, 17, 115), 'tol': 3}}})


# ---------- Außenrotation im Stand (#3274 Band, #3275 Kabelzug) ----------
# Linke Seite 50 cm neben der Befestigung auf Unterarmhöhe (115 cm); Griff in der fernen rechten Hand. Ellbogen 90° an den
# Rippen, ein gerolltes Handtuch dazwischen: Der Unterarm schwenkt waagrecht um 80° von quer vor dem Bauch (Hand 5 cm
# links der Mitte) nach außen, bis der Griff 35 cm rechts der Mitte ist. Band und Seil bleiben waagrecht vor dem Bauch.
ARO_ANKER = [0.76, -0.27, 1.15]
ARO_AZ = (-50.0, 30.0)


def aro_pose(e):
    p = bpa_arm(srh_stand(), 'R', round(ARO_AZ[0] + (ARO_AZ[1] - ARO_AZ[0]) * e, 3))
    return srh_hand(p, 'R', daumen_oben)


def aro_tuch():
    """Zusammengerolltes Handtuch zwischen rechtem Ellbogen und Rippen, geht starr mit dem Rumpf."""
    E = joint(aro_pose(0.0), 'forearmR')
    x, y, z = E[0] + 0.062, E[1], E[2] + 0.05
    return [dict(G.rohr([round(x, 3), round(y - 0.09, 3), round(z, 3)], [round(x, 3), round(y + 0.09, 3), round(z, 3)],
                        0.024, '#D8DCE4'), frei=True)]


def aro_pfosten(x, y, hoch=1.90):
    """Stabiler Pfosten (Stahlrohr Ø 8 cm) auf einer Bodenplatte."""
    return [G.rohr([x, y, 0.0], [x, y, hoch], 0.04, G.SCHWARZ),
            G.quader(x - 0.20, x + 0.20, y - 0.20, y + 0.20, 0.0, 0.02, G.SCHWARZ)]


def band_faust(sd, seiten=(1, -1), farbe=BFB_BAND, r=0.009):
    """Bandende in der Faust: (Stück durch die Faust, Punkte, an denen das Band austritt); seiten: +1 kleiner Finger,
    -1 Zeigefinger."""
    from lib import _skeleton
    h0, u, q = griffseite._griffachse(sd)
    q = q if q[0] * (1 if sd == 'R' else -1) > 0 else -q    # vom Zeige- zum kleinen Finger
    g = h0 + 0.45 * (_skeleton()['hand' + sd]['tail'] - h0)

    def at(x):
        return on('hand' + sd, [float(v) for v in g + x * q])
    return G.rohr(at(-0.05), at(0.05), r, farbe), [at(0.05 * s) for s in seiten]


# ---------- #3274 Außenrotation mit Widerstandsband ----------
# Rotes Loop-Band um den Pfosten; es läuft um die Faust, beide Stränge kommen oben und unten aus ihr heraus.
def erb_props():
    x, y, z = ARO_ANKER
    steg, enden = band_faust('R')
    ring = G.rohr([x, y, z - 0.012], [x, y, z + 0.012], 0.044, BFB_BAND)
    return aro_pfosten(x, y) + aro_tuch() + [ring, steg] + [
        dict(G.rohr([x - 0.04, y, z + dz], p, 0.008, BFB_BAND), frei=True) for dz, p in zip((-0.008, 0.008), enden)]


_ERB, _ERB_KEYS = _updown(aro_pose, 24, 10, 43)
mv('ex-external-rotation-with-band', _ERB,
   ('Stand hüftbreit, linke Seite 50 cm neben dem Pfosten, Band auf Unterarmhöhe (115 cm); Bandende in der rechten Hand '
    '(Daumen oben) vor dem Bauch, Ellbogen 90° an den Rippen, gerolltes Handtuch dazwischen, Band gespannt.',
    {'O': 'Nach außen: Oberarm dreht 80° nach außen, der Unterarm schwenkt waagrecht vom Bauch weg nach rechts außen, '
          'Ellbogen bleibt an den Rippen; kurz halten.',
     'D67': 'Langsam zurück, bis die Hand wieder vor dem Bauch ist.'},
    'Ellbogen an den Rippen, Rumpf.',
    'Rumpf dreht.'),
   seq_of(_ERB_KEYS),
   {'cam': [-1.05, -3.0, 1.80], 'target': [0.18, -0.05, 1.00], 'lens': 32},
   props=erb_props(),
   soll={'A': {'ellbogenR': (90, 5), 'rumpf': (0, 3), 'griffR': {'xyz': (3, 19, 115), 'tol': 3}},
         'O': {'ellbogenR': (90, 5), 'rumpf': (0, 3), 'griffR': {'xyz': (-37, 26, 115), 'tol': 3}}})


# ---------- #3275 Außenrotation am Kabelzug ----------
# Wie #3274, mit Einhandgriff am Seil des Kabelturms (Rolle auf 115 cm) statt Band.
def erk_props():
    from ablauf_carry import _grip
    return G.mit_seil(G.kabelturm(ARO_ANKER, 'links', 'handR', last=2),
                      round(math.dist(ARO_ANKER, _grip(aro_pose(0.0), 'R')), 4)) + aro_tuch() + [
        {'t': 'handle', 'hand': 'R', 'len': 0.13}]


_ERK, _ERK_KEYS = _updown(aro_pose, 24, 10, 43)
mv('ex-external-rotation-with-cable', _ERK,
   ('Stand hüftbreit, linke Seite 50 cm neben dem Kabelturm, Rolle auf Unterarmhöhe (115 cm); Einhandgriff in der '
    'rechten Hand (Daumen oben) vor dem Bauch, Ellbogen 90° an den Rippen, gerolltes Handtuch dazwischen.',
    {'O': 'Nach außen: Oberarm dreht 80° nach außen, der Unterarm schwenkt waagrecht vom Bauch weg nach rechts außen, '
          'Ellbogen bleibt an den Rippen; kurz halten.',
     'D67': 'Langsam zurück, bis der Griff wieder vor dem Bauch ist.'},
    'Ellbogen an den Rippen, Rumpf.',
    'Rumpf dreht.'),
   seq_of(_ERK_KEYS),
   {'cam': [-1.05, -3.0, 1.80], 'target': [0.18, -0.05, 1.00], 'lens': 32},
   props=erk_props(),
   soll={'A': {'ellbogenR': (90, 5), 'rumpf': (0, 3), 'griffR': {'xyz': (3, 19, 115), 'tol': 3}},
         'O': {'ellbogenR': (90, 5), 'rumpf': (0, 3), 'griffR': {'xyz': (-37, 26, 115), 'tol': 3}}})


# ---------- #3276 Außenrotation ----------
# Dieselbe Bewegung wie #3268: linke Seitlage auf der Matte, 3-kg-Kurzhantel in der oberen Hand, Oberarm dreht 80° nach
# außen, Hantel 8 → 48 cm.
griffseite.FLAECHE['external-rotation'] = griffseite.FLAECHE['dumbbell-lying-supination']
_ERS, _ERS_KEYS = _updown(dls_pose, 24, 10, 48)
mv('ex-external-rotation', _ERS,
   ('Linke Seitlage auf der Matte, Kopf auf dem gestreckten linken Arm, Knie 45° gebeugt, Beine übereinander; rechter '
    'Oberarm liegt an der Seite (Handtuch zwischen Ellbogen und Rippen), Ellbogen 90°, Unterarm vor dem Bauch, '
    '3-kg-Kurzhantel 8 cm über der Matte.',
    {'O': 'Heben: Oberarm dreht 80° nach außen, die Hantel läuft im Bogen um den Ellbogen nach vorn oben, bis der '
          'Unterarm 35° über der Waagrechten steht (48 cm); kurz halten.',
     'D72': 'Langsam senken, bis der Unterarm wieder vor dem Bauch ist.'},
    'Ellbogen an der Seite, Rumpf rollt nicht nach hinten.',
    'Rumpf dreht auf; Ellbogen hebt ab.'),
   seq_of(_ERS_KEYS),
   {'cam': [1.0, -2.6, 1.15], 'target': [0.0, -0.10, 0.22], 'lens': 32},
   props=[G.matte((-0.1, -0.12))] + dls_tuch() + srh_db('R', 0.24, 0.055, 0.042),
   soll={'A': {'knieR': (45, 2), 'ellbogenR': (90, 2), 'griffR': {'xyz': (None, None, 8), 'tol': 1}},
         'O': {'ellbogenR': (90, 2), 'griffR': {'xyz': (None, None, 48), 'tol': 2}},
         'Weg': {'ellbogenR': ('A', 'O', (0, 0, 0))}})


# ---------- #3277 Face Pulls mit Widerstandsband ----------
# Stand 1 m vor dem Pfosten, gelbgrünes Band auf 170 cm darum gelegt, je ein Ende im Neutralgriff. Aus gestreckten Armen
# wandern die Fäuste auf 170 cm waagrecht zum Gesicht und auseinander; die Ellbogen laufen nach außen hinten bis auf
# Schulterhöhe hinter die Körperebene, die Unterarme drehen dabei nach oben. Fäuste neben den Ohren, 52 cm auseinander.
FPB_ANKER, FPB_FARBE = [0.0, -1.0, 1.70], '#B4D42A'
FPB_A, FPB_B = (0.10, -0.535, 1.70), (0.26, 0.06, 1.70)


def fpb_pose(e):
    e = round(e, 4)
    p = HP['retract'](srh_stand(), 10.0 * e)
    for sd, sx in (('L', 1), ('R', -1)):
        x, y, z = (a + (b - a) * e for a, b in zip(FPB_A, FPB_B))
        p = CA['arm_exact'](p, sd, [sx * x, y, z], [sx * 1.0, 0.35 * e, -0.55])
        p = srh_hand(p, sd, fpb_flaeche)
    return p


def fpb_flaeche(h, sg, t=0.0):
    """Neutralgriff: Handflächen zueinander, oben zum Kopf."""
    return [sg, 0.0, 0.0]


def fpb_props():
    x, y, z = FPB_ANKER
    out = aro_pfosten(x, y, 2.10) + [G.rohr([x, y, z - 0.012], [x, y, z + 0.012], 0.044, FPB_FARBE)]
    for sd, sx in (('L', 1), ('R', -1)):
        steg, (ende,) = band_faust(sd, (1,), FPB_FARBE)
        out += [steg, dict(G.rohr([x + sx * 0.03, y + 0.03, z], ende, 0.009, FPB_FARBE), frei=True)]
    return out


griffseite.FLAECHE['face-pulls-with-yellow-green-band'] = fpb_flaeche
_FPB, _FPB_KEYS = _updown(fpb_pose, 24, 10, 43)
mv('ex-face-pulls-with-yellow-green-band', _FPB,
   ('Stand hüftbreit 1 m vor dem Pfosten, Band auf Gesichtshöhe (170 cm) darum gelegt; je ein Bandende im Neutralgriff, '
    'Arme gestreckt nach vorn oben, Band gespannt.',
    {'O': 'Zum Gesicht ziehen: Ellbogen weit außen auf Schulterhöhe und hinter dem Körper, Unterarme nach oben gedreht, '
          'Fäuste neben den Ohren (52 cm auseinander), Schulterblätter zusammen; kurz halten.',
     'D67': 'Langsam zurück, bis die Arme wieder gestreckt sind.'},
    'Rumpf aufrecht.',
    'Zurücklehnen.'),
   seq_of(_FPB_KEYS),
   {'cam': [-2.3, -2.6, 1.90], 'target': [0.0, -0.30, 1.05], 'lens': 32},
   props=fpb_props(),
   soll={'A': {'ellbogenR': (4, 6), 'rumpf': (0, 3), 'griffR': {'xyz': (-10, 53, 170), 'tol': 2}},
         'O': {'rumpf': (0, 3), 'griffR': {'xyz': (-26, -6, 170), 'tol': 2}}})


# ---------- Face Pull am Kabelzug: #3278 und #3279 ----------
# Blick zum Kabelturm (nach +x), Schrittstellung (links vorn), Rumpf senkrecht. Rolle 170 cm, Trizepsseil im Neutralgriff:
# Der Strang kommt an der Kleinfingerseite in die Faust. Seilenden waagrecht auf 170 cm von gestreckten Armen bis neben
# die Ohren (50 cm auseinander), Ellbogen dabei weit nach außen auf Schulterhöhe, am Ende zeigen die Unterarme nach oben.
FCP_ROLLE = [1.12, 0.0, 1.70]
FCP_Z, FCP_X, FCP_END, FCP_STRANG = 1.70, (0.055, 0.25), -0.025, 0.37     # Griffe: Höhe, halber Abstand, Ende vor den Schultergelenken (Seil läuft vor dem Helm)


def fcp_hand(p, sd):
    """Handfläche zur Mitte, die Hand in Verlängerung des Unterarms."""
    import armdrehung as AD
    import numpy as np
    a, b = fk(p, ROOT0)['forearm' + sd]
    h = AD._norm(np.array(b) - np.array(a))
    n = np.array([1.0 if sd == 'R' else -1.0, 0.0, 0.0])
    return dict(p, **{'hand' + sd: AD._lage('hand' + sd, h, AD._norm(n - (n @ h) * h)), 'faust' + sd: 1.0})


def fcp_seilende(sd):
    """Seilstück in der Faust: Punkt x entlang der Griffachse, x > 0 zum Daumen."""
    from lib import _skeleton
    h0, u, q = griffseite._griffachse(sd)
    g = h0 + 0.45 * (_skeleton()['hand' + sd]['tail'] - h0)
    q = q if q[1] < 0 else -q                              # Daumenseite (Ruhelage: vorn)
    return lambda x: on('hand' + sd, [float(v) for v in g + x * q])


def fcp_pose(e):
    from lib import tilt
    e = round(e, 4)
    p = HP['retract'](CX['stand'](0.0, {'L': (0.11, -0.17), 'R': (-0.11, 0.17)}, 8.0), -4.0 + 14.0 * e)
    y1 = joint(srh_stand(), 'upperarmR')[1] + FCP_END
    for sd, sx in (('L', 1), ('R', -1)):
        S = joint(p, 'upperarm' + sd)
        L = CA['_arm_len'](sd) - 1e-4
        y0 = S[1] - math.sqrt(L * L - (FCP_Z - S[2]) ** 2 - (abs(S[0]) - FCP_X[0]) ** 2)
        x = FCP_X[0] + (FCP_X[1] - FCP_X[0]) * e ** 1.5    # die Enden gehen vor allem im letzten Teil auseinander
        p = fcp_hand(CA['arm_exact'](p, sd, [sx * x, y0 + (y1 - y0) * e, FCP_Z], [sx, 0.35 * e, -0.45]), sd)
    p = tilt(p, gz=90.0)
    r = fk(p, ROOT0)
    a, b = (griffseite._welt(fcp_seilende(sd)(-0.055), p, r) for sd in 'LR')
    m = [(a[i] + b[i]) / 2 for i in range(3)]
    d = math.dist(m, FCP_ROLLE)
    k = math.sqrt(FCP_STRANG ** 2 - (math.dist(a, b) / 2) ** 2)
    return dict(p, **{'RC' + c: round(float(m[i] + k * (FCP_ROLLE[i] - m[i]) / d), 4) for i, c in enumerate('xyz')})


def fcp_props():
    a, seil = fcp_pose(0.0), '#2A2E37'
    out = G.mit_seil(G.kabelturm(FCP_ROLLE, 'links', 'p:RC', last=4), round(math.dist(FCP_ROLLE, [a['RC' + c] for c in 'xyz']), 4))
    for sd in 'LR':
        at = fcp_seilende(sd)
        out += [dict(G.rohr('p:RC', at(-0.055), 0.013, seil), frei=True), G.rohr(at(-0.055), at(0.055), 0.013, seil),
                dict(G.rohr(at(0.05), at(0.075), 0.024, '#15171C'), frei=True)]
    return out + [{'t': 'ball', 'r': 0.025, 'pt': 'RC', 'color': '#8C93A0'}]


def fcp_mv(slug):
    griffseite.FLAECHE[slug[3:]] = lambda h, sg, t: [0.0, sg, 0.0]
    poses, keys = _updown(fcp_pose, 24, 10, 43)
    mv(slug, poses,
       ('Stand 110 cm vor dem Kabelturm, Schrittstellung, Knie locker, Rumpf aufrecht; Rolle auf 170 cm, Seilenden im '
        'Neutralgriff, Arme gestreckt auf Gesichtshöhe.',
        {'O': 'Ziehen: Seil zum Gesicht, Ellbogen weit außen auf Schulterhöhe, Unterarme drehen nach oben, Fäuste neben den '
              'Ohren (50 cm auseinander), Schulterblätter zusammen; kurz halten.',
         'D70': 'Langsam zurück, bis die Arme gestreckt sind.'},
        'Rumpf aufrecht.', 'Zurücklehnen; Ellbogen fallen unter Schulterhöhe.'),
       seq_of(keys), {'cam': [2.7, -2.5, 1.90], 'target': [0.28, 0.0, 1.05], 'lens': 32},
       props=fcp_props(),
       soll={'A': {'ellbogenR': (0, 3), 'rumpf': (0, 3), 'griffR': {'xyz': (None, None, 170), 'tol': 1}},
             'O': {'rumpf': (0, 3), 'griffR': {'xyz': (None, None, 170), 'tol': 1}}})


fcp_mv('ex-facepull-2')


# ---------- #3279 Face Pulls (wie #3278) ----------
fcp_mv('ex-facepull')


# ---------- #3280 Vorwärtsdrehung der Schulter ----------
# Wie #3235, die Ellbogen kreisen andersherum: vorn, unten, hinten, oben, vorn. Ein Kreis 2,0 s.
_FSR, _FSR_KEYS = timed([(4 * i, 'A' if i == 0 else 'K%d' % (4 * i), bsc_pose(-30.0 * i)) for i in range(12)], 48)
mv('ex-forward-shoulder-rotation', _FSR,
   ('Stand, Füße hüftbreit (Fersen 25 cm), Knie locker, Rumpf aufrecht; Fingerspitzen auf den Schultern, Ellbogen vorn.',
    {'K12': 'Die Ellbogen kreisen vorn nach unten.',
     'K24': 'Weiter nach hinten, Schulterblätter zusammen.',
     'K36': 'Hinten hoch und über oben nach vorn, die Schultern heben sich mit.'},
    'Fingerspitzen auf den Schultern, Rumpf.',
    'Rumpf schwingt.'),
   seq_of(_FSR_KEYS), {'cam': [-3.2, -0.4, 1.40], 'target': [0.0, -0.05, 1.15], 'lens': 40},
   soll={'K12': {'ellbogenL': (152, 4), 'ellbogenR': (152, 4)}, 'K36': {'ellbogenL': (149, 4), 'ellbogenR': (149, 4)}})


# ---------- #3281 Frontheben am Kabelzug ----------
# Stand wie #3249 (Rücken 40 cm vor dem Turm, Blick nach −x, Füße 35 cm). Nur der rechte Arm: Einhandgriff im Obergriff
# vor dem Schritt (Griff 88 cm), das Seil läuft zwischen den Beinen; Arm fast gestreckt (Ellbogen 10°) im Viertelkreis
# bis auf Schulterhöhe (141 cm). Der linke Arm hängt.
FCR_X = (0.0, 0.09)                              # Griff rechts der Mitte, unten und oben: das Seil läuft frei am Oberschenkel vorbei


def fcr_pose(e):
    from lib import tilt
    p = CX['stand'](0.0, {'L': (0.175, 0.0), 'R': (-0.175, 0.0)}, 5.0)
    s = joint(p, 'upperarmR')
    x = -(FCR_X[0] + (FCR_X[1] - FCR_X[0]) * e)
    w = math.radians(CFR_W[0] + (CFR_W[1] - CFR_W[0]) * e)
    r = math.sqrt(CFR_R ** 2 - (s[0] - x) ** 2)
    p = CA['arm_exact'](p, 'R', [x, s[1] - r * math.sin(w), s[2] - r * math.cos(w)], [-0.8, math.cos(w), -math.sin(w)])
    p = srh_arm(p, 'L', adr_dir(1, 'seite', 0.03), [-1.0, 0.0, 0.0])
    return tilt(p, gz=-90.0)


def fcr_props():
    from ablauf_carry import _grip
    return G.mit_seil(G.kabelturm(CFR_ROLLE, 'links', 'handR', last=2),
                      round(math.dist(CFR_ROLLE, _grip(fcr_pose(0.0), 'R')), 4)) + [CX['d_griff']('R')]


# Obergriff rechts: unten zum Körper (+x), oben nach unten; linker Arm hängt mit der Handfläche zum Oberschenkel
griffseite.FLAECHE['front-cable-raise'] = lambda h, sg, t: [-h[2], 0.0, h[0]] if sg > 0 else [0.0, 1.0, 0.0]
_FCR, _FCR_KEYS = _updown(fcr_pose, 24, 7, 51)
mv('ex-front-cable-raise', _FCR,
   ('Stand mit dem Rücken 40 cm vor dem Kabelturm (Rolle tief), Füße 35 cm auseinander, Knie locker, Rumpf aufrecht; '
    'das Seil läuft zwischen den Beinen nach vorn; rechte Hand hält den Einhandgriff im Obergriff vor dem Becken '
    '(88 cm), linker Arm hängt.',
    {'O': 'Heben: rechter Arm fast gestreckt vor dem Körper bis auf Schulterhöhe (Griff 141 cm); kurz halten.',
     'D72': 'Langsam senken, bis der Griff wieder vor dem Becken ist.'},
    'Rumpf, linker Arm.',
    'Zurücklehnen.'),
   seq_of(_FCR_KEYS),
   {'cam': [-0.05, 3.7, 1.30], 'target': [0.12, 0.0, 1.00], 'lens': 32},
   props=fcr_props(),
   soll={'A': {'ellbogenR': (10, 5), 'rumpf': (0, 3)},
         'O': {'ellbogenR': (10, 5), 'rumpf': (0, 3), 'griffR': {'xyz': (None, None, 141), 'tol': 3}}})


# ---------- #3282 Frontheben mit Kurzhanteln auf der Schrägbank ----------
# Rückenlage auf der Hantelbank (Lehne 45°, Sitz 15°), zwei 5-kg-Kurzhanteln im Neutralgriff. Die gestreckten Arme hängen
# senkrecht neben der Bank und gehen im Halbkreis über vorn, bis sie senkrecht über den Schultergelenken stehen.
FID_X = (8.0, 2.0)                               # Arm nach außen in Grad: unten neben der Bank, oben; dazwischen an der Hüfte 7° weiter


def fid_pose(e):
    p = CX['lying'](45, HPR['IBP2_PIVOT'], feet_x=0.25)
    w = math.radians(180.0 * e)
    a = math.radians(FID_X[0] + 7.0 * math.sin(2 * math.pi * e) if e < 0.5 else FID_X[0] + (FID_X[1] - FID_X[0]) * (2 * e - 1))
    for sd, sx in (('L', 1), ('R', -1)):
        d = [sx * math.sin(a), -math.cos(a) * math.sin(w), -math.cos(a) * math.cos(w)]
        p = srh_arm(p, sd, d, [-sx, 0.0, 0.0])
    return p


griffseite.FLAECHE['front-incline-dumbbell-raise'] = lambda h, sg, t: [sg, 0.0, 0.0]
_FID, _FID_KEYS = _updown(fid_pose, 29, 5, 48)
mv('ex-front-incline-dumbbell-raise', _FID,
   ('Sitz auf der Schrägbank (Lehne 45°), Rücken an der Lehne, Füße flach neben der Bank; zwei 5-kg-Kurzhanteln im '
    'Neutralgriff, Arme hängen gestreckt senkrecht neben der Bank.',
    {'O': 'Heben: Arme gestreckt im Halbkreis über vorn, bis sie senkrecht über den Schultern stehen; kurz halten.',
     'D77': 'Langsam auf demselben Weg senken, bis die Arme wieder hängen.'},
    'Rücken an der Lehne.',
    'Arme beugen.'),
   seq_of(_FID_KEYS), {'cam': [-3.6, -0.3, 1.00], 'target': [0.0, 0.0, 0.85], 'lens': 34},
   props=G.hantelbank(45, 15, HPR['IBP2_PIVOT']) + srh_db('L', 0.27, 0.07, 0.052) + srh_db('R', 0.27, 0.07, 0.052),
   soll={'A': {'ellbogenR': (0, 3)}, 'O': {'ellbogenR': (0, 3)}})


# ---------- #3283 Frontheben mit Hantelscheibe ----------
# Stand hüftbreit, 10-kg-Scheibe (Ø 45 cm) bei 3 und 9 Uhr um den Rand gefasst wie bei den Car Drivers (#3364). Arme fast
# gestreckt (Ellbogen 10°) im Viertelkreis um die Schultern. Unten stehen die Arme 25° vor der Senkrechten und die Scheibe
# lehnt oben nach vorn (30° aus der Senkrechten), sonst läge der Rand längs in den Fäusten und die Unterkante in den
# Oberschenkeln; beim Heben richtet sie sich auf und steht oben senkrecht vor dem Gesicht.
FPS_R = 0.6067                                 # Schultergelenk bis Griffmitte bei 10° Ellbogen
FPS_HANG, FPS_KNICK = 25.0, 35.0               # Armwinkel unten; so weit ist die Scheibe dort zur Hand gekippt


def srv_arme(p, w, gx, r=FPS_R, aussen=0.4):
    """Beide Arme im Bogen nach vorn, w Grad vor der Senkrechten, Griffe gx neben der Mitte; Ellbogen hinten unten."""
    for sd, sx in (('L', 1), ('R', -1)):
        S, a = joint(p, 'upperarm' + sd), math.radians(w)
        k = math.sqrt(r * r - (gx - abs(S[0])) ** 2)
        p = CA['arm_exact'](p, sd, [sx * gx, S[1] - k * math.sin(a), S[2] - k * math.cos(a)],
                            [sx * aussen, math.cos(a), -math.sin(a)])
    return p


def fps_pose(e, oben):
    from ablauf_carry import _grip
    e = round(e, 4)
    w, gx = FPS_HANG + (oben - FPS_HANG) * e, VP['CDR_R']
    p = srv_arme(srh_stand(), w, gx)
    a, b = _grip(p, 'L'), _grip(p, 'R')
    c = [(a[i] + b[i]) / 2 for i in range(3)]
    k = math.radians(FPS_HANG + FPS_KNICK + (90.0 - FPS_HANG - FPS_KNICK) * e)     # Scheibe gegen den Boden
    t, n = [0.0, -math.cos(k), math.sin(k)], [0.0, -math.sin(k), -math.cos(k)]     # in der Scheibe nach oben, Vorderseite
    q = dict(p)

    def punkt(name, v):
        q.update({name + x: round(v[i], 4) for i, x in enumerate('xyz')})
    for name, d in (('SA', -0.0175), ('SB', 0.0175), ('SC', -0.0195), ('SD', 0.0195), ('SE', -0.0205), ('SF', 0.0205)):
        punkt(name, [c[i] + d * n[i] for i in range(3)])
    for sd, sx in (('R', -1), ('L', 1)):
        for j in range(8):
            f = (j / 7 - 0.5) * 2 * VP['CDR_ARC']
            punkt('C%s%d' % (sd, j), [sx * gx * math.cos(f)] + [c[i] + gx * math.sin(f) * t[i] for i in (1, 2)])
    return q


def fps_props():
    out = [dict(G.rohr('p:SA', 'p:SB', VP['CDR_PLATE_R'], '#1A1F2B'), metal=0.2),
           dict(G.rohr('p:SC', 'p:SD', 0.075, '#3A3F4A'), metal=0.4), dict(G.rohr('p:SE', 'p:SF', 0.026, '#8C93A0'), metal=0.8)]
    for sd in 'LR':
        out += [G.rohr('p:C%s%d' % (sd, j), 'p:C%s%d' % (sd, j + 1), VP['CDR_RIM'], '#1A1F2B') for j in range(7)]
    return out


FPS_CAM = {'cam': [-3.35, -1.81, 1.30], 'target': [0.0, -0.25, 1.00], 'lens': 32}
_FPR, _FPR_KEYS = _updown(lambda e: fps_pose(e, 90.0), 24, 7, 51)
mv('ex-front-plate-raise', _FPR,
   ('Stand, Füße hüftbreit, Knie locker, Rumpf aufrecht, Schultern unten; 10-kg-Scheibe (Ø 45 cm) bei 3 und 9 Uhr um den '
    'Rand gefasst vor der Hüfte, Arme fast gestreckt.',
    {'O': 'Heben: Arme fast gestreckt vor dem Körper bis auf Schulterhöhe, Scheibe steht senkrecht vor dem Gesicht; kurz '
          'halten.',
     'D71': 'Kontrolliert senken, bis die Scheibe wieder vor der Hüfte ist.'},
    'Rumpf.',
    'Schwung.'),
   seq_of(_FPR_KEYS), FPS_CAM, props=fps_props(),
   soll={'A': {'ellbogenR': (10, 4), 'rumpf': (0, 3), 'griffR': {'xyz': (-21, None, 90), 'tol': 3}},
         'O': {'ellbogenR': (10, 4), 'rumpf': (0, 3), 'griffR': {'xyz': (-21, None, 145), 'tol': 3}}})


# ---------- #3284 Frontheben mit Scheibe ----------
# Haltung und Scheibe wie #3283; bis 95° (Scheibenmitte 150 cm), 1,0 s halten, 2,0 s senken.
_FRP, _FRP_KEYS = _updown(lambda e: fps_pose(e, 95.0), 24, 24, 48)
mv('ex-front-raises-with-plates', _FRP,
   ('Stand, Füße hüftbreit, Knie locker, Rumpf aufrecht, Schultern unten; 10-kg-Scheibe (Ø 45 cm) bei 3 und 9 Uhr um den '
    'Rand gefasst vor der Hüfte, Arme fast gestreckt.',
    {'O': 'Heben: Arme fast gestreckt vor dem Körper bis knapp über Schulterhöhe, Scheibe senkrecht vor dem Gesicht.',
     'O2': 'Eine Sekunde oben halten.',
     'D88': 'Langsam senken, bis die Scheibe wieder vor der Hüfte ist.'},
    'Rumpf.',
    'Zurücklehnen.'),
   seq_of(_FRP_KEYS), FPS_CAM, props=fps_props(),
   soll={'A': {'ellbogenR': (10, 4), 'rumpf': (0, 3), 'griffR': {'xyz': (-21, None, 90), 'tol': 3}},
         'O': {'ellbogenR': (10, 4), 'rumpf': (0, 3), 'griffR': {'xyz': (-21, None, 150), 'tol': 3}},
         'O2': {'griffR': {'xyz': (-21, None, 150), 'tol': 3}}})


# ---------- #3285 Frontheben mit Langhantel ----------
# Stand hüftbreit, leere Langhantel (20 kg) im Obergriff 48 cm. Arme leicht gebeugt (10°) im Kreisbogen um die Schultern von
# knapp vor den Oberschenkeln (15° vor der Senkrechten) bis auf Augenhöhe (Stange 165 cm, Arme 110°).
FRL_GX, FRL_W = 0.24, (15.0, 110.0)


def srv_flaeche(h, sg, t=0.0):
    """Obergriff beim Heben nach vorn: unten zum Körper, auf Schulterhöhe nach unten."""
    return [0.0, -h[2], h[1]]


def frl_pose(e):
    from ablauf_carry import _grip
    p = srv_arme(srh_stand(), FRL_W[0] + (FRL_W[1] - FRL_W[0]) * round(e, 4), FRL_GX, aussen=0.8)
    a, b = _grip(p, 'L'), _grip(p, 'R')
    return dict(p, **{'BB' + c: round((a[i] + b[i]) / 2, 4) for i, c in enumerate('xyz')})


_FRL, _FRL_KEYS = _updown(frl_pose, 26, 5, 51)
griffseite.FLAECHE['front-raises'] = srv_flaeche
mv('ex-front-raises', _FRL,
   ('Stand, Füße hüftbreit, Knie locker, Rumpf aufrecht, Schultern unten; Langhantel (20 kg) im Obergriff 48 cm vor den '
    'Oberschenkeln, Ellbogen leicht gebeugt.',
    {'O': 'Heben: Arme leicht gebeugt vor dem Körper, bis die Stange auf Augenhöhe ist; kurz halten.',
     'D71': 'Langsam senken, bis die Stange wieder vor den Oberschenkeln ist.'},
    'Rumpf.',
    'Zurücklehnen.'),
   seq_of(_FRL_KEYS), {'cam': [-3.35, -1.81, 1.30], 'target': [0.0, -0.25, 1.00], 'lens': 32},
   props=G.langhantel('BB', scheibe=None),
   soll={'A': {'ellbogenR': (10, 4), 'rumpf': (0, 3), 'griffR': {'xyz': (-24, None, 86), 'tol': 3}},
         'O': {'ellbogenR': (10, 4), 'rumpf': (0, 3), 'griffR': {'xyz': (-24, None, 165), 'tol': 3}}})


# ---------- #3286 Frontheben mit zwei Kurzhanteln ----------
# Stand hüftbreit, zwei 7-kg-Kurzhanteln im Obergriff vor den Oberschenkeln, Arme fast gestreckt (Ellbogen 10°, Beginn 17°
# vor der Senkrechten, damit die Hantelköpfe frei bleiben). Beide Arme zugleich im Viertelkreis bis auf Schulterhöhe
# (144 cm); die Hanteln gehen starr mit den Händen und bleiben quer.
FTD_GX, FTD_W = 0.185, (17.0, 89.0)


def ftd_pose(e):
    p = srv_arme(srh_stand(), FTD_W[0] + (FTD_W[1] - FTD_W[0]) * round(e, 4), FTD_GX, aussen=0.8)
    for sd in 'LR':
        p = srh_hand(p, sd, srv_flaeche)
    return p


def ftd_mv(slug, nicht):
    poses, keys = _updown(ftd_pose, 24, 7, 51)
    griffseite.FLAECHE[slug[3:]] = srv_flaeche
    mv(slug, poses,
       ('Stand, Füße hüftbreit, Knie locker, Rumpf aufrecht, Schultern unten; zwei 7-kg-Kurzhanteln im Obergriff vor den '
        'Oberschenkeln, Arme fast gestreckt.',
        {'O': 'Heben: beide Arme gleichzeitig fast gestreckt nach vorn bis auf Schulterhöhe (144 cm); kurz halten.',
         'D71': 'Langsam senken, bis die Hanteln wieder vor den Oberschenkeln sind.'},
        'Rumpf.', nicht),
       seq_of(keys), {'cam': [-3.35, -1.81, 1.30], 'target': [0.0, -0.25, 1.00], 'lens': 32},
       props=srh_db('L') + srh_db('R'),
       soll={'A': {'ellbogenR': (10, 4), 'rumpf': (0, 3), 'griffR': {'xyz': (-18.5, None, 87), 'tol': 3}},
             'O': {'ellbogenR': (10, 4), 'ellbogenL': (10, 4), 'rumpf': (0, 3),
                   'griffR': {'xyz': (-18.5, None, 144), 'tol': 3}, 'griffL': {'xyz': (18.5, None, 144), 'tol': 3}}})


ftd_mv('ex-front-two-dumbbell-raise', 'Schwung.')


# ---------- #3287 Vorwärtsheben ----------
# Ablauf und Haltung wie #3286 (beide Arme zugleich).
ftd_mv('ex-frontrise', 'Schwung; Arme über Kopfhöhe.')


# ---------- #3288 Herkules-Säulen ----------
# Mittig im Doppelkabelzug auf der Rollenlinie, Rollen auf 120 cm, Einhandgriffe. Die gestreckten Arme halten 45° seitlich
# (Griffe 100 cm) gegen den Zug nach außen. 1,0 s Spannung aufbauen: Die Seile ziehen die Arme um 3° nach außen, die Figur
# holt sie auf 45° und die Schultern nach unten; danach bis 4,5 s ruhig halten, am Ende lässt die Spannung wieder nach.
HCP_W = (48.0, 45.0)


def hcp_pose(e):
    p = heben(srh_stand(), [0.0, 0.0, 0.012 * (1.0 - e)])
    w = math.radians(HCP_W[0] + (HCP_W[1] - HCP_W[0]) * e)
    for sd, sx in (('L', 1), ('R', -1)):
        d = [sx * math.sin(w), 0.0, -math.cos(w)]
        p = srh_arm(p, sd, d, srh_seitlich(d, -sx))
    return p


def hcp_keys():
    keys = [(f, 'A' if f == 0 else 'U%d' % f, hcp_pose(0.5 - 0.5 * math.cos(math.pi * f / 24))) for f in range(0, 24, 4)]
    keys += [(24, 'O', hcp_pose(1.0)), (108, 'H', hcp_pose(1.0))]
    keys += [(108 + f, 'D%d' % f, hcp_pose(0.5 + 0.5 * math.cos(math.pi * f / 12))) for f in (3, 6, 9)]
    return timed(keys, 120)


_HCP, _HCP_KEYS = hcp_keys()
griffseite.FLAECHE['hercules-pillars'] = srh_seitlich
mv('ex-hercules-pillars', _HCP,
   ('Stand mittig zwischen zwei Kabeltürmen (Rollen 120 cm), Füße hüftbreit, Knie locker, Rumpf aufrecht; Einhandgriffe, '
    'Arme gestreckt 45° seitlich abgespreizt, Handflächen zum Körper, Seile nach außen gespannt.',
    {'O': 'Spannung aufbauen: Schultern nach unten, Arme gestreckt gegen den Zug nach außen halten.',
     'H': 'Position halten und gleichmäßig weiteratmen, die Arme bleiben im selben Winkel.'},
    'Alles: Rumpf, Beine und Arme.', 'Arme geben nach.'),
   seq_of(_HCP_KEYS), {'cam': [0.0, -3.7, 1.30], 'target': [0.0, 0.0, 1.00], 'lens': 32},
   props=CX['cable_props'](hcp_pose(0.0), 1.20, 0.0, last=2),
   soll={'O': {'ellbogenR': (0, 4), 'rumpf': (0, 3), 'griffR': {'xyz': (None, 0, 100), 'tol': 3},
               'griffL': {'xyz': (None, 0, 100), 'tol': 3}}})


# ---------- #3289 Seitheben am Kabelzug (Rolle auf Hüfthöhe) ----------
# Linke Seite 50 cm neben dem Kabelturm, Rolle auf 95 cm und 36 cm vor der Schulterlinie, damit das Seil vor dem Bauch frei
# läuft. Einhandgriff in der fernen rechten Hand: Er beginnt vor dem Bauch (100 cm) mit gebeugtem Ellbogen; der Ellbogen führt
# im Bogen zur Seite bis auf Schulterhöhe, der Arm streckt sich dabei bis auf 15°. Der linke Arm hängt.
HCL_ROLLE = [0.74, -0.36, 0.95]
HCL_A = [0.03, -0.27, 1.00]                                    # Griff unten vor dem Bauch
HCL_OBEN = ((-0.985, 0.03, -0.12), (-0.970, -0.23, -0.10))      # Oberarm und Unterarm oben


def hcl_pose(e):
    p = srh_stand()
    p = srh_arm(p, 'L', [math.sin(math.radians(8.0)), 0.0, -math.cos(math.radians(8.0))], [-1.0, 0.0, 0.0])
    r = fk(CA['arm_exact'](p, 'R', HCL_A, [-1.0, 0.45, 0.1]), ROOT0)
    for k, b, t in (('upperarmR', HCL_OBEN[0], e), ('forearmR', HCL_OBEN[1], e ** 1.25)):   # der Ellbogen führt
        p[k] = dir_to(k, dreh_weg(CX['_norm']([r[k][1][i] - r[k][0][i] for i in range(3)]), CX['_norm'](b), t))
        if k == 'forearmR':
            p['handR'] = dir_to('handR', dreh_weg(CX['_norm']([r[k][1][i] - r[k][0][i] for i in range(3)]), CX['_norm'](b), t))
    return p


def hcl_props():
    from ablauf_carry import _grip
    return G.mit_seil(G.kabelturm(HCL_ROLLE, 'links', 'handR', last=2),
                      round(math.dist(HCL_ROLLE, _grip(hcl_pose(0.0), 'R')), 4)) + [CX['d_griff']('R')]


def hcl_flaeche(h, sg, t=0.0):
    """Rechts: unten Neutralgriff (Handfläche nach links, der Griff steht quer zum Seil), oben zum Boden. Links: zum Körper."""
    import numpy as np
    if sg < 0:
        return np.array([-1.0, 0.0, 0.0])
    s = min(1.0, max(0.0, (0.5 - h[0]) / 1.4))
    return (1 - s) * np.array([1.0, 0.0, 0.0]) + s * np.array([0.0, 0.0, -1.0])


griffseite.FLAECHE['high-cable-lateral-raise'] = hcl_flaeche
_HCL, _HCL_KEYS = _updown(hcl_pose, 24, 10, 48)
mv('ex-high-cable-lateral-raise', _HCL,
   ('Stand hüftbreit, linke Seite 50 cm neben dem Kabelturm, Rolle auf Hüfthöhe (95 cm); Einhandgriff in der rechten Hand '
    'vor dem Bauch (100 cm), Ellbogen 45° gebeugt, Neutralgriff, Seil waagrecht; linker Arm hängt.',
    {'O': 'Heben: Der Ellbogen führt im Bogen zur Seite bis auf Schulterhöhe, der Arm streckt sich fast (15°), Handfläche nach '
          'unten; kurz halten.',
     'D72': 'Langsam auf demselben Weg zurück, bis der Griff wieder vor dem Bauch ist.'},
    'Rumpf aufrecht, linker Arm.', 'Schultern zucken.'),
   seq_of(_HCL_KEYS), {'cam': [-0.10, -4.0, 1.30], 'target': [0.12, 0.0, 1.00], 'lens': 32},
   props=hcl_props(),
   soll={'A': {'rumpf': (0, 3), 'griffR': {'xyz': (3, 27, 100), 'tol': 3}},
         'O': {'ellbogenR': (15, 4), 'rumpf': (0, 3), 'griffR': {'xyz': (None, None, 138), 'tol': 2}}})


# ---------- #3290 Reverse Fly auf der Schrägbank ----------
# Dieselbe Ausführung wie #3267 (Bauchlage auf der Schrägbank 30°, Ellbogen 15°, Griffe 33 → 93 cm): Bewegung übernommen.
griffseite.FLAECHE['incline-bench-reverse-fly'] = srh_seitlich
mv('ex-incline-bench-reverse-fly', _DLR,
   ('Bauchlage auf der Schrägbank 30°, Kinn über der Oberkante, Füße beidseits hinter der Bank; zwei leichte Kurzhanteln im '
    'Neutralgriff, Arme hängen mit leicht gebeugten Ellbogen (Griffe 33 cm).',
    {'O': 'Heben: leicht gebeugte Arme seitlich im Viertelkreis bis auf Schulterhöhe (92 cm), Schulterblätter zusammen, '
          'Handflächen nach unten; kurz halten.',
     'D72': 'Langsam senken, bis die Arme wieder hängen.'},
    'Brust auf der Lehne, Kopf, Ellbogenwinkel.', 'Brust hebt.'),
   seq_of(_DLR_KEYS), {'cam': [-1.0, -3.3, 1.00], 'target': [0.0, -0.20, 0.65], 'lens': 32},
   props=[HP['_spiegel'](o) for o in G.hantelbank(30, 0.0, (-HP['ICS_PIVOT_Y'], 0.44))] + srh_db('L') + srh_db('R'),
   soll={'A': {'ellbogenR': (15, 2), 'griffR': {'xyz': (None, None, 33), 'tol': 2}},
         'O': {'ellbogenR': (15, 2), 'griffR': {'xyz': (None, None, 92), 'tol': 2}}})


# ---------- #3291 Y-Heben mit Kurzhanteln auf der Schrägbank ----------
# Lage und Bahn wie #3258 (Schrägbank 30°, Arme gestreckt von senkrecht in ein Y 30° nach außen und in Rumpflinie, Griffe
# 32 → 121 cm), hier mit leichten 3-kg-Kurzhanteln.
griffseite.FLAECHE['incline-dumbbell-y-raise'] = csd_flaeche
mv('ex-incline-dumbbell-y-raise', _CSD,
   ('Bäuchlings auf der Schrägbank 30°, Brust auf der Lehne, Füße breit am Boden hinter der Bank, Knie 20°; zwei leichte '
    '3-kg-Kurzhanteln, Arme hängen gestreckt, Daumen vorn, Handflächen zueinander.',
    {'O': 'Heben: Arme gestreckt nach vorn oben und 30° nach außen bis in Rumpflinie (Y), Daumen oben; kurz halten.',
     'D72': 'Langsam senken, bis die Arme wieder senkrecht hängen.'},
    'Brust auf der Lehne, Ellbogen gestreckt.', 'Kopf hebt.'),
   seq_of(_CSD_KEYS), {'cam': [-3.5, -0.35, 1.00], 'target': [0.0, -0.25, 0.70], 'lens': 32},
   props=HP['ics_props'](30)[:-1] + srh_db('L', 0.24, 0.06, 0.045) + srh_db('R', 0.24, 0.06, 0.045),
   soll={'A': {'ellbogenR': (0, 3), 'rumpf': (60, 4), 'griffR': {'xyz': (None, None, 32), 'tol': 2}},
         'O': {'ellbogenR': (0, 3), 'rumpf': (60, 4), 'griffR': {'xyz': (None, None, 121), 'tol': 2}}})


# ---------- #3292 Innenrotation mit Widerstandsband ----------
# Wie #3250, mit rotem Loop-Band um einen Pfosten 60 cm rechts neben der Figur statt Kabel: Das Band (115 cm) läuft um die
# nahe rechte Faust, beide Stränge kommen oben und unten aus ihr heraus.
def irb_pose(e):
    return srh_hand(cir_pose(e), 'R', daumen_oben)


def irb_props():
    x, y, z = CIR_ROLLE
    steg, enden = band_faust('R')
    ring = G.rohr([x, y, z - 0.012], [x, y, z + 0.012], 0.044, BFB_BAND)
    return aro_pfosten(x, y) + [ring, steg] + [
        dict(G.rohr([x + 0.04, y, z + dz], p, 0.008, BFB_BAND), frei=True) for dz, p in zip((-0.008, 0.008), enden)]


_IRB, _IRB_KEYS = _updown(irb_pose, 24, 10, 43)
mv('ex-internal-rotation-with-band', _IRB,
   ('Stand hüftbreit, rechte Seite 60 cm neben dem Pfosten, Band auf Unterarmhöhe (115 cm); Bandende in der rechten Hand '
    '(Daumen oben), Ellbogen 90° an den Rippen, Unterarm 45° nach außen gedreht, Band gespannt.',
    {'O': 'Nach innen: Unterarm waagrecht quer vor den Bauch gedreht, Ellbogen bleibt an den Rippen; kurz halten.',
     'D67': 'Langsam zurück, bis der Unterarm wieder nach außen zeigt.'},
    'Ellbogen an den Rippen, Rumpf.', 'Rumpf dreht.'),
   seq_of(_IRB_KEYS), {'cam': [1.35, -2.75, 1.80], 'target': [-0.25, -0.05, 1.00], 'lens': 32},
   props=irb_props(),
   soll={'A': {'ellbogenR': (90, 5), 'rumpf': (0, 3), 'griffR': {'xyz': (None, None, 115), 'tol': 2}},
         'O': {'ellbogenR': (90, 5), 'rumpf': (0, 3), 'griffR': {'xyz': (6, None, 115), 'tol': 3}}})


# ---------- #3293 Kettlebell Sumo High Pull ----------
# Fersen 80 cm, Fußspitzen 30° außen, Kettlebell 16 kg (#2540: Kugel Ø 21 cm, Henkel 31,5 cm) mittig zwischen den Füßen.
# Unten Rumpf 45°, Arme gestreckt; das Knie so tief (84°), dass die Hände den Henkel am Boden erreichen. In 0,5 s
# strecken Hüfte und Knie, der Schwung geht in 0,4 s in den Zug: Henkel vor dem Körper bis 135 cm unter das Kinn, die
# Ellbogen führen darüber. In 1,5 s zurück, die Kugel setzt auf.
HI = _load('ablauf_hinge')
SHP_Y, SHP_OBEN, SHP_TOP, SHP_LEAN, SHP_HY = -0.12, -0.20, [0.0, -0.245, 1.35], 45.0, 0.20


def shp_body(k, e):
    return OL['st_body'](k + (2.0 - k) * e, SHP_LEAN * (1.0 - e), 0.40, 30.0, SHP_HY * (1.0 - e))


def shp_arm_z(p, y):
    """Griffhöhe bei gestreckten Armen, wenn der Henkel y vor den Füßen hängt."""
    S = joint(p, 'upperarmR')
    return S[2] - math.sqrt((CA['_arm_len']('R') - 1e-4) ** 2 - (HI['KS_GX'] + S[0]) ** 2 - (y - S[1]) ** 2)


SHP_K = _bis(lambda k: shp_arm_z(shp_body(k, 0.0), SHP_Y) - (HI['KS_R'] + HI['KS_DROP']), 60.0, 110.0)


def shp_pose(e, zug):
    """e = 0 unten, 1 aufrecht; zug = 0 Arme gestreckt, 1 Henkel unter dem Kinn."""
    p = shp_body(SHP_K, e)
    y = SHP_Y + (SHP_OBEN - SHP_Y) * e
    g = [0.0, y, shp_arm_z(p, y)]
    g = [g[i] + (SHP_TOP[i] - g[i]) * zug for i in range(3)]
    for sd, sx in (('L', 1), ('R', -1)):
        p = CA['arm_exact'](p, sd, [sx * HI['KS_GX'], g[1], g[2]], [sx * 1.0, 0.3, 0.45])
    gl, gr = HI['ks_grips'](p)
    h = [(gl[i] + gr[i]) / 2 for i in range(3)]
    return HI['ks_set'](p, [h[0], h[1], h[2] - HI['KS_DROP']], h)


def shp_keys():
    def c(f, a, b):
        return 0.5 - 0.5 * math.cos(math.pi * max(0.0, min(1.0, (f - a) / (b - a))))

    def at(f):
        return shp_pose(c(f, 0, 13) if f < 30 else 1.0 - c(f, 30, 56), c(f, 9, 22) if f < 25 else 1.0 - c(f, 25, 44))
    return timed([(f, {0: 'A', 12: 'S', 22: 'O', 25: 'H', 56: 'B'}.get(f, 'U%d' % f), at(f))
                  for f in (0, 3, 6, 9, 12, 15, 18, 20, 22, 25, 28, 31, 34, 37, 40, 43, 46, 49, 52, 56)], 58)


_SHP, _SHP_KEYS = shp_keys()
mv('ex-kettlebell-sumo-high-pull', _SHP,
   ('Stand, Fersen 80 cm, Fußspitzen 30° außen; Hüfte gebeugt, Knie 84°, Rücken gerade 45° vor; beide Hände im Obergriff '
    'am Henkel der 16-kg-Kettlebell, Arme gestreckt, Kugel am Boden zwischen den Füßen.',
    {'S': 'Strecken: Hüfte und Knie strecken kräftig, die Arme bleiben gestreckt.',
     'O': 'Ziehen: Ellbogen führen hoch nach außen, der Henkel steigt dicht vor dem Körper bis unter das Kinn (135 cm).',
     'U40': 'Senken: Arme strecken, dann beugt die Hüfte.',
     'B': 'Die Kugel tippt auf den Boden.'},
    'Rücken gerade.',
    'Rundrücken; Kugel schwingt.'),
   seq_of(_SHP_KEYS), {'cam': [-3.3, -1.5, 1.20], 'target': [0.0, -0.05, 0.85], 'lens': 32},
   props=HI['ks_props'](),
   soll={'A': {'rumpf': (45, 2), 'knieR': (84, 2), 'fussabstand': (80, 2), 'ellbogenR': (0, 3),
               'griffR': {'xyz': (-4.5, 12, 31.5), 'tol': 1}},
         'O': {'rumpf': (0, 3), 'knieR': (2, 3), 'griffR': {'xyz': (-4.5, None, 135), 'tol': 1}}})


# ---------- #3294 Seitheben an der Maschine ----------
# Seitheben-Maschine (#1914): Sitz 45 cm, Rücken an der Lehne, Füße flach; die Achsen der beiden Hebel laufen von vorn nach
# hinten durch die Schultergelenke (105 cm). Polsterrollen liegen außen an den Oberarmen, die Ellbogen sind 90° gebeugt,
# die Hände am Griff vor dem Ellbogen. Arm, Polster und Griff drehen als Ganzes: Oberarme 10 → 90°.
LRM_SEAT, LRM_W, LRM_YL, LRM_U, LRM_N = 0.45, (10.0, 90.0), 0.25, 0.20, 0.10
LRM_SY = 0.72                                     # Säule mit dem Gewichtsstapel hinter der Lehne


def lrm_achsen(sx, w):
    """Richtung des Oberarms und Richtung nach außen, quer dazu (Welt)."""
    a = math.radians(w)
    return [sx * math.sin(a), 0.0, -math.cos(a)], [sx * math.cos(a), 0.0, math.sin(a)]


def lrm_pose(e):
    e = round(e, 4)
    p, w = CX['seated_upright'](LRM_SEAT), LRM_W[0] + (LRM_W[1] - LRM_W[0]) * e
    out = {}
    for sd, sx in (('L', 1), ('R', -1)):
        S, (u, n) = joint(p, 'upperarm' + sd), lrm_achsen(sx, w)
        l1, l2 = CX['_blen']('upperarm' + sd), CX['_blen']('forearm' + sd) + 0.45 * CX['_blen']('hand' + sd)
        g = [S[0] + l1 * u[0], S[1] - l2, S[2] + l1 * u[2]]
        p = CA['arm_exact'](p, sd, g, u)

        def pt(name, a, b, y):
            out.update({name + sd + c: round(v, 4) for c, v in zip('xyz', [S[0] + a * u[0] + b * n[0], y,
                                                                           S[2] + a * u[2] + b * n[2]])})
        pt('LA', 0.0, 0.0, LRM_YL)                 # Lager hinter der Schulter
        pt('LB', LRM_U, LRM_N, LRM_YL)             # Hebel hinten außen
        pt('LC', LRM_U, LRM_N, g[1])               # nach vorn, am Oberarm vorbei bis zum Griff
        pt('LD', LRM_U, 0.0, g[1])
        pt('LE', l1 + 0.06, 0.0, g[1])
    return dict(p, STKx=0.0, STKy=LRM_SY, STKz=round(0.606 + 0.30 * e, 4), **out)


def lrm_maschine():
    sy, s, rahmen, hebel = LRM_SY, LRM_SEAT, G.SCHWARZ, '#2A2E37'
    z = joint(CX['seated_upright'](s), 'upperarmR')[2]
    out = [G.quader(-0.20, 0.20, -0.28, 0.10, s - 0.07, s, G.POLSTER),
           G.quader(-0.04, 0.04, -0.13, -0.03, 0.05, s - 0.07, rahmen),
           G.quader(-0.05, 0.05, -0.15, sy, 0.0, 0.05, rahmen), G.quader(-0.30, 0.30, -0.18, -0.10, 0.0, 0.05, rahmen),
           G.quader(-0.35, 0.35, sy - 0.14, sy + 0.14, 0.0, 0.05, rahmen),
           G.quader(-0.15, 0.15, 0.125, 0.185, s + 0.04, z - 0.06, G.POLSTER),
           G.quader(-0.03, 0.03, 0.185, 0.36, s + 0.26, s + 0.32, rahmen),
           G.quader(-0.03, 0.03, 0.32, 0.38, 0.05, z + 0.03, rahmen),
           G.quader(-0.22, 0.22, 0.32, 0.38, z - 0.03, z + 0.03, rahmen),
           G.quader(-0.03, 0.03, 0.35, sy, z - 0.03, z + 0.03, rahmen)]
    for sd, sx in (('L', 1), ('R', -1)):
        def p(n):
            return 'p:' + n + sd
        out += [G.rohr({'at': p('LA'), 'off': [0.0, -0.03, 0.0]}, {'at': p('LA'), 'off': [0.0, 0.10, 0.0]}, 0.035, G.METALL, 0.8),
                G.rohr(p('LA'), p('LB'), 0.02, hebel), G.rohr(p('LB'), p('LC'), 0.014, hebel),
                G.rohr({'at': p('LB'), 'off': [0.0, -0.30, 0.0]}, {'at': p('LB'), 'off': [0.0, -0.12, 0.0]}, 0.045, G.POLSTER),
                G.rohr(p('LC'), p('LD'), 0.012, hebel), G.rohr(p('LD'), p('LE'), 0.016, G.POLSTER)]
        x = sx * 0.19
        out += [G.quader(x - 0.03, x + 0.03, sy - 0.04, sy + 0.04, 0.05, 1.62, rahmen),
                G.rohr([sx * 0.10, sy, 0.05], [sx * 0.10, sy, 1.58], 0.0125, G.METALL, 0.8)]
    out += [G.quader(-0.22, 0.22, sy - 0.04, sy + 0.04, 1.56, 1.63, rahmen),
            G.quader(-0.17, 0.17, sy + 0.11, sy + 0.13, 0.05, 1.56, '#1D2027'),
            {'t': 'line', 'from': 'p:STK', 'to': [0.0, sy, 1.58], 'r': 0.004, 'color': '#0E0F12'}]
    out += [G.quader(-0.15, 0.15, sy - 0.10, sy + 0.10, 0.06 + i * 0.026, 0.085 + i * 0.026, '#24272F') for i in range(17)]
    return out + [{'t': 'box', 'loc': [0.0, 0.0, -0.0126 - 0.026 * i], 'scale': [0.15, 0.10, 0.0125], 'color': '#24272F',
                   'pt': 'STK'} for i in range(4)]


def lrm_mv(slug, up, hold, down, ruhig, nicht):
    poses, keys = _updown(lrm_pose, up, hold, down)
    mv(slug, poses,
       ('Sitz in der Seitheben-Maschine (45 cm), Rücken an der Lehne, Füße flach; Schultergelenke auf Höhe der Drehachsen '
        '(105 cm), Oberarme an den Polstern seitlich am Rumpf, Ellbogen 90°, Griffe im Neutralgriff gefasst.',
        {'O': 'Heben: Oberarme drücken die Polster seitlich nach oben, bis die Ellbogen auf Schulterhöhe sind (105 cm); '
              'kurz halten.',
         keys[-1][0]: 'Langsam senken, der Gewichtsstapel setzt nicht ab.'},
        ruhig, nicht),
       seq_of(keys), {'cam': [-1.55, -3.2, 1.35], 'target': [0.0, 0.0, 0.80], 'lens': 32},
       props=lrm_maschine(),
       soll={'A': {'ellbogenR': (90, 2), 'rumpf': (0, 3), 'griffR': {'xyz': (None, None, 77), 'tol': 2}},
             'O': {'ellbogenR': (90, 2), 'ellbogenL': (90, 2), 'rumpf': (0, 3),
                   'griffR': {'xyz': (-45, None, 105), 'tol': 2}}})


lrm_mv('ex-lateral-raise-machine', 24, 7, 51, 'Rumpf am Polster.', 'Schultern zucken.')


# ---------- #3295 Seitheben mit Widerstandsband ----------
# Stand hüftbreit auf der Mitte eines leichten Bandes (rot), die Schlaufenenden liegen um die Fäuste. Bewegung wie #3270
# (Ellbogen 15°, 15° vor der Körperebene, Griffe 85 → 138 cm); oben steht der kleine Finger etwas höher als der Daumen.
def lrb_flaeche(h, sg, t=0.0):
    import numpy as np
    k = math.radians(10.0) * min(1.0, math.degrees(math.acos(max(-1.0, min(1.0, -h[2])))) / 80.0)
    b = math.radians(DRA_VOR)
    return math.cos(k) * schraeg_flaeche(DRA_VOR)(h, sg) + math.sin(k) * np.array([-sg * math.sin(b), math.cos(b), 0.0])


def lrb_pose(e):
    p = dra_pose(e)
    return srh_hand(srh_hand(p, 'L', lrb_flaeche), 'R', lrb_flaeche)


def lrb_props():
    y, out = -0.07, []                             # unter der Fußmitte
    aussen = {'L': [0.178, y, 0.008], 'R': [-0.178, y, 0.008]}
    for sd in 'LR':
        steg, enden = band_faust(sd)
        out.append(steg)
        out += [dict(G.rohr([aussen[sd][0], y + dy, 0.010], q, 0.007, BFB_BAND), frei=True)
                for dy, q in zip((0.012, -0.012), sorted(enden, key=lambda q: -q['rest'][1]))]
    return out + [G.rohr([aussen['L'][0], y + dy, 0.008], [aussen['R'][0], y + dy, 0.008], 0.007, BFB_BAND)
                  for dy in (-0.012, 0.012)]


_LRB, _LRB_KEYS = _updown(lrb_pose, 24, 7, 51)
griffseite.FLAECHE['lateral-raise-with-bands'] = lrb_flaeche
mv('ex-lateral-raise-with-bands', _LRB,
   ('Stand, Füße hüftbreit auf der Mitte des Bandes, Knie locker, Rumpf aufrecht, Schultern unten; Bandenden in den Händen '
    'neben den Oberschenkeln, Ellbogen 15° gebeugt, Handflächen zum Körper, Band leicht gespannt.',
    {'O': 'Heben: beide Arme seitlich, 15° vor der Körperebene, bis auf Schulterhöhe (Hände 138 cm); Ellbogen etwas über '
          'den Händen, kleiner Finger leicht höher als der Daumen; kurz halten.',
     'D72': 'Langsam gegen das Band senken, bis die Hände wieder neben den Oberschenkeln sind.'},
    'Füße auf dem Band.',
    'Band rutscht.'),
   seq_of(_LRB_KEYS), {'cam': [0.0, -3.7, 1.30], 'target': [0.0, 0.0, 0.98], 'lens': 32},
   props=lrb_props(),
   soll={'A': {'griffR': {'xyz': (None, None, 85), 'tol': 2}, 'ellbogenR': (15, 2)},
         'O': {'griffR': {'xyz': (-76, None, 138), 'tol': 2}, 'griffL': {'xyz': (76, None, 138), 'tol': 2},
               'ellbogenR': (15, 2)}})


# ---------- #3296 Seitheben KH ----------
# Bewegung wie #3295 (lrb_pose), mit zwei 8-kg-Kurzhanteln: 1,0 s hoch, 0,3 s halten, 2,1 s senken.
_LRS, _LRS_KEYS = _updown(lrb_pose, 24, 7, 51)
griffseite.FLAECHE['lateral-raises'] = lrb_flaeche
mv('ex-lateral-raises', _LRS,
   ('Stand, Füße hüftbreit, Knie locker, Rumpf aufrecht, Schultern unten; zwei 8-kg-Kurzhanteln neben den Oberschenkeln, '
    'Ellbogen 15° gebeugt, Handflächen zum Körper.',
    {'O': 'Heben: beide Arme seitlich, 15° vor der Körperebene, bis auf Schulterhöhe (Hanteln 138 cm); Ellbogen etwas über '
          'den Händen, kleiner Finger leicht höher als der Daumen; kurz halten.',
     'D72': 'Langsam auf demselben Bogen senken, bis die Hanteln wieder neben den Oberschenkeln hängen.'},
    'Rumpf.',
    'Schwung.'),
   seq_of(_LRS_KEYS), {'cam': [0.0, -3.7, 1.30], 'target': [0.0, 0.0, 0.98], 'lens': 32},
   props=srh_db('L', 0.30, 0.08, 0.05) + srh_db('R', 0.30, 0.08, 0.05),
   soll={'A': {'griffR': {'xyz': (None, None, 85), 'tol': 2}, 'ellbogenR': (15, 2)},
         'O': {'griffR': {'xyz': (-76, None, 138), 'tol': 2}, 'griffL': {'xyz': (76, None, 138), 'tol': 2},
               'ellbogenR': (15, 2)}})


# ---------- #3297 Seitheben in Frontheben im Wechsel ----------
# Stand hüftbreit, zwei 5-kg-Kurzhanteln, Ellbogen 10°. Ein Durchgang 6,0 s: seitlich hoch bis auf Schulterhöhe (Griffe
# 141 cm), waagrecht nach vorn schwenken (Hände 30 cm auseinander), vorn senken; dann vorn hoch, zur Seite schwenken,
# seitlich senken, jeder Weg 1,0 s. Die Handflächen zeigen unten zum Körper, auf Schulterhöhe immer nach unten.
LFR_OBEN, LFR_SEITE, LFR_VORN = 86.7, (10.0, 12.0), (17.0, 83.5, 91.5)   # Winkel aus der Senkrechten, Schwenk


def lfr_flaeche(h, sg, t=0.0):
    k = math.hypot(h[0], h[1])
    return [h[2] * h[0] / k, h[2] * h[1] / k, -k]


def lfr_pose(w, az, vorn):
    """w Grad aus der Senkrechten, az = Schwenk (0 seitlich, 90 vorn), vorn = 0 … 1 für die Lage der Ellbogen."""
    p, a, b = srh_stand(), math.radians(w), math.radians(az)
    for sd, sx in (('L', 1), ('R', -1)):
        S = joint(p, 'upperarm' + sd)
        aus = [sx * math.cos(b), -math.sin(b)]
        seite = [math.cos(a) * aus[0], math.cos(a) * aus[1], math.sin(a)]
        front = [sx * 0.8, math.cos(a), 0.3 * math.sin(a)]
        p = CA['arm_exact'](p, sd, [S[0] + FPS_R * math.sin(a) * aus[0], S[1] + FPS_R * math.sin(a) * aus[1],
                                    S[2] - FPS_R * math.cos(a)],
                            [seite[i] + (front[i] - seite[i]) * vorn for i in range(3)])
        p = srh_hand(p, sd, lfr_flaeche)
    return p


def lfr_weg(f):
    """Pose im Bild f der ersten Hälfte: seitlich hoch, nach vorn, vorn senken."""
    e = 0.5 - 0.5 * math.cos(math.pi * (f % 24) / 24) if f < 72 else 1.0
    if f < 24:
        return lfr_pose(LFR_SEITE[0] + (LFR_OBEN - LFR_SEITE[0]) * e, LFR_SEITE[1], 0.0)
    if f < 48:
        return lfr_pose(LFR_OBEN, LFR_SEITE[1] + (LFR_VORN[2] - LFR_SEITE[1]) * e, e)
    return lfr_pose(LFR_OBEN + (LFR_VORN[0] - LFR_OBEN) * e, LFR_VORN[2] + (LFR_VORN[1] - LFR_VORN[2]) * e, 1.0)


def lfr_keys():
    namen = {0: 'A', 24: 'OS', 48: 'OV', 72: 'B', 96: 'PV', 120: 'PS'}
    return timed([(f, namen.get(f, 'U%d' % f), lfr_weg(f if f <= 72 else 144 - f)) for f in range(0, 144, 4)], 144)


_LFR, _LFR_KEYS = lfr_keys()
griffseite.FLAECHE['lateral-to-front-raises'] = lfr_flaeche
mv('ex-lateral-to-front-raises', _LFR,
   ('Stand, Füße hüftbreit, Knie locker, Rumpf aufrecht, Schultern unten; zwei 5-kg-Kurzhanteln neben den Oberschenkeln, '
    'Ellbogen leicht gebeugt, Handflächen zum Körper.',
    {'OS': 'Seitlich hoch: Arme zur Seite bis auf Schulterhöhe (141 cm), Handflächen nach unten.',
     'OV': 'Auf Schulterhöhe nach vorn schwenken, bis die Hände 30 cm auseinander vor den Schultern stehen.',
     'B': 'Vorn senken bis vor die Oberschenkel.',
     'PV': 'Vorn wieder hoch bis auf Schulterhöhe.',
     'PS': 'Auf Schulterhöhe zur Seite schwenken, dann seitlich senken.'},
    'Rumpf.',
    'Schwung.'),
   seq_of(_LFR_KEYS), {'cam': [-2.62, -2.62, 1.30], 'target': [0.0, -0.10, 0.98], 'lens': 32},
   props=srh_db('L', 0.26, 0.065, 0.045) + srh_db('R', 0.26, 0.065, 0.045),
   soll={'A': {'ellbogenR': (10, 2), 'griffR': {'xyz': (None, None, 85), 'tol': 2}},
         'OS': {'griffR': {'xyz': (-76, None, 141), 'tol': 2}, 'griffL': {'xyz': (76, None, 141), 'tol': 2}},
         'OV': {'griffR': {'xyz': (-15, None, 141), 'tol': 2}, 'griffL': {'xyz': (15, None, 141), 'tol': 2}},
         'B': {'griffR': {'xyz': (-18.5, None, 87), 'tol': 2}, 'ellbogenR': (10, 2)}})


# ---------- #3298 Seitheben ----------
# Dieselbe Bahn wie #3270 mit zwei 8-kg-Kurzhanteln: Ellbogen 15°, Arme 15° vor der Körperebene, Griffe 85 → 138 cm. Zum
# Umkehrpunkt hin dreht die Hand 12° ein, der kleine Finger liegt dann etwas höher als der Daumen. 3,4 s: 1,0 hoch,
# 0,3 halten, 2,1 senken.
def lat_flaeche(h, sg, t=0.0):
    """Wie schraeg_flaeche, mit steigendem Arm um bis zu 12° nach hinten gekippt."""
    import numpy as np
    v = schraeg_flaeche(DRA_VOR)(h, sg)
    k = math.radians(12.0) * max(0.0, min(1.0, 1.0 + float(h[2]))) ** 2
    hinten = np.cross(h, v) * (1.0 if np.cross(h, v)[1] > 0 else -1.0)
    return math.cos(k) * np.array(v) + math.sin(k) * hinten


def lat_pose(e):
    p, w = srh_stand(), 8.0 + 75.0 * round(e, 4)
    for sd in 'LR':
        p = srh_hand(srh_schraeg(p, sd, w, DRA_VOR), sd, lat_flaeche)
    return p


_LAT, _LAT_KEYS = _updown(lat_pose, 24, 7, 51)
griffseite.FLAECHE['lateral'] = lat_flaeche
mv('ex-lateral', _LAT,
   ('Stand, Füße hüftbreit, Knie locker, Rumpf aufrecht, Schultern unten; zwei 8-kg-Kurzhanteln neben den Oberschenkeln, '
    'Ellbogen 15° gebeugt, Handflächen zum Körper.',
    {'O': 'Heben: beide Arme gleichzeitig seitlich, 15° vor der Körperebene, bis auf Schulterhöhe (Hanteln 138 cm); '
          'Ellbogen etwas über den Händen, kleiner Finger etwas höher als der Daumen; kurz halten.',
     'D77': 'Kontrolliert senken, bis die Hanteln wieder neben den Oberschenkeln hängen.'},
    'Rumpf, Kopf, Beine; Schultern bleiben unten.',
    'Schwung aus Knien oder Rücken; Hände höher als die Ellbogen; Arme über Schulterhöhe.'),
   seq_of(_LAT_KEYS), {'cam': [0.0, -3.7, 1.30], 'target': [0.0, 0.0, 0.98], 'lens': 32},
   props=srh_db('L', 0.30, 0.08, 0.05) + srh_db('R', 0.30, 0.08, 0.05),
   soll={'A': {'griffR': {'xyz': (None, None, 85), 'tol': 2}, 'ellbogenR': (15, 2)},
         'O': {'griffR': {'xyz': (-76, None, 138), 'tol': 2}, 'griffL': {'xyz': (76, None, 138), 'tol': 2},
               'ellbogenR': (15, 2)}})


# ---------- #3299 Schulterzucken an der Hebelmaschine ----------
# Stand auf der Stahlplatte zwischen zwei Hebeln (#1895), Neutralgriffe neben den Oberschenkeln, Arme gestreckt. Die
# Hebelachse liegt 1,0 m hinter den Griffen auf halber Höhe ihres Wegs: Die Griffe laufen auf einem flachen Bogen praktisch
# senkrecht 10 cm hoch. 3,0 s: 0,8 hoch, 0,8 halten, 1,4 senken.
LSH_X = 0.27
LSH_AY = 1.00                                  # Lager hinter der Schulterlinie
LSH_HORN = 0.55                                # Scheibenhorn, Abstand vom Lager


def lsh_arme(p):
    for sd, sx in (('L', 1), ('R', -1)):
        S = joint(p, 'upperarm' + sd)
        s = (sx * LSH_X - S[0]) / CA['_arm_len'](sd)
        d = [s, 0.0, -math.sqrt(1.0 - s * s)]
        p = srh_arm(p, sd, d, srh_seitlich(d, -sx))
    return p


def lsh_griff(p, sd):
    a, b = fk(p, ROOT0)['hand' + sd]
    return [a[i] + 0.45 * (b[i] - a[i]) for i in range(3)]


def lsh_az():
    """Höhe der Hebelachse: Mitte des Griffwegs."""
    z = [lsh_griff(lsh_arme(heben(srh_stand(), [0.0, 0.0, 0.10 * e])), 'R')[2] for e in (0.0, 1.0)]
    return round((z[0] + z[1]) / 2, 3)


def lsh_pose(e):
    p = lsh_arme(heben(srh_stand(), [0.0, 0.0, 0.10 * round(e, 4)]))
    az = lsh_az()
    for sd in 'LR':
        g = lsh_griff(p, sd)
        a = math.atan2(g[2] - az, LSH_AY - g[1])
        h = [(1 if sd == 'L' else -1) * (LSH_X + 0.11), LSH_AY - LSH_HORN * math.cos(a), az + LSH_HORN * math.sin(a)]
        for n, q in (('G', g), ('H', h)):
            p.update({n + sd + k: round(v, 4) for k, v in zip('xyz', q)})
    return p


def lsh_maschine():
    az, lx = lsh_az(), LSH_X + 0.11
    out = [G.quader(-0.40, 0.40, -0.40, 0.30, 0.0, 0.004, '#3A3E47'),                          # Standplatte aus Stahl
           G.quader(-lx - 0.06, lx + 0.06, LSH_AY - 0.04, LSH_AY + 0.04, 0.0, 0.05, G.SCHWARZ),
           G.quader(-0.04, 0.04, 0.30, LSH_AY, 0.0, 0.05, G.SCHWARZ)]
    for sd, sx in (('L', 1), ('R', -1)):
        def g(x, y, s=sd, k=sx):
            return {'at': 'p:G' + s, 'off': [k * x, y, 0.0]}
        out += [G.rohr([sx * lx, LSH_AY, 0.05], [sx * lx, LSH_AY, az], 0.035),                 # Ständer mit Lager
                G.rohr([sx * (lx - 0.06), LSH_AY, az], [sx * (lx + 0.06), LSH_AY, az], 0.05, G.METALL, 0.8),
                G.rohr(g(0.0, -0.09), g(0.0, 0.09), 0.016, '#2A2E37'),                          # Griff
                G.rohr(g(0.0, 0.09), g(0.11, 0.09), 0.02), G.rohr(g(0.11, 0.09), [sx * lx, LSH_AY, az], 0.03),
                G.rohr('p:H' + sd, {'at': 'p:H' + sd, 'off': [sx * 0.25, 0.0, 0.0]}, 0.025, G.METALL, 0.8),
                {'t': 'line', 'from': {'at': 'p:H' + sd, 'off': [sx * 0.05, 0.0, 0.0]},
                 'to': {'at': 'p:H' + sd, 'off': [sx * 0.11, 0.0, 0.0]}, 'r': 0.225, 'color': '#24272F'}]
    return out


griffseite.FLAECHE['leverage-shrug'] = srh_seitlich
_LSH, _LSH_KEYS = _updown(lsh_pose, 19, 19, 34)
mv('ex-leverage-shrug', _LSH,
   ('Stand auf der Platte zwischen den beiden Hebeln der Hebelmaschine, Füße hüftbreit, Knie locker; Griffe im Neutralgriff '
    'neben den Oberschenkeln, Arme gestreckt, Schultern tief.',
    {'O': 'Hochziehen: Schultern steigen senkrecht zu den Ohren um 10 cm, die Hebel schwenken mit; halten.',
     'D65': 'Senken, bis die Schultern tief hängen.'},
    'Arme gestreckt, Rumpf aufrecht.', 'Kreisen.'),
   seq_of(_LSH_KEYS), {'cam': [-1.6, -3.4, 1.40], 'target': [0.0, 0.25, 0.92], 'lens': 32},
   props=lsh_maschine(),
   soll={'A': {'ellbogenR': (0, 3), 'rumpf': (0, 3), 'griffR': {'xyz': (-27, None, None), 'tol': 2}},
         'O': {'ellbogenR': (0, 3), 'rumpf': (0, 3)},
         'Weg': {'schulterR': ('A', 'O', (None, None, 10)), 'griffR': ('A', 'O', (None, None, 10))}})


# ---------- #3300 Einarmiges Seitheben liegend ----------
# Linke Seitlage auf der Flachbank (44 cm), Kopf auf dem gestreckten linken Arm, Hüfte 20° und Knie 40° gebeugt. Der rechte
# Arm beginnt gestreckt vor der Hüfte (5-kg-Kurzhantel 60 cm hoch) und hebt seitlich, bis er senkrecht über der Schulter
# steht (Griff 142 cm). 3,4 s: 1,2 hoch, 0,2 halten, 2,0 senken.
LLR_UNTEN = 0.60


def llr_body():
    p = dls_body()
    for sd in 'LR':                                             # Beine flacher: sie bleiben auf der schmalen Bank
        p['thigh' + sd] = dir_to('thigh' + sd, [-math.cos(math.radians(20)), -math.sin(math.radians(20)), 0.0])
        p['shin' + sd] = dir_to('shin' + sd, [-math.cos(math.radians(20)), math.sin(math.radians(20)), 0.0])
        p['foot' + sd] = dir_to('foot' + sd, [-0.80, -0.60, 0.0])
    return dict(p, dz=round(p['dz'] + 0.44 + 0.02, 4))


def llr_flaeche(h, sg, t=0.0):
    """Rechts: unten zur Hüfte, oben zu den Füßen (wie beim Seitheben im Stand); links liegt sie flach nach oben."""
    return srh_seitlich(h, sg) if sg > 0 else [0.0, 0.0, 1.0]


def llr_pose(e):
    p = llr_body()
    S = joint(p, 'upperarmR')
    l = CA['_arm_len']('R')
    z, y = (LLR_UNTEN - S[2]) / l, (-0.25 - S[1]) / l
    d = dreh_weg([-math.sqrt(1.0 - z * z - y * y), y, z], [0.0, 0.0, 1.0], round(e, 4))
    return srh_arm(p, 'R', d, srh_seitlich(d, 1))


griffseite.FLAECHE['lying-one-arm-lateral-raise'] = llr_flaeche
_LLR, _LLR_KEYS = _updown(llr_pose, 29, 5, 48)
mv('ex-lying-one-arm-lateral-raise', _LLR,
   ('Linke Seitlage auf der Flachbank, Kopf auf dem gestreckten linken Arm, Knie leicht gebeugt, Beine übereinander; rechter '
    'Arm gestreckt vor der Hüfte, 5-kg-Kurzhantel 60 cm hoch, Handfläche zum Körper.',
    {'O': 'Heben: rechter Arm im Bogen seitlich nach oben, bis er senkrecht über der Schulter steht (Hantel 142 cm); kurz '
          'halten.',
     'D72': 'Kontrolliert senken, bis die Hantel wieder vor der Hüfte ist.'},
    'Seitlage, Arm gestreckt.',
    'Rumpf rollt.'),
   seq_of(_LLR_KEYS),
   {'cam': [1.1, -3.2, 1.25], 'target': [0.0, -0.05, 0.80], 'lens': 32},
   props=G.flachbank(0.14, 0.02, laengs='x') + srh_db('R', 0.25, 0.06, 0.045),
   soll={'A': {'ellbogenR': (0, 3), 'knieR': (40, 2), 'griffR': {'xyz': (None, None, 60), 'tol': 2}},
         'O': {'ellbogenR': (0, 3), 'griffR': {'xyz': (None, None, 142), 'tol': 3}}})


# ---------- #3301 Heben für die hintere Schulter liegend ----------
# Wie #3265, aber beidarmig: Bauchlage auf der auf 60 cm erhöhten Flachbank, Kopf ragt über das Polsterende, zwei
# 4-kg-Kurzhanteln, Ellbogen 15°. Viertelkreis seitlich um die Schultern, Griffe 11 → 67 cm. 3,4 s: 1,0 hoch, 0,4 halten,
# 2,0 senken.
def lrd_body():
    p = dict(lyb_body())
    p.pop('faustL', None)
    return p


_LRD, _LRD_KEYS = _updown(lambda e: srh_vorgebeugt(lrd_body(), 5.0, 88.0, e), 24, 10, 48)
griffseite.FLAECHE['lying-rear-delt-raise'] = srh_seitlich
mv('ex-lying-rear-delt-raise', _LRD,
   ('Bauchlage auf der erhöhten Flachbank (60 cm), Kopf ragt über das Polsterende; Arme hängen mit leicht gebeugten '
    'Ellbogen, zwei 4-kg-Kurzhanteln 5 cm über dem Boden, Handflächen zueinander.',
    {'O': 'Heben: beide Arme seitlich im Viertelkreis bis auf Schulterhöhe (67 cm), Schulterblätter zusammen, Handflächen '
          'nach unten; kurz halten.',
     'D72': 'Langsam senken, bis die Arme wieder hängen.'},
    'Brust auf der Bank, Ellbogenwinkel.',
    'Brust hebt.'),
   seq_of(_LRD_KEYS),
   {'cam': [-0.9, -3.2, 0.90], 'target': [0.0, -0.20, 0.45], 'lens': 32},
   props=G.flachbank(0.0, HP['LCR_BENCH_Y'], oben=LYB_TOP) + srh_db('L', 0.25, 0.06, 0.045) + srh_db('R', 0.25, 0.06, 0.045),
   soll={'A': {'ellbogenR': (15, 2), 'ellbogenL': (15, 2), 'griffR': {'xyz': (None, None, 11), 'tol': 1.5}},
         'O': {'ellbogenR': (15, 2), 'griffR': {'xyz': (None, None, 67), 'tol': 2},
               'griffL': {'xyz': (None, None, 67), 'tol': 2}}})


# ---------- #3302 Rotatorenmanschetten-Übung liegend ----------
# Rechte Seitlage auf der Matte, Kopf auf einem Kissen, linke Hand auf der Hüfte. Der rechte Oberarm liegt schräg nach vorn
# unten am Boden (Ellbogen vor den Rippen), Ellbogen 90°, 3-kg-Kurzhantel im Neutralgriff. Der Oberarm dreht nach innen:
# Der Unterarm läuft als Viertelkreis um den Ellbogen von flach nach vorn (Griff 8 cm hoch) bis senkrecht, die Hantel liegt dann am
# Bauch (38 cm). 3,2 s: 1,0 hoch, 0,4 halten, 1,8 senken.
RCL_U = [0.80, -0.60, 0.0]                      # Richtung des rechten Oberarms: zu den Füßen und nach vorn


def rcl_body():
    from lib import _two_bone, tilt
    p = CX['body']((0.0, 0.0, 0.9), 0.0, head=0.0)
    a = math.radians(45.0)
    for sd in 'LR':
        p['thigh' + sd] = dir_to('thigh' + sd, [0.0, -math.sin(a), -math.cos(a)])
        p['shin' + sd] = dir_to('shin' + sd, [0.0, 0.0, -1.0])
        p['foot' + sd] = dir_to('foot' + sd, [0.0, -0.75, -0.66])
    p = dict(tilt(p, gy=-90), dx=0.0, dy=0.0, dz=0.0)
    p = dict(p, dz=round(0.13 - joint(p, 'thighR')[2], 4))
    S, H = joint(p, 'upperarmL'), joint(p, 'thighL')
    W = [H[0] - 0.10, H[1] - 0.02, H[2] + 0.135]                # linkes Handgelenk oben auf dem Becken
    E, W = _two_bone(S, W, CX['_blen']('upperarmL'), CX['_blen']('forearmL'), [0.0, 0.6, 1.0])
    return dict(p, upperarmL=dir_to('upperarmL', [E[i] - S[i] for i in range(3)]),
                forearmL=dir_to('forearmL', [W[i] - E[i] for i in range(3)]), handL=dir_to('handL', [0.97, -0.10, -0.22]))


def rcl_ellbogen(p):
    """Ellbogen am Boden (Gelenk 5 cm hoch) in Richtung RCL_U vor dem Körper."""
    S, l1 = joint(p, 'upperarmR'), CX['_blen']('upperarmR')
    z = (0.05 - S[2]) / l1
    k = math.sqrt(1.0 - z * z)
    u = [RCL_U[0] * k, RCL_U[1] * k, z]
    return [S[i] + l1 * u[i] for i in range(3)], u


def rcl_achsen(u):
    """Zum Oberarm senkrecht: nach vorn (flach am Boden) und nach oben."""
    vor = [RCL_U[1], -RCL_U[0], 0.0]
    hoch = [vor[1] * u[2] - vor[2] * u[1], vor[2] * u[0] - vor[0] * u[2], vor[0] * u[1] - vor[1] * u[0]]
    return vor, hoch if hoch[2] > 0 else [-x for x in hoch]


def rcl_pose(e):
    p = rcl_body()
    E, u = rcl_ellbogen(p)
    vor, hoch = rcl_achsen(u)
    l2 = CX['_blen']('forearmR') + 0.45 * CX['_blen']('handR')
    w0 = math.asin((0.08 - E[2]) / l2)
    w = w0 + (math.radians(92.0) - w0) * round(e, 4)
    f = [math.cos(w) * vor[i] + math.sin(w) * hoch[i] for i in range(3)]
    p.update(upperarmR=dir_to('upperarmR', u), forearmR=dir_to('forearmR', f), handR=dir_to('handR', f))
    return srh_hand(p, 'R', rcl_flaeche)


def rcl_flaeche(h, sg, t=0.0):
    """Rechts in Drehrichtung: unten zur Decke, oben zum Bauch; links flach auf dem Becken."""
    import numpy as np
    if sg < 0:
        return [0.0, 0.0, -1.0]
    v = np.cross(h, RCL_U)
    return v if v[2] > 0 or v[1] > 0 else -v


griffseite.FLAECHE['lying-rotator-cuff-exercise'] = rcl_flaeche
_RCL, _RCL_KEYS = _updown(rcl_pose, 24, 10, 43)
mv('ex-lying-rotator-cuff-exercise', _RCL,
   ('Rechte Seitlage auf der Matte, Kopf auf einem Kissen, Knie 45° gebeugt, linke Hand auf der Hüfte; rechter Ellbogen vor '
    'den Rippen am Boden, 90° gebeugt, Unterarm zeigt nach vorn, 3-kg-Kurzhantel knapp über der Matte.',
    {'O': 'Heben: Oberarm dreht nach innen, der Unterarm läuft im Viertelkreis um den Ellbogen nach oben innen, bis die '
          'Hantel am Bauch liegt (38 cm hoch); kurz halten.',
     'D67': 'Langsam senken, bis die Hantel wieder knapp über der Matte ist.'},
    'Ellbogen am Boden, Rumpf.',
    'Rumpf rollt.'),
   seq_of(_RCL_KEYS),
   {'cam': [-1.0, -2.6, 1.15], 'target': [0.0, -0.10, 0.22], 'lens': 32},
   props=[G.matte((0.1, -0.12)), G.quader(-0.74, -0.42, -0.20, 0.20, 0.0, 0.07, '#D8DCE4')]
   + srh_db('R', 0.24, 0.055, 0.042),
   soll={'A': {'knieR': (45, 2), 'ellbogenR': (90, 2), 'griffR': {'xyz': (None, None, 8), 'tol': 1}},
         'O': {'ellbogenR': (90, 2), 'griffR': {'xyz': (None, None, 38), 'tol': 3}},
         'Weg': {'ellbogenR': ('A', 'O', (0, 0, 0))}})


# ---------- #3303 Seitheben an der Maschine (Machine Side Lateral Raises) ----------
# Dieselbe Maschine und Bahn wie #3294 (Ellbogen 76 → 105 cm), oben länger gehalten. 3,6 s: 1,0 hoch, 0,6 halten,
# 2,0 senken.
lrm_mv('ex-machine-side-lateral-raises', 24, 14, 48, 'Rumpf.', 'Schwung.')


# ---------- #3304 Schulterblatt-Zusammenziehen für den mittleren Rücken ----------
# Bäuchlings auf der Schrägbank 30° (ics_body), zwei 10-kg-Kurzhanteln im Neutralgriff, Arme hängen gestreckt. Nur die
# Schulterblätter ziehen zusammen: Die Schultergelenke gehen 6 cm hoch und 3 cm nach hinten, die Hanteln steigen mit
# (32 → 38 cm). 3,0 s: 0,8 zusammenziehen, 0,8 halten, 1,4 lösen.
def mbs_pose(e):
    e = round(e, 4)
    p = heben(HP['ics_body'](30.0), [0.0, 0.035 * e, 0.06 * e])
    for sd, sx in (('L', 1), ('R', -1)):
        a = math.radians(3.0)
        p = srh_arm(p, sd, [sx * math.sin(a), 0.0, -math.cos(a)], [-sx * math.cos(a), 0.0, -math.sin(a)])
    return p


griffseite.FLAECHE['middle-back-shrug'] = csd_flaeche
_MBS, _MBS_KEYS = _updown(mbs_pose, 19, 19, 34)
mv('ex-middle-back-shrug', _MBS,
   ('Bäuchlings auf der Schrägbank 30°, Brust auf der Lehne, Kinn über der Oberkante, Füße breit am Boden hinter der Bank, '
    'Knie 20°; zwei 10-kg-Kurzhanteln im Neutralgriff, Arme hängen gestreckt, Schultern vorn unten.',
    {'O': 'Zusammenziehen: Schulterblätter zur Wirbelsäule, Schultern nach hinten oben, Arme bleiben gestreckt; Hanteln '
          '6 cm höher; halten.',
     'D65': 'Lösen, bis die Schultern wieder tief hängen.'},
    'Arme gestreckt, Brust auf der Lehne.', 'Ellbogen beugen.'),
   seq_of(_MBS_KEYS), {'cam': [-3.4, -0.9, 0.95], 'target': [0.0, -0.20, 0.62], 'lens': 32},
   props=HP['ics_props'](30)[:-1] + srh_db('L', 0.30, 0.085, 0.055) + srh_db('R', 0.30, 0.085, 0.055),
   soll={'A': {'ellbogenR': (0, 3), 'rumpf': (60, 4), 'griffR': {'xyz': (None, None, 32), 'tol': 2}},
         'O': {'ellbogenR': (0, 3), 'griffR': {'xyz': (None, None, 38), 'tol': 2}},
         'Weg': {'schulterR': ('A', 'O', (None, None, 6)), 'griffR': ('A', 'O', (None, None, 6))}})


# ---------- #3305 Einarmiges Seitheben auf der Schrägbank ----------
# Hantelbank quer zur Kamera (Lehne 45°, steigt nach links). Die Figur sitzt seitlich auf dem Sitz, Füße flach vor der Bank, und
# lehnt mit der linken Körperseite an der Lehne; die linke Hand stützt an deren Vorderkante. Der gestreckte rechte Arm hebt
# von vor dem rechten Oberschenkel, bis er senkrecht über der Schulter steht. 3,4 s: 1,2 hoch, 0,2 halten, 2,0 senken.
OIL_KIPP = 40.0                                # Rumpf aus der Senkrechten nach links: die Schulter ist breiter als die Hüfte
OIL_HUEFTE = (-0.075, 0.0, 0.61)
OIL_HALT = (0.27, -0.165, 0.69)                # linke Hand an der Vorderkante der Lehne
OIL_START = (-0.40, -0.24, -0.38)              # Armrichtung am Anfang


def oil_body():
    from ablauf_lib import ankle_to, body
    from lib import tilt
    p0 = body((0.0, 0.0, 1.0), 0.0)
    p = tilt(p0, gy=OIL_KIPP)
    k = tilt(p0, gy=OIL_KIPP - 18.0)
    p.update({n: k[n] for n in ('head',) if n in k})           # Kopf etwas aufgerichtet
    a, b = joint(p, 'thighL'), joint(p, 'thighR')
    p = dict(p, **{'d' + c: p['d' + c] + OIL_HUEFTE[i] - (a[i] + b[i]) / 2 for i, c in enumerate('xyz')})
    for sd, x in (('L', 0.10), ('R', -0.22)):
        p = ankle_to(p, sd, [x, -0.44, 0.088], pole=(0.25 if sd == 'L' else -0.25, -1.0, 0.6))
        p['foot' + sd] = dir_to('foot' + sd, [0.0, -math.cos(math.radians(8.5)), -math.sin(math.radians(8.5))])
    p = CA['arm_exact'](p, 'L', list(OIL_HALT), [0.3, -1.0, -0.2])
    return dict(srh_hand(p, 'L', oil_flaeche), faustL=0.5)


def oil_flaeche(h, sg, t=0.0):
    """Links liegt die Handfläche an der Vorderkante der Lehne (nach hinten); rechts unten zum Körper, oben zu den Füßen."""
    return srh_seitlich(h, sg) if sg > 0 else [0.0, 1.0, 0.0]


def oil_pose(e):
    n = math.sqrt(sum(c * c for c in OIL_START))
    d = dreh_weg([c / n for c in OIL_START], [0.0, 0.0, 1.0], round(e, 4))
    return srh_arm(oil_body(), 'R', d, srh_seitlich(d, 1))


def oil_bank():
    """Hantelbank um 90° gedreht: Die Lehne steigt nach links (+x)."""
    out = []
    for o in G.hantelbank(45.0, 0.0):
        o = dict(o)
        for k in ('loc', 'from', 'to', 'scale'):
            if isinstance(o.get(k), list):
                o[k] = [o[k][1], o[k][0], o[k][2]]
        if 'rot' in o:
            o['roty'] = -o.pop('rot')
        out.append(o)
    return out


griffseite.FLAECHE['one-arm-incline-lateral-raise'] = oil_flaeche
_OIL, _OIL_KEYS = _updown(oil_pose, 29, 5, 48)
mv('ex-one-arm-incline-lateral-raise', _OIL,
   ('Seitlich auf der Schrägbank (Lehne 45°), linke Körperseite an der Lehne, linke Hand an deren Vorderkante, Füße flach vor '
    'der Bank; rechter Arm gestreckt, 5-kg-Kurzhantel vor dem rechten Oberschenkel, Handfläche zum Körper.',
    {'O': 'Heben: rechter Arm im Bogen seitlich nach oben, bis er senkrecht über der Schulter steht; kurz halten.',
     'D72': 'Kontrolliert senken, bis die Hantel wieder vor dem Oberschenkel ist.'},
    'Lage an der Lehne.', 'Rumpf rollt mit.'),
   seq_of(_OIL_KEYS), {'cam': [-1.2, -3.4, 1.25], 'target': [0.0, -0.05, 0.85], 'lens': 32},
   props=oil_bank() + srh_db('R', 0.25, 0.06, 0.045),
   soll={'A': {'ellbogenR': (0, 3), 'griffR': {'xyz': (-28, 24, 72), 'tol': 2}},
         'O': {'ellbogenR': (0, 3), 'griffR': {'xyz': (13, 0, 172), 'tol': 2}}})


# ---------- #3306 Einarmiges Seitheben ----------
# Linke Seite 40 cm neben einem Pfosten, die linke Hand hält ihn auf Hüfthöhe (100 cm). Rechts eine 8-kg-Kurzhantel:
# Bahn wie #3270 (Ellbogen 15°, 15° vor der Körperebene, Griff 85 → 138 cm). 3,4 s: 1,0 hoch, 0,3 halten, 2,1 senken.
OSL_PFOSTEN = (0.60, -0.06)


def osl_pose(e):
    p = srh_stand()
    p = CA['arm_exact'](p, 'L', [OSL_PFOSTEN[0], OSL_PFOSTEN[1], 1.00], [0.4, 1.0, -0.4])
    return srh_hand(srh_schraeg(p, 'R', 8.0 + 75.0 * round(e, 4), DRA_VOR), 'R', schraeg_flaeche(DRA_VOR))


def osl_flaeche(h, sg, t=0.0):
    """Links: am Pfosten, Handfläche nach vorn, Daumen oben; rechts wie beim Seitheben."""
    return schraeg_flaeche(DRA_VOR)(h, sg) if sg > 0 else [0.0, -1.0, 0.0]


griffseite.FLAECHE['one-arm-side-laterals'] = osl_flaeche
_OSL, _OSL_KEYS = _updown(osl_pose, 24, 7, 51)
mv('ex-one-arm-side-laterals', _OSL,
   ('Stand hüftbreit, linke Seite 40 cm neben einem Pfosten, linke Hand hält ihn auf Hüfthöhe (100 cm); Rumpf aufrecht, '
    'rechter Arm hängt, 8-kg-Kurzhantel neben dem Oberschenkel, Ellbogen 15°, Handfläche zum Körper.',
    {'O': 'Heben: rechter Arm seitlich bis auf Schulterhöhe (Hantel 138 cm), Handfläche nach unten; kurz halten.',
     'D77': 'Kontrolliert senken, bis die Hantel wieder neben dem Oberschenkel hängt.'},
    'Rumpf aufrecht, keine Seitneigung.', 'Wegkippen vom Arm.'),
   seq_of(_OSL_KEYS), {'cam': [0.0, -3.7, 1.30], 'target': [0.0, 0.0, 0.98], 'lens': 32},
   props=aro_pfosten(*OSL_PFOSTEN) + srh_db('R', 0.30, 0.08, 0.05),
   soll={'A': {'griffR': {'xyz': (None, None, 85), 'tol': 2}, 'ellbogenR': (15, 2), 'griffL': {'xyz': (60, None, 100), 'tol': 1.5}},
         'O': {'griffR': {'xyz': (-76, None, 138), 'tol': 2}, 'griffL': {'xyz': (60, None, 100), 'tol': 1.5},
               'ellbogenR': (15, 2), 'rumpf': (0, 3)}})


# ---------- #3307 Reverse Fly am Butterfly-Gerät ----------
# Gerät und Bahn wie Butterfly Reverse (#3248): Sitz 45 cm, Schultern und Griffe auf 105 cm, Griffe von 15 cm auseinander
# waagrecht nach außen bis in die Schulterebene. 3,4 s: 1,0 öffnen, 0,4 halten, 2,0 zurück.
_PDR, _PDR_KEYS = _updown(brv_pose, 24, 10, 48)
mv('ex-pec-deck-rear-delt-fly', _PDR,
   ('Sitz verkehrt herum im Butterfly-Gerät (45 cm), Brust am Polster, Füße flach; Hände an den senkrechten Griffen im '
    'Neutralgriff vor der Brust, 15 cm auseinander auf Schulterhöhe (105 cm), Ellbogen 10°.',
    {'O': 'Öffnen: Arme waagrecht nach außen hinten bis in die Schulterebene, Schulterblätter zusammen; kurz halten.',
     'D72': 'Langsam zurück, bis die Griffe wieder vor der Brust stehen.'},
    'Brust am Polster, Ellbogenwinkel.',
    'Ellbogen beugen; Schultern zucken.'),
   seq_of(_PDR_KEYS),
   {'cam': [-2.35, 2.35, 1.80], 'target': [0.0, -0.30, 0.92], 'lens': 32},
   props=brv_maschine(),
   soll={'A': {'ellbogenR': (10, 5), 'rumpf': (0, 3), 'griffL': {'xyz': (7.5, None, 105), 'tol': 2}},
         'O': {'ellbogenR': (10, 6), 'rumpf': (0, 3), 'griffL': {'xyz': (77, None, 105), 'tol': 2}}})


# ---------- #3308 Power Partials ----------
# Stand hüftbreit, zwei 4-kg-Kurzhanteln, Arme schon seitlich auf Schulterhöhe (Ellbogen 10°, Griffe 144 cm). Schnelle kurze
# Bögen von 90 auf 160° (Griffe 201 cm, 75 cm auseinander) und zurück bis Schulterhöhe; die Handflächen drehen dabei von unten
# nach vorn. 1,2 s: 0,5 hoch, 0,7 zurück.
def ppa_flaeche(h, sg, t=0.0):
    import numpy as np
    w = math.degrees(math.acos(max(-1.0, min(1.0, -h[2]))))
    a = max(0.0, min(1.0, (w - 90.0) / 70.0)) * math.pi / 2
    return math.cos(a) * srh_seitlich(h, sg) + math.sin(a) * np.array([0.0, -1.0, 0.0])


def ppa_pose(e):
    p, w, k = srh_stand(), math.radians(90.0 + 70.0 * round(e, 4)), math.radians(10.0)
    l1, l2 = CX['_blen']('upperarmL'), CX['_blen']('forearmL') + 0.45 * CX['_blen']('handL')
    vor = math.atan2(l2 * math.sin(k), l1 + l2 * math.cos(k))     # Oberarm so weit hinter, Unterarm vor der Linie zum Griff
    for sd, sx in (('L', 1), ('R', -1)):
        def dreh(a):
            return [sx * math.cos(a) * math.sin(w), -math.sin(a), -math.cos(a) * math.cos(w)]
        p.update({'upperarm' + sd: dir_to('upperarm' + sd, dreh(-vor)), 'forearm' + sd: dir_to('forearm' + sd, dreh(k - vor)),
                  'hand' + sd: dir_to('hand' + sd, dreh(k - vor))})
        p = srh_hand(p, sd, ppa_flaeche)
    return p


_PPA, _PPA_KEYS = _updown(ppa_pose, 12, 0, 17)
griffseite.FLAECHE['power-partials'] = ppa_flaeche
mv('ex-power-partials', _PPA,
   ('Stand, Füße hüftbreit, Knie locker, Rumpf aufrecht, Schultern unten; Arme seitlich auf Schulterhöhe gehoben (Hanteln '
    '144 cm), Ellbogen 10° gebeugt, Handflächen nach unten; zwei 4-kg-Kurzhanteln.',
    {'O': 'Schnell hoch: Arme seitlich weiter bis 160°, Hanteln über Kopfhöhe (201 cm), Handflächen nach vorn.',
     'D14': 'Zurück bis Schulterhöhe, nicht tiefer; ohne Pause weiter.'},
    'Rumpf, Knie.',
    'Hohlkreuz.'),
   seq_of(_PPA_KEYS), {'cam': [0.0, -4.1, 1.40], 'target': [0.0, 0.0, 1.05], 'lens': 32},
   props=srh_db('L', 0.26, 0.06, 0.042) + srh_db('R', 0.26, 0.06, 0.042),
   soll={'A': {'griffR': {'xyz': (-77, None, 144), 'tol': 3}, 'griffL': {'xyz': (77, None, 144), 'tol': 3},
               'ellbogenR': (10, 2), 'rumpf': (0, 3)},
         'O': {'griffR': {'xyz': (-37, None, 201), 'tol': 3}, 'griffL': {'xyz': (37, None, 201), 'tol': 3},
               'ellbogenR': (10, 2), 'rumpf': (0, 3)}})


# ---------- #3309 Schulterblatt-Retraktion in Bauchlage ----------
# Bauchlage auf der Matte (Kopf nach vorn, −y), Stirn auf einem gefalteten Handtuch, Zehen aufgestellt. Arme gestreckt 90° zur
# Seite, Daumen oben (Handflächen zum Kopf), Handkanten am Boden. Die Schulterblätter ziehen zusammen und heben die
# Schultergelenke 3 cm, die gestreckten Arme steigen mit, bis die Hände 10 cm höher sind (Griffmitte 5 → 15 cm). 5,0 s: 1,0 heben,
# 3,0 halten, 1,0 ablegen.
def psr_flaeche(h, sg, t=0.0):
    return [0.0, -1.0, 0.0]


def psr_body():
    from lib import tilt
    p = CX['body']((0.0, 0.0, 0.9), 0.0, head=-8.0)
    p['neck'] = -30.0                             # Helm liegt mit der Stirn auf dem Handtuch
    for sd, sx in (('L', 1), ('R', -1)):
        for b in ('thigh', 'shin'):
            p[b + sd] = dir_to(b + sd, [sx * 0.03, 0.0, -1.0])
    p = dict(tilt(p, gx=90), dx=0.0, dy=0.0, dz=0.0)
    p['dz'] = round(0.11 - joint(p, 'thighR')[2], 4)
    for sd in 'LR':
        p['foot' + sd] = dir_to('foot' + sd, [0.0, math.cos(math.radians(31.0)), -math.sin(math.radians(31.0))])
    return p


def psr_pose(e):
    e = round(e, 4)
    p = heben(psr_body(), [0.0, 0.0, 0.03 * e])
    for sd, sx in (('L', 1), ('R', -1)):
        z = joint(p, 'upperarm' + sd)[2]
        r = CA['_arm_len'](sd)
        s = (0.052 + 0.10 * e - z) / r
        p = srh_arm(p, sd, [sx * math.sqrt(1.0 - s * s), 0.0, s], psr_flaeche(None, 0))
    return p


_PSR, _PSR_KEYS = _updown(psr_pose, 24, 72, 24)
griffseite.FLAECHE['prone-scapular-retraction-arms-at-side'] = psr_flaeche
mv('ex-prone-scapular-retraction-arms-at-side', _PSR,
   ('Bauchlage auf der Matte, Stirn auf einem Handtuch; Arme gestreckt 90° zur Seite, Daumen oben, Handkanten am Boden.',
    {'O': 'Heben: Schulterblätter zusammenziehen, die gestreckten Arme 10 cm vom Boden heben.',
     'O2': '3 s halten.',
     'D111': 'Langsam ablegen.'},
    'Stirn, Beine.',
    'Kopf hebt.'),
   seq_of(_PSR_KEYS),
   {'cam': [-1.3, -2.9, 1.50], 'target': [0.0, 0.05, 0.10], 'lens': 32},
   props=[G.matte((0.0, 0.15), laengs='y'), G.quader(-0.12, 0.12, -0.66, -0.46, 0.0, 0.03, '#D8DCE4')],
   soll={'A': {'ellbogenR': (2, 3), 'griffR': {'xyz': (-77, None, 5), 'tol': 2}, 'griffL': {'xyz': (77, None, 5), 'tol': 2}},
         'O': {'ellbogenR': (2, 3), 'griffR': {'xyz': (None, None, 15), 'tol': 1.5},
               'griffL': {'xyz': (None, None, 15), 'tol': 1.5}}})


# ---------- #3310 Reverse Butterfly an der Maschine ----------
# Gerät, Lage und Bahn wie #3248 (brv_maschine, brv_pose): waagrechte Viertelkreise der Griffe um die Schultern.
_RDM, _RDM_KEYS = _updown(brv_pose, 24, 10, 48)
mv('ex-rear-delt-machine-fly', _RDM,
   ('Sitz verkehrt herum im Butterfly-Gerät (45 cm), Brust am Polster, Füße flach; Hände an den senkrechten Griffen vor '
    'der Brust 15 cm auseinander auf Schulterhöhe (105 cm), Ellbogen 10°.',
    {'O': 'Öffnen: Arme waagrecht nach außen hinten bis in die Schulterebene, Schulterblätter zusammen; kurz halten.',
     'D72': 'Langsam zurück, bis die Griffe wieder vor der Brust stehen.'},
    'Brust am Polster.',
    'Ellbogen beugen.'),
   seq_of(_RDM_KEYS),
   {'cam': [-2.35, 2.35, 1.80], 'target': [0.0, -0.30, 0.92], 'lens': 32},
   props=brv_maschine(),
   soll={'A': {'ellbogenR': (10, 5), 'rumpf': (0, 3), 'griffL': {'xyz': (7.5, None, 105), 'tol': 2}},
         'O': {'ellbogenR': (10, 6), 'rumpf': (0, 3), 'griffL': {'xyz': (77, None, 105), 'tol': 2}}})


# ---------- #3311 Heben für die hintere Schulter ----------
# Sitz am Bankende (44 cm) wie #3245, aber der Rumpf nur 45° vor (Schultergelenke 86 cm), Füße zusammen, 8 cm vor den Knien. Zwei
# 6-kg-Kurzhanteln im Neutralgriff hängen neben den Unterschenkeln (Griffe 27 cm), Ellbogen 15°; Viertelkreis seitlich um die
# Schultern bis auf Schulterhöhe. 4,4 s: 1,0 heben, 2,0 halten, 1,4 senken.
def rdr_body():
    p = CX['body']((0.0, 0.0, 0.53), 44.5, head=25.0)
    lt, ls, vor = CX['_blen']('thighL'), CX['_blen']('shinL'), 0.08
    zk = 0.088 + math.sqrt(ls * ls - vor ** 2)
    for sd, sx in (('L', 1), ('R', -1)):
        dz = zk - joint(p, 'thigh' + sd)[2]
        p['thigh' + sd] = dir_to('thigh' + sd, [0.0, -math.sqrt(lt * lt - dz * dz), dz])
        p['shin' + sd] = dir_to('shin' + sd, [-sx * 0.01, -vor, 0.088 - zk])
        p['foot' + sd] = dir_to('foot' + sd, [0.0, -math.cos(math.radians(8.5)), -math.sin(math.radians(8.5))])
    return p


_RDR, _RDR_KEYS = _updown(lambda e: srh_vorgebeugt(rdr_body(), 7.0, 88.0, e), 24, 48, 34)
griffseite.FLAECHE['rear-delt-raises'] = srh_seitlich
mv('ex-rear-delt-raises', _RDR,
   ('Sitz am Ende der Flachbank, Füße zusammen; Oberkörper 45° vor, Rücken gerade; zwei 6-kg-Kurzhanteln im Neutralgriff '
    'hängen neben den Unterschenkeln (27 cm), Ellbogen 15°.',
    {'O': 'Heben: Arme seitlich im Viertelkreis bis auf Schulterhöhe (86 cm), Schulterblätter zusammen, Handflächen nach '
          'unten.',
     'O2': '2 s halten.',
     'D99': 'Langsam senken, bis die Arme wieder hängen.'},
    'Rumpf.',
    'Schwung.'),
   seq_of(_RDR_KEYS),
   {'cam': [-1.0, -3.2, 0.90], 'target': [0.0, -0.20, 0.62], 'lens': 32},
   props=G.flachbank(0.0, 0.46) + srh_db('L', 0.27, 0.07, 0.05) + srh_db('R', 0.27, 0.07, 0.05),
   soll={'A': {'rumpf': (45, 3), 'ellbogenR': (15, 2), 'griffR': {'xyz': (None, None, 27), 'tol': 2}},
         'O': {'rumpf': (45, 3), 'ellbogenR': (15, 2), 'griffR': {'xyz': (None, None, 86), 'tol': 3},
               'griffL': {'xyz': (None, None, 86), 'tol': 3}}})


# ---------- #3312 Hintere Schulter Fliegende ----------
# Stand hüftbreit, Knie 20°, Rumpf 75° vor (Schultergelenke 100 cm, Hüfte 89 cm), zwei 6-kg-Kurzhanteln im Neutralgriff. Die Arme
# hängen (Griffe 40 cm) und heben mit 15° gebeugten Ellbogen im Viertelkreis seitlich bis auf Schulterhöhe. 3,4 s: 1,0 heben,
# 0,4 halten, 2,0 senken.
_RFL, _RFL_KEYS = _updown(
    lambda e: srh_vorgebeugt(OL['lb_body'](20.0, 72.5, 0.24, x=0.125, out=5.0), 2.0, 88.0, e), 24, 10, 48)
griffseite.FLAECHE['rearfly'] = srh_seitlich
mv('ex-rearfly', _RFL,
   ('Stand hüftbreit, Knie 20°, Oberkörper 75° vor, Rücken gerade; zwei 6-kg-Kurzhanteln im Neutralgriff, Arme hängen unter '
    'den Schultern (Griffe 40 cm), Ellbogen 15° gebeugt.',
    {'O': 'Heben: Arme seitlich im Viertelkreis bis auf Schulterhöhe (100 cm), Schulterblätter zusammen, Handflächen nach '
          'unten; kurz halten.',
     'D72': 'Langsam senken, bis die Arme wieder hängen.'},
    'Rumpfwinkel.',
    'Aufrichten.'),
   seq_of(_RFL_KEYS), {'cam': [-1.0, -3.2, 0.95], 'target': [0.0, -0.05, 0.70], 'lens': 32},
   props=srh_db('L', 0.27, 0.07, 0.05) + srh_db('R', 0.27, 0.07, 0.05),
   soll={'A': {'knieR': (20, 2), 'rumpf': (75, 3), 'ellbogenR': (15, 2), 'griffR': {'xyz': (None, None, 40), 'tol': 2}},
         'O': {'rumpf': (75, 3), 'ellbogenR': (15, 2), 'griffR': {'xyz': (None, None, 99), 'tol': 3},
               'griffL': {'xyz': (None, None, 99), 'tol': 3}}})


# ---------- #3313 Reverse Fly stehend ----------
# Wie #3253, aber Rollen auf Brusthöhe (130 cm), 50 cm vor der Schulterlinie: Die gekreuzten Seile steigen leicht zu den
# Händen an, die Arme bleiben auf Schulterhöhe (141 cm).
griffseite.FLAECHE['reverse-fly-standing'] = griffseite.FLAECHE['cable-rear-delt-fly']
_RFS, _RFS_KEYS = _updown(crf_pose, 24, 10, 48)
mv('ex-reverse-fly-standing', _RFS,
   ('Stand mittig zwischen zwei Kabeltürmen, Füße hüftbreit, Knie locker, Rumpf aufrecht; Rollen auf Brusthöhe (130 cm), '
    '50 cm vor der Schulterlinie. Linke Hand am rechten Seil, rechte am linken, Einhandgriffe, Daumen oben; Arme '
    'waagrecht vor der Brust gekreuzt, Ellbogen 10°.',
    {'O': 'Öffnen: Arme waagrecht nach außen in ein T, Schulterblätter zusammen; kurz halten.',
     'D74': 'Langsam zurück, bis die Hände wieder gekreuzt sind.'},
    'Rumpf, Ellbogen 10°.', 'Ellbogen beugen.'),
   seq_of(_RFS_KEYS), {'cam': [-1.9, 2.3, 2.20], 'target': [0.0, -0.10, 1.10], 'lens': 30},
   props=kreuz_props(crf_pose(0.0), (1.31, 1.29), CRF_ROLLE_Y),
   soll={'A': {'ellbogenR': (10, 2), 'ellbogenL': (10, 2), 'rumpf': (0, 3)},
         'O': {'ellbogenR': (10, 2), 'griffR': {'xyz': (None, None, 141), 'tol': 3}, 'griffL': {'xyz': (None, None, 141), 'tol': 3}}})


# ---------- #3314 Reverse Flys mit Außenrotation ----------
# Stand hüftbreit, Knie 20°, Rumpf 75° vor, zwei 4-kg-Kurzhanteln. Heben wie #3245 (Ellbogen 15°) bis auf Schulterhöhe, dort
# drehen die ganzen Arme 90° nach außen: Die Daumen gehen von vorn nach oben, die Handflächen vom Boden nach vorn. 3,6 s:
# 1,0 heben, 0,6 drehen, 0,5 zurückdrehen, 1,5 senken.
RFX_W0, RFX_W1, RFX_ELL = 3.0, 88.0, 15.0


def rfx_body():
    return OL['lb_body'](20.0, 72.0, 0.26, x=0.125, out=5.0, head=60.0)


def rfx_flaeche(r):
    """Handfläche für den Drehwinkel r (Grad): 0 wie beim Seitheben, 90 nach vorn (Daumen oben)."""
    def f(h, sg, t=0.0):
        import numpy as np
        a = math.radians(r)
        return math.cos(a) * srh_seitlich(h, sg) + math.sin(a) * np.array([0, -1.0, 0])
    return f


def rfx_pose(e, r):
    """e = 0 Arme hängen, 1 waagrecht; r = Außenrotation in Grad (der Ellbogen dreht von oben nach hinten)."""
    if not r:
        return srh_vorgebeugt(rfx_body(), RFX_W0, RFX_W1, e, RFX_ELL)
    p, w, b = HP['retract'](rfx_body(), 8.0), math.radians(RFX_W1), math.radians(r)
    for sd, sx in (('L', 1), ('R', -1)):
        l1, l2 = CX['_blen']('upperarm' + sd), CX['_blen']('forearm' + sd) + 0.45 * CX['_blen']('hand' + sd)
        n = math.sqrt(l1 * l1 + l2 * l2 + 2 * l1 * l2 * math.cos(math.radians(RFX_ELL)))
        S = joint(p, 'upperarm' + sd)
        p = CA['arm_exact'](p, sd, [S[0] + sx * n * math.sin(w), S[1], S[2] - n * math.cos(w)],
                            [sx * math.cos(w) * math.cos(b), math.sin(b), math.sin(w) * math.cos(b)])
        p = srh_hand(p, sd, rfx_flaeche(r))
    return p


def rfx_keys():
    def k(f, n):
        return 0.5 - 0.5 * math.cos(math.pi * f / n)
    plan = [(f, 'A' if f == 0 else 'U%d' % f, k(f, 24), 0.0) for f in range(0, 24, 4)] + [(24, 'O', 1.0, 0.0)]
    plan += [(24 + f, 'R%d' % f, 1.0, 90.0 * k(f, 14)) for f in range(2, 14, 2)] + [(38, 'V', 1.0, 90.0)]
    plan += [(38 + f, 'Z%d' % f, 1.0, 90.0 * (1.0 - k(f, 13))) for f in range(2, 13, 2)] + [(51, 'P', 1.0, 0.0)]
    plan += [(51 + f, 'D%d' % f, 1.0 - k(f, 36), 0.0) for f in range(5, 33, 5)]
    return timed([(f, n, rfx_pose(e, r)) for f, n, e, r in plan], 87), [r for *_, r in plan]


(_RFX, _RFX_KEYS), RFX_R = rfx_keys()
griffseite.FLAECHE['reverse-flyes-with-external-rotation'] = lambda h, sg, t: rfx_flaeche(
    RFX_R[min(len(RFX_R) - 1, round(t * len(RFX_R)))])(h, sg)
mv('ex-reverse-flyes-with-external-rotation', _RFX,
   ('Stand hüftbreit, Knie 20°, Oberkörper 75° vor; zwei 4-kg-Kurzhanteln, Arme hängen mit 15° gebeugten Ellbogen, '
    'Handflächen zueinander.',
    {'O': 'Heben: Arme seitlich im Viertelkreis bis auf Schulterhöhe, Schulterblätter zusammen, Handflächen zum Boden, '
          'Daumen nach vorn.',
     'V': 'Drehen: Arme drehen auf der Stelle 90° nach außen, bis die Daumen zur Decke und die Handflächen nach vorn zeigen.',
     'P': 'Zurückdrehen, Handflächen wieder zum Boden.',
     'D81': 'Langsam senken, bis die Arme wieder hängen.'},
    'Rumpf, Ellbogenwinkel.',
    'Schwung.'),
   seq_of(_RFX_KEYS),
   {'cam': [-1.0, -3.3, 1.20], 'target': [0.0, -0.25, 0.65], 'lens': 32},
   props=srh_db('L', 0.25, 0.065, 0.045) + srh_db('R', 0.25, 0.065, 0.045),
   soll={'A': {'knieR': (20, 2), 'rumpf': (75, 3), 'ellbogenR': (15, 2)},
         'O': {'rumpf': (75, 3), 'ellbogenR': (15, 2)}, 'V': {'rumpf': (75, 3), 'ellbogenR': (15, 2)}})


# ---------- #3315 Reverse Flys an der Maschine ----------
# Gerät und Bewegung wie #3248 (brv_pose, brv_maschine).
_RMF, _RMF_KEYS = _updown(brv_pose, 24, 10, 48)
mv('ex-reverse-machine-flyes', _RMF,
   ('Sitz verkehrt herum im Butterfly-Gerät (45 cm), Brust am Polster, Füße flach; Hände an den senkrechten Griffen vor '
    'der Brust 15 cm auseinander auf Schulterhöhe (105 cm), Arme fast gestreckt (Ellbogen 10°).',
    {'O': 'Öffnen: Arme im waagrechten Bogen nach außen hinten, bis sie seitlich auf Höhe des Körpers sind, '
          'Schulterblätter zusammen; kurz halten.',
     'D72': 'Langsam zurück, bis die Griffe wieder vor der Brust stehen.'},
    'Brust am Polster.',
    'Ellbogen beugen.'),
   seq_of(_RMF_KEYS),
   {'cam': [-2.35, 2.35, 1.80], 'target': [0.0, -0.30, 0.92], 'lens': 32},
   props=brv_maschine(),
   soll={'A': {'ellbogenR': (10, 5), 'rumpf': (0, 3), 'griffL': {'xyz': (7.5, None, 105), 'tol': 2}},
         'O': {'ellbogenR': (10, 6), 'rumpf': (0, 3), 'griffL': {'xyz': (77, None, 105), 'tol': 2}}})


# ---------- #3316 Umgekehrter Schnee-Engel ----------
# Bauchlage auf der Matte (wie #2581 Superman, Beine lang). Die gestreckten Arme heben vor dem Kopf 8 cm ab, schwenken in dieser
# Höhe seitlich im Halbkreis bis neben die Hüfte und zurück; die Handflächen drehen dabei vom Boden über die Fußrichtung
# zur Decke. 4,0 s: 0,4 abheben, 1,6 hin, 1,6 zurück, 0,4 ablegen.
RSA_LIEGE = _load('ablauf_hinge')['sup_pose'](0.0, 0.0, 0.0, 0.0)
RSA_LIEGE['dz'] += 0.033                          # der Helm liegt gerade auf, die Handhöhen gelten so ab der Matte
RSA_AZ0, RSA_AZ1, RSA_BODEN, RSA_HUB = 5.0, 163.0, 0.035, 0.08


def rsa_pose(u, hub):
    """u = 0 Arme vor dem Kopf, 1 neben der Hüfte; hub = 0 auf der Matte, 1 in 8 cm Höhe (Handmitte)."""
    import numpy as np
    p, a = dict(RSA_LIEGE), math.radians(RSA_AZ0 + (RSA_AZ1 - RSA_AZ0) * u)
    r = math.pi * u
    for sd, sx in (('L', 1), ('R', -1)):
        S = joint(p, 'upperarm' + sd)
        n = CX['_blen']('upperarm' + sd) + CX['_blen']('forearm' + sd) + 0.45 * CX['_blen']('hand' + sd)
        dz = (RSA_BODEN + RSA_HUB * hub - S[2]) / n
        k = math.sqrt(1.0 - dz * dz)
        d = [sx * k * math.sin(a), -k * math.cos(a), dz]
        fuss = np.array([sx * math.cos(a), math.sin(a), 0.0])         # quer zum Arm, zu den Füßen hin
        p = srh_arm(p, sd, d, math.cos(r) * np.array([0, 0, -1.0]) + math.sin(r) * fuss)
    return p


def rsa_flaeche(h, sg, t=0.0):
    """Handfläche aus der Armrichtung: vor dem Kopf nach unten, seitlich zu den Füßen, neben der Hüfte nach oben."""
    a = math.degrees(math.acos(max(-1.0, min(1.0, -h[1] / math.hypot(h[0], h[1])))))
    r = math.pi * max(0.0, min(1.0, (a - RSA_AZ0) / (RSA_AZ1 - RSA_AZ0)))
    c = math.radians(a)
    return [-sg * math.cos(c) * math.sin(r), math.sin(c) * math.sin(r), -math.cos(r)]


def rsa_keys():
    def k(f, n):
        return 0.5 - 0.5 * math.cos(math.pi * f / n)
    plan = [(0, 'A', 0.0, 0.0), (5, 'U5', 0.0, 0.5), (10, 'H', 0.0, 1.0)]
    plan += [(10 + f, 'B%d' % f, k(f, 38), 1.0) for f in range(4, 37, 4)] + [(48, 'O', 1.0, 1.0)]
    plan += [(48 + f, 'Z%d' % f, 1.0 - k(f, 38), 1.0) for f in range(4, 37, 4)] + [(86, 'V', 0.0, 1.0)]
    plan += [(91, 'D91', 0.0, 0.5)]
    return timed([(f, n, rsa_pose(u, h)) for f, n, u, h in plan], 96)


_RSA, _RSA_KEYS = rsa_keys()
griffseite.FLAECHE['reverse-snow-angel'] = rsa_flaeche
mv('ex-reverse-snow-angel', _RSA,
   ('Bauchlage auf der Matte, Stirn knapp über der Matte, Beine lang; Arme gestreckt vor dem Kopf auf der Matte, '
    'Handflächen unten.',
    {'H': 'Abheben: Arme gestreckt 8 cm über die Matte heben.',
     'O': 'Bogen: Arme schwenken in dieser Höhe seitlich bis neben die Hüfte, die Handflächen drehen nach oben.',
     'V': 'Im selben Bogen zurück bis vor den Kopf, Handflächen drehen nach unten.',
     'D91': 'Arme ablegen.'},
    'Beine, Kopf, Rumpf.',
    'Arme berühren während des Bogens den Boden.'),
   seq_of(_RSA_KEYS),
   {'cam': [-1.1, -0.2, 2.0], 'target': [0.0, -0.15, 0.10], 'lens': 26},
   props=[G.matte((0.0, -0.20), laengs='y')], ground='floor',
   soll={'A': {'ellbogenR': (0, 3), 'griffR': {'xyz': (None, None, 3.5), 'tol': 2}},
         'H': {'ellbogenR': (0, 3), 'griffR': {'xyz': (None, None, 11.5), 'tol': 2}},
         'O': {'ellbogenR': (0, 3), 'griffR': {'xyz': (None, None, 11.5), 'tol': 2}}})


# ---------- #3317 Heben für die hintere Schulter sitzend vorgebeugt ----------
# Bewegung wie #3245 (blr_body: Sitz am Bankende, Rumpf 70° vor).
_SBR, _SBR_KEYS = _updown(lambda e: srh_vorgebeugt(blr_body(), 5.0, 88.0, e), 24, 10, 48)
griffseite.FLAECHE['seated-bent-over-rear-delt-raise'] = srh_seitlich
mv('ex-seated-bent-over-rear-delt-raise', _SBR,
   ('Sitz am Ende der Flachbank, Füße zusammen, Oberkörper 70° vor, Brust dicht über den Oberschenkeln; zwei '
    '6-kg-Kurzhanteln im Neutralgriff, Arme hängen hinter den Waden (Griffe 9 cm über dem Boden), Ellbogen 15°.',
    {'O': 'Heben: Arme seitlich im Viertelkreis bis waagrecht auf Schulterhöhe, Schulterblätter zusammen, Handflächen '
          'nach unten; kurz halten.',
     'D72': 'Langsam senken, bis die Arme wieder hängen.'},
    'Rumpf auf den Oberschenkeln, Ellbogenwinkel.',
    'Aufrichten.'),
   seq_of(_SBR_KEYS),
   {'cam': [-1.0, -3.0, 0.95], 'target': [0.0, -0.25, 0.48], 'lens': 34},
   props=G.flachbank(0.0, 0.46) + srh_db('L', 0.27, 0.07, 0.05) + srh_db('R', 0.27, 0.07, 0.05),
   soll={'A': {'rumpf': (70, 3), 'ellbogenR': (15, 2), 'griffR': {'xyz': (None, None, 9), 'tol': 2}},
         'O': {'rumpf': (70, 3), 'ellbogenR': (15, 2), 'griffR': {'xyz': (None, None, 70), 'tol': 3}}})


# ---------- #3318 Schulterzucken sitzend am Kabelzug für den mittleren Trapez ----------
# Ruderzug (rz_body, Rumpf senkrecht, Knie 20°), V-Griff im Neutralgriff 68 cm hoch. Die Arme bleiben gestreckt: Die
# Schultergelenke gehen waagrecht 8 cm nach hinten (von 4 cm vor bis 4 cm hinter die Ruhelage), der Griff wandert um
# dieselben 8 cm mit (SOLL misst den Rumpf bis zu den Schultergelenken, daher bis 5°). 3,0 s: 0,8 zurück, 0,8 halten, 1,4 vor.
SMT_WEG = 0.08


def smt_pose(e):
    p = heben(HP['rz_body'](0.0), [0.0, SMT_WEG * (round(e, 4) - 0.5), 0.0])
    for sd, sx in (('L', 1), ('R', -1)):
        S, L = joint(p, 'upperarm' + sd), CA['_arm_len'](sd) - 1e-4
        y = S[1] - math.sqrt(L * L - (S[2] - HP['CR_Z']) ** 2 - (abs(S[0]) - 0.075) ** 2)
        p = CA['arm_exact'](p, sd, [sx * 0.075, y, HP['CR_Z']], [sx * 0.25, 1.0, -0.3])
    return HP['vgrip_at'](p)


_SMT, _SMT_KEYS = _updown(smt_pose, 19, 19, 34)
mv('ex-seated-cable-mid-trap-shrug', _SMT,
   ('Ruderzug sitzend mit V-Griff; Fußballen an den Platten, Knie 20°, Rumpf senkrecht; Arme gestreckt, Hände im '
    'Neutralgriff 68 cm hoch, Schultern vorn gelöst.',
    {'O': 'Zurück: Schultern waagrecht 8 cm nach hinten, Schulterblätter zusammen; die Arme bleiben gestreckt, der Griff '
          'kommt 8 cm zum Körper; halten.',
     'D65': 'Langsam vor, bis die Schultern wieder vorn gelöst sind.'},
    'Arme gestreckt, Rumpf aufrecht.',
    'Ellbogen beugen; Rumpf lehnt zurück.'),
   seq_of(_SMT_KEYS),
   {'cam': [-3.0, 0.0, 1.00], 'target': [0.0, -0.35, 0.65], 'lens': 32},
   props=HP['rz_props'](_SMT['A'], 'p:VC', [_SMT['A'][k] for k in ('VCx', 'VCy', 'VCz')]) + HP['vgrip_props'](),
   soll={'A': {'rumpf': (0, 5), 'knieR': (20, 4), 'ellbogenR': (0, 4), 'griffR': {'xyz': (-7.5, None, 68), 'tol': 1}},
         'O': {'rumpf': (0, 5), 'knieR': (20, 4), 'ellbogenR': (0, 4), 'griffR': {'xyz': (-7.5, None, 68), 'tol': 1}},
         'Weg': {'griffR': ('A', 'O', (0, -8, 0))}})


# ---------- #3319 Seitheben sitzend ----------
# Bahn wie #3298 (srh_schraeg, 15° vor der Körperebene, Ellbogen 15°, lat_flaeche), aufrecht am Bankende: Hüftgelenke
# 53 cm, Schienbeine senkrecht, Füße flach. Griffe 44 cm neben der Bank → 96 cm auf Schulterhöhe.
def ssl_body():
    p = CX['body']((0.0, 0.0, 0.53), 0.0)
    lt, zk = CX['_blen']('thighL'), 0.088 + CX['_blen']('shinL')
    for sd, sx in (('L', 1), ('R', -1)):
        dz = zk - joint(p, 'thigh' + sd)[2]
        dx = sx * 0.03
        p['thigh' + sd] = dir_to('thigh' + sd, [dx, -math.sqrt(lt * lt - dz * dz - dx * dx), dz])
        p['shin' + sd] = dir_to('shin' + sd, [0.0, 0.0, -1.0])
        p['foot' + sd] = dir_to('foot' + sd, [0.0, -math.cos(math.radians(8.5)), -math.sin(math.radians(8.5))])
    return p


def ssl_pose(e):
    p, w = ssl_body(), 8.0 + 75.0 * round(e, 4)
    for sd in 'LR':
        p = srh_hand(srh_schraeg(p, sd, w, DRA_VOR), sd, lat_flaeche)
    return p


_SSL, _SSL_KEYS = _updown(ssl_pose, 24, 7, 51)
griffseite.FLAECHE['seated-side-lateral-raise'] = lat_flaeche
mv('ex-seated-side-lateral-raise', _SSL,
   ('Sitz am Ende der Flachbank, Füße flach hüftbreit, Rumpf aufrecht, Schultern unten; zwei 8-kg-Kurzhanteln hängen '
    'neben der Bank, Ellbogen 15° gebeugt, Handflächen zum Körper.',
    {'O': 'Heben: beide Arme gleichzeitig seitlich, 15° vor der Körperebene, bis auf Schulterhöhe; Ellbogen etwas über '
          'den Händen, kleiner Finger etwas höher als der Daumen; kurz halten.',
     'D77': 'Kontrolliert senken, bis die Hanteln wieder neben der Bank hängen.'},
    'Rumpf aufrecht, Schultern unten.',
    'Schwung aus dem Rumpf.'),
   seq_of(_SSL_KEYS), {'cam': [0.0, -3.4, 1.00], 'target': [0.0, 0.0, 0.66], 'lens': 32},
   props=G.flachbank(0.0, 0.46) + srh_db('L', 0.30, 0.08, 0.05) + srh_db('R', 0.30, 0.08, 0.05),
   soll={'A': {'rumpf': (0, 3), 'ellbogenR': (15, 2), 'griffR': {'xyz': (None, None, 44), 'tol': 2}},
         'O': {'rumpf': (0, 3), 'ellbogenR': (15, 2), 'griffR': {'xyz': (-76, None, 96), 'tol': 2},
               'griffL': {'xyz': (76, None, 96), 'tol': 2}}})


# ---------- #3320 Schulter-Außenrotation am Kabelzug ----------
# Dieselbe Bewegung wie #3275 (aro_pose, erk_props): Griff im Neutralgriff auf 115 cm, Schwenk 80° nach rechts außen.
_SEC, _SEC_KEYS = _updown(aro_pose, 24, 10, 43)
mv('ex-shoulder-external-rotation-cable', _SEC,
   ('Stand hüftbreit, linke Seite 50 cm neben dem Kabelturm, Rolle auf Unterarmhöhe (115 cm); Einhandgriff in der '
    'rechten Hand (Daumen oben) vor dem Bauch, Ellbogen 90° an den Rippen, gerolltes Handtuch dazwischen.',
    {'O': 'Nach außen: Oberarm dreht 80° nach außen, der Unterarm schwenkt waagrecht vom Bauch weg nach rechts außen, '
          'Ellbogen bleibt an den Rippen; kurz halten.',
     'D67': 'Langsam zurück, bis der Griff wieder vor dem Bauch ist.'},
    'Ellbogen an den Rippen, Rumpf.',
    'Ellbogen löst sich; Rumpf dreht mit.'),
   seq_of(_SEC_KEYS),
   {'cam': [-1.05, -3.0, 1.80], 'target': [0.18, -0.05, 1.00], 'lens': 32},
   props=erk_props(),
   soll={'A': {'ellbogenR': (90, 5), 'rumpf': (0, 3), 'griffR': {'xyz': (3, 19, 115), 'tol': 3}},
         'O': {'ellbogenR': (90, 5), 'rumpf': (0, 3), 'griffR': {'xyz': (-37, 26, 115), 'tol': 3}}})


# ---------- #3321 Schulter-Außenrotation mit Kurzhantel ----------
# Dieselbe Bewegung wie #3268: linke Seitlage auf der Matte, 3-kg-Kurzhantel in der oberen Hand, Oberarm dreht 80° nach
# außen, Hantel 8 → 48 cm.
griffseite.FLAECHE['shoulder-external-rotation-with-dumbbell'] = griffseite.FLAECHE['dumbbell-lying-supination']
_SED, _SED_KEYS = _updown(dls_pose, 24, 10, 48)
mv('ex-shoulder-external-rotation-with-dumbbell', _SED,
   ('Linke Seitlage auf der Matte, Kopf auf dem gestreckten linken Arm, Knie 45° gebeugt, Beine übereinander; rechter '
    'Oberarm liegt an der Seite (Handtuch zwischen Ellbogen und Rippen), Ellbogen 90°, Unterarm vor dem Bauch, '
    '3-kg-Kurzhantel 8 cm über der Matte.',
    {'O': 'Heben: Oberarm dreht 80° nach außen, die Hantel läuft im Bogen um den Ellbogen nach vorn oben, bis der '
          'Unterarm 35° über der Waagrechten steht (48 cm); kurz halten.',
     'D72': 'Langsam senken, bis der Unterarm wieder vor dem Bauch ist.'},
    'Ellbogen an der Seite, Rumpf rollt nicht nach hinten.',
    'Rumpf dreht auf; Ellbogen hebt ab.'),
   seq_of(_SED_KEYS),
   {'cam': [1.0, -2.6, 1.15], 'target': [0.0, -0.10, 0.22], 'lens': 32},
   props=[G.matte((-0.1, -0.12))] + dls_tuch() + srh_db('R', 0.24, 0.055, 0.042),
   soll={'A': {'knieR': (45, 2), 'ellbogenR': (90, 2), 'griffR': {'xyz': (None, None, 8), 'tol': 1}},
         'O': {'ellbogenR': (90, 2), 'griffR': {'xyz': (None, None, 48), 'tol': 2}},
         'Weg': {'ellbogenR': ('A', 'O', (0, 0, 0))}})


# ---------- #3322 Schulter-Innenrotation am Kabelzug ----------
# Bahn wie #3250 (cir_pose, cir_props), Griff wie bei #3292 im Neutralgriff (irb_pose, Daumen oben).
_SIC, _SIC_KEYS = _updown(irb_pose, 24, 10, 43)
mv('ex-shoulder-internal-rotation-cable', _SIC,
   ('Stand hüftbreit, rechte Seite 60 cm neben dem Kabelturm, Rolle auf Unterarmhöhe (115 cm); Einhandgriff in der '
    'rechten Hand (Daumen oben), Ellbogen 90° an den Rippen, Unterarm 45° nach außen gedreht.',
    {'O': 'Nach innen: Unterarm waagrecht quer vor den Bauch gedreht, Ellbogen bleibt an den Rippen; kurz halten.',
     'D67': 'Langsam zurück, bis der Unterarm wieder nach außen zeigt.'},
    'Ellbogen an den Rippen, Rumpf.',
    'Rumpf dreht.'),
   seq_of(_SIC_KEYS),
   {'cam': [1.35, -2.75, 1.80], 'target': [-0.25, -0.05, 1.00], 'lens': 32},
   props=cir_props(),
   soll={'A': {'ellbogenR': (90, 5), 'rumpf': (0, 3), 'griffR': {'xyz': (None, None, 115), 'tol': 2}},
         'O': {'ellbogenR': (90, 5), 'rumpf': (0, 3), 'griffR': {'xyz': (6, None, 115), 'tol': 3}}})


# ---------- #3323 Seit- und Frontheben mit Kurzhanteln ----------
# Stand hüftbreit, zwei 6-kg-Kurzhanteln neben den Oberschenkeln, Ellbogen 10°. Ein Durchgang 6,0 s: seitlich bis auf
# Schulterhöhe (Griffe 141 cm) und zurück neben die Oberschenkel, dann nach vorn bis 141 cm und zurück, je 1,0 s hoch,
# 0,25 s halten, 1,75 s senken. Die Handflächen zeigen unten zum Körper, auf Schulterhöhe nach unten.
SFD_VORN = (86.7, 88.0)                                    # Endlage vorn: Winkel aus der Senkrechten, Schwenk


def _sfd_richtung(w, az):
    a, b = math.radians(w), math.radians(az)
    return [math.sin(a) * math.cos(b), -math.sin(a) * math.sin(b), -math.cos(a)]


def sfd_flaeche(h, sg, t=0.0):
    """Unten zum Körper, bis 60° Armhebung in den Obergriff gedreht (seitlich und vorn)."""
    import numpy as np
    h = np.array(h, float)
    k = min(1.0, max(0.0, (math.degrees(math.acos(max(-1.0, min(1.0, -h[2])))) - 10.0) / 50.0))
    k = k * k * (3 - 2 * k)
    innen = np.array([sg, 0.0, 0.0]) - sg * h[0] * h
    unten = np.array(lfr_flaeche(h, sg), float)
    v = (1 - k) * innen / np.linalg.norm(innen) + k * unten
    return v / np.linalg.norm(v)


def sfd_pose(e, vorn):
    """Hebung e = 0 … 1 seitlich oder nach vorn, beide Wege aus derselben Ausgangslage."""
    if not vorn:
        p = lfr_pose(LFR_SEITE[0] + (LFR_OBEN - LFR_SEITE[0]) * e, LFR_SEITE[1], 0.0)
    else:
        p, a, b = srh_stand(), _sfd_richtung(*LFR_SEITE), _sfd_richtung(*SFD_VORN)
        w = math.acos(sum(a[i] * b[i] for i in range(3)))
        d = [(math.sin((1 - e) * w) * a[i] + math.sin(e * w) * b[i]) / math.sin(w) for i in range(3)]
        c = math.radians(LFR_SEITE[0])
        seite = [math.cos(c) * math.cos(math.radians(LFR_SEITE[1])), -math.cos(c) * math.sin(math.radians(LFR_SEITE[1])),
                 math.sin(c)]                              # Ellbogenrichtung der Ausgangslage
        front = [0.8, -d[2], -d[1] * 0.3]
        for sd, sx in (('L', 1), ('R', -1)):
            S = joint(p, 'upperarm' + sd)
            pol = [seite[i] + (front[i] - seite[i]) * e for i in range(3)]
            p = CA['arm_exact'](p, sd, [S[0] + FPS_R * sx * d[0], S[1] + FPS_R * d[1], S[2] + FPS_R * d[2]],
                                [sx * pol[0], pol[1], pol[2]])
    for sd in 'LR':
        p = srh_hand(p, sd, sfd_flaeche)
    return p


def sfd_keys():
    keys = []
    for k, (t0, vorn) in enumerate(((0, False), (72, True))):
        oben = 'V' if vorn else 'S'
        for f in (0, 4, 8, 12, 16, 20, 24, 30, 36, 42, 48, 54, 60, 66):
            e = 0.5 - 0.5 * math.cos(math.pi * f / 24) if f <= 24 else (
                1.0 if f == 30 else 0.5 + 0.5 * math.cos(math.pi * (f - 30) / 42))
            name = {0: 'B' if vorn else 'A', 24: 'O' + oben}.get(f, oben + str(f))
            keys.append((t0 + f, name, sfd_pose(round(e, 4), vorn)))
    return timed(keys, 144)


griffseite.FLAECHE['shoulder-raise-side-and-front-dumbbell'] = sfd_flaeche
_SFD, _SFD_KEYS = sfd_keys()
mv('ex-shoulder-raise-side-and-front-dumbbell', _SFD,
   ('Stand, Füße hüftbreit, Knie locker, Rumpf aufrecht, Schultern unten; zwei 6-kg-Kurzhanteln neben den Oberschenkeln, '
    'Ellbogen leicht gebeugt, Handflächen zum Körper.',
    {'OS': 'Seitlich heben bis auf Schulterhöhe (141 cm), Handflächen nach unten.',
     'B': 'Seitlich senken bis neben die Oberschenkel.',
     'OV': 'Nach vorn heben bis auf Schulterhöhe (141 cm), Handflächen nach unten.',
     'V66': 'Vorn senken, bis die Hanteln wieder neben den Oberschenkeln sind.'},
    'Rumpf.', 'Schwung.'),
   seq_of(_SFD_KEYS), {'cam': [-2.62, -2.62, 1.30], 'target': [0.0, -0.10, 0.98], 'lens': 32},
   props=srh_db('L', 0.27, 0.07, 0.05) + srh_db('R', 0.27, 0.07, 0.05),
   soll={'A': {'ellbogenR': (10, 2), 'griffR': {'xyz': (None, None, 85), 'tol': 2}},
         'OS': {'griffR': {'xyz': (-76, None, 141), 'tol': 2}, 'griffL': {'xyz': (76, None, 141), 'tol': 2}},
         'B': {'ellbogenR': (10, 2), 'griffR': {'xyz': (None, None, 85), 'tol': 2}},
         'OV': {'ellbogenR': (10, 3), 'griffR': {'xyz': (-19, None, 141), 'tol': 3},
                'griffL': {'xyz': (19, None, 141), 'tol': 3}}})


# ---------- #3324 Schulterzucken ohne Gewicht ----------
# Stand hüftbreit, ohne Gerät, Arme hängen gestreckt neben den Oberschenkeln, Handflächen innen, Hände locker offen. Der
# Schultergürtel hebt sich senkrecht 10 cm. 2,4 s: 0,8 hoch, 0,4 halten, 1,2 senken.
SHS_X = 0.225


def shs_pose(e):
    p = heben(srh_stand(), [0.0, 0.0, 0.10 * e])
    for sd, sx in (('L', 1), ('R', -1)):
        s = (sx * SHS_X - joint(p, 'upperarm' + sd)[0]) / CA['_arm_len'](sd)
        d = [s, 0.0, -math.sqrt(1.0 - s * s)]
        p = srh_arm(p, sd, d, srh_seitlich(d, -sx))
    return p


griffseite.FLAECHE['shoulder-shrug'] = srh_seitlich
_SHS, _SHS_KEYS = _updown(shs_pose, 19, 10, 29)
mv('ex-shoulder-shrug', _SHS,
   ('Stand, Füße hüftbreit, Knie locker, Rumpf aufrecht, Schultern tief; Arme hängen gestreckt neben dem Körper, '
    'Handflächen innen, ohne Gewicht.',
    {'O': 'Hochziehen: Schultern steigen senkrecht zu den Ohren um 10 cm, Arme hängen gestreckt mit; kurz halten.',
     'D53': 'Senken, bis die Schultern tief hängen.'},
    'Arme gestreckt.', 'Ellbogen beugen.'),
   seq_of(_SHS_KEYS), {'cam': [0.0, -3.7, 1.40], 'target': [0.0, 0.0, 0.98], 'lens': 32},
   soll={'A': {'ellbogenR': (0, 3), 'rumpf': (0, 3)}, 'O': {'ellbogenR': (0, 3), 'rumpf': (0, 3)},
         'Weg': {'schulterR': ('A', 'O', (None, None, 10))}})


# ---------- #3325 Y-Zug für die Schulter am Kabelzug ----------
# Stand, Doppelkabelzug und Griffe wie #3256 (Seile gekreuzt, Rollen 40 cm vor der Schulterlinie, linke Hand vorn). Die
# Ellbogen führen nach oben und leicht nach außen bis auf Schulterhöhe, die Hände steigen dicht vor dem Körper bis auf
# Brusthöhe (130 cm) und lösen sich dabei aus der Kreuzung. 3,2 s: 1,0 ziehen, 0,3 halten, 1,9 senken.
SYP_X, SYP_TOP = 0.13, 1.30


def syp_flaeche(h, sg, t=0.0):
    """Handfläche immer zum Körper, quer zur Hand."""
    import numpy as np
    h = np.array(h, float)
    v = np.array([0.0, 1.0, 0.0]) - h[1] * h
    return v / np.linalg.norm(v)


def syp_pose(e):
    p = srh_stand()
    for sd, sx in (('L', 1), ('R', -1)):
        S = joint(p, 'upperarm' + sd)
        a = cyr_dirs(p, sd)[0]
        L = CA['_arm_len'](sd) - 1e-4
        u = [S[i] + L * a[i] for i in range(3)]
        t = [u[0] + (sx * SYP_X - u[0]) * e, u[1] + ({'L': -0.27, 'R': -0.23}[sd] - u[1]) * e, u[2] + (SYP_TOP - u[2]) * e]
        p = CA['arm_exact'](p, sd, t, [sx, 0.15, 0.25 + 0.2 * e])
        p = srh_hand(p, sd, syp_flaeche)
    return p


griffseite.FLAECHE['shoulder-y-pull-cable'] = syp_flaeche
_SYP, _SYP_KEYS = _updown(syp_pose, 24, 7, 46)
mv('ex-shoulder-y-pull-cable', _SYP,
   ('Stand mittig zwischen zwei Kabeltürmen, Füße hüftbreit, Knie locker, Rumpf aufrecht; Rollen tief, 40 cm vor der '
    'Schulterlinie. Linke Hand am rechten Seil, rechte am linken, Einhandgriffe; Arme gestreckt vor der Hüfte gekreuzt, '
    'Handflächen zum Körper.',
    {'O': 'Ziehen: Ellbogen führen nach oben und leicht nach außen bis auf Schulterhöhe, die Hände steigen dicht vor dem '
          'Körper bis vor die Brust (130 cm); kurz halten.',
     'D68': 'Langsam senken, bis die Hände wieder gekreuzt vor der Hüfte sind.'},
    'Rumpf.', 'Zurücklehnen.'),
   seq_of(_SYP_KEYS), {'cam': [-0.6, -3.7, 1.40], 'target': [0.0, 0.0, 1.05], 'lens': 32},
   props=kreuz_props(syp_pose(0.0), (0.12, 0.10), CYR_ROLLE_Y, last=1),
   soll={'A': {'ellbogenR': (0, 4), 'rumpf': (0, 3)},
         'O': {'rumpf': (0, 3), 'griffR': {'xyz': (-13, None, 130), 'tol': 2}, 'griffL': {'xyz': (13, None, 130), 'tol': 2}}})


# ---------- #3326 Schulterzucken mit Langhantel ----------
# Langhantel 60 kg aus dem Rack (Stand im Rack, einen Schritt hinter den Haken), Obergriff 50 cm, Stange vor den
# Oberschenkeln, Arme gestreckt. Der Schultergürtel hebt sich senkrecht 10 cm. 3,0 s: 0,8 hoch, 0,8 halten, 1,4 senken.
SHB_GX, SHB_Y = 0.25, -0.12


def shb_pose(e):
    return OL['lb_hang'](heben(srh_stand(), [0.0, 0.0, 0.10 * round(e, 4)]), SHB_Y, SHB_GX)


# Arme gestreckt: Handflächen zum Körper (Obergriff)
for _s in ('shrug', 'shrugs-on-multipress'):
    griffseite.FLAECHE[_s] = lambda h, sg, t: [0.0, -h[2], h[1]]
_SHB, _SHB_KEYS = _updown(shb_pose, 19, 19, 34)
mv('ex-shrug', _SHB,
   ('Langhantel 60 kg aus dem Rack; Stand, Füße hüftbreit, Knie locker, Rumpf aufrecht, Schultern tief; Stange im '
    'Obergriff 50 cm vor den Oberschenkeln (86 cm), Arme gestreckt.',
    {'O': 'Hochziehen: Schultern steigen senkrecht zu den Ohren um 10 cm, Arme bleiben gestreckt; Stange 96 cm; halten.',
     'D65': 'Senken, bis die Schultern tief hängen.'},
    'Arme gestreckt, Kopf neutral.', 'Kreisen; Ellbogen beugen; Kopf nach vorn.'),
   seq_of(_SHB_KEYS), {'cam': [-1.95, -3.35, 1.40], 'target': [0.0, 0.0, 1.00], 'lens': 32},
   props=G.langhantel('BB', scheibe=HP['BR_PLATE']) + G.rack(0.0, -0.60, haken=0.90, ablage=0.45),
   soll={'A': {'ellbogenR': (0, 4), 'rumpf': (0, 3)}, 'O': {'ellbogenR': (0, 4), 'rumpf': (0, 3)},
         'Weg': {'schulterR': ('A', 'O', (None, None, 10))}})


# ---------- #3327 Schulterzucken an der Multipresse ----------
# Bewegung wie #3326, Stange in der Führung der Multipresse (je Seite eine 20-kg-Scheibe), Obergriff schulterbreit.
_SHM, _SHM_KEYS = _updown(shb_pose, 19, 19, 34)
mv('ex-shrugs-on-multipress', _SHM,
   ('Multipresse, je Seite eine 20-kg-Scheibe; Stand, Füße hüftbreit, Knie locker, Rumpf aufrecht, Schultern tief; Stange '
    'aus den Haken gedreht, im Obergriff schulterbreit (50 cm) vor den Oberschenkeln (86 cm), Arme gestreckt.',
    {'O': 'Hochziehen: Schultern steigen senkrecht zu den Ohren um 10 cm, Arme bleiben gestreckt; Stange 96 cm; halten.',
     'D65': 'Senken, bis die Schultern tief hängen.'},
    'Arme gestreckt.', 'Kreisen.'),
   seq_of(_SHM_KEYS), {'cam': [-1.95, -3.35, 1.40], 'target': [0.0, 0.0, 1.00], 'lens': 32},
   props=G.multipresse(SHB_Y, 'BB', scheiben=1),
   soll={'A': {'ellbogenR': (0, 4), 'rumpf': (0, 3)}, 'O': {'ellbogenR': (0, 4), 'rumpf': (0, 3)},
         'Weg': {'schulterR': ('A', 'O', (None, None, 10))}})


# ---------- #3328 Seitheben hinter dem Körper (Kabelzug) ----------
# Dieselbe Bewegung wie #3242: linke Seite 30 cm neben dem Turm, Rolle tief und 32 cm hinter den Sprunggelenken, Seil
# schräg hinter den Oberschenkeln zur rechten Hand; Arm seitlich bis auf Schulterhöhe (Griff 86 → 138 cm).
griffseite.FLAECHE['side-lateral-raise-back-cable'] = griffseite.FLAECHE['behind-the-back-cable-lateral-raise']
_SLB, _SLB_KEYS = _updown(bcl_pose, 24, 7, 51)
mv('ex-side-lateral-raise-back-cable', _SLB,
   ('Stand hüftbreit, linke Seite 30 cm neben dem Kabelturm, Rolle tief hinter der Figur; Seil läuft frei hinter den '
    'Oberschenkeln zum Einhandgriff in der rechten Hand neben der rechten Hüfte (86 cm), Arm leicht gebeugt.',
    {'O': 'Heben: rechter Arm seitlich im Viertelkreis bis auf Schulterhöhe (Griff 138 cm), Handfläche nach unten; '
          'kurz halten.',
     'D72': 'Langsam senken, bis der Griff wieder neben der Hüfte ist.'},
    'Rumpf, linker Arm.',
    'Seitneigung.'),
   seq_of(_SLB_KEYS),
   {'cam': [1.7, 2.95, 1.30], 'target': [-0.05, 0.05, 0.95], 'lens': 32},
   props=bcl_props(),
   soll={'A': {'rumpf': (0, 3), 'ellbogenR': (10, 6), 'griffR': {'tol': 3, 'xyz': (None, None, 86)}},
         'O': {'rumpf': (0, 3), 'griffR': {'tol': 3, 'xyz': (None, None, 138)}}})


# ---------- #3329 Seitheben vor dem Körper (Kabelzug) ----------
# Dieselbe Bewegung wie #3251: Seil vor den Oberschenkeln zur fernen rechten Hand, Griff 92 → 138 cm im Bogen quer vor
# dem Körper nach außen oben, linke Hand am Haltegriff des Turms.
griffseite.FLAECHE['side-lateral-raise-front-cable'] = cla_flaeche
_SLF, _SLF_KEYS = _updown(cla_pose, 24, 7, 51)
mv('ex-side-lateral-raise-front-cable', _SLF,
   ('Stand hüftbreit, linke Seite 40 cm neben dem Kabelturm, Rolle tief, linke Hand am Haltegriff des Turms; das Seil '
    'läuft vor den Oberschenkeln zum Einhandgriff in der rechten Hand vor der linken Hüfte (92 cm), Ellbogen 15°.',
    {'O': 'Heben: rechter Arm im Bogen quer vor dem Körper nach außen bis auf Schulterhöhe (Griff 138 cm), Handfläche '
          'nach unten; kurz halten.',
     'D72': 'Langsam senken, bis der Griff wieder vor der linken Hüfte ist.'},
    'Rumpf aufrecht, linker Arm.',
    'Seitneigung.'),
   seq_of(_SLF_KEYS),
   {'cam': [-0.10, -4.0, 1.30], 'target': [0.12, 0.0, 1.00], 'lens': 32},
   props=cla_props(),
   soll={'A': {'ellbogenR': (15, 4), 'rumpf': (0, 3), 'griffR': {'xyz': (7, 18, 92), 'tol': 3}},
         'O': {'ellbogenR': (15, 4), 'rumpf': (0, 3), 'griffR': {'xyz': (None, None, 138), 'tol': 2}}})


# ---------- #3330 Seitheben in Frontheben ----------
# Dieselbe Bewegung wie #3297: seitlich hoch auf Schulterhöhe (141 cm), waagrecht nach vorn schwenken (Hände 30 cm
# auseinander), vorn senken, dann derselbe Weg zurück; sechs Wege zu je 1,0 s.
griffseite.FLAECHE['side-laterals-to-front-raise'] = lfr_flaeche
_SLT, _SLT_KEYS = lfr_keys()
mv('ex-side-laterals-to-front-raise', _SLT,
   ('Stand, Füße hüftbreit, Knie locker, Rumpf aufrecht, Schultern unten; zwei 5-kg-Kurzhanteln neben den Oberschenkeln, '
    'Ellbogen leicht gebeugt, Handflächen zum Körper.',
    {'OS': 'Seitlich hoch: Arme zur Seite bis auf Schulterhöhe (141 cm), Handflächen nach unten.',
     'OV': 'Auf gleicher Höhe nach vorn schwenken, bis die Hände 30 cm auseinander vor den Schultern stehen.',
     'B': 'Vorn senken bis vor die Oberschenkel.',
     'PV': 'Vorn wieder hoch bis auf Schulterhöhe.',
     'PS': 'Auf gleicher Höhe zur Seite schwenken, dann seitlich senken.'},
    'Rumpf.',
    'Arme sinken beim Schwenken.'),
   seq_of(_SLT_KEYS), {'cam': [-2.62, -2.62, 1.30], 'target': [0.0, -0.10, 0.98], 'lens': 32},
   props=srh_db('L', 0.26, 0.065, 0.045) + srh_db('R', 0.26, 0.065, 0.045),
   soll={'A': {'ellbogenR': (10, 2), 'rumpf': (0, 3), 'griffR': {'xyz': (None, None, 85), 'tol': 2}},
         'OS': {'griffR': {'xyz': (-76, None, 141), 'tol': 2}, 'griffL': {'xyz': (76, None, 141), 'tol': 2}},
         'OV': {'griffR': {'xyz': (-15, None, 141), 'tol': 2}, 'griffL': {'xyz': (15, None, 141), 'tol': 2}},
         'B': {'griffR': {'xyz': (-18.5, None, 87), 'tol': 2}, 'ellbogenR': (10, 2)}})


# ---------- #3331 Innenrotation in Seitlage ----------
# Dieselbe Bewegung wie #3302: rechte Seitlage, Ellbogen vor den Rippen am Boden, Unterarm im Viertelkreis von flach nach
# vorn (Griff 8 cm) bis senkrecht am Bauch (38 cm).
griffseite.FLAECHE['side-laying-interior-rotation'] = rcl_flaeche
_SIR, _SIR_KEYS = _updown(rcl_pose, 24, 10, 43)
mv('ex-side-laying-interior-rotation', _SIR,
   ('Rechte Seitlage auf der Matte, Kopf auf einem Kissen, Knie 45° gebeugt, linke Hand auf der Hüfte; rechter Ellbogen vor '
    'den Rippen am Boden, 90° gebeugt, Unterarm zeigt nach vorn, 3-kg-Kurzhantel knapp über der Matte.',
    {'O': 'Heben: Oberarm dreht nach innen, der Unterarm läuft im Viertelkreis um den Ellbogen nach oben innen, bis die '
          'Hantel am Bauch liegt (38 cm hoch); kurz halten.',
     'D67': 'Langsam senken, bis die Hantel wieder knapp über der Matte ist.'},
    'Ellbogen am Boden, Rumpf.',
    'Rumpf rollt.'),
   seq_of(_SIR_KEYS),
   {'cam': [-1.0, -2.6, 1.15], 'target': [0.0, -0.10, 0.22], 'lens': 32},
   props=[G.matte((0.1, -0.12)), G.quader(-0.74, -0.42, -0.20, 0.20, 0.0, 0.07, '#D8DCE4')]
   + srh_db('R', 0.24, 0.055, 0.042),
   soll={'A': {'knieR': (45, 2), 'ellbogenR': (90, 2), 'griffR': {'xyz': (None, None, 8), 'tol': 1}},
         'O': {'ellbogenR': (90, 2), 'griffR': {'xyz': (None, None, 38), 'tol': 3}},
         'Weg': {'ellbogenR': ('A', 'O', (0, 0, 0))}})


# ---------- #3332 Außenrotation in Seitlage ----------
# Dieselbe Bewegung wie #3268: linke Seitlage, 3-kg-Kurzhantel in der oberen Hand, Oberarm dreht 80° nach außen,
# Hantel 8 → 48 cm (Unterarm 35° über der Waagrechten).
griffseite.FLAECHE['side-lying-external-rotation'] = griffseite.FLAECHE['dumbbell-lying-supination']
_SLE, _SLE_KEYS = _updown(dls_pose, 24, 10, 48)
mv('ex-side-lying-external-rotation', _SLE,
   ('Linke Seitlage auf der Matte, Kopf auf dem gestreckten linken Arm, Knie 45° gebeugt, Beine übereinander; rechter '
    'Oberarm liegt an der Seite (Handtuch zwischen Ellbogen und Rippen), Ellbogen 90°, Unterarm vor dem Bauch, '
    '3-kg-Kurzhantel 8 cm über der Matte.',
    {'O': 'Heben: Oberarm dreht 80° nach außen, die Hantel läuft im Bogen um den Ellbogen nach vorn oben, bis der '
          'Unterarm 35° über der Waagrechten steht (48 cm); kurz halten.',
     'D72': 'Langsam senken, bis der Unterarm wieder vor dem Bauch ist.'},
    'Ellbogen an der Seite, Rumpf rollt nicht nach hinten.',
    'Rumpf dreht auf; Ellbogen hebt ab.'),
   seq_of(_SLE_KEYS),
   {'cam': [1.0, -2.6, 1.15], 'target': [0.0, -0.10, 0.22], 'lens': 32},
   props=[G.matte((-0.1, -0.12))] + dls_tuch() + srh_db('R', 0.24, 0.055, 0.042),
   soll={'A': {'knieR': (45, 2), 'ellbogenR': (90, 2), 'griffR': {'xyz': (None, None, 8), 'tol': 1}},
         'O': {'ellbogenR': (90, 2), 'griffR': {'xyz': (None, None, 48), 'tol': 2}},
         'Weg': {'ellbogenR': ('A', 'O', (0, 0, 0))}})


# ---------- #3333 Heben mit einer Kurzhantel ----------
# Eine 10-kg-Kurzhantel quer, beide Hände eng nebeneinander am Griff (Obergriff, Mitten 8 cm auseinander). Arme fast gestreckt
# (10°) im Viertelkreis von 17° vor der Senkrechten (Hantel frei vor den Oberschenkeln) bis auf Schulterhöhe.
SDB_GX, SDB_W = 0.042, (17.0, 89.0)


def sdb_pose(e):
    from ablauf_carry import _grip
    p = srv_arme(srh_stand(), SDB_W[0] + (SDB_W[1] - SDB_W[0]) * round(e, 4), SDB_GX, aussen=0.8)
    a, b = _grip(p, 'L'), _grip(p, 'R')
    return dict(p, **{'DB' + c: round((a[i] + b[i]) / 2, 4) for i, c in enumerate('xyz')})


griffseite.FLAECHE['single-dumbbell-raise'] = srv_flaeche
_SDB, _SDB_KEYS = _updown(sdb_pose, 24, 7, 51)
mv('ex-single-dumbbell-raise', _SDB,
   ('Stand, Füße hüftbreit, Knie locker, Rumpf aufrecht, Schultern unten; beide Hände eng nebeneinander im Obergriff am '
    'Griff einer 10-kg-Kurzhantel, die quer vor den Oberschenkeln hängt; Arme fast gestreckt.',
    {'O': 'Heben: Arme fast gestreckt vor dem Körper bis auf Schulterhöhe (144 cm); kurz halten.',
     'D71': 'Langsam senken, bis die Hantel wieder vor den Oberschenkeln ist.'},
    'Rumpf.',
    'Schwung.'),
   seq_of(_SDB_KEYS), {'cam': [-3.35, -1.81, 1.30], 'target': [0.0, -0.25, 1.00], 'lens': 32},
   props=srh_db_quer('DB', 0.37, 0.09, 0.055),
   soll={'A': {'ellbogenR': (10, 4), 'rumpf': (0, 3), 'griffR': {'xyz': (-4, None, 87), 'tol': 3}},
         'O': {'ellbogenR': (10, 4), 'ellbogenL': (10, 4), 'rumpf': (0, 3), 'griffR': {'xyz': (-4, None, 144), 'tol': 3}}})


# ---------- #3334 Reverse Fly am Schlitten ----------
# Blick zum Schlitten (20 kg), zwei Gurte 3 m von den Griffen zur Zugöse, immer gespannt. Öffnen: Arme waagrecht (Ellbogen
# 10°) in ein T; weil die Hände nach hinten und außen gehen, rutscht der Schlitten 65 cm heran. Zurück: vier kurze Schritte
# rückwärts (65 cm), die Arme gehen gleich schnell wieder nach vorn, der Schlitten steht. Die Ansicht geht mit der Person mit:
# Füße und Schlitten (Pose-Punkt SL = Öse) bewegen sich dabei gegen den Körper.
SRF_X, SRF_GURT, SRF_BEIN, SRF_FX = 0.13, 3.0, 0.848, 0.125
SRF_SCHRITTE = {'R': ((0.04, 0.28, 0.34), (0.51, 0.74, 1.0)), 'L': ((0.28, 0.51, 0.68), (0.74, 0.96, 1.0))}   # Anteil am Weg


def srf_arme(p, e):
    p = HP['retract'](p, -4.0 + 12.0 * e)
    return CX['set_arms'](p, {sd: (SRF_IN[sd] + (CRF_OUT - SRF_IN[sd]) * e, -3.0) for sd in 'LR'}, CRF_ELB)


SRF_IN = {sd: CX['solve_phi'](HP['retract'](srh_stand(), -4.0), sd, -3.0, CRF_ELB, sx * SRF_X) for sd, sx in (('L', 1), ('R', -1))}


def srf_oese(e):
    """Lage der Zugöse vor dem Körper (y), wenn die Gurte gespannt sind."""
    from ablauf_carry import _grip
    g = _grip(srf_arme(srh_stand(), round(e, 4)), 'R')
    return g[1] - math.sqrt(SRF_GURT ** 2 - g[0] ** 2 - (g[2] - 0.10) ** 2)


SRF_WEG = srf_oese(1.0) - srf_oese(0.0)


def srf_fuss(sd, u, b):
    """Fuß beim Zurückgehen (Zeitanteil u, Körper b zurück): (y gegen den Körper, Höhe über dem Boden)."""
    y, hoch = 0.0, 0.0
    for t0, t1, ziel in SRF_SCHRITTE[sd]:
        if u >= t1:
            y = ziel * SRF_WEG
        elif u > t0:
            s = (u - t0) / (t1 - t0)
            y += (ziel * SRF_WEG - y) * (0.5 - 0.5 * math.cos(math.pi * s))
            hoch = 0.06 * math.sin(math.pi * s)
            break
    return y - b, hoch


def srf_pose(e, u=None):
    e = round(e, 4)
    if u is None:
        p = srh_stand()
    else:
        b, f = srf_oese(1.0) - srf_oese(e), {}
        for sd in 'LR':
            y, hoch = srf_fuss(sd, u, b)
            a = math.radians(8.5 + 25.0 * max(0.0, min(1.0, y / 0.15)))          # hinter dem Körper auf dem Fußballen
            dy, dz = 0.173 * (math.cos(a) - math.cos(math.radians(8.5))), 0.173 * (math.sin(a) - math.sin(math.radians(8.5)))
            f[sd] = (y + dy, 0.088 + dz + hoch, a)
        n = srh_stand()
        z0, hx = joint(n, 'thighR')[2], abs(joint(n, 'thighR')[0])
        z = min([z0] + [f[sd][1] + math.sqrt(SRF_BEIN ** 2 - f[sd][0] ** 2 - (SRF_FX - hx) ** 2) for sd in 'LR'])
        p = CX['body']((0.0, 0.0, z), 0.0, head=0.0)
        for sd, sx in (('L', 1), ('R', -1)):
            y, h, a = f[sd]
            p = CX['ankle_to'](p, sd, [sx * SRF_FX, y, h], pole=(0.0, -1.0, 0.0))
            p['foot' + sd] = dir_to('foot' + sd, [0.0, -math.cos(a), -math.sin(a)])
    return dict(srf_arme(p, e), SLx=0.0, SLy=round(srf_oese(e), 4), SLz=0.10)


def srf_keys():
    def c(t):
        return 0.5 - 0.5 * math.cos(math.pi * t)
    keys = [(f, 'A' if f == 0 else 'U%d' % f, srf_pose(c(f / 24))) for f in (0, 5, 10, 14, 19)]
    keys.append((24, 'O', srf_pose(1.0)))
    keys += [(24 + f, 'D%d' % (24 + f), srf_pose(c(1 - f / 48), f / 48)) for f in range(4, 48, 4)]
    return timed(keys, 72)


griffseite.FLAECHE['sled-reverse-flye'] = lambda h, sg, t: [-sg * h[1], sg * h[0], 0.0]
_SRF, _SRF_KEYS = srf_keys()
mv('ex-sled-reverse-flye', _SRF,
   ('Stand mit Blick zum Schlitten (eine 20-kg-Scheibe), Füße hüftbreit, Knie locker, Rumpf aufrecht; zwei Gurte 3 m mit '
    'Einhandgriffen, gespannt; Arme fast gestreckt vor der Brust, Daumen oben.',
    {'O': 'Öffnen: Arme waagrecht nach außen in ein T, Schulterblätter zusammen; der Schlitten rutscht 65 cm heran.',
     'D48': 'Zurück: vier kurze Schritte rückwärts, die Arme gehen dabei nach vorn, die Gurte bleiben gespannt; der '
            'Schlitten steht.'},
    'Rumpf aufrecht, Ellbogen 10°.',
    'Rudern.'),
   seq_of(_SRF_KEYS), {'cam': [-2.9, 2.2, 1.60], 'target': [0.0, -0.75, 0.80], 'lens': 30},
   props=CA['moving'](G.schlitten(3.0, scheiben=1), G.schlitten_oese(3.0), 'SL') + [CX['d_griff']('L'), CX['d_griff']('R')]
   + [{'t': 'line', 'from': 'hand' + sd, 'to': 'p:SL', 'r': 0.012, 'color': '#2A2E37', 'frei': True} for sd in 'LR'],
   soll={'A': {'ellbogenR': (10, 2), 'rumpf': (0, 3), 'griffR': {'xyz': (-13, None, 141), 'tol': 4}},
         'O': {'ellbogenR': (10, 2), 'ellbogenL': (10, 2), 'rumpf': (0, 3), 'griffR': {'xyz': (None, None, 141), 'tol': 4}}})


# ---------- #3335 Schulterheben an der Multipresse auf der Schrägbank ----------
# Lage und Weg wie #3238 (bis_*: Lehne 30°, Obergriff 50 cm, nur der Schultergürtel schiebt); die Stange läuft senkrecht über
# den Schultergelenken in der Führung der Multipresse.
_SIS, _SIS_KEYS = _updown(bis_pose, 19, 10, 33)
griffseite.FEST['smith-incline-shoulder-raise'] = 180
mv('ex-smith-incline-shoulder-raise', _SIS,
   ('Rückenlage auf der Schrägbank 30° in der Multipresse, Füße flach neben der Bank; Stange im Obergriff 50 cm, aus den '
    'Haken gedreht, Arme gestreckt senkrecht über den Schultergelenken.',
    {'O': 'Vorschieben: Schulterblätter von der Lehne gelöst, Stange 7 cm höher, Ellbogen gestreckt; kurz halten.',
     'D57': 'Schulterblätter sinken zurück auf die Lehne.'},
    'Ellbogen gestreckt, Rumpf auf der Lehne.',
    'Ellbogen beugen.'),
   seq_of(_SIS_KEYS), {'cam': [-2.4, -1.6, 1.50], 'target': [0.0, 0.1, 0.95], 'lens': 30},
   props=G.multipresse(round(_SIS['A']['BBy'], 4), 'BB', scheiben=1) + G.hantelbank(30, 15, HPR['IBP2_PIVOT']),
   soll={'A': {'ellbogenR': (0, 3), 'griffR': (-25, -43, 140)}, 'O': {'ellbogenR': (0, 3), 'griffR': (-25, -43, 147)}})


# ---------- #3336 Schulterzucken hinter dem Rücken an der Multipresse ----------
# Bewegung wie #3240 (sbb_*), Stange in der Führung der Multipresse, je Seite eine 20-kg-Scheibe.
griffseite.FLAECHE['smith-machine-behind-the-back-shrug'] = lambda h, sg, t: [0.0, -h[2], h[1]]
_SMB, _SMB_KEYS = _updown(sbb_pose, 19, 19, 34)
mv('ex-smith-machine-behind-the-back-shrug', _SMB,
   ('Multipresse, je Seite eine 20-kg-Scheibe; Stand vor der Stange mit dem Rücken zu ihr, Füße hüftbreit, Knie locker, '
    'Rumpf aufrecht; Stange hinter dem Gesäß (87 cm), Obergriff 50 cm, Handflächen nach hinten, Arme gestreckt.',
    {'O': 'Hochziehen: Schultern steigen senkrecht zu den Ohren um 10 cm, Arme bleiben gestreckt; Stange 98 cm; halten.',
     'D66': 'Senken, bis die Schultern tief hängen.'},
    'Arme gestreckt, Rumpf aufrecht.',
    'Vorbeugen.'),
   seq_of(_SMB_KEYS), {'cam': [-2.0, 3.3, 1.40], 'target': [0.0, 0.05, 1.00], 'lens': 32},
   props=G.multipresse(SBB_Y, 'BB', scheiben=1),
   soll={'A': {'ellbogenR': (0, 4), 'rumpf': (0, 3)}, 'O': {'ellbogenR': (0, 4), 'rumpf': (0, 3)},
         'Weg': {'schulterR': ('A', 'O', (None, None, 10))}})


# ---------- Aufrechtes Rudern an der Multipresse: #3337 einarmig, #3338 beidarmig ----------
# Körper, Bahn und Endhöhe wie beim aufrechten Rudern mit der Langhantel (#2650, UPR_*): die Stange gleitet senkrecht in der
# Führung bis vor die obere Brust (125 cm), so bleiben die Handgelenke unter den Ellbogen (Schulterhöhe).
UMR_Y = round(HP['UPR_Y'] - 0.04, 4)                         # frei vor der Brustmuskulatur


def umr_griff(p, sd, x, e):
    """Griff bei x auf der Stange: unten Arm gestreckt, oben UPR_TOP."""
    S = joint(p, 'upperarm' + sd)
    z0 = S[2] - math.sqrt((CA['_arm_len'](sd) - 1e-4) ** 2 - (UMR_Y - S[1]) ** 2 - (abs(x) - abs(S[0])) ** 2)
    return z0 + (HP['UPR_TOP'] - z0) * e


def umr_seitlich(props, dx):
    """Gerät um dx zur Seite rücken (Teile am Pose-Punkt wandern mit ihm)."""
    out = []
    for o in props:
        o = dict(o)
        for k in ('loc', 'from', 'to'):
            if isinstance(o.get(k), list) and 'pt' not in o:
                o[k] = [o[k][0] + dx] + o[k][1:]
        out.append(o)
    return out


# ---------- #3337 Einarmiges aufrechtes Rudern an der Multipresse ----------
# Blick zur Stange, so weit nach links versetzt, dass die rechte Hand die Stange in der Mitte fasst; linke Hand an der Hüfte.
UME_X = 0.17


def ume_pose(e):
    e = round(e, 4)
    p = ume_huefte(HP['upr_body']())
    t = [-UME_X, UMR_Y, umr_griff(p, 'R', UME_X, e)]
    p = CA['arm_exact'](p, 'R', t, [-1.0, 0.25 + 0.05 * e, 0.3 + 0.9 * e])
    return dict(p, **{'BB' + c: round(v, 4) for c, v in zip('xyz', t)})


def ume_huefte(p):
    """Linke Hand flach an die Hüfte, Ellbogen seitlich."""
    H = joint(p, 'thighL')
    return CA['hand_to'](p, 'L', [H[0] + 0.085, H[1] - 0.05, H[2] + 0.10], [1.0, 0.55, -0.1], hand=[-0.45, -0.75, -0.45])


_UME, _UME_KEYS = _updown(ume_pose, 24, 7, 46)
mv('ex-smith-machine-one-arm-upright-row', _UME,
   ('Multipresse, je Seite eine 5-kg-Scheibe; Stand mit Blick zur Stange, Füße hüftbreit, Knie locker, Rumpf aufrecht; '
    'rechte Hand im Obergriff in der Mitte der Stange vor dem rechten Oberschenkel, Arm gestreckt; linke Hand an der Hüfte.',
    {'O': 'Ziehen: Ellbogen führt nach außen oben bis auf Schulterhöhe, die Stange gleitet senkrecht bis vor die obere '
          'Brust (125 cm); Handgelenk unter dem Ellbogen; kurz halten.',
     'D67': 'Auf demselben Weg senken, bis der Arm gestreckt ist.'},
    'Rumpf dreht nicht.',
    'Seitneigung.'),
   seq_of(_UME_KEYS), {'cam': [-0.6, -3.7, 1.30], 'target': [-0.05, 0.0, 1.00], 'lens': 30},
   props=umr_seitlich(G.multipresse(UMR_Y, 'BB', scheiben=0), -UME_X)
   + [G.rohr({'at': 'p:BB', 'off': [s * 0.78, 0, 0]}, {'at': 'p:BB', 'off': [s * 0.805, 0, 0]}, 0.115, '#24272F') for s in (-1, 1)],
   soll={'A': {'ellbogenR': (0, 6), 'griffR': {'xyz': (-17, None, 85), 'tol': 2}},
         'O': {'griffR': {'xyz': (-17, None, 125), 'tol': 1}, 'rumpf': (2, 3)}})


# ---------- #3338 Aufrechtes Rudern an der Multipresse ----------
UMB_GX = 0.175


def umb_pose(e):
    e = round(e, 4)
    p = HP['upr_body']()
    z = [umr_griff(p, sd, UMB_GX, e) for sd in 'LR']
    return OL['lb_set'](p, [0.0, UMR_Y, min(z)], UMB_GX, pole=lambda sx: [sx, 0.25 - 0.15 * e, 0.3 + 0.9 * e])


_UMB, _UMB_KEYS = _updown(umb_pose, 24, 7, 46)
mv('ex-smith-machine-upright-row', _UMB,
   ('Multipresse, je Seite eine 10-kg-Scheibe; Stand mit Blick zur Stange, Füße hüftbreit, Knie locker, Rumpf aufrecht, '
    'Schultern unten; Obergriff 35 cm, Stange aus den Haken gedreht vor den Oberschenkeln, Arme gestreckt.',
    {'O': 'Ziehen: Ellbogen führen nach außen oben bis auf Schulterhöhe, die Stange gleitet senkrecht bis vor die obere '
          'Brust (125 cm); Handgelenke unter den Ellbogen, Schultern unten; kurz halten.',
     'D67': 'Auf demselben Weg senken, bis die Arme gestreckt sind.'},
    'Rumpf.',
    'Ellbogen unten.'),
   seq_of(_UMB_KEYS), {'cam': [-1.95, -3.35, 1.30], 'target': [0.0, 0.0, 1.00], 'lens': 32},
   props=G.multipresse(UMR_Y, 'BB', scheiben=0)
   + [G.rohr({'at': 'p:BB', 'off': [s * 0.78, 0, 0]}, {'at': 'p:BB', 'off': [s * 0.81, 0, 0]}, 0.165, '#24272F') for s in (-1, 1)],
   soll={'A': {'ellbogenR': (0, 6), 'griffR': {'xyz': (-17.5, None, 85), 'tol': 2}},
         'O': {'griffR': {'xyz': (-17.5, None, 125), 'tol': 1}, 'rumpf': (2, 3)}})


# ---------- #3339 Frontheben stehend mit gestreckten Armen über Kopf ----------
# Zwei 5-kg-Kurzhanteln im Neutralgriff, Arme gestreckt im Bogen vor dem Körper von 25° (die hinteren Hantelköpfe bleiben frei
# vor den Oberschenkeln) bis 170° über den Kopf (204 cm).
FKO_GX, FKO_W = 0.20, (25.0, 170.0)


def fko_flaeche(h, sg, t=0.0):
    """Neutralgriff: Handflächen zueinander."""
    return [sg, 0.0, 0.0]


def fko_pose(e):
    p, w = srh_stand(), FKO_W[0] + (FKO_W[1] - FKO_W[0]) * round(e, 4)
    links = srv_arme(p, w, FKO_GX, r=CA['_arm_len']('L') - 5e-4, aussen=0.6)
    p = srv_arme(p, w, FKO_GX, r=CA['_arm_len']('R') - 5e-4, aussen=0.6)
    p.update({k: v for k, v in links.items() if k in ('upperarmL', 'forearmL', 'handL')})
    for sd in 'LR':
        p = srh_hand(p, sd, fko_flaeche)
    return p


griffseite.FLAECHE['standing-dumbbell-straight-arm-front-delt-raise-above-head'] = fko_flaeche
_FKO, _FKO_KEYS = _updown(fko_pose, 34, 5, 47)
mv('ex-standing-dumbbell-straight-arm-front-delt-raise-above-head', _FKO,
   ('Stand, Füße hüftbreit, Knie locker, Rumpf aufrecht, Schultern unten; zwei 5-kg-Kurzhanteln im Neutralgriff vor den '
    'Oberschenkeln, Arme gestreckt.',
    {'O': 'Heben: Arme gestreckt vor dem Körper im Bogen bis über den Kopf (204 cm); kurz halten.',
     'D75': 'Auf demselben Weg langsam senken, bis die Hanteln wieder vor den Oberschenkeln sind.'},
    'Rumpf, kein Hohlkreuz.',
    'Arme beugen.'),
   seq_of(_FKO_KEYS), {'cam': [-3.45, -1.61, 1.40], 'target': [0.0, -0.20, 1.10], 'lens': 30},
   props=srh_db('L', 0.24, 0.06, 0.045) + srh_db('R', 0.24, 0.06, 0.045),
   soll={'A': {'ellbogenR': (0, 5), 'rumpf': (0, 3), 'griffR': {'xyz': (-20, None, 89), 'tol': 3}},
         'O': {'ellbogenR': (0, 5), 'ellbogenL': (0, 5), 'rumpf': (0, 3), 'griffR': {'xyz': (-20, None, 204), 'tol': 3}}})


# ---------- #3340 Aufrechtes Rudern mit Kurzhanteln ----------
# Wie #3269 mit beiden Armen: Stand hüftbreit, zwei 10-kg-Kurzhanteln quer im Obergriff vor den Oberschenkeln (Köpfe 15 cm
# auseinander, Griffe 43 cm). Die Ellbogen führen nach außen oben bis Schulterhöhe, die Hanteln gleiten senkrecht 3 cm vor
# dem Körper bis vor die obere Brust (125 cm), das Handgelenk bleibt unter dem Ellbogen.
SDU_X = 0.215


def sdu_pose(e):
    e, p = round(e, 4), HP['upr_body']()
    for sd, sx in (('L', 1), ('R', -1)):
        S = joint(p, 'upperarm' + sd)
        z0 = S[2] - math.sqrt((CA['_arm_len'](sd) - 1e-4) ** 2 - (DOU_Y - S[1]) ** 2 - (SDU_X - abs(S[0])) ** 2)
        t = [sx * SDU_X, DOU_Y, z0 + (DOU_TOP - z0) * e]
        p = CA['arm_exact'](p, sd, t, [sx, 0.25 + 0.25 * e, 0.3 + 0.9 * e])
        p = dict(p, **{'DB%s%s' % (sd, c): v for c, v in zip('xyz', t)})
    return p


_SDU, _SDU_KEYS = _updown(sdu_pose, 24, 7, 46)
mv('ex-standing-dumbbell-upright-row', _SDU,
   ('Stand, Füße hüftbreit, Knie locker, Rumpf aufrecht, Schultern unten; zwei 10-kg-Kurzhanteln im Obergriff quer vor '
    'den Oberschenkeln (85 cm), 15 cm auseinander, Arme gestreckt.',
    {'O': 'Ziehen: Ellbogen führen nach außen oben bis auf Schulterhöhe, die Hanteln gleiten dicht am Körper bis vor die '
          'obere Brust (125 cm); Handgelenke unter den Ellbogen, Schultern unten; kurz halten.',
     'D68': 'Auf demselben Weg senken, bis die Arme gestreckt sind.'},
    'Rumpf.',
    'Ellbogen unten.'),
   seq_of(_SDU_KEYS), {'cam': [-1.85, -3.2, 1.30], 'target': [0.0, 0.0, 1.00], 'lens': 32},
   props=srh_db_quer('DBL', 0.28, 0.08, 0.05) + srh_db_quer('DBR', 0.28, 0.08, 0.05),
   soll={'A': {'ellbogenR': (0, 6), 'griffR': {'xyz': (-21.5, None, 85), 'tol': 2}},
         'O': {'griffR': {'xyz': (-21.5, None, 125), 'tol': 1}, 'griffL': {'xyz': (21.5, None, 125), 'tol': 1},
               'rumpf': (2, 3)}})


# ---------- #3341 Frontheben mit Langhantel über den Kopf ----------
# Stand hüftbreit, 15-kg-Stange im Obergriff 48 cm. Die gestreckten Arme gehen im Halbkreis nach vorn oben von knapp vor den
# Oberschenkeln (15° vor der Senkrechten) bis über den Kopf (172°); ab Schulterhöhe hebt der Schultergürtel 4 cm mit.
SFB_W, SFB_R, SFB_HUB = (15.0, 172.0), 0.6085, 0.04


def sfb_pose(e):
    from ablauf_carry import _grip
    w = SFB_W[0] + (SFB_W[1] - SFB_W[0]) * round(e, 4)
    p = heben(srh_stand(), [0.0, 0.0, SFB_HUB * max(0.0, w - 90.0) / (SFB_W[1] - 90.0)])
    p = srv_arme(p, w, FRL_GX, r=SFB_R, aussen=0.8)
    a, b = _grip(p, 'L'), _grip(p, 'R')
    return dict(p, **{'BB' + c: round((a[i] + b[i]) / 2, 4) for i, c in enumerate('xyz')})


_SFB, _SFB_KEYS = _updown(sfb_pose, 34, 5, 48)
griffseite.FLAECHE['standing-front-barbell-raise-over-head'] = srv_flaeche
mv('ex-standing-front-barbell-raise-over-head', _SFB,
   ('Stand, Füße hüftbreit, Knie locker, Rumpf aufrecht, Schultern unten; Langhantel (15 kg) im Obergriff 48 cm vor den '
    'Oberschenkeln, Arme gestreckt.',
    {'O': 'Heben: Arme gestreckt im Halbkreis nach vorn oben, bis die Stange über dem Kopf ist (209 cm); kurz halten.',
     'D82': 'Langsam auf demselben Weg senken, bis die Stange wieder vor den Oberschenkeln ist.'},
    'Rumpf.',
    'Hohlkreuz.'),
   seq_of(_SFB_KEYS), {'cam': [-3.7, -2.0, 1.40], 'target': [0.0, -0.20, 1.10], 'lens': 32},
   props=G.langhantel('BB', scheibe=None),
   soll={'A': {'ellbogenR': (5, 5), 'rumpf': (0, 3), 'griffR': {'xyz': (-24, None, 86), 'tol': 3}},
         'O': {'ellbogenR': (5, 5), 'rumpf': (0, 3), 'griffR': {'xyz': (-24, None, 209), 'tol': 3},
               'griffL': {'xyz': (24, None, 209), 'tol': 3}}})


# ---------- #3342 Schulterheben am unteren Kabelzug ----------
# Dieselbe Bahn wie #3251 (linke Seite 40 cm neben dem Turm, Griff in der fernen rechten Hand, 92 → 138 cm), oben 0,6 s halten.
griffseite.FLAECHE['standing-low-pulley-deltoid-raise'] = cla_flaeche
_SLP, _SLP_KEYS = _updown(cla_pose, 24, 14, 48)
mv('ex-standing-low-pulley-deltoid-raise', _SLP,
   ('Stand hüftbreit, linke Seite 40 cm neben dem Kabelturm, Rolle tief, linke Hand am Haltegriff des Turms; das Seil '
    'läuft vor den Oberschenkeln zum Einhandgriff in der rechten Hand vor der linken Hüfte (92 cm), Ellbogen 15°.',
    {'O': 'Heben: rechter Arm im Bogen quer vor dem Körper nach außen bis auf Schulterhöhe (Griff 138 cm), Handfläche '
          'nach unten.',
     'O2': '0,6 s halten.',
     'D76': 'Langsam senken, bis der Griff wieder vor der linken Hüfte ist.'},
    'Rumpf aufrecht, linker Arm.',
    'Seitneigung.'),
   seq_of(_SLP_KEYS),
   {'cam': [-0.10, -4.0, 1.30], 'target': [0.12, 0.0, 1.00], 'lens': 32},
   props=cla_props(),
   soll={'A': {'ellbogenR': (15, 4), 'rumpf': (0, 3), 'griffR': {'xyz': (7, 18, 92), 'tol': 3}},
         'O': {'ellbogenR': (15, 4), 'rumpf': (0, 3), 'griffR': {'xyz': (None, None, 138), 'tol': 2}}})


# ---------- #3343 Frontheben am Kabelzug mit gerader Stange ----------
# Aufbau und Bahn wie #3249, die gerade Stange ist 50 cm lang: Obergriff 38 cm, damit beide Fäuste ganz auf der Stange liegen.
SCF_GX = 0.19


def scf_pose(e):
    from ablauf_carry import _grip
    from lib import tilt
    p = CX['stand'](0.0, {'L': (0.175, 0.0), 'R': (-0.175, 0.0)}, 5.0)
    p = tilt(srv_arme(p, CFR_W[0] + (CFR_W[1] - CFR_W[0]) * round(e, 4), SCF_GX, r=CFR_R, aussen=0.8), gz=-90.0)
    a, b = _grip(p, 'L'), _grip(p, 'R')
    return dict(p, **{'BAR' + c: round((a[i] + b[i]) / 2, 4) for i, c in enumerate('xyz')})


def scf_props():
    a = scf_pose(0.0)
    n = len(G.mit_seil(G.kabelturm(CFR_ROLLE, 'links', 'p:BAR', last=3), 1.0))
    return G.mit_seil(G.kabelturm(CFR_ROLLE, 'links', 'p:BAR', last=3),
                      round(math.dist(CFR_ROLLE, [a['BAR' + c] for c in 'xyz']), 4)) + cfr_props()[n:]


griffseite.FLAECHE['straight-bar-cable-front-raise'] = griffseite.FLAECHE['cable-front-raise-with-a-small-bar']
_SCF, _SCF_KEYS = _updown(scf_pose, 24, 7, 50)
mv('ex-straight-bar-cable-front-raise', _SCF,
   ('Stand mit dem Rücken 40 cm vor dem Kabelturm (Rolle tief), Füße 35 cm auseinander, Knie locker, Rumpf aufrecht; '
    'das Seil läuft zwischen den Beinen nach vorn; gerade Stange im Obergriff (Hände 38 cm auseinander) vor den '
    'Oberschenkeln (86 cm).',
    {'O': 'Heben: Arme fast gestreckt vor dem Körper bis auf Schulterhöhe (Stange 141 cm); kurz halten.',
     'D71': 'Langsam senken, bis die Stange wieder vor den Oberschenkeln ist.'},
    'Rumpf.',
    'Zurücklehnen.'),
   seq_of(_SCF_KEYS),
   {'cam': [-0.05, 3.7, 1.30], 'target': [0.12, 0.0, 1.00], 'lens': 32},
   props=scf_props(),
   soll={'A': {'ellbogenR': (10, 5), 'rumpf': (0, 3), 'griffR': {'xyz': (None, None, 86), 'tol': 3}},
         'O': {'ellbogenR': (10, 5), 'rumpf': (0, 3), 'griffR': {'xyz': (None, None, 141), 'tol': 3}}})


# ---------- #3344 Gestrecktes Armheben auf der Schrägbank ----------
# Bäuchlings auf der Schrägbank 30° (Lage wie #3258: Schultergelenke 93 cm), kurze 10-kg-Stange (1,20 m) im Obergriff 48 cm. Die
# gestreckten Arme schwenken von senkrecht hängend (33 cm) nach vorn oben, bis sie in Verlängerung des Rumpfs zeigen (123 cm).
SRI_GX = 0.24


def sri_pose(e):
    from ablauf_carry import _grip
    p = srv_arme(HP['ics_body'](30.0), 120.0 * round(e, 4), SRI_GX, r=min(CA['_arm_len'](s) for s in 'LR') - 1e-4)
    a, b = _grip(p, 'L'), _grip(p, 'R')
    return dict(p, **{'BAR' + c: round((a[i] + b[i]) / 2, 4) for i, c in enumerate('xyz')})


def sri_stange():
    def rel(x):
        return {'at': 'p:BAR', 'off': [x, 0.0, 0.0]}
    return [G.rohr(rel(-0.60), rel(0.60), 0.014, G.METALL, 0.9)] + [
        G.rohr(rel(s * a), rel(s * b), r, '#2A2E37') for s in (-1, 1) for a, b, r in ((0.43, 0.46, 0.03), (0.46, 0.50, 0.085))]


griffseite.FLAECHE['straight-raises-on-incline-bench'] = srv_flaeche
_SRI, _SRI_KEYS = _updown(sri_pose, 29, 10, 47)
mv('ex-straight-raises-on-incline-bench', _SRI,
   ('Bäuchlings auf der Schrägbank 30°, Brust auf der Lehne, Kinn über der Oberkante, Füße breit am Boden hinter der Bank; '
    'kurze Stange (10 kg) im Obergriff 48 cm, Arme hängen gestreckt (33 cm).',
    {'O': 'Heben: Arme gestreckt nach vorn oben, bis sie in Verlängerung des Rumpfs zeigen (Stange 123 cm); halten.',
     'D77': 'Langsam senken, bis die Arme wieder senkrecht hängen.'},
    'Brust auf der Lehne.', 'Kopf hebt.'),
   seq_of(_SRI_KEYS), {'cam': [-3.3, -1.2, 0.95], 'target': [0.0, -0.30, 0.70], 'lens': 32},
   props=HP['ics_props'](30)[:-1] + sri_stange(),
   soll={'A': {'ellbogenR': (0, 4), 'rumpf': (60, 4), 'griffR': {'xyz': (-24, None, 33), 'tol': 2}},
         'O': {'ellbogenR': (0, 4), 'rumpf': (60, 4), 'griffR': {'xyz': (-24, None, 123), 'tol': 2}}})


# ---------- #3345 Trap-3-Raise ----------
# Stand hüftbreit, Knie 20°, Rumpf 70° vor, linke Hand auf dem linken Knie. Der rechte Arm hängt gestreckt mit einer
# 2-kg-Kurzhantel, Daumen vorn, und hebt nach vorn oben und 45° nach außen bis in die Rumpfebene (halbes Y), Daumen oben;
# das rechte Schulterblatt zieht nach hinten.
T3R_LEAN = 67.5                                # gemessen Rumpf 70°


def t3r_flaeche(h, sg, t=0.0):
    """Rechts zur Mitte (Daumen vorn und oben), links flach auf dem Knie."""
    return [1.0, 0.0, 0.0] if sg > 0 else [0.0, 0.6, -0.8]


def t3r_pose(e):
    import numpy as np
    e = round(e, 4)
    p = HP['retract'](OL['lb_body'](20.0, T3R_LEAN, 0.22, x=0.125, out=5.0), 6.0 * e)
    K = joint(p, 'shinL')
    p = srh_hand(CA['arm_exact'](p, 'L', [K[0] + 0.01, K[1] - 0.05, K[2] + 0.07], [0.8, 0.3, 0.2]), 'L', t3r_flaeche)
    a, w = math.radians(20.0), math.radians(45.0)
    u, o = np.array([0.0, 0.0, -1.0]), np.array([-math.sin(w), -math.cos(w) * math.cos(a), math.cos(w) * math.sin(a)])
    b = math.acos(float(u @ o))
    d = (math.sin((1 - e) * b) * u + math.sin(e * b) * o) / math.sin(b)
    f = np.array([1.0, 0.0, 0.0])
    return srh_arm(p, 'R', d, f - (f @ d) * d)


griffseite.FLAECHE['trap-3-raise'] = t3r_flaeche
_T3R, _T3R_KEYS = _updown(t3r_pose, 24, 10, 48)
mv('ex-trap-3-raise', _T3R,
   ('Stand hüftbreit, Knie 20°, Oberkörper 70° vor, Rücken gerade, linke Hand auf dem linken Knie; rechter Arm hängt '
    'gestreckt mit einer 2-kg-Kurzhantel, Daumen vorn.',
    {'O': 'Heben: Schulterblatt nach hinten unten, Arm gestreckt nach vorn oben und 45° nach außen bis in Rumpflinie, '
          'Daumen oben; kurz halten.',
     'D72': 'Langsam senken, bis der Arm wieder hängt.'},
    'Rumpf, linker Arm.',
    'Schulter zieht zum Ohr.'),
   seq_of(_T3R_KEYS), {'cam': [-3.4, 0.2, 1.25], 'target': [0.0, -0.15, 0.75], 'lens': 32},
   props=srh_db('R', 0.21, 0.05, 0.038),
   soll={'A': {'knieR': (20, 2), 'rumpf': (70, 3), 'ellbogenR': (0, 3)},
         'O': {'rumpf': (70, 3), 'ellbogenR': (0, 3)}})


# ---------- #3346 Upper Back ----------
# Bauchlage auf der Matte (Beine bleiben liegen). Oberarme 90° zur Seite, Ellbogen 90°, Unterarme nach vorn
# (Kaktus). Die Brustwirbelsäule streckt und hebt das Brustbein 8 cm, die Arme heben 10 cm und bleiben waagrecht, die
# Schulterblätter ziehen zusammen. 3,0 s: 0,8 heben, 1,0 halten, 1,2 ablegen.
UPB_EXT = (6.0, 14.0)
UPB_NACKEN = 6.0                             # so liegt der Helm gerade auf der Matte statt darin
UPB_Z = (0.05, 0.15)                           # Höhe der Ellbogen unten und oben


def upb_flaeche(h, sg, t=0.0):
    return [0.0, 0.0, -1.0]


def upb_body(e):
    """Bauchlage, Beine leicht nach hinten unten auf der Matte; die Brustwirbelsäule streckt mit e = 0 … 1."""
    from lib import tilt
    p = CX['body']((0.0, 0.0, 0.9), 0.0)
    x = 3.0 + UPB_EXT[0] * e                   # 3° in Ruhe: die Brust ist dicker als das Becken
    y = x + UPB_EXT[1] * e
    kopf = -0.3 * y - 12.0
    p.update(spine=-x, chest=-y, upperchest=-y, neck=kopf - UPB_NACKEN * (1.0 - e), head=kopf)
    l = math.radians(-3.5)
    for sd, sx in (('L', 1), ('R', -1)):
        for b in ('thigh', 'shin'):
            p[b + sd] = dir_to(b + sd, [sx * 0.03, math.sin(l), -math.cos(l)])
        p['foot' + sd] = dir_to('foot' + sd, [0.0, math.sin(l) - 0.25, -math.cos(l)])
    p = dict(tilt(p, gx=90), dx=0.0, dy=0.0, dz=0.0)
    return dict(p, dz=0.138 - joint(p, 'thighR')[2])


def upb_pose(e):
    e = round(e, 4)
    p = HP['retract'](upb_body(e), 6.0 * e)
    z = UPB_Z[0] + (UPB_Z[1] - UPB_Z[0]) * e
    for sd, sx in (('L', 1), ('R', -1)):
        S = joint(p, 'upperarm' + sd)
        l1, l2 = CX['_blen']('upperarm' + sd), CX['_blen']('forearm' + sd) + 0.45 * CX['_blen']('hand' + sd)
        E = [S[0] + sx * math.sqrt(l1 * l1 - (S[2] - z) ** 2), S[1], z]
        p = CA['arm_exact'](p, sd, [E[0], E[1] - l2, z - 0.025], [E[i] - S[i] for i in range(3)])
        p = srh_hand(p, sd, upb_flaeche)
    return p


griffseite.FLAECHE['upper-back'] = upb_flaeche
_UPB, _UPB_KEYS = _updown(upb_pose, 19, 24, 29)
mv('ex-upper-back', _UPB,
   ('Bauchlage auf der Matte, Blick zum Boden, Beine lang; Oberarme 90° zur Seite, Ellbogen 90°, Unterarme nach vorn, '
    'Handflächen auf dem Boden (Kaktus).',
    {'O': 'Heben: Brustbein 8 cm und Arme 10 cm vom Boden, Unterarme bleiben waagrecht, Schulterblätter zusammen.',
     'O2': '1 s halten.',
     'D55': 'Langsam ablegen.'},
    'Beine, Becken.',
    'Kopf in den Nacken.'),
   seq_of(_UPB_KEYS),
   {'cam': [-2.6, -1.3, 0.75], 'target': [0.0, 0.0, 0.15], 'lens': 32},
   props=[G.matte((0.0, 0.0), laengs='y')], ground='floor',
   soll={'A': {'ellbogenR': (90, 4)}, 'O': {'ellbogenR': (90, 4)}})


# ---------- Aufrechtes Rudern (#3347 bis #3350) ----------
# Stand hüftbreit, Rumpf aufrecht. Gestreckte Arme halten die Last dicht vor den Oberschenkeln (84 cm); sie gleitet senkrecht 3 cm
# vor dem Körper bis vor die obere Brust (125 cm wie #2650). Höher ginge es nur mit den Händen über den Ellbogen.
def aur_pose(e, gx):
    """e = 0 Arme gestreckt, 1 Last vor der oberen Brust; Handmitten ±gx."""
    e, p = round(e, 4), HP['upr_body']()
    y = HP['UPR_Y']
    S = joint(p, 'upperarmR')
    z0 = S[2] - math.sqrt((CA['_arm_len']('R') - 1e-4) ** 2 - (y - S[1]) ** 2 - (gx - abs(S[0])) ** 2)
    return OL['lb_set'](p, [0.0, y, z0 + (HP['UPR_TOP'] - z0) * e], gx,
                        pole=lambda sx: [sx, 0.25 - 0.15 * e, 0.3 + 0.9 * e])


def aur_soll(gx):
    return {'A': {'ellbogenR': (0, 6), 'rumpf': (2, 3), 'griffR': {'xyz': (-100 * gx, None, 84), 'tol': 2}},
            'O': {'rumpf': (2, 3), 'griffR': {'xyz': (-100 * gx, None, 125), 'tol': 1}}}


# ---------- #3347 Aufrechtes Rudern am Kabelzug ----------
# Wie #3255 mit Blick zum Kabelturm (nach +x gedreht), Fußspitzen 20 cm davor, Rolle tief; gerade Stange 50 cm im Obergriff,
# Handmitten 30 cm.
UCB_GX = 0.15


def ucb_pose(e):
    from ablauf_carry import _grip
    from lib import tilt
    p = tilt(aur_pose(e, UCB_GX), gz=90.0)
    p.update({'dx': p.get('dx', 0.0) - joint(p, 'footR')[0], 'dy': p.get('dy', 0.0) - (joint(p, 'footL')[1] + joint(p, 'footR')[1]) / 2})
    a, c = _grip(p, 'L'), _grip(p, 'R')
    p.update({'BB' + k: round((a[i] + c[i]) / 2, 4) for i, k in enumerate('xyz')})
    return p


def ucb_props():
    p = ucb_pose(0.0)

    def rel(a, x=0.0, z=0.0):
        return {'at': 'p:BB', 'off': [x, a, z]}
    return (G.mit_seil(G.kabelturm(CSH_ROLLE, 'links', rel(0.0, 0.02, -0.05), last=4),
                       round(math.dist(CSH_ROLLE, [p['BBx'] + 0.02, 0.0, p['BBz'] - 0.05]), 4)) +
            [G.rohr(rel(-0.25), rel(0.25), 0.014, G.METALL, 0.9), G.rohr(rel(-0.02), rel(0.02), 0.022, '#2A2E37'),
             G.rohr(rel(0.0), rel(0.0, 0.02, -0.05), 0.008, '#2A2E37')])


_UCB, _UCB_KEYS = _updown(ucb_pose, 24, 7, 46)
mv('ex-upright-cable-row', _UCB,
   ('Stand hüftbreit mit Blick zum Kabelturm, Fußspitzen 20 cm davor, Rolle tief; Knie locker, Rumpf aufrecht; gerade '
    'Stange im Obergriff (Handmitten 30 cm) vor den Oberschenkeln, Arme gestreckt.',
    {'O': 'Ziehen: Ellbogen führen nach außen oben bis etwa auf Schulterhöhe, die Stange gleitet dicht am Körper bis vor '
          'die obere Brust (125 cm); Handgelenke unter den Ellbogen, Schultern unten; kurz halten.',
     'D68': 'Auf demselben Weg langsam senken, bis die Arme gestreckt sind.'},
    'Rumpf.', 'Zurücklehnen.'),
   seq_of(_UCB_KEYS), {'cam': [-1.3, -3.1, 1.60], 'target': [0.25, 0.0, 1.00], 'lens': 32},
   props=ucb_props(),
   soll={'A': {'ellbogenR': (0, 6), 'ellbogenL': (0, 6), 'griffR': {'xyz': (None, None, 84), 'tol': 2}},
         'O': {'griffR': {'xyz': (None, None, 125), 'tol': 1}, 'griffL': {'xyz': (None, None, 125), 'tol': 1}}})


# ---------- #3348 Aufrechtes Rudern mit SZ-Stange ----------
# SZ-Stange 20 kg (Stange 10 kg, je Seite 5 kg, Ø 23 cm), Obergriff auf den äußeren schrägen Abschnitten, Handmitten 40 cm
# (bei 35 cm lägen die Hände auf dem Knick). Die Kröpfung dreht mit den Händen (armdrehung.sz_griff).
USZ_GX = 0.20


def usz_props():
    def rel(x):
        return {'at': 'p:BB', 'off': [x, 0.0, 0.0]}
    return G.sz_stange('BB', 'x', scheiben=False) + [
        G.rohr(rel(s * 0.38), rel(s * 0.41), 0.115, '#24272F') for s in (-1, 1)]


_USZ, _USZ_KEYS = _updown(lambda e: aur_pose(e, USZ_GX), 24, 7, 46)
mv('ex-upright-row-ez-bar', _USZ,
   ('Stand, Füße hüftbreit, Knie locker, Rumpf aufrecht, Schultern unten; SZ-Stange 20 kg im Obergriff auf den äußeren '
    'schrägen Abschnitten (Handmitten 40 cm) vor den Oberschenkeln, Arme gestreckt.',
    {'O': 'Ziehen: Ellbogen führen nach außen oben bis etwa auf Schulterhöhe, die Stange gleitet dicht am Körper bis vor '
          'die obere Brust (125 cm); Handgelenke unter den Ellbogen, Schultern unten; kurz halten.',
     'D68': 'Auf demselben Weg langsam senken, bis die Arme gestreckt sind.'},
    'Rumpf aufrecht.', 'Ellbogen unter den Händen; Zurücklehnen.'),
   seq_of(_USZ_KEYS), {'cam': [-1.8, -3.1, 1.30], 'target': [0.0, 0.0, 1.00], 'lens': 32},
   props=usz_props(), soll=aur_soll(USZ_GX))
from armdrehung import sz_griff  # noqa: E402
sz_griff(M['a-upright-row-ez-bar'], USZ_GX)


# ---------- #3349 Aufrechtes Rudern an der Multipresse ----------
# Stange in der Führung der Multipresse, ohne Scheiben, Obergriff 35 cm. 3,4 s: 1,0 ziehen, 0,3 halten, 2,1 senken.
UMP_GX = 0.175
_UMP, _UMP_KEYS = _updown(lambda e: aur_pose(e, UMP_GX), 24, 7, 51)
mv('ex-upright-row-on-multi-press', _UMP,
   ('Multipresse, Stange in der Führung ohne Scheiben; Stand, Füße hüftbreit, Knie locker, Rumpf aufrecht, Schultern unten; '
    'Stange aus den Haken gedreht, Obergriff 35 cm, vor den Oberschenkeln, Arme gestreckt.',
    {'O': 'Ziehen: Ellbogen führen nach außen oben bis etwa auf Schulterhöhe, die Stange gleitet dicht vor dem Körper bis '
          'vor die obere Brust (125 cm); Handgelenke unter den Ellbogen, Schultern unten; kurz halten.',
     'D72': 'Auf demselben Weg langsam senken, bis die Arme gestreckt sind.'},
    'Rumpf.', 'Stange schleift am Körper.'),
   seq_of(_UMP_KEYS), {'cam': [-1.8, -3.1, 1.30], 'target': [0.0, 0.0, 1.00], 'lens': 32},
   props=G.multipresse(HP['UPR_Y'], 'BB', scheiben=0), soll=aur_soll(UMP_GX))


# ---------- #3350 Aufrechtes Rudern mit Widerstandsband ----------
# Stand auf der Mitte eines leichten Bandes (rot), die Schlaufenenden liegen um die Fäuste, Obergriff, Handmitten 30 cm.
URB_GX = 0.15


def urb_pose(e):
    p = aur_pose(e, URB_GX)
    return srh_hand(srh_hand(p, 'L', cup_flaeche), 'R', cup_flaeche)


griffseite.FLAECHE['upright-row-with-bands'] = cup_flaeche
_URB, _URB_KEYS = _updown(urb_pose, 24, 7, 46)
mv('ex-upright-row-with-bands', _URB,
   ('Stand, Füße hüftbreit auf der Mitte des Bandes, Knie locker, Rumpf aufrecht, Schultern unten; Bandenden im Obergriff '
    '(Handmitten 30 cm) vor den Oberschenkeln, Arme gestreckt.',
    {'O': 'Ziehen: Ellbogen führen nach außen oben bis etwa auf Schulterhöhe, die Hände gleiten dicht am Körper bis vor '
          'die obere Brust (125 cm); Handgelenke unter den Ellbogen, Schultern unten; kurz halten.',
     'D68': 'Langsam gegen das Band senken, bis die Arme gestreckt sind.'},
    'Füße.', 'Band rutscht.'),
   seq_of(_URB_KEYS), {'cam': [-1.8, -3.1, 1.30], 'target': [0.0, 0.0, 1.00], 'lens': 32},
   props=lrb_props(), soll=aur_soll(URB_GX))


# ---------- #3351 Wand-Engel ----------
# Stand mit dem Rücken an der Wand, Fersen 10 cm davor. Gesäß, Rücken und Helm liegen an, die Arme bewegen sich in der Ebene
# der Wand. W: Oberarme 30° unter der Waagrechten, Ellbogen 90°. Hoch: Arme fast gestreckt, Handmitten 42 cm auseinander knapp
# neben dem Helm (enger liefen die Unterarme durch den Helm). Handrücken an der Wand, 2,0 s hoch, 2,0 s zurück.
WAE_WAND = 0.15
WAE_W, WAE_ELL = (-30.0, 76.0), (90.0, 18.0)


def wae_flaeche(h, sg, t=0.0):
    return [0.0, -1.0, 0.0]


def wae_pose(e):
    e, p = round(e, 4), CX['stand'](0.0, {'L': (0.125, 0.0), 'R': (-0.125, 0.0)}, WAE_KNIE)
    a, b = (math.radians(w[0] + (w[1] - w[0]) * e) for w in (WAE_W, WAE_ELL))
    for sd, sx in (('L', 1), ('R', -1)):
        l1, l2 = CX['_blen']('upperarm' + sd), CX['_blen']('forearm' + sd) + CX['_blen']('hand' + sd)
        S = joint(p, 'upperarm' + sd)
        v = [(WAE_WAND - 0.055 - S[1]) / l1, 0.02 / l2]                 # Ellbogen und Handrücken an der Wand
        u, f = ([sx * math.cos(w) * math.sqrt(1 - y * y), y, math.sin(w) * math.sqrt(1 - y * y)] for w, y in ((a, v[0]), (a + b, v[1])))
        p = dict(p, **{'upperarm' + sd: dir_to('upperarm' + sd, u), 'forearm' + sd: dir_to('forearm' + sd, f),
                       'hand' + sd: dir_to('hand' + sd, f)})
        p = srh_hand(p, sd, wae_flaeche)
    return p


WAE_KNIE = 3.0
griffseite.FLAECHE['wall-angels'] = wae_flaeche
_WAE, _WAE_KEYS = _updown(wae_pose, 48, 0, 48)
mv('ex-wall-angels', _WAE,
   ('Stand mit dem Rücken an der Wand, Fersen 10 cm davor, Füße hüftbreit; Gesäß, Rücken und Hinterkopf an der Wand; Arme als '
    'W: Oberarme 30° unter Schulterhöhe, Ellbogen 90°, Handrücken an der Wand.',
    {'O': 'Hoch: Arme gleiten an der Wand nach oben, bis sie fast gestreckt sind (Hände 203 cm), Handrücken bleiben an der '
          'Wand.',
     'D91': 'Zurück ins W, Ellbogen unter Schulterhöhe.'},
    'Rücken, Kopf an der Wand.', 'Hände lösen sich; Hohlkreuz.'),
   seq_of(_WAE_KEYS), {'cam': [-0.9, -3.7, 1.40], 'target': [0.0, 0.0, 1.08], 'lens': 32},
   props=[G.quader(-1.3, 1.3, WAE_WAND, WAE_WAND + 0.10, 0.0, 2.4, '#5A6070')],
   soll={'A': {'ellbogenR': (90, 2), 'rumpf': (0, 3)}, 'O': {'ellbogenR': (20, 4)}})


# ---------- Vorgebeugte Buchstaben: #3352 Y-T-W, #3353 Y-T-W-L ----------
# Stand hüftbreit, Knie 20°, Rumpf waagrecht. Je Buchstabe ein Bogen aus dem Hang und zurück. Die Daumen zeigen im Hang nach vorn
# (Kopfseite) und drehen bei Y, T und W zur Decke; bei L bleiben sie vorn.
YTW_ENDE = {'Y': ([0.5, -0.866, 0.0], [0.5, -0.866, 0.0]), 'T': ([1.0, 0.0, 0.0], [1.0, 0.0, 0.0]),
            'W': ([0.71, 0.70, 0.05], [0.70, -0.71, 0.05]), 'L': ([0.12, 0.99, 0.0], [0.98, -0.12, -0.17])}


def ytw_body():
    return OL['lb_body'](20.0, YTW_LEAN, YTW_HY, x=0.125, out=5.0, head=YTW_LEAN - 12.0)


YTW_LEAN, YTW_HY = 85.0, 0.30


def ytw_slerp(a, b, e):
    w = math.acos(max(-1.0, min(1.0, sum(x * y for x, y in zip(a, b)))))
    if w < 1e-6:
        return list(b)
    return [(math.sin((1 - e) * w) * x + math.sin(e * w) * y) / math.sin(w) for x, y in zip(a, b)]


def ytw_pose(art, e):
    """Pose und Handflächen {Seite: Richtung}; e = 0 Hang, 1 Buchstabe. L: bis 0,5 Ellbogen an die Seiten, danach dreht der
    Unterarm nach außen."""
    import numpy as np
    e = round(e, 4)
    p, palm = HP['retract'](ytw_body(), 8.0 * e), {}
    for sd, sx in (('L', 1), ('R', -1)):
        def welt(v):
            v = [sx * v[0], v[1], v[2]]
            n = math.sqrt(sum(c * c for c in v))
            return [c / n for c in v]
        hang, (u1, f1) = welt([0.05, 0.0, -1.0]), map(welt, YTW_ENDE[art])
        if art == 'L':
            u = ytw_slerp(hang, u1, min(1.0, 2 * e))
            f = ytw_slerp(hang, f1, max(0.0, 2 * e - 1))
        else:
            u, f = ytw_slerp(hang, u1, e), ytw_slerp(hang, f1, e)
        d = math.pi / 2 * (0.0 if art == 'L' else e)
        v = sx * np.cross(f, [0.0, -math.cos(d), math.sin(d)])
        palm[sd] = v / np.linalg.norm(v)
        p = dict(p, **{'upperarm' + sd: dir_to('upperarm' + sd, u), 'forearm' + sd: dir_to('forearm' + sd, f),
                       'hand' + sd: dir_to('hand' + sd, f)})
        p = srh_hand(p, sd, lambda h, sg, v=palm[sd]: v)
    return p, palm


def ytw_mv(slug, arten, dauer, texte, start, ruhig, props, soll):
    """Je Buchstabe dauer Bilder: 45 % heben, 10 % halten, 45 % senken."""
    n1, n2 = round(0.45 * dauer), round(0.55 * dauer)
    keys, palms = [], []

    def dazu(f, name, art, e):
        p, h = ytw_pose(art, e)
        keys.append((f, name, p))
        palms.append(h)
    for i, art in enumerate(arten):
        t0, k = i * dauer, max(2, round(n1 / 8))
        for f in range(0, n1 - k // 2, k):
            dazu(t0 + f, ('A' + art) if f == 0 else 'U%s%d' % (art, f), art, 0.5 - 0.5 * math.cos(math.pi * f / n1))
        dazu(t0 + n1, 'O' + art, art, 1.0)
        dazu(t0 + n2, 'H' + art, art, 1.0)
        for f in range(k, dauer - n2 - k // 2, k):
            dazu(t0 + n2 + f, 'D%s%d' % (art, f), art, 0.5 + 0.5 * math.cos(math.pi * f / (dauer - n2)))
    poses, seq = timed(keys, dauer * len(arten))
    griffseite.FLAECHE[slug[3:]] = lambda h, sg, t: palms[min(len(palms) - 1, round(t * len(palms)))]['R' if sg == 1 else 'L']
    mv(slug, poses, (start, texte, ruhig, 'Schwung.'), seq_of(seq),
       {'cam': [-1.7, -2.3, 2.45], 'target': [0.0, -0.15, 0.62], 'lens': 32}, props=props, soll=soll)


YTW_TEXTE = {'OY': 'Y: Arme gestreckt nach vorn und 30° nach außen bis in Rumpflinie, Daumen zur Decke.',
             'AT': 'Zurück in den Hang.',
             'OT': 'T: Arme gestreckt seitlich bis waagrecht, Daumen zur Decke, Schulterblätter zusammen.',
             'AW': 'Zurück in den Hang.',
             'OW': 'W: Ellbogen 90° seitlich nach hinten oben, Hände neben den Schultern, Daumen zur Decke.'}
YTW_SOLL = {'AY': {'knieR': (20, 2), 'rumpf': (88, 3), 'ellbogenR': (0, 3)}, 'OY': {'ellbogenR': (0, 3)},
            'OT': {'ellbogenR': (0, 3)}, 'OW': {'ellbogenR': (90, 3), 'rumpf': (88, 3)}}
# ---------- #3352 Y-T-W Heben ----------
ytw_mv('ex-ytw', 'YTW', 48, YTW_TEXTE,
       'Stand hüftbreit, Knie 20°, Oberkörper waagrecht, Rücken gerade; Arme hängen gestreckt, Daumen vorn.',
       'Rumpf waagrecht.', (), YTW_SOLL)
# ---------- #3353 YTWL-Übung ----------
ytw_mv('ex-ytwl-exercise', 'YTWL', 36,
       {**YTW_TEXTE, 'AL': 'Zurück in den Hang.',
        'OL': 'L: Ellbogen 90° an den Seiten, Unterarme nach außen oben bis fast waagrecht gedreht.'},
       'Stand hüftbreit, Knie 20°, Oberkörper waagrecht, Rücken gerade; zwei 2-kg-Kurzhanteln, Arme hängen gestreckt, '
       'Daumen vorn.', 'Rumpf.', srh_db('L', 0.20, 0.05, 0.035) + srh_db('R', 0.20, 0.05, 0.035),
       {**YTW_SOLL, 'OL': {'ellbogenR': (90, 6), 'rumpf': (88, 3)}})
