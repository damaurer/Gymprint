import {
  ChangeDetectionStrategy,
  Component,
  computed,
  inject,
  input,
  output,
  signal,
} from '@angular/core';
import { TranslatePipe, TranslateService } from '@ngx-translate/core';

import { FormatService } from '../../core/format/format.service';
import type { SetSide, SetTemplate } from '../../core/plans/plan';
import { REST_INTENSITY_PARAM, TRACKING_SPECS } from '../../core/plans/set-fields';
import type { SetTimer, TimerMode } from '../../core/workout/set-timer';
import {
  type ActiveSet as ActiveSetState,
  LOG_ONLY_FIELDS,
  type SetMark,
  type ValueField,
  type WorkoutExercise,
  intervalPlanOf,
  timerModeOf,
  valueFields,
} from '../../core/workout/workout';
import { Icon } from '../../shared/icon/icon';
import { Chip } from '../../shared/ui/chip/chip';
import { NumberInput } from '../../shared/ui/number-input/number-input';
import { SetExtras, SetTypeToggle } from './set-extras';
import { EnduranceTimer, HoldTimer, IntervalTimer, type PhaseIntensityChange } from './set-timers';
import { SetText } from './set-text';
import { ValueInputs } from './value-inputs';

/** Änderung eines Werts des aktiven Satzes; Gewicht immer in kg. */
export interface ValueChange {
  readonly field: ValueField;
  readonly value: number;
}

/** Schnellchips für typische Abweichungen (FA-LOG-02). */
const QUICK_REPS = [-2, -1, 1] as const;

const SIDES: readonly SetSide[] = ['left', 'right'];

/**
 * Der aktive Satz (Artboards `Training` und `TrainingEinseitig`, docs/04 §5.7): Satzart als Chip zum Umschalten, Ziel
 * klein darüber, die Werte als sehr große Zahlen mit Plus und Minus (`gp-number-input` im Trainingsmaß), darunter
 * Schnellchips für Wiederholungen und, falls eingeschaltet, Anstrengung und Notiz. Die Eingabe richtet sich nach der
 * Erfassungsart: Körpergewicht zeigt die Wiederholungen groß und das Zusatzgewicht eingeklappt, Unterstützung das
 * Unterstützungsgewicht; einseitig stehen „Links“ und „Rechts“ nebeneinander, die aktive Seite ist hervorgehoben und
 * wird darunter bearbeitet (FA-TYPE-07). Halten, Intervall und Ausdauer (#69) zeigen ihren Timer: vor dem Start die
 * Werte (Zielzeit bzw. Arbeitszeit und Runden), danach die laufende Zeit groß; Ausdauer erfasst zusätzlich Steigung,
 * Kalorien und Herzfrequenz. Den Ablauf (Start, Satz abschließen, Pause) steuert das Training.
 */
@Component({
  selector: 'gp-active-set',
  imports: [
    Chip,
    EnduranceTimer,
    HoldTimer,
    Icon,
    IntervalTimer,
    NumberInput,
    SetExtras,
    SetTypeToggle,
    TranslatePipe,
  ],
  template: `
    <gp-set-type-toggle [setType]="active().setType" (typeChange)="mark({ setType: $event })" />
    <p class="target">
      @if (target(); as target) {
        {{ 'workout.set.target' | translate: { values: describe(target) } }}
      } @else {
        {{ 'workout.set.noTarget' | translate }}
      }
    </p>
    @if (active().side; as current) {
      <div class="sides" data-testid="sides">
        @for (side of sides; track side) {
          <div
            class="side"
            [attr.data-side]="side"
            [class.active]="side === current"
            [class.gp-glow]="side === current"
            [attr.aria-current]="side === current ? 'step' : null"
          >
            <span class="side-name">{{ 'workout.side.' + side | translate }}</span>
            <span class="side-values gp-num">{{ sideText(side) }}</span>
            <span class="side-state">
              @if (side === current) {
                {{ 'workout.side.active' | translate }}
              } @else if (active().partner?.done) {
                <gp-icon name="check" />
                {{ 'workout.set.done' | translate }}
              } @else {
                {{ 'workout.set.open' | translate }}
              }
            </span>
          </div>
        }
      </div>
    }
    @switch (exercise().trackingType) {
      @case ('hold_time') {
        <gp-hold-timer
          [timer]="timer()"
          [now]="now()"
          [mode]="mode()"
          [previous]="previous()?.durationSeconds"
          (modeChange)="modeChange.emit($event)"
        />
      }
      @case ('interval') {
        @if (timer(); as timer) {
          <gp-interval-timer
            [timer]="timer"
            [now]="now()"
            [workIntensity]="active().values.intensityValue"
            [restIntensity]="restIntensity()"
            [unit]="inputs.unit('intensityValue', target()?.intensityUnit)"
            (intensityChange)="intensityChange.emit($event)"
          />
        } @else {
          <p class="plan gp-num" data-testid="interval-plan">
            {{
              'workout.timer.intervalPlan'
                | translate
                  : {
                      work: format.clock(intervalPlan().workSeconds),
                      rest: format.clock(intervalPlan().restSeconds),
                      rounds: intervalPlan().rounds,
                    }
            }}
          </p>
          <gp-number-input
            training
            data-field="intervalRest"
            [label]="'workout.field.intervalRest' | translate"
            [unit]="inputs.unit('durationSeconds', undefined)"
            format="duration"
            [step]="5"
            [min]="0"
            [max]="3600"
            [value]="intervalPlan().restSeconds"
            (valueChange)="restChange.emit($event)"
          />
        }
      }
      @case ('endurance') {
        @if (timer(); as timer) {
          <gp-endurance-timer [timer]="timer" [now]="now()" />
        }
      }
    }
    @for (field of fields(); track field) {
      @if (field === 'weightKg' && collapsed()) {
        <button
          gpChip
          type="button"
          class="add-weight"
          data-testid="add-weight"
          (click)="expanded.set(true)"
        >
          {{ 'workout.set.addWeight' | translate }}
        </button>
      } @else {
        <gp-number-input
          training
          [attr.data-field]="field"
          [label]="label(field) | translate"
          [unit]="inputs.unit(field, target()?.intensityUnit)"
          [format]="field === 'durationSeconds' ? 'duration' : 'number'"
          [step]="inputs.step(field, exercise())"
          [min]="inputs.min(field)"
          [max]="inputs.max(field)"
          [value]="inputs.shown(active().values, field)"
          (valueChange)="change(field, inputs.stored(field, $event))"
        />
        @if (field === 'weightKg' && stepHint(); as hint) {
          <!-- Schritte vom Gerät im Gym (#86, FA-LOG-02) -->
          <p class="step-hint" data-testid="weight-step">{{ hint }}</p>
        }
      }
    }
    @if (logOnly().length > 0) {
      <div class="log-only">
        @for (field of logOnly(); track field) {
          <gp-number-input
            compact
            [attr.data-field]="field"
            [label]="label(field) | translate"
            [unit]="inputs.unit(field, undefined)"
            [step]="inputs.step(field, exercise())"
            [min]="inputs.min(field)"
            [max]="inputs.max(field)"
            [value]="inputs.shown(active().values, field)"
            (valueChange)="change(field, inputs.stored(field, $event))"
          />
        }
      </div>
    }
    @if (fields().includes('reps')) {
      <div class="chips" role="group" [attr.aria-label]="'workout.set.quick' | translate">
        @for (delta of quick; track delta) {
          <button
            gpChip
            type="button"
            [attr.data-quick]="delta"
            [disabled]="(active().values.reps ?? 0) + delta < 1"
            (click)="change('reps', (active().values.reps ?? 0) + delta)"
          >
            {{ 'workout.set.quickReps' | translate: { delta: signed(delta) } }}
          </button>
        }
      </div>
    }
    <gp-set-extras
      [showEffort]="showEffort()"
      [showNote]="showNote()"
      [effort]="active().effort"
      [note]="active().note"
      (markChange)="mark($event)"
    />
  `,
  styles: `
    :host {
      display: grid;
      gap: var(--gp-space-3);
      padding: var(--gp-space-3);
      border-radius: var(--gp-radius-l);
      background: var(--gp-color-action-tint);
    }

    .target {
      margin: 0;
      color: var(--gp-color-text-secondary);
      font: var(--gp-text-label);
      letter-spacing: var(--gp-tracking-label);
      text-align: center;
      text-transform: uppercase;
    }

    .sides {
      display: grid;
      grid-template-columns: 1fr 1fr;
      gap: var(--gp-space-2);
    }

    .side {
      display: grid;
      gap: 2px;
      justify-items: center;
      padding: var(--gp-space-2) var(--gp-space-3);
      border: 1px solid var(--gp-color-outline);
      border-radius: var(--gp-radius-m);
      background: var(--gp-color-surface);
      text-align: center;
    }

    .side.active {
      border-color: var(--gp-color-action);
    }

    .side-name {
      font: var(--gp-text-label);
      letter-spacing: var(--gp-tracking-label);
      text-transform: uppercase;
    }

    .side-values {
      font: var(--gp-text-title-m);
    }

    .side-state {
      display: inline-flex;
      align-items: center;
      gap: var(--gp-space-1);
      color: var(--gp-color-text-secondary);
      font: var(--gp-text-body-s);
    }

    .step-hint {
      margin: 0;
      color: var(--gp-color-text-secondary);
      font: var(--gp-text-body-s);
    }

    .add-weight {
      justify-self: center;
    }

    .plan {
      margin: 0;
      font: var(--gp-text-title-m);
      text-align: center;
    }

    .log-only {
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(96px, 1fr));
      gap: var(--gp-space-2);
    }

    .chips {
      display: flex;
      flex-wrap: wrap;
      justify-content: center;
      gap: var(--gp-space-2);
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class ActiveSet {
  private readonly text = inject(SetText);
  protected readonly inputs = inject(ValueInputs);
  protected readonly format = inject(FormatService);
  private readonly translate = inject(TranslateService);

  /** „2,5-kg-Schritte · Kabelturm“, wenn der Schritt vom Gerät im Gym kommt (nur in kg). */
  protected readonly stepHint = computed(() => {
    const device = this.exercise().weightStep;
    if (!device || this.inputs.step('weightKg', this.exercise()) !== device.kg) return null;
    return this.translate.instant('workout.set.deviceStep', {
      step: this.format.number(device.kg, 2),
      device: device.device,
    }) as string;
  });

  readonly exercise = input.required<WorkoutExercise>();
  readonly active = input.required<ActiveSetState>();
  /** Anstrengung bzw. Notiz je Satz erfassen (Einstellungen, FA-LOG-04). */
  readonly showEffort = input(false);
  readonly showNote = input(false);
  /** Laufender Timer dieser Übung (Halten, Intervall, Ausdauer) und die Uhr der Anzeige. */
  readonly timer = input<SetTimer | undefined>();
  readonly now = input(0);
  readonly valueChange = output<ValueChange>();
  readonly markChange = output<SetMark>();
  /** Halten: Countdown oder Stoppuhr (FA-TYPE-06). */
  readonly modeChange = output<TimerMode>();
  /** Intervall: Intensität der laufenden Phase (FA-TYPE-04). */
  readonly intensityChange = output<PhaseIntensityChange>();
  /** Intervall: Pausenphase in Sekunden (#71). */
  readonly restChange = output<number>();

  protected readonly quick = QUICK_REPS;
  protected readonly sides = SIDES;
  /** „+ Zusatzgewicht“ wurde aufgeklappt. */
  protected readonly expanded = signal(false);
  protected readonly target = computed<SetTemplate | undefined>(() => this.active().target);
  private readonly role = computed(() => TRACKING_SPECS[this.exercise().trackingType].weightRole);
  /**
   * Körpergewicht: Wiederholungen bzw. Zeit groß zuerst, das Zusatzgewicht danach (docs/04 §5.7). Läuft der Timer,
   * zeigt er die Zeit statt des Felds; ein laufendes Intervall zeigt nur den Timer.
   */
  protected readonly fields = computed(() => {
    const type = this.exercise().trackingType;
    let fields = valueFields(type);
    if (this.timer()) {
      if (type === 'interval') return [];
      fields = fields.filter((field) => field !== 'durationSeconds');
    }
    return this.role() === 'added'
      ? [
          ...fields.filter((field) => field !== 'weightKg'),
          ...fields.filter((f) => f === 'weightKg'),
        ]
      : fields;
  });
  /** Ausdauer: Steigung, Kalorien und Herzfrequenz, nur im Training (FA-TYPE-05). */
  protected readonly logOnly = computed(() => LOG_ONLY_FIELDS[this.exercise().trackingType] ?? []);
  protected readonly mode = computed(() => timerModeOf(this.exercise(), this.active()));
  protected readonly previous = computed(() => this.exercise().previous[this.active().setIndex]);
  protected readonly intervalPlan = computed(() => intervalPlanOf(this.active(), this.exercise()));
  protected readonly restIntensity = computed(() => {
    const value = this.exercise().params?.[REST_INTENSITY_PARAM];
    return typeof value === 'number' ? value : undefined;
  });
  /** Zusatzgewicht bleibt eingeklappt, solange keins gesetzt ist. */
  protected readonly collapsed = computed(
    () =>
      this.role() === 'added' && !this.expanded() && this.active().values.weightKg === undefined,
  );

  protected label(field: ValueField): string {
    const type = this.exercise().trackingType;
    if (field === 'durationSeconds' && type === 'interval') return 'workout.field.workSeconds';
    if (field === 'durationSeconds' && type === 'hold_time')
      return this.mode() === 'countdown'
        ? 'workout.field.targetSeconds'
        : 'workout.field.durationSeconds';
    if (field !== 'weightKg') return `workout.field.${field}`;
    const role = this.role();
    return role === 'added'
      ? 'workout.field.addedWeight'
      : role === 'assist'
        ? 'workout.field.assistWeight'
        : 'workout.field.weightKg';
  }

  protected describe(values: SetTemplate): string {
    return this.text.describe(values, this.exercise().trackingType);
  }

  protected sideText(side: SetSide): string {
    const active = this.active();
    const values =
      side === active.side
        ? active.values
        : active.partner?.side === side
          ? active.partner.values
          : undefined;
    return this.text.describe(values, this.exercise().trackingType);
  }

  protected change(field: ValueField, value: number): void {
    if (value === this.active().values[field]) return;
    this.valueChange.emit({ field, value });
  }

  protected mark(mark: SetMark): void {
    this.markChange.emit(mark);
  }

  protected signed(delta: number): string {
    return delta > 0 ? `+${delta}` : `−${Math.abs(delta)}`;
  }
}
