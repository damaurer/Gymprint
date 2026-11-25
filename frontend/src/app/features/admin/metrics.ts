import { ChangeDetectionStrategy, Component, computed, inject, signal } from '@angular/core';
import { TranslatePipe } from '@ngx-translate/core';

import { FormatService } from '../../core/format/format.service';
import { Button } from '../../shared/ui/button/button';
import { Card } from '../../shared/ui/card/card';
import { DataTable } from '../../shared/ui/data-table/data-table';
import { Field, Input } from '../../shared/ui/form/field';
import { AdminApi, Metric } from './admin-api';
import { AdminPage } from './admin-page';
import { DetailList, DetailEntry } from './detail-list';

interface MetricRow {
  readonly name: string;
  readonly group: string;
}

/** Metriken (FA-ADM-04): Namen aus /management/metrics, Werte und Tags der gewählten Metrik. */
@Component({
  selector: 'gp-admin-metrics',
  imports: [AdminPage, Button, Card, DataTable, DetailList, Field, Input, TranslatePipe],
  template: `
    <gp-admin-page
      [title]="'admin.metrics.title' | translate"
      [description]="'admin.metrics.description' | translate"
      [detailLabel]="'admin.detail' | translate"
    >
      <button gpButton="secondary" type="button" gpAdminActions (click)="load()">
        {{ 'admin.refresh' | translate }}
      </button>

      <div class="toolbar">
        <gp-field [label]="'admin.filter' | translate">
          <input
            gpInput
            type="search"
            data-gp-search
            [value]="filter()"
            (input)="filter.set($any($event.target).value)"
          />
        </gp-field>
      </div>

      @if (failed()) {
        <p class="error" role="alert">{{ 'admin.loadFailed' | translate }}</p>
      }
      <gp-data-table
        [caption]="'admin.metrics.title' | translate"
        [columns]="[
          { key: 'name', label: 'admin.metrics.name' | translate },
          { key: 'group', label: 'admin.metrics.group' | translate },
        ]"
        [rows]="rows()"
        [rowKey]="key"
        selectable
        [selectedKey]="metric()?.name ?? null"
        (rowSelect)="open($event.name)"
      />

      <div gpAdminDetail>
        @if (metric(); as metric) {
          <gp-card>
            <h3 class="detail-title">{{ metric.name }}</h3>
            @if (metric.description) {
              <p class="hint">{{ metric.description }}</p>
            }
            <gp-detail-list
              [entries]="measurements()"
              [empty]="'admin.metrics.noValues' | translate"
            />
            @if (metric.availableTags.length) {
              <span class="label">{{ 'admin.metrics.tags' | translate }}</span>
              <gp-detail-list [entries]="tags()" [empty]="''" />
            }
          </gp-card>
        } @else {
          <p class="hint">{{ 'admin.metrics.selectHint' | translate }}</p>
        }
      </div>
    </gp-admin-page>
  `,
  styleUrl: './admin-common.scss',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class AdminMetrics {
  private readonly api = inject(AdminApi);
  private readonly format = inject(FormatService);

  protected readonly names = signal<readonly string[]>([]);
  protected readonly filter = signal('');
  protected readonly failed = signal(false);
  protected readonly metric = signal<Metric | null>(null);
  protected readonly key = (row: MetricRow) => row.name;

  protected readonly rows = computed<MetricRow[]>(() => {
    const filter = this.filter().trim().toLowerCase();
    return this.names()
      .filter((name) => name.toLowerCase().includes(filter))
      .map((name) => ({ name, group: name.split('.')[0] }));
  });

  protected readonly measurements = computed<DetailEntry[]>(() => {
    const metric = this.metric();
    if (!metric) return [];
    const unit = metric.baseUnit ? ` ${metric.baseUnit}` : '';
    return metric.measurements.map((m) => ({
      key: m.statistic,
      value: `${this.format.number(m.value, 3)}${unit}`,
    }));
  });

  protected readonly tags = computed<DetailEntry[]>(() =>
    (this.metric()?.availableTags ?? []).map((tag) => ({
      key: tag.tag,
      value: tag.values.join(', '),
    })),
  );

  constructor() {
    void this.load();
  }

  protected async load(): Promise<void> {
    try {
      this.names.set([...(await this.api.metricNames()).names].sort());
      this.failed.set(false);
      const current = this.metric();
      if (current) await this.open(current.name);
    } catch {
      this.failed.set(true);
    }
  }

  protected async open(name: string): Promise<void> {
    try {
      this.metric.set(await this.api.metric(name));
    } catch {
      this.failed.set(true);
    }
  }
}
