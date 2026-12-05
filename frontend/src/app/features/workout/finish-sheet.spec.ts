import { fireEvent, render, screen } from '@testing-library/angular';

import type { WorkoutSummary } from '../../core/workout/workout';
import { expectNoA11yViolations } from '../../../testing/a11y';
import { provideTestTranslations } from '../../../testing/translations';
import { FinishSheet, type FinishSheetData } from './finish-sheet';
import { SHEET_DATA, SheetRef } from '../../shared/ui/sheet/sheet-ref';

const SUMMARY: WorkoutSummary = {
  durationSeconds: 23 * 60 + 41,
  activeSeconds: 450,
  pauseSeconds: 971,
  sets: 10,
  volumeKg: 5120,
  openExercises: 2,
  openSets: 7,
};

async function setup(data: FinishSheetData) {
  // Einheit aus einem früheren Test (lb) nicht übernehmen
  localStorage.clear();
  const close = vi.fn();
  const result = await render(FinishSheet, {
    providers: [
      provideTestTranslations(),
      { provide: SheetRef, useValue: { close } },
      { provide: SHEET_DATA, useValue: data },
    ],
  });
  return { ...result, close };
}

describe('FinishSheet', () => {
  it('fasst das Training zusammen und speichert (Artboard TrainingBeenden)', async () => {
    const { container, close } = await setup({ summary: SUMMARY, correction: null });
    expect(screen.getByRole('heading', { name: 'Training beenden?' })).toBeTruthy();
    expect(screen.getByTestId('summary-time').textContent).toContain('23:41');
    expect(screen.getByTestId('summary-sets').textContent).toContain('10');
    expect(screen.getByTestId('summary-volume').textContent).toContain('5.120 kg');
    expect(screen.getByTestId('summary-open').textContent).toContain(
      'Noch offen: 2 Übungen mit 7 Sätzen.',
    );
    expect(screen.queryByTestId('end-correction')).toBeNull();
    await expectNoA11yViolations(container);

    fireEvent.click(screen.getByRole('button', { name: 'Training speichern' }));
    expect(close).toHaveBeenCalledWith({ action: 'save' });
  });

  it('bietet Weitertrainieren und Abbrechen an', async () => {
    const { close } = await setup({ summary: SUMMARY, correction: null });
    fireEvent.click(screen.getByRole('button', { name: 'Weitertrainieren' }));
    expect(close).toHaveBeenLastCalledWith();
    fireEvent.click(screen.getByRole('button', { name: 'Training abbrechen' }));
    expect(close).toHaveBeenLastCalledWith({ action: 'discard' });
  });

  it('schlägt das Ende nach der letzten Eingabe vor und lässt es abwählen (FA-RES-01)', async () => {
    const corrected: WorkoutSummary = { ...SUMMARY, durationSeconds: 600 };
    const { close, fixture, container } = await setup({
      summary: SUMMARY,
      correction: { endedAt: '2026-11-26T10:02:00.000Z', summary: corrected },
    });
    expect(screen.getByTestId('end-correction').textContent).toContain('keine Eingabe');
    expect(screen.getByTestId('summary-time').textContent).toContain('10:00');
    await expectNoA11yViolations(container);
    fireEvent.click(screen.getByRole('button', { name: 'Training speichern' }));
    expect(close).toHaveBeenLastCalledWith({
      action: 'save',
      correctedEnd: '2026-11-26T10:02:00.000Z',
    });

    fireEvent.click(screen.getByRole('switch', { name: /Ende nach der letzten Eingabe/ }));
    fixture.detectChanges();
    expect(screen.getByTestId('summary-time').textContent).toContain('23:41');
    fireEvent.click(screen.getByRole('button', { name: 'Training speichern' }));
    expect(close).toHaveBeenLastCalledWith({ action: 'save' });
  });
});
