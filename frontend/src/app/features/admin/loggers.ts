import { ChangeDetectionStrategy, Component, computed, inject, signal } from '@angular/core';
import { TranslatePipe, TranslateService } from '@ngx-translate/core';

import { Button } from '../../shared/ui/button/button';
import { DataCell, DataTable } from '../../shared/ui/data-table/data-table';
import { Field, Input } from '../../shared/ui/form/field';
import { ToastService } from '../../shared/ui/toast/toast.service';
import { AdminApi, Loggers } from './admin-api';
import { AdminPage } from './admin-page';

interface LoggerRow {
  readonly name: string;
  readonly configured: string | null;
  readonly effective: string;
}

const LIMIT = 100;
/** Auswahlwert für „vom übergeordneten Logger erben“ (configuredLevel null). */
const INHERIT = '';
/** Wurzel-Logger (LoggingSystem.ROOT_LOGGER_NAME). */
const ROOT = 'ROOT';

/**
 * Log-Level zur Laufzeit (FA-ADM-04) über /management/loggers. Eine Änderung wirkt sofort und gilt bis
 * zum nächsten Neustart. Ohne Filter stehen nur die ausdrücklich eingestellten Logger da.
 */
@Component({
  selector: 'gp-admin-loggers',
  imports: [AdminPage, Button, DataCell, DataTable, Field, Input, TranslatePipe],
  template: `
    <gp-admin-page
      [title]="'admin.loggers.title' | translate"
      [description]="'admin.loggers.description' | translate"
    >
      <button gpButton="secondary" type="button" gpAdminActions (click)="load()">
        {{ 'admin.refresh' | translate }}
      </button>

      <div class="toolbar">
        <gp-field
          [label]="'admin.filter' | translate"
          [hint]="'admin.loggers.filterHint' | translate"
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
        [caption]="'admin.loggers.title' | translate"
        [columns]="[
          { key: 'name', label: 'admin.loggers.name' | translate },
          { key: 'configured', label: 'admin.loggers.configured' | translate },
          { key: 'effective', label: 'admin.loggers.effective' | translate },
        ]"
        [rows]="visible()"
        [rowKey]="key"
      >
        <ng-template gpCell="configured" let-row>
          <select
            gpInput
            class="level"
            [attr.aria-label]="'admin.loggers.levelFor' | translate: { name: row.name }"
            (change)="change(row, $any($event.target))"
          >
            <!-- Auswahl über [selected], weil [value] am select vor den Optionen gesetzt würde -->
            <!-- ROOT hat keinen übergeordneten Logger; Logback lehnt dort null ab -->
            @if (row.name !== root) {
              <option [value]="inherit" [selected]="row.configured === null">
                {{ 'admin.loggers.inherit' | translate }}
              </option>
            }
            @for (level of levels(); track level) {
              <option [value]="level" [selected]="level === row.configured">{{ level }}</option>
            }
          </select>
        </ng-template>
      </gp-data-table>
      @if (matches().length > visible().length) {
        <p class="more">
          {{ 'admin.more' | translate: { count: matches().length - visible().length } }}
        </p>
      }
    </gp-admin-page>
  `,
  styleUrl: './admin-common.scss',
  styles: `
    .level {
      min-width: 9rem;
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class AdminLoggers {
  private readonly api = inject(AdminApi);
  private readonly toasts = inject(ToastService);
  private readonly translate = inject(TranslateService);

  protected readonly data = signal<Loggers | null>(null);
  protected readonly filter = signal('');
  protected readonly failed = signal(false);
  protected readonly inherit = INHERIT;
  protected readonly root = ROOT;
  protected readonly key = (row: LoggerRow) => row.name;
  protected readonly levels = computed(() => this.data()?.levels ?? []);

  protected readonly matches = computed<LoggerRow[]>(() => {
    const filter = this.filter().trim().toLowerCase();
    return Object.entries(this.data()?.loggers ?? {})
      .map(([name, levels]) => ({
        name,
        configured: levels.configuredLevel ?? null,
        effective: levels.effectiveLevel ?? '',
      }))
      .filter((row) =>
        filter ? row.name.toLowerCase().includes(filter) : row.configured !== null,
      );
  });

  protected readonly visible = computed(() => this.matches().slice(0, LIMIT));

  constructor() {
    void this.load();
  }

  protected async load(): Promise<void> {
    try {
      this.data.set(await this.api.loggers());
      this.failed.set(false);
    } catch {
      this.failed.set(true);
    }
  }

  protected async change(row: LoggerRow, select: HTMLSelectElement): Promise<void> {
    const level = select.value;
    const name = row.name;
    try {
      await this.api.setLogLevel(name, level === INHERIT ? null : level);
      this.toasts.show(this.translate.instant('admin.loggers.changed', { name }) as string);
      await this.load();
    } catch {
      this.toasts.show(this.translate.instant('admin.loggers.changeFailed') as string);
      // Die Bindungen an [selected] ändern sich nicht, die Auswahl zeigte sonst weiter das abgelehnte Level
      select.value = row.configured ?? INHERIT;
    }
  }
}
