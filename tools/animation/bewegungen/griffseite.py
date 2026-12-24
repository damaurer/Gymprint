"""Handflächen und Armdrehung nach der Griffart, einmal für alle Bewegungen eines Moduls (bauen.py).

Griffachse der Hand ist die Linie Zeigefinger–kleiner Finger. Liegt die Requisite schon richtig im Raum, bleibt sie, wo sie
ist: Die Hand dreht sich um ihre Längsachse an die Requisite, mit der Handfläche auf der Seite, die zur Griffart passt.
Requisiten, die starr mit der Hand gehen ({'at': 'handR', 'rest': …}), werden so umgerechnet, dass sie im Raum stehen bleiben.
Werte wie in armdrehung.py: 0 Untergriff, 90 Neutralgriff, 180 Obergriff; Paar = (Arm gestreckt, Arm gebeugt)."""
import re
from pathlib import Path

import numpy as np

import armdrehung as A
from ablauf_lib import ROOT0
from lib import _matrix, _skeleton, fk

DOCS = Path(__file__).resolve().parents[3] / 'docs' / 'bewegungsablaeufe'
def _klatschen(h, sg, t):
    """Arme seitlich über den Kopf: unten zum Körper, ab Schulterhöhe über vorn gedreht, oben zueinander."""
    hoch = np.degrees(np.arccos(np.clip(-h[2], -1, 1)))
    return A._um(h, sg * 180 * np.clip((hoch - 50) / 110, 0, 1), sg * np.cross(h, [0, 1.0, 0]))


def _flach(h, sg, t):
    """Flache Hand: Arme oben Handfläche nach vorn, am Boden nach unten (Handstand)."""
    return np.cross([1.0, 0, 0], h)


NEUTRAL, MITTE, LOCKER = 90, 60, 70     # Griffart ohne Angabe, gestreckter Arm, leere Hand
QUER = 0.5                  # so weit muss die Requisite quer zur Hand liegen, damit sie die Drehung vorgibt
# Übung ohne „a-“: Griffart, wenn die Beschreibung sie nicht mit einem Wort nennt oder sie wechselt (gestreckt, gebeugt)
FEST = {
    'arnold': (90, 0), 'arnold-shoulder-press': (90, 0), 'kettlebell-arnold-press': (90, 0),
    'seated-one-arm-cable-pulley-rows': (180, 90), 'kneeling-single-arm-high-pulley-row': (175, 90),
    'shotgun-row': (180, 5), 'ring-support-hold': 70, 'ring-push-up': (65, 90),
    'see-saw-press-alternating-side-press': (147, 92),
    'punches': (150, 70),
    'lateral-rows-on-cable-one-armed': 120,
}
# Übungen mit gestreckten Armen: Richtung der Handfläche aus Handrichtung h, Seite (rechts 1, links -1) und Anteil des Ablaufs
FLAECHE = {
    'around-the-worlds': lambda h, sg, t: np.array([0, 0, 1.0]),
    'iron-cross': lambda h, sg, t: -sg * np.cross(h, [0, 0, 1.0]),
    'cross-over-with-bands': lambda h, sg, t: -sg * np.cross(h, [0, 0, 1.0]),
    'kettlebell-pirate-ships': lambda h, sg, t: -np.cross(h, [1.0, 0, 0]),
    'claps-over-the-head': _klatschen,
    'handstand': _flach, 'handstand-hold': _flach,
    'wall-pushup': lambda h, sg, t: np.array([0, -1.0, 0]),
    'wall-balls': lambda h, sg, t: np.array([sg, 0, 0.0]),
    'clap-push-up': lambda h, sg, t: np.array([0, 0, -1.0]) if h[2] < 0.2 else np.array([sg, 0, 0.0]),
    'cable-iron-cross': lambda h, sg, t: sg * np.cross(h, [0, 1.0, 0]),
}
MUSTER = ('horizontal_pull', 'horizontal_press', 'vertical_press', 'shoulder_raise', 'mobility')
MODULE = tuple('ablauf_' + m for m in MUSTER) + ('ablauf_mobility2',)
BEREICH = (-20.0, 200.0)    # so weit dreht ein Arm aus dem Untergriff


def griffart(mid):
    """Griffart aus FEST oder der Beschreibung; None = keine Angabe (die Seite, die der Arm erreicht)."""
    slug = mid[2:]
    if slug in FEST:
        return FEST[slug]
    for m in MUSTER:
        f = DOCS / m / f'ex-{slug}.md'
        if f.exists():
            t = f.read_text(encoding='utf-8')
            worte = {w for w in ('Obergriff', 'Untergriff', 'Neutralgriff') if re.search(rf'\b{w}\b', re.sub(r'\[.*?\]\(.*?\)', '', t, flags=re.S))}
            if len(worte) == 1:
                return {'Obergriff': 180, 'Untergriff': 0, 'Neutralgriff': 90}[worte.pop()]
    return None


def _welt(e, p, r):
    """Weltlage eines Endes, auch wenn es starr mit einem Knochen geht."""
    if isinstance(e, dict) and 'rest' in e:
        k = _skeleton()[e['at']]
        h0 = np.array([k['m'][i][3] for i in range(3)])
        return np.array(_matrix(e['at'], p.get(e['at'], 0.0))) @ (np.array(e['rest']) - h0) + np.array(r[e['at']][0])
    if isinstance(e, dict):
        a = _welt(e['at'], p, r)
        return None if a is None else a + np.array(e.get('off', (0, 0, 0)))
    return A._ende(e, p, r)


def _achse(m, p, r, sd, fang=A.FANG):
    """(Abstand, Richtung) der gehaltenen Requisite oder None."""
    g, best = A.griffpunkt(r, sd), None
    for q in m['props']:
        if q['t'] == 'dumbbells' and sd in q.get('hand', 'LR'):
            d = {'x': (1.0, 0, 0), 'y': (0, 1.0, 0), 'z': (0, 0, 1.0)}[q.get('axis', 'x')]
            return np.array(d)
        if q['t'] != 'line' or q.get('frei') or not 0.009 <= q.get('r', 0.006) <= 0.045:
            continue
        a, b = _welt(q['from'], p, r), _welt(q['to'], p, r)
        if a is None or b is None or np.linalg.norm(b - a) < 0.004:
            continue
        lang = np.linalg.norm(b - a)
        d = (b - a) / lang
        t = float(np.clip((g - a) @ d, 0, lang))
        e = np.linalg.norm(g - a - t * d) + 0.25 * max(0.0, 0.04 - min(t, lang - t))
        if np.linalg.norm(g - a - t * d) < fang and (best is None or e < best[0] - 1e-4):
            best = e, d
    return best and best[1]


def _seite(ist, ziel, starr):
    """Je Pose eine der beiden Handseiten: nah an der Griffart, im Bereich des Arms und ohne Umgreifen unterwegs."""
    def kosten(x):
        return 3 * max(0.0, BEREICH[0] - x, x - BEREICH[1]) + abs(x - ziel)
    if starr:                                            # die Requisite geht mit der Hand: eine Seite für den ganzen Ablauf
        s = [sum(kosten(x[i]) for x in ist) for i in (0, 1)]
        i = 0 if s[0] <= s[1] else 1
        return [x[i] for x in ist]
    wege = [(kosten(x), [x]) for x in ist[0]]
    for paar in ist[1:]:
        wege = [min(((k + kosten(x) + 10 * max(0.0, abs(x - w[-1]) - 40), w + [x]) for k, w in wege), key=lambda q: q[0])
                for x in paar]
    return min(wege, key=lambda q: q[0])[1]


def _beugeseite(namen, dirs, beug):
    """Beugeseite des Oberarms je Pose; fast gestreckt: stetig zwischen den gebeugten Posen davor und danach."""
    grenze = min(15.0, max(8.0, 0.7 * max(beug.values())))
    da = [i for i, n in enumerate(namen) if beug[n] > grenze]
    if not da:
        return None
    out = {}
    for i, n in enumerate(namen):
        def von(j):
            u, f = dirs[namen[j]][:2]
            return A._mit(u, dirs[n][0], A._norm(f - (f @ u) * u))
        a, b = max((j for j in da if j <= i), default=None), min((j for j in da if j >= i), default=None)
        if a is None or b is None or a == b:
            out[n] = von(b if a is None else a)
        else:
            va = von(a)
            out[n] = A._um(dirs[n][0], A._winkel(va, von(b), dirs[n][0]) * (i - a) / (b - a), va)
    return out


def _um_kreis(x):
    """Winkel in den Bereich -70 bis 290."""
    return (x + 70) % 360 - 70


def _griffachse(sd):
    """Ruhelage der Hand: Kopf, Längsachse und Griffachse."""
    k = _skeleton()['hand' + sd]
    h0 = np.array([k['m'][i][3] for i in range(3)])
    u = A._norm(np.array(k['tail']) - h0)
    n = A._norm(A.VORN - (A.VORN @ u) * u)
    return h0, u, np.cross(u, n)


def _starr(e, sd):
    return isinstance(e, dict) and 'rest' in e and e['at'] == 'hand' + sd


def _um_matrix(achse, grad):
    return np.stack([A._um(achse, grad, e) for e in np.eye(3)], 1)


def richten(mid, m):
    """Neue Bewegung mit gerichteten Armen und ein Bericht je Hand: {Seite: ([(Pose, Beugung, Winkel)], Streuung)}."""
    art, palm = griffart(mid), FLAECHE.get(mid[2:])
    namen = A._reihe(m)
    neu = {n: dict(p) for n, p in m['poses'].items()}
    props, bericht = [dict(q) for q in m['props']], {}
    for sd in 'LR':
        sg = 1 if sd == 'R' else -1
        R, dirs, _, beug = A._ellbogen(m, sd, namen)
        vorn = _beugeseite(namen, dirs, beug)
        fest = [q for q in props if q['t'] == 'line' and _starr(q['from'], sd) and _starr(q['to'], sd)]
        for q in props:                                  # Gurt vom Anker zur Hand: die Faust liegt um den Griff, nicht darum
            if q['t'] == 'line' and (isinstance(q['from'], list) and _starr(q['to'], sd)):
                q['frei'] = True
            if q['t'] == 'line' and q['to'] == 'hand' + sd and str(q['from']).startswith('p:') and q.get('r', 0) >= 0.012:
                q.setdefault('ueber', 0.06)              # Seilende steht aus der Faust heraus
        seil = any(q['t'] == 'line' and (q.get('frei') or q.get('r', 0.006) < 0.009) and
                   any(_starr(e, sd) or e == 'hand' + sd for e in (q['from'], q['to'])) for q in props)
        einhand = any(q['t'] == 'handle' and q.get('hand') == sd for q in props)
        kugel = next((q[e] for q in props if q['t'] == 'line' and fest for e, o in (('from', 'to'), ('to', 'from'))
                      if _starr(q[o], sd) and isinstance(q[e], str) and q[e].startswith('p:KB')), None)
        folgt = einhand or bool(fest) and (seil or kugel is not None or isinstance(art, tuple))
        halt = {n: None if folgt else _achse(m, m['poses'][n], R[n], sd) for n in namen}
        leer = not folgt and all(d is None for d in halt.values())
        frei = {}                                        # leere Hand: Vorgabe, flach im Stütz oder so, wie sie war
        if leer and mid[2:] not in FEST:
            for n in namen:
                f, h = dirs[n][1:]
                if palm is None:
                    stuetz = STUETZ.search(mid) and abs(h[2]) < 0.75 and f[2] < -0.3
                    frei[n] = np.array([0, 0, -1.0]) if stuetz else handflaeche(m['poses'][n], sd)
        if palm is not None and vorn is not None:
            frei = {n: palm(dirs[n][2], sg, namen.index(n) / len(namen)) for n in namen}
        if vorn is None:             # gestreckter Arm: Beugeseite aus der Handfläche
            vorn, davor = {}, None
            for n in namen:
                u, f, h = dirs[n]
                d, p = halt[n], frei.get(n) if palm is None else palm(h, sg, namen.index(n) / len(namen))
                if p is None:                            # ohne Vorgabe: zur Körpermitte und nach vorn
                    p = np.array([sg, -0.6, 0.0]) if davor is None else davor
                if d is not None and np.linalg.norm(np.cross(h, d)) > QUER:
                    c = A._norm(np.cross(h, d))
                    p = c if c @ p >= 0 else -c
                davor = p
                vorn[n] = A._mit(h, u, A._um(h, sg * MITTE, A._norm(p - (p @ h) * h)))
        mx, mn = max(beug.values()), min(beug.values())
        lo, hi = art if isinstance(art, tuple) else (NEUTRAL if art is None or folgt and mid[2:] not in FEST else art,) * 2
        lage, soll, ist = {}, {}, {}
        for n in namen:
            u, f, h = dirs[n]
            vf = A._mit(u, f, vorn[n])
            lage[n] = vf, A._mit(f, h, vf)
            soll[n] = MITTE if palm is not None and not frei else lo + (hi - lo) * (beug[n] - mn) / max(1e-6, mx - mn)
            if n in frei:
                p = frei[n]
                soll[n] = _um_kreis(-sg * A._winkel(lage[n][1], p - (p @ h) * h, h))
            d = halt[n]
            if kugel is not None and not isinstance(art, tuple):                        # die Kugel liegt auf dem Handrücken
                b = _welt(kugel, m['poses'][n], R[n]) - A.griffpunkt(R[n], sd)
                quer = b - (b @ h) * h
                if np.linalg.norm(quer) > 0.4 * np.linalg.norm(b):
                    soll[n] = _um_kreis(-sg * A._winkel(lage[n][1], -quer, h))
            elif d is not None and np.linalg.norm(np.cross(h, d)) > QUER:
                ist[n] = [_um_kreis(-sg * A._winkel(lage[n][1], z * np.cross(h, d), h)) for z in (1, -1)]
        wahl = dict(soll) if folgt or frei or not ist else {}
        if ist and not folgt and not frei:
            da = [n for n in namen if n in ist]
            wahl = dict(zip(da, _seite([ist[n] for n in da], np.mean([lo, hi]), bool(fest) or mid[2:] in STARR)))
            weit = [n for n in da if BEREICH[0] - 25 < wahl[n] < BEREICH[1]]
            if weit and not fest and mid[2:] not in STARR:                        # so weit dreht kein Arm: Seil fast längs der Hand
                wahl, da = {n: wahl[n] for n in weit}, weit
            for k, n in enumerate(namen):                # Requisite längs der Hand: wie die nächste Pose; leere Hand: locker
                if n not in wahl:
                    wahl[n] = wahl[min(da, key=lambda q: abs(namen.index(q) - k))] if _achse(m, m['poses'][n], R[n], sd, 0.12) is not None else LOCKER
        w = np.degrees(np.unwrap(np.radians([wahl[n] for n in namen]))) 
        h0, ur, qr = _griffachse(sd)
        rest = []
        for n, x in zip(namen, w):
            u, f, h = dirs[n]
            neu[n]['upperarm' + sd] = A._lage('upperarm' + sd, u, vorn[n])
            neu[n]['forearm' + sd] = A._lage('forearm' + sd, f, A._um(f, -sg * x / 2, lage[n][0]))
            neu[n]['hand' + sd] = A._lage('hand' + sd, h, A._um(h, -sg * x, lage[n][1]))
            alt = np.array(_matrix('hand' + sd, m['poses'][n].get('hand' + sd, 0.0)))
            rest.append(np.array(_matrix('hand' + sd, neu[n]['hand' + sd])).T @ alt)
        if kugel is not None and isinstance(art, tuple):  # die Kugel geht mit: Sie liegt auf dem Handrücken
            for n in namen:
                h, g = dirs[n][2], A.griffpunkt(R[n], sd)
                b = _welt(kugel, m['poses'][n], R[n]) - g
                b = g + (b @ h) * h - np.linalg.norm(b - (b @ h) * h) * handflaeche(neu[n], sd)
                neu[n].update({kugel[2:] + c: round(float(v), 4) for c, v in zip('xyz', b)})
        streu = 0.0
        if fest:
            if folgt:                                    # Griff an die Griffachse legen, er dreht mit der Hand
                g = h0 + 0.45 * (np.array(_skeleton()['hand' + sd]['tail']) - h0)
                q = min(fest, key=lambda q: np.linalg.norm((np.array(q['from']['rest']) + np.array(q['to']['rest'])) / 2 - g))
                a = np.array(q['to']['rest']) - np.array(q['from']['rest'])
                x = A._winkel(a, qr, ur)
                D = _um_matrix(ur, (x + 90) % 180 - 90)
            else:                                        # Hantel bleibt im Raum, wo sie war
                D = next((x for n, x in zip(namen, rest) if n in ist), rest[0])
                streu = max(np.degrees(np.arccos(np.clip((np.trace(D.T @ x) - 1) / 2, -1, 1)))
                            for n, x in zip(namen, rest) if n in ist or not ist)
            for q in props:
                for e in ('from', 'to'):
                    if q['t'] == 'line' and _starr(q[e], sd):
                        q[e] = dict(q[e], rest=[round(float(v), 4) for v in h0 + D @ (np.array(q[e]['rest']) - h0)])
        bericht[sd] = [(n, round(beug[n]), round(float(x))) for n, x in zip(namen, w)], round(float(streu), 1)
    out = {**m, 'poses': neu, 'props': props}
    if mid[2:] in FAUST:
        out['poses'] = {n: {**p, 'faustL': 1.0, 'faustR': 1.0} for n, p in neu.items()}
    if mid[2:] in WECHSEL:
        out['griffwechsel'] = True
    return (ringe_haengen(out) if mid == 'a-ring-row' else out), bericht


# Stütz auf flachen Händen (Boden, Bank, Kasten): Handfläche nach unten
STUETZ = re.compile(r'push-?up|dips|handstand|hspu|frog|planche|press-up|wall-walk|a-tgu|get-up')
FAUST = {'punches'}           # leere, geschlossene Fäuste
STARR = {'circus-bell'}      # Requisite dreht unterwegs stark: die Hand bleibt trotzdem auf ihrer Seite
# Die Requisite dreht sich in der Hand, die Hände greifen unterwegs um (haende.py)
WECHSEL = {'kneeling-high-pulley-row'}
# Arme und Hände sind schon beim Bauen gerichtet (halo.py)
EIGEN = {'kettlebell-halo', 'kettlebell-halo-with-overhead-extension'}


def ringe_haengen(m, r=0.104, teile=32):
    """Turnringe beim Rudern: Der Ring hängt vom Griff aus zum Anker hin am Gurt (geraete.turnringe legt ihn um das
    Handgelenk, wie beim Stütz). Ringpunkte und Gurtende werden Pose-Punkte."""
    neu, props = {n: dict(p) for n, p in m['poses'].items()}, []
    for q in m['props']:
        sd = next((s for s in 'LR' if q['t'] == 'line' and _starr(q['to'], s)), None)
        if sd is None:
            props.append(q)
        elif isinstance(q['from'], list):
            anker = np.array(q['from'])
            for n, p in neu.items():
                k = fk(p, ROOT0)
                g = A.griffpunkt(k, sd)
                s = A._norm(anker - g)
                a = np.array(_matrix('hand' + sd, p['hand' + sd])) @ _griffachse(sd)[2]
                a = A._norm(a - (a @ s) * s)
                for i in range(teile):
                    w = 2 * np.pi * i / teile
                    p.update({f'RI{sd}{i}{c}': round(float(v), 4)
                              for c, v in zip('xyz', g + r * ((1 - np.cos(w)) * s + np.sin(w) * a))})
            holz = next(x for x in m['props'] if x['t'] == 'line' and _starr(x['from'], sd))
            props += [dict(holz, **{'from': f'p:RI{sd}{i}', 'to': f'p:RI{sd}{(i + 1) % teile}'}) for i in range(teile)]
            props.append(dict(q, to=f'p:RI{sd}{teile // 2}'))
    return {**m, 'poses': neu, 'props': props}


def _stuetzarm(alt, p, anker, sd):
    """Flache Stützhand mit der Handfläche nach unten, Beugeseite des Oberarms zum Ellbogen; alt = Pose vor der Korrektur."""
    def richtungen(q):
        k = fk(q, anker)
        return [A._norm(np.array(k[b + sd][1]) - np.array(k[b + sd][0])) for b in ('upperarm', 'forearm', 'hand')]
    u, f, h = richtungen(p)
    vorn = f - (f @ u) * u
    if np.linalg.norm(vorn) < 0.2:                       # fast gestreckt: Beugeseite wie vor der Korrektur
        k = A._ruhe('upperarm' + sd)
        v = np.array(_matrix('upperarm' + sd, alt.get('upperarm' + sd, 0.0))) @ (A.VORN - (A.VORN @ k) * k)
        vorn = A._mit(richtungen(alt)[0], u, A._norm(v))
    vf = A._mit(u, f, A._norm(vorn))
    vh = A._mit(f, h, vf)
    unten = np.array([0, 0, -1.0]) + h[2] * h
    if np.linalg.norm(unten) < 0.3:
        return p
    x = A._winkel(vh, unten, h)
    return {**p, 'upperarm' + sd: A._lage('upperarm' + sd, u, vorn), 'forearm' + sd: A._lage('forearm' + sd, f, A._um(f, x / 2, vf)),
            'hand' + sd: A._lage('hand' + sd, h, unten)}


def boden(m, fix, mid):
    """Bodenkorrektur, die eine Hand am Griff in Ruhe lässt (die Faust liegt auf der Hantel, nicht flach auf dem Boden)
    und eine flache Stützhand mit der Handfläche nach unten legt."""
    def neu(p):
        q, k = fix(p), fk(p, m.get('anchor') or ROOT0)
        for sd in 'LR':
            if _achse(m, p, k, sd) is not None and A.griffpunkt(k, sd)[2] > 0.015:
                q = {**q, **{b + sd: p[b + sd] for b in ('upperarm', 'forearm', 'hand') if b + sd in p}}
            elif STUETZ.search(mid) and any(q.get(b + sd) != p.get(b + sd) for b in ('upperarm', 'forearm', 'hand')):
                q = _stuetzarm(p, q, m.get('anchor') or ROOT0, sd)
        return q
    return neu


def handflaeche(p, sd):
    """Richtung der Handfläche im Raum."""
    k = _skeleton()['hand' + sd]
    u = np.array(k['tail']) - np.array([k['m'][i][3] for i in range(3)])
    u /= np.linalg.norm(u)
    n = A.VORN - (A.VORN @ u) * u
    return np.array(_matrix('hand' + sd, p.get('hand' + sd, 0.0))) @ (n / np.linalg.norm(n))
