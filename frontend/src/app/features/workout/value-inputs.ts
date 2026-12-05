import { Injectable, inject } from '@angular/core';
import { TranslateService } from '@ngx-translate/core';

import { kgToUnit, unitToKg } from '../../core/format/weight';
import type { IntensityUnit } from '../../core/plans/plan';
import { fieldMax, fieldMin, fieldStep, weightStep } from '../../core/plans/set-fields';
import { PreferencesService } from '../../core/preferences/preferences.service';
import type { SetValues, ValueField, WorkoutExercise } from '../../core/workout/workout';

/**
 * Eingabemaße der Satzwerte im Training (aktiver Satz und Korrektur): Einheit, Schritt und Grenzen je Feld. Gewicht
 * erscheint in der gewählten Einheit und wird in kg gespeichert; Gewichtsschritte nach Equipment (#86 bringt die
 * Schritte der Gym-Geräte).
 */
@Injectable({ providedIn: 'root' })
export class ValueInputs {
  private readonly weightUnit = inject(PreferencesService).weightUnit;
  private readonly translate = inject(TranslateService);

  unit(field: ValueField, intensityUnit: IntensityUnit | undefined): string {
    switch (field) {
      case 'weightKg':
        return this.weightUnit();
      case 'distanceMeters':
        return 'm';
      case 'durationSeconds':
        return 'min';
      case 'intensityValue':
        return this.translate.instant(`workout.unit.${intensityUnit ?? 'level'}`) as string;
      default:
        return this.translate.instant(`workout.unit.${field}`) as string;
    }
  }

  step(field: ValueField, exercise: WorkoutExercise): number {
    if (field === 'weightKg') return weightStep(exercise.equipment, this.weightUnit());
    return fieldStep(field, exercise.trackingType);
  }

  min(field: ValueField): number {
    return fieldMin(field);
  }

  max(field: ValueField): number {
    const max = fieldMax(field);
    return field === 'weightKg' ? kgToUnit(max, this.weightUnit()) : max;
  }

  /** Anzeigewert: Gewicht in der gewählten Einheit. */
  shown(values: SetValues, field: ValueField): number {
    const value = values[field] ?? 0;
    return field === 'weightKg' ? kgToUnit(value, this.weightUnit()) : value;
  }

  /** Speicherwert: Gewicht in kg. */
  stored(field: ValueField, value: number): number {
    return field === 'weightKg' ? unitToKg(value, this.weightUnit()) : value;
  }
}
