import { ChangeDetectionStrategy, Component, inject, signal } from '@angular/core';
import { TranslatePipe } from '@ngx-translate/core';

import { Button } from '../../shared/ui/button/button';
import { Chip } from '../../shared/ui/chip/chip';
import { ExerciseChooser } from './exercise-chooser';
import { SHEET_DATA, SheetRef } from '../../shared/ui/sheet/sheet-ref';

export interface ExercisesSheetData {
  readonly typeId: string;
  readonly libraryEquipment: readonly string[];
  /** Übungen, die das Gerät schon hat. */
  readonly exclude: readonly string[];
  readonly limit: number;
}

/** Gewählte Übungen; `onlyHere` = nur in diesem Gym ergänzen statt am Gerätedatensatz (#85). */
export interface ExercisesSheetResult {
  readonly ids: readonly string[];
  readonly onlyHere: boolean;
}

/**
 * „Übungen ergänzen“ an einem Gerät (#84, FA-GYM-32): Auswahl wie in `GeraetNeu`. Wählt dazu, ob die Übungen für das
 * Gerät überall gelten (Gerätedatensatz) oder nur in diesem Gym (Anpassung, #85).
 */
@Component({
  selector: 'gp-exercises-sheet',
  imports: [Button, Chip, ExerciseChooser, TranslatePipe],
  template: `
    <h2 class="title">{{ 'gyms.edit.addExercises' | translate }}</h2>
    <gp-exercise-chooser
      [(selected)]="selected"
      [typeId]="data.typeId"
      [libraryEquipment]="data.libraryEquipment"
      [exclude]="data.exclude"
      [limit]="data.limit"
    />
    <div class="chips" role="group" [attr.aria-label]="'gyms.edit.scopeLabel' | translate">
      <button
        gpChip
        type="button"
        data-testid="exercises-scope-everywhere"
        [selected]="!onlyHere()"
        (click)="onlyHere.set(false)"
      >
        {{ 'gyms.edit.scopeEverywhere' | translate }}
      </button>
      <button
        gpChip
        type="button"
        data-testid="exercises-scope-here"
        [selected]="onlyHere()"
        (click)="onlyHere.set(true)"
      >
        {{ 'gyms.edit.scopeHere' | translate }}
      </button>
    </div>
    <p class="hint">
      {{ (onlyHere() ? 'gyms.edit.onlyHereHint' : 'gyms.edit.everywhere') | translate }}
    </p>
    <button
      gpButton="primary"
      type="button"
      data-testid="exercises-sheet-done"
      (click)="ref.close({ ids: [...selected()], onlyHere: onlyHere() })"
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

    .chips {
      display: flex;
      flex-wrap: wrap;
      gap: var(--gp-space-2);
    }

    .hint {
      color: var(--gp-color-text-secondary);
      font: var(--gp-text-body-s);
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class ExercisesSheet {
  protected readonly ref = inject<SheetRef<ExercisesSheetResult>>(SheetRef);
  protected readonly data = inject<ExercisesSheetData>(SHEET_DATA);
  protected readonly selected = signal<readonly string[]>([]);
  protected readonly onlyHere = signal(false);
}
