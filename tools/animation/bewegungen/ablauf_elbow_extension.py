"""Neubau nach den Bewegungsabläufen (Epic #1861), Muster elbow_extension (Ellbogen strecken, Trizeps, ab #2728).
Helfer anderer Ablauf-Module kommen über _load (nur Funktionen und Konstanten, ohne deren Posen zu rechnen)."""
import math

import geraete as G
from ablauf_lib import ROOT0, dir_to, joint, on, rest_of, s


def _load(module):
    """Nur Importe, Funktionen und Konstanten (Großbuchstaben) eines Ablauf-Moduls ausführen; Konstanten, die auf
    berechnete Posen verweisen, fallen weg."""
    import ast
    import os
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), module + '.py')
    tree = ast.parse(open(path, encoding='utf-8').read())

    def plain(node):
        return not any(isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id.endswith('_poses')
                       for n in ast.walk(node))

    def const(t):
        names = t.elts if isinstance(t, ast.Tuple) else [t]
        return all(isinstance(e, ast.Name) and ((e.id.isupper() and not e.id.startswith('_')) or e.id == '_GR')
                   for e in names)
    ns = {'__name__': module + '_helpers', '__file__': path}
    for n in tree.body:
        if isinstance(n, (ast.Import, ast.ImportFrom, ast.FunctionDef)) or (
                isinstance(n, ast.Assign) and plain(n) and all(const(t) for t in n.targets)):
            try:
                exec(compile(ast.Module(body=[n], type_ignores=[]), path, 'exec'), ns)
            except NameError:
                pass
    return ns


CX = _load('ablauf_chest_fly')
CA = _load('ablauf_carry')
CF = _load('ablauf_core_flexion')
timed, seq_of = CF['timed'], CF['seq_of']

M = {}
SPEC = {}
SOLL = {}


def mv(slug, poses, spec, seq, cam, props=(), ground='none', soll=None):
    mid = 'a-' + slug[3:]
    M[mid] = dict(cam, anchor=ROOT0, ground=ground, hold='none', props=list(props), poses=poses, seq=seq, slug=slug)
    SPEC[mid] = {'start': spec[0], 'pose': spec[1], 'ruhig': spec[2], 'boden': spec[3]}
    SOLL[mid] = soll or {}


def _updown(at, up, hold, down, hold0=0):
    """Schlüssel hin (Kosinus), halten, zurück: [(Bild, Name, Pose)] und Gesamtlänge; at(0) Anfang, at(1) Umkehrpunkt."""
    step_u, step_d = max(1, round(up / 5)), max(1, round(down / 5))
    keys = [(f, 'A' if f == 0 else 'U%d' % f, at(0.5 - 0.5 * math.cos(math.pi * f / up)))
            for f in range(0, up - step_u // 2, step_u)]
    keys.append((up, 'O', at(1.0)))
    if hold:
        keys.append((up + hold, 'O2', at(1.0)))
    t0 = up + hold
    keys += [(f, 'D%d' % f, at(0.5 + 0.5 * math.cos(math.pi * (f - t0) / down)))
             for f in range(t0 + step_d, t0 + down - step_d // 2, step_d)]
    if hold0:
        keys.append((t0 + down, 'Z', at(0.0)))
        return timed(keys, t0 + down + hold0)
    return timed(keys, t0 + down)


# ---------- Rückenlage auf der Flachbank (Skull Crusher) ----------
# Flachbank 44 cm, Kopf +y auf dem Polster, Gesäß 30 cm vom Fußende; Füße flach am Boden.
# Oberarm in Richtung u (Welt), Unterarm um den Ellbogenwinkel zum Kopf hin (+y) gebeugt, Hand in Verlängerung.
FB_TOP = 0.44
FB_MID = 0.31                      # Polstermitte (y): Fußende 30 cm hinter dem Gesäß, Kopf am anderen Ende auf dem Polster


FB_RUMPF, FB_LIFT, FB_NECK = -84.0, -0.004, 20.0


def fb_body():
    """Wie ablauf_chest_fly.lying, aber Rücken und Hinterkopf liegen auf dem Polster (1 cm eingedrückt): Rumpflinie
    FB_RUMPF, angehoben um FB_LIFT, Hals und Kopf um FB_NECK zur Brust geneigt."""
    from ablauf_lib import body, turn
    p = CX['lying'](0, (0.0, FB_TOP), feet_y=0.45)
    q = body((0.0, 0.0, FB_TOP + CX['PAD_OFF'] + FB_LIFT), CX['lean_for'](FB_RUMPF), head=CX['lean_for'](FB_RUMPF))
    for k in ('thighL', 'thighR', 'shinL', 'shinR', 'footL', 'footR'):
        q[k] = p[k]
    return turn(q, ['neck', 'head'], FB_NECK, 'x')


def ext_arms(p, u, elbow, bend=(0.0, 1.0, 0.0), sides='LR', hand=None):
    """Beide (bzw. sides) Arme: Oberarm in Richtung u, Unterarm um elbow Grad Richtung bend gebeugt; u, bend gelten für
    rechts, links gespiegelt (x)."""
    for sd in sides:
        sx = 1 if sd == 'L' else -1
        uu = [sx * -u[0], u[1], u[2]] if sd == 'L' else list(u)
        bb = [sx * -bend[0], bend[1], bend[2]] if sd == 'L' else list(bend)
        p = CX['fly_upper'](p, sd, uu, elbow, bb, hand=hand)
    return p


def grip(p, sd='R'):
    """Griffmitte in Beschreibungs-cm (x, vorn, hoch)."""
    return CX['griff_punkt'](p, sd)


# ---------- #2728 Skull Crusher mit Widerstandsband ----------
# Band (Loop, rot) um den T-Fuß der Bank unter dem Kopfende, zwei Stränge zu den Fäusten; Oberarme senkrecht,
# Ellbogen 110° → 0°: Hände 77 → 120 cm (Schultergelenke 59 cm; Beschreibung berichtigt, vorher 70 → 112).
BS_ANCHOR_Y = FB_MID + 0.50


def bs_pose(e):
    return ext_arms(fb_body(), (0.0, 0.0, 1.0), round(110.0 * (1 - e), 3))


def band_two(anchor_y, anchor_z=0.05, x=0.155):
    return [{'t': 'line', 'from': [sx * x, anchor_y, anchor_z], 'to': 'hand' + sd, 'band': True, 'r': 0.008}
            for sd, sx in (('L', 1), ('R', -1))]


_BS, _BS_KEYS = _updown(bs_pose, s(0.9), s(0.3), s(1.6))
mv('ex-band-skull-crusher', _BS,
   ('Rückenlage auf der Flachbank (44 cm), Kopf auf dem Polster, Füße flach am Boden; Widerstandsband (rot) um den Fuß '
    'der Bank unter dem Kopfende, Enden in den Fäusten; Oberarme senkrecht, Ellbogen 110°, Hände über der Stirn '
    f'({grip(bs_pose(0))[2]:.0f} cm).',
    {'O': f'Ellbogen gestreckt, Hände {grip(bs_pose(1))[2]:.0f} cm; das Band dehnt sich.',
     'A': 'Zurück in die Beugung.'},
    'Oberarme senkrecht, Rumpf und Beine.', 'Kopf, Schultern und Gesäß auf der Bank, Füße am Boden.'),
   seq_of(_BS_KEYS),
   {'cam': [-2.8, 0.20, 0.80], 'target': [0.0, 0.20, 0.70], 'lens': 45},
   props=G.flachbank(0.0, FB_MID) + band_two(BS_ANCHOR_Y),
   soll={'A': {'ellbogenR': (110, 2), 'ellbogenL': (110, 2), 'griffR': (None, None, 77), 'rumpf': (-84, 2)},
         'O': {'ellbogenR': (0, 2), 'griffR': (None, None, 120)}})
