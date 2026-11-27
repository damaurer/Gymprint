import { Injectable, inject } from '@angular/core';
import { TranslateService } from '@ngx-translate/core';

import { FormatService } from '../../core/format/format.service';
import type { RecordKind } from '../../core/workout/metrics';
import type { ComparisonField } from '../../core/workout/workout-result';

/** Eine Bestleistung, wie sie Training und Ergebnis zeigen. */
export interface RecordValue {
  readonly kind: RecordKind;
  readonly value: number;
  /** Wiederholungen beim Gewicht und bei der Unterstützung, Distanz in m beim Tempo, Zeitfenster in s beim AMRAP. */
  readonly reps?: number;
}

/**
 * Texte zu Bestleistungen und Vergleichen (#67): „Schwerstes Gewicht: 62,5 kg × 9“, „Schnellstes Tempo: 5:00 /km“,
 * „+2,5 kg“, „−1 Wdh.“. Formate über `FormatService`.
 */
@Injectable({ providedIn: 'root' })
export class RecordText {
  private readonly format = inject(FormatService);
  private readonly translate = inject(TranslateService);

  kind(kind: RecordKind): string {
    return this.t(`workout.record.kind.${kind}`);
  }

  /** Nur der Wert: „62,5 kg × 9“, „20 Wdh.“, „1:30“; Unterstützung „22,5 kg × 8“. */
  value(record: RecordValue): string {
    switch (record.kind) {
      case 'heaviest_weight':
      case 'least_assistance':
        return record.reps === undefined
          ? this.format.weight(record.value)
          : this.t('workout.value.weightReps', {
              weight: this.format.weight(record.value),
              reps: record.reps,
            });
      case 'estimated_max':
        return this.format.weight(record.value);
      case 'most_reps':
        return this.t('workout.value.reps', { count: record.value });
      case 'longest_hold':
        return this.format.duration(record.value);
      case 'longest_distance':
        return this.format.distance(record.value);
      case 'fastest_pace':
        // Je Distanz (#69): „5:00 /km über 5,0 km“
        return record.reps
          ? this.t('workout.record.paceOver', {
              time: this.format.duration(record.value),
              distance: this.format.distance(record.reps),
            })
          : this.t('workout.record.pace', { time: this.format.duration(record.value) });
      case 'most_rounds':
        return this.t('workout.value.rounds', { count: record.value });
      case 'amrap_rounds':
        // Je Zeitfenster (#70): „5 Runden in 12:00“
        return this.t('workout.record.roundsIn', {
          count: record.value,
          time: this.format.duration(record.reps ?? 0),
        });
    }
  }

  /** Art und Wert: „Schwerstes Gewicht: 62,5 kg × 9“. */
  describe(record: RecordValue): string {
    return this.t('workout.record.text', {
      kind: this.kind(record.kind),
      value: this.value(record),
    });
  }

  /** Unterschied mit Vorzeichen: „+2,5 kg“, „−1 Wdh.“, „+0:15“, „+200 m“. */
  delta(field: ComparisonField, delta: number): string {
    const sign = delta > 0 ? '+' : '−';
    const amount = Math.abs(delta);
    const value =
      field === 'weightKg' || field === 'assistKg'
        ? this.format.weight(amount)
        : field === 'durationSeconds'
          ? this.format.duration(amount)
          : field === 'distanceMeters'
            ? this.format.distance(amount)
            : this.format.number(amount);
    return sign + this.t(`workout.result.delta.${field}`, { value });
  }

  private t(key: string, params?: Record<string, unknown>): string {
    return this.translate.instant(key, params) as string;
  }
}
