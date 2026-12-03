// Anhang C (#127): Die Tabelle der Tastaturkürzel entspricht dem Katalog der App.
// Läuft mit `pnpm test:a11y` in `pnpm test:ci`. Neu erzeugen mit `pnpm a11y:docs`.
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { describe, it } from 'node:test';

import { TARGET, keyLabel, render } from './shortcuts-doc.mjs';

describe('Anhang C Tastaturkürzel', () => {
  it('ist aus dem aktuellen Katalog erzeugt', () => {
    assert.equal(readFileSync(TARGET, 'utf8'), render(), 'node tools/shortcuts-doc.mjs ausführen');
  });

  it('beschriftet Tasten wie die Übersicht der App', () => {
    assert.equal(keyLabel('Ctrl+z'), '<kbd>Strg/⌘</kbd> + <kbd>Z</kbd>');
    assert.equal(keyLabel('Alt+ArrowUp'), '<kbd>Alt</kbd> + <kbd>↑</kbd>');
    assert.equal(keyLabel(' '), '<kbd>Leertaste</kbd>');
  });
});

describe('Prüfliste Barrierefreiheit', async () => {
  const { DOC, designIds, problems, render } = await import('./a11y-checklist.mjs');

  it('deckt alle 88 Screen-IDs ab, jede mit Route, E2E-Test oder Begründung', () => {
    assert.equal(designIds().length, 88);
    assert.deepEqual(problems(), []);
  });

  it('meldet eine fehlende ID und einen fehlenden Test', () => {
    const errors = problems([{ id: 'Main', title: 'x', e2e: ['gibt-es-nicht.e2e.ts'] }], ['Main', 'Neu']);
    assert.deepEqual(errors, ['Neu fehlt in e2e/screens.ts', 'Main: gibt-es-nicht.e2e.ts fehlt']);
  });

  it('steht aktuell in docs/qualitaet/barrierefreiheit.md', () => {
    const doc = readFileSync(DOC, 'utf8');
    assert.equal(doc, render(doc), 'node tools/a11y-checklist.mjs ausführen');
  });
});

describe('Benutzerhandbuch (#129)', async () => {
  const { HANDBOOK, designScreens, handbookSections, problems, quotedLabels, render, unknownLabels } =
    await import('./handbook-check.mjs');

  it('nennt jede der 88 Screen-IDs in genau einem Abschnitt', () => {
    assert.equal(designScreens().length, 88);
    assert.deepEqual(problems(), []);
  });

  it('hat Anhang C und E auf dem aktuellen Stand', () => {
    const doc = readFileSync(HANDBOOK, 'utf8');
    assert.equal(render(doc), doc, 'node tools/handbook-check.mjs --write ausführen');
  });

  it('verwendet nur Bezeichnungen aus den Texten der App', () => {
    assert.deepEqual(unknownLabels(), []);
  });

  it('meldet fehlende, doppelte und unbekannte IDs', () => {
    const screens = [
      { id: 'Main', title: 'Dashboard' },
      { id: 'Pause', title: 'Pause' },
    ];
    const sections = handbookSections(
      '## 1 A\n\n**Screen-IDs:** `Main`, `Neu` · Route `/`\n\n## 2 B\n\n**Screen-IDs:** `Main`\n',
    );
    assert.deepEqual(problems(screens, sections), [
      'Neu (1 A) gibt es in design/screens.md nicht',
      'Main steht in 1 A und 2 B',
      'Pause fehlt im Handbuch',
    ]);
  });

  it('liest verschachtelte Anführungszeichen und erkennt fremde Bezeichnungen', () => {
    assert.deepEqual(quotedLabels('Tippe auf „Teilen › „Zum Home-Bildschirm““.'), [
      'Zum Home-Bildschirm',
      'Teilen › „Zum Home-Bildschirm“',
    ]);
    const texts = ['satz abschließen', 'satz \u0000 von \u0000'];
    assert.deepEqual(unknownLabels('„Satz abschließen“, „Satz 2 von 4“, „Satz beenden!“', texts), [
      'Satz beenden!',
    ]);
  });
});
