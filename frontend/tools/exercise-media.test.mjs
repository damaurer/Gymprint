// Prüft die Animationen der Übungen (ADR 0118): Manifest, Prüfsummen, Größen, Zuordnung und Grundbestand.
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { mkdirSync, mkdtempSync, readdirSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { describe, it } from 'node:test';

import { adopt, checkMedia, publish, readAssignment, readManifest } from './exercise-media.mjs';

const EXERCISES = ['ex-curl', 'ex-hammercurl', 'ex-squat', 'ex-row'].map((id) => ({ id }));
const ASSIGNMENT = {
  'ex-curl': { motion: 'm-curl-stand' },
  'ex-hammercurl': { motion: 'm-curl-stand', axis: 'y' },
  'ex-squat': { motion: null, legacy: true },
  'ex-row': { motion: null, reason: 'Charge noch offen' },
};

function clipSource(id, video) {
  const source = mkdtempSync(join(tmpdir(), 'gp-media-src-'));
  mkdirSync(join(source, id), { recursive: true });
  writeFileSync(join(source, id, 'clip.webm'), `webm ${video}`);
  writeFileSync(join(source, id, 'clip.mp4'), video);
  writeFileSync(join(source, id, 'poster.webp'), 'bild');
  writeFileSync(join(source, id, 'meta.json'), JSON.stringify({ frames: 48, fps: 24, size: 480 }));
  return source;
}

function sharedClip(dir, key, text) {
  const entry = { bytes: `video ${text}`.length, durationMs: 2000, size: 480 };
  for (const [field, ext] of [
    ['webm', 'webm'],
    ['video', 'mp4'],
    ['poster', 'webp'],
  ]) {
    const content = `${field} ${text}`;
    const hash = createHash('sha256').update(content).digest('hex').slice(0, 8);
    entry[field] = `clip-${key}-${hash}.${ext}`;
    writeFileSync(join(dir, entry[field]), content);
  }
  return entry;
}

function batch(clips) {
  const dir = mkdtempSync(join(tmpdir(), 'gp-batch-'));
  const entries = {};
  for (const [id, [key, text]] of Object.entries(clips)) entries[id] = sharedClip(dir, key, text);
  writeFileSync(join(dir, 'manifest.json'), JSON.stringify({ version: 2, clips: entries }));
  return dir;
}

describe('Animationen der Übungen', () => {
  it('Manifest und Dateien in public/exercise-media passen zur Zuordnung', () => {
    assert.deepEqual(checkMedia(), []);
  });

  it('zeigt nur Clips von Übungen mit geprüfter Bewegung oder eigenem Kernclip, keine Musterclips', () => {
    const manifest = readManifest();
    const assignment = readAssignment();
    assert.equal(manifest.patterns, undefined);
    for (const id of Object.keys(manifest.clips)) {
      assert.ok(assignment[id]?.motion || assignment[id]?.legacy, id);
    }
    assert.ok(manifest.clips['ex-curl'].webm.startsWith('clip-'));
  });

  it('übernimmt eigene Clips mit Prüfsumme im Namen und ersetzt alte Fassungen', () => {
    const dir = mkdtempSync(join(tmpdir(), 'gp-media-'));
    publish(clipSource('ex-squat', 'erste'), dir);
    const manifest = publish(clipSource('ex-squat', 'zweite'), dir);
    const entry = manifest.clips['ex-squat'];
    assert.match(entry.video, /^ex-squat-[0-9a-f]{8}\.mp4$/);
    assert.match(entry.webm, /^ex-squat-[0-9a-f]{8}\.webm$/);
    assert.equal(entry.durationMs, 2000);
    assert.equal(entry.bytes, 'zweite'.length);
    assert.equal(readdirSync(dir).length, 4);
    assert.deepEqual(checkMedia({ dir, exercises: EXERCISES, builtIn: false }), []);
  });

  it('übernimmt den Stapellauf: neue Clips ersetzen alte, eigene nur für Kernübungen mit legacy', () => {
    const dir = mkdtempSync(join(tmpdir(), 'gp-media-'));
    publish(clipSource('ex-squat', 'kern'), dir);
    publish(clipSource('ex-row', 'alt'), dir);
    adopt(batch({ 'ex-curl': ['00000001', 'alt'] }), dir, ASSIGNMENT);
    const manifest = adopt(
      batch({
        'ex-curl': ['00000002', 'neu'],
        'ex-hammercurl': ['00000003', 'hammer'],
        // ohne Bewegung in der Zuordnung: nicht übernehmen
        'ex-row': ['00000004', 'muster'],
      }),
      dir,
      ASSIGNMENT,
    );
    assert.deepEqual(Object.keys(manifest.clips), ['ex-curl', 'ex-hammercurl', 'ex-squat']);
    assert.match(manifest.clips['ex-curl'].webm, /^clip-00000002-/);
    assert.match(manifest.clips['ex-squat'].webm, /^ex-squat-/);
    assert.equal(readdirSync(dir).length, 10);
    assert.deepEqual(
      checkMedia({ dir, exercises: EXERCISES, builtIn: true, assignment: ASSIGNMENT }),
      [],
    );
  });

  it('erlaubt neue Übungen nur auf dem Volume', () => {
    const dir = mkdtempSync(join(tmpdir(), 'gp-media-'));
    const entry = sharedClip(dir, '1a2b3c4d', 'geteilt');
    const manifest = {
      version: 2,
      clips: { 'ex-curl': entry, 'ex-0b1c2d3e-0000-4000-8000-000000000001': entry },
    };
    assert.deepEqual(checkMedia({ dir, manifest, exercises: EXERCISES, builtIn: false }), []);
    const errors = checkMedia({
      dir,
      manifest,
      exercises: EXERCISES,
      builtIn: true,
      assignment: {},
    });
    assert.ok(
      errors.includes('ex-0b1c2d3e-0000-4000-8000-000000000001: keine Übung des Grundbestands'),
    );
  });

  it('meldet Clips ohne Bewegung, fehlende Clips, Musterfelder, fehlende Dateien und falsche Prüfsummen', () => {
    const dir = mkdtempSync(join(tmpdir(), 'gp-media-'));
    writeFileSync(join(dir, 'ex-row-00000000.mp4'), 'clip');
    writeFileSync(join(dir, 'übrig.txt'), 'x');
    const manifest = {
      version: 2,
      clips: {
        'ex-row': {
          webm: 'ex-row-22222222.webm',
          video: 'ex-row-00000000.mp4',
          poster: 'ex-row-11111111.webp',
          bytes: 4,
          durationMs: 2000,
          size: 480,
        },
        'ex-squat': sharedClip(dir, '00000009', 'falsch'),
      },
      patterns: { elbow_flexion: { default: 'pattern-elbow_flexion' } },
    };
    const errors = checkMedia({
      dir,
      manifest,
      exercises: EXERCISES,
      builtIn: true,
      assignment: ASSIGNMENT,
    });
    assert.ok(
      errors.includes('patterns und equipmentClasses gibt es nicht mehr (keine Musterclips)'),
    );
    assert.ok(errors.includes('ex-row: eigener Clip nur für Kernübungen mit legacy'));
    assert.ok(errors.includes('ex-squat: Clip ohne geprüfte Bewegung in zuordnung.json'));
    assert.ok(errors.includes('ex-curl: Clip fehlt (m-curl-stand)'));
    assert.ok(errors.includes('ex-row: Prüfsumme von ex-row-00000000.mp4 passt nicht'));
    assert.ok(errors.includes('ex-row: ex-row-11111111.webp fehlt'));
    assert.ok(errors.includes('übrig.txt: Datei ohne Eintrag im Manifest'));
  });
});
