import { Injectable, inject } from '@angular/core';
import { TranslateService } from '@ngx-translate/core';

import { FormatService } from '../../core/format/format.service';
import type { SetTemplate } from '../../core/plans/plan';
import { TRACKING_SPECS, type TrackingType } from '../../core/plans/set-fields';
import { valueFields, type SetValues } from '../../core/workout/workout';

/**
 * Satzwerte als kurzer Text für Satzliste, Bestätigungsband und Tablet-Spalten: „62,5 kg × 9“, „12 Wdh.“,
 * „12 Wdh. + 10 kg“ (Zusatzgewicht), „8 Wdh. · 20 kg Unterstützung“, „0:45“, „8 Runden · 0:20“. Nur Felder der
 * Erfassungsart; Formate über `FormatService`.
 */
@Injectable({ providedIn: 'root' })
export class SetText {
  private readonly format = inject(FormatService);
  private readonly translate = inject(TranslateService);

  describe(values: SetValues | SetTemplate | undefined, type: TrackingType): string {
    if (!values) return '';
    const fields = valueFields(type);
    const parts: string[] = [];
    const weight = fields.includes('weightKg') ? values.weightKg : undefined;
    const reps = fields.includes('reps') ? values.reps : undefined;
    const role = TRACKING_SPECS[type].weightRole;
    if (role !== 'load' && reps !== undefined && weight !== undefined && weight > 0) {
      parts.push(
        this.t(role === 'assist' ? 'workout.value.repsAssisted' : 'workout.value.repsAdded', {
          count: reps,
          weight: this.format.weight(weight),
        }),
      );
    } else if (role !== 'load' && reps !== undefined) {
      parts.push(this.t('workout.value.reps', { count: reps }));
    } else if (weight !== undefined && reps !== undefined) {
      parts.push(
        this.t('workout.value.weightReps', { weight: this.format.weight(weight), reps: reps }),
      );
    } else if (reps !== undefined) {
      parts.push(this.t('workout.value.reps', { count: reps }));
    } else if (weight !== undefined) {
      parts.push(this.format.weight(weight));
    }
    if (fields.includes('rounds') && values.rounds !== undefined)
      parts.push(this.t('workout.value.rounds', { count: values.rounds }));
    if (fields.includes('durationSeconds') && values.durationSeconds !== undefined)
      parts.push(this.format.duration(values.durationSeconds));
    if (fields.includes('distanceMeters') && values.distanceMeters !== undefined)
      parts.push(this.format.distance(values.distanceMeters));
    return parts.join(' · ');
  }

  private t(key: string, params: Record<string, unknown>): string {
    return this.translate.instant(key, params) as string;
  }
}
