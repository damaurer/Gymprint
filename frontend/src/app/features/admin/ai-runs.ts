import { ChangeDetectionStrategy, Component, computed, inject, signal } from '@angular/core';
import { TranslatePipe, TranslateService } from '@ngx-translate/core';

import { FormatService } from '../../core/format/format.service';
import { Button } from '../../shared/ui/button/button';
import { DataCell, DataTable } from '../../shared/ui/data-table/data-table';
import { AdminApi, AiRunSummary } from './admin-api';

interface RunRow {
  readonly ref: string;
  readonly when: string;
  readonly purpose: string;
  readonly status: string;
  readonly failure: string;
  readonly iterations: string;
  readonly tools: string;
  readonly duration: string;
  readonly tokens: string;
}

/**
 * Letzte Läufe aller Personen für die Fehlersuche (#103, docs/03 Störungstabelle): nur technische Angaben (Zeit, Zweck,
 * Status, Fehlercode, Iterationen, Werkzeuge, Prüffehler, Dauer, Tokens), keine Nachrichten und keine Person; die
 * Kennung ist ein kurzer Hash. Zum Nachstellen dient der eigene Chat mit „Debug anzeigen“.
 */
@Component({
  selector: 'gp-admin-ai-runs',
  imports: [Button, DataCell, DataTable, TranslatePipe],
  template: `
    <div class="head">
      <h3 id="ai-runs-title" class="detail-title">{{ 'admin.ai.runs.title' | translate }}</h3>
      <button gpButton="secondary" type="button" (click)="load()">
        {{ 'admin.refresh' | translate }}
      </button>
    </div>
    <p class="hint">{{ 'admin.ai.runs.hint' | translate }}</p>
    @if (failed()) {
      <p class="error" role="alert">{{ 'admin.loadFailed' | translate }}</p>
    } @else if (loaded() && rows().length === 0) {
      <p class="hint">{{ 'admin.ai.runs.empty' | translate }}</p>
    } @else if (rows().length > 0) {
      <gp-data-table
        [caption]="'admin.ai.runs.title' | translate"
        [columns]="[
          { key: 'when', label: 'admin.ai.runs.when' | translate, numeric: true },
          { key: 'ref', label: 'admin.ai.runs.ref' | translate },
          { key: 'purpose', label: 'admin.ai.runs.purpose' | translate },
          { key: 'status', label: 'admin.ai.runs.status' | translate },
          { key: 'iterations', label: 'admin.ai.runs.iterations' | translate, numeric: true },
          { key: 'tools', label: 'admin.ai.runs.tools' | translate },
          { key: 'duration', label: 'admin.ai.runs.duration' | translate, numeric: true },
          { key: 'tokens', label: 'admin.ai.runs.tokens' | translate, numeric: true },
        ]"
        [rows]="rows()"
        [rowKey]="key"
      >
        <ng-template gpCell="ref" let-row>
          <code class="ref">{{ row.ref }}</code>
        </ng-template>
        <ng-template gpCell="status" let-row>
          {{ row.status }}
          @if (row.failure) {
            <span class="failure">{{ row.failure }}</span>
          }
        </ng-template>
      </gp-data-table>
    }
  `,
  styleUrl: './admin-common.scss',
  styles: `
    :host {
      display: grid;
      gap: var(--gp-space-3);
    }

    .head {
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      justify-content: space-between;
      gap: var(--gp-space-2);
    }

    .ref {
      font-family: var(--gp-font-mono);
    }

    .failure {
      display: block;
      color: var(--gp-color-error-text);
      font: var(--gp-text-body-s);
      overflow-wrap: anywhere;
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
  host: { role: 'region', 'aria-labelledby': 'ai-runs-title' },
})
export class AdminAiRuns {
  private readonly api = inject(AdminApi);
  private readonly format = inject(FormatService);
  private readonly translate = inject(TranslateService);

  protected readonly runs = signal<readonly AiRunSummary[]>([]);
  protected readonly loaded = signal(false);
  protected readonly failed = signal(false);
  protected readonly key = (row: RunRow) => row.ref;

  protected readonly rows = computed<RunRow[]>(() =>
    this.runs().map((run) => ({
      ref: run.ref,
      when: `${this.format.date(run.queuedAt, 'short')}, ${this.format.date(run.queuedAt, 'time')}`,
      purpose: this.text(`admin.ai.runs.purposes.${run.purpose}`, run.purpose),
      status: this.text(`admin.ai.runs.states.${run.status}`, run.status),
      failure: [run.errorKey, ...run.toolErrors].filter((code) => !!code).join(', '),
      iterations: this.format.number(run.iterations),
      tools: run.tools.length ? run.tools.join(', ') : '–',
      duration: run.durationMs === null ? '–' : `${this.format.number(run.durationMs / 1000, 1)} s`,
      tokens: this.format.number(run.promptTokens + run.completionTokens),
    })),
  );

  constructor() {
    void this.load();
  }

  protected async load(): Promise<void> {
    try {
      this.runs.set(await this.api.aiRuns());
      this.failed.set(false);
    } catch {
      this.failed.set(true);
    } finally {
      this.loaded.set(true);
    }
  }

  /** Übersetzung, sonst der feste Code des Servers. */
  private text(key: string, fallback: string): string {
    const text = this.translate.instant(key) as string;
    return text === key ? fallback : text;
  }
}
