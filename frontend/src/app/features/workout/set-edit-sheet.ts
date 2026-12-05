import { ChangeDetectionStrategy, Component, inject, signal } from '@angular/core';
import { TranslatePipe } from '@ngx-translate/core';

import type { IntensityUnit } from '../../core/plans/plan';
import { TRACKING_SPECS } from '../../core/plans/set-fields';
import {
  SET_TYPES,
  type SetMark,
  type SetValues,
  type ValueField,
  type WorkoutExercise,
  valueFields,
} from '../../core/workout/workout';
import { Button } from '../../shared/ui/button/button';
import { Chip } from '../../shared/ui/chip/chip';
import { NumberInput } from '../../shared/ui/number-input/number-input';
import { SetExtras } from './set-extras';
import { ValueInputs } from './value-inputs';
import { SHEET_DATA, SheetRef } from '../../shared/ui/sheet/sheet-ref';

/** Was das Sheet von der Übung braucht; auch für Sätze aus der Historie (#75). */
export type SetEditExercise = Pick<WorkoutExercise, 'exerciseName' | 'trackingType' | 'equipment'>;

export interface SetEditSheetData {
  readonly exercise: SetEditExercise;
  /** Beschriftung des Satzes („Satz 2“, „Satz 2 · Links“, „Aufwärmen“). */
  readonly label: string;
  readonly values: SetValues;
  readonly intensityUnit?: IntensityUnit;
  /** Satzart, Anstrengung und Notiz des Satzes. */
  readonly mark: SetMark;
  readonly showEffort: boolean;
  readonly showNote: boolean;
  /** Neuer Satz (Historie): ohne „Löschen“, Titel „Satz hinzufügen“. */
  readonly adding?: boolean;
}

export type SetEditResult =
  | { readonly action: 'save'; readonly values: SetValues; readonly mark: SetMark }
  | { readonly action: 'delete' };

/**
 * Korrektur eines erfassten Satzes (FA-LOG-03): Werte, Satzart (FA-LOG-05) und, falls eingeschaltet, Anstrengung und
 * Notiz (FA-LOG-04) ändern oder den Satz löschen, auch nach dem Wechsel zur nächsten Übung. Abbrechen (Zurück, Esc,
 * Wischen) ändert nichts.
 */
@Component({
  selector: 'gp-set-edit-sheet',
  imports: [Button, Chip, NumberInput, SetExtras, TranslatePipe],
  template: `
    <h2 class="title">
      {{
        (data.adding ? 'workout.edit.addTitle' : 'workout.edit.title')
          | translate: { label: data.label }
      }}
    </h2>
    <p class="lead">{{ data.exercise.exerciseName }}</p>
    <div class="types" role="group" [attr.aria-label]="'workout.setType.label' | translate">
      @for (type of types; track type) {
        <button
          gpChip
          type="button"
          [attr.data-type]="type"
          [selected]="(mark().setType ?? 'normal') === type"
          (click)="changeMark({ setType: type })"
        >
          {{ 'workout.setType.' + type | translate }}
        </button>
      }
    </div>
    @for (field of fields; track field) {
      <gp-number-input
        [attr.data-field]="field"
        [label]="label(field) | translate"
        [unit]="inputs.unit(field, data.intensityUnit)"
        [format]="field === 'durationSeconds' ? 'duration' : 'number'"
        [step]="inputs.step(field, data.exercise)"
        [min]="inputs.min(field)"
        [max]="inputs.max(field)"
        [value]="inputs.shown(values(), field)"
        (valueChange)="change(field, inputs.stored(field, $event))"
      />
    }
    <gp-set-extras
      [showEffort]="data.showEffort"
      [showNote]="data.showNote"
      [effort]="mark().effort"
      [note]="mark().note"
      (markChange)="changeMark($event)"
    />
    <div class="actions">
      <button gpButton size="training" type="button" data-testid="set-edit-save" (click)="save()">
        {{ 'workout.edit.save' | translate }}
      </button>
      @if (!data.adding) {
        <button gpButton="danger" type="button" data-testid="set-edit-delete" (click)="remove()">
          {{ 'workout.edit.delete' | translate }}
        </button>
      }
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

    .types {
      display: flex;
      flex-wrap: wrap;
      gap: var(--gp-space-2);
    }

    .actions {
      display: grid;
      gap: var(--gp-space-2);
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class SetEditSheet {
  protected readonly data = inject<SetEditSheetData>(SHEET_DATA);
  private readonly ref = inject<SheetRef<SetEditResult>>(SheetRef);
  protected readonly inputs = inject(ValueInputs);

  protected readonly types = SET_TYPES;
  protected readonly fields = valueFields(this.data.exercise.trackingType);
  protected readonly values = signal<SetValues>({ ...this.data.values });
  protected readonly mark = signal<SetMark>({ ...this.data.mark });

  protected label(field: ValueField): string {
    const role = TRACKING_SPECS[this.data.exercise.trackingType].weightRole;
    if (field !== 'weightKg' || role === 'load' || role === undefined)
      return `workout.field.${field}`;
    return role === 'assist' ? 'workout.field.assistWeight' : 'workout.field.addedWeight';
  }

  protected change(field: ValueField, value: number): void {
    this.values.update((values) => ({ ...values, [field]: value }));
  }

  protected changeMark(mark: SetMark): void {
    this.mark.update((current) => ({ ...current, ...mark }));
  }

  protected save(): void {
    this.ref.close({ action: 'save', values: this.values(), mark: this.mark() });
  }

  protected remove(): void {
    this.ref.close({ action: 'delete' });
  }
}
