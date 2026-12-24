"""Letzter Schliff der älteren Neubauten in bauen.py, wie ihn die neueren Muster am Modulende selbst setzen: Beine nicht um die
eigene Achse gerollt, Sohle am Boden, Bildausschnitt näher an der Figur, Ablauf ohne Halt an den Zwischenposen."""
import math

from ablauf_lib import ROOT0, dir_to
from bildausschnitt import bildausschnitt
from lib import _matrix, feet_on_floor, fk

SOHLE = 0.043              # Die Abläufe rechnen mit dem Sprunggelenk 8,8 cm über der Sohle, am Modell sind es 4,5 cm
DICHT = 6                  # ab mehr Posen läuft die Bewegung durch die Zwischenposen hindurch (render.py, "fluss")


def beine_gerade(m):
    """Beine mit gleichen Richtungen, aber ohne Rollung um die eigene Achse (sonst schiebt "sole" den Fuß seitwärts);
    nur wo eine Rollung über 25 Grad anliegt."""
    knochen = [b + sd for b in ('thigh', 'shin', 'foot') for sd in 'LR']
    if any(isinstance(q.get(e), dict) and q[e].get('at') in knochen for q in m['props'] for e in ('from', 'to')) or any(
            q.get('at') in knochen for q in m['props']):
        return                                           # Manschetten und Polster drehen mit dem Bein
    posen = {k: feet_on_floor(p, ROOT0, *m.get('knoechel', (0.088, 0.045))) for k, p in m['poses'].items()}
    if not any(abs(_matrix(b, p.get(b, 0.0))[2][0]) > math.sin(math.radians(25.0)) for p in posen.values() for b in knochen):
        return
    for k, p in posen.items():
        r = fk(p, ROOT0)
        m['poses'][k] = dict(p, **{b: dir_to(b, [r[b][1][i] - r[b][0][i] for i in range(3)]) for b in knochen})


def ohne_via(seq):
    """Zwischenposen eines Abschnitts als eigene kurze Abschnitte, zu denselben Zeiten wie bisher."""
    out = []
    for a, b, bilder, *via in seq:
        weg = [a, *(via[0] if via else []), b]
        k, bis = len(weg) - 1, [0]
        for i in range(1, k):                            # Bild, in dem die Zeitkurve t²(3 − 2t) die i-te Zwischenpose erreicht
            lo, hi = 0.0, 1.0
            for _ in range(40):
                t = (lo + hi) / 2
                lo, hi = (t, hi) if t * t * (3 - 2 * t) < i / k else (lo, t)
            bis.append(max(bis[-1], min(bilder, round(lo * bilder))))
        bis.append(bilder)
        punkte = [(a, 0)] + [(n, t) for i, (n, t) in enumerate(zip(weg, bis)) if 0 < i < k and bis[i - 1] < t < bilder] + [(b, bilder)]
        out += [[p, q, y - x] for (p, x), (q, y) in zip(punkte, punkte[1:])]
    return out


def standbild(m):
    """Bild, in dem der Körper am weitesten von der ersten Pose entfernt ist: Dort zeigt das Standbild die Übung am besten."""
    def lage(n):
        r = fk(m['poses'][n], ROOT0)
        return [v for b in sorted(r) for v in r[b][1]]
    start, bild, best = lage(m['seq'][0][0]), 0, (0.0, 0)
    for _, b, bilder, *_ in m['seq']:
        bild += bilder
        weite = round(math.dist(start, lage(b)), 3)
        if weite > best[0] + 0.02:                       # bei gleich weiten Posen die erste
            best = (weite, bild)
    return best[1]


def schleifen(m):
    """Neue Bewegung mit Sohle, Bildausschnitt, Fluss und Standbild."""
    m = {**m, 'poses': {k: dict(p) for k, p in m['poses'].items()}}
    beine_gerade(m)
    m['sole'] = SOHLE
    bildausschnitt(m)
    if len(m['poses']) > DICHT and not m.get('fluss'):
        rund = m['seq'][0][0] == m['seq'][-1][1]
        m['seq'] = ohne_via(m['seq'])
        m['standbild'] = min(standbild(m), sum(s[2] for s in m['seq']) - 1)
        m['fluss'] = 'rund' if rund else True            # rund: Der Clip läuft auch über den Schleifenpunkt hinweg weiter
    if not m.get('fluss'):
        m['fluss'] = 'kurz'                              # Halt an jeder Pose, aber jeder Knochen dreht auf dem kurzen Weg
    return m
