"""Spezifikation je Übung für die Abnahme der Animationen (ADR 0118): Ausführungstext, Bewegung, Ausgangslage, Ablauf
mit Dauer, Gelenkwinkel je Pose (aus der Bewegungsdatei berechnet, also genau das, was der Clip zeigt), was ruhig
bleibt, Bodenkontakt, Gerät, Kamera, Muskeln und Prüfpunkte. Text als Markdown für ein GitHub-Issue.

Aufruf: python3 tools/animation/spezifikation.py <slug>  (gibt das Issue aus)
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from exfile import load  # noqa: E402
from variante import look, variant  # noqa: E402

LIB = os.path.join(HERE, '..', '..', 'docs', 'daten', 'uebungen-grundbestand.json')
FPS = 24
GERAET = {'barbell': 'Langhantel', 'ez_bar': 'SZ-Stange', 'dumbbell': 'Kurzhantel(n)', 'kettlebell': 'Kettlebell',
          'cable': 'Kabelzug (Seil vom Zugpunkt zur Hand)', 'band': 'Widerstandsband', 'machine': 'Maschine',
          'bodyweight': 'Körpergewicht', 'suspension_trainer': 'Schlingentrainer (TRX)', 'pull_up_bar': 'Klimmzugstange',
          'other': 'anderes Gerät', 'plate': 'Hantelscheibe', 'plates': 'je Hand eine Hantelscheibe',
          'exercise_ball': 'Gymnastikball', 'medicine_ball': 'Medizinball', 'foam_roller': 'Faszienrolle',
          'box': 'Kasten', 'rings': 'Ringe', 'rope': 'Seil', 'sled': 'Schlitten', 'trap_bar': 'Trap Bar',
          'strongman_implement': 'Strongman-Gerät', 'cardio_machine': 'Cardiogerät', 'ab_wheel': 'Bauchroller'}
MUSKEL = {'upper_chest': 'obere Brust', 'chest': 'Brust', 'front_delts': 'vordere Schulter', 'side_delts': 'seitliche Schulter',
          'rear_delts': 'hintere Schulter', 'biceps': 'Bizeps', 'triceps': 'Trizeps', 'forearms': 'Unterarme', 'lats': 'Latissimus',
          'traps': 'Trapez', 'upper_back': 'oberer Rücken', 'lower_back': 'unterer Rücken', 'core': 'Bauch', 'obliques': 'seitliche Bauchmuskeln',
          'abductors': 'Abduktoren', 'glutes': 'Gesäß', 'hip_flexors': 'Hüftbeuger', 'adductors': 'Adduktoren', 'quads': 'Quadrizeps',
          'hamstrings': 'Beinbeuger', 'calves': 'Waden', 'shins': 'Schienbein', 'neck': 'Nacken', 'full_body': 'ganzer Körper'}
SEITE = {'L': 'links', 'R': 'rechts'}


def val(pose, bone):
    v = pose.get(bone, 0.0)
    return list(v) + [0.0, 0.0] if isinstance(v, (list, tuple)) else [v, 0.0, 0.0]


def joints(pose):
    """Gelenkwinkel in Grad: Rumpfneigung (vor +), Hüft-, Knie-, Schulter-, Ellbogen-, Handgelenkbeugung je Seite."""
    trunk = val(pose, 'root')[0]
    chest = val(pose, 'chest')[0]
    rows = [('Rumpf (Neigung, vor +)', f'{trunk:.0f}°', ''), ('Brustkorb gegen Becken', f'{chest - trunk:.0f}°', ''),
            ('Kopf gegen Brust', f"{val(pose, 'head')[0] - val(pose, 'upperchest')[0]:.0f}°", '')]
    for s in 'LR':
        th, sh, ft = val(pose, 'thigh' + s), val(pose, 'shin' + s), val(pose, 'foot' + s)
        ua, fa, ha = val(pose, 'upperarm' + s), val(pose, 'forearm' + s), val(pose, 'hand' + s)
        rows += [
            (f'Hüfte {SEITE[s]} (Beugung)', f'{th[0] + trunk:.0f}°', f'seitlich {th[1]:.0f}°' if th[1] else ''),
            (f'Knie {SEITE[s]} (Beugung)', f'{th[0] - sh[0]:.0f}°', ''),
            (f'Sprunggelenk {SEITE[s]}', f'{ft[0]:.0f}°', ''),
            (f'Schulter {SEITE[s]} (Beugung gegen Rumpf)', f'{ua[0] + chest:.0f}°',
             ' '.join(x for x in (f'seitlich {ua[1]:.0f}°' if ua[1] else '', f'gedreht {ua[2]:.0f}°' if ua[2] else '') if x)),
            (f'Ellbogen {SEITE[s]} (Beugung)', f'{fa[0] - ua[0]:.0f}°', ''),
            (f'Handgelenk {SEITE[s]}', f'{ha[0] - fa[0]:.0f}°', ''),
        ]
    if pose.get('dz') or pose.get('dy'):
        rows.append(('Körper verschoben (hoch, zurück)', f"{pose.get('dz', 0):.2f} m, {pose.get('dy', 0):.2f} m", ''))
    return rows


def research(slug):
    """Quellen der Online-Recherche (recherche.json), wenn der Grundbestand keinen oder einen unklaren Text hatte."""
    sources = json.load(open(os.path.join(HERE, 'recherche.json'))).get(slug)
    if not sources:
        return []
    return ['', '### Recherche', '', 'Der Grundbestand hatte keinen oder einen unklaren Ausführungstext. Der Ablauf wurde online '
            'recherchiert und in eigenen Worten in den Grundbestand übernommen (Herkunft „generiert“, ungeprüft); Quellen:', '',
            *[f'- {u}' for u in sources]]


def issue(ex, entry, motion, others):
    m = motion
    spec = m['spec']
    name = ex['nameDe']
    lines = [f"Animation der Übung **{name}** ({ex['nameEn']}), Slug `{ex['id']}`, Bewegungsmuster `{ex['movementPattern']}`, "
             f"Gerät `{ex['equipment']}`. Teil von ADR 0118; die Animation muss genau dem Ausführungstext folgen.", '',
             '## Ausführungstext']
    de, en = ex.get('descriptionDe'), ex.get('descriptionEn')
    if de:
        lines += ['', '**Deutsch:**', '', '> ' + de.replace('\n', '\n> ')]
    if en:
        lines += ['', '**Englisch:**', '', '> ' + en.replace('\n', '\n> ')]
    if not de and not en:
        lines += ['', '_Der Grundbestand hat keinen Ausführungstext. Die Spezifikation folgt dem Namen und der üblichen '
                      'Ausführung; bitte prüfen und bei Abweichung im Issue korrigieren._']
    lines += research(ex['id'])
    gear = entry.get('gear')
    lines += ['', '## Bewegung', '', f"Bewegungsdatei `tools/animation/uebungen/{m['id']}.json`"
              + (f" (gemeinsam mit: {', '.join(f'`{o}`' for o in others)})" if others else '') + '.', '',
              f"**Ausgangslage:** {spec['start']}", '', '### Ablauf', '',
              '| Schritt | von → nach | Dauer | Ziel |', '|---|---|---|---|']
    for i, seg in enumerate(m['seq'], 1):
        a, b, n = seg[:3]
        goal = 'halten' if a == b else spec['pose'].get(b, '')
        via = f" (über {', '.join(seg[3])})" if len(seg) > 3 else ''
        lines.append(f"| {i} | {a} → {b}{via} | {n / FPS:.2f} s | {goal} |")
    total = sum(s[2] for s in m['seq'])
    lines += ['', f'Eine Wiederholung dauert {total / FPS:.2f} s und läuft als Endlosschleife.', '', '### Posen', '']
    for p in m['poses']:
        text = spec['pose'].get(p) or ('Zwischenstand der Überblendung, damit nichts in den Boden reicht.' if '~' in p else '')
        lines.append(f"- **{p}:** {text}")
    lines += ['', '### Gelenkwinkel je Pose', '', '_Absolute Winkel aus der Bewegungsdatei, umgerechnet in Gelenkbeugung '
              '(0° = gestreckt bzw. aufrecht, positiv = Beugung bzw. nach vorn)._', '']
    poses = list(m['poses'])
    table = {p: joints(m['poses'][p]) for p in poses}
    lines.append('| Gelenk | ' + ' | '.join(poses) + ' |')
    lines.append('|---|' + '---|' * len(poses))
    labels = list(dict.fromkeys(row[0] for p in poses for row in table[p]))
    for label in labels:
        cells = []
        for p in poses:
            _, v, extra = next((r for r in table[p] if r[0] == label), (label, '–', ''))
            cells.append(v + (f' ({extra})' if extra else ''))
        if len(set(cells)) == 1 and cells[0] in ('0°', '0° ()'):
            continue
        lines.append(f'| {label} | ' + ' | '.join(cells) + ' |')
    eq = gear or look(ex['equipment'])
    clip = variant(m, ex['equipment'], ex.get('muscleGroups') or [], gear, entry.get('axis'))
    anchor = m.get('anchor') or ['ankles', None]
    grip = {'y': 'Neutralgriff (Handflächen zueinander)', 'z': 'ein Gewicht mit beiden Händen'}.get(entry.get('axis') or m.get('axis'))
    lines += ['', '### Was ruhig bleibt', '', spec['ruhig'], '', '### Bodenkontakt', '', spec['boden'] + ' '
              f"Fester Punkt der Bewegung: `{anchor[0]}`; Bodenregel `{m.get('ground', 'clamp')}` "
              '(kein Körperteil unter dem Boden, Prüfung mit `bin/boden.sh`).', '',
              '### Gerät und Requisiten', '', f"{GERAET.get(eq, eq)}" + (f', {grip}' if grip else '') + '.' + (
                  ' Requisiten im Clip: ' + ', '.join(f"`{p['t']}`" for p in clip['props']) + '.' if clip['props'] else ''),
              '', '### Kamera', '', f"Schräg von vorn rechts, Kamera {m.get('cam')}, Ziel {m.get('target')}, Brennweite {m.get('lens')} mm.",
              '', '### Muskeln (leuchten)', '',
              ', '.join(MUSKEL.get(x, x) for x in (ex.get('muscleGroups') or [])) + ' (der erste am hellsten).', '',
              '## Prüfpunkte', '',
              '- [ ] Ausgangslage entspricht dem Ausführungstext (Körperlage, Stand, Sitz, Griff)',
              '- [ ] Jede Phase des Ablaufs entspricht dem Text, keine zusätzliche oder fehlende Bewegung',
              '- [ ] Gelenkwinkel wie in der Tabelle, Bewegungsumfang vollständig',
              '- [ ] Was ruhig bleiben soll, bewegt sich nicht',
              '- [ ] Gerät und Griff stimmen (ein- oder beidhändig, Hantel, Kabel, Bank)',
              '- [ ] Kein Körperteil sinkt in den Boden, Bank oder Gerät; Füße rutschen nicht',
              '- [ ] Richtige Muskeln leuchten',
              '- [ ] Im Kontaktbogen von Maurer abgenommen']
    return '\n'.join(lines) + '\n'


def open_issue(ex, entry):
    """Issue für eine Übung, für die es (noch) keine passende Bewegung gibt: Text, Grund und offene Frage."""
    lines = [f"Animation der Übung **{ex['nameDe']}** ({ex['nameEn']}), Slug `{ex['id']}`, Bewegungsmuster "
             f"`{ex['movementPattern']}`, Gerät `{ex['equipment']}`. Teil von ADR 0118.", '', '## Ausführungstext']
    de, en = ex.get('descriptionDe'), ex.get('descriptionEn')
    if de:
        lines += ['', '**Deutsch:**', '', '> ' + de.replace('\n', '\n> ')]
    if en:
        lines += ['', '**Englisch:**', '', '> ' + en.replace('\n', '\n> ')]
    if not de and not en:
        lines += ['', '_Der Grundbestand hat keinen Ausführungstext._']
    lines += ['', '## Stand', '', f"Noch keine Bewegung: {entry.get('reason')}. Bis dahin zeigt die App für diese Übung "
              'keinen Clip, nur den Text und den Hinweis, dass die Animation folgt.', '', '## Offen', '',
              '- [ ] Ausführung klären (Ausgangslage, Ablauf, Gerät), gegebenenfalls Text im Grundbestand ergänzen',
              '- [ ] Bewegung bauen und hier vollständig spezifizieren (`spezifikation.py`)',
              '- [ ] Kein Körperteil sinkt in den Boden; Füße rutschen nicht',
              '- [ ] Im Kontaktbogen von Maurer abgenommen']
    return '\n'.join(lines) + '\n'


def body(slug, exercises, assignment):
    entry = assignment[slug]
    if not entry.get('motion'):
        return open_issue(exercises[slug], entry)
    motion = load(os.path.join(HERE, 'uebungen', entry['motion'] + '.json'))
    others = sorted(s for s, a in assignment.items() if a.get('motion') == entry['motion'] and s != slug)
    return issue(exercises[slug], entry, motion, others)


def main():
    exercises = {e['id']: e for e in json.load(open(LIB))['exercises']}
    assignment = json.load(open(os.path.join(HERE, 'zuordnung.json')))
    print(body(sys.argv[1], exercises, assignment))


if __name__ == '__main__':
    main()
