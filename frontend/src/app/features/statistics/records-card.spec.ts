import { type WritableSignal, signal } from '@angular/core';
import { fireEvent, render, screen } from '@testing-library/angular';

import { ExerciseLibraryService } from '../../core/exercises/exercise-library.service';
import {
  type QueryState,
  type RecordResponse,
  StatisticsService,
} from '../../core/statistics/statistics.service';
import { expectNoA11yViolations } from '../../../testing/a11y';
import { provideTestTranslations } from '../../../testing/translations';
import { StatisticsRecordsCard } from './records-card';

function record(
  exerciseId: string,
  muscleGroup: string,
  date: string,
  overrides: Partial<RecordResponse> = {},
): RecordResponse {
  return {
    exerciseId,
    muscleGroup,
    trackingType: 'reps_weight',
    kind: 'heaviest_weight',
    reps: 5,
    value: 100,
    unit: 'kg',
    sessionId: `s-${exerciseId}`,
    achievedAt: `${date}T18:00:00Z`,
    date,
    ...overrides,
  };
}

describe('StatisticsRecordsCard', () => {
  let state: WritableSignal<QueryState<readonly RecordResponse[]>>;

  async function setup(records: readonly RecordResponse[]) {
    state = signal({
      status: 'ready',
      value: records,
      fetchedAt: '2026-11-26T08:00:00Z',
      stale: false,
    });
    return render(StatisticsRecordsCard, {
      providers: [
        provideTestTranslations(),
        { provide: StatisticsService, useValue: { query: () => state } },
        {
          provide: ExerciseLibraryService,
          useValue: {
            exercises: () => [
              { id: 'bench', nameDe: 'Bankdrücken', nameEn: 'Bench press' },
              { id: 'row', nameDe: 'Rudern', nameEn: 'Row' },
            ],
          },
        },
      ],
    });
  }

  it('filters by muscle group and drops a filter whose group is gone after reloading', async () => {
    const { fixture } = await setup([
      record('bench', 'chest', '2026-11-20'),
      record('row', 'lats', '2026-11-10'),
    ]);
    expect(screen.getAllByText('Bankdrücken').length).toBeGreaterThan(0);
    expect(screen.getAllByText('Rudern').length).toBeGreaterThan(0);

    fireEvent.click(screen.getByRole('button', { name: 'Latissimus' }));
    fixture.detectChanges();
    expect(screen.queryAllByText('Bankdrücken')).toHaveLength(0);

    // Neu geladen ohne Latissimus: keine Chips mehr, also auch kein unsichtbarer Filter
    state.set({
      status: 'ready',
      value: [record('bench', 'chest', '2026-11-20')],
      fetchedAt: '2026-11-26T09:00:00Z',
      stale: false,
    });
    fixture.detectChanges();
    expect(screen.queryByRole('group')).toBeNull();
    expect(screen.getAllByText('Bankdrücken').length).toBeGreaterThan(0);
    await expectNoA11yViolations(fixture.nativeElement);
  });

  it('keeps the same exercise with two tracking types apart', async () => {
    await setup([
      record('bench', 'chest', '2026-11-20'),
      record('bench', 'chest', '2026-11-12', { trackingType: 'reps_bodyweight', value: 20 }),
    ]);
    expect(screen.getAllByText('Bankdrücken')).toHaveLength(2);
  });
});
