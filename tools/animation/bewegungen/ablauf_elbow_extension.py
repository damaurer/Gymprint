"""Neubau nach den Bewegungsabläufen (Epic #1861), Muster elbow_extension (Ellbogen strecken, Trizeps, ab #2728).
Helfer anderer Ablauf-Module kommen über _load (nur Funktionen und Konstanten, ohne deren Posen zu rechnen)."""
import math

import geraete as G
from armdrehung import arme_drehen, sz_griff, unter_scheibe
from bildausschnitt import bildausschnitt
from ablauf_lib import ROOT0, ankle_to, dir_to, joint, on, rest_of, s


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


CX = _load('ablauf_chest_fly')
_stand_raw, _STAND = CX['stand'], {}


def _stand_memo(lean, feet, knee, hip_y=0.0, knee_leg='R'):
    k = (lean, tuple(sorted(feet.items())), knee, hip_y, knee_leg)
    if k not in _STAND:
        _STAND[k] = _stand_raw(lean, feet, knee, hip_y, knee_leg)
    return dict(_STAND[k])


CX['stand'] = _stand_memo
CA = _load('ablauf_carry')
CF = _load('ablauf_core_flexion')
timed, seq_of = CF['timed'], CF['seq_of']

M = {}
SPEC = {}
SOLL = {}


def mv(slug, poses, spec, seq, cam, props=(), ground='none', soll=None):
    mid = 'a-' + slug[3:]
    M[mid] = dict(cam, anchor=ROOT0, ground=ground, hold='none', props=list(props), poses=poses, seq=seq, slug=slug)
    SPEC[mid] = {'start': spec[0], 'pose': spec[1], 'ruhig': spec[2], 'boden': spec[3]}
    SOLL[mid] = soll or {}


def _updown(at, up, hold, down, hold0=0):
    """Schlüssel hin (Kosinus), halten, zurück: [(Bild, Name, Pose)] und Gesamtlänge; at(0) Anfang, at(1) Umkehrpunkt."""
    step_u, step_d = max(1, round(up / 5)), max(1, round(down / 5))
    keys = [(f, 'A' if f == 0 else 'U%d' % f, at(0.5 - 0.5 * math.cos(math.pi * f / up)))
            for f in range(0, up - step_u // 2, step_u)]
    keys.append((up, 'O', at(1.0)))
    if hold:
        keys.append((up + hold, 'O2', at(1.0)))
    t0 = up + hold
    keys += [(f, 'D%d' % f, at(0.5 + 0.5 * math.cos(math.pi * (f - t0) / down)))
             for f in range(t0 + step_d, t0 + down - step_d // 2, step_d)]
    if hold0:
        keys.append((t0 + down, 'Z', at(0.0)))
        return timed(keys, t0 + down + hold0)
    return timed(keys, t0 + down)


# ---------- Rückenlage auf der Flachbank (Skull Crusher) ----------
# Flachbank 44 cm, Kopf +y auf dem Polster, Gesäß 30 cm vom Fußende; Füße flach am Boden.
# Oberarm in Richtung u (Welt), Unterarm um den Ellbogenwinkel zum Kopf hin (+y) gebeugt, Hand in Verlängerung.
FB_TOP = 0.44
FB_MID = 0.31                      # Polstermitte (y): Fußende 30 cm hinter dem Gesäß, Kopf am anderen Ende auf dem Polster


FB_RUMPF, FB_LIFT, FB_NECK = -84.0, -0.004, 20.0


def bench_body(incline, pivot, extra, lift, neck, feet_y=0.45, feet_x=0.20):
    """Wie ablauf_chest_fly.lying(incline, pivot) mit Füßen am Boden, aber Rücken und Hinterkopf liegen auf dem
    Polster: Rumpflinie um extra Grad steiler als das Polster (die Brustwirbelsäule ist rund), Hüfte um lift senkrecht
    zum Polster verschoben, Hals und Kopf um neck zur Brust geneigt."""
    from ablauf_lib import ankle_to, body, turn
    a = math.radians(incline)
    off = CX['PAD_OFF'] + lift
    t2 = max(0.0, (0.09 - off * math.cos(a)) / math.sin(a)) if incline > 0 else 0.0
    hip = (0.0, pivot[0] - off * math.sin(a) + t2 * math.cos(a), pivot[1] + off * math.cos(a) + t2 * math.sin(a))
    lean = CX['lean_for'](-90.0 + incline + extra)
    p = body(hip, lean, head=lean)
    for side, sx in (('L', 1), ('R', -1)):
        p = ankle_to(p, side, [sx * feet_x, hip[1] - feet_y, 0.088], pole=(sx * 0.2, -1.0, 0.6))
        p['foot' + side] = dir_to('foot' + side, [0.0, -math.cos(math.radians(8.5)), -math.sin(math.radians(8.5))])
    return turn(p, ['neck', 'head'], neck, 'x')


def trunk_dirs(p):
    """Rumpfachse (Hüftmitte → Schultermitte) und Brustnormale (nach vorn aus der Brust) in Welt."""
    H = [(joint(p, 'thighL')[i] + joint(p, 'thighR')[i]) / 2 for i in range(3)]
    S = [(joint(p, 'upperarmL')[i] + joint(p, 'upperarmR')[i]) / 2 for i in range(3)]
    u = [S[i] - H[i] for i in range(3)]
    n = math.sqrt(sum(c * c for c in u))
    u = [c / n for c in u]
    return u, [0.0, -u[2], u[1]]                     # senkrecht zur Achse in der Mittelebene, aus der Brust


def fb_body():
    """Flachbank: Rücken und Hinterkopf liegen auf dem Polster (1 cm eingedrückt): Rumpflinie FB_RUMPF, angehoben um
    FB_LIFT, Hals und Kopf um FB_NECK zur Brust geneigt."""
    from ablauf_lib import body, turn
    p = CX['lying'](0, (0.0, FB_TOP), feet_y=0.45)
    q = body((0.0, 0.0, FB_TOP + CX['PAD_OFF'] + FB_LIFT), CX['lean_for'](FB_RUMPF), head=CX['lean_for'](FB_RUMPF))
    for k in ('thighL', 'thighR', 'shinL', 'shinR', 'footL', 'footR'):
        q[k] = p[k]
    return turn(q, ['neck', 'head'], FB_NECK, 'x')


def ext_arms(p, u, elbow, bend=(0.0, 1.0, 0.0), sides='LR', hand=None):
    """Beide (bzw. sides) Arme: Oberarm in Richtung u, Unterarm um elbow Grad Richtung bend gebeugt; u, bend gelten für
    rechts, links gespiegelt (x)."""
    for sd in sides:
        sx = 1 if sd == 'L' else -1
        uu = [sx * -u[0], u[1], u[2]] if sd == 'L' else list(u)
        bb = [sx * -bend[0], bend[1], bend[2]] if sd == 'L' else list(bend)
        p = CX['fly_upper'](p, sd, uu, elbow, bb, hand=hand)
    return p


def grip(p, sd='R'):
    """Griffmitte in Beschreibungs-cm (x, vorn, hoch)."""
    return CX['griff_punkt'](p, sd)


def world(c):
    """Beschreibungs-cm (x, vorn, hoch) → Welt (m, vorn = −y)."""
    return [c[0] / 100, -c[1] / 100, c[2] / 100]


# ---------- #2728 Skull Crusher mit Widerstandsband ----------
# Band (Loop, rot) um den T-Fuß der Bank unter dem Kopfende, zwei Stränge zu den Fäusten; Oberarme senkrecht,
# Ellbogen 110° → 0°: Hände 77 → 120 cm (Schultergelenke 59 cm; Beschreibung berichtigt, vorher 70 → 112).
BS_ANCHOR_Y = FB_MID + 0.50


def bs_pose(e):
    return ext_arms(fb_body(), (0.0, 0.0, 1.0), round(110.0 * (1 - e), 3))


def band_two(anchor_y, anchor_z=0.05, x=0.155):
    return [{'t': 'line', 'from': [sx * x, anchor_y, anchor_z], 'to': 'hand' + sd, 'band': True, 'r': 0.008}
            for sd, sx in (('L', 1), ('R', -1))]


_BS, _BS_KEYS = _updown(bs_pose, s(0.9), s(0.3), s(1.6))
mv('ex-band-skull-crusher', _BS,
   ('Rückenlage auf der Flachbank (44 cm), Kopf auf dem Polster, Füße flach am Boden; Widerstandsband (rot) um den Fuß '
    'der Bank unter dem Kopfende, Enden in den Fäusten; Oberarme senkrecht, Ellbogen 110°, Hände über der Stirn '
    f'({grip(bs_pose(0))[2]:.0f} cm).',
    {'O': f'Ellbogen gestreckt, Hände {grip(bs_pose(1))[2]:.0f} cm; das Band dehnt sich.',
     'A': 'Zurück in die Beugung.'},
    'Oberarme senkrecht, Rumpf und Beine.', 'Kopf, Schultern und Gesäß auf der Bank, Füße am Boden.'),
   seq_of(_BS_KEYS),
   {'cam': [-2.8, 0.20, 0.80], 'target': [0.0, 0.20, 0.70], 'lens': 45},
   props=G.flachbank(0.0, FB_MID) + band_two(BS_ANCHOR_Y),
   soll={'A': {'ellbogenR': (110, 2), 'ellbogenL': (110, 2), 'griffR': (None, None, 77), 'rumpf': (-84, 2)},
         'O': {'ellbogenR': (0, 2), 'griffR': (None, None, 120)}})


def bis(f, lo, hi, n=50):
    """Nullstelle von f zwischen lo und hi (Vorzeichenwechsel)."""
    flo = f(lo)
    for _ in range(n):
        m = (lo + hi) / 2
        if (f(m) > 0) == (flo > 0):
            lo = m
        else:
            hi = m
    return (lo + hi) / 2


def st_body(lean=0.0, feet=None, knee=3.0):
    """Stand, Füße hüftbreit (Sprunggelenke ±10 cm), Knie leicht gebeugt."""
    return CX['stand'](lean, feet or {'L': (0.10, 0.0), 'R': (-0.10, 0.0)}, knee)


def up_dir(fwd, out=0.0):
    """Richtung (rechts) um fwd Grad aus der Senkrechten nach vorn und out Grad nach außen gekippt."""
    a, b = math.radians(fwd), math.radians(out)
    v = [-math.sin(b), -math.sin(a) * math.cos(b), math.cos(a) * math.cos(b)]
    return v


def bar_pt(p, name='BB'):
    """Pose-Punkt name in der Mitte der beiden Griffe (Stange)."""
    g = [(CX['griff_punkt'](p, 'L')[i] + CX['griff_punkt'](p, 'R')[i]) / 2 for i in range(3)]
    return dict(p, **{name + 'x': round(g[0] / 100, 4), name + 'y': round(-g[1] / 100, 4), name + 'z': round(g[2] / 100, 4)})


LIGHT_PLATE = (0.115, 0.02, '#24272F')   # leichte Langhantel: je Seite eine 5-kg-Scheibe Ø 23 cm


# ---------- #2729 Trizepsstrecken über Kopf mit Langhantel ----------
# Stand, Obergriff Handmitten 30 cm, Stange gestreckt über dem Kopf (205 cm; Beschreibung berichtigt, vorher 203). Oberarme bleiben neben dem Kopf (leicht
# nach vorn geneigt, damit die Stange hinter dem Kopf vorbeigeht), die Unterarme senken die Stange hinter den Kopf
# auf 155 cm (Halbkreis um die Ellbogen) und strecken wieder.
BT_GX = 0.15


def oh_arms(p, fwd, elbow, gx, z_top=None):
    """Beide Arme über Kopf: Oberarm fwd Grad vor der Senkrechten, so weit nach innen, dass die gestreckten Griffe bei
    x = ±gx stehen; Unterarm um elbow nach hinten gebeugt."""
    S = joint(p, 'upperarmR')
    L = CA['_arm_len']('R') - 1e-4
    out = math.degrees(math.asin((abs(S[0]) - gx) / L))
    return ext_arms(p, up_dir(fwd, -out), elbow, bend=(0.0, 1.0, 0.0))


BT_FWD = 4.0
BT_LOW = bis(lambda e: grip(oh_arms(st_body(), BT_FWD, e, BT_GX))[2] - 155.0, 60, 175)


def bt_pose(e):
    return bar_pt(oh_arms(st_body(), BT_FWD, round(BT_LOW * e, 3), BT_GX))


_BT, _BT_KEYS = _updown(bt_pose, s(1.4), s(0.2), s(1.4))
mv('ex-barbell-triceps-extension', _BT,
   ('Stand hüftbreit, Rumpf aufrecht; leichte Langhantel (je Seite 5 kg) im Obergriff, Handmitten 30 cm; Arme '
    f'gestreckt über dem Kopf, Stange {grip(bt_pose(0))[2]:.0f} cm.',
    {'O': f'Ellbogen {BT_LOW:.0f}° gebeugt, Stange hinter dem Kopf auf {grip(bt_pose(1))[2]:.0f} cm (Halbkreis um die '
          'Ellbogen).',
     'A': 'Strecken bis über den Kopf.'},
    'Oberarme neben dem Kopf, Rumpf, Beine.', 'Füße am Boden.'),
   seq_of(_BT_KEYS),
   {'cam': [-3.4, -0.3, 1.60], 'target': [0.0, 0.10, 1.25], 'lens': 35},
   props=G.langhantel('BB', scheibe=LIGHT_PLATE),
   soll={'A': {'griffR': (None, None, 205), 'ellbogenR': (0, 2), 'rumpf': (0, 2)},
         'O': {'griffR': (None, None, 155), 'rumpf': (0, 2)}})


def mirror_y(props, y0):
    """Requisiten an der Querebene y = y0 spiegeln (z. B. Rack, dessen Haken zur Figur zeigen sollen)."""
    out = []
    for o in props:
        o = dict(o)
        for k in ('loc', 'from', 'to'):
            if isinstance(o.get(k), list):
                o[k] = [o[k][0], 2 * y0 - o[k][1], o[k][2]]
        if 'rot' in o:
            o['rot'] = -o['rot']
        out.append(o)
    return out


# ---------- #2730 Körpergewichts-Trizepsdrücken ----------
# Stange im Rack auf 125 cm, Füße geschlossen 120 cm hinter der Stange (Fußballen am Boden, Fersen leicht hoch),
# Körper gerade (Knie und Hüfte gestreckt), Obergriff schulterbreit. Mit gestreckten Armen liegt der Körper unter
# BP_TH0 = 63° zum Boden (Beschreibung 55° berichtigt: dann stünde die Stange nur 41 cm vor den Schultern); die
# Ellbogen beugen nach unten bis 110°, der Körper kippt um die Füße auf 47°, der Kopf kommt an die Stange (Scheitel 8 cm
# hinter und 8 cm über der Stange; Beschreibung „10 cm unter“ berichtigt, das ginge erst mit stärkerer Beugung).
BP_BAR = (-1.20, 1.25)          # Stange (y intern, Höhe); Sprunggelenke bei y = 0
BP_FOOT = 20.0                  # Fuß 20° gesenkt (Ballen am Boden)
BP_ANK_Z = 0.046 + 0.173 * math.sin(math.radians(BP_FOOT))


def bp_body(th):
    """Gerader Körper unter th Grad zum Boden, Sprunggelenke bei (0, 0, BP_ANK_Z)."""
    from ablauf_lib import body, leg_dir
    a = math.radians(th)
    d = [0.0, -math.cos(a), math.sin(a)]
    L = 0.849
    hip = [0.0, d[1] * L, BP_ANK_Z + d[2] * L]
    p = body(hip, 90.0 - th, head=90.0 - th)
    fd = [0.0, -math.cos(math.radians(BP_FOOT)), -math.sin(math.radians(BP_FOOT))]
    for sd in 'LR':
        p = leg_dir(p, sd, [-d[0], -d[1], -d[2]], foot=fd)
    return p


def bp_arms(p, pole=(0.0, 0.0, -1.0)):
    for sd, sx in (('L', 1), ('R', -1)):
        S = joint(p, 'upperarm' + sd)
        p = CA['arm_exact'](p, sd, [S[0], BP_BAR[0], BP_BAR[1]], [pole[0], pole[1], pole[2]])
    return p


def bp_dist(th):
    S = joint(bp_body(th), 'upperarmR')
    return math.hypot(S[1] - BP_BAR[0], S[2] - BP_BAR[1])


BP_TH0 = bis(lambda t: bp_dist(t) - (CA['_arm_len']('R') - 1e-4), 50, 80)
BP_TH1 = bis(lambda t: bp_dist(t) - CX['reach_len']('R', 110.0), 45, BP_TH0)


def bp_pose(e):
    return bar_pt(bp_arms(bp_body(round(BP_TH0 + (BP_TH1 - BP_TH0) * e, 4))))


def _kopf(p):
    import messung
    return messung.winkel(p, ROOT0)[1]['kopf']


_BPP, _BPP_KEYS = _updown(bp_pose, s(1.2), s(0.2), s(1.4))
mv('ex-body-tricep-press', _BPP,
   ('Langhantel im Rack auf 125 cm, Obergriff schulterbreit; Füße geschlossen 120 cm hinter der Stange auf den Ballen, '
    f'Körper gerade unter {BP_TH0:.0f}° zum Boden, Arme gestreckt.',
    {'O': f'Ellbogen nach unten auf 110° gebeugt, der Körper kippt um die Füße auf {BP_TH1:.0f}°, der Kopf taucht unter '
          'die Stange.',
     'A': 'Mit dem Trizeps zurückdrücken.'},
    'Körperlinie, Füße, Hände an der Stange.', 'Fußballen am Boden.'),
   seq_of(_BPP_KEYS),
   {'cam': [-3.2, 0.6, 1.20], 'target': [0.0, -0.60, 0.80], 'lens': 30},
   props=mirror_y(G.rack(0.0, BP_BAR[0], haken=BP_BAR[1] - 0.015, ablage=0.60), BP_BAR[0]) + G.langhantel('BB', scheibe=None),
   soll={'A': {'ellbogenR': (0, 3), 'knieR': (0, 2), 'griffR': (None, 120, 125), 'rumpf': (27, 2)},
         'O': {'ellbogenR': (110, 2), 'knieR': (0, 2), 'griffR': (None, 120, 125), 'kopf': (None, 112, 133)}})


# ---------- #2731 Body-Ups ----------
# Unterarmstütz wie ablauf_anti_extension #2029 (gerader Körper, Sprunggelenke 10 cm, Zehen aufgestellt, Schultern über
# den Ellbogen, Unterarme flach, Hände flach). Die Hände bleiben liegen, der Körper dreht als Gerade um die Zehen nach
# oben, bis die Arme gestreckt sind; die Ellbogen heben ab und gehen nach hinten oben. Weil die Hände 31 cm vor den
# Schultern liegen, stehen die Schultern oben nur 51 cm hoch, die Ellbogen 26 cm (Beschreibung 55/28 berichtigt).
AE = _load('ablauf_anti_extension')
BU_A0 = AE['forearm_plank_alpha'](0.09)


def bu_start():
    return AE['forearms'](AE['pike'](BU_A0, 0))


def _bu_hands():
    from lib import fk
    import messung
    p = bu_start()
    return {sd: [v / 100 * (-1 if i == 1 else 1) for i, v in enumerate(messung.winkel(p, ROOT0)[1]['griff' + sd])]
            for sd in 'LR'}


BU_HANDS = _bu_hands()


def bu_body(alpha):
    from ablauf_lib import hand_to
    p = AE['pike'](alpha, 0)
    for sd, sx in (('L', 1), ('R', -1)):
        p = hand_to(p, sd, BU_HANDS[sd], [sx * 0.15, 0.5, -1.0], hand=[0.0, -1.0, -0.02])
    return p


def _elbow(p, sd='R'):
    import messung
    return messung.winkel(p, ROOT0)[0]['ellbogen' + sd]


BU_A1 = bis(lambda a: _elbow(bu_body(a)) - 3.0, BU_A0 + 2, 30)


def bu_pose(e):
    return bu_body(round(BU_A0 + (BU_A1 - BU_A0) * e, 4))


_BU, _BU_KEYS = _updown(bu_pose, s(0.9), s(0.2), s(1.3))
mv('ex-body-up', _BU,
   ('Unterarmstütz auf der Matte: Unterarme schulterbreit, Hände flach, Körper gerade, Sprunggelenke 10 cm, Zehen '
    f'aufgestellt; Schultergelenke {joint(bu_pose(0), "upperarmR")[2] * 100:.0f} cm.',
    {'O': f'Ellbogen gestreckt, Unterarme abgehoben, Hände bleiben liegen; Schultergelenke '
          f'{joint(bu_pose(1), "upperarmR")[2] * 100:.0f} cm, Ellbogen {joint(bu_pose(1), "forearmR")[2] * 100:.0f} cm.',
     'A': 'Zurück auf die Unterarme.'},
    'Hände, Körperlinie, Füße.', 'Zehen und Hände am Boden.'),
   seq_of(_BU_KEYS),
   {'cam': [-2.6, 0.3, 0.55], 'target': [0.0, -0.70, 0.30], 'lens': 30},
   props=[G.matte((0.0, -0.80), 'y')],
   soll={'A': {'schulterR': (None, None, 35), 'ellbogenR': (90, 4), 'knieR': (0, 2)},
         'O': {'schulterR': (None, None, 51), 'ellbogenR': (3, 2), 'knieR': (0, 2), 'griffR': (None, 159, 4)}})


def rot_props(props, c, k=1):
    """Requisiten um die Senkrechte durch c = (x, y) um k·90° drehen (+x → +y); Quader tauschen ihre Ausdehnung."""
    out = []
    for o in props:
        o = dict(o)
        for _ in range(k % 4):
            for key in ('loc', 'from', 'to'):
                v = o.get(key)
                if isinstance(v, list) and len(v) == 3 and not isinstance(v[0], str):
                    o[key] = [c[0] - (v[1] - c[1]), c[1] + (v[0] - c[0]), v[2]]
            if o.get('t') == 'box':
                o['scale'] = [o['scale'][1], o['scale'][0], o['scale'][2]]
        out.append(o)
    return out


def turm_y(rolle, ziel, last=4, griff=None, seil_id='seil', hinten=True):
    """Kabelturm, dessen Schiene zur Figur in y zeigt: hinten=True steht er hinter der Figur (+y, Schiene nach −y)."""
    t, seil, pl = G.kabelturm(list(rolle), 'links', ziel, last=last, griff=griff, seil_id=seil_id)
    k = 1 if hinten else 3
    c = rolle[:2]
    return rot_props(t, c, k), rot_props([seil], c, k)[0], rot_props(pl, c, k)


def cable_bar(pt='BB', half=0.25):
    """Gerade Stange des Kabelzugs (50 cm, Ø 28 mm) quer am Pose-Punkt pt."""
    return [G.rohr({'at': 'p:' + pt, 'off': [-half, 0.0, 0.0]}, {'at': 'p:' + pt, 'off': [half, 0.0, 0.0]}, 0.014,
                   G.METALL, 0.9)]


def seil_len(p, rolle, pt='BB'):
    return math.dist(rolle, [p[pt + 'x'], p[pt + 'y'], p[pt + 'z']])


# ---------- #2732 Trizepsstrecken über Kopf auf der Schrägbank am Kabel ----------
# Schrägbank 30° (Drehpunkt der Lehne an der Hüfte), Kopfende zum Turm; Rolle hoch (210 cm) 100 cm hinter dem oberen
# Lehnenende. Gerade Stange im Obergriff, Handmitten 25 cm; Ellbogen 120° gebeugt, Unterarme hinter dem Kopf zur Lehne
# hin; strecken, bis die Stange in Armverlängerung über dem Kopf steht. Lägen die Oberarme in Verlängerung des Rumpfes
# (Beschreibung), stieße die Stange 11 cm tief in die Lehne; sie stehen IC_BETA vor der Rumpflinie (75° über der
# Waagerechten), dann bleibt die Stange 7 cm über dem Polster.
IC_INC = 30.0
IC_PIVOT = (0.0, 0.44)
IC_EXTRA, IC_LIFT, IC_NECK = 6.0, -0.004, 20.0


def ic_body():
    return bench_body(IC_INC, IC_PIVOT, IC_EXTRA, IC_LIFT, IC_NECK)


def axis_arms(p, elbow, gx, u=None, bend=None, hx=None):
    """Oberarme in Richtung u (Standard: Rumpfachse), nach innen geneigt, so dass die gestreckten Griffe bei ±gx stehen;
    Unterarme um elbow Richtung bend gebeugt (Standard: nach hinten, gegen die Brustnormale) und so weit nach innen,
    dass die Griffe in jeder Beugung bei ±gx bleiben (feste Stange); hx: Griffe stattdessen bei ±hx (Seil)."""
    ut, f = trunk_dirs(p)
    u = u or ut
    if bend is not None:
        f = [-c for c in bend]
    S = joint(p, 'upperarmR')
    l1 = CA['_blen']('upperarmR')
    l2 = CA['_arm_len']('R') - l1
    k = (abs(S[0]) - gx) / (l1 + l2 - 1e-4)
    for sd, sx in (('L', 1), ('R', -1)):
        uu = CX['_norm']([u[0] - sx * k, u[1], u[2]])
        b = [-c for c in f]
        b = CX['_norm']([b[i] - sum(b[j] * uu[j] for j in range(3)) * uu[i] for i in range(3)])
        e = math.radians(elbow)
        fd = [math.cos(e) * uu[i] + math.sin(e) * b[i] for i in range(3)]
        Sx = joint(p, 'upperarm' + sd)[0]
        Ex = Sx + l1 * uu[0]
        fx = (sx * (gx if hx is None else hx) - Ex) / l2
        r = math.sqrt(max(1e-9, 1 - fx * fx) / max(1e-9, fd[1] ** 2 + fd[2] ** 2))
        fd = [fx, fd[1] * r, fd[2] * r]
        p = dict(p, **{'upperarm' + sd: dir_to('upperarm' + sd, uu), 'forearm' + sd: dir_to('forearm' + sd, fd),
                       'hand' + sd: dir_to('hand' + sd, fd)})
    return p


IC_BETA = 45.0
IC_TOP_Y = IC_PIVOT[0] + 0.86 * math.cos(math.radians(IC_INC))         # oberes Lehnenende
IC_ROLLE = (0.0, IC_TOP_Y + 1.00, 2.10)


def tilt_front(p, beta):
    """Rumpfachse um beta Grad zur Brustnormale hin gedreht."""
    ut, f = trunk_dirs(p)
    r = math.radians(beta)
    return [ut[i] * math.cos(r) + f[i] * math.sin(r) for i in range(3)]


def ic_pose(e):
    p = ic_body()
    return bar_pt(axis_arms(p, round(120.0 * (1 - e), 3), 0.125, u=tilt_front(p, IC_BETA)))


_IC, _IC_KEYS = _updown(ic_pose, s(1.0), s(0.3), s(1.7))
_ic_t = turm_y(IC_ROLLE, 'p:BB', last=4)
mv('ex-cable-incline-triceps-extension', _IC,
   ('Schrägbank 30°, Kopfende zum Kabelturm (Rolle oben 210 cm, 100 cm hinter der Lehne), gerade Stange; Rücken und '
    'Kopf an der Lehne, Füße flach am Boden; Obergriff, Handmitten 25 cm; Oberarme 75° über der Waagerechten neben dem '
    f'Kopf, Ellbogen 120° gebeugt, Stange hinter dem Kopf {grip(ic_pose(0))[2]:.0f} cm hoch, 7 cm über der Lehne.',
    {'O': f'Unterarme gestreckt, Stange in Armverlängerung über dem Kopf ({grip(ic_pose(1))[2]:.0f} cm); kurz halten.',
     'A': 'Zurück hinter den Kopf.'},
    'Oberarme, Rumpf an der Lehne, Füße.', 'Rücken und Kopf an der Lehne, Füße am Boden.'),
   seq_of(_IC_KEYS),
   {'cam': [-3.4, 0.2, 1.10], 'target': [0.0, 0.40, 0.95], 'lens': 32},
   props=G.hantelbank(IC_INC, 0.0, IC_PIVOT) + G.mit_seil(_ic_t, seil_len(_IC['A'], IC_ROLLE)) + cable_bar(),
   soll={'A': {'ellbogenR': (120, 2), 'ellbogenL': (120, 2)},
         'O': {'ellbogenR': (0, 2), 'ellbogenL': (0, 2)}})


# ---------- #2733 Liegendes Trizepsstrecken am Kabel ----------
# Flachbank mit dem Kopfende 40 cm vor dem Turm, Rolle tief (10 cm), gerade Stange im Obergriff (Handmitten 25 cm).
# Arme senkrecht gestreckt (Stange 120 cm, Beschreibung 112: mit aufliegendem Rücken stehen die Schultern 59 cm hoch),
# Oberarme bleiben senkrecht, die Unterarme senken die Stange über die Stirn auf 70 cm.
CL_ROLLE = (0.0, FB_MID + 0.61 + 0.40, 0.10)


def vert_arms(p, elbow, gx):
    """Oberarme senkrecht (nach innen geneigt, so dass die gestreckten Griffe bei ±gx stehen), Unterarme zum Kopf."""
    return axis_arms(p, elbow, gx, u=[0.0, 0.0, 1.0], bend=[0.0, 1.0, 0.0])


CL_LOW = bis(lambda e: grip(vert_arms(fb_body(), e, 0.125))[2] - 70.0, 60, 160)


def cl_pose(e):
    return bar_pt(vert_arms(fb_body(), round(CL_LOW * e, 3), 0.125))


_CL, _CL_KEYS = _updown(cl_pose, s(1.4), s(0.2), s(1.4))
_cl_t = turm_y(CL_ROLLE, 'p:BB', last=4)
mv('ex-cable-lying-triceps-extension', _CL,
   ('Flachbank mit dem Kopfende 40 cm vor dem Kabelturm (Rolle unten 10 cm), gerade Stange; Rückenlage, Kopf zum Turm, '
    'Füße flach am Boden; Obergriff, Handmitten 25 cm; Arme senkrecht, Stange '
    f'{grip(cl_pose(0))[2]:.0f} cm; das Seil läuft schräg vom Turm zur Stange.',
    {'O': f'Oberarme bleiben senkrecht, Ellbogen {CL_LOW:.0f}° gebeugt, Stange über der Stirn auf 70 cm.',
     'A': 'Strecken.'},
    'Oberarme senkrecht, Rumpf, Beine.', 'Kopf, Schultern und Gesäß auf der Bank, Füße am Boden.'),
   seq_of(_CL_KEYS),
   {'cam': [-2.8, 0.40, 0.80], 'target': [0.0, 0.40, 0.65], 'lens': 32},
   props=G.flachbank(0.0, FB_MID) + G.mit_seil(_cl_t, seil_len(_CL['A'], CL_ROLLE)) + cable_bar(),
   soll={'A': {'ellbogenR': (0, 2), 'griffR': (None, None, 120)},
         'O': {'griffR': (None, None, 70)}})


def hang_arm(p, sd, out=8.0, elbow=5.0):
    """Arm hängt neben dem Körper, out Grad abgespreizt, Ellbogen leicht gebeugt nach vorn."""
    sx = 1 if sd == 'L' else -1
    a = math.radians(out)
    return CX['fly_upper'](p, sd, [sx * math.sin(a), 0.0, -math.cos(a)], elbow, [0.0, -1.0, 0.0])


# ---------- #2734 Einarmiges Trizepsdrücken am Kabel im Untergriff ----------
# Stand hüftbreit 35 cm vor dem Turm (Rolle oben 210 cm, Einhandgriff), Gesicht zum Stapel. Rechte Hand im Untergriff,
# Oberarm senkrecht am Körper, Ellbogen 125° → gestreckt: Griff 137 → 84 cm im Viertelkreis nach unten (Beschreibung
# 128 → 82 berichtigt: Schultergelenke 144 cm). Links hängt.
OA_ROLLE = (-0.165, -0.30, 2.10)


def oa_pose(e, sd='R'):
    p = st_body()
    sx = 1 if sd == 'L' else -1
    p = CX['fly_upper'](p, sd, CX['_norm']([sx * 0.05, -0.14, -1.0]), round(125.0 * (1 - e), 3), [0.0, -1.0, 0.0])
    p = CA['twist_arms'](p, 180.0, sd)
    return hang_arm(p, 'L' if sd == 'R' else 'R')


_OA, _OA_KEYS = _updown(oa_pose, s(0.9), s(0.4), s(1.5))
_oa_t = turm_y(OA_ROLLE, 'handR', last=3, hinten=False)
mv('ex-cable-one-arm-tricep-extension', _OA,
   ('Kabelturm, Rolle oben (210 cm), Einhandgriff; Stand hüftbreit vor dem Stapel; rechte Hand im Untergriff, Oberarm '
    f'senkrecht am Körper, Ellbogen 125° gebeugt, Griff {grip(oa_pose(0))[2]:.0f} cm.',
    {'O': f'Ellbogen gestreckt, Griff im Viertelkreis nach unten auf {grip(oa_pose(1))[2]:.0f} cm; kurz halten.',
     'A': 'Zurück.'},
    'Ellbogen am Körper, Rumpf, linker Arm.', 'Füße am Boden.'),
   seq_of(_OA_KEYS),
   {'cam': [-3.0, 0.9, 1.30], 'target': [0.0, -0.15, 1.10], 'lens': 32},
   props=G.mit_seil(_oa_t, math.dist(OA_ROLLE, world(grip(_OA['A'])))) + [CX['d_griff']('R')],
   soll={'A': {'ellbogenR': (125, 2), 'griffR': (None, None, 137)},
         'O': {'ellbogenR': (0, 2), 'griffR': (None, None, 84)}})


def rope_props(c='RC'):
    """Trizepsseil (kabelzug.md): zwei Stränge Ø 3 cm von der Öse (Pose-Punkt c) zu den Händen, Gummikugeln an den
    Enden in den Fäusten."""
    return [{'t': 'line', 'from': 'p:' + c, 'to': h, 'r': 0.015, 'color': '#2A2E37'} for h in ('handL', 'handR')] + \
        [{'t': 'ball', 'r': 0.025, 'pt': c, 'color': '#8C93A0'}]


def rope_at(p, rolle, strand=0.35, c='RC'):
    """Öse des Seils: von der Mitte der Hände Richtung Rolle, so dass die Stränge (strand) gespannt sind."""
    gl, gr = world(grip(p, 'L')), world(grip(p, 'R'))
    m = [(gl[i] + gr[i]) / 2 for i in range(3)]
    h = math.dist(gl, gr) / 2
    d = [rolle[i] - m[i] for i in range(3)]
    n = math.sqrt(sum(v * v for v in d))
    k = math.sqrt(max(strand * strand - h * h, 0.0))
    o = [m[i] + k * d[i] / n for i in range(3)]
    return dict(p, **{c + 'x': round(o[0], 4), c + 'y': round(o[1], 4), c + 'z': round(o[2], 4)})


# ---------- #2735 Trizepsstrecken über Kopf am Kabel mit Seil ----------
# Rolle 145 cm; Schrittstellung (links vorn) mit dem Rücken zum Turm, Fußmitte 60 cm vor der Rolle; Rumpf 20° vor.
# Oberarme neben dem Kopf schräg nach vorn oben (60° über der Waagerechten), Ellbogen 130° gebeugt, Hände hinter dem
# Kopf, Seilenden 10 cm auseinander; strecken nach vorn oben in Verlängerung der Oberarme, Seilenden 30 cm auseinander.
# Mit 60° stehen die Ellbogen 163 cm hoch, die Hände 158 → 190 cm, gestreckt 20 cm vor dem Kopf (Beschreibung 170,
# 150 → 192, 40 cm berichtigt).
OT_ROLLE = (0.0, 0.60, 1.45)
OT_FEET = {'L': (0.10, -0.20), 'R': (-0.10, 0.20)}


def ot_body():
    return CX['stand'](20.0, OT_FEET, 10.0)


def ot_pose(e):
    p = ot_body()
    c, sn = math.cos(math.radians(60)), math.sin(math.radians(60))
    p = axis_arms(p, round(130.0 * (1 - e), 3), 0.15, u=[0.0, -c, sn], bend=[0.0, 1.0, 0.0],
                  hx=round(0.05 + 0.10 * e, 4))
    return rope_at(p, OT_ROLLE)


_OT, _OT_KEYS = _updown(ot_pose, s(1.0), s(0.3), s(1.7))
_ot_t = turm_y(OT_ROLLE, 'p:RC', last=3)
mv('ex-cable-overhead-tri', _OT,
   ('Kabelturm, Rolle 145 cm, Trizepsseil; Schrittstellung (links vorn) mit dem Rücken zum Turm, 60 cm davor; '
    'Oberkörper 20° vor; Oberarme neben dem Kopf schräg nach vorn oben (60° über der Waagerechten, Ellbogen '
    f'{joint(_OT["A"], "forearmR")[2] * 100:.0f} cm), Ellbogen 130° gebeugt, Hände hinter dem Kopf '
    f'({grip(_OT["A"])[2]:.0f} cm).',
    {'O': f'Unterarme strecken nach vorn oben in Verlängerung der Oberarme: Hände {grip(_OT["O"])[2]:.0f} cm, 20 cm vor '
          'dem Kopf; Seilenden 30 cm auseinander; kurz halten.',
     'A': 'Zurück hinter den Kopf.'},
    'Oberarme, Rumpf, Füße.', 'Füße am Boden.'),
   seq_of(_OT_KEYS),
   {'cam': [-3.2, -0.4, 1.50], 'target': [0.0, 0.15, 1.25], 'lens': 32},
   props=G.mit_seil(_ot_t, seil_len(_OT['A'], OT_ROLLE, 'RC')) + rope_props(),
   soll={'A': {'ellbogenR': (130, 5), 'rumpf': (20, 2), 'griffR': (None, None, 158)},
         'O': {'ellbogenR': (0, 2), 'griffR': (None, 46, 190)}})


# ---------- #2736 Trizeps-Überkopfstrecken am tiefen Kabel mit Seil ----------
# Wie #2797: Stand hüftbreit mit dem Rücken zum Turm (Rolle tief, 55 cm hinter den Sprunggelenken), das Seil läuft
# hinter dem Rücken hoch; Oberarme senkrecht neben dem Kopf (Ellbogen 174 cm). Beginnt gestreckt (Hände 205 cm,
# Beschreibung 203 berichtigt), senkt die Hände hinter den Nacken auf 148 cm und streckt wieder.
RO_ROLLE = (0.0, 0.55, 0.10)


def ro_pose(e, low=None):
    p = st_body()
    e = round(e, 4)
    elbow = (RO_LOW if low is None else low) * (1 - e)
    p = axis_arms(p, elbow, 0.15, u=[0.0, 0.0, 1.0], bend=[0.0, 1.0, 0.0], hx=round(0.05 + 0.08 * e, 4))
    return rope_at(p, RO_ROLLE)


RO_LOW = bis(lambda a: grip(ro_pose(0.0, a))[2] - 148.0, 90, 175)


_RO, _RO_KEYS = _updown(lambda e: ro_pose(1.0 - e), s(1.4), s(0.2), s(1.4))
_ro_t = turm_y(RO_ROLLE, 'p:RC', last=3)
mv('ex-cable-rope-overhead-triceps-extension', _RO,
   ('Kabelturm, Rolle tief, Trizepsseil; Stand hüftbreit mit dem Rücken zum Turm, das Seil läuft hinter dem Rücken '
    f'hoch; Oberarme senkrecht neben dem Kopf (Ellbogen {joint(_RO["A"], "forearmR")[2] * 100:.0f} cm), Arme gestreckt, '
    f'Hände {grip(_RO["A"])[2]:.0f} cm.',
    {'O': 'Unterarme senken die Hände hinter den Nacken (148 cm), Seilenden zusammen.',
     'A': 'Strecken bis über den Kopf.'},
    'Oberarme, Rumpf, Beine.', 'Füße am Boden.'),
   seq_of(_RO_KEYS),
   {'cam': [-3.2, -0.5, 1.60], 'target': [0.0, 0.15, 1.20], 'lens': 32},
   props=G.mit_seil(_ro_t, seil_len(_RO['A'], RO_ROLLE, 'RC')) + rope_props(),
   soll={'O': {'griffR': (None, None, 148), 'rumpf': (0, 2)},
         'A': {'ellbogenR': (0, 5), 'griffR': (None, None, 205)}})


def elbow_for(p, sd, hands, near=None, k=0.05):
    """Ellbogenpunkt, von dem aus alle Griffpunkte hands (Welt) genau eine Unterarmlänge entfernt sind (Oberarm fest,
    nur der Unterarm schwenkt); unter den Lösungen die, die dem Punkt near (Standard: senkrecht unter der Schulter)
    am nächsten liegt. Gittersuche, dann Verfeinerung."""
    S = joint(p, 'upperarm' + sd)
    l1 = CA['_blen']('upperarm' + sd)
    l2 = CA['_arm_len'](sd) - l1
    near = near or [S[0], S[1], S[2] - l1]

    def E(t, f):
        return [S[0] + l1 * math.sin(t) * math.cos(f), S[1] + l1 * math.sin(t) * math.sin(f), S[2] - l1 * math.cos(t)]

    def cost(t, f):
        e = E(t, f)
        return sum((math.dist(e, h) - l2) ** 2 for h in hands) + k * math.dist(e, near) ** 2 * 0.01
    best = min(((cost(t, f), t, f) for t in [i * math.pi / 60 for i in range(61)]
                for f in [j * math.pi / 60 for j in range(-60, 60)]))
    _, t, f = best
    step = math.pi / 60
    for _ in range(40):
        step *= 0.7
        cands = [(cost(t + a, f + b), t + a, f + b) for a in (-step, 0, step) for b in (-step, 0, step)]
        _, t, f = min(cands)
    return E(t, f)


def swing_forearm(p, sd, E, h0, h1, e):
    """Oberarm zum Ellbogen E, Unterarm schwenkt auf dem Großkreis um E von Griff h0 nach h1 (e = 0…1)."""
    l2 = CA['_arm_len'](sd) - CA['_blen']('upperarm' + sd)
    a = CX['_norm']([h0[i] - E[i] for i in range(3)])
    b = CX['_norm']([h1[i] - E[i] for i in range(3)])
    w = math.acos(max(-1.0, min(1.0, sum(a[i] * b[i] for i in range(3)))))
    if w < 1e-6:
        d = a
    else:
        d = [(math.sin((1 - e) * w) * a[i] + math.sin(e * w) * b[i]) / math.sin(w) for i in range(3)]
    S = joint(p, 'upperarm' + sd)
    return dict(p, **{'upperarm' + sd: dir_to('upperarm' + sd, [E[i] - S[i] for i in range(3)]),
                      'forearm' + sd: dir_to('forearm' + sd, d), 'hand' + sd: dir_to('hand' + sd, d)})


# ---------- #2737 Trizepsstrecken am Kabel mit Außendrehung ----------
# Stand hüftbreit, linke Seite 60 cm neben dem Turm (Rolle tief, Einhandgriff). Rechter Oberarm steht still, 14°
# abgespreizt und 10° vor (so endet der gestreckte Arm mit der Hand 15 cm neben dem rechten Oberschenkel); Ellbogen
# 100° gebeugt, Unterarm quer vor dem Körper nach links vorn, Hand vor dem unteren Brustbein. Der Unterarm dreht nach
# außen und streckt nach rechts unten (Bogen in der Ebene aus Oberarm und Beugerichtung).
ER_U = (-math.sin(math.radians(14)), -math.sin(math.radians(10)), -math.cos(math.radians(14)) * math.cos(math.radians(10)))
ER_BEND = (0.85, -0.53, 0.0)
ER_ROLLE = (0.60, -0.10, 0.10)


def er_pose(e):
    p = CX['fly_upper'](st_body(), 'R', list(ER_U), round(100.0 * (1 - e), 3), list(ER_BEND))
    p = CA['twist_arms'](p, round(-60.0 + 60.0 * e, 3), 'R')
    return hang_arm(p, 'L')


_ER, _ER_KEYS = _updown(er_pose, s(0.9), s(0.4), s(1.5))
mv('ex-cable-tri-extension-external-rotation', _ER,
   ('Kabelturm links neben der Person (60 cm), Rolle tief, Einhandgriff; Stand hüftbreit; rechter Oberarm am Körper, '
    'Ellbogen 100° gebeugt, Hand am Griff quer vor dem Körper links vor dem unteren Brustbein '
    f'({grip(_ER["A"])[2]:.0f} cm).',
    {'O': 'Der Unterarm dreht nach außen und streckt nach rechts unten; die Hand endet 15 cm neben dem rechten '
          f'Oberschenkel ({grip(_ER["O"])[2]:.0f} cm); kurz halten.',
     'A': 'Zurück vor den Körper.'},
    'Oberarm, Schulter, Rumpf.', 'Füße am Boden.'),
   seq_of(_ER_KEYS),
   {'cam': [-0.6, -3.2, 1.20], 'target': [0.15, 0.0, 1.00], 'lens': 32},
   props=G.mit_seil(G.kabelturm(list(ER_ROLLE), 'links', 'handR', last=2), math.dist(ER_ROLLE, world(grip(_ER['A']))))
   + [CX['d_griff']('R')],
   soll={'A': {'ellbogenR': (100, 2), 'griffR': (4, 20, 119)},
         'O': {'ellbogenR': (0, 2), 'griffR': (-31, 9, 87)}})


# ---------- #2738 Trizepsstrecken am Kabel mit Innendrehung ----------
# Stand hüftbreit, Turm links vorn (Rolle 145 cm, Einhandgriff). Rechter Oberarm steht still schräg vor dem Körper (so
# endet der gestreckte Arm mit der Hand vor der rechten Hüfte); Ellbogen 110° gebeugt, Unterarm quer nach links oben,
# Hand vor der linken Brust. Strecken quer vor dem Körper nach rechts unten (Diagonale).
IR_U = CX['_norm']([0.02, -0.36, -0.93])
IR_BEND = (0.75, -0.15, 0.65)
IR_ROLLE = (0.75, -0.75, 1.45)


def ir_pose(e):
    p = CX['fly_upper'](st_body(), 'R', list(IR_U), round(110.0 * (1 - e), 3), list(IR_BEND))
    p = CA['twist_arms'](p, round(-90.0 + 40.0 * e, 3), 'R')
    return hang_arm(p, 'L')


_IR, _IR_KEYS = _updown(ir_pose, s(0.9), s(0.4), s(1.5))
mv('ex-cable-tri-extension-internal-rotation', _IR,
   ('Kabelturm links vorn (Rolle 145 cm, Einhandgriff); Stand hüftbreit; rechter Oberarm schräg vor dem Körper, Ellbogen '
    f'110° gebeugt vor dem Bauch, Hand am Griff vor der linken Brust ({grip(_IR["A"])[2]:.0f} cm).',
    {'O': f'Unterarm streckt quer vor dem Körper nach rechts unten; Hand vor der rechten Hüfte '
          f'({grip(_IR["O"])[2]:.0f} cm); kurz halten.',
     'A': 'Zurück.'},
    'Oberarm, Rumpf.', 'Füße am Boden.'),
   seq_of(_IR_KEYS),
   {'cam': [-0.6, -3.2, 1.20], 'target': [0.15, -0.10, 1.05], 'lens': 32},
   props=G.mit_seil(G.kabelturm(list(IR_ROLLE), 'links', 'handR', last=2), math.dist(IR_ROLLE, world(grip(_IR['A']))))
   + [CX['d_griff']('R')],
   soll={'A': {'ellbogenR': (110, 2), 'griffR': (11, 17, 133)},
         'O': {'ellbogenR': (0, 2), 'griffR': (-15, 21, 88)}})


def rumpf_of(p):
    import messung
    return messung.winkel(p, ROOT0)[0]['rumpf']


def lean_param(rumpf, knee=10.0, feet=None):
    """Neigung für st_body, bei der der Rumpf (Hüfte → Schultern) rumpf Grad misst."""
    return bis(lambda l: rumpf_of(st_body(l, feet, knee)) - rumpf, rumpf - 15, rumpf + 10, n=30)


def knee_on(p, sd, knee_off=(0.0, -0.06, 0.06)):
    """Hand flach auf dem Knie (Griffmitte knapp vor und über dem Kniegelenk), Ellbogen nach außen hinten."""
    from ablauf_lib import hand_to
    sx = 1 if sd == 'L' else -1
    K = joint(p, 'shin' + sd)
    return hand_to(p, sd, [K[0] + knee_off[0], K[1] + knee_off[1], K[2] + knee_off[2]], [sx * 0.6, 0.6, 0.2],
                   hand=[0.0, -0.7, -0.7])


# ---------- #2739 Kabel-Kickback ----------
# Stand 90 cm vor dem Turm (Rolle tief, Einhandgriff) mit Blick zum Turm; Rumpf 70° vor, Knie 30°, linke Hand auf dem
# linken Knie. Rechter Oberarm waagerecht nach hinten am Rumpf, Ellbogen 90°, Unterarm hängt; der Unterarm schwenkt
# nach hinten bis waagerecht (Griff auf Ellbogenhöhe hinter dem Ellbogen).
KB_KNEE = 42.0
KB_LEAN = 67.4224                     # lean_param(70.0, KB_KNEE): Schultern 103 cm
KB_ROLLE = (-0.25, -0.90, 0.10)          # 90 cm (Beschreibung 70: dann stieße der Kopf an den Turm)


def kb_body():
    return knee_on(st_body(KB_LEAN, None, KB_KNEE), 'L')


def kb_pose(e):
    p = CX['fly_upper'](kb_body(), 'R', CX['_norm']([-0.16, 1.0, 0.0]), round(90.0 * (1 - e), 3), [0.0, 0.0, -1.0])
    return CA['twist_arms'](p, -90.0, 'R')


_KB, _KB_KEYS = _updown(kb_pose, s(0.9), s(0.4), s(1.5))
mv('ex-cable-tricep-kickback', _KB,
   ('Kabelturm, Rolle tief, Einhandgriff; Stand 90 cm vor dem Turm mit Blick zum Turm, Knie 42°, Oberkörper 70° vor, '
    'linke Hand auf dem linken Knie; rechter Oberarm waagerecht am Rumpf, Ellbogen 90°, Unterarm hängt (Schultergelenke '
    f'und Ellbogen {joint(_KB["A"], "upperarmR")[2] * 100:.0f} cm, Griff {grip(_KB["A"])[2]:.0f} cm).',
    {'O': 'Unterarm schwenkt nach hinten bis waagerecht, Griff auf Ellbogenhöhe 32 cm hinter dem Ellbogen; kurz halten.',
     'A': 'Zurück, Unterarm hängt.'},
    'Oberarm waagerecht, Rumpf, linke Hand auf dem Knie.', 'Füße am Boden.'),
   seq_of(_KB_KEYS),
   {'cam': [-3.0, 0.2, 0.90], 'target': [0.0, -0.10, 0.75], 'lens': 32},
   props=G.mit_seil(turm_y(KB_ROLLE, 'handR', last=2, hinten=False), math.dist(KB_ROLLE, world(grip(_KB['A']))))
   + [CX['d_griff']('R')],
   soll={'A': {'ellbogenR': (90, 2), 'rumpf': (70, 2), 'schulterR': (None, None, 104), 'griffR': (None, None, 71)},
         'O': {'ellbogenR': (0, 2), 'griffR': (None, -19, 104)}})


# ---------- #2740 Trizepsdrücken am Kabel (einarmig, Rücken zum Turm) ----------
# Rolle 145 cm, Einhandgriff; Stand hüftbreit mit dem Rücken zum Turm, 50 cm davor. Rechte Hand am Griff neben der
# rechten Brust (125 cm), Ellbogen außen und hinten (Oberarm 45° abgespreizt). Der Unterarm streckt nach vorn unten,
# die Hand endet mit gestrecktem Arm 45 cm vor den Schultergelenken auf 105 cm (45 cm vor der Brust reicht der Arm
# auf 105 cm nicht). Mit festem Oberarm erreichte der Unterarm diesen
# Punkt nicht (der Ellbogen läge 50 cm dahinter): der Oberarm folgt nach vorn unten.
TP_ROLLE = (-0.20, 0.50, 1.45)
TP_A = [-0.22, -0.02, 1.25]


def tp_end(p):
    S = joint(p, 'upperarmR')
    L = CA['_arm_len']('R') - 1e-4
    y, z = S[1] - 0.45, 1.05                        # 45 cm vor den Schultergelenken
    dx = math.sqrt(max(0.0, L * L - (y - S[1]) ** 2 - (z - S[2]) ** 2))
    return [S[0] - dx, y, z]


def tp_pose(e):
    p = st_body()
    e = round(e, 4)
    B = tp_end(p)
    c = 0.5 - 0.5 * math.cos(math.pi * e)
    t = [TP_A[i] + (B[i] - TP_A[i]) * c for i in range(3)]
    t[2] += 0.04 * math.sin(math.pi * e)            # leichter Bogen
    p = CA['arm_exact'](p, 'R', t, [-1.0, 0.8 * (1 - e), -0.3])
    p = CA['twist_arms'](p, -90.0 + 40.0 * e, 'R')
    return hang_arm(p, 'L')


_TP, _TP_KEYS = _updown(tp_pose, s(0.9), s(0.4), s(1.5))
mv('ex-cable-triceps-press', _TP,
   ('Kabelturm, Rolle 145 cm, Einhandgriff; Stand hüftbreit mit dem Rücken zum Turm, 50 cm davor; rechte Hand am Griff '
    'neben der rechten Brust (125 cm), Ellbogen außen und hinten (Oberarm 45° abgespreizt), Ellbogen 140° gebeugt.',
    {'O': 'Der Unterarm streckt nach vorn unten, der Oberarm folgt nach vorn; die Hand endet mit gestrecktem Arm 45 cm '
          'vor den Schultergelenken auf 105 cm; kurz halten.',
     'A': 'Zurück an die Brust.'},
    'Rumpf, linker Arm.', 'Füße am Boden.'),
   seq_of(_TP_KEYS),
   {'cam': [-2.4, -2.4, 1.20], 'target': [0.0, -0.05, 1.10], 'lens': 32},
   props=G.mit_seil(turm_y(TP_ROLLE, 'handR', last=2), math.dist(TP_ROLLE, world(grip(_TP['A'])))) + [CX['d_griff']('R')],
   soll={'A': {'griffR': (-22, 2, 125)},
         'O': {'ellbogenR': (0, 3), 'griffR': (None, 44, 105)}})


# ---------- #2741 Skull Crusher mit Ketten an Kabelgriffen ----------
# Wie #2728 auf der Flachbank; zwei Einhandgriffe, an deren Mitte je eine Kette (130 cm, Glieder 5 cm) hängt. Die
# Oberarme stehen leicht nach außen (Hände 52 cm auseinander), damit die Ketten neben den Schultern senkrecht hängen;
# der Rest liegt nach außen am Boden. Beim Strecken heben sich die Ketten Glied für Glied.
CH_LEN, CH_N, CH_R = 1.30, 27, 0.011


def chain_pts(p, pre='C'):
    """Pose-Punkte der Ketten: von der Griffmitte senkrecht nach unten, der Rest liegt am Boden nach außen."""
    p = dict(p)
    for sd, sx in (('L', 1), ('R', -1)):
        g = world(grip(p, sd))
        hang = g[2] - CH_R
        for k in range(CH_N):
            d = CH_LEN * k / (CH_N - 1)
            q = [g[0], g[1], g[2] - d] if d <= hang else [g[0] + sx * (d - hang), g[1], CH_R]
            p.update({'%s%s%dx' % (pre, sd, k): round(q[0], 4), '%s%s%dy' % (pre, sd, k): round(q[1], 4),
                      '%s%s%dz' % (pre, sd, k): round(q[2], 4)})
    return p


def chain_props(pre='C'):
    return [G.rohr({'at': 'p:%s%s%d' % (pre, sd, k)}, {'at': 'p:%s%s%d' % (pre, sd, k + 1)}, CH_R, '#5A5F69', 0.9)
            for sd in 'LR' for k in range(CH_N - 1)]


def ch_pose(e):
    p = axis_arms(fb_body(), round(110.0 * (1 - e), 3), 0.26, u=[0.0, 0.0, 1.0], bend=[0.0, 1.0, 0.0])
    return chain_pts(p)


_CH, _CH_KEYS = _updown(ch_pose, s(0.9), s(0.3), s(1.6))
mv('ex-chain-handle-extension', _CH,
   ('Rückenlage auf der Flachbank, Füße flach am Boden; zwei Einhandgriffe mit je einer Kette (130 cm) in der Mitte; '
    'Oberarme senkrecht, leicht nach außen (Hände 52 cm auseinander), Ellbogen 110°, Griffe über der Stirn '
    f'({grip(_CH["A"])[2]:.0f} cm); die Ketten hängen neben den Schultern, die Enden liegen am Boden.',
    {'O': f'Ellbogen gestreckt, Griffe {grip(_CH["O"])[2]:.0f} cm; die Ketten heben sich Glied für Glied.',
     'A': 'Zurück; die Ketten legen sich wieder ab.'},
    'Oberarme, Rumpf, Beine.', 'Kopf, Schultern und Gesäß auf der Bank, Füße und Kettenenden am Boden.'),
   seq_of(_CH_KEYS),
   {'cam': [-2.8, 0.20, 0.80], 'target': [0.0, 0.20, 0.70], 'lens': 40},
   props=G.flachbank(0.0, FB_MID) + [CX['d_griff']('L'), CX['d_griff']('R')] + chain_props(),
   soll={'A': {'ellbogenR': (110, 3), 'griffR': (None, None, 77)},
         'O': {'ellbogenR': (0, 2), 'griffR': (None, None, 120)}})


HG = _load('ablauf_hinge')
HG['_bis'] = CF['_bis']


def one_db(p, c, axis=(1.0, 0.0, 0.0), pre='DB', half=0.0675, head=0.10):
    """Pose-Punkte einer Kurzhantel um die Griffmitte c entlang axis: Griffenden pre+A/B (Griff 13,5 cm), Außenkanten
    der Köpfe pre+C/D (Köpfe 10 cm lang)."""
    a = CX['_norm'](list(axis))
    p = dict(p)
    for k, sg, d in (('A', 1, half), ('B', -1, half), ('C', 1, half + head), ('D', -1, half + head)):
        e = [c[i] + sg * d * a[i] for i in range(3)]
        p.update({pre + k + 'x': round(e[0], 4), pre + k + 'y': round(e[1], 4), pre + k + 'z': round(e[2], 4)})
    return p


def one_db_props(pre='DB', r=0.055):
    """Kurzhantel 12,5 kg (kurzhantel.md): Griff Ø 33 mm zwischen A und B, Köpfe Ø 11 cm bis C bzw. D."""
    return [G.rohr('p:%sA' % pre, 'p:%sB' % pre, 0.0165, G.METALL, 0.8),
            G.rohr('p:%sA' % pre, 'p:%sC' % pre, r, '#24272F'), G.rohr('p:%sB' % pre, 'p:%sD' % pre, r, '#24272F')]


# ---------- #2742 Enges Drücken mit einer Kurzhantel ----------
# Quer über der Flachbank (ablauf_hinge.ht_body): Schultern auf dem Polster, Becken 44 cm, Knie 90°, Füße flach. Eine
# Kurzhantel (12,5 kg) waagerecht quer über der Brust, die Hände liegen zwischen den Köpfen und drücken nach außen gegen
# sie; Arme gestreckt; senkrecht bis auf die Brust senken, Ellbogen eng (zu den Füßen hin).
CD_HZ = 0.44


def cd_knee(ank):
    import messung
    return messung.winkel(HG['ht_body'](CD_HZ, ank), ROOT0)[0]['knieR']


CD_ANK = -1.0251                       # bis(lambda a: cd_knee(a) - 90.0, -1.4, -0.7): Knie 90°


def cd_pose(e):
    p = HG['ht_body'](CD_HZ, CD_ANK)
    S = [(joint(p, 'upperarmL')[i] + joint(p, 'upperarmR')[i]) / 2 for i in range(3)]
    y = S[1] - 0.08
    top = S[2] + math.sqrt((CA['_arm_len']('R') - 2e-3) ** 2 - 0.08 ** 2 - 0.125 ** 2)
    z = top + (0.66 - top) * (0.5 - 0.5 * math.cos(math.pi * e))
    for sd, sx in (('L', 1), ('R', -1)):
        p = CA['arm_exact'](p, sd, [sx * 0.04, y, z], [sx * 0.25, -1.0, -0.2])
    return one_db(p, [0.0, y, z + 0.01])


_CD, _CD_KEYS = _updown(cd_pose, s(1.4), s(0.2), s(1.4))
mv('ex-close-grip-dumbbell-press', _CD,
   ('Quer über der Flachbank: Schultern auf dem Polster, Hüfte gestreckt in Brückenstellung (Becken 44 cm), Knie 90°, '
    'Füße flach; eine Kurzhantel (12,5 kg) waagerecht quer über der Brust, die Hände liegen zwischen den Köpfen und '
    f'drücken nach außen gegen sie; Arme gestreckt ({grip(_CD["A"])[2]:.0f} cm).',
    {'O': 'Senkrecht bis auf die Brust (66 cm), Ellbogen eng zu den Füßen hin.',
     'A': 'Drücken bis zur Streckung.'},
    'Becken, Schultern auf dem Polster, Füße.', 'Schultern auf der Bank, Füße am Boden.'),
   seq_of(_CD_KEYS),
   {'cam': [-2.8, -0.2, 0.80], 'target': [0.0, -0.40, 0.65], 'lens': 32},
   props=HG['ht_bench']() + one_db_props(),
   soll={'A': {'griffR': (None, None, 115), 'becken': (None, None, 44), 'knieR': (90, 3)},
         'O': {'griffR': (None, None, 66), 'becken': (None, None, 44)}})


# ---------- #2743 Enges Bankdrücken mit der SZ-Stange ----------
# Flachbank (fb_body), SZ-Stange (je Seite 10-kg-Bumper) im Obergriff innen, Handmitten 25 cm. Arme senkrecht über den
# Schultern (Stange 120 cm, Beschreibung 112 berichtigt); senken mit den Ellbogen dicht am Rumpf leicht schräg zu den
# Füßen, bis die Stange die untere Brust berührt (69 cm: Brustkorb 67 cm hoch, Stange Ø 2,8 cm).
EZ_GX = 0.125
EZ_LOW = (0.30, 0.69)                   # Stangenmitte unten (y intern, Höhe)


def press_pose(p, e, gx, low, pole=(0.3, -1.0, -0.5)):
    """Stange (Pose-Punkt BB) von senkrecht über den Schultern (Arme gestreckt) bis low = (y, z), Kosinusverlauf."""
    S = joint(p, 'upperarmR')
    L = CA['_arm_len']('R') - 1e-4
    top = (S[1], S[2] + math.sqrt(L * L - (abs(S[0]) - gx) ** 2))
    c = 0.5 - 0.5 * math.cos(math.pi * e)
    y = top[0] + (low[0] - top[0]) * c
    z = top[1] + (low[1] - top[1]) * c
    for sd, sx in (('L', 1), ('R', -1)):
        p = CA['arm_exact'](p, sd, [sx * gx, y, z], [sx * pole[0], pole[1], pole[2]])
    return dict(p, BBx=0.0, BBy=round(y, 4), BBz=round(z, 4))


def ez_pose(e):
    return press_pose(fb_body(), round(e, 4), EZ_GX, EZ_LOW)


_EZ, _EZ_KEYS = _updown(ez_pose, s(1.4), s(0.2), s(1.4))
mv('ex-close-grip-ez-bar-press', _EZ,
   ('Rückenlage auf der Flachbank, Füße flach am Boden; SZ-Stange (je Seite 10 kg) im Obergriff innen, Handmitten '
    f'25 cm; Arme senkrecht, Stange {grip(_EZ["A"])[2]:.0f} cm.',
    {'O': 'Ellbogen dicht am Rumpf; Stange leicht schräg zu den Füßen bis auf die untere Brust (69 cm).',
     'A': 'Drücken bis zur Streckung.'},
    'Rücken, Kopf und Gesäß auf der Bank, Füße.', 'Ellbogen nicht abspreizen.'),
   seq_of(_EZ_KEYS),
   {'cam': [-2.8, 0.20, 0.80], 'target': [0.0, 0.20, 0.70], 'lens': 40},
   props=G.flachbank(0.0, FB_MID) + G.sz_stange('BB', 'x'),
   soll={'A': {'ellbogenR': (0, 4), 'griffR': (-12.5, None, 120)},
         'O': {'griffR': (None, None, 69)}})


# ---------- #2744 Kurzhantel-Kickback ----------
# Stand hüftbreit, Knie 20°, Rumpf 75° vor; Oberarme waagerecht nach hinten am Rumpf, Unterarme hängen, Neutralgriff
# mit zwei Kurzhanteln 8 kg (Achse nach vorn). Strecken bis der Arm ganz waagerecht ist: die Griffmitte schwenkt auf
# einem Viertelkreis (33 cm) bis auf Ellbogenhöhe. Mit Knie 20° und Rumpf 75° liegen die Hüftgelenke 92 cm und die
# Schultergelenke 104 cm hoch (Beschreibung 87/100 berichtigt), Ellbogen 104, Griff 71 → 104 cm.
DK_KNEE = 20.0
DK_LEAN = 71.9621                       # lean_param(75.0, DK_KNEE)


def db_axis_sag(p, sd):
    """Hantelachse im Neutralgriff senkrecht zum Unterarm in der Längsebene (hängt der Unterarm: nach vorn)."""
    E, H = joint(p, 'forearm' + sd), joint(p, 'hand' + sd)
    f = [H[i] - E[i] for i in range(3)]
    return CX['_norm']([0.0, f[2], -f[1]])


def dk_pose(e):
    p = st_body(DK_LEAN, None, DK_KNEE)
    for sd in 'LR':
        p = CX['fly_upper'](p, sd, CX['_norm']([0.16 if sd == 'L' else -0.16, 1.0, 0.0]), round(90.0 * (1 - e), 3),
                            [0.0, 0.0, -1.0])
        p = CA['twist_arms'](p, -90.0, sd)
    for sd in 'LR':
        p = one_db(p, world(grip(p, sd)), db_axis_sag(p, sd), pre='D' + sd, half=0.0665, head=0.088)
    return p


_DK, _DK_KEYS = _updown(dk_pose, s(0.8), s(0.4), s(1.6))
mv('ex-db-kickback', _DK,
   ('Stand hüftbreit, Knie 20°, Oberkörper 75° vor, Rücken gerade; zwei Kurzhanteln (8 kg) im Neutralgriff; Oberarme '
    f'waagerecht nach hinten am Rumpf (Ellbogen {joint(_DK["A"], "forearmR")[2] * 100:.0f} cm), Unterarme hängen '
    f'senkrecht (Griff {grip(_DK["A"])[2]:.0f} cm).',
    {'O': 'Ellbogen strecken, bis der Arm ganz waagerecht ist; die Hanteln schwenken auf einem Viertelkreis nach hinten '
          'oben bis auf Ellbogenhöhe; kurz halten.',
     'A': 'Zurück, Unterarme hängen.'},
    'Oberarme, Rumpf.', 'Füße am Boden.'),
   seq_of(_DK_KEYS),
   {'cam': [-2.7, 0.1, 0.90], 'target': [0.0, 0.0, 0.75], 'lens': 40},
   props=one_db_props('DL', 0.0475) + one_db_props('DR', 0.0475),
   soll={'A': {'ellbogenR': (90, 2), 'rumpf': (75, 2), 'knieR': (20, 2), 'schulterR': (None, None, 104),
               'griffR': (None, None, 71)},
         'O': {'ellbogenR': (0, 2), 'griffR': (None, None, 104)}})


# ---------- #2745 Negativbank: enges Drücken zum Skull Crusher ----------
# Hantelbank −15° (Kopf tiefer), Beine unter den Rollen eingehakt (wie ablauf_chest_fly #1981), Rücken und Kopf liegen
# auf dem Polster (bench_body). Langhantel (leicht) im Obergriff, Handmitten 40 cm. Arme senkrecht; Ellbogen beugen bis
# die Stange 3 cm über der Stirn liegt (Oberarme neigen sich dabei 22° zu den Füßen, Ellbogen 134°), dann schwenken die
# Oberarme zum Rumpf und die Stange gleitet über das Gesicht zur unteren Brust; drücken. Kamera vorn rechts (Scheiben
# verdecken im Profil Kopf und Stange).
DC_PIVOT = (0.05, 0.44)
DC_EXTRA, DC_LIFT, DC_NECK = 6.0, -0.004, 20.0


def dc_body():
    base = CX['lying'](-15, DC_PIVOT, feet='hook')
    p = bench_body(-15, DC_PIVOT, DC_EXTRA, DC_LIFT, DC_NECK)
    for k in ('thighL', 'thighR', 'shinL', 'shinR', 'footL', 'footR'):
        p[k] = base[k]
    return p


def dc_rollen():
    a = joint(CX['lying'](-15, DC_PIVOT, feet='hook'), 'footR')
    return (a[1] - 0.075, a[2] + 0.07)


DC_GX = 0.20
DC_FORE = (0.80, 0.594)                  # Stangenmitte 3 cm über der Stirn (Stirn 55 cm hoch bei y 0,80)
DC_CHEST = (0.37, 0.61)                  # Stangenmitte an der unteren Brust (Brust 59 cm hoch)


def dc_bar(p):
    g = [(world(grip(p, 'L'))[i] + world(grip(p, 'R'))[i]) / 2 for i in range(3)]
    return dict(p, BBx=0.0, BBy=round(g[1], 4), BBz=round(g[2], 4))


def dc_arc(elbow, tilt):
    """Oberarme um tilt Grad aus der Senkrechten zu den Füßen geneigt, Unterarme um elbow zum Kopf gebeugt."""
    a = math.radians(tilt)
    return dc_bar(axis_arms(dc_body(), elbow, DC_GX, u=[0.0, -math.sin(a), math.cos(a)], bend=[0.0, 1.0, 0.0]))


def dc_solve():
    """Ellbogen und Neigung der Oberarme, bei denen die Stange über der Stirn (DC_FORE) liegt (Newton)."""
    x = [130.0, 20.0]
    for _ in range(12):
        q = dc_arc(*x)
        r = [q['BBy'] - DC_FORE[0], q['BBz'] - DC_FORE[1]]
        J = []
        for k in range(2):
            d = list(x)
            d[k] += 0.5
            qq = dc_arc(*d)
            J.append([(qq['BBy'] - q['BBy']) / 0.5, (qq['BBz'] - q['BBz']) / 0.5])
        det = J[0][0] * J[1][1] - J[1][0] * J[0][1]
        x = [x[0] - (r[0] * J[1][1] - r[1] * J[1][0]) / det, x[1] - (J[0][0] * r[1] - J[0][1] * r[0]) / det]
    return x


DC_E1, DC_T1 = 134.4283, 21.9212          # dc_solve()


def dc_crush(e):
    return dc_arc(round(DC_E1 * e, 3), round(DC_T1 * e, 3))


def dc_glide(t):
    p = dc_body()
    F = dc_crush(1.0)
    c = 0.5 - 0.5 * math.cos(math.pi * t)
    y = F['BBy'] + (DC_CHEST[0] - F['BBy']) * c
    z = F['BBz'] + (DC_CHEST[1] - F['BBz']) * c + 0.04 * math.sin(math.pi * c)
    for sd, sx in (('L', 1), ('R', -1)):
        pole = CX['_norm']([sx * (0.1 + 0.2 * c), -c, 1.0 - 1.5 * c])
        p = CA['arm_exact'](p, sd, [sx * DC_GX, y, z], pole)
    return dict(p, BBx=0.0, BBy=round(y, 4), BBz=round(z, 4))


def dc_press(e):
    return press_pose(dc_body(), round(1 - e, 4), DC_GX, DC_CHEST)


def dc_keys():
    n1, n2, n3, n4 = s(1.2), s(1.2), s(1.4), s(0.6)
    keys = []
    for f in range(0, n1, max(1, n1 // 5)):
        keys.append((f, 'A' if f == 0 else 'S%d' % f, dc_crush(round(0.5 - 0.5 * math.cos(math.pi * f / n1), 4))))
    t0 = n1
    for f in range(0, n2, max(1, n2 // 5)):
        keys.append((t0 + f, 'F' if f == 0 else 'G%d' % (t0 + f), dc_glide(round(f / n2, 4))))
    t0 += n2
    for f in range(0, n3, max(1, n3 // 5)):
        keys.append((t0 + f, 'C' if f == 0 else 'P%d' % (t0 + f), dc_press(round(0.5 - 0.5 * math.cos(math.pi * f / n3), 4))))
    t0 += n3
    keys.append((t0, 'T', dc_press(1.0)))
    return timed(keys, t0 + n4)


_DC, _DC_KEYS = dc_keys()
mv('ex-decline-close-grip-bench-to-skull-crusher', _DC,
   ('Negativbank −15° (Kopf tiefer), Beine unter den Rollen eingehakt; Rücken und Kopf auf dem Polster; leichte '
    'Langhantel im Obergriff, Handmitten 40 cm; Arme senkrecht, Stange über der Brust.',
    {'F': 'Ellbogen beugen, die Stange im Bogen bis 3 cm über die Stirn.',
     'C': 'Oberarme schwenken zum Rumpf, die Stange gleitet über das Gesicht zur unteren Brust.',
     'T': 'Drücken bis zur Streckung; oben kurz halten.'},
    'Rumpf und Kopf auf der Bank, Beine eingehakt.', 'Rücken und Kopf auf der Bank.'),
   seq_of(_DC_KEYS),
   {'cam': [-2.3, -1.3, 1.40], 'target': [0.0, 0.45, 0.60], 'lens': 36},
   props=G.hantelbank(-15, 0.0, DC_PIVOT, rollen=dc_rollen()) + G.langhantel('BB', scheibe=LIGHT_PLATE),
   soll={'A': {'ellbogenR': (0, 3), 'knieR': (90, 3)}, 'F': {'griffR': (None, None, 59)},
         'C': {'griffR': (None, None, 61)}, 'T': {'ellbogenR': (0, 3)}})


def tilt_arc(p, elbow, tilt, gx, hx=None):
    """Oberarme um tilt Grad aus der Senkrechten zu den Füßen geneigt, Unterarme um elbow zum Kopf gebeugt (Griffe bei
    ±gx bzw. ±hx); Pose-Punkt BB in der Mitte der Griffe."""
    a = math.radians(tilt)
    return dc_bar(axis_arms(p, elbow, gx, u=[0.0, -math.sin(a), math.cos(a)], bend=[0.0, 1.0, 0.0], hx=hx))


def solve_arc(p, gx, hx, target, x0=(130.0, 20.0)):
    """Ellbogen und Neigung (tilt_arc), bei denen die Griffmitte bei target = (y intern, Höhe) liegt (Newton)."""
    x = list(x0)
    for _ in range(12):
        q = tilt_arc(p, *x, gx, hx)
        r = [q['BBy'] - target[0], q['BBz'] - target[1]]
        J = []
        for k in range(2):
            d = list(x)
            d[k] += 0.5
            qq = tilt_arc(p, *d, gx, hx)
            J.append([(qq['BBy'] - q['BBy']) / 0.5, (qq['BBz'] - q['BBz']) / 0.5])
        det = J[0][0] * J[1][1] - J[1][0] * J[0][1]
        x = [x[0] - (r[0] * J[1][1] - r[1] * J[1][0]) / det, x[1] - (J[0][0] * r[1] - J[0][1] * r[0]) / det]
    return x


# ---------- #2746 Negativbank: Trizepsstrecken mit Kurzhanteln ----------
# Wie #2745 gelagert; zwei Kurzhanteln (12,5 kg) im Neutralgriff, Arme senkrecht über den Schultern. Senken neben die
# Ohren: Griffmitten 56 cm hoch neben dem Kopf (Hantelköpfe reichen bis auf Ohrhöhe). Mit senkrechten Oberarmen kämen die
# Hanteln nicht neben den Kopf (der Ellbogen müsste über 160° beugen): die Oberarme neigen sich 29° zu den Füßen,
# Ellbogen 145°. Hände 50 cm auseinander, damit die Hanteln neben dem Helm vorbeigehen.
DT_HX = 0.25                            # Helm reicht 19 cm zur Seite, Hantelköpfe Ø 11 cm
DT_E1, DT_T1 = 144.7184, 28.5240          # solve_arc(dc_body(), DT_HX, DT_HX, (0.76, 0.56))


def dt_pose(e):
    p = tilt_arc(dc_body(), round(DT_E1 * e, 3), round(DT_T1 * e, 3), DT_HX, DT_HX)
    for sd in 'LR':
        p = one_db(p, world(grip(p, sd)), db_axis_sag(p, sd), pre='D' + sd)
    return p


_DT, _DT_KEYS = _updown(dt_pose, s(1.4), s(0.2), s(1.4))
mv('ex-decline-dumbbell-triceps-extension', _DT,
   ('Negativbank −15° (Kopf tiefer), Beine unter den Rollen eingehakt; Rücken und Kopf auf dem Polster; zwei Kurzhanteln '
    f'im Neutralgriff, Arme senkrecht über den Schultern (Griffe {grip(_DT["A"])[2]:.0f} cm).',
    {'O': 'Ellbogen beugen, die Hanteln im Bogen neben die Ohren; die Oberarme neigen sich dabei zu den Füßen.',
     'A': 'Strecken bis über die Schultern.'},
    'Rumpf und Kopf auf der Bank, Beine eingehakt.', 'Rücken und Kopf auf der Bank.'),
   seq_of(_DT_KEYS),
   {'cam': [-2.3, -1.3, 1.40], 'target': [0.0, 0.45, 0.60], 'lens': 36},
   props=G.hantelbank(-15, 0.0, DC_PIVOT, rollen=dc_rollen()) + one_db_props('DL') + one_db_props('DR'),
   soll={'A': {'ellbogenR': (0, 3), 'knieR': (90, 3)}, 'O': {'ellbogenR': (141, 3), 'griffR': (None, None, 56)}})


# ---------- #2747 Negativbank: Trizepsstrecken mit der SZ-Stange ----------
# Wie #2745 gelagert; SZ-Stange im engen Obergriff (Handmitten 25 cm), Arme senkrecht zum Boden. Die Stange senkt sich im
# Bogen bis 3 cm über die Stirn; mit senkrechten Oberarmen liefe sie hinter dem Kopf vorbei, daher neigen sich die
# Oberarme 22° zu den Füßen (Ellbogen 134°).
SE_E1, SE_T1 = 134.3812, 21.8530          # solve_arc(dc_body(), EZ_GX, None, DC_FORE)


def se_pose(e):
    return tilt_arc(dc_body(), round(SE_E1 * e, 3), round(SE_T1 * e, 3), EZ_GX)


_SE, _SE_KEYS = _updown(se_pose, s(1.4), s(0.2), s(1.4))
mv('ex-decline-ez-bar-triceps-extension', _SE,
   ('Negativbank −15° (Kopf tiefer), Beine unter den Rollen eingehakt; Rücken und Kopf auf dem Polster; SZ-Stange im '
    f'engen Obergriff (Handmitten 25 cm), Arme senkrecht zum Boden (Stange {grip(_SE["A"])[2]:.0f} cm).',
    {'O': 'Ellbogen beugen, die Stange im Bogen bis 3 cm über die Stirn; die Oberarme neigen sich dabei leicht zu den Füßen.',
     'A': 'Strecken bis die Arme wieder senkrecht stehen.'},
    'Rumpf und Kopf auf der Bank, Beine eingehakt.', 'Rücken und Kopf auf der Bank.'),
   seq_of(_SE_KEYS),
   {'cam': [-2.3, -1.3, 1.40], 'target': [0.0, 0.45, 0.60], 'lens': 36},
   props=G.hantelbank(-15, 0.0, DC_PIVOT, rollen=dc_rollen()) + G.sz_stange('BB', 'x'),
   soll={'A': {'ellbogenR': (0, 3), 'knieR': (90, 3)}, 'O': {'ellbogenR': (134, 3), 'griffR': (None, None, 59)}})


# ---------- #2748 Drag Pushdown ----------
# Stand hüftbreit 50 cm vor dem Turm (Rolle hoch, Trizepsseil) mit Blick zum Turm, Rumpf 15° vor. Oberarme 20° hinter
# der Rumpflinie (Ellbogen 10 cm dahinter), Ellbogen 110°: die Unterarme zeigen waagerecht nach vorn, Hände 110 cm hoch,
# etwa 10 cm vor der Brust (Beschreibung 125 cm und 5 cm: das ginge nur mit Ellbogen 135°). Die Hände gleiten dicht am Rumpf
# nach unten hinten bis neben die Hüften, 5 cm hinter die Hüftgelenke; die Ellbogen wandern dabei nach hinten.
DP_LEAN = 15.1469                       # lean_param(15.0, 3.0)
DP_ROLLE = (0.0, -0.50, 2.10)                # 50 cm vor den Füßen (Beschreibung 30: Kopf im Turm)


def dp_start():
    p = st_body(DP_LEAN)
    ut, f = trunk_dirs(p)
    a = math.radians(20.0)
    for sd, sx in (('L', 1), ('R', -1)):
        u = [-ut[i] * math.cos(a) - f[i] * math.sin(a) for i in range(3)]       # nach unten, 20° nach hinten
        u = CX['_norm']([u[0] + sx * 0.12, u[1], u[2]])
        p = CX['fly_upper'](p, sd, u, 110.0, [0.0, -1.0, 0.0])
        p = CA['twist_arms'](p, -90.0, sd)
    return p


def dp_targets():
    p = st_body(DP_LEAN)
    A = {sd: world(grip(dp_start(), sd)) for sd in 'LR'}
    H = joint(p, 'thighR')
    O = {sd: [sx * 0.21, H[1] + 0.05, 0.85] for sd, sx in (('L', 1), ('R', -1))}
    return A, O


DP_A, DP_O = dp_targets()


def dp_pose(e):
    e = round(e, 4)
    if e == 0:
        p = dp_start()
    else:
        p = st_body(DP_LEAN)
        for sd, sx in (('L', 1), ('R', -1)):
            a, o = DP_A[sd], DP_O[sd]
            cx = math.sin(math.pi / 2 * min(1.0, 1.6 * e))                          # erst nach außen
            t = [a[0] + (o[0] - a[0]) * cx, a[1] + (o[1] - a[1]) * e, a[2] + (o[2] - a[2]) * e]
            p = CA['arm_exact'](p, sd, t, [sx * 0.5, 1.0, -0.2])
            p = CA['twist_arms'](p, -90.0, sd)
    return rope_at(p, DP_ROLLE)


_DP, _DP_KEYS = _updown(dp_pose, s(0.9), s(0.4), s(1.5))
_dp_t = turm_y(DP_ROLLE, 'p:RC', last=3, hinten=False)
mv('ex-drag-pushdown', _DP,
   ('Kabelturm, Rolle hoch (210 cm), Trizepsseil; Stand hüftbreit 50 cm vor dem Turm mit Blick zum Turm, Oberkörper 15° '
    'vor, Brust hoch; Oberarme hinter der Rumpflinie (Ellbogen 10 cm dahinter), Ellbogen 110°, Hände '
    f'{grip(_DP["A"])[2]:.0f} cm hoch, etwa 10 cm vor der Brust.',
    {'O': 'Die Hände gleiten dicht am Rumpf nach unten und hinten bis neben die Hüften (85 cm, 5 cm hinter den '
          'Hüftgelenken); die Ellbogen wandern nach hinten; kurz halten.',
     'A': 'Zurück vor die Brust.'},
    'Rumpf, Beine.', 'Füße am Boden.'),
   seq_of(_DP_KEYS),
   {'cam': [-3.0, 0.3, 1.20], 'target': [0.0, -0.10, 1.05], 'lens': 32},
   props=G.mit_seil(_dp_t, seil_len(_DP['A'], DP_ROLLE, 'RC')) + rope_props(),
   soll={'A': {'ellbogenR': (110, 3), 'rumpf': (15, 2)},
         'O': {'griffR': (None, None, 85), 'rumpf': (15, 2)}})


# ---------- #2749 Einarmiges Trizepsstrecken mit Kurzhantel im Sitz ----------
# Hantelbank, Lehne 85°, Sitz 15°; aufrecht mit dem Rücken an der Lehne (Schultergelenke 104 cm), Knie 90°, Füße flach;
# linke Hand auf dem linken Knie. Rechter Arm senkrecht gestreckt, Kurzhantel (12,5 kg) im Neutralgriff. Senken hinter
# den Kopf: das Lehnenpolster reicht bis 129 cm, die Hantel senkt sich daher nach hinten außen neben die Lehne
# (Griffmitte 118 cm). Gestreckt 165 cm (Beschreibung 170: Schultergelenke 104 plus Arm 61). Kamera rechts vorn (von
# hinten verdeckt die Lehne den Arm).
SB_FEET = 0.3761                        # Knie 90°
SB_OUT = 0.55                           # Unterarm schwenkt nach hinten und so weit nach außen


def sb_body():
    return bench_body(85, (0.0, 0.44), 0.0, 0.0, 0.0, feet_y=SB_FEET, feet_x=0.20)


def sb_arm(p, elbow, sd='R'):
    sx = 1 if sd == 'L' else -1
    b = CX['_norm']([sx * SB_OUT, 1.0, 0.0])
    p = CX['fly_upper'](p, sd, [0.0, 0.0, 1.0], elbow, b)
    return one_db(p, world(grip(p, sd)), db_axis_sag(p, sd), pre='D' + sd)


SB_LOW = bis(lambda e: grip(sb_arm(sb_body(), e))[2] - 118.0, 90.0, 160.0)


def sb_pose(e):
    return sb_arm(knee_on(sb_body(), 'L'), round(SB_LOW * e, 3))


_SB, _SB_KEYS = _updown(sb_pose, s(1.4), s(0.2), s(1.4))
mv('ex-dumbbell-one-arm-triceps-extension', _SB,
   ('Hantelbank, Lehne 85°: aufrecht, Rücken an der Lehne, Knie 90°, Füße flach; linke Hand auf dem linken Knie; rechter '
    f'Arm senkrecht gestreckt, Kurzhantel im Neutralgriff ({grip(_SB["A"])[2]:.0f} cm).',
    {'O': 'Der Oberarm bleibt senkrecht, der Unterarm senkt die Hantel im Halbkreis hinter den Kopf und neben die Lehne '
          '(118 cm).',
     'A': 'Strecken bis über die Schulter.'},
    'Oberarm, Rumpf an der Lehne, linker Arm.', 'Gesäß im Sitz, Rücken an der Lehne, Füße am Boden.'),
   seq_of(_SB_KEYS),
   {'cam': [-2.6, -1.0, 1.40], 'target': [0.0, 0.0, 1.05], 'lens': 36},
   props=G.hantelbank(85, 15, (0.0, 0.44)) + one_db_props('DR'),
   soll={'A': {'ellbogenR': (0, 3), 'knieR': (90, 3), 'schulterR': (None, None, 104)},
         'O': {'griffR': (None, None, 118)}})


# ---------- #2750 Skull Crusher mit Kurzhanteln ----------
# Flachbank (fb_body), zwei Kurzhanteln (12,5 kg) im Neutralgriff; Oberarme senkrecht, Hände 48 cm auseinander, damit
# die Hanteln neben dem Kopf vorbeigehen. Gestreckt 120 cm (Beschreibung 112 berichtigt); die Unterarme senken die
# Hanteln im Bogen um die Ellbogen neben die Ohren (Griffmitten 65 cm, Ellbogen etwa 136°).
DS_HX = 0.24                            # Helm reicht 18 cm zur Seite, Hantelköpfe Ø 11 cm


def ds_arms(p, elbow, hx=DS_HX, axis=None):
    p = axis_arms(p, elbow, hx, u=[0.0, 0.0, 1.0], bend=[0.0, 1.0, 0.0], hx=hx)
    for sd in 'LR':
        p = one_db(p, world(grip(p, sd)), axis or db_axis_sag(p, sd), pre='D' + sd)
    return p


DS_LOW = bis(lambda e: grip(ds_arms(fb_body(), e))[2] - 65.0, 90.0, 160.0)


def ds_pose(e):
    return ds_arms(fb_body(), round(DS_LOW * e, 3))


_DS, _DS_KEYS = _updown(ds_pose, s(1.4), s(0.2), s(1.4))
mv('ex-dumbbell-skull-crushers', _DS,
   ('Rückenlage auf der Flachbank, Füße flach am Boden; zwei Kurzhanteln im Neutralgriff, Arme senkrecht (Hanteln '
    f'{grip(_DS["A"])[2]:.0f} cm).',
    {'O': 'Die Oberarme bleiben senkrecht; die Unterarme senken die Hanteln im Bogen um die Ellbogen neben die Ohren '
          '(65 cm).',
     'A': 'Strecken bis die Arme senkrecht stehen.'},
    'Oberarme, Rumpf, Beine.', 'Kopf, Schultern und Gesäß auf der Bank, Füße am Boden.'),
   seq_of(_DS_KEYS),
   {'cam': [-2.8, 0.20, 0.80], 'target': [0.0, 0.20, 0.70], 'lens': 40},
   props=G.flachbank(0.0, FB_MID) + one_db_props('DL') + one_db_props('DR'),
   soll={'A': {'ellbogenR': (0, 2), 'griffR': (None, None, 120)},
         'O': {'griffR': (None, None, 65)}})


# ---------- #2751 Trizepsstrecken mit Kurzhanteln im Obergriff ----------
# Flachbank (fb_body), zwei Kurzhanteln im Obergriff, Hantelachsen in einer Linie quer (Hände 40 cm auseinander, innere
# Köpfe 6 cm auseinander). Oberarme senkrecht, gestreckt 120 cm. Neben die Ohren kommen quer liegende Hanteln nicht
# (die inneren Köpfe lägen im Kopf): die Unterarme senken sie im Bogen um die Ellbogen bis knapp über den Kopf
# (Griffmitten 85 cm, 3 cm über dem Helm; Beschreibung 68 neben den Ohren berichtigt).
DO_HX = 0.20
DO_LOW = bis(lambda e: grip(ds_arms(fb_body(), e, DO_HX, (1.0, 0.0, 0.0)))[2] - 85.0, 60.0, 140.0)


def do_pose(e):
    p = ds_arms(fb_body(), round(DO_LOW * e, 3), DO_HX, (1.0, 0.0, 0.0))
    return CA['twist_arms'](p, -90.0)


_DO, _DO_KEYS = _updown(do_pose, s(1.4), s(0.2), s(1.4))
mv('ex-dumbbell-tricep-extension-pronated-grip', _DO,
   ('Rückenlage auf der Flachbank, Füße flach am Boden; zwei Kurzhanteln im Obergriff, Hantelachsen in einer Linie quer '
    f'(Hände 40 cm auseinander); Arme senkrecht (Hanteln {grip(_DO["A"])[2]:.0f} cm).',
    {'O': 'Die Oberarme bleiben senkrecht; die Unterarme senken die Hanteln im Bogen bis knapp über den Kopf (85 cm).',
     'A': 'Strecken bis die Arme senkrecht stehen.'},
    'Oberarme, Rumpf, Beine.', 'Kopf, Schultern und Gesäß auf der Bank, Füße am Boden.'),
   seq_of(_DO_KEYS),
   {'cam': [-2.8, 0.20, 0.80], 'target': [0.0, 0.20, 0.70], 'lens': 40},
   props=G.flachbank(0.0, FB_MID) + one_db_props('DL') + one_db_props('DR'),
   soll={'A': {'ellbogenR': (0, 2), 'griffR': (None, None, 120)},
         'O': {'griffR': (None, None, 85)}})


# ---------- #2752 Trizepsstrecken mit einer Kurzhantel über Kopf (stehend) ----------
# Wie ex-trioverhead: Stand, Fersen 30 cm; eine Kurzhantel (20 kg) senkrecht, beide Handflächen von unten an der oberen
# Scheibe (unter_scheibe, Handgelenke nach hinten geklappt). Arme gestreckt über dem Kopf (Hände 198 cm: Schulter-
# gelenke 142 plus Arm, Beschreibung berichtigt); Ellbogen beugen bis 130°, die Hantel senkt sich im Bogen hinter den Kopf
# (Hände 158 cm, 23 cm hinter den Schultergelenken), die Oberarme bleiben neben dem Kopf.
TO_FEET = {'L': (0.15, 0.0), 'R': (-0.15, 0.0)}
TO_HX = 0.035
TO_POLE = (0.3, -0.6, 1.0)


def to_body():
    return st_body(0.0, TO_FEET)


def to_ends():
    p = to_body()
    S = joint(p, 'upperarmR')
    L = CA['_arm_len']('R') - 1e-4
    T = [-TO_HX, S[1], S[2] + math.sqrt(L * L - (abs(S[0]) - TO_HX) ** 2)]
    l1 = CA['_blen']('upperarmR')
    l2 = CA['_arm_len']('R') - l1
    d = math.sqrt(l1 * l1 + l2 * l2 - 2 * l1 * l2 * math.cos(math.radians(50.0)))
    dx, dz = abs(S[0]) - TO_HX, 1.52 - S[2]
    B = [-TO_HX, S[1] + math.sqrt(max(0.0, d * d - dx * dx - dz * dz)), 1.52]
    q = CA['arm_exact'](p, 'R', B, [-TO_POLE[0], TO_POLE[1], TO_POLE[2]])
    return T, B, joint(q, 'forearmR')


TO_T, TO_B, TO_C = to_ends()


def to_grip(e):
    """Griff (rechts) auf dem Bogen um den Ellbogen der Endlage, von oben (e = 0) nach hinten unten (e = 1)."""
    a0 = math.atan2(TO_T[2] - TO_C[2], TO_T[1] - TO_C[1])
    a1 = math.atan2(TO_B[2] - TO_C[2], TO_B[1] - TO_C[1])
    r0 = math.hypot(TO_T[1] - TO_C[1], TO_T[2] - TO_C[2])
    r1 = math.hypot(TO_B[1] - TO_C[1], TO_B[2] - TO_C[2])
    a, r = a0 + (a1 - a0) * e, r0 + (r1 - r0) * e
    return [-TO_HX, TO_C[1] + r * math.cos(a), TO_C[2] + r * math.sin(a)]


def to_pose(e):
    p = to_body()
    e = round(e, 4)
    g = to_grip(e)
    for sd, sx in (('L', 1), ('R', -1)):
        p = CA['arm_exact'](p, sd, [sx * TO_HX, g[1], g[2]], [sx * TO_POLE[0], TO_POLE[1], TO_POLE[2]])
    return unter_scheibe(p, 0.07, 0.12)


_TO, _TO_KEYS = _updown(to_pose, s(1.4), s(0.2), s(1.2), hold0=s(0.2))
mv('ex-dumbbell-triceps-extension', _TO,
   ('Stand, Fersen 30 cm, Bauch fest; eine Kurzhantel (20 kg) senkrecht, beide Handflächen von unten an der oberen '
    f'Scheibe; Arme gestreckt über dem Kopf (Griff {grip(_TO["A"])[2]:.0f} cm).',
    {'O': 'Ellbogen beugen bis 130°, die Oberarme bleiben neben dem Kopf; die Hantel senkt sich im Bogen hinter den Kopf '
          '(158 cm).',
     'A': 'Strecken bis über den Kopf; oben kurz halten.'},
    'Oberarme, Rumpf, Beine.', 'Füße am Boden.'),
   seq_of(_TO_KEYS),
   {'cam': [-3.0, -0.3, 1.60], 'target': [0.0, 0.05, 1.18], 'lens': 34},
   props=one_db_props('DB', 0.065),
   soll={'A': {'ellbogenR': (0, 3), 'rumpf': (0, 2)},
         'O': {'ellbogenR': (130, 3), 'griffR': (None, None, 158), 'rumpf': (0, 2)}})


# ---------- #2753 Tate Press mit Kurzhanteln ----------
# Flachbank (fb_body), zwei Kurzhanteln (12,5 kg) im Obergriff quer in einer Linie, innere Enden berühren sich (Hände
# 33,5 cm auseinander über der Brustmitte, 119 cm). Beim Senken gehen die Ellbogen seitlich nach außen,
# die Hanteln kippen mit den inneren Enden 45° nach unten und setzen mit den inneren Köpfen auf der Brust auf (Brust
# 60–66 cm): die Griffmitten bleiben dabei 76 cm hoch (Beschreibung 64 berichtigt: mit den Griffen auf der Brust lägen
# die gekippten inneren Köpfe in der Brust).
TP2_HX = 0.1675
TP2_LOW = 0.76
TP2_TILT = 45.0
TP2_DY = 0.13                           # Hände über der Brustmitte, 13 cm fußwärts der Schultergelenke


def tt_pose(e):
    e = round(e, 4)
    p = fb_body()
    S = joint(p, 'upperarmR')
    L = CA['_arm_len']('R') - 1e-4
    y = S[1] - TP2_DY
    top = S[2] + math.sqrt(L * L - (abs(S[0]) - TP2_HX) ** 2 - TP2_DY ** 2)
    c = 0.5 - 0.5 * math.cos(math.pi * e)
    z = top + (TP2_LOW - top) * e
    b = math.radians(TP2_TILT * c)
    for sd, sx in (('L', 1), ('R', -1)):
        p = CA['arm_exact'](p, sd, [sx * TP2_HX, y, z], [sx * 1.0, 0.1, 0.3 - 0.3 * c])
    p = CA['twist_arms'](p, -90.0)
    for sd, sx in (('L', 1), ('R', -1)):
        p = one_db(p, world(grip(p, sd)), [-sx * math.cos(b), 0.0, -math.sin(b)], pre='D' + sd)
    return p


_TT, _TT_KEYS = _updown(tt_pose, s(1.4), s(0.2), s(1.4))
mv('ex-dumbell-tate-press', _TT,
   ('Rückenlage auf der Flachbank, Füße flach am Boden; zwei Kurzhanteln im Obergriff quer in einer Linie, die inneren '
    f'Enden berühren sich; Arme senkrecht (Hanteln {grip(_TT["A"])[2]:.0f} cm).',
    {'O': 'Die Ellbogen gehen seitlich nach außen, die Hände senkrecht nach unten; die Hanteln kippen mit den inneren Enden '
          'nach unten und setzen mit den inneren Köpfen auf der Brust auf.',
     'A': 'Strecken; die Hanteln richten sich wieder waagerecht aus.'},
    'Rumpf, Beine.', 'Kopf, Schultern und Gesäß auf der Bank, Füße am Boden.'),
   seq_of(_TT_KEYS),
   {'cam': [-2.4, -1.2, 0.90], 'target': [0.0, 0.25, 0.75], 'lens': 36},
   props=G.flachbank(0.0, FB_MID) + one_db_props('DL') + one_db_props('DR'),
   soll={'A': {'ellbogenR': (0, 3), 'griffR': (None, None, 119)},
         'O': {'griffR': (None, None, 76)}})


# ---------- #2754 Skull Crusher mit der SZ-Stange ----------
# Wie ex-skullcrusher: Flachbank, SZ-Stange (25 kg) im Obergriff an den inneren Knicken (Handmitten 25 cm); Arme
# senkrecht über den Schultern (120 cm, Beschreibung 112 berichtigt); Ellbogen 0 → 110°, die Stange beschreibt einen
# Bogen um die Ellbogen bis knapp über den Kopf (77 cm, Beschreibung 70 berichtigt).
def ezs_pose(e):
    return bar_pt(vert_arms(fb_body(), round(110.0 * e, 3), EZ_GX))


_EZS, _EZS_KEYS = _updown(ezs_pose, s(1.4), s(0.2), s(1.2), hold0=s(0.2))
mv('ex-ez-bar-skullcrusher', _EZS,
   ('Rückenlage auf der Flachbank, Füße flach am Boden; SZ-Stange im Obergriff an den inneren Knicken (Handmitten 25 cm); '
    f'Arme senkrecht über den Schultern (Stange {grip(_EZS["A"])[2]:.0f} cm).',
    {'O': f'Ellbogen beugen bis 110°, die Oberarme bleiben senkrecht; die Stange im Bogen bis knapp über den Kopf '
          f'({grip(_EZS["O"])[2]:.0f} cm).',
     'A': 'Strecken; oben kurz halten.'},
    'Oberarme, Rumpf, Beine.', 'Kopf, Schultern und Gesäß auf der Bank, Füße am Boden.'),
   seq_of(_EZS_KEYS),
   {'cam': [-2.4, -1.2, 1.20], 'target': [0.0, 0.40, 0.75], 'lens': 36},
   props=G.flachbank(0.0, FB_MID) + G.sz_stange('BB', 'x'),
   soll={'A': {'ellbogenR': (0, 2), 'griffR': (None, None, 120)},
         'O': {'ellbogenR': (110, 2), 'griffR': (None, None, 77)}})


# ---------- #2755 Skull Crusher am Boden ----------
# Rückenlage auf der Matte (ablauf_core_flexion.cf_base), Knie 90°, Füße flach; SZ-Stange mit Scheiben Ø 25 cm im
# Obergriff (Handmitten 25 cm), Arme senkrecht über den Schultern (Stange 70 cm). Ellbogen beugen, die Oberarme kippen
# zum Kopf; die Scheiben setzen 25 cm hinter dem Scheitel auf (Stangenmitte 12,5 cm, 53 cm hinter den Schultergelenken).
# Dorthin reicht der Arm nur mit Oberarmen 56° zum Kopf gekippt und Ellbogen 59° (Beschreibung: 20° gekippt).
FS_E1, FS_T1 = 59.2846, -55.9473        # solve_arc(fs_body(), EZ_GX, None, (0.53, 0.125), x0=(60, -60))


def fs_body():
    return CF['cf_base'](90.0)


def fs_pose(e):
    return tilt_arc(fs_body(), round(FS_E1 * e, 3), round(FS_T1 * e, 3), EZ_GX)


_FS, _FS_KEYS = _updown(fs_pose, s(1.3), s(0.4), s(1.5))
mv('ex-floor-skull-crusher', _FS,
   ('Rückenlage auf der Matte, Knie 90°, Füße flach; SZ-Stange mit Scheiben Ø 25 cm im Obergriff (Handmitten 25 cm); '
    f'Arme senkrecht über den Schultern (Stange {grip(_FS["A"])[2]:.0f} cm über dem Boden).',
    {'O': 'Ellbogen beugen, die Oberarme kippen zum Kopf; die Scheiben setzen 25 cm hinter dem Kopf auf (Stange '
          '12,5 cm); kurz absetzen.',
     'A': 'Strecken bis die Arme senkrecht stehen.'},
    'Rumpf, Beine.', 'Kopf, Schultern, Becken und Füße am Boden.'),
   seq_of(_FS_KEYS),
   {'cam': [-2.6, 0.2, 0.60], 'target': [0.0, 0.10, 0.30], 'lens': 30},
   props=[G.matte((0.0, -0.20), laengs='y')] + G.sz_stange('BB', 'x', scheibe=(0.125, 0.05, '#24272F')),
   soll={'A': {'ellbogenR': (0, 2), 'knieR': (90, 3), 'griffR': (None, None, 70)},
         'O': {'griffR': (None, None, 12.5), 'ellbogenR': (59, 3)}})


# ---------- #2756 Trizepsstrecken am hohen Kabelkreuz ----------
# Doppelturm, Rollen 210 cm, je ein Einhandgriff; Stand mittig zwischen den Türmen (Rollen 120 cm seitlich), die Kabel
# kreuzen sich vor dem Gesicht (rechte Hand am Kabel des linken Turms). Oberarme waagerecht auf Schulterhöhe, 30° vor der
# Schulterebene; Ellbogen 90°, die Unterarme zeigen schräg nach vorn oben innen, Hände vor der Stirn (165 cm, 34 cm vor
# den Schultern). Die Unterarme strecken nach außen, bis die Arme gestreckt waagerecht stehen: Hände 53 cm seitlich der
# Schultergelenke auf Schulterhöhe.
HX_ROLLE = 1.20


def hx_pose(e):
    p = st_body()
    a = math.radians(30.0)
    for sd, sx in (('L', 1), ('R', -1)):
        u = [sx * math.cos(a), -math.sin(a), 0.0]
        b = CX['_norm']([-sx * math.sin(a) * 0.707, -math.cos(a) * 0.707, 0.707])
        p = CX['fly_upper'](p, sd, u, round(90.0 * (1 - e), 3), b)
    return CA['twist_arms'](p, -90.0)


_HX, _HX_KEYS = _updown(hx_pose, s(1.0), s(0.3), s(1.7))
_hx_l = G.kabelturm([HX_ROLLE, 0.0, 2.10], 'links', 'handR', last=2, seil_id='seilL')
_hx_r = G.kabelturm([-HX_ROLLE, 0.0, 2.10], 'rechts', 'handL', last=2, seil_id='seilR')
mv('ex-high-cable-cross-tricep-extention', _HX,
   ('Doppelturm, Rollen 210 cm, Einhandgriffe; Stand mittig, die Kabel kreuzen sich vor dem Gesicht; Oberarme waagerecht '
    'auf Schulterhöhe, 30° vor der Schulterebene; Ellbogen 90°, Hände vor der Stirn '
    f'({grip(_HX["A"])[2]:.0f} cm).',
    {'O': 'Die Unterarme strecken nach außen, bis die Arme waagerecht gestreckt sind: Hände 53 cm seitlich der Schultern '
          'auf Schulterhöhe; kurz halten.',
     'A': 'Zurück vor die Stirn.'},
    'Oberarme, Rumpf, Beine.', 'Füße am Boden.'),
   seq_of(_HX_KEYS),
   {'cam': [0.0, -3.4, 1.50], 'target': [0.0, 0.0, 1.30], 'lens': 30},
   props=G.mit_seil(_hx_l, math.dist([HX_ROLLE, 0.0, 2.10], world(grip(_HX['A'], 'R'))))
   + G.mit_seil(_hx_r, math.dist([-HX_ROLLE, 0.0, 2.10], world(grip(_HX['A'], 'L'))))
   + [CX['d_griff']('L'), CX['d_griff']('R')],
   soll={'A': {'ellbogenR': (90, 2)},
         'O': {'ellbogenR': (0, 2), 'griffR': (None, None, 145)}})


# ---------- #2757 Trizepsstrecken mit Langhantel auf der Schrägbank 60° ----------
# Hantelbank, Lehne 60°, Sitz 15°; Rücken und Kopf an der Lehne, Füße flach. Leichte Langhantel im Obergriff, Handmitten
# 40 cm. Arme gestreckt über dem Kopf; lägen sie in Verlängerung des Rumpfes, stieße die Stange beim Senken in Kopf und
# Lehne: die Oberarme stehen 23° vor der Rumpflinie, und die Stange senkt sich im Halbkreis hinter den Kopf bis knapp
# über das obere Lehnenende (Stange 122 cm, 4 cm über der Lehnenkante, hinter dem Kopf; Ellbogen 104°).
IB_INC = 60.0
IB_PIVOT = (0.0, 0.44)


def ib_body():
    return bench_body(IB_INC, IB_PIVOT, 6.0, -0.004, 10.0)


def ib_arms(p, elbow, beta):
    return bar_pt(axis_arms(p, elbow, 0.20, u=tilt_front(p, beta)))


def solve2(f, target, x0, step=0.5, n=12):
    """Zwei Größen x so, dass f(x) = (y, z) den Zielpunkt trifft (Newton mit Differenzen)."""
    x = list(x0)
    for _ in range(n):
        q = f(*x)
        r = [q[0] - target[0], q[1] - target[1]]
        J = []
        for k in range(2):
            d = list(x)
            d[k] += step
            qq = f(*d)
            J.append([(qq[0] - q[0]) / step, (qq[1] - q[1]) / step])
        det = J[0][0] * J[1][1] - J[1][0] * J[0][1]
        x = [x[0] - (r[0] * J[1][1] - r[1] * J[1][0]) / det, x[1] - (J[0][0] * r[1] - J[0][1] * r[0]) / det]
    return x


IB_LOW, IB_BETA = 103.5889, 22.7001         # solve2(lambda e, b: (BBy, BBz) von ib_arms, (0.47, 1.22), (105, 30))


def ib_pose(e):
    return ib_arms(ib_body(), round(IB_LOW * e, 3), IB_BETA)


_IB, _IB_KEYS = _updown(ib_pose, s(1.5), s(0.2), s(1.5))
mv('ex-incline-barbell-triceps-extension', _IB,
   ('Hantelbank, Lehne 60°: Rücken und Kopf an der Lehne, Füße flach am Boden; leichte Langhantel (je Seite 5 kg) im '
    f'Obergriff, Handmitten 40 cm; Arme gestreckt über dem Kopf (Stange {grip(_IB["A"])[2]:.0f} cm).',
    {'O': 'Ellbogen beugen, die Oberarme bleiben stehen; die Stange senkt sich im Halbkreis hinter den Kopf bis knapp über '
          'das obere Lehnenende.',
     'A': 'Strecken bis über den Kopf.'},
    'Oberarme, Rumpf an der Lehne, Füße.', 'Rücken und Kopf an der Lehne, Füße am Boden.'),
   seq_of(_IB_KEYS),
   {'cam': [-3.0, 0.3, 1.30], 'target': [0.0, 0.30, 1.05], 'lens': 32},
   props=G.hantelbank(IB_INC, 15, IB_PIVOT) + G.langhantel('BB', scheibe=LIGHT_PLATE),
   soll={'A': {'ellbogenR': (0, 2)}, 'O': {'griffR': (None, None, 122)}})


# ---------- #2758 Skull Crusher auf der Schrägbank 45° ----------
# Hantelbank, Lehne 45°, Sitz 15°; Rücken und Kopf an der Lehne, Füße flach. Zwei Kurzhanteln (12,5 kg) im Neutralgriff,
# Arme gestreckt in Verlängerung des Rumpfes über dem Kopf, Hände 50 cm auseinander (die Hanteln gehen neben Kopf und
# Lehne vorbei). Die Unterarme senken die Hanteln hinter den Kopf, bis sie an den Bizepsen liegen (Ellbogen 137°).
IS_INC = 45.0
IS_HX = 0.25


def is_body():
    return bench_body(IS_INC, (0.0, 0.44), 6.0, -0.004, 15.0)


def is_pose(e):
    p = axis_arms(is_body(), round(140.0 * e, 3), IS_HX, hx=IS_HX)
    for sd in 'LR':
        p = one_db(p, world(grip(p, sd)), db_axis_sag(p, sd), pre='D' + sd)
    return p


_IS, _IS_KEYS = _updown(is_pose, s(1.4), s(0.2), s(1.4))
mv('ex-incline-skull-crush', _IS,
   ('Hantelbank, Lehne 45°: Rücken und Kopf an der Lehne, Füße flach am Boden; zwei Kurzhanteln im Neutralgriff; Arme '
    f'gestreckt in Verlängerung des Rumpfes über dem Kopf, Hände 50 cm auseinander (Hanteln {grip(_IS["A"])[2]:.0f} cm).',
    {'O': 'Die Oberarme bleiben stehen; die Unterarme senken die Hanteln im Halbkreis hinter den Kopf, bis sie an den '
          'Bizepsen liegen.',
     'A': 'Strecken bis in Verlängerung des Rumpfes.'},
    'Oberarme, Rumpf an der Lehne, Füße.', 'Rücken und Kopf an der Lehne, Füße am Boden.'),
   seq_of(_IS_KEYS),
   {'cam': [-3.0, 0.3, 1.20], 'target': [0.0, 0.30, 0.95], 'lens': 32},
   props=G.hantelbank(IS_INC, 15, (0.0, 0.44)) + one_db_props('DL') + one_db_props('DR'),
   soll={'A': {'ellbogenR': (0, 2)}, 'O': {'ellbogenR': (137, 3)}})


# ---------- #2759 JM Press ----------
# Flachbank (fb_body), Langhantel (je Seite 10-kg-Scheibe) im Obergriff, Handmitten 35 cm. Arme gestreckt, 10° zu den
# Füßen geneigt (Stange 119 cm über der unteren Brust; Beschreibung 110 berichtigt). Die Ellbogen beugen bis 110° und
# zeigen zu den Füßen; die Stange sinkt fast senkrecht und 10 cm zum Kopf bis über den Halsansatz: mit Ellbogen 110°
# liegt sie dort 94 cm hoch (Beschreibung 72 berichtigt: das ginge erst mit etwa 150°).
JM_GX = 0.175


def jm_ends():
    p = fb_body()
    S = joint(p, 'upperarmR')
    L = CA['_arm_len']('R') - 1e-4
    l1 = CA['_blen']('upperarmR')
    l2 = CA['_arm_len']('R') - l1
    dx = abs(S[0]) - JM_GX
    a = math.radians(10.0)
    h = math.sqrt(L * L - dx * dx)
    T = (S[1] - h * math.sin(a), S[2] + h * math.cos(a))
    d = math.sqrt(l1 * l1 + l2 * l2 - 2 * l1 * l2 * math.cos(math.radians(70.0)))
    B = (T[0] + 0.10, S[2] + math.sqrt(d * d - dx * dx - (T[0] + 0.10 - S[1]) ** 2))
    return T, B


JM_T, JM_B = jm_ends()


def jm_pose(e):
    e = round(e, 4)
    p = fb_body()
    y = JM_T[0] + (JM_B[0] - JM_T[0]) * e
    z = JM_T[1] + (JM_B[1] - JM_T[1]) * e
    for sd, sx in (('L', 1), ('R', -1)):
        p = CA['arm_exact'](p, sd, [sx * JM_GX, y, z], [sx * 0.25, -1.0, -0.4])
    return dict(p, BBx=0.0, BBy=round(y, 4), BBz=round(z, 4))


_JM, _JM_KEYS = _updown(jm_pose, s(1.4), s(0.2), s(1.4))
mv('ex-jm-press', _JM,
   ('Rückenlage auf der Flachbank, Füße flach am Boden; Langhantel im Obergriff, Handmitten 35 cm; Arme gestreckt, 10° zu '
    f'den Füßen geneigt, Stange {grip(_JM["A"])[2]:.0f} cm über der unteren Brust.',
    {'O': 'Ellbogen beugen bis 110°, sie zeigen zu den Füßen; die Stange sinkt fast senkrecht und 10 cm zum Kopf bis über '
          f'den Halsansatz ({grip(_JM["O"])[2]:.0f} cm).',
     'A': 'Drücken bis zur Streckung.'},
    'Rumpf, Kopf und Gesäß auf der Bank, Füße.', 'Ellbogen nicht abspreizen.'),
   seq_of(_JM_KEYS),
   {'cam': [-2.4, -1.2, 1.20], 'target': [0.0, 0.35, 0.80], 'lens': 36},
   props=G.flachbank(0.0, FB_MID) + G.langhantel('BB', scheibe=(0.225, 0.045, '#24272F')),
   soll={'A': {'ellbogenR': (0, 3), 'griffR': (None, None, 119)},
         'O': {'ellbogenR': (110, 3), 'griffR': (None, None, 94)}})


# ---------- #2760 Trizepsstrecken mit Kettlebell über Kopf ----------
# Stand hüftbreit; Kettlebell 12 kg (Wettkampf, blau), beide Hände an den Hörnern (Griffmitten 19 cm auseinander), Kugel
# unter dem Henkel hinter den Händen (oben 60° nach hinten gekippt, sonst läge sie auf dem Kopf; unten 20°, frei vom Rücken). Arme gestreckt über dem Kopf (Henkel 202 cm); Ellbogen beugen bis 130°, der Henkel senkt sich
# im Bogen hinter den Kopf auf 155 cm, die Kugel hängt hinter dem Nacken; die Oberarme bleiben neben dem Kopf.
KO_HX = 0.095
KO_DROP = 0.21
KO_COLOR = '#2F6FD0'


def oh_ends(p, hx, low, flex, pole):
    """Überkopf mit beiden Händen an einem Gerät: Griff oben (Arme gestreckt, Hände ±hx), unten hinter dem Kopf
    (Höhe low, Ellbogen flex) und Ellbogen der Endlage (Mittelpunkt des Bogens)."""
    S = joint(p, 'upperarmR')
    L = CA['_arm_len']('R') - 1e-4
    T = [-hx, S[1], S[2] + math.sqrt(L * L - (abs(S[0]) - hx) ** 2)]
    l1 = CA['_blen']('upperarmR')
    l2 = CA['_arm_len']('R') - l1
    d = math.sqrt(l1 * l1 + l2 * l2 - 2 * l1 * l2 * math.cos(math.radians(180.0 - flex)))
    dx, dz = abs(S[0]) - hx, low - S[2]
    B = [-hx, S[1] + math.sqrt(max(0.0, d * d - dx * dx - dz * dz)), low]
    q = CA['arm_exact'](p, 'R', B, [-pole[0], pole[1], pole[2]])
    return T, B, joint(q, 'forearmR')


def oh_grip(e, T, B, C, hx):
    a0, a1 = math.atan2(T[2] - C[2], T[1] - C[1]), math.atan2(B[2] - C[2], B[1] - C[1])
    r0, r1 = math.hypot(T[1] - C[1], T[2] - C[2]), math.hypot(B[1] - C[1], B[2] - C[2])
    a, r = a0 + (a1 - a0) * e, r0 + (r1 - r0) * e
    return [-hx, C[1] + r * math.cos(a), C[2] + r * math.sin(a)]


def oh_two(p, e, ends, hx, pole):
    g = oh_grip(round(e, 4), *ends, hx)
    for sd, sx in (('L', 1), ('R', -1)):
        p = CA['arm_exact'](p, sd, [sx * hx, g[1], g[2]], [sx * pole[0], pole[1], pole[2]])
    return p


def kb_at(p, g, axis, half=0.095, drop=KO_DROP, back=0.0):
    """Kettlebell mit Henkelmitte g (Henkel in Richtung axis, waagerecht), Kugel darunter, um back Grad nach hinten
    gekippt: KG1/KG2, KB."""
    n = math.sqrt(sum(v * v for v in axis))
    a = [v / n * half for v in axis]
    b = math.radians(back)
    q = dict(p, KBx=round(g[0], 4), KBy=round(g[1] + drop * math.sin(b), 4), KBz=round(g[2] - drop * math.cos(b), 4))
    for k, sg in (('KG1', 1), ('KG2', -1)):
        q.update({k + 'x': round(g[0] + sg * a[0], 4), k + 'y': round(g[1] + sg * a[1], 4), k + 'z': round(g[2] + sg * a[2], 4)})
    return q


def kb_props(color=KO_COLOR):
    c = '#2A2E37'
    return [{'t': 'ball', 'r': 0.105, 'pt': 'KB', 'color': color},
            G.rohr('p:KG1', 'p:KG2', 0.0165, c), G.rohr('p:KG1', 'p:KB', 0.0165, c), G.rohr('p:KG2', 'p:KB', 0.0165, c)]


KO_ENDS = oh_ends(st_body(), KO_HX, 1.55, 130.0, TO_POLE)


def ko_pose(e):
    p = oh_two(st_body(), e, KO_ENDS, KO_HX, TO_POLE)
    c = [(world(grip(p, 'L'))[i] + world(grip(p, 'R'))[i]) / 2 for i in range(3)]
    return kb_at(p, [c[0], c[1], c[2] + 0.03], [1.0, 0.0, 0.0], back=round(60.0 - 40.0 * e, 3))


_KO, _KO_KEYS = _updown(ko_pose, s(1.4), s(0.2), s(1.4))
mv('ex-kettlebell-overhead-triceps-extension', _KO,
   ('Stand hüftbreit; Kettlebell 12 kg, beide Hände an den Hörnern, die Kugel unter dem Henkel hinter den Händen; Arme gestreckt über '
    f'dem Kopf (Hände {grip(_KO["A"])[2]:.0f} cm).',
    {'O': 'Ellbogen beugen bis 130°, die Oberarme bleiben neben dem Kopf; der Henkel senkt sich im Bogen hinter den Kopf '
          '(Hände 155 cm), die Kugel hängt hinter dem Nacken.',
     'A': 'Strecken bis über den Kopf.'},
    'Oberarme, Rumpf, Beine.', 'Füße am Boden.'),
   seq_of(_KO_KEYS),
   {'cam': [-3.0, -0.3, 1.60], 'target': [0.0, 0.05, 1.18], 'lens': 34},
   props=kb_props(),
   soll={'A': {'ellbogenR': (0, 3), 'rumpf': (0, 2)},
         'O': {'ellbogenR': (130, 3), 'griffR': (None, None, 155)}})


# ---------- #2761 Trizepsstrecken am Kabel im Kniestand ----------
# Kniestand mit dem Rücken zum Turm (Rolle 210 cm, gerade Stange), davor eine Flachbank quer. Damit die Oberarme längs
# auf dem Polster liegen und die Stirn das Polster berührt, ist der Oberkörper fast waagerecht (88°, Beschreibung 70°:
# dann lägen die Schultern 67 cm hoch und nur die Ellbogen am Polster). Oberarme nach vorn auf dem Polster, leicht
# gespreizt; Ellbogen 120°, die Stange hinter dem Kopf, Hände 15 cm auseinander. Strecken nach vorn, bis die Stange
# vor dem Kopf auf Polsterhöhe vor der Bank steht.
KC_LEAN = 84.0
KC_NECK = -10.0
KC_GX = 0.20
KC_ROLLE = (0.0, 0.60, 2.10)


def kc_body():
    from ablauf_lib import turn
    return turn(AE['kneel'](0.0, KC_LEAN), ['neck', 'head'], KC_NECK, 'x')


def kc_upper(p):
    S = joint(p, 'upperarmR')
    l1 = CA['_blen']('upperarmR')
    dz = S[2] - 0.485
    return CX['_norm']([0.0, -math.sqrt(l1 * l1 - dz * dz), -dz])


KC_ELBOW_Y = joint(kc_body(), 'upperarmR')[1] + CA['_blen']('upperarmR') * kc_upper(kc_body())[1]
KC_BENCH_Y = KC_ELBOW_Y + 0.145 - 0.02          # Ellbogen 2 cm hinter der Vorderkante


def kc_pose(e):
    p = kc_body()
    return bar_pt(axis_arms(p, round(120.0 * (1 - e), 3), KC_GX, u=kc_upper(p), bend=[0.0, 0.0, 1.0], hx=0.075))


_KC, _KC_KEYS = _updown(kc_pose, s(1.0), s(0.3), s(1.7))
_kc_t = turm_y(KC_ROLLE, 'p:BB', last=3)
mv('ex-kneeling-cable-triceps-extension', _KC,
   ('Kniestand mit dem Rücken zum Kabelturm (Rolle 210 cm, gerade Stange), davor eine Flachbank quer; Oberkörper fast '
    'waagerecht; Oberarme längs auf dem Polster, Stirn am Polster; Ellbogen 120°, Stange hinter dem Kopf, Hände 15 cm '
    'auseinander.',
    {'O': 'Die Unterarme strecken nach vorn, bis die Stange vor dem Kopf auf Polsterhöhe vor der Bank steht; kurz halten.',
     'A': 'Zurück hinter den Kopf.'},
    'Oberarme auf dem Polster, Rumpf, Knie.', 'Knie und Zehen am Boden.'),
   seq_of(_KC_KEYS),
   {'cam': [-3.0, -0.2, 1.00], 'target': [0.0, -0.10, 0.70], 'lens': 32},
   props=G.flachbank(0.0, KC_BENCH_Y, laengs='x') + G.mit_seil(_kc_t, seil_len(_KC['A'], KC_ROLLE)) + cable_bar(),
   soll={'A': {'ellbogenR': (120, 3), 'rumpf': (88, 3)}, 'O': {'ellbogenR': (15, 8)}})


# ---------- #2762 Trizepsstrecken am tiefen Kabel im Liegen ----------
# Ruderzugstation (gespiegelt: Rolle hinter dem Kopfende), Trizepsseil; Rückenlage auf dem Polster (44 cm), Kopf zur Rolle,
# Füße flach am Boden. Oberarme senkrecht; Ellbogen 105° (bei 120° lägen die Hände im Kopf), Hände über und hinter dem
# Kopf (80 cm). Strecken bis die Arme senkrecht stehen (120 cm), die Seilenden gehen auseinander.
LC_ROLLE = (0.0, 1.15, 0.40)


def lc_pose(e):
    e = round(e, 4)
    p = axis_arms(fb_body(), round(105.0 * (1 - e), 3), 0.12, u=[0.0, 0.0, 1.0], bend=[0.0, 1.0, 0.0],
                  hx=0.05 + 0.07 * e)
    p = CA['twist_arms'](p, -90.0)
    return rope_at(p, LC_ROLLE)


def lc_station():
    out, seil, pl = G.ruderzug(-0.95, 'p:RC', rolle=(0.0, -LC_ROLLE[1], LC_ROLLE[2]), sitz=0.44,
                               platte=(-LC_ROLLE[1] - 0.04, 0.225), last=3)
    return mirror_y(out, 0.0), mirror_y([seil], 0.0)[0], mirror_y(pl, 0.0)


_LC, _LC_KEYS = _updown(lc_pose, s(1.0), s(0.3), s(1.7))
mv('ex-low-cable-triceps-extension', _LC,
   ('Ruderzugstation, Trizepsseil; Rückenlage auf dem Polster, Kopf zur Rolle, Füße flach am Boden; Oberarme senkrecht, '
    f'Ellbogen 105°, Hände über und hinter dem Kopf ({grip(_LC["A"])[2]:.0f} cm).',
    {'O': f'Strecken bis die Arme senkrecht stehen ({grip(_LC["O"])[2]:.0f} cm), die Seilenden gehen auseinander; kurz '
          'halten.',
     'A': 'Zurück hinter den Kopf.'},
    'Oberarme, Rumpf, Beine.', 'Kopf, Schultern und Gesäß auf dem Polster, Füße am Boden.'),
   seq_of(_LC_KEYS),
   {'cam': [-2.8, 0.40, 0.80], 'target': [0.0, 0.50, 0.65], 'lens': 32},
   props=G.mit_seil(lc_station(), seil_len(_LC['A'], LC_ROLLE, 'RC')) + rope_props(),
   soll={'A': {'ellbogenR': (105, 3), 'griffR': (None, None, 80)},
         'O': {'ellbogenR': (0, 3), 'griffR': (None, None, 120)}})


# ---------- #2763 Enges Trizepsstrecken hinter den Kopf mit Langhantel (liegend) ----------
# Flachbank (fb_body), der Kopf liegt am Bankende; Langhantel (je Seite 5 kg) im Obergriff, Handmitten 30 cm. Arme
# gestreckt, 15° hinter der Senkrechten, Stange über der Stirn (118 cm; Beschreibung 110 berichtigt). Senken hinter den
# Kopf bis 50 cm (6 cm über Polsterhöhe, hinter dem Bankende, 7 cm hinter dem Kopf: 25 cm hinter dem Scheitel reicht der
# Arm nicht); die Oberarme kippen dabei von 15° auf 61° zum Kopf, Ellbogen 77°.
LB_E1, LB_T1 = 76.6475, -60.8250         # solve_arc(fb_body(), 0.15, None, (1.02, 0.50), x0=(80, -70))


def lb_pose(e):
    e = round(e, 4)
    return tilt_arc(fb_body(), round(LB_E1 * e, 3), round(-15.0 + (LB_T1 + 15.0) * e, 3), 0.15)


_LB, _LB_KEYS = _updown(lb_pose, s(1.4), s(0.2), s(1.4))
mv('ex-lying-close-grip-barbell-triceps-extension-behind-the-head', _LB,
   ('Rückenlage auf der Flachbank, Kopf am Bankende, Füße flach am Boden; Langhantel im Obergriff, Handmitten 30 cm; Arme '
    f'gestreckt, 15° hinter der Senkrechten, Stange über der Stirn ({grip(_LB["A"])[2]:.0f} cm).',
    {'O': 'Ellbogen beugen, die Oberarme kippen weiter zum Kopf; die Stange senkt sich im Bogen hinter den Kopf bis 50 cm, '
          'knapp über Polsterhöhe hinter dem Bankende.',
     'A': 'Strecken bis über die Stirn.'},
    'Rumpf, Kopf und Gesäß auf der Bank, Füße.', 'Kopf, Schultern und Gesäß auf der Bank, Füße am Boden.'),
   seq_of(_LB_KEYS),
   {'cam': [-2.4, -1.2, 1.20], 'target': [0.0, 0.45, 0.75], 'lens': 36},
   props=G.flachbank(0.0, FB_MID) + G.langhantel('BB', scheibe=LIGHT_PLATE),
   soll={'A': {'ellbogenR': (0, 2), 'griffR': (None, None, 118)},
         'O': {'griffR': (None, None, 50)}})


# ---------- #2764 Enges Drücken zum Kinn (SZ-Stange, liegend) ----------
# Flachbank so weit nach vorn, dass der Kopf frei über der Kante liegt (Polsterende 5 cm hinter den Schultergelenken);
# SZ-Stange im engen Obergriff (Handmitten 25 cm), Arme senkrecht (120 cm, Beschreibung 112 berichtigt). Die Ellbogen
# beugen und gehen zu den Füßen und leicht nach außen, die Stange senkt sich im Bogen bis über das Kinn: 78 cm (das Kinn
# liegt 72 cm hoch; Beschreibung 68 berichtigt).
PC_BENCH = joint(fb_body(), 'upperarmR')[1] + 0.05 - 0.61
PC_LOW = (joint(fb_body(), 'upperarmR')[1] + 0.05, 0.78)


def pc_pose(e):
    e = round(e, 4)
    p = fb_body()
    S = joint(p, 'upperarmR')
    L = CA['_arm_len']('R') - 1e-4
    top = (S[1], S[2] + math.sqrt(L * L - (abs(S[0]) - EZ_GX) ** 2))
    a = math.pi * e
    y = top[0] + (PC_LOW[0] - top[0]) * e + 0.06 * math.sin(a)
    z = top[1] + (PC_LOW[1] - top[1]) * e
    for sd, sx in (('L', 1), ('R', -1)):
        p = CA['arm_exact'](p, sd, [sx * EZ_GX, y, z], [sx * 0.5, -1.0, -0.3])
    return dict(p, BBx=0.0, BBy=round(y, 4), BBz=round(z, 4))


_PC, _PC_KEYS = _updown(pc_pose, s(1.4), s(0.2), s(1.4))
mv('ex-lying-close-grip-barbell-triceps-press-to-chin', _PC,
   ('Rückenlage auf der Flachbank, Kopf frei über der Kante, Füße flach am Boden; SZ-Stange im engen Obergriff (Handmitten '
    f'25 cm); Arme senkrecht ({grip(_PC["A"])[2]:.0f} cm).',
    {'O': 'Ellbogen beugen, sie gehen zu den Füßen und leicht nach außen; die Stange senkt sich im Bogen bis über das Kinn '
          '(78 cm).',
     'A': 'Drücken bis die Arme senkrecht stehen.'},
    'Rumpf und Gesäß auf der Bank, Kopf, Füße.', 'Schultern und Gesäß auf der Bank, Füße am Boden.'),
   seq_of(_PC_KEYS),
   {'cam': [-2.4, -1.2, 1.20], 'target': [0.0, 0.35, 0.75], 'lens': 36},
   props=G.flachbank(0.0, PC_BENCH) + G.sz_stange('BB', 'x'),
   soll={'A': {'ellbogenR': (0, 3), 'griffR': (None, None, 120)},
         'O': {'griffR': (None, None, 78)}})


# ---------- #2765 Trizepsstrecken mit Kurzhanteln im Liegen ----------
# Wie #2750 (Flachbank, Neutralgriff, Oberarme senkrecht, Hände 48 cm auseinander, gestreckt 120 cm); die Unterarme
# senken die Hanteln im Bogen bis neben die Wangen (68 cm).
LD_LOW = bis(lambda e: grip(ds_arms(fb_body(), e, DS_HX))[2] - 68.0, 90.0, 160.0)


def ld_pose(e):
    return ds_arms(fb_body(), round(LD_LOW * e, 3), DS_HX)


_LD, _LD_KEYS = _updown(ld_pose, s(1.4), s(0.2), s(1.4))
mv('ex-lying-dumbbell-tricep-extension', _LD,
   ('Rückenlage auf der Flachbank, Füße flach am Boden; zwei Kurzhanteln im Neutralgriff, Arme senkrecht, Hände 48 cm '
    f'auseinander (Hanteln {grip(_LD["A"])[2]:.0f} cm).',
    {'O': 'Die Oberarme bleiben senkrecht; die Unterarme senken die Hanteln im Bogen bis neben die Wangen (68 cm).',
     'A': 'Strecken bis die Arme senkrecht stehen.'},
    'Oberarme, Rumpf, Beine.', 'Kopf, Schultern und Gesäß auf der Bank, Füße am Boden.'),
   seq_of(_LD_KEYS),
   {'cam': [-2.8, 0.20, 0.80], 'target': [0.0, 0.20, 0.70], 'lens': 40},
   props=G.flachbank(0.0, FB_MID) + one_db_props('DL') + one_db_props('DR'),
   soll={'A': {'ellbogenR': (0, 2), 'griffR': (None, None, 120)},
         'O': {'griffR': (None, None, 68)}})


# ---------- #2766 Liegender Trizeps-Kickback auf der Schrägbank 60° ----------
# Hantelbank umgedreht (Lehne 60°, ablauf_horizontal_pull.ics_body): Brust an der Lehne, Füße hinter der Bank am Boden,
# Knie 20°. Oberarme waagerecht nach hinten, Ellbogen hinter dem Rücken (parallel zum Rumpf hingen die Arme fast senkrecht
# und der Unterarm schwenkte nur 30°), Unterarme hängen senkrecht, Kurzhanteln (8 kg) im Neutralgriff. Strecken im
# Viertelkreis, bis die Arme waagerecht gerade sind.
HP = _load('ablauf_horizontal_pull')
LK_ANK = 0.4822                         # Sprunggelenk hinter der Hüfte (bis: Knie 20°)


HP['ICS_ANK'][60] = LK_ANK


def lk_body():
    return HP['ics_body'](60)


def lk_pose(e):
    p = lk_body()
    for sd, sx in (('L', 1), ('R', -1)):
        p = CX['fly_upper'](p, sd, CX['_norm']([sx * 0.15, 1.0, 0.0]), round(90.0 * (1 - e), 3), [0.0, 0.0, -1.0])
    p = CA['twist_arms'](p, -90.0)
    for sd in 'LR':
        p = one_db(p, world(grip(p, sd)), db_axis_sag(p, sd), pre='D' + sd, half=0.0665, head=0.088)
    return p


_LK, _LK_KEYS = _updown(lk_pose, s(0.8), s(0.4), s(1.6))
mv('ex-lying-triceps-kickback', _LK,
   ('Hantelbank, Lehne 60°: Brust an der Lehne, Kinn über der Oberkante, Füße hinter der Bank am Boden, Knie 20°; zwei '
    'Kurzhanteln (8 kg) im Neutralgriff; Oberarme waagerecht nach hinten (Ellbogen hinter dem Rücken), Unterarme hängen '
    f'senkrecht (Griff {grip(_LK["A"])[2]:.0f} cm).',
    {'O': 'Die Unterarme schwenken im Viertelkreis nach hinten oben, bis die Arme waagerecht gerade sind; kurz halten.',
     'A': 'Zurück, Unterarme hängen.'},
    'Oberarme, Rumpf an der Lehne, Beine.', 'Brust an der Lehne, Füße am Boden.'),
   seq_of(_LK_KEYS),
   {'cam': [-3.0, 0.1, 1.10], 'target': [0.0, 0.10, 0.95], 'lens': 34},
   props=[HP['_spiegel'](o) for o in G.hantelbank(60, 0.0, (-HP['ICS_PIVOT_Y'], 0.44))]
   + one_db_props('DL', 0.0475) + one_db_props('DR', 0.0475),
   soll={'A': {'ellbogenR': (90, 2), 'rumpf': (30, 2), 'knieR': (20, 2)},
         'O': {'ellbogenR': (0, 2)}})


# ---------- #2767 Trizepsdrücken liegend (SZ-Stange, mittlerer Griff) ----------
# Wie #2754, aber Obergriff mittel (Handmitten 35 cm); Arme senkrecht (120 cm, Beschreibung 112 berichtigt); Ellbogen
# 0 → 110°, die Stange im Bogen bis über die Stirn (77 cm; bei 70 cm läge sie im Kopf, Beschreibung berichtigt).
LT_GX = 0.175


def lt_pose(e):
    return bar_pt(vert_arms(fb_body(), round(110.0 * e, 3), LT_GX))


_LT, _LT_KEYS = _updown(lt_pose, s(1.4), s(0.2), s(1.4))
mv('ex-lying-triceps-press', _LT,
   ('Rückenlage auf der Flachbank, Füße flach am Boden; SZ-Stange im Obergriff mittel (Handmitten 35 cm); Arme senkrecht '
    f'über den Schultern (Stange {grip(_LT["A"])[2]:.0f} cm).',
    {'O': f'Ellbogen beugen bis 110°, die Oberarme bleiben senkrecht; die Stange im Bogen bis über die Stirn '
          f'({grip(_LT["O"])[2]:.0f} cm).',
     'A': 'Strecken bis die Arme senkrecht stehen.'},
    'Oberarme, Rumpf, Beine.', 'Kopf, Schultern und Gesäß auf der Bank, Füße am Boden.'),
   seq_of(_LT_KEYS),
   {'cam': [-2.4, -1.2, 1.20], 'target': [0.0, 0.40, 0.75], 'lens': 36},
   props=G.flachbank(0.0, FB_MID) + G.sz_stange('BB', 'x'),
   soll={'A': {'ellbogenR': (0, 2), 'griffR': (None, None, 120)},
         'O': {'ellbogenR': (110, 2), 'griffR': (None, None, 77)}})


# ---------- #2768 Trizepsmaschine (auch #2796 ex-triceps-on-machine) ----------
# Sitz 45 cm, aufrecht, Oberschenkel waagerecht, Füße flach; Oberarme liegen auf dem Pult, 40° nach vorn unten,
# Ellbogen an der Drehachse (seitliche Naben in Flucht der Ellbogen); Neutralgriff an zwei senkrechten Griffen.
# Ellbogen 110° (Hände vor dem Gesicht) → gestreckt (Hände in Verlängerung der Oberarme), Stapel hebt sich 20 cm.
TM_SEAT = 0.45
TM_UP = 40.0
TM_X = 0.06                             # Oberarme leicht nach außen
TM_LEAN = -15.0                         # Rumpf 15° zurück an der Lehne (sonst liegt der Oberarm an der Brust, kein Platz
                                        # für das Pult)


def tm_pose(e):
    p = CX['seated_upright'](TM_SEAT, 0.16, TM_LEAN)
    a = math.radians(TM_UP)
    for sd, sx in (('L', 1), ('R', -1)):
        u = CX['_norm']([sx * TM_X, -math.cos(a), -math.sin(a)])
        p = CX['fly_upper'](p, sd, u, round(110.0 * (1 - e), 3), [0.0, 0.0, 1.0])
    p = CA['twist_arms'](p, -90.0)
    for sd in 'LR':
        g = world(grip(p, sd))
        p = dict(p, **{'G%sx' % sd: round(g[0], 4), 'G%sy' % sd: round(g[1], 4), 'G%sz' % sd: round(g[2], 4)})
    return dict(p, STKx=0.0, STKy=TM_STACK_Y, STKz=round(0.45 + 0.20 * e, 4))


TM_STACK_Y = -0.95


def tm_props(p):
    a = math.radians(TM_UP)
    S = joint(p, 'upperarmR')
    E = joint(p, 'forearmR')
    ay, az = E[1], E[2]
    m = [(S[i] + E[i]) / 2 for i in range(3)]
    n = (0.0, math.sin(a), -math.cos(a))                     # vom Oberarm zum Polster (hinten unten)
    m = [S[i] + 0.62 * (E[i] - S[i]) for i in range(3)]
    pad = [0.0, m[1] + 0.085 * n[1], m[2] + 0.085 * n[2]]
    out = [G.quader(-0.20, 0.20, -0.19, 0.19, TM_SEAT - 0.07, TM_SEAT, G.POLSTER),
           G.quader(-0.04, 0.04, -0.05, 0.05, 0.05, TM_SEAT - 0.07, G.SCHWARZ),
           G.kipp_quader(pad, [0.20, 0.03, 0.11], -TM_UP, G.POLSTER),
           G.quader(-0.42, 0.42, TM_STACK_Y - 0.20, 0.40, 0.0, 0.05, G.SCHWARZ)]
    bl = math.radians(-TM_LEAN)                                # Lehne 15° zurück
    bm = [0.0, 0.17 + 0.32 * math.sin(bl), TM_SEAT + 0.05 + 0.32 * math.cos(bl)]
    out.append(G.kipp_quader(bm, [0.175, 0.03, 0.30], TM_LEAN, G.POLSTER))
    out.append(G.rohr([0.0, bm[1] + 0.04, bm[2]], [0.0, 0.30, 0.05], 0.035))
    lo = [0.0, pad[1] - 0.06 * math.cos(a) + 0.03 * n[1], pad[2] - 0.06 * math.sin(a) + 0.03 * n[2]]
    out.append(G.rohr([-0.38, lo[1], lo[2]], [0.38, lo[1], lo[2]], 0.03))                      # Träger des Pults
    for sx in (-1, 1):
        out.append(G.rohr([sx * 0.38, ay, 0.05], [sx * 0.38, ay, az], 0.035))                  # Ständer der Achse
        out.append(G.rohr([sx * 0.38, lo[1], lo[2]], [sx * 0.38, ay, lo[2]], 0.03))
        out.append(G.rohr([sx * 0.30, ay, az], [sx * 0.42, ay, az], 0.05, G.METALL, 0.8))       # Nabe
    sy = TM_STACK_Y
    out.append(G.rohr([0.0, ay, 0.05], [0.0, sy, 0.05], 0.035))
    out.append(G.quader(-0.20, 0.20, sy - 0.15, sy + 0.10, 0.05, 1.80, '#16181E'))             # Säule mit Abdeckung
    for i in range(10):
        z0 = 0.08 + i * 0.026
        out.append(G.quader(-0.12, 0.12, sy + 0.10, sy + 0.22, z0, z0 + 0.025, '#24272F'))
    out.append({'t': 'box', 'loc': [0.0, 0.0, -0.078], 'scale': [0.12, 0.06, 0.078], 'color': '#24272F',
                'pt': 'STK'})
    for x in (-0.06, 0.06):
        out.append(G.rohr([x, sy + 0.16, 0.05], [x, sy + 0.16, 1.75], 0.0125, G.METALL, 0.8))
    for sx, g in ((1, 'GL'), (-1, 'GR')):
        gx = p[g + 'x']
        bot = {'at': 'p:' + g, 'off': [0.0, 0.0, -0.07]}
        out.append(G.rohr(bot, {'at': 'p:' + g, 'off': [0.0, 0.0, 0.07]}, 0.016, '#2A2E37'))   # Griff
        out.append(G.rohr(bot, {'at': 'p:' + g, 'off': [sx * 0.36 - gx, 0.0, -0.07]}, 0.02))
        out.append(G.rohr({'at': 'p:' + g, 'off': [sx * 0.36 - gx, 0.0, -0.07]}, [sx * 0.36, ay, az], 0.025))
    return out


_TM, _TM_KEYS = _updown(tm_pose, s(1.0), s(0.3), s(1.7))
TM_PROPS = tm_props(_TM['A'])
mv('ex-machine-triceps-extension', _TM,
   ('Trizepsmaschine: Sitz 45 cm, aufrecht, Oberschenkel waagerecht, Füße flach; Oberarme auf dem Pult, 40° nach vorn '
    'unten, Ellbogen an der Drehachse; Neutralgriff an den Griffen, Ellbogen 110° (Hände vor dem Gesicht, '
    f'{grip(_TM["A"])[2]:.0f} cm).',
    {'O': 'Die Unterarme drehen um die Achse, bis die Arme gestreckt sind; kurz halten.',
     'A': 'Langsam zurück bis 110°.'},
    'Oberarme auf dem Pult, Rumpf, Beine.', 'Gesäß im Sitz, Oberarme auf dem Polster, Füße am Boden.'),
   seq_of(_TM_KEYS),
   {'cam': [-2.6, -0.9, 1.30], 'target': [0.0, -0.25, 0.85], 'lens': 36},
   props=TM_PROPS,
   soll={'A': {'ellbogenR': (110, 2)}, 'O': {'ellbogenR': (0, 2)}})


# ---------- #2769 Einarmiges Trizepsstrecken über Kopf am hohen Kabel („Neck Extension“) ----------
# Wie #2735, aber Rolle oben (200 cm) und Einhandgriff rechts: Schrittstellung (links vorn) mit dem Rücken zum Turm,
# Oberkörper 20° vor; rechter Oberarm neben dem Kopf 60° über der Waagerechten, Ellbogen 130° → gestreckt in
# Verlängerung des Oberarms. Linke Hand hängt.
NE_ROLLE = (-0.165, 0.60, 2.00)


def ne_pose(e):
    p = ot_body()
    c, sn = math.cos(math.radians(60)), math.sin(math.radians(60))
    p = CX['fly_upper'](p, 'R', CX['_norm']([-0.12, -c, sn]), round(130.0 * (1 - e), 3), [0.0, 1.0, 0.0])
    p = CA['twist_arms'](p, -90.0, 'R')
    return hang_arm(p, 'L')


_NE, _NE_KEYS = _updown(ne_pose, s(1.0), s(0.3), s(1.7))
_ne_t = turm_y(NE_ROLLE, 'handR', last=3)
mv('ex-neck-extension', _NE,
   ('Kabelturm, Rolle oben (200 cm), Einhandgriff; Schrittstellung (links vorn) mit dem Rücken zum Turm, Oberkörper 20° '
    'vor; rechter Oberarm neben dem Kopf schräg nach vorn oben (60° über der Waagerechten), Ellbogen 130° gebeugt, Hand '
    f'hinter dem Kopf ({grip(_NE["A"])[2]:.0f} cm); linker Arm hängt.',
    {'O': f'Der Unterarm streckt nach vorn oben in Verlängerung des Oberarms: Hand {grip(_NE["O"])[2]:.0f} cm, vor dem '
          'Kopf; kurz halten.',
     'A': 'Zurück hinter den Kopf.'},
    'Oberarm, Rumpf, Füße, linker Arm.', 'Füße am Boden.'),
   seq_of(_NE_KEYS),
   {'cam': [-3.2, -0.4, 1.50], 'target': [0.0, 0.15, 1.25], 'lens': 32},
   props=G.mit_seil(_ne_t, math.dist(NE_ROLLE, world(grip(_NE['A'])))) + [CX['d_griff']('R')],
   soll={'A': {'ellbogenR': (130, 3), 'rumpf': (20, 2)},
         'O': {'ellbogenR': (0, 2)}})


# ---------- #2770 Einarmiges Trizepsstrecken über Kopf am tiefen Kabel ----------
# Wie #2736 mit Einhandgriff rechts: Stand hüftbreit mit dem Rücken zum Turm (Rolle tief, 55 cm hinter den
# Sprunggelenken), das Kabel läuft hinter dem Rücken hoch; rechter Oberarm senkrecht neben dem Kopf. Beginnt gestreckt
# (205 cm, Beschreibung 203 berichtigt), senkt die Hand hinter den Kopf auf 150 cm und streckt wieder. Linke Hand hängt.
OC_ROLLE = (-0.165, 0.55, 0.10)


def oc_pose(e, low=None):
    p = st_body()
    elbow = round((OC_LOW if low is None else low) * e, 3)
    p = CX['fly_upper'](p, 'R', CX['_norm']([-0.05, 0.0, 1.0]), elbow, [0.0, 1.0, 0.0])
    p = CA['twist_arms'](p, -90.0, 'R')
    return hang_arm(p, 'L')


OC_LOW = bis(lambda a: grip(oc_pose(1.0, a))[2] - 150.0, 90, 175)
_OC, _OC_KEYS = _updown(oc_pose, s(1.4), s(0.2), s(1.4))
_oc_t = turm_y(OC_ROLLE, 'handR', last=3)
mv('ex-one-arm-overhead-cable-tricep-extension', _OC,
   ('Kabelturm, Rolle tief, Einhandgriff; Stand hüftbreit mit dem Rücken zum Turm, das Kabel läuft hinter dem Rücken '
    f'hoch; rechter Arm senkrecht gestreckt über dem Kopf ({grip(_OC["A"])[2]:.0f} cm); linker Arm hängt.',
    {'O': 'Der Oberarm bleibt senkrecht neben dem Kopf; der Unterarm senkt die Hand im Bogen hinter den Kopf (150 cm).',
     'A': 'Strecken bis über den Kopf.'},
    'Oberarm, Rumpf, Beine, linker Arm.', 'Füße am Boden.'),
   seq_of(_OC_KEYS),
   {'cam': [-2.6, 2.0, 1.60], 'target': [0.0, 0.15, 1.30], 'lens': 32},
   props=G.mit_seil(_oc_t, math.dist(OC_ROLLE, world(grip(_OC['A'])))) + [CX['d_griff']('R')],
   soll={'A': {'ellbogenR': (0, 2), 'griffR': (None, None, 205)},
         'O': {'griffR': (None, None, 150)}})


# ---------- #2771 Einarmiges Trizepsstrecken quer im Obergriff (Kurzhantel, liegend) ----------
# Flachbank wie #2750: rechter Arm senkrecht (Hantel 120 cm, Beschreibung 112 berichtigt), Obergriff (Handfläche zu den
# Füßen, Hantelachse quer); die linke Hand hält den rechten Oberarm von innen. Der Unterarm kippt nach links quer über
# den Körper, bis die Hantel vor der linken Schulter steht: Griff 10 cm links der Mitte, 80 cm hoch. Im Obergriff steht
# die Hantel dort fast senkrecht, der untere Kopf endet knapp über der Brust (bei 65 cm läge die Hantel in der Brust);
# der Oberarm neigt sich dafür 12° zu den Füßen (sonst träfe der Kopf das Kinn), Ellbogen 112°.
PD_E, PD_T = 111.7774, -8.7994          # solve2(Griff x, z von pd_arm, (10, 80), (112, -8))
PD_TW = 90.0


PD_FT = 12.0                            # Oberarm zu den Füßen geneigt (Hantel unten über der Brust, nicht am Kinn)


def pd_arm(p, e, t, tw=PD_TW, sd='R', ft=None):
    sx = 1 if sd == 'L' else -1
    a = math.radians(t)
    f = math.radians(PD_FT if ft is None else ft)
    u = [-sx * math.sin(a), -math.sin(f), math.cos(a) * math.cos(f)]
    p = CX['fly_upper'](p, sd, CX['_norm'](u), e, [-sx, 0.0, 0.0])
    return CA['twist_arms'](p, tw, sd)


def db_axis_cross(p, sd):
    """Hantelachse im Obergriff (liegend, Unterarm quer): senkrecht zum Unterarm in der Querebene."""
    E, H = joint(p, 'forearm' + sd), joint(p, 'hand' + sd)
    f = [H[i] - E[i] for i in range(3)]
    return CX['_norm']([-f[2], 0.0, f[0]])


def support_arm(p, sd, at=0.55, side=0.05):
    """Hand sd hält den anderen Oberarm bei at (Anteil von der Schulter) von innen."""
    o = 'R' if sd == 'L' else 'L'
    sx = 1 if sd == 'L' else -1
    S, E = joint(p, 'upperarm' + o), joint(p, 'forearm' + o)
    t = [S[i] + at * (E[i] - S[i]) for i in range(3)]
    t[0] += sx * side
    return CA['arm_exact'](p, sd, t, [sx * 0.6, 0.6, -0.4])


def pd_pose(e, sd='R'):
    p = pd_arm(fb_body(), round(PD_E * e, 3), round(PD_T * e, 4), sd=sd, ft=round(PD_FT * e, 4))
    p = support_arm(p, 'L' if sd == 'R' else 'R')
    return one_db(p, world(grip(p, sd)), db_axis_cross(p, sd), half=0.0665, head=0.088)


_PD, _PD_KEYS = _updown(pd_pose, s(1.4), s(0.2), s(1.4))
mv('ex-one-arm-pronated-dumbbell-triceps-extension', _PD,
   ('Rückenlage auf der Flachbank, Füße flach am Boden; rechter Arm senkrecht, Kurzhantel im Obergriff (Handfläche zu den '
    f'Füßen, Hantel {grip(_PD["A"])[2]:.0f} cm); die linke Hand hält den rechten Oberarm.',
    {'O': 'Der Oberarm neigt sich leicht zu den Füßen; der Unterarm kippt nach links quer über den Körper, bis die Hantel vor der linken '
          'Schulter steht (80 cm; der untere Kopf knapp über der Brust).',
     'A': 'Strecken bis über die rechte Schulter.'},
    'Rechter Oberarm, Rumpf, Beine.', 'Kopf, Schultern und Gesäß auf der Bank, Füße am Boden.'),
   seq_of(_PD_KEYS),
   {'cam': [-1.5, -1.5, 2.00], 'target': [0.0, 0.05, 0.55], 'lens': 26},
   props=G.flachbank(0.0, FB_MID) + one_db_props('DB', 0.0475),
   soll={'A': {'ellbogenR': (0, 2), 'griffR': (None, None, 120)},
         'O': {'griffR': (10, None, 80)}})


# ---------- #2772 Einarmiges Trizepsstrecken im Untergriff (Kurzhantel, liegend) ----------
# Flachbank: rechter Arm senkrecht (Hantel 120 cm), Untergriff (Handfläche zum Gesicht, Hantel quer); die linke Hand
# hält den rechten Oberarm von innen. Der Oberarm bleibt senkrecht, der Unterarm senkt die Hantel zum Kopf hin, bis sie
# über der rechten Stirnhälfte steht (83 cm, knapp über dem Helm). Vor die rechte Schulter auf 65 cm kommt die Hantel bei
# senkrechtem Oberarm nicht (der Unterarm müsste dafür über 150° falten); Beschreibung berichtigt.
SU_TW = 180.0


def su_arm(p, e, sd='R'):
    p = CX['fly_upper'](p, sd, [0.0, 0.0, 1.0], e, [0.0, 1.0, 0.0])
    return CA['twist_arms'](p, SU_TW, sd)


SU_LOW = bis(lambda e: grip(su_arm(fb_body(), e))[2] - 83.0, 60.0, 140.0)


def su_pose(e, sd='R'):
    p = su_arm(fb_body(), round(SU_LOW * e, 3), sd)
    p = support_arm(p, 'L' if sd == 'R' else 'R')
    return one_db(p, world(grip(p, sd)), (1.0, 0.0, 0.0), half=0.0665, head=0.088)


_SU, _SU_KEYS = _updown(su_pose, s(1.4), s(0.2), s(1.4))
mv('ex-one-arm-supinated-dumbbell-triceps-extension', _SU,
   ('Rückenlage auf der Flachbank, Füße flach am Boden; rechter Arm senkrecht, Kurzhantel im Untergriff (Handfläche zum '
    f'Gesicht, Hantel quer, {grip(_SU["A"])[2]:.0f} cm); die linke Hand hält den rechten Oberarm.',
    {'O': 'Der Oberarm bleibt senkrecht; der Unterarm senkt die Hantel zum Kopf hin, bis sie über der rechten Stirnhälfte '
          'steht (83 cm).',
     'A': 'Strecken bis über die rechte Schulter.'},
    'Rechter Oberarm, Rumpf, Beine.', 'Kopf, Schultern und Gesäß auf der Bank, Füße am Boden.'),
   seq_of(_SU_KEYS),
   {'cam': [-2.4, -1.2, 1.20], 'target': [0.0, 0.40, 0.75], 'lens': 36},
   props=G.flachbank(0.0, FB_MID) + one_db_props('DB', 0.0475),
   soll={'A': {'ellbogenR': (0, 2), 'griffR': (None, None, 120)},
         'O': {'griffR': (None, None, 83)}})


# ---------- #2773 Trizepsstrecken über Kopf mit der SZ-Stange ----------
# Stand hüftbreit; SZ-Stange (20 kg) im Obergriff an den inneren Knicken (Handmitten 25 cm), gestreckt über dem Kopf
# (205 cm, Beschreibung 203 berichtigt). Oberarme bleiben neben dem Kopf (4° vor), die Unterarme senken die Stange im
# Viertelkreis bis Ellbogen 90°: Stange waagerecht 30 cm hinter den Ellbogen, hinter dem Scheitel.
def ohz_pose(e):
    return bar_pt(oh_arms(st_body(), BT_FWD, round(90.0 * e, 3), EZ_GX))


_OHZ, _OHZ_KEYS = _updown(ohz_pose, s(1.4), s(0.2), s(1.4))
mv('ex-overhead-triceps-extension', _OHZ,
   ('Stand hüftbreit; SZ-Stange (20 kg) im Obergriff an den inneren Knicken (Handmitten 25 cm); Arme gestreckt über dem '
    f'Kopf (Stange {grip(_OHZ["A"])[2]:.0f} cm).',
    {'O': f'Die Oberarme bleiben neben dem Kopf; die Unterarme senken die Stange bis Ellbogen 90° hinter den Scheitel '
          f'({grip(_OHZ["O"])[2]:.0f} cm, 30 cm hinter den Ellbogen).',
     'A': 'Strecken bis über den Kopf.'},
    'Oberarme, Rumpf, Beine.', 'Füße am Boden.'),
   seq_of(_OHZ_KEYS),
   {'cam': [-2.6, -1.4, 1.60], 'target': [0.0, 0.05, 1.35], 'lens': 32},
   props=G.sz_stange('BB', 'x'),
   soll={'A': {'ellbogenR': (0, 2), 'griffR': (None, None, 205)},
         'O': {'ellbogenR': (90, 2)}})


# ---------- #2774 Pin Presses (Drücken von den Ablagen) ----------
# Flachbank längs im Rack, Sicherheitsablagen so hoch, dass die Langhantel (je Seite 10 kg) über der Brust auf 75 cm
# liegt; Obergriff 55 cm (Handmitten). Drücken senkrecht über der Brust (y wie unten) bis die Arme gestreckt sind (117 cm;
# senkrecht über der Brust reicht der Arm nicht bis 112 + Schulterhöhe, Beschreibung 112 berichtigt), oben halten,
# absetzen, auf den Ablagen ruhen.
PP_GX = 0.275
PP_Y = 0.42                              # über der Brust (Schultergelenke 0,551)
PP_LOW = 0.75
PP_PLATE = (0.225, 0.045, '#2E6B45')


def pp_top():
    S = joint(fb_body(), 'upperarmR')
    L = CA['_arm_len']('R') - 1e-4
    return S[2] + math.sqrt(L * L - (abs(S[0]) - PP_GX) ** 2 - (S[1] - PP_Y) ** 2)


PP_TOP = pp_top()


def pp_pose(e):
    p = fb_body()
    z = round(PP_LOW + (PP_TOP - PP_LOW) * e, 4)
    for sd, sx in (('L', 1), ('R', -1)):
        p = CA['arm_exact'](p, sd, [sx * PP_GX, PP_Y, z], [sx * 0.3, -1.0, -0.5])
    return dict(p, BBx=0.0, BBy=PP_Y, BBz=z)


_PP, _PP_KEYS = _updown(pp_pose, s(1.0), s(0.3), s(0.9), hold0=s(0.8))
mv('ex-pin-presses', _PP,
   ('Rack, Flachbank längs darin; Langhantel auf den Sicherheitsablagen über der Brust (75 cm); Rückenlage, Füße flach '
    'am Boden; Obergriff 55 cm.',
    {'O': f'Senkrecht drücken bis die Arme gestreckt sind ({PP_TOP * 100:.0f} cm); kurz halten.',
     'A': 'Absetzen auf den Ablagen, kurze Pause.'},
    'Rumpf, Beine.', 'Kopf, Schultern und Gesäß auf der Bank, Füße am Boden.'),
   seq_of(_PP_KEYS),
   {'cam': [-2.6, -1.3, 1.30], 'target': [0.0, 0.30, 0.80], 'lens': 32},
   props=G.rack(0.0, PP_Y - 0.55, haken=1.37, ablage=PP_LOW - 0.034) + G.flachbank(0.0, FB_MID)
   + G.langhantel('BB', 'x', PP_PLATE),
   soll={'A': {'griffR': (None, None, 75)}, 'O': {'ellbogenR': (0, 3)}})


# ---------- #2775 Trizepsdrücken am Kabel im Untergriff (gerade Stange) ----------
# Wie ex-tri (#2793): Stand 45 cm vor dem Turm (Rolle oben 210 cm), Füße 30 cm, Knie 10°, Oberkörper 10° vor; Oberarme
# 14° vor der Senkrechten an den Rippen; gerade Stange im Untergriff, Handmitten 40 cm. Ellbogen 125° → gestreckt:
# Stange 138 → 83 cm im Bogen um die Ellbogen.
TRI_FEET = {'L': (0.15, 0.0), 'R': (-0.15, 0.0)}
TRI_ROLLE = (0.0, -0.45, 2.10)              # 45 cm vor den Füßen (Beschreibung 35: Helm am Turm)
TRI_VOR = 14.0                              # Oberarme etwas vor der Senkrechten, sonst endet die Stange im Oberschenkel


def tri_body(feet=None):
    return st_body(10.0, feet or TRI_FEET, 10.0)


def tri_arms(e, gx, tw, start=125.0, feet=None, hx=None):
    p = tri_body(feet)
    a = math.radians(TRI_VOR)
    p = axis_arms(p, round(start * (1 - e), 3), gx, u=[0.0, -math.sin(a), -math.cos(a)], bend=[0.0, -1.0, 0.0], hx=hx)
    return bar_pt(CA['twist_arms'](p, tw))


def rg_pose(e):
    return tri_arms(e, 0.20, 180.0)


_RG, _RG_KEYS = _updown(rg_pose, s(0.9), s(0.4), s(1.5))
_rg_t = turm_y(TRI_ROLLE, 'p:BB', last=3, hinten=False)
mv('ex-reverse-grip-triceps-pushdown', _RG,
   ('Kabelturm, Rolle oben (210 cm), gerade Stange; Stand 45 cm vor dem Turm, Füße 30 cm, Knie 10°, Oberkörper 10° vor; '
    'Oberarme fast senkrecht an den Rippen; Untergriff, Handmitten 40 cm; Ellbogen 125° gebeugt, Stange '
    f'{grip(_RG["A"])[2]:.0f} cm.',
    {'O': f'Nur die Ellbogen strecken; die Stange im Bogen nach unten bis {grip(_RG["O"])[2]:.0f} cm vor die '
          'Oberschenkel; kurz halten.',
     'A': 'Langsam zurück bis 125°.'},
    'Oberarme an den Rippen, Rumpf, Beine.', 'Füße am Boden.'),
   seq_of(_RG_KEYS),
   {'cam': [-3.0, -0.6, 1.30], 'target': [0.0, -0.15, 1.10], 'lens': 32},
   props=G.mit_seil(_rg_t, seil_len(_RG['A'], TRI_ROLLE)) + cable_bar(),
   soll={'A': {'ellbogenR': (125, 3), 'rumpf': (10, 2)},
         'O': {'ellbogenR': (0, 2), 'griffR': (None, None, 82)}})


# ---------- #2776 Wippendes Trizepsdrücken am Seil ----------
# Kabelturm, Rolle oben (210 cm), Trizepsseil; Schrittstellung, rechter Fuß 50 cm zurück, vorderer Fuß 45 cm vor dem Turm
# (Beschreibung 40: Kopf am Turm); Oberkörper 10° zum Kabel geneigt, Oberarme in Rumpfrichtung an den Rippen, Ellbogen
# 125°. Drücken und zurücklehnen: das Gewicht geht auf den hinteren Fuß, der Oberkörper 10° zurück, die Arme strecken;
# die Hände enden neben den Oberschenkeln knapp hinter den Hüftgelenken.
RK_FEET = {'L': (0.10, 0.0), 'R': (-0.10, 0.50)}
RK_ROLLE = (0.0, -0.45, 2.10)
RK_HIP, RK_BACK = 0.20, 6.0


def rk_pose(e):
    e = round(e, 4)
    p = CX['stand'](round(10.0 - 20.0 * e, 3), RK_FEET, 10.0, hip_y=round(RK_HIP + 0.10 * e, 4))
    ut, f = trunk_dirs(p)
    b = math.radians(RK_BACK * e)                      # Oberarme gehen am Ende etwas hinter die Rumpflinie
    u = [-ut[i] * math.cos(b) - f[i] * math.sin(b) for i in range(3)]
    p = axis_arms(p, round(125.0 * (1 - e), 3), 0.21, u=u, bend=[0.0, -1.0, 0.0],
                  hx=round(0.05 + 0.16 * e, 4))
    return rope_at(CA['twist_arms'](p, -90.0), RK_ROLLE)


_RK, _RK_KEYS = _updown(rk_pose, s(1.0), s(0.4), s(1.6))
_rk_t = turm_y(RK_ROLLE, 'p:RC', last=3, hinten=False)
mv('ex-rocking-triceps-pushdown', _RK,
   ('Kabelturm, Rolle oben (210 cm), Trizepsseil; Schrittstellung, linker Fuß 45 cm vor dem Turm, rechter 50 cm zurück; '
    'Oberkörper 10° zum Kabel geneigt; Oberarme an den Rippen, Ellbogen 125° gebeugt, Hände '
    f'{grip(_RK["A"])[2]:.0f} cm.',
    {'O': 'Drücken und zurücklehnen: Gewicht auf den hinteren Fuß, Oberkörper 10° zurück, die Arme strecken; die Hände '
          f'enden neben den Oberschenkeln 5 cm hinter den Hüftgelenken ({grip(_RK["O"])[2]:.0f} cm); kurz halten.',
     'A': 'Vor und zurück bis 125°.'},
    'Füße.', 'Füße am Boden.'),
   seq_of(_RK_KEYS),
   {'cam': [-3.0, -0.6, 1.30], 'target': [0.0, -0.05, 1.10], 'lens': 32},
   props=G.mit_seil(_rk_t, seil_len(_RK['A'], RK_ROLLE, 'RC')) + rope_props(),
   soll={'A': {'ellbogenR': (125, 3)}, 'O': {'ellbogenR': (0, 3), 'griffR': (None, -36, 82)}})


# ---------- #2778/#2777 Trizepsstrecken sitzend vorgebeugt (Kurzhanteln) ----------
# Sitz am Ende der Flachbank, Füße flach; Oberkörper 70° vor, Brust über den Knien; Oberarme waagerecht nach hinten
# neben dem Rumpf (etwas abgespreizt, damit die Unterarme neben den Oberschenkeln hängen), Unterarme hängen senkrecht,
# Neutralgriff. Strecken: die Unterarme schwenken im Viertelkreis nach hinten bis in Verlängerung der Oberarme
# (Hanteln auf Ellbogenhöhe hinter den Ellbogen).
SBO_BENCH = 0.51


def sbo_body():
    return CX['seated_upright'](0.44, 0.16, 67.2)          # gemessen 70° (Schultern über den Hüften)


def sbo_arm(p, sd, e):
    sx = 1 if sd == 'L' else -1
    p = CX['fly_upper'](p, sd, CX['_norm']([sx * 0.22, 1.0, 0.0]), round(90.0 * (1 - e), 3), [0.0, 0.0, -1.0])
    p = CA['twist_arms'](p, -90.0, sd)
    return one_db(p, world(grip(p, sd)), db_axis_sag(p, sd), pre='D' + sd, half=0.0665, head=0.088)


def sbo2_pose(e):
    p = sbo_body()
    for sd in 'LR':
        p = sbo_arm(p, sd, e)
    return p


_SBO2, _SBO2_KEYS = _updown(sbo2_pose, s(0.9), s(0.5), s(1.6))


def sbo1_pose(e):
    p = sbo_arm(sbo_body(), 'R', e)
    K = joint(p, 'shinL')
    H = joint(p, 'thighL')
    return CA['arm_exact'](p, 'L', [K[0] + 0.01, H[1] + 0.65 * (K[1] - H[1]), K[2] + 0.07], [0.6, 0.3, 0.6])


_SBO1, _SBO1_KEYS = _updown(sbo1_pose, s(0.9), s(0.5), s(1.6))
mv('ex-seated-bent-over-one-arm-dumbbell-triceps-extension', _SBO1,
   ('Sitz am Ende der Flachbank, Füße flach; Oberkörper 70° vor, Brust über den Knien; linke Hand auf dem linken '
    'Oberschenkel; rechter Oberarm waagerecht nach hinten neben dem Rumpf, Unterarm hängt, Kurzhantel im Neutralgriff '
    f'({grip(_SBO1["A"])[2]:.0f} cm, neben dem Oberschenkel).',
    {'O': 'Der Unterarm schwenkt im Viertelkreis nach hinten, bis der Arm gestreckt ist (Hantel auf Ellbogenhöhe, '
          f'{grip(_SBO1["O"])[2]:.0f} cm); kurz halten.',
     'A': 'Zurück, Unterarm hängt.'},
    'Rechter Oberarm, Rumpf, Beine, linke Hand.', 'Gesäß auf der Bank, Füße am Boden.'),
   seq_of(_SBO1_KEYS),
   {'cam': [-2.6, -0.5, 0.90], 'target': [0.0, 0.0, 0.60], 'lens': 34},
   props=G.flachbank(0.0, SBO_BENCH) + one_db_props('DR', 0.0475),
   soll={'A': {'ellbogenR': (90, 2), 'rumpf': (70, 2)}, 'O': {'ellbogenR': (0, 2)}})
mv('ex-seated-bent-over-two-arm-dumbbell-triceps-extension', _SBO2,
   ('Sitz am Ende der Flachbank, Füße flach; Oberkörper 70° vor, Brust über den Knien (Schultergelenke 67 cm); Oberarme '
    'waagerecht nach hinten neben dem Rumpf, Unterarme hängen, Kurzhanteln im Neutralgriff '
    f'({grip(_SBO2["A"])[2]:.0f} cm, neben den Oberschenkeln).',
    {'O': 'Die Unterarme schwenken im Viertelkreis nach hinten, bis die Arme gestreckt sind (Hanteln auf Ellbogenhöhe, '
          f'{grip(_SBO2["O"])[2]:.0f} cm, hinter den Ellbogen); kurz halten.',
     'A': 'Zurück, Unterarme hängen.'},
    'Oberarme, Rumpf, Beine.', 'Gesäß auf der Bank, Füße am Boden.'),
   seq_of(_SBO2_KEYS),
   {'cam': [-2.6, -0.5, 0.90], 'target': [0.0, 0.0, 0.60], 'lens': 34},
   props=G.flachbank(0.0, SBO_BENCH) + one_db_props('DL', 0.0475) + one_db_props('DR', 0.0475),
   soll={'A': {'ellbogenR': (90, 2), 'rumpf': (70, 2)}, 'O': {'ellbogenR': (0, 2)}})


# ---------- #2779 Dip-Maschine sitzend ----------
# Sitz 48 cm (Hüftgelenke 57, Schultergelenke 108), aufrecht, Gurt über den Oberschenkeln, Füße flach. Zwei Griffe
# (Neutralgriff, nach vorn zeigend) an Hebeln um eine Achse hinter und unter dem Sitz. Anfang: Ellbogen 90° nach hinten,
# Oberarme waagerecht nach hinten, Hände 78 cm, 30 cm hinter den Schultergelenken (bei 90° und Griffen auf Höhe der
# unteren Brust, 95 cm, müsste der Unterarm nach oben zeigen; Beschreibung berichtigt). Drücken im Bogen um die Achse
# bis die Arme gestreckt sind, Hände neben den Hüften (48 cm). Der Stapel hebt sich 25 cm.
DM_SEAT = 0.48
DM_GX = 0.24
DM_A = (0.30, 0.78)                     # Hand (y hinter, z) am Anfang
DM_STACK_Y = 0.95


def dm_body():
    from ablauf_lib import ankle_to
    p = CX['seated_upright'](DM_SEAT, 0.16)
    for sd, sx in (('L', 1), ('R', -1)):
        p = ankle_to(p, sd, [sx * 0.16, -0.40, 0.088], pole=(0.0, -1.0, 0.3))
        p['foot' + sd] = dir_to('foot' + sd, [0.0, -math.cos(math.radians(8.5)), -math.sin(math.radians(8.5))])
    return p


def dm_low():
    S = joint(dm_body(), 'upperarmR')
    L = CA['_arm_len']('R') - 1e-4
    y = S[1] + 0.02
    return (y, S[2] - math.sqrt(L * L - (DM_GX - abs(S[0])) ** 2 - (y - S[1]) ** 2))


DM_O = dm_low()


def _circ(a, o):
    """Mittelpunkt auf der Mittelsenkrechten von a und o, der hinter und unter dem Sitz liegt (Abstand 0,40 von der Mitte)."""
    my, mz = (a[0] + o[0]) / 2, (a[1] + o[1]) / 2
    dy, dz = o[0] - a[0], o[1] - a[1]
    n = math.hypot(dy, dz)
    py, pz = dz / n, -dy / n                    # senkrecht zur Sehne
    if py < 0:
        py, pz = -py, -pz
    return (my + 0.40 * py, mz + 0.40 * pz)


DM_AX = _circ(DM_A, DM_O)
DM_R = math.dist(DM_AX, DM_A)
DM_PHI = (math.atan2(DM_A[1] - DM_AX[1], DM_A[0] - DM_AX[0]), math.atan2(DM_O[1] - DM_AX[1], DM_O[0] - DM_AX[0]))


def dm_pose(e):
    e = round(e, 4)
    p = dm_body()
    f = DM_PHI[0] + (DM_PHI[1] - DM_PHI[0]) * e
    y, z = DM_AX[0] + DM_R * math.cos(f), DM_AX[1] + DM_R * math.sin(f)
    for sd, sx in (('L', 1), ('R', -1)):
        p = CA['arm_exact'](p, sd, [sx * DM_GX, y, z], [sx * 0.4, 1.0, 0.0])
        p = CA['twist_arms'](p, -90.0, sd)
    return dict(p, GLx=DM_GX, GLy=round(y, 4), GLz=round(z, 4), GRx=-DM_GX, GRy=round(y, 4), GRz=round(z, 4),
                STKx=0.0, STKy=DM_STACK_Y, STKz=round(0.42 + 0.25 * e, 4))


def dm_props(p):
    ay, az = DM_AX
    T = joint(p, 'shinR')
    out = [G.quader(-0.20, 0.20, -0.19, 0.19, DM_SEAT - 0.07, DM_SEAT, G.POLSTER),
           G.quader(-0.04, 0.04, -0.05, 0.05, 0.05, DM_SEAT - 0.07, G.SCHWARZ),
           G.quader(-0.25, 0.25, T[1] + 0.20, T[1] + 0.30, T[2] + 0.085, T[2] + 0.10, '#2A2E37'),      # Gurt
           G.quader(-0.42, 0.42, -0.25, DM_STACK_Y + 0.25, 0.0, 0.05, G.SCHWARZ)]
    for sx in (-1, 1):
        out.append(G.quader(sx * 0.255 - 0.012, sx * 0.255 + 0.012, T[1] + 0.20, T[1] + 0.30, DM_SEAT - 0.07,
                            T[2] + 0.10, '#2A2E37'))                                                      # Gurtenden
        out.append(G.rohr([sx * 0.36, ay, 0.05], [sx * 0.36, ay, az], 0.04))                             # Ständer
        out.append(G.rohr([sx * 0.30, ay, az], [sx * 0.42, ay, az], 0.05, G.METALL, 0.8))               # Nabe
    out.append(G.rohr([-0.36, ay, 0.05 + 0.02], [0.36, ay, 0.07], 0.035))
    out.append(G.rohr([0.0, ay, 0.07], [0.0, DM_STACK_Y, 0.07], 0.035))
    sy = DM_STACK_Y
    out.append(G.quader(-0.20, 0.20, sy - 0.10, sy + 0.15, 0.05, 1.80, '#16181E'))
    for i in range(12):
        z0 = 0.08 + i * 0.026
        out.append(G.quader(-0.12, 0.12, sy - 0.22, sy - 0.10, z0, z0 + 0.025, '#24272F'))
    out.append({'t': 'box', 'loc': [0.0, 0.0, -0.078], 'scale': [0.12, 0.06, 0.078], 'color': '#24272F', 'pt': 'STK'})
    for x in (-0.06, 0.06):
        out.append(G.rohr([x, sy - 0.16, 0.05], [x, sy - 0.16, 1.75], 0.0125, G.METALL, 0.8))
    for sx, g in ((1, 'GL'), (-1, 'GR')):
        out.append(G.rohr({'at': 'p:' + g, 'off': [0.0, -0.07, 0.0]}, {'at': 'p:' + g, 'off': [0.0, 0.07, 0.0]},
                          0.016, '#2A2E37'))                                                               # Griff
        out.append(G.rohr({'at': 'p:' + g, 'off': [0.0, 0.07, 0.0]}, {'at': 'p:' + g, 'off': [sx * 0.12, 0.07, 0.0]},
                          0.022))
        out.append(G.rohr({'at': 'p:' + g, 'off': [sx * 0.12, 0.07, 0.0]}, [sx * 0.36, ay, az], 0.025))
    return out


_DM, _DM_KEYS = _updown(dm_pose, s(1.0), s(0.3), s(1.7))
mv('ex-seated-dip-machine', _DM,
   ('Dip-Maschine: Sitz 48 cm, aufrecht, Gurt über den Oberschenkeln, Füße flach; Griffe im Neutralgriff hinter dem '
    f'Rumpf, Ellbogen 90° nach hinten (Hände {grip(_DM["A"])[2]:.0f} cm).',
    {'O': 'Die Griffe im Bogen um die Achse hinter dem Sitz nach unten drücken, bis die Arme gestreckt sind (Hände neben '
          f'den Hüften, {grip(_DM["O"])[2]:.0f} cm); der Stapel hebt sich; kurz halten.',
     'A': 'Langsam zurück bis 90°.'},
    'Rumpf aufrecht, Beine.', 'Gesäß im Sitz, Füße am Boden.'),
   seq_of(_DM_KEYS),
   {'cam': [-2.6, -1.1, 1.30], 'target': [0.0, 0.15, 0.80], 'lens': 34},
   props=dm_props(_DM['A']),
   soll={'A': {'ellbogenR': (90, 3)}, 'O': {'ellbogenR': (0, 4)}})


# ---------- #2780 Trizepsdrücken sitzend mit einer Kurzhantel über Kopf ----------
# Hantelbank, Lehne 85°: aufrecht auf dem Sitz, Füße flach, Knie 90°; der Rücken bleibt etwa 18 cm vor der Lehne (die
# Lehne reicht bis 129 cm, an der Lehne fände die Hantel hinter dem Nacken keinen Platz). Eine Kurzhantel senkrecht,
# beide Handflächen von unten an der oberen Scheibe; Arme gestreckt über dem Kopf (Hände 157 cm, Schultergelenke 104).
# Ellbogen beugen bis 120°, die Hantel senkt sich im Bogen hinter den Nacken (Hände 124 cm), die Oberarme bleiben neben
# dem Kopf.
STP_PIVOT = 0.31                        # Drehpunkt der Lehne (Oberfläche) hinter den Hüftgelenken


def stp_body():
    return CX['seated_upright'](0.44, 0.16)


STP_ENDS = oh_ends(stp_body(), TO_HX, 1.20, 120.0, TO_POLE)


def stp_pose(e):
    p = oh_two(stp_body(), e, STP_ENDS, TO_HX, TO_POLE)
    return unter_scheibe(p, 0.0675, 0.10)


_STP, _STP_KEYS = _updown(stp_pose, s(1.4), s(0.2), s(1.4))
mv('ex-seated-triceps-press', _STP,
   ('Hantelbank, Lehne 85°: aufrecht auf dem Sitz, Rücken frei vor der Lehne, Knie 90°, Füße flach; eine Kurzhantel '
    'senkrecht, beide Handflächen von unten an der oberen Scheibe; Arme gestreckt über dem Kopf '
    f'(Griff {grip(_STP["A"])[2]:.0f} cm).',
    {'O': 'Ellbogen beugen bis 120°, die Oberarme bleiben neben dem Kopf; die Hantel senkt sich im Bogen hinter den Nacken '
          f'({grip(_STP["O"])[2]:.0f} cm).',
     'A': 'Strecken bis über den Kopf.'},
    'Oberarme, Rumpf, Beine.', 'Gesäß auf dem Sitz, Füße am Boden.'),
   seq_of(_STP_KEYS),
   {'cam': [-2.8, -1.0, 1.40], 'target': [0.0, 0.10, 1.05], 'lens': 36},
   props=G.hantelbank(85, 0.0, (STP_PIVOT, 0.44)) + one_db_props('DB', 0.055),
   soll={'A': {'ellbogenR': (0, 3)}, 'O': {'ellbogenR': (120, 3), 'griffR': (None, None, 124)}})


# ---------- #2781 Skull Crusher mit Kurzhanteln hinter den Kopf ----------
# Flachbank; zwei Kurzhanteln (8 kg) im Neutralgriff, Hände 50 cm auseinander (neben dem Helm vorbei); Arme gestreckt,
# Oberarme 15° hinter der Senkrechten (zum Kopf): Hanteln 118 cm (Beschreibung 108 berichtigt). Beim Senken neigen sich die
# Oberarme weiter zum Kopf (59°), die Ellbogen beugen bis 70°: die Hanteln enden 10 cm hinter dem Scheitel neben dem
# Bankende auf 55 cm.
SKD_HX = 0.25
SKD_E1, SKD_T1 = 69.6908, -59.2336        # solve_arc(fb_body(), 0.25, 0.25, (1.05, 0.55), x0=(100, -40))


def skd_pose(e):
    e = round(e, 4)
    p = tilt_arc(fb_body(), round(SKD_E1 * e, 3), round(-15.0 + (SKD_T1 + 15.0) * e, 3), SKD_HX, SKD_HX)
    for sd in 'LR':
        p = one_db(p, world(grip(p, sd)), db_axis_sag(p, sd), pre='D' + sd, half=0.0665, head=0.088)
    return p


_SKD, _SKD_KEYS = _updown(skd_pose, s(1.4), s(0.2), s(1.4))
mv('ex-skullcrusher-dumbbells', _SKD,
   ('Rückenlage auf der Flachbank, Füße flach am Boden; zwei Kurzhanteln im Neutralgriff, Hände 50 cm auseinander; Arme '
    f'gestreckt, Oberarme 15° hinter der Senkrechten (Hanteln {grip(_SKD["A"])[2]:.0f} cm).',
    {'O': 'Die Oberarme neigen sich weiter zum Kopf, die Ellbogen beugen; die Hanteln senken sich im Bogen bis 10 cm '
          'hinter den Scheitel neben das Bankende (55 cm).',
     'A': 'Strecken bis die Oberarme 15° hinter der Senkrechten stehen.'},
    'Rumpf, Beine.', 'Kopf, Schultern und Gesäß auf der Bank, Füße am Boden.'),
   seq_of(_SKD_KEYS),
   {'cam': [-2.8, 0.20, 0.90], 'target': [0.0, 0.40, 0.75], 'lens': 38},
   props=G.flachbank(0.0, FB_MID) + one_db_props('DL', 0.0475) + one_db_props('DR', 0.0475),
   soll={'A': {'ellbogenR': (0, 2), 'griffR': (None, None, 118)},
         'O': {'griffR': (None, None, 55)}})


# ---------- #2782 Skull Crusher (SZ-Stange 25 kg) ----------
# Wie #2754: Flachbank, Obergriff an den inneren Knicken (25 cm), Arme senkrecht über den Schultern (Stange 120 cm,
# Ellbogen 89 cm); Ellbogen 0 → 110°, die Stange im Bogen um die Ellbogen bis knapp über die Stirn (77 cm).
_SKC, _SKC_KEYS = _updown(ezs_pose, s(1.4), s(0.2), s(1.2), hold0=s(0.2))
mv('ex-skullcrusher', _SKC,
   ('Rückenlage auf der Flachbank (44 cm), Füße flach am Boden; SZ-Stange (25 kg) im Obergriff an den inneren Knicken '
    f'(Handmitten 25 cm); Arme senkrecht über den Schultern (Stange {grip(_SKC["A"])[2]:.0f} cm), Ellbogen zeigen nach vorn.',
    {'O': f'Ellbogen beugen bis 110°, die Ellbogen bleiben stehen; die Stange im Bogen bis knapp über die Stirn '
          f'({grip(_SKC["O"])[2]:.0f} cm).',
     'A': 'Strecken; oben kurz halten.'},
    'Oberarme, Rumpf, Beine.', 'Kopf, Schultern und Gesäß auf der Bank, Füße am Boden.'),
   seq_of(_SKC_KEYS),
   {'cam': [-2.4, -1.2, 1.20], 'target': [0.0, 0.40, 0.75], 'lens': 36},
   props=G.flachbank(0.0, FB_MID) + G.sz_stange('BB', 'x'),
   soll={'A': {'ellbogenR': (0, 2), 'griffR': (None, None, 120)},
         'O': {'ellbogenR': (110, 2), 'griffR': (None, None, 77)}})


# ---------- #2783 Trizepsstrecken über Kopf am Schlitten ----------
# Rücken zum Schlitten (Prowler, 20 kg), Zugseil 3,5 m mit zwei Griffen, gespannt über die Schulter; Schrittstellung
# (links vorn), Oberkörper 20° vor; Oberarme neben dem Kopf 60° über der Waagerechten, Hände zusammen hinter dem Kopf,
# Ellbogen 130°. Strecken nach vorn oben in Verlängerung der Oberarme: der Schlitten rutscht heran; zurück (das Seil
# hängt etwas durch, der Schlitten bleibt liegen); dann ein Schritt nach vorn (links, rechts zieht nach), bis das Seil
# wieder gespannt ist. Danach beginnt der Clip von vorn.
SO2_ROPE = 3.5


def so2_arms(p, e):
    c, sn = math.cos(math.radians(60)), math.sin(math.radians(60))
    return axis_arms(p, round(130.0 * (1 - e), 3), 0.15, u=[0.0, -c, sn], bend=[0.0, 1.0, 0.0],
                     hx=round(0.04 + 0.11 * e, 4))


def so2_body(dy=0.0, lift=None):
    """Schrittstellung wie ot_body, um dy nach vorn verschoben; lift = (Seite, Anteil) für den schwingenden Fuß."""
    feet = {k: (v[0], v[1] - dy) for k, v in OT_FEET.items()}
    return CX['stand'](20.0, feet, 10.0, hip_y=round(-dy, 4))


def so2_eye(rc):
    """Öse des Schlittens hinter der Figur, Seil gespannt (Länge SO2_ROPE) bis zum Knoten rc."""
    dz = rc[2] - 0.10
    return [0.0, rc[1] + math.sqrt(SO2_ROPE ** 2 - dz * dz), 0.10]


def so2_rc(e, dy=0.0):
    return rope_at(so2_arms(so2_body(dy), e), [0.0, 5.0, 0.10], strand=0.30)


SO2_EYE0 = so2_eye([so2_rc(0.0)['RC' + k] for k in 'xyz'])
SO2_EYE1 = so2_eye([so2_rc(1.0)['RC' + k] for k in 'xyz'])
SO2_STEP = round(SO2_EYE0[1] - SO2_EYE1[1], 4)


def so2_pose(e, step=0.0):
    """e: Strecken (Schlitten folgt) bzw. step (0–1): Schritt links, dann rechts, Arme in Ausgangslage."""
    from ablauf_lib import ankle_to
    c = lambda v: 0.5 - 0.5 * math.cos(math.pi * max(0.0, min(1.0, v)))
    if step:
        tl, tr = c(2 * step), c(2 * step - 1)
        feet = {'L': (OT_FEET['L'][0], OT_FEET['L'][1] - SO2_STEP * tl),
                'R': (OT_FEET['R'][0], OT_FEET['R'][1] - SO2_STEP * tr)}
        p = CX['stand'](20.0, feet, 10.0, knee_leg='R' if step < 0.5 else 'L',
                        hip_y=round(-SO2_STEP * (tl + tr) / 2, 4))
        for sd, k in (('L', 2 * step), ('R', 2 * step - 1)):
            if 0.0 < k < 1.0:
                sx = 1 if sd == 'L' else -1
                p = ankle_to(p, sd, [sx * 0.10, feet[sd][1], 0.088 + 0.07 * math.sin(math.pi * k)],
                             pole=(0.0, -1.0, 0.0))
        p = so2_arms(p, 0.0)
        eye = SO2_EYE1
    else:
        p = so2_arms(so2_body(), e)
        eye = None
    p = rope_at(p, [0.0, 5.0, 0.10], strand=0.30)
    if eye is None:
        eye = so2_eye([p['RC' + k] for k in 'xyz']) if e >= 0 else SO2_EYE1
    return dict(p, SLx=eye[0], SLy=round(eye[1], 4), SLz=eye[2])


def so2_poses():
    c = lambda t: 0.5 - 0.5 * math.cos(math.pi * t)
    keys = [(f, 'A' if f == 0 else 'U%d' % f, so2_pose(c(f / 19))) for f in (0, 5, 10, 15)]
    keys.append((19, 'O', so2_pose(1.0)))
    keys += [(f, 'D%d' % f, dict(so2_pose(c(1 - (f - 19) / 19)), SLx=SO2_EYE1[0], SLy=round(SO2_EYE1[1], 4),
                                  SLz=SO2_EYE1[2])) for f in (24, 29, 34)]
    keys.append((38, 'B', dict(so2_pose(0.0), SLx=SO2_EYE1[0], SLy=round(SO2_EYE1[1], 4), SLz=SO2_EYE1[2])))
    keys += [(f, 'S%d' % f, so2_pose(0.0, (f - 38) / 20)) for f in (41, 44, 48, 51, 54)]
    keys.append((58, 'E', so2_pose(0.0, 1.0)))
    return timed(keys, 58)


def so2_props():
    eye = G.schlitten_oese(SO2_EYE0[1] + 0.05, hinten=True)
    return CA['moving'](G.schlitten(SO2_EYE0[1] + 0.05, hinten=True, scheiben=1), eye, 'SL') + [
        {'t': 'line', 'from': 'p:SL', 'to': 'p:RC', 'r': 0.015, 'color': '#C8B27A'}] + rope_props()


_SO2, _SO2_KEYS = so2_poses()
mv('ex-sled-overhead-triceps-extension', _SO2,
   ('Rücken zum Schlitten (20 kg), Zugseil 3,5 m mit zwei Griffen, gespannt über die Schulter; Schrittstellung (links vorn), '
    'Oberkörper 20° vor; Oberarme neben dem Kopf 60° über der Waagerechten, Ellbogen 130°, Hände zusammen hinter dem '
    f'Kopf ({grip(_SO2["A"])[2]:.0f} cm).',
    {'O': f'Arme strecken nach vorn oben bis {grip(_SO2["O"])[2]:.0f} cm; der Schlitten gleitet '
          f'{SO2_STEP * 100:.0f} cm heran.',
     'B': 'Zurück hinter den Kopf; der Schlitten bleibt liegen.',
     'E': 'Ein Schritt nach vorn (links, rechts zieht nach), bis das Seil wieder gespannt ist; danach von vorn.'},
    'Oberarme, Rumpfneigung.', 'Füße am Boden (außer beim Schritt).'),
   seq_of(_SO2_KEYS),
   {'cam': [-2.3, -2.9, 1.50], 'target': [0.0, 0.4, 0.95], 'lens': 26},
   props=so2_props(),
   soll={'A': {'ellbogenR': (130, 5), 'rumpf': (20, 2)}, 'O': {'ellbogenR': (0, 3)}})


# ---------- #2784 Schnelles Trizepsstrecken über Kopf mit Band ----------
# Hantelbank flach gestellt, längs unter der Figur; Stand breit über der Bank (Füße beidseits, Sprunggelenke ±32 cm,
# damit die Beine neben dem Polster stehen), Rücken zum Anker: das Band (rot) liegt um den hinteren Fuß der Bank, zwei
# Stränge hinter dem Rücken hoch zu den Fäusten. Oberarme senkrecht neben dem Kopf (Ellbogen 170 cm), Hände hinter dem
# Kopf (150 cm); schnell strecken bis über den Kopf (202 cm: im breiten Stand stehen die Schultern 3 cm tiefer),
# langsam zurück.
SBT_FEET = {'L': (0.32, 0.0), 'R': (-0.32, 0.0)}
SBT_PIVOT = 0.05


def sbt_pose(e, low=None):
    p = st_body(0.0, SBT_FEET)
    elbow = (SBT_LOW if low is None else low) * (1 - round(e, 4))
    return axis_arms(p, elbow, 0.15, u=[0.0, 0.0, 1.0], bend=[0.0, 1.0, 0.0], hx=round(0.05 + 0.10 * e, 4))


SBT_LOW = bis(lambda a: grip(sbt_pose(0.0, a))[2] - 150.0, 90, 175)
SBT_ANCHOR_Y = SBT_PIVOT + 0.80                          # hinterer Fuß der Bank


_SBT, _SBT_KEYS = _updown(sbt_pose, s(0.3), 0, s(0.9))
mv('ex-speed-band-overhead-triceps', _SBT,
   ('Hantelbank flach, längs; Stand breit über der Bank mit dem Rücken zum Anker, Widerstandsband (rot) um den hinteren '
    'Fuß der Bank, die Stränge hinter dem Rücken hoch; Oberarme senkrecht neben dem Kopf (Ellbogen '
    f'{joint(_SBT["A"], "forearmR")[2] * 100:.0f} cm), Hände hinter dem Kopf ({grip(_SBT["A"])[2]:.0f} cm).',
    {'O': f'Schnell strecken bis über den Kopf ({grip(_SBT["O"])[2]:.0f} cm); das Band dehnt sich.',
     'A': 'Langsam zurück hinter den Kopf.'},
    'Oberarme, Rumpf, Beine.', 'Füße am Boden.'),
   seq_of(_SBT_KEYS),
   {'cam': [-3.0, -1.4, 1.60], 'target': [0.0, 0.15, 1.20], 'lens': 32},
   props=G.hantelbank(0, 0.0, (SBT_PIVOT, 0.44)) + band_two(SBT_ANCHOR_Y, 0.05, 0.10),
   soll={'A': {'griffR': (None, None, 150)}, 'O': {'ellbogenR': (0, 2), 'griffR': (None, None, 202)}})


# ---------- #2785 Einarmiges Trizepsstrecken stehend vorgebeugt ----------
# Wie #2744 (Stand hüftbreit, Knie 20°, Oberkörper 75° vor), linke Hand auf dem linken Knie; rechter Oberarm waagerecht
# nach hinten am Rumpf, Unterarm hängt, Kurzhantel im Neutralgriff: Griff 71 → 104 cm (Beschreibung 67 → 100 berichtigt).
def sbs1_pose(e):
    p = st_body(DK_LEAN, None, DK_KNEE)
    p = CX['fly_upper'](p, 'R', CX['_norm']([-0.16, 1.0, 0.0]), round(90.0 * (1 - e), 3), [0.0, 0.0, -1.0])
    p = CA['twist_arms'](p, -90.0, 'R')
    p = one_db(p, world(grip(p, 'R')), db_axis_sag(p, 'R'), pre='DR', half=0.0665, head=0.088)
    K = joint(p, 'shinL')
    return CA['arm_exact'](p, 'L', [K[0] + 0.01, K[1] - 0.03, K[2] + 0.07], [0.6, 0.2, 0.6])


_SBS1, _SBS1_KEYS = _updown(sbs1_pose, s(0.9), s(0.5), s(1.6))
mv('ex-standing-bent-over-one-arm-dumbbell-triceps-extension', _SBS1,
   ('Stand hüftbreit, Knie 20°, Oberkörper 75° vor, Rücken gerade; linke Hand auf dem linken Knie; rechter Oberarm '
    'waagerecht nach hinten am Rumpf, Unterarm hängt senkrecht, Kurzhantel im Neutralgriff '
    f'(Griff {grip(_SBS1["A"])[2]:.0f} cm).',
    {'O': 'Ellbogen strecken, bis der Arm ganz waagerecht ist; die Hantel schwenkt im Viertelkreis nach hinten oben bis auf '
          f'Ellbogenhöhe ({grip(_SBS1["O"])[2]:.0f} cm); kurz halten.',
     'A': 'Zurück, Unterarm hängt.'},
    'Rechter Oberarm, Rumpf, linke Hand am Knie.', 'Füße am Boden.'),
   seq_of(_SBS1_KEYS),
   {'cam': [-2.7, 0.1, 0.90], 'target': [0.0, 0.0, 0.75], 'lens': 40},
   props=one_db_props('DR', 0.0475),
   soll={'A': {'ellbogenR': (90, 2), 'rumpf': (75, 2), 'griffR': (None, None, 71)},
         'O': {'ellbogenR': (0, 2), 'griffR': (None, None, 104)}})


# ---------- #2786 Beidarmiges Trizepsstrecken stehend vorgebeugt ----------
# Wie #2744 mit Handflächen zum Körper (Neutralgriff): Griff 71 → 104 cm (Beschreibung 67 → 100 berichtigt).
_SBS2, _SBS2_KEYS = _updown(dk_pose, s(0.9), s(0.5), s(1.6))
mv('ex-standing-bent-over-two-arm-dumbbell-triceps-extension', _SBS2,
   ('Stand hüftbreit, Knie 20°, Oberkörper 75° vor, Rücken gerade; zwei Kurzhanteln, Handflächen zum Körper; Oberarme '
    f'waagerecht nach hinten am Rumpf, Unterarme hängen senkrecht (Griff {grip(_SBS2["A"])[2]:.0f} cm).',
    {'O': 'Ellbogen strecken, bis die Arme ganz waagerecht sind; die Hanteln schwenken im Viertelkreis nach hinten oben '
          f'bis auf Ellbogenhöhe ({grip(_SBS2["O"])[2]:.0f} cm); kurz halten.',
     'A': 'Zurück, Unterarme hängen.'},
    'Oberarme, Rumpf.', 'Füße am Boden.'),
   seq_of(_SBS2_KEYS),
   {'cam': [-2.7, 0.1, 0.90], 'target': [0.0, 0.0, 0.75], 'lens': 40},
   props=one_db_props('DL', 0.0475) + one_db_props('DR', 0.0475),
   soll={'A': {'ellbogenR': (90, 2), 'rumpf': (75, 2), 'griffR': (None, None, 71)},
         'O': {'ellbogenR': (0, 2), 'griffR': (None, None, 104)}})


# ---------- #2787 Trizepsstrecken stehend mit einer Kurzhantel ----------
# Wie #2752, Füße schulterbreit (Sprunggelenke ±18 cm): eine Kurzhantel (20 kg) senkrecht, beide Handflächen von unten an
# der oberen Scheibe, Arme gestreckt über dem Kopf. Senken, bis die Unterarme die Bizepse berühren (Ellbogen 145°):
# Hände hinter dem Kopf auf 156 cm, die Oberarme bleiben neben dem Kopf (leicht nach vorn).
SDT_FEET = {'L': (0.18, 0.0), 'R': (-0.18, 0.0)}


def sdt_body():
    return st_body(0.0, SDT_FEET)


SDT_ENDS = oh_ends(sdt_body(), TO_HX, 1.48, 145.0, TO_POLE)


def sdt_pose(e):
    p = oh_two(sdt_body(), e, SDT_ENDS, TO_HX, TO_POLE)
    return unter_scheibe(p, 0.07, 0.12)


_SDT, _SDT_KEYS = _updown(sdt_pose, s(1.5), s(0.2), s(1.5))
mv('ex-standing-dumbbell-triceps-extension', _SDT,
   ('Stand schulterbreit, Bauch fest; eine Kurzhantel (20 kg) senkrecht, beide Handflächen von unten an der oberen '
    f'Scheibe; Arme gestreckt über dem Kopf (Griff {grip(_SDT["A"])[2]:.0f} cm).',
    {'O': 'Ellbogen beugen, bis die Unterarme die Bizepse berühren (145°); die Hantel senkt sich im Bogen hinter den Kopf '
          f'({grip(_SDT["O"])[2]:.0f} cm).',
     'A': 'Strecken bis über den Kopf.'},
    'Oberarme, Rumpf, Beine.', 'Füße am Boden.'),
   seq_of(_SDT_KEYS),
   {'cam': [-3.0, -0.3, 1.60], 'target': [0.0, 0.05, 1.18], 'lens': 34},
   props=one_db_props('DB', 0.065),
   soll={'A': {'ellbogenR': (0, 3), 'rumpf': (0, 2)},
         'O': {'ellbogenR': (145, 3), 'griffR': (None, None, 156)}})


# ---------- #2788 Einarmiges Trizepsstrecken am tiefen Kabel (links, Handfläche nach vorn) ----------
# Wie #2770, aber mit dem linken Arm (so beschrieben) und Handfläche nach vorn: Stand hüftbreit mit dem Rücken zum Turm
# (Rolle tief, 55 cm hinter den Sprunggelenken); linker Oberarm senkrecht neben dem Kopf, gestreckt 205 cm (Beschreibung
# 203 berichtigt), senken hinter den Kopf auf 150 cm. Rechter Arm hängt.
LP_ROLLE = (0.165, 0.55, 0.10)


def lp_pose(e, low=None):
    p = st_body()
    elbow = round((LP_LOW if low is None else low) * e, 3)
    p = CX['fly_upper'](p, 'L', CX['_norm']([0.05, 0.0, 1.0]), elbow, [0.0, 1.0, 0.0])
    p = CA['twist_arms'](p, 0.0, 'L')
    return hang_arm(p, 'R')


LP_LOW = bis(lambda a: grip(lp_pose(1.0, a), 'L')[2] - 150.0, 90, 175)
_LP, _LP_KEYS = _updown(lp_pose, s(1.4), s(0.2), s(1.4))
_lp_t = turm_y(LP_ROLLE, 'handL', last=3)
mv('ex-standing-low-pulley-one-arm-triceps-extension', _LP,
   ('Kabelturm, Rolle tief, Einhandgriff; Stand hüftbreit mit dem Rücken zum Turm, das Kabel läuft hinter dem Rücken '
    f'hoch; linker Arm senkrecht gestreckt über dem Kopf ({grip(_LP["A"], "L")[2]:.0f} cm), Handfläche nach vorn; rechter '
    'Arm hängt.',
    {'O': 'Der Oberarm bleibt senkrecht neben dem Kopf; der Unterarm senkt den Griff im Bogen hinter den Kopf (150 cm).',
     'A': 'Strecken bis über den Kopf.'},
    'Oberarm, Rumpf, Beine, rechter Arm.', 'Füße am Boden.'),
   seq_of(_LP_KEYS),
   {'cam': [2.6, 2.0, 1.60], 'target': [0.0, 0.15, 1.30], 'lens': 32},
   props=G.mit_seil(_lp_t, math.dist(LP_ROLLE, world(grip(_LP['A'], 'L')))) + [CX['d_griff']('L')],
   soll={'A': {'ellbogenL': (0, 2), 'griffL': (None, None, 205)},
         'O': {'griffL': (None, None, 150)}})


# ---------- #2789 Einarmiges Trizepsstrecken stehend mit Kurzhantel ----------
# Stand hüftbreit; rechter Arm senkrecht gestreckt, Kurzhantel (10 kg) quer, Handfläche nach vorn (205 cm, Beschreibung
# 203 berichtigt); linke Hand an der Hüfte. Der Oberarm bleibt senkrecht, der Unterarm senkt die Hantel hinter dem Kopf
# zur linken Schulter (Griff 150 cm).
def hip_hand(p, sd='L'):
    sx = 1 if sd == 'L' else -1
    H = joint(p, 'thigh' + sd)
    return CA['arm_exact'](p, sd, [sx * 0.19, H[1] + 0.02, H[2] + 0.07], [sx * 1.0, 0.6, 0.0])


def sod_axis(p, sd='R'):
    E, H = joint(p, 'forearm' + sd), joint(p, 'hand' + sd)
    f = CX['_norm']([H[i] - E[i] for i in range(3)])
    return CX['_norm']([1.0 - f[0] * f[0], -f[0] * f[1], -f[0] * f[2]])


def sod_pose(e, low=None):
    p = st_body()
    elbow = round((SOD_LOW if low is None else low) * e, 3)
    p = CX['fly_upper'](p, 'R', CX['_norm']([-0.03, 0.0, 1.0]), elbow, CX['_norm']([0.6, 1.0, 0.0]))
    p = CA['twist_arms'](p, 0.0, 'R')
    p = hip_hand(p)
    return one_db(p, world(grip(p)), sod_axis(p), pre='DB', half=0.06, head=0.06)


SOD_LOW = bis(lambda a: grip(sod_pose(1.0, a))[2] - 150.0, 90, 175)
_SOD, _SOD_KEYS = _updown(sod_pose, s(1.4), s(0.2), s(1.4))
mv('ex-standing-one-arm-dumbbell-triceps-extension', _SOD,
   ('Stand hüftbreit; rechter Arm senkrecht gestreckt, Kurzhantel (10 kg) quer, Handfläche nach vorn '
    f'({grip(_SOD["A"])[2]:.0f} cm); linke Hand an der Hüfte.',
    {'O': 'Der Oberarm bleibt senkrecht; der Unterarm senkt die Hantel hinter dem Kopf zur linken Schulter (150 cm).',
     'A': 'Strecken bis über den Kopf.'},
    'Rechter Oberarm, Rumpf, Beine, linke Hand an der Hüfte.', 'Füße am Boden.'),
   seq_of(_SOD_KEYS),
   {'cam': [-2.6, 2.0, 1.60], 'target': [0.0, 0.10, 1.35], 'lens': 34},
   props=one_db_props('DB', 0.05),
   soll={'A': {'ellbogenR': (0, 2), 'griffR': (None, None, 205)},
         'O': {'griffR': (None, None, 150)}})


# ---------- #2790 Trizepsstrecken über Kopf mit Langhantel (stehend, Füße schulterbreit) ----------
# Wie #2729: leichte Langhantel (je Seite 5 kg), Obergriff 35 cm (Handmitten), Füße schulterbreit; Arme gestreckt über
# dem Kopf (Stange 205 cm, Beschreibung 203 berichtigt), Oberarme 4° vor der Senkrechten neben dem Kopf; senken hinter den Kopf
# auf 150 cm (Bogen um die Ellbogen).
SOB_GX = 0.175


def sob_pose(e, low=None):
    return bar_pt(oh_arms(st_body(0.0, SDT_FEET), BT_FWD, round((SOB_LOW if low is None else low) * e, 3), SOB_GX))


SOB_LOW = bis(lambda a: grip(sob_pose(1.0, a))[2] - 150.0, 60, 175)
_SOB, _SOB_KEYS = _updown(sob_pose, s(1.5), s(0.2), s(1.5))
mv('ex-standing-overhead-barbell-triceps-extension', _SOB,
   ('Stand, Füße schulterbreit; leichte Langhantel (je Seite 5 kg) im Obergriff, Handmitten 35 cm; Arme gestreckt über dem '
    f'Kopf (Stange {grip(_SOB["A"])[2]:.0f} cm).',
    {'O': f'Ellbogen {SOB_LOW:.0f}° gebeugt, die Oberarme bleiben neben dem Kopf; Stange hinter dem Kopf auf 150 cm.',
     'A': 'Strecken bis über den Kopf.'},
    'Oberarme neben dem Kopf, Rumpf, Beine.', 'Füße am Boden.'),
   seq_of(_SOB_KEYS),
   {'cam': [-3.4, -0.3, 1.60], 'target': [0.0, 0.10, 1.25], 'lens': 35},
   props=G.langhantel('BB', scheibe=LIGHT_PLATE),
   soll={'A': {'ellbogenR': (0, 2), 'rumpf': (0, 2)}, 'O': {'griffR': (None, None, 150)}})


# ---------- #2791 Trizepsstrecken mit Handtuch ----------
# Stand hüftbreit; Handtuch (100 cm) senkrecht hinter dem Rücken, gespannt: rechte Hand hält es oben, Arm senkrecht
# gestreckt über dem Kopf (205 cm); linke Hand hält es hinter dem Rücken. Mit gespanntem Handtuch bewegen sich beide
# Hände gleich weit: die linke kommt hinter dem Rücken nur von 125 cm (Mitte des Rückens) bis 90 cm (Gesäß) herunter,
# deshalb liegen 80 cm Handtuch zwischen den Händen und die rechte Hand sinkt hinter dem Kopf nur bis 170 cm
# (Beschreibung: von Hüfthöhe aus und bis 150 cm, das ginge nur mit der linken Hand bei 50 cm).
TW_LEN = 0.80


def tw_pose(e, low=None):
    p = st_body()
    elbow = round((TW_LOW if low is None else low) * e, 3)
    p = CX['fly_upper'](p, 'R', CX['_norm']([-0.15, 0.0, 1.0]), elbow, CX['_norm']([0.3, 1.0, 0.0]))   # leicht
    # abgespreizt: das Handtuch läuft neben dem Helm vorbei
    p = CA['twist_arms'](p, 0.0, 'R')
    g = world(grip(p))
    return CA['arm_exact'](p, 'L', [g[0] + 0.02, 0.17, g[2] - TW_LEN], [1.0, 0.4, -0.3])


TW_LOW = bis(lambda a: grip(tw_pose(1.0, a))[2] - (90.0 + TW_LEN * 100), 60, 175)
_TW, _TW_KEYS = _updown(tw_pose, s(1.4), 0, s(1.6))
mv('ex-standing-towel-triceps-extension', _TW,
   ('Stand hüftbreit; Handtuch senkrecht hinter dem Rücken, gespannt: die rechte Hand hält es oben, Arm senkrecht gestreckt '
    f'über dem Kopf ({grip(_TW["A"])[2]:.0f} cm); die linke Hand hält es hinter dem Rücken '
    f'({grip(_TW["A"], "L")[2]:.0f} cm).',
    {'O': 'Die linke Hand zieht das Handtuch nach unten, der rechte Ellbogen beugt; die rechte Hand sinkt hinter den Kopf '
          f'({grip(_TW["O"])[2]:.0f} cm), die linke bis ans Gesäß ({grip(_TW["O"], "L")[2]:.0f} cm).',
     'A': 'Der rechte Arm streckt gegen den Zug.'},
    'Rechter Oberarm, Rumpf, Beine.', 'Füße am Boden.'),
   seq_of(_TW_KEYS),
   {'cam': [-2.6, 2.0, 1.50], 'target': [0.0, 0.10, 1.30], 'lens': 34},
   props=[{'t': 'line', 'from': 'handR', 'to': 'handL', 'r': 0.022, 'color': '#D9D4C7', 'ueber': 0.08},
          {'t': 'line', 'from': 'handL', 'to': 'handR', 'r': 0.022, 'color': '#D9D4C7', 'ueber': 0.08, 'frei': True}],
   soll={'A': {'ellbogenR': (0, 2), 'griffR': (None, None, 205)},
         'O': {'griffR': (None, None, 170)}})


# ---------- #2792 Tate Press ----------
# Wie #2753 (ex-dumbell-tate-press): Flachbank, zwei Kurzhanteln quer in einer Linie, innere Enden berühren sich, Hände
# 33,5 cm auseinander über der Brustmitte (119 cm); Ellbogen seitlich nach außen, die Hanteln kippen und setzen mit den
# inneren Köpfen auf der Brust auf (Griffmitten 76 cm).
_TP3, _TP3_KEYS = _updown(tt_pose, s(1.4), s(0.2), s(1.4))
mv('ex-tate-press', _TP3,
   ('Rückenlage auf der Flachbank, Füße flach am Boden; zwei Kurzhanteln im Obergriff quer in einer Linie, die inneren '
    f'Enden berühren sich; Arme senkrecht (Hanteln {grip(_TP3["A"])[2]:.0f} cm).',
    {'O': 'Die Ellbogen gehen seitlich nach außen, die Hände senkrecht nach unten; die Hanteln kippen mit den inneren Enden '
          'nach unten und setzen mit den inneren Köpfen auf der Brust auf.',
     'A': 'Strecken; die Hanteln richten sich wieder waagerecht aus.'},
    'Rumpf, Beine.', 'Kopf, Schultern und Gesäß auf der Bank, Füße am Boden.'),
   seq_of(_TP3_KEYS),
   {'cam': [-2.4, -1.2, 0.90], 'target': [0.0, 0.25, 0.75], 'lens': 36},
   props=G.flachbank(0.0, FB_MID) + one_db_props('DL') + one_db_props('DR'),
   soll={'A': {'ellbogenR': (0, 3), 'griffR': (None, None, 119)},
         'O': {'griffR': (None, None, 76)}})


# ---------- #2793 Trizeps-Pushdown (gerade Stange) ----------
# Stand 45 cm vor dem Turm (Beschreibung 35: Helm am Turm, wie #2775), Rolle oben 210 cm, gerade Stange 50 cm; Füße
# 30 cm, Knie 10°, Oberkörper 10° vor; Obergriff, Handmitten 25 cm; Oberarme fast senkrecht an den Rippen; Ellbogen 125° →
# gestreckt, die Stange im Bogen um die Ellbogen vor die Oberschenkel. Der Stapel hebt sich 25 cm.
TRI_TW = -90.0


def tri_pose(e):
    return tri_arms(e, 0.125, TRI_TW)


_TRI, _TRI_KEYS = _updown(tri_pose, s(0.8), s(0.3), s(1.5))
_tri_t = turm_y(TRI_ROLLE, 'p:BB', last=3, hinten=False)
mv('ex-tri', _TRI,
   ('Kabelturm, Rolle oben (210 cm), gerade Stange; Stand 45 cm vor dem Turm, Füße 30 cm, Knie 10°, Oberkörper 10° vor; '
    f'Oberarme fast senkrecht an den Rippen (Ellbogen {joint(_TRI["A"], "forearmR")[2] * 100:.0f} cm); Obergriff, Handmitten '
    f'25 cm; Ellbogen 125° gebeugt, Stange {grip(_TRI["A"])[2]:.0f} cm vor der Brust.',
    {'O': f'Nur die Ellbogen strecken; die Stange im Bogen nach unten bis {grip(_TRI["O"])[2]:.0f} cm vor die '
          'Oberschenkel; der Stapel hebt sich; kurz halten.',
     'A': 'Gleicher Bogen zurück bis 125°.'},
    'Oberarme an den Rippen, Rumpf, Beine.', 'Füße am Boden.'),
   seq_of(_TRI_KEYS),
   {'cam': [-3.0, -0.6, 1.30], 'target': [0.0, -0.15, 1.10], 'lens': 32},
   props=G.mit_seil(_tri_t, seil_len(_TRI['A'], TRI_ROLLE)) + cable_bar(),
   soll={'A': {'ellbogenR': (125, 3), 'rumpf': (10, 2)},
         'O': {'ellbogenR': (0, 2)}})


# ---------- #2794 Trizepsdrücken am Kabel mit Stange (Füße schulterbreit) ----------
# Wie #2793 (ex-tri), Füße schulterbreit (Sprunggelenke ±18 cm).
def tcb_pose(e):
    return tri_arms(e, 0.125, TRI_TW, feet=SDT_FEET)


_TCB, _TCB_KEYS = _updown(tcb_pose, s(0.9), 0, s(1.5))
_tcb_t = turm_y(TRI_ROLLE, 'p:BB', last=3, hinten=False)
mv('ex-triceps-extensions-on-cable-with-bar', _TCB,
   ('Kabelturm, Rolle oben (210 cm), gerade Stange; Stand 45 cm vor dem Turm, Füße schulterbreit, Knie 10°, Oberkörper '
    '10° vor; Oberarme fast senkrecht an den Rippen; Obergriff, Handmitten 25 cm; Ellbogen 125° gebeugt, Stange '
    f'{grip(_TCB["A"])[2]:.0f} cm vor der Brust.',
    {'O': f'Nur die Ellbogen strecken; die Stange im Bogen nach unten bis {grip(_TCB["O"])[2]:.0f} cm vor die '
          'Oberschenkel.',
     'A': 'Gleicher Bogen zurück bis 125°.'},
    'Oberarme an den Rippen, Rumpf, Beine.', 'Füße am Boden.'),
   seq_of(_TCB_KEYS),
   {'cam': [-3.0, -0.6, 1.30], 'target': [0.0, -0.15, 1.10], 'lens': 32},
   props=G.mit_seil(_tcb_t, seil_len(_TCB['A'], TRI_ROLLE)) + cable_bar(),
   soll={'A': {'ellbogenR': (125, 3), 'rumpf': (10, 2)},
         'O': {'ellbogenR': (0, 2)}})


# ---------- #2795 Trizepsdrücken am Seil (wie #2798) ----------
# Wie ex-tri, mit Trizepsseil: Hände an den Seilenden über den Kugeln, Handflächen zueinander, 8 cm auseinander; die
# letzten 10 cm wandern die Hände nach außen (35 cm auseinander).
def trp_pose(e):
    e = round(e, 4)
    k = max(0.0, (e - 0.75) / 0.25)
    out = 0.5 - 0.5 * math.cos(math.pi * k)
    p = tri_arms(e, 0.175, -90.0, hx=round(0.04 + 0.135 * out, 4))
    return rope_at(p, TRI_ROLLE, strand=0.30)


_TRP, _TRP_KEYS = _updown(trp_pose, s(0.9), 0, s(1.5))
_trp_t = turm_y(TRI_ROLLE, 'p:RC', last=3, hinten=False)
mv('ex-triceps-extensions-on-cable', _TRP,
   ('Kabelturm, Rolle oben (210 cm), Trizepsseil; Stand 45 cm vor dem Turm, Füße 30 cm, Knie 10°, Oberkörper 10° vor; '
    'Oberarme fast senkrecht an den Rippen; Hände an den Seilenden über den Kugeln, Handflächen zueinander, 8 cm auseinander; '
    f'Ellbogen 125° gebeugt (Hände {grip(_TRP["A"])[2]:.0f} cm).',
    {'O': f'Nur die Ellbogen strecken; die Hände im Bogen nach unten bis {grip(_TRP["O"])[2]:.0f} cm, die letzten 10 cm '
          'nach außen (35 cm auseinander).',
     'A': 'Zurück bis 125°.'},
    'Oberarme an den Rippen, Rumpf, Beine.', 'Füße am Boden.'),
   seq_of(_TRP_KEYS),
   {'cam': [-3.0, -0.8, 1.30], 'target': [0.0, -0.15, 1.05], 'lens': 32},
   props=G.mit_seil(_trp_t, seil_len(_TRP['A'], TRI_ROLLE, 'RC')) + rope_props(),
   soll={'A': {'ellbogenR': (125, 3), 'rumpf': (10, 2)},
         'O': {'ellbogenR': (0, 3)}})


# ---------- #2796 Trizepsmaschine (wie #2768) ----------
_TOM, _TOM_KEYS = _updown(tm_pose, s(1.0), s(0.3), s(1.7))
mv('ex-triceps-on-machine', _TOM,
   ('Trizepsmaschine: Sitz 45 cm, Rücken an der Lehne (15° zurück), Oberschenkel waagerecht, Füße flach; Oberarme auf dem '
    'Pult, 40° nach vorn unten, Ellbogen an der Drehachse; Neutralgriff an den Griffen, Ellbogen 110° (Hände vor dem '
    f'Gesicht, {grip(_TOM["A"])[2]:.0f} cm).',
    {'O': 'Die Unterarme drehen um die Achse, bis die Arme gestreckt sind; der Stapel hebt sich; kurz halten.',
     'A': 'Langsam zurück bis 110°.'},
    'Oberarme auf dem Polster, Rumpf, Beine.', 'Gesäß im Sitz, Oberarme auf dem Polster, Füße am Boden.'),
   seq_of(_TOM_KEYS),
   {'cam': [-2.6, -0.9, 1.30], 'target': [0.0, -0.25, 0.85], 'lens': 36},
   props=TM_PROPS,
   soll={'A': {'ellbogenR': (110, 2)}, 'O': {'ellbogenR': (0, 2)}})


# ---------- #2797 Trizepsstrecken über Kopf am tiefen Kabel mit Seil (wie #2736) ----------
# Stand hüftbreit mit dem Rücken zum Turm (Rolle tief, 55 cm hinter den Sprunggelenken); das Seil läuft hinter dem
# Rücken hoch (Beschreibung: zwischen den Beinen; dann liefe es vor dem Körper und nicht zu den Händen hinter dem Nacken).
# Oberarme senkrecht neben dem Kopf, Hände hinter dem Nacken (148 cm) → gestreckt (205 cm, Beschreibung 203).
def roe_pose(e):
    e = round(e, 4)
    p = axis_arms(st_body(), RO_LOW * (1 - e), 0.15, u=[0.0, 0.0, 1.0], bend=[0.0, 1.0, 0.0], hx=round(0.05 + 0.10 * e, 4))
    return rope_at(p, RO_ROLLE)


_ROE, _ROE_KEYS = _updown(roe_pose, s(1.0), s(0.3), s(1.7))
mv('ex-triceps-overhead-extension-with-rope', _ROE,
   ('Kabelturm, Rolle tief, Trizepsseil; Stand hüftbreit mit dem Rücken zum Turm, das Seil läuft hinter dem Rücken hoch; '
    f'Oberarme senkrecht neben dem Kopf (Ellbogen {joint(_ROE["A"], "forearmR")[2] * 100:.0f} cm), Hände hinter dem '
    f'Nacken ({grip(_ROE["A"])[2]:.0f} cm).',
    {'O': f'Strecken bis über den Kopf ({grip(_ROE["O"])[2]:.0f} cm), Seilenden auseinander; kurz halten.',
     'A': 'Zurück hinter den Nacken.'},
    'Oberarme, Rumpf, Beine.', 'Füße am Boden.'),
   seq_of(_ROE_KEYS),
   {'cam': [-3.2, -0.5, 1.60], 'target': [0.0, 0.15, 1.20], 'lens': 32},
   props=G.mit_seil(_ro_t, seil_len(_ROE['A'], RO_ROLLE, 'RC')) + rope_props(),
   soll={'A': {'griffR': (None, None, 148)}, 'O': {'ellbogenR': (0, 2), 'griffR': (None, None, 205)}})


# ---------- #2798 Trizepsdrücken mit Seil ----------
# Wie #2795: Hände an den Seilenden über den Kugeln, Handflächen zueinander, 8 cm auseinander; die letzten 10 cm nach außen
# (35 cm auseinander).
_TRR, _TRR_KEYS = _updown(trp_pose, s(0.9), s(0.4), s(1.5))
mv('ex-triceps-pushdown-rope-attachment', _TRR,
   ('Kabelturm, Rolle oben (210 cm), Trizepsseil; Stand 45 cm vor dem Turm, Füße 30 cm, Knie 10°, Oberkörper 10° vor; '
    'Oberarme fast senkrecht an den Rippen; Hände an den Seilenden über den Kugeln, Handflächen zueinander, 8 cm auseinander; '
    f'Ellbogen 125° gebeugt (Hände {grip(_TRR["A"])[2]:.0f} cm).',
    {'O': f'Nur die Ellbogen strecken; die Hände im Bogen nach unten bis {grip(_TRR["O"])[2]:.0f} cm, die letzten 10 cm '
          'nach außen (35 cm auseinander); kurz halten.',
     'A': 'Zurück bis 125°.'},
    'Oberarme an den Rippen, Rumpf, Beine.', 'Füße am Boden.'),
   seq_of(_TRR_KEYS),
   {'cam': [-3.0, -0.8, 1.30], 'target': [0.0, -0.15, 1.05], 'lens': 32},
   props=G.mit_seil(_trp_t, seil_len(_TRR['A'], TRI_ROLLE, 'RC')) + rope_props(),
   soll={'A': {'ellbogenR': (125, 3), 'rumpf': (10, 2)},
         'O': {'ellbogenR': (0, 3)}})


# ---------- #2799 Trizepsdrücken mit V-Griff ----------
# Wie ex-tri (#2793), V-Griff: Hände 15 cm auseinander, Handflächen schräg zueinander; Ellbogen 125° → gestreckt.
def v_grip(pt='BB'):
    """V-Griff (kabelzug.md): zwei Schenkel Ø 28 mm, 20 cm lang, von der Öse oben schräg nach unten außen."""
    out = []
    for sx in (-1, 1):
        out.append(G.rohr({'at': 'p:' + pt, 'off': [sx * 0.01, 0.0, 0.09]},
                          {'at': 'p:' + pt, 'off': [sx * 0.10, 0.0, -0.06]}, 0.014, G.METALL, 0.9))
    out.append(G.rohr({'at': 'p:' + pt, 'off': [0.0, 0.0, 0.08]}, {'at': 'p:' + pt, 'off': [0.0, 0.0, 0.13]}, 0.02,
                      '#8C93A0'))                                                                 # Öse
    return out


def tv_pose(e):
    return tri_arms(e, 0.075, -90.0)


_TV, _TV_KEYS = _updown(tv_pose, s(0.9), s(0.4), s(1.5))
mv('ex-triceps-pushdown-v-bar-attachment', _TV,
   ('Kabelturm, Rolle oben (210 cm), V-Griff; Stand 45 cm vor dem Turm, Füße 30 cm, Knie 10°, Oberkörper 10° vor; '
    'Oberarme fast senkrecht an den Rippen; Hände am V-Griff 15 cm auseinander; Ellbogen 125° gebeugt '
    f'(Griff {grip(_TV["A"])[2]:.0f} cm).',
    {'O': f'Nur die Ellbogen strecken; der Griff im Bogen nach unten bis {grip(_TV["O"])[2]:.0f} cm vor die '
          'Oberschenkel; kurz halten.',
     'A': 'Zurück bis 125°.'},
    'Oberarme an den Rippen, Rumpf, Beine.', 'Füße am Boden.'),
   seq_of(_TV_KEYS),
   {'cam': [-3.0, -0.6, 1.30], 'target': [0.0, -0.15, 1.10], 'lens': 32},
   props=G.mit_seil(_tri_t, seil_len(_TV['A'], TRI_ROLLE)) + v_grip(),
   soll={'A': {'ellbogenR': (125, 3), 'rumpf': (10, 2)},
         'O': {'ellbogenR': (0, 3)}})


# ---------- #2800 Trizeps-Überkopfstrecken ----------
# Gleich #2752: Stand, Fersen 30 cm; eine Kurzhantel (20 kg) senkrecht, beide Handflächen von unten an der oberen Scheibe;
# gestreckt Hände 198 cm, Ellbogen beugen bis 130°, Hantel hinter den Kopf (Hände 158 cm).
_TOV = _TO
mv('ex-trioverhead', _TOV,
   ('Stand, Fersen 30 cm, Bauch fest; eine Kurzhantel (20 kg) senkrecht, beide Handflächen von unten an der oberen '
    f'Scheibe; Arme gestreckt über dem Kopf (Griff {grip(_TOV["A"])[2]:.0f} cm).',
    {'O': 'Ellbogen beugen bis 130°, die Oberarme bleiben senkrecht neben dem Kopf (Ellbogen '
          f'{joint(_TOV["O"], "forearmR")[2] * 100:.0f} cm); die Hantel senkt sich im Bogen hinter den Kopf (158 cm).',
     'A': 'Strecken bis über den Kopf; oben kurz halten.'},
    'Oberarme, Rumpf (kein Hohlkreuz), Beine.', 'Füße am Boden.'),
   seq_of(_TO_KEYS),
   {'cam': [-3.0, -0.3, 1.60], 'target': [0.0, 0.05, 1.18], 'lens': 34},
   props=one_db_props('DB', 0.065),
   soll={'A': {'ellbogenR': (0, 3), 'rumpf': (0, 2)},
         'O': {'ellbogenR': (130, 3), 'griffR': (None, None, 158), 'rumpf': (0, 2)}})


# ---------- #2801 Trizepsstrecken am TRX ----------
# Rücken zum Anker; Körper gestreckt in einer Linie von den Sprunggelenken (Drehpunkt, Füße flach) nach vorn gelehnt,
# 70° zum Boden; Oberarme nach vorn oben (TXR_ALPHA zur Rumpfachse), Arme gestreckt, Hände (Obergriff) vor dem Kopf.
# Senken: Ellbogen beugen, die Hände kommen an die Stirn, der Körper kippt dabei auf 55°. Die Gurte bleiben gespannt:
# Anker so, dass beide Endlagen auf dem Kreis der Gurte liegen und die Griffe frei hängend auf 125 cm stehen.
TXR_ANK = 0.085
TXR_FX = 0.12
TXR_HX = 0.12
TXR_TH = (70.0, 55.0)


def txr_body(theta):
    from ablauf_lib import body
    t = math.radians(theta)
    d = (0.0, -math.cos(t), math.sin(t))
    leg = 0.45 + 0.402
    hip = [leg * d[i] for i in range(3)]
    hip[2] += TXR_ANK
    p = body(tuple(hip), 90.0 - theta)
    for sd, sx in (('L', 1), ('R', -1)):
        H = joint(p, 'thigh' + sd)
        v = [sx * TXR_FX - H[0], -H[1], TXR_ANK - H[2]]
        p['thigh' + sd] = dir_to('thigh' + sd, v)
        p['shin' + sd] = dir_to('shin' + sd, v)
        p['foot' + sd] = dir_to('foot' + sd, [0.0, -1.0, -0.15])
    return p


def txr_arms(theta, alpha, elbow):
    """Oberarme alpha Grad von der Rumpfachse nach vorn oben (0 = am Rumpf nach unten), Unterarme um elbow zur Stirn."""
    p = txr_body(theta)
    ut, f = trunk_dirs(p)
    a = math.radians(alpha)
    u = [-ut[i] * math.cos(a) + f[i] * math.sin(a) for i in range(3)]
    return axis_arms(p, elbow, TXR_HX, u=u, bend=ut, hx=TXR_HX)


def txr_forehead(p):
    ut, f = trunk_dirs(p)
    H = joint(p, 'head')
    return [H[i] + 0.12 * ut[i] + 0.22 * f[i] for i in range(3)]


TXR_A = (-0.40, 2.25)                   # Gurtbeginn unter der Schlaufe (230 cm), über dem Rücken, 40 cm vor den Fersen
TXR_ALPHA = (110.0, 87.75)              # Oberarm zur Rumpfachse: gestreckt waagerecht nach vorn → unten
TXR_END = (57.45, 106.60)               # Newton: Hände an der Stirn und auf dem Kreis der gespannten Gurte
TXR_L = 1.1174                          # Gurt vom Anker bis zur Griffmitte (Griffe frei hängend 113 cm hoch)


def txr_dist(p):
    g = grip(p)
    return math.sqrt((g[0] / 100) ** 2 + (-g[1] / 100 - TXR_A[0]) ** 2 + (g[2] / 100 - TXR_A[1]) ** 2)


def txr_pose(e):
    e = round(e, 4)
    th = TXR_TH[0] + (TXR_END[0] - TXR_TH[0]) * e
    al = TXR_ALPHA[0] + (TXR_ALPHA[1] - TXR_ALPHA[0]) * e
    lo, hi = 0.0, TXR_END[1] + 10.0
    if e <= 0:
        return txr_arms(th, al, 0.0)
    for _ in range(30):                     # Ellbogen so, dass die Gurte gespannt bleiben (Abstand zum Anker = TXR_L)
        m = (lo + hi) / 2
        if txr_dist(txr_arms(th, al, m)) > TXR_L:
            lo = m
        else:
            hi = m
    return txr_arms(th, al, round((lo + hi) / 2, 3))


_TXR, _TXR_KEYS = _updown(txr_pose, s(1.2), s(0.2), s(1.4))
mv('ex-trx-tricep-extension', _TXR,
   ('Schlingentrainer an der Klimmzugstange des Racks (Schlaufe 230 cm, 40 cm vor den Fersen über dem Rücken; Griffe '
    'frei hängend 113 cm); Rücken zum Anker, Körper gestreckt 70° zum Boden nach vorn gelehnt; Arme gestreckt waagerecht nach vorn '
    f'(Hände {grip(_TXR["A"])[2]:.0f} cm vor dem Kopf), Obergriff.',
    {'O': 'Ellbogen beugen, die Hände kommen an die Stirn; der Körper kippt dabei auf 57° (Gurte bleiben gespannt); '
          'kurz halten.',
     'A': 'Strecken, der Körper richtet sich auf 70° auf.'},
    'Körperlinie.', 'Hüfte knickt.'),
   seq_of(_TXR_KEYS),
   {'cam': [-2.6, -2.6, 1.30], 'target': [0.0, -0.60, 1.05], 'lens': 30},
   props=G.rack(0.0, TXR_A[0], ablage=0.30) + [G.rohr([0.0, TXR_A[0], 2.25], [0.0, TXR_A[0], TXR_A[1] + 0.05], 0.012,
                                                      G.SCHWARZ)] +
   G.schlingentrainer((0.0, TXR_A[0], TXR_A[1] + 0.05), stange=0),
   soll={'A': {'ellbogenR': (0, 3)}, 'O': {'ellbogenR': (106, 3)}})


# ---------- Arme und Hände (armdrehung.py, haende.py) ----------
SZ = {'close-grip-ez-bar-press': EZ_GX, 'decline-ez-bar-triceps-extension': EZ_GX, 'ez-bar-skullcrusher': EZ_GX,
      'floor-skull-crusher': EZ_GX, 'lying-close-grip-barbell-triceps-press-to-chin': EZ_GX, 'lying-triceps-press': LT_GX,
      'overhead-triceps-extension': EZ_GX, 'skullcrusher': EZ_GX}
for _k, _gx in SZ.items():
    sz_griff(M['a-' + _k], _gx)
FAUST = {'L': ([0.2109, -0.0413, 0.8162], [0.3301, -0.0486, 0.8276]),
         'R': ([-0.3201, -0.0549, 0.8372], [-0.2067, -0.0338, 0.8042])}    # quer durch die Hand (Ruhelage)
for _k in ('band-skull-crusher', 'speed-band-overhead-triceps'):     # Schlaufe des Bands um die Hand
    for _sd, _h in FAUST.items():
        M['a-' + _k]['props'].append({'t': 'line', 'from': on('hand' + _sd, _h[0]), 'to': on('hand' + _sd, _h[1]),
                                      'band': True, 'r': 0.011})
# Griff (0 Untergriff, 90 Neutralgriff, 180 Obergriff; Paar: gestreckt, gebeugt) und arbeitende Seiten
GRIFF = {k[2:]: 180 for k in M}
GRIFF.update({k: 90 for k in (
    'cable-overhead-tri', 'cable-rope-overhead-triceps-extension', 'cable-tricep-kickback', 'db-kickback',
    'decline-dumbbell-triceps-extension', 'drag-pushdown', 'dumbbell-skull-crushers', 'incline-skull-crush',
    'kettlebell-overhead-triceps-extension', 'low-cable-triceps-extension', 'lying-dumbbell-tricep-extension',
    'lying-triceps-kickback', 'machine-triceps-extension', 'rocking-triceps-pushdown',
    'seated-bent-over-one-arm-dumbbell-triceps-extension', 'seated-bent-over-two-arm-dumbbell-triceps-extension',
    'seated-dip-machine', 'skullcrusher-dumbbells', 'sled-overhead-triceps-extension',
    'standing-bent-over-one-arm-dumbbell-triceps-extension', 'standing-bent-over-two-arm-dumbbell-triceps-extension',
    'standing-towel-triceps-extension', 'triceps-extensions-on-cable', 'triceps-on-machine',
    'triceps-overhead-extension-with-rope', 'triceps-pushdown-rope-attachment', 'one-arm-overhead-cable-tricep-extension')})
GRIFF.update({'cable-one-arm-tricep-extension': 0, 'one-arm-supinated-dumbbell-triceps-extension': 0,
              'reverse-grip-triceps-pushdown': 0, 'neck-extension': 120, 'cable-triceps-press': 135,
              'triceps-pushdown-v-bar-attachment': 135, 'cable-tri-extension-external-rotation': (65, 105),
              'cable-tri-extension-internal-rotation': (114, 134), 'high-cable-cross-tricep-extention': (100, 130)})
EINARMIG = {'cable-one-arm-tricep-extension', 'cable-tri-extension-external-rotation', 'cable-tri-extension-internal-rotation',
            'cable-tricep-kickback', 'cable-triceps-press', 'dumbbell-one-arm-triceps-extension', 'neck-extension',
            'one-arm-overhead-cable-tricep-extension', 'one-arm-pronated-dumbbell-triceps-extension',
            'one-arm-supinated-dumbbell-triceps-extension', 'seated-bent-over-one-arm-dumbbell-triceps-extension',
            'standing-bent-over-one-arm-dumbbell-triceps-extension', 'standing-one-arm-dumbbell-triceps-extension'}
for _q in M['a-chain-handle-extension']['props']:    # gegriffen wird der Griff, nicht die Kette
    if isinstance(_q.get('from'), dict) and str(_q['from'].get('at')).startswith('p:C'):
        _q['frei'] = True
for _k, _g in GRIFF.items():
    # Unterarme und Handflächen auf dem Boden bzw. unter der Scheibe (unter_scheibe) liegen schon richtig
    if _k not in ('body-up', 'dumbbell-triceps-extension', 'seated-triceps-press', 'standing-dumbbell-triceps-extension',
                  'trioverhead'):
        arme_drehen(M['a-' + _k], _g, 'L' if _k == 'standing-low-pulley-one-arm-triceps-extension' else
                    'R' if _k in EINARMIG else 'LR')
for _m in M.values():                                # Trizepsseil: die Enden stehen 6 cm unter der Faust hervor
    for _q in _m['props']:
        if _q.get('from') == 'p:RC' and _q.get('to') in ('handL', 'handR'):
            _q['ueber'] = 0.06


# ---------- Fluss ----------
for _m in M.values():
    _m['fluss'] = True                               # ohne Halt durch die Zwischenposen (render.py)


# ---------- Sohle ----------
# Die Abläufe setzen das Sprunggelenk 8,8 cm über die Sohle, am Modell sind es 4,5 cm: Ohne Ausgleich schwebt die Figur.
def feet_down(m):
    """Sitz: Füße flach auf den Boden (Sprunggelenk 8,8 cm), die Hüfte bleibt, die Knie sinken etwas unter die Hüfte."""
    for k, p in m['poses'].items():
        for sd in 'LR':
            a = joint(p, 'foot' + sd)
            p = ankle_to(p, sd, [a[0], a[1], 0.088], near=p)
        m['poses'][k] = p


def legs_untwisted(m):
    """Ober-, Unterschenkel und Füße ohne Drehung um die eigene Achse (gleiche Richtungen): die Fußsohle liegt flach, statt
    auf der Außenkante zu stehen (point und stand_on wählen bei gebeugtem Knie eine um bis zu 90° gerollte Lösung)."""
    from lib import feet_on_floor, fk
    for k, p in m['poses'].items():
        p = feet_on_floor(p, ROOT0)                  # wie bauen.py, damit dort nichts mehr zu heben ist
        r = fk(p, ROOT0)
        m['poses'][k] = dict(p, **{n: dir_to(n, [r[n][1][i] - r[n][0][i] for i in range(3)])
                                   for n in ('thighL', 'thighR', 'shinL', 'shinR', 'footL', 'footR')})


for _k in ('seated-triceps-press', 'seated-bent-over-one-arm-dumbbell-triceps-extension',
           'seated-bent-over-two-arm-dumbbell-triceps-extension'):
    feet_down(M['a-' + _k])
for _m in M.values():
    legs_untwisted(_m)
    _m['sole'] = 0.043
for _k in ('body-tricep-press', 'body-up'):
    M['a-' + _k]['sole'] = 0.025                     # Fußballen aufgestellt


# ---------- Bildausschnitt ----------
for _m in M.values():
    bildausschnitt(_m)
