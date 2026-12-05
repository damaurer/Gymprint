import { signal } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { Router, provideRouter } from '@angular/router';
import { fireEvent, render, screen, within } from '@testing-library/angular';

import { ExerciseLibraryService } from '../../core/exercises/exercise-library.service';
import type { Plan, PlanExercise } from '../../core/plans/plan';
import { PlanService } from '../../core/plans/plan.service';
import { SheetService } from '../../shared/ui/sheet/sheet.service';
import { ToastService } from '../../shared/ui/toast/toast.service';
import { expectNoA11yViolations } from '../../../testing/a11y';
import { libraryExercise } from '../../../testing/exercises';
import { provideTestTranslations } from '../../../testing/translations';
import { GroupTypeSheet } from './group-type-sheet';
import { PlanGroupConfig } from './plan-group-config';

const SQUAT = libraryExercise();
const ROW = libraryExercise({ id: 'e2', nameDe: 'Rudern am Kabel', nameEn: 'Cable row' });

const member = (id: string, exerciseId: string): PlanExercise => ({
  id,
  exerciseId,
  groupId: 'g1',
  groupType: 'superset',
  groupParams: { rounds: 3, restAfterSeconds: 90 },
  sets: [
    { reps: 10, restSeconds: 60 },
    { reps: 10, restSeconds: 60 },
    { reps: 10, restSeconds: 60 },
  ],
});

const PLAN: Plan = {
  id: 'p1',
  name: 'Ganzkörper',
  description: null,
  tags: [],
  origin: 'own',
  archived: false,
  version: 2,
  exercises: [
    member('x1', 'e1'),
    member('x2', 'e2'),
    { id: 'x3', exerciseId: 'e1', sets: [{ reps: 5, restSeconds: 60 }] },
  ],
};

async function setup(groupId = 'g1', sheetResult: unknown = undefined) {
  let current = PLAN;
  const stored = signal<Plan[] | null>([PLAN]);
  const plans = {
    plans: stored,
    get: vi.fn(async (id: string) => (id === current.id ? current : undefined)),
    update: vi.fn(async (_id: string, draft: Pick<Plan, 'exercises'>) => {
      current = { ...current, ...draft };
    }),
  };
  const open = vi.fn().mockReturnValue({ result: Promise.resolve(sheetResult), close: vi.fn() });
  const result = await render(PlanGroupConfig, {
    inputs: { id: 'p1', groupId },
    providers: [
      provideTestTranslations(),
      provideRouter([]),
      { provide: PlanService, useValue: plans },
      { provide: SheetService, useValue: { open } },
      {
        provide: ExerciseLibraryService,
        useValue: { exercises: signal([SQUAT, ROW]), refresh: vi.fn() },
      },
    ],
  });
  await result.fixture.whenStable();
  const navigate = vi.spyOn(TestBed.inject(Router), 'navigate').mockResolvedValue(true);
  const toast = vi.spyOn(TestBed.inject(ToastService), 'show');
  return { ...result, plans, open, navigate, toast };
}

describe('PlanGroupConfig', () => {
  it('shows rounds, rest after the group and links to the targets of each exercise', async () => {
    const { container } = await setup();
    expect(screen.getByRole('heading', { name: 'Supersatz' })).toBeTruthy();
    expect((screen.getByRole('spinbutton', { name: 'Runden' }) as HTMLInputElement).value).toBe(
      '3',
    );
    const members = screen.getByRole('list');
    expect(
      within(members)
        .getAllByRole('link')
        .map((link) => link.getAttribute('href')),
    ).toEqual(['/plans/p1/exercise/x1', '/plans/p1/exercise/x2']);
    expect(members.textContent).toContain('Rudern am Kabel');
    // 3 × (45 + 45 + 90) + (45 + 60) = 645 s ≈ 11 Min
    expect(screen.getByTestId('group-duration').textContent).toContain('ca. 11 Min');
    await expectNoA11yViolations(container);
  });

  it('changes the rounds for every exercise of the group and saves', async () => {
    const { plans, navigate, fixture } = await setup();
    fireEvent.click(screen.getByRole('button', { name: /Runden erhöhen/ }));
    await fixture.whenStable();
    fireEvent.click(screen.getByRole('button', { name: 'Gruppe speichern' }));
    await vi.waitFor(() => expect(plans.update).toHaveBeenCalled());
    const saved = plans.update.mock.lastCall![1].exercises;
    expect(saved.slice(0, 2).map((e) => e.groupParams)).toEqual([
      { rounds: 4, restAfterSeconds: 90 },
      { rounds: 4, restAfterSeconds: 90 },
    ]);
    expect(saved[2]).toEqual(PLAN.exercises[2]);
    await vi.waitFor(() => expect(navigate).toHaveBeenCalledWith(['/plans', 'p1']));
  });

  it('switches to AMRAP with a time window and keeps the rest after the group', async () => {
    const { open, plans, fixture } = await setup('g1', 'amrap');
    fireEvent.click(screen.getByTestId('group-type'));
    await fixture.whenStable();
    expect(open).toHaveBeenCalledWith(GroupTypeSheet, {
      label: 'Gruppe',
      data: { count: 2, current: 'superset' },
    });
    await vi.waitFor(() => expect(screen.getByRole('heading', { name: 'AMRAP' })).toBeTruthy());
    expect(
      (screen.getByRole('spinbutton', { name: 'Zeitfenster' }) as HTMLInputElement).value,
    ).toBe('12');
    // 720 + 90 + (45 + 60) = 915 s ≈ 15 Min
    expect(screen.getByTestId('group-duration').textContent).toContain('ca. 15 Min');
    fireEvent.click(screen.getByRole('button', { name: 'Gruppe speichern' }));
    await vi.waitFor(() =>
      expect(plans.update.mock.lastCall![1].exercises[0]).toMatchObject({
        groupType: 'amrap',
        groupParams: { timeCapSeconds: 720, restAfterSeconds: 90 },
      }),
    );
  });

  it('dissolves the group and keeps all sets', async () => {
    const { plans, navigate } = await setup();
    fireEvent.click(screen.getByRole('button', { name: 'Gruppe auflösen' }));
    await vi.waitFor(() => expect(navigate).toHaveBeenCalledWith(['/plans', 'p1']));
    const saved = plans.update.mock.lastCall![1].exercises;
    expect(saved.map((e) => e.groupId)).toEqual([undefined, undefined, undefined]);
    expect(saved[0].sets).toEqual(PLAN.exercises[0]!.sets);
  });

  it('names a missing group', async () => {
    await setup('unknown');
    expect(screen.getByRole('heading', { name: 'Gruppe nicht im Plan' })).toBeTruthy();
  });
});
