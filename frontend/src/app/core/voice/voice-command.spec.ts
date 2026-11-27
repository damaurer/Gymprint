import { type CommandContext, type VoiceIntent, germanNumber, parseCommand } from './voice-command';

const DE: CommandContext = { language: 'de' };
const EN: CommandContext = { language: 'en' };

/**
 * Testkatalog der Grundbefehle (docs/02 §4.3a Qualitätssicherung, #74): je Befehl aus Benutzerhandbuch Anhang A die
 * Varianten auf Deutsch und Englisch, wie Whisper sie schreibt (mit Ziffern, Satzzeichen, ausgeschriebenen Zahlen).
 */
const CATALOG: readonly [string, CommandContext, VoiceIntent | null][] = [
  // Satz abschließen
  ['Fertig', DE, { type: 'complete', values: [] }],
  ['Satz fertig.', DE, { type: 'complete', values: [] }],
  ['Geschafft!', DE, { type: 'complete', values: [] }],
  ['Wie geplant', DE, { type: 'complete', values: [], planned: true }],
  ['Done', EN, { type: 'complete', values: [] }],
  ['Set done.', EN, { type: 'complete', values: [] }],
  ['As planned', EN, { type: 'complete', values: [], planned: true }],
  // Satz mit Werten
  [
    'Acht Wiederholungen mit achtzig Kilo',
    DE,
    {
      type: 'complete',
      values: [
        { value: 8, kind: 'reps' },
        { value: 80, kind: 'weight', unit: 'kg' },
      ],
    },
  ],
  ['Acht mal achtzig', DE, { type: 'complete', values: [{ value: 8 }, { value: 80 }] }],
  ['8 x 80', DE, { type: 'complete', values: [{ value: 8 }, { value: 80 }] }],
  ['8x80', DE, { type: 'complete', values: [{ value: 8 }, { value: 80 }] }],
  [
    'Satz fertig, 80 Kilo, 8',
    DE,
    { type: 'complete', values: [{ value: 80, kind: 'weight', unit: 'kg' }, { value: 8 }] },
  ],
  [
    'Satz fertig, 82,5 Kilo, 8 Wiederholungen.',
    DE,
    {
      type: 'complete',
      values: [
        { value: 82.5, kind: 'weight', unit: 'kg' },
        { value: 8, kind: 'reps' },
      ],
    },
  ],
  [
    'Eight reps at eighty kilos',
    EN,
    {
      type: 'complete',
      values: [
        { value: 8, kind: 'reps' },
        { value: 80, kind: 'weight', unit: 'kg' },
      ],
    },
  ],
  ['Eight times eighty', EN, { type: 'complete', values: [{ value: 8 }, { value: 80 }] }],
  [
    'Set done, 180 pounds, 10.',
    EN,
    { type: 'complete', values: [{ value: 180, kind: 'weight', unit: 'lbs' }, { value: 10 }] },
  ],
  // Nur ein Wert
  ['Zehn Wiederholungen', DE, { type: 'set', values: [{ value: 10, kind: 'reps' }] }],
  ['Zweiundachtzig fünf', DE, { type: 'set', values: [{ value: 82.5 }] }],
  ['Zweiundachtzigeinhalb', DE, { type: 'set', values: [{ value: 82.5 }] }],
  ['82,5 Kilo', DE, { type: 'set', values: [{ value: 82.5, kind: 'weight', unit: 'kg' }] }],
  ['Achtzig komma fünf', DE, { type: 'set', values: [{ value: 80.5 }] }],
  [
    'Hundertzwanzig Kilo',
    DE,
    { type: 'set', values: [{ value: 120, kind: 'weight', unit: 'kg' }] },
  ],
  ['Plus zweieinhalb', DE, { type: 'delta', values: [{ value: 2.5 }] }],
  ['Plus 2,5', DE, { type: 'delta', values: [{ value: 2.5 }] }],
  ['Minus fünf Kilo', DE, { type: 'delta', values: [{ value: -5, kind: 'weight', unit: 'kg' }] }],
  ['Einhalb', DE, { type: 'set', values: [{ value: 0.5 }] }],
  ['Ten reps', EN, { type: 'set', values: [{ value: 10, kind: 'reps' }] }],
  ['Eighty two point five', EN, { type: 'set', values: [{ value: 82.5 }] }],
  ['Eighty-two and a half', EN, { type: 'set', values: [{ value: 82.5 }] }],
  ['Plus two and a half', EN, { type: 'delta', values: [{ value: 2.5 }] }],
  // Letztes Mal
  ['Gleich wie letztes Mal', DE, { type: 'lastTime' }],
  ['Wie letztes Mal', DE, { type: 'lastTime' }],
  ['Same as last time', EN, { type: 'lastTime' }],
  // Pause
  ['Pause überspringen', DE, { type: 'skipRest' }],
  ['Pause beenden', DE, { type: 'skipRest' }],
  ['Skip rest', EN, { type: 'skipRest' }],
  ['Dreißig Sekunden mehr', DE, { type: 'extendRest', seconds: 30 }],
  ['Eine Minute mehr', DE, { type: 'extendRest', seconds: 60 }],
  ['Pause verlängern', DE, { type: 'extendRest', seconds: 30 }],
  ['Thirty seconds more', EN, { type: 'extendRest', seconds: 30 }],
  // Übung wechseln
  ['Nächste Übung', DE, { type: 'next' }],
  ['Weiter', DE, { type: 'next' }],
  ['Next exercise', EN, { type: 'next' }],
  ['Zurück', DE, { type: 'previous' }],
  ['Vorherige Übung', DE, { type: 'previous' }],
  ['Previous exercise', EN, { type: 'previous' }],
  ['Go back', EN, { type: 'previous' }],
  // Überspringen mit Grund
  ['Übung überspringen, Gerät belegt', DE, { type: 'skip', reason: 'equipment_busy' }],
  ['Übung überspringen, Gerät defekt', DE, { type: 'skip', reason: 'equipment_broken' }],
  ['Überspringen, Gerät ist kaputt', DE, { type: 'skip', reason: 'equipment_broken' }],
  ['Überspringen, nicht da', DE, { type: 'skip', reason: 'equipment_missing' }],
  ['Übung überspringen', DE, { type: 'skip', reason: 'other' }],
  ['Skip exercise, machine is busy', EN, { type: 'skip', reason: 'equipment_busy' }],
  ['Skip exercise, broken', EN, { type: 'skip', reason: 'equipment_broken' }],
  // Ersatz, Satz hinzufügen
  ['Ersatz vorschlagen', DE, { type: 'replace' }],
  ['Suggest a replacement', EN, { type: 'replace' }],
  ['Noch ein Satz', DE, { type: 'addSet' }],
  ['Satz hinzufügen', DE, { type: 'addSet' }],
  ['One more set', EN, { type: 'addSet' }],
  ['Add a set', EN, { type: 'addSet' }],
  // Rückgängig und Korrektur
  ['Rückgängig', DE, { type: 'undo' }],
  ['Mach das rückgängig', DE, { type: 'undo' }],
  ['Undo', EN, { type: 'undo' }],
  ['Letzten Satz korrigieren auf sieben', DE, { type: 'correct', values: [{ value: 7 }] }],
  [
    'Korrigiere auf 7 Wiederholungen',
    DE,
    { type: 'correct', values: [{ value: 7, kind: 'reps' }] },
  ],
  ['Correct the last set to seven', EN, { type: 'correct', values: [{ value: 7 }] }],
  // Abfragen
  ['Wie viele Sätze noch?', DE, { type: 'ask', question: 'remaining' }],
  ['Was kommt als Nächstes?', DE, { type: 'ask', question: 'next' }],
  ['Was hatte ich letztes Mal?', DE, { type: 'ask', question: 'lastTime' }],
  ['How many sets left?', EN, { type: 'ask', question: 'remaining' }],
  ["What's next?", EN, { type: 'ask', question: 'next' }],
  ['What did I do last time?', EN, { type: 'ask', question: 'lastTime' }],
  // Timer und Runden
  ['Start', DE, { type: 'start' }],
  ['Los geht’s', DE, { type: 'start' }],
  ['Timer starten', DE, { type: 'start' }],
  ['Stopp', DE, { type: 'stop' }],
  ['Stop timer', EN, { type: 'stop' }],
  ['Runde fertig', DE, { type: 'round' }],
  ['Round done', EN, { type: 'round' }],
  // Seiten
  ['Links zwölf', DE, { type: 'side', side: 'left', values: [{ value: 12 }] }],
  ['Rechts zehn', DE, { type: 'side', side: 'right', values: [{ value: 10 }] }],
  ['Left twelve', EN, { type: 'side', side: 'left', values: [{ value: 12 }] }],
  // Ausdauer und Intervall
  [
    'Distanz fünfhundert Meter',
    DE,
    { type: 'set', values: [{ value: 500, kind: 'distance', unit: 'm' }] },
  ],
  ['Distanz 2,5 km', DE, { type: 'set', values: [{ value: 2.5, kind: 'distance', unit: 'km' }] }],
  ['Stufe acht', DE, { type: 'set', values: [{ value: 8, kind: 'level' }] }],
  ['Level eight', EN, { type: 'set', values: [{ value: 8, kind: 'level' }] }],
  // Geräteeinstellung
  ['Sitzhöhe fünf', DE, { type: 'equipment', name: 'Sitzhöhe', value: '5' }],
  ['Seat height five', EN, { type: 'equipment', name: 'Seat height', value: '5' }],
  // Training beenden
  ['Training beenden', DE, { type: 'end' }],
  ['End workout', EN, { type: 'end' }],
  // Nicht verstanden
  ['Kannst du mal kurz', DE, null],
  ['Satz', DE, null],
  ['Ja', DE, null],
];

describe('parseCommand', () => {
  for (const [text, context, expected] of CATALOG) {
    it(`${context.language}: „${text}“`, () => {
      expect(parseCommand(text, context)).toEqual(expected);
    });
  }

  it('versteht eine Rückfrage mit Ja und Nein', () => {
    const asking = { ...DE, expectsAnswer: true };
    expect(parseCommand('Ja', asking)).toEqual({ type: 'yes' });
    expect(parseCommand('Ja genau', asking)).toEqual({ type: 'yes' });
    expect(parseCommand('Nein', asking)).toEqual({ type: 'no' });
    expect(parseCommand('Yes', { ...EN, expectsAnswer: true })).toEqual({ type: 'yes' });
    expect(parseCommand('No', { ...EN, expectsAnswer: true })).toEqual({ type: 'no' });
    // Ein neuer Befehl ersetzt die Rückfrage
    expect(parseCommand('Achtzig Kilo', asking)).toEqual({
      type: 'set',
      values: [{ value: 80, kind: 'weight', unit: 'kg' }],
    });
  });

  it('nimmt Einstellungen der Übung mit ihrem Namen', () => {
    expect(parseCommand('Polster drei', { ...DE, equipmentNames: ['Polster'] })).toEqual({
      type: 'equipment',
      name: 'Polster',
      value: '3',
    });
    expect(parseCommand('Lehne 4 B', { ...DE, equipmentNames: ['Lehne'] })).toEqual({
      type: 'equipment',
      name: 'Lehne',
      value: '4 B',
    });
  });

  it('hält durch Komma und Leerzeichen getrennte Zahlen auseinander (Prüfung #74)', () => {
    expect(parseCommand('Satz fertig, 80, 8', DE)).toEqual({
      type: 'complete',
      values: [{ value: 80 }, { value: 8 }],
    });
    expect(parseCommand('Achtzig Kilo. 8 Wiederholungen', DE)).toEqual({
      type: 'complete',
      values: [
        { value: 80, kind: 'weight', unit: 'kg' },
        { value: 8, kind: 'reps' },
      ],
    });
    expect(parseCommand('82,5 Kilo', DE)).toEqual({
      type: 'set',
      values: [{ value: 82.5, kind: 'weight', unit: 'kg' }],
    });
    expect(parseCommand('82.5 kilos', EN)).toEqual({
      type: 'set',
      values: [{ value: 82.5, kind: 'weight', unit: 'kg' }],
    });
  });

  it('liest englische Zehner nacheinander als zwei Zahlen (Prüfung #74)', () => {
    expect(parseCommand('twelve eighty', EN)).toEqual({
      type: 'set',
      values: [{ value: 12 }, { value: 80 }],
    });
    expect(parseCommand('twenty twenty', EN)).toEqual({
      type: 'set',
      values: [{ value: 20 }, { value: 20 }],
    });
    expect(parseCommand('one hundred twenty five', EN)).toEqual({
      type: 'set',
      values: [{ value: 125 }],
    });
  });

  it('versteht „one more rep“ als Änderung, nicht als neuen Satz (Prüfung #74)', () => {
    expect(parseCommand('One more rep', EN)).toEqual({
      type: 'delta',
      values: [{ value: 1, kind: 'reps' }],
    });
    expect(parseCommand('Eine Wiederholung weniger', DE)).toEqual({
      type: 'delta',
      values: [{ value: -1, kind: 'reps' }],
    });
    expect(parseCommand('One more', EN)).toEqual({ type: 'addSet' });
    expect(parseCommand('One more set', EN)).toEqual({ type: 'addSet' });
  });

  it('liest deutsche Zahlwörter', () => {
    expect(germanNumber('zweiundachtzig')).toBe(82);
    expect(germanNumber('einundzwanzig')).toBe(21);
    expect(germanNumber('hundertzwanzig')).toBe(120);
    expect(germanNumber('zweihundertfuenfzig')).toBe(250);
    expect(germanNumber('hundertundfuenf')).toBe(105);
    expect(germanNumber('eineinhalb')).toBe(1.5);
    expect(germanNumber('zweieinhalb')).toBe(2.5);
    expect(germanNumber('anderthalb')).toBe(1.5);
    expect(germanNumber('tausend')).toBe(1000);
    expect(germanNumber('zwoelf')).toBe(12);
    expect(germanNumber('bank')).toBeNull();
    expect(germanNumber('und')).toBeNull();
  });
});
