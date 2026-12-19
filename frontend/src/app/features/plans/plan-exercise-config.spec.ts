import { BreakpointObserver } from '@angular/cdk/layout';
import { signal } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { Router, provideRouter } from '@angular/router';
import { fireEvent, render, screen, within } from '@testing-library/angular';
import { of } from 'rxjs';

import type { ExerciseSetting } from '../../core/exercises/exercise-settings';
import { ExerciseSettingsService } from '../../core/exercises/exercise-settings.service';
import { ExerciseLibraryService } from '../../core/exercises/exercise-library.service';
import { EXERCISE_HISTORY, type HistorySession } from '../../core/history/exercise-insight';
import type { Plan, PlanExercise } from '../../core/plans/plan';
import { PlanService } from '../../core/plans/plan.service';
import { SheetService } from '../../shared/ui/sheet/sheet.service';
import { HowToSheet } from '../exercises/how-to-sheet';
import { ToastService } from '../../shared/ui/toast/toast.service';
import { expectNoA11yViolations } from '../../../testing/a11y';
import { libraryExercise } from '../../../testing/exercises';
import { provideTestTranslations } from '../../../testing/translations';
import { PlanExerciseConfig } from './plan-exercise-config';
import type { TrackingTypeChoice } from './tracking-type-sheet';

const LAT = libraryExercise({
  id: 'e1',
  nameDe: 'Latzug breit',
  nameEn: 'Wide lat pulldown',
  equipment: 'cable',
  muscleGroups: ['lats', 'biceps'],
  descriptionDe: 'Stange breit greifen und zur Brust ziehen.',
  trackingTypes: ['reps_weight', 'reps_assisted'],
});
const ROWER = libraryExercise({
  id: 'e2',
  nameDe: 'Rudergerät',
  nameEn: 'Rowing machine',
  equipment: 'cardio_machine',
  muscleGroups: ['full_body'],
  defaultTrackingType: 'endurance',
  trackingTypes: ['endurance', 'interval'],
  descriptionDe: null,
});
const PLANK = libraryExercise({
  id: 'e3',
  nameDe: 'Unterarmstütz',
  equipment: 'bodyweight',
  muscleGroups: ['core'],
  defaultTrackingType: 'hold_time',
  trackingTypes: ['hold_time'],
});
const TREADMILL = libraryExercise({
  id: 'e4',
  nameDe: 'Laufband',
  equipment: 'cardio_machine',
  muscleGroups: ['full_body'],
  defaultTrackingType: 'endurance',
  trackingTypes: ['endurance', 'interval'],
});

function plan(exercises: PlanExercise[]): Plan {
  return {
    id: 'p1',
    name: 'Ganzkörper',
    description: null,
    tags: [],
    origin: 'own',
    archived: false,
    version: 2,
    exercises,
  };
}

const LAT_SETS: PlanExercise = {
  id: 'x1',
  exerciseId: 'e1',
  trackingType: 'reps_weight',
  sets: [
    { weightKg: 60, reps: 10, restSeconds: 120 },
    { weightKg: 62.5, reps: 9, restSeconds: 120 },
  ],
};

async function setup(
  options: {
    exercises?: PlanExercise[];
    planExerciseId?: string;
    wide?: boolean;
    choice?: TrackingTypeChoice;
    history?: HistorySession[];
    settings?: Map<string, ExerciseSetting>;
  } = {},
) {
  let current = plan(options.exercises ?? [LAT_SETS]);
  const settingSave = vi.fn().mockResolvedValue(undefined);
  const stored = signal<Plan[] | null>([current]);
  const plans = {
    plans: stored,
    get: vi.fn(async (id: string) => (id === current.id ? current : undefined)),
    update: vi.fn(async (_id: string, draft: Plan) => {
      current = { ...current, ...draft };
    }),
  };
  const open = vi.fn().mockReturnValue({ result: Promise.resolve(options.choice), close: vi.fn() });
  const result = await render(PlanExerciseConfig, {
    inputs: { id: 'p1', planExerciseId: options.planExerciseId ?? 'x1' },
    providers: [
      provideTestTranslations(),
      provideRouter([]),
      { provide: PlanService, useValue: plans },
      { provide: SheetService, useValue: { open } },
      {
        provide: ExerciseLibraryService,
        useValue: { exercises: signal([LAT, ROWER, PLANK, TREADMILL]), refresh: vi.fn() },
      },
      {
        provide: BreakpointObserver,
        useValue: { observe: () => of({ matches: !!options.wide, breakpoints: {} }) },
      },
      {
        provide: EXERCISE_HISTORY,
        useValue: { sessions: () => Promise.resolve(options.history ?? []) },
      },
      ...(options.settings
        ? [
            {
              provide: ExerciseSettingsService,
              useValue: {
                settings: signal(options.settings),
                equipment: signal(new Map()),
                save: settingSave,
              },
            },
          ]
        : []),
    ],
  });
  await result.fixture.whenStable();
  const navigate = vi.spyOn(TestBed.inject(Router), 'navigate').mockResolvedValue(true);
  const toast = vi.spyOn(TestBed.inject(ToastService), 'show');
  /** Wartet auf Sheet-Ergebnisse und Speichern (Promises außerhalb der Änderungserkennung). */
  const settle = async () => {
    await new Promise((resolve) => setTimeout(resolve, 0));
    await result.fixture.whenStable();
    result.fixture.detectChanges();
  };
  const saved = async () => {
    fireEvent.click(screen.getByRole('button', { name: 'Konfiguration speichern' }));
    await settle();
    const calls = plans.update.mock.calls;
    return calls.at(-1)?.[1].exercises as PlanExercise[] | undefined;
  };
  return { ...result, plans, open, navigate, toast, saved, settle, settingSave };
}

const spin = (name: string) => screen.getByRole('spinbutton', { name }) as HTMLInputElement;
const cards = () => screen.getAllByRole('listitem').filter((item) => item.matches('.card'));
const duration = () => screen.getByTestId('config-duration').textContent?.trim();

describe('PlanExerciseConfig', () => {
  it('shows name, chips, tracking type, insight and the sets as cards', async () => {
    const { container, open } = await setup();
    expect(screen.getByRole('heading', { level: 2, name: 'Latzug breit' })).toBeTruthy();
    const tags = screen.getByRole('list', { name: 'Muskelgruppen und Equipment' });
    expect(
      within(tags)
        .getAllByRole('listitem')
        .map((item) => item.textContent),
    ).toEqual(['Latissimus', 'Bizeps', 'Kabelzug']);
    expect(screen.getByTestId('config-type').textContent).toContain('Wiederholungen und Gewicht');
    expect(screen.getByTestId('config-insight').textContent).toContain(
      'Noch kein Training mit dieser Übung',
    );
    expect(cards()).toHaveLength(2);
    expect(spin('Satz 1: Gewicht').value).toBe('60');
    expect(spin('Satz 2: Gewicht').value).toBe('62,5');
    expect(spin('Satz 1: Wiederholungen').value).toBe('10');
    expect(spin('Satz 1: Pause').value).toBe('2:00');
    expect(screen.getByTestId('config-description').textContent).toContain('Stange breit');
    // Ausführung jederzeit sichtbar (ADR 0118): kleiner Clip mit Schaltfläche für die große Ansicht
    fireEvent.click(screen.getByRole('button', { name: 'Ausführung ansehen: Latzug breit' }));
    expect(open).toHaveBeenCalledWith(
      HowToSheet,
      expect.objectContaining({ label: 'Latzug breit' }),
    );
    // 2 × (45 s + 120 s) = 5:30 → ca. 6 Min
    expect(duration()).toBe('Geschätzte Plandauer: ca. 6 Min');
    await expectNoA11yViolations(container);
  });

  it('changes values with plus and minus in equipment steps and saves the plan exercise', async () => {
    const { saved, navigate, toast } = await setup();
    fireEvent.click(screen.getByRole('button', { name: 'Satz 1: Gewicht um 2,5 kg erhöhen' }));
    fireEvent.click(
      screen.getByRole('button', { name: 'Satz 2: Wiederholungen um 1 Wdh. verringern' }),
    );
    fireEvent.click(screen.getByRole('button', { name: 'Satz 2: Pause um 15 s verringern' }));
    const exercises = await saved();
    expect(exercises?.[0]?.sets).toEqual([
      { weightKg: 62.5, reps: 10, restSeconds: 120 },
      { weightKg: 62.5, reps: 8, restSeconds: 105 },
    ]);
    expect(toast).toHaveBeenCalledWith('Konfiguration gespeichert.');
    expect(navigate).toHaveBeenCalledWith(['/plans', 'p1']);
  });

  it('adds, copies and removes sets and updates the estimated duration (FA-CONF-01)', async () => {
    const { saved, toast, fixture } = await setup();
    fireEvent.click(screen.getByRole('button', { name: 'Satz hinzufügen' }));
    expect(cards()).toHaveLength(3);
    expect(spin('Satz 3: Gewicht').value).toBe('62,5');
    expect(duration()).toBe('Geschätzte Plandauer: ca. 8 Min');

    fireEvent.click(screen.getByRole('button', { name: 'Satz 1 kopieren' }));
    expect(cards()).toHaveLength(4);
    expect(spin('Satz 2: Gewicht').value).toBe('60');

    fireEvent.click(screen.getByRole('button', { name: 'Satz 4 entfernen' }));
    expect(cards()).toHaveLength(3);
    expect(toast).toHaveBeenCalledWith('Satz 4 entfernt.', expect.anything());
    const undo = toast.mock.calls.at(-1)?.[1]?.action;
    undo?.();
    fixture.detectChanges();
    expect(cards()).toHaveLength(4);

    const exercises = await saved();
    expect(exercises?.[0]?.sets).toHaveLength(4);
  });

  it('removes and adds optional values; empty fields stay empty', async () => {
    const { saved } = await setup();
    fireEvent.click(screen.getByRole('button', { name: 'Satz 1: Gewicht entfernen' }));
    expect(screen.queryByRole('spinbutton', { name: 'Satz 1: Gewicht' })).toBeNull();
    const exercises = await saved();
    expect(exercises?.[0]?.sets[0]).toEqual({ reps: 10, restSeconds: 120 });
    fireEvent.click(screen.getByRole('button', { name: 'Gewicht, Satz 1' }));
    expect(spin('Satz 1: Gewicht').value).toBe('20');
  });

  it('remembers the tracking type without dropping stored parameters of the same type (Prüfung #71)', async () => {
    const rower: PlanExercise = {
      id: 'x2',
      exerciseId: 'e2',
      trackingType: 'endurance',
      sets: [{ durationSeconds: 1200 }],
    };
    const { settingSave, settle } = await setup({
      exercises: [rower],
      planExerciseId: 'x2',
      choice: { type: 'interval', unilateral: false, remember: true },
      settings: new Map([
        [
          'e2',
          {
            id: 's2',
            exerciseId: 'e2',
            trackingType: 'interval' as const,
            params: { intervalWork: 30, intervalRest: 30 },
          },
        ],
      ]),
    });
    fireEvent.click(screen.getByTestId('config-type'));
    await settle();
    expect(settingSave).toHaveBeenCalledWith(
      'e2',
      { trackingType: 'interval', params: { intervalWork: 30, intervalRest: 30 } },
      'configurator',
    );
  });

  it('plans a rowing machine as interval with the 40/20 × 10 preset (FA-TYPE-04)', async () => {
    const rower: PlanExercise = {
      id: 'x2',
      exerciseId: 'e2',
      trackingType: 'endurance',
      sets: [{ durationSeconds: 1200 }],
    };
    const { open, saved, settle } = await setup({
      exercises: [rower],
      planExerciseId: 'x2',
      choice: { type: 'interval', unilateral: false },
    });
    fireEvent.click(screen.getByTestId('config-type'));
    expect(open.mock.calls[0]?.[1].data).toEqual({
      name: 'Rudergerät',
      types: ['endurance', 'interval'],
      current: 'endurance',
      unilateral: false,
      remember: true,
    });
    await settle();
    expect(screen.getByTestId('config-type').textContent).toContain('Intervall');

    fireEvent.click(screen.getByRole('button', { name: '40/20 × 10' }));
    expect(screen.getByRole('button', { name: '40/20 × 10' }).getAttribute('aria-pressed')).toBe(
      'true',
    );
    expect(spin('Satz 1: Arbeitszeit').value).toBe('0:40');
    expect(spin('Satz 1: Pausenzeit').value).toBe('0:20');
    expect(spin('Satz 1: Runden').value).toBe('10');
    expect(duration()).toBe('Geschätzte Plandauer: ca. 10 Min');

    fireEvent.click(screen.getByRole('radio', { name: 'Watt' }));
    fireEvent.click(screen.getByRole('button', { name: 'Intensität, Satz 1' }));
    fireEvent.click(screen.getByRole('button', { name: 'Intensität in der Pause' }));
    const exercises = await saved();
    expect(exercises?.[0]).toEqual({
      id: 'x2',
      exerciseId: 'e2',
      trackingType: 'interval',
      params: { restIntensity: 5 },
      sets: [
        {
          durationSeconds: 40,
          restSeconds: 20,
          rounds: 10,
          intensityValue: 5,
          intensityUnit: 'watt',
        },
      ],
    });
  });

  it('plans a plank as hold time with an optional added weight (FA-TYPE-06)', async () => {
    const { saved } = await setup({
      exercises: [{ id: 'x3', exerciseId: 'e3', sets: [{ durationSeconds: 45, restSeconds: 60 }] }],
      planExerciseId: 'x3',
    });
    expect(screen.getByTestId('config-type').textContent).toContain('Halten auf Zeit');
    expect(spin('Satz 1: Zielzeit').value).toBe('0:45');
    expect(screen.queryByRole('spinbutton', { name: 'Satz 1: Zusatzgewicht' })).toBeNull();
    fireEvent.click(screen.getByRole('button', { name: 'Zusatzgewicht, Satz 1' }));
    expect(spin('Satz 1: Zusatzgewicht').value).toBe('5');
    expect((await saved())?.[0]).toMatchObject({
      trackingType: 'hold_time',
      sets: [{ durationSeconds: 45, weightKg: 5, restSeconds: 60 }],
    });
  });

  it('plans a treadmill with duration and distance (FA-TYPE-05)', async () => {
    const { saved } = await setup({
      exercises: [
        {
          id: 'x4',
          exerciseId: 'e4',
          trackingType: 'endurance',
          sets: [{ durationSeconds: 1800 }],
        },
      ],
      planExerciseId: 'x4',
    });
    expect(screen.queryByRole('spinbutton', { name: 'Satz 1: Distanz' })).toBeNull();
    fireEvent.click(screen.getByRole('radio', { name: 'Dauer und Distanz' }));
    expect(spin('Satz 1: Dauer').value).toBe('30:00');
    expect(spin('Satz 1: Distanz').value).toBe('3000');
    expect(duration()).toBe('Geschätzte Plandauer: ca. 30 Min');
    expect((await saved())?.[0]?.sets).toEqual([{ durationSeconds: 1800, distanceMeters: 3000 }]);
  });

  it('switches to values per side from the tracking type sheet (FA-TYPE-07)', async () => {
    const { saved, settle } = await setup({ choice: { type: 'reps_weight', unilateral: true } });
    fireEvent.click(screen.getByTestId('config-type'));
    await settle();
    expect(screen.getByTestId('config-type').textContent).toContain('je Seite');
    expect(spin('Satz 1, Links: Gewicht')).toBeTruthy();
    expect(spin('Satz 1, Rechts: Pause').value).toBe('2:00');
    expect(screen.queryByRole('spinbutton', { name: 'Satz 1, Links: Pause' })).toBeNull();
    const sets = (await saved())?.[0]?.sets;
    expect(sets).toHaveLength(4);
    expect(sets?.[0]).toEqual({ weightKg: 60, reps: 10, restSeconds: 0, side: 'left' });
  });

  it('shows the insight from the local history (FA-CONF-03)', async () => {
    await setup({
      history: [
        { finishedAt: '2026-11-25', sets: [{ weightKg: 62.5, reps: 9 }] },
        { finishedAt: '2026-11-22', sets: [{ weightKg: 60, reps: 9 }] },
      ],
    });
    const insight = screen.getByTestId('config-insight');
    expect(insight.textContent).toContain('62,5 kg × 9');
    expect(insight.textContent).toContain('Bestes Set: 62,5 kg × 9');
    expect(insight.textContent).toContain('steigend');
  });

  it('edits cells directly in the table on tablets', async () => {
    const { container, saved } = await setup({ wide: true });
    expect(screen.getByTestId('config-how-to').textContent).toContain('Ausführung');
    const table = screen.getByRole('table');
    expect(
      within(table)
        .getAllByRole('columnheader')
        .map((cell) => cell.textContent?.trim()),
    ).toEqual(['Satz', 'Gewicht kg', 'Wiederholungen', 'Pause m:ss', 'Aktionen']);
    const weight = screen.getByRole('textbox', {
      name: 'Satz 2: Gewicht (kg)',
    }) as HTMLInputElement;
    expect(weight.value).toBe('62,5');
    fireEvent.change(weight, { target: { value: '65' } });
    const rest = screen.getByRole('textbox', { name: 'Satz 1: Pause (m:ss)' });
    fireEvent.change(rest, { target: { value: '1:30' } });
    // Leeres Pflichtfeld springt zurück, leeres optionales Feld bleibt leer
    const reps = screen.getByRole('textbox', {
      name: 'Satz 1: Wiederholungen',
    }) as HTMLInputElement;
    fireEvent.change(reps, { target: { value: '' } });
    expect(reps.value).toBe('10');
    fireEvent.change(screen.getByRole('textbox', { name: 'Satz 1: Gewicht (kg)' }), {
      target: { value: '' },
    });
    expect(screen.getByRole('complementary').textContent).toContain('Stange breit');
    await expectNoA11yViolations(container);
    expect((await saved())?.[0]?.sets).toEqual([
      { reps: 10, restSeconds: 90 },
      { weightKg: 65, reps: 9, restSeconds: 120 },
    ]);
  });

  it('shows an empty state for a plan exercise that does not exist', async () => {
    await setup({ planExerciseId: 'missing' });
    expect(screen.getByText('Übung nicht im Plan')).toBeTruthy();
    expect(screen.getByRole('link', { name: 'Zum Plan' }).getAttribute('href')).toBe('/plans/p1');
  });
  it('shows a plan exercise that is saved only after the screen opened', async () => {
    const { plans, fixture } = await setup({ planExerciseId: 'x2' });
    expect(screen.getByText('Übung nicht im Plan')).toBeTruthy();
    // Der Plan-Editor schreibt die eben hinzugefügte Übung erst jetzt
    plans.plans.set([plan([LAT_SETS, { ...LAT_SETS, id: 'x2' }])]);
    await fixture.whenStable();
    fixture.detectChanges();
    expect(screen.queryByText('Übung nicht im Plan')).toBeNull();
    expect(screen.getByTestId('config-name')).toBeTruthy();
  });

  it('names the group of a grouped exercise, links it and keeps the group when saving (#61)', async () => {
    const group = {
      groupId: 'g1',
      groupType: 'superset' as const,
      groupParams: { rounds: 2, restAfterSeconds: 60 },
    };
    const plank: PlanExercise = {
      id: 'x2',
      exerciseId: 'e3',
      trackingType: 'hold_time',
      ...group,
      sets: [{ durationSeconds: 30, restSeconds: 30 }],
    };
    const { container, saved } = await setup({ exercises: [{ ...LAT_SETS, ...group }, plank] });
    const note = screen.getByTestId('config-group');
    expect(note.textContent).toContain('Teil von Supersatz · 2 Runden.');
    expect(within(note).getByRole('link', { name: 'Gruppe einstellen' }).getAttribute('href')).toBe(
      '/plans/p1/group/g1',
    );
    // je Runde 45 + 30 + 60 = 135 s, 2 Runden = 270 s ≈ 5 Min
    expect(duration()).toContain('ca. 5 Min');
    await expectNoA11yViolations(container);
    fireEvent.click(screen.getByRole('button', { name: /Satz hinzufügen/ }));
    const exercises = await saved();
    expect(exercises?.[0]).toMatchObject(group);
    expect(exercises?.[0]?.sets).toHaveLength(3);
    expect(exercises?.[1]).toEqual(plank);
  });
});
