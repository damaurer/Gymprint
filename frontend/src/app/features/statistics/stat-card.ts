import { ChangeDetectionStrategy, Component, input } from '@angular/core';

import { Card } from '../../shared/ui/card/card';

let nextId = 0;

/**
 * Karte der Statistik (docs/04 §5.8b): Überschrift, Kernaussage in einem Satz, darunter das Diagramm mit „Als
 * Tabelle“ (aus `gp-chart-frame`). Aktionen der Karte (Umschalter) kommen mit `gpCardActions` neben die Überschrift.
 */
@Component({
  selector: 'gp-stat-card',
  imports: [Card],
  template: `
    <gp-card>
      <section class="card" [attr.aria-labelledby]="headingId">
        <div class="head">
          <h2 class="title" [id]="headingId">{{ heading() }}</h2>
          <ng-content select="[gpCardActions]" />
        </div>
        @if (statement()) {
          <p class="statement">{{ statement() }}</p>
        }
        <ng-content />
      </section>
    </gp-card>
  `,
  styles: `
    :host {
      display: block;
      min-width: 0;
    }

    gp-card {
      height: 100%;
    }

    .card {
      display: grid;
      gap: var(--gp-space-3);
      min-width: 0;
    }

    .head {
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      justify-content: space-between;
      gap: var(--gp-space-2);
    }

    .title {
      margin: 0;
      font: var(--gp-text-title-m);
      color: var(--gp-color-text-strong);
    }

    .statement {
      margin: 0;
      font: var(--gp-text-body);
      color: var(--gp-color-text-secondary);
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class StatCard {
  readonly heading = input.required<string>();
  /** Kernaussage, berechnet aus derselben Reihe wie das Diagramm. */
  readonly statement = input<string | null>(null);

  protected readonly headingId = `gp-stat-card-${nextId++}`;
}
