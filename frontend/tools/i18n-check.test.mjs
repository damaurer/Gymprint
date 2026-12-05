import assert from 'node:assert/strict';
import { mkdtempSync, mkdirSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { describe, it } from 'node:test';

import { checkKeys, checkTemplates, hardcodedTexts } from './i18n-check.mjs';

const root = join(fileURLToPath(new URL('.', import.meta.url)), '..');

function fixture(files) {
  const dir = mkdtempSync(join(tmpdir(), 'gp-i18n-'));
  for (const [path, content] of Object.entries(files)) {
    mkdirSync(join(dir, path, '..'), { recursive: true });
    writeFileSync(join(dir, path), typeof content === 'string' ? content : JSON.stringify(content));
  }
  return dir;
}

describe('Übersetzungen', () => {
  it('sind im Projekt vollständig und ohne feste Texte', () => {
    assert.deepEqual(checkKeys(join(root, 'public/i18n')), []);
    assert.deepEqual(checkTemplates(join(root, 'src/app')), []);
  });

  it('melden fehlende und leere Schlüssel, auch je Bereich', () => {
    const dir = fixture({
      'de.json': { a: { b: 'Text', c: 'Mehr' } },
      'en.json': { a: { b: 'Text', c: '' } },
      'plans/de.json': { plans: { title: 'Pläne' } },
    });
    const errors = checkKeys(dir);
    assert.ok(errors.some((e) => e.includes('a.c ist in en.json leer')));
    assert.ok(errors.some((e) => e.includes('plans: en.json fehlt')));
  });

  it('finden festen Text zwischen Tags, aber keine Übersetzung oder Code', () => {
    assert.deepEqual(hardcodedTexts('<button>Speichern</button>'), ['Speichern']);
    assert.deepEqual(hardcodedTexts("<p>{{ 'a.b' | translate }}</p>"), []);
    assert.deepEqual(hardcodedTexts('<span>{{ count }} · 42 kg</span>'), []);
    assert.deepEqual(hardcodedTexts('<code>radius-{{ r }}</code><kbd>Strg</kbd>'), []);
    assert.deepEqual(hardcodedTexts('@if (x) {<b>GYMPRINT</b>} @else {<i>Fehler</i>}'), ['Fehler']);
    assert.deepEqual(
      hardcodedTexts("@let m = mode(); @switch (m) { @case ('a') {<b>Text</b>} @default {<i>Leer</i>} }"),
      ['Text', 'Leer'],
    );
  });
});
