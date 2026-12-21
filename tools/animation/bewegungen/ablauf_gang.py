"""Gemeinsame Gang- und Sprunghelfer der Bewegungsabläufe (Stand, Schwungbein, Arme; Newton für Winkelziele);
aus ablauf_cardio herausgelöst, damit andere Muster sie ohne dessen langen Import nutzen."""
import math

from ablauf_lunge import LG_ANK

from ablauf_lib import ROOT0, ankle_to, body, dir_to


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
