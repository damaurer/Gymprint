import {
  ChangeDetectionStrategy,
  Component,
  computed,
  inject,
  input,
  output,
  signal,
} from '@angular/core';
import { TranslatePipe } from '@ngx-translate/core';

import type { SetSide, SetTemplate } from '../../core/plans/plan';
import { TRACKING_SPECS } from '../../core/plans/set-fields';
import {
  type ActiveSet as ActiveSetState,
  type SetMark,
  type ValueField,
  type WorkoutExercise,
  valueFields,
} from '../../core/workout/workout';
import { Icon } from '../../shared/icon/icon';
import { Chip } from '../../shared/ui/chip/chip';
import { NumberInput } from '../../shared/ui/number-input/number-input';
import { SetExtras, SetTypeToggle } from './set-extras';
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
 * wird darunter bearbeitet (FA-TYPE-07). Den Ablauf (Satz abschließen, Pause) steuert das Training.
 */
@Component({
  selector: 'gp-active-set',
  imports: [Chip, Icon, NumberInput, SetExtras, SetTypeToggle, TranslatePipe],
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
      }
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

    .add-weight {
      justify-self: center;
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

  readonly exercise = input.required<WorkoutExercise>();
  readonly active = input.required<ActiveSetState>();
  /** Anstrengung bzw. Notiz je Satz erfassen (Einstellungen, FA-LOG-04). */
  readonly showEffort = input(false);
  readonly showNote = input(false);
  readonly valueChange = output<ValueChange>();
  readonly markChange = output<SetMark>();

  protected readonly quick = QUICK_REPS;
  protected readonly sides = SIDES;
  /** „+ Zusatzgewicht“ wurde aufgeklappt. */
  protected readonly expanded = signal(false);
  protected readonly target = computed<SetTemplate | undefined>(() => this.active().target);
  private readonly role = computed(() => TRACKING_SPECS[this.exercise().trackingType].weightRole);
  /** Körpergewicht: Wiederholungen bzw. Zeit groß zuerst, das Zusatzgewicht danach (docs/04 §5.7). */
  protected readonly fields = computed(() => {
    const fields = valueFields(this.exercise().trackingType);
    return this.role() === 'added'
      ? [
          ...fields.filter((field) => field !== 'weightKg'),
          ...fields.filter((f) => f === 'weightKg'),
        ]
      : fields;
  });
  /** Zusatzgewicht bleibt eingeklappt, solange keins gesetzt ist. */
  protected readonly collapsed = computed(
    () =>
      this.role() === 'added' && !this.expanded() && this.active().values.weightKg === undefined,
  );

  protected label(field: ValueField): string {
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
