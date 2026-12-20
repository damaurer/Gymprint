"""Neubau nach den Bewegungsabläufen (Epic #1861), Muster lunge. Je Übung eine Bewegung a-<slug> nach
docs/bewegungsablaeufe/lunge/<slug>.md; SOLL hält die Werte der Beschreibung fest, bauen.py misst nach.
"""
import math

import geraete as G
from ablauf_carry import db_in_hand, kb_rack_props

from ablauf_lib import BECKENKAMM, ROOT0, ankle_to, body, dir_to, hand_body, hand_to, joint, s

M = {}
SPEC = {}
SOLL = {}


def mv(slug, poses, spec, seq, cam, props=(), ground='none', soll=None):
    mid = 'a-' + slug[3:]
    M[mid] = dict(cam, anchor=ROOT0, ground=ground, hold='none', props=list(props), poses=poses, seq=seq, slug=slug)
    SPEC[mid] = {'start': spec[0], 'pose': spec[1], 'ruhig': spec[2], 'boden': spec[3]}
    SOLL[mid] = soll or {}


# ---------- Ausfallschritt rückwärts (Grundform) ----------
# Modell: Sprunggelenke im Stand 8,8 cm, Bein 84,9 cm → Hüftgelenke 93,7 cm. Unten steht das vordere Schienbein
# senkrecht (Knie 90°, Oberschenkel waagerecht): Hüftgelenke 49 cm, 45 cm hinter dem vorderen Sprunggelenk. Das hintere
# Knie bleibt 5 cm über dem Boden (Kniegelenk 11 cm, auf der Matte läge es bei 6 cm): der hintere Oberschenkel zeigt
# 32° schräg nach hinten unten. Hinterer Fuß auf dem Ballen (Zehengelenk 4,6 cm, Fuß 60° steil).
LG_X = 0.09            # Sprunggelenke neben der Mitte (hüftbreit)
LG_ANK = 0.088
LG_KNEE_BACK = 0.11
LG_BALL = 0.046
LG_FOOT_DEG = 60.0
LG_THIGH = 0.449
LG_SHIN = 0.402
LG_R = 0.18
LG_STAND = 0.939       # Hüftgelenke im Stand (Knie 2°)
FOOT_STAND = [0.0, -math.cos(math.radians(8.5)), -math.sin(math.radians(8.5))]


def _foot_back():
    a = math.radians(LG_FOOT_DEG)
    return [0.0, -math.cos(a), -math.sin(a)]


def lg_bottom_geo(front='L', knee_back=LG_KNEE_BACK):
    """Lage unten: Hüftmitte (y hinter dem vorderen Sprunggelenk, z), hinteres Sprunggelenk (y, z)."""
    hip_z = LG_ANK + LG_SHIN
    hip_y = LG_THIGH
    drop = hip_z - knee_back
    knee_y = hip_y + math.sqrt(LG_THIGH ** 2 - drop ** 2)
    fa = math.radians(LG_FOOT_DEG)
    ank_z = LG_BALL + 0.173 * math.sin(fa)
    ank_y = knee_y + math.sqrt(LG_SHIN ** 2 - (ank_z - knee_back) ** 2)
    return hip_y, hip_z, ank_y, ank_z


def lg_pose(hip, front='L', back=None, hands=True, exact=False, fy=0.0, x=LG_X, lean=0.0):
    """Aufrecht, Hüftmitte bei hip = (y, z); vorderes Sprunggelenk am Startplatz (y 0), hinteres bei back = (y, z)
    auf dem Ballen (None = neben dem vorderen, Fuß flach)."""
    sf = 1 if front == 'L' else -1
    rear = 'R' if front == 'L' else 'L'
    p = body((0.0, hip[0], hip[1]), lean, head=lean)
    if exact:
        # Oberschenkel waagerecht nach vorn, Schienbein senkrecht; Pose so verschieben, dass das Sprunggelenk am Platz steht
        h = joint(p, 'thigh' + front)
        out = sf * x - h[0]
        p['thigh' + front] = dir_to('thigh' + front, [out, -math.sqrt(LG_THIGH ** 2 - out * out), 0.0])
        p['shin' + front] = dir_to('shin' + front, [0.0, 0.0, -1.0])
        a = joint(p, 'foot' + front)
        for k, t in (('dx', sf * x - a[0]), ('dy', fy - a[1]), ('dz', LG_ANK - a[2])):
            p[k] += t
    else:
        p = ankle_to(p, front, [sf * x, fy, LG_ANK], pole=(0.0, -1.0, 0.0))
    p['foot' + front] = dir_to('foot' + front, FOOT_STAND)
    if back is None:
        p = ankle_to(p, rear, [-sf * x, fy, LG_ANK], pole=(0.0, -1.0, 0.0))
        p['foot' + rear] = dir_to('foot' + rear, FOOT_STAND)
    else:
        p = ankle_to(p, rear, [-sf * x, back[0], back[1]], pole=(0.0, -1.0, -0.3))
        p['foot' + rear] = dir_to('foot' + rear, _foot_back())
    if hands:
        p = hand_body(p, 'L', *BECKENKAMM)
        p = hand_body(p, 'R', *BECKENKAMM)
    return p


def _leg_reach(front, back, hip_y, reach=0.845, x=LG_X):
    """Hüfthöhe, bei der das hintere Bein (fast gestreckt) den Ballen erreicht."""
    sf = 1 if front == 'L' else -1
    hx = -sf * 0.072
    dx, dy = -sf * x - hx, back[0] - hip_y
    return back[1] + math.sqrt(reach ** 2 - dx * dx - dy * dy)


def lg_poses(front='L', hands=True, knee_back=LG_KNEE_BACK):
    """Stand, Schritt aufgesetzt (Ballen hinten, Hüfte etwas zurück), unten."""
    hy, hz, by, bz = lg_bottom_geo(front, knee_back)
    back = (by, bz)               # Weltlage: vorderes Sprunggelenk bleibt bei y 0, Hüfte geht hy zurück
    stand = lg_pose((0.0, LG_STAND), front, hands=hands)
    step = lg_pose((hy, _leg_reach(front, back, hy)), front, back, hands=hands)
    air = lg_pose((0.5 * hy, 0.5 * (LG_STAND + step['dz'] - LG_R)), front, (0.55 * back[0], 0.16), hands=hands)
    rear = 'R' if front == 'L' else 'L'
    air['foot' + rear] = dir_to('foot' + rear, [0.0, -math.cos(math.radians(25)), -math.sin(math.radians(25))])
    low = lg_pose((hy, hz), front, back, exact=True, hands=hands)
    return stand, air, step, low, back


def lg_seq(names, t_step=0.5, t_down=0.8, t_up=0.9):
    """Folge für eine Seite: Stand → Schritt (über air) → unten → Schritt → Stand."""
    a, air, step, low = names
    up1 = s(t_up) * 2 // 5
    return [[a, step, s(t_step), [air]], [step, low, s(t_down)], [low, step, up1], [step, a, s(t_up) - up1, [air]]]


# ---------- #2054 Ausfallschritte rückwärts im Wechsel ----------
_A_L = lg_poses('L')      # rechter Fuß hinten
_A_R = lg_poses('R')      # linker Fuß hinten
mv('ex-alternate-back-lunges',
   {'A': _A_L[0], 'VR': _A_L[1], 'TR': _A_L[2], 'BR': _A_L[3], 'VL': _A_R[1], 'TL': _A_R[2], 'BL': _A_R[3]},
   ('Stand hüftbreit, Hände an den Hüften, Rumpf aufrecht.',
    {'TR': 'Rechter Fuß 108 cm zurück auf dem Ballen (Sprunggelenk), Becken 76 cm.',
     'BR': 'Unten: linkes Knie 90° senkrecht über dem Sprunggelenk, Becken 49 cm, rechtes Knie 5 cm über dem Boden '
           '(Gelenk 11 cm).',
     'BL': 'Gespiegelt: linkes Bein hinten.'},
    'Rumpf senkrecht, Hände an den Hüften, vorderer Fuß.',
    'Vorderer Fuß flach, hinterer auf dem Ballen.'),
   lg_seq(('A', 'VR', 'TR', 'BR')) + lg_seq(('A', 'VL', 'TL', 'BL')),
   {'cam': [-3.6, 0.30, 0.90], 'target': [0.0, 0.30, 0.65], 'lens': 52},
   soll={'BR': {'knieL': (90, 2), 'rumpf': (0, 2), 'becken': (None, None, 49), 'knieR': (70, 3)},
         'BL': {'knieR': (90, 2), 'rumpf': (0, 2), 'becken': (None, None, 49)},
         'A': {'knieL': (0, 3), 'knieR': (0, 3)}})


def lg_forward(front='L', hands=True, knee_back=LG_KNEE_BACK):
    """Ausfallschritt nach vorn: der hintere Fuß bleibt stehen, der vordere tritt nach vorn. Gleiche Lage unten wie
    rückwärts; Stand und Schritt in der Luft über dem hinteren Fuß. Gibt Stand, Luft, aufgesetzt, unten zurück."""
    _, _, step, low, back = lg_poses(front, hands, knee_back)
    sf = 1 if front == 'L' else -1
    stand = lg_pose((back[0], LG_STAND), front, hands=hands, fy=back[0])
    rear = 'R' if front == 'L' else 'L'
    hy = 0.5 * (back[0] + lg_bottom_geo(front, knee_back)[0])
    flat = (back[0], LG_ANK)
    air = lg_pose((hy, _leg_reach(front, flat, hy, 0.83)), front, flat, hands=hands, fy=0.45 * back[0])
    air['foot' + rear] = dir_to('foot' + rear, FOOT_STAND)
    air = ankle_to(air, front, [sf * LG_X, 0.45 * back[0], 0.16], pole=(0.0, -1.0, 0.0))
    air['foot' + front] = dir_to('foot' + front, [0.0, -math.cos(math.radians(10)), -math.sin(math.radians(10))])
    return stand, air, step, low, back


# ---------- Langhantel hinten auf den Schultern (Nackenablage) ----------
# Stange auf dem oberen Trapez: 4 cm über und 5 cm hinter den Schultergelenken; Obergriff je 40 cm neben der Mitte.
BB_UP, BB_BACK, BB_HX = 0.04, 0.05, 0.40


def with_back_bar(p, pt='BB', hx=BB_HX):
    sl, sr = joint(p, 'upperarmL'), joint(p, 'upperarmR')
    c = [(sl[i] + sr[i]) / 2 for i in range(3)]
    bar = [c[0], c[1] + BB_BACK, c[2] + BB_UP]
    p = dict(p, **{pt + 'x': bar[0], pt + 'y': bar[1], pt + 'z': bar[2]})
    for side, sx in (('L', 1), ('R', -1)):
        p = hand_to(p, side, [bar[0] + sx * hx, bar[1], bar[2]], (sx * 0.3, 0.6, -1.0), hand=[sx * 0.1, 0.8, 0.6])
    return p


def fw_seq(names, t_step, t_down, t_back):
    """Folge für eine Seite nach vorn: Stand → Schritt (über Luft) → unten → zurück über Schritt und Luft."""
    a, air, step, low = names
    b1 = s(t_back) * 2 // 5
    return [[a, step, s(t_step), [air]], [step, low, s(t_down)], [low, step, b1], [step, a, s(t_back) - b1, [air]]]


# ---------- #2055 Ausfallschritte stehend mit Langhantel ----------
# 40 kg: Stange 20 kg + je eine 10-kg-Bumperscheibe (Ø 45 cm, 4,5 cm, grün).
SCHEIBE_10 = (0.225, 0.045, '#2E7D4F')
_F_R = [with_back_bar(p) for p in lg_forward('R', hands=False)[:4]]
_F_L = [with_back_bar(p) for p in lg_forward('L', hands=False)[:4]]
mv('ex-barbell-lunges-standing',
   {'A': _F_R[0], 'VR': _F_R[1], 'TR': _F_R[2], 'BR': _F_R[3], 'VL': _F_L[1], 'TL': _F_L[2], 'BL': _F_L[3]},
   ('Langhantel 40 kg hinten auf dem oberen Trapez (149 cm), Obergriff 80 cm breit; Stand hüftbreit, Rumpf aufrecht.',
    {'TR': 'Rechter Fuß 108 cm vor dem linken aufgesetzt, Becken 76 cm.',
     'BR': 'Unten: rechtes Knie 90° senkrecht über dem Sprunggelenk, Becken 49 cm, Stange 104 cm, linkes Knie 5 cm '
           'über dem Boden.',
     'BL': 'Gespiegelt: links vorn.'},
    'Stange waagerecht, Rumpf senkrecht, hinterer Fuß.',
    'Vorderer Fuß flach, hinterer auf dem Ballen.'),
   fw_seq(('A', 'VR', 'TR', 'BR'), 0.6, 1.0, 1.4) + fw_seq(('A', 'VL', 'TL', 'BL'), 0.6, 1.0, 1.4),
   {'cam': [-5.0, -1.9, 1.20], 'target': [0.0, 0.55, 0.80], 'lens': 58},
   props=G.langhantel('BB', scheibe=SCHEIBE_10),
   soll={'BR': {'knieR': (90, 2), 'rumpf': (0, 2), 'becken': (None, None, 49), 'griffR': (None, None, 104)},
         'BL': {'knieL': (90, 2), 'rumpf': (0, 2), 'becken': (None, None, 49)},
         'A': {'knieL': (0, 3), 'knieR': (0, 3), 'griffR': (None, None, 149)}})


# ---------- #2056 Seitlicher Split Squat mit Langhantel ----------
# Sprunggelenke 110 cm auseinander, rechter Fuß 45° nach außen (Knie folgt dem Fuß), linker nach vorn.
SS_X = 0.55
SS_OUT = 45.0


def ss_pose(hip, lean):
    """Hüftmitte hip = (x, y, z) (x rechts negativ), Rumpf lean vor; Füße fest, Stange hinten auf den Schultern."""
    a = math.radians(SS_OUT)
    p = body(hip, lean, head=0)
    p = ankle_to(p, 'R', [-SS_X, 0.0, LG_ANK], pole=(-math.sin(a), -math.cos(a), 0.0))
    p['footR'] = dir_to('footR', [-math.sin(a) * math.cos(math.radians(8.5)), -math.cos(a) * math.cos(math.radians(8.5)),
                                  -math.sin(math.radians(8.5))])
    p = ankle_to(p, 'L', [SS_X, 0.0, LG_ANK], pole=(0.0, -1.0, 0.0))
    p['footL'] = dir_to('footL', FOOT_STAND)
    return with_back_bar(p)


def ss_solve(target, lean, guess, steps=40):
    """Hüftmitte (x, y, z) so, dass die Winkel target = {Name: Grad} erreicht sind (gedämpftes Newton-Verfahren mit
    Rückschritt; bei zwei Winkeln bleibt y fest)."""
    import messung
    import numpy as np
    names = list(target)
    free = [0, 1, 2] if len(names) == 3 else [0, 2]

    def err(h):
        w = messung.winkel(ss_pose(h, lean), ROOT0)[0]
        return np.array([w[n] - target[n] for n in names])

    h = np.array(guess, dtype=float)
    f = err(h)
    for _ in range(steps):
        if np.max(np.abs(f)) < 0.05:
            break
        J = np.zeros((len(names), len(free)))
        for c, k in enumerate(free):
            g = h.copy()
            g[k] += 1e-3
            J[:, c] = (err(g) - f) / 1e-3
        d = np.linalg.lstsq(J, -f, rcond=None)[0]
        d = d * min(1.0, 0.03 / max(1e-9, np.max(np.abs(d))))
        t = 1.0
        while t > 1e-3:
            g = h.copy()
            g[free] += t * d
            fg = err(g)
            if np.linalg.norm(fg) < np.linalg.norm(f):
                h, f = g, fg
                break
            t /= 2
        else:
            break
    return [float(v) for v in h]


SS_START = (-0.00188, 0.0, 0.79071)         # ss_solve({'knieR': 5, 'knieL': 5}, 0, …)
SS_LOW = (-0.20463, 0.01826, 0.58853)         # ss_solve({'knieR': 95, 'knieL': 10, 'huefteR': 80}, 20, …)
mv('ex-barbell-side-split-squat', {'A': ss_pose(SS_START, 0), 'B': ss_pose(SS_LOW, 20)},
   ('Langhantel 40 kg hinten auf dem oberen Trapez (134 cm), Obergriff 80 cm breit; Sprunggelenke 110 cm auseinander, '
    'rechter Fuß 45° nach außen, linker nach vorn; Knie 5°, Becken 79 cm.',
    {'B': 'Unten: rechtes Knie 95° in Richtung des Fußes, rechte Hüfte 80°, linkes Knie 10°, Rumpf 20° vor; Becken '
          '59 cm, 20 cm nach rechts; Stange 110 cm.'},
    'Stange waagerecht, Füße.',
    'Beide Füße flach.'),
   [['A', 'B', s(1.4)], ['B', 'A', s(1.6)], ['A', 'B', s(1.4)], ['B', 'A', s(1.6)]],
   {'cam': [-0.1, -4.6, 1.10], 'target': [-0.1, 0.0, 0.80], 'lens': 40},
   props=G.langhantel('BB', scheibe=SCHEIBE_10),
   soll={'A': {'knieR': (5, 1), 'knieL': (5, 1), 'rumpf': (0, 2)},
         'B': {'knieR': (95, 1), 'knieL': (10, 1), 'huefteR': (80, 1), 'rumpf': (20, 1), 'becken': (-20, None, 59)}})


# ---------- Ausfallschritt mit vorgeneigtem Unterschenkel (#2057 und folgende) ----------
def _circle_meet(c1, r1, c2, r2, up=True):
    """Schnittpunkt zweier Kreise in der Ebene (y, z); up wählt den oberen."""
    dy, dz = c2[0] - c1[0], c2[1] - c1[1]
    d = math.hypot(dy, dz)
    a = (r1 * r1 - r2 * r2 + d * d) / (2 * d)
    h = math.sqrt(max(0.0, r1 * r1 - a * a))
    my, mz = c1[0] + a * dy / d, c1[1] + a * dz / d
    o = [(my + h * dz / d, mz - h * dy / d), (my - h * dz / d, mz + h * dy / d)]
    return max(o, key=lambda q: q[1]) if up else min(o, key=lambda q: q[1])


def lunge_low(front, shin=10.0, knee=90.0, lean=20.0, gap=0.08, ball=0.85, x=0.075, fy=0.0, front_z=LG_ANK):
    """Unten: vorderes Sprunggelenk bei y = fy; Schienbein shin Grad vor, Knie knee Grad; Rumpf lean vor; hinteres Knie
    gap über dem Boden (Gelenk 6 cm + gap), hinterer Ballen (Zehengelenk 4,6 cm) ball hinter dem vorderen
    Sprunggelenk. Gibt Pose und hintere Sprunggelenkslage (y, z) zurück."""
    sf = 1 if front == 'L' else -1
    rear = 'R' if front == 'L' else 'L'
    rs, rt = math.radians(shin), math.radians(knee - shin)       # Oberschenkel gegen die Waagerechte (hinten hoch)
    hip_z = front_z + LG_SHIN * math.cos(rs) + LG_THIGH * math.sin(math.radians(90 - knee + shin))
    p = body((0.0, 0.3, hip_z), lean, head=lean)
    h = joint(p, 'thigh' + front)
    out = sf * x - h[0]
    tf = math.radians(90 - knee + shin)                            # Oberschenkel: vom Knie zur Hüfte so steil
    p['thigh' + front] = dir_to('thigh' + front, [out, -LG_THIGH * math.cos(tf), -LG_THIGH * math.sin(tf)])
    p['shin' + front] = dir_to('shin' + front, [0.0, math.sin(rs), -math.cos(rs)])
    p['foot' + front] = dir_to('foot' + front, FOOT_STAND)
    a = joint(p, 'foot' + front)
    for k, t in (('dx', 0.0), ('dy', fy - a[1]), ('dz', front_z - a[2])):
        p[k] += t
    hr = joint(p, 'thigh' + rear)
    kz = 0.06 + gap
    rem = LG_THIGH ** 2 - (hr[2] - kz) ** 2 - (hr[0] + sf * x) ** 2
    if rem < 0.02 ** 2:          # Knie reicht nicht so tief: Oberschenkel fast senkrecht (2 cm zurück)
        rem = 0.02 ** 2
        kz = hr[2] - math.sqrt(LG_THIGH ** 2 - rem - (hr[0] + sf * x) ** 2)
    ky = hr[1] + math.sqrt(rem)
    toe = (fy + ball, LG_BALL)
    ank = _circle_meet((ky, kz), LG_SHIN, toe, 0.173)
    p = ankle_to(p, rear, [-sf * x, ank[0], ank[1]], pole=(0.0, -1.0, -0.3))
    p['foot' + rear] = dir_to('foot' + rear, [0.0, toe[0] - ank[0], toe[1] - ank[1]])
    return p, ank


def lunge_back(front, lean=20.0, x=0.075, lift=0.03, stand_fwd=0.0, **kw):
    """Ausfallschritt rückwärts mit lunge_low: Stand, Fuß in der Luft (lift hoch, flach), Ballen aufgesetzt, unten."""
    low, ank = lunge_low(front, lean=lean, x=x, **kw)
    rear = 'R' if front == 'L' else 'L'
    c = [(joint(low, 'thighL')[i] + joint(low, 'thighR')[i]) / 2 for i in range(3)]
    stand = lg_pose((-stand_fwd, LG_STAND), front, hands=False, x=x)
    step = lg_pose((c[1], _leg_reach(front, ank, c[1], x=x)), front, ank, hands=False, x=x, lean=lean)
    step['foot' + rear] = low['foot' + rear]
    hz = 0.5 * (LG_STAND + _leg_reach(front, ank, c[1], x=x))
    air = lg_pose((0.5 * c[1], hz), front, (0.5 * ank[0], LG_ANK + lift), hands=False, x=x, lean=0.5 * lean)
    air['foot' + rear] = dir_to('foot' + rear, FOOT_STAND)
    return stand, air, step, low


# ---------- #2057 Ausfallschritt rückwärts mit Langhantel ----------
# Unten: vorderes Schienbein 10° vor, Knie 90°, Rumpf 20° vor, hinteres Knie 8 cm über dem Boden, hinterer Ballen
# 85 cm hinter dem vorderen Sprunggelenk; Fersen 15 cm auseinander; Hände je 10 cm außerhalb der Schultern.
# Damit die Stange im Stand über dem Fuß (Sprunggelenk) steht, steht die Hüfte 5 cm vor den Sprunggelenken (Beine 3° vor).
SB_FWD = 0.06
_SB_R = [with_back_bar(p, hx=0.275) for p in lunge_back('L', stand_fwd=SB_FWD)]      # rechter Fuß hinten
_SB_L = [with_back_bar(p, hx=0.275) for p in lunge_back('R', stand_fwd=SB_FWD)]
mv('ex-barbell-step-back-lunge',
   {'A': _SB_R[0], 'VR': _SB_R[1], 'TR': _SB_R[2], 'BR': _SB_R[3], 'VL': _SB_L[1], 'TL': _SB_L[2], 'BL': _SB_L[3]},
   ('Langhantel 40 kg auf dem oberen Trapez (149 cm, senkrecht über den Sprunggelenken; Hüfte 5 cm davor), Obergriff 55 cm breit; '
    'Fersen 15 cm auseinander, Knie gestreckt, Rumpf aufrecht.',
    {'VR': 'Rechter Fuß 3 cm über dem Boden auf dem Weg nach hinten.',
     'TR': 'Rechter Ballen 85 cm hinter dem linken Sprunggelenk aufgesetzt, Ferse hoch.',
     'BR': 'Unten: linkes Schienbein 10° vor, Knie 90°; Rumpf 20° vor; Hüftgelenke 56 cm, 38 cm hinter dem linken '
           'Sprunggelenk; rechter Oberschenkel fast senkrecht (Knie 16 cm hinter der Hüfte, 8 cm über dem Boden); '
           'Stange 106 cm, 26 cm hinter dem linken Sprunggelenk.',
     'BL': 'Gespiegelt: linker Fuß hinten.'},
    'Vorderer Fuß ganz am Boden, Stange waagerecht, Kopf in Verlängerung des Rumpfs.',
    'Vorderer Fuß flach, hinterer auf dem Ballen.'),
   fw_seq(('A', 'VR', 'TR', 'BR'), 0.6, 1.0, 1.4) + fw_seq(('A', 'VL', 'TL', 'BL'), 0.6, 1.0, 1.4),
   {'cam': [-5.0, -1.6, 1.20], 'target': [0.0, 0.35, 0.80], 'lens': 58},
   props=G.langhantel('BB', scheibe=SCHEIBE_10),
   soll={'BR': {'knieL': (90, 1), 'rumpf': (20, 1), 'becken': (None, -37.5, 56)},
         'BL': {'knieR': (90, 1), 'rumpf': (20, 1), 'becken': (None, -37.5, 56)},
         'A': {'knieL': (0, 3), 'knieR': (0, 3), 'rumpf': (0, 2)}})


# ---------- Aufsteigen (Step-ups) ----------
def feet_pose(hip, lean, feet):
    """Hüftmitte hip = (y, z), Rumpf lean vor; feet = {Seite: ((x, y, z) Sprunggelenk, Fußrichtung)}."""
    p = body((0.0, hip[0], hip[1]), lean, head=0)
    for side, (ank, fd) in feet.items():
        p = ankle_to(p, side, list(ank), pole=(0.0, -1.0, 0.0))
        p['foot' + side] = dir_to('foot' + side, fd)
    return p


def _deg_foot(deg):
    a = math.radians(deg)
    return [0.0, -math.cos(a), -math.sin(a)]


def step_up_poses(box_h, ank_y, lead='R', x=LG_X, hip0=LG_STAND):
    """Stand vor der Box, führendes Bein auf die Box, hinauf, Stand oben; Sprunggelenke oben bei y = ank_y.
    Gibt Posen A (unten), R1/RA1/RA2 (führender Fuß hoch), M/UA2/UA1 (hinauf), T (oben) zurück."""
    sl = -1 if lead == 'R' else 1                    # x-Vorzeichen der führenden Seite
    tr = 'L' if lead == 'R' else 'R'
    za = box_h + LG_ANK
    floor = {lead: ((sl * x, 0.0, LG_ANK), FOOT_STAND), tr: ((-sl * x, 0.0, LG_ANK), FOOT_STAND)}
    top_lead = ((sl * x, ank_y, za), FOOT_STAND)
    top_tr = ((-sl * x, ank_y, za), FOOT_STAND)
    P = {'A': feet_pose((0.0, hip0), 0, floor)}
    P['RA1'] = feet_pose((-0.01, hip0 - 0.01), 3, dict(floor, **{lead: ((sl * x, -0.10, 0.40), _deg_foot(0))}))
    P['RA2'] = feet_pose((-0.03, hip0 - 0.02), 6, dict(floor, **{lead: ((sl * x, ank_y + 0.17, za + 0.13), _deg_foot(0))}))
    P['R1'] = feet_pose((-0.05, hip0 - 0.02), 8, dict(floor, **{lead: top_lead}))
    P['M'] = feet_pose((ank_y + 0.22, za + 0.38), 15, {lead: top_lead, tr: ((-sl * x, 0.02, 0.19), _deg_foot(60))})
    P['UA2'] = feet_pose((ank_y + 0.14, za + 0.50), 12, {lead: top_lead, tr: ((-sl * x, -0.12, 0.36), _deg_foot(10))})
    P['UA1'] = feet_pose((ank_y + 0.04, za + 0.74), 6, {lead: top_lead, tr: ((-sl * x, ank_y + 0.20, za + 0.13), _deg_foot(0))})
    P['T'] = feet_pose((ank_y, za + hip0 - LG_ANK), 0, {lead: top_lead, tr: top_tr})
    return P


def step_seq(t_up1, t_up2, t_down1, t_down2):
    return [['A', 'R1', s(t_up1), ['RA1', 'RA2']], ['R1', 'T', s(t_up2), ['M', 'UA2', 'UA1']],
            ['T', 'R1', s(t_down1), ['UA1', 'UA2', 'M']], ['R1', 'A', s(t_down2), ['RA2', 'RA1']]]


# ---------- #2058 Step-ups mit Langhantel ----------
# Holzbox 51 cm (Step-up-Höhe des Kastens), Fußspitzen 20 cm vor der Box (Vorderkante 37 cm vor den Sprunggelenken);
# oben stehen die Sprunggelenke 46 cm weiter vorn (Ferse 2 cm hinter der Kante auf der Box).
SU_BOX, SU_EDGE, SU_ANK = 0.51, -0.37, -0.46
_SU = {k: with_back_bar(p) for k, p in step_up_poses(SU_BOX, SU_ANK).items()}
mv('ex-barbell-step-ups', _SU,
   ('Langhantel 40 kg auf dem oberen Trapez (149 cm), Obergriff 80 cm breit; Stand hüftbreit, Fußspitzen 20 cm vor '
    'der 51 cm hohen Holzbox.',
    {'R1': 'Rechter Fuß ganz auf der Box (Sprunggelenk 46 cm vor dem Start), rechtes Knie 103°, Rumpf 8° vor.',
     'M': 'Hüfte über dem rechten Fuß, linker Fuß drückt vom Ballen ab.',
     'T': 'Oben: beide Füße auf der Box, Knie und Hüfte gestreckt; Stange 200 cm, 46 cm vor dem Start.'},
    'Stange waagerecht.',
    'Füße flach auf Boden bzw. Box, Fersen nicht über der Kante.'),
   step_seq(0.6, 1.2, 1.1, 1.1),
   {'cam': [-5.0, -2.2, 1.30], 'target': [0.0, -0.25, 0.95], 'lens': 52},
   props=G.kasten(0.0, SU_EDGE, SU_BOX) + G.langhantel('BB', scheibe=SCHEIBE_10),
   soll={'A': {'knieR': (0, 3), 'griffR': (None, None, 149)},
         'R1': {'knieR': (103, 3), 'rumpf': (8, 1)},
         'T': {'knieR': (0, 3), 'knieL': (0, 3), 'griffR': (None, 40, 200)}})


# ---------- Ausfallschritte im Gehen (mitgeführte Ansicht: Becken bleibt bei y 0, Füße gleiten) ----------
def walking_lunge(front, swing_knee=60.0, up_hip=0.925, x=LG_X):
    """Posen eines Schritts mit dem Bein front vorn: LAND (aufgesetzt), LOW (unten), UP (über dem vorderen Fuß
    aufgerichtet, das hintere Bein schwingt mit swing_knee neben der Wade vorbei), SW (Schwungbein vorn in der Luft)."""
    import messung
    sf = 1 if front == 'L' else -1
    rear = 'R' if front == 'L' else 'L'
    hy, hz, by, bz = lg_bottom_geo(front)
    # Weltlage aus lg_poses um hy verschoben: Becken bei y 0
    _, _, step, low, back = lg_poses(front, hands=False)
    for p in (step, low):
        p['dy'] -= hy
    land, low = step, low
    lo, hi = 0.10, 0.40
    for _ in range(30):
        m = (lo + hi) / 2
        up = lg_pose((0.0, up_hip), front, (0.06, m), hands=False, x=x)
        up['foot' + rear] = dir_to('foot' + rear, _deg_foot(-5))
        k = messung.winkel(up, ROOT0)[0]['knie' + rear]
        lo, hi = (lo, m) if k > swing_knee else (m, hi)
    sw = lg_pose((0.0, up_hip - 0.04), front, (-0.24, m - 0.02), hands=False, x=x, fy=0.20)
    sw['foot' + rear] = dir_to('foot' + rear, _deg_foot(-10))
    # Schwungbein vorn: vorderes Bein ist hier das Standbein (hinten), Schwungbein zielt nach vorn
    return {'LAND': land, 'LOW': low, 'UP': up, 'SW': sw}


# ---------- #2059 Ausfallschritte im Gehen mit Langhantel ----------
_WR = {k: with_back_bar(p) for k, p in walking_lunge('R', up_hip=0.93).items()}
_WL = {k: with_back_bar(p) for k, p in walking_lunge('L', up_hip=0.93).items()}
_W = {k + 'R': p for k, p in _WR.items()}
_W.update({k + 'L': p for k, p in _WL.items()})
mv('ex-barbell-walking-lunge', _W,
   ('Langhantel 40 kg auf dem oberen Trapez, Obergriff 80 cm breit; mitgeführte Ansicht (Becken bleibt im Bild, der '
    'Boden zieht nach hinten), Spur hüftbreit.',
    {'LANDR': 'Rechter Fuß 108 cm vor dem linken aufgesetzt, Becken 76 cm.',
     'LOWR': 'Unten: rechtes Knie 90° über dem Sprunggelenk, Becken 49 cm, linkes Knie 5 cm über dem Boden.',
     'UPR': 'Über der rechten Ferse aufgerichtet; linkes Bein schwingt mit Knie 60° neben der rechten Wade vorbei, '
            'Fuß 10 cm über dem Boden.',
     'SWR': 'Linker Fuß auf dem Weg nach vorn, dann wie oben gespiegelt.'},
    'Stange waagerecht, Rumpf aufrecht.',
    'Vorderer Fuß flach, hinterer auf dem Ballen; Schwungfuß in der Luft.'),
   [['LANDR', 'LOWR', s(0.8)], ['LOWR', 'UPR', s(0.8)], ['UPR', 'LANDL', s(0.6), ['SWR']],
    ['LANDL', 'LOWL', s(0.8)], ['LOWL', 'UPL', s(0.8)], ['UPL', 'LANDR', s(0.6), ['SWL']]],
   {'cam': [-5.0, -1.6, 1.10], 'target': [0.0, 0.0, 0.80], 'lens': 52},
   props=G.langhantel('BB', scheibe=SCHEIBE_10),
   soll={'LOWR': {'knieR': (90, 1), 'rumpf': (0, 2), 'becken': (None, None, 49)},
         'UPR': {'knieL': (60, 1)}, 'LOWL': {'knieL': (90, 1)}})


def hands_on_hips(p):
    p = hand_body(p, 'L', *BECKENKAMM)
    return hand_body(p, 'R', *BECKENKAMM)


# ---------- #2060 Ausfallschritte im Gehen (Körpergewicht) ----------
_BW = {k + 'R': hands_on_hips(p) for k, p in walking_lunge('R', up_hip=0.93).items()}
_BW.update({k + 'L': hands_on_hips(p) for k, p in walking_lunge('L', up_hip=0.93).items()})
_BW['A'] = lg_pose((0.0, LG_STAND), 'L')
mv('ex-bodyweight-walking-lunge', _BW,
   ('Stand hüftbreit, Hände an den Hüften; mitgeführte Ansicht (Becken bleibt im Bild, der Boden zieht nach hinten).',
    {'LANDR': 'Rechter Fuß 108 cm vor dem linken aufgesetzt, Becken 76 cm.',
     'LOWR': 'Unten: rechtes Knie 90° über dem Sprunggelenk, Becken 49 cm, linkes Knie 5 cm über dem Boden.',
     'UPR': 'Über der rechten Ferse aufgerichtet; linkes Bein schwingt mit Knie 60° vor (Fuß 10 cm hoch).',
     'LOWL': 'Gespiegelt: links vorn.'},
    'Rumpf aufrecht, Hände an den Hüften.',
    'Vorderer Fuß flach, hinterer auf dem Ballen; Schwungfuß in der Luft.'),
   [['A', 'LANDR', s(0.5)], ['LANDR', 'LOWR', s(0.7)], ['LOWR', 'UPR', s(0.8)],
    ['UPR', 'LANDL', s(0.5), ['SWR']], ['LANDL', 'LOWL', s(0.7)], ['LOWL', 'UPL', s(0.8)],
    ['UPL', 'LANDR', s(0.5), ['SWL']], ['LANDR', 'LOWR', s(0.7)], ['LOWR', 'UPR', s(0.8)]],
   {'cam': [-3.6, 0.0, 0.90], 'target': [0.0, 0.0, 0.62], 'lens': 46},
   soll={'LOWR': {'knieR': (90, 1), 'rumpf': (0, 2), 'becken': (None, None, 49)},
         'UPR': {'knieL': (60, 1)}, 'LOWL': {'knieL': (90, 1)}})


def turned(p, deg):
    """Ganze Figur um die Senkrechte durch die Hüftmitte drehen (Füße drehen auf der Stelle mit)."""
    from ablauf_lib import turn
    from lib import BONES
    c0 = [(joint(p, 'thighL')[i] + joint(p, 'thighR')[i]) / 2 for i in range(3)]
    q = turn(p, BONES, deg, 'z')
    c1 = [(joint(q, 'thighL')[i] + joint(q, 'thighR')[i]) / 2 for i in range(3)]
    q['dx'] += c0[0] - c1[0]
    q['dy'] += c0[1] - c1[1]
    return q


# ---------- #2061 Box Step-over ----------
# Holzbox liegend 51 cm hoch, 61 cm tief (Vorderkante 37 cm vor den Sprunggelenken). Oben stehen die Sprunggelenke über
# der Mitte (64 cm vor dem Start), unten hinter der Box 20 cm hinter der Hinterkante (Fersen), Sprunggelenke 125 cm vor
# dem Start.
SO_BOX, SO_EDGE, SO_DEPTH = 0.51, -0.37, 0.61
SO_TOP, SO_END = -0.64, -1.25


def step_over_poses():
    P = step_up_poses(SO_BOX, SO_TOP)
    za = SO_BOX + LG_ANK
    on_l = ((LG_X, SO_TOP, za), FOOT_STAND)
    on_r = ((-LG_X, SO_TOP, za), FOOT_STAND)
    end_l = ((LG_X, SO_END, LG_ANK), FOOT_STAND)
    end_r = ((-LG_X, SO_END, LG_ANK), FOOT_STAND)
    P['DA1'] = feet_pose((SO_TOP - 0.10, za + 0.80), 4, {'L': on_l, 'R': ((-LG_X, -1.03, za + 0.07), _deg_foot(0))})
    P['D1'] = feet_pose((-1.00, 0.88), 8, {'L': on_l, 'R': end_r})
    P['DA2'] = feet_pose((-1.12, 0.90), 4, {'R': end_r, 'L': ((LG_X, -1.06, za - 0.02), _deg_foot(0))})
    P['E'] = feet_pose((SO_END, LG_STAND), 0, {'L': end_l, 'R': end_r})
    for i, d in ((1, 60), (2, 120), (3, 180)):
        P['Q%d' % i] = turned(P['E'], d)
    return {k: hands_free(p) for k, p in P.items()}


def hands_free(p):
    """Arme hängen locker, leicht vor dem Körper (Hände neben den Oberschenkeln)."""
    from ablauf_lib import hand_body
    p = hand_body(p, 'L', (0.04, -0.62, 0.20), (-0.3, -0.2, 1.0), hand=(0.0, -1.0, 0.0))
    return hand_body(p, 'R', (0.04, -0.62, 0.20), (-0.3, -0.2, 1.0), hand=(0.0, -1.0, 0.0))


_SO = step_over_poses()
mv('ex-box-step-over', _SO,
   ('Stand hüftbreit, Fußspitzen 20 cm vor der 51 cm hohen Holzbox (61 cm tief), Arme hängen locker.',
    {'R1': 'Rechter Fuß auf der Mitte der Box.',
     'T': 'Oben: beide Füße auf der Mitte, Becken 145 cm.',
     'D1': 'Rechter Fuß hinter der Box am Boden (Fersen 20 cm hinter der Hinterkante), linker noch oben.',
     'E': 'Stand hinter der Box, Sprunggelenke 125 cm vor dem Start.',
     'Q3': 'Halbe Drehung auf der Stelle, Blick zurück zur Box.'},
    'Rumpf aufrecht.',
    'Füße flach auf Boden bzw. Box, Fersen nicht über der Kante.'),
   [['A', 'R1', s(0.6), ['RA1', 'RA2']], ['R1', 'T', s(0.8), ['M', 'UA2', 'UA1']],
    ['T', 'D1', s(0.7), ['DA1']], ['D1', 'E', s(0.7), ['DA2']], ['E', 'Q3', s(1.2), ['Q1', 'Q2']]],
   {'cam': [-4.2, -0.62, 1.00], 'target': [0.0, -0.62, 0.75], 'lens': 40},
   props=G.kasten(0.0, SO_EDGE, SO_BOX, tief=SO_DEPTH),
   soll={'T': {'knieR': (0, 3), 'knieL': (0, 3), 'becken': (None, None, 145)},
         'E': {'knieR': (0, 3), 'becken': (None, 124, None)}})


# ---------- Bulgarische Kniebeuge (hinterer Spann auf der Bank) ----------
BANK = 0.44
BG_ANK_Z = 0.50                 # Sprunggelenk 6 cm über dem Polster, wenn der Spann aufliegt
BG_FOOT = [0.0, 0.966, -0.26]  # Fuß vom Sprunggelenk nach hinten, Zehengelenk 1,5 cm über dem Polster


def bulgarian_low(front='R', knee=95.0, gap=0.08, x=LG_X, lean=0.0, ank_z=BG_ANK_Z, foot=BG_FOOT):
    """Unten: vorderer Oberschenkel waagerecht, Knie knee (Schienbein knee−90 Grad vor), vorderes Sprunggelenk bei y 0;
    hinteres Knie gap über dem Boden, hinteres Sprunggelenk auf der Bank. Gibt Pose und hinteres Sprunggelenk zurück."""
    sf = 1 if front == 'L' else -1
    rear = 'R' if front == 'L' else 'L'
    sh = math.radians(knee - 90.0)
    hip_z = LG_ANK + LG_SHIN * math.cos(sh)
    p = body((0.0, 0.3, hip_z), lean, head=lean)
    h = joint(p, 'thigh' + front)
    out = sf * x - h[0]
    p['thigh' + front] = dir_to('thigh' + front, [out, -math.sqrt(LG_THIGH ** 2 - out * out), 0.0])
    p['shin' + front] = dir_to('shin' + front, [0.0, math.sin(sh), -math.cos(sh)])
    p['foot' + front] = dir_to('foot' + front, FOOT_STAND)
    a = joint(p, 'foot' + front)
    p['dx'] += sf * x - a[0]
    p['dy'] += -a[1]
    p['dz'] += LG_ANK - a[2]
    hr = joint(p, 'thigh' + rear)
    kz = 0.06 + gap
    ky = hr[1] + math.sqrt(LG_THIGH ** 2 - (hr[2] - kz) ** 2 - (hr[0] + sf * x) ** 2)
    ay = ky + math.sqrt(LG_SHIN ** 2 - (ank_z - kz) ** 2)
    ank = (-sf * x, ay, ank_z)
    p = ankle_to(p, rear, list(ank), pole=(0.0, -1.0, -0.3))
    p['foot' + rear] = dir_to('foot' + rear, foot)
    return p, ank


def bulgarian_top(low, front='R', knee_top=5.0, lean=0.0, dy=0.0):
    """Oben: gleiche Füße, Becken senkrecht über der unteren Lage, so hoch, dass das vordere Knie knee_top hat."""
    import messung
    sf = 1 if front == 'L' else -1
    rear = 'R' if front == 'L' else 'L'
    ank_f = joint(low, 'foot' + front)
    ank_r = joint(low, 'foot' + rear)
    c = [(joint(low, 'thighL')[i] + joint(low, 'thighR')[i]) / 2 for i in range(3)]
    lo, hi = c[2], c[2] + 0.45
    for _ in range(40):
        m = (lo + hi) / 2
        p = body((0.0, c[1] + dy, m), lean, head=lean)
        p = ankle_to(p, front, ank_f, pole=(0.0, -1.0, 0.0))
        p['foot' + front] = low['foot' + front]
        p = ankle_to(p, rear, ank_r, pole=(0.0, -1.0, -0.3))
        p['foot' + rear] = low['foot' + rear]
        k = messung.winkel(p, ROOT0)[0]['knie' + front]
        lo, hi = (m, hi) if k > knee_top else (lo, m)
    return p


def hanging_dumbbells(p, out=0.045):
    """Arme hängen gestreckt neben dem Körper, Griffmitte senkrecht unter dem Schultergelenk, out nach außen;
    Neutralgriff (farmer_arms)."""
    from ablauf_carry import _arm_len, farmer_arms
    S = joint(p, 'upperarmL')
    r = min(_arm_len('L'), _arm_len('R')) - 1e-4
    return farmer_arms(S[0] + out, S[2] - math.sqrt(r * r - out * out), -S[1])(p)


# ---------- #2062 Bulgarische Kniebeuge mit Kurzhanteln ----------
_BG_LOW, _BG_ANK = bulgarian_low('R')
_BG_TOP = bulgarian_top(_BG_LOW)
_BG_EDGE = _BG_ANK[1] - 0.04          # Vorderkante des Polsters 4 cm vor dem linken Sprunggelenk
mv('ex-bulgarian-squat-with-dumbbells', {'A': hanging_dumbbells(_BG_TOP), 'B': hanging_dumbbells(_BG_LOW)},
   ('Rücken zur Flachbank (44 cm): linker Spann auf dem Polster (Sprunggelenk 50 cm), rechte Ferse 76 cm vor der '
    'Polsterkante; Kurzhanteln 2 × 12,5 kg hängen seitlich im Neutralgriff; Rumpf aufrecht, Becken 82 cm '
    '(rechtes Knie 5°).',
    {'B': 'Unten: Becken senkrecht auf 49 cm, rechter Oberschenkel waagerecht (Knie 95°), linkes Knie 8 cm über dem '
          'Boden; Hanteln sinken neben den Hüften mit.'},
    'Rumpf, hinterer Fuß.',
    'Rechter Fuß flach am Boden, linker Spann auf dem Polster.'),
   [['A', 'B', s(1.5)], ['B', 'A', s(1.5)], ['A', 'B', s(1.5)], ['B', 'A', s(1.5)]],
   {'cam': [-3.8, 0.45, 0.85], 'target': [0.0, 0.45, 0.60], 'lens': 44},
   props=G.flachbank(0.0, _BG_EDGE + 0.61, BANK) + [o for sd in 'LR' for o in db_in_hand(sd, 0.34, 0.10, 0.055, 0.0165)],
   soll={'A': {'knieR': (5, 1), 'rumpf': (0, 2), 'becken': (None, None, 82)},
         'B': {'knieR': (95, 1), 'huefteR': (90, 2), 'rumpf': (0, 2), 'becken': (None, None, 49),
               }})


# ---------- #2063 Bulgarische Kniebeuge ----------
# Linker Fußrücken liegt nur vorn auf: Zehenspitzen 5 cm hinter der Polsterkante, das Sprunggelenk hängt 18 cm vor der
# Kante auf 48,6 cm; so ergibt hinteres Knie 8 cm über dem Boden genau Knie 110°. Rumpf 10° vor, 2 × 10 kg.
BS_FOOT = [0.0, 0.985, -0.17]
_BS_LOW, _BS_ANK = bulgarian_low('R', lean=10.0, ank_z=0.486, foot=BS_FOOT)
_BS_TOP = bulgarian_top(_BS_LOW, lean=10.0)
_BS_EDGE = _BS_ANK[1] + (0.173 + 0.06) * BS_FOOT[1] - 0.05
mv('ex-bulgariansplit', {'A': hanging_dumbbells(_BS_TOP), 'B': hanging_dumbbells(_BS_LOW)},
   ('Rücken zur Flachbank (44 cm): linker Fußrücken liegt vorn auf dem Polster (Zehen 5 cm hinter der Kante), rechte '
    'Ferse 101 cm vor der Polsterkante; Kurzhanteln 2 × 10 kg hängen seitlich; Rumpf 10° vor, Becken 82 cm '
    '(rechtes Knie 5°).',
    {'B': 'Unten: Becken senkrecht auf 49 cm, rechtes Knie 95° (3,5 cm vor dem Sprunggelenk), linkes Knie 110°, '
          '8 cm über dem Boden; linke Hüfte gestreckt.'},
    'Fuß auf der Bank, Rumpf, Hanteln senkrecht.',
    'Rechter Fuß flach am Boden, linker Fußrücken auf dem Polster.'),
   [['A', 'B', s(1.5)], ['B', 'A', s(1.5)], ['A', 'B', s(1.5)], ['B', 'A', s(1.5)]],
   {'cam': [-3.8, 0.50, 0.85], 'target': [0.0, 0.50, 0.60], 'lens': 42},
   props=G.flachbank(0.0, _BS_EDGE + 0.61, BANK) + [o for sd in 'LR' for o in db_in_hand(sd, 0.33, 0.0975, 0.0525, 0.0165)],
   soll={'A': {'knieR': (5, 1), 'rumpf': (10, 1), 'becken': (None, None, 82)},
         'B': {'knieR': (95, 1), 'knieL': (110, 1.5), 'rumpf': (10, 1), 'becken': (None, None, 49)}})


def fw_lunge(front, x=LG_X, hands=True, swing_knee=60.0, **kw):
    """Ausfallschritt vorwärts mit lunge_low: Stand (über dem hinteren Fuß), Schwungbein in der Luft (Knie swing_knee,
    Fuß 8 cm über dem Boden), aufgesetzt, unten. Vorderes Sprunggelenk bei y 0."""
    import messung
    low, ank = lunge_low(front, x=x, **kw)
    sf = 1 if front == 'L' else -1
    rear = 'R' if front == 'L' else 'L'
    c = [(joint(low, 'thighL')[i] + joint(low, 'thighR')[i]) / 2 for i in range(3)]
    stand = lg_pose((ank[0], LG_STAND), front, hands=False, x=x, fy=ank[0])
    sy = c[1] + 0.12 * (ank[0] - c[1])
    sz = min(_leg_reach(front, ank, sy, x=x), LG_ANK + math.sqrt(0.845 ** 2 - sy ** 2))
    step = lg_pose((sy, sz), front, ank, hands=False, x=x)
    step['foot' + rear] = low['foot' + rear]
    # Luft: Standbein hinten flach, Schwungbein vorn auf halbem Weg, Knie swing_knee
    hy = ank[0] - 0.08
    lo_, hi_ = 0.12, 0.45
    for _ in range(30):
        m = (lo_ + hi_) / 2
        air = lg_pose((hy, LG_STAND - 0.01), front, (ank[0], LG_ANK), hands=False, x=x, fy=0.55 * ank[0])
        air = ankle_to(air, front, [sf * x, hy - 0.02, m], pole=(0.0, -1.0, 0.0))
        air['foot' + rear] = dir_to('foot' + rear, FOOT_STAND)
        air['foot' + front] = dir_to('foot' + front, _deg_foot(-5))
        k = messung.winkel(air, ROOT0)[0]['knie' + front]
        lo_, hi_ = (lo_, m) if k > swing_knee else (m, hi_)
    out = [stand, air, step, low]
    if hands:
        out = [hands_on_hips(p) for p in out]
    return out, ank


# ---------- #2064 Ausfallschritt (Körpergewicht) ----------
# Unten: vorderes Schienbein 5° vor, Knie 90°; Kniescheibe hinten 4 cm über dem Boden (Gelenk 10 cm); hinterer
# Zehenballen 86 cm hinter dem vorderen Sprunggelenk: hinteres Knie 85°, Oberschenkel 19° hinter der Senkrechten,
# Sprunggelenke 93 cm auseinander.
_BL_R, _ = fw_lunge('R', shin=5.0, knee=90.0, lean=0.0, gap=0.04, ball=0.86)
_BL_L, _ = fw_lunge('L', shin=5.0, knee=90.0, lean=0.0, gap=0.04, ball=0.86)
mv('ex-bw-lunge',
   {'A': _BL_R[0], 'VR': _BL_R[1], 'TR': _BL_R[2], 'BR': _BL_R[3], 'VL': _BL_L[1], 'TL': _BL_L[2], 'BL': _BL_L[3]},
   ('Stand, Füße hüftbreit (18 cm), Hände an den Hüften, Rumpf senkrecht.',
    {'VR': 'Rechtes Bein schwingt vor: Knie 60°, Fuß 10 cm über dem Boden.',
     'TR': 'Rechter Fuß 93 cm vor dem linken aufgesetzt, linke Ferse hebt sich, Gewicht vorn.',
     'BR': 'Unten: rechtes Knie 90°, Schienbein 5° vor; linkes Knie 85°, Kniescheibe 4 cm über dem Boden; Becken 53 cm.',
     'BL': 'Gespiegelt.'},
    'Rumpf senkrecht, Hände an den Hüften, Kopf.',
    'Vorderer Fuß flach, hinterer auf dem Ballen.'),
   [['A', 'TR', s(0.6), ['VR']], ['TR', 'BR', s(1.0)], ['BR', 'TR', s(0.6)], ['TR', 'A', s(0.3), ['VR']],
    ['A', 'TL', s(0.6), ['VL']], ['TL', 'BL', s(1.0)], ['BL', 'TL', s(0.6)], ['TL', 'A', s(0.3), ['VL']]],
   {'cam': [-3.6, 0.45, 0.90], 'target': [0.0, 0.45, 0.62], 'lens': 46},
   soll={'BR': {'knieR': (90, 1), 'knieL': (85, 3), 'rumpf': (0, 2), 'becken': (None, None, 53)},
         'VR': {'knieR': (60, 1)}, 'BL': {'knieL': (90, 1)}})


# ---------- #2065 Ausfallschritte stehend mit Kurzhanteln ----------
_DL_R = [hanging_dumbbells(p) for p in lg_forward('R', hands=False)[:4]]
_DL_L = [hanging_dumbbells(p) for p in lg_forward('L', hands=False)[:4]]
mv('ex-dumbbell-lunges-standing',
   {'A': _DL_R[0], 'VR': _DL_R[1], 'TR': _DL_R[2], 'BR': _DL_R[3], 'VL': _DL_L[1], 'TL': _DL_L[2], 'BL': _DL_L[3]},
   ('Stand hüftbreit, Kurzhanteln 2 × 12,5 kg hängen seitlich (Griffmitte 84 cm), Rumpf senkrecht.',
    {'TR': 'Rechter Fuß 108 cm vor dem linken aufgesetzt, Becken 76 cm.',
     'BR': 'Unten: rechtes Knie 90° über dem Sprunggelenk, Becken 49 cm, linkes Knie 5 cm über dem Boden; Hanteln '
           '40 cm.',
     'BL': 'Gespiegelt.'},
    'Arme, Rumpf.',
    'Vorderer Fuß flach, hinterer auf dem Ballen.'),
   fw_seq(('A', 'VR', 'TR', 'BR'), 0.6, 1.0, 0.9) + fw_seq(('A', 'VL', 'TL', 'BL'), 0.6, 1.0, 0.9),
   {'cam': [-3.8, 0.55, 0.90], 'target': [0.0, 0.55, 0.65], 'lens': 44},
   props=[o for sd in 'LR' for o in db_in_hand(sd, 0.34, 0.10, 0.055, 0.0165)],
   soll={'BR': {'knieR': (90, 1), 'rumpf': (0, 2), 'becken': (None, None, 49), 'griffR': (None, None, 40)},
         'A': {'griffR': (None, None, 84)}, 'BL': {'knieL': (90, 1)}})


def walking_lunge_low(front, swing_knee=60.0, up_hip=0.93, x=LG_X, **kw):
    """Wie walking_lunge, aber mit der Lage unten aus lunge_low (über fw_lunge): Becken bei y 0, Füße gleiten."""
    import messung
    (_, _, land, low), ank = fw_lunge(front, x=x, hands=False, **kw)
    rear = 'R' if front == 'L' else 'L'
    c = [(joint(low, 'thighL')[i] + joint(low, 'thighR')[i]) / 2 for i in range(3)]
    for p in (land, low):
        p['dy'] -= c[1]
    lo, hi = 0.10, 0.40
    for _ in range(30):
        m = (lo + hi) / 2
        up = lg_pose((0.0, up_hip), front, (0.06, m), hands=False, x=x)
        up['foot' + rear] = dir_to('foot' + rear, _deg_foot(-5))
        k = messung.winkel(up, ROOT0)[0]['knie' + rear]
        lo, hi = (lo, m) if k > swing_knee else (m, hi)
    sw = lg_pose((0.0, up_hip - 0.04), front, (-0.24, m - 0.02), hands=False, x=x, fy=0.20)
    sw['foot' + rear] = dir_to('foot' + rear, _deg_foot(-10))
    return {'LAND': land, 'LOW': low, 'UP': up, 'SW': sw}


# ---------- #2066 Ausfallschritte im Gehen mit Kurzhanteln ----------
# Beide Knie 90°: vorderes Schienbein 5° vor (Becken 53 cm), hinterer Oberschenkel 15° hinter der Senkrechten,
# Kniescheibe 3 cm über dem Boden (Gelenk 9 cm), hinterer Ballen 80–83,5 cm hinter dem vorderen Sprunggelenk.
# (Das Modell ist nicht ganz symmetrisch: rechts vorn reicht ein Ballenabstand von 80 cm für Knie 90°.)
DW_KW = dict(shin=5.0, knee=90.0, lean=0.0, gap=0.032)
_DW = {k + 'R': hanging_dumbbells(p) for k, p in walking_lunge_low('R', ball=0.80, **DW_KW).items()}
_DW.update({k + 'L': hanging_dumbbells(p) for k, p in walking_lunge_low('L', ball=0.835, **DW_KW).items()})
_DW['A'] = hanging_dumbbells(lg_pose((0.0, LG_STAND), 'L', hands=False))
mv('ex-dumbbell-lunges-walking', _DW,
   ('Stand hüftbreit, Kurzhanteln 2 × 12,5 kg hängen seitlich (84 cm); mitgeführte Ansicht (Becken bleibt im Bild, '
    'der Boden zieht nach hinten).',
    {'LANDR': 'Rechter Fuß 92 cm vor dem linken aufgesetzt.',
     'LOWR': 'Unten: beide Knie 90°, rechtes Schienbein 5° vor, Becken 53 cm, linkes Knie 3 cm über dem Boden; '
             'Hanteln 43 cm.',
     'UPR': 'Über der rechten Ferse aufgerichtet; linkes Bein schwingt mit Knie 60° vor.',
     'LOWL': 'Gespiegelt.'},
    'Arme hängen, Rumpf.',
    'Vorderer Fuß flach, hinterer auf dem Ballen; Schwungfuß in der Luft.'),
   [['A', 'LANDR', s(0.5)], ['LANDR', 'LOWR', s(0.7)], ['LOWR', 'UPR', s(0.8)],
    ['UPR', 'LANDL', s(0.5), ['SWR']], ['LANDL', 'LOWL', s(0.7)], ['LOWL', 'UPL', s(0.8)],
    ['UPL', 'LANDR', s(0.5), ['SWL']], ['LANDR', 'LOWR', s(0.7)], ['LOWR', 'UPR', s(0.8)]],
   {'cam': [-3.6, 0.0, 0.90], 'target': [0.0, 0.0, 0.62], 'lens': 46},
   props=[o for sd in 'LR' for o in db_in_hand(sd, 0.34, 0.10, 0.055, 0.0165)],
   soll={'LOWR': {'knieR': (90, 1), 'knieL': (90, 1.5), 'rumpf': (0, 2), 'becken': (None, None, 53)},
         'UPR': {'knieL': (60, 1)}, 'LOWL': {'knieL': (90, 1), 'knieR': (90, 1.5)}})


# ---------- #2067 Ausfallschritte mit Kurzhanteln ----------
# Vorderes Schienbein senkrecht, Knie 90° (Becken 49 cm); hinteres Knie 6 cm über dem Boden (Gelenk 12 cm).
_DK_R = [hanging_dumbbells(p) for p in lg_forward('R', hands=False, knee_back=0.12)[:4]]
_DK_L = [hanging_dumbbells(p) for p in lg_forward('L', hands=False, knee_back=0.12)[:4]]
mv('ex-dumbbell-lunges',
   {'A': _DK_R[0], 'VR': _DK_R[1], 'TR': _DK_R[2], 'BR': _DK_R[3], 'VL': _DK_L[1], 'TL': _DK_L[2], 'BL': _DK_L[3]},
   ('Stand hüftbreit, Kurzhanteln 2 × 12,5 kg hängen seitlich im Neutralgriff (84 cm), Rumpf senkrecht.',
    {'TR': 'Rechter Fuß vor dem linken aufgesetzt.',
     'BR': 'Unten: rechtes Knie 90°, Schienbein senkrecht, Becken 49 cm, linkes Knie 6 cm über dem Boden; Hanteln '
           '40 cm.',
     'BL': 'Gespiegelt.'},
    'Arme hängen gestreckt, Rumpf.',
    'Vorderer Fuß flach, hinterer auf dem Ballen.'),
   fw_seq(('A', 'VR', 'TR', 'BR'), 0.6, 1.0, 0.9) + fw_seq(('A', 'VL', 'TL', 'BL'), 0.6, 1.0, 0.9),
   {'cam': [-3.8, 0.55, 0.90], 'target': [0.0, 0.55, 0.65], 'lens': 44},
   props=[o for sd in 'LR' for o in db_in_hand(sd, 0.34, 0.10, 0.055, 0.0165)],
   soll={'BR': {'knieR': (90, 1), 'rumpf': (0, 2), 'becken': (None, None, 49), 'griffR': (None, None, 40)},
         'A': {'griffR': (None, None, 84)}, 'BL': {'knieL': (90, 1)}})


# ---------- #2068 Ausfallschritt rückwärts mit Kurzhanteln ----------
_DR_R = [hanging_dumbbells(p) for p in lg_poses('L', hands=False, knee_back=0.12)[:4]]     # rechter Fuß hinten
_DR_L = [hanging_dumbbells(p) for p in lg_poses('R', hands=False, knee_back=0.12)[:4]]
mv('ex-dumbbell-rear-lunge',
   {'A': _DR_R[0], 'VR': _DR_R[1], 'TR': _DR_R[2], 'BR': _DR_R[3], 'VL': _DR_L[1], 'TL': _DR_L[2], 'BL': _DR_L[3]},
   ('Stand hüftbreit, Kurzhanteln 2 × 12,5 kg hängen seitlich (84 cm), Rumpf aufrecht.',
    {'TR': 'Rechter Fuß 110 cm hinter dem linken auf dem Ballen.',
     'BR': 'Unten: linkes Knie 90°, Schienbein senkrecht, Becken 49 cm, rechtes Knie 6 cm über dem Boden; Hanteln '
           '39 cm.',
     'BL': 'Gespiegelt.'},
    'Vorderer Fuß, Arme.',
    'Vorderer Fuß flach, hinterer auf dem Ballen.'),
   lg_seq(('A', 'VR', 'TR', 'BR'), 0.6, 1.0, 0.9) + lg_seq(('A', 'VL', 'TL', 'BL'), 0.6, 1.0, 0.9),
   {'cam': [-3.8, 0.45, 0.90], 'target': [0.0, 0.45, 0.65], 'lens': 44},
   props=[o for sd in 'LR' for o in db_in_hand(sd, 0.34, 0.10, 0.055, 0.0165)],
   soll={'BR': {'knieL': (90, 1), 'rumpf': (0, 2), 'becken': (None, None, 49), 'griffR': (None, None, 39)},
         'A': {'griffR': (None, None, 84)}, 'BL': {'knieR': (90, 1)}})


# ---------- #2069 Step-ups mit Kurzhanteln ----------
_SD = {k: hanging_dumbbells(p) for k, p in step_up_poses(SU_BOX, SU_ANK).items()}
mv('ex-dumbbell-step-ups', _SD,
   ('Kurzhanteln 2 × 10 kg hängen seitlich (Neutralgriff); Stand hüftbreit, Fußspitzen 20 cm vor der 51 cm hohen '
    'Holzbox.',
    {'R1': 'Rechter Fuß ganz auf der Box (Sprunggelenk 46 cm vor dem Start), rechtes Knie 103°.',
     'M': 'Hüfte über dem rechten Fuß, linker Fuß drückt kaum ab.',
     'T': 'Oben: beide Füße auf der Box, Knie und Hüfte gestreckt, Becken 145 cm.'},
    'Hanteln senkrecht.',
    'Füße flach auf Boden bzw. Box, Fersen nicht über der Kante.'),
   step_seq(0.5, 1.0, 1.1, 0.9),
   {'cam': [-4.6, -1.6, 1.00], 'target': [0.0, -0.25, 0.90], 'lens': 46},
   props=G.kasten(0.0, SU_EDGE, SU_BOX) + [o for sd in 'LR' for o in db_in_hand(sd, 0.33, 0.0975, 0.0525, 0.0165)],
   soll={'R1': {'knieR': (103, 3)}, 'T': {'knieR': (0, 3), 'knieL': (0, 3), 'becken': (None, None, 145)}})


# ---------- #2070 Erhöhter Ausfallschritt rückwärts ----------
# Vorderer Fuß auf einer Stepper-Plattform 15 cm (60 × 40 cm, Fersen 10 cm vor der Hinterkante). Unten: vorderes
# Schienbein senkrecht, Knie 105° (Oberschenkel 15° zur Hüfte hin abwärts): Becken 52 cm. Hinterer Oberschenkel fast
# senkrecht, Kniegelenk 7,5 cm (Kniescheibe setzt fast auf), Ballen 77 cm hinter dem vorderen Sprunggelenk.
EB_H = 0.15


def elevated_back(front):
    sf = 1 if front == 'L' else -1
    rear = 'R' if front == 'L' else 'L'
    za = EB_H + LG_ANK
    low, ank = lunge_low(front, shin=0.0, knee=105.0, lean=0.0, gap=0.015, ball=0.77, x=LG_X, front_z=za)
    c = [(joint(low, 'thighL')[i] + joint(low, 'thighR')[i]) / 2 for i in range(3)]
    f_on = ((sf * LG_X, 0.0, za), FOOT_STAND)
    stand = feet_pose((0.0, LG_STAND + EB_H), 0, {front: f_on, rear: ((-sf * LG_X, 0.0, za), FOOT_STAND)})
    air = feet_pose((0.18, LG_STAND + EB_H - 0.05), 0, {front: f_on, rear: ((-sf * LG_X, 0.45, 0.20), _deg_foot(10))})
    sy = 0.9 * c[1]
    reach = _leg_reach(front, ank, sy)
    step = feet_pose((sy, min(reach, LG_STAND + EB_H - 0.06)), 0, {front: f_on, rear: ((-sf * LG_X, ank[0], ank[1]), _deg_foot(0))})
    step['foot' + rear] = low['foot' + rear]
    return [with_back_bar(p) for p in (stand, air, step, low)]


_EB_R = elevated_back('L')
_EB_L = elevated_back('R')


def eb_seq(n):
    a, v, t, b = n
    return [[a, t, s(0.6), [v]], [t, b, s(1.0)], [b, b, s(0.35)], [b, t, s(0.45)], [t, a, s(0.6), [v]]]


mv('ex-elevated-back-lunge',
   {'A': _EB_R[0], 'VR': _EB_R[1], 'TR': _EB_R[2], 'BR': _EB_R[3], 'VL': _EB_L[1], 'TL': _EB_L[2], 'BL': _EB_L[3]},
   ('Beide Füße hüftbreit auf einer 15 cm hohen Stepper-Plattform (Fersen 10 cm vor der Hinterkante); Langhantel 40 kg '
    'auf dem oberen Trapez (164 cm über dem Boden), Obergriff 80 cm breit.',
    {'TR': 'Rechter Fuß 87 cm hinter dem linken auf dem Boden (Ballen).',
     'BR': 'Unten: linkes Schienbein senkrecht, Knie 105°; Becken 52 cm über dem Boden; rechter Oberschenkel fast '
           'senkrecht, die Kniescheibe setzt fast auf; Stange 107 cm; kurz halten.',
     'BL': 'Gespiegelt.'},
    'Vorderer Fuß auf der Plattform, Stange, Rumpf.',
    'Vorderer Fuß flach auf der Plattform, hinterer auf dem Ballen am Boden.'),
   eb_seq(('A', 'VR', 'TR', 'BR')) + eb_seq(('A', 'VL', 'TL', 'BL')),
   {'cam': [-5.0, -1.4, 1.10], 'target': [0.0, 0.35, 0.80], 'lens': 52},
   props=G.stepper(0.0, 0.17, EB_H) + G.langhantel('BB', scheibe=SCHEIBE_10),
   soll={'BR': {'knieL': (105, 1), 'rumpf': (0, 2), 'becken': (None, None, 52), 'griffR': (None, None, 107)},
         'BL': {'knieR': (105, 1)}, 'A': {'knieR': (0, 3)}})


# ---------- Pistol Squat (einbeinig, rechts steht) ----------
PS_X = -0.05          # rechtes Sprunggelenk 5 cm rechts der Mitte, Becken über dem Standfuß


def pistol(knee, shin, lean, free, ank_x=PS_X):
    """Auf dem rechten Bein: Schienbein shin Grad vor, Knie knee Grad, Rumpf lean vor, rechter Fuß flach am Boden
    (Sprunggelenk bei y 0); linkes Bein gestreckt free Grad aus der Senkrechten nach vorn."""
    rs = math.radians(shin)
    tf = math.radians(knee - 90.0 - shin)          # Oberschenkel Hüfte → Knie gegen die Waagerechte (nach oben +)
    hip_z = LG_ANK + LG_SHIN * math.cos(rs) - LG_THIGH * math.sin(tf)
    p = body((0.0, 0.3, hip_z), lean, head=lean)
    h = joint(p, 'thighR')
    out = ank_x - h[0] - 0.0
    hor = math.sqrt(max(LG_THIGH ** 2 * math.cos(tf) ** 2 - out * out, 0.0))
    p['thighR'] = dir_to('thighR', [out, -hor, LG_THIGH * math.sin(tf)])
    p['shinR'] = dir_to('shinR', [0.0, math.sin(rs), -math.cos(rs)])
    p['footR'] = dir_to('footR', FOOT_STAND)
    a = joint(p, 'footR')
    p['dx'] += ank_x - a[0]
    p['dy'] += -a[1]
    p['dz'] += LG_ANK - a[2]
    f = math.radians(free)
    d = [0.0, -math.sin(f), -math.cos(f)]
    p['thighL'] = dir_to('thighL', d)
    p['shinL'] = dir_to('shinL', d)
    fd = math.radians(free - 10.0)                  # Fuß fast rechtwinklig zum Schienbein (10° gestreckt)
    p['footL'] = dir_to('footL', [0.0, -math.cos(fd), math.sin(fd)])
    return p


KB8_R = 0.08          # Kettlebell 8 kg (Guss): Kugel Ø 16 cm, Fenster 15 cm, Hörner 6 cm
KB8_COLOR = '#30343C'


def horns(p, fwd, z, half=0.085, pole=(0.6, 0.0, -1.0), r=KB8_R):
    """Beide Hände an den Hörnern einer Kettlebell: Griffmitten fwd vor der Schultermitte auf Höhe z, half neben der
    Mitte; Kugel hängt darunter (Pose-Punkte KB Kugelmitte, HL/HR Hornspitzen, BL/BR Hornfuß)."""
    sm = [(joint(p, 'upperarmL')[i] + joint(p, 'upperarmR')[i]) / 2 for i in range(3)]
    y = sm[1] - fwd
    for side, sx in (('L', 1), ('R', -1)):
        p = hand_to(p, side, [sx * half, y, z], (sx * pole[0], -pole[1], pole[2]))
    q = dict(p, KBx=0.0, KBy=y, KBz=z - 0.03 - r + 0.01)
    for side, sx in (('L', 1), ('R', -1)):
        q.update({'H' + side + 'x': sx * half, 'H' + side + 'y': y, 'H' + side + 'z': z + 0.035,
                  'B' + side + 'x': sx * half * 0.8, 'B' + side + 'y': y, 'B' + side + 'z': z - 0.035})
    return q


def horns_props(r=KB8_R, color=KB8_COLOR):
    c = '#2A2E37'
    return [{'t': 'ball', 'r': r, 'pt': 'KB', 'color': color},
            G.rohr('p:HL', 'p:HR', 0.0165, c), G.rohr('p:HL', 'p:BL', 0.0165, c), G.rohr('p:HR', 'p:BR', 0.0165, c)]


# ---------- #2071 Pistol Squat mit Kettlebell ----------
# Unten Knie 150°, Schienbein 35° vor (Sprunggelenk 35° Dorsalflexion), Rumpf 35° vor: Hüftgelenke 23 cm, 18 cm hinter
# dem Sprunggelenk, rechtes Knie 23 cm vor dem Sprunggelenk; damit beträgt die Hüftbeugung 150°.
_KP_A = horns(pistol(2.0, 1.0, 0.0, 30.0), 0.35, 1.20, pole=(0.5, 0.0, -1.0))
_KP_B = horns(pistol(150.0, 35.0, 35.0, 90.0), 0.55, 0.70, pole=(0.6, -0.3, -1.0))
mv('ex-kettlebell-pistol-squat', {'A': _KP_A, 'B': _KP_B},
   ('Stand auf dem rechten Bein (Hüftgelenke 94 cm), linkes Bein gestreckt 30° vor (Sprunggelenk 20 cm über dem '
    'Boden); Kettlebell 8 kg an den Hörnern, Kugel unten, Hände 35 cm vor den Schultern auf 120 cm, Ellbogen 90°.',
    {'B': 'Unten: rechtes Knie 150°, Schienbein 35° vor (Knie 23 cm vor dem Sprunggelenk), Hüftgelenke 23 cm, 18 cm '
          'hinter dem Sprunggelenk; Rumpf 35° vor; linkes Bein waagerecht; Hände 55 cm vor den Schultern auf 70 cm.'},
    'Rechte Ferse am Boden, linkes Bein gestreckt, Kettlebell senkrecht.',
    'Rechter Fuß flach am Boden, linker Fuß in der Luft.'),
   [['A', 'B', s(2.0)], ['B', 'B', s(1.0)], ['B', 'A', s(2.0)]],
   {'cam': [-3.6, 0.25, 0.70], 'target': [0.0, 0.20, 0.70], 'lens': 46},
   props=horns_props(),
   soll={'A': {'knieR': (3, 2), 'rumpf': (0, 2), 'becken': (None, None, 94), 'ellbogenR': (90, 5),
               'griffR': (None, None, 120)},
         'B': {'knieR': (150, 1), 'huefteR': (150, 2), 'rumpf': (35, 1), 'becken': (None, -17.5, 23),
               'griffR': (None, None, 70)}})


# ---------- Turkish Get-up (Ausfallschritt-Variante) ----------
def _hip_mid(p):
    return [(joint(p, 'thighL')[i] + joint(p, 'thighR')[i]) / 2 for i in range(3)]


def _sh_mid(p):
    return [(joint(p, 'upperarmL')[i] + joint(p, 'upperarmR')[i]) / 2 for i in range(3)]


def tg_trunk(pelvis, lean, side=0.0, roll=0.0, head=None):
    """Rumpf: lean Grad vor (negativ zurück), dann side Grad zur linken Seite gekippt (um die Längsachse des Bodens),
    dann roll Grad um die eigene Längsachse (positiv: rechte Schulter hoch); Mitte der Hüftgelenke bei pelvis."""
    from ablauf_lib import turn_about
    from lib import BONES
    p = body((0.0, 0.0, 1.0), lean, head=lean if head is None else head)
    if roll:
        c, sm = _hip_mid(p), _sh_mid(p)
        p = turn_about(p, BONES, [sm[i] - c[i] for i in range(3)], roll)
    if side:                     # Seitneigung nur in der Wirbelsäule: das Becken bleibt
        p = turn_about(p, [b for b in BONES if b != 'root' and not b.startswith(('thigh', 'shin', 'foot'))],
                       [0.0, 1.0, 0.0], side)
    c = _hip_mid(p)
    return dict(p, dx=p['dx'] + pelvis[0] - c[0], dy=p['dy'] + pelvis[1] - c[1], dz=p['dz'] + pelvis[2] - c[2])


def tg_arm_up(p):
    """Rechter Arm senkrecht über dem Schultergelenk gestreckt."""
    for b in ('upperarmR', 'forearmR', 'handR'):
        p[b] = dir_to(b, [0.0, 0.0, 1.0])
    return p


def tg_elbow(p, hdir, fdir, ez=0.05):
    """Linker Unterarm am Boden: Ellbogen ez hoch in waagerechter Richtung hdir vom Schultergelenk, Unterarm und Hand
    flach in Richtung fdir."""
    from lib import _blen
    S = joint(p, 'upperarmL')
    l1 = _blen('upperarmL')
    dz = ez - S[2]
    h = math.sqrt(max(l1 * l1 - dz * dz, 0.0))
    n = math.hypot(hdir[0], hdir[1])
    p['upperarmL'] = dir_to('upperarmL', [h * hdir[0] / n, h * hdir[1] / n, dz])
    p['forearmL'] = dir_to('forearmL', [fdir[0], fdir[1], -0.03])
    p['handL'] = dir_to('handL', [fdir[0], fdir[1], -0.06])
    return p


def _bisect(f, lo, hi, n=40):
    """Nullstelle von f zwischen lo und hi (Vorzeichenwechsel)."""
    flo = f(lo)
    for _ in range(n):
        m = (lo + hi) / 2
        fm = f(m)
        lo, hi, flo = (m, hi, fm) if (fm > 0) == (flo > 0) else (lo, m, flo)
    return (lo + hi) / 2


TG_FOOT_R = (-0.20, -0.45)       # rechtes Sprunggelenk: 45 cm fußwärts der Hüftgelenke, 20 cm rechts der Mitte
TG_HAND_L = (0.42, 0.0)          # linke Hand flach neben der Hüfte, 42 cm links der Mitte
TG_KNEE_L = (0.08, 0.05)         # linkes Knie am Boden, 50 cm hinter dem rechten Sprunggelenk


def tg_legs(p, left, foot_r=TG_FOOT_R):
    """Rechter Fuß flach an seinem Platz (Knie nach oben/vorn); linkes Bein: ('dir', Richtung, Fuß) gestreckt oder
    ('knee', Kniepunkt, Unterschenkelrichtung, Fuß)."""
    p = ankle_to(p, 'R', [foot_r[0], foot_r[1], LG_ANK], pole=(-0.2, -0.4, 1.0))
    p['footR'] = dir_to('footR', FOOT_STAND)
    if left[0] == 'ank':                 # gestreckt bis zum Sprunggelenk am Punkt left[1]
        H = joint(p, 'thighL')
        left = ('dir', [left[1][i] - H[i] for i in range(3)], left[2])
    if left[0] == 'dir':
        p['thighL'] = dir_to('thighL', left[1])
        p['shinL'] = dir_to('shinL', left[1])
        p['footL'] = dir_to('footL', left[2])
    else:
        H = joint(p, 'thighL')
        p['thighL'] = dir_to('thighL', [left[1][i] - H[i] for i in range(3)])
        p['shinL'] = dir_to('shinL', left[2])
        p['footL'] = dir_to('footL', left[3])
    return p


def tg_hand(p, hand=TG_HAND_L):
    """Linke Hand flach am Boden, Finger nach links hinten, Arm gestreckt (Ellbogen nach hinten)."""
    from ablauf_carry import _arm_len
    return hand_to(p, 'L', [hand[0], hand[1], 0.05], [0.3, 1.0, 0.0], hand=[0.6, 0.8, -0.02])


def _hand_gap(p, hand=TG_HAND_L):
    """Abstand Schultergelenk – Handgelenkziel minus Armlänge ohne Hand (gestreckter Arm: 0)."""
    from lib import _blen
    hd = [0.6, 0.8, -0.02]
    n = math.sqrt(sum(v * v for v in hd))
    lh = 0.45 * _blen('handL')
    W = [hand[0] - lh * hd[0] / n, hand[1] - lh * hd[1] / n, 0.05 - lh * hd[2] / n]
    return math.dist(joint(p, 'upperarmL'), W) - (_blen('upperarmL') + _blen('forearmL')) + 0.0005


TG_KB_COLOR = '#2F6FD0'          # 12 kg blau (Wettkampf)


def tg_kb(p):
    """Kettlebell auf der Außenseite des senkrechten rechten Unterarms (Pose-Punkt KBR), Henkel in der Faust."""
    w = joint(p, 'handR')
    return dict(p, KBRx=w[0] - 0.11, KBRy=w[1], KBRz=w[2] - 0.09)


def tg_pose(pelvis, lean, side, roll, left, arm, head=None):
    """Turkish-Get-up-Pose: Rumpf (tg_trunk), Beine (tg_legs), linker Arm ('hand' gestreckt zur Hand am Boden,
    ('elbow', hdir, fdir) Unterarm am Boden, ('dir', d) gestreckt in Richtung d, ('hang',) hängt), rechter Arm oben."""
    p = tg_trunk(pelvis, lean, side, roll, head)
    p = tg_legs(p, left)
    if arm[0] == 'hand':
        p = tg_hand(p)
    elif arm[0] == 'elbow':
        p = tg_elbow(p, arm[1], arm[2])
    elif arm[0] == 'dir':
        for b in ('upperarmL', 'forearmL', 'handL'):
            p[b] = dir_to(b, arm[1])
    else:
        for b in ('upperarmL', 'forearmL', 'handL'):
            p[b] = dir_to(b, [0.12, 0.0, -1.0])
    return tg_kb(tg_arm_up(p))


def _tg_side(pelvis, lean, roll):
    return _bisect(lambda a: _hand_gap(tg_trunk(pelvis, lean, side=a, roll=roll)), 0.0, 80.0)


TG_LEG_OUT = ('dir', [0.70, -0.71, -0.012], [0.25, -0.35, 1.0])     # linkes Bein gestreckt 45° zur Seite am Boden
TG_A_LEAN = _bisect(lambda a: _sh_mid(tg_trunk((0.0, 0.0, 0.10), a))[2] - 0.095, -110.0, -90.0)
TG_E_LEAN = _bisect(lambda a: _sh_mid(tg_trunk((0.0, 0.0, 0.10), a, roll=25.0))[2] - 0.35, -89.0, -40.0)
TG_H_SIDE = _tg_side((0.0, 0.0, 0.10), -20.0, 15.0)
TG_B_PELVIS = (0.0, -0.20, 0.40)
TG_B_SIDE = _tg_side(TG_B_PELVIS, -60.0, 30.0)
_TG_KZ = 0.06 + math.sqrt(LG_THIGH ** 2 - 0.05 ** 2)
TG_K_PELVIS = (-0.01, 0.0, _TG_KZ)
TG_K_SIDE = _tg_side(TG_K_PELVIS, 15.0, 0.0)
TG_KNEE = ('knee', [TG_KNEE_L[0], TG_KNEE_L[1], 0.06], [0.55, 0.83, 0.06], [0.5, 0.75, -0.42])
TG_KNEE_BACK = ('knee', [TG_KNEE_L[0], TG_KNEE_L[1], 0.06], [0.0, 0.985, 0.17], [0.0, 0.88, -0.47])


def tg_poses():
    A = tg_pose((0.0, 0.0, 0.10), TG_A_LEAN, 0.0, 0.0, TG_LEG_OUT, ('dir', [0.70, -0.70, -0.06]), head=TG_A_LEAN + 20)
    E = tg_pose((0.0, 0.0, 0.10), TG_E_LEAN, 0.0, 25.0, TG_LEG_OUT, ('elbow', [0.75, 0.0], [0.5, -0.86]),
                head=TG_E_LEAN + 30)
    H = tg_pose((0.0, 0.0, 0.10), -20.0, TG_H_SIDE, 15.0, TG_LEG_OUT, ('hand',), head=-30.0)
    B = tg_pose(TG_B_PELVIS, -60.0, TG_B_SIDE, 30.0, ('ank', [0.66, -0.80, LG_ANK], [0.25, -0.35, 1.0]), ('hand',),
                head=-60.0)
    V = tg_pose(TG_B_PELVIS, -60.0, TG_B_SIDE, 30.0, ('knee', [0.12, -0.05, 0.30], [0.3, 0.9, 0.2], [0.3, 0.6, -0.7]),
                ('hand',), head=-60.0)
    K = tg_pose(TG_K_PELVIS, 15.0, TG_K_SIDE, 0.0, TG_KNEE, ('hand',), head=-10.0)
    U = tg_pose(TG_K_PELVIS, 0.0, 0.0, 0.0, TG_KNEE_BACK, ('hang',), head=-15.0)
    S = tg_trunk((TG_FOOT_R[0] + 0.09, TG_FOOT_R[1], LG_STAND), 0.0, head=-10.0)
    for side, x in (('R', TG_FOOT_R[0]), ('L', TG_FOOT_R[0] + 0.18)):
        S = ankle_to(S, side, [x, TG_FOOT_R[1], LG_ANK], pole=(0.0, -1.0, 0.0))
        S['foot' + side] = dir_to('foot' + side, FOOT_STAND)
    for b in ('upperarmL', 'forearmL', 'handL'):
        S[b] = dir_to(b, [0.12, 0.0, -1.0])
    S = tg_kb(tg_arm_up(S))
    return {'A': A, 'E': E, 'H': H, 'B': B, 'V': V, 'K': K, 'U': U, 'S': S}


# ---------- #2072 Turkish Get-up (Ausfallschritt-Variante) ----------
# Die Beschreibung braucht 12 s; Clips dauern höchstens 6 s, der Clip läuft daher doppelt so schnell (Aufstehen 4 s,
# zurück 2 s). Die linke Hand stützt 42 cm links neben dem Becken, das Knie setzt 5 cm dahinter und 50 cm hinter dem
# rechten Sprunggelenk ab.
_TG = tg_poses()
mv('ex-kettlebell-turkish-get-up-lunge-style', _TG,
   ('Rückenlage (Hüftgelenke 10 cm, Schultern 9,5 cm); rechter Arm senkrecht gestreckt, Kettlebell 12 kg auf der '
    'Außenseite des Unterarms (Griff 70 cm über dem Boden); rechtes Knie aufgestellt, Fuß flach 45 cm fußwärts und 20 cm '
    'rechts; linkes Bein gestreckt 45° zur Seite; linker Arm 45° vom Körper am Boden.',
    {'E': 'Auf dem linken Unterarm: Rumpf 25° nach links gerollt, Schultern 35 cm hoch.',
     'H': 'Auf der linken Hand (42 cm links neben dem Becken), Arm gestreckt, Sitz; Griff 125 cm.',
     'B': 'Hohe Brücke: Hüftgelenke 40 cm (Becken 30 cm angehoben), Stütz auf linker Hand, rechtem Fuß und linker Ferse.',
     'V': 'Linkes Bein zieht gebeugt unter dem Körper nach hinten.',
     'K': 'Linkes Knie am Boden, 50 cm hinter dem rechten Sprunggelenk; linke Hand noch am Boden.',
     'U': 'Halbkniestand frontal: Rumpf aufrecht, linker Unterschenkel nach hinten, Zehen aufgestellt; Griff 162 cm.',
     'S': 'Stand, Füße 18 cm auseinander; Griff 205 cm.'},
    'Rechter Arm senkrecht gestreckt, Kettlebell über der rechten Schulter; Blick zur Kettlebell bis zum Knien.',
    'Rücken, Unterarm, Hand, Fuß und Knie liegen jeweils auf dem Boden auf.'),
   [['A', 'E', 18], ['E', 'H', 14], ['H', 'B', 14], ['B', 'K', 18, ['V']], ['K', 'U', 14], ['U', 'S', 17],
    ['S', 'U', 9], ['U', 'K', 8], ['K', 'B', 8, ['V']], ['B', 'H', 8], ['H', 'E', 8], ['E', 'A', 8]],
   {'cam': [-2.6, -2.4, 1.00], 'target': [0.0, -0.15, 0.60], 'lens': 40},
   props=kb_rack_props('R', TG_KB_COLOR),
   soll={'A': {'griffR': (None, None, 70), 'becken': (None, None, 10), 'ellbogenR': (0, 1)},
         'E': {'schulterL': (None, None, 29), 'schulterR': (None, None, 41), 'ellbogenR': (0, 1)},
         'H': {'griffR': (None, None, 125.6), 'ellbogenL': (5, 3), 'ellbogenR': (0, 1)},
         'B': {'becken': (None, 20, 40), 'knieL': (0, 1), 'knoechelL': (None, None, 10.5), 'ellbogenR': (0, 1)},
         'K': {'knieL': (91, 3), 'knieR': (85, 3), 'ellbogenR': (0, 1), 'becken': (None, 0, 50.6)},
         'U': {'rumpf': (0, 2), 'becken': (None, 0, 50.6), 'knieL': (93, 3), 'griffR': (None, None, 162.4)},
         'S': {'knieR': (2, 3), 'griffR': (None, None, 205)}})


# ---------- Seitlicher Ausfallschritt ----------
def chest_hands(p):
    """Hände vor der Brust gefaltet: Griffmitten 25 cm vor und 15 cm unter der Schultermitte (Rahmen des Rumpfs)."""
    from ablauf_lib import hand_body
    for side in 'LR':
        p = hand_body(p, side, (0.25, -0.15, -0.035), (0.0, -1.0, 1.0), hand=(0.4, 0.5, -0.7))
    return p


def lat_low(side='R', back=0.10, shin=15.0, lean=35.0, x=LG_X, knee=90.0):
    """Unten: Schrittbein side mit Knie 90°, Schienbein shin Grad vor, Oberschenkel waagerecht-seitlich so, dass das
    Becken back hinter den Sprunggelenken steht; das andere Bein gestreckt zu seinem Sprunggelenk (x neben der Mitte,
    bleibt am Startplatz). Gibt Pose und x des Schrittbein-Sprunggelenks zurück."""
    sf = -1 if side == 'R' else 1
    other = 'L' if side == 'R' else 'R'
    sn, cs = math.sin(math.radians(shin)), math.cos(math.radians(shin))
    ty = LG_SHIN * sn + back                         # Knie → Hüfte nach hinten
    tz = (ty * sn + LG_THIGH * math.cos(math.radians(knee))) / cs     # Kniewinkel knee zum Schienbein
    tx = math.sqrt(LG_THIGH ** 2 - ty * ty - tz * tz)
    hz = LG_ANK + LG_SHIN * cs + tz
    p = body((0.0, back, hz), lean, head=0.0)
    p['thigh' + side] = dir_to('thigh' + side, [sf * tx, -ty, -tz])
    p['shin' + side] = dir_to('shin' + side, [0.0, LG_SHIN * sn, -LG_SHIN * cs])
    p['foot' + side] = dir_to('foot' + side, FOOT_STAND)
    a = joint(p, 'foot' + side)
    p['dy'] -= a[1]
    p['dz'] += LG_ANK - a[2]
    H = joint(p, 'thigh' + other)
    lx = math.sqrt(0.849 ** 2 - (H[2] - LG_ANK) ** 2 - H[1] ** 2)
    p['dx'] += (-sf * x + sf * lx) - H[0]
    H = joint(p, 'thigh' + other)
    d = [-sf * x - H[0], -H[1], LG_ANK - H[2]]
    p['thigh' + other] = dir_to('thigh' + other, d)
    p['shin' + other] = dir_to('shin' + other, d)
    p['foot' + other] = dir_to('foot' + other, FOOT_STAND)
    return chest_hands(p), joint(p, 'foot' + side)[0]


def lat_pose(pelvis, lean, feet):
    """Becken (x, y vorn, z), Rumpf lean vor; feet = {Seite: ((x, y vorn, z) Sprunggelenk, Fußrichtung, Knie-Pol)}."""
    p = body((pelvis[0], -pelvis[1], pelvis[2]), lean, head=0.0)
    for side, (ank, fd, pole) in feet.items():
        p = ankle_to(p, side, [ank[0], -ank[1], ank[2]], pole=pole)
        p['foot' + side] = dir_to('foot' + side, fd)
    return chest_hands(p)


def lat_poses(side='R', back=0.08, shin=30.0):
    """Stand, Fuß in der Luft, aufgesetzt, unten; side = Schrittbein."""
    sf = -1 if side == 'R' else 1
    other = 'L' if side == 'R' else 'R'
    B, ax = lat_low(side, back, shin)
    flat = FOOT_STAND
    stand_f = ((-sf * LG_X, 0.0, LG_ANK), flat, (0.0, -1.0, 0.0))
    A = lat_pose((0.0, 0.0, LG_STAND), 0.0, {other: stand_f, side: ((sf * LG_X, 0.0, LG_ANK), flat, (0.0, -1.0, 0.0))})
    span = abs(ax + sf * LG_X)
    tz = LG_ANK + math.sqrt(0.849 ** 2 - ((span - 2 * LG_X) / 2) ** 2) - 0.003
    T = lat_pose((sf * (span / 2 - LG_X), 0.0, tz), 10.0,
                 {other: stand_f, side: ((ax, 0.0, LG_ANK), flat, (sf * 0.6, -1.0, 0.0))})
    V = lat_pose((sf * 0.05, 0.0, LG_STAND - 0.03), 5.0,
                 {other: stand_f, side: ((sf * (LG_X + 0.45), 0.0, LG_ANK + 0.07), flat, (sf * 0.5, -1.0, 0.0))})
    return A, V, T, B


# ---------- #2073 Seitlicher Ausfallschritt ----------
# Knie 90°, Rumpf 35° vor und gestrecktes linkes Bein mit flachem Fuß: Schienbein 30° vor (Knie 20 cm vor dem
# Sprunggelenk, über den Zehen), Becken 8 cm hinter den Sprunggelenken auf 60 cm; daraus folgen Hüfte 94°, Schritt
# 95 cm (Sprunggelenke 113 cm auseinander) und Becken 66 cm rechts der Mitte.
_LR = lat_poses('R')
_LL = lat_poses('L')
mv('ex-lateral-lunge', {'A': _LR[0], 'VR': _LR[1], 'TR': _LR[2], 'BR': _LR[3], 'VL': _LL[1], 'TL': _LL[2], 'BL': _LL[3]},
   ('Stand hüftbreit (Sprunggelenke 18 cm auseinander), Hände vor der Brust gefaltet, Rumpf aufrecht.',
    {'VR': 'Rechter Fuß 7 cm über dem Boden auf dem Weg zur Seite.',
     'TR': 'Rechter Fuß 95 cm rechts vom Startplatz aufgesetzt (Sprunggelenke 113 cm auseinander), Fuß zeigt nach vorn.',
     'BR': 'Unten: rechtes Knie 90°, Schienbein 30° vor (Knie über den Zehen), Hüfte 94°; Becken 60 cm hoch, 66 cm '
           'rechts, 8 cm hinter den Sprunggelenken; linkes Bein gestreckt, Fuß flach; Rumpf 35° vor.',
     'BL': 'Gespiegelt nach links.'},
    'Linker Fuß flach, linkes Knie gestreckt, Rücken gerade, Füße zeigen nach vorn.',
    'Beide Füße flach am Boden.'),
   [['A', 'VR', s(0.25)], ['VR', 'TR', s(0.25)], ['TR', 'BR', s(1.0)], ['BR', 'TR', s(0.6)], ['TR', 'A', s(0.4)],
    ['A', 'VL', s(0.25)], ['VL', 'TL', s(0.25)], ['TL', 'BL', s(1.0)], ['BL', 'TL', s(0.6)], ['TL', 'A', s(0.4)]],
   {'cam': [-0.3, -4.6, 0.90], 'target': [0.0, 0.0, 0.70], 'lens': 40},
   soll={'BR': {'knieR': (90, 1), 'knieL': (0, 1), 'huefteR': (94, 2), 'rumpf': (35, 1), 'becken': (-66, -8, 60),
                'fussabstand': (113, 2)},
         'BL': {'knieL': (90, 1), 'knieR': (0, 1), 'huefteL': (94, 2), 'rumpf': (35, 1), 'becken': (66, -8, 60)},
         'A': {'knieR': (2, 2), 'rumpf': (0, 2), 'becken': (None, None, 94)}})


# ---------- Kettlebell frei am Pose-Punkt (Übergabe zwischen den Händen) ----------
KB_DROP = 0.21       # Kugelmitte unter der Griffmitte (Fenster 9 cm, Kugel Ø 21 cm, halber Henkel)
KB_HALF = 0.095      # halbe Henkelbreite


def kb_at(p, g, axis):
    """Kettlebell mit Griffmitte g, Henkel in Richtung axis (waagerecht); Pose-Punkte KG1/KG2 (Henkelenden), KB."""
    n = math.sqrt(sum(v * v for v in axis))
    a = [v / n * KB_HALF for v in axis]
    q = dict(p, KBx=g[0], KBy=g[1], KBz=g[2] - KB_DROP)
    for k, sg in (('KG1', 1), ('KG2', -1)):
        q.update({k + 'x': g[0] + sg * a[0], k + 'y': g[1] + sg * a[1], k + 'z': g[2] + sg * a[2]})
    return q


def kb_props(color=TG_KB_COLOR):
    c = '#2A2E37'
    return [{'t': 'ball', 'r': 0.105, 'pt': 'KB', 'color': color},
            G.rohr('p:KG1', 'p:KG2', 0.0165, c), G.rohr('p:KG1', 'p:KB', 0.0165, c), G.rohr('p:KG2', 'p:KB', 0.0165, c)]


def kb_hanging(p, side):
    """Arme hängen gestreckt; die Kettlebell hängt in der Hand side (Neutralgriff, Henkel von vorn nach hinten)."""
    from ablauf_carry import _grip
    p = hanging_dumbbells(p)
    return kb_at(p, _grip(p, side), [0.0, 1.0, 0.0])


def kb_under_thigh(p, front, inward=0.07, z=0.43):
    """Beide Hände am Henkel unter dem vorderen Oberschenkel (Mitte, inward nach innen, Griffmitte z hoch), Henkel quer:
    die Hand der anderen Seite innen, die der vorderen Seite außen."""
    sf = 1 if front == 'L' else -1
    m = [(joint(p, 'thigh' + front)[i] + joint(p, 'shin' + front)[i]) / 2 for i in range(3)]
    g = [m[0] - sf * inward, m[1], z]
    for side, sx in (('L', 1), ('R', -1)):
        t = [g[0] + sx * 0.045, g[1], g[2]]
        p = hand_to(p, side, t, (sx * 1.0, 0.4, 0.3), hand=(0.0, 0.0, -1.0))
    return kb_at(p, g, [1.0, 0.0, 0.0])


# ---------- #2074 Ausfallschritt mit Durchreichen ----------
# Linker Fuß 90 cm vor (hinterer Ballen 90 cm hinter dem vorderen Sprunggelenk), Schienbein 5° vor, Knie 90°, Rumpf
# 15° vor: Becken 52 cm. Übergabe mit Griffmitte 43 cm hoch dicht unter dem Oberschenkel, 7 cm innen (weiter
# reichen die Arme bei 15° Rumpfneigung nicht), Kugelmitte 22 cm.
_PT = {}
for _f in 'LR':
    (_st, _air, _step, _low), _ = fw_lunge(_f, hands=False, shin=5.0, knee=90.0, lean=15.0, gap=0.04, ball=0.90)
    _from, _to = ('R', 'L') if _f == 'L' else ('L', 'R')
    _PT.update({'V' + _f: kb_hanging(_air, _from), 'T' + _f: kb_hanging(_step, _from),
                'B' + _f: kb_under_thigh(_low, _f), 'Z' + _f: kb_hanging(_step, _to)})
    _PT['A' + _from] = kb_hanging(_st, _from)
mv('ex-lunge-pass-through', _PT,
   ('Stand hüftbreit, Kettlebell 12 kg hängt in der rechten Hand neben dem Bein (Kugelmitte 63 cm), Rumpf aufrecht.',
    {'VL': 'Linker Fuß in der Luft auf dem Weg nach vorn.',
     'TL': 'Linker Fuß 90 cm vor dem rechten Ballen aufgesetzt.',
     'BL': 'Unten: Becken 52 cm, linkes Knie 90°, Rumpf 15° vor; beide Hände am Henkel dicht unter der Mitte des linken '
           'Oberschenkels (Griffmitte 43 cm, Kugelmitte 22 cm), rechte innen, linke außen.',
     'ZL': 'Zurück: Kettlebell hängt in der linken Hand.',
     'AL': 'Stand, Kettlebell links.',
     'BR': 'Gespiegelt: rechter Fuß vorn, Übergabe zurück in die rechte Hand.'},
    'Vorderer Fuß, Becken ohne Drehung.',
    'Vorderer Fuß flach, hinterer auf dem Ballen.'),
   [['AR', 'VL', 7], ['VL', 'TL', 7], ['TL', 'BL', 29], ['BL', 'ZL', 14], ['ZL', 'AL', 15],
    ['AL', 'VR', 7], ['VR', 'TR', 7], ['TR', 'BR', 29], ['BR', 'ZR', 14], ['ZR', 'AR', 15]],
   {'cam': [-3.0, -3.2, 0.80], 'target': [0.0, -0.40, 0.55], 'lens': 42},
   props=kb_props(),
   soll={'AR': {'knieR': (2, 2), 'rumpf': (0, 2)},
         'BL': {'knieL': (90, 1), 'rumpf': (15, 1), 'becken': (None, None, 52), 'ellbogenR': (20, 3)},
         'BR': {'knieR': (90, 1), 'rumpf': (15, 1), 'becken': (None, None, 52), 'ellbogenL': (20, 3)}})


# ---------- #2075 Ausfallschritt mit Langhantel ----------
# Vorderes Schienbein senkrecht, Knie 90° und hinteres Knie 5 cm über dem Boden verlangen einen Schritt von 108 cm
# (hinterer Ballen 100 cm hinter dem vorderen Sprunggelenk, Fuß 64° steil); mit 90 cm erreicht das hintere Schienbein
# den Ballen nicht. Vorderes Knie 90°, Rumpf 5° vor, hinteres Knie 5 cm über dem Boden; Stange auf dem oberen Trapez
# (149 cm), Obergriff je 8 cm außerhalb der Schultern. Das Rack steht mit den J-Haken (137 cm) 1,5 m hinter der Figur.
_LU = [with_back_bar(p, hx=0.245) for p in fw_lunge('R', hands=False, shin=0.0, knee=90.0, lean=5.0, gap=0.05,
                                                   ball=1.0)[0]]
_LU_ANK = fw_lunge('R', hands=False, shin=0.0, knee=90.0, lean=5.0, gap=0.05, ball=1.0)[1]
mv('ex-lunge', {'A': _LU[0], 'V': _LU[1], 'T': _LU[2], 'B': _LU[3]},
   ('Langhantel 40 kg auf dem oberen Trapez (149 cm), Obergriff je 8 cm außerhalb der Schultern; Stand hüftbreit, '
    'Hüftgelenke 94 cm; Rack mit den J-Haken 1,5 m hinter der Figur.',
    {'V': 'Rechter Fuß in der Luft auf dem Weg nach vorn.',
     'T': 'Rechter Fuß 108 cm vor dem linken aufgesetzt, Spur 18 cm.',
     'B': 'Unten: rechtes Knie 90° senkrecht über dem Sprunggelenk, Becken 49 cm, Rumpf 5° vor, linkes Knie 5 cm über '
          'dem Boden; Stange 103 cm, 9 cm vor der Mitte zwischen den Füßen.'},
    'Stange waagerecht auf dem Rücken, Hände, Rumpf.',
    'Vorderer Fuß flach, hinterer auf dem Ballen.'),
   fw_seq(('A', 'V', 'T', 'B'), 0.6, 1.0, 1.4) * 2,
   {'cam': [-4.6, -2.6, 1.15], 'target': [0.0, 0.95, 0.90], 'lens': 34},
   props=G.langhantel('BB', scheibe=SCHEIBE_10) + G.rack(0.0, _LU_ANK[0] + 1.5),
   soll={'B': {'knieR': (90, 1), 'rumpf': (5, 1), 'becken': (None, None, 49), 'griffR': (None, None, 105)},
         'A': {'knieL': (2, 2), 'knieR': (2, 2), 'griffR': (None, None, 149)}})


# ---------- #2076 Ausfallschritte (Körpergewicht, Hände an den Hüften) ----------
# Vorderes Knie 90° (Schienbein 9° vor), hinteres Knie 95° und 5 cm über dem Boden: der hintere Oberschenkel steht
# fast senkrecht, Becken 55,5 cm, 38 cm hinter dem vorderen Sprunggelenk; Schritt 82 cm (Sprunggelenk zu
# Sprunggelenk), hinterer Ballen 72 cm hinter dem vorderen Sprunggelenk, hinteres Sprunggelenk 19 cm hoch.
_LS_R, _ = fw_lunge('R', shin=9.0, knee=90.0, lean=0.0, gap=0.05, ball=0.72)
_LS_L, _ = fw_lunge('L', shin=9.0, knee=90.0, lean=0.0, gap=0.05, ball=0.78)   # Modell links etwas anders
mv('ex-lunges', {'A': _LS_R[0], 'VR': _LS_R[1], 'TR': _LS_R[2], 'BR': _LS_R[3], 'VL': _LS_L[1], 'TL': _LS_L[2],
                 'BL': _LS_L[3]},
   ('Stand hüftbreit, Hände an den Hüften, Rumpf senkrecht, Hüftgelenke 94 cm.',
    {'TR': 'Rechter Fuß 82 cm vor dem linken aufgesetzt (Ferse zuerst), Spur hüftbreit.',
     'BR': 'Unten: Becken 55,5 cm, 38 cm hinter dem rechten Sprunggelenk; rechtes Knie 90° (Schienbein 9° vor), '
           'linkes Knie 95°, 5 cm über dem Boden, linkes Sprunggelenk 19 cm hoch.',
     'BL': 'Gespiegelt: links vorn.'},
    'Rumpf, Hände an den Hüften, Knie in Fußlinie.',
    'Vorderer Fuß flach, hinterer auf dem Ballen.'),
   fw_seq(('A', 'VR', 'TR', 'BR'), 0.6, 1.0, 0.9) + fw_seq(('A', 'VL', 'TL', 'BL'), 0.6, 1.0, 0.9),
   {'cam': [-4.4, 0.40, 0.90], 'target': [0.0, 0.40, 0.75], 'lens': 46},
   soll={'BR': {'knieR': (90, 1), 'knieL': (95, 1.5), 'rumpf': (0, 2), 'becken': (None, -38, 55.5)},
         'BL': {'knieL': (90, 1), 'knieR': (95, 1.5), 'rumpf': (0, 2), 'becken': (None, -38, 55.5)},
         'A': {'knieL': (2, 2), 'knieR': (2, 2), 'rumpf': (0, 2), 'becken': (None, None, 94)}})


def arms_forward(p):
    """Beide Arme gestreckt waagerecht nach vorn auf Schulterhöhe."""
    for side in 'LR':
        for b in ('upperarm', 'forearm', 'hand'):
            p[b + side] = dir_to(b + side, [0.0, -1.0, 0.0])
    return p


# ---------- #2077 Pistol Squat ----------
# Knie 150°, Sprunggelenk 35° (Schienbein 35° vor) und Rumpf 40° vor: Hüftgelenke 23 cm, 18 cm hinter dem
# Sprunggelenk, rechtes Knie 23 cm vor dem Sprunggelenk; Hüftbeugung gegen die Rumpflinie 155°.
_PS_A = arms_forward(pistol(2.0, 1.0, 0.0, 30.0))
_PS_B = arms_forward(pistol(150.0, 35.0, 40.0, 90.0))
mv('ex-pistolsq', {'A': _PS_A, 'B': _PS_B},
   ('Stand auf dem rechten Bein (Fuß flach, Hüftgelenke 94 cm), linkes Bein gestreckt 30° vor (Sprunggelenk 20 cm über '
    'dem Boden), Arme gestreckt waagerecht nach vorn auf Schulterhöhe.',
    {'B': 'Unten: rechtes Knie 150°, Schienbein 35° vor (Knie 23 cm vor dem Sprunggelenk), Hüftgelenke 23 cm, 18 cm '
          'hinter dem Sprunggelenk; Rumpf 40° vor; linkes Bein waagerecht (Sprunggelenk 23 cm); Arme waagerecht vor.'},
    'Rechte Ferse am Boden, linkes Bein gestreckt, Arme waagerecht.',
    'Rechter Fuß flach am Boden, linker Fuß in der Luft.'),
   [['A', 'B', s(2.0)], ['B', 'B', s(0.3)], ['B', 'A', s(1.7)], ['A', 'A', s(0.5)]],
   {'cam': [-3.6, 0.25, 0.70], 'target': [0.0, 0.20, 0.70], 'lens': 46},
   soll={'A': {'knieR': (3, 2), 'rumpf': (0, 2), 'becken': (None, None, 94), 'ellbogenR': (0, 1)},
         'B': {'knieR': (150, 1), 'huefteR': (155, 2), 'rumpf': (40, 1), 'becken': (None, -17.5, 23),
               'knoechelL': (None, None, 23)}})


# ---------- #2078 Rückwärts-Ausfallschritt ----------
# Vorderes Schienbein senkrecht, Knie 90°, Rumpf 7,5° vor, hinteres Knie 5 cm über dem Boden: der Rückschritt beträgt
# 108 cm (hinterer Ballen 100 cm hinter dem vorderen Sprunggelenk), das hintere Knie ist 70° gebeugt.
_RL_R = [hands_on_hips(p) for p in lunge_back('L', lean=7.5, x=LG_X, shin=0.0, knee=90.0, gap=0.05, ball=1.0)]
_RL_L = [hands_on_hips(p) for p in lunge_back('R', lean=7.5, x=LG_X, shin=0.0, knee=90.0, gap=0.05, ball=1.0)]
mv('ex-reverse-lunge', {'A': _RL_R[0], 'VR': _RL_R[1], 'TR': _RL_R[2], 'BR': _RL_R[3], 'VL': _RL_L[1], 'TL': _RL_L[2],
                        'BL': _RL_L[3]},
   ('Stand hüftbreit, Hände an den Hüften, Rumpf senkrecht, Hüftgelenke 94 cm.',
    {'VR': 'Gewicht ganz auf links, rechter Fuß 3 cm über dem Boden auf dem Weg nach hinten.',
     'TR': 'Rechter Ballen 100 cm hinter dem linken Sprunggelenk aufgesetzt, Ferse hoch.',
     'BR': 'Unten: linkes Schienbein senkrecht, Knie 90°; Becken 49 cm, 45 cm hinter dem linken Sprunggelenk; rechtes '
           'Knie 70°, 5 cm über dem Boden; Rumpf 7,5° vor.',
     'BL': 'Gespiegelt: linker Fuß hinten.'},
    'Vorderer Fuß ganz am Boden, Rumpf.',
    'Vorderer Fuß flach, hinterer auf dem Ballen.'),
   fw_seq(('A', 'VR', 'TR', 'BR'), 0.6, 0.9, 1.0) + fw_seq(('A', 'VL', 'TL', 'BL'), 0.6, 0.9, 1.0),
   {'cam': [-4.4, -0.40, 0.90], 'target': [0.0, -0.40, 0.75], 'lens': 46},
   soll={'BR': {'knieL': (90, 1), 'knieR': (70, 2.5), 'rumpf': (7.5, 1), 'becken': (None, -45, 49)},
         'BL': {'knieR': (90, 1), 'knieL': (70, 2.5), 'rumpf': (7.5, 1), 'becken': (None, -45, 49)},
         'A': {'knieL': (2, 2), 'knieR': (2, 2), 'rumpf': (0, 2), 'becken': (None, None, 94)}})


# ---------- #2079 Seitliche Kniebeugen (Seitwechsel) ----------
# Sprunggelenke 110 cm auseinander, Füße 10° auswärts. Mit Knie 95°, Rumpf 30° vor und gestrecktem anderem Bein steht
# das Becken unten 21 cm seitlich, 11 cm hinter den Sprunggelenken, 57 cm hoch (Schienbein 30° vor); Hüfte 95°.
SSQ_X = 0.55


def _out_foot(side, deg=10.0):
    a = math.radians(deg)
    sx = 1 if side == 'L' else -1
    return [sx * math.sin(a) * math.cos(math.radians(8.5)), -math.cos(a) * math.cos(math.radians(8.5)),
            -math.sin(math.radians(8.5))]


def side_squat(side):
    b = _bisect(lambda y: abs(lat_low(side, y, 30.0, 30.0, SSQ_X, 95.0)[1]) - SSQ_X, 0.0, 0.2)
    p, _ = lat_low(side, b, 30.0, 30.0, SSQ_X, 95.0)
    for sd in 'LR':
        p['foot' + sd] = dir_to('foot' + sd, _out_foot(sd))
    return p


_SSQ_Z = LG_ANK + math.sqrt(0.849 ** 2 - (SSQ_X - LG_X) ** 2) - 0.002
_SSQ_A = lat_pose((0.0, 0.0, _SSQ_Z), 0.0, {sd: ((sx * SSQ_X, 0.0, LG_ANK), _out_foot(sd), (sx * 0.5, -1.0, 0.0))
                                            for sd, sx in (('L', 1), ('R', -1))})
mv('ex-side-split-squats', {'A': _SSQ_A, 'BR': side_squat('R'), 'BL': side_squat('L')},
   ('Breiter Stand: Sprunggelenke 110 cm auseinander, Füße 10° auswärts, Knie gestreckt (Hüftgelenke 80 cm), Hände vor '
    'der Brust gefaltet.',
    {'BR': 'Rechts: rechtes Knie 95° (Schienbein 30° vor), Hüfte 95°; Becken 57 cm, 21 cm rechts, 11 cm zurück; linkes '
           'Bein gestreckt; Rumpf 30° vor.',
     'BL': 'Gespiegelt nach links.'},
    'Füße am Platz, Rücken gerade.',
    'Beide Füße flach am Boden.'),
   [['A', 'BR', s(1.0)], ['BR', 'A', s(1.0)], ['A', 'BL', s(1.0)], ['BL', 'A', s(1.0)]],
   {'cam': [-0.3, -4.6, 0.90], 'target': [0.0, 0.0, 0.65], 'lens': 40},
   soll={'BR': {'knieR': (95, 1), 'knieL': (0, 1), 'rumpf': (30, 1), 'becken': (-21, -11, 57), 'fussabstand': (110, 1)},
         'BL': {'knieL': (95, 1), 'knieR': (0, 1), 'rumpf': (30, 1), 'becken': (21, -11, 57), 'fussabstand': (110, 1)},
         'A': {'knieL': (0, 2), 'knieR': (0, 2), 'becken': (None, None, 80), 'fussabstand': (110, 1)}})


# ---------- #2080 Einbeiniger Ausfallschritt mit Kettlebell (Goblet) ----------
# Beide Knie 90° bei aufrechtem Rumpf: vorderes Schienbein 9° vor, hinteres Knie 5 cm über dem Boden, Schritt 83 cm,
# Becken 55,5 cm (tiefer geht es mit zwei 90°-Knien nicht). Kettlebell 12 kg an den Hörnern, Kugelmitte 22 cm vor den
# Schultergelenken (an der Brust) auf 125 cm, Hände 12,5 cm darüber.
GB_FWD, GB_Z = 0.22, 1.25


def goblet(p):
    """Kettlebell im Goblet-Griff an der Brust, folgt dem Rumpf (Höhe relativ zu den Schultern im Stand, 145 cm)."""
    sz = _sh_mid(p)[2]
    return horns(p, GB_FWD, GB_Z + 0.125 + (sz - 1.447), half=0.075, pole=(0.3, 0.0, -1.0), r=0.105)


_GL, _GL_ANK = fw_lunge('R', x=0.075, hands=False, shin=9.0, knee=90.0, lean=0.0, gap=0.05, ball=0.69)
_GL = [goblet(q) for q in [lg_pose((_GL_ANK[0], LG_STAND), 'R', hands=False, x=0.025, fy=_GL_ANK[0])] + _GL[1:]]
mv('ex-single-leg-lunge-with-kettlebell', {'A': _GL[0], 'V': _GL[1], 'T': _GL[2], 'B': _GL[3]},
   ('Füße geschlossen (Sprunggelenke 5 cm auseinander), Kettlebell 12 kg im Goblet-Griff vor dem Brustbein (Kugelmitte '
    '125 cm, an der Brust), Ellbogen unten; Hüftgelenke 94 cm.',
    {'V': 'Rechter Fuß in der Luft auf dem Weg nach vorn.',
     'T': 'Rechter Fuß 83 cm vor dem linken aufgesetzt, Spur 15 cm.',
     'B': 'Unten: beide Knie 90° (rechtes Schienbein 9° vor, linkes Knie 5 cm über dem Boden), Becken 55,5 cm, Rumpf '
          'aufrecht; Kugelmitte 87 cm.'},
    'Kettlebell am Körper, Rumpf.',
    'Vorderer Fuß flach, hinterer auf dem Ballen.'),
   fw_seq(('A', 'V', 'T', 'B'), 0.6, 1.0, 1.4) * 2,
   {'cam': [-4.4, 0.40, 0.90], 'target': [0.0, 0.40, 0.80], 'lens': 46},
   props=horns_props(0.105, TG_KB_COLOR),
   soll={'B': {'knieR': (90, 1), 'knieL': (90, 1.5), 'rumpf': (0, 2), 'becken': (None, None, 55.5)},
         'A': {'knieL': (2, 2), 'knieR': (2, 2), 'rumpf': (0, 2)}})


# ---------- #2081 Seitlicher Ausfallschritt mit Gleiten ----------
# Linkes Knie 95°, Rumpf 30° vor, Becken 15 cm zurück, rechter Fuß 70 cm gleitend: das linke Schienbein steht 35° vor
# (Knie über den Zehen), das Becken bleibt auf 64 cm, Hüfte 90°. Gleitscheibe Ø 18 cm, 1 cm hoch; im Stand gleicht das
# rechte Knie die Scheibe mit 9° Beugung aus.
SL_DISC = 0.01


def _straight_to_z(p, side, z):
    """Bein gestreckt in derselben Richtung um die Hochachse, bis das Sprunggelenk auf Höhe z liegt."""
    H = joint(p, 'thigh' + side)
    A = joint(p, 'foot' + side)
    h = math.hypot(A[0] - H[0], A[1] - H[1])
    L_ = math.dist(H, A)
    hn = math.sqrt(L_ * L_ - (H[2] - z) ** 2)
    d = [(A[0] - H[0]) * hn / h, (A[1] - H[1]) * hn / h, z - H[2]]
    fd = p['foot' + side]
    p['thigh' + side] = dir_to('thigh' + side, d)
    p['shin' + side] = dir_to('shin' + side, d)
    p['foot' + side] = fd
    return p


def with_disc(p, side='R'):
    """Pose-Punkt DISC: Mitte der Gleitscheibe unter dem Fuß (zwischen Sprunggelenk und Zehen) am Boden."""
    a, t = joint(p, 'foot' + side), fk_end(p, 'foot' + side)
    return dict(p, DISCx=(a[0] + t[0]) / 2, DISCy=(a[1] + t[1]) / 2 + 0.02, DISCz=0.0)


def fk_end(p, bone):
    from lib import fk
    return fk(p, ROOT0)[bone][1]


def sliding_low():
    sh = _bisect(lambda a: math.dist(joint(lat_low('L', 0.15, a, 30.0, LG_X, 95.0)[0], 'footL'),
                                     joint(lat_low('L', 0.15, a, 30.0, LG_X, 95.0)[0], 'footR')) - 0.88, 30.0, 37.0)
    p, _ = lat_low('L', 0.15, sh, 30.0, LG_X, 95.0)
    a = joint(p, 'footL')
    p['dx'] += LG_X - a[0]
    p = _straight_to_z(p, 'R', LG_ANK + SL_DISC)
    return with_disc(goblet(p))


_SLD_A = with_disc(goblet(lat_pose((0.0, 0.0, LG_STAND + 0.0065), 0.0,
                                   {'L': ((LG_X, 0.0, LG_ANK), FOOT_STAND, (0.0, -1.0, 0.0)),
                                    'R': ((-LG_X, 0.0, LG_ANK + SL_DISC), FOOT_STAND, (0.0, -1.0, 0.0))})))
_SLD_B = sliding_low()
mv('ex-sliding-lateral-lunge', {'A': _SLD_A, 'B': _SLD_B},
   ('Stand hüftbreit (Hüftgelenke 94 cm), Kettlebell 12 kg im Goblet-Griff vor dem Brustbein (Kugelmitte 125 cm), '
    'rechter Fuß auf der Gleitscheibe (Ø 18 cm, 1 cm).',
    {'B': 'Rechter Fuß 70 cm nach rechts geglitten, Bein gestreckt; linkes Knie 95° (Schienbein 35° vor, Knie über den '
          'Zehen), Hüfte 90°; Becken 64 cm, 15 cm zurück; Rumpf 30° vor.'},
    'Linker Fuß, Kettlebell am Körper.',
    'Linker Fuß flach, rechter Fuß flach auf der Scheibe.'),
   [['A', 'B', s(1.6)], ['B', 'A', s(1.9)], ['A', 'A', s(0.4)]],
   {'cam': [0.3, -4.6, 0.90], 'target': [-0.25, 0.0, 0.70], 'lens': 42},
   props=horns_props(0.105, TG_KB_COLOR) + [G.rohr({'at': 'p:DISC', 'off': [0.0, 0.0, 0.0]},
                                                   {'at': 'p:DISC', 'off': [0.0, 0.0, SL_DISC]}, 0.09, G.NEUTRAL)],
   soll={'B': {'knieL': (95, 1), 'knieR': (0, 1), 'rumpf': (30, 1), 'becken': (None, -15, 63.6), 'huefteL': (90, 2),
               'fussabstand': (88, 1.5)},
         'A': {'knieL': (2, 2), 'knieR': (9, 3), 'rumpf': (0, 2)}})


# ---------- #2082 Pistol Squat an der Multipresse ----------
# Rechtes Sprunggelenk 30 cm vor dem Stangenlot; die Neigung des Schienbeins ist so gelöst, dass die Stange (oberes
# Trapez, Pose-Punkt BAR) senkrecht über demselben Lot bleibt: oben lehnt der Körper als Linie 10° zurück, unten
# Knie 120°, Rumpf 15° vor, Schienbein 3° vor; Hüfte damit 132°, Becken 28,5 cm, Stange 147 → 80,5 cm.
SM_BAR = 0.30


def smith_pistol(knee, lean, free, hx=0.275, straight=False):
    """straight: Körper als gerade Linie (Rumpf so geneigt wie das Schienbein)."""
    def pose(sh):
        return with_back_bar(pistol(knee, sh, sh if straight else lean, free), 'BAR', hx)
    sh = _bisect(lambda a: pose(a)['BARy'] - SM_BAR, -30.0, 60.0)
    return pose(sh), sh


_SM_A, _SM_SA = smith_pistol(2.0, 0.0, 25.0, straight=True)
_SM_B, _SM_SB = smith_pistol(120.0, 15.0, 90.0)
mv('ex-smith-machine-pistol-squat', {'A': _SM_A, 'B': _SM_B},
   ('Stange der Multipresse (ohne Zusatzlast) auf dem oberen Trapez (147 cm), Obergriff 55 cm breit; rechtes '
    'Sprunggelenk 30 cm vor dem Stangenlot, Körper als Linie 10° zurückgelehnt; linkes Bein gestreckt 25° vor '
    '(Sprunggelenk 15 cm).',
    {'B': 'Unten: Stange senkrecht auf 80,5 cm; rechtes Knie 120°, Schienbein 3° vor, Hüfte 132°, Rumpf 15° vor; '
          'Becken 28,5 cm; linkes Bein waagerecht (Sprunggelenk 29 cm).'},
    'Rechter Fuß, Rücken neutral, Stange senkrecht über demselben Lot.',
    'Rechter Fuß flach am Boden, linker Fuß in der Luft.'),
   [['A', 'B', s(2.0)], ['B', 'A', s(2.0)], ['A', 'A', s(0.5)]],
   {'cam': [-4.4, -0.60, 0.90], 'target': [0.0, 0.15, 0.95], 'lens': 40},
   props=G.multipresse(SM_BAR, 'BAR', scheiben=0),
   soll={'A': {'knieR': (3, 2), 'griffR': (None, None, 147.4), 'becken': (None, None, 92.3)},
         'B': {'knieR': (120, 1), 'rumpf': (15, 1), 'huefteR': (132, 2), 'becken': (None, None, 28.5),
               'griffR': (None, None, 80.5)}})


# ---------- #2083 Split Squat an der Multipresse ----------
# Unten vorderes Knie 90°, Oberschenkel waagerecht (Schienbein senkrecht), Rumpf senkrecht: die Hüftgelenke stehen 45 cm
# hinter dem vorderen Sprunggelenk, die Stange (oberes Trapez) 50 cm dahinter. Hinteres Knie 6 cm über dem Boden,
# hinterer Ballen 50 cm hinter dem Stangenlot. Oben dieselben Füße, Becken senkrecht darüber, so hoch, dass das hintere
# Knie 5° gebeugt bleibt (vorderes Knie dann 43°: beide Beine strecken lässt die Schrittweite nicht zu).
def smith_split(front='R', rear_knee=5.0):
    """Unten und oben; oben steht das Becken senkrecht über der unteren Lage (Stange in derselben Führung) so hoch, dass
    das hintere Knie rear_knee gebeugt ist (die weite Schrittstellung lässt beide Beine nicht gestreckt zu)."""
    import messung
    rear = 'R' if front == 'L' else 'L'
    low, _ = lunge_low(front, shin=0.0, knee=90.0, lean=0.0, gap=0.06, ball=1.0, x=LG_X)
    lb = with_back_bar(low, 'BAR', 0.25)
    ank_f, ank_r = joint(low, 'foot' + front), joint(low, 'foot' + rear)
    c = _hip_mid(low)

    def top(z, dy=0.0):
        p = body((0.0, c[1] + dy, z), 0.0, head=0.0)
        p = ankle_to(p, front, ank_f, pole=(0.0, -1.0, 0.0))
        p['foot' + front] = low['foot' + front]
        p = ankle_to(p, rear, ank_r, pole=(0.0, -1.0, -0.3))
        p['foot' + rear] = low['foot' + rear]
        return p
    dy = lb['BARy'] - with_back_bar(top(c[2] + 0.25), 'BAR', 0.25)['BARy']     # Stange senkrecht über der unteren Lage
    z = _bisect(lambda m: messung.winkel(top(m, dy), ROOT0)[0]['knie' + rear] - rear_knee, c[2] + 0.05, c[2] + 0.40)
    return with_back_bar(top(z, dy), 'BAR', 0.25), lb


_SS_TOP, _SS_LOW = smith_split('R')
mv('ex-smith-machine-split-squat', {'A': _SS_TOP, 'B': _SS_LOW},
   ('Stange der Multipresse ausgehakt auf dem oberen Trapez (129 cm), Hände je 8 cm außerhalb der Schultern; rechtes '
    'Sprunggelenk 50 cm vor dem Stangenlot, linker Ballen 50 cm dahinter (Sprunggelenke 109 cm auseinander); hinteres '
    'Knie 5°, vorderes 43°; Rumpf senkrecht.',
    {'B': 'Unten: Stange senkrecht auf 104 cm; rechtes Knie 90°, Oberschenkel waagerecht, Schienbein senkrecht; Becken '
          '49 cm; linkes Knie 6 cm über dem Boden.'},
    'Füße, Rumpf senkrecht, Stange in der Führung.',
    'Vorderer Fuß flach, hinterer auf dem Ballen.'),
   [['A', 'B', s(1.5)], ['B', 'A', s(1.5)], ['A', 'B', s(1.5)], ['B', 'A', s(1.5)]],
   {'cam': [-4.4, -1.4, 1.10], 'target': [0.0, 0.45, 0.85], 'lens': 40},
   props=G.multipresse(_SS_LOW['BARy'], 'BAR', scheiben=0),
   soll={'A': {'knieL': (5, 1), 'knieR': (43, 2), 'rumpf': (0, 2), 'griffR': (None, None, 129)},
         'B': {'knieR': (90, 1), 'rumpf': (0, 2), 'becken': (None, None, 49), 'griffR': (None, None, 104)}})


# ---------- #2084 Bulgarische Kniebeuge an der Multipresse ----------
# Unten rechtes Knie 95° mit waagerechtem Oberschenkel (Schienbein 5° vor), Rumpf senkrecht, linkes Knie 8 cm über dem
# Boden, linker Spann auf der Flachbank (Sprunggelenk 50 cm): die Stange steht 46 cm hinter dem rechten Sprunggelenk.
# Oben dieselben Füße, Becken so, dass die Stange in derselben Führung bleibt, rechtes Knie 5°.
def smith_bulgarian():
    low, ank = bulgarian_low('R')
    lb = with_back_bar(low, 'BAR', 0.275)
    t0 = with_back_bar(bulgarian_top(low, 'R', 5.0), 'BAR', 0.275)
    top = with_back_bar(bulgarian_top(low, 'R', 5.0, dy=lb['BARy'] - t0['BARy']), 'BAR', 0.275)
    return top, lb, ank


_SB_TOP, _SB_LOW, _SB_ANK = smith_bulgarian()
_SB_EDGE = _SB_ANK[1] - 0.04          # Vorderkante des Polsters 4 cm vor dem linken Sprunggelenk
mv('ex-smith-single-leg-split-squat', {'A': _SB_TOP, 'B': _SB_LOW},
   ('Stange der Multipresse auf dem oberen Trapez (138 cm), Obergriff 55 cm breit; rechtes Sprunggelenk 46 cm vor dem '
    'Stangenlot; linker Spann auf der Flachbank (Polsterkante 37 cm hinter dem Stangenlot); rechtes Knie 5°, Rumpf '
    'senkrecht.',
    {'B': 'Unten: Stange senkrecht auf 104 cm; rechtes Knie 95°, Oberschenkel waagerecht; Becken 49 cm; linkes Knie 8 cm '
          'über dem Boden.'},
    'Hinterer Fuß, Rumpf, Stange in der Führung.',
    'Rechter Fuß flach am Boden, linker Spann auf dem Polster.'),
   [['A', 'B', s(1.5)], ['B', 'A', s(1.5)], ['A', 'B', s(1.5)], ['B', 'A', s(1.5)]],
   {'cam': [-4.4, -1.4, 1.00], 'target': [0.0, 0.50, 0.80], 'lens': 40},
   props=G.multipresse(_SB_LOW['BARy'], 'BAR', scheiben=0) + G.flachbank(0.0, _SB_EDGE + 0.61, BANK),
   soll={'A': {'knieR': (5, 1), 'rumpf': (0, 2), 'griffR': (None, None, 138)},
         'B': {'knieR': (95, 1), 'rumpf': (0, 2), 'becken': (None, None, 49), 'griffR': (None, None, 104)}})


# ---------- #2085 Split Squat mit Kurzhanteln (hinterer Fuß auf der Bank) ----------
# Gleiche Lage wie #2062: rechtes Knie 95°, Oberschenkel waagerecht, linkes Knie 8 cm über dem Boden; Ferse 76 cm vor der
# Polsterkante; Becken 82 → 49 cm.
mv('ex-split-squat-with-dumbbells', {'A': hanging_dumbbells(_BG_TOP), 'B': hanging_dumbbells(_BG_LOW)},
   ('Rücken zur Flachbank (44 cm): linker Spann auf dem Polster (Sprunggelenk 50 cm), rechte Ferse 76 cm vor der '
    'Polsterkante; Kurzhanteln 2 × 12,5 kg hängen seitlich; Rumpf aufrecht, Becken 82 cm (rechtes Knie 5°).',
    {'B': 'Unten: Becken senkrecht auf 49 cm, rechtes Knie 95° (Oberschenkel waagerecht), linkes Knie 8 cm über dem '
          'Boden.'},
    'Rumpf aufrecht, Hanteln.',
    'Rechter Fuß flach am Boden, linker Spann auf dem Polster.'),
   [['A', 'B', s(1.5)], ['B', 'A', s(1.5)], ['A', 'B', s(1.5)], ['B', 'A', s(1.5)]],
   {'cam': [-3.8, 0.45, 0.85], 'target': [0.0, 0.45, 0.60], 'lens': 44},
   props=G.flachbank(0.0, _BG_EDGE + 0.61, BANK) + [o for sd in 'LR' for o in db_in_hand(sd, 0.34, 0.10, 0.055, 0.0165)],
   soll={'A': {'knieR': (5, 1), 'rumpf': (0, 2), 'becken': (None, None, 82)},
         'B': {'knieR': (95, 1), 'rumpf': (0, 2), 'becken': (None, None, 49)}})


# ---------- #2086 Step-up mit Knieheben ----------
# Box 45 cm, Fußspitzen 20 cm davor (Vorderkante 37 cm vor den Sprunggelenken), oben Sprunggelenke 46 cm vor dem Start.
# Oben: Hüftbeugung 110° (Oberschenkel 20° über der Waagerechten), das Knie steht damit 15 cm über den Hüftgelenken.
KR_BOX = 0.45


def swing_arms(p, front):
    """Arme gegengleich im Laufschwung: Arm front 40° vor, der andere 30° zurück, Ellbogen 90°."""
    for side, deg in ((front, 40.0), ('R' if front == 'L' else 'L', -30.0)):
        sx = 1 if side == 'L' else -1
        a = math.radians(deg)
        u = [sx * 0.08, -math.sin(a), -math.cos(a)]
        f = [0.0, -math.cos(a), math.sin(a)]
        p['upperarm' + side] = dir_to('upperarm' + side, u)
        p['forearm' + side] = dir_to('forearm' + side, f)
        p['hand' + side] = dir_to('hand' + side, f)
    return p


def knee_raise_poses(lead):
    """Step-up mit dem Bein lead, oben das andere Knie bis Hüfte 110° (Unterschenkel hängt)."""
    tr = 'L' if lead == 'R' else 'R'
    P = {k: hands_free(p) for k, p in step_up_poses(KR_BOX, SU_ANK, lead).items()}
    K = dict(P['T'])
    a = math.radians(20.0)
    H = joint(K, 'thigh' + tr)
    K['thigh' + tr] = dir_to('thigh' + tr, [0.0, -math.cos(a), math.sin(a)])
    K['shin' + tr] = dir_to('shin' + tr, [0.0, 0.0, -1.0])
    K['foot' + tr] = dir_to('foot' + tr, _deg_foot(-40))
    P['K'] = swing_arms(K, lead)
    del P['T']
    return P


_KR = {}
for _ld, _sfx in (('L', 'L'), ('R', 'R')):
    _KR.update({k + _sfx: p for k, p in knee_raise_poses(_ld).items()})
_KR['A'] = _KR.pop('AL')
del _KR['AR']


def _kr_seq(x):
    return [['A', 'R1' + x, s(0.5), ['RA1' + x, 'RA2' + x]], ['R1' + x, 'K' + x, s(1.0), ['M' + x, 'UA2' + x, 'UA1' + x]],
            ['K' + x, 'R1' + x, s(0.9), ['UA1' + x, 'UA2' + x, 'M' + x]], ['R1' + x, 'A', s(0.6), ['RA2' + x, 'RA1' + x]]]


mv('ex-step-up-with-knee-raise', _KR,
   ('Stand hüftbreit, Fußspitzen 20 cm vor der 45 cm hohen Box (Vorderkante 37 cm vor den Sprunggelenken), Arme hängen.',
    {'R1L': 'Linker Fuß ganz auf der Box (Sprunggelenk 46 cm vor dem Start).',
     'KL': 'Oben auf dem gestreckten linken Bein (Hüftgelenke 139 cm); rechte Hüfte 110° gebeugt, Knie 154 cm, '
           'Unterschenkel hängt; linker Arm 40° vor, rechter 30° zurück, Ellbogen 90°.',
     'KR': 'Gespiegelt: rechtes Bein führt, linkes Knie hoch.'},
    'Standbein oben gestreckt, Rumpf aufrecht.',
    'Füße flach auf Boden bzw. Box, Fersen nicht über der Kante.'),
   _kr_seq('L') + _kr_seq('R'),
   {'cam': [-5.0, -2.2, 1.20], 'target': [0.0, -0.25, 1.00], 'lens': 46},
   props=G.kasten(0.0, SU_EDGE, KR_BOX),
   soll={'KL': {'knieL': (0, 3), 'huefteR': (110, 2), 'rumpf': (0, 2), 'becken': (None, None, 139)},
         'KR': {'knieR': (0, 3), 'huefteL': (110, 2), 'rumpf': (0, 2), 'becken': (None, None, 139)}})


# ---------- #2087 Step-up mit Kurzhanteln (Box 45 cm, im Wechsel) ----------
# Ferse 10 cm hinter der Vorderkante (Sprunggelenk 54 cm vor dem Start). Fuß aufgesetzt: Becken 13 cm vor dem Start auf
# 92,5 cm, Rumpf aufrecht: Knie 95°, Hüfte 92°. Clip in 6 s statt 7 s (Clips höchstens 6 s).
ST_ANK = -0.54


def stepup_poses(lead):
    sl = -1 if lead == 'R' else 1
    tr = 'L' if lead == 'R' else 'R'
    P = step_up_poses(KR_BOX, ST_ANK, lead)
    P['R1'] = feet_pose((-0.13, 0.925), 0, {lead: ((sl * LG_X, ST_ANK, KR_BOX + LG_ANK), FOOT_STAND),
                                           tr: ((-sl * LG_X, 0.0, LG_ANK), FOOT_STAND)})
    return {k: hanging_dumbbells(p) for k, p in P.items()}


_ST = {}
for _ld in 'RL':
    _ST.update({k + _ld: p for k, p in stepup_poses(_ld).items()})
_ST['A'] = _ST.pop('AR')
del _ST['AL']


def _st_seq(x):
    return [['A', 'R1' + x, s(0.5), ['RA1' + x, 'RA2' + x]], ['R1' + x, 'T' + x, s(1.0), ['M' + x, 'UA2' + x, 'UA1' + x]],
            ['T' + x, 'R1' + x, s(0.8), ['UA1' + x, 'UA2' + x, 'M' + x]], ['R1' + x, 'A', s(0.7), ['RA2' + x, 'RA1' + x]]]


mv('ex-stepup', _ST,
   ('Stand hüftbreit, Fußspitzen 20 cm vor der 45 cm hohen Box; Kurzhanteln 2 × 10 kg hängen seitlich (Neutralgriff).',
    {'R1R': 'Rechter Fuß ganz auf der Box (Ferse 10 cm hinter der Vorderkante), rechtes Knie 95°, Hüfte 92°.',
     'MR': 'Rumpf 15° vor, Becken über dem rechten Fuß, linker Fuß löst sich ohne Abdruck.',
     'TR': 'Oben: beide Füße auf der Box, Knie gestreckt, Becken 139 cm, 54 cm vor dem Start.',
     'R1L': 'Gespiegelt: linker Fuß führt.'},
    'Arme hängen, Knie in Fußlinie.',
    'Füße flach auf Boden bzw. Box, Fersen nicht über der Kante.'),
   _st_seq('R') + _st_seq('L'),
   {'cam': [-4.6, -1.6, 1.00], 'target': [0.0, -0.25, 0.90], 'lens': 44},
   props=G.kasten(0.0, SU_EDGE, KR_BOX) + [o for sd in 'LR' for o in db_in_hand(sd, 0.33, 0.0975, 0.0525, 0.0165)],
   soll={'R1R': {'knieR': (95, 1), 'huefteR': (92, 2), 'rumpf': (0, 2)},
         'R1L': {'knieL': (95.5, 1), 'huefteL': (92, 2), 'rumpf': (0, 2)},
         'MR': {'rumpf': (15, 1)},
         'TR': {'knieR': (2, 3), 'knieL': (2, 3), 'becken': (None, 54, 139)}})


# ---------- #2088 Split Squat im Schlingentrainer ----------
# Linker Fußrücken in der Fußschlaufe: Sprunggelenk 6 cm über der Schlaufe. Unten rechtes Knie 95° (Oberschenkel
# waagerecht), linkes Knie 10 cm über dem Boden, Schlaufe 45 cm. Oben (rechtes Knie 10°) schwingt der Fuß um den Anker
# 30 cm vor und 10 cm höher (Schlaufe 55 cm). Becken senkrecht.
SU_FOOT = [0.0, 0.966, -0.26]


def suspended_split():
    low, ank = bulgarian_low('R', knee=95.0, gap=0.10, ank_z=0.51, foot=SU_FOOT)
    c = _hip_mid(low)
    ank_f = joint(low, 'footR')
    top_ank = [ank[0], ank[1] - 0.30, ank[2] + 0.10]

    def top(z):
        p = body((0.0, c[1], z), 0.0, head=0.0)
        p = ankle_to(p, 'R', ank_f, pole=(0.0, -1.0, 0.0))
        p['footR'] = low['footR']
        p = ankle_to(p, 'L', top_ank, pole=(0.0, -1.0, -0.3))
        p['footL'] = low['footL']
        return p
    import messung
    z = _bisect(lambda m: messung.winkel(top(m), ROOT0)[0]['knieR'] - 10.0, c[2] + 0.05, c[2] + 0.45)
    return top(z), low, top_ank, list(ank)


def with_cradle(p):
    """Pose-Punkte der Fußschlaufe: CR (Mitte unter dem Fußrücken), CR1/CR2 (Enden quer)."""
    a = joint(p, 'footL')
    q = dict(p, CRx=a[0], CRy=a[1] + 0.06, CRz=a[2] - 0.06)
    for k, dx in (('CR1', 0.05), ('CR2', -0.05)):
        q.update({k + 'x': a[0] + dx, k + 'y': a[1] + 0.06, k + 'z': a[2] - 0.06})
    return q


_SU_TOP, _SU_LOW, _SU_AT, _SU_AL = suspended_split()
# Bogen um den Anker: Schlaufe oben 55 cm, unten 45 cm und 30 cm weiter hinten → Anker (230 cm) 75 cm hinter der oberen
# Lage der Schlaufe, Gurt 190 cm.
_SU_A = with_cradle(hands_on_hips(_SU_TOP))
_SU_B = with_cradle(hands_on_hips(_SU_LOW))
_SU_V = (1.85 ** 2 - 1.75 ** 2 + 0.30 ** 2) / (2 * 0.30)
SU_ANCHOR = [0.09, _SU_A['CRy'] + _SU_V, 2.30]


def suspended_props():
    c = '#1C1F26'
    return [G.rohr([SU_ANCHOR[0] - 0.6, SU_ANCHOR[1], 2.33], [SU_ANCHOR[0] + 0.6, SU_ANCHOR[1], 2.33], 0.016, G.METALL, 0.8),
            G.rohr([SU_ANCHOR[0], SU_ANCHOR[1], 2.33], [SU_ANCHOR[0], SU_ANCHOR[1], 2.25], 0.012, G.SCHWARZ),
            G.rohr([SU_ANCHOR[0], SU_ANCHOR[1], 2.25], 'p:CR1', 0.010, G.SCHWARZ),
            G.rohr([SU_ANCHOR[0], SU_ANCHOR[1], 2.25], 'p:CR2', 0.010, G.SCHWARZ),
            G.rohr('p:CR1', 'p:CR', 0.022, c), G.rohr('p:CR', 'p:CR2', 0.022, c)]


mv('ex-suspended-split-squat', {'A': _SU_A, 'B': _SU_B},
   ('Rücken zum Schlingentrainer (Anker 230 cm), linker Fußrücken in der Fußschlaufe 55 cm über dem Boden, linkes '
    'Sprunggelenk 20 cm hinter dem Becken; rechter Fuß flach, 142 cm vor dem Ankerlot; rechtes Knie 10°, Becken 82 cm; '
    'Hände an den Hüften.',
    {'B': 'Unten: Becken 49 cm, rechtes Knie 95°, Oberschenkel waagerecht; der linke Fuß schwingt in der Schlaufe 30 cm '
          'zurück und 10 cm tiefer (Schlaufe 45 cm), linkes Knie 10 cm über dem Boden.'},
    'Rumpf aufrecht, rechter Fuß flach am Boden, Becken senkrecht.',
    'Rechter Fuß flach am Boden, linker Fuß in der Schlaufe.'),
   [['A', 'B', s(1.5)], ['B', 'A', s(1.5)]],
   {'cam': [-3.4, 0.45, 0.90], 'target': [0.0, 0.45, 0.80], 'lens': 40},
   props=suspended_props(),
   soll={'A': {'knieR': (10, 1), 'rumpf': (0, 2), 'becken': (None, None, 82), 'knoechelL': (None, None, 61)},
         'B': {'knieR': (95, 1), 'rumpf': (0, 2), 'becken': (None, None, 49), 'knoechelL': (None, None, 51)}})


# ---------- #2089 Einseitige Ausfallschritte ----------
# Feste Schrittstellung, linker Ballen 90 cm hinter dem rechten Sprunggelenk. Unten rechtes Knie 90°, linkes Knie 5 cm
# über dem Boden: bei dieser Schrittweite steht das rechte Schienbein 5° vor, Becken 53 cm. Oben beide Knie 10°: Becken
# 84 cm, 1,6 cm weiter vorn (fast senkrecht). Lage oben fest eingetragen (Bisektion über Höhe und Lage des Beckens).
def fixed_split(front='R', z=0.8367, dy=-0.0285):
    rear = 'R' if front == 'L' else 'L'
    low, _ = lunge_low(front, shin=5.0, knee=90.0, lean=0.0, gap=0.05, ball=0.90, x=LG_X)
    af, ar = joint(low, 'foot' + front), joint(low, 'foot' + rear)
    c = _hip_mid(low)
    p = body((0.0, c[1] + dy, z), 0.0, head=0.0)
    p = ankle_to(p, front, af, pole=(0.0, -1.0, 0.0))
    p['foot' + front] = low['foot' + front]
    p = ankle_to(p, rear, ar, pole=(0.0, -1.0, -0.3))
    p['foot' + rear] = low['foot' + rear]
    return hands_on_hips(p), hands_on_hips(low)


_UL_A, _UL_B = fixed_split('R')
mv('ex-unilateral-lunges', {'A': _UL_A, 'B': _UL_B},
   ('Feste Schrittstellung: rechter Fuß flach vorn, linker Ballen 90 cm hinter dem rechten Sprunggelenk, Spur 18 cm; '
    'beide Knie 10°, Becken 84 cm; Rumpf senkrecht; Hände an den Hüften.',
    {'B': 'Unten: Becken 53 cm; rechtes Knie 90°, Schienbein 5° vor; linkes Knie 5 cm über dem Boden.'},
    'Füße, Rumpf senkrecht, Becken fast senkrecht.',
    'Vorderer Fuß flach, hinterer auf dem Ballen.'),
   [['A', 'B', s(1.2)], ['B', 'A', s(1.2)], ['A', 'B', s(1.2)], ['B', 'A', s(1.2)]],
   {'cam': [-3.6, 0.45, 0.90], 'target': [0.0, 0.45, 0.75], 'lens': 40},
   soll={'A': {'knieL': (10, 1), 'knieR': (10, 1), 'rumpf': (0, 2), 'becken': (None, None, 84)},
         'B': {'knieR': (90, 1), 'rumpf': (0, 2), 'becken': (None, None, 53), 'zehenL': (None, -90, None)}})


# ---------- #2090 Step-ups mit Langhantel im Wechsel (Box 45 cm) ----------
# Füße wie #2087 (Ferse 10 cm hinter der Vorderkante), Stange 40 kg auf dem oberen Trapez. Clip in 6 s statt 8 s.
def stepup_bar_poses(lead):
    P = stepup_poses(lead)
    return {k: with_back_bar(p) for k, p in P.items()}


_WS = {}
for _ld in 'RL':
    _WS.update({k + _ld: p for k, p in stepup_bar_poses(_ld).items()})
_WS['A'] = _WS.pop('AR')
del _WS['AL']


def _ws_seq(x):
    return [['A', 'R1' + x, s(0.45), ['RA1' + x, 'RA2' + x]], ['R1' + x, 'T' + x, s(0.9), ['M' + x, 'UA2' + x, 'UA1' + x]],
            ['T' + x, 'R1' + x, s(0.9), ['UA1' + x, 'UA2' + x, 'M' + x]], ['R1' + x, 'A', s(0.75), ['RA2' + x, 'RA1' + x]]]


mv('ex-weighted-step-ups', _WS,
   ('Langhantel 40 kg auf dem oberen Trapez (149 cm); Stand hüftbreit, Fußspitzen 20 cm vor der 45 cm hohen Box.',
    {'R1R': 'Rechter Fuß ganz auf der Box (Ferse 10 cm hinter der Vorderkante), rechtes Knie 95°.',
     'MR': 'Rumpf 15° vor, Becken über dem rechten Fuß, linker Fuß löst sich ohne Abdruck.',
     'TR': 'Oben: beide Füße auf der Box, Knie gestreckt, Becken 139 cm; Stange 194 cm, 54 cm vor dem Start.',
     'R1L': 'Gespiegelt: linker Fuß führt.'},
    'Stange waagerecht auf dem Trapez.',
    'Füße flach auf Boden bzw. Box, Fersen nicht über der Kante.'),
   _ws_seq('R') + _ws_seq('L'),
   {'cam': [-5.0, -2.0, 1.20], 'target': [0.0, -0.25, 1.00], 'lens': 48},
   props=G.kasten(0.0, SU_EDGE, KR_BOX) + G.langhantel('BB', scheibe=SCHEIBE_10),
   soll={'A': {'knieR': (0, 3), 'griffR': (None, -6, 149)},
         'R1R': {'knieR': (95, 1), 'rumpf': (0, 2)},
         'MR': {'rumpf': (15, 1)},
         'TR': {'knieR': (2, 3), 'knieL': (2, 3), 'becken': (None, 54, 139), 'griffR': (None, 48, 194)}})
