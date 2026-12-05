import { ChangeDetectionStrategy, Component, input } from '@angular/core';

export interface DetailEntry {
  readonly key: string;
  readonly value: string;
}

/** Werte aus Actuator-Antworten lesbar: Text und Zahlen direkt, alles andere als kompaktes JSON. */
export function detailEntries(values: Record<string, unknown>): DetailEntry[] {
  return Object.entries(values).map(([key, value]) => ({
    key,
    value:
      value === null || value === undefined
        ? '–'
        : typeof value === 'object'
          ? JSON.stringify(value)
          : String(value),
  }));
}

/** Schlüssel und Werte im Detailbereich der Administration. */
@Component({
  selector: 'gp-detail-list',
  template: `
    @if (entries().length) {
      <dl>
        @for (entry of entries(); track entry.key) {
          <div class="entry">
            <dt>{{ entry.key }}</dt>
            <dd>{{ entry.value }}</dd>
          </div>
        }
      </dl>
    } @else {
      <p class="empty">{{ empty() }}</p>
    }
  `,
  styles: `
    dl {
      display: grid;
      gap: var(--gp-space-2);
      margin: 0;
    }

    .entry {
      display: grid;
      gap: 2px;
    }

    dt {
      color: var(--gp-color-text-muted);
      font: var(--gp-text-label);
      letter-spacing: var(--gp-tracking-label);
      text-transform: uppercase;
    }

    dd {
      margin: 0;
      font: var(--gp-text-body-s);
      overflow-wrap: anywhere;
    }

    .empty {
      color: var(--gp-color-text-muted);
      font: var(--gp-text-body-s);
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class DetailList {
  readonly entries = input.required<readonly DetailEntry[]>();
  /** Übersetzter Text, wenn es keine Werte gibt. */
  readonly empty = input.required<string>();
}
