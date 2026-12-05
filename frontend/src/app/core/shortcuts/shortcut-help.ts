import { ChangeDetectionStrategy, Component, computed, inject } from '@angular/core';
import { TranslatePipe } from '@ngx-translate/core';

import { ShortcutGroup, ShortcutService, parseKeys } from './shortcut.service';

/** Anzeige einer Taste: Pfeile als Zeichen, Namen übersetzt. */
const KEY_LABELS: Record<string, string> = {
  ArrowLeft: '←',
  ArrowRight: '→',
  ArrowUp: '↑',
  ArrowDown: '↓',
};

/** Übersicht der Tastaturkürzel (Benutzerhandbuch Anhang C), geöffnet mit '?'. */
@Component({
  selector: 'gp-shortcut-help',
  imports: [TranslatePipe],
  template: `
    <h2 class="title">{{ 'shortcuts.title' | translate }}</h2>
    @for (group of groups(); track group.title) {
      <section class="group">
        <h3 class="group-title">{{ group.title | translate }}</h3>
        <dl class="list">
          @for (shortcut of group.shortcuts; track shortcut.keys) {
            <div class="row">
              <dt class="keys">
                @for (part of parts(shortcut.keys); track $index) {
                  @if (!$first) {
                    <span aria-hidden="true">+</span>
                  }
                  <kbd>{{ part.translate ? (part.label | translate) : part.label }}</kbd>
                }
              </dt>
              <dd>{{ shortcut.description | translate }}</dd>
            </div>
          }
        </dl>
      </section>
    }
  `,
  styles: `
    :host {
      display: grid;
      gap: var(--gp-space-5);
    }

    .title {
      font: var(--gp-text-title-l);
    }

    .group {
      display: grid;
      gap: var(--gp-space-2);
    }

    .group-title {
      font: var(--gp-text-label);
      letter-spacing: var(--gp-tracking-label);
      text-transform: uppercase;
      color: var(--gp-color-text-muted);
    }

    .list {
      display: grid;
      gap: var(--gp-space-1);
    }

    .row {
      display: grid;
      grid-template-columns: minmax(120px, auto) 1fr;
      align-items: center;
      gap: var(--gp-space-3);
      min-height: var(--gp-touch-min);
    }

    .keys {
      display: flex;
      align-items: center;
      gap: var(--gp-space-1);
      color: var(--gp-color-text-muted);
    }

    kbd {
      min-width: 32px;
      padding: var(--gp-space-1) var(--gp-space-2);
      border: 1px solid var(--gp-color-outline);
      border-radius: var(--gp-radius-s);
      background: var(--gp-color-control);
      color: var(--gp-color-text);
      font: var(--gp-text-body-s);
      font-weight: 700;
      text-align: center;
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class ShortcutHelp {
  private readonly shortcuts = inject(ShortcutService);

  /**
   * Gruppen mit gleichem Titel erscheinen zusammen ('?' meldet die App an, '/' der Rahmen); bei
   * gleicher Taste gilt wie beim Auslösen die zuletzt angemeldete Gruppe.
   */
  protected readonly groups = computed<ShortcutGroup[]>(() => {
    const merged = new Map<string, Map<string, ShortcutGroup['shortcuts'][number]>>();
    for (const group of this.shortcuts.groups()) {
      const entries = merged.get(group.title) ?? new Map();
      for (const shortcut of group.shortcuts) entries.set(shortcut.keys, shortcut);
      merged.set(group.title, entries);
    }
    return [...merged].map(([title, entries]) => ({ title, shortcuts: [...entries.values()] }));
  });

  protected parts(keys: string): { label: string; translate: boolean }[] {
    const parsed = parseKeys(keys);
    const modifiers = [
      parsed.ctrl ? 'shortcuts.key.ctrl' : null,
      parsed.alt ? 'shortcuts.key.alt' : null,
      parsed.shift ? 'shortcuts.key.shift' : null,
    ].filter((key): key is string => key !== null);
    const named: Record<string, string> = {
      ' ': 'shortcuts.key.space',
      Enter: 'shortcuts.key.enter',
      PageUp: 'shortcuts.key.pageUp',
      PageDown: 'shortcuts.key.pageDown',
      Escape: 'shortcuts.key.escape',
    };
    const key = named[parsed.key]
      ? { label: named[parsed.key], translate: true }
      : { label: KEY_LABELS[parsed.key] ?? parsed.key.toUpperCase(), translate: false };
    return [...modifiers.map((label) => ({ label, translate: true })), key];
  }
}
