import { type WritableSignal, signal } from '@angular/core';
import { fireEvent, render, screen, within } from '@testing-library/angular';

import { ExerciseLibraryService } from '../../core/exercises/exercise-library.service';
import { SessionHistory } from '../../core/history/session-history';
import type { LocalRecord } from '../../core/offline/local-db';
import {
  type ProgressResponse,
  type QueryState,
  type StatisticsRequest,
  StatisticsService,
} from '../../core/statistics/statistics.service';
import { expectNoA11yViolations } from '../../../testing/a11y';
import { provideTestTranslations } from '../../../testing/translations';
import { ExerciseProgress } from './exercise-progress';

const RESPONSE: ProgressResponse = {
  exerciseId: 'bench',
  from: '2025-11-30',
  to: '2026-11-29',
  trackingTypes: ['reps_weight'],
  points: [
    {
      sessionId: 's1',
      date: '2026-09-07',
      endedAt: '2026-09-07T18:00:00Z',
      trackingType: 'reps_weight',
      values: { heaviest_weight: 55, estimated_max: 66.5 },
      records: ['heaviest_weight', 'estimated_max'],
    },
    {
      sessionId: 's2',
      date: '2026-10-05',
      endedAt: '2026-10-05T18:00:00Z',
      trackingType: 'reps_weight',
      values: { heaviest_weight: 52.5, estimated_max: 63 },
      records: [],
    },
    {
      sessionId: 's3',
      date: '2026-11-23',
      endedAt: '2026-11-23T18:00:00Z',
      trackingType: 'reps_weight',
      values: { heaviest_weight: 62.5, estimated_max: 72.9 },
      records: ['heaviest_weight'],
    },
  ],
  markers: [],
};

function session(id: string, startedAt: string, exerciseId: string, name: string): LocalRecord {
  return {
    id,
    fieldClock: {},
    startedAt,
    endedAt: startedAt,
    exercises: [
      {
        id: `${id}-1`,
        exerciseId,
        exerciseName: name,
        trackingType: 'reps_weight',
        sets: [{ id: `${id}-s`, position: 0, setType: 'normal', weightKg: 50, reps: 8 }],
      },
    ],
  } as unknown as LocalRecord;
}

describe('ExerciseProgress', () => {
  let state: WritableSignal<QueryState<ProgressResponse>>;
  let requests: (() => StatisticsRequest | null)[];

  async function setup(inputs: Record<string, unknown>, records: LocalRecord[] = []) {
    state = signal<QueryState<ProgressResponse>>({
      status: 'ready',
      value: RESPONSE,
      fetchedAt: '2026-11-26T07:00:00Z',
      stale: false,
    });
    requests = [];
    return render(ExerciseProgress, {
      inputs,
      providers: [
        provideTestTranslations(),
        {
          provide: StatisticsService,
          useValue: {
            query: (request: () => StatisticsRequest | null) => {
              requests.push(request);
              return state;
            },
          },
        },
        { provide: SessionHistory, useValue: { records: () => signal(records) } },
        {
          provide: ExerciseLibraryService,
          useValue: {
            exercises: () => [
              { id: 'bench', nameDe: 'Bankdrücken', nameEn: 'Bench press' },
              { id: 'squat', nameDe: 'Kniebeuge', nameEn: 'Squat' },
            ],
          },
        },
      ],
    });
  }

  it('shows the metric of the tracking type with records highlighted (compact)', async () => {
    await setup({ exerciseId: 'bench', mode: 'compact' });
    expect(requests[0]!()).toEqual({
      key: 'statistics:progress:bench:1y',
      url: '/api/statistics/exercises/bench',
      params: { period: '1y' },
    });
    expect(screen.getByText('Schwerstes Gewicht +7,5 kg seit 7. Sept.')).toBeTruthy();
    expect(screen.getByText('Zuletzt').nextElementSibling?.textContent).toBe('62,5 kg');
    expect(screen.getByText('Bestwert').nextElementSibling?.textContent).toBe('62,5 kg');
    expect(screen.getByRole('img').getAttribute('aria-label')).toBe(
      '3 Trainings, 2 mit Bestleistung, Bestwert 62,5 kg',
    );

    fireEvent.click(screen.getByRole('button', { name: 'Als Tabelle' }));
    const rows = within(
      screen.getByRole('list', { name: 'Fortschritt · Bankdrücken' }),
    ).getAllByRole('listitem');
    // Dieselben Punkte wie im Diagramm, Bestleistungen als Hinweis
    expect(rows.map((row) => row.textContent?.replace(/\s+/g, ' ').trim())).toEqual([
      '7. Sept. Schwerstes Gewicht 55 kg Hinweis Bestleistung',
      '5. Okt. Schwerstes Gewicht 52,5 kg Hinweis',
      '23. Nov. Schwerstes Gewicht 62,5 kg Hinweis Bestleistung',
    ]);
    await expectNoA11yViolations(document.body);
  });

  it('switches between best weight and estimated maximum for strength', async () => {
    await setup({ exerciseId: 'bench' });
    fireEvent.click(screen.getByRole('radio', { name: 'Geschätztes Maximum' }));
    expect(screen.getByText('Geschätztes Maximum +6,4 kg seit 7. Sept.')).toBeTruthy();
  });

  it('picks an exercise from the recently trained ones and by search (full)', async () => {
    await setup({ mode: 'full', period: '3m' }, [
      session('a', '2026-11-20T10:00:00Z', 'bench', 'Bankdrücken'),
      session('b', '2026-11-10T10:00:00Z', 'squat', 'Kniebeuge'),
    ]);
    const choices = screen.getByRole('group', { name: 'Zuletzt trainiert' });
    expect(
      within(choices)
        .getAllByRole('button')
        .map((b) => b.textContent?.trim()),
    ).toEqual(['Bankdrücken', 'Kniebeuge']);
    expect(requests[0]!()?.key).toBe('statistics:progress:bench:3m');
    fireEvent.input(screen.getByLabelText('Übung suchen'), { target: { value: 'knie' } });
    const matches = screen.getByRole('group', { name: 'Passende Übungen' });
    fireEvent.click(within(matches).getByRole('button', { name: 'Kniebeuge' }));
    expect(requests[0]!()?.key).toBe('statistics:progress:squat:3m');
    await expectNoA11yViolations(document.body);
  });

  it('says so offline when nothing is cached, and shows the date of a cached answer', async () => {
    await setup({ exerciseId: 'bench' });
    state.set({ status: 'unavailable' });
    await screen.findByTestId('progress-offline');
    state.set({ status: 'ready', value: RESPONSE, fetchedAt: '2026-11-20T07:00:00Z', stale: true });
    expect(await screen.findByText('Stand vom 20. November 2026')).toBeTruthy();
  });

  it('explains an exercise without workouts in the period', async () => {
    await setup({ exerciseId: 'bench' });
    state.set({
      status: 'ready',
      value: { ...RESPONSE, points: [] },
      fetchedAt: '2026-11-26T07:00:00Z',
      stale: false,
    });
    expect(
      await screen.findByText('Mit dieser Übung gibt es im Zeitraum noch kein Training.'),
    ).toBeTruthy();
  });
});
