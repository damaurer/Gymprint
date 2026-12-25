"""Neubau nach den Bewegungsabläufen (Epic #1861), Muster knee_flexion. Je Übung eine Bewegung a-<slug> nach
docs/bewegungsablaeufe/knee_flexion/<slug>.md; SOLL hält die Werte der Beschreibung fest, bauen.py misst nach.
"""
import math

import geraete as G
from ablauf_lib import ROOT0, body, dir_to, hand_to, joint, on, rest_of, s

M = {}
SPEC = {}
SOLL = {}


def mv(slug, poses, spec, seq, cam, props=(), ground='clamp', soll=None):
    mid = 'a-' + slug[3:]
    M[mid] = dict(cam, anchor=ROOT0, ground=ground, hold='none', props=list(props), poses=poses, seq=seq, slug=slug)
    SPEC[mid] = {'start': spec[0], 'pose': spec[1], 'ruhig': spec[2], 'boden': spec[3]}
    SOLL[mid] = soll or {}


FUSS0 = math.degrees(math.atan(0.15))   # Fußknochen in Ruhe 8,5° gegen die Senkrechte zum Schienbein


def _end(p, bone):
    from lib import fk
    return fk(p, ROOT0)[bone][1]


# ---------- Liegender Beinbeuger (Gerät #1886): Polster 75 cm hoch, Brustteil 15° abwärts, Achse in Kniehöhe rechts ----------
# Im Stand gebaut (Rumpf 15° vor) und auf den Bauch gelegt (tilt gx = 90): Kopf −y, Füße +y. Oberschenkel liegen
# waagerecht auf dem Polster, Kniegelenke 6 cm über der Polsteroberkante, Kniescheiben 2 cm hinter der Kante.
LC_TOP = 0.75
LC_KNEE_Z = LC_TOP + 0.06
LC_KNEE_X = 0.09


def prone_curl(k, griff):
    """Bauchlage auf dem Beinbeuger, Knie k Grad gebeugt (Unterschenkel schwenken nach oben zum Gesäß), Sprunggelenke
    0°, Hände an den Griffen griff = (x, y, z) (links gespiegelt)."""
    from lib import tilt
    p = body((0.0, 0.0, 0.9), 15, head=15)
    p = tilt(p, gx=90)
    p = dict(p, dx=0.0, dy=0.0, dz=0.0)
    for side, out in (('L', 1), ('R', -1)):
        p['thigh' + side] = dir_to('thigh' + side, [out * 0.02, 1.0, -0.06])
    knee = joint(p, 'shinR')
    p = dict(p, dz=LC_KNEE_Z - knee[2])
    t0 = joint(p, 'thighR'), joint(p, 'shinR')
    slope = math.degrees(math.atan2(t0[0][2] - t0[1][2], t0[1][1] - t0[0][1]))   # Oberschenkel fällt zum Knie ab
    r = math.radians(k - slope)
    f = math.radians(k - slope - 90 + FUSS0)
    for side in 'LR':
        p['shin' + side] = dir_to('shin' + side, [0.0, math.cos(r), math.sin(r)])
        p['foot' + side] = dir_to('foot' + side, [0.0, math.cos(f), math.sin(f)])
    for side, out in (('L', 1), ('R', -1)):
        p = hand_to(p, side, [out * griff[0], griff[1], griff[2]], (out * 0.3, -1.0, 0.3))
    return p


def lever_props(pa, bone, achse_x, rolle_ab, seite, breite=0.40, l_seil=0.28, hub=0.30, stapel=(0.30, -0.60), mitte_x=0.0):
    """Hebelarm mit Rolle Ø 12 cm um die Achse durch das Kniegelenk (seitlich bei achse_x), starr am Unterschenkel
    bone: Rolle rolle_ab am Schienbein entlang, seite +1 = hinter dem Unterschenkel (Wade), −1 = davor. Nocke 20 cm
    gegenüber, Seil zur Rolle am Stapel (stapel = x, y), der sich um hub hebt."""
    k = joint(pa, bone)
    a = _end(pa, bone)
    d = [a[i] - k[i] for i in range(3)]
    n = math.sqrt(sum(v * v for v in d))
    d = [v / n for v in d]
    nrm = [0.0, -d[2], d[1]]          # senkrecht zum Schienbein in der Ebene y–z
    c = [k[i] + d[i] * rolle_ab + seite * nrm[i] * 0.105 for i in range(3)]
    ref = [k[i] + d[i] * rolle_ab for i in range(3)]
    out = []
    out.append({'t': 'line', 'from': on(bone, rest_of(pa, bone, [mitte_x - breite / 2, c[1], c[2]])),
                'to': on(bone, rest_of(pa, bone, [mitte_x + breite / 2, c[1], c[2]])), 'r': 0.06, 'color': G.POLSTER})
    out.append(G.rohr(on(bone, rest_of(pa, bone, [achse_x, k[1], k[2]])), on(bone, rest_of(pa, bone, [achse_x, c[1], c[2]])), 0.025))
    out.append(G.rohr(on(bone, rest_of(pa, bone, [achse_x, c[1], c[2]])), on(bone, rest_of(pa, bone, [mitte_x - breite / 2, c[1], c[2]])), 0.02))
    nocke = [achse_x, k[1] - d[1] * 0.20, k[2] - d[2] * 0.20]
    out.append(G.rohr(on(bone, rest_of(pa, bone, [achse_x, k[1], k[2]])), on(bone, rest_of(pa, bone, nocke)), 0.03))
    out.append({'t': 'line', 'from': [achse_x - 0.03, k[1], k[2]], 'to': [achse_x + 0.005, k[1], k[2]], 'r': 0.035, 'color': '#C0262D'})
    sx0, sy0 = stapel
    rolle = [achse_x, sy0, k[2] - 0.20]
    out.append({'t': 'line', 'from': rolle, 'to': on(bone, rest_of(pa, bone, nocke)), 'r': 0.005, 'color': '#0E0F12', 'id': 'seil'})
    ecke = [sx0, sy0, rolle[2]]
    out.append({'t': 'line', 'from': rolle, 'to': ecke, 'r': 0.005, 'color': '#0E0F12'})
    out.append({'t': 'line', 'from': ecke, 'to': [sx0, sy0, 1.37], 'r': 0.005, 'color': '#0E0F12'})
    out.append(G.quader(sx0 - 0.13, sx0 + 0.13, sy0 - 0.10, sy0 + 0.10, 1.40, 1.45, G.SCHWARZ))
    for xx in (sx0 - 0.12, sx0 + 0.12):
        out.append(G.quader(xx - 0.02, xx + 0.02, sy0 - 0.08, sy0 + 0.08, 0.04, 1.42, G.SCHWARZ))
    l0 = math.dist(rolle, nocke)
    for i in range(15):
        z0 = 0.06 + i * 0.026
        out.append(dict(G.quader(sx0 - 0.10, sx0 + 0.10, sy0 - 0.07, sy0 + 0.07, z0, z0 + 0.024, '#22262F'),
                        **({'follow': {'line': 'seil', 'ratio': hub / l_seil, 'l0': round(l0, 4)}} if i >= 9 else {})))
    return out, ref


def liege_beinbeuger(pa, rolle_ab):
    """Liegender Beinbeuger (beinbeuger.md): Polster 130 × 35 cm, Oberkante 75 cm, Brustteil 15° abwärts; Griffe
    senkrecht am Kopfende; Achse rechts in Flucht der Kniegelenke; Stapel vorn links."""
    k = joint(pa, 'shinR')
    hip = joint(pa, 'thighR')
    edge = k[1] - 0.02 - 0.05                        # Kniescheibe 2 cm hinter der unteren Polsterkante (vorn = −y)
    knick = hip[1]
    out = [G.quader(-0.175, 0.175, knick, edge, LC_TOP - 0.07, LC_TOP, G.POLSTER)]
    lb = 1.30 - (edge - knick)                       # Brustteil 15° abwärts
    a = math.radians(15)
    m = [0.0, knick - lb / 2 * math.cos(a), LC_TOP - 0.035 - lb / 2 * math.sin(a)]
    out.append(G.kipp_quader(m, [0.175, lb / 2, 0.035], 15, G.POLSTER))
    out.append(G.quader(-0.10, 0.10, knick - 0.70, edge - 0.05, 0.06, LC_TOP - 0.07, G.SCHWARZ))
    out.append(G.quader(-0.30, 0.30, knick - 1.05, edge + 0.30, 0.0, 0.05, G.SCHWARZ))
    for sx in (-1, 1):                               # Haltegriffe senkrecht neben dem Kopfende, oben 65 cm
        gx, gy = sx * LC_GRIFF[0], LC_GRIFF[1]
        out.append(G.rohr([gx, gy, 0.28], [gx, gy, 0.65], 0.016, '#2A2E37'))
        out.append(G.rohr([gx, gy, 0.30], [sx * 0.10, gy, 0.30], 0.02))
    return out, edge


LC_GRIFF = (0.22, -0.60, 0.40)       # Unterarme senkrecht, Ellbogen 90°
LC_CAM = {'cam': [-3.6, 0.20, 0.80], 'target': [0.0, 0.20, 0.75], 'lens': 46}


def prone_machine(slug, k0, k1, rolle_ab, t, text, soll_extra=None):
    pa, pb = prone_curl(k0, LC_GRIFF), prone_curl(k1, LC_GRIFF)
    pv = prone_curl((k0 + k1) / 2, LC_GRIFF)
    bank, edge = liege_beinbeuger(pa, rolle_ab)
    lev, _ = lever_props(pa, 'shinR', -LC_KNEE_X - 0.17, rolle_ab, 1, stapel=(0.30, joint(pa, 'thighR')[1] - 1.20))
    soll = {'A': {'knieL': (k0, 3), 'knieR': (k0, 3), 'ellbogenL': (90, 8), 'ellbogenR': (90, 8)},
            'B': {'knieL': (k1, 3), 'knieR': (k1, 3)}}
    mv(slug, {'A': pa, 'B': pb, 'V': pv}, text,
       seq=[['A', 'B', s(t[0]), ['V']], ['B', 'B', s(t[1])], ['B', 'A', s(t[2]), ['V']]],
       cam=LC_CAM, ground='none', props=bank + lev, soll=soll)


prone_machine('ex-leg-curl', 10, 120, 0.355, (1.2, 0.5, 2.3),
              ('Bauchlage auf dem liegenden Beinbeuger (Polster 75 cm, Becken im 15°-Knick), Kniescheiben 2 cm hinter der '
               'Polsterkante, Kniegelenke in Flucht der Achse, Rolle 5 cm über den Fersen hinter den Unterschenkeln, '
               'Hände an den Griffen am Kopfende.',
               {'A': 'Knie 10° gebeugt, Unterschenkel unter der Rolle, Zehen zum Boden.',
                'B': 'Knie 120° gebeugt, Unterschenkel 30° über die Senkrechte zum Gesäß; gehalten.'},
               'Becken auf dem Polster, Rumpf, Kopf, Arme; Sprunggelenke 0°.', 'Rumpf, Becken und Oberschenkel auf dem Polster.'))
prone_machine('ex-leg-curls-laying', 5, 125, 0.375, (1.2, 0.5, 2.3),
              ('Bauchlage auf dem liegenden Beinbeuger, Kniescheiben 2 cm hinter der Polsterkante, Rolle direkt über den '
               'Fersen, Hände an den vorderen Griffen.',
               {'A': 'Knie 5° gebeugt, Zehen zum Boden.', 'B': 'Knie 125° gebeugt, Fersen nahe am Gesäß; gehalten.'},
               'Becken auf dem Polster, Rumpf, Kopf, Arme.', 'Rumpf, Becken und Oberschenkel auf dem Polster.'))
prone_machine('ex-legcurl', 0, 120, 0.34, (1.3, 1.0, 2.2),
              ('Bauchlage auf dem liegenden Beinbeuger (15°-Knick), Beine gestreckt, Kniescheiben 2 cm hinter der Kante, '
               'Rolle 6 cm über den Fersen, Hände an den seitlichen Griffen.',
               {'A': 'Knie gestreckt (0°), Zehen gerade nach unten.', 'B': 'Knie 120° gebeugt; 1 s gehalten.'},
               'Oberschenkel und Becken auf dem Polster, Rumpf, Kopf, Arme.', 'Rumpf, Becken und Oberschenkel auf dem Polster.'))


def sag(alpha):
    """Richtung in der Sagittalebene, alpha Grad aus der Senkrechten nach unten zur Vorderseite gedreht (vorn = −y)."""
    r = math.radians(alpha)
    return [0.0, -math.sin(r), -math.cos(r)]


# ---------- ex-seated-leg-curl (#1939): sitzender Beinbeuger, Sitz 55 cm, Lehne 15° zurück ----------
SC_SEAT = 0.55
SC_HIP_Z, SC_KNEE_Z = SC_SEAT + 0.09, SC_SEAT + 0.06


def seated_curl(k, griff):
    p = body((0.0, 0.0, SC_HIP_Z), -15, head=0)
    for side, out in (('L', 1), ('R', -1)):
        hip = joint(p, 'thigh' + side)
        knee = [out * 0.09, hip[1] - 0.449, SC_KNEE_Z]
        d = [knee[i] - hip[i] for i in range(3)]
        p['thigh' + side] = dir_to('thigh' + side, d)
        tilt = math.degrees(math.atan2(-d[2], math.hypot(d[0], d[1])))
        a = 90 - tilt - k                                   # Unterschenkel aus der Senkrechten nach vorn
        p['shin' + side] = dir_to('shin' + side, sag(a))
        p['foot' + side] = dir_to('foot' + side, sag(a + 90 - FUSS0))
    for side, out in (('L', 1), ('R', -1)):
        p = hand_to(p, side, [out * 0.25, griff[0], griff[1]], (out * 0.6, 0.6, -0.3))
    return p


SC_GRIFF = (-0.05, 0.585)


def sitz_beinbeuger(pa):
    """Sitzender Beinbeuger (beinbeuger.md): Sitz 40 × 40 cm, 55 cm hoch, Lehne 15° zurück, Oberschenkelrolle Ø 12 cm
    quer über den Oberschenkeln 5 cm hinter den Kniescheiben, Seitengriffe."""
    kr = joint(pa, 'shinR')
    front, back = kr[1] + 0.085, 0.13
    out = [G.quader(-0.20, 0.20, front, back, SC_SEAT - 0.07, SC_SEAT, G.POLSTER),
           G.quader(-0.10, 0.10, front + 0.08, back - 0.05, 0.06, SC_SEAT - 0.07, G.SCHWARZ),
           G.quader(-0.35, 0.40, front - 0.15, 0.75, 0.0, 0.06, G.SCHWARZ)]
    a = math.radians(15)
    mitte = [0.0, back + 0.04 + 0.30 * math.sin(a), SC_SEAT + 0.30 * math.cos(a)]
    out.append(G.kipp_quader(mitte, [0.19, 0.04, 0.30], -15, G.POLSTER))
    out.append(G.kipp_quader([0.0, mitte[1] + 0.06, mitte[2] - 0.05], [0.05, 0.03, 0.30], -15))
    ry, rz = kr[1] + 0.07, SC_SEAT + 0.15 + 0.06               # auf den Oberschenkeln (rund 15 cm dick)
    out.append({'t': 'line', 'from': [-0.20, ry, rz], 'to': [0.20, ry, rz], 'r': 0.06, 'color': G.POLSTER})
    out.append(G.rohr([0.24, ry, rz], [0.20, ry, rz], 0.025))
    out.append(G.rohr([0.24, ry, rz], [0.24, ry + 0.05, SC_SEAT - 0.05], 0.025))
    for sx in (-1, 1):
        gx = sx * 0.25
        out.append(G.rohr([gx, SC_GRIFF[0] - 0.12, SC_GRIFF[1]], [gx, back, SC_GRIFF[1]], 0.016, '#2A2E37'))
        out.append(G.rohr([gx, back, SC_GRIFF[1]], [sx * 0.10, back, SC_SEAT - 0.10], 0.018))
    return out


sc_a = seated_curl(5, SC_GRIFF)
sc_b = seated_curl(110, SC_GRIFF)
_lev, _ = lever_props(sc_a, 'shinR', -0.09 - 0.17, 0.355, 1, stapel=(0.30, 0.50))
mv('ex-seated-leg-curl', {'A': sc_a, 'B': sc_b, 'V': seated_curl(57, SC_GRIFF)},
   ('Sitz des sitzenden Beinbeugers 55 cm, Rücken an der 15° zurückgeneigten Lehne, Oberschenkelrolle über den Knien, '
    'Beine fast gestreckt waagerecht nach vorn auf der Unterschenkelrolle (6 cm über den Fersen), Hände an den '
    'Seitengriffen.',
    {'A': 'Knie 5° gebeugt, Unterschenkel waagerecht nach vorn, Zehen nach oben.',
     'B': 'Knie 110° gebeugt, Fersen 14 cm hinter der Senkrechten unter dem Knie; 1 s gehalten.'},
    'Becken, Rumpf an der Lehne, Kopf, Arme; Oberschenkel unter der Rolle.', 'Gesäß und Oberschenkel auf dem Sitz.'),
   seq=[['A', 'B', s(1.3), ['V']], ['B', 'B', s(1.0)], ['B', 'A', s(2.2), ['V']]],
   cam={'cam': [-3.4, -0.30, 0.70], 'target': [0.0, -0.30, 0.75], 'lens': 46}, ground='none',
   props=sitz_beinbeuger(sc_a) + _lev,
   soll={'A': {'knieL': (5, 3), 'knieR': (5, 3), 'rumpf': (-15, 3)}, 'B': {'knieL': (110, 3), 'knieR': (110, 3)}})


# ---------- ex-standing-leg-curl-machine (#1940): stehender Beinbeuger einbeinig rechts ----------
# Linker Fuß auf der Standplatte (10 cm), Knie 10°; Rumpf 20° vor an der Brustplatte (125 cm); rechter Oberschenkel 15°
# gebeugt am senkrechten Polster, Knie 0° bis 125°, Ferse unter der Rolle; Hände an den Griffen (110 cm).
ST_PLATE = 0.10
ST_ANKLE_Z = ST_PLATE + 0.073


def standing_curl(k, griff, lean=20, thigh=15, pole=(0.6, 0.3, -0.5)):
    from ablauf_lib import ankle_to
    p = body((0.0, 0.0, 1.0), lean)
    hl = joint(p, 'thighL')
    p = ankle_to(p, 'L', [hl[0], hl[1] + 0.02, ST_ANKLE_Z])
    from messung import winkel

    def at(dz):
        q = dict(p, dz=dz)
        h = joint(q, 'thighL')
        return ankle_to(q, 'L', [h[0], h[1] + 0.02, ST_ANKLE_Z])
    lo, hi = p['dz'] - 0.10, p['dz'] + 0.10      # Hüfthöhe so, dass das Standbein 10° gebeugt ist
    for _ in range(40):
        m = (lo + hi) / 2
        lo, hi = (lo, m) if winkel(at(m), ROOT0)[0]['knieL'] < 10 else (m, hi)
    p = at((lo + hi) / 2)
    p['thighR'] = dir_to('thighR', sag(thigh))
    p['shinR'] = dir_to('shinR', sag(thigh - k))
    p['footR'] = dir_to('footR', sag(thigh - k + 90 - FUSS0))
    for side, out in (('L', 1), ('R', -1)):
        p = hand_to(p, side, [out * griff[0], griff[1], griff[2]], (out * pole[0], pole[1], pole[2]))
    return p


STC_GRIFF = (0.22, -0.40, 1.10)


def steh_beinbeuger(pa, griff=None, neigung=20):
    """Stehender Beinbeuger (beinbeuger.md): Standplatte 40 × 30 × 10 cm, Oberschenkelpolster 20 × 15 cm senkrecht vor
    dem rechten Oberschenkel (Unterkante 5 cm über dem Knie), Brustpolster 125 cm, Griffe 110 cm."""
    kr = joint(pa, 'shinR')
    hr = joint(pa, 'thighR')
    al = _end(pa, 'shinL')
    out = [G.quader(al[0] - 0.20, al[0] + 0.20, al[1] - 0.20, al[1] + 0.10, 0.0, ST_PLATE, G.SCHWARZ)]
    # Oberschenkelpolster: Mitte 12,5 cm über dem Kniegelenk am Oberschenkel, vor dem Bein
    d = [hr[i] - kr[i] for i in range(3)]
    n = math.sqrt(sum(v * v for v in d))
    d = [v / n for v in d]
    c = [kr[0], kr[1] + d[1] * 0.125 - 0.10, kr[2] + d[2] * 0.125]
    out.append(G.kipp_quader(c, [0.10, 0.03, 0.075], -15, G.POLSTER))
    griff = griff or STC_GRIFF
    sh = joint(pa, 'upperchest')
    r = math.radians(neigung)
    brust = [0.0, sh[1] - 0.16 * math.cos(r), sh[2] - 0.16 * math.sin(r) - 0.05] if neigung > 25 else [0.0, sh[1] - 0.16, 1.25]
    out.append(G.kipp_quader(brust, [0.15, 0.03, 0.12], neigung, G.POLSTER))
    out.append(G.rohr([0.0, brust[1] - 0.05, 1.20], [0.0, brust[1] - 0.25, 0.06], 0.035))
    out.append(G.rohr([c[0], c[1] - 0.04, c[2]], [0.0, brust[1] - 0.20, c[2] + 0.05], 0.025))
    for sx in (-1, 1):
        out.append(G.rohr([sx * griff[0], griff[1] - 0.10, griff[2]], [sx * griff[0], griff[1] + 0.10, griff[2]], 0.016, '#2A2E37'))
        out.append(G.rohr([sx * griff[0], griff[1] - 0.10, griff[2]], [0.0, brust[1] - 0.10, griff[2]], 0.018))
    out.append(G.quader(-0.30, 0.30, brust[1] - 0.45, al[1] + 0.20, 0.0, 0.04, G.SCHWARZ))
    return out


stc_a = standing_curl(0, STC_GRIFF)
stc_b = standing_curl(125, STC_GRIFF)
_lev, _ = lever_props(stc_a, 'shinR', -0.07 - 0.13, 0.39, 1, breite=0.16, stapel=(0.30, -0.75), mitte_x=-0.07)
mv('ex-standing-leg-curl-machine', {'A': stc_a, 'B': stc_b, 'V': standing_curl(62, STC_GRIFF)},
   ('Stand im stehenden Beinbeuger: linker Fuß auf der Standplatte (Knie 10°), Brust am Brustpolster (Rumpf 20° vor), '
    'rechter Oberschenkel 15° gebeugt am Polster, Knie gestreckt, Fersenrolle über der rechten Ferse, Hände an den Griffen.',
    {'A': 'Rechtes Knie gestreckt, Fuß hängt über der Plattform.',
     'B': 'Rechtes Knie 125° gebeugt, Ferse nahe am Gesäß; kurz gehalten.'},
    'Rumpf am Brustpolster, Becken, Standbein, rechter Oberschenkel am Polster.', 'Linker Fuß auf der Standplatte.'),
   seq=[['A', 'B', s(1.2), ['V']], ['B', 'B', s(0.5)], ['B', 'A', s(2.3), ['V']]],
   cam={'cam': [-3.6, -0.15, 1.00], 'target': [0.0, -0.10, 0.90], 'lens': 46}, ground='none',
   props=steh_beinbeuger(stc_a) + _lev,
   soll={'A': {'knieL': (10, 2), 'knieR': (0, 3), 'beugungR': (15, 3), 'rumpf': (20, 3)},
         'B': {'knieR': (125, 3), 'beugungR': (15, 3)}})


# ---------- Nordic Curl (#1936) und Floor Glute-Ham Raise (#1929): Kniestand, Fersen fest, Körper als Brett nach vorn ----------
# Wie der Reverse Nordic (ablauf_knee_extension.kneel_lean) mit negativem Winkel: die Linie Knie–Hüfte–Schulter kippt
# nach vorn, die Kniebeugung nimmt dabei ab (Oberschenkel 70° vor: Knie 20° gebeugt). Zuletzt fällt der Körper in die
# Hände (Liegestütz unten, Brust 8 cm über der Matte) und drückt sich kurz ab.
import ablauf_knee_extension as KE  # noqa: E402

ZEHEN_AUF = (0.0, 0.94, -0.35)        # Zehen aufgestellt


def chest_hands(p):
    """Hände vor der Brust, Handflächen nach vorn, Ellbogen gebeugt neben den Rippen."""
    for side in 'LR':
        p = hand_body(p, side, (0.16, -0.14, 0.10), (-0.2, -1.0, 0.4), hand=(0.2, 1.0, 0.0))
    return p


def floor_hands(hand_y, push=False):
    def arms(p):
        for side, out in (('L', 1), ('R', -1)):
            p = hand_to(p, side, [out * 0.27, hand_y, 0.035], (out * 0.4, 1.0, 0.5), hand=[0.0, -1.0, -0.05])
        return p
    return arms


def kneel_fwd(theta, arms):
    return KE.kneel_lean(-theta, foot=ZEHEN_AUF, arms=arms)


def _shoulder_z(theta):
    return joint(kneel_fwd(theta, lambda q: q), 'upperarmR')[2]


def theta_for_shoulder(z):
    lo, hi = 60.0, 89.0
    for _ in range(40):
        m = (lo + hi) / 2
        lo, hi = (m, hi) if _shoulder_z(m) > z else (lo, m)
    return (lo + hi) / 2


def halterung(y, z=0.14):
    """Feste, gepolsterte Kante quer über den Fersen (Unterkante 10 cm über dem Boden) auf zwei Böcken."""
    return [{'t': 'line', 'from': [-0.30, y, z], 'to': [0.30, y, z], 'r': 0.04, 'color': G.POLSTER},
            G.quader(-0.36, -0.30, y - 0.10, y + 0.10, 0.0, z + 0.02, G.SCHWARZ),
            G.quader(0.30, 0.36, y - 0.10, y + 0.10, 0.0, z + 0.02, G.SCHWARZ)]


from ablauf_lib import hand_body  # noqa: E402


def nordic(slug, theta_max, hand_y, t_sink, text):
    th_d = theta_for_shoulder(0.165)                  # Brust 8 cm über der Matte
    pa = kneel_fwd(0, chest_hands)
    pv = kneel_fwd(theta_max / 2, chest_hands)
    pb = kneel_fwd(theta_max, chest_hands)
    pc = kneel_fwd((theta_max + th_d) / 2 + 4, floor_hands(hand_y))
    pd = kneel_fwd(th_d, floor_hands(hand_y))
    pe = kneel_fwd(theta_max * 0.6, chest_hands)
    ank = _end(pa, 'shinR')
    mv(slug, {'A': pa, 'V': pv, 'B': pb, 'C': pc, 'D': pd, 'E': pe}, text,
       seq=[['A', 'B', s(t_sink), ['V']], ['B', 'C', s(0.3)], ['C', 'D', s(0.5)], ['D', 'A', s(2.0), ['E']]],
       cam={'cam': [-3.4, -0.40, 0.50], 'target': [0.0, -0.40, 0.55], 'lens': 46}, ground='floor',
       props=[G.matte((0.0, -0.20), laengs='y')] + halterung(ank[1] + 0.02),
       soll={'A': {'knieL': (90, 3), 'knieR': (90, 3), 'huefteR': (0, 4), 'rumpf': (0, 3)},
             'B': {'knieL': (90 - theta_max, 3), 'knieR': (90 - theta_max, 3), 'huefteR': (0, 4)},
             'D': {'ellbogenL': (130, 10), 'ellbogenR': (130, 10), 'schulterR': (None, None, 16.5)}})


nordic('ex-nordiccurl', 70, -0.80, 3.7,
       ('Kniestand auf der weichen Matte, Fersen unter einer festen Halterung (10 cm über dem Boden), Zehen aufgestellt, '
        'Oberschenkel und Rumpf senkrecht, Hände vor der Brust.',
        {'A': 'Kniestand aufrecht, Knie 90°.',
         'B': 'Körper als Gerade 70° nach vorn gekippt (Knie 20° gebeugt), Schultern 92 cm vor und 33 cm über den Knien.',
         'C': 'Der Körper fällt das letzte Stück, die Hände landen etwas breiter als die Schultern 80 cm vor den Knien.',
         'D': 'Abgefangen: Ellbogen 130° gebeugt, Brust 8 cm über der Matte; Abdruck und zurück in den Kniestand.'},
        'Hüfte gestreckt, Knie und Füße fixiert.', 'Knie und Schienbeine auf der Matte, Fersen unter der Halterung.'))
nordic('ex-floor-glute-ham-raise', 75, -0.80, 2.7,
       ('Kniestand auf der Matte, Fersen unter einer festen Kante (z. B. beladene Langhantel, 10 cm über dem Boden), '
        'Zehen aufgestellt, Oberschenkel und Rumpf senkrecht, Hände vor der Brust.',
        {'A': 'Kniestand aufrecht, Knie 90°, Hüfte gestreckt.',
         'B': 'Körper als Gerade 75° nach vorn gekippt (Knie 15° gebeugt).',
         'C': 'Die Hände strecken sich vor und landen 80 cm vor den Knien.',
         'D': 'Brust 8 cm über der Matte, Ellbogen 130° gebeugt; Abdruck, die Beinbeuger ziehen den Körper zurück.'},
        'Hüfte gestreckt (kein Einknicken), Knie und Füße fixiert.', 'Knie und Schienbeine auf der Matte.'))


# ---------- ex-standing-leg-curl (#1941): stehender Beinbeuger, Rumpf 40° vor, Oberschenkel 10° vor der Senkrechten ----------
SL_GRIFF = (0.22, -0.48, 1.00)        # Ellbogen 90°
SL_POLE = (0.6, 0.6, -0.4)
sl2_a = standing_curl(0, SL_GRIFF, 40, 10, SL_POLE)
sl2_b = standing_curl(120, SL_GRIFF, 40, 10, SL_POLE)
_lev, _ = lever_props(sl2_a, 'shinR', -0.07 - 0.13, 0.36, 1, breite=0.16, stapel=(0.30, -0.85), mitte_x=-0.07)
mv('ex-standing-leg-curl', {'A': sl2_a, 'B': sl2_b, 'V': standing_curl(60, SL_GRIFF, 40, 10, SL_POLE)},
   ('Stand im stehenden Beinbeuger, Rumpf 40° vorgeneigt auf dem Brustpolster, linker Fuß auf der Standplatte (Knie '
    '10°), rechter Oberschenkel 10° vor der Senkrechten am Polster, Knie gestreckt, Fersenrolle 6 cm über der Ferse, '
    'Hände an den Griffen (Ellbogen 90°).',
    {'A': 'Rechtes Knie gestreckt, Fuß hängt, Zehen nach unten.', 'B': 'Rechtes Knie 120° gebeugt; 1 s gehalten.'},
    'Rumpf am Polster, Becken, Standbein, rechter Oberschenkel am Polster.', 'Linker Fuß auf der Standplatte.'),
   seq=[['A', 'B', s(1.3), ['V']], ['B', 'B', s(1.0)], ['B', 'A', s(2.2), ['V']]],
   cam={'cam': [-3.6, -0.15, 0.80], 'target': [0.0, -0.10, 0.85], 'lens': 46}, ground='none',
   props=steh_beinbeuger(sl2_a, SL_GRIFF, 40) + _lev,
   soll={'A': {'knieL': (10, 2), 'knieR': (0, 3), 'beugungR': (10, 3), 'rumpf': (40, 3), 'ellbogenR': (90, 8)},
         'B': {'knieR': (120, 3), 'beugungR': (10, 3)}})


# ---------- ex-leg-lift (#1933): Stand an der Stuhllehne, rechtes Knie beugt sich bei senkrechtem Oberschenkel ----------
LL_LEHNE_Y = -0.31      # Lehne 31 cm vor der Hüfte: weiter weg (Beschreibung 40 cm) erreichen die Hände sie nicht mit 20° Ellbogen


def leg_lift(k):
    from ablauf_lib import ankle_to
    p = body((0.0, 0.0, 0.8985), 0)
    p = ankle_to(p, 'L', [0.15, -0.01, 0.05])
    p = ankle_to(p, 'R', [-0.15, -0.01, 0.05]) if k == 0 else p
    if k:
        p0 = ankle_to(dict(p), 'R', [-0.15, -0.01, 0.05])
        p['thighR'] = p0['thighR']
        p['shinR'] = dir_to('shinR', sag(-k))
        p['footR'] = dir_to('footR', sag(-k + 90 - FUSS0))
    for side, out in (('L', 1), ('R', -1)):
        p = hand_to(p, side, [out * 0.20, LL_LEHNE_Y, 0.905], (out * 0.6, 0.6, -0.4))
    return p


ll_a, ll_b = leg_lift(0), leg_lift(100)
mv('ex-leg-lift', {'A': ll_a, 'B': ll_b, 'V': leg_lift(50)},
   ('Stand hinter einer Stuhllehne (90 cm), Füße 30 cm auseinander, beide Hände auf der Lehne (Ellbogen 20°).',
    {'A': 'Beide Beine gestreckt, Füße flach.',
     'B': 'Rechtes Knie 100° gebeugt, Oberschenkel senkrecht neben dem linken, Ferse hinter dem Körper 55 cm hoch; kurz gehalten.'},
    'Becken, Rumpf, Standbein, Hände auf der Lehne; rechter Oberschenkel bleibt senkrecht.', 'Linker Fuß flach.'),
   seq=[['A', 'B', s(1.0), ['V']], ['B', 'B', s(0.5)], ['B', 'A', s(2.0), ['V']]],
   cam={'cam': [-3.6, -0.10, 0.70], 'target': [0.0, -0.10, 0.85], 'lens': 46},
   props=G.stuhl_vorn((0.0, LL_LEHNE_Y - 0.02)),
   soll={'A': {'knieL': (0, 3), 'knieR': (0, 3), 'ellbogenL': (20, 5), 'ellbogenR': (20, 5)},
         'B': {'knieR': (100, 3), 'beugungR': (0, 3), 'knieL': (0, 3)}})


# ---------- ex-prone-manual-hamstring (#1937): Bauchlage auf der Matte, rechtes Knie 0° bis 120° ----------
PF_FUSS = 31.0          # Fuß 31° unter der Waagerechten: Fußspitzen liegen auf (Sprunggelenk 59° gestreckt)
def prone_floor(k):
    from lib import tilt
    p = body((0.0, 0.0, 0.9), 0, head=-12)                # Stirn auf den Händen: Kopf leicht angehoben
    for side, out in (('L', 1), ('R', -1)):
        p['thigh' + side] = dir_to('thigh' + side, [out * 0.03, 0.0, -1.0])
        p['shin' + side] = dir_to('shin' + side, [out * 0.03, 0.0, -1.0])
    p = tilt(p, gx=90)
    p = dict(p, dx=0.0, dy=0.0, dz=0.0)
    p = dict(p, dz=0.11 - joint(p, 'thighR')[2])
    b = math.radians(PF_FUSS)
    for side in 'LR':                                     # Fußspitzen liegen auf der Matte
        p['foot' + side] = dir_to('foot' + side, [0.0, math.cos(b), -math.sin(b)])
    if k:
        f = min(1.0, k / 40.0)                              # Fuß geht schnell auf 0°
        p['shinR'] = dir_to('shinR', [0.0, math.cos(math.radians(k)), math.sin(math.radians(k))])
        fa = (k - 90 + FUSS0) * f - PF_FUSS * (1 - f)
        p['footR'] = dir_to('footR', [0.0, math.cos(math.radians(fa)), math.sin(math.radians(fa))])
    hk, hd = joint(p, 'head'), _end(p, 'head')
    sy = hk[1] + (hd[1] - hk[1]) * 0.55                      # Stirn: gut die Hälfte vom Hals zum Scheitel
    for side, out in (('L', 1), ('R', -1)):
        p = hand_to(p, side, [out * 0.03, sy, 0.035 + (0.03 if side == 'L' else 0.0)], (out * 1.0, 0.2, -0.6),
                    hand=[-out * 1.0, 0.0, 0.0])
    return p


pm_a, pm_b = prone_floor(0), prone_floor(120)
mv('ex-prone-manual-hamstring', {'A': pm_a, 'B': pm_b, 'V': prone_floor(50)},
   ('Bauchlage auf der Matte, Stirn auf den übereinandergelegten Händen, Ellbogen seitlich am Boden, Beine gestreckt '
    'hüftbreit, Fußspitzen auf der Matte.',
    {'A': 'Beine gestreckt am Boden.', 'B': 'Rechtes Knie 120° gebeugt, Fuß rechtwinklig; oben gehalten.'},
    'Becken flach, Oberkörper, Kopf auf den Händen, linkes Bein.', 'Ganze Körpervorderseite auf der Matte.'),
   seq=[['A', 'B', s(2.5), ['V']], ['B', 'B', s(0.5)], ['B', 'A', s(3.0), ['V']]],
   cam={'cam': [-3.4, 0.25, 0.40], 'target': [0.0, 0.25, 0.30], 'lens': 40}, ground='floor',
   props=[G.matte((0.0, 0.20), laengs='y')],
   soll={'A': {'knieL': (0, 3), 'knieR': (0, 3)}, 'B': {'knieR': (120, 3), 'knieL': (0, 3)}})


# ---------- ex-seated-band-hamstring-curl (#1938): Sitz auf der Flachbank, Band vom Pfosten hinter die Achillessehnen ----------
# Oberschenkel liegen waagerecht auf der Bank (Vorderkante unter der Oberschenkelmitte); bei gestreckten Knien stehen
# die Fersen daher 45 cm hoch (Beschreibung: 12 cm, das ginge nur mit schräg abfallenden Oberschenkeln).
SB_TOP = 0.44
SB_HIP_Z = SB_TOP + 0.09


def seated_band(k):
    f = k / 110.0
    lean = 10 + 10 * f
    lift = 5.0 * f                                           # Becken rollt zurück: Knie heben sich 4 cm
    p = body((0.0, 0.0, SB_HIP_Z), -lean, head=-lean + 10 * f)
    for side, out in (('L', 1), ('R', -1)):
        p['thigh' + side] = dir_to('thigh' + side, [out * 0.03, -math.cos(math.radians(lift)), math.sin(math.radians(lift))])
        a = 90 + lift - k                                     # Unterschenkel aus der Senkrechten nach vorn
        p['shin' + side] = dir_to('shin' + side, sag(a))
        p['foot' + side] = dir_to('foot' + side, sag(a + 90 - FUSS0))
    for side, out in (('L', 1), ('R', -1)):
        p = hand_to(p, side, [out * 0.22, 0.10, SB_TOP + 0.02], (out * 0.5, 1.0, -0.2), hand=[0.0, -0.3, -1.0])
    return p


sb_a, sb_b = seated_band(0), seated_band(110)
SB_POST_Y = joint(sb_a, 'thighR')[1] - 0.225 - 1.50          # 150 cm vor der Bankvorderkante


def band_achilles(pa, post):
    """Loop-Band vom Pfosten (10 cm hoch) als Schlaufe hinter beide Achillessehnen."""
    out, ends = [], []
    for side in 'LR':
        a = _end(pa, 'shin' + side)
        k = joint(pa, 'shin' + side)
        d = [k[i] - a[i] for i in range(3)]
        n = math.sqrt(sum(v * v for v in d))
        nrm = [0.0, -d[2] / n, d[1] / n]                       # senkrecht zum Schienbein
        if nrm[1] < 0:
            nrm = [-v for v in nrm]                           # hinten = +y
        e = [a[i] + d[i] / n * 0.04 + nrm[i] * 0.045 for i in range(3)]
        ends.append(on('shin' + side, rest_of(pa, 'shin' + side, e)))
        out.append({'t': 'line', 'from': [post[0] + (0.01 if side == 'L' else -0.01), post[1] + 0.04, post[2]],
                    'to': ends[-1], 'r': 0.006, 'band': True})
    out.append({'t': 'line', 'from': ends[0], 'to': ends[1], 'r': 0.006, 'band': True})
    return out


mv('ex-seated-band-hamstring-curl', {'A': sb_a, 'B': sb_b, 'V': seated_band(55)},
   ('Sitz auf einer quer stehenden Flachbank (44 cm), Oberschenkel auf dem Polster (Vorderkante unter der '
    'Oberschenkelmitte), Beine gestreckt nach vorn, Loop-Band vom Pfosten (10 cm hoch, 150 cm vor der Bank) hinter '
    'beiden Achillessehnen, Rumpf 10° zurück, Hände an den Bankkanten.',
    {'A': 'Knie gestreckt, Band leicht gespannt.',
     'B': 'Knie 110° gebeugt, Fersen unter der Bankvorderkante; Rumpf 20° zurück, Knie 4 cm höher; kurz gehalten.'},
    'Gesäß auf der Bank, Arme, Kopf in Linie.', 'Gesäß auf der Bank.'),
   seq=[['A', 'B', s(1.3), ['V']], ['B', 'B', s(0.5)], ['B', 'A', s(2.2), ['V']]],
   cam={'cam': [-3.6, -0.55, 0.50], 'target': [0.0, -0.75, 0.55], 'lens': 40}, ground='none',
   props=G.flachbank(0.0, joint(sb_a, 'thighR')[1] - 0.225 + 0.145, SB_TOP, laengs='x')
   + band_achilles(sb_a, [0.0, SB_POST_Y, 0.10])
   + [G.rohr([0.0, SB_POST_Y, 0.0], [0.0, SB_POST_Y, 1.20], 0.04), G.quader(-0.15, 0.15, SB_POST_Y - 0.15, SB_POST_Y + 0.15, 0.0, 0.015, G.SCHWARZ)],
   soll={'A': {'knieL': (0, 3), 'knieR': (0, 3), 'rumpf': (-10, 3)},
         'B': {'knieL': (110, 3), 'knieR': (110, 3), 'rumpf': (-20, 3)}})


# ---------- Rückenlage mit Brücke (#1927 Ball, #1928 Gleiter) ----------
# Im Stand gebaut und auf den Rücken gelegt (tilt gx = −90 − alpha: Kopf +y, Füße −y). alpha = Neigung der Linie
# Schulter–Hüfte–Knie (Becken oben). Schultergelenke 7 cm über dem Boden, Arme gestreckt neben dem Körper.
SU_SHOULDER_Z = 0.095     # so liegt der Rücken ohne Bodenkorrektur auf (Ball bleibt am Boden)


def supine(alpha, flat_thigh=None, hip_flex=0.0):
    from lib import tilt
    p = body((0.0, 0.0, 0.9), 0, head=alpha)                 # Kopf bleibt auf dem Boden
    p = tilt(p, gx=-90 - alpha)
    p = dict(p, dx=0.0, dy=0.0, dz=0.0)
    sh = joint(p, 'upperarmR')
    p = dict(p, dy=-sh[1], dz=SU_SHOULDER_Z - sh[2])
    for side, out in (('L', 1), ('R', -1)):                  # Arme gestreckt auf dem Boden, Handflächen unten
        for b in ('upperarm', 'forearm'):
            p[b + side] = dir_to(b + side, [out * 0.16, -1.0, -0.04])
        p['hand' + side] = dir_to('hand' + side, [out * 0.12, -1.0, -0.06])
    if flat_thigh is not None:                               # Oberschenkel um flat_thigh über die Waagerechte gehoben
        b = math.radians(flat_thigh)
        for side, out in (('L', 1), ('R', -1)):
            p['thigh' + side] = dir_to('thigh' + side, [out * 0.02, -math.cos(b), math.sin(b)])
    return p


def shin_to_floor(p, ankle_z, foot_pitch, toward=-1):
    """Unterschenkel vom Knie hinunter bis zur Höhe ankle_z, zur Fußseite (−y) hin; Fuß foot_pitch Grad über der
    Waagerechten nach −y."""
    for side in 'LR':
        k = joint(p, 'shin' + side)
        drop = k[2] - ankle_z
        hz = math.sqrt(max(0.0, 0.402 ** 2 - drop ** 2))
        p['shin' + side] = dir_to('shin' + side, [0.0, toward * hz, -drop])
        f = math.radians(foot_pitch)
        p['foot' + side] = dir_to('foot' + side, [0.0, -math.cos(f), math.sin(f)])
    return p


def _bis(f, lo, hi, n=40):
    flo = f(lo)
    for _ in range(n):
        m = (lo + hi) / 2
        fm = f(m)
        lo, hi, flo = (m, hi, fm) if (fm > 0) == (flo > 0) else (lo, m, flo)
    return (lo + hi) / 2


def _knee(p):
    from messung import winkel
    return winkel(p, ROOT0)[0]['knieR']


GL_ANK, GL_FOOT = 0.085, 20.0         # Sprunggelenk 8,5 cm hoch (Ferse auf dem Gleiter), Vorfuß 20° angehoben


def bridge(alpha):
    return shin_to_floor(supine(alpha), GL_ANK, GL_FOOT)


gl_beta = _bis(lambda b: _knee(shin_to_floor(supine(0, b), GL_ANK, GL_FOOT)) - 90, 20, 60)
gl_a = shin_to_floor(supine(0, gl_beta), GL_ANK, GL_FOOT)
_ank_a = _end(gl_a, 'shinR')[1]
gl_b = bridge(_bis(lambda a: _end(bridge(a), 'shinR')[1] - _ank_a, 10, 30))        # Fersen bleiben stehen
gl_c = bridge(_bis(lambda a: _knee(bridge(a)) - 10, 0.5, 20))
gl_v = bridge(_bis(lambda a: _knee(bridge(a)) - 50, 0.5, 30))


def gleiter(pa):
    out = []
    for side in 'LR':
        a = _end(pa, 'shin' + side)
        c = [a[0], a[1] + 0.03, 0.0]
        out.append({'t': 'line', 'from': on('foot' + side, rest_of(pa, 'foot' + side, c)),
                    'to': on('foot' + side, rest_of(pa, 'foot' + side, [c[0], c[1], 0.01])), 'r': 0.09, 'color': '#C9CDD6'})
    return out


mv('ex-floor-glider-hamstring-curls', {'A': gl_a, 'B': gl_b, 'C': gl_c, 'V': gl_v},
   ('Rückenlage auf glattem Boden, Knie 90° gebeugt, Fersen auf zwei Gleitscheiben (Ø 18 cm), Vorfuß 20° angehoben, '
    'Arme gestreckt neben dem Körper, Handflächen am Boden.',
    {'A': 'Becken liegt, Knie 90°.',
     'B': 'Brücke: Schultern, Hüfte und Knie in einer Linie, Fersen an derselben Stelle.',
     'C': 'Fersen 25 cm hinausgeglitten, Knie 10° gebeugt, Becken 12 cm hoch, Hüfte gestreckt.'},
    'Schultern und Arme am Boden, Fersen auf den Gleitern.', 'Schulterblätter, Arme und Fersen am Boden.'),
   seq=[['A', 'B', s(1.0)], ['B', 'C', s(2.0), ['V']], ['C', 'B', s(1.5), ['V']], ['B', 'A', s(0.5)]],
   cam={'cam': [-3.4, -0.55, 0.40], 'target': [0.0, -0.55, 0.25], 'lens': 40}, ground='floor',
   props=gleiter(gl_a),
   soll={'A': {'knieL': (90, 3), 'knieR': (90, 3)}, 'B': {'huefteR': (0, 4)},
         'C': {'knieL': (10, 3), 'knieR': (10, 3), 'huefteR': (0, 4)}})


# ---------- ex-ball-leg-curl (#1927): Rückenlage, Unterschenkel auf dem Gymnastikball (Ø 65 cm) ----------
# Bei 25° Hüftbeugung und gestreckten Beinen stehen die Sprunggelenke 43 cm hoch: die Fersen liegen auf der oberen,
# der Figur zugewandten Seite des Balls (Ballmitte 30 cm weiter, rund 100 cm vom Becken). Brücke mit gestreckter
# Hüfte (Schulter–Hüfte–Sprunggelenk eine Linie), dann Ball heranrollen bis Knie 90°, Fußsohlen an der zugewandten Oberseite des Balls.
BL_R = 0.325


def straight_legs(p, elev):
    e = math.radians(elev)
    d = [0.0, -math.cos(e), math.sin(e)]
    f = math.radians(elev + 90 - FUSS0)
    for side, out in (('L', 1), ('R', -1)):
        p['thigh' + side] = dir_to('thigh' + side, [out * 0.01, d[1], d[2]])
        p['shin' + side] = dir_to('shin' + side, [out * 0.01, d[1], d[2]])
        p['foot' + side] = dir_to('foot' + side, [0.0, -math.cos(f), math.sin(f)])
    return p


def with_ball(p, cy):
    return dict(p, BALLx=0.0, BALLy=cy, BALLz=BL_R)


bl_a = straight_legs(supine(0), 25)
_ank = _end(bl_a, 'shinR')
BL_CY0 = _ank[1] - 0.30


def _bridge_line(a):
    p = straight_legs(supine(a), a)
    sh, an = joint(p, 'upperarmR'), _end(p, 'shinR')
    return p, an


_al_b = _bis(lambda a: _bridge_line(a)[1][2] - _ank[2], 1, 40)
bl_b = _bridge_line(_al_b)[0]
_dy = _ank[1] - _end(bl_b, 'shinR')[1]
bl_b = dict(bl_b, dy=bl_b['dy'] + _dy)                      # Fersen bleiben am Ball


def _curl(a, ank_z):
    return shin_to_floor(supine(a), ank_z, -FUSS0)


def _ball_c(z):
    """Knie 90°, Schulter–Hüfte–Knie eine Linie, Sprunggelenk z hoch; Ballmitte in Verlängerung des Unterschenkels
    unter der Fußsohle (Sohle 7,5 cm unter dem Sprunggelenk)."""
    a = _bis(lambda x: _knee(_curl(x, z)) - 90, 1, 60)
    p = _curl(a, z)
    k, an = joint(p, 'shinR'), _end(p, 'shinR')
    n = [an[i] - k[i] for i in range(3)]
    ln = math.sqrt(sum(v * v for v in n))
    c = [an[i] + n[i] / ln * (0.075 + BL_R) for i in range(3)]
    return p, c


_z_c = _bis(lambda z: _ball_c(z)[1][2] - BL_R, 0.10, 0.70)
bl_c, _c = _ball_c(_z_c)
BL_CY1 = _c[1]
mv('ex-ball-leg-curl', {'A': with_ball(bl_a, BL_CY0), 'B': with_ball(bl_b, BL_CY0), 'C': with_ball(bl_c, BL_CY1)},
   ('Rückenlage auf der Matte, Beine gestreckt (Hüfte 25° gebeugt), Fersen auf einem Gymnastikball (Ø 65 cm), Zehen '
    'nach oben, Arme gestreckt neben dem Körper.',
    {'A': 'Becken liegt, Beine gestreckt auf dem Ball.',
     'B': 'Brücke: Schultern, Hüfte und Sprunggelenke in einer Linie.',
     'C': 'Ball 35 cm herangerollt, Knie 90°, Fußsohlen an der zugewandten Oberseite des Balls, Schultern–Hüfte–Knie in einer Linie; gehalten.'},
    'Schultern auf der Matte, Arme, Kopf; Ball rollt gerade.', 'Schulterblätter, Hinterkopf und Arme auf der Matte.'),
   seq=[['A', 'B', s(1.0)], ['B', 'C', s(1.2)], ['C', 'C', s(0.5)], ['C', 'B', s(1.3)], ['B', 'A', s(1.0)]],
   cam={'cam': [-3.6, -0.50, 0.50], 'target': [0.0, -0.50, 0.35], 'lens': 40}, ground='floor',
   props=[G.matte((0.0, 0.10), laengs='y'), {'t': 'ball', 'r': BL_R, 'pt': 'BALL', 'color': '#3B4A6B'}],
   soll={'A': {'knieR': (0, 3), 'huefteR': (25, 3)}, 'B': {'knieR': (0, 3), 'huefteR': (0, 4)},
         'C': {'knieR': (90, 3), 'huefteR': (0, 4)}})


# ---------- ex-glute-ham-raise (#1930): Glute-Ham-Developer (Gerät #1908 GHD) ----------
# Bauchlage, Oberschenkel auf den Polstern (Oberkante 105 cm), Kniegelenke 6 cm darüber, Kniescheiben 3 cm hinter der
# Polsterkante (Kante bei y = −0,03, Füße +y, Kopf −y). Unterschenkel waagerecht nach hinten, Sprunggelenke zwischen
# zwei Rollenpaaren, Fußsohlen an der senkrechten Platte. Beim Hochziehen rollen die Knie 5 cm tiefer über die Kante:
# die Sprunggelenke bleiben stehen, der Unterschenkel neigt sich dabei 7° zum Knie hin ab.
GH_TOP = 1.05
GH_KNEE_Z = GH_TOP + 0.06
GH_KANTE = -0.03
GH_ANK = (0.402, GH_KNEE_Z)                 # Sprunggelenk: y, z (fest)
GH_FOOT = (0.0, 0.15, -1.0)                # Fuß hängt, Sohle an der Platte


def _ghr(theta, drop, lean=None):
    """theta: Linie Knie–Hüfte in Grad gegen die Senkrechte (negativ = nach vorn, −90 waagerecht); drop: Knie tiefer."""
    if lean is None:
        import messung

        def hip_flex(l):
            return messung.winkel(_ghr(theta, drop, l), ROOT0)[0]['huefteR']
        lo, hi = theta - 12, theta + 12
        for _ in range(40):
            m1, m2 = lo + (hi - lo) / 3, hi - (hi - lo) / 3
            lo, hi = (m1, hi) if hip_flex(m1) > hip_flex(m2) else (lo, m2)
        lean = (lo + hi) / 2
    kz = GH_KNEE_Z - drop
    ky = GH_ANK[0] - math.sqrt(0.402 ** 2 - drop ** 2)
    r = math.radians(theta)
    L = 0.449
    p = body((0.0, ky + L * math.sin(r), kz + L * math.cos(r)), -lean)
    for side, out in (('L', 1), ('R', -1)):
        h = joint(p, 'thigh' + side)
        knee = [out * KE.BS_KNEE_X, ky, kz]
        p['thigh' + side] = dir_to('thigh' + side, [knee[i] - h[i] for i in range(3)])
        p['shin' + side] = dir_to('shin' + side, [0.0, GH_ANK[0] - ky, GH_ANK[1] - kz])
        p['foot' + side] = dir_to('foot' + side, list(GH_FOOT))
    return KE.arms_crossed(p)


def _ghr_off():
    import messung
    lo, hi = -57.0, -33.0                      # Rumpfneigung gegen die Linie Knie–Hüfte, einmal bestimmt (konstant)
    for _ in range(30):
        m1, m2 = lo + (hi - lo) / 3, hi - (hi - lo) / 3
        f1 = messung.winkel(_ghr(-45, 0.0, m1), ROOT0)[0]['huefteR']
        f2 = messung.winkel(_ghr(-45, 0.0, m2), ROOT0)[0]['huefteR']
        lo, hi = (m1, hi) if f1 > f2 else (lo, m2)
    return (lo + hi) / 2 + 45


GH_OFF = _ghr_off()


def ghr(k):
    """Knie k Grad gebeugt (0 waagerecht, 90 kniend); die Knie sinken mit k bis 5 cm."""
    drop = 0.05 * k / 90.0
    t = -91.0 if k == 0 else _bis(lambda t: _knee(_ghr(t, drop, t + GH_OFF)) - k, -90.0, 5.0, 30)
    return _ghr(t, drop, _ghr_lean(t, drop))


def _ghr_lean(t, drop):
    import messung
    lo, hi = t + GH_OFF - 6, t + GH_OFF + 6
    for _ in range(20):
        m1, m2 = lo + (hi - lo) / 3, hi - (hi - lo) / 3
        f1 = messung.winkel(_ghr(t, drop, m1), ROOT0)[0]['huefteR']
        f2 = messung.winkel(_ghr(t, drop, m2), ROOT0)[0]['huefteR']
        lo, hi = (m1, hi) if f1 > f2 else (lo, m2)
    return (lo + hi) / 2


def ghd(knee_y):
    """GHD: zwei gewölbte Oberschenkelpolster (Kante knee_y − 0,03), Rollenpaare um die Sprunggelenke, Fußplatte."""
    kante = knee_y - 0.03
    ay, az = GH_ANK
    out = []
    for x in (-0.09, 0.09):                    # Polster 25 cm lang, 15 cm breit, gewölbt (Walzen r 7,5 cm)
        out.append({'t': 'line', 'from': [x, kante - 0.25, GH_TOP - 0.075], 'to': [x, kante, GH_TOP - 0.075],
                    'r': 0.075, 'color': G.POLSTER})
    out.append(G.quader(-0.17, 0.17, kante - 0.25, kante, GH_TOP - 0.16, GH_TOP - 0.07, G.SCHWARZ))
    out.append(G.rohr([0.0, kante - 0.12, GH_TOP - 0.16], [0.0, kante - 0.12, 0.05], 0.04))      # Säule Polster
    out.append(G.rohr([0.0, ay + 0.10, az - 0.30], [0.0, ay + 0.10, 0.05], 0.04))                # Säule Fußteil
    out.append(G.rohr([0.0, kante - 0.12, 0.05], [0.0, ay + 0.10, 0.05], 0.04))                 # Längsträger
    for y in (kante - 0.40, ay + 0.20):                                                          # Füße quer
        out.append(G.rohr([-0.35, y, 0.03], [0.35, y, 0.03], 0.03))
    out.append(G.quader(-0.25, 0.25, ay + 0.07, ay + 0.09, az - 0.30, az + 0.02, G.METALL))     # Fußplatte 50 × 30
    out.append(G.rohr([0.0, ay + 0.09, az - 0.30], [0.0, ay + 0.10, az - 0.30], 0.04))
    for dz, dy in ((0.10, 0.0), (-0.10, -0.03)):                                                 # Rollenpaare Ø 10
        out.append({'t': 'line', 'from': [-0.20, ay + dy, az + dz], 'to': [0.20, ay + dy, az + dz], 'r': 0.05,
                    'color': G.POLSTER})
        out.append(G.rohr([0.0, ay + dy, az + dz], [0.0, ay + 0.09, az + dz], 0.02))
    return out


gh_a, gh_b, gh_v = ghr(0), ghr(90), ghr(45)
mv('ex-glute-ham-raise', {'A': gh_a, 'B': gh_b, 'V': gh_v},
   ('Bauchlage auf dem Glute-Ham-Developer: untere Oberschenkel auf den Polstern (105 cm), Kniescheiben 3 cm hinter '
    'der Kante, Unterschenkel waagerecht, Sprunggelenke zwischen den Rollen, Fußsohlen an der Platte; Körper '
    'waagerecht, Arme vor der Brust verschränkt.',
    {'A': 'Körper waagerecht, Knie 0°, Hüfte 0°.',
     'B': 'Knie 90°, Körper kniet senkrecht über den Knien, Hüfte gestreckt; Knie 5 cm tiefer an der Polsterkante.'},
    'Hüfte gestreckt, Rumpf neutral, Füße an der Platte, Arme verschränkt.', 'Gerät steht am Boden.'),
   seq=[['A', 'B', s(2.0), ['V']], ['B', 'B', s(0.4)], ['B', 'A', s(2.6), ['V']]],
   cam={'cam': [-4.2, -0.35, 1.00], 'target': [0.0, -0.35, 1.30], 'lens': 40}, ground='none',
   props=ghd(GH_ANK[0] - 0.402),
   soll={'A': {'knieR': (0, 3), 'knieL': (0, 3), 'huefteR': (0, 4), 'rumpf': (90, 4)},
         'B': {'knieR': (90, 3), 'knieL': (90, 3), 'huefteR': (0, 4)},
         'Weg': {'knoechelR': ('A', 'B', (0, 0, 0))}})


# ---------- ex-natural-glute-ham-raise (#1935): an der Latzugstation (Gerät #1903) ----------
# Die Knierollen sitzen 13 cm hinter der Sitzvorderkante; mit den Knöcheln darunter liegen die Knie 25 cm vor dem
# Sitz. Deshalb knien die Knie auf der 50 cm hohen Kiste (mit gefaltetem Kissen, 53 cm) direkt vor dem Sitz, der auf
# 53 cm gestellt ist; die Unterschenkel liegen waagerecht auf dem Sitz, Zehen gestreckt auf dem Sitz.
NG_KNEE_Z = 0.53 + 0.06
NG_VORN = 0.25                       # Sitzvorderkante (Knie bei y = 0)
NG_FOOT = (0.0, 0.85, -0.53)


def ngr(theta):
    p = KE.kneel_lean(-theta, foot=NG_FOOT, arms=KE.arms_crossed)
    return dict(p, dz=p['dz'] + NG_KNEE_Z - KE.RN_KNEE_Z)


def kiste_kissen():
    return [G.quader(-0.25, 0.25, -0.20, NG_VORN, 0.0, 0.50, '#3A3F4A'),
            G.quader(-0.20, 0.20, -0.12, NG_VORN, 0.50, 0.53, '#5A6070')]


ng_a, ng_b, ng_v = ngr(0), ngr(80), ngr(40)
mv('ex-natural-glute-ham-raise', {'A': ng_a, 'B': ng_b, 'V': ng_v},
   ('Kniestand auf einer 50 cm hohen Kiste mit Kissen direkt vor dem Sitz der Latzugstation, Blick von der Maschine '
    'weg; Unterschenkel waagerecht auf dem Sitz, Knöchel unter den Knierollen; Oberschenkel und Rumpf senkrecht, '
    'Arme vor der Brust verschränkt.',
    {'A': 'Kniestand aufrecht, Knie 90°, Hüfte 0°.',
     'B': 'Körper als Gerade 10° über der Waagerechten, Knie 10° gebeugt; Schultern 17 cm über den Knien; kurz gehalten.'},
    'Hüfte gestreckt, Rücken neutral, Knie auf dem Kissen, Unterschenkel unter den Rollen.', 'Gerät und Kiste stehen am Boden.'),
   seq=[['A', 'B', s(3.0), ['V']], ['B', 'B', s(0.4)], ['B', 'A', s(2.6), ['V']]],
   cam={'cam': [-3.9, -0.30, 0.70], 'target': [0.0, -0.30, 0.95], 'lens': 38}, ground='none',
   props=kiste_kissen() + G.latzug(NG_VORN, sitz=0.53, rolle_u=NG_KNEE_Z + 0.045),
   soll={'A': {'knieL': (90, 3), 'knieR': (90, 3), 'huefteR': (0, 4), 'rumpf': (0, 3)},
         'B': {'knieL': (10, 3), 'knieR': (10, 3), 'huefteR': (0, 4), 'rumpf': (80, 3)}})
