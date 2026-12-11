import { signal } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { ActivatedRoute, Router, convertToParamMap, provideRouter } from '@angular/router';
import { fireEvent, render, screen, within } from '@testing-library/angular';

import type { Plan } from '../../core/plans/plan';
import { PlanFileService } from '../../core/plans/plan-file.service';
import { ProgramService } from '../../core/program/program.service';
import { PlanService } from '../../core/plans/plan.service';
import { SheetService } from '../../shared/ui/sheet/sheet.service';
import { ToastService } from '../../shared/ui/toast/toast.service';
import { expectNoA11yViolations } from '../../../testing/a11y';
import { provideTestTranslations } from '../../../testing/translations';
import { PlanImportSheet } from './plan-import-sheet';
import { PlanList } from './plan-list';
import { PlanMenu } from './plan-menu';

const PUSH: Plan = {
  id: 'p1',
  name: 'Tag A · Push',
  description: null,
  tags: ['push', 'upper_body'],
  origin: 'ai_plan',
  archived: false,
  exercises: [
    {
      id: 'x1',
      exerciseId: 'e1',
      sets: [
        { reps: 10, restSeconds: 90 },
        { reps: 10, restSeconds: 90 },
      ],
    },
  ],
};

const LEGS: Plan = {
  id: 'p2',
  name: 'Ganzkörper kurz',
  description: null,
  tags: ['legs'],
  origin: 'own',
  archived: false,
  exercises: [],
};

async function setup(
  plans: Plan[] | null,
  {
    query = {},
    imported,
    withoutProgram,
  }: { query?: Record<string, string>; imported?: string; withoutProgram?: boolean } = {},
) {
  const open = vi.fn().mockReturnValue({ result: Promise.resolve(imported), close: vi.fn() });
  const shared = new File(['{}'], 'geteilt.gymprint.json');
  const files = { takeSharedFile: vi.fn().mockResolvedValue(shared) };
  const navigate = vi.fn().mockResolvedValue(true);
  const result = await render(PlanList, {
    providers: [
      provideTestTranslations(),
      provideRouter([]),
      { provide: PlanService, useValue: { plans: signal(plans) } },
      { provide: SheetService, useValue: { open } },
      { provide: PlanFileService, useValue: files },
      ...(withoutProgram
        ? [{ provide: ProgramService, useValue: { active: signal(null), proposal: signal(null) } }]
        : []),
      {
        provide: ActivatedRoute,
        useValue: { snapshot: { queryParamMap: convertToParamMap(query) } },
      },
    ],
    configureTestBed: (testBed) => {
      vi.spyOn(testBed.inject(Router), 'navigate').mockImplementation(navigate);
    },
  });
  return { ...result, open, files, shared, navigate };
}

describe('PlanList', () => {
  it('shows plan cards with origin, tags, exercise count and duration', async () => {
    const { container } = await setup([LEGS, PUSH]);
    expect(screen.getByTestId('plan-count').textContent).toContain('2 Pläne');
    const list = screen.getByRole('list', { name: 'Meine Pläne' });
    const push = within(list)
      .getByRole('heading', { name: /Tag A · Push/ })
      .closest('li')!;
    expect(within(push).getByText('KI Plan')).toBeTruthy();
    expect(within(push).getByText('Push')).toBeTruthy();
    expect(within(push).getByText('Oberkörper')).toBeTruthy();
    // 2 × (45 s + 90 s) = 4,5 min → ca. 5 Min
    expect(push.textContent).toContain('1 Übung');
    expect(push.textContent).toContain('ca. 5 Min');
    expect(within(push).getByRole('link', { name: 'Tag A · Push' }).getAttribute('href')).toBe(
      '/plans/p1',
    );
    expect(
      within(push).getByRole('link', { name: 'Tag A · Push starten' }).getAttribute('href'),
    ).toBe('/workout?plan=p1');
    const legs = within(list).getByRole('heading', { name: 'Ganzkörper kurz' }).closest('li')!;
    expect(legs.textContent).toContain('0 Übungen');
    expect(legs.textContent).not.toContain('Min');
    await expectNoA11yViolations(container);
  });

  it('searches by name and tag and offers to clear the search', async () => {
    await setup([LEGS, PUSH]);
    const search = screen.getByRole('searchbox', { name: 'Pläne durchsuchen' });
    fireEvent.input(search, { target: { value: 'ganzkoerper' } });
    expect(screen.getAllByRole('heading', { level: 2 }).map((h) => h.textContent?.trim())).toEqual([
      'Ganzkörper kurz',
    ]);
    fireEvent.input(search, { target: { value: 'oberkörper' } });
    expect(screen.getByRole('heading', { level: 2 }).textContent).toContain('Tag A · Push');
    fireEvent.input(search, { target: { value: 'Rücken' } });
    expect(screen.getByTestId('plan-no-results').textContent).toContain('„Rücken“');
    fireEvent.click(screen.getByRole('button', { name: 'Suche zurücksetzen' }));
    expect(screen.getAllByRole('heading', { level: 2 })).toHaveLength(2);
  });

  it('opens the plan menu as a sheet', async () => {
    const { open } = await setup([PUSH]);
    fireEvent.click(screen.getByRole('button', { name: 'Aktionen für Tag A · Push' }));
    expect(open).toHaveBeenCalledWith(PlanMenu, {
      label: 'Tag A · Push',
      data: { id: 'p1', name: 'Tag A · Push' },
    });
  });

  it('shows the empty state and a loading hint', async () => {
    const { container } = await setup([]);
    expect(screen.getByRole('heading', { name: 'Noch keine Pläne' })).toBeTruthy();
    expect(screen.getByRole('link', { name: 'Ersten Plan erstellen' }).getAttribute('href')).toBe(
      '/plans/new',
    );
    await expectNoA11yViolations(container);
  });

  it('puts the AI questionnaire first without any plan and program', async () => {
    const { container } = await setup([], { withoutProgram: true });
    expect(
      screen.getByRole('heading', { level: 2, name: 'Lass dir deinen Plan erstellen' }),
    ).toBeTruthy();
    expect(screen.getByRole('link', { name: 'Fragebogen starten' }).getAttribute('href')).toBe(
      '/onboarding',
    );
    expect(screen.getByRole('link', { name: 'Plan selbst erstellen' }).getAttribute('href')).toBe(
      '/plans/new',
    );
    expect(screen.getByRole('button', { name: 'Importieren' })).toBeTruthy();
    await expectNoA11yViolations(container);
  });

  it('imports a chosen plan file and opens the new plan (#63)', async () => {
    const { open, navigate, container } = await setup([PUSH], { imported: 'p9' });
    const toast = vi.spyOn(TestBed.inject(ToastService), 'show');
    const input = container.querySelector<HTMLInputElement>('[data-testid="plan-import-file"]')!;
    const click = vi.spyOn(input, 'click').mockImplementation(() => undefined);
    fireEvent.click(screen.getByRole('button', { name: 'Importieren' }));
    expect(click).toHaveBeenCalled();
    expect(input.accept).toBe('.gymprint,.localift,.json,application/json');

    const file = new File(['{}'], 'push.gymprint.json');
    fireEvent.change(input, { target: { files: [file] } });
    expect(open).toHaveBeenCalledWith(PlanImportSheet, {
      label: 'Plan importieren',
      data: { file },
    });
    await vi.waitFor(() => expect(navigate).toHaveBeenCalledWith(['/plans', 'p9']));
    expect(toast).toHaveBeenCalledWith('Plan importiert.');
  });

  it('offers the import in the empty state', async () => {
    await setup([]);
    expect(screen.getByRole('button', { name: 'Importieren' })).toBeTruthy();
  });

  it('opens the import dialog with the file shared to the app (#63)', async () => {
    const { open, files, shared, navigate } = await setup([PUSH], {
      query: { import: 'shared' },
    });
    await vi.waitFor(() =>
      expect(open).toHaveBeenCalledWith(PlanImportSheet, {
        label: 'Plan importieren',
        data: { file: shared },
      }),
    );
    expect(files.takeSharedFile).toHaveBeenCalledTimes(1);
    // Erst den Parameter entfernen, sonst schlösse die Navigation den Dialog
    expect(navigate).toHaveBeenCalledWith(
      [],
      expect.objectContaining({ queryParams: { import: null }, replaceUrl: true }),
    );
    expect(navigate.mock.invocationCallOrder[0]).toBeLessThan(open.mock.invocationCallOrder[0]!);
  });

  it('shows a loading hint until the local database is open', async () => {
    await setup(null);
    expect(screen.getByRole('status').textContent).toContain('Pläne werden geladen');
  });
});
