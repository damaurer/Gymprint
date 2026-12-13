"""Tests des Render-Dienstes ohne Blender: Wahl der Vorlage, Bedarf, Wiederverwendung, Aufräumen.

Aufruf: python3 -m unittest tools/animation/service/test_renderer.py
"""
import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import renderer  # noqa: E402

MUSTER = json.load(open(os.path.join(renderer.ANIM, 'muster.json')))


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


class RendererTest(unittest.TestCase):
    def setUp(self):
        self.queue = tempfile.mkdtemp()
        self.media = tempfile.mkdtemp()

    def requests(self, exercises):
        json.dump({'version': 1, 'exercises': exercises}, open(os.path.join(self.queue, 'requests.json'), 'w'))

    def manifest(self):
        return json.load(open(os.path.join(self.media, 'manifest.json')))

    def test_template_follows_equipment_then_class_then_default(self):
        self.assertEqual(renderer.template_for(MUSTER, {'movementPattern': 'squat', 'equipment': 'bodyweight'}), 'ex-bw-squat')
        self.assertEqual(renderer.template_for(MUSTER, {'movementPattern': 'elbow_flexion', 'equipment': 'ez_bar'}),
                         'pattern-elbow_flexion-barbell')
        self.assertEqual(renderer.template_for(MUSTER, {'movementPattern': 'squat', 'equipment': 'machine'}), 'ex-squat')
        self.assertIsNone(renderer.template_for(MUSTER, {'movementPattern': 'unknown', 'equipment': 'machine'}))

    def test_renders_one_clip_per_template_and_muscles_and_skips_what_needs_none(self):
        self.requests([
            # Eigener Clip in der App: nichts zu tun
            {'slug': 'ex-squat', 'movementPattern': 'squat', 'equipment': 'barbell', 'muscleGroups': ['glutes']},
            # Gleiche Vorlage und Muskeln: ein Clip für beide
            {'slug': 'ex-front-squat', 'movementPattern': 'squat', 'equipment': 'barbell', 'muscleGroups': ['quads', 'core']},
            {'slug': 'ex-zercher-squat', 'movementPattern': 'squat', 'equipment': 'barbell', 'muscleGroups': ['quads', 'core']},
            # Muskeln wie die Vorlage: Musterclip reicht
            {'slug': 'ex-squat-machine', 'movementPattern': 'squat', 'equipment': 'machine',
             'muscleGroups': ['quads', 'glutes', 'core']},
            # Nur Muskeln, die das Modell nicht kennt
            {'slug': 'ex-burpee', 'movementPattern': 'cardio', 'equipment': 'bodyweight', 'muscleGroups': ['full_body']},
        ])
        calls = []
        self.assertEqual(renderer.run_once(self.queue, self.media, 'rig', render_fn=fake_render(calls)), 1)
        self.assertEqual([c['muscles'] for c in calls], [['quads', 'core']])
        self.assertEqual(calls[0]['seq'], renderer.load(os.path.join(renderer.ANIM, 'uebungen/ex-squat.json'))['seq'])
        clips = self.manifest()['clips']
        self.assertEqual(sorted(clips), ['ex-front-squat', 'ex-zercher-squat'])
        self.assertEqual(clips['ex-front-squat'], clips['ex-zercher-squat'])
        self.assertNotIn('patterns', self.manifest())
        # Zweiter Durchgang: nichts Neues
        self.assertEqual(renderer.run_once(self.queue, self.media, 'rig', render_fn=fake_render(calls)), 0)

    def test_removes_clips_of_exercises_that_left_the_requests(self):
        self.requests([{'slug': 'ex-front-squat', 'movementPattern': 'squat', 'equipment': 'barbell', 'muscleGroups': ['quads']}])
        renderer.run_once(self.queue, self.media, 'rig', render_fn=fake_render([]))
        self.requests([])
        renderer.run_once(self.queue, self.media, 'rig', render_fn=fake_render([]))
        self.assertEqual(self.manifest()['clips'], {})
        self.assertEqual(sorted(os.listdir(self.media)), ['manifest.json'])

    def test_limit_renders_one_clip_per_pass(self):
        self.requests([
            {'slug': 'ex-a', 'movementPattern': 'squat', 'equipment': 'barbell', 'muscleGroups': ['quads']},
            {'slug': 'ex-b', 'movementPattern': 'hinge', 'equipment': 'barbell', 'muscleGroups': ['glutes']},
        ])
        self.assertEqual(renderer.run_once(self.queue, self.media, 'rig', render_fn=fake_render([]), limit=1), 1)
        self.assertEqual(list(self.manifest()['clips']), ['ex-a'])

    def test_batch_renders_each_template_once_with_all_muscle_variants(self):
        self.requests([
            {'slug': 'ex-a', 'movementPattern': 'squat', 'equipment': 'barbell', 'muscleGroups': ['quads']},
            {'slug': 'ex-b', 'movementPattern': 'squat', 'equipment': 'barbell', 'muscleGroups': ['glutes']},
            {'slug': 'ex-c', 'movementPattern': 'squat', 'equipment': 'barbell', 'muscleGroups': ['glutes']},
            {'slug': 'ex-d', 'movementPattern': 'hinge', 'equipment': 'barbell', 'muscleGroups': ['glutes']},
        ])
        calls = []

        def render_many(exercises, media, rig, res, samples):
            calls.append([e['muscles'] for e in exercises])
            return {e['id']: fake_render([None] * len(calls[-1]) * len(calls))(e, media, rig, res, samples)
                    for e in exercises}

        self.assertEqual(renderer.run_batch(self.queue, self.media, 'rig', only={'ex-squat'}, render_many_fn=render_many), 2)
        self.assertEqual(calls, [[['quads'], ['glutes']]])
        clips = self.manifest()['clips']
        self.assertEqual(sorted(clips), ['ex-a', 'ex-b', 'ex-c'])
        self.assertEqual(clips['ex-b'], clips['ex-c'])
        # Zweiter Rechner für die übrigen Vorlagen, dann ist alles da
        self.assertEqual(renderer.run_batch(self.queue, self.media, 'rig', render_many_fn=render_many), 1)
        self.assertEqual(renderer.run_batch(self.queue, self.media, 'rig', render_many_fn=render_many), 0)
        self.assertEqual(sorted(self.manifest()['clips']), ['ex-a', 'ex-b', 'ex-c', 'ex-d'])

    def test_skips_clips_the_app_already_brings(self):
        self.requests([{'slug': 'ex-a', 'movementPattern': 'squat', 'equipment': 'barbell', 'muscleGroups': ['quads']},
                       {'slug': 'ex-b', 'movementPattern': 'squat', 'equipment': 'barbell', 'muscleGroups': ['glutes']}])
        key = renderer.load_state(self.queue, self.media)[0]['ex-a'][0]
        app = os.path.join(self.queue, 'app.json')
        json.dump({'clips': {'ex-a': {'webm': key + '-12345678.webm'}, 'ex-b': {'webm': 'auto-00000000-1.webm'}}},
                  open(app, 'w'))
        os.environ['APP_MANIFEST'] = app
        try:
            self.assertEqual(sorted(renderer.load_state(self.queue, self.media)[0]), ['ex-b'])
        finally:
            del os.environ['APP_MANIFEST']


if __name__ == '__main__':
    unittest.main()
