// Auswertung einer Erkennung gegen den Testkatalog (#40): Zahlen und Befehlswörter.
// Bewusst klein: Es geht um die Trefferquote der Spracherkennung, nicht um den späteren Befehlsparser (#73).

const DE_UNITS = { null: 0, ein: 1, eins: 1, eine: 1, zwei: 2, zwo: 2, drei: 3, vier: 4, fünf: 5, sechs: 6, sieben: 7, acht: 8, neun: 9 };
const DE_TEENS = { zehn: 10, elf: 11, zwölf: 12, dreizehn: 13, vierzehn: 14, fünfzehn: 15, sechzehn: 16, siebzehn: 17, achtzehn: 18, neunzehn: 19 };
const DE_TENS = { zwanzig: 20, dreißig: 30, dreissig: 30, vierzig: 40, fünfzig: 50, sechzig: 60, siebzig: 70, achtzig: 80, neunzig: 90 };

const EN_SMALL = {
  zero: 0, one: 1, two: 2, three: 3, four: 4, five: 5, six: 6, seven: 7, eight: 8, nine: 9, ten: 10,
  eleven: 11, twelve: 12, thirteen: 13, fourteen: 14, fifteen: 15, sixteen: 16, seventeen: 17, eighteen: 18, nineteen: 19,
};
const EN_TENS = { twenty: 20, thirty: 30, forty: 40, fifty: 50, sixty: 60, seventy: 70, eighty: 80, ninety: 90 };

function germanBelow100(word) {
  if (word in DE_UNITS) return DE_UNITS[word];
  if (word in DE_TEENS) return DE_TEENS[word];
  if (word in DE_TENS) return DE_TENS[word];
  const match = /^(ein|zwei|drei|vier|fünf|sechs|sieben|acht|neun)und(\p{L}+)$/u.exec(word);
  if (match && match[2] in DE_TENS) return DE_UNITS[match[1]] + DE_TENS[match[2]];
  return null;
}

/** Ein deutsches Zahlwort, auch zusammengesetzt („zweiundachtzig“, „hundertzwanzig“, „zweiundachtzigeinhalb“). */
export function germanWord(word) {
  let rest = word;
  let half = 0;
  if (rest.endsWith('einhalb') && rest !== 'einhalb') {
    rest = rest.slice(0, -'einhalb'.length);
    half = 0.5;
  }
  if (rest === 'anderthalb') return 1.5;
  const hundred = rest.indexOf('hundert');
  if (hundred >= 0) {
    const head = rest.slice(0, hundred);
    const tail = rest.slice(hundred + 'hundert'.length);
    const factor = head === '' ? 1 : DE_UNITS[head];
    const below = tail === '' ? 0 : germanBelow100(tail.replace(/^und/, ''));
    if (factor === undefined || below === null) return null;
    return factor * 100 + below + half;
  }
  const value = germanBelow100(rest);
  return value === null ? null : value + half;
}

/** Zerlegt einen Text in kleingeschriebene Wörter; Dezimalzeichen zwischen Ziffern bleiben erhalten. */
export function tokenize(text) {
  return text
    .toLowerCase()
    .replace(/(\d)[,.](\d)/g, '$1\u0000$2')
    .replace(/[^\p{L}\p{N}\u0000]+/gu, ' ')
    .replace(/\u0000/g, '.')
    .trim()
    .split(/\s+/)
    .filter(Boolean);
}

function englishNumbers(tokens, out) {
  let current = null;
  const flush = () => {
    if (current !== null) out.push(current);
    current = null;
  };
  // „eighty two“ = 82, „one hundred twenty five“ = 125; „eight eighty“ bleiben zwei Zahlen
  const takesUnit = () => current !== null && ((current % 100 >= 20 && current % 10 === 0) || (current >= 100 && current % 100 === 0));
  const takesTens = () => current !== null && current >= 100 && current % 100 === 0;
  for (let i = 0; i < tokens.length; i++) {
    const t = tokens[i];
    if (t in EN_SMALL) {
      if (takesUnit() && EN_SMALL[t] < 10) current += EN_SMALL[t];
      else if (takesTens() && EN_SMALL[t] >= 10) current += EN_SMALL[t];
      else {
        flush();
        current = EN_SMALL[t];
      }
    } else if (t in EN_TENS) {
      if (takesTens()) current += EN_TENS[t];
      else {
        flush();
        current = EN_TENS[t];
      }
    } else if (t === 'hundred' && current !== null && current < 10) {
      current *= 100;
    } else if (t === 'and' && current !== null && tokens[i + 1] === 'a' && tokens[i + 2] === 'half') {
      current += 0.5;
      i += 2;
    } else if (t === 'point' && current !== null && (EN_SMALL[tokens[i + 1]] ?? 10) < 10) {
      current += EN_SMALL[tokens[i + 1]] / 10;
      i += 1;
    } else if (t === 'point' && current !== null && /^\d$/.test(tokens[i + 1] ?? '')) {
      current += Number(tokens[i + 1]) / 10;
      i += 1;
    } else if (/^\d+(\.\d+)?$/.test(t)) {
      flush();
      current = Number(t);
    } else if (t !== 'and' || current === null || current < 100) {
      flush();
    }
  }
  flush();
}

function germanNumbers(tokens, out) {
  for (let i = 0; i < tokens.length; i++) {
    const t = tokens[i];
    let value = /^\d+(\.\d+)?$/.test(t) ? Number(t) : germanWord(t);
    if (value === null) continue;
    const next = tokens[i + 1];
    const decimal = next === undefined ? null : /^\d$/.test(next) ? Number(next) : DE_UNITS[next] ?? null;
    if (next === 'komma' && tokens[i + 2] !== undefined) {
      const digit = /^\d$/.test(tokens[i + 2]) ? Number(tokens[i + 2]) : DE_UNITS[tokens[i + 2]];
      if (digit !== undefined && digit < 10) {
        value += digit / 10;
        i += 2;
      }
    } else if (Number.isInteger(value) && value >= 20 && decimal === 5) {
      // „zweiundachtzig fünf“ = 82,5 kg (FA-VOICE-05)
      value += 0.5;
      i += 1;
    } else if (t !== 'ein' && t !== 'eine' && tokens[i + 1] === 'halb') {
      value += 0.5;
      i += 1;
    }
    if (t === 'ein' || t === 'eine') {
      // Artikel („eine Pause“) ist keine Zahl, nur vor einer Einheit („ein Kilo mehr“)
      if (!/^(kilo|kg|wiederholung|mal)/.test(next ?? '')) continue;
    }
    out.push(value);
  }
}

/** Alle Zahlen im erkannten Text, in Reihenfolge. */
export function extractNumbers(text, lang) {
  const tokens = tokenize(text);
  const out = [];
  if (lang === 'de') germanNumbers(tokens, out);
  else englishNumbers(tokens, out);
  return out.map((n) => Math.round(n * 10) / 10);
}

/** Befehlswörter je Sprache; Schlüssel wie im Katalog. Varianten nach FA-VOICE-02. */
export const COMMANDS = {
  de: {
    'complete-set': /\bsatz (fertig|abschließen|abgeschlossen|geschafft|erledigt)\b|\bfertig\b/,
    'as-planned': /\bwie geplant\b/,
    'same-as-last': /\bgleich wie (beim )?letzte[sn]? mal\b|\bwie letztes mal\b/,
    reps: /\b(wiederholung(en)?|wdh)\b|\bmal\b/,
    weight: /\b(kilo(gramm)?|kg)\b|\bplus\b|\bminus\b/,
    'skip-rest': /\bpause (überspringen|beenden)\b/,
    'extend-rest': /\bpause verlängern\b|\bsekunden mehr\b/,
    'next-exercise': /\bnächste übung\b/,
    'previous-exercise': /\b(vorherige|letzte) übung\b/,
    'skip-exercise': /\bübung überspringen\b/,
    'add-set': /\bsatz hinzufügen\b|\bnoch ein(en)? satz\b/,
    undo: /\brückgängig\b/,
    'finish-workout': /\btraining (beenden|abschließen|fertig)\b/,
    'equipment-busy': /\bgerät (belegt|besetzt)\b/,
    'equipment-broken': /\bgerät (defekt|kaputt)\b/,
    'sets-left': /\bwie viele sätze\b/,
  },
  en: {
    'complete-set': /\bset (done|complete|completed|finished)\b|\bdone\b/,
    'as-planned': /\bas planned\b/,
    'same-as-last': /\bsame as last time\b/,
    reps: /\b(reps?|repetitions?)\b|\btimes\b/,
    weight: /\b(kilos?|kilograms?|kg|pounds?|lbs?)\b|\bplus\b|\bminus\b/,
    'skip-rest': /\bskip (the )?rest\b/,
    'extend-rest': /\bextend (the )?rest\b|\bseconds more\b|\bmore seconds\b/,
    'next-exercise': /\bnext exercise\b/,
    'previous-exercise': /\bprevious exercise\b/,
    'skip-exercise': /\bskip (the |this )?exercise\b/,
    'add-set': /\badd (a |another )?set\b|\bone more set\b/,
    undo: /\bundo\b/,
    'finish-workout': /\b(finish|end) (the )?workout\b/,
    'equipment-busy': /\b(machine|equipment) (is )?(busy|taken)\b/,
    'equipment-broken': /\b(machine|equipment) (is )?(broken|out of order)\b/,
    'sets-left': /\bhow many sets\b/,
  },
};

// \b kennt in JavaScript nur ASCII; für „übung“ oder „rückgängig“ braucht es die Unicode-Fassung.
const UNICODE_BOUNDARY = '(?:(?<![\\p{L}\\p{N}])(?=[\\p{L}\\p{N}])|(?<=[\\p{L}\\p{N}])(?![\\p{L}\\p{N}]))';
const unicode = (pattern) => new RegExp(pattern.source.replaceAll('\\b', UNICODE_BOUNDARY), 'u');

/** Erkannte Befehlsschlüssel im Text. */
export function extractCommands(text, lang) {
  const normalized = tokenize(text).join(' ');
  return Object.entries(COMMANDS[lang] ?? {})
    .filter(([, pattern]) => unicode(pattern).test(normalized))
    .map(([key]) => key);
}

/**
 * Vergleicht eine Erkennung mit dem erwarteten Eintrag. Zahlen zählen als Multimenge (zweimal 8 muss zweimal
 * erkannt sein); zusätzliche Zahlen werden gezählt, weil sie im Training zu falschen Werten führen würden.
 */
export function score(entry, transcript) {
  const found = extractNumbers(transcript, entry.lang);
  const remaining = [...found];
  let numbersHit = 0;
  for (const expected of entry.numbers) {
    const index = remaining.findIndex((n) => Math.abs(n - expected) < 0.05);
    if (index >= 0) {
      numbersHit++;
      remaining.splice(index, 1);
    }
  }
  const commands = extractCommands(transcript, entry.lang);
  const commandsHit = entry.commands.filter((c) => commands.includes(c)).length;
  return {
    numbersExpected: entry.numbers.length,
    numbersHit,
    extraNumbers: remaining.length,
    commandsExpected: entry.commands.length,
    commandsHit,
    correct: numbersHit === entry.numbers.length && commandsHit === entry.commands.length && remaining.length === 0,
  };
}

/** Fasst Einzelergebnisse zusammen; Quote = Treffer / Erwartete über Zahlen und Befehle zusammen. */
export function summarize(scores) {
  const sum = (key) => scores.reduce((total, s) => total + s[key], 0);
  const expected = sum('numbersExpected') + sum('commandsExpected');
  const hit = sum('numbersHit') + sum('commandsHit');
  return {
    items: scores.length,
    itemsCorrect: scores.filter((s) => s.correct).length,
    numberRate: sum('numbersExpected') ? sum('numbersHit') / sum('numbersExpected') : null,
    commandRate: sum('commandsExpected') ? sum('commandsHit') / sum('commandsExpected') : null,
    rate: expected ? hit / expected : null,
    extraNumbers: sum('extraNumbers'),
  };
}
