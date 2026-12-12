// Prüft die Animationen der Übungen (ADR 0118): Manifest, Prüfsummen, Größen und Übungen des Grundbestands.
import assert from 'node:assert/strict';
import { mkdirSync, mkdtempSync, readdirSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { describe, it } from 'node:test';

import { checkMedia, publish, readManifest } from './exercise-media.mjs';

describe('Animationen der Übungen', () => {
  it('Manifest und Dateien in public/exercise-media passen zusammen', () => {
    assert.deepEqual(checkMedia(), []);
  });

  it('hat Animationen für die Kernübungen', () => {
    const slugs = Object.keys(readManifest().exercises);
    for (const slug of [
      'ex-squat',
      'ex-bench',
      'ex-deadlift',
      'ex-pullup',
      'ex-pushup',
      'ex-curl',
    ]) {
      assert.ok(slugs.includes(slug), slug);
    }
  });

  it('übernimmt Clips mit Prüfsumme im Namen und ersetzt alte Fassungen', () => {
    const source = mkdtempSync(join(tmpdir(), 'gp-media-src-'));
    const dir = mkdtempSync(join(tmpdir(), 'gp-media-'));
    const write = (video) => {
      mkdirSync(join(source, 'ex-curl'), { recursive: true });
      writeFileSync(join(source, 'ex-curl/clip.webm'), `webm ${video}`);
      writeFileSync(join(source, 'ex-curl/clip.mp4'), video);
      writeFileSync(join(source, 'ex-curl/poster.webp'), 'bild');
      writeFileSync(
        join(source, 'ex-curl/meta.json'),
        JSON.stringify({ frames: 48, fps: 24, size: 480 }),
      );
    };
    write('erste');
    publish(source, dir);
    write('zweite');
    const manifest = publish(source, dir);
    const entry = manifest.exercises['ex-curl'];
    assert.match(entry.video, /^ex-curl-[0-9a-f]{8}\.mp4$/);
    assert.equal(entry.durationMs, 2000);
    assert.equal(entry.bytes, 'zweite'.length);
    assert.match(entry.webm, /^ex-curl-[0-9a-f]{8}\.webm$/);
    assert.equal(readdirSync(dir).length, 4);
    assert.deepEqual(checkMedia({ dir, slugs: new Set(['ex-curl']) }), []);
  });

  it('meldet fremde Übungen, fehlende Dateien und falsche Prüfsummen', () => {
    const dir = mkdtempSync(join(tmpdir(), 'gp-media-'));
    writeFileSync(join(dir, 'ex-curl-00000000.mp4'), 'clip');
    writeFileSync(join(dir, 'übrig.txt'), 'x');
    const manifest = {
      version: 1,
      exercises: {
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
    };
    const errors = checkMedia({ dir, manifest, slugs: new Set(['ex-curl']) });
    assert.ok(errors.includes('ex-curl: Prüfsumme von ex-curl-00000000.mp4 passt nicht'));
    assert.ok(errors.includes('ex-curl: ex-curl-11111111.webp fehlt'));
    assert.ok(errors.includes('ex-unbekannt: keine Übung des Grundbestands'));
    assert.ok(errors.includes('übrig.txt: Datei ohne Eintrag im Manifest'));
  });
});
