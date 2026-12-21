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


# ---------- Langhantel: Zug mit gestreckten Armen, Rack, Drücken (Umsetzen, Reißen) ----------
LB_Y = -0.10           # Stange über der Fußmitte (10 cm vor den Sprunggelenken; Ferse 6 hinter, Zehen 22 vor)
LB_GX = 0.275          # halber Griffabstand (Handmitten 55 cm)


def lb_body(knee, lean, hy, x=0.125, out=10.0, heel=0.0, head=None):
    legs = {sd: ('g', 0.0, heel, 0.0, 0.0, x, out) for sd in 'LR'}
    h = -lean * 0.6 if head is None else head
    return knee_at(lambda z: gs_pose(hy, z, lean, legs, head=h), knee, 'R', 0.30, 1.20)[0]


def lb_set(p, bar, gx=LB_GX, pole=None):
    """Hände an der Stange (Mitte bar), Pose-Punkt BB."""
    for sd, sx in (('L', 1), ('R', -1)):
        pl = pole(sx) if pole else [sx * 0.6, 0.3, 0.0]
        p = arm_exact(p, sd, [bar[0] + sx * gx, bar[1], bar[2]], pl)
    return dict(p, BBx=bar[0], BBy=bar[1], BBz=bar[2])


def lb_hang(p, bar_y=LB_Y, gx=LB_GX):
    """Arme gestreckt, Stange auf der Höhe, die die Arme bei bar_y erreichen."""
    S = [joint(p, 'upperarm' + sd) for sd in 'LR']
    m = [(S[0][i] + S[1][i]) / 2 for i in range(3)]
    dx = gx - abs(S[0][0] - m[0])
    L = _arm_len('L') - 1e-4
    dy = bar_y - m[1]
    z = m[2] - math.sqrt(max(L * L - dx * dx - dy * dy, 0.0))
    return lb_set(p, [m[0], bar_y, z], gx)


def lb_rack(p, fwd=0.11, up=0.03, gx=LB_GX, low=0.15):
    """Stange auf den vorderen Schultern (fwd vor, up über den Schultergelenken), Ellbogen vorn (low: wie weit tiefer;
    0,15 = hoch wie beim Umsetzen, 0,6 = Ausgangslage des Stoßens)."""
    S = [joint(p, 'upperarm' + sd) for sd in 'LR']
    m = [(S[0][i] + S[1][i]) / 2 for i in range(3)]
    return lb_set(p, [m[0], m[1] - fwd, m[2] + up], gx, pole=lambda sx: [sx * 0.25, -1.0, -low])


def lb_bar(p, bar, gx=LB_GX, elbows='out'):
    """Stange frei an bar; Ellbogen 'out' (seitlich, Drücken), 'high' (über der Stange, Zug)."""
    pl = {'out': lambda sx: [sx * 1.0, 0.25, -0.4], 'high': lambda sx: [sx * 0.7, 0.2, 0.9],
          'front': lambda sx: [sx * 0.4, -1.0, -0.2]}[elbows]
    return lb_set(p, bar, gx, pole=pl)


def lb_over(p, bar_y=LB_Y, gx=LB_GX):
    """Arme gestreckt über dem Kopf, Stange bei bar_y."""
    S = [joint(p, 'upperarm' + sd) for sd in 'LR']
    m = [(S[0][i] + S[1][i]) / 2 for i in range(3)]
    dx = gx - abs(S[0][0] - m[0])
    L = _arm_len('L') - 1e-4
    dy = bar_y - m[1]
    z = m[2] + math.sqrt(max(L * L - dx * dx - dy * dy, 0.0))
    return lb_bar(p, [m[0], bar_y, z], gx, 'out')


def lb_find_hy(knee, lean, z, lo=-0.10, hi=0.40, **kw):
    """Beckenlage hinter den Füßen, bei der die gestreckten Arme die Stange über der Fußmitte auf Höhe z halten."""
    hy = _bisect(lambda h: lb_hang(lb_body(knee, lean, h, **kw))['BBz'] - z, lo, hi)
    return hy


LB_R = {'shin': 0.045, 'thigh': 0.075}


def lb_hang_clear(p, bar_y=LB_Y, gx=LB_GX):
    """Wie lb_hang, aber die Stange bleibt vor Schienbeinen und Oberschenkeln (liegt an, wenn sie im Weg sind)."""
    from lib import fk
    f = fk(p, ROOT0)
    y = bar_y
    for _ in range(6):
        q = lb_hang(p, y, gx)
        z = q['BBz']
        lim = y
        for b, r in LB_R.items():
            for sd in 'LR':
                a, e = f[b + sd]
                lo, hi = min(a[2], e[2]), max(a[2], e[2])
                if lo <= z <= hi and hi > lo:
                    t = (z - a[2]) / (e[2] - a[2])
                    c = abs(e[2] - a[2]) / math.dist(a, e)            # waagerechter Abstand bei geneigtem Glied
                    lim = min(lim, a[1] + (e[1] - a[1]) * t - (r + 0.02) / max(c, 0.3))
        if abs(lim - y) < 1e-4:
            break
        y = min(bar_y, lim)
    return q


def lb_pull(knee, lean, hy, gx=LB_GX, **kw):
    return lb_hang_clear(lb_body(knee, lean, hy, **kw), gx=gx)


def lb_hip_bar(knee, lean, hy, heel=0.0, **kw):
    """Stange an der Leiste: gestreckte Arme, Stange 12 cm vor den Hüftgelenken."""
    p = lb_body(knee, lean, hy, heel=heel, **kw)
    h = (joint(p, 'thighL')[1] + joint(p, 'thighR')[1]) / 2
    return lb_hang(p, bar_y=h - 0.12)


# ---------- #2259 Umsetzen und Drücken ----------
# Langhantel 20 kg + 2 Bumper 10 kg (Ø 45 cm, grün), Griff 60 cm. Start wie #2265 Umsetzen: Stange 22,5 cm über der
# Fußmitte, Knie 100°; mit Stange über der Fußmitte und Schienbein knapp dahinter steht der Rumpf 38° über der
# Waagerechten (Hüfte 130°, Becken 55 cm). Erster Zug bis knapp über die Knie (Knie 40°, Rücken gleich), Übergang
# (Knie 50°, Stange 70 cm an den Oberschenkeln), Streckung auf die Ballen, unter die Stange mit hohen Ellbogen, Füße
# springen auf Schulterbreite; Fang in der Viertelkniebeuge (Knie 70°, Stange 131 cm), aufrichten; Drücken mit
# zurückweichendem Kopf bis die Arme gestreckt sind (Stange 203 cm), zurück auf die Schultern, ablegen.
CP_GX = 0.30
CP_FEET = dict(x=0.125, out=10.0)
CP_WIDE = dict(x=0.175, out=20.0)
CP_PLATE = (0.225, 0.045, '#2E8B57')
CP_START = (100.0, 52.0, 0.28)          # Knie, Rumpf, Becken hinter den Sprunggelenken: Stange 22,6 cm


def lb_path(f0, f1, a, b, step=2, gx=LB_GX, name='Z'):
    """Zwischenposen alle step Bilder: Körperwerte (Knie, Rumpf, Becken, Ferse) linear von a nach b, Stange frei an
    den Beinen (lb_pull)."""
    out = []
    for f in range(f0, f1, step):
        t = (f - f0) / (f1 - f0)
        v = [a[i] + (b[i] - a[i]) * t for i in range(4)]
        out.append((f, '%s%d' % (name, f), lb_pull(v[0], v[1], v[2], gx=gx, heel=v[3])))
    return out


def cp_poses():
    s0, k0, t0, x0 = CP_START + (0.0,), (40.0, 52.0, 0.244, 0.0), (46.0, 38.0, -0.04, 0.0), (5.0, -5.0, 0.02, 0.06)
    S = lb_pull(*CP_START, gx=CP_GX)
    U = lb_bar(lb_body(25.0, 4.0, 0.02, heel=0.03, **CP_WIDE), [0.0, LB_Y - 0.02, 1.26], CP_GX, 'high')
    C = lb_rack(lb_body(70.0, 10.0, 0.08, **CP_WIDE), gx=CP_GX)
    R = lb_rack(lb_body(4.0, 2.0, 0.0, **CP_WIDE), gx=CP_GX)
    rz = R['BBz']
    P1 = lb_bar(lb_body(4.0, -3.0, 0.02, head=-12.0, **CP_WIDE), [0.0, LB_Y - 0.03, rz + 0.17], CP_GX, 'front')
    P2 = lb_bar(lb_body(4.0, -1.0, 0.01, head=0.0, **CP_WIDE), [0.0, LB_Y + 0.02, rz + 0.36], CP_GX, 'out')
    O = lb_over(lb_body(4.0, 0.0, 0.0, head=0.0, **CP_WIDE), bar_y=LB_Y + 0.08, gx=CP_GX)
    keys = [(0, 'S', S)] + lb_path(4, 14, s0, k0, gx=CP_GX, name='A') + lb_path(14, 18, k0, t0, gx=CP_GX, name='B') + \
        lb_path(18, 22, t0, x0, gx=CP_GX, name='E') + [(22, 'X', lb_pull(*x0[:3], gx=CP_GX, heel=x0[3])), (25, 'U', U), (28, 'C', C),
            (40, 'R', R), (50, 'P1', P1), (56, 'P2', P2), (62, 'O', O), (72, 'O1', O), (86, 'P2b', P2),
            (94, 'P1b', P1), (101, 'R1', R)]
    h0 = (20.0, 25.0, 0.12, 0.0)
    keys += [(112, 'H', lb_pull(*h0[:3], gx=CP_GX))] + lb_path(116, 124, h0, k0, gx=CP_GX, step=4, name='L') + \
        lb_path(124, 134, k0, s0, gx=CP_GX, name='M') + [(134, 'S2', S)]
    keys = [k for i, k in enumerate(keys) if i == 0 or k[0] != keys[i - 1][0]]
    return timed(keys, 144)


_CP, _CP_KEYS = cp_poses()
_GR = __import__('geraete')
mv('ex-clean-and-press', _CP,
   ('Langhantel 40 kg (Bumper Ø 45 cm), Stange 23 cm über der Fußmitte, knapp vor den Schienbeinen; Füße hüftbreit, '
    'Griff 60 cm; Knie 100°, Hüfte 130°, Rücken gerade 38° über der Waagerechten.',
    {'B14': 'Erster Zug: Knie strecken auf 40° und weichen nach hinten, Rücken bleibt gleich; Stange knapp über den '
            'Knien (53 cm).',
     'E18': 'Übergang: Knie unter die Stange, Rumpf richtet sich auf, Stange an den Oberschenkeln.',
     'X': 'Streckung: Hüfte und Knie gestreckt, Fersen 6 cm hoch, Rumpf leicht zurück.',
     'U': 'Unter die Stange: hohe Ellbogen, Füße springen auf Schulterbreite.',
     'C': 'Fang in der Viertelkniebeuge (Knie 70°), Stange auf den vorderen Schultern (129 cm).',
     'R': 'Aufgerichtet, Stange 147 cm, Ellbogen vorn.',
     'P1': 'Drücken: der Kopf weicht zurück, die Stange steigt senkrecht vor dem Gesicht.',
     'O': 'Arme gestreckt, Stange 204 cm über dem Mittelfuß, Kopf wieder vorn.',
     'R1': 'Zurück auf die Schultern.',
     'H': 'Ablegen: Stange an den Oberschenkeln vorbei zum Boden.'},
    'Beine beim Drücken, Rumpf ohne Hohlkreuz.',
    'Beinschwung beim Drücken.'),
   seq_of(_CP_KEYS),
   {'cam': [-4.0, -1.5, 1.20], 'target': [0.0, -0.05, 1.00], 'lens': 30},       # rechts, leicht von vorn (Scheiben)
   props=_GR.langhantel('BB', scheibe=CP_PLATE),
   soll={'S': {'knieR': (100, 2)}, 'C': {'knieR': (70, 2)}, 'O': {'ellbogenR': (2, 3)}})


# ---------- #2260 Kreuzheben in der Haltung des Umsetzens ----------
# Start wie #2259 (Griff 55 cm), bis über die Knie mit gleichem Rücken (Knie 40°), dann aufrichten bis in den Stand;
# die Stange gleitet an den Oberschenkeln hoch; senken umgekehrt. Alle Zwischenposen über lb_path (Stange liegt an).
CD_K = (40.0, 52.0, 0.244, 0.0)
CD_T = (3.0, 0.0, 0.0, 0.0)


def cd_poses():
    s0 = CP_START + (0.0,)
    keys = lb_path(0, 24, s0, CD_K, step=3, name='A') + lb_path(24, 42, CD_K, CD_T, step=3, name='B') + \
        [(42, 'T', lb_pull(*CD_T[:3])), (50, 'T1', lb_pull(*CD_T[:3]))] + \
        lb_path(50, 68, CD_T, CD_K, step=3, name='C') + lb_path(68, 92, CD_K, s0, step=3, name='D') + \
        [(92, 'S2', lb_pull(*CP_START))]
    return timed(keys, 96)


_CD, _CD_KEYS = cd_poses()
mv('ex-clean-deadlift', _CD,
   ('Langhantel 40 kg (Bumper Ø 45 cm), Stange 23 cm über der Fußmitte, knapp vor den Schienbeinen; Füße hüftbreit, '
    'Fußspitzen 10° außen, Griff 55 cm; Knie 100°, Hüfte 130°, Rücken gerade 38° über der Waagerechten.',
    {'B24': 'Bis über die Knie: Knie strecken auf 40°, Rückenwinkel bleibt, Schultern vor der Stange; Stange 52 cm.',
     'T': 'Aufgerichtet: Hüfte gestreckt, Stange an den Oberschenkeln (86 cm).',
     'C56': 'Senken umgekehrt: erst die Hüfte zurück bis über die Knie, dann die Knie beugen.'},
    'Rückenwinkel bis über die Knie, Arme gestreckt.',
    'Hüfte steigt zuerst.'),
   seq_of(_CD_KEYS),
   {'cam': [-4.0, -1.5, 0.90], 'target': [0.0, -0.05, 0.75], 'lens': 30},
   props=_GR.langhantel('BB', scheibe=CP_PLATE),
   soll={'A0': {'knieR': (100, 2)}, 'B24': {'knieR': (40, 2), 'rumpf': (53, 2)}})


def lb_rack_at(knee, lean, gx=LB_GX, bar_y=LB_Y, low=0.15, **kw):
    """Frontkniebeuge/Stand mit Stange im Rack, Becken so, dass die Stange über der Fußmitte liegt."""
    hy = _bisect(lambda h: lb_rack(lb_body(knee, lean, h, **kw), gx=gx, low=low)['BBy'] - bar_y, -0.30, 0.50)
    return lb_rack(lb_body(knee, lean, hy, **kw), gx=gx, low=low)


def lb_rack_path(f0, f1, a, b, step=3, gx=LB_GX, name='R', **kw):
    """Aufstehen/Absenken mit Stange im Rack: (Knie, Rumpf) linear von a nach b."""
    out = []
    for f in range(f0, f1, step):
        t = (f - f0) / (f1 - f0)
        out.append((f, '%s%d' % (name, f), lb_rack_at(a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, gx, **kw)))
    return out


def blocks(h=0.30, plate_x=0.70):
    """Heberblöcke unter beiden Scheiben (Holz, 40 × 50 cm)."""
    G_ = __import__('geraete')
    return [G_.quader(sx * plate_x - 0.20, sx * plate_x + 0.20, LB_Y - 0.25, LB_Y + 0.25, 0.0, h, '#B08B5A')
            for sx in (-1, 1)]


# ---------- #2261 Umsetzen von Blöcken ----------
# Heberblöcke 30 cm, Stange 52,5 cm (knapp über den Knien). Start Knie 45°, Rücken 40° über der Waagerechten; zweiter
# Zug bis zur vollen Streckung, unter die Stange, Füße auf Schulterbreite, Fang in der tiefen Frontkniebeuge (Knie
# 140°, Rumpf 15° vor); aufstehen, Stange über die Oberschenkel zurück auf die Blöcke.
FB_START = (45.0, 50.0)
FB_LOW = (140.0, 15.0)


def fb_poses():
    k, l = FB_START
    hy = lb_find_hy(k, l, 0.525)
    s0 = (k, l, hy, 0.0)
    x0 = (5.0, -5.0, 0.02, 0.06)
    S = lb_pull(*s0[:3])
    U = lb_bar(lb_body(40.0, 6.0, 0.04, **CP_WIDE), [0.0, LB_Y - 0.02, 1.05], LB_GX, 'high')
    C = lb_rack_at(*FB_LOW, **CP_WIDE)
    T = lb_rack_at(4.0, 2.0, **CP_WIDE)
    h0 = (20.0, 25.0, 0.12, 0.0)
    keys = [(0, 'S', S), (4, 'S1', S)] + lb_path(4, 12, s0, x0, step=2, name='E') + \
        [(12, 'X', lb_pull(*x0[:3], heel=x0[3])), (15, 'U', U), (20, 'C', C), (24, 'C1', C)] + \
        lb_rack_path(27, 58, FB_LOW, (4.0, 2.0), step=4, name='R', **CP_WIDE) + [(58, 'T', T), (64, 'T1', T),
                                                                                 (78, 'H', lb_pull(*h0[:3]))] + \
        lb_path(84, 100, h0, s0, step=4, name='L') + [(100, 'S2', S)]
    return timed(keys, 108)


_FB, _FB_KEYS = fb_poses()
mv('ex-clean-from-blocks', _FB,
   ('Langhantel mit Bumpern auf Heberblöcken (30 cm), Stange 52 cm knapp über den Knien; Griff 55 cm; Knie 45°, '
    'Hüfte 90°, Rücken gerade 40° über der Waagerechten, Schultern über der Stange.',
    {'X': 'Zweiter Zug: Stange gleitet an den Oberschenkeln hoch, volle Streckung auf die Ballen.',
     'U': 'Unter die Stange: hohe Ellbogen, Füße springen auf Schulterbreite; Stange 105 cm.',
     'C': 'Fang in der tiefen Frontkniebeuge: Knie 140°, Hüfte 110°, Rumpf 15° vor, Becken 33 cm, Stange 84 cm, '
          'Ellbogen hoch.',
     'T': 'Aufgestanden, Stange 147 cm.',
     'H': 'Zurück: Stange über die Oberschenkel auf die Blöcke.'},
    'Rücken.',
    'Stange rollt vom Block.'),
   seq_of(_FB_KEYS),
   {'cam': [-4.0, -1.5, 1.00], 'target': [0.0, -0.05, 0.85], 'lens': 30},
   props=_GR.langhantel('BB', scheibe=CP_PLATE) + blocks(),
   soll={'S': {'knieR': (45, 2), 'rumpf': (51, 2)}, 'C': {'knieR': (140, 2), 'rumpf': (15, 2)}})


# ---------- #2262 Zug des Umsetzens ----------
# Langhantel 70 kg (Bumper 25 kg rot), Start wie #2259; erster Zug bis knapp über die Knie (Rücken gleich), zweiter
# Zug bis zur vollen Streckung auf die Ballen, Arme gestreckt, die Stange steigt durch den Schwung noch etwas; zurück
# über die Oberschenkel zum Boden.
CL_PLATE = (0.225, 0.065, '#C8102E')


def cl_poses():
    s0 = CP_START + (0.0,)
    t0 = (46.0, 38.0, -0.04, 0.0)
    x0 = (4.0, -5.0, 0.02, 0.06)
    y0 = (2.0, -6.0, 0.02, 0.09)
    st = (3.0, 0.0, 0.0, 0.0)
    keys = [(0, 'S', lb_pull(*CP_START))] + lb_path(4, 18, s0, CD_K, step=3, name='A') + \
        lb_path(18, 24, CD_K, t0, step=3, name='B') + [(24, 'X', lb_pull(*x0[:3], heel=x0[3])),
                                                        (27, 'Y', lb_pull(*y0[:3], heel=y0[3])),
                                                        (30, 'X1', lb_pull(*x0[:3], heel=x0[3]))] + \
        [(34, 'T', lb_pull(*st[:3]))] + lb_path(36, 54, st, CD_K, step=3, name='C') + \
        lb_path(54, 78, CD_K, s0, step=3, name='D') + [(78, 'S2', lb_pull(*CP_START))]
    return timed(keys, 84)


_CL, _CL_KEYS = cl_poses()
mv('ex-clean-pull', _CL,
   ('Langhantel 70 kg (Bumper 25 kg, Ø 45 cm), Stange 23 cm über der Fußmitte, knapp vor den Schienbeinen; Füße '
    'hüftbreit, Griff 55 cm; Knie 100°, Rücken gerade 38° über der Waagerechten.',
    {'A16': 'Erster Zug: Knie strecken auf 40°, Rückenwinkel bleibt; Stange knapp über den Knien (52 cm).',
     'X': 'Zweiter Zug: volle Streckung, Fersen 6 cm hoch, Arme gestreckt; Stange an der Leiste (92 cm).',
     'Y': 'Durch den Schwung steigt die Stange bis 95 cm, Fersen 9 cm hoch.',
     'C45': 'Zurück: Fersen ab, Stange kontrolliert über die Oberschenkel zum Boden.'},
    'Arme gestreckt.',
    'Armzug.'),
   seq_of(_CL_KEYS),
   {'cam': [-4.0, -1.5, 1.00], 'target': [0.0, -0.05, 0.80], 'lens': 30},
   props=_GR.langhantel('BB', scheibe=CL_PLATE),
   soll={'S': {'knieR': (100, 2)}, 'X': {'knieR': (4, 3)}})


def shrug(p, dz):
    """Schultergürtel um dz heben (Schlüsselbeine kippen nach oben; Schultergelenke hängen daran)."""
    from lib import fk
    from ablauf_lib import dir_to
    f = fk(p, ROOT0)
    q = dict(p)
    for sd in 'LR':
        a, b = f['clav' + sd]
        q['clav' + sd] = dir_to('clav' + sd, [b[0] - a[0], b[1] - a[1], b[2] - a[2] + dz])
    return q


# ---------- #2263 Schulterheben in der Umsetzhaltung ----------
# Langhantel 80 kg (rote Bumper), Stand hüftbreit, Griff 55 cm; Knie 20°, Rumpf 20° vor, Arme gestreckt:
# Stange an den Oberschenkeln 79 cm. Der Schultergürtel hebt sich 8 cm (Schlüsselbeine kippen), Arme bleiben gestreckt;
# halten, senken.
CS_BODY = (20.0, 20.0, -0.03)


def cs_poses():
    b = lb_body(*CS_BODY)
    S = lb_hang_clear(b)
    U = lb_hang_clear(shrug(b, 0.085))
    keys = [(0, 'S', S), (12, 'U', U), (19, 'U1', U), (48, 'S1', S)]
    return timed(keys, 52)


_CS, _CS_KEYS = cs_poses()
mv('ex-clean-shrug', _CS,
   ('Langhantel 80 kg; Stand hüftbreit, Griff 55 cm; Knie 20°, Rumpf 20° vor, Arme gestreckt: Stange an den '
    'Oberschenkeln (79 cm), Schultergelenke 138 cm.',
    {'U': 'Hochziehen: Schultern steigen 8 cm (146 cm), Arme bleiben gestreckt; Stange 86 cm.',
     'S1': 'Senken in die Ausgangslage.'},
    'Ellbogen gestreckt, Rumpfwinkel.',
    'Schulterkreisen.'),
   seq_of(_CS_KEYS),
   {'cam': [-2.4, -3.2, 1.30], 'target': [0.0, 0.0, 1.00], 'lens': 32},
   props=_GR.langhantel('BB', scheibe=CL_PLATE),
   soll={'S': {'knieR': (20, 2), 'rumpf': (20, 2)}, 'U': {'ellbogenR': (2, 3)}})


# ---------- #2264 Umsetzen ----------
# Langhantel 60 kg (blaue 20-kg-Bumper) auf dem Heberboden. Start wie #2259 (Stange 23 cm über der Fußmitte, Knie 100°,
# Rücken 38° über der Waagerechten), erster Zug bis knapp über die Knie (Knie 40°, Rücken gleich), Übergang (Knie unter
# die Stange, Rumpf 52° über der Waagerechten), Streckung auf die Ballen (Rumpf 5° zurück), unter die Stange mit hohen
# Ellbogen, Füße springen auf Schulterbreite, Fang in der tiefen Frontkniebeuge (Knie 140°, Rumpf 15° vor), aufstehen,
# Stange über die Oberschenkel zurück zum Boden.
CN_PLATE = (0.225, 0.055, '#1F4FBF')


def platform():
    """Heberboden 2,4 × 2,4 m, Mitte Holz, Seiten Gummi."""
    G_ = __import__('geraete')
    return [G_.quader(-1.2, 1.2, -1.2, 1.2, -0.02, 0.0, '#2B2F36'),
            G_.quader(-0.5, 0.5, -1.2, 1.2, -0.019, 0.001, '#B08B5A')]


def cn_poses():
    s0 = CP_START + (0.0,)
    t0 = (46.0, 38.0, -0.04, 0.0)
    x0 = (5.0, -5.0, 0.02, 0.06)
    S = lb_pull(*CP_START)
    U = lb_bar(lb_body(40.0, 6.0, 0.04, **CP_WIDE), [0.0, LB_Y - 0.02, 1.05], LB_GX, 'high')
    C = lb_rack_at(*FB_LOW, **CP_WIDE)
    T = lb_rack_at(4.0, 2.0, **CP_WIDE)
    h0 = (20.0, 25.0, 0.12, 0.0)
    keys = [(0, 'S', S), (3, 'S1', S)] + lb_path(3, 15, s0, CD_K, step=3, name='A') + \
        lb_path(15, 18, CD_K, t0, step=3, name='B') + lb_path(18, 21, t0, x0, step=3, name='E') + \
        [(21, 'X', lb_pull(*x0[:3], heel=x0[3])), (25, 'U', U), (30, 'C', C), (34, 'C1', C)] + \
        lb_rack_path(37, 70, FB_LOW, (4.0, 2.0), step=4, name='R', **CP_WIDE) + \
        [(70, 'T', T), (76, 'T1', T), (88, 'H', lb_pull(*h0[:3]))] + \
        lb_path(94, 104, h0, CD_K, step=5, name='L') + lb_path(104, 114, CD_K, s0, step=3, name='M') + \
        [(114, 'S2', S)]
    return timed(keys, 120)


_CN, _CN_KEYS = cn_poses()
mv('ex-clean', _CN,
   ('Langhantel 60 kg (Bumper Ø 45 cm) auf dem Heberboden, Stange 23 cm über der Fußmitte, knapp vor den '
    'Schienbeinen; Füße hüftbreit, Fußspitzen 10° außen, Hakengriff 55 cm; Knie 100°, Hüfte 130°, Rücken gerade 38° '
    'über der Waagerechten, Schultern über der Stange.',
    {'A12': 'Erster Zug: Knie strecken auf 40° und weichen zurück, Rückenwinkel bleibt; Stange knapp über den Knien.',
     'E18': 'Übergang: Knie unter die Stange, Rumpf richtet sich auf, Stange an den Oberschenkeln.',
     'X': 'Zweiter Zug: Hüfte und Knie gestreckt, Fersen 6 cm hoch, Rumpf 5° zurück, Stange an der Leiste.',
     'U': 'Unter die Stange: Ellbogen hoch über der Stange, Füße springen auf Schulterbreite; Stange 105 cm.',
     'C': 'Fang in der tiefen Frontkniebeuge: Knie 140°, Hüfte 110°, Rumpf 15° vor, Becken 33 cm, Stange 84 cm.',
     'T': 'Aufgestanden, Stange 147 cm, Ellbogen hoch.',
     'H': 'Ablegen: Stange über die Oberschenkel zum Boden.'},
    'Rücken gerade, Stange nah am Körper.',
    'Armzug vor der Streckung, Stange schwingt weg.'),
   seq_of(_CN_KEYS),
   {'cam': [-4.0, -1.5, 1.00], 'target': [0.0, -0.05, 0.85], 'lens': 30},
   props=platform() + _GR.langhantel('BB', scheibe=CN_PLATE),
   soll={'S': {'knieR': (100, 2)}, 'C': {'knieR': (140, 2), 'rumpf': (15, 2)}})


# ---------- Stoßen (Jerk): Dip, Drive, Ausfallschritt ----------
JK_LOW = 0.6           # Ellbogen tiefer als beim Umsetzen (Oberarme etwa 30° unter der Waagerechten)


def lb_split(front='L', fy=0.50, by=0.50, knee=70.0, back_heel=0.12, x=0.125, vertical=True, up=0.0):
    """Ausfallschritt: vorderes Sprunggelenk fy vor, hinteres by zurück (auf dem Ballen), Knie vorn knee; vorderes
    Schienbein senkrecht (vertical) bzw. Becken mittig zwischen den Füßen; Rumpf senkrecht; up hebt den vorderen Fuß."""
    bk = 'R' if front == 'L' else 'L'

    def build(hy, z):
        legs = {front: ('g', -fy, 0.0, up, 0.0, x, 10.0), bk: ('g', by, back_heel, 0.0, 0.0, x, 10.0)}
        return gs_pose(hy, z, 0.0, legs, head=0.0)

    def at(hy):
        return knee_at(lambda z: build(hy, z), knee, front, 0.40, 1.10)[0]
    if not vertical:
        return at((by - fy) / 2)
    # senkrechtes Schienbein: Knie über dem Sprunggelenk; Becken liegt so weit hinter dem Knie, wie der Oberschenkel
    # bei knee waagerecht reicht
    hy = -fy + 0.45 * math.sin(math.radians(knee))
    for _ in range(3):
        hy -= joint(at(hy), 'shin' + front)[1] + fy
    return at(hy)


JK_BY = 0.645          # hinterer Fuß so weit zurück, dass das hintere Knie 25° hat (vorn 50 cm, Knie 70°, senkrecht)


def jk_poses(t0, s0=None):
    """Stoßen ab dem Stand mit der Stange auf den Schultern ab Bild t0; liefert Schlüsselposen bis zum Stand über Kopf.
    Füße beginnen hüftbreit (CP_FEET)."""
    from lib import fk
    R0 = lb_rack_at(4.0, 2.0, low=JK_LOW)
    D = lb_rack_at(30.0, 0.0, low=JK_LOW)
    V = lb_rack(lb_body(3.0, 0.0, 0.0, heel=0.03, head=-15.0), low=JK_LOW)
    V = lb_bar(V, [0.0, V['BBy'] - 0.04, 1.55], LB_GX, 'front')          # Kopf zurück, die Stange geht am Gesicht vorbei
    V2 = lb_bar(lb_body(3.0, 0.0, 0.0, heel=0.03, head=-15.0), [0.0, LB_Y - 0.05, 1.78], LB_GX, 'front')
    by = JK_BY
    K = lb_split(by=by)
    hy = (joint(K, 'thighL')[1] + joint(K, 'thighR')[1]) / 2
    K = lb_over(K, bar_y=hy)
    F1 = lb_split(fy=0.30, by=by, knee=12.0, vertical=False)            # vorderer Fuß 20 cm zurück
    F1 = lb_over(F1, bar_y=(joint(F1, 'thighL')[1] + joint(F1, 'thighR')[1]) / 2)
    O = lb_over(lb_body(3.0, 0.0, 0.0), bar_y=LB_Y + 0.08)
    return [(t0, 'J0', R0), (t0 + 7, 'D', D), (t0 + 11, 'V', V), (t0 + 14, 'V2', V2), (t0 + 18, 'K', K), (t0 + 22, 'K1', K),
            (t0 + 31, 'F1', F1), (t0 + 40, 'O', O)]


# ---------- #2265 Umsetzen und Stoßen ----------
# Umsetzen wie #2264 (gerafft), dann Stoßen: Ellbogen etwas tiefer, Dip (Knie 30°), Drive auf die Ballen, Ausfallschritt-
# Fang (vorn 50 cm, Schienbein senkrecht, Knie 70°; hinten auf dem Ballen, Knie 25°: 64 cm zurück), Stange mit
# gestreckten Armen über dem Becken; vorderer Fuß 20 cm zurück, dann der hintere vor; Stand, Stange über dem Kopf;
# zurück auf die Schultern, ablegen. Die Beschreibung dauert 7 s, der Clip ist auf 6 s (144 Bilder) gerafft.
def ce_poses():
    s0 = CP_START + (0.0,)
    t0 = (46.0, 38.0, -0.04, 0.0)
    x0 = (5.0, -5.0, 0.02, 0.06)
    S = lb_pull(*CP_START)
    U = lb_bar(lb_body(40.0, 6.0, 0.04, **CP_WIDE), [0.0, LB_Y - 0.02, 1.05], LB_GX, 'high')
    C = lb_rack_at(*FB_LOW, **CP_WIDE)
    T = lb_rack_at(4.0, 2.0, **CP_WIDE)
    keys = [(0, 'S', S), (2, 'S1', S)] + lb_path(2, 12, s0, CD_K, step=3, name='A') + \
        lb_path(12, 15, CD_K, t0, step=3, name='B') + lb_path(15, 18, t0, x0, step=3, name='E') + \
        [(18, 'X', lb_pull(*x0[:3], heel=x0[3])), (21, 'U', U), (25, 'C', C)] + \
        lb_rack_path(28, 50, FB_LOW, (4.0, 2.0), step=4, name='R', **CP_WIDE) + [(50, 'T', T)]
    keys += jk_poses(56)                                     # Füße zurück auf hüftbreit beim Griffwechsel
    O = keys[-1][2]
    h0 = (20.0, 25.0, 0.12, 0.0)
    R1 = lb_rack_at(4.0, 2.0, low=JK_LOW)
    O2 = lb_bar(lb_body(6.0, 0.0, 0.0, head=-15.0), [0.0, LB_Y - 0.06, 1.62], LB_GX, 'front')   # am Gesicht vorbei
    keys += [(100, 'O1', O), (105, 'O2', O2), (110, 'R1', R1), (118, 'H', lb_pull(*h0[:3]))] + \
        lb_path(122, 130, h0, CD_K, step=4, name='L') + lb_path(130, 140, CD_K, s0, step=2, name='M') + \
        [(140, 'S2', S)]
    return timed(keys, 144)


_CE, _CE_KEYS = ce_poses()
mv('ex-cleanjerk', _CE,
   ('Langhantel 60 kg (Bumper Ø 45 cm) auf dem Heberboden; Start wie beim Umsetzen: Stange 23 cm über der Fußmitte, '
    'Knie 100°, Rücken 38° über der Waagerechten, Hakengriff 55 cm.',
    {'C': 'Umsetzen: Fang in der tiefen Frontkniebeuge (Stange 84 cm).',
     'T': 'Stand mit der Stange auf den Schultern (147 cm).',
     'J0': 'Atmen und Griff: Ellbogen etwas tiefer, Hände voll um die Stange; Füße hüftbreit.',
     'D': 'Dip: Knie 30°, Rumpf senkrecht.',
     'V': 'Drive: Knie strecken, Fersen hoch, die Stange springt von den Schultern (155 cm).',
     'K': 'Ausfallschritt-Fang: links 50 cm vor (Schienbein senkrecht, Knie 70°), rechts 64 cm zurück auf dem Ballen '
          '(Knie 25°); Arme gestreckt, Stange 176 cm über dem Becken.',
     'F1': 'Vorderer Fuß 20 cm zurück.',
     'O': 'Hinterer Fuß vor: Stand, Stange 205 cm.',
     'R1': 'Stange zurück auf die Schultern, dann über die Oberschenkel zum Boden.'},
    'Rückenspannung, Rumpf im Stoß senkrecht.',
    'Wie bei Umsetzen und Stoßen.'),
   seq_of(_CE_KEYS),
   {'cam': [-4.2, -1.5, 1.10], 'target': [0.0, -0.05, 0.95], 'lens': 30},
   props=platform() + _GR.langhantel('BB', scheibe=CN_PLATE),
   soll={'S': {'knieR': (100, 2)}, 'K': {'knieL': (70, 2), 'knieR': (25, 3)}, 'D': {'knieR': (30, 2)}})


# ---------- #2266 Devil Press ----------
# Zwei 15-kg-Sechskanthanteln längs (Neutralgriff), Griffmitten 33 cm auseinander, 36 cm vor den Sprunggelenken des
# Ausgangsstands. Hocke mit den Händen an den Griffen, Füße springen in den Stütz auf den Hanteln, Brust zum Boden,
# hochdrücken, Füße springen breit vor; aus der Hüftbeuge schwingen die Hanteln zwischen den Beinen zurück und mit
# gestreckten Armen in einem Bogen über den Kopf; zurück vor den Körper und ab in die Hocke, aufstehen, Füße
# hüftbreit.
DV_GY = -0.36            # Griffmitte vor den Sprunggelenken (Welt −y = vorn)
DV_GX = 0.165
DV_GZ = 0.055
DV_W = (0.25, 20.0, 0.06)    # Landung: Sprunggelenke 25 cm neben der Mitte, Fußspitzen 20° außen, 6 cm hinter dem Start


def dv_db(p, sides='LR'):
    """Pose-Punkte DBL/DBR an den Griffen der Hände (Griffmitte)."""
    from ablauf_carry import _grip
    for sd in sides:
        g = _grip(p, sd)
        p = dict(p, **{'DB%sx' % sd: g[0], 'DB%sy' % sd: g[1], 'DB%sz' % sd: g[2]})
    return p


def dv_floor_hands(p, pole_back=0.3):
    """Hände an den Griffen der Hanteln am Boden (Finger um den Griff zur Mitte)."""
    from ablauf_lib import hand_to
    for sd, sx in (('L', 1), ('R', -1)):
        g = [sx * DV_GX, DV_GY, DV_GZ]
        p = hand_to(p, sd, g, [sx * 0.6, pole_back, 0.4], hand=[-sx * 0.98, 0.0, -math.sqrt(1 - 0.98 ** 2)])
        p = dict(p, **{'DB%sx' % sd: g[0], 'DB%sy' % sd: g[1], 'DB%sz' % sd: g[2]})
    return p


def dv_foot(out, sx):
    from ablauf_lunge import FOOT_STAND
    a = math.radians(out)
    return [sx * math.sin(a) * -FOOT_STAND[1], FOOT_STAND[1] * math.cos(a), FOOT_STAND[2]]


def dv_squat(hy, hz, lean, wide=False):
    """Hocke mit den Händen an den Hanteln; wide = Landestand DV_W."""
    from ablauf_lib import ankle_to, body, dir_to
    from ablauf_lunge import LG_ANK, LG_X
    x, out, ay = DV_W if wide else (LG_X, 0.0, 0.0)
    p = body((0.0, ay + hy, hz), lean, head=lean * 0.6)
    for sd, sx in (('L', 1), ('R', -1)):
        p = ankle_to(p, sd, [sx * x, ay, LG_ANK], pole=(sx * (0.3 + 0.6 * wide), -1.0, 0.0))
        p['foot' + sd] = dir_to('foot' + sd, dv_foot(out, sx))
    return dv_floor_hands(p)


def dv_plank(alpha):
    """Stütz auf den Hanteln (wie #2049): Beine alpha° über der Waagerechten, Füße 60 cm auseinander; die Pose wird so
    verschoben, dass die Hände an den Griffen liegen (Bezug: Schultern über den Griffen bei RW_ALPHA)."""
    from ablauf_anti_extension import pike
    from ablauf_anti_rotation import RR_AX, RW_ALPHA
    T = pike(RW_ALPHA, 0, ax=RR_AX, head=90 - RW_ALPHA + 15)
    dy = DV_GY - joint(T, 'upperarmR')[1]
    p = pike(alpha, 0, ax=RR_AX, head=90 - alpha + 15)
    p = shift(p, (0.0, dy, 0.0))
    return dv_floor_hands(p, pole_back=1.0)


def dv_air(hy, hz, lean, ay, az):
    """Füße in der Luft (Sprunggelenke bei ay, az; 30 cm auseinander), Hände an den Griffen."""
    from ablauf_lib import ankle_to, body, dir_to
    p = body((0.0, hy, hz), lean, head=lean * 0.6)
    for sd, sx in (('L', 1), ('R', -1)):
        p = ankle_to(p, sd, [sx * 0.15, ay, az], pole=(sx * 0.2, -1.0, -0.3))
        p['foot' + sd] = dir_to('foot' + sd, [0.0, -0.5, -0.87])
    return dv_floor_hands(p)


def dv_stand(knee, lean, wide=True, hy=None, heel=0.0):
    x, out, ay = DV_W if wide else (0.09, 0.0, 0.0)
    p = st_body(knee, lean, x, out, hy, heel)
    return shift(p, (0.0, ay, 0.0))


def dv_arms(p, phi, gx=DV_GX):
    """Beide Arme gestreckt phi° vor der Senkrechten (180 = über dem Kopf), Hanteln an den Griffen."""
    for sd in 'LR':
        q = kb_hang_arm(p, sd, phi, gx)
        p = {k: v for k, v in q.items() if not k.startswith('KB')}
    return dv_db(p)


def dv_free(p, gx=0.20):
    """Arme hängen ohne Hanteln; die Hanteln liegen an ihrem Platz am Boden."""
    for sd in 'LR':
        q = kb_hang_arm(p, sd, 0.0, gx)
        p = {k: v for k, v in q.items() if not k.startswith('KB')}
    for sd, sx in (('L', 1), ('R', -1)):
        p = dict(p, **{'DB%sx' % sd: sx * DV_GX, 'DB%sy' % sd: DV_GY, 'DB%sz' % sd: DV_GZ})
    return p


DV_LEAN, DV_KNEE = 67.0, 30.0      # Schwung: Rumpf 70° vor, Hüfte 100°


def dv_poses():
    S = dv_free(dv_stand(4.0, 2.0, wide=False))
    Q = dv_squat(0.10, 0.40, 65.0)
    J1 = dv_air(0.28, 0.52, 74.0, 0.45, 0.28)
    T = dv_plank(23.12)
    B = dv_plank(7.0)
    J2 = dv_air(0.22, 0.52, 72.0, 0.42, 0.30)
    W = dv_squat(0.10, 0.38, 66.0, True)
    H = dv_arms(dv_stand(DV_KNEE, DV_LEAN), 12.0, 0.10)
    K = dv_arms(dv_stand(DV_KNEE, DV_LEAN), -35.0, 0.07)
    K2 = dv_arms(dv_stand(28.0, 60.0), -15.0, 0.065)                    # Hanteln zwischen den Knien
    U1 = dv_arms(dv_stand(14.0, 34.0, heel=0.03), 45.0, 0.10)
    U2 = dv_arms(dv_stand(5.0, 6.0, heel=0.02), 100.0, DV_GX)
    O = dv_arms(dv_stand(4.0, 2.0), 180.0, DV_GX)
    F = dv_arms(dv_stand(6.0, 4.0), 90.0, DV_GX)
    H2 = dv_arms(dv_stand(DV_KNEE, DV_LEAN), 12.0, 0.12)
    SW = dv_free(dv_stand(4.0, 2.0))
    m = dv_free(shift(st_body(4.0, 2.0, 0.17, 10.0), (0.0, 0.03, 0.04)))
    keys = [(0, 'S', S), (12, 'Q', Q), (15, 'J1', J1), (19, 'T', T), (38, 'B', B), (48, 'T2', T), (52, 'J2', J2),
            (58, 'W', W), (64, 'H', H), (72, 'K', K), (75, 'K2', K2), (78, 'U1', U1), (82, 'U2', U2), (86, 'O', O), (92, 'O1', O),
            (100, 'F', F), (106, 'H2', H2), (114, 'W2', W), (122, 'SW', SW), (127, 'M', m)]
    return timed(keys, 132)


def _GR_DB(pt):
    from ablauf_anti_rotation import dumbbell_props
    return dumbbell_props(pt, 0.35, 0.105, 0.055, axis='y')       # 15 kg: 35 cm, Köpfe 11 × 10,5 cm


_DV, _DV_KEYS = dv_poses()
mv('ex-devil-press', _DV,
   ('Zwei 15-kg-Sechskanthanteln längs am Boden (Neutralgriff), Griffmitten 33 cm auseinander, 36 cm vor den '
    'Sprunggelenken; Stand hüftbreit hinter den Hanteln.',
    {'Q': 'Hocke: Becken 41 cm, Rumpf 67° vor, Hände an den Griffen.',
     'T': 'Füße springen 81 cm zurück in den Stütz auf den Hanteln (Füße 60 cm auseinander), Arme gestreckt.',
     'B': 'Ellbogen beugen (137°), Schultergelenke 24 cm: die Brust berührt den Boden.',
     'W': 'Hochdrücken, Füße springen breit vor (Sprunggelenke 50 cm auseinander, 25 cm hinter den Hanteln); '
          'Hocke, Hände an den Griffen.',
     'K': 'Schwung: Rumpf 70° vor, Hüfte 100°, Knie 30°; die Hanteln schwingen zwischen den Beinen 19 cm hinter den '
          'Start, hinter die Knie.',
     'O': 'Hüfte streckt explosiv, die gestreckten Arme schwingen in einem Bogen über den Kopf (Hanteln 203 cm).',
     'W2': 'Hanteln vor dem Körper zurück zum Boden; aufstehen, Füße hüftbreit.'},
    'Rücken gerade beim Schwung, Arme gestreckt.',
    'Hanteln liegen am Boden, solange die Hände stützen.'),
   seq_of(_DV_KEYS),
   {'cam': [-3.4, -0.6, 1.00], 'target': [0.0, 0.15, 0.80], 'lens': 30},
   props=[o for sd in 'LR' for o in _GR_DB('DB' + sd)],
   soll={'Q': {'griffR': (-16.5, 36.0, 5.5)}, 'B': {'ellbogenR': (137, 4)}, 'K': {'huefteR': (100, 3), 'rumpf': (70, 3)},
         'O': {'griffR': (None, None, 203), 'ellbogenR': (0, 4)}})


# ---------- #2267 Hang Clean mit zwei Kettlebells im Wechsel (16 kg) ----------
# Wie #2257, mit 16 kg etwas langsamer: Hüftbeuge 0,45 s (11 Bilder), Streckung bis zum nächsten Wechsel 0,75 s.
KB_YELLOW = '#E8C020'   # 16 kg gelb (Wettkampf, Kugel Ø 21 cm wie 12 kg)


def dk_poses():
    out = []
    for f0, (rack, hang), sfx in ((0, ('R', 'L'), ''), (29, ('L', 'R'), '2')):
        T, M, H, Hb, I, P, Q, C = ac_half(rack, hang)
        out += [(f0, 'T' + sfx, T), (f0 + 6, 'M' + sfx, M), (f0 + 11, 'H' + sfx, H), (f0 + 13, 'Hb' + sfx, Hb),
                (f0 + 16, 'I' + sfx, I), (f0 + 19, 'P' + sfx, P), (f0 + 22, 'Q' + sfx, Q), (f0 + 25, 'C' + sfx, C)]
    return timed(out, 58)


_DK, _DK_KEYS = dk_poses()
mv('ex-double-kettlebell-alternating-hang-clean', _DK,
   ('Stand breit (Sprunggelenke 60 cm auseinander), Fußspitzen 25° außen; rechte Kettlebell (16 kg) im Rack, Kugel '
    'außen auf dem Unterarm (Mitte 130 cm); linke hängt am gestreckten Arm vor den Oberschenkeln.',
    {'H': 'Hüftbeuge 60° in 0,45 s (Rumpf 39° vor, Knie 20°): die rechte fällt aus dem Rack vor die Knie, die linke '
          'schwingt zwischen den Knien zurück (Kugelmitten 44–46 cm, hintereinander).',
     'P': 'Streckung (0,75 s): Hüfte und Knie strecken, der linke Ellbogen zieht hoch und außen, die Kugel bleibt dicht '
          'am Körper.',
     'C': 'Links im Rack, rechts hängt.',
     'H2': 'Gespiegelt: die linke fällt, die rechte wird umgesetzt.'},
    'Rumpf ohne Drehung.',
    'Kettlebells kollidieren; Pause zwischen den Seiten.'),
   seq_of(_DK_KEYS),
   {'cam': [-2.0, -3.5, 1.10], 'target': [0.0, 0.0, 0.85], 'lens': 32},
   props=kb_rack_props('L', KB_YELLOW) + kb_rack_props('R', KB_YELLOW),
   soll={'H': {'huefteR': (60, 3)}})


# ---------- #2268 Clean and Press mit zwei Kettlebells ----------
# Zwei 12-kg-Kettlebells zwischen den Füßen (Kugelmitten 24 cm auseinander: bei 20 cm träfen sich die Kugeln Ø 21).
# Stand breit (Sprunggelenke 64 cm auseinander, Fußspitzen 25° außen), damit beide Kugeln nebeneinander zwischen den
# Knien zurückschwingen. Hände an den Henkeln am Boden geht erst mit Hüfte 117° (Knie 60°, Rumpf 70° vor).
# Kurzer Rückschwung, Umsetzen ins Rack, Drücken bis über den Kopf (Kugel liegt hinten auf dem Unterarm), zurück ins
# Rack, zwischen die Beine und auf den Boden.
KP_X, KP_OUT = 0.32, 25.0
KP_GX = 0.12
KP_SWING = 0.08


def kp_body(knee, lean, hy=None, heel=0.0):
    return st_body(knee, lean, KP_X, KP_OUT, hy, heel)


def kb_floor_arm(p, side, gx=KP_GX, y=0.0):
    """Hand am Henkel der Kettlebell am Boden (Kugelmitte 10,5 cm hoch, y vor den Sprunggelenken)."""
    sx = 1 if side == 'L' else -1
    g = [sx * gx, -y, 0.105 + KB_DROP]
    q = arm_exact(p, side, g, [sx * 0.6, 0.3, 0.0])
    return dict(q, **{'KB' + side + 'x': g[0], 'KB' + side + 'y': g[1], 'KB' + side + 'z': 0.105})


def kb_up_arm(p, side, up, out=0.03, fwd=0.0):
    """Griff up m über dem Schultergelenk (out nach außen, fwd nach vorn), Ellbogen außen; Kugel liegt hinten auf dem
    Unterarm (Lockout bzw. Drücken)."""
    from lib import fk
    sx = 1 if side == 'L' else -1
    S = joint(p, 'upperarm' + side)
    L = _arm_len(side) - 1e-4
    up = min(up, math.sqrt(max(L * L - out * out - fwd * fwd, 0.0)))
    q = arm_exact(p, side, [S[0] + sx * out, S[1] - fwd, S[2] + up], [sx * 1.0, 0.1, -0.2])
    e, w = fk(q, ROOT0)['forearm' + side]
    f = [(w[i] - e[i]) for i in range(3)]
    n = math.sqrt(sum(v * v for v in f))
    f = [v / n for v in f]
    c = [w[i] - 0.09 * f[i] + (0.11 if i == 1 else 0.0) for i in range(3)]
    return dict(q, **{'KB' + side + 'x': c[0], 'KB' + side + 'y': c[1], 'KB' + side + 'z': c[2]})


def kp_both(p, fn, *a, **kw):
    for sd in 'LR':
        p = fn(p, sd, *a, **kw)
    return p


def kp_poses():
    S = kp_both(kp_body(60.0, 70.0), kb_floor_arm)
    L = kp_both(kp_body(40.0, 60.0), kb_hang_arm, 0.0, KP_GX)           # Kugeln knapp über dem Boden
    B = kp_both(kp_body(35.0, 58.0), kb_hang_arm, -28.0, KP_GX)         # Rückschwung zwischen den Knien
    H = kp_both(kp_body(15.0, 22.0), kb_hang_arm, 10.0, KP_GX)
    P = kp_both(kp_body(8.0, 6.0, heel=0.03), kb_pull_arm, 0.32, fwd=0.14, gx=0.14)
    R = kp_both(kp_body(4.0, 2.0), kb_rack_arm)
    M1 = kp_both(kp_body(4.0, 0.0), kb_up_arm, 0.15)
    M2 = kp_both(kp_body(4.0, 0.0), kb_up_arm, 0.35)
    O = kp_both(kp_body(4.0, 0.0), kb_up_arm, 0.70)
    X = lerp_pose(R, M1, 0.5)                                           # Kugel dreht außen um den Unterarm
    for sd, sx in (('L', 1), ('R', -1)):
        X['KB%sx' % sd] += sx * KP_SWING
    keys = [(0, 'S', S), (4, 'L', L), (10, 'B', B), (15, 'H', H), (19, 'P', P), (24, 'R', R), (30, 'R1', R), (33, 'X', X),
            (36, 'M1', M1), (42, 'M2', M2), (48, 'O', O), (54, 'O1', O), (60, 'N2', M2), (66, 'N1', M1), (69, 'X2', X),
            (72, 'R2', R), (78, 'P2', P), (84, 'H2', H), (90, 'B2', B), (97, 'L2', L), (102, 'S2', S)]
    return timed(keys, 108)


_KP, _KP_KEYS = kp_poses()
mv('ex-double-kettlebell-clean-and-press', _KP,
   ('Zwei 12-kg-Kettlebells zwischen den Füßen, Kugelmitten 24 cm auseinander; Stand breit (Sprunggelenke 64 cm '
    'auseinander, Fußspitzen 25° außen); Hüfte 117°, Knie 60°, Rumpf 70° vor, Hände an den Henkeln.',
    {'B': 'Kurzer Rückschwung: beide Kugeln zwischen den Knien nach hinten (Kugelmitten 32 cm).',
     'R': 'Hüftstreckung, Zug dicht am Körper, Einwickeln: beide im Rack, Griffe vor der Brust (138 cm), Kugeln außen '
          'auf den Unterarmen (Mitte 130 cm), Ellbogen an den Rippen.',
     'O': 'Beide senkrecht drücken, Arme gestreckt neben den Ohren: Griffe 202 cm, Kugeln liegen hinten auf den '
          'Unterarmen (Mitte 185 cm).',
     'R2': 'Zurück ins Rack, zwischen die Beine und auf den Boden.'},
    'Beine beim Drücken.',
    'Hohlkreuz; Kettlebells stoßen zusammen.'),
   seq_of(_KP_KEYS),
   {'cam': [-1.9, -3.3, 1.20], 'target': [0.0, 0.0, 1.00], 'lens': 30},
   props=kb_rack_props('L', KB_BLUE) + kb_rack_props('R', KB_BLUE),
   soll={'S': {'knieR': (60, 3)}, 'O': {'ellbogenR': (0, 4), 'griffR': (None, None, 202)}})


# ---------- #2269 Jerk mit zwei Kettlebells ----------
# Beide 16 kg im Rack, Stand schulterbreit. Dip (Knie 40°: Becken 10 cm tiefer), Drive auf die Ballen, die Arme treiben
# die Kettlebells hoch; zweiter Dip mit gestreckten Armen (Knie 40°), Aufrichten mit den Kettlebells über dem Kopf;
# zurück ins Rack (Knie federn leicht).
JD_X, JD_OUT = 0.15, 15.0
JD_DIP = 56.5


def jd_body(knee, lean=0.0, heel=0.0):
    return st_body(knee, lean, JD_X, JD_OUT, 0.0, heel)


def jd_poses(dip=JD_DIP):
    R = kp_both(jd_body(4.0, 2.0), kb_rack_arm)
    D = kp_both(jd_body(dip, 2.0), kb_rack_arm)
    V = kp_both(jd_body(3.0, 0.0, heel=0.05), kb_up_arm, 0.20)
    K = kp_both(jd_body(dip, 0.0), kb_up_arm, 0.70)
    O = kp_both(jd_body(4.0, 0.0), kb_up_arm, 0.70)
    M = kp_both(jd_body(4.0, 0.0), kb_up_arm, 0.15)
    X = lerp_pose(R, M, 0.5)
    for sd, sx in (('L', 1), ('R', -1)):
        X['KB%sx' % sd] += sx * KP_SWING
    L = kp_both(jd_body(20.0, 2.0), kb_rack_arm)
    Y = lerp_pose(D, V, 0.5)
    for sd, sx in (('L', 1), ('R', -1)):
        Y['KB%sx' % sd] += sx * KP_SWING
    keys = [(0, 'R', R), (6, 'D', D), (8, 'Y', Y), (10, 'V', V), (14, 'K', K), (18, 'K1', K), (29, 'O', O), (34, 'O1', O),
            (44, 'M', M), (48, 'X', X), (52, 'L', L), (58, 'R1', R)]
    return timed(keys, 72)


_JD, _JD_KEYS = jd_poses()
mv('ex-double-kettlebell-jerk', _JD,
   ('Zwei 16-kg-Kettlebells im Rack (Griffe 141 cm, Kugelmitten 133 cm), Ellbogen auf den Beckenkämmen; Stand '
    'schulterbreit, Fußspitzen 15° außen.',
    {'D': 'Dip: Knie 56°, Becken 10 cm tiefer, Rumpf aufrecht.',
     'V': 'Drive: Beine strecken, Fersen hoch, die Arme treiben die Kettlebells nach oben.',
     'K': 'Zweiter Dip mit gestreckten Armen (Knie 56°), Griffe 197 cm.',
     'O': 'Aufrichten: Kettlebells über dem Kopf, Griffe 205 cm, Kugeln hinten auf den Unterarmen.',
     'R1': 'Zurück ins Rack, Knie federn ab.'},
    'Rumpf.',
    'Hohlkreuz.'),
   seq_of(_JD_KEYS),
   {'cam': [-1.9, -3.3, 1.20], 'target': [0.0, 0.0, 1.05], 'lens': 30},
   props=kb_rack_props('L', KB_YELLOW) + kb_rack_props('R', KB_YELLOW),
   soll={'D': {'knieR': (56.5, 3)}, 'O': {'ellbogenR': (0, 4)}})


# ---------- #2270 Snatch mit zwei Kettlebells ----------
# Aufbau und Rückschwung wie #2268 (hinter den Fersen erreichen die Hände die Henkel nicht: Schultern 21 cm vor den
# Sprunggelenken, Griff 31,5 cm hoch). Hüftstreckung, beide steigen nah am Körper (Ellbogen hoch), stoßen durch und
# werden gestreckt über dem Kopf gefangen, Kugeln hinten auf den Unterarmen; halten; Arme senken nach vorn, die
# Kettlebells schwingen zwischen den Beinen zurück und werden abgestellt.
KS_SWING = 0.17


def ks_poses():
    S = kp_both(kp_body(60.0, 70.0), kb_floor_arm)
    L = kp_both(kp_body(40.0, 60.0), kb_hang_arm, 0.0, KP_GX)
    B = kp_both(kp_body(35.0, 58.0), kb_hang_arm, -28.0, KP_GX)
    H = kp_both(kp_body(15.0, 22.0), kb_hang_arm, 10.0, KP_GX)
    P = kp_both(kp_body(6.0, 4.0, heel=0.03), kb_pull_arm, 0.40, fwd=0.15, gx=0.15)
    Q = kp_both(kp_body(4.0, 0.0), kb_up_arm, 0.30, 0.06, 0.06)
    O = kp_both(kp_body(4.0, 0.0), kb_up_arm, 0.70)
    F = kp_both(kp_body(6.0, 6.0), kb_hang_arm, 80.0, 0.15)
    Y = lerp_pose(P, Q, 0.5)                                            # Kugeln kippen außen um die Hände
    from lib import fk
    f = fk(Y, ROOT0)
    for sd in 'LR':
        w = f['forearm' + sd][1]
        Y['KB%sy' % sd], Y['KB%sz' % sd] = w[1] - KS_SWING, w[2] + 0.02
    Z = lerp_pose(P, Q, 0.75)                                           # Kugel über der Faust
    f = fk(Z, ROOT0)
    for sd, sx in (('L', 1), ('R', -1)):
        w = f['forearm' + sd][1]
        Z['KB%sx' % sd], Z['KB%sy' % sd], Z['KB%sz' % sd] = w[0] + sx * 0.04, w[1] - 0.04, w[2] + 0.17
    Gd = kp_both(kp_body(5.0, 4.0), kb_hang_arm, 120.0, 0.16)   # Kugel kippt über die Faust
    f = fk(Gd, ROOT0)
    for sd, sx in (('L', 1), ('R', -1)):
        e, w = f['forearm' + sd]
        d = [w[i] - e[i] for i in range(3)]
        n = math.sqrt(sum(v * v for v in d))
        Gd['KB%sx' % sd], Gd['KB%sy' % sd], Gd['KB%sz' % sd] = [w[i] + 0.17 * d[i] / n + (sx * 0.04 if i == 0 else 0.0)
                                                                for i in range(3)]
    Gs = kp_both(kp_body(4.0, 2.0), kb_hang_arm, 155.0, 0.17)   # erst außen am Handgelenk
    f = fk(Gs, ROOT0)
    for sd, sx in (('L', 1), ('R', -1)):
        e, w = f['forearm' + sd]
        Gs['KB%sx' % sd], Gs['KB%sy' % sd], Gs['KB%sz' % sd] = w[0] + sx * 0.13, w[1] + 0.02, w[2] + 0.02
    keys = [(0, 'S', S), (4, 'L', L), (12, 'B', B), (16, 'H', H), (19, 'P', P), (20, 'Y', Y), (21, 'Z', Z), (22, 'Q', Q), (24, 'O', O),
            (36, 'O1', O), (38, 'Gs', Gs), (41, 'G', Gd), (46, 'F', F), (52, 'H2', H), (60, 'B2', B), (70, 'L2', L), (78, 'S2', S)]
    return timed(keys, 84)


_KS, _KS_KEYS = ks_poses()
mv('ex-double-kettlebell-snatch', _KS,
   ('Zwei 12-kg-Kettlebells zwischen den Füßen, Kugelmitten 24 cm auseinander; Stand breit (Sprunggelenke 64 cm '
    'auseinander, Fußspitzen 25° außen); Knie 60°, Rumpf 70° vor, Hüfte 117°, Hände an den Henkeln.',
    {'B': 'Rückschwung: beide zwischen den Knien nach hinten.',
     'P': 'Hüftstreckung: beide steigen nah am Körper, Ellbogen hoch und außen.',
     'O': 'Durchstoßen: Arme gestreckt neben den Ohren, Griffe 202 cm, Kugeln hinten auf den Unterarmen; halten.',
     'F': 'Zurück: Arme senken nach vorn, die Kugeln kippen über die Fäuste, schwingen zwischen den Beinen zurück und '
          'werden abgestellt.'},
    'Rücken.',
    'Hohlkreuz oben.'),
   seq_of(_KS_KEYS),
   {'cam': [-1.9, -3.3, 1.20], 'target': [0.0, 0.0, 1.00], 'lens': 30},
   props=kb_rack_props('L', KB_BLUE) + kb_rack_props('R', KB_BLUE),
   soll={'O': {'ellbogenR': (0, 4), 'griffR': (None, None, 202)}})


# ---------- #2271 Kurzhantel-Umsetzen ----------
# Zwei 15-kg-Kurzhanteln längs neben den Füßen (Griffmitten 24 cm neben der Mitte, auf Höhe der Fußmitte). Die Hände
# erreichen die Griffe (5,5 cm) erst mit Knie 117°, Rumpf 67° vor (Rücken 23°), Hüfte 149°. Streckung explosiv,
# Fersen 5 cm, Schultern hoch; Ellbogen hoch und nach vorn herum: die Hanteln landen auf den vorderen Schultern (hinterer
# Kopf auf dem Deltamuskel) in einer Viertelkniebeuge; aufrichten, zurück über die Oberschenkel zum Boden.
DC_X, DC_OUT = 0.14, 10.0
DC_G = (0.29, -0.08, 0.055)        # Griff am Boden: neben der Mitte, vor den Sprunggelenken (Welt −y), Höhe


def dc_body(knee, lean, hy=None, heel=0.0):
    return st_body(knee, lean, DC_X, DC_OUT, hy, heel)


def dc_floor(p):
    for sd, sx in (('L', 1), ('R', -1)):
        g = [sx * DC_G[0], DC_G[1], DC_G[2]]
        p = arm_exact(p, sd, g, [sx * 0.6, 0.4, 0.2])
        p = dict(p, **{'DB%sx' % sd: g[0], 'DB%sy' % sd: g[1], 'DB%sz' % sd: g[2]})
    return p


def dc_pull(p, up, fwd=0.08, gx=0.20):
    for sd in 'LR':
        q = kb_pull_arm(p, sd, up, fwd, gx)
        p = {k: v for k, v in q.items() if not k.startswith('KB')}
    return dv_db(p)


def dc_shoulder(p, fwd=0.17, up=0.07, gx=None):
    """Hanteln auf den vorderen Schultern: Griffmitte fwd vor und up über dem Schultergelenk, Ellbogen vorn unten;
    der hintere Kopf liegt auf dem Deltamuskel."""
    for sd, sx in (('L', 1), ('R', -1)):
        S = joint(p, 'upperarm' + sd)
        g = [S[0] - sx * 0.01 if gx is None else sx * gx, S[1] - fwd, S[2] + up]
        p = arm_exact(p, sd, g, [sx * 0.3, -1.0, -0.6])
        p = dict(p, **{'DB%sx' % sd: g[0], 'DB%sy' % sd: g[1], 'DB%sz' % sd: g[2]})
    return p


def dc_poses():
    S = dc_floor(dc_body(117.0, 65.0, 0.22))
    E1 = dv_arms(dc_body(60.0, 45.0), 0.0, 0.33)
    X = shrug(dv_arms(dc_body(5.0, -3.0, 0.0, heel=0.05), 0.0, 0.22), 0.04)
    P = dc_pull(dc_body(8.0, 0.0, 0.0, heel=0.03), 0.42)
    C = dc_shoulder(dc_body(45.0, 4.0))
    R = dc_shoulder(dc_body(4.0, 2.0))
    H = dv_arms(dc_body(5.0, 4.0), 0.0, 0.22)
    D = dv_arms(dc_body(60.0, 45.0), 0.0, 0.33)
    keys = [(0, 'S', S), (5, 'E1', E1), (10, 'X', X), (14, 'P', P), (19, 'C', C), (34, 'R', R), (40, 'R1', R),
            (48, 'H', H), (58, 'D', D), (68, 'S2', S)]
    return timed(keys, 84)


_DC, _DC_KEYS = dc_poses()
mv('ex-dumbbell-clean', _DC,
   ('Zwei 15-kg-Kurzhanteln längs neben den Füßen (Neutralgriff, Griffmitten 29 cm neben der Mitte, auf Höhe der '
    'Fußmitte); Stand schulterbreit; Knie 117°, Rumpf 67° vor (Rücken 23°), Hüfte 149°, Arme gestreckt an den Griffen.',
    {'X': 'Streckung explosiv: Hüfte und Knie gestreckt, Fersen 5 cm hoch, Schultern hoch; Hanteln nah an den Beinen.',
     'P': 'Ziehen: Ellbogen hoch und außen, Hanteln auf Brusthöhe.',
     'C': 'Fangen: Ellbogen nach vorn herum, Hanteln auf den vorderen Schultern (Griffe 144 cm), Viertelkniebeuge '
          '(Knie 45°).',
     'R': 'Aufrichten; dann zurück über die Oberschenkel zum Boden.'},
    'Rücken.',
    'Curl aus den Armen.'),
   seq_of(_DC_KEYS),
   {'cam': [-2.4, -2.8, 1.10], 'target': [0.0, 0.0, 0.85], 'lens': 30},
   props=[o for sd in 'LR' for o in _GR_DB('DB' + sd)],
   soll={'S': {'knieR': (117, 3)}, 'C': {'knieR': (45, 3)}})


# ---------- #2272 Power Clean mit Kurzhanteln aus dem Hang ----------
# Zwei 12,5-kg-Kurzhanteln quer im Obergriff vor den Oberschenkeln (Griffmitten 19 cm neben der Mitte, sonst stoßen
# die inneren Köpfe zusammen). Hüfte zurück bis knapp über die Knie (Knie 25°), Streckung mit Fersen hoch, Ellbogen
# hoch, dann nach vorn herum: Hanteln quer auf den vorderen Schultern, kleine Kniebeuge; aufrichten, zurück.
HP_GX = 0.19


def hp_poses():
    T = dv_arms(dc_body(4.0, 2.0, 0.0), 15.0, HP_GX)
    H = dv_arms(dc_body(25.0, 60.0), 5.0, HP_GX)
    X = shrug(dv_arms(dc_body(4.0, -3.0, 0.0, heel=0.05), 15.0, HP_GX), 0.04)
    P = dc_pull(dc_body(8.0, 0.0, 0.0, heel=0.03), 0.40, 0.16, HP_GX)
    C = dc_shoulder(dc_body(40.0, 4.0), 0.10, 0.05, HP_GX)
    R = dc_shoulder(dc_body(4.0, 2.0), 0.10, 0.05, HP_GX)
    keys = [(0, 'T', T), (12, 'H', H), (18, 'X', X), (21, 'P', P), (26, 'C', C), (36, 'R', R), (44, 'R1', R),
            (58, 'T2', T)]
    return timed(keys, 72)


def _GR_DBX(pt):
    from ablauf_anti_rotation import dumbbell_props
    return dumbbell_props(pt, 0.34, 0.10, 0.055, axis='x')        # 12,5 kg: 34 cm, Köpfe 11 × 10 cm, quer


_HP, _HP_KEYS = hp_poses()
mv('ex-dumbbell-hang-power-cleans', _HP,
   ('Stand hüftbreit; zwei 12,5-kg-Kurzhanteln quer im Obergriff vor den Oberschenkeln (Griffmitten 19 cm neben der '
    'Mitte, 85 cm hoch), Arme gestreckt.',
    {'H': 'Senken: Hüfte zurück, Knie 25°, Rumpf 60° vor; Hanteln 50 cm, knapp über den Knien.',
     'X': 'Streckung: Hüfte und Knie explosiv gestreckt, Fersen 5 cm hoch, Schultern hoch.',
     'C': 'Fang: Ellbogen nach vorn, Hanteln quer auf den vorderen Schultern (Griffe 144 cm), Viertelkniebeuge '
          '(Knie 40°).',
     'R': 'Aufrichten (Griffe 149 cm), dann zurück vor die Oberschenkel.'},
    'Rücken.',
    'Curl.'),
   seq_of(_HP_KEYS),
   {'cam': [-3.2, -1.5, 1.10], 'target': [0.0, -0.05, 0.95], 'lens': 30},
   props=[o for sd in 'LR' for o in _GR_DBX('DB' + sd)],
   soll={'H': {'knieR': (25, 3)}, 'C': {'knieR': (40, 3)}})


# ---------- #2273 Hang Clean unter den Knien ----------
# Start im Hang: Stange 39 cm (knapp unter den Kniescheiben). Mit Knie 45° und Rücken 40° hinge die Stange an
# gestreckten Armen 56 cm hoch, also über den Knien; unter die Knie kommt sie erst mit Knie 60°, Rumpf 62° vor
# (Rücken 26°), Hüfte 108°. Dann Zug, Fang und Aufstehen wie #2264, zurück über die Oberschenkel in den Hang.
HK_START = (60.0, 62.0, 0.20, 0.0)


def hk_poses():
    t0 = (46.0, 38.0, -0.04, 0.0)
    x0 = (5.0, -5.0, 0.02, 0.08)
    S = lb_pull(*HK_START[:3])
    U = lb_bar(lb_body(40.0, 6.0, 0.04, **CP_WIDE), [0.0, LB_Y - 0.02, 1.05], LB_GX, 'high')
    C = lb_rack_at(*FB_LOW, **CP_WIDE)
    T = lb_rack_at(4.0, 2.0, **CP_WIDE)
    h0 = (20.0, 25.0, 0.12, 0.0)
    keys = [(0, 'S', S)] + lb_path(2, 6, HK_START, t0, step=2, name='A') + lb_path(6, 8, t0, x0, step=2, name='E') + \
        [(8, 'X', lb_pull(*x0[:3], heel=x0[3])), (12, 'U', U), (20, 'C', C), (23, 'C1', C)] + \
        lb_rack_path(26, 60, FB_LOW, (4.0, 2.0), step=4, name='R', **CP_WIDE) + \
        [(60, 'T', T), (64, 'T1', T), (76, 'H', lb_pull(*h0[:3]))] + lb_path(80, 90, h0, HK_START, step=3, name='M') + \
        [(90, 'S2', S)]
    return timed(keys, 96)


_HK, _HK_KEYS = hk_poses()
mv('ex-hang-clean-below-the-knees', _HK,
   ('Langhantel 60 kg (Bumper) im Hang: Stand hüftbreit, Hakengriff 55 cm, Arme gestreckt; Stange 39 cm (knapp unter '
    'den Kniescheiben), Knie 60°, Rumpf 62° vor, Hüfte 108°, Schultern vor der Stange.',
    {'X': 'Zug: Knie unter die Stange, volle Streckung (Fersen 8 cm, Schultern hoch), Stange an der Leiste 94 cm.',
     'U': 'Die Stange steigt mit Schwung bis 105 cm; Füße schulterbreit, Ellbogen hoch und herum.',
     'C': 'Fang in der tiefen Frontkniebeuge, Stange 84 cm.',
     'T': 'Aufstehen (Stange 147 cm), dann zurück über die Oberschenkel in den Hang unter den Knien.'},
    'Rücken.',
    'Stange schwingt nach vorn.'),
   seq_of(_HK_KEYS),
   {'cam': [-4.0, -1.5, 1.00], 'target': [0.0, -0.05, 0.85], 'lens': 30},
   props=platform() + _GR.langhantel('BB', scheibe=CL_PLATE),
   soll={'S': {'knieR': (60, 2)}, 'C': {'knieR': (140, 3)}})


# ---------- Reißen: Baukasten ----------
SN_GX = 0.60                   # Reißgriff 120 cm
SN_CATCH = (115.0, 22.0, 0.06)  # Überkopfkniebeuge mit Stange 141 cm über der Fußmitte
SN_V = (80.0, 14.0, 0.05, -0.22, 1.50)  # Stange vor der Stirn vorbei


def sn_over(knee, lean, hy, head=None, **kw):
    kw = dict(CP_WIDE, **kw)
    return lb_over(lb_body(knee, lean, hy, head=head, **kw), bar_y=LB_Y, gx=SN_GX)


def sn_over_path(f0, f1, a, b, step=4, name='O'):
    out = []
    for f in range(f0, f1, step):
        t = (f - f0) / (f1 - f0)
        v = [a[i] + (b[i] - a[i]) * t for i in range(3)]
        out.append((f, '%s%d' % (name, f), sn_over(*v)))
    return out


def sn_lower():
    """Absenken nach dem Reißen: Stange vor dem Gesicht (Kopf zurück), dann an die Oberschenkel."""
    F = lb_bar(lb_body(4.0, 0.0, 0.0, head=-15.0, **CP_WIDE), [0.0, LB_Y - 0.08, 1.55], SN_GX, 'out')
    G2 = lb_bar(lb_body(4.0, 0.0, 0.0, head=-8.0, **CP_WIDE), [0.0, LB_Y - 0.10, 1.25], SN_GX, 'out')
    return F, G2


def sn_turnover():
    """Unter die Stange: Ellbogen hoch (Stange auf Brusthöhe), dann Stange vor der Stirn vorbei (Kopf zurück)."""
    U = lb_bar(lb_body(30.0, 4.0, 0.03, head=-12.0, **CP_WIDE), [0.0, LB_Y - 0.03, 1.30], SN_GX, 'high')
    V = lb_bar(lb_body(SN_V[0], SN_V[1], SN_V[2], head=-18.0, **CP_WIDE), [0.0, SN_V[3], SN_V[4]], SN_GX, 'high')
    return U, V


# ---------- #2274 Reißen aus dem Hang unter den Knien ----------
# Griff 120 cm. Mit Knie 50° und Rücken 35° hinge die Stange an den gestreckten Armen 68 cm hoch (über den Knien);
# 41 cm (knapp unter den Knien) erst mit Knie 78°, Rumpf 69° vor (Rücken 21°). Zug an den Oberschenkeln zur Leiste,
# volle Streckung, unter die Stange in die Überkopfkniebeuge (Stange 141 cm), aufstehen (186 cm), zurück in den Hang.
HS_START = (78.0, 69.0, 0.24, 0.0)


def hs_poses():
    t0 = (46.0, 38.0, -0.04, 0.0)
    x0 = (5.0, -5.0, 0.02, 0.08)
    S = lb_pull(*HS_START[:3], gx=SN_GX)
    U, V = sn_turnover()
    C = sn_over(*SN_CATCH)
    O = sn_over(4.0, 0.0, 0.0)
    F, G2 = sn_lower()
    h0 = (8.0, 6.0, 0.02, 0.0)
    keys = [(0, 'S', S)] + lb_path(2, 7, HS_START, t0, step=2, gx=SN_GX, name='A') + \
        lb_path(7, 10, t0, x0, step=3, gx=SN_GX, name='E') + \
        [(10, 'X', lb_pull(*x0[:3], gx=SN_GX, heel=x0[3])), (14, 'U', U), (17, 'V', V), (21, 'C', C), (25, 'C1', C)] + \
        sn_over_path(28, 60, SN_CATCH, (4.0, 0.0, 0.0), step=4, name='R') + \
        [(60, 'O', O), (66, 'O1', O), (72, 'F', F), (77, 'G', G2), (84, 'H', lb_pull(*h0[:3], gx=SN_GX))] + \
        lb_path(88, 100, h0, HS_START, step=3, gx=SN_GX, name='M') + [(100, 'S2', S)]
    return timed(keys, 108)


_HS, _HS_KEYS = hs_poses()
mv('ex-hang-snatch-below-knees', _HS,
   ('Langhantel 60 kg (Bumper) im Hang: Stand hüftbreit, Reißgriff 120 cm, Arme gestreckt; Stange 41 cm (knapp unter '
    'den Knien), Knie 78°, Rumpf 69° vor (Rücken 21°), Schultern vor der Stange.',
    {'X': 'Zug: Knie unter die Stange, Stange an den Oberschenkeln zur Leiste, volle Streckung (Fersen 8 cm), '
          'Stange 112 cm.',
     'V': 'Unter die Stange: Ellbogen hoch, Kopf zurück, die Stange geht vor der Stirn vorbei; Füße schulterbreit.',
     'C': 'Fang in der Überkopfkniebeuge (Knie 115°), Arme gestreckt, Stange 141 cm über der Fußmitte.',
     'O': 'Aufstehen, Stange 186 cm; dann vor dem Gesicht vorbei zurück in den Hang.'},
    'Rücken.',
    'Stange vom Körper weg.'),
   seq_of(_HS_KEYS),
   {'cam': [-4.4, -1.5, 1.10], 'target': [0.0, -0.05, 1.00], 'lens': 30},
   props=platform() + _GR.langhantel('BB', scheibe=CL_PLATE),
   soll={'S': {'knieR': (78, 2)}, 'C': {'knieR': (115, 3)}})


# ---------- #2275 Reißen aus dem Hang ----------
# Start mit der Stange an den Oberschenkeln (Knie 20°, Rumpf 30° vor), Reißgriff 120 cm; Streckung, unter die Stange,
# Fang in der Überkopfkniebeuge, aufstehen, zurück an die Oberschenkel.
HN_START = (20.0, 30.0, 0.08, 0.0)


def hn_poses():
    x0 = (5.0, -5.0, 0.02, 0.08)
    S = lb_pull(*HN_START[:3], gx=SN_GX)
    U, V = sn_turnover()
    C = sn_over(*SN_CATCH)
    O = sn_over(4.0, 0.0, 0.0)
    F, G2 = sn_lower()
    keys = [(0, 'S', S)] + lb_path(2, 6, HN_START, x0, step=2, gx=SN_GX, name='E') + \
        [(6, 'X', lb_pull(*x0[:3], gx=SN_GX, heel=x0[3])), (9, 'U', U), (12, 'V', V), (17, 'C', C), (20, 'C1', C)] + \
        sn_over_path(23, 53, SN_CATCH, (4.0, 0.0, 0.0), step=4, name='R') + \
        [(53, 'O', O), (58, 'O1', O), (64, 'F', F), (70, 'G', G2)] + \
        lb_path(76, 92, (8.0, 6.0, 0.02, 0.0), HN_START, step=4, gx=SN_GX, name='M') + [(92, 'S2', S)]
    return timed(keys, 96)


_HN, _HN_KEYS = hn_poses()
mv('ex-hang-snatch', _HN,
   ('Langhantel 60 kg (Bumper): Stand hüftbreit, Reißgriff 120 cm, Arme gestreckt; Knie 20°, Rumpf 30° vor (Hüfte '
    '46°), Stange am oberen Oberschenkel 91 cm; Schultern vor der Stange.',
    {'X': 'Streckung: Stange zur Leiste, Hüfte und Knie gestreckt, Fersen 8 cm, Stange 112 cm.',
     'V': 'Unter die Stange: Ellbogen hoch, Kopf zurück, Füße schulterbreit.',
     'C': 'Fang in der Überkopfkniebeuge (Knie 115°), Stange 141 cm.',
     'O': 'Aufstehen, Stange 186 cm; zurück vor die Oberschenkel.'},
    'Rücken.',
    'Armzug zu früh.'),
   seq_of(_HN_KEYS),
   {'cam': [-4.4, -1.5, 1.10], 'target': [0.0, -0.05, 1.00], 'lens': 30},
   props=platform() + _GR.langhantel('BB', scheibe=CL_PLATE),
   soll={'S': {'knieR': (20, 2), 'rumpf': (30, 3)}, 'C': {'knieR': (115, 3)}})


# ---------- #2276 Hang Clean ----------
# Start an den Oberschenkeln (Knie 20°, Rumpf 25° vor: Stange 76 cm), Hüfte zurück bis 59 cm (Knie 30°, Rumpf 50°),
# Streckung, Fang in der halben Kniebeuge (Knie 80°, Becken 73 cm), aufrichten, zurück an die Oberschenkel.
HG_START = (20.0, 25.0, 0.06, 0.0)
HG_LOW = (30.0, 50.0, 0.16, 0.0)
HG_CATCH = (80.0, 6.0)


def hg_poses():
    x0 = (5.0, -5.0, 0.02, 0.08)
    S = lb_pull(*HG_START[:3])
    U = lb_bar(lb_body(20.0, 4.0, 0.03, **CP_WIDE), [0.0, LB_Y - 0.02, 1.18], LB_GX, 'high')
    C = lb_rack_at(*HG_CATCH, **CP_WIDE)
    T = lb_rack_at(4.0, 2.0, **CP_WIDE)
    keys = [(0, 'S', S)] + lb_path(3, 10, HG_START, HG_LOW, step=3, name='D') + [(10, 'L', lb_pull(*HG_LOW[:3]))] + \
        lb_path(12, 15, HG_LOW, x0, step=3, name='E') + \
        [(15, 'X', lb_pull(*x0[:3], heel=x0[3])), (19, 'U', U), (24, 'C', C), (27, 'C1', C)] + \
        lb_rack_path(30, 44, HG_CATCH, (4.0, 2.0), step=4, name='R', **CP_WIDE) + \
        [(44, 'T', T), (50, 'T1', T)] + lb_path(60, 70, (8.0, 6.0, 0.02, 0.0), HG_START, step=5, name='M')
    keys.insert(-2, (56, 'H', lb_pull(8.0, 6.0, 0.02)))
    return timed(keys, 72)


_HG, _HG_KEYS = hg_poses()
mv('ex-hangclean', _HG,
   ('Langhantel 60 kg (Bumper): Stand hüftbreit, Obergriff 55 cm, Arme gestreckt; Knie 20°, Rumpf 25° vor (Hüfte 39°), '
    'Stange an den Oberschenkeln 76 cm; Schultern knapp vor der Stange.',
    {'L': 'Senken: Hüfte zurück (Knie 30°, Rumpf 50° vor), Stange gleitet an den Oberschenkeln bis 59 cm.',
     'X': 'Streckung: Hüfte, Knie und Sprunggelenke explosiv (Fersen 8 cm), Schultern hoch.',
     'U': 'Unter die Stange: Ellbogen hoch und herum, Füße auf Schulterbreite.',
     'C': 'Fang auf den Schultern in der halben Kniebeuge (Knie 80°, Becken 73 cm, Stange 126 cm).',
     'T': 'Aufrichten (147 cm), dann zurück vor die Oberschenkel.'},
    'Rücken neutral.',
    'Armbeuge vor der Streckung (Curl).'),
   seq_of(_HG_KEYS),
   {'cam': [-4.0, -1.5, 1.00], 'target': [0.0, -0.05, 0.90], 'lens': 30},
   props=platform() + _GR.langhantel('BB', scheibe=CN_PLATE),
   soll={'S': {'knieR': (20, 2)}, 'C': {'knieR': (80, 3)}})


# ---------- Stange hinten auf den Schultern (Reißgriff) ----------
def lb_back(p, gx=SN_GX, back=0.05, up=0.04):
    """Stange auf dem oberen Trapez: back hinter und up über der Mitte der Schultergelenke; Ellbogen unten hinten."""
    S = [joint(p, 'upperarm' + sd) for sd in 'LR']
    m = [(S[0][i] + S[1][i]) / 2 for i in range(3)]
    return lb_set(p, [m[0], m[1] + back, m[2] + up], gx, pole=lambda sx: [sx * 0.5, 0.6, -1.0])


def lb_back_at(knee, lean, gx=SN_GX, heel=0.0, head=None, **kw):
    """Stange hinten über der Fußmitte: Becken so weit zurück, dass die Stange über LB_Y liegt."""
    kw = dict(CP_WIDE, **kw)
    hy = _bisect(lambda h: lb_back(lb_body(knee, lean, h, heel=heel, head=head, **kw), gx)['BBy'] - LB_Y, -0.3, 0.4, 30)
    return lb_back(lb_body(knee, lean, hy, heel=heel, head=head, **kw), gx)


# ---------- #2277 Heaving Snatch Balance ----------
# Leere Stange 20 kg hinten auf dem Trapez (147 cm), Reißgriff 120 cm, Füße schulterbreit 20° auswärts. Dip (Knie 30°),
# Anstoß: die Stange springt 8 cm von den Schultern; die Arme drücken sich darunter, der Kopf geht vor, der Körper
# sinkt in die Überkopfkniebeuge (Stange 141 cm); die Füße bleiben stehen. Aufstehen, zurück auf den Rücken.
HB_HEAD = 22.0


def hb_bar(p, z, back=0.15):
    """Stange frei hinter dem Kopf: back hinter dem Kopfgelenk, Höhe z."""
    return lb_bar(p, [0.0, joint(p, 'head')[1] + back, z], SN_GX, 'out')


def hb_poses(v2=(60.0, 14.0, 0.0, 1.70, 22.0), back=0.15):
    S = lb_back_at(4.0, 6.0)
    D = lb_back_at(30.0, 8.0, head=12.0)
    m = S['BBy']
    V = hb_bar(lb_body(3.0, 4.0, -0.06, heel=0.03, head=HB_HEAD, **CP_WIDE), S['BBz'] + 0.08)
    V2 = hb_bar(lb_body(v2[0], v2[1], v2[2], head=v2[4], **CP_WIDE), v2[3], back)
    C = sn_over(*SN_CATCH)
    O = sn_over(4.0, 0.0, 0.0)
    B0 = hb_bar(lb_body(4.0, 6.0, -0.06, head=22.0, **CP_WIDE), 1.82, 0.16)
    B1 = hb_bar(lb_body(4.0, 8.0, -0.06, head=22.0, **CP_WIDE), 1.66)
    keys = [(0, 'S', S), (6, 'D', D), (10, 'V', V), (15, 'V2', V2), (22, 'C', C), (26, 'C1', C)] + \
        sn_over_path(30, 60, SN_CATCH, (4.0, 0.0, 0.0), step=4, name='R') + \
        [(60, 'O', O), (66, 'O1', O), (71, 'B0', B0), (77, 'B1', B1), (84, 'S2', S)]
    return timed(keys, 108)


_HB, _HB_KEYS = hb_poses()
mv('ex-heaving-snatch-balance', _HB,
   ('Leere Langhantel 20 kg hinten auf dem oberen Trapez (147 cm), Reißgriff 120 cm; Füße schulterbreit, 20° auswärts.',
    {'D': 'Dip: Knie 30°, Rumpf aufrecht.',
     'V': 'Anstoß: die Stange springt 8 cm von den Schultern (155 cm), der Kopf geht vor.',
     'C': 'Darunter: Arme strecken, der Körper sinkt in die Überkopfkniebeuge (Knie 115°), Stange 141 cm; die Füße '
          'bleiben stehen.',
     'O': 'Aufstehen (186 cm), Stange hinter dem Kopf zurück auf den Rücken.'},
    'Füße.',
    'Füße springen (das ist Snatch Balance).'),
   seq_of(_HB_KEYS),
   {'cam': [-4.2, -1.0, 1.10], 'target': [0.0, -0.05, 1.05], 'lens': 30},
   props=_GR.langhantel('BB', scheibe=None),
   soll={'D': {'knieR': (30, 2)}, 'C': {'knieR': (115, 3)}})


# ---------- #2278 High Pull ----------
# Langhantel 30 kg (Bumper 5 kg Ø 45 cm), Obergriff 55 cm. Stange 42 cm knapp unter den Knien geht erst mit Knie 57°,
# Rumpf 61° vor (Hüfte 104°); Streckung mit Fersen 4 cm, Ellbogen ziehen nach außen oben (154 cm), Stange 135 cm vor
# dem Brustbein; kontrolliert zurück unter die Knie.
HL_START = (57.0, 61.0, 0.19, 0.0)
HL_PLATE = (0.225, 0.03, '#9AA0A8')   # 5-kg-Technikscheibe


def hl_poses():
    x0 = (5.0, -5.0, 0.02, 0.04)
    S = lb_pull(*HL_START[:3])
    t0 = (46.0, 38.0, -0.04, 0.0)
    P = lb_set(lb_body(4.0, 0.0, 0.0, heel=0.04), [0.0, LB_Y - 0.04, 1.35], LB_GX,
               pole=lambda sx: [sx * 1.0, 0.2, 0.3])
    P1 = lb_set(lb_body(4.0, 0.0, 0.0, heel=0.04), [0.0, LB_Y - 0.03, 1.10], LB_GX,
                pole=lambda sx: [sx * 1.0, 0.2, 0.6])
    h0 = (8.0, 6.0, 0.02, 0.0)
    keys = [(0, 'S', S)] + lb_path(2, 5, HL_START, t0, step=3, name='A') + lb_path(5, 7, t0, x0, step=2, name='E') + \
        [(7, 'X', lb_pull(*x0[:3], heel=x0[3])), (11, 'P1', P1), (14, 'P', P), (20, 'P2', P), (32, 'P3', P1),
         (42, 'H', lb_pull(*h0[:3]))] + lb_path(48, 66, h0, HL_START, step=4, name='M') + [(66, 'S2', S)]
    return timed(keys, 72)


_HL, _HL_KEYS = hl_poses()
mv('ex-high-pull', _HL,
   ('Langhantel 30 kg, Stand hüftbreit, Obergriff 55 cm, Arme gestreckt; Stange 42 cm knapp unter den Knien; Knie 57°, '
    'Rumpf 61° vor (Hüfte 104°), Rücken gerade.',
    {'X': 'Streckung: Stange an den Oberschenkeln zur Leiste, Hüfte und Knie gestreckt, Fersen 4 cm.',
     'P': 'Hochziehen: Ellbogen nach außen oben über Schulterhöhe (154 cm), Stange 135 cm vor dem Brustbein.',
     'H': 'Senken: Stange kontrolliert über die Oberschenkel zurück unter die Knie.'},
    'Rumpf aufrecht oben.',
    'Stange vom Körper weg.'),
   seq_of(_HL_KEYS),
   {'cam': [-3.4, -2.2, 1.20], 'target': [0.0, -0.05, 0.90], 'lens': 30},
   props=_GR.langhantel('BB', scheibe=HL_PLATE),
   soll={'S': {'knieR': (57, 2)}})


# ---------- #2279 Jerk Balance ----------
# Stange 30 kg vorn auf den Schultern, Schrittstellung: links 15 cm vor, rechts 35 cm zurück auf dem Ballen. Dip (vorn
# Knie 55°: Becken 10 cm tiefer), Drive, der linke Fuß springt flach auf 50 cm vor (Schienbein senkrecht, Knie 70°),
# die Stange geht mit gestreckten Armen über das Becken; der hintere Fuß bleibt stehen, sein Knie beugt sich 89°.
# Halten, Stange zurück auf die Schultern, linker Fuß zurück.
def jb_mid(p):
    return (joint(p, 'thighL')[1] + joint(p, 'thighR')[1]) / 2


def jb_poses():
    from ablauf_lib import turn
    S = lb_rack(lb_split(fy=0.15, by=0.35, knee=8.0, vertical=False), low=JK_LOW)
    D = lb_rack(lb_split(fy=0.15, by=0.35, knee=55.0, vertical=False), low=JK_LOW)
    v = lb_split(fy=0.15, by=0.35, knee=5.0, vertical=False, back_heel=0.14)
    V = lb_bar(turn(v, ['neck', 'head'], -20.0, 'x'), [0.0, S['BBy'] - 0.04, S['BBz'] + 0.10], LB_GX, 'front')
    w = lb_split(fy=0.32, by=0.35, knee=35.0, vertical=False, up=0.05)
    W = lb_bar(turn(w, ['neck', 'head'], -20.0, 'x'), [0.0, jb_mid(w) - 0.06, 1.62], LB_GX, 'out')
    k = lb_split(fy=0.50, by=0.35, knee=70.0)
    K = lb_over(k, bar_y=jb_mid(k))
    L = lb_bar(turn(k, ['neck', 'head'], -20.0, 'x'), [0.0, jb_mid(k) - 0.10, 1.40], LB_GX, 'front')
    R = lb_rack(k, low=JK_LOW)
    f = lb_split(fy=0.32, by=0.35, knee=40.0, vertical=False, up=0.05)
    F = lb_rack(f, low=JK_LOW)
    keys = [(0, 'S', S), (7, 'D', D), (10, 'V', V), (13, 'W', W), (17, 'K', K), (36, 'K1', K), (44, 'L', L),
            (50, 'R', R), (58, 'F', F), (64, 'S2', S)]
    return timed(keys, 84)


_JB, _JB_KEYS = jb_poses()
mv('ex-jerk-balance', _JB,
   ('Langhantel 30 kg in der Frontposition (Stange 143 cm), Griff 55 cm; Schrittstellung: linker Fuß 15 cm vor, '
    'rechter 35 cm zurück auf dem Ballen; Rumpf senkrecht.',
    {'D': 'Dip: beide Knie beugen (vorn 55°), Becken 10 cm tiefer.',
     'K': 'Drive und Schritt: der linke Fuß springt flach auf 50 cm vor (Schienbein senkrecht, Knie 70°), die Stange '
          'geht mit gestreckten Armen über das Becken (176 cm); der hintere Fuß bleibt stehen, sein Knie beugt sich '
          '89° (Becken 65 cm).',
     'R': 'Halten; Stange zurück auf die Schultern, linker Fuß zurück auf 15 cm.'},
    'Hinterer Fuß, Rumpf senkrecht.',
    'Körper wandert nach hinten.'),
   seq_of(_JB_KEYS),
   {'cam': [-4.2, -1.2, 1.30], 'target': [0.0, -0.05, 1.05], 'lens': 30},
   props=_GR.langhantel('BB', scheibe=HL_PLATE),
   soll={'D': {'knieL': (55, 2)}, 'K': {'knieL': (70, 2)}})


# ---------- #2280 Jerk Dip Squat ----------
# Stange 100 kg in der Stoßposition (Ellbogen tiefer, 147 cm), Füße unter den Hüften. Dip mit Knie 30°, Rumpf
# senkrecht: das Becken sinkt dabei nur 3 cm (für 12 cm bräuchte es Knie 57°); Pause, kräftig zurück in den Stand.
JS_PLATE = (0.225, 0.11, '#C8102E')


def js_poses():
    R = lb_rack_at(4.0, 0.0, low=JK_LOW)
    D = lb_rack_at(30.0, 0.0, low=JK_LOW)
    keys = [(0, 'R', R), (6, 'R0', R), (25, 'D', D), (30, 'D1', D), (42, 'R1', R)]
    return timed(keys, 48)


_JS, _JS_KEYS = js_poses()
mv('ex-jerk-dip-squat', _JS,
   ('Langhantel 100 kg in der Stoßposition auf den vorderen Schultern (Stange 147 cm, am Hals), Ellbogen etwas tiefer, '
    'Griff 55 cm; Füße unter den Hüften; Rumpf senkrecht.',
    {'D': 'Dip: Knie beugen 30° und wandern nach vorn außen über die Zehen, Becken 3 cm tiefer, Rumpf senkrecht; Pause.',
     'R1': 'Kräftig zurück in den Stand, Fersen bleiben unten.'},
    'Rumpf, Ellbogen.',
    'Hüfte schiebt nach hinten.'),
   seq_of(_JS_KEYS),
   {'cam': [-4.0, -1.0, 1.20], 'target': [0.0, -0.05, 1.00], 'lens': 30},
   props=_GR.langhantel('BB', scheibe=JS_PLATE),
   soll={'D': {'knieR': (30, 2), 'rumpf': (0, 3)}})


# ---------- #2281 Stoßen (Jerk) ----------
# Stoßen wie in #2265 (jk_poses), dann Stange vor dem Gesicht vorbei (Kopf zurück) auf die Schultern.
def je_poses():
    keys = jk_poses(0)
    O = keys[-1][2]
    O2 = lb_bar(lb_body(6.0, 0.0, 0.0, head=-15.0), [0.0, LB_Y - 0.06, 1.62], LB_GX, 'front')
    R1 = lb_rack_at(4.0, 2.0, low=JK_LOW)
    keys += [(46, 'O1', O), (56, 'O2', O2), (66, 'R1', R1)]
    return timed(keys, 96)


_JE, _JE_KEYS = je_poses()
mv('ex-jerk', _JE,
   ('Langhantel 60 kg (Bumper) aus dem Rack in der Frontposition (Stange 147 cm), Griff 55 cm, Ellbogen tiefer als beim '
    'Umsetzen; Füße hüftbreit, Fußspitzen 10° außen; Rumpf senkrecht.',
    {'D': 'Dip: Knie 30°, Becken 3 cm tiefer, Rumpf senkrecht.',
     'V': 'Drive: Knie strecken, Fersen 3 cm hoch, die Stange springt von den Schultern (155 cm), Kopf zurück.',
     'K': 'Ausfallschritt-Fang: links 50 cm vor (Schienbein senkrecht, Knie 70°), rechts 64 cm zurück auf dem Ballen '
          '(Knie 25°); Stange mit gestreckten Armen 176 cm über dem Becken.',
     'F1': 'Vorderer Fuß 20 cm zurück, dann der hintere vor; Stand, Stange 205 cm.',
     'R1': 'Senken: Stange vor dem Gesicht vorbei zurück auf die Schultern.'},
    'Rumpf senkrecht, Stange über dem Becken.',
    'Wie beim Stoßen.'),
   seq_of(_JE_KEYS),
   {'cam': [-4.2, -1.5, 1.10], 'target': [0.0, -0.05, 1.05], 'lens': 30},
   props=_GR.langhantel('BB', scheibe=CN_PLATE),
   soll={'K': {'knieL': (70, 2), 'knieR': (25, 3)}, 'D': {'knieR': (30, 2)}})


# ---------- #2282 Kettlebell Clean (einarmig, rechts) ----------
KC_X, KC_OUT = 0.17, 15.0


def kc_body(knee, lean, hy=None, heel=0.0):
    return st_body(knee, lean, KC_X, KC_OUT, hy, heel)


def kc_free_left(p, phi=4.0):
    q = kb_hang_arm(p, 'L', phi, 0.20)
    return {k: v for k, v in q.items() if not k.startswith('KBL')}


KC_START = (55.0, 75.0, 0.30)
KC_BACK = (35.0, 75.0, -48.0)


def kc_poses():
    from ablauf_lib import hand_to
    s = kc_free_left(kc_body(*KC_START))
    g = [0.0, -0.30, 0.105 + KB_DROP]
    S = arm_exact(s, 'R', g, [-0.6, 0.3, 0.2])
    S = dict(S, KBRx=g[0], KBRy=g[1], KBRz=0.105)
    B = kc_free_left(kb_hang_arm(kc_body(*KC_BACK[:2]), 'R', KC_BACK[2], 0.0), -10.0)
    H = kc_free_left(kb_hang_arm(kc_body(12.0, 25.0), 'R', 8.0, 0.05))
    P = kc_free_left(kb_pull_arm(kc_body(6.0, 4.0), 'R', 0.30, fwd=0.12, gx=0.06))
    Q = kc_free_left(kb_pull_arm(kc_body(5.0, 3.0), 'R', 0.40, fwd=0.17, gx=0.10))
    C = kc_free_left(kb_rack_arm(kc_body(4.0, 2.0), 'R'))
    Dp = lerp_pose(C, H, 0.4)                                           # Kugel rollt außen vom Unterarm
    from lib import fk
    w = fk(Dp, ROOT0)['forearmR'][1]
    Dp.update(KBRx=w[0] - 0.12, KBRy=w[1] - 0.06, KBRz=w[2] - 0.05)
    keys = [(0, 'S', S), (4, 'S1', S), (12, 'B', B), (16, 'H', H), (19, 'P', P), (21, 'Q', Q), (24, 'C', C), (32, 'C1', C),
            (35, 'Dp', Dp), (38, 'H2', H), (45, 'B2', B), (54, 'S2', S)]
    return timed(keys, 60)


_KC, _KC_KEYS = kc_poses()
mv('ex-kb-clean', _KC,
   ('Kettlebell 16 kg 30 cm vor den Sprunggelenken; Stand etwas breiter als hüftbreit (Sprunggelenke 34 cm '
    'auseinander), Fußspitzen 15° außen; Knie 55°, Rumpf 75° vor (Hüfte 127°), rechte Hand am Henkel.',
    {'B': 'Rückschwung zwischen den Oberschenkeln, Unterarm an der Innenseite: Kugel 23 cm hinter den Sprunggelenken, '
          '34 cm hoch.',
     'P': 'Hüftstreckung: die Kettlebell steigt nah am Körper, der Ellbogen bleibt am Körper.',
     'C': 'Einwickeln: Hand dreht um den Henkel, die Kugel legt sich auf den Unterarm; Rack: Hand vor dem Brustbein '
          '(Griff 141 cm), Ellbogen an den Rippen.',
     'H2': 'Zurück: die Kettlebell fällt aus dem Rack zwischen die Beine und wird abgestellt.'},
    'Ellbogen am Körper; Kugel schlägt nicht.',
    'Kettlebell schlägt auf den Unterarm; Schwung weit vor dem Körper.'),
   seq_of(_KC_KEYS),
   {'cam': [-2.6, -2.6, 1.10], 'target': [0.0, -0.05, 0.80], 'lens': 30},
   props=kb_rack_props('R', KB_YELLOW),
   soll={'S': {'knieR': (55, 3)}})


# ---------- #2283 Kettlebell Clean and Press (rechts) ----------
# Clean wie #2282, dann Drücken: Kugel dreht außen um den Unterarm nach hinten, der Arm streckt sich senkrecht neben
# dem Ohr (Kugel hinten auf dem Unterarm), zurück ins Rack und wie beim Clean zurückschwingen.
def kq_poses():
    K, _ = kc_poses()
    M1 = kc_free_left(kb_up_arm(kc_body(4.0, 0.0), 'R', 0.15))
    M2 = kc_free_left(kb_up_arm(kc_body(4.0, 0.0), 'R', 0.35))
    O = kc_free_left(kb_up_arm(kc_body(4.0, 0.0), 'R', 0.70))
    X = lerp_pose(K['C'], M1, 0.5)
    X['KBRx'] -= KP_SWING
    keys = [(0, 'S', K['S']), (4, 'S1', K['S']), (12, 'B', K['B']), (16, 'H', K['H']), (19, 'P', K['P']),
            (21, 'Q', K['Q']), (24, 'C', K['C']), (28, 'C1', K['C']), (31, 'X', X), (34, 'M1', M1), (38, 'M2', M2),
            (43, 'O', O), (46, 'O1', O), (51, 'N2', M2), (56, 'N1', M1), (60, 'X2', X), (67, 'C2', K['C']),
            (71, 'Dp', K['Dp']), (76, 'H2', K['H']), (84, 'B2', K['B']), (92, 'S2', K['S'])]
    return timed(keys, 96)


_KQ, _KQ_KEYS = kq_poses()
mv('ex-kettlebell-clean-and-press', _KQ,
   ('Wie beim Kettlebell Clean: 16 kg 30 cm vor den Sprunggelenken, Knie 55°, Rumpf 75° vor, rechte Hand am Henkel.',
    {'C': 'Clean ins Rack (Griff 141 cm).',
     'O': 'Drücken: Ellbogen löst sich von den Rippen, Unterarm senkrecht, Kugel dreht außen nach hinten; Arm gestreckt '
          'neben dem Ohr, Griff 205 cm, Kugel hinten auf dem Unterarm.',
     'C2': 'Zurück ins Rack, dann zwischen die Beine zurückschwingen und abstellen.'},
    'Beine beim Drücken, Rumpf ohne Seitneigung.',
    'Hohlkreuz beim Drücken.'),
   seq_of(_KQ_KEYS),
   {'cam': [-2.6, -2.6, 1.20], 'target': [0.0, -0.05, 0.95], 'lens': 30},
   props=kb_rack_props('R', KB_YELLOW),
   soll={'O': {'ellbogenR': (0, 4)}})


# ---------- #2284 Kettlebell Dead Clean (rechts) ----------
# Ohne Rückschwung: Kettlebell steht zwischen den Füßen (Kugel 3 cm vor den Sprunggelenken). Mit Knie 60° und Hüfte
# 90° erreicht die Hand den Henkel (32 cm) nicht; Start daher Knie 85°, Rumpf 60° vor (Hüfte 118°). Die Kugel steigt
# senkrecht zwischen den Schienbeinen, dann wie beim Clean ins Rack; zurück auf demselben Weg, Pause am Boden.
DL_START = (85.0, 60.0)


def dl_poses():
    K, _ = kc_poses()
    s = kc_free_left(kc_body(*DL_START))
    g = [0.0, -0.03, 0.105 + KB_DROP]
    S = arm_exact(s, 'R', g, [-0.6, 0.3, 0.2])
    S = dict(S, KBRx=g[0], KBRy=g[1], KBRz=0.105)
    L = kc_free_left(kb_hang_arm(kc_body(55.0, 40.0), 'R', -15.0, 0.0))
    H = kc_free_left(kb_hang_arm(kc_body(12.0, 15.0), 'R', 2.0, 0.05))
    keys = [(0, 'S', S), (4, 'S1', S), (8, 'L', L), (11, 'H', H), (13, 'P', K['P']), (14, 'Q', K['Q']),
            (16, 'C', K['C']), (20, 'C1', K['C']), (23, 'Dp', K['Dp']), (28, 'H2', H), (36, 'L2', L), (46, 'S2', S)]
    return timed(keys, 72)


_DL, _DL_KEYS = dl_poses()
mv('ex-kettlebell-dead-clean', _DL,
   ('Kettlebell 16 kg zwischen den Füßen, Kugel 3 cm vor den Sprunggelenken; Stand etwas breiter als hüftbreit, '
    'Fußspitzen 15° außen; Knie 85°, Rumpf 60° vor (Hüfte 118°), rechte Hand am Henkel.',
    {'L': 'Strecken ohne Rückschwung: die Kugel steigt senkrecht zwischen den Schienbeinen.',
     'P': 'Hüftstreckung: die Kettlebell steigt nah am Körper, der Ellbogen bleibt am Körper.',
     'C': 'Einwickeln ins Rack: Hand vor dem Brustbein (Griff 141 cm), Ellbogen an den Rippen.',
     'H2': 'Abstellen: die Kettlebell fällt aus dem Rack und wird auf demselben Weg zwischen die Füße gestellt; Pause.'},
    'Rücken gerade; kein Rückschwung.',
    'Rückschwung; Kugel schlägt auf den Unterarm.'),
   seq_of(_DL_KEYS),
   {'cam': [-2.6, -2.6, 1.10], 'target': [0.0, -0.05, 0.75], 'lens': 30},
   props=kb_rack_props('R', KB_YELLOW),
   soll={'S': {'knieR': (85, 3)}})


# ---------- #2285 Kettlebell Hang Clean (rechts) ----------
# Start im Hang zwischen den Knien (Kugelmitte 25 cm). Mit Knie 40° und Hüfte 80° hängt die Kugel 20 cm vor den Knien;
# zwischen den Knien erst mit Knie 45°, Rumpf 65° vor (Hüfte 103°), Arm 20° nach hinten. Umsetzen wie beim Clean,
# zurück in den Hang ohne Bodenkontakt, Pause.
KH_START = (45.0, 65.0, -20.0)


def kh_poses():
    K, _ = kc_poses()
    S = kc_free_left(kb_hang_arm(kc_body(*KH_START[:2]), 'R', KH_START[2], 0.0))
    H = kc_free_left(kb_hang_arm(kc_body(12.0, 15.0), 'R', 2.0, 0.05))
    keys = [(0, 'S', S), (3, 'S1', S), (7, 'H', H), (9, 'P', K['P']), (10, 'Q', K['Q']), (12, 'C', K['C']),
            (15, 'C1', K['C']), (18, 'Dp', K['Dp']), (23, 'H2', H), (34, 'S2', S)]
    return timed(keys, 48)


_KH, _KH_KEYS = kh_poses()
mv('ex-kettlebell-hang-clean', _KH,
   ('Kettlebell 16 kg hängt am gestreckten rechten Arm zwischen den Knien (Kugelmitte 25 cm); Stand etwas breiter als '
    'hüftbreit, Fußspitzen 15° außen; Knie 45°, Rumpf 65° vor (Hüfte 103°).',
    {'P': 'Hüftstreckung: die Kettlebell steigt nah am Körper, der Ellbogen bleibt am Körper.',
     'C': 'Einwickeln ins Rack: Hand vor dem Brustbein (Griff 141 cm), Ellbogen an den Rippen.',
     'H2': 'Senken: die Kettlebell fällt aus dem Rack zurück in den Hang zwischen den Knien, ohne Bodenkontakt; Pause.'},
    'Rücken gerade; die Kettlebell berührt den Boden nicht.',
    'Abstellen.'),
   seq_of(_KH_KEYS),
   {'cam': [-2.6, -2.6, 1.10], 'target': [0.0, -0.05, 0.80], 'lens': 30},
   props=kb_rack_props('R', KB_YELLOW),
   soll={'S': {'knieR': (45, 3)}})


# ---------- #2286 Kettlebell Snatch (rechts) ----------
# Start und Rückschwung wie beim Clean (#2282), Zug nah am Körper, die Kugel kippt außen um die Hand und legt sich beim
# Durchstoßen hinten auf den Unterarm (Griff 205 cm); zurück über die Faust und vor dem Körper zwischen die Beine.
def kn_poses():
    from lib import fk
    K, _ = kc_poses()
    fr = kc_free_left
    P = fr(kb_pull_arm(kc_body(6.0, 4.0, heel=0.03), 'R', 0.40, fwd=0.15, gx=0.15))
    Q = fr(kb_up_arm(kc_body(4.0, 0.0), 'R', 0.30, 0.06, 0.06))
    O = fr(kb_up_arm(kc_body(4.0, 0.0), 'R', 0.70))
    F = fr(kb_hang_arm(kc_body(6.0, 6.0), 'R', 80.0, 0.15))
    Y = lerp_pose(P, Q, 0.5)                                            # Kugel kippt außen um die Hand
    w = fk(Y, ROOT0)['forearmR'][1]
    Y['KBRy'], Y['KBRz'] = w[1] - KS_SWING, w[2] + 0.02
    Z = lerp_pose(P, Q, 0.75)                                           # Kugel über der Faust
    w = fk(Z, ROOT0)['forearmR'][1]
    Z['KBRx'], Z['KBRy'], Z['KBRz'] = w[0] - 0.04, w[1] - 0.04, w[2] + 0.17
    Gd = fr(kb_hang_arm(kc_body(5.0, 4.0), 'R', 120.0, 0.16))         # Kugel kippt über die Faust
    e, w = fk(Gd, ROOT0)['forearmR']
    d = [w[i] - e[i] for i in range(3)]
    n = math.sqrt(sum(v * v for v in d))
    Gd['KBRx'], Gd['KBRy'], Gd['KBRz'] = [w[i] + 0.17 * d[i] / n - (0.04 if i == 0 else 0.0) for i in range(3)]
    Gs = fr(kb_hang_arm(kc_body(4.0, 2.0), 'R', 155.0, 0.17))         # erst außen am Handgelenk
    w = fk(Gs, ROOT0)['forearmR'][1]
    Gs['KBRx'], Gs['KBRy'], Gs['KBRz'] = w[0] - 0.13, w[1] + 0.02, w[2] + 0.02
    keys = [(0, 'S', K['S']), (4, 'S1', K['S']), (12, 'B', K['B']), (16, 'H', K['H']), (19, 'P', P), (20, 'Y', Y),
            (21, 'Z', Z), (22, 'Q', Q), (24, 'O', O), (38, 'O1', O), (40, 'Gs', Gs), (43, 'G', Gd), (48, 'F', F),
            (53, 'H2', K['H']), (60, 'B2', K['B']), (70, 'S2', K['S'])]
    return timed(keys, 72)


_KN, _KN_KEYS = kn_poses()
mv('ex-kettlebell-snatch', _KN,
   ('Kettlebell 16 kg 30 cm vor den Sprunggelenken; Stand etwas breiter als hüftbreit, Fußspitzen 15° außen; Knie 55°, '
    'Rumpf 75° vor (Hüfte 127°), rechte Hand am Henkel.',
    {'B': 'Rückschwung zwischen den Beinen: Kugel hinter den Fersen.',
     'P': 'Hüftstreckung: Ellbogen beugt und zieht hoch, die Kettlebell steigt nah am Körper.',
     'O': 'Durchstoßen: die Hand stößt durch den Henkel, Kugel liegt weich hinten auf dem Unterarm; Arm gestreckt über '
          'der Schulter, Griff 205 cm; halten.',
     'F': 'Zurück: die Kettlebell kippt über die Faust und fällt vor dem Körper zwischen die Beine.'},
    'Rumpf ohne Seitneigung oben.',
    'Kettlebell schlägt auf den Unterarm; weiter Bogen.'),
   seq_of(_KN_KEYS),
   {'cam': [-2.6, -2.6, 1.20], 'target': [0.0, -0.05, 0.95], 'lens': 30},
   props=kb_rack_props('R', KB_YELLOW),
   soll={'O': {'ellbogenR': (0, 4)}})


# ---------- #2287 Man Maker ----------
# Zwei 12,5-kg-Sechskanthanteln längs wie beim Devil Press (Griffmitten 33 cm auseinander, 36 cm vor den
# Sprunggelenken), Stand mit Sprunggelenken 50 cm auseinander. Hocke, Füße springen in den Stütz (Füße 60 cm),
# Liegestütz, Rudern rechts und links wie #2049, Füße vor, Umsetzen auf die Schultern wie #2271, Thruster (Becken 51 cm)
# bis über den Kopf (203 cm), zurück. 8 s sind länger als ein Clip (höchstens 6 s): gekürzt auf 6 s.
def mm_row(side):
    """Rudern im Stütz auf den Hanteln wie #2049, verschoben auf die Griffe des Devil Press."""
    from ablauf_anti_rotation import renegade_db
    base = renegade_db()
    dy = DV_GY - base['DBRy']
    p = shift(renegade_db(side), (0.0, dy, 0.0))
    for sd in 'LR':
        p['DB%sy' % sd] += dy
    return p


def mm_poses(sq_knee=112.0):
    S = dv_free(dv_stand(4.0, 2.0))
    J1 = dv_air(0.28, 0.52, 74.0, 0.45, 0.28)
    T = dv_plank(23.12)
    B = dv_plank(10.0)
    R = mm_row('R')
    L = mm_row('L')
    J2 = dv_air(0.22, 0.52, 72.0, 0.42, 0.30)
    W = dv_squat(0.10, 0.38, 66.0, True)
    X = shrug(dv_arms(dv_stand(5.0, -3.0, hy=0.0, heel=0.05), 0.0, 0.20), 0.04)
    P = dc_pull(dv_stand(8.0, 0.0, hy=0.0, heel=0.03), 0.42)
    C = dc_shoulder(dv_stand(40.0, 4.0))
    Rk = dc_shoulder(dv_stand(4.0, 2.0))
    D = dc_shoulder(dv_stand(sq_knee, 35.0))
    U = dc_shoulder(dv_stand(30.0, 10.0))
    O = dv_arms(dv_stand(4.0, 2.0), 180.0, DV_GX)
    H = dv_arms(dv_stand(5.0, 4.0), 0.0, 0.22)
    keys = [(0, 'S', S), (8, 'Q', W), (11, 'J1', J1), (14, 'T', T), (20, 'B', B), (26, 'T2', T), (32, 'R', R),
            (37, 'T3', T), (43, 'L', L), (48, 'T4', T), (51, 'J2', J2), (55, 'W', W), (61, 'X', X), (64, 'P', P),
            (68, 'C', C), (73, 'Rk', Rk), (81, 'D', D), (87, 'U', U), (92, 'O', O), (100, 'O1', O), (106, 'Rk2', Rk),
            (113, 'H', H), (123, 'W2', W), (134, 'S2', S)]
    return timed(keys, 144)


def _MM_DB(pt):
    from ablauf_anti_rotation import dumbbell_props
    return dumbbell_props(pt, 0.34, 0.10, 0.055, axis='y')       # 12,5 kg wie #2049


_MM, _MM_KEYS = mm_poses()
mv('ex-man-maker', _MM,
   ('Zwei 12,5-kg-Sechskanthanteln längs, Griffmitten 33 cm auseinander, 36 cm vor den Sprunggelenken; Stand mit '
    'Sprunggelenken 50 cm auseinander, Fußspitzen 20° außen.',
    {'Q': 'Hocke, Hände an den Griffen.',
     'T': 'Füße springen 81 cm zurück in den Stütz auf den Hanteln (Füße 60 cm auseinander).',
     'B': 'Liegestütz: Ellbogen 123°, Schultergelenke 31 cm.',
     'R': 'Rudern rechts: Hantel 30 cm hoch neben die Rippen, Becken waagerecht; dann links.',
     'W': 'Füße springen zu den Händen.',
     'C': 'Umsetzen: Hüftstreckung, Hanteln auf die vorderen Schultern (Griffe parallel, 144 cm).',
     'D': 'Thruster: Kniebeuge (Hüftgelenke 51 cm), aus der Aufwärtsbewegung die Hanteln gestreckt über den Kopf (203 cm).',
     'H': 'Zurück: Hanteln über die Schultern vor die Oberschenkel und in der Hocke ablegen, aufstehen.'},
    'Becken beim Rudern.',
    'Hüfte dreht beim Rudern auf.'),
   seq_of(_MM_KEYS),
   {'cam': [-2.3, -2.4, 1.00], 'target': [0.0, -0.35, 0.70], 'lens': 30},
   props=[o for sd in 'LR' for o in _MM_DB('DB' + sd)],
   soll={'D': {'knieR': (112, 3)}, 'O': {'ellbogenR': (2, 3)}})


# ---------- #2288 Muscle Snatch ----------
# Reißgriff 120 cm, Füße bleiben hüftbreit. Stange in der Oberschenkelmitte (72 cm) erst mit Knie 28°, Rumpf 56° vor
# (Hüfte 84°); mit Knie 20° und Rumpf 25° hinge sie 93 cm hoch. Streckung (Fersen 4 cm), Zug mit hohen Ellbogen bis
# zum Brustbein (125 cm), Ellbogen drehen unter die Stange, die vor der Stirn vorbei bis 186 cm geht; ohne Kniebeuge.
MS_START = (28.0, 56.0, 0.18, 0.0)


def ms_poses():
    x0 = (4.0, -4.0, 0.02, 0.04)
    S = lb_pull(*MS_START[:3], gx=SN_GX)
    P = lb_bar(lb_body(4.0, 0.0, 0.0, heel=0.03), [0.0, LB_Y - 0.03, 1.25], SN_GX, 'high')
    V = lb_bar(lb_body(4.0, 0.0, 0.0, head=-18.0), [0.0, LB_Y - 0.09, 1.55], SN_GX, 'high')
    O = lb_over(lb_body(4.0, 0.0, 0.0), bar_y=LB_Y, gx=SN_GX)
    F = lb_bar(lb_body(4.0, 0.0, 0.0, head=-15.0), [0.0, LB_Y - 0.08, 1.55], SN_GX, 'out')
    G2 = lb_bar(lb_body(4.0, 0.0, 0.0, head=-8.0), [0.0, LB_Y - 0.10, 1.25], SN_GX, 'out')
    keys = [(0, 'S', S), (3, 'S1', S)] + lb_path(4, 10, MS_START, x0, step=3, gx=SN_GX, name='E') + \
        [(10, 'X', lb_pull(*x0[:3], gx=SN_GX, heel=x0[3])), (16, 'P', P), (21, 'V', V), (28, 'O', O), (36, 'O1', O),
         (44, 'F', F), (52, 'G', G2), (58, 'H', lb_pull(8.0, 6.0, 0.02, gx=SN_GX))] + \
        lb_path(62, 76, (8.0, 6.0, 0.02, 0.0), MS_START, step=4, gx=SN_GX, name='M') + [(76, 'S2', S)]
    return timed(keys, 84)


_MS, _MS_KEYS = ms_poses()
mv('ex-muscle-snatch', _MS,
   ('Langhantel 25 kg: Stand hüftbreit, Reißgriff 120 cm, Arme gestreckt; Knie 28°, Rumpf 56° vor (Hüfte 84°), Stange '
    'in der Oberschenkelmitte 72 cm; Schultern knapp vor der Stange.',
    {'X': 'Streckung: Hüfte und Knie strecken, Fersen 4 cm.',
     'P': 'Zug: Ellbogen hoch und nach außen über die Stange, Stange 125 cm am Brustbein.',
     'V': 'Drehen: Ellbogen nach hinten unter die Stange, Kopf zurück, die Stange geht vor der Stirn vorbei.',
     'O': 'Ausdrücken: Arme gestreckt, Stange 186 cm leicht hinter dem Kopf; Knie bleiben gestreckt.',
     'F': 'Senken vor dem Gesicht vorbei zurück in die Oberschenkelmitte.'},
    'Füße; Knie nach der Streckung gestreckt.',
    'Erneutes Einbeugen der Knie.'),
   seq_of(_MS_KEYS),
   {'cam': [-4.4, -1.5, 1.20], 'target': [0.0, -0.05, 1.05], 'lens': 30},
   props=_GR.langhantel('BB', scheibe=HL_PLATE),
   soll={'S': {'knieR': (28, 2)}, 'O': {'knieR': (4, 2), 'ellbogenR': (2, 3)}})


# ---------- #2289 Einarmiger Kettlebell Clean and Jerk (rechts) ----------
# Clean wie #2282 ins Rack, Jerk aus dem Stand des Clean: Dip (Knie 56°, Becken 10 cm tiefer), Drive mit Fersen hoch,
# zweiter Dip mit gestrecktem Arm (Griff 197 cm), aufrichten (205 cm), zurück ins Rack und wie beim Clean zurück.
KJ_DIP = 56.0


def kj_jerk(dip1, dip2):
    """Einarmiger Jerk aus dem Rack (Stand des Kettlebell Clean): Dip, Drive, zweiter Dip mit gestrecktem Arm,
    Aufrichten, zurück ins Rack. Zwischenposen: die Kugel dreht außen um den Unterarm."""
    fr = kc_free_left
    R = fr(kb_rack_arm(kc_body(4.0, 2.0), 'R'))
    D = fr(kb_rack_arm(kc_body(dip1, 2.0), 'R'))
    V = fr(kb_up_arm(kc_body(3.0, 0.0, heel=0.05), 'R', 0.20))
    K = fr(kb_up_arm(kc_body(dip2, 0.0), 'R', 0.70))
    O = fr(kb_up_arm(kc_body(4.0, 0.0), 'R', 0.70))
    M = fr(kb_up_arm(kc_body(4.0, 0.0), 'R', 0.15))
    L = fr(kb_rack_arm(kc_body(20.0, 2.0), 'R'))
    X = lerp_pose(R, M, 0.5)
    X['KBRx'] -= KP_SWING
    Y = lerp_pose(D, V, 0.5)
    Y['KBRx'] -= KP_SWING
    return dict(R=R, D=D, V=V, K=K, O=O, M=M, L=L, X=X, Y=Y)


def cj_poses(dip1=KJ_DIP, dip2=KJ_DIP):
    K, _ = kc_poses()
    J = kj_jerk(dip1, dip2)
    keys = [(0, 'S', K['S']), (3, 'S1', K['S']), (10, 'B', K['B']), (13, 'H', K['H']), (16, 'P', K['P']),
            (18, 'Q', K['Q']), (21, 'C', J['R']), (26, 'C1', J['R']), (31, 'D', J['D']), (33, 'Y', J['Y']),
            (35, 'V', J['V']), (38, 'K', J['K']), (42, 'K1', J['K']), (50, 'O', J['O']), (55, 'O1', J['O']),
            (63, 'M', J['M']), (67, 'X', J['X']), (71, 'L', J['L']), (76, 'C2', J['R']), (79, 'Dp', K['Dp']),
            (83, 'H2', K['H']), (91, 'B2', K['B']), (101, 'S2', K['S'])]
    return timed(keys, 108)


_CJ, _CJ_KEYS = cj_poses()
mv('ex-one-arm-kettlebell-clean-and-jerk', _CJ,
   ('Wie beim Kettlebell Clean: 16 kg 30 cm vor den Sprunggelenken, Knie 55°, Rumpf 75° vor, rechte Hand am Henkel.',
    {'C': 'Clean ins Rack (Griff 141 cm), Ellbogen auf dem Beckenkamm.',
     'D': 'Dip: Knie 56°, Becken 10 cm tiefer, Rumpf aufrecht.',
     'V': 'Drive: Beine strecken, Fersen hoch, die Kettlebell springt vom Körper nach oben.',
     'K': 'Zweiter Dip mit gestrecktem Arm (Knie 56°), Griff 197 cm.',
     'O': 'Aufrichten: Griff 205 cm, Kugel hinten auf dem Unterarm.',
     'C2': 'Zurück ins Rack, dann zwischen die Beine zurückschwingen und abstellen.'},
    'Rumpf.',
    'Hohlkreuz.'),
   seq_of(_CJ_KEYS),
   {'cam': [-2.6, -2.6, 1.20], 'target': [0.0, -0.05, 0.95], 'lens': 30},
   props=kb_rack_props('R', KB_YELLOW),
   soll={'D': {'knieR': (56, 3)}, 'O': {'ellbogenR': (0, 4)}})


# ---------- #2290 Einarmiger Kettlebell Clean (rechts) ----------
# Start wie beim Dead Clean (#2284): Kettlebell zwischen den Füßen, Knie 85°, Rumpf 60° vor; mit Hüfte 90° und
# Knie 45° erreicht die Hand den Henkel nicht. Kurzer Rückschwung, dann wie beim Kettlebell Clean (#2282).
def oc_poses():
    K, _ = kc_poses()
    D, _ = dl_poses()
    keys = [(0, 'S', D['S']), (3, 'S1', D['S']), (10, 'B', K['B']), (13, 'H', K['H']), (15, 'P', K['P']),
            (17, 'Q', K['Q']), (20, 'C', K['C']), (26, 'C1', K['C']), (29, 'Dp', K['Dp']), (32, 'H2', K['H']),
            (39, 'B2', K['B']), (48, 'S2', D['S'])]
    return timed(keys, 60)


_OC, _OC_KEYS = oc_poses()
mv('ex-one-arm-kettlebell-clean', _OC,
   ('Kettlebell 16 kg zwischen den Füßen, Kugel 3 cm vor den Sprunggelenken; Stand etwas breiter als hüftbreit, '
    'Fußspitzen 15° außen; Knie 85°, Rumpf 60° vor (Hüfte 118°), rechte Hand am Henkel.',
    {'B': 'Kurzer Rückschwung zwischen den Oberschenkeln, Unterarm an der Innenseite.',
     'P': 'Hüftstreckung: die Kettlebell steigt nah am Körper, der Ellbogen bleibt am Körper.',
     'C': 'Einwickeln ins Rack: Hand vor dem Brustbein (Griff 141 cm), Ellbogen an den Rippen.',
     'H2': 'Zurück: die Kettlebell fällt aus dem Rack zwischen die Beine und wird abgestellt.'},
    'Ellbogen am Körper.',
    'Schlag auf den Unterarm.'),
   seq_of(_OC_KEYS),
   {'cam': [-2.6, -2.6, 1.10], 'target': [0.0, -0.05, 0.80], 'lens': 30},
   props=kb_rack_props('R', KB_YELLOW),
   soll={'S': {'knieR': (85, 3)}})


# ---------- #2291 Einarmiger Kettlebell-Jerk (rechts) ----------
# Aus dem Rack im Stand des Kettlebell Clean: Dip (Knie 56°, Becken 10 cm tiefer; mit Knie 30° nur 3 cm), Drive mit
# Fersen hoch, zweiter Dip mit gestrecktem Arm (Knie 56°, Griff 197 cm), aufrichten (205 cm), zurück ins Rack.
def oj_poses():
    J = kj_jerk(KJ_DIP, KJ_DIP)
    keys = [(0, 'R', J['R']), (6, 'D', J['D']), (8, 'Y', J['Y']), (10, 'V', J['V']), (14, 'K', J['K']),
            (18, 'K1', J['K']), (29, 'O', J['O']), (34, 'O1', J['O']), (44, 'M', J['M']), (48, 'X', J['X']),
            (52, 'L', J['L']), (58, 'R1', J['R'])]
    return timed(keys, 72)


_OJ, _OJ_KEYS = oj_poses()
mv('ex-one-arm-kettlebell-jerk', _OJ,
   ('Kettlebell 16 kg rechts im Rack (Griff 141 cm), Ellbogen auf dem Beckenkamm; Stand etwas breiter als hüftbreit, '
    'Fußspitzen 15° außen; linker Arm hängt.',
    {'D': 'Dip: Knie 56°, Becken 10 cm tiefer, Rumpf senkrecht.',
     'V': 'Drive: Beine strecken, Fersen hoch, die Kettlebell springt vom Körper.',
     'K': 'Zweiter Dip mit gestrecktem Arm (Knie 56°), Griff 197 cm.',
     'O': 'Aufrichten: Griff 205 cm, Kugel hinten auf dem Unterarm.',
     'R1': 'Zurück ins Rack, Knie federn ab.'},
    'Rumpf senkrecht.',
    'Ausdrücken mit dem Arm.'),
   seq_of(_OJ_KEYS),
   {'cam': [-2.6, -2.6, 1.20], 'target': [0.0, -0.05, 1.10], 'lens': 30},
   props=kb_rack_props('R', KB_YELLOW),
   soll={'D': {'knieR': (56, 3)}, 'O': {'ellbogenR': (0, 4)}})


# ---------- #2292 Einarmiger Kettlebell Snatch (rechts) ----------
# Laut Beschreibung wie der Kettlebell Snatch (#2286): dieselben Posen und Zeiten.
_ON, _ON_KEYS = kn_poses()
mv('ex-one-arm-kettlebell-snatch', _ON,
   ('Wie beim Kettlebell Snatch: 16 kg 30 cm vor den Sprunggelenken, Knie 55°, Rumpf 75° vor (Hüfte 127°), rechte '
    'Hand am Henkel.',
    {'B': 'Rückschwung zwischen den Beinen: Kugel hinter den Fersen.',
     'P': 'Hüftstreckung: Ellbogen beugt und zieht hoch, die Kettlebell steigt nah am Körper.',
     'O': 'Durchstoßen: Kugel liegt weich hinten auf dem Unterarm; Arm gestreckt, Griff 205 cm; halten.',
     'F': 'Zurück: über die Faust und vor dem Körper zwischen die Beine.'},
    'Rumpf.',
    'Schlag auf den Unterarm.'),
   seq_of(_ON_KEYS),
   {'cam': [-2.6, -2.6, 1.20], 'target': [0.0, -0.05, 0.95], 'lens': 30},
   props=kb_rack_props('R', KB_YELLOW),
   soll={'O': {'ellbogenR': (0, 4)}})


# ---------- #2293 Einarmiger Kettlebell-Split-Jerk (rechts) ----------
# Rack im hüftbreiten Stand, Dip und Drive wie #2291, Fang im Ausfallschritt (links 45 cm vor mit senkrechtem
# Schienbein, rechtes Sprunggelenk 40 cm zurück auf dem Ballen), Griff 188 cm bei Knie vorn 53°; vorderer Fuß zurück,
# hinterer vor, Stand über Kopf (205 cm), zurück ins Rack.
SJ_KNEE = 53.0         # vorderes Knie im Fang: Griff 188 cm


def sj_body(knee, lean=0.0, heel=0.0):
    return st_body(knee, lean, 0.125, 10.0, 0.0, heel)


def sj_poses():
    fr = kc_free_left
    R = fr(kb_rack_arm(sj_body(4.0, 2.0), 'R'))
    D = fr(kb_rack_arm(sj_body(KJ_DIP, 2.0), 'R'))
    V = fr(kb_up_arm(sj_body(3.0, 0.0, heel=0.05), 'R', 0.20))
    K = fr(kb_up_arm(lb_split(fy=0.45, by=0.45, knee=SJ_KNEE), 'R', 0.70))
    F1 = fr(kb_up_arm(lb_split(fy=0.25, by=0.45, knee=12.0, vertical=False), 'R', 0.70))
    O = fr(kb_up_arm(sj_body(4.0, 0.0), 'R', 0.70))
    M = fr(kb_up_arm(sj_body(4.0, 0.0), 'R', 0.15))
    L = fr(kb_rack_arm(sj_body(20.0, 2.0), 'R'))
    X = lerp_pose(R, M, 0.5)
    X['KBRx'] -= KP_SWING
    Y = lerp_pose(D, V, 0.5)
    Y['KBRx'] -= KP_SWING
    keys = [(0, 'R', R), (6, 'D', D), (8, 'Y', Y), (10, 'V', V), (16, 'K', K), (22, 'K1', K), (30, 'F1', F1),
            (38, 'O', O), (44, 'O1', O), (54, 'M', M), (58, 'X', X), (64, 'L', L), (70, 'R1', R)]
    return timed(keys, 84)


_SJ, _SJ_KEYS = sj_poses()
mv('ex-one-arm-kettlebell-split-jerk', _SJ,
   ('Kettlebell 16 kg rechts im Rack (Griff 141 cm), Ellbogen auf dem Beckenkamm; Stand hüftbreit; linker Arm hängt.',
    {'D': 'Dip: Knie 56°, Becken 10 cm tiefer, Rumpf senkrecht.',
     'V': 'Drive: Beine strecken, Fersen hoch, die Kettlebell springt vom Körper.',
     'K': 'Fang im Ausfallschritt: linker Fuß 45 cm vor (Knie 53°, Schienbein senkrecht), rechtes Sprunggelenk 40 cm '
          'zurück auf dem Ballen; Arm gestreckt, Griff 188 cm.',
     'F1': 'Füße zusammen: erst der vordere Fuß zurück, dann der hintere vor; Griff 205 cm.',
     'R1': 'Zurück ins Rack, Knie federn ab.'},
    'Rumpf senkrecht.',
    'Arm beugt im Fang.'),
   seq_of(_SJ_KEYS),
   {'cam': [-3.0, -1.2, 1.20], 'target': [0.0, -0.05, 1.05], 'lens': 30},
   props=kb_rack_props('R', KB_YELLOW),
   soll={'K': {'knieL': (53, 3), 'ellbogenR': (0, 4)}})


# ---------- #2294 Einarmiger Kettlebell-Split-Snatch (rechts) ----------
# Kettlebell 12 kg hängt vor dem Becken. Damit die Kugel in der Hocke zwischen die Füße passt, steht die Figur wie
# beim Kettlebell Clean (Sprunggelenke 34 cm auseinander). Hocke (Knie 90°, Kugelmitte 22 cm), Streckung mit Zug wie
# beim Snatch, Fang im Ausfallschritt (vorn Knie 58°: Griff 185 cm, Hüftgelenke 73 cm), Füße zusammen, Stand über Kopf,
# über die Faust zurück vor das Becken.
SS_KNEE = 58.0         # vorderes Knie im Fang: Griff 185 cm, Hüftgelenke 73 cm


def ss_poses():
    from lib import fk
    fr = kc_free_left
    S = fr(kb_hang_arm(kc_body(4.0, 2.0), 'R', 12.0, 0.0))
    Q = fr(kb_hang_arm(kc_body(90.0, 45.0), 'R', -18.0, 0.0))
    H = fr(kb_hang_arm(kc_body(30.0, 20.0), 'R', -2.0, 0.03))
    P = fr(kb_pull_arm(kc_body(6.0, 4.0, heel=0.03), 'R', 0.40, fwd=0.15, gx=0.15))
    Qu = fr(kb_up_arm(kc_body(4.0, 0.0, heel=0.03), 'R', 0.30, 0.06, 0.06))
    Y = lerp_pose(P, Qu, 0.5)                                           # Kugel kippt außen um die Hand
    w = fk(Y, ROOT0)['forearmR'][1]
    Y['KBRy'], Y['KBRz'] = w[1] - KS_SWING, w[2] + 0.02
    Z = lerp_pose(P, Qu, 0.75)                                          # Kugel über der Faust
    w = fk(Z, ROOT0)['forearmR'][1]
    Z['KBRx'], Z['KBRy'], Z['KBRz'] = w[0] - 0.04, w[1] - 0.04, w[2] + 0.17
    K = fr(kb_up_arm(lb_split(fy=0.45, by=0.45, knee=SS_KNEE, x=KC_X), 'R', 0.70))
    F1 = fr(kb_up_arm(lb_split(fy=0.25, by=0.45, knee=12.0, vertical=False, x=KC_X), 'R', 0.70))
    O = fr(kb_up_arm(kc_body(4.0, 0.0), 'R', 0.70))
    Gd = fr(kb_hang_arm(kc_body(5.0, 4.0), 'R', 120.0, 0.16))         # Kugel kippt über die Faust
    e, w = fk(Gd, ROOT0)['forearmR']
    d = [w[i] - e[i] for i in range(3)]
    n = math.sqrt(sum(v * v for v in d))
    Gd['KBRx'], Gd['KBRy'], Gd['KBRz'] = [w[i] + 0.17 * d[i] / n - (0.04 if i == 0 else 0.0) for i in range(3)]
    Gs = fr(kb_hang_arm(kc_body(4.0, 2.0), 'R', 155.0, 0.17))         # erst außen am Handgelenk
    w = fk(Gs, ROOT0)['forearmR'][1]
    Gs['KBRx'], Gs['KBRy'], Gs['KBRz'] = w[0] - 0.13, w[1] + 0.02, w[2] + 0.02
    F = fr(kb_hang_arm(kc_body(6.0, 6.0), 'R', 80.0, 0.15))
    keys = [(0, 'S', S), (4, 'S1', S), (12, 'Q', Q), (15, 'H', H), (18, 'P', P), (19, 'Y', Y), (20, 'Z', Z),
            (21, 'Qu', Qu), (26, 'K', K), (32, 'K1', K), (40, 'F1', F1), (48, 'O', O), (54, 'O1', O), (57, 'Gs', Gs),
            (60, 'G', Gd), (66, 'F', F), (74, 'S2', S)]
    return timed(keys, 84)


_SS, _SS_KEYS = ss_poses()
mv('ex-one-arm-kettlebell-split-snatch', _SS,
   ('Kettlebell 12 kg hängt am gestreckten rechten Arm vor dem Becken; Stand etwas breiter als hüftbreit (Sprunggelenke '
    '34 cm auseinander), Fußspitzen 15° außen; linker Arm hängt.',
    {'Q': 'Hocke: Knie 90°, Rumpf 45° vor, Kettlebell zwischen den Füßen (Kugelmitte 22 cm).',
     'P': 'Streckung: Hüfte, Knie und Sprunggelenke strecken, Ellbogen zieht hoch, Kettlebell nah am Körper.',
     'K': 'Fang im Ausfallschritt: linker Fuß 45 cm vor (Knie 58°), rechtes Sprunggelenk 40 cm zurück auf dem Ballen; '
          'Arm gestreckt, Griff 185 cm, Hüftgelenke 73 cm.',
     'F1': 'Füße zusammen, Griff 205 cm.',
     'F': 'Zurück: die Kettlebell kippt über die Faust und hängt wieder vor dem Becken.'},
    'Rumpf senkrecht im Fang.',
    'Arm beugt.'),
   seq_of(_SS_KEYS),
   {'cam': [-3.0, -1.2, 1.20], 'target': [0.0, -0.05, 1.00], 'lens': 30},
   props=kb_rack_props('R', KB_BLUE),
   soll={'Q': {'knieR': (90, 3)}, 'K': {'knieL': (58, 3), 'ellbogenR': (0, 4)}})


# ---------- #2295 Einarmiger Open-Palm-Kettlebell-Clean (rechts) ----------
# Kettlebell 8 kg frei als eigene Requisite (Kugel KBR, Henkelenden KHA/KHB), damit sie sich lösen und drehen kann.
# Start zwischen den Füßen: der Henkel (27 cm) ist mit Hüfte 90° nicht erreichbar, daher Knie 100°, Rumpf 58° vor.
# Hoch nah am Körper bis Brusthöhe, die Hand lässt los, die Kettlebell kippt vorn über die Faust, die Kugel landet in
# der Handfläche (Hand 127 cm, Unterarm waagerecht); Wurf 20 cm, sie dreht zurück, die Hand fängt den Henkel, zum Boden.
OP_R, OP_DROP = 0.09, 0.18          # 8 kg: Kugel Ø 18 cm, Kugelmitte 18 cm unter der Griffmitte
OP_PINK = '#D9468A'                 # 8 kg rosa (Wettkampf)


def op_axis(p, side='R'):
    """Weltrichtung der Henkelachse in der Faust (Querachse der Hand wie kb_rack_props)."""
    from lib import _matrix, _skeleton
    m = _skeleton()['hand' + side]['m']
    ax = [m[i][2] for i in range(3)]
    R = _matrix('hand' + side, p.get('hand' + side, 0.0))
    return [sum(R[i][k] * ax[k] for k in range(3)) for i in range(3)]


def op_set(p, c, a, b):
    return dict(p, KBRx=c[0], KBRy=c[1], KBRz=c[2], KHAx=a[0], KHAy=a[1], KHAz=a[2], KHBx=b[0], KHBy=b[1], KHBz=b[2])


def op_held(p, c=None):
    """Henkel in der Faust; Kugel c (Standard: hängt OP_DROP unter dem Griff)."""
    from ablauf_carry import _grip
    g = _grip(p, 'R')
    ax = op_axis(p)
    c = [g[0], g[1], g[2] - OP_DROP] if c is None else c
    return op_set(p, c, [g[i] - 0.075 * ax[i] for i in range(3)], [g[i] + 0.075 * ax[i] for i in range(3)])


def op_free(p, c, up, side=(1.0, 0.0, 0.0)):
    """Kettlebell frei: Kugelmitte c, Henkelmitte in Richtung up (Einheitsvektor) OP_DROP von der Kugel."""
    h = [c[i] + OP_DROP * up[i] for i in range(3)]
    return op_set(p, c, [h[i] - 0.075 * side[i] for i in range(3)], [h[i] + 0.075 * side[i] for i in range(3)])


def op_props(color=OP_PINK):
    return [{'t': 'ball', 'r': OP_R, 'pt': 'KBR', 'color': color},
            _GR.rohr('p:KHA', 'p:KHB', 0.014, '#2A2E37'), _GR.rohr('p:KHA', 'p:KBR', 0.014, '#2A2E37'),
            _GR.rohr('p:KHB', 'p:KBR', 0.014, '#2A2E37')]


OP_START = (100.0, 58.0)


def op_poses():
    from ablauf_carry import _grip
    fr = kc_free_left
    s = fr(kc_body(*OP_START))
    S = op_held(arm_exact(s, 'R', [0.0, -0.03, OP_R + OP_DROP], [-0.6, 0.3, 0.2]))
    L = op_held(fr(kb_hang_arm(kc_body(55.0, 40.0), 'R', -15.0, 0.0)))
    H = op_held(fr(kb_hang_arm(kc_body(12.0, 15.0), 'R', 2.0, 0.05)))
    P = op_held(fr(kb_pull_arm(kc_body(6.0, 4.0), 'R', 0.25, fwd=0.20, gx=0.06)))
    Pa = fr(kb_bottoms_up(kc_body(4.0, 2.0), 'R', elbow=95.0, up=-75.0))
    g = _grip(Pa, 'R')
    c_palm = [g[0], g[1], g[2] + OP_R + 0.03]
    Palm = op_free(Pa, c_palm, (0.0, 0.0, 1.0))
    Pt = op_held(fr(kb_pull_arm(kc_body(4.0, 2.0), 'R', 0.33, fwd=0.24, gx=0.05)))
    gt = _grip(Pt, 'R')
    # Kippen: Hand lässt los, Kettlebell dreht nach vorn über (Henkel nach vorn), die Hand geht unter die Kugel
    T0 = op_free(Pt, [gt[0], gt[1] - 0.17, gt[2] - 0.02], (0.0, 1.0, 0.0))
    T1 = op_free(lerp_pose(Pt, Pa, 0.3), [gt[0], gt[1] - 0.05, gt[2] + 0.12], (0.0, 0.5, -0.866))
    T2 = op_free(lerp_pose(Pt, Pa, 0.7), [c_palm[0], c_palm[1] - 0.03, c_palm[2] + 0.08], (0.0, -1.0, 0.0))
    # Wurf 20 cm: Kettlebell dreht zurück, Henkel nach unten; die Hand fängt den Henkel
    up = [c_palm[0], c_palm[1], c_palm[2] + 0.20]
    W1 = op_free(Pa, [c_palm[0], c_palm[1] - 0.02, c_palm[2] + 0.12], (0.0, 0.7, 0.7))
    W2 = op_free(lerp_pose(Pa, Pt, 0.5), up, (0.0, 0.0, -1.0))
    C = op_held(Pt)
    W3 = op_free(lerp_pose(Pa, Pt, 0.85), [gt[0], gt[1] - 0.20, gt[2] + 0.02], (0.0, 1.0, 0.0))
    W4 = op_free(Pt, [gt[0], gt[1] - 0.14, gt[2] - 0.14], (0.0, 0.707, 0.707))
    keys = [(0, 'S', S), (3, 'S1', S), (7, 'L', L), (10, 'H', H), (12, 'P', P), (14, 'T', C), (15, 'T0', T0), (16, 'T1', T1),
            (17, 'T2', T2), (19, 'Pm', Palm), (22, 'Pm1', Palm), (25, 'W1', W1), (28, 'W2', W2), (30, 'W3', W3), (31, 'W4', W4), (33, 'C', C),
            (36, 'C1', C), (40, 'H2', H), (45, 'L2', L), (54, 'S2', S)]
    return timed(keys, 72)


_OP, _OP_KEYS = op_poses()
mv('ex-one-arm-open-palm-kettlebell-clean', _OP,
   ('Kettlebell 8 kg zwischen den Füßen, Kugel 3 cm vor den Sprunggelenken; Stand etwas breiter als hüftbreit, '
    'Fußspitzen 15° außen; Knie 100°, Rumpf 58° vor (Hüfte 125°), rechte Hand am Henkel (27 cm).',
    {'P': 'Hoch: Hüftstreckung, die Kettlebell steigt nah am Körper bis Brusthöhe.',
     'T1': 'Kippen: die Hand lässt los, die Kettlebell kippt vorn über die Faust.',
     'Pm': 'Die Kugel landet in der offenen rechten Hand (Hand 127 cm, Unterarm waagerecht), Henkel oben.',
     'W2': 'Wurf 20 cm: die Kettlebell dreht zurück, Henkel unten; die Hand fängt den Henkel.',
     'H2': 'Zum Boden: nah am Körper zwischen die Füße.'},
    'Füße.',
    'Fallenlassen.'),
   seq_of(_OP_KEYS),
   {'cam': [-2.6, -2.6, 1.20], 'target': [0.0, -0.10, 0.85], 'lens': 30},
   props=op_props(),
   soll={'S': {'knieR': (100, 3)}})


# ---------- #2296 Open-Palm-Kettlebell-Clean (beidhändig) ----------
# Wie #2295 mit beiden Händen am Henkel (quer); im Steigen lassen beide los, die Kettlebell dreht 180° vorn über die
# Fäuste, die Kugel landet in beiden offenen Händen vor der Brust (Hände 127 cm, Henkel unten zur Brust); kleiner Wurf,
# sie dreht zurück, die Hände fangen den Henkel, zum Boden. Start mit Knie 100°, Rumpf 58° vor (Henkel 27 cm).
def tp_hands(p, g, pole_up=0.0, w=0.045):
    """Beide Hände am Henkel quer (x) mit Griffmitte g; Henkelenden außen an den Händen."""
    for sd, sx in (('L', 1), ('R', -1)):
        p = arm_exact(p, sd, [g[0] + sx * w, g[1], g[2]], [sx * 0.8, 0.3, pole_up])
    return p


def tp_held(p, g, c=None):
    c = [g[0], g[1], g[2] - OP_DROP] if c is None else c
    return op_set(p, c, [g[0] - 0.075, g[1], g[2]], [g[0] + 0.075, g[1], g[2]])


def tp_hang(body, phi):
    q = kb_hang_arm(body, 'R', phi, 0.0)
    g = [0.0, q['KBRy'], q['KBRz'] + KB_DROP]
    return tp_held(tp_hands(body, g), g)


def tp_poses():
    S0 = kc_body(*OP_START)
    gs = [0.0, -0.03, OP_R + OP_DROP]
    S = tp_held(tp_hands(S0, gs), gs)
    L = tp_hang(kc_body(55.0, 40.0), -15.0)
    H = tp_hang(kc_body(12.0, 15.0), 2.0)
    gp = [0.0, -0.22, 1.12]
    P = tp_held(tp_hands(kc_body(6.0, 4.0), gp, 0.6), gp)
    gt = [0.0, -0.24, 1.24]
    Pt = tp_hands(kc_body(4.0, 2.0), gt, 0.6)
    C = tp_held(Pt, gt)
    gm = [0.0, -0.33, 1.27]
    Pa = tp_hands(kc_body(4.0, 2.0), gm, -0.6, w=0.06)
    c_palm = [0.0, gm[1], gm[2] + OP_R + 0.03]
    down = (0.0, 0.6, -0.8)
    Palm = op_free(Pa, c_palm, down)
    T0 = op_free(Pt, [0.0, gt[1] - 0.17, gt[2] - 0.02], (0.0, 1.0, 0.0))
    T1 = op_free(lerp_pose(Pt, Pa, 0.3), [0.0, gt[1] - 0.05, gt[2] + 0.12], (0.0, 0.5, -0.866))
    T2 = op_free(lerp_pose(Pt, Pa, 0.7), [0.0, c_palm[1] - 0.02, c_palm[2] + 0.05], (0.0, 0.55, -0.83))
    W1 = op_free(Pa, [0.0, c_palm[1] - 0.02, c_palm[2] + 0.12], (0.0, 1.0, 0.0))
    W2 = op_free(lerp_pose(Pa, Pt, 0.5), [0.0, c_palm[1], c_palm[2] + 0.20], (0.0, 0.0, 1.0))
    W3 = op_free(lerp_pose(Pa, Pt, 0.85), [0.0, gt[1] - 0.20, gt[2] + 0.02], (0.0, 1.0, 0.0))
    W4 = op_free(Pt, [0.0, gt[1] - 0.14, gt[2] - 0.14], (0.0, 0.707, 0.707))
    keys = [(0, 'S', S), (3, 'S1', S), (7, 'L', L), (10, 'H', H), (12, 'P', P), (14, 'T', C), (15, 'T0', T0),
            (16, 'T1', T1), (17, 'T2', T2), (19, 'Pm', Palm), (22, 'Pm1', Palm), (25, 'W1', W1), (28, 'W2', W2),
            (30, 'W3', W3), (31, 'W4', W4), (33, 'C', C), (36, 'C1', C), (40, 'H2', H), (47, 'L2', L), (56, 'S2', S)]
    return timed(keys, 72)


_TP, _TP_KEYS = tp_poses()
mv('ex-open-palm-kettlebell-clean', _TP,
   ('Kettlebell 8 kg zwischen den Füßen, Kugel 3 cm vor den Sprunggelenken; Stand etwas breiter als hüftbreit, '
    'Fußspitzen 15° außen; Knie 100°, Rumpf 58° vor (Hüfte 125°), beide Hände am Henkel (27 cm).',
    {'P': 'Hoch: Hüftstreckung, die Kettlebell steigt nah am Körper bis Brusthöhe, Ellbogen außen.',
     'T1': 'Drehen: beide Hände lassen los, die Kettlebell dreht 180° vorn über die Fäuste.',
     'Pm': 'Die Kugel landet in beiden offenen Händen vor der Brust (Hände 127 cm), Henkel unten zur Brust.',
     'W2': 'Kleiner Wurf 20 cm: die Kettlebell dreht zurück, die Hände fangen den Henkel.',
     'H2': 'Zum Boden: nah am Körper zwischen die Füße.'},
    'Füße.',
    'Fallenlassen.'),
   seq_of(_TP_KEYS),
   {'cam': [-2.6, -2.6, 1.20], 'target': [0.0, -0.10, 0.85], 'lens': 30},
   props=op_props(),
   soll={'S': {'knieR': (100, 3)}})


# ---------- #2297 Power Clean ----------
# Start und Züge wie beim Umsetzen (ex-clean), Fang in der Viertelkniebeuge wie beim Hang Clean: mit Knie 60° läge das
# Becken 80 cm hoch; für 73 cm (Stange 126 cm) Knie 80°, Rumpf 6° vor (Hüfte 52°). Aufrichten auf 147 cm, ablegen.
def pc_poses():
    s0 = CP_START + (0.0,)
    t0 = (46.0, 38.0, -0.04, 0.0)
    x0 = (5.0, -5.0, 0.02, 0.06)
    S = lb_pull(*CP_START)
    U = lb_bar(lb_body(20.0, 4.0, 0.03, **CP_WIDE), [0.0, LB_Y - 0.02, 1.27], LB_GX, 'high')
    C = lb_rack_at(*HG_CATCH, **CP_WIDE)
    T = lb_rack_at(4.0, 2.0, **CP_WIDE)
    h0 = (20.0, 25.0, 0.12, 0.0)
    keys = [(0, 'S', S), (3, 'S1', S)] + lb_path(3, 15, s0, CD_K, step=3, name='A') + \
        lb_path(15, 18, CD_K, t0, step=3, name='B') + lb_path(18, 21, t0, x0, step=3, name='E') + \
        [(21, 'X', lb_pull(*x0[:3], heel=x0[3])), (25, 'U', U), (29, 'C', C), (32, 'C1', C)] + \
        lb_rack_path(34, 46, HG_CATCH, (4.0, 2.0), step=4, name='R', **CP_WIDE) + \
        [(46, 'T', T), (52, 'T1', T), (64, 'H', lb_pull(*h0[:3]))] + \
        lb_path(70, 80, h0, CD_K, step=5, name='L') + lb_path(80, 90, CD_K, s0, step=5, name='M') + \
        [(90, 'S2', S)]
    return timed(keys, 96)


_PC, _PC_KEYS = pc_poses()
mv('ex-powclean', _PC,
   ('Wie beim Umsetzen: Langhantel 60 kg (Bumper Ø 45 cm), Stange 23 cm über der Fußmitte; Füße hüftbreit, '
    'Hakengriff 55 cm; Knie 100°, Hüfte 130°, Rücken gerade 38° über der Waagerechten, Schultern über der Stange.',
    {'A12': 'Erster Zug: kontrolliert, Rückenwinkel gleich; Stange knapp über den Knien.',
     'X': 'Zweiter Zug: volle Streckung, Fersen 6 cm hoch, Schultern hoch.',
     'U': 'Unter die Stange: Ellbogen hoch, Füße springen auf Schulterbreite; Stange 127 cm.',
     'C': 'Fang in der Viertelkniebeuge: Knie 80°, Hüfte 52°, Becken 73 cm, Stange 126 cm auf den Schultern.',
     'T': 'Aufrichten: Stange 147 cm.',
     'H': 'Ablegen: Stange über die Oberschenkel zum Boden.'},
    'Rücken, Stange am Körper.',
    'Rückwärtslehnen beim Fang; Stange prallt auf die Schultern.'),
   seq_of(_PC_KEYS),
   {'cam': [-4.0, -1.5, 1.00], 'target': [0.0, -0.05, 0.85], 'lens': 30},
   props=platform() + _GR.langhantel('BB', scheibe=CN_PLATE),
   soll={'S': {'knieR': (100, 2)}, 'C': {'knieR': (80, 3)}})


# ---------- #2298 Power Clean von Blöcken ----------
# Start wie beim Umsetzen von Blöcken (Stange 52 cm), Streckung, Fang in der Viertelkniebeuge wie beim Power Clean
# (Knie 80°, Becken 73 cm, Stange 126 cm), aufrichten, zurück auf die Blöcke.
def pb_poses():
    k, l = FB_START
    hy = lb_find_hy(k, l, 0.525)
    s0 = (k, l, hy, 0.0)
    x0 = (5.0, -5.0, 0.02, 0.06)
    S = lb_pull(*s0[:3])
    U = lb_bar(lb_body(20.0, 4.0, 0.03, **CP_WIDE), [0.0, LB_Y - 0.02, 1.27], LB_GX, 'high')
    C = lb_rack_at(*HG_CATCH, **CP_WIDE)
    T = lb_rack_at(4.0, 2.0, **CP_WIDE)
    h0 = (20.0, 25.0, 0.12, 0.0)
    keys = [(0, 'S', S), (4, 'S1', S)] + lb_path(4, 10, s0, x0, step=2, name='E') + \
        [(10, 'X', lb_pull(*x0[:3], heel=x0[3])), (13, 'U', U), (17, 'C', C), (20, 'C1', C)] + \
        lb_rack_path(22, 34, HG_CATCH, (4.0, 2.0), step=4, name='R', **CP_WIDE) + \
        [(34, 'T', T), (40, 'T1', T), (56, 'H', lb_pull(*h0[:3]))] + \
        lb_path(64, 84, h0, s0, step=5, name='L') + [(84, 'S2', S)]
    return timed(keys, 96)


_PB, _PB_KEYS = pb_poses()
mv('ex-power-clean-from-blocks', _PB,
   ('Langhantel mit Bumpern auf Heberblöcken (30 cm), Stange 52 cm knapp über den Knien; Griff 55 cm; Knie 45°, '
    'Hüfte 90°, Rücken gerade 40° über der Waagerechten, Schultern über der Stange.',
    {'X': 'Zug: Stange gleitet an den Oberschenkeln hoch, volle Streckung auf die Ballen.',
     'U': 'Unter die Stange: hohe Ellbogen, Füße springen auf Schulterbreite; Stange 127 cm.',
     'C': 'Fang in der Viertelkniebeuge: Knie 80°, Becken 73 cm, Stange 126 cm auf den Schultern.',
     'T': 'Aufgerichtet, Stange 147 cm.',
     'H': 'Zurück: Stange über die Oberschenkel auf die Blöcke.'},
    'Rücken.',
    'Fang in der tiefen Hocke.'),
   seq_of(_PB_KEYS),
   {'cam': [-4.0, -1.5, 1.00], 'target': [0.0, -0.05, 0.85], 'lens': 30},
   props=_GR.langhantel('BB', scheibe=CP_PLATE) + blocks(),
   soll={'S': {'knieR': (45, 2)}, 'C': {'knieR': (80, 3)}})


# ---------- #2299 Power Jerk ----------
# Dip und Drive wie beim Jerk, Fang in der Viertelkniebeuge mit Füßen je 5 cm weiter außen: Stange 195 cm erst mit
# Knie 55° (Becken 83 cm); aufrichten (204 cm), Füße zurück auf Hüftbreite, senken ins Rack.
PJ_KNEE = 55.0


def pj_poses():
    k = jk_poses(0)[:4]
    P = lb_over(lb_body(PJ_KNEE, 0.0, 0.0, **CP_WIDE), bar_y=LB_Y + 0.08)
    O = lb_over(lb_body(3.0, 0.0, 0.0, **CP_WIDE), bar_y=LB_Y + 0.08)
    On = lb_over(lb_body(3.0, 0.0, 0.0), bar_y=LB_Y + 0.08)
    O2 = lb_bar(lb_body(6.0, 0.0, 0.0, head=-15.0), [0.0, LB_Y - 0.06, 1.62], LB_GX, 'front')
    R1 = lb_rack_at(4.0, 2.0, low=JK_LOW)
    keys = k + [(18, 'P', P), (22, 'P1', P), (31, 'O', O), (37, 'O1', O), (42, 'On', On), (54, 'O2', O2),
                (66, 'R1', R1)]
    return timed(keys, 84)


_PJ, _PJ_KEYS = pj_poses()
mv('ex-power-jerk', _PJ,
   ('Wie beim Stoßen: Langhantel 60 kg (Bumper) in der Frontposition (Stange 147 cm), Griff 55 cm; Füße hüftbreit, '
    'Fußspitzen 10° außen; Rumpf senkrecht.',
    {'D': 'Dip: Knie 30°, Rumpf senkrecht.',
     'V': 'Drive über die Fersen: die Stange springt von den Schultern, Kopf zurück.',
     'P': 'Fang: Füße springen je 5 cm nach außen, Viertelkniebeuge (Knie 55°, Becken 83 cm), Arme gestreckt, '
          'Stange 195 cm.',
     'O': 'Aufrichten: Stange 204 cm; Füße zurück auf Hüftbreite.',
     'O2': 'Senken vor dem Gesicht vorbei auf die Schultern.'},
    'Rumpf senkrecht.',
    'Ausdrücken mit gebeugten Armen nach dem Fang.'),
   seq_of(_PJ_KEYS),
   {'cam': [-4.2, -1.5, 1.10], 'target': [0.0, -0.05, 1.05], 'lens': 30},
   props=_GR.langhantel('BB', scheibe=CN_PLATE),
   soll={'P': {'knieR': (55, 3)}})


# ---------- #2300 Power Snatch von Blöcken ----------
# Stange auf Heberblöcken (52 cm) im Reißgriff: an den gestreckten Armen erst mit Knie 65°, Rumpf 62° vor (Hüfte 115°);
# mit Knie 50° und Hüfte 90° hinge sie 58 cm hoch. Zug, Fang in der Viertelkniebeuge (Knie 65°, Stange 172 cm),
# aufrichten (186 cm), vor dem Gesicht vorbei zurück auf die Blöcke.
SB_START = (65.0, 62.0, 0.256, 0.0)     # Reißgriff, Stange 52 cm auf den Blöcken
PS_CATCH = (65.0, 6.0, 0.03)            # Viertelkniebeuge: Stange 172 cm


def psb_poses():
    x0 = (5.0, -5.0, 0.02, 0.08)
    S = lb_pull(*SB_START[:3], gx=SN_GX)
    U, _ = sn_turnover()
    C = sn_over(*PS_CATCH)
    O = sn_over(4.0, 0.0, 0.0)
    F, G2 = sn_lower()
    h0 = (8.0, 6.0, 0.02, 0.0)
    keys = [(0, 'S', S), (4, 'S1', S)] + lb_path(4, 10, SB_START, x0, step=2, gx=SN_GX, name='E') + \
        [(10, 'X', lb_pull(*x0[:3], gx=SN_GX, heel=x0[3])), (13, 'U', U), (17, 'C', C), (20, 'C1', C)] + \
        sn_over_path(23, 39, PS_CATCH, (4.0, 0.0, 0.0), step=4, name='R') + \
        [(39, 'O', O), (45, 'O1', O), (51, 'F', F), (56, 'G', G2), (64, 'H', lb_pull(*h0[:3], gx=SN_GX))] + \
        lb_path(68, 88, h0, SB_START, step=5, gx=SN_GX, name='M') + [(88, 'S2', S)]
    return timed(keys, 96)


_PSB, _PSB_KEYS = psb_poses()
mv('ex-power-snatch-from-blocks', _PSB,
   ('Langhantel mit Bumpern auf Heberblöcken (30 cm), Stange 52 cm; Reißgriff 120 cm, Arme gestreckt; Füße hüftbreit; '
    'Knie 65°, Rumpf 62° vor (Hüfte 115°), Schultern vor der Stange.',
    {'X': 'Zug: Stange an den Oberschenkeln zur Leiste, volle Streckung, Fersen 8 cm.',
     'U': 'Unter die Stange: Ellbogen hoch, Kopf zurück, Füße springen auf Schulterbreite.',
     'C': 'Fang in der Viertelkniebeuge: Knie 65°, Arme gestreckt, Stange 172 cm.',
     'O': 'Aufrichten: Stange 186 cm.',
     'F': 'Zurück: Stange vor dem Gesicht vorbei über die Oberschenkel auf die Blöcke.'},
    'Rücken.',
    'Fang tief.'),
   seq_of(_PSB_KEYS),
   {'cam': [-4.4, -1.5, 1.10], 'target': [0.0, -0.05, 1.00], 'lens': 30},
   props=_GR.langhantel('BB', scheibe=CL_PLATE) + blocks(),
   soll={'S': {'knieR': (65, 2)}, 'C': {'knieR': (65, 3)}})


# ---------- #2301 Power Snatch ----------
# Reißgriff 120 cm vom Boden (Stange 22,6 cm): an den gestreckten Armen erst mit Knie 105°, Rumpf 65° vor (Rücken 25°,
# Hüftgelenke 48 cm, Schultern 65 cm). Erster Zug bis 52 cm mit gleichem Rückenwinkel, Übergang, Streckung, Fang in der
# Viertelkniebeuge wie #2300 (Knie 65°, Stange 172 cm, Becken 80 cm), aufrichten (186 cm), ablegen.
SN_START = (105.0, 65.0, 0.328, 0.0)    # Reißgriff, Stange 22,6 cm: Hüftgelenke 48 cm, Schultern 65 cm
SN_K = (50.0, 65.0, 0.339, 0.0)         # erster Zug: Stange 52 cm, Rückenwinkel gleich


def pw_poses():
    t0 = (46.0, 38.0, -0.04, 0.0)
    x0 = (5.0, -5.0, 0.02, 0.06)
    S = lb_pull(*SN_START[:3], gx=SN_GX)
    U, _ = sn_turnover()
    C = sn_over(*PS_CATCH)
    O = sn_over(4.0, 0.0, 0.0)
    F, G2 = sn_lower()
    h0 = (8.0, 6.0, 0.02, 0.0)
    keys = [(0, 'S', S), (4, 'S1', S)] + lb_path(4, 16, SN_START, SN_K, step=3, gx=SN_GX, name='A') + \
        lb_path(16, 20, SN_K, t0, step=2, gx=SN_GX, name='B') + lb_path(20, 23, t0, x0, step=3, gx=SN_GX, name='E') + \
        [(23, 'X', lb_pull(*x0[:3], gx=SN_GX, heel=x0[3])), (27, 'U', U), (31, 'C', C), (34, 'C1', C)] + \
        sn_over_path(37, 53, PS_CATCH, (4.0, 0.0, 0.0), step=4, name='R') + \
        [(53, 'O', O), (59, 'O1', O), (65, 'F', F), (70, 'G', G2), (78, 'H', lb_pull(*h0[:3], gx=SN_GX))] + \
        lb_path(84, 94, h0, SN_K, step=5, gx=SN_GX, name='L') + lb_path(94, 104, SN_K, SN_START, step=5, gx=SN_GX, name='M') + \
        [(104, 'S2', S)]
    return timed(keys, 108)


_PW, _PW_KEYS = pw_poses()
mv('ex-powersnatch', _PW,
   ('Langhantel 60 kg (Bumper Ø 45 cm) auf dem Heberboden, Stange über dem Mittelfuß; Füße hüftbreit, Hakengriff 120 cm, '
    'Arme gestreckt; Knie 105°, Rumpf 65° vor (Rücken gerade 25° über der Waagerechten), Hüftgelenke 48 cm, Schultern '
    'vor der Stange.',
    {'A13': 'Erster Zug: Rückenwinkel bleibt, Knie gehen nach hinten; Stange 52 cm.',
     'X': 'Zweiter Zug: Stange in der Leiste, volle Streckung, Fersen 6 cm.',
     'U': 'Unter die Stange: Ellbogen hoch und außen, Kopf zurück, Füße springen auf Schulterbreite.',
     'C': 'Fang in der Viertelkniebeuge: Knie 65°, Becken 80 cm, Arme gestreckt, Stange 172 cm.',
     'O': 'Aufrichten: Stange 186 cm.',
     'H': 'Ablegen: vor dem Gesicht vorbei, über die Oberschenkel zum Boden.'},
    'Rücken.',
    'Ausdrücken mit gebeugten Armen.'),
   seq_of(_PW_KEYS),
   {'cam': [-4.4, -1.5, 1.10], 'target': [0.0, -0.05, 1.00], 'lens': 30},
   props=platform() + _GR.langhantel('BB', scheibe=CL_PLATE),
   soll={'S': {'knieR': (105, 2)}, 'C': {'knieR': (65, 3)}})


# ---------- #2302 Rack Delivery ----------
# Vogelscheuchen-Haltung: Stange 112 cm, 5 cm vor der Fußmitte, Ellbogen hoch und außen (138 cm), Unterarme hängen;
# Ellbogen schwingen nach vorn und oben um die Stange (Zwischenpose Stange 130 cm, Ellbogen vorn), Stange auf den
# vorderen Schultern (147 cm, Ellbogen 130 cm), halten, zurück.
def rd_poses():
    S = lb_bar(lb_body(4.0, 2.0, 0.0), [0.0, LB_Y - 0.05, 1.12], LB_GX, 'high')
    M = lb_bar(lb_body(4.0, 2.0, 0.0), [0.0, LB_Y - 0.05, 1.30], LB_GX, 'front')
    C = lb_rack_at(4.0, 2.0)
    keys = [(0, 'S', S), (4, 'S1', S), (7, 'M', M), (10, 'C', C), (24, 'C1', C), (34, 'M2', M), (46, 'S2', S)]
    return timed(keys, 60)


_RD, _RD_KEYS = rd_poses()
mv('ex-rack-delivery', _RD,
   ('Langhantel 20 kg, Stand hüftbreit; Hakengriff 55 cm; Vogelscheuchen-Haltung: Ellbogen hoch und außen (138 cm), '
    'Unterarme hängen, Stange vor dem Bauch 112 cm.',
    {'M': 'Drehen: Ellbogen schwingen schnell nach vorn und oben um die Stange, die Stange steigt nah am Körper.',
     'C': 'Stange liegt auf den vorderen Schultern (147 cm), Ellbogen vorn (130 cm), Finger unter der Stange; halten.',
     'S2': 'Zurück in die Vogelscheuchen-Haltung.'},
    'Beine, Rumpf.',
    'Stange kippt nach vorn.'),
   seq_of(_RD_KEYS),
   {'cam': [-2.8, -2.2, 1.30], 'target': [0.0, -0.05, 1.10], 'lens': 30},
   props=_GR.langhantel('BB', scheibe=None))


# ---------- #2303 Hang Power Clean an der Multipresse ----------
# Die Stange läuft senkrecht in der Führung 13 cm vor den Sprunggelenken (über dem Mittelfuß). Bei 50 cm Stange liegen
# die Knie mit Knie 40° vor der Führung; die Stange hängt dort erst mit Knie 15°, Rumpf 70° vor (Hüfte 86°).
# Streckung (Stange 95 cm an der Leiste), Ellbogen herum, Fang in der Viertelkniebeuge (Knie 80°, Stange 127 cm),
# aufrichten (147 cm), zurück auf Kniehöhe.
SM_Y, SM_GX = -0.13, 0.30          # Stangenebene der Führung 13 cm vor den Sprunggelenken (Mittelfuß), Griff 60 cm


def sm_hang(knee, lean, z, heel=0.0):
    hy = _bisect(lambda h: lb_hang(lb_body(knee, lean, h, heel=heel), bar_y=SM_Y, gx=SM_GX)['BBz'] - z, -0.3, 0.6)
    return lb_hang(lb_body(knee, lean, hy, heel=heel), bar_y=SM_Y, gx=SM_GX)


def sm_bar(p):
    return dict(p, BARx=p['BBx'], BARy=p['BBy'], BARz=p['BBz'])


def sm_poses(catch=(80.0, 6.0)):
    S = sm_hang(15.0, 70.0, 0.50)
    E = sm_hang(12.0, 40.0, 0.72)
    X = sm_hang(5.0, -3.0, 0.95, heel=0.06)
    U = lb_bar(lb_body(20.0, 4.0, 0.0), [0.0, SM_Y, 1.08], SM_GX, 'high')
    C = lb_rack_at(*catch, gx=SM_GX, bar_y=SM_Y)
    T = lb_rack_at(4.0, 2.0, gx=SM_GX, bar_y=SM_Y)
    H = sm_hang(6.0, 6.0, 0.86)
    keys = [(0, 'S', S), (4, 'S1', S), (7, 'E', E), (9, 'X', X), (12, 'U', U), (16, 'C', C), (19, 'C1', C),
            (34, 'T', T), (40, 'T1', T), (54, 'H', H), (64, 'E2', E), (76, 'S2', S)]
    keys = [(f, n, sm_bar(p)) for f, n, p in keys]
    return timed(keys, 84)


_SMC, _SMC_KEYS = sm_poses()
mv('ex-smith-machine-hang-power-clean', _SMC,
   ('Multipresse, Stange ausgehakt; Stand hüftbreit, Stange 13 cm vor den Sprunggelenken über dem Mittelfuß; Obergriff '
    '60 cm, Arme gestreckt; Knie 15°, Rumpf 70° vor (Hüfte 86°), Stange 50 cm (Kniehöhe), Brust hoch.',
    {'E': 'Streckung: Hüfte nach vorn, die Stange läuft senkrecht in der Führung.',
     'X': 'Volle Streckung, Fersen 6 cm, Stange 95 cm an der Leiste.',
     'U': 'Ellbogen hoch und herum, die Stange steigt weiter in der Führung.',
     'C': 'Fang auf den Schultern in der Viertelkniebeuge: Knie 80°, Stange 127 cm.',
     'T': 'Aufrichten: Stange 147 cm.',
     'H': 'Zurück: Stange vor die Oberschenkel und auf Kniehöhe senken.'},
    'Füße unter der Stange.',
    'Körper weicht der Führung nach hinten aus.'),
   seq_of(_SMC_KEYS),
   {'cam': [-3.6, -1.2, 1.00], 'target': [0.0, -0.10, 0.95], 'lens': 30},
   props=_GR.multipresse(SM_Y, 'BAR', scheiben=1),
   soll={'S': {'knieR': (15, 2)}, 'C': {'knieR': (80, 3)}})


# ---------- #2304 Snatch Balance ----------
# Wie #2277, aber die Füße springen: Stange hinten auf dem Trapez (147 cm), Reißgriff 120 cm, Füße hüftbreit. Dip mit
# Knie 25° (Becken 2 cm tiefer), Anstoß (Stange 3 cm vom Rücken), die Füße springen auf Schulterbreite, Fang in der
# Überkopfkniebeuge (Knie 115°, Stange 141 cm, Becken 53 cm), aufstehen, zurück auf den Rücken, Füße hüftbreit.
def sbl_poses():
    S = lb_back_at(4.0, 6.0, **CP_FEET)
    D = lb_back_at(25.0, 8.0, head=12.0, **CP_FEET)
    V = hb_bar(lb_body(3.0, 4.0, -0.06, heel=0.03, head=HB_HEAD, **CP_FEET), S['BBz'] + 0.03)
    V2 = hb_bar(lb_body(60.0, 14.0, 0.0, head=22.0, **CP_WIDE), 1.70)
    C = sn_over(*SN_CATCH)
    O = sn_over(4.0, 0.0, 0.0)
    B0 = hb_bar(lb_body(4.0, 6.0, -0.06, head=22.0, **CP_WIDE), 1.82, 0.16)
    B1 = hb_bar(lb_body(4.0, 8.0, -0.06, head=22.0, **CP_FEET), 1.66)
    keys = [(0, 'S', S), (5, 'D', D), (7, 'V', V), (12, 'V2', V2), (17, 'C', C), (21, 'C1', C)] + \
        sn_over_path(24, 60, SN_CATCH, (4.0, 0.0, 0.0), step=4, name='R') + \
        [(60, 'O', O), (66, 'O1', O), (74, 'B0', B0), (82, 'B1', B1), (92, 'S2', S)]
    return timed(keys, 108)


_SBL, _SBL_KEYS = sbl_poses()
mv('ex-snatch-balance', _SBL,
   ('Langhantel 30 kg hinten auf dem oberen Trapez (147 cm), Reißgriff 120 cm; Füße hüftbreit, 10° auswärts.',
    {'D': 'Dip: Knie 25°, Rumpf aufrecht.',
     'V': 'Anstoß: kurze Streckung, die Stange löst sich 3 cm vom Rücken.',
     'V2': 'Darunter: die Arme drücken den Körper nach unten, die Füße springen auf Schulterbreite.',
     'C': 'Fang in der Überkopfkniebeuge: Knie 115°, Becken 53 cm, Arme gestreckt, Stange 141 cm über dem Mittelfuß.',
     'O': 'Aufstehen (186 cm), Stange hinter dem Kopf zurück auf den Rücken, Füße hüftbreit.'},
    'Stange bleibt fast auf gleicher Höhe.',
    'Stange wird erst hochgedrückt, dann gehockt.'),
   seq_of(_SBL_KEYS),
   {'cam': [-4.2, -1.0, 1.10], 'target': [0.0, -0.05, 1.05], 'lens': 30},
   props=_GR.langhantel('BB', scheibe=HL_PLATE),
   soll={'D': {'knieR': (25, 2)}, 'C': {'knieR': (115, 3)}})


# ---------- #2305 Reißkreuzheben ----------
# Start und erster Zug wie beim Power Snatch (#2301): Stange 22,6 → 52 cm bei gleichem Rückenwinkel, dann aufrichten in
# den Stand; mit dem Reißgriff liegt die Stange dort 102 cm hoch in der Hüftbeuge. Senken auf demselben Weg.
def sdl_poses():
    top = (4.0, 2.0, 0.0, 0.0)
    S = lb_pull(*SN_START[:3], gx=SN_GX)
    T = lb_pull(*top[:3], gx=SN_GX)
    keys = [(0, 'S', S), (4, 'S1', S)] + lb_path(4, 28, SN_START, SN_K, step=4, gx=SN_GX, name='A') + \
        lb_path(28, 48, SN_K, top, step=5, gx=SN_GX, name='B') + [(48, 'T', T), (52, 'T1', T)] + \
        lb_path(52, 70, top, SN_K, step=6, gx=SN_GX, name='L') + lb_path(70, 90, SN_K, SN_START, step=5, gx=SN_GX, name='M') + \
        [(90, 'S2', S)]
    return timed(keys, 96)


_SDL, _SDL_KEYS = sdl_poses()
mv('ex-snatch-deadlift', _SDL,
   ('Langhantel 60 kg (Bumper Ø 45 cm) auf dem Heberboden; Füße hüftbreit, Hakengriff 120 cm, Arme gestreckt; Knie 105°, '
    'Rumpf 65° vor (Rücken gerade 25° über der Waagerechten), Hüftgelenke 48 cm, Kopf geradeaus.',
    {'A24': 'Bis über die Knie: Rückenwinkel bleibt, Knie gehen nach hinten; Stange 52 cm.',
     'T': 'Aufgerichtet: Stange 102 cm in der Hüftbeuge, Arme gestreckt.',
     'M75': 'Senken auf demselben Weg zum Boden.'},
    'Rückenwinkel bis über die Knie.',
    'Hüfte steigt zuerst.'),
   seq_of(_SDL_KEYS),
   {'cam': [-4.2, -1.5, 0.90], 'target': [0.0, -0.05, 0.70], 'lens': 30},
   props=platform() + _GR.langhantel('BB', scheibe=CL_PLATE),
   soll={'S': {'knieR': (105, 2)}})


# ---------- #2306 Reißen von Blöcken ----------
# Start wie #2300 (Stange 52 cm auf den Blöcken, Knie 65°, Rumpf 62° vor), Zug, unter die Stange (Kopf zurück, Stange
# vor der Stirn vorbei), Fang in der Überkopfkniebeuge (Knie 115°, Stange 141 cm), aufstehen (186 cm), zurück auf die
# Blöcke.
def sfb_poses():
    x0 = (5.0, -5.0, 0.02, 0.08)
    S = lb_pull(*SB_START[:3], gx=SN_GX)
    U, V = sn_turnover()
    C = sn_over(*SN_CATCH)
    O = sn_over(4.0, 0.0, 0.0)
    F, G2 = sn_lower()
    h0 = (8.0, 6.0, 0.02, 0.0)
    keys = [(0, 'S', S), (3, 'S1', S)] + lb_path(3, 9, SB_START, x0, step=2, gx=SN_GX, name='E') + \
        [(9, 'X', lb_pull(*x0[:3], gx=SN_GX, heel=x0[3])), (12, 'U', U), (15, 'V', V), (19, 'C', C), (22, 'C1', C)] + \
        sn_over_path(25, 57, SN_CATCH, (4.0, 0.0, 0.0), step=4, name='R') + \
        [(57, 'O', O), (62, 'O1', O), (68, 'F', F), (73, 'G', G2), (81, 'H', lb_pull(*h0[:3], gx=SN_GX))] + \
        lb_path(85, 103, h0, SB_START, step=6, gx=SN_GX, name='M') + [(103, 'S2', S)]
    return timed(keys, 108)


_SFB, _SFB_KEYS = sfb_poses()
mv('ex-snatch-from-blocks', _SFB,
   ('Langhantel mit Bumpern auf Heberblöcken (30 cm), Stange 52 cm; Reißgriff 120 cm, Arme gestreckt; Füße hüftbreit; '
    'Knie 65°, Rumpf 62° vor (Hüfte 115°), Schultern vor der Stange.',
    {'X': 'Zug: Stange an den Oberschenkeln zur Leiste, volle Streckung, Fersen 8 cm.',
     'V': 'Unter die Stange: Ellbogen hoch, Kopf zurück, die Stange geht vor der Stirn vorbei; Füße schulterbreit.',
     'C': 'Fang in der Überkopfkniebeuge (Knie 115°), Arme gestreckt, Stange 141 cm über der Fußmitte.',
     'O': 'Aufstehen: Stange 186 cm.',
     'F': 'Zurück: vor dem Gesicht vorbei, über die Oberschenkel auf die Blöcke.'},
    'Rücken.',
    'Stange rollt vom Block.'),
   seq_of(_SFB_KEYS),
   {'cam': [-4.4, -1.5, 1.10], 'target': [0.0, -0.05, 1.00], 'lens': 30},
   props=_GR.langhantel('BB', scheibe=CL_PLATE) + blocks(),
   soll={'S': {'knieR': (65, 2)}, 'C': {'knieR': (115, 3)}})
# ---------- #2307 Reißzug ----------
# Start und erster Zug wie beim Power Snatch (#2301): Stange 22,6 → 52 cm bei gleichem Rückenwinkel; zweiter Zug bis zur
# vollen Streckung auf die Ballen (Stange in der Hüftbeuge 111 cm, mit dem Reißgriff liegt sie so hoch), dann Schultern
# hoch, die Stange steigt durch den Schwung bis 121 cm; Arme gestreckt; zurück über die Oberschenkel zum Boden.
def sp_pull(c, dz=0.0):
    b = lb_body(*c[:3], heel=c[3])
    return lb_hang_clear(shrug(b, dz) if dz else b, gx=SN_GX)


def sp_poses():
    t0 = (46.0, 38.0, -0.04, 0.0)
    x0 = (5.0, -5.0, 0.02, 0.06)
    y0 = (3.0, -6.0, 0.02, 0.09)
    st = (3.0, 0.0, 0.0, 0.0)
    S = lb_pull(*SN_START[:3], gx=SN_GX)
    keys = lb_path(0, 17, SN_START, SN_K, step=3, gx=SN_GX, name='A') + \
        lb_path(17, 21, SN_K, t0, step=2, gx=SN_GX, name='B') + \
        [(21, 'X', sp_pull(x0)), (24, 'Y', sp_pull(y0, 0.07)), (28, 'X1', sp_pull(x0)), (33, 'T', sp_pull(st))] + \
        lb_path(36, 56, st, SN_K, step=4, gx=SN_GX, name='C') + \
        lb_path(56, 78, SN_K, SN_START, step=4, gx=SN_GX, name='D') + [(78, 'S2', S)]
    keys[0] = (0, 'S', S)
    return timed(keys, 84)


_SP, _SP_KEYS = sp_poses()
mv('ex-snatch-pull', _SP,
   ('Langhantel 60 kg (Bumper Ø 45 cm) auf dem Heberboden, Stange 22,5 cm über dem Mittelfuß; Füße hüftbreit, '
    'Hakengriff 120 cm, Arme gestreckt; Knie 105°, Rumpf 65° vor (Rücken gerade 25° über der Waagerechten), Schultern '
    'vor der Stange.',
    {'A15': 'Erster Zug: Rückenwinkel bleibt, Knie gehen nach hinten; Stange 52 cm.',
     'X': 'Zweiter Zug: Stange an den Oberschenkeln zur Hüftbeuge (111 cm), volle Streckung, Fersen 6 cm.',
     'Y': 'Schultern hoch (7 cm), Fersen 9 cm; die Stange steigt durch den Schwung bis 121 cm, Arme gestreckt.',
     'C44': 'Zurück: Fersen ab, Stange kontrolliert über die Oberschenkel zum Boden.'},
    'Arme gestreckt.',
    'Armzug.'),
   seq_of(_SP_KEYS),
   {'cam': [-4.2, -1.5, 1.00], 'target': [0.0, -0.05, 0.80], 'lens': 30},
   props=platform() + _GR.langhantel('BB', scheibe=CL_PLATE),
   soll={'S': {'knieR': (105, 2)}, 'X': {'knieR': (5, 3)}})


# ---------- #2308 Reißgriff-Schulterheben ----------
# Langhantel 60 kg, Reißgriff 120 cm; Knie 15°, Rumpf 20° vor, Arme gestreckt: mit dem breiten Griff hängt die Stange
# 97 cm hoch (Oberschenkelmitte liegt tiefer). Der Schultergürtel hebt sich 7 cm, die Stange steigt mit; halten, senken.
SSH_BODY = (15.0, 20.0, -0.03)


def ssh_poses():
    b = lb_body(*SSH_BODY)
    S = lb_hang_clear(b, gx=SN_GX)
    U = lb_hang_clear(shrug(b, 0.078), gx=SN_GX)
    keys = [(0, 'S', S), (12, 'U', U), (19, 'U1', U), (46, 'S1', S)]
    return timed(keys, 48)


_SSH, _SSH_KEYS = ssh_poses()
mv('ex-snatch-shrug', _SSH,
   ('Langhantel 60 kg; Stand hüftbreit, Reißgriff 120 cm (Hakengriff); Knie 15°, Hüfte 25°, Rumpf 20° vor, Rücken '
    'gerade, Arme gestreckt: Stange 97 cm, Schultergelenke 139 cm.',
    {'U': 'Hochziehen: Schultern 7 cm zu den Ohren (146 cm), Arme bleiben gestreckt; Stange 106 cm.',
     'S1': 'Halten, dann senken in die Ausgangslage.'},
    'Ellbogen gestreckt.',
    'Kreisen.'),
   seq_of(_SSH_KEYS),
   {'cam': [-2.4, -3.2, 1.30], 'target': [0.0, 0.0, 1.00], 'lens': 32},
   props=_GR.langhantel('BB', scheibe=CL_PLATE),
   soll={'S': {'knieR': (15, 2), 'rumpf': (20, 2)}, 'U': {'ellbogenR': (2, 3)}})


# ---------- #2309 Reißen ----------
# Start wie Power Snatch (#2301, Stange 22,6 cm, Knie 105°, Rücken 25°), erster Zug bis 52 cm, Übergang (Knie unter die
# Stange), Streckung auf die Ballen, unter die Stange (Kopf zurück, Stange vor der Stirn vorbei), Fang in der tiefen
# Überkopfkniebeuge (Knie 115°, Stange 141 cm), aufstehen (186 cm), ablegen über die Oberschenkel zum Boden.
def snf_poses():
    t0 = (46.0, 38.0, -0.04, 0.0)
    x0 = (5.0, -5.0, 0.02, 0.06)
    S = lb_pull(*SN_START[:3], gx=SN_GX)
    U, V = sn_turnover()
    C = sn_over(*SN_CATCH)
    O = sn_over(4.0, 0.0, 0.0)
    F, G2 = sn_lower()
    h0 = (8.0, 6.0, 0.02, 0.0)
    keys = [(0, 'S', S)] + lb_path(2, 17, SN_START, SN_K, step=3, gx=SN_GX, name='A')[1:] + \
        lb_path(17, 21, SN_K, t0, step=2, gx=SN_GX, name='B') + lb_path(21, 24, t0, x0, step=3, gx=SN_GX, name='E')[1:] + \
        [(24, 'X', lb_pull(*x0[:3], gx=SN_GX, heel=x0[3])), (27, 'U', U), (29, 'V', V), (32, 'C', C), (38, 'C1', C)] + \
        sn_over_path(42, 74, SN_CATCH, (4.0, 0.0, 0.0), step=4, name='R') + \
        [(74, 'O', O), (80, 'O1', O), (86, 'F', F), (91, 'G', G2), (97, 'H', lb_pull(*h0[:3], gx=SN_GX))] + \
        lb_path(100, 108, h0, SN_K, step=4, gx=SN_GX, name='L') + lb_path(108, 116, SN_K, SN_START, step=4, gx=SN_GX, name='M') + \
        [(116, 'S2', S)]
    return timed(keys, 120)


_SNF, _SNF_KEYS = snf_poses()
mv('ex-snatch', _SNF,
   ('Langhantel 60 kg (Bumper Ø 45 cm) auf dem Heberboden, Stange 22,5 cm über dem Mittelfuß, 3 cm vor den Schienbeinen; '
    'Füße hüftbreit, 10° auswärts, Hakengriff 120 cm, Arme gestreckt; Knie 105°, Rumpf 65° vor (Rücken gerade 25° über '
    'der Waagerechten), Hüftgelenke 48 cm, Schultern vor der Stange, Blick geradeaus.',
    {'A11': 'Erster Zug: Rückenwinkel bleibt, Knie gehen nach hinten; Stange 52 cm.',
     'B19': 'Übergang: Knie unter die Stange, Rumpf richtet sich auf, Stange gleitet an den Oberschenkeln zur Hüftbeuge.',
     'X': 'Zweiter Zug: volle Streckung, Fersen 6 cm, Schultern hoch; Stange an der Hüftbeuge (111 cm).',
     'V': 'Unter die Stange: Ellbogen hoch und außen, Kopf zurück, die Stange geht vor der Stirn vorbei; Füße '
          'schulterbreit.',
     'C': 'Fang in der tiefen Überkopfkniebeuge: Knie 115°, Rumpf 22° vor, Becken 53 cm, Arme gestreckt; Stange über '
          'dem Mittelfuß, 141 cm.',
     'O': 'Aufgestanden: Stange 186 cm.',
     'F': 'Ablegen: vor dem Gesicht vorbei, über die Oberschenkel zum Boden.'},
    'Rückenspannung, Arme gestreckt bis zur Streckung.',
    'Stange schwingt weit nach vorn; Fang mit gebeugten Armen.'),
   seq_of(_SNF_KEYS),
   {'cam': [-4.4, -1.5, 1.10], 'target': [0.0, -0.05, 1.00], 'lens': 30},
   props=platform() + _GR.langhantel('BB', scheibe=CL_PLATE),
   soll={'S': {'knieR': (105, 2)}, 'C': {'knieR': (115, 3)}})


# ---------- #2310 Umsetzen mit Ausfallschritt ----------
# Züge wie beim Umsetzen (#2264); Fang im Ausfallschritt: linker Fuß 55 cm vor (Schienbein senkrecht, Knie 90°),
# rechter Fuß auf dem Ballen zurück, bis das hintere Knie 45° hat (Sprunggelenk 60 cm hinter dem Start, Schritt 115 cm);
# Stange auf den Schultern 104 cm. Vorderer Fuß 25 cm zurück, hinterer nach, Stand; ablegen.
SCL_BY = 0.655


def scl_poses():
    s0 = CP_START + (0.0,)
    t0 = (46.0, 38.0, -0.04, 0.0)
    x0 = (5.0, -5.0, 0.02, 0.06)
    S = lb_pull(*CP_START)
    U = lb_bar(lb_body(40.0, 6.0, 0.04), [0.0, LB_Y - 0.02, 1.05], LB_GX, 'high')
    C = lb_rack(lb_split(fy=0.55, by=SCL_BY, knee=90.0))
    F1 = lb_rack(lb_split(fy=0.30, by=SCL_BY, knee=12.0, vertical=False))
    T = lb_rack_at(4.0, 2.0)
    h0 = (20.0, 25.0, 0.12, 0.0)
    keys = [(0, 'S', S)] + lb_path(3, 15, s0, CD_K, step=3, name='A') + \
        lb_path(15, 18, CD_K, t0, step=3, name='B') + \
        [(21, 'X', lb_pull(*x0[:3], heel=x0[3])), (25, 'U', U), (31, 'C', C), (36, 'C1', C), (45, 'F', F1),
         (55, 'T', T), (60, 'T1', T), (72, 'H', lb_pull(*h0[:3]))] + \
        lb_path(78, 90, h0, CD_K, step=4, name='L') + lb_path(90, 102, CD_K, s0, step=4, name='M') + \
        [(102, 'S2', S)]
    return timed(keys, 108)


_SCL, _SCL_KEYS = scl_poses()
mv('ex-split-clean', _SCL,
   ('Langhantel 60 kg (Bumper Ø 45 cm) auf dem Heberboden, Stange 23 cm über der Fußmitte, knapp vor den '
    'Schienbeinen; Füße hüftbreit, Hakengriff 55 cm; Knie 100°, Rücken gerade 38° über der Waagerechten, Schultern über '
    'der Stange.',
    {'A9': 'Erster und zweiter Zug wie beim Umsetzen.',
     'X': 'Streckung: Fersen 6 cm, Stange an der Leiste.',
     'C': 'Ausfallschritt-Fang: links 55 cm vor (Schienbein senkrecht, Knie 90°), rechts auf dem Ballen 60 cm zurück '
          '(Knie 45°); Ellbogen herum, Stange auf den Schultern 104 cm; Rumpf senkrecht.',
     'F': 'Vorderer Fuß 25 cm zurück, dann der hintere nach; Stand.',
     'H': 'Ablegen: Stange über die Oberschenkel zum Boden.'},
    'Rumpf senkrecht im Fang.',
    'Vorderes Knie weit vor den Zehen.'),
   seq_of(_SCL_KEYS),
   {'cam': [-4.2, -1.5, 1.00], 'target': [0.0, -0.05, 0.85], 'lens': 30},
   props=platform() + _GR.langhantel('BB', scheibe=CN_PLATE),
   soll={'S': {'knieR': (100, 2)}, 'C': {'knieL': (90, 2), 'knieR': (45, 3)}})


# ---------- #2311 Ausfallstoßen (Split Jerk) ----------
# Gleicher Ablauf wie das Stoßen (#2281): Dip (Knie 30°), Drive, Ausfallschritt-Fang (vorn 50 cm, Knie 70°, hinten
# 64 cm auf dem Ballen, Knie 25°), Füße zusammen vorn zuerst, Stange vor dem Gesicht vorbei zurück auf die Schultern.
_SPJ, _SPJ_KEYS = je_poses()
mv('ex-split-jerk', _SPJ,
   ('Langhantel 60 kg (Bumper) in der Frontposition auf den vorderen Schultern (Stange 147 cm), Griff 55 cm, Ellbogen '
    'etwas tiefer als beim Umsetzen; Füße hüftbreit unter den Hüften, Fußspitzen 10° außen; Rumpf senkrecht.',
    {'D': 'Dip: Knie 30°, Becken 3 cm tiefer, Hüfte bleibt über den Fersen.',
     'V': 'Drive: über die Fersen umkehren, Fersen 3 cm hoch, die Stange springt von den Schultern (155 cm).',
     'K': 'Ausfallschritt-Fang: links 50 cm vor (Schienbein senkrecht, Knie 70°), rechts 64 cm zurück auf dem Ballen '
          '(Knie 25°); Stange mit gestreckten Armen 176 cm über dem Becken.',
     'F1': 'Füße zusammen: vorderer Fuß 20 cm zurück, dann der hintere vor; Stand, Stange 205 cm.',
     'R1': 'Senken: Stange vor dem Gesicht vorbei zurück auf die Schultern.'},
    'Rumpf senkrecht.',
    'Rücksprung: vorderer Fuß setzt zurück und hinten bleibt stehen.'),
   seq_of(_SPJ_KEYS),
   {'cam': [-4.2, -1.5, 1.30], 'target': [0.0, -0.05, 1.10], 'lens': 30},
   props=_GR.langhantel('BB', scheibe=CN_PLATE),
   soll={'K': {'knieL': (70, 2), 'knieR': (25, 3)}, 'D': {'knieR': (30, 2)}})


# ---------- #2312 Reißen mit Ausfallschritt ----------
# Züge wie beim Reißen (#2309); Fang im Ausfallschritt wie #2310 (vorn 55 cm, Knie 90°, Schienbein senkrecht; hinten
# auf dem Ballen, Knie 45°), Arme gestreckt, Stange 144 cm über dem Becken; vorderer Fuß 25 cm zurück, hinterer nach,
# Stand (Stange 186 cm); ablegen.
def ssn_poses():
    t0 = (46.0, 38.0, -0.04, 0.0)
    x0 = (5.0, -5.0, 0.02, 0.06)
    S = lb_pull(*SN_START[:3], gx=SN_GX)
    U, V = sn_turnover()

    def split_over(**kw):
        K = lb_split(**kw)
        return lb_over(K, bar_y=(joint(K, 'thighL')[1] + joint(K, 'thighR')[1]) / 2, gx=SN_GX)
    C = split_over(fy=0.55, by=SCL_BY, knee=90.0)
    F1 = split_over(fy=0.30, by=SCL_BY, knee=12.0, vertical=False)
    O = lb_over(lb_body(4.0, 0.0, 0.0), gx=SN_GX)
    F = lb_bar(lb_body(4.0, 0.0, 0.0, head=-15.0), [0.0, LB_Y - 0.08, 1.55], SN_GX, 'out')
    G2 = lb_bar(lb_body(4.0, 0.0, 0.0, head=-8.0), [0.0, LB_Y - 0.10, 1.25], SN_GX, 'out')
    h0 = (8.0, 6.0, 0.02, 0.0)
    keys = [(0, 'S', S)] + lb_path(2, 17, SN_START, SN_K, step=3, gx=SN_GX, name='A')[1:] + \
        lb_path(17, 21, SN_K, t0, step=2, gx=SN_GX, name='B') + \
        [(24, 'X', lb_pull(*x0[:3], gx=SN_GX, heel=x0[3])), (27, 'U', U), (30, 'V', V), (34, 'C', C), (38, 'C1', C),
         (47, 'F1', F1), (57, 'O', O), (61, 'O1', O), (67, 'F', F), (72, 'G', G2), (79, 'H', lb_pull(*h0[:3], gx=SN_GX))] + \
        lb_path(82, 92, h0, SN_K, step=5, gx=SN_GX, name='L') + lb_path(92, 104, SN_K, SN_START, step=4, gx=SN_GX, name='M') + \
        [(104, 'S2', S)]
    return timed(keys, 108)


_SSN, _SSN_KEYS = ssn_poses()
mv('ex-split-snatch', _SSN,
   ('Langhantel 60 kg (Bumper Ø 45 cm) auf dem Heberboden, Stange 22,5 cm über dem Mittelfuß; Füße hüftbreit, '
    'Hakengriff 120 cm, Arme gestreckt; Knie 105°, Rumpf 65° vor (Rücken gerade 25° über der Waagerechten), Hüftgelenke '
    '48 cm, Schultern vor der Stange.',
    {'A11': 'Erster Zug: Rückenwinkel bleibt, Stange 52 cm; dann Übergang und Streckung auf die Ballen.',
     'V': 'Unter die Stange: Ellbogen hoch, Kopf zurück, die Stange geht vor der Stirn vorbei.',
     'C': 'Ausfallschritt-Fang: links 55 cm vor (Schienbein senkrecht, Knie 90°), rechts 60 cm zurück auf dem Ballen '
          '(Knie 45°); Arme gestreckt, Stange 144 cm über dem Becken; Rumpf senkrecht.',
     'F1': 'Füße zusammen: vorderer Fuß 25 cm zurück, dann der hintere vor; Stand, Stange 186 cm.',
     'F': 'Ablegen: vor dem Gesicht vorbei, über die Oberschenkel zum Boden.'},
    'Rumpf senkrecht im Fang.',
    'Stange vor dem Kopf.'),
   seq_of(_SSN_KEYS),
   {'cam': [-4.4, -1.5, 1.10], 'target': [0.0, -0.05, 1.00], 'lens': 30},
   props=platform() + _GR.langhantel('BB', scheibe=CL_PLATE),
   soll={'S': {'knieR': (105, 2)}, 'C': {'knieL': (90, 2), 'knieR': (45, 3)}})


# ---------- #2313 Stoßen in die Hocke ----------
# Dip und Drive wie beim Stoßen (#2281); die Füße springen auf Schulterbreite, Fang in der tiefen Hocke mit gestreckten
# Armen (Knie 140°, Rumpf 10° vor, Becken 34 cm), Stange über dem Mittelfuß 142 cm; aufstehen (Stange 207 cm), Stange vor
# dem Gesicht vorbei zurück auf die Schultern, Füße wieder hüftbreit.
SQJ_CATCH = (140.0, 10.0, 0.10)


def sqj_poses():
    keys = jk_poses(0)[:4]
    C = lb_over(lb_body(*SQJ_CATCH, **CP_WIDE))
    top = (4.0, 0.0, 0.0)
    rise = []
    for f in range(30, 62, 4):
        t = (f - 26) / 36
        v = [SQJ_CATCH[i] + (top[i] - SQJ_CATCH[i]) * t for i in range(3)]
        rise.append((f, 'R%d' % f, lb_over(lb_body(*v, **CP_WIDE))))
    O = lb_over(lb_body(*top, **CP_WIDE))
    O2 = lb_bar(lb_body(6.0, 0.0, 0.0, head=-15.0, **CP_WIDE), [0.0, LB_Y - 0.06, 1.62], LB_GX, 'front')
    R1 = lb_rack_at(4.0, 2.0, low=JK_LOW, **CP_WIDE)
    R2 = lb_rack_at(4.0, 2.0, low=JK_LOW)
    keys += [(22, 'C', C), (26, 'C1', C)] + rise + [(62, 'O', O), (68, 'O1', O), (80, 'O2', O2), (92, 'R1', R1),
                                                     (100, 'R2', R2)]
    return timed(keys, 108)


_SQJ, _SQJ_KEYS = sqj_poses()
mv('ex-squat-jerk', _SQJ,
   ('Langhantel 60 kg (Bumper) in der Frontposition auf den vorderen Schultern (Stange 147 cm), Griff 55 cm, Ellbogen '
    'etwas tiefer als beim Umsetzen; Füße hüftbreit, Fußspitzen 10° außen; Rumpf senkrecht.',
    {'D': 'Dip: Knie 30°, Rumpf senkrecht.',
     'V': 'Drive: Beine strecken, Fersen hoch, die Stange springt von den Schultern, Kopf zurück.',
     'C': 'Fang tief: Füße auf Schulterbreite, tiefe Hocke (Knie 140°, Becken 34 cm, Rumpf 10° vor), Arme gestreckt, '
          'Stange über dem Mittelfuß 142 cm.',
     'O': 'Aufgestanden: Stange 203 cm.',
     'R1': 'Senken: Stange vor dem Gesicht vorbei auf die Schultern, Füße wieder hüftbreit.'},
    'Rumpf aufrecht, Stange über dem Mittelfuß.',
    'Fang mit gebeugten Armen.'),
   seq_of(_SQJ_KEYS),
   {'cam': [-4.2, -1.5, 1.10], 'target': [0.0, -0.05, 1.00], 'lens': 30},
   props=_GR.langhantel('BB', scheibe=CN_PLATE),
   soll={'D': {'knieR': (30, 2)}, 'C': {'knieR': (140, 2), 'rumpf': (10, 2), 'ellbogenR': (2, 3)}})


# ---------- #2314 Umsetzen mit zwei Kettlebells ----------
# Aufbau wie #2268: zwei 12-kg-Kettlebells zwischen den Füßen (Kugelmitten 24 cm auseinander), Stand breit; die Henkel
# am Boden erreichen die Hände erst mit Hüfte 117° (Knie 60°, Rumpf 70° vor). Rückschwung zwischen den Knien,
# Hüftstreckung, Zug dicht am Körper, Einwickeln ins Rack; zurück zwischen die Beine und auf den Boden.
def tkc_poses():
    S = kp_both(kp_body(60.0, 70.0), kb_floor_arm)
    L = kp_both(kp_body(40.0, 60.0), kb_hang_arm, 0.0, KP_GX)
    B = kp_both(kp_body(35.0, 58.0), kb_hang_arm, -28.0, KP_GX)
    H = kp_both(kp_body(15.0, 22.0), kb_hang_arm, 10.0, KP_GX)
    P = kp_both(kp_body(8.0, 6.0, heel=0.03), kb_pull_arm, 0.32, fwd=0.14, gx=0.14)
    R = kp_both(kp_body(4.0, 2.0), kb_rack_arm)
    keys = [(0, 'S', S), (3, 'L', L), (9, 'B', B), (14, 'H', H), (18, 'P', P), (22, 'R', R), (27, 'R1', R),
            (33, 'P2', P), (38, 'H2', H), (44, 'B2', B), (50, 'L2', L), (55, 'S2', S)]
    return timed(keys, 60)


_TKC, _TKC_KEYS = tkc_poses()
mv('ex-two-arm-kettlebell-clean', _TKC,
   ('Zwei 12-kg-Kettlebells zwischen den Füßen, Kugelmitten 24 cm auseinander; Stand breit (Sprunggelenke 64 cm '
    'auseinander, Fußspitzen 25° außen); Hüfte 117°, Knie 60°, Rumpf 70° vor, Blick nach vorn, Hände an den Henkeln.',
    {'B': 'Rückschwung: beide zwischen den Knien nach hinten.',
     'R': 'Streckung von Beinen und Hüfte, Zug dicht am Körper, Einwickeln: beide im Rack, Griffe vor der Brust '
          '(138 cm), Kugeln außen auf den Unterarmen, Ellbogen an den Rippen.',
     'P2': 'Zurück: Kugeln fallen vor den Körper, schwingen zwischen den Beinen zurück und werden abgestellt.'},
    'Rücken.',
    'Armzug, Kugeln schlagen auf die Unterarme.'),
   seq_of(_TKC_KEYS),
   {'cam': [-1.9, -3.3, 1.20], 'target': [0.0, 0.0, 0.90], 'lens': 30},
   props=kb_rack_props('L', KB_BLUE) + kb_rack_props('R', KB_BLUE),
   soll={'S': {'knieR': (60, 3)}})


# ---------- #2315 Stoßen mit zwei Kettlebells (12 kg) ----------
# Ablauf wie #2269 (jd_poses): Dip 10 cm, Drive, zweiter Dip mit gestreckten Armen, aufrichten, zurück ins Rack.
_TKJ, _TKJ_KEYS = jd_poses()
mv('ex-two-arm-kettlebell-jerk', _TKJ,
   ('Zwei 12-kg-Kettlebells im Rack (Griffe 141 cm, Kugeln außen auf den Unterarmen), Ellbogen an den Rippen; Stand '
    'schulterbreit, Fußspitzen 15° außen.',
    {'D': 'Dip: Knie 56°, Becken 10 cm tiefer, Rumpf aufrecht.',
     'V': 'Drive: schnell umkehren, Beine strecken, Fersen hoch, die Kettlebells steigen.',
     'K': 'Zweiter Dip: Fang mit gestreckten Armen in der kleinen Kniebeuge (Knie 56°).',
     'O': 'Aufrichten: Kettlebells über dem Kopf, Griffe 205 cm.',
     'R1': 'Zurück ins Rack, Knie federn ab.'},
    'Rumpf.',
    'Drücken aus den Armen.'),
   seq_of(_TKJ_KEYS),
   {'cam': [-1.9, -3.3, 1.20], 'target': [0.0, 0.0, 1.05], 'lens': 30},
   props=kb_rack_props('L', KB_BLUE) + kb_rack_props('R', KB_BLUE),
   soll={'D': {'knieR': (56.5, 3)}, 'O': {'ellbogenR': (0, 4)}})
