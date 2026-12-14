"""Legt je Übung einer Charge ein GitHub-Issue mit der Spezifikation an oder aktualisiert es (ADR 0118, Epic #327).
Aufruf: python3 tools/animation/issues.py <charge> <muster,...> [--update] [--only=slug,...]
Merkt sich die Nummern in issues.json (Slug → Nummer), ein Neustart legt nichts doppelt an."""
import json
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from spezifikation import LIB, body  # noqa: E402

REPO = 'damaurer/Gymprint'
EPIC = 327


def gh(args, payload):
    for attempt in range(6):
        r = subprocess.run(['gh', 'api', *args, '--input', '-'], input=json.dumps(payload), text=True,
                           capture_output=True)
        if r.returncode == 0:
            return json.loads(r.stdout)
        print('Fehler, warte:', r.stderr.strip()[:200], flush=True)
        time.sleep(60 * (attempt + 1))
    raise SystemExit('GitHub verweigert dauerhaft')


def main():
    charge, patterns = sys.argv[1], set(sys.argv[2].split(','))
    update = '--update' in sys.argv
    exercises = {e['id']: e for e in json.load(open(LIB))['exercises']}
    assignment = json.load(open(os.path.join(HERE, 'zuordnung.json')))
    path = os.path.join(HERE, 'issues.json')
    numbers = json.load(open(path)) if os.path.exists(path) else {}
    only = next((a[len('--only='):].split(',') for a in sys.argv if a.startswith('--only=')), None)
    todo = sorted((e for e in exercises.values() if e['movementPattern'] in patterns and (not only or e['id'] in only)),
                  key=lambda e: e['nameDe'].lower())
    for ex in todo:
        slug = ex['id']
        text = f'Epic: #{EPIC}\n\n' + body(slug, exercises, assignment)
        labels = ['animation', f'charge:{charge}'] + ([] if assignment[slug].get('motion') else ['Klärung'])
        if slug in numbers:
            if update:
                gh(['-X', 'PATCH', f'repos/{REPO}/issues/{numbers[slug]}'], {'body': text, 'labels': labels})
                time.sleep(2)
            continue
        created = gh([f'repos/{REPO}/issues'], {'title': f"Animation: {ex['nameDe']}", 'body': text, 'labels': labels})
        numbers[slug] = created['number']
        with open(path, 'w') as f:
            json.dump(numbers, f, indent=1, sort_keys=True)
            f.write('\n')
        print(slug, created['number'], flush=True)
        time.sleep(4)
    print(len(numbers), 'Issues', flush=True)


if __name__ == '__main__':
    main()
