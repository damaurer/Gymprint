"""Messung einer Pose gegen die Soll-Beschreibung (docs/bewegungsablaeufe, Epic #1861).

Jede Bewegung, die nach einer Beschreibung gebaut ist, gibt in SOLL an, welche Punkte und Winkel ihre Posen laut
Beschreibung haben; bauen.py misst jede Pose mit fk nach und bricht ab, wenn ein Wert außerhalb der Toleranz liegt.
So bleibt die Animation an die Beschreibung gebunden und eine spätere Änderung kann sie nicht unbemerkt verlassen.

Maße wie in der Beschreibung: cm und Grad. Koordinaten der Welt: x nach links der Figur positiv, y nach vorn positiv
(Blickrichtung; intern ist vorn −y), z nach oben über dem Boden. Punkte:

  hueftL/R (Hüftgelenk), knieL/R, knoechelL/R (Sprunggelenk), zehenL/R (Ende des Fußknochens), schulterL/R,
  ellbogenL/R, handgelenkL/R, griffL/R (Griffmitte der Hand), becken (Mitte der Hüftgelenke), kopf (Ende des Kopfknochens, unter dem Helm)

Winkel (Beugung aus der Neutralstellung wie in der README der Beschreibungen):

  knieL/R, ellbogenL/R: Winkel zwischen den Knochen (0 = gestreckt)
  rumpf: Neigung Hüftgelenkmitte → Schultermitte gegen die Senkrechte, nach vorn positiv, zurück negativ
  abduktionL/R: Winkel des Oberschenkels aus der Sagittalebene des Beckens heraus (Ebene senkrecht zur Linie der
  Hüftgelenke), nach außen positiv; gilt im Stand, Sitz und Liegen
  beugungL/R: Oberschenkel gegen die Senkrechte in der Sagittalebene, nach vorn positiv (Hüftbeugung bei aufrechtem
  Rumpf)
  huefteL/R: Winkel zwischen Oberschenkel und Rumpflinie nach unten (Hüftbeugung in jeder Lage, ohne Richtung)
  knieabstand, fussabstand: Abstand der Kniegelenke bzw. Sprunggelenke in cm (Mitte zu Mitte)
  schenkel: Winkel zwischen den Oberschenkeln (Öffnung, z. B. Clamshell)
  becken_quer: Neigung der Linie der Hüftgelenke gegen die Waagerechte, rechts höher positiv
  schultern_quer: dasselbe für die Schultergelenke

Ein Sollwert ist eine Zahl oder für Punkte ein Tripel (x, y, z) mit None für „frei“; Toleranz je Eintrag
(Standard 2 cm bzw. 5 Grad).
"""
import math

from lib import fk

GRIP = 0.45  # wie render.py


def _w(v):
    """Interne Koordinaten (m, vorn = −y) → Beschreibung (cm, vorn = +y)."""
    return (v[0] * 100, -v[1] * 100, v[2] * 100)


def _sub(a, b):
    return [a[i] - b[i] for i in range(3)]


def _ang(a, b):
    la = math.sqrt(sum(x * x for x in a))
    lb = math.sqrt(sum(x * x for x in b))
    c = sum(a[i] * b[i] for i in range(3)) / (la * lb)
    return math.degrees(math.acos(max(-1.0, min(1.0, c))))


def punkte(pose, anchor):
    r = fk(pose, anchor)
    p = {}
    for s in 'LR':
        p['hueft' + s] = r['thigh' + s][0]
        p['knie' + s] = r['thigh' + s][1]
        p['knoechel' + s] = r['shin' + s][1]
        p['zehen' + s] = r['foot' + s][1]
        p['schulter' + s] = r['upperarm' + s][0]
        p['ellbogen' + s] = r['upperarm' + s][1]
        p['handgelenk' + s] = r['forearm' + s][1]
        h, t = r['hand' + s]
        p['griff' + s] = [h[i] + (t[i] - h[i]) * GRIP for i in range(3)]
    p['becken'] = [(p['hueftL'][i] + p['hueftR'][i]) / 2 for i in range(3)]
    p['kopf'] = r['head'][1]
    return {k: _w(v) for k, v in p.items()}, r


def winkel(pose, anchor):
    pt, r = punkte(pose, anchor)
    w = {}
    for s in 'LR':
        th = _sub(r['thigh' + s][1], r['thigh' + s][0])
        sh = _sub(r['shin' + s][1], r['shin' + s][0])
        ua = _sub(r['upperarm' + s][1], r['upperarm' + s][0])
        fa = _sub(r['forearm' + s][1], r['forearm' + s][0])
        w['knie' + s] = _ang(th, sh)
        w['ellbogen' + s] = _ang(ua, fa)
        out = 1 if s == 'L' else -1  # nach außen: links +x, rechts −x
        lt = math.sqrt(sum(x * x for x in th))
        lat = _sub(r['thighL'][0], r['thighR'][0])            # Querachse des Beckens (nach links)
        ll = math.sqrt(sum(x * x for x in lat))
        c = sum(th[i] * lat[i] for i in range(3)) / (lt * ll)
        w['abduktion' + s] = math.degrees(math.asin(max(-1.0, min(1.0, (1 if s == 'L' else -1) * c))))
        w['beugung' + s] = math.degrees(math.atan2(-th[1], -th[2]))
    w['schenkel'] = _ang(_sub(r['thighL'][1], r['thighL'][0]), _sub(r['thighR'][1], r['thighR'][0]))
    up = _sub([(r['upperarmL'][0][i] + r['upperarmR'][0][i]) / 2 for i in range(3)],
              [(r['thighL'][0][i] + r['thighR'][0][i]) / 2 for i in range(3)])
    for s in 'LR':  # Hüftbeugung gegen die Rumpflinie (in jeder Lage)
        w['huefte' + s] = _ang(_sub(r['thigh' + s][1], r['thigh' + s][0]), [-x for x in up])
    w['knieabstand'] = math.dist(pt['knieL'], pt['knieR'])            # cm, Mitte zu Mitte
    w['fussabstand'] = math.dist(pt['knoechelL'], pt['knoechelR'])     # cm, Sprunggelenk zu Sprunggelenk
    sm = [(pt['schulterL'][i] + pt['schulterR'][i]) / 2 for i in range(3)]
    hm = pt['becken']
    d = _sub(sm, hm)
    w['rumpf'] = math.copysign(math.degrees(math.atan2(math.sqrt(d[0] ** 2 + d[1] ** 2), d[2])), d[1] if abs(d[1]) > 1e-9 else 1)
    hl, hr = pt['hueftL'], pt['hueftR']
    w['becken_quer'] = math.degrees(math.atan2(hr[2] - hl[2], hl[0] - hr[0]))
    sl, sr = pt['schulterL'], pt['schulterR']
    w['schultern_quer'] = math.degrees(math.atan2(sr[2] - sl[2], sl[0] - sr[0]))
    return w, pt


def pruefe(mid, name, pose, anchor, soll):
    """Fehlerliste für eine Pose. soll: {schluessel: wert | (wert, toleranz)}; Punkte mit Tripel."""
    w, pt = winkel(pose, anchor)
    fehler = []
    for k, v in soll.items():
        tol = None
        if k in w and isinstance(v, (tuple, list)):  # Winkel mit eigener Toleranz: (wert, toleranz)
            v, tol = v
        if k in w:
            tol = 5.0 if tol is None else tol
            if abs(w[k] - v) > tol:
                fehler.append(f'{mid} {name}: {k} {w[k]:.1f}° statt {v}° (±{tol})')
        elif k in pt:
            if isinstance(v, dict):
                tol, v = v.get('tol', 2.0), v['xyz']
            else:
                tol = 2.0
            for i, axis in enumerate('xyz'):
                if v[i] is not None and abs(pt[k][i] - v[i]) > tol:
                    fehler.append(f'{mid} {name}: {k}.{axis} {pt[k][i]:.1f} cm statt {v[i]} cm (±{tol})')
        else:
            fehler.append(f'{mid} {name}: unbekannter Messwert {k}')
    return fehler


def bericht(pose, anchor, keys=None):
    """Messwerte einer Pose als Text (beim Bauen einer Bewegung)."""
    w, pt = winkel(pose, anchor)
    rows = [f'{k:14s} {v:6.1f}°' for k, v in w.items() if not keys or k in keys]
    rows += [f'{k:14s} x {v[0]:6.1f}  y {v[1]:6.1f}  z {v[2]:6.1f}' for k, v in pt.items() if not keys or k in keys]
    return '\n'.join(rows)
