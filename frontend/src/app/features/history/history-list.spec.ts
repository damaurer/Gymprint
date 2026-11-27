import { signal } from '@angular/core';
import { provideRouter } from '@angular/router';
import { fireEvent, render, screen, within } from '@testing-library/angular';

import { SessionHistory } from '../../core/history/session-history';
import type { LocalRecord } from '../../core/offline/local-db';
import { expectNoA11yViolations } from '../../../testing/a11y';
import { provideTestTranslations } from '../../../testing/translations';
import { HISTORY_PAGE, HistoryList } from './history-list';

function session(id: string, startedAt: string, overrides: Record<string, unknown> = {}) {
  return {
    id,
    fieldClock: {},
    planName: 'Tag A · Push',
    startedAt,
    endedAt: new Date(Date.parse(startedAt) + 56 * 60_000).toISOString(),
    exercises: [
      {
        id: `${id}-e1`,
        exerciseId: 'bench',
        exerciseName: 'Bankdrücken',
        trackingType: 'reps_weight',
        sets: [
          { id: `${id}-1`, position: 0, weightKg: 75, reps: 8 },
          { id: `${id}-2`, position: 1, weightKg: 80, reps: 6 },
        ],
      },
    ],
    ...overrides,
  } as LocalRecord;
}

async function setup(records: LocalRecord[] | undefined) {
  const view = await render(HistoryList, {
    providers: [
      provideTestTranslations(),
      provideRouter([]),
      { provide: SessionHistory, useValue: { records: () => signal(records) } },
    ],
  });
  return view;
}

describe('HistoryList', () => {
  it('shows months with date, plan, figures and sets', async () => {
    const view = await setup([
      session('a', '2026-10-29T10:00:00.000Z', {
        planName: null,
        exercises: [
          {
            id: 'p',
            exerciseId: 'plank',
            exerciseName: 'Unterarmstütz',
            trackingType: 'hold_time',
            sets: [{ id: 'p1', durationSeconds: 90 }],
          },
        ],
      }),
      session('b', '2026-11-11T17:00:00.000Z'),
    ]);

    const months = screen.getAllByRole('heading', { level: 2 });
    expect(months.map((month) => month.textContent?.trim())).toEqual([
      'November 2026',
      'Oktober 2026',
    ]);
    const entries = screen.getAllByTestId('history-entry');
    expect(entries[0]?.textContent).toContain('Tag A · Push');
    expect(entries[0]?.textContent).toContain('56 Min. · 1.080 kg · 2 Sätze');
    // Halten: Arbeitszeit statt Volumen (FR-25)
    expect(entries[1]?.textContent).toContain('Freies Training');
    expect(entries[1]?.textContent).toContain('Arbeitszeit 1:30 · 1 Satz');
    expect(
      within(entries[0]!)
        .getByRole('link', { name: /Tag A · Push/ })
        ?.getAttribute('href'),
    ).toBe('/history/b');
    await expectNoA11yViolations(view.container);
  });

  it('opens a preview with the sets as a compact row', async () => {
    await setup([session('b', '2026-11-11T17:00:00.000Z')]);

    const toggle = screen.getByRole('button', { name: /Vorschau der Einheit/ });
    expect(toggle?.getAttribute('aria-expanded')).toBe('false');
    fireEvent.click(toggle);

    expect(toggle?.getAttribute('aria-expanded')).toBe('true');
    const preview = screen.getByTestId('history-preview');
    expect(preview?.textContent).toContain('75 × 8 · 80 × 6');
    expect(preview?.textContent).toContain('Bestes Set 80 kg × 6');
    expect(within(preview).getByRole('link', { name: 'Ganze Einheit ansehen' })).toBeTruthy();
  });

  it('loads long lists page by page', async () => {
    const records = Array.from({ length: 500 }, (_, index) =>
      session(`s${index}`, new Date(Date.UTC(2026, 10, 20) - index * 86_400_000).toISOString()),
    );
    await setup(records);

    expect(screen.getAllByTestId('history-entry')).toHaveLength(HISTORY_PAGE);
    fireEvent.click(screen.getByTestId('history-more'));
    expect(screen.getAllByTestId('history-entry')).toHaveLength(2 * HISTORY_PAGE);
    expect(screen.getByTestId('history-count')?.textContent).toContain('500 Einheiten');
  });

  it('points to the first workout when there is none', async () => {
    const view = await setup([]);

    expect(screen.getByTestId('history-empty')?.textContent).toContain('Noch keine Einheiten');
    expect(
      screen.getByRole('link', { name: 'Erstes Training starten' })?.getAttribute('href'),
    ).toBe('/plans');
    await expectNoA11yViolations(view.container);
  });
});
