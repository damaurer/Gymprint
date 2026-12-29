import {
  REVEAL_CATCH_UP_SECONDS,
  REVEAL_WORDS_PER_SECOND,
  closeOpenMarks,
  nextStep,
  revealSpeed,
} from './answer-reveal';

function steps(text: string): string[] {
  const parts: string[] = [];
  for (let from = 0; from < text.length;) {
    const end = nextStep(text, from);
    expect(end).toBeGreaterThan(from);
    parts.push(text.slice(from, end));
    from = end;
  }
  return parts;
}

describe('nextStep', () => {
  it('goes word by word and keeps the white space', () => {
    expect(steps('Heute ist\n\nRücken dran. ')).toEqual([
      'Heute',
      ' ist',
      '\n\nRücken',
      ' dran.',
      ' ',
    ]);
  });

  it('never splits a link or a table row', () => {
    expect(steps('Öffne **[deinen Plan](/plans/p-9)** jetzt')).toEqual([
      'Öffne',
      ' **[deinen Plan](/plans/p-9)**',
      ' jetzt',
    ]);
    expect(steps('| Satz | kg |\n| --- | --- |\n| 1 | 80 |\nGut')).toEqual([
      '| Satz | kg |\n| --- | --- |',
      '\n| 1 | 80 |',
      '\nGut',
    ]);
  });
});

describe('revealSpeed', () => {
  it('keeps a readable pace and speeds up with the backlog', () => {
    expect(revealSpeed(12)).toBe(REVEAL_WORDS_PER_SECOND);
    expect(revealSpeed(6_000)).toBeCloseTo(1_000 / REVEAL_CATCH_UP_SECONDS);
  });
});

describe('closeOpenMarks', () => {
  it.each([
    ['Das ist **sehr', 'Das ist **sehr**'],
    ['Das ist **sehr gut**', 'Das ist **sehr gut**'],
    ['Das ist **', 'Das ist '],
    ['Nimm `3x', 'Nimm `3x`'],
    ['```\na ** b', '```\na ** b'],
    ['Fertig.', 'Fertig.'],
  ])('%j becomes %j', (partial, closed) => expect(closeOpenMarks(partial)).toBe(closed));
});
