"""Drehung der Arme um ihre Längsachse: Ober- und Unterarm und Hand liegen anatomisch richtig zum Ellbogen.

`dir_to` richtet einen Knochen nur aus (kürzeste Drehung aus der Ruhelage). Zeigt der Arm nach oben, ist die Drehung um die
eigene Achse dabei beliebig: Der Bizeps liegt auf der falschen Seite, und von Bild zu Bild dreht sich die Hand weg.
`arme_drehen` behält alle Richtungen und legt nur die Drehung fest:
  Oberarm   die Beugeseite (Bizeps) zeigt dorthin, wohin der Ellbogen beugt,
  Hand      griff = 0 Untergriff, 90 Neutralgriff, 180 Obergriff (Pronation: Aus dem Untergriff dreht die Handfläche zur
            Körpermitte, nie nach außen); hält die Hand eine Stange, Hantel oder ein Seil, liegt sie genau an deren Achse
            (die Seite mit dem kleineren Abstand zu griff),
  Unterarm  halb zwischen beiden."""
import math

import numpy as np

from ablauf_lib import ROOT0
from lib import _angles, _skeleton, fk

FANG = 0.035                # so nah am Griffpunkt liegt eine gehaltene Requisite (wie haende.py, etwas weiter)
VORN = np.array([0.0, -1.0, 0.0])       # Beugeseite und Handfläche in Ruhe


def _norm(v):
    return v / np.linalg.norm(v)


def _um(achse, grad, v):
    a, w = _norm(achse), math.radians(grad)
    return v * math.cos(w) + np.cross(a, v) * math.sin(w) + a * (a @ v) * (1 - math.cos(w))


def _mit(a, b, v):
    """v mitgedreht, wenn a auf kürzestem Weg nach b schwenkt (Einheitsvektoren)."""
    x = np.cross(a, b)
    s = np.linalg.norm(x)
    return v if s < 1e-9 else _um(x, math.degrees(math.atan2(s, a @ b)), v)


def _winkel(a, b, achse):
    a, b = a - (a @ achse) * achse, b - (b @ achse) * achse
    return math.degrees(math.atan2(np.cross(a, b) @ achse, a @ b))


def _ruhe(n):
    k = _skeleton()[n]
    return _norm(np.array(k['tail']) - np.array([k['m'][i][3] for i in range(3)]))


def _lage(n, d, vorn):
    """Winkel für Knochen n mit Richtung d und Beugeseite vorn."""
    def rahmen(u, v):
        v = _norm(v - (v @ u) * u)
        return np.stack([u, v, np.cross(u, v)], 1)
    return _angles(n, (rahmen(d, vorn) @ rahmen(_ruhe(n), VORN).T).tolist())


def griffpunkt(r, sd):
    a, b = (np.array(x) for x in r['hand' + sd][:2])
    return a + 0.45 * (b - a)


def _ende(e, p, r):
    if isinstance(e, dict):
        if 'rest' in e or e['at'] in ('hands',):
            return None                                  # hängt selbst an der Hand
        a = _ende(e['at'], p, r)
        return None if a is None else a + np.array(e.get('off', (0, 0, 0)))
    if isinstance(e, str):
        if e.startswith('p:'):
            return np.array([p.get(e[2:] + c, 0.0) for c in 'xyz'])
        return griffpunkt(r, e[-1]) if e in ('handL', 'handR') else None
    return np.array(e, dtype=float)


def _achse(m, p, r, sd):
    """Richtung der Requisite, die die Hand hält, oder None."""
    g, best = griffpunkt(r, sd), None
    for q in m['props']:
        if q['t'] != 'line' or q.get('frei') or not 0.009 <= q.get('r', 0.006) <= 0.045:
            continue
        a, b = _ende(q['from'], p, r), _ende(q['to'], p, r)
        if a is None or b is None or np.linalg.norm(b - a) < 0.004:
            continue
        lang = np.linalg.norm(b - a)
        d = (b - a) / lang
        t = float(np.clip((g - a) @ d, 0, lang))
        e = np.linalg.norm(g - a - t * d)
        if e < FANG and (best is None or e + 0.25 * max(0.0, 0.04 - min(t, lang - t)) < best[0] - 1e-4):
            best = e + 0.25 * max(0.0, 0.04 - min(t, lang - t)), d
    return best and best[1]


def _reihe(m):
    """Posen in der Reihenfolge des Ablaufs."""
    out = [m['seq'][0][0]]
    for s in m['seq']:
        out += [n for n in (s[1],) if n not in out]
    return out + [n for n in m['poses'] if n not in out]


def _ellbogen(m, sd, namen):
    """Je Pose: Richtungen von Ober-, Unterarm und Hand, Beugeseite des Oberarms, Beugung in Grad."""
    R = {n: fk(m['poses'][n], ROOT0) for n in namen}
    dirs = {n: [_norm(np.array(R[n][b + sd][1]) - np.array(R[n][b + sd][0])) for b in ('upperarm', 'forearm', 'hand')]
            for n in namen}
    beug = {n: math.degrees(math.acos(max(-1.0, min(1.0, d[0] @ d[1])))) for n, d in dirs.items()}
    gebeugt = [i for i, n in enumerate(namen) if beug[n] > 15.0]
    vorn = {}
    for i, n in enumerate(namen):                        # fast gestreckt: Beugeseite der nächsten gebeugten Pose
        if not gebeugt:
            return R, dirs, None, beug
        k = namen[min(gebeugt, key=lambda j: abs(j - i))]
        u, f = dirs[k][:2]
        vorn[n] = _mit(u, dirs[n][0], _norm(f - (f @ u) * u))
    return R, dirs, vorn, beug


def arme_drehen(m, griff, seiten='LR'):
    """griff: Grad oder (gestreckt, gebeugt); siehe oben."""
    namen = _reihe(m)
    lo, hi = griff if isinstance(griff, tuple) else (griff, griff)
    neu = {n: dict(p) for n, p in m['poses'].items()}
    for sd in seiten:
        R, dirs, vorn, beug = _ellbogen(m, sd, namen)
        if vorn is None:
            continue
        sg = 1 if sd == 'R' else -1
        mx, mn = max(beug.values()), min(beug.values())
        soll, ist = {}, {}
        for n in namen:
            u, f, h = dirs[n]
            soll[n] = -(lo + (hi - lo) * (beug[n] - mn) / max(1e-6, mx - mn))     # Pronation dreht um −Armachse
            v = _mit(f, h, _mit(u, f, vorn[n]))
            d = _achse(m, m['poses'][n], R[n], sd)
            quer = 0.0 if d is None else np.linalg.norm(np.cross(h, d))
            ist[n] = [((sg * _winkel(v, sg * z * np.cross(h, d), h) - soll[n] + 180) % 360 - 180) if quer > 0.2 else None
                      for z in (1, -1)]
        # Eine Seite für den ganzen Ablauf, sonst greift die Hand unterwegs um
        s = [sum(abs(x[i]) for x in ist.values() if x[i] is not None) for i in (0, 1)]
        i = 0 if s[0] <= s[1] else 1
        for n in namen:
            u, f, h = dirs[n]
            w = soll[n] + (ist[n][i] or 0.0)
            vf = _mit(u, f, vorn[n])
            vh = _mit(f, h, vf)
            neu[n]['upperarm' + sd] = _lage('upperarm' + sd, u, vorn[n])
            neu[n]['forearm' + sd] = _lage('forearm' + sd, f, _um(f, sg * w / 2, vf))
            neu[n]['hand' + sd] = _lage('hand' + sd, h, _um(h, sg * w, vh))
    m['poses'] = neu


def sz_griff(m, gx, pt='BB'):
    """SZ-Stange im Obergriff: Die Kröpfung liegt in der Ebene quer zu den Händen und dreht mit ihnen; die Hände (±gx)
    liegen auf der Schräge, Daumenseite zum Handrücken hin. Ersetzt die festen Versätze von geraete.sz_stange durch Pose-Punkte."""
    knick = ((0.08, 0.0), (0.15, 0.06), (0.28, 0.0))
    innen = gx < 0.15
    (a, qa), (b, qb) = knick[:2] if innen else knick[1:]
    c = qa + (gx - a) / (b - a) * (qb - qa)
    punkte = {}

    def punkt(e):
        if not (isinstance(e, dict) and e.get('at') == 'p:' + pt):
            return e
        key = (round(e['off'][0], 4), round(e['off'][1], 4))
        return 'p:' + punkte.setdefault(key, f'{pt}{len(punkte)}')
    m['props'] = [dict(q, **{'from': punkt(q['from']), 'to': punkt(q['to'])}) if q['t'] == 'line' else q for q in m['props']]
    namen = _reihe(m)
    R, dirs, vorn, _ = _ellbogen(m, 'R', namen)
    for n in namen:
        u, f, h = dirs[n]
        beuge = _mit(f, h, _mit(u, f, vorn[n]))
        t = -np.array([0.0, beuge[1], beuge[2]])         # Handfläche im Obergriff
        t = t - (t @ h) * h
        t = _norm(np.array([0.0, t[1], t[2]])) * (1 if innen else -1)
        p = m['poses'][n] = dict(m['poses'][n])
        for (x, q), k in punkte.items():
            for i, ax in enumerate('xyz'):
                p[k + ax] = round(p[pt + ax] + (x if i == 0 else 0.0) + (q - c) * float(t[i]), 4)


def _arm(p, sd, w, aus):
    """Zwei Knochen von der Schulter zum Handgelenk w, Ellbogen Richtung aus: (Ober-, Unterarmrichtung, Beugeseite)."""
    r = fk(p, ROOT0)
    S, E, W = (np.array(r[b + sd][0]) for b in ('upperarm', 'forearm', 'hand'))
    a, b = np.linalg.norm(E - S), np.linalg.norm(W - E)
    c = min(np.linalg.norm(w - S), a + b - 1e-5)
    ax = _norm(w - S)
    x = (a * a - b * b + c * c) / (2 * c)
    v = _norm(aus - (aus @ ax) * ax)
    e = S + x * ax + math.sqrt(max(0.0, a * a - x * x)) * v
    return _norm(e - S), _norm(S + c * ax - e), -v


def unter_scheibe(p, griff, kopf, pre='DB', breit=0.11, zurueck=0.05):
    """Beide Hände von unten an der oberen Scheibe einer senkrechten Kurzhantel (Griffhälfte griff, Kopflänge kopf, Meter):
    Handflächen nach oben, Finger hinter dem Griff übereinander, Daumen davor. Die Ellbogen behalten ihre Beugung; die Hantel
    (Pose-Punkte pre + A bis D) hängt an den Händen."""
    r = fk(p, ROOT0)
    S, E, W = (np.array([r[b + 'R'][0], r[b + 'L'][0]]).mean(0) for b in ('upperarm', 'forearm', 'hand'))
    Sr, Wr = np.array(r['upperarmR'][0]), np.array(r['handR'][0])
    dx = -breit - Sr[0]                                  # gleicher Abstand Schulter–Handgelenk, Handgelenke bei ±breit
    d = W - S
    d[0] = 0.0
    w = S + _norm(d) * math.sqrt(np.linalg.norm(Wr - Sr) ** 2 - dx * dx)
    out = dict(p)
    hoch, h = np.array([0.0, 0.0, 1.0]), {}
    for sd, sx in (('L', 1), ('R', -1)):
        ziel = w + np.array([sx * breit, 0.0, 0.0])
        aus = np.array(r['forearm' + sd][0]) - (np.array(r['upperarm' + sd][0]) + ziel) / 2
        u, f, vorn = _arm(p, sd, ziel, aus)
        if u @ f > 0.9:                                  # fast gestreckt: Ellbogen beugt nach hinten, nicht zur Seite
            vorn = _norm(np.array([0.0, 1.0, 0.0]) - u[1] * u)
        h = _norm(np.array([-sx * (breit - 0.045), zurueck, -0.012 if sd == 'L' else 0.0]))    # links liegt unter rechts
        vf = _mit(u, f, vorn)
        flach = _norm(hoch - (hoch @ h) * h)
        # Rest der Drehung bei gestrecktem Handgelenk, immer als Pronation (−60 bis 300), sonst springt er um
        dreh = sx * ((sx * _winkel(vf, _mit(h, f, flach), f) + 60) % 360 - 60)
        out['upperarm' + sd] = _lage('upperarm' + sd, u, vorn)
        out['forearm' + sd] = _lage('forearm' + sd, f, _um(f, dreh * 0.6, vf))
        out['hand' + sd] = _lage('hand' + sd, h, flach)
    q = fk(out, ROOT0)
    g = griffpunkt(q, 'R')
    c = [0.0, float(q['handR'][0][1]) + zurueck, float(g[2]) + 0.022 - griff]
    for k, z in (('A', griff), ('B', -griff), ('C', griff + kopf), ('D', -griff - kopf)):
        out.update({pre + k + 'x': 0.0, pre + k + 'y': round(c[1], 4), pre + k + 'z': round(c[2] + z, 4)})
    return out
