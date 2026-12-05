import { signal } from '@angular/core';
import { render, screen } from '@testing-library/angular';

import {
  type NutritionResponse,
  type QueryState,
  StatisticsService,
} from '../../core/statistics/statistics.service';
import { expectNoA11yViolations } from '../../../testing/a11y';
import { provideTestTranslations } from '../../../testing/translations';
import { StatisticsNutritionCard } from './nutrition-card';

const GOALS = { kcal: 2500, proteinG: 180, carbsG: 280, fatG: 75, waterMl: 3000 };

function day(date: string, kcal: number, entries = 2, goals = GOALS) {
  return { date, kcal, proteinG: 150, carbsG: 200, fatG: 60, waterMl: 2000, entries, goals };
}

async function setup(days: NutritionResponse['days']) {
  const state = signal<QueryState<NutritionResponse>>({
    status: 'ready',
    value: {
      from: '2026-10-31',
      to: '2026-11-27',
      goals: GOALS,
      days,
    },
    fetchedAt: '2026-11-27T08:00:00Z',
    stale: false,
  });
  return render(StatisticsNutritionCard, {
    inputs: { period: '4w' },
    providers: [
      provideTestTranslations(),
      { provide: StatisticsService, useValue: { query: () => state } },
    ],
  });
}

describe('StatisticsNutritionCard', () => {
  it('compares the days with entries against the goal valid on each day', async () => {
    const view = await setup([
      day('2026-11-25', 2400),
      // Damals galt ein niedrigeres Ziel: zählt nicht als „im Ziel“
      day('2026-11-26', 2400, 3, { ...GOALS, kcal: 2000 }),
      day('2026-11-27', 0, 0),
    ]);

    const card = screen.getByTestId('card-nutrition');
    expect(card.textContent?.replace(/\s+/g, ' ')).toMatch(/2\.400.kcal/);
    expect(card.textContent).toContain('an 2 Tagen, 1 davon im Ziel');
    await expectNoA11yViolations(view.container);
  });

  it('stays hidden without entries', async () => {
    await setup([day('2026-11-27', 0, 0)]);
    expect(screen.queryByTestId('card-nutrition')).toBeNull();
  });
});
