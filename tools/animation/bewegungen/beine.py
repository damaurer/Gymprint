"""Charge 5: Beine (squat, hinge, lunge, calf_raise). Jede Bewegung folgt dem Ausführungstext ihrer Übungen.

Haltungen entstehen aus der Lage des Hüftgelenks (Kopf des Beckenknochens) und der Neigung des Rumpfs; die Füße
stehen per IK fest am Boden (lib.stand_on). Hände greifen Ziele in Weltkoordinaten (Stange über dem Mittelfuß) oder
im Rahmen des Oberkörpers (schulter.arms). Vorn ist −y, links +x; Sprunggelenk im Stand bei z 0,05.
"""
import math

from lib import (arm, at, bench, chest_frame, fk, frame_dir, leg, merge, pad, point, reach, seat, side, stand_on, tilt,
                 torso)

M = {}
SPEC = {}

R = 0.18   # Länge des Beckenknochens (Hüftgelenk bis Ende)
FRONT = {'cam': [2.7, -2.6, 1.15], 'target': [0, 0, 0.85], 'lens': 48}
SIDEV = {'cam': [3.6, -0.9, 1.1], 'target': [0, 0, 0.8], 'lens': 46}
HIGH = {'cam': [2.6, -2.8, 1.8], 'target': [0, 0, 0.8], 'lens': 44}
FLOORV = {'cam': [2.8, -1.9, 1.3], 'target': [0, 0.2, 0.3], 'lens': 42}
LOWV = {'cam': [2.8, -2.2, 1.2], 'target': [0, 0.1, 0.5], 'lens': 44}
UP = [['A', 'B', 22], ['B', 'B', 4], ['B', 'A', 22], ['A', 'A', 6]]       # A Start, B Endstellung, zurück
DOWN = [['A', 'B', 24], ['B', 'B', 4], ['B', 'A', 20], ['A', 'A', 6]]     # absenken langsamer als hochdrücken
PAUSE = [['A', 'B', 24], ['B', 'B', 30], ['B', 'A', 20], ['A', 'A', 6]]   # unten 1 bis 2 Sekunden
HOLD = [['A', 'B', 24], ['B', 'B', 96], ['B', 'A', 24]]
STEH = 'Beide Füße stehen flach am Boden; nichts sinkt in den Boden.'
V_TEXT = 'Zwischenstellung auf dem Weg.'


def sp(mid, start, pose, ruhig, boden=STEH):
    SPEC[mid] = {'start': start, 'pose': pose, 'ruhig': ruhig, 'boden': boden}


def mv(mid, poses, an, cam=FRONT, hold='none', props=None, seq=None, ground='clamp', extra=None, spec=None):
    M[mid] = merge(cam, {'anchor': an, 'ground': ground, 'hold': hold, 'props': props or [], 'poses': poses,
                         'seq': seq or DOWN}, extra or {})
    if spec:
        sp(mid, *spec)


def _v(*a):
    return list(a)


def body(hip, lean=0, back=None, head=None, side_=0, twist=0):
    """Rumpf mit Hüftgelenk bei hip=(y, z) bzw. (x, y, z) und Neigung lean (Grad nach vorn); back: obere Abschnitte
    anders geneigt (Rundrücken bzw. Hohlkreuz), head: Kopf. Gibt (Pose, Anker)."""
    if len(hip) == 2:
        hip = (0.0, hip[0], hip[1])
    a = math.radians(lean)
    end = [hip[0], hip[1] - R * math.sin(a), hip[2] + R * math.cos(a)]
    t = torso(lean, spine=back, head=lean - 25 if head is None else head)
    if side_ or twist:
        t = {k: [v, side_ if k != 'root' else 0, twist if k not in ('root', 'spine') else 0] for k, v in t.items()}
    return t, ['root', end]


def feet(pose, an, l=(0.12, -0.02), r=None, pole=(0.15, -1, 0), foot=None, footr=None, z=0.062, zr=None, poler=None):
    """Sprunggelenke an l=(x, y) bzw. (x, y, z) (links) und r (rechts, sonst gespiegelt); Knie Richtung pole."""
    p = dict(pose)
    L = list(l) + ([] if len(l) == 3 else [z])
    Rr = list(r) + ([] if len(r) == 3 else [z if zr is None else zr]) if r is not None else [-L[0], L[1], L[2] if zr is None else zr]
    pr = poler if poler is not None else (-pole[0], pole[1], pole[2])
    fl = foot or [0.12, -1, -0.09]
    fr = footr or [-fl[0], fl[1], fl[2]]
    p.update(stand_on(p, an, 'L', L, pole, foot=fl))
    p.update(stand_on(p, an, 'R', Rr, pr, foot=fr))
    return p


def shoulders(pose, an):
    r = fk(pose, an)
    return r['upperarmL'][0], r['upperarmR'][0]


def hands_w(pose, an, tl, pole=(0.3, 0.6, 0.2), tr=None, poler=None, hand=None, handr=None, sides='LR', near=None):
    """Hände auf Weltpunkte (Griff); rechts gespiegelt, wenn tr fehlt."""
    p = dict(pose)
    for k in sides:
        if k == 'L':
            t, pl, h = tl, pole, hand
        else:
            t = tr or [-tl[0], tl[1], tl[2]]
            pl = poler or [-pole[0], pole[1], pole[2]]
            h = handr or (None if hand is None else [-hand[0], hand[1], hand[2]])
        p.update(reach(p, an, k, list(t), list(pl), hand=h, near=near))
    return p


def hang(pose, an, x=0.2, dy=0.0, drop=0.56, pole=(0.2, 0.4, 0.1), sides='LR'):
    """Arme hängen senkrecht unter den Schultern (Hanteln seitlich bzw. Stange vor den Beinen)."""
    sl, sr = shoulders(pose, an)
    return hands_w(pose, an, [x, sl[1] + dy, sl[2] - drop], pole, tr=[-x, sr[1] + dy, sr[2] - drop], sides=sides)


def arms_c(pose, an, t, pole, tr=None, poler=None, hand=None, sides='LR', near=None):
    """Hände im Rahmen des Oberkörpers (front, up, side; side nach außen positiv)."""
    fr = chest_frame(pose, an)
    p = dict(pose)
    for k in sides:
        sx = 1 if k == 'L' else -1
        tt = t if (k == 'L' or tr is None) else tr
        pl = pole if (k == 'L' or poler is None) else poler
        hd = None if hand is None else frame_dir(fr, hand[0], hand[1], hand[2] * sx)
        p.update(reach(p, an, k, at(fr, tt[0], tt[1], tt[2] * sx), frame_dir(fr, pl[0], pl[1], pl[2] * sx), hand=hd, near=near))
    return p


# Hände im Rumpfrahmen (links; front, up, side)
NECK = ((-0.11, 0.03, 0.36), (-0.6, -1, 0.5))       # Langhantel auf dem oberen Rücken, Griff weit
FRONT_RACK = ((0.17, -0.02, 0.2), (1, -0.2, 0.3))   # Frontkniebeuge: Ellbogen hoch nach vorn
DB_SH = ((0.08, 0.0, 0.24), (0.6, -1, 0.4))         # Kurzhanteln auf den Schultern
GOBLET = ((0.24, -0.18, 0.06), (0.4, -1, 0.3))       # eine Hantel senkrecht vor der Brust
OVER = ((0.0, 0.58, 0.34), (-0.2, 0.3, 1))           # Stange über dem Kopf, Griff weit
HEAD = ((-0.05, 0.25, 0.08), (0, 0.2, 1))            # Hände hinter dem Kopf
HIPS = ((0.02, -0.40, 0.2), (-0.5, 0, 1))            # Hände an den Hüften


def arm_dirs(pose, an, u, f, h, sides='LR'):
    """Arm über Richtungen im Rumpfrahmen (front, up, side; side nach außen positiv) für Oberarm, Unterarm, Hand."""
    fr = chest_frame(pose, an)
    p = dict(pose)
    for k in sides:
        sx = 1 if k == 'L' else -1
        for b, d in (('upperarm', u), ('forearm', f), ('hand', h)):
            p[b + k] = point(b + k, frame_dir(fr, d[0], d[1], d[2] * sx))
    return p


# ---------- Last in den Händen ----------
def carry(kind):
    """Funktion, die die Arme für eine Last stellt: back, front, cross, db_sh, goblet, over, head, hips, hang, front_reach,
    zercher, none."""
    def f(p, an, near=None):
        if kind == 'back':
            return arms_c(p, an, NECK[0], NECK[1], near=near)
        if kind == 'front':   # Stange vorn auf den Schultern, Ellbogen hoch nach vorn
            return dict(arm_dirs(p, an, (1, -0.15, 0.12), (-0.85, 0.52, 0), (-0.8, -0.5, 0)), grip=0.2)
        if kind == 'cross':   # Arme vor der Brust verschränkt
            return arms_c(p, an, (0.12, -0.03, -0.12), (1, -0.4, 0.3), near=near)
        if kind == 'db_sh':
            return arms_c(p, an, DB_SH[0], DB_SH[1], near=near)
        if kind == 'goblet':
            return arms_c(p, an, GOBLET[0], GOBLET[1], near=near)
        if kind == 'over':
            return arms_c(p, an, OVER[0], OVER[1], near=near)
        if kind == 'head':
            return arms_c(p, an, HEAD[0], HEAD[1], near=near)
        if kind == 'hips':
            return arms_c(p, an, HIPS[0], HIPS[1], near=near)
        if kind == 'zercher':   # Stange in den Ellbeugen vor dem Bauch
            return arms_c(p, an, (0.2, -0.22, 0.05), (0.3, -1, 0.5), near=near)
        if kind == 'front_reach':   # Arme gestreckt nach vorn (Gleichgewicht)
            return arms_c(p, an, (0.56, -0.02, 0.15), (-0.2, -1, 0.3), near=near)
        if kind == 'hang':
            return hang(p, an)
        if kind == 'db_over':   # Hanteln über dem Kopf
            return arms_c(p, an, (0.02, 0.56, 0.2), (-0.2, 0.3, 1), near=near)
        if kind == 'kb_over_l':   # linker Arm hält eine Hantel über dem Kopf, rechter Arm seitlich
            q = arms_c(p, an, (0.0, 0.57, 0.12), (-0.3, 0.3, 1), sides='L', near=near)
            return arms_c(q, an, (0.25, -0.35, 0.35), (-0.5, -0.3, 1), sides='R', near=near)
        if kind == 'horns':   # Kettlebell an den Hörnern vor der Brust, Arme leicht gestreckt
            return arms_c(p, an, (0.34, -0.22, 0.07), (0.2, -1, 0.6), near=near)
        if kind == 'behind':   # Stange hinter dem Gesäß, Arme gestreckt
            return arms_c(p, an, (-0.12, -0.55, 0.2), (0.4, 0.1, 1), near=near)
        if kind == 'chest_plate':   # Scheibe vor der Brust (rechte Hand), linke Hand hält sich seitlich fest
            q = arms_c(p, an, (0.16, -0.15, 0.06), (0.3, -1, 0.5), sides='R', near=near)
            return q
        if kind == 'center':   # eine Hantel mit beiden Händen zwischen den Beinen
            sl, sr = shoulders(p, an)
            return hands_w(p, an, [0.04, sl[1] - 0.06, sl[2] - 0.6], (0.4, 0.3, 0.1), near=near)
        if kind == 'hang_in':   # Hanteln seitlich, eng am Körper
            return hang(p, an, x=0.22)
        return p
    return f


def stance(x=0.13, out=12, y=0.0):
    """Fußstellung: Sprunggelenk bei ±x, Zehen um out Grad nach außen."""
    a = math.radians(out)
    return (x, y), [math.sin(a), -math.cos(a), -0.15 if 10 <= out < 25 else -0.09]


def knees(out=12):
    a = math.radians(out)
    return (math.sin(a) * 1.4, -1, 0)


def squat_pose(hip, lean, load='none', x=0.13, out=12, head=None, back=None, heel=None, near=None):
    """Hocke bzw. Stand mit Hüftgelenk hip=(y, z); Füße fest. heel: Fersen angehoben (Grad Fußneigung)."""
    p, an = body(hip, lean, back=back, head=head)
    l, f = stance(x, out)
    if heel:
        f = [f[0], f[1], -0.15 - math.tan(math.radians(heel))]
        p = feet(p, an, (l[0], l[1] + 0.04, 0.05 + 0.15 * math.sin(math.radians(heel))), pole=knees(out), foot=f)
    else:
        p = feet(p, an, l, pole=knees(out), foot=f, z=0.05 if out >= 10 else 0.066)
    return carry(load)(p, an, near=near), an


def squat2(mid, a, b, load, cam=FRONT, hold='both', props=None, seq=None, spec=None, extra=None, ground='clamp'):
    """Zwei Posen aus squat_pose-Argumenten (dict); Anker der Bewegung ist der Stand (Füße), daher ground clamp."""
    pa, ana = squat_pose(load=load, **a)
    pb, anb = squat_pose(load=load, near=pa, **b)
    pa = dict(pa, **_shift(ana)); pb = dict(pb, **_shift(anb))
    mv(mid, {'A': pa, 'B': pb}, ['root', [0, 0, 0]], cam=cam, hold=hold, props=props, seq=seq, spec=spec, extra=extra,
       ground=ground)


def _shift(an):
    return {'dx': an[1][0], 'dy': an[1][1], 'dz': an[1][2]}



# ---------- Geräte ----------
DARK = '#252B3A'
MID = '#3A4256'


def box(loc, scale, color=MID, rot=0):
    return {'t': 'box', 'loc': list(loc), 'scale': list(scale), 'color': color, 'rot': rot}


def rack(y=0.45, x=0.5, pins=None, hooks=None):
    """Kniebeugenständer: zwei Pfosten, optional Ablagen (pins, Höhe) bzw. Haken."""
    out = [box([sx * x, y, 1.1], [0.035, 0.035, 1.1], DARK) for sx in (-1, 1)]
    if pins:
        out += [box([sx * x, 0.12, pins], [0.04, 0.34, 0.015]) for sx in (-1, 1)]
    return out


SMITH = [box([sx * 0.72, 0.1, 1.1], [0.035, 0.035, 1.1], DARK) for sx in (-1, 1)] + [box([0, 0.1, 2.2], [0.76, 0.04, 0.03], DARK)]


def smith_bar(z=None):
    """Stange der Multipresse in den Händen (läuft senkrecht in der Führung)."""
    return [{'t': 'line', 'from': {'at': 'hands', 'off': [-0.8, 0, 0]}, 'to': {'at': 'hands', 'off': [0.8, 0, 0]}, 'r': 0.016}]


def chains(y=0.1, x=0.6):
    """Ketten von den Hantelenden zum Boden."""
    return [{'t': 'line', 'from': {'at': 'hands', 'off': [sx * x, 0, 0]}, 'to': [sx * x, y, 0.0], 'r': 0.02} for sx in (-1, 1)]


def bands_floor(y=0.1, x=0.55):
    return [{'t': 'line', 'from': {'at': 'hands', 'off': [sx * x, 0, 0]}, 'to': [sx * x, y, 0.0], 'band': True, 'r': 0.009}
            for sx in (-1, 1)]


def bands_top(y=0.1, x=0.55, z=2.2):
    return [{'t': 'line', 'from': {'at': 'hands', 'off': [sx * x, 0, 0]}, 'to': [sx * x, y, z], 'band': True, 'r': 0.009}
            for sx in (-1, 1)]


def low_box(y=0.32, top=0.38, w=0.22, d=0.2):
    return box([0, y, top / 2], [w, d, top / 2])


def bench_behind(y=0.4, top=0.42):
    return {'t': 'box', 'loc': [0, y + 0.25, top / 2], 'scale': [0.15, 0.3, top / 2], 'color': '#2A3142'}


# ---------- Kniebeugen ----------
STAND_SQ = {'hip': (0.02, 0.87), 'lean': 4}
SQ_TXT = {'A': 'Aufrecht stehend, Knie und Hüfte gestreckt.', 'B': 'Unten: Oberschenkel waagrecht, Rücken gerade, Fersen am Boden.'}
SQ_DEEP_TXT = {'A': SQ_TXT['A'], 'B': 'Unten: Hüfte unter Kniehöhe, Rücken gerade, Fersen am Boden.'}
PAR = {'hip': (0.26, 0.42), 'lean': 38}          # Oberschenkel waagrecht, Stange hinten
DEEP = {'hip': (0.2, 0.33), 'lean': 34}          # Hüfte unter Kniehöhe
UPR = {'hip': (0.17, 0.40), 'lean': 22}          # aufrecht (Frontkniebeuge, Goblet)
RUHIG_SQ = 'Füße bleiben flach am Boden, Knie folgen den Zehen, Rücken bleibt gerade.'

squat2('m-squat-back', STAND_SQ, PAR, 'back', props=rack(),
       spec=('Langhantel auf dem oberen Rücken, Füße schulterbreit, Zehen leicht nach außen.', SQ_TXT, RUHIG_SQ))
squat2('m-squat-back-deep', STAND_SQ, DEEP, 'back', props=rack(),
       spec=('Langhantel auf dem oberen Rücken, Füße etwas weiter als schulterbreit.', SQ_DEEP_TXT, RUHIG_SQ))
squat2('m-squat-back-bands', STAND_SQ, PAR, 'back', props=rack() + bands_floor(y=0.12),
       spec=('Langhantel auf dem oberen Rücken, Bänder von den Hantelenden zum Boden gespannt.', SQ_TXT, RUHIG_SQ))
squat2('m-squat-back-chains', STAND_SQ, PAR, 'back', props=rack() + chains(y=0.12),
       spec=('Langhantel auf dem oberen Rücken, Ketten hängen von den Hantelenden auf den Boden.', SQ_TXT, RUHIG_SQ))
squat2('m-squat-narrow', dict(STAND_SQ, x=0.08, out=6), dict(PAR, x=0.08, out=6), 'back', props=rack(),
       spec=('Langhantel auf dem oberen Rücken, Füße eng (wenige Zentimeter auseinander), Zehen leicht nach außen.', SQ_TXT, RUHIG_SQ))
squat2('m-squat-wide', dict(STAND_SQ, x=0.25, out=35), dict(hip=(0.2, 0.44), lean=32, x=0.25, out=35), 'back', props=rack(),
       spec=('Langhantel auf dem oberen Rücken, Füße deutlich weiter als schulterbreit, Zehen nach außen.', SQ_TXT,
             'Knie zeigen in Richtung Zehen nach außen, Rücken gerade.'))
squat2('m-squat-olympic', dict(STAND_SQ, x=0.11), dict(hip=(0.12, 0.34), lean=20, x=0.11, out=15), 'back', props=rack(),
       spec=('Langhantel oben auf dem Trapez, Brust hoch, hüftbreiter Stand.',
             {'A': SQ_TXT['A'], 'B': 'Ganz unten: Knie weit vorn, Hüfte kaum nach hinten, Oberkörper aufrecht.'},
             'Oberkörper bleibt aufrecht, Fersen am Boden.'))
squat2('m-squat-front', STAND_SQ, UPR, 'front', props=rack(),
       spec=('Langhantel vorn auf den Schultern, Ellbogen hoch, Füße schulterbreit.',
             {'A': SQ_TXT['A'], 'B': 'Unten: Oberschenkel mindestens waagrecht, Oberkörper aufrecht, Ellbogen hoch.'}, RUHIG_SQ))
squat2('m-squat-db', STAND_SQ, dict(hip=(0.22, 0.42), lean=32), 'hang',
       spec=('Je eine Kurzhantel seitlich neben dem Körper, Füße schulterbreit.',
             {'A': SQ_TXT['A'], 'B': 'Unten: Oberschenkel waagrecht, Hanteln hängen senkrecht neben den Beinen.'}, RUHIG_SQ))
squat2('m-squat-db-front', STAND_SQ, UPR, 'db_sh',
       spec=('Je eine Hantel vorn auf den Schultern, Füße schulterbreit.',
             {'A': SQ_TXT['A'], 'B': 'Unten: Oberschenkel waagrecht, Oberkörper aufrecht.'}, RUHIG_SQ))
squat2('m-squat-goblet', dict(STAND_SQ, out=20), dict(hip=(0.16, 0.36), lean=24, out=20), 'goblet', extra={'axis': 'z'},
       spec=('Eine Hantel senkrecht mit beiden Händen vor der Brust, Füße etwas weiter als schulterbreit, Zehen nach außen.',
             {'A': SQ_TXT['A'], 'B': 'Tief unten, Oberkörper aufrecht, Hantel bleibt vor der Brust.'}, RUHIG_SQ))
squat2('m-squat-overhead', dict(STAND_SQ, x=0.18, out=18), dict(hip=(0.16, 0.38), lean=24, x=0.18, out=18), 'over',
       spec=('Langhantel mit weitem Griff über dem Kopf, Arme gestreckt, Füße weiter als schulterbreit.',
             {'A': 'Aufrecht, Stange über dem Kopf.', 'B': 'Unten: Oberschenkel waagrecht, Stange bleibt senkrecht über der Fußmitte.'},
             'Arme bleiben gestreckt über dem Kopf.'))
squat2('m-squat-zercher', STAND_SQ, dict(hip=(0.2, 0.42), lean=28), 'zercher', props=rack(),
       spec=('Langhantel in den Ellbeugen vor dem Bauch, Hände verschränkt, Füße schulterbreit.',
             {'A': SQ_TXT['A'], 'B': 'Unten: Oberschenkel waagrecht, Stange bleibt in den Ellbeugen.'}, RUHIG_SQ))
squat2('m-squat-bw', STAND_SQ, dict(PAR, lean=34), 'front_reach', hold='none',
       spec=('Aufrecht, Füße schulterbreit, Fußspitzen leicht nach außen, Arme zum Gleichgewicht nach vorn.', SQ_TXT, RUHIG_SQ))
squat2('m-squat-prisoner', dict(STAND_SQ, x=0.1), dict(hip=(0.24, 0.42), lean=32, x=0.1, out=15), 'head', hold='none',
       spec=('Hüftbreit, Hände hinter dem Kopf, Ellbogen seitlich.', SQ_TXT, 'Ellbogen bleiben seitlich, Oberkörper aufrecht.'))
squat2('m-squat-hold', STAND_SQ, dict(PAR, lean=32), 'front_reach', hold='none', seq=HOLD,
       spec=('Füße schulterbreit, Arme nach vorn.', {'A': 'Aufrecht stehend.', 'B': 'Gehalten: Oberschenkel waagrecht.'},
             'In der Hocke bewegt sich nichts.'))
squat2('m-horse-stance', dict(STAND_SQ, x=0.3, out=30), dict(hip=(0.06, 0.40), lean=10, x=0.3, out=30), 'hips', hold='none',
       seq=[['A', 'B', 30], ['B', 'B', 72], ['B', 'A', 26]],
       spec=('Sehr breit stehen, Zehen leicht nach außen, Hände an den Hüften.',
             {'A': 'Aufrecht im breiten Stand.', 'B': 'Tiefe, breite Hocke, Hüfte unter den Knien, gehalten.'},
             'Oberkörper aufrecht, Knie nach außen.'))
squat2('m-squat-braced', dict(STAND_SQ, x=0.16), dict(hip=(0.2, 0.36), lean=28, x=0.16, out=15), 'front_reach',
       spec=('Etwas weiter als schulterbreit, Hantelscheibe mit gestreckten Armen vor dem Körper.',
             {'A': 'Aufrecht, Scheibe vorn.', 'B': 'Tief unten, Scheibe bleibt mit gestreckten Armen vorn.'}, RUHIG_SQ))
squat2('m-squat-plie', dict(STAND_SQ, x=0.26, out=40), dict(hip=(0.04, 0.46), lean=8, x=0.26, out=40), 'center',
       spec=('Sehr breiter Stand, Zehen nach außen, eine Kurzhantel senkrecht mit beiden Händen zwischen den Beinen.',
             {'A': 'Aufrecht, Arme hängen mit der Hantel.', 'B': 'Unten: Oberschenkel waagrecht, Knie nach außen.'},
             'Arme bleiben ruhig, nur die Beine arbeiten.'), extra={'axis': 'z'})

# Kniebeuge auf Box bzw. Bank (Gesäß setzt ab)
BOX_TXT = {'A': 'Aufrecht stehend vor der Box.', 'B': 'Gesäß sitzt auf der Box, Schienbeine fast senkrecht, Rücken gerade.'}
BOX_SIT = {'hip': (0.3, 0.47), 'lean': 30}
BOX_SEQ = [['A', 'B', 24], ['B', 'B', 14], ['B', 'A', 18], ['A', 'A', 6]]


def _box_sq(mid, load, start, a=STAND_SQ, b=BOX_SIT, top=0.37, extra_props=(), hold='both', box_y=0.36, cam=FRONT, extra=None):
    squat2(mid, a, b, load, hold=hold, cam=cam, props=[low_box(y=box_y, top=top)] + list(extra_props), seq=BOX_SEQ, extra=extra,
           spec=(start, BOX_TXT, 'Auf der Box kurz absetzen ohne abzufedern, dann aufstehen; Rücken gerade.'))


_box_sq('m-box-squat', 'back', 'Langhantel auf dem oberen Rücken, Box in Parallelhöhe hinter dem Körper.')
_box_sq('m-box-squat-bands', 'back', 'Langhantel auf dem oberen Rücken, Box dahinter, Bänder von den Hantelenden zum Boden.',
        extra_props=bands_floor(y=0.12))
_box_sq('m-box-squat-chains', 'back', 'Langhantel auf dem oberen Rücken, Box dahinter, Ketten von den Hantelenden zum Boden.',
        extra_props=chains(y=0.12))
_box_sq('m-box-squat-revbands', 'back', 'Langhantel auf dem oberen Rücken, Box dahinter, Bänder von oben am Rack zur Stange.',
        extra_props=rack() + bands_top(y=0.12))
_box_sq('m-box-squat-low-wide', 'back', 'Langhantel auf dem oberen Rücken, sehr breiter Stand, niedrige Box unter Parallel.',
        a=dict(STAND_SQ, x=0.25, out=30), b={'hip': (0.3, 0.40), 'lean': 34, 'x': 0.25, 'out': 30}, top=0.30)
_box_sq('m-squat-bench', 'back', 'Langhantel auf dem oberen Rücken, Flachbank quer hinter dem Körper.', top=0.42, box_y=0.38,
        b={'hip': (0.32, 0.52), 'lean': 30})
_box_sq('m-squat-front-bench', 'front', 'Langhantel vorn auf den Schultern, Flachbank hinter dem Körper.', top=0.42, box_y=0.38,
        b={'hip': (0.3, 0.52), 'lean': 22})
_box_sq('m-squat-db-bench', 'hang', 'Je eine Kurzhantel seitlich, Flachbank hinter dem Körper.', top=0.42, box_y=0.38,
        b={'hip': (0.32, 0.52), 'lean': 30})

# Ablagen auf Tiefe (Pin Squat)
def bar_z(mid, pose='B', grip=0.45):
    from lib import grip_at
    m = M[mid]
    return round(grip_at(m['poses'][pose], m['anchor'], grip=grip)[2], 3)


squat2('m-squat-pins', STAND_SQ, PAR, 'back', props=[],
       seq=[['A', 'B', 24], ['B', 'B', 48], ['B', 'A', 16], ['A', 'A', 6]],
       spec=('Langhantel auf dem oberen Rücken im Rack, Ablagen auf Höhe der Stange in der Hocke.',
             {'A': 'Aufrecht stehend.', 'B': 'Stange liegt auf den Ablagen, 2 Sekunden unter Spannung gehalten.'},
             'Rücken gerade, explosiv aufstehen.'))
M['m-squat-pins']['props'] = rack(pins=bar_z('m-squat-pins') - 0.03)
squat2('m-squat-pins-revbands', STAND_SQ, PAR, 'back', props=[],
       spec=('Langhantel im Rack auf dem oberen Rücken, Ablagen auf Tiefe, Bänder von oben am Rack zur Stange.', SQ_TXT, RUHIG_SQ))
M['m-squat-pins-revbands']['props'] = rack(pins=bar_z('m-squat-pins-revbands') - 0.03) + bands_top(y=0.12)

# Multipresse
SMITH_EQ = {'machine': smith_bar(), 'barbell': smith_bar()}
squat2('m-squat-smith-narrow', dict(hip=(-0.04, 0.87), lean=0, x=0.09, out=8), dict(hip=(0.12, 0.42), lean=18, x=0.09, out=8), 'back',
       hold='both', props=SMITH, extra={'equip': SMITH_EQ},
       spec=('Stange der Multipresse auf dem oberen Rücken, Füße eng (etwa hüftbreit) und etwas vor der Stange.',
             {'A': 'Aufrecht, Stange auf dem Rücken.', 'B': 'Unten: Oberschenkel waagrecht, Stange senkrecht in der Führung.'},
             'Stange läuft senkrecht, Knie zeigen in Richtung der Zehen.'))
squat2('m-squat-smith', dict(hip=(-0.04, 0.87), lean=0), dict(hip=(0.12, 0.42), lean=20), 'back', hold='both',
       props=SMITH, extra={'equip': SMITH_EQ},
       spec=('Stange der Multipresse auf dem oberen Rücken, Füße schulterbreit etwas vor der Stange.',
             {'A': 'Aufrecht, Stange auf dem Rücken.', 'B': 'Unten: Oberschenkel waagrecht, Stange senkrecht darunter in der Führung.'},
             'Stange läuft senkrecht, Rücken gerade.'))
squat2('m-squat-smith-chair', dict(hip=(0.12, 0.86), lean=-4), dict(hip=(0.18, 0.44), lean=8), 'back', hold='both',
       props=SMITH, extra={'equip': SMITH_EQ},
       spec=('Stange der Multipresse auf dem oberen Rücken, Füße etwa 45 cm vor dem Körper.',
             {'A': 'Aufrecht, leicht nach hinten an die Stange gelehnt.', 'B': 'Wie auf einen Stuhl gesetzt: Oberschenkel waagrecht, Schienbeine senkrecht.'},
             'Oberkörper aufrecht, Stange senkrecht in der Führung.'))

# Thruster: Frontkniebeuge, beim Aufstehen über den Kopf drücken
THR_SEQ = [['A', 'B', 20], ['B', 'C', 24], ['C', 'C', 6], ['C', 'A', 18], ['A', 'A', 4]]


def thruster(mid, rack_kind, start, hold='both'):
    pa, ana = squat_pose(load=rack_kind, **STAND_SQ)
    pb, anb = squat_pose(load=rack_kind, near=pa, **UPR)
    pc, anc = squat_pose(load='db_over' if rack_kind == 'db_sh' else 'over', **STAND_SQ)
    poses = {k: dict(p, **_shift(a)) for k, p, a in (('A', pa, ana), ('B', pb, anb), ('C', pc, anc))}
    mv(mid, poses, ['root', [0, 0, 0]], hold=hold, seq=THR_SEQ,
       spec=(start, {'A': 'Aufrecht, Last vorn auf den Schultern.', 'B': 'Frontkniebeuge unten, Oberschenkel waagrecht.',
                     'C': 'Aufgestanden und Last in einer Bewegung über den Kopf gedrückt, Arme gestreckt.'},
             'Aufstehen und Drücken gehen fließend ineinander über.'))


thruster('m-thruster', 'front', 'Langhantel vorn auf den Schultern, Füße schulterbreit.')
thruster('m-thruster-db', 'db_sh', 'Je eine Hantel vorn auf den Schultern, Füße schulterbreit.')

squat2('m-squat-overhead-one', dict(STAND_SQ, x=0.16, out=18), dict(hip=(0.18, 0.40), lean=26, x=0.16, out=18), 'kb_over_l',
       hold='L', seq=DOWN,
       spec=('Kettlebell mit dem linken Arm gestreckt über dem Kopf, Füße weiter als schulterbreit.',
             {'A': 'Aufrecht, Kettlebell über dem Kopf.', 'B': 'Unten: Oberschenkel waagrecht, Arm bleibt senkrecht über der Schulter.'},
             'Der Arm mit der Kettlebell bleibt gestreckt, Blick nach vorn.'))
squat2('m-squat-kb-front', STAND_SQ, UPR, 'db_sh', hold='both',
       spec=('Zwei Kettlebells vorn auf den Schultern, Füße schulterbreit.',
             {'A': SQ_TXT['A'], 'B': 'So tief wie möglich, unten kurz halten.'}, RUHIG_SQ), seq=PAUSE)

# Frankenstein-Kniebeuge: Stange auf den Schultern, Arme frei nach vorn
FRANK = [{'t': 'line', 'from': {'at': 'clavL', 'off': [0.75, -0.07, 0.02]}, 'to': {'at': 'clavR', 'off': [-0.75, -0.07, 0.02]}, 'r': 0.014}] + [
    {'t': 'line', 'from': {'at': 'clav' + s, 'off': [sx * 0.6, -0.07, 0.02]}, 'to': {'at': 'clav' + s, 'off': [sx * 0.66, -0.07, 0.02]}, 'r': 0.2}
    for s, sx in (('L', 1), ('R', -1))]
squat2('m-squat-frankenstein', STAND_SQ, UPR, 'front_reach', hold='none', extra={'equip': {'barbell': FRANK}},
       props=[],
       spec=('Langhantel vorn auf den Schultern, Hände lösen den Griff, Arme gestreckt nach vorn.',
             {'A': 'Aufrecht, Arme nach vorn.', 'B': 'Frontkniebeuge unten, Stange liegt frei auf den Schultern.'},
             'Arme bleiben waagrecht nach vorn, Oberkörper aufrecht.'))

# Hack Squat mit Langhantel: Stange hinter den Beinen
squat2('m-squat-bar-hack', dict(hip=(0.04, 0.87), lean=6), dict(hip=(0.2, 0.55), lean=16), 'behind',
       spec=('Langhantel hinter dem Körper mit gestreckten Armen, schulterbreiter Griff, Füße schulterbreit.',
             {'A': 'Aufrecht, Stange hinter dem Gesäß.', 'B': 'Unten: Oberschenkel waagrecht, Stange nahe hinter den Waden.'},
             'Arme bleiben gestreckt, Kopf hoch, Rücken gerade.'))

# Hindu-Kniebeuge: Fersen heben unten, Arme schwingen
pa, ana = squat_pose(load='none', **STAND_SQ)
pa = arms_c(pa, ana, (-0.18, -0.48, 0.2), (0.2, 0, 1))
pb, anb = squat_pose(hip=(0.04, 0.38), lean=8, heel=35, load='none')
pb = arms_c(pb, anb, (-0.05, -0.62, 0.18), (0.2, 0, 1))
pc, anc = squat_pose(load='none', **STAND_SQ)
pc = arms_c(pc, anc, (0.5, 0.0, 0.15), (-0.2, -1, 0.3))
mv('m-hindu-squat', {k: dict(p, **_shift(a)) for k, p, a in (('A', pa, ana), ('B', pb, anb), ('C', pc, anc))}, ['root', [0, 0, 0]],
   seq=[['A', 'B', 18], ['B', 'C', 18], ['C', 'A', 10]],
   spec=('Schulterbreit, Arme leicht hinter dem Körper.',
         {'A': 'Aufrecht, Arme hinter dem Körper.', 'B': 'Tief unten auf den Fußballen, Fersen angehoben, Rücken senkrecht, Hände an den Fersen.',
          'C': 'Aufgestanden, Fersen am Boden, Arme nach vorn vor die Brust geschwungen.'},
         'Fließend ohne Pause.'))


# ---------- Maschinen ----------
def _u(lean):
    a = math.radians(lean)
    return (0.0, -math.sin(a), math.cos(a))


def rail_pad(lean, back=0.2, r=0.08, lo='root', hi='neck', color='#33405A'):
    """Rückenpolster, das mit dem Körper gleitet (Linie entlang des Rückens)."""
    u = _u(lean); n = (0.0, -u[2] * -1 if False else u[2] * 1, -u[1] * -1 if False else u[1])
    n = (0.0, math.cos(math.radians(lean)), math.sin(math.radians(lean)))  # nach hinten aus dem Rücken
    off = [0, n[1] * back, n[2] * back]
    return {'t': 'line', 'from': {'at': lo, 'off': [0, off[1] - u[1] * 0.22, off[2] - u[2] * 0.22]}, 'to': {'at': hi, 'off': off}, 'r': r,
            'color': color}


def rails(p0, lean, x=0.32, lo=-0.7, hi=1.1):
    u = _u(lean)
    return [{'t': 'line', 'from': [sx * x, p0[0] + u[1] * lo, p0[1] + u[2] * lo], 'to': [sx * x, p0[0] + u[1] * hi, p0[1] + u[2] * hi],
             'r': 0.025} for sx in (-1, 1)]


def plate_at(feet_y, feet_z, ang, w=0.32, d=0.3, color=MID):
    """Fußplatte bei (y, z), um ang Grad gekippt (0 = waagrecht)."""
    return box([0, feet_y, feet_z], [w, d, 0.02], color, rot=ang)


def fixed_feet(pose, an, l, foot, pole=(0.25, -1, 0.2), r=None):
    return feet(pose, an, l, r=r, pole=pole, foot=foot)


def hack(mid, lean=-30, ank=(-0.35, 0.14), hip_a=(0.0, 0.9), d=0.32, x=0.13, out=12, start='', pad_seq=None, seq=None, cam=None,
         pend=False):
    u = _u(lean)
    out_p = {}
    for k, dd in (('A', 0.0), ('B', d)):
        hip = (hip_a[0] - u[1] * dd, hip_a[1] - u[2] * dd)
        lean_k = lean + (12 if (pend and k == 'B') else 0)
        p, an = body(hip, lean_k, head=lean_k + 10)
        l, f = stance(x, out)
        p = feet(p, an, (l[0], ank[0], ank[1]), pole=knees(out), foot=[f[0], f[1], 0.12])
        p = arms_c(p, an, (0.12, 0.08, 0.2), (-0.2, -1, 0.6), near=out_p.get('A'))
        out_p[k] = dict(p, **_shift(an))
    base = [hip_a[0] + 0.0, hip_a[1]]
    props = [rail_pad(lean), plate_at(ank[0] - 0.04, ank[1] - 0.09, 12)] + rails((hip_a[0] + 0.25 * math.cos(math.radians(lean)), hip_a[1] + 0.25 * math.sin(math.radians(lean))), lean)
    props += [{'t': 'line', 'from': {'at': 'clav' + s, 'off': [0, 0.08, 0.07]}, 'to': {'at': 'clav' + s, 'off': [0, -0.14, 0.07]}, 'r': 0.045,
               'color': '#33405A'} for s in 'LR']
    mv(mid, out_p, ['root', [0, 0, 0]], cam=cam or {'cam': [3.0, -2.2, 1.3], 'target': [0, 0, 0.7], 'lens': 44}, props=props,
       seq=seq or DOWN, ground='none', spec=start)


hack('m-hack-squat', start=('In der Hackenschmidt-Maschine, Rücken am Polster, Schultern unter den Polstern, Füße schulterbreit auf der Plattform.',
                           {'A': 'Beine fast gestreckt, Knie nicht durchgedrückt.', 'B': 'Unten: Knie etwa 90 Grad gebeugt, Oberschenkel parallel zur Plattform.'},
                           'Rücken bleibt am Polster, Fersen auf der Plattform.', 'Füße stehen auf der Plattform; das Polster gleitet mit.'))
hack('m-hack-squat-narrow', x=0.06, out=10,
     start=('In der Hackenschmidt-Maschine, Rücken am Polster, Füße eng (wenige Zentimeter) auf der Plattform, Zehen leicht nach außen.',
            {'A': 'Beine fast gestreckt.', 'B': 'Unten: Oberschenkel parallel zur Plattform.'},
            'Rücken bleibt am Polster, Kopf hoch.', 'Füße stehen auf der Plattform; das Polster gleitet mit.'))
hack('m-hack-squat-pause', seq=PAUSE, d=0.36,
     start=('In der Hackenschmidt-Maschine, Rücken am Polster, Schultern unter den Polstern.',
            {'A': 'Beine fast gestreckt.', 'B': 'Tief unten, 1 bis 2 Sekunden angehalten.'},
            'Rücken bleibt am Polster.', 'Füße stehen auf der Plattform; das Polster gleitet mit.'))
hack('m-pendulum-squat', lean=-18, ank=(-0.3, 0.12), hip_a=(0.02, 0.9), d=0.38, pend=True,
     start=('In der Pendel-Kniebeugemaschine, Rücken am Polster, Schultern unter den Polstern, Füße mittig auf der Plattform.',
            {'A': 'Beine fast gestreckt.', 'B': 'Tief unten, das Polster ist im Bogen mitgeschwungen.'},
            'Rumpf fest am Polster.', 'Füße stehen auf der Plattform; das Polster schwingt mit.'))


def sled_lines(at_l, at_r, n, v, base=0.07, span=(-0.12, 0.0, 0.12, 0.24), w=0.3, r=0.035):
    """Fußplatte aus Querstangen, die mit den Füßen wandert: Mitte am Knochenende at_l/at_r plus base·n, entlang v verteilt."""
    out = []
    for t in span:
        o = [0, n[1] * base + v[1] * t, n[2] * base + v[2] * t]
        out.append({'t': 'line', 'from': {'at': at_l, 'off': [w - 0.13, o[1], o[2]]}, 'to': {'at': at_r, 'off': [-(w - 0.13), o[1], o[2]]}, 'r': r})
    return out


def leg_press(mid, start, poses_txt, x=0.13, out=10, d=0.3, ext=0.78, one=False, seq=None, calf=False, side_rot=0, hi=0.0,
              ruhig='Rücken und Gesäß bleiben am Polster, Knie zeigen in Richtung Zehen.'):
    """45°-Beinpresse: Körper fest im Sitz (Lehne −50°), die Platte läuft unter 45° nach vorn oben."""
    hip = (0.1, 0.45)
    dd = (0.0, -0.7071, 0.7071)          # Schubrichtung der Platte
    v = (0.0, 0.7071, 0.7071)            # entlang der Platte zum oberen Rand
    a = math.radians(-50)
    ang = (hip[0] + dd[1] * ext - v[1] * hi, hip[1] + dd[2] * ext - v[2] * hi)
    poses = {}
    for k in ('A', 'B'):
        p, an = body(hip, -50, head=-35, side_=side_rot)
        if calf:
            ank = ang
            fdir = [0, 0.7071 + (-0.45 if k == 'B' else 0.15), 0.7071 + (0.45 if k == 'B' else -0.15)]
            if k == 'B':
                ank = (ang[0] + dd[1] * 0.07, ang[1] + dd[2] * 0.07)
        else:
            s = 0 if k == 'A' else d
            ank = (ang[0] - dd[1] * s, ang[1] - dd[2] * s)
            fdir = [0, 0.7071, 0.7071]
        pl = (0.35, -1, 0.3)
        q = dict(p)
        q.update(stand_on(q, an, 'L', [x, ank[0], ank[1]], pl, foot=fdir))
        if one:
            q.update(stand_on(q, an, 'R', [-0.2, hip[0] - 0.42, 0.08], (-0.2, -1, 0.3)))
        else:
            q.update(stand_on(q, an, 'R', [-x, ank[0], ank[1]], (-pl[0], pl[1], pl[2]), foot=fdir))
        q = arms_c(q, an, (0.05, -0.52, 0.26), (-0.3, 0.2, 1), near=poses.get('A'))
        poses[k] = dict(q, **_shift(an))
    n = dd
    at = 'foot' if calf else 'shin'
    props = sled_lines(at + 'L', at + ('L' if one else 'R'), n, v, base=0.06 if not calf else 0.02,
                       span=(-0.2, -0.08, 0.04) if calf else (-0.12, 0.0, 0.12, 0.24), w=0.3 if not one else 0.36)
    props += [box([0, hip[0] + 0.02, 0.2], [0.2, 0.18, 0.2], DARK), pad([0, hip[0] + 0.3, 0.72], [0.2, 0.05, 0.38], rot=-50)]
    props += [{'t': 'line', 'from': [sx * 0.42, hip[0] - 0.25, 0.45], 'to': [sx * 0.42, hip[0] - 1.25, 1.45], 'r': 0.025} for sx in (-1, 1)]
    mv(mid, poses, ['root', [0, 0, 0]], cam={'cam': [2.4, -2.7, 2.0], 'target': [0, -0.25, 0.65], 'lens': 40}, props=props,
       seq=seq or DOWN, ground='none', spec=(start, poses_txt, ruhig, 'Gesäß im Sitz, Füße auf der Platte; nichts sinkt ein.'))


LP_TXT = {'A': 'Beine fast gestreckt, Knie nicht durchgedrückt.', 'B': 'Platte abgesenkt, Knie etwa 90 Grad gebeugt.'}
leg_press('m-leg-press', 'In der Beinpresse, Rücken am Polster, Füße schulterbreit auf der Platte.', LP_TXT)
leg_press('m-leg-press-wide', 'In der Beinpresse, Füße etwas weiter als schulterbreit auf der Platte, Zehen leicht nach außen.',
          LP_TXT, x=0.22, out=25)
leg_press('m-leg-press-narrow', 'In der Beinpresse, Füße eng nebeneinander (wenige Zentimeter) auf der Platte.', LP_TXT, x=0.06)
leg_press('m-leg-press-one', 'In der Beinpresse, nur ein Fuß steht mittig auf der Platte, der andere am Boden.',
          {'A': 'Arbeitsbein fast gestreckt.', 'B': 'Platte abgesenkt, Knie des Arbeitsbeins etwa 90 Grad gebeugt.'}, one=True, x=0.04)
leg_press('m-leg-press-side-glute', 'In der Beinpresse, Körper leicht auf eine Hüfte gedreht, ein Fuß hoch auf der Platte, Zehen leicht nach außen.',
          {'A': 'Arbeitsbein fast gestreckt.', 'B': 'Platte abgesenkt, Knie etwa 90 Grad gebeugt.'}, one=True, x=0.1, hi=0.1, side_rot=8)
leg_press('m-leg-press-calf', 'In der Beinpresse, nur die Fußballen am unteren Rand der Platte, Beine fast gestreckt.',
          {'A': 'Fersen Richtung Körper, Waden gedehnt.', 'B': 'Platte nur mit den Waden weggedrückt, Zehenspitzen gestreckt.'},
          calf=True, ext=0.83, hi=-0.12, seq=UP, ruhig='Knie bleiben fast gestreckt; nur die Sprunggelenke bewegen sich.')


def pose2(hip, lean, l, r, pole=(0.15, -1, 0), poler=None, foot=None, footr=None, load='none', near=None, head=None, side_=0,
          twist=0, back=None):
    """Haltung mit frei gesetzten Sprunggelenken l/r (x, y, z); gibt eine Pose mit eingerechnetem Anker zurück."""
    p, an = body(hip, lean, head=head, side_=side_, twist=twist, back=back)
    p = feet(p, an, l, r=r, pole=pole, poler=poler, foot=foot, footr=footr)
    p = carry(load)(p, an, near=near) if isinstance(load, str) else load(p, an, near)
    return dict(p, **_shift(an))


ROOT0 = ['root', [0, 0, 0]]
TOE_DOWN = [0, -0.7, -0.71]      # Fuß auf den Zehen, Ferse hoch (Sprunggelenk bei z≈0,14)
TOE_PLANK = [0, -0.8, -0.6]      # Stütz: Fußballen am Boden (Sprunggelenk bei z≈0,12)

# Belt Squat: Gurt um die Hüfte, Gewicht hängt zwischen den Beinen
BELT = [{'t': 'line', 'from': {'at': 'root', 'off': [0, -0.02, -0.12]}, 'to': {'at': 'root', 'off': [0, -0.02, -0.55]}, 'r': 0.012},
        {'t': 'plate', 'at': 'root', 'off': [0, -0.02, -0.62]}] + [box([sx * 0.2, 0.0, 0.1], [0.14, 0.3, 0.1]) for sx in (-1, 1)]
pa = pose2((0.02, 0.97), 2, (0.15, 0.0, 0.25), None, pole=knees(15), foot=stance(0.15, 15)[1], load='front_reach')
pb = pose2((0.12, 0.55), 12, (0.15, 0.0, 0.25), None, pole=knees(15), foot=stance(0.15, 15)[1], load='front_reach', near=pa)
mv('m-belt-squat', {'A': pa, 'B': pb}, ROOT0, props=BELT, cam=HIGH,
   spec=('Auf den Plattformen der Belt-Squat-Maschine, Gurt um die Hüfte, das Gewicht hängt an der Hüfte.',
         {'A': 'Aufrecht stehend.', 'B': 'Tief in der Hocke, Oberkörper aufrecht.'}, 'Oberkörper aufrecht, Druck über die Fußmitte.',
         'Füße stehen flach auf den Plattformen.'))

# Gewichtsgürtel zwischen zwei Bänken (Kniebeuge mit Zusatzgewicht)
mv('m-squat-belt-benches', {'A': pa, 'B': pb}, ROOT0, props=BELT[:2] + [box([sx * 0.22, 0.0, 0.1], [0.12, 0.5, 0.1], '#2A3142') for sx in (-1, 1)],
   cam=HIGH, spec=('Auf zwei Bänken schulterbreit stehen, Gewichtsgürtel um die Hüfte, das Gewicht hängt zwischen den Bänken.',
                   {'A': 'Aufrecht stehend.', 'B': 'Unten: Oberschenkel waagrecht.'}, 'Oberkörper aufrecht.', 'Füße stehen flach auf den Bänken.'))

# Kniebeuge im Knien: von den Fersen in den aufrechten Kniestand
def kneel(phi, lean, load='none', near=None, ky=0.0, kx=0.12, head=None, toes=False):
    """Kniend, Knie bei (±kx, ky, 0,06): phi = Neigung der Oberschenkel (0 aufrechter Kniestand, 70 Gesäß auf den
    Fersen); Schienbeine liegen flach nach hinten."""
    a = math.radians(phi)
    hip = (0.0, ky + 0.45 * math.sin(a), 0.06 + 0.45 * math.cos(a))
    p, an = body(hip, lean, head=head)
    H = fk(p, an)
    for s, sx in (('L', 1), ('R', -1)):
        h = H['thigh' + s][0]
        p['thigh' + s] = point('thigh' + s, [sx * kx - h[0], ky - h[1], 0.06 - h[2]])
        p['shin' + s] = point('shin' + s, [0, 1, 0.02])
        p['foot' + s] = point('foot' + s, [0, 0.3, -1] if toes else [0, 1, -0.12])
    p = carry(load)(p, an, near=near) if isinstance(load, str) else load(p, an, near)
    return dict(p, **_shift(an))


ka = kneel(0, 2, 'back')
kb = kneel(68, 30, 'back', near=ka)
mv('m-squat-kneeling', {'A': kb, 'B': ka}, ROOT0, props=rack(), ground='floor', seq=UP, hold='both',
   spec=('Kniend auf einer Matte, Langhantel auf dem oberen Rücken.',
         {'A': 'Gesäß nach hinten Richtung Fersen gesetzt.', 'B': 'Hüfte nach vorn gestreckt, aufrechter Kniestand.'},
         'Knie bleiben am Boden, Rücken gerade.', 'Knie und Zehen auf dem Boden; nichts sinkt ein.'))

# Sissy Squat mit Gewicht: Knie weit nach vorn, Oberkörper nach hinten
def sissy(k):
    hip = (0.02, 0.86) if k == 'A' else (-0.14, 0.52)
    lean = 0 if k == 'A' else -38
    heel = 0 if k == 'A' else 30
    l, f = stance(0.12, 10)
    p, an = body(hip, lean, head=lean + 25)
    f2 = [f[0], f[1], -0.15 - math.tan(math.radians(heel))]
    z = 0.05 + 0.15 * math.sin(math.radians(heel))
    p = feet(p, an, (l[0], 0.0, z), pole=(0.1, -1, 0.3), foot=f2)
    p = arms_c(p, an, (0.16, -0.12, 0.06), (0.3, -1, 0.5), sides='R')
    p = hands_w(p, an, [0.45, -0.05, 1.05], (0.3, 0.3, -1), sides='L')
    return dict(p, **_shift(an))


mv('m-sissy-squat-weighted', {'A': sissy('A'), 'B': sissy('B')}, ROOT0, hold='R',
   props=[box([0.5, 0.0, 1.1], [0.035, 0.035, 1.1], DARK)], extra={'equip': {'barbell': [{'t': 'plate', 'hand': 'R'}], 'plate': [{'t': 'plate', 'hand': 'R'}]}},
   spec=('Schulterbreit, eine Hand hält sich am Rack fest, die andere hält eine Hantelscheibe vor der Brust.',
         {'A': 'Aufrecht stehend.', 'B': 'Knie weit nach vorn gebeugt, auf den Fußballen, Oberkörper nach hinten geneigt; Hüfte bleibt gestreckt.'},
         'Hüfte und Oberkörper bilden eine Linie.'))

# Spanische Kniebeuge: Band hinter den Knien hält die Schienbeine senkrecht
SPAN = [{'t': 'line', 'from': [sx * 0.7, -0.75, 0.45], 'to': {'at': 'thigh' + s, 'off': [0, 0.06, 0]}, 'band': True, 'r': 0.014}
        for s, sx in (('L', 1), ('R', -1))] + [box([sx * 0.7, -0.75, 0.6], [0.04, 0.04, 0.6], DARK) for sx in (-1, 1)]
pa = pose2((0.03, 0.86), 2, (0.13, 0.0, 0.065), None, pole=knees(8), load='front_reach')
pb = pose2((0.26, 0.48), 6, (0.13, 0.0, 0.065), None, pole=knees(8), load='front_reach', near=pa)
mv('m-spanish-squat', {'A': pa, 'B': pb}, ROOT0, props=SPAN, cam=HIGH,
   spec=('Schweres Band um zwei Pfosten vor dem Körper, von hinten um beide Kniekehlen; zurückgetreten, bis das Band spannt.',
         {'A': 'Aufrecht stehend, Band gespannt.', 'B': 'In die Hocke gesetzt: Schienbeine senkrecht, Oberkörper aufrecht, das Band hält die Knie.'},
         'Schienbeine bleiben senkrecht.'))

# Jefferson-Kniebeuge: Stange längs zwischen den Beinen, eine Hand vorn, eine hinten
JEFF = [{'t': 'line', 'from': {'at': 'hands', 'off': [0, -0.9, 0]}, 'to': {'at': 'hands', 'off': [0, 0.9, 0]}, 'r': 0.014}] + [
    {'t': 'line', 'from': {'at': 'hands', 'off': [0, sy * 0.6, 0]}, 'to': {'at': 'hands', 'off': [0, sy * 0.66, 0]}, 'r': 0.2} for sy in (-1, 1)]


def jeff(k, near=None):
    hip = (0.0, 0.04, 0.86) if k == 'A' else (0.0, 0.08, 0.57)
    lean = 4 if k == 'A' else 14
    p, an = body(hip, lean)
    p = feet(p, an, (0.3, 0.0), pole=knees(30), foot=stance(0.3, 30)[1])
    sl, _ = shoulders(p, an)
    z = sl[2] - 0.6
    p = hands_w(p, an, [0.02, -0.16, z], (1, 0.2, 0), tr=[-0.02, 0.2, z], poler=(-1, -0.2, 0), near=near)
    return dict(p, **_shift(an))


ja = jeff('A')
mv('m-jefferson-squat', {'A': ja, 'B': jeff('B', near=ja)}, ROOT0, hold='both', extra={'equip': {'barbell': JEFF}}, cam=HIGH,
   spec=('Langhantel liegt längs zwischen den Füßen, breiter Stand über der Stange; rechte Hand greift vorn, linke Hand hinten (Neutralgriff).',
         {'A': 'Aufrecht, Stange hängt zwischen den Beinen.', 'B': 'Unten: Oberschenkel etwa waagrecht, Rücken gerade, Stange knapp über dem Boden.'},
         'Arme bleiben gestreckt, Kopf hoch.'))

# Landmine: Kniebeuge mit Stange vor der Brust, beim Aufstehen nach vorn oben drücken
LM_PIVOT = [0, -1.45, 0.05]
LANDMINE = [{'t': 'line', 'from': LM_PIVOT, 'to': 'hands', 'r': 0.016}, box([0, -1.45, 0.03], [0.08, 0.08, 0.03], DARK)]
pa = pose2((0.0, 0.02, 0.87), 4, (0.16, 0.0, 0.062), None, pole=knees(15), foot=stance(0.16, 15)[1], load='goblet')
pb = pose2((0.0, 0.18, 0.4), 26, (0.16, 0.0, 0.062), None, pole=knees(15), foot=stance(0.16, 15)[1], load='goblet', near=pa)
pc = pose2((0.0, 0.02, 0.87), 6, (0.16, 0.0, 0.062), None, pole=knees(15), foot=stance(0.16, 15)[1],
           load=lambda p, an, near: arms_c(p, an, (0.45, 0.32, 0.06), (0.1, -1, 0.6), near=near))
mv('m-landmine-squat-press', {'A': pa, 'B': pb, 'C': pc}, ROOT0, hold='none', props=LANDMINE, seq=THR_SEQ, cam=HIGH,
   spec=('Mit dem Gesicht zur Landmine, Füße etwas weiter als schulterbreit, Stangenende mit beiden Händen vor der Brust.',
         {'A': 'Aufrecht, Stangenende vor der Brust.', 'B': 'In der Hocke, mindestens Oberschenkel waagrecht, Stange vor der Brust.',
          'C': 'Aufgestanden und die Stange nach vorn oben gedrückt, Arme gestreckt.'},
         'Aufstehen und Drücken gehen fließend ineinander über.'))

# Squat Thrust: Hocke, Hände auf den Boden, Füße zurück in den Stütz, wieder zurück und aufstehen
FL = [0, -1, 0]   # Hand flach, Finger nach vorn


def _plank(hip_z=0.45, lean=75, near=None):
    p, an = body((0.0, hip_z), lean)
    for s, sx in (('L', 1), ('R', -1)):
        p.update(stand_on(p, an, s, [sx * 0.12, 0.78, 0.125], (0, -1, -0.4), foot=TOE_PLANK))
    sl, sr = shoulders(p, an)
    p = hands_w(p, an, [0.19, sl[1], 0.072], (0, 0.3, 1), hand=FL, near=near)
    return dict(p, **_shift(an))


def _crouch(near=None):
    p, an = body((0.15, 0.36), 58)
    p = feet(p, an, (0.14, 0.0), pole=knees(15), foot=stance(0.14, 15)[1])
    sl, _ = shoulders(p, an)
    p = hands_w(p, an, [0.19, sl[1] - 0.05, 0.072], (0, 0.3, 1), hand=FL, near=near)
    return dict(p, **_shift(an))


st = pose2((0.02, 0.87), 4, (0.14, 0.0, 0.062), None, pole=knees(12), foot=stance(0.14, 12)[1], load='hang')
cr = _crouch(near=st)
mv('m-squat-thrust', {'A': st, 'B': cr, 'C': _plank(near=cr)}, ROOT0,
   seq=[['A', 'B', 14], ['B', 'C', 10], ['C', 'C', 4], ['C', 'B', 10], ['B', 'A', 14], ['A', 'A', 4]], cam=HIGH,
   spec=('Aufrecht stehend.', {'A': 'Aufrecht.', 'B': 'Hocke, Hände flach vor den Füßen am Boden.', 'C': 'Füße nach hinten gesprungen: Liegestützposition, Körper gerade.'},
         'Hände bleiben am Boden, während die Füße zurück und wieder nach vorn springen.', 'Hände und Füße auf dem Boden; nichts sinkt ein.'))

# Kosaken-Kniebeuge und seitliche Kniebeugen
UPTOE = [0.25, -0.45, 0.85]   # Ferse am Boden, Zehen zeigen nach oben


def side_sq(shift, depth, lean, x=0.42, load='front_reach', toe_up=True, near=None, head=None):
    hip = (shift, 0.06, depth)
    p, an = body(hip, lean, head=head)
    l, f = stance(x, 25)
    fr = [-UPTOE[0], UPTOE[1], UPTOE[2]] if toe_up and shift > 0.05 else [-f[0], f[1], f[2]]
    p = feet(p, an, (x, 0.0), r=(-x, 0.0, 0.07 if toe_up and shift > 0.05 else 0.062), pole=knees(25), foot=f, footr=fr)
    p = carry(load)(p, an, near=near) if isinstance(load, str) else load(p, an, near)
    return dict(p, **_shift(an))


ca = side_sq(0.0, 0.86, 4)
mv('m-cossack-squat', {'A': ca, 'B': side_sq(0.32, 0.36, 26, near=ca)}, ROOT0, cam={'cam': [0.9, -3.6, 1.3], 'target': [0, 0, 0.65], 'lens': 44},
   spec=('Sehr breiter Stand, Zehen leicht nach außen, Arme zum Gleichgewicht nach vorn.',
         {'A': 'Aufrecht im breiten Stand.', 'B': 'Gewicht auf dem linken Bein, Knie tief gebeugt; rechtes Bein gestreckt, Ferse am Boden, Zehen zeigen nach oben.'},
         'Rücken gerade; über die Mitte zur anderen Seite wechseln.'))
sa = side_sq(0.0, 0.84, 4, x=0.36, toe_up=False, load='hips')
mv('m-side-split-squat', {'A': sa, 'B': side_sq(0.22, 0.52, 18, x=0.36, toe_up=False, load='hips', near=sa)}, ROOT0,
   cam={'cam': [0.9, -3.6, 1.3], 'target': [0, 0, 0.7], 'lens': 44},
   spec=('Breiter Stand, Hände an den Hüften.', {'A': 'Aufrecht im breiten Stand.', 'B': 'Gewicht auf dem linken Bein, Knie gebeugt; rechtes Bein gestreckt.'},
         'Füße bleiben flach am Boden; über die Mitte zur anderen Seite.'))
sb = side_sq(0.0, 0.84, 4, x=0.36, toe_up=False, load='back')
mv('m-side-split-squat-bar', {'A': sb, 'B': side_sq(0.22, 0.52, 18, x=0.36, toe_up=False, load='back', near=sb)}, ROOT0, hold='both',
   cam={'cam': [0.9, -3.6, 1.3], 'target': [0, 0, 0.8], 'lens': 42},
   spec=('Langhantel auf dem oberen Rücken, breiter Stand, Fuß des Arbeitsbeins zeigt schräg nach außen.',
         {'A': 'Aufrecht im breiten Stand.', 'B': 'Gewicht auf dem linken Bein, Knie gebeugt; rechtes Bein gestreckt.'}, 'Oberkörper aufrecht.'))


def step_side(k, near=None):
    if k == 'A':
        return pose2((0.0, 0.03, 0.87), 4, (0.1, 0.0, 0.062), None, pole=knees(10),
                     load=lambda p, an, n: hang(p, an, sides='R'), near=near)
    p, an = body((0.24, 0.12, 0.5), 22)
    p = feet(p, an, (0.5, 0.0), r=(-0.1, 0.0, 0.062), pole=knees(25), foot=stance(0.5, 20)[1])
    p = hang(p, an, sides='R')
    return dict(p, **_shift(an))


ds = step_side('A')
mv('m-db-side-squat', {'A': ds, 'B': step_side('B', near=ds)}, ROOT0, hold='R', cam={'cam': [0.9, -3.6, 1.3], 'target': [0.2, 0, 0.7], 'lens': 44},
   spec=('Aufrecht, eine Kurzhantel in der rechten Hand.', {'A': 'Aufrecht, Füße zusammen.', 'B': 'Großer Schritt mit dem linken Fuß zur Seite, in dieses Bein gehockt; rechtes Bein gestreckt.'},
         'Oberkörper aufrecht; zurück in den Stand drücken.'))

# Dragon Squat (Hofknicks): rechter Fuß schräg hinter dem linken Bein, beide Knie beugen
da = pose2((0.0, 0.02, 0.87), 4, (0.1, 0.0, 0.062), None, pole=knees(8), load='hips')
dB = pose2((0.03, 0.12, 0.5), 14, (0.12, -0.05, 0.075), (0.2, 0.52, 0.14), pole=knees(10), poler=(0.4, -1, -0.6), footr=TOE_DOWN,
           load='hips', near=da)
mv('m-dragon-squat', {'A': da, 'B': dB}, ROOT0, cam={'cam': [1.4, -3.4, 1.3], 'target': [0, 0.1, 0.65], 'lens': 44},
   spec=('Hüftbreit, Hände an den Hüften.', {'A': 'Aufrecht stehend.', 'B': 'Rechter Fuß schräg hinter dem linken Bein abgesetzt (auf dem Fußballen), beide Knie gebeugt.'},
         'Hüfte und Schultern zeigen nach vorn; zurück in den Stand und Seite wechseln.'))

# Shrimp Squat: auf einem Bein, hinterer Fuß in der Hand, Knie tippt den Boden
def shrimp(k, near=None):
    hip = (0.0, 0.04, 0.84) if k == 'A' else (0.0, 0.16, 0.44)
    lean = 8 if k == 'A' else 34
    p, an = body(hip, lean)
    p.update(stand_on(p, an, 'L', [0.1, 0.0, 0.062 if k == 'A' else 0.078], knees(6), foot=[0.1, -1, -0.09]))
    if k == 'A':
        p.update(stand_on(p, an, 'R', [-0.1, 0.42, 0.62], (0, -1, -0.6), foot=[0, 0.6, 0.8]))
    else:
        hz = fk(p, an)['thighR'][0]
        dz = hz[2] - 0.075
        p['thighR'] = point('thighR', [-0.02, math.sqrt(max(0.45 ** 2 - dz ** 2, 0.01)), -dz])
        p['shinR'] = point('shinR', [0, 1, 0.5])
        p['footR'] = point('footR', [0, 0.6, 0.8])
    ft = fk(p, an)['footR']
    p = hands_w(p, an, [ft[0][0] - 0.02, ft[0][1] + 0.03, ft[0][2] + 0.02], (-0.6, 0.2, 0.4), sides='R', near=near)
    p = arms_c(p, an, (0.56, -0.02, 0.12), (-0.2, -1, 0.3), sides='L', near=near)
    return dict(p, **_shift(an))


sh = shrimp('A')
mv('m-shrimp-squat', {'A': sh, 'B': shrimp('B', near=sh)}, ROOT0,
   spec=('Auf dem linken Bein, das rechte Knie gebeugt, die rechte Hand hält den rechten Fuß hinter dem Körper.',
         {'A': 'Aufrecht auf einem Bein.', 'B': 'Auf dem Standbein abgesenkt, das hintere Knie berührt den Boden; linker Arm nach vorn.'},
         'Hinterer Fuß bleibt in der Hand.', 'Standfuß flach am Boden, hinteres Knie tippt nur auf; nichts sinkt ein.'))


# Seitschritte in tiefer Haltung (Verteidigungsstellung) und seitliches Gehen in der Hocke
def shuffle(cx, lx, rx, z=0.62, lean=24, load='front_reach', near=None):
    p, an = body((cx, 0.08, z), lean)
    p = feet(p, an, (lx, 0.0), r=(rx, 0.0, 0.062), pole=knees(15), foot=stance(0.2, 10)[1])
    p = carry(load)(p, an, near=near) if isinstance(load, str) else load(p, an, near)
    return dict(p, **_shift(an))


s0 = shuffle(0.0, 0.22, -0.22)
SH = {'A': s0, 'B': shuffle(0.12, 0.48, -0.22, near=s0), 'C': shuffle(0.26, 0.48, 0.04, near=s0),
      'D': shuffle(0.4, 0.74, 0.04, near=s0), 'E': shuffle(0.52, 0.74, 0.3, near=s0), 'F': shuffle(0.52, 0.74, 0.3, z=0.42, lean=34, near=s0)}
mv('m-side-slides-squat', SH, ROOT0, cam={'cam': [1.0, -4.2, 1.4], 'target': [0.3, 0, 0.65], 'lens': 40},
   seq=[['A', 'B', 8], ['B', 'C', 8], ['C', 'D', 8], ['D', 'E', 8], ['E', 'F', 14], ['F', 'E', 12], ['E', 'C', 14, ['D']], ['C', 'A', 14, ['B']]],
   spec=('Tiefe Verteidigungshaltung, Füße etwas weiter als schulterbreit, Arme vorn.',
         {'A': 'Grundstellung tief.', 'B': 'Linker Fuß tritt zur Seite.', 'C': 'Rechter Fuß schiebt nach.', 'D': 'Linker Fuß tritt erneut zur Seite.',
          'E': 'Rechter Fuß schiebt nach.', 'F': 'Kniebeuge am Ende der Seitschritte.'},
         'Hüfte bleibt tief, Füße kreuzen nie; danach in die andere Richtung zurück.'))
w0 = shuffle(0.0, 0.12, -0.12, z=0.68, lean=20, load='hips')
WK = {'A': w0, 'B': shuffle(0.11, 0.34, -0.12, z=0.68, lean=20, load='hips', near=w0), 'C': shuffle(0.22, 0.34, 0.1, z=0.68, lean=20, load='hips', near=w0),
      'D': shuffle(0.33, 0.56, 0.1, z=0.68, lean=20, load='hips', near=w0), 'E': shuffle(0.44, 0.56, 0.32, z=0.68, lean=20, load='hips', near=w0)}
mv('m-lateral-walk', WK, ROOT0, cam={'cam': [1.0, -4.2, 1.4], 'target': [0.25, 0, 0.65], 'lens': 40},
   seq=[['A', 'B', 10], ['B', 'C', 10], ['C', 'D', 10], ['D', 'E', 10], ['E', 'C', 16, ['D']], ['C', 'A', 16, ['B']]],
   spec=('Hüftbreit in halber Hocke, Hände an den Hüften (auf Wunsch Band um die Beine).',
         {'A': 'Halbe Hocke.', 'B': 'Linker Fuß tritt zur Seite.', 'C': 'Rechter Fuß folgt.', 'D': 'Linker Fuß tritt zur Seite.', 'E': 'Rechter Fuß folgt.'},
         'In der Hocke bleiben, nicht aufrichten; danach Richtung wechseln.'))

# Wand: Wall Squat, Wandsitzen
WALL = [box([0, 0.42, 1.1], [0.9, 0.08, 1.1], '#2A3142')]
wa = pose2((0.0, 0.15, 0.8), -4, (0.13, -0.25, 0.062), None, pole=knees(10), load='front_reach', head=-4)
wb = pose2((0.0, 0.2, 0.48), 0, (0.13, -0.25, 0.062), None, pole=knees(10), load='front_reach', head=0, near=wa)
WCAM = {'cam': [2.9, -2.0, 1.2], 'target': [0, 0.1, 0.7], 'lens': 44}
mv('m-wall-squat', {'A': wa, 'B': wb}, ROOT0, props=WALL, cam=WCAM,
   spec=('Rücken an der Wand, Füße etwa 50 cm vor der Wand, schulterbreit.', {'A': 'Oben, Rücken an der Wand.', 'B': 'An der Wand heruntergeglitten, Oberschenkel waagrecht.'},
         'Rücken bleibt an der Wand.'))
mv('m-wall-sit', {'A': wa, 'B': wb}, ROOT0, props=WALL, cam=WCAM, seq=HOLD,
   spec=('Rücken an der Wand, Füße vor der Wand.', {'A': 'Oben an der Wand.', 'B': 'Knie und Hüfte 90 Grad gebeugt, Knie über den Fußgelenken, gehalten.'},
         'Rücken flach an der Wand, in der Haltung bewegt sich nichts.'))


# Wand-Drills: seitlich zur Wand (Wand links), linke Hand auf Schulterhöhe an der Wand, das äußere (rechte) Knie
# marschiert, öffnet zur Seite und kreuzt vor den Körper
WD_LIFT = {None: None, 'M': [0, -1, 0], 'O': [-0.75, -0.66, 0], 'X': [0.45, -0.89, 0]}


def wall_side(knee=None, near=None):
    p, an = body((-0.03, 0.0, 0.89), 2, side_=-5, head=2)
    p.update(stand_on(p, an, 'L', [0.11, 0.0, 0.066], (0.1, -1, 0), foot=[0.12, -1, -0.09]))
    d = WD_LIFT[knee]
    if d:
        p['thighR'] = point('thighR', d)
        p['shinR'] = point('shinR', [0, -0.05, -1])
        p['footR'] = point('footR', [0, -1, -0.35])
    else:
        p.update(stand_on(p, an, 'R', [-0.11, 0.0, 0.066], (-0.1, -1, 0), foot=[-0.12, -1, -0.09]))
    p = carry('hips')(p, an, near=near)
    sl, _ = shoulders(p, an)
    p = hands_w(p, an, [0.6, sl[1] - 0.02, sl[2] + 0.02], (0.2, 0.3, -1), hand=[0, 0.1, 1], sides='L', near=near)
    return dict(p, **_shift(an))


w0 = wall_side()
mv('m-wall-drill', {'A': w0, 'M': wall_side('M', near=w0), 'O': wall_side('O', near=w0), 'X': wall_side('X', near=w0)}, ROOT0,
   props=[box([0.68, 0.0, 1.1], [0.06, 0.8, 1.1], '#2A3142')], cam={'cam': [-1.2, -3.3, 2.0], 'target': [0.1, 0, 0.8], 'lens': 42},
   seq=[['A', 'M', 9], ['M', 'A', 9]] * 2 + [['A', 'O', 11], ['O', 'A', 11]] * 2 + [['A', 'X', 11], ['X', 'A', 11]] * 2,
   spec=('Seitlich zur Wand stehen (Wand links), linke Hand auf Schulterhöhe an der Wand, leicht hineingelehnt.',
         {'A': 'Auf beiden Füßen.', 'M': 'Marschieren: rechtes Knie auf Hüfthöhe gehoben.', 'O': 'Öffnen: Knie gehoben und zur Seite geöffnet.',
          'X': 'Kreuzen: Knie gehoben und quer vor den Körper geführt.'},
         'Oberkörper bleibt aufrecht, das Standbein ruhig; danach Seite wechseln.', 'Linker Fuß am Boden, linke Hand an der Wand.'))

# Hüftkreisen: Becken zieht Kreise, Füße und Oberkörper ruhig
HC = {k: pose2((x, 0.02 + y, 0.86), 2 - y * 60, (0.16, 0.0), None, pole=knees(8), load='hips', head=-2)
      for k, x, y in (('A', 0.0, -0.06), ('B', 0.07, 0.0), ('C', 0.0, 0.06), ('D', -0.07, 0.0))}
mv('m-hip-circles', HC, ROOT0, cam=FRONT, seq=[['A', 'B', 10], ['B', 'C', 10], ['C', 'D', 10], ['D', 'A', 10]] * 2,
   spec=('Etwas weiter als hüftbreit, Hände an den Hüften.', {'A': 'Becken vorn.', 'B': 'Becken links.', 'C': 'Becken hinten.', 'D': 'Becken rechts.'},
         'Große Kreise mit dem Becken, Füße und Schultern bleiben ruhig; danach Richtung wechseln.'))


# Fußgelenkrollen: sitzend, linker Fuß angehoben, Kreise nur aus dem Sprunggelenk
def ankle_roll(fx, fy):
    p, an = body((0.0, 0.0, 0.12), -12, head=0)
    for s, sx in (('L', 1), ('R', -1)):
        p['thigh' + s] = [70 if s == 'L' else 90, 0]
        p['shin' + s] = [100 if s == 'L' else 90, 0]
        p['foot' + s] = [fx, fy] if s == 'L' else 60
    p = hands_w(p, an, [0.24, 0.3, 0.072], (0, 1, 0.2), hand=[0.1, 1, 0])
    return dict(p, **_shift(an))


AR = {'A': ankle_roll(60, 0), 'B': ankle_roll(35, 25), 'C': ankle_roll(10, 0), 'D': ankle_roll(35, -25)}
mv('m-ankle-roll', AR, ROOT0, ground='floor', cam={'cam': [2.4, -2.2, 1.2], 'target': [0, -0.4, 0.25], 'lens': 46},
   seq=[['A', 'B', 10], ['B', 'C', 10], ['C', 'D', 10], ['D', 'A', 10]] * 2,
   spec=('Auf dem Boden sitzen, Hände hinter dem Körper aufgestützt, linkes Bein angehoben.',
         {'A': 'Zehen zum Schienbein gezogen.', 'B': 'Fuß nach außen gekreist.', 'C': 'Zehen gestreckt.', 'D': 'Fuß nach innen gekreist.'},
         'Nur das Sprunggelenk bewegt sich, das Bein bleibt ruhig; danach Richtung und Fuß wechseln.', 'Gesäß und Hände auf dem Boden.'))

# Hüftbeugung mit Band: Band vom Pfosten hinter dem Körper zum Knöchel, Knie auf 90 Grad heben
HB = [box([0, 0.75, 0.6], [0.05, 0.05, 0.6], DARK), {'t': 'line', 'from': [0.1, 0.71, 0.12], 'to': 'shinL', 'band': True, 'r': 0.009}]
ha = pose2((0.0, 0.02, 0.87), 2, (0.11, 0.0), None, load='hips')
hb = dict(ha, thighL=90, shinL=0, footL=10)
mv('m-hip-flexion-band', {'A': ha, 'B': hb}, ROOT0, props=HB, seq=UP,
   spec=('Rücken zum Pfosten, Band vom unteren Pfosten zum linken Knöchel, Kopf und Brust hoch.',
         {'A': 'Aufrecht, beide Füße am Boden.', 'B': 'Linkes Knie auf 90 Grad gehoben (Oberschenkel waagrecht), kurz gehalten.'},
         'Oberkörper bleibt aufrecht.'))

# Trap Bar: Griffe seitlich, Scheiben außen
TRAP = [{'t': 'handle', 'hand': 'L', 'axis': 'y'}, {'t': 'handle', 'hand': 'R', 'axis': 'y'}] + [
    {'t': 'plate', 'side': True, 'at': 'hand' + s, 'off': [sx * 0.2, 0.03, -0.06]} for s, sx in (('L', 1), ('R', -1))] + [
    {'t': 'line', 'from': {'at': 'handL', 'off': [0.04, oy, -0.06]}, 'to': {'at': 'handR', 'off': [-0.04, oy, -0.06]}, 'r': 0.013} for oy in (-0.3, 0.33)] + [
    {'t': 'line', 'from': {'at': 'hand' + s, 'off': [sx * 0.04, -0.3, -0.06]}, 'to': {'at': 'hand' + s, 'off': [sx * 0.04, 0.33, -0.06]}, 'r': 0.013}
    for s, sx in (('L', 1), ('R', -1))]


def trap(k, hip, lean, near=None):
    p, an = body((0.0,) + hip, lean)
    p = feet(p, an, (0.12, -0.02), pole=knees(10))
    sl, _ = shoulders(p, an)
    p = hands_w(p, an, [0.27, 0.02, max(sl[2] - 0.58, 0.24)], (0.4, 0.4, 0.1), hand=[0, -0.15, -1], near=near)
    return dict(p, **_shift(an))


ta = trap('A', (0.02, 0.87), 4)
mv('m-trap-bar-squat', {'A': trap('B', (0.16, 0.5), 22, near=ta), 'B': ta}, ROOT0, hold='both', extra={'equip': {'barbell': TRAP}}, seq=UP,
   spec=('In der Trap Bar stehen, Griffe seitlich gefasst, Hüfte tiefer als beim Kreuzheben, Oberkörper aufrecht.',
         {'A': 'Unten: Hantel am Boden, Oberkörper aufrecht.', 'B': 'Aus den Beinen aufgestanden, Hüfte und Knie gestreckt.'},
         'Arme bleiben gestreckt, Oberkörper aufrecht.'))


# ---------- Hüftbeugen: Kreuzheben, Rumänisches Kreuzheben, Good Morning ----------
def hinge(hip, lean, x=0.12, out=8, bar=None, grip_x=0.24, load=None, near=None, head=None, back=None, foot_z=0.062, hand=None,
          pole=(0.4, 0.5, 0.0)):
    """Hüftbeuge mit Füßen fest; bar = (y, z) Griff der Hände (Stange), sonst Arme hängen senkrecht. load: Last statt
    Griff (z. B. 'back' für Good Mornings)."""
    p, an = body((0.0,) + tuple(hip), lean, head=head, back=back)
    p = feet(p, an, (x, 0.0), pole=knees(out), foot=stance(x, out)[1], z=foot_z)
    if load:
        p = carry(load)(p, an, near=near) if isinstance(load, str) else load(p, an, near)
    elif bar:
        p = hands_w(p, an, [grip_x, bar[0], bar[1]], pole, hand=hand, near=near)
    else:
        sl, _ = shoulders(p, an)
        p = hands_w(p, an, [grip_x, sl[1] - 0.13, sl[2] - 0.65], pole, hand=hand, near=near)
    return dict(p, **_shift(an))


BAR_Y = -0.05      # Stange über dem Mittelfuß
FLOOR_Z = 0.225    # Stange auf dem Boden (Scheibenradius)
DL_LOW = ((0.33, 0.55), 58)
DL_TOP = ((0.02, 0.87), 2)
DL_TXT = {'A': 'Unten: Stange am Boden über dem Mittelfuß, Hüfte höher als die Knie, Rücken gerade, Arme gestreckt.',
          'B': 'Oben: aufrecht, Hüfte und Knie gestreckt, Stange vor den Oberschenkeln.'}
DL_SEQ = [['A', 'A', 6], ['A', 'B', 22], ['B', 'B', 6], ['B', 'A', 22]]
DL_RUHIG = 'Rücken bleibt gerade, Stange läuft nah an den Beinen; Arme bleiben gestreckt.'


def deadlift(mid, start, low=DL_LOW, top=DL_TOP, bar_z=FLOOR_Z, x=0.12, out=8, grip_x=0.24, props=None, seq=None, txt=None, extra=None,
             hold='both', cam=FRONT, ruhig=DL_RUHIG, foot_z=0.062, mixed=False, boden=STEH):
    a = hinge(low[0], low[1], x=x, out=out, bar=(BAR_Y, bar_z), grip_x=grip_x, foot_z=foot_z)
    b = hinge(top[0], top[1], x=x, out=out, grip_x=grip_x, foot_z=foot_z, near=a)
    mv(mid, {'A': a, 'B': b}, ROOT0, hold=hold, props=props, seq=seq or DL_SEQ, extra=extra, cam=cam,
       spec=(start, txt or DL_TXT, ruhig, boden))


deadlift('m-deadlift', 'Füße hüft- bis schulterbreit, Langhantel über dem Mittelfuß an den Schienbeinen, schulterbreiter Griff.')
deadlift('m-deadlift-bands', 'Langhantel über dem Mittelfuß, Bänder von den Hantelenden zum Boden gespannt.', props=bands_floor(y=BAR_Y))
deadlift('m-deadlift-chains', 'Langhantel über dem Mittelfuß, Ketten über den Hantelenden.', props=chains(y=BAR_Y))
deadlift('m-deadlift-revbands', 'Langhantel im Rack über dem Mittelfuß, Bänder von oben am Rack zur Stange.', props=rack() + bands_top(y=BAR_Y))
deadlift('m-deadlift-deficit', 'Auf einer 3 bis 8 cm hohen Erhöhung stehend, Langhantel über dem Mittelfuß.', low=((0.34, 0.58), 62),
         top=((0.02, 0.92), 2), foot_z=0.112, props=[box([0, -0.05, 0.025], [0.3, 0.2, 0.025])],
         txt={'A': 'Unten: Stange am Boden, durch die Erhöhung tiefer als beim normalen Kreuzheben, Rücken gerade.', 'B': DL_TXT['B']},
         boden='Füße stehen flach auf der Erhöhung.')
SUMO_TXT = {'A': 'Unten: sehr breiter Stand, Zehen nach außen, Hände greifen schulterbreit zwischen den Beinen, Brust hoch.',
            'B': 'Oben: aufrecht, Hüfte und Knie gestreckt.'}
for mid, extra_p, st in (('m-sumo-deadlift', [], 'Sehr breiter Stand, Zehen deutlich nach außen, Langhantel über dem Mittelfuß, Griff zwischen den Beinen.'),
                         ('m-sumo-deadlift-bands', bands_floor(y=BAR_Y), 'Sumo-Stand, Bänder von den Hantelenden zum Boden.'),
                         ('m-sumo-deadlift-chains', chains(y=BAR_Y), 'Sumo-Stand, Ketten über den Hantelenden.'),
                         ('m-sumo-deadlift-revbands', rack() + bands_top(y=BAR_Y), 'Sumo-Stand im Rack, Bänder von oben zur Stange.')):
    deadlift(mid, st, low=((0.2, 0.47), 42), x=0.3, out=35, grip_x=0.16, props=extra_p, txt=SUMO_TXT,
             ruhig='Knie zeigen nach außen über die Zehen, Rücken gerade, Arme gestreckt.')
deadlift('m-rack-pull', 'Langhantel liegt im Rack auf den Ablagen knapp unter Kniehöhe, Füße unter der Hüfte, schulterbreiter Griff.',
         low=((0.24, 0.75), 42), bar_z=0.5, props=rack(pins=0.47),
         txt={'A': 'Stange liegt auf den Ablagen knapp unter den Knien, Rücken gerade.', 'B': 'Aufrecht, Stange vor den Oberschenkeln.'},
         seq=[['A', 'A', 6], ['A', 'B', 20], ['B', 'B', 6], ['B', 'A', 26]])
deadlift('m-rack-pull-bands', 'Langhantel auf den Ablagen knapp unter Kniehöhe, Bänder vom Rackboden zur Stange.',
         low=((0.24, 0.75), 42), bar_z=0.5, props=rack(pins=0.47) + bands_floor(y=BAR_Y),
         txt={'A': 'Stange liegt auf den Ablagen, Rücken gerade.', 'B': 'Aufrecht, Stange vor den Oberschenkeln.'})
deadlift('m-deadlift-smith-stiff', 'An der Multipresse, Stange auf Höhe der Oberschenkelmitte, schulterbreiter Obergriff, Knie leicht gebeugt.',
         low=((0.24, 0.82), 82), bar_z=0.42, top=((0.02, 0.88), 2), props=SMITH, extra={'equip': {'machine': smith_bar(), 'barbell': smith_bar()}},
         txt={'A': 'Unten: aus der Hüfte vorgebeugt, Beine fast gestreckt, Stange auf Schienbeinhöhe.', 'B': 'Aufrecht, Stange vor den Oberschenkeln.'},
         seq=[['B', 'A', 24], ['A', 'A', 4], ['A', 'B', 20], ['B', 'B', 6]])
deadlift('m-deadlift-db', 'Hüftbreit, je eine Kurzhantel vor den Oberschenkeln.', low=((0.32, 0.6), 60), bar_z=0.1, grip_x=0.2,
         txt={'A': 'Unten: Hanteln an den Schienbeinen bzw. am Boden, Rücken gerade.', 'B': 'Aufrecht, Hanteln vor den Oberschenkeln.'},
         seq=[['B', 'A', 22], ['A', 'A', 4], ['A', 'B', 24], ['B', 'B', 6]])
deadlift('m-deadlift-kb', 'Hüftbreit, Kettlebell mittig zwischen den Füßen.', low=((0.3, 0.58), 55), bar_z=0.29, grip_x=0.04, x=0.17,
         txt={'A': 'Unten: beide Hände am Griff, Rücken gerade.', 'B': 'Aufrecht, Bauch und Gesäß angespannt.'}, extra={'axis': None})
deadlift('m-sumo-deadlift-kb', 'Weiter als schulterbreit, Zehen nach außen, Kettlebell zwischen den Füßen.', low=((0.18, 0.5), 38), bar_z=0.29,
         grip_x=0.04, x=0.3, out=35, txt={'A': 'Unten: Griff gefasst, Rücken gerade, Brust hoch, Knie über den Zehen.', 'B': 'Aufrecht, Gesäß angespannt.'})
deadlift('m-sumo-deadlift-db', 'Breiter Stand, eine Kurzhantel senkrecht am oberen Ende mit beiden Händen.', low=((0.16, 0.5), 30), bar_z=0.33,
         grip_x=0.04, x=0.3, out=35, extra={'axis': 'z'},
         txt={'A': 'Unten: Hantel zwischen den Beinen kurz über dem Boden, Rücken gerade.', 'B': 'Aufrecht mit hoher Brust.'})

# Rumänisches Kreuzheben, gestrecktes Kreuzheben
RDL_TOP = ((0.02, 0.87), 2)
RDL_LOW = ((0.2, 0.84), 58)
RDL_TXT = {'A': 'Aufrecht, Stange vor den Oberschenkeln, Knie leicht gebeugt.',
           'B': 'Hüfte weit nach hinten geschoben, Stange an den Beinen entlang bis knapp unter die Knie, Rücken gerade.'}
RDL_SEQ = [['A', 'B', 24], ['B', 'B', 6], ['B', 'A', 20], ['A', 'A', 6]]


def rdl(mid, start, low=RDL_LOW, top=RDL_TOP, x=0.11, grip_x=0.24, txt=None, props=None, extra=None, foot_z=0.062, hold='both',
        ruhig='Knie bleiben leicht gebeugt, Rücken gerade, Stange nah an den Beinen.', boden=STEH, cam=FRONT, out=8):
    a = hinge(top[0], top[1], x=x, grip_x=grip_x, foot_z=foot_z, out=out)
    b = hinge(low[0], low[1], x=x, grip_x=grip_x, foot_z=foot_z, near=a, out=out)
    mv(mid, {'A': a, 'B': b}, ROOT0, hold=hold, props=props, seq=RDL_SEQ, extra=extra, cam=cam, spec=(start, txt or RDL_TXT, ruhig, boden))


rdl('m-rdl', 'Aufrecht, Langhantel mit schulterbreitem Griff vor den Oberschenkeln, Knie leicht gebeugt.')
rdl('m-rdl-db', 'Aufrecht, je eine Kurzhantel vor den Oberschenkeln, Knie leicht gebeugt.', grip_x=0.2,
    txt={'A': 'Aufrecht, Hanteln vor den Oberschenkeln.', 'B': 'Hüfte nach hinten, Hanteln nah an den Beinen bis knapp unter die Knie, Rücken gerade.'})
rdl('m-rdl-deficit', 'Auf einer Erhöhung stehend, Langhantel vor den Oberschenkeln.', low=((0.24, 0.88), 74), top=((0.02, 0.92), 2), foot_z=0.112,
    props=[box([0, -0.05, 0.025], [0.3, 0.2, 0.025])],
    txt={'A': RDL_TXT['A'], 'B': 'Hüfte so weit wie möglich nach hinten, Stange bis zur Mitte der Schienbeine, Rücken gerade.'},
    boden='Füße stehen flach auf der Erhöhung.')
rdl('m-stiff-leg-deadlift', 'Aufrecht, Langhantel im Obergriff vor den Oberschenkeln, Füße schulterbreit oder enger, Knie leicht gebeugt.',
    low=((0.24, 0.86), 80), top=((0.02, 0.88), 2),
    txt={'A': 'Aufrecht, Stange vor den Oberschenkeln.', 'B': 'Aus der Hüfte vorgebeugt, Beine fast gestreckt, Stange auf Schienbeinhöhe.'},
    ruhig='Beine bleiben fast gestreckt, Rücken gerade.')
rdl('m-stiff-leg-deadlift-db', 'Aufrecht, je eine Kurzhantel seitlich in den Händen, Füße schulterbreit oder enger.', grip_x=0.2,
    low=((0.24, 0.86), 92), top=((0.02, 0.88), 2),
    txt={'A': 'Aufrecht, Hanteln seitlich.', 'B': 'Aus der Hüfte vorgebeugt, Beine fast gestreckt, Hanteln vor den Schienbeinen.'},
    ruhig='Beine bleiben fast gestreckt, Rücken gerade.')
rdl('m-stiff-leg-deadlift-wide', 'Sehr breiter Stand, Langhantel liegt am Boden.', x=0.3, out=20, grip_x=0.2,
    low=((0.22, 0.8), 80), top=((0.02, 0.85), 2),
    txt={'A': 'Aufrecht im breiten Stand, Stange vor den Oberschenkeln.', 'B': 'Hüfte weit nach hinten, Beine fast gestreckt, Stange nahe am Boden.'},
    ruhig='Beine fast gestreckt, Rücken gerade, Kopf hoch.')
rdl('m-hip-hinge', 'Hüftbreit, Knie leicht gebeugt, Langhantel vor den Oberschenkeln.', low=((0.2, 0.84), 70),
    txt={'A': 'Aufrecht, Stange vor den Oberschenkeln.', 'B': 'Hüfte nach hinten, Oberkörper Richtung Waagrechte, Rücken gerade, Brust hoch.'})


# Einbeiniges Kreuzheben: Standbein links, rechtes Bein gestreckt nach hinten
def sl_rdl(k, hold='R', kick=False, near=None, arms='hang'):
    lean = 2 if k == 'A' else 80
    hip = (0.0, 0.02, 0.87) if k == 'A' else (0.03, 0.12, 0.84)
    p, an = body(hip, lean)
    p.update(stand_on(p, an, 'L', [0.1, 0.0, 0.062], knees(5), foot=[0.1, -1, -0.09]))
    if kick:
        p.update(stand_on(p, an, 'R', [-0.12, 0.28, 0.13], (0, -1, 0), foot=TOE_DOWN))
    elif k == 'A':
        p.update(stand_on(p, an, 'R', [-0.12, 0.0, 0.062], knees(5), foot=[-0.1, -1, -0.09]))
    else:
        a = math.radians(lean)
        d = [0, math.sin(a), -math.cos(a)]
        p['thighR'] = point('thighR', d)
        p['shinR'] = point('shinR', d)
        p['footR'] = point('footR', [0, 0.2, -1])
    if arms == 'hang':
        sl, sr = shoulders(p, an)
        p = hands_w(p, an, [0.2, sl[1] - 0.06, sl[2] - 0.65], (0.4, 0.5, 0), tr=[-0.12, sr[1] - 0.06, sr[2] - 0.65], near=near)
    elif arms == 'bar':
        sl, sr = shoulders(p, an)
        p = hands_w(p, an, [0.24, sl[1] - 0.13, sl[2] - 0.65], (0.4, 0.5, 0), near=near)
    else:   # Arabesque: Arme seitlich zum Gleichgewicht
        p = arms_c(p, an, (0.1, -0.05, 0.6), (-0.3, 0, 1), near=near)
    return dict(p, **_shift(an))


SL_TXT = {'A': 'Aufrecht auf dem linken Bein, Knie leicht gebeugt.', 'B': 'Aus der Hüfte vorgebeugt bis fast waagrecht, rechtes Bein gestreckt nach hinten in Linie mit dem Rücken.'}
for mid, hold, st in (('m-sl-rdl', 'R', 'Auf dem linken Bein, Knie leicht gebeugt, Kurzhantel in der rechten Hand.'),
                      ('m-sl-rdl-kb', 'L', 'Auf dem linken Bein, Kettlebell in der linken Hand, Knie leicht gebeugt.')):
    a = sl_rdl('A')
    mv(mid, {'A': a, 'B': sl_rdl('B', near=a)}, ROOT0, hold=hold, seq=RDL_SEQ, cam={'cam': [3.2, -1.8, 1.2], 'target': [0, 0.1, 0.75], 'lens': 44},
       spec=(st, SL_TXT, 'Becken bleibt waagrecht, Rücken gerade; Last läuft am Standbein entlang.', 'Standfuß flach am Boden.'))
a = sl_rdl('A', arms='side')
mv('m-arabesque', {'A': a, 'B': sl_rdl('B', near=a, arms='side')}, ROOT0, seq=RDL_SEQ, cam={'cam': [3.2, -1.8, 1.2], 'target': [0, 0.1, 0.75], 'lens': 44},
   spec=('Auf dem linken Bein, das ganze Gewicht darauf, Rücken neutral, Arme seitlich.',
         {'A': 'Aufrecht auf einem Bein.', 'B': 'Oberkörper nach vorn gekippt, freies Bein gestreckt nach hinten oben, Becken waagrecht.'},
         'Becken bleibt waagrecht; mit dem Gesäß zurück in den Stand.', 'Standfuß flach am Boden.'))
a = sl_rdl('A', kick=True, arms='bar')
mv('m-kickstand-rdl', {'A': a, 'B': sl_rdl('B', kick=True, arms='bar', near=a)}, ROOT0, hold='both', seq=RDL_SEQ,
   cam={'cam': [3.2, -1.8, 1.2], 'target': [0, 0.1, 0.75], 'lens': 44},
   spec=('Gewicht auf dem linken Bein, der rechte Fuß steht etwas dahinter nur auf den Zehen, Langhantel vor den Oberschenkeln.',
         {'A': 'Aufrecht, Stange vor den Oberschenkeln.', 'B': 'Hüfte nach hinten, Stange am Standbein entlang bis unter das Knie, Rücken gerade.'},
         'Das hintere Bein hilft nur beim Gleichgewicht.', 'Linker Fuß flach, rechter Fußballen am Boden.'))

# Good Mornings
GM_TXT = {'A': 'Aufrecht, Stange auf dem oberen Rücken.', 'B': 'Aus der Hüfte vorgebeugt, Oberkörper fast waagrecht, Knie leicht gebeugt, Rücken gerade.'}


def gm(mid, start, low=((0.2, 0.84), 80), top=((0.02, 0.87), 2), x=0.13, out=8, load='back', txt=None, props=None, seq=None, extra=None,
       hold='both', ruhig='Rücken bleibt durchgehend gerade, Knie leicht gebeugt.', boden=STEH, cam=FRONT):
    a = hinge(top[0], top[1], x=x, out=out, load=load)
    b = hinge(low[0], low[1], x=x, out=out, load=load, near=a)
    mv(mid, {'A': a, 'B': b}, ROOT0, hold=hold, props=props, seq=seq or RDL_SEQ, extra=extra, cam=cam, spec=(start, txt or GM_TXT, ruhig, boden))


gm('m-good-morning', 'Langhantel auf dem oberen Rücken, Füße schulterbreit.')
gm('m-good-morning-stiff', 'Langhantel auf dem oberen Rücken, Füße schulterbreit, Beine gestreckt.', low=((0.22, 0.87), 82), top=((0.02, 0.88), 0),
   txt={'A': GM_TXT['A'], 'B': 'Aus der Hüfte vorgebeugt bis fast waagrecht, Beine gestreckt, Rücken gerade.'}, ruhig='Beine bleiben gestreckt, Rücken gerade.')
gm('m-good-morning-pins', 'Im Rack, Stange auf Bauchhöhe auf den Ablagen; vorgebeugt unter die Stange, Stange hinten auf den Schultern.',
   seq=[['B', 'B', 8], ['B', 'A', 22], ['A', 'A', 6], ['A', 'B', 22]],
   txt={'A': 'Aufgerichtet, Stange auf dem Rücken.', 'B': 'Vorgebeugt fast waagrecht, Stange liegt auf den Ablagen (Start und Ende jeder Wiederholung).'})
M['m-good-morning-pins']['props'] = rack(pins=bar_z('m-good-morning-pins') - 0.03)
gm('m-good-morning-hanging', 'Stange auf Bauchhöhe an Ketten bzw. Gurten im Rack aufgehängt; vorgebeugt darunter, Stange hinten auf den Schultern.',
   seq=[['B', 'B', 8], ['B', 'A', 22], ['A', 'A', 6], ['A', 'B', 22]],
   props=rack() + [{'t': 'line', 'from': {'at': 'hands', 'off': [sx * 0.5, 0, 0]}, 'to': [sx * 0.5, 0.2, 2.15], 'r': 0.01} for sx in (-1, 1)],
   txt={'A': 'Aufgerichtet, Stange auf dem Rücken.', 'B': 'Vorgebeugt fast waagrecht, Stange hängt in den Ketten (Start und Ende jeder Wiederholung).'})


def seated_gm(k, near=None):
    lean = 0 if k == 'A' else 62
    p, an = body((0.0, 0.08, 0.52), lean)
    p = feet(p, an, (0.24, -0.32), pole=knees(20), foot=stance(0.24, 20)[1], z=0.05)
    p = carry('back')(p, an, near=near)
    return dict(p, **_shift(an))


a = seated_gm('A')
mv('m-good-morning-seated', {'A': a, 'B': seated_gm('B', near=a)}, ROOT0, hold='both', props=[low_box(y=0.12, top=0.42)] + rack(), seq=RDL_SEQ,
   spec=('Auf einer Box im Rack sitzend, Langhantel auf dem oberen Rücken, Füße breit vor dem Körper.',
         {'A': 'Aufrecht sitzend.', 'B': 'Aus der Hüfte vorgebeugt, Rücken gerade.'}, 'Gesäß bleibt auf der Box, Rücken gerade.',
         'Gesäß auf der Box, Füße flach am Boden.'))
BAND_NECK = [{'t': 'line', 'from': [sx * 0.1, -0.04, 0.03], 'to': {'at': 'neck', 'off': [sx * 0.08, 0.03, 0]}, 'band': True, 'r': 0.009} for sx in (-1, 1)]
gm('m-good-morning-band', 'Auf dem Band stehen, Füße leicht auseinander, das andere Ende hinter dem Nacken, Hände halten es an den Schultern.',
   extra={'equip': {'band': BAND_NECK}}, load='back', hold='none', low=((0.2, 0.86), 82), top=((0.02, 0.88), 2), x=0.1,
   txt={'A': 'Aufgerichtet, Band gespannt.', 'B': 'Vorgebeugt, Beine gestreckt, Band locker.'}, ruhig='Beine bleiben gestreckt, Rücken gerade.')
gm('m-pancake-gm-stand', 'Weiter als schulterbreit, Zehen leicht nach außen, Hände am Hinterkopf.', x=0.3, out=18, load='head', hold='none',
   low=((0.18, 0.8), 86), top=((0.02, 0.84), 2), txt={'A': 'Aufrecht im breiten Stand.', 'B': 'Aus der Hüfte vorgebeugt Richtung Boden, Brust offen, Rücken gerade.'})
gm('m-standing-pancake', 'Aufrecht, Beine so weit wie möglich gegrätscht.', x=0.42, out=15,
   load=lambda p, an, near: arms_c(p, an, (0.2, -0.56, 0.12), (-0.2, 0.3, 1), near=near), hold='none',
   low=((0.12, 0.72), 112), top=((0.02, 0.78), 2), seq=[['A', 'B', 30], ['B', 'B', 60], ['B', 'A', 30]],
   txt={'A': 'Aufrecht in weiter Grätsche.', 'B': 'Hüfte nach hinten, Rücken gerade, Hände Richtung Boden, gehalten.'},
   ruhig='Rücken bleibt gerade, Dehnung halten.')


def seated_straddle(lean, load='head', near=None, reach=None):
    p, an = body((0.0, 0.08, 0.1), lean, head=lean - 15 if lean > 10 else None)
    for s, sx in (('L', 1), ('R', -1)):
        p['thigh' + s] = [90, sx * 32]
        p['shin' + s] = [90, sx * 32]
        p['foot' + s] = [30, sx * 32]
    p = carry(load)(p, an, near=near) if isinstance(load, str) else load(p, an, near)
    return dict(p, **_shift(an))


a = seated_straddle(-4)
mv('m-pancake-gm-seated', {'A': a, 'B': seated_straddle(55, near=a)}, ROOT0, ground='floor', seq=RDL_SEQ, cam=HIGH,
   spec=('Sitzend mit gestreckten, weit gegrätschten Beinen, Hände hinter dem Nacken.',
         {'A': 'Aufrecht sitzend.', 'B': 'Aus der Hüfte nach vorn gebeugt, Oberkörper und Kopf Richtung Boden.'}, 'Knie bleiben gestreckt.',
         'Gesäß und Beine auf dem Boden.'))

# Pull-Through: Seil bzw. Band von hinten zwischen den Beinen
def pull_through(k, near=None):
    if k == 'A':
        p, an = body((0.0, 0.24, 0.8), 70)
        p = feet(p, an, (0.2, 0.0), pole=knees(20), foot=stance(0.2, 20)[1], z=0.05)
        p = hands_w(p, an, [0.03, 0.18, 0.42], (0.3, -0.2, 0.5), near=near)
    else:
        p, an = body((0.0, -0.02, 0.87), 0)
        p = feet(p, an, (0.2, 0.0), pole=knees(20), foot=stance(0.2, 20)[1], z=0.05)
        p = hands_w(p, an, [0.03, -0.2, 0.75], (0.4, 0.2, -0.3), near=near)
    return dict(p, **_shift(an))


a = pull_through('A')
mv('m-pull-through', {'A': a, 'B': pull_through('B', near=a)}, ROOT0, hold='both', seq=UP,
   extra={'pull': [0, 1.05, 0.2], 'equip': {'cable': [], 'band': []}},
   spec=('Rücken zum unteren Kabelzug bzw. Band, Seil zwischen den Beinen mit beiden Händen, Füße etwas breiter als hüftbreit.',
         {'A': 'Hüfte weit nach hinten, Hände zwischen den Beinen hinten, Rücken gerade.', 'B': 'Hüfte kraftvoll nach vorn gestreckt, aufrecht, Arme gestreckt vor dem Becken.'},
         'Die Arme ziehen nicht, die Bewegung kommt aus der Hüfte.'))

# Kettlebell Swing
def swing(k, one=False, near=None):
    if k == 'A':   # Kettlebell zwischen den Beinen hinten
        p, an = body((0.0, 0.26, 0.78), 68)
        p = feet(p, an, (0.2, 0.0), pole=knees(15), foot=stance(0.2, 15)[1], z=0.05)
        p = hands_w(p, an, [0.03, 0.2, 0.5], (0.3, -0.3, 0.4), sides='L' if one else 'LR', near=near)
    else:          # Hüfte gestreckt, Arme waagrecht vorn
        p, an = body((0.0, 0.0, 0.88), -2)
        p = feet(p, an, (0.2, 0.0), pole=knees(15), foot=stance(0.2, 15)[1], z=0.05)
        sl, _ = shoulders(p, an)
        p = hands_w(p, an, [0.04, sl[1] - 0.57, sl[2] - 0.02], (0.3, 0.2, -0.3), sides='L' if one else 'LR', near=near)
    if one:
        p = arms_c(p, an, (0.05, -0.5, 0.3) if k == 'A' else (0.25, -0.45, 0.25), (-0.3, 0.2, 1), sides='R')
    return dict(p, **_shift(an))


SW_SEQ = [['A', 'B', 16], ['B', 'B', 3], ['B', 'A', 16], ['A', 'A', 2]] * 2
a = swing('A')
mv('m-kb-swing', {'A': a, 'B': swing('B', near=a)}, ROOT0, hold='both', seq=SW_SEQ, extra={'axis': None},
   spec=('Füße etwas mehr als schulterbreit, Kettlebell mit beiden Händen am Griff.',
         {'A': 'Kettlebell zwischen den Beinen nach hinten geschwungen, Hüfte gebeugt, Rücken gerade.',
          'B': 'Hüfte kräftig gestreckt, Kettlebell schwingt mit gestreckten Armen auf Schulterhöhe.'},
         'Die Kraft kommt aus der Hüfte, die Arme führen nur; Rücken gerade.'))
a = swing('A', one=True)
mv('m-kb-swing-one', {'A': a, 'B': swing('B', one=True, near=a)}, ROOT0, hold='L', seq=SW_SEQ,
   spec=('Wie beim beidhändigen Swing, nur die linke Hand am Griff, der andere Arm frei.',
         {'A': 'Kettlebell zwischen den Beinen hinten, Hüfte gebeugt.', 'B': 'Hüfte gestreckt, Kettlebell auf Brusthöhe.'},
         'Kraft aus der Hüfte; Schultern bleiben gerade.'))

# Trap Bar Kreuzheben, Kabel, Hebelmaschine, Gestelle (Auto, Rikscha)
a = trap('A', (0.2, 0.5), 44)
mv('m-trap-bar-deadlift', {'A': a, 'B': trap('B', (0.02, 0.87), 2, near=a)}, ROOT0, hold='both', extra={'equip': {'barbell': TRAP}}, seq=DL_SEQ,
   spec=('In der Mitte der Trap Bar stehen, beide Griffe gefasst, Hüfte abgesenkt, Brust hoch, Blick nach vorn.',
         {'A': 'Unten: Hantel am Boden, Arme gestreckt seitlich.', 'B': 'Aufrecht, Hüfte und Knie gestreckt.'},
         'Rücken gerade, Arme gestreckt; über die Fersen hochdrücken.'))
TOWERS = [box([sx * 0.7, 0.0, 1.05], [0.1, 0.1, 1.05], DARK) for sx in (-1, 1)]
CABLE_DL = [{'t': 'line', 'from': [sx * 0.62, 0.0, 0.12], 'to': 'hand' + s} for s, sx in (('L', 1), ('R', -1))]
a = trap('A', (0.2, 0.5), 44)
mv('m-cable-deadlift', {'A': a, 'B': trap('B', (0.02, 0.87), 2, near=a)}, ROOT0, hold='none', seq=DL_SEQ,
   props=TOWERS + CABLE_DL + [{'t': 'handle', 'hand': 'L', 'axis': 'y'}, {'t': 'handle', 'hand': 'R', 'axis': 'y'}],
   spec=('Zwischen zwei Kabeltürmen, Rollen unten, je ein Griff in jeder Hand.',
         {'A': 'Unten: in Hüfte und Knien gebeugt, Griffe gefasst.', 'B': 'Über die Fersen aufgerichtet, Hüfte gestreckt.'},
         'Rücken gerade, Arme gestreckt.'))
LEVER = [{'t': 'line', 'from': {'at': 'hand' + s, 'off': [0, 0, 0]}, 'to': [sx * 0.33, 0.9, 0.15], 'r': 0.025} for s, sx in (('L', 1), ('R', -1))] + [
    box([0, 0.95, 0.12], [0.45, 0.1, 0.12], DARK), {'t': 'handle', 'hand': 'L', 'axis': 'y'}, {'t': 'handle', 'hand': 'R', 'axis': 'y'}]
a = trap('A', (0.2, 0.5), 44)
mv('m-lever-deadlift', {'A': a, 'B': trap('B', (0.02, 0.87), 2, near=a)}, ROOT0, hold='none', seq=DL_SEQ, props=LEVER,
   spec=('Zwischen den Griffen der Hebelmaschine, untere Griffe gefasst, Hüfte abgesenkt, Brust hoch.',
         {'A': 'Unten: Griffe gefasst.', 'B': 'Aufrecht, Hüfte und Knie gestreckt, die Hebel sind angehoben.'}, 'Rücken gerade, Arme gestreckt.'))
FRAME = [{'t': 'line', 'from': {'at': 'hand' + s, 'off': [sx * 0.02, -0.25, 0]}, 'to': {'at': 'hand' + s, 'off': [sx * 0.02, 0.9, -0.05]}, 'r': 0.022}
         for s, sx in (('L', 1), ('R', -1))] + [{'t': 'line', 'from': {'at': 'handL', 'off': [0.02, 0.9, -0.05]}, 'to': {'at': 'handR', 'off': [-0.02, 0.9, -0.05]}, 'r': 0.022}]
a = trap('A', (0.2, 0.5), 44)
mv('m-frame-deadlift', {'A': a, 'B': trap('B', (0.02, 0.87), 2, near=a)}, ROOT0, hold='none', seq=DL_SEQ,
   props=FRAME + [{'t': 'handle', 'hand': 'L', 'axis': 'y'}, {'t': 'handle', 'hand': 'R', 'axis': 'y'}],
   spec=('Mittig zwischen den Griffen des Gestells (Rikscha bzw. Auto-Kreuzheben), Füße hüftbreit, Griffe neutral gefasst.',
         {'A': 'Unten: Hüfte gebeugt, Griffe gefasst, Brust hoch.', 'B': 'Aufrecht, das Gestell ist angehoben.'}, 'Rücken gerade, Arme gestreckt.'))

# Koffer-Kreuzheben: eine Hantel neben dem Fuß
def suitcase(k, near=None, side_bar=False):
    hip = (0.0, 0.16, 0.4) if k == 'A' else (0.0, 0.02, 0.87)
    lean = 34 if k == 'A' else 2
    p, an = body(hip, lean)
    p = feet(p, an, (0.12, 0.0), pole=knees(10))
    sl, sr = shoulders(p, an)
    z = 0.16 if not side_bar else 0.23
    p = hands_w(p, an, [-0.32, 0.0, z] if k == 'A' else [-0.3, sr[1], sr[2] - 0.65], (-0.4, 0.4, 0.2), sides='R', near=near,
                tr=[-0.32, 0.0, z] if k == 'A' else [-0.3, sr[1], sr[2] - 0.65], poler=(-0.4, 0.4, 0.2))
    p = arms_c(p, an, (0.1, -0.2, 0.55) if k == 'B' else (0.05, -0.1, 0.5), (-0.2, -0.2, 1), sides='L')
    return dict(p, **_shift(an))


a = suitcase('A')
mv('m-suitcase-deadlift', {'A': a, 'B': suitcase('B', near=a)}, ROOT0, hold='R', seq=DL_SEQ, cam={'cam': [0.6, -3.6, 1.3], 'target': [0, 0, 0.7], 'lens': 44},
   spec=('Eine Kurzhantel steht neben dem rechten Fuß.',
         {'A': 'In die Knie gegangen und aus der Hüfte gebeugt, rechte Hand greift die Hantel, Rücken gerade.', 'B': 'Aufrecht, Hantel neben dem Bein.'},
         'Oberkörper kippt nicht zur Seite.'))
SIDE_BAR = [{'t': 'line', 'from': {'at': 'handR', 'off': [0, -0.95, 0]}, 'to': {'at': 'handR', 'off': [0, 0.85, 0]}, 'r': 0.014}] + [
    {'t': 'line', 'from': {'at': 'handR', 'off': [0, sy * 0.62, 0]}, 'to': {'at': 'handR', 'off': [0, sy * 0.68, 0]}, 'r': 0.2} for sy in (-1, 1)]
a = suitcase('A', side_bar=True)
mv('m-one-arm-side-deadlift', {'A': a, 'B': suitcase('B', near=a, side_bar=True)}, ROOT0, hold='none', seq=DL_SEQ, props=SIDE_BAR,
   cam={'cam': [0.6, -3.6, 1.3], 'target': [0, 0, 0.7], 'lens': 44},
   spec=('Seitlich neben der Mitte einer Langhantel stehen; die Stange liegt längs neben dem rechten Fuß.',
         {'A': 'In die Knie gegangen, rechte Hand greift die Stange in der Mitte wie einen Koffer.', 'B': 'Aufrecht, Stange längs neben dem Bein.'},
         'Oberkörper bleibt aufrecht und kippt nicht zur Seite.'))


# ---------- Hip Thrust und Brücken ----------
def bridge_pose(sh, hip_z, ankle_y, ank_z=0.062, one=False, load=None, near=None, xs=0.14, frog=False, free_leg='up'):
    """Rückenlage bzw. Schultern auf der Bank: Schultergelenke bei sh=(y, z), Hüfte bei Höhe hip_z; Füße flach bei ankle_y."""
    L = 0.5
    dz = sh[1] - hip_z
    dy = math.sqrt(max(L * L - dz * dz, 0.0))
    hip = (sh[0] - dy, hip_z)
    lean = -math.degrees(math.atan2(dy, dz))  # Rumpf zeigt vom Becken zu den Schultern
    p, an = body((0.0,) + hip, lean, head=lean + 20 if lean > -95 else -86)
    if frog:
        for s, sx in (('L', 1), ('R', -1)):
            p.update(stand_on(p, an, s, [sx * 0.04, ankle_y, 0.14], (sx * 1, -0.3, 0.2), foot=[-sx * 0.5, -0.5, -0.7]))
    else:
        p.update(stand_on(p, an, 'L', [xs, ankle_y, ank_z], (0.1, -1, 0.4), foot=[0.1, -1, -0.09]))
        if one:
            if free_leg == 'up':
                fd = [0, -0.55, 0.85]
            else:   # gestreckt in Verlängerung des Oberschenkels
                H = fk(p, an); k = H['shinL'][0]; h = H['thighL'][0]
                fd = [0, k[1] - h[1], k[2] - h[2]]
            p['thighR'] = point('thighR', fd)
            p['shinR'] = point('shinR', fd)
            p['footR'] = point('footR', [0, -0.3, 1] if free_leg == 'up' else [0, -1, 0.4])
        else:
            p.update(stand_on(p, an, 'R', [-xs, ankle_y, ank_z], (-0.1, -1, 0.4), foot=[-0.1, -1, -0.09]))
    if load:
        p = load(p, an, near)
    return dict(p, **_shift(an))


def on_hips(x=0.32, up=0.17, fwd=-0.04):
    """Hände halten eine Last auf der Hüfte (Langhantel bzw. Kurzhantel)."""
    def f(p, an, near):
        h = fk(p, an)['root'][0]
        return hands_w(p, an, [x, h[1] + fwd, h[2] + up], (0.3, 0.2, 1), near=near)
    return f


def floor_arms(p, an, near):
    """Arme neben dem Körper am Boden."""
    sl, sr = shoulders(p, an)
    return hands_w(p, an, [0.26, sl[1] - 0.5, 0.05], (0.3, 0.3, 0.6), hand=[0, -1, -0.05], near=near)


BENCH_SIDE = [{'t': 'box', 'loc': [0, 0.52, 0.21], 'scale': [0.6, 0.15, 0.21], 'color': '#2A3142'}]
HT_SH = (0.36, 0.5)   # Schultergelenke an der Bankkante
HT_TXT = {'A': 'Unten: Gesäß knapp über dem Boden, Schulterblätter an der Bankkante.', 'B': 'Oben: Knie, Hüfte und Schultern bilden eine Linie, Gesäß angespannt.'}
HT_SEQ = [['A', 'B', 18], ['B', 'B', 10], ['B', 'A', 24], ['A', 'A', 6]]
HT_CAM = {'cam': [-2.5, -2.3, 1.7], 'target': [0, -0.05, 0.35], 'lens': 42}


def thrust(mid, start, load, hold='both', props=None, extra=None, one=False, sh=HT_SH, low=0.17, top=None, ankle_y=-0.48, cam=HT_CAM, txt=None,
           ground='clamp', boden='Schultern auf der Bank, Füße flach am Boden; das Gesäß sinkt nicht in den Boden.', ruhig=None, seq=None, frog=False,
           free_leg='up'):
    top = sh[1] if top is None else top
    a = bridge_pose(sh, low, ankle_y, one=one, load=load, frog=frog, free_leg=free_leg)
    b = bridge_pose(sh, top, ankle_y, one=one, load=load, near=a, frog=frog, free_leg=free_leg)
    mv(mid, {'A': a, 'B': b}, ROOT0, hold=hold, props=(props if props is not None else BENCH_SIDE), seq=seq or HT_SEQ, extra=extra, cam=cam,
       ground=ground, spec=(start, txt or HT_TXT, ruhig or 'Füße bleiben flach, Kinn leicht zur Brust; langsam absenken.', boden))


thrust('m-hip-thrust', 'Oberer Rücken an einer Bank, Langhantel mit Polster in der Hüftbeuge, Füße unter den Knien.', on_hips())
thrust('m-hip-thrust-db', 'Oberer Rücken an einer Bank, eine Kurzhantel quer auf der Hüfte, Füße flach am Boden.', on_hips(x=0.12, up=0.15),
       extra={'equip': {'dumbbell': [{'t': 'dumbbells', 'hand': 'M'}]}})
thrust('m-hip-thrust-db-one', 'Oberer Rücken an einer Bank, Kurzhantel auf der Hüfte, linker Fuß am Boden, rechtes Bein angehoben.',
       on_hips(x=0.12, up=0.15), one=True, extra={'equip': {'dumbbell': [{'t': 'dumbbells', 'hand': 'M'}]}}, ankle_y=-0.42,
       txt={'A': 'Unten: Gesäß knapp über dem Boden, rechtes Bein angehoben.', 'B': 'Oben: Knie, Hüfte und Schultern in einer Linie über das Standbein gestreckt.'})
HT_MACHINE = BENCH_SIDE + [box([0, -0.18, 0.04], [0.4, 0.4, 0.04], DARK)] + [
    {'t': 'line', 'from': {'at': 'root', 'off': [sx * 0.25, -0.02, -0.06]}, 'to': [sx * 0.45, 0.2, 0.15], 'r': 0.03} for sx in (-1, 1)] + [
    {'t': 'line', 'from': {'at': 'root', 'off': [0.25, -0.02, -0.06]}, 'to': {'at': 'root', 'off': [-0.25, -0.02, -0.06]}, 'r': 0.04}]
thrust('m-hip-thrust-machine', 'In der Hip-Thrust-Maschine, oberer Rücken am Polster, Gurt bzw. Polster über der Hüfte, Füße schulterbreit auf der Plattform.',
       lambda p, an, n: arms_c(p, an, (0.3, -0.45, 0.32), (0.2, -0.3, 1), near=n), hold='none', props=HT_MACHINE)
thrust('m-glute-bridge', 'Rückenlage, Knie gebeugt, Füße flach und etwa schulterbreit, Arme neben dem Körper.', floor_arms, hold='none',
       sh=(0.42, 0.1), low=0.15, top=0.42, ankle_y=-0.4, props=[], ground='floor',
       txt={'A': 'Rücken liegt auf dem Boden.', 'B': 'Hüfte gehoben, Schultern, Hüfte und Knie bilden eine Linie, Gesäß angespannt.'},
       boden='Schultern, Arme und Füße auf dem Boden.')
thrust('m-glute-bridge-bar', 'Rückenlage, Langhantel mit Polster über der Hüfte, Füße flach am Boden.', on_hips(up=0.15), sh=(0.42, 0.1), low=0.15,
       top=0.42, ankle_y=-0.4, props=[], ground='floor',
       txt={'A': 'Rücken liegt auf dem Boden, Stange auf der Hüfte.', 'B': 'Hüfte gehoben, Stange bleibt auf der Hüfte.'}, boden='Schultern und Füße auf dem Boden.')
thrust('m-glute-bridge-band', 'Rückenlage im Rack, ein Band über der Hüfte an beiden Seiten verankert, Füße flach am Boden.', floor_arms, hold='none',
       sh=(0.42, 0.1), low=0.15, top=0.42, ankle_y=-0.4, ground='floor',
       props=[{'t': 'line', 'from': [sx * 0.45, -0.0, 0.03], 'to': {'at': 'root', 'off': [sx * 0.2, 0, -0.05]}, 'band': True, 'r': 0.012} for sx in (-1, 1)] + [
           {'t': 'line', 'from': {'at': 'root', 'off': [0.2, 0, -0.05]}, 'to': {'at': 'root', 'off': [-0.2, 0, -0.05]}, 'band': True, 'r': 0.012}],
       txt={'A': 'Rücken am Boden, Band über der Hüfte.', 'B': 'Hüfte gegen das Band gehoben.'}, boden='Schultern und Füße auf dem Boden.')
thrust('m-glute-bridge-one', 'Rückenlage, linker Fuß aufgestellt, rechtes Bein gestreckt in der Luft.', floor_arms, hold='none', sh=(0.42, 0.06),
       low=0.12, top=0.42, ankle_y=-0.36, props=[], ground='floor', one=True,
       txt={'A': 'Rücken am Boden, rechtes Bein gestreckt nach oben.', 'B': 'Hüfte über die linke Ferse gehoben, Becken waagrecht.'},
       boden='Schultern und linker Fuß auf dem Boden.')
thrust('m-hip-thrust-one-floor', 'Rückenlage, linkes Knie gebeugt, rechtes Bein gestreckt in Verlängerung des Oberschenkels.', floor_arms, hold='none',
       sh=(0.42, 0.1), low=0.15, top=0.42, ankle_y=-0.36, props=[], ground='floor', one=True, free_leg='line',
       txt={'A': 'Rücken am Boden, rechtes Bein gestreckt.', 'B': 'Hüfte über die linke Ferse gehoben, rechtes Bein bleibt in Verlängerung.'},
       boden='Schultern und linker Fuß auf dem Boden.')
thrust('m-frog-press', 'Rückenlage, Fußsohlen aneinander, Knie nach außen fallen gelassen, Kurzhantel auf der Hüfte.', on_hips(x=0.12, up=0.15),
       sh=(0.42, 0.1), low=0.15, top=0.34, ankle_y=-0.3, props=[], ground='floor', frog=True,
       extra={'equip': {'dumbbell': [{'t': 'dumbbells', 'hand': 'M'}]}},
       txt={'A': 'Rücken am Boden, Froschhaltung der Beine.', 'B': 'Hüfte nach oben gedrückt, Gesäß angespannt.'}, boden='Schultern und Füße auf dem Boden.')

# Hüftbrücke auf dem Gymnastikball, einarmiges Drücken in der Brücke, Rückenbrücke
BALL = {'t': 'ball', 'r': 0.32, 'loc': [0, 0.5, 0.32]}
thrust('m-hip-bridge-ball', 'Oberer Rücken auf einem Gymnastikball, Hüfte frei, Füße flach und mindestens hüftbreit am Boden.', floor_arms, hold='none',
       sh=(0.38, 0.66), low=0.3, top=0.6, ankle_y=-0.46, props=[BALL], ground='clamp',
       txt={'A': 'Hüfte hängt tief, oberer Rücken auf dem Ball.', 'B': 'Hüfte gestreckt, Knie, Hüfte und Schultern in einer Linie.'},
       boden='Füße flach am Boden, Rücken auf dem Ball.')


def bridge_press(k, near=None):
    p = bridge_pose((0.42, 0.1), 0.44, -0.4, load=lambda q, an, n: q)
    an = ROOT0
    sl, sr = shoulders(p, an)
    p = hands_w(p, an, [0.4, sl[1] - 0.3, 0.06], (0.3, 0.3, 0.6), hand=[0, -1, -0.05], sides='L')
    if k == 'A':
        p = hands_w(p, an, [-0.2, sr[1] - 0.02, sr[2] + 0.62], (-1, 0.3, 0), sides='R', near=near)
    else:
        p['upperarmR'] = point('upperarmR', [-1, 0.15, -0.12])
        p['forearmR'] = point('forearmR', [0, 0, 1])
        p['handR'] = point('handR', [0, 0, 1])
    return p


a = bridge_press('A')
mv('m-bridge-press-one', {'A': a, 'B': bridge_press('B', near=a)}, ROOT0, hold='R', ground='floor', cam=HT_CAM,
   seq=[['A', 'B', 22], ['B', 'B', 4], ['B', 'A', 18], ['A', 'A', 6]],
   spec=('Rückenlage, Hüfte in der Glute Bridge gehoben, Kurzhantel mit gestrecktem rechten Arm über der Brust.',
         {'A': 'Arm gestreckt, Hantel über der Schulter.', 'B': 'Hantel abgesenkt, bis der Ellbogen den Boden berührt.'},
         'Die Hüfte bleibt die ganze Zeit oben.', 'Schultern und Füße auf dem Boden.'))


def back_bridge(k, near=None):
    if k == 'A':
        p = bridge_pose((0.42, 0.1), 0.15, -0.32, load=lambda q, an, n: q)
    else:
        p, an = body((0.0, 0.02, 0.8), -126, head=-150)
        p = feet(p, an, (0.14, -0.4), pole=knees(10))
        p = dict(p, **_shift(an))
    an = ROOT0
    sl, _ = shoulders(p, an)
    tgt_y = sl[1] + 0.1 if k == 'B' else sl[1] + 0.12
    p = hands_w(p, an, [0.2, tgt_y, 0.072], (0.3, -0.6, 0.6) if k == 'A' else (0.3, -0.7, -0.2), hand=[0, -1, 0], near=near)
    return p


a = back_bridge('A')
mv('m-back-bridge', {'A': a, 'B': back_bridge('B', near=a)}, ROOT0, ground='floor', cam={'cam': [-2.6, -2.0, 1.5], 'target': [0, 0.1, 0.4], 'lens': 42},
   seq=[['A', 'B', 30], ['B', 'B', 24], ['B', 'A', 30], ['A', 'A', 6]],
   spec=('Rückenlage, Knie gebeugt, Füße nah am Gesäß, Hände neben den Ohren auf dem Boden, Finger zu den Füßen.',
         {'A': 'Rückenlage, Hände neben den Ohren.', 'B': 'Volle Brücke: Arme und Beine gestreckt, Rücken ganz gebogen.'},
         'Langsam und kontrolliert hoch und wieder ablegen.', 'Hände und Füße bleiben am Boden.'))


# Stütz für Liegestütz- und Bärenhaltungen (Füße auf den Ballen)
def plank_at(hip, lean, ank_y, hands_y=None, knees_z=None, hx=0.19, near=None):
    p, an = body((0.0,) + tuple(hip), lean)
    for s, sx in (('L', 1), ('R', -1)):
        if knees_z:   # Bärenstand: Knie schweben über dem Boden
            p.update(stand_on(p, an, s, [sx * 0.12, ank_y, 0.125], (0, -1, -0.15), foot=TOE_PLANK))
        else:
            p.update(stand_on(p, an, s, [sx * 0.12, ank_y, 0.125], (0, -1, -0.4), foot=TOE_PLANK))
    sl, _ = shoulders(p, an)
    p = hands_w(p, an, [hx, sl[1] if hands_y is None else hands_y, 0.072], (0, 0.3, 1), hand=FL, near=near)
    return dict(p, **_shift(an))


IW = {'A': hinge((0.15, 0.82), 118, x=0.1, bar=(-0.33, 0.072), grip_x=0.2, hand=FL, pole=(0, 0.3, 1))}
IW['B'] = plank_at((-0.4, 0.82), 125, 0.0, hands_y=-0.85, near=IW['A'])
IW['C'] = plank_at((-0.75, 0.42), 76, 0.0, near=IW['A'])
mv('m-walking-bridge', IW, ROOT0, cam={'cam': [-2.4, -2.6, 1.7], 'target': [0, -0.6, 0.4], 'lens': 40},
   seq=[['A', 'B', 22], ['B', 'C', 22], ['C', 'C', 10], ['C', 'B', 22], ['B', 'A', 22]],
   spec=('Mit leicht gebeugten Knien stehen, aus der Hüfte nach vorn beugen, Hände auf den Boden.',
         {'A': 'Hände vor den Füßen am Boden.', 'B': 'Hände laufen nach vorn.', 'C': 'Liegestützposition, Körper gerade, Gesäß angespannt.'},
         'Füße bleiben stehen, die Hände laufen nach vorn und wieder zurück.', 'Hände und Füße auf dem Boden.'))


# ---------- Rückenstrecker ----------
def legs_dir(p, d, foot=None, sides='LR'):
    """Beine gestreckt in Weltrichtung d."""
    for s in sides:
        p['thigh' + s] = point('thigh' + s, d)
        p['shin' + s] = point('shin' + s, d)
        p['foot' + s] = point('foot' + s, foot or [0, -0.2, -1])
    return p


def back_ext(lean, hip, leg_d, load='cross', near=None, head=None, foot=None):
    p, an = body(tuple(hip), lean, head=lean - 20 if head is None else head)
    p = legs_dir(p, leg_d, foot=foot)
    p = carry(load)(p, an, near=near) if isinstance(load, str) else load(p, an, near)
    return dict(p, **_shift(an))


# 45-Grad-Bank: Beine schräg nach hinten unten, Polster an der Hüfte
L45 = [0, 0.7071, -0.7071]
H45 = (0.0, 0.0, 0.78)
P45 = [pad([0, -0.02, 0.62], [0.22, 0.08, 0.2], rot=45), {'t': 'line', 'from': [-0.2, 0.62, 0.22], 'to': [0.2, 0.62, 0.22], 'r': 0.05},
       {'t': 'line', 'from': [0, 0.9, 0.0], 'to': [0, 0.05, 0.45], 'r': 0.04}]
a = back_ext(135, H45, L45, foot=[0, -0.7, -0.7])
mv('m-back-extension-45', {'A': a, 'B': back_ext(45, H45, L45, near=a, foot=[0, -0.7, -0.7])}, ROOT0, ground='none', props=P45,
   cam={'cam': [3.0, -1.6, 1.3], 'target': [0, -0.1, 0.7], 'lens': 44}, seq=[['A', 'B', 22], ['B', 'B', 6], ['B', 'A', 22], ['A', 'A', 6]],
   spec=('Im Rückenstrecker auf 45 Grad, Hüfte an der Polsterkante, Füße unter der Rolle, Arme vor der Brust verschränkt.',
         {'A': 'Oberkörper nach unten gebeugt, fast rechtwinklig zu den Beinen.', 'B': 'Über Hüfte und Rücken gestreckt: Oberkörper in Linie mit den Beinen.'},
         'Kein Schwung, nicht über die Linie hinaus ins Hohlkreuz.', 'Beine auf dem Polster, Füße unter der Rolle.'))
# Waagrechte Bank: Beine waagrecht nach hinten, Oberkörper hängt frei
LH = [0, 1, 0]
HH = (0.0, 0.0, 0.95)
PH = [pad([0, 0.32, 0.85], [0.22, 0.3, 0.06]), {'t': 'line', 'from': [-0.2, 0.86, 1.04], 'to': [0.2, 0.86, 1.04], 'r': 0.05},
      box([0, 0.4, 0.4], [0.06, 0.06, 0.4], DARK)]
a = back_ext(172, HH, LH, foot=[0, 0.3, -1])
mv('m-hyperextension', {'A': a, 'B': back_ext(90, HH, LH, near=a, foot=[0, 0.3, -1])}, ROOT0, ground='none', props=PH,
   cam={'cam': [3.0, -1.8, 1.4], 'target': [0, 0.0, 0.7], 'lens': 44}, seq=[['A', 'B', 22], ['B', 'B', 6], ['B', 'A', 24], ['A', 'A', 4]],
   spec=('Auf der Hyperextensionsbank, Hüfte an der vorderen Polsterkante, Füße eingehakt, Oberkörper hängt frei nach unten, Arme verschränkt.',
         {'A': 'Oberkörper hängt nach unten.', 'B': 'Oberkörper bis auf die Waagrechte gehoben, nicht höher.'},
         'Rücken gerade, kein Schwung.', 'Beine liegen auf dem Polster.'))
# Ohne Bank: auf einer Flachbank, Hüfte über dem Ende, Partner hält die Beine
HB2 = (0.0, 0.0, 0.5)
a = back_ext(138, HB2, LH, foot=[0, 0.3, -1])
mv('m-hyperextension-bench', {'A': back_ext(90, HB2, LH, foot=[0, 0.3, -1]), 'B': a}, ROOT0, ground='none',
   props=[bench(y0=0.05, y1=1.25, top=0.42)], cam={'cam': [3.0, -1.8, 1.2], 'target': [0, 0.0, 0.45], 'lens': 44},
   seq=[['A', 'B', 26], ['B', 'B', 6], ['B', 'A', 22], ['A', 'A', 6]],
   spec=('Bauchlage auf einer Flachbank, Hüfte über dem Bankende, ein Partner hält die Beine, Körper gerade, Arme vor der Brust verschränkt.',
         {'A': 'Körper gerade in Verlängerung der Beine.', 'B': 'Aus der Hüfte nach vorn gebeugt, bis der Kopf fast den Boden berührt, Rücken flach.'},
         'Rücken bleibt flach, nicht über die Linie hinaus strecken.', 'Beine liegen auf der Bank.'))


# Gymnastikball: Bauch auf dem Ball, Fußballen am Boden, Scheibe vor der Brust
def ball_ext(lean, near=None):
    p, an = body((0.0, 0.08, 0.66), lean, head=lean - 25)
    for s, sx in (('L', 1), ('R', -1)):
        p.update(stand_on(p, an, s, [sx * 0.14, 0.85, 0.07], (0, -1, -0.4), foot=TOE_PLANK))
    p = carry('cross')(p, an, near=near)
    return dict(p, **_shift(an))


a = ball_ext(108)
mv('m-ball-hyperextension', {'A': a, 'B': ball_ext(62, near=a)}, ROOT0, hold='none', props=[{'t': 'ball', 'r': 0.33, 'loc': [0, -0.08, 0.33]}],
   extra={'equip': {'plate': [{'t': 'plate'}], 'exercise_ball': [{'t': 'plate'}]}}, cam={'cam': [3.0, -1.6, 1.2], 'target': [0, 0.1, 0.5], 'lens': 44},
   seq=[['A', 'B', 22], ['B', 'B', 24], ['B', 'A', 22], ['A', 'A', 4]],
   spec=('Bauchlage auf einem Gymnastikball, Oberkörper parallel zum Boden, Fußballen am Boden, Hantelscheibe vor der Brust.',
         {'A': 'Oberkörper über dem Ball gebeugt.', 'B': 'Oberkörper aus dem unteren Rücken gehoben, 1 Sekunde gehalten.'},
         'Füße bleiben am Boden, kein Schwung.', 'Fußballen am Boden, Bauch auf dem Ball.'))


# Rückenstrecker-Maschine (sitzend)
def seat_ext(lean, near=None):
    p, an = body((0.0, 0.05, 0.55), lean, head=lean - 10)
    p = feet(p, an, (0.13, -0.42, 0.2), pole=knees(8), foot=[0.1, -1, 0.3])
    p = carry('cross')(p, an, near=near)
    return dict(p, **_shift(an))


SE_PROPS = [box([0, 0.08, 0.22], [0.22, 0.22, 0.22], DARK), box([0, -0.45, 0.1], [0.25, 0.1, 0.1]),
            {'t': 'line', 'from': {'at': 'upperchest', 'off': [0.22, 0.13, -0.05]}, 'to': {'at': 'upperchest', 'off': [-0.22, 0.13, -0.05]}, 'r': 0.06}]
a = seat_ext(32)
mv('m-back-extension-machine', {'A': a, 'B': seat_ext(-14, near=a)}, ROOT0, ground='none', props=SE_PROPS, seq=UP,
   spec=('An der Rückenstrecker-Maschine sitzend, Füße auf der Stütze, Polster am oberen Rücken, Arme vor der Brust verschränkt.',
         {'A': 'Oberkörper nach vorn geneigt.', 'B': 'Gegen das Polster nach hinten gestreckt.'}, 'Langsam zurück nach vorn.', 'Gesäß auf dem Sitz, Füße auf der Stütze.'))


# Reverse Hyperextension: Oberkörper liegt auf dem Polster, Beine schwingen nach hinten oben
def rev_hyper(leg_ang, near=None):
    p, an = body((0.0, 0.0, 1.0), 92, head=70)
    a = math.radians(leg_ang)
    p = legs_dir(p, [0, math.sin(a), -math.cos(a)], foot=[0, 0.2, -1])
    p = hands_w(p, an, [0.25, -0.55, 0.95], (0.4, 0.3, -0.4), near=near)
    return dict(p, **_shift(an))


a = rev_hyper(-12)
mv('m-reverse-hyper', {'A': a, 'B': rev_hyper(90, near=a)}, ROOT0, ground='none',
   props=[pad([0, -0.35, 0.92], [0.22, 0.34, 0.06]), box([0, -0.35, 0.43], [0.08, 0.08, 0.43], DARK),
          {'t': 'line', 'from': {'at': 'shinL', 'off': [0.15, 0.03, 0]}, 'to': {'at': 'shinR', 'off': [-0.15, 0.03, 0]}, 'r': 0.04}],
   cam={'cam': [3.0, -1.4, 1.5], 'target': [0, 0.0, 0.75], 'lens': 44}, seq=UP,
   spec=('Bauchlage auf dem oberen Polster, Hüfte hängt über die Kante, Füße zwischen den Polstern, Hände an den Griffen.',
         {'A': 'Beine hängen nach unten, leicht nach vorn gezogen.', 'B': 'Hüfte gestreckt, Beine nach hinten oben bis in die Waagrechte.'},
         'Oberkörper bleibt auf dem Polster.', 'Oberkörper auf dem Polster.'))


# Superman (Bauchlage) und Abwärts-Balance auf dem Ball
def prone(lift=0.0, arms_up=0.0, near=None):
    p, an = body((0.0, 0.0, 0.11), 90 - 12 * lift, head=90 - 22 * lift)
    a = math.radians(90 - 10 * lift)
    p = legs_dir(p, [0, math.sin(a), -math.cos(a)], foot=[0, 0.2, 1])
    sl, _ = shoulders(p, an)
    p = hands_w(p, an, [0.22, sl[1] - 0.6, 0.05 + 0.18 * arms_up], (0, 0.2, 1), hand=[0, -1, 0], near=near)
    return dict(p, **_shift(an))


a = prone()
mv('m-superman', {'A': a, 'B': prone(1, 1, near=a)}, ROOT0, ground='floor', cam={'cam': [-2.4, -2.4, 1.4], 'target': [0, -0.1, 0.15], 'lens': 42},
   seq=[['A', 'B', 20], ['B', 'B', 24], ['B', 'A', 20], ['A', 'A', 6]],
   spec=('Bauchlage, Arme nach vorn gestreckt.', {'A': 'Flach auf dem Boden.', 'B': 'Arme, Brust und Beine wenige Zentimeter vom Boden gehoben, Blick zum Boden.'},
         'Kurz halten und kontrolliert ablegen.', 'Bauch und Becken bleiben auf dem Boden.'))


def ball_balance(k, near=None):
    if k == 'A':
        p, an = body((0.0, 0.25, 0.62), 112, head=95)
        for s, sx in (('L', 1), ('R', -1)):
            p.update(stand_on(p, an, s, [sx * 0.14, 0.95, 0.125], (0, -1, -0.4), foot=TOE_PLANK))
        sl, _ = shoulders(p, an)
        p = hands_w(p, an, [0.2, sl[1] - 0.05, 0.072], (0, 0.3, 1), hand=FL, near=near)
    else:
        p, an = body((0.0, 0.55, 0.66), 98, head=88)
        p = legs_dir(p, [0, 1, 0.08], foot=[0, 0.3, -1])
        sl, _ = shoulders(p, an)
        p = hands_w(p, an, [0.2, sl[1] - 0.04, 0.04], (0, 0.3, 1), hand=FL, near=near)
    return dict(p, **_shift(an))


a = ball_balance('A')
mv('m-ball-walkout', {'A': a, 'B': ball_balance('B', near=a)}, ROOT0, props=[{'t': 'ball', 'r': 0.33, 'loc': [0, 0.35, 0.33]}],
   cam={'cam': [3.0, -1.4, 1.3], 'target': [0, 0.0, 0.45], 'lens': 42}, seq=[['A', 'B', 26], ['B', 'B', 30], ['B', 'A', 26]],
   spec=('Bauchlage auf einem Gymnastikball, Hände und Fußballen am Boden.',
         {'A': 'Auf dem Bauch über dem Ball, Hände vor dem Ball am Boden.', 'B': 'Mit den Händen nach vorn gelaufen, Beine gehoben, Ellbogen und Knie gestreckt; Ball unter den Oberschenkeln.'},
         'Körper bleibt gerade.', 'Hände am Boden, Körper auf dem Ball.'))


# ---------- Vierfüßlerstand: Kickbacks, Superman im Knien ----------
def quad(right=None, left_arm=None, near=None, band=False, knee_up=0.0, hip_z=0.51, lean=80):
    """Vierfüßlerstand: Knie unter der Hüfte, Hände unter den Schultern. right: Haltung des rechten Beins
    ('straight' gestreckt nach hinten, 'bent90' Oberschenkel waagrecht und Unterschenkel senkrecht, 'up' gestreckt nach
    hinten oben); left_arm: linker Arm nach vorn."""
    p, an = body((0.0, 0.0, hip_z), lean, head=lean - 10)
    H = fk(p, an)
    for s, sx in (('L', 1), ('R', -1)):
        if s == 'R' and right:
            if right == 'straight':
                p = legs_dir(p, [0, 1, 0.08], foot=[0, 0.3, -1], sides='R')
            elif right == 'up':
                p = legs_dir(p, [0, 1, 0.35], foot=[0, 0.4, -1], sides='R')
            else:
                p['thighR'] = point('thighR', [0, 1, 0.05]); p['shinR'] = point('shinR', [0, 0.05, 1]); p['footR'] = point('footR', [0, 1, 0.2])
            continue
        h = H['thigh' + s][0]
        p['thigh' + s] = point('thigh' + s, [sx * 0.12 - h[0], 0.0 - h[1], 0.06 + knee_up - h[2]])
        p['shin' + s] = point('shin' + s, [0, 1, 0.02 - knee_up])
        p['foot' + s] = point('foot' + s, [0, 1, -0.12] if not knee_up else TOE_PLANK)
    sl, _ = shoulders(p, an)
    p = hands_w(p, an, [0.17, sl[1], 0.072], (0, 0.3, 1), hand=FL, near=near, sides='R' if left_arm else 'LR')
    if left_arm:
        p = hands_w(p, an, [0.17, sl[1] - 0.6, sl[2] + 0.04], (0, 0.2, 1), hand=[0, -1, 0], sides='L', near=near)
    return dict(p, **_shift(an))


QCAM = {'cam': [-2.6, -2.2, 1.5], 'target': [0, -0.2, 0.35], 'lens': 42}
q0 = quad()
mv('m-kickback-bent', {'A': q0, 'B': quad('bent90', near=q0)}, ROOT0, ground='floor', cam=QCAM,
   seq=[['A', 'B', 18], ['B', 'B', 24], ['B', 'A', 18], ['A', 'A', 4]],
   spec=('Vierfüßlerstand, Hände schulterbreit unter den Schultern, Knie unter der Hüfte, Blick nach vorn.',
         {'A': 'Vierfüßlerstand.', 'B': 'Rechtes Bein gehoben: Oberschenkel waagrecht in Linie mit dem Rücken, Knie bleibt 90 Grad gebeugt, Gesäß 1 Sekunde angespannt.'},
         'Rücken gerade, Becken bleibt waagrecht; danach Seite wechseln.', 'Hände und linkes Knie bleiben am Boden.'))
mv('m-kickback-straight', {'A': q0, 'B': quad('straight', near=q0)}, ROOT0, ground='floor', cam=QCAM,
   seq=[['A', 'B', 18], ['B', 'B', 24], ['B', 'A', 18], ['A', 'A', 4]],
   spec=('Vierfüßlerstand.', {'A': 'Vierfüßlerstand.', 'B': 'Rechtes Bein ganz gestreckt nach hinten, Gesäß 1 Sekunde angespannt.'},
         'Rücken gerade; zurück in den Vierfüßlerstand und Bein wechseln.', 'Hände und linkes Knie bleiben am Boden.'))
mv('m-kickback-band', {'A': q0, 'B': quad('up', near=q0)}, ROOT0, ground='floor', cam=QCAM, seq=UP,
   extra={'equip': {'band': [{'t': 'line', 'from': 'handR', 'to': 'footR', 'band': True, 'r': 0.009}]}},
   spec=('Vierfüßlerstand, ein Band liegt um den rechten Fuß und wird unter den Händen gehalten.',
         {'A': 'Vierfüßlerstand, Band locker gespannt.', 'B': 'Ferse nach hinten oben gestoßen, Gesäß angespannt.'}, 'Rumpf stabil, Rücken gerade.',
         'Hände und linkes Knie bleiben am Boden.'))
mv('m-bird-dog', {'A': q0, 'B': quad('straight', left_arm=True, near=q0)}, ROOT0, ground='floor', cam=QCAM,
   seq=[['A', 'B', 20], ['B', 'B', 36], ['B', 'A', 20]],
   spec=('Vierfüßlerstand.', {'A': 'Vierfüßlerstand.', 'B': 'Rechtes Bein gestreckt nach hinten (Fuß angehoben), linker Arm gestreckt nach vorn, gehalten.'},
         'Becken und Schultern bleiben waagrecht; danach Seite wechseln.', 'Rechte Hand und linkes Knie bleiben am Boden.'))


# Kickback-Maschine: Unterarme und linkes Knie auf den Polstern, rechter Fuß an der Platte
def kb_machine(k, near=None):
    p, an = body((0.0, 0.0, 0.75), 76, head=66)
    H = fk(p, an)
    h = H['thighL'][0]
    p['thighL'] = point('thighL', [0.12 - h[0], 0.02 - h[1], 0.32 - h[2]])
    p['shinL'] = point('shinL', [0, 1, 0.0]); p['footL'] = point('footL', [0, 1, -0.1])
    if k == 'A':
        p['thighR'] = point('thighR', [0, -0.3, -1]); p['shinR'] = point('shinR', [0, 1, -0.2]); p['footR'] = point('footR', [0, 0.2, 1])
    else:
        p = legs_dir(p, [0, 1, 0.3], foot=[0, 0.2, 1], sides='R')
    sl, _ = shoulders(p, an)
    p['upperarmL'] = point('upperarmL', [0.02, 0, -1]); p['upperarmR'] = point('upperarmR', [-0.02, 0, -1])
    p['forearmL'] = point('forearmL', [0, -1, 0]); p['forearmR'] = point('forearmR', [0, -1, 0])
    p['handL'] = point('handL', [0, -1, 0]); p['handR'] = point('handR', [0, -1, 0])
    return dict(p, **_shift(an))


KBM = [pad([0, -0.5, 0.6], [0.25, 0.18, 0.05]), box([0, -0.5, 0.28], [0.08, 0.08, 0.28], DARK), pad([0.12, 0.2, 0.22], [0.1, 0.2, 0.05]),
       box([0.12, 0.2, 0.1], [0.06, 0.06, 0.1], DARK),
       {'t': 'line', 'from': {'at': 'footR', 'off': [0.12, 0.02, 0]}, 'to': {'at': 'footR', 'off': [-0.12, 0.02, 0]}, 'r': 0.05}]
a = kb_machine('A')
mv('m-kickback-machine', {'A': a, 'B': kb_machine('B', near=a)}, ROOT0, ground='none', props=KBM, cam=QCAM, seq=UP,
   spec=('An der Kickback-Maschine, Unterarme und linkes Knie auf den Polstern, rechter Fuß an der Fußplatte.',
         {'A': 'Rechtes Knie unter dem Körper angezogen.', 'B': 'Platte über die Ferse nach hinten oben gedrückt, Hüfte gestreckt, kein Hohlkreuz.'},
         'Rücken bleibt gerade.', 'Unterarme und Knie auf den Polstern.'))


# Stehende Kickbacks und Hüftstreckung am Kabel bzw. Band
def stand_kick(ang, lean=12, near=None):
    p, an = body((0.0, 0.02, 0.86), lean)
    p.update(stand_on(p, an, 'L', [0.1, 0.0, 0.062], knees(5), foot=[0.1, -1, -0.09]))
    a = math.radians(ang)
    if ang > -15:   # Ausgangsstellung: Fuß tippt neben dem Standbein auf
        p.update(stand_on(p, an, 'R', [-0.11, 0.08, 0.15], (0, -1, 0), foot=TOE_DOWN))
    else:
        p = legs_dir(p, [-0.02, math.sin(a), -math.cos(a)], foot=[0, -0.6, -0.8], sides='R')
    sl, _ = shoulders(p, an)
    p = hands_w(p, an, [0.22, -0.48, sl[2] - 0.1], (0.3, 0.3, -1), hand=[0, -1, 0], near=near)
    return dict(p, **_shift(an))


SK_CABLE = [box([0, -0.75, 1.05], [0.3, 0.1, 1.05], DARK), {'t': 'line', 'from': [-0.1, -0.68, 0.1], 'to': 'shinR'}]
SK_BAND = [box([0, -0.75, 1.0], [0.06, 0.06, 1.0], DARK), {'t': 'line', 'from': [-0.05, -0.7, 0.1], 'to': 'shinR', 'band': True, 'r': 0.009}]
a = stand_kick(-6)
mv('m-cable-kickback', {'A': a, 'B': stand_kick(-42, near=a)}, ROOT0, extra={'equip': {'cable': SK_CABLE, 'band': SK_BAND}}, seq=UP,
   cam={'cam': [3.0, -1.4, 1.2], 'target': [0, -0.2, 0.8], 'lens': 44},
   spec=('Mit dem Gesicht zum Gerät, Manschette am rechten Knöchel am unteren Zug, mit beiden Händen am Rahmen festhalten, Oberkörper leicht vorgeneigt.',
         {'A': 'Rechtes Bein hängt neben dem Standbein.', 'B': 'Rechtes Bein gestreckt nach hinten geführt, Gesäß angespannt.'},
         'Rumpf bleibt ruhig, kein Hohlkreuz; langsam zurück.'))
a = stand_kick(-6, lean=2)
mv('m-hip-extension-band', {'A': a, 'B': stand_kick(-38, lean=4, near=a)}, ROOT0, extra={'equip': {'band': SK_BAND, 'cable': SK_CABLE}}, seq=UP,
   cam={'cam': [3.0, -1.4, 1.2], 'target': [0, -0.2, 0.8], 'lens': 44},
   spec=('Mit dem Gesicht zum Pfosten, Band vom unteren Pfosten zum rechten Knöchel, am Pfosten festhalten, Kopf und Brust hoch.',
         {'A': 'Aufrecht, Bein neben dem Standbein.', 'B': 'Rechtes Bein so weit wie möglich nach hinten geführt.'}, 'Oberkörper bleibt aufrecht.'))


# ---------- Beinschwünge ----------
def swing_leg(d, hold_wall=True, arm_fwd=False, near=None, sw='L'):
    p, an = body((0.0, 0.02, 0.87), 2)
    st = 'R' if sw == 'L' else 'L'
    sx = -1 if st == 'R' else 1
    p.update(stand_on(p, an, st, [sx * 0.11, 0.0, 0.062], (sx * 0.1, -1, 0), foot=[sx * 0.1, -1, -0.09]))
    if d is None:   # Ausgangsstellung: Bein hängt locker, Fuß knapp über dem Boden
        fx = 0.11 if sw == 'L' else -0.11
        p.update(stand_on(p, an, sw, [fx, 0.03, 0.11], (fx, -1, 0), foot=[fx, -1, -0.3]))
    else:
        p = legs_dir(p, d, foot=[0, -1, 0.2], sides=sw)
    if hold_wall:
        sr = shoulders(p, an)[1]
        p = hands_w(p, an, [-0.5, sr[1], sr[2] - 0.05], (0, 0.2, -1), hand=[-1, 0, 0], sides='R', near=near)
    if arm_fwd:
        p = arms_c(p, an, (0.57, 0.0, 0.15), (-0.2, -1, 0.3), sides='R' if sw == 'R' else 'L', near=near)
    return dict(p, **_shift(an))


CS = {'A': swing_leg(None), 'B': swing_leg([-0.55, -0.45, -0.7]), 'C': swing_leg([0.7, -0.1, -0.7])}
CS = {k: dict(v, **{b: v2 for b, v2 in carry('hips')(dict(v), ROOT0).items() if b.endswith('L') and b[:-1] in ('upperarm', 'forearm', 'hand')}) for k, v in CS.items()}
mv('m-leg-swing-cross', CS, ROOT0, props=[box([-0.65, 0.0, 1.0], [0.06, 0.8, 1.0], '#2A3142')], cam={'cam': [1.0, -3.8, 1.3], 'target': [0, 0, 0.8], 'lens': 44},
   seq=[['A', 'B', 12], ['B', 'C', 20], ['C', 'B', 20], ['B', 'A', 12]],
   spec=('Seitlich neben einer Wand, rechte Hand an der Wand.', {'A': 'Linkes Bein hängt gestreckt.', 'B': 'Linkes Bein gestreckt vor dem Körper quer zur rechten Seite geschwungen.',
                                                               'C': 'Linkes Bein nach außen zur linken Seite geschwungen.'},
         'Oberkörper bleibt aufrecht; Schwung allmählich größer werden lassen.', 'Standfuß flach am Boden.'))
HK = {'A': swing_leg(None, hold_wall=False, arm_fwd=True, sw='R'), 'B': swing_leg([0, -0.85, 0.5], hold_wall=False, arm_fwd=True, sw='R')}
mv('m-hamstring-kick', HK, ROOT0, cam={'cam': [2.6, -2.6, 1.3], 'target': [0, -0.2, 0.9], 'lens': 44}, seq=[['A', 'B', 12], ['B', 'A', 14], ['A', 'A', 4]] * 2,
   spec=('Hüftbreit, rechter Arm gestreckt nach vorn.', {'A': 'Aufrecht.', 'B': 'Rechtes Bein gestreckt mit hochgezogenen Zehen nach vorn oben zur Hand geschwungen.'},
         'Oberkörper aufrecht, Bein bleibt gestreckt; danach Seite wechseln.', 'Standfuß flach am Boden.'))


# ---------- Dehnungen und Mobilität ----------
st0 = hinge((0.02, 0.87), 2, x=0.1)
rd = hinge((0.14, 0.86), 118, x=0.1, back=140, head=150, bar=(-0.2, 0.08), grip_x=0.14, pole=(0.2, 0.6, 0.3), near=st0)
mv('m-roll-down', {'A': st0, 'B': rd}, ROOT0, hold='none', seq=[['A', 'B', 36], ['B', 'B', 12], ['B', 'A', 36]],
   spec=('Hüftbreit aufrecht stehend, Arme hängen.', {'A': 'Aufrecht.', 'B': 'Wirbel für Wirbel nach vorn abgerollt, Rücken rund, Hände am Boden.'},
         'Langsam abrollen und auf demselben Weg wieder aufrollen.'))
tt = hinge((0.16, 0.88), 110, x=0.1, bar=(-0.1, 0.06), grip_x=0.12, pole=(0.2, 0.6, 0.3), near=st0)
mv('m-toe-touch', {'A': st0, 'B': tt}, ROOT0, hold='none', seq=[['A', 'B', 26], ['B', 'B', 8], ['B', 'A', 26]],
   spec=('Hüftbreit, Beine gestreckt.', {'A': 'Aufrecht.', 'B': 'Aus der Hüfte nach vorn gebeugt, Hände berühren die Zehen, Beine gestreckt.'},
         'Beine bleiben gestreckt; langsam wieder aufrichten.'))
ew = {'A': hinge((0.15, 0.86), 105, x=0.11, bar=(-0.12, 0.2), grip_x=0.15, pole=(0.2, 0.6, 0.3))}


def elephant(bend):
    p, an = body((0.0, 0.15, 0.82), 105)
    p.update(stand_on(p, an, 'L', [0.11, 0.0, 0.062], (0.1, -1, 0), foot=[0.1, -1, -0.09]))
    p.update(stand_on(p, an, 'R', [-0.11, 0.0, 0.062 + (0.085 if bend else 0)], (-0.1, -1, 0), foot=TOE_DOWN if bend else [-0.1, -1, -0.09]))
    sl, _ = shoulders(p, an)
    p = hands_w(p, an, [0.15, sl[1] - 0.05, 0.2], (0.2, 0.6, 0.3))
    return dict(p, **_shift(an))


EWB = elephant(True)
EWC = {k: v for k, v in EWB.items()}
for b in ('thigh', 'shin', 'foot'):   # gespiegelt: linkes Knie gebeugt
    EWC[b + 'L'], EWC[b + 'R'] = EWB[b + 'R'], EWB[b + 'L']
mv('m-elephant-walk', {'A': elephant(False), 'B': EWB, 'C': EWC}, ROOT0, seq=[['A', 'B', 14], ['B', 'C', 22], ['C', 'B', 22], ['B', 'A', 14]],
   spec=('Aus der Hüfte nach vorn gebeugt, bis hinter den Knien eine Dehnung spürbar ist, Hände hängen Richtung Boden.',
         {'A': 'Beide Beine gestreckt.', 'B': 'Rechtes Knie gebeugt, linkes Bein gestreckt.', 'C': 'Linkes Knie gebeugt, rechtes Bein gestreckt.'},
         'Oberkörper bleibt vorgebeugt, nur die Knie wechseln.'))


def sit_floor(lean, reach_t=None, legs=None, near=None, back=None, hands=None):
    """Sitz auf dem Boden, Beine gestreckt nach vorn."""
    p, an = body((0.0, 0.08, 0.1), lean, back=back, head=lean - 10 if lean > 20 else None)
    for s in 'LR':
        p['thigh' + s] = 88
        p['shin' + s] = 88
        p['foot' + s] = 50
    if legs:
        p.update(legs)
    if reach_t:
        p = hands_w(p, an, reach_t, (0.2, 0.3, 1), hand=[0, -1, 0], near=near)
    elif hands:
        p = hands(p, an, near)
    return dict(p, **_shift(an))


sa = sit_floor(-2, hands=lambda p, an, n: hands_w(p, an, [0.25, 0.25, 0.072], (0, 1, 0.3), hand=[0.1, 1, 0]))
mv('m-sit-reach', {'A': sa, 'B': sit_floor(62, reach_t=[0.1, -0.98, 0.14], back=75, near=sa)}, ROOT0, ground='floor', cam=HIGH,
   seq=[['A', 'B', 24], ['B', 'B', 18], ['B', 'A', 20]],
   spec=('Auf einer Matte mit gestreckten Beinen sitzen.', {'A': 'Aufrecht sitzend.', 'B': 'Beide Hände so weit wie möglich nach vorn über die Zehen hinaus gestreckt.'},
         'Beine bleiben gestreckt.', 'Gesäß und Beine auf dem Boden.'))


def ham_choke(k, near=None):
    if k == 'A':
        lg = {'thighR': point('thighR', [0, -0.45, 0.9]), 'shinR': point('shinR', [0, 0.6, -0.8]), 'footR': point('footR', [0, -1, 0])}
    else:
        lg = {'thighR': point('thighR', [0, -0.45, 0.9]), 'shinR': point('shinR', [0, -0.45, 0.9]), 'footR': point('footR', [0, -0.9, -0.1])}
    p = sit_floor(4, legs=lg)
    H = fk(p, ROOT0)
    k_ = H['thighR'][1]
    p = hands_w(p, ROOT0, [k_[0] + 0.07, k_[1] + 0.08, k_[2] - 0.05], (0.4, -0.2, -0.6), tr=[k_[0] - 0.07, k_[1] + 0.08, k_[2] - 0.05],
                poler=(-0.4, -0.2, -0.6), near=near)
    return p


a = ham_choke('A')
mv('m-hamstring-choke', {'A': a, 'B': ham_choke('B', near=a)}, ROOT0, ground='floor', cam=HIGH, seq=[['A', 'B', 22], ['B', 'B', 18], ['B', 'A', 22]],
   spec=('Auf dem Boden sitzen, rechtes Bein gebeugt, Knie zur Brust gezogen, Hände hinter dem Oberschenkel.',
         {'A': 'Knie gebeugt zur Brust gezogen.', 'B': 'Knie gestreckt, das Bein zeigt nach oben, Hände halten den Oberschenkel.'},
         'Oberschenkel bleibt an der Brust; wieder beugen und wiederholen.', 'Gesäß und linkes Bein auf dem Boden.'))


def fig4(lean, near=None):
    p, an = body((0.0, 0.06, 0.52), lean, head=lean - 10)
    p = feet(p, an, (0.13, -0.38), r=(-0.13, -0.38, 0.062), pole=knees(10))
    H = fk(p, an)
    kr = H['thighR'][1]
    p['thighL'] = point('thighL', [0.25, -0.38, 0.12])
    hl = fk(p, an)['thighL'][1]
    p['shinL'] = point('shinL', [kr[0] - hl[0] + 0.02, kr[1] - hl[1] + 0.02, kr[2] - hl[2] + 0.08])
    p['footL'] = point('footL', [-1, -0.2, 0.2])
    ft = fk(p, an)
    p = hands_w(p, an, [hl[0], hl[1] + 0.05, hl[2] + 0.05], (0.4, 0.3, 0.2), tr=[ft['shinL'][1][0], ft['shinL'][1][1], ft['shinL'][1][2] + 0.04],
                poler=(-0.3, 0.3, 0.5), near=near)
    return dict(p, **_shift(an))


a = fig4(0)
mv('m-figure-four-seated', {'A': a, 'B': fig4(28, near=a)}, ROOT0, props=[seat(y=0.08, top=0.42)], seq=HOLD,
   spec=('Auf einer Bank sitzen, Füße flach; linker Knöchel liegt auf dem rechten Knie.',
         {'A': 'Aufrecht, Bein überschlagen.', 'B': 'Linkes Knie sanft nach unten gedrückt, Rücken gerade leicht nach vorn, Dehnung gehalten.'},
         'Rücken bleibt gerade; danach Seite wechseln.', 'Gesäß auf der Bank, rechter Fuß flach am Boden.'))


# Snap Down: auf den Zehen mit Armen oben, kleiner Sprung, weiche Landung in der Hüftbeuge
def snap(k, near=None):
    if k == 'A':
        p, an = body((0.0, 0.0, 0.95), 0)
        p = feet(p, an, (0.12, 0.03, 0.15), pole=knees(8), foot=TOE_DOWN)
        p = carry('db_over')(p, an, near=near)
    else:
        p, an = body((0.0, 0.2, 0.62), 52)
        p = feet(p, an, (0.14, 0.0), pole=knees(12), foot=stance(0.14, 12)[1], z=0.05)
        p = arms_c(p, an, (-0.3, -0.42, 0.22), (0.3, 0.2, 1), near=near)
    return dict(p, **_shift(an))


a = snap('A')
mv('m-snap-down', {'A': a, 'B': snap('B', near=a)}, ROOT0, seq=[['A', 'A', 10], ['A', 'B', 10], ['B', 'B', 18], ['B', 'A', 24]],
   spec=('Aufrecht auf den Zehenspitzen, Arme über dem Kopf.', {'A': 'Auf den Zehen, Arme oben.', 'B': 'Nach kleinem Sprung weich gelandet: Knie gebeugt, aus der Hüfte vorgebeugt, Arme nach hinten geschwungen.'},
         'Landung leise auf beiden Füßen.'))


# Beinbeuger-Slides in Rückenlage und manueller Beinbeuger in Bauchlage
def supine(knee=0.0, near=None):
    p, an = body((0.0, 0.0, 0.12), -90, head=-86)
    p = legs_dir(p, [0, -1, 0.02], foot=[0, -0.3, 1])
    if knee:
        a = math.radians(knee)
        H = fk(p, an); h = H['thighR'][0]
        p.update(stand_on(p, an, 'R', [-0.1, -0.82 + 0.55 * math.sin(a / 2) + 0.2 * (knee / 120), 0.075], (0, -0.3, 1), foot=[0, -0.6, 0.8]))
    sl, _ = shoulders(p, an)
    p = hands_w(p, an, [0.26, sl[1] - 0.5, 0.05], (0.3, 0.3, 0.6), hand=[0, -1, -0.05])
    return dict(p, **_shift(an))


a = supine()
mv('m-hamstring-slide', {'A': a, 'B': supine(120, near=a)}, ROOT0, ground='floor', cam=HT_CAM,
   props=[{'t': 'line', 'from': {'at': 'shinR', 'off': [-0.06, 0.02, -0.06]}, 'to': {'at': 'shinR', 'off': [0.06, 0.02, -0.06]}, 'r': 0.03}],
   seq=[['A', 'B', 26], ['B', 'B', 4], ['B', 'A', 26], ['A', 'A', 4]],
   spec=('Rückenlage, Beine gestreckt, ein Handtuch unter der rechten Ferse.', {'A': 'Beine gestreckt.', 'B': 'Rechtes Knie ganz gebeugt, die Ferse ist zum Gesäß geglitten.'},
         'Das andere Bein bleibt gestreckt; die Ferse gleitet auf dem Boden.', 'Rücken, Gesäß und Fersen bleiben am Boden.'))


def prone_curl(knee, near=None):
    p = prone()
    a = math.radians(knee)
    p['shinR'] = point('shinR', [0, math.cos(a), math.sin(a)])
    p['footR'] = point('footR', [0, math.cos(a) * 0.3 + math.sin(a) * 0.2, math.sin(a) * 0.3 - 0.9 * math.cos(a)] if knee < 60 else [0, 0.6, 0.6])
    return p


a = prone_curl(0)
mv('m-prone-hamstring', {'A': a, 'B': prone_curl(110, near=a)}, ROOT0, ground='floor', cam={'cam': [-2.4, -2.4, 1.4], 'target': [0, 0.1, 0.15], 'lens': 42},
   seq=[['A', 'B', 26], ['B', 'B', 4], ['B', 'A', 26], ['A', 'A', 4]],
   spec=('Bauchlage, Beine gestreckt; ein Partner gibt an der rechten Ferse Widerstand (nicht gezeigt).',
         {'A': 'Bein gestreckt am Boden.', 'B': 'Rechtes Knie gegen den Widerstand gebeugt, Unterschenkel nach oben.'},
         'Hüfte bleibt am Boden.', 'Oberkörper, Becken und linkes Bein am Boden.'))


# Full Sit Outs: aus dem Liegestütz auf eine Hand drehen, Bein unter dem Körper nach vorn, freier Arm nach oben
def sit_out(k, near=None):
    if k == 'A':
        return plank_at((0.0, 0.45), 76, 0.8, near=near)
    p, an = body((0.0, 0.25, 0.36), -20, head=-10, twist=-55, side_=-10)
    p.update(stand_on(p, an, 'L', [0.32, 0.45, 0.062], (0.6, -0.3, 0.6), foot=[0.4, -0.9, -0.09]))
    p = legs_dir(p, [-0.75, -0.6, 0.08], foot=[-0.6, -0.5, 0.6], sides='R')
    sl, sr = shoulders(p, an)
    p = hands_w(p, an, [sl[0] + 0.05, sl[1] + 0.05, 0.072], (0.3, 0.4, 1), hand=[0.3, -1, 0], sides='L', near=near)
    p = hands_w(p, an, [sr[0] - 0.05, sr[1] + 0.05, sr[2] + 0.6], (-0.5, 0.3, 0), sides='R', near=near)
    return dict(p, **_shift(an))


a = sit_out('A')
mv('m-full-sit-out', {'A': a, 'B': sit_out('B', near=a)}, ROOT0, ground='clamp', cam={'cam': [2.6, -2.6, 1.6], 'target': [0, 0.0, 0.35], 'lens': 40},
   seq=[['A', 'B', 24], ['B', 'B', 10], ['B', 'A', 24], ['A', 'A', 6]],
   spec=('Hoher Liegestütz auf Händen und Zehen.', {'A': 'Liegestützposition.', 'B': 'Auf die linke Hand gedreht, rechtes Bein unter dem Körper nach vorn geschoben, rechter Arm nach oben.'},
         'Zurück zur Mitte und Seite wechseln.', 'Stützhand und Füße am Boden.'))


# Bärenstand mit Durchziehen einer Kurzhantel
def bear(reach=False, near=None, side_hand='R'):
    p, an = body((0.0, 0.0, 0.5), 84, head=74)
    for s, sx in (('L', 1), ('R', -1)):
        p.update(stand_on(p, an, s, [sx * 0.14, 0.42, 0.125], (0, -1, -0.15), foot=TOE_PLANK))
    sl, _ = shoulders(p, an)
    if reach:
        p = hands_w(p, an, [0.17, sl[1], 0.072], (0, 0.3, 1), hand=FL, sides='L', near=near)
        p = hands_w(p, an, [0.3, 0.02, 0.1], (-0.4, -0.2, 1), sides='R', near=near)
    else:
        p = hands_w(p, an, [0.17, sl[1], 0.072], (0, 0.3, 1), hand=FL, near=near)
    return dict(p, **_shift(an))


a = bear()
mv('m-bear-pull-through', {'A': a, 'B': bear(True, near=a)}, ROOT0, hold='none', cam=QCAM,
   props=[{'t': 'dumbbells', 'hand': 'R'}], seq=[['A', 'B', 22], ['B', 'B', 6], ['B', 'A', 22], ['A', 'A', 6]],
   spec=('Bärenstand: Hände unter den Schultern, Knie knapp über dem Boden, Kurzhantel seitlich auf Hüfthöhe.',
         {'A': 'Bärenstand gehalten.', 'B': 'Rechte Hand greift unter dem Körper durch und zieht die Hantel auf die linke Seite.'},
         'Knie schweben, Hüfte bleibt ruhig; danach mit der anderen Hand zurückziehen.', 'Hände und Fußballen am Boden.'))


# Seitbrücke: Seitlage auf dem linken Unterarm, Hüfte heben und halten
def side_bridge(lift, near=None):
    p, an = body((0.0, 0.0, 0.9), 0, head=0, side_=lift)
    p = legs_dir(p, [0, 0, -1], foot=[0.1, -1, -0.05])
    p = tilt(p, gy=90 if lift else 77)
    p['upperarmL'] = point('upperarmL', [0, -0.05, -1])
    p['forearmL'] = point('forearmL', [0, -1, 0])
    p['handL'] = point('handL', [0, -1, 0])
    p['upperarmR'] = point('upperarmR', [-0.15, -0.1, -1])
    p['forearmR'] = point('forearmR', [0.3, -0.3, -1])
    p['handR'] = point('handR', [0.3, -0.3, -1])
    return dict(p, **_shift(an))


sba = side_bridge(50)
mv('m-side-bridge', {'A': sba, 'B': side_bridge(0, near=sba)}, ROOT0, ground='floor',
   cam={'cam': [0.6, -3.4, 1.2], 'target': [0, 0, 0.3], 'lens': 40}, seq=HOLD,
   spec=('Seitlage links, Unterarm am Boden, Ellbogen unter der Schulter, Beine gestreckt übereinander.',
         {'A': 'Hüfte liegt auf dem Boden.', 'B': 'Hüfte angehoben, Körper von den Füßen bis zu den Schultern in einer Linie; gehalten.'},
         'Hüfte sinkt nicht ab; danach Seite wechseln.', 'Unterarm und Außenkante des unteren Fußes am Boden.'))


# London Bridges: auf der gesicherten Multipressen-Stange stehen, an einem Seil vom Querträger Hand über Hand nach
# hinten ablassen und wieder hochziehen
LB_TOP = [0, -2.2, 2.3]
LB_BAR = 0.62


def london(theta, near=None):
    a = math.radians(theta)
    hip = (0.0, 0.86 * math.sin(a), LB_BAR + 0.06 + 0.86 * math.cos(a))
    p, an = body(hip, -theta, head=-theta + 10)
    p = feet(p, an, (0.1, -0.02, LB_BAR + 0.062), pole=(0.1, -1, 0), foot=[0.1, -1, -0.09])
    sl, sr = shoulders(p, an)
    tg = []
    for s in (sl, sr):
        d = [LB_TOP[i] - s[i] for i in range(3)]
        n = math.sqrt(sum(x * x for x in d))
        tg.append([s[0] * 0.3 + (0.03 if s is sl else -0.03), s[1] + d[1] / n * 0.8, s[2] + d[2] / n * 0.8])
    p = hands_w(p, an, tg[0], (0.4, 0.3, -1), tr=tg[1], near=near)
    return dict(p, **_shift(an))


la = london(12)
mv('m-london-bridges', {'A': la, 'B': london(55, near=la)}, ROOT0, ground='none', hold='none',
   cam={'cam': [3.0, -2.6, 1.8], 'target': [0, -0.2, 1.1], 'lens': 40},
   props=[box([0, 0.0, LB_BAR - 0.02], [0.8, 0.025, 0.025], DARK)] + [box([sx * 0.8, 0.0, LB_BAR / 2], [0.03, 0.03, LB_BAR / 2], DARK) for sx in (-1, 1)]
         + [box([0, LB_TOP[1], LB_TOP[2] + 0.04], [0.9, 0.06, 0.04], DARK),
            {'t': 'line', 'from': LB_TOP, 'to': 'hands', 'r': 0.016}],
   seq=[['A', 'B', 30], ['B', 'B', 6], ['B', 'A', 30], ['A', 'A', 6]],
   spec=('Auf der gesicherten Stange einer Multipresse stehen, mit beiden Händen ein Seil greifen, das vor dem Körper an einem hohen Träger hängt.',
         {'A': 'Fast aufrecht, Arme gestreckt am Seil.', 'B': 'Hand über Hand am Seil nach hinten abgelassen, Körper gestreckt und schräg nach hinten geneigt.'},
         'Körper bleibt von den Fersen bis zum Kopf gerade; zurück Hand über Hand nach oben ziehen.', 'Füße stehen auf der Stange.'))


# ---------- Ausfallschritte ----------
# Schrittstellung: vorderer Fuß (links) flach, hinterer Fuß (rechts) auf dem Fußballen. Abstand der Füße 0,9 m.
LU_F, LU_B = -0.38, 0.52


def lunge(depth, load='hips', off=0.0, mirror=False, lean=6, near=None, back_z=0.14, back_y=None, back_foot=None, front_z=0.062,
          front_y=None, head=None):
    """depth 0 = oben in der Schrittstellung, 1 = unten (hinteres Knie knapp über dem Boden). off verschiebt in y."""
    fy = (LU_F if front_y is None else front_y) + off
    by = (LU_B if back_y is None else back_y) + off
    hz = 0.80 + (0.50 - 0.80) * depth + (front_z - 0.062) * 0.5
    hy = fy + 0.44 + 0.02 * (1 - depth)
    p, an = body((0.0, hy, hz), lean, head=head)
    sx = -1 if mirror else 1
    p = feet(p, an, (sx * 0.11, fy, front_z), r=(-sx * 0.11, by, back_z), pole=(sx * 0.1, -1, 0), poler=(-sx * 0.1, -1, -0.5),
             foot=[sx * 0.08, -1, -0.09], footr=back_foot or TOE_DOWN)
    p = carry(load)(p, an, near=near) if isinstance(load, str) else load(p, an, near)
    return dict(p, **_shift(an))


def stand_at(y=0.0, load='hips', near=None, z=0.0):
    return pose2((0.0, y + 0.02, 0.87 + z), 2, (0.11, y, 0.062 + z), None, pole=knees(6), foot=[0.08, -1, -0.09], load=load, near=near)


LUNGE_RUHIG = 'Oberkörper aufrecht, vorderes Knie über dem Fußgelenk, hinteres Knie berührt den Boden nicht.'
LUNGE_BODEN = 'Vorderer Fuß ganz am Boden, hinterer Fuß auf dem Fußballen; nichts sinkt in den Boden.'
LU_CAM = {'cam': [2.7, -2.9, 1.6], 'target': [0, 0.0, 0.6], 'lens': 40}


def lunges_fwd(mid, load, start, hold='none', props=None, lean=6, cam=LU_CAM):
    """Ausfallschritt nach vorn im Wechsel: links vor, zurück in den Stand, rechts vor."""
    a = stand_at(0.0, load)
    b = lunge(1, load, off=-LU_B + 0.0, lean=lean, near=a)
    c = lunge(1, load, off=-LU_B, lean=lean, mirror=True, near=a)
    mv(mid, {'A': a, 'B': b, 'C': c}, ROOT0, cam=cam, hold=hold, props=props,
       seq=[['A', 'B', 20], ['B', 'B', 4], ['B', 'A', 18], ['A', 'A', 4], ['A', 'C', 20], ['C', 'C', 4], ['C', 'A', 18], ['A', 'A', 4]],
       spec=(start, {'A': 'Aufrecht stehend, Füße hüftbreit.', 'B': 'Großer Schritt mit links nach vorn, unten: beide Knie etwa 90 Grad, hinteres Knie knapp über dem Boden.',
                     'C': 'Gleiches mit dem rechten Bein vorn.'}, LUNGE_RUHIG + ' Über das vordere Bein zurück in den Stand drücken.', LUNGE_BODEN))


def lunges_back(mid, load, start, hold='none', props=None, lean=6, cam=LU_CAM, one=False):
    """Ausfallschritt nach hinten: das vordere Bein bleibt stehen, das andere tritt zurück."""
    a = stand_at(0.0, load)
    b = lunge(1, load, off=-LU_F, lean=lean, near=a)
    if one:
        mv(mid, {'A': a, 'B': b}, ROOT0, cam=cam, hold=hold, props=props, seq=[['A', 'B', 22], ['B', 'B', 4], ['B', 'A', 20], ['A', 'A', 6]],
           spec=(start, {'A': 'Aufrecht stehend.', 'B': 'Rechter Fuß großer Schritt zurück, unten: beide Knie etwa 90 Grad.'},
                 LUNGE_RUHIG + ' Über die vordere Ferse zurück in den Stand.', LUNGE_BODEN))
        return
    c = lunge(1, load, off=-LU_F, lean=lean, mirror=True, near=a)
    mv(mid, {'A': a, 'B': b, 'C': c}, ROOT0, cam=cam, hold=hold, props=props,
       seq=[['A', 'B', 20], ['B', 'B', 4], ['B', 'A', 18], ['A', 'A', 4], ['A', 'C', 20], ['C', 'C', 4], ['C', 'A', 18], ['A', 'A', 4]],
       spec=(start, {'A': 'Aufrecht stehend, Füße hüftbreit.', 'B': 'Rechter Fuß großer Schritt zurück, unten: beide Knie etwa 90 Grad, hinteres Knie knapp über dem Boden.',
                     'C': 'Gleiches, linker Fuß tritt zurück.'}, LUNGE_RUHIG + ' Über die vordere Ferse zurück in den Stand.', LUNGE_BODEN))


lunges_fwd('m-lunge-bw', 'hips', 'Aufrecht stehend, Hände an den Hüften.')
lunges_fwd('m-lunge-db', 'hang', 'Aufrecht stehend, je eine Kurzhantel seitlich in den Händen.', hold='both')
lunges_fwd('m-lunge-bar', 'back', 'Aufrecht stehend, Langhantel auf dem oberen Rücken.', hold='both')
lunges_back('m-reverse-lunge-bw', 'hips', 'Aufrecht stehend, Hände an den Hüften.')
lunges_back('m-reverse-lunge-db', 'hang', 'Aufrecht stehend, je eine Kurzhantel seitlich in den Händen.', hold='both')
lunges_back('m-reverse-lunge-bar', 'back', 'Hüftbreit stehend, Langhantel auf dem oberen Rücken, Brust hoch.', hold='both')


# Ausfallschritte im Gehen: Schritt nach vorn, unten, das hintere Bein kommt nach vorn in den Stand
def walking(mid, load, start, hold='none'):
    a = stand_at(0.45, load)
    b = lunge(1, load, off=-LU_B + 0.45, near=a)
    c = stand_at(-0.45 + 0.0, load, near=a)
    mv(mid, {'A': a, 'B': b, 'C': c}, ROOT0, cam=dict(LU_CAM, target=[0, 0.0, 0.6]), hold=hold,
       seq=[['A', 'B', 22], ['B', 'B', 4], ['B', 'C', 22], ['C', 'C', 6]],
       spec=(start, {'A': 'Aufrecht stehend, Füße schulterbreit.', 'B': 'Großer Schritt mit links nach vorn, unten: beide Knie etwa 90 Grad, hinteres Knie knapp über dem Boden.',
                     'C': 'Über das vordere Bein aufgerichtet, der hintere Fuß kommt nach vorn neben den vorderen; der nächste Schritt folgt mit dem anderen Bein.'},
             LUNGE_RUHIG + ' Die Schritte gehen ohne Halt im Wechsel weiter nach vorn.', LUNGE_BODEN))


walking('m-walking-lunge-bw', 'hips', 'Aufrecht stehend, Hände an den Hüften.')
walking('m-walking-lunge-db', 'hang', 'Aufrecht stehend, je eine Kurzhantel seitlich in den Händen.', hold='both')
walking('m-walking-lunge-bar', 'back', 'Aufrecht stehend, Langhantel auf dem oberen Rücken.', hold='both')


# Split Squat: Schrittstellung bleibt, nur auf und ab
def split(mid, load, start, hold='none', props=None, rear=None, txt=None, extra=None, cam=LU_CAM, boden=LUNGE_BODEN, lean=6):
    kw = rear or {}
    a = lunge(0, load, lean=lean, **kw)
    b = lunge(1, load, lean=lean, near=a, **kw)
    mv(mid, {'A': a, 'B': b}, ROOT0, cam=cam, hold=hold, props=props, extra=extra,
       seq=[['A', 'B', 24], ['B', 'B', 4], ['B', 'A', 20], ['A', 'A', 6]],
       spec=(start, txt or {'A': 'Oben in der Schrittstellung, linkes Bein vorn, Knie leicht gebeugt.',
                            'B': 'Senkrecht abgesenkt, vorderer Oberschenkel waagrecht, hinteres Knie knapp über dem Boden.'},
             LUNGE_RUHIG + ' Die Füße bleiben stehen; nach dem Satz Bein wechseln.', boden))


split('m-split-squat-smith', 'back', 'An der Multipresse, Stange auf dem oberen Rücken, linker Fuß vorn, rechter hinten.', hold='both',
      props=SMITH, extra={'equip': SMITH_EQ})

# Bulgarische Kniebeuge: hinterer Fuß mit dem Rist auf einer Bank
BULG = dict(front_y=-0.46, back_y=0.5, back_z=0.56, back_foot=[0, 0.85, -0.5])
BENCH_R = [box([0, 0.78, 0.2], [0.16, 0.42, 0.02], '#33405A')] + [box([0, y, 0.1], [0.05, 0.05, 0.1], DARK) for y in (0.45, 1.1)]
BULG_TXT = {'A': 'Oben: linker Fuß vorn, rechter Fußrist hinten auf der Bank, Oberkörper aufrecht.',
            'B': 'Abgesenkt, bis der vordere Oberschenkel waagrecht ist und das hintere Knie Richtung Boden zeigt.'}
BULG_BODEN = 'Vorderer Fuß ganz am Boden, hinterer Fuß liegt auf der Bank.'
split('m-bulgarian-db', 'hang', 'Rechter Fuß hinten auf einer Bank, linker Fuß einen großen Schritt vorn, je eine Kurzhantel seitlich.',
      hold='both', props=BENCH_R, rear=BULG, txt=BULG_TXT, boden=BULG_BODEN)
split('m-bulgarian-smith', 'back', 'Unter der Stange der Multipresse, Bank etwa 70 cm dahinter; linker Fuß vorn unter der Stange, rechter Fußrist auf der Bank.',
      hold='both', props=SMITH + BENCH_R, rear=BULG, txt=BULG_TXT, boden=BULG_BODEN, extra={'equip': SMITH_EQ})
SUSP = dict(front_y=-0.46, back_y=0.52, back_z=0.5, back_foot=[0, 0.85, -0.5])
split('m-split-squat-suspended', 'hips', 'Mit dem Rücken zum Schlingentrainer, rechter Fuß hinten in der Schlaufe (etwa 50 bis 70 cm über dem Boden), linker Fuß vorn.',
      props=[{'t': 'line', 'from': [-0.11, 0.95, 2.4], 'to': {'at': 'footR', 'off': [0, 0.0, 0.0]}, 'r': 0.012},
             box([-0.11, 0.95, 2.43], [0.2, 0.04, 0.03], DARK)],
      rear=SUSP, txt={'A': 'Oben: linker Fuß vorn, rechter Fuß hängt hinten in der Schlaufe, Knie leicht gebeugt.',
                      'B': 'Abgesenkt, bis der vordere Oberschenkel waagrecht ist; die Schlaufe schwingt mit nach hinten.'},
      boden='Vorderer Fuß ganz am Boden, hinterer Fuß in der Schlaufe.')

# Einseitige Ausfallschritte ohne Pause (Schrittstellung, Hände an den Hüften): wie Split Squat, gleichmäßiges Tempo
a = lunge(0, 'hips'); b = lunge(1, 'hips', near=a)
mv('m-split-squat-pulse', {'A': a, 'B': b}, ROOT0, cam=LU_CAM, seq=[['A', 'B', 18], ['B', 'A', 18]],
   spec=('In Schrittstellung, linkes Bein vorn, Hände an den Hüften.', {'A': 'Oben in der Schrittstellung.', 'B': 'Unten, hinteres Knie fast am Boden.'},
         'Ohne Pause gleichmäßig auf und ab; nach dem Satz Bein wechseln.', LUNGE_BODEN))

# Erhöhter Ausfallschritt rückwärts: auf einer niedrigen Plattform stehen, rückwärts auf den Boden treten, Knie berührt den Boden
PLAT = [box([0, -0.05, 0.075], [0.3, 0.3, 0.075], '#33405A')]
a = stand_at(-0.05, 'back', z=0.15)
b = lunge(1.12, 'back', off=-LU_F - 0.05, front_z=0.212, back_y=0.6, near=a)
mv('m-elevated-back-lunge', {'A': a, 'B': b}, ROOT0, cam=LU_CAM, hold='both', props=PLAT,
   seq=[['A', 'B', 24], ['B', 'B', 10], ['B', 'A', 22], ['A', 'A', 6]],
   spec=('Langhantel auf dem oberen Rücken, mit beiden Füßen auf einer niedrigen Plattform stehen.',
         {'A': 'Aufrecht auf der Plattform.', 'B': 'Rechter Fuß tritt nach hinten auf den Boden, tief abgesenkt bis das hintere Knie den Boden berührt; kurz halten.'},
         'Oberkörper aufrecht; ganz zurück auf die Plattform, dann Bein wechseln.', 'Vorderer Fuß auf der Plattform, hinterer Fußballen und Knie tippen auf den Boden.'))

# Einbeiniger Ausfallschritt mit Kettlebell vor der Brust
a = stand_at(0.0, 'goblet')
b = lunge(1, 'goblet', off=-LU_B, near=a)
mv('m-lunge-kb-goblet', {'A': a, 'B': b}, ROOT0, cam=LU_CAM, hold='both', extra={'axis': 'z'},
   seq=[['A', 'B', 22], ['B', 'B', 4], ['B', 'A', 20], ['A', 'A', 6]],
   spec=('Mit geschlossenen Füßen stehen, die Kettlebell mit beiden Händen vor der Brust.',
         {'A': 'Aufrecht stehend.', 'B': 'Schritt mit links nach vorn, abgesenkt bis beide Knie etwa 90 Grad gebeugt sind.'},
         LUNGE_RUHIG + ' Über das vordere Bein zurück in den Stand.', LUNGE_BODEN))


# Ausfallschritt mit Durchreichen: Kettlebell unter dem vorderen Bein von rechts nach links reichen
def pass_hands(p, an, near):
    H = fk(p, an)
    k = H['shinL'][0]
    q = hands_w(p, an, [k[0] - 0.03, k[1] + 0.12, k[2] - 0.2], (-0.3, 0.2, 0.5), sides='R', near=near)
    return hands_w(q, an, [k[0] + 0.12, k[1] + 0.1, k[2] - 0.18], (0.5, 0.2, 0.3), sides='L', near=near)


a = stand_at(0.0, lambda p, an, n: hang(p, an))
b = lunge(1, pass_hands, off=-LU_B, lean=14, near=a)
mv('m-lunge-pass-through', {'A': a, 'B': b}, ROOT0, cam=LU_CAM, hold='R',
   seq=[['A', 'B', 22], ['B', 'B', 6], ['B', 'A', 20], ['A', 'A', 6]],
   spec=('Aufrecht stehend, Kettlebell in der rechten Hand.',
         {'A': 'Aufrecht stehend.', 'B': 'Schritt mit links nach vorn, unten; die Kettlebell wird unter dem vorderen Oberschenkel an die linke Hand übergeben.'},
         LUNGE_RUHIG + ' Danach mit dem rechten Bein vor und zurück reichen.', LUNGE_BODEN))


# Seitlicher Ausfallschritt: linker Fuß tritt weit zur Seite, Hüfte nach hinten, rechtes Bein gestreckt
def lateral(k, load='hips', near=None, slide=False):
    if k == 'A':
        return stand_at(0.0, load, near=near)
    p, an = body((-0.02, 0.16, 0.56), 32) if slide else body((0.42, 0.14, 0.52), 30)
    l, f = stance(0.75, 12)
    p = feet(p, an, (0.75, 0.0), r=(-0.11, 0.0, 0.062), pole=knees(12), foot=f, footr=[-0.1, -1, -0.09])
    p = carry(load)(p, an, near=near) if isinstance(load, str) else load(p, an, near)
    return dict(p, **_shift(an))


SIDE_CAM = {'cam': [0.9, -3.6, 1.3], 'target': [0.3, 0, 0.6], 'lens': 42}
a = lateral('A')
mv('m-lateral-lunge', {'A': a, 'B': lateral('B', near=a)}, ROOT0, cam=SIDE_CAM, seq=[['A', 'B', 22], ['B', 'B', 4], ['B', 'A', 20], ['A', 'A', 6]],
   spec=('Aufrecht stehend, Füße hüftbreit, Hände an den Hüften.', {'A': 'Aufrecht stehend.', 'B': 'Weiter Schritt mit links zur Seite, Hüfte nach hinten, linkes Knie gebeugt, rechtes Bein gestreckt.'},
         'Brust aufrecht, beide Füße flach am Boden; zurück in den Stand drücken und Seite wechseln.'))
a = lateral('A', 'goblet')
mv('m-lateral-lunge-slide', {'A': a, 'B': lateral('B', 'goblet', near=a, slide=True)}, ROOT0, cam=SIDE_CAM, hold='both', extra={'axis': 'z'},
   props=[{'t': 'line', 'from': {'at': 'footL', 'off': [-0.08, 0.04, -0.055]}, 'to': {'at': 'footL', 'off': [0.1, 0.04, -0.055]}, 'r': 0.05}],
   seq=[['A', 'B', 26], ['B', 'B', 4], ['B', 'A', 26], ['A', 'A', 6]],
   spec=('Hüftbreit stehend, Kettlebell eng vor der Brust, linker Fuß auf einer Gleitscheibe.',
         {'A': 'Aufrecht stehend.', 'B': 'Linker Fuß langsam zur Seite geglitten, rechtes Knie gebeugt und Hüfte nach hinten; linkes Bein gestreckt.'},
         'Oberkörper aufrecht; den Fuß wieder heranziehen.', 'Beide Füße bleiben am Boden.'))


# ---------- Step-ups ----------
SB_TOP, SB_Y = 0.45, -0.5          # Box: Oberkante, Mitte in y (Vorderkante zur Person bei y −0,25)
STEP_BOX = [box([0, SB_Y, SB_TOP / 2], [0.3, 0.25, SB_TOP / 2], '#33405A')]


def step_on(load, near=None, knee_up=False, lean=18):
    """Linker Fuß auf der Box, rechter noch am Boden (Gewicht nach vorn)."""
    p, an = body((0.0, -0.12, 0.9), lean)
    p = feet(p, an, (0.11, SB_Y + 0.06, SB_TOP + 0.062), r=(-0.11, 0.12, 0.062), pole=(0.1, -1, 0.2), foot=[0.08, -1, -0.09],
             footr=[-0.05, -1, -0.3])
    p = carry(load)(p, an, near=near) if isinstance(load, str) else load(p, an, near)
    return dict(p, **_shift(an))


def on_box(load, near=None, knee_up=False):
    if not knee_up:
        return stand_at(SB_Y + 0.06, load, near=near, z=SB_TOP)
    p, an = body((0.0, SB_Y + 0.08, 0.87 + SB_TOP), 4)
    p.update(stand_on(p, an, 'L', [0.11, SB_Y + 0.06, SB_TOP + 0.062], knees(6), foot=[0.08, -1, -0.09]))
    p['thighR'] = point('thighR', [0, -1, 0.05])
    p['shinR'] = point('shinR', [0, 0.05, -1])
    p['footR'] = point('footR', [0, -1, -0.3])
    p = carry(load)(p, an, near=near) if isinstance(load, str) else load(p, an, near)
    return dict(p, **_shift(an))


def step_up(mid, load, start, hold='none', knee_up=False):
    a = stand_at(0.1, load)
    b = step_on(load, near=a)
    c = on_box(load, near=a, knee_up=knee_up)
    mv(mid, {'A': a, 'B': b, 'C': c}, ROOT0, cam=LU_CAM, hold=hold, props=STEP_BOX,
       seq=[['A', 'B', 18], ['B', 'C', 20], ['C', 'C', 8], ['C', 'B', 18], ['B', 'A', 16], ['A', 'A', 4]],
       spec=(start, {'A': 'Aufrecht vor der Box.', 'B': 'Linker Fuß ganz auf der Box, Oberkörper leicht nach vorn.',
                     'C': ('Über das linke Bein ganz aufgerichtet, das rechte Knie hoch bis über Hüfthöhe gezogen.' if knee_up else
                           'Über das linke Bein ganz aufgerichtet, der rechte Fuß steht daneben auf der Box.')},
             'Hoch drückt nur das Bein auf der Box; kontrolliert rückwärts hinuntersteigen, danach Bein wechseln.',
             'Füße stehen ganz auf der Box bzw. am Boden; nichts sinkt in Box oder Boden.'))


step_up('m-step-up-db', 'hang', 'Vor einer Box oder Bank stehen, je eine Kurzhantel seitlich in den Händen.', hold='both')
step_up('m-step-up-bar', 'back', 'Vor einer Box stehen, Langhantel auf dem oberen Rücken.', hold='both')
step_up('m-step-up-knee', 'front_reach', 'Vor einer Box oder Bank stehen, Füße geschlossen.', knee_up=True)

# Box Step-over: hinauf, oben ganz aufrichten, auf der anderen Seite hinunter
a = stand_at(0.1, 'hips')
b = step_on('hips', near=a)
c = on_box('hips', near=a)
d = stand_at(SB_Y - 0.6, 'hips', near=a)
mv('m-box-step-over', {'A': a, 'B': b, 'C': c, 'D': d}, ROOT0, cam=dict(LU_CAM, target=[0, -0.4, 0.6]), props=STEP_BOX,
   seq=[['A', 'B', 18], ['B', 'C', 20], ['C', 'C', 4], ['C', 'D', 24], ['D', 'D', 8]],
   spec=('Vor einer Box stehen, Hände an den Hüften.', {'A': 'Vor der Box.', 'B': 'Linker Fuß auf der Box.', 'C': 'Oben mit beiden Füßen auf der Box.',
                                                        'D': 'Auf der anderen Seite hinuntergestiegen, aufrecht hinter der Box.'},
         'Danach umdrehen und in die Gegenrichtung steigen.', 'Füße stehen ganz auf der Box bzw. am Boden.'))


# ---------- Pistol Squat ----------
def pistol(deep, load, near=None):
    if deep:
        p, an = body((0.0, 0.18, 0.33), 40, head=20)
    else:
        p, an = body((0.0, 0.02, 0.86), 4)
    p.update(stand_on(p, an, 'L', [0.06, 0.0, 0.062], knees(6), foot=[0.06, -1, -0.09]))
    p = legs_dir(p, [-0.03, -1, 0.06] if deep else [-0.03, -0.6, -0.8], foot=[0, -0.3, 1], sides='R')
    p = carry(load)(p, an, near=near) if isinstance(load, str) else load(p, an, near)
    return dict(p, **_shift(an))


def pistol_mv(mid, load, start, hold='none', props=None, extra=None):
    a = pistol(False, load)
    mv(mid, {'A': a, 'B': pistol(True, load, near=a)}, ROOT0, cam=dict(LU_CAM, target=[0, -0.2, 0.55]), hold=hold, props=props, extra=extra,
       seq=[['A', 'B', 26], ['B', 'B', 12], ['B', 'A', 22], ['A', 'A', 6]],
       spec=(start, {'A': 'Auf dem linken Bein stehend, das rechte Bein gestreckt nach vorn vom Boden gehoben.',
                     'B': 'Auf dem Standbein so tief wie möglich in die Hocke, rechtes Bein gestreckt waagrecht nach vorn; kurz halten.'},
             'Das freie Bein berührt den Boden nicht; über die Ferse des Standbeins zurück nach oben drücken.',
             'Standfuß ganz am Boden; nichts sinkt in den Boden.'))


pistol_mv('m-pistol-bw', 'front_reach', 'Einbeinig stehen, Arme zum Gleichgewicht nach vorn.')
pistol_mv('m-pistol-kb', 'horns', 'Einbeinig stehen, Kettlebell mit beiden Händen an den Hörnern vor der Brust.', hold='both', extra={'axis': 'z'})
pistol_mv('m-pistol-smith', 'back', 'Unter der Stange der Multipresse, Stange auf dem oberen Rücken; Standfuß etwa 30 cm vor der Stange, das andere Bein nach vorn gehoben.',
          hold='both', props=SMITH, extra={'equip': SMITH_EQ})


# ---------- Wadenheben ----------
FOOT_L = 0.173      # Sprunggelenk bis Fußballen
BALL_Y = -0.15      # Fußballen (vom Sprunggelenk im flachen Stand aus) in y


def _unit(v):
    n = math.sqrt(sum(x * x for x in v))
    return [x / n for x in v]


CALF_DZ = {'low': 0.03, 'flat': 0.057, 'high': 0.018, 'mid': 0.04}   # Ballen über der Auflage je Stellung (gemessen)
CALF_DIR = {'low': [0, -1, 0.38], 'flat': [0, -1, -0.09], 'high': [0, -0.55, -0.84], 'mid': [0, -0.8, -0.6]}


def calf(level, h=0.0, load='hips', x=0.12, near=None, one=False, lean=2, knee=0.83, by=BALL_Y, hand_wall=False, recline=0):
    """Stand auf den Fußballen (Ballen bei Höhe h, z. B. Stufe); level low (Fersen unter der Stufe), flat, high
    (auf den Zehenspitzen). one: nur linkes Bein, rechter Fuß hinter dem Standbein eingehakt."""
    d = _unit(CALF_DIR[level])
    ball = [x, by, h + CALF_DZ[level]]
    ank = [ball[i] - FOOT_L * d[i] for i in range(3)]
    r = math.radians(recline)
    p, an = body((0.0, ank[1] + 0.02 + knee * math.sin(r), ank[2] + knee * math.cos(r)), lean - recline)
    p.update(stand_on(p, an, 'L', ank, (0.1, -1, 0), foot=d))
    if one:
        p.update(stand_on(p, an, 'R', [-0.02, ank[1] + 0.2, ank[2] + 0.22], (0, -1, -0.3), foot=[0, -0.5, -0.8]))
    else:
        p.update(stand_on(p, an, 'R', [-ank[0], ank[1], ank[2]], (-0.1, -1, 0), foot=d))
    p = carry(load)(p, an, near=near) if isinstance(load, str) else load(p, an, near)
    if hand_wall:
        sl, _ = shoulders(p, an)
        p = hands_w(p, an, [0.54, sl[1] - 0.1, sl[2] - 0.05], (0.3, 0.6, -0.3), sides='R', near=near)
    return dict(p, **_shift(an))


STEP_EDGE = -0.06
CALF_STEP = [box([0, STEP_EDGE - 0.17, 0.06], [0.3, 0.17, 0.06], '#33405A')]
WALL_L = [box([-0.62, -0.1, 1.1], [0.06, 0.6, 1.1], '#2A3142')]
CALF_RUHIG = 'Knie bleiben gestreckt (nicht durchgedrückt), nur die Sprunggelenke bewegen sich; oben kurz halten.'
CALF_SEQ = [['A', 'B', 18], ['B', 'B', 10], ['B', 'A', 24], ['A', 'A', 6]]


def calf_mv(mid, start, txt, load='hips', h=0.12, props=None, hold='none', one=False, extra=None, step=True, cam=None, low='low',
            hand_wall=False, ruhig=CALF_RUHIG, boden=None, knee=0.83, lean=2, ground='clamp', seq=None):
    a = calf(low if step else 'flat', h if step else 0.0, load, one=one, hand_wall=hand_wall, knee=knee, lean=lean)
    b = calf('high', h if step else 0.0, load, one=one, near=a, hand_wall=hand_wall, knee=knee, lean=lean)
    mv(mid, {'A': a, 'B': b}, ROOT0, cam=cam or {'cam': [2.6, -2.4, 1.0], 'target': [0, 0, 0.55], 'lens': 40}, hold=hold,
       props=(CALF_STEP if step else []) + (props or []), extra=extra, seq=seq or CALF_SEQ, ground=ground,
       spec=(start, txt, ruhig, boden or ('Fußballen auf der Stufe, die Fersen hängen frei; nichts sinkt in die Stufe.' if step else
                                          'Fußballen bleiben am Boden.')))


STEP_TXT = {'A': 'Fersen langsam unter die Stufenkante abgesenkt, Waden gedehnt.', 'B': 'So hoch wie möglich auf die Zehenspitzen gedrückt.'}
FLOOR_TXT = {'A': 'Aufrecht, Füße flach am Boden.', 'B': 'So hoch wie möglich auf die Fußballen gedrückt.'}
calf_mv('m-calf-step-bw', 'Mit den Fußballen auf einer Stufe stehen, die Fersen hängen frei, eine Hand an der Wand.', STEP_TXT,
        load='hips', hand_wall=True, props=WALL_L)
calf_mv('m-calf-step-one', 'Auf dem linken Fußballen auf einer Stufe stehen, Ferse frei, rechte Hand an der Wand, der rechte Fuß hinter dem Standbein eingehakt.',
        STEP_TXT, load='hips', hand_wall=True, one=True, props=WALL_L)
calf_mv('m-calf-step-one-hold', 'Auf dem linken Fußballen auf einer Stufe stehen, Ferse frei, rechte Hand an der Wand, der rechte Fuß angehoben.',
        {'A': 'Ferse langsam unter die Stufenkante abgesenkt.', 'B': 'So hoch wie möglich auf die Zehenspitze gedrückt und etwa 3 Sekunden gehalten.'},
        load='hips', hand_wall=True, one=True, props=WALL_L, seq=[['A', 'B', 18], ['B', 'B', 72], ['B', 'A', 30], ['A', 'A', 6]])
calf_mv('m-calf-step-db', 'Mit den Fußballen auf einer Stufe stehen, je eine Kurzhantel seitlich in den Händen, Fersen frei.', STEP_TXT,
        load='hang', hold='both')
calf_mv('m-calf-floor', 'Hüftbreit aufrecht stehen, Hände an den Hüften.', FLOOR_TXT, step=False)
calf_mv('m-calf-bar', 'Langhantel auf dem oberen Rücken, schulterbreit stehen, Zehen leicht nach außen, Knie leicht gebeugt.', FLOOR_TXT,
        load='back', hold='both', step=False)
calf_mv('m-calf-smith', 'An der Multipresse, Stange auf dem oberen Rücken, die Fußballen auf einem Block unter der Stange, Fersen frei.', STEP_TXT,
        load='back', hold='both', props=SMITH, extra={'equip': SMITH_EQ})
CALF_BAND = [{'t': 'line', 'from': {'at': 'foot' + s, 'off': [0, -0.1, -0.05]}, 'to': 'hand' + s, 'band': True, 'r': 0.009} for s in 'LR']
calf_mv('m-calf-bands', 'Mit den Fußballen auf einem Widerstandsband stehen, die Griffe seitlich auf Schulterhöhe, Handflächen nach vorn, Ellbogen seitlich.',
        FLOOR_TXT, load='db_sh', step=False, props=CALF_BAND)

# Wadenmaschine stehend: Schultern unter den Polstern, Fußballen am Rand der Plattform
CALF_PADS = [{'t': 'line', 'from': {'at': 'clav' + s, 'off': [0, 0.08, 0.08]}, 'to': {'at': 'clav' + s, 'off': [0, -0.14, 0.08]}, 'r': 0.045,
              'color': '#33405A'} for s in 'LR'] + [box([sx * 0.42, 0.22, 1.1], [0.04, 0.04, 1.1], DARK) for sx in (-1, 1)]
calf_mv('m-calf-machine', 'An der Wadenmaschine, Schultern unter den Polstern, Fußballen am Rand der Plattform, Knie gestreckt.', STEP_TXT,
        load=lambda p, an, n: arms_c(p, an, (0.05, 0.12, 0.2), (-0.3, -1, 0.6), near=n), props=CALF_PADS)

# Wadenheben auf dem Griff einer Kurzhantel (rollt), mit einer Hand festhalten
DB_FLOOR = [{'t': 'line', 'from': [0.3, BALL_Y + 0.02, 0.04], 'to': [-0.3, BALL_Y + 0.02, 0.04], 'r': 0.018}] + [
    {'t': 'line', 'from': [sx * 0.3, BALL_Y + 0.02, 0.1], 'to': [sx * 0.36, BALL_Y + 0.02, 0.1], 'r': 0.1} for sx in (-1, 1)]
calf_mv('m-calf-on-db', 'An einem festen Gegenstand festhalten und mit den Fußballen auf dem Griff einer Kurzhantel mit runden Scheiben stehen.',
        {'A': 'Fuß leicht nach vorn gerollt, Ferse tief, Wade gedehnt.', 'B': 'Über den Griff gerollt, ganz auf den Zehenspitzen.'},
        load='hips', hand_wall=True, h=0.058, props=WALL_L + DB_FLOOR, boden='Fußballen auf dem Griff der Hantel.')

# Wippen: erst auf die Zehen, dann zurück auf die Fersen und die Zehen anheben
def calf_toes_up(h=0.0, load='back', near=None, edge=None):
    """Auf den Fersen, Zehen angehoben."""
    p, an = body((0.0, 0.02, 0.042 + h + 0.82), 2)
    d = [0, -0.8, 0.55]
    p = feet(p, an, (0.12, 0.0, 0.042 + h), pole=(0.1, -1, 0), foot=d)
    p = carry(load)(p, an, near=near) if isinstance(load, str) else load(p, an, near)
    return dict(p, **_shift(an))


a = calf('flat', 0.0, 'back')
mv('m-calf-rocking', {'A': a, 'B': calf('high', 0.0, 'back', near=a), 'C': calf_toes_up(near=a)}, ROOT0, hold='both',
   cam={'cam': [2.6, -2.4, 1.0], 'target': [0, 0, 0.55], 'lens': 40},
   seq=[['A', 'B', 16], ['B', 'B', 6], ['B', 'A', 14], ['A', 'C', 14], ['C', 'C', 6], ['C', 'A', 14]],
   spec=('Langhantel auf dem oberen Rücken, schulterbreit stehen, Knie leicht gebeugt.',
         {'A': 'Füße flach.', 'B': 'Fersen so hoch wie möglich angehoben.', 'C': 'Zurück und weiter auf die Fersen gewippt, die Zehen angehoben.'},
         'Knie bleiben unverändert; der Körper wippt nur über die Sprunggelenke.', 'Fußballen bzw. Fersen bleiben am Boden.'))


# Umgekehrtes Wadenheben an der Multipresse: Fersen auf der Plattform, Fußballen frei, Zehen anheben
def rev_calf(up, near=None):
    p, an = body((0.0, 0.03, 0.165 + 0.82), 2)
    p = feet(p, an, (0.12, 0.0, 0.165), pole=(0.1, -1, 0), foot=[0, -0.8, 0.6] if up else [0, -0.75, -0.66])
    p = carry('back')(p, an, near=near)
    return dict(p, **_shift(an))


a = rev_calf(False)
mv('m-calf-smith-reverse', {'A': a, 'B': rev_calf(True, near=a)}, ROOT0, hold='both', ground='none',
   cam={'cam': [2.6, -2.4, 1.0], 'target': [0, 0, 0.6], 'lens': 40},
   props=SMITH + [box([0, 0.06, 0.06], [0.3, 0.1, 0.06], '#33405A')], extra={'equip': SMITH_EQ}, seq=CALF_SEQ,
   spec=('An der Multipresse, Stange auf dem oberen Rücken; die Fersen stehen auf einer Plattform, die Fußballen ragen vorn darüber hinaus.',
         {'A': 'Zehen hängen nach unten.', 'B': 'Fußballen und Zehen so hoch wie möglich angehoben.'},
         'Knie bleiben unverändert; die Stange dient nur dem Gleichgewicht.', 'Fersen bleiben auf der Plattform.'))


# Wadenmaschine mit Schulterzucken: Schultern zu den Ohren heben
def _shrug(level):
    q = calf('flat', 0.12, lambda p, an, n: hang(p, an, x=0.2))
    return merge(q, side('clav', [0, -24])) if level else q


mv('m-calf-machine-shrug', {'A': _shrug(0), 'B': _shrug(1)}, ROOT0, props=CALF_STEP + CALF_PADS,
   cam={'cam': [2.6, -2.4, 1.3], 'target': [0, 0, 0.9], 'lens': 40}, seq=CALF_SEQ,
   spec=('In der Wadenmaschine, die Schulterpolster liegen auf den Schultern, Oberkörper gerade, Arme hängen seitlich.',
         {'A': 'Schultern unten.', 'B': 'Schultern so hoch wie möglich zu den Ohren gezogen; eine Sekunde gehalten.'},
         'Arme bleiben gestreckt, Beine unbewegt.', 'Füße stehen auf der Plattform.'))

# Hackenschmidt-Maschine: Rücken am Polster (zurückgelehnt), Fußballen am Rand der Plattform
HACK_CALF = [{'t': 'line', 'from': {'at': 'root', 'off': [0, 0.14, 0]}, 'to': {'at': 'neck', 'off': [0, 0.14, 0]}, 'r': 0.14, 'color': '#33405A'}] + CALF_PADS[:2]
a = calf('low', 0.12, lambda p, an, n: arms_c(p, an, (0.05, 0.12, 0.2), (-0.3, -1, 0.6), near=n), recline=24)
b = calf('high', 0.12, lambda p, an, n: arms_c(p, an, (0.05, 0.12, 0.2), (-0.3, -1, 0.6), near=n), recline=24, near=a)
_H = fk(a, ROOT0); _h0, _n0 = _H['thighL'][0], _H['neck'][0]
_r = math.radians(24)
HACK_CALF = [box([0, (_h0[1] + _n0[1]) / 2 + 0.16 * math.cos(_r) + 0.02, (_h0[2] + _n0[2]) / 2 + 0.05 - 0.16 * math.sin(_r)], [0.22, 0.05, 0.55],
                 '#33405A', rot=-24)] + CALF_PADS[:2]
mv('m-calf-hack', {'A': a, 'B': b}, ROOT0, props=CALF_STEP + HACK_CALF, seq=CALF_SEQ, ground='none',
   cam={'cam': [3.0, -2.2, 1.3], 'target': [0, 0.1, 0.7], 'lens': 42},
   spec=('In der Hackenschmidt-Maschine, Rücken fest am Polster, Schultern unter den Polstern, Fußballen am Rand der Plattform, Fersen frei, Knie gestreckt.',
         STEP_TXT, CALF_RUHIG, 'Fußballen auf der Plattform; das Polster gleitet mit.'))

# Donkey-Wadenheben: vorgebeugt, Polster auf dem unteren Rücken, Hände an den Griffen
def donkey_hands(p, an, n):
    sl, sr = shoulders(p, an)
    return hands_w(p, an, [0.22, sl[1] - 0.1, sl[2] - 0.32], (0.3, 0.5, -0.2), near=n)


DONKEY = [{'t': 'line', 'from': {'at': 'root', 'off': [0.25, 0.0, 0.1]}, 'to': {'at': 'root', 'off': [-0.25, 0.0, 0.1]}, 'r': 0.06, 'color': '#33405A'}]
a = calf('low', 0.12, donkey_hands, lean=88)
b = calf('high', 0.12, donkey_hands, lean=88, near=a)
DH = fk(a, ROOT0)
mv('m-calf-donkey', {'A': a, 'B': b}, ROOT0, props=CALF_STEP + DONKEY + [box([sx * 0.22, -0.75, 0.33], [0.03, 0.03, 0.33], DARK) for sx in (-1, 1)],
   seq=CALF_SEQ, cam={'cam': [3.0, -2.0, 1.4], 'target': [0, -0.2, 0.7], 'lens': 42},
   spec=('In der Donkey-Wadenmaschine: Oberkörper waagrecht vorgebeugt, das Polster liegt auf dem unteren Rücken, Hände an den Griffen, Fußballen auf dem Block, Fersen frei.',
         STEP_TXT, 'Knie bleiben gestreckt, nur die Sprunggelenke bewegen sich.', 'Fußballen auf dem Block.'))


# ---------- Wadenheben sitzend ----------
def calf_seated(level, h=0.0, hands=None, near=None, one=False):
    d = _unit(CALF_DIR[level])
    ball = [0.12, -0.52, h + CALF_DZ[level]]
    ank = [ball[i] - FOOT_L * d[i] for i in range(3)]
    p, an = body((0.0, 0.08, 0.53), 4)
    p.update(stand_on(p, an, 'L', ank, (0.1, -1, 0.6), foot=d))
    if one:
        dd = _unit(CALF_DIR['flat'])
        b2 = [-0.12, -0.52, h + CALF_DZ['flat']]
        p.update(stand_on(p, an, 'R', [b2[i] - FOOT_L * dd[i] for i in range(3)], (-0.1, -1, 0.6), foot=dd))
    else:
        p.update(stand_on(p, an, 'R', [-ank[0], ank[1], ank[2]], (-0.1, -1, 0.6), foot=d))
    if hands:
        H = fk(p, an)
        kl, kr = H['shinL'][0], H['shinR'][0]
        p = hands_w(p, an, [kl[0] + 0.02, kl[1] + 0.12, kl[2] + 0.08], (0.5, 0.3, -0.2), tr=[kr[0] - 0.02, kr[1] + 0.12, kr[2] + 0.08],
                    sides=hands, near=near)
    else:
        p = hands_w(p, an, [0.26, 0.12, 0.47], (0.5, 0.3, 0.2), hand=[0, -0.2, -1], near=near)
    return dict(p, **_shift(an))


SEAT_C = [seat(0.12, 0.44, 0.2, 0.2)]
BLOCK = [box([0, -0.55, 0.05], [0.3, 0.1, 0.05], '#33405A')]
SEAT_TXT = {'A': 'Fersen so tief wie möglich abgesenkt.', 'B': 'Fersen so hoch wie möglich angehoben; kurz gehalten.'}
SEAT_RUHIG = 'Oberkörper aufrecht, Oberschenkel waagrecht; nur die Sprunggelenke bewegen sich.'
SCAM = {'cam': [2.6, -2.5, 1.2], 'target': [0, -0.2, 0.45], 'lens': 40}


def seated_mv(mid, start, h=0.1, hands=None, hold='none', props=(), one=False, txt=SEAT_TXT, low='low', extra=None):
    a = calf_seated(low, h, hands, one=one)
    b = calf_seated('high', h, hands, near=a, one=one)
    mv(mid, {'A': a, 'B': b}, ROOT0, props=SEAT_C + (BLOCK if h > 0 else []) + list(props), seq=CALF_SEQ, hold=hold, cam=SCAM, ground='none',
       extra=extra, spec=(start, txt, SEAT_RUHIG, 'Fußballen auf dem Block, Gesäß auf der Bank.' if h > 0 else 'Fußballen bleiben am Boden.'))


KNEE_PAD = [{'t': 'line', 'from': {'at': 'shinL', 'off': [0.1, 0.03, 0.08]}, 'to': {'at': 'shinR', 'off': [-0.1, 0.03, 0.08]}, 'r': 0.05, 'color': '#33405A'}]
seated_mv('m-calf-seated-machine', 'In der Wadenmaschine sitzend, Polster auf den Oberschenkeln knapp über den Knien, Fußballen auf der Trittfläche.',
          hands='LR', props=KNEE_PAD)
seated_mv('m-calf-seated-bar', 'Auf einer Bank sitzen, Fußballen auf einem Block etwa 30 cm davor; die Langhantel liegt auf den Oberschenkeln knapp über den Knien.',
          hands='LR', hold='both')
seated_mv('m-calf-seated-db', 'Auf einer Bank sitzen, Fußballen auf einem Block, je eine Kurzhantel liegt auf den Knien.', hands='LR', hold='both',
          extra={'axis': 'x'})
seated_mv('m-calf-seated-db-one', 'Auf einer Bank sitzen, linker Fußballen auf einem Block; eine Kurzhantel liegt auf dem linken Oberschenkel nahe am Knie.',
          hands='L', hold='L', one=True, extra={'axis': 'x'},
          txt={'A': 'Linke Ferse so tief wie möglich abgesenkt.', 'B': 'Linke Ferse so hoch wie möglich angehoben.'})
seated_mv('m-calf-seated-chair', 'Auf einem Stuhl sitzen, Füße flach am Boden, Knie 90 Grad gebeugt.', h=0.0, low='flat',
          txt={'A': 'Füße flach am Boden.', 'B': 'Fersen so hoch wie möglich angehoben.'})


# ---------- Sprunggelenk mit Band, Mobilisation, Gleichgewicht ----------
def sit_band(foot_dir, near=None, hold_band=False):
    p = sit_floor(-4, hands=(lambda q, an, n: hands_w(q, an, [0.22, 0.25, 0.072], (0, 1, 0.3), hand=[0.1, 1, 0])) if not hold_band else
                  (lambda q, an, n: hands_w(q, an, [0.14, -0.38, 0.32], (0.6, 0.0, -0.5), tr=[-0.0, -0.38, 0.32], near=n)))
    p['footL'] = point('footL', foot_dir)
    return p


a = sit_band([0, -0.3, 1])
mv('m-band-dorsiflexion', {'A': a, 'B': sit_band([0, 0.25, 1], near=a)}, ROOT0, ground='floor', cam=HIGH,
   props=[{'t': 'line', 'from': [0.12, -1.6, 0.12], 'to': {'at': 'footL', 'off': [0, -0.06, 0.06]}, 'band': True, 'r': 0.012},
          box([0.12, -1.65, 0.12], [0.05, 0.05, 0.12], DARK)],
   seq=[['A', 'B', 20], ['B', 'B', 8], ['B', 'A', 22], ['A', 'A', 6]],
   spec=('Mit gestreckten Beinen auf dem Boden sitzen; ein vorn befestigtes Band liegt um den linken Fußrücken.',
         {'A': 'Fuß locker, Zehen zeigen nach oben.', 'B': 'Zehen gegen den Zug des Bandes zum Schienbein gezogen.'},
         'Nur das Sprunggelenk bewegt sich; Bein bleibt gestreckt.', 'Gesäß und Beine am Boden.'))
a = sit_band([0, -0.3, 1], hold_band=True)
mv('m-band-plantarflexion', {'A': a, 'B': sit_band([0, -0.85, 0.45], near=a, hold_band=True)}, ROOT0, ground='floor', cam=HIGH,
   props=[{'t': 'line', 'from': 'handL', 'to': {'at': 'footL', 'off': [0, -0.12, 0.02]}, 'band': True, 'r': 0.01},
          {'t': 'line', 'from': 'handR', 'to': {'at': 'footL', 'off': [0, -0.12, 0.02]}, 'band': True, 'r': 0.01}],
   seq=[['A', 'B', 20], ['B', 'B', 8], ['B', 'A', 22], ['A', 'A', 6]],
   spec=('Mit gestreckten Beinen sitzen, ein Band liegt um den linken Fußballen, die Enden in beiden Händen.',
         {'A': 'Fuß angezogen, Zehen nach oben.', 'B': 'Fuß gegen das Band nach vorn gestreckt, Zehen weg vom Körper.'},
         'Nur das Sprunggelenk bewegt sich; langsam zurück.', 'Gesäß und Beine am Boden.'))


# Sprunggelenk-Mobilisation im Halbkniestand: vorderes Knie über die Zehen schieben, Ferse bleibt am Boden
def half_kneel(fwd, near=None):
    p, an = body((0.0, 0.08 - fwd * 0.6, 0.56), 2 + fwd * 15)
    H = fk(p, an)
    h = H['thighR'][0]
    p['thighR'] = point('thighR', [-0.12 - h[0], 0.12 - h[1], 0.088 - h[2]])
    p['shinR'] = point('shinR', [0, 1, 0.02])
    p['footR'] = point('footR', [0, 1, -0.45])
    p.update(stand_on(p, an, 'L', [0.12, -0.38, 0.062], (0.1, -1, 0.3), foot=[0.08, -1, -0.09]))
    k = fk(p, an)['shinL'][0]
    p = hands_w(p, an, [k[0] + 0.03, k[1] + 0.05, k[2] + 0.07], (0.5, 0.3, 0), hand=[0, -1, -0.4], near=near)
    return dict(p, **_shift(an))


a = half_kneel(0)
mv('m-ankle-rocks', {'A': a, 'B': half_kneel(0.22, near=a)}, ROOT0, ground='floor', cam=LU_CAM,
   seq=[['A', 'B', 20], ['B', 'B', 10], ['B', 'A', 20], ['A', 'A', 6]],
   spec=('Halbkniestand: rechtes Knie am Boden, linker Fuß vorn flach am Boden, Hände auf dem linken Knie.',
         {'A': 'Linkes Schienbein senkrecht.', 'B': 'Linkes Knie so weit wie möglich über die Zehen nach vorn geschoben; kurz gehalten.'},
         'Die vordere Ferse bleibt am Boden; im ruhigen Rhythmus vor und zurück.', 'Rechtes Knie und linker Fuß am Boden.'))


# Balance-Board: auf dem Brett stehen und das Gleichgewicht halten
def board(t, near=None):
    lz, rz = 0.17 + t, 0.17 - t
    p, an = body((t * 0.6, 0.02, 0.17 + 0.8), 2 - 0, side_=0)
    p = feet(p, an, (0.17, 0.0, lz), r=(-0.17, 0.0, rz), pole=knees(6), foot=[0.06, -1, -0.09])
    p = arms_c(p, an, (0.3, -0.12, 0.45), (-0.3, -0.5, 1), near=near)
    return dict(p, **_shift(an))


a = board(0)
mv('m-balance-board', {'A': a, 'B': board(0.04, near=a), 'C': board(-0.04, near=a)}, ROOT0, ground='none',
   cam={'cam': [1.6, -3.2, 1.3], 'target': [0, 0, 0.6], 'lens': 42},
   props=[{'t': 'line', 'from': {'at': 'footL', 'off': [0.12, -0.04, -0.07]}, 'to': {'at': 'footR', 'off': [-0.12, -0.04, -0.07]}, 'r': 0.022,
           'color': '#33405A'}, {'t': 'line', 'from': [0, 0.08, 0.05], 'to': [0, -0.16, 0.05], 'r': 0.05, 'color': DARK}],
   seq=[['A', 'B', 22], ['B', 'C', 36], ['C', 'A', 22]],
   spec=('Auf einem Balance-Board stehen, Füße schulterbreit, Arme leicht seitlich.',
         {'A': 'Brett waagrecht.', 'B': 'Leicht nach links gekippt, mit Hüfte und Sprunggelenken ausgeglichen.', 'C': 'Leicht nach rechts gekippt und ausgeglichen.'},
         'Oberkörper bleibt ruhig über der Mitte; so lange wie gewünscht halten.', 'Beide Füße bleiben ganz auf dem Brett.'))


# Seitlicher Abdruck: von einem Bein seitlich auf das andere springen
def one_leg(x, side_s, near=None, air=0.0):
    sx = 1 if side_s == 'L' else -1
    other = 'R' if side_s == 'L' else 'L'
    p, an = body((x - sx * 0.05, 0.06, 0.78 + air), 14, side_=-sx * 4)
    p.update(stand_on(p, an, side_s, [x, 0.0, 0.062 + air], knees(4) if sx > 0 else (-0.1, -1, 0), foot=[sx * 0.06, -1, -0.09]))
    h = fk(p, an)['thigh' + other][0]
    p.update(stand_on(p, an, other, [h[0] - sx * 0.12, h[1] + 0.32, h[2] - 0.58], (0, -1, 0), foot=[0, -0.4, -0.9]))
    p = arms_c(p, an, (0.3, -0.2, 0.3), (-0.3, -1, 0.5), near=near)
    return dict(p, **_shift(an))


a = one_leg(-0.3, 'R')
mid_ = one_leg(0.05, 'L', near=a, air=0.12)
c = one_leg(0.4, 'L', near=a)
mv('m-lateral-push-off', {'A': a, 'B': mid_, 'C': c}, ROOT0, ground='none', cam={'cam': [0.9, -3.6, 1.3], 'target': [0.05, 0, 0.6], 'lens': 42},
   seq=[['A', 'B', 10], ['B', 'C', 10], ['C', 'C', 14], ['C', 'B', 10], ['B', 'A', 10], ['A', 'A', 14]],
   spec=('Auf dem rechten Bein stehen, Knie leicht gebeugt.',
         {'A': 'Auf dem rechten Bein, linker Fuß in der Luft.', 'B': 'Kräftig seitlich nach links abgedrückt, kurz in der Luft.',
          'C': 'Auf dem linken Bein gelandet und das Gleichgewicht gefunden.'},
         'Landung weich über den Fußballen; dann zurück auf das rechte Bein springen.', 'Das Standbein steht ganz am Boden.'))


# ---------- Turkish Get-up (Kniebeuge-Variante) ----------
import schulter as _SCH  # noqa: E402  (Rückenlage bis Brücke wie m-turkish-get-up)


def _tgu_squat(deep, near=None):
    if deep:
        p = pose2((0.0, -0.2, 0.4), 28, (0.15, -0.44, 0.05), (-0.15, -0.44, 0.05), pole=knees(15), foot=stance(0.15, 15)[1], head=10)
    else:
        p = pose2((0.0, -0.42, 0.87), 2, (0.13, -0.44, 0.062), (-0.13, -0.44, 0.062), pole=knees(8), foot=[0.08, -1, -0.09])
    p = merge(p, _SCH.UP_R)
    an = ['root', [p['dx'], p['dy'], p['dz']]]
    if deep:
        sl, _ = shoulders(p, an)
        p.update(reach(p, an, 'L', [0.42, -0.2, 0.072], [0, 1, 0.3], near=near))
    else:
        p = merge(p, {k: v for k, v in _SCH.LEFT_DOWN.items()})
    return p


TGQ = {k: _SCH.TGU[k] for k in ('A', 'E', 'H', 'B')}
TGQ['Q'] = _tgu_squat(True)
TGQ['S'] = _tgu_squat(False)
mv('m-turkish-get-up-squat', TGQ, ROOT0, ground='floor', hold='R', cam={'cam': [2.6, -3.0, 2.0], 'target': [0, -0.1, 0.65], 'lens': 38},
   seq=[['A', 'E', 12], ['E', 'H', 10], ['H', 'B', 12], ['B', 'Q', 16], ['Q', 'S', 16], ['S', 'S', 6], ['S', 'Q', 14], ['Q', 'B', 14],
        ['B', 'H', 10], ['H', 'E', 9], ['E', 'A', 10], ['A', 'A', 4]],
   spec=('Rückenlage, Kettlebell mit gestrecktem rechtem Arm senkrecht über der Schulter, rechtes Knie gebeugt, linkes Bein gestreckt.',
         {'A': 'Rückenlage.', 'E': 'Auf den linken Ellbogen gestützt.', 'H': 'Auf die linke Hand gestützt, Arm gestreckt.',
          'B': 'Hüfte angehoben.', 'Q': 'Linkes Bein unter dem Körper nach vorn gezogen, tiefe Hocke auf beiden Füßen, linke Hand noch am Boden.',
          'S': 'Aus der Hocke aufgestanden, Hantel weiter senkrecht über dem Kopf.'},
         'Die Hantel bleibt in jeder Phase senkrecht über der Schulter; auf demselben Weg zurück in die Rückenlage.',
         'Jede Stützstelle liegt auf dem Boden; nichts sinkt ein.'))


# Beinpresse an der Multipresse: in Rückenlage unter der Stange, Füße mittig auf der Stange
def smith_lp(ext, near=None):
    p, an = body((0.0, 0.0, 0.12), -90, head=-86)
    z = 0.52 + 0.42 * ext
    for s, sx in (('L', 1), ('R', -1)):
        p.update(stand_on(p, an, s, [sx * 0.14, -0.12 - 0.05 * ext, z], (0, 1, 0.6), foot=[0, -1, 0.05]))
    sl, _ = shoulders(p, an)
    p = hands_w(p, an, [0.3, sl[1] - 0.3, 0.05], (0.4, 0.2, 0.5), hand=[0, -1, -0.05], near=near)
    return dict(p, **_shift(an))


SLP = [{'t': 'line', 'from': {'at': 'footL', 'off': [0.62, -0.05, 0.06]}, 'to': {'at': 'footR', 'off': [-0.62, -0.05, 0.06]}, 'r': 0.016}] + [
    {'t': 'plate', 'at': 'foot' + s, 'off': [sx * 0.52, -0.05, 0.06], 'side': True} for s, sx in (('L', 1), ('R', -1))]
a = smith_lp(0)
mv('m-smith-leg-press', {'A': a, 'B': smith_lp(1, near=a)}, ROOT0, ground='floor', hold='none',
   props=SLP + [box([sx * 0.78, -0.12, 1.1], [0.035, 0.035, 1.1], DARK) for sx in (-1, 1)] + [box([0, -0.12, 2.2], [0.8, 0.04, 0.03], DARK)],
   cam={'cam': [3.0, 1.2, 1.7], 'target': [0, -0.1, 0.4], 'lens': 40}, seq=UP,
   spec=('Die Stange der Multipresse liegt etwa 60 cm über dem Boden auf den Sicherungen; in Rückenlage darunter, die Fußmitten auf der Stange, Knie zur Brust.',
         {'A': 'Knie zur Brust gezogen, Stange über den Hüften.', 'B': 'Stange mit den Füßen nach oben gedrückt, Knie fast gestreckt (nicht durchgedrückt).'},
         'Rücken und Gesäß bleiben am Boden; oben kurz halten, langsam zurück.', 'Rücken, Gesäß und Hände auf dem Boden.'))

# Liegende Kniebeuge an der Maschine: zurückgelehnt, Schultern unter den Polstern, Start unten
hack('m-lying-machine-squat', lean=-60, ank=(-0.55, 0.22), hip_a=(0.1, 0.72), d=0.34,
     seq=[['B', 'A', 20], ['A', 'A', 8], ['A', 'B', 24], ['B', 'B', 6]],
     cam={'cam': [3.0, -2.0, 1.5], 'target': [0, -0.1, 0.6], 'lens': 42},
     start=('In der liegenden Kniebeugemaschine auf dem Rücken, Kopf und Rücken am Polster, Schultern unter den Polstern, Füße schulterbreit auf der Plattform, Zehen leicht nach außen, Hände an den Griffen.',
            {'A': 'Beine gestreckt (nicht durchgedrückt), Oberschenkel angespannt; kurz gehalten.', 'B': 'Start unten: Knie etwas mehr als 90 Grad gebeugt, Oberschenkel knapp unter parallel.'},
            'Rücken bleibt am Polster; über die Fußballen drücken.', 'Füße stehen auf der Plattform; das Polster gleitet mit.'))


# ---------- Strongman ----------
# Sandsack laden: Sack vom Boden umarmen, hochziehen, auf eine hohe Plattform legen
def sandbag(k, near=None):
    if k == 'A':
        p, an = body((0.0, 0.28, 0.5), 52, head=30)
        p = feet(p, an, (0.2, 0.0), pole=knees(20), foot=stance(0.2, 20)[1], z=0.05)
        tl, tr = [0.2, -0.38, 0.24], [-0.2, -0.38, 0.24]
    elif k == 'B':
        p, an = body((0.0, 0.04, 0.86), -4)
        p = feet(p, an, (0.16, 0.0), pole=knees(12), foot=stance(0.16, 12)[1])
        tl, tr = [0.2, -0.36, 1.12], [-0.2, -0.36, 1.12]
    else:
        p, an = body((0.0, -0.06, 0.98), 4)
        p = feet(p, an, (0.16, -0.08, 0.14), pole=knees(10), foot=TOE_DOWN)
        tl, tr = [0.2, -0.62, 1.42], [-0.2, -0.62, 1.42]
    p = hands_w(p, an, tl, (0.6, 0.2, -0.5), tr=tr, hand=[-0.6, -0.4, 0], near=near)
    return dict(p, **_shift(an))


a = sandbag('A')
PLATFORM = [box([0, -0.85, 0.6], [0.45, 0.25, 0.6], '#33405A')]
mv('m-sandbag-load', {'A': a, 'B': sandbag('B', near=a), 'C': sandbag('C', near=a)}, ROOT0, hold='both', props=PLATFORM,
   extra={'equip': {'strongman_implement': [{'t': 'ball', 'r': 0.2, 'color': '#6B5B45'}], 'other': [{'t': 'ball', 'r': 0.2, 'color': '#6B5B45'}]}},
   cam={'cam': [3.2, 0.5, 1.6], 'target': [0, -0.4, 0.7], 'lens': 40},
   seq=[['A', 'B', 22], ['B', 'B', 6], ['B', 'C', 18], ['C', 'C', 10], ['C', 'A', 26], ['A', 'A', 6]],
   spec=('Sandsack liegt am Boden zwischen den Füßen vor einer hohen Plattform.',
         {'A': 'Tief gebeugt, die Arme umfassen den Sack so weit wie möglich.', 'B': 'Über Hüfte und Knie aufgerichtet, der Sack liegt hoch vor der Brust.',
          'C': 'Hüfte, Knie und Sprunggelenke gestreckt (auf den Zehen), der Sack wird auf die Plattform gelegt.'},
         'Nicht auf die Schulter nehmen; danach den nächsten Sack holen.', 'Füße bleiben am Boden, in C auf den Fußballen.'))


# Reifen-Flip: Reifen am Boden unten greifen, mit Hüfte und Beinen aufrichten, nachgreifen und umstoßen
PIVOT_Y = -1.55
TIRE = [{'t': 'line', 'from': [dx, PIVOT_Y, 0.12], 'to': {'at': 'hands', 'off': [dx, -0.05, -0.02]}, 'r': 0.11, 'color': '#1E2230'}
        for dx in (-0.36, -0.12, 0.12, 0.36)]


def tire(k, near=None):
    if k == 'A':
        p, an = body((0.0, 0.25, 0.48), 58, head=40)
        p = feet(p, an, (0.17, 0.12), pole=knees(15), foot=stance(0.17, 15)[1], z=0.05)
        t = [0.24, -0.38, 0.16]
    elif k == 'B':
        p, an = body((0.0, 0.05, 0.86), 22)
        p = feet(p, an, (0.17, 0.12, 0.14), pole=knees(12), foot=TOE_DOWN)
        t = [0.24, PIVOT_Y + 0.82, 0.92]
    else:
        p, an = body((0.0, -0.3, 0.92), 24)
        p = feet(p, an, (0.17, -0.2, 0.14), r=(-0.17, 0.25, 0.14), pole=knees(10), foot=TOE_DOWN)
        t = [0.24, PIVOT_Y + 0.4, 1.22]
    p = hands_w(p, an, t, (0.6, 0.3, -0.4), hand=[0, -1, 0.3], near=near)
    return dict(p, **_shift(an))


a = tire('A')
mv('m-tire-flip', {'A': a, 'B': tire('B', near=a), 'C': tire('C', near=a)}, ROOT0, hold='none', props=TIRE,
   cam={'cam': [3.0, -1.6, 1.6], 'target': [0, -0.6, 0.6], 'lens': 38},
   seq=[['A', 'B', 24], ['B', 'C', 20], ['C', 'C', 10], ['C', 'A', 20], ['A', 'A', 6]],
   spec=('Vor einem großen Reifen, der flach am Boden liegt; Hände greifen unten am Profil, Füße etwas zurück, Brust am Reifen.',
         {'A': 'Tief gebeugt, Brust drückt gegen den Reifen, Hände unter der Kante.', 'B': 'Über Hüfte, Knie und Sprunggelenke aufgerichtet, der Reifen steht etwa 45 Grad.',
          'C': 'Nachgefasst und mit einem Schritt nach vorn den Reifen kräftig umgestoßen.'},
         'Rücken bleibt gerade; der Reifen fällt nach vorn um, dann folgt der nächste Flip.', 'Füße am Boden, beim Stoßen auf den Fußballen.'))


# Conan's Wheel: Zercher-Griff am Ende eines Hebels, der um eine Säule läuft; kurze schnelle Schritte im Kreis
def conan(step, near=None):
    lf, rf = (-0.18, 0.12) if step == 'A' else (0.12, -0.18)
    p = pose2((0.0, 0.02, 0.84), -4, (0.13, lf, 0.062), (-0.13, rf, 0.062), pole=knees(8), foot=[0.06, -1, -0.09], load='zercher', near=near, head=-10)
    return p


a = conan('A')
WHEEL = [box([1.9, 0.0, 0.6], [0.08, 0.08, 0.6], DARK),
         {'t': 'line', 'from': [1.9, 0.0, 1.0], 'to': {'at': 'forearmR', 'off': [-0.12, 0.0, 0.0]}, 'r': 0.03},
         {'t': 'plate', 'at': 'forearmL', 'off': [0.38, 0.0, 0.02], 'side': True}]
mv('m-conans-wheel', {'A': a, 'B': conan('B', near=a)}, ROOT0, hold='none', props=WHEEL,
   cam={'cam': [1.4, -3.4, 1.4], 'target': [0.6, 0, 0.8], 'lens': 38},
   seq=[['A', 'B', 10], ['B', 'A', 10], ['A', 'B', 10], ['B', 'A', 10], ['A', 'B', 10], ['B', 'A', 10]],
   spec=('Zercher-Griff: das Ende des beladenen Hebels liegt in den Ellbeugen, die Hände greifen das Handgelenk; der Hebel dreht sich um eine Säule.',
         {'A': 'Aufrecht, kurzer Schritt mit rechts.', 'B': 'Kurzer Schritt mit links.'},
         'Aufrechte, feste Haltung, kurze schnelle Schritte im Kreis um die Säule, Blick nach vorn; weiter atmen.', 'Füße setzen ganz am Boden auf.'))


# Bulgarische Kniebeuge mit Langhantel (einbeinige Langhantel-Kniebeuge, hinterer Fußrist auf der Bank)
split('m-bulgarian-bar', 'back', 'Mit dem Rücken zu einer Bank, etwa 70 bis 90 cm davor; Langhantel auf dem oberen Rücken, rechter Fuß hinten auf der Bank.',
      hold='both', props=BENCH_R, rear=BULG, txt={'A': BULG_TXT['A'], 'B': 'Abgesenkt, bis der vordere Oberschenkel waagrecht ist; das Knie steht über den Zehen, Brust über der Oberschenkelmitte.'},
      boden=BULG_BODEN)

# Einbeinige Kniebeuge auf die hohe Box: an einem Band festhalten, auf einem Bein auf die Box steigen
HB_TOP = 0.62
HIGH_BOX = [box([0, SB_Y, HB_TOP / 2], [0.3, 0.25, HB_TOP / 2], '#33405A'), box([-0.55, SB_Y, 1.1], [0.04, 0.04, 1.1], DARK)]


def hb_hand(p, an, n):
    q = carry('hips')(p, an, near=n)
    sl, _ = shoulders(p, an)
    return hands_w(q, an, [0.3, sl[1] - 0.05, sl[2] + 0.12], (0.6, 0.3, -0.6), sides='R', near=n)


def high_box(up, near=None):
    if not up:
        p, an = body((0.0, -0.14, 0.82), 26)
        p = feet(p, an, (0.11, SB_Y + 0.06, HB_TOP + 0.062), r=(-0.11, 0.1, 0.062), pole=(0.1, -1, 0.3), foot=[0.08, -1, -0.09],
                 footr=[-0.05, -1, -0.3])
    else:
        p, an = body((0.0, SB_Y + 0.08, 0.87 + HB_TOP), 4)
        p.update(stand_on(p, an, 'L', [0.11, SB_Y + 0.06, HB_TOP + 0.062], knees(6), foot=[0.08, -1, -0.09]))
        h = fk(p, an)['thighR'][0]
        p.update(stand_on(p, an, 'R', [-0.12, h[1] + 0.12, h[2] - 0.78], (0, -1, 0), foot=[0, -0.5, -0.85]))
    p = hb_hand(p, an, near)
    return dict(p, **_shift(an))


a = high_box(False)
mv('m-step-up-high-box', {'A': a, 'B': high_box(True, near=a)}, ROOT0, cam=dict(LU_CAM, target=[0, -0.2, 0.95]),
   props=HIGH_BOX + [{'t': 'line', 'from': [-0.5, SB_Y, 2.15], 'to': 'handR', 'band': True, 'r': 0.012}],
   seq=[['A', 'B', 24], ['B', 'B', 8], ['B', 'A', 22], ['A', 'A', 6]],
   spec=('Vor einer hohen Box im Rack stehen, der linke Fuß steht auf der Box, die rechte Hand hält ein Band, das oben am Rack befestigt ist.',
         {'A': 'Linker Fuß auf der Box, rechter Fuß noch am Boden.', 'B': 'Nur über das linke Bein ganz aufgerichtet, das rechte Bein hängt frei neben der Box.'},
         'Das Band dient nur dem Gleichgewicht; auf demselben Bein auf und ab, dann Seite wechseln.', 'Linker Fuß ganz auf der Box.'))


# Kniebeuge mit Scheibenverschieben: breiter Stand, ein Fuß auf einer Scheibe; oben seitlich umsetzen
def pm_stand(cx, near=None, deep=False, together=False):
    if together:
        return pose2((cx, 0.02, 0.87), 2, (cx + 0.11, 0.0, 0.062), (cx - 0.11, 0.0, 0.062), pole=knees(6), foot=[0.06, -1, -0.09], load='back', near=near)
    hip = (cx, 0.22, 0.45) if deep else (cx, 0.02, 0.84)
    lz = 0.062 + 0.025
    return pose2(hip, 34 if deep else 2, (cx + 0.36, 0.0, lz), (cx - 0.36, 0.0, 0.062), pole=knees(22), foot=stance(0.36, 22)[1], load='back', near=near)


a = pm_stand(0.0)
mv('m-squat-plate-movers', {'A': a, 'B': pm_stand(0.0, a, deep=True), 'C': pm_stand(0.55, a, together=True)}, ROOT0, hold='both',
   props=[{'t': 'line', 'from': [0.36, -0.04, 0.0], 'to': [0.36, -0.04, 0.025], 'r': 0.22, 'color': '#3A4256'}],
   cam={'cam': [0.9, -3.6, 1.4], 'target': [0.2, 0, 0.7], 'lens': 40},
   seq=[['A', 'B', 22], ['B', 'B', 4], ['B', 'A', 20], ['A', 'C', 18], ['C', 'C', 8], ['C', 'A', 18]],
   spec=('Langhantel auf dem oberen Rücken, breiter Stand, Zehen leicht nach außen; der linke Fuß steht auf einer Hantelscheibe.',
         {'A': 'Aufrecht im breiten Stand, linker Fuß auf der Scheibe.', 'B': 'Unten: Knie etwas mehr als 90 Grad gebeugt.',
          'C': 'Oben seitlich übergesetzt: die Füße stehen nebeneinander auf der anderen Seite der Scheibe.'},
         'Nach dem Umsetzen schiebt der innere Fuß die Scheibe an die alte Stelle, dann folgt die nächste Wiederholung zur anderen Seite.',
         'Füße flach am Boden bzw. auf der Scheibe.'))


# Good Morning mit Band vom Pfosten (Pull-Through-Variante): Band um einen Pfosten hinter dem Körper und um den Nacken
gm('m-good-morning-band-post', 'Mit dem Rücken zu einem Pfosten, etwas davon entfernt; das Band ist um den Pfosten gelegt und läuft um den Nacken, die Hände halten es an den Schultern.',
   extra={'equip': {'band': [{'t': 'line', 'from': [0, 1.0, 1.0], 'to': {'at': 'neck', 'off': [0, 0.03, 0]}, 'band': True, 'r': 0.012}],
                    'bodyweight': []}},
   props=[box([0, 1.05, 1.0], [0.05, 0.05, 1.0], DARK)], load='back', hold='none', low=((0.2, 0.86), 82), top=((0.02, 0.88), 2), x=0.1,
   txt={'A': 'Aufrecht, Band gespannt.', 'B': 'Hüfte weit nach hinten, Oberkörper mit geradem Rücken vorgebeugt.'},
   ruhig='Rücken gerade, Knie nur leicht gebeugt; über die Hüfte zurück in den Stand.')
