import {
  ChangeDetectionStrategy,
  Component,
  OnInit,
  computed,
  inject,
  signal,
} from '@angular/core';
import { TranslatePipe } from '@ngx-translate/core';

import {
  type AiUsageKindSum,
  type AiUsageMonth,
  type AiUsageState,
  currentMonth,
  monthDate,
  share,
} from '../../core/coach/ai-usage';
import { AiUsageService } from '../../core/coach/ai-usage.service';
import { FormatService } from '../../core/format/format.service';
import { Card } from '../../shared/ui/card/card';
import { BillingSettings } from './billing-settings';
import { EmptyState } from '../../shared/ui/empty-state/empty-state';
import { Skeleton } from '../../shared/ui/skeleton/skeleton';

/**
 * Einstellungen → KI-Trainer → Verbrauch (#254, ADR 0110, FA-AI-19): Kosten des laufenden Monats beim Anbieter,
 * die letzten sechs Monate und die Aufteilung nach Art. Ohne Verbindung der zuletzt geladene Stand mit Zeitpunkt.
 */
@Component({
  selector: 'gp-ai-usage',
  imports: [BillingSettings, Card, EmptyState, Skeleton, TranslatePipe],
  template: `
    @if (loading()) {
      <gp-skeleton shape="card" height="160px" />
    } @else if (state(); as current) {
      @if (current.stale) {
        <p class="notice" role="status" data-testid="ai-usage-stale">
          {{ 'settings.usage.stale' | translate: { time: time(current.overview.generatedAt) } }}
        </p>
      }
      <section class="group" aria-labelledby="usage-month">
        <h2 id="usage-month" class="group-title">
          {{ 'settings.usage.month' | translate: { month: monthLabel(current.overview.month) } }}
        </h2>
        <gp-card class="summary">
          <p class="amount" data-testid="ai-usage-total">{{ money(month()?.costMicros ?? 0) }}</p>
          <p class="hint">{{ 'settings.usage.providerCost' | translate }}</p>
          <p>{{ 'settings.usage.calls' | translate: { count: month()?.calls ?? 0 } }}</p>
          @if ((month()?.unpricedCalls ?? 0) > 0) {
            <p class="hint" data-testid="ai-usage-unpriced">
              {{ 'settings.usage.unpriced' | translate: { count: month()?.unpricedCalls } }}
            </p>
          }
          @let today = current.overview.today;
          <p class="hint" data-testid="ai-usage-today">
            {{
              (today.quota === null ? 'settings.usage.todayNoQuota' : 'settings.usage.today')
                | translate: { runs: today.runs, quota: today.quota }
            }}
          </p>
        </gp-card>
      </section>

      <section class="group" aria-labelledby="usage-kinds">
        <h2 id="usage-kinds" class="group-title">{{ 'settings.usage.kinds' | translate }}</h2>
        <gp-card>
          @if (kinds().length === 0) {
            <p class="hint">{{ 'settings.usage.noKinds' | translate }}</p>
          } @else {
            <ul class="list" data-testid="ai-usage-kinds">
              @for (kind of kinds(); track kind.kind) {
                <li class="item">
                  <span class="label">{{ 'settings.usage.kind.' + kind.kind | translate }}</span>
                  <span class="value">
                    {{ money(kind.costMicros) }}
                    <span class="hint">{{
                      'settings.usage.share' | translate: { share: percent(kind) }
                    }}</span>
                  </span>
                  <span class="bar" aria-hidden="true"
                    ><span [style.width.%]="percent(kind)"></span
                  ></span>
                </li>
              }
            </ul>
          }
        </gp-card>
      </section>

      <section class="group" aria-labelledby="usage-months">
        <h2 id="usage-months" class="group-title">{{ 'settings.usage.months' | translate }}</h2>
        <gp-card>
          <ul class="list" data-testid="ai-usage-months">
            @for (entry of months(); track entry.month) {
              <li class="item">
                <span class="label">{{ monthLabel(entry.month) }}</span>
                <span class="value">
                  {{ money(entry.costMicros) }}
                  <span class="hint">{{
                    'settings.usage.calls' | translate: { count: entry.calls }
                  }}</span>
                </span>
              </li>
            }
          </ul>
        </gp-card>
      </section>
    } @else {
      <gp-empty-state
        icon="cloud-off"
        [title]="'settings.usage.unavailableTitle' | translate"
        [text]="'settings.usage.unavailable' | translate"
      />
    }
    <gp-billing-settings />
  `,
  styles: `
    :host {
      display: grid;
      gap: var(--gp-space-6);
      max-width: 720px;
    }

    .group {
      display: grid;
      gap: var(--gp-space-3);
    }

    .group-title {
      font: var(--gp-text-label);
      letter-spacing: var(--gp-tracking-label);
      text-transform: uppercase;
      color: var(--gp-color-text-muted);
    }

    .summary {
      display: grid;
      gap: var(--gp-space-2);
    }

    .amount {
      font: var(--gp-text-title-l);
    }

    .hint {
      color: var(--gp-color-text-secondary);
      font: var(--gp-text-body-s);
    }

    .notice {
      color: var(--gp-color-text-secondary);
      font: var(--gp-text-body-s);
    }

    .list {
      display: grid;
      gap: var(--gp-space-3);
      margin: 0;
      padding: 0;
      list-style: none;
    }

    .item {
      display: grid;
      grid-template-columns: 1fr auto;
      gap: var(--gp-space-1) var(--gp-space-3);
      align-items: baseline;
    }

    .value {
      text-align: end;
      font-variant-numeric: tabular-nums;
    }

    .value .hint {
      display: block;
    }

    .bar {
      grid-column: 1 / -1;
      height: 4px;
      border-radius: var(--gp-radius-full);
      background: var(--gp-color-surface-alt);
      overflow: hidden;
    }

    .bar > span {
      display: block;
      height: 100%;
      background: var(--gp-color-ai);
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class AiUsageSettings implements OnInit {
  private readonly usage = inject(AiUsageService);
  private readonly format = inject(FormatService);

  protected readonly loading = signal(true);
  protected readonly state = signal<AiUsageState | null>(null);

  protected readonly month = computed<AiUsageMonth | undefined>(() => {
    const current = this.state();
    return current ? currentMonth(current.overview) : undefined;
  });
  /** Neueste zuerst. */
  protected readonly months = computed(() => [...(this.state()?.overview.months ?? [])].reverse());
  /** Nur Arten mit Aufrufen, teuerste zuerst. */
  protected readonly kinds = computed(() =>
    (this.state()?.overview.kinds ?? [])
      .filter((kind) => kind.calls > 0)
      .sort((a, b) => b.costMicros - a.costMicros),
  );

  ngOnInit(): void {
    this.usage.load().then(
      (state) => {
        this.state.set(state);
        this.loading.set(false);
      },
      () => this.loading.set(false),
    );
  }

  protected money(micros: number): string {
    return this.format.money(micros, this.state()?.overview.currency ?? 'USD');
  }

  protected monthLabel(month: string): string {
    return this.format.date(monthDate(month), 'month');
  }

  protected time(at: string): string {
    return this.format.relative(at);
  }

  protected percent(kind: AiUsageKindSum): number {
    const current = this.state();
    return current ? share(kind, current.overview) : 0;
  }
}
