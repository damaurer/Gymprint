import { Injectable, inject } from '@angular/core';
import { TranslateService } from '@ngx-translate/core';

import { FormatService } from '../../core/format/format.service';
import type { HistoryExercise, HistorySet } from '../../core/history/session-history';
import type { TrackingType } from '../../core/plans/set-fields';
import type { MetricsTotals } from '../../core/workout/metrics';
import { SetText } from '../workout/set-text';

/**
 * Texte der Historie (#75): Kennzahlen einer Einheit in einer Zeile („56 Min. · 9.820 kg · 24 Sätze“, bei Ausdauer
 * „Arbeitszeit 32:10 · 5,2 km“, FR-25) und Sätze als kompakte Zahlenreihe („75 × 8 · 80 × 6“, „1:30 · 1:15“).
 */
@Injectable({ providedIn: 'root' })
export class HistoryText {
  private readonly format = inject(FormatService);
  private readonly translate = inject(TranslateService);
  private readonly sets = inject(SetText);

  name(entry: { readonly planName: string | null }): string {
    return entry.planName ?? this.t('workout.freeWorkout');
  }

  /** „56 Min.“ bzw. „1 Std. 5 Min.“ */
  duration(seconds: number): string {
    const minutes = Math.round(seconds / 60);
    if (minutes < 60) return this.t('history.list.minutes', { count: minutes });
    return this.t('history.list.hours', { hours: Math.floor(minutes / 60), minutes: minutes % 60 });
  }

  meta(totals: MetricsTotals): string {
    const parts = [this.duration(totals.durationSeconds)];
    if (totals.volumeKg > 0) parts.push(this.format.weight(totals.volumeKg));
    if (totals.workSeconds > 0)
      parts.push(this.t('history.list.work', { value: this.format.duration(totals.workSeconds) }));
    if (totals.distanceMeters > 0) parts.push(this.format.distance(totals.distanceMeters));
    parts.push(
      totals.setCount === 1
        ? this.t('history.list.setsOne')
        : this.t('history.list.sets', { count: totals.setCount }),
    );
    return parts.join(' · ');
  }

  /** Ein Satz kurz: mit Gewicht „80 × 6“ (Gewicht in der gewählten Einheit), sonst wie im Training. */
  set(set: HistorySet, type: TrackingType): string {
    const { weightKg, reps } = set.values;
    if (type === 'reps_weight' && weightKg !== undefined && reps !== undefined)
      return `${this.format.weightValue(weightKg)} × ${this.format.number(reps)}`;
    return this.sets.describe(set.values, type);
  }

  setRow(exercise: HistoryExercise): string {
    return exercise.sets.map((set) => this.set(set, exercise.trackingType)).join(' · ');
  }

  private t(key: string, params?: Record<string, unknown>): string {
    return this.translate.instant(key, params) as string;
  }
}
