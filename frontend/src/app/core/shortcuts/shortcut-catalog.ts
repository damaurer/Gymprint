// Belegung der Tastaturkürzel (Klärung #23 Punkt 8, #127, ADR 0100). Einzige Quelle für das Auslösen
// (`ShortcutService.register`), die Übersicht hinter `?` und Anhang C des Benutzerhandbuchs
// (`tools/shortcuts-doc.mjs`). Die Datei hat keine Importe, damit Node sie ohne Angular lesen kann.

/** Bereiche mit eigenen Kürzeln; `global` gilt überall zusätzlich zum jeweiligen Bereich. */
export type ShortcutArea =
  | 'global'
  | 'training'
  | 'coach'
  | 'onboarding'
  | 'chat'
  | 'proposal'
  | 'planEditor'
  | 'numberInput'
  | 'overlay';

export interface CatalogShortcut {
  /**
   * Taste nach KeyboardEvent.key, mit Zusätzen: '/', '?', 'n', 'Enter', ' ', 'ArrowLeft',
   * 'Ctrl+z' (Strg oder ⌘), 'Alt+ArrowUp', 'Shift+Enter'.
   */
  readonly keys: string;
  /** Name der Aktion, die der Bereich beim Anmelden übergibt; mehrere Tasten können sie teilen. */
  readonly action: string;
  /** Übersetzungsschlüssel der Beschreibung. */
  readonly description: string;
  /** Auch in Eingabefeldern auslösen (z. B. Strg+M im Chat). Standard: nein. */
  readonly inInputs?: boolean;
  /** Nicht auf Schaltflächen und Links auslösen, damit Enter und Leertaste dort ihre Aktion behalten. */
  readonly notOnControls?: boolean;
}

export interface CatalogArea {
  readonly area: ShortcutArea;
  /** Übersetzungsschlüssel der Gruppe in Übersicht und Anhang C. */
  readonly title: string;
  /**
   * `service`: über den `ShortcutService` angemeldet, solange der Bereich sichtbar ist.
   * `element`: Tasten des fokussierten Bedienelements (Zahleneingabe, Karte, Dialog); sie gelten nur
   * dort, wo der Fokus steht, und sind deshalb von „Einzeltasten-Kürzel“ nicht betroffen.
   */
  readonly kind: 'service' | 'element';
  readonly shortcuts: readonly CatalogShortcut[];
}

export const SHORTCUT_CATALOG: readonly CatalogArea[] = [
  {
    area: 'global',
    title: 'shortcuts.group.global',
    kind: 'service',
    shortcuts: [
      { keys: '/', action: 'search', description: 'shortcuts.global.search' },
      { keys: '?', action: 'help', description: 'shortcuts.global.help' },
    ],
  },
  {
    area: 'training',
    title: 'workout.shortcuts.title',
    kind: 'service',
    shortcuts: [
      {
        keys: 'Enter',
        action: 'complete',
        description: 'workout.shortcuts.complete',
        notOnControls: true,
      },
      {
        keys: ' ',
        action: 'complete',
        description: 'workout.shortcuts.complete',
        notOnControls: true,
      },
      { keys: 'ArrowLeft', action: 'weightDown', description: 'workout.shortcuts.weightDown' },
      { keys: 'ArrowRight', action: 'weightUp', description: 'workout.shortcuts.weightUp' },
      { keys: 'ArrowUp', action: 'repsUp', description: 'workout.shortcuts.repsUp' },
      { keys: 'ArrowDown', action: 'repsDown', description: 'workout.shortcuts.repsDown' },
      { keys: 'n', action: 'next', description: 'workout.shortcuts.next' },
      { keys: 'p', action: 'skipRest', description: 'workout.shortcuts.skipRest' },
      { keys: 'u', action: 'undo', description: 'workout.shortcuts.undo' },
      { keys: 'Ctrl+z', action: 'undo', description: 'workout.shortcuts.undo' },
    ],
  },
  {
    area: 'coach',
    title: 'shortcuts.group.coach',
    kind: 'service',
    shortcuts: [
      { keys: 'm', action: 'mic', description: 'shortcuts.coach.mic' },
      { keys: 'Ctrl+m', action: 'mic', description: 'shortcuts.coach.mic', inInputs: true },
    ],
  },
  {
    area: 'onboarding',
    title: 'shortcuts.group.onboarding',
    kind: 'service',
    shortcuts: [
      { keys: 'm', action: 'mic', description: 'shortcuts.onboarding.mic' },
      { keys: 'Ctrl+m', action: 'mic', description: 'shortcuts.onboarding.mic', inInputs: true },
    ],
  },
  {
    area: 'chat',
    title: 'shortcuts.group.chat',
    kind: 'element',
    shortcuts: [
      { keys: 'Enter', action: 'send', description: 'shortcuts.chat.send' },
      { keys: 'Shift+Enter', action: 'newLine', description: 'shortcuts.chat.newLine' },
    ],
  },
  {
    area: 'proposal',
    title: 'shortcuts.group.proposal',
    kind: 'element',
    shortcuts: [
      { keys: 'ArrowLeft', action: 'previous', description: 'shortcuts.proposal.previous' },
      { keys: 'ArrowRight', action: 'next', description: 'shortcuts.proposal.next' },
      { keys: ' ', action: 'toggle', description: 'shortcuts.proposal.toggle' },
    ],
  },
  {
    area: 'planEditor',
    title: 'shortcuts.group.planEditor',
    kind: 'element',
    shortcuts: [
      { keys: 'Alt+ArrowUp', action: 'moveUp', description: 'shortcuts.planEditor.moveUp' },
      { keys: 'Alt+ArrowDown', action: 'moveDown', description: 'shortcuts.planEditor.moveDown' },
    ],
  },
  {
    area: 'numberInput',
    title: 'shortcuts.group.numberInput',
    kind: 'element',
    shortcuts: [
      { keys: 'ArrowUp', action: 'up', description: 'shortcuts.numberInput.up' },
      { keys: 'ArrowDown', action: 'down', description: 'shortcuts.numberInput.down' },
      { keys: 'PageUp', action: 'pageUp', description: 'shortcuts.numberInput.pageUp' },
      { keys: 'PageDown', action: 'pageDown', description: 'shortcuts.numberInput.pageDown' },
    ],
  },
  {
    area: 'overlay',
    title: 'shortcuts.group.overlay',
    kind: 'element',
    shortcuts: [{ keys: 'Escape', action: 'close', description: 'shortcuts.overlay.close' }],
  },
];

/** Zerlegt 'Ctrl+Shift+z' in Zusätze und Taste; '+' allein ist die Taste Plus. */
export function parseKeys(keys: string): {
  readonly key: string;
  readonly ctrl: boolean;
  readonly alt: boolean;
  readonly shift: boolean;
} {
  const parts = keys === '+' ? ['+'] : keys.split('+');
  const key = parts.pop() ?? '';
  return {
    key: key.length === 1 ? key.toLowerCase() : key,
    ctrl: parts.includes('Ctrl'),
    alt: parts.includes('Alt'),
    shift: parts.includes('Shift'),
  };
}

/**
 * Kürzel aus einem einzelnen Zeichen ohne Strg oder Alt (WCAG 2.1.4): Buchstaben, Ziffern, Satz- und
 * Sonderzeichen sowie die Leertaste. Diese schaltet „Einzeltasten-Kürzel“ in den Einstellungen ab.
 */
export function isSingleKey(keys: string): boolean {
  const parsed = parseKeys(keys);
  return !parsed.ctrl && !parsed.alt && parsed.key.length === 1;
}

/** Gleiche Taste, gleiche Zusätze; Umschalt zählt bei Zeichen nicht ('?' ist Umschalt+ß bzw. Shift+/). */
export function sameKeys(a: string, b: string): boolean {
  const left = parseKeys(a);
  const right = parseKeys(b);
  return (
    left.key === right.key &&
    left.ctrl === right.ctrl &&
    left.alt === right.alt &&
    (left.key.length === 1 || left.shift === right.shift)
  );
}

/**
 * Doppelte Belegungen: in einem Bereich dieselbe Taste für zwei verschiedene Aktionen, oder eine Taste
 * eines Bereichs, die schon global belegt ist. Ergebnis als lesbare Meldungen, leer heißt widerspruchsfrei.
 */
export function findConflicts(catalog: readonly CatalogArea[] = SHORTCUT_CATALOG): string[] {
  const global = catalog.find((area) => area.area === 'global')?.shortcuts ?? [];
  const conflicts: string[] = [];
  for (const area of catalog) {
    const list = area.shortcuts;
    list.forEach((shortcut, index) => {
      for (const other of list.slice(index + 1)) {
        if (sameKeys(shortcut.keys, other.keys)) {
          conflicts.push(
            `${area.area}: ${shortcut.keys} doppelt (${shortcut.action}, ${other.action})`,
          );
        }
      }
      // Fokussierte Elemente gehen vor globalen Kürzeln; Konflikte zählen nur unter Bereichen des Dienstes.
      if (area.area !== 'global' && area.kind === 'service') {
        for (const taken of global) {
          if (sameKeys(shortcut.keys, taken.keys)) {
            conflicts.push(`${area.area}: ${shortcut.keys} ist global schon „${taken.action}“`);
          }
        }
      }
    });
  }
  return conflicts;
}
