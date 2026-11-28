import { ChangeDetectionStrategy, Component, computed, inject, signal } from '@angular/core';
import { HttpErrorResponse } from '@angular/common/http';
import { TranslatePipe, TranslateService } from '@ngx-translate/core';

import { DatePipe } from '../../core/format/format.pipes';
import { Button } from '../../shared/ui/button/button';
import { Card } from '../../shared/ui/card/card';
import { Field, Input } from '../../shared/ui/form/field';
import { Switch } from '../../shared/ui/form/switch';
import { ToastService } from '../../shared/ui/toast/toast.service';
import {
  AdminApi,
  type ProgramRules,
  type ProgramRulesOverview,
  type ProgramThresholds,
} from './admin-api';
import { AdminPage } from './admin-page';

/** Signale der nächtlichen Einzelfallentscheidung (#109), gleiche Liste wie `ProgramRules.SIGNALS`. */
export const PLAN_SIGNALS = [
  'stagnation',
  'exceeded_targets',
  'low_fulfilment',
  'often_skipped',
  'often_replaced',
  'low_adherence',
  'frequent_moves',
  'long_unchanged',
  'low_rating',
] as const;

type RuleField = Exclude<keyof ProgramRules, 'signals' | 'thresholds' | 'nightStart' | 'nightEnd'>;

/** Ein Zahlenfeld mit Grenzen wie auf dem Server (`ProgramRulesService.validate`). */
interface NumberField<K extends string> {
  readonly key: K;
  readonly min: number;
  readonly max: number;
  readonly step?: number;
}

const RULE_FIELDS: readonly NumberField<RuleField>[] = [
  { key: 'manualLimit', min: 1, max: 50 },
  { key: 'validityDays', min: 1, max: 60 },
  { key: 'maxExchangePercent', min: 10, max: 100 },
  { key: 'acceptancePercent', min: 0, max: 100 },
];

/** Schwellen je Signal; ein Signal kann mehrere haben. */
const THRESHOLDS: Readonly<
  Record<(typeof PLAN_SIGNALS)[number], readonly NumberField<keyof ProgramThresholds>[]>
> = {
  stagnation: [{ key: 'stagnatingExercises', min: 1, max: 10 }],
  exceeded_targets: [
    { key: 'exceedingExercises', min: 1, max: 10 },
    { key: 'exceedSessions', min: 1, max: 10 },
    { key: 'exceedReps', min: 1, max: 20 },
  ],
  low_fulfilment: [{ key: 'minFulfilmentPercent', min: 10, max: 100 }],
  often_skipped: [],
  often_replaced: [{ key: 'replacedTimes', min: 1, max: 20 }],
  low_adherence: [
    { key: 'minAdherencePercent', min: 10, max: 100 },
    { key: 'adherenceWeeks', min: 1, max: 12 },
  ],
  frequent_moves: [{ key: 'moves', min: 1, max: 20 }],
  long_unchanged: [{ key: 'unchangedWeeks', min: 2, max: 52 }],
  low_rating: [{ key: 'maxRating', min: 1, max: 5, step: 0.5 }],
};

/**
 * Administration „Planaktualisierung“ (#110, FA-ADM-09, docs/03 A13, Klärung #23 Punkt 7 ohne eigenes Artboard):
 * Signale der nächtlichen Einzelfallentscheidung an oder aus mit ihren Schwellen, Zeitfenster der Nachtläufe,
 * Höchstzahl manueller Anforderungen je Tag, Gültigkeit von Vorschlägen, höchster Anteil auszutauschender Übungen und
 * Schwelle der Akzeptanzquote. Der Server prüft die Grenzen; die Werte gelten ab dem nächsten Nachtlauf bzw. der
 * nächsten Anforderung. Darunter das Änderungsprotokoll (nur Namen der geänderten Werte).
 */
@Component({
  selector: 'gp-admin-plan-update',
  imports: [AdminPage, Button, Card, DatePipe, Field, Input, Switch, TranslatePipe],
  template: `
    <gp-admin-page
      [title]="'admin.planUpdate.title' | translate"
      [description]="'admin.planUpdate.description' | translate"
    >
      <button gpButton="secondary" type="button" gpAdminActions (click)="load()">
        {{ 'admin.refresh' | translate }}
      </button>

      @if (failed()) {
        <p class="error" role="alert">{{ 'admin.loadFailed' | translate }}</p>
      }

      @if (draft(); as rules) {
        <form class="form" novalidate (submit)="$event.preventDefault(); save()">
          <gp-card class="group">
            <h3 class="detail-title">{{ 'admin.planUpdate.window.title' | translate }}</h3>
            <p class="hint">{{ 'admin.planUpdate.window.hint' | translate }}</p>
            <div class="row">
              <gp-field
                [label]="'admin.planUpdate.window.start' | translate"
                [error]="errorFor('nightStart')"
              >
                <input
                  gpInput
                  type="time"
                  data-testid="plan-update-night-start"
                  [value]="rules.nightStart"
                  (change)="setTime('nightStart', $any($event.target).value)"
                />
              </gp-field>
              <gp-field
                [label]="'admin.planUpdate.window.end' | translate"
                [error]="errorFor('nightEnd')"
              >
                <input
                  gpInput
                  type="time"
                  data-testid="plan-update-night-end"
                  [value]="rules.nightEnd"
                  (change)="setTime('nightEnd', $any($event.target).value)"
                />
              </gp-field>
            </div>
          </gp-card>

          <gp-card class="group">
            <h3 class="detail-title">{{ 'admin.planUpdate.limits.title' | translate }}</h3>
            @for (field of ruleFields; track field.key) {
              <gp-field
                [label]="'admin.planUpdate.field.' + field.key | translate"
                [hint]="rangeHint(field, defaultsOf(field.key))"
                [error]="errorFor(field.key)"
              >
                <input
                  gpInput
                  type="number"
                  inputmode="numeric"
                  [attr.data-testid]="'plan-update-' + field.key"
                  [min]="field.min"
                  [max]="field.max"
                  [value]="rules[field.key]"
                  (input)="setRule(field.key, $any($event.target).value)"
                />
              </gp-field>
            }
          </gp-card>

          <gp-card class="group">
            <h3 class="detail-title">{{ 'admin.planUpdate.signals.title' | translate }}</h3>
            <p class="hint">{{ 'admin.planUpdate.signals.hint' | translate }}</p>
            @for (signal of signals; track signal) {
              <div class="signal" [attr.data-testid]="'plan-update-signal-' + signal">
                <gp-switch
                  [label]="'program.update.signal.' + signal | translate"
                  [value]="rules.signals[signal] !== false"
                  (valueChange)="setSignal(signal, $event)"
                />
                @for (field of thresholdsOf(signal); track field.key) {
                  <gp-field
                    [label]="'admin.planUpdate.threshold.' + field.key | translate"
                    [hint]="rangeHint(field, defaultThreshold(field.key))"
                    [error]="errorFor('thresholds.' + field.key)"
                  >
                    <input
                      gpInput
                      type="number"
                      inputmode="decimal"
                      [attr.data-testid]="'plan-update-' + field.key"
                      [min]="field.min"
                      [max]="field.max"
                      [step]="field.step ?? 1"
                      [disabled]="rules.signals[signal] === false"
                      [value]="rules.thresholds[field.key]"
                      (input)="setThreshold(field.key, $any($event.target).value)"
                    />
                  </gp-field>
                }
              </div>
            }
          </gp-card>

          <div class="actions">
            <button
              gpButton="primary"
              type="submit"
              data-testid="plan-update-save"
              [disabled]="busy() || !dirty()"
            >
              {{ 'admin.planUpdate.save' | translate }}
            </button>
            <button
              gpButton="secondary"
              type="button"
              [disabled]="busy() || !dirty()"
              (click)="reset()"
            >
              {{ 'admin.planUpdate.discard' | translate }}
            </button>
          </div>
        </form>

        <section class="log" aria-labelledby="plan-update-log-title">
          <h3 id="plan-update-log-title" class="detail-title">
            {{ 'admin.planUpdate.log.title' | translate }}
          </h3>
          @if ((overview()?.history ?? []).length === 0) {
            <p class="hint">{{ 'admin.planUpdate.log.empty' | translate }}</p>
          } @else {
            <ul class="entries" data-testid="plan-update-log">
              @for (entry of overview()?.history ?? []; track entry.id) {
                <li>
                  <span class="when">{{ entry.at | gpDate: 'time' }}</span>
                  <span class="what">{{ changedText(entry.detail) }}</span>
                </li>
              }
            </ul>
          }
        </section>
      }
    </gp-admin-page>
  `,
  styleUrl: './admin-common.scss',
  styles: `
    .form,
    .group,
    .signal,
    .actions {
      display: grid;
      gap: var(--gp-space-3);
    }

    .form {
      max-width: 640px;
    }

    .row {
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(10rem, 1fr));
      gap: var(--gp-space-3);
    }

    .signal + .signal {
      border-top: 1px solid var(--gp-color-outline);
      padding-top: var(--gp-space-3);
    }

    .log {
      display: grid;
      gap: var(--gp-space-2);
      margin-top: var(--gp-space-6);
    }

    .entries {
      display: grid;
      gap: var(--gp-space-2);
      list-style: none;
      margin: 0;
      padding: 0;
    }

    .entries li {
      display: grid;
      gap: var(--gp-space-1);
    }

    .when {
      color: var(--gp-color-text-muted);
      font: var(--gp-text-body-s);
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class AdminPlanUpdate {
  private readonly api = inject(AdminApi);
  private readonly translate = inject(TranslateService);
  private readonly toast = inject(ToastService);

  protected readonly signals = PLAN_SIGNALS;
  protected readonly ruleFields = RULE_FIELDS;

  protected readonly overview = signal<ProgramRulesOverview | null>(null);
  protected readonly draft = signal<ProgramRules | null>(null);
  protected readonly failed = signal(false);
  protected readonly busy = signal(false);
  /** Feld, das der Server abgelehnt hat (`thresholds.…` für Schwellen). */
  protected readonly invalidField = signal<string | null>(null);

  protected readonly dirty = computed(() => {
    const draft = this.draft();
    const saved = this.overview()?.rules;
    return !!draft && !!saved && JSON.stringify(draft) !== JSON.stringify(saved);
  });

  constructor() {
    void this.load();
  }

  protected async load(): Promise<void> {
    try {
      this.apply(await this.api.programRules());
      this.failed.set(false);
    } catch {
      this.failed.set(true);
    }
  }

  protected reset(): void {
    this.draft.set(this.overview()?.rules ?? null);
    this.invalidField.set(null);
  }

  protected async save(): Promise<void> {
    const draft = this.draft();
    const overview = this.overview();
    if (!draft || !overview || this.busy()) return;
    this.busy.set(true);
    this.invalidField.set(null);
    try {
      this.apply(await this.api.changeProgramRules(overview.version, draft));
      this.toast.show(this.t('admin.planUpdate.saved'));
    } catch (error) {
      const problem =
        error instanceof HttpErrorResponse ? ((error.error ?? {}) as Record<string, unknown>) : {};
      if (typeof problem['field'] === 'string') {
        this.invalidField.set(problem['field']);
      } else if (error instanceof HttpErrorResponse && error.status === 409) {
        this.toast.show(this.t('admin.planUpdate.conflict'));
        await this.load();
      } else {
        this.toast.show(this.t('admin.planUpdate.saveFailed'));
      }
    } finally {
      this.busy.set(false);
    }
  }

  protected setTime(key: 'nightStart' | 'nightEnd', value: string): void {
    this.update((rules) => ({ ...rules, [key]: value }));
  }

  protected setRule(key: RuleField, value: string): void {
    this.update((rules) => ({ ...rules, [key]: Number(value) }));
  }

  protected setSignal(signal: string, on: boolean): void {
    this.update((rules) => ({ ...rules, signals: { ...rules.signals, [signal]: on } }));
  }

  protected setThreshold(key: keyof ProgramThresholds, value: string): void {
    this.update((rules) => ({
      ...rules,
      thresholds: { ...rules.thresholds, [key]: Number(value) },
    }));
  }

  protected thresholdsOf(signal: (typeof PLAN_SIGNALS)[number]) {
    return THRESHOLDS[signal];
  }

  protected defaultsOf(key: RuleField): number | null {
    return this.overview()?.defaults[key] ?? null;
  }

  protected defaultThreshold(key: keyof ProgramThresholds): number | null {
    return this.overview()?.defaults.thresholds[key] ?? null;
  }

  protected rangeHint(field: NumberField<string>, standard: number | null): string {
    return this.t('admin.planUpdate.range', {
      min: field.min,
      max: field.max,
      standard: standard ?? '–',
    });
  }

  protected errorFor(field: string): string | null {
    return this.invalidField() === field ? this.t('admin.planUpdate.invalid') : null;
  }

  /** Protokolleintrag: Namen der geänderten Werte übersetzt. */
  protected changedText(detail: string | null): string {
    const names = (detail ?? '')
      .split(',')
      .filter(Boolean)
      .map((name) => {
        if (name.startsWith('signals.'))
          return this.t('program.update.signal.' + name.slice('signals.'.length));
        if (name.startsWith('thresholds.'))
          return this.t('admin.planUpdate.threshold.' + name.slice('thresholds.'.length));
        if (name === 'nightStart' || name === 'nightEnd')
          return this.t('admin.planUpdate.window.' + (name === 'nightStart' ? 'start' : 'end'));
        return this.t('admin.planUpdate.field.' + name);
      });
    return this.t('admin.planUpdate.log.changed', { fields: names.join(', ') });
  }

  private update(change: (rules: ProgramRules) => ProgramRules): void {
    const draft = this.draft();
    if (draft) this.draft.set(change(draft));
  }

  private apply(overview: ProgramRulesOverview): void {
    const normalized = {
      ...overview,
      rules: normalize(overview.rules),
      defaults: normalize(overview.defaults),
    };
    this.overview.set(normalized);
    this.draft.set(normalized.rules);
  }

  private t(key: string, params?: Record<string, unknown>): string {
    return this.translate.instant(key, params) as string;
  }
}

/** Zeiten als `HH:mm` (der Server schreibt `01:00` oder `01:00:00`). */
function normalize(rules: ProgramRules): ProgramRules {
  return {
    ...rules,
    nightStart: rules.nightStart.slice(0, 5),
    nightEnd: rules.nightEnd.slice(0, 5),
  };
}
