import grundbestand from '../../../../../docs/daten/uebungen-grundbestand.json';
import type { LibraryExercise } from './exercise-library';
import {
  ExerciseSearchIndex,
  editDistance,
  normalizeSearchText,
  trigramSimilarity,
} from './exercise-search';

interface FileExercise {
  id: string;
  nameDe: string;
  nameEn: string;
  aliases: string[];
  category: string;
  equipment: string;
  muscleGroups: string[];
}

/** Der echte Grundbestand (1.520 Übungen) in der Form des Gesamtabzugs; für die Suche reichen die Namen. */
const library: LibraryExercise[] = (grundbestand.exercises as FileExercise[]).map(
  (e) =>
    ({
      ...e,
      id: e.id,
      slug: e.id,
      active: true,
      origin: 'library',
      reviewStatus: 'unreviewed',
    }) as unknown as LibraryExercise,
);

function exercise(id: string, nameDe: string, nameEn: string, aliases: string[] = []) {
  return { id, nameDe, nameEn, aliases } as unknown as LibraryExercise;
}

describe('normalizeSearchText', () => {
  // Dieselben Fälle wie ExerciseSearchTextTest auf dem Server (ADR 0029)
  it('folds like the server', () => {
    expect(normalizeSearchText('Bankdrücken')).toBe('bankdruecken');
    expect(normalizeSearchText('  BANKDRUECKEN ')).toBe('bankdruecken');
    expect(normalizeSearchText('Kreuzheben (Rumänisch)')).toBe('kreuzheben rumaenisch');
    expect(normalizeSearchText('Fußheben')).toBe('fussheben');
    expect(normalizeSearchText('Développé couché')).toBe('developpe couche');
    expect(normalizeSearchText('3/4 Sit-Up')).toBe('3 4 sit up');
    expect(normalizeSearchText('%_*')).toBe('');
    expect(normalizeSearchText('Bankdrücken'.normalize('NFD'))).toBe('bankdruecken');
    expect(normalizeSearchText('Bankdrücken', false)).toBe('bankdrucken');
  });
});

describe('editDistance', () => {
  it('counts insertions, deletions, substitutions and swaps of neighbours', () => {
    expect(editDistance('squat', 'squat', 1)).toBe(0);
    expect(editDistance('sqaut', 'squat', 1)).toBe(1);
    expect(editDistance('squt', 'squat', 1)).toBe(1);
    expect(editDistance('kniebeuhe', 'kniebeuge', 2)).toBe(1);
    expect(editDistance('abc', 'xyz', 1)).toBe(2);
  });
});

describe('ExerciseSearchIndex', () => {
  const small = new ExerciseSearchIndex([
    exercise('1', 'Kniebeuge', 'Squat'),
    exercise('2', 'Frontkniebeuge', 'Front Squat'),
    exercise('3', 'Bankdrücken', 'Bench Press', ['Flachbankdrücken']),
    exercise('4', 'Bulgarische Kniebeuge', 'Bulgarian Split Squat'),
    exercise('5', 'Kreuzheben', 'Deadlift'),
  ]);
  const ids = (query: string, lang: 'de' | 'en' = 'de') =>
    small.search(query, { lang }).map((e) => e.id);

  it('finds by German and English name, ignoring case and umlauts', () => {
    expect(ids('Kniebeuge')[0]).toBe('1');
    expect(ids('kniebeuge')[0]).toBe('1');
    expect(ids('squat')[0]).toBe('1');
    expect(ids('bankdrucken')).toEqual(['3']);
    expect(ids('Bankdruecken')).toEqual(['3']);
    expect(ids('flachbank')).toEqual(['3']);
  });

  it('finds prefixes, parts of words and typos', () => {
    expect(ids('knie')).toEqual(expect.arrayContaining(['1', '4']));
    expect(ids('beuge')).toEqual(expect.arrayContaining(['1', '2', '4']));
    expect(ids('kniebeuhe')).toContain('1');
    expect(ids('dedlift')).toEqual(['5']);
    expect(ids('xyz')).toEqual([]);
  });

  it('needs every word of the query and ranks the closest name first', () => {
    expect(ids('front squat')).toEqual(['2']);
    expect(ids('squat', 'en')).toEqual(['1', '2', '4']);
    // Ganzes Wort vor Teilwort: „Bulgarische Kniebeuge“ vor „Frontkniebeuge“
    expect(ids('kniebeuge')).toEqual(['1', '4', '2']);
  });

  it('lists everything by name without a query, filtered', () => {
    expect(ids('')).toEqual(['3', '4', '2', '1', '5']);
    expect(small.search('', { lang: 'en', filter: (e) => e.id !== '1' }).map((e) => e.id)).toEqual([
      '3',
      '4',
      '5',
      '2',
    ]);
  });

  describe('with the full base library', () => {
    const index = new ExerciseSearchIndex(library);

    it('finds squats in German, lower case and English', () => {
      for (const query of ['Kniebeuge', 'kniebeuge', 'squat']) {
        const results = index.search(query, { lang: 'de' });
        expect(results.length).toBeGreaterThan(10);
        expect(normalizeSearchText(results[0].nameDe + ' ' + results[0].nameEn)).toMatch(
          /kniebeuge|squat/,
        );
      }
    });

    it('answers each keystroke in well under 30 ms', () => {
      // Tippen wie auf dem Gerät: jede Eingabe eine Suche, dazu Tippfehler und zwei Wörter
      const typed = [
        'k',
        'kn',
        'kni',
        'knie',
        'knieb',
        'kniebe',
        'kniebeu',
        'kniebeug',
        'kniebeuge',
      ];
      const queries = [...typed, 'squat', 'bankdrucken', 'kniebeuhe', 'rudern kabel', 'latziehen'];
      index.search('warmup', { lang: 'de' });
      const started = performance.now();
      const rounds = 5;
      for (let i = 0; i < rounds; i++)
        for (const query of queries) index.search(query, { lang: 'de' });
      const perQuery = (performance.now() - started) / (rounds * queries.length);
      // Budget auf dem Mittelklasse-Smartphone 30 ms; der Testrechner ist schneller, daher ein Drittel davon
      expect(perQuery).toBeLessThan(10);
    });
  });
});

describe('duplicate check (FA-EXER-14)', () => {
  const index = new ExerciseSearchIndex(library);
  const names = (exercises: LibraryExercise[]) => exercises.map((e) => e.nameDe);

  it('measures similarity like pg_trgm', () => {
    expect(trigramSimilarity('bankdruecken', 'bankdruecken')).toBe(1);
    expect(trigramSimilarity('bankdruecken', 'bankdruecken lh')).toBeCloseTo(13 / 16);
    expect(trigramSimilarity('bankdruecken', 'kniebeuge')).toBeLessThan(0.2);
    expect(trigramSimilarity('', 'kniebeuge')).toBe(0);
  });

  it('suggests „Bankdrücken“ when the person types „Bankdruecken“', () => {
    const similar = index.similar(['Bankdruecken'], { lang: 'de' });
    expect(similar.length).toBeGreaterThan(0);
    expect(similar.length).toBeLessThanOrEqual(3);
    expect(names(similar)[0]).toMatch(/^Bankdrücken/);
  });

  it('finds the other language and aliases, but not loosely related exercises', () => {
    expect(names(index.similar(['bench press'], { lang: 'de' }))).toContain('Bankdrücken LH');
    expect(index.similar(['Meadows Ruder Spezial Quokka'], { lang: 'de' })).toEqual([]);
    expect(index.similar(['ab'], { lang: 'de' })).toEqual([]);
    const own = new ExerciseSearchIndex([exercise('o1', 'Mein Rudern', 'My row', ['Quokka-Zug'])]);
    expect(own.similar(['Quokka Zug'], { lang: 'de' }).map((e) => e.id)).toEqual(['o1']);
    expect(own.similar(['Quokka Zug'], { lang: 'de', exclude: new Set(['o1']) })).toEqual([]);
  });
});
