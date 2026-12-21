"""Neubau nach den Bewegungsabläufen (Epic #1861), Muster olympic_lift. Je Übung eine Bewegung a-<slug> nach
docs/bewegungsablaeufe/olympic_lift/<slug>.md; SOLL hält die Werte der Beschreibung fest, bauen.py misst nach.
"""
import math

from ablauf_carry import FR_ELBOW, FR_UP, _arm_len, _grip, arm_exact, kb_rack, kb_rack_props
from ablauf_gang import gs_pose, shift
from ablauf_lib import ROOT0, joint

M = {}
SPEC = {}
SOLL = {}
G = 9.81
FPS = 24.0


def mv(slug, poses, spec, seq, cam, props=(), ground='none', soll=None):
    mid = 'a-' + slug[3:]
    M[mid] = dict(cam, anchor=ROOT0, ground=ground, hold='none', props=list(props), poses=poses, seq=seq, slug=slug)
    SPEC[mid] = {'start': spec[0], 'pose': spec[1], 'ruhig': spec[2], 'boden': spec[3]}
    SOLL[mid] = soll or {}


def _bisect(f, lo, hi, n=40):
    flo = f(lo)
    for _ in range(n):
        m = (lo + hi) / 2
        fm = f(m)
        lo, hi, flo = (m, hi, fm) if (fm > 0) == (flo > 0) else (lo, m, flo)
    return (lo + hi) / 2


def knee_at(build, knee, side, lo=0.60, hi=1.05):
    """Beckenhöhe, bei der das Knie side den Winkel knee hat; liefert (Pose, Höhe)."""
    import messung
    z = _bisect(lambda z_: messung.winkel(build(z_), ROOT0)[0]['knie' + side] - knee, lo, hi)
    return build(z), z


def lerp_pose(a, b, t):
    """Zwischenpose wie die Überblendung in render.py (lerpd)."""
    o = {}
    for k in set(a) | set(b):
        x, y = a.get(k, 0.0), b.get(k, 0.0)
        if isinstance(x, (list, tuple)) or isinstance(y, (list, tuple)):
            x = (list(x) if isinstance(x, (list, tuple)) else [x]) + [0.0, 0.0]
            y = (list(y) if isinstance(y, (list, tuple)) else [y]) + [0.0, 0.0]
            o[k] = [x[i] + (y[i] - x[i]) * t for i in range(3)]
        else:
            o[k] = x + (y - x) * t
    return o


def seq_of(keys):
    """[(Name, Bilder bis zur nächsten)] → Folge als Schleife."""
    return [[k, keys[(i + 1) % len(keys)][0], f] for i, (k, f) in enumerate(keys)]


def timed(keys, end):
    """[(Bild, Name, Pose)] → (Posen, [(Name, Dauer)])."""
    out = [(n, (keys[i + 1][0] if i + 1 < len(keys) else end) - f, p) for i, (f, n, p) in enumerate(keys)]
    return {n: p for n, _, p in out}, [(n, d) for n, d, _ in out]


# ---------- Kettlebell einarmig: Rack, hängend, Zug ----------
KB_DROP = 0.21          # Kugelmitte unter der Griffmitte (Fenster 9 cm, Kugel Ø 21 cm, halber Henkel)
KB_BLUE = '#2F6FD0'     # 12 kg blau (Wettkampf)


def kb_rack_arm(p, side):
    """Ein Arm im Front Rack wie ablauf_carry.rack_arms: Oberarm 20° vor, Ellbogen 120°, Hand vor der Brust."""
    sx = 1 if side == 'L' else -1
    S = joint(p, 'upperarm' + side)
    a = math.radians(FR_UP)
    e = [S[0] - sx * 0.01, S[1] - 0.29 * math.sin(a), S[2] - 0.29 * math.cos(a)]
    b = math.radians(FR_UP + FR_ELBOW)
    c = joint(p, 'upperarmL')[0] + joint(p, 'upperarmR')[0]
    g = [c / 2 + sx * 0.075, e[1] - 0.317 * math.sin(b), e[2] - 0.317 * math.cos(b)]
    return kb_rack(arm_exact(p, side, g, [sx * 0.25, -0.3, -1.0]), side)


def kb_hang_arm(p, side, phi, gx=0.10):
    """Arm gestreckt, phi Grad vor der Senkrechten (negativ = nach hinten), Griff gx neben der Mitte; Kugel hängt."""
    sx = 1 if side == 'L' else -1
    S = joint(p, 'upperarm' + side)
    c = (joint(p, 'upperarmL')[0] + joint(p, 'upperarmR')[0]) / 2
    dx = c + sx * gx - S[0]
    L = math.sqrt(max(_arm_len(side) ** 2 - dx * dx, 0.0)) - 1e-4
    a = math.radians(phi)
    g = [c + sx * gx, S[1] - L * math.sin(a), S[2] - L * math.cos(a)]
    q = arm_exact(p, side, g, [sx * 0.6, 0.3, 0.0])
    g = _grip(q, side)
    return dict(q, **{'KB' + side + 'x': g[0], 'KB' + side + 'y': g[1], 'KB' + side + 'z': g[2] - KB_DROP})


def kb_pull_arm(p, side, up, fwd=0.10, gx=0.12):
    """Zug: Griff up m über dem Hüftgelenk, fwd vor ihm, Ellbogen hoch und außen; Kugel hängt unter dem Griff."""
    sx = 1 if side == 'L' else -1
    h = [(joint(p, 'thighL')[i] + joint(p, 'thighR')[i]) / 2 for i in range(3)]
    g = [h[0] + sx * gx, h[1] - fwd, h[2] + up]
    q = arm_exact(p, side, g, [sx * 0.7, 0.4, 0.4])
    g = _grip(q, side)
    return dict(q, **{'KB' + side + 'x': g[0], 'KB' + side + 'y': g[1], 'KB' + side + 'z': g[2] - KB_DROP})


# ---------- #2257 Hang Clean im Wechsel ----------
# Zwei Kettlebells 12 kg, Stand breit (Sprunggelenke 30 cm neben der Mitte, Fußspitzen 25° außen). Oben: rechte im
# Rack, linke hängt vor den Oberschenkeln. Hüftbeuge 60° (Rumpf 39° vor, Knie 20°): die rechte fällt aus dem Rack vor
# die Knie, die linke schwingt zwischen den Knien zurück (Kugelmitten 44–46 cm, 5 cm neben der Mitte, 23 cm
# hintereinander, damit sie sich nicht treffen); Streckung: die linke wird mit hohem Ellbogen dicht am Körper ins Rack
# umgesetzt, die rechte hängt. Dann gespiegelt.
AC_X = 0.30
AC_OUT = 25.0
AC_LEAN, AC_KNEE = 39.0, 20.0     # Hüfte 60°


def st_body(knee, lean, x, out, hy=None, heel=0.0):
    """Stand mit Sprunggelenken x neben der Mitte, Fußspitzen out° außen; Becken hy hinter den Füßen (Standard mit der
    Rumpfneigung wachsend), Höhe über den Kniewinkel."""
    legs = {sd: ('g', 0.0, heel, 0.0, 0.0, x, out) for sd in 'LR'}
    hy = 0.14 * lean / 45.0 if hy is None else hy
    return knee_at(lambda z: gs_pose(hy, z, lean, legs, head=-lean * 0.6), knee, 'R', 0.45, 1.10)[0]


def ac_body(knee, lean, hy=None):
    return st_body(knee, lean, AC_X, AC_OUT, hy)


def ac_half(rack, hang):
    """Ein Wechsel: von oben (rack im Rack, hang hängt) über die Hüftbeuge, hang ins Rack."""
    T = kb_hang_arm(kb_rack_arm(ac_body(4.0, 3.0), rack), hang, 16.0)
    M = kb_hang_arm(kb_hang_arm(ac_body(14.0, 24.0), hang, 4.0, 0.05), rack, 22.0, 0.11)
    H = kb_hang_arm(kb_hang_arm(ac_body(AC_KNEE, AC_LEAN), hang, -16.0, 0.05), rack, 6.0, 0.05)
    Hb = kb_hang_arm(kb_hang_arm(ac_body(16.0, 28.0), hang, -4.0, 0.05), rack, 20.0, 0.10)
    I = kb_hang_arm(kb_hang_arm(ac_body(12.0, 14.0), hang, 18.0, 0.13), rack, 16.0, 0.13)
    P = kb_hang_arm(kb_pull_arm(ac_body(10.0, 8.0), hang, 0.30, fwd=0.16), rack, 14.0)
    Q = kb_hang_arm(kb_pull_arm(ac_body(8.0, 4.0), hang, 0.40, fwd=0.17, gx=0.10), rack, 14.0)
    C = kb_hang_arm(kb_rack_arm(ac_body(14.0, 4.0), hang), rack, 16.0)
    return T, M, H, Hb, I, P, Q, C


def ac_poses():
    T, M, H, Hb, I, P, Q, C = ac_half('R', 'L')
    T2, M2, H2, Hb2, I2, P2, Q2, C2 = ac_half('L', 'R')
    keys = [(0, 'T', T), (5, 'M', M), (10, 'H', H), (12, 'Hb', Hb), (14, 'I', I), (16, 'P', P), (18, 'Q', Q),
            (21, 'C', C), (29, 'T2', T2), (34, 'M2', M2), (39, 'H2', H2), (41, 'Hb2', Hb2), (43, 'I2', I2),
            (45, 'P2', P2), (47, 'Q2', Q2), (50, 'C2', C2)]
    return timed(keys, 58)


_AC, _AC_KEYS = ac_poses()
mv('ex-alternating-hang-clean', _AC,
   ('Stand breit, Fußspitzen 25° außen; rechte Kettlebell (12 kg) im Rack, Kugel außen auf dem Unterarm (Mitte 138 cm); '
    'linke hängt am gestreckten Arm vor den Oberschenkeln.',
    {'H': 'Hüftbeuge 60° (Rumpf 39° vor, Knie 20°): die rechte fällt aus dem Rack vor die Knie, die linke schwingt '
          'zwischen den Knien zurück (Kugelmitten 44–46 cm, hintereinander).',
     'P': 'Streckung: Hüfte und Knie strecken, der linke Ellbogen zieht hoch und außen, die Kugel bleibt dicht am Körper.',
     'C': 'Links im Rack, Kugel dreht um die Hand auf den Unterarm; rechts hängt.',
     'H2': 'Gespiegelt: die linke fällt, die rechte wird umgesetzt.'},
    'Rumpf ohne Drehung.',
    'Kettlebells kollidieren.'),
   seq_of(_AC_KEYS),
   {'cam': [-2.0, -3.5, 1.10], 'target': [0.0, 0.0, 0.85], 'lens': 32},
   props=kb_rack_props('L', KB_BLUE) + kb_rack_props('R', KB_BLUE),
   soll={'H': {'huefteR': (60, 3)}})


# ---------- #2258 Bottoms-up Clean aus dem Hang ----------
# Kettlebell 12 kg rechts. Stand mit Sprunggelenken 24 cm neben der Mitte (hüftbreit passt die Kugel nicht zwischen die
# Knie). Rückschwung mit Hüfte 70°, Kugel zwischen den Knien hinten; Hüftstreckung, Zug dicht am Körper, die Kugel
# kippt vorn über die Faust; oben Ellbogen 90°, Unterarm senkrecht (Oberarm damit waagerecht nach vorn), Kugel steht
# senkrecht über der Faust. Halten, dann zurück vor das Becken.
BU_X, BU_OUT = 0.24, 15.0


def kb_bottoms_up(p, side, elbow=90.0, up=0.0):
    """Oberarm up Grad über (+) bzw. unter (−) der Waagerechten nach vorn, Ellbogen elbow, Unterarm in der Ebene;
    Kugel über der Faust in Richtung des Unterarms."""
    from lib import _blen
    sx = 1 if side == 'L' else -1
    S = joint(p, 'upperarm' + side)
    a = math.radians(up)
    u = [0.0, -math.cos(a), math.sin(a)]
    l1 = _blen('upperarm' + side)
    l2 = _blen('forearm' + side) + 0.45 * _blen('hand' + side)
    E = [S[0] - sx * 0.04, S[1] + l1 * u[1], S[2] + l1 * u[2]]
    b = a + math.radians(elbow)
    f = [0.0, -math.cos(b), math.sin(b)]
    g = [E[0], E[1] + l2 * f[1], E[2] + l2 * f[2]]
    q = arm_exact(p, side, g, [sx * 0.3, -1.0, -0.2])
    g = _grip(q, side)
    return dict(q, **{'KB' + side + k: g[i] + KB_DROP * f[i] for i, k in enumerate('xyz')})


def kb_front_of(p, side, up, fwd):
    """Zug, Kugel vor der Faust (kippt nach vorn über)."""
    q = kb_pull_arm(p, side, up, fwd=fwd, gx=0.06)
    g = _grip(q, side)
    return dict(q, **{'KB' + side + 'x': g[0], 'KB' + side + 'y': g[1] - KB_DROP, 'KB' + side + 'z': g[2]})


def bu_poses():
    S = kb_hang_arm(st_body(4.0, 3.0, BU_X, BU_OUT), 'R', 14.0, 0.02)
    M = kb_hang_arm(st_body(12.0, 25.0, BU_X, BU_OUT), 'R', 6.0, 0.0)
    H = kb_hang_arm(st_body(25.0, 48.0, BU_X, BU_OUT), 'R', -14.0, 0.0)
    I = kb_hang_arm(st_body(14.0, 16.0, BU_X, BU_OUT), 'R', 20.0, 0.03)
    P = kb_pull_arm(st_body(8.0, 6.0, BU_X, BU_OUT), 'R', 0.28, fwd=0.20, gx=0.06)
    Q = kb_front_of(st_body(6.0, 3.0, BU_X, BU_OUT), 'R', 0.50, 0.24)
    U = kb_bottoms_up(st_body(5.0, 2.0, BU_X, BU_OUT), 'R')
    D = kb_front_of(st_body(6.0, 3.0, BU_X, BU_OUT), 'R', 0.40, 0.26)
    keys = [(0, 'S', S), (6, 'M', M), (12, 'H', H), (15, 'I', I), (18, 'P', P), (20, 'Q', Q), (22, 'U', U),
            (43, 'U1', U), (52, 'D', D), (60, 'Dl', kb_hang_arm(st_body(6.0, 4.0, BU_X, BU_OUT), 'R', 22.0, 0.02))]
    return timed(keys, 72)


_BU, _BU_KEYS = bu_poses()
mv('ex-bottoms-up-clean-from-the-hang-position', _BU,
   ('Stand etwas breiter als hüftbreit (Sprunggelenke 48 cm auseinander, Fußspitzen 15° außen), Kettlebell 12 kg hängt '
    'am gestreckten rechten Arm vor dem Becken.',
    {'H': 'Rückschwung: Hüfte 70°, Kettlebell zwischen die Beine nach hinten (Kugelmitte 41 cm).',
     'P': 'Hüftstreckung, der Ellbogen zieht hoch, die Kugel bleibt dicht am Körper.',
     'Q': 'Die Kugel kippt vorn über die Faust.',
     'U': 'Ellbogen 90°, Unterarm senkrecht, Oberarm waagerecht nach vorn; Faust 175 cm, Kugel steht senkrecht über '
          'der Faust (196 cm); der Henkel wird fest gedrückt.',
     'D': 'Zurück: die Kugel kippt nach vorn, Kettlebell senkt sich vor das Becken.'},
    'Unterarm senkrecht, Handgelenk gerade.',
    'Kettlebell kippt.'),
   seq_of(_BU_KEYS),
   {'cam': [-2.0, -3.5, 1.20], 'target': [0.0, 0.0, 1.05], 'lens': 32},
   props=kb_rack_props('R', KB_BLUE),
   soll={'H': {'huefteR': (70, 4)}, 'U': {'ellbogenR': (90, 3)}})
