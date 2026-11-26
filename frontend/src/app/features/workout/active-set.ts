import { ChangeDetectionStrategy, Component, computed, inject, input, output } from '@angular/core';
import { TranslatePipe } from '@ngx-translate/core';

import type { SetTemplate } from '../../core/plans/plan';
import {
  type SetValues,
  type ValueField,
  type WorkoutExercise,
  valueFields,
} from '../../core/workout/workout';
import { Chip } from '../../shared/ui/chip/chip';
import { NumberInput } from '../../shared/ui/number-input/number-input';
import { SetText } from './set-text';
import { ValueInputs } from './value-inputs';

/** Änderung eines Werts des aktiven Satzes; Gewicht immer in kg. */
export interface ValueChange {
  readonly field: ValueField;
  readonly value: number;
}

/** Schnellchips für typische Abweichungen (FA-LOG-02). */
const QUICK_REPS = [-2, -1, 1] as const;

/**
 * Der aktive Satz (Artboard `Training`, Punkt 3 und 3a): Ziel klein darüber, die Werte als sehr große Zahlen mit
 * Plus und Minus links und rechts (`gp-number-input` im Trainingsmaß), darunter Schnellchips für Wiederholungen.
 */
@Component({
  selector: 'gp-active-set',
  imports: [Chip, NumberInput, TranslatePipe],
  template: `
    <p class="target">
      @if (target(); as target) {
        {{ 'workout.set.target' | translate: { values: describe(target) } }}
      } @else {
        {{ 'workout.set.noTarget' | translate }}
      }
    </p>
    @for (field of fields(); track field) {
      <gp-number-input
        training
        [attr.data-field]="field"
        [label]="'workout.field.' + field | translate"
        [unit]="inputs.unit(field, target()?.intensityUnit)"
        [format]="field === 'durationSeconds' ? 'duration' : 'number'"
        [step]="inputs.step(field, exercise())"
        [min]="inputs.min(field)"
        [max]="inputs.max(field)"
        [value]="inputs.shown(values(), field)"
        (valueChange)="change(field, inputs.stored(field, $event))"
      />
    }
    @if (fields().includes('reps')) {
      <div class="chips" role="group" [attr.aria-label]="'workout.set.quick' | translate">
        @for (delta of quick; track delta) {
          <button
            gpChip
            type="button"
            [attr.data-quick]="delta"
            [disabled]="(values().reps ?? 0) + delta < 1"
            (click)="change('reps', (values().reps ?? 0) + delta)"
          >
            {{ 'workout.set.quickReps' | translate: { delta: signed(delta) } }}
          </button>
        }
      </div>
    }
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
  readonly values = input.required<SetValues>();
  readonly target = input<SetTemplate | undefined>(undefined);
  readonly valueChange = output<ValueChange>();

  protected readonly quick = QUICK_REPS;
  protected readonly fields = computed(() => valueFields(this.exercise().trackingType));

  protected describe(values: SetTemplate): string {
    return this.text.describe(values, this.exercise().trackingType);
  }

  protected change(field: ValueField, value: number): void {
    if (value === this.values()[field]) return;
    this.valueChange.emit({ field, value });
  }

  protected signed(delta: number): string {
    return delta > 0 ? `+${delta}` : `−${Math.abs(delta)}`;
  }
}
