/**
 * Wort-für-Wort-Anzeige einer entstehenden Antwort (ADR 0074, Nachtrag). Der Anbieter liefert Text in großen, ungleich
 * verteilten Teilstücken; kurze Antworten kommen fast auf einmal. Diese Regeln teilen den vorhandenen Text in Schritte
 * und bestimmen das Tempo.
 */

/** Grundtempo in Wörtern je Sekunde. */
export const REVEAL_WORDS_PER_SECOND = 20;
/** Bei Rückstand steigt das Tempo so, dass er in etwa dieser Zeit schrumpft; lange Antworten bremsen nie spürbar. */
export const REVEAL_CATCH_UP_SECONDS = 1.5;
/** Mittlere Wortlänge samt Leerzeichen, nur zum Schätzen des Rückstands. */
const CHARS_PER_WORD = 6;

/**
 * Nächster Schritt samt Leerraum davor: eine Tabellenzeile (die Kopfzeile mit ihrer Trennzeile), ein ganzer Link oder
 * ein Wort. Tabellen und Links stünden halb gezeigt als Rohtext da.
 */
const STEP =
  /\s*(?:\|[^\n]*(?:\n[ \t]*\|[ \t:|-]+(?=\n|$))?|[^\s[\]]*\[[^\]\n]*\]\([^)\s]*\)\S*|\S+|$)/y;

/** Ende des nächsten Schritts ab `from`; am Ende des Texts dessen Länge. */
export function nextStep(text: string, from: number): number {
  STEP.lastIndex = from;
  const match = STEP.exec(text);
  return match && match[0] ? from + match[0].length : text.length;
}

/** Tempo in Wörtern je Sekunde bei so vielen noch nicht gezeigten Zeichen. */
export function revealSpeed(backlogChars: number): number {
  return Math.max(REVEAL_WORDS_PER_SECOND, backlogChars / CHARS_PER_WORD / REVEAL_CATCH_UP_SECONDS);
}

/** Schließt offenes `**` oder `` ` `` der letzten Zeile, damit die Zeichen nicht kurz als Text erscheinen. */
export function closeOpenMarks(partial: string): string {
  if ((partial.match(/^\s{0,3}(```|~~~)/gm)?.length ?? 0) % 2 === 1) return partial;
  const line = partial.slice(partial.lastIndexOf('\n') + 1);
  if ((line.match(/`/g)?.length ?? 0) % 2 === 1) return `${partial}\``;
  if ((line.match(/\*\*/g)?.length ?? 0) % 2 === 0) return partial;
  return /\*\*\s*$/.test(partial) ? partial.replace(/\*\*\s*$/, '') : `${partial.trimEnd()}**`;
}
