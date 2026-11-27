import {
  ChangeDetectionStrategy,
  Component,
  DestroyRef,
  computed,
  inject,
  signal,
} from '@angular/core';
import { ActivatedRoute, Router, RouterLink } from '@angular/router';
import { TranslatePipe, TranslateService } from '@ngx-translate/core';

import { ExerciseLibraryService } from '../../../core/exercises/exercise-library.service';
import { FormatService } from '../../../core/format/format.service';
import { PlanService } from '../../../core/plans/plan.service';
import { trackingTypeOf } from '../../../core/plans/set-fields';
import { WorkoutService } from '../../../core/workout/workout.service';
import { applyTargetChanges, type PlanProposal } from '../../../core/workout/workout-settings';
import {
  WorkoutResults,
  type Comparison,
  type GroupResult,
} from '../../../core/workout/workout-result';
import { Button } from '../../../shared/ui/button/button';
import { EmptyState } from '../../../shared/ui/empty-state/empty-state';
import { Field, Input } from '../../../shared/ui/form/field';
import { Skeleton } from '../../../shared/ui/skeleton/skeleton';
import { ToastService } from '../../../shared/ui/toast/toast.service';
import { Icon } from '../../../shared/icon/icon';
import type { IconName } from '../../../shared/icon/icon-names';
import { RecordText } from '../record-text';
import { SummaryText } from '../summary-text';

const RATINGS = [1, 2, 3, 4, 5] as const;

/**
 * Ergebnis nach dem Training (Artboards `Ergebnis`, `ErgebnisTablet`, `ErgebnisDesktop`; docs/04 §5.8a, FA-RES-02
 * bis FA-RES-05, #67). Vollbild nach dem Speichern: Gesamtdauer als Hero-Kennzahl, aktive Zeit und Pause, Kacheln
 * mit Sätzen, Volumen bzw. Arbeitszeit und Distanz und der Planerfüllung, neue Bestleistungen als Karten, „Im
 * Vergleich zum letzten Mal“ je Übung, Kennzahlen je Übung nach Erfassungsart mit Seitenvergleich (#68), Bewertung
 * und Notiz; unten fest „Fertig“. Ab Tablet zweispaltig. Die Werte
 * kommen aus der lokalen Einheit, also auch offline; nach dem Abgleich gelten die des Servers.
 */
@Component({
  selector: 'gp-result',
  imports: [Button, EmptyState, Field, Icon, Input, RouterLink, Skeleton, TranslatePipe],
  templateUrl: './result.html',
  styleUrl: './result.scss',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class Result {
  private readonly results = inject(WorkoutResults);
  private readonly router = inject(Router);
  private readonly translate = inject(TranslateService);
  private readonly toasts = inject(ToastService);
  private readonly workouts = inject(WorkoutService);
  private readonly plans = inject(PlanService);
  private readonly library = inject(ExerciseLibraryService);
  protected readonly format = inject(FormatService);
  protected readonly records = inject(RecordText);
  protected readonly summaries = inject(SummaryText);
  protected readonly ratings = RATINGS;

  private readonly id = inject(ActivatedRoute).snapshot.paramMap.get('id') ?? '';
  protected readonly result = this.results.result(this.id);
  /** Notiz im Feld, gespeichert beim Verlassen des Felds und mit „Fertig“. */
  protected readonly note = signal<string | null>(null);

  protected readonly noteValue = computed(() => this.note() ?? this.result()?.note ?? '');
  /** Gesamtdauer als „58:24“ mit „Min.“, ab einer Stunde „1:05:30“ mit „Std.“. */
  protected readonly hours = computed(() => (this.result()?.totals.durationSeconds ?? 0) >= 3600);
  /** „Auch im Plan übernehmen?“ (#71, E-35): nur bei geänderten Zielwerten, genau einmal. */
  protected readonly proposal = signal<PlanProposal | null>(null);
  protected readonly answering = signal(false);

  constructor() {
    void this.workouts.planProposal(this.id).then((proposal) => this.proposal.set(proposal));
    // Wer die Seite ohne Antwort verlässt, wird nicht noch einmal gefragt; der Plan bleibt
    inject(DestroyRef).onDestroy(() => {
      if (this.proposal()) void this.workouts.clearPlanProposal();
    });
  }

  /**
   * „Ja“ übernimmt die geänderten Zielwerte in den Plan; „Nur für mich merken“ lässt ihn unverändert (die
   * Übungseinstellungen sind schon gespeichert). Bei einem Programm des Agenten zählt „Ja“ als manuelle Anpassung
   * (FA-PROG-19), wirksam ab #106.
   */
  protected async answer(apply: boolean): Promise<void> {
    const proposal = this.proposal();
    if (!proposal || this.answering()) return;
    this.answering.set(true);
    let key = 'workout.result.planProposal.kept';
    try {
      if (apply) {
        const plan = await this.plans.get(proposal.planId);
        const types = new Map<string, string | undefined>();
        for (const change of proposal.changes)
          types.set(
            change.exerciseId,
            (await this.library.find(change.exerciseId))?.defaultTrackingType,
          );
        const exercises = plan
          ? applyTargetChanges(plan, proposal.changes, (item) =>
              trackingTypeOf(item, types.get(item.exerciseId)),
            )
          : null;
        if (plan && exercises) {
          await this.plans.update(plan.id, { ...plan, exercises });
          key = 'workout.result.planProposal.applied';
        } else {
          key = 'workout.result.planProposal.nothing';
        }
      }
      await this.workouts.clearPlanProposal();
      this.proposal.set(null);
      this.toasts.show(this.translate.instant(key) as string);
    } finally {
      this.answering.set(false);
    }
  }

  protected rate(value: number): void {
    const current = this.result()?.rating ?? null;
    void this.results.rate(this.id, current === value ? null : value);
  }

  protected typed(event: Event): void {
    this.note.set((event.target as HTMLTextAreaElement).value);
  }

  /** Zuletzt gespeicherte Notiz; die lokale Einheit zeigt sie erst etwas später (Verlassen des Felds, dann „Fertig“). */
  private savedNote: string | null = null;

  protected async saveNote(): Promise<void> {
    const result = this.result();
    const note = this.note()?.trim();
    if (!result || note === undefined || note === (this.savedNote ?? result.note)) return;
    this.savedNote = note;
    await this.results.saveNote(this.id, note);
    this.toasts.show(this.translate.instant('workout.result.noteSaved') as string);
  }

  protected async done(): Promise<void> {
    await this.saveNote();
    await this.router.navigate(['/']);
  }

  /** „Kniebeuge durch Beinpresse, …“ (#72). */
  protected replacedText(replaced: readonly { from: string; to: string }[]): string {
    return replaced
      .map((item) => this.translate.instant('workout.result.replacedBy', item) as string)
      .join(', ');
  }

  /** „AMRAP 12:00 · 5 Runden + 12 Wdh.“, „EMOM 10 Min. · 9 Minuten erfasst“. */
  protected groupText(group: GroupResult): string {
    if (group.type === 'emom')
      return this.translate.instant('workout.result.groups.emom', {
        minutes: Math.round(group.seconds / 60),
        rounds: group.rounds,
      }) as string;
    return this.translate.instant(
      group.partialReps > 0 ? 'workout.result.groups.amrapPartial' : 'workout.result.groups.amrap',
      { time: this.format.clock(group.seconds), rounds: group.rounds, reps: group.partialReps },
    ) as string;
  }

  protected comparisonText(comparison: Comparison): string {
    if (comparison.direction === 'same' || !comparison.field || comparison.delta === undefined)
      return this.translate.instant('workout.result.same') as string;
    return this.records.delta(comparison.field, comparison.delta);
  }

  protected comparisonIcon(comparison: Comparison): IconName {
    return comparison.direction === 'up'
      ? 'arrow-up'
      : comparison.direction === 'down'
        ? 'arrow-down'
        : 'arrow-right';
  }

  /** Für Screenreader: „mehr“, „gleich“, „weniger“ vor dem Wert, das Pfeilsymbol ist nur Schmuck. */
  protected comparisonLabel(comparison: Comparison): string {
    // Bei Unterstützung ist weniger besser: „besser“ statt „mehr“
    const assist = comparison.field === 'assistKg';
    const word =
      comparison.direction === 'up'
        ? assist
          ? 'better'
          : 'more'
        : comparison.direction === 'down'
          ? assist
            ? 'worse'
            : 'less'
          : 'same';
    const text = this.translate.instant(`workout.result.${word}`) as string;
    return comparison.direction === 'same'
      ? `${comparison.exerciseName}: ${text}`
      : `${comparison.exerciseName}: ${text}, ${this.comparisonText(comparison)}`;
  }
}
