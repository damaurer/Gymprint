import { signal } from '@angular/core';
import { fireEvent, render, screen, within } from '@testing-library/angular';

import { ExerciseLibraryService } from '../../core/exercises/exercise-library.service';
import { ConnectivityService } from '../../core/offline/connectivity.service';
import { LOCAL_NOW, LocalStore } from '../../core/offline/local-store.service';
import { DeviceSettingsService } from '../../core/settings/device-settings.service';
import { WakeLockService } from '../../core/workout/wake-lock.service';
import type { ActiveWorkout, WorkoutExercise } from '../../core/workout/workout';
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

async function setup(workout: ActiveWorkout = WORKOUT, sheetResult?: unknown) {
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
      { provide: LOCAL_NOW, useValue: () => new Date('2026-11-26T08:23:41.000Z') },
      { provide: DeviceSettingsService, useValue: { vibrate } },
      { provide: WakeLockService, useValue: { acquire, release } },
      { provide: SheetService, useValue: { open } },
      { provide: ExerciseLibraryService, useValue: { find: vi.fn().mockResolvedValue(undefined) } },
    ],
  });
  const finish = vi.fn();
  result.fixture.componentInstance.finish.subscribe(finish);
  return { ...result, save, vibrate, acquire, release, open, finish };
}

function progress(): string | null {
  return screen.getByRole('progressbar', { name: 'Fortschritt' }).getAttribute('aria-valuetext');
}

describe('Training', () => {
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
});
