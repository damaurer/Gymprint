import { ChangeDetectionStrategy, Component, input, signal } from '@angular/core';
import { TranslatePipe } from '@ngx-translate/core';

import { Button } from '../ui/button/button';
import { DataColumn, DataTable } from '../ui/data-table/data-table';
import { ChartRow } from './chart';

/**
 * Rahmen jedes Diagramms (#78, FA-STAT-13): Wertanzeige über dem Diagramm (Text, als Live-Bereich angesagt),
 * das Diagramm selbst, die Legende und der Umschalter „Als Tabelle“, der dieselben Daten als `gp-data-table`
 * zeigt. Überschrift und Kernaussage setzt die Karte darum (#79).
 */
@Component({
  selector: 'gp-chart-frame',
  imports: [Button, DataTable, TranslatePipe],
  template: `
    @if (!table()) {
      <p class="readout" aria-live="polite" aria-atomic="true">{{ readout() ?? '' }}</p>
    }
    <div class="plot" [hidden]="table()">
      <ng-content />
    </div>
    @if (table()) {
      <gp-data-table [caption]="label()" [columns]="columns()" [rows]="rows()" [rowKey]="rowKey" />
    }
    <div class="footer">
      <div class="legend" [hidden]="table()"><ng-content select="[gpChartLegend]" /></div>
      <button gpButton="text" type="button" class="toggle" (click)="table.set(!table())">
        {{ (table() ? 'chart.showChart' : 'chart.showTable') | translate }}
      </button>
    </div>
  `,
  styleUrl: './chart-frame.scss',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class ChartFrame {
  readonly label = input.required<string>();
  /** Text der Wertanzeige für den ausgewählten Eintrag, sonst leer (Platz bleibt reserviert). */
  readonly readout = input<string | null>(null);
  readonly columns = input.required<readonly DataColumn[]>();
  readonly rows = input.required<readonly ChartRow[]>();

  /** Tabellenansicht statt Diagramm. */
  readonly table = signal(false);

  protected readonly rowKey = (row: ChartRow) => row.key;
}
