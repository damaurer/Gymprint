"""Neubau nach den Bewegungsabläufen (Epic #1861), Muster elbow_extension (Ellbogen strecken, Trizeps, ab #2728).
Helfer anderer Ablauf-Module kommen über _load (nur Funktionen und Konstanten, ohne deren Posen zu rechnen)."""
import math

import geraete as G
from ablauf_lib import ROOT0, dir_to, joint, on, rest_of, s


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


def fb_body():
    """Wie ablauf_chest_fly.lying, aber Rücken und Hinterkopf liegen auf dem Polster (1 cm eingedrückt): Rumpflinie
    FB_RUMPF, angehoben um FB_LIFT, Hals und Kopf um FB_NECK zur Brust geneigt."""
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
