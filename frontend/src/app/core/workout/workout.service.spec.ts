import { provideHttpClient } from '@angular/common/http';
import { provideHttpClientTesting } from '@angular/common/http/testing';
import { signal } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { Dexie } from 'dexie';
import { IDBFactory, IDBKeyRange } from 'fake-indexeddb';

import { AccountService } from '../auth/account.service';
import { EXERCISE_HISTORY } from '../history/exercise-insight';
import { ExerciseLibraryService } from '../exercises/exercise-library.service';
import { EXERCISE_USAGE } from '../exercises/exercise-usage';
import { INDEXED_DB, LOCAL_NOW, LocalStore, STORAGE_MANAGER } from '../offline/local-store.service';
import type { Plan } from '../plans/plan';
import { PlanService } from '../plans/plan.service';
import { PAGE_RELOAD } from '../pwa/pwa-update.service';
import { DEVICE_ID } from '../settings/device-id';
import { provideTestTranslations } from '../../../testing/translations';
import { EQUIPMENT_SETTING_ENTITY, equipmentSettingId } from '../exercises/exercise-settings';
import { ExerciseSettingsService } from '../exercises/exercise-settings.service';
import {
  ACTIVE_WORKOUT_ENTITY,
  WORKOUT_SESSION_ENTITY,
  activeSet,
  adjust,
  changeEquipmentSettings,
  completeSet,
} from './workout';
import { WEEKLY_STAT_ENTITY } from '../statistics/statistics';
import { workoutExportSection } from './workout-usage';
import { WorkoutService } from './workout.service';

const BENCH = '00000000-0000-0000-0000-00000000b001';
const ROW = '00000000-0000-0000-0000-00000000b002';

const PLAN: Plan = {
  id: 'p1',
  name: 'Push',
  origin: 'own',
  archived: false,
  tags: [],
  exercises: [
    {
      id: 'pe1',
      exerciseId: BENCH,
      sets: [
        { reps: 8, restSeconds: 90 },
        { reps: 8, restSeconds: 90 },
      ],
    },
    { id: 'pe2', exerciseId: ROW, trackingType: 'reps_bodyweight', sets: [{ reps: 12 }] },
  ],
};

function setup() {
  const factory = new IDBFactory();
  Object.assign(Dexie.dependencies, { indexedDB: factory, IDBKeyRange });
  let now = new Date('2026-11-26T08:00:00Z');
  TestBed.configureTestingModule({
    providers: [
      provideHttpClient(),
      provideHttpClientTesting(),
      provideTestTranslations(),
      { provide: INDEXED_DB, useValue: { indexedDB: factory, IDBKeyRange } },
      { provide: STORAGE_MANAGER, useValue: null },
      { provide: LOCAL_NOW, useValue: () => now },
      { provide: PAGE_RELOAD, useValue: vi.fn() },
      { provide: DEVICE_ID, useValue: 'phone' },
      {
        provide: AccountService,
        useValue: { account: signal({ id: 'p1' }), sessionExpired: signal(false) },
      },
      {
        provide: ExerciseLibraryService,
        useValue: {
          find: (id: string) =>
            Promise.resolve(
              id === BENCH
                ? {
                    id,
                    nameDe: 'Bankdrücken',
                    nameEn: 'Bench press',
                    equipment: 'barbell',
                    defaultTrackingType: 'reps_weight',
                  }
                : {
                    id,
                    nameDe: 'Rudern',
                    nameEn: 'Row',
                    equipment: 'cable',
                    defaultTrackingType: 'reps_weight',
                  },
            ),
        },
      },
    ],
  });
  return {
    store: TestBed.inject(LocalStore),
    workouts: TestBed.inject(WorkoutService),
    advance: (ms: number) => (now = new Date(now.getTime() + ms)),
  };
}

describe('WorkoutService', () => {
  afterEach(() => TestBed.resetTestingModule());

  it('startet aus dem Plan mit Namen, Erfassungsart und den letzten Werten aus der Historie', async () => {
    const { store, workouts } = setup();
    const db = await store.open('p1');
    await db!.records(WORKOUT_SESSION_ENTITY).bulkPut([
      {
        id: 'old',
        endedAt: '2026-11-01T10:00:00Z',
        exercises: [{ exerciseId: BENCH, sets: [{ weightKg: '50.0', reps: 8 }] }],
        fieldClock: {},
      },
      {
        id: 'new',
        endedAt: '2026-11-20T10:00:00Z',
        exercises: [
          {
            exerciseId: BENCH,
            sets: [
              { weightKg: 40, reps: 10, setType: 'warmup' },
              { weightKg: 57.5, reps: 8 },
              { weightKg: 57.5, reps: 7 },
            ],
          },
        ],
        fieldClock: {},
      },
    ]);

    const workout = await workouts.start(PLAN);
    expect(workout.state.exercises.map((exercise) => exercise.exerciseName)).toEqual([
      'Bankdrücken',
      'Rudern',
    ]);
    expect(workout.state.exercises[0]).toMatchObject({
      trackingType: 'reps_weight',
      equipment: 'barbell',
      planExerciseId: 'pe1',
      previous: [
        { weightKg: 57.5, reps: 8 },
        { weightKg: 57.5, reps: 7 },
      ],
    });
    expect(workout.state.exercises[1]!.trackingType).toBe('reps_bodyweight');
    // FR-26: Zielwiederholungen vor den letzten, das Gewicht ohne Ziel aus der Historie
    expect(activeSet(workout.state)?.values).toEqual({ weightKg: 57.5, reps: 8 });

    expect(await workouts.current()).toMatchObject({
      id: workout.id,
      planId: 'p1',
      planName: 'Push',
    });
    const outbox = await db!.outbox.toArray();
    expect(outbox).toHaveLength(1);
    expect(outbox[0]).toMatchObject({ entity: ACTIVE_WORKOUT_ENTITY, op: 'CREATE' });
    expect(outbox[0]!.patch).toMatchObject({
      planId: 'p1',
      expandedExerciseId: workout.state.exercises[0]!.id,
    });

    // Der Konfigurator liest dieselbe Historie
    const history = await TestBed.inject(EXERCISE_HISTORY).sessions(BENCH);
    expect(history.map((session) => session.finishedAt)).toEqual([
      '2026-11-20T10:00:00Z',
      '2026-11-01T10:00:00Z',
    ]);
    expect(history[0]!.sets[0]).toEqual({ weightKg: 40, reps: 10, warmup: true });
  });

  it('fasst nicht gesendete Stände zu einer Operation zusammen und speichert sofort lokal', async () => {
    const { store, workouts, advance } = setup();
    const db = await store.open('p1');
    const workout = await workouts.start(PLAN);
    let state = workout.state;
    for (let i = 0; i < 3; i++) {
      advance(1000);
      state = completeSet(state, `s${i}`, new Date().toISOString())!.state;
      void workouts.save(workout, state);
    }
    await workouts.settled();

    const stored = await workouts.current();
    expect(stored?.state.exercises[1]!.loggedSets.map((set) => set.id)).toEqual(['s2']);
    expect(stored?.state.currentIndex).toBe(1);
    const outbox = await db!.outbox.toArray();
    expect(outbox).toHaveLength(1);
    expect(outbox[0]!.op).toBe('CREATE');
    expect((outbox[0]!.patch!['state'] as typeof state).exercises[0]!.loggedSets).toHaveLength(2);
  });

  it('beendet mit einer Einheit und löscht das aktive Training in derselben Transaktion', async () => {
    const { store, workouts, advance } = setup();
    const db = await store.open('p1');
    const workout = await workouts.start(PLAN);
    const state = completeSet(workout.state, 's0', '2026-11-26T08:01:00.000Z')!.state;
    await workouts.save(workout, state);
    advance(30 * 60_000);

    const sessionId = await workouts.finish({ ...workout, state });
    expect(await workouts.current()).toBeNull();
    const session = await db!.records(WORKOUT_SESSION_ENTITY).get(sessionId);
    expect(session).toMatchObject({
      activeWorkoutId: workout.id,
      planName: 'Push',
      startedAt: '2026-11-26T08:00:00.000Z',
      endedAt: '2026-11-26T08:30:00.000Z',
    });
    const outbox = await db!.outbox.orderBy('seq').toArray();
    expect(outbox.map((entry) => `${entry.op} ${entry.entity}`)).toEqual([
      'CREATE active-workout',
      'CREATE workout-session',
      'DELETE active-workout',
    ]);

    // Löschschutz und Export kennen die Einheit
    const uses = await Promise.all(
      TestBed.inject(EXERCISE_USAGE).map((usage) => usage.uses(db!, BENCH)),
    );
    expect(uses.flat()).toEqual([{ area: 'workouts', names: ['Push'] }]);
    const exported = await workoutExportSection.build(db!);
    expect(exported['session']).toHaveLength(1);
    // Felder wie WorkoutDataContributor; die Herkunft kennt das Gerät erst vom Server
    expect(exported['session']?.[0]).toMatchObject({ origin: 'recorded' });
    expect(exported['session']?.[0]).toHaveProperty('planFulfillmentPercent');
    expect(exported['session']?.[0]).toHaveProperty('personalRecords');
    expect(exported['activeWorkout']).toBeUndefined();
    expect(exported['weeklyStat']).toBeUndefined();

    // Gespiegelte Wochenwerte (#77) gehen wie beim Server mit, nach Wochenbeginn
    await db!.records(WEEKLY_STAT_ENTITY).bulkPut([
      {
        id: 'w2',
        version: 0,
        weekStart: '2026-11-23',
        sessionCount: 1,
        muscleGroups: [],
        fieldClock: {},
      },
      {
        id: 'w1',
        version: 3,
        weekStart: '2026-11-16',
        sessionCount: 2,
        muscleGroups: [],
        fieldClock: {},
      },
    ]);
    const withWeeks = await workoutExportSection.build(db!);
    expect(withWeeks['weeklyStat']).toMatchObject([
      { id: 'w1', weekStart: '2026-11-16', sessionCount: 2, plannedCount: null },
      { id: 'w2', weekStart: '2026-11-23', sessionCount: 1 },
    ]);
    expect(withWeeks['weeklyStat']?.[0]).not.toHaveProperty('version');
  });

  it('beendet auch, wenn der Abgleich währenddessen eine Einstellung anlegt (Prüfung #71)', async () => {
    const { store, workouts } = setup();
    const db = await store.open('p1');
    const workout = await workouts.start(PLAN);
    const state = changeEquipmentSettings(workout.state, BENCH, [{ name: 'Bank', value: '3' }]);
    await workouts.save(workout, state);

    // Ein anderes Gerät hat für die Übung schon Geräteeinstellungen; sie kommen an, nachdem die Operationen gebildet sind
    const settings = TestBed.inject(ExerciseSettingsService);
    const original = settings.changes.bind(settings);
    const id = await equipmentSettingId('p1', BENCH);
    vi.spyOn(settings, 'changes').mockImplementationOnce(async (...args) => {
      const result = await original(...args);
      await db!.records(EQUIPMENT_SETTING_ENTITY).put({
        id,
        exerciseId: BENCH,
        gymId: null,
        entries: [{ name: 'Bank', value: '2' }],
        fieldClock: {},
      });
      return result;
    });

    const sessionId = await workouts.finish({ ...workout, state });
    expect(await db!.records(WORKOUT_SESSION_ENTITY).get(sessionId)).toBeDefined();
    expect(await workouts.current()).toBeNull();
    expect((await db!.records(EQUIPMENT_SETTING_ENTITY).get(id))?.['entries']).toEqual([
      { name: 'Bank', value: '3' },
    ]);
    const outbox = await db!.outbox.orderBy('seq').toArray();
    expect(outbox.at(-1)).toMatchObject({ entity: EQUIPMENT_SETTING_ENTITY, op: 'UPDATE' });
  });

  it('fragt nach dem Plan nur, wenn „Ja“ die Zielwerte übernehmen kann (Prüfung #71)', async () => {
    const { store, workouts } = setup();
    await store.open('p1');
    const plans = TestBed.inject(PlanService);
    const plan = (await plans.get(await plans.create(PLAN)))!;
    const finishAdjusted = async () => {
      const workout = await workouts.start(plan);
      const state = adjust(workout.state, 'reps', 10);
      const done = completeSet(state, 's1', '2026-11-26T08:01:00.000Z')!.state;
      return workouts.finish({ ...workout, state: done });
    };

    const asked = await finishAdjusted();
    expect((await workouts.planProposal(asked))?.changes).toHaveLength(1);

    // Einstellung „einseitig“: im Training Paare statt der zwei Sätze des Plans, „Ja“ könnte nichts übernehmen
    await TestBed.inject(ExerciseSettingsService).save(
      BENCH,
      { trackingType: 'reps_weight', params: { unilateral: true } },
      'configurator',
    );
    const notAsked = await finishAdjusted();
    expect(await workouts.planProposal(notAsked)).toBeNull();
  });

  it('verwirft ohne Einheit (FR-02)', async () => {
    const { store, workouts } = setup();
    const db = await store.open('p1');
    const workout = await workouts.start(PLAN);
    await workouts.discard(workout);
    expect(await workouts.current()).toBeNull();
    expect(await db!.records(WORKOUT_SESSION_ENTITY).count()).toBe(0);
  });

  describe('anderes Gerät, Ersetzen, Hinzufügen (#72)', () => {
    it('trägt beim Start die Gerätekennung ein und übernimmt mit „Hier fortsetzen“', async () => {
      const { store, workouts } = setup();
      const db = await store.open('p1');
      const started = await workouts.start(PLAN);
      expect(started.deviceId).toBe('phone');
      let entries = await db!.outbox.toArray();
      expect(entries[0]!.patch?.['deviceId']).toBe('phone');
      expect(workouts.isHere(started)).toBe(true);
      expect(workouts.isHere({ ...started, deviceId: 'tablet' })).toBe(false);
      expect(workouts.isHere({ ...started, deviceId: null })).toBe(true);

      await db!.records(ACTIVE_WORKOUT_ENTITY).update(started.id, { deviceId: 'tablet' });
      await db!.outbox.clear();
      await workouts.takeOver({ ...started, deviceId: 'tablet' });
      expect((await workouts.current())!.deviceId).toBe('phone');
      entries = await db!.outbox.toArray();
      expect(entries.at(-1)!.patch).toEqual({ deviceId: 'phone' });
    });

    it('übernimmt ein Training ohne Gerätekennung beim ersten Speichern', async () => {
      const { store, workouts } = setup();
      const db = await store.open('p1');
      const started = await workouts.start(PLAN);
      await db!.outbox.clear();
      await workouts.save({ ...started, deviceId: null }, started.state);
      expect((await db!.outbox.toArray())[0]!.patch?.['deviceId']).toBe('phone');
      await db!.outbox.clear();
      await workouts.save(started, started.state);
      expect((await db!.outbox.toArray())[0]!.patch?.['deviceId']).toBeUndefined();
    });

    it('baut hinzugefügte Übungen mit Standardsätzen und ersetzt mit den offenen Zielsätzen ohne Zielgewicht', async () => {
      const { store, workouts } = setup();
      await store.open('p1');
      const added = await workouts.addedExercises([ROW]);
      expect(added).toHaveLength(1);
      expect(added[0]).toMatchObject({ exerciseId: ROW, exerciseName: 'Rudern', added: true });
      expect(added[0]!.planExerciseId).toBeUndefined();
      expect(added[0]!.targets.length).toBeGreaterThan(0);

      const started = await workouts.start(PLAN);
      const bench = { ...started.state.exercises[0]!, targets: [{ weightKg: 80, reps: 8 }] };
      const replacement = await workouts.replacement(bench, ROW);
      expect(replacement).toMatchObject({
        exerciseId: ROW,
        exerciseName: 'Rudern',
        trackingType: 'reps_weight',
      });
      expect(replacement!.targets).toEqual([expect.objectContaining({ reps: 8 })]);
      expect(replacement!.targets[0]!.weightKg).toBeUndefined();
    });
  });
});
