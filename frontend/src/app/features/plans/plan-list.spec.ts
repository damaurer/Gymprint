import { signal } from '@angular/core';
import { provideRouter } from '@angular/router';
import { fireEvent, render, screen, within } from '@testing-library/angular';

import type { Plan } from '../../core/plans/plan';
import { PlanService } from '../../core/plans/plan.service';
import { SheetService } from '../../shared/ui/sheet/sheet.service';
import { expectNoA11yViolations } from '../../../testing/a11y';
import { provideTestTranslations } from '../../../testing/translations';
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

async function setup(plans: Plan[] | null) {
  const open = vi.fn().mockReturnValue({ result: Promise.resolve(undefined), close: vi.fn() });
  const result = await render(PlanList, {
    providers: [
      provideTestTranslations(),
      provideRouter([]),
      { provide: PlanService, useValue: { plans: signal(plans) } },
      { provide: SheetService, useValue: { open } },
    ],
  });
  return { ...result, open };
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

  it('shows a loading hint until the local database is open', async () => {
    await setup(null);
    expect(screen.getByRole('status').textContent).toContain('Pläne werden geladen');
  });
});
