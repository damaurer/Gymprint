"""Neubau nach den Bewegungsabläufen (Epic #1861), Muster hip_adduction. Je Übung eine Bewegung a-<slug> nach
docs/bewegungsablaeufe/hip_adduction/<slug>.md; SOLL hält die Werte der Beschreibung fest, bauen.py misst nach.
Gemeinsame Bausteine (Maschine, Kabelzug, Bänder) aus ablauf_hip_abduction.
"""
import math

import ablauf_hip_abduction as AB
import geraete as G
from ablauf_lib import BECKENKAMM, ROOT0, ankle_to, body, carried, dir_to, hand_body, hand_to, joint, leg_dir, on, rest_of, s, turn

M = {}
SPEC = {}
SOLL = {}


def mv(slug, poses, spec, seq, cam, props=(), ground='clamp', soll=None):
    mid = 'a-' + slug[3:]
    M[mid] = dict(cam, anchor=ROOT0, ground=ground, hold='none', props=list(props), poses=poses, seq=seq, slug=slug)
    SPEC[mid] = {'start': spec[0], 'pose': spec[1], 'ruhig': spec[2], 'boden': spec[3]}
    SOLL[mid] = soll or {}


def machine_add(a0, a1, foot0, vias):
    """Adduktoren-Maschine: Beine von a0 auf a1 Grad Abspreizung (starr um die Hochachse durch die Hüftgelenke);
    Fußspitzen zeigen am Anfang foot0 Grad nach außen, in Richtung der Knie, und drehen anteilig mit zur Mitte."""
    pa = AB.machine_seat(a0, AB.MS_GRIFF_Y)
    for side, out in (('L', 1), ('R', -1)):
        r = math.radians(foot0)
        pa['foot' + side] = dir_to('foot' + side, [out * math.sin(r), -math.cos(r), -0.15])

    def at(a):
        p = AB.machine_seat(a, AB.MS_GRIFF_Y, start=(pa, a0))
        for side, out in (('L', 1), ('R', -1)):
            r = math.radians(foot0 * a / a0)
            p['foot' + side] = dir_to('foot' + side, [out * math.sin(r), -math.cos(r), -0.15])
        return p
    return pa, at(a1), [at(a) for a in vias]


# ---------- ex-adductor (#1873): Adduktoren-Maschine, 40° → 8°, Polster innen an Knie und unterem Oberschenkel ----------
ad_a, ad_b, ad_v = machine_add(40, 8, 15, (29, 18))
# Polster in der Schließstellung setzen (dort berühren sie sich in der Mitte), dann starr mit den Oberschenkeln
_arms, _rests, _pads = AB.machine_props(ad_b, polster_innen=True, polster_hinten=0.04, polster_ab=0.093, polster_r=0.04)
CAM_MASCH = {'cam': [-1.25, -3.45, 1.2], 'target': [0.0, 0.05, 0.75], 'lens': 52}
mv('ex-adductor', {'A': ad_a, 'B': ad_b, 'V1': ad_v[0], 'V2': ad_v[1]},
   ('Sitz der Adduktoren-Maschine 48 cm, Rücken flach an der 15° zurückgeneigten Lehne, Hüfte 90° gebeugt und je 40° '
    'abgespreizt (Kniemitten 72 cm), Knie 90°, Unterschenkel senkrecht, Füße auf den Stützen (15° nach außen), Polster '
    'innen an Knien und unterem Oberschenkeldrittel, Hände an den Griffen (Ellbogen 30°).',
    {'A': 'Beine geöffnet, 40° Abspreizung.',
     'B': 'Beide Hüften auf 8° geschlossen, Kniemitten 26 cm auseinander, die Polster berühren sich in der Mitte; gehalten.'},
    'Oberkörper an der Lehne, Becken auf dem Sitz, Kniewinkel, Arme.', 'Gesäß auf dem Sitz, Füße auf den Stützen.'),
   seq=[['A', 'B', s(1.2), ['V1', 'V2']], ['B', 'B', s(0.8)], ['B', 'A', s(2.0), ['V2', 'V1']]],
   cam=CAM_MASCH, ground='none', props=G.adduktoren_maschine(AB.MS_HIP, _arms, _rests, _pads),
   soll={'A': {'abduktionL': (40, 1.5), 'abduktionR': (40, 1.5), 'beugungR': (90, 2), 'knieL': (90, 3), 'knieR': (90, 3),
               'knieabstand': (72, 2), 'rumpf': (-15, 2), 'ellbogenL': 30, 'ellbogenR': 30},
         'B': {'abduktionL': (8, 1.5), 'abduktionR': (8, 1.5), 'knieL': (90, 3), 'knieR': (90, 3),
               'knieabstand': (27, 2), 'rumpf': (-15, 2)},
         'Weg': {'knieR': ('A', 'B', (22.7, None, 0))}})


# ---------- Stehende Adduktion (#1874, #1875, #1878): Stand links, rechtes Bein gestreckt über die Mitte ----------
# Hüftgelenke 7,2 cm neben der Mitte, Bein 85,2 cm. Die rechte Hüfte beugt sich auf dem Weg zur Mitte bis 10°, damit
# das Bein vor dem Standbein vorbeiläuft (bei 0° Abspreizung erreicht, danach gehalten).
ST_Z = 0.8985        # Hüftgelenke bei Knie 5° des Standbeins


def flex_of(a, a0):
    return 10.0 * min(1.0, max(0.0, (a0 - a) / a0))


def stand_add(a, a0, hand_r):
    """Stand auf dem linken Bein, rechtes Bein gestreckt a Grad abgespreizt (negativ = über die Mitte), Beugung nach
    flex_of; rechte Hand an hand_r = (Ziel, pole), linke Hand am Beckenkamm."""
    p = body((0.0, 0.0, ST_Z), 0)
    hip_l = joint(p, 'thighL')
    p = ankle_to(p, 'L', [hip_l[0], hip_l[1], 0.05])
    ra, rf = math.radians(a), math.radians(flex_of(a, a0))
    d = [-math.sin(ra), -math.sin(rf), -math.sqrt(1 - math.sin(ra) ** 2 - math.sin(rf) ** 2)]
    p = leg_dir(p, 'R', d)
    p = hand_to(p, 'R', hand_r[0], hand_r[1])
    return hand_body(p, 'L', *BECKENKAMM)


def stand_poses(a0, a1, hand_r):
    pa, pb = stand_add(a0, a0, hand_r), stand_add(a1, a0, hand_r)
    vias = [stand_add(a, a0, hand_r) for a in (a0 * 0.5, 0.0, a1 * 0.5)]
    return {'A': pa, 'B': pb, 'V1': vias[0], 'V2': vias[1], 'V3': vias[2]}


ST_SEQ = [['A', 'B', s(1.2), ['V1', 'V2', 'V3']], ['B', 'B', s(0.5)], ['B', 'A', s(2.3), ['V3', 'V2', 'V1']]]
ST_CAM = {'cam': [0.0, -4.6, 0.60], 'target': [-0.25, 0.0, 0.90], 'lens': 46}


def stand_soll(a0, weg):
    return {'A': {'abduktionR': (a0, 1.5), 'knieR': (0, 2), 'knieL': 5, 'rumpf': (0, 2), 'becken_quer': (0, 2)},
            'B': {'abduktionR': (-15, 1.5), 'beugungR': (10, 2), 'knieR': (0, 2), 'knieL': 5, 'rumpf': (0, 2),
                  'becken_quer': (0, 2)},
            'Weg': {'knoechelR': ('A', 'B', weg)}}


# #1874 ex-band-hip-adductions: Pfosten 80 cm rechts, Band in 8 cm Höhe zum rechten Knöchel, rechte Hand am Pfosten
PF_X = -0.80
PF_R = 0.04
PF_HAND = ([PF_X + PF_R + 0.015, -0.01, 1.20], (-0.2, 0.3, -1))     # Arm 70° abgespreizt, fast gestreckt


def pfosten():
    """Stabiler Pfosten (z. B. Rack-Säule): Stahlrohr Ø 8 cm, 180 cm, auf einer Bodenplatte."""
    return [G.rohr([PF_X, 0.0, 0.0], [PF_X, 0.0, 1.80], PF_R, G.SCHWARZ),
            G.quader(PF_X - 0.20, PF_X + 0.20, -0.20, 0.20, 0.0, 0.02, G.SCHWARZ)]


def band_knoechel(pa, side, anchor):
    """Langes Loop-Band (band.md) um den Knöchel über dem Sprunggelenk und um den Pfosten: Schlaufe am Bein, zwei
    gerade Stränge zur Befestigung."""
    from lib import fk
    k, a = fk(pa, ROOT0)['shin' + side]
    d = [k[i] - a[i] for i in range(3)]
    n = math.sqrt(sum(x * x for x in d))
    c0 = [a[i] + d[i] / n * 0.03 for i in range(3)]
    c1 = [a[i] + d[i] / n * 0.06 for i in range(3)]
    loop = {'t': 'line', 'from': on('shin' + side, rest_of(pa, 'shin' + side, c0)),
            'to': on('shin' + side, rest_of(pa, 'shin' + side, c1)), 'r': 0.043, 'band': True}
    out = [loop]
    for dy in (-0.012, 0.012):
        end = [a[0] - 0.04, a[1] + dy, a[2] + 0.045]
        out.append({'t': 'line', 'from': [anchor[0], anchor[1] + dy, anchor[2]],
                    'to': on('shin' + side, rest_of(pa, 'shin' + side, end)), 'r': 0.006, 'band': True})
    return out


_bp = stand_poses(25, -15, PF_HAND)
mv('ex-band-hip-adductions', _bp,
   ('Seitlich neben einem Pfosten (80 cm rechts der Körpermitte), Band in 8 cm Höhe am Pfosten und um den rechten '
    'Knöchel; Stand auf dem linken Bein (Knie 5°), rechte Hand am Pfosten (Arm 70° abgespreizt, fast gestreckt), '
    'linke Hand an der Hüfte.',
    {'A': 'Rechtes Bein gestreckt 25° abgespreizt, Knöchel 51 cm rechts des linken, Fuß schwebt.',
     'B': 'Rechtes Bein 15° über die Mitte und 10° nach vorn, Knöchel 8 cm links und 15 cm vor dem linken; kurz gehalten.'},
    'Becken waagerecht, Oberkörper aufrecht, Standbein, rechte Hand am Pfosten.', 'Linker Fuß flach am Boden.'),
   seq=ST_SEQ, cam=ST_CAM,
   props=pfosten() + band_knoechel(_bp['A'], 'R', [PF_X + PF_R, 0.0, 0.08]),
   soll=dict(stand_soll(25, (58, 15, -4)),
             A=dict(stand_soll(25, None)['A'], ellbogenR=(8, 8), griffR=(None, None, 120))))


# #1875 ex-cable-hip-adduction und #1878 ex-standing-adduction-cable: unterer Kabelzug rechts, Manschette rechts
def cable_add(slug, rolle, griff, text):
    hand = ([rolle[0] - 0.025 + G.GRIFF_AUS - 0.01, rolle[1] + griff[1], griff[0]], (-0.5, 0.5, -0.6))
    poses = stand_poses(30, -15, hand)
    cuff, ring = AB.ankle_cuff(poses['A'], 'R')
    ring = dict(ring, rest=list(ring['rest']))
    l0 = math.dist(rolle, carried(poses['A'], 'shinR', ring['rest']))
    mv(slug, poses, text, seq=ST_SEQ, cam=ST_CAM,
       props=G.mit_seil(G.kabelturm(rolle, 'rechts', ring, last=3, griff=griff), round(l0, 4)) + [cuff],
       soll=dict(stand_soll(30, (65, 15, -7)), A=dict(stand_soll(30, None)['A'], ellbogenR=(20, 5),
                                                     griffR=(None, None, 110))))


KA_ROLLE_X = -0.77     # Rolle 77 cm rechts der Mitte: weiter weg erreicht die Hand den Griff (110 cm) nicht mit Ellbogen 20°
KA_GRIFF = (1.10, -0.02)
cable_add('ex-cable-hip-adduction', (KA_ROLLE_X, -0.08, 0.10), KA_GRIFF,
          ('Seitlich zum unteren Kabelzug (Turm rechts, Rolle 10 cm hoch, linker Fuß 84 cm links der Rolle), Manschette '
           'am rechten Knöchel, rechte Hand an der Haltestange des Turms in 110 cm Höhe, linke Hand an der Hüfte.',
           {'A': 'Rechtes Bein gestreckt 30° abgespreizt, vom Kabel zur Rolle gezogen; Knöchel 57 cm rechts des linken.',
            'B': 'Rechtes Bein 15° über die Mitte und 10° nach vorn, Knöchel 8 cm links und 15 cm vor dem linken; kurz gehalten.'},
           'Becken waagerecht, Oberkörper aufrecht, Standbein, rechte Hand am Griff.', 'Linker Fuß flach am Boden.'))
cable_add('ex-standing-adduction-cable', (KA_ROLLE_X, -0.08, 0.10), KA_GRIFF,
          ('Seitlich zum unteren Kabelzug (Rolle 10 cm hoch, 77 cm rechts der Körpermitte), Manschette am rechten '
           'Knöchel, rechte Hand am Haltegriff in 110 cm Höhe, linke Hand an der Hüfte.',
           {'A': 'Rechtes Bein gestreckt 30° zur Rolle hin abgespreizt, Knöchel 57 cm rechts des linken.',
            'B': 'Rechtes Bein 15° über die Mitte und 10° nach vorn, 3 cm vor dem linken Schienbein vorbei; kurz gehalten.'},
           'Becken waagerecht, Oberkörper aufrecht, Standbein, rechte Hand am Griff.', 'Linker Fuß flach am Boden.'))


# ---------- ex-seated-hip-adduction (#1877): Adduktoren-Maschine, 45° → 5°, Polster an den Knieinnenseiten ----------
# Bei 5° stehen die Kniemitten 22 cm auseinander, die Knieinnenseiten je 6 cm neben der Mitte: Polster mit Luft
# dazwischen passen dort nur 5 cm dick (Ø 5 cm, 2 cm Luft); 8 cm dicke Polster berührten sich schon bei 8°.
sa_a, sa_b, sa_v = machine_add(45, 5, 20, (32, 18))
_arms, _rests, _pads = AB.machine_props(sa_b, polster_innen=True, polster_ab=0.075, polster_r=0.025)
mv('ex-seated-hip-adduction', {'A': sa_a, 'B': sa_b, 'V1': sa_v[0], 'V2': sa_v[1]},
   ('Sitz der Adduktoren-Maschine 48 cm, Rücken an der 15° zurückgeneigten Lehne, Hüfte 90° gebeugt und je 45° '
    'abgespreizt (Kniemitten 78 cm), Knie 90°, Füße auf den Stützen (20° nach außen), Polster an den Knieinnenseiten, '
    'Hände an den Griffen.',
    {'A': 'Beine weit geöffnet, 45° Abspreizung.',
     'B': 'Beide Hüften auf 5° geschlossen, Kniemitten 22 cm auseinander, zwischen den Polstern 2 cm Luft; gehalten.'},
    'Oberkörper an der Lehne, Becken auf dem Sitz, Kniewinkel, Arme.', 'Gesäß auf dem Sitz, Füße auf den Stützen.'),
   seq=[['A', 'B', s(1.5), ['V1', 'V2']], ['B', 'B', s(1.0)], ['B', 'A', s(2.0), ['V2', 'V1']]],
   cam=CAM_MASCH, ground='none', props=G.adduktoren_maschine(AB.MS_HIP, _arms, _rests, _pads),
   soll={'A': {'abduktionL': (45, 1.5), 'abduktionR': (45, 1.5), 'beugungR': (90, 2), 'knieL': (90, 3), 'knieR': (90, 3),
               'knieabstand': (78, 2), 'rumpf': (-15, 2), 'ellbogenL': 30, 'ellbogenR': 30},
         'B': {'abduktionL': (5, 1.5), 'abduktionR': (5, 1.5), 'knieL': (90, 3), 'knieR': (90, 3),
               'knieabstand': (22, 2), 'rumpf': (-15, 2)},
         'Weg': {'knieR': ('A', 'B', (28, None, 0))}})


# ---------- ex-copenhagen-adduction-exercise (#1876): Kopenhagener Adduktion an der Flachbank (Gerät #1892) ----------
# Linke Seitlage im Unterarmstütz, im Stand gebaut und auf die linke Seite gekippt (tilt gy = 90 + phi; Kopf +x, Füße
# −x, Bauch zur Kamera −y). Fest: Ellbogen am Boden (Gelenk 4,5 cm hoch), Schultergelenk 33,5 cm (Unterarmstütz),
# rechter Innenknöchel auf dem Polster (Oberkante 45 cm, Sprunggelenk 49,5 cm). Oben ist die Linie Schulter–Becken–
# rechter Knöchel gerade; das gelingt bei phi = −4,4°, die linke Hüfte steht dann 39 cm hoch. Unten liegt die linke
# Hüftseite auf (Hüftgelenk 11 cm): Rumpf um −36°, Schulter 1,4 cm vor dem Ellbogen zum Becken hin.
CP_SH, CP_ANK, CP_ELB = 0.335, 0.495, 0.045
CP_BANK = 0.45


def _bis(f, lo, hi):
    flo = f(lo)
    for _ in range(50):
        m = (lo + hi) / 2
        fm = f(m)
        if (fm > 0) == (flo > 0):
            lo, flo = m, fm
        else:
            hi = m
    return (lo + hi) / 2


def _side_base(phi):
    from lib import tilt
    p = tilt(body((0.0, 0.0, 0.9), 0, head=0), gy=90 + phi)
    return dict(p, dx=0.0, dy=0.0, dz=0.0)


def _cp_top():
    def rise(ph):
        p = _side_base(ph)
        return B_end(p, 'shinR')[2] - joint(p, 'upperarmL')[2] - (CP_ANK - CP_SH)
    ph = _bis(rise, -8, -2)
    p = _side_base(ph)
    sh = joint(p, 'upperarmL')
    p = dict(p, dx=-sh[0], dz=CP_SH - sh[2])
    return ph, p, B_end(p, 'shinR')


def B_end(p, bone):
    from lib import fk
    return fk(p, ROOT0)[bone][1]


CP_PHI_B, _cp_b0, CP_A = _cp_top()
CP_E = [0.0, joint(_cp_b0, 'upperarmL')[1], CP_ELB]


def _cp_place(hip_z, u):
    """Rumpf so gekippt und verschoben, dass das linke Hüftgelenk hip_z hoch steht und das Schultergelenk über dem
    Ellbogen (u: Versatz zum Kopf hin) im Abstand der Oberarmlänge."""
    sz = CP_E[2] + math.sqrt(0.29 ** 2 - u * u)

    def g(ph):
        p = _side_base(ph)
        return joint(p, 'upperarmL')[2] + hip_z - joint(p, 'thighL')[2] - sz
    ph = _bis(g, -45, -1)
    p = _side_base(ph)
    return dict(p, dx=u - joint(p, 'upperarmL')[0], dz=hip_z - joint(p, 'thighL')[2])


def cph(hip_z, u, ank_l):
    """Haltung mit linker Hüfte hip_z, Schulterversatz u, linkem Sprunggelenk ank_l; rechtes Sprunggelenk auf der Bank."""
    p = _cp_place(hip_z, u)
    for side, target, fz in (('R', CP_A, 0.1), ('L', ank_l, -0.1)):    # Beine gestreckt zum Sprunggelenk
        h = joint(p, 'thigh' + side)
        d = [target[i] - h[i] for i in range(3)]
        p['thigh' + side], p['shin' + side] = dir_to('thigh' + side, d), dir_to('shin' + side, d)
        p['foot' + side] = dir_to('foot' + side, [0.0, -1.0, fz])
    sh = joint(p, 'upperarmL')
    p['upperarmL'] = dir_to('upperarmL', [CP_E[i] - sh[i] for i in range(3)])
    p['forearmL'] = dir_to('forearmL', [0.0, -1.0, 0.0])
    p['handL'] = dir_to('handL', [0.0, -1.0, -0.02])
    hr = joint(p, 'thighR')
    return hand_to(p, 'R', [hr[0] + 0.04, hr[1] - 0.05, hr[2] + 0.10], (0.2, 0.3, 1.0), hand=[-0.3, -0.3, -1.0])


CP_LEG = 0.8488      # Hüft- bis Sprunggelenk bei gestrecktem Bein (Modell)


def _cp_u(hip_z):
    """Schulterversatz, bei dem das gestreckte rechte Bein genau vom Hüftgelenk zum Knöchel auf der Bank reicht."""
    def resid(u):
        p = _cp_place(hip_z, u)
        return math.dist(joint(p, 'thighR'), CP_A) - CP_LEG
    return _bis(resid, -0.10, 0.10)


CP_U_A = _cp_u(0.11)
_hl_b = joint(_cp_b0, 'thighL')
CP_HIP_B = _hl_b[2]
_hl_a = joint(_cp_place(0.11, CP_U_A), 'thighL')
CP_ANK_L_A = [_hl_a[0] - math.sqrt(CP_LEG ** 2 - (0.11 - 0.047) ** 2), _hl_a[1], 0.047]                        # linkes Bein gestreckt am Boden
CP_BEAM = G.BANK_LICHT                                                # lichte Höhe unter dem Polster (flachbank.md)
_ank_l_b_z = CP_BEAM - 0.045                                          # Innenseite des Knöchels an der Unterseite
_ank_l_b_x = _hl_b[0] - math.sqrt(CP_LEG ** 2 - (CP_HIP_B - _ank_l_b_z) ** 2)
CP_ANK_L_B = [_ank_l_b_x, _hl_b[1], _ank_l_b_z]


def _cp_at(t):
    hz = 0.11 + (CP_HIP_B - 0.11) * t
    u = CP_U_A if t == 0 else 0.0 if t == 1 else _cp_u(hz)
    al = [CP_ANK_L_A[i] + (CP_ANK_L_B[i] - CP_ANK_L_A[i]) * t for i in range(3)]   # Richtung des linken Beins
    return cph(hz, u, al)


cp_a, cp_b = _cp_at(0.0), _cp_at(1.0)
CP_A_CM = (round(CP_A[0] * 100, 1), None, round(CP_A[2] * 100, 1))
mv('ex-copenhagen-adduction-exercise', {'A': cp_a, 'B': cp_b, 'V1': _cp_at(0.35), 'V2': _cp_at(0.7)},
   ('Linke Seitlage auf der Matte im Unterarmstütz (Ellbogen unter der Schulter, Unterarm nach vorn), rechter Fuß mit '
    'der Innenseite auf einer quer stehenden Flachbank (Polster 45 cm hoch), linkes Bein gestreckt unter der Bank, '
    'rechte Hand an der Hüfte.',
    {'A': 'Linke Hüftseite liegt auf, rechtes Bein gestreckt schräg hinauf zur Bank.',
     'B': 'Hüfte 28 cm angehoben: Schulter, Becken und rechtes Bein in einer Linie; linkes Bein gestreckt angehoben, '
          'Knöchel an der Unterseite der Bank (26 cm hoch); gehalten.'},
    'Linker Unterarm und rechter Fuß auf der Bank, Kopf in Linie, Schulter über dem Ellbogen.',
    'Linker Unterarm am Boden, rechter Fuß auf der Bank.'),
   seq=[['A', 'B', s(1.5), ['V1', 'V2']], ['B', 'B', s(2.0)], ['B', 'A', s(1.5), ['V2', 'V1']]],
   cam={'cam': [-0.45, -2.9, 0.40], 'target': [-0.45, 0.0, 0.30], 'lens': 30}, ground='floor',
   props=[G.matte((-0.10, -0.05))] + G.flachbank(CP_A[0] + 0.02, CP_A[1] - 0.06, CP_BANK),
   soll={'A': {'knieR': (0, 3), 'knieL': (0, 3), 'hueftL': (None, None, 11), 'knoechelR': CP_A_CM, 'schulterL': (-1.4, None, None)},
         'B': {'knieR': (0, 3), 'knieL': (0, 3), 'huefteR': (0, 5), 'hueftL': (None, None, 39),
               'knoechelR': CP_A_CM, 'knoechelL': (None, None, 25.5), 'schulterL': (0.0, None, 33.5)}})
