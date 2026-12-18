"""Charge 6: Ziehen (vertical_pull, horizontal_pull). Jede Bewegung folgt dem Ausführungstext ihrer Übungen.

Hängende Übungen entstehen im Körperrahmen (Hüftgelenk fest) und werden über den Anker 'hands' an die Stange gehängt;
stehende und sitzende Übungen nutzen die Helfer aus beine.py (Rumpf über Hüftgelenk und Neigung, Füße per IK am Boden,
Hände auf Weltpunkte). Vorn ist −y, links +x.
"""
import beine as B
from lib import arm, bench, chest_frame, fk, frame_dir, leg, merge, pad, point, reach, seat, at, side, tilt, torso

M = {}
SPEC = {}

box, DARK, MID = B.box, B.DARK, B.MID
UP = [['A', 'B', 22], ['B', 'B', 4], ['B', 'A', 24], ['A', 'A', 6]]       # A Start, B Endstellung, zurück
SLOW = [['A', 'B', 24], ['B', 'B', 8], ['B', 'A', 26], ['A', 'A', 6]]
HOLD = [['A', 'B', 26], ['B', 'B', 90], ['B', 'A', 26]]
HANG_B = 'Kein Bodenkontakt, die Füße hängen frei über dem Boden.'
STEH = B.STEH
SITZ = 'Gesäß sitzt auf dem Sitz, Füße stehen flach am Boden bzw. auf der Fußstütze; nichts sinkt ein.'


def sp(mid, start, pose, ruhig, boden=STEH):
    SPEC[mid] = {'start': start, 'pose': pose, 'ruhig': ruhig, 'boden': boden}


def mv(mid, poses, an, cam, hold='none', props=None, seq=None, ground='clamp', extra=None, spec=None):
    M[mid] = merge(cam, {'anchor': an, 'ground': ground, 'hold': hold, 'props': props or [], 'poses': poses,
                         'seq': seq or UP}, extra or {})
    if spec:
        sp(mid, *spec)


def hands_w(p, an, tl, pole, tr=None, poler=None, hand=None, handr=None, sides='LR', near=None):
    return B.hands_w(p, an, tl, pole, tr=tr, poler=poler, hand=hand, handr=handr, sides=sides, near=near)


# ---------- Hängen an der Stange ----------
BAR_Z = 2.35
HCAM = {'cam': [2.9, -2.4, 1.9], 'target': [0, 0, 1.45], 'lens': 40}
HIP = (0.0, 0.0, 1.0)      # Hüftgelenk im Körperrahmen; Schultergelenke bei z≈1,51
HANG_AN = ['hands', [0, 0, BAR_Z]]
LEGS_HANG = leg(6, -14)      # Beine hängen, Knie leicht gebeugt
LEGS_X = leg(28, -80)        # Unterschenkel gekreuzt nach hinten (Knie gebeugt)


def hang(gx=0.26, f=0.03, u=0.60, lean=0.0, legs=None, pole=(0.1, -0.4, 1), hand=(0, 1, 0), sides='LR', tr=None,
         poler=None, handr=None, head=None, near=None, sx=0.0):
    """Hängender Körper im Körperrahmen; Hände im Brustrahmen (f aus der Brust, u zum Kopf, Seite gx nach außen).
    u 0,60 = Arme gestreckt über dem Kopf, (0,13, 0,19) = Kinn über der Stange, (0,15, 0,0) = Brust an der Stange.
    sx verschiebt beide Hände zur linken Seite (Körper zieht zur rechten Hand bei negativem sx)."""
    p, an = B.body(HIP, lean, head=lean - 6 if head is None else head)
    p = merge(p, legs or LEGS_HANG)
    t = (f, u, gx + sx)
    trr = tr if tr is not None else (f, u, gx - sx)
    return B.arms_c(p, an, t, pole, tr=trr, poler=poler, hand=hand, sides=sides, near=near)


DEAD = dict(f=0.03, u=0.60)
CHIN = dict(f=0.13, u=0.19)
CHEST = dict(f=0.15, u=0.02)


def pullbar(len_=1.3):
    return [{'t': 'pullbar', 'len': len_}]


def hang_mv(mid, poses, start, txt, ruhig='Kein Schwung; Körper bleibt gestreckt.', seq=None, props=None, cam=HCAM,
            an=HANG_AN, extra=None, boden=HANG_B):
    mv(mid, poses, an, cam, props=pullbar() if props is None else props, seq=seq or UP, ground='none', extra=extra,
       spec=(start, txt, ruhig, boden))


P_OUT = (0.1, -0.4, 1)       # Ellbogen nach unten außen (Obergriff)
P_FWD = (1, -0.5, 0.35)      # Ellbogen vorn unten (Untergriff, Neutralgriff)
PU_A = 'Gestreckter Hang, Arme gerade über dem Kopf, Füße frei.'
PU_TXT = {'A': PU_A, 'B': 'Oben: Kinn über der Stange, Ellbogen unten an den Seiten.'}
PU_RUHIG = 'Kein Schwung; Schulterblätter ziehen zuerst nach unten und zusammen, Beine bleiben ruhig.'
hang_mv('m-pullup', {'A': hang(0.27, **DEAD), 'B': hang(0.27, **CHIN)},
        'An der Klimmzugstange im Obergriff, Hände etwas weiter als schulterbreit.', PU_TXT, PU_RUHIG)
hang_mv('m-pullup-wide', {'A': hang(0.40, **DEAD), 'B': hang(0.40, **CHIN, pole=(0, -0.3, 1))},
        'An der Klimmzugstange im Obergriff, Hände deutlich weiter als schulterbreit.',
        {'A': PU_A, 'B': 'Oben: Kinn über der Stange, Ellbogen zeigen nach unten und außen.'}, PU_RUHIG)
hang_mv('m-chinup', {'A': hang(0.18, **DEAD), 'B': hang(0.18, **CHIN, pole=P_FWD)},
        'An der Klimmzugstange im Untergriff (Handflächen zum Körper), Hände schulterbreit.',
        {'A': PU_A, 'B': 'Oben: Kinn über der Stange, Ellbogen vorn unten am Körper.'}, PU_RUHIG)
NEUTRAL = [{'t': 'handle', 'hand': 'L', 'axis': 'y'}, {'t': 'handle', 'hand': 'R', 'axis': 'y'},
           {'t': 'line', 'from': {'at': 'handL', 'off': [0.0, 0.0, 0.1]}, 'to': {'at': 'handR', 'off': [0.0, 0.0, 0.1]}, 'r': 0.016}]
hang_mv('m-pullup-neutral', {'A': hang(0.14, **DEAD), 'B': hang(0.14, **CHIN, pole=P_FWD)},
        'An parallelen Griffen hängend, Handflächen zeigen zueinander, Arme gestreckt.',
        {'A': PU_A, 'B': 'Oben: Kinn über den Griffen, Ellbogen vorn unten am Körper.'}, PU_RUHIG, props=NEUTRAL)
VBAR = pullbar() + [{'t': 'line', 'from': {'at': 'handL', 'off': [0.0, 0.0, 0.0]}, 'to': 'hands', 'r': 0.014},
                    {'t': 'line', 'from': {'at': 'handR', 'off': [0.0, 0.0, 0.0]}, 'to': 'hands', 'r': 0.014}]
hang_mv('m-pullup-v', {'A': hang(0.06, **DEAD, lean=-8, pole=P_FWD), 'B': hang(0.06, f=0.17, u=0.08, lean=-18, head=-30, pole=P_FWD)},
        'V-Griff mittig über die Klimmzugstange gehängt, beide Griffe gefasst; Brust raus, leicht zurückgelehnt.',
        {'A': 'Gestreckter Hang, Oberkörper leicht zurückgelehnt.', 'B': 'Oben: Brust fast am V-Griff, Kopf leicht im Nacken.'},
        'Kein Schwung, 1 s oben halten.', seq=[['A', 'B', 22], ['B', 'B', 20], ['B', 'A', 24], ['A', 'A', 6]],
        props=[{'t': 'pullbar', 'len': 1.3, 'hand': 'L'}])
LEAN_A = dict(f=0.06, u=0.58, lean=-22, head=-24)
LEAN_B = dict(f=0.16, u=0.02, lean=-30, head=-36)
LEAN_TXT = {'A': 'Gestreckter Hang, Oberkörper etwa 30 Grad zurückgelehnt, Brust raus, leichtes Hohlkreuz.',
            'B': 'Oben: Stange an der oberen Brust, Schultern und Oberarme nach unten hinten gezogen.'}
hang_mv('m-pullup-lean', {'A': hang(0.27, **LEAN_A), 'B': hang(0.27, **LEAN_B)},
        'An der Klimmzugstange im Obergriff, schulterbreit; Oberkörper zurückgelehnt.', LEAN_TXT,
        'Nur die Arme bewegen sich, Oberkörperhaltung bleibt; 1 s oben halten.', seq=SLOW)
hang_mv('m-pullup-weighted', {'A': hang(0.25, **LEAN_A), 'B': hang(0.25, f=0.13, u=0.12, lean=-26, head=-20)},
        'Gewicht an einem Dip-Gürtel um die Hüfte; Obergriff schulterbreit, Oberkörper etwa 30 Grad zurückgelehnt.',
        {'A': LEAN_TXT['A'], 'B': 'Oben: Kopf über den Händen, Schulterblätter nach hinten unten gezogen.'},
        'Gewicht hängt ruhig zwischen den Beinen, kein Schwung.',
        props=pullbar() + [{'t': 'line', 'from': {'at': 'root', 'off': [0, -0.02, -0.12]}, 'to': {'at': 'root', 'off': [0, -0.02, -0.5]}, 'r': 0.012},
                           {'t': 'plate', 'at': 'root', 'off': [0, -0.02, -0.57]}])
hang_mv('m-pullup-mixed', {'A': hang(0.25, **DEAD), 'B': hang(0.25, **CHIN, pole=P_FWD, poler=P_OUT)},
        'Klimmzugstange etwas weiter als schulterbreit im Kreuzgriff: linke Handfläche zum Körper, rechte nach vorn.',
        {'A': PU_A, 'B': 'Oben: Kinn über der Stange; linker Ellbogen nah am Körper, rechter Ellbogen weiter außen; 1 s halten.'},
        'Kein Schwung; im nächsten Satz die Griffe tauschen.', seq=SLOW)
BAND_KNEE = [{'t': 'line', 'from': {'at': 'hands', 'off': [sx, 0.0, 0.0]}, 'to': {'at': 'thighR', 'off': [sx, 0.0, -0.03]}, 'band': True, 'r': 0.009}
             for sx in (-0.03, 0.03)]
LEGS_BAND = merge(leg(6, -14, sides='L'), leg(0, -95, sides='R'))
hang_mv('m-pullup-band', {'A': hang(0.3, **DEAD, legs=LEGS_BAND), 'B': hang(0.3, **CHIN, legs=LEGS_BAND)},
        'Widerstandsband mittig um die Klimmzugstange geschlungen, rechtes Knie gebeugt in der Schlaufe; Obergriff mittel bis weit.',
        {'A': 'Gestreckter Hang, rechtes Knie im Band.', 'B': 'Oben: Kinn über der Stange, Ellbogen zu den Seiten.'},
        'Kein Schwung; Band bleibt unter dem Knie.', props=pullbar() + BAND_KNEE)
hang_mv('m-chinup-band', {'A': hang(0.18, **DEAD, legs=LEGS_BAND), 'B': hang(0.18, **CHIN, pole=P_FWD, legs=LEGS_BAND)},
        'Band um die Stange geschlungen, rechtes Knie in der Schlaufe; Untergriff schulterbreit.',
        {'A': 'Gestreckter Hang, rechtes Knie im Band.', 'B': 'Oben: Kinn über der Stange, Ellbogen vorn unten.'},
        'Kein Schwung; Band bleibt unter dem Knie.', props=pullbar() + BAND_KNEE)
KNEEL = leg(-6, -96)
MACH = [box([sx * 0.62, 0.3, 1.25], [0.05, 0.05, 1.25], DARK) for sx in (-1, 1)] + [
    {'t': 'line', 'from': {'at': 'thighL', 'off': [0.12, 0.08, -0.05]}, 'to': {'at': 'thighR', 'off': [-0.12, 0.08, -0.05]}, 'r': 0.05},
    {'t': 'line', 'from': {'at': 'thighL', 'off': [0.0, 0.25, -0.08]}, 'to': {'at': 'thighL', 'off': [0.0, 0.25, -0.75]}, 'r': 0.03}]
hang_mv('m-pullup-machine', {'A': hang(0.3, **DEAD, legs=KNEEL), 'B': hang(0.3, **CHIN, legs=KNEEL)},
        'An der Klimmzugmaschine mit Gegengewicht auf dem Kniepolster kniend, die oberen Griffe gefasst, Arme gestreckt.',
        {'A': 'Arme gestreckt, Knie auf dem Polster.', 'B': 'Oben: Kinn über den Griffen.'},
        'Knie bleiben auf dem Polster, das Polster fährt mit; mehr Gegengewicht = mehr Hilfe.',
        props=pullbar() + MACH, boden='Füße frei; die Knie liegen auf dem mitfahrenden Polster.')
hang_mv('m-pullup-scap', {'A': merge(hang(0.27, f=0.02, u=0.66), {'clavL': [0, -24], 'clavR': [0, -24]}),
                          'B': merge(hang(0.27, f=0.02, u=0.55), {'clavL': [0, 6], 'clavR': [0, 6]})},
        'An der Klimmzugstange im Obergriff hängen, Arme gestreckt, Schultern hochgezogen.',
        {'A': 'Passiver Hang: Schultern an den Ohren, Arme gestreckt.',
         'B': 'Schultergürtel nach unten gedrückt (umgekehrtes Schulterzucken), Körper einige Zentimeter höher, Arme bleiben gestreckt; kurz gehalten.'},
        'Ellbogen beugen nicht; nur die Schulterblätter bewegen.', seq=[['A', 'B', 18], ['B', 'B', 18], ['B', 'A', 24], ['A', 'A', 6]])
hang_mv('m-pullup-hold', {'A': hang(0.27, **DEAD), 'B': hang(0.27, **CHIN)},
        'An der Klimmzugstange im Obergriff, Hände etwas weiter als schulterbreit.',
        {'A': PU_A, 'B': 'Oben: Kinn über der Stange; so lange wie möglich gehalten.'},
        'Oben ganz ruhig halten, danach langsam in den gestreckten Hang.', seq=HOLD)
STERN_LEGS = leg(40, 30)
hang_mv('m-pullup-sternum', {'A': hang(0.18, f=0.08, u=0.56, lean=-25, head=-35, pole=P_FWD, legs=leg(14, 0)),
                             'B': hang(0.18, f=0.10, u=-0.12, lean=-58, head=-90, pole=(0.6, -1, 0.5), legs=STERN_LEGS)},
        'Untergriff schulterbreit, gestreckt hängen, Brust raus und zurückgelehnt.',
        {'A': 'Gestreckter Hang, zurückgelehnt, Rücken im Hohlkreuz.',
         'B': 'Oben: Schlüsselbein an der Stange vorbei, unteres Brustbein berührt die Stange; Kopf weit im Nacken, Hüfte und Beine etwa 45 Grad zum Boden; 1 s halten.'},
        'Wirbelsäule bleibt die ganze Zeit gebogen, Kopf weg von der Stange.', seq=SLOW)
TOWEL = [{'t': 'pullbar', 'len': 1.3, 'hand': 'L'},
         {'t': 'line', 'from': [-0.12, 0.0, BAR_Z - 0.08], 'to': 'handR', 'r': 0.03, 'band': False}]
hang_mv('m-pullup-one-arm', {'A': hang(0.12, f=0.08, u=0.58, lean=-22, head=-24, pole=P_FWD, tr=(0.12, 0.30, 0.04), sides='LR'),
                             'B': hang(0.12, f=0.16, u=0.02, lean=-30, head=-36, pole=P_FWD, tr=(0.24, -0.05, 0.04))},
        'Handtuch über die Klimmzugstange gelegt; linke Hand im Untergriff an der Stange, rechte Hand tiefer am Handtuch; Oberkörper etwa 30 Grad zurückgelehnt, Brust raus.',
        {'A': 'Linker Arm gestreckt an der Stange, rechte Hand hält das Handtuch.',
         'B': 'Oben: Stange an der oberen Brust, Schultern und Oberarm nach hinten unten gezogen; 1 s halten.'},
        'Nur die Arme arbeiten, Oberkörper bleibt ruhig; danach Seite wechseln.', seq=SLOW,
        an=['handL', [0.12, 0, BAR_Z]], props=TOWEL)
NECK_B = dict(f=-0.05, u=0.10, lean=8, head=30)
hang_mv('m-pullup-rocky', {'A': hang(0.4, **LEAN_A), 'B': hang(0.4, **LEAN_B, pole=(0, -0.3, 1)),
                           'C': hang(0.4, f=-0.02, u=0.58, lean=2, head=20), 'D': hang(0.4, **NECK_B, pole=(-0.2, -0.3, 1))},
        'Klimmzugstange weit im Obergriff.',
        {'A': 'Gestreckter Hang, Oberkörper etwa 30 Grad zurückgelehnt, Brust raus.', 'B': 'Stange an der oberen Brust; 1 s halten.',
         'C': 'Gestreckter Hang, Oberkörper gerade, Kopf leicht nach vorn.', 'D': 'Stange am Nacken hinter dem Kopf; 1 s halten.'},
        'Ein Zug vor und ein Zug hinter den Kopf ergeben eine Wiederholung; kein Schwung.',
        seq=[['A', 'B', 20], ['B', 'B', 8], ['B', 'A', 20], ['A', 'C', 8], ['C', 'D', 20], ['D', 'D', 8], ['D', 'C', 20]])
hang_mv('m-pullup-side', {'A': hang(0.4, **LEAN_A), 'B': hang(0.4, f=0.15, u=0.04, lean=-28, head=-34, sx=-0.18, pole=(0, -0.3, 1)),
                          'C': hang(0.4, f=0.15, u=0.04, lean=-28, head=-34, sx=0.18, pole=(0, -0.3, 1))},
        'Klimmzugstange weit im Obergriff, Oberkörper etwa 30 Grad zurückgelehnt, Brust raus.',
        {'A': 'Gestreckter Hang, zurückgelehnt.', 'B': 'Zur linken Hand hochgezogen, Stange fast an der oberen Brust; 1 s halten.',
         'C': 'Zur rechten Hand hochgezogen; 1 s halten.'},
        'Kein Schwung, nur die Arme bewegen sich.',
        seq=[['A', 'B', 22], ['B', 'B', 8], ['B', 'A', 20], ['A', 'C', 22], ['C', 'C', 8], ['C', 'A', 20]])
hang_mv('m-pullup-behind', {'A': hang(0.4, f=-0.02, u=0.58, lean=4, head=22), 'B': hang(0.4, **NECK_B, pole=(-0.2, -0.3, 1))},
        'Klimmzugstange weit im Obergriff, Oberkörper und Kopf leicht nach vorn, sodass die Stange über dem Nacken liegt.',
        {'A': 'Gestreckter Hang, Kopf leicht nach vorn.', 'B': 'Stange nah am Nacken hinter dem Kopf, Schultern und Oberarme nach unten hinten; 1 s halten.'},
        'Nur die Arme bewegen sich, kein Schwung.', seq=SLOW)
hang_mv('m-pullup-archer', {'A': hang(0.55, f=0.03, u=0.50, pole=(0, -0.3, 1)),
                            'B': hang(0.55, f=0.12, u=0.16, sx=-0.4, pole=(0.3, -0.6, 1), poler=(0.2, 0.2, 1)),
                            'C': hang(0.55, f=0.12, u=0.16, sx=0.4, pole=(0.2, 0.2, 1), poler=(0.3, -0.6, 1))},
        'Klimmzugstange sehr weit im Obergriff.',
        {'A': 'Gestreckter Hang, Arme schräg zur Seite.', 'B': 'Zur linken Hand hochgezogen, Kinn über der Hand, rechter Arm fast gestreckt zur Seite.',
         'C': 'Zur rechten Hand hochgezogen, linker Arm fast gestreckt.'},
        'Langsam absenken, im Wechsel zur anderen Seite.',
        seq=[['A', 'B', 24], ['B', 'B', 6], ['B', 'A', 22], ['A', 'C', 24], ['C', 'C', 6], ['C', 'A', 22]], props=pullbar(1.6))
hang_mv('m-pullup-typewriter', {'A': hang(0.5, f=0.03, u=0.52, pole=(0, -0.3, 1)), 'B': hang(0.5, f=0.15, u=0.06, pole=(0, -0.3, 1)),
                                'C': hang(0.5, f=0.14, u=0.08, sx=-0.32, pole=(0.3, -0.6, 1), poler=(0.2, 0.2, 1)),
                                'D': hang(0.5, f=0.14, u=0.08, sx=0.32, pole=(0.2, 0.2, 1), poler=(0.3, -0.6, 1))},
        'Klimmzugstange weit im Obergriff.',
        {'A': 'Gestreckter Hang.', 'B': 'Hochgezogen, Brust an der Stange.', 'C': 'Oben seitlich zur linken Hand geschoben, rechter Arm fast gestreckt.',
         'D': 'Oben entlang der Stange zur rechten Hand geschoben.'},
        'Oben bleibt die Brust auf Stangenhöhe; danach in den Hang absenken.',
        seq=[['A', 'B', 20], ['B', 'C', 16], ['C', 'D', 26], ['D', 'B', 14], ['B', 'A', 20]], props=pullbar(1.6))
COMMANDO = [{'t': 'pullbar', 'len': 1.3, 'axis': 'y'}]
hang_mv('m-pullup-commando', {'A': hang(0.0, f=0.02, u=0.6, tr=(-0.06, 0.6, 0.0), pole=P_FWD),
                              'B': hang(-0.13, f=0.08, u=0.2, tr=(-0.02, 0.2, 0.13), pole=P_FWD, poler=(0.5, -1, 0.0)),
                              'C': hang(0.13, f=0.08, u=0.2, tr=(-0.02, 0.2, -0.13), pole=(0.5, -1, 0.0), poler=P_FWD)},
        'Seitlich unter der Stange, die Stange verläuft von vorn nach hinten; beide Hände eng hintereinander im Kammgriff.',
        {'A': 'Gestreckter Hang unter der Stange.', 'B': 'Hochgezogen, Kopf links neben der Stange.', 'C': 'Nächste Wiederholung: Kopf rechts neben der Stange.'},
        'Kein Schwung; Kopfseite wechselt je Wiederholung.',
        seq=[['A', 'B', 22], ['B', 'B', 4], ['B', 'A', 22], ['A', 'C', 22], ['C', 'C', 4], ['C', 'A', 22]], props=COMMANDO)
LSIT = leg(90, 90)
hang_mv('m-pullup-lsit', {'A': hang(0.27, **DEAD, legs=LSIT), 'B': hang(0.27, **CHIN, legs=LSIT)},
        'An der Klimmzugstange hängen, gestreckte Beine waagrecht nach vorn gehoben (L-Haltung).',
        {'A': 'Gestreckter Hang, Beine waagrecht vorn.', 'B': 'Oben: Kinn über der Stange, Beine weiter waagrecht.'},
        'Beine bleiben die ganze Zeit oben und gestreckt.')
LEG_DOWN = leg(0, 0)
hang_mv('m-hanging-leg-raise', {'A': hang(0.27, **DEAD, legs=leg(2, -4)), 'B': hang(0.27, **DEAD, legs=leg(95, 95))},
        'An der Klimmzugstange mit gestreckten Armen hängen, Beine gestreckt.',
        {'A': 'Beine hängen gestreckt.', 'B': 'Gestreckte Beine nach vorn bis mindestens waagrecht gehoben.'},
        'Ohne Schwung heben, langsam absenken; Arme bleiben gestreckt.', seq=SLOW)
FINGER = [box([0, 0.06, BAR_Z - 0.04], [0.32, 0.05, 0.035], '#3A3226')]
hang_mv('m-pullup-fingerboard', {'A': hang(0.2, **DEAD), 'B': hang(0.2, f=0.13, u=0.24)},
        'An einer Griffleiste (Fingerboard) mit den Fingerkuppen hängen, Arme gestreckt, Schultern aktiv.',
        {'A': 'Gestreckter Hang an der Leiste.', 'B': 'Oben: Kinn auf Höhe der Leiste.'},
        'Finger bleiben auf der Leiste, kein Schwung.', props=FINGER)


# ---------- Hebel, Muscle-up, Seil ----------
def lever(f, u, gx=0.27, rot=-90, legs=None, lean=0.0, pole=(0.5, 0, 1), hand=(0.3, 1, 0), head=None):
    """Körper im Körperrahmen bauen und als Ganzes kippen: rot −90 Gesicht nach oben (Front Lever), +90 Gesicht nach unten
    (Back Lever), 180 kopfüber."""
    return tilt(hang(gx, f=f, u=u, lean=lean, legs=legs or leg(0, 0), pole=pole, hand=hand, head=head), gx=rot)


FL = lever(0.42, 0.42)                      # Front Lever: Arme gestreckt, Körper waagrecht, Gesicht nach oben
FL_PULL = lever(0.17, -0.02, pole=(-0.2, -1, 0.6))
FL_TUCK = lever(0.42, 0.42, legs=leg(125, -15))
LCAM = {'cam': [3.1, -2.4, 1.6], 'target': [0, 0.2, 1.75], 'lens': 40}
hang_mv('m-front-lever', {'A': hang(0.27, **DEAD, legs=leg(2, -4)), 'B': FL},
        'An der Klimmzugstange im Obergriff hängen, Arme gestreckt.',
        {'A': 'Gestreckter Hang.', 'B': 'Front Lever: Körper waagrecht unter der Stange, Gesicht nach oben, Arme gestreckt, ganzer Körper angespannt; gehalten.'},
        'Arme bleiben gestreckt, Hüfte knickt nicht ein.', seq=HOLD, cam=LCAM)
hang_mv('m-front-lever-tuck', {'A': hang(0.27, **DEAD, legs=leg(2, -4)), 'B': FL_TUCK},
        'An der Klimmzugstange hängen, Arme gestreckt.',
        {'A': 'Gestreckter Hang.', 'B': 'Gehockter Front Lever: Knie eng an der Brust, Rücken waagrecht unter der Stange, Blick nach oben, Arme gestreckt; gehalten.'},
        'Arme bleiben gestreckt.', seq=HOLD, cam=LCAM)
hang_mv('m-front-lever-pull', {'A': FL, 'B': FL_PULL},
        'Im Front Lever an der Stange: Körper waagrecht, Gesicht nach oben, Arme gestreckt (gehockt als Erleichterung).',
        {'A': 'Front Lever mit gestreckten Armen.', 'B': 'Körper waagrecht zur Stange gezogen, Brust nah an der Stange.'},
        'Der Körper bleibt die ganze Zeit waagrecht.', seq=SLOW, cam=LCAM)
hang_mv('m-ice-cream-maker', {'A': hang(0.27, **DEAD, legs=leg(2, -4)), 'B': FL, 'C': FL_PULL},
        'An der Klimmzugstange mit gestreckten Armen hängen.',
        {'A': 'Gestreckter Hang.', 'B': 'Gestreckten Körper nach vorn hoch in die waagrechte Lage geschwenkt (Front Lever).',
         'C': 'Waagrecht bleibend zur Stange gezogen, Brust an der Stange.'},
        'Körper bleibt gestreckt; aus C über B zurück in den Hang.',
        seq=[['A', 'B', 24], ['B', 'C', 20], ['C', 'C', 4], ['C', 'B', 20], ['B', 'A', 24]], cam=LCAM)
BL_TUCK = lever(-0.12, 0.55, rot=165, legs=leg(125, -15), pole=(1, 0, 0.3), hand=(0, 1, 0))
BL = lever(-0.30, -0.45, rot=90, pole=(-1, 0, 0.3), hand=(-0.3, -1, 0))
hang_mv('m-back-lever', {'A': hang(0.27, **DEAD, legs=leg(2, -4)), 'B': BL_TUCK, 'C': BL},
        'An der Stange hängen, Arme gestreckt.',
        {'A': 'Gestreckter Hang.', 'B': 'Knie angezogen, Beine zwischen den Armen hindurch nach hinten oben (kopfüber).',
         'C': 'Back Lever: Körper hinter den Händen waagrecht abgesenkt, Bauch zum Boden, Arme gestreckt; gehalten.'},
        'Arme bleiben gestreckt; kontrolliert zurück.',
        seq=[['A', 'B', 26], ['B', 'C', 26], ['C', 'C', 44], ['C', 'B', 24], ['B', 'A', 24]], cam=LCAM)
MU_B = dict(f=0.12, u=-0.12, lean=12, head=6, pole=(-1, -0.6, 0.3), hand=(0.3, 1, 0))
MU_C = dict(f=0.10, u=-0.30, lean=30, head=20, pole=(-1, 0.4, 0.2), hand=(1, 0, 0))
MU_D = dict(f=0.10, u=-0.58, lean=8, head=0, pole=(-1, 0, 0.2), hand=(1, -0.3, 0))
hang_mv('m-muscle-up', {'A': hang(0.27, **DEAD, legs=leg(2, -4)), 'B': hang(0.27, **MU_B), 'C': hang(0.27, **MU_C),
                        'D': hang(0.27, **MU_D, legs=leg(0, -6))},
        'An der Klimmzugstange im Obergriff hängen.',
        {'A': 'Gestreckter Hang.', 'B': 'Explosiv hochgezogen, Stange an der unteren Brust.',
         'C': 'Übergang: Schultern über die Stange, Brust nach vorn, Ellbogen hinten oben.', 'D': 'Stütz über der Stange, Arme gestreckt.'},
        'Explosiv ziehen, kontrolliert über den Stütz zurück in den Hang.',
        seq=[['A', 'B', 14], ['B', 'C', 10], ['C', 'D', 14], ['D', 'D', 6], ['D', 'C', 16], ['C', 'B', 12], ['B', 'A', 18]])
RINGS = [{'t': 'line', 'from': {'at': 'hand' + s, 'off': [0, 0, 0.75]}, 'to': 'hand' + s, 'r': 0.012} for s in 'LR'] + [
    {'t': 'handle', 'hand': 'L', 'axis': 'y'}, {'t': 'handle', 'hand': 'R', 'axis': 'y'}]
MU_TXT = {'A': 'Gestreckter Hang an den Ringen im falschen Griff (Handgelenke über den Ringen).',
          'B': 'Kraftvoll hochgezogen, Ringe an der Brust.', 'C': 'Brust über die Ringe nach vorn gekippt, Ellbogen nach hinten.',
          'D': 'Stütz: Arme gestreckt, Ringe neben der Hüfte.'}
hang_mv('m-muscle-up-rings', {'A': hang(0.24, **DEAD, legs=leg(2, -4), pole=P_FWD), 'B': hang(0.2, **MU_B), 'C': hang(0.18, **MU_C),
                              'D': hang(0.18, **MU_D, legs=leg(0, -6))},
        'An den Ringen im falschen Griff hängen.', MU_TXT,
        'Ringe bleiben nah am Körper; kontrolliert zurück in den Hang.',
        seq=[['A', 'B', 16], ['B', 'C', 12], ['C', 'D', 14], ['D', 'D', 8], ['D', 'C', 16], ['C', 'B', 12], ['B', 'A', 18]], props=RINGS)
hang_mv('m-muscle-up-kip', {'A': hang(0.24, **DEAD, legs=leg(2, -4), pole=P_FWD), 'K': hang(0.24, **DEAD, lean=12, legs=leg(-25, -45), pole=P_FWD),
                            'L': hang(0.24, f=0.08, u=0.5, lean=-18, head=-30, legs=leg(55, 40), pole=P_FWD),
                            'B': hang(0.2, **MU_B), 'C': hang(0.18, **MU_C), 'D': hang(0.18, **MU_D, legs=leg(0, -6))},
        'An den Ringen im falschen Griff hängen (Handballen auf den Ringen).',
        dict(MU_TXT, K='Schwung: Beine leicht nach hinten.', L='Gegenschwung: Beine nach vorn oben, Kinn und Brust nach hinten.'),
        'Schwung aus den Beinen, oben kontrolliert in den Stütz; vorsichtig absenken.',
        seq=[['A', 'K', 10], ['K', 'L', 12], ['L', 'B', 10], ['B', 'C', 10], ['C', 'D', 12], ['D', 'D', 8], ['D', 'A', 34]], props=RINGS)

ROPE_Y = -0.16
ROPE = [{'t': 'line', 'from': [0, ROPE_Y, 0.0], 'to': [0, ROPE_Y, 4.2], 'r': 0.02, 'band': False}]


def climb(hip_z, lh, rh, feet_z=None, legs=None, lean=-4):
    """Am Seil: Hüftgelenk bei z hip_z, Hände am Seil auf Höhe lh (links) und rh (rechts); Füße klemmen das Seil bei feet_z."""
    p, an = B.body((0.0, 0.02, hip_z), lean, head=lean - 10)
    p = merge(p, legs or leg(4, -4))
    if feet_z is not None:
        p = B.feet(p, an, l=(0.03, ROPE_Y + 0.05, feet_z), r=(-0.03, ROPE_Y + 0.02, feet_z + 0.03), pole=(0.3, -1, 0.2),
                   foot=[0.2, -1, -0.3], footr=[-0.2, -1, -0.3])
    p = hands_w(p, an, [0.03, ROPE_Y, lh], (1, 0.2, -0.3), tr=[-0.03, ROPE_Y, rh], poler=(-1, 0.2, -0.3), hand=[0, 0, 1])
    return p, an


def shifted(p, an, an0):
    """Pose relativ zum Anker an0 verschieben (Körper wandert im Raum)."""
    return dict(p, dx=an[1][0] - an0[1][0], dy=an[1][1] - an0[1][1], dz=an[1][2] - an0[1][2])


ca, an0 = climb(1.05, 2.05, 1.95)
cb, an1 = climb(1.25, 2.05, 1.95, feet_z=0.62)
cc, an2 = climb(1.6, 2.05, 1.95, feet_z=0.62)
cd, an3 = climb(1.6, 2.6, 2.48, feet_z=0.62)
mv('m-rope-climb', {'A': ca, 'B': shifted(cb, an1, an0), 'C': shifted(cc, an2, an0), 'D': shifted(cd, an3, an0)}, an0,
   {'cam': [3.4, -3.0, 1.9], 'target': [0, 0, 1.6], 'lens': 36}, props=ROPE, ground='clamp',
   seq=[['A', 'B', 16], ['B', 'C', 18], ['C', 'D', 16], ['D', 'D', 6], ['D', 'A', 40]],
   spec=('Vor dem senkrechten Seil, beide Hände über dem Kopf am Seil.',
         {'A': 'Kleiner Sprung, an den Händen am Seil hängend.', 'B': 'Knie zur Brust gezogen, das Seil um ein Bein gewickelt und zwischen den Füßen eingeklemmt.',
          'C': 'Auf den Füßen am Seil aufgestanden, Beine gestreckt.', 'D': 'Mit den Händen so hoch wie möglich neu gegriffen; danach im Wechsel der Hände am Seil hinuntergleiten.'},
         'Füße klemmen das Seil fest, bevor die Hände nachgreifen.', 'Füße nur am Seil, kein Bodenkontakt außer beim Start.'))


# ---------- Latzug sitzend ----------
ROOT0 = B.ROOT0


def armsf(t, pole, tr=None, poler=None, hand=None, sides='LR', rest=None):
    """Arme im Brustrahmen als Last-Funktion für beine.pose2/kneel; rest: Pose der freien Arme (eine Seite)."""
    def f(p, an, near=None):
        q = B.arms_c(p, an, t, pole, tr=tr, poler=poler, hand=hand, sides=sides, near=near)
        if rest:
            q = rest(q, an)
        return q
    return f


def hip_rest(side='L'):
    """Freie Hand an der Hüfte (nur diese Seite)."""
    def f(p, an):
        q = B.carry('hips')(dict(p), an)
        return dict(p, **{b + side: q[b + side] for b in ('clav', 'upperarm', 'forearm', 'hand') if b + side in q})
    return f


def rest_thigh(side='L'):
    """Freie Hand liegt auf dem Oberschenkel."""
    def f(p, an):
        H = fk(p, an)
        k = H['thigh' + side][1]
        h = H['thigh' + side][0]
        tgt = [h[0] + (k[0] - h[0]) * 0.6, h[1] + (k[1] - h[1]) * 0.6, h[2] + (k[2] - h[2]) * 0.6 + 0.08]
        sx = 1 if side == 'L' else -1
        return B.hands_w(p, an, tgt, (sx * 1, 0.5, -0.2), sides=side, hand=[0, -1, -0.4]) if side == 'L' else \
            B.hands_w(p, an, [0, 0, 0], (0, 0, 0), tr=tgt, poler=(-1, 0.5, -0.2), sides='R', handr=[0, -1, -0.4])
    return f


SEAT_HIP = (0.0, 0.1, 0.52)
LD_FEET = dict(l=(0.15, -0.36, 0.067), r=(-0.15, -0.36, 0.067), pole=(0.2, -1, 0.3), foot=[0.1, -1, -0.09], footr=[-0.1, -1, -0.09])
PULLEY = [0, -0.14, 2.55]
LD_FRAME = [B.seat(y=0.12, top=0.45), pad([0, -0.2, 0.69], [0.24, 0.07, 0.045]), box([0, -0.2, 0.55], [0.03, 0.03, 0.12], DARK),
            box([0, 0.5, 1.3], [0.16, 0.06, 1.3], DARK), box([0, 0.18, 2.6], [0.05, 0.36, 0.04], DARK)]


def seated(lean, arms, head=None, hip=SEAT_HIP, feet=LD_FEET):
    return B.pose2(hip, lean, feet['l'], feet['r'], pole=feet['pole'], foot=feet['foot'], footr=feet['footr'], load=arms,
                   head=lean - 8 if head is None else head)


def ld_props(grip='bar', len_=1.2, to='hands'):
    cable = [{'t': 'line', 'from': PULLEY, 'to': to}]
    g = {'bar': [{'t': 'pullbar', 'len': len_}],
         'v': [{'t': 'handle', 'hand': 'L', 'axis': 'y'}, {'t': 'handle', 'hand': 'R', 'axis': 'y'},
               {'t': 'line', 'from': 'handL', 'to': {'at': 'hands', 'off': [0, 0, 0.12]}, 'r': 0.014},
               {'t': 'line', 'from': 'handR', 'to': {'at': 'hands', 'off': [0, 0, 0.12]}, 'r': 0.014}],
         'neutral': [{'t': 'handle', 'hand': 'L', 'axis': 'y'}, {'t': 'handle', 'hand': 'R', 'axis': 'y'},
                     {'t': 'line', 'from': {'at': 'handL', 'off': [0, 0, 0.1]}, 'to': {'at': 'handR', 'off': [0, 0, 0.1]}, 'r': 0.016}],
         'one': [{'t': 'handle', 'hand': 'R'}]}[grip]
    return LD_FRAME + cable + g


LD_CAM = {'cam': [2.6, -2.7, 1.7], 'target': [0, 0, 1.15], 'lens': 40}
LD_UP = (0.1, 0.58)


def pulldown(mid, gx, start, txt, ruhig, lean_a=-6, lean_b=None, b=(0.17, 0.02), pole=(0, -0.4, 1), grip='bar', len_=1.2,
             head_b=None, seq=None, a=LD_UP, machine=False):
    lean_b = lean_a if lean_b is None else lean_b
    A = seated(lean_a, armsf((a[0], a[1], gx), pole, hand=(0, 1, 0)))
    Bp = seated(lean_b, armsf((b[0], b[1], gx), pole, hand=(0, 1, 0)), head=head_b)
    props = ld_props(grip, len_)
    equip = {'cable': props, 'machine': props if not machine else LD_FRAME[:3] + LEVER_HI, 'band': props}
    mv(mid, {'A': A, 'B': Bp}, ROOT0, LD_CAM, extra={'equip': equip}, seq=seq or SLOW,
       spec=(start, txt, ruhig, 'Gesäß bleibt auf dem Sitz, Oberschenkel unter dem Polster, Füße flach am Boden.'))


LEVER_HI = [{'t': 'line', 'from': {'at': 'hand' + s, 'off': [0, 0, 0]}, 'to': [sx * 0.32, 0.55, 2.2], 'r': 0.025}
            for s, sx in (('L', 1), ('R', -1))] + [{'t': 'handle', 'hand': 'L'}, {'t': 'handle', 'hand': 'R'},
                                                   box([0, 0.6, 1.2], [0.4, 0.06, 1.2], DARK)]
LD_A = 'Arme gestreckt nach oben, Hände an der Stange.'
LD_RUHIG = 'Oberkörper bleibt ruhig, nur die Arme bewegen sich; langsam zurück, bis die Arme gestreckt sind.'
pulldown('m-pulldown-wide', 0.42, 'Am Latzug sitzen, Oberschenkel unter dem Polster; Stange deutlich weiter als schulterbreit im Obergriff.',
         {'A': LD_A, 'B': 'Stange vor dem Gesicht zur oberen Brust gezogen, Ellbogen nach unten und außen, Schulterblätter zusammen und nach unten.'},
         LD_RUHIG, pole=(0, -0.3, 1))
pulldown('m-pulldown', 0.27, 'Am Latzug sitzen, Oberschenkel unter dem Polster; Stange etwa schulterbreit im Obergriff, Oberkörper senkrecht.',
         {'A': LD_A, 'B': 'Stange senkrecht zur oberen Brust gezogen, Brust hoch, Ellbogen nach unten.'}, LD_RUHIG + ' Kein Zurücklehnen.')
pulldown('m-pulldown-close', 0.15, 'Am Latzug sitzen, Oberschenkel unter dem Polster; Stange eng im Obergriff.',
         {'A': LD_A, 'B': 'Stange vor dem Gesicht zur oberen Brust gezogen, Ellbogen nach unten.'}, LD_RUHIG)
pulldown('m-pulldown-close-lean', 0.15, 'Am Latzug sitzen, Oberschenkel unter dem Polster; Stange enger als schulterbreit im Obergriff; Oberkörper etwa 30 Grad zurückgelehnt, Brust raus.',
         {'A': 'Arme gestreckt vor dem Körper nach oben, Oberkörper zurückgelehnt.', 'B': 'Stange an der oberen Brust, Schultern und Oberarme nach unten hinten gezogen; 1 s halten.'},
         'Neigung des Oberkörpers bleibt, nur die Arme bewegen sich.', lean_a=-28, head_b=-36, pole=(0.2, -0.5, 1))
pulldown('m-pulldown-underhand', 0.14, 'Am Latzug sitzen, Oberschenkel unter dem Polster; Stange enger als schulterbreit im Untergriff (Handflächen zum Körper); Oberkörper leicht zurückgelehnt, Brust raus.',
         {'A': 'Arme gestreckt nach oben.', 'B': 'Stange an der oberen Brust, Ellbogen eng am Körper nach unten vorn; 1 s halten.'},
         'Oberkörper bleibt ruhig, Ellbogen bleiben nah am Körper.', lean_a=-18, pole=P_FWD)
pulldown('m-pulldown-neutral', 0.13, 'Am Latzug sitzen, Oberschenkel unter dem Polster; Parallelgriff, Handflächen zueinander.',
         {'A': 'Arme gestreckt nach oben.', 'B': 'Griff zur oberen Brust gezogen, Ellbogen nach unten.'}, LD_RUHIG, grip='neutral', pole=P_FWD)
pulldown('m-pulldown-v', 0.06, 'Am Latzug sitzen, Oberschenkel unter dem Polster; V-Griff mit den Handflächen zueinander; Brust raus, Oberkörper etwa 30 Grad zurückgelehnt.',
         {'A': 'Arme gestreckt nach oben, zurückgelehnt.', 'B': 'Griff zur Brust gezogen, bis die Brust fast den V-Griff berührt, Schulterblätter zusammen; 1 s halten.'},
         'Oberkörper bleibt in der Neigung ruhig.', grip='v', lean_a=-28, head_b=-34, pole=P_FWD, b=(0.2, 0.0))
pulldown('m-pulldown-lean', 0.27, 'Am Latzug sitzen, Oberschenkel unter dem Polster; Stange schulterbreit, Oberkörper etwa 30 Grad zurückgelehnt.',
         {'A': 'Arme gestreckt, Oberkörper zurückgelehnt.', 'B': 'Stange zur unteren Brust gezogen, Ellbogen nach hinten unten, Schulterblätter zusammen.'},
         'Neigung bleibt beim Zurückführen.', lean_a=-30, head_b=-36, b=(0.17, -0.1), pole=(-0.3, -0.5, 1))
pulldown('m-pulldown-behind', 0.42, 'Am Latzug sitzen, Oberschenkel unter dem Polster; Stange weit im Obergriff, Oberkörper und Kopf leicht nach vorn.',
         {'A': 'Arme gestreckt, Kopf leicht nach vorn.', 'B': 'Stange hinter dem Kopf bis an den Nacken gezogen, Schultern und Oberarme nach unten hinten; 1 s halten.'},
         'Oberkörper bleibt ruhig, nur die Arme bewegen sich.', lean_a=8, head_b=30, a=(-0.02, 0.6), b=(-0.06, 0.1), pole=(-0.2, -0.3, 1))
pulldown('m-pulldown-lever', 0.3, 'An der Latzug-Hebelmaschine sitzen, Oberschenkel unter dem Polster, die Griffe oben gefasst.',
         {'A': 'Arme gestreckt nach oben an den Griffen.', 'B': 'Griffe zur Brust gezogen, Ellbogen nach unten und hinten.'},
         'Oberkörper bleibt ruhig; langsam zurück, ohne das Gewicht abzulegen.', pole=(-0.2, -0.4, 1), machine=True)

# Einarmig sitzend: rechte Hand am Einzelgriff, linke Hand ruht auf dem Oberschenkel
A1 = seated(-6, armsf((0.12, 0.58, 0.2), (0, -0.4, 1), sides='R', hand=(0, 1, 0), rest=rest_thigh('L')))
B1 = seated(-6, armsf((0.08, 0.05, 0.24), (-0.3, -0.5, 1), sides='R', hand=(0, 1, 0), rest=rest_thigh('L')))
mv('m-pulldown-one', {'A': A1, 'B': B1}, ROOT0, LD_CAM, extra={'equip': {'cable': ld_props('one', to='handR')}}, seq=PAUSE if False else SLOW,
   spec=('Am Latzug sitzen, Oberschenkel unter dem Polster; Einzelgriff in der rechten Hand im Obergriff, linke Hand auf dem Oberschenkel.',
         {'A': 'Rechter Arm gestreckt nach oben.', 'B': 'Griff nach unten gezogen, Ellbogen an die Seite gedrückt; kurz halten.'},
         'Oberkörper bleibt ruhig; oben nicht ganz ablegen, damit Spannung bleibt; danach Seite wechseln.',
         'Gesäß bleibt auf dem Sitz, Füße flach am Boden.'))
# Latzug über Kreuz: zwei obere Rollen, Arme gekreuzt, Bogen nach unten, Hände drehen in den Neutralgriff
HB_HIP = (0.0, 0.05, 0.72)
HB_FEET = dict(l=(0.16, -0.3, 0.067), r=(-0.16, -0.3, 0.067), pole=(0.2, -1, 0.3), foot=[0.1, -1, -0.09], footr=[-0.1, -1, -0.09])
XA = seated(-4, armsf((0.22, 0.52, -0.12), (0.2, -0.2, 1), hand=(0, 1, -0.2)), hip=HB_HIP, feet=HB_FEET)
XB = seated(-8, armsf((0.12, -0.06, 0.24), (-0.4, -0.5, 1), hand=(0.3, -0.2, 0)), hip=HB_HIP, feet=HB_FEET)
XCROSS = [B.seat(y=0.08, top=0.66, depth=0.2, width=0.2)] + [box([sx * 0.95, -0.05, 1.3], [0.08, 0.08, 1.3], DARK) for sx in (-1, 1)] + [
    {'t': 'line', 'from': [0.9, -0.05, 2.45], 'to': 'handR'}, {'t': 'line', 'from': [-0.9, -0.05, 2.45], 'to': 'handL'},
    {'t': 'handle', 'hand': 'L'}, {'t': 'handle', 'hand': 'R'}]
mv('m-pulldown-cross', {'A': XA, 'B': XB}, ROOT0, {'cam': [2.4, -3.0, 1.7], 'target': [0, 0, 1.2], 'lens': 38},
   extra={'equip': {'cable': XCROSS}}, seq=SLOW,
   spec=('Auf einer hohen Bank zwischen zwei oberen Kabelrollen sitzen; jede Hand greift den Griff der gegenüberliegenden Rolle, die Arme über dem Kopf gekreuzt, Handflächen nach vorn; Brust hoch, leichtes Hohlkreuz.',
         {'A': 'Arme gekreuzt gestreckt über dem Kopf.', 'B': 'Griffe im Bogen nach unten neben die Schultern gezogen, Hände dabei gedreht, sodass die Handflächen zueinander zeigen.'},
         'Oberkörper bleibt aufrecht; langsam zurück.', 'Gesäß auf der Bank, Füße flach am Boden.'))


# ---------- Kniend am oberen Kabelzug ----------
KP = [0, -0.85, 2.3]          # obere Rolle vor der Person
KTOWER = [box([0, -0.98, 1.2], [0.16, 0.08, 1.2], DARK)]
K_CAM = {'cam': [2.6, -2.6, 1.8], 'target': [0, -0.35, 0.85], 'lens': 40}
K_BODEN = 'Knie und Zehen am Boden (Matte); nichts sinkt ein.'


def kn(lean, arms, phi=0, half=False, head=None):
    if not half:
        return B.kneel(phi, lean, load=arms, head=head, toes=True)
    # halber Kniestand: rechtes Knie am Boden, linker Fuß vorn flach
    p, an = B.body((0.0, 0.02, 0.56), lean, head=lean - 8 if head is None else head)
    p = B.feet(p, an, l=(0.14, -0.5, 0.062), r=(-0.12, 0.42, 0.11), pole=(0.1, -1, 0.1), poler=(0, -0.3, -1),
               foot=[0.1, -1, -0.09], footr=[0, 1, -0.55])
    p = arms(p, an)
    return dict(p, **B._shift(an))


def kprops(grip, to='hands'):
    g = {'bar': [{'t': 'pullbar', 'len': 1.0}], 'rope': [{'t': 'line', 'from': 'handL', 'to': 'handR', 'r': 0.016, 'band': False}],
         'one': [{'t': 'handle', 'hand': 'R'}]}[grip]
    return KTOWER + [{'t': 'line', 'from': KP, 'to': to}] + g


ka = kn(4, armsf((0.3, 0.45, 0.25), (0, -0.4, 1), hand=(0.3, 1, 0)))
kb = kn(4, armsf((0.17, 0.02, 0.25), (-0.1, -0.4, 1), hand=(0.2, 1, 0)), head=0)
mv('m-pulldown-kneel', {'A': ka, 'B': kb}, ROOT0, K_CAM, extra={'equip': {'cable': kprops('bar')}}, ground='floor', seq=SLOW,
   spec=('Vor dem oberen Kabelzug knien, Latzugstange schulterbreit gefasst, Oberkörper aufrecht.',
         {'A': 'Arme gestreckt schräg nach vorn oben.', 'B': 'Stange zur oberen Brust gezogen, Ellbogen nach unten.'},
         'Oberkörper bleibt aufrecht und ruhig; langsam zurück.', K_BODEN))
ha = kn(4, armsf((0.28, 0.48, 0.12), (0, -0.4, 1), sides='R', hand=(0.3, 1, 0), rest=hip_rest('L')), half=True)
hb = kn(4, armsf((0.06, 0.04, 0.24), (-0.3, -0.5, 1), sides='R', hand=(0.2, 1, 0), rest=hip_rest('L')), half=True)
for s in 'L':
    pass
mv('m-pulldown-half-kneel-one', {'A': ha, 'B': hb}, ROOT0, K_CAM, extra={'equip': {'cable': kprops('one', 'handR')}}, ground='clamp', seq=SLOW,
   spec=('Im halben Kniestand vor dem oberen Kabelzug, das rechte Knie (Zugseite) am Boden, linker Fuß vorn; Einzelgriff rechts mit gestrecktem Arm über dem Kopf.',
         {'A': 'Rechter Arm gestreckt nach oben vorn.', 'B': 'Ellbogen zur Hüfte nach unten gezogen, Griff neben der Schulter.'},
         'Oberkörper bleibt aufrecht, nicht zur Seite kippen; danach Seite wechseln.', 'Rechtes Knie und Zehen am Boden, linker Fuß flach; nichts sinkt ein.'))
# Seil kniend: zur oberen Brust mit Ellbogen nach außen
ra = kn(4, armsf((0.42, 0.28, 0.08), (0, -0.2, 1), hand=(1, 0.3, 0)), phi=8)
rb = kn(4, armsf((0.14, 0.12, 0.2), (-0.6, 0.0, 1), hand=(0.6, 0.5, 0.3)), phi=8)
mv('m-high-row-kneel-rope', {'A': ra, 'B': rb}, ROOT0, K_CAM, extra={'equip': {'cable': kprops('rope')}}, ground='floor', seq=SLOW,
   spec=('Seil am oberen Kabelzug, etwa zwei Fuß davor knien, das Seil mit gestreckten Armen vor dem Körper.',
         {'A': 'Arme gestreckt nach vorn oben.', 'B': 'Seil zur oberen Brust gezogen, Ellbogen nach außen, Schulterblätter ganz zusammen; kurz halten.'},
         'Oberkörper bleibt aufrecht.', K_BODEN))
oa = kn(4, armsf((0.34, 0.36, 0.14), (0, -0.4, 1), sides='R', hand=(1, 0.3, 0), rest=hip_rest('L')), phi=8)
ob = kn(4, armsf((0.12, -0.02, 0.22), (-0.6, -0.4, 0.6), sides='R', hand=(0.5, 0.5, -0.3), rest=hip_rest('L')), phi=8)
mv('m-high-row-kneel-one', {'A': oa, 'B': ob}, ROOT0, K_CAM, extra={'equip': {'cable': kprops('one', 'handR')}}, ground='floor', seq=SLOW,
   spec=('Vor dem Kabelturm knien, Einzelgriff an der oberen Rolle in der rechten Hand, Arm gestreckt, Handfläche nach vorn.',
         {'A': 'Rechter Arm gestreckt nach vorn oben.', 'B': 'Griff zum Oberkörper gezogen, Schulterblatt zurück; Hand dabei gedreht, sodass die Handfläche zum Körper zeigt.'},
         'Oberkörper bleibt ruhig; danach Seite wechseln.', K_BODEN))
# Überzug und Rudern am Seil kniend
pa = kn(6, armsf((0.25, 0.52, 0.08), (0, 0, 1), hand=(0.3, 1, 0)))
pv = kn(10, armsf((0.42, -0.42, 0.1), (0, 0, 1), hand=(1, -0.4, 0)))
pb = kn(8, armsf((0.12, -0.42, 0.18), (-1, -0.3, 0.3), hand=(1, 0, 0)))
mv('m-pullover-row-kneel', {'A': pa, 'V': pv, 'B': pb}, ROOT0, K_CAM, extra={'equip': {'cable': kprops('rope')}}, ground='floor',
   seq=[['A', 'V', 22], ['V', 'B', 14], ['B', 'B', 6], ['B', 'V', 14], ['V', 'A', 22]],
   spec=('Vor dem oberen Kabelzug knien, das Seil mit gestreckten Armen über dem Kopf.',
         {'A': 'Arme gestreckt über dem Kopf.', 'V': 'Überzug: Seil mit gestreckten Armen im Bogen bis vor die Oberschenkel gezogen.',
          'B': 'Rudern: Ellbogen nach hinten gebeugt, Seil zur Hüfte.'},
         'Oberkörper bleibt aufrecht; in umgekehrter Reihenfolge zurück.', K_BODEN))


# ---------- Stehend am oberen Kabelzug ----------
SP = [0, -0.9, 2.15]
STOWER = [box([0, -1.02, 1.15], [0.16, 0.07, 1.15], DARK)]
S_CAM = {'cam': [2.7, -2.5, 1.6], 'target': [0, -0.35, 1.0], 'lens': 40}
FEET_P = dict(pole=(0.15, -1, 0), foot=[0.12, -1, -0.09], footr=[-0.12, -1, -0.09])


def stand(lean, arms, hip=(0.0, 0.05, 0.88), l=(0.13, 0.0), r=None, head=None):
    return B.pose2(hip, lean, l, r, load=arms, head=lean - 10 if head is None else head, **FEET_P)


def sprops(grip, to='hands', p=SP, tower=STOWER):
    g = {'bar': [{'t': 'pullbar', 'len': 0.9}], 'rope': [{'t': 'line', 'from': 'handL', 'to': 'handR', 'r': 0.016, 'band': False}],
         'one': [{'t': 'handle', 'hand': 'R'}], 'oneL': [{'t': 'handle', 'hand': 'L'}]}[grip]
    return tower + [{'t': 'line', 'from': p, 'to': to}] + g


STR_TXT = {'A': 'Arme fast gestreckt vor dem Körper auf Kopfhöhe.', 'B': 'Mit gestreckten Armen im Bogen bis an die Oberschenkel gezogen.'}
sa = stand(14, armsf((0.5, 0.2, 0.2), (0, 0, 1), hand=(1, 0.2, 0)))
sb = stand(14, armsf((0.22, -0.55, 0.2), (0, 0, 1), hand=(0.3, -1, 0)))
mv('m-straight-arm-bar', {'A': sa, 'B': sb}, ROOT0, S_CAM, extra={'equip': {'cable': sprops('bar')}}, seq=SLOW,
   spec=('Vor dem oberen Kabelzug stehen, leicht vorgebeugt; gerade Stange schulterbreit mit fast gestreckten Armen auf Kopfhöhe.',
         STR_TXT, 'Arme bleiben gestreckt, Oberkörper ruhig; langsam zurück.', STEH))
sra = stand(14, armsf((0.5, 0.2, 0.08), (0, 0, 1), hand=(1, 0.2, 0)))
srb = stand(14, armsf((0.12, -0.6, 0.24), (0, 0, 1), hand=(0.3, -1, 0.2)))
mv('m-straight-arm-rope', {'A': sra, 'B': srb}, ROOT0, S_CAM, extra={'equip': {'cable': sprops('rope')}}, seq=SLOW,
   spec=('Vor dem oberen Kabelzug stehen, leicht vorgebeugt; das Seil mit fast gestreckten Armen auf Kopfhöhe.',
         {'A': STR_TXT['A'], 'B': 'Seil mit gestreckten Armen im Bogen bis neben die Hüften gezogen, Enden leicht auseinander.'},
         'Arme bleiben gestreckt, Schulterblätter kontrolliert; langsam zurück.', STEH))
SL = dict(l=(0.14, -0.2), r=(-0.12, 0.3))
sla = stand(32, armsf((0.55, 0.25, 0.08), (0, 0, 1), hand=(1, 0.2, 0)), hip=(0.0, 0.1, 0.86), **SL)
slb = stand(32, armsf((0.15, -0.6, 0.22), (0, 0, 1), hand=(0.3, -1, 0.2)), hip=(0.0, 0.1, 0.86), **SL)
mv('m-straight-arm-rope-lean', {'A': sla, 'B': slb}, ROOT0, S_CAM, extra={'equip': {'cable': sprops('rope')}}, seq=PAUSE if False else SLOW,
   spec=('Seil an der oberen Rolle; etwa zwei Fuß davor in Schrittstellung stehen, aus der Hüfte mit geradem Rücken vorgebeugt, Arme gestreckt nach vorn oben.',
         {'A': 'Arme gestreckt vor dem Körper nach oben.', 'B': 'Seil mit gestreckten Armen bis an die Oberschenkel gezogen; kurz halten.'},
         'Rücken bleibt gerade, Arme gestreckt; Gewicht oben nicht ganz ablegen.', STEH))
# seitlich: Kabelturm links (+x), rechter Arm gestreckt von oben links im Bogen zur rechten Hüfte
SSP = [0.85, -0.05, 2.15]
SSTOWER = [box([0.97, -0.05, 1.15], [0.07, 0.16, 1.15], DARK)]
ssa = stand(2, armsf((0.05, 0.5, -0.08), (0, 0, 1), sides='R', hand=(0, 1, 0), rest=hip_rest('L')), head=-6)
ssb = stand(2, armsf((0.04, -0.6, 0.25), (0, 0, 1), sides='R', hand=(0, -1, 0), rest=hip_rest('L')), head=-6)
mv('m-side-straight-arm', {'A': ssa, 'B': ssb}, ROOT0, {'cam': [1.6, -3.2, 1.6], 'target': [0.2, 0, 1.1], 'lens': 40},
   extra={'equip': {'cable': sprops('one', 'handR', SSP, SSTOWER)}}, seq=SLOW,
   spec=('Seitlich zum oberen Kabelzug stehen (Turm links), den Einzelgriff mit der fernen, rechten Hand oben seitlich gefasst, Arm gestreckt; linke Hand an der Hüfte.',
         {'A': 'Rechter Arm gestreckt schräg über dem Kopf zum Turm hin.', 'B': 'Gestreckter Arm seitlich im Bogen nach unten bis an die rechte Hüfte.'},
         'Arm bleibt gestreckt, Oberkörper aufrecht; danach Seite wechseln.', STEH))
XP = [-0.55, -0.75, 2.15]
XTOWER = [box([-0.6, -0.87, 1.15], [0.12, 0.07, 1.15], DARK)]
xa = stand(4, armsf((0.35, 0.42, -0.25), (0, 0, 1), sides='L', hand=(0.3, 1, 0), rest=hip_rest('R')))
xb = stand(4, armsf((0.08, -0.45, 0.24), (-0.3, -0.2, 1), sides='L', hand=(0, -1, 0), rest=hip_rest('R')))
mv('m-cross-body-pulldown', {'A': xa, 'B': xb}, ROOT0, S_CAM, extra={'equip': {'cable': sprops('oneL', 'handL', XP, XTOWER)}}, seq=SLOW,
   spec=('Am oberen Kabelzug stehen, Rolle vorn rechts; den Einzelgriff mit der linken (gegenüberliegenden) Hand hoch vor dem Körper gefasst, rechte Hand an der Hüfte.',
         {'A': 'Linker Arm gestreckt schräg nach rechts oben.', 'B': 'Griff diagonal quer vor dem Körper nach unten zur linken Hüfte gezogen.'},
         'Oberkörper bleibt ruhig; langsam zurück, danach Seite wechseln.', STEH))
xka = kn(4, armsf((0.35, 0.42, -0.25), (0, 0, 1), sides='L', hand=(0.3, 1, 0), rest=hip_rest('R')), phi=6)
xkb = kn(4, armsf((0.08, -0.38, 0.24), (-0.3, -0.2, 1), sides='L', hand=(0, -1, 0), rest=hip_rest('R')), phi=6)
mv('m-cross-body-pulldown-kneel', {'A': xka, 'B': xkb}, ROOT0, K_CAM, extra={'equip': {'cable': sprops('oneL', 'handL', [-0.55, -0.75, 2.0], XTOWER)}},
   ground='floor', seq=SLOW,
   spec=('Vor dem oberen Kabelzug knien, Rolle vorn rechts; den Einzelgriff mit der linken (gegenüberliegenden) Hand vor dem Körper gefasst.',
         {'A': 'Linker Arm gestreckt schräg nach rechts oben.', 'B': 'Griff diagonal quer vor dem Körper zur linken Hüfte gezogen.'},
         'Oberkörper bleibt aufrecht; danach Seite wechseln.', K_BODEN))
# zwischen zwei oberen Rollen, im Wechsel ein Arm zur Schulter
AHP = [box([sx * 0.95, -0.55, 1.15], [0.08, 0.08, 1.15], DARK) for sx in (-1, 1)] + [
    {'t': 'line', 'from': [0.9, -0.55, 2.2], 'to': 'handL'}, {'t': 'line', 'from': [-0.9, -0.55, 2.2], 'to': 'handR'},
    {'t': 'handle', 'hand': 'L'}, {'t': 'handle', 'hand': 'R'}]
EXT = (0.42, 0.38, 0.3)
PULLD = (0.05, 0.12, 0.3)
aa = stand(2, armsf(EXT, (0, 0, 1), hand=(1, 0.4, 0.3)))
al = stand(2, armsf(PULLD, (-1, -0.6, 0.4), tr=EXT, poler=(0, 0, 1), hand=(1, 0.4, 0.3)))
ar = stand(2, armsf(EXT, (0, 0, 1), tr=PULLD, poler=(-1, -0.6, 0.4), hand=(1, 0.4, 0.3)))
mv('m-high-row-alt', {'A': aa, 'L': al, 'R': ar}, ROOT0, {'cam': [2.4, -3.2, 1.7], 'target': [0, -0.2, 1.2], 'lens': 38},
   extra={'equip': {'cable': AHP}}, seq=[['A', 'L', 18], ['L', 'L', 4], ['L', 'A', 20], ['A', 'R', 18], ['R', 'R', 4], ['R', 'A', 20]],
   spec=('Zwischen zwei Kabelzügen stehen, Griffe an den oberen Rollen, beide Arme gestreckt schräg nach vorn oben.',
         {'A': 'Beide Arme gestreckt vorn oben.', 'L': 'Linker Arm schräg von oben zur Schulter gezogen, Ellbogen nach hinten unten, Schulterblatt zurück; rechter Arm bleibt gestreckt.',
          'R': 'Rechter Arm zur Schulter gezogen, linker gestreckt.'},
         'Oberkörper bleibt ruhig; langsam zurück, im Wechsel.', STEH))


# ---------- Rudern sitzend am unteren Kabelzug ----------
RP = [0, -1.08, 0.62]
ROW_FRAME = [box([0, 0.15, 0.2], [0.17, 0.45, 0.04], '#33405A'), box([0, 0.15, 0.08], [0.05, 0.4, 0.08], DARK),
             box([0, -0.72, 0.2], [0.24, 0.03, 0.16], DARK), box([0, -1.18, 0.7], [0.16, 0.07, 0.7], DARK)]
ROW_HIP = (0.0, 0.12, 0.33)
ROW_FEET = dict(l=(0.15, -0.63, 0.2), r=(-0.15, -0.63, 0.2), pole=(0.2, -0.4, 1), foot=[0.1, -0.5, 1], footr=[-0.1, -0.5, 1])
ROW_CAM = {'cam': [2.5, -2.5, 1.5], 'target': [0, -0.3, 0.6], 'lens': 40}
ROW_BODEN = 'Gesäß bleibt auf dem Sitz, Füße an der Fußstütze, Knie leicht gebeugt.'


def rowseat(lean, arms, head=None, hip=ROW_HIP, feet=ROW_FEET):
    return seated(lean, arms, head=head, hip=hip, feet=feet)


def row_props(grip, to='hands', frame=ROW_FRAME, pulley=RP):
    g = {'v': ld_props('v')[-4:], 'rope': [{'t': 'line', 'from': 'handL', 'to': 'handR', 'r': 0.016, 'band': False}],
         'oneL': [{'t': 'handle', 'hand': 'L'}], 'bar': [{'t': 'pullbar', 'len': 0.9}]}[grip]
    return frame + [{'t': 'line', 'from': pulley, 'to': to}] + g


ROW_A = (0.6, -0.28)
ROW_B = (0.1, -0.42)
cra = rowseat(2, armsf((ROW_A[0], ROW_A[1], 0.05), (0, 0, 1), hand=(1, 0, 0)))
crb = rowseat(2, armsf((ROW_B[0], ROW_B[1], 0.07), (-1, 0, 0.25), hand=(1, 0, 0)))
mv('m-cable-row', {'A': cra, 'B': crb}, ROOT0, ROW_CAM, extra={'equip': {'cable': row_props('v')}}, seq=SLOW,
   spec=('Am tiefen Kabelzug sitzen, Füße an der Fußstütze, Knie leicht gebeugt, Oberkörper aufrecht; enger Parallelgriff (V-Griff).',
         {'A': 'Arme gestreckt vor dem Körper.', 'B': 'Griff zum Bauch gezogen, Ellbogen eng am Körper nach hinten, Brust raus, Schulterblätter zusammen.'},
         'Oberkörper bleibt aufrecht und ruhig; langsam mit gestreckten Armen zurück.', ROW_BODEN))
EH = (0.0, 0.12, 0.45)
era = rowseat(0, armsf((ROW_A[0], ROW_A[1] + 0.05, 0.05), (0, 0, 1), hand=(1, 0, 0)), hip=EH)
erb = rowseat(0, armsf((ROW_B[0], ROW_B[1], 0.07), (-1, 0, 0.25), hand=(1, 0, 0)), hip=EH)
mv('m-cable-row-elevated', {'A': era, 'B': erb}, ROOT0, ROW_CAM,
   extra={'equip': {'cable': row_props('v', frame=ROW_FRAME + [box([0, 0.15, 0.3], [0.16, 0.25, 0.06], '#3A4256')])}}, seq=SLOW,
   spec=('Eine 10 bis 15 cm hohe Stufe liegt auf dem Sitz der Rudermaschine; darauf sitzen, Füße an der Fußstütze, Knie leicht gebeugt; V-Griff gefasst und mit gestreckten Armen aufgerichtet, Oberkörper 90 Grad zu den Beinen, Brust raus.',
         {'A': 'Arme gestreckt, Dehnung im Latissimus.', 'B': 'Griff zum Bauch gezogen, Arme nah am Körper; 1 s halten.'},
         'Oberkörper bleibt ruhig.', 'Gesäß bleibt auf der Stufe, Füße an der Fußstütze.'))
ora = rowseat(4, armsf((ROW_A[0], ROW_A[1], 0.0), (0, 0, 1), sides='L', hand=(1, 0, 0), rest=hip_rest('R')))
orb = rowseat(2, armsf((ROW_B[0], ROW_B[1] + 0.02, 0.18), (-1, 0, 0.2), sides='L', hand=(1, 0, 0), rest=hip_rest('R')))
mv('m-cable-row-one', {'A': ora, 'B': orb}, ROOT0, ROW_CAM, extra={'equip': {'cable': row_props('oneL', 'handL')}}, seq=SLOW,
   spec=('Am tiefen Kabelzug sitzen, Füße an der Fußstütze, Knie leicht gebeugt; Einzelgriff in der linken Hand im Obergriff, rechte Hand an der Hüfte; Oberkörper aufrecht, Brust raus.',
         {'A': 'Linker Arm gestreckt nach vorn, Handfläche nach unten.', 'B': 'Griff zum Bauch gezogen, Ellbogen nah am Körper; Hand dabei gedreht, bis die Handfläche zum Körper zeigt; 1 s halten.'},
         'Oberkörper bleibt ruhig; Schulter bleibt unten; danach Seite wechseln.', ROW_BODEN))
nra = rowseat(0, armsf((ROW_A[0], ROW_A[1] + 0.05, 0.08), (0, 0.2, 1), hand=(1, 0, 0)))
nrb = rowseat(0, armsf((0.08, 0.16, 0.12), (-0.5, 0.15, 1), hand=(0, 1, 0)))
mv('m-cable-row-neck', {'A': nra, 'B': nrb}, ROOT0, ROW_CAM, extra={'equip': {'cable': row_props('rope')}}, seq=SLOW,
   spec=('Am tiefen Kabelzug mit Seilgriff sitzen, Seilenden im Obergriff, Rücken fast senkrecht, Knie leicht gebeugt, Arme gestreckt vor dem Körper.',
         {'A': 'Arme gestreckt nach vorn, Ellbogen leicht nach außen.', 'B': 'Ellbogen gehoben und gebeugt, Seil zum Hals gezogen, Oberarme waagrecht, Hände fast neben den Ohren, Ellbogen weit außen und leicht hinter dem Rücken; 1 s halten.'},
         'Oberkörper bewegt sich nie; Oberarme bleiben waagrecht.', ROW_BODEN))
# Band um die Fußsohlen, Beine gestreckt am Boden
BAND_FEET = [{'t': 'line', 'from': {'at': 'foot' + s, 'off': [0, -0.03, 0.02]}, 'to': 'hands', 'band': True, 'r': 0.009} for s in 'LR'] + \
    ld_props('v')[-4:]


def floor_sit(lean, arms):
    p, an = B.body((0.0, 0.1, 0.12), lean, head=lean - 6)
    p = merge(p, leg(85, 88))
    p = arms(p, an)
    return dict(p, **B._shift(an))


bra = floor_sit(-2, armsf((0.55, -0.3, 0.05), (0, 0, 1), hand=(1, 0, 0)))
brb = floor_sit(-4, armsf((0.1, -0.42, 0.07), (-1, 0, 0.25), hand=(1, 0, 0)))
mv('m-band-row-seated', {'A': bra, 'B': brb}, ROOT0, {'cam': [2.6, -2.3, 1.2], 'target': [0, -0.3, 0.4], 'lens': 40}, ground='floor',
   extra={'equip': {'band': BAND_FEET}}, seq=SLOW,
   spec=('Mit gestreckten Beinen auf dem Boden sitzen, das Band um die Fußsohlen, beide Enden an einem V-Griff; Oberkörper aufrecht.',
         {'A': 'Arme gestreckt nach vorn.', 'B': 'Griff zum Bauch gezogen, Ellbogen eng am Körper, Schulterblätter zusammen.'},
         'Oberkörper bleibt aufrecht; langsam zurück.', 'Gesäß und Beine liegen auf dem Boden; nichts sinkt ein.'))


# ---------- Rudern an Maschinen ----------
MR_FEET = dict(l=(0.16, -0.38, 0.067), r=(-0.16, -0.38, 0.067), pole=(0.2, -1, 0.3), foot=[0.1, -1, -0.09], footr=[-0.1, -1, -0.09])
MR_PROPS = [B.seat(y=0.12, top=0.45), pad([0, -0.27, 1.0], [0.18, 0.05, 0.2]), box([0, -0.36, 0.7], [0.04, 0.04, 0.4], DARK)] + [
    {'t': 'line', 'from': {'at': 'hand' + s, 'off': [0, 0, 0]}, 'to': [sx * 0.3, -0.8, 0.35], 'r': 0.025} for s, sx in (('L', 1), ('R', -1))] + [
    {'t': 'handle', 'hand': 'L', 'axis': 'z'}, {'t': 'handle', 'hand': 'R', 'axis': 'z'}, box([0, -0.85, 0.3], [0.35, 0.08, 0.3], DARK)]
MR_CAM = {'cam': [3.0, -1.0, 1.9], 'target': [0, -0.25, 0.85], 'lens': 40}
mra = seated(6, armsf((0.58, -0.12, 0.2), (0, 0, 1), hand=(1, 0, 0)), feet=MR_FEET)
mrb = seated(6, armsf((0.02, -0.2, 0.22), (-1, 0, 0.2), hand=(1, 0, 0)), feet=MR_FEET)
mv('m-machine-row', {'A': mra, 'B': mrb}, ROOT0, MR_CAM, extra={'equip': {'machine': MR_PROPS, 'cable': MR_PROPS}}, seq=SLOW,
   spec=('An der Rudermaschine sitzen, Brust am Polster, Füße fest am Boden; Griffe auf Brusthöhe mit gestreckten Armen gefasst.',
         {'A': 'Arme gestreckt nach vorn.', 'B': 'Griffe zum Körper gezogen, Ellbogen nah am Körper nach hinten, Schulterblätter zusammen; kurz halten.'},
         'Brust bleibt am Polster; langsam zurück, ohne das Gewicht abzulegen.', SITZ))
MH_PROPS = [B.seat(y=0.12, top=0.45), pad([0, -0.2, 0.69], [0.24, 0.07, 0.045]), box([0, -0.2, 0.55], [0.03, 0.03, 0.12], DARK)] + [
    {'t': 'line', 'from': {'at': 'hand' + s, 'off': [0, 0, 0]}, 'to': [sx * 0.32, 0.5, 2.35], 'r': 0.025} for s, sx in (('L', 1), ('R', -1))] + [
    {'t': 'handle', 'hand': 'L'}, {'t': 'handle', 'hand': 'R'}, box([0, 0.6, 1.2], [0.4, 0.06, 1.2], DARK)]
mha = seated(2, armsf((0.32, 0.5, 0.25), (0, -0.4, 1), hand=(0.3, 1, 0)))
mhb = seated(2, armsf((0.06, -0.02, 0.27), (-1, -0.6, 0.4), hand=(0.3, 1, 0)))
mv('m-machine-high-row', {'A': mha, 'B': mhb}, ROOT0, {'cam': [2.6, -2.6, 1.7], 'target': [0, -0.2, 1.15], 'lens': 40},
   extra={'equip': {'machine': MH_PROPS}}, seq=SLOW,
   spec=('An der Hebelmaschine für hohes Rudern sitzen, Sitz so hoch, dass die Griffe über dem Kopf gerade erreichbar sind; Knie unter dem Polster; Griffe im Obergriff.',
         {'A': 'Arme gestreckt schräg nach vorn oben.', 'B': 'Griffe zum Oberkörper gezogen, Ellbogen nach hinten unten, Schulterblätter zusammen; kurz halten.'},
         'Oberkörper bleibt ruhig; das Gewicht oben nicht ablegen.', SITZ))
# Shotgun Row: weite Schrittstellung, Einzelgriff unten, einarmig mit Drehung der Hand nach oben
SGP = [0.18, -1.15, 0.25]
SG_PROPS = [box([0.18, -1.28, 0.7], [0.16, 0.07, 0.7], DARK), {'t': 'line', 'from': SGP, 'to': 'handL'}, {'t': 'handle', 'hand': 'L'}]
SG = dict(l=(0.15, 0.32), r=(-0.15, -0.38))
sga = stand(12, armsf((0.55, -0.2, 0.05), (0, 0, 1), sides='L', hand=(1, -0.2, 0), rest=hip_rest('R')), hip=(0.0, 0.0, 0.82), **SG)
sgb = stand(10, armsf((0.04, -0.4, 0.2), (-1, 0, 0.2), sides='L', hand=(1, 0, 0), rest=hip_rest('R')), hip=(0.0, 0.0, 0.82), **SG)
mv('m-shotgun-row', {'A': sga, 'B': sgb}, ROOT0, S_CAM, extra={'equip': {'cable': SG_PROPS}}, seq=SLOW,
   spec=('Einzelgriff am unteren Kabelzug in der linken Hand; einige Schritte zurück in weiter Schrittstellung (rechter Fuß vorn), Arm gestreckt, Schulter nach vorn.',
         {'A': 'Linker Arm gestreckt nach vorn unten, Schulter vorgeschoben.', 'B': 'Schulter zurückgezogen, Ellbogen gebeugt, Griff zur Hüfte; Handfläche dabei nach oben gedreht; kurz halten.'},
         'Oberkörper bleibt ruhig; danach Seite wechseln.', STEH))
# Einarmig seitlich auf Hüfthöhe ziehen (Kabelzug rechts, linker Arm zieht quer vor dem Bauch nach links außen)
LRP = [-0.85, -0.12, 1.0]
LR_PROPS = [box([-0.97, -0.12, 1.15], [0.07, 0.16, 1.15], DARK), {'t': 'line', 'from': LRP, 'to': 'handL'}, {'t': 'handle', 'hand': 'L'}]
lra = stand(2, armsf((0.36, -0.36, -0.22), (0.2, 0.3, 1), sides='L', hand=(0, 0, -1), rest=hip_rest('R')))
lrb = stand(2, armsf((0.04, -0.32, 0.5), (-0.6, 0.2, 1), sides='L', hand=(0.2, 0, -1), rest=hip_rest('R')))
mv('m-lateral-row-cable-one', {'A': lra, 'B': lrb}, ROOT0, {'cam': [2.6, -2.8, 1.6], 'target': [0, -0.1, 1.05], 'lens': 40},
   extra={'equip': {'cable': LR_PROPS}}, seq=SLOW,
   spec=('Seitlich zum Kabelzug stehen (Turm rechts), Griff auf Hüfthöhe in der äußeren, linken Hand; der Arm reicht quer vor dem Bauch zum Turm.',
         {'A': 'Linker Arm quer vor dem Bauch zum Turm.', 'B': 'Griff quer über den Körper nach links außen gezogen, der Ellbogen führt, bis der Arm seitlich neben dem Körper ist.'},
         'Oberkörper bleibt aufrecht und dreht nicht mit; langsam zurück; danach Seite wechseln.', STEH))
M['m-upright-row-cable'] = merge(_SCH_UR := __import__('schulter').M['m-upright-row'], {'pull': [0, -0.55, 0.12]})
sp('m-upright-row-cable', 'Gerade Stange am unteren Kabelzug im Obergriff etwas enger als schulterbreit, Stange liegt auf den Oberschenkeln, Ellbogen leicht gebeugt, Rücken gerade.',
   {'A': 'Arme fast gestreckt, Stange an den Oberschenkeln.', 'B': 'Stange dicht am Körper bis fast ans Kinn gezogen, Ellbogen höher als die Unterarme; 1 s halten.'},
   'Oberkörper bleibt ruhig; die Ellbogen führen.', STEH)


# ---------- Rudern vorgebeugt ----------
HG_CAM = {'cam': [2.9, -2.1, 1.75], 'target': [0, 0.0, 0.62], 'lens': 40}
H45 = ((0.15, 0.86), 45)
H80 = ((0.24, 0.80), 80)
P_ROW = (-1, -0.6, 0.35)       # Ellbogen nach hinten oben, nah am Körper
P_ROW_OUT = (-0.5, -0.2, 1)    # Ellbogen weit nach außen


def bent(h, arms=None, x=0.12, grip_x=0.24, near=None, head=None, out=8):
    """Vorgebeugt mit Hüftgelenk h[0] und Neigung h[1]; arms = Last-Funktion, sonst hängen die Arme senkrecht."""
    hd = h[1] - 60 if head is None else head
    return B.hinge(h[0], h[1], x=x, grip_x=grip_x, load=arms, near=near, head=hd, out=out)


def pull_to(u, gx=0.24, f=0.14, pole=P_ROW, sides='LR', rest=None, hand=None):
    return armsf((f, u, gx), pole, sides=sides, rest=rest, hand=hand)


ROW_RUHIG = 'Oberkörper bleibt ruhig, kein Schwung; Rücken gerade, Knie leicht gebeugt.'
BAR_TXT45 = {'A': 'Oberkörper etwa 45 Grad vorgebeugt, Rücken gerade, Arme hängen gestreckt.', 'B': 'Stange zum unteren Bauch gezogen, Ellbogen nah am Körper nach hinten.'}
BAR_TXT80 = {'A': 'Oberkörper fast waagrecht vorgebeugt, Rücken gerade, Arme hängen gestreckt.', 'B': 'Stange zur unteren Brust gezogen, Ellbogen nach hinten; 1 s halten.'}


def row(mid, h, b_u, start, txt, gx=0.24, pole=P_ROW, hold='both', props=None, seq=None, ruhig=ROW_RUHIG, extra=None, x=0.12, out=8, f=0.14,
        boden=STEH, axis=None):
    a = bent(h, x=x, grip_x=gx, out=out)
    b = bent(h, pull_to(b_u, gx, f, pole), x=x, grip_x=gx, near=a, out=out)
    ex = dict(extra or {})
    if axis:
        ex['axis'] = axis
    mv(mid, {'A': a, 'B': b}, ROOT0, HG_CAM, hold=hold, props=props, seq=seq or SLOW, extra=ex, spec=(start, txt, ruhig, boden))


row('m-row-bar', H45, -0.38, 'Langhantel schulterbreit im Obergriff, Knie leicht gebeugt, Oberkörper mit geradem Rücken etwa 45 Grad vorgebeugt.', BAR_TXT45)
row('m-row-bar-under', H45, -0.40, 'Langhantel schulterbreit im Untergriff, Knie leicht gebeugt, Oberkörper mit geradem Rücken etwa 45 Grad vorgebeugt.',
    {'A': BAR_TXT45['A'], 'B': 'Stange zum Bauchnabel gezogen, Ellbogen eng am Körper.'}, gx=0.2)
row('m-row-bar-flat', H80, -0.25, 'Langhantel im Obergriff etwas weiter als schulterbreit, Knie leicht gebeugt, Oberkörper fast waagrecht, Rücken gerade, Kopf oben.',
    BAR_TXT80, gx=0.28)
row('m-row-bar-flat-under', H80, -0.32, 'Langhantel schulterbreit im Untergriff, Knie leicht gebeugt, Oberkörper fast waagrecht, Rücken gerade, Kopf oben.',
    {'A': BAR_TXT80['A'], 'B': 'Stange zum Bauch gezogen, Ellbogen eng am Körper; 1 s halten.'}, gx=0.2)
SMITH_ROW = [box([sx * 0.72, 0.1 - 0.42, 1.1], [0.035, 0.035, 1.1], DARK) for sx in (-1, 1)] + [box([0, -0.32, 2.2], [0.76, 0.04, 0.03], DARK)]
row('m-row-smith', H80, -0.25, 'Stange der Multipresse etwa 5 cm unter Kniehöhe; Knie leicht gebeugt, Oberkörper fast waagrecht, Rücken gerade, Kopf oben; Stange im Obergriff ausgehakt.',
    BAR_TXT80, gx=0.28, props=SMITH_ROW + [{'t': 'barbell'}], hold='none')
# Pendlay: jede Wiederholung vom Boden
pa = bent(((0.28, 0.72), 84), lambda p, an, near=None: B.hands_w(p, an, [0.28, -0.12, B.FLOOR_Z], (0.4, 0.5, 0.0), near=near), grip_x=0.28)
pb = bent(((0.28, 0.72), 84), pull_to(-0.25, 0.28), grip_x=0.28, near=pa)
mv('m-row-pendlay', {'A': pa, 'B': pb}, ROOT0, HG_CAM, hold='both', seq=[['A', 'A', 8], ['A', 'B', 10], ['B', 'B', 4], ['B', 'A', 14], ['A', 'A', 10]],
   spec=('Langhantel liegt am Boden über dem Mittelfuß; mit geradem Rücken vorgebeugt, Oberkörper fast waagrecht, Griff etwas weiter als schulterbreit.',
         {'A': 'Stange liegt am Boden, Arme gestreckt.', 'B': 'Stange explosiv an die untere Brust gezogen.'},
         'Oberkörper bleibt waagrecht; jede Wiederholung kommt wieder ganz auf dem Boden zur Ruhe.', STEH))
row('m-row-db', H80, -0.38, 'Je eine Kurzhantel, Handflächen zum Körper; Knie leicht gebeugt, Oberkörper mit geradem Rücken fast waagrecht, Kopf oben.',
    {'A': 'Hanteln hängen senkrecht unter den Schultern, Arme gestreckt.', 'B': 'Hanteln seitlich zur Hüfte gezogen, Ellbogen nah am Körper; 1 s halten.'}, gx=0.22)
row('m-row-db-neutral', H80, -0.36, 'Je eine Kurzhantel, Handflächen zueinander; Knie leicht gebeugt, Oberkörper fast waagrecht, Rücken gerade, Kopf oben.',
    {'A': 'Hanteln hängen senkrecht, Arme gestreckt.', 'B': 'Hanteln seitlich hochgezogen, Schulterblätter zusammen; 1 s halten.'}, gx=0.2, axis='y')
dda = bent(((0.3, 0.62), 82), lambda p, an, near=None: B.hands_w(p, an, [0.2, -0.1, 0.085], (0.4, 0.5, 0.0), near=near), grip_x=0.2)
ddb = bent(((0.3, 0.62), 82), pull_to(-0.36, 0.2), grip_x=0.2, near=dda)
mv('m-row-db-dead', {'A': dda, 'B': ddb}, ROOT0, HG_CAM, hold='both', seq=[['A', 'A', 8], ['A', 'B', 10], ['B', 'B', 4], ['B', 'A', 14], ['A', 'A', 10]],
   spec=('Zwei Kurzhanteln stehen am Boden; mit geradem Rücken vorgebeugt, Hanteln im Untergriff, Oberkörper fast waagrecht.',
         {'A': 'Hanteln stehen am Boden, Arme gestreckt.', 'B': 'Hanteln explosiv zur Hüfte gezogen.'},
         'Jede Wiederholung beginnt am Boden; Oberkörper bleibt ruhig.', STEH))

# Kettlebells bzw. Kurzhanteln stehen vor den Füßen am Boden
KB_Z = 0.27      # Griff einer am Boden stehenden Kettlebell
LOW_H = ((0.3, 0.62), 82)


def floor_grip(gx, z, y=-0.12):
    return lambda p, an, near=None: B.hands_w(p, an, [gx, y, z], (0.4, 0.5, 0.0), near=near)


def alt_pull(gx, z, u, side, y=-0.12, pole=P_ROW):
    """Eine Hand rudert (side), die andere hält ihr Gewicht am Boden."""
    def f(p, an, near=None):
        q = floor_grip(gx, z, y)(p, an, near)
        return B.arms_c(q, an, (0.14, u, gx), pole, sides=side, near=near)
    return f


ka0 = bent(LOW_H, floor_grip(0.2, KB_Z), grip_x=0.2)
mv('m-row-kb-alt', {'A': ka0, 'L': bent(LOW_H, alt_pull(0.2, KB_Z, -0.36, 'L'), near=ka0), 'R': bent(LOW_H, alt_pull(0.2, KB_Z, -0.36, 'R'), near=ka0)},
   ROOT0, HG_CAM, hold='both', seq=[['A', 'L', 18], ['L', 'L', 4], ['L', 'A', 18], ['A', 'R', 18], ['R', 'R', 4], ['R', 'A', 18]],
   spec=('Zwei Kettlebells stehen vor den Füßen; Knie leicht gebeugt, Gesäß weit nach hinten, vorgebeugt, beide Griffe gefasst.',
         {'A': 'Beide Kettlebells am Boden, Arme gestreckt.', 'L': 'Linke Kettlebell zum Bauch gezogen, Schulterblatt zurück; rechte bleibt am Boden.',
          'R': 'Rechte Kettlebell zum Bauch gezogen, linke am Boden.'},
         'Rücken bleibt gerade; im Wechsel.', STEH))
mv('m-row-kb', {'A': ka0, 'B': bent(LOW_H, pull_to(-0.36, 0.2), grip_x=0.2, near=ka0)}, ROOT0, HG_CAM, hold='both', seq=SLOW,
   spec=('Zwei Kettlebells stehen vor den Füßen; Knie leicht gebeugt, Gesäß weit nach hinten, vorgebeugt, beide gefasst.',
         {'A': 'Kettlebells am Boden, Arme gestreckt.', 'B': 'Beide Kettlebells zum Bauch gezogen, Schulterblätter zusammen.'},
         'Rücken bleibt gerade.', STEH))
ko0 = bent(LOW_H, armsf((0.3, -0.62, 0.0), (0.4, 0.5, 0.0), sides='R', rest=rest_thigh('L')), grip_x=0.0)
ko0 = bent(LOW_H, lambda p, an, near=None: rest_thigh('L')(B.hands_w(p, an, [0, 0, 0], (0, 0, 0), tr=[-0.04, -0.14, KB_Z], poler=(-0.4, 0.5, 0.0), sides='R'), an))
mv('m-row-kb-one', {'A': ko0, 'B': bent(LOW_H, pull_to(-0.36, 0.18, sides='R', rest=rest_thigh('L')), near=ko0)}, ROOT0, HG_CAM, hold='R', seq=SLOW,
   spec=('Eine Kettlebell steht vor den Füßen; Knie leicht gebeugt, Gesäß weit nach hinten, vorgebeugt; rechte Hand am Griff, linke Hand auf dem Oberschenkel.',
         {'A': 'Kettlebell am Boden, rechter Arm gestreckt.', 'B': 'Kettlebell zum Bauch gezogen, Schulterblatt zurück, Ellbogen gebeugt.'},
         'Rücken bleibt gerade; danach Seite wechseln.', STEH))
GOR_H = ((0.3, 0.6), 84)
DB_Z = 0.085
go0 = bent(GOR_H, floor_grip(0.13, DB_Z, -0.05), x=0.32, out=20)
mv('m-row-gorilla', {'A': go0, 'L': bent(GOR_H, alt_pull(0.13, DB_Z, -0.36, 'L', -0.05), x=0.32, out=20, near=go0),
                     'R': bent(GOR_H, alt_pull(0.13, DB_Z, -0.36, 'R', -0.05), x=0.32, out=20, near=go0)},
   ROOT0, HG_CAM, hold='both', extra={'axis': 'y'}, seq=[['A', 'L', 18], ['L', 'L', 4], ['L', 'A', 18], ['A', 'R', 18], ['R', 'R', 4], ['R', 'A', 18]],
   spec=('Breiter Stand, Knie gebeugt, Oberkörper fast waagrecht; zwei Kurzhanteln stehen zwischen den Füßen am Boden, beide gefasst.',
         {'A': 'Beide Hanteln am Boden.', 'L': 'Linke Hantel zur Hüfte gerudert, rechte Hand stützt auf ihrer Hantel am Boden.',
          'R': 'Rechte Hantel gerudert, linke stützt.'},
         'Hantel jeweils ganz absetzen, dann Seite wechseln; Rücken gerade.', STEH))
lpa = bent(H80, grip_x=0.2)
lpb = bent(H80, armsf((0.12, -0.6, 0.2), (0, 0, 1), hand=(0, -1, 0)), grip_x=0.2, near=lpa)
mv('m-lat-pull-db', {'A': lpa, 'B': lpb}, ROOT0, HG_CAM, hold='both', seq=SLOW,
   spec=('Hüftbreit stehen, Knie leicht gebeugt, aus der Hüfte vorgebeugt, bis der Oberkörper fast waagrecht ist; je eine Kurzhantel hängt mit gestreckten Armen unter den Schultern.',
         {'A': 'Arme hängen gestreckt senkrecht.', 'B': 'Gestreckte Arme nach hinten bis neben die Hüfte geführt.'},
         'Arme bleiben gestreckt, Oberkörper ruhig; langsam zurück.', STEH))

# Einarmig mit Abstützen auf der Bank: linkes Knie und linke Hand auf der Bank, rechter Fuß am Boden
BENCH_ROW = [box([0.12, -0.05, 0.21], [0.15, 0.6, 0.03], '#33405A')] + [box([0.12, y, 0.1], [0.05, 0.05, 0.1], DARK) for y in (-0.5, 0.4)]


def bench_row(arm_fn, near=None):
    p, an = B.body((0.0, 0.2, 0.74), 80, head=10)
    p = B.feet(p, an, l=(0.13, 0.5, 0.33), r=(-0.24, 0.05, 0.062), pole=(0.0, -0.4, -1), poler=(-0.2, -1, 0.1),
               foot=[0, 1, -0.2], footr=[-0.1, -1, -0.09])
    p = B.hands_w(p, an, [0.15, -0.38, 0.27], (0.6, 0.4, 0.3), sides='L', hand=[0, -1, -0.3], near=near)
    p = arm_fn(p, an, near)
    return dict(p, **B._shift(an))


def hang_r(p, an, near=None):
    sl, sr = B.shoulders(p, an)
    return B.hands_w(p, an, [0, 0, 0], (0, 0, 0), tr=[sr[0] - 0.02, sr[1] - 0.04, sr[2] - 0.62], poler=(-0.4, 0.5, 0.0), sides='R', near=near)


br_a = bench_row(hang_r)
br_b = bench_row(lambda p, an, near: B.arms_c(p, an, (0.1, -0.4, 0.22), P_ROW, sides='R', near=near), near=br_a)
mv('m-row-db-bench', {'A': br_a, 'B': br_b}, ROOT0, HG_CAM, hold='R', props=BENCH_ROW, seq=SLOW,
   spec=('Linkes Knie und linke Hand auf einer Flachbank, rechter Fuß steht daneben am Boden; Rücken gerade und waagrecht; Kurzhantel in der rechten Hand.',
         {'A': 'Rechter Arm hängt gestreckt.', 'B': 'Hantel zur Hüfte gezogen, Ellbogen nah am Körper, Schulterblatt zurück.'},
         'Oberkörper bleibt waagrecht und dreht nicht auf; danach Seite wechseln.', 'Rechter Fuß flach am Boden, Knie und Hand auf der Bank; nichts sinkt ein.'))


def hand_bench(arm_fn, twist=0, near=None):
    p, an = B.body((0.0, 0.18, 0.84), 68, head=0, twist=twist)
    p = B.feet(p, an, l=(0.22, -0.15, 0.062), r=(-0.22, 0.3, 0.062), pole=(0.2, -1, 0.0), foot=[0.15, -1, -0.09], footr=[-0.15, -1, -0.09])
    p = B.hands_w(p, an, [0.2, -0.62, 0.45], (0.6, 0.4, 0.3), sides='L', hand=[0, -1, -0.3], near=near)
    p = arm_fn(p, an, near)
    return dict(p, **B._shift(an))


HB_BENCH = [box([0.2, -0.75, 0.21], [0.15, 0.3, 0.03], '#33405A'), box([0.2, -0.75, 0.1], [0.05, 0.05, 0.1], DARK)]
hb_a = hand_bench(hang_r)
hb_b = hand_bench(lambda p, an, near: B.arms_c(p, an, (0.1, -0.4, 0.22), P_ROW, sides='R', near=near), near=hb_a)
mv('m-row-db-hand-bench', {'A': hb_a, 'B': hb_b}, ROOT0, HG_CAM, hold='R', props=HB_BENCH, seq=SLOW,
   spec=('Linke Hand stützt auf einer Bank, Füße versetzt am Boden (linker Fuß vorn), Rücken gerade, Oberkörper etwas über der Waagrechten; schwere Kurzhantel rechts.',
         {'A': 'Rechter Arm hängt gestreckt.', 'B': 'Hantel vom gestreckten Arm zur Hüfte gezogen.'},
         'Kontrolliert absenken; danach Seite wechseln.', STEH))
hk_b = hand_bench(lambda p, an, near: B.arms_c(p, an, (0.1, -0.4, 0.22), P_ROW, sides='R', near=near), twist=-12, near=hb_a)
mv('m-row-kroc', {'A': hb_a, 'B': hk_b}, ROOT0, HG_CAM, hold='R', props=HB_BENCH, seq=[['A', 'B', 14], ['B', 'B', 3], ['B', 'A', 20], ['A', 'A', 3]] * 2,
   spec=('Schweres einarmiges Kurzhantelrudern: linke Hand stützt auf einer Bank, Füße breit, Oberkörper leicht über der Waagrechten.',
         {'A': 'Rechter Arm ganz gestreckt.', 'B': 'Hantel mit etwas Körpereinsatz kraftvoll zur Hüfte gezogen, Oberkörper dreht leicht mit.'},
         'Viele Wiederholungen, kontrolliert ganz absenken.', STEH))


# ---------- Landmine und T-Stange ----------
def lm_bar(pivot, at='hands', ext=(0, -0.12, 0), plate_off=((0, -0.18, 0), (0, -0.23, 0))):
    """Stange vom Drehpunkt am Boden zur Hand (bzw. Handmitte) und etwas darüber hinaus, Scheibe am Ende."""
    tip = {'at': at, 'off': list(ext)}
    return [{'t': 'line', 'from': pivot, 'to': tip, 'r': 0.016}, box(pivot, [0.08, 0.08, 0.04], DARK),
            {'t': 'line', 'from': {'at': at, 'off': list(plate_off[0])}, 'to': {'at': at, 'off': list(plate_off[1])}, 'r': 0.2}]


TB_PIVOT = [0, 1.35, 0.04]
TB_H = ((0.2, 0.74), 55)
TB_FEET = dict(x=0.3, out=18)
tba = bent(TB_H, lambda p, an, near=None: B.hands_w(p, an, [0.05, -0.2, 0.36], (0.4, 0.5, 0.0), hand=[0, -0.3, -1], near=near), grip_x=0.05, **TB_FEET)
tbb = bent(TB_H, armsf((0.16, -0.25, 0.05), (-1, -0.6, 0.35), hand=(1, -0.4, 0)), grip_x=0.05, near=tba, **TB_FEET)
TB_PROPS = lm_bar(TB_PIVOT, ext=(0, -0.14, -0.02), plate_off=((0, -0.2, -0.03), (0, -0.25, -0.03))) + [
    {'t': 'handle', 'hand': 'L', 'axis': 'y'}, {'t': 'handle', 'hand': 'R', 'axis': 'y'}]
mv('m-row-tbar', {'A': tba, 'B': tbb}, ROOT0, HG_CAM, extra={'equip': {'barbell': TB_PROPS}}, seq=SLOW,
   spec=('Stange in einer Landmine bzw. Ecke, Gewicht am eigenen Ende; breit über der Stange stehen, Doppelgriff (V-Griff) unter der Stange am Ende; Hüfte nach hinten, Brust hoch.',
         {'A': 'Arme gestreckt, Gewicht hängt unter der Brust.', 'B': 'Gewicht zum oberen Bauch gezogen, Schulterblätter zusammen, Ellbogen gebeugt; kurz halten.'},
         'Kein Reißen, kein Schwung; Oberkörperwinkel bleibt.', STEH))
TB2_H = ((0.24, 0.78), 78)
t2a = bent(TB2_H, lambda p, an, near=None: B.hands_w(p, an, [0.06, -0.3, 0.27], (0.4, 0.5, 0.0), hand=[0, -0.3, -1], near=near), grip_x=0.06, x=0.2, out=14)
t2b = bent(TB2_H, armsf((0.16, -0.18, 0.06), (-1, -0.6, 0.35), hand=(1, -0.4, 0)), grip_x=0.06, near=t2a, x=0.2, out=14)
mv('m-row-landmine-two', {'A': t2a, 'B': t2b}, ROOT0, HG_CAM, extra={'equip': {'barbell': TB_PROPS}}, seq=SLOW,
   spec=('Gewicht an einem Ende der Langhantel, das andere Ende in einer Ecke gesichert; über der Stange stehen, Oberkörper möglichst parallel zum Boden, Knie leicht gebeugt; beide Hände greifen die Stange direkt hinter den Scheiben.',
         {'A': 'Arme gestreckt.', 'B': 'Stange senkrecht hochgezogen, Ellbogen innen, bis die Scheiben die untere Brust berühren; 1 s halten.'},
         'Kein Schwung; nur die Arme bewegen sich.', STEH))
# einarmig: Stange rechts neben dem Körper, linke Hand auf dem Knie
L1_PIVOT = [-0.24, 1.35, 0.04]


def knee_rest(p, an):
    H = fk(p, an)
    k = H['thighL'][1]
    return B.hands_w(p, an, [k[0] + 0.02, k[1] - 0.02, k[2] + 0.08], (1, 0.4, -0.2), sides='L', hand=[0, -1, -0.5])


def lm1(h, u=None, x=0.15, out=10, near=None, f=0.12, pole=P_ROW, gx=0.24, z=0.28):
    def arms(p, an, near=None):
        q = knee_rest(p, an)
        if u is None:
            sl, sr = B.shoulders(q, an)
            return B.hands_w(q, an, [0, 0, 0], (0, 0, 0), tr=[-gx, sr[1] - 0.05, z], poler=(-0.4, 0.5, 0.0), sides='R', near=near)
        return B.arms_c(q, an, (f, u, gx), pole, sides='R', near=near)
    return bent(h, arms, x=x, out=out, near=near)


L1_PROPS = lm_bar(L1_PIVOT, at='handR', ext=(0, -0.1, 0), plate_off=((0, -0.16, 0), (0, -0.21, 0)))
l1a = lm1(TB2_H)
mv('m-row-landmine-one', {'A': l1a, 'B': lm1(TB2_H, -0.2, near=l1a)}, ROOT0, HG_CAM, extra={'equip': {'barbell': L1_PROPS}}, seq=SLOW,
   spec=('Gewicht an einem Ende der Langhantel, das andere Ende gesichert; Oberkörper möglichst parallel zum Boden, Knie leicht gebeugt; rechte Hand greift die Stange direkt hinter den Scheiben, linke Hand auf dem Knie.',
         {'A': 'Rechter Arm gestreckt.', 'B': 'Stange senkrecht hochgezogen, Ellbogen innen, bis die Scheiben die untere Brust berühren; 1 s halten.'},
         'Oberkörper schwingt nicht, nur der Arm bewegt sich; danach Seite wechseln.', STEH))
L1S_H = ((0.18, 0.8), 50)
l1sa = lm1(L1S_H, z=0.45)
mv('m-row-landmine-side', {'A': l1sa, 'B': lm1(L1S_H, -0.38, near=l1sa)}, ROOT0, HG_CAM, extra={'equip': {'barbell': L1_PROPS}}, seq=SLOW,
   spec=('Stange in einer Landmine; neben der Stange stehen, rechte Hand greift nah an der Hülse; Knie gebeugt, Hüfte nach hinten, Brust hoch; linke Hand auf dem Knie.',
         {'A': 'Rechter Arm gestreckt.', 'B': 'Gewicht zur Seite an die Hüfte gezogen, Schulter zurück, Ellbogen gebeugt; kurz halten.'},
         'Kein Reißen, kein Schwung; danach Seite wechseln.', STEH))
# Meadows Row: Stange quer, Ende rechts vorn, linker Unterarm auf dem linken Oberschenkel, Schrittstellung
MW_PIVOT = [1.35, -0.42, 0.04]


def meadows(u=None, f=0.1, pole=P_ROW, near=None, gx=0.2, z=0.32):
    def arms(p, an, near=None):
        H = fk(p, an)
        k = H['thighL'][1]
        q = B.hands_w(p, an, [k[0] - 0.02, k[1] + 0.04, k[2] + 0.05], (1, 0.6, -0.3), sides='L', hand=[-0.5, -0.6, -0.3], near=near)
        if u is None:
            sl, sr = B.shoulders(q, an)
            return B.hands_w(q, an, [0, 0, 0], (0, 0, 0), tr=[-gx, sr[1] - 0.04, z], poler=(-0.4, 0.5, 0.0), sides='R', near=near)
        return B.arms_c(q, an, (f, u, gx), pole, sides='R', near=near)
    p = B.pose2((0.0, 0.18, 0.76), 62, (0.2, -0.3), (-0.18, 0.35), pole=(0.3, -1, 0.0), load=arms, head=10, near=near)
    return p


MW_PROPS = [{'t': 'line', 'from': MW_PIVOT, 'to': {'at': 'handR', 'off': [-0.12, 0, 0]}, 'r': 0.025}, box(MW_PIVOT, [0.08, 0.08, 0.04], DARK),
            {'t': 'line', 'from': {'at': 'handR', 'off': [-0.17, 0, 0]}, 'to': {'at': 'handR', 'off': [-0.22, 0, 0]}, 'r': 0.2}]
mwa = meadows()
mv('m-row-meadows', {'A': mwa, 'B': meadows(-0.25, near=mwa)}, ROOT0, HG_CAM, extra={'equip': {'barbell': MW_PROPS}}, seq=SLOW,
   spec=('Seitlich am Ende einer Landmine-Stange stehen, die Stange verläuft quer vor dem Körper nach links; Schrittstellung (linker Fuß vorn), Oberkörper vorgebeugt; die rechte Hand greift das dicke Stangenende im Obergriff, linker Unterarm stützt auf dem Oberschenkel.',
         {'A': 'Rechter Arm gestreckt am Stangenende.', 'B': 'Stangenende seitlich hoch Richtung Hüfte gezogen, Ellbogen nach hinten oben.'},
         'Oberkörper bleibt ruhig; danach Seite wechseln.', STEH))
mpa = meadows(gx=0.26, z=0.34)
mv('m-row-landmine-perp', {'A': mpa, 'B': meadows(-0.02, f=0.14, pole=(-0.4, -0.1, 1), gx=0.36, near=mpa)}, ROOT0, HG_CAM,
   extra={'equip': {'barbell': MW_PROPS}}, seq=SLOW,
   spec=('Quer zur Landmine-Stange stehen, die Stange verläuft vor dem Körper von rechts nach links; Füße breit, Oberkörper vorgebeugt; die rechte Hand greift das Stangenende, linker Unterarm auf dem Oberschenkel.',
         {'A': 'Rechter Arm gestreckt.', 'B': 'Stangenende mit weit abgespreiztem Ellbogen zur Brust gerudert.'},
         'Oberkörper bleibt ruhig; danach Seite wechseln.', STEH))


# ---------- Brustgestützt ----------
import schulter as _S  # noqa: E402

INC_AN, INC_BODY = _S.INC_AN, _S.INC_PRONE
INC_PROPS = _S.INC_PRONE_BENCH
INC_BODEN = _S.INC_BODEN
INC_CAM = {'cam': [2.8, -1.9, 1.7], 'target': [0, 0.1, 0.65], 'lens': 40}


def inc(t, pole, hand=None):
    return B.arms_c(dict(INC_BODY), INC_AN, t, pole, hand=hand)


INC_HANG = (0.55, -0.08, 0.2)
mv('m-row-incline-db', {'A': inc(INC_HANG, (0, 0, 1)), 'B': inc((0.12, -0.38, 0.22), P_ROW)}, INC_AN, INC_CAM, hold='both', props=INC_PROPS,
   extra={'axis': 'y'}, seq=SLOW,
   spec=('Bäuchlings auf einer Schrägbank (etwa 30 bis 45 Grad), Brust am Polster, Füße am Boden; Kurzhanteln im Neutralgriff hängen mit gestreckten Armen.',
         {'A': 'Arme hängen gestreckt.', 'B': 'Hanteln zur Hüfte gerudert, Schulterblätter zusammen; kurz halten.'},
         'Brust bleibt am Polster.', INC_BODEN))
mv('m-row-incline-t', {'A': inc(INC_HANG, (0, 0, 1)), 'B': inc((0.0, -0.02, 0.4), (-0.6, 0, 1))}, INC_AN, INC_CAM, hold='both', props=INC_PROPS, seq=SLOW,
   spec=('Bäuchlings auf einer Schrägbank (etwa 30 Grad), Kurzhanteln im Obergriff hängen gestreckt, Ellbogen nach außen.',
         {'A': 'Arme hängen gestreckt.', 'B': 'Oberarme seitlich bis auf Höhe des Rückens gezogen, Unterarme hängen; Oberarme und Oberkörper bilden ein T; 1 s halten.'},
         'Brust bleibt am Polster.', INC_BODEN))
# Helms Row: stehend, Brust nur an der Schrägbank angelehnt
HELMS_AN = ['root', [0, 0.38, 0.95]]
HELMS = B.feet(tilt(merge(torso(0, head=-15), leg(0)), gx=50), HELMS_AN, (0.13, 0.75, 0.062), pole=(0.15, -1, 0), foot=[0.12, -1, -0.09])
HELMS_PROPS = _S.pad_under(HELMS, HELMS_AN, back=0.25)


def helms(t, pole):
    return B.arms_c(dict(HELMS), HELMS_AN, t, pole)


mv('m-row-helms', {'A': helms(INC_HANG, (0, 0, 1)), 'B': helms((0.12, -0.38, 0.22), P_ROW)}, HELMS_AN, INC_CAM, hold='both', props=HELMS_PROPS, seq=SLOW,
   spec=('Stehend hinter einer leicht schrägen Bank, Füße am Boden, die Brust nur an das Polster gelehnt; zwei Kurzhanteln hängen mit gestreckten Armen.',
         {'A': 'Arme hängen gestreckt.', 'B': 'Hanteln zur Hüfte gerudert, ohne Schwung aus dem Oberkörper.'},
         'Brust bleibt angelehnt; langsam absenken.', STEH))
# Bauchlage auf der hohen Flachbank
LIE_AN = ['root', [0, 0.25, 0.9]]
LIE_P = tilt(merge(torso(0, head=-10), leg(0, 0)), gx=90)
HIGH_BENCH = [box([0, 0.0, 0.8], [0.16, 0.6, 0.03], '#33405A')] + [box([0, y, 0.39], [0.05, 0.05, 0.39], DARK) for y in (-0.5, 0.5)]
FLAT_HANG = (0.62, 0.0, 0.22)


def lie(t, pole, hand=None):
    return B.arms_c(dict(LIE_P), LIE_AN, t, pole, hand=hand)


LIE_CAM = {'cam': [2.8, -1.8, 1.8], 'target': [0, 0.0, 0.75], 'lens': 40}
LIE_BODEN = 'Körper liegt flach auf der Bank, Arme frei; nichts sinkt in die Bank.'
mv('m-row-prone-bench', {'A': lie(FLAT_HANG, (0, 0, 1)), 'B': lie((0.08, -0.38, 0.24), P_ROW)}, LIE_AN, LIE_CAM, hold='both', props=HIGH_BENCH,
   ground='none', seq=SLOW,
   spec=('Bauchlage auf einer hohen Flachbank, Kurzhanteln hängen mit gestreckten Armen neben der Bank.',
         {'A': 'Arme hängen gestreckt.', 'B': 'Hanteln zur Hüfte gezogen, Schulterblätter zusammen.'},
         'Brust bleibt auf der Bank; langsam absenken.', LIE_BODEN))
mv('m-row-prone-bar', {'A': lie((0.62, 0.0, 0.3), (0, 0, 1)), 'B': lie((0.06, -0.25, 0.3), P_ROW)}, LIE_AN, LIE_CAM, hold='both', props=HIGH_BENCH,
   ground='none', seq=SLOW,
   spec=('Gebogene Stange liegt unter einer Flachbank; Bauchlage auf der Bank, Stange weiter als schulterbreit im Obergriff.',
         {'A': 'Arme hängen gestreckt unter der Bank.', 'B': 'Stange zur Brust bzw. zum Bauch gerudert, Ellbogen nah am Körper; 1 s halten.'},
         'Körper bleibt auf der Bank.', LIE_BODEN))
# T-Bar liegend: Brustpolster schräg, Füße auf der Stufe
TL_AN = ['root', [0, 0.4, 0.95]]
TL_P = B.feet(tilt(merge(torso(0, head=-15), leg(0)), gx=40), TL_AN, (0.13, 0.75, 0.25), pole=(0.15, -1, 0), foot=[0.12, -1, -0.09])
TL_PROPS = _S.pad_under(TL_P, TL_AN, back=0.2) + [box([0, 0.78, 0.1], [0.25, 0.2, 0.1], DARK)] + [
    {'t': 'line', 'from': {'at': 'hands', 'off': [0, 0, 0]}, 'to': [0, -1.1, 0.1], 'r': 0.025}, {'t': 'pullbar', 'len': 0.55}]
mv('m-row-tbar-lying', {'A': B.arms_c(dict(TL_P), TL_AN, (0.58, 0.05, 0.2), (0, 0, 1)), 'B': B.arms_c(dict(TL_P), TL_AN, (0.1, -0.3, 0.22), P_ROW)},
   TL_AN, INC_CAM, extra={'equip': {'barbell': TL_PROPS, 'machine': TL_PROPS}}, seq=SLOW,
   spec=('Bäuchlings auf dem Polster der T-Bar-Rudermaschine, obere Brust an der Oberkante des Polsters, Füße auf der Stufe; Griffe gefasst, Arme gestreckt.',
         {'A': 'Arme gestreckt vor dem Körper.', 'B': 'Gewicht hochgezogen, Oberarme nah am Körper; 1 s halten.'},
         'Körper hebt nie vom Polster ab.', 'Füße stehen auf der Stufe, Brust am Polster.'))
# Auf der Bank stehend
SB_TOP = 0.45
sba = bent(((0.15, 0.86 + SB_TOP), 55), lambda p, an, near=None: B.hands_w(p, an, [0.22, -0.3, SB_TOP + 0.04], (0.4, 0.5, 0.0), near=near),
           grip_x=0.22, x=0.12)
sba = B.hinge((0.15, 0.86 + SB_TOP), 55, grip_x=0.22, bar=(-0.3, SB_TOP + 0.04), foot_z=SB_TOP + 0.062, head=-5)
sbb = B.hinge((0.15, 0.86 + SB_TOP), 55, grip_x=0.22, load=pull_to(-0.36, 0.22), foot_z=SB_TOP + 0.062, head=-5, near=sba)
mv('m-row-bench-stand', {'A': sba, 'B': sbb}, ROOT0, {'cam': [2.9, -2.2, 2.0], 'target': [0, -0.1, 1.0], 'lens': 40}, hold='both',
   props=[box([0, 0.0, SB_TOP / 2], [0.16, 0.6, SB_TOP / 2], '#33405A')], seq=SLOW,
   spec=('Beladene Langhantel liegt quer am Ende einer Bank; hinter der Stange auf der Bank stehen, mittlerer Obergriff, Hüfte nach hinten, Brust hoch, Rücken neutral.',
         {'A': 'Arme gestreckt, Stange liegt auf der Bank.', 'B': 'Stange zum Oberkörper gerudert, Schulterblätter zusammen.'},
         'Kontrolliert ohne Reißen; jede Wiederholung ganz nach unten.', 'Beide Füße stehen flach auf der Bank.'))


# ---------- Rudern mit Körpergewicht (Fersen am Boden, Körper gestreckt) ----------
import math  # noqa: E402


def _mid(H, a, b, i=0):
    return [(H[a][i][k] + H[b][i][k]) / 2 for k in range(3)]


def supine_line(ang, heel, legs=None, head=-5):
    """Gestreckter Körper in Rückenlage, ang Grad zum Boden, Kopf Richtung +y; Sprunggelenke bei heel=(y, z).
    Gibt (Pose mit Verschiebung, Schulter-Mitte) für Anker ROOT0."""
    p = tilt(merge(torso(0, head=head), legs or leg(0, 0, foot=0)), gx=-(90 - ang))
    H = fk(p, ROOT0)
    A = [(H['shinL'][1][k] + H['shinR'][1][k]) / 2 for k in range(3)]
    d = [0.0, heel[0] - A[1], heel[1] - A[2]]
    S = [(H['upperarmL'][0][k] + H['upperarmR'][0][k]) / 2 + d[k] for k in range(3)]
    return dict(p, dx=d[0], dy=d[1], dz=d[2]), S


def body_len():
    p, S = supine_line(0, (0.0, 0.0))
    return math.hypot(S[1], S[2])


BL = body_len()


def inv_pose(bar, heel_y, dist, gx=0.27, pole=(0.3, 1, -0.2), hand=(0, 0, 1), below=True, head=-5, legs=None, heel_z=0.08):
    """Winkel so wählen, dass die Schultern dist vom Griff (bar = (y, z)) entfernt sind; Hände an den Griff."""
    best = None
    for k in range(0, 800):
        ang = k * 0.1
        y = heel_y + BL * math.cos(math.radians(ang))
        z = heel_z + BL * math.sin(math.radians(ang))
        e = abs(math.hypot(y - bar[0], z - bar[1]) - dist) + (5 if y > bar[0] + 0.1 else 0) + (5 if below and z > bar[1] - 0.08 else 0)
        if best is None or e < best[0]:
            best = (e, ang)
    p, S = supine_line(best[1], (heel_y, heel_z), legs=legs, head=head)
    an = ROOT0
    return B.hands_w(p, an, [gx, bar[0], bar[1]], pole, hand=list(hand))


IR_CAM = {'cam': [3.1, -0.8, 1.6], 'target': [0, 0.3, 0.6], 'lens': 38}
IR_BAR = (0.45, 0.95)
IR_HEEL = -0.75
RACK_BAR = [{'t': 'line', 'from': [0.65, IR_BAR[0], IR_BAR[1] - 0.05], 'to': [-0.65, IR_BAR[0], IR_BAR[1] - 0.05], 'r': 0.016}] + [
    box([sx * 0.65, IR_BAR[0], 1.0], [0.04, 0.04, 1.0], DARK) for sx in (-1, 1)]
IR_BODEN = 'Nur die Fersen berühren den Boden; der Körper bleibt eine gerade Linie und sinkt nicht ein.'
ira = inv_pose(IR_BAR, IR_HEEL, 0.62)
irb = inv_pose(IR_BAR, IR_HEEL, 0.2, pole=(0.6, 0.6, -0.4))
mv('m-inverted-row', {'A': ira, 'B': irb}, ROOT0, IR_CAM, props=RACK_BAR, ground='clamp', seq=SLOW,
   spec=('Stange im Rack auf Hüfthöhe; darunter liegen, Stange etwas weiter als schulterbreit mit gestreckten Armen gefasst, Körper gerade, Fersen am Boden.',
         {'A': 'Arme gestreckt, Körper eine Linie.', 'B': 'Brust an die Stange gezogen, Schulterblätter zusammen.'},
         'Körper bleibt eine gerade Linie; kontrolliert absenken.', IR_BODEN))
HR_BAR = (0.3, 1.25)
hra = inv_pose(HR_BAR, -1.0, 0.62, gx=0.33)
hrb = inv_pose(HR_BAR, -1.0, 0.16, gx=0.33, pole=(1, 0.3, 0.2))
HR_PROPS = [{'t': 'line', 'from': [0.65, HR_BAR[0], HR_BAR[1] - 0.05], 'to': [-0.65, HR_BAR[0], HR_BAR[1] - 0.05], 'r': 0.016}] + [
    box([sx * 0.65, HR_BAR[0], 1.1], [0.04, 0.04, 1.1], DARK) for sx in (-1, 1)]
mv('m-inverted-row-high', {'A': hra, 'B': hrb}, ROOT0, IR_CAM, props=HR_PROPS, seq=SLOW,
   spec=('Stange etwa auf Brusthöhe; darunter schräg nach hinten hängen, Körper gestreckt, Fersen am Boden, Obergriff.',
         {'A': 'Arme gestreckt, Körper schräg.', 'B': 'Brust zur Stange gezogen, Ellbogen weit nach außen, Stange auf Höhe des Halses.'},
         'Körper bleibt eine Linie.', IR_BODEN))
LB_BAR = (0.35, 0.78)
lba = inv_pose(LB_BAR, -1.05, 0.62, gx=0.4)
lbb = inv_pose(LB_BAR, -1.05, 0.18, gx=0.4, pole=(0.8, 0.6, -0.3))
LB_PROPS = [{'t': 'line', 'from': [0.65, LB_BAR[0], LB_BAR[1] - 0.05], 'to': [-0.65, LB_BAR[0], LB_BAR[1] - 0.05], 'r': 0.016}] + [
    box([sx * 0.65, LB_BAR[0], 0.8], [0.04, 0.04, 0.8], DARK) for sx in (-1, 1)]
mv('m-inverted-pulldown', {'A': lba, 'B': lbb}, ROOT0, IR_CAM, props=LB_PROPS, seq=SLOW,
   spec=('Rückenlage unter einer tief eingestellten Stange, Stange über der Brust mit weitem Obergriff, Körper gestreckt, Fersen am Boden.',
         {'A': 'Arme gestreckt.', 'B': 'Brust zur Stange gezogen, Ellbogen nach außen und unten.'},
         'Körper bleibt gestreckt; langsam absenken.', IR_BODEN))
# Ringe bzw. Schlingen: Griffe hängen an Seilen von oben
STRAP_TOP = [0, 0.55, 2.6]


def straps(top=STRAP_TOP, handles=True):
    out = [{'t': 'line', 'from': [top[0] + sx * 0.1, top[1], top[2]], 'to': 'hand' + s, 'r': 0.012} for s, sx in (('L', 1), ('R', -1))]
    if handles:
        out += [{'t': 'handle', 'hand': 'L'}, {'t': 'handle', 'hand': 'R'}]
    return out


RR_BAR = (0.4, 0.95)
rra = inv_pose(RR_BAR, -0.95, 0.62, gx=0.2, hand=(0, 0.3, 1))
rrb = inv_pose(RR_BAR, -0.95, 0.2, gx=0.2, pole=(0.6, 0.6, -0.4), hand=(0, 0.3, 1))
RR_TXT = {'A': 'Arme gestreckt, Körper eine gerade Linie schräg nach hinten.', 'B': 'Brust zu den Griffen gezogen, Ellbogen nah am Körper, Schulterblätter zusammen; kurz halten.'}
mv('m-ring-row', {'A': rra, 'B': rrb}, ROOT0, IR_CAM, props=RINGS[:0] + straps(handles=False) + [
    {'t': 'handle', 'hand': 'L', 'axis': 'y'}, {'t': 'handle', 'hand': 'R', 'axis': 'y'}], seq=SLOW,
   spec=('Ringe hängen etwa auf Hüfthöhe; Ringe gefasst, Füße vorn, Körper gestreckt schräg nach hinten, Arme gestreckt.', RR_TXT,
         'Körper bleibt eine Linie; langsam zurück.', IR_BODEN))
TR_BAR = (0.45, 1.05)
tra = inv_pose(TR_BAR, -0.55, 0.62, gx=0.2, hand=(0, 0.3, 1), below=False)
trb = inv_pose(TR_BAR, -0.55, 0.2, gx=0.2, pole=(0.6, 0.6, -0.4), hand=(0, 0.3, 1), below=False)
mv('m-suspension-row', {'A': tra, 'B': trb}, ROOT0, IR_CAM, props=straps(), seq=SLOW,
   spec=('Griffe des Schlingentrainers (bzw. Seile) gefasst, Füße vorn, Körper gestreckt schräg nach hinten, Kopf und Brust hoch, Arme gestreckt.',
         RR_TXT, 'Körper bleibt eine Linie; langsam zurück.', IR_BODEN))


# ---------- Überzüge ----------
XB_BENCH = [box([0, 0.12, 0.2], [0.6, 0.16, 0.2], '#33405A')]
XB_CAM = {'cam': [2.8, -1.6, 1.5], 'target': [0, -0.1, 0.55], 'lens': 40}


def across(arms):
    """Quer auf der Flachbank: nur der obere Rücken liegt auf, Hüfte etwas tiefer, Füße am Boden."""
    return B.pose2((0.0, -0.4, 0.34), -76, (0.18, -0.82), (-0.18, -0.82), pole=(0.2, -0.3, 1), foot=[0.1, -1, -0.09], footr=[-0.1, -1, -0.09],
                   load=arms, head=-90)


XB_BODEN = 'Oberer Rücken liegt quer auf der Bank, Füße flach am Boden; nichts sinkt ein.'
PO_RUHIG = 'Hüfte bleibt tief, nur die Schultern bewegen sich; Ellbogenwinkel bleibt gleich.'
pa_ = across(armsf((0.58, 0.04, 0.05), (0.2, 1, 0.6), hand=(0, 1, 0)))
pb_ = across(armsf((0.18, 0.56, 0.05), (1, 0.5, 0.6), hand=(-0.3, 1, 0)))
mv('m-pullover-db', {'A': pa_, 'B': pb_}, ROOT0, XB_CAM, hold='both', props=XB_BENCH, extra={'axis': 'z'}, seq=SLOW,
   spec=('Quer über einer Flachbank liegen, nur die oberen Schultern liegen auf, Füße am Boden, Hüfte etwas tiefer; eine Kurzhantel mit beiden Händen über der Brust, Arme leicht gebeugt.',
         {'A': 'Hantel über der Brust.', 'B': 'Hantel im Bogen hinter den Kopf gesenkt, bis die Oberarme etwa neben dem Kopf sind.'},
         PO_RUHIG + ' Zurück über die Brust.', XB_BODEN))
sa_ = across(armsf((0.6, 0.1, 0.05), (0.2, 1, 0.6), hand=(1, 0.2, 0)))
sb_ = across(armsf((0.12, 0.6, 0.05), (1, 0.2, 0.6), hand=(-0.3, 1, 0)))
mv('m-pullover-db-straight', {'A': sa_, 'B': sb_}, ROOT0, XB_CAM, hold='both', props=XB_BENCH, extra={'axis': 'z'}, seq=SLOW,
   spec=('Kurzhantel steht auf der Bank, quer auf die Bank legen (nur Schultern liegen auf), Hantel mit beiden Händen an der oberen Scheibe gefasst und gestreckt über die Brust gehoben.',
         {'A': 'Gestreckte Arme senkrecht über der Brust.', 'B': 'Mit gestreckten Armen im Bogen hinter den Kopf gesenkt, bis eine Dehnung in der Brust spürbar ist.'},
         'Arme bleiben gestreckt; Hüfte bleibt tief.', XB_BODEN))
ba_ = across(armsf((0.45, 0.02, 0.05), (0.3, 1, 0.6), hand=(0, 1, 0)))
bb_ = across(armsf((0.08, 0.45, 0.05), (1, 0.8, 0.6), hand=(-0.3, 1, 0)))
mv('m-pullover-db-bent', {'A': ba_, 'B': bb_}, ROOT0, XB_CAM, hold='both', props=XB_BENCH, extra={'axis': 'z'}, seq=SLOW,
   spec=('Kurzhantel steht auf der Bank, quer auf die Bank legen (nur Schultern liegen auf), Hantel mit beiden Händen gefasst, Arme deutlich gebeugt über der Brust.',
         {'A': 'Hantel über der Brust, Ellbogen gebeugt.', 'B': 'Hantel mit gleich gebeugten Armen im Bogen hinter den Kopf gesenkt.'},
         PO_RUHIG, XB_BODEN))
# Längs auf der Flachbank mit Langhantel
LYI_AN = ['root', [0, 0.2, 0.52]]
LYI = merge(torso(-90, head=-90), leg(80, -8, spread=12))
FB_BENCH = [B.box([0, 0.5, 0.21], [0.15, 0.55, 0.21], '#33405A')]
LYI_CAM = {'cam': [2.7, -1.6, 1.6], 'target': [0, 0.2, 0.6], 'lens': 40}


def lyi(t, pole, hand=(0, 1, 0)):
    return B.arms_c(dict(LYI), LYI_AN, t, pole, hand=hand)


LB_BODEN = 'Rücken liegt auf der Bank, Füße flach am Boden; nichts sinkt ein.'
mv('m-pullover-bar-bent', {'A': lyi((0.42, 0.05, 0.2), (0.3, 1, 0.6)), 'B': lyi((0.06, 0.45, 0.2), (1, 0.8, 0.6), hand=(-0.3, 1, 0))},
   LYI_AN, LYI_CAM, hold='both', props=FB_BENCH, ground='none', seq=SLOW,
   spec=('Rückenlage auf einer Flachbank, Langhantel schulterbreit, Stange über der Brust mit gebeugten Armen.',
         {'A': 'Stange über der Brust, Ellbogen gebeugt.', 'B': 'Stange mit gleich gebeugten Armen im Bogen hinter den Kopf gesenkt, bis eine Dehnung spürbar ist.'},
         'Ellbogenwinkel bleibt gleich, Rücken bleibt auf der Bank.', LB_BODEN))
mv('m-front-raise-pullover', {'A': lyi((0.22, -0.52, 0.18), (0, -0.3, 1), hand=(0, -1, 0)), 'B': lyi((0.6, 0.0, 0.18), (0, 0, 1), hand=(1, 0, 0)),
                              'C': lyi((0.12, 0.6, 0.18), (1, 0, 0.6), hand=(-0.3, 1, 0))},
   LYI_AN, LYI_CAM, hold='both', props=FB_BENCH, ground='none',
   seq=[['A', 'B', 18], ['B', 'C', 20], ['C', 'C', 4], ['C', 'B', 18], ['B', 'A', 18], ['A', 'A', 4]],
   spec=('Rückenlage auf einer Flachbank, Langhantel im Obergriff etwa 40 cm breit, Stange liegt auf den Oberschenkeln, Arme gestreckt mit leichter Beugung.',
         {'A': 'Stange auf den Oberschenkeln.', 'B': 'Stange mit fast gestreckten Armen über die Brust gehoben (Frontheben).',
          'C': 'Weiter im Bogen hinter den Kopf geführt (Überzug).'},
         'Arme bleiben fast gestreckt; denselben Weg zurück.', LB_BODEN))
DEC_AN = ['root', [0, 0.1, 0.72]]
DEC = merge(torso(-108, head=-108), leg(30, -60, spread=10))
DEC_BENCH = [box([0, 0.35, 0.5], [0.15, 0.6, 0.03], '#33405A', rot=-18), box([0, 0.3, 0.25], [0.05, 0.05, 0.25], DARK),
             pad([0, -0.55, 0.42], [0.2, 0.05, 0.05])]


def dec(t, pole, hand=(0, 1, 0)):
    return B.arms_c(dict(DEC), DEC_AN, t, pole, hand=hand)


mv('m-pullover-decline', {'A': dec((0.12, 0.6, 0.38), (0.6, 0.2, 1), hand=(-0.3, 1, 0)), 'B': dec((0.58, 0.05, 0.38), (0.2, 0.2, 1), hand=(0, 1, 0))},
   DEC_AN, LYI_CAM, hold='both', props=DEC_BENCH, ground='none', seq=SLOW,
   spec=('Rückenlage auf der Negativbank, Beine eingehakt; Langhantel weit im Obergriff hinter dem Kopf gefasst, Arme fast gestreckt.',
         {'A': 'Stange hinter dem Kopf, Arme fast gestreckt.', 'B': 'Stange mit fast gestreckten Armen im Bogen über die Brust gezogen.'},
         'Arme bleiben fast gestreckt; langsam zurück hinter den Kopf.', 'Rücken liegt auf der Negativbank, Beine eingehakt; nichts sinkt ein.'))
# Überzugmaschine: Ellbogen an den Polstern über dem Kopf, im Bogen nach vorn unten
PM_FEET = MR_FEET
pma = seated(-6, armsf((0.0, 0.34, 0.2), (0.2, 1, 0.5), hand=(0, 0, 1)), feet=PM_FEET)
pmb = seated(-6, armsf((0.42, -0.2, 0.2), (1, -0.6, 0.4), hand=(0, 1, 0)), feet=PM_FEET)
PM_PROPS = [B.seat(y=0.12, top=0.45), pad([0, 0.3, 0.95], [0.2, 0.05, 0.42])] + [
    {'t': 'line', 'from': {'at': 'upperarm' + s, 'off': [sx * 0.05, 0, 0]}, 'to': {'at': 'upperarm' + s, 'off': [sx * 0.05, 0.08, 0]}, 'r': 0.06}
    for s, sx in (('L', 1), ('R', -1))] + [{'t': 'line', 'from': {'at': 'upperarmL', 'off': [0.1, 0, 0]}, 'to': {'at': 'upperarmR', 'off': [-0.1, 0, 0]}, 'r': 0.02}]
mv('m-pullover-machine', {'A': pma, 'B': pmb}, ROOT0, {'cam': [2.7, -2.2, 1.6], 'target': [0, 0, 1.05], 'lens': 40},
   extra={'equip': {'machine': PM_PROPS}}, seq=SLOW,
   spec=('In der Überzugmaschine sitzen, Rücken am Polster, Ellbogen an den Polstern über dem Kopf.',
         {'A': 'Ellbogen über dem Kopf.', 'B': 'Ellbogen im Bogen nach vorn unten bis vor den Bauch gedrückt.'},
         'Rücken bleibt am Polster; langsam zurück über den Kopf.', SITZ))


# ---------- Rudern kopfüber mit Beinen über der Stange ----------
BMR_A = lever(0.5, 0.35, gx=0.33, rot=-150, legs=leg(135, 60), pole=(0.5, 0, 1), hand=(0.3, 1, 0), head=-10)
BMR_B = lever(0.2, 0.0, gx=0.33, rot=-150, legs=leg(135, 60), pole=(-0.4, -0.6, 1), hand=(0.3, 1, 0), head=-10)
hang_mv('m-row-inverted-hang', {'A': BMR_A, 'B': BMR_B},
        'An der Klimmzugstange mittel bis weit im Obergriff hängen; Knie zur Brust ziehen, nach hinten lehnen und die Beine über die Stange bringen (kopfüber, Rücken zum Boden).',
        {'A': 'Arme gestreckt, Körper kopfüber gehockt, Beine über der Stange.', 'B': 'Ellbogen gebeugt, Schulterblätter zurück, Körper hochgezogen, bis die Beine die Stange berühren; kurz halten.'},
        'Hockhaltung bleibt; langsam zurück.', cam=LCAM, seq=SLOW)


# ---------- Nacken (stehend) ----------
import mobilitaet as _MO  # noqa: E402

NT, NDOWN, NFACE, NSTAND, NSIDE = _MO.T, _MO.DOWN, _MO.FACE, _MO.STAND, _MO.SIDE
NFUSS = _MO.FUSS
NK = {'R': merge(NT(0, neck=[0, -12, 0], head=[0, -34, 0]), NDOWN), 'L': merge(NT(0, neck=[0, 12, 0], head=[0, 34, 0]), NDOWN),
      'K': merge(NT(0, neck=-14, head=-34), NDOWN), 'F': merge(NT(0, neck=24, head=46), NDOWN), 'A': NDOWN}
NC = {'cam': [1.8, -3.4, 1.4], 'target': [0, 0, 1.3], 'lens': 60}
STEP = 14
M['m-neck-circles-cw'] = merge(NC, NSTAND, {'poses': NK, 'seq': [['A', 'R', 10], ['R', 'K', STEP], ['K', 'L', STEP], ['L', 'F', STEP], ['F', 'R', STEP],
                                                                  ['R', 'K', STEP], ['K', 'L', STEP], ['L', 'F', STEP], ['F', 'A', 10]]})
sp('m-neck-circles-cw', 'Aufrecht stehen, Schultern locker, Arme hängen.',
   {'A': 'Kopf gerade.', 'R': 'Kopf zur rechten Schulter geneigt.', 'K': 'Kopf nach hinten geneigt.', 'L': 'Kopf zur linken Schulter geneigt.',
    'F': 'Kinn zur Brust.'}, 'Langsame, ruhige Kreise im Uhrzeigersinn; Schultern bleiben unten.', NFUSS)
M['m-neck-circles-ccw'] = merge(NC, NSTAND, {'poses': NK, 'seq': [['A', 'L', 10], ['L', 'K', STEP], ['K', 'R', STEP], ['R', 'F', STEP], ['F', 'L', STEP],
                                                                   ['L', 'K', STEP], ['K', 'R', STEP], ['R', 'F', STEP], ['F', 'A', 10]]})
sp('m-neck-circles-ccw', 'Aufrecht stehen, Schultern locker, Arme hängen.', SPEC['m-neck-circles-cw']['pose'],
   'Langsame, ruhige Kreise gegen den Uhrzeigersinn: links, hinten, rechts, Kinn zur Brust; Schultern bleiben unten.', NFUSS)
NH = {'A': merge(NT(0, neck=20, head=40), NDOWN), 'R': merge(NT(0, neck=[10, -14, 0], head=[18, -34, 0]), NDOWN),
      'L': merge(NT(0, neck=[10, 14, 0], head=[18, 34, 0]), NDOWN), 'F': merge(NT(0, neck=24, head=46), NDOWN)}
M['m-neck-half-circles'] = merge(NC, NSTAND, {'poses': NH, 'seq': [['A', 'R', 14], ['R', 'F', 16], ['F', 'L', 16], ['L', 'F', 16], ['F', 'R', 16],
                                                                    ['R', 'F', 16], ['F', 'A', 10]]})
sp('m-neck-half-circles', 'Aufrecht stehen, Kinn zur Brust, Arme hängen.',
   {'A': 'Kinn zur Brust.', 'R': 'Kopf zur rechten Schulter gerollt.', 'F': 'Kinn über die Brust (Mitte).', 'L': 'Kopf zur linken Schulter gerollt.'},
   'Kopf nie nach hinten legen; Schultern bleiben locker.', NFUSS)
M['m-chin-tuck'] = merge(NSIDE, NSTAND, {'target': [0, 0, 1.35], 'lens': 70,
                                         'poses': {'A': NDOWN, 'B': merge(NT(0, neck=-12, head=10), NDOWN, {'dy': 0.0})},
                                         'seq': [['A', 'B', 18], ['B', 'B', 60], ['B', 'A', 18], ['A', 'A', 8]]})
sp('m-chin-tuck', 'Aufrecht stehen, Blick geradeaus, Schultern locker.',
   {'A': 'Kopf in Ruhe.', 'B': 'Kinn waagrecht nach hinten geschoben (Doppelkinn), ohne den Kopf zu neigen; einige Sekunden gehalten.'},
   'Blick bleibt waagrecht, Schultern bewegen sich nicht.', NFUSS)
M['m-head-tilts'] = merge(_MO.FACE, NSTAND, {'poses': {'A': NDOWN, 'R': NK['R'], 'L': NK['L']},
                                            'seq': [['A', 'R', 16], ['R', 'R', 30], ['R', 'A', 14], ['A', 'L', 16], ['L', 'L', 30], ['L', 'A', 14]]})
sp('m-head-tilts', 'Aufrecht stehen, Schultern locker, Arme hängen.',
   {'A': 'Kopf gerade.', 'R': 'Kopf langsam zur rechten Schulter geneigt; kurz gehalten.', 'L': 'Kopf zur linken Schulter geneigt; kurz gehalten.'},
   'Schultern bleiben unten.', NFUSS)

# ---------- Bauchlage am Boden ----------
PF, PF_AN, PF_BODEN = _S.PRONE_FLOOR, _S.PF_AN, _S.PF_BODEN
PF_LIFT = tilt(merge(torso(0, head=-12, chest=-14), leg(-9, -9, 70)), gx=90)
FLV = {'cam': [2.8, -1.9, 1.3], 'target': [0, 0.2, 0.3], 'lens': 42}
T_DOWN = (0.10, 0.0, 0.72)
T_UP = (-0.06, 0.03, 0.72)
PF_OPEN = tilt(merge(torso(0, head=-12, chest=-14), leg(-9, -9, 70, spread=-16)), gx=90)
mv('m-skydiver-t', {'A': _S.arms(PF, PF_AN, T_DOWN, (0.2, 0.5, 1), hand=(0, 0, 1)), 'B': _S.arms(PF_LIFT, PF_AN, T_UP, (0.2, 0.5, 1), hand=(0, 0, 1)),
                    'O': _S.arms(PF_OPEN, PF_AN, T_UP, (0.2, 0.5, 1), hand=(0, 0, 1))},
   PF_AN, FLV, ground='floor', seq=[['A', 'B', 16], ['B', 'O', 9], ['O', 'B', 9], ['B', 'O', 9], ['O', 'B', 9], ['B', 'O', 9], ['O', 'B', 9], ['B', 'A', 18], ['A', 'A', 4]],
   spec=('Bauchlage, Arme seitlich in T-Haltung, Daumen nach oben.',
         {'A': 'Flach am Boden, Arme seitlich.', 'B': 'Brust, Arme und Beine gleichzeitig wenige Zentimeter gehoben, Schulterblätter zusammen, Blick zum Boden.',
          'O': 'In der gehaltenen Stellung die Beine geöffnet; danach wieder geschlossen, mehrmals im Wechsel.'},
         'Brust und Arme bleiben während des Öffnens und Schließens oben; danach langsam ablegen.', 'Bauch und Becken bleiben am Boden.'))
TW_A = (0.12, 0.55, 0.26)
TW_B = (-0.06, -0.16, 0.3)
TOWEL2 = [{'t': 'line', 'from': 'handL', 'to': 'handR', 'r': 0.02, 'band': True}]
mv('m-towel-superman', {'A': _S.arms(PF_LIFT, PF_AN, TW_A, (0.2, 0.2, 1), hand=(0, 1, 0)), 'B': _S.arms(PF_LIFT, PF_AN, TW_B, (-0.3, -1, 0.6), hand=(0, 1, 0))},
   PF_AN, FLV, ground='floor', props=TOWEL2, seq=SLOW,
   spec=('Bauchlage, ein Handtuch mit beiden Händen gespannt, Arme gestreckt über dem Kopf; Brust und Arme leicht vom Boden gehoben.',
         {'A': 'Arme gestreckt nach vorn, Handtuch gespannt.', 'B': 'Ellbogen gebeugt und nach hinten zum Körper gezogen, das gespannte Handtuch kommt Richtung Bauch.'},
         'Brust bleibt leicht angehoben, das Handtuch bleibt gespannt; wieder nach vorn strecken.', 'Becken und Beine liegen am Boden.'))

# Open Book im halben Kniestand seitlich zur Wand: rechtes (inneres) Knie am Boden, linker Fuß vorn, Arme nach vorn;
# der äußere linke Arm öffnet im Bogen nach hinten, der Oberkörper dreht mit
OB_WALL = [box([-0.55, -0.1, 0.9], [0.03, 0.7, 0.9], '#1E2433')]


def ob(tw, left, head=None):
    p, an = B.body((0.0, 0.02, 0.56), 0, head=-6 if head is None else head, twist=tw)
    p = B.feet(p, an, l=(0.14, -0.5, 0.062), r=(-0.12, 0.42, 0.11), pole=(0.1, -1, 0.1), poler=(0, -0.3, -1),
               foot=[0.1, -1, -0.09], footr=[0, 1, -0.55])
    p = B.hands_w(p, an, [0, 0, 0], (0, 0, 0), tr=[-0.12, -0.6, 1.32], poler=(-0.3, 0, -1), sides='R', handr=[0, -1, 0])
    p = left(p, an)
    return dict(p, **B._shift(an))


_ob_fwd = lambda p, an: B.hands_w(p, an, [0.12, -0.6, 1.32], (0.3, 0, -1), sides='L', hand=[0, -1, 0])
_ob_up = lambda p, an: B.hands_w(p, an, [0.3, -0.25, 1.95], (0.3, 0, -1), sides='L', hand=[0, 0, 1])
_ob_back = lambda p, an: B.hands_w(p, an, [0.45, 0.55, 1.35], (0, 0.3, -1), sides='L', hand=[0, 1, 0])
OB_CAM = {'cam': [2.6, -2.6, 1.6], 'target': [0, -0.05, 0.85], 'lens': 40}
mv('m-open-book', {'A': ob(0, _ob_fwd), 'V': ob(30, _ob_up, head=-10), 'B': ob(55, _ob_back, head=-12)}, ROOT0, OB_CAM, ground='floor',
   props=OB_WALL, seq=[['A', 'B', 30, ['V']], ['B', 'B', 20], ['B', 'A', 30, ['V']], ['A', 'A', 6]],
   spec=('Halber Kniestand seitlich zur Wand (Wand rechts): das innere, rechte Knie am Boden, das äußere, linke Bein vorn aufgestellt; beide Arme gestreckt nach vorn auf Schulterhöhe.',
         {'A': 'Beide Arme nach vorn.', 'V': 'Äußerer, linker Arm im weiten Bogen nach oben geöffnet, Blick folgt der Hand.',
          'B': 'Linker Arm weit nach hinten geöffnet, der obere Rücken dreht mit; danach wieder schließen.'},
         'Becken und Beine bleiben ruhig, der rechte Arm bleibt vorn; danach Seite wechseln.', 'Rechtes Knie und linker Fuß am Boden; nichts sinkt ein.'))

# ---------- Rotationsmaschine (Bauch-Twist) ----------
RT_CAM = {'cam': [2.4, -2.6, 1.9], 'target': [0, -0.05, 0.85], 'lens': 40}
RT_PROPS = [B.seat(y=0.12, top=0.45), box([0, -0.42, 0.3], [0.07, 0.07, 0.3], DARK),
            pad([0, -0.32, 0.55], [0.2, 0.05, 0.06]),
            {'t': 'handle', 'hand': 'L', 'axis': 'z'}, {'t': 'handle', 'hand': 'R', 'axis': 'z'}]


def _rt(tw):
    def load(p, an, near=None):
        return armsf((0.36, -0.1, 0.1), (0.2, -0.3, 1), hand=(0, 0, 1))(merge(p, side('clav', [0, 0, tw])), an, near)
    return B.pose2(SEAT_HIP, 0, MR_FEET['l'], MR_FEET['r'], pole=MR_FEET['pole'], foot=MR_FEET['foot'], footr=MR_FEET['footr'],
                   load=load, head=-6, twist=tw)


mv('m-rotary-torso', {'A': _rt(0), 'B': _rt(-45)}, ROOT0, RT_CAM, props=RT_PROPS, seq=SLOW, extra={'equip': {'machine': RT_PROPS}},
   spec=('Aufrecht in der Rotationsmaschine sitzen, Knie unter dem Polster fixiert, Füße flach, Brust am Polster, Hände an den Griffen vor der Brust.',
         {'A': 'Oberkörper zur Mitte ausgerichtet.', 'B': 'Oberkörper gegen den Widerstand langsam zur rechten Seite gedreht (etwa 45 Grad), Arme bewegen sich mit dem Oberkörper.'},
         'Becken und Beine bleiben fest, gedreht wird nur der Oberkörper; langsam zur Mitte zurück. Danach Maschine auf die andere Seite stellen.', SITZ))

# ---------- Hüftheben an der Multipresse ----------
SH_CAM = {'cam': [2.8, -2.2, 1.7], 'target': [0, -0.1, 0.85], 'lens': 40}
SH_BAR_Y = -0.18


def _sh(hip, lean, az):
    p, an = B.body(hip, lean, head=-90)
    p = B.feet(p, an, (0.13, SH_BAR_Y, az), pole=(0, -1, 0.4), foot=[0, -0.2, 1])
    p = B.hands_w(p, an, [0.24, 0.12, 0.47], (1, 0, 0.3), hand=[0, -1, 0])
    return dict(p, **B._shift(an))


SH_PROPS = [bench(y0=-0.15, y1=1.1, top=0.45),
            box([0.72, SH_BAR_Y, 1.1], [0.03, 0.03, 1.1], DARK), box([-0.72, SH_BAR_Y, 1.1], [0.03, 0.03, 1.1], DARK),
            {'t': 'line', 'from': {'at': 'footL', 'off': [0.6, 0, 0]}, 'to': {'at': 'footR', 'off': [-0.6, 0, 0]}, 'r': 0.016},
            {'t': 'plate', 'at': 'footL', 'off': [0.5, 0, 0]}, {'t': 'plate', 'at': 'footR', 'off': [-0.5, 0, 0]}]
mv('m-smith-hip-raise', {'A': _sh((0.05, 0.56), -90, 1.32), 'B': _sh((0.0, 0.68), -112, 1.47)}, ROOT0, SH_CAM, props=SH_PROPS, ground='none',
   seq=SLOW, extra={'equip': {'machine': SH_PROPS, 'smith_machine': SH_PROPS}},
   spec=('Rückenlage auf der Flachbank in der Multipresse, Beine fast senkrecht nach oben gestreckt, Fußsohlen gegen die entriegelte Stange, Knie leicht gebeugt; Hände fassen die Bank seitlich.',
         {'A': 'Becken liegt auf der Bank, die Stange ruht auf den Fußsohlen.', 'B': 'Becken eingerollt und von der Bank gehoben, die Füße schieben die Stange einige Zentimeter senkrecht nach oben; kurz halten.'},
         'Knie bleiben leicht gebeugt, der obere Rücken bleibt auf der Bank; Becken langsam ablegen.', 'Oberer Rücken und Kopf liegen auf der Bank; nichts sinkt ein.'))

# ---------- Trizepsstrecken an der Maschine (Oberarme auf dem Polster) ----------
import arme as _AR
_pr = _AR.M['m-curl-preacher']
M['m-tri-ext-machine'] = merge(_pr, {'poses': {'A': _pr['poses']['B'], 'B': _pr['poses']['A']}})
sp('m-tri-ext-machine', 'Aufrecht an der Trizepsmaschine sitzen, die Rückseite der Oberarme liegt schräg auf dem Polster, Hände fassen die Griffe bei gebeugten Ellbogen.',
   {'A': 'Ellbogen stark gebeugt, Hände nahe den Schultern.', 'B': 'Arme gegen den Widerstand gestreckt; kurz halten.'},
   'Oberarme bleiben auf dem Polster, nur die Unterarme bewegen sich; langsam zurück, ohne das Gewicht abzulegen.', SITZ)

# ---------- Überzug am Kabelzug auf der Schrägbank ----------
_ci = lambda t, near=None: _S.arms(_S.INC_PROT, _S.SEAT_AN, t, (0.2, -0.3, 1), hand=(0, 0, 1), near=near)
_cia = _ci((0.42, -0.62, 0.2))
_civ = _ci((0.62, 0.15, 0.2), near=_cia)
_cib = _ci((0.12, 0.66, 0.2), near=_civ)
CI_PROPS = _S.INC45_PROPS + [box([0, 1.25, 1.1], [0.2, 0.1, 1.1], DARK), {'t': 'line', 'from': [0, 1.18, 2.1], 'to': 'hands'}]
mv('m-cable-pullover-incline', {'A': _cia, 'V': _civ, 'B': _cib}, _S.SEAT_AN, {'cam': [2.9, -1.6, 1.6], 'target': [0, 0.15, 1.0], 'lens': 40},
   hold='both', props=CI_PROPS, ground='none', seq=[['A', 'B', 26, ['V']], ['B', 'B', 6], ['B', 'A', 26, ['V']], ['A', 'A', 8]],
   spec=('Auf der Schrägbank sitzen, Rücken am Polster, mit dem Rücken zu einem hohen Kabelzug; gerade Stange im schulterbreiten Obergriff, Arme gestreckt nach vorn, die Stange etwa 5 cm über den Oberschenkeln.',
         {'A': 'Stange knapp über den Oberschenkeln, Arme gestreckt.', 'V': 'Arme im Halbkreis nach vorn oben geführt.',
          'B': 'Stange senkrecht über dem Kopf, Arme gestreckt.'},
         'Arme bleiben gestreckt, Rücken bleibt am Polster; mit dem Latissimus kontrolliert zurück zu den Oberschenkeln ziehen.', SITZ))


# ---------- Nach dem Abgleich der Texte mit Internetquellen (17.12.2026) ----------
# Einarmig am oberen Kabelzug, am Boden sitzend (Beine gestreckt), Griff zur Seite der Brust ziehen
FLOOR_P = [-0.15, -0.55, 2.2]
FLOOR_PROPS = [box([-0.15, -0.68, 1.15], [0.16, 0.08, 1.15], DARK), {'t': 'line', 'from': FLOOR_P, 'to': 'handR'}, {'t': 'handle', 'hand': 'R'}]


def floor_sit(arms):
    p, an = B.body((0.0, 0.0, 0.11), 0, head=-6)
    p = B.feet(p, an, l=(0.13, -0.88, 0.07), pole=(0, 0, 1), foot=[0.05, -0.3, 1], footr=[-0.05, -0.3, 1])
    p = arms(p, an)
    return dict(p, **B._shift(an))


_fl_rest = lambda p, an: B.hands_w(p, an, [0.22, 0.02, 0.03], (1, 0.3, 0.2), sides='L', hand=[0, -1, -0.2])
fsa = floor_sit(armsf((0.2, 0.6, 0.14), (0, -0.4, 1), sides='R', hand=(0.2, 1, 0), rest=_fl_rest))
fsb = floor_sit(armsf((0.08, 0.02, 0.24), (-0.4, -0.6, 1), sides='R', hand=(0.2, 1, 0), rest=_fl_rest))
mv('m-pulldown-floor-one', {'A': fsa, 'B': fsb}, ROOT0, {'cam': [2.6, -2.6, 1.5], 'target': [0, -0.25, 0.75], 'lens': 40},
   extra={'equip': {'cable': FLOOR_PROPS}}, ground='floor', seq=SLOW,
   spec=('Am Boden vor einem oberen Kabelzug sitzen, Beine gestreckt; Einzelgriff in der rechten Hand, Arm gestreckt nach oben, linke Hand stützt am Boden.',
         {'A': 'Rechter Arm gestreckt nach oben zur Rolle.', 'B': 'Griff zur Seite der Brust gezogen, Ellbogen nach unten und hinten.'},
         'Oberkörper bleibt aufrecht; langsam zurück, bis der Arm gestreckt ist; danach Seite wechseln.', 'Gesäß und Beine am Boden.'))

# Latzug mit der Brust auf einer Schrägbank, die zum Latzug zeigt; enger Griff
IC_AN = ['root', [0, 0.3, 0.74]]
IC_BODY = merge(torso(45, head=30), leg(-22, -6))
IC_PROPS = [pad([0, 0.0, 0.8], [0.16, 0.04, 0.34], rot=45), box([0, 0.25, 0.3], [0.16, 0.2, 0.3]),
            box([0, -1.05, 1.3], [0.16, 0.06, 1.3], DARK), {'t': 'line', 'from': [0, -0.95, 2.45], 'to': 'hands'}, {'t': 'pullbar', 'len': 0.9}]
ica = B.arms_c(IC_BODY, IC_AN, (0.12, 0.6, 0.14), (0.2, -0.3, 1), hand=(0, 1, 0))
icb = B.arms_c(IC_BODY, IC_AN, (0.2, 0.03, 0.15), (-0.2, -1, 0.4), hand=(0, 1, 0))
mv('m-pulldown-incline-chest', {'A': ica, 'B': icb}, IC_AN, {'cam': [2.6, -2.4, 1.6], 'target': [0, -0.3, 1.0], 'lens': 40}, ground='none',
   extra={'equip': {'cable': IC_PROPS}}, seq=SLOW,
   spec=('Eine Schrägbank steht mit der Lehne zum Latzug; mit der Brust auf der Lehne liegen, Füße am Boden. Stange eng gefasst, Arme gestreckt nach vorn oben.',
         {'A': 'Arme gestreckt zur Stange.', 'B': 'Stange zur Brust gezogen, Ellbogen dicht am Körper.'},
         'Brust bleibt auf der Lehne; langsam zurück, bis die Arme gestreckt sind.', 'Brust auf der Lehne, Fußspitzen am Boden.'))

