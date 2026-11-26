import type { LibraryExercise } from './exercise-library';

const MARKS = /\p{M}+/gu;
const SEPARATORS = /[^\p{L}\p{N}]+/gu;

/**
 * Dieselbe Normalisierung wie `ExerciseSearchText.normalize` auf dem Server (ADR 0029): klein, `ß` → `ss`, Umlaute
 * gefaltet (`ä` → `ae`), ohne Akzente, Satzzeichen als Leerzeichen. Mit `foldUmlauts = false` die Schreibweise ohne
 * Punkte (`ä` → `a`), die der Suchtext zusätzlich enthält.
 */
export function normalizeSearchText(text: string, foldUmlauts = true): string {
  let lower = text.normalize('NFC').toLowerCase().replaceAll('ß', 'ss');
  if (foldUmlauts) lower = lower.replaceAll('ä', 'ae').replaceAll('ö', 'oe').replaceAll('ü', 'ue');
  return lower.normalize('NFD').replace(MARKS, '').replace(SEPARATORS, ' ').trim();
}

/** Güte eines Worttreffers: genau > Wortanfang > Teilwort > Tippfehler. */
const EXACT = 8;
const PREFIX = 6;
const INFIX = 3;
const TYPO = 2;
/** Teilwörter erst ab dieser Länge, sonst findet „e“ fast alles. */
const MIN_INFIX = 3;
/** Tippfehler erst ab dieser Länge; ab `TWO_TYPOS` sind zwei erlaubt. */
const MIN_TYPO = 4;
const TWO_TYPOS = 8;

/**
 * Abstand nach Damerau-Levenshtein (eingeschränkt: Vertauschen zweier Nachbarn zählt einmal), abgebrochen, sobald er
 * `max` sicher übersteigt. Liefert dann `max + 1`.
 */
export function editDistance(a: string, b: string, max: number): number {
  if (Math.abs(a.length - b.length) > max) return max + 1;
  let previous2: number[] = [];
  let previous = Array.from({ length: b.length + 1 }, (_, j) => j);
  for (let i = 1; i <= a.length; i++) {
    const current = [i];
    let rowMin = i;
    for (let j = 1; j <= b.length; j++) {
      const cost = a[i - 1] === b[j - 1] ? 0 : 1;
      let value = Math.min(previous[j] + 1, current[j - 1] + 1, previous[j - 1] + cost);
      if (i > 1 && j > 1 && a[i - 1] === b[j - 2] && a[i - 2] === b[j - 1]) {
        value = Math.min(value, previous2[j - 2] + 1);
      }
      current.push(value);
      rowMin = Math.min(rowMin, value);
    }
    if (rowMin > max) return max + 1;
    previous2 = previous;
    previous = current;
  }
  return previous[b.length];
}

function matchWord(token: string, word: string): number {
  if (word === token) return EXACT;
  if (word.startsWith(token)) return PREFIX;
  if (token.length >= MIN_INFIX && word.includes(token)) return INFIX;
  if (token.length >= MIN_TYPO) {
    const max = token.length >= TWO_TYPOS ? 2 : 1;
    // Ganzes Wort („kniebeuga“) oder Anfang eines längeren Worts („kneibeu“ → „kniebeuge“)
    if (editDistance(token, word, max) <= max) return TYPO;
    if (word.length > token.length && editDistance(token, word.slice(0, token.length), max) <= max)
      return TYPO;
  }
  return 0;
}

/**
 * Trigramme wie `pg_trgm`: jedes Wort mit zwei Leerzeichen davor und einem danach, Dreiergruppen als Menge. Der Text
 * ist schon normalisiert (`normalizeSearchText`).
 */
export function trigrams(text: string): Set<string> {
  const result = new Set<string>();
  for (const word of text.split(' ')) {
    if (!word) continue;
    const padded = `  ${word} `;
    for (let i = 0; i + 3 <= padded.length; i++) result.add(padded.slice(i, i + 3));
  }
  return result;
}

/** Ähnlichkeit zweier normalisierter Texte wie `similarity()` in `pg_trgm`: gemeinsame durch alle Trigramme. */
export function trigramSimilarity(a: string, b: string): number {
  const left = trigrams(a);
  const right = trigrams(b);
  if (left.size === 0 || right.size === 0) return 0;
  let shared = 0;
  for (const gram of left) if (right.has(gram)) shared++;
  return shared / (left.size + right.size - shared);
}

/** Ab dieser Ähnlichkeit fragt das Formular „Meinst du …?“ (FA-EXER-14, ADR 0031). */
export const SIMILAR_THRESHOLD = 0.55;

interface Entry {
  readonly exercise: LibraryExercise;
  /** Normalisierte Namen in Deutsch und Englisch für die Rangfolge. */
  readonly nameDe: string;
  readonly nameEn: string;
  readonly aliases: readonly string[];
}

export interface SearchOptions {
  /** Sprache der App: Treffer im Namen dieser Sprache stehen vorn, ohne Suchtext wird nach ihm sortiert. */
  readonly lang: 'de' | 'en';
  /** Filter; nur Übungen, für die er `true` liefert. */
  readonly filter?: (exercise: LibraryExercise) => boolean;
}

/**
 * Suchindex im Speicher für die Offline-Suche (#55, ADR 0030): Wörter der Namen beider Sprachen und der Aliasnamen in
 * beiden Schreibweisen, je Wort die Übungen, in denen es vorkommt. Jedes Wort der Anfrage muss in einer Übung
 * vorkommen, genau, als Wortanfang, als Teilwort oder mit einem Tippfehler (ab acht Zeichen zwei). Die Anfrage wird
 * nur gegen die Wortliste geprüft (einige Tausend Wörter), nicht gegen jede Übung.
 */
export class ExerciseSearchIndex {
  private readonly entries: Entry[] = [];
  private readonly postings = new Map<string, number[]>();
  private readonly words: string[];
  private readonly collators = {
    de: new Intl.Collator('de', { sensitivity: 'base', numeric: true }),
    en: new Intl.Collator('en', { sensitivity: 'base', numeric: true }),
  };
  private readonly sorted: { de?: number[]; en?: number[] } = {};

  constructor(exercises: readonly LibraryExercise[]) {
    exercises.forEach((exercise, index) => {
      this.entries.push({
        exercise,
        nameDe: normalizeSearchText(exercise.nameDe),
        nameEn: normalizeSearchText(exercise.nameEn),
        aliases: exercise.aliases.map((alias) => normalizeSearchText(alias)),
      });
      const words = new Set<string>();
      for (const text of [exercise.nameDe, exercise.nameEn, ...exercise.aliases]) {
        if (!text) continue;
        for (const variant of [normalizeSearchText(text), normalizeSearchText(text, false)]) {
          for (const word of variant.split(' ')) if (word) words.add(word);
        }
      }
      for (const word of words) {
        const list = this.postings.get(word);
        if (list) list.push(index);
        else this.postings.set(word, [index]);
      }
    });
    this.words = [...this.postings.keys()];
  }

  get size(): number {
    return this.entries.length;
  }

  /** Treffer in Rangfolge; ohne Suchtext alle (gefilterten) Übungen nach Name in `lang`. */
  search(query: string, options: SearchOptions): LibraryExercise[] {
    const tokens = normalizeSearchText(query).split(' ').filter(Boolean);
    const filter = options.filter ?? (() => true);
    if (tokens.length === 0) {
      return this.byName(options.lang)
        .map((index) => this.entries[index].exercise)
        .filter(filter);
    }

    // Je Wort der Anfrage: beste Güte je Übung
    let scores: Map<number, number> | null = null;
    for (const token of [...new Set(tokens)]) {
      const best = new Map<number, number>();
      for (const word of this.words) {
        const score = matchWord(token, word);
        if (score === 0) continue;
        for (const index of this.postings.get(word)!) {
          if ((best.get(index) ?? 0) < score) best.set(index, score);
        }
      }
      if (scores === null) {
        scores = best;
      } else {
        const next = new Map<number, number>();
        for (const [index, score] of scores) {
          const add = best.get(index);
          if (add !== undefined) next.set(index, score + add);
        }
        scores = next;
      }
      if (scores.size === 0) return [];
    }

    const phrase = tokens.join(' ');
    const collator = this.collators[options.lang];
    const ranked: { entry: Entry; score: number; name: string }[] = [];
    for (const [index, score] of scores ?? []) {
      const entry = this.entries[index];
      if (!filter(entry.exercise)) continue;
      const own = options.lang === 'de' ? entry.nameDe : entry.nameEn;
      const other = options.lang === 'de' ? entry.nameEn : entry.nameDe;
      // Ganzer Name vor Namensanfang, App-Sprache vor anderer Sprache und Aliasnamen
      const others = [other, ...entry.aliases];
      let bonus = 0;
      if (own === phrase) bonus = 50;
      else if (others.includes(phrase)) bonus = 40;
      else if (own.startsWith(phrase)) bonus = 30;
      else if (others.some((name) => name.startsWith(phrase))) bonus = 20;
      ranked.push({ entry, score: score + bonus, name: own });
    }
    ranked.sort(
      (a, b) =>
        b.score - a.score || a.name.length - b.name.length || collator.compare(a.name, b.name),
    );
    return ranked.map(({ entry }) => entry.exercise);
  }

  /**
   * Dublettenprüfung beim Anlegen (FA-EXER-14): Übungen, deren deutscher oder englischer Name oder ein Aliasname dem
   * eingegebenen Namen gleicht oder ähnelt (Trigramm-Ähnlichkeit ab `SIMILAR_THRESHOLD`, Umlaute in beiden
   * Schreibweisen). Kandidaten kommen aus der normalen Suche, damit nicht jede Übung verglichen wird; die ähnlichste
   * zuerst.
   */
  similar(
    names: readonly string[],
    options: { lang: 'de' | 'en'; limit?: number; exclude?: ReadonlySet<string> },
  ): LibraryExercise[] {
    const limit = options.limit ?? 3;
    const queries = [
      ...new Set(names.map((name) => normalizeSearchText(name)).filter((name) => name.length >= 3)),
    ];
    const best = new Map<string, { exercise: LibraryExercise; score: number }>();
    for (const query of queries) {
      for (const exercise of this.search(query, { lang: options.lang }).slice(0, 50)) {
        if (options.exclude?.has(exercise.id)) continue;
        const score = Math.max(
          ...[exercise.nameDe, exercise.nameEn, ...exercise.aliases].flatMap((name) => [
            trigramSimilarity(query, normalizeSearchText(name)),
            trigramSimilarity(query, normalizeSearchText(name, false)),
          ]),
        );
        if (score < SIMILAR_THRESHOLD) continue;
        const previous = best.get(exercise.id);
        if (!previous || previous.score < score) best.set(exercise.id, { exercise, score });
      }
    }
    return [...best.values()]
      .sort((a, b) => b.score - a.score)
      .slice(0, limit)
      .map(({ exercise }) => exercise);
  }

  private byName(lang: 'de' | 'en'): number[] {
    const cached = this.sorted[lang];
    if (cached) return cached;
    const collator = this.collators[lang];
    const name = (index: number) =>
      lang === 'de' ? this.entries[index].exercise.nameDe : this.entries[index].exercise.nameEn;
    const order = this.entries
      .map((_, index) => index)
      .sort((a, b) => collator.compare(name(a), name(b)));
    this.sorted[lang] = order;
    return order;
  }
}
