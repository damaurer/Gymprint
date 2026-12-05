import { DIALOG_DATA, DialogRef } from '@angular/cdk/dialog';
import { ChangeDetectionStrategy, Component, inject, signal } from '@angular/core';
import { TranslatePipe } from '@ngx-translate/core';

import { Button } from '../../shared/ui/button/button';
import { ExerciseChooser } from './exercise-chooser';

export interface ExercisesSheetData {
  readonly typeId: string;
  readonly libraryEquipment: readonly string[];
  /** Übungen, die das Gerät schon hat. */
  readonly exclude: readonly string[];
  readonly limit: number;
}

/** „Übungen ergänzen“ an einem Gerät (#84, FA-GYM-32): Auswahl wie in `GeraetNeu`, schließt mit den gewählten IDs. */
@Component({
  selector: 'gp-exercises-sheet',
  imports: [Button, ExerciseChooser, TranslatePipe],
  template: `
    <h2 class="title">{{ 'gyms.edit.addExercises' | translate }}</h2>
    <gp-exercise-chooser
      [(selected)]="selected"
      [typeId]="data.typeId"
      [libraryEquipment]="data.libraryEquipment"
      [exclude]="data.exclude"
      [limit]="data.limit"
    />
    <button
      gpButton="primary"
      type="button"
      data-testid="exercises-sheet-done"
      (click)="ref.close([...selected()])"
    >
      @if (selected().length === 0) {
        {{ 'gyms.edit.addNone' | translate }}
      } @else {
        {{ 'gyms.edit.addCount' | translate: { count: selected().length } }}
      }
    </button>
  `,
  styles: `
    :host {
      display: grid;
      gap: var(--gp-space-4);
    }

    .title {
      font: var(--gp-text-title-l);
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class ExercisesSheet {
  protected readonly ref = inject<DialogRef<string[]>>(DialogRef);
  protected readonly data = inject<ExercisesSheetData>(DIALOG_DATA);
  protected readonly selected = signal<readonly string[]>([]);
}
