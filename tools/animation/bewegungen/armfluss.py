"""Unterarme und Hände ohne Umklappen: letzter Schritt von bauen.py für die Mobilitätsübungen.

Der Unterarm nimmt die halbe Drehung der Hand. Liegt diese bei 180°, springt er von einer Pose zur nächsten auf die andere
Seite. `glatt` behält alle Richtungen und wählt je Pose die Seite, bei der der Unterarm unterwegs nicht umklappt. Drehen
Hand, Unter- oder Oberarm ruckartig, verteilt es die Drehung auf die Posen davor und danach."""
import math

import numpy as np

import armdrehung as A
from ablauf_lib import ROOT0
from lib import _angles, _matrix, continuous, fk

GRENZE = 100.0              # so weit dreht ein Unterarm zwischen zwei Posen höchstens, darüber gilt er als umgeklappt
RUCK, RUHIG = 19.0, 13.0    # Grad je Bild: ab hier gilt eine Hand als ruckartig, so ruhig dreht sie danach


def _m(p, n):
    return np.array(_matrix(n, p.get(n, 0.0)))


def _dreh(a, b):
    return math.degrees(math.acos(max(-1.0, min(1.0, (np.trace(a.T @ b) - 1) / 2))))


def _achse(p, n):
    k = fk(p, ROOT0)[n]
    return A._norm(np.array(k[1]) - np.array(k[0]))


def _rot(d, grad):
    return np.stack([A._um(d, grad, e) for e in np.eye(3)], 1)


def _kette(seq):
    return [seq[0][0]] + [s[1] for s in seq]


def _seiten(m, sd):
    """Je Pose 0 oder 1 (Unterarm um 180° gedreht), so dass der Unterarm über den ganzen Ablauf am wenigsten dreht."""
    n = 'forearm' + sd
    weg = _kette(m['seq'])
    lagen = {k: [_m(m['poses'][k], n), _rot(_achse(m['poses'][k], n), 180.0) @ _m(m['poses'][k], n)] for k in set(weg)}
    if max(_dreh(lagen[a][0], lagen[b][0]) for a, b in zip(weg, weg[1:])) < GRENZE:
        return {}

    def verdreht(k, i):                                  # Abstand zur Hand: der Unterarm soll nicht gegen sie verdrillen
        return 0.02 * _dreh(lagen[k][i], _m(m['poses'][k], 'hand' + sd))
    best = None
    for start in (0, 1):
        wege = {start: (verdreht(weg[0], start), {weg[0]: start})}
        for a, b in zip(weg, weg[1:]):
            neu = {}
            for i, (kosten, wahl) in wege.items():
                for j in ((wahl[b],) if b in wahl else (0, 1)):
                    k = kosten + (_dreh(lagen[a][i], lagen[b][j]) / 30.0) ** 2 + verdreht(b, j)
                    if j not in neu or k < neu[j][0]:
                        neu[j] = (k, {**wahl, b: j})
            wege = neu
        for k, wahl in wege.values():
            if best is None or k < best[0]:
                best = k, wahl
    return {k: lagen[k][1] for k, i in best[1].items() if i}


def _misch(x, y, t):
    """Lage zwischen x und y auf dem kürzesten Weg."""
    w, r = _dreh(x, y), y @ x.T
    achse = np.array([r[2, 1] - r[1, 2], r[0, 2] - r[2, 0], r[1, 0] - r[0, 1]])
    return x if w < 0.01 or np.linalg.norm(achse) < 1e-6 else _rot(A._norm(achse), w * t) @ x


def _ruhig(m, n):
    """Dreht Knochen n in wenigen Bildern weit (über RUCK), verteilt sich das auf die Posen davor und danach, bis höchstens
    RUHIG Grad je Bild bleiben. Gehaltene Posen, Anfang und Ende bleiben, der Griff am Körper damit auch. Ober- und
    Unterarm behalten ihre Richtung und drehen nur um die eigene Achse."""
    P = m['poses']
    weg, bilder = _kette(m['seq']), [max(1, s[2]) for s in m['seq']]
    lage = {k: _m(P[k], n) for k in set(weg)}
    tempo = [_dreh(lage[a], lage[b]) / t for a, b, t in zip(weg, weg[1:], bilder)]
    if max(tempo) < RUCK:
        return {}
    frei = [i for i in range(1, len(weg) - 1) if tempo[i - 1] > 0.1 and tempo[i] > 0.1 and weg.count(weg[i]) == 1]
    richtung = {} if n.startswith('hand') else {k: _achse(P[k], n) for k in lage}
    neu = {}
    for _ in range(400):
        tempo = [_dreh(lage[a], lage[b]) / t for a, b, t in zip(weg, weg[1:], bilder)]
        if max(tempo) < RUHIG:
            break
        for i in frei:
            if max(tempo[max(0, i - 4):i + 4]) >= RUHIG:  # nur in der Nähe der schnellen Stelle
                neu[weg[i]] = lage[weg[i]] = _misch(lage[weg[i]], _misch(lage[weg[i - 1]], lage[weg[i + 1]], bilder[i - 1] / (
                    bilder[i - 1] + bilder[i])), 0.5)
                if richtung:
                    ist = _achse({**P[weg[i]], n: _angles(n, lage[weg[i]].tolist())}, n)
                    neu[weg[i]] = lage[weg[i]] = np.stack([A._mit(ist, richtung[weg[i]], e) for e in np.eye(3)], 1) @ lage[weg[i]]
    return neu


def glatt(m):
    p, geaendert = {k: dict(v) for k, v in m['poses'].items()}, False
    for sd in 'LR':
        for n in ('hand', 'forearm', 'upperarm', 'forearm'):  # der Unterarm zuletzt noch einmal, er folgt dem Oberarm
            schritte = (_seiten, _ruhig) if n == 'forearm' else (_ruhig,)
            for f in schritte:
                for k, lage in f({**m, 'poses': p}, sd if f is _seiten else n + sd).items():
                    p[k][n + sd], geaendert = _angles(n + sd, lage.tolist()), True
    return {**m, 'poses': continuous(p, m['seq'])} if geaendert else m
