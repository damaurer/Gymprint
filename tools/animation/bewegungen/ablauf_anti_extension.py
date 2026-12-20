"""Neubau nach den Bewegungsabläufen (Epic #1861), Muster anti_extension. Je Übung eine Bewegung a-<slug> nach
docs/bewegungsablaeufe/anti_extension/<slug>.md; SOLL hält die Werte der Beschreibung fest, bauen.py misst nach.
"""
import math

import geraete as G
from ablauf_carry import _arm_len, _norm, arm_exact
from ablauf_lib import ROOT0, body, dir_to, joint, s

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


def pike(alpha, h, head=None):
    """Beine alpha Grad über der Waagerechten (Hüfte vor den Füßen), Rumpf um h Grad zur Beinlinie gebeugt."""
    a = math.radians(alpha)
    hip = (0.0, -LEG * math.cos(a), PK_ANK + LEG * math.sin(a))
    lean = 90 - alpha + h
    p = body(hip, lean, head=lean if head is None else head)
    for side, sx in (('L', 1), ('R', -1)):
        h0 = joint(p, 'thigh' + side)
        v = [sx * 0.09 - h0[0], -h0[1], PK_ANK - h0[2]]
        p['thigh' + side] = dir_to('thigh' + side, v)
        p['shin' + side] = dir_to('shin' + side, v)
        dz = PK_ANK - 0.047
        p['foot' + side] = dir_to('foot' + side, [0.0, -math.sqrt(0.173 ** 2 - dz ** 2), -dz])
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
