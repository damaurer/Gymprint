import { ChangeDetectionStrategy, Component, computed, inject, signal } from '@angular/core';
import { TranslatePipe, TranslateService } from '@ngx-translate/core';

import { FormatService } from '../../core/format/format.service';
import { ChartSeries } from '../../shared/charts/chart';
import { ChartBars } from '../../shared/charts/chart-bars';
import { ChartLine } from '../../shared/charts/chart-line';
import { Button } from '../../shared/ui/button/button';
import { Card } from '../../shared/ui/card/card';
import { DataTable } from '../../shared/ui/data-table/data-table';
import { AdminApi, KpiOverview, KpiSeries, KpiUnit } from './admin-api';
import { AdminPage } from './admin-page';

interface SeriesRow {
  readonly id: string;
  readonly name: string;
  readonly latest: string;
  readonly average: string;
}

/**
 * Kennzahlen (#103, FA-ADM-05, docs/07 12.6) nach dem Muster der Admin-Seiten (Klärung #23 Punkt 7): je Abschnitt
 * Kacheln, darunter die Verläufe als Tabelle; die gewählte Reihe zeigt der Detailbereich als Diagramm über 30 Tage.
 * Nur Summen je Tag, keine Person. Der Server rechnet höchstens alle fünf Minuten neu.
 */
@Component({
  selector: 'gp-admin-kpis',
  imports: [AdminPage, Button, Card, ChartBars, ChartLine, DataTable, TranslatePipe],
  template: `
    <gp-admin-page
      [title]="'admin.kpis.title' | translate"
      [description]="'admin.kpis.description' | translate"
      [detailLabel]="'admin.detail' | translate"
    >
      <button gpButton="secondary" type="button" gpAdminActions (click)="load()">
        {{ 'admin.refresh' | translate }}
      </button>

      @if (failed()) {
        <p class="error" role="alert">{{ 'admin.loadFailed' | translate }}</p>
      }
      @if (overview(); as overview) {
        <p class="hint" data-testid="kpis-computed">
          {{ 'admin.kpis.computedAt' | translate: { when: computedAt() } }}
        </p>
        @for (section of overview.sections; track section.key) {
          <section class="section" [attr.aria-labelledby]="'kpi-' + section.key">
            <h3 class="detail-title" [id]="'kpi-' + section.key">
              {{ 'admin.kpis.section.' + section.key | translate }}
            </h3>
            <ul class="tiles" role="list">
              @for (tile of section.tiles; track tile.key) {
                <li>
                  <gp-card class="tile">
                    <span class="label">{{
                      'admin.kpis.tile.' + section.key + '.' + tile.key | translate
                    }}</span>
                    <span class="value gp-num">{{ value(tile.value, tile.unit) }}</span>
                  </gp-card>
                </li>
              }
            </ul>
          </section>
        }

        <gp-data-table
          [caption]="'admin.kpis.history' | translate"
          [columns]="[
            { key: 'name', label: 'admin.kpis.series' | translate },
            { key: 'latest', label: 'admin.kpis.today' | translate, numeric: true },
            { key: 'average', label: 'admin.kpis.average' | translate, numeric: true },
          ]"
          [rows]="rows()"
          [rowKey]="key"
          selectable
          [selectedKey]="selected()?.id ?? null"
          (rowSelect)="selectedId.set($event.id)"
        />
      }

      <div gpAdminDetail>
        @if (selected(); as chosen) {
          <gp-card>
            <h3 class="detail-title">{{ chosen.name }}</h3>
            @if (chosen.series.unit === 'count') {
              <gp-chart-bars
                [label]="chosen.name"
                [summary]="summary(chosen.series)"
                [categoryLabel]="'admin.kpis.day' | translate"
                [labels]="labels()"
                [series]="chartSeries(chosen)"
                [format]="formatter(chosen.series.unit)"
              />
            } @else {
              <gp-chart-line
                [label]="chosen.name"
                [summary]="summary(chosen.series)"
                [categoryLabel]="'admin.kpis.day' | translate"
                [unit]="unitLabel(chosen.series.unit)"
                [labels]="labels()"
                [series]="chartSeries(chosen)"
                [format]="formatter(chosen.series.unit)"
                zero
              />
            }
          </gp-card>
        } @else {
          <p class="hint">{{ 'admin.kpis.selectHint' | translate }}</p>
        }
      </div>
    </gp-admin-page>
  `,
  styleUrl: './admin-common.scss',
  styles: `
    .section {
      display: grid;
      gap: var(--gp-space-3);
    }

    .tiles {
      display: grid;
      grid-template-columns: repeat(auto-fill, minmax(160px, 1fr));
      gap: var(--gp-space-3);
      padding: 0;
      list-style: none;
    }

    .tile {
      display: grid;
      gap: var(--gp-space-1);
      height: 100%;
    }

    .value {
      font: var(--gp-text-title-l);
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class AdminKpis {
  private readonly api = inject(AdminApi);
  private readonly format = inject(FormatService);
  private readonly translate = inject(TranslateService);

  protected readonly overview = signal<KpiOverview | null>(null);
  protected readonly failed = signal(false);
  protected readonly selectedId = signal<string | null>(null);
  protected readonly key = (row: SeriesRow) => row.id;

  /** Alle Reihen mit Abschnitt und übersetztem Namen. */
  private readonly all = computed(() =>
    (this.overview()?.sections ?? []).flatMap((section) =>
      section.series.map((series) => ({
        id: `${section.key}.${series.key}`,
        name: this.translate.instant(
          `admin.kpis.seriesName.${section.key}.${series.key}`,
        ) as string,
        series,
      })),
    ),
  );

  protected readonly rows = computed<SeriesRow[]>(() =>
    this.all().map(({ id, name, series }) => {
      const values = series.points
        .map((point) => point.value)
        .filter((v): v is number => v !== null);
      const average = values.length ? values.reduce((a, b) => a + b, 0) / values.length : null;
      return {
        id,
        name,
        latest: this.value(series.points.at(-1)?.value ?? null, series.unit),
        average: this.value(average, series.unit),
      };
    }),
  );

  protected readonly selected = computed(() => {
    const all = this.all();
    return all.find((entry) => entry.id === this.selectedId()) ?? all[0] ?? null;
  });

  protected readonly labels = computed(() =>
    (this.overview()?.sections[0]?.series[0]?.points ?? []).map((point) =>
      this.format.date(`${point.day}T12:00:00Z`, 'short'),
    ),
  );

  protected readonly computedAt = computed(() => {
    const at = this.overview()?.computedAt;
    return at ? this.format.date(at, 'time') : '';
  });

  constructor() {
    void this.load();
  }

  protected async load(): Promise<void> {
    try {
      this.overview.set(await this.api.kpis());
      this.failed.set(false);
    } catch {
      this.failed.set(true);
    }
  }

  protected value(value: number | null, unit: KpiUnit): string {
    if (value === null) return '–';
    if (unit === 'percent') return `${this.format.number(value, 1)} %`;
    if (unit === 'milliseconds') return `${this.format.number(Math.round(value))} ms`;
    return this.format.number(Math.round(value * 10) / 10, value % 1 === 0 ? 0 : 1);
  }

  protected unitLabel(unit: KpiUnit): string | null {
    return unit === 'percent' ? '%' : unit === 'milliseconds' ? 'ms' : null;
  }

  protected formatter(unit: KpiUnit): (value: number) => string {
    return (value) =>
      unit === 'count'
        ? this.format.number(value)
        : this.format.number(value, unit === 'percent' ? 1 : 0);
  }

  protected chartSeries(entry: { id: string; name: string; series: KpiSeries }): ChartSeries[] {
    return [
      { key: entry.id, label: entry.name, values: entry.series.points.map((point) => point.value) },
    ];
  }

  protected summary(series: KpiSeries): string {
    const values = series.points.map((point) => point.value).filter((v): v is number => v !== null);
    if (!values.length) return this.translate.instant('admin.kpis.noValues') as string;
    return this.translate.instant('admin.kpis.summary', {
      min: this.value(Math.min(...values), series.unit),
      max: this.value(Math.max(...values), series.unit),
      days: series.points.length,
    }) as string;
  }
}
