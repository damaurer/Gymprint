"""Clip einer Übung aus Bewegung, Gerät und Muskeln (ADR 0118): Die Bewegung (uebungen/m-*.json) legt Posen, Ablauf,
Kamera und feste Geräte fest; das Gerät der Übung bestimmt, was die Hände halten (Feld "hold") und ob ein Seil vom
Kabelzug oder ein Band zur Hand läuft (Feld "pull"). Gleiche Bewegung, gleiches Gerät und gleiche Muskeln ergeben
denselben Clip."""
import hashlib
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'bewegungen'))
from lib import held  # noqa: E402

# Geräte, die für die Darstellung gleich aussehen
SAME = {'ez_bar': 'barbell', 'trap_bar': 'barbell', 'smith_machine': 'barbell'}


def look(equipment):
    """Gerät, wie es im Clip erscheint (EZ-Stange wie Langhantel)."""
    return SAME.get(equipment or '', equipment or 'bodyweight')


def variant(motion, equipment, muscles, gear=None, axis=None):
    """Vollständige Übungsdatei für render.py; gear ersetzt das Gerät der Übung für die Darstellung (Scheibe)."""
    eq = gear or look(equipment)
    props = list(motion.get('props', []))
    hold = motion.get('hold', 'none')
    fixed = motion.get('equip', {}).get(eq)  # Bewegung legt die Requisiten für dieses Gerät selbst fest
    if fixed is not None:
        props += fixed
    elif hold != 'none':
        props += held(eq, hold, axis or motion.get('axis'), motion.get('light', False))
    pull = motion.get('pull')
    if pull and eq in ('cable', 'band'):
        to = 'hands' if hold in ('both', 'none') else 'hand' + hold
        frm = motion.get('band_from', pull) if eq == 'band' else pull
        props.append({'t': 'line', 'from': frm, 'to': to, **({'band': True, 'r': 0.009} if eq == 'band' else {})})
        if eq == 'cable':
            props.append({'t': 'box', 'loc': [pull[0], pull[1] + (0.1 if pull[1] >= 0 else -0.1), 1.05],
                          'scale': [0.12, 0.06, 1.05], 'color': '#252B3A'})
    out = {k: v for k, v in motion.items() if k not in ('hold', 'pull', 'equip', 'axis', 'props', 'muscles', 'light', 'spec', 'band_from')}
    out['props'] = props
    out['muscles'] = list(muscles)
    return out


def key(motion, equipment, muscles, gear=None, axis=None):
    """Schlüssel des Clips; ändert sich mit jeder Änderung an der Bewegung (Posen, Ablauf, Kamera, Geräte)."""
    content = json.dumps({k: v for k, v in motion.items() if k not in ('spec', 'id')}, sort_keys=True)
    raw = f"{content}|{gear or look(equipment)}|{axis or ''}|{','.join(muscles)}"
    return 'clip-' + hashlib.sha256(raw.encode()).hexdigest()[:8]
