import { signal } from '@angular/core';
import { ActivatedRoute, Router, convertToParamMap, provideRouter } from '@angular/router';
import { fireEvent, render, screen, within } from '@testing-library/angular';

import { type SessionResult, WorkoutResults } from '../../../core/workout/workout-result';
import { ToastService } from '../../../shared/ui/toast/toast.service';
import { expectNoA11yViolations } from '../../../../testing/a11y';
import { provideTestTranslations } from '../../../../testing/translations';
import { Result } from './result';

const RESULT: SessionResult = {
  id: 's1',
  planName: 'Tag B · Pull',
  startedAt: '2026-11-26T08:00:00.000Z',
  endedAt: '2026-11-26T08:58:24.000Z',
  totals: {
    durationSeconds: 3504,
    activeSeconds: 2470,
    pauseSeconds: 1034,
    setCount: 19,
    volumeKg: 8420,
    workSeconds: 0,
    distanceMeters: 0,
    planFulfillmentPercent: 95,
  },
  records: [
    {
      exerciseId: 'lat',
      exerciseName: 'Latzug breit',
      trackingType: 'reps_weight',
      setId: 'x',
      kind: 'heaviest_weight',
      reps: 9,
      value: 62.5,
    },
  ],
  comparisons: [
    {
      exerciseId: 'pull',
      exerciseName: 'Klimmzüge',
      direction: 'up',
      field: 'reps',
      delta: 1,
    },
    { exerciseId: 'row', exerciseName: 'Rudern am Kabel', direction: 'same' },
    {
      exerciseId: 'face',
      exerciseName: 'Face Pulls',
      direction: 'down',
      field: 'reps',
      delta: -1,
    },
  ],
  comparable: true,
  skipped: [],
  replaced: [],
  rating: null,
  note: '',
  fromServer: true,
};

async function setup(result: SessionResult | null | undefined = RESULT) {
  const state = signal(result);
  const rate = vi.fn().mockResolvedValue(undefined);
  const saveNote = vi.fn().mockResolvedValue(undefined);
  const show = vi.fn();
  const view = await render(Result, {
    providers: [
      provideTestTranslations(),
      provideRouter([]),
      { provide: WorkoutResults, useValue: { result: () => state, rate, saveNote } },
      { provide: ToastService, useValue: { show } },
      {
        provide: ActivatedRoute,
        useValue: { snapshot: { paramMap: convertToParamMap({ id: 's1' }) } },
      },
    ],
  });
  return { ...view, state, rate, saveNote, show };
}

describe('Result', () => {
  it('zeigt Dauer, aktive Zeit und Pause, Kacheln, Bestleistung und Vergleich (Artboard Ergebnis)', async () => {
    const { container } = await setup();
    expect(screen.getByRole('heading', { level: 1 }).textContent).toContain(
      'Tag B · Pull · gespeichert',
    );
    expect(screen.getByTestId('result-duration').textContent?.trim()).toBe('58:24');
    expect(screen.getByTestId('result-times').textContent?.replace(/\s+/g, ' ').trim()).toBe(
      'aktiv 41:10 Pausen 17:14',
    );
    expect(screen.getByTestId('result-sets').textContent?.trim()).toBe('19');
    expect(screen.getByTestId('result-volume').textContent?.replace(/\s+/g, ' ').trim()).toBe(
      '8.420 kg',
    );
    expect(screen.getByTestId('result-fulfillment').textContent?.trim()).toBe('95 %');
    const record = screen.getByTestId('result-record');
    expect(record.textContent).toContain('Latzug breit');
    expect(record.textContent).toContain('Schwerstes Gewicht: 62,5 kg × 9');
    const rows = screen.getAllByTestId('result-comparison');
    expect(rows.map((row) => row.querySelector('.comparison-value')?.textContent?.trim())).toEqual([
      '+1 Wdh.',
      'gleich',
      '−1 Wdh.',
    ]);
    expect(rows[0]!.textContent).toContain('Klimmzüge: mehr, +1 Wdh.');
    expect(screen.queryByTestId('result-local')).toBeNull();
    expect(screen.getByRole('button', { name: 'Fertig' })).toBeTruthy();
    await expectNoA11yViolations(container);
  });

  it('speichert Bewertung und Notiz an der Einheit (FA-RES-03) und geht mit „Fertig“ zur Startseite', async () => {
    const { rate, saveNote, show, state, fixture } = await setup();
    const router = fixture.debugElement.injector.get(Router);
    const navigate = vi.spyOn(router, 'navigate').mockResolvedValue(true);
    const ratings = within(screen.getByRole('group', { name: 'Wie war das Training?' }));
    fireEvent.click(ratings.getByRole('button', { name: 'Gut' }));
    expect(rate).toHaveBeenCalledWith('s1', 4);

    // Gewählte Bewertung erneut antippen nimmt sie zurück
    state.set({ ...RESULT, rating: 4 });
    fixture.detectChanges();
    expect(ratings.getByRole('button', { name: 'Gut' }).getAttribute('aria-pressed')).toBe('true');
    fireEvent.click(ratings.getByRole('button', { name: 'Gut' }));
    expect(rate).toHaveBeenLastCalledWith('s1', null);

    const note = screen.getByRole('textbox', { name: 'Notiz' });
    fireEvent.input(note, { target: { value: 'Schulter frei' } });
    fireEvent.click(screen.getByRole('button', { name: 'Fertig' }));
    await fixture.whenStable();
    expect(saveNote).toHaveBeenCalledWith('s1', 'Schulter frei');
    expect(show).toHaveBeenCalledWith('Notiz gespeichert.');
    expect(navigate).toHaveBeenCalledWith(['/']);
  });

  it('zeigt im Gerät berechnete Werte, ohne Plan und ohne frühere Einheit', async () => {
    const { container } = await setup({
      ...RESULT,
      planName: null,
      totals: {
        ...RESULT.totals,
        volumeKg: 0,
        workSeconds: 1500,
        distanceMeters: 5000,
        planFulfillmentPercent: null,
      },
      records: [],
      comparisons: null,
      comparable: false,
      fromServer: false,
    });
    expect(screen.getByRole('heading', { level: 1 }).textContent).toContain('Freies Training');
    expect(screen.getByTestId('result-work').textContent?.trim()).toBe('25:00');
    expect(screen.getByTestId('result-distance').textContent?.trim()).toBe('5,0 km');
    expect(screen.queryByTestId('result-volume')).toBeNull();
    expect(screen.getByTestId('result-fulfillment').textContent?.trim()).toBe('ohne Plan');
    // Ohne Plan kommt der Vergleich auch beim nächsten Mal nicht
    expect(screen.getByTestId('result-free').textContent?.trim()).toBe(
      'Ohne Plan gibt es keinen Vergleich mit dem letzten Mal.',
    );
    expect(screen.queryByTestId('result-first')).toBeNull();
    expect(screen.getByTestId('result-local')).toBeTruthy();
    await expectNoA11yViolations(container);
  });

  it('verspricht den Vergleich beim nächsten Mal nur mit Plan', async () => {
    await setup({ ...RESULT, comparisons: null });
    expect(screen.getByTestId('result-first')).toBeTruthy();
    expect(screen.queryByTestId('result-free')).toBeNull();
  });

  it('speichert die Notiz beim Verlassen des Felds und danach mit „Fertig“ nur einmal', async () => {
    const { saveNote, show, fixture } = await setup();
    const router = fixture.debugElement.injector.get(Router);
    vi.spyOn(router, 'navigate').mockResolvedValue(true);
    const note = screen.getByRole('textbox', { name: 'Notiz' });
    fireEvent.input(note, { target: { value: 'Schulter frei ' } });
    // Antippen von „Fertig“ verlässt zuerst das Feld; die lokale Einheit hat die Notiz da noch nicht
    fireEvent.blur(note);
    fireEvent.click(screen.getByRole('button', { name: 'Fertig' }));
    await fixture.whenStable();
    expect(saveNote).toHaveBeenCalledTimes(1);
    expect(saveNote).toHaveBeenCalledWith('s1', 'Schulter frei');
    expect(show).toHaveBeenCalledTimes(1);
  });

  it('meldet eine Einheit, die es nicht gibt (z. B. gelöscht)', async () => {
    await setup(null);
    expect(screen.getByText('Training nicht gefunden')).toBeTruthy();
  });
});
