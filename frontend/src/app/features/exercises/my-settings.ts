import { ChangeDetectionStrategy, Component, computed, inject, input } from '@angular/core';
import { TranslatePipe, TranslateService } from '@ngx-translate/core';

import {
  equipmentText,
  hasSetting,
  type EquipmentEntry,
  type SettingParams,
} from '../../core/exercises/exercise-settings';
import { ExerciseSettingsService } from '../../core/exercises/exercise-settings.service';
import { FormatService } from '../../core/format/format.service';
import { TRACKING_SPECS, isTrackingType, type TrackingType } from '../../core/plans/set-fields';
import { Button } from '../../shared/ui/button/button';
import { ConfirmService } from '../../shared/ui/confirm/confirm';
import { NumberInput } from '../../shared/ui/number-input/number-input';
import { SheetService } from '../../shared/ui/sheet/sheet.service';
import { ToastService } from '../../shared/ui/toast/toast.service';
import {
  TrackingTypeSheet,
  type TrackingTypeChoice,
  type TrackingTypeSheetData,
} from '../plans/tracking-type-sheet';
import { EquipmentSheet, type EquipmentSheetData } from './equipment-sheet';

/** Die Übung, zu der die Einstellungen gehören. */
export interface MySettingsExercise {
  readonly id: string;
  readonly name: string;
  readonly defaultTrackingType?: string;
  readonly trackingTypes?: readonly string[];
}

/** Werte einer Planübung, die „Werte aus diesem Plan übernehmen“ speichert (Konfigurator). */
export interface PlanSettingValues {
  readonly trackingType: TrackingType;
  readonly params?: SettingParams;
  readonly setCount: number;
  readonly restSeconds?: number;
}

const DEFAULT_SET_COUNT = 3;
const DEFAULT_REST = 90;

/**
 * Abschnitt „Meine Einstellungen“ (#71, FA-SET-EX-04) im Konfigurator und in der Übungsdetailansicht: Erfassungsart
 * und ihre Parameter, Satzanzahl, Pause und Geräteeinstellungen ansehen, ändern und zurücksetzen. Änderungen gelten
 * sofort und offline (`ExerciseSettingsService`, Herkunft „Konfigurator“).
 */
@Component({
  selector: 'gp-my-settings',
  imports: [Button, NumberInput, TranslatePipe],
  template: `
    <section class="section" aria-labelledby="my-settings-title" data-testid="my-settings">
      <h3 id="my-settings-title" class="label">{{ 'exercises.mySettings.title' | translate }}</h3>
      <p class="hint">
        {{ (stored() ? 'exercises.mySettings.lead' : 'exercises.mySettings.empty') | translate }}
      </p>
      <dl class="facts">
        <div class="fact">
          <dt>{{ 'exercises.mySettings.type' | translate }}</dt>
          <dd data-testid="my-settings-type">
            @if (setting()?.trackingType; as type) {
              {{ 'exercises.value.trackingType.' + type | translate }}
              @if (setting()?.params?.unilateral) {
                · {{ 'exercises.mySettings.perSide' | translate }}
              }
            } @else {
              {{ 'exercises.mySettings.typeDefault' | translate }}
            }
            <button gpButton="text" type="button" aria-haspopup="dialog" (click)="chooseType()">
              {{ 'exercises.mySettings.changeType' | translate }}
            </button>
          </dd>
        </div>
        @if (intervalText(); as text) {
          <div class="fact">
            <dt>{{ 'exercises.mySettings.interval' | translate }}</dt>
            <dd class="gp-num" data-testid="my-settings-interval">{{ text }}</dd>
          </div>
        }
        @if (setting()?.params?.restIntensity; as intensity) {
          <div class="fact">
            <dt>{{ 'exercises.mySettings.restIntensity' | translate }}</dt>
            <dd class="gp-num">{{ format.number(intensity) }}</dd>
          </div>
        }
        @if (setting()?.params?.timerMode; as mode) {
          <div class="fact">
            <dt>{{ 'exercises.mySettings.timerMode' | translate }}</dt>
            <dd>{{ 'exercises.mySettings.timer.' + mode | translate }}</dd>
          </div>
        }
        <div class="fact">
          <dt>{{ 'exercises.mySettings.equipment' | translate }}</dt>
          <dd data-testid="my-settings-equipment">
            {{ equipmentLine() || ('exercises.mySettings.equipmentNone' | translate) }}
            <button
              gpButton="text"
              type="button"
              aria-haspopup="dialog"
              data-testid="my-settings-edit-equipment"
              (click)="editEquipment()"
            >
              {{ 'exercises.mySettings.editEquipment' | translate }}
            </button>
          </dd>
        </div>
      </dl>
      <div class="numbers">
        <gp-number-input
          compact
          data-testid="my-settings-sets"
          [label]="'exercises.mySettings.setCount' | translate"
          [unit]="''"
          [min]="1"
          [max]="30"
          [value]="setting()?.setCount ?? defaultSets"
          (valueChange)="saveNumber('setCount', $event)"
        />
        <gp-number-input
          compact
          data-testid="my-settings-rest"
          format="duration"
          [label]="'exercises.mySettings.restSeconds' | translate"
          [unit]="''"
          [step]="15"
          [min]="0"
          [max]="3600"
          [value]="setting()?.restSeconds ?? defaultRest"
          (valueChange)="saveNumber('restSeconds', $event)"
        />
      </div>
      @if (changedText(); as text) {
        <p class="hint" data-testid="my-settings-changed">{{ text }}</p>
      }
      <div class="actions">
        @if (planValues(); as values) {
          <button
            gpButton="secondary"
            type="button"
            data-testid="my-settings-from-plan"
            (click)="fromPlan(values)"
          >
            {{ 'exercises.mySettings.fromPlan' | translate }}
          </button>
        }
        @if (stored()) {
          <button gpButton="text" type="button" data-testid="my-settings-reset" (click)="reset()">
            {{ 'exercises.mySettings.reset' | translate }}
          </button>
        }
      </div>
    </section>
  `,
  styles: `
    .section {
      display: grid;
      gap: var(--gp-space-3);
    }

    .label {
      color: var(--gp-color-text-secondary);
      font: var(--gp-text-label);
      letter-spacing: var(--gp-tracking-label);
      text-transform: uppercase;
    }

    .hint {
      color: var(--gp-color-text-muted);
      font: var(--gp-text-body-s);
    }

    .facts {
      display: grid;
      gap: var(--gp-space-2);
      margin: 0;
    }

    .fact {
      display: grid;
      gap: 2px;
    }

    dt {
      color: var(--gp-color-text-secondary);
      font: var(--gp-text-body-s);
    }

    dd {
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      gap: var(--gp-space-2);
      margin: 0;
    }

    .numbers,
    .actions {
      display: flex;
      flex-wrap: wrap;
      gap: var(--gp-space-3);
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class MySettings {
  private readonly service = inject(ExerciseSettingsService);
  private readonly sheets = inject(SheetService);
  private readonly confirm = inject(ConfirmService);
  private readonly toasts = inject(ToastService);
  private readonly translate = inject(TranslateService);
  protected readonly format = inject(FormatService);

  readonly exercise = input.required<MySettingsExercise>();
  /** Im Konfigurator: die Werte der Planübung für „Werte aus diesem Plan übernehmen“. */
  readonly planValues = input<PlanSettingValues | null>(null);

  protected readonly defaultSets = DEFAULT_SET_COUNT;
  protected readonly defaultRest = DEFAULT_REST;

  protected readonly setting = computed(() => this.service.settings().get(this.exercise().id));
  protected readonly entries = computed<readonly EquipmentEntry[]>(
    () => this.service.equipment().get(this.exercise().id)?.entries ?? [],
  );
  protected readonly stored = computed(
    () => hasSetting(this.setting()) || this.entries().length > 0,
  );
  protected readonly equipmentLine = computed(() => equipmentText(this.entries()));

  protected readonly intervalText = computed(() => {
    const params = this.setting()?.params;
    if (this.setting()?.trackingType !== 'interval' || !params) return null;
    if (params.intervalWork === undefined && params.intervalRest === undefined) return null;
    return this.translate.instant('exercises.mySettings.intervalValue', {
      work: this.format.clock(params.intervalWork ?? 0),
      rest: this.format.clock(params.intervalRest ?? 0),
      rounds: params.intervalRounds ?? '–',
    }) as string;
  });

  protected readonly changedText = computed(() => {
    const setting = this.setting();
    const changedAt =
      setting?.changedAt ?? this.service.equipment().get(this.exercise().id)?.changedAt;
    if (!changedAt || !this.stored()) return null;
    return this.translate.instant('exercises.mySettings.changed', {
      date: this.format.date(changedAt),
      source: this.translate.instant(
        `exercises.mySettings.source.${setting?.source ?? 'configurator'}`,
      ),
    }) as string;
  });

  protected async chooseType(): Promise<void> {
    const exercise = this.exercise();
    const current: TrackingType =
      this.setting()?.trackingType ??
      (isTrackingType(exercise.defaultTrackingType) ? exercise.defaultTrackingType : 'reps_weight');
    const types = [
      ...new Set(
        [exercise.defaultTrackingType, ...(exercise.trackingTypes ?? []), current].filter(
          (type): type is TrackingType => isTrackingType(type),
        ),
      ),
    ];
    const choice = await this.sheets.open<TrackingTypeChoice, TrackingTypeSheetData>(
      TrackingTypeSheet,
      {
        label: this.t('plans.config.typeSheet.title'),
        data: {
          name: exercise.name,
          types,
          current,
          unilateral: this.setting()?.params?.unilateral ?? false,
          note: 'exercises.mySettings.lead',
        },
      },
    ).result;
    if (!choice) return;
    const same = this.setting()?.trackingType === choice.type;
    const params: Record<string, unknown> = same ? { ...this.setting()?.params } : {};
    if (TRACKING_SPECS[choice.type].sides) params['unilateral'] = choice.unilateral;
    else delete params['unilateral'];
    await this.service.save(
      exercise.id,
      {
        trackingType: choice.type,
        params: Object.keys(params).length > 0 ? (params as SettingParams) : null,
      },
      'configurator',
    );
    this.toasts.show(this.t('exercises.mySettings.saved'));
  }

  protected async saveNumber(field: 'setCount' | 'restSeconds', value: number): Promise<void> {
    await this.service.save(this.exercise().id, { [field]: value }, 'configurator');
  }

  protected async editEquipment(): Promise<void> {
    const entries = await this.sheets.open<EquipmentEntry[], EquipmentSheetData>(EquipmentSheet, {
      label: this.t('exercises.equipment.title'),
      data: { name: this.exercise().name, entries: this.entries() },
    }).result;
    if (!entries) return;
    await this.service.saveEquipment(this.exercise().id, entries);
    this.toasts.show(this.t('exercises.mySettings.saved'));
  }

  protected async fromPlan(values: PlanSettingValues): Promise<void> {
    await this.service.save(
      this.exercise().id,
      {
        trackingType: values.trackingType,
        params: values.params && Object.keys(values.params).length > 0 ? values.params : null,
        setCount: values.setCount,
        restSeconds: values.restSeconds ?? null,
      },
      'configurator',
    );
    this.toasts.show(this.t('exercises.mySettings.fromPlanDone'));
  }

  protected async reset(): Promise<void> {
    const confirmed = await this.confirm.confirm({
      title: this.t('exercises.mySettings.resetTitle'),
      message: this.t('exercises.mySettings.resetMessage', { name: this.exercise().name }),
      confirmLabel: this.t('exercises.mySettings.reset'),
      danger: true,
    });
    if (!confirmed) return;
    await this.service.reset(this.exercise().id);
    this.toasts.show(this.t('exercises.mySettings.resetDone'));
  }

  private t(key: string, params?: Record<string, unknown>): string {
    return this.translate.instant(key, params) as string;
  }
}
