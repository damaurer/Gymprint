"""Kettlebell-Halo: beide Hände bleiben während des ganzen Kreises an den Hörnern, ohne umzugreifen.

Griffachse ist das Horn (Daumen zur Kugel), die Handflächen zeigen zueinander. Der Ellbogen darf auf seinem Kreis um die
Linie Schulter–Handgelenk frei wandern; `arme` sucht für die ganze Bildfolge den ruhigsten Weg, der Helm, Rumpf und Kugel
freilässt, das Handgelenk wenig knickt und den Unterarm nur so weit dreht, wie er kann."""
import math

import numpy as np

import armdrehung as A
from ablauf_lib import ROOT0
from lib import fk

HELM = 0.17                 # Halbmesser des Helms um die Mitte des Kopfknochens
KNICK = 35.0                # so weit weicht die Hand höchstens von der Senkrechten zum Horn ab
STUFEN = 72                 # Lagen des Ellbogens auf seinem Kreis
GEWICHT = 500.0             # Kosten je Meter Arm im Helm


def glocke(mid, achse, oben, kugel, halb, hoch, tief):
    """Lage der Kettlebell: mid Griffmitte, achse von der rechten zur linken Hand, oben ungefähr zur Kugel."""
    mid, a = np.array(mid, float), A._norm(np.array(achse, float))
    o = np.array(oben, float)
    o = A._norm(o - (o @ a) * a)
    pt = {'K': mid + kugel * o}
    for sd, sx in (('L', 1), ('R', -1)):
        for k, s in (('H', hoch), ('B', -tief)):
            pt[k + sd] = mid + sx * halb * a + s * o
    return {'griff': {'L': mid + halb * a, 'R': mid - halb * a}, 'innen': {'L': -a, 'R': a}, 'oben': o, 'punkte': pt}


def _abstand(p, a, b):
    """Abstand des Punktes p zu den Strecken a–b (je Zeile)."""
    ab = b - a
    t = np.clip(((p - a) * ab).sum(-1) / (ab * ab).sum(-1), 0, 1)
    return np.linalg.norm(p - a - t[..., None] * ab, axis=-1)


def _lagen(S, l1, l2, lh, sd, g, helm):
    """Alle Lagen eines Arms zu einem Bild: Ellbogen, Richtungen, Pronation und Kosten."""
    sg, sx = (1, -1) if sd == 'R' else (-1, 1)
    T, palm, q = g['griff'][sd], g['innen'][sd], -g['oben']
    h0 = np.cross(q, palm) if sd == 'R' else np.cross(palm, q)
    w = np.linspace(0, 2 * np.pi, STUFEN, endpoint=False)
    h = np.repeat(h0[None], STUFEN, 0)
    for _ in range(12):
        W = T - 0.45 * lh * h
        d = W - S
        c = np.minimum(np.linalg.norm(d, axis=1), l1 + l2 - 1e-5)
        ax = d / np.linalg.norm(d, axis=1)[:, None]
        x = (l1 * l1 - l2 * l2 + c * c) / (2 * c)
        e1 = np.cross(ax, [0.0, 1.0, 0.0])
        e1 /= np.linalg.norm(e1, axis=1)[:, None]
        e2 = np.cross(ax, e1)
        E = S + x[:, None] * ax + np.sqrt(np.maximum(0, l1 * l1 - x * x))[:, None] * (np.cos(w)[:, None] * e1 + np.sin(w)[:, None] * e2)
        f = W - E
        f /= np.linalg.norm(f, axis=1)[:, None]
        k = np.degrees(np.arctan2(np.cross(np.repeat(h0[None], STUFEN, 0), f) @ palm, f @ h0))
        k = np.radians(np.clip(k, -KNICK, KNICK))
        neu = np.cos(k)[:, None] * h0 + np.sin(k)[:, None] * np.cross(palm, h0)
        h = h + 0.6 * (neu - h)
        h /= np.linalg.norm(h, axis=1)[:, None]
    u = (E - S) / l1
    pron = np.empty(STUFEN)
    for i in range(STUFEN):
        vorn = f[i] - (f[i] @ u[i]) * u[i]
        vorn = A._norm(vorn) if np.linalg.norm(vorn) > 1e-3 else A.VORN
        vh = A._mit(f[i], h[i], A._mit(u[i], f[i], vorn))
        pron[i] = (-sg * A._winkel(vh, palm, h[i]) + 90) % 360 - 90
    knick = np.degrees(np.arccos(np.clip((f * h).sum(1), -1, 1)))
    kosten = (knick / 30) ** 2 + 0.5 * np.maximum(0, knick - 50) + 0.2 * np.maximum(0, np.maximum(-10 - pron, pron - 190))
    kosten += GEWICHT * np.maximum(0, HELM + 0.045 - _abstand(helm, S + 0.4 * (E - S), E))
    kosten += GEWICHT * np.maximum(0, HELM + 0.035 - _abstand(helm, E, W))
    kosten += 300 * np.maximum(0, 0.15 - _abstand(g['punkte']['K'], E, W))
    rumpf = np.array([0.0, 0.03, 0.0])                                 # Rumpf als stehender Zylinder unter den Schultern
    for t in (0.0, 0.5):
        p = E + t * (W - E)
        kosten += np.where(p[:, 2] < S[2] + 0.02, 100 * np.maximum(0, 0.17 - np.hypot(p[:, 0] - rumpf[0], p[:, 1] - rumpf[1])), 0)
    kosten += 8 * np.maximum(0, u[:, 1] - 0.45 - 0.5 * np.maximum(0, u[:, 2]))        # Oberarm nicht weit hinter den Körper
    kosten += 120 * np.maximum(0, E[:, 1] - 0.10)                          # Ellbogen nicht hinter den Kopf
    kosten += 150 * np.maximum(0, np.clip(sx * T[0], -0.12, 0.13) - sx * E[:, 0])   # Ellbogen kreuzen nicht vor der Brust
    return E, u, f, h, pron, knick, kosten


def arme(p, folge, helm, glatt=250.0, kreis=True):
    """Je Bild der Folge (glocke(…)) die Pose p mit beiden Armen; kreis: das letzte Bild geht ins erste über.
    Liefert (Posen, Bericht)."""
    r = fk(p, ROOT0)
    out, bericht = [dict(p) for _ in folge], {}
    for sd in 'LR':
        S, E0, W0 = (np.array(r[b + sd][0]) for b in ('upperarm', 'forearm', 'hand'))
        l1, l2, lh = np.linalg.norm(E0 - S), np.linalg.norm(W0 - E0), np.linalg.norm(np.array(r['hand' + sd][1]) - W0)
        L = [_lagen(S, l1, l2, lh, sd, g, np.array(helm)) for g in folge]

        def schritt(a, b):
            d = np.linalg.norm(L[a][0][:, None] - L[b][0][None], axis=2)
            dp = np.abs(L[a][4][:, None] - L[b][4][None]) / 100
            dh = np.linalg.norm(L[a][3][:, None] - L[b][3][None], axis=2)
            return glatt * (d * d + 0.3 * dp * dp + 0.3 * dh * dh) + 2000 * np.maximum(0, d - 0.09)
        S_ = [schritt(i, (i + 1) % len(L)) for i in range(len(L))]
        best = None
        start = np.argsort(L[0][6])[:12]                                # das Ende trifft den Anfang
        for s in start:
            k = np.full(STUFEN, 1e9)
            k[s] = L[0][6][s]
            zeiger = []
            for i in range(1, len(L)):
                m = k[:, None] + S_[i - 1]
                zeiger.append(m.argmin(0))
                k = m.min(0) + L[i][6]
            k = k + (S_[-1][:, s] if kreis else 0)
            j = int(k.argmin())
            if best is None or k[j] < best[0]:
                weg = [j]
                for z in reversed(zeiger):
                    weg.append(int(z[weg[-1]]))
                best = float(k[j]), weg[::-1]
        sg = 1 if sd == 'R' else -1
        # zwischen den Stufen glätten: Ellbogen über Nachbarbilder mitteln und auf den Kreis zurück
        E = np.array([L[i][0][j] for i, j in enumerate(best[1])])
        H = np.array([L[i][3][j] for i, j in enumerate(best[1])])
        n = len(E)
        kern = np.array([1, 4, 7, 8, 7, 4, 1]) / 32
        def mitteln(X):
            idx = (np.arange(n)[:, None] + np.arange(-3, 4)) % n if kreis else np.clip(np.arange(n)[:, None] + np.arange(-3, 4), 0, n - 1)
            return (X[idx] * kern[None, :, None]).sum(1)
        E, H = mitteln(E), mitteln(H)
        zeilen = []
        for i, g in enumerate(folge):
            palm, T = g['innen'][sd], g['griff'][sd]
            h = A._norm(H[i] - (H[i] @ palm) * palm)
            W = T - 0.45 * lh * h
            u, f, _ = A._arm(p, sd, W, E[i] - (S + W) / 2)
            vorn = A._norm(f - (f @ u) * u)
            vf = A._mit(u, f, vorn)
            x = (-sg * A._winkel(A._mit(f, h, vf), palm, h) + 90) % 360 - 90
            out[i]['upperarm' + sd] = A._lage('upperarm' + sd, u, vorn)
            out[i]['forearm' + sd] = A._lage('forearm' + sd, f, A._um(f, -sg * x / 2, vf))
            out[i]['hand' + sd] = A._lage('hand' + sd, h, palm)
            e = S + l1 * u
            zeilen.append((np.round(e * 100).astype(int).tolist(), round(x), round(math.degrees(math.acos(min(1, f @ h)))),
                           round(100 * float(min(_abstand(np.array(helm), e, W), _abstand(np.array(helm), S + .4 * (e - S), e)))),
                           round(100 * float(np.linalg.norm(T - np.array(helm))))))
        bericht[sd] = zeilen
    for q, g in zip(out, folge):
        for k, v in g['punkte'].items():
            q.update({'K' + k + c: round(float(x), 4) for c, x in zip('xyz', v)})
    return out, bericht


def weg(stuetzen, x):
    """Weich durch Stützwerte [(x, w1, w2, …)]."""
    for (a, *v), (b, *w) in zip(stuetzen, stuetzen[1:]):
        if x <= b:
            s = max(0.0, (x - a) / (b - a))
            s = s * s * (3 - 2 * s)
            return [p + s * (q - p) for p, q in zip(v, w)]
    return list(stuetzen[-1][1:])


def kippen(phi, psi, grad):
    """Henkelachse (rechts nach links, an den Seiten psi Grad mitgedreht) und Richtung zur Kugel: 0 oben, 90 hinten,
    180 hängend."""
    p, g = math.radians(psi) * math.sin(phi), math.radians(grad)
    a = np.array([math.cos(p), -math.sin(p), 0.0])
    hinten = np.array([math.sin(p), math.cos(p), 0.0])
    return a, math.sin(g) * hinten + np.array([0.0, 0.0, math.cos(g)])
