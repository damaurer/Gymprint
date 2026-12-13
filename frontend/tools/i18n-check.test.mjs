import assert from 'node:assert/strict';
import { mkdtempSync, mkdirSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { describe, it } from 'node:test';

import { checkKeys, checkTemplates, checkUsedKeys, hardcodedTexts, usedKeys } from './i18n-check.mjs';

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
    assert.deepEqual(checkUsedKeys(join(root, 'src/app'), join(root, 'public/i18n')), []);
  });

  it('finden feste Schlüssel in Vorlagen und Code, aber keine zusammengesetzten', () => {
    assert.deepEqual(
      usedKeys(
        "{{ 'onboardingInvite.steps.questions' | translate }} {{ 'a.' + x | translate }}" +
          " translate.instant('b.c'); this.translate.get('d.e-f'); t('g.h'); localStorage.get('x')",
      ),
      ['onboardingInvite.steps.questions', 'b.c', 'd.e-f', 'g.h'],
    );
  });

  it('melden verwendete Schlüssel, die in keiner Übersetzung stehen (gemeinsam oder Bereich)', () => {
    const dir = fixture({
      'public/i18n/de.json': { onboardingInvite: { title: 'Titel' } },
      'public/i18n/en.json': { onboardingInvite: { title: 'Title' } },
      'public/i18n/plans/de.json': { plans: { title: 'Pläne' } },
      'public/i18n/plans/en.json': { plans: { title: 'Plans' } },
      'src/app/invite.ts':
        "template: `{{ 'onboardingInvite.title' | translate }} {{ 'plans.title' | translate }}" +
        " {{ 'onboardingInvite.steps.questions' | translate }}`",
    });
    assert.deepEqual(checkUsedKeys(join(dir, 'src/app'), join(dir, 'public/i18n')), [
      'invite.ts: Schlüssel onboardingInvite.steps.questions fehlt in den Übersetzungen',
    ]);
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
