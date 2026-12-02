import { ChangeDetectionStrategy, Component, computed, inject } from '@angular/core';
import { TranslatePipe } from '@ngx-translate/core';

import { CatalogArea, SHORTCUT_CATALOG, isSingleKey, parseKeys } from './shortcut-catalog';
import { ShortcutService } from './shortcut.service';

/** Anzeige einer Taste: Pfeile als Zeichen, Namen übersetzt. */
const KEY_LABELS: Record<string, string> = {
  ArrowLeft: '←',
  ArrowRight: '→',
  ArrowUp: '↑',
  ArrowDown: '↓',
};

/**
 * Übersicht der Tastaturkürzel (Benutzerhandbuch Anhang C), geöffnet mit '?' oder aus den Einstellungen.
 * Erzeugt aus dem Katalog: zuerst die Bereiche, die gerade gelten, dann alle übrigen. Ist
 * „Einzeltasten-Kürzel“ aus, stehen diese Kürzel als ausgeschaltet da.
 */
@Component({
  selector: 'gp-shortcut-help',
  imports: [TranslatePipe],
  template: `
    <h2 class="title" id="gp-shortcut-help-title">{{ 'shortcuts.title' | translate }}</h2>
    @if (!singleKeys()) {
      <p class="note" data-testid="single-keys-off">{{ 'shortcuts.singleKeysOff' | translate }}</p>
    }
    @for (group of groups(); track group.area) {
      <section class="group">
        <h3 class="group-title">{{ group.title | translate }}</h3>
        <dl class="list">
          @for (shortcut of group.shortcuts; track shortcut.keys) {
            <div class="row" [class.off]="isOff(group, shortcut.keys)">
              <dt class="keys">
                @for (part of parts(shortcut.keys); track $index) {
                  @if (!$first) {
                    <span aria-hidden="true">+</span>
                  }
                  <kbd>{{ part.translate ? (part.label | translate) : part.label }}</kbd>
                }
              </dt>
              <dd>
                {{ shortcut.description | translate }}
                @if (isOff(group, shortcut.keys)) {
                  <span class="off-label">{{ 'shortcuts.off' | translate }}</span>
                }
              </dd>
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

    .note {
      color: var(--gp-color-text-secondary);
    }

    .off-label {
      margin-inline-start: var(--gp-space-2);
      color: var(--gp-color-text-muted);
      font: var(--gp-text-body-s);
    }

    .row.off kbd {
      text-decoration: line-through;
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
  // Die Liste ist länger als das Sheet: fokussierbar, damit sie sich auch per Pfeiltasten scrollen lässt
  host: { tabindex: '0', role: 'region', 'aria-labelledby': 'gp-shortcut-help-title' },
})
export class ShortcutHelp {
  private readonly shortcuts = inject(ShortcutService);

  protected readonly singleKeys = this.shortcuts.singleKeys;

  protected readonly groups = computed<CatalogArea[]>(() => {
    const active = this.shortcuts.activeAreas();
    const now = SHORTCUT_CATALOG.filter((area) => area.area === 'global' || active.has(area.area));
    return [...now, ...SHORTCUT_CATALOG.filter((area) => !now.includes(area))];
  });

  protected isOff(group: CatalogArea, keys: string): boolean {
    return !this.singleKeys() && group.kind === 'service' && isSingleKey(keys);
  }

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
