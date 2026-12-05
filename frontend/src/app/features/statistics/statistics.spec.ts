import { type WritableSignal, signal } from '@angular/core';
import { ActivatedRoute, Router, convertToParamMap, provideRouter } from '@angular/router';
import { DeferBlockState, TestBed } from '@angular/core/testing';
import { fireEvent, render, screen, within } from '@testing-library/angular';
import { BehaviorSubject } from 'rxjs';

import { ExerciseLibraryService } from '../../core/exercises/exercise-library.service';
import { SessionHistory } from '../../core/history/session-history';
import { ConnectivityService } from '../../core/offline/connectivity.service';
import type { WeeklyStat } from '../../core/statistics/statistics';
import {
  type QueryState,
  StatisticsService,
  type StatisticsSummary,
  localSummary,
} from '../../core/statistics/statistics.service';
import { expectNoA11yViolations } from '../../../testing/a11y';
import { provideTestTranslations } from '../../../testing/translations';
import { Statistics } from './statistics';

const NOW = new Date('2026-11-26T08:00:00Z');

function week(weekStart: string, overrides: Partial<WeeklyStat> = {}): WeeklyStat {
  return {
    weekStart,
    sessionCount: 2,
    plannedCount: null,
    durationSeconds: 7200,
    strengthSeconds: 6000,
    intervalSeconds: 600,
    enduranceSeconds: 600,
    activeSeconds: 3000,
    setCount: 30,
    volumeKg: 5000,
    distanceMeters: 0,
    personalRecordCount: 1,
    planFulfillmentSum: 0,
    planFulfillmentCount: 0,
    muscleGroups: [
      { group: 'chest', sets: 20, volumeKg: 3000 },
      { group: 'lats', sets: 9, volumeKg: 2000 },
      { group: 'calves', sets: 1, volumeKg: 0 },
    ],
    ...overrides,
  };
}

const WEEKS = [
  week('2026-11-23', { sessionCount: 3 }),
  week('2026-11-16', {
    sessionCount: 1,
    durationSeconds: 3600,
    strengthSeconds: 3600,
    intervalSeconds: 0,
    enduranceSeconds: 0,
  }),
  week('2026-11-02'),
  week('2026-10-19', { sessionCount: 4 }),
];

function summary(weeks: readonly WeeklyStat[], asOf = '2026-11-26T07:30:00Z'): StatisticsSummary {
  return localSummary(weeks, '4w', { now: NOW, zone: 'UTC', weekStart: 1, asOf });
}

describe('Statistics', () => {
  let view: WritableSignal<StatisticsSummary | undefined>;
  let online: WritableSignal<boolean>;
  let params: BehaviorSubject<ReturnType<typeof convertToParamMap>>;
  const loading = signal<QueryState<unknown>>({ status: 'loading' });

  async function setup(value: StatisticsSummary | undefined, period?: string) {
    view = signal(value);
    online = signal(true);
    params = new BehaviorSubject(convertToParamMap(period ? { period } : {}));
    const result = await render(Statistics, {
      deferBlockStates: DeferBlockState.Complete,
      providers: [
        provideTestTranslations(),
        provideRouter([]),
        { provide: ActivatedRoute, useValue: { queryParamMap: params } },
        {
          provide: StatisticsService,
          useValue: { summary: () => view, query: () => loading, revision: signal('') },
        },
        { provide: ConnectivityService, useValue: { online, offline: () => !online() } },
        { provide: SessionHistory, useValue: { records: () => signal([]) } },
        { provide: ExerciseLibraryService, useValue: { exercises: () => [] } },
      ],
    });
    return result;
  }

  it('shows the key figures with the change to the previous period', async () => {
    await setup(summary(WEEKS));
    const sessions = screen.getByTestId('kpi-sessions');
    expect(sessions.textContent).toContain('Trainings');
    expect(sessions.textContent).toContain('6');
    // 6 gegen 4 im Vorzeitraum
    expect(within(sessions).getByText('Veränderung zum Vorzeitraum: +50 %')).toBeTruthy();
    expect(screen.getByTestId('kpi-streak').textContent).toContain('2 Wochen');
    expect(screen.getByTestId('kpi-adherence').textContent).toContain('75 %');
  });

  it('draws every card with a statement, and the table shows the same series as the chart', async () => {
    await setup(summary(WEEKS));
    const frequency = screen.getByTestId('card-frequency');
    expect(within(frequency).getByRole('heading', { name: 'Häufigkeit' })).toBeTruthy();
    expect(frequency.textContent).toContain('1,5 Trainings pro Woche, Ziel 1');
    const values = summary(WEEKS).weeks.map((w) => String(w.sessionCount));
    fireEvent.click(within(frequency).getByRole('button', { name: 'Als Tabelle' }));
    const rows = within(within(frequency).getByRole('list', { name: 'Häufigkeit' })).getAllByRole(
      'listitem',
    );
    expect(rows.map((row) => row.textContent?.replace(/\s+/g, ' ').trim())).toEqual(
      ['KW 45', 'KW 46', 'KW 47', 'KW 48'].map((label, i) => `${label} Trainings ${values[i]}`),
    );

    const time = screen.getByTestId('card-time');
    expect(time.textContent).toContain('Ø 75 min pro Woche, davon 87 % Kraft');
    expect(within(time).getByRole('button', { name: /Intervall/ })).toBeTruthy();

    const muscles = screen.getByTestId('card-muscles');
    expect(muscles.textContent).toContain('Am meisten: Brust mit 60 Sätzen');
    expect(muscles.textContent).toContain('Vernachlässigt');

    expect(screen.getByTestId('card-progress')).toBeTruthy();
    expect(screen.getByTestId('card-calendar')).toBeTruthy();
    expect(screen.getByTestId('card-records')).toBeTruthy();
    await expectNoA11yViolations(document.body);
  });

  it('switches the volume to stacked bars by muscle group', async () => {
    await setup(summary(WEEKS));
    const volume = screen.getByTestId('card-volume');
    expect(within(volume).queryByRole('group', { name: 'Anteile ein- und ausblenden' })).toBeNull();
    fireEvent.click(within(volume).getByRole('radio', { name: 'Nach Muskelgruppe' }));
    const legend = within(volume).getByRole('group', { name: 'Anteile ein- und ausblenden' });
    expect(
      within(legend)
        .getAllByRole('button')
        .map((b) => b.textContent?.trim()),
    ).toEqual(['Brust', 'Latissimus']);
  });

  it('keeps the period in the URL', async () => {
    await setup(summary(WEEKS), '3m');
    expect(screen.getByRole('button', { name: '3 Monate' }).getAttribute('aria-pressed')).toBe(
      'true',
    );
    const router = TestBed.inject(Router);
    const navigate = vi.spyOn(router, 'navigate').mockResolvedValue(true);
    fireEvent.click(screen.getByRole('button', { name: '1 Jahr' }));
    expect(navigate).toHaveBeenCalledWith(
      [],
      expect.objectContaining({ queryParams: { period: '1y' }, replaceUrl: true }),
    );
  });

  it('shows the last loaded state offline with its date', async () => {
    await setup(summary(WEEKS));
    online.set(false);
    await screen.findByTestId('statistics-asof');
    expect(screen.getByTestId('statistics-asof').textContent).toContain(
      'Offline · Stand vom 26. November 2026',
    );
  });

  it('explains with fewer than two weeks of data and lists the values so far', async () => {
    await setup(summary([week('2026-11-23', { sessionCount: 2 })]));
    const few = screen.getByTestId('statistics-few');
    expect(few.textContent).toContain('ab zwei Wochen');
    expect(within(few).getAllByRole('listitem')[0]!.textContent?.replace(/\s+/g, ' ')).toContain(
      'KW 48',
    );
    expect(screen.queryByTestId('card-frequency')).toBeNull();
    await expectNoA11yViolations(document.body);
  });

  it('shows the empty state without any workout', async () => {
    await setup(summary([]));
    expect(screen.getByRole('heading', { name: 'Noch keine Statistik' })).toBeTruthy();
    expect(screen.getByRole('link', { name: 'Zu den Plänen' })).toBeTruthy();
  });

  it('shows skeletons while loading', async () => {
    await setup(undefined);
    expect(screen.getByText('Statistik wird geladen')).toBeTruthy();
  });
});
