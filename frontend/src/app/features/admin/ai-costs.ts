import { ChangeDetectionStrategy, Component, computed, inject, signal } from '@angular/core';
import { TranslatePipe } from '@ngx-translate/core';

import { monthDate } from '../../core/coach/ai-usage';
import { FormatService } from '../../core/format/format.service';
import { Button } from '../../shared/ui/button/button';
import { DataTable } from '../../shared/ui/data-table/data-table';
import { AdminApi, AiCostMonth } from './admin-api';

interface CostRow {
  readonly key: string;
  readonly person: string;
  readonly email: string;
  readonly cost: string;
  readonly calls: string;
  readonly tokens: string;
}

/**
 * KI-Kosten je Person für einen Monat (#254, ADR 0110, FA-AI-19): Summe oben, darunter die Personen nach Kosten
 * (teuerste zuerst). Name und E-Mail, weil die Kosten später umgelegt werden (#255); keine Inhalte.
 */
@Component({
  selector: 'gp-admin-ai-costs',
  imports: [Button, DataTable, TranslatePipe],
  template: `
    <div class="head">
      <h3 id="ai-costs-title" class="detail-title">{{ 'admin.ai.costs.title' | translate }}</h3>
      <div class="months">
        <button
          gpButton="secondary"
          type="button"
          data-testid="ai-costs-previous"
          [attr.aria-label]="'admin.ai.costs.previous' | translate"
          (click)="shift(-1)"
        >
          ‹
        </button>
        <span class="month" aria-live="polite" data-testid="ai-costs-month">{{
          monthLabel()
        }}</span>
        <button
          gpButton="secondary"
          type="button"
          data-testid="ai-costs-next"
          [attr.aria-label]="'admin.ai.costs.next' | translate"
          [disabled]="isCurrent()"
          (click)="shift(1)"
        >
          ›
        </button>
      </div>
    </div>
    @if (failed()) {
      <p class="error" role="alert">{{ 'admin.loadFailed' | translate }}</p>
    } @else if (report(); as current) {
      <p class="total" data-testid="ai-costs-total">
        {{ 'admin.ai.costs.total' | translate: { amount: money(current.totalMicros) } }}
      </p>
      @if (current.unpricedCalls > 0) {
        <p class="hint">
          {{ 'admin.ai.costs.unpriced' | translate: { count: current.unpricedCalls } }}
        </p>
      }
      @if (rows().length === 0) {
        <p class="hint">{{ 'admin.ai.costs.empty' | translate }}</p>
      } @else {
        <gp-data-table
          [caption]="'admin.ai.costs.title' | translate"
          [columns]="[
            { key: 'person', label: 'admin.ai.costs.person' | translate },
            { key: 'email', label: 'admin.ai.costs.email' | translate },
            { key: 'cost', label: 'admin.ai.costs.cost' | translate, numeric: true },
            { key: 'calls', label: 'admin.ai.costs.calls' | translate, numeric: true },
            { key: 'tokens', label: 'admin.ai.costs.tokens' | translate, numeric: true },
          ]"
          [rows]="rows()"
          [rowKey]="key"
        />
      }
    }
    <p class="hint">{{ 'admin.ai.costs.note' | translate }}</p>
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

    .months {
      display: flex;
      align-items: center;
      gap: var(--gp-space-2);
    }

    .month {
      min-width: 9em;
      text-align: center;
    }

    .total {
      font: var(--gp-text-title-m);
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
  host: { role: 'region', 'aria-labelledby': 'ai-costs-title' },
})
export class AdminAiCosts {
  private readonly api = inject(AdminApi);
  private readonly format = inject(FormatService);

  private readonly current = localMonth();
  protected readonly month = signal(this.current);
  protected readonly report = signal<AiCostMonth | null>(null);
  protected readonly failed = signal(false);
  protected readonly isCurrent = computed(() => this.month() >= this.current);
  protected readonly monthLabel = computed(() =>
    this.format.date(monthDate(this.month()), 'month'),
  );
  protected readonly key = (row: CostRow) => row.key;

  protected readonly rows = computed<CostRow[]>(() =>
    (this.report()?.people ?? []).map((person, index) => ({
      key: `${index}:${person.email ?? ''}`,
      person: person.displayName ?? '–',
      email: person.email ?? '–',
      cost: this.money(person.costMicros),
      calls: this.format.number(person.calls),
      tokens: this.format.number(
        person.tokens.input +
          person.tokens.cacheWrite +
          person.tokens.cacheRead +
          person.tokens.output,
      ),
    })),
  );

  constructor() {
    void this.load();
  }

  protected shift(months: number): void {
    const [year, month] = this.month().split('-').map(Number);
    this.month.set(monthKey(new Date(Date.UTC(year, month - 1 + months, 15))));
    void this.load();
  }

  protected money(micros: number): string {
    return this.format.money(micros, this.report()?.currency ?? 'USD');
  }

  private async load(): Promise<void> {
    const month = this.month();
    try {
      const report = await this.api.aiUsage(month);
      if (month !== this.month()) return;
      this.report.set(report);
      this.failed.set(false);
    } catch {
      if (month === this.month()) this.failed.set(true);
    }
  }
}

/** Laufender Monat in der Zeitzone des Geräts. */
function localMonth(): string {
  const now = new Date();
  return monthKey(new Date(Date.UTC(now.getFullYear(), now.getMonth(), 15)));
}

/** `YYYY-MM` eines Datums (Monatsmitte in UTC, sonst lokales Datum). */
function monthKey(date: Date): string {
  return `${date.getUTCFullYear()}-${String(date.getUTCMonth() + 1).padStart(2, '0')}`;
}
