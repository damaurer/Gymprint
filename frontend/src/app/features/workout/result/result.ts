import {
  ChangeDetectionStrategy,
  Component,
  DestroyRef,
  computed,
  effect,
  inject,
  signal,
  untracked,
} from '@angular/core';
import { ActivatedRoute, Router, RouterLink } from '@angular/router';
import { TranslatePipe, TranslateService } from '@ngx-translate/core';

import { ExerciseLibraryService } from '../../../core/exercises/exercise-library.service';
import type { GymEquipment } from '../../../core/gyms/equipment';
import { questionAnswers, type QuestionAnswer } from '../../../core/gyms/equipment-upkeep';
import {
  EquipmentUpkeepService,
  type UpkeepCard,
} from '../../../core/gyms/equipment-upkeep.service';
import { FormatService } from '../../../core/format/format.service';
import { PlanService } from '../../../core/plans/plan.service';
import { trackingTypeOf } from '../../../core/plans/set-fields';
import { WorkoutService } from '../../../core/workout/workout.service';
import { applyTargetChanges, type PlanProposal } from '../../../core/workout/workout-settings';
import { trainedMuscles, type TrainedMuscle } from '../../../core/workout/trained-muscles';
import {
  WorkoutResults,
  type Comparison,
  type ExerciseResult,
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
import { TrainedMuscles } from './trained-muscles';

const RATINGS = [1, 2, 3, 4, 5] as const;

/**
 * Ergebnis nach dem Training (Artboards `Ergebnis`, `ErgebnisTablet`, `ErgebnisDesktop`; docs/04 §5.8a, FA-RES-02
 * bis FA-RES-05, #67). Vollbild nach dem Speichern: Gesamtdauer als Hero-Kennzahl, aktive Zeit und Pause, Kacheln
 * mit Sätzen, Volumen bzw. Arbeitszeit und Distanz und der Planerfüllung, neue Bestleistungen als Karten, „Im
 * Vergleich zum letzten Mal“ je Übung, Kennzahlen je Übung nach Erfassungsart mit Seitenvergleich (#68), Bewertung
 * und Notiz, nach einem Training mit Gym höchstens eine Karte „Stimmt das noch?“ bzw. „Welches Gerät?“ (#87); unten
 * fest „Fertig“. Ab Tablet zweispaltig. Die Werte
 * kommen aus der lokalen Einheit, also auch offline; nach dem Abgleich gelten die des Servers.
 */
@Component({
  selector: 'gp-result',
  imports: [
    Button,
    EmptyState,
    Field,
    Icon,
    Input,
    RouterLink,
    Skeleton,
    TrainedMuscles,
    TranslatePipe,
  ],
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
  private readonly upkeep = inject(EquipmentUpkeepService);
  /** Höchstens eine Karte zur Pflege nebenbei (#87); blockiert das Speichern nicht. */
  protected readonly upkeepCard = signal<UpkeepCard | null>(null);
  /** Danke-Text nach der Antwort (in einer Live-Region). */
  protected readonly upkeepDone = signal<string | null>(null);
  protected readonly upkeepBusy = signal(false);
  /**
   * Trainierte Muskeln für die Körperkarte (ADR 0121), aus den Muskelgruppen der Bibliothek je Übung mit Sätzen;
   * leer, solange nichts geladen ist oder keine Übung Muskelgruppen hat.
   */
  protected readonly muscles = signal<readonly TrainedMuscle[]>([]);

  constructor() {
    // Karte einmal laden, sobald die Einheit da ist
    let loaded = false;
    effect(() => {
      const result = this.result();
      if (!result || loaded) return;
      loaded = true;
      untracked(() => {
        void this.loadMuscles(result.exercises);
        void this.upkeep
          .card(result)
          .then((card) => this.upkeepCard.set(card))
          .catch(() => undefined);
      });
    });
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

  private async loadMuscles(exercises: readonly ExerciseResult[]): Promise<void> {
    const sources = await Promise.all(
      exercises.map(async (exercise) => ({
        setCount: exercise.summary.setCount,
        muscleGroups:
          (await this.library.find(exercise.exerciseId).catch(() => undefined))?.muscleGroups ?? [],
      })),
    );
    this.muscles.set(trainedMuscles(sources));
  }

  protected answers(item: GymEquipment): readonly QuestionAnswer[] {
    return questionAnswers(item);
  }

  /** „Ja“, „Defekt“, „Nicht mehr da“ bzw. „Ja, noch defekt“, „Läuft wieder“ (Klärung #23 Punkt 2). */
  protected async answerQuestion(item: GymEquipment, answer: QuestionAnswer): Promise<void> {
    if (this.upkeepBusy()) return;
    this.upkeepBusy.set(true);
    try {
      await this.upkeep.answer(item, answer);
      this.finishUpkeep('workout.result.upkeep.thanks', item.name);
    } finally {
      this.upkeepBusy.set(false);
    }
  }

  /** „Welches Gerät?“: meldet das gewählte Gerät und merkt es als zuletzt genutzt. */
  protected async chooseDevice(item: GymEquipment): Promise<void> {
    const card = this.upkeepCard();
    const result = this.result();
    if (card?.kind !== 'which' || !result || this.upkeepBusy()) return;
    this.upkeepBusy.set(true);
    try {
      await this.upkeep.chooseSkipDevice(result, card.question, item);
      this.finishUpkeep('workout.result.upkeep.whichThanks', item.name);
    } finally {
      this.upkeepBusy.set(false);
    }
  }

  /** „Überspringen“: bei „Stimmt das noch?“ 14 Tage nicht erneut zu diesem Gerät. */
  protected async skipUpkeep(): Promise<void> {
    const card = this.upkeepCard();
    if (!card) return;
    if (card.kind === 'confirm') {
      await this.upkeep.skip(card.item);
      this.finishUpkeep('workout.result.upkeep.skipped', card.item.name);
    } else {
      this.upkeepCard.set(null);
    }
  }

  private finishUpkeep(key: string, name: string): void {
    this.upkeepCard.set(null);
    this.upkeepDone.set(this.translate.instant(key, { name }) as string);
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
