"""Neubau nach den Bewegungsabläufen (Epic #1861), Muster mobility, zweiter Teil (#3195 bis #3230). Der erste Teil steht in
ablauf_mobility.py; dessen Helfer und die anderer Ablauf-Module kommen über _load (nur Funktionen und Konstanten)."""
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


MO = _load('ablauf_mobility')
CX, CA, SR, KF, LU = (MO[n] for n in ('CX', 'CA', 'SR', 'KF', 'LU'))
_updown = MO['_updown']
timed, seq_of, _bis = (MO['CF'][n] for n in ('timed', 'seq_of', '_bis'))
MO.update(timed=timed, seq_of=seq_of, _bis=_bis)   # _load übernimmt nur Funktionen und Konstanten
mob_hand, mob_fuss, mob_halten = (MO[n] for n in ('mob_hand', 'mob_fuss', 'mob_halten'))
aok_bein, aok_halten = MO['aok_bein'], MO['aok_halten']
SOHLE = [0.0, -0.989, -0.148]                     # Fuß flach, Zehen nach vorn

M = {}
SPEC = {}
SOLL = {}


def mb_mv(slug, poses, spec, seq, cam, props=(), ground='none', soll=None):
    """Wie mv und aok_mv in ablauf_mobility: Bildausschnitt, Sohle und Fluss, die Drehung der Glieder bleibt wie gebaut."""
    mid = 'a-' + slug[3:]
    m = dict(cam, anchor=ROOT0, ground=ground, hold='none', props=list(props), poses=dict(poses), seq=seq, slug=slug)
    MO['_finish'](m)
    M[mid] = dict(m, poses=dict(poses))
    SPEC[mid] = {'start': spec[0], 'pose': spec[1], 'ruhig': spec[2], 'boden': spec[3]}
    SOLL[mid] = soll or {}
    griffseite.EIGEN.add(slug[3:])


# ---------- Gemeinsame Helfer: Arme und Stand ----------
def aok_arm(p, sd, ziel, hand, flaeche, pole, bis=0.45):
    """Wie aok_arm in ablauf_mobility, aber die Drehung des Unterarms liegt immer zwischen 60° Supination und 300° Pronation
    gegen die Beugeseite: Um 180° (Handfläche an der Wand) kippt sie sonst von Pose zu Pose auf die andere Seite."""
    import armdrehung as A
    import numpy as np
    q = MO['aok_arm'](p, sd, ziel, hand, flaeche, pole, bis)
    S, E, W = (np.array(joint(q, n + sd)) for n in ('upperarm', 'forearm', 'hand'))
    u, v, f = A._norm(E - S), A._norm(W - E), np.array(flaeche, float)
    quer = v - (v @ u) * u
    vorn = -u + (u @ v) * v if np.linalg.norm(quer) > 0.05 else -np.array(pole, float)
    ziel_f = f - (f @ v) * v
    if np.linalg.norm(ziel_f) <= 0.05:
        return q
    sg = 1.0 if sd == 'L' else -1.0
    dreh = (sg * A._winkel(A._norm(vorn), A._norm(ziel_f), v) + 60.0) % 360.0 - 60.0
    return dict(q, **{'forearm' + sd: A._lage('forearm' + sd, v, A._um(v, sg * dreh / 2, A._norm(vorn)))})


def mb_weich(x):
    x = min(1.0, max(0.0, x))
    return x * x * (3 - 2 * x)


def mb_mische(a, b, t):
    """Richtung auf dem kürzesten Bogen zwischen a und b."""
    import numpy as np
    a, b = np.array(a, float), np.array(b, float)
    a, b = a / np.linalg.norm(a), b / np.linalg.norm(b)
    w = math.acos(float(np.clip(a @ b, -1, 1)))
    if w < 1e-6:
        return a
    return (math.sin((1 - t) * w) * a + math.sin(t * w) * b) / math.sin(w)


def mb_lang(sd, luft=1e-3):
    """Schultergelenk bis Handgelenk bei gestrecktem Arm."""
    return CX['_blen']('upperarm' + sd) + CX['_blen']('forearm' + sd) - luft


def mb_haengen(p, sd, aus=0.10):
    sx = 1 if sd == 'L' else -1
    return mb_arm(p, sd, [sx * aus, 0.0, -1.0], [-sx, 0.0, 0.0])


def mb_arm(p, sd, d, flaeche, hand=None, pole=None):
    """Arm gestreckt in Weltrichtung d, Handfläche nach flaeche."""
    import numpy as np
    S, d = np.array(joint(p, 'upperarm' + sd)), np.array(d, float)
    d = d / np.linalg.norm(d)
    f = np.array(flaeche, float)
    return aok_arm(p, sd, S + mb_lang(sd) * d, d if hand is None else hand, f, -f if pole is None else pole, bis=0.0)


def mb_gefaltet(p, ziel, quer, flaeche, luft=0.001, versatz=(0.0, 0.0, 0.0), e=1.0, kurz=0.27):
    """Beide Hände verschränkt in Richtung ziel − Schultermitte, so weit weg, dass die Arme gestreckt sind (e = 1;
    bei e = 0 nur kurz Meter vor der Schultermitte). quer = Zusatz zur Fingerrichtung (die Finger zeigen zur Mitte), versatz = Versatz der linken Hand (übereinander)."""
    import numpy as np
    S = {sd: np.array(joint(p, 'upperarm' + sd)) for sd in 'LR'}
    m, ziel = (S['L'] + S['R']) / 2, np.array(ziel, float)
    d = (ziel - m) / np.linalg.norm(ziel - m)
    seite = S['L'] - S['R']
    seite = seite / np.linalg.norm(seite)

    def lage(c, sd):
        sx = 1 if sd == 'L' else -1
        h = -sx * seite + np.array(quer, float)
        h = h / np.linalg.norm(h)
        g = c + sx * 0.026 * seite + (np.array(versatz, float) if sd == 'L' else 0.0)
        return g, h

    def frei(t):
        r = []
        for sd in 'LR':
            g, h = lage(m + t * d, sd)
            r.append(np.linalg.norm(g - 0.45 * CX['_blen']('hand' + sd) * h - S[sd]) - mb_lang(sd, luft))
        return max(r)
    c = m + (kurz + (_bis(frei, 0.2, 0.75) - kurz) * e) * d
    return {sd: lage(c, sd) for sd in 'LR'}


def mb_ballen(w):
    """Sprunggelenk (y, z) gegen den flachen Stand, wenn der Fuß w Grad geneigt auf dem Ballen steht: Der Ballen bleibt am Platz."""
    f = CX['_blen']('footR') * 0.80
    a, b = math.radians(8.5), math.radians(w)
    return f * (math.cos(b) - math.cos(a)), 0.088 + f * (math.sin(b) - math.sin(a))


def mb_knie(p, sd='R'):
    import messung
    return messung.winkel(p, ROOT0)[0]['knie' + sd]


def mb_profil(z, mitte_y=0.0, mitte_z=None, lens=32, weit=3.3):
    return {'cam': [-weit, mitte_y, z], 'target': [0.0, mitte_y, 0.85 if mitte_z is None else mitte_z], 'lens': lens}


# ---------- Schrittstellung: #3198 Hüftbeugerdehnung allein, #3207 im Stehen ----------
# Linker Fuß vorn flach, der Ballen des rechten 80 cm hinter dem linken. Die Hüftgelenke wandern 10 cm vor, das linke Knie
# beugt von 20 auf 45°, das rechte Bein bleibt gestreckt: Dafür rollt der rechte Fuß weiter auf den Ballen.
SFX_X, SFX_SCHRITT = 0.095, 0.80


def sfx_pose(e):
    e = round(e, 4)
    y = 0.36 - 0.10 * e
    voll = CX['_blen']('thighR') + CX['_blen']('shinR') - 3e-4

    def links(z):
        q = CX['body']((0.0, y, z), 0.0, head=0.0)
        q = aok_bein(q, 'L', [SFX_X, 0.0, 0.088], (0.0, -1.0, 0.0))
        return dict(q, footL=dir_to('footL', SOHLE))
    p = links(_bis(lambda z: 20.0 + 25.0 * e - mb_knie(links(z), 'L'), 0.70, 0.92))
    H = joint(p, 'thighR')

    def fuss(w):
        dy, z = mb_ballen(w)
        return [-SFX_X, SFX_SCHRITT + dy, z]
    w = _bis(lambda x: voll - math.dist(H, fuss(x)), 8.5, 75.0)
    p = aok_bein(p, 'R', fuss(w), (0.0, -1.0, 0.0))
    p['footR'] = dir_to('footR', [0.0, -math.cos(math.radians(w)), -math.sin(math.radians(w))])
    return p


SFX_SOLL = {'A': {'knieL': (20, 2), 'knieR': (0, 4), 'rumpf': (0, 2)}, 'O': {'knieL': (45, 2), 'knieR': (0, 4), 'rumpf': (0, 2)},
            'Weg': {'hueftR': ('A', 'O', (0, 10, None)), 'knoechelL': ('A', 'O', (0, 0, 0))}}


# ---------- #3198 Hüftbeugerdehnung allein ----------
def shf_pose(e):
    """Der rechte Arm schwingt gestreckt nach vorn oben, Handfläche immer zur Mitte; oben neigt er sich leicht nach links."""
    e = round(e, 4)
    p = LU['hands_on_hips'](sfx_pose(e))
    w = math.radians(176.0 * e)
    return mb_arm(p, 'R', [-0.14 * (1 - e) + 0.17 * e, -math.sin(w), -math.cos(w)], [1.0, 0.0, 0.0])


_SHF, _SHF_KEYS = mob_halten(shf_pose)
mb_mv('ex-solo-hip-flexor-stretch', _SHF,
      ('Schrittstellung, linker Fuß 80 cm vor dem rechten, linkes Knie 20°, rechtes Bein gestreckt auf dem Ballen; Rumpf '
       'aufrecht, linke Hand an der Hüfte, rechter Arm hängt.',
       {'U21': 'Hüfte schiebt vor, das linke Knie beugt, der rechte Arm steigt vorn über den Kopf.',
        'O': 'Linkes Knie 45°, rechter Arm gestreckt über dem Kopf, leicht nach links; halten, Dehnung vorn an der rechten Hüfte.',
        'D132': 'Langsam zurück in die Ausgangsposition.'},
       'Oberkörper aufrecht, linker Fuß flach, rechtes Bein gestreckt.', 'Hohlkreuz.'),
      seq_of(_SHF_KEYS), mb_profil(1.0, 0.25, 0.95), soll=SFX_SOLL)


# ---------- #3207 Hüftbeugerdehnung im Stehen ----------
_SHX, _SHX_KEYS = mob_halten(lambda e: LU['hands_on_hips'](sfx_pose(e)))
mb_mv('ex-standing-hip-flexors', _SHX,
      ('Schrittstellung, linker Fuß 80 cm vor dem rechten, linkes Knie 20°, rechtes Bein gestreckt auf dem Ballen; Rumpf '
       'aufrecht, Hände an den Hüften.',
       {'U21': 'Hüfte schiebt nach vorn, das linke Knie beugt.',
        'O': 'Hüfte 10 cm weiter vorn, linkes Knie 45°; halten, Dehnung vorn an der rechten Hüfte.',
        'D132': 'Langsam zurück in die Ausgangsposition.'},
       'Oberkörper aufrecht, linker Fuß flach, rechtes Bein gestreckt.', 'Hohlkreuz.'),
      seq_of(_SHX_KEYS), mb_profil(1.0, 0.25, 0.85), soll=SFX_SOLL)


# ---------- #3201 Bizepsdehnung im Stehen ----------
# Hände hinter dem Rücken verschränkt, Arme gestreckt. Die Hände steigen vom Gesäß auf 100 cm, 28 cm hinter dem Gesäß.
SBS_HAND = ((0.17, 0.82), (0.43, 1.00))            # Mitte der Hände (hinten, hoch)


def sbs_pose(e):
    import numpy as np
    e = round(e, 4)
    p = MO['HP']['retract'](SR['srh_stand'](), 6.0 + 14.0 * e)
    a, b = (np.array([0.0, *v]) for v in SBS_HAND)
    m = np.array(joint(p, 'upperarmL')) * [0, 1, 1]
    d = mb_mische(a - m, b - m, e)
    n = np.array([0.0, -abs(d[2]), -d[1]])          # Handflächen erst zum Gesäß, dann nach unten
    for sd, (g, h) in mb_gefaltet(p, m + d, 0.9 * d, n, versatz=0.016 * n).items():
        sx = 1 if sd == 'L' else -1
        p = aok_arm(p, sd, g, h, n, (sx * 1.0, 0.4, 0.0))
        p['faust' + sd] = 0.35
    return p


_SBS, _SBS_KEYS = mob_halten(sbs_pose)
mb_mv('ex-standing-biceps-stretch', _SBS,
      ('Stand, Füße hüftbreit, Knie locker, Rumpf aufrecht, Schultern unten; Hände hinter dem Gesäß verschränkt, Arme gestreckt.',
       {'U21': 'Die gestreckten Arme heben sich nach hinten oben, die Handflächen drehen nach unten.',
        'O': 'Hände 100 cm hoch hinter dem Körper; halten, Dehnung vorn in Armen, Schultern und Brust.',
        'D132': 'Langsam zurück in die Ausgangsposition.'},
       'Oberkörper aufrecht.', 'Vorbeugen.'),
      seq_of(_SBS_KEYS), mb_profil(1.10, 0.10, 0.95),
      soll={'A': {'rumpf': (0, 3), 'ellbogenR': (0, 12)}, 'O': {'rumpf': (0, 6), 'ellbogenR': (0, 12), 'griffR': (None, None, 100)}})


# ---------- Wadendehnung an der Wand: gemeinsame Haltung ----------
# Wie #3059 (Schritt 70 cm, hinteres Bein gestreckt), aber näher an der Wand: Hüftgelenke 60, dann 45 cm davor. Der Rumpf
# bleibt fast aufrecht, die Ellbogen beugen nach unten.
WST_WAND, WST_Z = 0.25, 1.38


def wst_haende(p, wand, z):
    for sd, sx in (('L', 1), ('R', -1)):            # Handfläche an der Wand, Finger nach oben
        p = aok_arm(p, sd, (sx * 0.19, -wand + 0.020, z), (sx * 0.08, -0.13, 1.0), (0.0, -1.0, 0.0), (sx * 0.45, 0.2, -1.0))
    return p


def wst_pose(e):
    e = round(e, 4)
    return wst_haende(MO['wdw_body'](e, 7.0 + 3.0 * e, 4.0), WST_WAND, WST_Z)


def wst_mv(slug, extra):
    poses, keys = mob_halten(wst_pose)
    mb_mv(slug, poses,
          ('Schrittstellung vor der Wand, linkes Sprunggelenk 25 cm davor, rechter Fuß 70 cm dahinter, beide Sohlen flach, rechtes '
           'Bein gestreckt; Hände flach auf Schulterhöhe an der Wand.',
           {'O': 'Linkes Knie beugt, Hüfte 15 cm näher an der Wand; halten, Dehnung in der rechten Wade.',
            'D132': 'Langsam zurück in die Ausgangsposition.'},
           'Rechte Ferse am Boden, rechtes Knie gestreckt, Hände.', extra),
          seq_of(keys), mb_profil(0.90, 0.20, 0.85), props=MO['wdw_wand'](WST_WAND),
          soll={'A': {'knieR': (0, 4)}, 'O': {'knieR': (0, 4)}, 'Weg': {'hueftR': ('A', 'O', (0, 15, None))}})


# ---------- #3202 Wadendehnung im Stehen ----------
wst_mv('ex-standing-calf-stretch', 'Ferse hebt; Fuß dreht aus.')


# ---------- #3204 Wadendehnung stehend (Zwillingswadenmuskel) ----------
wst_mv('ex-standing-gastrocnemius-calf-stretch', 'Ferse hebt; Fuß dreht aus.')


# ---------- #3215 Gestützte Wadendehnung ----------
wst_mv('ex-supported-calf-stretch', 'Ferse hebt ab.')


# ---------- Schollenmuskel an der Wand: gemeinsame Haltung ----------
def wsl_bein(y, z, lean, kopf=4.0):
    """Hüftgelenke y hinter dem linken Sprunggelenk, rechter Fuß 40 cm dahinter, beide Sohlen flach."""
    p = CX['body']((0.0, y, z), lean, head=kopf)
    for sd, fy in (('L', 0.0), ('R', 0.40)):
        p = aok_bein(p, sd, [joint(p, 'thigh' + sd)[0], fy, 0.088], (0.0, -1.0, 0.0))
        p['foot' + sd] = dir_to('foot' + sd, SOHLE)
    return p


def wsl_pose(e, y0, y1, knie, wand, z=1.40):
    """Hüfte von y0 nach y1, rechtes Knie von 2 auf knie Grad."""
    e = round(e, 4)
    y, lean = y0 + (y1 - y0) * e, 7.0 + 2.0 * e
    k = 2.0 + (knie - 2.0) * e
    h = _bis(lambda x: k - mb_knie(wsl_bein(y, x, lean)), 0.70, 0.9365)
    return wst_haende(wsl_bein(y, h, lean), wand, z)


# ---------- #3211 Schollenmuskel- und Achillessehnendehnung ----------
_SOA, _SOA_KEYS = mob_halten(lambda e: wsl_pose(e, 0.15, 0.12, 25.0, 0.42))
mb_mv('ex-standing-soleus-and-achilles-stretch', _SOA,
      ('Schrittstellung vor der Wand, linkes Sprunggelenk 42 cm davor, rechter Fuß 40 cm dahinter, beide Sohlen flach, rechtes '
       'Bein gestreckt; Hände flach auf Schulterhöhe an der Wand.',
       {'O': 'Das rechte Knie beugt 25° und schiebt nach vorn, die Ferse bleibt am Boden; halten, Dehnung tief in der Wade.',
        'D132': 'Langsam zurück in die Ausgangsposition.'},
       'Rechte Ferse am Boden, Hände.', 'Ferse hebt.'),
      seq_of(_SOA_KEYS), mb_profil(0.70, 0.05, 0.85), props=MO['wdw_wand'](0.42),
      soll={'A': {'knieR': (2, 3)}, 'O': {'knieR': (25, 3)}, 'Weg': {'knieR': ('A', 'O', (0, 10, None))}})


# ---------- #3212 Schollenmuskel-Dehnung im Stehen ----------
_SOL, _SOL_KEYS = mob_halten(lambda e: wsl_pose(e, 0.20, 0.10, 25.0, 0.38))
mb_mv('ex-standing-soleus-stretch', _SOL,
      ('Schrittstellung vor der Wand, linkes Sprunggelenk 38 cm davor, rechter Fuß 40 cm dahinter, beide Sohlen flach, Knie fast '
       'gestreckt; Hände flach auf Schulterhöhe an der Wand.',
       {'O': 'Beide Knie beugen, das rechte 25°, die Hüfte sinkt und schiebt 10 cm zur Wand; halten, Dehnung tief in der rechten Wade.',
        'D132': 'Langsam zurück in die Ausgangsposition.'},
       'Beide Fersen am Boden, Hände.', 'Ferse hebt.'),
      seq_of(_SOL_KEYS), mb_profil(0.70, 0.05, 0.85), props=MO['wdw_wand'](0.38),
      soll={'A': {'knieR': (2, 3), 'knieL': (2, 4)}, 'O': {'knieR': (25, 3)}, 'Weg': {'hueftR': ('A', 'O', (0, 10, None))}})


# ---------- #3206 Hüftkreisen im Stehen ----------
# Dieselbe Bewegung wie #3106 (ex-hip-circles).
_SHC, _SHC_KEYS = MO['h3106_keys']()
mb_mv('ex-standing-hip-circles', _SHC,
      ('Stand, Füße 40 cm auseinander, Knie 10°, Rumpf aufrecht, Hände an den Hüften.',
       {'R36': 'Das Becken kreist rechtsherum: vorn, rechts, hinten, links (Ø 16 cm), zwei Kreise.',
        'M': 'Durch die Mitte in die andere Richtung.',
        'L36': 'Zwei Kreise linksherum.'},
       'Kopf und Schultern über den Füßen, beide Füße am Boden.', 'Oberkörper kreist mit.'),
      seq_of(_SHC_KEYS), {'cam': [-2.5, -2.5, 1.00], 'target': [0.0, 0.0, 0.90], 'lens': 34},
      soll={'A': {'knieR': (10, 4), 'fussabstand': 40, 'rumpf': (0, 2)}, 'M': {'becken': (0, 0, None)},
            'Weg': {'hueftR': ('R18', 'R36', (0, 16, 0)), 'schulterR': ('R18', 'R36', (0, 0, 0))}})


# ---------- #3209 Seitliche Dehnung im Stehen ----------
# Hände über dem Kopf verschränkt, Handflächen oben. Der Rumpf neigt sich ab der Lende im Bogen: 1,5 s nach rechts, 1 s halten,
# 1,5 s nach links, 1 s halten, 1 s zurück. Das Becken bleibt stehen.
SLT_ANTEIL = (('spine', 0.40), ('chest', 0.75), ('upperchest', 1.0), ('neck', 1.0), ('head', 1.0), ('clavL', 1.0), ('clavR', 1.0))


def slt_pose(w):
    """w: Neigung der Schultern gegen das Becken in Grad, + nach rechts."""
    import numpy as np
    from ablauf_lib import turn
    p = SR['srh_stand']()
    for n, k in SLT_ANTEIL:
        p = turn(p, [n], -w * k, 'y')
    m = (np.array(joint(p, 'upperarmL')) + np.array(joint(p, 'upperarmR'))) / 2
    a = math.radians(w)
    d = np.array([-math.sin(a), -0.02, math.cos(a)])
    for sd, (g, h) in mb_gefaltet(p, m + d, 0.35 * d, d, versatz=0.016 * d).items():
        sx = 1 if sd == 'L' else -1
        p = aok_arm(p, sd, g, h, d, (sx * 1.0, 0.0, 0.2))
        p['faust' + sd] = 0.35
    return p


def slt_keys():
    def w(f):
        if f <= 60:
            return 25.0 * mb_weich(f / 36)
        if f <= 120:
            return 25.0 - 50.0 * mb_weich((f - 60) / 36)
        return -25.0 * (1 - mb_weich((f - 120) / 24))
    namen = {0: 'A', 36: 'R', 60: 'R2', 96: 'L', 120: 'L2'}
    b = [0, 6, 12, 18, 24, 30, 36, 60, 65, 70, 75, 81, 86, 91, 96, 120, 125, 130, 135, 140]
    return timed([(f, namen.get(f, 'K%d' % f), slt_pose(w(f))) for f in b], 144)


_SLT, _SLT_KEYS = slt_keys()
mb_mv('ex-standing-lateral-stretch', _SLT,
      ('Stand, Füße hüftbreit, Knie locker, Rumpf aufrecht; Finger über dem Kopf verschränkt, Arme gestreckt.',
       {'R': 'Oberkörper 25° nach rechts geneigt; halten, Dehnung an der linken Rumpfseite.',
        'L': 'Dann 25° nach links geneigt; halten, Dehnung an der rechten Rumpfseite.',
        'K130': 'Zurück zur Mitte.'},
       'Becken, Beine.', 'Vorbeugen.'),
      seq_of(_SLT_KEYS), {'cam': [0.0, -3.6, 1.40], 'target': [0.0, 0.0, 1.05], 'lens': 32},
      soll={'A': {'ellbogenR': (20, 14), 'ellbogenL': (20, 14)}, 'R': {'ellbogenR': (20, 14)},
            'Weg': {'hueftR': ('A', 'R', (0, 0, 0))}})


# ---------- #3210 Beckenkippen im Stehen ----------
# Schultern und Füße stehen, das Becken kippt um die Lende: 10° vor (Hohlkreuz), 10° zurück (eingerollt). Die Hüftgelenke
# weichen dabei 3 cm nach hinten bzw. vorn aus.
def spt_pose(w):
    """w: Kippung des Beckens in Grad, + nach vorn."""
    from lib import torso
    ruhe = SPT_RUHE
    p = dict(torso(w, spine=-0.45 * w, chest=0.0, head=0.0), upperchest=0.0, neck=0.0, dx=0.0, dy=0.0, dz=0.0)
    d = [joint(ruhe, 'chest')[i] - joint(p, 'chest')[i] for i in range(3)]
    p = dict(p, dx=d[0], dy=d[1], dz=d[2])
    for sd, sx in (('L', 1), ('R', -1)):
        p = aok_bein(p, sd, [sx * 0.125, 0.0, 0.088], (0.0, -1.0, 0.0))
        p['foot' + sd] = dir_to('foot' + sd, SOHLE)
    return LU['hands_on_hips'](p)


SPT_RUHE = CX['stand'](0.0, {'L': (0.125, 0.0), 'R': (-0.125, 0.0)}, 20.0)


def spt_keys():
    def w(f):
        if f <= 24:
            return 10.0 * mb_weich(f / 24)
        if f <= 48:
            return 10.0 - 20.0 * mb_weich((f - 24) / 24)
        return -10.0 * (1 - mb_weich((f - 126) / 18))
    namen = {0: 'A', 24: 'V', 48: 'O', 126: 'O2'}
    return timed([(f, namen.get(f, 'K%d' % f), spt_pose(w(f)))
                  for f in (0, 5, 10, 14, 19, 24, 29, 33, 38, 43, 48, 126, 131, 135, 140)], 144)


_SPT, _SPT_KEYS = spt_keys()
mb_mv('ex-standing-pelvic-tilt', _SPT,
      ('Stand, Füße hüftbreit, Knie leicht gebeugt, Rumpf aufrecht, Hände an den Hüften.',
       {'V': 'Becken 10° nach vorn gekippt, leichtes Hohlkreuz.',
        'O': 'Becken 10° zurückgekippt, Steißbein nach vorn, Gesäß und Bauch fest.',
        'O2': 'Eingerollt gehalten.'},
       'Oberkörper, Füße.', 'Oberkörper schaukelt.'),
      seq_of(_SPT_KEYS), mb_profil(1.0, 0.0, 0.92, lens=36),
      soll={'A': {'knieR': (18, 5)}, 'Weg': {'schulterR': ('V', 'O', (0, 0, 0)), 'hueftR': ('V', 'O', (0, 6, 0))}})


# ---------- #3213 Zehenberühren im Stehen ----------
# Beine gestreckt, Vorbeugen aus Hüfte und rundem Rücken (STT_LEAN gelöst), bis die Fingerspitzen an den Zehen liegen.
STT_RUND = 34.0


def stt_rumpf(e, lean):
    rnd = STT_RUND * e

    def hoch(z):
        q = CX['body']((0.0, 0.11 * e, z), lean, head=lean)
        for sd, sx in (('L', 1), ('R', -1)):
            q = aok_bein(q, sd, [sx * 0.125, 0.0, 0.088], (0.0, -1.0, 0.0))
            q['foot' + sd] = dir_to('foot' + sd, SOHLE)
        return q
    p = hoch(_bis(lambda z: 9.0 - max(mb_knie(hoch(z), sd) for sd in 'LR'), 0.70, 0.95))
    p.update(spine=lean + rnd / 3, chest=lean + rnd, upperchest=lean + rnd, neck=lean + rnd, head=lean + rnd)
    from ablauf_lib import turn
    for sd in 'LR':
        p['clav' + sd] = turn(p, ['clav' + sd], rnd, 'x')['clav' + sd]
    return p


def stt_ziel(sx):
    return [sx * 0.125, -0.185, 0.050]


def stt_weit(lean):
    p = stt_rumpf(1.0, lean)
    return max(math.dist(joint(p, 'upperarm' + sd), stt_ziel(sx)) for sd, sx in (('L', 1), ('R', -1)))


STT_LEAN = _bis(lambda a: mb_lang('R') + 0.96 * CX['_blen']('handR') - stt_weit(a), 60.0, 125.0)


def stt_pose(e):
    import numpy as np
    e = round(e, 4)
    p = stt_rumpf(e, STT_LEAN * e)
    for sd, sx in (('L', 1), ('R', -1)):
        S = np.array(joint(p, 'upperarm' + sd))
        d = np.array(stt_ziel(sx)) - S
        a = mb_mische([sx * 0.13, -0.02, -1.0], d, e)
        p = mb_arm(p, sd, a, [-sx, 0.0, 0.0], pole=(sx * 0.6, 0.4, 0.3))
    return p


_STT, _STT_KEYS = _updown(stt_pose, 34, 0, 38)
mb_mv('ex-standing-toe-touches', _STT,
      ('Stand, Füße hüftbreit, Knie fast gestreckt, Rumpf aufrecht, Arme hängen.',
       {'U21': 'Der Oberkörper beugt sich aus der Hüfte vor, die Hände gleiten vor den Beinen nach unten.',
        'O': 'Fingerspitzen an den Zehen, Knie gestreckt.',
        'D58': 'Langsam aufrichten.'},
       'Knie gestreckt, Füße.', 'Ruck.'),
      seq_of(_STT_KEYS), mb_profil(0.90, 0.0, 0.85),
      soll={'A': {'knieR': (4, 6), 'rumpf': (0, 3)}, 'O': {'knieR': (4, 6), 'knieL': (4, 6), 'ellbogenR': (0, 8)}})


# ---------- Gemeinsame Helfer: Sitz, Bauch- und Seitenlage ----------
def mb_ellbogen(p, sd, E, v, flaeche):
    """Oberarm in Richtung E, Unterarm von dort in Richtung v (Hand in Verlängerung), Handfläche nach flaeche."""
    import armdrehung as A
    import numpy as np
    S = np.array(joint(p, 'upperarm' + sd))
    u, v = A._norm(np.array(E, float) - S), A._norm(np.array(v, float))
    ziel = S + CX['_blen']('upperarm' + sd) * u + CX['_blen']('forearm' + sd) * v
    return aok_arm(p, sd, ziel, v, flaeche, u, bis=0.0)


def mb_bein_lang(p, sd, d, pole, luft=3e-4, fuss=0.0):
    """Gestrecktes Bein in Richtung d, Kniescheibe nach pole."""
    import armdrehung as A
    import numpy as np
    L = CX['_blen']('thigh' + sd) + CX['_blen']('shin' + sd) - luft
    return aok_bein(p, sd, np.array(joint(p, 'thigh' + sd)) + L * A._norm(np.array(d, float)), pole, fuss)


def mb_sitzbein(p, sd, x, fuss=0.0, z=0.075):
    """Bein lang am Boden nach vorn, Sprunggelenk bei x."""
    H = joint(p, 'thigh' + sd)
    L = CX['_blen']('thigh' + sd) + CX['_blen']('shin' + sd) - 3e-4
    return aok_bein(p, sd, [x, H[1] - math.sqrt(L * L - (x - H[0]) ** 2 - (H[2] - z) ** 2), z], (0.0, 0.0, 1.0), fuss)


# ---------- #3195 Wadendehnung im Sitzen durch Anziehen der Zehen ----------
SCD_LEAN = -32.0


def scd_pose(e):
    e = round(e, 4)
    p = CX['body']((0.0, 0.0, 0.10), SCD_LEAN, head=4.0)
    p = mb_sitzbein(p, 'R', -0.10, 10.0 - 30.0 * e)
    p = aok_bein(p, 'L', (0.12, -0.50, 0.088), (0.0, -0.3, 1.0))
    p['footL'] = dir_to('footL', SOHLE)
    for sd, sx in (('L', 1), ('R', -1)):          # Hände flach hinter dem Gesäß, Ellbogen fast gestreckt
        S = joint(p, 'upperarm' + sd)
        y = S[1] + math.sqrt((mb_lang(sd) - 0.004) ** 2 - (S[2] - 0.045) ** 2 - 0.05 ** 2)
        p = aok_arm(p, sd, (S[0] + sx * 0.05, y, 0.045), (sx * 0.75, 0.65, -0.12), (0.0, 0.0, -1.0), (sx * 0.4, 1.0, 0.0), bis=0.0)
    return p


_SCD, _SCD_KEYS = mob_halten(scd_pose)
mb_mv('ex-sitting-calf-stretch-dorsiflexion', _SCD,
      ('Sitz auf der Matte, linkes Knie aufgestellt, rechtes Bein gestreckt, Fuß locker; Hände hinter dem Gesäß aufgestützt.',
       {'O': 'Die rechten Zehen ziehen aktiv zum Körper; halten, leichte Dehnung in der Wade.',
        'D132': 'Langsam zurück in die Ausgangsposition.'},
       'Rechtes Knie gestreckt am Boden, Rumpf.', 'Knie beugt.'),
      seq_of(_SCD_KEYS), {'cam': [-2.9, -0.35, 0.55], 'target': [0.0, -0.35, 0.36], 'lens': 34, 'knoechel': (0.07, 0.03)},
      props=[G.matte((0.0, -0.40), 'y')],
      soll={'A': {'knieR': (2, 4), 'ellbogenR': (20, 8)}, 'O': {'knieR': (2, 4)}, 'Weg': {'knieR': ('A', 'O', (0, 0, 0))}})


# ---------- #3196 Skydiver mit Armen in T-Haltung ----------
# Bauchlage: Brust, gestreckte Arme (Daumen oben) und Beine heben sich 10 cm, dann öffnen und schließen die Beine zweimal.
def sky_pose(e, auf):
    e = round(e, 4)
    p = SR['upb_body'](0.95 * e)
    for sd, sx in (('L', 1), ('R', -1)):
        hoch = math.radians(-3.0 + 9.0 * e)
        q = math.asin((0.04 + 0.26 * auf - sx * joint(p, 'thigh' + sd)[0]) / 0.849)
        p = mb_bein_lang(p, sd, [sx * math.sin(q), math.cos(q) * math.cos(hoch), math.cos(q) * math.sin(hoch)], (0.0, 0.0, -1.0), fuss=55.0)
        S = joint(p, 'upperarm' + sd)
        z = 0.080 + 0.09 * e
        w = math.asin((z - S[2]) / mb_lang(sd))
        p = mb_arm(p, sd, [sx * math.cos(w), 0.0, math.sin(w)], [0.0, -1.0, 0.0], pole=(0.0, 1.0, 0.0))
    return p


def sky_keys():
    def bei(f):
        e = mb_weich(f / 24) if f < 72 else 1 - mb_weich((f - 120) / 24)
        return sky_pose(e, 0.5 - 0.5 * math.cos(2 * math.pi * min(1.0, max(0.0, (f - 24) / 96)) * 2))
    namen = {0: 'A', 24: 'O', 48: 'W', 72: 'O2', 96: 'W2', 120: 'O3'}
    return timed([(f, namen.get(f, 'K%d' % f), bei(f)) for f in range(0, 144, 6)], 144)


_SKY, _SKY_KEYS = sky_keys()
mb_mv('ex-skydiver-with-arms-in-t-position', _SKY,
      ('Bauchlage auf der Matte, Arme seitlich gestreckt, Daumen oben, Beine gestreckt zusammen, Blick zum Boden.',
       {'O': 'Brust, Arme und Füße etwa 10 cm vom Boden gelöst.',
        'W': 'Gestreckte Beine öffnen auf 60 cm und schließen wieder, zweimal.',
        'K132': 'Langsam ablegen.'},
       'Arme, Kopf, Rumpf.', 'Kopf in den Nacken.'),
      seq_of(_SKY_KEYS), {'cam': [-1.7, 2.5, 1.75], 'target': [0.0, 0.05, 0.12], 'lens': 32}, ground='floor',
      props=[G.matte((0.0, 0.10), 'y')],
      soll={'O': {'knieR': (0, 4), 'ellbogenR': (0, 8)}, 'W': {'fussabstand': (60, 3), 'knieR': (0, 4)},
            'Weg': {'schulterR': ('O', 'W', (0, 0, 0))}})


# ---------- #3197 Schulter-Innenrotation in Seitlage ----------
# Linke Seitlage, linker Oberarm 90° nach vorn am Boden, Unterarm 90° dazu. Die rechte Hand liegt am linken Handgelenk und drückt
# den Unterarm von senkrecht 60° nach unten zu den Füßen. Kopf liegt auf einem Kissen (Helm).
SLP_KIPP, SLP_KOPF = -5.5, -4.0


def slp_pose(e):
    import numpy as np
    from ablauf_lib import turn
    e = round(e, 4)
    p = MO['HA']['clam_base']()
    z, k = joint(p, 'thighL')[2], list(MO['CF']['UPPER']) + ['spine', 'root']
    p = turn(p, k, SLP_KIPP, 'y')                   # die Schultern sind breiter als das Becken: Rumpf zum Kopf hin ansteigend
    p = turn(p, ['neck', 'head'], SLP_KOPF, 'y')
    p = dict(p, dz=p['dz'] + z - joint(p, 'thighL')[2])
    S = np.array(joint(p, 'upperarmL'))
    f = np.sign(joint(p, 'thighL')[0] - S[0])        # Richtung zu den Füßen
    u = np.array([0.0, -math.sqrt(CX['_blen']('upperarmL') ** 2 - (S[2] - 0.06) ** 2), 0.06 - S[2]])
    w = math.radians(60.0 * e)
    d, n = np.array([f * math.sin(w), 0.0, math.cos(w)]), np.array([f * math.cos(w), 0.0, -math.sin(w)])
    p = mb_ellbogen(p, 'L', S + u, d, n)
    W = np.array(joint(p, 'handL'))
    g = W - 0.015 * d - 0.050 * n
    return aok_arm(p, 'R', g, [0.0, -1.0, 0.0] - 0.25 * n, n, (f * 0.7, 0.2, 0.8))


_SLP, _SLP_KEYS = mob_halten(slp_pose)
mb_mv('ex-sleeper-stretch', _SLP,
      ('Linke Seitlage auf der Matte, Hüften und Knie gebeugt; linker Oberarm 90° vor dem Körper am Boden, Unterarm zeigt '
       'senkrecht nach oben, rechte Hand am linken Handrücken.',
       {'U21': 'Die rechte Hand drückt den linken Unterarm zu den Füßen nach unten.',
        'O': 'Unterarm 60° gedreht, Hand etwa 20 cm über dem Boden; halten, Dehnung hinten an der linken Schulter.',
        'D132': 'Langsam zurück in die Ausgangsposition.'},
       'Linke Schulter und linker Ellbogen am Boden, Rumpf.', 'Rumpf rollt nach hinten.'),
      seq_of(_SLP_KEYS), {'cam': [-0.2, -2.7, 0.95], 'target': [-0.2, 0.0, 0.25], 'lens': 34}, ground='floor',
      props=[G.matte((-0.25, -0.12))],
      soll={'A': {'ellbogenL': (90, 4)}, 'O': {'ellbogenL': (90, 4)}, 'Weg': {'ellbogenL': ('A', 'O', (0, 0, 0))}})


# ---------- #3199 Sphinx ----------
# Bauchlage auf den Unterarmen. Die Handgelenke bleiben am Platz; hebt sich die Brust, gleiten die Ellbogen von schräg außen am
# Boden unter die Schultern (|Schulter–Ellbogen| und |Ellbogen–Handgelenk| fest).
SPX_Z, SPX_W = 0.050, 0.045


def spx_hoch(k):
    return joint(MO['cob_rumpf'](k), 'upperarmR')[2] - SPX_Z - CX['_blen']('upperarmR')


SPX_K = _bis(lambda k: -spx_hoch(k), 0.0, 1.2)
SPX_Y = joint(MO['cob_rumpf'](SPX_K), 'upperarmR')[1]


def spx_pose(e):
    import numpy as np
    p = MO['cob_rumpf'](SPX_K * round(e, 4))
    for sd, sx in (('L', 1), ('R', -1)):
        S, a, b = np.array(joint(p, 'upperarm' + sd)), CX['_blen']('upperarm' + sd), CX['_blen']('forearm' + sd)
        W = np.array([joint(p, 'upperarm' + sd)[0], SPX_Y - math.sqrt(b * b - (SPX_Z - SPX_W) ** 2), SPX_W])
        r = math.sqrt(max(0.0, a * a - (S[2] - SPX_Z) ** 2))
        q = W[:2] - S[:2]                             # Kreisschnitt am Boden, Ellbogen außen
        d, b2 = float(np.linalg.norm(q)), b * b - (SPX_Z - SPX_W) ** 2
        t = (r * r - b2 + d * d) / (2 * d)
        h = math.sqrt(max(0.0, r * r - t * t))
        quer = np.array([q[1], -q[0]]) / d
        quer = quer if quer[0] * sx > 0 else -quer
        E = np.array([*(S[:2] + t * q / d + h * quer), SPX_Z])
        p = mb_ellbogen(p, sd, E, W - E, [0.0, 0.0, -1.0])
        p = dict(p, **{'hand' + sd: MO['mob_hand'](p, sd, W, [0, 0, 1], [0.0, -1.0, -0.05], [0.0, 0.0, -1.0])['hand' + sd]})
    return p


_SPX, _SPX_KEYS = mob_halten(spx_pose)
mb_mv('ex-sphinx', _SPX,
      ('Bauchlage auf der Matte, Beine lang; Unterarme neben dem Kopf am Boden, Handflächen unten, Blick zum Boden.',
       {'U21': 'Die Unterarme drücken, die Brust hebt sich, die Ellbogen gleiten unter die Schultern.',
        'O': 'Oberarme senkrecht, Brust gehoben, Blick nach vorn; halten, sanfte Streckung im Rücken.',
        'D132': 'Langsam ablegen.'},
       'Becken und Beine am Boden, Hände.', 'Schultern sinken ein.'),
      seq_of(_SPX_KEYS), {'cam': [-3.1, 0.0, 0.50], 'target': [0.0, 0.0, 0.25], 'lens': 34}, ground='floor',
      props=[G.matte((0.0, 0.20), 'y')], soll={'O': {'ellbogenR': (90, 6), 'ellbogenL': (90, 6)}})


# ---------- #3200 Wirbelsäulendehnung im Drehsitz ----------
def sps_pose(e):
    import numpy as np
    from ablauf_lib import turn
    e = round(e, 4)
    p = CX['body']((0.0, 0.0, 0.10), 0.0, head=0.0)
    p = mb_sitzbein(p, 'L', 0.09)
    p = aok_bein(p, 'R', (0.235, -0.44, 0.088), (-0.25, -0.2, 1.0))
    p['footR'] = dir_to('footR', [0.10, -0.98, -0.148])
    for n, k in (('spine', 0.33), ('chest', 0.7), ('upperchest', 1.0), ('neck', 1.1), ('head', 1.2), ('clavL', 1.0), ('clavR', 1.0)):
        p = turn(p, [n], -60.0 * e * k, 'z')
    K, S = np.array(joint(p, 'shinR')), np.array(joint(p, 'upperarmL'))

    def ell(z):                                       # Ellbogen außen neben dem Knie
        return np.array([K[0] - 0.090, K[1] - 0.05, z])
    z1 = _bis(lambda z: CX['_blen']('upperarmL') - math.dist(S, ell(z)), S[2] - 0.29, S[2] - 0.02) if e > 0.5 else K[2] - 0.05
    q = aok_arm(p, 'L', K + [0.045, -0.055, 0.075], [-0.9, -0.35, -0.25], (0.0, 0.35, -1.0), (1.0, 0.2, -0.5))   # Hand auf dem Knie
    E0, W0 = np.array(joint(q, 'forearmL')), np.array(joint(q, 'handL'))
    ziel = mb_mische(E0 - S, ell(z1) - S, mb_weich(e / 0.95))
    v = mb_mische(W0 - E0, np.array(joint(p, 'thighR')) - K + [-0.10, 0.0, 0.0], mb_weich(e / 0.95))
    p = mb_ellbogen(p, 'L', S + ziel, v, mb_mische([-0.5, 0.2, -0.6], [1.0, 0.3, 0.0], mb_weich(e / 0.95)))
    S = joint(p, 'upperarmR')
    g = (1 - e) * np.array([-0.30, 0.13, 0.045]) + e * np.array([-0.10, 0.33, 0.045]) + np.array([0, 0, 0.05 * math.sin(math.pi * e)])
    return aok_arm(p, 'R', g, [-0.5 + 0.2 * e, 0.8, -0.1], (0.0, 0.0, -1.0), (-0.4, 1.0, 0.1), bis=0.0)


_SPS, _SPS_KEYS = mob_halten(sps_pose)
mb_mv('ex-spinal-stretch', _SPS,
      ('Sitz auf der Matte, linkes Bein gestreckt, rechter Fuß außen neben dem linken Knie; linke Hand am rechten Knie, rechte Hand '
       'neben dem Gesäß.',
       {'U21': 'Der Oberkörper dreht nach rechts, die rechte Hand setzt hinter dem Gesäß auf.',
        'O': 'Schultern 60° nach rechts gedreht, linker Ellbogen außen am rechten Knie, Blick nach rechts; halten.',
        'D132': 'Langsam zurück in die Ausgangsposition.'},
       'Rücken aufrecht, Beine.', 'Rundrücken.'),
      seq_of(_SPS_KEYS), {'cam': [-0.5, -3.0, 0.95], 'target': [0.0, -0.1, 0.42], 'lens': 34, 'knoechel': (0.07, 0.03)},
      props=[G.matte((0.0, -0.40), 'y')],
      soll={'A': {'knieL': (2, 4), 'rumpf': (0, 3)}, 'O': {'knieL': (2, 4), 'rumpf': (0, 4)}, 'Weg': {'knieR': ('A', 'O', (0, 0, 0))}})


# ---------- #3203 Quadrizeps-Dehnung mit erhöhtem Fuß ----------
SEQ_FUSS = (-0.10, 0.665, 0.495)                     # rechtes Sprunggelenk, Fußrücken auf dem Polster


def seq_pose(e):
    from ablauf_lib import turn
    e = round(e, 4)

    def stand(z):
        q = CX['body']((0.0, 0.02, z), 0.0, head=0.0)
        q = turn(q, ['root'], -7.0 * e, 'x')
        q = aok_bein(q, 'L', (0.10, 0.0, 0.088), (0.0, -1.0, 0.0))
        return dict(q, footL=dir_to('footL', SOHLE))
    p = stand(_bis(lambda z: 6.0 + 24.0 * e - mb_knie(stand(z), 'L'), 0.70, 0.96))
    p = aok_bein(p, 'R', SEQ_FUSS, (0.0, -0.6, -1.0))
    p = mob_fuss(p, 'R', [0.0, 1.0, -0.12], [0.0, 0.12, 1.0])
    return LU['hands_on_hips'](p)


_SEQ, _SEQ_KEYS = mob_halten(seq_pose)
mb_mv('ex-standing-elevated-quad-stretch', _SEQ,
      ('Stand mit dem Rücken zur Bank, rechter Fußrücken auf dem Polster hinter dem Körper, linkes Bein fast gestreckt, Hände an den '
       'Hüften.',
       {'O': 'Linkes Knie beugt auf 30°, das Becken rollt ein, das rechte Knie sinkt nach unten; halten, Dehnung vorn rechts.',
        'D132': 'Langsam zurück in die Ausgangsposition.'},
       'Oberkörper aufrecht, linker Fuß flach, rechter Fuß auf der Bank.', 'Hohlkreuz.'),
      seq_of(_SEQ_KEYS), mb_profil(0.80, 0.25, 0.85), props=G.flachbank(0.0, 0.70 + 0.145, laengs='x'),
      soll={'A': {'knieL': (6, 3), 'rumpf': (0, 3)}, 'O': {'knieL': (30, 3), 'rumpf': (0, 4)}})


# ---------- #3205 Beinbeuger- und Wadendehnung im Stehen ----------
# Rechte Ferse 40 cm vor dem linken Fuß, Bein gestreckt, Zehen hoch. Die Hüftgelenke schieben zurück; dafür beugt das linke Knie
# von 20 auf 45°, das rechte Bein bleibt gestreckt.
SHC_Y = (-0.19, -0.075)


def shc_pose(e):
    import numpy as np
    e = round(e, 4)
    y, lean = SHC_Y[0] + (SHC_Y[1] - SHC_Y[0]) * e, 20.0 + 25.0 * e
    F = (-0.10, -0.40, 0.090)
    p = CX['body']((0.0, y, 0.9), lean, head=0.6 * lean)
    H, L = joint(p, 'thighR'), CX['_blen']('thighR') + CX['_blen']('shinR') - 4e-4
    p = dict(p, dz=p['dz'] + F[2] + math.sqrt(L * L - (H[0] - F[0]) ** 2 - (H[1] - F[1]) ** 2) - H[2])
    p = aok_bein(p, 'R', F, (0.0, -0.5, 1.0))
    p = mob_fuss(p, 'R', [0.0, -0.80, 0.60], [0.0, -0.60, -0.80])
    p = aok_bein(p, 'L', (0.10, 0.0, 0.088), (0.0, -1.0, 0.0))
    p['footL'] = dir_to('footL', SOHLE)
    H, K = np.array(joint(p, 'thighL')), np.array(joint(p, 'shinL'))
    d = (K - H) / np.linalg.norm(K - H)
    n = np.array([0.0, d[2], -d[1]])                  # Streckseite des Oberschenkels
    n = n / np.linalg.norm(n) * (1 if n[1] < 0 else -1)
    for sd, sx, t in (('L', 1, 0.72), ('R', -1, 0.60)):
        p = aok_arm(p, sd, H + t * (K - H) + 0.078 * n + np.array([0.02 if sd == 'L' else -0.03, 0, 0]),
                    d + np.array([-sx * 0.55, 0.0, 0.0]), -n, (sx * 0.9, 0.5, 0.2))
    return p


_SHM, _SHM_KEYS = mob_halten(shc_pose)
mb_mv('ex-standing-hamstring-and-calf-stretch', _SHM,
      ('Schrittstellung, rechte Ferse 40 cm vor dem linken Fuß, Zehen hoch, rechtes Bein gestreckt; linkes Knie 20°, Rumpf leicht '
       'vorgeneigt, Hände auf dem linken Oberschenkel.',
       {'O': 'Hüfte 12 cm zurück und tiefer, Rumpf mit geradem Rücken 45° vor; halten, Dehnung hinten am rechten Bein.',
        'D132': 'Langsam zurück in die Ausgangsposition.'},
       'Rechtes Knie gestreckt, Ferse am Platz, Rücken gerade.', 'Rundrücken.'),
      seq_of(_SHM_KEYS), mb_profil(1.0, -0.15, 0.80),
      soll={'A': {'knieR': (2, 4), 'knieL': (20, 4), 'rumpf': (20, 3)}, 'O': {'knieR': (2, 4), 'rumpf': (45, 3)},
            'Weg': {'hueftR': ('A', 'O', (0, -11.5, None))}})


# ---------- #3208 Tractus-Dehnung im Stehen ----------
# Rechter Fuß hinter dem linken gekreuzt, 20 cm weiter links als im Stand, auf dem Ballen. Das Becken schiebt 12 cm nach rechts, der
# Rumpf neigt sich 10° nach links; die rechte Hand hält sich an der Stuhllehne.
SIT_FUSS, SIT_H = (0.10, 0.16), (-0.50, -0.04, 0.925)


def sit_pose(e, w=None):
    from ablauf_lib import turn
    e = round(e, 4)

    def stand(z):
        q = CX['body']((-0.12 * e, 0.02, z), 0.0, head=0.0)
        q = aok_bein(q, 'L', (0.02, 0.0, 0.088), (0.0, -1.0, 0.0))
        return dict(q, footL=dir_to('footL', SOHLE))
    p = stand(_bis(lambda z: 6.0 - mb_knie(stand(z), 'L'), 0.70, 0.96))
    for n, k in (('spine', 0.5), ('chest', 0.8), ('upperchest', 1.0), ('neck', 0.8), ('head', 0.6), ('clavL', 1.0), ('clavR', 1.0)):
        p = turn(p, [n], 14.0 * e * k, 'y')
    w = SIT_W if w is None else w
    dy, z = mb_ballen(w)
    p = aok_bein(p, 'R', (SIT_FUSS[0], SIT_FUSS[1] + dy, z), (-0.1, -1.0, 0.0))
    p['footR'] = dir_to('footR', [0.0, -math.cos(math.radians(w)), -math.sin(math.radians(w))])
    p = LU['hands_on_hips'](p)
    return aok_arm(p, 'R', SIT_H, (-0.25, -0.95, -0.15), (0.0, 0.0, -1.0), (-0.3, 1.0, -0.2))


SIT_W = _bis(lambda w: mb_knie(sit_pose(1.0, w), 'R') - 6.0, 8.5, 70.0)
_SIT, _SIT_KEYS = mob_halten(sit_pose)
mb_mv('ex-standing-it-band-stretch', _SIT,
      ('Stand neben dem Stuhl, rechte Hand auf der Lehne, linke Hand an der Hüfte; rechter Fuß hinter dem linken gekreuzt, auf dem '
       'Ballen.',
       {'O': 'Becken 12 cm nach rechts geschoben, Oberkörper leicht nach links geneigt; halten, Dehnung außen an der rechten Hüfte.',
        'D132': 'Langsam zurück in die Ausgangsposition.'},
       'Füße, rechte Hand.', 'Vorbeugen.'),
      seq_of(_SIT_KEYS), {'cam': [0.0, -3.5, 1.00], 'target': [-0.12, 0.0, 0.88], 'lens': 32},
      props=G.stuhl((SIT_H[0], SIT_H[1]), 'rechts'),
      soll={'A': {'knieL': (6, 3)}, 'O': {'knieL': (6, 3), 'knieR': (6, 4)}, 'Weg': {'hueftR': ('A', 'O', (-12, 0, None)), 'griffR': ('A', 'O', (0, 0, 0))}})


# ---------- Gemeinsame Helfer: Arme heben, Drehen, Neigen ----------
def mb_flaeche(sd, v, ziel, t):
    """Handfläche beim Schwenk des Arms in der Frontalebene: unten zum Körper, waagrecht nach unten; dreht mit t = 0 … 1 um den Arm
    nach ziel."""
    sx, t = 1 if sd == 'L' else -1, math.pi / 2 * t
    a = math.atan2(sx * v[0], -v[2])
    f = [-sx * math.cos(a), 0.0, -math.sin(a)]
    return [math.cos(t) * f[i] + math.sin(t) * ziel[i] for i in range(3)]


def mb_bogen(p, sd, e, u1, v1, flaeche):
    """Arm vom Hängen seitlich hoch nach u1 (Oberarm) und v1 (Unterarm): Beide Winkel laufen in der Frontalebene außen herum,
    die Handfläche dreht von innen nach flaeche."""
    sx = 1 if sd == 'L' else -1

    def teile(d):
        n = math.sqrt(sum(x * x for x in d))
        return math.degrees(math.atan2(sx * d[0], -d[2])) % 360.0, d[1] / n

    def richtung(w0, ziel):
        w1, y1 = teile(ziel)
        w, y = math.radians(w0 + (w1 - w0) * e), y1 * e
        k = math.sqrt(1 - y * y)
        return [sx * k * math.sin(w), y, -k * math.cos(w)]
    S, u, v = joint(p, 'upperarm' + sd), richtung(9.0, u1), richtung(12.0, v1)
    return mb_ellbogen(p, sd, [S[i] + u[i] for i in range(3)], v, mb_flaeche(sd, v, flaeche, mb_weich(1.2 * e)))


def mb_drehen(p, w):
    """Oberkörper um w Grad nach links gedreht, das Becken bleibt stehen."""
    from ablauf_lib import turn
    for n, k in (('spine', 0.33), ('chest', 0.7), ('upperchest', 1.0), ('neck', 1.0), ('head', 1.0), ('clavL', 1.0), ('clavR', 1.0)):
        p = turn(p, [n], w * k, 'z')
    return p


def mb_neigen(p, w):
    """Oberkörper samt Armen um w Grad nach links geneigt, das Becken bleibt stehen."""
    from ablauf_lib import turn
    p = turn(turn(p, ['spine'], 0.4 * w, 'y'), ['chest'], 0.75 * w, 'y')
    return turn(p, [b for b in MO['CF']['UPPER'] if b != 'chest'], w, 'y')


def mb_wechsel(w, voll, halt=24, hin=36, quer=36, los=24):
    """Bildwert: 0 → w, halten, → −w, halten, → 0."""
    a, b, c = hin + halt, hin + halt + quer, hin + 2 * halt + quer

    def bei(f):
        if f <= a:
            return w * mb_weich(f / hin)
        if f <= c:
            return w - 2 * w * mb_weich((f - a) / quer)
        return -w * (1 - mb_weich((f - c) / los))
    assert c + los == voll and b < c
    return bei


# ---------- #3214 Bauch einziehen (Stomach Vacuum) ----------
# Die Figur hat keine bewegliche Bauchdecke. Gezeigt wird, was das Skelett mitmacht: Beim Ausatmen sinken Brustkorb und Schultern,
# beim Einziehen rollt das Becken leicht ein, die Lende wird flach und der Nabel wandert nach hinten.
def svc_pose(aus, ein):
    from ablauf_lib import turn
    p = spt_pose(-8.0 * ein)
    for n, k in (('chest', 4.0), ('upperchest', 7.0), ('clavL', 7.0), ('clavR', 7.0), ('neck', 5.0), ('head', 2.0)):
        p = turn(p, [n], k * aus, 'x')
    for sd, sx in (('L', 1), ('R', -1)):
        p = turn(p, ['clav' + sd], sx * 5.0 * aus, 'y')
    return LU['hands_on_hips'](p)


def svc_keys():
    namen = {0: 'A', 36: 'AUS', 60: 'O', 120: 'O2'}
    return timed([(f, namen.get(f, 'K%d' % f), svc_pose(mb_weich(f / 36) * (1 - mb_weich((f - 120) / 24)),
                                                       mb_weich((f - 36) / 24) * (1 - mb_weich((f - 120) / 24))))
                  for f in (0, 6, 12, 18, 24, 30, 36, 42, 48, 54, 60, 120, 126, 132, 138)], 144)


_SVC, _SVC_KEYS = svc_keys()
mb_mv('ex-stomach-vacuum', _SVC,
      ('Stand, Füße hüftbreit, Knie locker, Rumpf aufrecht, Hände an den Hüften.',
       {'AUS': 'Vollständig ausgeatmet: Brustkorb und Schultern sind gesunken.',
        'O': 'Bauchnabel nach innen oben gezogen, Lende flach; halten.',
        'K132': 'Lösen und einatmen.'},
       'Füße, Kopf über dem Becken.', 'Rundrücken; Luft holen.'),
      seq_of(_SVC_KEYS), mb_profil(1.0, 0.0, 1.05, lens=42),
      soll={'A': {'rumpf': (0, 3)}, 'O': {'rumpf': (0, 6)}, 'Weg': {'knoechelR': ('A', 'O', (0, 0, 0))}})


# ---------- #3220 Rumpfdrehung im Stehen (Dehnung) ----------
def trs_pose(w):
    from ablauf_lib import turn
    p = CX['stand'](0.0, {'L': (0.225, 0.0), 'R': (-0.225, 0.0)}, 5.0)
    p = LU['hands_on_hips'](p)
    return turn(turn(turn(p, ['spine'], 0.33 * w, 'z'), ['chest'], 0.7 * w, 'z'), [b for b in MO['CF']['UPPER'] if b != 'chest'], w, 'z')


_TRS_W = mb_wechsel(45.0, 144)
_TRS, _TRS_KEYS = timed([(f, {0: 'A', 36: 'L', 60: 'L2', 96: 'R', 120: 'R2'}.get(f, 'K%d' % f), trs_pose(_TRS_W(f)))
                         for f in (0, 6, 12, 18, 24, 30, 36, 60, 66, 72, 78, 84, 90, 96, 120, 125, 130, 135, 140)], 144)
mb_mv('ex-torso-rotation-stretch', _TRS,
      ('Stand, Füße 45 cm auseinander, Rumpf aufrecht, Hände in den Hüften.',
       {'L': 'Schultern und Kopf 45° nach links gedreht; halten.',
        'R': 'Dann 45° nach rechts; halten.',
        'K130': 'Zurück zur Mitte.'},
       'Becken und Füße.', 'Becken dreht mit.'),
      seq_of(_TRS_KEYS), {'cam': [-0.9, -2.7, 2.35], 'target': [0.0, 0.0, 0.95], 'lens': 32},
      soll={'A': {'fussabstand': (45, 2), 'rumpf': (0, 2)}, 'Weg': {'hueftR': ('L', 'R', (0, 0, 0))}})


# ---------- Trizepsdehnung über Kopf: gemeinsame Haltung (#3222, #3223) ----------
# Der Oberarm steht neben dem Helm (Ø 34 cm) und leicht dahinter, der Unterarm hängt hinter dem Kopf herab, die Hand liegt oben
# zwischen den Schulterblättern. Die linke Hand greift hinter dem Kopf herum an den rechten Ellbogen.
def tzd_pose(e, zug):
    """e: Arme heben, zug: Ellbogen nach hinten gezogen (beide 0–1)."""
    import numpy as np
    from ablauf_lib import turn
    p = SR['srh_stand']()
    p = turn(turn(p, ['neck'], 16.0 * e, 'x'), ['head'], 8.0 * e, 'x')
    S = np.array(joint(p, 'upperarmR'))
    u = np.array([-0.24, 0.30 + 0.16 * zug, 0.90])
    u = u / np.linalg.norm(u)
    E = S + CX['_blen']('upperarmR') * u
    p = mb_bogen(p, 'R', e, u, np.array([-0.03, 0.215, 1.38]) - E, [0.0, -1.0, 0.0])
    q = aok_arm(p, 'L', E + np.array([0.045, 0.055, 0.005]), [-1.0, 0.0, 0.10], [0.0, -1.0, 0.0], (0.1, 0.7, 0.9))
    a, b, c = (np.array(joint(q, n)) for n in ('upperarmL', 'forearmL', 'handL'))
    p = mb_bogen(p, 'L', e, b - a, c - b, [0.0, -1.0, 0.0])
    return dict(p, handL=q['handL'] if e > 0.999 else p['handL'], faustL=round(0.45 * mb_weich((e - 0.7) / 0.3), 3))


def tzd_keys(at):
    """Arme heben 1,5 s, ziehen 0,5 s, halten, lösen 1,5 s."""
    def bei(f):
        if f <= 48:
            return at(mb_weich(f / 38), mb_weich((f - 36) / 12))
        return at(1 - mb_weich((f - 108) / 36), 1 - mb_weich((f - 102) / 12))
    namen = {0: 'A', 38: 'H', 48: 'O', 102: 'O2'}
    b = list(range(0, 36, 4)) + [38, 43, 48, 102, 107] + list(range(111, 144, 4))
    return timed([(f, namen.get(f, 'K%d' % f), bei(f)) for f in b], 144)


# ---------- #3222 Seitliche Trizepsdehnung ----------
_TSS, _TSS_KEYS = tzd_keys(lambda e, z: mb_neigen(tzd_pose(e, z), 15.0 * z))
mb_mv('ex-tricep-side-stretch', _TSS,
      ('Stand, Füße hüftbreit, Knie locker, Rumpf aufrecht, Arme hängen.',
       {'H': 'Rechter Ellbogen über dem Kopf, rechte Hand zwischen den Schulterblättern, linke Hand am rechten Ellbogen.',
        'O': 'Die linke Hand zieht, der Oberkörper neigt sich 15° nach links; halten, Dehnung im rechten Trizeps und an der Flanke.',
        'K127': 'Langsam aufrichten, Arme senken.'},
       'Becken, Beine.', 'Hohlkreuz.'),
      seq_of(_TSS_KEYS), {'cam': [0.0, -3.4, 1.50], 'target': [0.0, 0.0, 1.10], 'lens': 34},
      soll={'A': {'rumpf': (0, 3)}, 'Weg': {'hueftR': ('A', 'O', (0, 0, 0))}})


# ---------- #3223 Trizepsdehnung ----------
_TZS, _TZS_KEYS = tzd_keys(tzd_pose)
mb_mv('ex-triceps-stretch', _TZS,
      ('Stand, Füße hüftbreit, Knie locker, Rumpf aufrecht, Arme hängen.',
       {'H': 'Rechter Ellbogen zeigt nach oben, rechte Hand zwischen den Schulterblättern, linke Hand am Ellbogen.',
        'O': 'Die linke Hand zieht den Ellbogen 5 cm weiter nach hinten; halten, Dehnung im rechten Trizeps.',
        'K127': 'Langsam lösen, Arme senken.'},
       'Rumpf und Beine.', 'Hohlkreuz.'),
      seq_of(_TZS_KEYS), {'cam': [-2.2, 2.4, 1.60], 'target': [0.0, 0.0, 1.20], 'lens': 38},
      soll={'A': {'rumpf': (0, 3)}, 'O': {'rumpf': (0, 3)}, 'Weg': {'hueftR': ('A', 'O', (0, 0, 0))}})


# ---------- #3224 Dehnung des oberen Rückens mit Griff an die Beine ----------
UBG_FUSS = 0.075


def ubg_rumpf(lean, rnd):
    from ablauf_lib import turn

    def hoch(z):
        q = CX['body']((0.0, 0.16, z), lean, head=lean)
        for sd, sx in (('L', 1), ('R', -1)):
            q = aok_bein(q, sd, [sx * UBG_FUSS, 0.0, 0.088], (0.0, -1.0, 0.0))
            q['foot' + sd] = dir_to('foot' + sd, SOHLE)
        return q
    p = hoch(_bis(lambda z: 60.0 - mb_knie(hoch(z)), 0.60, 0.92))
    p.update(spine=lean + 0.35 * rnd, chest=lean + 0.8 * rnd, upperchest=lean + rnd, neck=lean + rnd + 5.0, head=lean + rnd + 5.0)
    for sd in 'LR':
        p['clav' + sd] = turn(p, ['clav' + sd], rnd, 'x')['clav' + sd]
    return p


def ubg_arm(p, sd):
    sx = 1 if sd == 'L' else -1
    K = joint(p, 'shin' + sd)
    return aok_arm(p, sd, [K[0] + sx * 0.045, K[1] + 0.075, K[2] - 0.015], [-sx * 0.75, 0.10, -0.65], [-sx * 0.3, -1.0, 0.0],
                   (sx * 1.0, 0.2, 0.3))


def ubg_pose(e, lean1=None):
    e = round(e, 4)
    l1 = UBG_LEAN if lean1 is None else lean1
    p = ubg_rumpf(98.0 + (l1 - 98.0) * e, 34.0 + 30.0 * e)
    p = MO['HP']['retract'](p, -16.0 * e) if e else p
    for sd in 'LR':
        p = dict(ubg_arm(p, sd), **{'faust' + sd: 0.55})
    return p


def ubg_beuge(lean):
    p = ubg_pose(1.0, lean)
    a, b, c = (joint(p, n) for n in ('upperarmR', 'forearmR', 'handR'))
    return math.dist(a, c) - (mb_lang('R') - 0.004)


UBG_LEAN = _bis(lambda x: ubg_beuge(98.0 - x), 5.0, 98.0)
UBG_LEAN = 98.0 - UBG_LEAN
_UBG, _UBG_KEYS = mob_halten(ubg_pose)
mb_mv('ex-upper-back-leg-grab', _UBG,
      ('Stand, Füße zusammen, Knie 60° gebeugt, Oberkörper auf den Oberschenkeln; Hände greifen von außen in die Kniekehlen.',
       {'O': 'Der Rücken drückt rund nach oben, Arme gestreckt, Schulterblätter auseinander; halten.',
        'D132': 'Langsam zurück auf die Oberschenkel.'},
       'Beine, Hände an den Knien.', 'Loslassen.'),
      seq_of(_UBG_KEYS), mb_profil(0.90, 0.0, 0.62, lens=38, weit=3.2),
      soll={'A': {'knieR': (60, 4)}, 'O': {'knieR': (60, 4), 'ellbogenR': (8, 8)}, 'Weg': {'griffR': ('A', 'O', (0, 0, 0))}})


# ---------- #3225 Dehnung des oberen Rückens ----------
def ubs_pose(e):
    import numpy as np
    from ablauf_lib import turn
    e = round(e, 4)
    p = SR['srh_stand']()
    for n, k in (('spine', 4.0), ('chest', 14.0), ('upperchest', 24.0), ('clavL', 24.0), ('clavR', 24.0), ('neck', 40.0), ('head', 52.0)):
        p = turn(p, [n], k * e, 'x')
    p = MO['HP']['retract'](p, -18.0 * e) if e else p
    m = (np.array(joint(p, 'upperarmL')) + np.array(joint(p, 'upperarmR'))) / 2
    d = np.array([0.0, -1.0, -0.42 + 0.34 * e])
    a = math.pi * e                                   # Handflächen von der Brust über unten nach außen
    n = np.array([0.0, math.cos(a), -math.sin(a)])
    for sd, (g, h) in mb_gefaltet(p, m + d, [0.0, 0.0, 0.0], n, versatz=0.016 * n, e=e, kurz=0.30).items():
        sx = 1 if sd == 'L' else -1
        p = aok_arm(p, sd, g, h, n, (sx * 1.0, 0.0, -0.45))
        p['faust' + sd] = 0.35
    return p


_UBS, _UBS_KEYS = mob_halten(ubs_pose)
mb_mv('ex-upper-back-stretch', _UBS,
      ('Stand, Füße hüftbreit, Knie locker, Rumpf aufrecht; Hände vor der Brust verschränkt.',
       {'U21': 'Die Arme strecken nach vorn, die Handflächen drehen nach außen.',
        'O': 'Oberer Rücken rund, Schulterblätter auseinander, Kopf zwischen den Armen; halten.',
        'D132': 'Langsam zurück in die Ausgangsposition.'},
       'Beine und Becken.', 'Hohlkreuz.'),
      seq_of(_UBS_KEYS), mb_profil(1.20, -0.15, 0.98),
      soll={'A': {'rumpf': (0, 3)}, 'O': {'ellbogenR': (20, 12)}, 'Weg': {'hueftR': ('A', 'O', (0, 0, 0))}})


# ---------- #3226 Streckung nach oben ----------
UWS_W = _bis(lambda w: mb_ballen(w)[1] - 0.088 - 0.05, 8.5, 60.0)


def uws_pose(e):
    import numpy as np
    e = round(e, 4)
    b = mb_weich((e - 0.35) / 0.65)
    w = 8.5 + (UWS_W - 8.5) * b
    dy, z = mb_ballen(w)
    p = SR['srh_stand']()
    p = dict(p, dy=p['dy'] + dy, dz=p['dz'] + z - 0.088)
    for sd, sx in (('L', 1), ('R', -1)):
        p['foot' + sd] = dir_to('foot' + sd, [0.0, -math.cos(math.radians(w)), -math.sin(math.radians(w))])
        a = math.radians(9.0 + 164.0 * e)
        d = np.array([sx * math.sin(a), -0.04 * e, -math.cos(a)])
        f = np.array([-sx * math.cos(a), 0.0, -math.sin(a)])
        k = math.radians(80.0) * mb_weich((e - 0.35) / 0.65)      # oben klappen die Hände nach innen, Handflächen zur Decke
        p = mb_arm(p, sd, d, math.cos(k) * f + math.sin(k) * d, math.cos(k) * d - math.sin(k) * f, pole=(sx * 0.3, 1.0, 0.0))
    return p


_UWS, _UWS_KEYS = mob_halten(uws_pose)
mb_mv('ex-upward-stretch', _UWS,
      ('Stand, Füße hüftbreit, Knie locker, Rumpf aufrecht, Arme hängen.',
       {'U21': 'Die gestreckten Arme heben seitlich nach oben, die Fersen lösen sich.',
        'O': 'Arme über dem Kopf, Handflächen zur Decke, Fersen 5 cm hoch; halten, der ganze Körper streckt sich.',
        'D132': 'Langsam zurück in die Ausgangsposition.'},
       'Rumpf aufrecht, Fußballen am Platz.', 'Hohlkreuz.'),
      seq_of(_UWS_KEYS), {'cam': [0.0, -3.9, 1.50], 'target': [0.0, 0.0, 1.05], 'lens': 32},
      soll={'A': {'rumpf': (0, 3), 'ellbogenR': (0, 8)}, 'O': {'rumpf': (0, 3), 'ellbogenR': (0, 8)}, 'Weg': {'knoechelR': ('A', 'O', (0, None, 5))}})


# ---------- #3227 Wall Slides ----------
WSL_WAND = 0.165


def wsd_pose(e):
    e = round(e, 4)
    p = SR['srh_stand']()
    for sd, sx in (('L', 1), ('R', -1)):
        S = joint(p, 'upperarm' + sd)
        W0 = (S[0] + sx * 0.283, S[2] + 0.248)          # Handgelenk über dem Ellbogen, Oberarm waagrecht
        W1 = (S[0] + sx * 0.195, S[2] + 0.488)
        x, z = (a + (b - a) * e for a, b in zip(W0, W1))
        p = aok_arm(p, sd, (x, WSL_WAND - 0.040, z), (sx * 0.04, 0.0, 1.0), (0.0, -1.0, 0.0), (sx * 1.0, 0.30, -0.9), bis=0.0)
    return p


_WSD, _WSD_KEYS = _updown(wsd_pose, 48, 0, 48)
mb_mv('ex-wall-slides', _WSD,
      ('Stand mit dem Rücken an der Wand; Oberarme waagrecht, Ellbogen 90°, Handrücken an der Wand.',
       {'O': 'Die Arme sind an der Wand nach oben geglitten, Ellbogen fast gestreckt.',
        'D77': 'Zurück, bis die Oberarme wieder waagrecht sind.'},
       'Rücken und Handrücken an der Wand.', 'Hände lösen sich.'),
      seq_of(_WSD_KEYS), {'cam': [-0.9, -3.4, 1.50], 'target': [0.0, 0.0, 1.05], 'lens': 32},
      props=[G.quader(-1.1, 1.1, WSL_WAND, WSL_WAND + 0.10, 0.0, 2.4)],
      soll={'A': {'ellbogenR': (90, 5), 'rumpf': (0, 3)}, 'O': {'rumpf': (0, 3)}, 'Weg': {'schulterR': ('A', 'O', (0, 0, 0))}})


# ---------- #3228 Windmühlen ----------
# Füße 90 cm auseinander, Beine gestreckt. Der Rumpf beugt aus der Hüfte und dreht, bis die Fingerspitzen der einen Hand den Fuß
# gegenüber berühren; der andere Arm zeigt in Verlängerung nach oben.
WMU_FUSS, WMU_DREH = 0.45, 58.0


def wmu_rumpf(e, lean, s_):
    """s_ = 1: rechte Hand zum linken Fuß."""
    from ablauf_lib import turn_about

    def hoch(z):
        q = CX['body']((0.0, 0.14 * e, z), lean, head=lean)
        for sd, sx in (('L', 1), ('R', -1)):
            q = aok_bein(q, sd, [sx * WMU_FUSS, 0.0, 0.088], (sx * 0.15, -1.0, 0.0))
            q['foot' + sd] = dir_to('foot' + sd, [sx * 0.20, -0.97, -0.148])
        return q
    p = hoch(_bis(lambda z: 5.0 - max(mb_knie(hoch(z), sd) for sd in 'LR'), 0.60, 0.95))
    r = 18.0 * e
    p.update(spine=lean + 0.4 * r, chest=lean + r, upperchest=lean + r, neck=lean + r, head=lean + r)
    from ablauf_lib import turn
    for sd in 'LR':
        p['clav' + sd] = turn(p, ['clav' + sd], r, 'x')['clav' + sd]
    a = math.radians(lean + r)
    achse = [0.0, -math.sin(a), math.cos(a)]
    for n, k in (('spine', 0.33), ('chest', 0.7), ('upperchest', 1.0), ('neck', 1.0), ('head', 1.0), ('clavL', 1.0), ('clavR', 1.0)):
        p = turn_about(p, [n], achse, s_ * WMU_DREH * e * k)
    return p


def wmu_ziel(s_):
    return [s_ * (WMU_FUSS + 0.01), -0.150, 0.065]


WMU_LEAN = _bis(lambda x: mb_lang('R') + 0.96 * CX['_blen']('handR')
                - math.dist(joint(wmu_rumpf(1.0, x, 1), 'upperarmR'), wmu_ziel(1)), 40.0, 120.0)


def wmu_pose(e, s_):
    import numpy as np
    e = round(e, 4)
    p = wmu_rumpf(e, WMU_LEAN * e, s_)
    tief, hoch = ('R', 'L') if s_ > 0 else ('L', 'R')
    d = np.array(wmu_ziel(s_)) - np.array(joint(p, 'upperarm' + tief))
    d = mb_mische([-s_, 0.0, 0.0], d, e)
    S = np.array(joint(p, 'upperarm' + tief))      # Fingerspitzen streifen nicht am Boden: der Ellbogen gibt unterwegs etwas nach
    lang = min(mb_lang(tief) + 0.96 * CX['_blen']('hand' + tief), (S[2] - 0.055) / max(1e-3, -d[2]))
    p = aok_arm(p, tief, S + lang * d, d, mb_flaeche(tief, d, [0.0, 1.0, 0.0], 0.8 * e), (-0.5 * s_ * e, 0.9, -0.3), bis=0.96)
    u = mb_mische([s_, 0.0, 0.0], [-0.25 * s_, 0.10, 1.0], e)
    return mb_arm(p, hoch, u, mb_flaeche(hoch, u, [0.0, -1.0, 0.0], e), pole=(0.0, 0.9, -0.3))


def wmu_keys():
    namen = {0: 'A', 18: 'R', 36: 'M', 54: 'L'}
    return timed([(f, namen.get(f, 'K%d' % f), wmu_pose(0.5 - 0.5 * math.cos(math.pi * (f % 36) / 18), 1 if f < 36 else -1))
                  for f in range(0, 72, 3)], 72)


_WMU, _WMU_KEYS = wmu_keys()
mb_mv('ex-windmills', _WMU,
      ('Stand, Füße 90 cm auseinander, Beine gestreckt, Rumpf aufrecht, Arme waagrecht zur Seite.',
       {'R': 'Oberkörper gebeugt und gedreht, die rechte Hand berührt den linken Fuß, der linke Arm zeigt nach oben.',
        'M': 'Zurück in den aufrechten Stand.',
        'L': 'Die linke Hand berührt den rechten Fuß, der rechte Arm zeigt nach oben.'},
       'Füße, Knie gestreckt.', 'Knie beugen stark.'),
      seq_of(_WMU_KEYS), {'cam': [0.0, -4.1, 1.00], 'target': [0.0, 0.0, 0.80], 'lens': 32},
      soll={'A': {'fussabstand': (90, 3), 'rumpf': (0, 3)}, 'R': {'knieR': (5, 6), 'knieL': (5, 6), 'ellbogenR': (0, 8)},
            'L': {'knieR': (5, 6), 'knieL': (5, 6), 'ellbogenL': (0, 8)}})


# ---------- #3230 Handgelenkkreisen ----------
# Ellbogen am Körper, Unterarme waagrecht nach vorn, Fäuste locker. Die Hände laufen auf einem Kegel um das Handgelenk (Fingerknöchel:
# Kreis Ø 10 cm), 2 s drei Kreise nach außen, 2 s drei nach innen, beide Hände spiegelbildlich.
WCI_W = 30.0


def wci_pose(phi):
    import numpy as np
    p = SR['srh_stand']()
    a, w = math.radians(phi), math.radians(WCI_W)
    for sd, sx in (('L', 1), ('R', -1)):
        S = np.array(joint(p, 'upperarm' + sd))
        E = S + CX['_blen']('upperarm' + sd) * np.array([sx * 0.16, 0.06, -0.985])
        p = mb_ellbogen(p, sd, E, [0.0, -1.0, 0.06], [-sx * 1.0, 0.0, -0.35])
        h = [sx * math.sin(w) * math.sin(a), -math.cos(w), math.sin(w) * math.cos(a) + 0.03]
        import armdrehung as A
        p['hand' + sd] = A._lage('hand' + sd, A._norm(np.array(h)), np.array([-sx * 1.0, 0.0, -0.35]))
        p['faust' + sd] = 0.75
    return p


_WCI, _WCI_KEYS = timed([(f, {0: 'A', 48: 'W'}.get(f, 'K%d' % f), wci_pose(22.5 * (f if f <= 48 else 48 - (f - 48)))) for f in range(0, 96, 2)], 96)
mb_mv('ex-wrist-circles', _WCI,
      ('Stand, Füße hüftbreit, Rumpf aufrecht; Ellbogen am Körper, Unterarme waagrecht nach vorn, Fäuste locker.',
       {'K8': 'Die Fäuste kreisen nur aus dem Handgelenk nach außen, drei Kreise.',
        'W': 'Richtungswechsel: drei Kreise nach innen.'},
       'Unterarme, Rumpf.', 'Kreisen aus dem Ellbogen.'),
      seq_of(_WCI_KEYS), {'cam': [-0.8, -2.4, 1.35], 'target': [0.0, -0.15, 1.12], 'lens': 46},
      soll={'A': {'ellbogenR': (90, 8), 'rumpf': (0, 3)}, 'Weg': {'ellbogenR': ('A', 'W', (0, 0, 0))}})


# ---------- #3216 Grätschsitz ----------
STR_W = 55.0                                      # halber Grätschwinkel


def str_pose(e):
    e = round(e, 4)
    p = CX['body']((0.0, 0.0, 0.10), 18.0 + 17.0 * e, head=8.0 + 12.0 * e)
    for sd, sx in (('L', 1), ('R', -1)):
        a = math.radians(STR_W)
        p = mb_bein_lang(p, sd, [sx * math.sin(a), -math.cos(a), -0.029], (0.0, 0.0, 1.0))
        S, W = joint(p, 'upperarm' + sd), [sx * 0.13, -0.125 - 0.40 * e, 0.045]
        r = math.dist(S, W)
        if r > mb_lang(sd) - 0.003:                # Arm höchstens gestreckt
            W[1] = S[1] - math.sqrt(max(0.0, (mb_lang(sd) - 0.003) ** 2 - (S[0] - W[0]) ** 2 - (S[2] - W[2]) ** 2))
        p = aok_arm(p, sd, W, (sx * 0.10, -1.0, -0.12), (0.0, 0.0, -1.0), (sx * 1.0, 0.8, 0.2), bis=0.0)
    return p


_STR, _STR_KEYS = mob_halten(str_pose)
mb_mv('ex-the-straddle', _STR,
      ('Sitz auf der Matte, Beine gestreckt 110° gegrätscht, Zehen oben; Rumpf leicht vorgeneigt, Hände vor dem Körper am Boden.',
       {'U21': 'Der Oberkörper neigt sich mit geradem Rücken vor, die Hände wandern nach vorn.',
        'O': 'Rumpf 35° vor, Hände 60 cm vor dem Becken; halten, Dehnung innen und hinten an den Oberschenkeln.',
        'D132': 'Langsam zurück in die Ausgangsposition.'},
       'Knie gestreckt, Zehen oben.', 'Rundrücken; Knie drehen nach vorn.'),
      seq_of(_STR_KEYS), {'cam': [0.0, -3.5, 0.95], 'target': [0.0, -0.1, 0.36], 'lens': 32, 'knoechel': (0.07, 0.03)},
      props=[G.matte((0.0, -0.20), 'x')],
      soll={'A': {'knieR': (2, 4), 'knieL': (2, 4), 'rumpf': (18, 3)}, 'O': {'knieR': (2, 4), 'rumpf': (35, 3)},
            'Weg': {'griffR': ('A', 'O', (None, 40, 0)), 'knoechelR': ('A', 'O', (0, 0, 0))}})


# ---------- #3217 Brustwirbelsäulen-Streckung auf der Faszienrolle ----------
# Gesäß am Boden, Rolle (Ø 15 cm, 45 cm lang) quer unter dem mittleren Rücken. Becken und Lende bleiben liegen, der Rücken streckt sich
# oberhalb der Rolle nach hinten.
TXR_R, TXR_RUECKEN = 0.075, (0.0, 0.110, 1.19)


def txr_rolle(lean):
    """Mitte der Rolle, die am Rücken anliegt."""
    from ablauf_lib import carried
    p = CX['body']((0.0, 0.0, 0.10), lean, head=lean)
    b, a = carried(p, 'chest', list(TXR_RUECKEN)), math.radians(-lean)
    return [0.0, b[1] + TXR_R * math.cos(a), b[2] - TXR_R * math.sin(a)]


TXR_LEAN = -_bis(lambda x: txr_rolle(-x)[2] - TXR_R, 20.0, 85.0)


def txr_pose(e):
    import numpy as np
    from ablauf_lib import carried, turn
    from lib import _matrix
    e = round(e, 4)
    p = CX['body']((0.0, 0.0, 0.10), TXR_LEAN, head=TXR_LEAN + 22.0)
    p = turn(p, ['neck'], 10.0, 'x')
    for n, k in (('chest', 8.0), ('upperchest', 24.0), ('clavL', 24.0), ('clavR', 24.0), ('neck', 32.0), ('head', 40.0)):
        p = turn(p, [n], -k * e, 'x')
    m = np.array(_matrix('upperchest', p['upperchest']))
    for sd, sx in (('L', 1), ('R', -1)):
        H = joint(p, 'thigh' + sd)
        p = aok_bein(p, sd, (sx * 0.11, H[1] - 0.50, 0.088), (0.0, -0.3, 1.0))
        p['foot' + sd] = dir_to('foot' + sd, SOHLE)
        p = aok_arm(p, sd, carried(p, 'upperchest', [-sx * 0.095, -0.150 - (0.030 if sd == 'L' else 0.0), 1.36 + (0.02 if sd == 'L' else -0.02)]),
                    m @ np.array([-sx * 0.80, 0.15, 0.60]), m @ np.array([0.0, 1.0, 0.0]), m @ np.array([sx * 0.75, -0.55, -0.70]))
    return p


_TXR, _TXR_KEYS = _updown(txr_pose, 36, 24, 36)
mb_mv('ex-thoracic-extension-on-foam-roller', _TXR,
      ('Gesäß am Boden, Knie gebeugt, Füße flach, Oberkörper zurückgelehnt auf der Faszienrolle quer unter dem mittleren Rücken; Arme vor '
       'der Brust gekreuzt.',
       {'O': 'Der obere Rücken streckt sich über die Rolle nach hinten, der Kopf sinkt; kurz halten.',
        'D81': 'Zurück in die Ausgangsposition.'},
       'Gesäß und Füße am Boden, Rolle.', 'Hohlkreuz im unteren Rücken.'),
      seq_of(_TXR_KEYS), {'cam': [-3.0, -0.05, 0.60], 'target': [0.0, -0.02, 0.28], 'lens': 36, 'knoechel': (0.088, 0.045)},
      props=[G.matte((0.0, 0.05), 'y'), G.rohr([-0.225, *txr_rolle(TXR_LEAN)[1:]], [0.225, *txr_rolle(TXR_LEAN)[1:]], TXR_R, '#2B2F38')],
      soll={'Weg': {'hueftR': ('A', 'O', (0, 0, 0)), 'knieR': ('A', 'O', (0, 0, 0))}})


# ---------- #3218 Brustwirbelsäulen-Rotation ----------
# Vierfüßlerstand, rechte Hand am Hinterkopf. Der Oberkörper dreht um die Wirbelsäule: rechte Schulter 38° nach unten, dann 55° nach
# oben. Die Rumpfneigung folgt so, dass der linke Stützarm gestreckt bleibt; Becken und Beine bleiben stehen.
def thr_rumpf(w, lean):
    from ablauf_lib import turn_about
    p = CX['body']((0.0, 0.0, 0.50), lean, head=lean + 8.0)
    a = math.radians(lean)
    achse = [0.0, -math.sin(a), math.cos(a)]
    for n, k in (('spine', 0.25), ('chest', 0.65), ('upperchest', 1.0), ('clavL', 1.0), ('clavR', 1.0), ('neck', 1.1), ('head', 1.2)):
        p = turn_about(p, [n], achse, -w * k)
    return p


def thr_pose(w):
    import numpy as np
    from ablauf_lib import carried
    from lib import _matrix
    q = MO['HA']['quad_stance'](0)
    W = np.array(joint(q, 'handL'))
    W = np.array([W[0] - 0.02, W[1], 0.050])
    lean = _bis(lambda x: math.dist(joint(thr_rumpf(w, 115.0 - x), 'upperarmL'), W) - (mb_lang('L') - 0.004), 0.0, 60.0)
    p = thr_rumpf(w, 115.0 - lean)
    for b in ('thigh', 'shin', 'foot'):
        for sd in 'LR':
            p[b + sd] = q[b + sd]
    p = aok_arm(p, 'L', W, (0.05, -1.0, -0.12), (0.0, 0.0, -1.0), (0.5, 0.8, 0.0), bis=0.0)
    m, u = np.array(_matrix('head', p['head'])), np.array(_matrix('upperchest', p['upperchest']))
    zu = mb_weich(-w / 38.0)                        # beim Eindrehen schließt der Ellbogen nach vorn
    return aok_arm(p, 'R', carried(p, 'head', [-0.075, 0.150, 1.60]), m @ np.array([1.0, 0.45, 0.40]), m @ np.array([0.4, -1.0, 0.0]),
                   u @ np.array([-1.0 + 0.45 * zu, -0.25 - 0.75 * zu, 0.10 - 0.30 * zu]))


def thr_keys():
    def w(f):
        if f <= 29:
            return -38.0 * mb_weich(f / 29)
        if f <= 67:
            return -38.0 + 93.0 * mb_weich((f - 29) / 38)
        return 55.0 * (1 - mb_weich((f - 67) / 29))
    namen = {0: 'A', 29: 'U', 67: 'O'}
    return timed([(f, namen.get(f, 'K%d' % f), thr_pose(w(f)))
                  for f in (0, 5, 10, 15, 20, 25, 29, 34, 38, 43, 48, 53, 58, 63, 67, 72, 77, 82, 87, 92)], 96)


_THR, _THR_KEYS = thr_keys()
mb_mv('ex-thoracic', _THR,
      ('Vierfüßlerstand auf der Matte, linke Hand unter der Schulter, rechte Hand am Hinterkopf, Ellbogen nach rechts.',
       {'U': 'Der Oberkörper dreht nach links unten, der rechte Ellbogen zeigt unter der Brust zum linken Handgelenk.',
        'O': 'Der Oberkörper dreht nach rechts oben, der Ellbogen zeigt zur Decke, der Blick folgt.',
        'K82': 'Zurück zur Mitte.'},
       'Becken, Knie und linke Hand.', 'Becken dreht mit.'),
      seq_of(_THR_KEYS), {'cam': [-2.3, -2.5, 1.00], 'target': [0.0, -0.10, 0.42], 'lens': 34, 'knoechel': (0.05, 0.03)},
      props=[G.matte((0.0, -0.15), 'y')],
      soll={'A': {'knieR': (92, 5), 'ellbogenL': (8, 8)}, 'O': {'ellbogenL': (8, 8)},
            'Weg': {'hueftR': ('U', 'O', (0, 0, 0)), 'griffL': ('U', 'O', (0, 0, 0))}})


# ---------- #3219 Toe Touchers ----------
def ttc_pose(e):
    import numpy as np
    from ablauf_lib import turn
    e = round(e, 4)
    p = KF['supine'](0.0)
    for sd in 'LR':
        p = mb_bein_lang(p, sd, [0.0, 0.03, 1.0], (0.0, 1.0, 0.0), fuss=4.0)
    for n, k in (('spine', 8.0), ('chest', 31.0), ('upperchest', 46.0), ('clavL', 50.0), ('clavR', 50.0), ('neck', 50.0), ('head', 46.0)):
        p = turn(p, [n], k * e, 'x')
    for sd, sx in (('L', 1), ('R', -1)):
        Z = np.array(fk(p, ROOT0)['foot' + sd][1]) + [sx * 0.03, 0.06, -0.02]
        d = mb_mische([sx * 0.04, 0.0, 1.0], Z - np.array(joint(p, 'upperarm' + sd)), e)
        p = mb_arm(p, sd, d, [-sx, 0.0, 0.0], pole=(sx * 0.7, 0.6, -0.2))
    return p


_TTC, _TTC_KEYS = _updown(ttc_pose, 19, 0, 29)
mb_mv('ex-toe-touchers', _TTC,
      ('Rückenlage auf der Matte, Beine gestreckt senkrecht nach oben, Arme gestreckt zur Decke.',
       {'O': 'Schulterblätter vom Boden gelöst, die Hände greifen zu den Zehen.',
        'D37': 'Langsam ablegen.'},
       'Beine senkrecht, unterer Rücken am Boden.', 'Beine sinken.'),
      seq_of(_TTC_KEYS), {'cam': [-3.2, -0.25, 0.65], 'target': [0.0, -0.25, 0.48], 'lens': 34}, ground='floor',
      props=[G.matte((0.0, -0.10), 'y')],
      soll={'A': {'knieR': (2, 4), 'ellbogenR': (0, 8)}, 'O': {'knieR': (2, 4), 'ellbogenR': (0, 8)},
            'Weg': {'hueftR': ('A', 'O', (0, 0, 0)), 'knoechelR': ('A', 'O', (0, 0, 0))}})


# ---------- #3221 Rumpfdrehung auf dem Gymnastikball ----------
# Ball Ø 65 cm, vom Gewicht auf 60 cm Höhe gedrückt (als Kugel Ø 60 cm gezeichnet).
TRB_R, TRB_H = 0.30, 0.645


def trb_pose(w):
    import numpy as np
    p = CX['body']((0.0, 0.0, TRB_H), 0.0, head=0.0)
    for sd, sx in (('L', 1), ('R', -1)):
        p = aok_bein(p, sd, (sx * 0.25, -0.37, 0.088), (sx * 0.2, -1.0, 0.6))
        p['foot' + sd] = dir_to('foot' + sd, [sx * 0.12, -0.98, -0.148])
    for sd, sx in (('L', 1), ('R', -1)):
        S = np.array(joint(p, 'upperarm' + sd))
        W = [sx * 0.030, S[1] - math.sqrt((mb_lang(sd) - 0.001) ** 2 - (S[0] - sx * 0.030) ** 2 - 0.03 ** 2), S[2] - 0.03]
        p = aok_arm(p, sd, W, (-sx * 0.03, -1.0, 0.0), (-sx, 0.0, 0.0), (sx * 0.4, 0.0, -1.0), bis=0.0)
    from ablauf_lib import turn
    return turn(turn(turn(p, ['spine'], 0.33 * w, 'z'), ['chest'], 0.7 * w, 'z'), [b for b in MO['CF']['UPPER'] if b != 'chest'], w, 'z')


_TRB, _TRB_KEYS = timed([(f, {0: 'A', 24: 'L', 48: 'M', 72: 'R'}.get(f, 'K%d' % f), trb_pose(60.0 * math.sin(2 * math.pi * f / 96)))
                         for f in range(0, 96, 4)], 96)
mb_mv('ex-torso-rotation', _TRB,
      ('Aufrechter Sitz auf dem Gymnastikball, Füße 50 cm auseinander; Arme gestreckt vor der Brust, Hände zusammen.',
       {'L': 'Oberkörper und Arme 60° nach links gedreht.',
        'M': 'Zurück durch die Mitte.',
        'R': 'Oberkörper und Arme 60° nach rechts gedreht.'},
       'Becken auf dem Ball, Füße, Ball.', 'Ball rollt.'),
      seq_of(_TRB_KEYS), {'cam': [-0.9, -2.7, 2.05], 'target': [0.0, -0.05, 0.68], 'lens': 32},
      props=[{'t': 'ball', 'r': TRB_R, 'loc': [0.0, 0.03, TRB_R], 'color': '#3B4A6B'}],
      soll={'A': {'rumpf': (0, 3), 'ellbogenR': (5, 8)}, 'Weg': {'hueftR': ('L', 'R', (0, 0, 0))}})


# ---------- #3229 World's Greatest Stretch ----------
# Schritt links 110 cm nach vorn, das rechte Bein bleibt gestreckt auf dem Ballen. Der Rumpf senkt sich, die rechte Hand stützt, der linke
# Ellbogen sinkt innen neben den linken Fuß; dann dreht der Rumpf auf und der linke Arm zeigt gestreckt zur Decke.
WGS_X, WGS_SCHRITT = 0.125, 1.10
WGS_G = (-0.20, -1.24, 0.050)                      # rechtes Handgelenk am Boden
WGS_E = (0.005, -1.20, 0.130)                      # linker Ellbogen innen neben dem Fuß


def wgs_rumpf(s_, t, o, lean):
    from ablauf_lib import turn_about
    y = -0.70 * s_ - 0.10 * t
    w = 8.5 + 46.0 * s_ + 8.0 * t
    dy, z = mb_ballen(w)
    F = [-WGS_X, dy, z]
    p = CX['body']((0.0, y, 0.9), lean, head=0.75 * lean)
    H = joint(p, 'thighR')
    L = CX['_blen']('thighR') + CX['_blen']('shinR') - 4e-4 - 1.5e-3 * (1 - mb_weich(4 * s_))
    p = dict(p, dz=p['dz'] + F[2] + math.sqrt(L * L - (H[0] - F[0]) ** 2 - (H[1] - F[1]) ** 2) - H[2])
    p = aok_bein(p, 'R', F, (0.0, -1.0, -0.3))
    p['footR'] = dir_to('footR', [0.0, -math.cos(math.radians(w)), -math.sin(math.radians(w))])
    p = aok_bein(p, 'L', [WGS_X, -WGS_SCHRITT * s_, 0.088 + 0.09 * math.sin(math.pi * s_)], (0.12, -1.0, 0.35 * t))
    p['footL'] = dir_to('footL', SOHLE)
    a = math.radians(lean)
    achse = [0.0, -math.sin(a), math.cos(a)]
    for n, k in (('spine', 0.33), ('chest', 0.7), ('upperchest', 1.0), ('clavL', 1.0), ('clavR', 1.0), ('neck', 1.15), ('head', 1.3)):
        p = turn_about(p, [n], achse, 62.0 * o * k)
    return p


WGS_LEAN0 = _bis(lambda x: joint(wgs_rumpf(1.0, 1.0, 0.0, 130.0 - x), 'upperarmL')[2] - (WGS_E[2] + 0.272), 0.0, 70.0)
WGS_LEAN0 = 130.0 - WGS_LEAN0
WGS_LEAN1 = 130.0 - _bis(lambda x: math.dist(joint(wgs_rumpf(1.0, 1.0, 1.0, 130.0 - x), 'upperarmR'), WGS_G) - (mb_lang('R') - 0.004), 0.0, 90.0)


def wgs_pose(s_, t, o):
    import numpy as np
    from ablauf_lib import joint as J
    p = wgs_rumpf(s_, t, o, WGS_LEAN0 * t + (WGS_LEAN1 - WGS_LEAN0) * o)
    # rechte Hand: vom Hängen zum festen Punkt am Boden
    S, k = np.array(J(p, 'upperarmR')), mb_weich(t / 0.85)
    d = np.array([-0.10, 0.0, -1.0])
    W = (1 - k) * (S + (mb_lang('R') - 0.002) * d / np.linalg.norm(d)) + k * np.array(WGS_G)
    r = np.linalg.norm(W - S)
    W = S + (W - S) * min(1.0, (mb_lang('R') - 0.002) / r)
    W[2] = max(W[2], 0.050)
    h = mb_mische([-0.05, 0.0, -1.0], [-0.15, -1.0, -0.12], k)
    p = aok_arm(p, 'R', W, h, mb_mische([1.0, 0.0, 0.0], [0.0, 0.0, -1.0], k), (-0.9, 0.7, 0.2), bis=0.0)
    # linker Arm: hängt, Ellbogen zum Boden, dann außen herum zur Decke
    S = np.array(J(p, 'upperarmL'))
    S1 = np.array(J(wgs_rumpf(1.0, 1.0, 0.0, WGS_LEAN0), 'upperarmL'))
    u0, v0 = np.array(WGS_E) - S1, np.array([-0.30, -0.93, -0.24])
    if o == 0:
        u, v = mb_mische([0.10, 0.0, -1.0], u0, t), mb_mische([0.08, -0.05, -1.0], v0, t)
        f = mb_mische([-1.0, 0.0, 0.0], [0.0, 0.0, -1.0], t)
    else:
        a0 = math.atan2(u0[0], -u0[2])
        a, y = a0 + (math.radians(178.0) - a0) * o, u0[1] / np.linalg.norm(u0) * (1 - o)
        u = np.array([math.sqrt(1 - y * y) * math.sin(a), y, -math.sqrt(1 - y * y) * math.cos(a)])
        v = mb_mische(v0, [0.03, -0.16, 1.0], mb_weich(o))
        f = mb_mische([0.0, 0.0, -1.0], [0.0, -1.0, 0.0], mb_weich(o))
    return mb_ellbogen(p, 'L', S + u, v, f)


def wgs_keys():
    def bei(f):
        if f <= 72:
            return wgs_pose(mb_weich(f / 24), mb_weich((f - 18) / 36), mb_weich((f - 62) / 34))
        if f <= 104:
            return wgs_pose(1.0, 1.0, mb_weich((f - 62) / 34))
        return wgs_pose(1 - mb_weich((f - 122) / 22), 1 - mb_weich((f - 118) / 24), 1 - mb_weich((f - 104) / 20))
    namen = {0: 'A', 24: 'S', 54: 'E', 62: 'E2', 96: 'O', 104: 'O2'}
    b = [0, 4, 8, 12, 16, 20, 24, 28, 32, 36, 40, 44, 49, 54, 62, 67, 72, 77, 82, 87, 91, 96, 104, 108, 112, 116, 120, 124, 127, 130, 133, 136, 140]
    return timed([(f, namen.get(f, 'K%d' % f), bei(f)) for f in b], 144)


_WGS, _WGS_KEYS = wgs_keys()
mb_mv('ex-worldgreatest', _WGS,
      ('Stand, Füße hüftbreit, Knie locker, Rumpf aufrecht, Arme hängen.',
       {'S': 'Linker Fuß 110 cm vorn aufgesetzt, rechtes Bein gestreckt auf dem Ballen.',
        'E': 'Rechte Hand am Boden, linker Ellbogen innen neben dem linken Fuß.',
        'O': 'Der Oberkörper dreht nach links auf, der linke Arm zeigt gestreckt zur Decke, der Blick folgt.',
        'K127': 'Zurück in den Stand.'},
       'Rechtes Bein gestreckt, linker Fuß flach.', 'Knie fällt nach innen.'),
      seq_of(_WGS_KEYS), {'cam': [-2.9, -3.1, 0.95], 'target': [0.0, -0.65, 0.80], 'lens': 32, 'knoechel': (0.088, 0.015)},
      soll={'E': {'knieR': (2, 5)}, 'O': {'knieR': (2, 5), 'ellbogenL': (4, 8), 'ellbogenR': (8, 10)},
            'Weg': {'griffR': ('E', 'O', (0, 0, 0)), 'knoechelL': ('E', 'O', (0, 0, 0))}})
