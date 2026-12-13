import { signal } from '@angular/core';
import { fireEvent, render, screen, within } from '@testing-library/angular';

import { ExerciseLibraryService } from '../../core/exercises/exercise-library.service';
import { ExerciseMediaService } from '../../core/exercises/exercise-media.service';
import { CurrentGymService } from '../../core/gyms/current-gym.service';
import type { GymEquipment } from '../../core/gyms/equipment';
import { EquipmentStore } from '../../core/gyms/equipment.service';
import { ProgramService } from '../../core/program/program.service';
import { EquipmentUpkeepService } from '../../core/gyms/equipment-upkeep.service';
import { ExecutabilityService } from '../../core/gyms/executability.service';
import { ConnectivityService } from '../../core/offline/connectivity.service';
import { LOCAL_NOW, LocalStore } from '../../core/offline/local-store.service';
import { DeviceSettingsService } from '../../core/settings/device-settings.service';
import { SettingsService } from '../../core/settings/settings.service';
import { RestNotificationService } from '../../core/workout/rest-notification.service';
import { RestSignalService } from '../../core/workout/rest-signal.service';
import { WakeLockService } from '../../core/workout/wake-lock.service';
import type { ActiveWorkout, WorkoutExercise, WorkoutState } from '../../core/workout/workout';
import { type MetricsExercise, bests } from '../../core/workout/metrics';
import { WorkoutHistory } from '../../core/workout/workout-history';
import { RivalService } from '../../core/rivals/rival.service';
import { WorkoutService } from '../../core/workout/workout.service';
import { VoicePackageService } from '../../core/voice/voice-package.service';
import { VoiceRecognitionService } from '../../core/voice/voice-recognition.service';
import { VoiceFeedbackService } from '../../core/voice/voice-feedback.service';
import {
  type InterpretContext,
  type Interpretation,
  VoiceInterpreterService,
} from '../../core/voice/voice-interpreter.service';
import { CoachService } from '../../core/coach/coach.service';
import { Subject } from 'rxjs';
import { SheetService } from '../../shared/ui/sheet/sheet.service';
import { expectNoA11yViolations } from '../../../testing/a11y';
import { provideTestTranslations } from '../../../testing/translations';
import { HowToSheet } from '../exercises/how-to-sheet';
import { SetEditSheet } from './set-edit-sheet';
import { TrackingTypeSheet } from '../plans/tracking-type-sheet';
import { CONFIRM_BAND_MS, Training, UNSAVED_STATE_KEY } from './training';

function exercise(
  id: string,
  name: string,
  overrides: Partial<WorkoutExercise> = {},
): WorkoutExercise {
  return {
    id,
    exerciseId: `e-${id}`,
    exerciseName: name,
    trackingType: 'reps_weight',
    equipment: 'barbell',
    targets: [
      { weightKg: 60, reps: 10 },
      { weightKg: 60, reps: 10 },
    ],
    previous: [],
    loggedSets: [],
    ...overrides,
  };
}

const WORKOUT: ActiveWorkout = {
  id: 'w1',
  startedAt: '2026-11-26T08:00:00.000Z',
  planId: 'p1',
  planName: 'Tag B · Pull',
  state: {
    exercises: [exercise('a', 'Klimmzüge'), exercise('b', 'Latzug', { targets: [{ reps: 8 }] })],
    currentIndex: 0,
  },
};

const START_NOW = Date.parse('2026-11-26T08:23:41.000Z');

/** Gerät im Gym des Trainings (#86): Kabelzug mit 5-kg-Schritten. */
const DEVICE = {
  id: 'eq-1',
  gymId: 'gym-1',
  name: 'Kabelturm',
  weightStep: 5,
  status: 'available',
  exerciseIds: [],
} as unknown as GymEquipment;

async function setup(
  workout: ActiveWorkout = WORKOUT,
  sheetResult?: unknown,
  previous: MetricsExercise[] = [],
  options: {
    logEffort?: boolean;
    logNote?: boolean;
    library?: unknown;
    readOnly?: boolean;
    service?: Record<string, unknown>;
    sheets?: unknown[];
    voice?: { listen?: boolean; offline?: boolean };
    /** Im Gym des Trainings ausführbare Übungen (#85, #86); fehlt = keine Geräte, keine Prüfung. */
    executable?: string[];
    /** Geräte im Gym des Trainings (#86, Gewichtsschritte). */
    equipment?: GymEquipment[];
    /** Gym des Programms (#109). */
    programGymId?: string;
    /** Kontrahenten-Modus eingeschaltet und frühere Einheiten je Übung (#118). */
    rivals?: { active: boolean; priorSessions?: Record<string, number> };
    /** Antwort des Sprachmodells (#113); fehlt = Grundbefehle. */
    interpret?: (context: InterpretContext) => Promise<Interpretation | null>;
    coach?: { canSend?: boolean };
    announce?: { rest?: boolean; next?: boolean };
    /** Animationen im Manifest (ADR 0118); fehlt = keine. */
    media?: boolean;
  } = {},
) {
  const clock = { now: START_NOW };
  const signals = {
    prime: vi.fn(),
    restEnded: vi.fn(),
    timerStarted: vi.fn(),
    phaseWarning: vi.fn(),
    phaseChanged: vi.fn(),
    timerEnded: vi.fn(),
  };
  const notifications = {
    shouldAsk: vi.fn().mockReturnValue(false),
    request: vi.fn().mockResolvedValue(undefined),
    decline: vi.fn(),
    showRest: vi.fn().mockResolvedValue(undefined),
    closeRest: vi.fn().mockResolvedValue(undefined),
  };
  const save = vi.fn().mockResolvedValue(undefined);
  const vibrate = vi.fn();
  const acquire = vi.fn();
  const release = vi.fn();
  const voice = fakeVoice();
  const feedback = { confirm: vi.fn(), ask: vi.fn(), announce: vi.fn() };
  const interpreter = {
    available: vi.fn(() => !!options.interpret),
    interpret: vi.fn(options.interpret ?? (() => Promise.resolve(null))),
    basicOnly: signal(!options.interpret),
  };
  const coachRun = signal<{ runId: string; phase: string; content: string } | null>(null);
  const coach = {
    canSend: signal(options.coach?.canSend ?? true),
    run: coachRun,
    send: vi.fn(() => {
      coachRun.set({ runId: 'run-1', phase: 'running', content: '' });
      return Promise.resolve(true);
    }),
  };
  const upkeep = { reportSkip: vi.fn().mockResolvedValue('none') };
  const media = {
    loaded: signal(true),
    media: vi.fn(() =>
      options.media
        ? {
            webm: '/exercise-media/ex-squat-1.webm',
            video: '/exercise-media/ex-squat-1.mp4',
            poster: '/exercise-media/ex-squat-1.webp',
            pattern: false,
          }
        : null,
    ),
    autoplay: () => false,
    preload: vi.fn().mockResolvedValue(undefined),
  };
  const open = vi.fn().mockReturnValue({ result: Promise.resolve(sheetResult), close: vi.fn() });
  const currentGym = {
    current: signal({ gymId: workout.gymId ?? null, source: workout.gymSource ?? 'none' }),
    name: signal<string | null>(null),
    detecting: signal(false),
    known: (id: string) => (id === 'gym-1' ? { id, name: 'Studio Mitte' } : null),
    openChoice: vi.fn().mockResolvedValue(undefined),
  };
  // Mehrere Sheets nacheinander (Ersetzen, dann Übungsauswahl): je Aufruf das nächste Ergebnis
  for (const value of options.sheets ?? [])
    open.mockReturnValueOnce({ result: Promise.resolve(value), close: vi.fn() });
  const result = await render(Training, {
    inputs: { workout, readOnly: options.readOnly ?? false },
    providers: [
      provideTestTranslations(),
      { provide: WorkoutService, useValue: { save, ...options.service } },
      { provide: LocalStore, useValue: { pendingChanges: signal(0) } },
      {
        provide: ConnectivityService,
        useValue: { offline: signal(options.voice?.offline ?? true) },
      },
      { provide: LOCAL_NOW, useValue: () => new Date(clock.now) },
      {
        provide: DeviceSettingsService,
        useValue: {
          vibrate,
          voiceEnabled: signal(!!options.voice),
          voiceListen: signal(options.voice?.listen ?? true),
          voiceTooSlow: signal(false),
          voiceLanguage: signal('auto'),
          announceRest: signal(options.announce?.rest ?? false),
          announceNext: signal(options.announce?.next ?? false),
        },
      },
      { provide: VoiceInterpreterService, useValue: interpreter },
      { provide: CoachService, useValue: coach },
      { provide: VoiceRecognitionService, useValue: voice },
      { provide: VoiceFeedbackService, useValue: feedback },
      { provide: VoicePackageService, useValue: { installed: signal({ version: 'v1' }) } },
      { provide: RestSignalService, useValue: signals },
      { provide: RestNotificationService, useValue: notifications },
      { provide: WakeLockService, useValue: { acquire, release } },
      { provide: SheetService, useValue: { open } },
      {
        provide: ExecutabilityService,
        useValue: {
          inMyGym: signal(null),
          executableIn: () =>
            options.executable?.map((exerciseId) => ({
              exerciseId,
              equipmentIds: (options.equipment ?? [DEVICE]).map((item) => item.id),
              anywhere: false,
            })) ?? null,
          refresh: vi.fn().mockResolvedValue(true),
        },
      },
      {
        provide: EquipmentStore,
        useValue: {
          inGym: () => (options.executable ? (options.equipment ?? [DEVICE]) : []),
          refresh: vi.fn().mockResolvedValue(true),
        },
      },
      { provide: CurrentGymService, useValue: currentGym },
      { provide: EquipmentUpkeepService, useValue: upkeep },
      { provide: ExerciseMediaService, useValue: media },
      {
        provide: ProgramService,
        useValue: {
          settings: signal(options.programGymId ? { gymId: options.programGymId } : null),
        },
      },
      {
        provide: ExerciseLibraryService,
        useValue: {
          find: vi.fn().mockResolvedValue(options.library),
          exercises: () => (options.library ? [options.library] : []),
        },
      },
      {
        provide: SettingsService,
        useValue: {
          logEffort: signal(options.logEffort ?? false),
          logNote: signal(options.logNote ?? false),
        },
      },
      {
        provide: WorkoutHistory,
        useValue: {
          bestsBefore: vi.fn().mockResolvedValue(bests(previous)),
          sessionCountsBefore: vi
            .fn()
            .mockResolvedValue(new Map(Object.entries(options.rivals?.priorSessions ?? {}))),
        },
      },
      { provide: RivalService, useValue: { active: signal(options.rivals?.active ?? false) } },
    ],
  });
  const finish = vi.fn();
  result.fixture.componentInstance.finish.subscribe(finish);
  const takeOver = vi.fn();
  result.fixture.componentInstance.takeOver.subscribe(takeOver);
  return {
    ...result,
    save,
    vibrate,
    acquire,
    release,
    open,
    finish,
    takeOver,
    clock,
    signals,
    notifications,
    voice,
    currentGym,
    feedback,
    upkeep,
    interpreter,
    coach,
    coachRun,
    media,
  };
}

/** Spracherkennung ohne Mikrofon und Worker: nur Zustände und Aufrufe (#73). */
function fakeVoice() {
  const mode = signal<'listen' | 'record' | null>(null);
  const mic = signal<'off' | 'listening' | 'recording'>('off');
  return {
    supported: true,
    engine: signal('ready'),
    mic,
    mode,
    speaking: signal(false),
    paused: signal(false),
    expectsAnswer: signal(false),
    lastText: signal<{ text: string } | null>(null),
    texts: new Subject<{ text: string; source: 'listen'; ms: number }>(),
    /** Fake-Erkennung (#74): ein erkannter Text kommt an. */
    say(text: string) {
      this.texts.next({ text, source: 'listen', ms: 0 });
    },
    available: signal(true),
    ensureEngine: vi.fn().mockResolvedValue(true),
    listen: vi.fn(() => {
      mode.set('listen');
      mic.set('listening');
    }),
    record: vi.fn(() => {
      mode.set('record');
      mic.set('recording');
    }),
    stop: vi.fn(() => {
      mode.set(null);
      mic.set('off');
    }),
  };
}

/** Die Pausenanzeige erscheint erst nach dem Bild mit dem Bestätigungsband. */
async function painted(fixture: { detectChanges(): void }): Promise<void> {
  await new Promise((resolve) => setTimeout(resolve, 50));
  fixture.detectChanges();
}

function progress(): string | null {
  return screen.getByRole('progressbar', { name: 'Fortschritt' }).getAttribute('aria-valuetext');
}

describe('Training', () => {
  it('hebt eine neue Bestleistung beim Satzabschluss hervor und markiert den Satz (FA-RES-04)', async () => {
    const previous: MetricsExercise[] = [
      {
        key: 'e-a',
        trackingType: 'reps_weight',
        sets: [{ id: 'old', weightKg: 57.5, reps: 10 }],
      },
    ];
    const { fixture, container } = await setup(WORKOUT, undefined, previous);
    await fixture.whenStable();
    fireEvent.click(screen.getByRole('button', { name: 'Satz abschließen' }));
    fixture.detectChanges();
    expect(screen.getByTestId('record-band').textContent).toContain(
      'Neue Bestleistung · Schwerstes Gewicht: 60 kg × 10',
    );
    expect(screen.getAllByTestId('set-record')).toHaveLength(1);

    // Gleicher Wert im zweiten Satz: keine weitere Bestleistung
    fireEvent.click(screen.getByRole('button', { name: 'Satz abschließen' }));
    fixture.detectChanges();
    expect(screen.queryByTestId('record-band')).toBeNull();
    await expectNoA11yViolations(container);
  });

  it('sagt bei einer Bestleistung, dass die Kontrahenten sie erfahren, nach den Regeln des Servers (#118)', async () => {
    const previous: MetricsExercise[] = [
      { key: 'e-a', trackingType: 'reps_weight', sets: [{ id: 'old', weightKg: 57.5, reps: 10 }] },
    ];
    const shared = await setup(WORKOUT, undefined, previous, {
      rivals: { active: true, priorSessions: { 'e-a': 2 } },
    });
    await shared.fixture.whenStable();
    fireEvent.click(screen.getByRole('button', { name: 'Satz abschließen' }));
    shared.fixture.detectChanges();
    expect(screen.getByTestId('record-rivals').textContent).toContain(
      'Wird deinen Kontrahenten mitgeteilt',
    );
    await expectNoA11yViolations(shared.container);
  });

  it('teilt eine Bestleistung nach nur einem früheren Training nicht mit (FR-33)', async () => {
    const previous: MetricsExercise[] = [
      { key: 'e-a', trackingType: 'reps_weight', sets: [{ id: 'old', weightKg: 57.5, reps: 10 }] },
    ];
    const few = await setup(WORKOUT, undefined, previous, {
      rivals: { active: true, priorSessions: { 'e-a': 1 } },
    });
    await few.fixture.whenStable();
    fireEvent.click(screen.getByRole('button', { name: 'Satz abschließen' }));
    few.fixture.detectChanges();
    expect(screen.getByTestId('record-band')).toBeTruthy();
    expect(screen.queryByTestId('record-rivals')).toBeNull();
  });

  it('meldet ohne frühere Einheit keine Bestleistung', async () => {
    const { fixture } = await setup();
    await fixture.whenStable();
    fireEvent.click(screen.getByRole('button', { name: 'Satz abschließen' }));
    fixture.detectChanges();
    expect(screen.queryByTestId('record-band')).toBeNull();
    expect(screen.queryByTestId('set-record')).toBeNull();
  });

  it('zeigt Kopfzeile, Fortschritt und die aktuelle Übung aufgeklappt (Artboard Training)', async () => {
    const { container, acquire } = await setup();
    expect(screen.getByRole('heading', { level: 1, name: 'Tag B · Pull' })).toBeTruthy();
    expect(screen.getByRole('timer', { name: 'Gesamtzeit' }).textContent?.trim()).toBe('23:41');
    expect(screen.getByText('Offline gesichert')).toBeTruthy();
    expect(progress()).toBe('0 von 3 Sätzen');
    expect(screen.getByRole('button', { name: /Klimmzüge/, expanded: true })).toBeTruthy();
    expect(screen.getByRole('button', { name: /Latzug/, expanded: false })).toBeTruthy();
    const active = screen.getByTestId('active-set');
    expect(within(active).getByText('Ziel 60 kg × 10')).toBeTruthy();
    expect(within(active).getByRole('spinbutton', { name: 'Gewicht' })).toHaveProperty(
      'value',
      '60',
    );
    expect(within(active).getByRole('spinbutton', { name: 'Wiederholungen' })).toHaveProperty(
      'value',
      '10',
    );
    expect(acquire).toHaveBeenCalled();
    await expectNoA11yViolations(container);
  });

  it('erfasst einen Satz mit einem Tippen, bestätigt ihn und nimmt ihn mit Rückgängig zurück', async () => {
    vi.useFakeTimers({ toFake: ['setTimeout', 'clearTimeout'] });
    try {
      const { save, vibrate, fixture } = await setup();
      fireEvent.click(screen.getByRole('button', { name: 'Satz abschließen' }));
      fixture.detectChanges();
      const band = screen.getByTestId('confirm-band');
      expect(band.textContent).toContain('Satz 1 · 60 kg × 10');
      expect(progress()).toBe('1 von 3 Sätzen');
      expect(vibrate).toHaveBeenCalledWith(40);
      expect(save).toHaveBeenCalledTimes(1);
      expect(save.mock.calls[0]![1].exercises[0].loggedSets).toHaveLength(1);
      expect(
        screen.getByRole('button', { name: /^Satz 1: 60 kg × 10 erledigt, korrigieren$/ }),
      ).toBeTruthy();

      fireEvent.click(within(band).getByRole('button', { name: 'Rückgängig' }));
      fixture.detectChanges();
      expect(screen.queryByTestId('confirm-band')).toBeNull();
      expect(progress()).toBe('0 von 3 Sätzen');
      expect(save).toHaveBeenCalledTimes(2);

      fireEvent.click(screen.getByRole('button', { name: 'Satz abschließen' }));
      vi.advanceTimersByTime(CONFIRM_BAND_MS);
      fixture.detectChanges();
      expect(screen.queryByTestId('confirm-band')).toBeNull();
    } finally {
      vi.useRealTimers();
    }
  });

  describe('Neuladen direkt nach einer Eingabe', () => {
    const later = (state: ActiveWorkout['state'], lastInputAt: string) => ({
      ...state,
      lastInputAt,
    });
    beforeEach(() => sessionStorage.removeItem(UNSAVED_STATE_KEY));
    afterEach(() => sessionStorage.removeItem(UNSAVED_STATE_KEY));

    it('merkt beim Verlassen einen Stand, dessen Schreibvorgang noch läuft', async () => {
      const { fixture, save } = await setup();
      window.dispatchEvent(new Event('pagehide'));
      // Alles geschrieben: nichts zu merken
      expect(sessionStorage.getItem(UNSAVED_STATE_KEY)).toBeNull();
      save.mockReturnValue(new Promise(() => undefined));
      fireEvent.click(screen.getByRole('button', { name: '−1 Wdh.' }));
      fixture.detectChanges();
      window.dispatchEvent(new Event('pagehide'));
      const stashed = JSON.parse(sessionStorage.getItem(UNSAVED_STATE_KEY)!);
      expect(stashed.workoutId).toBe(WORKOUT.id);
      expect(stashed.state.exercises[0].draft).toEqual({ reps: 9 });
    });

    it('übernimmt nach dem Neuladen den gemerkten neueren Stand und schreibt ihn', async () => {
      sessionStorage.setItem(
        UNSAVED_STATE_KEY,
        JSON.stringify({
          workoutId: WORKOUT.id,
          state: later(
            {
              ...WORKOUT.state,
              exercises: [
                { ...WORKOUT.state.exercises[0]!, draft: { reps: 9 } },
                WORKOUT.state.exercises[1]!,
              ],
            },
            '2026-11-26T08:20:00.000Z',
          ),
        }),
      );
      const { save } = await setup();
      const reps = within(screen.getByTestId('active-set')).getByRole('spinbutton', {
        name: 'Wiederholungen',
      });
      expect(reps).toHaveProperty('value', '9');
      expect(save.mock.calls.at(-1)![1].exercises[0].draft).toEqual({ reps: 9 });
      expect(sessionStorage.getItem(UNSAVED_STATE_KEY)).toBeNull();
    });

    it('lässt einen inzwischen neueren gelesenen Stand stehen', async () => {
      sessionStorage.setItem(
        UNSAVED_STATE_KEY,
        JSON.stringify({
          workoutId: WORKOUT.id,
          state: later(WORKOUT.state, '2026-11-26T08:10:00.000Z'),
        }),
      );
      const { save } = await setup({
        ...WORKOUT,
        state: later({ ...WORKOUT.state, currentIndex: 1 }, '2026-11-26T08:20:00.000Z'),
      });
      expect(screen.getByRole('button', { name: /Latzug/, expanded: true })).toBeTruthy();
      expect(save).not.toHaveBeenCalled();
      expect(sessionStorage.getItem(UNSAVED_STATE_KEY)).toBeNull();
    });
  });

  it('übernimmt Schnellchips und wechselt nach dem letzten Satz mit Vibration zur nächsten Übung', async () => {
    const { vibrate, fixture } = await setup();
    fireEvent.click(screen.getByRole('button', { name: '−1 Wdh.' }));
    fixture.detectChanges();
    const reps = () =>
      within(screen.getByTestId('active-set')).getByRole('spinbutton', { name: 'Wiederholungen' });
    expect(reps()).toHaveProperty('value', '9');
    fireEvent.click(screen.getByRole('button', { name: 'Satz abschließen' }));
    fixture.detectChanges();
    expect(reps()).toHaveProperty('value', '9');
    fireEvent.click(screen.getByRole('button', { name: 'Satz abschließen' }));
    fixture.detectChanges();
    expect(vibrate).toHaveBeenLastCalledWith([40, 60, 40]);
    expect(screen.getByRole('button', { name: /Latzug/, expanded: true })).toBeTruthy();
    expect(screen.getByRole('button', { name: /Klimmzüge/ }).textContent).toContain(
      '2 von 2 Sätzen',
    );

    fireEvent.click(screen.getByRole('button', { name: 'Satz abschließen' }));
    fixture.detectChanges();
    // Alles erledigt: Die Daumenzone bietet das Beenden an
    expect(screen.queryByRole('button', { name: 'Satz abschließen' })).toBeNull();
    expect(screen.getByRole('button', { name: 'Training beenden' })).toBeTruthy();
  });

  it('korrigiert einen erledigten Satz über das Sheet', async () => {
    const { open, save, fixture } = await setup(
      {
        ...WORKOUT,
        state: {
          ...WORKOUT.state,
          exercises: [
            exercise('a', 'Klimmzüge', {
              loggedSets: [
                {
                  id: 's1',
                  weightKg: 60,
                  reps: 10,
                  setType: 'normal',
                  inputMethod: 'tap',
                  completedAt: '2026-11-26T08:05:00.000Z',
                },
              ],
            }),
            WORKOUT.state.exercises[1]!,
          ],
        },
      },
      { action: 'save', values: { weightKg: 62.5, reps: 8 } },
    );
    fireEvent.click(
      screen.getByRole('button', { name: /^Satz 1: 60 kg × 10 erledigt, korrigieren$/ }),
    );
    await fixture.whenStable();
    fixture.detectChanges();
    expect(open).toHaveBeenCalledWith(
      SetEditSheet,
      expect.objectContaining({ label: 'Satz 1 korrigieren' }),
    );
    expect(
      screen.getByRole('button', { name: /^Satz 1: 62,5 kg × 8 erledigt, korrigieren$/ }),
    ).toBeTruthy();
    expect(save).toHaveBeenCalledTimes(1);
  });

  it('führt von einer aufgeklappten erledigten Übung zur nächsten offenen statt ins Leere', async () => {
    const { fixture, save } = await setup();
    fireEvent.click(screen.getByRole('button', { name: 'Satz abschließen' }));
    fireEvent.click(screen.getByRole('button', { name: 'Satz abschließen' }));
    fixture.detectChanges();
    expect(screen.getByRole('button', { name: /Latzug/, expanded: true })).toBeTruthy();

    // Erledigte Übung wieder aufklappen, um die Sätze anzusehen
    fireEvent.click(screen.getByRole('button', { name: /Klimmzüge/ }));
    fixture.detectChanges();
    expect(screen.queryByRole('button', { name: 'Satz abschließen' })).toBeNull();
    const calls = save.mock.calls.length;
    fireEvent.click(screen.getByRole('button', { name: 'Zur nächsten offenen Übung' }));
    fixture.detectChanges();
    expect(screen.getByRole('button', { name: /Latzug/, expanded: true })).toBeTruthy();
    expect(screen.getByRole('button', { name: 'Satz abschließen' })).toBeTruthy();
    expect(save).toHaveBeenCalledTimes(calls + 1);
    await expectNoA11yViolations(fixture.nativeElement);
  });

  it('meldet „Beenden“ mit dem aktuellen Stand', async () => {
    const { finish } = await setup();
    fireEvent.click(screen.getByRole('button', { name: 'Beenden' }));
    expect(finish).toHaveBeenCalledWith(WORKOUT.state);
  });

  it('übernimmt den Stand eines anderen Geräts, solange hier nichts gespeichert wird', async () => {
    const { fixture } = await setup();
    const updated: ActiveWorkout = {
      ...WORKOUT,
      state: { ...WORKOUT.state, currentIndex: 1 },
    };
    fixture.componentRef.setInput('workout', updated);
    fixture.detectChanges();
    expect(screen.getByRole('button', { name: /Latzug/, expanded: true })).toBeTruthy();
  });

  it('startet nach dem Satz die Pause aus dem Plan, verlängert sie und überspringt sie (FA-WORK-04)', async () => {
    const plan: ActiveWorkout = {
      ...WORKOUT,
      state: {
        ...WORKOUT.state,
        exercises: [
          exercise('a', 'Klimmzüge', {
            targets: [
              { weightKg: 60, reps: 10, restSeconds: 120 },
              { weightKg: 60, reps: 10 },
            ],
          }),
          WORKOUT.state.exercises[1]!,
        ],
      },
    };
    const { fixture, save, container } = await setup(plan);
    fireEvent.click(screen.getByRole('button', { name: 'Satz abschließen' }));
    await painted(fixture);
    const timer = screen.getByRole('timer', { name: 'Restzeit der Pause' });
    expect(within(timer).getByTestId('rest-countdown').textContent?.trim()).toBe('2:00');
    expect(timer.textContent).toContain('von 2:00');
    expect(screen.getByTestId('rest-next').textContent).toContain('Satz 2 · 60 kg × 10');
    expect(screen.getByTestId('rest-status').textContent).toContain('Pause gestartet');
    expect(save.mock.calls.at(-1)![1].rest).toEqual({
      startedAt: '2026-11-26T08:23:41.000Z',
      endsAt: '2026-11-26T08:25:41.000Z',
      seconds: 120,
    });
    await expectNoA11yViolations(container);

    fireEvent.click(screen.getByRole('button', { name: '+30 s: Pause verlängern' }));
    fixture.detectChanges();
    expect(screen.getByTestId('rest-countdown').textContent?.trim()).toBe('2:30');
    expect(save.mock.calls.at(-1)![1].rest.seconds).toBe(150);

    fireEvent.click(screen.getByRole('button', { name: 'Überspringen' }));
    fixture.detectChanges();
    expect(screen.queryByTestId('rest')).toBeNull();
    expect(save.mock.calls.at(-1)![1].rest).toBeUndefined();
  });

  it('meldet das Ende der Pause zum Endzeitpunkt mit Signal und Ansage (FA-WORK-07)', async () => {
    vi.useFakeTimers({ toFake: ['setTimeout', 'clearTimeout', 'setInterval', 'clearInterval'] });
    try {
      const { fixture, clock, signals } = await setup();
      fireEvent.click(screen.getByRole('button', { name: 'Satz abschließen' }));
      fixture.detectChanges();
      clock.now += 60_000;
      vi.advanceTimersByTime(60_000);
      fixture.detectChanges();
      expect(signals.prime).toHaveBeenCalled();
      // Uhr statt Zählung: Restzeit aus dem Endzeitpunkt
      expect(screen.getByTestId('rest-countdown').textContent?.trim()).toBe('0:30');
      expect(signals.restEnded).not.toHaveBeenCalled();
      clock.now += 30_000;
      vi.advanceTimersByTime(30_000);
      fixture.detectChanges();
      expect(signals.restEnded).toHaveBeenCalledTimes(1);
      expect(screen.queryByTestId('rest')).toBeNull();
      expect(screen.getByTestId('rest-status').textContent).toContain('Pause vorbei');
    } finally {
      vi.useRealTimers();
    }
  });

  it('übernimmt eine schon abgelaufene Pause still (Neuladen) und rechnet eine laufende aus der Uhr', async () => {
    const running: ActiveWorkout = {
      ...WORKOUT,
      state: {
        ...WORKOUT.state,
        rest: {
          startedAt: '2026-11-26T08:22:41.000Z',
          endsAt: '2026-11-26T08:24:11.000Z',
          seconds: 90,
        },
      },
    };
    const second = await setup(running);
    expect(screen.getByTestId('rest-countdown').textContent?.trim()).toBe('0:30');

    const expired: ActiveWorkout = {
      ...running,
      state: {
        ...running.state,
        rest: { ...running.state.rest!, endsAt: '2026-11-26T08:23:00.000Z' },
      },
    };
    second.fixture.componentRef.setInput('workout', expired);
    second.fixture.detectChanges();
    expect(screen.queryByTestId('rest')).toBeNull();
    expect(second.signals.restEnded).not.toHaveBeenCalled();
  });

  it('überspringt die Pause mit der Taste P', async () => {
    const { fixture } = await setup();
    fireEvent.click(screen.getByRole('button', { name: 'Satz abschließen' }));
    await painted(fixture);
    expect(screen.getByTestId('rest')).toBeTruthy();
    fireEvent.keyDown(document.body, { key: 'p' });
    fixture.detectChanges();
    expect(screen.queryByTestId('rest')).toBeNull();
  });

  it('fragt in der ersten Pause nach Benachrichtigungen', async () => {
    const { fixture, notifications } = await setup();
    notifications.shouldAsk.mockReturnValue(true);
    fireEvent.click(screen.getByRole('button', { name: 'Satz abschließen' }));
    await painted(fixture);
    fireEvent.click(screen.getByRole('button', { name: 'Benachrichtigungen erlauben' }));
    expect(notifications.request).toHaveBeenCalled();
  });

  it('zeigt die Pausen-Benachrichtigung nur im Hintergrund, mit vorberechnetem nächsten Stand', async () => {
    const { fixture, notifications } = await setup();
    fireEvent.click(screen.getByRole('button', { name: 'Satz abschließen' }));
    fixture.detectChanges();
    const visibility = vi.spyOn(document, 'visibilityState', 'get').mockReturnValue('hidden');
    try {
      document.dispatchEvent(new Event('visibilitychange'));
      await fixture.whenStable();
      expect(notifications.showRest).toHaveBeenCalledTimes(1);
      const notice = notifications.showRest.mock.calls[0]![0];
      expect(notice.title).toMatch(/^Pause bis \d\d:25$/);
      expect(notice.body).toBe('Nächster Satz: Klimmzüge · Satz 2 · 60 kg × 10');
      expect(notice.actionTitle).toBe('Satz abschließen');
      expect(notice.data.guard).toEqual({
        exerciseIndex: 0,
        setIndex: 1,
        restStartedAt: '2026-11-26T08:23:41.000Z',
      });
      const logged = notice.data.state.exercises[0].loggedSets;
      expect(logged).toHaveLength(2);
      expect(logged[1]).toMatchObject({ id: notice.data.setId, inputMethod: 'notification' });
      // Nach dem letzten Satz der Übung geht es mit Latzug weiter
      expect(notice.data.state.currentIndex).toBe(1);
      expect(notice.data.followUp.title).toBe('Satz 2 erfasst · 60 kg × 10');
      expect(notice.data.followUp.body).toContain('Latzug · Satz 1');
    } finally {
      visibility.mockRestore();
    }
    document.dispatchEvent(new Event('visibilitychange'));
    await fixture.whenStable();
    expect(notifications.closeRest).toHaveBeenCalled();
  });

  it('meldet nach einem Satz ohne Pause den nächsten Satz, nicht „Alle Sätze erfasst“', async () => {
    // Satz 2 hat im Plan keine Pause (wie die linke Seite einseitiger Sätze)
    const workout: ActiveWorkout = {
      ...WORKOUT,
      state: {
        ...WORKOUT.state,
        exercises: [
          exercise('a', 'Klimmzüge', {
            targets: [
              { weightKg: 60, reps: 10, restSeconds: 90 },
              { weightKg: 60, reps: 10, restSeconds: 0 },
              { weightKg: 60, reps: 10, restSeconds: 90 },
            ],
          }),
          WORKOUT.state.exercises[1]!,
        ],
      },
    };
    const { fixture, notifications } = await setup(workout);
    fireEvent.click(screen.getByRole('button', { name: 'Satz abschließen' }));
    fixture.detectChanges();
    const visibility = vi.spyOn(document, 'visibilityState', 'get').mockReturnValue('hidden');
    try {
      document.dispatchEvent(new Event('visibilitychange'));
      await fixture.whenStable();
      const notice = notifications.showRest.mock.calls[0]![0];
      expect(notice.data.restSeconds).toBe(0);
      expect(notice.data.followUp.body).toBe('Nächster Satz: Klimmzüge · Satz 3 · 60 kg × 10');
    } finally {
      visibility.mockRestore();
    }
  });

  it('erneuert die Benachrichtigung im Hintergrund, wenn sich der Stand anderswo ändert', async () => {
    const { fixture, notifications } = await setup();
    fireEvent.click(screen.getByRole('button', { name: 'Satz abschließen' }));
    fixture.detectChanges();
    await fixture.whenStable();
    const visibility = vi.spyOn(document, 'visibilityState', 'get').mockReturnValue('hidden');
    try {
      document.dispatchEvent(new Event('visibilitychange'));
      await fixture.whenStable();
      expect(notifications.showRest).toHaveBeenCalledTimes(1);

      // Anderes Gerät ändert das Gewicht des nächsten Satzes; die Pause läuft weiter
      const state = fixture.componentInstance['state']();
      const [first, second] = state.exercises;
      fixture.componentRef.setInput('workout', {
        ...WORKOUT,
        state: { ...state, exercises: [{ ...first!, draft: { weightKg: 65 } }, second!] },
      });
      fixture.detectChanges();
      await fixture.whenStable();
      expect(notifications.showRest).toHaveBeenCalledTimes(2);
      const notice = notifications.showRest.mock.calls[1]![0];
      expect(notice.data.state.exercises[0].loggedSets[1].weightKg).toBe(65);

      // Satz aus der Benachrichtigung ohne weitere Pause (Service Worker): dessen Bestätigung bleibt stehen
      notifications.closeRest.mockClear();
      const withoutRest = { ...state };
      delete (withoutRest as { rest?: unknown }).rest;
      fixture.componentRef.setInput('workout', { ...WORKOUT, state: withoutRest });
      fixture.detectChanges();
      await fixture.whenStable();
      expect(notifications.closeRest).toHaveBeenCalled();
      expect(notifications.closeRest.mock.calls.every(([keep]) => keep === true)).toBe(true);
    } finally {
      visibility.mockRestore();
    }
  });

  describe('Erfassungsarten I (#68)', () => {
    function single(overrides: Partial<WorkoutExercise>): ActiveWorkout {
      return {
        ...WORKOUT,
        state: { exercises: [exercise('a', 'Übung', overrides)], currentIndex: 0 },
      };
    }

    it('schaltet die Satzart mit einem Tippen um; ein Aufwärmsatz zählt nicht als Satz (FA-LOG-05)', async () => {
      const { fixture, save, container } = await setup(single({}));
      const toggle = () => screen.getByTestId('set-type');
      expect(toggle().getAttribute('aria-label')).toBe('Satzart: Normal. Tippen ändert sie.');
      fireEvent.click(toggle());
      fixture.detectChanges();
      expect(toggle().textContent?.trim()).toBe('Aufwärmen');
      expect(screen.getByText('Aufwärmsatz')).toBeTruthy();
      // Der Aufwärmsatz verbraucht keinen Zielsatz: Beide Arbeitssätze stehen noch als offen da
      const upcoming = () =>
        [...container.querySelectorAll('.set.upcoming .set-number')].map((item) =>
          item.textContent?.trim(),
        );
      expect(upcoming()).toEqual(['Satz 1', 'Satz 2']);
      fireEvent.click(screen.getByRole('button', { name: 'Satz abschließen' }));
      fixture.detectChanges();
      expect(screen.getByTestId('confirm-band').textContent).toContain('Aufwärmsatz · 60 kg × 10');
      expect(save.mock.calls.at(-1)![1].exercises[0].loggedSets[0].setType).toBe('warmup');
      // Danach wieder ein normaler Satz 1 von 2
      expect(toggle().textContent?.trim()).toBe('Normal');
      expect(screen.getByText('Satz 1 von 2')).toBeTruthy();
      expect(progress()).toBe('0 von 2 Sätzen');
      expect(
        screen.getByRole('button', { name: /^Aufwärmen: 60 kg × 10 erledigt, korrigieren$/ }),
      ).toBeTruthy();
      await expectNoA11yViolations(container);
    });

    it('zeigt Anstrengung und Notiz nur, wenn sie eingeschaltet sind, und speichert sie am Satz (FA-LOG-04)', async () => {
      await setup(single({}));
      expect(screen.queryByRole('group', { name: 'Anstrengung (RPE)' })).toBeNull();
      expect(screen.queryByRole('textbox', { name: 'Notiz zum Satz' })).toBeNull();
    });

    it('erfasst Anstrengung und Notiz, wenn eingeschaltet', async () => {
      const { fixture, save, container } = await setup(single({}), undefined, [], {
        logEffort: true,
        logNote: true,
      });
      const scale = screen.getByRole('group', { name: 'Anstrengung (RPE)' });
      fireEvent.click(within(scale).getByRole('button', { name: 'RPE 8,5' }));
      fixture.detectChanges();
      expect(screen.getByTestId('effort-rir').textContent?.trim()).toBe('1,5 Wdh. in Reserve');
      const note = screen.getByRole('textbox', { name: 'Notiz zum Satz' });
      fireEvent.change(note, { target: { value: ' Griff eng ' } });
      fixture.detectChanges();
      fireEvent.click(screen.getByRole('button', { name: 'Satz abschließen' }));
      fixture.detectChanges();
      expect(save.mock.calls.at(-1)![1].exercises[0].loggedSets[0]).toMatchObject({
        effort: 8.5,
        note: 'Griff eng',
      });
      // Der nächste Satz beginnt ohne Anstrengung und Notiz
      expect(
        within(screen.getByRole('group', { name: 'Anstrengung (RPE)' }))
          .getByRole('button', { name: 'RPE 8,5' })
          .getAttribute('aria-pressed'),
      ).toBe('false');
      await expectNoA11yViolations(container);
    });

    it('erfasst einseitig je Seite: „Seite abschließen“ wechselt zur rechten Seite (FA-TYPE-07)', async () => {
      const { fixture, container } = await setup(
        single({
          targets: [
            { weightKg: 20, reps: 10, side: 'left', restSeconds: 0 },
            { weightKg: 20, reps: 10, side: 'right', restSeconds: 90 },
            { weightKg: 20, reps: 10, side: 'left', restSeconds: 0 },
            { weightKg: 20, reps: 10, side: 'right', restSeconds: 90 },
          ],
        }),
      );
      const sides = screen.getByTestId('sides');
      expect(sides.querySelector('[data-side="left"]')?.getAttribute('aria-current')).toBe('step');
      expect(screen.getByText('Satz 1 von 2 · Links')).toBeTruthy();
      fireEvent.click(screen.getByRole('button', { name: 'Seite abschließen' }));
      fixture.detectChanges();
      expect(screen.getByTestId('confirm-band').textContent).toContain(
        'Satz 1 · Links · 20 kg × 10',
      );
      // Keine Pause zwischen den Seiten
      expect(screen.queryByTestId('rest')).toBeNull();
      expect(
        screen
          .getByTestId('sides')
          .querySelector('[data-side="right"]')
          ?.getAttribute('aria-current'),
      ).toBe('step');
      expect(screen.getByRole('button', { name: /Übung/, expanded: true }).textContent).toContain(
        '0 von 2',
      );
      fireEvent.click(screen.getByRole('button', { name: 'Satz abschließen' }));
      fixture.detectChanges();
      await painted(fixture);
      expect(screen.getByTestId('rest')).toBeTruthy();
      expect(
        screen.getByRole('button', { name: /^Satz 1 · Rechts: 20 kg × 10 erledigt, korrigieren$/ }),
      ).toBeTruthy();
      await expectNoA11yViolations(container);
    });

    it('beendet beim Wechsel der Art nach der linken Seite erst den Satz in der bisherigen Art (FA-TYPE-03)', async () => {
      const { fixture, save } = await setup(
        single({
          targets: [
            { weightKg: 20, reps: 10, side: 'left', restSeconds: 0 },
            { weightKg: 20, reps: 10, side: 'right', restSeconds: 90 },
            { weightKg: 20, reps: 10, side: 'left', restSeconds: 0 },
            { weightKg: 20, reps: 10, side: 'right', restSeconds: 90 },
          ],
        }),
        { type: 'reps_weight', unilateral: false },
        [],
        {
          library: {
            id: 'e-a',
            defaultTrackingType: 'reps_weight',
            trackingTypes: ['reps_weight'],
          },
        },
      );
      fireEvent.click(screen.getByRole('button', { name: 'Seite abschließen' }));
      fixture.detectChanges();
      fireEvent.click(screen.getByTestId('change-type'));
      await fixture.whenStable();
      fixture.detectChanges();
      const exercises = save.mock.calls.at(-1)![1].exercises;
      expect(exercises).toHaveLength(2);
      expect(exercises[1].targets).toEqual([{ weightKg: 20, reps: 10, restSeconds: 90 }]);
      // Die rechte Seite ist weiter dran, die Ansage sagt, wann die neue Art gilt
      expect(screen.getByText('Satz 1 von 1 · Rechts')).toBeTruthy();
      expect(screen.getByText(/^Erst noch die rechte Seite, danach /)).toBeTruthy();
    });

    it('zeigt bei Körpergewicht Wiederholungen groß und das Zusatzgewicht eingeklappt, bei Unterstützung das Unterstützungsgewicht', async () => {
      const { fixture } = await setup(
        single({
          trackingType: 'reps_bodyweight',
          equipment: 'bodyweight',
          targets: [{ reps: 12 }],
        }),
      );
      const active = screen.getByTestId('active-set');
      expect(within(active).queryByRole('spinbutton', { name: 'Zusatzgewicht' })).toBeNull();
      fireEvent.click(within(active).getByRole('button', { name: '+ Zusatzgewicht' }));
      fixture.detectChanges();
      expect(within(active).getByRole('spinbutton', { name: 'Zusatzgewicht' })).toBeTruthy();
      fixture.destroy();
    });

    it('beschriftet bei Unterstützung das Gewicht als Unterstützung', async () => {
      await setup(
        single({
          trackingType: 'reps_assisted',
          equipment: 'machine',
          targets: [{ weightKg: 25, reps: 8 }],
        }),
      );
      const active = screen.getByTestId('active-set');
      expect(within(active).getByRole('spinbutton', { name: 'Unterstützung' })).toHaveProperty(
        'value',
        '25',
      );
      expect(within(active).getByText('Ziel 8 Wdh. · 25 kg Unterstützung')).toBeTruthy();
    });

    it('wechselt die Erfassungsart dieser Übung mit dem Sheet, nur unter den erlaubten Arten (FA-TYPE-03)', async () => {
      const { open, fixture, save } = await setup(
        single({}),
        { type: 'reps_assisted', unilateral: false },
        [],
        {
          library: {
            id: 'e-a',
            defaultTrackingType: 'reps_weight',
            trackingTypes: ['reps_weight', 'reps_assisted'],
          },
        },
      );
      fireEvent.click(screen.getByTestId('change-type'));
      await fixture.whenStable();
      fixture.detectChanges();
      expect(open).toHaveBeenCalledWith(
        TrackingTypeSheet,
        expect.objectContaining({
          data: expect.objectContaining({
            types: ['reps_weight', 'reps_assisted'],
            current: 'reps_weight',
            note: 'workout.type.note',
          }),
        }),
      );
      expect(save.mock.calls.at(-1)![1].exercises[0].trackingType).toBe('reps_assisted');
      expect(
        within(screen.getByTestId('active-set')).getByRole('spinbutton', { name: 'Unterstützung' }),
      ).toBeTruthy();
    });
  });

  describe('Ausführung im Training (ADR 0118)', () => {
    const SQUAT = {
      id: 'e-a',
      slug: 'ex-squat',
      movementPattern: 'squat',
      equipment: 'barbell',
      descriptionDe: 'Füße schulterbreit, Rücken gerade.',
      descriptionEn: null,
      defaultTrackingType: 'reps_weight',
      trackingTypes: ['reps_weight'],
    };

    it('zeigt neben der aktuellen Übung den Clip und öffnet die Ausführung groß mit Beschreibung', async () => {
      const { fixture, open, container } = await setup(WORKOUT, undefined, [], {
        library: SQUAT,
        media: true,
      });
      await fixture.whenStable();
      fixture.detectChanges();
      const howTo = screen.getByTestId('how-to');
      expect(within(howTo).getByLabelText('Animation der Übung Klimmzüge')).toBeTruthy();
      // Nur die aktuelle Übung zeigt ihren Clip
      expect(screen.getAllByTestId('how-to')).toHaveLength(1);
      fireEvent.click(screen.getByRole('button', { name: 'Ausführung ansehen: Klimmzüge' }));
      expect(open).toHaveBeenCalledWith(
        HowToSheet,
        expect.objectContaining({
          data: {
            exercise: SQUAT,
            name: 'Klimmzüge',
            description: 'Füße schulterbreit, Rücken gerade.',
          },
        }),
      );
      await expectNoA11yViolations(container);
    });

    it('lädt die Animationen aller Übungen der Einheit beim Start vorab', async () => {
      const { fixture, media } = await setup(WORKOUT, undefined, [], {
        library: SQUAT,
        media: true,
      });
      await fixture.whenStable();
      expect(media.preload).toHaveBeenCalledTimes(1);
      expect(media.preload).toHaveBeenCalledWith([SQUAT, SQUAT]);
    });

    it('lässt die Zeile weg, wenn die Übung nicht in der Bibliothek steht', async () => {
      const { fixture } = await setup(WORKOUT, undefined, [], { media: true });
      await fixture.whenStable();
      fixture.detectChanges();
      expect(screen.queryByTestId('how-to')).toBeNull();
    });
  });

  describe('Timer von Halten, Intervall und Ausdauer (#69)', () => {
    function timed(overrides: Partial<WorkoutExercise>): ActiveWorkout {
      return {
        ...WORKOUT,
        startedAt: new Date(START_NOW - 60_000).toISOString(),
        state: { exercises: [exercise('t', 'Zeitübung', overrides)], currentIndex: 0 },
      };
    }

    /** Uhr vorstellen und wie nach dem Entsperren prüfen lassen (Sichtbarkeit wechselt). */
    function advance(clock: { now: number }, fixture: { detectChanges(): void }, ms: number): void {
      clock.now += ms;
      document.dispatchEvent(new Event('visibilitychange'));
      fixture.detectChanges();
    }

    const INTERVAL = timed({
      trackingType: 'interval',
      targets: [{ durationSeconds: 40, restSeconds: 20, rounds: 10 }],
    });

    it('lässt ein Intervall 40/20 × 10 mit Phasen durchlaufen, auch über eine Bildschirmsperre', async () => {
      const { fixture, clock, signals, save, container } = await setup(INTERVAL);
      expect(screen.getByTestId('interval-plan').textContent).toContain(
        'Arbeit 0:40 · Pause 0:20 · 10 Runden',
      );
      fireEvent.click(screen.getByRole('button', { name: 'Start' }));
      fixture.detectChanges();
      expect(signals.prime).toHaveBeenCalled();
      expect(signals.timerStarted).toHaveBeenCalledTimes(1);
      expect(screen.getByTestId('interval-phase').textContent).toContain('Arbeit');
      expect(screen.getByTestId('interval-time').textContent?.trim()).toBe('0:40');
      expect(screen.getByTestId('interval-round').textContent).toContain('Runde 1 von 10');
      await expectNoA11yViolations(container);

      // 3 Sekunden vor dem Wechsel die Ankündigung, dann der Wechsel mit Ton, Vibration und Text
      advance(clock, fixture, 37_500);
      expect(signals.phaseWarning).toHaveBeenCalledTimes(1);
      advance(clock, fixture, 2_600);
      expect(signals.phaseChanged).toHaveBeenCalledWith('rest');
      expect(screen.getByTestId('interval-phase').textContent).toContain('Pause');
      expect(screen.getByTestId('rest-status').textContent).toContain('Pause · Runde 1 von 10');

      // Bildschirm gesperrt: verpasste Wechsel werden nachgeholt, nicht nachgespielt
      advance(clock, fixture, 305_000 - 40_100);
      expect(signals.phaseChanged).toHaveBeenCalledTimes(1);
      expect(screen.getByTestId('interval-round').textContent).toContain('Runde 6 von 10');
      expect(screen.getByTestId('interval-phase').textContent).toContain('Arbeit');

      // Lange nach dem Ende zurück: Der Satz steht mit allen Runden und dem berechneten Ende, ohne Signal
      advance(clock, fixture, 600_000);
      expect(signals.timerEnded).not.toHaveBeenCalled();
      const state = save.mock.calls.at(-1)![1];
      expect(state.timer).toBeUndefined();
      expect(state.exercises[0].loggedSets).toEqual([
        expect.objectContaining({
          rounds: 10,
          durationSeconds: 40,
          startedAt: new Date(START_NOW).toISOString(),
          completedAt: new Date(START_NOW + 580_000).toISOString(),
        }),
      ]);
      expect(screen.getByTestId('confirm-band').textContent).toContain('10 Runden · 40 s');
    });

    it('beendet ein Intervall vorzeitig mit den vollständigen Runden und kann pausieren', async () => {
      const { fixture, clock, save } = await setup(INTERVAL);
      fireEvent.click(screen.getByRole('button', { name: 'Start' }));
      fixture.detectChanges();
      advance(clock, fixture, 130_000); // Runde 3, Arbeit
      fireEvent.click(screen.getByRole('button', { name: 'Pause' }));
      fixture.detectChanges();
      expect(screen.getByTestId('interval-phase').textContent).toContain('Angehalten');
      advance(clock, fixture, 60_000); // Pausiert: Die Zeit steht
      expect(screen.getByTestId('interval-round').textContent).toContain('Runde 3 von 10');
      fireEvent.click(screen.getByRole('button', { name: 'Weiter' }));
      fixture.detectChanges();
      advance(clock, fixture, 5_000);
      fireEvent.click(screen.getByRole('button', { name: 'Satz beenden' }));
      fixture.detectChanges();
      const set = save.mock.calls.at(-1)![1].exercises[0].loggedSets[0];
      expect(set).toEqual(expect.objectContaining({ rounds: 2, durationSeconds: 40 }));
      expect(set.completedAt).toBe(new Date(START_NOW + 195_000).toISOString());
    });

    it('erfasst eine Plank als Halten auf Zeit mit Countdown, Ende von selbst und Pause danach', async () => {
      const { fixture, clock, signals, save } = await setup(
        timed({
          trackingType: 'hold_time',
          targets: [
            { durationSeconds: 45, restSeconds: 60 },
            { durationSeconds: 45, restSeconds: 60 },
          ],
          previous: [{ durationSeconds: 40 }],
        }),
      );
      expect(screen.getByText('Letztes Mal 0:40')).toBeTruthy();
      expect(screen.getByRole('button', { name: 'Countdown' }).getAttribute('aria-pressed')).toBe(
        'true',
      );
      fireEvent.click(screen.getByRole('button', { name: 'Start' }));
      fixture.detectChanges();
      expect(screen.getByTestId('hold-time').textContent?.trim()).toBe('0:45');
      advance(clock, fixture, 31_000);
      expect(screen.getByTestId('hold-time').textContent?.trim()).toBe('0:14');
      advance(clock, fixture, 14_100);
      expect(signals.timerEnded).toHaveBeenCalledTimes(1);
      const state = save.mock.calls.at(-1)![1];
      expect(state.exercises[0].loggedSets[0]).toEqual(
        expect.objectContaining({ durationSeconds: 45, setType: 'normal' }),
      );
      expect(state.rest.seconds).toBe(60);
    });

    it('hält mit der Stoppuhr bis „Stopp“', async () => {
      const { fixture, clock, save } = await setup(
        timed({ trackingType: 'hold_time', targets: [{ durationSeconds: 30 }] }),
      );
      fireEvent.click(screen.getByRole('button', { name: 'Stoppuhr' }));
      fixture.detectChanges();
      fireEvent.click(screen.getByRole('button', { name: 'Start' }));
      fixture.detectChanges();
      advance(clock, fixture, 52_400);
      expect(screen.getByTestId('hold-time').textContent?.trim()).toBe('0:52');
      fireEvent.click(screen.getByRole('button', { name: 'Stopp' }));
      fixture.detectChanges();
      expect(save.mock.calls.at(-1)![1].exercises[0].loggedSets[0].durationSeconds).toBe(52);
    });

    it('erfasst ein Laufband als Ausdauer mit Dauer, Distanz und Herzfrequenz', async () => {
      const { fixture, clock, save, signals } = await setup(
        timed({
          trackingType: 'endurance',
          targets: [{ durationSeconds: 600, distanceMeters: 2000 }],
        }),
      );
      fireEvent.click(screen.getByRole('button', { name: 'Start' }));
      fixture.detectChanges();
      advance(clock, fixture, 600_500);
      expect(screen.getByTestId('endurance-time').textContent?.trim()).toBe('10:00');
      // Ziel erreicht: Signal, der Timer läuft weiter bis „Beenden“
      expect(signals.timerEnded).toHaveBeenCalledTimes(1);
      const active = screen.getByTestId('active-set');
      const distance = within(active).getByRole('spinbutton', { name: 'Distanz' });
      fireEvent.focus(distance);
      fireEvent.input(distance, { target: { value: '2150' } });
      fireEvent.blur(distance);
      const pulse = within(active).getByRole('spinbutton', { name: 'Herzfrequenz' });
      fireEvent.focus(pulse);
      fireEvent.input(pulse, { target: { value: '148' } });
      fireEvent.blur(pulse);
      fixture.detectChanges();
      advance(clock, fixture, 60_000);
      fireEvent.click(screen.getByRole('button', { name: 'Satz beenden' }));
      fixture.detectChanges();
      expect(save.mock.calls.at(-1)![1].exercises[0].loggedSets[0]).toEqual(
        expect.objectContaining({ durationSeconds: 660, distanceMeters: 2150, heartRate: 148 }),
      );
    });

    it('nimmt bei „Beenden“ den laufenden Timer als Satz mit, lässt ihn hier aber weiterlaufen', async () => {
      const { fixture, clock, finish, save } = await setup(
        timed({ trackingType: 'endurance', targets: [{ durationSeconds: 1800 }] }),
      );
      fireEvent.click(screen.getByRole('button', { name: 'Start' }));
      fixture.detectChanges();
      advance(clock, fixture, 300_000);
      const saves = save.mock.calls.length;
      fireEvent.click(screen.getByRole('button', { name: 'Beenden' }));
      fixture.detectChanges();
      const emitted = finish.mock.calls.at(-1)![0];
      expect(emitted.timer).toBeUndefined();
      expect(emitted.exercises[0].loggedSets).toEqual([
        expect.objectContaining({ durationSeconds: 300 }),
      ]);
      // „Weiter trainieren“ im Dialog: Der Lauf geht weiter, nichts wurde hier schon erfasst
      expect(save).toHaveBeenCalledTimes(saves);
      advance(clock, fixture, 60_000);
      expect(screen.getByTestId('endurance-time').textContent?.trim()).toBe('6:00');
      expect(screen.getByRole('button', { name: 'Satz beenden' })).toBeTruthy();
    });

    it('erfasst ohne Timer mit den vorbelegten Werten', async () => {
      const { fixture, save } = await setup(
        timed({ trackingType: 'hold_time', targets: [{ durationSeconds: 45 }] }),
      );
      fireEvent.click(screen.getByRole('button', { name: 'Ohne Timer erfassen' }));
      fixture.detectChanges();
      const set = save.mock.calls.at(-1)![1].exercises[0].loggedSets[0];
      expect(set.durationSeconds).toBe(45);
      expect(set.startedAt).toBeUndefined();
    });
  });

  describe('Supersätze, Zirkel, AMRAP und EMOM (#70)', () => {
    function advance(clock: { now: number }, fixture: { detectChanges(): void }, ms: number): void {
      clock.now += ms;
      document.dispatchEvent(new Event('visibilitychange'));
      fixture.detectChanges();
    }

    function grouped(
      type: 'superset' | 'amrap' | 'emom',
      params: Record<string, number>,
      targets: WorkoutExercise['targets'][],
    ): ActiveWorkout {
      return {
        ...WORKOUT,
        startedAt: new Date(START_NOW - 60_000).toISOString(),
        state: {
          exercises: [
            exercise('a', 'Bankdrücken', {
              groupId: 'g1',
              groupType: type,
              groupParams: params,
              targets: targets[0]!,
            }),
            exercise('b', 'Rudern', {
              groupId: 'g1',
              groupType: type,
              groupParams: params,
              targets: targets[1]!,
            }),
            exercise('c', 'Seitheben', { targets: [{ weightKg: 8, reps: 12 }] }),
          ],
          currentIndex: 0,
        },
      };
    }

    it('wechselt im Supersatz nach jedem Satz die Übung und pausiert erst nach der Runde', async () => {
      const three = [
        { weightKg: 60, reps: 10, restSeconds: 60 },
        { weightKg: 60, reps: 10, restSeconds: 60 },
        { weightKg: 60, reps: 10, restSeconds: 60 },
      ];
      const { fixture, container, save } = await setup(
        grouped('superset', { rounds: 3, restAfterSeconds: 90 }, [three, three]),
      );
      expect(screen.getByTestId('group-title').textContent).toContain('Supersatz · Runde 1 von 3');
      const members = screen.getAllByTestId('group-member');
      expect(members.map((member) => member.getAttribute('aria-current'))).toEqual(['step', null]);
      await expectNoA11yViolations(container);

      for (let round = 1; round <= 3; round++) {
        fireEvent.click(screen.getByRole('button', { name: 'Satz abschließen' }));
        fixture.detectChanges();
        await painted(fixture);
        // Nach der ersten Übung keine Pause, die zweite ist dran
        expect(screen.queryByTestId('rest')).toBeNull();
        expect(save.mock.calls.at(-1)![1].currentIndex).toBe(1);
        fireEvent.click(screen.getByRole('button', { name: 'Satz abschließen' }));
        fixture.detectChanges();
        await painted(fixture);
        const state = save.mock.calls.at(-1)![1];
        if (round < 3) {
          // Nach der Runde die Pause der Gruppe und zurück zur ersten Übung
          expect(state.rest?.seconds).toBe(90);
          expect(state.currentIndex).toBe(0);
          expect(screen.getByTestId('group-title').textContent).toContain(
            `Runde ${round + 1} von 3`,
          );
        } else {
          // Gruppe fertig: weiter zur nächsten Übung, Pause nach der Gruppe
          expect(state.rest?.seconds).toBe(90);
          expect(state.currentIndex).toBe(2);
        }
      }
      const state = save.mock.calls.at(-1)![1];
      expect(state.exercises[0].loggedSets.map((set: { round: number }) => set.round)).toEqual([
        1, 2, 3,
      ]);
    });

    it('erfasst im AMRAP Runden und die angefangene Runde, signalisiert das Ende', async () => {
      const { fixture, clock, signals, save, container } = await setup(
        grouped('amrap', { timeCapSeconds: 720, restAfterSeconds: 120 }, [
          [{ weightKg: 40, reps: 10 }],
          [{ weightKg: 30, reps: 12 }],
        ]),
      );
      expect(screen.getByTestId('group-title').textContent).toContain('AMRAP · 12:00');
      expect(screen.getByTestId('round-panel').textContent).toContain(
        'So viele Runden wie möglich in 12:00',
      );
      fireEvent.click(screen.getByRole('button', { name: 'Start' }));
      fixture.detectChanges();
      expect(signals.timerStarted).toHaveBeenCalledTimes(1);
      expect(screen.getByTestId('round-clock').textContent?.trim()).toBe('12:00');
      await expectNoA11yViolations(container);

      for (let round = 1; round <= 5; round++) {
        advance(clock, fixture, 120_000);
        // Enter wie „Runde fertig“
        fireEvent.keyDown(document.body, { key: 'Enter' });
        fixture.detectChanges();
        expect(screen.getByTestId('confirm-band').textContent).toContain(`Runde ${round} erfasst`);
      }
      expect(screen.getByTestId('round-headline').textContent).toContain('5 Runden fertig');
      expect(screen.getByTestId('round-clock').textContent?.trim()).toBe('2:00');

      // Rückgängig nimmt die ganze Runde zurück, dann noch einmal
      fireEvent.click(screen.getByRole('button', { name: 'Rückgängig' }));
      fixture.detectChanges();
      expect(screen.getByTestId('round-headline').textContent).toContain('4 Runden fertig');
      fireEvent.click(screen.getByRole('button', { name: 'Runde fertig' }));
      fixture.detectChanges();

      advance(clock, fixture, 120_000);
      expect(signals.timerEnded).toHaveBeenCalledTimes(1);
      expect(screen.getByTestId('round-panel').textContent).toContain('Zeit vorbei');
      const plus = within(screen.getByTestId('round-panel')).getByRole('button', {
        name: 'Bankdrücken um 1 Wdh. erhöhen',
      });
      for (let i = 0; i < 6; i++) fireEvent.click(plus);
      fixture.detectChanges();
      fireEvent.click(screen.getByRole('button', { name: 'Ergebnis speichern' }));
      fixture.detectChanges();
      await painted(fixture);

      const state = save.mock.calls.at(-1)![1];
      expect(state.roundClock).toBeUndefined();
      expect(state.exercises[0].groupDone).toBe(true);
      expect(state.exercises[0].loggedSets).toHaveLength(6);
      expect(state.exercises[0].loggedSets.at(-1)).toEqual(
        expect.objectContaining({ reps: 6, round: 6, partial: true, weightKg: 40 }),
      );
      expect(state.exercises[1].loggedSets).toHaveLength(5);
      expect(state.rest?.seconds).toBe(120);
      expect(state.currentIndex).toBe(2);
      expect(screen.getByTestId('confirm-band').textContent).toContain(
        'AMRAP gespeichert · 5 Runden + 6 Wdh.',
      );
    });

    it('signalisiert im EMOM jede Minute, wechselt die Übung und schließt am Ende von selbst ab', async () => {
      const { fixture, clock, signals, save } = await setup(
        grouped('emom', { minutes: 4 }, [
          [
            { weightKg: 60, reps: 5 },
            { weightKg: 60, reps: 5 },
          ],
          [{ reps: 8 }, { reps: 8 }],
        ]),
      );
      fireEvent.click(screen.getByRole('button', { name: 'Start' }));
      fixture.detectChanges();
      expect(screen.getByTestId('group-title').textContent).toContain('EMOM · Minute 1 von 4');
      expect(screen.getByTestId('round-headline').textContent).toContain('Bankdrücken');
      fireEvent.click(screen.getByRole('button', { name: 'Minute geschafft' }));
      fixture.detectChanges();
      expect(screen.getByTestId('round-panel').textContent).toContain(
        'Pause bis zur nächsten Minute',
      );

      // Ankündigung und Wechsel zur vollen Minute
      advance(clock, fixture, 57_500);
      expect(signals.phaseWarning).toHaveBeenCalled();
      advance(clock, fixture, 2_600);
      expect(signals.phaseChanged).toHaveBeenCalledWith('work');
      expect(screen.getByTestId('group-title').textContent).toContain('Minute 2 von 4');
      expect(screen.getByTestId('round-headline').textContent).toContain('Rudern');
      // Wiederholungen der Minute anpassen
      fireEvent.click(
        within(screen.getByTestId('round-panel')).getByRole('button', {
          name: /verringern/,
        }),
      );
      fireEvent.click(screen.getByRole('button', { name: 'Minute geschafft' }));
      fixture.detectChanges();
      expect(save.mock.calls.at(-1)![1].exercises[1].loggedSets[0]).toEqual(
        expect.objectContaining({ reps: 7, round: 2 }),
      );

      // Minute 3 verpasst, danach das Ende: Abschluss von selbst
      advance(clock, fixture, 200_000);
      const state = save.mock.calls.at(-1)![1];
      expect(state.roundClock).toBeUndefined();
      expect(state.exercises[0].groupDone).toBe(true);
      expect(state.currentIndex).toBe(2);
      expect(screen.getByTestId('confirm-band').textContent).toContain(
        'EMOM gespeichert · 2 von 4 Minuten',
      );
    });

    it('stellt nach dem Neuladen mitten im AMRAP Uhr und Runde wieder her', async () => {
      const base = grouped('amrap', { timeCapSeconds: 720 }, [[{ reps: 10 }], [{ reps: 12 }]]);
      const startedAt = new Date(START_NOW - 300_000).toISOString();
      const logged = (id: string, round: number) => ({
        id,
        reps: 10,
        setType: 'normal' as const,
        inputMethod: 'tap' as const,
        completedAt: startedAt,
        round,
      });
      const workout: ActiveWorkout = {
        ...base,
        state: {
          ...base.state,
          exercises: base.state.exercises.map((item, index) =>
            index < 2
              ? { ...item, loggedSets: [logged(`${item.id}1`, 1), logged(`${item.id}2`, 2)] }
              : item,
          ),
          currentIndex: 1,
          roundClock: { groupId: 'g1', startedAt },
        },
      };
      await setup(workout);
      expect(screen.getByTestId('round-clock').textContent?.trim()).toBe('7:00');
      expect(screen.getByTestId('round-panel').textContent).toContain('Runde 3 läuft');
      expect(screen.getByRole('button', { name: 'Runde fertig' })).toBeTruthy();
    });
  });

  describe('Überspringen, Ersetzen, Hinzufügen und anderes Gerät (#72)', () => {
    it('überspringt eine Übung mit Grund über das Sheet und bietet „Doch trainieren“', async () => {
      const { fixture, open, save, upkeep } = await setup(WORKOUT, { reason: 'equipment_busy' });
      fireEvent.click(screen.getByRole('button', { name: 'Klimmzüge überspringen' }));
      await fixture.whenStable();
      fixture.detectChanges();
      expect(open.mock.calls[0]![1].data).toEqual({ name: 'Klimmzüge' });
      // Den Grund prüft die Pflege nebenbei (#87): nur „defekt“ und „nicht vorhanden“ melden ein Gerät
      expect(upkeep.reportSkip).toHaveBeenCalledWith(null, 'e-a', 'equipment_busy');
      const saved = save.mock.calls.at(-1)![1];
      expect(saved.exercises[0].skipped).toMatchObject({ reason: 'equipment_busy' });
      expect(saved.currentIndex).toBe(1);
      // Kennzeichen als Text an der Übung
      expect(screen.getAllByTestId('exercise-status')[0]!.textContent).toContain(
        'Übersprungen · Gerät belegt',
      );
      fireEvent.click(screen.getByRole('button', { name: /Klimmzüge/, expanded: false }));
      fixture.detectChanges();
      fireEvent.click(screen.getByRole('button', { name: 'Doch trainieren' }));
      expect(save.mock.calls.at(-1)![1].exercises[0].skipped).toBeUndefined();
    });

    it('ersetzt eine Übung nur für heute mit einem Vorschlag und kennzeichnet sie', async () => {
      const replacement = vi.fn().mockResolvedValue({
        exerciseId: 'e-row',
        exerciseName: 'Rudern',
        trackingType: 'reps_weight',
        targets: [{ reps: 10 }, { reps: 10 }],
        previous: [],
      });
      const { fixture, open, save } = await setup(WORKOUT, undefined, [], {
        service: { replacement },
        sheets: [{ exerciseId: 'e-row' }],
      });
      fireEvent.click(screen.getByRole('button', { name: 'Klimmzüge für heute ersetzen' }));
      await fixture.whenStable();
      fixture.detectChanges();
      expect(open.mock.calls[0]![1].data.name).toBe('Klimmzüge');
      expect(replacement).toHaveBeenCalledWith(WORKOUT.state.exercises[0], 'e-row', null);
      const saved = save.mock.calls.at(-1)![1];
      expect(saved.exercises[0]).toMatchObject({
        exerciseName: 'Rudern',
        replacedFrom: { exerciseId: 'e-a', exerciseName: 'Klimmzüge' },
      });
      expect(screen.getAllByTestId('exercise-status')[0]!.textContent).toContain(
        'nur heute ersetzt',
      );
    });

    it('fügt über die Übungsauswahl Übungen an die Einheit an', async () => {
      const addedExercises = vi
        .fn()
        .mockResolvedValue([exercise('c', 'Face Pulls', { targets: [{ reps: 15 }] })]);
      const { fixture, open, save } = await setup(WORKOUT, ['e-c'], [], {
        service: { addedExercises },
      });
      fireEvent.click(screen.getByRole('button', { name: 'Übung hinzufügen' }));
      await fixture.whenStable();
      fixture.detectChanges();
      expect(open.mock.calls[0]![1].data.inPlan).toEqual(['e-a', 'e-b']);
      expect(addedExercises).toHaveBeenCalledWith(['e-c'], null);
      const saved = save.mock.calls.at(-1)![1];
      expect(saved.exercises).toHaveLength(3);
      expect(saved.exercises[2]).toMatchObject({ exerciseName: 'Face Pulls', added: true });
      expect(screen.getAllByTestId('exercise-status').at(-1)!.textContent).toContain('hinzugefügt');
    });

    it('kennzeichnet auf zwei Geräten erfasste Sätze; „Beide behalten“ nimmt das Kennzeichen weg (ADR 0045)', async () => {
      const set = (id: string, minute: number) => ({
        id,
        setType: 'normal' as const,
        inputMethod: 'tap' as const,
        completedAt: `2026-11-26T08:${minute}:00.000Z`,
        weightKg: 60,
        reps: 10,
      });
      const merged: ActiveWorkout = {
        ...WORKOUT,
        state: {
          ...WORKOUT.state,
          exercises: [
            exercise('a', 'Klimmzüge', {
              targets: [{ reps: 10 }, { reps: 10 }, { reps: 10 }],
              loggedSets: [set('p1', 10), set('t1', 12)],
              possibleDuplicateSetIds: ['p1', 't1'],
            }),
            WORKOUT.state.exercises[1]!,
          ],
        },
      };
      const { container, fixture, save } = await setup(merged);
      expect(screen.getByTestId('duplicates').textContent).toContain('Auf zwei Geräten erfasst');
      expect(screen.getAllByTestId('set-duplicate')).toHaveLength(2);
      expect(screen.getByRole('button', { name: /Satz 1.*Doppelt\?/ })).toBeTruthy();
      await expectNoA11yViolations(container);
      fireEvent.click(screen.getByRole('button', { name: 'Beide behalten' }));
      fixture.detectChanges();
      expect(save.mock.calls.at(-1)![1].exercises[0].possibleDuplicateSetIds).toBeUndefined();
      expect(save.mock.calls.at(-1)![1].exercises[0].loggedSets).toHaveLength(2);
      expect(screen.queryByTestId('duplicates')).toBeNull();
      expect(screen.queryByTestId('set-duplicate')).toBeNull();
    });

    it('zeigt auf einem anderen Gerät nur an und bietet „Hier fortsetzen“ (FA-WORK-11)', async () => {
      const elsewhere: ActiveWorkout = {
        ...WORKOUT,
        deviceId: 'tablet',
        lastUpdatedAt: '2026-11-26T08:20:00.000Z',
      };
      const { container, fixture, save, takeOver } = await setup(elsewhere, undefined, [], {
        readOnly: true,
      });
      expect(screen.getByTestId('elsewhere').textContent).toContain(
        'Läuft auf einem anderen Gerät',
      );
      expect(screen.getByTestId('elsewhere-last').textContent).toContain('Zuletzt übertragen');
      expect(screen.queryByTestId('complete-set')).toBeNull();
      expect(screen.queryByTestId('active-set')).toBeNull();
      expect(screen.queryByRole('button', { name: 'Beenden' })).toBeNull();
      expect(screen.queryByRole('button', { name: 'Übung hinzufügen' })).toBeNull();
      expect(screen.queryByRole('button', { name: 'Klimmzüge überspringen' })).toBeNull();
      // Enter erfasst nichts
      fireEvent.keyDown(document.body, { key: 'Enter' });
      fireEvent.click(screen.getByRole('button', { name: /Latzug/ }));
      fixture.detectChanges();
      expect(save).not.toHaveBeenCalled();
      fireEvent.click(screen.getByRole('button', { name: 'Hier fortsetzen' }));
      expect(takeOver).toHaveBeenCalled();
      await expectNoA11yViolations(container);
    });
  });
  describe('Sprachbefehle (#73)', () => {
    it('zeigt ohne Sprachbefehle keine Mikrofonfläche', async () => {
      await setup();
      expect(screen.queryByTestId('voice-mic')).toBeNull();
      expect(screen.queryByTestId('voice-indicator')).toBeNull();
    });

    it('hört im Training zu, pausiert per Tippen und zeigt „Nur Grundbefehle“ ohne Verbindung (FA-VOICE-01)', async () => {
      const { container, fixture, voice } = await setup(WORKOUT, undefined, [], {
        voice: { offline: true },
      });
      expect(voice.listen).toHaveBeenCalledWith({
        language: 'de',
        exerciseNames: ['Klimmzüge', 'Latzug'],
      });
      const mic = screen.getByTestId('voice-mic');
      expect(mic.textContent).toContain('hört zu');
      expect(mic.getAttribute('aria-pressed')).toBe('false');
      expect(screen.getByTestId('voice-note').textContent).toContain('Nur Grundbefehle');
      expect(screen.getByRole('button', { name: 'Hört zu, tippen zum Pausieren' })).toBeTruthy();
      await expectNoA11yViolations(container);

      fireEvent.click(mic);
      fixture.detectChanges();
      expect(voice.stop).toHaveBeenCalled();
      expect(screen.getByTestId('voice-mic').textContent).toContain('pausiert');
      expect(screen.getByTestId('voice-mic').getAttribute('aria-pressed')).toBe('true');
      // Das kleine Symbol in der Kopfzeile setzt das Zuhören fort
      fireEvent.click(screen.getByRole('button', { name: /Zuhören pausiert/ }));
      fixture.detectChanges();
      expect(voice.listen).toHaveBeenCalledTimes(2);
    });

    it('zeigt den erkannten Text groß und öffnet die Befehlsübersicht', async () => {
      const { fixture, voice, open } = await setup(WORKOUT, undefined, [], { voice: {} });
      voice.lastText.set({ text: 'Acht Wiederholungen mit achtzig Kilo' });
      fixture.detectChanges();
      expect(screen.getByTestId('voice-text').textContent).toContain('achtzig Kilo');
      fireEvent.click(screen.getByRole('button', { name: 'Befehlsübersicht' }));
      expect(open).toHaveBeenCalledWith(
        expect.anything(),
        expect.objectContaining({ label: 'Sprachbefehle' }),
      );
    });

    it('ist ohne „Zuhören im Training“ eine Sprechtaste', async () => {
      const { fixture, voice } = await setup(WORKOUT, undefined, [], { voice: { listen: false } });
      expect(voice.listen).not.toHaveBeenCalled();
      const mic = screen.getByTestId('voice-mic');
      expect(mic.textContent).toContain('Sprechen');
      fireEvent.click(mic);
      fixture.detectChanges();
      expect(voice.record).toHaveBeenCalled();
      expect(screen.getByTestId('voice-mic').textContent).toContain('Fertig');
      fireEvent.click(screen.getByTestId('voice-mic'));
      expect(voice.stop).toHaveBeenCalled();
    });

    it('hört auf einem anderen Gerät nicht zu', async () => {
      const { voice } = await setup(WORKOUT, undefined, [], { readOnly: true, voice: {} });
      expect(screen.queryByTestId('voice-mic')).toBeNull();
      expect(voice.listen).not.toHaveBeenCalled();
    });
  });
  describe('Befehlsauswertung durch das Sprachmodell (#113)', () => {
    function lastSaved(save: ReturnType<typeof vi.fn>): WorkoutState {
      return save.mock.calls.at(-1)![1] as WorkoutState;
    }

    function model(answers: Record<string, Interpretation | null>) {
      return (context: InterpretContext) => Promise.resolve(answers[context.text] ?? null);
    }

    const settle = async (fixture: { detectChanges(): void }) => {
      await new Promise((resolve) => setTimeout(resolve, 0));
      fixture.detectChanges();
    };

    it('führt frei formulierte Befehle wie beim Tippen aus und schickt den Zusammenhang mit', async () => {
      const { fixture, voice, save, interpreter } = await setup(WORKOUT, undefined, [], {
        voice: { offline: false },
        interpret: model({
          'schreib acht mal sechzig auf': {
            kind: 'intent',
            intent: {
              type: 'complete',
              values: [
                { value: 8, kind: 'reps' },
                { value: 60, kind: 'weight', unit: 'kg' },
              ],
            },
            confident: true,
          },
          'das waren nur sieben, nicht acht': {
            kind: 'intent',
            intent: { type: 'correct', values: [{ value: 7, kind: 'reps' }] },
            confident: true,
          },
        }),
      });
      voice.say('schreib acht mal sechzig auf');
      await settle(fixture);
      expect(interpreter.interpret).toHaveBeenCalledWith(
        expect.objectContaining({
          text: 'schreib acht mal sechzig auf',
          language: 'de',
          exerciseId: 'e-a',
          trackingType: 'reps_weight',
          setNumber: 1,
          setCount: 2,
          shown: { weightKg: 60, reps: 10 },
          unit: 'kg',
        }),
      );
      expect(lastSaved(save).exercises[0]!.loggedSets[0]).toMatchObject({
        weightKg: 60,
        reps: 8,
        inputMethod: 'voice',
      });

      voice.say('das waren nur sieben, nicht acht');
      await settle(fixture);
      expect(interpreter.interpret).toHaveBeenLastCalledWith(
        expect.objectContaining({ last: { weightKg: 60, reps: 8 }, resting: true }),
      );
      expect(lastSaved(save).exercises[0]!.loggedSets[0]).toMatchObject({ weightKg: 60, reps: 7 });
      expect(lastSaved(save).voiceStats).toEqual({ commands: 2, undone: 0, notUnderstood: 0 });
    });

    it('wertet ohne Antwort des Modells mit den Grundbefehlen aus und zählt den Rückfall', async () => {
      const { fixture, voice, save } = await setup(WORKOUT, undefined, [], {
        voice: { offline: false },
        interpret: () => Promise.resolve(null),
      });
      voice.say('Acht mal fünfundsechzig');
      await settle(fixture);
      expect(lastSaved(save).exercises[0]!.loggedSets[0]).toMatchObject({ weightKg: 65, reps: 8 });
      expect(lastSaved(save).voiceStats).toEqual({
        commands: 1,
        undone: 0,
        notUnderstood: 0,
        basicOnly: 1,
      });
    });

    it('fragt das Modell nicht, wenn es gerade nicht geht (offline, Trainer aus)', async () => {
      const { fixture, voice, save, interpreter } = await setup(WORKOUT, undefined, [], {
        voice: {},
      });
      voice.say('Acht mal fünfundsechzig');
      fixture.detectChanges();
      expect(interpreter.interpret).not.toHaveBeenCalled();
      expect(lastSaved(save).exercises[0]!.loggedSets[0]).toMatchObject({ weightKg: 65, reps: 8 });
    });

    it('verwirft eine Auswertung, die ein neuerer Befehl überholt hat', async () => {
      let release: (value: Interpretation) => void = () => undefined;
      const slow = new Promise<Interpretation>((resolve) => (release = resolve));
      const { fixture, voice, save } = await setup(WORKOUT, undefined, [], {
        voice: { offline: false },
        interpret: (context) =>
          context.text === 'erst'
            ? slow
            : Promise.resolve({ kind: 'intent', intent: { type: 'next' }, confident: true }),
      });
      voice.say('erst');
      voice.say('dann');
      await settle(fixture);
      release({ kind: 'intent', intent: { type: 'end' }, confident: true });
      await settle(fixture);
      expect(lastSaved(save).currentIndex).toBe(1);
      expect(lastSaved(save).voiceStats?.commands).toBe(1);
    });

    it('fragt bei unsicheren Erkennungen nach, statt zu speichern (FA-VOICE-04)', async () => {
      const { fixture, voice, save, feedback } = await setup(WORKOUT, undefined, [], {
        voice: { offline: false },
        interpret: model({
          'achtzig oder achtzehn': {
            kind: 'intent',
            intent: { type: 'set', values: [{ value: 62.5, kind: 'weight' }] },
            confident: false,
          },
          'weiter vielleicht': {
            kind: 'intent',
            intent: { type: 'next' },
            confident: false,
          },
        }),
      });
      voice.say('achtzig oder achtzehn');
      await settle(fixture);
      expect(screen.getByTestId('confirm-band').textContent).toContain('62,5 kg?');
      expect(feedback.ask).toHaveBeenCalledWith('62,5 kg?', 'de');
      expect(
        within(screen.getByTestId('active-set')).getByRole('spinbutton', { name: 'Gewicht' }),
      ).toHaveProperty('value', '60');
      fireEvent.click(screen.getByRole('button', { name: 'Ja' }));
      fixture.detectChanges();
      expect(
        within(screen.getByTestId('active-set')).getByRole('spinbutton', { name: 'Gewicht' }),
      ).toHaveProperty('value', '62,5');

      voice.say('weiter vielleicht');
      await settle(fixture);
      expect(screen.getByTestId('confirm-band').textContent).toContain('Nächste Übung?');
      expect(lastSaved(save).currentIndex).toBe(0);
      voice.say('Ja');
      fixture.detectChanges();
      expect(lastSaved(save).currentIndex).toBe(1);
    });

    it('fragt auch eine unsichere Verlängerung der Pause erst nach', async () => {
      const { fixture, voice, save } = await setup(WORKOUT, undefined, [], {
        voice: { offline: false },
        interpret: model({
          'acht mal sechzig': {
            kind: 'intent',
            intent: {
              type: 'complete',
              values: [
                { value: 8, kind: 'reps' },
                { value: 60, kind: 'weight' },
              ],
            },
            confident: true,
          },
          'noch dreißig sekunden oder so': {
            kind: 'intent',
            intent: { type: 'delta', values: [{ value: 30, kind: 'time', unit: 's' }] },
            confident: false,
          },
        }),
      });
      voice.say('acht mal sechzig');
      await settle(fixture);
      const rest = lastSaved(save).rest!;
      voice.say('noch dreißig sekunden oder so');
      await settle(fixture);
      expect(screen.getByTestId('confirm-band').textContent).toContain('Pause verlängern?');
      expect(lastSaved(save).rest?.endsAt).toBe(rest.endsAt);
      voice.say('Ja');
      fixture.detectChanges();
      expect(Date.parse(lastSaved(save).rest!.endsAt) - Date.parse(rest.endsAt)).toBe(30_000);
    });

    it('antwortet „Nicht verstanden“, wenn das Modell keinen Befehl erkennt', async () => {
      const { fixture, voice, save } = await setup(WORKOUT, undefined, [], {
        voice: { offline: false },
        interpret: () => Promise.resolve({ kind: 'none' }),
      });
      voice.say('hast du das spiel gesehen');
      await settle(fixture);
      expect(screen.getByTestId('confirm-band').textContent).toContain('Nicht verstanden');
      expect(lastSaved(save).voiceStats?.notUnderstood).toBe(1);
    });

    it('schickt Fragen an den Trainer in den Chat; die Erfassung läuft weiter (FA-VOICE-08)', async () => {
      const { fixture, voice, save, coach, coachRun, container } = await setup(
        WORKOUT,
        undefined,
        [],
        {
          voice: { offline: false },
          interpret: model({
            'wie tief soll ich gehen': { kind: 'coach', confident: true },
            'acht mal sechzig': {
              kind: 'intent',
              intent: {
                type: 'complete',
                values: [
                  { value: 8, kind: 'reps' },
                  { value: 60, kind: 'weight' },
                ],
              },
              confident: true,
            },
          }),
        },
      );
      voice.say('wie tief soll ich gehen');
      await settle(fixture);
      expect(coach.send).toHaveBeenCalledWith('Aus dem Training: wie tief soll ich gehen', {
        quiet: true,
      });
      expect(screen.getByTestId('confirm-band').textContent).toContain(
        'Frage an den Trainer gesendet',
      );
      expect(screen.getByTestId('coach-answer').textContent).toContain('Trainer antwortet');

      // Während der Trainer schreibt, geht die Erfassung weiter
      voice.say('acht mal sechzig');
      await settle(fixture);
      expect(lastSaved(save).exercises[0]!.loggedSets[0]).toMatchObject({ reps: 8 });

      coachRun.set({
        runId: 'run-1',
        phase: 'done',
        content: 'Bis die Oberschenkel parallel sind.',
      });
      fixture.detectChanges();
      expect(screen.getByTestId('coach-answer').textContent).toContain(
        'Bis die Oberschenkel parallel sind.',
      );
      // Hat der Spiegel die fertige Antwort, vergisst der Chat den Lauf; die Antwort bleibt stehen
      coachRun.set(null);
      fixture.detectChanges();
      expect(screen.getByTestId('coach-answer').textContent).toContain(
        'Bis die Oberschenkel parallel sind.',
      );
      await expectNoA11yViolations(container);
      fireEvent.click(screen.getByRole('button', { name: 'Antwort schließen' }));
      fixture.detectChanges();
      expect(screen.queryByTestId('coach-answer')).toBeNull();
    });

    it('sagt, dass Fragen gerade nicht gehen, wenn der Trainer nicht erreichbar ist', async () => {
      const { fixture, voice, coach } = await setup(WORKOUT, undefined, [], {
        voice: { offline: false },
        coach: { canSend: false },
        interpret: () => Promise.resolve({ kind: 'coach', confident: true }),
      });
      voice.say('wie atme ich richtig');
      await settle(fixture);
      expect(coach.send).not.toHaveBeenCalled();
      expect(screen.getByTestId('confirm-band').textContent).toContain(
        'Fragen an den Trainer gehen gerade nicht',
      );
    });
  });

  describe('Ansagen (#113, FA-VOICE-07)', () => {
    it('sagt „Noch 10 Sekunden“, „Los geht’s“ und den nächsten Satz an, wenn eingeschaltet', async () => {
      vi.useFakeTimers({ toFake: ['setTimeout', 'clearTimeout', 'setInterval', 'clearInterval'] });
      try {
        const { fixture, clock, feedback } = await setup(WORKOUT, undefined, [], {
          announce: { rest: true, next: true },
        });
        fireEvent.click(screen.getByRole('button', { name: 'Satz abschließen' }));
        fixture.detectChanges();
        clock.now += 80_000;
        vi.advanceTimersByTime(80_000);
        expect(feedback.announce).toHaveBeenCalledWith('Noch 10 Sekunden', 'de');
        clock.now += 10_000;
        vi.advanceTimersByTime(10_000);
        expect(feedback.announce).toHaveBeenLastCalledWith(
          expect.stringMatching(/^Los geht's. Nächster Satz: Klimmzüge, Satz 2, 60 kg mal 10/),
          'de',
        );
      } finally {
        vi.useRealTimers();
      }
    });

    it('schweigt mit ausgeschalteten Ansagen', async () => {
      vi.useFakeTimers({ toFake: ['setTimeout', 'clearTimeout', 'setInterval', 'clearInterval'] });
      try {
        const { fixture, clock, feedback } = await setup();
        fireEvent.click(screen.getByRole('button', { name: 'Satz abschließen' }));
        fixture.detectChanges();
        clock.now += 90_000;
        vi.advanceTimersByTime(90_000);
        expect(feedback.announce).not.toHaveBeenCalled();
      } finally {
        vi.useRealTimers();
      }
    });
  });

  describe('Grundbefehle per Sprache (#74)', () => {
    function lastSaved(save: ReturnType<typeof vi.fn>): WorkoutState {
      return save.mock.calls.at(-1)![1] as WorkoutState;
    }

    it('schließt „acht mal achtzig“ ab, kennzeichnet den Satz als Sprache und sagt ihn an (FA-VOICE-03, -10)', async () => {
      const { fixture, voice, save, feedback } = await setup(WORKOUT, undefined, [], { voice: {} });
      voice.say('Acht mal fünfundsechzig');
      fixture.detectChanges();
      expect(screen.getByTestId('confirm-band').textContent).toContain('Satz 1 · 65 kg × 8');
      expect(screen.getByTestId('undo')).toBeTruthy();
      expect(feedback.confirm).toHaveBeenCalledWith('Satz 1, 65 kg mal 8', 'de');
      const set = lastSaved(save).exercises[0]!.loggedSets[0]!;
      expect(set).toMatchObject({ weightKg: 65, reps: 8, inputMethod: 'voice' });
      expect(lastSaved(save).voiceStats).toEqual({
        commands: 1,
        undone: 0,
        notUnderstood: 0,
        basicOnly: 1,
      });

      // „Rückgängig“ per Sprache nimmt ihn zurück und zählt
      voice.say('Rückgängig');
      fixture.detectChanges();
      expect(screen.getByTestId('confirm-band').textContent).toContain('Rückgängig gemacht');
      expect(lastSaved(save).exercises[0]!.loggedSets).toHaveLength(0);
      expect(lastSaved(save).voiceStats).toEqual({
        commands: 2,
        undone: 1,
        notUnderstood: 0,
        basicOnly: 2,
      });
    });

    it('fragt bei „800 Kilo“ nach 80 kg nach und speichert erst nach „Ja“ (FA-VOICE-04)', async () => {
      const workout: ActiveWorkout = {
        ...WORKOUT,
        state: {
          ...WORKOUT.state,
          exercises: [
            exercise('a', 'Kniebeuge', { previous: [{ weightKg: 80, reps: 8 }] }),
            ...WORKOUT.state.exercises.slice(1),
          ],
        },
      };
      const { fixture, voice, save, feedback, container } = await setup(workout, undefined, [], {
        voice: {},
      });
      const saves = save.mock.calls.length;
      voice.say('Satz fertig, 800 Kilo, 8');
      fixture.detectChanges();
      expect(screen.getByTestId('confirm-band').textContent).toContain('800 kg?');
      expect(feedback.ask).toHaveBeenCalledWith('800 kg?', 'de');
      expect(
        save.mock.calls
          .slice(saves)
          .every((call) => (call[1] as WorkoutState).exercises[0]!.loggedSets.length === 0),
      ).toBe(true);
      await expectNoA11yViolations(container);

      voice.say('Nein');
      fixture.detectChanges();
      expect(screen.getByTestId('confirm-band').textContent).toContain('Nicht gespeichert');

      voice.say('Satz fertig, 800 Kilo, 8');
      fixture.detectChanges();
      fireEvent.click(screen.getByRole('button', { name: 'Ja' }));
      fixture.detectChanges();
      expect(lastSaved(save).exercises[0]!.loggedSets[0]).toMatchObject({
        weightKg: 800,
        reps: 8,
        inputMethod: 'voice',
      });
    });

    it('ändert nur einen Wert, macht ihn rückgängig und versteht Pause und Übungswechsel', async () => {
      const { fixture, voice, save } = await setup(WORKOUT, undefined, [], { voice: {} });
      voice.say('Zweiundsechzig fünf');
      fixture.detectChanges();
      expect(screen.getByTestId('confirm-band').textContent).toContain('Jetzt: 62,5 kg × 10');
      expect(
        within(screen.getByTestId('active-set')).getByRole('spinbutton', { name: 'Gewicht' }),
      ).toHaveProperty('value', '62,5');
      fireEvent.click(screen.getByTestId('undo'));
      fixture.detectChanges();
      expect(
        within(screen.getByTestId('active-set')).getByRole('spinbutton', { name: 'Gewicht' }),
      ).toHaveProperty('value', '60');

      voice.say('Zwölf');
      voice.say('Fertig');
      fixture.detectChanges();
      expect(lastSaved(save).exercises[0]!.loggedSets[0]).toMatchObject({ weightKg: 60, reps: 12 });
      expect(lastSaved(save).rest).toBeTruthy();
      voice.say('Dreißig Sekunden mehr');
      fixture.detectChanges();
      expect(screen.getByTestId('confirm-band').textContent).toContain('Pause +');
      voice.say('Pause überspringen');
      fixture.detectChanges();
      expect(lastSaved(save).rest).toBeUndefined();

      voice.say('Nächste Übung');
      fixture.detectChanges();
      expect(lastSaved(save).currentIndex).toBe(1);
      expect(screen.getByTestId('confirm-band').textContent).toContain('Latzug');
      voice.say('Zurück');
      fixture.detectChanges();
      expect(lastSaved(save).currentIndex).toBe(0);
    });

    it('antwortet „Nicht verstanden“ mit Befehlsübersicht und zählt es', async () => {
      const { fixture, voice, save, open } = await setup(WORKOUT, undefined, [], { voice: {} });
      voice.say('Kannst du mal kurz');
      fixture.detectChanges();
      expect(screen.getByTestId('confirm-band').textContent).toContain('Nicht verstanden');
      expect(lastSaved(save).voiceStats).toEqual({
        commands: 0,
        undone: 0,
        notUnderstood: 1,
        basicOnly: 1,
      });
      fireEvent.click(screen.getByRole('button', { name: 'Befehle' }));
      expect(open).toHaveBeenCalledWith(
        expect.anything(),
        expect.objectContaining({ label: 'Sprachbefehle' }),
      );
    });

    it('überspringt mit Grund, fügt einen Satz hinzu und korrigiert den letzten Satz', async () => {
      const { fixture, voice, save } = await setup(WORKOUT, undefined, [], { voice: {} });
      voice.say('Fertig');
      voice.say('Fertig');
      fixture.detectChanges();
      expect(lastSaved(save).currentIndex).toBe(1);
      // Latzug ist noch nicht begonnen: „Noch ein Satz“ gilt den Klimmzügen
      voice.say('Noch ein Satz');
      fixture.detectChanges();
      expect(screen.getByTestId('confirm-band').textContent).toContain('Satz 3 hinzugefügt');
      expect(lastSaved(save).currentIndex).toBe(0);
      voice.say('Fertig');
      fixture.detectChanges();
      expect(lastSaved(save).exercises[0]!.loggedSets).toHaveLength(3);
      expect(progress()).toBe('3 von 4 Sätzen');

      voice.say('Letzten Satz korrigieren auf acht');
      fixture.detectChanges();
      expect(lastSaved(save).exercises[0]!.loggedSets[2]).toMatchObject({ reps: 8, weightKg: 60 });
      expect(screen.getByTestId('confirm-band').textContent).toContain('Korrigiert: 60 kg × 8');

      voice.say('Übung überspringen, Gerät belegt');
      fixture.detectChanges();
      expect(lastSaved(save).exercises[1]!.skipped?.reason).toBe('equipment_busy');
      expect(screen.getByTestId('confirm-band').textContent).toContain(
        'Latzug übersprungen · Gerät belegt',
      );
    });

    it('beantwortet Abfragen als Anzeige und Ansage', async () => {
      const { fixture, voice } = await setup(WORKOUT, undefined, [], { voice: {} });
      voice.say('Wie viele Sätze noch?');
      fixture.detectChanges();
      expect(screen.getByTestId('confirm-band').textContent).toContain('Noch 2 Sätze, insgesamt 3');
      voice.say('Was kommt als Nächstes?');
      fixture.detectChanges();
      expect(screen.getByTestId('confirm-band').textContent).toContain(
        'Klimmzüge · Satz 1 · 60 kg × 10',
      );
    });

    it('wertet auf einem anderen Gerät nichts aus', async () => {
      const other = await setup(WORKOUT, undefined, [], { voice: {}, readOnly: true });
      other.voice.say('Fertig');
      other.fixture.detectChanges();
      expect(other.save).not.toHaveBeenCalled();
    });

    it('bietet an einer fertigen Übung „Satz hinzufügen“ per Tippen', async () => {
      const { fixture, save } = await setup();
      fireEvent.click(screen.getByRole('button', { name: 'Satz abschließen' }));
      fireEvent.click(screen.getByRole('button', { name: 'Satz abschließen' }));
      fixture.detectChanges();
      fireEvent.click(screen.getByRole('button', { name: /Klimmzüge/ }));
      fixture.detectChanges();
      fireEvent.click(screen.getByRole('button', { name: 'Satz zu Klimmzüge hinzufügen' }));
      fixture.detectChanges();
      expect(lastSaved(save).exercises[0]!.extraSets).toBe(1);
      expect(progress()).toBe('2 von 4 Sätzen');
    });
  });

  describe('Gym im Training (#86)', () => {
    const IN_GYM: ActiveWorkout = { ...WORKOUT, gymId: 'gym-1', gymSource: 'location' };
    const WITHOUT_GYM: ActiveWorkout = { ...WORKOUT, withoutGym: true, gymSource: 'none' };
    const lastSaved = (save: ReturnType<typeof vi.fn>): WorkoutState => save.mock.calls.at(-1)![1];

    it('zeigt ohne Gym einmal „Ausführbarkeit nicht geprüft“; „Verstanden“ merkt es sich im Training', async () => {
      const { fixture, save } = await setup(WITHOUT_GYM);
      expect(screen.getByTestId('gym-chip').textContent).toContain('Ohne Gym');
      const notice = screen.getByTestId('training-notice');
      expect(notice.dataset['kind']).toBe('withoutGym');
      expect(notice.textContent).toContain('Ohne Gym: Ausführbarkeit nicht geprüft');
      await expectNoA11yViolations(fixture.nativeElement);
      fireEvent.click(screen.getByRole('button', { name: 'Verstanden' }));
      fixture.detectChanges();
      expect(screen.queryByTestId('training-notice')).toBeNull();
      expect(lastSaved(save).gymNotice).toBe('none');
    });

    it('nennt an einem Programmtag in einem anderen Gym das Gym des Programms (FA-GYM-29)', async () => {
      await setup(
        { ...WORKOUT, gymId: 'gym-2', gymSource: 'chosen', programDayId: 'day-1' },
        undefined,
        [],
        {
          programGymId: 'gym-1',
        },
      );
      expect(screen.getByText(/Dein Programm ist für Studio Mitte geplant/)).toBeTruthy();
    });

    it('nennt im Gym des Programms kein anderes Gym', async () => {
      await setup({ ...IN_GYM, programDayId: 'day-1' }, undefined, [], { programGymId: 'gym-1' });
      expect(screen.queryByText(/Dein Programm ist für/)).toBeNull();
    });

    it('zeigt bei Trainings von vor #86 keinen Hinweis', async () => {
      await setup(WORKOUT);
      expect(screen.queryByTestId('training-notice')).toBeNull();
    });

    it('kennzeichnet im Gym nicht ausführbare Übungen; „Trotzdem behalten“ lässt sie im Training', async () => {
      const { fixture, save, open } = await setup(IN_GYM, undefined, [], {
        executable: ['e-a'],
        sheets: [{ index: 1, action: 'keep' }],
      });
      expect(screen.getByTestId('gym-chip').textContent).toContain('Studio Mitte');
      expect(screen.getByTestId('training-notice').textContent).toContain(
        '1 Übung ist in diesem Gym nicht möglich',
      );
      const statuses = screen.getAllByTestId('exercise-status');
      expect(statuses).toHaveLength(1);
      expect(statuses[0]!.textContent).toContain('In diesem Gym nicht möglich');
      await expectNoA11yViolations(fixture.nativeElement);
      fireEvent.click(screen.getByRole('button', { name: 'Ersatz ansehen' }));
      await vi.waitFor(() => expect(lastSaved(save).exercises[1]!.gymKept).toBe('gym-1'));
      expect(open).toHaveBeenCalledTimes(1);
      fixture.detectChanges();
      expect(open.mock.calls[0]![1].data).toMatchObject({
        gym: 'Studio Mitte',
        items: [{ index: 1, name: 'Latzug' }],
      });
      expect(lastSaved(save).exercises[1]!.gymKept).toBe('gym-1');
      expect(lastSaved(save).exercises).toHaveLength(2);
      expect(screen.queryByTestId('training-notice')).toBeNull();
    });

    it('übernimmt die Gewichtsschritte vom Gerät und zeigt sie am Gewichtsfeld', async () => {
      const { save } = await setup(IN_GYM, undefined, [], { executable: ['e-a', 'e-b'] });
      expect(lastSaved(save).exercises[0]!.weightStep).toEqual({ kg: 5, device: 'Kabelturm' });
      expect(screen.getByTestId('weight-step').textContent).toContain('5-kg-Schritte · Kabelturm');
    });

    it('wechselt das Gym über den Chip ohne „Gym anlegen“', async () => {
      const changeGym = vi.fn().mockResolvedValue(undefined);
      const { fixture, currentGym } = await setup(WITHOUT_GYM, undefined, [], {
        service: { changeGym },
      });
      currentGym.openChoice.mockImplementation(async () => {
        currentGym.current.set({ gymId: 'gym-1', source: 'chosen' });
        return { gymId: 'gym-1', gym: { id: 'gym-1', name: 'Studio Mitte' } };
      });
      fireEvent.click(screen.getByTestId('gym-chip'));
      await fixture.whenStable();
      expect(currentGym.openChoice).toHaveBeenCalledWith(undefined, { withoutCreate: true });
      expect(changeGym).toHaveBeenCalledWith(WITHOUT_GYM, { gymId: 'gym-1', source: 'chosen' });
    });
  });
});
