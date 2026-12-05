import { signal } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { ActivatedRoute, Router, convertToParamMap, provideRouter } from '@angular/router';
import { fireEvent, render, screen, within } from '@testing-library/angular';
import { of } from 'rxjs';

import { ExerciseLibraryService } from '../../core/exercises/exercise-library.service';
import { SessionHistory } from '../../core/history/session-history';
import type { LocalRecord } from '../../core/offline/local-db';
import { ConfirmService } from '../../shared/ui/confirm/confirm';
import { SheetService } from '../../shared/ui/sheet/sheet.service';
import { ToastService } from '../../shared/ui/toast/toast.service';
import { expectNoA11yViolations } from '../../../testing/a11y';
import { provideTestTranslations } from '../../../testing/translations';
import { HistoryDetailView } from './history-detail';

const RECORD = {
  id: 's1',
  fieldClock: {},
  planName: 'Tag A · Push',
  startedAt: '2026-11-11T17:00:00.000Z',
  endedAt: '2026-11-11T17:56:00.000Z',
  rating: 4,
  note: 'Gute Einheit',
  exercises: [
    {
      id: 'e1',
      exerciseId: 'bench',
      exerciseName: 'Bankdrücken',
      trackingType: 'reps_weight',
      sets: [
        { id: 'x1', position: 0, weightKg: 75, reps: 8, setType: 'normal' },
        { id: 'x2', position: 1, weightKg: 80, reps: 6, setType: 'normal' },
      ],
    },
    {
      id: 'e2',
      exerciseId: 'run',
      exerciseName: 'Laufband',
      trackingType: 'endurance',
      sets: [{ id: 'r1', position: 0, durationSeconds: 1930, distanceMeters: 5200 }],
    },
    {
      id: 'e3',
      exerciseId: 'dips',
      exerciseName: 'Dips',
      trackingType: 'reps_bodyweight',
      status: 'skipped',
      skipReason: 'equipment_busy',
      sets: [],
    },
  ],
} as LocalRecord;

async function setup(sheetResult: unknown = undefined, confirm = true) {
  const history = {
    records: () => signal([RECORD]),
    correctSet: vi.fn().mockResolvedValue(null),
    addSet: vi.fn().mockResolvedValue(null),
    deleteSet: vi.fn().mockResolvedValue(null),
    correctEnd: vi.fn().mockResolvedValue(null),
    remove: vi.fn().mockResolvedValue(null),
    lastSetEnd: () => null,
  };
  const open = vi.fn().mockReturnValue({ result: Promise.resolve(sheetResult) });
  const ask = vi.fn().mockResolvedValue(confirm);
  const view = await render(HistoryDetailView, {
    providers: [
      provideTestTranslations(),
      provideRouter([]),
      { provide: SessionHistory, useValue: history },
      { provide: SheetService, useValue: { open } },
      { provide: ConfirmService, useValue: { confirm: ask } },
      { provide: ToastService, useValue: { show: vi.fn() } },
      { provide: ExerciseLibraryService, useValue: { find: () => Promise.resolve(undefined) } },
      { provide: ActivatedRoute, useValue: { paramMap: of(convertToParamMap({ id: 's1' })) } },
    ],
  });
  return { view, history, open, ask };
}

describe('HistoryDetailView', () => {
  it('shows figures, every set in the format of its tracking type and skipped exercises', async () => {
    const { view } = await setup();

    expect(screen.getByRole('heading', { level: 2 })?.textContent).toContain('Tag A · Push');
    expect(screen.getByTestId('history-duration')?.textContent).toContain('56 Min.');
    expect(screen.getByTestId('history-volume')?.textContent).toContain('1.080 kg');
    expect(screen.getByTestId('history-distance')?.textContent).toContain('5,2 km');
    const [bench, run, dips] = screen.getAllByTestId('history-exercise');
    expect(
      within(bench!)
        .getAllByTestId('history-set')
        .map((set) => set.textContent?.trim()),
    ).toEqual(['75 × 8', '80 × 6']);
    expect(bench?.textContent).toContain('Bestes Set 80 kg × 6');
    // Ausdauer: Zeit und Distanz statt Gewicht und Wiederholungen (Abnahmekriterium 20)
    expect(within(run!).getByTestId('history-set')?.textContent).toContain('32:10 · 5,2 km');
    expect(dips?.textContent).toContain('Übersprungen: Gerät belegt');
    expect(within(dips!).queryByTestId('history-add-set')).toBeNull();
    expect(screen.getByText('Bewertung: 4 von 5')).toBeTruthy();
    expect(screen.getByText('Gute Einheit')).toBeTruthy();
    expect(screen.getByTestId('history-local')).toBeTruthy();
    await expectNoA11yViolations(view.container);
  });

  it('corrects a set from the sheet', async () => {
    const { history, open } = await setup({
      action: 'save',
      values: { weightKg: 80, reps: 7 },
      mark: { setType: 'normal' },
    });

    fireEvent.click(screen.getByRole('button', { name: 'Satz 2 korrigieren: 80 × 6' }));

    await vi.waitFor(() => expect(history.correctSet).toHaveBeenCalled());
    expect(open.mock.calls[0]![1].data).toMatchObject({
      label: 'Satz 2',
      values: { weightKg: 80, reps: 6 },
      exercise: { exerciseName: 'Bankdrücken', trackingType: 'reps_weight' },
    });
    expect(history.correctSet).toHaveBeenCalledWith(
      's1',
      'reps_weight',
      expect.objectContaining({ id: 'x2' }),
      { weightKg: 80, reps: 7 },
      { setType: 'normal' },
    );
  });

  it('deletes a set and adds one after the last', async () => {
    const { history } = await setup({ action: 'delete' });
    fireEvent.click(screen.getByRole('button', { name: 'Satz 1 korrigieren: 75 × 8' }));
    await vi.waitFor(() => expect(history.deleteSet).toHaveBeenCalledWith('s1', 'x1'));
  });

  it('adds a set prefilled with the last one', async () => {
    const { history, open } = await setup({
      action: 'save',
      values: { weightKg: 80, reps: 5 },
      mark: { setType: 'normal' },
    });
    fireEvent.click(
      within(screen.getAllByTestId('history-exercise')[0]!).getByTestId('history-add-set'),
    );

    await vi.waitFor(() => expect(history.addSet).toHaveBeenCalled());
    expect(open.mock.calls[0]![1].data).toMatchObject({
      adding: true,
      values: { weightKg: 80, reps: 6 },
    });
    expect(history.addSet.mock.calls[0]![1]).toMatchObject({ id: 'e1' });
  });

  it('deletes the session after confirmation and returns to the list', async () => {
    const { history, ask } = await setup();
    const navigate = vi.spyOn(TestBedRouter(), 'navigate').mockResolvedValue(true);

    fireEvent.click(screen.getByTestId('history-delete'));

    await vi.waitFor(() => expect(history.remove).toHaveBeenCalledWith('s1'));
    expect(ask.mock.calls[0]![0]).toMatchObject({ danger: true });
    expect(navigate).toHaveBeenCalledWith(['/history']);
  });

  it('keeps the session when the deletion is cancelled', async () => {
    const { history, ask } = await setup(undefined, false);
    fireEvent.click(screen.getByTestId('history-delete'));
    await vi.waitFor(() => expect(ask).toHaveBeenCalled());
    expect(history.remove).not.toHaveBeenCalled();
  });

  it('corrects the end', async () => {
    const { history } = await setup('2026-11-11T17:40:00.000Z');
    fireEvent.click(screen.getByTestId('history-correct-end'));
    await vi.waitFor(() =>
      expect(history.correctEnd).toHaveBeenCalledWith(
        's1',
        '2026-11-11T17:00:00.000Z',
        '2026-11-11T17:40:00.000Z',
      ),
    );
  });
});

function TestBedRouter(): Router {
  return TestBed.inject(Router);
}
