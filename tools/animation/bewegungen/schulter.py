"""Charge 4: Schulter (shoulder_raise, vertical_press). Jede Bewegung folgt dem Ausführungstext ihrer Übungen.

Hände werden über Ziele im Rahmen des Oberkörpers gestellt (lib.chest_frame): front = aus der Brust, up = Richtung
Kopf, side = von der Körpermitte nach außen (Meter, für links; rechts gespiegelt). Die Schultergelenke liegen bei
side ≈ 0,17, der Arm reicht bis zum Griff etwa 0,57 m. Ellbogen zeigen in Richtung pole (gleiche Achsen).
"""
from lib import (arm, at, bench, both_stand, chest_frame, frame_dir, leg, merge, pad, reach, seat, side, tilt, torso)

M = {}
SPEC = {}

# ---------- Kameras und Abläufe ----------
FRONT = {'cam': [2.7, -2.6, 1.15], 'target': [0, 0, 1.0], 'lens': 50}
HIGH = {'cam': [2.6, -2.8, 1.9], 'target': [0, 0, 1.05], 'lens': 44}
HIGH_R = {'cam': [-2.6, -2.8, 1.9], 'target': [0, 0, 1.05], 'lens': 44}  # von vorn rechts (Gerät links)
FACE = {'cam': [0.7, -3.8, 1.35], 'target': [0, 0, 1.05], 'lens': 46}   # von vorn: seitliche Bewegungen
SIDEV = {'cam': [3.6, -1.2, 1.3], 'target': [0, 0, 1.0], 'lens': 46}   # von links: Bewegungen nach vorn und oben
BACKV = {'cam': [1.8, 3.3, 1.5], 'target': [0, 0, 1.05], 'lens': 46}
LOW = {'cam': [2.8, -2.2, 1.5], 'target': [0, 0.1, 0.55], 'lens': 44}
FLOORV = {'cam': [2.8, -1.9, 1.3], 'target': [0, 0.2, 0.3], 'lens': 42}
UP = [['A', 'B', 18], ['B', 'B', 6], ['B', 'A', 22], ['A', 'A', 6]]        # A Start, B Endstellung, zurück
UPH = [['A', 'B', 20], ['B', 'B', 24], ['B', 'A', 22], ['A', 'A', 4]]      # oben 1 s halten
HOLD = [['A', 'B', 24], ['B', 'B', 96], ['B', 'A', 24]]                    # einnehmen, halten, lösen
STEH = 'Beide Füße stehen flach am Boden; nichts sinkt in den Boden.'
SITZ = 'Gesäß auf dem Sitz, Rücken an der Lehne, Füße flach am Boden; nichts sinkt ein.'
BANKS = 'Gesäß auf der Bank, Füße flach am Boden; nichts sinkt ein.'
V_TEXT = 'Zwischenstellung auf dem Weg.'


def sp(mid, start, pose, ruhig, boden=STEH):
    SPEC[mid] = {'start': start, 'pose': pose, 'ruhig': ruhig, 'boden': boden}


def arms(body, an, tl, pole, tr=None, poler=None, hand=None, handr=None, sides='LR', near=None):
    """Arme auf Ziele im Rumpfrahmen; tr/poler für rechts (side nach außen positiv), sonst gespiegelt."""
    fr = chest_frame(body, an)
    p = dict(body)
    for k in sides:
        sx = 1 if k == 'L' else -1
        t = tl if (k == 'L' or tr is None) else tr
        pl = pole if (k == 'L' or poler is None) else poler
        h = hand if (k == 'L' or handr is None) else handr
        hd = None if h is None else frame_dir(fr, h[0], h[1], h[2] * sx)
        p.update(reach(p, an, k, at(fr, t[0], t[1], t[2] * sx), frame_dir(fr, pl[0], pl[1], pl[2] * sx), hand=hd,
                       near=near))
    return p


def mv(mid, poses, an, cam=FRONT, hold='none', props=None, seq=None, ground='clamp', extra=None, spec=None):
    M[mid] = merge(cam, {'anchor': an, 'ground': ground, 'hold': hold, 'props': props or [], 'poses': poses,
                         'seq': seq or UP}, extra or {})
    if spec:
        sp(mid, *spec)


def two(body, an, a, b, pole, polb=None, **kw):
    """Zwei Posen A und B mit denselben Armen."""
    pa = arms(body, an, a, pole, **kw)
    pb = arms(body, an, b, polb or pole, near=pa, **{k: v for k, v in kw.items() if k != 'near'})
    return {'A': pa, 'B': pb}


# ---------- Haltungen ----------
STAND_AN = ['ankles', None]
STAND = merge(torso(0, head=-2), leg(0, spread=6))
WIDE = merge(torso(0, head=-2), leg(0, spread=14))
HINGE = merge(torso(70, head=40), leg(16, -14, spread=6))      # vorgebeugt, Rücken fast waagrecht
HALF = merge(torso(40, head=20), leg(12, -10, spread=6))       # leicht vorgebeugt
SEAT_AN = ['root', [0, 0.12, 0.56]]
UPRIGHT = both_stand(merge(torso(-6, head=-3), leg(85, 0, spread=10)), SEAT_AN, [0.18, -0.38, 0.09], [0.3, -1, 0.4])
SEAT_BACK = [seat(y=0.1, top=0.44), pad([0, 0.27, 1.0], [0.18, 0.05, 0.42], rot=-6),
             {'t': 'box', 'loc': [0, 0.25, 0.22], 'scale': [0.12, 0.2, 0.22], 'color': '#252B3A'}]
BENCH_END = [bench(y0=0.0, y1=1.1, top=0.44)]
SEAT_CAM = {'cam': [2.7, -2.6, 1.3], 'target': [0, -0.05, 0.95], 'lens': 48}

# Hände (links): front, up ab der Schulterlinie, side ab der Körpermitte
HANG = (0.03, -0.56, 0.22)          # Arme hängen seitlich, Hanteln neben den Oberschenkeln
THIGH = (0.13, -0.54, 0.15)         # Hände vor den Oberschenkeln
RACK = (0.17, -0.04, 0.22)          # Stange vorn auf den Schultern
OVER = (0.03, 0.57, 0.22)           # Stange über dem Kopf
NECK = (-0.10, 0.03, 0.25)          # Stange hinter dem Kopf auf dem oberen Rücken
DB_SH = (0.05, 0.04, 0.27)          # Kurzhanteln auf Schulterhöhe, Ellbogen seitlich unten
DB_OV = (0.02, 0.56, 0.20)
LAT = (0.06, -0.03, 0.71)           # Arm seitlich waagrecht
FRT = (0.55, -0.02, 0.17)           # Arm vorn waagrecht
P_RACK = (1, -1, 0.25)              # Ellbogen vorn unten
P_OUT = (-0.05, -1, 1)              # Ellbogen seitlich unten
P_BACK = (-0.6, 0.2, 0.6)           # Ellbogen leicht nach hinten oben (gestreckter Arm leicht gebeugt)
P_UPR = (0.1, 0.6, 1)               # Ellbogen hoch und außen (Aufrechtes Rudern)

def tside(deg, fwd=0):
    """Rumpf seitlich geneigt (+ = nach links)."""
    t = torso(fwd)
    return {k: [v if isinstance(v, (int, float)) else v[0], deg if k != 'root' else 0, 0] for k, v in t.items()}


def head(fwd=0, side_=0, turn=0):
    return {'neck': [fwd, side_ / 2, turn / 2], 'head': [fwd, side_, turn]}


DIP = leg(22, -22, spread=6)              # Knie leicht gebeugt (Schwung holen)
SMITH = [{'t': 'box', 'loc': [x, 0.06, 1.1], 'scale': [0.035, 0.035, 1.1], 'color': '#252B3A'} for x in (-0.75, 0.75)] + [
    {'t': 'box', 'loc': [0, 0.06, 2.2], 'scale': [0.8, 0.04, 0.03], 'color': '#252B3A'}]
SMITH_SEAT = [dict(p, loc=[p['loc'][0], 0.0, p['loc'][2]]) for p in SMITH]
STICK = [{'t': 'line', 'from': {'at': 'handL', 'off': [0.12, 0, 0]}, 'to': {'at': 'handR', 'off': [-0.12, 0, 0]}, 'r': 0.012,
          'band': False}]
BAND_FEET = [{'t': 'line', 'from': [sx * 0.12, -0.02, 0.02], 'to': 'hand' + s, 'band': True, 'r': 0.008} for s, sx in (('L', 1), ('R', -1))]
BAR = [{'t': 'barbell'}]
HANDLES = [{'t': 'handle', 'hand': 'L'}, {'t': 'handle', 'hand': 'R'}]
LOW_SIDES = lambda x=0.75, y=0.0: [{'t': 'line', 'from': [sx * x, y, 0.1], 'to': 'hand' + s} for s, sx in (('L', 1), ('R', -1))] + [
    {'t': 'box', 'loc': [sx * (x + 0.08), y, 1.05], 'scale': [0.08, 0.12, 1.05], 'color': '#252B3A'} for sx in (-1, 1)]


def press(mid, body, an, a, b, pole, polb=(0.2, -0.3, 1), cam=FRONT, hold='both', props=None, seq=None, ground='clamp',
          spec=None, extra=None, **kw):
    mv(mid, two(body, an, a, b, pole, polb, **kw), an, cam=cam, hold=hold, props=props, seq=seq, ground=ground,
       spec=spec, extra=extra)


PRESS_TXT = {'A': 'Gewicht auf Schulterhöhe.', 'B': 'Arme gestreckt über dem Kopf.'}

# ---------- Überkopfdrücken stehend ----------
press('m-ohp-stand', STAND, STAND_AN, RACK, OVER, P_RACK,
      spec=('Aufrecht, Füße schulterbreit, Langhantel vorn auf den Schultern, Griff knapp weiter als schulterbreit.',
            {'A': 'Stange vorn auf den Schultern, Ellbogen vor der Stange.', 'B': 'Arme gestreckt, Stange senkrecht über dem Kopf.'},
            'Rumpf und Beine bleiben ruhig, kein Schwung aus den Beinen.'))
press('m-ohp-pins', STAND, STAND_AN, (0.17, 0.02, 0.22), OVER, P_RACK,
      props=[{'t': 'box', 'loc': [x, -0.05, 1.42], 'scale': [0.05, 0.25, 0.02], 'color': '#3A4256'} for x in (-0.55, 0.55)] + [
          {'t': 'box', 'loc': [x, -0.05, 1.0], 'scale': [0.035, 0.035, 1.0], 'color': '#252B3A'} for x in (-0.6, 0.6)],
      seq=[['A', 'A', 10], ['A', 'B', 18], ['B', 'B', 6], ['B', 'A', 22]],
      spec=('Im Rack, Stange liegt auf den Sicherheitsablagen auf Kinnhöhe, schulterbreiter Griff.',
            {'A': 'Stange liegt auf den Ablagen (Stillstand).', 'B': 'Arme gestreckt über dem Kopf.'}, 'Rumpf bleibt aufrecht.'))
press('m-press-neck-stand', STAND, STAND_AN, NECK, OVER, (-0.3, -1, 0.6),
      spec=('Aufrecht, Langhantel hinter dem Kopf auf dem oberen Rücken, Griff weiter als schulterbreit.',
            {'A': 'Stange hinter dem Kopf.', 'B': 'Arme gestreckt über dem Kopf.'}, 'Kopf bleibt aufrecht, Rumpf ruhig.'))


def bradford(mid, body, an, cam=FRONT, props=None, hold='both', boden=STEH, start='Langhantel vorn auf den Schultern, Griff weiter als schulterbreit.'):
    pa = arms(body, an, RACK, P_RACK)
    pv = arms(body, an, (0.03, 0.40, 0.24), (0.1, -0.4, 1), near=pa)
    pb = arms(body, an, NECK, (-0.3, -1, 0.6), near=pv)
    mv(mid, {'A': pa, 'V': pv, 'B': pb}, an, cam=cam, hold=hold, props=props,
       seq=[['A', 'V', 14], ['V', 'B', 14], ['B', 'V', 14], ['V', 'A', 14], ['A', 'A', 4]],
       spec=(start, {'A': 'Stange vorn auf den Schultern.', 'V': 'Stange knapp über dem Kopf.', 'B': 'Stange hinter dem Kopf auf Nackenhöhe.'},
             'Stange wandert über den Kopf von vorn nach hinten und zurück; Rumpf bleibt ruhig.', boden))


bradford('m-bradford-stand', STAND, STAND_AN)
bradford('m-dowel-press', STAND, STAND_AN, hold='none', props=STICK, start='Aufrecht, Stab schulterbreit vor den Schultern.')


def push_press(mid, a, b, pole, polb=(0.2, -0.3, 1), sides='LR', body=STAND, hold='both', props=None, spec=None, polea=None):
    pa = arms(body, STAND_AN, a, pole, sides=sides)
    pd = arms(merge(body, DIP), STAND_AN, a, pole, sides=sides)
    pb = arms(body, STAND_AN, b, polb, sides=sides, near=pa)
    mv(mid, {'A': pa, 'D': pd, 'B': pb}, STAND_AN, hold=hold, props=props,
       seq=[['A', 'D', 8], ['D', 'B', 10], ['B', 'B', 8], ['B', 'A', 22], ['A', 'A', 6]], spec=spec)


PP = {'A': 'Gewicht auf Schulterhöhe, Beine gestreckt.', 'D': 'Knie leicht gebeugt (kurzes Absenken).',
      'B': 'Beine explosiv gestreckt, Arme gestreckt über dem Kopf.'}
push_press('m-push-press', RACK, OVER, P_RACK, spec=('Aufrecht, Langhantel vorn auf den Schultern.', PP, 'Rumpf bleibt aufrecht; Bewegung kommt aus den Beinen.'))
push_press('m-push-press-neck', NECK, OVER, (-0.3, -1, 0.6), spec=('Aufrecht, Langhantel hinter dem Kopf auf den Schultern.', PP, 'Rumpf bleibt aufrecht, Hüfte geht nicht nach hinten.'))
push_press('m-kb-push-press-two', (0.13, 0.0, 0.2), OVER, (1, -1, 0.3), spec=('Aufrecht, zwei Kettlebells vorn auf den Schultern.', PP, 'Rumpf bleibt aufrecht.'))
push_press('m-kb-push-press-one', (0.13, 0.0, 0.18), (0.03, 0.57, 0.2), (1, -1, 0.3), sides='R', hold='R',
           body=merge(STAND, side('upperarm', [0, -20], 'L'), side('forearm', [0, -20], 'L'), side('hand', [0, -20], 'L')),
           spec=('Aufrecht, eine Kettlebell rechts vorn auf der Schulter, Handfläche nach vorn, linker Arm seitlich.', PP, 'Linker Arm bleibt seitlich.'))

# Kurzhanteln und Kettlebells stehend
press('m-db-press-stand', STAND, STAND_AN, DB_SH, DB_OV, P_OUT, spec=(
    'Aufrecht, je Hand eine Kurzhantel auf Kopfhöhe, Ellbogen seitlich etwa 90 Grad, Handflächen nach vorn.', PRESS_TXT, 'Kein Schwung aus den Beinen.'))
press('m-db-press-neutral-stand', STAND, STAND_AN, (0.10, 0.04, 0.21), (0.03, 0.56, 0.19), (1, -1, 0.2), extra={'axis': 'y'}, spec=(
    'Aufrecht, Kurzhanteln im Neutralgriff, Oberarme seitlich, Unterarme senkrecht.', PRESS_TXT, 'Griff bleibt neutral.'))
press('m-kb-press-two', STAND, STAND_AN, (0.13, 0.0, 0.2), OVER, (1, -1, 0.3), spec=(
    'Aufrecht, zwei Kettlebells vorn auf den Schultern, Handflächen nach vorn.', PRESS_TXT, 'Rumpf bleibt aufrecht.'))
LEFT_DOWN = merge(side('upperarm', [0, -8], 'L'), side('forearm', [0, -8], 'L'), side('hand', [0, -8], 'L'))
press('m-kb-press-one', merge(STAND, LEFT_DOWN), STAND_AN, (0.13, 0.0, 0.18), (0.03, 0.57, 0.2), (1, -1, 0.3), sides='R',
      hold='R', spec=('Aufrecht, Kettlebell rechts in der Rack-Position (Faust neben dem Kinn, Kugel am Unterarm).',
                      {'A': 'Kettlebell auf der Schulter.', 'B': 'Rechter Arm senkrecht gestreckt.'}, 'Linker Arm hängt, Rumpf ruhig.'))
press('m-kb-press-one-out', merge(STAND, LEFT_DOWN), STAND_AN, (0.05, 0.02, 0.27), (0.03, 0.55, 0.32), P_OUT, sides='R',
      hold='R', spec=('Aufrecht, Kettlebell rechts auf der Schulter, Ellbogen seitlich.',
                      {'A': 'Kettlebell auf der Schulter, Ellbogen zur Seite.', 'B': 'Arm nach oben und leicht nach außen gestreckt.'},
                      'Rumpf angespannt und ruhig.'))
press('m-kb-press-side-look', merge(STAND, LEFT_DOWN, head(-12, 0, -30)), STAND_AN, (0.10, 0.02, 0.2), (0.03, 0.55, 0.32),
      (1, -1, 0.3), sides='R', hold='R',
      spec=('Aufrecht, Kettlebell rechts auf der Schulter, Handfläche nach innen; Blick zur Kettlebell.',
            {'A': 'Kettlebell auf der Schulter.', 'B': 'Arm nach oben und leicht nach außen gestreckt.'}, 'Blick bleibt bei der Kettlebell.'))


def alt_press(mid, a, b, pole, hold='both', spec=None, props=None, body=STAND):
    pa = arms(body, STAND_AN, a, pole)
    pl = arms(body, STAND_AN, b, (0.2, -0.3, 1), tr=a, poler=pole, near=pa)
    pr = arms(body, STAND_AN, a, pole, tr=b, poler=(0.2, -0.3, 1), near=pa)
    mv(mid, {'A': pa, 'L': pl, 'R': pr}, STAND_AN, hold=hold, props=props,
       seq=[['A', 'L', 16], ['L', 'A', 18], ['A', 'R', 16], ['R', 'A', 18]], spec=spec)


ALT_TXT = {'A': 'Beide Gewichte auf Schulterhöhe.', 'L': 'Linker Arm gestreckt über dem Kopf.', 'R': 'Rechter Arm gestreckt über dem Kopf.'}
alt_press('m-press-alt-stand', DB_SH, DB_OV, P_OUT, spec=('Aufrecht, je Hand ein Gewicht auf Schulterhöhe, Ellbogen seitlich.', ALT_TXT, 'Der andere Arm bleibt unten.'))
alt_press('m-cable-press-alt-stand', DB_SH, DB_OV, P_OUT, hold='none', props=HANDLES + LOW_SIDES(),
          spec=('Zwischen zwei unteren Kabelrollen, Griffe auf Schulterhöhe, Handflächen nach vorn.', ALT_TXT, 'Kopf und Brust bleiben aufrecht.'))
press('m-cable-press-stand', STAND, STAND_AN, DB_SH, DB_OV, P_OUT, hold='none', props=HANDLES + LOW_SIDES(), spec=(
    'Zwischen zwei unteren Kabelrollen, Griffe auf Schulterhöhe, Handflächen nach vorn.', PRESS_TXT, 'Kopf und Brust bleiben aufrecht.'))
press('m-band-press-stand', STAND, STAND_AN, DB_SH, DB_OV, P_OUT, hold='none', props=HANDLES + BAND_FEET, spec=(
    'Aufrecht auf dem Band, Griffe auf Schulterhöhe, Handflächen nach vorn.', PRESS_TXT, 'Füße bleiben auf dem Band.'))

# ---------- Überkopfdrücken sitzend ----------
SEAT_KW = dict(cam=SEAT_CAM, ground='none')
press('m-ohp-seat', UPRIGHT, SEAT_AN, RACK, OVER, P_RACK, props=SEAT_BACK, **SEAT_KW, spec=(
    'Sitzend auf der Bank mit Rückenlehne, Langhantel vorn auf Schulterhöhe, Griff etwas weiter als schulterbreit.',
    {'A': 'Stange vorn auf Schulterhöhe.', 'B': 'Arme gestreckt über dem Kopf.'}, 'Rücken bleibt an der Lehne.', SITZ))
press('m-press-neck-seat', UPRIGHT, SEAT_AN, OVER, NECK, (0.2, -0.3, 1), (-0.3, -1, 0.6), props=SEAT_BACK, **SEAT_KW,
      seq=[['A', 'B', 22], ['B', 'B', 4], ['B', 'A', 18], ['A', 'A', 6]], spec=(
          'Sitzend auf der Bank mit Lehne, Langhantel mit gestreckten Armen über dem Kopf, Griff weiter als schulterbreit.',
          {'A': 'Arme gestreckt über dem Kopf.', 'B': 'Stange hinter dem Kopf auf Nackenhöhe, Unter- und Oberarm etwa 90 Grad.'},
          'Rücken bleibt an der Lehne.', SITZ))
bradford('m-bradford-seat', UPRIGHT, SEAT_AN, cam=SEAT_CAM, props=SEAT_BACK, boden=SITZ,
         start='Sitzend auf der Bank mit Lehne, Langhantel vorn auf Schulterhöhe, Griff weiter als schulterbreit.')
M['m-bradford-seat']['ground'] = 'none'
press('m-smith-press-seat', UPRIGHT, SEAT_AN, (0.10, -0.02, 0.22), OVER, P_RACK, hold='none', props=SEAT_BACK + SMITH_SEAT + BAR, **SEAT_KW, spec=(
    'Sitzend auf der Bank mit fast senkrechter Lehne unter der Stange der Multipresse, Griff schulterbreit.',
    {'A': 'Stange auf Höhe der vorderen Schultern.', 'B': 'Arme fast gestreckt über dem Kopf.'}, 'Stange läuft senkrecht in der Führung.', SITZ))
press('m-db-press-seat', UPRIGHT, SEAT_AN, DB_SH, DB_OV, P_OUT, props=SEAT_BACK, **SEAT_KW, spec=(
    'Sitzend auf der Bank mit Lehne, Kurzhanteln auf Schulterhöhe, Handflächen nach vorn, Ellbogen seitlich.', PRESS_TXT,
    'Rücken bleibt an der Lehne.', SITZ))
FREE_L_SEAT = merge(side('upperarm', [10, -12], 'L'), side('forearm', [70, -12], 'L'), side('hand', [70, -12], 'L'))
press('m-db-press-one-seat', merge(UPRIGHT, FREE_L_SEAT), SEAT_AN, DB_SH, DB_OV, P_OUT, sides='R', hold='R',
      props=SEAT_BACK, **SEAT_KW, spec=('Sitzend auf der Bank mit Lehne, eine Kurzhantel rechts auf Schulterhöhe, linke Hand auf dem Oberschenkel.',
                                        {'A': 'Hantel auf Schulterhöhe.', 'B': 'Rechter Arm gestreckt über dem Kopf.'}, 'Rumpf neigt sich nicht.', SITZ))


def arnold(mid, body, an, sides='LR', hold='both', props=None, cam=SEAT_CAM, ground='none', boden=SITZ,
           start='Sitzend auf der Bank mit Lehne, Kurzhanteln vor der oberen Brust, Handflächen zum Körper, Ellbogen vor dem Rumpf.'):
    pa = arms(body, an, (0.16, -0.02, 0.12), (1, -1, -0.2), sides=sides)
    pv = arms(body, an, (0.10, 0.20, 0.25), (0.3, -1, 1), sides=sides, near=pa)
    pb = arms(body, an, DB_OV, (0.2, -0.3, 1), sides=sides, near=pv)
    mv(mid, {'A': pa, 'V': pv, 'B': pb}, an, cam=cam, hold=hold, props=props, ground=ground,
       seq=[['A', 'B', 20, ['V']], ['B', 'B', 6], ['B', 'A', 22, ['V']], ['A', 'A', 6]],
       spec=(start, {'A': 'Hanteln vor der oberen Brust, Handflächen zum Körper, Ellbogen vorn.',
                     'V': 'Ellbogen gehen zur Seite, Hände drehen nach vorn.', 'B': 'Arme gestreckt über dem Kopf, Handflächen nach vorn.'},
             'Rücken bleibt ruhig; die Hände drehen während des Drückens.', boden))


arnold('m-arnold-seat', UPRIGHT, SEAT_AN, props=SEAT_BACK)
arnold('m-kb-arnold-one', merge(STAND, LEFT_DOWN), STAND_AN, sides='R', hold='R', cam=FRONT, ground='clamp', boden=STEH,
       start='Aufrecht, Kettlebell rechts auf der Schulter, Handfläche zum Körper.')
INC70 = merge(torso(-20, head=-12), leg(85, 0, spread=10))
INC70 = both_stand(INC70, SEAT_AN, [0.18, -0.40, 0.09], [0.3, -1, 0.4])
INC70_PROPS = [seat(y=0.1, top=0.44), pad([0, 0.36, 0.98], [0.18, 0.05, 0.44], rot=-20),
               {'t': 'box', 'loc': [0, 0.3, 0.22], 'scale': [0.12, 0.2, 0.22], 'color': '#252B3A'}]
press('m-db-press-incline', INC70, SEAT_AN, DB_SH, DB_OV, P_OUT, props=INC70_PROPS, **SEAT_KW, spec=(
    'Steile Schrägbank (etwa 70 Grad), Kurzhanteln vor den Schultern.', PRESS_TXT, 'Rücken bleibt an der Lehne.', SITZ))
INC55 = merge(torso(-35, head=-27), leg(85, 0, spread=10))
INC55 = both_stand(INC55, SEAT_AN, [0.18, -0.42, 0.09], [0.3, -1, 0.4])
INC55_PROPS = [seat(y=0.1, top=0.44), pad([0, 0.43, 0.92], [0.18, 0.05, 0.44], rot=-35),
               {'t': 'box', 'loc': [0, 0.32, 0.22], 'scale': [0.12, 0.22, 0.22], 'color': '#252B3A'}]
press('m-smith-press-incline', INC55, SEAT_AN, (0.14, -0.06, 0.22), (0.05, 0.56, 0.22), P_RACK,
      hold='none', props=INC55_PROPS + BAR + [dict(p, loc=[p['loc'][0], 0.12, p['loc'][2]]) for p in SMITH], **SEAT_KW, spec=(
          'Schrägbank, etwa 45 bis 60 Grad steil, unter der Stange der Multipresse; Griff etwas weiter als schulterbreit.',
          {'A': 'Stange an der oberen Brust.', 'B': 'Stange nach oben gedrückt, Arme gestreckt.'}, 'Rücken bleibt an der Lehne, die Stange läuft in der Führung.', SITZ))
press('m-press-diagonal', INC70, SEAT_AN, (0.18, -0.06, 0.22), (0.30, 0.48, 0.22), P_RACK, hold='both', props=INC70_PROPS, **SEAT_KW,
      spec=('Sitzend an der Schulterpresse, Lehne leicht nach hinten geneigt, Stange etwa 20 cm vor dem Körper.',
            {'A': 'Stange an der oberen Brust.', 'B': 'Stange schräg nach vorn oben gedrückt, Arme gestreckt.'}, 'Rücken bleibt an der Lehne.', SITZ))
MACHINE = [{'t': 'box', 'loc': [0, 0.42, 1.3], 'scale': [0.3, 0.06, 1.3], 'color': '#252B3A'}] + [
    {'t': 'line', 'from': {'at': 'hand' + s, 'off': [0, 0.35, 0]}, 'to': 'hand' + s, 'r': 0.025} for s in 'LR']
press('m-machine-press-seat', UPRIGHT, SEAT_AN, (0.10, 0.04, 0.28), (0.08, 0.53, 0.26), P_OUT, hold='none',
      props=SEAT_BACK + MACHINE + HANDLES, **SEAT_KW, spec=(
          'Sitzend an der Schulterpresse, Rücken an der Lehne, Griffe auf Schulterhöhe, Ellbogen auf Höhe des Rumpfs.',
          {'A': 'Griffe auf Schulterhöhe.', 'B': 'Arme fast gestreckt nach oben.'}, 'Rücken bleibt an der Lehne.', SITZ))
INC_PROT = merge(torso(-45, head=-35), leg(80, 0, spread=10))
INC_PROT = both_stand(INC_PROT, SEAT_AN, [0.2, -0.45, 0.09], [0.3, -1, 0.3])
INC45_PROPS = [seat(y=0.1, top=0.44), pad([0, 0.47, 0.82], [0.17, 0.05, 0.44], rot=-45),
               {'t': 'box', 'loc': [0, 0.35, 0.22], 'scale': [0.1, 0.25, 0.22], 'color': '#252B3A'}]
_pa = arms(INC_PROT, SEAT_AN, (0.56, 0.02, 0.22), (-0.3, -0.2, 1))
_pb = arms(merge(INC_PROT, side('clav', [0, 0, -20])), SEAT_AN, (0.56, 0.02, 0.22), (-0.3, -0.2, 1), near=_pa)
mv('m-incline-protraction', {'A': _pa, 'B': _pb}, SEAT_AN, cam=SEAT_CAM, hold='both', props=INC45_PROPS, ground='none', seq=UPH,
   spec=('Schrägbank, Gewicht mit gestreckten Armen über den Schultern, Arme senkrecht zum Boden.',
         {'A': 'Schulterblätter an der Bank, Arme gestreckt.', 'B': 'Schultern von der Bank gehoben (Schulterblätter nach vorn), Arme bleiben gestreckt.'},
         'Ellbogen bleiben gestreckt; nur die Schultern bewegen sich.', SCHRAEG := 'Rücken an der Lehne, Gesäß auf dem Sitz, Füße flach am Boden.'))
M['m-smith-incline-protraction'] = merge(M['m-incline-protraction'], {'hold': 'none', 'props': INC45_PROPS + BAR + [dict(p, loc=[p['loc'][0], 0.0, p['loc'][2]]) for p in SMITH]})
SPEC['m-smith-incline-protraction'] = dict(SPEC['m-incline-protraction'], start='Schrägbank unter der Stange der Multipresse, Stange mit fast gestreckten Armen über den Schultern.')

# ---------- Weitere Drückbewegungen ----------
STAGGER = merge(torso(8, head=-6), leg(18, 0, spread=4, sides='L'), leg(-14, -14, 12, spread=4, sides='R'))
HIP_L = merge(side('upperarm', [-20, -40, 0], 'L'), side('forearm', [-20, 75, 0], 'L'), side('hand', [-20, 75, 0], 'L'))
_a = arms(STAND, STAND_AN, (0.14, 0.0, 0.17), (1, -1, -0.2))
_l = arms(merge(STAND, tside(-14)), STAND_AN, DB_OV, (0.2, -0.3, 1), tr=(0.14, 0.0, 0.17), poler=(1, -1, -0.2), near=_a)
_r = arms(merge(STAND, tside(14)), STAND_AN, (0.14, 0.0, 0.17), (1, -1, -0.2), tr=DB_OV, poler=(0.2, -0.3, 1), near=_a)
mv('m-seesaw-side-press', {'A': _a, 'L': _l, 'R': _r}, STAND_AN, cam=FACE, hold='both',
   seq=[['A', 'L', 18], ['L', 'A', 18], ['A', 'R', 18], ['R', 'A', 18]],
   spec=('Aufrecht, Kurzhanteln vor den Schultern, Handflächen zum Körper.',
         {'A': 'Beide Hanteln vor den Schultern.', 'L': 'Linker Arm über dem Kopf gestreckt (Hand dreht nach vorn), Rumpf zur rechten Seite geneigt.',
          'R': 'Rechter Arm über dem Kopf, Rumpf zur linken Seite geneigt.'}, 'Füße bleiben stehen; Arm und Seitneigung gleichzeitig.'))
SCARE_DOWN = (0.02, -0.25, 0.44)
SCARE_UP = (0.02, 0.25, 0.44)
_a = arms(STAND, STAND_AN, SCARE_DOWN, (0, 1, 1))
_b = arms(STAND, STAND_AN, SCARE_UP, (0, -1, 1), near=_a)
_c = arms(STAND, STAND_AN, DB_OV, (0.2, -0.3, 1), near=_b)
mv('m-cuban-press', {'A': _a, 'B': _b, 'C': _c}, STAND_AN, cam=FACE, hold='both',
   seq=[['A', 'B', 16], ['B', 'C', 16], ['C', 'C', 4], ['C', 'B', 16], ['B', 'A', 16], ['A', 'A', 4]],
   spec=('Aufrecht, Kurzhanteln im Obergriff, Oberarme seitlich waagrecht, Unterarme hängen (Vogelscheuche).',
         {'A': 'Oberarme waagrecht, Unterarme hängen nach unten.', 'B': 'Unterarme nach oben gedreht, Handgelenke über den Ellbogen.',
          'C': 'Arme gestreckt über dem Kopf.'}, 'Oberarme bleiben beim Drehen auf Schulterhöhe.'))
LANDMINE = lambda to='handR': [{'t': 'line', 'from': [0, -1.75, 0.05], 'to': to, 'r': 0.022},
                               {'t': 'box', 'loc': [0, -1.78, 0.06], 'scale': [0.08, 0.08, 0.06], 'color': '#252B3A'}]
press('m-landmine-press', merge(STAGGER, HIP_L), STAND_AN, (0.14, -0.02, 0.10), (0.45, 0.32, 0.10), (0.6, -1, 0.5), (0.2, -0.5, 1),
      sides='R', hold='none', props=LANDMINE(), cam=HIGH, spec=(
          'Schrittstellung, Stangenende der Landmine rechts vor der Schulter, linke Hand an der Hüfte.',
          {'A': 'Stangenende vor der rechten Schulter.', 'B': 'Rechter Arm schräg nach vorn oben gestreckt.'}, 'Rumpf dreht nicht mit.'))
WIDE_DIP = merge(torso(10, head=-4), leg(40, -30, spread=14))
for mid, sides, txt in (('m-jammer-two', 'LR', 'beide Hände an den Griffen'), ('m-jammer-one', 'R', 'rechte Hand am Stangenende')):
    body_a = WIDE_DIP if sides == 'LR' else merge(WIDE_DIP, HIP_L)
    body_b = merge(WIDE, torso(12, head=0)) if sides == 'LR' else merge(WIDE, torso(12, head=0), HIP_L)
    _a = arms(body_a, STAND_AN, (0.16, -0.04, 0.11), (0.5, -1, 0.5), sides=sides)
    _b = arms(body_b, STAND_AN, (0.48, 0.33, 0.11), (0.2, -0.5, 1), sides=sides, near=_a)
    mv(mid, {'A': _a, 'B': _b}, STAND_AN, cam=HIGH, props=LANDMINE('hands' if sides == 'LR' else 'handR'),
       seq=[['A', 'B', 10], ['B', 'B', 6], ['B', 'A', 22], ['A', 'A', 8]],
       spec=(f'Breiter Stand, Stangenende einer Landmine vor den Schultern, {txt}, Knie gebeugt.',
             {'A': 'Knie und Hüfte gebeugt, Stange vor den Schultern.', 'B': 'Hüfte und Knie explosiv gestreckt, Arme schräg nach vorn oben gestreckt.'},
             'Füße bleiben breit stehen.'))
LOG = [{'t': 'line', 'from': {'at': 'handL', 'off': [0.35, 0, 0]}, 'to': {'at': 'handR', 'off': [-0.35, 0, 0]}, 'r': 0.13}]
CLEAN_LOW = merge(torso(45, head=15), leg(75, -25, spread=10))
_f = arms(CLEAN_LOW, STAND_AN, (0.55, 0.0, 0.2), (-0.3, 0.5, 1))
_c = arms(merge(STAND, head(-18)), STAND_AN, (0.22, -0.10, 0.2), (1, -1, 0.2), near=_f)
_d = arms(merge(STAND, head(-18), DIP), STAND_AN, (0.22, -0.10, 0.2), (1, -1, 0.2), near=_c)
_b = arms(STAND, STAND_AN, (0.08, 0.56, 0.2), (0.2, -0.3, 1), near=_c)
mv('m-log-lift', {'F': _f, 'C': _c, 'D': _d, 'B': _b}, STAND_AN, cam=HIGH, props=LOG,
   seq=[['F', 'C', 20], ['C', 'D', 8], ['D', 'B', 10], ['B', 'B', 8], ['B', 'C', 18], ['C', 'F', 18]],
   spec=('Baumstamm liegt vor den Schienbeinen, beide Hände an den Griffen.', {
       'F': 'Hüfte und Knie gebeugt, Hände am Stamm vor den Schienbeinen.', 'C': 'Stamm an die Brust umgesetzt, Kopf leicht zurück.',
       'D': 'Knie kurz gebeugt (Schwung holen).', 'B': 'Beine gestreckt, Arme gestreckt über dem Kopf.'}, 'Stamm bleibt nah am Körper.'))
_f = arms(CLEAN_LOW, STAND_AN, (0.56, 0.0, 0.04), (-0.3, 0.5, 1))
_c = arms(merge(STAND, LEFT_DOWN), STAND_AN, DB_SH, P_OUT, sides='R', near=_f)
_d = arms(merge(STAND, LEFT_DOWN, DIP), STAND_AN, DB_SH, P_OUT, sides='R', near=_c)
_b = arms(merge(STAND, tside(8), side('upperarm', [0, -30], 'L'), side('forearm', [0, -30], 'L'), side('hand', [0, -30], 'L')),
          STAND_AN, (0.03, 0.56, 0.24), (0.2, -0.3, 1), sides='R', near=_c)
mv('m-circus-bell', {'F': _f, 'C': _c, 'D': _d, 'B': _b}, STAND_AN, cam=HIGH, props=[{'t': 'dumbbells', 'hand': 'R'}],
   seq=[['F', 'C', 20], ['C', 'D', 8], ['D', 'B', 10], ['B', 'B', 8], ['B', 'C', 18], ['C', 'F', 18]],
   spec=('Große Kurzhantel (Circus Bell) zwischen den Füßen, beide Hände am Griff.', {
       'F': 'Hüfte und Knie gebeugt, beide Hände am Griff.', 'C': 'Hantel an der rechten Schulter, linke Hand losgelassen.',
       'D': 'Knie kurz gebeugt.', 'B': 'Rechter Arm gestreckt über dem Kopf, Rumpf leicht von der Hantel weg geneigt.'}, 'Hantel bleibt kontrolliert.'))
_a = arms(STAND, STAND_AN, (0.09, -0.24, 0.24), (0, 1, 1))
_b = arms(STAND, STAND_AN, RACK, (1, 0.3, 0.3), near=_a)
mv('m-rack-delivery', {'A': _a, 'B': _b}, STAND_AN, cam=FRONT, hold='both', seq=[['A', 'B', 14], ['B', 'B', 8], ['B', 'A', 14], ['A', 'A', 8]],
   spec=('Aufrecht, Langhantel im Hakengriff, Oberarme waagrecht zur Seite, Unterarme hängen (Vogelscheuche).',
         {'A': 'Ellbogen seitlich hoch, Stange dicht vor der unteren Brust.', 'B': 'Ellbogen um die Stange nach vorn gedreht, Stange liegt vorn auf den Schultern.'},
         'Stange bleibt dicht am Körper.'))
SQUAT = merge(torso(30, head=5), leg(88, -32, spread=10))
_a = arms(STAND, STAND_AN, (0.22, -0.12, 0.10), (0.5, -1, 0.4))
_s = arms(SQUAT, STAND_AN, (0.22, -0.12, 0.10), (0.5, -1, 0.4), near=_a)
_b = arms(merge(STAND, head(-14)), STAND_AN, (0.18, 0.55, 0.08), (0.3, -0.3, 1), near=_a)
mv('m-wall-ball', {'A': _a, 'S': _s, 'B': _b}, STAND_AN, cam={'cam': [3.8, 0.4, 1.9], 'target': [0, -0.45, 1.4], 'lens': 38},
   hold='both', props=[{'t': 'box', 'loc': [0, -1.15, 1.6], 'scale': [1.0, 0.04, 1.6], 'color': '#1E2433'},
                       {'t': 'box', 'loc': [0, -1.1, 2.9], 'scale': [0.2, 0.02, 0.2], 'color': '#3A4256'}],
   seq=[['A', 'S', 16], ['S', 'B', 10], ['B', 'B', 8], ['B', 'A', 14], ['A', 'A', 4]],
   spec=('Vor einer Wand, Medizinball vor der Brust.', {'A': 'Stand, Ball vor der Brust.', 'S': 'Kniebeuge, Ball vor der Brust.',
                                                       'B': 'Beine gestreckt, Arme nach oben gestreckt (Wurf an das Ziel an der Wand).'},
         'Füße bleiben stehen; der Ball wird oben losgelassen und wieder gefangen.'))
_a = arms(STAGGER, STAND_AN, (0.24, 0.02, 0.08), (0.3, -1, 0.6))
_l = arms(STAGGER, STAND_AN, (0.58, 0.04, 0.04), (0.2, -1, 0.6), tr=(0.24, 0.02, 0.08), near=_a)
_r = arms(STAGGER, STAND_AN, (0.24, 0.02, 0.08), (0.3, -1, 0.6), tr=(0.58, 0.04, 0.04), poler=(0.2, -1, 0.6), near=_a)
mv('m-punches', {'A': _a, 'L': _l, 'R': _r}, STAND_AN, seq=[['A', 'L', 6], ['L', 'A', 7], ['A', 'R', 6], ['R', 'A', 7]] * 2 + [['A', 'A', 6]],
   spec=('Leichte Schrittstellung, Fäuste vor dem Kinn (Deckung).', {'A': 'Beide Fäuste vor dem Kinn.', 'L': 'Linker Arm gerade nach vorn gestreckt.',
                                                                    'R': 'Rechter Arm gerade nach vorn gestreckt.'}, 'Füße bleiben stehen; nach jedem Schlag zurück in die Deckung.'))
_a = arms(STAND, STAND_AN, HANG, P_BACK)
_v = arms(STAND, STAND_AN, LAT, P_BACK, near=_a)
_b = arms(STAND, STAND_AN, (0.08, 0.56, 0.025), (0.2, -0.3, 1), near=_v)
mv('m-claps-overhead', {'A': _a, 'V': _v, 'B': _b}, STAND_AN, cam=FACE,
   seq=[['A', 'B', 18, ['V']], ['B', 'B', 6], ['B', 'A', 18, ['V']], ['A', 'A', 4]],
   spec=('Aufrecht, Füße schulterbreit, Arme hängen.', {'A': 'Arme hängen.', 'V': 'Arme seitlich waagrecht.', 'B': 'Hände klatschen über dem Kopf.'},
         'Arme bleiben gestreckt.'))
_a = arms(STAND, STAND_AN, (0.52, 0.02, 0.17), (-0.2, -1, 0.6))
_l = arms(STAND, STAND_AN, (0.52, 0.17, 0.085), (-0.2, -1, 0.6), tr=(0.52, -0.13, -0.085), near=_a)
_r = arms(STAND, STAND_AN, (0.52, -0.13, -0.085), (-0.2, -1, 0.6), tr=(0.52, 0.17, 0.085), near=_a)
mv('m-car-drivers', {'A': _a, 'L': _l, 'R': _r}, STAND_AN, props=[{'t': 'plate'}],
   seq=[['A', 'L', 14], ['L', 'L', 4], ['L', 'R', 24], ['R', 'R', 4], ['R', 'A', 14]],
   spec=('Aufrecht, Hantelscheibe bei 3 und 9 Uhr gegriffen, Arme gestreckt nach vorn.',
         {'A': 'Scheibe gerade vor der Brust.', 'L': 'Scheibe wie ein Lenkrad nach rechts gedreht (linke Hand oben).', 'R': 'Scheibe nach links gedreht (rechte Hand oben).'},
         'Arme bleiben gestreckt auf Schulterhöhe; Rumpf ruhig.'))
FLOOR_SIT_AN = ['root', [0, 0.0, 0.13]]
FLOOR_SIT = merge(torso(-4, head=-2), leg(90, 90, -10, spread=22), LEFT_DOWN)
press('m-kb-press-floor-seat', FLOOR_SIT, FLOOR_SIT_AN, (0.13, 0.0, 0.18), (0.04, 0.55, 0.30), (1, -1, 0.3), sides='R', hold='R',
      ground='floor', cam=LOW, spec=('Sitzend am Boden, Beine gegrätscht, Kettlebell rechts auf der Schulter.',
                                     {'A': 'Kettlebell auf der Schulter.', 'B': 'Arm nach oben und außen gestreckt.'}, 'Rumpf bleibt aufrecht.',
                                     'Gesäß und Beine liegen auf dem Boden, nichts sinkt ein.'))

# ---------- Heben vorn und seitlich (stehend) ----------
def raise_(mid, a, b, pole=P_BACK, body=STAND, cam=FRONT, hold='both', props=None, sides='LR', seq=UPH, spec=None, extra=None,
           an=STAND_AN, ground='clamp', polb=None):
    mv(mid, two(body, an, a, b, pole, polb, sides=sides), an, cam=cam, hold=hold, props=props, seq=seq, spec=spec,
       extra=extra, ground=ground)


LAT_TXT = {'A': 'Arme hängen seitlich, Ellbogen leicht gebeugt.', 'B': 'Arme seitlich auf Schulterhöhe; kurz gehalten.'}
FRT_TXT = {'A': 'Arme vor den Oberschenkeln.', 'B': 'Arme vorn auf Schulterhöhe; kurz gehalten.'}
P_FRT = (-0.3, -0.3, 1)
raise_('m-lateral-raise', HANG, LAT, cam=FACE, spec=('Aufrecht, Kurzhanteln neben den Oberschenkeln, Handflächen zum Körper.', LAT_TXT,
                                                     'Rumpf schwingt nicht.'))
raise_('m-crucifix', HANG, LAT, cam=FACE, seq=HOLD, spec=('Aufrecht, Gewichte in den hängenden Händen.',
                                                          {'A': 'Arme hängen.', 'B': 'Arme seitlich waagrecht; so lange wie möglich gehalten.'},
                                                          'Arme bleiben waagrecht, Rumpf ruhig.'))
raise_('m-band-lateral', HANG, LAT, cam=FACE, hold='none', props=HANDLES + BAND_FEET,
       spec=('Aufrecht auf dem Band, Griffe neben den Oberschenkeln.', LAT_TXT, 'Füße bleiben auf dem Band.'))
raise_('m-lateral-seat', HANG, LAT, body=UPRIGHT, an=SEAT_AN, cam=merge(FACE, {'target': [0, 0, 0.95]}), ground='none',
       props=BENCH_END, spec=('Sitzend am Ende einer Flachbank, Füße flach, Kurzhanteln hängen neben dem Körper.', LAT_TXT,
                              'Rumpf bleibt aufrecht.', BANKS))
LEAN_R = merge(STAND, tside(-8))
CHAIR_L = [{'t': 'box', 'loc': [0.62, -0.05, 0.5], 'scale': [0.18, 0.18, 0.5], 'color': '#252B3A'}]
_hold_l = (0.05, -0.18, 0.47)
_a = arms(LEAN_R, STAND_AN, _hold_l, (-0.3, 0.2, 1), tr=HANG, poler=P_BACK)
_b = arms(LEAN_R, STAND_AN, _hold_l, (-0.3, 0.2, 1), tr=LAT, poler=P_BACK, near=_a)
mv('m-lateral-one-lean', {'A': _a, 'B': _b}, STAND_AN, cam=FACE, hold='R', props=CHAIR_L, seq=UPH,
   spec=('Aufrecht, linke Hand hält eine Stütze, Rumpf leicht zur Seite der Hantel geneigt, Kurzhantel rechts.',
         {'A': 'Rechter Arm hängt.', 'B': 'Rechter Arm seitlich waagrecht, Hand leicht nach vorn gekippt.'}, 'Linke Hand bleibt an der Stütze.'))
raise_('m-front-raise', THIGH, FRT, P_FRT, spec=('Aufrecht, Gewichte vor den Oberschenkeln, Handflächen zu den Oberschenkeln.',
                                                 FRT_TXT, 'Rumpf schwingt nicht.'))
raise_('m-front-raise-eye', THIGH, (0.50, 0.16, 0.18), P_FRT, spec=('Aufrecht, Füße schulterbreit, Langhantel im Obergriff vor den Oberschenkeln.',
                                                                    {'A': 'Stange vor den Oberschenkeln.', 'B': 'Arme vorn bis auf Augenhöhe.'}, 'Rumpf schwingt nicht.'))
raise_('m-front-raise-plate', (0.18, -0.48, 0.15), (0.50, 0.10, 0.15), P_FRT, hold='none', props=[{'t': 'plate'}],
       spec=('Aufrecht, Hantelscheibe bei 3 und 9 Uhr vor der Hüfte.', {'A': 'Scheibe vor der Hüfte.', 'B': 'Scheibe mit gestreckten Armen knapp über Schulterhöhe; 1 s gehalten.'},
             'Rumpf schwingt nicht.'))
raise_('m-front-raise-one-db', (0.15, -0.50, 0.03), (0.50, 0.12, 0.03), P_FRT, body=WIDE, extra={'axis': 'z'},
       spec=('Breiter Stand, eine Kurzhantel mit beiden Händen an der Hantelscheibe, Arme hängen.',
             {'A': 'Hantel vor der Hüfte.', 'B': 'Gestreckte Arme über Schulterhöhe.'}, 'Rumpf und Hüfte bleiben ruhig.'))
_a = arms(STAND, STAND_AN, THIGH, P_FRT)
_l = arms(STAND, STAND_AN, (0.52, 0.05, 0.17), P_FRT, tr=THIGH, near=_a)
_r = arms(STAND, STAND_AN, THIGH, P_FRT, tr=(0.52, 0.05, 0.17), near=_a)
mv('m-front-raise-alt', {'A': _a, 'L': _l, 'R': _r}, STAND_AN, hold='both',
   seq=[['A', 'L', 18], ['L', 'L', 12], ['L', 'A', 18], ['A', 'R', 18], ['R', 'R', 12], ['R', 'A', 18]],
   spec=('Aufrecht, Kurzhanteln vor den Oberschenkeln, Handflächen nach unten.', {'A': 'Beide Hanteln vor den Oberschenkeln.',
         'L': 'Linker Arm vorn knapp über Schulterhöhe; 1 s gehalten.', 'R': 'Rechter Arm vorn knapp über Schulterhöhe.'}, 'Der andere Arm bleibt unten.'))
_a = arms(STAND, STAND_AN, THIGH, P_FRT)
_v = arms(STAND, STAND_AN, FRT, P_FRT, near=_a)
_b = arms(STAND, STAND_AN, (0.04, 0.56, 0.17), (-0.5, 0.2, 1), near=_v)
mv('m-front-raise-overhead', {'A': _a, 'V': _v, 'B': _b}, STAND_AN, hold='both',
   seq=[['A', 'B', 24, ['V']], ['B', 'B', 6], ['B', 'A', 24, ['V']], ['A', 'A', 4]],
   spec=('Aufrecht, Gewicht vor den Oberschenkeln, Ellbogen leicht gebeugt und fest.', {'A': 'Arme vor den Oberschenkeln.', 'V': 'Arme vorn waagrecht.',
                                                                                       'B': 'Arme im Halbkreis bis über den Kopf.'}, 'Arme bleiben fast gestreckt.'))
_a = arms(STAND, STAND_AN, HANG, P_BACK)
_f = arms(STAND, STAND_AN, FRT, P_FRT, near=_a)
_s = arms(STAND, STAND_AN, LAT, P_BACK, near=_a)
_vs = arms(STAND, STAND_AN, (0.42, -0.02, 0.55), (-0.4, 0, 1), near=_f)
mv('m-front-side-raise', {'A': _a, 'F': _f, 'S': _s}, STAND_AN, hold='both',
   seq=[['A', 'F', 16], ['F', 'F', 4], ['F', 'A', 16], ['A', 'S', 16], ['S', 'S', 4], ['S', 'A', 16]],
   spec=('Aufrecht, Kurzhanteln neben dem Körper, Ellbogen leicht gebeugt.', {'A': 'Arme hängen.', 'F': 'Arme vorn auf Schulterhöhe.', 'S': 'Arme seitlich auf Schulterhöhe.'},
         'Abwechselnd nach vorn und zur Seite; kein Schwung.'))
mv('m-lateral-to-front', {'A': _a, 'S': _s, 'V': _vs, 'F': _f}, STAND_AN, hold='both',
   seq=[['A', 'S', 16], ['S', 'F', 14, ['V']], ['F', 'A', 16], ['A', 'F', 16], ['F', 'S', 14, ['V']], ['S', 'A', 16]],
   spec=('Aufrecht, Kurzhanteln neben den Oberschenkeln.', {'A': 'Arme hängen.', 'S': 'Arme seitlich auf Schulterhöhe.', 'V': 'Arme auf Schulterhöhe auf dem Weg zwischen Seite und vorn.',
                                                         'F': 'Arme vorn auf Schulterhöhe.'}, 'Arme bleiben oben gestreckt, während sie zwischen Seite und vorn wechseln.'))
raise_('m-scaption', HANG, (0.45, -0.02, 0.47), (-0.4, 0, 1), spec=('Aufrecht, leichte Gewichte in den hängenden Händen, Daumen nach oben.',
                                                                   {'A': 'Arme hängen.', 'B': 'Gestreckte Arme etwa 30 Grad vor der Seitebene bis auf Schulterhöhe.'}, 'Daumen zeigen nach oben.'))
_a = arms(STAND, STAND_AN, HANG, P_BACK)
_t = arms(STAND, STAND_AN, LAT, P_BACK, near=_a)
_y = arms(STAND, STAND_AN, (0.10, 0.40, 0.50), (-0.5, 0, 1), near=_a)
_i = arms(STAND, STAND_AN, (0.03, 0.57, 0.12), (-0.5, 0, 1), near=_y)
mv('m-tyi', {'A': _a, 'T': _t, 'Y': _y, 'I': _i}, STAND_AN, cam=FACE,
   seq=[['A', 'T', 14], ['T', 'T', 4], ['T', 'A', 12], ['A', 'Y', 14], ['Y', 'Y', 4], ['Y', 'A', 12], ['A', 'I', 14], ['I', 'I', 4], ['I', 'A', 12]],
   spec=('Aufrecht, Füße hüftbreit, Arme hängen.', {'A': 'Arme hängen.', 'T': 'Arme seitlich waagrecht (T).', 'Y': 'Arme schräg 45 Grad nach oben (Y).',
                                                   'I': 'Arme gerade über dem Kopf, dicht beieinander (I).'}, 'Schulterblätter ziehen zusammen; langsam.'))
# Kabel stehend
CABLE_BEHIND = [{'t': 'line', 'from': [0, 0.45, 0.08], 'to': 'hands'}, {'t': 'pullbar', 'len': 0.5},
                {'t': 'box', 'loc': [0, 0.55, 1.05], 'scale': [0.12, 0.08, 1.05], 'color': '#252B3A'}]
raise_('m-cable-front-raise', THIGH, FRT, P_FRT, hold='none', props=CABLE_BEHIND,
       spec=('Mit dem Rücken zur unteren Rolle, Kabel läuft zwischen den Beinen, Stange vor den Oberschenkeln.', FRT_TXT, 'Rumpf schwingt nicht.'))
raise_('m-cable-front-raise-one', (0.10, -0.53, 0.13), FRT, P_FRT, sides='L', hold='none',
       props=[{'t': 'line', 'from': [0.1, 0.45, 0.08], 'to': 'handL'}, {'t': 'handle', 'hand': 'L'},
              {'t': 'box', 'loc': [0.1, 0.55, 1.05], 'scale': [0.12, 0.08, 1.05], 'color': '#252B3A'}],
       spec=('Mit dem Rücken zur unteren Rolle, Griff in der linken Hand, Arm hängt vor dem Körper.', {'A': 'Linker Arm hängt.', 'B': 'Linker Arm vorn auf Schulterhöhe.'},
             'Rechter Arm hängt; Rumpf ruhig.'))
PULLEY_R = lambda z: [{'t': 'line', 'from': [-0.55, -0.05, z], 'to': 'handL'}, {'t': 'handle', 'hand': 'L'},
                      {'t': 'box', 'loc': [-0.65, -0.05, 1.05], 'scale': [0.08, 0.12, 1.05], 'color': '#252B3A'}]
raise_('m-cable-lateral', (0.14, -0.50, -0.06), LAT, sides='L', hold='none', props=PULLEY_R(0.1), cam=FACE,
       spec=('Seitlich zur unteren Rolle (rechts), Griff in der fernen linken Hand vor dem Körper.', {'A': 'Hand vor der rechten Hüfte, Kabel läuft vor dem Körper.',
             'B': 'Linker Arm seitlich auf Schulterhöhe.'}, 'Rumpf neigt sich nicht.'))
raise_('m-cable-lateral-behind', (-0.10, -0.52, 0.10), LAT, sides='L', hold='none', props=PULLEY_R(0.1), cam=FACE,
       spec=('Seitlich zur unteren Rolle (rechts), Kabel läuft hinter dem Rücken zur linken Hand.', {'A': 'Hand hinter der Hüfte.',
             'B': 'Linker Arm seitlich auf Schulterhöhe.'}, 'Rumpf neigt sich nicht.'))
raise_('m-cable-lateral-hip', (0.10, -0.50, 0.02), LAT, sides='L', hold='none', props=PULLEY_R(0.95), cam=FACE,
       spec=('Seitlich zur Kabelrolle auf Hüfthöhe (rechts), Griff in der linken Hand.', {'A': 'Hand vor der Hüfte.', 'B': 'Ellbogen auf Schulterhöhe, Arm leicht gebeugt; kurz gehalten.'},
             'Rumpf neigt sich nicht.'))
raise_('m-cable-cross-raise', (0.16, -0.48, -0.08), (0.30, -0.02, 0.62), (-0.4, 0, 1), sides='L', hold='none', props=PULLEY_R(0.1),
       spec=('Rechts neben der unteren Rolle, linke Hand greift quer vor dem Körper, rechte Hand hält das Gerät.', {'A': 'Linke Hand vor der rechten Hüfte.',
             'B': 'Linker Arm quer über den Körper nach außen bis auf Schulterhöhe.'}, 'Rücken aufrecht; kurz gehalten.'))

# ---------- Vorgebeugt, Bauchlage und Brust gestützt: hintere Schulter ----------
H_HANG = (0.55, 0.0, 0.2)            # Arme hängen senkrecht (Rumpf vorgebeugt: front zeigt nach unten)
H_OUT = (0.04, 0.0, 0.72)            # Arme seitlich auf Höhe des Rückens
P_H = (0.4, 0.6, 0.6)                # Ellbogen leicht gebeugt Richtung Kopf und außen
REAR_TXT = {'A': 'Arme hängen senkrecht unter den Schultern.', 'B': 'Arme seitlich bis auf Schulterhöhe gehoben; kurz gehalten.'}
raise_('m-rear-raise-hinge', H_HANG, H_OUT, P_H, body=HINGE, cam=HIGH, spec=(
    'Aus der Hüfte vorgebeugt, Rücken gerade und fast waagrecht, Knie leicht gebeugt, Kurzhanteln hängen.', REAR_TXT, 'Rumpf bleibt vorgebeugt und ruhig.'))
TABLE = [{'t': 'box', 'loc': [0, -0.72, 0.42], 'scale': [0.35, 0.25, 0.42], 'color': '#252B3A'}]
INC_BENCH_FRONT = [pad([0, -0.62, 0.62], [0.16, 0.05, 0.45], rot=-40),
                   {'t': 'box', 'loc': [0, -0.55, 0.22], 'scale': [0.12, 0.2, 0.22], 'color': '#252B3A'}]
raise_('m-rear-raise-head-bench', H_HANG, H_OUT, P_H, body=merge(HINGE, head(70)), cam=HIGH, props=INC_BENCH_FRONT, spec=(
    'Vorgebeugt vor einer Schrägbank, Stirn liegt auf der Bank, Rücken gerade, Kurzhanteln hängen.', REAR_TXT, 'Stirn bleibt auf der Bank.'))
SEAT_BENT45 = both_stand(merge(torso(45, head=30), leg(85, 0, spread=10)), SEAT_AN, [0.18, -0.38, 0.09], [0.3, -1, 0.4])
SEAT_BENT75 = both_stand(merge(torso(72, head=45), leg(85, 0, spread=6)), SEAT_AN, [0.1, -0.38, 0.09], [0.3, -1, 0.4])
raise_('m-rear-raise-seat45', H_HANG, H_OUT, P_H, body=SEAT_BENT45, an=SEAT_AN, ground='none', cam=HIGH, props=BENCH_END, spec=(
    'Sitzend am Ende einer Bank, Oberkörper etwa 45 Grad vorgebeugt, Kurzhanteln neben den Füßen.',
    {'A': 'Arme hängen.', 'B': 'Arme seitlich auf Schulterhöhe; 2 s gehalten.'}, 'Oberkörper bleibt vorgebeugt.', BANKS))
raise_('m-rear-raise-seat75', H_HANG, H_OUT, P_H, body=SEAT_BENT75, an=SEAT_AN, ground='none', cam=HIGH, props=BENCH_END, spec=(
    'Sitzend am Ende einer Bank, Beine zusammen, Oberkörper mit geradem Rücken weit vorgebeugt, Hanteln hinter den Waden.',
    REAR_TXT, 'Oberkörper bleibt vorgebeugt.', BANKS))
# Bauchlage auf der Flachbank (Kopf über dem Bankende) und Brust gestützt auf der Schrägbank
PRONE_AN = ['root', [0, 0.1, 0.55]]
PRONE = tilt(merge(torso(0, head=-10), leg(0)), gx=90)
PRONE_BENCH = [bench(y0=-0.5, y1=1.0, top=0.42)]
PRONE_CAM = {'cam': [2.6, -2.4, 1.6], 'target': [0, -0.3, 0.45], 'lens': 44}
PRONE15 = tilt(merge(torso(0, head=-10), leg(0)), gx=75)
PRONE15_AN = ['root', [0, 0.1, 0.62]]
PRONE15_BENCH = [pad([0, -0.2, 0.62], [0.15, 0.05, 0.7], rot=75), {'t': 'box', 'loc': [0, 0.1, 0.25], 'scale': [0.12, 0.3, 0.25], 'color': '#252B3A'}]
FREE_HOLD = (0.40, 0.05, 0.10)       # freie Hand hält das Bankbein
for mid, body, an, props, txt in (('m-rear-raise-prone', PRONE, PRONE_AN, PRONE_BENCH, 'flachen Bank'),
                                  ('m-rear-raise-prone15', PRONE15, PRONE15_AN, PRONE15_BENCH, 'leicht schrägen Bank (etwa 15 Grad)')):
    raise_(mid, (0.50, 0.0, 0.2), H_OUT, P_H, body=body, an=an, ground='none', cam=PRONE_CAM, props=props,
           spec=(f'Bäuchlings auf einer {txt}, Kurzhanteln im Neutralgriff hängen, Ellbogen leicht gebeugt.', REAR_TXT, 'Brust bleibt auf der Bank.',
                 'Brust und Becken liegen auf der Bank auf; nichts sinkt ein.'))
    _a = arms(body, an, FREE_HOLD, (0.3, 0.6, 0.6), tr=(0.50, 0.0, 0.2), poler=P_H)
    _b = arms(body, an, FREE_HOLD, (0.3, 0.6, 0.6), tr=H_OUT, poler=P_H, near=_a)
    mv(mid + '-one', {'A': _a, 'B': _b}, an, cam=PRONE_CAM, hold='R', props=props, ground='none', seq=UPH,
       spec=(f'Bäuchlings auf einer {txt}, Kurzhantel rechts im Neutralgriff, linke Hand hält das Bankbein.',
             {'A': 'Rechter Arm hängt.', 'B': 'Rechter Arm seitlich bis auf Schulterhöhe, senkrecht zum Rumpf; 1 s gehalten.'},
             'Linke Hand bleibt am Bankbein.', 'Brust und Becken liegen auf der Bank auf.'))
INC_AN = ['root', [0, 0.42, 0.92]]
INC_PRONE = both_stand(tilt(merge(torso(0, head=-15), leg(0)), gx=48), INC_AN, [0.13, 0.95, 0.172], [0, -0.4, -1], foot=[0, -0.5, -1])


def pad_under(body, an, back=0.30, depth=0.13, length=0.46):
    """Polster unter der Brust entlang des Rumpfs (Bauchlage auf der Schrägbank)."""
    import math
    O, u, n, x = chest_frame(body, an)
    c = [O[i] + n[i] * depth - u[i] * back for i in range(3)]
    r = math.degrees(math.atan2(-u[1], u[2]))
    return [pad(c, [0.16, 0.05, length], rot=r),
            {'t': 'box', 'loc': [0, c[1] + 0.25, (c[2] - 0.3) / 2], 'scale': [0.12, 0.12, (c[2] - 0.3) / 2], 'color': '#252B3A'}]


INC_PRONE_BENCH = pad_under(INC_PRONE, INC_AN)
INC_KW = dict(an=INC_AN, body=INC_PRONE, ground='clamp', cam=HIGH, props=INC_PRONE_BENCH)
INC_BODEN = 'Brust und Bauch liegen auf der Schrägbank, Fußballen am Boden; nichts sinkt ein.'
raise_('m-reverse-fly-incline', (0.55, 0.0, 0.17), H_OUT, P_H, **INC_KW, spec=(
    'Bäuchlings auf der Schrägbank (etwa 30 bis 45 Grad), Brust und Bauch an der Lehne, Kurzhanteln mit leicht gebeugten Armen vor dem Körper.',
    REAR_TXT, 'Brust bleibt an der Bank, Ellbogenwinkel bleibt gleich.', INC_BODEN))
raise_('m-y-raise-incline', (0.55, 0.0, 0.17), (0.25, 0.45, 0.40), (0.3, 0.2, 1), **INC_KW, spec=(
    'Bäuchlings auf der Schrägbank, Kurzhanteln hängen, Daumen nach oben.', {'A': 'Arme hängen.', 'B': 'Gestreckte Arme nach vorn oben und außen in ein Y gehoben.'},
    'Brust bleibt an der Bank.', INC_BODEN))
_a = arms(INC_PRONE, INC_AN, (0.55, 0.0, 0.17), P_H)
_b = arms(merge(INC_PRONE, side('clav', [0, 0, 22])), INC_AN, (0.55, 0.0, 0.17), P_H, near=_a)
mv('m-retract-incline', {'A': _a, 'B': _b}, INC_AN, cam=HIGH, hold='both', props=INC_PRONE_BENCH, seq=UPH,
   spec=('Bäuchlings auf der Schrägbank, Arme gestreckt hängend, Handflächen zueinander.', {'A': 'Arme hängen, Schulterblätter gelöst.',
         'B': 'Schulterblätter zusammengezogen, Arme bleiben gestreckt; 1 s gehalten.'}, 'Arme beugen nicht.', INC_BODEN))
raise_('m-front-raise-incline-prone', (0.55, 0.0, 0.17), (0.25, 0.50, 0.17), (0.3, 0.2, 1), **INC_KW, spec=(
    'Bäuchlings auf der Schrägbank, Langhantel im Obergriff hängt mit gestreckten Armen.', {'A': 'Stange hängt senkrecht.',
    'B': 'Stange mit gestreckten Armen vor den Kopf gehoben.'}, 'Arme bleiben gestreckt.', INC_BODEN))
_a = arms(INC_PRONE, INC_AN, (0.20, -0.05, 0.17), (0.3, -1, 0.4))
_b = arms(INC_PRONE, INC_AN, (0.38, 0.40, 0.17), (0.3, -1, 0.4), near=_a)
mv('m-anti-gravity-press', {'A': _a, 'B': _b}, INC_AN, cam=HIGH, hold='both', props=INC_PRONE_BENCH, seq=UP,
   spec=('Bäuchlings auf der Schrägbank, Langhantel mit einem Reverse Curl nah an die Brust gebracht.',
         {'A': 'Stange nah an der Brust, Ellbogen gebeugt.', 'B': 'Stange vor dem Kopf nach vorn gedrückt, Arme gestreckt und etwa waagrecht.'},
         'Brust bleibt an der Bank.', INC_BODEN))
# Maschine (Reverse Butterfly): Gesicht zum Polster
REV_PAD = [seat(y=0.1, top=0.44), pad([0, -0.28, 1.05], [0.15, 0.05, 0.3]), {'t': 'box', 'loc': [0, -0.4, 0.5], 'scale': [0.1, 0.1, 0.5], 'color': '#252B3A'}] + [
    {'t': 'line', 'from': [sx * 0.1, -0.5, 1.45], 'to': 'hand' + s, 'r': 0.02} for s, sx in (('L', 1), ('R', -1))] + HANDLES
raise_('m-reverse-pec-deck', (0.52, 0.0, 0.08), (0.02, 0.0, 0.70), P_BACK, body=UPRIGHT, an=SEAT_AN, ground='none', cam=HIGH, hold='none',
       props=REV_PAD, seq=UPH, spec=('Sitzend mit der Brust am Polster des Butterfly-Geräts, Griffe vorn auf Schulterhöhe, Arme fast gestreckt.',
                                     {'A': 'Hände vorn zusammen.', 'B': 'Arme im Halbkreis nach außen und hinten bis auf Höhe des Körpers; kurz gehalten.'},
                                     'Brust bleibt am Polster, Ellbogenwinkel bleibt gleich.', 'Gesäß auf dem Sitz, Füße am Boden.'))
HIGH_CROSS = [{'t': 'line', 'from': [-sx * 0.8, -0.15, 2.0], 'to': 'hand' + s} for s, sx in (('L', 1), ('R', -1))] + [
    {'t': 'box', 'loc': [sx * 0.88, -0.15, 1.05], 'scale': [0.08, 0.12, 1.05], 'color': '#252B3A'} for sx in (-1, 1)] + HANDLES
raise_('m-cable-rear-fly', (0.45, 0.0, -0.10), (0.02, 0.0, 0.72), P_BACK, hold='none', props=HIGH_CROSS, cam=HIGH, spec=(
    'Zwischen zwei hohen Kabelrollen, linke Hand hält das rechte Kabel, rechte Hand das linke; Hände vor dem Körper gekreuzt.',
    {'A': 'Arme vor dem Körper gekreuzt.', 'B': 'Gestreckte Arme nach hinten außen auseinander; kurz gehalten.'}, 'Rumpf bleibt ruhig.'))
raise_('m-cable-rear-fly-one', (0.42, 0.0, -0.10), (0.02, 0.0, 0.72), P_BACK, sides='L', hold='none', props=PULLEY_R(1.4), cam=FACE, spec=(
    'Seitlich zur Kabelrolle (Schulterhöhe, rechts), Griff in der linken Hand vor dem Körper.',
    {'A': 'Linke Hand vor der rechten Schulter.', 'B': 'Leicht gebeugter Arm im weiten Bogen nach außen und hinten.'}, 'Rumpf dreht nicht mit.'))
BAND_HANDS = [{'t': 'line', 'from': 'handL', 'to': 'handR', 'band': True, 'r': 0.008}]
raise_('m-band-pull-apart', (0.55, 0.0, 0.15), (0.02, 0.0, 0.72), P_BACK, hold='none', props=BAND_HANDS, cam=FACE, seq=UPH, spec=(
    'Aufrecht, Band mit beiden Händen, Arme gestreckt vor der Brust.', {'A': 'Arme vorn, Band locker gespannt.', 'B': 'Arme seitlich auseinander, Band an der Brust; kurz gehalten.'},
    'Ellbogen bleiben gestreckt, Schultern hinten.'))
_a = arms(STAND, STAND_AN, (0.27, -0.29, 0.17), (-1, -0.5, 0.3))
_b = arms(STAND, STAND_AN, (0.14, -0.29, 0.42), (-1, -0.5, 0.3), near=_a)
mv('m-band-er-both', {'A': _a, 'B': _b}, STAND_AN, cam=FACE, props=BAND_HANDS, seq=UPH,
   spec=('Aufrecht, Band in beiden Händen vor dem Bauch, Ellbogen 90 Grad an den Seiten.', {'A': 'Hände vor dem Bauch.',
         'B': 'Unterarme nach außen gedreht, Band gedehnt, Ellbogen bleiben an den Seiten; 1 bis 2 s gehalten.'}, 'Ellbogen bleiben am Körper.'))

# ---------- Rudern zur hinteren Schulter, Face Pulls, hohes Ziehen ----------
raise_('m-rear-delt-row', H_HANG, (0.22, 0.0, 0.42), (-1, 0.0, 0.6), body=HINGE, cam=HIGH, seq=UP, spec=(
    'Aus der Hüfte vorgebeugt, Rücken fast waagrecht, Knie leicht gebeugt, Gewicht hängt.',
    {'A': 'Arme hängen.', 'B': 'Ellbogen seitlich nach außen gehoben, bis die Oberarme waagrecht sind (Rumpf und Arme bilden ein T).'},
    'Rumpf bleibt vorgebeugt.'))
raise_('m-rear-delt-row-wide', (0.55, 0.0, 0.33), (0.10, 0.04, 0.36), (-1, 0.0, 0.8), body=HINGE, cam=HIGH, seq=UP, spec=(
    'Vorgebeugt, Rücken waagrecht, Langhantel weit im Obergriff, Ellbogen nach außen.',
    {'A': 'Arme hängen.', 'B': 'Stange zur oberen Brust gezogen, Oberarme senkrecht zum Rumpf.'}, 'Rumpf bleibt waagrecht.'))
raise_('m-bent-face-pull', H_HANG, (0.12, 0.28, 0.22), (-1, 0.3, 1), body=HINGE, cam=HIGH, seq=UPH, spec=(
    'Aus der Hüfte vorgebeugt, Kurzhanteln hängen.', {'A': 'Arme hängen.', 'B': 'Hanteln mit hohen, weiten Ellbogen zum Gesicht gezogen, Schulterblätter zusammen.'},
    'Rumpf bleibt vorgebeugt.'))
raise_('m-bent-high-pull', (0.45, -0.25, 0.15), (0.16, 0.02, 0.20), (-0.6, 0.5, 1), body=HALF, cam=HIGH, seq=UP, spec=(
    'Leicht vorgebeugt, Kurzhanteln vor den Oberschenkeln.', {'A': 'Arme hängen.', 'B': 'Hanteln zur Brust gezogen, Ellbogen so hoch wie möglich.'},
    'Rumpf bleibt leicht vorgebeugt.'))
_a = arms(merge(HINGE, head(70)), STAND_AN, H_HANG, P_H)
_b = arms(merge(HINGE, head(70)), STAND_AN, (0.26, 0.0, 0.45), (-1, 0, 0.3), near=_a)
_c = arms(merge(HINGE, head(70)), STAND_AN, (0.0, 0.26, 0.45), (-0.3, -1, 0.5), near=_b)
mv('m-row-external-rotation', {'A': _a, 'B': _b, 'C': _c}, STAND_AN, cam=HIGH, props=TABLE,
   seq=[['A', 'B', 16], ['B', 'C', 16], ['C', 'C', 6], ['C', 'B', 16], ['B', 'A', 16]],
   spec=('Aus der Hüfte vorgebeugt, Stirn auf einem Tisch, Rücken gerade, Arme hängen.', {'A': 'Arme hängen.',
         'B': 'Ellbogen seitlich auf Schulterhöhe, Unterarme zeigen senkrecht nach unten.', 'C': 'Unterarme nach vorn oben gedreht, so weit es geht.'},
         'Stirn bleibt am Tisch, Ellbogen bleiben auf Schulterhöhe.'))
HIGH_PULL_LOW = merge(torso(45, head=20), leg(35, -25, spread=6))
_a = arms(HIGH_PULL_LOW, STAND_AN, (0.55, -0.05, 0.22), (-0.3, 0.6, 1))
_b = arms(merge(STAND, head(-6)), STAND_AN, (0.14, 0.0, 0.22), (-0.3, 0.6, 1), near=_a)
mv('m-high-pull', {'A': _a, 'B': _b}, STAND_AN, cam=FRONT, hold='both', seq=[['A', 'B', 10], ['B', 'B', 6], ['B', 'A', 20], ['A', 'A', 8]],
   spec=('Langhantel knapp unter den Knien, Rücken gerade, Hüfte und Knie gebeugt.', {'A': 'Stange unter den Knien.',
         'B': 'Hüfte und Knie explosiv gestreckt, Stange mit hohen Ellbogen auf Schulterhöhe gezogen.'}, 'Stange bleibt nah am Körper.'))
SUMO_LOW = merge(torso(35, head=10), leg(70, -30, spread=18))
_a = arms(SUMO_LOW, STAND_AN, (0.55, -0.05, 0.03), (-0.3, 0.6, 1))
_b = arms(WIDE, STAND_AN, (0.14, 0.02, 0.04), (-0.3, 0.6, 1), near=_a)
mv('m-sumo-high-pull', {'A': _a, 'B': _b}, STAND_AN, cam=FRONT, extra={'axis': 'z'}, hold='both',
   seq=[['A', 'B', 12], ['B', 'B', 6], ['B', 'A', 20], ['A', 'A', 6]],
   spec=('Breiter Stand, Kettlebell zwischen den Füßen, beide Hände am Griff, Hüfte weit nach hinten, Brust hoch.',
         {'A': 'Kettlebell am Boden, Hüfte und Knie gebeugt.', 'B': 'Beine gestreckt, Kettlebell bis unter das Kinn, Ellbogen hoch.'}, 'Brust bleibt oben.'))
FACE_HIGH = [{'t': 'line', 'from': [0, -1.1, 1.85], 'to': 'hands'}, {'t': 'box', 'loc': [0, -1.2, 1.05], 'scale': [0.12, 0.08, 1.05], 'color': '#252B3A'}] + HANDLES
FACE_BAND = [{'t': 'line', 'from': [0, -1.1, 1.62], 'to': 'hand' + s, 'band': True, 'r': 0.008} for s in 'LR'] + [
    {'t': 'box', 'loc': [0, -1.15, 1.0], 'scale': [0.05, 0.05, 1.0], 'color': '#252B3A'}]
for mid, props, txt in (('m-face-pull-cable', FACE_HIGH, 'Gesicht zu einer hohen Kabelrolle mit Seil'),
                        ('m-face-pull-band', FACE_BAND, 'Band auf Gesichtshöhe vor dem Körper befestigt')):
    raise_(mid, (0.52, 0.08, 0.10), (0.08, 0.16, 0.30), P_BACK, polb=(-0.6, 0.3, 1), hold='none', props=props, cam=HIGH, seq=UPH, spec=(
        f'Aufrecht, {txt}, Arme gestreckt nach vorn.', {'A': 'Arme gestreckt nach vorn oben.',
        'B': 'Hände neben dem Gesicht auseinander, Ellbogen hoch und weit außen, Oberarme etwa waagrecht.'}, 'Rumpf lehnt sich nicht zurück.'))

# ---------- Aufrechtes Rudern ----------
UPR_TXT = {'A': 'Arme gestreckt, Gewicht vor den Oberschenkeln.', 'B': 'Gewicht dicht am Körper bis unter das Kinn, Ellbogen höher als die Hände; kurz gehalten.'}
raise_('m-upright-row', (0.13, -0.53, 0.10), (0.13, 0.06, 0.10), (0.1, 0.6, 1), seq=UPH, spec=(
    'Aufrecht, Gewicht im Obergriff vor den Oberschenkeln, Hände etwas enger als schulterbreit.', UPR_TXT, 'Rumpf bleibt aufrecht.'))
raise_('m-upright-row-smith', (0.13, -0.53, 0.14), (0.13, 0.06, 0.14), (0.1, 0.6, 1), hold='none', props=BAR + SMITH, seq=UPH, spec=(
    'Aufrecht an der Multipresse, Stange im Obergriff schulterbreit vor den Oberschenkeln.', UPR_TXT, 'Stange läuft senkrecht in der Führung.'))
raise_('m-upright-row-band', (0.13, -0.53, 0.10), (0.13, 0.06, 0.10), (0.1, 0.6, 1), hold='none', props=HANDLES + BAND_FEET, seq=UPH, spec=(
    'Aufrecht auf dem Band, Griffe im Obergriff vor den Oberschenkeln.', UPR_TXT, 'Füße bleiben auf dem Band.'))
raise_('m-upright-row-db', (0.05, -0.55, 0.19), (0.06, 0.02, 0.24), (0.1, 0.6, 1), seq=UPH, spec=(
    'Aufrecht, Kurzhanteln neben den Oberschenkeln, Handflächen nach hinten.', {'A': 'Hanteln neben den Oberschenkeln.',
    'B': 'Hanteln seitlich am Körper fast bis auf Kinnhöhe, Ellbogen höher als die Unterarme.'}, 'Rumpf bleibt aufrecht.'))
raise_('m-upright-row-one', (0.13, -0.53, 0.05), (0.12, 0.06, 0.06), (0.1, 0.6, 1), sides='R', hold='R', body=merge(STAND, HIP_L), seq=UPH, spec=(
    'Aufrecht, Gewicht in der rechten Hand vor dem Oberschenkel, linke Hand an der Hüfte.', {'A': 'Rechter Arm gestreckt.',
    'B': 'Gewicht dicht am Körper bis unter das Kinn, Ellbogen hoch.'}, 'Rumpf dreht nicht.'))

# ---------- Schulterheben (Shrugs) und Schulterblätter ----------
ELEV = side('clav', [0, -24])
RETR = side('clav', [0, 0, 22])          # Schulterblätter zurück (Ende des Schlüsselbeins nach hinten)
PROTR = side('clav', [0, 0, -20])


def shrug(mid, t, pole=(0.3, -0.2, 1), body=STAND, an=STAND_AN, change=ELEV, hold='both', props=None, cam=FRONT, ground='clamp',
          spec=None, extra=None, sides='LR'):
    pa = arms(body, an, t, pole, sides=sides)
    pb = arms(merge(body, change), an, t, pole, sides=sides, near=pa)
    mv(mid, {'A': pa, 'B': pb}, an, cam=cam, hold=hold, props=props, ground=ground, seq=UPH, spec=spec, extra=extra)


SHRUG_TXT = {'A': 'Schultern unten, Arme gestreckt.', 'B': 'Schultern so hoch wie möglich zu den Ohren gezogen; 1 s gehalten.'}
shrug('m-shrug-front', (0.13, -0.55, 0.22), spec=('Aufrecht, Langhantel im Obergriff knapp weiter als schulterbreit vor den Oberschenkeln.', SHRUG_TXT,
                                                  'Arme bleiben gestreckt; nur die Schultern bewegen sich.'))
shrug('m-shrug-side', HANG, cam=FACE, spec=('Aufrecht, Gewichte neben dem Körper, Handflächen zum Körper.', SHRUG_TXT, 'Arme bleiben gestreckt.'))
shrug('m-shrug-behind', (-0.10, -0.55, 0.22), cam={'cam': [2.4, 2.9, 1.9], 'target': [0, 0, 1.0], 'lens': 46}, spec=(
    'Aufrecht, Langhantel hinter dem Körper im Obergriff, Hände etwas weiter als schulterbreit.', SHRUG_TXT, 'Arme bleiben gestreckt.'))
shrug('m-shrug-smith', (0.13, -0.55, 0.22), hold='none', props=BAR + SMITH, spec=(
    'Aufrecht an der Multipresse, Stange im Obergriff vor den Oberschenkeln.', SHRUG_TXT, 'Stange läuft senkrecht in der Führung.'))
shrug('m-shrug-smith-behind', (-0.10, -0.55, 0.22), hold='none', props=BAR + [dict(p, loc=[p['loc'][0], 0.22, p['loc'][2]]) for p in SMITH],
      cam={'cam': [2.4, 2.9, 1.9], 'target': [0, 0, 1.0], 'lens': 46}, spec=(
          'Aufrecht, Stange der Multipresse hinter dem Körper, Obergriff schulterbreit.', SHRUG_TXT, 'Stange läuft in der Führung.'))
shrug('m-shrug-cable', (0.22, -0.50, 0.22), hold='none', props=[{'t': 'line', 'from': [0, -0.45, 0.1], 'to': 'hands'}, {'t': 'pullbar', 'len': 0.5},
                                                                 {'t': 'box', 'loc': [0, -0.55, 1.05], 'scale': [0.12, 0.08, 1.05], 'color': '#252B3A'}],
      spec=('Aufrecht dicht vor der unteren Kabelrolle, Stange im Obergriff mit gestreckten Armen vor dem Körper.', SHRUG_TXT, 'Arme bleiben gestreckt.'))
shrug('m-shrug-lever', HANG, hold='none', cam=FACE, props=HANDLES + [
    {'t': 'line', 'from': {'at': 'hand' + s, 'off': [0, 0.5, 0]}, 'to': 'hand' + s, 'r': 0.025} for s in 'LR'], spec=(
    'Zwischen den Griffen des Hebelgeräts aufgerichtet, Arme gestreckt neben dem Körper.', SHRUG_TXT, 'Arme bleiben gestreckt, Bewegung senkrecht.'))
shrug('m-silverback-shrug', (0.55, 0.0, 0.24), body=merge(torso(45, head=20), leg(12, -10, spread=6)), change=RETR, cam=HIGH, spec=(
    'Aus der Hüfte vorgebeugt, Knie leicht gebeugt, Rücken gerade, Langhantel knapp weiter als schulterbreit hängt vor dem Körper.',
    {'A': 'Schulterblätter gelöst.', 'B': 'Schulterblätter zusammengezogen; kurz gehalten.'}, 'Arme bleiben gestreckt.'))
shrug('m-cable-retract-seat', (0.52, -0.08, 0.15), (0.2, -1, 0.5), body=merge(torso(-4, head=-2), leg(90, 70, -20, spread=10)),
      an=['root', [0, 0, 0.55]], change=RETR, hold='none', ground='none', cam=HIGH,
      props=[seat(y=0.0, top=0.44, depth=0.25), {'t': 'line', 'from': [0, -1.1, 0.55], 'to': 'hands'}, {'t': 'pullbar', 'len': 0.5},
             {'t': 'box', 'loc': [0, -1.2, 0.6], 'scale': [0.15, 0.08, 0.6], 'color': '#252B3A'}],
      spec=('Aufrecht am Kabelrudergerät sitzend, Griff mit gestreckten Armen vor dem Körper.', {'A': 'Schulterblätter nach vorn gelöst.',
            'B': 'Schultern nach hinten, Schulterblätter zusammengezogen; kurz gehalten.'}, 'Arme beugen nicht.', 'Gesäß auf dem Sitz, Füße an den Stützen.'))
shrug('m-retract-band-arm', (0.30, -0.26, 0.24), (-1, -0.6, 0.4), sides='L', body=merge(STAND, side('upperarm', [0, -6], 'R'), side('forearm', [0, -6], 'R'),
      side('hand', [0, -6], 'R')), change=side('clav', [0, 0, 22], 'L'), hold='none', cam=HIGH,
      props=[{'t': 'line', 'from': [0.2, -1.0, 1.35], 'to': {'at': 'forearmL', 'off': [0, 0, 0]}, 'band': True, 'r': 0.008},
             {'t': 'box', 'loc': [0.2, -1.05, 1.0], 'scale': [0.05, 0.05, 1.0], 'color': '#252B3A'}],
      spec=('Band auf Schulterhöhe befestigt, Schlaufe um den linken Oberarm über dem Ellbogen, Band gespannt.',
            {'A': 'Schulter nach vorn gezogen.', 'B': 'Ellbogen und Schulter nach hinten, Schulterblatt zur Wirbelsäule.'}, 'Rumpf dreht nicht.'))

# ---------- Rotatorenmanschette ----------
ELB = 0.29                                    # Ellbogen am Körper: Unterarm etwa 0,26 lang
ER_IN = (0.25, -ELB, 0.02)                    # Hand vor dem Bauch (Unterarm quer)
ER_FWD = (0.27, -ELB, 0.19)                   # Unterarm zeigt nach vorn
ER_OUT = (0.12, -ELB, 0.42)                   # Unterarm nach außen gedreht
P_ELB = (-1, -0.6, 0.4)
STAND_LDOWN = merge(STAND, LEFT_DOWN)
for mid, a, b, frm, band, txt, pose_txt in (
        ('m-er-stand-cable', ER_IN, ER_OUT, [0.75, -0.05, 1.02], False, 'Linke Seite zur Kabelrolle auf Ellbogenhöhe, Griff in der rechten Hand',
         {'A': 'Unterarm quer vor dem Bauch.', 'B': 'Unterarm nach außen gedreht (Rückhand), Ellbogen bleibt an der Seite.'}),
        ('m-er-stand-band', ER_IN, ER_OUT, [0.75, -0.05, 1.02], True, 'Linke Seite zum Band auf Ellbogenhöhe, Bandende in der rechten Hand',
         {'A': 'Unterarm quer vor dem Bauch.', 'B': 'Unterarm nach außen gedreht (Rückhand), Ellbogen bleibt an der Seite.'}),
        ('m-ir-stand-cable', ER_OUT, ER_IN, [-0.75, -0.05, 1.02], False, 'Rechte Seite zur Kabelrolle auf Ellbogenhöhe, Griff in der rechten Hand',
         {'A': 'Unterarm nach außen gedreht.', 'B': 'Unterarm nach innen quer vor den Bauch gedreht (Vorhand), Ellbogen bleibt an der Seite.'}),
        ('m-ir-stand-band', ER_OUT, ER_IN, [-0.75, -0.05, 1.02], True, 'Rechte Seite zum Band auf Ellbogenhöhe, Bandende in der rechten Hand',
         {'A': 'Unterarm nach außen gedreht.', 'B': 'Unterarm nach innen quer vor den Bauch gedreht (Vorhand), Ellbogen bleibt an der Seite.'})):
    props = [{'t': 'line', 'from': frm, 'to': 'handR', 'band': band, **({'r': 0.008} if band else {})},
             {'t': 'box', 'loc': [frm[0] * 1.1, frm[1], 1.0 if band else 1.05], 'scale': [0.05, 0.05, 1.0] if band else [0.08, 0.12, 1.05], 'color': '#252B3A'}]
    if not band:
        props.append({'t': 'handle', 'hand': 'R'})
    raise_(mid, a, b, P_ELB, sides='R', body=STAND_LDOWN, hold='none', props=props, cam=HIGH_R if frm[0] > 0 else HIGH, seq=UPH,
           spec=(f'Aufrecht, {txt}, rechter Ellbogen 90 Grad gebeugt fest an der Seite.', pose_txt, 'Ellbogen bleibt am Körper, Rumpf dreht nicht.'))
_a = arms(STAND_LDOWN, STAND_AN, ER_FWD, P_ELB, sides='R')
_o = arms(STAND_LDOWN, STAND_AN, ER_OUT, P_ELB, sides='R', near=_a)
_i = arms(STAND_LDOWN, STAND_AN, ER_IN, P_ELB, sides='R', near=_a)
mv('m-rotations-db', {'A': _a, 'O': _o, 'I': _i}, STAND_AN, cam=HIGH, hold='R',
   seq=[['A', 'O', 16], ['O', 'A', 14], ['A', 'I', 16], ['I', 'A', 14], ['A', 'A', 4]],
   spec=('Aufrecht, Kurzhantel rechts, Ellbogen 90 Grad an der Seite, Unterarm zeigt nach vorn.',
         {'A': 'Unterarm nach vorn.', 'O': 'Unterarm nach außen gedreht.', 'I': 'Unterarm nach innen vor den Bauch gedreht.'}, 'Ellbogen bleibt am Körper.'))
SIT_SIDE = merge(FLOOR_SIT, leg(90, 90, -10, spread=8))
raise_('m-ir-seat-cable', ER_OUT, ER_IN, P_ELB, sides='R', body=SIT_SIDE, an=FLOOR_SIT_AN, ground='floor', cam=LOW, hold='none',
       props=[{'t': 'line', 'from': [-0.8, -0.05, 0.4], 'to': 'handR'}, {'t': 'handle', 'hand': 'R'},
              {'t': 'box', 'loc': [-0.9, -0.05, 1.05], 'scale': [0.08, 0.12, 1.05], 'color': '#252B3A'}], seq=UP,
       spec=('Seitlich neben der unteren Kabelrolle am Boden sitzend, Beine gestreckt; Griff in der rechten Hand, Ellbogen 90 Grad an der Seite.',
             {'A': 'Unterarm zeigt zur Rolle.', 'B': 'Unterarm nach innen quer vor den Bauch gedreht.'}, 'Ellbogen bleibt an der Seite.',
             'Gesäß und Beine liegen auf dem Boden.'))
# Seitlage am Boden (links unten, Kopf auf dem linken Arm, Knie leicht gebeugt)
SIDE_AN = ['root', [0, 0, 0.17]]
SIDE_LIE = tilt(merge(torso(0, head=0), leg(30, -10), side('upperarm', 175, 'L'), side('forearm', 175, 'L'), side('hand', 175, 'L')), gx=-90, gy=90)
SIDE_KW = dict(an=SIDE_AN, ground='floor', cam=FLOORV, seq=UPH)
raise_('m-er-side-floor', ER_IN, (0.0, -ELB, 0.45), (-1, -0.6, 0.2), sides='R', body=SIDE_LIE, hold='R', **SIDE_KW, spec=(
    'Seitlage links am Boden, Knie leicht gebeugt, Kopf auf dem linken Arm; Kurzhantel in der oberen rechten Hand, Ellbogen 90 Grad an der Seite.',
    {'A': 'Unterarm quer vor dem Bauch.', 'B': 'Unterarm etwa 90 Grad nach oben gedreht.'}, 'Ellbogen bleibt an der Seite.',
    'Körper liegt seitlich auf dem Boden, nichts sinkt ein.'))
SIDE_LIE_R = tilt(merge(torso(0, head=0), leg(30, -10), side('upperarm', [0, -20], 'R'), side('forearm', [0, -20], 'R'), side('hand', [0, -20], 'R')), gx=-90, gy=90)
raise_('m-ir-side-floor', (0.27, -ELB, 0.22), (0.20, -ELB, 0.02), (-1, -0.6, 0.2), sides='L', body=SIDE_LIE_R, hold='L', **SIDE_KW, spec=(
    'Seitlage links am Boden, unterer Oberarm am Körper, Ellbogen 90 Grad, Kurzhantel in der unteren Hand.',
    {'A': 'Unterarm zeigt nach vorn, Hand am Boden.', 'B': 'Unterarm zum Bauch hin nach oben gedreht.'}, 'Ellbogen bleibt am Körper.',
    'Körper liegt seitlich auf dem Boden.'))
# Trizepsstrecken mit Drehung am Kabel (einarmig)
raise_('m-cable-tri-ir', (0.20, 0.0, -0.05), (0.30, -0.45, -0.05), (-0.4, 0.5, 1), sides='R', body=merge(STAND, tside(0, 0), LEFT_DOWN),
       hold='none', props=[{'t': 'line', 'from': [0.55, -0.4, 1.4], 'to': 'handR'}, {'t': 'handle', 'hand': 'R'},
                           {'t': 'box', 'loc': [0.65, -0.45, 1.05], 'scale': [0.08, 0.12, 1.05], 'color': '#252B3A'}], cam=HIGH_R, seq=UP,
       spec=('Kabelrolle auf Höhe der linken Schulter, Griff in der rechten Hand, Ellbogen gebeugt, Körper zum Kabel gedreht.',
             {'A': 'Hand vor der linken Schulter, Ellbogen gebeugt.', 'B': 'Ellbogen quer über den Körper nach unten gestreckt.'}, 'Oberarm bleibt ruhig.'))
raise_('m-cable-tri-er', ER_IN, (-0.05, -0.55, 0.30), P_ELB, sides='R', body=STAND_LDOWN, hold='none',
       props=[{'t': 'line', 'from': [0.75, -0.05, 0.1], 'to': 'handR'}, {'t': 'handle', 'hand': 'R'},
              {'t': 'box', 'loc': [0.85, -0.05, 1.05], 'scale': [0.08, 0.12, 1.05], 'color': '#252B3A'}], cam=HIGH_R, seq=UP,
       spec=('Seitlich zur unteren Rolle (links), Griff in der rechten Hand vor dem Bauch, Ellbogen gebeugt.',
             {'A': 'Hand vor dem Bauch.', 'B': 'Arm nach außen gedreht und gestreckt, Hand seitlich hinter der Hüfte.'}, 'Rumpf dreht nicht.'))

# ---------- Kettlebell: Halo und Pirate Ships ----------
KB_CHEST = (0.20, 0.02, 0.0)
KB_EAR_L = (0.05, 0.20, 0.20)
KB_BEHIND = (-0.12, 0.17, 0.0)
KB_EAR_R = (0.05, 0.20, -0.20)
P_HALO = (0.6, -1, 0.6)


def halo_pose(t, pole=P_HALO, near=None):
    return arms(STAND, STAND_AN, t, pole, tr=(t[0], t[1], -t[2]), poler=pole, near=near, hand=(0, 1, 0), handr=(0, 1, 0))


_c = halo_pose(KB_CHEST)
_l = halo_pose(KB_EAR_L, near=_c)
_b = halo_pose(KB_BEHIND, (0.2, -1, 1), near=_l)
_r = halo_pose(KB_EAR_R, near=_l)
HALO = {'C': _c, 'L': _l, 'B': _b, 'R': _r}
mv('m-kb-halo', HALO, STAND_AN, cam=HIGH, hold='both', extra={'axis': 'z'},
   seq=[['C', 'L', 14], ['L', 'B', 14], ['B', 'R', 14], ['R', 'C', 14], ['C', 'R', 14], ['R', 'B', 14], ['B', 'L', 14], ['L', 'C', 14]],
   spec=('Aufrecht, Füße hüftbreit, Kettlebell kopfüber an den Hörnern vor der Brust, Bauch und Gesäß angespannt.',
         {'C': 'Kettlebell vor der Brust.', 'L': 'Kettlebell am linken Ohr vorbei.', 'B': 'Kettlebell hinter dem Kopf.', 'R': 'Kettlebell am rechten Ohr vorbei.'},
         'Ellbogen bleiben nah am Kopf; erst in eine, dann in die andere Richtung.'))
_o = halo_pose((0.03, 0.55, 0.0), (0.2, -0.3, 1), near=_b)
mv('m-kb-halo-press', dict(HALO, O=_o), STAND_AN, cam=HIGH, hold='both', extra={'axis': 'z'},
   seq=[['C', 'L', 14], ['L', 'B', 14], ['B', 'O', 14], ['O', 'B', 14], ['B', 'R', 14], ['R', 'C', 14]],
   spec=('Aufrecht, Kettlebell kopfüber an den Hörnern vor der Brust.',
         {'C': 'Kettlebell vor der Brust.', 'L': 'Kettlebell am linken Ohr vorbei.', 'B': 'Kettlebell hinter dem Kopf (Pause).',
          'O': 'Ellbogen gestreckt, Kettlebell über dem Kopf, Oberarme neben dem Kopf.', 'R': 'Kettlebell am rechten Ohr vorbei.'},
         'Rippen bleiben unten, Rumpf ruhig.'))
_a = arms(WIDE, STAND_AN, (0.25, -0.50, 0.0), (-0.3, -0.3, 1))
_l = arms(merge(WIDE, {k: [v if isinstance(v, (int, float)) else v[0], 0, 35] for k, v in torso(0).items() if k != 'root'}), STAND_AN,
          (0.55, 0.10, 0.0), (-0.3, -0.3, 1), near=_a)
_r = arms(merge(WIDE, {k: [v if isinstance(v, (int, float)) else v[0], 0, -35] for k, v in torso(0).items() if k != 'root'}), STAND_AN,
          (0.55, 0.10, 0.0), (-0.3, -0.3, 1), near=_a)
mv('m-pirate-ships', {'A': _a, 'L': _l, 'R': _r}, STAND_AN, cam=HIGH, hold='both', extra={'axis': 'z'},
   seq=[['A', 'L', 16], ['L', 'L', 6], ['L', 'A', 14], ['A', 'R', 16], ['R', 'R', 6], ['R', 'A', 14]],
   spec=('Breiter Stand, Kettlebell mit beiden Händen und gestreckten Armen vor der Hüfte.',
         {'A': 'Kettlebell hängt vor der Hüfte.', 'L': 'Rumpf nach links gedreht, Kettlebell auf Kopfhöhe geschwungen; kurz gehalten.',
          'R': 'Rumpf nach rechts gedreht, Kettlebell auf Kopfhöhe.'}, 'Arme bleiben gestreckt, Füße stehen.'))

# ---------- Kabel: Y-Heben, seitlich vorgebeugt, Maschine ----------
LOW_CROSS = [{'t': 'line', 'from': [-sx * 0.75, 0.0, 0.1], 'to': 'hand' + s} for s, sx in (('L', 1), ('R', -1))] + [
    {'t': 'box', 'loc': [sx * 0.83, 0.0, 1.05], 'scale': [0.08, 0.12, 1.05], 'color': '#252B3A'} for sx in (-1, 1)] + HANDLES
raise_('m-cable-y-raise', (0.18, -0.50, -0.04), (0.12, 0.42, 0.50), (-0.5, 0, 1), hold='none', props=LOW_CROSS, cam=HIGH, spec=(
    'Zwischen zwei unteren Kabelrollen, Kabel gekreuzt gegriffen, Hände vor der Hüfte.', {'A': 'Hände gekreuzt vor der Hüfte.',
    'B': 'Gestreckte Arme schräg nach oben außen in ein Y.'}, 'Rumpf bleibt ruhig.'))
raise_('m-cross-body-y', (0.16, -0.48, -0.10), (0.12, 0.42, 0.50), (-0.5, 0, 1), sides='L', hold='none', props=PULLEY_R(0.1), cam=HIGH, spec=(
    'Seitlich zur unteren Rolle (rechts), Griff in der linken Hand vor der rechten Hüfte.', {'A': 'Hand vor der rechten Hüfte.',
    'B': 'Gestreckter Arm quer über den Körper schräg nach oben außen (wie ein Schwert ziehen).'}, 'Rumpf dreht nicht mit.'))
raise_('m-y-pull-cable', (0.18, -0.50, -0.04), (0.14, -0.02, 0.16), (-0.2, 0.6, 1), hold='none', props=LOW_CROSS, cam=HIGH, seq=UP, spec=(
    'Zwischen zwei unteren Kabelrollen, Kabel gekreuzt gegriffen.', {'A': 'Hände vor der Hüfte.', 'B': 'Ellbogen dicht am Körper nach oben gezogen, Hände auf Brusthöhe.'},
    'Rumpf bleibt aufrecht.'))
_bent_seat = both_stand(merge(torso(82, head=50), leg(85, 0, spread=6)), SEAT_AN, [0.12, -0.36, 0.09], [0.3, -1, 0.4])
raise_('m-cable-seat-bent-lateral', (0.55, 0.0, 0.08), H_OUT, P_H, body=_bent_seat, an=SEAT_AN, ground='none', cam=HIGH, hold='none',
       props=BENCH_END + [{'t': 'line', 'from': [-sx * 0.75, -0.25, 0.08], 'to': 'hand' + s} for s, sx in (('L', 1), ('R', -1))] + HANDLES, spec=(
           'Am Ende einer Bank zwischen zwei unteren Kabelrollen sitzend, Oberkörper auf den Oberschenkeln, Kabel gekreuzt unter den Knien.',
           {'A': 'Hände unter den Knien gekreuzt.', 'B': 'Arme seitlich bis auf Schulterhöhe gehoben.'}, 'Oberkörper bleibt auf den Oberschenkeln.', BANKS))
_lknee = merge(HINGE, side('upperarm', [55, -10], 'L'), side('forearm', [10, -10], 'L'), side('hand', [10, -10], 'L'))
raise_('m-cable-bent-lateral-one', (0.55, 0.0, 0.05), H_OUT, P_H, sides='R', body=_lknee, cam=HIGH, hold='none',
       props=[{'t': 'line', 'from': [-0.55, -0.35, 0.1], 'to': 'handR'}, {'t': 'handle', 'hand': 'R'},
              {'t': 'box', 'loc': [-0.65, -0.35, 1.05], 'scale': [0.08, 0.12, 1.05], 'color': '#252B3A'}], spec=(
           'Aus der Hüfte vorgebeugt, Rumpf fast waagrecht, linke Hand auf dem linken Oberschenkel, Griff der unteren Rolle in der rechten Hand.',
           {'A': 'Rechter Arm hängt vor dem Körper.', 'B': 'Rechter Arm seitlich bis auf Schulterhöhe, in Linie mit dem Ohr.'}, 'Rumpf bleibt waagrecht.'))
_a = arms(UPRIGHT, SEAT_AN, (0.26, -0.30, 0.22), (-0.3, -1, 0.3))
_b = arms(UPRIGHT, SEAT_AN, (0.27, 0.0, 0.48), (-0.2, 0, 1), near=_a)
PADS = [{'t': 'line', 'from': {'at': 'upperarm' + s, 'off': [0, 0, 0]}, 'to': {'at': 'upperarm' + s, 'off': [sx * 0.08, 0, 0]}, 'r': 0.05} for s, sx in (('L', 1), ('R', -1))]
mv('m-machine-lateral', {'A': _a, 'B': _b}, SEAT_AN, cam=SEAT_CAM, ground='none', props=SEAT_BACK + PADS + HANDLES, seq=UPH,
   spec=('Sitzend an der Seitheben-Maschine, Oberarme an den Polstern, Ellbogen gebeugt, Griffe gefasst.',
         {'A': 'Arme unten an den Seiten.', 'B': 'Oberarme seitlich bis auf Schulterhöhe gehoben.'}, 'Rücken bleibt an der Lehne.', SITZ))
_body = tilt(merge(STAGGER, HIP_L), gz=-45)
raise_('m-cable-press-around', (0.14, -0.10, 0.20), (0.50, -0.05, -0.12), (-0.4, -1, 0.6), sides='R', body=_body, hold='none', cam=HIGH,
       props=[{'t': 'line', 'from': [-0.45, 0.65, 1.3], 'to': 'handR'}, {'t': 'handle', 'hand': 'R'},
              {'t': 'box', 'loc': [-0.5, 0.75, 1.05], 'scale': [0.08, 0.12, 1.05], 'color': '#252B3A'}], seq=UPH, spec=(
           'Kabel auf Brusthöhe, Rumpf 45 Grad vom Gerät weggedreht, Schrittstellung; Griff rechts, Ellbogen gebeugt am Körper.',
           {'A': 'Griff neben der Brust.', 'B': 'Arm waagrecht im Bogen quer über die Körpermitte gedrückt; Brust angespannt.'}, 'Rumpf dreht nicht mit.'))

# ---------- Bauchlage am Boden: Schulterblätter ----------
PRONE_FLOOR = tilt(merge(torso(0, head=-12), leg(0, 0, 70)), gx=90)
PF_AN = ['root', [0, 0, 0.12]]
PF_KW = dict(an=PF_AN, ground='floor', cam=FLOORV)
PF_BODEN = 'Becken und Beine liegen auf dem Boden; nichts sinkt ein.'
raise_('m-prone-retract', (0.10, 0.0, 0.70), (-0.06, 0.0, 0.70), (0.2, 0.5, 1), body=PRONE_FLOOR, **PF_KW, spec=(
    'Bauchlage, Stirn auf einem Handtuch, Arme gestreckt seitlich ausgebreitet.', {'A': 'Arme liegen am Boden.',
    'B': 'Arme angehoben, Schulterblätter zusammengezogen; 3 s gehalten.'}, 'Stirn bleibt auf dem Handtuch.', PF_BODEN))
_a = arms(PRONE_FLOOR, PF_AN, (0.10, 0.55, 0.20), (0.2, 0, 1))
_v = arms(PRONE_FLOOR, PF_AN, (-0.06, 0.05, 0.72), (0.2, 0.5, 1), near=_a)
_b = arms(PRONE_FLOOR, PF_AN, (-0.06, -0.50, 0.25), (0.2, 0.5, 1), near=_v)
mv('m-reverse-snow-angel', {'A': _a, 'V': _v, 'B': _b}, PF_AN, cam=FLOORV, ground='floor',
   seq=[['A', 'B', 26, ['V']], ['B', 'B', 4], ['B', 'A', 26, ['V']], ['A', 'A', 4]],
   spec=('Bauchlage, Arme gestreckt über den Kopf nach vorn, Beine lang.', {'A': 'Arme vorn über dem Kopf, leicht angehoben.',
         'V': 'Arme seitlich (T), vom Boden abgehoben.', 'B': 'Arme neben der Hüfte.'}, 'Arme bleiben über dem Boden.', PF_BODEN))
UPPER = tilt(merge(torso(0, head=-12, chest=-14), leg(0, 0, 70)), gx=90)
_a = arms(PRONE_FLOOR, PF_AN, (0.12, -0.02, 0.44), (0.3, 0, 1))
_b = arms(merge(UPPER, RETR), PF_AN, (-0.05, -0.02, 0.44), (0.3, 0, 1), near=_a)
mv('m-upper-back-lift', {'A': _a, 'B': _b}, PF_AN, cam=FLOORV, ground='floor', seq=UPH,
   spec=('Bauchlage, Ellbogen 90 Grad gebeugt seitlich neben dem Körper, Unterarme zeigen nach vorn.',
         {'A': 'Arme und Brust liegen.', 'B': 'Brust und Arme angehoben, Schulterblätter zusammengezogen; kurz gehalten.'}, 'Becken bleibt liegen.', PF_BODEN))
def ytw(mid, hold, l_turn=True, txt=''):
    a = arms(HINGE, STAND_AN, H_HANG, P_H)
    y = arms(HINGE, STAND_AN, (0.20, 0.45, 0.40), (0.3, 0.2, 1), near=a)
    t = arms(HINGE, STAND_AN, H_OUT, P_H, near=a)
    w = arms(merge(HINGE, RETR), STAND_AN, (0.20, -0.05, 0.42), (-1, 0, 0.5), near=a)
    poses = {'A': a, 'Y': y, 'T': t, 'W': w}
    seq = [['A', 'Y', 12], ['Y', 'A', 10], ['A', 'T', 12], ['T', 'A', 10], ['A', 'W', 12], ['W', 'A', 10]]
    pose_txt = {'A': 'Arme hängen.', 'Y': 'Gestreckte Arme nach vorn oben (Y).', 'T': 'Arme seitlich (T).', 'W': 'Ellbogen 90 Grad nach hinten gezogen (W).'}
    if l_turn:
        poses['L'] = arms(merge(HINGE, RETR), STAND_AN, (0.0, 0.25, 0.45), (-0.3, -1, 0.5), near=w)
        seq = seq[:-1] + [['W', 'L', 10], ['L', 'L', 4], ['L', 'A', 12]]
        pose_txt['L'] = 'Ellbogen bleiben, Unterarme nach außen gedreht (L).'
    mv(mid, poses, STAND_AN, cam=HIGH, hold=hold, seq=seq,
       spec=(f'Aus der Hüfte vorgebeugt, Rücken gerade{txt}, Daumen nach oben.', pose_txt, 'Schulterblätter in jeder Stellung zusammenziehen; langsam.'))


ytw('m-ytwl', 'both', True, ', leichte Kurzhanteln')
ytw('m-ytw', 'none', False)
_free = merge(HALF, side('upperarm', [35, -10], 'L'), side('forearm', [5, -10], 'L'), side('hand', [5, -10], 'L'))
_a = arms(_free, STAND_AN, (0.55, -0.02, 0.2), (0.3, 0.3, 1), sides='R')
_b = arms(merge(_free, RETR), STAND_AN, (0.28, 0.50, 0.25), (0.3, 0.3, 1), sides='R', near=_a)
mv('m-trap3-raise', {'A': _a, 'B': _b}, STAND_AN, cam=HIGH_R, seq=UPH,
   spec=('Aus der Hüfte vorgebeugt, Knie leicht gebeugt, linke Hand auf dem Knie, rechte Schulter nach unten hinten gezogen.',
         {'A': 'Rechter Arm hängt.', 'B': 'Gestreckter Arm mit Daumen oben schräg nach vorn oben in Verlängerung des Körpers.'}, 'Schulter zieht nicht hoch.'))

# ---------- Weitere Übungen im Stand ----------
_a = arms(merge(STAND, tside(0, 25)), STAND_AN, (0.20, -0.02, -0.05), (0.3, 1, 0.5), sides='R')
_hold = arms(_a, STAND_AN, (0.18, 0.02, 0.32), (0.3, -0.5, 1), sides='L')
_body = merge(torso(55, head=30), leg(8, -8, spread=8))
_p = arms(_body, STAND_AN, (0.45, 0.25, 0.25), (0, -1, 1), sides='L', hand=(0, 0, -1))
_pts = [(0.56, 0.0, 0.17), (0.54, 0.08, 0.10), (0.56, 0.0, 0.03), (0.54, -0.08, 0.10)]
PEND = {}
for i, t in enumerate(_pts):
    PEND['P%d' % i] = arms(_p, STAND_AN, t, (0.3, 0.5, 1), sides='R', near=PEND.get('P0'))
mv('m-pendulum', PEND, STAND_AN, cam=HIGH_R, hold='R', props=[{'t': 'box', 'loc': [0.25, -0.7, 0.5], 'scale': [0.2, 0.2, 0.5], 'color': '#252B3A'}],
   seq=[['P0', 'P1', 12], ['P1', 'P2', 12], ['P2', 'P3', 12], ['P3', 'P0', 12]] * 2,
   spec=('Nach vorn gebeugt, linke Hand auf einer Stuhllehne, rechter Arm hängt locker mit einer leichten Kurzhantel.',
         {'P0': 'Arm hängt senkrecht.', 'P1': 'Arm pendelt im kleinen Kreis nach vorn.', 'P2': 'Arm pendelt zur Seite.', 'P3': 'Arm pendelt nach hinten.'},
         'Der Arm wird nur durch leichte Rumpfbewegung im kleinen Kreis bewegt.'))
_a = arms(merge(STAND, side('upperarm', [0, -6], 'L'), side('forearm', [0, -6], 'L'), side('hand', [0, -6], 'L')), STAND_AN,
          (0.02, -0.56, 0.22), (0.2, 0, 1), sides='R')
_b = arms(STAND, STAND_AN, (0.20, 0.55, 0.30), (0.3, -0.3, 1), sides='R', near=_a)
_c = arms(STAND, STAND_AN, (-0.05, 0.50, 0.40), (0.3, -0.3, 1), sides='R', near=_b)
mv('m-band-shoulder-drill', {'A': _a, 'B': _b, 'C': _c}, STAND_AN, cam=HIGH_R,
   props=[{'t': 'line', 'from': [-0.2, 1.0, 0.3], 'to': 'handR', 'band': True, 'r': 0.008}],
   seq=[['A', 'B', 18], ['B', 'C', 14], ['C', 'B', 14], ['B', 'A', 18], ['A', 'A', 4]],
   spec=('Mit dem Rücken zu einem tief hinter dem Körper befestigten Band, gespanntes Band in der rechten Hand.',
         {'A': 'Arm hängt, Band gespannt.', 'B': 'Arm nach vorn oben über den Kopf geführt.', 'C': 'Arm über dem Kopf leicht nach außen und hinten.'},
         'Bewegung ruhig und groß; Rumpf bleibt aufrecht.'))
_t = arms(STAND, STAND_AN, (0.0, -0.58, 0.20), (0.2, 0, 1), sides='R')
PINCH = merge(_t, LEFT_DOWN)
mv('m-plate-pinch', {'A': PINCH, 'B': merge(PINCH, side('clav', [0, 6], 'R'))}, STAND_AN, cam={'cam': [-2.6, -2.6, 1.2], 'target': [0, 0, 0.9], 'lens': 46},
   props=[{'t': 'plate', 'hand': 'R', 'side': True, 'r': 0.12}, {'t': 'plate', 'at': 'handR', 'off': [-0.03, 0, -0.05], 'side': True, 'r': 0.12}],
   seq=[['A', 'A', 40], ['A', 'B', 20], ['B', 'B', 40], ['B', 'A', 20]],
   spec=('Aufrecht, zwei Hantelscheiben mit glatter Seite nach außen zwischen Daumen und Fingern der rechten Hand, Arm gestreckt seitlich.',
         {'A': 'Scheiben gehalten, Arm gestreckt.', 'B': 'Scheiben weiter gehalten (Schulter bleibt ruhig).'}, 'Arm bleibt gestreckt neben dem Körper.'))
_a = merge(torso(-6, head=-4), leg(-6, -6, spread=6), arm(0, spread=-6))
_b = merge(_a, leg(-6, -6, 35, spread=6))
mv('m-tibialis-raise', {'A': _a, 'B': _b}, ['ankles', [0, -0.25, 0.09]], cam=merge(SIDEV, {'cam': [3.3, -2.0, 1.2]}), ground='clamp',
   props=[{'t': 'box', 'loc': [0, 0.22, 1.2], 'scale': [0.9, 0.04, 1.2], 'color': '#1E2433'}], seq=UPH,
   spec=('Rücken an einer Wand, Füße etwas vor dem Körper.', {'A': 'Füße flach.', 'B': 'Gewicht auf den Fersen, Fußspitzen so weit wie möglich angehoben.'},
         'Rücken bleibt an der Wand, Fersen bleiben am Boden.', 'Fersen bleiben am Boden; nichts sinkt ein.'))
mv('m-head-turns', {'A': merge(STAND, arm(0, spread=-6)), 'L': merge(STAND, arm(0, spread=-6), head(-2, 0, 55)), 'R': merge(STAND, arm(0, spread=-6), head(-2, 0, -55))},
   STAND_AN, cam=FACE, seq=[['A', 'L', 16], ['L', 'L', 40], ['L', 'A', 14], ['A', 'R', 16], ['R', 'R', 40], ['R', 'A', 14]],
   spec=('Aufrecht stehend, Schultern locker.', {'A': 'Kopf gerade.', 'L': 'Kopf so weit wie möglich nach links gedreht; gehalten.', 'R': 'Kopf nach rechts gedreht; gehalten.'},
         'Schultern drehen nicht mit.'))
SUP = merge(torso(-90, head=-80), arm(0, spread=-6))
SUP_AN = ['root', [0, 0.2, 0.12]]
_a = both_stand(merge(SUP, leg(140, 40, spread=8)), SUP_AN, [0.13, -0.35, 0.09], [0, -0.2, 1])
_b = merge(_a, {'root': -60, 'spine': -75, 'chest': -85, 'upperchest': -88})
_b = both_stand(_b, SUP_AN, [0.13, -0.35, 0.09], [0, -0.2, 1])
mv('m-glute-bridge-hold', {'A': _a, 'B': _b}, SUP_AN, cam=FLOORV, ground='floor', seq=HOLD,
   spec=('Rückenlage, Knie gebeugt, Füße flach am Boden, Arme neben dem Körper.', {'A': 'Becken liegt.', 'B': 'Becken so hoch wie möglich, Schultern, Hüfte und Knie in einer Linie; gehalten.'},
         'Schultern und Füße bleiben am Boden.', 'Schultern und Füße liegen am Boden; nichts sinkt ein.'))
_a = merge(SUP, leg(125, 60, spread=6))
_b = merge(SUP, {'root': -110, 'spine': -100}, leg(205, 120, spread=6))
mv('m-bent-knee-hip-raise', {'A': _a, 'B': _b}, SUP_AN, cam=FLOORV, ground='floor', seq=UPH,
   spec=('Rückenlage, Arme neben dem Körper, Knie etwa 75 Grad gebeugt, Füße wenige Zentimeter über dem Boden.',
         {'A': 'Füße knapp über dem Boden.', 'B': 'Knie über der Brust, Becken durch Einrollen vom Boden gehoben; 1 s gehalten.'}, 'Kniewinkel bleibt gleich.',
         'Schultern und Arme bleiben am Boden.'))
CHAIR = [pad([0, 0.12, 1.25], [0.2, 0.05, 0.45])] + [{'t': 'box', 'loc': [sx * 0.25, -0.05, 1.12], 'scale': [0.06, 0.2, 0.03], 'color': '#33405A'} for sx in (-1, 1)]
CAPT_AN = ['root', [0, 0.02, 1.02]]
_arms = merge(side('upperarm', [5, -10]), side('forearm', [90, -5]), side('hand', [90, -5]), torso(-3, head=-6))
mv('m-captains-leg-raise', {'A': merge(_arms, leg(2, 2, 30)), 'B': merge(_arms, leg(88, 88, 20))}, CAPT_AN, cam=HIGH, ground='none',
   props=CHAIR, seq=UPH, spec=('Im Stützgerät für Beinheben, Unterarme auf den Polstern, Hände an den Griffen, Rücken am Polster, Beine hängen gestreckt.',
                                {'A': 'Beine hängen.', 'B': 'Gestreckte Beine bis etwa waagrecht gehoben; 1 s gehalten.'}, 'Kein Schwung, Rücken bleibt am Polster.',
                                'Füße frei in der Luft; Unterarme liegen auf den Polstern.'))

# ---------- Stütz- und Kopfüberübungen (Helfer aus Charge Drücken) ----------
import druecken as D  # noqa: E402
from lib import fk, point, stand_on  # noqa: E402

STUETZ = 'Hände flach am Boden (Finger nach vorn); nichts sinkt ein.'
SUP_CAM = {'cam': [2.7, -2.1, 1.25], 'target': [0, 0.05, 0.5], 'lens': 44}


def _take(mid, poses=None, seq=None):
    """Bewegung aus dem Modul Drücken übernehmen (dort nur als Hilfe angelegt)."""
    m = D.M.pop(mid)
    if poses is not None:
        m['poses'] = poses
    if seq is not None:
        m['seq'] = seq
    M[mid] = m
    return m


def _legs(th, sh, ft):
    """Beine über Weltrichtungen (links), rechts gespiegelt."""
    mx = lambda v: [-v[0]] + list(v[1:])
    return D.dirs(thighL=th, shinL=sh, footL=ft, thighR=mx(th), shinR=mx(sh), footR=mx(ft))


# Handstand frei (Hände schulterbreit, Körper in einer Linie, Beine geschlossen)
M['m-handstand'] = merge({'cam': [2.8, 1.8, 1.15], 'target': [0, -0.05, 0.9], 'lens': 42},
                         {'anchor': D.an_a, 'ground': 'clamp', 'hold': 'none', 'props': [], 'poses': {'A': D.HS['A']},
                          'seq': [['A', 'A', 120]]})
sp('m-handstand', 'Kopfüber im freien Handstand: Hände schulterbreit am Boden, Arme gestreckt, Beine geschlossen.',
   {'A': 'Körper in einer Linie über den Händen, Bauch und Gesäß angespannt; gehalten.'},
   'Arme bleiben gestreckt, Schultern drücken aktiv vom Boden weg.', STUETZ)

# Wall Walk und Handstand mit Brust zur Wand: Fußspitzen an der Wand (hinter den Füßen bei +y), Hände unter den Schultern
WW_Y = 0.55
WALL_BEHIND = [{'t': 'box', 'loc': [0, WW_Y + 0.05, 1.3], 'scale': [0.9, 0.04, 1.3], 'color': '#2A3142'}]
WW_AN = ['root', [0, 0, 0]]


def _wall_pose(h, near=None):
    an = ['toes', [0, WW_Y, h]]
    p, q = D.plank(D.ARM_LEN, 0.072, an, lo=0, hi=179)
    p = D.with_hands(p, an, [0.22, q[1], 0.072], [-0.22, q[1], 0.072], D.POLE_PUSH, near=near)
    r = fk(p, WW_AN)['root'][1]
    tgt = fk(p, an)['root'][1]
    return merge(p, {'dx': tgt[0] - r[0], 'dy': tgt[1] - r[1], 'dz': tgt[2] - r[2]})


WW = {}
for name, h in (('A', 0.065), ('V1', 0.75), ('V2', 1.45), ('B', 1.98)):
    WW[name] = _wall_pose(h, near=WW.get('A'))
M['m-wall-walk'] = merge({'cam': [3.0, -1.4, 1.3], 'target': [0, -0.1, 0.7], 'lens': 40},
                         {'anchor': WW_AN, 'ground': 'clamp', 'hold': 'none', 'props': WALL_BEHIND, 'poses': WW,
                          'seq': [['A', 'V1', 22], ['V1', 'V2', 22], ['V2', 'B', 22], ['B', 'B', 10], ['B', 'V2', 18],
                                  ['V2', 'V1', 18], ['V1', 'A', 18], ['A', 'A', 6]]})
sp('m-wall-walk', 'Liegestützposition, Fußsohlen an der Wand, Hände unter den Schultern.',
   {'A': 'Liegestütz, Füße am Boden an der Wand.', 'V1': 'Füße ein Stück die Wand hinauf, Hände näher zur Wand.',
    'V2': 'Füße höher, Körper steil, Hände weiter zur Wand.', 'B': 'Fast im Handstand, Brust knapp vor der Wand.'},
   'Arme gestreckt, Körper gerade; auf demselben Weg zurück.', 'Hände am Boden, Fußspitzen an der Wand; nichts sinkt ein.')
WHS = {'A': _wall_pose(1.98), 'B': _wall_pose(2.05)}
M['m-wall-handstand'] = merge({'cam': [3.0, -1.4, 1.3], 'target': [0, -0.1, 0.7], 'lens': 40},
                              {'anchor': WW_AN, 'ground': 'clamp', 'hold': 'none', 'props': WALL_BEHIND, 'poses': WHS,
                               'seq': HOLD})
sp('m-wall-handstand', 'Aus dem Liegestütz mit den Füßen die Wand hinaufgelaufen, Brust zur Wand.',
   {'A': 'Fast senkrecht, Hände nahe der Wand.', 'B': 'Handstand mit der Brust zur Wand, Arme und Körper gerade; gehalten.'},
   'Arme gestreckt, Rumpf angespannt.', 'Hände am Boden, Fußspitzen an der Wand.')

# Frog Stand und Tuck Planche: Hände schulterbreit am Boden, Füße in der Luft
FS_AN = ['root', [0, 0, 0.7]]
FS_HANDS = ([0.2, 0.0, 0.072], [-0.2, 0.0, 0.072])
_frog = merge(torso(120, head=75), _legs([0.18, -0.28, -0.30], [-0.1, 0.35, 0.25], [0, 0.4, -0.9]))
_frog = D.with_hands(D.place(_frog, FS_AN, [0, -0.10, 0.47]), FS_AN, *FS_HANDS, [0.4, 1, 0.4])
_squat = D.place(merge(torso(70, head=35), leg(120, -20, spread=20)), FS_AN, [0, 0.02, 0.58])
_squat = both_stand(_squat, FS_AN, [0.18, 0.30, 0.09], [0.5, -1, 0.3])
_squat = D.with_hands(_squat, FS_AN, *FS_HANDS, [0.4, 1, 0.4])
M['m-frog-stand'] = merge(SUP_CAM, {'anchor': FS_AN, 'ground': 'clamp', 'hold': 'none', 'props': [],
                                    'poses': {'A': _squat, 'B': _frog}, 'seq': HOLD})
sp('m-frog-stand', 'Tiefe Hocke, Hände schulterbreit am Boden, Finger gespreizt.',
   {'A': 'Hocke, Füße am Boden, Knie außen an den Oberarmen.', 'B': 'Gewicht nach vorn verlagert, Knie liegen hinten auf den gebeugten Ellbogen, Füße vom Boden gelöst; Gleichgewicht gehalten.'},
   'Hände bleiben am Platz, Blick nach vorn.', STUETZ)
_tuck = merge(torso(80, chest=95, head=55), leg(60, -150, -150, spread=8))
_tuck = D.with_hands(D.place(_tuck, FS_AN, [0, -0.16, 0.62]), FS_AN, *FS_HANDS, [0.2, 1, 0], near=_frog)
_tuck0 = merge(torso(60, chest=75, head=40), leg(80, -30, spread=8))
_tuck0 = both_stand(D.place(_tuck0, FS_AN, [0, 0.0, 0.62]), FS_AN, [0.1, 0.42, 0.17], [0, -1, 0.3], foot=[0, -0.4, -1])
_tuck0 = D.with_hands(_tuck0, FS_AN, *FS_HANDS, [0.2, 1, 0], near=_frog)
M['m-tuck-planche'] = merge(SUP_CAM, {'anchor': FS_AN, 'ground': 'clamp', 'hold': 'none', 'props': [],
                                      'poses': {'A': _tuck0, 'B': _tuck}, 'seq': HOLD})
sp('m-tuck-planche', 'Hände schulterbreit am Boden, Finger leicht nach außen, Arme gestreckt, Fußspitzen am Boden.',
   {'A': 'Schultern über den Händen, Fußspitzen am Boden.', 'B': 'Schultern weit vor die Hände geschoben, Knie zur Brust gezogen, Füße gelöst, runder Rücken; gehalten.'},
   'Arme bleiben gestreckt.', STUETZ)

# Stütz an parallelen Holmen
P = D.dips('m-parallel-bar-hold', lean=2, legs=leg(4, 4, 20, spread=2))
_take('m-parallel-bar-hold', poses={'A': P['A']}, seq=[['A', 'A', 120]])
sp('m-parallel-bar-hold', 'Zwischen parallelen Holmen, Hände fest auf den Holmen.',
   {'A': 'Kräftig nach unten gedrückt, Körper hängt mit gestreckten Armen über dem Boden; gehalten.'},
   'Schultern weg von den Ohren, Beine ruhig.', 'Hände auf den Holmen, Füße frei in der Luft.')

# Dips an einem Stuhl
CHAIR_B = [{'t': 'box', 'loc': [0, 0.30, 0.435], 'scale': [0.24, 0.22, 0.015], 'color': '#33405A'},
           {'t': 'box', 'loc': [0, 0.51, 0.70], 'scale': [0.24, 0.015, 0.25], 'color': '#33405A'}] + [
    {'t': 'box', 'loc': [sx * 0.21, y, 0.21], 'scale': [0.015, 0.015, 0.21], 'color': '#252B3A'} for sx in (-1, 1) for y in (0.1, 0.5)]
D.bench_dip('m-chair-dip', heel=(0.11, -0.72, 0.08), props=CHAIR_B)
_take('m-chair-dip')
sp('m-chair-dip', 'Rücken zum Stuhl, Hände neben den Hüften an der Vorderkante der Sitzfläche, Gesäß vor dem Stuhl, Füße etwas nach vorn gesetzt.',
   {'A': 'Arme gestreckt.', 'V': 'Halb gesenkt.', 'B': 'Gesenkt, bis die Ellbogen etwa 90 Grad gebeugt sind.'},
   'Ellbogen zeigen nach hinten, Füße bleiben am Platz.', 'Hände auf dem Stuhl, Füße am Boden; das Gesäß setzt nicht auf.')

# Schulterblatt-Liegestütz an der Bank: Arme bleiben gestreckt, nur die Schulterblätter bewegen sich
_hands = {}


def _keep(l, r):
    _hands['h'] = (l, r)
    return [D.bench_under(0.45, l[1] + 0.05, l[1] - 0.32)]


PP = D.pushup('m-tmp-protr', half=0.28, hz=0.45 + 0.072, low=0.12, vert=0.4, base=merge(D.STRAIGHT, PROTR), props=_keep)
PR = D.pushup('m-tmp-retr', half=0.28, hz=0.45 + 0.072, low=0.12, vert=0.4, base=merge(D.STRAIGHT, RETR), hands=_hands['h'])
_m = D.M.pop('m-tmp-protr')
D.M.pop('m-tmp-retr')
M['m-scap-pushup-incline'] = merge(_m, {'poses': {'A': PP['A'], 'B': PR['A']}, 'seq': UPH})
sp('m-scap-pushup-incline', 'Hände auf einer Bank, Liegestützposition mit gestreckten Armen, Füße hinten auf den Ballen.',
   {'A': 'Brust von der Bank weggedrückt, Schulterblätter auseinander.', 'B': 'Mit gestreckten Armen die Brust Richtung Bank sinken lassen, Schulterblätter zusammen.'},
   'Arme bleiben gestreckt, Körper gerade.', 'Hände auf der Bank, Fußballen am Boden bleiben am Platz.')

# Bärengang: Hände und Fußballen am Boden, Hüfte hoch; diagonal Hand und Fuß nach vorn (auf der Stelle gezeigt)
_pk = D.PK_A
_r = fk(_pk, D.PIKE_AN)
BW_AN = ['root', list(_r['root'][1])]
_hl, _hr = D.PIKE_HANDS
_al, _ar = _r['footL'][0], _r['footR'][0]
_fd = [_r['footL'][1][i] - _r['footL'][0][i] for i in range(3)]


def _bear(dl, dr, lift_l=0.0, lift_r=0.0, near=None):
    """dl: Versatz (y) von linker Hand und rechtem Fuß, dr: von rechter Hand und linkem Fuß; lift: angehoben."""
    p = dict(_pk)
    p.update(reach(p, BW_AN, 'L', [_hl[0], _hl[1] + dl, _hl[2] + lift_l], [0.8, 0.9, 0.4], hand=D.FINGERS_FWD, near=near))
    p.update(reach(p, BW_AN, 'R', [_hr[0], _hr[1] + dr, _hr[2] + lift_r], [-0.8, 0.9, 0.4], hand=D.FINGERS_FWD, near=near))
    fdx = lambda s: [(-1 if s == 'R' else 1) * abs(_fd[0]), _fd[1], _fd[2]]
    p.update(stand_on(p, BW_AN, 'R', [_ar[0], _ar[1] + dl, _ar[2] + lift_l], [0, -1, 0.3], foot=fdx('R'), near=near))
    p.update(stand_on(p, BW_AN, 'L', [_al[0], _al[1] + dr, _al[2] + lift_r], [0, -1, 0.3], foot=fdx('L'), near=near))
    return p


BEAR = {'X': _bear(0.12, -0.12)}
BEAR['M1'] = _bear(0.0, 0.0, lift_r=0.08, near=BEAR['X'])
BEAR['Y'] = _bear(-0.12, 0.12, near=BEAR['X'])
BEAR['M2'] = _bear(0.0, 0.0, lift_l=0.08, near=BEAR['X'])
M['m-bear-walk'] = merge(D.PIKE_CAM, {'anchor': BW_AN, 'ground': 'clamp', 'hold': 'none', 'props': [], 'poses': BEAR,
                                      'seq': [['X', 'Y', 18, ['M1']], ['Y', 'X', 18, ['M2']]] * 3})
sp('m-bear-walk', 'Stütz auf Händen und Fußballen, Hüfte hoch (wie Liegestütz mit angehobener Hüfte).',
   {'X': 'Linke Hand und rechter Fuß vorn.', 'M1': 'Rechte Hand und linker Fuß werden angehoben und nach vorn gesetzt.',
    'Y': 'Rechte Hand und linker Fuß vorn.', 'M2': 'Linke Hand und rechter Fuß werden angehoben und nach vorn gesetzt.'},
   'Hüfte bleibt hoch und ruhig; im Wechsel diagonal weitergehen (Clip zeigt die Schritte auf der Stelle).', 'Hände und Fußballen am Boden; nichts sinkt ein.')

# Turkish Get-up: Hantel durchgehend mit gestrecktem rechtem Arm senkrecht über der Schulter
UP_R = {b + 'R': point(b + 'R', [0, 0, 1]) for b in ('upperarm', 'forearm', 'hand')}
TGU_AN = ['root', [0, 0, 0]]
LEG_FLOOR = leg(90, 90, 0, 'L')
FLAT = [0, -1, -0.15]


def _tgu(R, body, hl=None, hl_pole=(0, 0, 1), al=None, al_pole=(0, -0.3, 1), footl=None, ar=None, ar_pole=(0, -0.4, 1)):
    an = ['root', list(R)]
    p = merge(body, UP_R)
    if hl:
        p.update(reach(p, an, 'L', list(hl), list(hl_pole)))
    if al:
        p.update(stand_on(p, an, 'L', list(al), list(al_pole), foot=footl))
    if ar:
        p.update(stand_on(p, an, 'R', list(ar), list(ar_pole), foot=FLAT))
    return merge(p, {'dx': R[0], 'dy': R[1], 'dz': R[2]})


_st = fk(merge(STAND, UP_R), STAND_AN)['root'][1]
TGU = {
    'A': _tgu((0, 0, 0.10), merge(torso(-90, head=-85), LEG_FLOOR), hl=(0.55, -0.2, 0.04), ar=(-0.12, -0.42, 0.09)),
    'E': _tgu((0, 0, 0.12), merge(torso(-55, head=-40, twist=-15), LEG_FLOOR), hl=(0.38, 0.02, 0.04), hl_pole=(0.3, 0.6, -1), ar=(-0.12, -0.42, 0.09)),
    'H': _tgu((0, 0, 0.19), merge(torso(-25, head=-15, twist=-15), LEG_FLOOR), hl=(0.42, 0.22, 0.072), hl_pole=(0, 1, 0), ar=(-0.12, -0.42, 0.09)),
    'B': _tgu((0, 0, 0.50), torso(-55, head=-35, twist=-10), hl=(0.42, 0.22, 0.072), hl_pole=(0, 1, 0), al=(0.12, -0.80, 0.07), al_pole=(0, 0, 1),
              footl=[0, -0.3, 1], ar=(-0.12, -0.42, 0.09)),
    'K': _tgu((0, 0.10, 0.58), torso(45, head=20), hl=(0.32, 0.10, 0.072), hl_pole=(0, 1, 0), al=(0.12, 0.62, 0.08), al_pole=(0, -0.3, -1),
              footl=[0, 1, -0.5], ar=(-0.12, -0.40, 0.09), ar_pole=(0, -1, 0.3)),
    'U': _tgu((0, 0.10, 0.62), torso(0, head=-2), al=(0.12, 0.62, 0.08), al_pole=(0, -0.3, -1), footl=[0, 1, -0.5], ar=(-0.12, -0.40, 0.09),
              ar_pole=(0, -1, 0.3)),
    'S': merge(STAND, UP_R, {'dx': _st[0], 'dy': _st[1] - 0.25, 'dz': _st[2]}),
}
TGU['U'] = merge(TGU['U'], {k: v for k, v in LEFT_DOWN.items()})
M['m-turkish-get-up'] = merge({'cam': [2.6, -3.0, 2.0], 'target': [0, -0.1, 0.65], 'lens': 38},
                              {'anchor': TGU_AN, 'ground': 'floor', 'hold': 'R', 'props': [], 'poses': TGU,
                               'seq': [['A', 'E', 12], ['E', 'H', 10], ['H', 'B', 12], ['B', 'K', 14], ['K', 'U', 12], ['U', 'S', 14],
                                       ['S', 'S', 6], ['S', 'U', 11], ['U', 'K', 10], ['K', 'B', 12], ['B', 'H', 10], ['H', 'E', 9],
                                       ['E', 'A', 10], ['A', 'A', 2]]})
sp('m-turkish-get-up', 'Rückenlage, Hantel mit gestrecktem rechtem Arm senkrecht über der Schulter, rechtes Knie gebeugt (Fuß flach), linkes Bein gestreckt, linker Arm schräg am Boden.',
   {'A': 'Rückenlage.', 'E': 'Auf den linken Ellbogen gestützt.', 'H': 'Auf die linke Hand gestützt, Arm gestreckt.',
    'B': 'Hüfte angehoben (Brücke auf linker Hand, rechtem Fuß und linker Ferse).', 'K': 'Linkes Bein nach hinten durchgeschwungen, Halbkniestand, linke Hand noch am Boden.',
    'U': 'Oberkörper aufgerichtet, Halbkniestand.', 'S': 'Aufgestanden.'},
   'Die Hantel bleibt in jeder Phase senkrecht über der Schulter, Blick zur Hantel; auf demselben Weg zurück in die Rückenlage.',
   'Jede Stützstelle (Rücken, Ellbogen, Hand, Fuß, Knie) liegt auf dem Boden; nichts sinkt ein.')

# Ellbogenkreisen vorwärts: Kreis der Mobilität rückwärts gespielt
import mobilitaet as MOB  # noqa: E402
_ec = MOB.M['m-elbow-circles']
M['m-elbow-circles-fwd'] = merge(_ec, {'seq': [[b, a, n] for a, b, n in reversed(_ec['seq'])]})
sp('m-elbow-circles-fwd', 'Aufrecht, Fingerspitzen auf den Schultern.', {'A': 'Ellbogen vorn.', 'B': 'Ellbogen oben.', 'C': 'Ellbogen seitlich.', 'D': 'Ellbogen unten.'},
   'Große Kreise mit den Ellbogen nach vorn; Rumpf ruhig.')

# Schulterblatt-Drücken in Rückenlage (Trap Press): Arm senkrecht, nur die Schulter schiebt nach oben
SUP_T = merge(torso(-90, head=-85), leg(90, 90, 0))
_tp = lambda prot: merge(tilt(merge(torso(0, head=-5), leg(0), side('clav', [0, 0, prot], 'R')), gx=-90), UP_R, LEFT_DOWN)
_a = merge(_tp(0))
_b = merge(_tp(-22))
mv('m-trap-press', {'A': _a, 'B': _b}, ['root', [0, 0, 0.12]], cam=FLOORV, ground='floor', hold='R', seq=UPH,
   spec=('Rückenlage am Boden, Beine lang, Gewicht mit gestrecktem rechtem Arm senkrecht über der Schulter.',
         {'A': 'Schulter liegt am Boden.', 'B': 'Ohne den Ellbogen zu beugen, Gewicht weiter zur Decke geschoben, nur durch Vorschieben des Schulterblatts.'},
         'Arm bleibt gestreckt, Rumpf liegt ruhig.', 'Rücken, Becken und Beine liegen am Boden; nichts sinkt ein.'))

# ---------- Ergänzungen für einzelne Übungen ----------
# Frontheben sitzend an der Schrägbank (Rücken an der Lehne)
raise_('m-front-raise-incline-seat', (0.22, -0.56, 0.20), (0.50, 0.28, 0.20), (-0.3, -0.3, 1), body=INC_PROT, an=SEAT_AN, ground='none',
       cam=SEAT_CAM, props=INC45_PROPS, seq=UPH, spec=(
           'Sitzend auf der Schrägbank (30 bis 60 Grad), Kopf an der Lehne, Kurzhanteln im Obergriff knapp über den Oberschenkeln, Arme gestreckt.',
           {'A': 'Hanteln knapp über den Oberschenkeln.', 'B': 'Gestreckte Arme nach oben, bis die Hanteln etwas über Schulterhöhe sind; 1 s gehalten.'},
           'Ellbogen bleiben gestreckt, Kopf und Rücken an der Lehne, Füße am Boden.', SCHRAEG))

# Seitheben einarmig in Seitlage an der Schrägbank (oberer, rechter Arm)
_lean = tilt(merge(torso(0, head=0), leg(0, spread=6), LEFT_DOWN), gy=45)
LEAN_PAD = [{'t': 'line', 'from': {'at': 'root', 'off': [0.15, 0.04, -0.12]}, 'to': {'at': 'upperchest', 'off': [0.15, 0.04, 0.02]}, 'r': 0.1},
            {'t': 'line', 'from': {'at': 'spine', 'off': [0.22, 0.04, -0.05]}, 'to': [0.75, 0.04, 0.0], 'r': 0.03}]
raise_('m-lateral-incline-side', (0.25, -0.30, -0.05), (0.06, 0.40, 0.57), (-0.3, 0.2, 1), sides='R', hold='R', body=_lean,
       cam={'cam': [0.6, -3.6, 1.3], 'target': [0.2, 0, 0.9], 'lens': 44}, props=LEAN_PAD, seq=UPH, spec=(
           'Seitlich auf der Schrägbank liegend, linke Schulter an der Lehne, Füße am Boden; Kurzhantel in der oberen rechten Hand, Arm quer vor dem Körper, Hand vor dem Bauchnabel.',
           {'A': 'Arm quer vor dem Körper.', 'B': 'Seitheben, bis der Arm senkrecht zur Decke zeigt; 1 s gehalten.'},
           'Hantel bleibt waagrecht, Körper liegt ruhig an der Bank.'))

# Aufrechtes Rudern einarmig an der Multipresse (weiter Griff, freie Hand weg)
SMITH_BAR_R = [{'t': 'line', 'from': {'at': 'handR', 'off': [-0.55, 0, 0]}, 'to': {'at': 'handR', 'off': [1.05, 0, 0]}, 'r': 0.014}]
raise_('m-upright-row-smith-one', (0.13, -0.53, 0.30), (0.12, 0.06, 0.32), (0.1, 0.6, 1), sides='R', hold='none', body=merge(STAND, HIP_L),
       props=SMITH + SMITH_BAR_R, seq=UPH, spec=(
           'Aufrecht an der Multipresse, Stange auf Oberschenkelhöhe, rechte Hand weit im Obergriff, linke Hand an der Hüfte.',
           {'A': 'Rechter Arm gestreckt.', 'B': 'Ellbogen nach außen oben gezogen, bis der Oberarm waagrecht ist.'}, 'Rumpf dreht nicht, Stange läuft in der Führung.'))

# Einarmiges Drücken stehend im Neutralgriff, freie Hand stützt sich an einer Schrägbank
_fr = chest_frame(STAND, STAND_AN)
_lh = at(_fr, 0.15, -0.35, 0.47)
_body = arms(STAND, STAND_AN, (0.15, -0.35, 0.47), (-0.3, -0.3, 1), sides='L', hand=(0, -0.3, -1))
press('m-db-press-neutral-one', _body, STAND_AN, (0.10, 0.04, 0.21), (0.03, 0.56, 0.19), (1, -1, 0.2), sides='R', hold='R',
      props=[pad([_lh[0] + 0.05, _lh[1], _lh[2] - 0.08], [0.18, 0.2, 0.04], rot=0),
             {'t': 'box', 'loc': [_lh[0] + 0.05, _lh[1], (_lh[2] - 0.12) / 2], 'scale': [0.05, 0.05, (_lh[2] - 0.12) / 2], 'color': '#252B3A'}],
      extra={'axis': 'y'}, spec=(
          'Aufrecht, Füße schulterbreit, linke Hand stützt sich auf eine Bank; Kurzhantel rechts im Neutralgriff, Arm hängt seitlich.',
          {'A': 'Oberarm seitlich angehoben, Ellbogen 90 Grad, Unterarm senkrecht, Hantel auf Kopfhöhe.', 'B': 'Arm über dem Kopf gestreckt, Griff bleibt neutral.'},
          'Rumpf bleibt aufrecht, Griff neutral.'))

# Stab-Durchführen (Shoulder Dislocates): gestreckte Arme mit weitem Griff von vorn über den Kopf bis hinter das Gesäß
_wide = lambda f, u: (f, u, 0.55)
DISL = {'A': arms(STAND, STAND_AN, _wide(0.25, -0.36), (-0.2, 0, 1))}
for _n, (_f, _u) in (('V1', (0.36, 0.20)), ('B', (0.0, 0.42)), ('V2', (-0.34, 0.18)), ('C', (-0.25, -0.36))):
    DISL[_n] = arms(STAND, STAND_AN, _wide(_f, _u), (-0.2, 0, 1), near=DISL['A'])
mv('m-dislocates', DISL, STAND_AN, cam=HIGH, props=STICK, seq=[['A', 'B', 26, ['V1']], ['B', 'C', 26, ['V2']], ['C', 'C', 6], ['C', 'B', 26, ['V2']],
                                                                 ['B', 'A', 26, ['V1']], ['A', 'A', 6]],
   spec=('Aufrecht, Stab oder Band mit weitem Griff, gestreckte Arme schräg nach unten vor dem Körper.',
         {'A': 'Stab vor den Oberschenkeln.', 'V1': 'Stab vor dem Körper nach oben geführt.', 'B': 'Stab über dem Kopf.',
          'V2': 'Stab hinter den Kopf weitergeführt.', 'C': 'Stab hinter dem Rücken unten am Gesäß.'},
         'Arme bleiben gestreckt, Rumpf aufrecht; auf demselben Weg zurück nach vorn.'))


# ---------- Nach dem Abgleich der Texte mit Internetquellen (17.12.2026) ----------
# Kreisdrücken auf der 45-Grad-Schrägbank: von oben seitlich im weiten Bogen nach unten, vorn auf Brusthöhe zusammen, zurück
_o = arms(INC_PROT, SEAT_AN, (0.12, 0.54, 0.14), (0.2, -0.3, 1))
_s = arms(INC_PROT, SEAT_AN, (0.08, 0.02, 0.72), (0.2, -0.6, 1), near=_o)
_f = arms(INC_PROT, SEAT_AN, (0.56, -0.04, 0.1), (-0.3, -0.4, 1), near=_s)
mv('m-circle-press', {'O': _o, 'S': _s, 'F': _f}, SEAT_AN, cam=SEAT_CAM, hold='both', props=INC45_PROPS, ground='none',
   seq=[['O', 'S', 20], ['S', 'F', 18], ['F', 'F', 4], ['F', 'S', 18], ['S', 'O', 20], ['O', 'O', 4]],
   spec=('Auf einer etwa 45 Grad steilen Schrägbank sitzen, in jeder Hand eine Kurzhantel, Arme über dem Kopf gestreckt.',
         {'O': 'Arme gestreckt über dem Kopf.', 'S': 'Gestreckte Arme im weiten Bogen seitlich nach unten geführt, Handflächen nach oben gedreht.',
          'F': 'Arme vor dem Körper auf Brusthöhe zusammengeführt; danach den Kreis rückwärts zurück nach oben.'},
         'Arme bleiben fast gestreckt, Rücken an der Lehne.', SCHRAEG))

# Reverse Fly am Kabelzug mit gekreuzten Seilen: T, Y, W und L nacheinander
TY_X = (0.48, -0.06, -0.1)
TY = {'X': arms(STAND, STAND_AN, TY_X, (-0.3, -0.5, 1)),
      'T': arms(STAND, STAND_AN, (0.06, -0.02, 0.72), P_BACK),
      'Y': arms(STAND, STAND_AN, (0.12, 0.44, 0.56), (-0.3, 0.2, 1)),
      'W': arms(merge(STAND, RETR), STAND_AN, (-0.04, -0.1, 0.42), (-1, -0.3, 0.6)),
      'L': arms(merge(STAND, RETR), STAND_AN, (-0.02, 0.26, 0.44), (-0.3, -0.6, 1))}
TY_CABLE = [{'t': 'box', 'loc': [sx * 1.0, -0.25, 1.1], 'scale': [0.07, 0.12, 1.1], 'color': '#252B3A'} for sx in (-1, 1)] + [
    {'t': 'line', 'from': [0.92, -0.25, 1.3], 'to': 'handR'}, {'t': 'line', 'from': [-0.92, -0.25, 1.3], 'to': 'handL'}] + HANDLES
mv('m-cable-tywl', TY, STAND_AN, cam=HIGH, extra={'equip': {'cable': TY_CABLE}},
   seq=[['X', 'T', 14], ['T', 'X', 12], ['X', 'Y', 14], ['Y', 'X', 12], ['X', 'W', 14], ['W', 'X', 12], ['X', 'L', 14], ['L', 'X', 12]],
   spec=('Zwischen zwei Kabelzügen auf Brusthöhe stehen; der linke Griff in der rechten Hand, der rechte Griff in der linken Hand, Arme vor dem Körper gekreuzt.',
         {'X': 'Arme gekreuzt vor dem Körper.', 'T': 'Fast gestreckte Arme seitlich auseinander zum T gezogen.', 'Y': 'Arme schräg nach oben außen zum Y.',
          'W': 'Ellbogen gebeugt und nach unten hinten gezogen (W).', 'L': 'Oberarme seitlich waagrecht, Unterarme nach oben (L).'},
         'Rumpf bleibt aufrecht, Schultern unten; nach jeder Figur zurück in die gekreuzte Stellung.'))

