"""Tests des Render-Dienstes ohne Blender: Bewegung aus der Zuordnung oder ihren Regeln, keine Clips ohne passende
Bewegung, Wiederverwendung gleicher Schlüssel, Aufräumen.

Aufruf: python3 -m unittest tools/animation/service/test_renderer.py
"""
import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import renderer  # noqa: E402


def fake_render(calls):
    def render(exercise, media, rig, res, samples):
        calls.append(exercise)
        entry = {'bytes': 1, 'durationMs': 2000, 'size': res}
        for field, ext in (('video', 'mp4'), ('webm', 'webm'), ('poster', 'webp')):
            name = f"{exercise['id']}-0000000{len(calls)}.{ext}"
            open(os.path.join(media, name), 'w').write('x')
            entry[field] = name
        return entry
    return render


def request(slug, name, pattern, equipment, muscles):
    return {'slug': slug, 'nameEn': name, 'movementPattern': pattern, 'equipment': equipment, 'muscleGroups': muscles}


class RendererTest(unittest.TestCase):
    def setUp(self):
        self.queue = tempfile.mkdtemp()
        self.media = tempfile.mkdtemp()
        # Ohne Manifest der App, damit die Tests nicht vom gerenderten Bestand abhängen
        self.app = os.path.join(self.queue, 'app.json')
        json.dump({'clips': {}}, open(self.app, 'w'))
        os.environ['APP_MANIFEST'] = self.app

    def tearDown(self):
        del os.environ['APP_MANIFEST']

    def requests(self, exercises):
        json.dump({'version': 1, 'exercises': exercises}, open(os.path.join(self.queue, 'requests.json'), 'w'))

    def manifest(self):
        return json.load(open(os.path.join(self.media, 'manifest.json')))

    def test_library_exercises_use_the_checked_assignment(self):
        jobs = renderer.plan([request('ex-curl', 'Whatever', 'squat', 'dumbbell', ['biceps'])],
                             {'ex-curl': {'motion': 'm-curl-stand'}})
        key, exercise = jobs['ex-curl']
        self.assertTrue(key.startswith('clip-'))
        self.assertEqual(exercise['seq'], renderer.load(os.path.join(renderer.ANIM, 'uebungen/m-curl-stand.json'))['seq'])
        self.assertEqual(exercise['muscles'], ['biceps'])
        self.assertTrue(any(p.get('t') == 'dumbbells' for p in exercise['props']))

    def test_new_exercises_follow_the_rules_and_get_no_clip_without_a_fitting_motion(self):
        jobs = renderer.plan([
            request('ex-new-preacher', 'Machine Preacher Curl', 'elbow_flexion', 'machine', ['biceps']),
            # Muster noch ohne Bewegungen: kein Clip, die App zeigt „Animation folgt“
            request('ex-new-squat', 'Box Squat', 'squat', 'barbell', ['quads']),
            # Name passt zu keiner Bewegung
            request('ex-new-odd', 'Towel Pull Hold', 'elbow_flexion', 'dumbbell', ['biceps']),
        ], {})
        self.assertEqual(sorted(jobs), ['ex-new-preacher'])
        preacher = renderer.load(os.path.join(renderer.ANIM, 'uebungen/m-curl-preacher.json'))
        self.assertEqual(jobs['ex-new-preacher'][1]['poses'], preacher['poses'])

    def test_renders_one_clip_per_key_and_skips_exercises_without_motion(self):
        self.requests([
            request('ex-a', 'Standing Dumbbell Curl', 'elbow_flexion', 'dumbbell', ['biceps', 'forearms']),
            request('ex-b', 'Dumbbell Bicep Curl', 'elbow_flexion', 'dumbbell', ['biceps', 'forearms']),
            request('ex-c', 'Box Squat', 'squat', 'barbell', ['quads']),
        ])
        calls = []
        self.assertEqual(renderer.run_once(self.queue, self.media, 'rig', render_fn=fake_render(calls)), 1)
        clips = self.manifest()['clips']
        self.assertEqual(sorted(clips), ['ex-a', 'ex-b'])
        self.assertEqual(clips['ex-a'], clips['ex-b'])
        self.assertTrue(clips['ex-a']['webm'].startswith('clip-'))
        self.assertNotIn('patterns', self.manifest())
        # Zweiter Durchgang: nichts Neues
        self.assertEqual(renderer.run_once(self.queue, self.media, 'rig', render_fn=fake_render(calls)), 0)

    def test_removes_clips_of_exercises_that_left_the_requests(self):
        self.requests([request('ex-a', 'Standing Dumbbell Curl', 'elbow_flexion', 'dumbbell', ['biceps'])])
        renderer.run_once(self.queue, self.media, 'rig', render_fn=fake_render([]))
        self.requests([])
        renderer.run_once(self.queue, self.media, 'rig', render_fn=fake_render([]))
        self.assertEqual(self.manifest()['clips'], {})
        self.assertEqual(sorted(os.listdir(self.media)), ['manifest.json'])

    def test_limit_renders_one_clip_per_pass(self):
        self.requests([
            request('ex-a', 'Standing Dumbbell Curl', 'elbow_flexion', 'dumbbell', ['biceps']),
            request('ex-b', 'Triceps Pushdown', 'elbow_extension', 'cable', ['triceps']),
        ])
        self.assertEqual(renderer.run_once(self.queue, self.media, 'rig', render_fn=fake_render([]), limit=1), 1)
        self.assertEqual(list(self.manifest()['clips']), ['ex-a'])

    def test_skips_clips_the_app_already_brings(self):
        self.requests([request('ex-a', 'Standing Dumbbell Curl', 'elbow_flexion', 'dumbbell', ['biceps']),
                       request('ex-b', 'Standing Dumbbell Curl', 'elbow_flexion', 'dumbbell', ['triceps'])])
        key = renderer.load_state(self.queue, self.media)[0]['ex-a'][0]
        json.dump({'clips': {'ex-a': {'webm': key + '-12345678.webm'}, 'ex-b': {'webm': 'clip-00000000-1.webm'}}},
                  open(self.app, 'w'))
        self.assertEqual(sorted(renderer.load_state(self.queue, self.media)[0]), ['ex-b'])


if __name__ == '__main__':
    unittest.main()
