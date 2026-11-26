import { DIALOG_DATA, DialogRef } from '@angular/cdk/dialog';
import { ChangeDetectionStrategy, Component, inject, signal } from '@angular/core';
import { TranslatePipe } from '@ngx-translate/core';

import type { IntensityUnit } from '../../core/plans/plan';
import {
  type SetValues,
  type ValueField,
  type WorkoutExercise,
  valueFields,
} from '../../core/workout/workout';
import { Button } from '../../shared/ui/button/button';
import { NumberInput } from '../../shared/ui/number-input/number-input';
import { ValueInputs } from './value-inputs';

export interface SetEditSheetData {
  readonly exercise: WorkoutExercise;
  /** Nummer des Satzes in der Übung (1-basiert). */
  readonly number: number;
  readonly values: SetValues;
  readonly intensityUnit?: IntensityUnit;
}

export type SetEditResult =
  { readonly action: 'save'; readonly values: SetValues } | { readonly action: 'delete' };

/**
 * Korrektur eines erfassten Satzes (FA-LOG-03): Werte ändern oder den Satz löschen, auch nach dem Wechsel zur nächsten
 * Übung. Abbrechen (Zurück, Esc, Wischen) ändert nichts.
 */
@Component({
  selector: 'gp-set-edit-sheet',
  imports: [Button, NumberInput, TranslatePipe],
  template: `
    <h2 class="title">
      {{ 'workout.edit.title' | translate: { number: data.number } }}
    </h2>
    <p class="lead">{{ data.exercise.exerciseName }}</p>
    @for (field of fields; track field) {
      <gp-number-input
        [attr.data-field]="field"
        [label]="'workout.field.' + field | translate"
        [unit]="inputs.unit(field, data.intensityUnit)"
        [format]="field === 'durationSeconds' ? 'duration' : 'number'"
        [step]="inputs.step(field, data.exercise)"
        [min]="inputs.min(field)"
        [max]="inputs.max(field)"
        [value]="inputs.shown(values(), field)"
        (valueChange)="change(field, inputs.stored(field, $event))"
      />
    }
    <div class="actions">
      <button gpButton size="training" type="button" data-testid="set-edit-save" (click)="save()">
        {{ 'workout.edit.save' | translate }}
      </button>
      <button gpButton="danger" type="button" data-testid="set-edit-delete" (click)="remove()">
        {{ 'workout.edit.delete' | translate }}
      </button>
    </div>
  `,
  styles: `
    :host {
      display: grid;
      gap: var(--gp-space-4);
    }

    .title {
      font: var(--gp-text-title-l);
    }

    .lead {
      margin: 0;
      color: var(--gp-color-text-secondary);
    }

    .actions {
      display: grid;
      gap: var(--gp-space-2);
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class SetEditSheet {
  protected readonly data = inject<SetEditSheetData>(DIALOG_DATA);
  private readonly ref = inject<DialogRef<SetEditResult>>(DialogRef);
  protected readonly inputs = inject(ValueInputs);

  protected readonly fields = valueFields(this.data.exercise.trackingType);
  protected readonly values = signal<SetValues>({ ...this.data.values });

  protected change(field: ValueField, value: number): void {
    this.values.update((values) => ({ ...values, [field]: value }));
  }

  protected save(): void {
    this.ref.close({ action: 'save', values: this.values() });
  }

  protected remove(): void {
    this.ref.close({ action: 'delete' });
  }
}
