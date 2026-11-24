import { ChangeDetectionStrategy, Component, input } from '@angular/core';

/** Gruppe von Kennzahlen in einer Karte: schmal untereinander, ab 360 px Kartenbreite nebeneinander. */
@Component({
  selector: 'gp-metrics',
  template: '<ng-content />',
  styles: `
    :host {
      display: grid;
      gap: var(--gp-space-3);
    }

    @container gp-card (min-width: 360px) {
      :host {
        grid-auto-flow: column;
        grid-auto-columns: 1fr;
      }
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
  host: { role: 'list' },
})
export class Metrics {}

/** Eine Kennzahl: große Zahl, kleine Einheit daneben, Beschriftung darüber (docs/04 §2). */
@Component({
  selector: 'gp-metric',
  template: `
    <span class="label">{{ label() }}</span>
    <span class="figure">
      <span class="value gp-num">{{ value() }}</span>
      @if (unit()) {
        <span class="unit">{{ unit() }}</span>
      }
    </span>
  `,
  styles: `
    :host {
      display: grid;
      gap: var(--gp-space-1);
    }

    .label {
      font: var(--gp-text-label);
      letter-spacing: var(--gp-tracking-label);
      text-transform: uppercase;
      color: var(--gp-color-text-muted);
    }

    .figure {
      display: flex;
      align-items: baseline;
      gap: var(--gp-space-1);
    }

    .value {
      font: var(--gp-text-metric-m);
      color: var(--gp-color-text-strong);
    }

    .unit {
      font: var(--gp-text-body-s);
      font-weight: 600;
      text-transform: uppercase;
      color: var(--gp-color-text-muted);
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
  host: { role: 'listitem' },
})
export class Metric {
  readonly label = input.required<string>();
  readonly value = input.required<string | number>();
  readonly unit = input<string>();
}
