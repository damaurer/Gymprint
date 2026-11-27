import { DOCUMENT, DestroyRef, Injectable, inject } from '@angular/core';

import { ExerciseLibraryService } from '../exercises/exercise-library.service';
import { resolveExercise } from '../exercises/exercise-settings';
import { ExerciseSettingsService } from '../exercises/exercise-settings.service';
import type { LibraryExercise } from '../exercises/exercise-library';
import type { LocalDb } from '../offline/local-db';
import { LOCAL_NOW, LocalStore } from '../offline/local-store.service';
import { PreferencesService } from '../preferences/preferences.service';
import type { Plan } from '../plans/plan';
import { type GroupParams, planBlocks } from '../plans/plan-groups';
import {
  ACTIVE_WORKOUT_ENTITY,
  WORKOUT_SESSION_ENTITY,
  type ActiveWorkout,
  type WorkoutExercise,
  groupTargets,
  type WorkoutState,
  sessionPatch,
  toActiveWorkout,
} from './workout';
import { WorkoutHistory } from './workout-history';
import {
  PLAN_PROPOSAL_KEY,
  candidateOf,
  settingUpdates,
  targetChanges,
  type PlanProposal,
} from './workout-settings';

/** Nachricht des Service Workers nach „Satz abschließen“ in der Benachrichtigung (`sw.ts`). */
export const WORKOUT_CHANGED_MESSAGE = 'WORKOUT_CHANGED';

/**
 * Aktives Training (#65, docs/02 §4.2): Der Stand im Gerät ist die einzige Quelle der Wahrheit. Jede Änderung geht
 * sofort über `LocalStore.write` in IndexedDB und in die Warteschlange (Entität `active-workout`); der Server ist nie im
 * kritischen Pfad (TNFA-00). Beendet wird über eine neue Einheit (`workout-session` mit `activeWorkoutId`); der
 * Server löscht dabei das aktive Training (ADR 0038).
 */
@Injectable({ providedIn: 'root' })
export class WorkoutService {
  private readonly store = inject(LocalStore);
  private readonly library = inject(ExerciseLibraryService);
  private readonly history = inject(WorkoutHistory);
  private readonly exerciseSettings = inject(ExerciseSettingsService);
  private readonly language = inject(PreferencesService).language;
  private readonly now = inject(LOCAL_NOW);

  /** Schreibvorgänge nacheinander, damit ein älterer Stand nie einen neueren überholt. */
  private queue: Promise<unknown> = Promise.resolve();

  /**
   * Das laufende Training der Person, auch von einem anderen Gerät übertragen (FR-01); `null` ohne, `undefined`,
   * solange die Datenbank nicht gelesen ist. Es gibt höchstens eins; liegen nach einem Konflikt zwei vor, gilt das
   * jüngste.
   */
  readonly active = this.store.live<ActiveWorkout | null | undefined>(
    (db) => openWorkout(db),
    undefined,
  );

  constructor() {
    // Satz aus der Pausen-Benachrichtigung (#66): Der Service Worker schrieb direkt in IndexedDB
    const container = inject(DOCUMENT).defaultView?.navigator.serviceWorker;
    const onMessage = (event: MessageEvent) => {
      const data = event.data as { type?: string; id?: unknown } | null;
      if (data?.type === WORKOUT_CHANGED_MESSAGE && typeof data.id === 'string')
        void this.store.refresh(ACTIVE_WORKOUT_ENTITY, data.id);
    };
    container?.addEventListener('message', onMessage);
    inject(DestroyRef).onDestroy(() => container?.removeEventListener('message', onMessage));
  }

  /** Liest das laufende Training direkt (z. B. vor einem Start). */
  async current(): Promise<ActiveWorkout | null> {
    return openWorkout(await this.store.database());
  }

  /**
   * Startet ein Training aus einem Plan (FA-WORK-01): Übungen mit Zielsätzen, Namen als Momentaufnahme und den
   * zuletzt erreichten Werten aus der lokalen Historie. Übungs- und Geräteeinstellungen (#71) kommen aus dem lokalen
   * Spiegel, Vorrang nach `resolveExercise`. Liefert das neue Training.
   */
  async start(plan: Plan): Promise<ActiveWorkout> {
    const lookups = await Promise.all(
      plan.exercises.map((item) => this.library.find(item.exerciseId)),
    );
    const ids = plan.exercises.map((item) => item.exerciseId);
    const previous = await this.history.lastValues(ids);
    const settings = await this.exerciseSettings.forExercises(ids);
    const blocks = planBlocks(plan.exercises);
    const position = new Map<string, { member: number; members: number }>();
    for (const block of blocks)
      if (block.kind === 'group')
        block.members.forEach((member, at) =>
          position.set(member.exercise.id, { member: at, members: block.members.length }),
        );
    const exercises = plan.exercises.map((item, index): WorkoutExercise => {
      const own = settings.get(item.exerciseId);
      const resolved = resolveExercise(item, own?.setting, lookups[index]?.defaultTrackingType);
      const entries = own?.equipment?.entries;
      const exercise: WorkoutExercise = compact({
        id: crypto.randomUUID(),
        exerciseId: item.exerciseId,
        exerciseName: this.nameOf(lookups[index]),
        trackingType: resolved.trackingType,
        equipment: lookups[index]?.equipment,
        params: resolved.params,
        timerMode: resolved.timerMode,
        equipmentSettings: entries && entries.length > 0 ? entries : undefined,
        equipmentSettingsAtStart: entries && entries.length > 0 ? entries : undefined,
        groupId: item.groupId,
        groupType: item.groupId ? item.groupType : undefined,
        groupParams: item.groupId ? (item.groupParams as GroupParams | undefined) : undefined,
        planExerciseId: item.id,
        // Gruppen (#70): Zielsätze je Runde bzw. Minute nach ADR 0035
        targets: item.groupId
          ? groupTargets(
              resolved.sets,
              item.groupType ?? 'superset',
              item.groupParams as GroupParams | undefined,
              position.get(item.id)?.member ?? 0,
              position.get(item.id)?.members ?? 1,
            )
          : resolved.sets,
        previous: previous.get(item.exerciseId) ?? [],
        loggedSets: [],
      });
      return { ...exercise, settingBase: candidateOf(exercise) };
    });
    const workout: ActiveWorkout = {
      id: crypto.randomUUID(),
      startedAt: this.now().toISOString(),
      planId: plan.id,
      planName: plan.name,
      state: { exercises, currentIndex: 0 },
    };
    await this.enqueue(() =>
      this.store.write({
        entity: ACTIVE_WORKOUT_ENTITY,
        id: workout.id,
        op: 'CREATE',
        patch: {
          startedAt: workout.startedAt,
          planId: workout.planId,
          planName: workout.planName,
          state: workout.state,
          expandedExerciseId: exercises[0]?.id ?? null,
        },
      }),
    );
    return workout;
  }

  /** Speichert den neuen Stand (lokal sofort, übertragen über die Warteschlange). */
  save(workout: ActiveWorkout, state: WorkoutState): Promise<void> {
    return this.enqueue(() =>
      this.store.write({
        entity: ACTIVE_WORKOUT_ENTITY,
        id: workout.id,
        op: 'UPDATE',
        patch: {
          state,
          expandedExerciseId: state.exercises[state.currentIndex]?.id ?? null,
        },
      }),
    );
  }

  /**
   * Beendet das Training als Einheit (FA-WORK-09). Einheit und Löschen des aktiven Trainings stehen in einer
   * Transaktion: Der Server löscht es schon beim Anlegen der Einheit, das Löschen danach ist dort „schon erledigt“,
   * hält es aber lokal gelöscht, bis alles übertragen ist. `endedAt` ist ein nach FA-RES-01 vorverlegtes Ende; es
   * wird als „Ende korrigiert“ gekennzeichnet.
   */
  async finish(workout: ActiveWorkout, correctedEnd?: string): Promise<string> {
    const id = crypto.randomUUID();
    const endedAt = correctedEnd ?? this.now().toISOString();
    // Übungseinstellungen aktualisieren (FA-SET-EX-03): als eigene Operationen in derselben Transaktion wie die Einheit
    const stored = await this.exerciseSettings.forExercises(
      workout.state.exercises.map((exercise) => exercise.exerciseId),
    );
    const settingChanges = await this.exerciseSettings.changes(
      settingUpdates(
        workout,
        new Map([...stored].map(([exerciseId, own]) => [exerciseId, own.setting])),
      ),
      'workout',
    );
    await this.enqueue(() =>
      this.store.writeAll([
        {
          entity: WORKOUT_SESSION_ENTITY,
          id,
          op: 'CREATE',
          patch: sessionPatch(workout, endedAt, correctedEnd !== undefined),
        },
        { entity: ACTIVE_WORKOUT_ENTITY, id: workout.id, op: 'DELETE' },
        ...settingChanges,
      ]),
    );
    // Rückfrage „Auch im Plan übernehmen?“ im Ergebnis, nur bei geänderten Zielwerten (E-35)
    const changes = targetChanges(workout);
    const db = await this.store.database();
    if (changes.length > 0 && workout.planId) {
      const proposal: PlanProposal = { sessionId: id, planId: workout.planId, changes };
      await db.meta.put({ key: PLAN_PROPOSAL_KEY, value: proposal });
    } else {
      await db.meta.delete(PLAN_PROPOSAL_KEY);
    }
    return id;
  }

  /** Offene Rückfrage „Auch im Plan übernehmen?“ zu dieser Einheit. */
  async planProposal(sessionId: string): Promise<PlanProposal | null> {
    const entry = await (await this.store.database()).meta.get(PLAN_PROPOSAL_KEY);
    const proposal = entry?.value as PlanProposal | undefined;
    return proposal?.sessionId === sessionId ? proposal : null;
  }

  /** Die Rückfrage ist beantwortet (oder verlassen); sie erscheint nicht noch einmal. */
  async clearPlanProposal(): Promise<void> {
    await (await this.store.database()).meta.delete(PLAN_PROPOSAL_KEY);
  }

  /** Verwirft das Training ohne Einheit (FR-01, FR-02). */
  discard(workout: ActiveWorkout): Promise<void> {
    return this.enqueue(() =>
      this.store.write({ entity: ACTIVE_WORKOUT_ENTITY, id: workout.id, op: 'DELETE' }),
    );
  }

  /** Wartet, bis alle angefangenen Schreibvorgänge abgeschlossen sind. */
  settled(): Promise<void> {
    return this.queue.then(
      () => undefined,
      () => undefined,
    );
  }

  private enqueue(write: () => Promise<unknown>): Promise<void> {
    const next = this.queue.then(write, write);
    this.queue = next.catch(() => undefined);
    return next.then(() => undefined);
  }

  private nameOf(exercise: LibraryExercise | undefined): string {
    if (!exercise) return '?';
    return (this.language() === 'de' ? exercise.nameDe : exercise.nameEn) || exercise.nameDe;
  }
}

async function openWorkout(db: LocalDb): Promise<ActiveWorkout | null> {
  const workouts = (await db.records(ACTIVE_WORKOUT_ENTITY).toArray())
    .map(toActiveWorkout)
    .sort((a, b) => b.startedAt.localeCompare(a.startedAt));
  return workouts[0] ?? null;
}

function compact<T extends object>(value: T): T {
  return Object.fromEntries(
    Object.entries(value).filter(([, item]) => item !== undefined && item !== null),
  ) as T;
}
