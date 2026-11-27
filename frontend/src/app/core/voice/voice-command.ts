import type { SkipReason } from '../workout/workout';
import type { VoiceLanguage } from './voice-protocol';

/**
 * Grundbefehle ohne Verbindung (docs/02 §4.3a Stufe 4, FA-VOICE-02, FA-VOICE-05, FA-VOICE-06c, #74): eine feste
 * Regelmenge, die einen erkannten Text in genau eine Absicht übersetzt. Verstanden werden Deutsch und Englisch
 * gleichzeitig (Whisper schreibt manchmal englische Wörter in deutsche Sätze), mit Ziffern, ausgeschriebenen Zahlen,
 * Dezimalangaben („zweiundachtzig fünf“, „zweiundachtzigeinhalb“, „82,5“) und Kurzformen („acht mal achtzig“).
 *
 * Die Funktion kennt nur den Text: Welche Zahl welches Feld meint, wenn keine Einheit dabei ist, entscheidet erst die
 * Ausführung (`voice-action.ts`) mit dem aktiven Satz. Ab #113 wertet online das Sprachmodell aus; diese Regeln bleiben
 * der Rückfall.
 */

/** Art eines gesprochenen Werts aus Einheit oder Befehlswort; ohne beides offen. */
export type SpokenKind = 'weight' | 'reps' | 'time' | 'distance' | 'level' | 'rounds';
/** Einheit, wenn gesagt: Gewicht in kg bzw. lbs, Zeit in Sekunden bzw. Minuten, Strecke in m bzw. km. */
export type SpokenUnit = 'kg' | 'lbs' | 's' | 'min' | 'm' | 'km';

export interface SpokenValue {
  readonly value: number;
  readonly kind?: SpokenKind;
  readonly unit?: SpokenUnit;
}

export type VoiceQuestion = 'remaining' | 'next' | 'lastTime';

/** Absicht eines Befehls; `null` aus `parseCommand` heißt „Nicht verstanden“. */
export type VoiceIntent =
  /** Satz abschließen: ohne Werte mit den angezeigten, sonst mit diesen; `planned` bei „wie geplant“. */
  | { readonly type: 'complete'; readonly values: readonly SpokenValue[]; readonly planned?: true }
  /** Nur diese Werte ändern („Zehn Wiederholungen“, „Zweiundachtzig fünf“). */
  | { readonly type: 'set'; readonly values: readonly SpokenValue[] }
  /** Werte um diesen Betrag ändern („Plus zweieinhalb“, „Zwei Wiederholungen weniger“). */
  | { readonly type: 'delta'; readonly values: readonly SpokenValue[] }
  /** Werte vom letzten Training übernehmen und abschließen. */
  | { readonly type: 'lastTime' }
  | { readonly type: 'skipRest' }
  | { readonly type: 'extendRest'; readonly seconds: number }
  | { readonly type: 'next' }
  | { readonly type: 'previous' }
  | { readonly type: 'skip'; readonly reason: SkipReason }
  | { readonly type: 'replace' }
  | { readonly type: 'addSet' }
  | { readonly type: 'undo' }
  /** Letzten Satz ändern („Letzten Satz korrigieren auf sieben“). */
  | { readonly type: 'correct'; readonly values: readonly SpokenValue[] }
  | { readonly type: 'ask'; readonly question: VoiceQuestion }
  | { readonly type: 'start' }
  | { readonly type: 'stop' }
  | { readonly type: 'round' }
  /** Werte je Seite („Links zwölf“): den Satz dieser Seite mit dem Wert abschließen. */
  | {
      readonly type: 'side';
      readonly side: 'left' | 'right';
      readonly values: readonly SpokenValue[];
    }
  /** Geräteeinstellung („Sitzhöhe fünf“); `name` wie gesagt bzw. wie in der Übung schon vorhanden. */
  | { readonly type: 'equipment'; readonly name: string; readonly value: string }
  | { readonly type: 'end' }
  | { readonly type: 'yes' }
  | { readonly type: 'no' };

export interface CommandContext {
  readonly language: VoiceLanguage;
  /** Namen der Geräteeinstellungen der aktuellen Übung („Sitz“, „Polster“). */
  readonly equipmentNames?: readonly string[];
  /** Eine Rückfrage wartet auf „Ja“ oder „Nein“. */
  readonly expectsAnswer?: boolean;
}

// --- Zahlen ---

const DE_UNITS: Readonly<Record<string, number>> = {
  null: 0,
  ein: 1,
  eins: 1,
  eine: 1,
  zwei: 2,
  zwo: 2,
  drei: 3,
  vier: 4,
  fuenf: 5,
  sechs: 6,
  sieben: 7,
  acht: 8,
  neun: 9,
};
const DE_TEENS: Readonly<Record<string, number>> = {
  zehn: 10,
  elf: 11,
  zwoelf: 12,
  dreizehn: 13,
  vierzehn: 14,
  fuenfzehn: 15,
  sechzehn: 16,
  siebzehn: 17,
  achtzehn: 18,
  neunzehn: 19,
};
const DE_TENS: Readonly<Record<string, number>> = {
  zwanzig: 20,
  dreissig: 30,
  vierzig: 40,
  fuenfzig: 50,
  sechzig: 60,
  siebzig: 70,
  achtzig: 80,
  neunzig: 90,
};
/** Einerstellen vor „und“ bzw. „hundert“ („einundzwanzig“, „sechsundzwanzig“, „siebenhundert“). */
const DE_UNIT_PREFIX: Readonly<Record<string, number>> = {
  ein: 1,
  zwei: 2,
  drei: 3,
  vier: 4,
  fuenf: 5,
  sechs: 6,
  sieben: 7,
  acht: 8,
  neun: 9,
};

function deBelowHundred(word: string): number | null {
  if (word === '') return 0;
  if (word in DE_UNITS) return DE_UNITS[word]!;
  if (word in DE_TEENS) return DE_TEENS[word]!;
  if (word in DE_TENS) return DE_TENS[word]!;
  const and = word.indexOf('und');
  if (and > 0) {
    const unit = DE_UNIT_PREFIX[word.slice(0, and)];
    const tens = DE_TENS[word.slice(and + 3)];
    if (unit !== undefined && tens !== undefined) return tens + unit;
  }
  return null;
}

/** Ein deutsches Zahlwort („zweiundachtzig“, „hundertzwanzig“, „zweiundachtzigeinhalb“, „anderthalb“). */
export function germanNumber(word: string): number | null {
  if (word === 'anderthalb') return 1.5;
  if (word === 'halb' || word === 'einhalb') return 0.5;
  let rest = word;
  let fraction = 0;
  if (rest.endsWith('einhalb')) {
    fraction = 0.5;
    rest = rest.slice(0, -'einhalb'.length);
  }
  let value = 0;
  const thousand = rest.indexOf('tausend');
  if (thousand >= 0) {
    const head = rest.slice(0, thousand);
    const factor = head === '' ? 1 : deBelowHundred(head);
    if (factor === null || factor === 0) return null;
    value += factor * 1000;
    rest = rest.slice(thousand + 'tausend'.length);
  }
  const hundred = rest.indexOf('hundert');
  if (hundred >= 0) {
    const head = rest.slice(0, hundred);
    const factor = head === '' ? 1 : DE_UNIT_PREFIX[head];
    if (factor === undefined) return null;
    value += factor * 100;
    rest = rest.slice(hundred + 'hundert'.length);
    if (rest.startsWith('und')) rest = rest.slice(3);
  }
  const below = deBelowHundred(rest);
  if (below === null) return null;
  // „eineinhalb“: „ein“ + „einhalb“; ein leeres Wort ohne Bruch ist keine Zahl
  if (rest === '' && value === 0 && fraction === 0) return null;
  return value + below + fraction;
}

const EN_SMALL: Readonly<Record<string, number>> = {
  zero: 0,
  one: 1,
  two: 2,
  three: 3,
  four: 4,
  five: 5,
  six: 6,
  seven: 7,
  eight: 8,
  nine: 9,
  ten: 10,
  eleven: 11,
  twelve: 12,
  thirteen: 13,
  fourteen: 14,
  fifteen: 15,
  sixteen: 16,
  seventeen: 17,
  eighteen: 18,
  nineteen: 19,
  twenty: 20,
  thirty: 30,
  forty: 40,
  fifty: 50,
  sixty: 60,
  seventy: 70,
  eighty: 80,
  ninety: 90,
};

/** Zahlwörter, die im Gespräch ständig vorkommen; als Zahl nur direkt vor einer Einheit („eine Minute“). */
const AMBIGUOUS = new Set(['ein', 'eine', 'einen', 'eins', 'one']);

// --- Wörter ---

const UNIT_WORDS: Readonly<Record<string, { kind: SpokenKind; unit?: SpokenUnit }>> = {
  kg: { kind: 'weight', unit: 'kg' },
  kilo: { kind: 'weight', unit: 'kg' },
  kilos: { kind: 'weight', unit: 'kg' },
  kilogramm: { kind: 'weight', unit: 'kg' },
  kilogram: { kind: 'weight', unit: 'kg' },
  kilograms: { kind: 'weight', unit: 'kg' },
  kilogramme: { kind: 'weight', unit: 'kg' },
  pfund: { kind: 'weight', unit: 'lbs' },
  lb: { kind: 'weight', unit: 'lbs' },
  lbs: { kind: 'weight', unit: 'lbs' },
  pound: { kind: 'weight', unit: 'lbs' },
  pounds: { kind: 'weight', unit: 'lbs' },
  wiederholung: { kind: 'reps' },
  wiederholungen: { kind: 'reps' },
  wdh: { kind: 'reps' },
  rep: { kind: 'reps' },
  reps: { kind: 'reps' },
  repetition: { kind: 'reps' },
  repetitions: { kind: 'reps' },
  sekunde: { kind: 'time', unit: 's' },
  sekunden: { kind: 'time', unit: 's' },
  sek: { kind: 'time', unit: 's' },
  s: { kind: 'time', unit: 's' },
  second: { kind: 'time', unit: 's' },
  seconds: { kind: 'time', unit: 's' },
  sec: { kind: 'time', unit: 's' },
  secs: { kind: 'time', unit: 's' },
  minute: { kind: 'time', unit: 'min' },
  minuten: { kind: 'time', unit: 'min' },
  min: { kind: 'time', unit: 'min' },
  minutes: { kind: 'time', unit: 'min' },
  meter: { kind: 'distance', unit: 'm' },
  metern: { kind: 'distance', unit: 'm' },
  meters: { kind: 'distance', unit: 'm' },
  metre: { kind: 'distance', unit: 'm' },
  metres: { kind: 'distance', unit: 'm' },
  m: { kind: 'distance', unit: 'm' },
  km: { kind: 'distance', unit: 'km' },
  kilometer: { kind: 'distance', unit: 'km' },
  kilometern: { kind: 'distance', unit: 'km' },
  kilometers: { kind: 'distance', unit: 'km' },
  kilometre: { kind: 'distance', unit: 'km' },
  kilometres: { kind: 'distance', unit: 'km' },
  runde: { kind: 'rounds' },
  runden: { kind: 'rounds' },
  round: { kind: 'rounds' },
  rounds: { kind: 'rounds' },
};

/** Wörter vor einer Zahl, die ihre Art festlegen („Stufe acht“, „Distanz fünfhundert“). */
const KIND_BEFORE: Readonly<Record<string, SpokenKind>> = {
  stufe: 'level',
  level: 'level',
  intensitaet: 'level',
  intensity: 'level',
  widerstand: 'level',
  resistance: 'level',
  distanz: 'distance',
  strecke: 'distance',
  distance: 'distance',
  gewicht: 'weight',
  weight: 'weight',
};

const YES = new Set([
  'ja',
  'jawohl',
  'jo',
  'jap',
  'genau',
  'richtig',
  'korrekt',
  'stimmt',
  'passt',
  'yes',
  'yeah',
  'yep',
  'yup',
  'correct',
  'right',
  'sure',
  'ok',
  'okay',
]);
const NO = new Set(['nein', 'ne', 'nee', 'noe', 'falsch', 'no', 'nope', 'wrong', 'nicht']);
/** Antworten auf eine Rückfrage; der Vorfilter lässt genau diese durch, solange eine wartet. */
export const ANSWER_WORDS: ReadonlySet<string> = new Set([...YES, ...NO]);

const COMPLETE = new Set([
  'fertig',
  'geschafft',
  'erledigt',
  'gemacht',
  'done',
  'finished',
  'complete',
  'completed',
]);
/** Füllwörter, die einen Befehl nicht ändern. */
const FILLER = new Set([
  'satz',
  'set',
  'der',
  'die',
  'das',
  'ist',
  'war',
  'und',
  'also',
  'okay',
  'ok',
  'so',
  'jetzt',
  'bitte',
  'the',
  'is',
  'was',
  'and',
  'now',
  'please',
  'gymprint',
  'coach',
  'trainer',
]);

/**
 * Normalisiert wie die Übungssuche (klein, Umlaute als `ae`, `ß` als `ss`), hält aber Dezimalzahlen zusammen
 * („82,5“ → „82.5“) und trennt Ziffern von Buchstaben („80kg“, „8x80“).
 */
export function normalizeCommand(text: string): string[] {
  let lower = text.normalize('NFC').toLowerCase().replaceAll('ß', 'ss');
  lower = lower.replaceAll('ä', 'ae').replaceAll('ö', 'oe').replaceAll('ü', 'ue');
  lower = lower.normalize('NFD').replace(/\p{M}/gu, '');
  // Nur ohne Leerzeichen eine Dezimalzahl: „Satz fertig, 80, 8“ und „… 80. 8 Wiederholungen“ sind zwei Zahlen
  lower = lower.replace(/(\d)[,.](\d)/g, '$1.$2');
  lower = lower.replace(/(\d)\s*½/g, '$1.5').replaceAll('½', ' 0.5 ');
  lower = lower.replace(/(\d)([a-z])/g, '$1 $2').replace(/([a-z])(\d)/g, '$1 $2');
  lower = lower.replace(/(\d)\s*×\s*(\d)/g, '$1 x $2');
  lower = lower.replace(/[^a-z0-9.]+/g, ' ').replace(/(?<!\d)\.|\.(?!\d)/g, ' ');
  return lower.split(' ').filter(Boolean);
}

type Token =
  | { readonly kind: 'number'; readonly value: number; readonly ambiguous: boolean }
  | { readonly kind: 'word'; readonly word: string };

/** Ein Wort als Zahl (Ziffern, deutsches oder englisches Zahlwort einzeln). */
function numberOf(word: string): number | null {
  if (/^\d+(?:\.\d+)?$/.test(word)) return Number(word);
  const german = germanNumber(word);
  if (german !== null) return german;
  return EN_SMALL[word] ?? null;
}

/**
 * Fasst Zahlwörter zu Zahlen zusammen: englische Folgen („one hundred twenty five“, „eighty two point five“,
 * „two and a half“), deutsche Dezimalangaben („achtzig komma fünf“, „achtzig einhalb“) und die Kurzform „zweiundachtzig
 * fünf“ (ganze Zahl ab 10, dann 5, 25 bzw. 75 ohne Einheit dazwischen).
 */
function tokenize(words: readonly string[]): Token[] {
  const tokens: Token[] = [];
  let i = 0;
  while (i < words.length) {
    const word = words[i]!;
    const english = readEnglish(words, i);
    if (english) {
      tokens.push({ kind: 'number', value: english.value, ambiguous: english.ambiguous });
      i = english.next;
      continue;
    }
    const value = numberOf(word);
    if (value === null) {
      tokens.push({ kind: 'word', word });
      i++;
      continue;
    }
    let number = value;
    let next = i + 1;
    const following = words[next];
    if ((following === 'komma' || following === 'punkt') && words[next + 1]) {
      const decimal = numberOf(words[next + 1]!);
      if (decimal !== null && Number.isInteger(decimal) && decimal < 100) {
        number = Number(`${Math.trunc(number)}.${decimal}`);
        next += 2;
      }
    } else if (following === 'einhalb' && Number.isInteger(number)) {
      number += 0.5;
      next++;
    }
    tokens.push({ kind: 'number', value: number, ambiguous: AMBIGUOUS.has(word) });
    i = next;
  }
  return mergeDecimals(tokens);
}

/** „zweiundachtzig fünf“ → 82,5; „zweiundachtzig fünfundzwanzig“ → 82,25. */
function mergeDecimals(tokens: Token[]): Token[] {
  const result: Token[] = [];
  for (let i = 0; i < tokens.length; i++) {
    const token = tokens[i]!;
    const next = tokens[i + 1];
    if (
      token.kind === 'number' &&
      next?.kind === 'number' &&
      Number.isInteger(token.value) &&
      token.value >= 10 &&
      (next.value === 5 || next.value === 25 || next.value === 75)
    ) {
      result.push({
        kind: 'number',
        value: token.value + next.value / (next.value === 5 ? 10 : 100),
        ambiguous: false,
      });
      i++;
      continue;
    }
    result.push(token);
  }
  return result;
}

function readEnglish(
  words: readonly string[],
  start: number,
): { value: number; next: number; ambiguous: boolean } | null {
  let i = start;
  let total = 0;
  let current = 0;
  let seen = false;
  while (i < words.length) {
    const word = words[i]!;
    if (word in EN_SMALL) {
      const value = EN_SMALL[word]!;
      // „eighty two“: Zehner plus Einer; zwei Einer nacheinander sind zwei Zahlen
      if (seen && current % 10 !== 0 && value < 10) break;
      // „twelve eighty“, „twenty twenty“: nach einer Zahl unter hundert beginnt mit einem Zehner eine neue
      if (seen && current % 100 !== 0 && value >= 10) break;
      current += value;
      seen = true;
      i++;
    } else if (word === 'hundred' && seen) {
      current = (current || 1) * 100;
      i++;
    } else if (word === 'thousand' && seen) {
      total += (current || 1) * 1000;
      current = 0;
      i++;
    } else if (word === 'and' && seen && words[i + 1] === 'a' && words[i + 2] === 'half') {
      current += 0.5;
      i += 3;
      break;
    } else if (word === 'and' && seen && words[i + 1] === 'half') {
      current += 0.5;
      i += 2;
      break;
    } else if (word === 'point' && seen && words[i + 1] && numberOf(words[i + 1]!) !== null) {
      const decimal = numberOf(words[i + 1]!)!;
      if (!Number.isInteger(decimal) || decimal >= 100) break;
      current = Number(`${Math.trunc(total + current)}.${decimal}`) - total;
      i += 2;
      break;
    } else break;
  }
  if (!seen) return null;
  // Ein einzelnes „one“ wie die deutschen „ein“: nur vor einer Einheit eine Zahl
  return { value: total + current, next: i, ambiguous: i === start + 1 && words[start] === 'one' };
}

/** Richtungswörter, die zwischen Zahl und Einheit stehen dürfen („one more rep“). */
const COMPARATIVE = new Set(['more', 'less', 'fewer', 'mehr', 'weniger']);

/** Gesprochene Werte mit Einheit bzw. Art aus den Tokens; `ambiguous`-Zahlen nur vor einer Einheit. */
function valuesOf(tokens: readonly Token[]): SpokenValue[] {
  const values: SpokenValue[] = [];
  for (let i = 0; i < tokens.length; i++) {
    const token = tokens[i]!;
    if (token.kind !== 'number') continue;
    const after = tokens[i + 1];
    const before = tokens[i - 1];
    const unit = after?.kind === 'word' ? UNIT_WORDS[after.word] : undefined;
    // Allein stehendes „s“ bzw. „m“ nur direkt hinter einer Ziffer
    const kindBefore = before?.kind === 'word' ? KIND_BEFORE[before.word] : undefined;
    // „one more rep“, „eine Wiederholung weniger“: auch mit dem Richtungswort zwischen Zahl und Einheit
    const later = tokens[i + 2];
    const comparative =
      after?.kind === 'word' && COMPARATIVE.has(after.word) && later?.kind === 'word'
        ? UNIT_WORDS[later.word]
        : undefined;
    if (comparative && !unit) {
      values.push({ value: token.value, kind: comparative.kind, unit: comparative.unit });
      continue;
    }
    if (token.ambiguous && !unit) continue;
    if (unit) values.push({ value: token.value, kind: unit.kind, unit: unit.unit });
    else if (kindBefore) values.push({ value: token.value, kind: kindBefore });
    else values.push({ value: token.value });
  }
  return values;
}

// --- Absichten ---

const SKIP_REASON_WORDS: readonly [SkipReason, readonly string[]][] = [
  ['equipment_busy', ['belegt', 'besetzt', 'busy', 'taken', 'occupied', 'used']],
  ['equipment_broken', ['defekt', 'kaputt', 'broken', 'defective', 'out']],
  ['equipment_missing', ['fehlt', 'vorhanden', 'missing', 'unavailable']],
  ['pain', ['schmerzen', 'schmerz', 'tut', 'pain', 'hurts', 'hurt', 'injury']],
  ['no_time', ['zeit', 'time']],
  ['no_motivation', ['lust', 'motivation', 'mood']],
];

/** Übliche Namen von Geräteeinstellungen, solange die Übung noch keine hat. */
const EQUIPMENT_NAMES: readonly string[] = [
  'Sitzhöhe',
  'Sitz',
  'Rückenlehne',
  'Lehne',
  'Polster',
  'Griff',
  'Hebel',
  'Position',
  'Seat height',
  'Seat',
  'Backrest',
  'Pad',
  'Handle',
  'Lever',
];

function includesAll(words: readonly string[], ...needles: string[]): boolean {
  return needles.every((needle) => words.includes(needle));
}

function hasAny(words: readonly string[], set: Iterable<string>): boolean {
  for (const needle of set) if (words.includes(needle)) return true;
  return false;
}

function startsWithAny(words: readonly string[], prefixes: readonly string[]): boolean {
  return words.some((word) => prefixes.some((prefix) => word.startsWith(prefix)));
}

/** Übersetzt einen erkannten Text in eine Absicht; `null` heißt „Nicht verstanden“. */
export function parseCommand(text: string, context: CommandContext): VoiceIntent | null {
  const words = normalizeCommand(text);
  if (words.length === 0) return null;
  const tokens = tokenize(words);
  const values = valuesOf(tokens);
  const plain = words.filter((word) => !FILLER.has(word));
  const only = (...allowed: string[]) =>
    plain.length > 0 && plain.every((word) => allowed.includes(word));

  // Rückfrage: „Ja“ bzw. „Nein“ am Anfang
  if (context.expectsAnswer) {
    const first = words[0]!;
    if (YES.has(first) && !hasAny(words, NO)) return { type: 'yes' };
    if (NO.has(first)) return { type: 'no' };
  }

  if (
    hasAny(words, ['rueckgaengig', 'undo', 'zuruecknehmen', 'zurueckgenommen']) ||
    (includesAll(words, 'nimm') && words.includes('zurueck')) ||
    (includesAll(words, 'take') && words.includes('back'))
  )
    return { type: 'undo' };

  if (startsWithAny(words, ['korrigier', 'korrektur', 'aender']) || words.includes('correct')) {
    if (values.length === 0) return null;
    return { type: 'correct', values };
  }
  if (includesAll(words, 'change', 'last') && values.length > 0) return { type: 'correct', values };

  if (
    hasAny(words, ['training', 'workout', 'trainingseinheit']) &&
    hasAny(words, [
      'beenden',
      'beende',
      'fertig',
      'ende',
      'abschliessen',
      'end',
      'finish',
      'finished',
      'done',
      'stop',
      'stopp',
      'complete',
    ])
  )
    return { type: 'end' };

  const question = questionOf(words);
  if (question) return { type: 'ask', question };

  const restWord = hasAny(words, ['pause', 'rest', 'satzpause', 'break']);
  if (
    restWord &&
    (startsWithAny(words, ['ueberspring', 'beend']) ||
      hasAny(words, ['skip', 'vorbei', 'weg', 'stop', 'stopp', 'ende', 'end', 'over', 'aus']))
  )
    return { type: 'skipRest' };
  const more = hasAny(words, [
    'mehr',
    'laenger',
    'more',
    'longer',
    'extra',
    'extend',
    'verlaengern',
    'verlaengere',
  ]);
  const time = values.find((value) => value.kind === 'time');
  if (more && time) return { type: 'extendRest', seconds: seconds(time) };
  if (restWord && (more || startsWithAny(words, ['verlaenger'])))
    return { type: 'extendRest', seconds: 30 };

  if (startsWithAny(words, ['ueberspring', 'auslass']) || words.includes('skip')) {
    const reason =
      SKIP_REASON_WORDS.find(([, needles]) => hasAny(words, needles))?.[0] ??
      (includesAll(words, 'nicht', 'da') ? 'equipment_missing' : 'other');
    return { type: 'skip', reason };
  }

  if (
    startsWithAny(words, ['ersatz', 'ersetz', 'austausch', 'alternativ']) ||
    hasAny(words, ['replace', 'substitute', 'swap', 'alternative', 'replacement'])
  )
    return { type: 'replace' };

  if (
    (hasAny(words, ['satz', 'set', 'saetze', 'sets']) &&
      (hasAny(words, ['noch', 'extra', 'weiterer', 'weiteren', 'another', 'more', 'add']) ||
        startsWithAny(words, ['hinzufueg', 'zusaetzlich']))) ||
    (includesAll(words, 'one', 'more') && !words.some((word) => word in UNIT_WORDS))
  ) {
    if (!hasAny(words, ['wie', 'viele', 'how', 'many'])) return { type: 'addSet' };
  }

  if (
    hasAny(words, ['uebung', 'exercise']) &&
    hasAny(words, ['naechste', 'naechsten', 'naechster', 'next', 'weiter'])
  )
    return { type: 'next' };
  if (only('weiter', 'next', 'naechste')) return { type: 'next' };
  if (
    words.includes('zurueck') ||
    (hasAny(words, ['uebung', 'exercise']) &&
      hasAny(words, ['vorherige', 'vorige', 'letzte', 'previous', 'last'])) ||
    only('previous', 'back', 'go')
  )
    return { type: 'previous' };

  if (
    hasAny(words, ['runde', 'round', 'minute']) &&
    hasAny(words, [...COMPLETE, 'durch', 'fertig'])
  )
    return { type: 'round' };

  if (only('start', 'starten', 'starte', 'los', 'gehts', 'geht', 's', 'go', 'begin', 'timer'))
    return words.includes('timer') && plain.length === 1 ? null : { type: 'start' };
  if (only('stopp', 'stop', 'stoppen', 'stoppe', 'halt', 'anhalten', 'timer'))
    return words.includes('timer') && plain.length === 1 ? null : { type: 'stop' };

  if (
    (hasAny(words, ['letztes', 'letzte', 'letzten', 'last']) &&
      hasAny(words, ['gleich', 'genauso', 'wie', 'same', 'like', 'as'])) ||
    includesAll(words, 'wie', 'vorher') ||
    includesAll(words, 'same', 'before')
  )
    return { type: 'lastTime' };

  if (
    includesAll(words, 'wie', 'geplant') ||
    includesAll(words, 'laut', 'plan') ||
    includesAll(words, 'nach', 'plan') ||
    (hasAny(words, ['as', 'like']) && words.includes('planned')) ||
    only('geplant', 'planned')
  )
    return { type: 'complete', values: [], planned: true };

  const side = hasAny(words, ['links', 'left', 'linke'])
    ? 'left'
    : hasAny(words, ['rechts', 'right', 'rechte'])
      ? 'right'
      : null;
  if (side && values.length > 0) return { type: 'side', side, values };

  const equipment = equipmentOf(words, tokens, context.equipmentNames ?? []);
  if (equipment) return equipment;

  if (values.length === 0) {
    return plain.some((word) => COMPLETE.has(word)) ||
      only('check', 'weiter', 'gut') ||
      includesAll(words, 'satz', 'fertig')
      ? { type: 'complete', values: [] }
      : null;
  }

  const sign = hasAny(words, ['minus', 'weniger', 'less', 'fewer', 'runter', 'down'])
    ? -1
    : hasAny(words, ['plus', 'mehr', 'more', 'rauf', 'up'])
      ? 1
      : 0;
  if (sign !== 0)
    return {
      type: 'delta',
      values: values.map((value) => ({ ...value, value: sign * value.value })),
    };

  const joined = hasAny(words, ['mal', 'x', 'times', 'by', 'mit', 'with', 'bei', 'at']);
  const kinds = new Set(values.map((value) => value.kind ?? 'open'));
  if (
    plain.some((word) => COMPLETE.has(word)) ||
    (values.length >= 2 && (joined || kinds.size > 1))
  )
    return { type: 'complete', values };
  return { type: 'set', values };
}

function questionOf(words: readonly string[]): VoiceQuestion | null {
  const german =
    hasAny(words, ['was', 'wieviele', 'welche', 'welcher']) ||
    includesAll(words, 'wie', 'viele') ||
    includesAll(words, 'wie', 'war');
  const english = hasAny(words, ['what', 'whats', 'how', 'which']);
  if (!german && !english) return null;
  if (
    words.includes('wieviele') ||
    includesAll(words, 'wie', 'viele') ||
    includesAll(words, 'how', 'many') ||
    hasAny(words, ['left', 'remaining', 'uebrig'])
  )
    return 'remaining';
  if (
    hasAny(words, ['letztes', 'letzte', 'letzten', 'last', 'vorher']) &&
    !hasAny(words, ['gleich', 'same'])
  )
    return 'lastTime';
  if (hasAny(words, ['naechste', 'naechstes', 'naechster', 'next', 'kommt', 'comes']))
    return 'next';
  return null;
}

/** „Sitzhöhe fünf“, „Sitz 5“: Name einer Einstellung der Übung bzw. ein üblicher Name, dann der Wert. */
function equipmentOf(
  words: readonly string[],
  tokens: readonly Token[],
  known: readonly string[],
): VoiceIntent | null {
  const firstNumber = tokens.findIndex((token) => token.kind === 'number');
  if (firstNumber <= 0) return null;
  const nameWords = tokens.slice(0, firstNumber).map((token) => (token as { word: string }).word);
  const spoken = nameWords.filter((word) => !FILLER.has(word) && word !== 'auf').join(' ');
  if (!spoken) return null;
  const number = tokens[firstNumber] as { value: number };
  const after = tokens[firstNumber + 1];
  const suffix = after?.kind === 'word' && /^[a-z]$/.test(after.word) ? after.word : '';
  for (const name of [...known, ...EQUIPMENT_NAMES]) {
    const normalized = normalizeCommand(name).join(' ');
    if (normalized && (spoken === normalized || spoken.endsWith(` ${normalized}`))) {
      const value = `${String(number.value).replace('.', ',')}${suffix ? ` ${suffix.toUpperCase()}` : ''}`;
      return { type: 'equipment', name, value };
    }
  }
  void words;
  return null;
}

/** Sekunden eines Zeitwerts (Minuten mal 60, ohne Einheit Sekunden). */
export function seconds(value: SpokenValue): number {
  return Math.round(value.unit === 'min' ? value.value * 60 : value.value);
}
