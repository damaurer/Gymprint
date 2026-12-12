// Prüft die Animationen der Übungen (ADR 0118): Manifest, Prüfsummen, Größen, Musterclips und Grundbestand.
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { mkdirSync, mkdtempSync, readFileSync, readdirSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { describe, it } from 'node:test';

import { checkMedia, publish, readManifest } from './exercise-media.mjs';

const CURL = [{ id: 'ex-curl', movementPattern: 'elbow_flexion' }];

function clipSource(id, video) {
  const source = mkdtempSync(join(tmpdir(), 'gp-media-src-'));
  mkdirSync(join(source, id), { recursive: true });
  writeFileSync(join(source, id, 'clip.webm'), `webm ${video}`);
  writeFileSync(join(source, id, 'clip.mp4'), video);
  writeFileSync(join(source, id, 'poster.webp'), 'bild');
  writeFileSync(join(source, id, 'meta.json'), JSON.stringify({ frames: 48, fps: 24, size: 480 }));
  return source;
}

describe('Animationen der Übungen', () => {
  it('Manifest und Dateien in public/exercise-media passen zusammen', () => {
    assert.deepEqual(checkMedia(), []);
  });

  it('hat für jedes Bewegungsmuster einen Musterclip und Clips der Kernübungen', () => {
    const manifest = readManifest();
    const library = JSON.parse(
      readFileSync(new URL('../../docs/daten/uebungen-grundbestand.json', import.meta.url), 'utf8'),
    ).exercises;
    for (const exercise of library) {
      assert.ok(manifest.patterns[exercise.movementPattern]?.default, exercise.movementPattern);
    }
    for (const slug of [
      'ex-squat',
      'ex-bench',
      'ex-deadlift',
      'ex-pullup',
      'ex-pushup',
      'ex-curl',
    ]) {
      assert.ok(manifest.clips[slug], slug);
    }
  });

  it('übernimmt Clips mit Prüfsumme im Namen und ersetzt alte Fassungen', () => {
    const dir = mkdtempSync(join(tmpdir(), 'gp-media-'));
    publish(clipSource('ex-curl', 'erste'), dir);
    const manifest = publish(clipSource('ex-curl', 'zweite'), dir);
    const entry = manifest.clips['ex-curl'];
    assert.match(entry.video, /^ex-curl-[0-9a-f]{8}\.mp4$/);
    assert.equal(entry.durationMs, 2000);
    assert.equal(entry.bytes, 'zweite'.length);
    assert.match(entry.webm, /^ex-curl-[0-9a-f]{8}\.webm$/);
    assert.equal(manifest.patterns, undefined);
    assert.equal(readdirSync(dir).length, 4);
    assert.deepEqual(checkMedia({ dir, exercises: CURL, builtIn: false }), []);
  });

  it('schreibt Muster und Geräteklassen ins Manifest der App', () => {
    const dir = mkdtempSync(join(tmpdir(), 'gp-media-'));
    const patterns = join(dir, '..', `muster-${Date.now()}.json`);
    writeFileSync(
      patterns,
      JSON.stringify({
        patterns: { elbow_flexion: { default: 'pattern-elbow_flexion' } },
        equipmentClasses: { ez_bar: 'barbell' },
      }),
    );
    const manifest = publish(clipSource('pattern-elbow_flexion', 'clip'), dir, patterns);
    assert.deepEqual(manifest.equipmentClasses, { ez_bar: 'barbell' });
    assert.deepEqual(checkMedia({ dir, exercises: CURL, builtIn: true }), []);
    assert.deepEqual(
      checkMedia({
        dir,
        exercises: [...CURL, { id: 'ex-squat', movementPattern: 'squat' }],
        builtIn: true,
      }),
      ['squat: kein Musterclip (default)'],
    );
  });

  it('erlaubt auf dem Volume geteilte Clips des Render-Dienstes und neue Übungen', () => {
    const dir = mkdtempSync(join(tmpdir(), 'gp-media-'));
    const entry = {};
    for (const [field, ext] of [
      ['webm', 'webm'],
      ['video', 'mp4'],
      ['poster', 'webp'],
    ]) {
      const content = `${field} geteilt`;
      const hash = createHash('sha256').update(content).digest('hex').slice(0, 8);
      entry[field] = `auto-1a2b3c4d-${hash}.${ext}`;
      writeFileSync(join(dir, entry[field]), content);
    }
    entry.bytes = 'video geteilt'.length;
    entry.durationMs = 2000;
    entry.size = 480;
    const manifest = {
      version: 2,
      clips: { 'ex-curl': entry, 'ex-0b1c2d3e-0000-4000-8000-000000000001': entry },
    };
    assert.deepEqual(checkMedia({ dir, manifest, exercises: CURL, builtIn: false }), []);
    assert.ok(
      checkMedia({ dir, manifest, exercises: CURL, builtIn: true }).includes(
        'ex-curl: webm muss ex-curl-<prüfsumme>.webm heißen',
      ),
    );
  });

  it('meldet fremde Clips, fehlende Dateien, falsche Prüfsummen und fehlende Musterclips', () => {
    const dir = mkdtempSync(join(tmpdir(), 'gp-media-'));
    writeFileSync(join(dir, 'ex-curl-00000000.mp4'), 'clip');
    writeFileSync(join(dir, 'übrig.txt'), 'x');
    const manifest = {
      version: 2,
      clips: {
        'ex-curl': {
          webm: 'ex-curl-22222222.webm',
          video: 'ex-curl-00000000.mp4',
          poster: 'ex-curl-11111111.webp',
          bytes: 4,
          durationMs: 2000,
          size: 480,
        },
        'ex-unbekannt': {
          webm: 'z.webm',
          video: 'x.mp4',
          poster: 'y.webp',
          bytes: 1,
          durationMs: 0,
          size: 480,
        },
      },
      patterns: { elbow_flexion: { default: 'pattern-elbow_flexion' } },
    };
    const errors = checkMedia({ dir, manifest, exercises: CURL, builtIn: true });
    assert.ok(errors.includes('ex-curl: Prüfsumme von ex-curl-00000000.mp4 passt nicht'));
    assert.ok(errors.includes('ex-curl: ex-curl-11111111.webp fehlt'));
    assert.ok(errors.includes('ex-unbekannt: weder Übung des Grundbestands noch Musterclip'));
    assert.ok(errors.includes('übrig.txt: Datei ohne Eintrag im Manifest'));
    assert.ok(errors.includes('elbow_flexion.default: Clip pattern-elbow_flexion fehlt in clips'));
  });
});
