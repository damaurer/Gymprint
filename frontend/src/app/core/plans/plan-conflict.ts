import { inject } from '@angular/core';
import { TranslateService } from '@ngx-translate/core';

import { ExerciseLibraryService } from '../exercises/exercise-library.service';
import type { ConflictPresenter } from '../offline/conflict-presenter';
import { PreferencesService } from '../preferences/preferences.service';
import { PLAN_ENTITY, type PlanExercise } from './plan';

/**
 * Pläne im Konflikt-Sheet (FA-PWA-05): Übungen als „Name · n Sätze“ in Planreihenfolge, Tags und Herkunft übersetzt.
 * Läuft im Injektionskontext (Fabrik von `CONFLICT_PRESENTERS`).
 */
export function planConflictPresenter(): ConflictPresenter {
  const translate = inject(TranslateService);
  const library = inject(ExerciseLibraryService);
  const language = inject(PreferencesService).language;
  const text = (key: string, params?: Record<string, unknown>) =>
    translate.instant(key, params) as string;
  const exerciseName = (id: string) => {
    const exercise = library.exercises()?.find((item) => item.id === id);
    if (!exercise) return text('plan.conflict.unknownExercise');
    return language() === 'de' ? exercise.nameDe : exercise.nameEn;
  };
  return {
    entity: PLAN_ENTITY,
    label: (field) => text(`plan.field.${field}`),
    display(field, value) {
      if (value === undefined || value === null || value === '') return '–';
      switch (field) {
        case 'tags':
          return (value as string[]).map((tag) => text(`plan.tag.${tag}`)).join(', ') || '–';
        case 'origin':
          return text(`plan.origin.${String(value)}`);
        case 'archived':
          return text(value ? 'plan.conflict.yes' : 'plan.conflict.no');
        case 'exercises':
          return (
            (value as PlanExercise[])
              .map((exercise) =>
                text('plan.conflict.exercise', {
                  name: exerciseName(exercise.exerciseId),
                  count: exercise.sets.length,
                }),
              )
              .join('\n') || '–'
          );
        default:
          return String(value);
      }
    },
  };
}
