import { isNumberWord, prefilter } from './prefilter';

const PLAN = {
  exerciseNames: ['Bankdrücken mit Langhantel', 'Kniebeuge', 'Latzug', 'Bench Press'],
};

/** Befehle aus dem Handbuch (docs/03 A5.1b) in beiden Sprachen: alle müssen durch. */
const COMMANDS = [
  'Fertig',
  'Satz fertig',
  'Wie geplant',
  'Acht Wiederholungen mit achtzig Kilo',
  'Acht mal achtzig',
  'Satz fertig, 80 Kilo, 8',
  'Zehn Wiederholungen',
  'Zweiundachtzig fünf',
  'Plus zweieinhalb',
  'Gleich wie letztes Mal, Satz',
  'Pause überspringen',
  'Dreißig Sekunden mehr',
  'Nächste Übung',
  'Zurück',
  'Übung überspringen, Gerät belegt',
  'Gerät defekt',
  'Ersatz vorschlagen',
  'Noch ein Satz',
  'Rückgängig',
  'Letzten Satz korrigieren auf sieben',
  'Wie viele Sätze noch?',
  'Start',
  'Stopp',
  'Runde fertig',
  'Links zwölf',
  'Rechts zehn',
  'Distanz fünfhundert Meter',
  'Stufe acht',
  'Sitzhöhe fünf',
  'Training beenden',
  'Hundertzwanzig',
  'Anderthalb Minuten',
  'Gymprint, was kommt als Nächstes?',
  'Jetzt Kniebeuge',
  'Bankdrücken',
  'Done',
  'Set done',
  'Eight reps at eighty kilos',
  'Eighty two point five',
  'Twelve',
  'Skip rest',
  'Next exercise',
  'Undo',
  'Thirty seconds more',
  'Round done',
  'Level eight',
  'Bench press',
  'Coach, how many sets left?',
];

/**
 * Gespräche und Geräusche im Studio (FA-VOICE-01a): nichts davon ist ein Befehl, alles muss verworfen werden. Sätze mit
 * Zahlen oder Befehlswörtern („Ich hab heute drei Stunden geschlafen“) lässt der Filter bewusst durch; sie prüft die
 * Auswertung (#74). Der Katalog enthält deshalb typische Gespräche ohne solche Wörter, wie sie am häufigsten vorkommen.
 */
const CONVERSATIONS = [
  'Bist du noch lange an der Bank?',
  'Wie war dein Wochenende?',
  'Kannst du mal kurz helfen?',
  'Ist das hier frei?',
  'Die Musik ist heute echt laut.',
  'Hast du Wasser dabei?',
  'Ich hab heute kaum geschlafen.',
  'Wo ist denn die andere Hantel hin?',
  'Boah, ist das anstrengend.',
  'Na, alles klar bei dir?',
  'Ich glaube, das reicht für heute.',
  'Hast du das Spiel gestern gesehen?',
  'Darf ich mich reinwechseln?',
  'Ein bisschen leichter wäre besser.',
  'Untertitel im Auftrag des ZDF',
  'Vielen Dank fürs Zuschauen!',
  'Tschüss, bis morgen!',
  'Ja, genau so.',
  'Is this machine free?',
  'How was your weekend?',
  'Can you spot me?',
  'The music is really loud today.',
  'I think that is enough for today.',
  'Thanks for watching!',
  'Did you see the game last night?',
  'One of those days.',
  'Okay',
  'Hmm',
  '',
  '...',
];

describe('prefilter (FA-VOICE-01a)', () => {
  it.each(COMMANDS)('lets the command „%s“ through', (text) => {
    expect(prefilter(text, PLAN)).not.toBeNull();
  });

  it.each(CONVERSATIONS)('discards the conversation „%s“', (text) => {
    expect(prefilter(text, PLAN)).toBeNull();
  });

  it('names the reason', () => {
    expect(prefilter('Gymprint, wie viele noch', PLAN)).toBe('address');
    expect(prefilter('80', PLAN)).toBe('number');
    expect(prefilter('Kilo', PLAN)).toBe('unit');
    expect(prefilter('Rückgängig', PLAN)).toBe('command');
    expect(prefilter('Latzug', PLAN)).toBe('exercise');
  });

  it('lets answers through only while a question waits (#74)', () => {
    expect(prefilter('Ja', PLAN)).toBeNull();
    expect(prefilter('Nein', PLAN)).toBeNull();
    expect(prefilter('Ja', { ...PLAN, expectsAnswer: true })).toBe('command');
    expect(prefilter('No', { ...PLAN, expectsAnswer: true })).toBe('command');
    // Alle Antworten, die die Auswertung versteht (Prüfung #74)
    for (const answer of ['Nee', 'Passt', 'Stimmt', 'Okay', 'Falsch', 'Korrekt', 'Jawohl'])
      expect(prefilter(answer, { ...PLAN, expectsAnswer: true }), answer).toBe('command');
    expect(prefilter('Gleich wie letztes Mal', PLAN)).toBe('command');
    expect(prefilter('Same as last time', PLAN)).toBe('command');
  });

  it('only counts exercise names of the current plan', () => {
    expect(prefilter('Kreuzheben', PLAN)).toBeNull();
    expect(prefilter('Kreuzheben', { exerciseNames: ['Kreuzheben'] })).toBe('exercise');
  });

  it('recognizes number words in both languages', () => {
    for (const word of [
      'acht',
      'zweiundachtzig',
      'hundertzwanzig',
      'zweieinhalb',
      'dreissig',
      'twelve',
      'eighty',
    ]) {
      expect(isNumberWord(word)).toBe(true);
    }
    for (const word of ['achtung', 'elfen', 'zweite', 'often', 'none']) {
      expect(isNumberWord(word)).toBe(false);
    }
  });
});
