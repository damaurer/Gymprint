"""Hände, die greifen: gibt der Figur (rig_oa.blend) beim Laden Fingerknochen und schließt sie um Stange, Griff oder Seil.

Das Skelett der Figur enthält jedes Fingerglied als eigenes Netzteil. `Haende` legt daraus je Hand 14 Fingerknochen an und
verteilt die Gewichte neu. `plane` sucht in jeder Pose am Griffpunkt die Requisite, die die Hand hält. Je Bild bleibt die Hand daran; `greife`
  1. dreht die Hand so, dass ihre Griffachse (Zeige- zu kleinem Finger) in der Stange liegt (Unterarm dreht halb mit, das
     Handgelenk knickt dafür höchstens HANDGELENK Grad),
  2. rückt die Hand, bis die Stange in der Handfläche liegt statt in den Mittelhandknochen (der Arm folgt),
  3. beugt Finger und Daumen, bis sie an der Stange anliegen.
Requisiten bleiben, wo die Bewegung sie hat; freie Hände bleiben, wie sie sind (Finger leicht gebeugt)."""
import json
import math

import bpy
import numpy as np
from mathutils import Matrix, Quaternion, Vector

FINGER = ('index', 'middle', 'ring', 'pinky')
GLIEDER = 3
FINGER_R = 0.008            # halbe Dicke eines Fingers
HANDTELLER = 0.013          # Mitte der Mittelhandknochen bis zur Handfläche
FANG = 0.028                # so nah muss die Achse der Requisite am Griffpunkt liegen
LEERE_FAUST = 0.012     # Halbmesser, um den sich eine leere Faust schließt
DICK = (0.009, 0.045)       # Halbmesser greifbarer Requisiten (dünner: Drahtseil, dicker: Polster, Scheibe)
HANDGELENK = 45.0
UMGREIFEN = 0.12
GRENZEN = (95.0, 110.0, 75.0)   # Beugung Grund-, Mittel-, Endgelenk


def _teile(me, oid, k, co, ed):
    """Zusammenhängende Netzteile des Objekts k (Punkte an gleicher Stelle verschmolzen)."""
    vi = np.nonzero(oid == k)[0]
    q, inv = np.unique(np.round(co[vi], 5), axis=0, return_inverse=True)
    m = np.full(len(co), -1)
    m[vi] = inv.ravel()
    par = np.arange(len(q))

    def wurzel(a):
        while par[a] != a:
            par[a] = par[par[a]]
            a = par[a]
        return a
    for a, b in ed[oid[ed[:, 0]] == k]:
        ra, rb = wurzel(m[a]), wurzel(m[b])
        if ra != rb:
            par[ra] = rb
    r = np.array([wurzel(i) for i in range(len(q))])[inv.ravel()]
    return [vi[r == c] for c in np.unique(r)]


def _gelenk(A, B):
    """Mitte zwischen den einander nächsten Punkten zweier Knochen."""
    d = np.linalg.norm(A[:, None] - B[None], axis=2)
    i = np.argsort(d, axis=None)[:6]
    a, b = np.unravel_index(i, d.shape)
    return (A[a].mean(0) + B[b].mean(0)) / 2


def _strecke(P, a, b):
    ab = b - a
    t = np.clip(((P - a) @ ab) / (ab @ ab), 0, 1)
    return np.linalg.norm(P - (a + t[:, None] * ab), axis=1)


def _dreh(achse, grad):
    return np.array(Matrix.Rotation(math.radians(grad), 3, Vector(achse)))


class Haende:
    def __init__(self, arm, body, info):
        self.arm, self.body = arm, body
        me = body.data
        N = len(me.vertices)
        co = np.empty(N * 3)
        me.vertices.foreach_get('co', co)
        co = co.reshape(-1, 3)
        oid = np.empty(N, dtype=np.int32)
        me.attributes['oid'].data.foreach_get('value', oid)
        ed = np.empty(len(me.edges) * 2, dtype=np.int32)
        me.edges.foreach_get('vertices', ed)
        ed = ed.reshape(-1, 2)
        names = [f['name'] for f in info]
        self.seite, self.knochen = {}, []
        neu, gewicht = [], {}
        for s in 'LR':
            sx = s.lower()
            teile = _teile(me, oid, names.index('hand_' + sx), co, ed)
            hand = arm.data.bones['hand' + s]
            wrist, spitze = np.array(hand.head_local), np.array(hand.tail_local)
            # Handwurzel weg: Die 19 Finger- und Mittelhandknochen reichen am weitesten nach unten
            teile = sorted(teile, key=lambda v: co[v][:, 2].min())[:19]
            ketten = self._ketten([co[v] for v in teile])
            u = (spitze - wrist) / np.linalg.norm(spitze - wrist)
            h = {'ketten': {}, 'u': u, 'wrist': wrist, 'grip': wrist + 0.45 * (spitze - wrist)}
            for name, kette in ketten.items():
                pts = [co[teile[i]] for i in kette]          # Mittelhand, Grund-, Mittel-, (End-)Glied
                g = [_gelenk(pts[i], pts[i + 1]) for i in range(len(pts) - 1)]
                ende = pts[-1][np.argmax(np.linalg.norm(pts[-1] - g[-1], axis=1))]
                fern = pts[0][np.argmax(np.linalg.norm(pts[0] - g[0], axis=1))]
                h['ketten'][name] = {'gelenke': g + [ende], 'basis': fern, 'teile': [teile[i] for i in kette]}
            k = h['ketten']
            q = k['pinky']['gelenke'][0] - k['index']['gelenke'][0]
            q = q - (q @ u) * u
            h['quer'] = q / np.linalg.norm(q)
            n = np.cross(u, h['quer'])
            h['innen'] = n if n[1] < 0 else -n               # Handfläche zeigt in Ruhe nach vorn (−y)
            self.seite[s] = h
            for name, c in k.items():
                g = ([c['basis']] if name == 'thumb' else []) + c['gelenke']
                c['punkte'] = g
                eltern = 'hand' + s
                for i in range(len(g) - 1):
                    b = f'{name}{i + 1}{s}'
                    neu.append((b, g[i], g[i + 1], eltern))
                    eltern = b
            self._gewichte(s, h, co, oid, names, gewicht)
        self._anlegen(neu, gewicht, N)
        self.ruhe = {n: np.array(arm.data.bones[n].matrix_local) for n, *_ in neu}
        self.knochen = [n for n, *_ in neu]
        self.eltern = {n: p for n, _, _, p in neu}
        self.speicher = {}

    @staticmethod
    def _ketten(P):
        """Ordnet 19 Knochen zu fünf Fingern: vom Endglied aus je das nächste noch freie Glied weiter oben."""
        mitte = [p.mean(0) for p in P]
        lang = [np.linalg.norm(p.max(0) - p.min(0)) for p in P]
        mhk = sorted(range(19), key=lambda i: -mitte[i][2])[:5]          # Mittelhandknochen liegen oben
        frei = set(range(19)) - set(mhk)
        ketten = {i: [i] for i in mhk}
        for runde in range(3):
            paare = sorted((np.linalg.norm(P[k[-1]][:, None] - P[j][None], axis=2).min(), i, j)
                           for i, k in ketten.items() for j in frei if len(k) == runde + 1)
            belegt = set()
            for d, i, j in paare:
                if i in belegt or j not in frei or d > 0.012:
                    continue
                ketten[i].append(j)
                frei.discard(j)
                belegt.add(i)
        assert not frei and lang, f'Fingerglieder ohne Finger: {len(frei)}'
        daumen = [k for k in ketten.values() if len(k) == 3]
        assert len(daumen) == 1
        x = abs(mitte[daumen[0][-1]][0])
        rest = sorted((k for k in ketten.values() if len(k) == 4), key=lambda k: abs(abs(mitte[k[1]][0]) - x))
        return {'thumb': daumen[0], **dict(zip(FINGER, rest))}

    def _gewichte(self, s, h, co, oid, names, gewicht):
        """Fingerglieder starr am eigenen Knochen, Sehnen und kleine Handmuskeln nach Abstand weich dazwischen."""
        for name, c in h['ketten'].items():
            versatz = 0 if name == 'thumb' else 1
            for i, v in enumerate(c['teile']):
                b = 'hand' + s if i < versatz else f'{name}{i + 1 - versatz}{s}'
                gewicht.setdefault(b, []).append((v, np.ones(len(v))))
        weich = [names.index(n + s.lower()) for n in ('hand_muscles_', 'forearm_muscles_')]
        v = np.nonzero(np.isin(oid, weich))[0]
        P = co[v]
        namen, D = [], []
        for name, c in h['ketten'].items():
            if name != 'thumb':
                namen.append((name, 0))
                D.append(_strecke(P, c['basis'], c['gelenke'][0]))
            for i in range(len(c['punkte']) - 1):
                namen.append((name, i + 1))
                D.append(_strecke(P, c['punkte'][i], c['punkte'][i + 1]))
        D = np.stack(D, 1) + 1e-4
        nah = D.argmin(1)
        nur = np.array([[a[0] == b[0] for b in namen] for a in namen])[nah]     # nur Glieder desselben Fingers
        W = np.where(nur, D ** -5.0, 0.0)
        W /= W.sum(1, keepdims=True)
        # Oberhalb des Daumensattelgelenks und weit weg von jedem Finger bleibt das alte Gewicht
        z = (P - h['wrist']) @ h['u']
        w = W[np.arange(len(v)), nah]
        finger = np.array([n[1] > 0 for n in namen])
        dran = (W[:, finger].sum(1) > 0.03) & (z > 0.012) & (D.min(1) < 0.02) & (w > 0)
        for j, (name, i) in enumerate(namen):
            sel = dran & (W[:, j] > 0.02)
            if sel.any():
                gewicht.setdefault('hand' + s if i == 0 else f'{name}{i}{s}', []).append((v[sel], W[sel, j]))

    def _anlegen(self, neu, gewicht, N):
        arm, body = self.arm, self.body
        bpy.context.view_layer.objects.active = arm
        bpy.ops.object.mode_set(mode='EDIT')
        for n, a, b, p in neu:
            e = arm.data.edit_bones.new(n)
            e.head, e.tail, e.roll = Vector(a), Vector(b), 0
            e.parent = arm.data.edit_bones[p]
            e.use_connect = False
            e.inherit_scale = 'NONE'
        bpy.ops.object.mode_set(mode='OBJECT')
        alle = np.unique(np.concatenate([v for g in gewicht.values() for v, _ in g]))
        for g in body.vertex_groups:
            g.remove(alle.tolist())
        for n, teile in gewicht.items():
            summe = np.zeros(N)
            for v, w in teile:
                summe[v] += w
            q = np.round(summe * 20) / 20
            vg = body.vertex_groups.get(n) or body.vertex_groups.new(name=n)
            for x in np.unique(q):
                if x > 0:
                    vg.add(np.nonzero(q == x)[0].tolist(), float(x), 'REPLACE')

    # ---------- Finger um einen Zylinder ----------
    def _abstand(self, a, b, m, d):
        """Kleinster Abstand der Strecke a–b zur Achse (Punkt m, Richtung d)."""
        P = a + np.linspace(0, 1, 9)[:, None] * (b - a) - m
        return np.linalg.norm(P - (P @ d)[:, None] * d, axis=1).min()

    def faust(self, s, r):
        """Drehungen der Fingerknochen (Welt, Ruhelage der Hand) um einen Griff vom Halbmesser r; Griffmitte in der Hand."""
        key = (s, round(r, 3))
        if key in self.speicher:
            return self.speicher[key]
        h = self.seite[s]
        q, n, u = h['quer'], h['innen'], h['u']
        m = h['grip'] + n * (r + HANDTELLER)
        beuge = q if np.cross(q, u) @ n > 0 else -q          # Drehsinn: Fingerspitzen zur Handfläche
        out = {}
        for name in FINGER:
            g = h['ketten'][name]['punkte']
            R, ort = np.eye(3), g[0]
            for i in range(GLIEDER):
                v = g[i + 1] - g[i]
                w = 0.0
                while w < GRENZEN[i]:
                    ziel = ort + _dreh(beuge, w + 2.0) @ R @ v
                    if self._abstand(ort + 0.35 * (ziel - ort), ziel, m, q) < r + FINGER_R:
                        break
                    w += 2.0
                R = _dreh(beuge, w) @ R
                out[f'{name}{i + 1}{s}'] = R
                ort = ort + R @ v
        out.update(self._daumen(s, r, m, q, n, u, out))
        self.speicher[key] = out, m
        return self.speicher[key]

    def _daumen(self, s, r, m, q, n, u, finger):
        """Daumen von der anderen Seite über Zeige- und Mittelfinger; Suche über vier Winkel."""
        h = self.seite[s]
        g = h['ketten']['thumb']['punkte']
        zeige = h['ketten']['index']['punkte']
        ort, glieder = zeige[0], []
        for i in range(GLIEDER):                              # Lage des gebeugten Zeigefingers
            e = ort + finger[f'index{i + 1}{s}'] @ (zeige[i + 1] - zeige[i])
            glieder.append((ort, e))
            ort = e
        ziel = m + n * (r + FINGER_R + 0.004) + q * ((zeige[0] - m) @ q + 0.004) - u * 0.004
        dv = g[-1] - g[0]
        beuge = np.cross(dv, ziel - g[0])
        beuge /= np.linalg.norm(beuge)
        rng = np.random.default_rng(7)

        def lage(x):
            R = _dreh(n, x[0]) @ _dreh(u, x[1]) @ _dreh(q, x[2])
            Rs, o, pts = [], g[0], [g[0]]
            for i in range(3):
                if i:
                    R = _dreh(R0 @ beuge, x[2 + i]) @ R
                else:
                    R0 = R
                Rs.append(R)
                o = o + R @ (g[i + 1] - g[i])
                pts.append(o)
            return Rs, pts

        def kosten(x):
            Rs, p = lage(x)
            c = 60 * np.linalg.norm(p[3] - ziel) + 15 * abs(self._abstand(p[2], p[3], m, q) - r - FINGER_R - 0.002)
            for i in range(3):
                c += 400 * max(0.0, r + FINGER_R - self._abstand(p[i] + 0.3 * (p[i + 1] - p[i]), p[i + 1], m, q))
                for a, b in glieder:
                    A = p[i] + np.linspace(0, 1, 6)[:, None] * (p[i + 1] - p[i])
                    B = a + np.linspace(0, 1, 6)[:, None] * (b - a)
                    c += 150 * max(0.0, 1.7 * FINGER_R - np.linalg.norm(A[:, None] - B[None], axis=2).min())
            grenze = (40, 60, 40)
            c += sum(0.02 * max(0.0, abs(x[i]) - grenze[i]) for i in range(3))
            c += sum(0.05 * (max(0.0, x[i] - 65) + max(0.0, -5 - x[i])) for i in (3, 4))
            return c + 0.002 * np.abs(x).sum() / 5
        best = np.array([0, 0, 0, 20.0, 20.0])
        cb = kosten(best)
        weite = 40.0
        for i in range(2500):
            x = best + rng.normal(0, weite, 5) * (rng.random(5) < 0.6)
            c = kosten(x)
            if c < cb:
                best, cb = x, c
            weite = 40.0 * (1 - i / 2500) ** 2 + 0.5
        return {f'thumb{i + 1}{s}': R for i, R in enumerate(lage(best)[0])}

    # ---------- Kante und dicker Rundgriff (Griffbrett) ----------
    def kante(self, s):
        """Halb aufgestellte Finger auf einer Leiste: Grundglied vor der Vorderseite, Mittel- und Endglied oben auf.
        Liefert die Drehungen und die Stelle der Hand, die an der Vorderkante oben liegt."""
        h = self.seite[s]
        beuge = h['quer'] if np.cross(h['quer'], h['u']) @ h['innen'] > 0 else -h['quer']
        out = {}
        for name in FINGER:
            for i, w in enumerate((8.0, 92.0, 100.0)):
                out[f'{name}{i + 1}{s}'] = _dreh(beuge, w - 14.0)      # Finger sind in Ruhe schon leicht gebeugt
        for i in range(3):
            out[f'thumb{i + 1}{s}'] = np.eye(3)
        g = h['ketten']['middle']['punkte']
        pip = g[0] + out[f'middle1{s}'] @ (g[1] - g[0])
        return out, pip + (h['innen'] - h['u']) * (FINGER_R + 0.001)

    # ---------- Plan über alle Posen ----------
    def _wo(self, s, posed):
        hand = 'hand' + s
        ruhe = np.array(self.arm.data.bones[hand].matrix_local)
        M = np.array(posed[hand]) @ np.linalg.inv(ruhe)               # Ruhelage → Welt
        return M, M[:3, :3] @ self.seite[s]['grip'] + M[:3, 3]

    def plane(self, posen, fang=FANG, auflage=None, griffwechsel=False):
        """posen = {Name: (posed, linien)}: Welche Requisite hält welche Hand in welcher Pose, und in welcher Richtung?
        Zwischen zwei Posen mit demselben Griff bleibt die Hand daran, auch wenn die Überblendung sie abrücken würde."""
        self.plan, self.sinn, self.auflage, self.wechsel = {}, {}, auflage, set()
        for s in 'LR':
            summe, seiten = {}, {}
            for name, (posed, linien) in posen.items():
                M, g = self._wo(s, posed)
                best = None
                for k, (a, b, r) in enumerate(linien):
                    a, b = np.array(a), np.array(b)
                    lang = np.linalg.norm(b - a)
                    if not (DICK[0] <= r <= DICK[1] or auflage and r == auflage.get('r')) or lang < 0.004:
                        continue
                    d = (b - a) / lang
                    t = float(np.clip((g - a) @ d, 0, lang))
                    e = np.linalg.norm(g - a - t * d)
                    rand = 0.25 * max(0.0, 0.04 - min(t, lang - t))        # lieber der Griff als eine Strebe, die an ihm endet
                    if e < (max(fang, r + 0.03) if auflage else fang) and (best is None or e + rand < best[0] - 1e-4):
                        best = e + rand, k, t / lang, t, lang - t
                        # Liegt die Stange längs der Hand, kippt die Kleinfingerseite zum Unterarm (nicht die Daumenseite)
                        cos = float((M[:3, :3] @ (self.seite[s]['quer'] - 0.3 * self.seite[s]['u'])) @ d)
                self.plan[s, name] = best and best[1:]
                if best:
                    summe[best[1]] = summe.get(best[1], 0.0) + cos
                    if griffwechsel and abs(cos) > 0.25:
                        seiten.setdefault(best[1], set()).add(cos > 0)
            for k, c in summe.items():
                self.sinn[s, k] = 1 if c >= 0 else -1
                if len(seiten.get(k, ())) > 1:                                 # die Hand greift unterwegs um
                    self.wechsel.add((s, k))

    def griff(self, s, von, nach, t):
        """(Requisite, Stelle darauf, Stärke 0–1) zwischen zwei Posen; None = freie Hand. Wandert die Hand auf der
        Requisite weiter als UMGREIFEN, öffnet sie sich unterwegs."""
        a, b = self.plan.get((s, von)), self.plan.get((s, nach))
        if a and b:
            w = abs(1 - 2 * t)
            w = w * w * (3 - 2 * w)
            if a[0] == b[0]:
                # Abstand zum näheren Ende: Ein Band, das sich dehnt, rutscht nicht durch die Hand
                weg = min(abs(b[2] - a[2]), abs(b[3] - a[3]))
                return a[0], a[1] + (b[1] - a[1]) * t, w if weg > UMGREIFEN else 1.0
            return (*(a if t < 0.5 else b)[:2], w)
        if a or b:
            w = 1 - t if a else t
            return (*(a or b)[:2], w * w * (3 - 2 * w)) if w > 0 else None
        return None

    def _leiste(self, s, von, nach, t):
        """Wie fest die Hand auf der Leiste liegt (0–1): in allen Posen beide Hände, außer die auflage nennt hand und posen
        ({Pose: 0–1}, übrige 0)."""
        if not self.auflage or 'z' not in self.auflage or s not in self.auflage.get('hand', 'LR'):
            return 0.0
        posen = self.auflage.get('posen')
        w = 1.0 if posen is None else posen.get(von, 0.0) * (1 - t) + posen.get(nach, 0.0) * t
        return w * w * (3 - 2 * w)

    # ---------- je Bild ----------
    def greife(self, posed, linien, von, nach, t, werte=None):
        """Neue Lage von Arm, Hand und Fingern; linien = [(a, b, r)] der Requisiten dieses Bildes (Welt);
        werte: Pose-Werte faustL/faustR (0 offen, 1 geschlossen; ohne Wert geschlossen)."""
        out = dict(posed)
        for s in 'LR':
            hand = 'hand' + s
            h = self.seite[s]
            ruhe = np.array(self.arm.data.bones[hand].matrix_local)
            M, g = self._wo(s, posed)
            R = M[:3, :3]
            halt = self.griff(s, von, nach, t)
            finger, w = None, 0.0
            Rn, ort = R, M[:3, 3]
            leiste = self._leiste(s, von, nach, t)
            if leiste:                                                     # Leiste mit Vorderkante (y, z)
                w = leiste
                finger, stelle = self.kante(s)
                quer = np.array([1.0, 0, 0]) * (1 if (R @ h['quer'])[0] >= 0 else -1)
                Rn = self._ausrichten(R, h, quer) @ R
                u = Rn @ h['u']
                Rn = _dreh([1, 0, 0], math.degrees(math.atan2(u[1], u[2]))) @ Rn     # Hand senkrecht vor der Leiste
                ort = np.array([g[0], self.auflage['y'], self.auflage['z']]) - Rn @ stelle
                ort[0] = g[0] - (Rn @ h['grip'])[0]
            elif halt and not (self.auflage and 'z' in self.auflage):
                k, stelle, w = halt
                a, b, r = linien[k]
                a, b = np.array(a), np.array(b)
                d = (b - a) / np.linalg.norm(b - a)
                finger, mitte = self.faust(s, r)
                sinn = self.sinn[s, k]
                if (s, k) in self.wechsel:                             # am Übergang löst sich der Griff kurz
                    cos = float((R @ h['quer']) @ d)
                    sinn, x = 1 if cos >= 0 else -1, min(1.0, max(0.0, abs(cos) - 0.35) / 0.5)
                    w *= x * x * (3 - 2 * x)
                Rn = self._ausrichten(R, h, sinn * d) @ R
                if self.auflage:                                       # dicker Rundgriff: Hand liegt schräg oben auf
                    Rn = _dreh([1, 0, 0], self.auflage['neigung']) @ Rn
                ort = a + stelle * (b - a) - Rn @ mitte
            elif not leiste and (werte or {}).get('faust' + s, 0.0) > 0:     # leere Faust, z. B. Boxschlag
                finger, w = self.faust(s, LEERE_FAUST)[0], 1.0
            if finger is not None and w < 1:
                neu = Rn @ h['grip'] + ort
                qa, qb = Matrix(R).to_quaternion(), Matrix(Rn).to_quaternion()
                Rn = np.array(qa.slerp(qb, w).to_matrix())
                ort = g + (neu - g) * w - Rn @ h['grip']
            Mn = np.eye(4)
            Mn[:3, :3], Mn[:3, 3] = Rn, ort
            out[hand] = Matrix(Mn @ ruhe)
            for n in self.knochen:
                if not n.endswith(s):
                    continue
                F = np.eye(3)
                if finger is not None:
                    F, zu = finger[n], w * (werte or {}).get('faust' + s, 1.0)
                    if zu < 1:
                        F = np.array(Quaternion().slerp(Matrix(F).to_quaternion(), zu).to_matrix())
                e = self.eltern[n]
                bezug = Mn if e == hand else np.array(out[e]) @ np.linalg.inv(self.ruhe[e])
                X = np.eye(4)
                X[:3, :3] = Rn @ F @ self.ruhe[n][:3, :3]
                X[:3, 3] = (bezug @ np.append(self.ruhe[n][:3, 3], 1))[:3]
                out[n] = Matrix(X)
            if finger is not None:
                self._arm(s, posed, out, M, Mn, Rn @ R.T)
        return out

    def _arm(self, s, posed, out, M, Mn, dreh):
        """Ober- und Unterarm reichen bis zum neuen Handgelenk (Ellbogen bleibt in seiner Ebene); der Unterarm dreht
        halb mit der Hand um seine Längsachse. Nur wenn der Arm nicht lang genug ist, streckt er sich."""
        ober, unter = 'upperarm' + s, 'forearm' + s
        S = np.array(posed[ober])[:3, 3]
        E = np.array(posed[unter])[:3, 3]
        w0 = (M @ np.append(self.seite[s]['wrist'], 1))[:3]
        w1 = (Mn @ np.append(self.seite[s]['wrist'], 1))[:3]
        a, b, c = np.linalg.norm(E - S), np.linalg.norm(w0 - E), np.linalg.norm(w1 - S)
        ax = (w1 - S) / c
        # Knickrichtung des Ellbogens: aus der alten Lage mitgedreht
        mit = np.array(Vector(w0 - S).rotation_difference(Vector(w1 - S)).to_matrix())
        v = mit @ (E - S)
        v = v - (v @ ax) * ax
        if np.linalg.norm(v) < 1e-5:
            v = np.cross(ax, [1.0, 0, 0])
        v /= np.linalg.norm(v)
        f = max(1.0, c / (a + b))
        a1, b1 = a * f, b * f
        x = (a1 * a1 - b1 * b1 + c * c) / (2 * c)
        En = S + x * ax + math.sqrt(max(0.0, a1 * a1 - x * x)) * v
        for n, alt, neu, kopf in ((ober, E - S, En - S, S), (unter, w0 - E, w1 - En, En)):
            alt, neu = Vector(alt), Vector(neu)
            D = alt.rotation_difference(neu).to_matrix()
            if n == unter:
                qd, achse = Matrix(dreh).to_quaternion(), neu.normalized()
                wink = 2 * math.atan2(Vector((qd.x, qd.y, qd.z)).dot(achse), qd.w)
                wink = (wink + math.pi) % (2 * math.pi) - math.pi
                D = Quaternion(achse, wink / 2).to_matrix() @ D
            out[n] = (Matrix.Translation(Vector(kopf)) @ (D @ posed[n].to_3x3().normalized()).to_4x4()
                      @ Matrix.Scale(neu.length / alt.length, 4, (0, 1, 0)))

    @staticmethod
    def _ausrichten(R, h, z):
        """Drehung (Welt), die die Griffachse der Hand auf z bringt: erst um die Längsachse, dann höchstens HANDGELENK kippen."""
        u, q = R @ h['u'], R @ h['quer']
        zu = z - (z @ u) * u
        dreh = np.eye(3)
        quer = np.linalg.norm(zu)                             # 0: Stange liegt längs der Hand, Drehung unbestimmt
        if quer > 0.1:
            f = min(1.0, (quer - 0.1) / 0.4)
            w = math.degrees(math.atan2(np.cross(q, zu) @ u, q @ zu)) * f * f * (3 - 2 * f)
            dreh = _dreh(u, w)
            q = dreh @ q
        w = math.degrees(math.acos(max(-1.0, min(1.0, q @ z))))
        a = np.cross(q, z)
        if np.linalg.norm(a) > 1e-6 and w > 0.01:
            dreh = _dreh(a / np.linalg.norm(a), min(w, HANDGELENK)) @ dreh
        return dreh


def info_lesen(rig):
    return json.load(open(rig.replace('.blend', '_info.json')))
