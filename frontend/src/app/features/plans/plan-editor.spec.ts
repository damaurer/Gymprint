import { signal } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { Router, provideRouter } from '@angular/router';
import { fireEvent, render, screen, within } from '@testing-library/angular';

import { ExerciseLibraryService } from '../../core/exercises/exercise-library.service';
import type { Plan } from '../../core/plans/plan';
import { PlanService } from '../../core/plans/plan.service';
import { SheetService } from '../../shared/ui/sheet/sheet.service';
import { HowToSheet } from '../exercises/how-to-sheet';
import { ToastService } from '../../shared/ui/toast/toast.service';
import { expectNoA11yViolations } from '../../../testing/a11y';
import { libraryExercise } from '../../../testing/exercises';
import { provideTestTranslations } from '../../../testing/translations';
import { ExercisePicker } from './exercise-picker';
import { GroupTypeSheet } from './group-type-sheet';
import { PlanEditor } from './plan-editor';

const SQUAT = libraryExercise();
const ROW = libraryExercise({ id: 'e2', nameDe: 'Rudern am Kabel', nameEn: 'Cable row' });
const PLANK = libraryExercise({
  id: 'e3',
  nameDe: 'Unterarmstütz',
  nameEn: 'Plank',
  defaultTrackingType: 'hold_time',
});

const PLAN: Plan = {
  id: 'p1',
  name: 'Ganzkörper kurz',
  description: 'Ohne Geräte',
  tags: ['full_body'],
  origin: 'own',
  archived: false,
  version: 3,
  exercises: [
    {
      id: 'x1',
      exerciseId: 'e1',
      sets: [
        { reps: 12, restSeconds: 60 },
        { reps: 12, restSeconds: 60 },
      ],
    },
    { id: 'x2', exerciseId: 'e2', sets: [{ reps: 10 }, { reps: 8 }, { reps: 6 }] },
    { id: 'x3', exerciseId: 'e3', sets: [{ durationSeconds: 45, restSeconds: 30 }] },
  ],
};

async function setup(id?: string, picked: unknown = [], plan: Plan = PLAN) {
  const stored = signal<Plan[] | null>(id ? [plan] : []);
  const plans = {
    plans: stored,
    get: vi.fn(async (planId: string) => (planId === plan.id ? plan : undefined)),
    create: vi.fn().mockResolvedValue('p-new'),
    update: vi.fn().mockResolvedValue(undefined),
  };
  const open = vi.fn().mockReturnValue({ result: Promise.resolve(picked), close: vi.fn() });
  const result = await render(PlanEditor, {
    inputs: id ? { id } : {},
    providers: [
      provideTestTranslations(),
      provideRouter([]),
      { provide: PlanService, useValue: plans },
      { provide: SheetService, useValue: { open } },
      {
        provide: ExerciseLibraryService,
        useValue: { exercises: signal([SQUAT, ROW, PLANK]), refresh: vi.fn() },
      },
    ],
  });
  await result.fixture.whenStable();
  const navigate = vi.spyOn(TestBed.inject(Router), 'navigate').mockResolvedValue(true);
  const toast = vi.spyOn(TestBed.inject(ToastService), 'show');
  return { ...result, plans, open, navigate, toast, stored };
}

const items = () =>
  within(screen.getByRole('list', { name: 'Übungen im Plan' }))
    .getAllByRole('listitem')
    .map((item) => item.querySelector('.name')?.textContent);

describe('PlanEditor', () => {
  it('creates a plan in two steps: exercises unlock only after the plan info', async () => {
    const { container, plans, navigate, fixture } = await setup();
    expect(screen.getByRole('heading', { name: 'Schritt 2 · Übungen' })).toBeTruthy();
    expect(screen.getByTestId('plan-locked').textContent).toContain('Gib zuerst einen Namen ein');
    expect(screen.queryByRole('button', { name: 'Übung hinzufügen' })).toBeNull();
    await expectNoA11yViolations(container);

    fireEvent.click(screen.getByRole('button', { name: 'Weiter zu den Übungen' }));
    expect(screen.getByText('Bitte einen Namen eingeben.')).toBeTruthy();
    expect(plans.create).not.toHaveBeenCalled();

    fireEvent.input(screen.getByRole('textbox', { name: /^Name/ }), {
      target: { value: ' Push ' },
    });
    fireEvent.click(screen.getByRole('button', { name: 'Push' }));
    fireEvent.click(screen.getByRole('button', { name: 'Kraft' }));
    fireEvent.click(screen.getByRole('button', { name: 'Weiter zu den Übungen' }));
    await fixture.whenStable();
    expect(plans.create).toHaveBeenCalledWith({
      name: ' Push ',
      description: '',
      tags: ['push', 'strength'],
      exercises: [],
    });
    expect(navigate).toHaveBeenCalledWith(['/plans', 'p-new'], { replaceUrl: true });
  });

  it('shows exercises with a short info on sets and rest and the estimated duration', async () => {
    const { container } = await setup('p1');
    expect((screen.getByRole('textbox', { name: /^Name/ }) as HTMLInputElement).value).toBe(
      'Ganzkörper kurz',
    );
    expect(screen.getByRole('button', { name: 'Ganzkörper' }).getAttribute('aria-pressed')).toBe(
      'true',
    );
    expect(items()).toEqual(['Kniebeuge', 'Rudern am Kabel', 'Unterarmstütz']);
    const list = screen.getByRole('list', { name: 'Übungen im Plan' });
    expect(list.textContent).toContain('2 × 12 · 1:00 Pause');
    expect(list.textContent).toContain('3 Sätze');
    expect(list.textContent).toContain('1 × 45 s · 30 s Pause');
    // 2 × (45 + 60) + 3 × 45 + (45 + 30) = 420 s = 7 min
    expect(screen.getByTestId('plan-duration').textContent).toContain('ca. 7 Min');
    expect(
      screen
        .getByRole('link', { name: /^Kniebeuge\s?2 × 12 · 1:00 Pause\s?einstellen$/ })
        .getAttribute('href'),
    ).toBe('/plans/p1/exercise/x1');
    await expectNoA11yViolations(container);
  });

  it('shows the technique of every exercise and opens it large (ADR 0118)', async () => {
    const { open } = await setup('p1');
    expect(screen.getAllByTestId('plan-how-to')).toHaveLength(3);
    fireEvent.click(screen.getByRole('button', { name: 'Ausführung ansehen: Rudern am Kabel' }));
    expect(open).toHaveBeenCalledWith(HowToSheet, {
      data: expect.objectContaining({ name: 'Rudern am Kabel', exercise: ROW }),
      label: 'Rudern am Kabel',
    });
  });

  it('reorders with the arrow keys on the handle and with Alt+arrow in the row', async () => {
    const { plans, fixture } = await setup('p1');
    const handle = screen.getByRole('button', { name: /^Kniebeuge verschieben, Position 1 von 3/ });
    fireEvent.keyDown(handle, { key: 'ArrowDown' });
    await fixture.whenStable();
    expect(items()).toEqual(['Rudern am Kabel', 'Kniebeuge', 'Unterarmstütz']);
    expect(document.activeElement?.getAttribute('aria-label')).toMatch(
      /^Kniebeuge verschieben, Position 2 von 3/,
    );
    expect(plans.update).toHaveBeenLastCalledWith(
      'p1',
      expect.objectContaining({
        exercises: [PLAN.exercises[1], PLAN.exercises[0], PLAN.exercises[2]],
      }),
    );

    const plankRow = screen.getByRole('link', { name: /^Unterarmstütz.*einstellen$/ });
    fireEvent.keyDown(plankRow, { key: 'ArrowUp', altKey: true });
    await fixture.whenStable();
    expect(items()).toEqual(['Rudern am Kabel', 'Unterarmstütz', 'Kniebeuge']);

    // Am Rand passiert nichts
    fireEvent.keyDown(screen.getByRole('button', { name: /^Rudern am Kabel verschieben/ }), {
      key: 'ArrowUp',
    });
    expect(items()).toEqual(['Rudern am Kabel', 'Unterarmstütz', 'Kniebeuge']);
  });

  it('removes an exercise with undo', async () => {
    const { toast, fixture, plans } = await setup('p1');
    fireEvent.click(screen.getByRole('button', { name: 'Rudern am Kabel entfernen' }));
    await fixture.whenStable();
    expect(items()).toEqual(['Kniebeuge', 'Unterarmstütz']);
    expect(plans.update).toHaveBeenLastCalledWith(
      'p1',
      expect.objectContaining({ exercises: [PLAN.exercises[0], PLAN.exercises[2]] }),
    );
    const [message, options] = toast.mock.calls.at(-1)!;
    expect(message).toBe('„Rudern am Kabel“ entfernt.');
    expect(options?.actionLabel).toBe('Rückgängig');
    options!.action!();
    await fixture.whenStable();
    expect(items()).toEqual(['Kniebeuge', 'Rudern am Kabel', 'Unterarmstütz']);
  });

  it('adds every exercise chosen in the picker with starter sets', async () => {
    const { open, plans, fixture } = await setup('p1', ['e3', 'e2']);
    fireEvent.click(screen.getByRole('button', { name: 'Übung hinzufügen' }));
    await fixture.whenStable();
    expect(open).toHaveBeenCalledWith(ExercisePicker, {
      label: 'Übung hinzufügen',
      data: { inPlan: ['e1', 'e2', 'e3'], remaining: 47 },
    });
    await vi.waitFor(() => expect(items()).toHaveLength(5));
    expect(items()).toEqual([
      'Kniebeuge',
      'Rudern am Kabel',
      'Unterarmstütz',
      'Unterarmstütz',
      'Rudern am Kabel',
    ]);
    await vi.waitFor(() => expect(plans.update).toHaveBeenCalled());
    const saved = plans.update.mock.lastCall![1].exercises;
    expect(saved[3]).toMatchObject({ exerciseId: 'e3', trackingType: 'hold_time' });
    expect(saved[3].sets[0]).toEqual({ durationSeconds: 30, restSeconds: 60 });
  });

  it('saves pending changes and returns to the overview', async () => {
    const { plans, navigate, toast, fixture } = await setup('p1');
    fireEvent.input(screen.getByRole('textbox', { name: /^Name/ }), {
      target: { value: 'Ganzkörper lang' },
    });
    expect(plans.update).not.toHaveBeenCalled();
    fireEvent.click(screen.getByRole('button', { name: 'Plan speichern' }));
    await fixture.whenStable();
    expect(plans.update).toHaveBeenCalledWith(
      'p1',
      expect.objectContaining({ name: 'Ganzkörper lang' }),
    );
    await vi.waitFor(() => expect(toast).toHaveBeenCalledWith('Plan gespeichert.'));
    expect(navigate).toHaveBeenCalledWith(['/plans']);
  });

  it('takes over changes from another device while nothing is pending', async () => {
    const { stored, fixture } = await setup('p1');
    stored.set([{ ...PLAN, name: 'Vom Tablet', version: 4 }]);
    await fixture.whenStable();
    expect((screen.getByRole('textbox', { name: /^Name/ }) as HTMLInputElement).value).toBe(
      'Vom Tablet',
    );
  });

  it('names a missing plan', async () => {
    await setup('unknown');
    expect(screen.getByRole('heading', { name: 'Plan nicht gefunden' })).toBeTruthy();
  });
  describe('groups (#61)', () => {
    const GROUPED: Plan = {
      ...PLAN,
      exercises: [
        {
          ...PLAN.exercises[0]!,
          groupId: 'g1',
          groupType: 'superset',
          groupParams: { rounds: 3, restAfterSeconds: 90 },
        },
        {
          ...PLAN.exercises[1]!,
          groupId: 'g1',
          groupType: 'superset',
          groupParams: { rounds: 3, restAfterSeconds: 90 },
        },
        PLAN.exercises[2]!,
      ],
    };

    it('groups selected exercises as a superset and shows the group as a bracket', async () => {
      const { open, plans, fixture, container } = await setup('p1', 'superset');
      fireEvent.click(screen.getByRole('button', { name: 'Auswählen' }));
      await fixture.whenStable();
      expect(screen.getByRole('button', { name: 'Gruppieren' })).toHaveProperty('disabled', true);
      fireEvent.click(screen.getByRole('button', { name: /^Unterarmstütz\s?1 ×/ }));
      fireEvent.click(screen.getByRole('button', { name: /^Kniebeuge\s?2 ×/ }));
      await fixture.whenStable();
      expect(screen.getByText('2 Übungen ausgewählt')).toBeTruthy();
      expect(
        screen.getByRole('button', { name: /^Kniebeuge\s?2 ×/ }).getAttribute('aria-pressed'),
      ).toBe('true');
      await expectNoA11yViolations(container);
      fireEvent.click(screen.getByRole('button', { name: 'Gruppieren' }));
      await vi.waitFor(() => expect(plans.update).toHaveBeenCalled());
      expect(open).toHaveBeenCalledWith(GroupTypeSheet, {
        label: 'Gruppe',
        data: { count: 2 },
      });
      const saved = plans.update.mock.lastCall![1].exercises;
      // Gewählte rücken an die Stelle der ersten: Kniebeuge, Unterarmstütz, dann Rudern
      expect(saved.map((e: { id: string }) => e.id)).toEqual(['x1', 'x3', 'x2']);
      expect(saved[0].groupId).toBe(saved[1].groupId);
      expect(saved[0]).toMatchObject({
        groupType: 'superset',
        groupParams: { rounds: 2, restAfterSeconds: 90 },
      });
      expect(saved[2].groupId).toBeUndefined();
      await fixture.whenStable();
      const head = screen.getByTestId('plan-group-head');
      expect(head.textContent).toContain('Supersatz · 2 Runden · 1:30 Pause danach');
    });

    it('links the group configurator, moves and dissolves groups without losing sets', async () => {
      const { plans, fixture, toast, container } = await setup('p1', [], GROUPED);
      const head = screen.getByTestId('plan-group-head');
      expect(
        within(head)
          .getByRole('link', { name: /Supersatz · 3 Runden/ })
          .getAttribute('href'),
      ).toBe('/plans/p1/group/g1');
      // 3 × (45 + 45 + 90) + (45 + 30) = 615 s ≈ 10 Min
      expect(screen.getByTestId('plan-duration').textContent).toContain('ca. 10 Min');
      await expectNoA11yViolations(container);

      fireEvent.click(within(head).getByRole('button', { name: /nach unten$/ }));
      const order = () =>
        plans.update.mock.lastCall?.[1].exercises.map((e: { id: string }) => e.id);
      await vi.waitFor(() => expect(order()).toEqual(['x3', 'x1', 'x2']));

      // jsdom ab 31 setzt vor den Text der gp-sr-only-Spanne ein Leerzeichen (blockartig)
      fireEvent.click(screen.getByRole('button', { name: /^Gruppe auflösen\s?: Supersatz/ }));
      await vi.waitFor(() =>
        expect(
          plans.update.mock.lastCall![1].exercises.map((e: { groupId?: string }) => e.groupId),
        ).toEqual([undefined, undefined, undefined]),
      );
      await fixture.whenStable();
      const saved = plans.update.mock.lastCall![1].exercises;
      expect(saved[2].sets).toEqual(PLAN.exercises[1]!.sets);
      expect(screen.queryByTestId('plan-group-head')).toBeNull();
      const [, options] = toast.mock.calls.at(-1)!;
      options!.action!();
      await fixture.whenStable();
      expect(screen.getByTestId('plan-group-head')).toBeTruthy();
    });

    it('leaves and joins groups with the keyboard', async () => {
      const { plans, fixture } = await setup('p1', [], GROUPED);
      const handle = screen.getByRole('button', { name: /^Rudern am Kabel verschieben/ });
      const last = () => plans.update.mock.lastCall?.[1].exercises;
      fireEvent.keyDown(handle, { key: 'ArrowDown' });
      await vi.waitFor(() => expect(last()?.[1]?.groupId).toBeUndefined());
      await fixture.whenStable();
      expect(last().map((e: { id: string }) => e.id)).toEqual(['x1', 'x2', 'x3']);
      expect(document.activeElement?.getAttribute('aria-label')).toMatch(
        /^Rudern am Kabel verschieben/,
      );
      fireEvent.keyDown(screen.getByRole('button', { name: /^Unterarmstütz verschieben/ }), {
        key: 'ArrowUp',
        altKey: true,
      });
      // Unterarmstütz tauscht mit Rudern (beide ohne Gruppe)
      await vi.waitFor(() =>
        expect(last().map((e: { id: string }) => e.id)).toEqual(['x1', 'x3', 'x2']),
      );
      await fixture.whenStable();
      fireEvent.keyDown(screen.getByRole('button', { name: /^Unterarmstütz verschieben/ }), {
        key: 'ArrowUp',
      });
      await vi.waitFor(() =>
        expect(last()[1]).toMatchObject({ id: 'x3', groupId: 'g1', groupType: 'superset' }),
      );
    });
  });
});
