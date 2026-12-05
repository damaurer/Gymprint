import { ChangeDetectionStrategy, Component, computed, input } from '@angular/core';

import { DataColumn } from '../ui/data-table/data-table';
import { ChartRow, RankItem } from './chart';
import { ChartBase } from './chart-base';
import { ChartFrame } from './chart-frame';

/**
 * Rangbalken (#78, docs/04 §5.8b „Muskelgruppen“): waagerechte Balken nach Wert sortiert, Beschriftung links,
 * Wert rechts; Einträge mit Hinweis (vernachlässigte Gruppen) gedämpft und mit Hinweistext. Keine Kreisdiagramme.
 * Beschriftung und Wert stehen als Text in einer Liste (lesbar ohne Antippen, umbrechend bei 200 % Schrift);
 * nur die Balken sind Grafik.
 */
@Component({
  selector: 'gp-chart-rank',
  imports: [ChartFrame],
  template: `
    <gp-chart-frame [label]="label()" [columns]="columns()" [rows]="rows()">
      <ol class="rank" [attr.aria-label]="summary()">
        @for (item of sorted(); track item.key) {
          <li class="item" [class.neglected]="!!item.hint">
            <span class="name">{{ item.label }}</span>
            <span class="value">{{ valueText(item.value) }}</span>
            <svg class="track enter" aria-hidden="true" focusable="false" height="8">
              <rect class="fill" rx="4" height="8" [attr.width]="share(item) + '%'" />
            </svg>
            @if (item.hint) {
              <span class="hint">{{ item.hint }}</span>
            }
          </li>
        }
      </ol>
    </gp-chart-frame>
  `,
  styleUrl: './chart-rank.scss',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class ChartRank extends ChartBase {
  readonly items = input.required<readonly RankItem[]>();

  protected readonly sorted = computed(() =>
    [...this.items()].sort((a, b) => b.value - a.value || a.label.localeCompare(b.label)),
  );

  private readonly max = computed(() => Math.max(0, ...this.items().map((item) => item.value)));

  protected readonly columns = computed<readonly DataColumn[]>(() => [
    { key: 'label', label: this.category() },
    { key: 'value', label: this.translate.instant('chart.value'), numeric: true },
    { key: 'hint', label: this.translate.instant('chart.note') },
  ]);

  protected readonly rows = computed<readonly ChartRow[]>(() =>
    this.sorted().map((item) => ({
      key: item.key,
      label: item.label,
      value: this.valueText(item.value),
      hint: item.hint ?? '',
    })),
  );

  protected share(item: RankItem): number {
    const max = this.max();
    // Auch kleine Werte bleiben als schmaler Balken sichtbar
    return max > 0 && item.value > 0 ? Math.max(2, (item.value / max) * 100) : 0;
  }

  protected count(): number {
    return 0;
  }

  protected centers(): readonly number[] {
    return [];
  }
}
