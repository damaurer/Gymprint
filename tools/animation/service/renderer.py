"""Render-Dienst für die Animationen der Übungen (ADR 0118).

Liest die Aufträge des Servers (``requests.json``: Übungen für alle mit Slug, Bewegungsmuster, Gerät und
Muskelgruppen), wählt je Übung die Mustervorlage wie die App (``muster.json``), setzt die Muskelgruppen der Übung ein und
rendert einen Clip auf das Volume. Gleiche Vorlage und gleiche Muskeln ergeben denselben Clip (``auto-<schlüssel>``),
der nur einmal gerendert wird. Übungen, deren Muskeln der Vorlage entsprechen oder die einen eigenen Clip in der App
haben, brauchen nichts: Die App zeigt dort den Musterclip bzw. den eigenen Clip.

Aufruf: ``python3 renderer.py [--once | --all]`` (``--all``: Stapellauf für alle fehlenden Clips, optional ONLY mit
Vorlagen) mit den Umgebungsvariablen QUEUE (Ordner mit requests.json), MEDIA (Volume),
RIG (rig_oa.blend), optional INTERVAL (Sekunden, Standard 600), RES, SAMPLES.
"""
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ANIM = os.path.dirname(HERE)
sys.path.insert(0, ANIM)
from exfile import load  # noqa: E402

FPS = 24
# Muskelgruppen, die das Modell einfärben kann (build_oa.py); andere (z. B. full_body) zählen nicht
MUSCLES = {'upper_chest', 'chest', 'front_delts', 'side_delts', 'rear_delts', 'biceps', 'triceps', 'forearms', 'lats',
           'traps', 'upper_back', 'lower_back', 'core', 'obliques', 'abductors', 'glutes', 'hip_flexors', 'adductors',
           'quads', 'hamstrings', 'calves', 'shins', 'neck'}
LIMITS = {'video': 300 * 1024, 'poster': 80 * 1024}


def template_for(muster, request):
    """Vorlage wie in der App: Gerät, dann Geräteklasse, dann default."""
    variants = muster['patterns'].get(request.get('movementPattern') or '')
    if not variants:
        return None
    equipment = request.get('equipment') or ''
    return (variants.get(equipment) or variants.get(muster['equipmentClasses'].get(equipment, ''))
            or variants.get('default'))


def plan(requests, muster, templates, own_clips):
    """Je Slug der Clip-Schlüssel und die Übungsdatei, die ihn rendert; Übungen ohne Bedarf fehlen."""
    jobs = {}
    for request in requests:
        slug = request['slug']
        if slug in own_clips:
            continue
        template_id = template_for(muster, request)
        template = templates.get(template_id)
        if not template:
            continue
        muscles = [m for m in request.get('muscleGroups') or [] if m in MUSCLES]
        if not muscles or muscles == template['muscles']:
            continue
        key = 'auto-' + hashlib.sha256(f"{template_id}|{','.join(muscles)}".encode()).hexdigest()[:8]
        jobs[slug] = (key, {**template, 'id': key, 'muscles': muscles})
    return jobs


def short_hash(path):
    with open(path, 'rb') as f:
        return hashlib.sha256(f.read()).hexdigest()[:8]


def read_json(path, fallback):
    try:
        with open(path) as f:
            return json.load(f)
    except (OSError, ValueError):
        return fallback


def write_json(path, value):
    fd, temp = tempfile.mkstemp(dir=os.path.dirname(path), prefix='.manifest', suffix='.json')
    with os.fdopen(fd, 'w') as f:
        json.dump(value, f, indent=2, sort_keys=True)
        f.write('\n')
    os.chmod(temp, 0o644)
    os.replace(temp, path)


def render(exercise, media, rig, res, samples):
    """Rendert eine Übungsdatei und legt Clips und Standbild mit Prüfsumme im Namen ab; liefert den Manifest-Eintrag."""
    entry = render_many([exercise], media, rig, res, samples).get(exercise['id'])
    if entry is None:
        raise ValueError(f"{exercise['id']}: nicht kodiert")
    return entry


def render_many(exercises, media, rig, res, samples):
    """Rendert Übungen mit gleichem Ablauf (nur andere Muskeln) in einem Lauf; liefert die Einträge je Schlüssel."""
    with tempfile.TemporaryDirectory() as work:
        paths = []
        for exercise in exercises:
            paths.append(os.path.join(work, exercise['id'] + '.json'))
            with open(paths[-1], 'w') as f:
                json.dump(exercise, f)
        frames = os.path.join(work, 'frames')
        env = {**os.environ, 'RIG': rig, 'EXES': ':'.join(paths), 'OUTDIR': frames, 'FRAMES': 'all',
               'RES': str(res), 'SAMPLES': str(samples), 'BLOOM': '1'}
        env.pop('EX', None)
        subprocess.run([sys.executable, os.path.join(ANIM, 'render.py')], env=env, check=True,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        entries = {}
        for exercise in exercises:
            try:
                entries[exercise['id']] = encode(exercise, os.path.join(frames, exercise['id']), media, res)
            except (subprocess.CalledProcessError, ValueError) as e:
                print(f"{exercise['id']}: nicht kodiert ({type(e).__name__})", flush=True)
        return entries


def encode(exercise, frames, media, res):
    """Kodiert die Bilder einer Übung zu WebM, MP4 und Standbild auf dem Volume; liefert den Manifest-Eintrag."""
    key = exercise['id']
    with tempfile.TemporaryDirectory() as work:
        seq = exercise['seq']
        poster_frame = seq[0][2] if len(seq) > 1 else 0
        total = sum(s[2] for s in seq)
        pattern = os.path.join(frames, 'f%03d.png')
        out = {name: os.path.join(work, name) for name in ('clip.mp4', 'clip.webm', 'poster.webp')}
        ff = ['ffmpeg', '-loglevel', 'error', '-y']
        subprocess.run(ff + ['-framerate', str(FPS), '-i', pattern, '-c:v', 'libx264', '-profile:v', 'main', '-pix_fmt',
                             'yuv420p', '-crf', '27', '-preset', 'slow', '-movflags', '+faststart', '-an',
                             out['clip.mp4']], check=True)
        subprocess.run(ff + ['-framerate', str(FPS), '-i', pattern, '-c:v', 'libvpx-vp9', '-b:v', '0', '-crf', '40',
                             '-pix_fmt', 'yuv420p', '-row-mt', '1', '-deadline', 'good', '-cpu-used', '2', '-an',
                             out['clip.webm']], check=True)
        subprocess.run(ff + ['-i', pattern % poster_frame, '-c:v', 'libwebp', '-quality', '78', out['poster.webp']],
                       check=True)
        if os.path.getsize(out['clip.mp4']) > LIMITS['video'] or os.path.getsize(out['clip.webm']) > LIMITS['video'] \
                or os.path.getsize(out['poster.webp']) > LIMITS['poster']:
            raise ValueError(f'{key}: Clip größer als erlaubt')
        entry = {'bytes': os.path.getsize(out['clip.mp4']), 'durationMs': round(total / FPS * 1000), 'size': res}
        for field, name, ext in (('video', 'clip.mp4', 'mp4'), ('webm', 'clip.webm', 'webm'),
                                 ('poster', 'poster.webp', 'webp')):
            target = f'{key}-{short_hash(out[name])}.{ext}'
            shutil.copyfile(out[name], os.path.join(media, target))
            os.chmod(os.path.join(media, target), 0o644)
            entry[field] = target
        return entry


def load_state(queue, media):
    """Aufträge, Vorlagen und bisheriges Manifest; liefert (jobs, Vorlage je Slug, gültige Clips)."""
    muster = read_json(os.path.join(ANIM, 'muster.json'), None)
    requests = read_json(os.path.join(queue, 'requests.json'), {}).get('exercises', [])
    own = {name[:-5] for name in os.listdir(os.path.join(ANIM, 'uebungen')) if name.startswith('ex-')}
    templates = {}
    for variants in muster['patterns'].values():
        for template_id in variants.values():
            templates[template_id] = load(os.path.join(ANIM, 'uebungen', template_id + '.json'))
    jobs = plan(requests, muster, templates, own)
    # Clips des Stapellaufs, die die App schon mitbringt (gleicher Schlüssel), braucht das Volume nicht
    app = read_json(os.environ.get('APP_MANIFEST') or next(
        (p for p in (os.path.join(ANIM, 'app-manifest.json'),
                     os.path.join(ANIM, '..', '..', 'frontend', 'public', 'exercise-media', 'manifest.json'))
         if os.path.exists(p)), ''), {}).get('clips', {})
    jobs = {slug: job for slug, job in jobs.items()
            if not app.get(slug, {}).get('webm', '').startswith(job[0] + '-')}
    template_of = {r['slug']: template_for(muster, r) for r in requests if r['slug'] in jobs}
    manifest = read_json(os.path.join(media, 'manifest.json'), {})
    clips = manifest.get('clips', {}) if manifest.get('version') == 2 else {}
    # Übungen ohne Bedarf (gelöscht, zusammengeführt, Muskeln wie die Vorlage) verlieren ihren Clip
    clips = {slug: entry for slug, entry in clips.items() if slug in jobs and entry['webm'].startswith(jobs[slug][0] + '-')}
    return jobs, template_of, clips


def finish(media, clips):
    """Schreibt das Manifest und entfernt Dateien ohne Eintrag (alte Fassungen, verwaiste Clips)."""
    write_json(os.path.join(media, 'manifest.json'), {'version': 2, 'clips': clips})
    used = {entry[field] for entry in clips.values() for field in ('webm', 'video', 'poster')}
    for name in os.listdir(media):
        if name.startswith('auto-') and name not in used:
            os.remove(os.path.join(media, name))


def run_once(queue, media, rig, res=480, samples=16, render_fn=render, limit=None):
    """Ein Durchgang; liefert die Zahl der neu gerenderten Clips."""
    jobs, _, clips = load_state(queue, media)
    manifest_path = os.path.join(media, 'manifest.json')
    by_key = {entry['webm'][:13]: entry for entry in clips.values()}
    rendered = 0
    for slug, (key, exercise) in sorted(jobs.items()):
        if slug in clips:
            continue
        if key not in by_key:
            if limit is not None and rendered >= limit:
                continue
            try:
                by_key[key] = render_fn(exercise, media, rig, res, samples)
            except (subprocess.CalledProcessError, ValueError) as e:
                print(f'{slug}: nicht gerendert ({type(e).__name__})', flush=True)
                continue
            rendered += 1
        clips[slug] = by_key[key]
        write_json(manifest_path, {'version': 2, 'clips': clips})
    finish(media, clips)
    return rendered


def run_batch(queue, media, rig, res=480, samples=16, only=None, chunk=24, render_many_fn=render_many):
    """Stapellauf für den ganzen Bestand ohne Dienst: rendert alle fehlenden Clips je Vorlage gemeinsam (jede Pose
    einmal gestellt, je Übung nur die Muskeln neu eingefärbt). ``only`` beschränkt auf Vorlagen (Aufteilen auf
    mehrere Rechner; die Manifeste lassen sich danach zusammenlegen). Liefert die Zahl der neu gerenderten Clips."""
    jobs, template_of, clips = load_state(queue, media)
    by_key = {entry['webm'][:13]: entry for entry in clips.values()}
    for slug, (key, _) in jobs.items():
        if slug not in clips and key in by_key:
            clips[slug] = by_key[key]
    groups = {}
    for slug, (key, exercise) in sorted(jobs.items()):
        if key not in by_key and (only is None or template_of[slug] in only):
            groups.setdefault(template_of[slug], {})[key] = exercise
    rendered = 0
    for template_id, todo in sorted(groups.items(), key=lambda g: -len(g[1])):
        todo = list(todo.values())
        for start in range(0, len(todo), chunk):
            part = todo[start:start + chunk]
            print(f'{template_id}: {start + len(part)}/{len(todo)}', flush=True)
            try:
                entries = render_many_fn(part, media, rig, res, samples)
            except subprocess.CalledProcessError:
                print(f'{template_id}: nicht gerendert', flush=True)
                continue
            by_key.update(entries)
            rendered += len(entries)
            for slug, (key, _) in jobs.items():
                if key in entries:
                    clips[slug] = entries[key]
            write_json(os.path.join(media, 'manifest.json'), {'version': 2, 'clips': clips})
    finish(media, clips)
    return rendered


def main():
    queue, media, rig = os.environ['QUEUE'], os.environ['MEDIA'], os.environ['RIG']
    res, samples = int(os.environ.get('RES', 480)), int(os.environ.get('SAMPLES', 16))
    interval = int(os.environ.get('INTERVAL', 600))
    if '--all' in sys.argv:
        only = os.environ.get('ONLY')
        run_batch(queue, media, rig, res, samples, only=set(only.split(',')) if only else None)
        return
    while True:
        rendered = run_once(queue, media, rig, res, samples, limit=1)
        if '--once' in sys.argv:
            break
        if rendered == 0:
            time.sleep(interval)


if __name__ == '__main__':
    main()
