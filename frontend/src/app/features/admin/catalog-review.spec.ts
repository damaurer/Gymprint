import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { fireEvent, render, screen, waitFor, within } from '@testing-library/angular';

import type { LibraryExercise } from '../../core/exercises/exercise-library';
import { ExerciseLibraryService } from '../../core/exercises/exercise-library.service';
import { ConfirmService } from '../../shared/ui/confirm/confirm';
import { ToastService } from '../../shared/ui/toast/toast.service';
import { expectNoA11yViolations } from '../../../testing/a11y';
import { provideTestTranslations } from '../../../testing/translations';
import { AdminOverviewStore } from './admin-overview.store';
import { AdminCatalogReview, parseWeights } from './catalog-review';
import type { AdminDeviceType } from './device-catalog-api';
import { isHighConfidence, type SourceReview } from './manufacturer-sources-api';

const BASE = '/api/admin/manufacturer-sources';

const BASE_ITEM: SourceReview = {
  id: 'x',
  kind: 'uncertain-exercise',
  createdAt: new Date().toISOString(),
  modelId: 'm1',
  modelName: 'Leg Press 45°',
  manufacturerText: 'Beispielwerk',
  modelText: null,
  suggestedModelId: null,
  suggestedModelName: null,
  suggestedExerciseId: null,
  detailText: null,
  gyms: 0,
  sourceId: 'q1',
  sourceName: 'Beispielwerk',
  runId: 'r1',
  suggestedDeviceTypeId: null,
  confidence: null,
  suggestionOrigin: null,
  modelWeights: null,
  suggestedWeights: null,
};

const EXERCISE: SourceReview = {
  ...BASE_ITEM,
  id: 'e1',
  detailText: 'Leg Press Calf Raises',
  suggestedExerciseId: 'ex1',
  confidence: 0.94,
  suggestionOrigin: 'rule',
};

const TYPE: SourceReview = {
  ...BASE_ITEM,
  id: 't1',
  kind: 'unknown-type',
  modelName: 'Glute Drive X',
  detailText: 'Hip Thrust Station Pro',
  suggestedDeviceTypeId: 'eq-hip-thrust',
  confidence: 0.45,
  suggestionOrigin: 'rule',
  createdAt: '2026-11-01T00:00:00Z',
};

const DUPLICATE: SourceReview = {
  ...BASE_ITEM,
  id: 'd1',
  kind: 'manufacturer-duplicate',
  modelName: 'Beinpresse (Mitglied)',
  suggestedModelId: 'm2',
  suggestedModelName: 'Leg Press 45°',
  confidence: 0.62,
  suggestionOrigin: 'rule',
  gyms: 2,
  modelWeights: 'plates|0|320|2.5',
  suggestedWeights: 'plates|0|400|1.25',
};

const HIP_THRUST: AdminDeviceType = {
  type: {
    id: 'eq-hip-thrust',
    kindId: 'eq-machine',
    nameDe: 'Hip-Thrust-Station',
    nameEn: 'Hip thrust station',
    libraryEquipment: [],
    weightKind: 'plates',
    weightMin: null,
    weightMax: null,
    weightStep: null,
    adjustments: [],
    synonyms: [],
  },
  version: 0,
  position: 1,
  active: true,
  curatedAt: null,
  required: 0,
  optional: 0,
  models: 0,
};

describe('Prüfpunkte der Herstellerdaten (#134)', () => {
  let backend: HttpTestingController;

  async function setup(items: SourceReview[], inputs: Record<string, unknown> = {}) {
    vi.spyOn(ExerciseLibraryService.prototype, 'refresh').mockResolvedValue('unchanged');
    vi.spyOn(ExerciseLibraryService.prototype, 'exercises').mockReturnValue([
      { id: 'ex1', nameDe: 'Wadenheben an der Beinpresse', nameEn: 'Leg Press Calf Raise' },
    ] as unknown as LibraryExercise[]);
    vi.spyOn(ExerciseLibraryService.prototype, 'ownIds').mockReturnValue(new Set());
    vi.spyOn(AdminOverviewStore.prototype, 'load').mockResolvedValue();
    const result = await render(AdminCatalogReview, {
      inputs,
      providers: [provideHttpClient(), provideHttpClientTesting(), provideTestTranslations()],
    });
    backend = TestBed.inject(HttpTestingController);
    await waitFor(() => {
      backend.expectOne((r) => r.url === `${BASE}/reviews`).flush(items);
      backend.expectOne(BASE).flush([]);
      backend.expectOne('/api/admin/equipment-catalog/device-types').flush([HIP_THRUST]);
    });
    result.detectChanges();
    return result;
  }

  afterEach(() => vi.restoreAllMocks());

  it('zeigt die drei Arten mit Vorschlag, Sicherheit, Herkunft und Alter', async () => {
    const { container } = await setup([EXERCISE, TYPE, DUPLICATE]);
    const exercise = await screen.findByTestId('catalog-review-uncertain-exercise');
    expect(exercise.textContent).toContain('Unsichere Übungszuordnung');
    expect(exercise.textContent).toContain('Wadenheben an der Beinpresse');
    expect(exercise.textContent).toContain('94 %');
    expect(exercise.textContent).toContain('Regel');

    const type = screen.getByTestId('catalog-review-unknown-type');
    expect(type.textContent).toContain('Hip Thrust Station Pro');
    expect(type.textContent).toContain('Hip-Thrust-Station');
    expect(type.textContent).toContain('Seit über 14 Tagen offen');

    const duplicate = screen.getByTestId('catalog-review-manufacturer-duplicate');
    expect(within(duplicate).getByTestId('duplicate-member').textContent).toContain(
      'Beinpresse (Mitglied)',
    );
    expect(within(duplicate).getByTestId('duplicate-manufacturer').textContent).toContain(
      'Leg Press 45°',
    );
    await expectNoA11yViolations(container);
  });

  it('weist einen Typ zu oder ignoriert das Modell', async () => {
    await setup([TYPE]);
    const card = await screen.findByTestId('catalog-review-unknown-type');
    fireEvent.click(within(card).getByRole('button', { name: 'Typ zuweisen' }));
    await waitFor(() => {
      const approve = backend.expectOne({ method: 'POST', url: `${BASE}/reviews/t1/approve` });
      expect(approve.request.body).toEqual({ exerciseId: null, deviceTypeId: 'eq-hip-thrust' });
      approve.flush(null);
    });
  });

  it('gibt nur sichere Vorschläge gesammelt frei, nach Rückfrage mit Anzahl', async () => {
    const confirm = vi.spyOn(ConfirmService.prototype, 'confirm').mockResolvedValue(true);
    const toast = vi.spyOn(ToastService.prototype, 'show');
    await setup([EXERCISE, TYPE, DUPLICATE]);
    const bulk = await screen.findByTestId('catalog-review-approve-all');
    expect(bulk.textContent).toContain('(1)');
    fireEvent.click(bulk);
    await waitFor(() =>
      expect(confirm).toHaveBeenCalledWith(
        expect.objectContaining({ message: expect.stringContaining('1 Vorschläge') as unknown }),
      ),
    );
    await waitFor(() => {
      const all = backend.expectOne({ method: 'POST', url: `${BASE}/reviews/approve-all` });
      expect(all.request.body).toEqual({ ids: ['e1'] });
      all.flush({ approved: 1, skipped: 0 });
    });
    await waitFor(() => expect(toast).toHaveBeenCalledWith('1 freigegeben, 0 übersprungen.'));
  });

  it('übernimmt Quelle und Abfrage aus der Adresse als Filter', async () => {
    vi.spyOn(ExerciseLibraryService.prototype, 'refresh').mockResolvedValue('unchanged');
    vi.spyOn(AdminOverviewStore.prototype, 'load').mockResolvedValue();
    await render(AdminCatalogReview, {
      inputs: { initialSource: 'q1', initialRun: 'r1' },
      providers: [provideHttpClient(), provideHttpClientTesting(), provideTestTranslations()],
    });
    backend = TestBed.inject(HttpTestingController);
    await waitFor(() => {
      const list = backend.expectOne((r) => r.url === `${BASE}/reviews`);
      expect(list.request.params.get('sourceId')).toBe('q1');
      expect(list.request.params.get('runId')).toBe('r1');
      list.flush([]);
    });
    expect(await screen.findByTestId('catalog-review-run')).toBeTruthy();
  });
});

describe('Regeln der Prüfpunkte', () => {
  it('erkennt Vorschläge mit hoher Sicherheit', () => {
    expect(isHighConfidence(EXERCISE)).toBe(true);
    expect(isHighConfidence({ ...EXERCISE, confidence: 0.89 })).toBe(false);
    expect(isHighConfidence({ ...EXERCISE, suggestedExerciseId: null })).toBe(false);
    expect(isHighConfidence({ ...DUPLICATE, confidence: 0.95 })).toBe(true);
  });

  it('liest Gewichte aus der Kurzform', () => {
    expect(parseWeights('plates|0|400|1.25')).toEqual({
      weightKind: 'plates',
      weightMin: 0,
      weightMax: 400,
      weightStep: 1.25,
    });
    expect(parseWeights('bodyweight')).toEqual({
      weightKind: 'bodyweight',
      weightMin: null,
      weightMax: null,
      weightStep: null,
    });
  });
});
