import { Injectable, inject } from '@angular/core';
import { TranslateService } from '@ngx-translate/core';

import { kgToUnit, unitToKg } from '../../core/format/weight';
import type { IntensityUnit } from '../../core/plans/plan';
import {
  type SetField,
  fieldMax,
  fieldMin,
  fieldStep,
  weightStep,
} from '../../core/plans/set-fields';
import { PreferencesService } from '../../core/preferences/preferences.service';
import type { SetValues, ValueField, WorkoutExercise } from '../../core/workout/workout';

/** Maße der Felder, die es nur im Training gibt (Ausdauer, FA-TYPE-05); Grenzen wie `WorkoutCodec`. */
const LOG_ONLY: Readonly<Partial<Record<ValueField, { step: number; max: number }>>> = {
  inclinePercent: { step: 0.5, max: 40 },
  calories: { step: 10, max: 20_000 },
  heartRate: { step: 1, max: 300 },
};

/**
 * Eingabemaße der Satzwerte im Training (aktiver Satz und Korrektur): Einheit, Schritt und Grenzen je Feld. Gewicht
 * erscheint in der gewählten Einheit und wird in kg gespeichert; Gewichtsschritte vom Gerät im Gym (#86), sonst nach
 * Equipment-Klasse.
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
      case 'inclinePercent':
        return '%';
      case 'intensityValue':
        return this.translate.instant(`workout.unit.${intensityUnit ?? 'level'}`) as string;
      default:
        return this.translate.instant(`workout.unit.${field}`) as string;
    }
  }

  step(
    field: ValueField,
    exercise: Pick<WorkoutExercise, 'equipment' | 'trackingType' | 'weightStep'>,
  ): number {
    if (field === 'weightKg') {
      // Schritt des Geräts im Gym (#86); Geräte führen kg, in lb gelten die Standardwerte
      const device = exercise.weightStep;
      if (device && this.weightUnit() === 'kg') return device.kg;
      return weightStep(exercise.equipment, this.weightUnit());
    }
    return LOG_ONLY[field]?.step ?? fieldStep(field as SetField, exercise.trackingType);
  }

  min(field: ValueField): number {
    return LOG_ONLY[field] ? 0 : fieldMin(field as SetField);
  }

  max(field: ValueField): number {
    const logOnly = LOG_ONLY[field];
    if (logOnly) return logOnly.max;
    const max = fieldMax(field as SetField);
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
