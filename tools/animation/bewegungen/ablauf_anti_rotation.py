"""Neubau nach den Bewegungsabläufen (Epic #1861), Muster anti_rotation. Je Übung eine Bewegung a-<slug> nach
docs/bewegungsablaeufe/anti_rotation/<slug>.md; SOLL hält die Werte der Beschreibung fest, bauen.py misst nach.
"""
import math

import geraete as G
from ablauf_anti_extension import pike
from ablauf_carry import KB_COLOR, KF_DROP, _arm_len, arm_exact, kb_rack_props
from ablauf_lib import ROOT0, hand_to, joint

M = {}
SPEC = {}
SOLL = {}


def mv(slug, poses, spec, seq, cam, props=(), ground='none', soll=None):
    mid = 'a-' + slug[3:]
    M[mid] = dict(cam, anchor=ROOT0, ground=ground, hold='none', props=list(props), poses=poses, seq=seq, slug=slug)
    SPEC[mid] = {'start': spec[0], 'pose': spec[1], 'ruhig': spec[2], 'boden': spec[3]}
    SOLL[mid] = soll or {}


# ---------- #2041 Renegade Row im Wechsel ----------
# Liegestütz auf den Henkeln zweier 16-kg-Kettlebells (Griffmitte 31,5 cm: Kugelmitte 10,5 cm + 21 cm), Henkelmitten
# 33 cm auseinander senkrecht unter den Schultern, Füße 60 cm auseinander. Gestreckte Arme senkrecht auf 31,5 cm hohe
# Griffe heben die Schultergelenke auf 92 cm. Rudern: Ellbogen 100°, Griff 28 cm höher und 21 cm hinter der Schulter.
RR_GZ = 0.105 + KF_DROP
RR_HX = 0.165
RR_AX = 0.30


def rr_alpha(solve=False, gz=None):
    """Neigung des geraden Körpers, bei der die Arme gestreckt senkrecht auf Griffe in Höhe gz reichen."""
    if not solve:
        return RR_ALPHA
    gz = RR_GZ if gz is None else gz
    lo, hi = 20.0, 60.0
    for _ in range(40):
        m = (lo + hi) / 2
        S = joint(pike(m, 0, ax=RR_AX), 'upperarmR')
        lo, hi = (m, hi) if S[2] - gz < _arm_len('R') - 1e-4 else (lo, m)
    return m


RR_ALPHA = 38.78                        # rr_alpha(True)


def rr_pose(row=None, grip=(0.0, 0.0), gz=None, alpha=None, drop=KF_DROP, pt='KB', inward=None):
    """Stütz auf zwei Griffen in Höhe gz (Standard Kettlebell-Henkel) unter den Schultern; row = rudernde Seite, Griff
    grip = (nach hinten, nach oben) gegenüber dem Boden. Pose-Punkte <pt><Seite> für das Gerät (Griff minus drop).
    inward: Hand zeigt so weit zur Mitte (Finger um einen bodennahen Griff, sonst lägen die Fingerspitzen im Boden)."""
    gz = RR_GZ if gz is None else gz
    a = rr_alpha() if alpha is None else alpha
    p = pike(a, 0, ax=RR_AX, head=90 - a + 15)
    S = joint(p, 'upperarmR')
    for side, sx in (('L', 1), ('R', -1)):
        back, up = grip if side == row else (0.0, 0.0)
        g = [sx * RR_HX, S[1] + back, gz + up]
        pole = [sx * 0.2, 0.6, 1.0] if side == row else [sx * 0.3, 1.0, 0.3]
        if inward is None or side == row:
            p = arm_exact(p, side, g, pole)
        else:
            p = hand_to(p, side, g, pole, hand=[-sx * inward, 0.0, -math.sqrt(1 - inward * inward)])
        p['%s%sx' % (pt, side)], p['%s%sy' % (pt, side)], p['%s%sz' % (pt, side)] = g[0], g[1], g[2] - drop
    return p


RR_ROW = (0.21, 0.28)
mv('ex-alternating-renegade-row', {'B': rr_pose(), 'R': rr_pose('R', RR_ROW), 'L': rr_pose('L', RR_ROW)},
   ('Liegestütz auf den Henkeln zweier 16-kg-Kettlebells (Neutralgriff, Henkelmitten 33 cm auseinander senkrecht unter '
    'den Schultern), Arme gestreckt, Schultergelenke 92 cm; Füße 60 cm auseinander auf den Zehen, Körper gerade.',
    {'B': 'Stütz auf beiden Kettlebells.',
     'R': 'Linke Kettlebell in den Boden drücken, rechts rudern: Ellbogen 100° nah am Rumpf, Kettlebell 28 cm gehoben '
          'neben den Rippen; ablegen.',
     'L': 'Gespiegelt: links rudern, rechts stützen.'},
    'Becken waagerecht, Stützarm gestreckt.',
    'Fußspitzen am Boden, Kettlebells stehen (außer der rudernden).'),
   [['B', 'R', 18], ['R', 'B', 20], ['B', 'L', 18], ['L', 'B', 20], ['B', 'B', 8]],
   {'cam': [-2.3, -2.6, 0.80], 'target': [0.0, -0.65, 0.45], 'lens': 34},
   props=[G.matte((0.0, -0.60), laengs='y')] + kb_rack_props('R', KB_COLOR) + kb_rack_props('L', KB_COLOR),
   soll={'B': {'ellbogenR': (0, 4), 'ellbogenL': (0, 4), 'schulterR': (None, None, 92), 'fussabstand': (60, 2),
               'griffR': (-16.5, None, 31.5)},
         'R': {'ellbogenR': (100, 3), 'ellbogenL': (0, 4), 'griffR': (None, 81.4, 59.5), 'becken_quer': (0, 5)},
         'L': {'ellbogenL': (100, 3), 'ellbogenR': (0, 4), 'becken_quer': (0, 5)}})


# ---------- #2042 Pull-Through im Bärenstand ----------
# Bärenstand wie #2023 (Hüftgelenke 55 cm, Kniegelenke 10 cm, also Knie 5 cm über dem Boden, Unterschenkel waagerecht,
# Arme gestreckt). Die ziehende Hand reicht nur dann unter dem Körper hindurch zur Hantel (Griffmitte 5,5 cm hoch),
# wenn die Brust zu ihr hin rollt (20°) und die Schultern tiefer sinken, bis der Stützarm wieder gestreckt den Boden
# erreicht. Neben der Hüfte (50 cm hinter den Schultern) läge die Hantel außer Reichweite: sie liegt 15 cm hinter den
# Händen, Mitte 20 cm neben der Körpermitte.
PT_X = 0.20
PT_BACK = 0.15
PT_GZ = 0.055
PT_ROLL = 20.0
PT_SH = {'B': 0.5848, 'L1': 0.5263, 'L2': 0.5703, 'R1': 0.5274, 'R2': 0.5720}   # pt_sh(rho, Seite)


def _pt_trunk(sh_z, rho):
    from ablauf_anti_extension import roll_chest
    from ablauf_carry import BW_HIP, bear_trunk
    t = bear_trunk(BW_HIP, sh_z)
    return roll_chest(t, rho) if rho else dict(t)


def _pt_sh_y():
    import messung
    return messung.winkel(_pt_trunk(PT_SH['B'], 0.0), ROOT0)[1]['schulterR'][1] / 100


def pt_pose(sh_z, rho, reach=None, db_x=-PT_X):
    """Bärenstand; rho > 0 rollt die Brust nach rechts (linke Schulter sinkt). reach = Seite, deren Hand am Hantelgriff
    bei db_x liegt; die andere Hand stützt flach unter ihrer Schulter."""
    from ablauf_carry import BC_FX, BC_HX, BW_KNEE_Z, ball_foot, palm
    from lib import _blen
    p = _pt_trunk(sh_z, rho)
    sh = _pt_sh_y()
    for side, sx in (('L', 1), ('R', -1)):
        p = ball_foot(p, side, sx * BC_FX, -_blen('shinR'), ank=BW_KNEE_Z)
    g = [db_x, -(sh - PT_BACK), PT_GZ]
    for side, sx in (('L', 1), ('R', -1)):
        if side == reach:
            p = hand_to(p, side, g, [sx * 1.0, 0.3, 0.6], hand=[0.0, 0.98, -0.18])  # Finger zu den Füßen, um den Griff
        else:
            p = palm(p, side, sx * BC_HX, sh + 0.04)
    return dict(p, DBx=g[0], DBy=g[1], DBz=g[2])


def pt_sh(rho, reach='L'):
    """Schulterhöhe, bei der der Stützarm (Gegenseite von reach) gestreckt flach den Boden erreicht."""
    import messung
    other = 'R' if reach == 'L' else 'L'
    lo, hi = 0.45, 0.62
    for _ in range(25):
        m = (lo + hi) / 2
        z = messung.winkel(pt_pose(m, rho, reach), ROOT0)[1]['handgelenk' + other][2]
        lo, hi = (lo, m) if z > 5.3 else (m, hi)
    return lo


def dumbbell_props(pt, total=0.33, head=0.0975, r_head=0.0525, r_grip=0.0165, color='#24272F', axis='x'):
    """Kurzhantel (10 kg: 33 cm, Köpfe 10,5 × 9 cm) quer (Achse x) bzw. längs (axis 'y') am Pose-Punkt pt (Griffmitte)."""
    a = total / 2

    def at(d):
        return {'at': 'p:' + pt, 'off': [d, 0.0, 0.0] if axis == 'x' else [0.0, d, 0.0]}
    return [G.rohr(at(-a + head), at(a - head), r_grip, '#8A8F99', 1.0),
            G.rohr(at(-a), at(-a + head), r_head, color), G.rohr(at(a - head), at(a), r_head, color)]


def pull_through():
    X, S = PT_X, PT_SH
    return {'B': pt_pose(S['B'], 0.0, None, -X), 'L1': pt_pose(S['L1'], PT_ROLL, 'L', -X),
            'L2': pt_pose(S['L2'], 5.0, 'L', X), 'B2': pt_pose(S['B'], 0.0, None, X),
            'R1': pt_pose(S['R1'], -PT_ROLL, 'R', X), 'R2': pt_pose(S['R2'], -5.0, 'R', -X)}


mv('ex-bear-crawl-pull-through', pull_through(),
   ('Bärenstand: Hände flach unter den Schultern (33 cm), Arme gestreckt, Fußballen hüftbreit, Knie unter den Hüften '
    '5 cm über dem Boden, Rücken flach; Kurzhantel 10 kg quer am Boden, 15 cm hinter den Händen, Mitte 20 cm rechts.',
    {'B': 'Bärenstand, Hantel rechts.',
     'L1': 'Linke Hand greift unter dem Rumpf durch zur Hantel; die Brust rollt 20° nach rechts, die Schultern sinken '
           '6 cm, der rechte Arm stützt gestreckt.',
     'L2': 'Die linke Hand zieht die Hantel flach 40 cm nach links.',
     'B2': 'Linke Hand wieder flach unter der linken Schulter.',
     'R1': 'Gespiegelt: die rechte Hand greift unter dem Rumpf durch.',
     'R2': 'Die rechte Hand zieht die Hantel zurück nach rechts.'},
    'Knie in der Luft, Becken waagerecht, Rücken flach.',
    'Hände und Fußballen am Boden, Knie nie; die Hantel gleitet am Boden.'),
   [['B', 'L1', 12], ['L1', 'L2', 14], ['L2', 'B2', 12], ['B2', 'R1', 12], ['R1', 'R2', 14], ['R2', 'B', 12],
    ['B', 'B', 20]],
   {'cam': [-2.0, -2.4, 0.90], 'target': [0.0, -0.25, 0.30], 'lens': 34},
   props=[G.matte((0.0, -0.20), laengs='y')] + dumbbell_props('DB'),
   soll={'B': {'ellbogenR': (2, 3), 'ellbogenL': (2, 4), 'becken': (None, None, 55)},
         'L1': {'griffL': (-20, None, 5.5), 'ellbogenR': (2, 3), 'becken_quer': (0, 5)},
         'R1': {'griffR': (20, None, 5.5), 'ellbogenL': (2, 3), 'becken_quer': (0, 5)},
         'Weg': {'griffL': ('L1', 'L2', (40.0, None, 0.0))}})


# ---------- #2043 Bird Dog ----------
# Vierfüßlerstand wie #1869 (quad_stance: Hüftgelenke 50 cm, Schultergelenke 58 cm, Hüfte und Knie 90°, Fußrücken am
# Boden, Hände flach unter den Schultern). Arm gestreckt waagerecht nach vorn (Griffmitte 61 cm vor dem Schultergelenk),
# Bein gestreckt in Verlängerung der Linie Schulter–Hüfte (Hüfte 0°; der Rumpf steigt zu den Schultern 8 cm an, das
# Bein liegt daher 9° unter der Waagerechten), Fußspitze nach unten.
def bird_dog(arm=None, leg=None):
    from ablauf_hip_abduction import quad_stance
    from ablauf_lib import dir_to
    p = quad_stance(0)
    if arm:
        S = joint(p, 'upperarm' + arm)
        sx = 1 if arm == 'L' else -1
        p = arm_exact(p, arm, [S[0], S[1] - (_arm_len(arm) - 1e-4), S[2]], [sx * 0.3, 0.0, -1.0])
    if leg:                                            # Hüfte 0°: Bein in Verlängerung der Linie Schulter–Hüfte
        import messung
        pt = messung.winkel(p, ROOT0)[1]
        d = [0.0, (pt['schulterR'][1] - pt['becken'][1]), pt['becken'][2] - pt['schulterR'][2]]
        for b in ('thigh', 'shin'):
            p[b + leg] = dir_to(b + leg, d)
        p['foot' + leg] = dir_to('foot' + leg, [0.0, 0.25, -1.0])
    return p


mv('ex-birddog', {'A': bird_dog(), 'R': bird_dog('R', 'L'), 'L': bird_dog('L', 'R')},
   ('Vierfüßlerstand auf der Matte: Hände flach unter den Schultern, Knie unter den Hüften (18 cm), Fußrücken am Boden, '
    'Rücken waagerecht (Schultergelenke 58 cm, Hüftgelenke 50 cm), Blick zum Boden.',
    {'A': 'Vierfüßlerstand.',
     'R': 'Rechter Arm gestreckt waagerecht nach vorn (Hand 58 cm hoch, 61 cm vor der Schulter), linkes Bein gestreckt '
          'in Verlängerung des Rumpfs (Hüfte 0°, Sprunggelenk 38 cm hoch, 84 cm hinter der Hüfte), Fußspitze nach '
          'unten; halten.',
     'L': 'Gespiegelt: linker Arm und rechtes Bein.'},
    'Becken waagerecht, Rücken flach, Stützhand und Stützknie.',
    'Stützhand, Stützknie und Fußrücken des Stützbeins am Boden.'),
   [['A', 'R', 29], ['R', 'R', 24], ['R', 'A', 19], ['A', 'L', 29], ['L', 'L', 24], ['L', 'A', 19]],
   {'cam': [-2.6, -0.20, 0.60], 'target': [0.0, -0.20, 0.45], 'lens': 32}, ground='floor',
   props=[G.matte((0.0, -0.15), laengs='y')],
   soll={'A': {'becken': (0, None, 50), 'schulterR': (None, None, 58), 'knieR': (90, 4), 'ellbogenR': (0, 6)},
         'R': {'griffR': (None, None, 58), 'ellbogenR': (0, 3), 'knieL': (0, 2), 'huefteL': (0, 4),
               'knoechelL': (None, None, 37.5), 'becken_quer': (0, 2), 'knieR': (90, 4)},
         'L': {'griffL': (None, None, 58), 'ellbogenL': (0, 3), 'knieR': (0, 2), 'huefteR': (0, 4),
               'knoechelR': (None, None, 37.5), 'becken_quer': (0, 2)}})


# ---------- #2044 Kopenhagener Plank ----------
# Haltung wie die Kopenhagener Adduktion #1876 (ablauf_hip_adduction: linker Unterarmstütz, Schultergelenk 33,5 cm über
# dem Ellbogen, rechter Innenknöchel auf dem Polster, oben Schulter–Becken–rechter Knöchel in einer Linie), hier mit
# der Flachbank in Standardhöhe (Polster 44 cm, Sprunggelenk 48,5 cm). Das untere Bein schwebt gestreckt mit dem
# Innenknöchel an der Unterseite des Mittelrohrs (lichte Höhe 30 cm): höher stieße es an die Bank.
CH_BANK = 0.44


def copenhagen_plank(bank=CH_BANK):
    """Posen A (Hüftseite liegt), V1, V2, B (gehalten) und die Lage des rechten Sprunggelenks auf der Bank. Rechnet mit
    den Helfern aus #1876 und deren Werten für die Banklage (danach zurückgesetzt)."""
    import ablauf_hip_adduction as HA
    saved = (HA.CP_ANK, HA.CP_A, HA.CP_E, HA.CP_BANK)
    try:
        HA.CP_ANK, HA.CP_BANK = bank + 0.045, bank
        _, b0, HA.CP_A = HA._cp_top()
        HA.CP_E = [0.0, joint(b0, 'upperarmL')[1], HA.CP_ELB]
        u_a = HA._cp_u(0.11)
        hl_b, hl_a = joint(b0, 'thighL'), joint(HA._cp_place(0.11, u_a), 'thighL')
        leg = HA.CP_LEG
        ank_a = [hl_a[0] - math.sqrt(leg ** 2 - (0.11 - 0.047) ** 2), hl_a[1], 0.047]
        z_b = G.BANK_LICHT - 0.045
        ank_b = [hl_b[0] - math.sqrt(leg ** 2 - (hl_b[2] - z_b) ** 2), hl_b[1], z_b]

        def at(t):
            hz = 0.11 + (hl_b[2] - 0.11) * t
            u = u_a if t == 0 else 0.0 if t == 1 else HA._cp_u(hz)
            return HA.cph(hz, u, [ank_a[i] + (ank_b[i] - ank_a[i]) * t for i in range(3)])
        return {'A': at(0.0), 'V1': at(0.35), 'V2': at(0.7), 'B': at(1.0)}, list(HA.CP_A)
    finally:
        HA.CP_ANK, HA.CP_A, HA.CP_E, HA.CP_BANK = saved


_CH, _CH_A = copenhagen_plank()
mv('ex-copenhagen-plank', _CH,
   ('Linke Seitlage auf der Matte im Unterarmstütz (Ellbogen unter der Schulter, Unterarm nach vorn), rechter Fuß mit '
    'der Innenseite auf einer quer stehenden Flachbank (Polster 44 cm hoch), linkes Bein gestreckt am Boden unter der '
    'Bank, rechte Hand an der Hüfte.',
    {'A': 'Linke Hüftseite liegt auf, rechtes Bein gestreckt schräg hinauf zur Bank.',
     'B': 'Becken 28 cm gehoben: Schulter, Becken und rechtes Bein in einer Linie (Schultergelenk 33,5 cm, linkes '
          'Hüftgelenk 39 cm); linkes Bein gestreckt schwebend, Innenknöchel an der Unterseite der Bank (Sprunggelenk '
          '25,5 cm); halten.'},
    'Linker Unterarm, rechter Fuß auf der Bank, Körperlinie.',
    'Linker Unterarm am Boden, rechter Fuß auf der Bank.'),
   [['A', 'B', 29, ['V1', 'V2']], ['B', 'B', 115]],
   {'cam': [-0.45, -2.9, 0.40], 'target': [-0.45, 0.0, 0.30], 'lens': 30}, ground='floor',
   props=[G.matte((-0.10, -0.05))] + G.flachbank(_CH_A[0] + 0.02, _CH_A[1] - 0.06, CH_BANK),
   soll={'A': {'knieR': (0, 3), 'knieL': (0, 3), 'hueftL': (None, None, 11)},
         'B': {'knieR': (0, 3), 'knieL': (0, 3), 'huefteR': (0, 5), 'hueftL': (None, None, 39),
               'knoechelR': (None, None, 48.5), 'knoechelL': (None, None, 25.5), 'schulterL': (0.0, None, 33.5)}})


# ---------- Pallof Press (#2045, #2046) ----------
# Stand seitlich zum Kabelturm (rechts), Füße hüftbreit, Knie 15°, Einhandgriff in beiden Händen vor dem Brustbein,
# Kabel waagerecht zur Rolle. Drehen: Brustkorb und Schultern drehen um die Hochachse, das Becken bleibt.
PF_ANK = 0.088
PF_HIP = 0.9309                                  # pf_hip(): Hüftgelenke bei Knie 15°
PF_TWIST = ('spine', 'chest', 'upperchest', 'neck', 'head', 'clavL', 'clavR')


def pf_stand(hip=PF_HIP):
    from ablauf_lib import ankle_to, body
    p = body((0.0, 0.0, hip), 0, head=0)
    for side, sx in (('L', 1), ('R', -1)):
        p = ankle_to(p, side, [sx * 0.09, 0.0, PF_ANK], pole=(0.0, -1.0, 0.0))
    return p


def pf_hip():
    import messung
    lo, hi = 0.88, 0.94
    for _ in range(30):
        m = (lo + hi) / 2
        k = messung.winkel(pf_stand(m), ROOT0)[0]['knieR']
        lo, hi = (m, hi) if k > 15 else (lo, m)
    return m


def pf_twist(p, deg):
    """Rumpf ab der Lende um deg (links +) drehen: Lende 1/3, Brust 2/3, ab der oberen Brust ganz."""
    from ablauf_lib import turn
    p = turn(p, PF_TWIST, deg / 3)
    p = turn(p, PF_TWIST[1:], deg / 3)
    return turn(p, PF_TWIST[2:], deg / 3)


def pf_pose(press, deg=0.0, grip_z=None):
    """press 0 = Griff 5 cm vor dem Brustbein (15 cm vor der Schulterlinie), 1 = Arme gestreckt; Rumpf um deg gedreht.
    Griff in der Körpermitte (bzw. in der gedrehten Brustmitte), linke Hand 2 cm über der rechten; gibt Pose und
    Griffmitte zurück."""
    p = pf_twist(pf_stand(), deg) if deg else pf_stand()
    S = {'L': joint(p, 'upperarmL'), 'R': joint(p, 'upperarmR')}
    M_ = [(S['L'][i] + S['R'][i]) / 2 for i in range(3)]
    gz = M_[2] - 0.09 if grip_z is None else grip_z
    a = math.radians(deg)
    f = [math.sin(a), -math.cos(a)]                  # Blickrichtung der Brust (vorn = −y)
    lat = [math.cos(a), math.sin(a)]                 # nach links
    grips = {}
    for s_, sx in (('L', 1), ('R', -1)):
        off = [sx * 0.012 * lat[0], sx * 0.012 * lat[1], (0.01 if s_ == 'L' else -0.01)]
        d = [M_[i] + off[i] - S[s_][i] for i in range(3)]           # Schulter → Griff ohne Vorschub
        L = _arm_len(s_) - 1e-4
        side_d = d[0] * lat[0] + d[1] * lat[1]
        reach = math.sqrt(L * L - side_d ** 2 - (S[s_][2] - gz - off[2]) ** 2) - (d[0] * f[0] + d[1] * f[1])
        fwd = 0.15 + press * (reach - 0.15)
        gg = [M_[0] + off[0] + f[0] * fwd, M_[1] + off[1] + f[1] * fwd, gz + off[2]]
        pole = [sx * lat[0] * 0.6, sx * lat[1] * 0.6 + 0.4 * (1 - press), -1.0]
        p = arm_exact(p, s_, gg, pole)
        grips[s_] = gg
    g = [(grips['L'][i] + grips['R'][i]) / 2 for i in range(3)]
    return p, g


def pf_props(start_grip, rolle_x=-0.70):
    """Kabelturm rechts, Rolle auf Griffhöhe waagerecht neben dem Startgriff, Seil zur rechten Hand, Einhandgriff."""
    rolle = (rolle_x, start_grip[1], start_grip[2])
    l0 = math.dist(rolle, start_grip)
    return G.mit_seil(G.kabelturm(rolle, 'rechts', 'handR', last=2), round(l0, 4)) + [
        {'t': 'handle', 'hand': 'R', 'len': 0.13}]


# ---------- #2045 Pallof Press mit Rotation ----------
PR_GZ = 1.30
_PR = {k: pf_pose(*a, grip_z=PR_GZ) for k, a in (('S', (0,)), ('P', (1,)), ('H', (1, 22.5)), ('T', (1, 45.0)))}
mv('ex-pallof-press-with-rotation', {k: v[0] for k, v in _PR.items()},
   ('Seitlich zum Kabelturm (rechts, Rolle 130 cm hoch, 70 cm rechts der Körpermitte, 10 kg), Füße hüftbreit, Knie '
    '15°, Rumpf aufrecht; Einhandgriff in beiden Händen 5 cm vor dem Brustbein (130 cm hoch), Kabel waagerecht nach '
    'rechts.',
    {'S': 'Hände an der Brust, Ellbogen gebeugt an den Rippen.',
     'P': 'Arme gestreckt, Griff 56 cm vor der Schulterlinie in der Körpermitte.',
     'H': 'Brustkorb halb gedreht.',
     'T': 'Brustkorb und Schultern 45° nach links (vom Turm weg) gedreht, Becken nach vorn; Hände 41 cm links der Mitte.'},
    'Becken nach vorn, Beine, Arme gestreckt in der Drehung.',
    'Füße flach am Boden.'),
   [['S', 'P', 19], ['P', 'T', 29, ['H']], ['T', 'P', 36, ['H']], ['P', 'S', 36]],
   {'cam': [-0.9, -3.2, 2.20], 'target': [-0.15, -0.20, 1.00], 'lens': 34},
   props=pf_props(_PR['S'][1]),
   soll={'S': {'knieR': (15, 2), 'griffR': (None, None, 129)},
         'P': {'ellbogenR': (2, 3), 'ellbogenL': (2, 3), 'griffR': (None, 55.8, 129)},
         'T': {'ellbogenR': (2, 3), 'ellbogenL': (2, 3), 'griffR': (39.6, None, 129), 'becken_quer': (0, 2)}})


# ---------- #2046 Pallof Press ----------
PP_GZ = 1.25
_PP = {k: pf_pose(a, grip_z=PP_GZ) for k, a in (('S', 0), ('P', 1))}
mv('ex-pallof', {k: v[0] for k, v in _PP.items()},
   ('Seitlich zum Kabelturm (rechts, Rolle 125 cm hoch, 70 cm rechts der Körpermitte, 10 kg), Füße hüftbreit parallel, '
    'Knie 15°, Rumpf aufrecht; Einhandgriff in beiden Händen (rechte innen, linke darüber) 5 cm vor dem Brustbein, '
    '125 cm hoch, Ellbogen an den Rippen; Kabel waagerecht nach rechts.',
    {'S': 'Hände an der Brust.',
     'P': 'Arme gestreckt, Griff 42 cm gerade nach vorn (56 cm vor der Schulterlinie) in der Körpermitte; halten, '
          'zurück.'},
    'Rumpf, Becken, Beine; Hände bleiben auf der Körpermitte.',
    'Füße flach am Boden.'),
   [['S', 'P', 24], ['P', 'P', 60], ['P', 'S', 36]],
   {'cam': [-0.6, -3.3, 1.30], 'target': [-0.25, -0.20, 1.00], 'lens': 32},
   props=pf_props(_PP['S'][1]),
   soll={'S': {'knieR': (15, 2), 'griffR': (None, None, 124)},
         'P': {'ellbogenR': (2, 3), 'ellbogenL': (2, 3), 'griffR': (-1.0, None, 124), 'becken_quer': (0, 2)},
         'Weg': {'griffR': ('S', 'P', (0.0, 42.0, 0.0))}})


# ---------- #2047 Liegestütz in den Seitstütz ----------
# Hoher Stütz, Hände flach 40 cm auseinander (Handgelenke unter den Schultern in Längsrichtung). Unten Ellbogen 90°
# (45° vom Rumpf weg), der gerade Körper dreht um die Sprunggelenke. Seitstütz: der Körper rollt als Brett um die
# Achse linke Schulter – linkes Sprunggelenk 90° nach rechts (der linke Arm bleibt senkrecht auf der Hand), der rechte
# Arm zeigt senkrecht nach oben.
PS_HX = 0.20


def ps_hands(p, hand_y=None, pole_back=None):
    """Hände flach bei x ±PS_HX; hand_y = Lage der Handgelenke (intern), sonst genau unter den Schultern."""
    from ablauf_carry import palm
    from ablauf_lib import hand_to
    for side, sx in (('L', 1), ('R', -1)):
        S = joint(p, 'upperarm' + side)
        y = S[1] if hand_y is None else hand_y
        q = palm(p, side, sx * PS_HX, -y + 0.04)
        off = joint(q, 'hand' + side)[1] - y
        if pole_back is None:
            p = palm(p, side, sx * PS_HX, -y + 0.04 + off)
        else:
            p = hand_to(p, side, [sx * PS_HX, y - off, 0.05], [sx * 1.0, pole_back, 1.0],
                        hand=[0.0, -1.0, -0.02])
    return p


def ps_top(alpha=None):
    from ablauf_anti_extension import pike
    a = PS_ALPHA if alpha is None else alpha
    return ps_hands(pike(a, 0, head=90 - a + 12))


def ps_alpha():
    """Neigung, bei der die Arme auf den Händen 40 cm auseinander gestreckt sind (Handgelenk 5 cm hoch)."""
    import messung
    lo, hi = 15.0, 30.0
    for _ in range(30):
        m = (lo + hi) / 2
        z = messung.winkel(ps_top(m), ROOT0)[1]['handgelenkR'][2]
        lo, hi = (lo, m) if z > 5.2 else (m, hi)
    return hi


PS_ALPHA = 22.39                         # ps_alpha()


def ps_bottom(alpha):
    from ablauf_anti_extension import pike
    hy = joint(ps_top(), 'handR')[1]                      # Handgelenke bleiben, wo sie oben stehen
    return ps_hands(pike(alpha, 0, head=90 - alpha + 12), hand_y=hy, pole_back=1.0)


PS_BOTTOM = 15.35                        # Neigung bei Ellbogen 90°
PS_EDGE = 0.05                           # Sprunggelenk des unteren Fußes auf der Außenkante


def ps_side(gamma, arm_up=False, look=0.0):
    """Hoher Stütz, als Brett um die Achse linke Schulter – linkes Sprunggelenk um gamma nach rechts gerollt; der linke
    Arm bleibt senkrecht auf seiner Hand, der rechte geht mit (arm_up: senkrecht nach oben); look dreht den Kopf zur
    rechten Hand."""
    from ablauf_carry import palm
    from ablauf_lib import turn_about
    from lib import BONES
    P = ps_top()
    S = joint(P, 'upperarmL')
    A = joint(P, 'footL')                                  # linkes Sprunggelenk (Kopf des Fußknochens)
    axis = [A[i] - S[i] for i in range(3)]
    q = turn_about(P, BONES, axis, gamma)                   # auch clavL/R (Schultern hängen daran)
    S2 = joint(q, 'upperarmL')
    q = dict(q, dx=q['dx'] + S[0] - S2[0], dy=q['dy'] + S[1] - S2[1], dz=q['dz'] + S[2] - S2[2])
    if gamma >= 90:                                        # auf den Außenkanten: linkes Sprunggelenk 5 cm hoch
        from ablauf_lib import dir_to
        drop = math.degrees(math.asin((joint(q, 'footL')[2] - PS_EDGE) / math.dist(S, joint(q, 'footL'))))
        q = turn_about(q, BONES, [1.0, 0.0, 0.0], -drop)
        S2 = joint(q, 'upperarmL')
        q = dict(q, dx=q['dx'] + S[0] - S2[0], dy=q['dy'] + S[1] - S2[1], dz=q['dz'] + S[2] - S2[2])
        for side in 'LR':
            q['foot' + side] = dir_to('foot' + side, [-1.0, 0.0, 0.0])         # Fuß auf der Außenkante, Zehen nach rechts
    W = joint(P, 'handL')
    q = palm(q, 'L', W[0], -W[1] + 0.04 + (joint(palm(dict(q), 'L', W[0], -W[1] + 0.04), 'handL')[1] - W[1]))
    if arm_up:
        R_ = joint(q, 'upperarmR')
        q = arm_exact(q, 'R', [R_[0], R_[1], R_[2] + _arm_len('R') - 1e-4], [0.0, -1.0, 0.0])
    if look:
        from ablauf_lib import turn
        q = turn(q, ['neck', 'head'], look, axis='y')
    return q


mv('ex-push-up-to-side-plank',
   {'T': ps_top(), 'B': ps_bottom(PS_BOTTOM), 'Q1': ps_side(30), 'Q2': ps_side(60), 'SP': ps_side(90, True, 45)},
   ('Hoher Stütz auf den Zehen, Hände flach 40 cm auseinander unter den Schultern, Körper gerade (Schultergelenke '
    '59 cm).',
    {'T': 'Hoher Stütz.',
     'B': 'Ellbogen 90° (45° vom Rumpf weg), der gerade Körper sinkt um die Sprunggelenke: Schultergelenke 43 cm.',
     'Q1': 'Nach dem Hochdrücken rollt der Körper als Brett um die Linie linke Schulter – linker Fuß nach rechts.',
     'Q2': 'Zwei Drittel der Drehung, die rechte Hand ist abgehoben.',
     'SP': 'Seitstütz auf der linken Hand (Arm senkrecht), Füße auf den Außenkanten übereinander, rechter Arm gestreckt '
           'senkrecht nach oben (Hand 150 cm), Blick zur Hand; dann zurück in den Stütz.'},
    'Körperlinie, linke Hand.',
    'Hände und Füße am Boden; im Seitstütz nur die linke Hand und die Außenkanten der Füße.'),
   [['T', 'B', 24], ['B', 'T', 19], ['T', 'SP', 24, ['Q1', 'Q2']], ['SP', 'T', 29, ['Q2', 'Q1']]],
   {'cam': [-2.3, -2.8, 0.80], 'target': [0.0, -0.70, 0.45], 'lens': 32}, ground='floor',
   props=[G.matte((0.05, -0.65), laengs='y')],
   soll={'T': {'ellbogenR': (2, 3), 'schulterR': (None, None, 59)},
         'B': {'ellbogenR': (90, 3), 'ellbogenL': (90, 3), 'schulterR': (None, None, 43), 'huefteR': (0, 5)},
         'SP': {'ellbogenL': (0, 10), 'ellbogenR': (2, 3), 'schulterL': (None, None, 59), 'griffR': (None, None, 150),
                'knoechelL': (None, None, 5.4), 'huefteR': (0, 5)}})


# ---------- #2048 Arm- und Beinheben im Vierfüßlerstand ----------
# Haltung wie Bird Dog (#2043), im Clip eine Seite mit 3 s Halten.
mv('ex-quadriped-arm-and-leg-raise', {'A': bird_dog(), 'R': bird_dog('R', 'L')},
   ('Vierfüßlerstand auf der Matte: Hände flach unter den Schultern, Knie unter den Hüften, Fußrücken am Boden, Rücken '
    'waagerecht (Schultergelenke 58 cm, Hüftgelenke 50 cm), Bauch angespannt, Blick zum Boden.',
    {'A': 'Vierfüßlerstand.',
     'R': 'Rechter Arm gestreckt waagerecht nach vorn (Hand 58 cm hoch, 61 cm vor der Schulter), linkes Bein gestreckt '
          'in Verlängerung des Rumpfs (Sprunggelenk 38 cm hoch); 3 s halten, absetzen.'},
    'Becken, Rücken.',
    'Stützhand, Stützknie und Fußrücken des Stützbeins am Boden.'),
   [['A', 'R', 29], ['R', 'R', 72], ['R', 'A', 19]],
   {'cam': [-2.6, -0.20, 0.60], 'target': [0.0, -0.20, 0.45], 'lens': 32}, ground='floor',
   props=[G.matte((0.0, -0.15), laengs='y')],
   soll={'R': {'griffR': (None, None, 58), 'ellbogenR': (0, 3), 'knieL': (0, 2), 'huefteL': (0, 4),
               'knoechelL': (None, None, 37.5), 'becken_quer': (0, 2)}})


# ---------- #2049 Renegade Row ----------
# Liegestütz auf zwei 12,5-kg-Sechskanthanteln (Köpfe 11 cm Schlüsselweite: Griffmitte 5,5 cm über dem Boden),
# parallel unter den Schultern 33 cm auseinander, Füße 60 cm. Die Hand liegt fast waagerecht nach innen um den Griff
# (sonst lägen die Fingerspitzen im Boden), das Handgelenk steht außen höher: gestreckte Arme lassen die Schultergelenke
# auf 60 cm. Rudern: Ellbogen 100°, Hantel 30 cm gehoben, Griff 30 cm hinter der Schulter neben den Rippen.
RW_GZ = 0.055
RW_ALPHA = 23.12                        # Bisektion: Griffe genau 5,5 cm mit inward 0,98
RW_ROW = (0.30, 0.30)


def renegade_db(row=None):
    return rr_pose(row, RW_ROW, gz=RW_GZ, alpha=RW_ALPHA, drop=0.0, pt='DB', inward=0.98)


mv('ex-renegade-row', {'B': renegade_db(), 'R': renegade_db('R'), 'L': renegade_db('L')},
   ('Liegestütz auf zwei 12,5-kg-Sechskanthanteln (Neutralgriff, parallel unter den Schultern, 33 cm auseinander), '
    'Arme gestreckt, Schultergelenke 60 cm; Füße 60 cm auseinander auf den Zehen, Körper gerade.',
    {'B': 'Stütz auf beiden Hanteln.',
     'R': 'Gewicht auf links, rechts rudern: Ellbogen 100° nah am Rumpf, Hantel 30 cm gehoben neben den Rippen; ablegen.',
     'L': 'Gespiegelt: links rudern.'},
    'Becken, Stützarm, Füße.',
    'Fußspitzen am Boden, die stützende Hantel bleibt liegen.'),
   [['B', 'R', 19], ['R', 'B', 19], ['B', 'L', 19], ['L', 'B', 19], ['B', 'B', 8]],
   {'cam': [-2.3, -2.6, 0.70], 'target': [0.0, -0.65, 0.40], 'lens': 34},
   props=[G.matte((0.0, -0.60), laengs='y')] + [o for sd in 'LR' for o in dumbbell_props('DB' + sd, 0.34, 0.10, 0.055, axis='y')],
   soll={'B': {'ellbogenR': (2, 3), 'ellbogenL': (2, 3), 'schulterR': (None, None, 60.3), 'fussabstand': (60, 2),
               'griffR': (-16.5, None, 5.5)},
         'R': {'ellbogenR': (100, 3), 'ellbogenL': (2, 3), 'griffR': (None, None, 35.5), 'becken_quer': (0, 5)},
         'L': {'ellbogenL': (100, 3), 'ellbogenR': (2, 3), 'becken_quer': (0, 5)}})


# ---------- #2050 Shoulder Taps ----------
# Hoher Stütz wie #2026 (hands_flat, Planke des Modells: Schultergelenke 59, Hüftgelenke 44 cm), Füße 50 cm. Beim
# Tippen verlagert sich der Rumpf 4 cm zur Stützhand; die Hände bleiben an ihrem Platz, die Füße auch.
ST_AX = 0.25
ST_SHIFT = 0.04


def st_pose(tap=None, tap_grip=(0.07, 0.05, 0.03)):
    """tap = tippende Hand; ihre Griffmitte liegt tap_grip = (zur Mitte, nach vorn, nach unten) neben dem Gelenk der
    Gegenschulter, die Finger zeigen über die Schulter."""
    from ablauf_anti_extension import HP_ALPHA, hands_flat, pike, shift_support
    from ablauf_carry import palm
    a = HP_ALPHA
    base = hands_flat(pike(a, 0, ax=ST_AX, head=90 - a + 12))
    if tap is None:
        return base
    sx = 1 if tap == 'L' else -1                         # tippende Seite
    other = 'R' if tap == 'L' else 'L'
    p = shift_support(base, base, -sx * ST_SHIFT, keep_arms='')
    W = joint(base, 'hand' + other)
    q = palm(dict(p), other, W[0], -W[1] + 0.04)
    p = palm(p, other, W[0], -W[1] + 0.04 + (joint(q, 'hand' + other)[1] - W[1]))
    S = joint(p, 'upperarm' + other)
    g = [S[0] + sx * tap_grip[0], S[1] - tap_grip[1], S[2] - tap_grip[2]]
    return hand_to(p, tap, g, [sx * 1.0, 0.6, -0.6], hand=[-sx * 1.0, -0.3, 0.25])


mv('ex-shoulder-taps', {'B': st_pose(), 'R': st_pose('R'), 'L': st_pose('L')},
   ('Hoher Stütz, Hände flach unter den Schultern, Füße 50 cm auseinander, Körper gerade (Schultergelenke 59 cm, '
    'Hüftgelenke 44 cm).',
    {'B': 'Hoher Stütz.',
     'R': 'Rumpf 4 cm nach links über die Stützhand, rechte Hand tippt mit den Fingerspitzen vorn oben auf die linke '
          'Schulter (Ellbogen 137°, Hand in Verlängerung des Unterarms); zurück unter die rechte Schulter.',
     'L': 'Gespiegelt: linke Hand tippt auf die rechte Schulter.'},
    'Becken, Füße, Stützarm.',
    'Füße und Stützhand am Boden.'),
   [['B', 'R', 10], ['R', 'B', 9], ['B', 'L', 10], ['L', 'B', 9], ['B', 'B', 10]],
   {'cam': [-2.3, -2.8, 0.70], 'target': [0.0, -0.70, 0.40], 'lens': 32}, ground='floor',
   props=[G.matte((0.0, -0.65), laengs='y')],
   soll={'B': {'ellbogenR': (2, 3), 'schulterR': (None, None, 59), 'fussabstand': (50, 2), 'becken': (0, None, 43.5)},
         'R': {'ellbogenR': (137, 4), 'ellbogenL': (2, 4), 'becken': (4, None, 43.5), 'becken_quer': (0, 3)},
         'L': {'ellbogenL': (137, 4), 'ellbogenR': (2, 4), 'becken': (-4, None, 43.5), 'becken_quer': (0, 3)}})


# ---------- #2051 Seitstütz (Side Bridge) ----------
# Linke Seitlage im Unterarmstütz wie #1876 (_side_base: Kopf +x, Füße −x, Bauch zur Kamera −y): Ellbogen 4,5 cm hoch
# senkrecht unter dem linken Schultergelenk (33,5 cm), Unterarm nach vorn; Füße auf der Außenkante übereinander
# (linkes Sprunggelenk 5 cm, das rechte darüber). Oben ist der Körper vom Sprunggelenk zur Schulter gerade; unten liegt
# die linke Hüftseite auf (Hüftgelenk 10 cm), die Füße bleiben.
SB_SH, SB_ELB, SB_ANK = 0.335, 0.045, 0.05


def _sb_base(phi, legs_x=0.045):
    from ablauf_hip_adduction import _side_base
    from ablauf_lib import body
    from lib import tilt
    p = body((0.0, 0.0, 0.9), 0, head=0)
    for side, sx in (('L', 1), ('R', -1)):                # Beine geschlossen: Sprunggelenke 9 cm auseinander
        h = joint(p, 'thigh' + side)
        from ablauf_lib import dir_to
        v = [sx * legs_x - h[0], 0.0, -0.85]
        p['thigh' + side], p['shin' + side] = dir_to('thigh' + side, v), dir_to('shin' + side, v)
    p = tilt(p, gy=90 + phi)
    p = dict(p, dx=0.0, dy=0.0, dz=0.0)
    S = joint(p, 'upperarmL')
    return dict(p, dx=-S[0], dy=-S[1], dz=SB_SH - S[2])


def _sb_bis(f, lo, hi):
    from ablauf_hip_adduction import _bis
    return _bis(f, lo, hi)


def sb_straight():
    """Gerader Körper: Neigung, bei der das linke Sprunggelenk 5 cm hoch liegt."""
    from ablauf_lib import joint as J
    ph = _sb_bis(lambda ph: J(_sb_base(ph), 'footL')[2] - SB_ANK, -20.0, 0.0)
    return _sb_base(ph)


def sb_arms(p, hand_on_hip=True):
    from ablauf_lib import dir_to
    S = joint(p, 'upperarmL')
    p['upperarmL'] = dir_to('upperarmL', [0.0, 0.0, SB_ELB - S[2]])
    p['forearmL'] = dir_to('forearmL', [0.0, -1.0, 0.0])
    p['handL'] = dir_to('handL', [0.0, -1.0, -0.02])
    hr = joint(p, 'thighR')
    return hand_to(p, 'R', [hr[0] + 0.04, hr[1] - 0.05, hr[2] + 0.10], (0.2, 0.3, 1.0), hand=[-0.3, -0.3, -1.0])


def sb_low(B, hip_z=0.10, lo=-45.0, hi=-1.0):
    """Linke Hüftseite liegt auf: Rumpf flacher, Schulter bleibt über dem Ellbogen, Beine zu den Sprunggelenken von B."""
    from ablauf_lib import dir_to
    ank = {s: joint(B, 'foot' + s) for s in 'LR'}
    ph = _sb_bis(lambda ph: joint(_sb_base(ph), 'thighL')[2] - hip_z, lo, hi)
    p = _sb_base(ph)
    for s in 'LR':
        h = joint(p, 'thigh' + s)
        v = [ank[s][i] - h[i] for i in range(3)]
        p['thigh' + s], p['shin' + s] = dir_to('thigh' + s, v), dir_to('shin' + s, v)
        p['foot' + s] = B['foot' + s]
    return p


_SB_B = sb_arms(sb_straight())
_SB_A = sb_arms(sb_low(_SB_B))
mv('ex-side-bridge', {'A': _SB_A, 'B': _SB_B},
   ('Linke Seitlage auf der Matte im Unterarmstütz: Ellbogen senkrecht unter dem linken Schultergelenk (33,5 cm), '
    'Unterarm nach vorn, Beine gestreckt übereinander (Füße auf der Außenkante), rechte Hand an der Hüfte.',
    {'A': 'Linke Hüftseite liegt auf (Hüftgelenk 10 cm).',
     'B': 'Hüfte gehoben: Körper vom Sprunggelenk bis zur Schulter gerade, 12° steigend (linkes Hüftgelenk 27,5 cm); '
          'halten, Kopf in Verlängerung.'},
    'Ellbogen, Füße, Kopf, Körperlinie.',
    'Linker Unterarm und Außenkante des linken Fußes am Boden.'),
   [['A', 'B', 24], ['B', 'B', 120]],
   {'cam': [-0.55, -2.9, 0.40], 'target': [-0.55, 0.0, 0.22], 'lens': 30}, ground='floor',
   props=[G.matte((-0.55, -0.05))],
   soll={'A': {'hueftL': (None, None, 10)},
         'B': {'huefteL': (0, 4), 'knieL': (0, 2), 'hueftL': (None, None, 27.5), 'schulterL': (0, None, 33.5),
               'knoechelL': (None, None, 5)}})


# #2052 Seitstütz mit Hüftsenken: Linie 27,5 cm, unten 13 cm (Beckenseite 3 cm über der Matte), oben 7 cm über der Linie
_HD_LOW = sb_arms(sb_low(_SB_B, 0.13))
_HD_HIGH = sb_arms(sb_low(_SB_B, 0.345, -12.0, 25.0))
mv('ex-side-plank-hip-dip', {'A': _SB_B, 'B': _HD_LOW, 'C': _HD_HIGH},
   ('Seitstütz auf dem linken Unterarm: Ellbogen unter dem linken Schultergelenk (33,5 cm), Körper gerade '
    '(linkes Hüftgelenk 27,5 cm), Beine gestreckt übereinander, rechte Hand an der Hüfte.',
    {'A': 'Gerade Linie Sprunggelenk–Schulter.',
     'B': 'Hüfte gesenkt: Hüftgelenk 13 cm, linke Beckenseite 3 cm über der Matte.',
     'C': 'Hüfte gehoben: Hüftgelenk 34,5 cm, 7 cm über der Linie.'},
    'Ellbogen, Füße, Schultern.',
    'Linker Unterarm und Außenkante des linken Fußes am Boden.'),
   [['A', 'B', 29], ['B', 'C', 29], ['C', 'A', 14]],
   {'cam': [-0.55, -2.9, 0.40], 'target': [-0.55, 0.0, 0.22], 'lens': 30}, ground='floor',
   props=[G.matte((-0.55, -0.05))],
   soll={'A': {'hueftL': (None, None, 27.5)},
         'B': {'hueftL': (None, None, 13), 'schulterL': (0, None, 33.5)},
         'C': {'hueftL': (None, None, 34.5), 'schulterL': (0, None, 33.5), 'knoechelL': (None, None, 5)}})


# #2053 Seitlicher Unterarmstütz: dieselbe Haltung wie #2051
mv('ex-sideplank', {'A': _SB_A, 'B': _SB_B},
   ('Seitlage links im Unterarmstütz: Ellbogen unter dem linken Schultergelenk, Unterarm nach vorn, '
    'rechter Fuß auf dem linken, rechte Hand an der Hüfte.',
    {'A': 'Becken liegt auf der Matte (Hüftgelenk 10 cm).',
     'B': 'Körperlinie Fuß–Knie–Hüfte–Schulter–Kopf gerade, 12° steigend: Sprunggelenk 5, Knie 15,5, '
          'Hüftgelenk 27,5, Schultergelenk 33,5 cm; Becken und Schultern senkrecht übereinander; halten.'},
    'Alles während des Haltens.',
    'Linker Unterarm und Außenkante des linken Fußes am Boden.'),
   [['A', 'B', 24], ['B', 'B', 120]],
   {'cam': [-0.55, -2.9, 0.40], 'target': [-0.55, 0.0, 0.22], 'lens': 30}, ground='floor',
   props=[G.matte((-0.55, -0.05))],
   soll={'A': {'hueftL': (None, None, 10)},
         'B': {'huefteL': (0, 4), 'knieL': (0, 2), 'hueftL': (None, None, 27.5), 'schulterL': (0, None, 33.5),
               'knoechelL': (None, None, 5)}})
