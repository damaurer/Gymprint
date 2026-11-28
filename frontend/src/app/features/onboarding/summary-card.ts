import { ChangeDetectionStrategy, Component, computed, inject, input, output } from '@angular/core';
import { TranslatePipe, TranslateService } from '@ngx-translate/core';

import {
  type Onboarding,
  type OnboardingFieldName,
  SUMMARY_GROUPS,
  fieldText,
  isKnown,
} from '../../core/onboarding/onboarding';
import { Button } from '../../shared/ui/button/button';
import { Card } from '../../shared/ui/card/card';

interface SummaryRow {
  readonly field: OnboardingFieldName;
  readonly text: string;
  readonly assumed: boolean;
}

/**
 * Screen `ErstgespraechZusammenfassung` (#112, FA-ONB-08): Karte mit den Gruppen Ziel, Verfügbarkeit, Gym,
 * Einschränkungen, Vorlieben und Notizen; Vermutungen als „Annahme“, „Ändern“ je Zeile und „Stimmt so, Plan
 * erstellen“. Leere optionale Gruppen entfallen, Pflichtangaben stehen immer da.
 */
@Component({
  selector: 'gp-onboarding-summary',
  imports: [Button, Card, TranslatePipe],
  template: `
    <gp-card class="card" data-testid="onboarding-summary">
      <h3 class="title">{{ 'onboarding.summary.title' | translate }}</h3>
      @for (group of groups(); track group.key) {
        <section class="group" [attr.aria-labelledby]="'onboarding-summary-' + group.key">
          <h4 class="label" [id]="'onboarding-summary-' + group.key">
            {{ 'onboarding.summary.group.' + group.key | translate }}
          </h4>
          <ul class="rows" role="list">
            @for (row of group.rows; track row.field) {
              <li class="row" [attr.data-field]="row.field">
                <span class="name">{{ 'onboarding.field.' + row.field | translate }}</span>
                <span class="value">
                  {{ row.text }}
                  @if (row.assumed) {
                    <span class="assumed">{{ 'onboarding.summary.assumed' | translate }}</span>
                  }
                </span>
                <button
                  gpButton="text"
                  type="button"
                  [disabled]="disabled()"
                  [attr.aria-label]="
                    'onboarding.summary.changeField'
                      | translate: { field: ('onboarding.field.' + row.field | translate) }
                  "
                  (click)="edit.emit(row.field)"
                >
                  {{ 'onboarding.summary.change' | translate }}
                </button>
              </li>
            }
          </ul>
        </section>
      }
      <button
        gpButton
        type="button"
        class="confirm"
        data-testid="onboarding-confirm"
        [disabled]="disabled()"
        (click)="confirm.emit()"
      >
        {{ 'onboarding.summary.confirm' | translate }}
      </button>
    </gp-card>
  `,
  styles: `
    .card {
      display: grid;
      gap: var(--gp-space-4);
    }
    .title {
      margin: 0;
      font: var(--gp-text-title-m);
      color: var(--gp-color-text-strong);
    }
    .group {
      display: grid;
      gap: var(--gp-space-2);
    }
    .label {
      margin: 0;
      font: var(--gp-text-label);
      letter-spacing: var(--gp-tracking-label);
      text-transform: uppercase;
      color: var(--gp-color-text-muted);
    }
    .rows {
      display: grid;
      gap: var(--gp-space-2);
    }
    .row {
      display: grid;
      grid-template-columns: minmax(7rem, 1fr) 2fr auto;
      align-items: center;
      gap: var(--gp-space-2);
    }
    .name {
      color: var(--gp-color-text-secondary);
    }
    .value {
      overflow-wrap: anywhere;
    }
    .assumed {
      display: inline-block;
      margin-inline-start: var(--gp-space-2);
      padding: 0 var(--gp-space-2);
      border-radius: var(--gp-radius-full);
      background: var(--gp-color-notice-tint);
      color: var(--gp-color-notice-text);
      font: var(--gp-text-body-s);
    }
    .confirm {
      justify-self: start;
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class OnboardingSummary {
  readonly onboarding = input.required<Onboarding>();
  readonly disabled = input(false);
  readonly edit = output<OnboardingFieldName>();
  readonly confirm = output<void>();

  private readonly translate = inject(TranslateService);

  protected readonly groups = computed(() => {
    const onboarding = this.onboarding();
    const t = (key: string, params?: Record<string, unknown>) =>
      this.translate.instant(key, params) as string;
    return SUMMARY_GROUPS.map((group) => ({
      key: group.key,
      rows: group.fields
        .map((name) => onboarding.fields.find((entry) => entry.field === name))
        .filter((entry) => !!entry && (entry.required || isKnown(entry)))
        .map((entry): SummaryRow => ({
          field: entry!.field,
          text: isKnown(entry!)
            ? fieldText(entry!.field, entry!.value, t)
            : t('onboarding.value.missing'),
          assumed: entry!.status === 'assumed' || onboarding.assumptions.includes(entry!.field),
        })),
    })).filter((group) => group.rows.length > 0);
  });
}
