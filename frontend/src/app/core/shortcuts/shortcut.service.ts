import { DOCUMENT, DestroyRef, Injectable, computed, inject, signal } from '@angular/core';

export interface Shortcut {
  /**
   * Taste nach KeyboardEvent.key, mit Zusätzen: '/', '?', 'n', 'Enter', ' ', 'ArrowLeft',
   * 'Ctrl+z' (Strg oder ⌘), 'Alt+ArrowUp', 'Shift+Enter'.
   */
  readonly keys: string;
  /** Übersetzungsschlüssel der Beschreibung in der Übersicht. */
  readonly description: string;
  readonly run: (event: KeyboardEvent) => void;
  /** Auch in Eingabefeldern auslösen (z. B. Enter zum Senden im Chat). Standard: nein. */
  readonly inInputs?: boolean;
  /**
   * Nicht auf Schaltflächen und Links auslösen, damit Enter und Leertaste dort ihre eigene Aktion behalten (z. B.
   * „Satz abschließen“ im Training nur, wenn kein Bedienelement den Fokus hat). Standard: nein.
   */
  readonly notOnControls?: boolean;
}

export interface ShortcutGroup {
  /** Übersetzungsschlüssel der Gruppe, z. B. 'shortcuts.group.global'. */
  readonly title: string;
  readonly shortcuts: readonly Shortcut[];
}

interface ParsedKeys {
  readonly key: string;
  readonly ctrl: boolean;
  readonly alt: boolean;
  readonly shift: boolean;
}

/** Zerlegt 'Ctrl+Shift+z' in Zusätze und Taste; '+' allein ist die Taste Plus. */
export function parseKeys(keys: string): ParsedKeys {
  const parts = keys === '+' ? ['+'] : keys.split('+');
  const key = parts.pop() ?? '';
  return {
    key: key.length === 1 ? key.toLowerCase() : key,
    ctrl: parts.includes('Ctrl'),
    alt: parts.includes('Alt'),
    shift: parts.includes('Shift'),
  };
}

function matches(parsed: ParsedKeys, event: KeyboardEvent): boolean {
  const key = event.key.length === 1 ? event.key.toLowerCase() : event.key;
  if (key !== parsed.key) return false;
  if ((event.ctrlKey || event.metaKey) !== parsed.ctrl || event.altKey !== parsed.alt) return false;
  // Bei Zeichen wie '?' gehört Umschalt zur Taste selbst und wird nicht verglichen.
  return parsed.key.length === 1 || event.shiftKey === parsed.shift;
}

/** Eingabefelder, in denen Tasten Text sind und keine Kürzel. */
export function isEditable(target: EventTarget | null): boolean {
  if (!(target instanceof HTMLElement)) return false;
  if (target.isContentEditable) return true;
  if (target instanceof HTMLTextAreaElement || target instanceof HTMLSelectElement) return true;
  if (target instanceof HTMLInputElement) {
    return !['button', 'checkbox', 'radio', 'range', 'reset', 'submit'].includes(target.type);
  }
  return target.getAttribute('role') === 'spinbutton' || target.getAttribute('role') === 'textbox';
}

/** Bedienelemente mit eigener Reaktion auf Enter und Leertaste. */
export function isControl(target: EventTarget | null): boolean {
  return (
    target instanceof Element &&
    !!target.closest('button, a[href], summary, [role="button"], [role="link"], input, select')
  );
}

/**
 * Zentrale Tastaturkürzel (docs/04 §7, Klärung #23 Punkt 8). Bereiche melden ihre Kürzel beim
 * Erscheinen an und beim Verschwinden ab (Rückgabe von `register`). Gruppen, die später angemeldet
 * wurden, gewinnen bei gleicher Taste. Ein offener Dialog (aria-modal) blockiert alle Kürzel außer
 * denen, die ausdrücklich in Eingaben gelten. Die Übersicht öffnet die Shell mit '?'.
 */
@Injectable({ providedIn: 'root' })
export class ShortcutService {
  private readonly document = inject(DOCUMENT);
  private readonly registered = signal<readonly ShortcutGroup[]>([]);

  /** Alle angemeldeten Gruppen in Anmeldereihenfolge, für die Übersicht. */
  readonly groups = computed(() => this.registered());

  constructor() {
    const listener = (event: KeyboardEvent) => this.onKeydown(event);
    this.document.addEventListener('keydown', listener);
    inject(DestroyRef).onDestroy(() => this.document.removeEventListener('keydown', listener));
  }

  register(group: ShortcutGroup): () => void {
    this.registered.update((groups) => [...groups, group]);
    return () => this.registered.update((groups) => groups.filter((entry) => entry !== group));
  }

  private onKeydown(event: KeyboardEvent): void {
    if (event.defaultPrevented || event.isComposing || event.repeat) return;
    const editable = isEditable(event.target);
    const inDialog =
      event.target instanceof Element && !!event.target.closest('[aria-modal="true"]');
    const groups = this.registered();
    for (let index = groups.length - 1; index >= 0; index--) {
      for (const shortcut of groups[index].shortcuts) {
        if (!matches(parseKeys(shortcut.keys), event)) continue;
        if ((editable || inDialog) && !shortcut.inInputs) continue;
        if (shortcut.notOnControls && isControl(event.target)) continue;
        event.preventDefault();
        shortcut.run(event);
        return;
      }
    }
  }
}
