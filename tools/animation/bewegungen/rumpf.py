"""Charge 7: Rumpf (core_flexion, anti_extension, anti_rotation, rotation). Jede Bewegung folgt dem Ausführungstext.

Liegende Übungen werden stehend beschrieben und mit lib.tilt auf den Rücken gelegt (gx = −90): „vor“ im Stand heißt
nach oben in Rückenlage, „unten“ heißt Richtung Füße, „hinten“ heißt in den Boden. So bleiben Rumpfwinkel lesbar:
torso 0 = flach liegend, 30 = Schulterblätter angehoben, 80 = aufgerichtet. Arme setzt arms_c im Brustrahmen.
"""
import beine as B
import mobilitaet as _MO
from lib import fk, leg, merge, point, side, tilt, torso

M = {}
SPEC = {}

T, A, L = _MO.T, _MO.A, _MO.L
NECK_HANDS = _MO.NECK_HANDS
box, DARK, MID = B.box, B.DARK, B.MID
UP = [['A', 'B', 20], ['B', 'B', 4], ['B', 'A', 22], ['A', 'A', 6]]
SLOW = [['A', 'B', 24], ['B', 'B', 8], ['B', 'A', 26], ['A', 'A', 6]]
HOLD = [['A', 'B', 20], ['B', 'B', 80], ['B', 'A', 20]]
ALT = [['A', 'L', 18], ['L', 'L', 4], ['L', 'A', 18], ['A', 'R', 18], ['R', 'R', 4], ['R', 'A', 18]]
LIEGT = 'Rücken, Becken und Hinterkopf liegen in der Ausgangslage auf dem Boden auf; nichts sinkt ein.'
SITZT = 'Gesäß sitzt auf dem Boden; nichts sinkt ein.'
STEH = B.STEH


def sp(mid, start, pose, ruhig, boden):
    SPEC[mid] = {'start': start, 'pose': pose, 'ruhig': ruhig, 'boden': boden}


def mv(mid, poses, an, cam, hold='none', props=None, seq=None, ground='floor', extra=None, spec=None):
    M[mid] = merge(cam, {'anchor': an, 'ground': ground, 'hold': hold, 'props': props or [], 'poses': poses,
                         'seq': seq or UP}, extra or {})
    if spec:
        sp(mid, *spec)


# ---------- Rückenlage am Boden ----------
SUP_AN = ['root', [0, 0.15, 0.12]]
SUP_CAM = {'cam': [2.4, -2.3, 1.45], 'target': [0, -0.05, 0.3], 'lens': 40}
# Rumpf (stehend gedacht): flach, Crunch, 3/4-Sit-up, aufrecht
FLAT = T(0, head=-6)
CRUNCH = T(0, spine=14, chest=34, neck=46, head=52)
CRUNCH_HI = T(6, spine=24, chest=46, neck=56, head=60)
SIT34 = T(45, root=28, spine=45, chest=55, head=58)
SITUP = T(80, root=62, spine=80, chest=86, head=86)
# Beine (stehend gedacht)
KNEES = L('LR', 45, -45, -90)             # Knie gebeugt, Füße flach am Boden
KNEES60 = L('LR', 60, -60, -90)
LEGS_FLAT = L('LR', 0, 0, 0)              # gestreckt am Boden, Zehen oben
LEGS_HOVER = L('LR', 12, 12, 6)
LEGS_VERT = L('LR', 90, 90, 90)           # senkrecht nach oben
TABLE = L('LR', 90, 0, -40)               # Tischposition: Hüfte und Knie 90 Grad
TUCK = L('LR', 135, 0, -30)               # Knie zur Brust
# Arme im Brustrahmen (front, up, side) bzw. stehend gedacht
ARMS_SIDE = A('LR', [0, -10])             # neben dem Körper am Boden
ARMS_OVER = A('LR', [180, -6])            # gestreckt über dem Kopf am Boden
ARMS_UP = A('LR', [90, -4])               # zur Decke


def sup(trunk, legs, arms=None, armsf=None, extra=None):
    """Rückenlage: stehend beschriebene Haltung auf den Rücken gelegt; armsf(p, an) setzt Arme danach."""
    p = tilt(merge(trunk, legs, arms if arms is not None else NECK_HANDS, extra or {}), gx=-90)
    return armsf(p, SUP_AN) if armsf else p


def hands_c(t, pole=(0, -1, 0.6), tr=None, poler=None, hand=None, sides='LR'):
    """Hände im Brustrahmen (front, up, side nach außen) als armsf."""
    return lambda p, an, near=None: B.arms_c(p, an, t, pole, tr=tr, poler=poler, hand=hand, sides=sides, near=near)


def sup_mv(mid, poses, start, txt, ruhig, seq=None, props=None, boden=LIEGT, cam=SUP_CAM, hold='none', extra=None):
    mv(mid, poses, SUP_AN, cam, hold=hold, props=props, seq=seq, extra=extra, spec=(start, txt, ruhig, boden))


CHEST_X = hands_c((0.12, -0.05, -0.08), (0, -1, 0.8), hand=(0, 0, -1))       # Hände über der Brust gekreuzt
TEMPLE = hands_c((-0.02, 0.3, 0.16), (0.2, 0.4, 1), hand=(0, 1, 0))          # Fingerspitzen an den Schläfen
AT_CHEST = hands_c((0.17, 0.02, 0.07), (0, -1, 0.5), hand=(0, 0, -1))        # Gewicht vor der Brust

sup_mv('m-crunch', {'A': sup(FLAT, KNEES, armsf=TEMPLE), 'B': sup(CRUNCH, KNEES, armsf=TEMPLE)},
       'Rückenlage, Knie gebeugt, Füße flach am Boden, Fingerspitzen an den Schläfen.',
       {'A': 'Schultern liegen am Boden.', 'B': 'Oberkörper eingerollt, bis die Schulterblätter vom Boden abheben; kurz halten.'},
       'Becken und Füße bleiben am Boden, nicht am Nacken ziehen; langsam ablegen.')
sup_mv('m-crunch-neck', {'A': sup(FLAT, KNEES), 'B': sup(CRUNCH, KNEES)},
       'Rückenlage, Knie gebeugt, Füße flach am Boden, Hände hinter dem Kopf, Ellbogen seitlich.',
       {'A': 'Schultern liegen am Boden.', 'B': 'Oberkörper gehoben, bis die Schulterblätter frei sind; oben kurz halten.'},
       'Unterer Rücken und Becken bleiben ruhig am Boden; langsam ablegen.')
sup_mv('m-crunch-overhead', {'A': sup(FLAT, KNEES60, ARMS_OVER), 'B': sup(CRUNCH, KNEES60, A('LR', [150, -4]))},
       'Rückenlage, Knie etwa 60 Grad gebeugt, Füße flach, Arme gestreckt über dem Kopf, Handflächen übereinander.',
       {'A': 'Arme liegen gestreckt über dem Kopf.', 'B': 'Oberkörper eingerollt, die gestreckten Arme bleiben in Verlängerung des Rumpfs.'},
       'Arme bleiben gestreckt neben den Ohren; langsam ablegen.')
sup_mv('m-crunch-legs-up', {'A': sup(FLAT, LEGS_VERT, A('LR', [80, -6])), 'B': sup(CRUNCH_HI, LEGS_VERT, A('LR', [115, -4]))},
       'Rückenlage, Beine gestreckt senkrecht nach oben, Arme nach oben gestreckt.',
       {'A': 'Schultern am Boden, Hände Richtung Zehen.', 'B': 'Schulterblätter gehoben, Hände greifen Richtung Zehen.'},
       'Beine bleiben senkrecht; kontrolliert ablegen.')
sup_mv('m-crunch-ball-legs', {'A': sup(FLAT, TABLE, armsf=TEMPLE), 'B': sup(CRUNCH, TABLE, armsf=TEMPLE)},
       'Rückenlage, Füße auf einem Gymnastikball, Knie 90 Grad gebeugt, Hände seitlich am Kopf.',
       {'A': 'Schultern am Boden.', 'B': 'Schultern etwa 10 cm angehoben, unterer Rücken bleibt am Boden; kurz halten.'},
       'Füße bleiben ruhig auf dem Ball.', props=[{'t': 'ball', 'r': 0.3, 'loc': [0, -0.75, 0.3]}])
sup_mv('m-crunch-weight', {'A': sup(FLAT, KNEES, armsf=AT_CHEST), 'B': sup(CRUNCH, KNEES, armsf=AT_CHEST)},
       'Rückenlage, Knie gebeugt, Füße flach, ein Gewicht mit beiden Händen vor der Brust.',
       {'A': 'Schultern am Boden.', 'B': 'Schultern und oberer Rücken eingerollt und gehoben; kurz halten.'},
       'Gewicht bleibt an der Brust; langsam ablegen.', hold='both', extra={'axis': 'z'})


def twist_c(curl, tw, legs, armsf=None, extra=None):
    t = dict(curl)
    for k in ('spine', 'chest', 'upperchest', 'neck', 'head'):
        v = t[k] if isinstance(t[k], list) else [t[k], 0, 0]
        t[k] = [v[0], v[1], tw * {'spine': 0.4, 'chest': 1, 'upperchest': 1, 'neck': 1, 'head': 1}[k]]
    return sup(merge(t, side('clav', [0, 0, tw])), legs, armsf=armsf, extra=extra)


X_LEGS_R = merge(L('L', 45, -45, -90), L('R', [60, 0, 0], [-30, 0, 30], -60))  # rechtes Bein über dem linken Knie gekreuzt
sup_mv('m-cross-crunch', {'A': sup(FLAT, KNEES60), 'L': twist_c(CRUNCH, -28, merge(L('L', 45, -45, -90), L('R', 105, -10, -40))),
                          'R': twist_c(CRUNCH, 28, merge(L('R', 45, -45, -90), L('L', 105, -10, -40)))},
       'Rückenlage, Knie etwa 60 Grad gebeugt, Füße flach, Hände locker hinter dem Kopf.',
       {'A': 'Schultern am Boden.', 'L': 'Rechter Ellbogen und Schulter quer zum linken Knie, das linke Knie kommt zur Brust.',
        'R': 'Linker Ellbogen zum rechten Knie.'}, 'Im Wechsel; Hände ziehen nicht am Kopf.', seq=ALT)
sup_mv('m-elbow-to-knee', {'A': sup(FLAT, X_LEGS_R), 'B': twist_c(CRUNCH_HI, 34, X_LEGS_R)},
       'Rückenlage, linkes Knie gebeugt mit Fuß am Boden, rechtes Bein über das linke Knie gekreuzt, Hände hinter dem Kopf.',
       {'A': 'Schulterblätter am Boden.', 'B': 'Oberkörper gehoben und gedreht, linker Ellbogen zum rechten Knie.'},
       'Langsam zurück; nach dem Satz Seite wechseln.')
sup_mv('m-oblique-crunch', {'A': sup(FLAT, KNEES, armsf=hands_c((-0.02, 0.3, 0.16), (0.2, 0.4, 1), tr=(0.05, -0.55, 0.25), poler=(0, 0, 1), sides='LR')),
                            'B': twist_c(CRUNCH, -26, KNEES, hands_c((-0.02, 0.3, 0.16), (0.2, 0.4, 1), tr=(0.05, -0.55, 0.25), poler=(0, 0, 1)))},
       'Rückenlage, Knie gebeugt, Füße auf dem Boden, linke Hand am Kopf, rechte Hand seitlich am Boden.',
       {'A': 'Schultern am Boden.', 'B': 'Linke Schulter gehoben und schräg zur rechten Seite gedreht.'},
       'Unterer Rücken bleibt am Boden; nach dem Satz Seite wechseln.')
SIT_FEET = [box([0, -0.62, 0.1], [0.3, 0.05, 0.05], MID)]
sup_mv('m-situp', {'A': sup(FLAT, KNEES), 'B': sup(SITUP, KNEES)},
       'Rückenlage, Knie gebeugt, Füße unter einer festen Stange eingehakt, Hände hinter dem Kopf verschränkt.',
       {'A': 'Oberkörper liegt am Boden.', 'B': 'Oberkörper ganz aufgerichtet, bis er fast senkrecht ist.'},
       'Ohne Schwung, langsam abrollen; Füße bleiben fixiert.', props=SIT_FEET, seq=SLOW)
sup_mv('m-situp-34', {'A': sup(FLAT, KNEES), 'B': sup(SIT34, KNEES)},
       'Rückenlage, Knie gebeugt, Füße fixiert, Hände hinter oder seitlich am Kopf.',
       {'A': 'Rücken am Boden.', 'B': 'Oberkörper zu etwa drei Vierteln aufgerichtet (ca. 45 Grad).'}, 'Langsam zurück, nicht ganz ablegen.',
       props=SIT_FEET)
sup_mv('m-situp-cross', {'A': sup(FLAT, KNEES, armsf=CHEST_X), 'B': sup(SITUP, KNEES, armsf=CHEST_X)},
       'Rückenlage, Knie 90 Grad gebeugt, Füße flach am Boden, Arme vor der Brust gekreuzt.',
       {'A': 'Rücken am Boden.', 'B': 'Oberkörper langsam aufgerichtet, Gesäß und Oberschenkelrückseite angespannt.'},
       'Füße bleiben flach am Boden, langsam abrollen.', seq=SLOW)
sup_mv('m-situp-elbow', {'A': sup(FLAT, KNEES), 'L': twist_c(SITUP, -30, KNEES, None), 'R': twist_c(SITUP, 30, KNEES, None)},
       'Rückenlage, Knie gebeugt, Füße flach, Hände hinter dem Kopf.',
       {'A': 'Rücken am Boden.', 'L': 'Aufgesetzt, linker Ellbogen quer über den Körper nach rechts geschoben.', 'R': 'Aufgesetzt, rechter Ellbogen nach links.'},
       'Zur Mitte zurück und ablegen; Seiten im Wechsel.', seq=ALT)
GOAL = A('LR', [120, -60], [205, -60])   # Torpfosten über dem Kopf (stehend: Arme seitlich hoch, Unterarme nach oben)
sup_mv('m-situp-butterfly', {'A': sup(FLAT, KNEES, armsf=CHEST_X), 'B': sup(SITUP, KNEES, GOAL)},
       'Rückenlage, Knie gebeugt, Füße am Boden, Arme vor der Brust gekreuzt.',
       {'A': 'Rücken am Boden, Arme gekreuzt.', 'B': 'Aufgerichtet, die Arme zur Torpfosten-Haltung über dem Kopf geöffnet.'},
       'Langsam ablegen und die Arme wieder kreuzen.')
FROG_L = L('LR', [35, -55], [0, 60], [-70, 60])
sup_mv('m-situp-frog', {'A': sup(FLAT, FROG_L), 'B': sup(SITUP, FROG_L)},
       'Rückenlage, Knie nach außen gebeugt, Fußsohlen aneinander, Außenseiten der Oberschenkel Richtung Boden, Hände hinter dem Kopf.',
       {'A': 'Rücken am Boden.', 'B': 'Oberkörper aufgerichtet, Fußsohlen bleiben zusammen.'}, 'Langsam ablegen.')
_ot_a = sup(FLAT, KNEES, armsf=AT_CHEST)
sup_mv('m-otis-up', {'A': _ot_a, 'B': sup(SITUP, KNEES, armsf=AT_CHEST), 'C': sup(SITUP, KNEES, A('LR', [178, -6]))},
       'Rückenlage, Knie gebeugt, Füße fixiert, Gewicht mit beiden Händen an der Brust.',
       {'A': 'Rücken am Boden.', 'B': 'Oberkörper aufgerichtet, Gewicht an der Brust.', 'C': 'Oben das Gewicht gestreckt über den Kopf gedrückt.'},
       'Gewicht zurück zur Brust, dann langsam ablegen.', props=SIT_FEET, hold='both', extra={'axis': 'z'},
       seq=[['A', 'B', 22], ['B', 'C', 14], ['C', 'B', 14], ['B', 'A', 22], ['A', 'A', 6]])
SPL_A = sup(FLAT, LEGS_FLAT, A('LR', [0, -30], [90, -30]))
sup_mv('m-situp-splinter', {'A': SPL_A, 'L': twist_c(SIT34, -32, merge(L('R', 0, 0, 0), L('L', 110, 0, -30)), None, A('LR', [0, -30], [90, -30])),
                            'R': twist_c(SIT34, 32, merge(L('L', 0, 0, 0), L('R', 110, 0, -30)), None, A('LR', [0, -30], [90, -30]))},
       'Rückenlage, Beine gestreckt, Arme neben dem Körper, Ellbogen 90 Grad gebeugt.',
       {'A': 'Rücken am Boden.', 'L': 'Aufgesetzt und nach rechts gedreht, linkes Knie zum rechten Ellbogen.', 'R': 'Nach links gedreht, rechtes Knie zum linken Ellbogen.'},
       'Zwischen den Seiten ablegen.', seq=ALT)
_ht = {'A': sup(CRUNCH, L('LR', [45, -14], [-45, -14], -90), A('LR', [0, -12])),
       'L': sup(merge(CRUNCH, {k: [v if not isinstance(v, list) else v[0], 18, 0] for k, v in CRUNCH.items() if k != 'root'}), L('LR', [45, -14], [-45, -14], -90), merge(A('L', [0, 4]), A('R', [0, -14]))),
       'R': sup(merge(CRUNCH, {k: [v if not isinstance(v, list) else v[0], -18, 0] for k, v in CRUNCH.items() if k != 'root'}), L('LR', [45, -14], [-45, -14], -90), merge(A('R', [0, -4]), A('L', [0, -14])))}
sup_mv('m-heel-touch', _ht, 'Rückenlage, Knie gebeugt, Füße hüftbreit am Boden, Kopf und Schultern leicht angehoben, Arme neben dem Körper knapp über dem Boden.',
       {'A': 'Schultern leicht angehoben, Arme lang.', 'L': 'Seitlich nach links gebeugt, linke Hand zur linken Ferse.', 'R': 'Seitlich nach rechts, rechte Hand zur rechten Ferse.'},
       'Schultern bleiben in der Luft; Seiten im Wechsel.', seq=ALT)
sup_mv('m-reach-up', {'A': sup(FLAT, KNEES, ARMS_OVER), 'B': sup(CRUNCH_HI, KNEES, A('LR', [100, -4]))},
       'Rückenlage, Knie gebeugt, Arme gestreckt über dem Kopf.',
       {'A': 'Arme liegen über dem Kopf.', 'B': 'Oberkörper gehoben, Arme so hoch wie möglich zur Decke gestreckt.'}, 'Langsam ablegen.')
LR_ARMS = ARMS_SIDE
sup_mv('m-leg-raise', {'A': sup(FLAT, LEGS_HOVER, LR_ARMS), 'B': sup(FLAT, LEGS_VERT, LR_ARMS)},
       'Rückenlage, Beine gestreckt und geschlossen, Hände neben dem Körper oder unter dem Gesäß.',
       {'A': 'Fersen schweben knapp über dem Boden.', 'B': 'Gestreckte Beine bis senkrecht angehoben.'},
       'Unterer Rücken bleibt am Boden, Beine langsam senken, ohne abzulegen.', seq=SLOW)
sup_mv('m-reverse-crunch', {'A': sup(FLAT, TABLE, LR_ARMS), 'B': sup(T(0, root=-36, spine=-14, chest=0, head=-6), L('LR', 140, 30, -10), LR_ARMS)},
       'Rückenlage, Arme neben dem Körper, Handflächen am Boden, Oberschenkel senkrecht, Knie 90 Grad gebeugt, Füße zusammen.',
       {'A': 'Tischposition.', 'B': 'Becken eingerollt und vom Boden gehoben, Knie Richtung Brust.'},
       'Arme bleiben am Boden; langsam zurück in die Tischposition.')
CROSSED = L('LR', 90, 0, -40)
sup_mv('m-tuck-crunch', {'A': sup(FLAT, CROSSED, LR_ARMS), 'B': sup(CRUNCH, L('LR', 120, 10, -30), A('LR', [60, -6]))},
       'Rückenlage, Arme neben dem Körper, Beine angehoben mit gekreuzten Füßen, Knie gebeugt.',
       {'A': 'Beine angehoben, Knie gebeugt.', 'B': 'Oberkörper eingerollt, Knie zur Brust; Hände Richtung Knie.'}, 'Langsam öffnen.')
sup_mv('m-leg-pull-in', {'A': sup(FLAT, LEGS_HOVER, LR_ARMS), 'B': sup(FLAT, TUCK, LR_ARMS)},
       'Rückenlage, Beine gestreckt knapp über dem Boden, Hände neben dem Körper.',
       {'A': 'Beine gestreckt, schwebend.', 'B': 'Knie gebeugt, Oberschenkel zur Brust gezogen.'}, 'Beine wieder strecken, ohne sie abzulegen.')
sup_mv('m-bottoms-up', {'A': sup(FLAT, LEGS_FLAT, LR_ARMS), 'B': sup(FLAT, TUCK, LR_ARMS),
                        'C': sup(T(0, root=-40, spine=-20, chest=0, head=-6), L('LR', 100, 100, 90), LR_ARMS)},
       'Rückenlage, Beine gestreckt, Arme seitlich am Boden.',
       {'A': 'Beine liegen gestreckt.', 'B': 'Knie zur Brust gezogen.', 'C': 'Beine senkrecht nach oben gestreckt, Hüfte vom Boden gehoben.'},
       'Langsam zurück über die gebeugten Knie.', seq=[['A', 'B', 16], ['B', 'C', 16], ['C', 'C', 6], ['C', 'B', 18], ['B', 'A', 16], ['A', 'A', 4]])
sup_mv('m-cocoon', {'A': sup(FLAT, LEGS_FLAT, ARMS_OVER), 'B': sup(SIT34, L('LR', 130, 20, -20), A('LR', [70, -10]))},
       'Rückenlage, Beine gestreckt, Arme gestreckt über dem Kopf.',
       {'A': 'Gestreckt liegend.', 'B': 'Knie zur Brust, Becken leicht gehoben, Oberkörper aufgerollt, Arme um die Knie.'}, 'Wieder ganz strecken.')
sup_mv('m-jackknife', {'A': sup(FLAT, LEGS_HOVER, ARMS_OVER), 'B': sup(T(45, root=20, spine=45, chest=50, head=50), L('LR', 50, 50, 40), A('LR', [55, -6]))},
       'Rückenlage, Arme gestreckt über dem Kopf, Beine gestreckt.',
       {'A': 'Gestreckt.', 'B': 'Beine und Arme gleichzeitig gehoben, Hände an den Füßen (V-Form).'}, 'Langsam öffnen.')
sup_mv('m-booklet-crunch', {'A': sup(FLAT, LEGS_HOVER, ARMS_OVER), 'B': sup(T(45, root=20, spine=45, chest=50, head=50), L('LR', 50, 50, 40), A('LR', [55, -6]))},
       'Rückenlage, Beine gestreckt, Medizinball mit gestreckten Armen über dem Kopf.',
       {'A': 'Gestreckt, Ball über dem Kopf.', 'B': 'Oberkörper und Beine gehoben, der Ball an den Füßen (Körper klappt wie ein Buch).'},
       'Langsam öffnen.', hold='both')
sup_mv('m-toe-taps', {'A': sup(FLAT, TABLE, LR_ARMS), 'L': sup(FLAT, merge(L('R', 90, 0, -40), L('L', 45, -45, -40)), LR_ARMS),
                      'R': sup(FLAT, merge(L('L', 90, 0, -40), L('R', 45, -45, -40)), LR_ARMS)},
       'Rückenlage, Arme neben dem Körper, Beine in Tischposition (Hüfte und Knie 90 Grad).',
       {'A': 'Tischposition.', 'L': 'Linker Fuß gesenkt, Zehen tippen den Boden.', 'R': 'Rechter Fuß tippt.'},
       'Unterer Rücken bleibt am Boden, Knie bleibt gebeugt; Beine im Wechsel.', seq=ALT)
sup_mv('m-dead-bug', {'A': sup(FLAT, TABLE, ARMS_UP), 'L': sup(FLAT, merge(L('R', 90, 0, -40), L('L', 10, 10, 0)), merge(A('L', [90, -4]), A('R', [170, -4]))),
                      'R': sup(FLAT, merge(L('L', 90, 0, -40), L('R', 10, 10, 0)), merge(A('R', [90, -4]), A('L', [170, -4])))},
       'Rückenlage, Arme gestreckt zur Decke, Knie 90 Grad gebeugt in der Luft.',
       {'A': 'Arme oben, Beine in Tischposition.', 'L': 'Rechter Arm über den Kopf und linkes Bein gestreckt knapp über den Boden.', 'R': 'Linker Arm und rechtes Bein gestreckt.'},
       'Rücken bleibt am Boden; zurück und Seite wechseln.', seq=ALT)
sup_mv('m-hollow-hold', {'A': sup(FLAT, LEGS_FLAT, ARMS_OVER), 'B': sup(T(0, spine=10, chest=22, head=30), L('LR', 18, 18, 10), A('LR', [160, -4]))},
       'Rückenlage, Arme über dem Kopf, Beine gestreckt.',
       {'A': 'Liegend.', 'B': 'Schultern und gestreckte Beine leicht angehoben, unterer Rücken fest am Boden (flache Banane); gehalten.'},
       'Unterer Rücken bleibt am Boden.', seq=HOLD)
SC_B = T(0, spine=6, chest=14, head=22)
sup_mv('m-scissors', {'A': sup(SC_B, L('LR', 14, 14, 6), LR_ARMS), 'L': sup(SC_B, merge(L('L', [18, -8], [18, -8], 6), L('R', [10, 8], [10, 8], 6)), LR_ARMS),
                      'R': sup(SC_B, merge(L('R', [18, 8], [18, 8], 6), L('L', [10, -8], [10, -8], 6)), LR_ARMS)},
       'Rückenlage, Hände neben bzw. unter dem Gesäß, Schultern leicht angehoben, gestreckte Beine knapp über dem Boden.',
       {'A': 'Beine nebeneinander schwebend.', 'L': 'Linkes Bein über das rechte gekreuzt.', 'R': 'Rechtes Bein oben gekreuzt.'},
       'Beine berühren den Boden nicht; zügig im Wechsel.', seq=[['A', 'L', 10], ['L', 'R', 14], ['R', 'L', 14], ['L', 'R', 14], ['R', 'A', 10]])
sup_mv('m-leg-wheel', {'A': sup(FLAT, L('LR', 80, 80, 60), LR_ARMS), 'B': sup(FLAT, L('LR', [90, 8], [90, 8], 60), LR_ARMS),
                       'C': sup(FLAT, L('LR', 100, 100, 70), LR_ARMS), 'D': sup(FLAT, L('LR', [90, -8], [90, -8], 60), LR_ARMS)},
       'Rückenlage, Beine mit geschlossenen Knien senkrecht nach oben, Arme neben dem Körper.',
       {'A': 'Knie leicht Richtung Füße.', 'B': 'Knie nach links.', 'C': 'Knie Richtung Kopf.', 'D': 'Knie nach rechts.'},
       'Kleine Kreise, der untere Rücken bleibt am Boden.', seq=[['A', 'B', 10], ['B', 'C', 10], ['C', 'D', 10], ['D', 'A', 10]] * 2)
sup_mv('m-draw-in', {'A': sup(FLAT, KNEES, LR_ARMS), 'B': sup(T(0, spine=-3, head=-6), KNEES, LR_ARMS)},
       'Rückenlage, Knie gebeugt, Füße flach am Boden, Arme neben dem Körper.',
       {'A': 'Entspannt liegend.', 'B': 'Bauchnabel sanft Richtung Wirbelsäule gezogen (bzw. Bauchwand fest angespannt), ruhig weiteratmen; gehalten.'},
       'Becken und Rücken bewegen sich nicht.', seq=HOLD)
sup_mv('m-abdominal-press', {'A': sup(FLAT, TABLE, LR_ARMS), 'B': sup(CRUNCH, TABLE, armsf=hands_c((0.42, -0.25, 0.13), (0, -0.4, 1), hand=(1, -0.3, 0)))},
       'Rückenlage, Hüfte und Knie 90 Grad gebeugt (Tischposition).',
       {'A': 'Tischposition.', 'B': 'Hände drücken kräftig gegen die Knie, die Knie ziehen dagegen; etwa 10 s statisch gehalten.'},
       'Keine sichtbare Bewegung während des Drückens.', seq=HOLD)
ANKLE = [{'t': 'line', 'from': [0, -1.25, 0.12], 'to': 'footL', 'r': 0.01}, box([0, -1.35, 0.5], [0.15, 0.1, 0.5], DARK)]
sup_mv('m-cable-reverse-crunch', {'A': sup(FLAT, TABLE, LR_ARMS), 'B': sup(T(0, root=-30, spine=-10, chest=0, head=-6), L('LR', 140, 30, -10), LR_ARMS)},
       'Rückenlage mit den Füßen zum unteren Kabelzug, Fußschlaufe an den Knöcheln, Oberschenkel senkrecht, Knie 90 Grad.',
       {'A': 'Tischposition gegen den Zug.', 'B': 'Knie Richtung Brust gezogen, Becken leicht vom Boden gerollt.'}, 'Langsam zurück.',
       props=ANKLE, extra={'equip': {'cable': ANKLE}})


# ---------- Sitzen am Boden ----------
SIT_AN = ['root', [0, 0.1, 0.12]]
SIT_CAM = {'cam': [2.5, -2.5, 1.4], 'target': [0, -0.15, 0.4], 'lens': 40}


def sit_mv(mid, poses, start, txt, ruhig, seq=None, props=None, boden=SITZT, cam=SIT_CAM, hold='none', extra=None, an=SIT_AN, ground='floor'):
    mv(mid, poses, an, cam, hold=hold, props=props, seq=seq, extra=extra, ground=ground, spec=(start, txt, ruhig, boden))


def seat_t(lean, tw=0, side_=0):
    """Oberkörper sitzend zurückgelehnt (lean > 0 = nach hinten), Drehung tw (+ = links) mit Schlüsselbeinen."""
    return merge(T(-lean, twist=tw, side_=side_, root=-lean - 10), side('clav', [0, 0, tw]))


def sitp(lean, legs, armsf=None, arms=None, tw=0):
    p = merge(seat_t(lean, tw), legs, arms or A('LR', [20, -10]))
    return armsf(p, SIT_AN) if armsf else p


FEET_UP = L('LR', 120, 35, 20)           # Knie gebeugt, Füße schweben
BALL_C = hands_c((0.32, -0.18, 0.04), (0, -1, 0.4), hand=(1, 0, 0))
sit_mv('m-russian-twist', {'A': sitp(40, FEET_UP, BALL_C), 'L': sitp(40, FEET_UP, BALL_C, tw=42), 'R': sitp(40, FEET_UP, BALL_C, tw=-42)},
       'Am Boden sitzen, Knie gebeugt, Oberkörper etwa 45 Grad zurückgelehnt, Füße angehoben, Hände bzw. Medizinball vor der Brust.',
       {'A': 'Oberkörper zur Mitte.', 'L': 'Oberkörper mit Händen bzw. Ball nach links gedreht, Ball neben der Hüfte.', 'R': 'Nach rechts gedreht.'},
       'Rücken bleibt gerade, die Beine bleiben ruhig in der Luft; Seiten im Wechsel.', seq=ALT)
FLOOR_T = hands_c((0.42, -0.42, 0.05), (0, -1, 0.3), hand=(1, -0.4, 0))
sit_mv('m-core-rotation', {'A': sitp(35, FEET_UP, BALL_C), 'L': sitp(35, FEET_UP, FLOOR_T, tw=55), 'R': sitp(35, FEET_UP, FLOOR_T, tw=-55)},
       'Am Boden sitzen, leicht zurückgelehnt, Knie gebeugt, Füße vom Boden gehoben.',
       {'A': 'Hände vor dem Körper.', 'L': 'Rumpf nach links gedreht, Hände berühren neben der linken Hüfte den Boden.', 'R': 'Nach rechts, Hände am Boden neben der rechten Hüfte.'},
       'Füße bleiben in der Luft.', seq=ALT)
LEGS_X = merge(L('L', [70, 6], [70, 6], 40), L('R', [72, -2], [72, -2], 40))
PLATE_C = hands_c((0.34, -0.12, 0.0), (0, -1, 0.5), hand=(0, 0, 1))
sit_mv('m-plate-twist', {'A': sitp(30, LEGS_X, PLATE_C), 'L': sitp(30, LEGS_X, PLATE_C, tw=45), 'R': sitp(30, LEGS_X, PLATE_C, tw=-45)},
       'Am Boden sitzen, Oberkörper leicht zurückgelehnt, Beine gestreckt, an den Knöcheln gekreuzt und angehoben; Hantelscheibe mit beiden Händen vor dem Bauch.',
       {'A': 'Scheibe vor dem Bauch.', 'L': 'Rumpf nach links gedreht, Scheibe neben der linken Hüfte.', 'R': 'Nach rechts gedreht.'},
       'Beine bleiben angehoben; Seiten im Wechsel.', seq=ALT, hold='both', extra={'equip': {'other': [{'t': 'plate'}], 'plate': [{'t': 'plate'}]}})
BEHIND = lambda p, an, near=None: B.hands_w(p, an, [0.2, 0.32, 0.012], (0.5, 1, 0.2), hand=[0.1, 0.5, -1], near=near)
sit_mv('m-seated-knee-tuck', {'A': sitp(30, L('LR', 80, 80, 30), BEHIND), 'B': sitp(30, L('LR', 135, 20, 10), BEHIND)},
       'Am Boden sitzen, Hände etwas hinter dem Körper aufgestützt, Oberkörper leicht zurückgelehnt, Beine gestreckt angehoben.',
       {'A': 'Beine gestreckt nach vorn, schwebend.', 'B': 'Knie zur Brust gezogen.'}, 'Füße berühren den Boden nicht.')
sit_mv('m-corkscrew', {'A': sitp(30, L('LR', 80, 80, 30), BEHIND), 'L': sitp(30, L('LR', [130, 22], [20, 22], 10), BEHIND),
                       'R': sitp(30, L('LR', [130, -22], [20, -22], 10), BEHIND)},
       'Am Boden sitzen, Hände hinter dem Körper aufgestützt, Beine angehoben.',
       {'A': 'Beine nach vorn gestreckt.', 'L': 'Knie zusammen schräg zur linken Seite herangezogen.', 'R': 'Knie schräg zur rechten Seite.'},
       'Oberkörper bleibt ruhig; Seiten im Wechsel.', seq=ALT)
# L-Sit: Arme gestreckt neben der Hüfte, Gesäß schwebt (tiefster Punkt sind die Hände)
LS_ARMS = merge(A('LR', [-4, -4], [-4, -4], [80, -4]), side('clav', [0, 28, 0]))  # Schultern nach unten gedrückt
LS_T = T(22, head=14)
sit_mv('m-l-sit', {'A': merge(T(4, head=0), L('LR', 90, 90, 0), A('LR', [10, -6], [10, -6], [70, -6])), 'B': merge(LS_T, L('LR', 97, 97, 0), LS_ARMS)},
       'Am Boden oder an Parallettes sitzen, Hände neben den Hüften, Arme gestreckt, Beine gestreckt nach vorn.',
       {'A': 'Sitzen, Hände neben der Hüfte.', 'B': 'Körper auf gestreckten Armen gehoben, gestreckte Beine waagrecht (L-Form); gehalten.'},
       'Schultern nach unten gedrückt, Beine bleiben waagrecht.', seq=HOLD, boden='Nur die Hände berühren den Boden; nichts sinkt ein.')
sit_mv('m-l-sit-tuck', {'A': merge(T(4, head=0), L('LR', 90, 90, 0), A('LR', [10, -6], [10, -6], [70, -6])), 'B': merge(LS_T, L('LR', 140, 55, 0), LS_ARMS)},
       'Hände neben den Hüften am Boden oder auf Parallettes, Arme gestreckt.',
       {'A': 'Ausgangslage mit gestreckten Armen.', 'B': 'Gesäß gehoben, Knie zur Brust gezogen, Füße schweben; gehalten.'},
       'Arme bleiben durchgedrückt.', seq=HOLD, boden='Nur die Hände berühren den Boden.')
sit_mv('m-l-sit-straddle', {'A': merge(T(10), L('LR', [90, -40], [90, -40], 0), A('LR', [12, 14], [12, 14], [70, 14])),
                            'B': merge(LS_T, L('LR', [97, -42], [97, -42], 0), A('LR', [-4, 10], [-4, 10], [80, 10]), side('clav', [0, 28, 0]))},
       'Mit weit gegrätschten, gestreckten Beinen sitzen, Hände zwischen den Beinen am Boden.',
       {'A': 'Sitzend gegrätscht.', 'B': 'Ganzer Körper auf gestreckten Armen gehoben, Beine waagrecht gegrätscht; gehalten.'},
       'Beine bleiben waagrecht.', seq=HOLD, boden='Nur die Hände berühren den Boden.')
sit_mv('m-l-sit-feet', {'A': merge(T(4, head=0), L('LR', 90, 90, 0), A('LR', [10, -6], [10, -6], [70, -6])), 'B': merge(T(18, head=10), L('LR', 86, 86, 0), A('LR', [-4, -4], [-4, -4], [80, -4]), side('clav', [0, 24, 0]))},
       'Mit gestreckten Beinen sitzen, Hände neben den Hüften.',
       {'A': 'Sitzend.', 'B': 'Gesäß auf gestreckten Armen gehoben, Fersen bleiben leicht am Boden; gehalten.'}, 'Schultern nach unten.',
       seq=HOLD, boden='Hände und Fersen am Boden.')
# Reverse Plank: gerader Körper rücklings, Hände hinter der Hüfte, Fersen am Boden
def _rp(g=-66):
    p = tilt(merge(T(0, head=-25), L('LR', 0, 0, 30)), gx=g)
    for k in 'LR':
        sx = 1 if k == 'L' else -1
        for b in ('upperarm', 'forearm'):
            p[b + k] = point(b + k, [sx * 0.05, 0.08, -1])
        p['hand' + k] = point('hand' + k, [0, -1, -0.15])
    return p


_rpa = merge(T(-30, root=-70), L('LR', 90, 90, 20), A('LR', [-20, -6], [-20, -6], [-70, -6]))
sit_mv('m-reverse-plank', {'A': _rpa, 'B': _rp()},
       'Mit gestreckten Beinen sitzen, Hände hinter den Hüften, Finger zu den Füßen.',
       {'A': 'Sitzend, Hände hinter dem Körper.', 'B': 'Hüfte gehoben, Schultern, Hüfte und Fersen in einer Linie, Arme gestreckt; gehalten.'},
       'Gesäß angespannt.', seq=HOLD, boden='Hände und Fersen am Boden; nichts sinkt ein.')

# ---------- Auf der Bank ----------
BENCH_SEAT = ['root', [0, 0.05, 0.52]]
BS_PROPS = [B.box([0, 0.25, 0.22], [0.16, 0.45, 0.22], MID)]
BS_HANDS = lambda p, an, near=None: B.hands_w(p, an, [0.2, 0.2, 0.46], (0.5, 1, 0.3), hand=[0, 0, -1], near=near)
mv('m-bench-leg-tuck', {'A': merge(seat_t(45), L('LR', 80, 80, 20)), 'B': merge(seat_t(40), L('LR', 130, 25, 10))}, BENCH_SEAT, SIT_CAM, ground='none',
   props=BS_PROPS, seq=UP, spec=('Quer am Ende einer Flachbank sitzen, Hände fassen die Bank seitlich, Oberkörper etwa 45 Grad zurückgelehnt, Beine gestreckt knapp unter der Waagrechten.',
                                 {'A': 'Beine gestreckt nach vorn.', 'B': 'Knie zur Brust gezogen, Oberkörper kommt etwas nach vorn.'},
                                 'Füße berühren den Boden nicht; Beine langsam wieder strecken.', 'Gesäß sitzt auf der Bank; nichts sinkt ein.'))
for k in ('A', 'B'):
    M['m-bench-leg-tuck']['poses'][k] = BS_HANDS(M['m-bench-leg-tuck']['poses'][k], BENCH_SEAT)


# ---------- Stütz (Hände bzw. Unterarme und Fußspitzen am Boden) ----------
import druecken as D  # noqa: E402

PL_AN = ['toes', [0, 0.75, 0.065]]
PL_CAM = {'cam': [2.6, -2.2, 1.35], 'target': [0, 0.15, 0.35], 'lens': 40}
STUETZ = 'Hände bzw. Unterarme und Fußballen am Boden; nichts sinkt ein.'
ROOT0 = ['root', [0, 0, 0]]


def to_root(p, an):
    """Pose mit beliebigem Anker in eine Pose mit Anker ROOT0 umrechnen (Lage bleibt gleich)."""
    q = {k: v for k, v in p.items() if k not in ('dx', 'dy', 'dz')}
    r = fk(p, an)['root'][1]
    return dict(q, dx=r[0], dy=r[1], dz=r[2])


def hi_plank(extra=None, an=PL_AN, base=D.STRAIGHT, half=0.16, depth=D.ARM_LEN, hz=0.072, hands=True, pole=D.POLE_PUSH_TUCK, hy=0.0):
    body, q = D.plank(depth, hz, an, base=base, extra=extra)
    if hands:
        body = D.with_hands(body, an, [half, q[1] + hy, hz], [-half, q[1] + hy, hz], pole)
    return to_root(body, an)


def fo_plank(extra=None, an=PL_AN, base=D.STRAIGHT, sides='LR'):
    body, q = D.plank(0.29, 0.07, an, base=base, extra=extra)
    for k, sx in (('L', 1), ('R', -1)):
        if k in sides:
            body['upperarm' + k] = point('upperarm' + k, [sx * 0.03, 0, -1])
            body['forearm' + k] = point('forearm' + k, [-sx * 0.12, -1, 0.0])
            body['hand' + k] = point('hand' + k, [-sx * 0.15, -1, -0.12])
    return to_root(body, an)


def pl_mv(mid, poses, start, txt, ruhig, seq=None, props=None, boden=STUETZ, cam=PL_CAM, hold='none', extra=None, ground='clamp'):
    mv(mid, poses, ROOT0, cam, hold=hold, props=props, seq=seq, extra=extra, ground=ground, spec=(start, txt, ruhig, boden))


def lift_leg(base, k, deg=14):
    return merge(base, leg(-deg, -deg, 0, sides=k))


_fp = fo_plank()
_hp = hi_plank()
pl_mv('m-plank', {'A': _fp, 'B': _fp}, 'Unterarmstütz: Ellbogen unter den Schultern, Unterarme parallel am Boden, Zehenspitzen aufgestellt.',
      {'A': 'Körper von Kopf bis Fersen in einer geraden Linie, Bauch, Gesäß und Beine angespannt.', 'B': 'Position gehalten, die Hüfte sinkt nicht ein und steht nicht hoch.'},
      'Ganz ruhig halten.', seq=[['A', 'B', 70], ['B', 'A', 70]])
pl_mv('m-plank-high', {'A': _hp, 'B': _hp}, 'Hoher Stütz: Hände schulterbreit unter den Schultern, Arme gestreckt, Zehenspitzen aufgestellt.',
      {'A': 'Kopf, Rumpf und Beine in einer Linie.', 'B': 'Position gehalten.'}, 'Ganz ruhig halten.', seq=[['A', 'B', 70], ['B', 'A', 70]])
_fr = dict(_fp)
for b in ('upperarm', 'forearm', 'hand'):
    _fr[b + 'L'] = point(b + 'L', [0.02, -1, 0.04])
_frr = dict(_fp)
for b in ('upperarm', 'forearm', 'hand'):
    _frr[b + 'R'] = point(b + 'R', [-0.02, -1, 0.04])
pl_mv('m-plank-reach', {'A': _fp, 'L': _fr, 'R': _frr}, 'Unterarmstütz, Blick zum Boden, Körper gerade.',
      {'A': 'Unterarmstütz.', 'L': 'Linker Arm gestreckt nach vorn gehoben; kurz gehalten.', 'R': 'Rechter Arm nach vorn gehoben.'},
      'Becken und Rumpf bleiben ruhig; Arme im Wechsel.', seq=ALT)
AN_L = ['footL', [0.1, 0.75, 0.065]]
AN_R = ['footR', [-0.1, 0.75, 0.065]]
pl_mv('m-plank-leg-lift', {'A': fo_plank(an=AN_L), 'R': fo_plank(an=AN_L, base=lift_leg(D.STRAIGHT, 'R')),
                           'L': fo_plank(an=AN_R, base=lift_leg(D.STRAIGHT, 'L'))},
      'Unterarmstütz, Körper gerade.', {'A': 'Unterarmstütz.', 'R': 'Rechtes Bein gestreckt einige Zentimeter gehoben; kurz gehalten.', 'L': 'Linkes Bein gehoben.'},
      'Becken bleibt waagrecht und dreht nicht weg; Beine im Wechsel.', seq=[['A', 'R', 18], ['R', 'R', 10], ['R', 'A', 18], ['A', 'L', 18], ['L', 'L', 10], ['L', 'A', 18]])
WIDE = merge(D.STRAIGHT, leg(0, 0, 0, spread=-14))
pl_mv('m-plank-jacks', {'A': _hp, 'B': hi_plank(base=WIDE)}, 'Hoher Stütz, Hände unter den Schultern, Füße zusammen.',
      {'A': 'Füße geschlossen.', 'B': 'Beide Füße gleichzeitig weit auseinandergesprungen.'}, 'Hüfte bleibt auf Schulterhöhe; zügig im Wechsel.',
      seq=[['A', 'B', 8], ['B', 'B', 3], ['B', 'A', 8], ['A', 'A', 3]] * 3)
pl_mv('m-plank-up-down', {'A': _fp, 'B': _hp}, 'Unterarmstütz, Körper gerade, Füße etwas breiter.',
      {'A': 'Auf beiden Unterarmen.', 'B': 'Nacheinander beide Hände unter die Schultern gesetzt und die Arme gestreckt: hoher Stütz.'},
      'Hüfte bleibt ruhig; Arm für Arm wieder auf die Unterarme, die führende Seite wechselt.', seq=[['A', 'B', 26], ['B', 'B', 6], ['B', 'A', 26], ['A', 'A', 6]])
FEET_W = merge(D.STRAIGHT, leg(0, 0, 0, spread=-8))
_st = hi_plank(base=FEET_W)
def _tap(k):
    sx = 1 if k == 'L' else -1
    return B.arms_c(dict(_st), ROOT0, (0.07, -0.02, -0.17), (0.2, -1, 0.6), hand=(0, 0, -1), sides=k)
pl_mv('m-shoulder-taps', {'A': _st, 'L': _tap('L'), 'R': _tap('R')}, 'Hoher Stütz, Füße etwas breiter als hüftbreit.',
      {'A': 'Hoher Stütz.', 'L': 'Linke Hand tippt auf die rechte Schulter.', 'R': 'Rechte Hand tippt auf die linke Schulter.'},
      'Hüfte schaukelt nicht; im Wechsel.', seq=ALT)
PIKE = merge(D.STRAIGHT, leg(40, 40, 0))
pl_mv('m-butt-ups', {'A': _fp, 'B': fo_plank(base=PIKE)}, 'Unterarmstütz, Ellbogen 90 Grad gebeugt, Rücken leicht rund.',
      {'A': 'Unterarmstütz.', 'B': 'Gesäß Richtung Decke gehoben (Pike), Bauch angespannt.'}, 'Kontrolliert zurück in den Unterarmstütz.')

# Rudern im Stütz (Hände auf Kurzhanteln bzw. Kettlebells)
FEET_RR = merge(D.STRAIGHT, leg(0, 0, 0, spread=-12))
_rr = hi_plank(base=FEET_RR, hz=0.13, half=0.17)


def _row(k, near=None):
    sx = 1 if k == 'L' else -1
    sh = fk(_rr, ROOT0)['upperarm' + k][0]
    return B.hands_w(dict(_rr), ROOT0, [sx * 0.2, sh[1] + 0.28, 0.34], (sx * 0.1, 1, 0.5), hand=[0, 0, -1], sides=k, near=near)


pl_mv('m-renegade-row', {'A': _rr, 'L': _row('L'), 'R': _row('R')},
      'Hoher Stütz auf zwei Kurzhanteln bzw. Kettlebells (Griffe schulterbreit), Füße breit, Körper gerade.',
      {'A': 'Stütz auf beiden Gewichten.', 'L': 'Linkes Gewicht zur Hüfte gerudert, Ellbogen nah am Körper; der rechte Arm stützt.', 'R': 'Rechtes Gewicht zur Hüfte gerudert.'},
      'Die Hüfte dreht nicht mit; Gewicht kontrolliert abstellen, im Wechsel.', seq=ALT, hold='both',
      boden='Gewichte und Fußballen am Boden; nichts sinkt ein.')
_r1 = hi_plank(base=FEET_RR, hz=0.13, half=0.17)
pl_mv('m-plank-row-one', {'A': _rr, 'B': _row('R')}, 'Hoher Stütz, die rechte Hand greift eine Kettlebell am Boden, Füße etwas breiter.',
      {'A': 'Stütz, rechte Hand an der Kettlebell.', 'B': 'Kettlebell zur Hüfte gerudert, Ellbogen nah am Körper.'},
      'Hüfte dreht nicht; nach dem Satz Seite wechseln.', hold='R', boden='Linke Hand, Kettlebell und Fußballen am Boden.')


# Bärenstand-Varianten (Knie schweben) und Vierfüßler
def bear_t(lean=84, back=None, head=74, hip=(0.0, 0.0, 0.5), feet_y=0.42, knee_dir=(0, -1, -0.15), near=None, legs=None):
    p, an = B.body(hip, lean, back=back, head=head)
    for k, sx in (('L', 1), ('R', -1)):
        if legs and k in legs:
            continue
        p.update(B.stand_on(p, an, k, [sx * 0.14, feet_y, 0.125], knee_dir, foot=B.TOE_PLANK))
    if legs:
        p = merge(p, legs)
    sl, _ = B.shoulders(p, an)
    p = B.hands_w(p, an, [0.17, sl[1], 0.072], (0, 0.3, 1), hand=B.FL, near=near)
    return dict(p, **B._shift(an))


pl_mv('m-cat-plank', {'A': B.quad(), 'B': bear_t(back=108, head=120)}, 'Vierfüßlerstand, Hände unter den Schultern, Knie unter den Hüften.',
      {'A': 'Vierfüßlerstand.', 'B': 'Knie wenige Zentimeter vom Boden gelöst, Rücken wie eine Katze rund nach oben gedrückt, Schultern nach hinten geschoben; kurz gehalten.'},
      'Hände bleiben am Platz.', cam={'cam': [-2.6, -2.2, 1.5], 'target': [0, -0.2, 0.35], 'lens': 42}, seq=SLOW,
      boden='Hände und Fußballen (bzw. in der Ausgangslage Knie) am Boden.')


def grips(p):
    from lib import grip_at
    return grip_at(p, ROOT0, 'L'), grip_at(p, ROOT0, 'R')


def legs_w(p, dirs):
    """Beinknochen auf Weltrichtungen: dirs = {'thighL': (x, y, z), ...}."""
    q = dict(p)
    for b, d in dirs.items():
        q[b] = point(b, list(d))
    return q


def body_to(hands_from, hip, lean, feet, knee=(0, -1, -0.3), foot=B.TOE_PLANK, head=None, twist=0, back=None, pole_h=(0, 0.3, 1), sides='LR', near=None):
    """Rumpf über Hüfte und Neigung; Sprunggelenke auf feet (links, rechts); Hände auf die Griffpunkte einer anderen Pose."""
    p, an = B.body(hip, lean, back=back, head=lean - 10 if head is None else head, twist=twist)
    for k, t in zip('LR', feet):
        if t is not None:
            p.update(B.stand_on(p, an, k, list(t), knee, foot=foot))
    gl, gr = grips(hands_from)
    hz = gl[2]
    p = B.hands_w(p, an, gl, pole_h, tr=gr, hand=B.FL, near=near, sides=sides)
    return dict(p, **B._shift(an))


_hpA = hi_plank(an=AN_R)
_sp_l = to_root(D.plank(D.ARM_LEN, 0.072, AN_R, extra={'thighL': point('thighL', [0.6, -0.75, -0.15]), 'shinL': point('shinL', [0.15, 0.95, 0.05]),
                                                        'footL': point('footL', [0.1, 0.4, -0.9])})[0], AN_R)
_sp_l = D.with_hands(_sp_l, ROOT0, *grips(_hpA), D.POLE_PUSH_TUCK)
_hpB = hi_plank(an=AN_L)
_sp_r = to_root(D.plank(D.ARM_LEN, 0.072, AN_L, extra={'thighR': point('thighR', [-0.6, -0.75, -0.15]), 'shinR': point('shinR', [-0.15, 0.95, 0.05]),
                                                        'footR': point('footR', [-0.1, 0.4, -0.9])})[0], AN_L)
_sp_r = D.with_hands(_sp_r, ROOT0, *grips(_hpB), D.POLE_PUSH_TUCK)
pl_mv('m-spider-knee', {'A': _hpA, 'L': _sp_l, 'R': _sp_r}, 'Hoher Stütz, Hände unter den Schultern, Füße zusammen, Körper gerade.',
      {'A': 'Stütz.', 'L': 'Linkes Knie seitlich außen zum linken Ellbogen gezogen, Fuß schwebt.', 'R': 'Rechtes Knie zum rechten Ellbogen.'},
      'Hüfte bleibt tief und ruhig; Beine im Wechsel.', seq=ALT)
_bw_l = to_root(D.plank(D.ARM_LEN, 0.072, AN_R, extra={'thighL': point('thighL', [-0.4, -0.85, -0.35]), 'shinL': point('shinL', [0.3, 0.75, 0.0]),
                                                        'footL': point('footL', [0.1, 0.4, -0.9])})[0], AN_R)
_bw_l = D.with_hands(_bw_l, ROOT0, *grips(_hpA), D.POLE_PUSH_TUCK)
_bw_r = to_root(D.plank(D.ARM_LEN, 0.072, AN_L, extra={'thighR': point('thighR', [0.4, -0.85, -0.35]), 'shinR': point('shinR', [-0.3, 0.75, 0.0]),
                                                        'footR': point('footR', [-0.1, 0.4, -0.9])})[0], AN_L)
_bw_r = D.with_hands(_bw_r, ROOT0, *grips(_hpB), D.POLE_PUSH_TUCK)
pl_mv('m-knee-slide-cross', {'A': _hpA, 'L': _bw_l, 'R': _bw_r}, 'Hoher Stütz, Hände unter den Schultern.',
      {'A': 'Stütz.', 'L': 'Linkes Knie quer unter dem Körper zum rechten Arm geführt, Becken eingerollt.', 'R': 'Rechtes Knie quer zum linken Arm.'},
      'Hände bleiben am Platz; im Wechsel zurück in den Stütz.', seq=ALT)
_jp = body_to(_hp, (0.0, -0.02, 0.8), 105, ([0.13, 0.2, 0.12], [-0.13, 0.2, 0.12]), knee=(0, -1, 0.1), head=95)
pl_mv('m-plank-jump-in', {'A': _hp, 'B': _jp}, 'Hoher Stütz, Hände unter den Schultern, Füße hüftbreit.',
      {'A': 'Hoher Stütz.', 'B': 'Beide Füße gleichzeitig nach vorn Richtung Hände gesprungen, Knie gebeugt, Hüfte hoch.'},
      'Sofort zurück in den Stütz springen; die Hände bleiben am Platz.', seq=[['A', 'B', 10], ['B', 'B', 3], ['B', 'A', 10], ['A', 'A', 4]] * 3)


def side_hi(k='L', lift=0):
    """Seitstütz auf der gestreckten Hand (k), oberer Arm zur Decke."""
    p, an = B.body((0.0, 0.0, 0.9), 0, head=0, side_=lift)
    p = B.legs_dir(p, [0, 0, -1], foot=[0.1, -1, -0.05])
    g = 63
    p = tilt(p, gy=g if k == 'L' else -g)
    o, u = k, ('R' if k == 'L' else 'L')
    so = 1 if k == 'L' else -1
    for b in ('upperarm', 'forearm'):
        p[b + o] = point(b + o, [0, 0, -1])
        p[b + u] = point(b + u, [0, 0, 1])
    p['hand' + o] = point('hand' + o, [0, -1, -0.1])
    p['hand' + u] = point('hand' + u, [0, 0, 1])
    return dict(p, **B._shift(an))


_pb = to_root(D.plank(0.3, 0.072, PL_AN)[0], PL_AN)
_pb = D.with_hands(_pb, ROOT0, *grips(_hp), D.POLE_PUSH)
pl_mv('m-pushup-side-plank', {'A': _hp, 'B': _pb, 'L': side_hi('L'), 'R': side_hi('R')},
      'Hoher Stütz, Hände knapp schulterbreit, Körper gerade.',
      {'A': 'Hoher Stütz.', 'B': 'Liegestütz: Brust knapp über dem Boden.', 'L': 'Körper auf die linke Hand in den Seitstütz gedreht, rechter Arm zur Decke.',
       'R': 'Nach dem nächsten Liegestütz auf die rechte Hand gedreht, linker Arm zur Decke.'},
      'Körper bleibt eine gerade Linie; Seiten im Wechsel.', ground='floor',
      seq=[['A', 'B', 14], ['B', 'A', 14], ['A', 'L', 18], ['L', 'L', 8], ['L', 'A', 18], ['A', 'B', 14], ['B', 'A', 14], ['A', 'R', 18], ['R', 'R', 8], ['R', 'A', 18]])
# Füße auf dem Gymnastikball
BALL_AN = ['toes', [0, 0.82, 0.6]]
_fb = hi_plank(an=BALL_AN)
_fb_l = dict(_fb)
_fb_l.update(B.stand_on(_fb_l, ROOT0, 'L', [0.42, 0.72, 0.125], (0.3, -1, 0), foot=B.TOE_PLANK))
_fb_r = dict(_fb)
_fb_r.update(B.stand_on(_fb_r, ROOT0, 'R', [-0.42, 0.72, 0.125], (-0.3, -1, 0), foot=B.TOE_PLANK))
BALL_LOC = [{'t': 'ball', 'r': 0.3, 'loc': [0, 0.86, 0.3]}]
pl_mv('m-plank-ball-tap', {'A': _fb, 'L': _fb_l, 'R': _fb_r}, 'Hoher Stütz mit den Füßen auf einem Gymnastikball, Hände unter den Schultern.',
      {'A': 'Stabil auf Ball und Händen.', 'L': 'Linker Fuß seitlich vom Ball gelöst und tippt den Boden an.', 'R': 'Rechter Fuß tippt den Boden an.'},
      'Rumpf bleibt ruhig; Fuß zurück auf den Ball, im Wechsel.', seq=ALT, props=BALL_LOC, boden='Hände am Boden, Füße auf dem Ball; nichts sinkt ein.')
# Knieanziehen mit den Schienbeinen auf dem Ball
SHIN_AN = ['ankles', [0, 0.85, 0.52]]
_bp = hi_plank(an=SHIN_AN)
_bp = legs_w(_bp, {'footL': (0, 0.45, -0.9), 'footR': (0, 0.45, -0.9)})
_bp2 = body_to(_bp, (0.0, -0.02, 0.82), 108, ([0.1, 0.46, 0.52], [-0.1, 0.46, 0.52]), knee=(0, -1, -0.1), foot=[0, 0.45, -0.9], head=95)
BALL_SHIN = [{'t': 'ball', 'r': 0.3, 'at': 'shinL', 'off': [-0.1, 0.05, -0.33]}]
pl_mv('m-ball-pull-in', {'A': _bp, 'B': _bp2}, 'Liegestützposition, Hände schulterbreit am Boden, die Schienbeine liegen auf einem Gymnastikball, Beine gestreckt.',
      {'A': 'Gerader Körper, Schienbeine auf dem Ball.', 'B': 'Knie zur Brust gezogen, der Ball rollt unter den Schienbeinen nach vorn, Hüfte geht leicht hoch.'},
      'Hände bleiben am Platz; Beine wieder strecken.', props=BALL_SHIN, boden='Hände am Boden, Schienbeine auf dem Ball.')
# Füße in den Schlaufen eines Schlingentrainers
STRAP_AN = ['toes', [0, 0.82, 0.32]]
STRAPS = [{'t': 'line', 'from': [0.06, 1.0, 2.3], 'to': 'footL', 'r': 0.012}, {'t': 'line', 'from': [-0.06, 1.0, 2.3], 'to': 'footR', 'r': 0.012}]
_tp = hi_plank(an=STRAP_AN)
_tp2 = body_to(_tp, (0.0, 0.0, 0.72), 102, ([0.12, 0.38, 0.3], [-0.12, 0.38, 0.3]), knee=(0, -1, -0.4), foot=[0, 0.3, -0.95], head=92)
_to_l = body_to(_tp, (0.0, 0.0, 0.72), 102, ([-0.1, 0.38, 0.3], [-0.28, 0.38, 0.3]), knee=(-0.5, -1, -0.4), foot=[0, 0.3, -0.95], head=92, twist=-15)
_to_r = body_to(_tp, (0.0, 0.0, 0.72), 102, ([0.28, 0.38, 0.3], [0.1, 0.38, 0.3]), knee=(0.5, -1, -0.4), foot=[0, 0.3, -0.95], head=92, twist=15)
TRX_B = 'Hände am Boden, Füße hängen in den Schlaufen; nichts sinkt ein.'
pl_mv('m-trx-knee-tuck', {'A': _tp, 'B': _tp2}, 'Liegestützposition mit dem Rücken zum Ankerpunkt, Füße in den Schlaufen, Hände unter den Schultern.',
      {'A': 'Gerader Körper, Füße in den Schlaufen.', 'B': 'Knie zur Brust gezogen, Hüfte bleibt tief.'}, 'Beine wieder strecken, Hüfte hängt nicht durch.',
      props=STRAPS, boden=TRX_B)
pl_mv('m-trx-oblique', {'A': _tp, 'L': _to_l, 'R': _to_r}, 'Hoher Stütz, Füße in den Schlaufen des Schlingentrainers, Hände unter den Schultern.',
      {'A': 'Gerader Körper.', 'L': 'Knie schräg zum rechten Ellbogen gezogen.', 'R': 'Knie schräg zum linken Ellbogen gezogen.'},
      'Zwischen den Seiten zurück in die gestreckte Position.', props=STRAPS, seq=ALT, boden=TRX_B)
# Seitstütz
SB_CAM = {'cam': [0.6, -3.4, 1.2], 'target': [0, 0, 0.3], 'lens': 40}
pl_mv('m-side-plank-dip', {'A': B.side_bridge(0), 'B': B.side_bridge(26)}, 'Seitstütz auf dem linken Unterarm, Ellbogen unter der Schulter, Beine gestreckt übereinander.',
      {'A': 'Hüfte oben, Körper gerade.', 'B': 'Hüfte langsam Richtung Boden gesenkt, ohne abzulegen.'},
      'Wieder über die gerade Linie anheben; nach dem Satz Seite wechseln.', cam=SB_CAM, ground='floor',
      boden='Unterarm und Außenkante des unteren Fußes am Boden.')


# ---------- Rollouts ----------
import math as _m
from lib import fk as _fk
ARM_R = 0.293 + 0.248 + 0.155 * 0.45   # Schulter bis Griff
KN_CAM = {'cam': [2.6, -2.4, 1.4], 'target': [0, -0.3, 0.3], 'lens': 40}


def arms_to(p, an, gz, x=0.16, slack=0.985, pole=(0, 0.4, 1), hand=None):
    """Gestreckte Arme vom Schultergelenk nach vorn unten bis zur Griffhöhe gz (Rad, Stange am Boden)."""
    r = _fk(p, an)
    tg = []
    for k in 'LR':
        s = r['upperarm' + k][0]
        d = ARM_R * slack
        dy = _m.sqrt(max(d * d - (s[2] - gz) ** 2, 0.0))
        tg.append([x if k == 'L' else -x, s[1] - dy, gz])
    y = (tg[0][1] + tg[1][1]) / 2
    tg[0][1] = tg[1][1] = y
    return B.hands_w(p, an, tg[0], pole, tr=tg[1], hand=hand)


def kneel_body(phi, lean, gz, knee=(0.08, 0.25, 0.085), back=None, head=None, hand=None):
    """Kniend: Oberschenkel um phi nach vorn geneigt, Schienbeine flach nach hinten; Hände gestreckt auf Griffhöhe gz."""
    a = _m.radians(phi)
    hip = (0.0, knee[1] - 0.45 * _m.sin(a), knee[2] + 0.45 * _m.cos(a))
    p, an = B.body(hip, lean, back=back, head=lean - 12 if head is None else head)
    for k in 'LR':
        p['thigh' + k] = point('thigh' + k, [0, _m.sin(a), -_m.cos(a)])
        p['shin' + k] = point('shin' + k, [0, 1, -0.03])
        p['foot' + k] = point('foot' + k, [0, 0.9, -0.35])
    p = arms_to(p, an, gz, hand=hand)
    return dict(p, **B._shift(an))


WHEEL = [{'t': 'plate', 'r': 0.09, 'w': 0.06, 'flat': True, 'color': '#9AA8C4'}, {'t': 'pullbar', 'len': 0.34}]
RB = [{'t': 'barbell'}]
KNIE = 'Knie auf der Matte, das Rad bzw. die Scheiben rollen am Boden; nichts sinkt ein.'
ROLL_TXT = {'A': 'Kniestand, Hüfte über den Knien, Arme gestreckt senkrecht unter den Schultern am Gerät.',
            'B': 'Gerät nach vorn gerollt, Arme gestreckt über dem Kopf, Hüfte gestreckt, Körper fast waagrecht knapp über dem Boden.'}
ROLL_RUHIG = 'Kein Hohlkreuz, der Bauch bleibt fest; mit der Kraft des Bauchs zurückrollen.'
mv('m-ab-wheel-kneel', {'A': kneel_body(14, 70, 0.09), 'B': kneel_body(64, 98, 0.09)}, ROOT0, KN_CAM, hold='both', props=WHEEL, ground='none',
   seq=SLOW, spec=('Kniestand auf einer Matte, Bauchrad mit beiden Händen am Boden vor den Knien.', ROLL_TXT, ROLL_RUHIG, KNIE))
mv('m-barbell-rollout-kneel', {'A': kneel_body(12, 66, 0.225), 'B': kneel_body(60, 96, 0.225)}, ROOT0, KN_CAM, hold='both', props=RB, ground='none',
   seq=SLOW, spec=('Kniestand, Langhantel mit leichten Scheiben schulterbreit gefasst am Boden vor den Knien.', ROLL_TXT, ROLL_RUHIG, KNIE))


def feet_body(hip, lean, gz, ankle_y=0.62, head=None, x=0.12, knee=(0, -1, 0.1)):
    """Auf den Fußballen, Hände gestreckt auf Griffhöhe gz."""
    p, an = B.body(hip, lean, head=lean - 12 if head is None else head)
    for k, sx in (('L', 1), ('R', -1)):
        p.update(B.stand_on(p, an, k, [sx * x, ankle_y, 0.11], knee, foot=B.TOE_PLANK))
    p = arms_to(p, an, gz)
    return dict(p, **B._shift(an))


mv('m-barbell-rollout-stand', {'A': feet_body((0.0, 0.22, 0.86), 118, 0.225), 'B': feet_body((0.0, -0.14, 0.43), 97, 0.225)}, ROOT0, KN_CAM,
   hold='both', props=RB, ground='none', seq=SLOW,
   spec=('Liegestützposition auf den Zehen, die Hände greifen statt des Bodens eine leicht beladene Langhantel; Hüfte hoch.',
         {'A': 'Hüfte hoch (Hechtposition), Arme gestreckt unter den Schultern an der Stange.',
          'B': 'Stange nach vorn gerollt, bis der Körper gestreckt knapp über dem Boden ist, Arme über dem Kopf.'},
         'Arme bleiben gestreckt, kein Durchhängen im unteren Rücken; aus dem Bauch zurückziehen.', 'Fußballen am Boden, Scheiben rollen am Boden.'))
BENCH_K = [B.box([0, 0.55, 0.21], [0.16, 0.45, 0.21], MID)]
mv('m-barbell-rollout-bench', {'A': kneel_body(0, 112, 0.225, knee=(0.08, 0.25, 0.505)), 'B': kneel_body(48, 128, 0.225, knee=(0.08, 0.25, 0.505))},
   ROOT0, KN_CAM, hold='both', props=RB + BENCH_K, ground='none', seq=SLOW,
   spec=('Mit beiden Knien am Ende einer Flachbank knien, Langhantel vor der Bank am Boden mittelbreit gefasst.',
         {'A': 'Hüfte über den Knien, Oberkörper nach vorn unten, Arme gestreckt zur Stange.',
          'B': 'Hüfte gestreckt, Stange nach vorn gerollt, Körper als gerade schräge Linie, Arme über dem Kopf.'},
         ROLL_RUHIG, 'Knie auf der Bank, Scheiben rollen am Boden.'))


def lean_stand(deg, arms, foot_y=0.0):
    """Gerader Körper aus den Fußgelenken um deg nach vorn geneigt (Schlingentrainer), Arme im Rumpfrahmen."""
    a = _m.radians(deg)
    L_ = 0.45 + 0.402
    hip = (0.0, foot_y - L_ * _m.sin(a), 0.1 + L_ * _m.cos(a))
    p, an = B.body(hip, deg, head=deg - 6)
    p = B.legs_dir(p, [0, _m.sin(a), -_m.cos(a)], foot=[0, -1, -0.15])
    p = B.arms_c(p, an, arms[0], arms[1])
    return dict(p, **B._shift(an))


TRX_TOP = [0, -1.9, 2.4]
TRX_LINES = [{'t': 'line', 'from': [0.05, -1.9, 2.4], 'to': 'handL', 'r': 0.012}, {'t': 'line', 'from': [-0.05, -1.9, 2.4], 'to': 'handR', 'r': 0.012}]
FWD_ARMS = ((0.56, 0.05, 0.12), (0, -1, 1))
OVER_ARMS = ((0.18, 0.55, 0.12), (-1, 0, 1))
mv('m-trx-rollout', {'A': lean_stand(18, FWD_ARMS), 'B': lean_stand(42, OVER_ARMS)}, ROOT0,
   {'cam': [2.8, -1.2, 1.4], 'target': [0, -0.4, 0.9], 'lens': 38}, hold='none', props=TRX_LINES, ground='floor', seq=SLOW,
   spec=('Mit Blick zum Ankerpunkt stehen, Füße hüftbreit, Griffe des Schlingentrainers mit gestreckten Armen vor dem Körper.',
         {'A': 'Körper leicht nach vorn geneigt, Arme gestreckt auf Brusthöhe nach vorn.',
          'B': 'Körper als gerade Linie weiter nach vorn gekippt, die Arme gleiten gestreckt über den Kopf.'},
         'Füße bleiben am Platz, Körper bleibt gerade (kein Hohlkreuz); mit dem Bauch zurückziehen.', 'Füße fest am Boden.'))


# ---------- Seitlage (links unten; stehend beschrieben, dann gedreht; Seitneigung − = zur oberen rechten Seite) ----------
SL_AN = ['root', [0, 0.1, 0.2]]
SL_CAM = {'cam': [2.4, -2.0, 2.2], 'target': [0, 0.05, 0.25], 'lens': 40}
SL_B = 'Körper liegt auf der linken Seite am Boden; nichts sinkt ein.'
NECK_R = A('R', [100, 0, 85], [95, 0, -125], [95, 0, -125])
BOT_ARM = A('L', [172, 6], [178, 10])        # unterer Arm über dem Kopf am Boden, Kopf liegt darauf
TOP_HIP = A('R', [0, -4], [0, -4])          # obere Hand am Oberschenkel


def S(*parts):
    """Seitlage links; der untere Arm liegt gestreckt über dem Kopf waagrecht am Boden (Kopf liegt darauf)."""
    p = _MO.S(*parts)
    for b_, d in (('upperarmL', [0.05, 1, 0.06]), ('forearmL', [0.05, 1, 0.03]), ('handL', [0.05, 1, 0.0])):
        p[b_] = point(b_, d)
    return p


def sl_mv(mid, poses, start, txt, ruhig, seq=None, hold='none', props=None, boden=SL_B, an=SL_AN, ground='floor', cam=SL_CAM):
    mv(mid, poses, an, cam, hold=hold, props=props, seq=seq or UP, ground=ground, spec=(start, txt, ruhig, boden))


SL_LEGS = L('LR', 8, 0, 0)
SL_BENT = L('LR', 25, -15, 0)
_jk_legs = merge(L('L', [0, 24], [0, 24], 0), L('R', [0, -24], [0, -24], 0))
sl_mv('m-side-jackknife', {'A': S(SL_LEGS, BOT_ARM, NECK_R), 'B': S(T(0, 24, spine=[0, 18, 0], chest=[0, 30, 0]), _jk_legs, BOT_ARM, NECK_R)},
      'Seitlage links, Beine gestreckt übereinander, unterer Arm über dem Kopf am Boden, obere Hand hinter dem Kopf.',
      {'A': 'Oberkörper und Beine liegen.', 'B': 'Oberkörper und gestreckte Beine gleichzeitig seitlich angehoben, Ellbogen und Hüfte nähern sich.'},
      'Langsam ablegen; nach dem Satz Seite wechseln.')
sl_mv('m-side-oblique-floor', {'A': S(SL_BENT, BOT_ARM, NECK_R), 'B': S(T(0, 18, twist=-8, spine=[8, 14, -4], chest=[14, 24, -8]), SL_BENT, BOT_ARM, NECK_R)},
      'Seitlage links, Knie leicht gebeugt übereinander, unterer Arm über dem Kopf am Boden, obere Hand hinter dem Kopf.',
      {'A': 'Oberkörper liegt.', 'B': 'Oberer Ellbogen hebt seitlich Richtung Hüfte, der Oberkörper rollt leicht zur Decke ein.'},
      'Hüfte und Beine bleiben liegen; kurz halten, langsam ablegen.')

# ---------- Bauchlage ----------
P = _MO.P
PR_AN = ['root', [0, 0.1, 0.15]]
PR_B = 'Becken, Beine und Unterarme liegen auf dem Boden; nichts sinkt ein.'
mv('m-sphinx', {'A': P(T(-4, head=-15), L('LR', 0, 0, -80), A('LR', [178, -14], [180, -10], [180, -10])),
                'B': P(T(-30, root=-14, spine=-26, chest=-42, head=-46), L('LR', 0, 0, -80), A('LR', [95, -10], [185, -8], [185, -8]))},
   PR_AN, {'cam': [2.4, -2.3, 1.5], 'target': [0, -0.2, 0.25], 'lens': 40}, ground='floor', seq=HOLD,
   spec=('Bauchlage, Beine gestreckt, Fußrücken am Boden, Arme nach vorn ausgestreckt.',
         {'A': 'Flach am Boden.', 'B': 'Unterarme unter die Schultern gesetzt, Brust über das Drücken der Unterarme gehoben, Schulterblätter zusammen, Blick nach vorn; gehalten.'},
         'Becken und Beine liegen, unterer Rücken entspannt.', PR_B))
# Flutter Kicks: Bauchlage auf der Bank, Hüfte an der Kante
FK_BENCH = [B.box([0, -0.35, 0.21], [0.16, 0.45, 0.21], MID)]
FK_HANDS = A('LR', [140, -10], [60, -10], [60, -10])
FK_L = merge(L('L', -12, -12, 0), L('R', 8, 8, 0))
FK_R = merge(L('R', -12, -12, 0), L('L', 8, 8, 0))
mv('m-flutter-kicks', {'A': P(T(-2, head=-15), L('LR', -2, -2, 0), FK_HANDS), 'L': P(T(-2, head=-15), FK_L, FK_HANDS),
                       'R': P(T(-2, head=-15), FK_R, FK_HANDS)},
   ['root', [0, 0.1, 0.575]], {'cam': [2.6, -2.0, 1.5], 'target': [0, 0.0, 0.45], 'lens': 40}, ground='none', props=FK_BENCH,
   seq=[['A', 'L', 10], ['L', 'R', 14], ['R', 'L', 14], ['L', 'R', 14], ['R', 'L', 14], ['L', 'A', 10]],
   spec=('Bauchlage auf einer Flachbank, Hüfte an der Bankkante, Hände halten das vordere Bankende, Beine gestreckt frei über dem Boden.',
         {'A': 'Beine gestreckt auf Bankhöhe.', 'L': 'Linkes Bein etwas höher, rechtes tiefer.', 'R': 'Rechtes Bein höher, linkes tiefer.'},
         'Oberkörper liegt fest auf der Bank, Gesäß und Beinrückseite angespannt; kleine schnelle Wechsel.',
         'Oberkörper liegt auf der Bank, die Füße berühren den Boden nicht.'))
# Knieanziehen in Rückenlage auf der Flachbank (Beine über das Bankende)
FB_BENCH = [B.box([0, 0.45, 0.21], [0.16, 0.5, 0.21], MID)]
FB_HANDS = A('LR', [-10, -24], [-10, -24], [-10, -24])
mv('m-bench-leg-pull-in', {'A': sup(FLAT, LEGS_HOVER, FB_HANDS), 'B': sup(FLAT, TUCK, FB_HANDS)}, ['root', [0, 0.15, 0.53]], SUP_CAM,
   ground='none', props=FB_BENCH, seq=UP,
   spec=('Rückenlage auf einer Flachbank, Gesäß am Bankende, Beine gestreckt frei über das Ende, Hände halten die Bankseiten.',
         {'A': 'Beine gestreckt etwa in Bankhöhe.', 'B': 'Knie gebeugt zur Brust gezogen.'}, 'Oberkörper liegt ruhig; Beine wieder strecken, ohne abzusetzen.',
         'Rücken liegt auf der Bank, die Füße berühren den Boden nicht.'))


# ---------- Schräg- und Negativbank (Rückenlage, Kopf unten: gx < 0) ----------
def _mid(a, b):
    return [(a[i] + b[i]) / 2 for i in range(3)]


def decl(p, deg, hip_z=0.62, pin=None):
    """Rückenlage p um deg kippen (− = Kopf tiefer) und so verschieben, dass das Hüftgelenk auf hip_z liegt
    (pin: stattdessen die Schultermitte auf diesen Punkt, z. B. wenn das Becken abrollt)."""
    q = tilt(p, gx=deg)
    r = _fk(q, ROOT0)
    h = _mid(r['thighL'][0], r['thighR'][0])
    if pin:
        s_ = _mid(r['upperarmL'][0], r['upperarmR'][0])
        q['dz'] = q.get('dz', 0) + pin[2] - s_[2]
        q['dy'] = q.get('dy', 0) + pin[1] - s_[1]
        return q
    q['dz'] = q.get('dz', 0) + hip_z - h[2]
    q['dy'] = q.get('dy', 0) - h[1]
    return q


def decl_bench(deg, hip_z=0.62, foot_pad=True):
    """Bankpolster unter dem Rücken (Hüfte bei y = 0), Fuß- bzw. Beinpolster am oberen Ende."""
    a = _m.radians(deg)
    u = [0, _m.cos(a), _m.sin(a)]           # entlang der Bank zum Kopf
    n = [0, -_m.sin(a), _m.cos(a)]          # Bank-Normale nach oben
    c = [0, 0.35 * u[1] - 0.15 * n[1], hip_z + 0.35 * u[2] - 0.15 * n[2]]
    out = [B.box(c, [0.15, 0.62, 0.04], MID, rot=deg),
           B.box([0, c[1], c[2] / 2], [0.05, 0.05, c[2] / 2], DARK)]
    if foot_pad:
        out.append(B.box([0, -0.62 * u[1] + 0.05, hip_z - 0.62 * u[2] + 0.02], [0.17, 0.05, 0.05], DARK))
    return out


DEC = -22
DEC_CAM = {'cam': [2.5, -2.2, 1.6], 'target': [0, 0.05, 0.6], 'lens': 40}
DEC_LEGS = L('LR', 70, -10, -40)           # Unterschenkel unter das Polster am oberen Ende gehakt
DEC_B = 'Rücken liegt auf dem Polster der Negativbank, Unterschenkel unter dem Fußpolster eingehakt.'


def dec_mv(mid, poses, start, txt, ruhig, deg=DEC, seq=None, hold='none', props=None, foot_pad=True, extra=None, boden=DEC_B, roll=()):
    """roll: Posen, in denen das Becken abrollt; sie halten die Schultern der Pose A fest."""
    a = decl(poses['A'], deg)
    r = _fk(a, ROOT0)
    pin = _mid(r['upperarmL'][0], r['upperarmR'][0])
    mv(mid, {k: decl(v, deg, pin=pin if k in roll else None) for k, v in poses.items()}, ROOT0, DEC_CAM, hold=hold, props=decl_bench(deg, foot_pad=foot_pad) + (props or []),
       ground='none', seq=seq or UP, extra=extra, spec=(start, txt, ruhig, boden))


dec_mv('m-decline-crunch', {'A': sup(FLAT, DEC_LEGS), 'B': sup(CRUNCH_HI, DEC_LEGS)},
       'Rückenlage auf der Negativbank, Kopf unten, Unterschenkel unter dem Polster am oberen Ende eingehakt, Hände seitlich am Kopf.',
       {'A': 'Rücken liegt auf der Bank.', 'B': 'Oberkörper eingerollt, Schultern und oberer Rücken von der Bank gehoben; kurz halten.'},
       'Hüfte und Beine bleiben fest; langsam abrollen, nicht am Kopf ziehen.')
dec_mv('m-decline-crunch-cross', {'A': sup(FLAT, DEC_LEGS, armsf=CHEST_X), 'B': sup(CRUNCH_HI, DEC_LEGS, armsf=CHEST_X)},
       'Rückenlage auf der Negativbank, Beine am oberen Ende fixiert, Arme vor der Brust gekreuzt.',
       {'A': 'Rücken liegt auf der Bank.', 'B': 'Oberkörper eingerollt und gehoben; kurz halten.'}, 'Langsam abrollen; Hüfte bleibt fest.')
dec_mv('m-decline-oblique', {'A': sup(FLAT, DEC_LEGS), 'L': twist_c(CRUNCH_HI, -30, DEC_LEGS), 'R': twist_c(CRUNCH_HI, 30, DEC_LEGS)},
       'Rückenlage auf der Negativbank, Beine eingehakt, Hände seitlich am Kopf.',
       {'A': 'Rücken liegt auf der Bank.', 'L': 'Oberkörper gehoben und nach rechts gedreht, linker Ellbogen zum rechten Knie.',
        'R': 'Oberkörper gehoben und nach links gedreht, rechter Ellbogen zum linken Knie.'}, 'Seiten im Wechsel, langsam abrollen.', seq=ALT)
GRIP_TOP = hands_c((-0.06, 0.42, 0.14), (0.2, 0.3, 1), hand=(0, 1, 0))   # Hände greifen die Bank hinter dem Kopf
dec_mv('m-decline-reverse-crunch', {'A': sup(FLAT, LEGS_HOVER, armsf=GRIP_TOP), 'B': sup(T(0, root=-35, spine=-12, chest=0, head=-6), TUCK, armsf=GRIP_TOP)},
       'Rückenlage auf der Negativbank, Kopf unten, Hände greifen die Bank hinter dem Kopf, Beine gestreckt angehoben.',
       {'A': 'Beine gestreckt in Verlängerung des Körpers.', 'B': 'Knie zur Brust gezogen, Becken rollt von der Bank hoch.'},
       'Langsam zurück, Beine nicht ablegen.', foot_pad=False, boden='Rücken liegt auf der Bank, die Beine schweben.', roll='B')
dec_mv('m-decline-leg-raise', {'A': sup(FLAT, LEGS_HOVER, armsf=GRIP_TOP), 'B': sup(FLAT, L('LR', 88, 88, 60), armsf=GRIP_TOP)},
       'Rückenlage auf der Negativbank mit dem Kopf am oberen Ende, Hände greifen hinter dem Kopf, Beine gestreckt.',
       {'A': 'Beine gestreckt knapp über Bankhöhe.', 'B': 'Gestreckte Beine bis etwa senkrecht gehoben.'},
       'Unterer Rücken bleibt auf der Bank; langsam senken, ohne abzulegen.', deg=20, foot_pad=False,
       boden='Rücken liegt auf der Bank, die Beine schweben.')
PRESS_UP = hands_c((0.08, 0.6, 0.16), (0, -0.2, 1), hand=(0, 1, 0))
dec_mv('m-press-situp', {'A': sup(FLAT, DEC_LEGS, armsf=AT_CHEST), 'B': sup(SITUP, DEC_LEGS, armsf=PRESS_UP)},
       'Rückenlage auf der Negativbank, Beine eingehakt, Langhantel liegt auf der Brust, Griff etwas breiter als schulterbreit.',
       {'A': 'Liegend, Stange auf der Brust.', 'B': 'Aufgesetzt und die Stange dabei gestreckt über den Kopf gedrückt.'},
       'Langsam zurück in die Rückenlage, Stange wieder zur Brust.', hold='both', seq=SLOW)
BAND_DEC = [{'t': 'line', 'from': [0.12, 0.5, 0.05], 'to': 'handL', 'band': True, 'r': 0.009}, {'t': 'line', 'from': [-0.12, 0.5, 0.05], 'to': 'handR', 'band': True, 'r': 0.009}]
SH_HANDS = hands_c((0.1, 0.05, 0.16), (0, -1, 0.3), hand=(0, 0, -1))
dec_mv('m-band-situp', {'A': sup(FLAT, DEC_LEGS, armsf=SH_HANDS), 'B': sup(SITUP, DEC_LEGS, armsf=SH_HANDS)},
       'Widerstandsbänder unten am Fuß der Negativbank befestigt, Rückenlage mit eingehakten Beinen, Bänder in den Händen an den Schultern.',
       {'A': 'Liegend, Hände an den Schultern.', 'B': 'Gegen den Zug der Bänder aufgesetzt, Hände bleiben an den Schultern.'},
       'Langsam zurück; die Hände wandern nicht.', props=BAND_DEC, seq=SLOW)
# Dragon Flag: Flachbank, Hände halten die Bank hinter dem Kopf, Körper gestreckt
FLAT_B = [B.box([0, 0.55, 0.21], [0.16, 0.6, 0.21], MID)]


def dflag(deg):
    """Gestreckter Körper von den Schultern aus um deg angehoben (Schultern auf der Bank bei y≈0,55)."""
    p = sup(T(0, head=-10), L('LR', 0, 0, 30), armsf=GRIP_TOP)
    q = tilt(p, gx=-deg)
    r = _fk(q, ROOT0)
    s = _mid(r['upperarmL'][0], r['upperarmR'][0])
    q['dy'] = q.get('dy', 0) + 0.6 - s[1]
    q['dz'] = q.get('dz', 0) + 0.42 + 0.1 - s[2]
    return q


mv('m-dragon-flag', {'A': dflag(80), 'B': dflag(22)}, ROOT0, {'cam': [2.8, -1.6, 1.4], 'target': [0, 0.1, 0.8], 'lens': 38}, ground='none',
   props=FLAT_B, seq=[['A', 'B', 36], ['B', 'B', 6], ['B', 'A', 30], ['A', 'A', 6]],
   spec=('Rückenlage auf einer Flachbank, Hände greifen die Bank hinter dem Kopf; Körper gestreckt fast senkrecht nach oben, nur die Schultern liegen auf.',
         {'A': 'Körper gestreckt fast senkrecht über den Schultern.', 'B': 'Gestreckter Körper langsam abgesenkt, bis er knapp über der Bank schwebt.'},
         'Körper bleibt eine gerade Linie (kein Abknicken in der Hüfte); mit dem Bauch zurück nach oben.',
         'Nur Schultern und oberer Rücken liegen auf der Bank.'))


# ---------- Kabelzug stehend und kniend ----------
import ziehen as Z
armsf = Z.armsf
ST_CAM = {'cam': [2.7, -2.7, 1.6], 'target': [0, -0.1, 0.95], 'lens': 42}
ST_CAM_R = {'cam': [-2.7, -2.7, 1.6], 'target': [0, -0.1, 0.95], 'lens': 42}
FEET_W = dict(pole=(0.25, -1, 0), foot=[0.2, -1, -0.09], footr=[-0.2, -1, -0.09])


def st(lean, arms, side_=0, twist=0, back=None, head=None, hip=(0.0, 0.03, 0.9), l=(0.17, 0.0), r=None, **kw):
    f = dict(FEET_W, **kw)
    return B.pose2(hip, lean, l, r, load=arms, head=(lean - 8 if head is None else head), side_=side_, twist=twist, back=back, **f)


def tower(at, h):
    """Kabelturm neben der Rolle at (x, y, z) und Seil zur Handmitte."""
    x, y, z = at
    return [B.box([x + (0.1 if x > 0 else -0.1 if x < 0 else 0), y + (0 if x else (-0.1 if y < 0 else 0.1)), 1.15], [0.08, 0.1, 1.15], DARK)]


def cable(at, to='hands', grip='one'):
    g = {'one': [{'t': 'handle', 'hand': to[-1]} if to != 'hands' else {'t': 'handle'}], 'rope': [{'t': 'line', 'from': 'handL', 'to': 'handR', 'r': 0.016}],
         'none': []}[grip]
    return {'equip': {'cable': tower(at, 0) + [{'t': 'line', 'from': list(at), 'to': to}] + g}}


CAB_B = STEH
TOG = (0, -1, 0.3)    # Ellbogen nach unten außen
HANDS_MID = lambda f, u: armsf((f, u, 0.03), (0, -1, 0.4), hand=(1, 0, 0))   # beide Hände zusammen vor dem Körper
PL_P = [0.8, -0.05, 1.22]
mv('m-pallof', {'A': st(0, HANDS_MID(0.27, -0.12)), 'B': st(0, HANDS_MID(0.56, -0.08))}, ROOT0, ST_CAM, ground='clamp', seq=HOLD[:1] + [['B', 'B', 24], ['B', 'A', 20], ['A', 'A', 6]],
   extra=cable(PL_P, 'hands'),
   spec=('Seitlich zum Kabelzug stehen (Rolle links auf Brusthöhe), Füße schulterbreit, Griff mit beiden Händen an der Brust.',
         {'A': 'Griff an der Brustmitte.', 'B': 'Hände gerade nach vorn gedrückt, Arme gestreckt; kurz halten.'},
         'Der Oberkörper dreht sich nicht zum Kabelzug; Hüfte und Schultern bleiben nach vorn.', CAB_B))
mv('m-pallof-rotation', {'A': st(0, HANDS_MID(0.56, -0.06)), 'B': st(0, HANDS_MID(0.56, -0.06), twist=-40)}, ROOT0, ST_CAM, ground='clamp', seq=UP,
   extra=cable(PL_P, 'hands'),
   spec=('Seitlich zum Kabelzug stehen (Rolle links auf Schulterhöhe), etwa eine Armlänge entfernt, Griff mit beiden Händen, Arme gestreckt vor der Brust.',
         {'A': 'Arme gestreckt nach vorn.', 'B': 'Rumpf mit gestreckten Armen vom Kabelzug weg nach rechts gedreht.'},
         'Becken bleibt nach vorn, Bewegung aus dem Rumpf; kontrolliert zurück.', CAB_B))
mv('m-trunk-rotation-cable', {'A': st(0, HANDS_MID(0.54, -0.06), twist=30), 'B': st(0, HANDS_MID(0.54, -0.06), twist=-40)}, ROOT0, ST_CAM,
   ground='clamp', seq=UP, extra=cable(PL_P, 'hands'),
   spec=('Seitlich zum Kabelzug auf Brusthöhe stehen (Rolle links), Griff mit beiden Händen und gestreckten Armen vor der Brust.',
         {'A': 'Rumpf zum Kabelzug gedreht.', 'B': 'Rumpf vom Kabelzug weg nach rechts gedreht, Arme bleiben vor der Brust.'},
         'Becken bleibt ruhig; kontrolliert zurück; danach Seite wechseln.', CAB_B))
WC_HI = [0.75, 0.1, 2.05]
WC_LO = [0.75, 0.1, 0.2]
_hi = armsf((0.48, 0.32, -0.02), (0, -1, 0.6), hand=(1, 0.3, 0))
_lo = armsf((0.42, -0.5, -0.02), (0, -1, 0.4), hand=(1, -0.3, 0))
mv('m-woodchop', {'A': st(4, _hi, twist=45, head=0), 'B': st(22, _lo, twist=-40, hip=(0.0, 0.05, 0.84), head=12)}, ROOT0, ST_CAM, ground='clamp',
   seq=UP, extra=cable(WC_HI, 'hands'),
   spec=('Seitlich zum oberen Kabelzug stehen (Rolle links oben), Füße schulterbreit, Griff mit beiden Händen und gestreckten Armen über der linken Schulter.',
         {'A': 'Rumpf zur Rolle gedreht, Hände oben links.', 'B': 'Griff diagonal vor dem Körper nach unten zum rechten Knie gezogen, Rumpf nach rechts gedreht, Knie leicht gebeugt.'},
         'Arme bleiben gestreckt, die Bewegung kommt aus dem Rumpf; kontrolliert zurück; danach Seite wechseln.', CAB_B))
mv('m-cable-lift', {'A': st(22, _lo, twist=40, hip=(0.0, 0.05, 0.84), head=12), 'B': st(-4, _hi, twist=-45, head=-6)}, ROOT0, ST_CAM, ground='clamp',
   seq=UP, extra=cable(WC_LO, 'hands'),
   spec=('Seitlich zur unteren Kabelrolle stehen (Rolle links unten), etwa eine Armlänge entfernt, Griff mit beiden Händen unten links.',
         {'A': 'Rumpf zur Rolle gedreht, Knie leicht gebeugt, Hände unten links.', 'B': 'Griff mit gestreckten Armen diagonal vor dem Körper nach rechts oben über den Kopf gezogen, Rumpf nach rechts gedreht.'},
         'Arme bleiben gestreckt, Bewegung aus Beinen und Rumpf; kontrolliert zurück; danach Seite wechseln.', CAB_B))
_jf_b = armsf((0.1, 0.12, -0.08), (0, -1, 0.5), tr=(0.12, 0.08, 0.22), hand=(0, 1, 0))
mv('m-judo-flip', {'A': st(26, _lo, twist=40, hip=(0.0, 0.05, 0.82), head=16), 'B': st(34, _jf_b, twist=-45, hip=(0.0, 0.05, 0.82), head=24)}, ROOT0,
   ST_CAM, ground='clamp', seq=UP, extra=cable(WC_LO, 'hands', 'rope'),
   spec=('Seitlich zur unteren Kabelrolle (links), breiter Stand, Seil mit beiden Händen unten links.',
         {'A': 'Rumpf zur Rolle gedreht, Hände unten.', 'B': 'Rumpf vom Kabelzug weggedreht und nach vorn gebeugt, das Seil wie bei einem Wurf über die rechte Schulter gezogen.'},
         'Kontrolliert zurück; danach Seite wechseln.', CAB_B))
RC_P = [0, 0.55, 2.0]
_rc = armsf((0.08, 0.06, 0.08), (0, -1, 0.3), hand=(0, 1, -0.3))
mv('m-standing-rope-crunch', {'A': st(0, _rc), 'B': st(20, _rc, back=60, head=60, hip=(0.0, 0.08, 0.86))}, ROOT0, ST_CAM, ground='clamp', seq=UP,
   extra=cable(RC_P, 'hands', 'rope'),
   spec=('Mit dem Rücken zum oberen Kabelzug stehen, das Seil mit beiden Händen über den Schultern an der oberen Brust.',
         {'A': 'Aufrecht, Hände an der oberen Brust.', 'B': 'Rumpf eingerollt, Brust Richtung Becken gezogen, Hände bleiben an der Brust.'},
         'Hüfte bleibt fast ruhig, die Bewegung kommt aus dem Bauch; langsam aufrichten.', CAB_B))
SB_P = [0.7, 0.0, 2.15]
_sb = armsf((0.04, 0.08, 0.14), (0, -0.2, -1), sides='L', hand=(0, 1, 0), rest=Z.hip_rest('R'))
mv('m-high-pulley-side-bend', {'A': st(0, _sb), 'B': st(0, _sb, side_=-24)}, ROOT0, ST_CAM, hold='L', ground='clamp', seq=UP,
   extra=cable(SB_P, 'handL'),
   spec=('Seitlich zum oberen Kabelzug stehen (Rolle links oben), Griff in der linken Hand von unten gefasst und heruntergezogen, bis der Ellbogen an der Seite und der Griff neben der Schulter ist.',
         {'A': 'Aufrecht, Griff neben der linken Schulter.', 'B': 'Oberkörper seitlich nach rechts (vom Kabelzug weg) gebeugt; Arm bleibt am Körper.'},
         'Nur Seitbeuge, keine Drehung; langsam aufrichten; danach Seite wechseln.', CAB_B))


def kn2(phi, lean, arms, back=None, twist=0, head=None):
    """Kniend wie beine.kneel, mit Rundrücken (back) und Drehung."""
    a = _m.radians(phi)
    hip = (0.0, 0.45 * _m.sin(a), 0.06 + 0.45 * _m.cos(a))
    p, an = B.body(hip, lean, back=back, head=(lean - 8 if head is None else head), twist=twist)
    H = _fk(p, an)
    for s, sx in (('L', 1), ('R', -1)):
        h = H['thigh' + s][0]
        p['thigh' + s] = point('thigh' + s, [sx * 0.12 - h[0], -h[1], 0.06 - h[2]])
        p['shin' + s] = point('shin' + s, [0, 1, 0.02])
        p['foot' + s] = point('foot' + s, [0, 0.3, -1])
    p = arms(p, an)
    return dict(p, **B._shift(an))


EARS = armsf((0.02, 0.2, 0.11), (0.6, 0.2, 1), hand=(0, 1, 0))
KC_P = [0, -0.85, 2.3]
KC_X = cable(KC_P, 'hands', 'rope')
KC_X['equip']['cable'][0] = B.box([0, -0.98, 1.2], [0.16, 0.08, 1.2], DARK)
mv('m-kneel-cable-crunch', {'A': kn2(0, 8, EARS), 'B': kn2(10, 40, EARS, back=72, head=82)}, ROOT0, Z.K_CAM, ground='floor', seq=UP, extra=KC_X,
   spec=('Vor dem oberen Kabelzug knien, das Seil hinter dem Kopf, Hände neben den Ohren.',
         {'A': 'Aufrechter Kniestand, leicht nach vorn geneigt.', 'B': 'Rumpf eingerollt, Ellbogen nach unten Richtung Oberschenkel, Rippen zum Becken gezogen.'},
         'Hüfte bleibt fast ruhig, die Hände bleiben am Kopf; langsam zurück.', Z.K_BODEN))
mv('m-kneel-cable-crunch-twist', {'A': kn2(0, 8, EARS), 'L': kn2(10, 50, EARS, back=90, head=100, twist=-28), 'R': kn2(10, 50, EARS, back=90, head=100, twist=28)},
   ROOT0, Z.K_CAM, ground='floor', seq=ALT, extra=KC_X,
   spec=('Vor dem oberen Kabelzug knien, etwa zwei Fuß entfernt, das Seil hinter dem Kopf, Hände neben den Ohren.',
         {'A': 'Aufrechter Kniestand.', 'L': 'Eingerollt und nach rechts gedreht, linker Ellbogen zum rechten Knie.', 'R': 'Eingerollt und nach links gedreht, rechter Ellbogen zum linken Knie.'},
         'Hände bleiben am Kopf; im Wechsel.', Z.K_BODEN))


# ---------- Stehend mit freiem Gewicht ----------
def hang_arm(p, k, d=(0.08, 0, -1)):
    """Arm hängt senkrecht (absolute Richtung, folgt nicht der Seitneigung)."""
    sx = 1 if k == 'L' else -1
    for b in ('upperarm', 'forearm', 'hand'):
        p[b + k] = point(b + k, [sx * d[0], d[1], d[2]])
    return p


def rest(k):
    f = Z.hip_rest(k)
    return lambda p, an, near=None: f(p, an)


def st_hang(side_=0, k='L', rest_=None, **kw):
    p = st(0, rest_ or rest('R' if k == 'L' else 'L'), side_=side_, **kw)
    return hang_arm(p, k)


SB_RUHIG = 'Nur in der Taille seitlich beugen, keine Drehung und kein Vorbeugen; Becken bleibt ruhig.'
mv('m-db-side-bend', {'A': st_hang(0), 'B': st_hang(24)}, ROOT0, ST_CAM, hold='L', ground='clamp', seq=UP,
   spec=('Aufrecht stehen, Füße schulterbreit, Kurzhantel in der linken Hand neben dem Oberschenkel (Handfläche zum Körper), rechte Hand an der Hüfte.',
         {'A': 'Aufrecht.', 'B': 'Oberkörper zur linken Seite gebeugt, die Hantel sinkt am Bein entlang; kurz halten.'},
         SB_RUHIG + ' Danach Seite wechseln.', STEH))
_neck = lambda p, an, near=None: B.arms_c(p, an, B.NECK[0], B.NECK[1], near=near)
mv('m-bb-side-bend', {'A': st(0, _neck), 'L': st(0, _neck, side_=22), 'R': st(0, _neck, side_=-22)}, ROOT0, ST_CAM, hold='both', ground='clamp',
   seq=ALT, spec=('Aufrecht stehen, Langhantel auf dem oberen Rücken unter dem Nacken, Füße schulterbreit, Kopf hoch.',
                  {'A': 'Aufrecht.', 'L': 'Oberkörper nur in der Taille nach links gebeugt.', 'R': 'Nach rechts gebeugt.'}, SB_RUHIG, STEH))
SBM_P = [B.box([0.28, 0.0, 0.5], [0.06, 0.18, 0.5], DARK), B.box([0.24, 0.0, 1.02], [0.05, 0.12, 0.1], MID)]
_sbm = lambda: Z.armsf((0.06, 0.32, 0.12), (0, 0, -1), sides='L', hand=(0, 1, 0), rest=Z.hip_rest('R'))
_tt = Z.armsf((0.2, -0.02, 0.18), (0, -0.3, -1), hand=(-0.3, 0, -1))
mv('m-torso-twist', {'A': st(0, _tt), 'L': st(0, _tt, twist=42), 'R': st(0, _tt, twist=-42)}, ROOT0, ST_CAM, ground='clamp', seq=ALT,
   spec=('Aufrecht stehen, Füße schulterbreit, Arme vor der Brust angewinkelt.', {'A': 'Gerade nach vorn.', 'L': 'Oberkörper nach links gedreht.', 'R': 'Nach rechts gedreht.'},
         'Becken bleibt nach vorn, nur der Oberkörper dreht.', STEH))
_hd = lambda p, an, near=None: B.arms_c(p, an, B.HEAD[0], B.HEAD[1], near=near)
_dl = lambda: rest('R')
mv('m-dynamic-side-hold', {'A': hang_arm(st(0, _dl()), 'L'), 'L': hang_arm(st(0, _dl(), r=(-0.14, -0.2, 0.45), poler=(0, -1, 0.2)), 'L'),
                           'R': hang_arm(st(0, _dl(), l=(0.14, -0.2, 0.45), pole=(0, -1, 0.2)), 'L')}, ROOT0, ST_CAM, hold='L', ground='clamp',
   seq=[['A', 'L', 16], ['L', 'L', 24], ['L', 'A', 16], ['A', 'R', 16], ['R', 'R', 24], ['R', 'A', 16]],
   spec=('Aufrecht stehen, Kettlebell hängt in der linken Hand neben dem Bein, rechte Hand an der Hüfte.',
         {'A': 'Beide Füße am Boden.', 'L': 'Auf dem linken Bein stehend, rechtes Knie gehoben; gehalten.', 'R': 'Auf dem rechten Bein stehend, linkes Knie gehoben; gehalten.'},
         'Rumpf bleibt aufrecht und kippt nicht zur Kettlebell; danach die Hand wechseln.', 'Das Standbein steht flach am Boden; nichts sinkt ein.'))
# Spell Caster: beide Kurzhanteln an der rechten Hüfte, dann gestreckt über die Körpermitte zur linken Seite
_sc_r = Z.armsf((0.24, -0.42, -0.12), (0, -1, 0.2), tr=(0.2, -0.42, 0.24), hand=(1, -0.2, 0))
_sc_m = Z.armsf((0.52, 0.0, 0.08), (0, -1, 0.3), hand=(1, 0, 0))
_sc_l = Z.armsf((0.2, -0.42, 0.24), (0, -1, 0.2), tr=(0.24, -0.42, -0.12), hand=(1, -0.2, 0))
mv('m-spell-caster', {'A': st(4, _sc_r, twist=-38), 'B': st(0, _sc_m), 'C': st(4, _sc_l, twist=38)}, ROOT0, ST_CAM, hold='both', ground='clamp',
   seq=[['A', 'B', 14], ['B', 'C', 14], ['C', 'C', 4], ['C', 'B', 14], ['B', 'A', 14], ['A', 'A', 4]] * 2,
   spec=('Breiter Stand, Hüfte und Knie gestreckt, eine Kurzhantel in jeder Hand im Obergriff.',
         {'A': 'Beide Hanteln neben der rechten Hüfte, Rumpf nach rechts gedreht.', 'B': 'Hanteln mit gestreckten Armen auf Brusthöhe vor dem Körper vorbeigeführt.',
          'C': 'Hanteln an der linken Hüfte, Rumpf nach links gedreht.'}, 'Arme bleiben gestreckt, die Drehung kommt aus dem Rumpf; zügig hin und her.', STEH))
# Medizinball-Slam einarmig (Schrittstellung, rechtes Bein hinten)
_ms_up = lambda p, an, near=None: B.arms_c(p, an, (0.05, 0.6, 0.1), (0, 0, 1), sides='R', near=near)
_ms_dn = lambda p, an, near=None: B.arms_c(p, an, (0.5, -0.25, 0.05), (0, -1, 0.3), sides='R', near=near)
STAG = dict(l=(0.15, -0.28), r=(-0.15, 0.3))
mv('m-medball-slam-one', {'A': st(-4, _ms_up, **STAG), 'B': st(58, _ms_dn, hip=(0.0, 0.1, 0.78), head=40, **STAG)}, ROOT0, ST_CAM, hold='R', ground='clamp',
   seq=[['A', 'B', 8], ['B', 'B', 10], ['B', 'A', 20], ['A', 'A', 8]] * 2,
   spec=('Schrittstellung, rechtes Bein hinten, Medizinball in der rechten Hand.',
         {'A': 'Ball mit der rechten Hand über den Kopf geführt, Körper gestreckt.', 'B': 'Ball mit Hüftbeugung kraftvoll vor dem Körper auf den Boden geschlagen.'},
         'Ball aufnehmen und wiederholen; danach Seite wechseln.', STEH))


# ---------- Windmill, Bent Press ----------
WM_FEET = dict(l=(0.22, 0.0), r=(-0.18, 0.02), pole=(0.5, -1, 0), foot=[0.6, -0.8, -0.09], footr=[-0.1, -1, -0.09])


def up_arm(p, k='R'):
    for b in ('upperarm', 'forearm', 'hand'):
        p[b + k] = point(b + k, [0, 0, 1])
    return p


def wm(lean, side_, twist, hipx, low, k_low='L', rack=False):
    """Windmill: rechter Arm senkrecht nach oben (Gewicht ausgestreckt), Hüfte nach rechts geschoben, Oberkörper nach links unten;
    low = Ziel der linken Hand (Weltpunkt) oder None (Hand an der Hüfte)."""
    def arms(p, an, near=None):
        if low:
            p = B.hands_w(p, an, list(low), (0.4, -0.3, 0.6), sides=k_low, near=near)
        else:
            p = Z.hip_rest(k_low)(p, an)
        return p
    hip = (hipx, 0.02, 0.86 if lean < 30 else 0.84)
    p = B.pose2(hip, lean, WM_FEET['l'], WM_FEET['r'], pole=WM_FEET['pole'], foot=WM_FEET['foot'], footr=WM_FEET['footr'], load=arms,
                head=lean - 10, side_=side_, twist=twist)
    if rack:
        p = Z.armsf((0.1, 0.06, 0.14), (0.3, -1, -0.2), sides='R', hand=(0, 1, 0))(p, ROOT0)
        return p
    return up_arm(p, 'R')


WM_A = wm(0, 0, 0, -0.06, None)
WM_B = wm(55, 40, 30, -0.16, (0.22, -0.1, 0.2))
WM_TXT = {'A': 'Aufrecht, Gewicht rechts gestreckt über dem Kopf, Blick zur Kettlebell.',
          'B': 'Hüfte nach rechts geschoben, Oberkörper nach links unten gebeugt, linke Hand gleitet am linken Bein hinunter bis zum Fuß; rechter Arm bleibt senkrecht.'}
WM_RUHIG = 'Rechter Arm bleibt gestreckt und senkrecht, Blick zur Kettlebell; langsam zurück; danach Seite wechseln.'
WM_START = 'Füße etwas mehr als schulterbreit, beide Fußspitzen etwa 45 Grad nach links gedreht; Kettlebell in der rechten Hand gestreckt über dem Kopf.'
KB_UP = [{'t': 'kettlebell', 'hand': 'R', 'flip': True}]
mv('m-kb-windmill', {'A': WM_A, 'B': WM_B}, ROOT0, ST_CAM, hold='R', ground='clamp', seq=SLOW, extra={'equip': {'kettlebell': KB_UP}}, spec=(WM_START, WM_TXT, WM_RUHIG, STEH))
WM2_B = wm(58, 40, 30, -0.17, (0.24, -0.3, 0.22))
mv('m-kb-windmill-double', {'A': wm(0, 0, 0, -0.06, (0.24, -0.02, 0.62)), 'B': WM2_B}, ROOT0, ST_CAM, hold='both', ground='clamp', seq=SLOW,
   extra={'equip': {'kettlebell': KB_UP + [{'t': 'kettlebell', 'hand': 'L'}]}},
   spec=('Füße etwas mehr als schulterbreit, Fußspitzen nach links gedreht; eine Kettlebell rechts gestreckt über dem Kopf, die zweite hängt in der linken Hand.',
         {'A': 'Aufrecht, links hängt die zweite Kettlebell.', 'B': 'Hüfte nach rechts, Oberkörper nach links unten, die linke Kettlebell sinkt bis vor den linken Fuß; rechter Arm bleibt senkrecht.'},
         WM_RUHIG, STEH))
mv('m-bent-press', {'A': wm(0, 0, 0, -0.06, None, rack=True), 'B': wm(30, 28, 22, -0.12, (0.24, -0.02, 0.5)), 'C': WM_B}, ROOT0, ST_CAM, hold='R',
   ground='clamp', seq=[['A', 'B', 24], ['B', 'C', 20], ['C', 'C', 6], ['C', 'A', 34], ['A', 'A', 6]], extra={'equip': {'kettlebell': KB_UP}},
   spec=('Kettlebell an die rechte Schulter umgesetzt, Füße etwas mehr als schulterbreit, Fußspitzen leicht nach links.',
         {'A': 'Kettlebell an der rechten Schulter.', 'B': 'Oberkörper nach links unten gelehnt, die Kettlebell bleibt im Raum, der Arm streckt sich darunter.',
          'C': 'Arm ganz gestreckt senkrecht, linke Hand am linken Bein unten.'},
         'Das Gewicht wird nicht gedrückt, der Körper geht darunter weg; danach aufrichten und die Kettlebell oben halten.', STEH))


# ---------- Landmine, Kettlebell zwischen den Beinen, Handgelenke ----------
LM_PIVOT = [0, -1.55, 0.04]
_lm_m = Z.armsf((0.5, 0.02, 0.03), (0, -1, 0.3), hand=(1, 0.2, 0))
_lm_l = lambda p, an, near=None: B.hands_w(p, an, [0.36, -0.36, 0.86], (0.4, -1, 0.2), tr=[0.26, -0.4, 0.86], near=near)
_lm_r = lambda p, an, near=None: B.hands_w(p, an, [-0.26, -0.4, 0.86], (0.4, -1, 0.2), tr=[-0.36, -0.36, 0.86], near=near)
LM_PROPS = Z.lm_bar(LM_PIVOT, ext=(0, -0.1, 0.06), plate_off=((0, -0.16, 0.08), (0, -0.21, 0.1)))
LM_CAM = {'cam': [2.8, -2.6, 1.8], 'target': [0, -0.5, 0.8], 'lens': 40}
mv('m-landmine-rotation', {'A': st(4, _lm_m), 'L': st(8, _lm_l, twist=48, hip=(0.0, 0.03, 0.86)), 'R': st(8, _lm_r, twist=-48, hip=(0.0, 0.03, 0.86))},
   ROOT0, LM_CAM, ground='clamp', seq=[['A', 'L', 20], ['L', 'L', 4], ['L', 'A', 20], ['A', 'R', 20], ['R', 'R', 4], ['R', 'A', 20]],
   extra={'equip': {'barbell': LM_PROPS}},
   spec=('Ein Ende der Langhantel in einer Landmine bzw. Ecke gesichert; breiter Stand, das freie Ende mit beiden Händen und gestreckten Armen auf Schulterhöhe vor dem Körper.',
         {'A': 'Stangenende mit gestreckten Armen vor der Brust.', 'L': 'Rumpf nach links gedreht, das Stangenende im Bogen bis neben die linke Hüfte geführt.',
          'R': 'Über die Mitte zurück und zur rechten Hüfte gedreht.'},
         'Arme bleiben gestreckt, die Drehung kommt aus Rumpf und Hüfte, die Füße drehen leicht mit; kontrolliert.', STEH))


def kb_hinge(tl, tr, swap, pole=(0.5, -0.2, -0.6), poler=None):
    a = lambda p, an, near=None: B.hands_w(p, an, list(tl), pole, tr=list(tr), poler=poler, near=near)
    return dict(st(62, a, hip=(0.0, 0.14, 0.76), l=(0.32, 0.0), r=(-0.32, 0.0), head=40), swap=swap)


KNEE_L = (0.3, -0.12, 0.42)
KNEE_R = (-0.3, -0.12, 0.42)
F8 = {'A': kb_hinge(KNEE_L, (-0.36, -0.3, 0.38), 0), 'H': kb_hinge((0.04, 0.16, 0.36), (-0.04, 0.12, 0.36), 0),
      'I': kb_hinge((0.04, 0.16, 0.36), (-0.04, 0.12, 0.36), 1), 'B': kb_hinge((0.36, -0.3, 0.38), KNEE_R, 1),
      'J': kb_hinge((0.04, 0.12, 0.36), (-0.04, 0.16, 0.36), 1), 'K': kb_hinge((0.04, 0.12, 0.36), (-0.04, 0.16, 0.36), 0)}
F8_SEQ = [['A', 'H', 16], ['H', 'I', 2], ['I', 'B', 16], ['B', 'J', 16], ['J', 'K', 2], ['K', 'A', 16]] * 2
KB_SWAP = {'kettlebell': [{'t': 'kettlebell', 'hand': 'swap'}]}
mv('m-kb-figure-8', F8, ROOT0, HIGH_C := {'cam': [2.8, -2.4, 1.7], 'target': [0, 0, 0.55], 'lens': 40}, ground='clamp', seq=F8_SEQ, extra={'equip': KB_SWAP},
   spec=('Breiter als schulterbreiter Stand, Hüfte nach hinten geschoben, Rücken gerade; Kettlebell in der rechten Hand vor dem rechten Bein.',
         {'A': 'Kettlebell rechts vor dem Bein, linke Hand am linken Knie.', 'H': 'Rechte Hand führt die Kettlebell von vorn zwischen den Beinen nach hinten, die linke Hand greift von außen hinter dem linken Bein zu.',
          'I': 'Übergabe an die linke Hand hinter den Beinen.', 'B': 'Linke Hand führt die Kettlebell um das linke Bein nach vorn.',
          'J': 'Linke Hand führt sie zwischen den Beinen nach hinten, die rechte greift von außen hinter dem rechten Bein zu.', 'K': 'Übergabe an die rechte Hand.'},
         'Rücken bleibt gerade, die Hüfte gebeugt; die Kettlebell beschreibt eine Acht um die Beine.', STEH))
PS = {'A': kb_hinge(KNEE_L, (-0.36, -0.3, 0.38), 0), 'H': kb_hinge((0.05, 0.02, 0.36), (-0.05, 0.02, 0.36), 0),
      'I': kb_hinge((0.05, 0.02, 0.36), (-0.05, 0.02, 0.36), 1), 'B': kb_hinge((0.36, -0.3, 0.38), KNEE_R, 1)}
mv('m-kb-pass-legs', PS, ROOT0, HIGH_C, ground='clamp', seq=[['A', 'H', 14], ['H', 'I', 2], ['I', 'B', 14], ['B', 'I', 14], ['I', 'H', 2], ['H', 'A', 14]] * 2,
   extra={'equip': KB_SWAP},
   spec=('Bequemer, etwas breiter Stand, Hüfte nach hinten geschoben, Rücken gerade; Kettlebell in der rechten Hand vor dem rechten Bein.',
         {'A': 'Kettlebell rechts vor dem Bein.', 'H': 'Kettlebell zwischen die Beine geführt, die linke Hand greift dort zu.', 'I': 'Übergabe an die linke Hand zwischen den Beinen.',
          'B': 'Linke Hand führt die Kettlebell vor das linke Bein; danach in einem W zurück an die rechte Hand.'},
         'Rücken bleibt gerade; hin und her im Wechsel.', STEH))
_wr = lambda hl, hr: (lambda p, an, near=None: Z.armsf((0.52, -0.08, 0.2), (0, -1, 0.3), sides='R', hand=hr)(Z.armsf((0.52, -0.08, 0.2), (0, -1, 0.3), sides='L', hand=hl)(p, an), an))
mv('m-wrist-rotation-bar', {'A': st(0, _wr((1, 0, 0), (1, 0, 0))), 'L': st(0, _wr((1, 0.55, 0), (1, -0.45, 0))), 'R': st(0, _wr((1, -0.45, 0), (1, 0.55, 0)))},
   ROOT0, ST_CAM, hold='both', ground='clamp', seq=[['A', 'L', 8], ['L', 'R', 10], ['R', 'L', 10], ['L', 'R', 10], ['R', 'L', 10], ['L', 'A', 8]] * 2,
   spec=('Aufrecht stehen, Langhantel schulterbreit im Obergriff, Arme gestreckt nach vorn.',
         {'A': 'Handgelenke gerade.', 'L': 'Linkes Handgelenk nach oben gestreckt, rechtes gebeugt.', 'R': 'Umgekehrt: rechtes gestreckt, linkes gebeugt.'},
         'Im Wechsel wie beim Aufrollen einer Zeitung; Arme bleiben ruhig.', STEH))


# ---------- Hängen an der Stange ----------
hang, DEAD, CHIN = Z.hang, Z.DEAD, Z.CHIN


def hang_mv(mid, poses, start, txt, ruhig, seq=None):
    mv(mid, poses, Z.HANG_AN, Z.HCAM, props=Z.pullbar(), seq=seq or UP, ground='none', spec=(start, txt, ruhig, Z.HANG_B))


hang_mv('m-hanging-knee-raise', {'A': hang(0.27, **DEAD, legs=leg(2, -4)), 'B': hang(0.27, **DEAD, legs=leg(118, 25), lean=-10)},
        'An der Klimmzugstange mit gestreckten Armen hängen, Beine hängen locker.',
        {'A': 'Gestreckter Hang.', 'B': 'Knie kontrolliert zur Brust gezogen, das Becken rollt leicht ein.'},
        'Ohne Schwung heben und langsam senken; Arme bleiben gestreckt.', seq=SLOW)
hang_mv('m-hanging-knee-raise-90', {'A': hang(0.27, **DEAD, legs=leg(2, -4)), 'B': hang(0.27, **DEAD, legs=leg(92, 0))},
        'An der Klimmzugstange mit gestreckten Armen hängen.',
        {'A': 'Gestreckter Hang.', 'B': 'Gebeugte Knie gehoben, bis Hüfte und Knie etwa 90 Grad gebeugt sind (Oberschenkel waagrecht).'},
        'Kein Schwung; langsam senken.', seq=SLOW)
hang_mv('m-toes-to-bar', {'A': hang(0.27, **DEAD, legs=leg(2, -4)), 'B': hang(0.27, f=0.1, u=0.58, legs=leg(172, 172, 150), lean=-32, head=-20)},
        'An der Klimmzugstange mit gestreckten Armen hängen, Beine gestreckt.',
        {'A': 'Gestreckter Hang.', 'B': 'Gestreckte Beine gehoben, bis die Zehen die Stange berühren.'},
        'Schultern aktiv, kein Schwung; langsam wieder senken.', seq=SLOW)
hang_mv('m-hanging-pike', {'A': hang(0.27, **DEAD, legs=leg(90, 0)), 'B': hang(0.27, f=0.1, u=0.58, legs=leg(165, 160, 140), lean=-30, head=-20)},
        'An der Klimmzugstange im Obergriff etwas weiter als schulterbreit hängen; Knie 90 Grad gebeugt, Oberschenkel waagrecht vorn, Unterschenkel senkrecht.',
        {'A': 'Oberschenkel waagrecht, Unterschenkel senkrecht.', 'B': 'Beine hochgezogen und möglichst gestreckt, bis die Schienbeine fast die Stange berühren.'},
        'Möglichst langsam zurück in die Ausgangslage, ohne Schwung.', seq=SLOW)
GOR_A = hang(0.3, **DEAD, pole=Z.P_FWD, hand=(0, 1, 0), legs=leg(0, -90))
GOR_B = hang(0.3, f=0.13, u=0.22, pole=Z.P_FWD, hand=(0, 1, 0), legs=leg(118, 30), lean=-8)
hang_mv('m-gorilla-chin-crunch', {'A': GOR_A, 'B': GOR_B},
        'An der Klimmzugstange im Untergriff etwas weiter als schulterbreit hängen, Knie 90 Grad gebeugt: Oberschenkel senkrecht, Unterschenkel waagrecht nach hinten.',
        {'A': 'Gestreckter Hang mit gebeugten Knien.', 'B': 'Hochgezogen, bis die Nase auf Höhe der Stange ist, gleichzeitig die Knie bis auf Brusthöhe eingerollt.'},
        'Klimmzug und Crunch enden gleichzeitig; langsam zurück.', seq=SLOW)


def wiper(sx):
    p = hang(0.27, f=0.1, u=0.58, lean=-28, head=-18, legs=leg(165, 165, 150))
    if sx:
        for b in ('thigh', 'shin', 'foot'):
            for k in 'LR':
                p[b + k] = point(b + k, [sx * 0.75, -0.15, 0.62] if b != 'foot' else [sx * 0.6, -0.7, 0.4])
    return p


hang_mv('m-windshield-wipers', {'A': hang(0.27, **DEAD, legs=leg(2, -4)), 'M': wiper(0), 'L': wiper(1), 'R': wiper(-1)},
        'An der Klimmzugstange mit gestreckten Armen hängen.',
        {'A': 'Gestreckter Hang.', 'M': 'Gestreckte Beine bis zur Stange gehoben.', 'L': 'Beine wie ein Scheibenwischer zur linken Seite geschwenkt.',
         'R': 'Über die Mitte zur rechten Seite geschwenkt.'},
        'Oberkörper bleibt ruhig, kontrolliert schwenken; am Ende Beine senken.',
        seq=[['A', 'M', 24], ['M', 'L', 16], ['L', 'R', 26], ['R', 'L', 26], ['L', 'M', 16], ['M', 'A', 24]])


def obl(sx):
    p = hang(0.27, **DEAD, legs=leg(100, 20), lean=-6)
    for k in 'LR':
        p['thigh' + k] = point('thigh' + k, [sx * 0.55, -0.75, 0.38])
        p['shin' + k] = point('shin' + k, [sx * 0.3, -0.2, -0.93])
    return p


hang_mv('m-hanging-oblique-knee', {'A': hang(0.27, **DEAD, legs=leg(2, -4)), 'L': obl(1), 'R': obl(-1)},
        'An der Klimmzugstange mit gestreckten Armen hängen.',
        {'A': 'Gestreckter Hang.', 'L': 'Gebeugte Knie schräg zur linken Schulter gehoben, der Rumpf rollt seitlich ein.', 'R': 'Knie schräg zur rechten Schulter.'},
        'Langsam senken, im Wechsel; kein Schwung.', seq=ALT)

# ---------- Bauchmaschine, sitzend am Kabelzug ----------
MS_AN = ['root', [0, 0.05, 0.62]]
MACH = [B.box([0, 0.08, 0.24], [0.2, 0.22, 0.24], MID), B.box([0, 0.28, 0.85], [0.2, 0.05, 0.35], MID), B.box([0, -0.42, 0.12], [0.18, 0.05, 0.05], DARK),
        B.box([0.32, -0.05, 1.3], [0.03, 0.03, 0.03], DARK), B.box([-0.32, -0.05, 1.3], [0.03, 0.03, 0.03], DARK)]


def mach(lean, back=None, legs=None, head=None):
    p, an = B.body((0.0, 0.05, 0.6), lean, back=back, head=(lean - 6 if head is None else head))
    p = merge(p, legs or L('LR', 90, 0, 0))
    p = Z.armsf((0.0, 0.26, 0.22), (0.2, -1, 0.4), hand=(0, 1, 0))(p, an)
    return dict(p, **B._shift(an))


MS_B = 'Gesäß auf dem Sitz, Füße unter den Polstern bzw. am Boden.'
mv('m-ab-crunch-machine', {'A': mach(-4), 'B': mach(26, back=58, legs=L('LR', 112, 18, 10))}, ROOT0, ST_CAM, props=MACH, ground='clamp', seq=UP,
   spec=('An der Bauchmaschine sitzen, Füße unter den Polstern, Hände an den oberen Griffen, Ellbogen 90 Grad gebeugt, Trizeps auf den Polstern.',
         {'A': 'Aufrecht, Rücken am Polster.', 'B': 'Oberkörper eingerollt und gleichzeitig die Beine angehoben; 1 s halten.'},
         'Langsam und kontrolliert, die Arbeit macht der Bauch; langsam zurück.', MS_B))
mv('m-crunch-machine', {'A': mach(-4, legs=L('LR', 90, 0, 0)), 'B': mach(28, back=62, legs=L('LR', 90, 0, 0))}, ROOT0, ST_CAM, props=MACH, ground='clamp', seq=UP,
   spec=('An der Bauchmaschine sitzen, Füße fest am Boden, Griffe gefasst.',
         {'A': 'Aufrecht am Polster.', 'B': 'Oberkörper gegen den Widerstand Wirbel für Wirbel nach vorn eingerollt.'},
         'Langsam in die Ausgangsposition zurück; Becken bleibt auf dem Sitz.', MS_B))
SC_BENCH = [B.box([0, 0.15, 0.21], [0.16, 0.5, 0.21], MID)]


def sitc(lean, back=None, head=None):
    p, an = B.body((0.0, 0.0, 0.56), lean, back=back, head=(lean - 6 if head is None else head))
    p = B.feet(p, an, l=(0.16, -0.48), pole=(0.2, -1, 0.2))
    p = _rc(p, an)
    return dict(p, **B._shift(an))


SC_X = cable([0, 0.65, 2.0], 'hands', 'rope')
mv('m-cable-seated-crunch', {'A': sitc(-8), 'B': sitc(24, back=62, head=60)}, ROOT0, ST_CAM, ground='clamp', seq=UP, props=SC_BENCH, extra=SC_X,
   spec=('Auf einer Flachbank sitzen, Rücken zur oberen Kabelrolle, das Seil mit beiden Händen (Handflächen zueinander) fest über den Schultern.',
         {'A': 'Aufrecht, der Zug streckt den unteren Rücken leicht.', 'B': 'Taille gebeugt, die Ellbogen wandern Richtung Hüfte.'},
         'Hüfte bleibt ruhig; langsam zurück.', 'Gesäß auf der Bank, Füße flach am Boden.'))

# ---------- Auf dem Gymnastikball ----------
def on_ball(trunk, arms=None, armsf=None, hip_z=0.56, feet_y=-0.6, x=0.16):
    """Rückenlage mit dem unteren Rücken auf dem Ball, Füße flach am Boden."""
    p = sup(trunk, L('LR', 0, 0, 0), arms=arms, armsf=armsf)
    r = _fk(p, ROOT0)
    h = _mid(r['thighL'][0], r['thighR'][0])
    p['dz'] = p.get('dz', 0) + hip_z - h[2]
    p['dy'] = p.get('dy', 0) - h[1]
    for k, sx in (('L', 1), ('R', -1)):
        p.update(B.stand_on(p, ROOT0, k, [sx * x, feet_y, 0.075], (sx * 0.2, 0, 1), foot=[sx * 0.1, -1, -0.09]))
    return p


BALL_BACK = [{'t': 'ball', 'r': 0.3, 'loc': [0, 0.14, 0.3]}]
EB_B = 'Unterer Rücken liegt auf dem Ball, Füße flach am Boden; nichts sinkt ein.'
BALL_CAM = {'cam': [2.6, -2.2, 1.5], 'target': [0, 0.0, 0.5], 'lens': 40}
mv('m-ball-crunch', {'A': on_ball(T(-12, head=-20)), 'B': on_ball(CRUNCH_HI)}, ROOT0, BALL_CAM, props=BALL_BACK, ground='none', seq=UP,
   spec=('Mit dem unteren Rücken auf einem Gymnastikball liegen, Knie gebeugt, Füße hüftbreit flach am Boden, Hände an den Schläfen; der Oberkörper liegt über dem Ball.',
         {'A': 'Oberkörper folgt der Ballrundung leicht nach hinten.', 'B': 'Oberkörper aufgerollt, Rippen Richtung Becken; kurz halten.'},
         'Becken bleibt ruhig; langsam über den Ball zurückrollen.', EB_B))
UP_ARMS = hands_c((0.55, 0.0, 0.0), (0, -1, 0.2), hand=(1, 0, 0))
CRT = lambda g: dict(tilt(on_ball(T(0, head=-6), armsf=UP_ARMS, hip_z=0.6, feet_y=-0.55), gy=g))
BALL_UPPER = [{'t': 'ball', 'r': 0.3, 'loc': [0, 0.42, 0.3]}]


def bridge_ball(g):
    p = sup(T(0, head=-6), L('LR', 0, 0, 0), armsf=UP_ARMS)
    p = tilt(p, gy=g)
    r = _fk(p, ROOT0)
    s = _mid(r['upperarmL'][0], r['upperarmR'][0])
    p['dz'] = p.get('dz', 0) + 0.66 - s[2]
    p['dy'] = p.get('dy', 0) + 0.45 - s[1]
    for k, sx in (('L', 1), ('R', -1)):
        p.update(B.stand_on(p, ROOT0, k, [sx * 0.2, -0.45, 0.075], (sx * 0.2, 0, 1), foot=[sx * 0.1, -1, -0.09]))
    return p


mv('m-ball-cable-twist', {'A': bridge_ball(0), 'B': bridge_ball(-40)}, ROOT0, BALL_CAM, props=BALL_UPPER, ground='none', seq=SLOW,
   extra=cable([0.95, 0.4, 1.15], 'hands'),
   spec=('Mit den Schultern quer zum Kabelzug (Rolle links auf mittlerer Höhe) auf einem Gymnastikball liegen, Hüfte gestreckt, Knie 90 Grad, Füße am Boden; Griff mit beiden Händen, Arme gestreckt über der Brust.',
         {'A': 'Arme senkrecht über der Brust, Körper flach vom Kopf bis zu den Knien.', 'B': 'Oberkörper eine Vierteldrehung vom Kabelzug weg nach rechts gedreht, Arme bleiben gestreckt.'},
         'Hüfte bleibt oben, langsam zurück; danach Seite wechseln.', 'Schultern auf dem Ball, Füße am Boden.'))
BOSU = [{'t': 'ball', 'r': 0.32, 'loc': [0, 0.12, -0.08]}]
KN_ARMS = hands_c((0.58, -0.1, 0.06), (0, -1, 0.2), hand=(1, 0, 0))
mv('m-bosu-cable-crunch', {'A': on_ball(T(-18, head=-24), armsf=KN_ARMS, hip_z=0.2, feet_y=-0.55, x=0.3), 'B': on_ball(CRUNCH_HI, armsf=KN_ARMS, hip_z=0.2, feet_y=-0.55, x=0.3)},
   ROOT0, BALL_CAM, props=BOSU, ground='none', seq=UP,
   extra={'equip': {'cable': [B.box([0.6, 1.1, 1.15], [0.08, 0.1, 1.15], DARK), B.box([-0.6, 1.1, 1.15], [0.08, 0.1, 1.15], DARK),
                              {'t': 'line', 'from': [0.55, 1.05, 0.15], 'to': 'handL'}, {'t': 'line', 'from': [-0.55, 1.05, 0.15], 'to': 'handR'},
                              {'t': 'handle', 'hand': 'L'}, {'t': 'handle', 'hand': 'R'}]}},
   spec=('Vor zwei unteren Kabelrollen mit dem unteren Rücken über einem Bosu-Ball liegen, das Gesäß knapp über dem Boden, Füße breit; je ein Griff in jeder Hand, Arme gestreckt nach vorn zwischen die Knie.',
         {'A': 'Rücken über den Ball gewölbt, Arme gestreckt auf Kniehöhe.', 'B': 'Oberkörper eingerollt, die Arme bleiben gestreckt in Linie mit dem Kabel.'},
         'Arme nicht beugen; langsam zurück über den Ball.', 'Rücken auf dem Bosu-Ball, Füße am Boden.'))


# ---------- Restliche Rumpfübungen ----------
# Kopenhagener Seitstütz: oberer (rechter) Fuß mit der Innenseite auf der Bank, unteres Bein schwebt darunter
def cph(lift, g=101):
    p, an = B.body((0.0, 0.0, 0.9), 0, head=0, side_=lift)
    p = B.legs_dir(p, [0, 0, -1], foot=[0.1, -1, -0.05])
    p = tilt(p, gy=g)
    p['upperarmL'] = point('upperarmL', [0, -0.05, -1])
    p['forearmL'] = point('forearmL', [0, -1, 0])
    p['handL'] = point('handL', [0, -1, 0])
    p['upperarmR'] = point('upperarmR', [-0.15, -0.1, -1])
    p['forearmR'] = point('forearmR', [0.3, -0.3, -1])
    p['handR'] = point('handR', [0.3, -0.3, -1])
    p = dict(p, **B._shift(an))
    r = _fk(p, ROOT0)
    d = [r['footR'][0][i] - r['thighR'][0][i] for i in range(3)]
    n = _m.sqrt(sum(v * v for v in d))
    dl = [d[0] / n, d[1] / n, d[2] / n - 0.35]
    for b in ('thighL', 'shinL'):
        p[b] = point(b, dl)
    p['dz'] = p['dz'] + 0.055 - r['forearmL'][0][2]
    return p


_ca, _cb = cph(28), cph(0)
_fr = _fk(_cb, ROOT0)['footR'][0]
CPH_BENCH = [B.box([_fr[0] - 0.02, _fr[1], (_fr[2] - 0.06) / 2], [0.32, 0.14, (_fr[2] - 0.06) / 2], MID)]
mv('m-copenhagen', {'A': _ca, 'B': _cb}, ROOT0, {'cam': [0.6, -3.4, 1.2], 'target': [0, 0, 0.35], 'lens': 40}, ground='none', seq=HOLD, props=CPH_BENCH,
   spec=('Seitstütz links auf dem Unterarm, Ellbogen unter der Schulter; die Innenseite des oberen (rechten) Fußes liegt auf einer Bank, das untere Bein schwebt darunter.',
         {'A': 'Hüfte hängt etwas durch.', 'B': 'Hüfte gehoben, Körper in einer geraden Linie; die Innenseite des oberen Beins trägt; gehalten.'},
         'Hüfte sinkt nicht ab, das untere Bein berührt den Boden nicht; danach Seite wechseln.', 'Unterarm am Boden, oberer Fuß auf der Bank.'))
KNEES90 = L('LR', 50, -40, -90)
sup_mv('m-situp-janda', {'A': sup(FLAT, KNEES90, armsf=CHEST_X), 'B': sup(SIT34, KNEES90, armsf=CHEST_X)},
       'Rückenlage, Knie etwa 90 Grad gebeugt, Füße flach am Boden, Arme vor der Brust gekreuzt.',
       {'A': 'Rücken liegt; Gesäß und Oberschenkelrückseite fest angespannt.', 'B': 'Oberkörper in drei bis sechs Sekunden langsam aufgerollt, Gesäß und Oberschenkelrückseite bleiben angespannt.'},
       'Füße drücken in den Boden, kein Schwung; langsam zurück.', seq=[['A', 'B', 60], ['B', 'B', 6], ['B', 'A', 44], ['A', 'A', 6]])
# Spinnengang: tiefer Stütz mit 90 Grad gebeugten Armen, Knie seitlich zum Ellbogen
_lpA = to_root(D.plank(0.33, 0.045, AN_R)[0], AN_R)
_lpA = D.with_hands(_lpA, ROOT0, *grips(_hpA), D.POLE_PUSH_TUCK)
_lpB = to_root(D.plank(0.33, 0.045, AN_L)[0], AN_L)
_lpB = D.with_hands(_lpB, ROOT0, *grips(_hpB), D.POLE_PUSH_TUCK)


def _spl(base_an, k, gr):
    sx = 1 if k == 'L' else -1
    ex = {'thigh' + k: point('thigh' + k, [sx * 0.65, -0.7, -0.05]), 'shin' + k: point('shin' + k, [sx * 0.1, 0.95, -0.05]),
          'foot' + k: point('foot' + k, [0, 0.4, -0.9])}
    p = to_root(D.plank(0.33, 0.045, base_an, extra=ex)[0], base_an)
    return D.with_hands(p, ROOT0, *grips(gr), D.POLE_PUSH_TUCK)


pl_mv('m-spider-crawl', {'A': _lpA, 'L': _spl(AN_R, 'L', _hpA), 'R': _spl(AN_L, 'R', _hpB)},
      'Stütz auf Händen und Zehen, Füße zusammen, Körper gerade, Arme 90 Grad gebeugt (tiefe Liegestützposition).',
      {'A': 'Tiefer Stütz.', 'L': 'Linker Fuß gelöst, Bein nach außen gedreht und das Knie seitlich so weit wie möglich zum linken Ellbogen gezogen.',
       'R': 'Rechtes Knie zum rechten Ellbogen.'}, 'Arme bleiben gebeugt, Hüfte tief; im Wechsel.', seq=ALT, ground='floor')
OBL_BOX = [B.box([0, -0.62, 0.2], [0.25, 0.16, 0.2], MID)]
_ob = hands_c((-0.02, 0.3, 0.16), (0.2, 0.4, 1), tr=(0.05, -0.55, 0.25), poler=(0, 0, 1))
sup_mv('m-oblique-crunch-raised', {'A': sup(FLAT, TABLE, armsf=_ob), 'B': twist_c(CRUNCH_HI, -32, TABLE, _ob)},
       'Rückenlage, unterer Rücken am Boden, Unterschenkel auf einer Bank abgelegt; linke Hand neben dem Kopf, rechte Hand seitlich am Boden.',
       {'A': 'Schultern am Boden.', 'B': 'Linke Schulter und Oberkörper gehoben und gedreht, bis der linke Ellbogen das rechte Knie berührt.'},
       'Langsam ablegen; nach dem Satz Seite wechseln.', props=OBL_BOX, boden='Rücken liegt auf dem Boden, Unterschenkel auf der Bank.')
# Rumpfdrehen sitzend mit Langhantel im Nacken
SB_SEAT = [B.box([0, 0.3, 0.21], [0.16, 0.5, 0.21], MID)]


def seat_bb(tw):
    p, an = B.body((0.0, 0.0, 0.56), 0, head=-4, twist=tw)
    p = B.feet(p, an, l=(0.2, -0.45), pole=(0.3, -1, 0.2))
    p = B.arms_c(p, an, B.NECK[0], B.NECK[1])
    return dict(p, **B._shift(an))


mv('m-seated-bb-twist', {'A': seat_bb(0), 'L': seat_bb(36), 'R': seat_bb(-36)}, ROOT0, ST_CAM, hold='both', ground='clamp', props=SB_SEAT, seq=ALT,
   spec=('Am Ende einer Flachbank sitzen, Füße schulterbreit; Langhantel im Obergriff, Hände weiter als schulterbreit, auf dem oberen Rücken am Nackenansatz.',
         {'A': 'Gerade nach vorn.', 'L': 'Taille nach links gedreht.', 'R': 'Nach rechts gedreht.'},
         'Füße und Kopf bleiben ruhig, nur so weit drehen, wie die Taille erlaubt.', 'Gesäß auf der Bank, Füße flach am Boden.'))
# Seitbeugen auf dem Gymnastikball mit Scheibe am Kopf
BS_BALL = [{'t': 'ball', 'r': 0.3, 'loc': [0.32, 0.12, 0.3]}]
PLATE_HEAD = A('R', [140, 0, 85], [100, 0, -100], [100, 0, -100])
OBL_HAND = A('L', [10, 30, 0], [90, 60, 0], [90, 60, 0])


def ball_side(bend):
    p = _MO.S(T(0, bend, spine=[0, bend * 0.7, 0], chest=[0, bend, 0]), merge(L('L', [10, 6], [10, 6], 0), L('R', [-6, 12], [-6, 12], 0)), PLATE_HEAD, OBL_HAND)
    p = tilt(p, gy=-35)
    r = _fk(p, ROOT0)
    h = _mid(r['thighL'][0], r['thighR'][0])
    p['dz'] = p.get('dz', 0) + 0.62 - h[2]
    p['dx'] = p.get('dx', 0) + 0.0 - h[0]
    p['dy'] = p.get('dy', 0) + 0.12 - h[1]
    for k, sx in (('L', 1), ('R', -1)):
        t = [-0.62, 0.12 + sx * 0.08, 0.075]
        p.update(B.stand_on(p, ROOT0, k, t, (0, 0, 1), foot=[-0.3, -0.95, -0.1]))
    return p


mv('m-ball-side-bend', {'A': ball_side(-14), 'B': ball_side(22)}, ROOT0, {'cam': [0.4, -3.2, 1.4], 'target': [0, 0.1, 0.6], 'lens': 40}, ground='none',
   props=BS_BALL, seq=UP, extra={'equip': {'exercise_ball': [{'t': 'plate', 'hand': 'R', 'r': 0.13}]}},
   spec=('Mit der linken Körperseite (Taille, Hüfte, Schulter) auf einem Gymnastikball liegen, die Füße gekreuzt am Boden; Hantelscheibe mit der rechten Hand seitlich am Kopf, linke Hand auf den seitlichen Bauchmuskeln.',
         {'A': 'Oberkörper folgt der Ballrundung nach unten.', 'B': 'Oberkörper seitlich aus der Taille angehoben; 1 s halten.'},
         'Hüfte bleibt auf dem Ball; langsam senken; danach Seite wechseln.', 'Seite auf dem Ball, Füße am Boden.'))
dec_mv('m-decline-situp-elbows', {'A': sup(FLAT, DEC_LEGS), 'B': sup(SITUP, DEC_LEGS)},
       'Rückenlage auf der Schrägbank, Kopf unten, Füße am oberen Ende fixiert, Hände hinter dem Kopf.',
       {'A': 'Rücken liegt auf der Bank.', 'B': 'Oberkörper über den Rücken aufgerollt, bis die Ellbogen die Knie erreichen.'},
       'Kontrolliert zurücklegen; nicht am Kopf ziehen.', seq=SLOW)
M['m-russian-twist-ball'] = dict(M['m-russian-twist'], hold='both')
SPEC['m-russian-twist-ball'] = dict(SPEC['m-russian-twist'])
# Beinheben stehend (Beincurl im Stand) mit Halt an einer Stuhllehne
CHAIR_B = [B.box([0, -0.55, 0.45], [0.22, 0.04, 0.45], MID)]
_ch = lambda p, an, near=None: B.hands_w(p, an, [0.2, -0.5, 0.92], (0.3, 0.6, -0.4), hand=[0, -1, -0.3], near=near)
_lc = st(6, _ch, r=(-0.14, 0.38, 0.5), poler=(0, -1, -0.2), footr=[0, 0.7, -0.7])
mv('m-standing-leg-curl', {'A': st(6, _ch), 'B': _lc}, ROOT0, ST_CAM, ground='clamp', props=CHAIR_B, seq=UP,
   spec=('Aufrecht stehen, Füße etwa schulterbreit, beide Hände halten eine stabile Stütze (Stuhllehne oder Rack) vor dem Körper.',
         {'A': 'Beide Füße am Boden.', 'B': 'Rechtes Bein nach hinten angewinkelt, Ferse Richtung Gesäß; das linke Bein bleibt gestreckt.'},
         'Oberschenkel bleibt senkrecht, langsam zurück; danach Bein wechseln.', 'Das Standbein steht flach am Boden.'))

# Zwischenstände, die keine Übung verwendet (ersetzt durch m-oblique-crunch-raised, m-situp-elbow, m-spider-crawl)
for _k in ('m-oblique-crunch', 'm-situp-cross', 'm-spider-knee'):
    M.pop(_k)
    SPEC.pop(_k, None)


# ---------- Nach dem Abgleich der Texte mit Internetquellen (17.12.2026) ----------
_head_r = lambda p, an, near=None: B.arms_c(p, an, B.HEAD[0], B.HEAD[1], sides='R', near=near)
mv('m-side-crunch', {'A': st_hang(0, rest_=_head_r), 'B': st_hang(24, rest_=_head_r)}, ROOT0, ST_CAM, hold='L', ground='clamp', seq=UP,
   spec=('Aufrecht stehen, Füße hüftbreit, Kurzhantel in der linken Hand neben dem Oberschenkel, rechte Hand hinter dem Kopf, Ellbogen seitlich.',
         {'A': 'Aufrecht.', 'B': 'Oberkörper zur Hantel (links) seitlich gebeugt, die Hantel sinkt am Bein entlang; danach mit den schrägen Bauchmuskeln der rechten Seite wieder aufgerichtet.'},
         SB_RUHIG + ' Danach Seite wechseln.', STEH))
mv('m-standing-side-crunch', {'A': st_hang(0, rest_=_head_r), 'B': st_hang(-24, rest_=_head_r)}, ROOT0, ST_CAM, ground='clamp', seq=UP,
   spec=('Aufrecht stehen, Füße hüftbreit, rechte Hand hinter dem Kopf, Ellbogen seitlich, linker Arm hängt seitlich (auf Wunsch mit Kurzhantel).',
         {'A': 'Aufrecht.', 'B': 'Oberkörper nach rechts seitlich gebeugt, der rechte Ellbogen kommt zur Hüfte; mit den seitlichen Bauchmuskeln wieder aufgerichtet.'},
         SB_RUHIG + ' Danach Seite wechseln.', STEH))

# Seitbeugen am Hyperextensionsgerät: in Seitlage links, Hüfte auf dem Polster, Füße eingehakt, Hände am Kopf
RC_SIDE_PROPS = [B.box([0, 0.02, 0.8], [0.17, 0.17, 0.05], MID), B.box([0, 0.02, 0.38], [0.06, 0.06, 0.38], DARK),
                 B.box([0.06, -0.86, 0.86], [0.17, 0.05, 0.05], DARK), B.box([0.06, -0.86, 0.6], [0.17, 0.05, 0.05], DARK),
                 B.box([0.06, -0.86, 0.36], [0.04, 0.04, 0.36], DARK)]
RC_SIDE_AN = ['root', [0, 0.12, 1.0]]
mv('m-side-bend-machine', {'A': _MO.S(T(0, -34, spine=[0, -24, 0], chest=[0, -40, 0]), L('LR', 0, 0, 0), NECK_HANDS),
                           'B': _MO.S(T(0, 12, spine=[0, 8, 0], chest=[0, 14, 0]), L('LR', 0, 0, 0), NECK_HANDS)},
   RC_SIDE_AN, {'cam': [2.8, -1.9, 1.6], 'target': [0, -0.1, 0.8], 'lens': 38}, ground='none', props=RC_SIDE_PROPS,
   seq=[['A', 'B', 22], ['B', 'B', 4], ['B', 'A', 24], ['A', 'A', 4]],
   spec=('Seitlich auf dem Hyperextensionsgerät (Römischer Stuhl) liegen, linke Seite unten: Hüfte auf dem Polster, Füße zwischen den Fußpolstern eingehakt, Hände am Kopf. Der Oberkörper ragt frei über das Polster.',
         {'A': 'Oberkörper seitlich zum Boden abgesenkt, bis er etwas unter der Waagrechten ist.', 'B': 'Mit den seitlichen Bauchmuskeln wieder hochgezogen, etwas über die Waagrechte.'},
         'Beine und Becken bleiben fest auf dem Polster, keine Drehung; nach dem Satz Seite wechseln.',
         'Hüfte liegt auf dem Polster, Füße sind eingehakt; der Boden wird nicht berührt.'))


# Rumpfdrehen sitzend am Kabelzug
def seat_rot(tw):
    p, an = B.body((0.0, 0.0, 0.56), 0, head=-4, twist=tw)
    p = B.feet(p, an, l=(0.2, -0.45), pole=(0.3, -1, 0.2))
    p = HANDS_MID(0.54, -0.06)(p, an)
    return dict(p, **B._shift(an))


mv('m-trunk-rotation-seated', {'A': seat_rot(30), 'B': seat_rot(-40)}, ROOT0, ST_CAM, ground='clamp', props=SB_SEAT, seq=UP,
   extra=cable([0.8, -0.05, 0.98], 'hands'),
   spec=('Seitlich zum Kabelzug auf einer Bank sitzen (Rolle links auf Brusthöhe), Füße flach am Boden, Griff mit beiden Händen und gestreckten Armen vor der Brust.',
         {'A': 'Rumpf zum Kabelzug gedreht.', 'B': 'Rumpf vom Kabelzug weg nach rechts gedreht, die Arme bleiben vor der Brust.'},
         'Becken bleibt ruhig auf der Bank; kontrolliert zurück; danach Seite wechseln.', 'Gesäß auf der Bank, Füße flach am Boden.'))

# Schlingentrainer: mit dem Rücken zum Ankerpunkt nach vorn lehnen und die gestreckten Arme seitlich öffnen
TRX_BACK = [{'t': 'line', 'from': [0.05, 0.7, 2.5], 'to': 'handL', 'r': 0.012}, {'t': 'line', 'from': [-0.05, 0.7, 2.5], 'to': 'handR', 'r': 0.012}]
WIDE_ARMS = ((0.2, 0.05, 0.6), (0, 0.6, 1))
mv('m-trx-fly-out', {'A': lean_stand(15, FWD_ARMS), 'B': lean_stand(34, WIDE_ARMS)}, ROOT0,
   {'cam': [2.8, -1.5, 1.4], 'target': [0, -0.3, 0.9], 'lens': 38}, hold='none', props=TRX_BACK, ground='floor', seq=SLOW,
   spec=('Mit dem Rücken zum Ankerpunkt stehen, Füße hüftbreit, Griffe des Schlingentrainers mit gestreckten Armen vor dem Körper, Körper leicht nach vorn geneigt.',
         {'A': 'Arme gestreckt auf Brusthöhe nach vorn, Körper leicht geneigt.', 'B': 'Körper als gerade Linie weiter nach vorn gelehnt, die gestreckten Arme auf Schulterhöhe seitlich geöffnet (nicht über 90 Grad hinaus).'},
         'Füße bleiben am Platz, Körper bleibt gerade; mit dem Bauch zurück in den Start ziehen.', 'Füße fest am Boden.'))


# Bauchspannung in Rückenlage längs auf der Faszienrolle
def on_roller(trunk, hip_z=0.27):
    p = sup(trunk, L('LR', 0, 0, 0), A('LR', [0, -40]))
    r = _fk(p, ROOT0)
    h = _mid(r['thighL'][0], r['thighR'][0])
    p['dz'] = p.get('dz', 0) + hip_z - h[2]
    p['dy'] = p.get('dy', 0) - h[1]
    for k, sx in (('L', 1), ('R', -1)):
        p.update(B.stand_on(p, ROOT0, k, [sx * 0.14, -0.5, 0.075], (sx * 0.15, 0, 1), foot=[sx * 0.1, -1, -0.09]))
    return p


mv('m-roller-brace', {'A': on_roller(FLAT), 'B': on_roller(T(0, spine=-3, head=-6))}, ROOT0, SUP_CAM, ground='none',
   props=[{'t': 'roller', 'loc': [0, 0.42, 0.075], 'r': 0.075, 'len': 0.95, 'axis': 'y'}], seq=HOLD,
   spec=('Rückenlage längs auf einer Faszienrolle, Kopf und Becken liegen auf der Rolle, Knie gebeugt, Füße flach am Boden, Hände seitlich am Boden.',
         {'A': 'Entspannt auf der Rolle liegend.', 'B': 'Ganze Bauchwand fest angespannt, ruhig weiteratmen, Gleichgewicht auf der Rolle halten; einige Sekunden gehalten, dann lösen.'},
         'Unterer Rücken bleibt neutral, Becken und Brustkorb bewegen sich nicht.', 'Rücken, Becken und Kopf liegen auf der Rolle, Füße flach am Boden.'))


# Sit-up auf dem Römischen Stuhl: Oberschenkel liegen auf, Füße eingehakt, bis zur Waagrechten zurücklehnen
def roman(lean, back=None, head=None):
    p, an = B.body((0.0, 0.0, 0.78), lean, back=back, head=(lean - 6 if head is None else head))
    for k, sx in (('L', 1), ('R', -1)):
        p.update(B.stand_on(p, an, k, [sx * 0.12, -0.76, 0.5], (sx * 0.1, 0, 1), foot=[sx * 0.05, -0.4, -1]))
    p = armsf((0.14, -0.1, -0.06), (0, -1, 0.4), hand=(0, 0, -1))(p, an)
    return dict(p, **B._shift(an))


ROMAN = [B.box([0, -0.25, 0.71], [0.17, 0.3, 0.05], MID), B.box([0, -0.25, 0.33], [0.06, 0.06, 0.33], DARK),
         B.box([0, -0.82, 0.45], [0.17, 0.05, 0.05], DARK), B.box([0, -0.82, 0.25], [0.04, 0.04, 0.2], DARK)]
mv('m-roman-chair-situp', {'A': roman(-80, head=-70), 'B': roman(-25, back=10, head=20)}, ROOT0,
   {'cam': [2.8, -1.9, 1.5], 'target': [0, 0.0, 0.85], 'lens': 40}, ground='none', props=ROMAN, seq=SLOW,
   spec=('Auf dem Römischen Stuhl sitzen, Oberschenkel liegen auf dem Polster, Füße unter den Fußpolstern eingehakt, Hände vor der Brust gekreuzt.',
         {'A': 'Zurückgelehnt, bis der Oberkörper etwa waagrecht ist.', 'B': 'Oberkörper eingerollt, Rippen Richtung Becken gezogen.'},
         'Beine bleiben eingehakt, kein Schwung; langsam zurücklehnen.', 'Gesäß und Oberschenkel auf dem Polster, Füße eingehakt; der Boden wird nicht berührt.'))


# W mit den Beinen: Rückenlage, Beine senkrecht; Füße zeichnen ein W (seitlich etwas tiefer, Mitte tiefer, andere Seite)
WV = sup(FLAT, LEGS_VERT, LR_ARMS)
WL = sup(FLAT, L('LR', [72, 16], [72, 16], 60), LR_ARMS)
WM = sup(FLAT, L('LR', 58, 58, 45), LR_ARMS)
WR = sup(FLAT, L('LR', [72, -16], [72, -16], 60), LR_ARMS)
sup_mv('m-leg-w', {'A': WV, 'L': WL, 'M': WM, 'R': WR},
       'Rückenlage, Beine gestreckt senkrecht zur Decke, Arme neben dem Körper.',
       {'A': 'Beine senkrecht.', 'L': 'Gestreckte Beine etwas zur linken Seite abgesenkt.', 'M': 'Durch die Mitte tiefer geführt.',
        'R': 'Zur rechten Seite wieder hoch; danach dieselbe Linie rückwärts (die Füße zeichnen ein W).'},
       'Unterer Rücken bleibt am Boden, Beine bleiben gestreckt und geschlossen.',
       seq=[['A', 'L', 14], ['L', 'M', 14], ['M', 'R', 14], ['R', 'A', 14], ['A', 'R', 14], ['R', 'M', 14], ['M', 'L', 14], ['L', 'A', 14]])


# Beinheben auf der Flachbank: Hände halten die Bank hinter dem Kopf, gestreckte Beine bis etwa 45 Grad
dec_mv('m-leg-raise-bench', {'A': sup(FLAT, LEGS_HOVER, armsf=GRIP_TOP), 'B': sup(FLAT, L('LR', 45, 45, 30), armsf=GRIP_TOP)},
       'Rückenlage auf einer Flachbank, Hände halten die Bank hinter dem Kopf, Beine gestreckt und geschlossen.',
       {'A': 'Beine gestreckt knapp über Bankhöhe, nicht abgelegt.', 'B': 'Geschlossene, gestreckte Beine bis etwa 45 Grad gehoben, eine Sekunde gehalten.'},
       'Unterer Rücken bleibt auf der Bank; kontrolliert senken, ohne die Beine abzulegen.', deg=0, foot_pad=False,
       seq=[['A', 'B', 18], ['B', 'B', 24], ['B', 'A', 26], ['A', 'A', 4]], boden='Rücken liegt auf der Bank, die Beine schweben.')
