import { InjectionToken } from '@angular/core';

import { equipmentExerciseUsage } from '../gyms/equipment-usage';
import { planExerciseUsage } from '../plans/plan-usage';
import { workoutExerciseUsage } from '../workout/workout-usage';
import type { LocalExerciseUsage } from './own-exercise';

/**
 * Verwendungen einer Übung je Modul (FA-EXER-06, `LocalExerciseUsage`). Eigene Datei, damit die Bibliothek beim Start
 * nicht Pläne, Training und Geräte ins main-Bundle zieht (#278); gebraucht wird sie erst beim Löschen eigener Übungen.
 */
export const EXERCISE_USAGE = new InjectionToken<readonly LocalExerciseUsage[]>('EXERCISE_USAGE', {
  factory: () => [planExerciseUsage, workoutExerciseUsage, equipmentExerciseUsage],
});
