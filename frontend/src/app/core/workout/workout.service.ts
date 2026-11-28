import { DOCUMENT, DestroyRef, Injectable, inject } from '@angular/core';

import { ExerciseLibraryService } from '../exercises/exercise-library.service';
import type { CurrentGym } from '../gyms/current-gym';
import { GYM_ENTITY } from '../gyms/gym';
import { resolveExercise } from '../exercises/exercise-settings';
import {
  type ExerciseSettingsOf,
  ExerciseSettingsService,
} from '../exercises/exercise-settings.service';
import type { LibraryExercise } from '../exercises/exercise-library';
import type { LocalDb } from '../offline/local-db';
import { LOCAL_NOW, LocalChangeError, LocalStore } from '../offline/local-store.service';
import { PreferencesService } from '../preferences/preferences.service';
import type { Plan, PlanExercise } from '../plans/plan';
import { newPlanExercise } from '../plans/plan-exercise';
import { PlanService } from '../plans/plan.service';
import { type GroupParams, planBlocks } from '../plans/plan-groups';
import { convertSets, isTrackingType, trackingTypeOf } from '../plans/set-fields';
import { DEVICE_ID } from '../settings/device-id';
import {
  ACTIVE_WORKOUT_ENTITY,
  WORKOUT_SESSION_ENTITY,
  type ActiveWorkout,
  type Replacement,
  type SetValues,
  type WorkoutExercise,
  openTargets,
  groupTargets,
  type WorkoutState,
  sessionPatch,
  toActiveWorkout,
} from './workout';
import { WorkoutHistory } from './workout-history';
import {
  PLAN_PROPOSAL_KEY,
  applyTargetChanges,
  candidateOf,
  settingUpdates,
  targetChanges,
  type PlanProposal,
  type TargetChange,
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
  private readonly plans = inject(PlanService);
  private readonly language = inject(PreferencesService).language;
  private readonly now = inject(LOCAL_NOW);
  /** Kennung dieses Geräts (#72): Nur hier erfasst das Training, andere Geräte bieten „Hier fortsetzen“. */
  readonly deviceId = inject(DEVICE_ID);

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
  async start(
    plan: Plan,
    gym: CurrentGym | null = null,
    program: ProgramStart | null = null,
  ): Promise<ActiveWorkout> {
    const lookups = await Promise.all(
      plan.exercises.map((item) => this.library.find(item.exerciseId)),
    );
    const ids = plan.exercises.map((item) => item.exerciseId);
    const previous = await this.history.lastValues(ids);
    const gymId = gym?.gymId ?? null;
    const settings = await this.exerciseSettings.forExercises(ids, await this.settingsGym(gymId));
    const blocks = planBlocks(plan.exercises);
    const position = new Map<string, { member: number; members: number }>();
    for (const block of blocks)
      if (block.kind === 'group')
        block.members.forEach((member, at) =>
          position.set(member.exercise.id, { member: at, members: block.members.length }),
        );
    const exercises = plan.exercises.map((item, index): WorkoutExercise => {
      const at = position.get(item.id);
      return this.build(item, lookups[index], settings.get(item.exerciseId), previous, {
        planExerciseId: item.id,
        groupId: item.groupId,
        groupType: item.groupId ? item.groupType : undefined,
        groupParams: item.groupId ? (item.groupParams as GroupParams | undefined) : undefined,
        member: at?.member ?? 0,
        members: at?.members ?? 1,
      });
    });
    const workout: ActiveWorkout = {
      id: crypto.randomUUID(),
      startedAt: this.now().toISOString(),
      planId: plan.id,
      planName: plan.name,
      state: { exercises, currentIndex: 0 },
      deviceId: this.deviceId,
      ...gymFields(gym),
      ...programFields(program),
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
          deviceId: this.deviceId,
          ...gymFields(gym),
          ...programFields(program),
        },
      }),
    );
    return workout;
  }

  /**
   * Speichert den neuen Stand (lokal sofort, übertragen über die Warteschlange). Ein Training von vor #72 ohne
   * Gerätekennung gehört danach diesem Gerät.
   */
  save(workout: ActiveWorkout, state: WorkoutState): Promise<void> {
    return this.enqueue(() =>
      this.store.write({
        entity: ACTIVE_WORKOUT_ENTITY,
        id: workout.id,
        op: 'UPDATE',
        patch: {
          state,
          expandedExerciseId: state.exercises[state.currentIndex]?.id ?? null,
          ...(workout.deviceId ? {} : { deviceId: this.deviceId }),
        },
      }),
    );
  }

  /**
   * Gymwechsel im Training (#86): neues Gym bzw. „ohne Gym“; die Prüfung der Übungen läuft danach erneut (der Hinweis
   * richtet sich nach dem Gym).
   */
  changeGym(workout: ActiveWorkout, gym: CurrentGym): Promise<void> {
    return this.enqueue(() =>
      this.store.write({
        entity: ACTIVE_WORKOUT_ENTITY,
        id: workout.id,
        op: 'UPDATE',
        patch: gymFields(gym),
      }),
    );
  }

  /** Das Training läuft auf diesem Gerät (oder ist keinem zugeordnet, vor #72). */
  isHere(workout: ActiveWorkout): boolean {
    return !workout.deviceId || workout.deviceId === this.deviceId;
  }

  /**
   * „Hier fortsetzen“ (FA-WORK-11): Dieses Gerät übernimmt das Training mit dem zuletzt übertragenen Stand. Das andere
   * Gerät erkennt es beim nächsten Abgleich und zeigt nur noch an; was es bis dahin erfasst hat, führt der Server je
   * Satz zusammen (ADR 0045).
   */
  takeOver(workout: ActiveWorkout): Promise<void> {
    return this.enqueue(() =>
      this.store.write({
        entity: ACTIVE_WORKOUT_ENTITY,
        id: workout.id,
        op: 'UPDATE',
        patch: { deviceId: this.deviceId },
      }),
    );
  }

  /**
   * Spontan hinzugefügte Übungen (#72, FA-WORK-13): Sätze aus der Übungseinstellung (Satzzahl, Pause, Art und
   * Parameter), sonst die Standardwerte der Erfassungsart; zuletzt erreichte Werte aus der Historie.
   */
  async addedExercises(
    exerciseIds: readonly string[],
    gymId: string | null = null,
  ): Promise<WorkoutExercise[]> {
    const lookups = await Promise.all(exerciseIds.map((id) => this.library.find(id)));
    const previous = await this.history.lastValues(exerciseIds);
    const settings = await this.exerciseSettings.forExercises(
      exerciseIds,
      await this.settingsGym(gymId),
    );
    const result: WorkoutExercise[] = [];
    exerciseIds.forEach((exerciseId, index) => {
      const lookup = lookups[index];
      if (!lookup) return;
      const own = settings.get(exerciseId);
      const starter = newPlanExercise(lookup);
      // Ohne Art aus dem Plan gelten Art und Satzzahl der Einstellung (`resolveExercise`)
      const item: PlanExercise = {
        id: starter.id,
        exerciseId,
        sets: own?.setting?.setCount ? [] : starter.sets,
      };
      const exercise = this.build(item, lookup, own, previous);
      result.push({
        ...exercise,
        targets: exercise.targets.length > 0 ? exercise.targets : starter.sets,
        added: true,
      });
    });
    return result;
  }

  /**
   * Die neue Übung beim Ersetzen nur für heute (#72): die offenen Zielsätze der bisherigen in der Art der neuen, ohne
   * Zielgewicht (es gehörte zur anderen Übung; vorbelegt wird aus der Historie der neuen), dazu Einstellungen und
   * Historie der neuen Übung.
   */
  async replacement(
    exercise: WorkoutExercise,
    exerciseId: string,
    gymId: string | null = null,
  ): Promise<Replacement | null> {
    const lookup = await this.library.find(exerciseId);
    if (!lookup) return null;
    const previous = await this.history.lastValues([exerciseId]);
    const own = (
      await this.exerciseSettings.forExercises([exerciseId], await this.settingsGym(gymId))
    ).get(exerciseId);
    const type = isTrackingType(lookup.defaultTrackingType)
      ? lookup.defaultTrackingType
      : exercise.trackingType;
    const open = openTargets(exercise).open.map((target) => {
      const copy = { ...target };
      delete (copy as { weightKg?: number }).weightKg;
      return copy;
    });
    const item: PlanExercise = {
      id: exercise.planExerciseId ?? crypto.randomUUID(),
      exerciseId,
      sets: open.length > 0 ? convertSets(open, type) : [],
    };
    const built = this.build(item, lookup, own, previous);
    return {
      exerciseId: built.exerciseId,
      exerciseName: built.exerciseName,
      trackingType: built.trackingType,
      equipment: built.equipment,
      params: built.params,
      timerMode: built.timerMode,
      targets: built.targets.length > 0 ? built.targets : newPlanExercise(lookup).sets,
      previous: built.previous,
      equipmentSettings: built.equipmentSettings,
      equipmentSettingsAtStart: built.equipmentSettingsAtStart,
      settingBase: built.settingBase,
    };
  }

  /**
   * Eine Übung des Trainings aus einer Planübung: Vorrang nach `resolveExercise` (#71), Name als Momentaufnahme,
   * Geräteeinstellungen, zuletzt erreichte Werte; in Gruppen die Zielsätze je Runde bzw. Minute (#70, ADR 0035).
   */
  private build(
    item: PlanExercise,
    lookup: LibraryExercise | undefined,
    own: ExerciseSettingsOf | undefined,
    previous: ReadonlyMap<string, SetValues[]>,
    plan?: {
      readonly planExerciseId: string;
      readonly groupId?: string;
      readonly groupType?: Plan['exercises'][number]['groupType'];
      readonly groupParams?: GroupParams;
      readonly member: number;
      readonly members: number;
    },
  ): WorkoutExercise {
    const resolved = resolveExercise(item, own?.setting, lookup?.defaultTrackingType);
    const entries = own?.equipment?.entries;
    const exercise: WorkoutExercise = compact({
      id: crypto.randomUUID(),
      exerciseId: item.exerciseId,
      exerciseName: this.nameOf(lookup),
      trackingType: resolved.trackingType,
      equipment: lookup?.equipment,
      params: resolved.params,
      timerMode: resolved.timerMode,
      equipmentSettings: entries && entries.length > 0 ? entries : undefined,
      equipmentSettingsAtStart: entries && entries.length > 0 ? entries : undefined,
      groupId: plan?.groupId,
      groupType: plan?.groupType,
      groupParams: plan?.groupParams,
      planExerciseId: plan?.planExerciseId,
      targets: plan?.groupId
        ? groupTargets(
            resolved.sets,
            plan.groupType ?? 'superset',
            plan.groupParams,
            plan.member,
            plan.members,
          )
        : resolved.sets,
      previous: previous.get(item.exerciseId) ?? [],
      loggedSets: [],
    });
    return { ...exercise, settingBase: candidateOf(exercise) };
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
    // Übungseinstellungen aktualisieren (FA-SET-EX-03): als eigene Operationen in derselben Transaktion wie die Einheit.
    // Legt der Abgleich zwischen Lesen und Schreiben eine Einstellung an oder entfernt sie (anderes Gerät,
    // Zusammenführen), schlägt die Transaktion fehl; dann einmal mit dem neuen Stand, damit das Beenden nicht scheitert.
    const write = async () =>
      this.store.writeAll([
        {
          entity: WORKOUT_SESSION_ENTITY,
          id,
          op: 'CREATE',
          patch: sessionPatch(workout, endedAt, correctedEnd !== undefined),
        },
        { entity: ACTIVE_WORKOUT_ENTITY, id: workout.id, op: 'DELETE' },
        ...(await this.settingChanges(workout)),
      ]);
    await this.enqueue(async () => {
      try {
        await write();
      } catch (error) {
        if (!(error instanceof LocalChangeError) || error.reason === 'reservedField') throw error;
        await write();
      }
    });
    // Rückfrage „Auch im Plan übernehmen?“ im Ergebnis, nur bei geänderten Zielwerten, die „Ja“ übernehmen kann (E-35)
    const changes = await this.applicableChanges(workout);
    const db = await this.store.database();
    if (changes.length > 0 && workout.planId) {
      const proposal: PlanProposal = { sessionId: id, planId: workout.planId, changes };
      await db.meta.put({ key: PLAN_PROPOSAL_KEY, value: proposal });
    } else {
      await db.meta.delete(PLAN_PROPOSAL_KEY);
    }
    return id;
  }

  /**
   * Geänderte Zielwerte, die sich in den Plan übernehmen lassen. Hat die Übungseinstellung Art oder Seiten gegenüber
   * dem Plan geändert (ADR 0044), passen die Sätze des Trainings nicht zu denen des Plans; dann wird nicht gefragt.
   */
  private async applicableChanges(workout: ActiveWorkout): Promise<TargetChange[]> {
    const changes = targetChanges(workout);
    if (changes.length === 0 || !workout.planId) return [];
    const plan = await this.plans.get(workout.planId);
    if (!plan) return [];
    const types = new Map<string, string | undefined>();
    for (const change of changes)
      types.set(
        change.exerciseId,
        (await this.library.find(change.exerciseId))?.defaultTrackingType,
      );
    const typeOf = (item: PlanExercise) => trackingTypeOf(item, types.get(item.exerciseId));
    return changes.filter((change) => applyTargetChanges(plan, [change], typeOf) !== null);
  }

  /** Operationen für die im Training geänderten Übungs- und Geräteeinstellungen (`settingUpdates`). */
  private async settingChanges(workout: ActiveWorkout) {
    const gymId = await this.settingsGym(workout.gymId ?? null);
    const stored = await this.exerciseSettings.forExercises(
      workout.state.exercises.map((exercise) => exercise.exerciseId),
      gymId,
    );
    // Geräteeinstellungen gelten für das Gym des Trainings (E-34)
    return this.exerciseSettings.changes(
      settingUpdates(
        workout,
        new Map([...stored].map(([exerciseId, own]) => [exerciseId, own.setting])),
      ),
      'workout',
      gymId,
    );
  }

  /**
   * Gym für Geräteeinstellungen: das Gym des Trainings, wenn der Server es kennt. Ein offline angelegtes, noch nicht
   * übertragenes Gym lehnte er ab; dann gelten und entstehen Einstellungen „ohne Gym“.
   */
  private async settingsGym(gymId: string | null): Promise<string | null> {
    if (!gymId) return null;
    const local = await (await this.store.database()).records(GYM_ENTITY).get(gymId);
    return local && local['version'] === undefined ? null : gymId;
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

/** Felder des aktiven Trainings zum Gym: Gym mit Art, „ohne Gym“ oder (ohne Angabe) nichts. */
function gymFields(
  gym: CurrentGym | null,
): Partial<Pick<ActiveWorkout, 'gymId' | 'withoutGym' | 'gymSource'>> {
  if (!gym) return {};
  if (gym.gymId) return { gymId: gym.gymId, withoutGym: false, gymSource: gym.source };
  return { gymId: null, withoutGym: true, gymSource: 'none' };
}

/** Trainingstag des Programms, aus dem das Training startet (#106). */
export interface ProgramStart {
  readonly programDayId: string;
  readonly plannedFor: string | null;
}

function programFields(
  program: ProgramStart | null,
): Partial<Pick<ActiveWorkout, 'programDayId' | 'plannedFor'>> {
  if (!program) return {};
  return { programDayId: program.programDayId, plannedFor: program.plannedFor };
}

function compact<T extends object>(value: T): T {
  return Object.fromEntries(
    Object.entries(value).filter(([, item]) => item !== undefined && item !== null),
  ) as T;
}
