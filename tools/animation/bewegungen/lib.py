"""Bausteine für Bewegungsdateien (ADR 0118): Haltungen, Gliedmaßen und Geräte als kleine Wörterbücher, die eine
Bewegung zu Posen zusammensetzt. Winkel wie in render.py: absolute Neigung je Knochen in Grad, positiv = nach vorn
(vorn ist −y), 0 = Ruheposition (stehend, Arme hängend). Maße des Modells: Hüfte 0,90 m, Oberschenkel 0,45 m,
Unterschenkel bis Sohle 0,45 m, Schulter 1,41 m, Oberarm 0,29 m, Unterarm 0,24 m."""

TORSO = ('root', 'spine', 'chest', 'upperchest', 'neck', 'head')


def merge(*parts):
    out = {}
    for p in parts:
        out.update(p)
    return out


def torso(angle, spine=None, chest=None, head=None, twist=0):
    """Rumpf als Ganzes geneigt; einzelne Abschnitte optional anders (Rundrücken, Kopf)."""
    a = angle
    s = a if spine is None else spine
    c = s if chest is None else chest
    h = c if head is None else head
    vals = {'root': a, 'spine': s, 'chest': c, 'upperchest': c, 'neck': h, 'head': h}
    if twist:
        vals = {k: [v, 0, twist if k not in ('root',) else 0] for k, v in vals.items()}
    return vals


def side(bone, v, sides='LR'):
    return {bone + s: v for s in sides}


def arm(upper, fore=None, hand=None, sides='LR', spread=0, turn=None):
    """Arm: Oberarm, Unterarm, Hand als absolute Winkel; spread = seitlich (siehe README), turn = Hochachse."""
    fore = upper if fore is None else fore
    hand = fore if hand is None else hand
    def v(x):
        if turn is None:
            return [x, spread] if spread else x
        return [x, spread, turn]
    return merge(side('upperarm', v(upper), sides), side('forearm', v(fore), sides), side('hand', v(hand), sides))


def leg(thigh, shin=None, foot=0, sides='LR', spread=0):
    shin = thigh if shin is None else shin
    def v(x):
        return [x, spread] if spread else x
    return merge(side('thigh', v(thigh), sides), side('shin', v(shin), sides), side('foot', v(foot), sides))


HANG = arm(0, spread=-6)  # Arme locker hängend, leicht abgespreizt

# ---------- Geräte ----------

def bench(y0=-0.05, y1=1.05, top=0.42, width=0.15, rot=0):
    """Flachbank entlang y von y0 bis y1 mit Oberkante top."""
    h = top / 2
    return {'t': 'box', 'loc': [0, (y0 + y1) / 2, h], 'scale': [width, (y1 - y0) / 2, h], 'rot': rot}


def seat(y=0.1, top=0.42, depth=0.17, width=0.17):
    """Sitz (Bank quer oder Hocker) unter dem Becken."""
    return {'t': 'box', 'loc': [0, y, top / 2], 'scale': [width, depth, top / 2]}


def pad(loc, scale, rot=0, color='#33405A'):
    """Polster, Lehne oder Auflage (Scott-Pult, Rückenlehne), um rot Grad um die Querachse gekippt."""
    return {'t': 'box', 'loc': list(loc), 'scale': list(scale), 'rot': rot, 'color': color}


def tower(y=0.9, x=0.0, h=2.1):
    """Kabelturm hinter oder vor der Person (nur als Kulisse)."""
    return {'t': 'box', 'loc': [x, y, h / 2], 'scale': [0.12, 0.08, h / 2], 'color': '#252B3A'}


def cable(frm, to='hands'):
    return {'t': 'line', 'from': list(frm), 'to': to}


def band(frm, to='hands'):
    return {'t': 'line', 'from': list(frm), 'to': to, 'band': True, 'r': 0.009}


# Gerät der Übung → Requisite in der Hand (für Bewegungen mit "hold")
def held(equipment, hold='both', axis=None, light=False):
    """Requisite in den Händen je nach Gerät der Übung; hold: both, L, R, none; light = kleine Scheiben."""
    one = hold in ('L', 'R')
    h = {'hand': hold} if one else {}
    if equipment in ('barbell', 'ez_bar', 'trap_bar') and not one:
        return [{'t': 'barbell', **({'plates': 0.12} if light else {})}]
    if equipment == 'dumbbell' and axis == 'z' and not one:  # eine Kurzhantel mit beiden Händen, senkrecht
        return [{'t': 'dumbbells', 'hand': 'M', 'axis': 'z'}]
    if equipment == 'dumbbell':
        return [dict({'t': 'dumbbells'}, **h, **({'axis': axis} if axis else {}))]
    if equipment == 'kettlebell' and axis == 'z' and not one:  # eine Kettlebell an den Hörnern
        return [{'t': 'kettlebell', 'flip': True}]
    if equipment == 'kettlebell':
        return [dict({'t': 'kettlebell'}, **h)] if one or hold == 'one' else [{'t': 'kettlebell', 'hand': 'L'}, {'t': 'kettlebell', 'hand': 'R'}]
    if equipment in ('cable', 'machine') and not one:
        return [{'t': 'pullbar', 'len': 0.5}]
    if equipment in ('cable',) and one:
        return [dict({'t': 'handle'}, **h)]
    if equipment == 'plate':  # eine Scheibe mit beiden Händen
        return [{'t': 'plate'}]
    if equipment == 'plates':  # je Hand eine Scheibe, seitlich
        return [{'t': 'plate', 'hand': 'L', 'side': True}, {'t': 'plate', 'hand': 'R', 'side': True}]
    if equipment == 'other':
        return []
    if equipment in ('medicine_ball',):
        return [{'t': 'ball', 'r': 0.12}]
    return []
