import { signal } from '@angular/core';
import { fireEvent, render, screen, within } from '@testing-library/angular';

import { ExerciseLibraryService } from '../../core/exercises/exercise-library.service';
import { ConnectivityService } from '../../core/offline/connectivity.service';
import { LOCAL_NOW, LocalStore } from '../../core/offline/local-store.service';
import { DeviceSettingsService } from '../../core/settings/device-settings.service';
import { RestNotificationService } from '../../core/workout/rest-notification.service';
import { RestSignalService } from '../../core/workout/rest-signal.service';
import { WakeLockService } from '../../core/workout/wake-lock.service';
import type { ActiveWorkout, WorkoutExercise } from '../../core/workout/workout';
import { type MetricsExercise, bests } from '../../core/workout/metrics';
import { WorkoutHistory } from '../../core/workout/workout-history';
import { WorkoutService } from '../../core/workout/workout.service';
import { SheetService } from '../../shared/ui/sheet/sheet.service';
import { expectNoA11yViolations } from '../../../testing/a11y';
import { provideTestTranslations } from '../../../testing/translations';
import { SetEditSheet } from './set-edit-sheet';
import { CONFIRM_BAND_MS, Training } from './training';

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

async function setup(
  workout: ActiveWorkout = WORKOUT,
  sheetResult?: unknown,
  previous: MetricsExercise[] = [],
) {
  const clock = { now: START_NOW };
  const signals = { prime: vi.fn(), restEnded: vi.fn() };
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
  const open = vi.fn().mockReturnValue({ result: Promise.resolve(sheetResult), close: vi.fn() });
  const result = await render(Training, {
    inputs: { workout },
    providers: [
      provideTestTranslations(),
      { provide: WorkoutService, useValue: { save } },
      { provide: LocalStore, useValue: { pendingChanges: signal(0) } },
      { provide: ConnectivityService, useValue: { offline: signal(true) } },
      { provide: LOCAL_NOW, useValue: () => new Date(clock.now) },
      { provide: DeviceSettingsService, useValue: { vibrate } },
      { provide: RestSignalService, useValue: signals },
      { provide: RestNotificationService, useValue: notifications },
      { provide: WakeLockService, useValue: { acquire, release } },
      { provide: SheetService, useValue: { open } },
      { provide: ExerciseLibraryService, useValue: { find: vi.fn().mockResolvedValue(undefined) } },
      {
        provide: WorkoutHistory,
        useValue: { bestsBefore: vi.fn().mockResolvedValue(bests(previous)) },
      },
    ],
  });
  const finish = vi.fn();
  result.fixture.componentInstance.finish.subscribe(finish);
  return {
    ...result,
    save,
    vibrate,
    acquire,
    release,
    open,
    finish,
    clock,
    signals,
    notifications,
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
        screen.getByRole('button', { name: /^Satz 1: 60 kg × 10, korrigieren$/ }),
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
    fireEvent.click(screen.getByRole('button', { name: /^Satz 1: 60 kg × 10, korrigieren$/ }));
    await fixture.whenStable();
    fixture.detectChanges();
    expect(open).toHaveBeenCalledWith(
      SetEditSheet,
      expect.objectContaining({ label: 'Satz 1 korrigieren' }),
    );
    expect(screen.getByRole('button', { name: /^Satz 1: 62,5 kg × 8, korrigieren$/ })).toBeTruthy();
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

    fireEvent.click(screen.getByRole('button', { name: 'Pause um 30 Sekunden verlängern' }));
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
});
