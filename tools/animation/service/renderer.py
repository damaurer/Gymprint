"""Render-Dienst für die Animationen der Übungen (ADR 0118).

Liest die Aufträge des Servers (``requests.json``: Übungen für alle mit Slug, englischem Namen, Bewegungsmuster, Gerät
und Muskelgruppen) und rendert für jede Übung mit passender Bewegung einen Clip auf das Volume. Die Bewegung kommt aus
der geprüften Zuordnung (``zuordnung.json``, Grundbestand) oder, für später hinzugekommene Übungen, aus deren Regeln
(``zuordnung.entry``: Bewegungsmuster und Name). Clip = Bewegung + Gerät + Muskeln (``variante.py``); gleiche Schlüssel
(``clip-<schlüssel>``) teilen sich einen Clip. Übungen ohne passende Bewegung bekommen keinen Clip, die App zeigt dort
„Animation folgt“. Clips, die die App schon mitbringt (gleicher Schlüssel), braucht das Volume nicht.

Aufruf: ``python3 renderer.py [--once]`` mit den Umgebungsvariablen QUEUE (Ordner mit requests.json), MEDIA (Volume),
RIG (rig_oa.blend), optional INTERVAL (Sekunden, Standard 600), RES, SAMPLES. Den ganzen Grundbestand rendert
``stapel.py``.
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


def assignment_for(request, assignment):
    """Bewegung einer Übung: geprüfte Zuordnung des Grundbestands, sonst die Regeln (ohne Ausnahmen je Slug)."""
    from zuordnung import entry
    known = assignment.get(request['slug'])
    if known is not None:
        return known
    return entry({'nameEn': request.get('nameEn'), 'movementPattern': request.get('movementPattern'),
                  'equipment': request.get('equipment')})


def plan(requests, assignment):
    """Je Slug der Clip-Schlüssel und die Übungsdatei, die ihn rendert; Übungen ohne passende Bewegung fehlen."""
    from variante import key, variant
    jobs = {}
    for request in requests:
        a = assignment_for(request, assignment)
        if not a.get('motion'):
            continue
        motion = load(os.path.join(ANIM, 'uebungen', a['motion'] + '.json'))
        muscles = [m for m in request.get('muscleGroups') or [] if m in MUSCLES] or ['core']
        k = key(motion, request.get('equipment'), muscles, a.get('gear'), a.get('axis'))
        jobs[request['slug']] = (k, {**variant(motion, request.get('equipment'), muscles, a.get('gear'), a.get('axis')),
                                     'id': k})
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
        done = subprocess.run([sys.executable, os.path.join(ANIM, 'render.py')], env=env, check=True,
                              stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
        # Posen, die ohne Korrektur in den Boden gesunken wären, ins Protokoll (Prüfung der Bewegung)
        for line in sorted(set(line for line in done.stdout.splitlines() if line.startswith('boden '))):
            print(line, flush=True)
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
        # Standbild: Ende des ersten Abschnitts; bei dichten Zwischenposen nennt die Bewegung das Bild selbst
        poster_frame = exercise.get('standbild', seq[0][2] if len(seq) > 1 else 0)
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
    """Aufträge und bisheriges Manifest; liefert (jobs, gültige Clips)."""
    requests = read_json(os.path.join(queue, 'requests.json'), {}).get('exercises', [])
    jobs = plan(requests, read_json(os.path.join(ANIM, 'zuordnung.json'), {}))
    # Clips, die die App schon mitbringt (gleicher Schlüssel), braucht das Volume nicht
    app = read_json(os.environ.get('APP_MANIFEST') or next(
        (p for p in (os.path.join(ANIM, 'app-manifest.json'),
                     os.path.join(ANIM, '..', '..', 'frontend', 'public', 'exercise-media', 'manifest.json'))
         if os.path.exists(p)), ''), {}).get('clips', {})
    jobs = {slug: job for slug, job in jobs.items()
            if not app.get(slug, {}).get('webm', '').startswith(job[0] + '-')}
    manifest = read_json(os.path.join(media, 'manifest.json'), {})
    clips = manifest.get('clips', {}) if manifest.get('version') == 2 else {}
    # Übungen ohne Bedarf (gelöscht, zusammengeführt, Bewegung oder Muskeln geändert) verlieren ihren Clip
    clips = {slug: entry for slug, entry in clips.items() if slug in jobs and entry['webm'].startswith(jobs[slug][0] + '-')}
    return jobs, clips


def finish(media, clips):
    """Schreibt das Manifest und entfernt Dateien ohne Eintrag (alte Fassungen, verwaiste Clips)."""
    write_json(os.path.join(media, 'manifest.json'), {'version': 2, 'clips': clips})
    used = {entry[field] for entry in clips.values() for field in ('webm', 'video', 'poster')}
    for name in os.listdir(media):
        if name != 'manifest.json' and not name.startswith('.') and name not in used:
            os.remove(os.path.join(media, name))


def run_once(queue, media, rig, res=480, samples=16, render_fn=render, limit=None):
    """Ein Durchgang; liefert die Zahl der neu gerenderten Clips."""
    jobs, clips = load_state(queue, media)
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


def main():
    queue, media, rig = os.environ['QUEUE'], os.environ['MEDIA'], os.environ['RIG']
    res, samples = int(os.environ.get('RES', 480)), int(os.environ.get('SAMPLES', 16))
    interval = int(os.environ.get('INTERVAL', 600))
    while True:
        rendered = run_once(queue, media, rig, res, samples, limit=1)
        if '--once' in sys.argv:
            break
        if rendered == 0:
            time.sleep(interval)


if __name__ == '__main__':
    main()
