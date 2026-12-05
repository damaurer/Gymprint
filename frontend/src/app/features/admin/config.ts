import { ChangeDetectionStrategy, Component, computed, inject, signal } from '@angular/core';
import { TranslatePipe } from '@ngx-translate/core';

import { Button } from '../../shared/ui/button/button';
import { DataTable } from '../../shared/ui/data-table/data-table';
import { Field, Input } from '../../shared/ui/form/field';
import { AdminApi, Environment } from './admin-api';
import { AdminPage } from './admin-page';

interface PropertyRow {
  readonly id: string;
  readonly name: string;
  readonly value: string;
  readonly source: string;
}

/** Höchstens so viele Zeilen auf einmal; der Rest über den Filter. */
const LIMIT = 200;

/**
 * Konfiguration (FA-ADM-04) aus /management/env: alle Eigenschaften mit Quelle. Geheimnisse maskiert schon
 * der Server (SanitizingFunction); hier kommen sie nur als „******“ an.
 */
@Component({
  selector: 'gp-admin-config',
  imports: [AdminPage, Button, DataTable, Field, Input, TranslatePipe],
  template: `
    <gp-admin-page
      [title]="'admin.config.title' | translate"
      [description]="'admin.config.description' | translate"
    >
      <button gpButton="secondary" type="button" gpAdminActions (click)="load()">
        {{ 'admin.refresh' | translate }}
      </button>

      <div class="toolbar">
        @if (env(); as env) {
          <p class="hint">
            {{ 'admin.config.profiles' | translate }}:
            {{ env.activeProfiles.length ? env.activeProfiles.join(', ') : '–' }}
          </p>
        }
        <gp-field
          [label]="'admin.filter' | translate"
          [hint]="'admin.config.filterHint' | translate"
        >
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
        [caption]="'admin.config.title' | translate"
        [columns]="[
          { key: 'name', label: 'admin.config.name' | translate },
          { key: 'value', label: 'admin.config.value' | translate },
          { key: 'source', label: 'admin.config.source' | translate },
        ]"
        [rows]="visible()"
        [rowKey]="key"
      />
      @if (matches().length > visible().length) {
        <p class="more">
          {{ 'admin.more' | translate: { count: matches().length - visible().length } }}
        </p>
      }
    </gp-admin-page>
  `,
  styleUrl: './admin-common.scss',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class AdminConfig {
  private readonly api = inject(AdminApi);

  protected readonly env = signal<Environment | null>(null);
  protected readonly filter = signal('');
  protected readonly failed = signal(false);
  protected readonly key = (row: PropertyRow) => row.id;

  private readonly rows = computed<PropertyRow[]>(() =>
    (this.env()?.propertySources ?? []).flatMap((source) =>
      Object.entries(source.properties ?? {}).map(([name, property]) => ({
        id: `${source.name}\u0000${name}`,
        name,
        value:
          property.value === null || property.value === undefined ? '' : String(property.value),
        source: source.name,
      })),
    ),
  );

  protected readonly matches = computed(() => {
    const filter = this.filter().trim().toLowerCase();
    return this.rows().filter(
      (row) => row.name.toLowerCase().includes(filter) || row.source.toLowerCase().includes(filter),
    );
  });

  protected readonly visible = computed(() => this.matches().slice(0, LIMIT));

  constructor() {
    void this.load();
  }

  protected async load(): Promise<void> {
    try {
      this.env.set(await this.api.environment());
      this.failed.set(false);
    } catch {
      this.failed.set(true);
    }
  }
}
