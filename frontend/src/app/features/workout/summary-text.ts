import { Injectable, inject } from '@angular/core';
import { TranslateService } from '@ngx-translate/core';

import { FormatService } from '../../core/format/format.service';
import type { SideTotals } from '../../core/workout/metrics';
import type { ExerciseResult } from '../../core/workout/workout-result';
import { SetText } from './set-text';

/**
 * Kennzahlen einer Übung als Text für Ergebnis und Historie (#68, #69, FA-TYPE-02): je Erfassungsart die passenden
 * Werte („38 Wdh. gesamt · Volumen 760 kg · Bestes Set 20 kg × 10“, „Arbeitszeit 1:45 · Längste Haltezeit 1:15“,
 * „10 Runden“, „5,4 km · Tempo 4:47 /km“, „25 m mit Last“), dazu Aufwärmsätze und bei einseitigen Sätzen der
 * Seitenvergleich („Links 20 Wdh. · Rechts 18 Wdh.“).
 */
@Injectable({ providedIn: 'root' })
export class SummaryText {
  private readonly format = inject(FormatService);
  private readonly translate = inject(TranslateService);
  private readonly sets = inject(SetText);

  /** Hauptzeile mit Sätzen, Wiederholungen bzw. Zeit und Distanz, Volumen und bestem Set. */
  main(exercise: ExerciseResult): string {
    const { summary, trackingType } = exercise;
    const parts = [
      summary.setCount === 1
        ? this.t('workout.result.exercise.setsOne')
        : this.t('workout.result.exercise.sets', { count: summary.setCount }),
    ];
    if (summary.repsTotal !== null && summary.repsTotal > 0)
      parts.push(this.t('workout.result.exercise.reps', { count: summary.repsTotal }));
    if (summary.workSeconds > 0)
      parts.push(
        this.t('workout.result.exercise.work', {
          value: this.format.duration(summary.workSeconds),
        }),
      );
    if (summary.longestSeconds !== null && summary.longestSeconds > 0)
      parts.push(
        this.t('workout.result.exercise.longest', {
          value: this.format.duration(summary.longestSeconds),
        }),
      );
    if (summary.roundsTotal !== null && summary.roundsTotal > 0)
      parts.push(this.t('workout.result.exercise.rounds', { count: summary.roundsTotal }));
    if (summary.loadDistanceMeters !== null && summary.loadDistanceMeters > 0)
      parts.push(
        this.t('workout.result.exercise.loadDistance', {
          value: this.format.distance(summary.loadDistanceMeters),
        }),
      );
    else if (summary.distanceMeters > 0) parts.push(this.format.distance(summary.distanceMeters));
    if (summary.paceSecondsPerKm !== null)
      parts.push(
        this.t('workout.result.exercise.pace', {
          value: this.format.duration(summary.paceSecondsPerKm),
        }),
      );
    if (summary.volumeKg !== null && summary.volumeKg > 0)
      parts.push(
        this.t('workout.result.exercise.volume', { value: this.format.weight(summary.volumeKg) }),
      );
    if (exercise.bestSet)
      parts.push(
        this.t(
          trackingType === 'reps_assisted'
            ? 'workout.result.exercise.leastAssist'
            : 'workout.result.exercise.best',
          { values: this.sets.describe(exercise.bestSet, trackingType) },
        ),
      );
    if (summary.warmupCount > 0)
      parts.push(
        summary.warmupCount === 1
          ? this.t('workout.result.exercise.warmupOne')
          : this.t('workout.result.exercise.warmups', { count: summary.warmupCount }),
      );
    return parts.join(' · ');
  }

  /** Seitenvergleich, `null` ohne Sätze je Seite. */
  sides(exercise: ExerciseResult): string | null {
    const sides = exercise.summary.sides;
    if (!sides) return null;
    const byTime = sides.left.reps === 0 && sides.right.reps === 0;
    const value = (side: SideTotals) =>
      byTime
        ? this.format.duration(side.durationSeconds)
        : this.t('workout.value.reps', { count: side.reps });
    return this.t('workout.result.exercise.sides', {
      left: value(sides.left),
      right: value(sides.right),
    });
  }

  private t(key: string, params?: Record<string, unknown>): string {
    return this.translate.instant(key, params) as string;
  }
}
