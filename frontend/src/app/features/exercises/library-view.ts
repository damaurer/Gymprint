import { Injectable, computed, signal } from '@angular/core';

import { type LibraryExercise, MUSCLE_FILTERS } from '../../core/exercises/exercise-library';

/** Filtergruppen der Bibliothek; innerhalb einer Gruppe oder-verknüpft, untereinander und-verknüpft (ADR 0029). */
export type FilterGroup = 'muscle' | 'equipment' | 'difficulty' | 'category';

export const FILTER_GROUPS: readonly FilterGroup[] = [
  'muscle',
  'equipment',
  'difficulty',
  'category',
];

type Selection = Readonly<Record<FilterGroup, readonly string[]>>;

const NONE: Selection = { muscle: [], equipment: [], difficulty: [], category: [] };

/**
 * Suchtext und Filter der Bibliothek (#55). Liegt außerhalb der Seite, damit sie beim Wechsel zwischen Liste und
 * Detail (Smartphone) und zurück erhalten bleiben; nur im Speicher, nicht über Neuladen hinaus.
 */
@Injectable({ providedIn: 'root' })
export class ExerciseLibraryView {
  readonly query = signal('');
  readonly selection = signal<Selection>(NONE);

  readonly activeCount = computed(() =>
    FILTER_GROUPS.reduce((sum, group) => sum + this.selection()[group].length, 0),
  );

  /** Gewählte Filter in Anzeigereihenfolge, für die entfernbaren Chips. */
  readonly active = computed(() =>
    FILTER_GROUPS.flatMap((group) => this.selection()[group].map((value) => ({ group, value }))),
  );

  readonly predicate = computed(() => {
    const { muscle, equipment, difficulty, category } = this.selection();
    const muscles = new Set(muscle.flatMap((key) => MUSCLE_FILTERS[key] ?? []));
    return (exercise: LibraryExercise) =>
      (muscles.size === 0 || exercise.muscleGroups.some((m) => muscles.has(m))) &&
      (equipment.length === 0 || equipment.includes(exercise.equipment)) &&
      (difficulty.length === 0 ||
        (exercise.difficulty !== null && difficulty.includes(exercise.difficulty))) &&
      (category.length === 0 || category.includes(exercise.category));
  });

  isSelected(group: FilterGroup, value: string): boolean {
    return this.selection()[group].includes(value);
  }

  toggle(group: FilterGroup, value: string): void {
    this.selection.update((current) => {
      const values = current[group];
      return {
        ...current,
        [group]: values.includes(value) ? values.filter((v) => v !== value) : [...values, value],
      };
    });
  }

  clearFilters(): void {
    this.selection.set(NONE);
  }

  reset(): void {
    this.query.set('');
    this.selection.set(NONE);
  }
}
