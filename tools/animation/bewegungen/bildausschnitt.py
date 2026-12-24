"""Bildausschnitt einer Bewegung: Blickrichtung und Kamerastandort bleiben, wie die Bewegung sie vorgibt; die Kamera
schwenkt auf die Mitte von Figur und bewegtem Gerät und zoomt so weit heran, dass beide in allen Posen im Bild bleiben.
Feste Geräte (Turm, Rack, Bank) dürfen am Rand angeschnitten sein. Nie weiter als die vorgegebene Brennweite."""
import math

from lib import _matrix, _skeleton, fk

SENSOR = 36.0              # mm, Vorgabe von Blender; das Bild ist quadratisch
FUELLUNG = 0.84            # Anteil der Bildbreite bzw. -höhe
HOECHSTENS = 1.7           # so viel länger darf die Brennweite höchstens werden
RAND, HELM = 0.05, 0.17    # Dicke um die Knochen, Halbmesser des Helms


def _bewegte_punkte(m, pose):
    """[(Punkt, Halbmesser)] der Figur und der bewegten Linien-Requisiten."""
    knochen, sk = fk(pose, m['anchor']), _skeleton()
    out = [(e, HELM if n == 'head' else RAND) for n, enden in knochen.items() for e in enden]

    def ende(e):
        if isinstance(e, str):
            if e.startswith('p:'):
                return [pose.get(e[2:] + c, 0.0) for c in 'xyz'], True
            if e in ('handL', 'handR'):
                a, b = knochen[e]
                return [a[i] + 0.45 * (b[i] - a[i]) for i in range(3)], True
            return (list(knochen[e][1]), True) if e in knochen else (None, False)
        if isinstance(e, dict) and 'rest' in e:
            R, h = _matrix(e['at'], pose.get(e['at'], 0.0)), [sk[e['at']]['m'][i][3] for i in range(3)]
            v = [e['rest'][i] - h[i] for i in range(3)]
            return [knochen[e['at']][0][i] + sum(R[i][k] * v[k] for k in range(3)) for i in range(3)], True
        if isinstance(e, dict):
            p, bewegt = ende(e['at'])
            off = e.get('off', (0.0, 0.0, 0.0))
            return (None if p is None else [p[i] + off[i] for i in range(3)]), bewegt
        return list(e), False

    for q in m['props']:
        if q['t'] == 'line':
            (a, ba), (b, bb) = ende(q['from']), ende(q['to'])
            if (ba or bb) and a and b:
                out += [(a, q.get('r', 0.02)), (b, q.get('r', 0.02))]
    return out


def _achsen(cam, ziel):
    v = [ziel[i] - cam[i] for i in range(3)]
    n = math.sqrt(sum(c * c for c in v))
    v = [c / n for c in v]
    h = math.hypot(v[0], v[1])
    r = [v[1] / h, -v[0] / h, 0.0]
    return v, r, [r[1] * v[2], -r[0] * v[2], r[0] * v[1] - r[1] * v[0]]


def bildausschnitt(m):
    """Setzt 'target' und 'lens' der Bewegung m neu."""
    cam, ziel, weit = m['cam'], list(m['target']), m.get('lens', 50)
    punkte = [p for pose in m['poses'].values() for p in _bewegte_punkte(m, pose)]
    abstand = math.dist(cam, ziel)
    for _ in range(6):
        v, r, u = _achsen(cam, ziel)
        grenzen = []
        for a in (r, u):
            w = []
            for p, rad in punkte:
                d = [p[i] - cam[i] for i in range(3)]
                t = sum(d[i] * v[i] for i in range(3))
                x = sum(d[i] * a[i] for i in range(3))
                w += [(x - rad) / t, (x + rad) / t]
            grenzen.append((min(w), max(w)))
        mx, my = [sum(g) / 2 for g in grenzen]
        ziel = [cam[i] + abstand * (v[i] + mx * r[i] + my * u[i]) for i in range(3)]
    spanne = max(g[1] - g[0] for g in grenzen)
    lens = min(FUELLUNG * SENSOR / spanne, weit * HOECHSTENS)
    if lens > weit:
        m['target'], m['lens'] = [round(c, 3) for c in ziel], round(lens, 1)
