import { normalizeSearchText } from '../exercises/exercise-search';

/**
 * Vorfilter auf dem Gerät (docs/02 §4.3a Stufe 2, FA-VOICE-01a, #73): Beim Zuhören im Training entscheidet er, ob ein
 * erkannter Satz ein möglicher Befehl ist. Alles andere wird sofort verworfen, ohne Anzeige, und verlässt das Gerät
 * nie. Der Filter ist bewusst großzügig: Was durchkommt, prüfen erst die Auswertung (#74) und die Rückfallregeln.
 * Alle Wörter sind normalisiert wie die Übungssuche (klein, Umlaute als `ae`, `ß` als `ss`).
 */
export interface PrefilterContext {
  /** Übungsnamen des laufenden Trainings, in der Sprache der Oberfläche. */
  readonly exerciseNames: readonly string[];
  /** Eine Rückfrage wartet (#74): dann sind auch „Ja“ und „Nein“ mögliche Befehle. */
  readonly expectsAnswer?: boolean;
}

/** Grund, aus dem ein Text durchgelassen wurde; `null` heißt verworfen. */
export type PrefilterMatch = 'number' | 'unit' | 'command' | 'exercise' | 'address';

const COMMAND_WORDS = new Set(
  [
    // Deutsch
    'satz',
    'saetze',
    'fertig',
    'geschafft',
    'geplant',
    'wiederholung',
    'wiederholungen',
    'wdh',
    'gewicht',
    'pause',
    'naechste',
    'naechster',
    'naechsten',
    'naechstes',
    'weiter',
    'zurueck',
    'ueberspringen',
    'ueberspring',
    'ersetzen',
    'ersatz',
    'belegt',
    'defekt',
    'rueckgaengig',
    'korrigieren',
    'korrektur',
    'start',
    'starten',
    'stopp',
    'stop',
    'stoppen',
    'timer',
    'runde',
    'runden',
    'distanz',
    'strecke',
    'stufe',
    'intensitaet',
    'sitzhoehe',
    'sitz',
    'polster',
    'einstellung',
    'beenden',
    'plus',
    'minus',
    // Englisch
    'set',
    'sets',
    'done',
    'finished',
    'planned',
    'rep',
    'reps',
    'repetitions',
    'weight',
    'rest',
    'next',
    'previous',
    'skip',
    'replace',
    'substitute',
    'busy',
    'broken',
    'undo',
    'correct',
    'stop',
    'round',
    'rounds',
    'distance',
    'level',
    'intensity',
    'seat',
    'pad',
    'setting',
    'finish',
  ].map((word) => normalizeSearchText(word)),
);

const UNIT_WORDS = new Set(
  [
    'kg',
    'kilo',
    'kilos',
    'kilogramm',
    'kilogram',
    'kilograms',
    'pfund',
    'lb',
    'lbs',
    'pound',
    'pounds',
    'km',
    'kilometer',
    'kilometers',
    'kilometre',
    'meter',
    'metern',
    'meters',
    'metre',
    'metres',
    'm',
    'sekunde',
    'sekunden',
    'sek',
    'second',
    'seconds',
    'sec',
    'minute',
    'minuten',
    'minutes',
    'min',
    'prozent',
    'percent',
  ].map((word) => normalizeSearchText(word)),
);

// Bewusst ohne „links“, „rechts“, „mehr“, „gleich“, „right“, „back“: im Gespräch zu häufig; die Befehle damit
// enthalten fast immer eine Zahl („Links zwölf“, „dreißig Sekunden mehr“). „mal“ fehlt aus demselben Grund
// („kannst du mal“); „acht mal achtzig“ hat Zahlen.

/**
 * Einzelne Wörter, die zwar Zahlen sind, im Gespräch aber ständig vorkommen („ein Problem“, „one thing“). Sie zählen
 * nur zusammen mit einem Befehlswort oder einer Einheit, die den Satz ohnehin durchlassen.
 */
const AMBIGUOUS_NUMBERS = new Set(['ein', 'eine', 'einen', 'einem', 'einer', 'eins', 'one', 'a']);

const DE_UNITS = [
  'ein',
  'eins',
  'zwei',
  'drei',
  'vier',
  'fuenf',
  'sechs',
  'sieben',
  'acht',
  'neun',
];
const DE_TEENS = [
  'zehn',
  'elf',
  'zwoelf',
  'dreizehn',
  'vierzehn',
  'fuenfzehn',
  'sechzehn',
  'siebzehn',
  'achtzehn',
  'neunzehn',
];
const DE_TENS = [
  'zwanzig',
  'dreissig',
  'vierzig',
  'fuenfzig',
  'sechzig',
  'siebzig',
  'achtzig',
  'neunzig',
];
/** Zahlwörter wie „zweiundachtzig“, „hundertzwanzig“, „zweieinhalb“, „anderthalb“. */
const DE_NUMBER = new RegExp(
  `^(?:(?:${DE_UNITS.join('|')})?hundert(?:und)?)?(?:(?:${DE_UNITS.join('|')})und(?:${DE_TENS.join('|')})|${DE_TENS.join('|')}|${DE_TEENS.join('|')}|${DE_UNITS.join('|')}|null|zwo)?(?:einhalb)?$|^(?:anderthalb|halb|einhalb|hundert|tausend)$`,
);
const EN_NUMBER =
  /^(?:zero|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|thirteen|fourteen|fifteen|sixteen|seventeen|eighteen|nineteen|twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety|hundred|thousand|half|point)$/;

const ADDRESS = new Set(['gymprint', 'trainer', 'coach']);

/** Befehle aus zwei Wörtern, deren Einzelwörter im Gespräch zu häufig sind („Gleich wie letztes Mal“, #74). */
const PHRASES = ['letztes mal', 'last time'];
/** Antworten auf eine Rückfrage (#74); nur, solange eine wartet. */
const ANSWERS = new Set(['ja', 'nein', 'yes', 'no', 'genau', 'richtig', 'nope', 'yeah', 'yep']);

/** Ob ein Wort eine Zahl ist (Ziffern oder Zahlwort auf Deutsch oder Englisch). */
export function isNumberWord(word: string): boolean {
  if (/\d/.test(word)) return true;
  if (word.length < 3) return false;
  return (
    DE_NUMBER.test(word) ||
    EN_NUMBER.test(word) ||
    /^(?:twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety)\w+$/.test(word)
  );
}

/**
 * Prüft einen erkannten Text. `null` heißt verwerfen; sonst der erste zutreffende Grund (Reihenfolge: Ansprache,
 * Zahl, Einheit, Befehlswort, Übungsname).
 */
export function prefilter(text: string, context: PrefilterContext): PrefilterMatch | null {
  const normalized = normalizeSearchText(text);
  if (!normalized) return null;
  const words = normalized.split(' ');
  if (words.some((word) => ADDRESS.has(word))) return 'address';
  const numbers = words.map((word) => !AMBIGUOUS_NUMBERS.has(word) && isNumberWord(word));
  if (numbers.some(Boolean)) return 'number';
  if (words.some((word) => UNIT_WORDS.has(word))) return 'unit';
  if (words.some((word) => COMMAND_WORDS.has(word))) return 'command';
  if (PHRASES.some((phrase) => ` ${normalized} `.includes(` ${phrase} `))) return 'command';
  if (context.expectsAnswer && words.some((word) => ANSWERS.has(word))) return 'command';
  const padded = ` ${normalized} `;
  for (const name of context.exerciseNames) {
    const exercise = normalizeSearchText(name);
    if (exercise && padded.includes(` ${exercise} `)) return 'exercise';
    // Erstes Wort langer Namen („Bankdrücken“ aus „Bankdrücken mit Kurzhanteln“)
    const first = exercise.split(' ')[0];
    if (first && first.length >= 6 && words.includes(first)) return 'exercise';
  }
  return null;
}
