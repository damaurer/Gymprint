"""Stapellauf der Clips je Übung nach zuordnung.json (ADR 0118): Jede Übung mit Bewegung bekommt einen Clip aus
Bewegung, Gerät und ihren Muskeln (variante.py). Gleiche Bewegung mit gleichem Gerät wird gemeinsam gerendert (jede
Pose einmal gestellt, je Muskelvariante nur neu eingefärbt); gleiche Schlüssel teilen sich einen Clip.

Aufruf: MEDIA=<ordner> RIG=<rig_oa.blend> python3 tools/animation/stapel.py [bewegung ...]
Ohne Bewegungen alle, muster:<bewegungsmuster> für ein ganzes Muster. Ein Neustart macht weiter (Manifest im Ordner).
Vor einem Teillauf das Manifest der App in den Ordner legen (frontend/public/exercise-media/manifest.json). Danach in die App:
  cd frontend && node tools/exercise-media.mjs adopt <ordner>
"""
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, 'service'))
from exfile import load  # noqa: E402
from renderer import MUSCLES, read_json, render_many, write_json  # noqa: E402
from variante import key, look, variant  # noqa: E402

LIB = os.path.join(HERE, '..', '..', 'docs', 'daten', 'uebungen-grundbestand.json')


def jobs(only=None):
    """Je Gruppe (Bewegung, Gerät) die Clips {Schlüssel: Übungsdatei} und je Slug der Schlüssel."""
    assignment = read_json(os.path.join(HERE, 'zuordnung.json'), {})
    groups, slug_key = {}, {}
    for ex in json.load(open(LIB))['exercises']:
        a = assignment.get(ex['id']) or {}
        motion_id = a.get('motion')
        if not motion_id or (only and motion_id not in only and 'muster:' + ex['movementPattern'] not in only):
            continue
        motion = load(os.path.join(HERE, 'uebungen', motion_id + '.json'))
        muscles = [m for m in ex.get('muscleGroups') or [] if m in MUSCLES] or ['core']
        gear, axis = a.get('gear'), a.get('axis')
        k = key(motion, ex['equipment'], muscles, gear, axis)
        slug_key[ex['id']] = k
        group = (motion_id, (gear or look(ex['equipment'])) + (axis or ''))
        groups.setdefault(group, {})[k] = {**variant(motion, ex['equipment'], muscles, gear, axis), 'id': k}
    return groups, slug_key


def main():
    media, rig = os.environ['MEDIA'], os.environ['RIG']
    res, samples = int(os.environ.get('RES', 480)), int(os.environ.get('SAMPLES', 16))
    os.makedirs(media, exist_ok=True)
    groups, slug_key = jobs(set(sys.argv[1:]) or None)
    manifest_path = os.path.join(media, 'manifest.json')
    before = read_json(manifest_path, {})
    done = before.get('keys', {})
    # Teillauf: Noch nicht neu gerenderte Übungen behalten ihren bisherigen Clip, sonst löschte adopt ihn in der App
    kept = before.get('clips', {}) if sys.argv[1:] else {}
    total = sum(len(g) for g in groups.values())
    print(f'{len(groups)} Gruppen, {total} Clips, {len(slug_key)} Übungen', flush=True)
    for (motion_id, eq), todo in sorted(groups.items()):
        missing = [ex for k, ex in todo.items() if k not in done]
        if not missing:
            continue
        print(f'{motion_id} ({eq}): {len(missing)}', flush=True)
        for start in range(0, len(missing), 12):
            try:
                entries = render_many(missing[start:start + 12], media, rig, res, samples)
            except subprocess.CalledProcessError:
                print(f'{motion_id}: nicht gerendert', flush=True)
                continue
            done.update(entries)
            clips = {**kept, **{slug: done[k] for slug, k in slug_key.items() if k in done}}
            write_json(manifest_path, {'version': 2, 'clips': clips, 'keys': done})
    clips = {**kept, **{slug: done[k] for slug, k in slug_key.items() if k in done}}
    write_json(manifest_path, {'version': 2, 'clips': clips, 'keys': done})
    print(f'{len(clips)} Übungen mit Clip', flush=True)


if __name__ == '__main__':
    main()
