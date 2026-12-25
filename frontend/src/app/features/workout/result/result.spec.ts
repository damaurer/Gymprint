import { signal } from '@angular/core';
import { DeferBlockState } from '@angular/core/testing';
import { ActivatedRoute, Router, convertToParamMap, provideRouter } from '@angular/router';
import { fireEvent, render, screen, within } from '@testing-library/angular';

import { ExerciseLibraryService } from '../../../core/exercises/exercise-library.service';
import type { GymEquipment } from '../../../core/gyms/equipment';
import {
  EquipmentUpkeepService,
  type UpkeepCard,
} from '../../../core/gyms/equipment-upkeep.service';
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
  groups: [],
  exercises: [
    {
      exerciseId: 'pull',
      exerciseName: 'Klimmzug an der Maschine',
      trackingType: 'reps_assisted',
      summary: {
        setCount: 2,
        warmupCount: 1,
        repsTotal: 16,
        volumeKg: null,
        workSeconds: 0,
        distanceMeters: 0,
        bestSetId: 'a2',
        sides: null,
        longestSeconds: null,
        roundsTotal: null,
        paceSecondsPerKm: null,
        loadDistanceMeters: null,
      },
      bestSet: { id: 'a2', weightKg: 22.5, reps: 8 },
    },
    {
      exerciseId: 'lunge',
      exerciseName: 'Ausfallschritt',
      trackingType: 'reps_weight',
      summary: {
        setCount: 2,
        warmupCount: 0,
        repsTotal: 38,
        volumeKg: 760,
        workSeconds: 0,
        distanceMeters: 0,
        bestSetId: 'l1',
        sides: { left: { reps: 20, durationSeconds: 0 }, right: { reps: 18, durationSeconds: 0 } },
        longestSeconds: null,
        roundsTotal: null,
        paceSecondsPerKm: null,
        loadDistanceMeters: null,
      },
      bestSet: { id: 'l1', weightKg: 20, reps: 10, side: 'left' },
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
  gymId: null,
  exerciseIds: ['pull', 'lunge'],
  equipmentSkips: [],
};

/** Muskelgruppen der Übungen aus der Bibliothek (erste = Hauptmuskel). */
const MUSCLES: Record<string, string[]> = {
  pull: ['lats', 'biceps'],
  lunge: ['quads', 'glutes'],
};

const DEVICE: GymEquipment = {
  id: 'e1',
  gymId: 'g1',
  name: 'Latzug',
  status: 'available',
  exerciseIds: ['lat'],
} as unknown as GymEquipment;

async function setup(
  result: SessionResult | null | undefined = RESULT,
  card: UpkeepCard | null = null,
) {
  const state = signal(result);
  const upkeep = {
    card: vi.fn().mockResolvedValue(card),
    answer: vi.fn().mockResolvedValue(undefined),
    skip: vi.fn().mockResolvedValue(undefined),
    chooseSkipDevice: vi.fn().mockResolvedValue(undefined),
  };
  const rate = vi.fn().mockResolvedValue(undefined);
  const saveNote = vi.fn().mockResolvedValue(undefined);
  const show = vi.fn();
  const view = await render(Result, {
    providers: [
      provideTestTranslations(),
      provideRouter([]),
      { provide: WorkoutResults, useValue: { result: () => state, rate, saveNote } },
      { provide: ToastService, useValue: { show } },
      { provide: EquipmentUpkeepService, useValue: upkeep },
      {
        provide: ExerciseLibraryService,
        useValue: {
          find: (id: string) =>
            Promise.resolve(MUSCLES[id] ? { id, muscleGroups: MUSCLES[id] } : undefined),
        },
      },
      {
        provide: ActivatedRoute,
        useValue: { snapshot: { paramMap: convertToParamMap({ id: 's1' }) } },
      },
    ],
  });
  return { ...view, state, rate, saveNote, show, upkeep };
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

  it('zeigt die trainierten Muskeln als Körperkarte und Liste (ADR 0121)', async () => {
    const { container, fixture } = await setup();
    const card = await screen.findByTestId('result-muscles');
    expect(within(card).getByRole('heading', { name: 'Trainierte Muskeln' })).toBeTruthy();
    // Die Karte lädt erst, wenn sie sichtbar wird
    for (const block of await fixture.getDeferBlocks())
      await block.render(DeferBlockState.Complete);
    await within(card).findByTestId('body-map');
    const main = within(within(card).getByTestId('trained-muscles-primary'));
    expect(main.getByRole('heading', { name: 'Hauptsächlich trainiert' })).toBeTruthy();
    expect(
      main
        .getAllByTestId('trained-muscle')
        .map((row) => row.textContent?.replace(/\s+/g, ' ').trim()),
    ).toEqual(['Latissimus 2 Sätze', 'Oberschenkel vorne 2 Sätze']);
    const also = within(within(card).getByTestId('trained-muscles-secondary'));
    expect(
      also
        .getAllByTestId('trained-muscle')
        .map((row) => row.textContent?.replace(/\s+/g, ' ').trim()),
    ).toEqual(['Bizeps 2 Sätze', 'Gesäß 2 Sätze']);
    await expectNoA11yViolations(container);
  });

  it('zeigt keine Muskelkarte, wenn keine Übung Muskelgruppen hat', async () => {
    await setup({ ...RESULT, exercises: [] });
    await new Promise((resolve) => setTimeout(resolve));
    expect(screen.queryByTestId('result-muscles')).toBeNull();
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

  it('zeigt je Übung die Kennzahlen ihrer Erfassungsart mit Seitenvergleich (#68)', async () => {
    const { container } = await setup({
      ...RESULT,
      comparisons: [
        {
          exerciseId: 'pull',
          exerciseName: 'Klimmzug an der Maschine',
          direction: 'up',
          field: 'assistKg',
          delta: -2.5,
        },
      ],
    });
    const [pull, lunge] = screen.getAllByTestId('result-exercise');
    expect(pull!.textContent?.replace(/\s+/g, ' ')).toContain(
      '2 Sätze · 16 Wdh. gesamt · Geringste Unterstützung 8 Wdh. · 22,5 kg Unterstützung · 1 Aufwärmsatz',
    );
    expect(lunge!.textContent?.replace(/\s+/g, ' ')).toContain(
      '2 Sätze · 38 Wdh. gesamt · Volumen 760 kg · Bestes Set 20 kg × 10',
    );
    expect(screen.getByTestId('result-sides').textContent?.trim()).toBe(
      'Links 20 Wdh. · Rechts 18 Wdh.',
    );
    // Weniger Unterstützung ist besser (FA-TYPE-09)
    const row = screen.getByTestId('result-comparison');
    expect(row.textContent).toContain('Klimmzug an der Maschine: besser, −2,5 kg Unterstützung');
    await expectNoA11yViolations(container);
  });

  it('zeigt Haltezeit, Runden, Tempo und Strecke mit Last der Zeitarten (#69)', async () => {
    const summary = {
      setCount: 1,
      warmupCount: 0,
      repsTotal: null,
      volumeKg: null,
      workSeconds: 0,
      distanceMeters: 0,
      bestSetId: null,
      sides: null,
      longestSeconds: null,
      roundsTotal: null,
      paceSecondsPerKm: null,
      loadDistanceMeters: null,
    };
    await setup({
      ...RESULT,
      comparisons: [],
      records: [],
      exercises: [
        {
          exerciseId: 'plank',
          exerciseName: 'Unterarmstütz',
          trackingType: 'hold_time',
          summary: { ...summary, setCount: 2, workSeconds: 105, longestSeconds: 75 },
        },
        {
          exerciseId: 'row',
          exerciseName: 'Rudergerät',
          trackingType: 'interval',
          summary: { ...summary, workSeconds: 400, roundsTotal: 10 },
        },
        {
          exerciseId: 'run',
          exerciseName: 'Laufband',
          trackingType: 'endurance',
          summary: { ...summary, workSeconds: 1550, distanceMeters: 5400, paceSecondsPerKm: 287 },
        },
        {
          exerciseId: 'sled',
          exerciseName: 'Schlitten',
          trackingType: 'weight_distance',
          summary: { ...summary, distanceMeters: 50, loadDistanceMeters: 25 },
        },
      ],
    });
    const [plank, row, run, sled] = screen
      .getAllByTestId('result-exercise')
      .map((item) => item.textContent?.replace(/\s+/g, ' '));
    expect(plank).toContain('2 Sätze · Arbeitszeit 1:45 · Längste Haltezeit 1:15');
    expect(row).toContain('1 Satz · Arbeitszeit 6:40 · 10 Runden');
    expect(run).toContain('1 Satz · Arbeitszeit 25:50 · 5,4 km · Tempo 4:47 /km');
    expect(sled).toContain('1 Satz · 25 m mit Last');
  });

  it('meldet eine Einheit, die es nicht gibt (z. B. gelöscht)', async () => {
    await setup(null);
    expect(screen.getByText('Training nicht gefunden')).toBeTruthy();
  });
  it('fragt nach einem Training mit Gym höchstens einmal „Stimmt das noch?“ (#87)', async () => {
    const { container, upkeep, fixture } = await setup(
      { ...RESULT, gymId: 'g1' },
      {
        kind: 'confirm',
        item: DEVICE,
      },
    );
    await fixture.whenStable();
    fixture.detectChanges();
    const card = await screen.findByTestId('gym-question');
    expect(card.textContent).toContain('Stimmt das noch?');
    expect(card.textContent).toContain('Latzug');
    expect(
      within(card)
        .getAllByRole('button')
        .map((b) => b.textContent?.trim()),
    ).toEqual(['Ja', 'Defekt', 'Nicht mehr da', 'Überspringen']);
    await expectNoA11yViolations(container);
    fireEvent.click(within(card).getByRole('button', { name: 'Defekt: Latzug' }));
    await fixture.whenStable();
    fixture.detectChanges();
    expect(upkeep.answer).toHaveBeenCalledWith(DEVICE, 'defective');
    expect(upkeep.card).toHaveBeenCalledTimes(1);
    expect(screen.queryByTestId('gym-question')).toBeNull();
    expect(screen.getByRole('status').textContent).toContain(
      'Danke, deine Antwort zu Latzug ist gespeichert.',
    );
  });

  it('bietet bei einem defekten Gerät „Ja, noch defekt“ und „Läuft wieder“ an; „Überspringen“ merkt es vor', async () => {
    const item = { ...DEVICE, status: 'defective' } as GymEquipment;
    const { upkeep, fixture } = await setup({ ...RESULT, gymId: 'g1' }, { kind: 'confirm', item });
    await fixture.whenStable();
    fixture.detectChanges();
    const card = await screen.findByTestId('gym-question');
    expect(card.textContent).toContain('als defekt gemeldet');
    expect(within(card).getByRole('button', { name: 'Ja, noch defekt: Latzug' })).toBeTruthy();
    expect(within(card).getByRole('button', { name: 'Läuft wieder: Latzug' })).toBeTruthy();
    fireEvent.click(within(card).getByRole('button', { name: 'Überspringen' }));
    await fixture.whenStable();
    fixture.detectChanges();
    expect(upkeep.skip).toHaveBeenCalledWith(item);
    expect(screen.queryByTestId('gym-question')).toBeNull();
  });

  it('fragt nach dem Überspringen mit „Gerät defekt“, welches Gerät gemeint war (#87)', async () => {
    const second = { ...DEVICE, id: 'e2', name: 'Latzug Kabel' } as GymEquipment;
    const question = {
      skip: {
        exerciseId: 'lat',
        exerciseName: 'Latzug breit',
        reason: 'equipment_broken' as const,
      },
      status: 'defective' as const,
      candidates: [DEVICE, second],
    };
    const result = { ...RESULT, gymId: 'g1' };
    const { container, upkeep, fixture } = await setup(result, { kind: 'which', question });
    await fixture.whenStable();
    fixture.detectChanges();
    const card = await screen.findByTestId('gym-which');
    expect(card.textContent).toContain('Welches Gerät war defekt?');
    expect(card.textContent).toContain('Latzug breit');
    await expectNoA11yViolations(container);
    fireEvent.click(screen.getByTestId('gym-which-e2'));
    await fixture.whenStable();
    fixture.detectChanges();
    expect(upkeep.chooseSkipDevice).toHaveBeenCalledWith(result, question, second);
    expect(screen.queryByTestId('gym-which')).toBeNull();
  });

  it('zeigt ohne Karte nichts zur Pflege', async () => {
    const { fixture } = await setup();
    await fixture.whenStable();
    expect(screen.queryByTestId('gym-question')).toBeNull();
    expect(screen.queryByTestId('gym-which')).toBeNull();
  });
});
