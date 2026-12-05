import { provideHttpClient } from '@angular/common/http';
import { provideHttpClientTesting } from '@angular/common/http/testing';
import { signal } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { Router, provideRouter } from '@angular/router';
import { fireEvent, render, screen, within } from '@testing-library/angular';

import { ExerciseLibraryService } from '../../core/exercises/exercise-library.service';
import type { GymEquipment } from '../../core/gyms/equipment';
import type { EquipmentCatalog } from '../../core/gyms/equipment-catalog';
import { EquipmentCatalogService } from '../../core/gyms/equipment-catalog.service';
import { EquipmentStore } from '../../core/gyms/equipment.service';
import type { Gym } from '../../core/gyms/gym';
import { GymStore } from '../../core/gyms/gym.service';
import type { GymManufacturers as Assigned, ManufacturerModel } from '../../core/gyms/gym-stock';
import { GymStockService } from '../../core/gyms/gym-stock.service';
import { ConnectivityService } from '../../core/offline/connectivity.service';
import { SheetService } from '../../shared/ui/sheet/sheet.service';
import { expectNoA11yViolations } from '../../../testing/a11y';
import { libraryExercise } from '../../../testing/exercises';
import { fakeExecutability, provideFakeExecutability } from '../../../testing/executability';
import { provideTestTranslations } from '../../../testing/translations';
import { GymManufacturers } from './gym-manufacturers';
import { GymStock } from './gym-stock';
import { GymTemplate } from './gym-template';

const GYM: Gym = {
  id: 'g1',
  version: 1,
  name: 'Studio Mitte',
  providerId: null,
  providerName: null,
  address: null,
  postalCode: null,
  city: 'Köln',
  country: 'DE',
  latitude: null,
  longitude: null,
  status: 'active',
};

const CATALOG: EquipmentCatalog = {
  revision: 3,
  version: '1/1/1',
  deviceTypes: [
    {
      id: 'eq-lat-pulldown',
      kindId: 'eq-machine',
      nameDe: 'Latzug',
      nameEn: 'Lat pulldown',
      libraryEquipment: ['machine'],
      weightKind: 'stack',
      weightMin: 5,
      weightMax: 150,
      weightStep: 5,
      adjustments: [],
      synonyms: [],
    },
    {
      id: 'eq-treadmill',
      kindId: 'eq-cardio',
      nameDe: 'Laufband',
      nameEn: 'Treadmill',
      libraryEquipment: ['machine'],
      weightKind: null,
      weightMin: null,
      weightMax: null,
      weightStep: null,
      adjustments: [],
      synonyms: [],
    },
  ],
  required: { 'eq-lat-pulldown': ['x1', 'x2'] },
  optional: {},
  templates: [
    {
      id: 'tpl-typical-gym',
      nameDe: 'Typisches Fitnessstudio',
      nameEn: 'Typical gym',
      descriptionDe: 'Freihantel, Maschinen und Cardio',
      descriptionEn: 'Free weights, machines and cardio',
      items: [
        {
          deviceTypeId: 'eq-lat-pulldown',
          modelId: 'type-lat',
          quantity: 2,
          areaDe: 'Maschinen',
          areaEn: 'Machines',
        },
        {
          deviceTypeId: 'eq-treadmill',
          modelId: 'type-tread',
          quantity: 6,
          areaDe: 'Cardio',
          areaEn: 'Cardio',
        },
      ],
    },
  ],
  manufacturers: [
    { id: 'mf1', name: 'Beispielwerk', aliases: ['BW Fitness'], models: 2 },
    { id: 'mf2', name: 'Gym80', aliases: [], models: 0 },
  ],
};

const MODELS: ManufacturerModel[] = [
  {
    id: 'mm1',
    version: 1,
    name: 'Lat Pulldown Pro',
    typeId: 'eq-machine',
    deviceTypeId: 'eq-lat-pulldown',
    modelText: null,
    productLine: null,
    weightKind: 'stack',
    weightMin: 5,
    weightMax: 120,
    weightStep: 5,
    status: 'current',
    manufacturerId: 'mf1',
    sourceId: 's1',
    sourceAsOf: '2026-11-30',
    exerciseIds: ['x1'],
  },
  {
    id: 'mm2',
    version: 1,
    name: 'Row Classic',
    typeId: 'eq-machine',
    deviceTypeId: null,
    modelText: null,
    productLine: null,
    weightKind: 'stack',
    weightMin: 5,
    weightMax: 100,
    weightStep: 5,
    status: 'discontinued',
    manufacturerId: 'mf1',
    sourceId: 's1',
    sourceAsOf: '2026-11-30',
    exerciseIds: ['x3'],
  },
];

const ROW = libraryExercise({ id: 'x1', nameDe: 'Latziehen', equipment: 'machine' });
const ROW2 = libraryExercise({ id: 'x2', nameDe: 'Enges Latziehen', equipment: 'machine' });
const ROW3 = libraryExercise({ id: 'x3', nameDe: 'Rudern an der Maschine', equipment: 'machine' });

function fakeStock(assigned: Assigned['assigned'] = []) {
  return {
    manufacturers: vi.fn(async (): Promise<Assigned> => ({
      gymId: 'g1',
      assigned,
      suggested: [{ id: 'mf2', name: 'Gym80', models: 0, provider: true }],
    })),
    assign: vi.fn(async () => ({ gymId: 'g1', assigned: [], suggested: [] })),
    models: vi.fn(async () => ({ manufacturerId: 'mf1', name: 'Beispielwerk', models: MODELS })),
  };
}

function providers(stock: ReturnType<typeof fakeStock>, sheets = { open: vi.fn() }) {
  const library = signal([ROW, ROW2, ROW3]);
  const items = signal<GymEquipment[]>([]);
  const equipment = {
    items,
    inGym: () => [] as GymEquipment[],
    onServer: vi.fn(async () => true),
    adoptAll: vi.fn(async () => ({ kind: 'saved', adopted: 2, failed: 0 })),
    search: vi.fn(async () => ({ models: [], offline: false })),
  };
  return {
    equipment,
    list: [
      provideTestTranslations(),
      provideRouter([{ path: '**', children: [] }]),
      provideHttpClient(),
      provideHttpClientTesting(),
      { provide: EquipmentStore, useValue: equipment },
      { provide: GymStockService, useValue: stock },
      { provide: EquipmentCatalogService, useValue: { catalog: () => CATALOG } },
      {
        provide: GymStore,
        useValue: {
          mirrored: () => GYM,
          load: vi.fn(async () => ({ gym: GYM, fromMirror: false })),
          setHomeGym: vi.fn(),
          toggleFavorite: vi.fn(),
        },
      },
      { provide: ExerciseLibraryService, useValue: { exercises: library, refresh: vi.fn() } },
      provideFakeExecutability(fakeExecutability({ inGym: () => [], exercises: library })),
      { provide: ConnectivityService, useValue: { offline: signal(false), online: signal(true) } },
      { provide: SheetService, useValue: sheets },
    ],
  };
}

describe('GymManufacturers (#135)', () => {
  it('finds manufacturers by alias, offers frequent ones and saves the choice before the checklist', async () => {
    const stock = fakeStock();
    const { list } = providers(stock);
    const { container } = await render(GymManufacturers, { providers: list, inputs: { id: 'g1' } });
    const navigate = vi.spyOn(TestBed.inject(Router), 'navigate').mockResolvedValue(true);

    expect(screen.getByText('Gym anlegen · Schritt 2 von 4')).toBeTruthy();
    const next = screen.getByRole('button', { name: /Weiter/ }) as HTMLButtonElement;
    expect(next.disabled).toBe(true);
    await vi.waitFor(() => expect(screen.getByText('an anderen Standorten')).toBeTruthy());

    fireEvent.input(screen.getByRole('combobox', { name: 'Hersteller suchen' }), {
      target: { value: 'bw' },
    });
    fireEvent.click(await screen.findByRole('button', { name: /Beispielwerk/ }));
    const chosen = screen.getByTestId('makers-chosen');
    expect(within(chosen).getByRole('button', { name: 'Beispielwerk entfernen' })).toBeTruthy();
    fireEvent.click(screen.getByRole('button', { name: /Gym80/ }));
    await expectNoA11yViolations(container);

    fireEvent.click(next);
    await vi.waitFor(() => expect(stock.assign).toHaveBeenCalledWith('g1', ['mf1', 'mf2']));
    expect(navigate).toHaveBeenCalledWith(['/gyms', 'g1', 'stock']);
  });

  it('leads to the templates when the manufacturer is unknown', async () => {
    const { list } = providers(fakeStock());
    await render(GymManufacturers, { providers: list, inputs: { id: 'g1' } });
    const navigate = vi.spyOn(TestBed.inject(Router), 'navigate').mockResolvedValue(true);
    fireEvent.click(screen.getByRole('button', { name: 'Hersteller unbekannt' }));
    await vi.waitFor(() => expect(navigate).toHaveBeenCalledWith(['/gyms', 'g1', 'template']));
  });
});

describe('GymTemplate (#135)', () => {
  it('shows the templates as large cards and opens the checklist', async () => {
    const { list } = providers(fakeStock());
    const { container } = await render(GymTemplate, { providers: list, inputs: { id: 'g1' } });
    const navigate = vi.spyOn(TestBed.inject(Router), 'navigate').mockResolvedValue(true);
    expect(screen.getByText('Gym anlegen · Schritt 3 von 4')).toBeTruthy();
    expect(screen.getByText('2 Gerätearten')).toBeTruthy();
    await expectNoA11yViolations(container);
    fireEvent.click(screen.getByRole('button', { name: /Typisches Fitnessstudio/ }));
    await vi.waitFor(() =>
      expect(navigate).toHaveBeenCalledWith(['/gyms', 'g1', 'stock'], {
        queryParams: { template: 'tpl-typical-gym' },
      }),
    );
  });
});

describe('GymStock (#135)', () => {
  it('lists the device types of a template, counts live and adopts the ticked ones in one call', async () => {
    const sheets = { open: vi.fn(() => ({ result: Promise.resolve('skip') })) };
    const { list, equipment } = providers(fakeStock(), sheets);
    const { container } = await render(GymStock, {
      providers: list,
      inputs: { id: 'g1', template: 'tpl-typical-gym' },
    });
    const navigate = vi.spyOn(TestBed.inject(Router), 'navigate').mockResolvedValue(true);

    expect(screen.getByText('Vorlage: Typisches Fitnessstudio')).toBeTruthy();
    expect(screen.getByTestId('stock-count').textContent).toContain(
      '0 Geräte ausgewählt · 0 Übungen ausführbar',
    );
    expect(screen.queryByRole('spinbutton')).toBeNull();
    await expectNoA11yViolations(container);

    fireEvent.click(screen.getByRole('checkbox', { name: /Latzug/ }));
    await vi.waitFor(() =>
      expect(screen.getByTestId('stock-count').textContent).toContain(
        '1 Gerät ausgewählt · 2 Übungen ausführbar',
      ),
    );
    expect(screen.getByText('Latzug')).toBeTruthy();
    expect(screen.getByText('5–150 kg')).toBeTruthy();

    fireEvent.click(screen.getByTestId('stock-done'));
    await vi.waitFor(() => expect(equipment.adoptAll).toHaveBeenCalled());
    const [gymId, entries] = equipment.adoptAll.mock.calls[0] as unknown as [
      string,
      { model: { id: string; origin: string }; values: { quantity: number; area: string } }[],
    ];
    expect(gymId).toBe('g1');
    expect(entries).toHaveLength(1);
    expect(entries[0].model.id).toBe('type-lat');
    expect(entries[0].model.origin).toBe('type');
    expect(entries[0].values).toMatchObject({ quantity: 2, area: 'Maschinen' });
    await vi.waitFor(() =>
      expect(navigate).toHaveBeenCalledWith(['/gyms', 'g1'], { replaceUrl: true }),
    );
  });

  it('shows the models of the assigned manufacturers with discontinued ones still selectable', async () => {
    const stock = fakeStock([{ id: 'mf1', name: 'Beispielwerk', models: 2, provider: false }]);
    const { list } = providers(stock);
    const { container } = await render(GymStock, { providers: list, inputs: { id: 'g1' } });
    await vi.waitFor(() => expect(screen.getByText('Lat Pulldown Pro')).toBeTruthy());
    expect(screen.getByText('Hersteller: Beispielwerk')).toBeTruthy();
    expect(screen.getByText('Latzug · 5–120 kg')).toBeTruthy();
    expect(screen.getByText('5–100 kg · eingestellt')).toBeTruthy();
    expect(stock.models).toHaveBeenCalledWith('mf1');
    await expectNoA11yViolations(container);

    fireEvent.click(screen.getByRole('checkbox', { name: /Lat Pulldown Pro/ }));
    await vi.waitFor(() =>
      expect(screen.getByTestId('stock-count').textContent).toContain(
        '1 Gerät ausgewählt · 1 Übung ausführbar',
      ),
    );
  });
});
