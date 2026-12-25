"""Handflächen und Armdrehung der älteren Neubauten (hinge, core, carry, squat und weitere), einmal für alle Bewegungen
eines Moduls als letzter Schritt in bauen.py. Alle Knochenrichtungen, Griffpunkte und Requisiten bleiben, nur die Drehung von
Ober-, Unterarm und Hand um die eigene Längsachse wird neu gesetzt:
  Hand am Gerät   Griffachse (Zeige- zu kleinem Finger) längs der Requisite, Handfläche auf der Seite der Griffart,
                  für den ganzen Ablauf dieselbe Seite,
  Hand am Körper, am Boden, an Ball oder Gerätefläche   Handfläche zur berührten Fläche,
  freie Hand      Handfläche zur Körpermitte,
  Oberarm         Beugeseite dorthin, wohin der Ellbogen beugt; bei fast gestrecktem Arm passend zur Hand,
  Unterarm        halb zwischen beiden.
Winkel wie in armdrehung.py: 0 Untergriff, 90 Neutralgriff, 180 Obergriff."""
import re

import numpy as np

import armdrehung as A
import griffseite as G
from lib import _matrix, _skeleton, fk

DOCS = G.DOCS
MUSTER = ('hip_abduction', 'hip_adduction', 'knee_extension', 'knee_flexion', 'calf_raise', 'chest_fly', 'carry', 'anti_extension',
          'anti_rotation', 'lunge', 'sprint', 'rotation', 'cardio', 'jump', 'olympic_lift', 'squat', 'core_flexion', 'hinge')
MODULE = tuple('ablauf_' + {'olympic_lift': 'olympic'}.get(m, m) for m in MUSTER) + ('ablauf_core_flexion2',)

KREUZ = {'L': 0, 'R': 180}                               # Kreuzgriff: rechte Hand Obergriff, linke Untergriff
# Griffart (Übung ohne „a-“), wo die Beschreibung sie nicht mit einem Wort nennt; je Hand als {'L': …, 'R': …}
GRIFF = {
    'axle-deadlift': KREUZ, 'deadlifts': KREUZ,
    'kettlebell-farmers-walk': 90,
}
# Handfläche freier Hände in Körperrichtungen (links, vorn, oben) statt zur Körpermitte; rechte Hand, links gespiegelt
FREI = {}
# Arme schwingen frei mit: Berührungen mit Körper und Gerät zählen nicht, nur Boden und Ball
SCHWUNG = re.compile(r'jog|running|run-|walk|treadmill|sprint|stair|skat|skip|march|bound|hop|leap|jump|knees|bronco|claw|cone|kick|shrimp')
FAUST = re.compile(r'bag-training|bag-thrust|punch')   # geschlossene, leere Fäuste
WECHSEL = {'man-maker', 'devil-press'}                   # die Hantel dreht sich unterwegs in der Hand um (haende.py, griffwechsel)
# Hände, die neben dem Griff schweben: an den nächsten Griff legen
GREIFT = {'legpress', 'leg-presses-narrow', 'leg-presses-wide', 'narrow-stance-leg-press', 'single-leg-leg-press',
          'single-leg-side-glute-press', 'leg-press-calf-raise', 'leg-press-toe-press', 'calf-press-on-the-leg-press-machine',
          'seated-calf', 'sitting-calf-raises', 'glute-kickback-machine', 'recumbent-bike', 'step-mill', 'yoke-walk',
          'band-hip-adductions', 'bw-calfraise', 'calf-raise-on-a-dumbbell', 'calf-raises-leg', 'calf-raises-one-legged'}
# senkrechte Hantel zwischen beiden Händen am oberen Kopf: Höhe der Griffmitte über dessen Unterkante, Richtung der Hand
WIEGE = {'goblet': (0.0, (-0.1, -0.25, 1.0)), 'plie-dumbbell-squat': None,
         'vertical-swing': None}                         # None: Finger unter dem Kopf um den Griff gekrümmt
LOSE = set()                                             # Übungen, deren Gurte die Hand nicht umschließt (Schlaufe)
NENN = {0: 15.0, 90: 80.0, 180: 150.0}                   # Drehung des Unterarms bei gestrecktem Arm
BEREICH = (-20.0, 200.0)                                 # so weit dreht ein Arm aus dem Untergriff
QUER = 0.4                                               # so weit liegt eine Requisite quer zur Hand, die die Drehung vorgibt
KOPF, NAH = 0.17, 0.065
KAPSELN = (('root', 'spine', 0.12), ('spine', 'chest', 0.12), ('chest', 'upperchest', 0.13))


def griffart(mid, sd):
    slug = mid[2:]
    if slug in GRIFF:
        g = GRIFF[slug]
        return g[sd] if isinstance(g, dict) else g
    for m in MUSTER:
        f = DOCS / m / f'ex-{slug}.md'
        if f.exists():
            t = re.sub(r'\[.*?\]\(.*?\)', '', f.read_text(encoding='utf-8'), flags=re.S)
            worte = {w for w in ('Obergriff', 'Untergriff', 'Neutralgriff') if re.search(rf'\b{w}\b', t)}
            if len(worte) == 1:
                return {'Obergriff': 180, 'Untergriff': 0, 'Neutralgriff': 90}[worte.pop()]
    return None


def reihe(m):
    """Posen in der Reihenfolge des Ablaufs, Zwischenposen eingeschlossen."""
    out = [m['seq'][0][0]]
    for s in m['seq']:
        out += [n for n in [*(s[3] if len(s) > 3 else []), s[1]] if n not in out]
    return out + [n for n in m['poses'] if n not in out]


def zeiten(m):
    """Bild, in dem eine Pose zum ersten Mal erreicht ist."""
    out, t = {n: 1e9 for n in m['poses']}, 0
    out[m['seq'][0][0]] = 0
    for _, b, bilder, *via in m['seq']:
        via = via[0] if via else []
        for i, n in enumerate(via, 1):
            out[n] = min(out[n], t + bilder * i / (len(via) + 1))
        t += bilder
        out[b] = min(out[b], t)
    return out


def _weich(x, a, b):
    t = float(np.clip((x - a) / (b - a), 0, 1))
    return t * t * (3 - 2 * t)


def _quer(v, h):
    return v - (v @ h) * h


def rumpf(r):
    """Richtungen nach links, vorn und oben im Rahmen des Oberkörpers."""
    p = {n: (np.array(a), np.array(b)) for n, (a, b) in ((k, r[k][:2]) for k in r)}
    links = A._norm(p['upperarmL'][0] - p['upperarmR'][0])
    oben = p['neck'][0] - (p['thighL'][0] + p['thighR'][0]) / 2
    oben = A._norm(_quer(oben, links))
    return links, np.cross(links, oben), oben


def soll_flaeche(griff, h, sg, rahmen):
    """Handfläche bei gestrecktem Arm in Richtung h."""
    links, vorn, oben = rahmen
    if griff == 90:                                      # zur Körpermitte; Arm zur Seite: nach vorn
        v = sg * links + 0.35 * vorn
    else:                                                # Obergriff: Arm unten nach hinten, vorn nach unten, oben nach vorn
        v = (np.cross(links, h) - 0.35 * oben * (1 - abs(h @ oben))) * (1 if griff == 180 else -1)
    v = _quer(v, h)
    return A._norm(v) if np.linalg.norm(v) > 1e-3 else A._norm(_quer(vorn, h))


def _starr(q, sd):
    return q['t'] == 'line' and G._starr(q['from'], sd) and G._starr(q['to'], sd)


def requisite(m, p, r, sd, fang=A.FANG):
    """(Nummer, Richtung) der Requisite in der Hand oder None."""
    g, best = A.griffpunkt(r, sd), None
    for i, q in enumerate(m['props']):
        if q['t'] == 'barbell' or q['t'] in ('pullbar', 'handle') and not q.get('hand'):
            return i, np.array([0, 1.0, 0] if q.get('axis') == 'y' else [1.0, 0, 0])
        if q['t'] == 'dumbbells' and sd in q.get('hand', 'LR'):
            return i, np.array({'x': (1.0, 0, 0), 'y': (0, 1.0, 0), 'z': (0, 0, 1.0)}[q.get('axis', 'x')])
        if q['t'] != 'line' or q.get('frei') or not 0.009 <= q.get('r', 0.006) <= 0.045:
            continue
        a, b = G._welt(q['from'], p, r), G._welt(q['to'], p, r)
        if a is None or b is None or np.linalg.norm(b - a) < 0.004:
            continue
        lang = np.linalg.norm(b - a)
        d = (b - a) / lang
        t = float(np.clip((g - a) @ d, 0, lang))
        e = np.linalg.norm(g - a - t * d)
        if e < fang and (best is None or e + 0.25 * max(0.0, 0.04 - min(t, lang - t)) < best[0] - 1e-4):
            best = e + 0.25 * max(0.0, 0.04 - min(t, lang - t)), i, d
    return best and best[1:]


def _strecke(g, a, b):
    ab = b - a
    return a + float(np.clip((g - a) @ ab / max(ab @ ab, 1e-9), 0, 1)) * ab


def beruehrt(m, p, r, sd, schwung=False):
    """Richtung von der Hand zur nächsten Fläche, an der sie liegt (Boden, Gerät, Ball, Kopf, Körper), oder None."""
    g, h = A.griffpunkt(r, sd), A._norm(np.array(r['hand' + sd][1]) - np.array(r['hand' + sd][0]))
    best, art = [(NAH, None, None)], 'flaeche'

    def dazu(abstand, richtung):
        n = np.linalg.norm(richtung)
        if n > 1e-6 and np.linalg.norm(_quer(richtung / n, h)) > 0.45:
            best.append((abstand, richtung / n, art))
    if g[2] < 0.10:
        dazu(max(0.0, g[2] - 0.05), np.array([0, 0, -1.0]))
    for q in m['props']:
        if q['t'] == 'ball':
            c = G._welt('p:' + q['pt'], p, r) if q.get('pt') else np.array(q['loc']) if 'loc' in q else None
            if c is not None:
                dazu(np.linalg.norm(c - g) - q.get('r', 0.12) - 0.02, c - g)
        elif schwung:
            continue
        elif q['t'] == 'box':
            c = np.array(q['loc'], float) + (G._welt('p:' + q['pt'], p, r) if q.get('pt') else 0)
            a, b = np.radians(q.get('rot', 0)), np.radians(q.get('roty', 0))
            Rx = np.array([[1, 0, 0], [0, np.cos(a), -np.sin(a)], [0, np.sin(a), np.cos(a)]])
            Ry = np.array([[np.cos(b), 0, np.sin(b)], [0, 1, 0], [-np.sin(b), 0, np.cos(b)]])
            M, s = Ry @ Rx, np.abs(np.array(q['scale'], float))
            x = M.T @ (g - c)
            innen = np.clip(x, -s, s)
            if np.allclose(innen, x):                    # Griffpunkt knapp in der Fläche: nächste Seite
                k = int(np.argmin(s - np.abs(x)))
                n = np.zeros(3)
                n[k] = -np.sign(x[k]) or -1.0
                if s[k] - abs(x[k]) < 0.05:
                    dazu(0.0, M @ n)
            else:
                dazu(np.linalg.norm(innen - x) - 0.02, M @ (innen - x))
        elif q['t'] == 'line' and q.get('r', 0.006) > 0.045:
            a, b = G._welt(q['from'], p, r), G._welt(q['to'], p, r)
            if a is not None and b is not None:
                c = _strecke(g, a, b)
                dazu(np.linalg.norm(c - g) - q['r'] - 0.02, c - g)
    if schwung:
        return min(best, key=lambda e: e[0])[1:]
    art = 'koerper'
    kopf = (np.array(r['head'][0]) + np.array(r['head'][1])) / 2
    dazu(np.linalg.norm(kopf - g) - KOPF - 0.02, kopf - g)
    andere = 'R' if sd == 'L' else 'L'
    koerper = [(np.array(r[a][1]), np.array(r[b][1]), x) for a, b, x in KAPSELN]
    koerper += [(np.array(r[b + s][0]), np.array(r[b + s][1]), x) for b, x in (('thigh', 0.085), ('shin', 0.055)) for s in 'LR']
    koerper += [(np.array(r[b + andere][0]), np.array(r[b + andere][1]), 0.05) for b in ('upperarm', 'forearm')]
    for a, b, x in koerper:
        c = _strecke(g, a, b)
        dazu(np.linalg.norm(c - g) - x - 0.02, c - g)
    c = A.griffpunkt(r, andere)                          # Hände aneinander
    dazu(np.linalg.norm(c - g) - 0.05, c - g)
    return min(best, key=lambda e: e[0])[1:]


def _arm_an(p, sd, griff, h):
    """Pose mit der Griffmitte der Hand bei griff und der Hand in Richtung h; der Ellbogen bleibt in seiner Ebene."""
    r = fk(p, A.ROOT0)
    S, E = (np.array(r['upperarm' + sd][i]) for i in (0, 1))
    l1, l2, l3 = (np.linalg.norm(np.subtract(*r[b + sd][:2])) for b in ('upperarm', 'forearm', 'hand'))
    d = griff - 0.45 * l3 * h - S
    weite = min(np.linalg.norm(d), (l1 + l2) * 0.999)
    d = A._norm(d)
    W, x = S + weite * d, (l1 ** 2 - l2 ** 2 + weite ** 2) / (2 * weite)
    seit = _quer(E - S, d)
    if np.linalg.norm(seit) < 0.02:                      # fast gestreckt: Ellbogen nach hinten unten
        seit = _quer(np.array([0.0, 0.5, -1.0]), d)
    E = S + x * d + np.sqrt(max(0.0, l1 ** 2 - x ** 2)) * A._norm(seit)
    return dict(p, **{n: A._lage(n, A._norm(v), A._mit(np.array([0, 0, -1.0]), A._norm(v), np.array([0, -1.0, 0])))
                      for n, v in (('upperarm' + sd, E - S), ('forearm' + sd, W - E), ('hand' + sd, h))})


def _heranfuehren(m, slug):
    """Hände, die in der Bewegung neben ihrem Griff schweben, an den Griff legen (GREIFT) bzw. außen an den oberen
    Hantelkopf (WIEGE), damit haende.py sie dort schließt."""
    if slug not in GREIFT and slug not in WIEGE:
        return m
    posen = {}
    for n, p in m['poses'].items():
        r = fk(p, A.ROOT0)
        for sd in 'LR':
            sx, g, h = (1 if sd == 'L' else -1), A.griffpunkt(r, sd), A._norm(np.subtract(r['hand' + sd][1], r['hand' + sd][0]))
            if slug in WIEGE and WIEGE[slug] is None:
                p = dict(p, **{'faust' + sd: 0.6})
                continue
            if slug in WIEGE:
                unten, richtung = WIEGE[slug]
                kopf = max((q for q in m['props'] if q['t'] == 'line' and q['r'] > 0.05), key=lambda q: q['to']['off'][2])
                a = G._welt(kopf['from'], p, r)
                ziel = a + np.array([sx * (kopf['r'] + 0.02), 0.0, unten])
                p = _arm_an(p, sd, ziel, A._norm(np.array([sx * richtung[0], *richtung[1:]])))
                p['faust' + sd] = 0.45
                continue
            nah = []
            for q in m['props']:
                if q['t'] != 'line' or q.get('frei') or not 0.009 <= q['r'] <= 0.045:
                    continue
                a, b = (G._welt(q[e], p, r) for e in ('from', 'to'))
                if a is None or b is None or np.linalg.norm(b - a) < 0.09:
                    continue
                d, lang = A._norm(b - a), np.linalg.norm(b - a)
                t = float(np.clip((g - a) @ d, 0.045, lang - 0.045))
                nah.append((np.linalg.norm(a + t * d - g), t, a, d, lang))
            weite, t, a, d, lang = min(nah, key=lambda x: x[0], default=(1.0, 0.0, None, None, 0.0))
            if weite > 0.10:
                continue
            quer, laengs = _quer(h, d), h @ d
            if np.linalg.norm(quer) < 0.5:               # Hand liegt längs des Griffs: von oben darüber
                quer = _quer(np.array([0, 0, -1.0]), d)
            h = A._norm(A._norm(quer) + 0.25 * np.sign(laengs) * min(1.0, abs(laengs) * 2) * d)
            S, L = np.array(r['upperarm' + sd][0]), {k: np.linalg.norm(np.subtract(*r[k + sd][:2])) for k in ('upperarm', 'forearm', 'hand')}

            def fehlt(x):                                # was dem gestreckten Arm bis zum Griff fehlt
                return max(0.0, np.linalg.norm(a + x * d - 0.45 * L['hand'] * h - S) - 0.995 * (L['upperarm'] + L['forearm']))
            stellen = np.linspace(0.045, lang - 0.045, 60) if fehlt(t) else [t]
            t = min(stellen, key=lambda x: 10 * fehlt(x) + abs(x - t))
            if fehlt(t) > 0.002:                         # Hand in Verlängerung des Arms reicht weiter
                h = A._norm(a + t * d - S)
            p = _arm_an(p, sd, a + t * d, h)
        posen[n] = p
    return {**m, 'poses': posen, **({'fang': max(0.035, m.get('fang') or 0)} if slug in GREIFT else {})}


def _glaetten(m, namen, dirs, rahmen, sg, palm, wie):
    """Hände ohne festen Griff drehen ruhig: Winkel gegen die Neutrallage über die Zeit geglättet; Boden, Gerät und Ball
    halten am stärksten fest, der eigene Körper weniger, die freie Hand folgt."""
    halt = {'griff': 1e4, 'flaeche': 3.0, 'koerper': 0.3, 'kugel': 3.0, 'frei': 0.1}
    da = [n for n in namen if n in palm]
    if len(da) < 2 or all(wie[n] == 'griff' for n in da):
        return
    nr = {n: i for i, n in enumerate(da)}
    ref = {n: soll_flaeche(90, dirs[n][2], sg, rahmen[n]) for n in da}
    phi = np.array([A._winkel(ref[n], palm[n], dirs[n][2]) for n in da])
    kanten = []
    for a, b, bilder, *via in m['seq']:
        weg = [n for n in [a, *(via[0] if via else []), b]]
        kanten += [(p, q, max(1.0, bilder / (len(weg) - 1))) for p, q in zip(weg, weg[1:]) if bilder > 1 and p != q and p in nr and q in nr]
    M, v = np.zeros((len(da),) * 2), np.zeros(len(da))
    for i, n in enumerate(da):
        M[i, i] += halt[wie[n]]
        v[i] += halt[wie[n]] * phi[i]
    for p, q, bilder in kanten:
        i, j, w = nr[p], nr[q], 4.0 / bilder ** 2
        M[i, i] += w
        M[j, j] += w
        M[i, j] -= w
        M[j, i] -= w
    glatt = {n: palm[n] if wie[n] == 'griff' else A._um(dirs[n][2], x, ref[n]) for n, x in zip(da, np.linalg.solve(M, v))}

    def unruhe(flaechen):
        """Größte Drehung der Handfläche je Bild; über ±180 Grad gemittelte Winkel drehen sie sonst quer durch."""
        return max((abs(A._winkel(A._mit(dirs[p][2], dirs[q][2], flaechen[p]), flaechen[q], dirs[q][2])) / bilder
                    for p, q, bilder in kanten), default=0.0)
    if unruhe(glatt) < unruhe(palm):
        palm.update(glatt)


def _beugeseiten(namen, dirs, beug):
    """Beugeseite aus dem Ellbogen je Pose (Einheitsvektor quer zum Oberarm) oder None bei gestrecktem Arm."""
    out = {}
    for n in namen:
        u, f, _ = dirs[n]
        v = _quer(f, u)
        out[n] = A._norm(v) if beug[n] > 3.0 else None
    return out


def richten(mid, m):
    """Neue Bewegung mit gerichteten Armen und ein Bericht je Hand: {Seite: [(Pose, Beugung, Winkel, Art)]}."""
    namen, slug = reihe(m), mid[2:]
    m = _heranfuehren(m, slug)
    neu = {n: dict(p) for n, p in m['poses'].items()}
    props, bericht = [dict(q) for q in m['props']], {}
    if slug in LOSE:
        for q in props:
            if q['t'] == 'line' and not all(isinstance(q[e], dict) and 'rest' in q[e] for e in ('from', 'to')):
                q['frei'] = True
    m = {**m, 'props': props}
    R = {n: fk(p, A.ROOT0) for n, p in m['poses'].items()}
    rahmen = {n: rumpf(R[n]) for n in namen}
    for sd in 'LR':
        sg = 1 if sd == 'R' else -1
        dirs = {n: [A._norm(np.array(R[n][b + sd][1]) - np.array(R[n][b + sd][0])) for b in ('upperarm', 'forearm', 'hand')]
                for n in namen}
        beug = {n: float(np.degrees(np.arccos(np.clip(d[0] @ d[1], -1, 1)))) for n, d in dirs.items()}
        seite = _beugeseiten(namen, dirs, beug)
        fest = [q for q in props if _starr(q, sd)]
        kugel = next((q[e] for q in props if q['t'] == 'line' and fest for e, o in (('from', 'to'), ('to', 'from'))
                      if G._starr(q[o], sd) and isinstance(q[e], str) and q[e].startswith('p:KB')), None)
        for q in props:                                  # Gurt vom Anker zur Hand: die Faust liegt um den Griff, nicht darum
            if q['t'] == 'line' and fest and isinstance(q['from'], list) and G._starr(q['to'], sd):
                q['frei'] = True
        seil = any(q['t'] == 'line' and (q.get('frei') or q.get('r', 0.006) < 0.009) and
                   any(G._starr(e, sd) or e == 'hand' + sd for e in (q['from'], q['to'])) for q in props)
        folgt = any(q['t'] == 'handle' and q.get('hand') == sd for q in props) or bool(fest) and (seil or kugel is not None)
        halt = {n: None if folgt else requisite(m, m['poses'][n], R[n], sd) for n in namen}
        art = griffart(mid, sd)

        def lage(n, vorn):
            u, f, h = dirs[n]
            vf = A._mit(u, f, vorn)
            return vf, A._mit(f, h, vf)

        def winkel(n, palm):
            """Drehung der Hand gegen die Beugeseite des Ellbogens, -70 bis 290; None bei gestrecktem Arm."""
            if seite[n] is None:
                return None
            h = dirs[n][2]
            return G._um_kreis(-sg * A._winkel(lage(n, seite[n])[1], palm, h))

        def gebeugt(n):
            return _weich(beug[n], 12, 35)

        # 1. Handfläche je Pose
        palm, wie = {}, {}
        gruppen = {}
        for n in namen:
            if halt[n] is not None and np.linalg.norm(np.cross(dirs[n][2], halt[n][1])) > QUER:
                gruppen.setdefault(halt[n][0], []).append(n)
        for k, ns in gruppen.items():
            quer_ = np.mean([abs(halt[n][1] @ rahmen[n][0]) for n in ns])
            g = art if art is not None else 180 if quer_ > 0.7 else 90
            kosten, einzeln = [0.0, 0.0], []
            for n in ns:
                h, w = dirs[n][2], gebeugt(n)
                einzeln.append([0.0, 0.0])
                for i, z in enumerate((1, -1)):
                    c = A._norm(z * np.cross(h, halt[n][1]))
                    s = np.degrees(np.arccos(np.clip(c @ soll_flaeche(g, h, sg, rahmen[n]), -1, 1)))
                    x = winkel(n, c)
                    b = 0 if x is None else 3 * max(0.0, BEREICH[0] - x, x - BEREICH[1]) + abs(x - NENN[g])
                    einzeln[-1][i] = (1 - w) * s + w * b
                    kosten[i] += einzeln[-1][i]
            if slug in WECHSEL:                          # die Hantel dreht unterwegs um: Seite je Pose, möglichst stetig
                wege = [(k, [i]) for i, k in enumerate(einzeln[0])]
                for a, n, je in zip(ns, ns[1:], einzeln[1:]):
                    def sprung(i, j):
                        p, q = (A._norm((1, -1)[o] * np.cross(dirs[x][2], halt[x][1])) for o, x in ((i, a), (j, n)))
                        return 0.5 * np.degrees(np.arccos(np.clip(A._mit(dirs[a][2], dirs[n][2], p) @ q, -1, 1)))
                    wege = [min(((k + je[j] + sprung(w[-1], j), w + [j]) for k, w in wege), key=lambda e: e[0]) for j in (0, 1)]
                wahl = min(wege, key=lambda e: e[0])[1]
            else:
                wahl = [0 if kosten[0] <= kosten[1] else 1] * len(ns)
            for n, i in zip(ns, wahl):
                palm[n], wie[n] = A._norm((1, -1)[i] * np.cross(dirs[n][2], halt[n][1])), 'griff'
        zeit, griffe = zeiten(m), [n for n in namen if n in palm]
        luecke = {n for n in namen if halt[n] is None and any(0 < zeit[n] - zeit[a] <= 8 for a in griffe)
                  and any(0 < zeit[a] - zeit[n] <= 8 for a in griffe)}   # Zwischenpose, in der die Requisite kurz abrückt
        for n in namen:
            if n in palm or halt[n] is not None or n in luecke:   # Requisite längs der Hand: zwischen den Nachbarn, siehe unten
                continue
            u, f, h = dirs[n]
            g = 90 if art is None or not folgt else art
            ziel, wie[n] = soll_flaeche(g, h, sg, rahmen[n]), 'frei'
            if kugel is not None:                        # die Kugel liegt auf dem Handrücken, sonst hängt sie
                b = G._welt(kugel, m['poses'][n], R[n]) - A.griffpunkt(R[n], sd)
                wq = 1 - _weich(b @ h / np.linalg.norm(b), 0.2, 0.7)
                if wq > 0:
                    ziel, wie[n] = A._norm(wq * -A._norm(_quer(b, h)) + (1 - wq) * ziel), 'kugel'
            elif not folgt:
                c, woran = beruehrt(m, m['poses'][n], R[n], sd, bool(SCHWUNG.search(slug)))
                if c is not None:
                    ziel, wie[n] = A._norm(_quer(c, h)), woran
                elif slug in FREI:
                    v = np.array(FREI[slug][sd] if isinstance(FREI[slug], dict) else FREI[slug], float)
                    ziel = A._norm(_quer(sum(x * e for x, e in zip(v * [sg, 1, 1], rahmen[n])), h))
            x = winkel(n, ziel)
            if wie[n] == 'koerper' and x is not None and x > 190 and beug[n] > 60:   # Hände vor der Brust, keine Berührung
                ziel, wie[n] = soll_flaeche(g, h, sg, rahmen[n]), 'frei'
                x = winkel(n, ziel)
            if x is not None and wie[n] != 'kugel':
                w = gebeugt(n)
                if wie[n] == 'frei' and slug not in FREI:      # freie Hand: gebeugter Arm neutral zwischen Unter- und Obergriff
                    x += (NENN[g] - x) * w
                x = x + (np.clip(x, *BEREICH) - x) * w         # was der Unterarm nicht drehen kann, bleibt weg
                ziel = A._um(h, -sg * x, lage(n, seite[n])[1])
            palm[n] = ziel
        if not palm:
            continue
        _glaetten(m, namen, dirs, rahmen, sg, palm, wie)
        for n in list(palm):                             # was der Unterarm nicht drehen kann, bleibt weg
            x = winkel(n, palm[n])
            if wie[n] != 'griff' and x is not None:
                x += (np.clip(x, *BEREICH) - x) * gebeugt(n)
                palm[n] = A._um(dirs[n][2], -sg * x, lage(n, seite[n])[1])
        da = [n for n in namen if n in palm]
        for n in namen:                                  # Lücken und Requisiten längs der Hand: zwischen den Nachbarn
            if n in wie:
                continue
            a = max((q for q in da if zeit[q] <= zeit[n]), key=zeit.get, default=None)
            b = min((q for q in da if zeit[q] > zeit[n]), key=zeit.get, default=None)
            h, wie[n] = dirs[n][2], 'laengs'
            p, q = (None if k is None else A._norm(_quer(A._mit(dirs[k][2], h, palm[k]), h)) for k in (a, b))
            if p is None or q is None:
                palm[n] = q if p is None else p
            else:
                t = (zeit[n] - zeit[a]) / max(1e-6, zeit[b] - zeit[a])
                palm[n] = A._um(h, t * A._winkel(p, q, h), p)
        # 2. Beugeseite des Oberarms: aus dem Ellbogen, bei fast gestrecktem Arm aus der Handfläche
        ergebnis = []
        for n in namen:
            u, f, h = dirs[n]
            x = winkel(n, palm[n])
            g = art if art is not None else 90
            if wie[n] == 'griff' and art is None:
                g = 180 if abs(halt[n][1] @ rahmen[n][0]) > 0.7 else 90
            grund = NENN[g]
            if wie[n] in ('flaeche', 'koerper'):
                grund = 80.0 if x is None or beug[n] < 8 else float(np.clip(x, 20, 160))
            w = _weich(beug[n], 8, 30)
            if x is None:
                x, w = grund, 0.0
            else:
                aus = max(0.0, BEREICH[0] - x, x - BEREICH[1])
                if aus:                                  # gibt der Unterarm nicht her: der Oberarm dreht das Fehlende mit
                    w = min(w, _weich(beug[n], 20, 60))
            y = grund + (x - grund) * w
            vh = A._um(h, sg * y, palm[n])
            vorn = A._mit(f, u, A._mit(h, f, vh))
            vf = A._mit(u, f, vorn)
            neu[n]['upperarm' + sd] = A._lage('upperarm' + sd, u, vorn)
            neu[n]['forearm' + sd] = A._lage('forearm' + sd, f, A._um(f, -sg * y / 2, vf))
            neu[n]['hand' + sd] = A._lage('hand' + sd, h, palm[n])
            ergebnis.append((n, round(beug[n]), round(float(y)), wie[n]))
        # 3. Requisiten, die mit der Hand gehen
        if fest:
            h0, ur, qr = G._griffachse(sd)
            if folgt:                                    # Griff an die Griffachse der Hand legen
                g = h0 + 0.45 * (np.array(_skeleton()['hand' + sd]['tail']) - h0)
                q = min(fest, key=lambda q: np.linalg.norm((np.array(q['from']['rest']) + np.array(q['to']['rest'])) / 2 - g))
                x = A._winkel(np.array(q['to']['rest']) - np.array(q['from']['rest']), qr, ur)
                D = G._um_matrix(ur, (x + 90) % 180 - 90)
            else:                                        # Hantel bleibt im Raum, wo sie war
                n = next((n for n in namen if wie[n] == 'griff'), namen[0])
                D = (np.array(_matrix('hand' + sd, neu[n]['hand' + sd])).T
                     @ np.array(_matrix('hand' + sd, m['poses'][n].get('hand' + sd, 0.0))))
            for q in props:
                for e in ('from', 'to'):
                    if q['t'] == 'line' and G._starr(q[e], sd):
                        q[e] = dict(q[e], rest=[round(float(v), 4) for v in h0 + D @ (np.array(q[e]['rest']) - h0)])
        band = any(q['t'] == 'line' and 'hand' + sd in (q['from'], q['to']) for q in props)
        if FAUST.search(slug) or band and not fest and not any(a == 'griff' for a in wie.values()):
            for n in namen:                              # Band oder Seilende in der geschlossenen Hand
                neu[n]['faust' + sd] = 1.0
        bericht[sd] = ergebnis
    out = {**m, 'poses': neu, 'props': props}
    if slug in WECHSEL:
        out['griffwechsel'] = True
    return out, bericht
