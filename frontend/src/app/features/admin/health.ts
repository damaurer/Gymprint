import { ChangeDetectionStrategy, Component, computed, inject, signal } from '@angular/core';
import { TranslatePipe } from '@ngx-translate/core';

import { Button } from '../../shared/ui/button/button';
import { Card } from '../../shared/ui/card/card';
import { DataCell, DataTable } from '../../shared/ui/data-table/data-table';
import { AdminApi, HealthComponent } from './admin-api';
import { AdminPage } from './admin-page';
import { DetailList, detailEntries } from './detail-list';
import { StatusBadge } from './status-badge';

interface HealthRow {
  readonly name: string;
  readonly status: string;
  readonly details: Record<string, unknown>;
}

/** Verschachtelte Komponenten (z. B. Gruppen) als eine Liste mit Pfad, z. B. „db“ oder „ping“. */
function flatten(
  components: Record<string, HealthComponent> | undefined,
  prefix = '',
): HealthRow[] {
  return Object.entries(components ?? {}).flatMap(([key, component]) => {
    const name = prefix ? `${prefix} / ${key}` : key;
    return [
      { name, status: component.status, details: component.details ?? {} },
      ...flatten(component.components, name),
    ];
  });
}

/** Gesundheit (FA-ADM-04): Gesamtzustand und Zustand je Komponente aus /management/health. */
@Component({
  selector: 'gp-admin-health',
  imports: [AdminPage, Button, Card, DataCell, DataTable, DetailList, StatusBadge, TranslatePipe],
  template: `
    <gp-admin-page
      [title]="'admin.health.title' | translate"
      [description]="'admin.health.description' | translate"
      [detailLabel]="'admin.detail' | translate"
    >
      <button gpButton="secondary" type="button" gpAdminActions (click)="load()">
        {{ 'admin.refresh' | translate }}
      </button>

      @if (health(); as health) {
        <gp-card class="overall">
          <span class="label">{{ 'admin.health.overall' | translate }}</span>
          <gp-status-badge [status]="health.status" />
        </gp-card>
        <gp-data-table
          [caption]="'admin.health.components' | translate"
          [columns]="[
            { key: 'name', label: 'admin.health.component' | translate },
            { key: 'status', label: 'admin.health.status' | translate },
          ]"
          [rows]="rows()"
          [rowKey]="key"
          selectable
          [selectedKey]="selected()?.name ?? null"
          (rowSelect)="selected.set($event)"
        >
          <ng-template gpCell="status" let-row>
            <gp-status-badge [status]="row.status" />
          </ng-template>
        </gp-data-table>
      } @else if (failed()) {
        <p class="error" role="alert">{{ 'admin.loadFailed' | translate }}</p>
      }

      <div gpAdminDetail>
        @if (selected(); as row) {
          <gp-card>
            <h3 class="detail-title">{{ row.name }}</h3>
            <gp-status-badge [status]="row.status" />
            <gp-detail-list [entries]="details()" [empty]="'admin.health.noDetails' | translate" />
          </gp-card>
        } @else {
          <p class="hint">{{ 'admin.health.selectHint' | translate }}</p>
        }
      </div>
    </gp-admin-page>
  `,
  styleUrl: './admin-common.scss',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class AdminHealth {
  private readonly api = inject(AdminApi);

  protected readonly health = signal<HealthComponent | null>(null);
  protected readonly failed = signal(false);
  protected readonly selected = signal<HealthRow | null>(null);
  protected readonly rows = computed(() => flatten(this.health()?.components));
  protected readonly details = computed(() => detailEntries(this.selected()?.details ?? {}));
  protected readonly key = (row: HealthRow) => row.name;

  constructor() {
    void this.load();
  }

  protected async load(): Promise<void> {
    try {
      const health = await this.api.health();
      this.health.set(health);
      this.failed.set(false);
      const selected = this.selected();
      if (selected)
        this.selected.set(this.rows().find((row) => row.name === selected.name) ?? null);
    } catch {
      this.failed.set(true);
    }
  }
}
