"""Neubau nach den Bewegungsabläufen (Epic #1861), Muster vertical_pull (senkrechtes Ziehen, ab #2651). Helfer
anderer Ablauf-Module kommen über _load (nur Funktionen und Konstanten, ohne deren Posen zu rechnen)."""
import math

import armdrehung as AD
import geraete as G
import numpy as np
from ablauf_lib import ROOT0, ankle_to, dir_to, joint
from bildausschnitt import bildausschnitt
from lib import _matrix, feet_on_floor, fk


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


CF = _load('ablauf_core_flexion')
timed, seq_of, _bis = CF['timed'], CF['seq_of'], CF['_bis']
CA = _load('ablauf_carry')
SPR = _load('ablauf_sprint')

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


def _straight(S, aim, sd):
    """Griffmitte bei gestrecktem Arm von der Schulter S in Richtung aim."""
    L = CA['_arm_len'](sd) - 1e-4
    v = [aim[i] - S[i] for i in range(3)]
    n = math.sqrt(sum(c * c for c in v))
    return [S[i] + L * v[i] / n for i in range(3)]


def _bez(a, c, b, e):
    return [(1 - e) ** 2 * a[i] + 2 * e * (1 - e) * c[i] + e * e * b[i] for i in range(3)]


def _rz90(v):
    """Punkt der ungedrehten Haltung (Blick −y) in die um 90° gedrehte (Blick +x, wie lib.tilt gz=90)."""
    return [-v[1], v[0], v[2]]


GRIP_WANT = {'ober': {'L': (0.0, -1.0, 0.0), 'R': (0.0, -1.0, 0.0)},       # Handflächen nach vorn
             'unter': {'L': (0.0, 1.0, 0.0), 'R': (0.0, 1.0, 0.0)},       # zum Gesicht
             'neutral': {'L': (-1.0, 0.0, 0.0), 'R': (1.0, 0.0, 0.0)}}    # zueinander


def palm_normal(p, sd):
    """Richtung, in die die Handfläche zeigt (in der Ruhehaltung des Modells nach vorn, −y)."""
    from ablauf_lib import _rest_head, carried
    h = _rest_head('hand' + sd)
    a = carried(p, 'hand' + sd, h)
    b = carried(p, 'hand' + sd, [h[0], h[1] - 0.05, h[2]])
    return [(b[i] - a[i]) / 0.05 for i in range(3)]


def palm(p, sd, want):
    """Hand (und Unterarm) um ihre Längsachse drehen, bis die Handfläche möglichst nach want zeigt; der Griffpunkt
    bleibt, weil er auf der Achse liegt."""
    from ablauf_lib import turn_about
    from lib import fk
    f = fk(p, ROOT0)
    h0, h1 = f['hand' + sd]
    ax = [h1[i] - h0[i] for i in range(3)]
    n = math.sqrt(sum(c * c for c in ax))
    ax = [c / n for c in ax]

    def proj(v):
        d = sum(v[i] * ax[i] for i in range(3))
        return [v[i] - d * ax[i] for i in range(3)]
    u, w = proj(palm_normal(p, sd)), proj(list(want))
    cr = [u[1] * w[2] - u[2] * w[1], u[2] * w[0] - u[0] * w[2], u[0] * w[1] - u[1] * w[0]]
    ang = math.degrees(math.atan2(sum(cr[i] * ax[i] for i in range(3)), sum(u[i] * w[i] for i in range(3))))
    e0, e1 = f['forearm' + sd]
    fa = [e1[i] - e0[i] for i in range(3)]
    p = turn_about(p, ['hand' + sd], ax, ang)
    return turn_about(p, ['forearm' + sd], fa, ang)


# ---------- #2651 Einarmiger Latzug im halben Kniestand ----------
# Halber Kniestand (ablauf_sprint.half_kneel: linkes Bein vorn, rechtes Knie am Boden, Hüftgelenke 51 cm, Schulter-
# gelenke 101 cm), gebaut mit Blick −y und danach mit Blick zum Kabelturm (+x) gedreht. Rolle oben 210 cm, 60 cm vor
# dem rechten Schultergelenk. Rechter Arm gestreckt in Linie mit dem Kabel; Zug: Ellbogen nach unten an die Hüfte,
# Griff neben die rechte Schulter (100 cm). Linker Arm hängt. Rumpf aufrecht.
KPD_ROLLE_Z, KPD_D, KPD_END = 2.10, 0.60, 1.00


def kpd_body():
    return SPR['half_kneel']()


def kpd_rolle0(p):
    S = joint(p, 'upperarmR')
    return [S[0], S[1] - KPD_D, KPD_ROLLE_Z]


def kpd_pose(e):
    from lib import tilt
    e = round(e, 4)
    p = kpd_body()
    S = joint(p, 'upperarmR')
    a = _straight(S, kpd_rolle0(p), 'R')
    b = [S[0] - 0.10, S[1] - 0.10, KPD_END]
    c = [b[0] - 0.12, b[1] - 0.05, a[2] - 0.15]
    p = CA['arm_exact'](p, 'R', _bez(a, c, b, e), [-0.3, -0.6, -1.0])
    p = palm(p, 'R', GRIP_WANT['neutral']['R'])
    p = CA['arm_exact'](p, 'L', [joint(p, 'thighL')[0] + 0.07, joint(p, 'thighL')[1] + 0.02, 0.50], [0.3, 1.0, 0.0])
    return tilt(p, gz=90.0)


def kpd_props():
    from ablauf_carry import _grip
    r = [round(v, 4) for v in _rz90(kpd_rolle0(kpd_body()))]
    return G.mit_seil(G.kabelturm(r, 'links', 'handR', last=3), round(math.dist(r, _grip(kpd_pose(0.0), 'R')), 4)) + [
        {'t': 'handle', 'hand': 'R', 'len': 0.13}]


_KPD, _KPD_KEYS = _updown(kpd_pose, 29, 7, 46)
mv('ex-1-arm-half-kneeling-lat-pulldown', _KPD,
   ('Halber Kniestand 60 cm vor dem Kabelturm (Rolle oben, 210 cm), rechtes Knie am Boden, linker Fuß vorn (Knie 90°); '
    'Rumpf senkrecht; rechter Arm gestreckt in Linie mit dem Kabel schräg nach vorn oben, Einhandgriff 154 cm; linke Hand auf dem linken Oberschenkel.',
    {'O': 'Ziehen: rechter Ellbogen nach unten an die Hüfte, Griff neben die rechte Schulter (100 cm).',
     'O2': 'Kurz unten.',
     'D55': 'Zurück, bis der Arm gestreckt zur Rolle zeigt.'},
    'Becken, Rumpf aufrecht.',
    'Rumpf dreht.'),
   seq_of(_KPD_KEYS),
   {'cam': [1.3, -3.3, 1.15], 'target': [0.30, 0.0, 1.05], 'lens': 30},
   props=kpd_props(), ground='floor',
   soll={'A': {'ellbogenR': (2, 3), 'griffR': (None, None, 154), 'rumpf': (0, 4)},
         'O': {'griffR': (None, None, 100)}})


# ---------- Hang an der Klimmzugstange (#2652 und folgende, geraete.klimmzugstange) ----------
# Stange Oberkante 225 cm, Mitte BAR (2,234). hang(): Rumpf senkrecht (oder um lean geneigt), Mitte der Schultergelenke
# bei sh, Hände an den Griffpunkten der Stange, Ellbogen Richtung pole; Beine gestreckt geschlossen.
BAR = 2.234


def _sh_mid(p):
    return [(joint(p, 'upperarmL')[i] + joint(p, 'upperarmR')[i]) / 2 for i in range(3)]


def hang(sh, grips, poles=None, hand=(0.0, 0.0, 1.0), lean=0.0, head=0.0, legs=None, grip='ober'):
    """grips = {'L': (x, y, z), 'R': …}; poles je Seite (sonst nach außen); legs(p) setzt die Beine; grip: Griffart
    ('ober', 'unter', 'neutral'), die Hände drehen um ihre Längsachse (palm)."""
    from ablauf_lib import body, hand_to
    p = body((0.0, 0.0, 1.0), lean, head=head)
    if legs:
        p = legs(p)
    m = _sh_mid(p)
    p = dict(p, dx=p['dx'] + sh[0] - m[0], dy=p['dy'] + sh[1] - m[1], dz=p['dz'] + sh[2] - m[2])
    for sd, sx in (('L', 1), ('R', -1)):
        pole = (poles or {}).get(sd, [sx * 1.0, 0.3, 0.0])
        p = hand_to(p, sd, list(grips[sd]), list(pole), hand=list(hand))
    if grip:
        p = palms(p, GRIP_WANT[grip]['L'], GRIP_WANT[grip]['R'])
    return p


def palms(p, want_l, want_r=None):
    if want_r is None:
        want_r = want_l
    return palm(palm(p, 'L', want_l), 'R', want_r)


def _elbow(p, sd):
    import messung
    return messung.winkel(p, ROOT0)[0]['ellbogen' + sd]


def dead_hang_z(grips, x=0.0, y=0.0, elbow=3.0, **kw):
    """Schulterhöhe des toten Hangs (Ellbogen elbow)."""
    def f(z):
        q = hang((x, y, z), grips, **kw)
        return (_elbow(q, 'L') + _elbow(q, 'R')) / 2 - elbow
    return _bis(f, 1.3, 2.2)


# ---------- #2652 Archer-Klimmzug ----------
# Handmitten 120 cm auseinander. Zur rechten Hand: Schultergelenke 181 → 214 cm, der linke Arm bleibt fast gestreckt
# (Ellbogen 3 → 10°), deshalb wandert der Körper nur so weit nach rechts, wie der linke Arm reicht (Bisektion je Bild);
# der rechte Ellbogen beugt nach unten. Dann gespiegelt zur linken Hand.
AR_GRIPS = {'L': (0.60, 0.0, BAR), 'R': (-0.60, 0.0, BAR)}
AR_TOP = 2.14
AR_BACK = 0.14                       # oben Schultern hinter der Stange (Kopf frei, wie ablauf_core_flexion GC_BACK)
AR_Z0 = dead_hang_z(AR_GRIPS)


def ar_pose(e, sd='R'):
    e = round(e, 4)
    other = 'L' if sd == 'R' else 'R'
    sx = 1 if sd == 'L' else -1
    z = AR_Z0 + (AR_TOP - AR_Z0) * e
    y = AR_BACK * e
    poles = {sd: [sx * 0.3, 0.2, -1.0], other: [-sx * 1.0, 0.3, 0.0]}
    if e == 0:
        return hang((0.0, 0.0, z), AR_GRIPS, poles)
    x = _bis(lambda x: _elbow(hang((x, y, z), AR_GRIPS, poles), other) - (3.0 + 7.0 * e), 0.0, sx * 0.45)
    return hang((x, y, z), AR_GRIPS, poles)


def ar_poses():
    c = lambda t: 0.5 - 0.5 * math.cos(math.pi * t)
    keys = [(0, 'A', ar_pose(0.0))]
    for sd, t0, nm in (('R', 0, 'R'), ('L', 72, 'L')):
        keys += [(t0 + f, '%sU%d' % (nm, f), ar_pose(c(f / 29), sd)) for f in (6, 12, 18, 24) if f or t0]
        keys += [(t0 + 29, nm + 'O', ar_pose(1.0, sd)), (t0 + 36, nm + 'O2', ar_pose(1.0, sd))]
        keys += [(t0 + f, '%sD%d' % (nm, f), ar_pose(c(1 - (f - 36) / 36), sd)) for f in (43, 50, 58, 65)]
        if t0 == 0:
            keys.append((72, 'M', ar_pose(0.0)))
    return timed(keys, 144)


_AR, _AR_KEYS = ar_poses()
mv('ex-archer-pull-up', _AR,
   ('Toter Hang an der Klimmzugstange (225 cm) im Obergriff, Handmitten 120 cm auseinander, Arme 44° zur Senkrechten; '
    'Beine geschlossen.',
    {'RO': 'Zur rechten Hand: rechter Ellbogen beugt nach unten, der linke Arm bleibt fast gestreckt (10°) und flach; '
           'der Körper wandert nach rechts, Kinn über die Stange (Schultergelenke 214 cm).',
     'M': 'Absenken in die Mitte.',
     'LO': 'Zur linken Hand, gespiegelt.'},
    'Beine geschlossen, Hände an ihrem Platz.',
    'Beide Arme beugen gleich.'),
   seq_of(_AR_KEYS),
   {'cam': [0.0, -4.0, 1.70], 'target': [0.0, 0.0, 1.55], 'lens': 32},
   props=G.klimmzugstange(0.0, breit=1.40), ground='none',
   soll={'A': {'ellbogenR': (3, 3), 'ellbogenL': (3, 3)},
         'RO': {'ellbogenL': (10, 3), 'schulterR': (None, None, 214)}})


# ---------- Unterstützte Klimmzugmaschine (#2653, #2654; geraete.klimmzugmaschine, #1914) ----------
# Kniestand auf dem Polster: Oberschenkel und Rumpf senkrecht, Knie 90°, Unterschenkel waagrecht nach hinten, Füße
# gestreckt; Kniegelenke 5 cm über der Polsteroberseite, das Polster (30 cm tief) liegt 10 cm hinter den Knien mittig
# unter den Schienbeinen. Der Körper steigt senkrecht, das Polster gleitet am Schlitten mit. Gestreckte Arme an den
# Griffen 230 cm geben die Ausgangshöhe; oben Kinn 3 cm über den Griffen (Schultergelenke 219 cm).
KZM_TOP = 2.19


def kzm_legs(p):
    for sd, sx in (('L', 1), ('R', -1)):
        p['thigh' + sd] = dir_to('thigh' + sd, [sx * 0.02, 0.0, -1.0])
        p['shin' + sd] = dir_to('shin' + sd, [0.0, 1.0, -0.02])
        p['foot' + sd] = dir_to('foot' + sd, [0.0, 1.0, -0.25])
    return p


def kzm_pose(z, grips, poles, hand=(0.0, 0.0, 1.0), pad_top=None, grip='ober'):
    """Schultermitte auf Höhe z; Pose-Punkte PD (Polsteroberseite) und ST (Hub der obersten Platten: das Gegengewicht
    hebt sich, so weit das Polster unter seiner oberen Lage pad_top steht, und senkt sich, wenn es mit hochfährt)."""
    p = hang((0.0, 0.0, z), grips, poles, hand=hand, legs=kzm_legs, grip=grip)
    K = [(joint(p, 'shinL')[i] + joint(p, 'shinR')[i]) / 2 for i in range(3)]
    p = dict(p, PDx=0.0, PDy=K[1] + 0.10, PDz=K[2] - 0.05)
    if pad_top is not None:
        p = dict(p, STx=0.0, STy=0.0, STz=round(max(0.0, pad_top - p['PDz']), 4))
    return p


def kzm_moves(grips, poles, grip='ober'):
    z0 = dead_hang_z(grips, legs=kzm_legs, poles=poles)
    pad0 = kzm_pose(z0, grips, poles)['PDz']
    top = kzm_pose(KZM_TOP, grips, poles)['PDz']

    def at(e):
        return kzm_pose(z0 + (KZM_TOP - z0) * round(e, 4), grips, poles, pad_top=top, grip=grip)
    return at, pad0


def kzm_props(pad0, y):
    return G.klimmzugmaschine([0.0, round(y, 4), round(pad0, 4)])


# ---------- #2653 Unterstützte Klimmzüge im Untergriff ----------
# Gerade Mittelstange 20 cm vor den Schultern, Untergriff, Hände 45 cm; Ellbogen nach vorn unten.
KZC_GRIPS = {'L': (0.225, G.KZM_KINN_Y, G.KZM_GRIFF), 'R': (-0.225, G.KZM_KINN_Y, G.KZM_GRIFF)}
KZC_POLES = {'L': [0.3, -1.0, -0.6], 'R': [-0.3, -1.0, -0.6]}
_kzc_at, KZC_PAD0 = kzm_moves(KZC_GRIPS, KZC_POLES, grip='unter')
_KZC, _KZC_KEYS = _updown(_kzc_at, 31, 7, 48)
mv('ex-assisted-chin-ups', _KZC,
   ('Unterstützte Klimmzugmaschine: beide Knie auf dem Polster (Knie 90°, Unterschenkel nach hinten), Rumpf senkrecht; '
    'Untergriff an der geraden Mittelstange (230 cm), Hände 45 cm, Arme gestreckt.',
    {'O': 'Zug: Ellbogen nach vorn unten, Kinn 3 cm über die Stange; das Polster fährt mit nach oben.',
     'O2': 'Oben kurz halten.',
     'D57': 'Langsam absenken, bis die Arme gestreckt sind.'},
    'Knie auf dem Polster.',
    'Schwung.'),
   seq_of(_KZC_KEYS),
   {'cam': [-3.0, -2.6, 1.70], 'target': [0.0, 0.05, 1.50], 'lens': 30},
   props=kzm_props(KZC_PAD0, _KZC['A']['PDy']),
   soll={'A': {'ellbogenR': (3, 3), 'knieR': (90, 3)}, 'O': {'schulterR': (None, None, 219)}})


# ---------- #2654 Klimmzüge an der Maschine mit Unterstützung ----------
# Weitgriffe außen (Mitten 75 cm) im Obergriff; Ellbogen seitlich nach unten zu den Rippen.
KZO_GRIPS = {'L': (0.375, 0.0, G.KZM_GRIFF), 'R': (-0.375, 0.0, G.KZM_GRIFF)}
KZO_POLES = {'L': [1.0, 0.15, -0.5], 'R': [-1.0, 0.15, -0.5]}
_kzo_at, KZO_PAD0 = kzm_moves(KZO_GRIPS, KZO_POLES)
_KZO, _KZO_KEYS = _updown(_kzo_at, 31, 7, 48)
mv('ex-assisted-pull-up-machine', _KZO,
   ('Unterstützte Klimmzugmaschine: beide Knie auf dem Polster (Knie 90°, Unterschenkel nach hinten), Rumpf senkrecht; '
    'Obergriff an den Weitgriffen außen (230 cm, 75 cm), Arme gestreckt.',
    {'O': 'Zug: Ellbogen seitlich nach unten zu den Rippen; Körper und Polster steigen, Kinn 3 cm über den Griffen; '
          'das Gegengewicht senkt sich im Stapel.',
     'O2': 'Oben kurz halten.',
     'D57': 'Langsam absenken, bis die Arme gestreckt sind.'},
    'Knie auf dem Polster.',
    'Abdrücken mit den Beinen.'),
   seq_of(_KZO_KEYS),
   {'cam': [-3.0, -2.6, 1.70], 'target': [0.0, 0.05, 1.50], 'lens': 30},
   props=kzm_props(KZO_PAD0, _KZO['A']['PDy']),
   soll={'A': {'ellbogenR': (3, 3), 'knieR': (90, 3)}, 'O': {'schulterR': (None, None, 219)}})


# ---------- Klimmzug an der Stange (#2655 und folgende) ----------
# Toter Hang (Ellbogen 3°) bis oben: Schultergelenke 214 cm (Kinn 3 cm über der Stange), dabei 14 cm hinter die Stange,
# damit der Kopf frei bleibt (wie ablauf_core_flexion GC_BACK). Der Weg ist senkrecht; nur die Schultern gehen nach
# hinten.
PU_TOP, PU_BACK = 2.14, 0.14


def pu_moves(grips, poles, legs=None, grip='ober', top=PU_TOP, back=PU_BACK, hand=(0.0, 0.0, 1.0), back0=0.0):
    """back0: Schultern schon im toten Hang so weit hinter der Stange."""
    z0 = dead_hang_z(grips, y=back0, legs=legs, poles=poles, hand=hand)

    def at(e):
        e = round(e, 4)
        return hang((0.0, back0 + (back - back0) * e, z0 + (top - z0) * e), grips, poles, hand=hand, legs=legs,
                    grip=grip)
    return at, z0


def grips_bar(width, y=0.0):
    return {'L': (width / 2, y, BAR), 'R': (-width / 2, y, BAR)}


# ---------- #2655 Klimmzug mit Band ----------
# Obergriff 60 cm; rechtes Knie 90° in der Schlaufe (Oberschenkel senkrecht, Unterschenkel waagrecht nach hinten), linkes
# Bein gestreckt. Loop-Band (violett) mittig um die Stange, beide Stränge laufen gerade zur Schlaufe unter dem rechten
# Schienbein direkt hinter dem Knie (Pose-Punkte BA, BB); dazwischen liegen sie vorn auf der Brust (CA, CB). Damit das
# Band vor dem Gesicht frei herabläuft, hängt der Körper von Anfang an 13 cm hinter der Stange (oben 16 cm).
def bp_legs(p):
    p['thighR'] = dir_to('thighR', [-0.02, 0.0, -1.0])
    p['shinR'] = dir_to('shinR', [0.0, 1.0, 0.0])
    p['footR'] = dir_to('footR', [0.0, 1.0, -0.4])
    return p


BP_GRIPS = grips_bar(0.60)
_bp_at, BP_Z0 = pu_moves(BP_GRIPS, None, legs=bp_legs, back0=0.13, back=0.16)


def bp_pose(e, at=None):
    from lib import fk
    p = (at or _bp_at)(e)
    k, a = fk(p, ROOT0)['shinR']
    d = [a[i] - k[i] for i in range(3)]
    n = math.sqrt(sum(c * c for c in d))
    m = [k[i] + d[i] / n * 0.07 for i in range(3)]
    from lib import at, chest_frame
    fr = chest_frame(p, ROOT0)
    for nm, sd in (('CA', 0.03), ('CB', -0.03)):
        c = at(fr, BP_CHEST[0], BP_CHEST[1], sd)
        p = dict(p, **{nm + 'x': c[0], nm + 'y': c[1], nm + 'z': c[2]})
    return dict(p, BAx=m[0] + 0.03, BAy=m[1], BAz=m[2] - 0.055, BBx=m[0] - 0.03, BBy=m[1], BBz=m[2] - 0.055)


BP_CHEST = (0.15, -0.14)


def band_loop(top_y=0.0, color='#6B3FA0'):
    out = [{'t': 'line', 'from': 'p:BA', 'to': 'p:BB', 'r': 0.011, 'color': color}]
    for sx, pt, c in ((1, 'BA', 'CA'), (-1, 'BB', 'CB')):
        out.append({'t': 'line', 'from': [sx * 0.012, top_y, BAR + 0.012], 'to': 'p:' + c, 'r': 0.011, 'color': color})
        out.append({'t': 'line', 'from': 'p:' + c, 'to': 'p:' + pt, 'r': 0.011, 'color': color})
    out.append({'t': 'line', 'from': [-0.03, top_y, BAR + 0.018], 'to': [0.03, top_y, BAR + 0.018], 'r': 0.011,
                'color': color})
    return out


_BP, _BP_KEYS = _updown(bp_pose, 31, 7, 48)
mv('ex-assisted-pull-up', _BP,
   ('Hang an der Klimmzugstange (225 cm) im Obergriff, Hände 60 cm; Loop-Band mittig um die Stange, rechtes Knie 90° in '
    'der Schlaufe (Band unter dem Schienbein direkt hinter dem Knie), linkes Bein gestreckt; Arme gestreckt, Band '
    'gedehnt.',
    {'O': 'Zug: Ellbogen zu den Rippen, Kinn 3 cm über die Stange; das Band zieht sich zusammen.',
     'O2': 'Oben kurz halten.',
     'D57': 'Absenken, das Band dehnt sich wieder.'},
    'Knie in der Schlaufe, Band rutscht nicht.',
    'Abspringen aus dem Band; Schwingen.'),
   seq_of(_BP_KEYS),
   {'cam': [-2.2, -3.4, 1.60], 'target': [0.0, 0.05, 1.45], 'lens': 32},
   props=G.klimmzugstange(0.0) + band_loop(),
   soll={'A': {'ellbogenR': (3, 3), 'knieR': (90, 3), 'knieL': (6, 3)},
         'O': {'schulterR': (None, None, 214)}})


# ---------- #2656 Back Lever ----------
# An den Turnringen (230 cm, 50 cm auseinander; an der Stange liefen Hüfte und Beine beim Durchdrehen durch die Stange).
# Hände fest, Arme gestreckt: die Schultermitte liegt auf einem Kreis um die Achse durch die Hände (Winkel phi, 0 =
# senkrecht darunter, negativ = nach vorn). Der Körper dreht um die Querachse (theta: 0 Hang, 90 Rücken waagrecht mit
# den Füßen vorn, 180 kopfüber, 270 waagrecht Bauch nach unten, Füße hinten); Hüfte und Knie beugen beim Durchziehen.
# Back Lever: Arme 30° hinter dem Körper (zu den Füßen hin), also Schultern 52 cm vor und 30 cm unter den Händen.
BL_H = 2.30
BL_HX = 0.25


def bl_legs(p, hip, knee):
    a = math.radians(hip)
    b = math.radians(hip - knee)
    for sd, sx in (('L', 1), ('R', -1)):
        p['thigh' + sd] = dir_to('thigh' + sd, [sx * 0.02, -math.sin(a), -math.cos(a)])
        p['shin' + sd] = dir_to('shin' + sd, [0.0, -math.sin(b), -math.cos(b)])
        p['foot' + sd] = dir_to('foot' + sd, [0.0, -math.sin(b) - 0.25 * math.cos(b), -math.cos(b) + 0.25 * math.sin(b)])
    return p


def bl_pose(theta, phi, hip, knee):
    from ablauf_lib import body
    from lib import tilt
    p = bl_legs(body((0.0, 0.0, 1.0), 0.0, head=0.0), hip, knee)
    p = tilt(p, gx=-theta)
    L = CA['_arm_len']('L') - 1e-4          # der längere Arm; der rechte ist dann gerade gestreckt
    r = math.sqrt(L * L - (BL_HX - 0.166) ** 2)
    f = math.radians(phi)
    S = [0.0, r * math.sin(f), BL_H - r * math.cos(f)]
    m = _sh_mid(p)
    p = dict(p, dx=p['dx'] + S[0] - m[0], dy=p['dy'] + S[1] - m[1], dz=p['dz'] + S[2] - m[2])
    for sd, sx in (('L', 1), ('R', -1)):
        p = CA['arm_exact'](p, sd, [sx * BL_HX, 0.0, BL_H], [sx * 1.0, 0.0, 0.0])
    return palms(p, (0.0, -1.0, 0.0))


# Stützstellen (Bild, theta, phi, Hüfte, Knie); dazwischen linear, Posen alle 3 Bilder
BL_TRACK = [(0, 0, 0, 0, 0), (10, 20, 0, 70, 90), (20, 75, 0, 125, 130), (28, 135, 0, 115, 110),
            (34, 180, 0, 20, 10), (40, 195, -10, 0, 0), (62, 270, -60, 0, 0), (110, 270, -60, 0, 0),
            (116, 225, -35, 20, 10), (122, 180, 0, 60, 60), (130, 120, 0, 125, 130), (138, 50, 0, 100, 110),
            (144, 0, 0, 0, 0)]


def bl_at(f):
    for (f0, *a), (f1, *b) in zip(BL_TRACK, BL_TRACK[1:]):
        if f0 <= f <= f1:
            t = (f - f0) / (f1 - f0)
            t = 0.5 - 0.5 * math.cos(math.pi * t)
            return bl_pose(*[round(a[i] + (b[i] - a[i]) * t, 3) for i in range(4)])


def bl_poses():
    names = {0: 'A', 34: 'K', 62: 'O', 110: 'O2'}
    frames = sorted(set(range(0, 62, 3)) | {34, 62, 110} | set(range(113, 144, 3)))
    keys = [(f, names.get(f, 'F%d' % f), bl_at(f)) for f in frames]
    return timed(keys, 144)


def bl_props():
    return G.turnringe({'L': [BL_HX, 0.0, 3.60], 'R': [-BL_HX, 0.0, 3.60]})


_BL, _BL_KEYS = bl_poses()
mv('ex-back-lever', _BL,
   ('Toter Hang an den Turnringen (230 cm, 50 cm auseinander), Arme gestreckt.',
    {'K': 'Einrollen: Knie zur Brust, Beine zwischen den Armen hindurch nach vorn oben, bis der Körper kopfüber hängt '
          '(Füße rund 300 cm).',
     'O': 'Absenken: Hüfte gestreckt, der Körper senkt sich gestreckt hinter die Hände bis waagrecht, Bauch nach unten; '
          'Arme gestreckt 30° hinter dem Körper (Schultern 200 cm); halten.',
     'F122': 'Zurück: Hüfte beugen, Beine durch die Arme zurück in den Hang.'},
    'Arme gestreckt.',
    'Ellbogen beugen; Hohlkreuz.'),
   seq_of(_BL_KEYS),
   {'cam': [-4.0, 0.15, 2.00], 'target': [0.0, 0.10, 2.05], 'lens': 36},
   props=bl_props(),
   soll={'A': {'ellbogenR': (3, 4)}, 'K': {'knoechelR': (None, None, 302)},
         'O': {'schulterR': (None, None, 200), 'rumpf': (90, 4), 'ellbogenR': (3, 4)}})


# ---------- #2657 Klimmzug mit Bandunterstützung, Griff 70 cm ----------
# Wie #2655 (Band, rechtes Knie in der Schlaufe, Körper 13 cm hinter der Stange), Obergriff 70 cm; Ellbogen seitlich
# nach unten an die Flanken.
_bw_at, BW_Z0 = pu_moves(grips_bar(0.70), {'L': [1.0, 0.1, -0.4], 'R': [-1.0, 0.1, -0.4]}, legs=bp_legs, back0=0.13,
                         back=0.16)
_BW, _BW_KEYS = _updown(lambda e: bp_pose(e, _bw_at), 31, 10, 45)
mv('ex-band-assisted-pull-up', _BW,
   ('Hang an der Klimmzugstange (225 cm) im Obergriff, Hände 70 cm; Loop-Band mittig um die Stange, rechtes Knie 90° in '
    'der Schlaufe, linkes Bein gestreckt; Arme gestreckt.',
    {'O': 'Zug: Ellbogen seitlich nach unten an die Flanken, Kinn über die Stange (Schultergelenke 214 cm).',
     'O2': 'Oben kurz halten.',
     'D59': 'Zurück, bis die Arme gestreckt sind; das Band dehnt sich.'},
    'Knie im Band.',
    'Ruckartige Bewegungen.'),
   seq_of(_BW_KEYS),
   {'cam': [-2.2, -3.4, 1.60], 'target': [0.0, 0.05, 1.45], 'lens': 32},
   props=G.klimmzugstange(0.0) + band_loop(),
   soll={'A': {'ellbogenR': (3, 3), 'knieR': (90, 3)}, 'O': {'schulterR': (None, None, 214)}})


# ---------- Überzüge in Rückenlage (#2658 und folgende) ----------
# Rückenlage längs auf der Flachbank (ablauf_chest_fly.lying, Kopf nach hinten +y, Füße flach am Boden). Der Arm behält
# seinen Ellbogenwinkel; die Griffmitte liegt deshalb immer gleich weit vom Schultergelenk und läuft auf einem Bogen in
# der Ebene längs des Körpers (psi: 0 senkrecht über der Schulter, positiv zum Kopf hin). Ellbogen zeigen zur
# Fußseite bzw. zur Decke (senkrecht zur Linie Schulter–Griff).
CX = _load('ablauf_chest_fly')
PO_PAD = 0.44
PO_PLATE = (0.115, 0.03, '#24272F')    # leichte Last: je Seite eine 5-kg-Scheibe Ø 23 cm


def po_base(pivot_y=0.0):
    return CX['lying'](0, (pivot_y, PO_PAD))


def po_radius(sd, elbow):
    from ablauf_carry import _blen
    l1, l2 = _blen('upperarm' + sd), _blen('forearm' + sd) + 0.45 * _blen('hand' + sd)
    return math.sqrt(l1 * l1 + l2 * l2 + 2 * l1 * l2 * math.cos(math.radians(elbow)))


def po_arms(p, psi, elbow, gx, sides='LR'):
    """Griffe gx neben der Mitte; gibt Pose und Griffmitte (Mitte beider Hände) zurück."""
    a = math.radians(psi)
    g = None
    for sd in sides:
        sx = 1 if sd == 'L' else -1
        S = joint(p, 'upperarm' + sd)
        r = po_radius(sd, elbow) - (1e-4 if elbow < 1 else 0.0)
        ryz = math.sqrt(max(r * r - (sx * gx - S[0]) ** 2, 1e-6))
        t = [sx * gx, S[1] + ryz * math.sin(a), S[2] + ryz * math.cos(a)]
        pole = [sx * 0.15, -math.cos(a), math.sin(a)]
        p = CA['arm_exact'](p, sd, t, pole)
        g = t if g is None else [(g[i] + t[i]) / 2 for i in range(3)]
    return p, g


def po_psi_at(p, z, elbow, gx, sd='R'):
    """psi hinter dem Kopf, bei dem die Griffmitte auf Höhe z liegt."""
    return _bis(lambda s: po_arms(p, s, elbow, gx, sd)[1][2] - z, 90.0, 175.0)


def po_bench(p):
    """Flachbank längs so, dass ihr Kopfende mit dem Scheitel abschließt."""
    from lib import fk
    top = fk(p, ROOT0)['head'][1]
    return G.flachbank(0.0, round(top[1] + 0.10 - 0.61, 4))


# ---------- #2658 Langhantel-Überzug mit gebeugten Armen ----------
# SZ-Stange im Obergriff 50 cm, Ellbogen fest 60°: Start senkrecht über der Brust (Griff 10 cm fußwärts der Schultern),
# Senken im Bogen über das Gesicht hinter den Kopf bis auf Höhe des Polsters (44 cm).
BAP_EL, BAP_GX = 60.0, 0.25
BAP_BASE = po_base()
BAP_PSI0 = math.degrees(math.asin(-0.10 / po_radius('R', BAP_EL)))
BAP_PSI1 = po_psi_at(BAP_BASE, PO_PAD, BAP_EL, BAP_GX)


def bap_pose(e):
    psi = BAP_PSI0 + (BAP_PSI1 - BAP_PSI0) * round(e, 4)
    p, g = po_arms(BAP_BASE, psi, BAP_EL, BAP_GX)
    a = math.radians(psi)
    p = palms(p, (0.0, -math.cos(a), math.sin(a)))             # Obergriff: Handfläche fußwärts, schwenkt mit
    return dict(p, BBx=0.0, BBy=g[1], BBz=g[2])


def bap_poses():
    c = lambda t: 0.5 - 0.5 * math.cos(math.pi * t)
    keys = [(f, 'A' if f == 0 else 'U%d' % f, bap_pose(c(f / 48))) for f in (0, 10, 19, 29, 38)]
    keys.append((48, 'O', bap_pose(1.0)))
    keys += [(f, 'D%d' % f, bap_pose(c(1 - (f - 48) / 34))) for f in (55, 62, 69, 75)]
    keys += [(82, 'E', bap_pose(0.0)), (106, 'E2', bap_pose(0.0))]
    return timed(keys, 106)


_BAP, _BAP_KEYS = bap_poses()
mv('ex-bent-arm-barbell-pullover', _BAP,
   ('Rückenlage längs auf der Flachbank, Kopf am Bankende auf dem Polster, Füße flach am Boden; SZ-Stange im Obergriff '
    '(50 cm), Ellbogen 60° gebeugt, Stange senkrecht über der Brust.',
    {'O': 'Senken: die Stange im Bogen über das Gesicht hinter den Kopf bis auf Höhe des Polsters (44 cm).',
     'E': 'Zurück über die Brust.',
     'E2': 'Halten.'},
    'Ellbogen 60°, Rücken auf der Bank.',
    'Stange schlägt an den Kopf.'),
   seq_of(_BAP_KEYS),
   {'cam': [-3.0, 0.30, 0.75], 'target': [0.0, 0.30, 0.65], 'lens': 32},
   props=po_bench(BAP_BASE) + G.sz_stange('BB', achse='x', scheibe=PO_PLATE),
   soll={'A': {'ellbogenR': (60, 3), 'griffR': (None, None, None)}, 'O': {'ellbogenR': (60, 3),
                                                                        'griffR': (None, None, 44)}})


# ---------- #2659 Kurzhantel-Überzug mit gebeugten Armen, quer zur Bank ----------
# Quer über der Flachbank, nur die Schultern auf dem Polster (ablauf_hinge.ht_body: Schultergelenke 56 cm, Becken 35 cm),
# Füße flach. Eine Kurzhantel (12,5 kg, 34 cm) senkrecht, beide Handflächen unter der oberen Scheibe (Hände an der
# Mitte); die Hantel hängt in der Linie Griff–Schulter (Pose-Punkte DA oben, DB Ende). Ellbogen fest 60°.
HG = _load('ablauf_hinge')
HG.update(timed=timed, seq_of=seq_of, _bis=_bis)
CBP_EL, CBP_GX = 60.0, 0.035
CBP_BASE = HG['ht_body'](0.35, -0.85, ('db', 0.15))


def db_props(color='#24272F'):
    """Kurzhantel zwischen DA und DB (Köpfe DA–DC und DD–DB je 10 cm, Ø 11 cm; Griff 14 cm)."""
    return [{'t': 'line', 'from': 'p:DA', 'to': 'p:DB', 'r': 0.0165, 'color': '#8A8F99', 'metal': 1.0},
            {'t': 'line', 'from': 'p:DA', 'to': 'p:DC', 'r': 0.055, 'color': color},
            {'t': 'line', 'from': 'p:DD', 'to': 'p:DB', 'r': 0.055, 'color': color}]


def db_haende(p):
    """Kurzhantel senkrecht, beide Handflächen von unten an der oberen Scheibe; DA/DB äußere Enden der
    oberen und unteren Scheibe, DC/DD die inneren."""
    q = AD.unter_scheibe(p, 0.07, 0.10, 'T')
    return dict({k: v for k, v in q.items() if k[:-1] not in ('TA', 'TB', 'TC', 'TD')},
                **{n + c: q[t + c] for n, t in (('DA', 'TC'), ('DB', 'TD'), ('DC', 'TA'), ('DD', 'TB')) for c in 'xyz'})


CBP_PSI0 = math.degrees(math.asin(-0.05 / po_radius('R', CBP_EL)))
CBP_PSI1 = po_psi_at(CBP_BASE, 0.37, CBP_EL, CBP_GX)


def cbp_pose(e):
    p, g = po_arms(CBP_BASE, CBP_PSI0 + (CBP_PSI1 - CBP_PSI0) * round(e, 4), CBP_EL, CBP_GX)
    return db_haende(p)


def cbp_poses():
    c = lambda t: 0.5 - 0.5 * math.cos(math.pi * t)
    keys = [(f, 'A' if f == 0 else 'U%d' % f, cbp_pose(c(f / 48))) for f in (0, 10, 19, 29, 38)]
    keys.append((48, 'O', cbp_pose(1.0)))
    keys += [(f, 'D%d' % f, cbp_pose(c(1 - (f - 48) / 34))) for f in (55, 62, 69, 75)]
    keys += [(82, 'E', cbp_pose(0.0)), (106, 'E2', cbp_pose(0.0))]
    return timed(keys, 106)


_CBP, _CBP_KEYS = cbp_poses()
mv('ex-bent-arm-dumbbell-pullover', _CBP,
   ('Quer über der Flachbank, nur die Schultern auf dem Polster, Becken 35 cm, Füße flach; eine Kurzhantel senkrecht, '
    'beide Handflächen unter der oberen Scheibe; Ellbogen 60° gebeugt, Hantel über der Brust.',
    {'O': 'Senken: Hantel im Bogen hinter den Kopf bis 42 cm, 49 cm hinter den Schultern; Ellbogen zeigen schräg zur '
          'Decke.',
     'E': 'Zurück über die Brust.',
     'E2': '1 s halten.'},
    'Ellbogen 60°.',
    'Strecken der Ellbogen.'),
   seq_of(_CBP_KEYS),
   {'cam': [-3.0, -0.20, 0.75], 'target': [0.0, -0.20, 0.55], 'lens': 32},
   props=HG['ht_bench']() + db_props(),
   soll={'A': {'ellbogenR': (60, 3), 'schulterR': (None, None, 56), 'hueftR': (None, None, 35)},
         'O': {'ellbogenR': (60, 3), 'griffR': (None, None, 42)}})


# ---------- Latzugstation (#2660 und folgende, geraete.latzug) ----------
# Sitz 48 cm (ablauf_chest_fly.seated_upright: Hüftgelenke 57 cm, Oberschenkel waagrecht, Unterschenkel senkrecht),
# Oberschenkel unter den Rollen; Sitzvorderkante LZ_VORN vor den Hüftgelenken, Umlenkrolle 230 cm darüber. Der Aufsatz
# hängt am Pose-Punkt LB (Mitte); oben greifen die gestreckten Arme die Stange LZ_FWD vor den Schultergelenken (das Seil
# läuft schräg zur Rolle).
LZ_SEAT = 0.48
LZ_VORN = -0.30
LZ_FWD = 0.15


def lz_body(lean=0.0):
    return CX['seated_upright'](LZ_SEAT, 0.12, lean)


def lz_top(p, gx, fwd=LZ_FWD, sd='L'):
    """Griffmitte bei gestrecktem Arm (Griffe gx neben der Mitte, fwd vor den Schultergelenken)."""
    sx = 1 if sd == 'L' else -1
    S = joint(p, 'upperarm' + sd)
    y = S[1] - fwd
    L = CA['_arm_len'](sd) - 1e-4
    return [0.0, y, S[2] + math.sqrt(L * L - (sx * gx - S[0]) ** 2 - (y - S[1]) ** 2)]


def lz_set(p, bar, gx, pole, grip='ober'):
    """Hände an der Stange (Mitte bar, Griffe gx neben der Mitte), Griffart wie hang, Pose-Punkt LB."""
    for sd, sx in (('L', 1), ('R', -1)):
        p = CA['arm_exact'](p, sd, [bar[0] + sx * gx, bar[1], bar[2]], pole(sx))
    if grip:
        p = palms(p, GRIP_WANT[grip]['L'], GRIP_WANT[grip]['R'])
    return dict(p, LBx=bar[0], LBy=bar[1], LBz=bar[2])


def lz_props(pose_a, aufsatz=None, saeule=0.45):
    a = [0.0, LZ_VORN, 2.25]
    b = [pose_a['LBx'], pose_a['LBy'], pose_a['LBz']]
    return G.latzug(LZ_VORN, LZ_SEAT, pt='LB', l0=round(math.dist(a, b), 4), aufsatz=aufsatz, saeule=saeule)


# ---------- #2660 Enger Bizeps-Latzug ----------
# Untergriff an der Latzugstange, Handmitten 25 cm, Oberkörper 10° zurück; Zug an die obere Brust, Ellbogen nach vorn
# unten.
BCP_LEAN, BCP_GX = -10.0, 0.125
BCP_BODY = lz_body(BCP_LEAN)
BCP_TOP = lz_top(BCP_BODY, BCP_GX)
BCP_END_Y = 0.20


def bcp_pose(e):
    e = round(e, 4)
    S = _sh_mid(BCP_BODY)
    a = BCP_TOP
    b = [0.0, S[1] - BCP_END_Y, 1.10]
    bar = [a[i] + (b[i] - a[i]) * e for i in range(3)]
    return lz_set(BCP_BODY, bar, BCP_GX, lambda sx: [sx * 0.25, -1.0, -0.8], 'unter')


_BCP, _BCP_KEYS = _updown(bcp_pose, 31, 7, 48)
mv('ex-biceps-close-grip-pull-down', _BCP,
   ('Latzugstation, Sitz 48 cm, Oberschenkel unter den Rollen, Füße flach; Oberkörper 10° zurück; Untergriff an der '
    'Latzugstange, Handmitten 25 cm, Arme gestreckt (Stange 167 cm).',
    {'O': 'Ziehen: Ellbogen beugen bis 140°, sie zeigen nach vorn unten; Stange an die obere Brust (110 cm).',
     'O2': 'Unten kurz halten.',
     'D57': 'Zurück, bis die Arme gestreckt sind.'},
    'Oberkörper.',
    'Zurücklehnen.'),
   seq_of(_BCP_KEYS),
   {'cam': [-3.2, -0.30, 1.40], 'target': [0.0, -0.10, 1.20], 'lens': 32},
   props=lz_props(_BCP['A']),
   soll={'A': {'ellbogenR': (2, 3), 'rumpf': (-10, 3), 'griffR': (None, None, 167)},
         'O': {'ellbogenR': (140, 4), 'griffR': (None, None, 110)}})


# ---------- #2661 Überzug am Kabelzug auf der Schrägbank ----------
# Schrägbank 30° (ablauf_chest_fly.lying, Kopf nach hinten +y, Füße flach), Kopfende 80 cm vor dem Kabelturm, der hinter
# der Figur steht (geraete.kabelturm um 90° gedreht), Rolle hoch 210 cm. Gerade Stange (50 cm) am Pose-Punkt CB,
# Obergriff 40 cm (schulterbreit). Arme gestreckt auf dem Bogen um die Schultern (po_arms, Ellbogen 0): von 5 cm über den Oberschenkeln
# hoch, bis die Arme in Verlängerung des Rumpfes stehen (psi 60°), und zurück.
CIP_PIVOT = (0.0, 0.44)
CIP_BASE = CX['lying'](30, CIP_PIVOT)
CIP_GX = 0.20
CIP_ROLLE = [0.0, round(CIP_PIVOT[0] + 0.86 * math.cos(math.radians(30)) + 0.80, 4), 2.10]


def cip_thigh_gap(psi):
    """Abstand der Stange über dem rechten Oberschenkel (Linie Hüfte–Knie), in m."""
    from lib import fk
    p, g = po_arms(CIP_BASE, psi, 0.0, CIP_GX)
    h, k = fk(p, ROOT0)['thighR']
    d = [k[i] - h[i] for i in range(3)]
    t = max(0.0, min(1.0, sum((g[i] - h[i]) * d[i] for i in range(3)) / sum(c * c for c in d)))
    q = [h[i] + t * d[i] for i in range(3)]
    return g[2] - q[2]


CIP_PSI0 = _bis(lambda s: cip_thigh_gap(s) - 0.12, -175.0, -100.0)      # Stange 5 cm über dem Oberschenkel (Mitte 12)
CIP_PSI1 = 60.0


def cip_pose(e):
    psi = CIP_PSI0 + (CIP_PSI1 - CIP_PSI0) * round(e, 4)
    p, g = po_arms(CIP_BASE, psi, 0.0, CIP_GX)
    a = math.radians(psi)
    p = palms(p, (0.0, -math.cos(a), math.sin(a)))
    return dict(p, CBx=g[0], CBy=g[1], CBz=g[2])


def cip_poses():
    c = lambda t: 0.5 - 0.5 * math.cos(math.pi * t)
    keys = [(f, 'A' if f == 0 else 'U%d' % f, cip_pose(c(f / 43))) for f in (0, 9, 17, 26, 34)]
    keys.append((43, 'O', cip_pose(1.0)))
    keys += [(f, 'D%d' % f, cip_pose(c(1 - (f - 43) / 38))) for f in (51, 58, 66, 73)]
    keys += [(81, 'E', cip_pose(0.0)), (91, 'E2', cip_pose(0.0))]
    return timed(keys, 91)


def cip_props(a):
    from lib import fk
    turm = G.kabelturm(CIP_ROLLE, 'links', 'p:CB', last=3)
    l0 = round(math.dist(CIP_ROLLE, [a['CBx'], a['CBy'], a['CBz']]), 4)
    return (G.hantelbank(30, 0.0, CIP_PIVOT)
            + G.drehen_z90(G.mit_seil(turm, l0), (CIP_ROLLE[0], CIP_ROLLE[1])) + G.gerade_stange('CB'))


_CIP, _CIP_KEYS = cip_poses()
mv('ex-cable-incline-pushdown', _CIP,
   ('Schrägbank 30°, Kopfende 80 cm vor dem hohen Kabelzug (Rolle 210 cm); Rücken auf der Lehne, Füße flach; gerade '
    'Stange im Obergriff schulterbreit, Arme gestreckt nach vorn unten, Stange 5 cm über den Oberschenkeln.',
    {'O': 'Hoch: gestreckte Arme schwenken im Halbkreis über den Kopf, bis sie in Verlängerung des Rumpfes stehen.',
     'E': 'Zurück ziehen: im Halbkreis bis vor die Oberschenkel.',
     'E2': 'Kurz halten.'},
    'Ellbogenwinkel, Rücken an der Lehne.',
    'Ellbogen beugen.'),
   seq_of(_CIP_KEYS),
   {'cam': [-3.0, 0.55, 1.20], 'target': [0.0, 0.60, 1.00], 'lens': 30},
   props=cip_props(_CIP['A']),
   soll={'A': {'ellbogenR': (2, 3), 'rumpf': (-60, 3)},
         'O': {'ellbogenR': (2, 3), 'rumpf': (-60, 3)}})


# ---------- #2662 Klimmzug im Untergriff ----------
# Untergriff, Handmitten 45 cm; Ellbogen zeigen nach vorn unten (Pole vorn), Beine gestreckt.
_CU_at, CU_Z0 = pu_moves(grips_bar(0.45), {'L': [0.3, -1.0, -0.3], 'R': [-0.3, -1.0, -0.3]}, grip='unter')
_CU, _CU_KEYS = _updown(_CU_at, 31, 12, 43)
mv('ex-chinup', _CU,
   ('Toter Hang an der Klimmzugstange (225 cm) im Untergriff, Handmitten 45 cm; Schultergelenke 163 cm, Beine gestreckt.',
    {'O': 'Zug: Ellbogen nach vorn unten vor die Rippen beugen, Kinn über die Stange (Schultergelenke 214 cm).',
     'O2': 'Oben kurz halten.',
     'D52': 'Absenken bis zur vollen Armstreckung.'},
    'Beine, Rumpf.',
    'Schwung; halbe Streckung.'),
   seq_of(_CU_KEYS),
   {'cam': [-1.9, -3.3, 1.70], 'target': [0.0, 0.0, 1.60], 'lens': 32},
   props=G.klimmzugstange(0.0),
   soll={'A': {'ellbogenR': (2, 3), 'schulterR': (None, None, 163)},
         'O': {'ellbogenR': (148, 4), 'schulterR': (None, None, 214)}})


# ---------- #2663 Enges Latziehen zur Brust, 30° zurückgelehnt ----------
def lz_moves(lean, gx, end, pole, grip='ober'):
    """Latziehen: Körper lean (negativ = zurück), Griffe gx neben der Mitte, Stange senkrecht über dem Anfang …
    end = (vor den Schultergelenken, Höhe) der Stangenmitte unten."""
    body = lz_body(lean)
    top = lz_top(body, gx)
    S = _sh_mid(body)

    def at(e):
        e = round(e, 4)
        b = [0.0, S[1] - end[0], end[1]]
        bar = [top[i] + (b[i] - top[i]) * e for i in range(3)]
        return lz_set(body, bar, gx, pole, grip)
    return at, top, S


_CGF_at, CGF_TOP, CGF_S = lz_moves(-30.0, 0.175, (0.12, 1.04), lambda sx: [sx * 0.4, 0.3, -1.0])
_CGF, _CGF_KEYS = _updown(_CGF_at, 31, 24, 41)
mv('ex-close-grip-front-lat-pulldown', _CGF,
   ('Latzugstation, Sitz 48 cm, Oberschenkel unter den Rollen, Füße flach; Oberkörper 30° zurück, Brust raus; '
    'Obergriff an der Latzugstange, Handmitten 35 cm, Arme gestreckt (Stange 163 cm).',
    {'O': 'Ziehen: Ellbogen nach unten hinten, Stange an die obere Brust (104 cm).',
     'O2': 'Halten, Schulterblätter zusammen.',
     'D63': 'Zurück bis zur vollen Streckung.'},
    'Oberkörper bleibt bei 30°.',
    'Mit dem Oberkörper wippen.'),
   seq_of(_CGF_KEYS),
   {'cam': [-3.2, -0.30, 1.40], 'target': [0.0, -0.10, 1.20], 'lens': 32},
   props=lz_props(_CGF['A'], saeule=0.80),
   soll={'A': {'ellbogenR': (2, 3), 'rumpf': (-30, 3), 'griffR': (None, None, 163)},
         'O': {'griffR': (None, None, 104)}})


# ---------- #2664 Enges Latziehen ----------
_CGL_at, CGL_TOP, CGL_S = lz_moves(-15.0, 0.175, (0.12, 1.10), lambda sx: [sx * 0.3, 0.2, -1.0])
_CGL, _CGL_KEYS = _updown(_CGL_at, 31, 7, 48)
mv('ex-close-grip-lat-pull-down', _CGL,
   ('Latzugstation, Sitz 48 cm, Oberschenkel unter den Rollen, Füße flach; Brust hoch, Oberkörper 15° zurück; '
    'Obergriff an der Latzugstange, Handmitten 35 cm, Arme gestreckt (Stange 166 cm).',
    {'O': 'Ziehen: Ellbogen nach unten, 10 cm neben dem Rumpf; Stange vor die Brust (110 cm).',
     'O2': 'Unten kurz.',
     'D48': 'Zurück, bis die Arme gestreckt sind.'},
    'Oberkörper, Beine.',
    'Ellbogen fliegen nach außen.'),
   seq_of(_CGL_KEYS),
   {'cam': [-3.2, -0.30, 1.40], 'target': [0.0, -0.10, 1.20], 'lens': 32},
   props=lz_props(_CGL['A'], saeule=0.60),
   soll={'A': {'ellbogenR': (2, 3), 'rumpf': (-15, 3), 'griffR': (None, None, 166)},
         'O': {'griffR': (None, None, 110)}})


# ---------- #2665 Commando-Klimmzüge ----------
# Körper quer zur Stange: die Stange läuft von vorn nach hinten über die Kopfmitte (geraete.klimmzugstange um 90°
# gedreht). Rechte Hand vorn, linke dahinter, Handmitten 10 cm; die Handflächen zeigen zu verschiedenen Seiten (rechte
# Hand Untergriff: Handfläche nach links, linke Hand Obergriff: Handfläche nach rechts). Hoch links: der Körper weicht
# 15 cm nach links aus (Kopf links an der Stange vorbei, rechte Schulter an der Stange), dann gespiegelt nach rechts.
CM_GRIPS = {'L': (0.0, 0.05, BAR), 'R': (0.0, -0.05, BAR)}
CM_POLES = {'L': [0.5, -1.0, -0.3], 'R': [-0.5, -1.0, -0.3]}
CM_Z0 = dead_hang_z(CM_GRIPS, poles=CM_POLES, grip=None)
CM_SIDE = 0.15


def cm_pose(e, sx):
    """e 0 → 1: hoch; sx = 1 Kopf links an der Stange vorbei, −1 rechts."""
    e = round(e, 4)
    p = hang((sx * CM_SIDE * e, 0.0, CM_Z0 + (CM_TOP - CM_Z0) * e), CM_GRIPS, CM_POLES, grip=None)
    return palms(p, (-1.0, 0.0, 0.0), (1.0, 0.0, 0.0))


def cm_poses():
    c = lambda t: 0.5 - 0.5 * math.cos(math.pi * t)
    keys = []
    for t0, sx, nm in ((0, 1, 'L'), (72, -1, 'R')):
        keys += [(t0 + f, ('A' if t0 == 0 else 'B') if f == 0 else 'U%s%d' % (nm, f), cm_pose(c(f / 29), sx))
                 for f in (0, 7, 14, 22)]
        keys += [(t0 + 29, 'O' + nm, cm_pose(1.0, sx)), (t0 + 36, 'H' + nm, cm_pose(1.0, sx))]
        keys += [(t0 + f, 'D%s%d' % (nm, f), cm_pose(c(1 - (f - 36) / 36), sx)) for f in (45, 54, 63)]
    return timed(keys, 144)
CM_TOP = 2.04            # oben: rechter Ellbogen 153°, Kinn auf Stangenhöhe (Schulter unter der Stange)


_CM, _CM_KEYS = cm_poses()
mv('ex-commando-pull-ups', _CM,
   ('Körper quer zur Klimmzugstange (225 cm), die Stange läuft über die Kopfmitte von vorn nach hinten; rechte Hand vorn '
    'im Untergriff, linke dahinter im Obergriff, Handmitten 10 cm; Arme gestreckt, Schultergelenke 165 cm.',
    {'OL': 'Hoch links: Ellbogen beugen, Kopf geht links an der Stange vorbei, rechte Schulter an die Stange '
           '(Schultergelenke 204 cm).',
     'HL': 'Oben kurz.',
     'DL45': 'Absenken bis zur Streckung.',
     'OR': 'Hoch rechts: Kopf rechts an der Stange vorbei.',
     'HR': 'Oben kurz.',
     'DR117': 'Absenken bis zur Streckung.'},
    'Beine, Rumpf ohne Drehung.',
    'Schwung.'),
   seq_of(_CM_KEYS),
   {'cam': [-2.6, -2.2, 1.80], 'target': [0.0, 0.0, 1.60], 'lens': 32},
   props=G.drehen_z90(G.klimmzugstange(0.0), (0.0, 0.0)),
   soll={'A': {'ellbogenR': (2, 3), 'schulterR': (None, None, 165)},
         'OL': {'ellbogenR': (153, 4), 'schulterR': (None, None, 204), 'kopf': (15, None, None)},
         'OR': {'kopf': (-15, None, None)}})


# ---------- #2666 Kurzhantel-Pullover quer zur Bank ----------
# Wie #2659 quer über der Flachbank (CBP_BASE), Ellbogen fest 15°; Hantel (Griffmitte) über der Brust auf 103 cm,
# im Bogen hinter den Kopf bis 48 cm.
XBP_EL = 15.0                     # am Umkehrpunkt; über der Brust 18°, weil die Hände dort enger zusammenrücken
XBP_PSI0 = _bis(lambda s: po_arms(CBP_BASE, s, XBP_EL, CBP_GX, 'R')[1][2] - 1.08, -90.0, 0.0)          # Handgelenk; Griffmitte 103 cm
XBP_PSI1 = po_psi_at(CBP_BASE, 0.48, XBP_EL, CBP_GX)


def xbp_pose(e):
    p, g = po_arms(CBP_BASE, XBP_PSI0 + (XBP_PSI1 - XBP_PSI0) * round(e, 4), XBP_EL + 3.0 * (1.0 - e), CBP_GX)
    return db_haende(p)


_XBP, _XBP_KEYS = _updown(xbp_pose, 43, 10, 43)
mv('ex-cross-bench-dumbbell-pullovers', _XBP,
   ('Quer über der Flachbank, nur die Schultern auf dem Polster, Becken 35 cm, Füße flach; eine Kurzhantel senkrecht, '
    'beide Handflächen unter der oberen Scheibe; Arme bis auf 15° gestreckt, Hantel 103 cm über der Brust.',
    {'O': 'Senken: Hantel im Bogen über das Gesicht hinter den Kopf bis 48 cm, 58 cm hinter den Schultern.',
     'O2': 'Unten kurz.',
     'D62': 'Zurück im selben Bogen über die Brust.'},
    'Ellbogenwinkel, Becken, Füße.',
    'Ellbogen beugen und strecken.'),
   seq_of(_XBP_KEYS),
   {'cam': [-3.0, -0.20, 0.75], 'target': [0.0, -0.20, 0.60], 'lens': 32},
   props=HG['ht_bench']() + db_props(),
   soll={'A': {'ellbogenR': (15, 3), 'griffR': (None, None, 103)},
         'O': {'ellbogenR': (15, 3), 'griffR': (None, -58, 48)}})


# ---------- #2667 Dead Hang ----------
# Auf einem 20 cm hohen Tritt unter der Stange auf den Fußballen (ablauf_calf_raise.stand_calf, Fersen 8 cm hoch),
# Obergriff schulterbreit (Handmitten 45 cm), Arme fast gestreckt; Füße lösen, Körper sinkt in den toten Hang
# (Schultergelenke 163 cm), hängt ruhig und steigt zurück auf den Tritt.
CR = _load('ablauf_calf_raise')
DH_GRIPS = grips_bar(0.45)
DH_STEP = 0.20
DH_Z0 = dead_hang_z(DH_GRIPS)


def dh_stand(d):
    p = CR['stand_calf'](d, (0.12, DH_STEP), x=0.10)
    for sd, sx in (('L', 1), ('R', -1)):
        p = CA['arm_exact'](p, sd, list(DH_GRIPS[sd]), [sx * 1.0, 0.3, 0.0])
    return palms(p, GRIP_WANT['ober']['L'], GRIP_WANT['ober']['R'])
DH_D = -30.0                 # Sprunggelenke auf dem Tritt (Fußballen an der Vorderkante)


def dh_hang(z):
    return hang((0.0, 0.0, z), DH_GRIPS)


def dh_poses():
    a = dh_stand(DH_D)
    zs = _sh_mid(a)[2]
    m = dh_hang((zs + DH_Z0) / 2)
    h = dh_hang(DH_Z0)
    keys = [(0, 'A', a), (7, 'M', m), (14, 'H', h), (130, 'H2', h), (137, 'M2', m), (144, 'E', a)]
    return timed(keys, 144)


_DH, _DH_KEYS = dh_poses()
mv('ex-deadhang', _DH,
   ('Auf einem 20 cm hohen Tritt unter der Klimmzugstange (225 cm) auf den Fußballen, Hände greifen die Stange im '
    'Obergriff schulterbreit (Handmitten 45 cm), Ellbogen 43° gebeugt, Schultergelenke 167 cm.',
    {'H': 'Füße lösen sich vom Tritt, der Körper sinkt 4 cm, Arme strecken voll; toter Hang, Schultergelenke 163 cm, '
          'Fußsohlen 4 cm über dem Tritt.',
     'H2': 'Ruhig senkrecht hängen.',
     'E': 'Füße zurück auf den Tritt.'},
    'Kein Pendeln.',
    'Abspringen; Schaukeln.'),
   seq_of(_DH_KEYS),
   {'cam': [-1.9, -3.3, 1.70], 'target': [0.0, 0.0, 1.30], 'lens': 32},
   props=G.klimmzugstange(0.0) + [G.quader(-0.30, 0.30, -0.22, 0.22, 0.0, DH_STEP, G.SCHWARZ)],
   soll={'A': {'ellbogenR': (43, 4), 'schulterR': (None, None, 167)},
         'H': {'ellbogenR': (2, 3), 'schulterR': (None, None, 163)}})


# ---------- #2668 Fingerboard, 20-mm-Leiste ----------
# Leiste an der Wand vor der Figur, Oberkante 223 cm (die Finger liegen darauf, FB_EDGE ist die Höhe der Griffe), 2 cm tief; die Hand greift die Kante (Griffpunkt 2 cm unter der
# Oberkante, 1 cm vor der Leiste), Handmitten 45 cm. Stand flach auf einem 20 cm hohen Tritt (Schultergelenke 161 cm,
# Ellbogen leicht gebeugt), dann Knie 90° nach hinten beugen, Körper sinkt in den Hang mit gestreckten Armen.
FB_EDGE = 2.20
FB_WALL = -0.07
FB_GRIPS = {'L': (0.225, -0.01, FB_EDGE - 0.02), 'R': (-0.225, -0.01, FB_EDGE - 0.02)}
FB_SHY = 0.11


def fb_legs(k):
    def legs(p):
        a = math.radians(k)
        for sd in 'LR':
            p['thigh' + sd] = dir_to('thigh' + sd, [0.0, 0.0, -1.0])
            p['shin' + sd] = dir_to('shin' + sd, [0.0, math.sin(a), -math.cos(a)])
            p['foot' + sd] = dir_to('foot' + sd, [0.0, -math.cos(a) * 0.3 + math.sin(a) * 0.4, -1.0])
        return p
    return legs


FB_Z0 = dead_hang_z(FB_GRIPS, y=FB_SHY, legs=fb_legs(90))


def fb_stand():
    p = CR['stand_calf'](-20.0, (0.12 - FB_SHY, DH_STEP), x=0.10)
    for sd, sx in (('L', 1), ('R', -1)):
        p = CA['arm_exact'](p, sd, list(FB_GRIPS[sd]), [sx * 1.0, 0.3, 0.0])
    return palms(p, GRIP_WANT['ober']['L'], GRIP_WANT['ober']['R'])


def fb_poses():
    a = fb_stand()
    zs = _sh_mid(a)[2]
    m = hang((0.0, FB_SHY, zs), FB_GRIPS, legs=fb_legs(60))
    h = hang((0.0, FB_SHY, FB_Z0), FB_GRIPS, legs=fb_legs(90))
    keys = [(0, 'A', a), (7, 'M', m), (14, 'H', h), (125, 'H2', h), (134, 'M2', m), (144, 'E', a)]
    return timed(keys, 144)


_FB, _FB_KEYS = fb_poses()
mv('ex-fingerboard-20-mm-edge', _FB,
   ('Fingerboard an der Wand, Leiste 2 cm tief, Oberkante 223 cm; Stand auf einem 20 cm hohen Tritt, Finger auf der '
    'Kante, Hände 45 cm auseinander, Ellbogen 51° gebeugt, Schultergelenke 165 cm.',
    {'M': 'Knie beugen nach hinten, die Füße lösen sich vom Tritt.',
     'H': 'Körper sinkt 7 cm, bis die gestreckten Arme das Gewicht tragen (Schultergelenke 158 cm, Hüftgelenke 107 cm, '
          'Knie 90°, Füße hinter den Knien 61 cm hoch).',
     'H2': 'Ruhig hängen, Schulterblätter nach unten gezogen.',
     'E': 'Absteigen auf den Tritt.'},
    'Körper ruhig.',
    'Schwung; Fersen auf dem Tritt beim Hängen.'),
   seq_of(_FB_KEYS),
   {'cam': [-1.9, 2.4, 2.00], 'target': [0.0, 0.0, 1.75], 'lens': 32},
   props=[G.quader(-1.20, 1.20, FB_WALL - 0.05, FB_WALL, 0.0, 2.70, '#1D2027'),
          G.quader(-0.35, 0.35, FB_WALL, -0.01, FB_EDGE - 0.07, FB_EDGE + 0.03, G.HOLZ),
          G.quader(-0.40, 0.40, FB_WALL, 0.33, 0.0, DH_STEP, G.SCHWARZ)],
   soll={'A': {'ellbogenR': (51, 4), 'schulterR': (None, None, 165)},
         'H': {'ellbogenR': (2, 3), 'knieR': (90, 3), 'schulterR': (None, None, 158), 'hueftR': (None, None, 107)}})


# ---------- Front Lever an der Stange (#2669, #2670, #2674 und folgende) ----------
# Wie bl_pose, aber an der Klimmzugstange (Griffe auf BAR, Handmitten 2·FL_HX, Obergriff). theta 90: Rücken waagrecht,
# Gesicht nach oben, Füße vorn; phi negativ: Schultern vor der Stange.
FL_HX = 0.25


def fl_pose(theta, phi, hip, knee, hx=FL_HX):
    from ablauf_lib import body
    from lib import tilt
    p = bl_legs(body((0.0, 0.0, 1.0), 0.0, head=0.0), hip, knee)
    p = tilt(p, gx=-theta)
    L = CA['_arm_len']('L') - 1e-4
    r = math.sqrt(L * L - (hx - 0.166) ** 2)
    f = math.radians(phi)
    S = [0.0, r * math.sin(f), BAR - r * math.cos(f)]
    m = _sh_mid(p)
    p = dict(p, dx=p['dx'] + S[0] - m[0], dy=p['dy'] + S[1] - m[1], dz=p['dz'] + S[2] - m[2])
    for sd, sx in (('L', 1), ('R', -1)):
        p = CA['arm_exact'](p, sd, [sx * hx, 0.0, BAR], [sx * 1.0, 0.0, 0.0])
    return palms(p, (0.0, -1.0, 0.0))


def track_at(track, f, pose):
    for (f0, *a), (f1, *b) in zip(track, track[1:]):
        if f0 <= f <= f1:
            t = (f - f0) / (f1 - f0)
            t = 0.5 - 0.5 * math.cos(math.pi * t)
            return pose(*[round(a[i] + (b[i] - a[i]) * t, 3) for i in range(len(a))])


def fl_free(theta, S, hip, knee, pole, hx=FL_HX):
    """Wie fl_pose, aber Schultermitte frei bei S (Arme gebeugt, Ellbogen zur Seite pole)."""
    from ablauf_lib import body
    from lib import tilt
    p = bl_legs(body((0.0, 0.0, 1.0), 0.0, head=0.0), hip, knee)
    p = tilt(p, gx=-theta)
    m = _sh_mid(p)
    p = dict(p, dx=p['dx'] + S[0] - m[0], dy=p['dy'] + S[1] - m[1], dz=p['dz'] + S[2] - m[2])
    for sd, sx in (('L', 1), ('R', -1)):
        p = CA['arm_exact'](p, sd, [sx * hx, 0.0, BAR], [sx * pole[0], pole[1], pole[2]])
    return palms(p, (0.0, -1.0, 0.0))


# ---------- #2669 Front-Lever-Klimmzug ----------
# Aus dem gehockten Front Lever (Rücken waagrecht, Schultergelenke 45 cm vor der Stange) zieht die Figur waagrecht
# zur Stange: die Schultermitte wandert in Polarkoordinaten um die Stange (Winkel linear, der Abstand schrumpft früh,
# damit der Körper unter der Stange nicht absackt) unter der Stange
# hindurch bis 28 cm hinter sie auf 205 cm (Ellbogen 110°, zeigen zu den Füßen); das Becken kommt bis 23 cm vor die
# Stange, der Bauch liegt unter ihr.
FL_TUCK = (90.0, -48.0, 130.0, 140.0)
FLP_POLE = (0.4, -1.0, -0.6)
FLP_END = (0.28, 2.05)


def flp_pose(e):
    e = round(e, 4)
    a = fl_pose(*FL_TUCK)
    s0 = _sh_mid(a)
    v0 = (s0[1], s0[2] - BAR)
    v1 = (FLP_END[0], FLP_END[1] - BAR)
    r0, r1 = math.hypot(*v0), math.hypot(*v1)
    t0, t1 = math.atan2(v0[0], -v0[1]), math.atan2(v1[0], -v1[1])
    r, t = r1 + (r0 - r1) * (1 - e) ** 3, t0 + (t1 - t0) * e
    return fl_free(90.0, (0.0, r * math.sin(t), BAR - r * math.cos(t)), FL_TUCK[2], FL_TUCK[3], FLP_POLE)


_FLP, _FLP_KEYS = _updown(flp_pose, 34, 10, 43)
mv('ex-front-lever-pull-up', _FLP,
   ('Gehockter Front Lever an der Klimmzugstange (225 cm), Obergriff 50 cm: Rücken waagrecht, Gesicht nach oben, '
    'Arme gestreckt, Schultergelenke 183 cm, 45 cm vor der Stange; Knie über der Brust.',
    {'O': 'Ziehen: Ellbogen beugen bis 110°, zeigen zu den Füßen; der Körper bleibt waagrecht und gleitet unter der '
          'Stange hindurch nach oben, bis der Bauch unter der Stange liegt (Schultergelenke 205 cm, 28 cm hinter der '
          'Stange).',
     'O2': 'Oben kurz.',
     'D53': 'Zurück in die gestreckten Arme.'},
    'Rücken waagrecht, Hocke.',
    'Hüfte knickt ab; Schwung.'),
   seq_of(_FLP_KEYS),
   {'cam': [-3.6, -1.0, 1.90], 'target': [0.0, -0.25, 1.80], 'lens': 40},
   props=G.klimmzugstange(0.0),
   soll={'A': {'ellbogenR': (2, 3), 'rumpf': (-90, 3), 'schulterR': (None, 45, 183)},
         'O': {'ellbogenR': (110, 4), 'rumpf': (-90, 3), 'schulterR': (None, -28, 205)}})


# ---------- #2670 Front Lever gehockt ----------
FLT_TRACK = [(0, 0, 0, 0, 0), (19, 0, 0, 130, 140), (43, 90, -48, 130, 140), (115, 90, -48, 130, 140),
             (144, 0, 0, 0, 0)]


def flt_poses():
    names = {0: 'A', 19: 'K', 43: 'O', 115: 'O2', 144: 'E'}
    frames = sorted(set(range(0, 43, 3)) | {19, 43, 115, 144} | set(range(118, 144, 3)))
    keys = [(f, names.get(f, 'F%d' % f), track_at(FLT_TRACK, f, fl_pose)) for f in frames]
    return timed(keys, 144)


_FLT, _FLT_KEYS = flt_poses()
mv('ex-front-lever-tuck', _FLT,
   ('Toter Hang an der Klimmzugstange (225 cm), Obergriff schulterbreit (50 cm), Schultergelenke 163 cm.',
    {'K': 'Hocken: Knie 140° und Hüfte 130° beugen, Knie an die Brust.',
     'O': 'Kippen: gestreckte Arme drücken nach unten, der Rumpf kippt nach hinten, bis der Rücken waagrecht ist; '
          'Gesicht nach oben, Schultergelenke 183 cm, 45 cm vor der Stange, Becken 96 cm vor.',
     'O2': 'Halten, Arme gestreckt.',
     'E': 'Zurück in den senkrechten Hang, Beine strecken.'},
    'Arme gestreckt, Hocke.',
    'Ellbogen beugen; Hüfte hängt durch.'),
   seq_of(_FLT_KEYS),
   {'cam': [-3.6, -1.0, 1.80], 'target': [0.0, -0.25, 1.65], 'lens': 36},
   props=G.klimmzugstange(0.0),
   soll={'A': {'ellbogenR': (2, 3), 'schulterR': (None, None, 163)},
         'K': {'knieR': (140, 3), 'huefteR': (130, 3)},
         'O': {'ellbogenR': (2, 3), 'rumpf': (-90, 3), 'schulterR': (None, 45, 183), 'hueftR': (None, 96, 183)}})


# ---------- #2671 Latziehen eng vor die Brust (Ellbogen nach vorn) ----------
_FPN_at, FPN_TOP, FPN_S = lz_moves(-15.0, 0.15, (0.26, 1.10), lambda sx: [sx * 0.25, -1.0, -0.8])
_FPN, _FPN_KEYS = _updown(_FPN_at, 31, 7, 48)
mv('ex-front-pull-narrow', _FPN,
   ('Latzugstation, Sitz 48 cm, Oberschenkel unter den Rollen, Füße flach; Oberkörper 15° zurück; Obergriff in der '
    'Mitte der Latzugstange, Handmitten 30 cm, Arme gestreckt (Stange 166 cm).',
    {'O': 'Ziehen: Ellbogen beugen bis 130°, sie zeigen nach vorn unten (85 cm, vor den Rippen); Stange 110 cm, 26 cm vor '
          'den Schultern.',
     'O2': 'Unten kurz.',
     'D48': 'Zurück, bis die Arme gestreckt sind.'},
    'Oberkörper.',
    'Zurücklehnen; Schwung.'),
   seq_of(_FPN_KEYS),
   {'cam': [-1.7, -3.0, 1.40], 'target': [0.0, -0.10, 1.25], 'lens': 32},
   props=lz_props(_FPN['A'], saeule=0.60),
   soll={'A': {'ellbogenR': (2, 3), 'rumpf': (-15, 3), 'griffR': (None, None, 166)},
         'O': {'ellbogenR': (130, 4), 'griffR': (None, None, 110)}})


# ---------- #2672 Latziehen breit vor die Brust ----------
# Wie ex-latpull: Start aufrecht, beim Ziehen lehnt der Oberkörper 15° zurück; Handmitten 85 cm, Ellbogen seitlich
# nach unten; die Stange geht senkrecht 10 cm vor dem Gesicht vorbei bis vor die obere Brust.
FPW_GX = 0.425
FPW_TOP = lz_top(lz_body(0.0), FPW_GX, fwd=0.05)
FPW_END = (0.10, 1.15)


def fpw_pose(e):
    e = round(e, 4)
    body = lz_body(-15.0 * min(1.0, e / 0.3))
    S = _sh_mid(body)
    b = [0.0, S[1] - FPW_END[0], FPW_END[1]]
    bar = [FPW_TOP[i] + (b[i] - FPW_TOP[i]) * e for i in range(3)]
    return lz_set(body, bar, FPW_GX, lambda sx: [sx * 1.0, 0.1, -0.3])


_FPW, _FPW_KEYS = _updown(fpw_pose, 31, 7, 48)
mv('ex-front-pull-wide', _FPW,
   ('Latzugstation, Sitz 48 cm, Oberschenkel unter den Rollen, Füße flach; Oberkörper senkrecht; Obergriff an der '
    'Latzugstange, Handmitten 85 cm, Arme gestreckt (Stange 163 cm).',
    {'O': 'Ziehen: Oberkörper lehnt 15° zurück, Ellbogen seitlich nach unten; die Stange geht senkrecht vor dem Gesicht '
          'vorbei bis vor die obere Brust (115 cm).',
     'O2': 'Unten kurz.',
     'D48': 'Zurück, bis die Arme gestreckt sind; Oberkörper senkrecht.'},
    'Beine, Becken.',
    'Schwung; Stange hinter den Kopf.'),
   seq_of(_FPW_KEYS),
   {'cam': [-1.7, -3.0, 1.40], 'target': [0.0, -0.10, 1.25], 'lens': 32},
   props=lz_props(_FPW['A'], saeule=0.60),
   soll={'A': {'ellbogenR': (2, 3), 'rumpf': (0, 3), 'griffR': (None, None, 163)},
         'O': {'rumpf': (-15, 3), 'griffR': (None, None, 115)}})


# ---------- #2673 Frontheben mit Überzug ----------
# Rückenlage längs auf der Flachbank (po_base), Langhantel 25 kg (Scheiben Ø 23 cm), Obergriff 38 cm, Ellbogen fest 10°:
# die Stange liegt auf den Oberschenkeln, schwenkt im Halbkreis über die Brust hinter den Kopf bis auf Polsterhöhe und
# zurück.
FRP_EL, FRP_GX = 10.0, 0.19
FRP_BASE = po_base()
FRP_PSI0 = _bis(lambda s: po_arms(FRP_BASE, s, FRP_EL, FRP_GX, 'R')[1][2] - 0.64, -90.0, 0.0)
FRP_PSI1 = po_psi_at(FRP_BASE, 0.48, FRP_EL, FRP_GX)


def frp_pose(e):
    psi = FRP_PSI0 + (FRP_PSI1 - FRP_PSI0) * round(e, 4)
    p, g = po_arms(FRP_BASE, psi, FRP_EL, FRP_GX)
    a = math.radians(psi)
    p = palms(p, (0.0, -math.cos(a), math.sin(a)))
    return dict(p, BBx=0.0, BBy=g[1], BBz=g[2])


def frp_poses():
    c = lambda t: 0.5 - 0.5 * math.cos(math.pi * t)
    keys = [(f, 'A' if f == 0 else 'U%d' % f, frp_pose(c(f / 48))) for f in (0, 10, 19, 29, 38)]
    keys.append((48, 'O', frp_pose(1.0)))
    keys += [(f, 'D%d' % f, frp_pose(c(1 - (f - 48) / 48))) for f in (58, 67, 77, 86)]
    keys += [(96, 'E', frp_pose(0.0)), (106, 'E2', frp_pose(0.0))]
    return timed(keys, 106)


_FRP, _FRP_KEYS = frp_poses()
mv('ex-front-raise-and-pullover', _FRP,
   ('Rückenlage längs auf der Flachbank, Kopf am Bankende auf dem Polster, Füße flach am Boden; Langhantel im Obergriff '
    '(38 cm), Arme bis auf 10° gestreckt, Stange liegt vorn auf den Oberschenkeln (64 cm).',
    {'O': 'Hoch und über: Arme schwenken im Halbkreis über die Brust (114 cm) bis hinter den Kopf auf Polsterhöhe '
          '(48 cm, 61 cm hinter den Schultern).',
     'E': 'Derselbe Halbkreis zurück bis auf die Oberschenkel.',
     'E2': 'Pause.'},
    'Ellbogen 10°, Rücken auf der Bank.',
    'Ellbogen beugen; Hohlkreuz.'),
   seq_of(_FRP_KEYS),
   {'cam': [-3.2, 0.30, 0.75], 'target': [0.0, 0.25, 0.70], 'lens': 30},
   props=po_bench(FRP_BASE) + G.langhantel('BB'),
   soll={'A': {'ellbogenR': (10, 3), 'griffR': (None, None, 64)},
         'O': {'ellbogenR': (10, 3), 'griffR': (None, None, 48)}})


# ---------- #2674 Front Lever ----------
FLV_TRACK = [(0, 0, 0, 0, 0), (14, 0, 0, 130, 140), (26, 90, -48, 130, 140), (38, 90, -48, 0, 0),
             (110, 90, -48, 0, 0), (144, 0, 0, 0, 0)]


def flv_poses():
    names = {0: 'A', 26: 'K', 38: 'O', 110: 'O2', 144: 'E'}
    frames = sorted(set(range(0, 38, 3)) | {26, 38, 110, 144} | set(range(113, 144, 3)))
    keys = [(f, names.get(f, 'F%d' % f), track_at(FLV_TRACK, f, fl_pose)) for f in frames]
    return timed(keys, 144)


_FLV, _FLV_KEYS = flv_poses()
mv('ex-frontlever', _FLV,
   ('Toter Hang an der Klimmzugstange (225 cm), Obergriff schulterbreit (50 cm), Schultergelenke 163 cm.',
    {'K': 'Heben über den gehockten Front Lever: Knie zur Brust, Rücken waagrecht.',
     'O': 'Beine gestreckt nach vorn schieben: Körper waagrecht auf 183 cm, Gesicht nach oben, Schultergelenke 45 cm '
          'vor der Stange, Sprunggelenke 181 cm vor der Stange.',
     'O2': 'Halten: Hüfte gestreckt, Becken hängt nicht durch, Zehen gestreckt.',
     'E': 'Gestreckt zurück in den Hang.'},
    'Arme gestreckt, Körper gerade.',
    'Ellbogen beugen; Hüfte knickt ab.'),
   seq_of(_FLV_KEYS),
   {'cam': [-4.4, -1.3, 1.90], 'target': [0.0, -0.75, 1.55], 'lens': 32},
   props=G.klimmzugstange(0.0),
   soll={'A': {'ellbogenR': (2, 3), 'schulterR': (None, None, 163)},
         'K': {'knieR': (140, 3), 'huefteR': (130, 3)},
         'O': {'ellbogenR': (2, 3), 'rumpf': (-90, 3), 'huefteR': (0, 3), 'schulterR': (None, 45, 183),
               'knoechelR': (None, 181, 183)}})


# ---------- #2675 Latziehen mit vollem Bewegungsweg (Doppelturm) ----------
# Sitz quer auf der Flachbank (44 cm) mittig zwischen zwei Kabeltürmen (Rollen 210 cm, 3 m auseinander), Füße flach.
# Jede Hand hält den D-Griff ihres Turms; oben kreuzen die Arme über dem Kopf (rechte Hand 15 cm links der Mitte, vor
# der linken), fast gestreckt. Ziehen: Ellbogen nach unten außen neben die Rippen, Griffe im Bogen bis auf Schulterhöhe
# 25 cm außerhalb der Schultern; die Hände drehen dabei 90° in den Neutralgriff.
FR_SEAT = 0.44
FR_TX = 1.50
FR_ROLLE_Z = 2.10


def fr_body():
    from ablauf_lib import ankle_to
    p = CX['seated_upright'](FR_SEAT, 0.15)
    for sd, sx in (('L', 1), ('R', -1)):
        h = joint(p, 'thigh' + sd)
        p = ankle_to(p, sd, [sx * 0.15, h[1] - 0.42, 0.088], pole=(sx * 0.2, -1.0, 0.6))
        p['foot' + sd] = dir_to('foot' + sd, [0.0, -math.cos(math.radians(8.5)), -math.sin(math.radians(8.5))])
    return p


FR_BODY = fr_body()
FR_S = {sd: joint(FR_BODY, 'upperarm' + sd) for sd in 'LR'}


def fr_top(sd):
    """Hand oben über Kreuz: 15 cm jenseits der Mitte, rechte Hand vorn; Ellbogen 5°."""
    sx = 1 if sd == 'L' else -1
    S = FR_S[sd]
    t = [-sx * 0.15, S[1] + (0.04 if sd == 'L' else -0.04), 0.0]
    L = po_radius(sd, 5.0)
    t[2] = S[2] + math.sqrt(L * L - (t[0] - S[0]) ** 2 - (t[1] - S[1]) ** 2)
    return t


def fr_pose(e):
    e = round(e, 4)
    p = FR_BODY
    for sd, sx in (('L', 1), ('R', -1)):
        S = FR_S[sd]
        a = fr_top(sd)
        b = [S[0] + sx * 0.25, S[1], S[2]]
        # Bogen: seitlich linear, Höhe über einen Viertelkreis (erst nach außen, dann nach unten)
        u = 0.5 - 0.5 * math.cos(math.pi * e)
        t = [a[0] + (b[0] - a[0]) * math.sin(u * math.pi / 2), a[1] + (b[1] - a[1]) * u,
             a[2] + (b[2] - a[2]) * (1 - math.cos(u * math.pi / 2))]
        p = CA['arm_exact'](p, sd, t, [sx * 1.0, 0.0, -0.4])
        w = [-sx * e, -(1 - e), 0.0]
        p = palm(p, sd, w)
    return p


def fr_props(a):
    from ablauf_carry import _grip
    out = G.flachbank(0.0, 0.05, laengs='x')
    for sd, sx, seite in (('L', 1, 'links'), ('R', -1, 'rechts')):
        r = [sx * FR_TX, 0.0, FR_ROLLE_Z]
        out += G.mit_seil(G.kabelturm(r, seite, 'hand' + sd, last=2, seil_id='seil' + sd),
                          round(math.dist(r, _grip(a, sd)), 4))
        out.append({'t': 'handle', 'hand': sd, 'len': 0.13})
    return out


_FR, _FR_KEYS = _updown(fr_pose, 34, 7, 45)
mv('ex-full-range-of-motion-lat-pulldown', _FR,
   ('Sitz quer auf der Flachbank (44 cm) mittig zwischen zwei Kabeltürmen, Rollen oben (210 cm); Füße flach; jede Hand '
    'hält den D-Griff ihres Turms, die Arme kreuzen fast gestreckt über dem Kopf (rechte Hand 15 cm links der Mitte, '
    '156 cm), Handflächen nach vorn; Brust hoch.',
    {'O': 'Ziehen: Ellbogen nach unten außen bis neben die Rippen; Griffe im Bogen bis auf Schulterhöhe (104 cm), 25 cm '
          'außerhalb der Schultern; die Hände drehen 90° in den Neutralgriff.',
     'O2': 'Unten kurz.',
     'D50': 'Zurück: die Arme kreuzen wieder über dem Kopf.'},
    'Oberkörper aufrecht, Beine.',
    'Zurücklehnen; Schwung.'),
   seq_of(_FR_KEYS),
   {'cam': [0.0, -4.2, 1.40], 'target': [0.0, 0.0, 1.20], 'lens': 30},
   props=fr_props(_FR['A']),
   soll={'A': {'ellbogenR': (5, 3), 'griffR': (15, None, 156)},
         'O': {'griffR': (-41, None, 104)}})


# ---------- #2676 Gironda-Klimmzug zum Brustbein ----------
# Untergriff, Hände 50 cm. Start: Hang, Oberkörper 20° zurück, Knie 90° (Oberschenkel senkrecht, Unterschenkel nach
# hinten). Zug: der Oberkörper lehnt bis 50° zurück, Kopf in den Nacken, die Beine schwingen nach vorn (Hüfte 40°
# gebeugt); das untere Brustbein (GS_STERNUM im Rumpfrahmen) berührt oben die Stange von unten hinten.
GS_GRIPS = grips_bar(0.50)
GS_POLES = {'L': [0.4, -0.6, -1.0], 'R': [-0.4, -0.6, -1.0]}
GS_STERNUM = (0.11, -0.20)


def gs_legs(hip, knee):
    def legs(p):
        return bl_legs(p, hip, knee)
    return legs


def gs_body_pose(sh, lean, head, hip, knee):
    return hang(sh, GS_GRIPS, GS_POLES, lean=lean, head=head, legs=gs_legs(hip, knee), grip='unter')


def gs_sternum(p):
    from lib import at, chest_frame
    return at(chest_frame(p, ROOT0), GS_STERNUM[0], GS_STERNUM[1], 0.0)


def gs_top_sh(lean, head, hip, knee):
    """Schultermitte, bei der das untere Brustbein 2 cm hinter und 1 cm unter der Stangenmitte liegt."""
    p = gs_body_pose((0.0, 0.0, 2.0), lean, head, hip, knee)
    st = gs_sternum(p)
    m = _sh_mid(p)
    want = (0.0, 0.025, 2.235)
    return tuple(m[i] + want[i] - st[i] for i in range(3))


def gs_start_sh():
    p = gs_body_pose((0.0, 0.0, 1.6), -20.0, 0.0, 0.0, 90.0)
    y = 0.10 - (gs_sternum(p)[1] - _sh_mid(p)[1])
    z = dead_hang_z(GS_GRIPS, y=y, poles=GS_POLES, lean=-20.0, legs=gs_legs(0.0, 90.0), grip='unter')
    return (0.0, y, z)


GS_A = (gs_start_sh(), -20.0, 0.0, 0.0, 90.0)
GS_O = (gs_top_sh(-50.0, -30.0, 75.0, 90.0), -50.0, -30.0, 75.0, 90.0)


def gs_pose(e):
    e = round(e, 4)
    sh = tuple(GS_A[0][i] + (GS_O[0][i] - GS_A[0][i]) * e for i in range(3))
    v = [GS_A[k] + (GS_O[k] - GS_A[k]) * e for k in range(1, 5)]
    return gs_body_pose(sh, *v)
_GS, _GS_KEYS = _updown(gs_pose, 43, 10, 43)
mv('ex-gironda-sternum-chins', _GS,
   ('Hang an der Klimmzugstange (225 cm) im Untergriff, Hände 50 cm; Brust raus, Oberkörper 20° zurück, Knie 90° '
    'gebeugt (Unterschenkel nach hinten); Brustbein 10 cm hinter der Stange.',
    {'O': 'Zug: Ellbogen nach unten hinten; der Körper lehnt bis 50° zurück, Kopf in den Nacken, die Beine schwingen '
          'nach vorn; das untere Brustbein berührt die Stange (Schultergelenke 228 cm, 25 cm hinter der Stange, '
          'Ellbogen 116°).',
     'O2': 'Oben: Schulterblätter maximal zusammen.',
     'D62': 'Absenken in den Hang.'},
    'Griff, Knie 90°.',
    'Schwung; Kinn statt Brust an der Stange.'),
   seq_of(_GS_KEYS),
   {'cam': [-1.9, -3.3, 1.75], 'target': [0.0, 0.0, 1.70], 'lens': 32},
   props=G.klimmzugstange(0.0),
   soll={'A': {'ellbogenR': (2, 3), 'rumpf': (-20, 3), 'knieR': (90, 3)},
         'O': {'ellbogenR': (116, 4), 'rumpf': (-47, 4), 'schulterR': (None, -25, 228)}})


# ---------- #2677 Ice Cream Maker ----------
# Toter Hang → gestreckter Front Lever (fl_pose) → Klimmzug, bei dem sich der Körper aufrichtet, bis die Brust an der
# Stange ist (Schultermitte 14 cm hinter der Stange auf 218 cm, Körper senkrecht) → zurück in die Waagrechte → Hang.
# Während des Klimmzugs wandert die Schultermitte in Polarkoordinaten um die Griffe (wie flp_pose).
ICE_TOP = (0.14, 2.18)
ICE_POLE = (0.6, -0.6, -0.8)


def ice_pull(e):
    e = round(e, 4)
    a = fl_pose(90.0, -48.0, 0.0, 0.0)
    s0 = _sh_mid(a)
    v0 = (s0[1], s0[2] - BAR)
    v1 = (ICE_TOP[0], ICE_TOP[1] - BAR)
    r0, r1 = math.hypot(*v0), math.hypot(*v1)
    t0, t1 = math.atan2(v0[0], -v0[1]), math.atan2(v1[0], -v1[1])
    r, t = r1 + (r0 - r1) * (1 - e) ** 2, t0 + (t1 - t0) * e
    return fl_free(round(90.0 * (1 - e), 3), (0.0, r * math.sin(t), BAR - r * math.cos(t)), 0.0, 0.0, ICE_POLE)


def ice_poses():
    c = lambda t: 0.5 - 0.5 * math.cos(math.pi * t)
    keys = [(f, 'A' if f == 0 else 'S%d' % f, fl_pose(90 * c(f / 29), -48 * c(f / 29), 0, 0)) for f in (0, 7, 14, 22)]
    keys.append((29, 'W', fl_pose(90, -48, 0, 0)))
    keys += [(f, 'P%d' % f, ice_pull(c((f - 29) / 33))) for f in (36, 42, 49, 55)]
    keys.append((62, 'O', ice_pull(1.0)))
    keys += [(f, 'R%d' % f, ice_pull(c(1 - (f - 62) / 44))) for f in (71, 80, 89, 97)]
    keys.append((106, 'W2', fl_pose(90, -48, 0, 0)))
    keys += [(f, 'H%d' % f, fl_pose(90 * c(1 - (f - 106) / 38), -48 * c(1 - (f - 106) / 38), 0, 0))
             for f in (114, 121, 129, 136)]
    keys.append((144, 'E', fl_pose(0, 0, 0, 0)))
    return timed(keys, 144)


_ICE, _ICE_KEYS = ice_poses()
mv('ex-ice-scream-maker', _ICE,
   ('Toter Hang an der Klimmzugstange (225 cm), Obergriff schulterbreit (50 cm), Schultergelenke 163 cm.',
    {'W': 'Schwenken: gestreckte Arme drücken nach unten, der gestreckte Körper hebt sich bis waagrecht (183 cm).',
     'O': 'Klimmzug: Ellbogen beugen, der Körper richtet sich dabei auf, bis die Brust an der Stange ist '
          '(Schultergelenke 218 cm, Körper senkrecht).',
     'W2': 'Ellbogen strecken, der Körper kippt wieder in die Waagrechte.',
     'E': 'Gestreckt nach unten in den Hang schwenken.'},
    'Körper gestreckt, Hüfte knickt nicht.',
    'Schwung aus den Beinen.'),
   seq_of(_ICE_KEYS),
   {'cam': [-4.4, -1.3, 1.90], 'target': [0.0, -0.75, 1.55], 'lens': 32},
   props=G.klimmzugstange(0.0),
   soll={'A': {'ellbogenR': (2, 3), 'schulterR': (None, None, 163)},
         'W': {'rumpf': (-90, 3), 'schulterR': (None, None, 183)},
         'O': {'rumpf': (0, 3), 'schulterR': (None, -14, 218)}})


# ---------- #2678 Latziehen im Untergriff ----------
_ILP_at, ILP_TOP, ILP_S = lz_moves(0.0, 0.25, (0.14, 1.12), lambda sx: [sx * 0.3, -0.6, -1.0], 'unter')
_ILP, _ILP_KEYS = _updown(_ILP_at, 31, 7, 48)
mv('ex-inverted-lat-pull-down', _ILP,
   ('Latzugstation, Sitz 48 cm, Oberschenkel unter den Rollen, Füße flach; Oberkörper aufrecht; Untergriff an der '
    'Latzugstange, Handmitten 50 cm, Arme gestreckt (Stange 166 cm).',
    {'O': 'Ziehen: Stange vor die Brust (112 cm), die Ellbogen gehen nach unten bis hinter die Körperlinie.',
     'O2': 'Unten kurz.',
     'D48': 'Zurück, bis die Arme gestreckt sind.'},
    'Oberkörper.',
    'Zurücklehnen; Schwung.'),
   seq_of(_ILP_KEYS),
   {'cam': [-3.2, -0.30, 1.40], 'target': [0.0, -0.10, 1.20], 'lens': 32},
   props=lz_props(_ILP['A']),
   soll={'A': {'ellbogenR': (2, 3), 'rumpf': (0, 3), 'griffR': (None, None, 166)},
         'O': {'griffR': (None, None, 112)}})


# ---------- #2679 Muscle-up mit Kippschwung an den Turnringen ----------
# Ringe (Handpunkte) bleiben auf 240 cm, 50 cm auseinander; der Körper bewegt sich: Hang im falschen Griff (Handflächen
# zueinander) → Ausholen (Beine hinten, Hüfte gestreckt) → Kippen (Hüfte 60°, Brust zurück) → Zug (Ringe an die untere
# Brust) → Übergang (Schultern rollen vor, Ellbogen über die Ringe) → Stütz (Arme gestreckt) → zurück.
MU_Z = 2.40
MU_HX = 0.25
MU_GRIPS = {'L': (MU_HX, 0.0, MU_Z), 'R': (-MU_HX, 0.0, MU_Z)}


def mu_pose(sh, lean, hip, knee, pole, head=0.0):
    from ablauf_lib import body
    p = bl_legs(body((0.0, 0.0, 1.0), lean, head=head), hip, knee)
    m = _sh_mid(p)
    p = dict(p, dx=p['dx'] + sh[0] - m[0], dy=p['dy'] + sh[1] - m[1], dz=p['dz'] + sh[2] - m[2])
    for sd, sx in (('L', 1), ('R', -1)):
        p = CA['arm_exact'](p, sd, list(MU_GRIPS[sd]), [sx * pole[0], pole[1], pole[2]])
    return palms(p, GRIP_WANT['neutral']['L'], GRIP_WANT['neutral']['R'])




def mu_hang_z(y, lean=0.0, hip=0.0):
    return _bis(lambda z: (_elbow(mu_pose((0.0, y, z), lean, hip, 0.0, (1.0, 0.3, 0.0)), 'L')
                           + _elbow(mu_pose((0.0, y, z), lean, hip, 0.0, (1.0, 0.3, 0.0)), 'R')) / 2 - 3.0, 1.5, 2.0)


MU_TOP = _bis(lambda z: (_elbow(mu_pose((0.0, 0.0, z), 0.0, 0.0, 0.0, (0.3, 1.0, 0.0)), 'L')
                         + _elbow(mu_pose((0.0, 0.0, z), 0.0, 0.0, 0.0, (0.3, 1.0, 0.0)), 'R')) / 2 - 3.0, 2.95, 3.01)
MU_KEYS = {
    'A': lambda: mu_pose((0.0, 0.0, mu_hang_z(0.0)), 0.0, 0.0, 0.0, (1.0, 0.3, 0.0)),
    'B': lambda: mu_pose((0.0, -0.08, mu_hang_z(-0.08, 5.0, -25.0)), 5.0, -25.0, 10.0, (1.0, 0.3, 0.0), head=-10.0),
    'C': lambda: mu_pose((0.0, 0.10, mu_hang_z(0.10, -20.0, 50.0)), -20.0, 50.0, 10.0, (1.0, 0.3, 0.0), head=15.0),
    'D': lambda: mu_pose((0.0, 0.08, 2.58), -15.0, 10.0, 5.0, (0.3, 1.0, -1.0)),
    'E': lambda: mu_pose((0.0, -0.12, 2.62), 35.0, 35.0, 10.0, (0.3, 1.0, 0.6), head=10.0),
    'F': lambda: mu_pose((0.0, 0.0, MU_TOP), 0.0, 0.0, 0.0, (0.3, 1.0, 0.0)),
}


def mu_poses():
    seq = [(0, 'A', 'A'), (14, 'B', 'B'), (24, 'C', 'C'), (36, 'D', 'D'), (46, 'E', 'E'), (60, 'F', 'F'),
           (72, 'E2', 'E'), (82, 'D2', 'D'), (96, 'A2', 'A')]
    cache = {}
    keys = []
    for f, nm, k in seq:
        if k not in cache:
            cache[k] = MU_KEYS[k]()
        keys.append((f, nm, cache[k]))
    return timed(keys, 96)


_MU, _MU_KEYS = mu_poses()
mv('ex-kipping-muscle-up', _MU,
   ('Hang an den Turnringen (Ringe 240 cm, 50 cm auseinander) im falschen Griff (Handgelenke über den Ringen, '
    'Handflächen zueinander), Arme gestreckt, Schultergelenke 179 cm.',
    {'B': 'Ausholen: Beine schwingen 38 cm nach hinten, Brust vor (Hohlkreuz).',
     'C': 'Kippen: Beine schwingen nach vorn oben, Hüfte beugt; Kinn und Brust zurück.',
     'D': 'Zug: Hüfte streckt kräftig, die Arme ziehen die Ringe an die untere Brust (Schultergelenke 258 cm).',
     'E': 'Übergang: Schultern rollen nach vorn über die Ringe, Ellbogen gehen nach hinten oben.',
     'F': 'Drücken in den Stütz: Arme gestreckt, Ringe neben den Hüften, Schultergelenke 300 cm.',
     'E2': 'Zurück: über den Übergang …',
     'A2': '… in den Hang.'},
    'Ringe ruhig.',
    'Hängenbleiben im Übergang; Ringe weit auseinander.'),
   seq_of(_MU_KEYS),
   {'cam': [-4.2, -0.40, 2.20], 'target': [0.0, 0.0, 2.25], 'lens': 36},
   props=G.turnringe({'L': [MU_HX, 0.0, 3.90], 'R': [-MU_HX, 0.0, 3.90]}),
   soll={'A': {'ellbogenR': (2, 3), 'schulterR': (None, None, 179)},
         'D': {'schulterR': (None, None, 258)},
         'F': {'ellbogenR': (2, 3), 'schulterR': (None, None, 300)}})


# ---------- #2680 L-Sit-Klimmzüge ----------
# Obergriff 55 cm; Hüfte 90° gebeugt, Beine gestreckt waagrecht nach vorn (bl_legs).
LS_GRIPS = grips_bar(0.55)
_LS_at, LS_Z0 = pu_moves(LS_GRIPS, None, legs=lambda p: bl_legs(p, 90.0, 0.0))
_LS, _LS_KEYS = _updown(_LS_at, 36, 12, 48)
mv('ex-l-sit-pull-ups', _LS,
   ('Toter Hang an der Klimmzugstange (225 cm), Obergriff 55 cm; Hüfte 90° gebeugt, Beine gestreckt geschlossen '
    'waagrecht (Sprunggelenke 112 cm, 85 cm vor dem Körper).',
    {'O': 'Zug: Schultergelenke 163 → 214 cm, Kinn über der Stange; die Beine bleiben waagrecht (Sprunggelenke 163 cm).',
     'O2': 'Oben kurz halten.',
     'D58': 'Absenken bis zur Streckung, Beine bleiben waagrecht.'},
    'Hüfte 90°, Beine waagrecht.',
    'Beine sinken; Schwung.'),
   seq_of(_LS_KEYS),
   {'cam': [-3.8, -0.80, 1.60], 'target': [0.0, -0.30, 1.60], 'lens': 32},
   props=G.klimmzugstange(0.0),
   soll={'A': {'ellbogenR': (2, 3), 'huefteR': (90, 3), 'schulterR': (None, None, 163),
               'knoechelR': (None, 85, 112)},
         'O': {'huefteR': (90, 3), 'schulterR': (None, None, 214), 'knoechelR': (None, None, 163)}})


# ---------- #2681 Latziehen zurückgelehnt ----------
_LLB_at, LLB_TOP, LLB_S = lz_moves(-30.0, 0.275, (0.12, 1.05), lambda sx: [sx * 0.5, 1.0, -1.0])
_LLB, _LLB_KEYS = _updown(_LLB_at, 31, 7, 48)

# ---------- #2682 Latziehen mit geradem Rücken ----------
_LSB_at, LSB_TOP, LSB_S = lz_moves(0.0, 0.325, (0.14, 1.22), lambda sx: [sx * 1.0, 0.2, -0.4])
_LSB, _LSB_KEYS = _updown(_LSB_at, 31, 7, 48)
mv('ex-lat-pull-down-leaning-back', _LLB,
   ('Latzugstation, Sitz 48 cm, Oberschenkel unter den Rollen, Füße flach; Oberkörper 30° zurück; Obergriff an der '
    'Latzugstange, Handmitten 55 cm, Arme gestreckt (Stange 161 cm).',
    {'O': 'Ziehen: Stange schräg nach unten hinten an die obere Brust (105 cm), Ellbogen gehen hinter den Rumpf.',
     'O2': 'Unten kurz.',
     'D48': 'Zurück, bis die Arme gestreckt sind.'},
    'Oberkörper bleibt bei 30°.',
    'Mit dem Oberkörper wippen.'),
   seq_of(_LLB_KEYS),
   {'cam': [-3.2, -0.30, 1.40], 'target': [0.0, -0.10, 1.20], 'lens': 32},
   props=lz_props(_LLB['A'], saeule=0.80),
   soll={'A': {'ellbogenR': (2, 3), 'rumpf': (-30, 3), 'griffR': (None, None, 161)},
         'O': {'griffR': (None, None, 105)}})
mv('ex-lat-pull-down-straight-back', _LSB,
   ('Latzugstation, Sitz 48 cm, Oberschenkel unter den Rollen, Füße flach; Oberkörper senkrecht; Obergriff an der '
    'Latzugstange, Handmitten 65 cm, Arme gestreckt (Stange 165 cm).',
    {'O': 'Ziehen: Ellbogen seitlich nach unten, die Stange senkrecht knapp vor dem Kinn vorbei bis 122 cm.',
     'O2': 'Unten kurz.',
     'D48': 'Zurück, bis die Arme gestreckt sind.'},
    'Oberkörper senkrecht.',
    'Zurücklehnen; Schwung.'),
   seq_of(_LSB_KEYS),
   {'cam': [-3.2, -0.30, 1.40], 'target': [0.0, -0.10, 1.20], 'lens': 32},
   props=lz_props(_LSB['A']),
   soll={'A': {'ellbogenR': (2, 3), 'rumpf': (0, 3), 'griffR': (None, None, 165)},
         'O': {'griffR': (None, None, 122)}})


# ---------- Kurzhanteln in der Hand (Achse folgt der Hand) ----------
def hand_db(p, sd, pre, half=0.15, head=0.09):
    """Kurzhantel in der Hand sd: Griffmitte am Griffpunkt, Achse quer durch die Faust (Unterarmrichtung × Handfläche);
    Pose-Punkte pre+'A' … pre+'D' (Enden A/B, innere Kopfkanten C/D)."""
    from ablauf_carry import _grip
    from lib import fk
    g = _grip(p, sd)
    h0, h1 = fk(p, ROOT0)['hand' + sd]
    l = [h1[i] - h0[i] for i in range(3)]
    n = palm_normal(p, sd)
    ax = [l[1] * n[2] - l[2] * n[1], l[2] * n[0] - l[0] * n[2], l[0] * n[1] - l[1] * n[0]]
    m = math.sqrt(sum(c * c for c in ax))
    ax = [c / m for c in ax]
    out = {}
    for k, t in (('A', -half), ('C', -half + head), ('D', half - head), ('B', half)):
        for i, c in enumerate('xyz'):
            out[pre + k + c] = g[i] + t * ax[i]
    return dict(p, **out)


def hand_db_props(pre, r=0.05, color='#24272F'):
    return [{'t': 'line', 'from': 'p:%sA' % pre, 'to': 'p:%sB' % pre, 'r': 0.015, 'color': '#8A8F99', 'metal': 1.0},
            {'t': 'line', 'from': 'p:%sA' % pre, 'to': 'p:%sC' % pre, 'r': r, 'color': color},
            {'t': 'line', 'from': 'p:%sD' % pre, 'to': 'p:%sB' % pre, 'r': r, 'color': color}]


# ---------- #2683 Überzug vorgebeugt mit Kurzhanteln ----------
# Stand hüftbreit, Knie 20°, Oberkörper 80° vor (ablauf_horizontal_pull.br_body); gestreckte Arme schwenken von senkrecht
# unter den Schultern nach hinten, bis sie parallel zum Rumpf neben der Hüfte sind; Neutralgriff, Kurzhanteln 8 kg.
HP = _load('ablauf_horizontal_pull')
LPD_BODY = HP['br_body'](76.5, 0.20)


def lpd_pose(e):
    e = round(e, 4)
    from ablauf_lib import joint as jt
    p = LPD_BODY
    S, H = _sh_mid(p), [(jt(p, 'thighL')[i] + jt(p, 'thighR')[i]) / 2 for i in range(3)]
    u = [H[i] - S[i] for i in range(3)]
    end = math.degrees(math.atan2(u[1], -u[2]))           # Winkel der Rumpfrichtung gegen senkrecht unten
    a = math.radians(end * e)
    for sd, sx in (('L', 1), ('R', -1)):
        Sj = jt(p, 'upperarm' + sd)
        t = _straight(Sj, [Sj[0] + sx * 0.15 * math.sin(a), Sj[1] + math.sin(a), Sj[2] - math.cos(a)], sd)
        p = CA['arm_exact'](p, sd, t, [sx * 1.0, 0.0, 0.0])
        p = palm(p, sd, GRIP_WANT['neutral'][sd])
        p = hand_db(p, sd, 'E' if sd == 'L' else 'F')
    return p
_LPD, _LPD_KEYS = _updown(lpd_pose, 29, 10, 38)
mv('ex-lat-pull-dumbbell', _LPD,
   ('Stand hüftbreit, Knie 20°, Oberkörper 80° vor, Rücken gerade (Schultergelenke 97 cm); Kurzhanteln 8 kg im '
    'Neutralgriff, Arme gestreckt senkrecht unter den Schultern (Hanteln 36 cm).',
    {'O': 'Nach hinten: gestreckte Arme schwenken, bis sie parallel zum Rumpf sind; Hanteln knapp hinter der Hüfte '
          '(87 cm).',
     'O2': 'Halten.',
     'D47': 'Zurück, bis die Arme senkrecht hängen.'},
    'Oberkörper 80°, Knie.',
    'Ellbogen beugen (Rudern); Oberkörper richtet sich auf.'),
   seq_of(_LPD_KEYS),
   {'cam': [-3.0, -0.10, 0.90], 'target': [0.0, -0.05, 0.70], 'lens': 32},
   props=hand_db_props('E') + hand_db_props('F'),
   soll={'A': {'ellbogenR': (2, 3), 'rumpf': (80, 3), 'schulterR': (None, None, 97), 'griffR': (None, None, 36)},
         'O': {'ellbogenR': (2, 3), 'rumpf': (80, 3), 'griffR': (None, None, 87)}})


# ---------- #2684 Einarmiges Latziehen über Kreuz im Kniestand ----------
# Aufrechter Kniestand (ablauf_anti_extension.kneel), Kabelturm rechts neben der Person (Rolle 210 cm, 50 cm rechts der
# rechten Schulter). Die linke Hand greift den Einhandgriff quer vor dem Gesicht rechts oben (Arm gestreckt), zieht
# diagonal nach links unten bis neben die linke Hüfte (61 cm, Ellbogen 90°, zeigt nach hinten unten).
def xb_base():
    from ablauf_anti_extension import kneel
    return kneel(0.0, 0.0, head=0.0)


XB_BASE = xb_base()
XB_S = joint(XB_BASE, 'upperarmL')
XB_ROLLE = [round(joint(XB_BASE, 'upperarmR')[0] - 0.50, 4), round(XB_S[1], 4), 2.10]
XB_A = _straight(XB_S, [-0.25, XB_S[1] - 0.15, XB_S[2] + 0.41], 'L')
XB_B = [0.30, XB_S[1] + 0.05, 0.61]


def xb_pose(e):
    e = round(e, 4)
    t = [XB_A[i] + (XB_B[i] - XB_A[i]) * e for i in range(3)]
    t[1] -= 0.15 * math.sin(math.pi * e)                         # vor der Brust vorbei
    p = CA['arm_exact'](XB_BASE, 'L', t, [0.6, -0.6 + 1.2 * e, -1.0 + 0.4 * e])
    return palm(p, 'L', [-1.0 + e, -0.3, 0.0])


def xb_props():
    from ablauf_carry import _grip
    return G.mit_seil(G.kabelturm(XB_ROLLE, 'rechts', 'handL', last=2),
                      round(math.dist(XB_ROLLE, _grip(xb_pose(0.0), 'L')), 4)) + [
        {'t': 'handle', 'hand': 'L', 'len': 0.13}, G.matte((0.0, 0.10), 'x')]


_XB, _XB_KEYS = _updown(xb_pose, 29, 7, 46)
mv('ex-lat-pulldown-cross-body-single-arm', _XB,
   ('Aufrechter Kniestand auf der Matte, Kabelturm rechts (Rolle oben, 210 cm), rechte Schulter 50 cm vom Turm; die '
    'linke Hand hält den Einhandgriff, Arm gestreckt quer vor dem Gesicht nach rechts oben (Griff 143 cm, 25 cm rechts '
    'der Mitte).',
    {'O': 'Ziehen: linker Ellbogen beugt bis 90° und zieht diagonal nach links unten; Griff neben der linken Hüfte '
          '(61 cm).',
     'O2': 'Unten kurz.',
     'D45': 'Zurück, bis der Arm gestreckt zur Rolle zeigt.'},
    'Rumpf aufrecht, Becken.',
    'Rumpf dreht mit.'),
   seq_of(_XB_KEYS),
   {'cam': [0.0, -3.6, 1.20], 'target': [-0.20, 0.0, 1.10], 'lens': 30},
   props=xb_props(),
   soll={'A': {'ellbogenL': (2, 3)}, 'O': {'ellbogenL': (90, 4)}})


# ---------- #2685 Latziehen (Lat-Pulldown) ----------
# Obergriff an den Knickstellen (Handmitten 80 cm). Oben aufrecht, Schultern hochgezogen (Schlüsselbeine gekippt,
# shrug wie ablauf_olympic), Arme gestreckt 10° nach vorn; Einleiten: 15° zurücklehnen, Schultern runter; Ziehen bis
# vor das obere Brustbein (Ellbogen neben die Rippen, hinter die Körperlinie); halten; zurück; oben Schultern hoch.
def shrug(p, dz):
    from lib import fk
    f = fk(p, ROOT0)
    q = dict(p)
    for sd in 'LR':
        a, b = f['clav' + sd]
        q['clav' + sd] = dir_to('clav' + sd, [b[0] - a[0], b[1] - a[1], b[2] - a[2] + dz])
    return q


LP_GX = 0.40
LP_DZ = 0.04                     # Kippen der Schlüsselbeine: Schultergelenke 4 cm höher
LP_FWD = 0.11                    # gestreckter Arm 10° nach vorn


def lp_body(lean, up):
    return shrug(lz_body(lean), LP_DZ * up) if up else lz_body(lean)


LP_TOP = lz_top(lp_body(0.0, 1.0), LP_GX, fwd=LP_FWD)


def lp_pose(lean_e, pull_e, up):
    """lean_e 0 → 1: 0 → 15° zurück; pull_e 0 → 1: Arme gestreckt → Stange vor dem Brustbein; up: Schultern hoch."""
    body = lp_body(-15.0 * lean_e, up)
    if pull_e == 0:
        bar = lz_top(body, LP_GX, fwd=LP_FWD)
    else:
        S = _sh_mid(body)
        a = lz_top(body, LP_GX, fwd=LP_FWD)
        b = [0.0, S[1] - LP_END[0], LP_END[1]]
        bar = [a[i] + (b[i] - a[i]) * pull_e for i in range(3)]
    return lz_set(body, bar, LP_GX, lambda sx: [sx * 1.0, 0.5, -0.5])


LP_END = (0.18, 1.13)


def lp_poses():
    c = lambda t: 0.5 - 0.5 * math.cos(math.pi * t)
    keys = [(0, 'A', lp_pose(0, 0, 1)), (7, 'I', lp_pose(1, 0, 0))]
    keys += [(f, 'P%d' % f, lp_pose(1, round(c((f - 7) / 24), 4), 0)) for f in (13, 19, 25)]
    keys += [(31, 'O', lp_pose(1, 1, 0)), (38, 'O2', lp_pose(1, 1, 0))]
    keys += [(f, 'R%d' % f, lp_pose(round(1 - 0.8 * c((f - 38) / 44), 4), round(1 - c((f - 38) / 44), 4), 0))
             for f in (49, 60, 71)]
    keys += [(82, 'R', lp_pose(0.2, 0, 0)), (86, 'E', lp_pose(0, 0, 1))]
    return timed(keys, 86)


_LP, _LP_KEYS = lp_poses()
mv('ex-latpull', _LP,
   ('Latzugstation, Sitz 48 cm, Füße flach 30 cm auseinander, Knie 90°, Oberschenkel unter den Rollen; Obergriff an '
    'den Knickstellen (Handmitten 80 cm), Arme gestreckt 10° nach vorn, Stange 167 cm; Schultern hochgezogen '
    '(Schultergelenke 112 cm), Oberkörper senkrecht.',
    {'I': 'Einleiten: Oberkörper lehnt 15° zurück, Brust hebt sich, Schultern ziehen 4 cm nach unten.',
     'O': 'Ziehen: Ellbogen beugen und ziehen seitlich nach unten hinten neben die Rippen; Stange 113 cm, 8 cm vor dem '
          'oberen Brustbein; der Gewichtsstapel hebt sich gleich weit.',
     'O2': 'Halten: Schulterblätter zusammen.',
     'R': 'Zurück: die Arme strecken sich gleichmäßig.',
     'E': 'Oben: Schultern lassen sich nach oben ziehen, Oberkörper senkrecht.'},
    'Beine, Becken.',
    'Schwung; Stange hinter den Kopf.'),
   seq_of(_LP_KEYS),
   {'cam': [-1.7, -3.0, 1.40], 'target': [0.0, -0.10, 1.25], 'lens': 32},
   props=lz_props(_LP['A'], saeule=0.60),
   soll={'A': {'ellbogenR': (2, 3), 'rumpf': (0, 3), 'schulterR': (None, None, 112), 'griffR': (None, None, 167)},
         'O': {'rumpf': (-15, 3), 'griffR': (None, None, 113), 'schulterR': (None, -14, 107), 'ellbogenR': (121, 4)}})


# ---------- #2686 Hohes Rudern an der Hebelmaschine (geraete.hebel_hochrudern, #1895) ----------
# Sitz 45 cm mit Knierollen, Rumpf senkrecht (lz-Sitz wie Latzug, aber Sitz 45). Obergriff 60 cm: vorn gestreckt 45°
# nach vorn oben, unten auf Schulterhöhe 5 cm vor den Schultern (Ellbogen hinter dem Rumpf). Beide Enden liegen auf
# einem Kreis (Hebel 90 cm) um die Achse; die liegt dafür vorn unten (85 cm vor den Schultern, 69 cm hoch), der Hebel
# steigt über den Knien nach hinten oben zum Griff.
HR_SEAT = 0.45
HR_GX = 0.30
HR_R = 0.90


def hr_body():
    return CX['seated_upright'](HR_SEAT, 0.15)


HR_BODY = hr_body()


def hr_ends():
    S = joint(HR_BODY, 'upperarmR')
    L = CA['_arm_len']('R') - 1e-4
    r = math.sqrt(L * L - (HR_GX - abs(S[0])) ** 2)
    a = [-HR_GX, S[1] - r * math.sqrt(0.5), S[2] + r * math.sqrt(0.5)]
    b = [-HR_GX, S[1] - 0.05, S[2] + 0.02]
    return a, b


def hr_axis():
    a, b = hr_ends()
    my, mz = (a[1] + b[1]) / 2, (a[2] + b[2]) / 2
    dy, dz = b[1] - a[1], b[2] - a[2]
    c = math.hypot(dy, dz)
    h = math.sqrt(HR_R ** 2 - (c / 2) ** 2)
    ny, nz = -dz / c, dy / c
    if ny > 0:                                  # Mittelpunkt vorn (−y)
        ny, nz = -ny, -nz
    return (my + h * ny, mz + h * nz)


def hr_pose(e):
    e = round(e, 4)
    p = HR_BODY
    a, b = hr_ends()
    ay, az = hr_axis()
    a0, a1 = math.atan2(a[2] - az, a[1] - ay), math.atan2(b[2] - az, b[1] - ay)
    t = a0 + (a1 - a0) * e
    g = [HR_GX, ay + HR_R * math.cos(t), az + HR_R * math.sin(t)]
    if e:
        p = HP['retract'](p, 8.0 * e)
    pts = {}
    for sd, sx in (('L', 1), ('R', -1)):
        gs = [sx * HR_GX, g[1], g[2]]
        p = CA['arm_exact'](p, sd, gs, [sx * 0.6, 1.0, -0.6])
        h = [ay + 0.25 * (ay - g[1]) / HR_R, az + 0.25 * (az - g[2]) / HR_R]
        pts.update({'G%sx' % sd: gs[0], 'G%sy' % sd: gs[1], 'G%sz' % sd: gs[2],
                    'H%sx' % sd: sx * (HR_GX + 0.08), 'H%sy' % sd: h[0], 'H%sz' % sd: h[1]})
    p = palms(p, GRIP_WANT['ober']['L'], GRIP_WANT['ober']['R'])
    return dict(p, **pts)


_HR, _HR_KEYS = _updown(hr_pose, 31, 10, 45)
mv('ex-leverage-high-row', _HR,
   ('Hohes Rudern an der Hebelmaschine (je Arm eine 20-kg-Scheibe): Sitz 45 cm, Oberschenkel unter den Knierollen, '
    'Füße flach; Rumpf senkrecht; Obergriff, Griffe 60 cm auseinander, Arme gestreckt 45° nach vorn oben (147 cm).',
    {'O': 'Ziehen: Griffe im Bogen nach unten hinten bis neben die Brust auf Schulterhöhe (107 cm), Ellbogen hinter '
          'den Rumpf.',
     'O2': 'Unten: Schulterblätter zusammen.',
     'D50': 'Zurück, bis die Arme gestreckt sind.'},
    'Rumpf senkrecht, Beine.',
    'Zurücklehnen; Ruck.'),
   seq_of(_HR_KEYS),
   {'cam': [-3.2, -0.40, 1.30], 'target': [0.0, -0.35, 1.05], 'lens': 32},
   props=G.hebel_hochrudern(0.0, HR_SEAT, (-0.13, 0.62), tuple(round(v, 3) for v in hr_axis())),
   soll={'A': {'ellbogenR': (2, 3), 'griffR': (None, 41, 147)},
         'O': {'griffR': (None, None, 107)}})


# ---------- #2687 London Bridges ----------
# Multipresse, Stange bei 100 cm verriegelt (y 0); Kletterseil von einem Träger in 4 m Höhe, 40 cm vor der Stange.
# Stand auf der Stange (Fußballen, ablauf_calf_raise.stand_calf), Körper gestreckt; er kippt um die Fußballen nach
# hinten (lib.tilt) bis 15° über der Waagrechten. Die Hände greifen Hand über Hand am Seil: oben liegt das Seil gerade
# vom Träger zur oberen Hand, die Arme zeigen zum Träger; im Stand hängt das Seil senkrecht, Hände auf Brusthöhe.
LB_Z = 1.00
LB_ROPE = (0.0, -0.40, 4.00)
LB_END = 70.0                    # Schultergelenke 140 cm


def lb_stand():
    return CR['stand_calf'](-20.0, (0.0, LB_Z + 0.015), x=0.10)


def lb_ball(p):
    from lib import fk
    f = fk(p, ROOT0)
    return [(f['footL'][1][i] + f['footR'][1][i]) / 2 for i in range(3)]


LB_BALL = lb_ball(lb_stand())


def lb_pose(phi, up='R'):
    from lib import fk, tilt
    p = tilt(lb_stand(), gx=-phi)
    b = lb_ball(p)
    p = dict(p, dx=p['dx'] + LB_BALL[0] - b[0], dy=p['dy'] + LB_BALL[1] - b[1], dz=p['dz'] + LB_BALL[2] - b[2])
    S = _sh_mid(p)
    d0 = [0.0, LB_ROPE[1] - S[1], (S[2] - 0.15) - S[2]]
    u = [LB_ROPE[i] - S[i] for i in range(3)]
    n0, n1 = math.sqrt(sum(c * c for c in d0)), math.sqrt(sum(c * c for c in u))
    s = min(1.0, phi / 20.0)
    d = [(1 - s) * d0[i] / n0 + s * u[i] / n1 for i in range(3)]
    n = math.sqrt(sum(c * c for c in d))
    d = [c / n for c in d]
    for sd, sx in (('L', 1), ('R', -1)):
        L = CA['_arm_len'](sd) - 1e-4
        r = L - (0.04 if sd == up else 0.14)            # Ellbogen leicht gebeugt, sonst liegt das Seil längs der Hand
        if phi < 20:                                   # im Stand: Hände am senkrechten Seil
            r = min(r, abs(d0[1]) / max(1e-6, abs(d[1])) - (0.0 if sd == up else -0.0))
        t = [sx * 0.03, S[1] + r * d[1], S[2] + r * d[2] + (0.0 if sd == up else -0.10 * (1 - s))]
        p = CA['arm_exact'](p, sd, t, [sx * 0.4, 0.3, -1.0])
    f = fk(p, ROOT0)                                             # Daumen zum Träger
    for sd, sx in (('L', 1), ('R', -1)):
        h = [f['hand' + sd][1][i] - f['hand' + sd][0][i] for i in range(3)]
        p = palm(p, sd, [sx * (h[1] * d[2] - h[2] * d[1]), sx * (h[2] * d[0] - h[0] * d[2]),
                         sx * (h[0] * d[1] - h[1] * d[0])])
    from ablauf_carry import _grip
    g = _grip(p, 'L' if up == 'R' else 'R')                 # beide Hände am gespannten Seil, darunter hängt es
    return dict(p, BBx=0.0, BBy=0.0, BBz=LB_Z, RPx=0.0, RPy=g[1], RPz=g[2] - 0.05)


def lb_poses():
    c = lambda t: 0.5 - 0.5 * math.cos(math.pi * t)
    keys = []
    for i, f in enumerate(range(0, 145, 9)):
        ph = LB_END * c(f / 72) if f <= 72 else LB_END * c(1 - (f - 72) / 72)
        nm = 'A' if f == 0 else ('O' if f == 72 else ('E' if f == 144 else 'F%d' % f))
        keys.append((f, nm, lb_pose(round(ph, 3), 'R' if i % 2 == 0 else 'L')))
    return timed(keys, 144)


def lb_props():
    rope = {'t': 'line', 'from': list(LB_ROPE), 'to': 'p:RP', 'r': 0.016, 'color': '#C9B48A'}
    hang = {'t': 'line', 'from': 'p:RP', 'to': {'at': 'p:RP', 'off': [0.0, 0.0, -0.95]}, 'r': 0.016, 'color': '#C9B48A'}
    beam = G.quader(-0.60, 0.60, LB_ROPE[1] - 0.06, LB_ROPE[1] + 0.06, LB_ROPE[2], LB_ROPE[2] + 0.12, G.SCHWARZ)
    rel = lambda x: {'at': 'p:BB', 'off': [x, 0.0, 0.0]}
    return (G.multipresse(0.0, 'BB', scheiben=0) + [beam, rope, hang]
            + [{'t': 'line', 'from': rel(s * 0.785), 'to': rel(s * 0.815), 'r': 0.165, 'color': '#24272F'}
               for s in (-1, 1)])


_LB, _LB_KEYS = lb_poses()
mv('ex-london-bridges', _LB,
   ('Multipresse, Stange bei 100 cm verriegelt; Kletterseil von einem Träger in 4 m Höhe, 40 cm vor der Stange. Stand '
    'mit den Fußballen auf der Stange, Körper senkrecht, Hände am Seil auf Brusthöhe.',
    {'O': 'Herunterlassen: Hand über Hand je 10 cm tiefer greifen; der gestreckte Körper kippt um die Füße nach hinten, '
          'bis er 22° über der Waagrechten ist (Schultergelenke 140 cm, 140 cm hinter der Stange).',
     'E': 'Hand über Hand wieder hinauf, der Körper richtet sich auf.'},
    'Körper gestreckt, Füße auf der Stange.',
    'Hüfte knickt ab; Rutschen.'),
   seq_of(_LB_KEYS),
   {'cam': [-5.0, -0.70, 1.80], 'target': [0.0, -0.70, 1.80], 'lens': 30},
   props=lb_props(),
   soll={'A': {'rumpf': (0, 4)}, 'O': {'schulterR': (None, -140, 140)}})


# ---------- #2688 Klimmzug im Kreuzgriff ----------
# Handmitten 55 cm, rechts Obergriff (Ellbogen nach außen unten), links Untergriff (Ellbogen nach vorn unten).
_MG_pu, MG_Z0 = pu_moves(grips_bar(0.55), {'L': [0.3, -1.0, -0.3], 'R': [-1.0, 0.1, -0.4]}, grip=None)


def mg_pose(e):
    return palms(_MG_pu(e), GRIP_WANT['unter']['L'], GRIP_WANT['ober']['R'])


_MG, _MG_KEYS = _updown(mg_pose, 31, 10, 45)
mv('ex-mixed-grip-chin', _MG,
   ('Toter Hang an der Klimmzugstange (225 cm), Handmitten 55 cm, rechts Obergriff, links Untergriff; Schultergelenke '
    '163 cm.',
    {'O': 'Zug: rechter Ellbogen nach unten außen, linker nach vorn unten nah am Körper; Schultergelenke 214 cm, Kinn '
          'über der Stange; der Rumpf bleibt gerade zur Stange.',
     'O2': 'Oben kurz.',
     'D50': 'Absenken bis zur Streckung.'},
    'Rumpf gerade zur Stange, Beine.',
    'Rumpf dreht ein; Schwung.'),
   seq_of(_MG_KEYS),
   {'cam': [-0.6, -4.0, 1.75], 'target': [0.0, 0.0, 1.70], 'lens': 32},
   props=G.klimmzugstange(0.0),
   soll={'A': {'ellbogenR': (2, 3), 'schulterR': (None, None, 163)}, 'O': {'schulterR': (None, None, 214)}})


# ---------- #2689 Latziehen brustgestützt auf der Schrägbank ----------
# Schrägbank 45° umgedreht vor der Latzugstation (ablauf_horizontal_pull.ics_body/ics_props: Brust auf der Lehne, Kinn
# über der Oberkante, Füße am Boden); die Station steht vor der Person (geraete.latzug ohne Sitz, gespiegelt: Säule
# vorn, Rolle über der Stange). Obergriff 35 cm, Arme gestreckt 45° nach vorn oben in Verlängerung des Rumpfes; Zug
# bis vor die Brust an der Lehnenkante.
MP_GX = 0.175
MP_BODY = HP['ics_body'](45)
MP_S = _sh_mid(MP_BODY)


def mp_top():
    S = joint(MP_BODY, 'upperarmL')
    L = CA['_arm_len']('L') - 1e-4
    r = math.sqrt(L * L - (MP_GX - S[0]) ** 2)
    return [0.0, S[1] - r * math.sqrt(0.5), S[2] + r * math.sqrt(0.5)]


MP_TOP = mp_top()
MP_END = [0.0, MP_S[1] - 0.14, 1.12]
MP_ROLLE_Y = round(MP_TOP[1] - 0.10, 4)


def mp_pose(e):
    e = round(e, 4)
    bar = [MP_TOP[i] + (MP_END[i] - MP_TOP[i]) * e for i in range(3)]
    return lz_set(MP_BODY, bar, MP_GX, lambda sx: [sx * 0.5, 0.6, -1.0])


def mp_props(a):
    rolle = [0.0, MP_ROLLE_Y, 2.25]
    l0 = round(math.dist(rolle, [a['LBx'], a['LBy'], a['LBz']]), 4)
    station = G.latzug(-MP_ROLLE_Y, pt='LB', l0=l0, saeule=0.30, ohne_sitz=True)
    return HP['ics_props'](45)[:-1] + [HP['_spiegel'](o) for o in station]


_MP, _MP_KEYS = _updown(mp_pose, 31, 7, 48)
mv('ex-modified-pulldown', _MP,
   ('Schrägbank 45° vor der Latzugstation, Lehne zum Zug: Brust auf der Lehne, Kinn über der Oberkante, Füße am Boden; '
    'Obergriff an der Latzugstange, Handmitten 35 cm, Arme gestreckt 45° nach vorn oben (Stange 151 cm).',
    {'O': 'Ziehen: Ellbogen nach unten an den Rumpf; Stange vor die Brust an der Lehnenkante (112 cm).',
     'O2': 'Unten kurz.',
     'D48': 'Zurück, bis die Arme gestreckt sind.'},
    'Brust auf der Lehne.',
    'Oberkörper hebt von der Lehne ab.'),
   seq_of(_MP_KEYS),
   {'cam': [-3.4, -0.40, 1.30], 'target': [0.0, -0.45, 1.10], 'lens': 32},
   props=mp_props(_MP['A']),
   soll={'A': {'ellbogenR': (2, 3), 'rumpf': (46, 3), 'griffR': (None, None, 151)},
         'O': {'griffR': (None, None, 112)}})


# ---------- #2690 Muscle-up an der Stange ----------
# Hände fest auf der Stange (Obergriff 50 cm, falscher Griff); der Körper wechselt: toter Hang (Beine 15° vorn) →
# Zug bis die untere Brust hinter der Stange ist → Übergang (Oberkörper kippt über die Stange) → Stütz (Schultern vor,
# Hüfte hinter der Stange) → zurück. Wie mu_pose, Griffpunkte auf BAR.
BMU_GRIPS = grips_bar(0.50)


def bmu_pose(sh, lean, hip, knee, pole, want, head=0.0):
    from ablauf_lib import body
    p = bl_legs(body((0.0, 0.0, 1.0), lean, head=head), hip, knee)
    m = _sh_mid(p)
    p = dict(p, dx=p['dx'] + sh[0] - m[0], dy=p['dy'] + sh[1] - m[1], dz=p['dz'] + sh[2] - m[2])
    for sd, sx in (('L', 1), ('R', -1)):
        p = CA['arm_exact'](p, sd, list(BMU_GRIPS[sd]), [sx * pole[0], pole[1], pole[2]])
    return palms(p, want)


BMU_HANG_Z = dead_hang_z(BMU_GRIPS, legs=lambda p: bl_legs(p, 15.0, 0.0))
BMU_KEYS = {
    'A': lambda: bmu_pose((0.0, 0.0, BMU_HANG_Z), 0.0, 15.0, 0.0, (1.0, 0.3, 0.0), (0.0, -1.0, 0.0)),
    'P': lambda: bmu_pose((0.0, 0.15, 2.40), -10.0, 20.0, 5.0, (0.3, 1.0, -0.8), (0.0, -1.0, 0.0)),
    'T': lambda: bmu_pose((0.0, -0.05, 2.45), 45.0, 30.0, 10.0, (0.3, 1.0, 0.6), (0.0, -0.3, -1.0), head=10.0),
    'F': lambda: bmu_pose((0.0, -0.10, 2.80), 23.0, 5.0, 0.0, (0.3, 1.0, 0.0), (0.0, 0.0, -1.0)),
}


def bmu_poses():
    seq = [(0, 'A', 'A'), (17, 'P', 'P'), (26, 'T', 'T'), (43, 'F', 'F'), (53, 'F2', 'F'), (68, 'T2', 'T'),
           (80, 'P2', 'P'), (96, 'A2', 'A')]
    cache = {}
    keys = []
    for f, nm, k in seq:
        if k not in cache:
            cache[k] = BMU_KEYS[k]()
        keys.append((f, nm, cache[k]))
    return timed(keys, 96)


_BMU, _BMU_KEYS = bmu_poses()
mv('ex-muscleup', _BMU,
   ('Toter Hang an der Klimmzugstange (223 cm), Obergriff schulterbreit im falschen Griff (Handgelenke etwas über der '
    'Stange), Beine 15° vorn; Schultergelenke 163 cm.',
    {'P': 'Explosiver Zug: Ellbogen beugen, Hüfte 20° gebeugt; die untere Brust erreicht die Stange '
          '(Schultergelenke 240 cm, 15 cm hinter der Stange).',
     'T': 'Übergang: Oberkörper kippt über die Stange, Ellbogen nach hinten oben, Hände drehen über die Stange '
          '(Schultergelenke 245 cm, vor der Stange).',
     'F': 'Drücken in den Stütz: Ellbogen strecken, Hüfte an der Stange (Schultergelenke 280 cm).',
     'F2': 'Oben kurz.',
     'T2': 'Zurück: Ellbogen beugen, Oberkörper hinter die Stange …',
     'A2': '… in den Hang.'},
    'Stange.',
    'Schwung aus den Beinen; ein Arm nach dem anderen.'),
   seq_of(_BMU_KEYS),
   {'cam': [-2.9, -2.6, 2.00], 'target': [0.0, -0.05, 1.95], 'lens': 32},
   props=G.klimmzugstange(0.0),
   soll={'A': {'ellbogenR': (2, 3), 'schulterR': (None, None, 163)},
         'P': {'schulterR': (None, -15, 240)},
         'T': {'schulterR': (None, None, 245)},
         'F': {'schulterR': (None, None, 280)}})


# ---------- #2691 Latziehen mit breitem Parallelgriff ----------
# Parallelgriff (geraete.parallelgriff, Griffe 55 cm), Neutralgriff; Oberkörper 15° zurück; Ellbogen nah am Körper nach
# unten, Griffe neben die Brust. Öse LB 8 cm über den Griffen.
_NGL_base, NGL_TOP, NGL_S = lz_moves(-15.0, 0.275, (0.10, 1.10), lambda sx: [sx * 0.4, 0.4, -1.0], 'neutral')


def _NGL_at(e):
    p = _NGL_base(e)
    return dict(p, LBz=p['LBz'] + 0.08)


_NGL, _NGL_KEYS = _updown(_NGL_at, 31, 7, 48)
mv('ex-neutral-grip-lat-pulldown', _NGL,
   ('Latzugstation, Sitz 48 cm, Oberschenkel unter den Rollen; Oberkörper 15° zurück; Hände an den Griffen des '
    'breiten Parallelgriffs (55 cm, Handflächen zueinander), Arme gestreckt (Griffe 165 cm).',
    {'O': 'Ziehen: Ellbogen nach unten, nah am Körper; Griffe neben die Brust (110 cm).',
     'O2': 'Unten kurz.',
     'D48': 'Zurück, bis die Arme gestreckt sind.'},
    'Oberkörper bleibt bei 15°.',
    'Ellbogen weit nach außen.'),
   seq_of(_NGL_KEYS),
   {'cam': [-2.6, -2.0, 1.40], 'target': [0.0, -0.10, 1.25], 'lens': 32},
   props=lz_props(_NGL['A'], aufsatz=G.parallelgriff('LB'), saeule=0.60),
   soll={'A': {'ellbogenR': (2, 3), 'rumpf': (-15, 3), 'griffR': (None, None, 165)},
         'O': {'griffR': (None, None, 110)}})


# ---------- #2692 Einarmiger Klimmzug mit Handtuch ----------
# Rechte Hand Untergriff an der Stange (OAC_RX), Handtuch über der Stange bei OAC_TX, linke Hand 40 cm darunter (fest);
# Oberkörper 30° zurück, Knie 60°. Die rechte Schulter steigt unter der rechten Hand.
OAC_RX, OAC_TX = -0.08, 0.45
OAC_TOWEL = (OAC_TX, 0.0, BAR - 0.40)


def oac_pose(z, y=0.0):
    from ablauf_lib import body
    p = bl_legs(body((0.0, 0.0, 1.0), -30.0), 0.0, 60.0)
    S = joint(p, 'upperarmR')
    p = dict(p, dx=p['dx'] + OAC_RX - S[0], dy=p['dy'] + y - S[1], dz=p['dz'] + z - S[2])
    p = CA['arm_exact'](p, 'R', [OAC_RX, 0.0, BAR], [-0.3, -1.0, -0.6])
    p = CA['arm_exact'](p, 'L', list(OAC_TOWEL), [1.0, -0.6, -0.4])
    return palms(p, GRIP_WANT['neutral']['L'], GRIP_WANT['unter']['R'])


OAC_Z0 = 1.6250


def _OAC_at(e):
    return oac_pose(round(OAC_Z0 + (2.14 - OAC_Z0) * e, 4))


def oac_towel_props():
    """Handtuch über der Stange, beide Bahnen zusammengerafft: Strang von 5 cm Dicke, unten 10 cm unter der linken Hand."""
    c = '#D8D2C4'
    return [{'t': 'line', 'from': [OAC_TX, 0.0, BAR + 0.03], 'to': [OAC_TX, 0.0, BAR - 0.50], 'r': 0.025, 'color': c}]


_OAC, _OAC_KEYS = _updown(_OAC_at, 43, 10, 53)
mv('ex-one-arm-chin-up', _OAC,
   ('Klimmzugstange, Handtuch über die Stange gelegt; rechte Hand im Untergriff an der Stange, linke Hand am Handtuch '
    '40 cm unter der Stange; rechter Arm gestreckt, Oberkörper 30° zurück, Brust raus, Knie 60° gebeugt.',
    {'O': 'Zug: rechter Ellbogen beugt und zieht nach unten an die Rippen, linke Hand hilft nur wenig; Kinn über die '
          'Stange (Schultergelenke 214 cm).',
     'O2': 'Oben kurz.',
     'D53': 'Langsam absenken, bis der rechte Arm gestreckt ist.'},
    'Linke Hand am Handtuch, Knie gebeugt.',
    'Schwung; mit der linken Hand die Arbeit machen.'),
   seq_of(_OAC_KEYS),
   {'cam': [-2.9, -2.6, 1.70], 'target': [0.0, 0.0, 1.80], 'lens': 32},
   props=G.klimmzugstange(0.0) + oac_towel_props(),
   soll={'A': {'ellbogenR': (3, 3), 'rumpf': (-29, 3), 'schulterR': (None, 0, 163)},
         'O': {'schulterR': (None, 0, 214)}})


# ---------- #2693 Einarmiges Latziehen ----------
# Sitz mit Knierollen, Oberkörper aufrecht; rechte Hand am Einhandgriff senkrecht über der rechten Schulter, Arm
# gestreckt; Zug senkrecht bis neben die Schulter (112 cm), Hand dreht 45° nach innen; zurück bis 3 cm unter die
# Streckung. Linke Hand auf dem linken Oberschenkel.
OAL_BODY = lz_body(0.0)
OAL_S = joint(OAL_BODY, 'upperarmR')
OAL_TOP = OAL_S[2] + CA['_arm_len']('R') - 1e-4


def oal_pose(z, e):
    e = round(e, 4)
    p = OAL_BODY
    x = OAL_S[0] - 0.04 * e
    p = CA['arm_exact'](p, 'R', [x, OAL_S[1], round(z, 4)], [-1.0, -0.3, -0.6])
    p = CA['arm_exact'](p, 'L', [joint(p, 'thighL')[0] + 0.07, joint(p, 'thighL')[1] + 0.02, 0.50], [0.3, 1.0, 0.0])
    w = [0.7 * e, -1.0 + 0.3 * e, 0.0]
    p = palm(p, 'R', w)
    p = palm(p, 'L', (0.0, 0.0, -1.0))
    g = CX['griff_punkt'](p, 'R')
    return dict(p, LBx=g[0] / 100, LBy=-g[1] / 100, LBz=g[2] / 100)


OAL_Z0 = round(OAL_TOP - 0.03, 4)


def _OAL_at(e):
    return oal_pose(OAL_Z0 + (1.12 - OAL_Z0) * e, e)


_OAL, _OAL_KEYS = _updown(_OAL_at, 29, 7, 46)
mv('ex-one-arm-lat-pulldown', _OAL,
   ('Latzugstation, Sitz 48 cm, Oberschenkel unter den Rollen, Oberkörper aufrecht; rechte Hand am Einhandgriff '
    'senkrecht über der rechten Schulter, Arm fast gestreckt (Griff 166 cm); linke Hand auf dem Oberschenkel.',
    {'O': 'Ziehen: rechter Ellbogen nach unten an die Flanke, Griff neben die Schulter (112 cm); die Hand dreht '
          '45° nach innen.',
     'O2': 'Unten kurz.',
     'D46': 'Zurück, bis der Arm fast gestreckt ist.'},
    'Oberkörper aufrecht, keine Drehung.',
    'Zur Seite kippen.'),
   seq_of(_OAL_KEYS),
   {'cam': [-2.6, -2.0, 1.40], 'target': [0.0, -0.05, 1.20], 'lens': 32},
   props=lz_props(_OAL['A'], aufsatz=[CX['d_griff']('R')], saeule=0.45),
   soll={'A': {'rumpf': (0, 3), 'griffR': (None, None, 166)},
         'O': {'griffR': (None, None, 112)}})


# ---------- #2694 Latziehen an der Hebelmaschine ----------
# Sitz 45 cm wie hr_*; Obergriff 70 cm, oben gestreckt 20 cm vor den Schultergelenken (vor dem Kopf), unten auf
# Schulterhöhe 5 cm vor den Schultern seitlich der Brust. Achse vorn (Kreis durch beide Enden, Hebel 90 cm), Gerät
# geraete.hebel_hochrudern.
PLL_GX = 0.35


def pll_ends():
    S = joint(HR_BODY, 'upperarmR')
    L = CA['_arm_len']('R') - 1e-4
    dy = 0.20
    a = [-PLL_GX, S[1] - dy, S[2] + math.sqrt(L * L - (PLL_GX - abs(S[0])) ** 2 - dy * dy)]
    b = [-PLL_GX, S[1] - 0.05, S[2] + 0.02]
    return a, b


def pll_axis():
    a, b = pll_ends()
    my, mz = (a[1] + b[1]) / 2, (a[2] + b[2]) / 2
    dy, dz = b[1] - a[1], b[2] - a[2]
    c = math.hypot(dy, dz)
    h = math.sqrt(HR_R ** 2 - (c / 2) ** 2)
    ny, nz = -dz / c, dy / c
    if ny > 0:
        ny, nz = -ny, -nz
    return (my + h * ny, mz + h * nz)


def pll_pose(e):
    e = round(e, 4)
    p = HR_BODY
    a, b = pll_ends()
    ay, az = pll_axis()
    a0, a1 = math.atan2(a[2] - az, a[1] - ay), math.atan2(b[2] - az, b[1] - ay)
    t = a0 + (a1 - a0) * e
    g = [PLL_GX, ay + HR_R * math.cos(t), az + HR_R * math.sin(t)]
    if e:
        p = HP['retract'](p, 8.0 * e)
    pts = {}
    for sd, sx in (('L', 1), ('R', -1)):
        gs = [sx * PLL_GX, g[1], g[2]]
        p = CA['arm_exact'](p, sd, gs, [sx * 1.0, 0.4, -0.6])
        h = [ay + 0.25 * (ay - g[1]) / HR_R, az + 0.25 * (az - g[2]) / HR_R]
        pts.update({'G%sx' % sd: gs[0], 'G%sy' % sd: gs[1], 'G%sz' % sd: gs[2],
                    'H%sx' % sd: sx * (PLL_GX + 0.08), 'H%sy' % sd: h[0], 'H%sz' % sd: h[1]})
    p = palms(p, GRIP_WANT['ober']['L'], GRIP_WANT['ober']['R'])
    return dict(p, **pts)


_PLL, _PLL_KEYS = _updown(pll_pose, 31, 7, 48)
mv('ex-plate-loaded-lat-pulldown', _PLL,
   ('Latzug an der Hebelmaschine (getrennte Arme, je Arm eine 20-kg-Scheibe): Sitz 45 cm, Oberschenkel unter den '
    'Knierollen; Obergriff, Griffe 70 cm auseinander, 159 cm hoch und 19 cm vor dem Kopf, Arme gestreckt.',
    {'O': 'Ziehen: Ellbogen nach unten hinten; Griffe im Bogen um die vordere Achse nach unten und leicht zurück bis '
          'seitlich der Brust auf Schulterhöhe (107 cm).',
     'O2': 'Unten kurz.',
     'D48': 'Zurück, bis die Arme gestreckt sind.'},
    'Rumpf aufrecht.',
    'Zurücklehnen.'),
   seq_of(_PLL_KEYS),
   {'cam': [-3.0, 0.9, 2.3], 'target': [0.0, -0.20, 1.10], 'lens': 32},
   props=G.hebel_hochrudern(0.0, HR_SEAT, (-0.13, 0.62), tuple(round(v, 3) for v in pll_axis()), breit=PLL_GX),
   soll={'A': {'ellbogenR': (2, 3), 'griffR': (None, 19, 159)},
         'O': {'griffR': (None, None, 107)}})


# ---------- #2695 Klimmzug isometrisch halten ----------
# Obergriff 55 cm; hoch in 1,2 s, oben halten bis 4,5 s (Kinn über der Stange), absenken bis 6,0 s.
_PIH_at, PIH_Z0 = pu_moves(grips_bar(0.55), {'L': [1.0, 0.1, -0.4], 'R': [-1.0, 0.1, -0.4]})
_PIH, _PIH_KEYS = _updown(_PIH_at, 29, 79, 36)
mv('ex-pull-up-isometric-hold', _PIH,
   ('Toter Hang an der Klimmzugstange (223 cm), Obergriff, Handmitten 55 cm; Schultergelenke 163 cm.',
    {'O': 'Hoch: Schultergelenke 163 → 214 cm, Kinn über der Stange.',
     'O2': 'Halten: Ellbogen 142° gebeugt, Körper ruhig.',
     'D115': 'Absenken in den Hang.'},
    'Körper ruhig, Beine gestreckt.',
    'Schwingen; Kinn auf die Stange legen.'),
   seq_of(_PIH_KEYS),
   {'cam': [-2.9, -2.6, 1.80], 'target': [0.0, -0.05, 1.85], 'lens': 32},
   props=G.klimmzugstange(0.0),
   soll={'A': {'ellbogenR': (2, 3), 'schulterR': (None, None, 163)},
         'O': {'schulterR': (None, None, 214)}, 'O2': {'ellbogenR': (142, 3)}})


# ---------- #2696 Klimmzug im Neutralgriff ----------
# Neutralgriffe (längs, Ø 32 mm, 14 cm) 55 cm auseinander, 205 cm hoch an Streben von der Stange; Knie 90°, Unterschenkel
# waagrecht nach hinten, Füße gekreuzt (rechter über dem linken).
PNG_Z = 2.05
PNG_GRIPS = {'L': (0.275, 0.0, PNG_Z), 'R': (-0.275, 0.0, PNG_Z)}


def png_legs(p):
    for sd, sx in (('L', 1), ('R', -1)):
        p['thigh' + sd] = dir_to('thigh' + sd, [sx * 0.02, 0.0, -1.0])
        p['shin' + sd] = dir_to('shin' + sd, [-sx * 0.16, 1.0, 0.0 if sd == 'L' else 0.12])
        p['foot' + sd] = dir_to('foot' + sd, [-sx * 0.1, 1.0, -0.4])
    return p


def png_props():
    out = G.klimmzugstange(0.0)
    for sx in (-1, 1):
        x = sx * 0.275
        out.append(G.rohr([x, -0.07, PNG_Z], [x, 0.07, PNG_Z], 0.016, '#2A2E37'))
        for yy in (-0.07, 0.07):
            out.append(G.rohr([x, yy, PNG_Z], [x, yy * 0.3, BAR], 0.012, G.METALL, 0.8))
    return out


_PNG_at, PNG_Z0 = pu_moves(PNG_GRIPS, {'L': [0.4, -1.0, -0.4], 'R': [-0.4, -1.0, -0.4]}, legs=png_legs,
                           grip='neutral', top=1.94, back=0.10)
_PNG, _PNG_KEYS = _updown(_PNG_at, 31, 10, 46)
mv('ex-pull-ups-neutral-grip', _PNG,
   ('Hang an den Neutralgriffen (55 cm auseinander, 205 cm hoch, 20 cm unter der Stange), Handflächen zueinander, '
    'Arme gestreckt; Schultergelenke 145 cm; Knie 90° gebeugt, Füße hinten gekreuzt.',
    {'O': 'Zug: Ellbogen eng neben dem Körper nach unten; Schultergelenke 145 → 194 cm, Kinn über den Griffen.',
     'O2': 'Oben kurz.',
     'D50': 'Absenken, bis die Arme gestreckt sind.'},
    'Beine gekreuzt, Körper ruhig.',
    'Schwingen.'),
   seq_of(_PNG_KEYS),
   {'cam': [-2.9, -2.6, 1.70], 'target': [0.0, -0.05, 1.65], 'lens': 32},
   props=png_props(),
   soll={'A': {'ellbogenR': (2, 3), 'schulterR': (None, None, 145), 'knieL': (90, 3)},
         'O': {'schulterR': (None, None, 194)}})


# ---------- #2697 Klimmzüge an der Maschine (Obergriff außen) ----------
# Wie #2654: Knie auf dem Polster, Obergriff an den Weitgriffen außen (75 cm).
mv('ex-pull-ups-on-machine', _KZO,
   ('Unterstützte Klimmzugmaschine: kniend auf dem Polster (Knie 90°, Unterschenkel nach hinten, Polster 72 cm), Rumpf '
    'senkrecht; Obergriff an den Weitgriffen außen (230 cm, 75 cm), Arme gestreckt; Schultergelenke 173 cm.',
    {'O': 'Zug: Ellbogen nach unten außen; Körper und Polster steigen 46 cm (Polster 72 → 118 cm), Kinn 3 cm über den '
          'Griffen.',
     'O2': 'Oben kurz.',
     'D57': 'Absenken, bis die Arme gestreckt sind.'},
    'Knie auf dem Polster.',
    'Abdrücken mit den Beinen.'),
   seq_of(_KZO_KEYS),
   {'cam': [-3.0, -2.6, 1.60], 'target': [0.0, 0.05, 1.50], 'lens': 30},
   props=kzm_props(KZO_PAD0, _KZO['A']['PDy']),
   soll={'A': {'ellbogenR': (3, 3), 'knieR': (90, 3), 'schulterR': (None, None, 173)},
         'O': {'schulterR': (None, None, 219)}})


# ---------- #2698 Überzug-Maschine ----------
# Sitz 45 cm, Rücken an der Lehne, Rumpf senkrecht; Ellbogen an den Polstern des Hebels, der um die Schulterachse
# (seitlich, auf Höhe der Schultergelenke) schwenkt. Oberarm-Beugung phi 160° (über dem Kopf) → 20° (vor dem Bauch);
# Unterarm fest zum Oberarm (Ellbogen PM_ELB gebeugt, Hand nach innen vorn), Hände locker an der Querstange.
PM_BODY = CX['seated_upright'](0.45, 0.15)
PM_ELB = 40.0
PM_HX = 0.13
PM_LEHNE = 0.14


def pm_pose(phi):
    from lib import fk
    p = PM_BODY
    pts = {}
    for sd, sx in (('L', 1), ('R', -1)):
        S = joint(p, 'upperarm' + sd)
        E0 = joint(p, 'forearm' + sd)
        lu = math.dist(S, E0)
        a = math.radians(phi)
        u = [0.0, -math.sin(a), -math.cos(a)]                 # Oberarm (phi 0 = hängt, 90 = nach vorn)
        n = [0.0, -math.cos(a), math.sin(a)]                  # senkrecht dazu, Richtung Vorderseite/oben
        E = [S[0] + sx * 0.05, S[1] + lu * u[1], S[2] + lu * u[2]]
        b = math.radians(180.0 - PM_ELB)
        lf = 0.28
        H = [sx * PM_HX, E[1] + lf * (math.cos(b) * u[1] + math.sin(b) * n[1]),
             E[2] + lf * (math.cos(b) * u[2] + math.sin(b) * n[2])]
        p = CA['arm_exact'](p, sd, H, [sx * 1.0, 3 * (E[1] - S[1]), 3 * (E[2] - S[2])])
        e = joint(p, 'forearm' + sd)
        pts.update({'P%sx' % sd: e[0] + sx * 0.06, 'P%sy' % sd: e[1] - 0.05 * u[1] - 0.05 * n[1],
                    'P%sz' % sd: e[2] - 0.05 * n[2]})
    f = fk(p, ROOT0)                                             # Obergriff an der Querstange, schwenkt mit
    for sd in 'LR':
        p = palm(p, sd, [0.0, f['hand' + sd][0][2] - f['hand' + sd][1][2], f['hand' + sd][1][1] - f['hand' + sd][0][1]])
    hub = 0.18 * math.radians(160.0 - phi)
    return dict(p, STKx=0.0, STKy=PM_LEHNE + 0.55 - 0.13, STKz=0.60 + hub, **pts)


def _PM_at(e):
    return pm_pose(round(160.0 - 140.0 * e, 3))


PM_AXIS = tuple(round(v, 3) for v in joint(PM_BODY, 'upperarmR')[1:])
_PM, _PM_KEYS = _updown(_PM_at, 38, 10, 43)
mv('ex-pullover-machine', _PM,
   ('Überzug-Maschine: Sitz 45 cm, Rücken an der Lehne, Gurt über der Hüfte; Ellbogen hinten an den Polstern des Hebels '
    'über dem Kopf (Schulter 160° gebeugt), Hände locker an der Querstange hinter dem Kopf.',
    {'O': 'Drücken: die Oberarme schwenken um die Schulterachse nach vorn unten bis vor den Bauch (Schulter 160 → 20°); '
          'Querstange vor dem unteren Brustbein (104 cm).',
     'O2': 'Vorn kurz.',
     'D57': 'Zurück, bis die Ellbogen wieder über dem Kopf sind.'},
    'Rücken an der Lehne, Hände locker.',
    'Mit den Händen ziehen.'),
   seq_of(_PM_KEYS),
   {'cam': [-2.0, -2.6, 2.10], 'target': [0.0, 0.0, 1.00], 'lens': 32},
   props=G.ueberzug_maschine(0.45, PM_AXIS, PM_LEHNE),
   soll={'O': {'griffR': (None, None, 104)}})


# ---------- #2699 Überzug mit Kurzhantel (Pullover) ----------
# Wie #2666 (CBP_BASE, Ellbogen fest 15°), Umkehrpunkt 45 cm, 58 cm hinter den Schultern.
PVO_PSI1 = po_psi_at(CBP_BASE, 0.43, XBP_EL, CBP_GX)


def pvo_pose(e):
    p, g = po_arms(CBP_BASE, XBP_PSI0 + (PVO_PSI1 - XBP_PSI0) * round(e, 4), XBP_EL + 3.0 * (1.0 - e), CBP_GX)
    return db_haende(p)


_PVO, _PVO_KEYS = _updown(pvo_pose, 43, 10, 43)
mv('ex-pullover', _PVO,
   ('Quer über der Flachbank (44 cm), obere Rückenpartie auf dem Polster (Schultergelenke 56 cm), Kopf frei, Hüfte '
    '35 cm, Füße flach; eine Kurzhantel senkrecht, beide Handflächen unter der oberen Scheibe; Arme bis auf 15° '
    'gestreckt, Hantel 103 cm über der Brust.',
    {'O': 'Senken: Hantel im Bogen über das Gesicht hinter den Kopf bis 45 cm, 58 cm hinter den Schultern; Oberarme '
          'neben den Ohren.',
     'O2': 'Unten kurz.',
     'D62': 'Zurück im selben Bogen über die Brust.'},
    'Ellbogenwinkel, Becken, Füße.',
    'Ellbogen beugen und strecken.'),
   seq_of(_PVO_KEYS),
   {'cam': [-3.0, -0.20, 0.75], 'target': [0.0, -0.20, 0.60], 'lens': 32},
   props=HG['ht_bench']() + db_props(),
   soll={'A': {'ellbogenR': (15, 3), 'griffR': (None, None, 103), 'schulterR': (None, None, 56)},
         'O': {'ellbogenR': (15, 3), 'griffR': (None, -58, 45)}})


# ---------- #2700 Klimmzug am Fingerboard ----------
# Fingerboard wie #2668 (Kante 223 cm, Hände 45 cm); Hang mit Knie 90° (FB_Z0), Zug senkrecht bis Schultergelenke
# 206 cm, 20 cm hinter der Wand.
_FBP_at, FBP_Z0 = pu_moves(FB_GRIPS, {'L': [1.0, 0.3, -0.4], 'R': [-1.0, 0.3, -0.4]}, legs=fb_legs(90), top=2.06,
                           back=FB_WALL + 0.20, back0=FB_SHY)
_FBP, _FBP_KEYS = _updown(_FBP_at, 31, 7, 48)
mv('ex-pullup-on-fingerboard', _FBP,
   ('Fingerboard an der Wand, Kante 223 cm; Hang an der großen Henkelleiste, Hände 45 cm, Arme gestreckt; Knie 90°, '
    'Füße hinten; Schultergelenke 158 cm.',
    {'O': 'Zug: Ellbogen nach unten vorn; Schultergelenke 158 → 206 cm, 20 cm vor der Wand; Kinn auf Höhe der Leiste.',
     'O2': 'Oben kurz.',
     'D48': 'Absenken, bis die Arme gestreckt sind.'},
    'Knie 90°, Körper ruhig.',
    'Schwung; Füße an der Wand.'),
   seq_of(_FBP_KEYS),
   {'cam': [-1.9, 2.4, 1.90], 'target': [0.0, 0.0, 1.70], 'lens': 32},
   props=[G.quader(-1.20, 1.20, FB_WALL - 0.05, FB_WALL, 0.0, 2.70, '#1D2027'),
          G.quader(-0.35, 0.35, FB_WALL, -0.01, FB_EDGE - 0.07, FB_EDGE + 0.03, G.HOLZ)],
   soll={'A': {'ellbogenR': (2, 3), 'knieR': (90, 3), 'schulterR': (None, None, 158)},
         'O': {'schulterR': (None, -13, 206)}})


# ---------- #2701 Klimmzug ----------
# Obergriff 60 cm. Toter Hang mit hochgezogenen Schultern (Schlüsselbeine 4 cm gekippt, shrug); Schulterblätter nach
# unten: die Schultergelenke bleiben (Arme gestreckt), der Rumpf steigt 4 cm. Dann Zug bis Schultergelenke 214 cm,
# 14 cm hinter der Stange, Körper 10° zurück.
PUL_GRIPS = grips_bar(0.60)
PUL_POLES = {'L': [1.0, 0.1, -0.4], 'R': [-1.0, 0.1, -0.4]}


def pul_pose(sh, up, lean):
    from ablauf_lib import body
    p = body((0.0, 0.0, 1.0), lean)
    if up:
        p = shrug(p, 0.04 * up)
    m = _sh_mid(p)
    p = dict(p, dx=p['dx'] + sh[0] - m[0], dy=p['dy'] + sh[1] - m[1], dz=p['dz'] + sh[2] - m[2])
    for sd, sx in (('L', 1), ('R', -1)):
        p = CA['arm_exact'](p, sd, list(PUL_GRIPS[sd]), PUL_POLES[sd])
    return palms(p, GRIP_WANT['ober']['L'], GRIP_WANT['ober']['R'])


PUL_Z0 = _bis(lambda z: _elbow(pul_pose((0.0, 0.0, z), 1.0, 0.0), 'R') - 3.0, 1.5, 1.8)


def pul_at(e):
    e = round(e, 4)
    return pul_pose((0.0, PU_BACK * e, PUL_Z0 + (PU_TOP - PUL_Z0) * e), 0.0, -10.0 * e)


def pul_poses():
    keys = [(0, 'A', pul_pose((0.0, 0.0, PUL_Z0), 1.0, 0.0)), (7, 'S', pul_at(0.0))]
    for f in (12, 17, 22, 27):
        keys.append((f, 'U%d' % f, pul_at(0.5 - 0.5 * math.cos(math.pi * (f - 7) / 26))))
    top = pul_at(1.0)
    keys += [(33, 'O', top), (40, 'O2', top)]
    for f in (48, 56, 64, 72):
        keys.append((f, 'D%d' % f, pul_at(0.5 + 0.5 * math.cos(math.pi * (f - 40) / 41))))
    keys += [(81, 'S2', keys[1][2]), (86, 'A2', keys[0][2])]
    return timed(keys, 86)


_PUL, _PUL_KEYS = pul_poses()
mv('ex-pullup', _PUL,
   ('Toter Hang an der Klimmzugstange (225 cm): Obergriff, Handmitten 60 cm, Arme gestreckt, Schultern passiv zu den '
    'Ohren gezogen (Schultergelenke 164 cm); Körper senkrecht, Beine gestreckt geschlossen.',
    {'S': 'Schulterblätter nach unten: die Schultern lösen sich von den Ohren, der Rumpf steigt 4 cm.',
     'O': 'Zug: Ellbogen nach unten außen zu den Rippen; Schultergelenke 164 → 214 cm, Kinn 3 cm über der Stange; '
          'Körper neigt sich 10° zurück.',
     'O2': 'Oben kurz.',
     'D48': 'Gleichmäßig absenken bis zur vollen Streckung …',
     'A2': '… die Schultern lösen sich wieder.'},
    'Beine geschlossen, kein Schwung.',
    'Kippen; halbe Wiederholungen.'),
   seq_of(_PUL_KEYS),
   {'cam': [-2.9, -2.6, 1.70], 'target': [0.0, -0.05, 1.50], 'lens': 30},
   props=G.klimmzugstange(0.0),
   soll={'A': {'schulterR': (None, None, 164)}, 'S': {'schulterR': (None, None, 164)},
         'O': {'schulterR': (None, -14, 214), 'rumpf': (-10, 3)}})


# ---------- #2702 Muscle-up an den Ringen (streng) ----------
# Turnringe wie #2679 (240 cm, 50 cm, falscher Griff), ohne Kippschwung: Hang → Zug an die untere Brust → Übergang
# (Brust über die Ringe) → Stütz → zurück.
RMU_KEYS = {
    'A': MU_KEYS['A'],
    'P': lambda: mu_pose((0.0, 0.08, 2.58), -10.0, 10.0, 5.0, (0.3, 1.0, -1.0)),
    'T': lambda: mu_pose((0.0, -0.12, 2.52), 35.0, 30.0, 10.0, (0.3, 1.0, 0.6), head=10.0),
    'F': MU_KEYS['F'],
}


def rmu_poses():
    seq = [(0, 'A', 'A'), (24, 'P', 'P'), (38, 'T', 'T'), (58, 'F', 'F'), (67, 'F2', 'F'), (85, 'T2', 'T'),
           (98, 'P2', 'P'), (110, 'A2', 'A')]
    cache = {}
    keys = []
    for f, nm, k in seq:
        if k not in cache:
            cache[k] = RMU_KEYS[k]()
        keys.append((f, nm, cache[k]))
    return timed(keys, 110)


_RMU, _RMU_KEYS = rmu_poses()
mv('ex-ring-muscle-up', _RMU,
   ('Hang an den Turnringen (240 cm, 50 cm auseinander) im falschen Griff (Handgelenke über den Ringen), Arme gestreckt, '
    'Schultergelenke 179 cm, Füße 35 cm über dem Boden.',
    {'P': 'Zug: Ellbogen beugen, Ringe zur unteren Brust; Schultergelenke 258 cm.',
     'T': 'Übergang: Brust kippt nach vorn über die Ringe, Ellbogen nach hinten oben, Ringe unter den Achseln '
          '(Schultergelenke 252 cm).',
     'F': 'Drücken in den Stütz: Arme gestreckt, Ringe neben der Hüfte; Schultergelenke 300 cm.',
     'F2': 'Oben kurz.',
     'T2': 'Zurück über den Übergang …',
     'A2': '… in den Hang.'},
    'Ringe ruhig, kein Schwung.',
    'Kippschwung; Ringe weit auseinander.'),
   seq_of(_RMU_KEYS),
   {'cam': [-4.2, -0.40, 2.20], 'target': [0.0, 0.0, 2.25], 'lens': 36},
   props=G.turnringe({'L': [MU_HX, 0.0, 3.90], 'R': [-MU_HX, 0.0, 3.90]}),
   soll={'A': {'ellbogenR': (2, 3), 'schulterR': (None, None, 179)},
         'P': {'schulterR': (None, None, 258)}, 'T': {'schulterR': (None, None, 252)},
         'F': {'ellbogenR': (2, 3), 'schulterR': (None, None, 300)}})


# ---------- #2703 Rocky-Klimmzüge (vor und hinter dem Nacken) ----------
# Obergriff 85 cm; Hang mit Oberkörper 20° zurück. Vor: obere Brust an die Stange (Schultergelenke 220 cm, 12 cm hinter
# der Stange). Hinter: Oberkörper senkrecht, Kopf vor, Stange hinter dem Nacken (215 cm, 8 cm vor der Stange).
RK_GRIPS = grips_bar(0.85)
RK_Z0 = dead_hang_z(RK_GRIPS, lean=-20.0)


def rk_at(e, behind):
    e = round(e, 4)
    if behind:
        f = min(1.0, 1.8 * e)                       # Kopf und Schultern früh nach vorn, unter der Stange durch
        return hang((0.0, -0.08 * f, RK_Z0 + (2.15 - RK_Z0) * e), RK_GRIPS,
                    {'L': [1.0, 0.4, -0.4], 'R': [-1.0, 0.4, -0.4]}, lean=-20.0 + 20.0 * f, head=25.0 * f)
    return hang((0.0, 0.12 * e, RK_Z0 + (2.20 - RK_Z0) * e), RK_GRIPS,
                {'L': [1.0, 0.0, -0.4], 'R': [-1.0, 0.0, -0.4]}, lean=-20.0)


def rk_poses():
    keys = []
    for t0, behind, nm in ((0, False, 'V'), (72, True, 'H')):
        for f in range(0, 26, 5):
            keys.append((t0 + f, ('A' if t0 == 0 else 'B') if f == 0 else '%sU%d' % (nm, t0 + f),
                         rk_at(0.5 - 0.5 * math.cos(math.pi * f / 26), behind)))
        keys.append((t0 + 26, nm, rk_at(1.0, behind)))
        for f in range(9, 46, 9):
            keys.append((t0 + 26 + f, '%sD%d' % (nm, t0 + 26 + f), rk_at(0.5 + 0.5 * math.cos(math.pi * f / 46), behind)))
    keys.append((144, 'E', rk_at(0.0, True)))
    return timed(keys, 144)


_RK, _RK_KEYS = rk_poses()
mv('ex-rocky-pull-ups-pulldowns', _RK,
   ('Toter Hang an der Klimmzugstange, Obergriff, Handmitten 85 cm, Oberkörper 20° zurück, Brust raus.',
    {'V': 'Vor: Ellbogen nach unten hinten, obere Brust an die Stange (Schultergelenke 220 cm, 12 cm hinter der Stange).',
     'VD35': 'Absenken.',
     'H': 'Hinter: Oberkörper senkrecht, Kopf vor unter der Stange durch; Ellbogen nach unten außen, Stange hinter dem '
          'Nacken (Schultergelenke 215 cm, 8 cm vor der Stange).',
     'HD107': 'Absenken.'},
    'Beine ruhig.',
    'Nacken gegen die Stange.'),
   seq_of(_RK_KEYS),
   {'cam': [-3.3, -1.5, 1.90], 'target': [0.0, 0.0, 1.85], 'lens': 34},
   props=G.klimmzugstange(0.0, breit=1.40),
   soll={'A': {'ellbogenR': (2, 3), 'rumpf': (-19, 3)},
         'V': {'schulterR': (None, -12, 220)}, 'H': {'schulterR': (None, 8, 215), 'rumpf': (0, 3)}})


# ---------- #2704 Seilklettern ----------
# Kletterseil Ø 40 mm senkrecht 15 cm vor den Schultergelenken (RC_Y), von 5 m bis zum Boden. Stand, Hände übereinander
# am Seil (rechte oben). Ein Zug: Sprung (Arme ziehen, Hüfte +20 cm) → Knie hoch, Seil zwischen den Füßen geklemmt
# (rechter Fußrücken, linker Fuß tritt darauf) → Aufstehen (Knie strecken) → Hände greifen 40 cm höher um → Füße lösen,
# Knie hoch, Füße klemmen 42 cm höher.
RC_Y = -0.15


def rc_pose(hz, hands, feet, lean=0.0, hip_pole=(0.0, -1.0, 0.0)):
    from ablauf_lib import body, ankle_to
    p = body((0.0, 0.0, hz), lean)
    if feet is None:
        for sd, sx in (('L', 1), ('R', -1)):
            p = ankle_to(p, sd, [sx * 0.09, 0.0, 0.088], list(hip_pole))
    else:
        for sd in 'LR':
            p = ankle_to(p, sd, list(feet[sd]), list(hip_pole))
    for sd, sx in (('L', 1), ('R', -1)):
        p = CA['arm_exact'](p, sd, [0.0, RC_Y, hands[sd]], [sx * 1.0, 0.3, -0.8])
    return palms(p, (0.0, -1.0, 0.3))


RC_CLAMP = {'R': (-0.05, RC_Y - 0.03, 0.60), 'L': (0.05, RC_Y - 0.03, 0.67)}
RC_CLAMP2 = {sd: (v[0], v[1], v[2] + 0.42) for sd, v in RC_CLAMP.items()}
RC_KEYS = {
    'A': lambda: rc_pose(0.935, {'R': 1.95, 'L': 1.75}, None),
    'J': lambda: rc_pose(1.135, {'R': 1.95, 'L': 1.75}, {'R': (-0.06, 0.02, 0.32), 'L': (0.06, 0.02, 0.32)}),
    'K': lambda: rc_pose(1.135, {'R': 1.95, 'L': 1.75}, RC_CLAMP),
    'S': lambda: rc_pose(1.43, {'R': 1.95, 'L': 1.75}, RC_CLAMP),
    'UR': lambda: rc_pose(1.43, {'R': 2.35, 'L': 1.75}, RC_CLAMP),
    'UL': lambda: rc_pose(1.43, {'R': 2.35, 'L': 2.15}, RC_CLAMP),
    'H': lambda: rc_pose(1.43, {'R': 2.35, 'L': 2.15}, RC_CLAMP2),
}


def rc_poses():
    seq = [(0, 'A'), (12, 'J'), (29, 'K'), (48, 'S'), (58, 'UR'), (67, 'UL'), (96, 'H')]
    return timed([(f, k, RC_KEYS[k]()) for f, k in seq], 96)


_RC, _RC_KEYS = rc_poses()
mv('ex-rope-climb', _RC,
   ('Stand am Kletterseil (Ø 40 mm, 5 m), das 15 cm vor der Brust hängt; beide Hände übereinander am Seil, rechte '
    '195 cm, linke 175 cm.',
    {'J': 'Sprung: die Arme ziehen, der Körper steigt 20 cm.',
     'K': 'Klemmen: Knie hoch, das Seil läuft außen am rechten Unterschenkel über den rechten Fußrücken, der linke Fuß '
          'tritt von oben darauf (Füße 52 cm hoch).',
     'S': 'Aufstehen: Knie strecken, der Körper steigt 30 cm (Becken 143 cm).',
     'UR': 'Umgreifen: die rechte Hand greift 40 cm höher …',
     'UL': '… dann die linke.',
     'H': 'Füße lösen, die Arme halten, Knie zur Brust; die Füße klemmen 42 cm höher.'},
    'Seil senkrecht.',
    'Nur mit den Armen klettern.'),
   seq_of(_RC_KEYS),
   {'cam': [-5.0, -0.30, 2.00], 'target': [0.0, -0.10, 1.70], 'lens': 40},
   props=[{'t': 'line', 'from': [0.0, RC_Y, 5.0], 'to': [0.0, RC_Y, 0.0], 'r': 0.02, 'color': '#C9B48A'},
          G.quader(-0.60, 0.60, RC_Y - 0.06, RC_Y + 0.06, 5.0, 5.12, G.SCHWARZ)],
   soll={'A': {'becken': (None, None, 94)}, 'S': {'becken': (None, None, 143)}})


# ---------- #2705 Überzug mit Rudern am Seil ----------
# Kniestand (ablauf_anti_extension.kneel, Rumpf 15° vor), Kabelturm 70 cm vor den Knien (gedreht, Rolle 210 cm),
# Trizepsseil (HP rope_props/rope_at). Arme gestreckt nach vorn oben (Hände 150 cm) → Überzug mit gestreckten Armen bis
# vor die Oberschenkel → Rudern: Ellbogen beugen nach hinten, Hände an die Hüfte → zurück: erst strecken, dann im Bogen
# nach oben.
def ror_base():
    from ablauf_anti_extension import kneel
    return kneel(0.0, 15.0)


ROR_BASE = ror_base()
ROR_S = joint(ROR_BASE, 'upperarmR')
ROR_HX = 0.08
ROR_ROLLE = [0.0, -0.70, 2.10]
ROR_L = CA['_arm_len']('R') - 1e-4


def ror_straight(z):
    dx = abs(ROR_S[0]) - ROR_HX
    dz = z - ROR_S[2]
    return math.sqrt(ROR_L ** 2 - dx * dx - dz * dz)


def ror_hand(phase, e):
    """phase 'p' Überzug (e 0 oben → 1 unten), 'r' Rudern (e 0 unten → 1 an der Hüfte)."""
    if phase == 'p':
        a0 = math.atan2(1.50 - ROR_S[2], ror_straight(1.50))
        a1 = math.atan2(0.60 - ROR_S[2], ror_straight(0.60))
        a = a0 + (a1 - a0) * e
        r = math.sqrt(ROR_L ** 2 - (abs(ROR_S[0]) - ROR_HX) ** 2)
        return [ROR_S[1] - r * math.cos(a), ROR_S[2] + r * math.sin(a)]
    b0 = ror_hand('p', 1.0)
    hip = joint(ROR_BASE, 'thighR')
    b1 = [hip[1] - 0.08, hip[2] + 0.06]
    return [b0[i] + (b1[i] - b0[i]) * e for i in range(2)]


def ror_pose(phase, e):
    e = round(e, 4)
    y, z = ror_hand(phase, e)
    p = ROR_BASE
    for sd, sx in (('L', 1), ('R', -1)):
        hx = ROR_HX + (0.10 * e if phase == 'r' else 0.0)
        p = CA['arm_exact'](p, sd, [sx * hx, y, z], [sx * 0.6, 1.0, -0.3])
    p = palms(p, GRIP_WANT['neutral']['L'], GRIP_WANT['neutral']['R'])
    return HP['rope_at'](p, ROR_ROLLE)


def ror_poses():
    def ease(t):
        return 0.5 - 0.5 * math.cos(math.pi * t)
    keys = [(f, 'A' if f == 0 else 'P%d' % f, ror_pose('p', ease(f / 29))) for f in range(0, 29, 6)]
    keys.append((29, 'P', ror_pose('p', 1.0)))
    keys += [(29 + f, 'R%d' % (29 + f), ror_pose('r', ease(f / 19))) for f in (6, 12)]
    keys += [(48, 'R', ror_pose('r', 1.0)), (58, 'R2', ror_pose('r', 1.0))]
    keys += [(58 + f, 'S%d' % (58 + f), ror_pose('r', ease(1 - f / 22))) for f in (7, 14)]
    keys.append((80, 'S', ror_pose('p', 1.0)))
    keys += [(80 + f, 'Z%d' % (80 + f), ror_pose('p', ease(1 - f / 40))) for f in (8, 16, 24, 32)]
    keys.append((120, 'E', ror_pose('p', 0.0)))
    return timed(keys, 120)


_ROR, _ROR_KEYS = ror_poses()
mv('ex-rope-pullover-row', _ROR,
   ('Kniestand 70 cm vor dem Kabelturm (Rolle oben, 210 cm), Trizepsseil; Oberkörper 15° vor, Arme gestreckt nach vorn '
    'oben, Hände 150 cm.',
    {'P': 'Überzug: die gestreckten Arme schwenken nach unten, Hände vor die Oberschenkel (60 cm).',
     'R': 'Rudern: Ellbogen beugen und ziehen nach hinten, Hände an die Hüfte.',
     'R2': 'Halten.',
     'S': 'Zurück: erst die Arme strecken …',
     'E': '… dann im Bogen nach oben.'},
    'Kniestand, Oberkörper 15° vor.',
    'Mit dem Oberkörper schwingen.'),
   seq_of(_ROR_KEYS),
   {'cam': [-3.4, -0.40, 1.00], 'target': [0.0, -0.30, 0.90], 'lens': 32},
   props=G.drehen_z90(G.mit_seil(G.kabelturm(ROR_ROLLE, 'rechts', 'p:RC', last=3),
                                 round(math.dist(ROR_ROLLE, [_ROR['A'][k] for k in ('RCx', 'RCy', 'RCz')]), 4)),
                      (ROR_ROLLE[0], ROR_ROLLE[1])) + HP['rope_props']('RC') + [G.matte((0.0, 0.10), 'x')],
   soll={'A': {'griffR': (None, None, 150), 'ellbogenR': (2, 3)}, 'P': {'griffR': (None, None, 60)},
         'R': {'ellbogenR': (92, 4)}})


# ---------- #2706 Pulldown mit gestreckten Armen am Seil ----------
# Schrittstellung (links 30 cm vor), Oberkörper 40° vor, Knie 15°; Kabelturm vorn (gedreht), Rolle 210 cm, 70 cm vor
# dem linken Fuß; Trizepsseil. Arme gestreckt in Verlängerung des Rumpfes nach vorn oben → im Bogen um die Schulter
# nach unten an die Oberschenkel.
RSP_FEET = {'L': (0.12, -0.15), 'R': (-0.12, 0.15)}
RSP_BODY = CX['stand'](40.0, RSP_FEET, 15.0, knee_leg='L')
RSP_S = joint(RSP_BODY, 'upperarmR')
RSP_ROLLE = [0.0, -0.85, 2.10]
RSP_HX = 0.08


def rsp_pose(a):
    """a: Winkel des Arms aus der Senkrechten nach vorn (0 = hängt, 140 = in Verlängerung des Rumpfes)."""
    p = RSP_BODY
    L = CA['_arm_len']('R') - 1e-4
    r = math.sqrt(L * L - (abs(RSP_S[0]) - RSP_HX) ** 2)
    t = math.radians(a)
    for sd, sx in (('L', 1), ('R', -1)):
        S = joint(p, 'upperarm' + sd)
        p = CA['arm_exact'](p, sd, [sx * RSP_HX, S[1] - r * math.sin(t), S[2] - r * math.cos(t)],
                            [sx * 1.0, 0.3, 0.0])
    p = palms(p, GRIP_WANT['neutral']['L'], GRIP_WANT['neutral']['R'])
    return HP['rope_at'](p, RSP_ROLLE)


def _RSP_at(e):
    return rsp_pose(round(140.0 - 152.0 * e, 3))


def rsp_props(a, rolle=None):
    rolle = rolle or RSP_ROLLE
    l0 = round(math.dist(rolle, [a[k] for k in ('RCx', 'RCy', 'RCz')]), 4)
    return G.drehen_z90(G.mit_seil(G.kabelturm(rolle, 'rechts', 'p:RC', last=3), l0),
                        (rolle[0], rolle[1])) + HP['rope_props']('RC')


_RSP, _RSP_KEYS = _updown(_RSP_at, 29, 7, 46)
mv('ex-rope-straight-arm-pulldown', _RSP,
   ('Kabelturm vorn, Rolle oben (210 cm), Trizepsseil; Schrittstellung 70 cm vor dem Turm, linker Fuß 30 cm vor, Knie '
    '15°; Oberkörper 40° vor, Rücken gerade; Arme gestreckt in Verlängerung des Rumpfes nach vorn oben (Hände 174 cm).',
    {'O': 'Ziehen: Arme gestreckt im Bogen um die Schulter nach unten bis an die Oberschenkel (68 cm).',
     'O2': 'Unten kurz.',
     'D45': 'Zurück, bis die Arme wieder in Verlängerung des Rumpfes sind.'},
    'Oberkörper 40° vor, Arme gestreckt.',
    'Ellbogen beugen; mit dem Oberkörper ziehen.'),
   seq_of(_RSP_KEYS),
   {'cam': [-3.4, -0.40, 1.20], 'target': [0.0, -0.30, 1.10], 'lens': 32},
   props=rsp_props(_RSP['A']),
   soll={'A': {'rumpf': (40, 3), 'ellbogenR': (2, 3), 'griffR': (None, None, 174)},
         'O': {'griffR': (None, None, 68)}})


# ---------- #2707 Schulterblatt-Klimmzug ----------
# Obergriff 55 cm; toter Hang mit Schultern an den Ohren (shrug), Schultergürtel senkt sich: die Schultergelenke bleiben
# bei gestreckten Armen, der Rumpf steigt 4 cm, die Brust hebt sich leicht (5° zurück).
SPU_GRIPS = grips_bar(0.55)


def spu_pose(e):
    from ablauf_lib import body
    e = round(e, 4)
    p = body((0.0, 0.0, 1.0), -5.0 * e)
    if e < 1:
        p = shrug(p, 0.04 * (1 - e))
    m = _sh_mid(p)
    p = dict(p, dx=p['dx'] - m[0], dy=p['dy'] - m[1], dz=p['dz'] + SPU_Z - m[2])
    for sd, sx in (('L', 1), ('R', -1)):
        p = CA['arm_exact'](p, sd, list(SPU_GRIPS[sd]), [sx * 1.0, 0.3, -0.2])
    return palms(p, GRIP_WANT['ober']['L'], GRIP_WANT['ober']['R'])


SPU_Z = 1.6367                   # _bis: Ellbogen 3° im toten Hang
_SPU, _SPU_KEYS = _updown(spu_pose, 19, 14, 39)
mv('ex-scapular-pull-up', _SPU,
   ('Toter Hang an der Klimmzugstange, Obergriff, Handmitten 55 cm, Arme gestreckt, Schultern an den Ohren '
    '(Schultergelenke 164 cm).',
    {'O': 'Ziehen: Schultergürtel senkt sich, Schulterblätter rücken zusammen; die Arme bleiben gestreckt, die '
          'Schultergelenke bleiben auf 164 cm, der Rumpf steigt 4 cm, die Brust hebt sich leicht.',
     'O2': 'Halten.',
     'D41': 'Lösen: die Schultern gehen zurück zu den Ohren.'},
    'Arme gestreckt.',
    'Ellbogen beugen.'),
   seq_of(_SPU_KEYS),
   {'cam': [-2.0, 2.9, 1.80], 'target': [0.0, 0.0, 1.55], 'lens': 32},
   props=G.klimmzugstange(0.0),
   soll={'A': {'ellbogenR': (3, 3), 'schulterR': (None, None, 164), 'becken': (None, None, 109)},
         'O': {'schulterR': (None, None, 164), 'becken': (None, None, 112)}})


# ---------- #2708 Seitlicher Pulldown mit gestrecktem Arm am Kabelzug ----------
# Stand, Kabelturm links vorn (Rolle 230 cm, 60 cm vor der Person, damit das Seil vor Kopf und Brust läuft), linke
# Schulter 70 cm vom Turm; rechter Arm gestreckt über den Kopf nach links
# oben (Griff 200 cm); Zug in der Körperebene im Bogen um die rechte Schulter über rechts außen nach unten bis an die
# rechte Hüfte. Einhandgriff (CX d_griff).
SSP_BODY = CX['stand'](0.0, {'L': (0.12, 0.0), 'R': (-0.12, 0.0)}, 5.0)
SSP_S = joint(SSP_BODY, 'upperarmR')
SSP_ROLLE = [round(joint(SSP_BODY, 'upperarmL')[0] + 0.70, 4), -0.60, 2.30]
SSP_L = CA['_arm_len']('R') - 1e-4


def ssp_pose(e):
    """Winkel des Arms in der Körperebene: von oben links (a0) über rechts außen nach unten (a1); 0 = senkrecht hoch."""
    e = round(e, 4)
    a0 = -math.degrees(math.acos((2.00 - SSP_S[2]) / SSP_L))
    a1 = 180.0 - math.degrees(math.asin(0.10 / SSP_L))
    a = math.radians(a0 + (a1 - a0) * e)
    g = [SSP_S[0] - SSP_L * math.sin(a), SSP_S[1] - 0.06, SSP_S[2] + SSP_L * math.cos(a)]
    p = CA['arm_exact'](SSP_BODY, 'R', g, [-0.3, 1.0, 0.0])
    p = CA['arm_exact'](p, 'L', [joint(p, 'thighL')[0] + 0.08, joint(p, 'thighL')[1] - 0.02, 0.88], [1.0, 0.3, 0.0])
    return palm(p, 'R', [-math.cos(a), 0.0, -math.sin(a)])       # Handfläche in Zugrichtung


_SSP, _SSP_KEYS = _updown(ssp_pose, 29, 7, 46)
mv('ex-side-straight-arm-pulldown-cable', _SSP,
   ('Stand, Kabelturm links vorn (Rolle 230 cm, 60 cm vor der Person), linke Schulter 70 cm vom Turm; Einhandgriff in '
    'der rechten Hand, rechter Arm gestreckt über den Kopf nach links oben (Griff 200 cm); linke Hand an der Hüfte.',
    {'O': 'Ziehen: rechter Arm gestreckt seitlich in der Körperebene im Bogen über rechts außen nach unten bis an die '
          'rechte Hüfte (85 cm); das Seil läuft vor Kopf und Brust.',
     'O2': 'Unten kurz.',
     'D45': 'Zurück im selben Bogen.'},
    'Rumpf aufrecht, keine Seitneigung.',
    'Ellbogen beugen; zur Seite kippen.'),
   seq_of(_SSP_KEYS),
   {'cam': [-0.4, -3.8, 1.40], 'target': [0.0, 0.0, 1.35], 'lens': 32},
   props=G.mit_seil(G.kabelturm(SSP_ROLLE, 'links', 'handR', last=2),
                    round(math.dist(SSP_ROLLE, [c / 100 * (-1 if i == 1 else 1) for i, c in
                                                enumerate(CX['griff_punkt'](_SSP['A'], 'R'))]), 4))
   + [CX['d_griff']('R')],
   soll={'A': {'ellbogenR': (2, 3), 'griffR': (None, None, 200)}, 'O': {'griffR': (None, None, 85)}})


# ---------- #2709 Klimmzüge von Seite zu Seite ----------
# Obergriff 85 cm, Oberkörper 30° zurück; abwechselnd hoch zur linken und zur rechten Hand: Schultermitte 20 cm zur
# Seite, Schultergelenke 218 cm, obere Brust 5 cm vor der Stange.
SSC_GRIPS = grips_bar(0.85)
SSC_Z0 = dead_hang_z(SSC_GRIPS, lean=-30.0)


def ssc_at(e, sx):
    e = round(e, 4)
    return hang((sx * 0.20 * e, 0.12 * e, SSC_Z0 + (2.18 - SSC_Z0) * e), SSC_GRIPS,
                {'L': [1.0, 0.0, -0.4], 'R': [-1.0, 0.0, -0.4]}, lean=-30.0)


def ssc_poses():
    keys = []
    for t0, sx, nm in ((0, 1, 'L'), (72, -1, 'R')):
        for f in range(0, 29, 6):
            keys.append((t0 + f, ('A' if t0 == 0 else 'B') if f == 0 else '%sU%d' % (nm, t0 + f),
                         ssc_at(0.5 - 0.5 * math.cos(math.pi * f / 29), sx)))
        keys.append((t0 + 29, nm, ssc_at(1.0, sx)))
        for f in range(9, 43, 9):
            keys.append((t0 + 29 + f, '%sD%d' % (nm, t0 + 29 + f), ssc_at(0.5 + 0.5 * math.cos(math.pi * f / 43), sx)))
    keys.append((144, 'E', ssc_at(0.0, 1)))
    return timed(keys, 144)


_SSC, _SSC_KEYS = ssc_poses()
mv('ex-side-to-side-chins', _SSC,
   ('Toter Hang an der Klimmzugstange, Obergriff, Handmitten 85 cm, Oberkörper 30° zurück, Brust raus.',
    {'L': 'Links hoch: der Körper steigt und wandert 20 cm nach links, obere Brust bis 5 cm an die Stange neben der '
          'linken Hand (Schultergelenke 218 cm).',
     'LD38': 'Absenken.',
     'R': 'Rechts hoch: gespiegelt.',
     'RD110': 'Absenken.'},
    'Oberkörper 30° zurück, Beine ruhig.',
    'Schwung; halbe Wiederholungen.'),
   seq_of(_SSC_KEYS),
   {'cam': [-0.4, -4.0, 1.70], 'target': [0.0, 0.0, 1.70], 'lens': 34},
   props=G.klimmzugstange(0.0, breit=1.40),
   soll={'A': {'ellbogenR': (2, 3), 'rumpf': (-29, 3)},
         'L': {'schulterL': (37, -12, 218)}, 'R': {'schulterR': (-37, -12, 218)}})


# ---------- #2710 Einarmiges Rudern im Schneidersitz (Rolle hoch) ----------
# Schneidersitz auf der Matte (Hüftgelenke 10 cm über dem Boden, Knie seitlich, Unterschenkel gekreuzt), Rumpf aufrecht;
# Kabelturm vorn (gedreht), Rolle 210 cm, 55 cm vor den Schultern über der rechten Schulter. Rechter Arm gestreckt zur
# Rolle; Zug schräg nach unten hinten bis neben die rechte Brust.
def xs_body():
    from ablauf_lib import body
    p = body((0.0, 0.0, 0.10), 0.0)
    for sd, sx, ay, az in (('L', 1, -0.24, 0.075), ('R', -1, -0.16, 0.13)):      # rechter Unterschenkel oben
        p['thigh' + sd] = dir_to('thigh' + sd, [sx * 0.72, -0.69, 0.02])
        k = joint(p, 'shin' + sd)
        p['shin' + sd] = dir_to('shin' + sd, [-sx * 0.12 - k[0], ay - k[1], az - k[2]])
        p['foot' + sd] = dir_to('foot' + sd, [-sx * 0.7, -0.5, -0.3])
    return p


XS_BODY = xs_body()
XS_S = joint(XS_BODY, 'upperarmR')
XS_ROLLE = [round(XS_S[0], 4), round(XS_S[1] - 0.55, 4), 2.10]
XS_END = [XS_S[0] - 0.04, XS_S[1] - 0.10, 0.55]


def xs_pose(e):
    e = round(e, 4)
    a = _straight(XS_S, XS_ROLLE, 'R')
    t = [a[i] + (XS_END[i] - a[i]) * e for i in range(3)]
    p = CA['arm_exact'](XS_BODY, 'R', t, [-0.4, -0.5, -1.0])
    p = CA['arm_exact'](p, 'L', [joint(p, 'thighL')[0] + 0.22, joint(p, 'thighL')[1] - 0.12, 0.17], [1.0, 0.2, 0.0])
    return palm(p, 'R', [0.8, -0.6 * (1 - e), 0.0])


_XS, _XS_KEYS = _updown(xs_pose, 29, 7, 46)
mv('ex-single-arm-row', _XS,
   ('Schneidersitz auf der Matte vor dem Kabelturm (Rolle 210 cm, 55 cm vor den Schultern), Rumpf aufrecht '
    '(Schultergelenke 61 cm); rechte Hand am Einhandgriff, Arm gestreckt schräg nach oben vorn zur Rolle (Griff 118 cm); '
    'linke Hand auf dem linken Knie.',
    {'O': 'Ziehen: Ellbogen nach unten hinten; Griff schräg nach unten hinten bis neben die rechte Brust (55 cm).',
     'O2': 'Unten kurz.',
     'D45': 'Zurück, bis der Arm gestreckt zur Rolle zeigt.'},
    'Rumpf aufrecht, Sitz.',
    'Zurücklehnen; Rumpf dreht.'),
   seq_of(_XS_KEYS),
   {'cam': [-3.0, -0.60, 0.90], 'target': [0.0, -0.25, 0.80], 'lens': 32},
   props=G.drehen_z90(G.mit_seil(G.kabelturm(XS_ROLLE, 'rechts', 'handR', last=2),
                                 round(math.dist(XS_ROLLE, _straight(XS_S, XS_ROLLE, 'R')), 4)),
                      (XS_ROLLE[0], XS_ROLLE[1])) + [CX['d_griff']('R'), G.matte((0.0, -0.05), 'y')],
   soll={'A': {'ellbogenR': (2, 3), 'schulterR': (None, None, 61), 'griffR': (None, None, 118)},
         'O': {'griffR': (None, None, 55)}})


# ---------- #2711 Hängen am Sloper ----------
# Wie #2668 (Tritt 20 cm, Hände 45 cm, Knie 90° im Hang), statt der Leiste ein runder Sloper (Wölbung 20°): Walze
# Ø 16 cm, Oberkante 220 cm; die offenen Hände liegen darauf.
mv('ex-sloper-hanging', _FB,
   ('Fingerboard mit rundem Sloper an der Wand (Oberkante 220 cm); auf dem 20 cm hohen Tritt stehend, Hände offen auf '
    'dem Sloper, 45 cm auseinander, Finger nebeneinander.',
    {'M': 'Abheben: Knie beugen nach hinten, die Füße lösen sich vom Tritt.',
     'H': 'Hängen: Arme gestreckt, Handballen tief, Schultern aktiv, Knie 90° (Schultergelenke 158 cm).',
     'H2': 'Ruhig hängen.',
     'E': 'Absteigen auf den Tritt.'},
    'Körper ruhig.',
    'Schwung; Hände rutschen.'),
   seq_of(_FB_KEYS),
   {'cam': [-1.9, 2.4, 2.00], 'target': [0.0, 0.0, 1.75], 'lens': 32},
   props=[G.quader(-1.20, 1.20, FB_WALL - 0.05, FB_WALL, 0.0, 2.70, '#1D2027'),
          G.quader(-0.35, 0.35, FB_WALL, FB_WALL + 0.04, FB_EDGE - 0.20, FB_EDGE - 0.04, G.HOLZ),
          {'t': 'line', 'from': [-0.35, FB_WALL + 0.04, FB_EDGE - 0.08], 'to': [0.35, FB_WALL + 0.04, FB_EDGE - 0.08],
           'r': 0.08, 'color': G.HOLZ},
          G.quader(-0.40, 0.40, FB_WALL, 0.33, 0.0, DH_STEP, G.SCHWARZ)],
   soll={'A': {'schulterR': (None, None, 165)},
         'H': {'ellbogenR': (2, 3), 'knieR': (90, 3), 'schulterR': (None, None, 158)}})


# ---------- #2712 Überzug mit gestreckten Armen (Kurzhantel) ----------
# Wie #2666 quer über der Flachbank (CBP_BASE), Arme gestreckt (Ellbogen 3°): Hantel 109 cm über der Brust → im Bogen
# bis 50 cm hinter den Kopf → zurück → oben halten.
SAP_EL = 3.0
SAP_PSI0 = -7.4105                 # _bis: Griff 109 cm
SAP_PSI1 = po_psi_at(CBP_BASE, 0.50, SAP_EL, CBP_GX)


def sap_pose(e):
    p, g = po_arms(CBP_BASE, SAP_PSI0 + (SAP_PSI1 - SAP_PSI0) * round(e, 4), SAP_EL, CBP_GX)
    return db_haende(p)


def sap_poses():
    def ease(t):
        return 0.5 - 0.5 * math.cos(math.pi * t)
    keys = [(f, 'A' if f == 0 else 'S%d' % f, sap_pose(ease(f / 48))) for f in range(0, 48, 10)]
    keys.append((48, 'U', sap_pose(1.0)))
    keys += [(48 + f, 'Z%d' % (48 + f), sap_pose(ease(1 - f / 34))) for f in range(7, 34, 7)]
    keys += [(82, 'O', sap_pose(0.0)), (106, 'O2', sap_pose(0.0))]
    return timed(keys, 106)


_SAP, _SAP_KEYS = sap_poses()
mv('ex-straight-arm-dumbbell-pullover', _SAP,
   ('Quer über der Flachbank, nur die Schultern auf dem Polster (Schultergelenke 56 cm), Becken 35 cm, Füße flach; eine '
    'Kurzhantel senkrecht, beide Handflächen unter der oberen Scheibe; Arme gestreckt, Hantel 109 cm über der Brust.',
    {'U': 'Senken: Hantel mit gestreckten Armen im Bogen über das Gesicht bis 50 cm, 59 cm hinter den Schultern.',
     'O': 'Zurück im selben Bogen über die Brust.',
     'O2': 'Oben halten.'},
    'Arme gestreckt, Becken, Füße.',
    'Ellbogen beugen.'),
   seq_of(_SAP_KEYS),
   {'cam': [-3.0, -0.20, 0.75], 'target': [0.0, -0.20, 0.60], 'lens': 32},
   props=HG['ht_bench']() + db_props(),
   soll={'A': {'ellbogenR': (3, 3), 'griffR': (None, None, 109)},
         'U': {'ellbogenR': (7, 3), 'griffR': (None, -59, 50)}})


# ---------- Pulldown mit gestreckten Armen im Stand (#2713, #2714, #2715) ----------
# Stand 80 cm vor dem Kabelturm (gedreht, vorn), Rolle 210 cm; Fersen 30 cm, Knie 15°, Oberkörper 30° vor. Die Arme
# (Ellbogen STA_EL gebeugt) schwenken im Bogen um die Schulter von schräg vorn oben (Winkel a aus der Senkrechten) nach
# unten neben die Hüften; Hände hx neben der Mitte.
STA_BODY = CX['stand'](30.0, {'L': (0.15, 0.0), 'R': (-0.15, 0.0)}, 15.0)
STA_S = joint(STA_BODY, 'upperarmR')
STA_ROLLE = [0.0, -0.95, 2.10]
STA_EL = 10.0


def sta_reach(el):
    """Abstand Schulter–Griff bei Ellbogen el."""
    p = CA['arm_exact'](STA_BODY, 'R', [STA_S[0], STA_S[1], STA_S[2] - 0.3], [-1.0, 0.3, 0.0])
    from ablauf_carry import _grip
    lo, hi = 0.30, CA['_arm_len']('R')
    for _ in range(30):
        m = (lo + hi) / 2
        q = CA['arm_exact'](STA_BODY, 'R', [STA_S[0], STA_S[1], STA_S[2] - m], [-1.0, 0.3, 0.0])
        if _elbow(q, 'R') > el:
            lo = m
        else:
            hi = m
    return lo


STA_R = round(sta_reach(STA_EL), 4)


def sta_pose(a, hx, rope=True):
    t = math.radians(a)
    p = STA_BODY
    for sd, sx in (('L', 1), ('R', -1)):
        S = joint(p, 'upperarm' + sd)
        r = math.sqrt(STA_R ** 2 - (abs(S[0]) - hx) ** 2)
        p = CA['arm_exact'](p, sd, [sx * hx, S[1] - r * math.sin(t), S[2] - r * math.cos(t)], [sx * 1.0, 0.4, 0.0])
    if rope:
        p = palms(p, GRIP_WANT['neutral']['L'], GRIP_WANT['neutral']['R'])
        return HP['rope_at'](p, STA_ROLLE)
    return palms(p, (0.0, math.cos(t), -math.sin(t)))          # Obergriff: Handfläche in Zugrichtung


def sta_at(a0, a1, h0, h1, rope=True):
    def at(e):
        e = round(e, 4)
        p = sta_pose(a0 + (a1 - a0) * e, h0 + (h1 - h0) * e, rope)
        if rope:
            return p
        from ablauf_carry import _grip
        gl, gr = _grip(p, 'L'), _grip(p, 'R')
        return dict(p, CBx=(gl[0] + gr[0]) / 2, CBy=(gl[1] + gr[1]) / 2, CBz=(gl[2] + gr[2]) / 2)
    return at


def sta_bar_props(a):
    l0 = round(math.dist(STA_ROLLE, [a['CBx'], a['CBy'], a['CBz']]), 4)
    return G.drehen_z90(G.mit_seil(G.kabelturm(STA_ROLLE, 'rechts', 'p:CB', last=3), l0),
                        (STA_ROLLE[0], STA_ROLLE[1])) + G.gerade_stange('CB', 0.60)


STA_INTRO = ('Stand 80 cm vor dem Kabelturm (Rolle oben, 210 cm), Fersen 30 cm, Knie 15°, Oberkörper 30° vor; ')
STA_CAM = {'cam': [-3.4, -0.50, 1.30], 'target': [0.0, -0.35, 1.15], 'lens': 32}


# ---------- #2713 Pulldown mit gestreckten Armen an der geraden Stange ----------
_STB, _STB_KEYS = _updown(sta_at(120.5179, -5.0, 0.225, 0.225, rope=False), 29, 7, 46)
mv('ex-straight-arm-pull-down-bar-attachment', _STB,
   (STA_INTRO + 'gerade Stange im Obergriff, Hände 45 cm, Arme fast gestreckt (Ellbogen 10°) schräg nach vorn oben, '
    'Stange 165 cm.',
    {'O': 'Ziehen: Arme schwenken gestreckt im Bogen um die Schulter nach unten; Stange 4 cm vor die Oberschenkel '
          '(74 cm).',
     'O2': 'Unten kurz.',
     'D45': 'Zurück im selben Bogen.'},
    'Oberkörper 30° vor, Ellbogenwinkel.',
    'Ellbogen beugen; mit dem Oberkörper ziehen.'),
   seq_of(_STB_KEYS), STA_CAM, props=sta_bar_props(_STB['A']),
   soll={'A': {'rumpf': (30, 3), 'griffR': (None, None, 165)}, 'O': {'griffR': (None, 18, 74)}})


# ---------- #2714 Pulldown mit gestreckten Armen am Seil (Enden neben die Hüften) ----------
_STR, _STR_KEYS = _updown(sta_at(124.2752, -15.0, 0.06, 0.125), 29, 7, 46)
mv('ex-straight-arm-pull-down-rope-attachment', _STR,
   (STA_INTRO + 'Trizepsseil, Arme fast gestreckt (Ellbogen 10°) schräg nach vorn oben, Hände 168 cm.',
    {'O': 'Ziehen: Arme schwenken gestreckt nach unten, die Seilenden gehen auseinander (25 cm) und neben die '
          'Hüften (76 cm).',
     'O2': 'Unten kurz.',
     'D45': 'Zurück im selben Bogen.'},
    'Oberkörper 30° vor, Ellbogenwinkel.',
    'Ellbogen beugen; mit dem Oberkörper ziehen.'),
   seq_of(_STR_KEYS), STA_CAM, props=rsp_props(_STR['A'], STA_ROLLE),
   soll={'A': {'rumpf': (30, 3), 'griffR': (None, None, 168)}, 'O': {'griffR': (-12, None, 76)}})


# ---------- #2715 Gestreckter Lat-Pulldown (Seil) ----------
_STA, _STA_KEYS = _updown(sta_at(115.4281, -5.0, 0.06, 0.11), 29, 7, 46)
mv('ex-straightarm', _STA,
   (STA_INTRO + 'Trizepsseil, Arme fast gestreckt (Ellbogen 10°) schräg nach vorn oben, Hände 160 cm, 55 cm vor den '
    'Schultern.',
    {'O': 'Ziehen: Schultern strecken, Arme schwenken gestreckt nach unten; Seilenden vor die Oberschenkel (74 cm), '
          '10 cm auseinander gezogen.',
     'O2': 'Unten kurz.',
     'D45': 'Zurück im selben Bogen.'},
    'Oberkörper 30° vor, Ellbogenwinkel.',
    'Ellbogen beugen; mit dem Oberkörper ziehen.'),
   seq_of(_STA_KEYS), STA_CAM, props=rsp_props(_STA['A'], STA_ROLLE),
   soll={'A': {'rumpf': (30, 3), 'ellbogenR': (10, 3), 'griffR': (None, None, 160)},
         'O': {'griffR': (None, None, 74)}})


# ---------- #2716 Superman mit Handtuch ----------
# Bauchlage auf der Matte (ablauf_hinge.sup_pose, Beine am Boden); Hände 60 cm auseinander am gespannten Handtuch.
# Abheben (Brust 10 cm) mit gestreckten Armen → Ellbogen ziehen nach unten hinten neben die Rippen, das Handtuch geht
# über den Kopf hinter den Nacken → wieder nach vorn → ablegen.
TSM_HX = 0.30


def tsm_pose(lift, pull):
    lift, pull = round(lift, 4), round(pull, 4)
    p = HG['sup_pose'](10.0 * lift, 15.0 * lift, -8.0, 0.0)
    for sd, sx in (('L', 1), ('R', -1)):
        S = joint(p, 'upperarm' + sd)
        L = CA['_arm_len'](sd) - 1e-4
        z0 = 0.03 + 0.12 * lift
        y0 = S[1] - math.sqrt(L * L - (TSM_HX - abs(S[0])) ** 2 - (z0 - S[2]) ** 2)
        a = [sx * TSM_HX, y0, z0]
        b = [sx * TSM_HX, S[1] + 0.03, 0.30]
        c = [sx * TSM_HX, -0.56, 0.76]                    # über den Kopf (Handtuch über dem Hinterkopf)
        t = _bez(a, c, b, pull)
        p = CA['arm_exact'](p, sd, t, [sx * (1.0 - 0.5 * pull), 1.2 * pull, 1.0 - pull])
    return palms(p, (0.0, 0.0, -1.0))


TSM_KEYS = [(0, 'A', (0.0, 0.0)), (7, 'L7', (0.5, 0.0)), (14, 'L', (1.0, 0.0)), (22, 'P22', (1.0, 0.25)),
            (30, 'P30', (1.0, 0.75)), (38, 'P', (1.0, 1.0)), (48, 'S48', (1.0, 0.8)), (58, 'S58', (1.0, 0.25)),
            (67, 'S', (1.0, 0.0)), (77, 'E77', (0.5, 0.0)), (86, 'E', (0.0, 0.0))]
_TSM, _TSM_KEYS = timed([(f, k, tsm_pose(*v)) for f, k, v in TSM_KEYS], 86)
mv('ex-towel-superman', _TSM,
   ('Bauchlage auf der Matte, Arme gestreckt nach vorn, Hände 60 cm auseinander am gespannten Handtuch (80 cm), '
    '34 cm vor dem Kopf am Boden.',
    {'L': 'Abheben: Brust und Arme 10 cm vom Boden.',
     'P': 'Ziehen: Ellbogen beugen und ziehen nach unten hinten neben die Rippen; das Handtuch bleibt gespannt und '
          'geht über den Kopf hinter den Nacken (Hände neben den Schultern, 30 cm hoch).',
     'S': 'Strecken: im selben Bogen wieder nach vorn.',
     'E': 'Ablegen.'},
    'Becken und Beine am Boden.',
    'Kopf in den Nacken.'),
   seq_of(_TSM_KEYS),
   {'cam': [-2.0, -1.9, 1.00], 'target': [0.0, -0.30, 0.20], 'lens': 32},
   props=[G.matte((0.0, 0.0), laengs='y'),
          {'t': 'line', 'from': {'at': 'handL', 'off': [0.0, 0.0, 0.0]}, 'to': {'at': 'handR', 'off': [0.0, 0.0, 0.0]},
           'r': 0.03, 'color': '#E8E4DA'}],
   ground='floor',
   soll={'L': {'ellbogenR': (2, 3)}, 'P': {'griffR': (None, 30, 30)}})


# ---------- #2717 Schreibmaschinen-Klimmzüge ----------
# Obergriff, Handmitten 110 cm. Hoch (Brust an die Stange, Schultergelenke 218 cm, 10 cm hinter der Stange), dann auf
# Stangenhöhe zur rechten Hand gleiten, bis der linke Arm fast gestreckt ist, hinüber nach links, zurück zur Mitte,
# absenken.
TW_GRIPS = grips_bar(1.10)
TW_Z0 = dead_hang_z(TW_GRIPS)
TW_SIDE = 0.20
TW_POLES = {'L': [1.0, 0.1, -0.4], 'R': [-1.0, 0.1, -0.4]}


def tw_pose(x, e):
    e = round(e, 4)
    return hang((round(x, 4), 0.10 * e, TW_Z0 + (2.18 - TW_Z0) * e), TW_GRIPS, TW_POLES)


def tw_poses():
    def ease(t):
        return 0.5 - 0.5 * math.cos(math.pi * t)
    keys = [(f, 'A' if f == 0 else 'U%d' % f, tw_pose(0.0, ease(f / 29))) for f in range(0, 29, 6)]
    keys.append((29, 'O', tw_pose(0.0, 1.0)))
    keys += [(29 + f, 'R%d' % (29 + f), tw_pose(-TW_SIDE * ease(f / 24), 1.0)) for f in (8, 16)]
    keys.append((53, 'R', tw_pose(-TW_SIDE, 1.0)))
    keys += [(53 + f, 'L%d' % (53 + f), tw_pose(-TW_SIDE + 2 * TW_SIDE * ease(f / 46), 1.0)) for f in (9, 18, 27, 36)]
    keys.append((99, 'L', tw_pose(TW_SIDE, 1.0)))
    keys.append((105, 'M105', tw_pose(TW_SIDE * 0.5, 1.0)))
    keys.append((111, 'M', tw_pose(0.0, 1.0)))
    keys += [(111 + f, 'D%d' % (111 + f), tw_pose(0.0, ease(1 - f / 33))) for f in (8, 16, 24)]
    keys.append((144, 'E', tw_pose(0.0, 0.0)))
    return timed(keys, 144)


_TW, _TW_KEYS = tw_poses()
mv('ex-typewriter-pull-ups', _TW,
   ('Toter Hang an der Klimmzugstange, Obergriff, Handmitten 110 cm; Schultergelenke 178 cm.',
    {'O': 'Hoch: beide Arme beugen, Brust an die Stange (Schultergelenke 218 cm).',
     'R': 'Nach rechts: rechter Ellbogen beugt weiter, linker Arm streckt sich; der Körper gleitet 20 cm nach rechts.',
     'L': 'Nach links: 40 cm hinüber, bis der rechte Arm gestreckt ist.',
     'M': 'Zur Mitte.',
     'E': 'Absenken.'},
    'Höhe bleibt beim Gleiten; Beine ruhig.',
    'Absinken beim Gleiten.'),
   seq_of(_TW_KEYS),
   {'cam': [-0.4, -4.0, 1.80], 'target': [0.0, 0.0, 1.75], 'lens': 34},
   props=G.klimmzugstange(0.0, breit=1.40),
   soll={'A': {'ellbogenR': (2, 3), 'schulterR': (None, None, 178)},
         'O': {'schulterR': (None, None, 218)}, 'R': {'ellbogenL': (2, 3), 'schulterR': (-37, None, 218)},
         'L': {'ellbogenR': (2, 3)}})


# ---------- #2718 Latziehen im Untergriff, 30° zurück ----------
# Untergriff, Handmitten 35 cm, Oberkörper 30° zurück; Zug an die untere Brust, Ellbogen nach unten hinten; 1 s halten.
_UCP_at, UCP_TOP, UCP_S = lz_moves(-30.0, 0.175, (0.16, 0.92), lambda sx: [sx * 0.3, -0.6, -1.0], 'unter')
_UCP, _UCP_KEYS = _updown(_UCP_at, 31, 24, 41)
mv('ex-underhand-cable-pulldowns', _UCP,
   ('Latzugstation, Sitz 48 cm, Oberschenkel unter den Rollen; Oberkörper 30° zurück, Brust raus; Untergriff an der '
    'Latzugstange, Handmitten 35 cm, Arme gestreckt (Stange 163 cm).',
    {'O': 'Ziehen: Ellbogen nach unten hinten; Stange an die untere Brust (92 cm).',
     'O2': 'Halten.',
     'D63': 'Zurück, bis die Arme gestreckt sind.'},
    'Oberkörper bleibt bei 30°.',
    'Mit dem Oberkörper wippen.'),
   seq_of(_UCP_KEYS),
   {'cam': [-3.2, -0.30, 1.40], 'target': [0.0, -0.10, 1.20], 'lens': 32},
   props=lz_props(_UCP['A'], saeule=0.80),
   soll={'A': {'ellbogenR': (2, 3), 'rumpf': (-30, 3), 'griffR': (None, None, 163)},
         'O': {'griffR': (None, None, 92)}})


# ---------- #2719 Einarmiger Kabel-Pulldown quer vor dem Körper ----------
# Stand, Fersen 30 cm; Kabelturm rechts (Rolle 220 cm, 65 cm vor der Person, damit das Seil vor der Brust läuft),
# rechte Schulter 60 cm vom Turm. Linker Arm gestreckt quer nach rechts oben (Griff 195 cm), schwenkt diagonal vor dem
# Körper (Bogen nach vorn) nach links unten neben die linke Hüfte (85 cm). Einhandgriff.
UXB_BODY = CX['stand'](0.0, {'L': (0.15, 0.0), 'R': (-0.15, 0.0)}, 5.0)
UXB_S = joint(UXB_BODY, 'upperarmL')
UXB_ROLLE = [round(joint(UXB_BODY, 'upperarmR')[0] - 0.60, 4), -0.65, 2.20]
UXB_L = CA['_arm_len']('L') - 1e-4


def _unit(v):
    n = math.sqrt(sum(c * c for c in v))
    return [c / n for c in v]


def uxb_dirs():
    S = UXB_S
    dz = 1.95 - S[2]
    h = math.sqrt(UXB_L ** 2 - dz * dz)
    a = [-h * 0.96, -h * 0.28, dz]
    dz1 = 0.85 - S[2]
    b = [math.sqrt(UXB_L ** 2 - dz1 * dz1 - 0.03 ** 2), -0.03, dz1]
    return _unit(a), _unit([-0.15, -1.0, -0.05]), _unit(b)


def uxb_pose(e):
    e = round(e, 4)
    a, c, b = uxb_dirs()
    d = _unit(_bez(a, c, b, e))
    g = [UXB_S[i] + UXB_L * d[i] for i in range(3)]
    p = CA['arm_exact'](UXB_BODY, 'L', g, [1.0, 0.6, -0.3])
    p = CA['arm_exact'](p, 'R', [joint(p, 'thighR')[0] - 0.08, joint(p, 'thighR')[1] - 0.02, 0.88], [-1.0, 0.3, 0.0])
    return palm(p, 'L', [-1.0, 0.0, 0.0])


_UXB, _UXB_KEYS = _updown(uxb_pose, 29, 7, 46)
mv('ex-unilateral-cross-body-cable-pull-down', _UXB,
   ('Stand, Fersen 30 cm; Kabelturm rechts (Rolle 220 cm, 65 cm vor der Person), rechte Schulter 60 cm vom Turm; '
    'Einhandgriff in der linken Hand, Arm gestreckt quer nach rechts oben (Griff 195 cm); rechte Hand an der Hüfte.',
    {'O': 'Ziehen: der gestreckte linke Arm schwenkt diagonal vor dem Körper nach links unten bis neben die linke '
          'Hüfte (85 cm).',
     'O2': 'Unten kurz.',
     'D45': 'Zurück im selben Bogen.'},
    'Rumpf aufrecht, dreht nicht.',
    'Ellbogen beugen; Rumpf dreht mit.'),
   seq_of(_UXB_KEYS),
   {'cam': [0.4, -3.8, 1.40], 'target': [0.0, 0.0, 1.35], 'lens': 32},
   props=G.mit_seil(G.kabelturm(UXB_ROLLE, 'rechts', 'handL', last=2),
                    round(math.dist(UXB_ROLLE, [c / 100 * (-1 if i == 1 else 1) for i, c in
                                                enumerate(CX['griff_punkt'](_UXB['A'], 'L'))]), 4))
   + [CX['d_griff']('L')],
   soll={'A': {'ellbogenL': (2, 3), 'griffL': (None, None, 195)}, 'O': {'griffL': (None, None, 85)}})


# ---------- #2720 Latziehen mit V-Griff ----------
# Oberkörper 30° zurück; V-Griff (Neutralgriffe 15 cm) an der oberen Rolle; Zug nah am Körper bis 5 cm vor das
# Brustbein. Pose-Punkt LB = Öse des V-Griffs, 13 cm von der Griffmitte Richtung Rolle. Die Griffe liegen quer zum Seil,
# vorn 20° tiefer.
_VBP_base, VBP_TOP, VBP_S = lz_moves(-30.0, 0.075, (0.16, 0.95), lambda sx: [sx * 0.3, -0.6, -1.0], 'neutral')


def _VBP_at(e):
    p = _VBP_base(e)
    m = [p['LBx'], p['LBy'], p['LBz']]
    d = _unit([0.0 - m[0], LZ_VORN - m[1], 2.25 - m[2]])
    return dict(p, LBx=m[0] + 0.13 * d[0], LBy=m[1] + 0.13 * d[1], LBz=m[2] + 0.13 * d[2])


def vbp_griff():
    y, z = 0.07 * math.cos(math.radians(20.0)), 0.07 * math.sin(math.radians(20.0))
    out = [{'t': 'ball', 'r': 0.02, 'pt': 'LB', 'color': '#8C93A0'}]
    for h in ('handL', 'handR'):
        vorn, hinten = {'at': h, 'off': [0.0, -y, -z]}, {'at': h, 'off': [0.0, y, z]}
        out.append({'t': 'line', 'from': vorn, 'to': hinten, 'r': 0.016, 'color': '#2A2E37'})
        out += [{'t': 'line', 'from': e, 'to': 'p:LB', 'r': 0.008, 'color': '#8C93A0', 'metal': 0.8}
                for e in (vorn, hinten)]
    return out


_VBP, _VBP_KEYS = _updown(_VBP_at, 31, 24, 41)
mv('ex-v-bar-pulldown', _VBP,
   ('Latzugstation, Sitz 48 cm, Oberschenkel unter den Rollen; Oberkörper 30° zurück; beide Hände am V-Griff '
    '(Neutralgriffe 15 cm auseinander), Arme gestreckt (Griff 162 cm).',
    {'O': 'Ziehen: Ellbogen nach unten hinten nah am Körper; Griff 5 cm vor das Brustbein (95 cm).',
     'O2': 'Halten.',
     'D63': 'Zurück, bis die Arme gestreckt sind.'},
    'Oberkörper bleibt bei 30°.',
    'Mit dem Oberkörper wippen.'),
   seq_of(_VBP_KEYS),
   {'cam': [-3.2, -0.30, 1.40], 'target': [0.0, -0.10, 1.20], 'lens': 32},
   props=lz_props(_VBP['A'], aufsatz=vbp_griff(), saeule=0.80),
   soll={'A': {'ellbogenR': (2, 3), 'rumpf': (-30, 3), 'griffR': (None, None, 162)},
         'O': {'griffR': (None, None, 95)}})


# ---------- #2721 Klimmzug am V-Griff ----------
# V-Griff mittig über die Stange gelegt, Griffe (längs, 15 cm auseinander) 12 cm unter der Stange; Neutralgriff,
# Knie 90°, Füße gekreuzt (png_legs), Oberkörper 20° zurück. Oben ist die Brust 5 cm vor den Griffen, der Kopf geht
# hinter der Stange vorbei.
VPU_Z = BAR - 0.12
VPU_GRIPS = {'L': (0.075, 0.0, VPU_Z), 'R': (-0.075, 0.0, VPU_Z)}
VPU_POLES = {'L': [0.4, -1.0, -0.4], 'R': [-0.4, -1.0, -0.4]}
VPU_Z0 = dead_hang_z(VPU_GRIPS, legs=png_legs, lean=-20.0, poles=VPU_POLES)


def vpu_at(e):
    e = round(e, 4)
    return hang((0.0, 0.14 * e, VPU_Z0 + (2.05 - VPU_Z0) * e), VPU_GRIPS, VPU_POLES, lean=-20.0, legs=png_legs,
                grip='neutral')


def vpu_props():
    out = G.klimmzugstange(0.0)
    for sx in (-1, 1):
        x = sx * 0.075
        out.append(G.rohr([x, -0.07, VPU_Z], [x, 0.07, VPU_Z], 0.016, '#2A2E37'))
        out.append(G.rohr([x, 0.0, VPU_Z], [0.0, 0.0, BAR + 0.02], 0.012, G.METALL, 0.8))
    return out
_VPU, _VPU_KEYS = _updown(vpu_at, 34, 10, 43)
mv('ex-v-bar-pullup', _VPU,
   ('V-Griff mittig über die Klimmzugstange gelegt, Griffe 12 cm unter der Stange; beide Hände am V-Griff '
    '(Neutralgriff, 15 cm auseinander), Arme gestreckt, Schultergelenke 151 cm; Knie 90°, Füße gekreuzt; Oberkörper 20° '
    'zurück, Brust raus.',
    {'O': 'Zug: Ellbogen beugen nah am Körper; die Brust kommt bis 5 cm an die Griffe, der Kopf geht hinter der Stange '
          'vorbei (Schultergelenke 205 cm).',
     'O2': 'Oben kurz.',
     'D53': 'Absenken, bis die Arme gestreckt sind.'},
    'Oberkörper 20° zurück, Beine ruhig.',
    'Schwung.'),
   seq_of(_VPU_KEYS),
   {'cam': [-3.3, -1.5, 1.80], 'target': [0.0, 0.0, 1.70], 'lens': 32},
   props=vpu_props(),
   soll={'A': {'ellbogenR': (2, 3), 'schulterR': (None, None, 151), 'rumpf': (-19, 3)},
         'O': {'schulterR': (None, -14, 205)}})


# ---------- #2722 Klimmzug mit Zusatzgewicht ----------
# Obergriff 55 cm, Oberkörper 20° zurück, Knie 30° (Beine leicht geöffnet, damit die Scheibe frei hängt). Gewichtsgürtel
# um die Hüfte, Kette zu einer 20-kg-Scheibe (Ø 45 cm), deren Mitte 45 cm unter dem Becken zwischen den Knien hängt
# (Pose-Punkte BL, BR Gürtel vorn seitlich, PW Scheibenmitte).
WPU_GRIPS = grips_bar(0.55)


def wpu_legs(p):
    for sd, sx in (('L', 1), ('R', -1)):
        p['thigh' + sd] = dir_to('thigh' + sd, [sx * 0.12, 0.0, -1.0])
        p['shin' + sd] = dir_to('shin' + sd, [sx * 0.10, math.sin(math.radians(30)), -math.cos(math.radians(30))])
        p['foot' + sd] = dir_to('foot' + sd, [0.0, -0.3, -1.0])
    return p


WPU_POLES = {'L': [1.0, 0.1, -0.4], 'R': [-1.0, 0.1, -0.4]}
WPU_Z0 = dead_hang_z(WPU_GRIPS, legs=wpu_legs, lean=-20.0, poles=WPU_POLES)


def wpu_at(e):
    e = round(e, 4)
    p = hang((0.0, PU_BACK * e, WPU_Z0 + (PU_TOP - WPU_Z0) * e), WPU_GRIPS, WPU_POLES, lean=-20.0, legs=wpu_legs)
    hl, hr = joint(p, 'thighL'), joint(p, 'thighR')
    m = [(hl[i] + hr[i]) / 2 for i in range(3)]
    return dict(p, BLx=hl[0] + 0.06, BLy=hl[1] - 0.09, BLz=hl[2] + 0.07,
                BRx=hr[0] - 0.06, BRy=hr[1] - 0.09, BRz=hr[2] + 0.07,
                PWx=0.0, PWy=m[1] - 0.10, PWz=m[2] - 0.45)


def wpu_props():
    out = G.klimmzugstange(0.0)
    out.append({'t': 'line', 'from': 'p:BL', 'to': 'p:BR', 'r': 0.03, 'color': '#2A2E37'})
    for b in ('BL', 'BR'):
        out.append({'t': 'line', 'from': 'p:' + b, 'to': {'at': 'p:PW', 'off': [0.0, 0.0, 0.03]}, 'r': 0.006,
                    'color': G.METALL})
    out.append({'t': 'line', 'from': {'at': 'p:PW', 'off': [-0.015, 0.0, 0.0]},
                'to': {'at': 'p:PW', 'off': [0.015, 0.0, 0.0]}, 'r': 0.225, 'color': '#24272F'})
    return out
_WPU, _WPU_KEYS = _updown(wpu_at, 38, 10, 48)
mv('ex-weighted-pull-ups', _WPU,
   ('Toter Hang, Obergriff 55 cm; Gewichtsgürtel mit 20-kg-Scheibe an der Kette, die Scheibe hängt zwischen den '
    'Knien (Mitte 45 cm unter dem Becken, 69 cm hoch); Oberkörper 20° zurück, Brust raus; Knie 30° gebeugt.',
    {'O': 'Zug: Ellbogen nach unten hinten, Schultergelenke 163 → 214 cm; Brust zur Stange, Kinn darüber; die Scheibe '
          'steigt mit (119 cm).',
     'O2': 'Oben kurz.',
     'D58': 'Absenken, bis die Arme gestreckt sind.'},
    'Scheibe pendelt nicht, Beine ruhig.',
    'Schwung aus den Beinen.'),
   seq_of(_WPU_KEYS),
   {'cam': [-3.3, -1.5, 1.70], 'target': [0.0, -0.05, 1.45], 'lens': 32},
   props=wpu_props(),
   soll={'A': {'ellbogenR': (2, 3), 'schulterR': (None, None, 163), 'knieR': (30, 3)},
         'O': {'schulterR': (None, -14, 214)}})


# ---------- #2723 Überzug mit weitem Griff auf der Negativbank ----------
# Negativbank −15° mit Beinrollen (chest_fly.dd_base, Unterschenkel eingehakt); Langhantel (leicht) im Obergriff,
# Handmitten 75 cm; Arme gestreckt senkrecht über der Brust → im Viertelkreis nach hinten bis waagrecht (Stange auf
# Höhe der Schultergelenke hinter dem Kopf).
WDP_BASE = CX['lying'](-15, CX['DD_PIVOT'], feet='hook')
WDP_GX = 0.375


def wdp_pose(e):
    t = math.radians(90.0 * round(e, 4))
    p = WDP_BASE
    pts = []
    for sd, sx in (('L', 1), ('R', -1)):
        S = joint(p, 'upperarm' + sd)
        r = math.sqrt((CA['_arm_len'](sd) - 1e-4) ** 2 - (WDP_GX - abs(S[0])) ** 2)
        g = [sx * WDP_GX, S[1] + r * math.sin(t), S[2] + r * math.cos(t)]
        p = CA['arm_exact'](p, sd, g, [sx * 1.0, -0.3, 0.0])
        pts.append(g)
    p = palms(p, (0.0, -math.cos(t), math.sin(t)))
    return dict(p, BBx=0.0, BBy=(pts[0][1] + pts[1][1]) / 2, BBz=(pts[0][2] + pts[1][2]) / 2)


def wdp_props():
    a = joint(WDP_BASE, 'footR')
    return (G.hantelbank(-15, 0.0, CX['DD_PIVOT'], rollen=(a[1] - 0.075, a[2] + 0.07))
            + G.langhantel('BB', scheibe=(0.115, 0.02, '#24272F')))


_WDP, _WDP_KEYS = _updown(wdp_pose, 43, 10, 43)
mv('ex-wide-grip-decline-barbell-pullover', _WDP,
   ('Negativbank −15°, Rückenlage, Kopf unten, Unterschenkel hinter den Beinrollen (Knie 90°); leichte Langhantel im '
    'Obergriff, Handmitten 75 cm; Arme gestreckt senkrecht über der Brust.',
    {'O': 'Senken: die Schulter beugt, die gestreckten Arme schwenken nach hinten bis waagrecht (Stange auf Höhe der '
          'Schultergelenke, 57 cm hinter ihnen, über dem Kopf).',
     'O2': 'Unten kurz.',
     'D62': 'Zurück im selben Viertelkreis.'},
    'Arme gestreckt, Rücken und Becken auf der Bank.',
    'Ellbogen beugen; Hohlkreuz.'),
   seq_of(_WDP_KEYS),
   {'cam': [-3.4, 0.50, 0.90], 'target': [0.0, 0.55, 0.50], 'lens': 32},
   props=wdp_props(), ground='none',
   soll={'A': {'ellbogenR': (2, 3), 'griffR': (None, -60, 96)},
         'O': {'ellbogenR': (2, 3), 'griffR': (None, -117, 39)}})


# ---------- #2724 Klimmzug mit weitem Griff ----------
# Wie #2701 (pul_*), Handmitten 80 cm: Schulterblätter nach unten (Rumpf steigt, Schultergelenke bleiben), dann Zug
# bis 214 cm, Ellbogen seitlich nach unten.
WGP_GRIPS = grips_bar(0.80)
WGP_POLES = {'L': [1.0, 0.0, -0.3], 'R': [-1.0, 0.0, -0.3]}


def wgp_pose(sh, up):
    from ablauf_lib import body
    p = body((0.0, 0.0, 1.0), 0.0)
    if up:
        p = shrug(p, 0.04 * up)
    m = _sh_mid(p)
    p = dict(p, dx=p['dx'] + sh[0] - m[0], dy=p['dy'] + sh[1] - m[1], dz=p['dz'] + sh[2] - m[2])
    for sd in 'LR':
        p = CA['arm_exact'](p, sd, list(WGP_GRIPS[sd]), WGP_POLES[sd])
    return palms(p, GRIP_WANT['ober']['L'], GRIP_WANT['ober']['R'])


WGP_Z0 = 1.6752                  # _bis: Ellbogen 3° im toten Hang


def wgp_at(e):
    e = round(e, 4)
    return wgp_pose((0.0, 0.12 * e, WGP_Z0 + (PU_TOP - WGP_Z0) * e), 0.0)


def wgp_poses():
    keys = [(0, 'A', wgp_pose((0.0, 0.0, WGP_Z0), 1.0)), (7, 'S', wgp_at(0.0))]
    for f in (12, 17, 22, 27):
        keys.append((f, 'U%d' % f, wgp_at(0.5 - 0.5 * math.cos(math.pi * (f - 7) / 26))))
    top = wgp_at(1.0)
    keys += [(33, 'O', top), (40, 'O2', top)]
    for f in (48, 56, 64, 72):
        keys.append((f, 'D%d' % f, wgp_at(0.5 + 0.5 * math.cos(math.pi * (f - 40) / 41))))
    keys += [(81, 'S2', keys[1][2]), (86, 'A2', keys[0][2])]
    return timed(keys, 86)


_WGP, _WGP_KEYS = wgp_poses()
mv('ex-wide-grip-pull-up', _WGP,
   ('Toter Hang an der Klimmzugstange, Obergriff, Handmitten 80 cm, Arme in V-Form; Schultergelenke 167 cm; Beine '
    'gestreckt.',
    {'S': 'Schulterblätter nach unten: die Schultergelenke bleiben, der Rumpf steigt 4 cm.',
     'O': 'Zug: Ellbogen seitlich nach unten in der Körperebene; Schultergelenke 167 → 214 cm, Kinn über der Stange.',
     'O2': 'Oben kurz.',
     'D48': 'Absenken bis zur vollen Streckung …',
     'A2': '… Schultern lösen.'},
    'Beine gestreckt, kein Schwung.',
    'Kippen; halbe Wiederholungen.'),
   seq_of(_WGP_KEYS),
   {'cam': [-0.4, -3.8, 1.70], 'target': [0.0, 0.0, 1.60], 'lens': 32},
   props=G.klimmzugstange(0.0),
   soll={'A': {'schulterR': (None, None, 167)}, 'S': {'schulterR': (None, None, 167)},
         'O': {'schulterR': (None, -12, 214)}})


# ---------- #2725 Latziehen hinter den Nacken, weiter Griff ----------
# Sitz wie lz_*, Oberkörper senkrecht, Kopf 20° vorgeneigt; Obergriff, Handmitten 90 cm. Stange von gestreckten Armen
# senkrecht über den Schultern hinter dem Kopf nach unten bis an den siebten Halswirbel; Ellbogen unter den Händen.
BTN_BODY = dict(lz_body(0.0), neck=8.0, head=12.0)
BTN_S = _sh_mid(BTN_BODY)
BTN_GX = 0.45


def btn_top():
    S = joint(BTN_BODY, 'upperarmL')
    L = CA['_arm_len']('L') - 1e-4
    y = BTN_S[1] + 0.12
    return [0.0, y, S[2] + math.sqrt(L * L - (BTN_GX - S[0]) ** 2 - (y - S[1]) ** 2)]


BTN_TOP = btn_top()
BTN_END = [0.0, BTN_S[1] + 0.09, 1.18]


def btn_pose(e):
    e = round(e, 4)
    bar = [0.0, BTN_TOP[1] + (BTN_END[1] - BTN_TOP[1]) * e * e, BTN_TOP[2] + (BTN_END[2] - BTN_TOP[2]) * e]
    return lz_set(BTN_BODY, bar, BTN_GX, lambda sx: [sx * 1.0, 0.1, -1.0])


_BTN, _BTN_KEYS = _updown(btn_pose, 31, 7, 48)
mv('ex-wide-grip-pulldown-behind-the-neck', _BTN,
   ('Latzugstation, Sitz 48 cm, Oberschenkel unter den Rollen; Oberkörper senkrecht, Kopf 20° vorgeneigt; Obergriff, '
    'Handmitten 90 cm, Arme gestreckt, Stange über den Schultern hinter dem Kopf (160 cm).',
    {'O': 'Ziehen: Ellbogen nach unten unter die Hände; Stange hinter dem Kopf bis an den siebten Halswirbel (118 cm).',
     'O2': 'Unten kurz.',
     'D48': 'Zurück, bis die Arme gestreckt sind.'},
    'Oberkörper senkrecht, Kopf vorgeneigt.',
    'Stange in den Nacken schlagen.'),
   seq_of(_BTN_KEYS),
   {'cam': [-2.2, 2.6, 1.60], 'target': [0.0, 0.0, 1.25], 'lens': 32},
   props=lz_props(_BTN['A'], saeule=0.60),
   soll={'A': {'ellbogenR': (2, 3), 'rumpf': (0, 3), 'griffR': (None, None, 160)},
         'O': {'griffR': (None, None, 118)}})


# ---------- #2726 Latziehen mit weitem Griff ----------
_WGL_at, WGL_TOP, WGL_S = lz_moves(-15.0, 0.475, (0.10, 1.15), lambda sx: [sx * 1.0, 0.1, -1.0])
_WGL, _WGL_KEYS = _updown(_WGL_at, 31, 7, 48)
mv('ex-wide-grip-pulldown', _WGL,
   ('Latzugstation, Sitz 48 cm, Oberschenkel unter den Rollen; Oberkörper 15° zurück; Obergriff ganz außen an den '
    'gekröpften Enden (Handmitten 95 cm), Arme gestreckt, Stange 158 cm.',
    {'O': 'Ziehen: Ellbogen in der Seitenebene nach unten; Stange senkrecht bis vor die obere Brust (115 cm).',
     'O2': 'Unten kurz.',
     'D48': 'Zurück bis zur vollen Streckung.'},
    'Oberkörper 15° zurück, Beine.',
    'Schwung; Stange hinter den Kopf.'),
   seq_of(_WGL_KEYS),
   {'cam': [-1.7, -3.0, 1.40], 'target': [0.0, -0.10, 1.25], 'lens': 32},
   props=lz_props(_WGL['A'], saeule=0.60),
   soll={'A': {'ellbogenR': (2, 3), 'rumpf': (-15, 3), 'griffR': (None, None, 158)},
         'O': {'griffR': (None, None, 115), 'ellbogenR': (113, 4)}})


# ---------- #2727 Klimmzug hinter den Nacken, weiter Griff ----------
# Handmitten 90 cm, Kopf 30° vorgeneigt; der Körper steigt, die Schultergelenke kommen 11–12 cm vor die Stange,
# die Stange kommt hinter den Nacken.
RPU_GRIPS = grips_bar(0.90)


def rpu_pose(sh, up, head=0.0):
    from ablauf_lib import body
    p = dict(body((0.0, 0.0, 1.0), 0.0), neck=0.6 * head, head=0.4 * head)
    if up:
        p = shrug(p, 0.04 * up)
    m = _sh_mid(p)
    p = dict(p, dx=p['dx'] + sh[0] - m[0], dy=p['dy'] + sh[1] - m[1], dz=p['dz'] + sh[2] - m[2])
    for sd in 'LR':
        p = CA['arm_exact'](p, sd, list(RPU_GRIPS[sd]), WGP_POLES[sd])
    return palms(p, GRIP_WANT['ober']['L'], GRIP_WANT['ober']['R'])


RPU_Z0 = 1.668
RPU_Y = 0.11
RPU_HEAD = 30.0


def rpu_at(e):
    e = round(e, 4)
    y = RPU_Y * math.sin(math.pi / 2 * e) + 0.04 * math.sin(math.pi * e)   # Kopf früh vor die Stange
    return rpu_pose((0.0, -y, RPU_Z0 + (2.12 - RPU_Z0) * e), 0.0, RPU_HEAD)


def rpu_poses():
    keys = [(0, 'A', rpu_pose((0.0, 0.0, RPU_Z0), 1.0, RPU_HEAD)), (6, 'S', rpu_at(0.0))]
    for f in (12, 18, 24, 30):
        keys.append((f, 'U%d' % f, rpu_at(0.5 - 0.5 * math.cos(math.pi * (f - 6) / 30))))
    top = rpu_at(1.0)
    keys += [(36, 'O', top), (43, 'O2', top)]
    for f in (52, 61, 70, 79):
        keys.append((f, 'D%d' % f, rpu_at(0.5 + 0.5 * math.cos(math.pi * (f - 43) / 45))))
    keys += [(88, 'S2', keys[1][2]), (91, 'A2', keys[0][2])]
    return timed(keys, 91)


_RPU, _RPU_KEYS = rpu_poses()
mv('ex-wide-grip-rear-pull-up', _RPU,
   ('Toter Hang an der Klimmzugstange, Obergriff, Handmitten 90 cm; Oberkörper senkrecht, Kopf 30° vorgeneigt; '
    'Schultergelenke 167 cm.',
    {'S': 'Schulterblätter nach unten, der Rumpf steigt 4 cm.',
     'O': 'Zug: Ellbogen gerade nach unten unter die Hände; der Körper steigt senkrecht vor der Stange, die Stange kommt '
          'hinter den Nacken (Schultergelenke 212 cm, 11 cm vor der Stange; auf halbem Weg 12 cm, damit der Kopf vorbeikommt).',
     'O2': 'Oben kurz.',
     'D52': 'Absenken bis zur vollen Streckung …',
     'A2': '… Schultern lösen.'},
    'Kopf vorgeneigt, Beine gestreckt.',
    'Nacken an die Stange schlagen.'),
   seq_of(_RPU_KEYS),
   {'cam': [-2.6, 2.4, 1.90], 'target': [0.0, 0.0, 1.75], 'lens': 32},
   props=G.klimmzugstange(0.0),
   soll={'A': {'schulterR': (None, None, 167)},
         'O': {'schulterR': (None, 11, 212)}})


# ---------- Hände (haende.py) ----------
for _m in M.values():                                # Trizepsseil: die Enden stehen 6 cm unter der Faust hervor
    for _q in _m['props']:
        if _q.get('from') == 'p:RC' and _q.get('to') in ('handL', 'handR'):
            _q['ueber'] = 0.06
M['a-london-bridges']['fang'] = 0.12                 # Hand über Hand am schwingenden Seil
for _k in ('fingerboard-20-mm-edge', 'pullup-on-fingerboard'):
    M['a-' + _k]['auflage'] = {'y': -0.01, 'z': FB_EDGE + 0.03}
M['a-sloper-hanging']['auflage'] = {'r': 0.08, 'neigung': 40.0}


# ---------- Fluss ----------
for _m in M.values():
    _m['fluss'] = True                            # ohne Halt durch die Zwischenposen (render.py)


# ---------- Sohle ----------
# Die Abläufe setzen das Sprunggelenk 8,8 cm über die Sohle, am Modell sind es 4,5 cm: Ohne Ausgleich schweben Füße, die
# auf dem Boden stehen. Im Hang, auf Zehenspitzen und auf den Knien bleibt der Fuß, wie er ist.
SOLE = 0.043
LEGS = ('thighL', 'thighR', 'shinL', 'shinR', 'footL', 'footR')


def feet_down(m):
    """Sitz an der Maschine: Füße flach auf den Boden (Sprunggelenk 8,8 cm), das Becken bleibt, die Knie sinken."""
    for k, p in m['poses'].items():
        for sd in 'LR':
            a = joint(p, 'foot' + sd)
            p = ankle_to(p, sd, [a[0], a[1], 0.088], near=p)
        m['poses'][k] = p
    # Knierollen folgen dem Oberschenkel (dort 3,5 cm tiefer)
    rollen = [q for q in m['props'] if q['t'] == 'line' and q.get('r') == 0.06 and isinstance(q['from'], list)
              and abs(q['from'][0]) < 0.22 and 0.6 < q['from'][2] < 0.8 and q['from'][2] == q['to'][2]]
    for z in {q['from'][2] for q in rollen}:
        for q in m['props']:
            if q['t'] == 'line' and isinstance(q['from'], list) and isinstance(q['to'], list) and abs(q['from'][0]) < 0.22:
                for e in ('from', 'to'):
                    if q[e][2] == z:
                        q[e] = [q[e][0], q[e][1], round(z - 0.035, 4)]


def legs_untwisted(m):
    """Beine ohne Drehung um die eigene Achse (gleiche Richtungen): Sohle flach statt auf der Außenkante."""
    for k, p in m['poses'].items():
        p = feet_on_floor(p, ROOT0)                  # wie bauen.py, damit dort nichts mehr zu heben ist
        r = fk(p, ROOT0)
        m['poses'][k] = dict(p, **{n: dir_to(n, [r[n][1][i] - r[n][0][i] for i in range(3)]) for n in LEGS})


def sits(m):
    """Sitz mit hängenden Füßen: Sprunggelenke in allen Posen 13–18 cm hoch, Füße waagerecht unter den Knien."""
    for p in m['poses'].values():
        r = fk(p, ROOT0)
        for sd in 'LR':
            a, t, k = r['foot' + sd][0], r['foot' + sd][1], r['shin' + sd][0]
            if not (0.13 < a[2] < 0.18 and 0.01 < a[2] - t[2] < 0.04 and abs(a[1] - k[1]) < 0.12):
                return False
    return True


def stands(p, sd):
    r = fk(p, ROOT0)['foot' + sd]
    return r[0][2] < 0.095 and 0.05 < r[1][2] < 0.07


SITTING = [_k for _k, _m in M.items() if sits(_m)]
for _k in SITTING:
    feet_down(M[_k])
for _m in M.values():
    _sole = [SOLE if stands(next(iter(_m['poses'].values())), sd) else 0.0 for sd in 'LR']
    if any(_sole):
        if all(_sole):
            legs_untwisted(_m)
        _m['sole'] = SOLE if all(_sole) else _sole


# ---------- Bildausschnitt ----------
for _m in M.values():
    bildausschnitt(_m)


# ---------- Drehung der Arme ----------
DB_HAENDE = {'a-' + _k for _k in ('bent-arm-dumbbell-pullover', 'cross-bench-dumbbell-pullovers', 'pullover',
                                  'straight-arm-dumbbell-pullover')}


def _beugeseite(namen, dirs, beug, n):
    """Richtung, in die der Ellbogen beugt; bei fast gestrecktem Arm (bis 15°) zwischen den gebeugten Posen davor und
    danach überblendet, sonst dreht der Oberarm beim Wechsel ruckartig."""
    def seite(k):
        u, f = dirs[k][:2]
        return AD._mit(u, dirs[n][0], AD._norm(f - (f @ u) * u))
    z, i = len(namen), namen.index(n)
    if beug[n] > 15.0:
        return seite(n)
    vor = next(j for j in range(1, z + 1) if beug[namen[(i - j) % z]] > 15.0)
    nach = next(j for j in range(1, z + 1) if beug[namen[(i + j) % z]] > 15.0)
    return AD._norm(nach * seite(namen[(i - vor) % z]) + vor * seite(namen[(i + nach) % z]))


def oberarme(m):
    """Bizeps auf die Beugeseite des Ellbogens drehen, Unterarm halb zwischen Oberarm und Hand. Richtungen und Hände
    bleiben (die Griffart legt palm fest); bei durchgehend gestrecktem Arm steht der Unterarm in Mittelstellung."""
    namen = AD._reihe(m)
    neu = {n: dict(p) for n, p in m['poses'].items()}
    for sd in 'LR':
        sg = 1 if sd == 'R' else -1
        _, dirs, vorn, beug = AD._ellbogen(m, sd, namen)
        beuge, dreh = {}, []
        for n in namen:
            u, f, h = dirs[n]
            hand = np.array(_matrix('hand' + sd, m['poses'][n].get('hand' + sd, 0.0))) @ AD.VORN
            if vorn is None:
                beuge[n] = AD._mit(f, u, AD._mit(h, f, AD._um(h, sg * 90.0, hand)))
            else:
                beuge[n] = _beugeseite(namen, dirs, beug, n)
            ruhe = AD._mit(f, h, AD._mit(u, f, beuge[n]))
            w = -sg * AD._winkel(ruhe, hand, h)                     # Pronation: 0 Unter-, 90 Neutral-, 180 Obergriff
            dreh.append(w + 360.0 * round(((dreh[-1] if dreh else 90.0) - w) / 360.0))
        mitte = 360.0 * round((90.0 - sum(dreh) / len(dreh)) / 360.0)
        for n, w in zip(namen, dreh):
            u, f, _h = dirs[n]
            neu[n]['upperarm' + sd] = AD._lage('upperarm' + sd, u, beuge[n])
            neu[n]['forearm' + sd] = AD._lage('forearm' + sd, f, AD._um(f, -sg * (w + mitte) / 2, AD._mit(u, f, beuge[n])))
    m['poses'] = neu


for _k, _m in M.items():
    if _k not in DB_HAENDE:                              # db_haende hat die Arme schon gedreht
        oberarme(_m)
