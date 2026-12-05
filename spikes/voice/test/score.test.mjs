import assert from 'node:assert/strict';
import { describe, it } from 'node:test';

import { extractCommands, extractNumbers, germanWord, score, summarize } from '../src/score.js';

describe('germanWord', () => {
  for (const [word, value] of [
    ['acht', 8], ['zwölf', 12], ['zweiundachtzig', 82], ['hundert', 100], ['hundertzwanzig', 120],
    ['einhundertzweiundzwanzig', 122], ['zweiundachtzigeinhalb', 82.5], ['zweihundert', 200], ['kilo', null],
  ]) {
    it(`${word} → ${value}`, () => assert.equal(germanWord(word), value));
  }
});

describe('extractNumbers', () => {
  for (const [lang, text, numbers] of [
    ['de', 'Satz fertig, 80 Kilo, 8 Wiederholungen.', [80, 8]],
    ['de', 'zweiundachtzig fünf', [82.5]],
    ['de', 'Zweiundachtzig Komma fünf Kilo', [82.5]],
    ['de', '82,5 Kilo', [82.5]],
    ['de', 'acht mal achtzig', [8, 80]],
    ['de', 'plus 2,5', [2.5]],
    ['de', 'Pause verlängern, 30 Sekunden mehr', [30]],
    ['de', 'Machen wir eine Pause', []],
    ['de', 'zehn Wiederholungen', [10]],
    ['en', 'Set done, 80 kilos, 8 reps.', [80, 8]],
    ['en', 'eighty two point five', [82.5]],
    ['en', 'one hundred twenty five pounds', [125]],
    ['en', 'eight times eighty', [8, 80]],
    ['en', '82.5 kilos', [82.5]],
    ['en', 'eighty and a half', [80.5]],
  ]) {
    it(`${lang}: ${text}`, () => assert.deepEqual(extractNumbers(text, lang), numbers));
  }
});

describe('extractCommands', () => {
  it('findet deutsche Befehle', () => {
    assert.deepEqual(extractCommands('Satz fertig, 80 Kilo, 8 Wiederholungen', 'de'), ['complete-set', 'reps', 'weight']);
    assert.deepEqual(extractCommands('Pause überspringen', 'de'), ['skip-rest']);
    assert.deepEqual(extractCommands('Rückgängig!', 'de'), ['undo']);
  });

  it('findet englische Befehle', () => {
    assert.deepEqual(extractCommands('Skip the rest.', 'en'), ['skip-rest']);
    assert.deepEqual(extractCommands('Next exercise', 'en'), ['next-exercise']);
  });
});

describe('score', () => {
  const entry = { lang: 'de', numbers: [80, 8], commands: ['complete-set', 'weight', 'reps'] };

  it('zählt Treffer', () => {
    assert.deepEqual(score(entry, 'Satz fertig. 80 Kilo, 8 Wiederholungen.'), {
      numbersExpected: 2, numbersHit: 2, extraNumbers: 0, commandsExpected: 3, commandsHit: 3, correct: true,
    });
  });

  it('wertet falsche und zusätzliche Zahlen als Fehler', () => {
    const result = score(entry, 'Satz fertig, 18 Kilo, 8 Wiederholungen, 3');
    assert.equal(result.numbersHit, 1);
    assert.equal(result.extraNumbers, 2);
    assert.equal(result.correct, false);
  });

  it('fasst zusammen', () => {
    const summary = summarize([score(entry, 'Satz fertig 80 Kilo 8 Wiederholungen'), score(entry, 'fertig 80')]);
    assert.equal(summary.items, 2);
    assert.equal(summary.itemsCorrect, 1);
    assert.equal(summary.numberRate, 0.75);
    assert.equal(summary.rate, 7 / 10);
  });
});

describe('Katalog', async () => {
  const { readFile } = await import('node:fs/promises');
  const catalog = JSON.parse(await readFile(new URL('../catalog/katalog.json', import.meta.url), 'utf8'));

  it('hat 30 bis 50 Einträge auf Deutsch und Englisch', () => {
    assert.ok(catalog.items.length >= 30 && catalog.items.length <= 50);
    assert.deepEqual([...new Set(catalog.items.map((i) => i.lang))].sort(), ['de', 'en']);
  });

  it('erkennt jeden Katalogtext als richtig (Auswertung passt zum Katalog)', () => {
    for (const item of catalog.items) {
      assert.ok(score(item, item.text).correct, `${item.id}: ${item.text}`);
    }
  });
});
