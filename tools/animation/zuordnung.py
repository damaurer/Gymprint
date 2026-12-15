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
    'mobility': [],
}

# Ausnahmen je Slug: Bewegung oder None mit Grund. Fehlt der Ausführungstext oder ist er unklar, wird die Übung online
# recherchiert, der Text in eigenen Worten im Grundbestand ergänzt (Herkunft „generiert“) und die Bewegung danach gebaut.
FEST = {
    'ex-kong-curl': ('m-curl-kong', None),
    'ex-pullback': ('m-pullback', None),
    'ex-recruitment-pulls': ('m-recruitment-pull', None),
    'ex-bizeps-curls-trifecta': ('m-curl-stand', None),
    'ex-curl-with-shoulder-elevated': ('m-curl-shoulder-high', None),
    'ex-seated-w-curl': ('m-curl-seated', None),
    # Trotz des Namens laut Quelle einarmiges Trizepsstrecken mit dem Rücken zum oberen Kabelzug
    'ex-neck-extension': ('m-tri-overhead-cable-one', None),
    # Der Text beschreibt eine Außenrotation der Schulter (Unterarm dreht um den Oberarm), keine Unterarmdrehung
    'ex-dumbbell-lying-pronation': ('m-external-rotation-prone', None),
    'ex-dumbbell-lying-supination': ('m-external-rotation-side', None),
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
    'ex-close-grip-dumbbell-press': ('m-tri-press-across', None),
    'ex-incline-skull-crush': ('m-tri-skull-incline', None),
    'ex-body-tricep-press': ('m-tri-body-bar', None),
    'ex-bodyweight-biceps-curl': ('m-curl-body-bar', None),
    # Bayesian Curl ist ein einarmiger Kabelcurl mit dem Rücken zum Kabelzug; im Bestand steht „bodyweight“
    'ex-bayesian-curl': ('m-curl-bayesian', None, 'cable'),
    # Drücken am Kabelzug mit EZ-Stange als Griff
    'ex-drag-pushdown': ('m-tri-pushdown', None, 'cable'),
    'ex-rocking-triceps-pushdown': ('m-tri-pushdown', None, 'cable'),
    'ex-finger-curls': ('m-finger-curl', None),
    'ex-seated-triceps-press': ('m-tri-overhead-seated', None),
    'ex-cable-one-arm-tricep-extension': ('m-tri-pushdown-one', None),
    'ex-one-arm-overhead-cable-tricep-extension': ('m-tri-overhead-one', None),
    'ex-kneeling-cable-triceps-extension': ('m-tri-kneel-cable', None),
    'ex-lying-triceps-kickback': ('m-tri-kickback-prone', None),
    'ex-hercules-pillars': ('m-hercules-hold', None),
    'ex-axe-hold': ('m-axe-hold', None),
    'ex-lying-close-grip-bar-curl-on-high-pulley': ('m-curl-lying-high-cable', None),
    'ex-standing-one-arm-dumbbell-curl-over-incline-bench': ('m-curl-preacher-stand-one', None),
    'ex-reverse-plate-curls': ('m-curl-stand', None, 'plate'),
    'ex-plate-pinch': ('m-grip-hold', None, 'plates'),
    'ex-standing-olympic-plate-hand-squeeze': ('m-grip-hold', None, 'plates'),
}

# Charge Mobilität: jede Dehn- und Mobilitätsübung hat ihre eigene Bewegung nach dem Ausführungstext (Spezifikation in
# bewegungen/mobilitaet.py). Neue Mobilitätsübungen bekommen keine Regel, sondern zuerst eine Bewegung nach ihrem Text.
MOBILITAET = {
    'ex-90-90-hamstring': 'm-ham-90-90',
    'ex-adductor-2': 'm-roll-adductor',
    'ex-adductor-groin': 'm-adductor-legs-up',
    'ex-all-fours-quad-stretch': 'm-quad-all-fours',
    'ex-ankle-circles': 'm-ankle-circles',
    'ex-ankle-on-the-knee': 'm-figure-four',
    'ex-anterior-tibialis-smr': 'm-shin-stick',
    'ex-arm-circles': 'm-arm-circles',
    'ex-back-neck-stretch': 'm-neck-flex-chair',
    'ex-banded-ankle-mobility': 'm-banded-ankle',
    'ex-behind-head-chest-stretch': 'm-seated-elbows-back-partner',
    'ex-bent-leg-hamstring-stretch': 'm-knee-to-chest-one',
    'ex-brachialis-smr': 'm-roll-brachialis',
    'ex-bretzel-stretch': 'm-knee-across',
    'ex-butchers-block-stretch': 'm-prayer-bench',
    'ex-butterfly-stretch': 'm-butterfly',
    'ex-calf-stretch-elbows-against-wall': 'm-calf-wall-elbows',
    'ex-calf-stretch-hands-against-wall': 'm-calf-wall-straight',
    'ex-calves-smr': 'm-roll-calves',
    'ex-cat-stretch': 'm-cat',
    'ex-catcow': 'm-cat-cow',
    'ex-chair-leg-extended-stretch': 'm-chair-leg-ext',
    'ex-chair-lower-back-stretch': 'm-chair-side-bend',
    'ex-chair-upper-body-stretch': 'm-chair-chest',
    'ex-chest-and-front-of-shoulder-stretch': 'm-stick-over',
    'ex-chest-stretch-on-stability-ball': 'm-chest-ball',
    'ex-childs-pose': 'm-childs-pose',
    'ex-chin-to-chest-stretch': 'm-neck-flex-floor',
    'ex-cobra-stretch': 'm-cobra',
    'ex-couch-stretch': 'm-couch',
    'ex-crossbody-hamstring-stretch': 'm-ham-cross-reach',
    'ex-crossover-reverse-lunge': 'm-reverse-lunge-twist',
    'ex-dancers-stretch': 'm-dancer-twist',
    'ex-deep-squat-hold': 'm-deep-squat',
    'ex-delt-stretch': 'm-cross-body',
    'ex-doorway-pectoral-stretch': 'm-doorway-pec',
    'ex-downward-dog': 'm-downward-dog',
    'ex-dynamic-back-stretch': 'm-arm-swing-up',
    'ex-dynamic-chest-stretch': 'm-chest-swing',
    'ex-elbow-circles': 'm-elbow-circles',
    'ex-elbows-back': 'm-elbows-back',
    'ex-elevated-prayer-stretch': 'm-prayer-bench',
    'ex-external-rotation-stretch': 'm-ext-rot-seated',
    'ex-extreme-lat-stretch': 'm-dead-hang',
    'ex-extreme-pec-stretch': 'm-pec-db-bench',
    'ex-extreme-shoulder-stretch': 'm-db-press-bottom',
    'ex-foam-roller-gluteus': 'm-roll-glute',
    'ex-foam-roller-upper-back': 'm-roll-upper-back-hands',
    'ex-foot-smr': 'm-foot-roll',
    'ex-frog-hops': 'm-frog-hop',
    'ex-frog-stretch': 'm-frog-rock',
    'ex-front-leg-raises': 'm-leg-swing-front',
    'ex-front-neck-stretch': 'm-neck-extend',
    'ex-groin-and-back-stretch': 'm-groin-back',
    'ex-groiners': 'm-groiners',
    'ex-hamstring-smr': 'm-roll-hamstring',
    'ex-hamstring-stretch': 'm-leg-up-belt',
    'ex-hip-circles-prone': 'm-hip-circle-quad',
    'ex-hip-flexor-stretch': 'm-kneel-hip-flexor',
    'ex-hipflex': 'm-kneel-hip-flexor',
    'ex-horizontal-shoulder-flexion-stretch': 'm-wall-chest-turn',
    'ex-hug-a-ball': 'm-hug-ball',
    'ex-hug-knees-to-chest': 'm-knees-to-chest',
    'ex-iliotibial-tract-smr': 'm-roll-it',
    'ex-inchworm': 'm-inchworm',
    'ex-intermediate-groin-stretch': 'm-groin-belt-supine',
    'ex-intermediate-hip-flexor-and-quad-stretch': 'm-quad-prone-belt',
    'ex-iron-crosses-stretch': 'm-iron-cross',
    'ex-isometric-neck-exercise-front-and-back': 'm-neck-iso-front',
    'ex-isometric-neck-exercise-sides': 'm-neck-iso-side',
    'ex-it-band-and-glute-stretch': 'm-it-belt-supine',
    'ex-knee-across-the-body': 'm-knee-across',
    'ex-knee-circles': 'm-knee-circles',
    'ex-kneeling-forearm-stretch': 'm-kneel-forearm',
    'ex-kneeling-hip-flexor': 'm-kneel-hip-flexor',
    'ex-latissimus-dorsi-smr': 'm-roll-lat',
    'ex-leg-up-hamstring-stretch': 'm-leg-up-hands',
    'ex-levator-scapulae-stretch': 'm-levator',
    'ex-looking-at-ceiling': 'm-looking-ceiling',
    'ex-lower-back-curl': 'm-lower-back-curl',
    'ex-lower-back-smr': 'm-roll-low-back',
    'ex-lunge-with-twist-stretch': 'm-lunge-twist',
    'ex-lying-bent-leg-groin': 'm-groin-bent-supine',
    'ex-lying-crossover': 'm-knee-across',
    'ex-lying-face-down-plate-neck-resistance': 'm-neck-plate-prone',
    'ex-lying-face-up-plate-neck-resistance': 'm-neck-plate-supine',
    'ex-lying-figure-four-stretch': 'm-figure-four',
    'ex-lying-glute': 'm-glute-supine-partner',
    'ex-lying-hamstring': 'm-leg-up-partner',
    'ex-lying-hamstring-stretch-with-band': 'm-leg-up-belt',
    'ex-lying-knee-to-chest-stretch': 'm-knee-to-chest-one',
    'ex-lying-prone-quadriceps': 'm-quad-prone-partner',
    'ex-middle-back-stretch': 'm-twist-hips',
    'ex-neck-smr': 'm-neck-stick',
    'ex-neck-stretch': 'm-neck-side-tilt',
    'ex-on-your-back-quad-stretch': 'm-quad-bench-hang',
    'ex-on-your-side-quad-stretch': 'm-quad-side',
    'ex-one-arm-against-wall': 'm-lat-wall-arm',
    'ex-one-half-locust': 'm-half-locust',
    'ex-one-handed-hang': 'm-hang-one-feet',
    'ex-one-knee-to-chest': 'm-knee-to-chest-one',
    'ex-overhead-lat': 'm-seated-overhead-partner',
    'ex-overhead-stretch': 'm-overhead-reach',
    'ex-overhead-triceps': 'm-seated-overhead-partner',
    'ex-pelvic-tilt-into-bridge': 'm-pelvic-bridge',
    'ex-peroneals-smr': 'm-roll-peroneals',
    'ex-peroneals-stretch': 'm-foot-belt-invert',
    'ex-pigeonpose': 'm-pigeon',
    'ex-piriformis-smr': 'm-roll-piriformis',
    'ex-plantarflexion-stretch-with-band': 'm-plantarflex-band',
    'ex-posterior-tibialis-stretch': 'm-foot-belt-evert',
    'ex-pyramid': 'm-pyramid',
    'ex-quad-stretch': 'm-quad-side-belt',
    'ex-quadriceps-smr': 'm-roll-quads',
    'ex-rear-leg-raises': 'm-rear-leg-raise',
    'ex-rhomboids-smr': 'm-roll-upper-back',
    'ex-round-the-world-shoulder-stretch': 'm-stick-behind',
    'ex-runners-lunge-stretch': 'm-runners-lunge',
    'ex-runners-stretch': 'm-runners-pump',
    'ex-scissor-kick': 'm-scissor-kick',
    'ex-seated-biceps': 'm-seated-biceps-partner',
    'ex-seated-calf-stretch': 'm-seated-calf',
    'ex-seated-floor-hamstring-stretch': 'm-seated-ham-one',
    'ex-seated-front-deltoid': 'm-seated-front-delt-partner',
    'ex-seated-glute': 'm-seated-glute-partner',
    'ex-seated-hamstring': 'm-seated-ham-partner',
    'ex-seated-hamstring-and-calf-stretch': 'm-seated-ham-belt',
    'ex-seated-head-harness-neck-resistance': 'm-neck-harness',
    'ex-seated-overhead-stretch': 'm-seated-side-bend',
    'ex-seated-shoulder-extension-stretch': 'm-seated-shoulder-ext',
    'ex-shinbox-ir-stretch': 'm-shinbox',
    'ex-shoulder-circles': 'm-shoulder-roll',
    'ex-shoulder-raise': 'm-shrug-mob',
    'ex-shoulder-stretch': 'm-cross-body',
    'ex-side-leg-raises': 'm-leg-swing-side',
    'ex-side-lying-floor-stretch': 'm-side-lying-reach',
    'ex-side-lying-groin-stretch': 'm-side-lying-groin',
    'ex-side-neck-stretch': 'm-neck-side-tilt',
    'ex-side-stretch': 'm-side-bend-reach',
    'ex-side-wrist-pull': 'm-side-wrist-pull',
    'ex-single-leg-hamstring-stretch': 'm-seated-ham-one',
    'ex-sit-squats': 'm-sit-squat',
    'ex-sitting-calf-stretch-dorsiflexion': 'm-seated-calf',
    'ex-sleeper-stretch': 'm-sleeper',
    'ex-solo-hip-flexor-stretch': 'm-hip-flexor-reach',
    'ex-spinal-stretch': 'm-chair-spinal',
    'ex-split-squats': 'm-split-jump',
    'ex-standing-biceps-stretch': 'm-biceps-behind',
    'ex-standing-calf-stretch': 'm-calf-wall-straight',
    'ex-standing-elevated-quad-stretch': 'm-quad-elevated',
    'ex-standing-gastrocnemius-calf-stretch': 'm-gastro-step-toe',
    'ex-standing-hamstring-and-calf-stretch': 'm-ham-calf-belt-stand',
    'ex-standing-hip-circles': 'm-hip-circle-stand',
    'ex-standing-hip-flexors': 'm-hip-flexor-stand',
    'ex-standing-it-band-stretch': 'm-it-band-stand',
    'ex-standing-lateral-stretch': 'm-side-bend-head',
    'ex-standing-pelvic-tilt': 'm-pelvic-tilt-stand',
    'ex-standing-soleus-and-achilles-stretch': 'm-soleus-free',
    'ex-standing-soleus-stretch': 'm-calf-wall-bent',
    'ex-standing-toe-touches': 'm-toe-touch-hang',
    'ex-stomach-vacuum': 'm-stand-vacuum',
    'ex-supported-calf-stretch': 'm-calf-wall-straight',
    'ex-the-straddle': 'm-straddle',
    'ex-thoracic': 'm-thoracic-rot',
    'ex-thoracic-extension-on-foam-roller': 'm-roll-thoracic-ext',
    'ex-toe-touchers': 'm-toe-touchers',
    'ex-torso-rotation': 'm-twist-ball',
    'ex-torso-rotation-stretch': 'm-twist-hips',
    'ex-tricep-side-stretch': 'm-tri-cross',
    'ex-triceps-stretch': 'm-tri-overhead-pull',
    'ex-upper-back-leg-grab': 'm-leg-grab',
    'ex-upper-back-stretch': 'm-upper-back-reach',
    'ex-upward-stretch': 'm-upward-back',
    'ex-windmills': 'm-windmills',
    'ex-worldgreatest': 'm-worlds-greatest',
    'ex-wrist-circles': 'm-wrist-circles',
}
FEST.update({slug: (motion, None) for slug, motion in MOBILITAET.items()})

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
