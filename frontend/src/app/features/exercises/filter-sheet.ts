import { ChangeDetectionStrategy, Component, inject } from '@angular/core';
import { TranslatePipe } from '@ngx-translate/core';

import {
  CATEGORIES,
  DIFFICULTIES,
  EQUIPMENT,
  MUSCLE_FILTERS,
} from '../../core/exercises/exercise-library';
import { Button } from '../../shared/ui/button/button';
import { Chip } from '../../shared/ui/chip/chip';
import { ExerciseLibraryView, type FilterGroup } from './library-view';
import { SheetRef } from '../../shared/ui/sheet/sheet-ref';

/** Übersetzungsschlüssel eines Filterwerts. */
export function filterLabel(group: FilterGroup, value: string): string {
  switch (group) {
    case 'muscle':
      return `exercises.muscleFilter.${value}`;
    case 'equipment':
      return `exercises.value.equipment.${value}`;
    case 'difficulty':
      return `exercises.value.difficulty.${value}`;
    case 'category':
      return `exercises.value.category.${value}`;
  }
}

/**
 * Alle Filter der Bibliothek als Sheet (FA-EXER-04): Muskelgruppe, Equipment, Schwierigkeit, Kategorie als
 * Auswahl-Chips. Jede Wahl wirkt sofort auf die Liste dahinter.
 */
@Component({
  selector: 'gp-exercise-filter-sheet',
  imports: [Button, Chip, TranslatePipe],
  template: `
    <h2 class="title">{{ 'exercises.filter.title' | translate }}</h2>
    @for (group of groups; track group.key) {
      <section class="group" [attr.aria-labelledby]="'exercise-filter-' + group.key">
        <h3 class="label" [id]="'exercise-filter-' + group.key">
          {{ 'exercises.filter.' + group.key | translate }}
        </h3>
        <div class="chips">
          @for (value of group.values; track value) {
            <button
              gpChip
              type="button"
              [selected]="view.isSelected(group.key, value)"
              (click)="view.toggle(group.key, value)"
            >
              {{ label(group.key, value) | translate }}
            </button>
          }
        </div>
      </section>
    }
    <div class="actions">
      <button
        gpButton="secondary"
        type="button"
        [disabled]="view.activeCount() === 0"
        (click)="view.clearFilters()"
      >
        {{ 'exercises.filter.reset' | translate }}
      </button>
      <button gpButton type="button" (click)="ref.close()">
        {{ 'exercises.filter.done' | translate }}
      </button>
    </div>
  `,
  styles: `
    :host {
      display: grid;
      gap: var(--gp-space-5);
    }

    .title {
      font: var(--gp-text-title-l);
    }

    .group {
      display: grid;
      gap: var(--gp-space-2);
    }

    .label {
      color: var(--gp-color-text-secondary);
      font: var(--gp-text-label);
      letter-spacing: var(--gp-tracking-label);
      text-transform: uppercase;
    }

    .chips {
      display: flex;
      flex-wrap: wrap;
      gap: var(--gp-space-4) var(--gp-space-2);
    }

    .actions {
      display: grid;
      grid-template-columns: 1fr 1fr;
      gap: var(--gp-space-3);
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class ExerciseFilterSheet {
  protected readonly view = inject(ExerciseLibraryView);
  protected readonly ref = inject(SheetRef);
  protected readonly label = filterLabel;
  protected readonly groups: readonly { key: FilterGroup; values: readonly string[] }[] = [
    { key: 'muscle', values: Object.keys(MUSCLE_FILTERS) },
    { key: 'equipment', values: EQUIPMENT },
    { key: 'difficulty', values: DIFFICULTIES },
    { key: 'category', values: CATEGORIES },
  ];
}
