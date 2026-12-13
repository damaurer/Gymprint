"""Zuordnung Übung → Bewegung (ADR 0118). Jede Übung bekommt die Bewegung, die ihr Ausführungstext beschreibt:
Regeln nach Bewegungsmuster und Name (englisch, wie die Beschreibungen), Ausnahmen je Slug in FEST. Übungen ohne
passende Bewegung bekommen keine (None) und zeigen keinen Clip, bis eine gebaut ist; der Grund steht in der Prüfliste.

Aufruf: python3 tools/animation/zuordnung.py  → schreibt zuordnung.json und gibt die Prüfliste je Bewegung aus.
"""
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
LIB = os.path.join(HERE, '..', '..', 'docs', 'daten', 'uebungen-grundbestand.json')

# Regeln je Bewegungsmuster: (Muster im englischen Namen, Bewegung); die erste passende gilt.
RULES = {
    'elbow_flexion': [
        (r'behind the back', 'm-wrist-curl-behind'),
        (r'over a bench', 'm-wrist-curl-bench'),
        (r'wrist', 'm-wrist-curl-seated'),
        (r'preacher|scott', 'PREACHER'),
        (r'spider|prone incline|lying high bench|over incline bench', 'm-curl-prone-incline'),
        (r'incline', 'm-curl-incline'),
        (r'concentration', 'CONC'),
        (r'lying.*(cable|pulley)', 'm-curl-lying-cable'),
        (r'lying (supine|bicep|dumbbell)', 'm-curl-lying-supine'),
        (r'high cable|overhead cable', 'm-curl-high-cable'),
        (r'bayesian', 'm-curl-bayesian'),
        (r'drag', 'm-curl-drag'),
        (r'to press', 'm-curl-to-press'),
        (r'trx|bodyweight biceps', 'm-curl-suspension'),
        (r'alternat', 'm-curl-alternate'),
        (r'wide', 'm-curl-wide'),
        (r'one[- ]arm|single arm|one-handed', 'm-curl-stand-one'),
        (r'seated', 'm-curl-seated'),
        (r'arm circles', 'm-arm-circles'),
        (r'deadhang|hang|fingerboard|sloper', 'm-dead-hang'),
        (r'plate pinch|axe hold|hercules', 'm-grip-hold'),
        (r'hand grip|hand squeeze', 'm-grip-squeeze'),
        (r'rope forearm', 'm-wrist-roller'),
        (r'wall slides', 'm-wall-slides'),
        (r'curl', 'm-curl-stand'),
    ],
    'elbow_extension': [
        (r'lying.*press|chain handle|low cable triceps', 'm-tri-skull'),
        (r'kickback', 'KICK'),
        (r'bent-over', 'KICK'),
        (r'pushdown|triceps press$|extensions on cable|cable tricep(s)? extension$', 'PUSH'),
        (r'high-cable cross', 'm-tri-high-cross'),
        (r'(overhead|rope overhead).*cable|cable.*(overhead|rope overhead)|kneeling cable', 'm-tri-overhead-cable'),
        (r'low[- ](cable|pulley)', 'OVERHEAD'),
        (r'tate', 'm-tri-tate'),
        (r'jm press|close-grip.*press|board press|pin press|press to chin', 'm-tri-close-press'),
        (r'floor', 'm-tri-skull-floor'),
        (r'decline', 'm-tri-skull-decline'),
        (r'incline', 'm-tri-skull-incline'),
        (r'skull|lying|cable lying|behind the head', 'm-tri-skull'),
        (r'seated.*(press|extension)|seated triceps', 'm-tri-overhead-seated'),
        (r'trx', 'm-tri-suspension'),
        (r'body-up', 'm-tri-body-up'),
        (r'dip machine', 'm-tri-dip-machine'),
        (r'overhead|triceps extension|tricep extension|towel', 'OVERHEAD'),
    ],
}

# Ausnahmen je Slug: Bewegung oder None mit Grund (Text der Übung fehlt oder beschreibt etwas anderes)
FEST = {
    'ex-kong-curl': (None, 'ohne Beschreibung, Ausführung unklar'),
    'ex-pullback': (None, 'ohne Beschreibung, Ausführung unklar'),
    'ex-recruitment-pulls': (None, 'ohne Beschreibung, Ausführung unklar'),
    'ex-bizeps-curls-trifecta': ('m-curl-stand', None),
    'ex-curl-with-shoulder-elevated': (None, 'ohne Beschreibung, Ausführung unklar'),
    'ex-seated-w-curl': ('m-curl-seated', None),
    'ex-neck-extension': (None, 'Nackenübung, falsches Bewegungsmuster im Grundbestand'),
    'ex-dumbbell-lying-pronation': (None, 'Unterarmdrehung lässt sich mit dem Modell nicht zeigen'),
    'ex-dumbbell-lying-supination': (None, 'Unterarmdrehung lässt sich mit dem Modell nicht zeigen'),
    'ex-backward-arm-circles': ('m-arm-circles', None),
    'ex-forward-arm-circles': ('m-arm-circles', None),
    'ex-wrist-curl-dumbbells': ('m-wrist-curl-seated', None),
    'ex-forearm-curls-underhand-grip': ('m-wrist-curl-seated', None),
    'ex-dumbbell-wrist-extension': ('m-wrist-curl-seated', None),
    'ex-barbell-wrist-curl': ('m-wrist-curl-seated', None),
    'ex-barbell-reverse-wrist-curl': ('m-wrist-curl-seated', None),
    'ex-cable-wrist-curl': ('m-wrist-curl-seated', None),
    'ex-seated-two-arm-palms-up-low-pulley-wrist-curl': ('m-wrist-curl-seated', None),
    'ex-standing-concentration-curl': ('m-curl-concentration-stand', None),
    'ex-cross-body-hammer-curl': ('m-curl-alternate', None),
    'ex-dumbbell-cheat-curl': ('m-curl-stand', None),
    'ex-chain-handle-extension': ('m-tri-skull', None),
    'ex-standing-towel-triceps-extension': ('m-tri-overhead', None),
    'ex-speed-band-overhead-triceps': ('m-tri-overhead', None),
    'ex-band-skull-crusher': ('m-tri-skull', None),
    'ex-dumbbell-tricep-extension-pronated-grip': ('m-tri-skull', None),
    'ex-one-arm-pronated-dumbbell-triceps-extension': ('m-tri-skull-one', None),
    'ex-one-arm-supinated-dumbbell-triceps-extension': ('m-tri-skull-one', None),
    'ex-cable-rope-overhead-triceps-extension': ('m-tri-overhead', None),
    'ex-db-kickback': ('m-tri-kickback-bench', None),
    'ex-seated-one-arm-dumbbell-palms-down-wrist-curl': ('m-wrist-curl-seated-one', None),
    'ex-seated-one-arm-dumbbell-palms-up-wrist-curl': ('m-wrist-curl-seated-one', None),
    'ex-close-grip-dumbbell-press': (None, 'quer zur Bank liegend (nur Schultern auf der Bank), Bewegung fehlt noch'),
    'ex-incline-skull-crush': (None, 'ohne Beschreibung, Ausführung unklar'),
    'ex-body-tricep-press': (None, 'an einer Stange in Brusthöhe gelehnt, Bewegung fehlt noch'),
    'ex-bodyweight-biceps-curl': (None, 'ohne Beschreibung, Ausführung unklar'),
    # Bayesian Curl ist ein einarmiger Kabelcurl mit dem Rücken zum Kabelzug; im Bestand steht „bodyweight“
    'ex-bayesian-curl': ('m-curl-bayesian', None, 'cable'),
    # Drücken am Kabelzug mit EZ-Stange als Griff
    'ex-drag-pushdown': ('m-tri-pushdown', None, 'cable'),
    'ex-rocking-triceps-pushdown': ('m-tri-pushdown', None, 'cable'),
    'ex-finger-curls': (None, 'Stange rollt in die Finger und zurück, Bewegung fehlt noch'),
    'ex-seated-triceps-press': ('m-tri-overhead-seated', None),
    'ex-cable-one-arm-tricep-extension': ('m-tri-pushdown-one', None),
    'ex-one-arm-overhead-cable-tricep-extension': ('m-tri-overhead-one', None),
    'ex-kneeling-cable-triceps-extension': (None, 'kniend mit dem Rücken zum Kabelzug, Bewegung fehlt noch'),
    'ex-lying-triceps-kickback': (None, 'ohne Beschreibung, Ausführung unklar'),
    'ex-hercules-pillars': (None, 'ohne Beschreibung, Ausführung unklar'),
    'ex-axe-hold': (None, 'ohne Beschreibung, Ausführung unklar'),
    'ex-lying-close-grip-bar-curl-on-high-pulley': (None, 'liegend unter dem oberen Kabelzug, Bewegung fehlt noch'),
    'ex-standing-one-arm-dumbbell-curl-over-incline-bench': ('m-curl-preacher-stand-one', None),
    'ex-reverse-plate-curls': ('m-curl-stand', None, 'plate'),
    'ex-plate-pinch': ('m-grip-hold', None, 'plates'),
    'ex-standing-olympic-plate-hand-squeeze': ('m-grip-hold', None, 'plates'),
}

# Kernübungen mit eigenem Clip aus PR #315, die zum Ausführungstext passen (geprüft am 13.12.2026); sie behalten ihn,
# bis ihre Charge eine Bewegung nach Spezifikation bringt. Nicht mehr dabei: ex-db-calfraise (ohne Stufe), ex-row
# (Rumpf zu steil), ex-crunch, ex-lunge, ex-pushup (sanken in den Boden), ex-curl (Charge Arme).
ALT = {'ex-bench', 'ex-bw-squat', 'ex-db-ohp', 'ex-deadlift', 'ex-hipthrust', 'ex-kb-swing', 'ex-plank', 'ex-pullup',
       'ex-rdl', 'ex-squat'}

ONE_ARM = re.compile(r'one[- ]arm|single[- ]arm|one-handed', re.I)


def resolve(motion, ex):
    """Platzhalter je nach Ein- oder Zweiarmigkeit und Haltung auflösen."""
    name = ex.get('nameEn') or ''
    one = bool(ONE_ARM.search(name))
    seated = 'seated' in name.lower()
    if motion == 'PREACHER':
        return 'm-curl-preacher-one' if one else 'm-curl-preacher'
    if motion == 'CONC':
        return 'm-curl-concentration'
    if motion == 'KICK':
        if seated:
            return 'm-tri-kickback-seated'
        return 'm-tri-kickback-one' if one or ex.get('equipment') == 'cable' else 'm-tri-kickback'
    if motion == 'PUSH':
        return 'm-tri-pushdown-one' if one else 'm-tri-pushdown'
    if motion == 'OVERHEAD':
        if seated:
            return 'm-tri-overhead-seated'
        return 'm-tri-overhead-one' if one else 'm-tri-overhead'
    return motion


def assign(ex):
    """(Bewegung, Grund ohne Bewegung, Gerät für die Darstellung statt des Geräts der Übung)"""
    if ex.get('id') in FEST:
        return (tuple(FEST[ex['id']]) + (None,))[:3]
    rules = RULES.get(ex.get('movementPattern'))
    if rules is None:
        return None, 'Charge noch offen', None
    name = (ex.get('nameEn') or '').lower()
    for pattern, motion in rules:
        if re.search(pattern, name):
            if motion is None:
                continue
            return resolve(motion, ex), None, None
    return None, 'keine passende Bewegung', None


def entry(ex):
    """Eintrag der Zuordnung für eine Übung (id, nameEn, movementPattern, equipment): Bewegung mit Gerät für die
    Darstellung und Achse der Hanteln, sonst keine Bewegung mit Grund. Auch der Render-Dienst nutzt das für Übungen,
    die nach dem Grundbestand dazukamen (nur Regeln, keine Ausnahmen)."""
    motion, reason, gear = assign(ex)
    if not motion and ex.get('id') in ALT:
        return {'motion': None, 'reason': 'eigener Clip aus PR #315 bis zur Charge', 'legacy': True}
    if not motion:
        return {'motion': None, 'reason': reason}
    axis = 'y' if re.search(r'hammer|neutral', ex.get('nameEn') or '', re.I) else None
    return {'motion': motion, **({'gear': gear} if gear else {}), **({'axis': axis} if axis else {})}


def main():
    exercises = json.load(open(LIB))['exercises']
    out = {}
    groups = {}
    for ex in exercises:
        out[ex['id']] = entry(ex)
        groups.setdefault(out[ex['id']]['motion'] or f"— {out[ex['id']]['reason']}", []).append(ex)
    with open(os.path.join(HERE, 'zuordnung.json'), 'w') as f:
        json.dump(out, f, indent=1, sort_keys=True, ensure_ascii=False)
        f.write('\n')
    if '-q' not in sys.argv:
        for g in sorted(groups):
            if g == '— Charge noch offen':
                continue
            print(f'## {g} ({len(groups[g])})')
            for ex in groups[g]:
                print(f"   {ex['id']:55s} {ex['equipment']:12s} {ex['nameDe']}")
    done = sum(1 for v in out.values() if v['motion'])
    print(f'{done} von {len(out)} Übungen mit Bewegung', file=sys.stderr)


if __name__ == '__main__':
    main()
