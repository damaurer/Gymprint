"""Letzter Schliff der älteren Neubauten in bauen.py, wie ihn die neueren Muster am Modulende selbst setzen: Beine nicht um die
eigene Achse gerollt, Sohle am Boden, Bildausschnitt näher an der Figur, Ablauf ohne Halt an den Zwischenposen."""
import math

import numpy as np

from ablauf_lib import ROOT0, dir_to
from bildausschnitt import baelle_im_bild, bildausschnitt
from lib import BONES, _angles, _lerp_pose, _matrix, _rest_dir, _two_bone, feet_on_floor, fk, hands_on_floor

SOHLE = 0.043              # Die Abläufe rechnen mit dem Sprunggelenk 8,8 cm über der Sohle, am Modell sind es 4,5 cm
ROLLT = 25.0               # ab dieser Verdrehung um die eigene Achse wird ein Bein neu ausgerichtet
BILDER = 144
STANDBILD = {'a-box-step-over': None, 'a-front-squats-with-two-kettlebells': 90}
BALL_HALTEN = {f'a-{x}': 'BALL' for x in (
    'overhead-slam', 'medicine-ball-scoop-throw', 'standing-two-arm-overhead-throw', 'backward-medicine-ball-throw',
    'medicine-ball-chest-pass', 'catch-and-overhead-throw')}
DICHT = 6                  # ab mehr Posen läuft die Bewegung durch die Zwischenposen hindurch (render.py, "fluss")


def _norm(v):
    return v / np.linalg.norm(v)


def _quer(v, d):
    """Anteil von v quer zu d."""
    return v - (v @ d) * d


def _mit(a, b, v):
    """v mitgeführt, wenn die Richtung a auf kürzestem Weg nach b dreht."""
    c, w = np.cross(a, b), a @ b
    return v if w < -0.9999 else v * w + np.cross(c, v) + c * (c @ v) / (1 + w)


def _anteil(x, von, bis):
    return min(1.0, max(0.0, (x - von) / (bis - von)))


def _vorderseiten(becken, t, s, f):
    """Vorderseite von Ober-, Unterschenkel und Fuß (Spann) aus deren Richtungen: Das Knie beugt nach hinten, der Fuß zeigt
    nach vorn. Wo beides nichts hergibt (gestrecktes Knie, gestreckter Fuß), zählt das Becken."""
    ref = _mit(becken @ np.array([0, 0, -1.0]), t, becken @ np.array([0, -1.0, 0]))
    vorn = _mit(t, s, ref)
    knie, fuss = _quer(t, s), _quer(f, s)
    k, g = np.linalg.norm(knie), np.linalg.norm(fuss)
    b = _anteil(fuss @ vorn, 0.1, 0.5)
    vs = b * fuss / max(g, 1e-6) + (1 - b) * vorn
    a = 1.0 if t @ s < 0 else _anteil(max(knie @ vorn, k - 0.45), 0.1, 0.5)   # überstrecktes Knie: Richtung zählt nicht
    vs = _norm(_quer(a * knie / max(k, 1e-6) + (1 - a) * vs, s))
    vt = _norm(_quer(a * -_quer(s, t) / max(k, 1e-6) + (1 - a) * _mit(s, t, vs), t))
    b = _anteil(f @ vs, 0.2, 0.5)
    vf = _norm(_quer(b * -s + (1 - b) * _mit(s, f, vs), f))
    return vt, vs, vf


def _sohle(becken, f, vorn, hoehe):
    """Spann eines Fußes am Boden: Sohle flach, auch wenn der Unterschenkel zur Seite geneigt ist (Sumo, Ausfallschritt zur
    Seite). Nicht in Seitlage, dort liegt der Fuß auf der Kante; angehobene Füße folgen dem Unterschenkel."""
    auf = _quer(np.array([0, 0, 1.0]), f)
    g = np.linalg.norm(auf)
    w = (1 - _anteil(hoehe, 0.16, 0.3)) * _anteil(g, 0.3, 0.6) * (1 - _anteil(abs(becken[2, 0]), 0.5, 0.8))
    oben = becken[2, 2] > 0.3 and f @ becken[:, 1] < 0.3 or vorn @ auf > 0     # sonst zeigt die Sohle nach oben (Bauchlage, Knien)
    return _norm(_quer(w * auf / max(g, 1e-6) * (1 if oben else -1) + (1 - w) * vorn, f))


def _rollung(n, p, q):
    """Drehung des Knochens n um die eigene Achse zwischen zwei Posen (Grad)."""
    P, Q = (np.array(_matrix(n, x.get(n, 0.0))) for x in (p, q))
    d = _norm(np.array(_rest_dir(n)))
    o = _norm(np.cross(d, [1.0, 0.0, 0.0]))
    return math.degrees(math.acos(max(-1.0, min(1.0, _mit(P @ d, Q @ d, P @ o) @ (Q @ o)))))


def beine_gerade(m):
    """Ober-, Unterschenkel und Füße, die um die eigene Achse verdreht sind oder zwischen zwei Posen umschlagen (Folge der
    Winkelrechnung bei waagerechten und senkrechten Beinen), bekommen die Drehung aus Knie und Fuß; Knochenrichtungen
    bleiben. Knochen mit Manschette oder Polster bleiben, das Gerät dreht mit."""
    fest = {q[e]['at'] for q in m['props'] for e in ('from', 'to') if isinstance(q.get(e), dict) and 'at' in q[e]} | {
        q.get('at') for q in m['props'] if isinstance(q.get('at'), str)}
    posen = {k: feet_on_floor(p, ROOT0, *m.get('knoechel', (0.088, 0.045))) for k, p in m['poses'].items()}
    neu = {k: {} for k in posen}
    schief = set()
    for sd in 'LR':
        kette = [b + sd for b in ('thigh', 'shin', 'foot')]
        ruhe = [_norm(np.array(_rest_dir(n))) for n in kette]
        vorn0 = _vorderseiten(np.eye(3), *ruhe)
        for k, p in posen.items():
            r = fk(p, ROOT0)
            becken = np.array(_matrix('root', p.get('root', 0.0)))
            d = [_norm(np.subtract(r[n][1], r[n][0])) for n in kette]
            for n, d0, v0, d1, v1 in zip(kette, ruhe, vorn0, d, _vorderseiten(becken, *d)):
                if n in fest:
                    continue
                R = np.array(_matrix(n, p.get(n, 0.0)))
                if n[:4] == 'foot':
                    v1 = _sohle(becken, d1, v1, r[n][0][2])
                A, B = (np.stack([x, y, np.cross(x, y)], 1) for x, y in ((d0, v0), (d1, v1)))
                neu[k][n] = _angles(n, (B @ A.T).tolist())
                if R @ v0 @ v1 < math.cos(math.radians(ROLLT)):
                    schief.add(sd)
    wege = [w for a, b, _, *via in m['seq'] for weg in ([a, *(via[0] if via else []), b],) for w in zip(weg, weg[1:]) if w[0] != w[1]]
    for sd in sorted(schief):
        kette = [n for n in (b + sd for b in ('thigh', 'shin', 'foot')) if n not in fest]
        alt, besser = (max((_rollung(n, q[a], q[b]) for a, b in wege for n in kette), default=0.0) for q in (posen, neu))
        if besser <= max(alt + 5.0, ROLLT):              # nur wenn das Bein danach nicht stärker umschlägt als vorher
            for k in posen:
                posen[k] = dict(posen[k], **{n: neu[k][n] for n in kette})
    if schief:
        m['poses'].update(posen)


def zwischenposen(mid, m):
    """Die Zwischenposen "A~B" aus floor_vias mitteln die Winkel einzeln; gespreizte Beine und gedrehte Arme klappen dabei
    um. Hier neu auf dem kurzen Drehweg, Füße und Hände auf dem Boden."""
    poses = dict(m['poses'])
    for a, b, _, *via in m['seq']:
        if via and via[0] == [f'{a}~{b}']:
            p = feet_on_floor(_zwischen(poses[a], poses[b], 0.5), m.get('anchor'), *m.get('knoechel', (0.088, 0.045)))
            poses[via[0][0]] = hands_on_floor(p, m.get('anchor')) if m.get('ground') == 'none' else p
    return ball_halten(mid, {**m, 'poses': poses})


def _zwischen(a, b, t):
    """Pose zwischen a und b (Anteil t), jeder Knochen auf dem kurzen Drehweg."""
    out = _lerp_pose(a, b, t)
    for n in BONES:
        if n in a or n in b:
            p, q = (np.array(_matrix(n, x.get(n, 0.0))) for x in (a, b))
            u, _, v = np.linalg.svd((1 - t) * p + t * q)
            out[n] = _angles(n, (u @ np.diag([1.0, 1.0, np.linalg.det(u @ v)]) @ v).tolist())
    return out


def _haende(p, ball):
    """Schultermitte, Ball und je Seite Hand am Ball und Ellbogenrichtung (von der Mitte Schulter–Hand)."""
    r = fk(p, ROOT0)
    kugel = np.array([p.get(ball + c, 0.0) for c in 'xyz'])
    schulter = (np.array(r['upperarmL'][0]) + np.array(r['upperarmR'][0])) / 2
    seiten = {}
    for sd in 'LR':
        s, e, (w, f) = np.array(r['upperarm' + sd][0]), np.array(r['forearm' + sd][0]), map(np.array, r['hand' + sd][:2])
        g = w + 0.45 * (f - w)
        seiten[sd] = (g - kugel, e - (s + g) / 2)
    return schulter, kugel, seiten


def ball_halten(mid, m):
    """Ein mit beiden Händen gehaltener Ball bleibt zwischen zwei Posen in den Händen (BALL_HALTEN): Er schwenkt im Bogen um
    die Schultern, die Arme folgen ihm. Gerade überblendet löst er sich, weil die Arme einen Bogen beschreiben."""
    ball = BALL_HALTEN.get(mid)
    if not ball:
        return m
    poses, seq = dict(m['poses']), []
    lage = {k: _haende(p, ball) for k, p in poses.items()}
    ab = {k: float(np.linalg.norm(sum(h for h, _ in x[2].values()) / 2)) for k, x in lage.items()}
    fest = {k for k, x in lage.items() if ab[k] < 0.12 and all(np.linalg.norm(h) < 0.2 for h, _ in x[2].values())}
    i, alt = 0, [list(s) for s in m['seq']]
    while i < len(alt):
        j = i
        while alt[i][0] in fest and j < len(alt) - 1 and alt[j][1] not in fest and ab[alt[j][1]] < 0.3:
            j += 1
        a, b, n = alt[i][0], alt[j][1], sum(s[2] for s in alt[i:j + 1])
        if a not in fest or b not in fest or n < 3:
            seq.append(alt[i])
            i += 1
            continue
        weg = [a] + (list(alt[i][3]) if i == j and len(alt[i]) > 3 else []) + [b]
        schritte = max(2, round(n / 2))
        (sa, ka, ha), (sb, kb, hb) = lage[a], lage[b]
        va, vb = ka - sa, kb - sb
        la, lb = np.linalg.norm(va), np.linalg.norm(vb)
        winkel = math.acos(max(-1.0, min(1.0, va @ vb / la / lb)))
        vorher, davor = a, 0
        for k in range(1, schritte + 1):
            bild = round(n * k / schritte)
            if k == schritte:
                name = b
            else:
                x = k / schritte
                x = x * x * (3 - 2 * x) if n >= 8 else x
                u = x * (len(weg) - 1)
                p = _zwischen(poses[weg[int(u)]], poses[weg[int(u) + 1]], u - int(u))
                r = fk(p, ROOT0)
                schulter = (np.array(r['upperarmL'][0]) + np.array(r['upperarmR'][0])) / 2
                f = (1 - x, x) if winkel < 0.05 else [math.sin(z * winkel) / math.sin(winkel) for z in (1 - x, x)]
                kugel = schulter + ((1 - x) * la + x * lb) * (f[0] * va / la + f[1] * vb / lb)
                for sd in 'LR':
                    (g0, e0), (g1, e1) = ha[sd], hb[sd]
                    p = _arm_an_punkt(p, sd, kugel + (1 - x) * g0 + x * g1, (1 - x) * e0 + x * e1)
                p.update({ball + c: float(w) for c, w in zip('xyz', kugel)})
                name = f'{a}+{b}{k}'
                poses[name] = p
            seq.append([vorher, name, bild - davor])
            vorher, davor = name, bild
        i = j + 1
    da = {x for s in seq for x in (s[0], s[1], *(s[3] if len(s) > 3 else []))}
    return {**m, 'seq': seq, 'poses': {k: p for k, p in poses.items() if k in da}}


def _arm_an_punkt(p, sd, ziel, ellbogen):
    """Arm mit der Griffmitte an ziel, Ellbogen Richtung ellbogen, Hand in Verlängerung des Unterarms."""
    r = fk(p, ROOT0)
    s = r['upperarm' + sd][0]
    lang = {n: math.dist(*r[n + sd][:2]) for n in ('upperarm', 'forearm', 'hand')}
    e, w = _two_bone(s, list(ziel), lang['upperarm'], lang['forearm'] + 0.45 * lang['hand'], list(ellbogen))
    vor = [w[i] - e[i] for i in range(3)]
    return dict(p, **{'upperarm' + sd: dir_to('upperarm' + sd, [e[i] - s[i] for i in range(3)]),
                      'forearm' + sd: dir_to('forearm' + sd, vor), 'hand' + sd: dir_to('hand' + sd, vor)})


def kuerzen(m):
    """Clips dürfen höchstens 6 s dauern: Überhang aus den längsten Abschnitten nehmen."""
    seq = [list(s) for s in m['seq']]
    while sum(s[2] for s in seq) > BILDER:
        max(seq, key=lambda s: s[2])[2] -= 1
    m['seq'] = seq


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


def schleifen(mid, m):
    """Neue Bewegung mit Sohle, Bildausschnitt, Fluss und Standbild."""
    m = {**m, 'poses': {k: dict(p) for k, p in m['poses'].items()}}
    beine_gerade(m)
    kuerzen(m)
    m['sole'] = SOHLE
    bildausschnitt(m)
    if not baelle_im_bild(m):
        bildausschnitt(m, mit_ball=True)
    if len(m['poses']) > DICHT and not m.get('fluss'):
        rund = m['seq'][0][0] == m['seq'][-1][1]
        m['seq'] = ohne_via(m['seq'])
        m['standbild'] = min(STANDBILD.get(mid) or standbild(m), sum(s[2] for s in m['seq']) - 1)
        m['fluss'] = 'rund' if rund else True            # rund: Der Clip läuft auch über den Schleifenpunkt hinweg weiter
    if not m.get('fluss'):
        m['fluss'] = 'kurz'                              # Halt an jeder Pose, aber jeder Knochen dreht auf dem kurzen Weg
    return m
