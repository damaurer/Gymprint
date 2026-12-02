import { DOCUMENT, DestroyRef, Injectable, computed, effect, inject, signal } from '@angular/core';

import {
  CatalogShortcut,
  SHORTCUT_CATALOG,
  ShortcutArea,
  isSingleKey,
  parseKeys,
} from './shortcut-catalog';

export { parseKeys } from './shortcut-catalog';

/** Ein angemeldetes Kürzel: Eintrag aus dem Katalog mit der Aktion des Bereichs. */
export interface Shortcut extends CatalogShortcut {
  readonly run: (event: KeyboardEvent) => void;
}

interface RegisteredArea {
  readonly area: ShortcutArea;
  readonly shortcuts: readonly Shortcut[];
}

/** Aktionen eines Bereichs nach `CatalogShortcut.action`; fehlende Aktionen werden nicht angemeldet. */
export type ShortcutActions = Readonly<Record<string, (event: KeyboardEvent) => void>>;

function matches(keys: string, event: KeyboardEvent): boolean {
  const parsed = parseKeys(keys);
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
 * Zentrale Tastaturkürzel (docs/04 §7, Klärung #23 Punkt 8, ADR 0011 und 0100). Die Belegung steht nur
 * im Katalog (`SHORTCUT_CATALOG`); Bereiche melden beim Erscheinen ihre Aktionen an und beim
 * Verschwinden ab (Rückgabe von `register`). Später angemeldete Bereiche gewinnen bei gleicher Taste.
 * Ein offener Dialog (aria-modal) blockiert alle Kürzel außer denen, die ausdrücklich in Eingaben
 * gelten. Ist „Einzeltasten-Kürzel“ aus (`singleKeys`), lösen Kürzel aus einem Zeichen nicht aus.
 */
@Injectable({ providedIn: 'root' })
export class ShortcutService {
  private readonly document = inject(DOCUMENT);
  private readonly registered = signal<readonly RegisteredArea[]>([]);

  /**
   * Einstellung „Einzeltasten-Kürzel“ (#127, WCAG 2.1.4); setzt der `SettingsService`. Der Browser merkt sich
   * den letzten Stand, damit er schon vor dem Öffnen der lokalen Datenbank gilt.
   */
  readonly singleKeys = signal(readSingleKeys(this.document.defaultView));

  /** Bereiche, die gerade angemeldet sind (ohne doppelte), z. B. um sie in der Übersicht hervorzuheben. */
  readonly activeAreas = computed(() => new Set(this.registered().map((entry) => entry.area)));

  constructor() {
    effect(() => writeSingleKeys(this.document.defaultView, this.singleKeys()));
    const listener = (event: KeyboardEvent) => this.onKeydown(event);
    this.document.addEventListener('keydown', listener);
    inject(DestroyRef).onDestroy(() => this.document.removeEventListener('keydown', listener));
  }

  register(area: ShortcutArea, actions: ShortcutActions): () => void {
    const catalog = SHORTCUT_CATALOG.find((entry) => entry.area === area);
    if (!catalog || catalog.kind !== 'service') {
      throw new Error(`Bereich ${area} meldet keine Kürzel über den Dienst an`);
    }
    const shortcuts = catalog.shortcuts
      .filter((shortcut) => actions[shortcut.action])
      .map((shortcut) => ({ ...shortcut, run: actions[shortcut.action] }));
    const entry: RegisteredArea = { area, shortcuts };
    this.registered.update((entries) => [...entries, entry]);
    return () => this.registered.update((entries) => entries.filter((other) => other !== entry));
  }

  private onKeydown(event: KeyboardEvent): void {
    if (event.defaultPrevented || event.isComposing || event.repeat) return;
    const editable = isEditable(event.target);
    const inDialog =
      event.target instanceof Element && !!event.target.closest('[aria-modal="true"]');
    const entries = this.registered();
    const singleKeys = this.singleKeys();
    for (let index = entries.length - 1; index >= 0; index--) {
      for (const shortcut of entries[index].shortcuts) {
        if (!matches(shortcut.keys, event)) continue;
        if ((editable || inDialog) && !shortcut.inInputs) continue;
        if (shortcut.notOnControls && isControl(event.target)) continue;
        if (!singleKeys && isSingleKey(shortcut.keys)) continue;
        event.preventDefault();
        shortcut.run(event);
        return;
      }
    }
  }
}

const SINGLE_KEYS_KEY = 'gp.singleKeyShortcuts';

function readSingleKeys(window: Window | null): boolean {
  try {
    return window?.localStorage.getItem(SINGLE_KEYS_KEY) !== 'false';
  } catch {
    return true;
  }
}

function writeSingleKeys(window: Window | null, value: boolean): void {
  try {
    if (value) window?.localStorage.removeItem(SINGLE_KEYS_KEY);
    else window?.localStorage.setItem(SINGLE_KEYS_KEY, 'false');
  } catch {
    // Speicher gesperrt: gilt bis zum Neuladen
  }
}
