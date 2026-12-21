"""Gemeinsame Gang- und Sprunghelfer der Bewegungsabläufe (Stand, Schwungbein, Arme; Newton für Winkelziele);
aus ablauf_cardio herausgelöst, damit andere Muster sie ohne dessen langen Import nutzen."""
import math

from ablauf_lunge import FOOT_STAND, LG_ANK, LG_STAND, LG_X, lg_pose

from ablauf_lib import ROOT0, ankle_to, body, dir_to, joint


def newton(pose, target, guess, steps=40, free=None):
    """Parameter von pose(*h) so, dass die Winkel target = {Name: Grad} erreicht sind (gedämpftes Newton-Verfahren
    mit Rückschritt); free = Indizes der freien Parameter."""
    import messung
    import numpy as np
    names = list(target)
    free = list(range(len(guess))) if free is None else free

    def err(h):
        w = messung.winkel(pose(*h), ROOT0)[0]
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
    return [round(float(v), 5) for v in h]


def shift(p, d):
    return dict(p, dx=p['dx'] + d[0], dy=p['dy'] + d[1], dz=p['dz'] + d[2])


def _fdir(yaw, pitch):
    """Fußrichtung: yaw Grad nach rechts gedreht (von vorn = −y), pitch Grad Zehen abwärts."""
    a, b = math.radians(yaw), math.radians(pitch)
    return [-math.sin(a) * math.cos(b), -math.cos(a) * math.cos(b), -math.sin(b)]


GS_X = 0.09


def gs_pose(hy, hz, lean, legs, arms=None, head=None):
    """Stand oder Flug: legs = {Seite: ('g', y, Ferse hoch, Abstand zum Boden[, Steigung[, x[, außen]]]) Ballen am
    Boden (Ferse 0 = flach; Steigung in Grad, Boden steigt nach vorn; x = Sprunggelenk seitlich; außen = Fußspitze
    nach außen in Grad) |
    ('t', Oberschenkel vor der Senkrechten, Knie, Fußneigung) Schwungbein über Winkel};
    arms = {Seite: (Oberarm vor der Senkrechten, Ellbogen)}."""
    from ablauf_sprint import _leg, arm
    p = body((0.0, hy, hz), lean, head=lean * 0.5 if head is None else head)
    fl = 0.174
    for sd, sx in (('L', 1), ('R', -1)):
        lg = legs[sd]
        if lg[0] == 'g':
            _, fy, heel, up = lg[:4]
            sl = lg[4] if len(lg) > 4 else 0.0          # Boden steigt nach vorn um sl Grad
            fx = lg[5] if len(lg) > 5 else GS_X          # Sprunggelenk seitlich (Betrag)
            out = lg[6] if len(lg) > 6 else 0.0          # Fußspitze nach außen (Grad)
            yaw = -sx * out
            f = _fdir(yaw, 8.5 - sl + math.degrees(math.asin(min(heel / 0.20, 0.99))))
            a0 = _fdir(yaw, 8.5 - sl)
            ball = [sx * fx + a0[0] * fl, fy + a0[1] * fl, LG_ANK + up + a0[2] * fl]
            pole = (sx * (0.1 + math.sin(math.radians(out))), -1.0, 0.0)
            p = ankle_to(p, sd, [ball[i] - f[i] * fl for i in range(3)], pole=pole)
            p['foot' + sd] = dir_to('foot' + sd, f)
        else:
            _, th, kn, fp = lg
            b = math.radians(th - kn + 90.0 + fp)
            p = _leg(p, sd, th, kn, [0.0, -math.sin(b), -math.cos(b)])
    for sd, a_ in (arms or {}).items():
        p = arm(p, sd, a_[0], a_[1], *a_[2:])          # (Beugung, Ellbogen[, seitlich])
    return p


def _o(side):
    return 'L' if side == 'R' else 'R'


SL_X = 0.17


SL_R = 0.125


SL_GRIP = 0.155


def sl_body(hy, hz, lean, heel=0.0):
    p = body((0.0, hy, hz), lean, head=lean * 0.5)
    fl = 0.174
    for sd, sx in (('L', 1), ('R', -1)):
        yaw = -sx * 10.0
        f = _fdir(yaw, 8.5 + math.degrees(math.asin(heel / 0.20)))
        a0 = _fdir(yaw, 8.5)
        ball = [sx * SL_X + a0[0] * fl, a0[1] * fl, LG_ANK + a0[2] * fl]
        ank = [ball[i] - f[i] * fl for i in range(3)]
        p = ankle_to(p, sd, ank, pole=(sx * 0.15, -1.0, 0.0))
        p['foot' + sd] = dir_to('foot' + sd, f)
    return p


def sl_ball(p, c):
    return dict(p, BALLx=c[0], BALLy=c[1], BALLz=c[2])


def sl_hold(p, c, pole=(0.5, 0.4, -1.0)):
    """Hände seitlich am Ball mit Mitte c (Welt), Ellbogen Richtung pole (links; rechts gespiegelt)."""
    from ablauf_lib import hand_to
    for sd, sx in (('L', 1), ('R', -1)):
        p = hand_to(p, sd, [c[0] + sx * SL_GRIP, c[1], c[2]], [sx * pole[0], pole[1], pole[2]],
                    hand=[-sx * 0.2, -0.3, -1.0] if pole[2] < 0 else None)
    return sl_ball(p, c)


def sl_straight(p, d, hold=True):
    """Arme gestreckt in Richtung d (Einheitsvektor) aus den Schultergelenken; hold: Ball zwischen den Händen."""
    from ablauf_carry import _arm_len, arm_exact
    S = [joint(p, 'upperarm' + sd) for sd in 'LR']
    out = p
    g = []
    for sd, s_, sx in (('L', S[0], 1), ('R', S[1], -1)):
        dx = SL_GRIP - abs(s_[0])
        L = math.sqrt(max(_arm_len(sd) ** 2 - dx * dx, 0.0)) - 1e-4
        t = [sx * SL_GRIP, s_[1] + L * d[1], s_[2] + L * d[2]]
        g.append(t)
        out = arm_exact(out, sd, t, [sx * 0.5, 0.3, -0.5])
    c = [0.0, (g[0][1] + g[1][1]) / 2, (g[0][2] + g[1][2]) / 2]
    return sl_ball(out, c) if hold else out


PARTNER = '#8A8F99'


PARTNER_R = {'thigh': 0.065, 'shin': 0.048, 'foot': 0.035, 'spine': 0.11, 'chest': 0.12, 'upperchest': 0.12,
             'neck': 0.05, 'clav': 0.04, 'upperarm': 0.045, 'forearm': 0.038, 'hand': 0.03}


def partner_points(q, pt='Q'):
    """Pose-Punkte der Partnerfigur: Anfang und Ende jedes Knochens (<pt><Knochen>0/1)."""
    from lib import fk
    out = {}
    for n, (h, e) in fk(q, ROOT0).items():
        for k, v in (('0', h), ('1', e)):
            out.update({pt + n + k + ax: v[i] for i, ax in enumerate('xyz')})
    return out


def partner_props(pt='Q'):
    from geraete import rohr
    out = []
    for n in ('thigh', 'shin', 'foot', 'clav', 'upperarm', 'forearm', 'hand'):
        for sd in 'LR':
            r = PARTNER_R[n]
            out.append(rohr('p:%s%s%s0' % (pt, n, sd), 'p:%s%s%s1' % (pt, n, sd), r, PARTNER))
            out.append({'t': 'ball', 'r': r, 'pt': '%s%s%s1' % (pt, n, sd), 'color': PARTNER})
    for n in ('spine', 'chest', 'upperchest', 'neck'):
        out.append(rohr('p:%s%s0' % (pt, n), 'p:%s%s1' % (pt, n), PARTNER_R[n], PARTNER))
    out.append(rohr('p:%sthighL0' % pt, 'p:%sthighR0' % pt, 0.09, PARTNER))          # Becken
    out.append(rohr('p:%sthighL0' % pt, 'p:%sspine0' % pt, 0.10, PARTNER))
    out.append(rohr('p:%sthighR0' % pt, 'p:%sspine0' % pt, 0.10, PARTNER))
    out.append({'t': 'ball', 'r': 0.11, 'pt': '%shead1' % pt, 'color': PARTNER})
    return out


BP_HAND = 0.34                       # Griffpunkt 30 cm vor den Sprunggelenken


BP_SQ = (0.10, 0.40, 65.0)           # Becken 10 cm hinter den Sprunggelenken, 41 cm hoch, Rumpf 65° vor


def bp_squat(hy, hz, lean, hand=BP_HAND, hx=0.16):
    from ablauf_carry import palm
    p = body((0.0, hy, hz), lean, head=lean * 0.6)
    for sd, sx in (('L', 1), ('R', -1)):
        p = ankle_to(p, sd, [sx * LG_X, 0.0, LG_ANK], pole=(sx * 0.3, -1.0, 0.0))
        p['foot' + sd] = dir_to('foot' + sd, FOOT_STAND)
        p = palm(p, sd, sx * hx, hand)
    return p


def bp_plank():
    import ablauf_anti_extension as A
    import messung
    q = messung.winkel(bp_squat(*BP_SQ), ROOT0)[1]['griffR']
    p = A.hands_flat(A.pike(A.HP_ALPHA, 0, head=90 - A.HP_ALPHA + 12))
    g = messung.winkel(p, ROOT0)[1]['griffR']
    return shift(p, (0.0, (g[1] - q[1]) / 100.0, 0.0))


def bp_air(hy, hz, lean, ay, az):
    """Füße in der Luft (Sprunggelenke ay hinter dem Start, az hoch), Hände am Platz."""
    from ablauf_carry import palm
    p = body((0.0, hy, hz), lean, head=lean * 0.6)
    for sd, sx in (('L', 1), ('R', -1)):
        p = ankle_to(p, sd, [sx * LG_X, ay, az], pole=(sx * 0.2, -1.0, -0.3))
        p['foot' + sd] = dir_to('foot' + sd, [0.0, -0.5, -0.87])
        p = palm(p, sd, sx * 0.16, BP_HAND)
    return p


BU_LAND = 0.92075              # Hüftmitte bei der Landung auf den Ballen: Knie 40° (newton)


BU_UP = 1.005                  # auf den Ballen (Fersen 8 cm), Beine gestreckt


def bu_stand(hz, heel, arms_up):
    p = body((0.0, 0.0, hz), 0.0, head=0.0)
    fl = 0.174
    for sd, sx in (('L', 1), ('R', -1)):
        f = _fdir(0.0, 8.5 + math.degrees(math.asin(heel / 0.20)))
        a0 = _fdir(0.0, 8.5)
        ball = [sx * LG_X + a0[0] * fl, a0[1] * fl, LG_ANK + a0[2] * fl]
        p = ankle_to(p, sd, [ball[i] - f[i] * fl for i in range(3)], pole=(sx * 0.1, -1.0, 0.0))
        p['foot' + sd] = dir_to('foot' + sd, f)
    if arms_up:
        p = sl_straight(p, [0.0, 0.0, 1.0], hold=False)
    return p


def burpee_poses():
    import ablauf_anti_rotation as AR
    import messung
    from ablauf_lib import turn
    q = bp_squat(*BP_SQ, hx=0.20)
    gq = messung.winkel(q, ROOT0)[1]['griffR']
    T = AR.ps_top()
    B = turn(AR.ps_bottom(9.74), ['neck', 'head'], -15.0, 'x')
    gt = messung.winkel(T, ROOT0)[1]['griffR']
    d = (0.0, (gt[1] - gq[1]) / 100.0, 0.0)
    air = bp_air(0.30, 0.55, 75, 0.50, 0.30)
    from ablauf_carry import palm
    for sd, sx in (('L', 1), ('R', -1)):
        air = palm(air, sd, sx * 0.20, BP_HAND)
    U = bu_stand(BU_UP, 0.08, True)
    return {'S': lg_pose((0.0, LG_STAND), 'R', hands=False), 'Q': q, 'J': air, 'T': shift(T, d), 'B': shift(B, d),
            'U': U, 'F': shift(bu_stand(BU_UP, 0.08, True), (0.0, 0.0, 0.20)),
            'L': bu_stand(BU_LAND, 0.04, False)}


FM_N, FM_D, FM_W = 8, 1.0, 4.0


def _hip_y(p):
    return (joint(p, 'thighL')[1] + joint(p, 'thighR')[1]) / 2


def follow(p, ball=None):
    """Ansicht geht mit: Pose und Ball um die Beckenlage zurück, Bodenstriche relativ dazu."""
    hy = _hip_y(p)
    q = dict(p, dy=p['dy'] - hy)
    if ball is not None:
        q.update(BALLx=ball[0], BALLy=ball[1] - hy, BALLz=ball[2])
    for i in range(FM_N):
        y = (i * FM_D - hy) % (FM_N * FM_D) - FM_W
        z = -0.30 if (y > FM_W - 0.7 or y < -FM_W + 0.7) else 0.0
        q.update({'FM%dax' % i: -0.45, 'FM%day' % i: y, 'FM%daz' % i: z,
                  'FM%dbx' % i: -0.45, 'FM%dby' % i: y + 0.30, 'FM%dbz' % i: z})
    return q


def _step_body(hy, hz, lean, feet):
    """Stand mit Füßen feet = {Seite: (y, Ferse hoch)} (Sprunggelenke ±SL_X)."""
    p = body((0.0, hy, hz), lean, head=lean * 0.5)
    fl = 0.174
    for sd, sx in (('L', 1), ('R', -1)):
        fy, heel = feet[sd]
        f = _fdir(0.0, 8.5 + math.degrees(math.asin(heel / 0.20)))
        a0 = _fdir(0.0, 8.5)
        ball = [sx * SL_X + a0[0] * fl, fy + a0[1] * fl, LG_ANK + a0[2] * fl]
        p = ankle_to(p, sd, [ball[i] - f[i] * fl for i in range(3)], pole=(sx * 0.1, -1.0, 0.0))
        p['foot' + sd] = dir_to('foot' + sd, f)
    return p


JR_N = 24
JR_X, JR_Y, JR_DZ = 0.28, -0.17, 0.525  # Griffe 50 cm unter den Schultern (100 cm): Ellbogen 45°
JR_TOP = 2.02                    # 20 cm über dem Kopf (Helm oben 182 cm auf den Ballen)
JR_A = 0.75                      # Bogen reicht vorn und hinten so weit


def jr_rope(p, phi, top=JR_TOP):
    a = math.radians(phi)
    zc = (top + 0.01) / 2
    b = (top - 0.01) / 2
    apex = [0.0, JR_Y - JR_A * math.sin(a), zc + b * math.cos(a)]
    hl = [p['JHL1x'], p['JHL1y'], p['JHL1z']]
    hr = [p['JHR1x'], p['JHR1y'], p['JHR1z']]
    for k in range(JR_N + 1):
        u = k / JR_N
        w = math.sin(math.pi * u) ** 0.35        # U-Form: Seil geht von den Griffen fast gerade weg, Bogen flach
        base = [hl[i] + (hr[i] - hl[i]) * u for i in range(3)]
        q = [base[0] * (1.0 + 0.30 * math.sin(math.pi * u)), base[1] + (apex[1] - base[1]) * w,
             base[2] + (apex[2] - base[2]) * w]
        p['JR%dx' % k], p['JR%dy' % k], p['JR%dz' % k] = q
    return p
