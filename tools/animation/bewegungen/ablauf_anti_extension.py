"""Neubau nach den Bewegungsabläufen (Epic #1861), Muster anti_extension. Je Übung eine Bewegung a-<slug> nach
docs/bewegungsablaeufe/anti_extension/<slug>.md; SOLL hält die Werte der Beschreibung fest, bauen.py misst nach.
"""
import math

import geraete as G
from ablauf_carry import _arm_len, _norm, arm_exact
from ablauf_lib import ROOT0, ankle_to, body, dir_to, joint, s

M = {}
SPEC = {}
SOLL = {}


def mv(slug, poses, spec, seq, cam, props=(), ground='none', soll=None):
    mid = 'a-' + slug[3:]
    M[mid] = dict(cam, anchor=ROOT0, ground=ground, hold='none', props=list(props), poses=poses, seq=seq, slug=slug)
    SPEC[mid] = {'start': spec[0], 'pose': spec[1], 'ruhig': spec[2], 'boden': spec[3]}
    SOLL[mid] = soll or {}


# ---------- Kniestand mit Händen am Gerät ----------
# Knie (Gelenk 6 cm über der Matte) fest bei y_vorn 0, hüftbreit; Schienbeine nach hinten, Zehen aufgestellt.
KN_Z = 0.06
KN_X = 0.10
THIGH = 0.449
TUCK_SHIN = [0.0, 1.0, 0.10]          # Schienbein steigt nach hinten leicht an (Zehen aufgestellt)
TUCK_FOOT = [0.0, -0.45, -0.89]       # Fuß vom Sprunggelenk schräg nach vorn unten auf die Zehen


def kneel(a, b, head=None, kz=KN_Z, shin=TUCK_SHIN, foot=TUCK_FOOT):
    """Oberschenkel a Grad aus der Senkrechten nach vorn, Rumpf b Grad vorgeneigt; Kniegelenke kz hoch."""
    r = math.radians(a)
    hip = (0.0, -THIGH * math.sin(r), kz + THIGH * math.cos(r))
    p = body(hip, b, head=b if head is None else head)
    for side, sx in (('L', 1), ('R', -1)):
        h = joint(p, 'thigh' + side)
        p['thigh' + side] = dir_to('thigh' + side, [sx * KN_X - h[0], -h[1], kz - h[2]])
        p['shin' + side] = dir_to('shin' + side, shin)
        p['foot' + side] = dir_to('foot' + side, foot)
    return p


def straight_to(p, z, hx, fwd=None):
    """Beide Arme gestreckt zu Griffen bei x ±hx, Höhe z; fwd = y_vorn der Griffe (sonst senkrecht unter der Schulter
    so weit vorn, wie die Armlänge reicht). Gibt Pose und y_vorn zurück."""
    S = joint(p, 'upperarmR')
    r = _arm_len('R') - 1e-4
    if fwd is None:
        dx = hx - abs(S[0])
        fwd = -S[1] + math.sqrt(max(0.0, r * r - dx * dx - (S[2] - z) ** 2))
    for side, sx in (('L', 1), ('R', -1)):
        p = arm_exact(p, side, [sx * hx, -fwd, z], [sx * 1.0, 0.0, 0.3])
    return p, fwd


# ---------- #2019 Bauchrad Rollout ----------
AW_AXLE = 0.09
AW_HX = 0.11                          # Griffmitte 11 cm neben der Mitte


def aw_pose(a, b, head=None):
    p, y = straight_to(kneel(a, b, head), AW_AXLE, AW_HX)
    return dict(p, AWx=0.0, AWy=-y, AWz=AW_AXLE)


def aw_start(solve=False):
    """Rumpfneigung, bei der die gestreckten Arme senkrecht zum Rad unter den Schultern reichen."""
    if not solve:
        return AW_B0
    lo, hi = 30.0, 89.0
    for _ in range(40):
        m = (lo + hi) / 2
        S = joint(kneel(0, m), 'upperarmR')
        lo, hi = (m, hi) if S[2] - AW_AXLE > math.sqrt((_arm_len('R') - 1e-4) ** 2 - (AW_HX - abs(S[0])) ** 2) else (lo, m)
    return (lo + hi) / 2


def aw_end(solve=False):
    """Brett von den Knien zu den Schultern, Schultern 22 cm hoch."""
    if not solve:
        return AW_T1
    lo, hi = 60.0, 89.0
    for _ in range(40):
        m = (lo + hi) / 2
        lo, hi = (m, hi) if joint(kneel(m, m), 'upperarmR')[2] > 0.22 else (lo, m)
    return (lo + hi) / 2


AW_B0, AW_T1 = 64.76, 78.55       # aw_start(True), aw_end(True)


def abwheel():
    b0, t1 = aw_start(), aw_end()
    out = {}
    for i, f in enumerate((0.0, 0.25, 0.5, 0.75, 1.0)):
        a, b = t1 * f, b0 + (t1 - b0) * f
        out['P%d' % i] = aw_pose(a, b, head=b - 10 + 10 * f)
    return out


def _there_and_back(n, out, hold, back):
    seq = [['P%d' % i, 'P%d' % (i + 1), out] for i in range(n - 1)] + [['P%d' % (n - 1), 'P%d' % (n - 1), hold]]
    return seq + [['P%d' % i, 'P%d' % (i - 1), back] for i in range(n - 1, 0, -1)]


mv('ex-abwheel', abwheel(),
   ('Kniestand auf der Matte (Knie hüftbreit, Zehen aufgestellt), Bauchroller (Ø 18 cm) in beiden Händen am Boden '
    'unter den Schultern.',
    {'P0': 'Oberschenkel senkrecht, Hüfte 65° gebeugt, Rücken leicht gerundet; Arme gestreckt senkrecht, Schultern '
           '70 cm hoch.',
     'P2': 'Das Rad rollt geradeaus nach vorn, Hüfte und Schultern öffnen sich, Arme bleiben gestreckt.',
     'P4': 'Körper als Brett von den Knien zu den Händen: Hüfte gestreckt, Schultern 22 cm hoch, Rad 106 cm weiter '
           'vorn; kurz halten, dann zurückrollen.'},
    'Arme gestreckt, Knie am Boden, Becken ohne Durchhängen.',
    'Knie und Zehen auf der Matte, Rad am Boden.'),
   _there_and_back(5, 15, 12, 12),
   {'cam': [-2.8, -0.75, 0.40], 'target': [0.0, -0.75, 0.32], 'lens': 32},
   props=[G.matte((0.0, -0.55), laengs='y')] + G.bauchroller('AW'),
   soll={'P0': {'huefteR': (65, 4), 'ellbogenR': (0, 3), 'schulterR': (None, None, 70)},
         'P4': {'huefteR': (7, 4), 'ellbogenR': (0, 3), 'schulterR': (None, None, 22)}})


# ---------- Rollout allgemein (Kniestand, gestreckte Arme, Gerät rollt) ----------
def rollout_start(axle, hx):
    lo, hi = 20.0, 89.0
    for _ in range(40):
        m = (lo + hi) / 2
        S = joint(kneel(0, m), 'upperarmR')
        lo, hi = (m, hi) if S[2] - axle > math.sqrt((_arm_len('R') - 1e-4) ** 2 - (hx - abs(S[0])) ** 2) else (lo, m)
    return (lo + hi) / 2


def rollout_end(sh_z):
    lo, hi = 50.0, 89.9
    for _ in range(40):
        m = (lo + hi) / 2
        lo, hi = (m, hi) if joint(kneel(m, m), 'upperarmR')[2] > sh_z else (lo, m)
    return (lo + hi) / 2


def rollout(axle, hx, sh_end, pt, n=5):
    b0, t1 = rollout_start(axle, hx), rollout_end(sh_end)
    out = {}
    for i in range(n):
        f = i / (n - 1)
        a, b = t1 * f, b0 + (t1 - b0) * f
        p, y = straight_to(kneel(a, b, head=b - 10 + 10 * f), axle, hx)
        out['P%d' % i] = dict(p, **{pt + 'x': 0.0, pt + 'y': -y, pt + 'z': axle})
    return out


# ---------- #2020 Langhantel-Rollout auf Knien ----------
BB_AXLE = 0.115                       # je eine 5-kg-Scheibe Ø 23 cm


mv('ex-barbell-ab-rollout-on-knees', rollout(BB_AXLE, 0.225, 0.25, 'BB'),
   ('Kniestand auf der Matte (Knie hüftbreit, Zehen aufgestellt), Langhantel mit je einer 5-kg-Scheibe (Ø 23 cm) unter '
    'den Schultern, Hände 45 cm im Obergriff.',
    {'P0': 'Oberschenkel senkrecht, Hüfte 65° gebeugt, Rücken leicht gerundet; Arme gestreckt senkrecht, Schultern '
           '72 cm hoch, Blick zur Stange.',
     'P2': 'Die Stange rollt geradeaus nach vorn, Hüfte und Schultern öffnen sich.',
     'P4': 'Körper gestreckt von den Knien zu den Händen, Schultern 25 cm über der Matte, Stange 106 cm weiter vorn; '
           '1 s halten, dann zurück.'},
    'Arme gestreckt, Knie, Becken ohne Durchhängen.',
    'Knie und Zehen auf der Matte, Scheiben am Boden.'),
   _there_and_back(5, 15, 24, 12),
   {'cam': [-2.8, -0.75, 0.40], 'target': [0.0, -0.75, 0.32], 'lens': 32},
   props=[G.matte((0.0, -0.55), laengs='y')] + G.langhantel('BB'),
   soll={'P0': {'huefteR': (65, 4), 'ellbogenR': (0, 3), 'schulterR': (None, None, 72)},
         'P4': {'huefteR': (6, 4), 'ellbogenR': (0, 3), 'schulterR': (None, None, 25)}})


# ---------- #2021 Langhantel-Rollout (aus dem Liegestütz, Hecht) ----------
# Füße fest auf den Zehen (Sprunggelenke 10 cm, y_vorn 0), Beine gestreckt; Hüftbeugung h, Arme senkrecht zur Stange.
PK_ANK = 0.10
LEG = 0.849


def pike(alpha, h, head=None, ank=PK_ANK, foot=None, ax=None):
    """Beine alpha Grad über der Waagerechten (Hüfte vor den Füßen), Rumpf um h Grad zur Beinlinie gebeugt;
    Sprunggelenke ank hoch; foot = Weltrichtung des Fußes (sonst Zehen aufgestellt am Boden)."""
    a = math.radians(alpha)
    hip = (0.0, -LEG * math.cos(a), ank + LEG * math.sin(a))
    lean = 90 - alpha + h
    p = body(hip, lean, head=lean if head is None else head)
    for side, sx in (('L', 1), ('R', -1)):
        h0 = joint(p, 'thigh' + side)
        if ax is None:                                    # Sprunggelenke hüftbreit bei y 0
            v = [sx * 0.09 - h0[0], -h0[1], ank - h0[2]]
        else:                                             # Sprunggelenke bei x ±ax, Bein gestreckt (LEG)
            dx = sx * ax - h0[0]
            v = [dx, math.sqrt(max(0.0, LEG * LEG - dx * dx - (ank - h0[2]) ** 2)), ank - h0[2]]
        p['thigh' + side] = dir_to('thigh' + side, v)
        p['shin' + side] = dir_to('shin' + side, v)
        if foot is None:
            dz = ank - 0.047
            p['foot' + side] = dir_to('foot' + side, [0.0, -math.sqrt(0.173 ** 2 - dz ** 2), -dz])
        else:
            p['foot' + side] = dir_to('foot' + side, foot)
    return p


def pike_on(h, axle, hx, head=None):
    """Hüftbeugung h; Beinwinkel so, dass die gestreckten Arme senkrecht auf die Stange reichen."""
    lo, hi = 0.0, 89.0
    want = None
    for _ in range(40):
        m = (lo + hi) / 2
        S = joint(pike(m, h, head), 'upperarmR')
        if want is None:
            want = axle + math.sqrt((_arm_len('R') - 1e-4) ** 2 - (hx - abs(S[0])) ** 2)
        lo, hi = (lo, m) if S[2] > want else (m, hi)
    p = pike(m, h, head)
    S = joint(p, 'upperarmR')
    for side, sx in (('L', 1), ('R', -1)):
        p = arm_exact(p, side, [sx * hx, S[1], axle], [sx * 1.0, 0.0, 0.3])
    return p, -S[1]
BR_AXLE = 0.225                       # 20-kg-Bumper Ø 45 cm


def barbell_pike():
    out = {}
    for i, h in enumerate((-2.0, 27.0, 56.0, 84.0)):
        p, y = pike_on(h, BR_AXLE, 0.225)
        out['P%d' % i] = dict(p, BRx=0.0, BRy=-y, BRz=BR_AXLE)
    return out


mv('ex-barbell-ab-rollout', barbell_pike(),
   ('Liegestütz mit den Händen schulterbreit im Obergriff auf einer Langhantel mit 20-kg-Bumpern (Ø 45 cm), Arme '
    'gestreckt senkrecht, Füße hüftbreit auf den Zehen, Körper gerade (Schultern 83 cm, Hüfte 57 cm).',
    {'P0': 'Gestreckter Liegestütz auf der Stange.',
     'P2': 'Die Hüfte beugt sich, das Gesäß steigt, die Stange rollt zu den Füßen; Arme senkrecht, Knie gestreckt.',
     'P3': 'Hecht: Hüfte 90°, Hüftgelenk 94 cm, Stange 45 cm näher an den Füßen; 1 s halten, dann langsam zurück.'},
    'Arme senkrecht, Knie gestreckt, Füße.',
    'Zehen am Boden, Scheiben am Boden.'),
   [['P0', 'P1', 14], ['P1', 'P2', 14], ['P2', 'P3', 15], ['P3', 'P3', 24],
    ['P3', 'P2', 18], ['P2', 'P1', 18], ['P1', 'P0', 17]],
   {'cam': [-2.9, -0.55, 1.20], 'target': [0.0, -0.55, 0.50], 'lens': 32},
   props=G.langhantel('BR', scheibe=(0.225, 0.065, '#2F5DA8')),
   soll={'P0': {'huefteR': (0, 3), 'ellbogenR': (0, 3), 'knieR': (0, 3)},
         'P3': {'huefteR': (90, 3), 'ellbogenR': (0, 3), 'knieR': (0, 3)}})


# ---------- #2022 Langhantel-Rollout von der Bank ----------
# Quer auf der Flachbank kniend: Kniegelenke 6 cm über dem Polster (44 cm), Schienbeine waagerecht nach hinten,
# Füße hängen hinter der Bank, Bankkante 10 cm vor den Knien.
RB_KZ = 0.50
RB_SHIN = [0.0, 1.0, 0.0]
RB_FOOT = [0.0, 0.8, -0.6]
RB_EDGE = 0.10


def rb_kneel(a, b, head=None):
    return kneel(a, b, head, kz=RB_KZ, shin=RB_SHIN, foot=RB_FOOT)


def rb_hip90(a):
    """Rumpfneigung, bei der die Hüfte (gemessen) 90° gebeugt ist."""
    from messung import winkel
    lo, hi = 40.0, 170.0
    for _ in range(40):
        m = (lo + hi) / 2
        lo, hi = (m, hi) if winkel(rb_kneel(a, m), ROOT0)[0]['huefteR'] < 90 else (lo, m)
    return (lo + hi) / 2


def rb_start(solve=False):
    """Oberschenkelwinkel, bei dem die Arme mit Hüfte 90° senkrecht auf die Stange reichen."""
    if not solve:
        return RB_A0, RB_B0
    lo, hi = 0.0, 40.0
    for _ in range(40):
        m = (lo + hi) / 2
        S = joint(rb_kneel(m, rb_hip90(m)), 'upperarmR')
        reach = math.sqrt((_arm_len('R') - 1e-4) ** 2 - (0.225 - abs(S[0])) ** 2)
        lo, hi = (m, hi) if S[2] - BR_AXLE > reach else (lo, m)
    return m, rb_hip90(m)


def rb_end(solve=False):
    """Körper gestreckt (Oberschenkel und Rumpf gleich geneigt), Schultergelenke 30 cm hoch."""
    if not solve:
        return RB_T1
    lo, hi = 80.0, 110.0
    for _ in range(40):
        m = (lo + hi) / 2
        lo, hi = (m, hi) if joint(rb_kneel(m, m), 'upperarmR')[2] > 0.30 else (lo, m)
    return (lo + hi) / 2


RB_A0, RB_B0 = 14.93, 98.57      # rb_start(True)
RB_T1 = 100.44                    # rb_end(True)


def bench_rollout():
    (a0, b0), t1 = rb_start(), rb_end()
    out = {}
    for i, f in enumerate((0.0, 0.12, 0.28, 0.5, 1.0)):      # Stange etwa gleichmäßig schnell
        a, b = a0 + (t1 - a0) * f, b0 + (t1 - b0) * f
        p, y = straight_to(rb_kneel(a, b, head=b - 15 + 5 * f), BR_AXLE, 0.225)
        out['P%d' % i] = dict(p, RBx=0.0, RBy=-y, RBz=BR_AXLE)
    return out


mv('ex-barbell-rollout-from-bench', bench_rollout(),
   ('Quer auf einer Flachbank kniend (Kniegelenke 10 cm hinter der Kante, Schienbeine auf dem Polster, Füße hängen '
    'hinten über), Hände 45 cm im Obergriff an einer Langhantel mit 20-kg-Bumpern (Ø 45 cm) vor der Bank.',
    {'P0': 'Hüfte 90°, Arme gestreckt senkrecht über der Stange, Schultergelenke 83 cm hoch, Stange 46 cm vor der '
           'Bankkante.',
     'P2': 'Die Hüfte streckt sich, die Schultern beugen sich, die Stange rollt geradeaus nach vorn.',
     'P4': 'Körper als Linie von den Knien zur Stange, Arme in Verlängerung, Schultergelenke 30 cm über dem Boden, '
           'Stange 91 cm weiter vorn; kurz halten, dann zurück.'},
    'Knie auf der Bank, Arme gestreckt, Becken ohne Durchhängen.',
    'Knie und Schienbeine auf dem Polster, Scheiben am Boden.'),
   _there_and_back(5, 18, 12, 15),
   {'cam': [-4.4, -0.75, 0.60], 'target': [0.0, -0.75, 0.45], 'lens': 48},
   props=G.flachbank(0.0, 0.145 - RB_EDGE, laengs='x') + G.langhantel('RB', scheibe=(0.225, 0.065, '#2F5DA8')),
   soll={'P0': {'huefteR': (90, 3), 'ellbogenR': (0, 3), 'schulterR': (None, None, 83)},
         'P4': {'huefteR': (9, 4), 'ellbogenR': (0, 3), 'schulterR': (None, None, 30)}})


# ---------- #2023 Katzen-Plank ----------
# Vierfüßlerstand mit gehobenen Knien wie im Bärengang (#2000): Kniegelenke 10 cm hoch unter den Hüftgelenken,
# Unterschenkel waagerecht, Fußballen und Hände fest; Schultergelenke so hoch, dass die Arme gestreckt sind. Katze: das Becken weicht um die Knie nach hinten (Oberschenkel
# dreht um das ruhende Knie), Lende und Brust runden sich, die Arme bleiben gestreckt auf den festen Händen.
CAT_SH = 0.585


def _cat_parts():
    from ablauf_carry import BC_FX, BC_HX, BW_HIP, BW_KNEE_Z, BW_SH, ball_foot, bear_trunk, palm
    from lib import _blen
    import messung
    t = bear_trunk(BW_HIP, CAT_SH)
    sh = messung.winkel(t, ROOT0)[1]['schulterR'][1] / 100
    ank_y = -_blen('shinR')

    def limbs(p):
        for side, sx in (('L', 1), ('R', -1)):
            p = ball_foot(p, side, sx * BC_FX, ank_y, ank=BW_KNEE_Z)
            p = palm(p, side, sx * BC_HX, sh + 0.04)          # Griffmitte genau unter dem Schultergelenk
        return p
    return t, limbs


def _rot_back(v, deg):
    r = math.radians(deg)
    return [v[0], v[1] * math.cos(r) + v[2] * math.sin(r), -v[1] * math.sin(r) + v[2] * math.cos(r)]


def shoulder_flex(p, side='R'):
    """Schulterbeugung: Winkel zwischen Schultergelenk→Griff und Schultergelenk→Becken."""
    import messung
    pt = messung.winkel(p, ROOT0)[1]
    S, g, b = pt['schulter' + side], pt['griff' + side], pt['becken']
    u, v = [g[i] - S[i] for i in range(3)], [b[i] - S[i] for i in range(3)]
    c = sum(u[i] * v[i] for i in range(3)) / math.sqrt(sum(x * x for x in u) * sum(x * x for x in v))
    return math.degrees(math.acos(max(-1.0, min(1.0, c))))


def cat_pose(f, d1=None, a1=None):
    """f = 0 Vierfüßlerstand, f = 1 Katze: Oberschenkel um d1 Grad um das Knie nach hinten, Becken a1 (Lende
    45° weniger), Brust so geneigt, dass die Arme gestreckt bleiben; Kopf zur Brust."""
    from lib import fk
    t, limbs = _cat_parts()
    p0 = limbs(dict(t))
    f0 = fk(p0, ROOT0)
    knee, hj, root = f0['thighR'][1], f0['thighR'][0], f0['root'][0]
    wrist = f0['handR'][0]
    reach = math.dist(f0['upperarmR'][0], wrist)
    d1 = CAT_D if d1 is None else d1
    a1 = CAT_A if a1 is None else a1
    a0 = t['root']
    v = _rot_back([hj[i] - knee[i] for i in range(3)], d1 * f)
    hip = (0.0, knee[1] + v[1], knee[2] + v[2] + root[2] - hj[2])
    a, k, uo, ho = a0 + (a1 - a0) * f, 45 * f, 15 * f, -15 + 5 * f

    def trunk(c):
        p = body(hip, a)
        p.update(spine=a - k, chest=c, upperchest=c + uo, neck=c + uo + ho, head=c + uo + ho)
        return p
    lo, hi = 60.0, 150.0
    for _ in range(40):
        c = (lo + hi) / 2
        lo, hi = (lo, c) if math.dist(fk(trunk(c), ROOT0)['upperarmR'][0], wrist) < reach else (c, hi)
    return limbs(trunk((lo + hi) / 2))


def cat_solve():
    import messung
    lo, hi = 0.0, 40.0
    for _ in range(30):
        d = (lo + hi) / 2
        lo, hi = (d, hi) if messung.winkel(cat_pose(1, d, 70), ROOT0)[0]['knieR'] < 110 else (lo, d)
    target = shoulder_flex(cat_pose(0)) + 30
    lo2, hi2 = 60.0, 84.0
    for _ in range(30):
        a = (lo2 + hi2) / 2
        lo2, hi2 = (lo2, a) if shoulder_flex(cat_pose(1, d, a)) < target else (a, hi2)
    return d, (lo2 + hi2) / 2


CAT_D, CAT_A = 23.28, 67.90         # cat_solve()


mv('ex-cat-plank', {'P0': cat_pose(0), 'P1': cat_pose(0.5), 'P2': cat_pose(1)},
   ('Vierfüßlerstand mit gehobenen Knien: Hände unter den Schultern (33 cm), Fußballen hüftbreit, Knie unter den '
    'Hüften 5 cm über dem Boden; Rücken flach, Hüfte 57 cm, Schultern 58 cm, Kopf in Verlängerung.',
    {'P0': 'Rücken flach, Arme gestreckt senkrecht, Knie 90°.',
     'P1': 'Die Wirbelsäule rundet sich, das Becken weicht um die Knie nach hinten.',
     'P2': 'Katzenbuckel: Rückenmitte 6 cm höher, Becken 18 cm und Schultern 31 cm weiter hinten (Knie 110°, '
           'Schulter 120° gebeugt), Kinn zur Brust; Knie weiter 5 cm über dem Boden; kurz halten, dann zurück.'},
    'Hände, Fußballen, Knie in der Luft, Arme gestreckt.',
    'Hände und Fußballen am Boden, Knie nie.'),
   [['P0', 'P1', s(0.6)], ['P1', 'P2', s(0.6)], ['P2', 'P2', s(0.6)], ['P2', 'P1', s(0.6)], ['P1', 'P0', s(0.6)]],
   {'cam': [-2.6, -0.20, 0.50], 'target': [0.0, -0.20, 0.33], 'lens': 35},
   props=[G.matte((0.0, -0.10), laengs='y')],
   soll={'P0': {'knieR': (90, 5), 'ellbogenR': (0, 3), 'schulterR': (None, 45, 58), 'becken': (None, 0, 57)},
         'P2': {'knieR': (110, 3), 'ellbogenR': (0, 3), 'schulterR': (None, 14, None), 'becken': (None, -18, None),
                'knieL': (110, 3)}})


# ---------- #2024 Dead Bug ----------
# Rückenlage wie ablauf_knee_flexion.supine (Kopf +y, Füße −y, Schultergelenke 9,5 cm hoch). Winkel als Erhebung
# über die Bodenlinie zu den Füßen hin (Beine) bzw. aus der Senkrechten zum Kopf hin (Arme).
def _limb(p, side, thigh_elev, knee):
    sx = 1 if side == 'L' else -1
    e, k = math.radians(thigh_elev), math.radians(thigh_elev - knee)
    p['thigh' + side] = dir_to('thigh' + side, [sx * 0.0, -math.cos(e), math.sin(e)])
    p['shin' + side] = dir_to('shin' + side, [0.0, -math.cos(k), math.sin(k)])
    f = math.radians(thigh_elev - knee + 81.5)                # Sprunggelenk 0°: Fuß rechtwinklig zum Schienbein
    p['foot' + side] = dir_to('foot' + side, [0.0, -math.cos(f), math.sin(f)])
    return p


def _arm_up(p, side, phi):
    sx = 1 if side == 'L' else -1
    r = math.radians(phi)
    d = [sx * 0.0, math.sin(r), math.cos(r)]
    for b in ('upperarm', 'forearm', 'hand'):
        p[b + side] = dir_to(b + side, d)
    return p


def deadbug_pose(f_r, f_l, leg_end=None, arm_end=None):
    """f_r: rechter Arm und linkes Bein strecken (0..1), f_l: linker Arm und rechtes Bein."""
    from ablauf_knee_flexion import supine
    e1 = DB_LEG if leg_end is None else leg_end
    a1 = DB_ARM if arm_end is None else arm_end
    p = supine(0)
    for arm, leg, f in (('R', 'L', f_r), ('L', 'R', f_l)):
        p = _arm_up(p, arm, a1 * f)
        p = _limb(p, leg, 90 + (e1 - 90) * f, 90 * (1 - f))
    return p


def db_solve():
    """Erhebung des Oberschenkels für Hüfte 10°, Armwinkel für die Hand 5 cm über dem Boden."""
    import messung
    lo, hi = 0.0, 40.0
    for _ in range(30):
        m = (lo + hi) / 2
        lo, hi = (m, hi) if messung.winkel(deadbug_pose(1, 0, m, 90), ROOT0)[0]['huefteL'] < 10 else (lo, m)
    e = (lo + hi) / 2
    lo, hi = 80.0, 110.0
    for _ in range(30):
        m = (lo + hi) / 2
        lo, hi = (m, hi) if messung.winkel(deadbug_pose(1, 0, e, m), ROOT0)[1]['griffR'][2] > 5 else (lo, m)
    return e, (lo + hi) / 2


DB_LEG, DB_ARM = 9.96, 94.23           # db_solve()


mv('ex-deadbug', {'S': deadbug_pose(0, 0), 'R1': deadbug_pose(0.5, 0), 'R2': deadbug_pose(1, 0),
                  'L1': deadbug_pose(0, 0.5), 'L2': deadbug_pose(0, 1)},
   ('Rückenlage auf der Matte, Lendenwirbelsäule flach am Boden; Arme gestreckt senkrecht (Hände 70 cm hoch), Hüfte und '
    'Knie 90° (Knie hüftbreit 55 cm hoch, Unterschenkel waagerecht).',
    {'S': 'Ausgangslage 90/90, Arme senkrecht.',
     'R2': 'Rechter Arm gestreckt über den Kopf, Hand 5 cm über dem Boden (Schulter 176°); linkes Bein gestreckt, '
           'Hüfte 10°, Sprunggelenk 24 cm hoch, 84 cm vor dem Becken; kurz halten, zurück.',
     'L2': 'Gespiegelt: linker Arm und rechtes Bein.'},
    'Rücken und Becken am Boden, die beiden anderen Gliedmaßen.',
    'Rücken, Becken und Kopf auf der Matte; Ferse und Hand berühren den Boden nicht.'),
   [['S', 'R1', 18], ['R1', 'R2', 18], ['R2', 'R2', 12], ['R2', 'R1', 12], ['R1', 'S', 12],
    ['S', 'L1', 18], ['L1', 'L2', 18], ['L2', 'L2', 12], ['L2', 'L1', 12], ['L1', 'S', 12]],
   {'cam': [-3.4, -0.30, 0.40], 'target': [0.0, -0.30, 0.28], 'lens': 36}, ground='floor',
   props=[G.matte((0.0, -0.40), laengs='y')],
   soll={'S': {'huefteL': (90, 3), 'knieL': (90, 3), 'huefteR': (90, 3), 'ellbogenR': (0, 3), 'griffR': (None, None, 70)},
         'R2': {'huefteL': (10, 3), 'knieL': (0, 3), 'huefteR': (90, 3), 'knieR': (90, 3), 'griffR': (None, None, 5)},
         'L2': {'huefteR': (10, 3), 'knieR': (0, 3), 'huefteL': (90, 3), 'griffL': (None, None, 5)}})


# ---------- #2025 Dragon Flag ----------
# Rücklings auf der Flachbank (Polster 44 cm), Schultergelenke 9,5 cm über dem Polster wie in der Rückenlage; der
# gestreckte Körper dreht starr um die Schultergelenke (theta über der Waagerechten), Kopf bleibt auf dem Polster.
# Hände greifen die Bank seitlich am Kopfende, Ellbogen zeigen nach oben.
DF_SH_Z = 0.44 + 0.095
DF_GRIP = (0.15, 0.385, 0.45)            # (x, y hinter den Schultern, z), Griff seitlich am Polsterende


def dragon(theta):
    from lib import tilt
    p = body((0.0, 0.0, 0.9), 0, head=theta)
    for side in 'LR':
        for b in ('thigh', 'shin'):
            p[b + side] = dir_to(b + side, [0.0, 0.0, -1.0])
        p['foot' + side] = dir_to('foot' + side, [0.0, -0.30, -1.0])        # Fußspitzen gestreckt
    p = dict(tilt(p, gx=-90 - theta), dx=0.0, dy=0.0, dz=0.0)
    sh = joint(p, 'upperarmR')
    p = dict(p, dy=-sh[1], dz=DF_SH_Z - sh[2])
    gx, gy, gz = DF_GRIP
    for side, sx in (('L', 1), ('R', -1)):
        p = arm_exact(p, side, [sx * gx, gy, gz], [sx * 0.3, -0.3, 1.0])
    return p


mv('ex-dragonflag', {'P%d' % i: dragon(th) for i, th in enumerate((90, 70, 50, 30, 10))},
   ('Rücklings auf der Flachbank, Hände greifen die Bank seitlich am Kopfende, Ellbogen 100° nach oben; Körper von den '
    'Schultern bis zu den Füßen gestreckt senkrecht (Sprunggelenke 136 cm über den Schultern), Fußspitzen gestreckt.',
    {'P0': 'Oben: Körper senkrecht, nur obere Schulterblätter und Kopf auf der Bank.',
     'P2': 'Der gerade Körper dreht langsam um die Schultern nach unten.',
     'P4': 'Unten: 10° über der Waagerechten, Sprunggelenke 24 cm über den Schultern, Becken 9 cm; kurz halten, '
           'dann gerade zurück nach oben.'},
    'Körper gerade (Hüfte und Knie 0°), Schultern auf der Bank, Hände.',
    'Schultern und Kopf auf dem Polster; das Becken legt sich nicht ab.'),
   [['P0', 'P1', 21], ['P1', 'P2', 21], ['P2', 'P3', 21], ['P3', 'P4', 21], ['P4', 'P4', 12],
    ['P4', 'P3', 12], ['P3', 'P2', 12], ['P2', 'P1', 12], ['P1', 'P0', 12]],
   {'cam': [-3.3, -0.55, 0.80], 'target': [0.0, -0.55, 1.0], 'lens': 38},
   props=G.flachbank(0.0, DF_GRIP[1] + 0.015 - 0.61),
   soll={'P0': {'huefteR': (0, 3), 'knieR': (0, 3), 'ellbogenR': (100, 4), 'knoechelR': (None, 0, 190)},
         'P4': {'huefteR': (0, 3), 'knieR': (0, 3), 'knoechelR': (None, 134, 77), 'becken': (None, 50, 62)}})


# ---------- #2026 Hohe Planke ----------
# Gerader Körper wie pike(alpha, 0) (Sprunggelenke 10 cm, Zehen aufgestellt), Hände flach genau unter den
# Schultergelenken (Handgelenk 5 cm hoch), Arme gestreckt: alpha so, dass die Schultern die Armlänge hoch liegen.
def plank_alpha(solve=False):
    """Beinwinkel, bei dem die Arme auf den flachen Händen (hands_flat) gerade gestreckt sind."""
    if not solve:
        return HP_ALPHA
    from lib import _blen
    L = _blen('upperarmR') + _blen('forearmR') - 2e-4
    lo, hi = 5.0, 40.0
    for _ in range(40):
        m = (lo + hi) / 2
        p = hands_flat(pike(m, 0))
        lo, hi = (m, hi) if math.dist(joint(p, 'upperarmR'), joint(p, 'handR')) < L else (lo, m)
    return hi


HP_ALPHA = 22.42                      # plank_alpha(True)


def hands_flat(p, sh_y=None):
    """Hände flach unter den Schultergelenken (33 cm), Finger nach vorn, Arme gestreckt."""
    from ablauf_carry import palm
    for side, sx in (('L', 1), ('R', -1)):
        S = joint(p, 'upperarm' + side)
        y = -S[1] if sh_y is None else sh_y
        q = palm(p, side, sx * 0.165, y + 0.04)
        off = joint(q, 'hand' + side)[1] - S[1]                # Handgelenk liegt hinter der Griffmitte
        p = palm(p, side, sx * 0.165, y + 0.04 + off)           # Handgelenk genau unter dem Schultergelenk
    return p


def knee_plank(solve=False):
    """Kniestütz unter denselben Schultern wie die Planke: Linie Knie–Hüfte–Schulter, Knie am Boden."""
    P = hands_flat(pike(HP_ALPHA, 0, head=90 - HP_ALPHA + 12))   # Blick 30 cm vor die Hände
    S = joint(P, 'upperarmR')
    a = HP_KNEE
    if solve:
        lo, hi = 40.0, 70.0
        for _ in range(40):
            a = (lo + hi) / 2
            lo, hi = (a, hi) if joint(kneel(a, a), 'upperarmR')[2] > S[2] else (lo, a)
    k = kneel(a, a, head=a + 12)
    k['dy'] += S[1] - joint(k, 'upperarmR')[1]
    return hands_flat(k, -S[1]), P


HP_KNEE = 54.6


def one_leg_back(k, P, side):
    """Aus dem Kniestütz ein Bein gestreckt auf den Platz der Planke (Zehen aufgestellt)."""
    from lib import fk
    f = fk(P, ROOT0)
    A_, T = f['shin' + side][1], f['foot' + side][1]
    q = dict(k)
    for _ in range(3):
        H = joint(q, 'thigh' + side)
        v = [A_[i] - H[i] for i in range(3)]
        q['thigh' + side] = dir_to('thigh' + side, v)
        q['shin' + side] = dir_to('shin' + side, v)
        q['foot' + side] = dir_to('foot' + side, [T[i] - A_[i] for i in range(3)])
    return q


_K, _P = knee_plank()
mv('ex-high-plank', {'K': _K, 'H': one_leg_back(_K, _P, 'R'), 'P': _P},
   ('Hoher Stütz: Hände flach 33 cm auseinander, Handgelenke genau unter den Schultergelenken, Arme gestreckt, '
    'Füße hüftbreit auf den Zehenballen (Sprunggelenke 10 cm).',
    {'K': 'Kniestütz unter denselben Schultern.',
     'H': 'Das rechte Bein streckt sich nach hinten auf die Zehen.',
     'P': 'Planke: Sprunggelenk 10 – Knie 26 – Hüfte 44 – Schulter 59 cm auf einer Linie, 22° zum Boden; halten.'},
    'Alles in der Planke: Körperlinie, Hände, Füße.',
    'Handflächen und Zehenballen am Boden (im Kniestütz auch die Knie).'),
   [['K', 'H', 12], ['H', 'P', 12], ['P', 'P', 120]],
   {'cam': [-2.8, -0.62, 0.40], 'target': [0.0, -0.62, 0.32], 'lens': 34},
   props=[G.matte((0.0, -0.60), laengs='y')],
   soll={'P': {'huefteR': (0, 4), 'knieR': (0, 3), 'knieL': (0, 3), 'ellbogenR': (0, 4),
          'schulterR': (None, None, 59), 'hueftR': (None, None, 44), 'knoechelR': (None, None, 10)}})


# ---------- #2027 Hollow Hold ----------
# Rückenlage (supine), Becken und Lende bleiben liegen; Brust, Hals und Kopf heben sich als Bogen (Brustkorb chest°
# gegen den Boden), Arme in Verlängerung des Brustkorbs, Beine gestreckt mit der Erhebung leg° über dem Boden.
def hollow(chest, leg, head_extra=25.0, arm=None):
    from ablauf_knee_flexion import supine
    p = supine(0)
    for b, a in (('chest', chest), ('upperchest', chest), ('neck', chest + head_extra * 0.5),
                 ('head', chest + head_extra)):
        r = math.radians(a)
        p[b] = dir_to(b, [0.0, math.cos(r), math.sin(r)])
    r = math.radians(chest if arm is None else arm)
    for side, sx in (('L', 1), ('R', -1)):
        for b in ('upperarm', 'forearm', 'hand'):
            p[b + side] = dir_to(b + side, [sx * 0.04, math.cos(r), math.sin(r)])
        e = math.radians(leg)
        for b in ('thigh', 'shin'):
            p[b + side] = dir_to(b + side, [sx * 0.005, -math.cos(e), math.sin(e)])
        f = math.radians(leg - 25)                                 # Fußspitzen gestreckt
        p['foot' + side] = dir_to('foot' + side, [0.0, -math.cos(f), math.sin(f)])
    return p


HH_LEG = 15.41                            # Hüfte 25° (gemessen gegen die angehobene Rumpflinie)
mv('ex-hollowhold', {'F': hollow(0, 0, 0, arm=-4), 'H': hollow(20, HH_LEG)},
   ('Rückenlage auf der Matte, Arme gestreckt über dem Kopf, Beine gestreckt und geschlossen.',
    {'F': 'Flach: Arme über dem Kopf am Boden, Beine am Boden.',
     'H': 'Hollow: Brustkorb 20° angehoben (Schultergelenke 8 cm höher), Arme in Verlängerung (Hände 39 cm hoch), '
          'Beine gestreckt mit Hüfte 25° (Sprunggelenke 32 cm, Fersen rund 30 cm), Fußspitzen gestreckt; Lende und '
          'Becken liegen; halten.'},
    'Alles; Lende und Becken am Boden.',
    'Becken und Lende auf der Matte, sonst nichts.'),
   [['F', 'H', 24], ['H', 'H', 120]],
   {'cam': [-3.4, -0.45, 0.30], 'target': [0.0, -0.45, 0.22], 'lens': 36}, ground='floor',
   props=[G.matte((0.0, -0.45), laengs='y')],
   soll={'H': {'huefteR': (25, 2), 'knieR': (0, 2), 'ellbogenR': (0, 3), 'schulterR': (None, None, 17.5),
               'griffR': (None, None, 39), 'becken': (None, None, 9.5)}})


# ---------- #2028 Negativ-Planke mit abwechselndem Bodenkontakt ----------
# Hoher Stütz, Fußrücken auf der Kuppe eines Gymnastikballs (Ø 65 cm): Sprunggelenke 70 cm, Füße gestreckt nach
# hinten; Arme gestreckt auf flachen Händen (Beinwinkel ip_alpha). Ein Bein senkt sich gestreckt seitlich neben den
# Ball, bis die Zehenspitze (Fuß in Verlängerung) 50 cm neben der Mitte den Boden antippt.
IP_ANK = 0.70
IP_FOOT = [0.0, 1.0, -0.2]
IP_BALL = (0.0, 0.06, 0.325)
IP_TOE_X = 0.505                      # Abspreizung 25°


def ip_alpha(solve=False):
    if not solve:
        return IP_ALPHA
    from lib import _blen
    L = _blen('upperarmR') + _blen('forearmR') - 2e-4
    lo, hi = -20.0, 10.0
    for _ in range(40):
        m = (lo + hi) / 2
        p = hands_flat(pike(m, 0, ank=IP_ANK, foot=IP_FOOT))
        lo, hi = (m, hi) if math.dist(joint(p, 'upperarmR'), joint(p, 'handR')) < L else (lo, m)
    return hi


IP_ALPHA = -3.54                      # ip_alpha(True)


def ip_base():
    p = hands_flat(pike(IP_ALPHA, 0, ank=IP_ANK, foot=IP_FOOT))
    return dict(p, BALLx=IP_BALL[0], BALLy=IP_BALL[1], BALLz=IP_BALL[2])


def ip_leg(p, side, f):
    """Bein side zu f (0 auf dem Ball, 1 Zehenspitze am Boden) auf einem Bogen seitlich nach unten."""
    from lib import _blen
    sx = 1 if side == 'L' else -1
    H = joint(p, 'thigh' + side)
    A0 = joint(p, 'foot' + side)
    d0 = _norm([A0[i] - H[i] for i in range(3)])
    L = _blen('thigh' + side) + _blen('shin' + side) + _blen('foot' + side)
    dx, dz = sx * IP_TOE_X - H[0], 0.046 - H[2]          # Zehengelenk 4,6 cm: Zehenspitze am Boden
    d1 = _norm([dx, math.sqrt(L * L - dx * dx - dz * dz), dz])
    d = _norm([d0[i] * (1 - f) + d1[i] * f for i in range(3)])
    q = dict(p)
    q['thigh' + side] = dir_to('thigh' + side, d)
    q['shin' + side] = dir_to('shin' + side, d)
    fd = _norm([IP_FOOT[i] * (1 - f) + d[i] * f for i in range(3)])     # Fuß streckt sich in die Beinlinie
    q['foot' + side] = dir_to('foot' + side, fd)
    return q


_IP = ip_base()
mv('ex-incline-plank-with-alternate-floor-touch',
   {'S': _IP, 'R1': ip_leg(_IP, 'R', 0.5), 'R2': ip_leg(_IP, 'R', 1), 'L1': ip_leg(_IP, 'L', 0.5),
    'L2': ip_leg(_IP, 'L', 1)},
   ('Hoher Stütz mit den Fußrücken auf der Kuppe eines Gymnastikballs (Ø 65 cm): Hände flach unter den Schultern, '
    'Arme gestreckt, Sprunggelenke 70 cm, Hüfte 66 cm, Schultern 59 cm.',
    {'S': 'Beide Füße auf dem Ball, Körper gerade.',
     'R2': 'Rechtes Bein gestreckt seitlich neben den Ball gesenkt (Abspreizung 25°, Hüfte 55° gebeugt), die '
           'Zehenspitze tippt 50 cm rechts der Mitte auf den Boden; zurück auf den Ball.',
     'L2': 'Gespiegelt mit dem linken Bein.'},
    'Rumpf, Arme, Ball, das andere Bein.',
    'Hände am Boden, Fuß auf dem Ball; die Zehen berühren den Boden nur kurz.'),
   [['S', 'R1', 12], ['R1', 'R2', 12], ['R2', 'R1', 12], ['R1', 'S', 12],
    ['S', 'L1', 12], ['L1', 'L2', 12], ['L2', 'L1', 12], ['L1', 'S', 12]],
   {'cam': [-0.6, 1.6, 2.40], 'target': [0.0, -0.55, 0.20], 'lens': 30},
   props=[G.matte((0.0, -0.90), laengs='y'), {'t': 'ball', 'r': 0.325, 'pt': 'BALL', 'color': '#3B4A6B'}],
   soll={'S': {'ellbogenR': (0, 4), 'schulterR': (None, None, 59), 'hueftR': (None, None, 66),
               'knoechelR': (None, None, 70)},
         'R2': {'abduktionR': (25, 2), 'huefteR': (55, 3), 'knieR': (0, 2), 'zehenR': (-50.5, None, 4.6)},
         'L2': {'abduktionL': (25, 2), 'zehenL': (50.5, None, 4.6)}})


# ---------- #2029 L-Sit mit Fußstütze ----------
# Langsitz, Rumpf senkrecht, Beine gestreckt geschlossen, Fersen am Boden (Sprunggelenke 7,5 cm). Mit flachen Händen
# reichen die gestreckten Arme des Modells nicht unter das Gesäß (Schultergelenke im Sitz 61 cm, Arm bis zum Handgelenk
# 54 cm): die Hände stützen auf niedrigen Griffen (Griffmitte 6 cm), dann hebt das Strecken der Arme das Becken 6 cm.
LS_SIT = 0.10
LS_LIFT = 0.06
LS_ANK = 0.075
LS_HX = 0.19


def lsit_support(lift, legs_ank=LS_ANK, lean=0.0, legs=None, foot=(0.0, -0.45, 0.89)):
    """Becken lift über dem Sitz; Beine gestreckt zu den Fersen am Boden (bzw. Erhebung legs über der Waagerechten)."""
    hip = (0.0, 0.0, LS_SIT + lift)
    p = body(hip, lean, head=lean)
    for side, sx in (('L', 1), ('R', -1)):
        h = joint(p, 'thigh' + side)
        if legs is None:
            dz = legs_ank - h[2]
            v = [sx * 0.045 - h[0], -math.sqrt(LEG * LEG - dz * dz), dz]
        else:
            e = math.radians(legs)
            v = [sx * 0.045 - h[0], -LEG * math.cos(e), LEG * math.sin(e)]
        p['thigh' + side] = dir_to('thigh' + side, v)
        p['shin' + side] = dir_to('shin' + side, v)
        p['foot' + side] = dir_to('foot' + side, list(foot))       # Standard: Fußspitzen locker nach oben
    return p


def ls_grip_z():
    """Griffhöhe, bei der die Arme mit gehobenem Becken genau gestreckt senkrecht sind."""
    p = lsit_support(LS_LIFT)
    S = joint(p, 'upperarmR')
    return S[2] - math.sqrt((_arm_len('R') - 1e-4) ** 2 - (LS_HX - abs(S[0])) ** 2)


def lsit_arms(p, gz):
    S = joint(p, 'upperarmR')
    for side, sx in (('L', 1), ('R', -1)):
        p = arm_exact(p, side, [sx * LS_HX, S[1], gz], [sx * 0.2, 1.0, 0.0])
    return p


LS_GZ = 0.0608                       # ls_grip_z()
_LS_S = lsit_arms(lsit_support(0.0), LS_GZ)
mv('ex-l-sit-foot-supported', {'S': _LS_S, 'U': lsit_arms(lsit_support(LS_LIFT), LS_GZ)},
   ('Langsitz am Boden, Beine gestreckt und geschlossen, Fersen am Boden; Hände auf niedrigen Stützgriffen (Griffmitte '
    '6 cm) neben den Hüften, Finger nach vorn.',
    {'S': 'Sitz: Gesäß am Boden, Ellbogen gebeugt.',
     'U': 'Arme gestreckt senkrecht, Schultern tief, Becken 6 cm gehoben zwischen den Händen, Beine gestreckt leicht '
          'abfallend (Hüfte 85°), Fersen tragen mit; Rumpf senkrecht; halten, dann absetzen.'},
    'Arme, Beine, Rumpf senkrecht.',
    'Fersen am Boden, Hände auf den Griffen.'),
   [['S', 'U', 24], ['U', 'U', 96], ['U', 'S', 24]],
   {'cam': [-2.6, -0.35, 0.40], 'target': [0.0, -0.35, 0.33], 'lens': 36}, ground='floor',
   props=[G.matte((0.0, -0.40), laengs='y')] + G.stuetzgriffe(LS_HX, joint(_LS_S, 'upperarmR')[1], LS_GZ),
   soll={'U': {'ellbogenR': (0, 3), 'ellbogenL': (0, 5), 'huefteR': (85, 2), 'knieR': (0, 2), 'rumpf': (0, 2),
               'becken': (None, None, 16)},
         'S': {'becken': (None, None, 10)}})


# ---------- #2030 L-Sit auf Parallettes ----------
# Holme 30 cm hoch, 45 cm auseinander (Mitte x ±22,5 cm), Neutralgriff; Griffmitte in der Holmmitte. Rumpf senkrecht,
# Arme gestreckt senkrecht unter den Schultern, Beine waagerecht (Hüfte 90°), Fußspitzen gestreckt.
PL_TOP = 0.30
PL_X = 0.225
PL_GZ = PL_TOP - 0.0175


def pl_lift(solve=False):
    """Hub des Beckens über den Sitz, bei dem die Arme gestreckt senkrecht auf die Holme reichen."""
    if not solve:
        return PL_LIFT
    S = joint(lsit_support(0.0, legs=0), 'upperarmR')
    return PL_GZ + math.sqrt((_arm_len('R') - 1e-4) ** 2 - (PL_X - abs(S[0])) ** 2) - S[2]


PL_LIFT = 0.2792                        # pl_lift(True)


def pl_arms(p):
    S = joint(p, 'upperarmR')
    for side, sx in (('L', 1), ('R', -1)):
        p = arm_exact(p, side, [sx * PL_X, S[1], PL_GZ], [sx * 0.3, 1.0, 0.0])
    return p


_PL_S = pl_arms(lsit_support(0.0))
mv('ex-lsit', {'S': _PL_S, 'U': pl_arms(lsit_support(PL_LIFT, legs=0, foot=(0.0, -1.0, 0.05)))},
   ('Sitz am Boden zwischen zwei niedrigen Parallettes (Holme 30 cm hoch, 45 cm auseinander), Hände im Neutralgriff '
    'auf den Holmen neben den Hüften.',
    {'S': 'Sitz: Gesäß am Boden, Beine gestreckt am Boden, Ellbogen gebeugt.',
     'U': 'L-Sit: Arme gestreckt senkrecht, Schultern tief, Rumpf senkrecht, Becken 28 cm gehoben zwischen den Händen '
          '(Hüftgelenke 38 cm), Beine gestreckt waagerecht nach vorn (Hüfte 90°), Fußspitzen gestreckt; halten.'},
    'Alles; die Beine sinken nicht.',
    'Nur die Hände auf den Holmen.'),
   [['S', 'U', 24], ['U', 'U', 120]],
   {'cam': [-2.8, -0.35, 0.60], 'target': [0.0, -0.35, 0.50], 'lens': 34}, ground='none',
   props=G.parallettes(PL_X, joint(_PL_S, 'upperarmR')[1], PL_TOP),
   soll={'U': {'ellbogenR': (0, 3), 'ellbogenL': (0, 6), 'huefteR': (90, 2), 'knieR': (0, 2), 'rumpf': (0, 2),
               'becken': (None, None, 38), 'knoechelR': (None, None, 38)},
         'S': {'becken': (None, None, 10)}})


# ---------- #2031 Plank Jacks ----------
# Hohe Planke wie #2026; die Füße springen 3 cm hoch zwischen geschlossen (Sprunggelenke 9 cm auseinander) und
# Abspreizung 20° (Sprunggelenke 71 cm auseinander). Schultern und Hände bleiben stehen; in der Luft dreht der gerade
# Körper um die Schultern (Becken 2 cm höher).
PJ_CLOSED, PJ_OPEN = 0.045, 0.355


def jack(ax, ank=PK_ANK, solve_alpha=None):
    from lib import _blen
    L = _blen('upperarmR') + _blen('forearmR') - 2e-4
    alpha = solve_alpha
    if alpha is None:
        lo, hi = 5.0, 40.0
        for _ in range(30):
            alpha = (lo + hi) / 2
            p = hands_flat(pike(alpha, 0, head=90 - alpha + 12, ank=ank, ax=ax))
            lo, hi = (alpha, hi) if math.dist(joint(p, 'upperarmR'), joint(p, 'handR')) < L else (lo, alpha)
        alpha = hi
    p = pike(alpha, 0, head=90 - alpha + 12, ank=ank, ax=ax)
    p['dy'] += PJ_SH_Y - joint(p, 'upperarmR')[1]
    return hands_flat(p)


PJ_SH_Y = joint(hands_flat(pike(HP_ALPHA, 0)), 'upperarmR')[1]


mv('ex-plank-jacks', {'C': jack(PJ_CLOSED), 'J': jack((PJ_CLOSED + PJ_OPEN) / 2, PK_ANK + 0.03), 'O': jack(PJ_OPEN)},
   ('Hoher Stütz: Hände flach unter den Schultern, Arme gestreckt, Füße geschlossen auf den Zehenballen, Körper gerade '
    '(22° zum Boden, Becken 44 cm).',
    {'C': 'Füße geschlossen.',
     'J': 'Beide Füße in der Luft (3 cm), Becken 1 cm höher.',
     'O': 'Landung auf den Ballen mit 20° Abspreizung je Bein, Sprunggelenke 71 cm auseinander; zurück springen.'},
    'Hände, Schultern, Rumpflinie.',
    'Hände am Boden; Füße nur bei der Landung.'),
   [['C', 'J', 5], ['J', 'O', 5], ['O', 'J', 5], ['J', 'C', 5]] * 7,
   {'cam': [-1.6, 1.9, 1.20], 'target': [0.0, -0.55, 0.30], 'lens': 32},
   props=[G.matte((0.0, -0.60), laengs='y')],
   soll={'C': {'fussabstand': (9, 2), 'ellbogenR': (0, 4), 'becken': (None, None, 44)},
         'O': {'abduktionR': (20, 2), 'abduktionL': (20, 2.5), 'fussabstand': (71, 2), 'becken': (None, None, 44)},
         'J': {'becken': (None, None, 45)}})


# ---------- #2032 Unterarmstütz mit Armheben ----------
# Unterarmstütz: Ellbogengelenke 6 cm über dem Boden genau unter den Schultern (Oberarm senkrecht), Unterarme flach
# nach vorn, Hände als lockere Faust; Körper gerade von den Sprunggelenken (10 cm, Füße ax auseinander) zu den Schultern.
FP_EZ = 0.06


def forearm_plank_alpha(ax):
    from lib import _blen
    want = FP_EZ + _blen('upperarmR')
    lo, hi = 0.0, 30.0
    for _ in range(40):
        m = (lo + hi) / 2
        lo, hi = (m, hi) if joint(pike(m, 0, ax=ax), 'upperarmR')[2] < want else (lo, m)
    return (lo + hi) / 2


def forearms(p, sides='LR'):
    for side in sides:
        sx = 1 if side == 'L' else -1
        p['upperarm' + side] = dir_to('upperarm' + side, [0.0, 0.0, -1.0])
        p['forearm' + side] = dir_to('forearm' + side, [-sx * 0.12, -1.0, 0.0])
        p['hand' + side] = dir_to('hand' + side, [-sx * 0.12, -1.0, -0.12])
    return p


def shift_support(p, base, dx, keep_arms='LR'):
    """Rumpf um dx seitlich verschoben; Füße (Sprunggelenke) und Ellbogen der Arme keep_arms bleiben am Platz."""
    from lib import fk
    f0 = fk(base, ROOT0)
    q = dict(p, dx=p['dx'] + dx)
    for side in 'LR':
        H = joint(q, 'thigh' + side)
        A_ = f0['shin' + side][1]
        v = [A_[i] - H[i] for i in range(3)]
        q['thigh' + side] = dir_to('thigh' + side, v)
        q['shin' + side] = dir_to('shin' + side, v)
    for side in keep_arms:
        S = joint(q, 'upperarm' + side)
        E = f0['forearm' + side][0]
        q['upperarm' + side] = dir_to('upperarm' + side, [E[i] - S[i] for i in range(3)])
    return q


PR_AX = 0.15                             # Füße 30 cm auseinander
PR_ALPHA = 11.98                         # forearm_plank_alpha(PR_AX)


def reach_arm(p, side, f):
    """Arm side vom Unterarm am Boden (f 0) gestreckt waagerecht nach vorn (f 1)."""
    sx = 1 if side == 'L' else -1
    q = dict(p)
    if f >= 1:
        for b in ('upperarm', 'forearm', 'hand'):
            q[b + side] = dir_to(b + side, [0.0, -1.0, 0.0])
    else:
        q['upperarm' + side] = dir_to('upperarm' + side, [0.0, -0.75, -0.66])
        q['forearm' + side] = dir_to('forearm' + side, [-sx * 0.05, -1.0, 0.12])
        q['hand' + side] = dir_to('hand' + side, [-sx * 0.05, -1.0, 0.05])
    return q


def plank_reach():
    S = forearms(pike(PR_ALPHA, 0, ax=PR_AX, head=90 - PR_ALPHA + 25))
    out = {'S': S}
    for side, other, dx in (('R', 'L', 0.03), ('L', 'R', -0.03)):
        W = shift_support(S, S, dx)
        out['W' + side] = W
        out[side + '1'] = reach_arm(shift_support(S, S, dx, keep_arms=other), side, 0.5)
        out[side + '2'] = reach_arm(W, side, 1)
    return out


mv('ex-plank-reach', plank_reach(),
   ('Unterarmstütz auf der Matte: Ellbogen unter den Schultern (33 cm), Schultern 35 cm hoch, Körper gerade 12° zum '
    'Boden (Becken 29 cm), Füße auf den Zehenballen 30 cm auseinander, Blick zum Boden.',
    {'S': 'Unterarmstütz.',
     'WR': 'Schwerpunkt 3 cm nach links.',
     'R2': 'Rechter Arm gestreckt waagerecht nach vorn (Schulter 168°), Hand 35 cm hoch, 61 cm vor der Schulter; '
           'halten, ablegen.',
     'L2': 'Gespiegelt: Schwerpunkt nach rechts, linker Arm vor.'},
    'Becken waagerecht ohne Drehung, Körperlinie, Füße.',
    'Füße und der stützende Unterarm am Boden.'),
   [['S', 'WR', 12], ['WR', 'R1', 12], ['R1', 'R2', 12], ['R2', 'R2', 24], ['R2', 'WR', 6], ['WR', 'S', 6],
    ['S', 'WL', 12], ['WL', 'L1', 12], ['L1', 'L2', 12], ['L2', 'L2', 24], ['L2', 'WL', 6], ['WL', 'S', 6]],
   {'cam': [-1.9, -2.9, 0.80], 'target': [0.0, -0.75, 0.25], 'lens': 32},
   props=[G.matte((0.0, -0.70), laengs='y')],
   soll={'S': {'ellbogenR': (90, 3), 'schulterR': (None, None, 35), 'becken': (None, None, 29),
               'fussabstand': (30, 2)},
         'R2': {'ellbogenR': (0, 3), 'griffR': (None, None, 35), 'ellbogenL': (90, 6)},
         'L2': {'ellbogenL': (0, 3), 'griffL': (None, None, 35)}})


# ---------- #2033 Plank mit Wechsel in den Liegestütz ----------
# Füße fest (30 cm auseinander). Unterarmstütz (forearms, PR_ALPHA) ↔ hoher Stütz (hands_flat, UE_HIGH). Dazwischen
# stützt ein Arm gestreckt auf der Hand, der andere noch auf dem Unterarm: der Brustkorb rollt um die Längsachse
# (tilt um y nur für Brust, Hals, Kopf, Schlüsselbeine; Lende halb, Becken nicht).
def high_alpha(ax):
    from lib import _blen
    L = _blen('upperarmR') + _blen('forearmR') - 2e-4
    lo, hi = 5.0, 40.0
    for _ in range(40):
        m = (lo + hi) / 2
        p = hands_flat(pike(m, 0, ax=ax))
        lo, hi = (m, hi) if math.dist(joint(p, 'upperarmR'), joint(p, 'handR')) < L else (lo, m)
    return hi


UE_HIGH = 22.42                          # high_alpha(PR_AX)


def roll_chest(p, rho):
    from lib import tilt
    t = tilt(p, gy=rho)
    th = tilt(p, gy=rho / 2)
    q = dict(p)
    for b in ('chest', 'upperchest', 'neck', 'head', 'clavL', 'clavR'):
        q[b] = t[b]
    q['spine'] = th['spine']
    return q


def ue_ends():
    from lib import fk
    F = forearms(pike(PR_ALPHA, 0, ax=PR_AX, head=90 - PR_ALPHA + 25))
    H = hands_flat(pike(UE_HIGH, 0, ax=PR_AX, head=90 - UE_HIGH + 15))
    fF, fH = fk(F, ROOT0), fk(H, ROOT0)
    elbows = {s: fF['forearm' + s][0] for s in 'LR'}
    grips = {s: [fH['handR' if s == 'R' else 'handL'][0][i] + 0.45 * (fH['hand' + s][1][i] - fH['hand' + s][0][i])
                 for i in range(3)] for s in 'LR'}
    return F, H, elbows, grips


def ue_mid(up, solve=False, x0=None):
    """Arm up gestreckt auf der Hand, der andere auf dem Unterarm."""
    from lib import _blen
    F, H, elbows, grips = ue_ends()
    down = 'L' if up == 'R' else 'R'
    sgn = 1 if up == 'R' else -1
    L = _blen('upperarm' + up) + _blen('forearm' + up) - 2e-4

    def build(alpha, rho):
        p = roll_chest(pike(alpha, 0, ax=PR_AX, head=90 - alpha + 20), sgn * rho)
        return p

    def res(x):
        p = build(*x)
        S_up, S_dn = joint(p, 'upperarm' + up), joint(p, 'upperarm' + down)
        W = H_wrist[up]
        return [math.dist(S_up, W) - L, math.dist(S_dn, elbows[down]) - _blen('upperarm' + down)]
    from lib import fk
    fH = fk(H, ROOT0)
    H_wrist = {s: fH['hand' + s][0] for s in 'LR'}
    x = list(x0 or UE_MID[up])
    if solve:
        for _ in range(25):
            r = res(x)
            J = []
            for j in range(2):
                xx = list(x)
                xx[j] += 0.01
                rr = res(xx)
                J.append([(rr[i] - r[i]) / 0.01 for i in range(2)])
            det = J[0][0] * J[1][1] - J[1][0] * J[0][1]
            dx0 = (-r[0] * J[1][1] + r[1] * J[1][0]) / det
            dx1 = (-r[1] * J[0][0] + r[0] * J[0][1]) / det
            x = [x[0] + dx0, x[1] + dx1]
    p = build(*x)
    S_dn = joint(p, 'upperarm' + down)
    p['upperarm' + down] = dir_to('upperarm' + down, [elbows[down][i] - S_dn[i] for i in range(3)])
    sx = 1 if down == 'L' else -1
    p['forearm' + down] = dir_to('forearm' + down, [-sx * 0.12, -1.0, 0.0])
    p['hand' + down] = dir_to('hand' + down, [-sx * 0.12, -1.0, -0.12])
    from ablauf_carry import palm
    sxu = 1 if up == 'L' else -1
    p = palm(p, up, sxu * 0.165, -grips[up][1] + 0.04)
    return p, x


UE_MID = {'R': (17.50, 43.57), 'L': (17.48, 44.36)}      # ue_mid(Seite, True)


_UE_F, _UE_H, _, _ = ue_ends()
_UE_R, _UE_L = ue_mid('R')[0], ue_mid('L')[0]
mv('ex-plank-to-elbow-extension', {'F': _UE_F, 'R': _UE_R, 'H': _UE_H, 'L': _UE_L},
   ('Unterarmstütz auf der Matte: Ellbogen unter den Schultern, Schultern 35 cm, Füße 30 cm auseinander auf den '
    'Zehenballen.',
    {'F': 'Unterarmstütz (Becken 29 cm).',
     'R': 'Rechte Hand flach unter dem rechten Schultergelenk, Arm gestreckt, rechte Schulter 59 cm, linke noch 35 cm '
          '(Brustkorb rollt, Becken bleibt waagerecht).',
     'H': 'Hoher Stütz: Schultern 59 cm, Hüfte 44 cm; kurz halten, dann rechts zuerst zurück auf die Unterarme.',
     'L': 'Gespiegelt: links oben, rechts auf dem Unterarm (auch Zwischenstand beim Zurückgehen).'},
    'Becken (dreht höchstens 1°), Füße, Körperlinie.',
    'Füße am Boden, Unterarme bzw. Hände.'),
   [['F', 'R', 14], ['R', 'H', 14], ['H', 'H', 10], ['H', 'L', 14], ['L', 'F', 14], ['F', 'F', 6],
    ['F', 'L', 14], ['L', 'H', 14], ['H', 'H', 10], ['H', 'R', 14], ['R', 'F', 14], ['F', 'F', 6]],
   {'cam': [-1.9, -2.9, 0.60], 'target': [0.0, -0.75, 0.30], 'lens': 32},
   props=[G.matte((0.0, -0.70), laengs='y')],
   soll={'F': {'ellbogenR': (90, 3), 'schulterR': (None, None, 35), 'becken': (None, None, 29)},
         'R': {'ellbogenR': (0, 4), 'schulterR': (None, None, 59), 'schulterL': (None, None, 35),
               'becken_quer': (0, 5)},
         'H': {'ellbogenR': (0, 4), 'schulterR': (None, None, 59), 'becken': (None, None, 44)},
         'L': {'ellbogenL': (0, 4), 'schulterL': (None, None, 59), 'schulterR': (None, None, 35)}})


# ---------- #2034 Unterarmstütz mit Beinheben im Wechsel ----------
LL_AX = 0.09                             # Füße hüftbreit


def leg_lift(p, side, deg):
    """Gestrecktes Bein starr um das Hüftgelenk deg Grad über die Körperlinie heben (Fuß dreht mit)."""
    from lib import fk
    f = fk(p, ROOT0)
    q = dict(p)
    for b in ('thigh', 'shin', 'foot'):
        h, t = f[b + side]
        v = [t[i] - h[i] for i in range(3)]
        q[b + side] = dir_to(b + side, _rot_back(v, -deg))
    return q


def ll_base():
    a = LL_ALPHA
    return forearms(pike(a, 0, ax=LL_AX, head=90 - a + 25))


LL_ALPHA = 11.98                         # forearm_plank_alpha(LL_AX)


_LL = ll_base()
mv('ex-plank-with-alternating-leg-lift',
   {'S': _LL, 'R': leg_lift(_LL, 'R', 10), 'L': leg_lift(_LL, 'L', 10)},
   ('Unterarmstütz auf der Matte: Ellbogen unter den Schultern, Schultern 35 cm, Becken 29 cm, Füße hüftbreit auf den '
    'Zehenballen, Körper gerade.',
    {'S': 'Unterarmstütz.',
     'R': 'Rechtes Bein gestreckt 10° über die Körperlinie gehoben, Zehen 15 cm hoch, Fußspitze nach unten; halten, '
          'ablegen.',
     'L': 'Gespiegelt mit dem linken Bein.'},
    'Becken waagerecht ohne Drehung, Rumpf, Arme, Standbein.',
    'Unterarme und Fußballen des Standbeins am Boden.'),
   [['S', 'R', 17], ['R', 'R', 19], ['R', 'S', 12], ['S', 'L', 17], ['L', 'L', 19], ['L', 'S', 12]],
   {'cam': [-2.8, -0.65, 0.30], 'target': [0.0, -0.65, 0.25], 'lens': 34},
   props=[G.matte((0.0, -0.70), laengs='y')],
   soll={'S': {'ellbogenR': (90, 3), 'schulterR': (None, None, 35), 'becken': (None, None, 29)},
         'R': {'knieR': (0, 2), 'zehenR': (None, None, 16.5), 'knoechelL': (None, None, 10), 'becken_quer': (0, 2)},
         'L': {'knieL': (0, 2), 'zehenL': (None, None, 16.5), 'knoechelR': (None, None, 10)}})


# ---------- #2035 Unterarmstütz ----------
# Halten wie ll_base (Füße hüftbreit). Einnehmen aus der Bauchlage mit aufgestellten Unterarmen: Beine liegen
# waagerecht (Becken 11 cm, Hüfte überstreckt), Oberarme senkrecht; die Ellbogen liegen an derselben Stelle wie im
# Stütz, die Fußspitzen rollen beim Anheben 4 cm vor.
def prone_on_forearms(solve=False):
    from lib import _blen
    h = PL_PRONE_H
    if solve:
        want = FP_EZ + _blen('upperarmR')
        lo, hi = -70.0, 0.0
        for _ in range(40):
            h = (lo + hi) / 2
            lo, hi = (lo, h) if joint(pike(0, h, ax=LL_AX), 'upperarmR')[2] < want else (h, hi)
        return h
    p = forearms(pike(0, h, ax=LL_AX, head=90 + h + 25))
    p['dy'] += joint(ll_base(), 'upperarmR')[1] - joint(p, 'upperarmR')[1]
    return p


PL_PRONE_H = -33.33                      # prone_on_forearms(True)


mv('ex-plank', {'B': prone_on_forearms(), 'P': ll_base()},
   ('Unterarmstütz auf der Matte: Unterarme parallel nach vorn, Ellbogen senkrecht unter den Schultergelenken (33 cm '
    'auseinander), Füße hüftbreit auf den Zehenballen.',
    {'B': 'Bauchlage mit aufgestellten Unterarmen, Becken 11 cm.',
     'P': 'Brett: Sprunggelenk 10 – Hüfte 29 – Schulter 35 cm auf einer Geraden, 12° zum Boden, Knie und Hüfte '
          'gestreckt, Kopf in Verlängerung; halten.'},
    'Alles.',
    'Unterarme und Zehenballen auf der Matte.'),
   [['B', 'P', 24], ['P', 'P', 120]],
   {'cam': [-3.0, -0.65, 0.30], 'target': [0.0, -0.65, 0.25], 'lens': 34},
   props=[G.matte((0.0, -0.70), laengs='y')],
   soll={'P': {'ellbogenR': (90, 3), 'schulterR': (None, None, 35), 'becken': (None, None, 29),
               'knoechelR': (None, None, 10), 'knieR': (0, 2), 'fussabstand': (18, 2)},
         'B': {'becken': (None, None, 11)}})


# ---------- #2036 Reverse Plank ----------
# Fersen als Drehpunkt (Sprunggelenke 7 cm, geschlossen); Beine gestreckt. Halten: Sprunggelenk – Hüfte – Schulter
# gerade mit 22° steigend, Arme gestreckt, Handgelenke senkrecht unter den Schultern, Finger zu den Füßen. Start:
# Langsitz (Hüftgelenke 10 cm) mit denselben Händen, Rumpf so weit zurückgelehnt, dass die Arme gestreckt bleiben.
RP_ANK = 0.075
RP_AX = 0.045


def rp_body(hip_z, lean, foot_up):
    """Hüfte hip_z hoch auf dem Kreis um die Sprunggelenke (bei y 0), Rumpf lean Grad zurück."""
    dz = hip_z - RP_ANK
    hy = math.sqrt(LEG * LEG - dz * dz)
    p = body((0.0, hy, hip_z), -lean, head=-lean + 15)
    for side, sx in (('L', 1), ('R', -1)):
        h = joint(p, 'thigh' + side)
        v = [sx * RP_AX - h[0], -h[1], RP_ANK - h[2]]
        p['thigh' + side] = dir_to('thigh' + side, v)
        p['shin' + side] = dir_to('shin' + side, v)
        e = math.radians(foot_up)
        p['foot' + side] = dir_to('foot' + side, [0.0, -math.cos(e), math.sin(e)])
    return p


def rp_hold_lean(solve=False):
    """Rumpf in der Verlängerung der Beine (Hüfte gemessen 0°), Hüftgelenke so hoch, dass die Arme gestreckt senkrecht
    auf die Hände reichen."""
    if not solve:
        return RP_HOLD
    from lib import _blen
    L = _blen('upperarmR') + _blen('forearmR') - 2e-4

    def lean_for(z):                                       # Rumpf in Verlängerung der Beine
        return 90 - math.degrees(math.asin((z - RP_ANK) / LEG))
    lo, hi = 0.25, 0.50
    for _ in range(30):
        z = (lo + hi) / 2
        S = joint(rp_body(z, lean_for(z), 28), 'upperarmR')
        lo, hi = (z, hi) if S[2] - 0.051 < L else (lo, z)
    return z, lean_for(z)


RP_HOLD = (0.3679, 69.82)                # rp_hold_lean(True)


def reverse_plank():
    from lib import _blen, fk
    L = _blen('upperarmR') + _blen('forearmR') - 2e-4
    z, lean = rp_hold_lean()
    H = hands_flat(rp_body(z, lean, 28))
    f = fk(H, ROOT0)
    W = f['handR'][0]
    grips = {s: -(f['hand' + s][0][1] + 0.45 * (f['hand' + s][1][1] - f['hand' + s][0][1])) for s in 'LR'}
    lo, hi = 10.0, 60.0
    for _ in range(30):
        m = (lo + hi) / 2
        S = joint(rp_body(0.10, m, 60), 'upperarmR')
        lo, hi = (m, hi) if math.dist(S, W) > L else (lo, m)
    from ablauf_carry import palm
    Sp = rp_body(0.10, (lo + hi) / 2, 60)
    for side, sx in (('L', 1), ('R', -1)):
        Sp = palm(Sp, side, sx * 0.165, grips[side] + 0.04)
    return Sp, H, (lo + hi) / 2


_RP_S, _RP_H, _ = reverse_plank()
mv('ex-reverse-plank', {'S': _RP_S, 'H': _RP_H},
   ('Langsitz auf der Matte, Beine gestreckt und geschlossen, Fersen am Boden; Hände flach hinter dem Gesäß, '
    'schulterbreit, Finger zu den Füßen, Arme gestreckt, Rumpf 30° zurückgelehnt.',
    {'S': 'Sitz: Gesäß am Boden, Hüfte 60° gebeugt.',
     'H': 'Brett rücklings: Sprunggelenk 7 – Hüfte 36 – Schulter 59 cm auf einer Geraden (21° steigend), '
          'Schultern senkrecht über den Händen, Fußspitzen 40° gestreckt, Blick schräg nach oben; halten, absetzen.'},
    'Fersen, Hände, gestreckte Arme.',
    'Fersen und Hände am Boden.'),
   [['S', 'H', 29], ['H', 'H', 91], ['H', 'S', 24]],
   {'cam': [-2.8, 0.65, 0.40], 'target': [0.0, 0.65, 0.32], 'lens': 34},
   ground='floor', props=[G.matte((0.0, 0.70), laengs='y')],
   soll={'S': {'huefteR': (60, 3), 'rumpf': (-30, 2), 'ellbogenR': (0, 4), 'hueftR': (None, None, 9.5)},
         'H': {'huefteR': (6, 3), 'knieR': (0, 2), 'ellbogenR': (0, 6), 'ellbogenL': (0, 6),
               'hueftR': (None, None, 36), 'schulterR': (None, None, 59)}})


# ---------- #2037 Einarmiger Plank mit Rudern ----------
# Hoher Stütz auf der linken flachen Hand (Arm gestreckt), Füße 60 cm auseinander; rechte Hand am Henkel einer
# 16-kg-Kettlebell senkrecht unter der rechten Schulter (Kugel am Boden, Griffmitte 21 cm über der Kugelmitte).
SR_AX = 0.30


def sr_alpha(solve=False):
    if not solve:
        return SR_ALPHA
    from lib import _blen
    L = _blen('upperarmL') + _blen('forearmL') - 2e-4
    lo, hi = 5.0, 40.0
    for _ in range(40):
        m = (lo + hi) / 2
        p = hands_flat(pike(m, 0, ax=SR_AX))
        lo, hi = (m, hi) if math.dist(joint(p, 'upperarmL'), joint(p, 'handL')) < L else (lo, m)
    return hi


SR_ALPHA = 22.50                         # sr_alpha(True)


def sr_pose(grip_back, grip_z, pole):
    from ablauf_carry import KF_DROP
    a = sr_alpha()
    p = hands_flat(pike(a, 0, ax=SR_AX, head=90 - a + 12))
    S = joint(p, 'upperarmR')
    g = [S[0] - 0.02, S[1] + grip_back, grip_z]
    p = arm_exact(p, 'R', g, pole)
    return dict(p, KBRx=g[0], KBRy=g[1], KBRz=grip_z - KF_DROP)


def single_arm_row():
    from ablauf_carry import KB_COLOR, kb_rack_props
    poses = {'S': sr_pose(0.0, 0.315, [-0.3, 1.0, 0.3]), 'M': sr_pose(0.20, 0.40, [-0.25, 0.8, 0.7]),
             'T': sr_pose(0.37, 0.47, [-0.2, 0.6, 1.0])}
    return poses, kb_rack_props('R', KB_COLOR)


_SR, _SR_PROPS = single_arm_row()
mv('ex-single-arm-plank-to-row', _SR,
   ('Hoher Stütz: linke Hand flach unter der linken Schulter, Arm gestreckt (Schultergelenke 59 cm), Füße 60 cm '
    'auseinander; rechte Hand am Henkel einer 16-kg-Kettlebell senkrecht unter der rechten Schulter (Griffmitte 31 cm, '
    'Ellbogen 126°).',
    {'S': 'Kettlebell am Boden, Gewicht auf der linken Hand.',
     'M': 'Der rechte Ellbogen zieht nah am Rumpf nach oben hinten.',
     'T': 'Kettlebell 15 cm gehoben neben der Hüfte (Ellbogen 100°), Becken waagerecht; halten, langsam abstellen.'},
    'Becken ohne Drehung, linker Arm, Beine.',
    'Linke Hand und Fußballen am Boden.'),
   [['S', 'M', 12], ['M', 'T', 12], ['T', 'T', 12], ['T', 'M', 18], ['M', 'S', 18]] * 2,
   {'cam': [-1.9, -2.9, 0.70], 'target': [0.0, -0.75, 0.35], 'lens': 32},
   props=[G.matte((0.0, -0.70), laengs='y')] + _SR_PROPS,
   soll={'S': {'ellbogenL': (0, 4), 'ellbogenR': (126, 3), 'schulterR': (None, None, 59), 'fussabstand': (60, 2)},
         'T': {'ellbogenR': (100, 3), 'griffR': (None, None, 47), 'becken_quer': (0, 2)}})


# ---------- #2038 L-Sit gegrätscht ----------
# Hände flach am Boden 30 cm auseinander, Beine je 45° abgespreizt waagerecht, Becken 5 cm über dem Sitz. Mit 20°
# Vorneigung lägen die Schultergelenke 63 cm hoch, der gestreckte Arm reicht aber nur 54 cm bis zum Handgelenk (5 cm über
# dem Boden): der Rumpf neigt sich so weit vor, bis die gestreckten Arme senkrecht unter den Schultern den Boden erreichen.
SL_LIFT = 0.05
SL_HX = 0.15
SL_ANK = 0.075


def sl_legs(p, legs_ank):
    for side, sx in (('L', 1), ('R', -1)):
        h = joint(p, 'thigh' + side)
        dz = legs_ank - h[2]
        r = math.sqrt(LEG * LEG - dz * dz)
        v = [sx * r * math.sin(math.radians(45)), -r * math.cos(math.radians(45)), dz]
        p['thigh' + side] = dir_to('thigh' + side, v)
        p['shin' + side] = dir_to('shin' + side, v)
        p['foot' + side] = dir_to('foot' + side, [sx * 0.68, -0.68, 0.05])
    return p


def sl_body(lift, lean, legs_ank=None):
    p = body((0.0, 0.0, LS_SIT + lift), lean, head=lean - 15)
    return sl_legs(p, LS_SIT + lift if legs_ank is None else legs_ank)


def sl_hands(p, sh_y):
    from ablauf_carry import palm
    for side, sx in (('L', 1), ('R', -1)):
        q = palm(p, side, sx * SL_HX, -sh_y + 0.04)
        off = joint(q, 'hand' + side)[1] - sh_y
        p = palm(p, side, sx * SL_HX, -sh_y + 0.04 + off)
    return p


def sl_lean(solve=False):
    """Kleinste Vorneigung, bei der die gestreckten Arme senkrecht unter den Schultern flach den Boden erreichen."""
    if not solve:
        return SL_LEAN
    import messung
    lo, hi = 20.0, 60.0
    for _ in range(30):
        m = (lo + hi) / 2
        p = sl_body(SL_LIFT, m)
        p = sl_hands(p, joint(p, 'upperarmR')[1])
        z = messung.winkel(p, ROOT0)[1]['handgelenkR'][2]
        lo, hi = (m, hi) if z > 5.2 else (lo, m)
    return hi


SL_LEAN = 26.2                           # sl_lean(True) = 26.7 rechts; links reicht schon bei 26,2


def straddle_lsit():
    u = sl_body(SL_LIFT, SL_LEAN)
    sh_y = joint(u, 'upperarmR')[1]
    return {'S': sl_hands(sl_body(0.0, SL_LEAN, SL_ANK), sh_y), 'U': sl_hands(u, sh_y)}


mv('ex-straddle-l-sit', straddle_lsit(),
   ('Grätschsitz am Boden, Beine gestreckt je 45° abgespreizt, Rumpf 26° vorgeneigt; Hände flach am Boden zwischen den '
    'Oberschenkeln, 30 cm auseinander, senkrecht unter den Schultern.',
    {'S': 'Sitz: Gesäß und Fersen am Boden, Ellbogen 49° gebeugt.',
     'U': 'Arme durchgedrückt, Gesäß 5 cm gehoben, Beine waagerecht gegrätscht, Fußspitzen gestreckt; halten, absetzen.'},
    'Alles; die Beine sinken nicht.',
    'Nur die Hände am Boden.'),
   [['S', 'U', 24], ['U', 'U', 96], ['U', 'S', 24]],
   {'cam': [-0.9, -2.7, 1.00], 'target': [0.0, -0.35, 0.22], 'lens': 32}, ground='floor',
   props=[G.matte((0.0, -0.30), laengs='x')],
   soll={'U': {'ellbogenR': (2, 3), 'ellbogenL': (4, 4), 'rumpf': (26, 2), 'abduktionR': (45, 2),
               'abduktionL': (45, 2), 'knieR': (0, 2), 'becken': (None, None, 15), 'knoechelR': (None, None, 15),
               'handgelenkR': (None, None, 5)},
         'S': {'becken': (None, None, 10)}})


# ---------- #2039 Fallout am Schlingentrainer ----------
# Gerader Körper auf den Fußballen, Arme gestreckt, Griffe an gespannten Gurten. Mit Schulterbeugung 60° bei 45°
# Körperneigung liegen die Griffe 45 cm hoch (nicht 75), am Ende (170°, 25°) 78 cm hoch und 70 cm weiter vorn. Beide
# Griffe liegen nur dann auf einem Kreis um den Anker, wenn er 200 cm hoch hängt (Gurt 160 cm, längste Einstellung)
# und sein Lot 61 cm vor den Fußballen liegt; dazwischen folgt die Neigung der Gurtlänge.
SF_H = 2.00
SF_D = 0.777                              # Ankerlot vor den Sprunggelenken
SF_R = 1.584                              # Gurt in der Seitenebene
SF_ALPHA = {60: 45.0, 100: 40.92, 140: 32.91, 170: 25.0}    # sf_alpha(phi)


def sf_pose(phi, alpha):
    import messung
    p = pike(alpha, 0, ax=0.09, head=90 - alpha + 10)
    S = joint(p, 'upperarmR')
    pt = messung.winkel(p, ROOT0)[1]
    b = math.atan2(pt['becken'][2] - pt['schulterR'][2], pt['becken'][1] - pt['schulterR'][1])
    a = b + math.radians(phi)                      # Schulterbeugung wie shoulder_flex: Winkel zu Schulter→Becken
    for side, sx in (('L', 1), ('R', -1)):
        Sx = joint(p, 'upperarm' + side)
        g = [Sx[0], S[1] - (_arm_len(side) - 1e-4) * math.cos(a), S[2] + (_arm_len(side) - 1e-4) * math.sin(a)]
        p = arm_exact(p, side, g, [sx * 1.0, 0.0, -0.3])
    return p


def sf_alpha(phi):
    """Körperneigung, bei der die Griffe bei Schulterbeugung phi genau am Gurt liegen."""
    import messung
    lo, hi = 15.0, 60.0
    for _ in range(40):
        m = (lo + hi) / 2
        g = messung.winkel(sf_pose(phi, m), ROOT0)[1]['griffR']
        d = math.hypot(g[1] / 100 - SF_D, g[2] / 100 - SF_H)
        lo, hi = (m, hi) if d > SF_R else (lo, m)
    return m


_SF = {k: sf_pose(ph, SF_ALPHA[ph]) for k, ph in zip('ABCD', (60, 100, 140, 170))}
mv('ex-suspended-fallout', _SF,
   ('Schlingentrainer, Anker 200 cm hoch, Gurte 160 cm; Füße hüftbreit auf den Ballen 61 cm hinter dem Ankerlot, '
    'Körper gerade 45° geneigt, Arme gestreckt nach unten vorn (Schulter 60° gebeugt), Griffe im Obergriff.',
    {'A': 'Ausgang: Schultergelenke 104 cm, Griffe 45 cm hoch.',
     'B': 'Arme gehen gestreckt nach vorn, der Körper sinkt (Schulter 100°).',
     'C': 'Schulter 140°, Körper 33°, Griffe 72 cm hoch.',
     'D': 'Arme über dem Kopf (Schulter 170°), Körper 25° über dem Boden, Schultergelenke 64 cm; halten, zurück.'},
    'Körper gerade, Ellbogen gestreckt.',
    'Fußballen am Boden, Hände an den Griffen.'),
   [['A', 'B', 20], ['B', 'C', 20], ['C', 'D', 20], ['D', 'D', 12], ['D', 'C', 16], ['C', 'B', 16], ['B', 'A', 16]],
   {'cam': [-3.2, -0.75, 0.90], 'target': [0.0, -0.75, 0.85], 'lens': 30},
   props=G.schlingentrainer([0.0, -SF_D, SF_H]),
   soll={'A': {'ellbogenR': (0, 3), 'ellbogenL': (0, 5), 'huefteR': (0, 3), 'knieR': (0, 2),
               'griffR': (None, 107.7, 44.5)},
         'D': {'ellbogenR': (0, 3), 'huefteR': (0, 4), 'knieR': (0, 2), 'griffR': (None, 178.1, 77.5), 'schulterR': (None, None, 64.4)}})


# ---------- #2040 L-Sit gehockt ----------
# Parallettes wie #2030 (Holme 30 cm, 45 cm auseinander). Arme gestreckt senkrecht auf den Holmen, Rumpf 10°
# vorgeneigt mit leicht rundem Rücken, Hüfte 120°, Knie 140° gebeugt.
TL_ROOT, TL_BACK = 4.0, 13.5
TL_THIGH, TL_KNEE = 20.0, 140.0


def tl_body(hip_z, thigh=TL_THIGH, knee=TL_KNEE, feet=None):
    p = body((0.0, 0.0, hip_z), TL_ROOT, back=TL_BACK, head=5.0)
    for side, sx in (('L', 1), ('R', -1)):
        if feet is None:
            p = _limb(p, side, thigh, knee)
            p['foot' + side] = dir_to('foot' + side, [0.0, -0.75, -0.66])       # Fußspitzen locker nach vorn unten
        else:
            p = ankle_to(p, side, [sx * 0.09, -feet, 0.09], pole=(0.0, -1.0, 1.0))
    return p


def tl_hip_z():
    """Hüfthöhe, bei der die gestreckten Arme senkrecht auf die Holme reichen."""
    p = tl_body(0.0)
    S = joint(p, 'upperarmR')
    return PL_GZ + math.sqrt((_arm_len('R') - 1e-4) ** 2 - (PL_X - abs(S[0])) ** 2) - S[2]


_TL_S = pl_arms(tl_body(LS_SIT, feet=0.42))
_TL_U = pl_arms(tl_body(tl_hip_z()))
mv('ex-tuck-l-sit', {'S': _TL_S, 'U': _TL_U},
   ('Sitz am Boden zwischen zwei niedrigen Parallettes (Holme 30 cm hoch, 45 cm auseinander), Knie gebeugt, Füße am '
    'Boden; Hände im Neutralgriff auf den Holmen neben den Hüften.',
    {'S': 'Sitz: Gesäß und Füße am Boden, Ellbogen gebeugt.',
     'U': 'Arme gestreckt senkrecht, Schultern tief, Rumpf 10° vorgeneigt mit leicht rundem Rücken, Gesäß gehoben, '
          'Hüfte 120° und Knie 140° gebeugt, Knie vor der Brust, Füße schweben; halten, absetzen.'},
    'Arme gestreckt, Knie an der Brust.',
    'Nur die Hände auf den Holmen.'),
   [['S', 'U', 24], ['U', 'U', 96], ['U', 'S', 24]],
   {'cam': [-2.8, -0.30, 0.50], 'target': [0.0, -0.30, 0.45], 'lens': 34}, ground='none',
   props=G.parallettes(PL_X, joint(_TL_U, 'upperarmR')[1], PL_TOP),
   soll={'U': {'ellbogenR': (0, 3), 'ellbogenL': (0, 7), 'huefteR': (120, 3), 'knieR': (140, 2), 'rumpf': (10, 2),
               'becken': (None, None, 40), 'zehenR': (None, None, 9)},
         'S': {'becken': (None, None, 10)}})
