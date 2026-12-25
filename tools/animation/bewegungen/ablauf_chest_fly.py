"""Neubau nach den Bewegungsabläufen (Epic #1861), Muster chest_fly. Je Übung eine Bewegung a-<slug> nach
docs/bewegungsablaeufe/chest_fly/<slug>.md; SOLL hält die Werte der Beschreibung fest, bauen.py misst nach.
"""
import math

import geraete as G
from ablauf_lib import ROOT0, ankle_to, body, carried, dir_to, hand_to, joint, on, s
from lib import _blen, _skeleton, _two_bone

M = {}
SPEC = {}
SOLL = {}


def mv(slug, poses, spec, seq, cam, props=(), ground='clamp', soll=None):
    mid = 'a-' + slug[3:]
    M[mid] = dict(cam, anchor=ROOT0, ground=ground, hold='none', props=list(props), poses=poses, seq=seq, slug=slug)
    SPEC[mid] = {'start': spec[0], 'pose': spec[1], 'ruhig': spec[2], 'boden': spec[3]}
    SOLL[mid] = soll or {}


def _norm(v):
    n = math.sqrt(sum(c * c for c in v))
    return [c / n for c in v]


def reach_len(side, elbow):
    """Abstand Schultergelenk–Griffmitte bei Ellbogenwinkel elbow (Hand in Verlängerung des Unterarms)."""
    l1, l2 = _blen('upperarm' + side), _blen('forearm' + side) + 0.45 * _blen('hand' + side)
    e = math.radians(elbow)
    return math.sqrt(l1 * l1 + l2 * l2 + 2 * l1 * l2 * math.cos(e))


def fly_arm(p, side, d, elbow, pole, hand=None):
    """Arm mit festem Ellbogenwinkel: Griffmitte in Richtung d (Welt) vom Schultergelenk, Ellbogen zeigt Richtung pole;
    Knochenrichtungen exakt (dir_to). hand: Richtung der Hand, sonst in Verlängerung des Unterarms."""
    S = joint(p, 'upperarm' + side)
    l1, l2 = _blen('upperarm' + side), _blen('forearm' + side) + 0.45 * _blen('hand' + side)
    d = _norm(d)
    r = reach_len(side, elbow)
    T = [S[i] + d[i] * r for i in range(3)]
    E, W = _two_bone(S, T, l1, l2, list(pole))
    fd = [W[i] - E[i] for i in range(3)]
    return dict(p, **{'upperarm' + side: dir_to('upperarm' + side, [E[i] - S[i] for i in range(3)]),
                      'forearm' + side: dir_to('forearm' + side, fd),
                      'hand' + side: dir_to('hand' + side, hand or fd)})


def fly_upper(p, side, u, elbow, bend, hand=None):
    """Arm über die Richtung des Oberarms u (Welt): der Unterarm ist um elbow Grad in Richtung bend gebeugt
    (Umarmung: bend = Bewegungsrichtung), die Hand in Verlängerung des Unterarms."""
    u = _norm(u)
    b = [bend[i] - sum(bend[k] * u[k] for k in range(3)) * u[i] for i in range(3)]
    b = _norm(b)
    e = math.radians(elbow)
    f = [math.cos(e) * u[i] + math.sin(e) * b[i] for i in range(3)]
    return dict(p, **{'upperarm' + side: dir_to('upperarm' + side, u), 'forearm' + side: dir_to('forearm' + side, f),
                      'hand' + side: dir_to('hand' + side, hand or f)})


def trunk(lean):
    """Richtungen des Rumpfs bei Neigung lean (vorn +): (oben, vorn aus der Brust) in Weltkoordinaten (y hinten +)."""
    a = math.radians(lean)
    return [0.0, -math.sin(a), math.cos(a)], [0.0, -math.cos(a), -math.sin(a)]


def stand(lean, feet, knee, hip_y=0.0, knee_leg='R'):
    """Stand mit Rumpfneigung lean; feet = {Seite: (x, hinten)} Sprunggelenke auf 8,8 cm; die Hüfthöhe ergibt
    Kniewinkel knee am Bein knee_leg (das andere Bein folgt)."""
    import messung
    lo, hi = 0.70, 0.98
    for _ in range(40):
        z = (lo + hi) / 2
        p = body((0.0, hip_y, z), lean, head=lean)
        for side, (x, y) in feet.items():
            p = ankle_to(p, side, [x, y, 0.088], pole=(0.0, -1.0, 0.0))
            p['foot' + side] = dir_to('foot' + side, [0.0, -math.cos(math.radians(8.5)), -math.sin(math.radians(8.5))])
        k = messung.winkel(p, ROOT0)[0]['knie' + knee_leg]
        if k > knee:
            lo = z
        else:
            hi = z
    return p


def d_griff(side):
    """Einhandgriff (D-Griff): Griffrolle Ø 32 mm, 12 cm, quer in der Faust (Achse der Hand von Zeigefinger zu kleinem
    Finger), geht starr mit der Hand."""
    sk = _skeleton()['hand' + side]
    h = [sk['m'][i][3] for i in range(3)]
    g = [h[i] + 0.45 * (sk['tail'][i] - h[i]) for i in range(3)]
    ax = [sk['m'][i][0] for i in range(3)]
    a = [g[i] - 0.06 * ax[i] for i in range(3)]
    b = [g[i] + 0.06 * ax[i] for i in range(3)]
    return {'t': 'line', 'from': on('hand' + side, a), 'to': on('hand' + side, b), 'r': 0.016, 'color': '#2A2E37'}


def griff_punkt(p, side):
    import messung
    return messung.winkel(p, ROOT0)[1]['griff' + side]


def cable_props(pa, rolle_z, rolle_y, last=4):
    """Doppelkabelzug mit Seilen zu beiden Griffen; Seillängen der Ausgangslage aus Pose pa."""
    import messung
    pt = messung.winkel(pa, ROOT0)[1]
    zs = rolle_z if isinstance(rolle_z, (tuple, list)) else (rolle_z, rolle_z)
    l0 = []
    for side, sx, rz in (('L', 1, zs[0]), ('R', -1, zs[1])):
        g = pt['griff' + side]
        gw = [g[0] / 100, -g[1] / 100, g[2] / 100]
        l0.append(round(math.dist(gw, [sx * 1.475, rolle_y, rz]), 4))
    return G.doppelkabelzug(rolle_z, rolle_y, ('handL', 'handR'), l0, last=last) + [d_griff('L'), d_griff('R')]


# ---------- ex-bent-over-cable-flye (#1972): Rollen 210 cm, Rumpf 45° vor, Hände treffen sich unter den Schultern ----------
BO_LEAN = 45.0
BO_ROLLE_Y = 0.40                   # Füße 40 cm vor der Rollenlinie (Sprunggelenke unter der Hüfte bei hinten 0)


def bent_over(t):
    """t = 0: Arme seitlich senkrecht zum Rumpf (waagerecht nach außen); t = 1: Hände 60 cm unter den Schultern,
    3 cm auseinander. Dazwischen Viertelkreis um die Schulter."""
    p = stand(BO_LEAN, {'L': (0.10, 0.0), 'R': (-0.10, 0.0)}, 15)
    up, fw = trunk(BO_LEAN)
    pole = [-c for c in fw]
    for side, sx in (('L', 1), ('R', -1)):
        S = joint(p, 'upperarm' + side)
        dx = sx * 0.015 - S[0]
        d1 = _norm([dx, 0.0, -math.sqrt(reach_len(side, 20) ** 2 - dx * dx)])
        d0 = [sx * 1.0, 0.0, 0.0]
        a = math.acos(max(-1.0, min(1.0, sum(d0[i] * d1[i] for i in range(3)))))
        w = t * a
        dd = [(math.sin(a - w) * d0[i] + math.sin(w) * d1[i]) / math.sin(a) for i in range(3)]
        p = fly_arm(p, side, dd, 20, pole)
    return p


bo_a, bo_b = bent_over(0), bent_over(1)
mv('ex-bent-over-cable-flye', {'A': bo_a, 'B': bo_b},
   ('Zwischen zwei Kabeltürmen (Rollen 210 cm, Einhandgriffe, je 10 kg): Füße hüftbreit 40 cm vor der Rollenlinie, '
    'Knie 15°; Rumpf 45° aus der Hüfte vorgeneigt, Wirbelsäule neutral, Kopf in Verlängerung; Arme seitlich '
    'ausgebreitet senkrecht zum Rumpf, Ellbogen 20°, Handflächen nach unten.',
    {'A': 'Arme waagerecht zur Seite, Hände je 60 cm neben den Schultern.',
     'B': 'Hände treffen sich 58 cm unter den Schultern, 3 cm Abstand; 0,5 s gehalten.'},
    'Rumpfneigung 45°, Beine, Ellbogen 20°.', 'Füße flach am Boden.'),
   seq=[['A', 'B', s(1.3)], ['B', 'B', s(0.5)], ['B', 'A', s(2.2)]],
   cam={'cam': [-2.3, -2.8, 1.20], 'target': [0.0, -0.15, 1.05], 'lens': 32}, ground='none',
   props=cable_props(bo_a, 2.10, BO_ROLLE_Y, last=2),
   soll={'A': {'knieR': (15, 2), 'knieL': (15, 3), 'rumpf': (45, 2), 'ellbogenR': (20, 2), 'ellbogenL': (20, 2)},
         'B': {'rumpf': (45, 2), 'ellbogenR': (20, 2), 'ellbogenL': (20, 2)},
         'Weg': {'schulterR': ('A', 'B', (0, 0, 0)), 'griffR': ('A', 'B', (75, 0, -58))}})


# ---------- ex-bodyweight-flyes (#1973): Liegestütz auf zwei SZ-Stangen, die nach außen rollen ----------
# Die Stangen liegen in Blickrichtung (sie rollen quer zu ihrer Achse nach außen), Stangenmitte 22,5 cm hoch.
BW_BAR_Z = 0.225
BW_ANK = (0.0, 0.13)                 # Sprunggelenke (hinten, hoch); Fußballen am Boden davor


def plank(theta, hip_x=0.0):
    """Körper als Gerade vom Sprunggelenk bis zum Kopf, theta Grad über der Waagerechten, Zehen aufgestellt."""
    a = math.radians(theta)
    L = 0.849
    hip = (hip_x, BW_ANK[0] - L * math.cos(a), BW_ANK[1] + L * math.sin(a))
    p = body(hip, 90 - theta, head=90 - theta)
    for side, sx in (('L', 1), ('R', -1)):
        p = ankle_to(p, side, [sx * 0.09, BW_ANK[0], BW_ANK[1]], pole=(0.0, 0.0, -1.0))
        h = joint(p, 'thigh' + side)
        v = [sx * 0.09 - h[0], BW_ANK[0] - h[1], BW_ANK[1] - h[2]]
        p['thigh' + side] = dir_to('thigh' + side, v)
        p['shin' + side] = dir_to('shin' + side, v)
        dz = BW_ANK[1] - 0.047
        p['foot' + side] = dir_to('foot' + side, [0.0, -math.sqrt(0.173 ** 2 - dz ** 2), -dz])
    return p


def bw_fly(t, hand_y=None):
    """t = 0: Hände unter den Schultern (33 cm); t = 1: je Stange 25 cm nach außen; Ellbogen 10°."""
    r = reach_len('R', 10)
    lo, hi = 5.0, 60.0
    for _ in range(50):
        th = (lo + hi) / 2
        p = plank(th)
        S = joint(p, 'upperarmR')
        want = BW_BAR_Z + math.sqrt(r * r - (0.165 + 0.25 * t - abs(S[0])) ** 2)
        if S[2] > want:
            hi = th
        else:
            lo = th
    hy = joint(p, 'upperarmR')[1] if hand_y is None else hand_y
    for side, sx in (('L', 1), ('R', -1)):
        S = joint(p, 'upperarm' + side)
        H = [sx * (0.165 + 0.25 * t), hy, BW_BAR_Z]
        p = fly_arm(p, side, [H[i] - S[i] for i in range(3)], 10, (sx * 1.0, 0.6, 0.0))
        p = dict(p, **{'BAR' + side + 'x': H[0], 'BAR' + side + 'y': hy, 'BAR' + side + 'z': BW_BAR_Z})
    return p, th


bw_a, th_a = bw_fly(0)
bw_b, th_b = bw_fly(1, hand_y=bw_a['BARRy'])
BW_SH = [round(joint(p, 'upperarmR')[2] * 100) for p in (bw_a, bw_b)]
mv('ex-bodyweight-flyes', {'A': bw_a, 'B': bw_b},
   ('Liegestütz auf zwei SZ-Stangen mit je zwei 10-kg-Bumper-Scheiben (Ø 45 cm), die Stangen liegen in Blickrichtung '
    'nebeneinander unter den Schultern (Stangenmitte 22,5 cm hoch) und rollen frei; Fußspitzen hüftbreit am Boden, '
    'Arme gestreckt (Ellbogen 10°), Körper von Kopf bis Ferse gerade, Blick zum Boden.',
    {'A': f'Hände unter den Schultern, 33 cm auseinander, Schultergelenke {BW_SH[0]} cm hoch.',
     'B': f'Stangen je 25 cm nach außen gerollt, Hände 83 cm auseinander, Schultergelenke {BW_SH[1]} cm hoch; kurz '
          'gehalten.'},
    'Körperlinie, Füße, Ellbogen 10°.', 'Fußspitzen am Boden, Hände auf den Stangen.'),
   seq=[['A', 'B', s(2.5)], ['B', 'B', s(0.3)], ['B', 'A', s(2.2)]],
   cam={'cam': [-2.2, -2.6, 1.00], 'target': [0.0, -0.80, 0.45], 'lens': 36}, ground='none',
   props=G.sz_stange('BARL') + G.sz_stange('BARR'),
   soll={'A': {'ellbogenR': (10, 2), 'ellbogenL': (10, 2), 'knieR': (0, 3)},
         'B': {'ellbogenR': (10, 2), 'ellbogenL': (10, 2), 'knieR': (0, 3)},
         'Weg': {'griffR': ('A', 'B', (-25, 0, 0)), 'griffL': ('A', 'B', (25, 0, 0))}})


# ---------- Butterfly (#1974, #1991, #1994): Sitz, senkrechte Lehne, Griffe an Armen um senkrechte Achsen über den Schultern ----------
def seated_upright(seat, feet_x=0.12, lean=0.0):
    """Sitz auf der Höhe seat (Hüftgelenke 9 cm darüber, bei hinten 0), Oberschenkel waagerecht nach vorn,
    Unterschenkel senkrecht, Füße flach (Fußmitten 2 × feet_x)."""
    hz = seat + 0.09
    p = body((0.0, 0.0, hz), lean, head=lean)
    for side, sx in (('L', 1), ('R', -1)):
        h = joint(p, 'thigh' + side)
        T = 0.449
        k = [sx * feet_x, h[1] - T, hz]
        p['thigh' + side] = dir_to('thigh' + side, [k[0] - h[0], k[1] - h[1], 0.0])
        p['shin' + side] = dir_to('shin' + side, [0.0, 0.0, -1.0])
        p['foot' + side] = dir_to('foot' + side, [0.0, -math.cos(math.radians(8.5)), -math.sin(math.radians(8.5))])
    return p


def bf_upper(side, phi):
    """Waagerechter Oberarm: phi = 0 seitlich in der Schulterebene, + nach vorn, − nach hinten (Grad); dazu die
    Bewegungsrichtung nach vorn innen."""
    sx = 1 if side == 'L' else -1
    a = math.radians(phi)
    return [sx * math.cos(a), -math.sin(a), 0.0], [-sx * math.sin(a), -math.cos(a), 0.0]


def butterfly(seat, phi, elbow, feet_x=0.12):
    p = seated_upright(seat, feet_x)
    for side in 'LR':
        u, bend = bf_upper(side, phi)
        p = fly_upper(p, side, u, elbow, bend)
        g = griff_punkt(p, side)
        p = dict(p, **{'G' + side + 'x': g[0] / 100, 'G' + side + 'y': -g[1] / 100, 'G' + side + 'z': g[2] / 100})
    return p


def butterfly_machine(p0, seat, top=1.80, last=6):
    """Butterfly (#1914): Sitz 40 × 38 cm, senkrechte Lehne 60 × 35 cm, oben Querträger mit zwei senkrechten Achsen
    über den Schultergelenken; je Arm ein waagerechter Hebel auf Höhe top bis über den Griff und eine Stange hinab zum
    senkrechten Griff (20 cm, Ø 32 mm) an den Pose-Punkten GL/GR. Gewichtsstapel 20 × 5 kg hinten links, die oberen
    last Platten heben sich mit den Griffen (unsichtbare Zuglinie)."""
    out = []
    hy = 0.0
    back_y = hy + 0.15                                      # Vorderseite der Lehne
    out.append(G.quader(-0.20, 0.20, hy - 0.30, hy + 0.08, seat - 0.06, seat, G.POLSTER))            # Sitz
    out.append(G.quader(-0.175, 0.175, back_y, back_y + 0.06, seat + 0.05, seat + 0.65, G.POLSTER))  # Lehne
    out.append(G.quader(-0.05, 0.05, back_y + 0.06, back_y + 0.14, 0.0, top + 0.10, G.SCHWARZ))      # Säule
    out.append(G.quader(-0.05, 0.05, hy - 0.15, back_y + 0.14, seat - 0.12, seat - 0.06, G.SCHWARZ))
    out.append(G.quader(-0.04, 0.04, hy - 0.15, hy - 0.07, 0.0, seat - 0.06, G.SCHWARZ))
    out.append(G.quader(-0.60, 0.60, back_y + 0.06, back_y + 0.14, 0.0, 0.05, G.SCHWARZ))           # Fuß
    out.append(G.quader(-0.05, 0.05, -0.60, back_y + 0.60, 0.0, 0.05, G.SCHWARZ))
    l0 = []
    for side, sx in (('L', 1), ('R', -1)):
        S = joint(p0, 'upperarm' + side)
        gx, gy, gz = p0['G' + side + 'x'], p0['G' + side + 'y'], p0['G' + side + 'z']
        ax = [S[0], S[1], top]
        out.append(G.rohr([S[0], S[1], top - 0.05], [S[0], S[1], top + 0.10], 0.035, G.SCHWARZ))   # Achse
        out.append(G.quader(min(0.0, S[0]), max(0.0, S[0]), S[1] - 0.04, back_y + 0.14, top + 0.04, top + 0.12,
                            G.SCHWARZ))                                                             # Querträger

        def rel(x, y, z, side=side):
            return {'at': 'p:G' + side, 'off': [x, y, z]}
        out.append(G.rohr(ax, rel(0.0, 0.0, top - gz), 0.025, '#2A2E37'))                         # Hebel
        out.append(G.rohr(rel(0.0, 0.0, top - gz), rel(0.0, 0.0, 0.10), 0.02, '#2A2E37'))           # Stange
        out.append(G.rohr(rel(0.0, 0.0, -0.10), rel(0.0, 0.0, 0.10), 0.016, G.POLSTER))           # Griff
        anchor = [sx * 0.05, back_y + 0.80, gz]
        l0.append(round(math.dist(anchor, [gx, gy, gz]), 4))
        out.append({'t': 'line', 'from': anchor, 'to': 'p:G' + side, 'r': 0.0005, 'color': '#000000',
                    'id': 'zug' + side})
    sx_, sy_ = 0.55, back_y + 0.30                           # Stapel hinten links
    out.append(G.quader(sx_ - 0.20, sx_ + 0.20, sy_ - 0.14, sy_ + 0.14, 0.0, 0.04, G.SCHWARZ))
    for y in (sy_ - 0.12, sy_ + 0.12):
        out.append(G.rohr([sx_, y, 0.04], [sx_, y, 1.60], 0.0125, G.METALL, 0.8))
    out.append(G.quader(sx_ - 0.20, sx_ + 0.20, sy_ + 0.14, sy_ + 0.16, 0.04, 1.60, '#1D2027'))
    out.append(G.quader(sx_ - 0.20, sx_ + 0.20, sy_ - 0.14, sy_ + 0.16, 1.60, 1.65, G.SCHWARZ))
    for i in range(20):
        z0 = 0.06 + i * 0.026
        pl = G.quader(sx_ - 0.15, sx_ + 0.15, sy_ - 0.10, sy_ + 0.10, z0, z0 + 0.025, '#24272F')
        if i >= 20 - last:
            pl = dict(pl, follow={'line': 'zugL', 'ratio': 0.5, 'l0': l0[0]})
        out.append(pl)
    return out


# ---------- ex-butterfly-narrow-grip (#1974) ----------
BN_SEAT = 0.45
bn_a = butterfly(BN_SEAT, 0.0, 25)
bn_b = butterfly(BN_SEAT, 90.0, 25)
BN_GAP = round(math.dist(griff_punkt(bn_b, 'L'), griff_punkt(bn_b, 'R')))
mv('ex-butterfly-narrow-grip', {'A': bn_a, 'B': bn_b},
   ('Im Butterfly: Rücken an der senkrechten Lehne, Gesäß hinten im Sitz (45 cm), Füße flach; Oberarme waagerecht, '
    '90° abgespreizt in der Schulterebene, Ellbogen 25°; Hände an den senkrechten Griffen; Last 30 kg.',
    {'A': 'Oberarme in der Schulterebene, Griffe 57 cm seitlich der Schultern.',
     'B': f'Oberarme 90° nach vorn geschwenkt, Griffe {BN_GAP} cm auseinander vor der Brust; 0,5 s gehalten.'},
    'Rücken an der Lehne, Schultern, Ellbogen 25°.', 'Gesäß im Sitz, Rücken an der Lehne, Füße am Boden.'),
   seq=[['A', 'B', s(1.3)], ['B', 'B', s(0.5)], ['B', 'A', s(2.2)]],
   cam={'cam': [-0.9, -2.4, 2.20], 'target': [0.0, -0.20, 0.95], 'lens': 32}, ground='none',
   props=butterfly_machine(bn_a, BN_SEAT),
   soll={'A': {'ellbogenR': (25, 2), 'ellbogenL': (25, 2), 'rumpf': (0, 2), 'knieR': (90, 3)},
         'B': {'ellbogenR': (25, 2), 'ellbogenL': (25, 2), 'rumpf': (0, 2)},
         'Weg': {'schulterR': ('A', 'B', (0, 0, 0))}})


# ---------- Stehend am Doppelkabelzug: Arme über Oberarmwinkel (phi waagerecht, eps Höhe) ----------
def arm_ue(side, phi, eps=0.0):
    """Oberarm: phi = 0 seitlich in der Schulterebene, + nach vorn; eps Grad über der Waagerechten; dazu die
    Bewegungsrichtung (nach vorn innen, waagerecht)."""
    sx = 1 if side == 'L' else -1
    a, e = math.radians(phi), math.radians(eps)
    return ([sx * math.cos(a) * math.cos(e), -math.sin(a) * math.cos(e), math.sin(e)],
            [-sx * math.sin(a), -math.cos(a), 0.0])


def set_arms(p, arms, elbow):
    """arms = {Seite: (phi, eps)}."""
    for side, (phi, eps) in arms.items():
        u, b = arm_ue(side, phi, eps)
        p = fly_upper(p, side, u, elbow, b)
    return p


def solve_phi(p, side, eps, elbow, x_target):
    """Oberarmwinkel phi, bei dem die Griffmitte bei x = x_target (Welt, m) steht."""
    lo, hi = 0.0, 170.0
    sx = 1 if side == 'L' else -1
    for _ in range(50):
        m = (lo + hi) / 2
        g = griff_punkt(set_arms(p, {side: (m, eps)}, elbow), side)[0] / 100
        if sx * g > sx * x_target:
            lo = m
        else:
            hi = m
    return (lo + hi) / 2


def solve_eps(p, side, phi, elbow, z_target):
    lo, hi = -80.0, 80.0
    for _ in range(50):
        m = (lo + hi) / 2
        g = griff_punkt(set_arms(p, {side: (phi, m)}, elbow), side)[2] / 100
        if g < z_target:
            lo = m
        else:
            hi = m
    return (lo + hi) / 2


SPLIT_L = {'L': (0.10, -0.175), 'R': (-0.10, 0.175)}     # linker Fuß 35 cm vor dem rechten


# ---------- ex-cable-cross-over (#1975): Rollen 145 cm, Schrittstellung, waagerechte Bögen bis über Kreuz ----------
cx_base = stand(10, SPLIT_L, 10, knee_leg='L')
CX_SH_Z = joint(cx_base, 'upperarmR')[2]
cx_a = set_arms(cx_base, {'L': (-10, 0), 'R': (-10, 0)}, 15)
CX_PHI_R = solve_phi(cx_base, 'R', 0, 15, 0.06)
CX_PHI_L = solve_phi(cx_base, 'L', 0, 15, -0.06)
_zr = griff_punkt(set_arms(cx_base, {'R': (CX_PHI_R, 0)}, 15), 'R')[2] / 100
CX_EPS_R = solve_eps(cx_base, 'R', CX_PHI_R, 15, _zr + 0.02)
CX_EPS_L = solve_eps(cx_base, 'L', CX_PHI_L, 15, _zr - 0.02)
CX_PHI_R = solve_phi(cx_base, 'R', CX_EPS_R, 15, 0.06)
CX_PHI_L = solve_phi(cx_base, 'L', CX_EPS_L, 15, -0.06)
cx_b = set_arms(cx_base, {'L': (CX_PHI_L, CX_EPS_L), 'R': (CX_PHI_R, CX_EPS_R)}, 15)
CX_ARC = round(CX_PHI_R + 10)
mv('ex-cable-cross-over', {'A': cx_a, 'B': cx_b},
   ('Zwischen zwei Kabeltürmen (Rollen 145 cm, Einhandgriffe, je 10 kg): Schrittstellung, linker Fuß 35 cm vor dem '
    'rechten, Körpermitte 60 cm vor der Rollenlinie; Rumpf 10° vorgeneigt; Oberarme 90° abgespreizt, 10° hinter der '
    'Schulterebene, Ellbogen 15°.',
    {'A': 'Arme seitlich, 10° hinter der Schulterebene.',
     'B': f'Waagerechte Bögen {CX_ARC}° nach vorn über die Mitte: rechter Griff 6 cm links, linker 6 cm rechts der '
          'Mitte, rechte Hand 4 cm höher, 48 cm vor dem Brustbein; 0,5 s gehalten.'},
    'Rumpf 10°, Beine, Ellbogen 15°.', 'Füße flach am Boden.'),
   seq=[['A', 'B', s(1.3)], ['B', 'B', s(0.5)], ['B', 'A', s(2.2)]],
   cam={'cam': [-0.8, -3.0, 2.20], 'target': [0.0, -0.20, 1.10], 'lens': 30}, ground='none',
   props=cable_props(cx_a, 1.45, 0.60, last=2),
   soll={'A': {'ellbogenR': (15, 2), 'ellbogenL': (15, 2), 'rumpf': (10, 2)},
         'B': {'ellbogenR': (15, 2), 'ellbogenL': (15, 2), 'rumpf': (10, 2)},
         'Weg': {'schulterR': ('A', 'B', (0, 0, 0))}})


def solve_both(p, side, elbow, x_t, z_t, eps0=0.0):
    """Oberarm (phi, eps) so, dass die Griffmitte bei x = x_t und z = z_t steht."""
    eps = eps0
    for _ in range(8):
        phi = solve_phi(p, side, eps, elbow, x_t)
        eps = solve_eps(p, side, phi, elbow, z_t)
    return solve_phi(p, side, eps, elbow, x_t), eps


# ---------- ex-cable-crossover-high-to-low (#1976): Rollen 175 cm, von Schulterhöhe nach innen unten vor die Hüfte ----------
hl_base = stand(5, SPLIT_L, 10, knee_leg='L')
hl_a = set_arms(hl_base, {'L': (0, 0), 'R': (0, 0)}, 20)
HL = {side: solve_both(hl_base, side, 20, sx * 0.025, 0.90, -50) for side, sx in (('L', 1), ('R', -1))}
hl_b = set_arms(hl_base, HL, 20)
mv('ex-cable-crossover-high-to-low', {'A': hl_a, 'B': hl_b},
   ('Zwischen zwei Kabeltürmen (Rollen 175 cm, Einhandgriffe, je 10 kg): Schrittstellung, linker Fuß 35 cm vor dem '
    'rechten, Körpermitte 50 cm vor der Rollenlinie; Rumpf 5° vorgeneigt; Oberarme seitlich auf Schulterhöhe in der '
    'Schulterebene, Ellbogen 20°.',
    {'A': 'Arme seitlich auf Schulterhöhe.',
     'B': 'Hände auf schrägen Bögen nach vorn, innen und unten vor die Hüfte: 5 cm auseinander, 30 cm vor dem Becken, '
          '90 cm hoch; 0,5 s gehalten.'},
    'Rumpf, Beine, Ellbogen 20°.', 'Füße flach am Boden.'),
   seq=[['A', 'B', s(1.3)], ['B', 'B', s(0.5)], ['B', 'A', s(2.2)]],
   cam={'cam': [-1.6, -2.8, 1.40], 'target': [0.0, -0.20, 1.10], 'lens': 30}, ground='none',
   props=cable_props(hl_a, 1.75, 0.50, last=2),
   soll={'A': {'ellbogenR': (20, 2), 'ellbogenL': (20, 2), 'rumpf': (5, 2)},
         'B': {'ellbogenR': (20, 2), 'ellbogenL': (20, 2), 'rumpf': (5, 2), 'griffR': (None, None, 90)},
         'Weg': {'schulterR': ('A', 'B', (0, 0, 0))}})


# ---------- ex-cable-crossover (#1977): Rollen 210 cm, Rumpf 15° vor, von oben seitlich vor den Bauchnabel ----------
SPLIT_L40 = {'L': (0.10, -0.20), 'R': (-0.10, 0.20)}
cc_base = stand(15, SPLIT_L40, 10, knee_leg='L')
CC_SH = joint(cc_base, 'upperarmR')
CC_EPS = {side: solve_eps(cc_base, side, -10, 20, CC_SH[2] + 0.30) for side in 'LR'}
cc_a = set_arms(cc_base, {side: (-10, CC_EPS[side]) for side in 'LR'}, 20)
CC = {side: solve_both(cc_base, side, 20, sx * 0.025, 1.00, -40) for side, sx in (('L', 1), ('R', -1))}
cc_b = set_arms(cc_base, CC, 20)
mv('ex-cable-crossover', {'A': cc_a, 'B': cc_b},
   ('Zwischen zwei Kabeltürmen (Rollen 210 cm, Einhandgriffe, je 10 kg): Schrittstellung, linker Fuß 40 cm vor dem '
    'rechten, Körpermitte 50 cm vor der Rollenlinie; Rumpf 15° aus der Hüfte vorgeneigt, Kopf in Verlängerung; Arme '
    'seitlich 30° über der Waagerechten, leicht hinter der Schulterebene, Ellbogen 20°.',
    {'A': 'Hände je 52 cm seitlich und 30 cm über Schulterhöhe.',
     'B': 'Hände treffen sich vor dem Bauchnabel, 40 cm vor dem Körper, 5 cm Abstand, 100 cm hoch; 0,5 s gehalten.'},
    'Rumpf 15°, Beine, Ellbogen 20°.', 'Füße flach am Boden.'),
   seq=[['A', 'B', s(1.3)], ['B', 'B', s(0.5)], ['B', 'A', s(2.2)]],
   cam={'cam': [-1.6, -2.8, 1.50], 'target': [0.0, -0.20, 1.15], 'lens': 30}, ground='none',
   props=cable_props(cc_a, 2.10, 0.50, last=2),
   soll={'A': {'ellbogenR': (20, 2), 'ellbogenL': (20, 2), 'rumpf': (15, 2)},
         'B': {'ellbogenR': (20, 2), 'ellbogenL': (20, 2), 'rumpf': (15, 2), 'griffR': (None, None, 100)},
         'Weg': {'schulterR': ('A', 'B', (0, 0, 0))}})


def cable_fly(slug, base, a, b, elbow, rolle_z, rolle_y, lean, text, dur, cam, soll_b=None, last=2, ruhig=None):
    """Bewegung am Doppelkabelzug: a, b = {Seite: (phi, eps)} der Oberarme; dur = (hin, halten, zurück) in s."""
    pa, pb = set_arms(base, a, elbow), set_arms(base, b, elbow)
    sb = {'ellbogenR': (elbow, 2), 'ellbogenL': (elbow, 2), 'rumpf': (lean, 2)}
    sb.update(soll_b or {})
    mv(slug, {'A': pa, 'B': pb}, (text[0], {'A': text[1], 'B': text[2]}, ruhig or f'Rumpf, Beine, Ellbogen {elbow}°.',
                                  'Füße flach am Boden.'),
       seq=[['A', 'B', s(dur[0])], ['B', 'B', s(dur[1])], ['B', 'A', s(dur[2])]],
       cam=cam, ground='none', props=cable_props(pa, rolle_z, rolle_y, last=last),
       soll={'A': {'ellbogenR': (elbow, 2), 'ellbogenL': (elbow, 2), 'rumpf': (lean, 2)}, 'B': sb,
             'Weg': {'schulterR': ('A', 'B', (0, 0, 0))}})
    return pa, pb


def meet(base, elbow, z, gap, eps0=0.0):
    return {side: solve_both(base, side, elbow, sx * gap / 2, z, eps0) for side, sx in (('L', 1), ('R', -1))}


def gp(p, side='R'):
    return [round(v, 1) for v in griff_punkt(p, side)]


# ---------- ex-cable-fly-lower-chest (#1978): Rollen 210 cm, aus der Y-Form vor die untere Brust ----------
SPLIT_L35 = SPLIT_L
lc_base = stand(0, SPLIT_L35, 10, knee_leg='L')
LC_SH = joint(lc_base, 'upperarmR')
LC_B = meet(lc_base, 15, 1.15, 0.03, -20)
lc_a0 = set_arms(lc_base, {'L': (0, 45), 'R': (0, 45)}, 15)
LC_A = [round(griff_punkt(lc_a0, 'R')[2] - LC_SH[2] * 100), round(-griff_punkt(lc_a0, 'R')[0] - abs(LC_SH[0]) * 100),
        round(griff_punkt(lc_a0, 'R')[2])]
lc_a, lc_b = cable_fly(
    'ex-cable-fly-lower-chest', lc_base, {'L': (0, 45), 'R': (0, 45)}, LC_B, 15, 2.10, 0.50, 0,
    ('Zwischen zwei Kabeltürmen (Rollen 210 cm, Einhandgriffe, je 10 kg): Schrittstellung 50 cm vor der Rollenlinie, '
     'Rumpf aufrecht; Arme in Y-Form 45° über der Waagerechten in der Schulterebene, Ellbogen 15°.',
     f'Y-Form: Hände {LC_A[0]} cm über Schulterhöhe ({LC_A[2]} cm hoch), je {LC_A[1]} cm seitlich der Schultern.',
     'Hände treffen sich vor der unteren Brust: 115 cm hoch, 3 cm Abstand; 1,5 s angespannt.'),
    (1.5, 1.5, 2.0), {'cam': [-1.6, -2.8, 1.50], 'target': [0.0, -0.20, 1.15], 'lens': 30},
    soll_b={'griffR': (None, None, 115)})


# ---------- ex-cable-fly-middle-chest (#1979): Rollen 145 cm, aus der T-Form, Hände treffen sich auf Schulterhöhe ----------
SPLIT_L30 = {'L': (0.10, -0.15), 'R': (-0.10, 0.15)}
mc_base = stand(0, SPLIT_L30, 10, knee_leg='L')
MC_SH = joint(mc_base, 'upperarmR')
MC_PHI = {side: solve_phi(mc_base, side, 0, 15, sx * 0.015) for side, sx in (('L', 1), ('R', -1))}
mc_a, mc_b = cable_fly(
    'ex-cable-fly-middle-chest', mc_base, {'L': (0, 0), 'R': (0, 0)}, {s_: (MC_PHI[s_], 0) for s_ in 'LR'}, 15,
    1.45, 0.50, 0,
    ('Zwischen zwei Kabeltürmen (Rollen 145 cm, Einhandgriffe, je 10 kg): Schrittstellung, linker Fuß 30 cm vor dem '
     'rechten, 50 cm vor der Rollenlinie; Rumpf aufrecht; Arme in T-Form waagerecht in der Schulterebene, Ellbogen 15°, '
     'Handflächen nach vorn.',
     'T-Form, Hände 150 cm auseinander.',
     f'Waagerechte Bögen {MC_PHI["R"]:.0f}° nach vorn, Hände 3 cm auseinander auf Schulterhöhe vor der Brust; kurz '
     'angespannt.'),
    (1.3, 0.5, 2.2), {'cam': [-1.5, 2.2, 2.30], 'target': [0.0, -0.10, 1.10], 'lens': 30})


# ---------- ex-cable-fly-upper-chest (#1980): Rollen 10 cm, von unten hinten nach vorn oben vor den Hals ----------
uc_base = stand(0, {'L': (0.10, -0.20), 'R': (-0.10, 0.20)}, 10, knee_leg='L')


def uc_low(side):
    """Oberarm hängt 30° abgespreizt und 10° hinter dem Körper."""
    sx = 1 if side == 'L' else -1
    u = [sx * math.sin(math.radians(30)), math.sin(math.radians(10)), -math.cos(math.radians(30))]
    return math.degrees(math.atan2(-u[1], abs(u[0]))), math.degrees(math.asin(u[2] / math.sqrt(sum(c * c for c in u))))


UC_A = {side: uc_low(side) for side in 'LR'}
UC_B = meet(uc_base, 15, 1.45, 0.03, 20)
uc_a, uc_b = cable_fly(
    'ex-cable-fly-upper-chest', uc_base, UC_A, UC_B, 15, 0.10, 0.40, 0,
    ('Zwischen zwei Kabeltürmen (Rollen unten 10 cm, Einhandgriffe, je 7,5 kg): Schrittstellung 40 cm vor der '
     'Rollenlinie, Knie 10°, Rumpf aufrecht; Arme hängen 30° abgespreizt und 10° hinter dem Körper, Ellbogen 15°.',
     f'Hände seitlich hinter dem Körper, {griff_punkt(set_arms(uc_base, UC_A, 15), "R")[2]:.0f} cm hoch.',
     'Hände 3 cm auseinander vor dem Hals zwischen Kinn und Schlüsselbein, 145 cm hoch; 1,5 s gehalten.'),
    (1.5, 1.5, 2.0), {'cam': [-1.6, -2.8, 1.30], 'target': [0.0, -0.20, 1.00], 'lens': 30},
    soll_b={'griffR': (None, None, 145)})


# ---------- Rückenlage auf der Hantelbank: Fliegende mit Kurzhanteln ----------
PAD_OFF = 0.11                      # Hüft- und Schultergelenke über der Polsteroberfläche (README: Flachbank 44 → 56–60 cm)


def lean_for(rumpf):
    """Neigung für body(), bei der messung den Rumpfwinkel rumpf misst (Linie Hüfte–Schultern)."""
    import messung
    lo, hi = -170.0, 170.0
    for _ in range(50):
        m = (lo + hi) / 2
        if messung.winkel(body((0.0, 0.0, 0.5), m, head=m), ROOT0)[0]['rumpf'] < rumpf:
            lo = m
        else:
            hi = m
    return (lo + hi) / 2


def lying(incline, pivot, feet='floor', feet_y=0.45, feet_x=0.20):
    """Rückenlage auf einem Polster, das von pivot = (hinten, hoch) (Oberfläche an der Hüfte) unter incline Grad
    zum Kopf hin ansteigt (negativ: Kopf tiefer); Kopf zeigt nach hinten (+y). feet 'floor': Füße flach am Boden
    feet_y vor der Hüfte; 'hook': Oberschenkel waagerecht nach vorn, Knie 90°, Unterschenkel senkrecht."""
    a = math.radians(incline)
    # Hüfte PAD_OFF vor der Lehne und mindestens 9 cm über dem Sitz (in der Ecke einer steilen Lehne rutscht sie hoch)
    t2 = max(0.0, (0.09 - PAD_OFF * math.cos(a)) / math.sin(a)) if incline > 0 else 0.0
    hip = (0.0, pivot[0] - PAD_OFF * math.sin(a) + t2 * math.cos(a), pivot[1] + PAD_OFF * math.cos(a) + t2 * math.sin(a))
    lean = lean_for(-90 + incline)
    p = body(hip, lean, head=lean)
    for side, sx in (('L', 1), ('R', -1)):
        if feet == 'floor':
            p = ankle_to(p, side, [sx * feet_x, hip[1] - feet_y, 0.088], pole=(sx * 0.2, -1.0, 0.6))
            p['foot' + side] = dir_to('foot' + side, [0.0, -math.cos(math.radians(8.5)), -math.sin(math.radians(8.5))])
        else:
            h = joint(p, 'thigh' + side)
            p['thigh' + side] = dir_to('thigh' + side, [sx * 0.03, -1.0, 0.0])
            p['shin' + side] = dir_to('shin' + side, [0.0, 0.0, -1.0])
            p['foot' + side] = dir_to('foot' + side, [0.0, -1.0, -0.35])
    return p


def lying_arms(p, alpha, elbow, side=None, up=(0.0, 0.0, 1.0)):
    """Oberarm aus der Richtung up (Standard senkrecht; sonst z. B. senkrecht zur Lehne) um alpha Grad nach außen
    (Ebene quer zum Körper); Unterarm in Schließrichtung gebeugt."""
    for sd, sx in (('L', 1), ('R', -1)):
        if side and sd != side:
            continue
        a = math.radians(alpha)
        lat = [sx * 1.0, 0.0, 0.0]
        u = [math.cos(a) * up[i] + math.sin(a) * lat[i] for i in range(3)]
        b = [math.sin(a) * up[i] - math.cos(a) * lat[i] for i in range(3)]
        p = fly_upper(p, sd, u, elbow, b)
    return p


def solve_alpha(p, elbow, gap=None, z=None, up=(0.0, 0.0, 1.0)):
    """alpha so, dass die Griffe gap auseinander stehen bzw. die Griffmitte auf Höhe z (m) liegt."""
    lo, hi = -40.0, 130.0
    for _ in range(50):
        m = (lo + hi) / 2
        q = lying_arms(p, m, elbow, up=up)
        g = griff_punkt(q, 'R')
        val = (-2 * g[0] / 100 < gap) if gap is not None else (g[2] / 100 > z)
        if val:
            lo = m
        else:
            hi = m
    return (lo + hi) / 2


# ---------- ex-decline-dumbbell-flyes (#1981): Negativbank −15°, Beine eingehakt, Kurzhanteln 2 × 12,5 kg ----------
DD_PIVOT = (0.05, 0.44)
dd_base = lying(-15, DD_PIVOT, feet='hook')
DD_A0 = solve_alpha(dd_base, 15, gap=0.10)
dd_a = lying_arms(dd_base, DD_A0, 15)
DD_A1 = solve_alpha(dd_base, 15, z=joint(dd_base, 'upperarmR')[2])
dd_b = lying_arms(dd_base, DD_A1, 15)
_ank = joint(dd_base, 'footR')
DD_ROLLE = (_ank[1] - 0.075, _ank[2] + 0.07)
mv('ex-decline-dumbbell-flyes', {'A': dd_a, 'B': dd_b},
   ('Auf der Hantelbank in Negativstellung (−15°, Kopf tiefer): Rücken und Kopf auf dem Polster, Becken im Sitzwinkel, '
    'Unterschenkel hinter den Fußrollen eingehakt (Knie 90°); Kurzhanteln 2 × 12,5 kg im Neutralgriff, Schulterblätter '
    'zusammen.',
    {'A': 'Arme senkrecht zum Boden, Ellbogen 15°, Hanteln 10 cm auseinander.',
     'B': 'Arme waagerecht nach außen, Hanteln auf Höhe der Schultern, 154 cm auseinander; kurz gedehnt.'},
    'Rumpf auf dem Polster, Beine, Ellbogen 15°.', 'Rücken, Kopf und Becken auf der Bank, Beine eingehakt.'),
   seq=[['A', 'B', s(2.0)], ['B', 'B', s(0.3)], ['B', 'A', s(2.2)]],
   cam={'cam': [-2.4, 1.9, 1.50], 'target': [0.0, 0.10, 0.55], 'lens': 32}, ground='none',
   props=G.hantelbank(-15, 0.0, (DD_PIVOT[0], DD_PIVOT[1]), rollen=DD_ROLLE) + [{'t': 'dumbbells', 'axis': 'y'}],
   soll={'A': {'ellbogenR': (15, 2), 'ellbogenL': (15, 2), 'rumpf': (-105, 2), 'knieR': (90, 3)},
         'B': {'ellbogenR': (15, 2), 'ellbogenL': (15, 2), 'rumpf': (-105, 2)}})


# ---------- ex-flat-bench-cable-flyes (#1982): Flachbank quer zwischen den Türmen, Rollen 10 cm ----------
FB_TOP = 0.44
fb_base = lying(0, (0.0, FB_TOP), feet_y=0.45)
FB_SH = joint(fb_base, 'upperarmR')
FB_A0 = solve_alpha(fb_base, 15, z=0.60)
FB_A1 = solve_alpha(fb_base, 15, gap=0.03)
fb_a, fb_b = lying_arms(fb_base, FB_A0, 15), lying_arms(fb_base, FB_A1, 15)
FB_ROLLE_Y = FB_SH[1] - 0.04                         # Brustbein auf der Rollenlinie
mv('ex-flat-bench-cable-flyes', {'A': fb_a, 'B': fb_b},
   ('Flachbank quer zwischen zwei Kabeltürmen (Rollen 10 cm, Einhandgriffe, je 7,5 kg), Brustbein auf der Rollenlinie; '
    'Kopf, Schulterblätter und Gesäß auf der Bank, Füße flach am Boden.',
    {'A': f'Arme seitlich ausgestreckt auf Schulterhöhe, Hände 60 cm über dem Boden, Ellbogen 15°.',
     'B': f'Arme senkrecht, Hände 3 cm auseinander über der Brust, '
          f'{griff_punkt(fb_b, "R")[2]:.0f} cm hoch; 1 s gehalten.'},
    'Rumpf auf der Bank, Beine, Ellbogen 15°.', 'Kopf, Schulterblätter, Gesäß auf der Bank, Füße am Boden.'),
   seq=[['A', 'B', s(1.5)], ['B', 'B', s(1.0)], ['B', 'A', s(2.0)]],
   cam={'cam': [-0.8, 2.6, 1.80], 'target': [0.0, 0.20, 0.70], 'lens': 30}, ground='none',
   props=G.flachbank(0.0, 0.30) + cable_props(fb_a, 0.10, FB_ROLLE_Y, last=2),
   soll={'A': {'ellbogenR': (15, 2), 'ellbogenL': (15, 2), 'rumpf': (-90, 2), 'griffR': (None, None, 60)},
         'B': {'ellbogenR': (15, 2), 'ellbogenL': (15, 2), 'rumpf': (-90, 2)}})


# ---------- ex-fly-with-cable (#1983): Rollen 145 cm, 60 cm vor der Rollenlinie, waagerechte Bögen bis 5 cm ----------
wc_base = stand(10, SPLIT_L30, 10, knee_leg='L')
WC_PHI = {side: solve_phi(wc_base, side, 0, 20, sx * 0.025) for side, sx in (('L', 1), ('R', -1))}
wc_a, wc_b = cable_fly(
    'ex-fly-with-cable', wc_base, {'L': (-10, 0), 'R': (-10, 0)}, {s_: (WC_PHI[s_], 0) for s_ in 'LR'}, 20,
    1.45, 0.60, 10,
    ('Zwischen zwei Kabeltürmen (Rollen 145 cm, Einhandgriffe, je 10 kg): Schrittstellung in der Mitte, 60 cm vor der '
     'Rollenlinie, linker Fuß 30 cm vor dem rechten, Knie 10°; Rumpf 10° vorgeneigt; Arme 90° abgespreizt, waagerecht, '
     '10° hinter der Schulterebene, Ellbogen 20°, Handflächen nach vorn.',
     'Arme seitlich, 10° hinter der Schulterebene, Seile gespannt.',
     f'Waagerechte Bögen {WC_PHI["R"] + 10:.0f}° nach vorn, Hände 5 cm auseinander auf Schulterhöhe vor der Brust; '
     '0,5 s gehalten.'),
    (1.3, 0.5, 2.2), {'cam': [-1.5, 2.2, 2.30], 'target': [0.0, -0.10, 1.10], 'lens': 30})


# ---------- ex-fly-with-dumbbells-decline-bench (#1984): wie #1981, fließend ohne Halt ----------
mv('ex-fly-with-dumbbells-decline-bench', {'A': dd_a, 'B': dd_b},
   ('Auf der Hantelbank −15° (Kopf tiefer): Rücken flach auf dem Polster, Beine hinter den Rollen eingehakt; '
    'Kurzhanteln 2 × 12,5 kg im Neutralgriff.',
    {'A': 'Arme senkrecht über der unteren Brust, Ellbogen 15°, Hanteln 10 cm auseinander.',
     'B': 'Hanteln auf Bögen (Radius 60 cm) seitlich bis Schulterhöhe, 154 cm auseinander.'},
    'Rumpf auf dem Polster, Beine, Ellbogen 15°.', 'Rücken auf der Bank, Beine eingehakt.'),
   seq=[['A', 'B', s(2.0)], ['B', 'A', s(2.0)]],
   cam={'cam': [-1.6, 2.4, 1.50], 'target': [0.0, 0.10, 0.55], 'lens': 32}, ground='none',
   props=G.hantelbank(-15, 0.0, (DD_PIVOT[0], DD_PIVOT[1]), rollen=DD_ROLLE) + [{'t': 'dumbbells', 'axis': 'y'}],
   soll={'A': {'ellbogenR': (15, 2), 'ellbogenL': (15, 2), 'rumpf': (-105, 2), 'knieR': (90, 3)},
         'B': {'ellbogenR': (15, 2), 'ellbogenL': (15, 2), 'rumpf': (-105, 2)}})


# ---------- ex-fly (#1985): Flachbank, Kurzhanteln 2 × 12,5 kg, Oberarme bis 5° unter die Waagerechte ----------
def fly_base(knee=85.0):
    lo, hi = 0.20, 0.75
    import messung
    for _ in range(40):
        m = (lo + hi) / 2
        k = messung.winkel(lying(0, (0.0, FB_TOP), feet_y=m, feet_x=0.25), ROOT0)[0]['knieR']
        if k > knee:
            lo = m
        else:
            hi = m
    return lying(0, (0.0, FB_TOP), feet_y=(lo + hi) / 2, feet_x=0.25)


fl_base = fly_base(85)
fl_a, fl_b = lying_arms(fl_base, 0, 20), lying_arms(fl_base, 95, 20)
FL = [griff_punkt(p, 'R') for p in (fl_a, fl_b)]
FL_SH = joint(fl_base, 'upperarmR')
mv('ex-fly', {'A': fl_a, 'B': fl_b},
   ('Rückenlage auf der Flachbank: Hinterkopf, Schulterblätter und Gesäß auf dem Polster, Füße flach beidseits der '
    'Bank, 50 cm auseinander, Knie 85°; Schulterblätter zusammen, Brustbein angehoben; Kurzhanteln 2 × 12,5 kg im '
    'Neutralgriff, Ellbogenspitzen nach außen.',
    {'A': f'Arme senkrecht über den Schultergelenken, Ellbogen 20°, Hanteln 10 cm auseinander, {FL[0][2]:.0f} cm hoch.',
     'B': f'Oberarme 5° unter der Waagerechten, Griffmitten {FL_SH[2] * 100 - FL[1][2]:.0f} cm unter Schulterhöhe, '
          f'{-2 * FL[1][0]:.0f} cm auseinander; kurz gedehnt.'},
    'Schultern und Rumpf auf der Bank, Beine, Ellbogen 20°.', 'Kopf, Schulterblätter, Gesäß auf der Bank, Füße am Boden.'),
   seq=[['A', 'B', s(2.0)], ['B', 'B', s(0.3)], ['B', 'A', s(1.2)], ['A', 'A', s(1.0)]],
   cam={'cam': [-0.9, 2.2, 1.80], 'target': [0.0, -0.30, 0.65], 'lens': 30}, ground='none',
   props=G.flachbank(0.0, 0.30) + [{'t': 'dumbbells', 'axis': 'y'}],
   soll={'A': {'ellbogenR': (20, 2), 'ellbogenL': (20, 2), 'rumpf': (-90, 2), 'knieR': (85, 3)},
         'B': {'ellbogenR': (20, 2), 'ellbogenL': (20, 2), 'rumpf': (-90, 2)}})


def pad_normal(incline):
    a = math.radians(incline)
    return (0.0, -math.sin(a), math.cos(a))


def twist(p, deg):
    """Unterarme und Hände um die Unterarmachse drehen (+ = nach außen, Handflächen Richtung Decke)."""
    from ablauf_lib import turn_about
    from lib import fk
    for side, sx in (('L', 1), ('R', -1)):
        e, w = fk(p, ROOT0)['forearm' + side]
        p = turn_about(p, ['forearm' + side, 'hand' + side], [w[i] - e[i] for i in range(3)], sx * deg)
    return p


# ---------- ex-incline-cable-flye (#1986): Hantelbank 45° mittig zwischen den Türmen, Rollen 10 cm ----------
IC_PIVOT = (0.0, 0.44)
ic_base = lying(45, IC_PIVOT, feet_x=0.22)
IC_N = pad_normal(45)
IC_A0 = solve_alpha(ic_base, 15, gap=0.03, up=IC_N)
ic_a, ic_b = lying_arms(ic_base, IC_A0, 15, up=IC_N), lying_arms(ic_base, 90, 15, up=IC_N)
IC_SH = joint(ic_base, 'upperarmR')
mv('ex-incline-cable-flye', {'A': ic_a, 'B': ic_b},
   ('Hantelbank mit Lehne 45° mittig zwischen zwei Kabeltürmen (Rollen 10 cm, Einhandgriffe, je 7,5 kg): Gesäß in der '
    'Ecke, Rücken und Kopf an der Lehne, Füße flach; Neutralgriff.',
    {'A': 'Arme senkrecht zur Lehne vor dem Gesicht, Ellbogen 15°, Hände 3 cm auseinander; 1 s gehalten.',
     'B': 'Arme auf Bögen seitlich bis in die Ebene der Lehne, Hände 59 cm seitlich der Schultern; kurz gedehnt.'},
    'Rumpf an der Lehne, Beine, Ellbogen 15°.', 'Gesäß im Sitz, Rücken an der Lehne, Füße am Boden.'),
   seq=[['A', 'B', s(2.0)], ['B', 'B', s(0.3)], ['B', 'A', s(1.2)], ['A', 'A', s(1.0)]],
   cam={'cam': [-1.6, -2.6, 1.70], 'target': [0.0, 0.0, 0.95], 'lens': 30}, ground='none',
   props=G.hantelbank(45, 15, IC_PIVOT) + cable_props(ic_a, 0.10, IC_SH[1], last=2),
   soll={'A': {'ellbogenR': (15, 2), 'ellbogenL': (15, 2), 'rumpf': (-45, 2)},
         'B': {'ellbogenR': (15, 2), 'ellbogenL': (15, 2), 'rumpf': (-45, 2)}})


# ---------- Schrägbank 30° mit Kurzhanteln (#1987, #1988): senkrecht über den Schlüsselbeinen, Drehung 90° nach außen ----------
ID_PIVOT = (0.0, 0.44)
id_base = lying(30, ID_PIVOT, feet_x=0.25)
ID_SH = joint(id_base, 'upperarmR')
ID_A0 = solve_alpha(id_base, 15, gap=0.10)
ID_A1 = solve_alpha(id_base, 15, z=ID_SH[2] - 0.05)
id_a, id_b = lying_arms(id_base, ID_A0, 15), twist(lying_arms(id_base, ID_A1, 15), 90)
ID_TEXT = ('Hantelbank Lehne 30°, Sitz 15°: Gesäß in der Ecke, Rücken und Kopf an der Lehne, Füße flach am Boden 50 cm '
           'auseinander; Kurzhanteln 2 × 10 kg.')
ID_A = 'Arme senkrecht über der oberen Brust, Ellbogen 15°, Handflächen zum Gesicht, Kleinfinger nebeneinander.'
ID_B = ('Hanteln auf Bögen (Radius 60 cm) bis 5 cm unter Schulterhöhe, 154 cm auseinander, Unterarme 90° nach außen '
        'gedreht (Handflächen nach oben); kurz gehalten.')
for _slug, _seq in (('ex-incline-dumbbell-flyes-with-a-twist',
                     [['A', 'B', s(2.0)], ['B', 'B', s(0.3)], ['B', 'A', s(1.7)], ['A', 'A', s(0.5)]]),
                    ('ex-incline-dumbbell-flyes', [['A', 'B', s(2.0)], ['B', 'B', s(0.3)], ['B', 'A', s(2.2)]])):
    mv(_slug, {'A': id_a, 'B': id_b}, (ID_TEXT, {'A': ID_A, 'B': ID_B}, 'Rumpf an der Lehne, Beine, Ellbogen 15°.',
                                       'Gesäß im Sitz, Rücken an der Lehne, Füße am Boden.'),
       seq=_seq, cam={'cam': [-1.6, -2.6, 1.70], 'target': [0.0, -0.10, 0.90], 'lens': 30}, ground='none',
       props=G.hantelbank(30, 15, ID_PIVOT) + [{'t': 'dumbbells', 'axis': 'y'}],
       soll={'A': {'ellbogenR': (15, 2), 'ellbogenL': (15, 2), 'rumpf': (-60, 2)},
             'B': {'ellbogenR': (15, 2), 'ellbogenL': (15, 2), 'rumpf': (-60, 2)}})


def low_arms(abd):
    """Oberarme hängen abd Grad seitlich abgespreizt (in der Schulterebene)."""
    return {'L': (0.0, -(90.0 - abd)), 'R': (0.0, -(90.0 - abd))}


# ---------- ex-low-cable-crossover (#1989): Rollen 10 cm, von unten seitlich vor die Brust ----------
lx_base = stand(0, SPLIT_L30, 10, knee_leg='L')
LX_B = meet(lx_base, 10, 1.30, 0.03, 10)
LX_A_Z = griff_punkt(set_arms(lx_base, low_arms(35), 10), 'R')[2]
lx_a, lx_b = cable_fly(
    'ex-low-cable-crossover', lx_base, low_arms(35), LX_B, 10, 0.10, 0.40, 0,
    ('Zwischen zwei Kabeltürmen (Rollen 10 cm, Einhandgriffe, je 7,5 kg): Schrittstellung, linker Fuß 30 cm vorn, 40 cm '
     'vor der Rollenlinie; Rumpf aufrecht; Arme 35° nach unten abgespreizt, Ellbogen 10°, Handflächen nach vorn.',
     f'Hände seitlich unten, {LX_A_Z:.0f} cm hoch.',
     'Hände auf Bögen nach oben innen vor die Brust, 130 cm hoch, 3 cm Abstand; 0,5 s Pause.'),
    (1.3, 0.5, 2.2), {'cam': [-1.6, -2.8, 1.30], 'target': [0.0, -0.20, 1.00], 'lens': 30},
    soll_b={'griffR': (None, None, 130)})


# ---------- ex-low-pulley-cable-fly (#1990): Rollen 10 cm, Füße parallel 35 cm, Knie 15° ----------
lp_base = stand(0, {'L': (0.175, 0.0), 'R': (-0.175, 0.0)}, 15)
LP_B = meet(lp_base, 15, 1.25, 0.03, 10)
LP_A_Z = griff_punkt(set_arms(lp_base, low_arms(30), 15), 'R')[2]
lp_a, lp_b = cable_fly(
    'ex-low-pulley-cable-fly', lp_base, low_arms(30), LP_B, 15, 0.10, 0.40, 0,
    ('Zwischen zwei Kabeltürmen (Rollen 10 cm, Einhandgriffe, je 7,5 kg): Füße parallel 35 cm, 40 cm vor der '
     'Rollenlinie, Knie 15°; Rumpf aufrecht; Arme 30° nach unten abgespreizt, Ellbogen 15°, Neutralgriff.',
     f'Hände neben den Oberschenkeln, {LP_A_Z:.0f} cm hoch.',
     'Hände auf Bögen nach vorn oben innen vor die Brust, 125 cm hoch, 3 cm Abstand; 0,5 s gehalten.'),
    (1.3, 0.5, 2.2), {'cam': [-1.6, -2.8, 1.30], 'target': [0.0, -0.20, 1.00], 'lens': 30},
    soll_b={'griffR': (None, None, 125)})


# ---------- ex-machine-chest-fly (#1991): Butterfly, Oberarme von 10° hinter der Schulterebene bis 10 cm Griffabstand ----------
def bf_phi_gap(seat, elbow, gap):
    lo, hi = 60.0, 130.0
    for _ in range(50):
        m = (lo + hi) / 2
        g = griff_punkt(butterfly(seat, m, elbow), 'R')[0] / 100
        if -g > gap / 2:
            lo = m
        else:
            hi = m
    return (lo + hi) / 2


MF_PHI = bf_phi_gap(BN_SEAT, 20, 0.10)
mf_a, mf_b = butterfly(BN_SEAT, -10, 20), butterfly(BN_SEAT, MF_PHI, 20)
mv('ex-machine-chest-fly', {'A': mf_a, 'B': mf_b},
   ('Im Butterfly: Rücken an der Lehne (Sitz 45 cm), Füße flach; Oberarme waagerecht, 10° hinter der Schulterebene, '
    'Ellbogen 20°, Hände an den senkrechten Griffen; Last 30 kg.',
    {'A': 'Oberarme 10° hinter der Schulterebene.',
     'B': f'Waagerechte Bögen {MF_PHI + 10:.0f}° nach vorn, Griffe 10 cm auseinander vor der Brust.'},
    'Rücken an der Lehne, Schultern, Ellbogen 20°.', 'Gesäß im Sitz, Rücken an der Lehne, Füße am Boden.'),
   seq=[['A', 'B', s(2.0)], ['B', 'A', s(3.0)]],
   cam={'cam': [-0.9, -2.4, 2.20], 'target': [0.0, -0.20, 0.95], 'lens': 32}, ground='none',
   props=butterfly_machine(mf_a, BN_SEAT),
   soll={'A': {'ellbogenR': (20, 2), 'ellbogenL': (20, 2), 'rumpf': (0, 2)},
         'B': {'ellbogenR': (20, 2), 'ellbogenL': (20, 2), 'rumpf': (0, 2)}})


# ---------- ex-omni-cable-cross-over (#1992): linke Rolle 210 cm, rechte 10 cm, Arme kreuzen diagonal ----------
om_base = stand(0, SPLIT_L, 10, knee_leg='L')
OM_A = {'L': (0.0, 45.0), 'R': (0.0, -55.0)}           # links oben seitlich (Y-Arm), rechts unten seitlich
OM_SH = joint(om_base, 'upperarmL')
OM_B = {'R': solve_both(om_base, 'R', 15, OM_SH[0], 1.45, 20),
        'L': solve_both(om_base, 'L', 15, -0.10, 0.95, -40)}
om_a, om_b = set_arms(om_base, OM_A, 15), set_arms(om_base, OM_B, 15)
mv('ex-omni-cable-cross-over', {'A': om_a, 'B': om_b},
   ('Zwischen zwei Kabeltürmen (linke Rolle 210 cm, rechte 10 cm, Einhandgriffe, je 7,5 kg): Schrittstellung, linker Fuß '
    '35 cm vorn, 50 cm vor der Rollenlinie; Rumpf aufrecht; Ellbogen 15°.',
    {'A': 'Rechter Arm unten seitlich (Hand 93 cm hoch), linker Arm oben seitlich (Hand 185 cm hoch, 42 cm außen).',
     'B': 'Rechte Hand diagonal nach oben vor die linke Schulter (145 cm hoch), linke Hand diagonal nach unten vor die '
          'rechte Hüfte (95 cm hoch); der rechte Arm läuft vor dem linken; 0,5 s gehalten.'},
    'Rumpf, Beine, Ellbogen 15°.', 'Füße flach am Boden.'),
   seq=[['A', 'B', s(1.5)], ['B', 'B', s(0.5)], ['B', 'A', s(2.0)]],
   cam={'cam': [-0.6, -3.2, 1.40], 'target': [0.0, -0.10, 1.15], 'lens': 30}, ground='none',
   props=cable_props(om_a, (2.10, 0.10), 0.50, last=2),
   soll={'A': {'ellbogenR': (15, 2), 'ellbogenL': (15, 2), 'rumpf': (0, 2), 'griffL': (None, None, 185)},
         'B': {'ellbogenR': (15, 2), 'ellbogenL': (15, 2), 'rumpf': (0, 2), 'griffR': (None, None, 145),
               'griffL': (None, None, 95)}})


# ---------- ex-one-arm-flat-bench-dumbbell-flye (#1993): wie #1985 nur rechts, linke Hand an der Bankkante ----------
def one_arm(alpha):
    p = lying_arms(fl_base, alpha, 20, side='R')
    h = joint(p, 'thighL')
    return hand_to(p, 'L', [0.16, h[1] + 0.02, FB_TOP - 0.03], (1.0, 0.3, 0.2), hand=[-0.3, 0.0, -1.0])


oa_a, oa_b = one_arm(0), one_arm(95)
OA = [griff_punkt(p, 'R') for p in (oa_a, oa_b)]
mv('ex-one-arm-flat-bench-dumbbell-flye', {'A': oa_a, 'B': oa_b},
   ('Rückenlage auf der Flachbank: Kopf, Schulterblätter und Gesäß auf dem Polster, Füße flach 50 cm auseinander; '
    'Kurzhantel 12,5 kg rechts im Neutralgriff; die linke Hand greift die Bankkante neben der Hüfte.',
    {'A': f'Rechter Arm senkrecht über der rechten Schulter, Ellbogen 20°, Griff {OA[0][2]:.0f} cm hoch; 1 s angespannt.',
     'B': f'Rechter Oberarm 5° unter der Waagerechten, Hantel {-OA[1][0] - 16.5:.0f} cm rechts der Schulter, '
          f'{OA[1][2]:.0f} cm hoch; kurz gehalten.'},
    'Rumpf ohne Drehung auf der Bank, linker Arm, Beine, Ellbogen 20°.',
    'Kopf, Schulterblätter, Gesäß auf der Bank, Füße am Boden.'),
   seq=[['A', 'B', s(2.0)], ['B', 'B', s(0.3)], ['B', 'A', s(1.2)], ['A', 'A', s(1.0)]],
   cam={'cam': [-1.4, 2.2, 1.70], 'target': [0.0, -0.30, 0.65], 'lens': 30}, ground='none',
   props=G.flachbank(0.0, 0.30) + [{'t': 'dumbbells', 'axis': 'y', 'hand': 'R'}],
   soll={'A': {'ellbogenR': (20, 2), 'rumpf': (-90, 2), 'knieR': (85, 3)},
         'B': {'ellbogenR': (20, 2), 'rumpf': (-90, 2)}})


# ---------- ex-pecdeck (#1994): Butterfly, Sitz 48 cm, von 15° hinter der Schulterebene bis 10 cm Griffabstand ----------
PD_SEAT = 0.48
PD_PHI = bf_phi_gap(PD_SEAT, 20, 0.10)
pd_a, pd_b = butterfly(PD_SEAT, -15, 20, feet_x=0.20), butterfly(PD_SEAT, PD_PHI, 20, feet_x=0.20)
mv('ex-pecdeck', {'A': pd_a, 'B': pd_b},
   ('Im Butterfly (Sitz 48 cm, Drehachsen senkrecht über den Schultergelenken): Rücken flach an der Lehne, Gesäß hinten '
    'im Sitz, Füße flach 40 cm auseinander; Oberarme waagerecht, Ellbogen 20°, Hände an den senkrechten Griffen im '
    'Neutralgriff; Last 30 kg.',
    {'A': 'Oberarme 15° hinter der Schulterebene (Dehnung).',
     'B': f'Waagerechte Bögen {PD_PHI + 15:.0f}° nach vorn, Griffe 10 cm auseinander vor der Brust; 1 s angespannt.'},
    'Rücken an der Lehne, Kopf, Ellbogen 20°.', 'Gesäß im Sitz, Rücken an der Lehne, Füße am Boden.'),
   seq=[['A', 'B', s(1.3)], ['B', 'B', s(1.0)], ['B', 'A', s(2.2)]],
   cam={'cam': [-0.9, -2.2, 2.20], 'target': [0.0, -0.20, 1.00], 'lens': 32}, ground='none',
   props=butterfly_machine(pd_a, PD_SEAT),
   soll={'A': {'ellbogenR': (20, 2), 'ellbogenL': (20, 2), 'rumpf': (0, 2)},
         'B': {'ellbogenR': (20, 2), 'ellbogenL': (20, 2), 'rumpf': (0, 2)}})


# ---------- ex-seated-cable-chest-fly (#1995): Hantelbank Lehne 85° mittig auf der Rollenlinie, Rollen 104 cm ----------
def sit85(knee=90.0):
    import messung
    lo, hi = 0.20, 0.80
    for _ in range(40):
        m = (lo + hi) / 2
        k = messung.winkel(lying(85, (0.0, 0.44), feet_y=m, feet_x=0.20), ROOT0)[0]['knieR']
        if k > knee:
            lo = m
        else:
            hi = m
    return lying(85, (0.0, 0.44), feet_y=(lo + hi) / 2, feet_x=0.20)


sc_base = sit85()
SC_SH = joint(sc_base, 'upperarmR')
SC_PHI = {side: solve_phi(sc_base, side, 0, 15, sx * 0.015) for side, sx in (('L', 1), ('R', -1))}
sc_a, sc_b = set_arms(sc_base, {'L': (0, 0), 'R': (0, 0)}, 15), set_arms(sc_base, {s_: (SC_PHI[s_], 0) for s_ in 'LR'}, 15)
mv('ex-seated-cable-chest-fly', {'A': sc_a, 'B': sc_b},
   ('Hantelbank mit Lehne 85° mittig auf der Rollenlinie eines Doppelkabelzugs (Rollen auf Schulterhöhe, Einhandgriffe, '
    'je 10 kg): Gesäß und Rücken an Sitz und Lehne, Füße flach 40 cm auseinander, Knie 90°; Neutralgriff.',
    {'A': 'Arme waagerecht seitlich in der Schulterebene, Ellbogen 15°, Hände 150 cm auseinander.',
     'B': f'Waagerechte Bögen {SC_PHI["R"]:.0f}° nach vorn, Hände 3 cm auseinander vor der Brust; 0,5 s gehalten.'},
    'Rumpf an der Lehne, Beine, Ellbogen 15°.', 'Gesäß im Sitz, Rücken an der Lehne, Füße am Boden.'),
   seq=[['A', 'B', s(1.3)], ['B', 'B', s(0.5)], ['B', 'A', s(2.2)]],
   cam={'cam': [-0.9, -2.6, 2.00], 'target': [0.0, -0.10, 0.95], 'lens': 30}, ground='none',
   props=G.hantelbank(85, 15, (0.0, 0.44)) + cable_props(sc_a, round(SC_SH[2], 2), SC_SH[1], last=2),
   soll={'A': {'ellbogenR': (15, 2), 'ellbogenL': (15, 2), 'rumpf': (-5, 2), 'knieR': (90, 3)},
         'B': {'ellbogenR': (15, 2), 'ellbogenL': (15, 2), 'rumpf': (-5, 2)}})


# ---------- ex-single-arm-cable-crossover (#1996): Rollen 210 cm, beide Hände vorn, rechts öffnet seitlich ----------
sa_base = stand(15, SPLIT_L40, 10, knee_leg='L')
SA_B = meet(sa_base, 15, 1.05, 0.03, -40)
sa_a = set_arms(sa_base, SA_B, 15)
sa_b = set_arms(sa_base, {'L': SA_B['L'], 'R': (0.0, 0.0)}, 15)
mv('ex-single-arm-cable-crossover', {'A': sa_a, 'B': sa_b},
   ('Zwischen zwei Kabeltürmen (Rollen 210 cm, Einhandgriffe, je 10 kg): Schrittstellung, linker Fuß 40 cm vorn, 50 cm '
    'vor der Rollenlinie; Rumpf 15° vorgeneigt, Kopf und Brust hoch; Ellbogen 15°.',
    {'A': 'Beide Hände vor dem Bauch, 105 cm hoch, 3 cm Abstand.',
     'B': 'Rechter Arm seitlich auf Schulterhöhe, senkrecht zum Rumpf; der linke bleibt vorn.'},
    'Rumpf, Beine, linker Arm, Ellbogen 15°.', 'Füße flach am Boden.'),
   seq=[['A', 'B', s(1.5)], ['B', 'A', s(1.2)], ['A', 'A', s(1.0)]],
   cam={'cam': [-0.6, -3.2, 1.40], 'target': [0.0, -0.10, 1.15], 'lens': 30}, ground='none',
   props=cable_props(sa_a, 2.10, 0.50, last=2),
   soll={'A': {'ellbogenR': (15, 2), 'ellbogenL': (15, 2), 'rumpf': (15, 2), 'griffR': (None, None, 105)},
         'B': {'ellbogenR': (15, 2), 'ellbogenL': (15, 2), 'rumpf': (15, 2)},
         'Weg': {'griffL': ('A', 'B', (0, 0, 0))}})
