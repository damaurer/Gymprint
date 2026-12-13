import { provideHttpClient } from '@angular/common/http';
import { provideHttpClientTesting } from '@angular/common/http/testing';
import { signal } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { ActivatedRoute, Router, convertToParamMap, provideRouter } from '@angular/router';
import { fireEvent, render, screen, within } from '@testing-library/angular';

import { ExerciseLibraryService } from '../../core/exercises/exercise-library.service';
import { OwnExerciseService } from '../../core/exercises/own-exercise.service';
import type { EquipmentModel, GymEquipment } from '../../core/gyms/equipment';
import { toGymEquipment } from '../../core/gyms/equipment';
import { EquipmentStore, type LocalEquipmentState } from '../../core/gyms/equipment.service';
import type { Gym } from '../../core/gyms/gym';
import { ExecutabilityService } from '../../core/gyms/executability.service';
import { GymStore } from '../../core/gyms/gym.service';
import { AccountService } from '../../core/auth/account.service';
import { ConnectivityService } from '../../core/offline/connectivity.service';
import { ConfirmService } from '../../shared/ui/confirm/confirm';
import { SheetService } from '../../shared/ui/sheet/sheet.service';
import { expectNoA11yViolations } from '../../../testing/a11y';
import { libraryExercise } from '../../../testing/exercises';
import { fakeExecutability, provideFakeExecutability } from '../../../testing/executability';
import { provideTestTranslations } from '../../../testing/translations';
import { EquipmentAddSheet, type EquipmentAddData } from './equipment-add-sheet';
import { EquipmentEdit } from './equipment-edit';
import { EquipmentCatalogService } from '../../core/gyms/equipment-catalog.service';
import { EquipmentList } from './equipment-list';
import { EquipmentNew } from './equipment-new';
import { GymChecklist } from './gym-checklist';
import { GymSetup } from './gym-setup';
import { SHEET_DATA, SheetRef } from '../../shared/ui/sheet/sheet-ref';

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

const CABLE: EquipmentModel = {
  id: 'm1',
  name: 'Kabelzug doppelt',
  typeId: 'eq-cable',
  manufacturerText: null,
  modelText: null,
  weightKind: 'stack',
  weightMin: 2.5,
  weightMax: 50,
  weightStep: 2.5,
  adjustments: [],
  exerciseIds: ['x1', 'x2'],
  exercisesMissing: false,
  gymCount: 4,
};

function device(fields: Partial<GymEquipment> & { id: string }): GymEquipment {
  return toGymEquipment({
    gymId: 'g1',
    modelId: 'm1',
    name: 'Kabelzug doppelt',
    typeId: 'eq-cable',
    exerciseIds: ['x1'],
    quantity: 2,
    area: 'Kabel',
    weightMin: 2.5,
    weightMax: 50,
    weightStep: 2.5,
    status: 'available',
    ...fields,
  });
}

const ROW = libraryExercise({
  id: 'x1',
  nameDe: 'Rudern am Kabel',
  equipment: 'cable',
  muscleGroups: ['upper_back'],
});
const FACE = libraryExercise({
  id: 'x2',
  nameDe: 'Face Pulls',
  equipment: 'cable',
  muscleGroups: ['rear_delts'],
});
const SQUAT = libraryExercise({ id: 'x3' });

function fakeEquipment(items: GymEquipment[] = []) {
  const all = signal(items);
  return {
    items: all,
    localStates: signal(new Map<string, LocalEquipmentState>()),
    inGym: (gymId: string) =>
      all().filter((item) => item.gymId === gymId && item.status !== 'removed'),
    item: (id: string) => all().find((item) => item.id === id) ?? null,
    refresh: vi.fn(async () => true),
    types: vi.fn(async () => [
      { id: 'eq-cable', libraryEquipment: ['cable'] },
      { id: 'eq-machine', libraryEquipment: ['machine'] },
    ]),
    search: vi.fn(async () => ({ models: [CABLE], offline: false })),
    model: vi.fn(async () => CABLE),
    adopt: vi.fn(async () => 'e-new'),
    create: vi.fn(async () => ({ modelId: 'm-new', equipmentId: 'e-new' })),
    update: vi.fn(async () => undefined),
    confirm: vi.fn(async () => undefined),
    report: vi.fn(async () => undefined),
    remove: vi.fn(async () => undefined),
    removeAsAdmin: vi.fn(async () => undefined),
    addExercises: vi.fn(async () => undefined),
    discard: vi.fn(),
    inventoryOf: vi.fn(async () => items),
    applyChecklist: vi.fn(async () => ({ kind: 'copied', confirmed: 1, kept: 0, failed: 0 })),
  };
}

function providers(
  equipment: ReturnType<typeof fakeEquipment>,
  {
    sheets = { open: vi.fn() },
    query = {} as Record<string, string>,
    admin = false,
    confirm = vi.fn(async () => true),
  } = {},
) {
  const library = signal([ROW, FACE, SQUAT]);
  return [
    provideTestTranslations(),
    provideRouter([{ path: '**', children: [] }]),
    provideHttpClient(),
    provideHttpClientTesting(),
    { provide: EquipmentStore, useValue: equipment },
    {
      provide: GymStore,
      useValue: {
        mirrored: () => GYM,
        load: vi.fn(async () => ({ gym: GYM, fromMirror: false })),
        setHomeGym: vi.fn(),
        toggleFavorite: vi.fn(),
      },
    },
    {
      provide: ExerciseLibraryService,
      useValue: { exercises: library, refresh: vi.fn() },
    },
    provideFakeExecutability(fakeExecutability({ inGym: equipment.inGym, exercises: library })),
    { provide: OwnExerciseService, useValue: { create: vi.fn(async () => 'own-1') } },
    { provide: ConnectivityService, useValue: { offline: signal(false), online: signal(true) } },
    { provide: SheetService, useValue: sheets },
    { provide: AccountService, useValue: { isAdmin: signal(admin) } },
    { provide: ConfirmService, useValue: { confirm } },
    {
      provide: ActivatedRoute,
      useValue: { snapshot: { queryParamMap: convertToParamMap(query) } },
    },
  ];
}

describe('EquipmentList', () => {
  it('groups by area, confirms an unverified device with one tap and reports via the menu', async () => {
    const equipment = fakeEquipment();
    const items = [
      device({ id: 'e1', unverified: true }),
      device({
        id: 'e2',
        name: 'Klimmzugstange',
        typeId: 'eq-other',
        deviceTypeId: 'eq-pull-up-bar',
        area: null,
        exerciseIds: [],
        quantity: 1,
      }),
    ];
    const { container } = await render(EquipmentList, {
      providers: providers(equipment),
      inputs: { gymId: 'g1', items },
    });

    // Bild je Gerätetyp, auch ohne feinen Typ (Rückfall auf die Art)
    const pictograms = [...container.querySelectorAll('gp-equipment-pictogram')];
    expect(pictograms.map((tile) => tile.getAttribute('data-pictogram'))).toEqual([
      'device-cable',
      'device-pull-up',
    ]);
    expect(pictograms.every((tile) => tile.getAttribute('aria-hidden') === 'true')).toBe(true);

    expect(screen.getByRole('heading', { name: 'Kabel · 1' })).toBeTruthy();
    expect(screen.getByRole('heading', { name: 'Ohne Bereich · 1' })).toBeTruthy();
    expect(screen.getByText('2× · 2,5–50 kg · Schritt 2,5')).toBeTruthy();
    expect(screen.getByText('ungeprüft')).toBeTruthy();
    expect(screen.getByText('Übungen fehlen')).toBeTruthy();
    await expectNoA11yViolations(container);

    fireEvent.click(screen.getByRole('button', { name: 'Stimmt: Kabelzug doppelt' }));
    expect(equipment.confirm).toHaveBeenCalledWith(items[0]);
    expect(screen.queryByRole('button', { name: 'Stimmt: Klimmzugstange' })).toBeNull();

    fireEvent.click(screen.getByRole('button', { name: 'Aktionen für Klimmzugstange' }));
    fireEvent.click(await screen.findByRole('menuitem', { name: 'Defekt' }));
    await vi.waitFor(() => expect(equipment.report).toHaveBeenCalledWith(items[1], 'defective'));
  });

  it('offers out of order and no longer there after a swipe to the left', async () => {
    const equipment = fakeEquipment();
    const items = [device({ id: 'e1' })];
    await render(EquipmentList, {
      providers: providers(equipment),
      inputs: { gymId: 'g1', items },
    });
    const row = screen.getByTestId('equipment-e1');
    fireEvent.pointerDown(row, { clientX: 200, pointerType: 'touch' });
    fireEvent.pointerUp(row, { clientX: 100, pointerType: 'touch' });
    await vi.waitFor(() =>
      expect(screen.getByRole('button', { name: 'Nicht mehr da' })).toBeTruthy(),
    );
    fireEvent.click(screen.getByRole('button', { name: 'Nicht mehr da' }));
    await vi.waitFor(() => expect(equipment.report).toHaveBeenCalledWith(items[0], 'removed'));
  });

  it('only offers out of order for a view-only home gym (#89)', async () => {
    const equipment = fakeEquipment();
    const items = [device({ id: 'e1', unverified: true })];
    const { container } = await render(EquipmentList, {
      providers: providers(equipment),
      inputs: { gymId: 'g1', items, editable: false, reportOnly: true },
    });
    expect(screen.queryByRole('button', { name: 'Stimmt: Kabelzug doppelt' })).toBeNull();
    expect(screen.queryByRole('link', { name: /Kabelzug doppelt/ })).toBeNull();
    fireEvent.click(screen.getByRole('button', { name: 'Aktionen für Kabelzug doppelt' }));
    fireEvent.click(await screen.findByRole('menuitem', { name: 'Defekt' }));
    await vi.waitFor(() => expect(equipment.report).toHaveBeenCalledWith(items[0], 'defective'));
    expect(screen.queryByRole('menuitem', { name: 'Nicht mehr da' })).toBeNull();
    await expectNoA11yViolations(container);
  });

  it('removes an own device at once and votes on a device of others (ADR 0119)', async () => {
    const equipment = fakeEquipment();
    const confirm = vi.fn(async () => true);
    const items = [
      device({ id: 'e1', removable: true }),
      device({ id: 'e2', name: 'Latzug', removalVoter: true, removalVotesNeeded: 2 }),
    ];
    const { container } = await render(EquipmentList, {
      providers: providers(equipment, { confirm }),
      inputs: { gymId: 'g1', items },
    });

    fireEvent.click(screen.getByRole('button', { name: 'Aktionen für Kabelzug doppelt' }));
    expect(await screen.findByRole('menuitem', { name: 'Aus dem Gym nehmen' })).toBeTruthy();
    expect(screen.queryByRole('menuitem', { name: 'Falsch zugeordnet' })).toBeNull();
    fireEvent.click(screen.getByRole('menuitem', { name: 'Aus dem Gym nehmen' }));
    await vi.waitFor(() => expect(equipment.remove).toHaveBeenCalledWith(items[0], false));
    expect(confirm).toHaveBeenCalledOnce();

    fireEvent.click(screen.getByRole('button', { name: 'Aktionen für Latzug' }));
    expect(screen.queryByRole('menuitem', { name: 'Als Administration entfernen' })).toBeNull();
    fireEvent.click(await screen.findByRole('menuitem', { name: 'Falsch zugeordnet' }));
    await vi.waitFor(() => expect(equipment.remove).toHaveBeenCalledWith(items[1], false));
    expect(confirm).toHaveBeenCalledOnce();
    await expectNoA11yViolations(container);
  });

  it('lets the administration remove any device after a confirmation (ADR 0119)', async () => {
    const equipment = fakeEquipment();
    const items = [device({ id: 'e1' })];
    await render(EquipmentList, {
      providers: providers(equipment, { admin: true }),
      inputs: { gymId: 'g1', items },
    });
    fireEvent.click(screen.getByRole('button', { name: 'Aktionen für Kabelzug doppelt' }));
    fireEvent.click(await screen.findByRole('menuitem', { name: 'Als Administration entfernen' }));
    await vi.waitFor(() => expect(equipment.removeAsAdmin).toHaveBeenCalledWith(items[0]));
  });

  it('edits the quantity in the table from tablet width', async () => {
    const equipment = fakeEquipment();
    const items = [device({ id: 'e1' }), device({ id: 'e2', name: 'Latzug' })];
    const { container } = await render(EquipmentList, {
      providers: providers(equipment),
      inputs: { gymId: 'g1', items, wide: true },
    });
    const first = screen.getByRole('textbox', { name: 'Anzahl Kabelzug doppelt' });
    first.focus();
    fireEvent.keyDown(first, { key: 'ArrowDown' });
    expect(document.activeElement).toBe(screen.getByRole('textbox', { name: 'Anzahl Latzug' }));
    fireEvent.input(first, { target: { value: '4' } });
    fireEvent.keyDown(first, { key: 'Enter' });
    await vi.waitFor(() =>
      expect(equipment.update).toHaveBeenCalledWith(items[0], { quantity: 4 }),
    );
    await expectNoA11yViolations(container);
  });
});

describe('EquipmentAddSheet', () => {
  it('adopts a known device with search, choice and save (three inputs)', async () => {
    const equipment = fakeEquipment();
    const close = vi.fn();
    const { container } = await render(EquipmentAddSheet, {
      providers: [
        ...providers(equipment),
        { provide: SHEET_DATA, useValue: { gymId: 'g1' } satisfies EquipmentAddData },
        { provide: SheetRef, useValue: { close } },
      ],
    });
    await vi.waitFor(() => expect(screen.getByText('Kabelzug doppelt')).toBeTruthy());
    expect(screen.getByText('2,5–50 kg · 2 Übungen')).toBeTruthy();
    await expectNoA11yViolations(container);

    // 1: Suche
    fireEvent.input(screen.getByRole('searchbox', { name: 'Gerät suchen' }), {
      target: { value: 'kabel' },
    });
    await vi.waitFor(() => expect(equipment.search).toHaveBeenCalledWith('kabel', 'g1'));
    // 2: Auswahl
    fireEvent.click(screen.getByRole('button', { name: /Kabelzug doppelt/ }));
    expect(screen.getByText('Gewichtsbereich: 2,5–50 kg')).toBeTruthy();
    // 3: Speichern
    fireEvent.click(screen.getByRole('button', { name: 'Speichern' }));
    await vi.waitFor(() => expect(close).toHaveBeenCalledWith({ kind: 'adopted', id: 'e-new' }));
    expect(equipment.adopt).toHaveBeenCalledWith(
      'g1',
      CABLE,
      expect.objectContaining({ quantity: 1, weightMin: 2.5, weightMax: 50 }),
    );
  });

  it('offers the search text as new device', async () => {
    const equipment = fakeEquipment();
    equipment.search.mockResolvedValue({ models: [], offline: true });
    const close = vi.fn();
    await render(EquipmentAddSheet, {
      providers: [
        ...providers(equipment),
        { provide: SHEET_DATA, useValue: { gymId: 'g1' } },
        { provide: SheetRef, useValue: { close } },
      ],
    });
    fireEvent.input(screen.getByRole('searchbox', { name: 'Gerät suchen' }), {
      target: { value: 'Beinpresse' },
    });
    await vi.waitFor(() =>
      expect(screen.getByText(/Ohne Verbindung findest du nur Geräte/)).toBeTruthy(),
    );
    fireEvent.click(screen.getByRole('button', { name: '„Beinpresse“ als neues Gerät erfassen' }));
    expect(close).toHaveBeenCalledWith({ kind: 'new', name: 'Beinpresse' });
  });
});

describe('EquipmentNew', () => {
  it('records a device in three steps with two exercises', async () => {
    const equipment = fakeEquipment();
    const { fixture, container } = await render(EquipmentNew, {
      providers: providers(equipment, { query: { name: 'Kabelturm', return: 'setup' } }),
      inputs: { id: 'g1' },
    });
    const navigate = vi.spyOn(TestBed.inject(Router), 'navigate').mockResolvedValue(true);
    expect(screen.getByText('Neues Gerät · Schritt 1 von 3')).toBeTruthy();
    expect(screen.getByRole('textbox', { name: /Bezeichnung/ })).toHaveProperty(
      'value',
      'Kabelturm',
    );

    fireEvent.click(screen.getByRole('button', { name: 'Weiter' }));
    await fixture.whenStable();
    expect(screen.getByText('Wähle die Art des Geräts.')).toBeTruthy();
    fireEvent.click(screen.getByRole('radio', { name: /Kabelzug/ }));
    await expectNoA11yViolations(container);
    fireEvent.click(screen.getByRole('button', { name: 'Weiter' }));

    await vi.waitFor(() => expect(screen.getByText('Neues Gerät · Schritt 2 von 3')).toBeTruthy());
    fireEvent.click(screen.getByRole('button', { name: /Gewichtsbereich angeben/ }));
    await expectNoA11yViolations(container);
    fireEvent.click(screen.getByRole('button', { name: 'Weiter' }));

    await vi.waitFor(() => expect(screen.getByText('Passend zu „Kabelzug“')).toBeTruthy());
    const list = screen.getByTestId('equipment-exercises');
    // Vorsortiert nach der Art: die Kniebeuge (Langhantel) fehlt
    expect(list.textContent).not.toContain('Kniebeuge');
    fireEvent.click(within(list).getByRole('button', { name: /Rudern am Kabel/ }));
    fireEvent.click(within(list).getByRole('button', { name: /Face Pulls/ }));
    expect(screen.getByTestId('equipment-new-count').textContent).toContain(
      '2 Übungen gewählt · sofort für alle im Studio Mitte nutzbar',
    );
    expect(
      screen.getByText(/Eigene Übungen an Geräten schlägt Gymprint für alle vor/),
    ).toBeTruthy();
    await expectNoA11yViolations(container);

    fireEvent.click(screen.getByRole('button', { name: 'Speichern' }));
    await vi.waitFor(() => expect(equipment.create).toHaveBeenCalled());
    expect(equipment.create).toHaveBeenCalledWith(
      'g1',
      expect.objectContaining({
        name: 'Kabelturm',
        typeId: 'eq-cable',
        weightMin: 5,
        weightMax: 100,
        weightStep: 5,
        exerciseIds: ['x1', 'x2'],
      }),
      { quantity: 1, area: null },
    );
    expect(navigate).toHaveBeenCalledWith(['/gyms', 'g1', 'setup'], { replaceUrl: true });
  });

  it('saves without exercises and creates a missing exercise inline', async () => {
    const equipment = fakeEquipment();
    const own = { create: vi.fn(async () => 'own-1') };
    await render(EquipmentNew, {
      providers: [...providers(equipment), { provide: OwnExerciseService, useValue: own }],
      inputs: { id: 'g1' },
    });
    vi.spyOn(TestBed.inject(Router), 'navigate').mockResolvedValue(true);
    fireEvent.input(screen.getByRole('textbox', { name: /Bezeichnung/ }), {
      target: { value: 'Seilzug' },
    });
    fireEvent.click(screen.getByRole('radio', { name: /Kabelzug/ }));
    fireEvent.click(screen.getByRole('button', { name: 'Weiter' }));
    await vi.waitFor(() => screen.getByRole('button', { name: 'Überspringen' }));
    fireEvent.click(screen.getByRole('button', { name: 'Überspringen' }));

    await vi.waitFor(() => screen.getByRole('searchbox', { name: 'Übung suchen' }));
    fireEvent.input(screen.getByRole('searchbox', { name: 'Übung suchen' }), {
      target: { value: 'Pallof Press' },
    });
    fireEvent.click(
      screen.getByRole('button', { name: '„Pallof Press“ als eigene Übung anlegen' }),
    );
    fireEvent.click(screen.getByRole('button', { name: 'Anlegen und wählen' }));
    await vi.waitFor(() =>
      expect(own.create).toHaveBeenCalledWith(
        expect.objectContaining({ nameDe: 'Pallof Press', equipment: 'cable' }),
      ),
    );
    fireEvent.click(screen.getByRole('button', { name: 'Speichern' }));
    await vi.waitFor(() =>
      expect(equipment.create).toHaveBeenCalledWith(
        'g1',
        expect.objectContaining({ name: 'Seilzug', exerciseIds: ['own-1'], weightMin: null }),
        expect.anything(),
      ),
    );
  });
});

describe('EquipmentEdit', () => {
  it('marks a deviating value, restores the record value and reports the status with one tap', async () => {
    const item = device({ id: 'e1', weightMax: 45, weightMaxCustom: true, origin: 'member' });
    const equipment = fakeEquipment([item]);
    const { container, fixture } = await render(EquipmentEdit, {
      providers: providers(equipment),
      inputs: { id: 'g1', equipmentId: 'e1' },
    });
    vi.spyOn(TestBed.inject(Router), 'navigate').mockResolvedValue(true);
    await vi.waitFor(() =>
      expect(screen.getByText(/weicht vom Gerätedatensatz ab \(50 kg\)/)).toBeTruthy(),
    );
    expect(screen.getByText(/von Mitgliedern erfasst/)).toBeTruthy();
    expect(screen.getByText('Übungen an diesem Gerät · 1')).toBeTruthy();
    expect(screen.getByText('Rudern am Kabel')).toBeTruthy();
    await expectNoA11yViolations(container);

    fireEvent.click(screen.getByRole('button', { name: 'Wert des Datensatzes wiederherstellen' }));
    await fixture.whenStable();
    expect(screen.queryByText(/weicht vom Gerätedatensatz ab/)).toBeNull();
    fireEvent.click(screen.getByRole('button', { name: 'Speichern' }));
    await vi.waitFor(() =>
      expect(equipment.update).toHaveBeenCalledWith(
        item,
        { weightMax: null },
        { weightMin: 2.5, weightMax: 50, weightStep: 2.5 },
      ),
    );

    fireEvent.click(screen.getByRole('button', { name: 'Defekt' }));
    await vi.waitFor(() => expect(equipment.report).toHaveBeenCalledWith(item, 'defective'));
  });

  it('explains the vote for a wrongly assigned device and counts it (ADR 0119)', async () => {
    const item = device({ id: 'e1', removalVoter: false, removalVotes: 1, removalVotesNeeded: 2 });
    const equipment = fakeEquipment([item]);
    const { container } = await render(EquipmentEdit, {
      providers: providers(equipment),
      inputs: { id: 'g1', equipmentId: 'e1' },
    });
    const hint = await screen.findByTestId('equipment-removal-hint');
    expect(hint.textContent).toContain('2 Personen');
    expect(hint.textContent).toContain('bisher 1');
    expect(hint.textContent).toContain('Deine Stimme zählt erst');
    expect(screen.queryByRole('button', { name: 'Aus dem Gym nehmen' })).toBeNull();
    await expectNoA11yViolations(container);

    fireEvent.click(screen.getByRole('button', { name: 'Falsch zugeordnet' }));
    await vi.waitFor(() => expect(equipment.remove).toHaveBeenCalledWith(item, false));
  });

  it('shows origin, data date and attribution of manufacturer data (#133)', async () => {
    const item = device({
      id: 'e1',
      origin: 'manufacturer',
      sourceId: 'q1',
      sourceAsOf: '2026-11-30',
    });
    await render(EquipmentEdit, {
      providers: [
        ...providers(fakeEquipment([item])),
        {
          provide: EquipmentCatalogService,
          useValue: {
            catalog: () => ({
              sources: [
                { id: 'q1', manufacturer: 'Beispielwerk', attribution: 'Daten: Beispielwerk' },
              ],
            }),
          },
        },
      ],
      inputs: { id: 'g1', equipmentId: 'e1' },
    });
    expect(
      await screen.findByText(/^Herstellerdaten · Stand .*2026 · Quelle: Daten: Beispielwerk$/),
    ).toBeTruthy();
  });

  it('adds exercises everywhere through the exercise sheet', async () => {
    const item = device({ id: 'e1' });
    const equipment = fakeEquipment([item]);
    const sheets = {
      open: vi.fn(() => ({ result: Promise.resolve({ ids: ['x2'], onlyHere: false }) })),
    };
    await render(EquipmentEdit, {
      providers: providers(equipment, { sheets }),
      inputs: { id: 'g1', equipmentId: 'e1' },
    });
    fireEvent.click(await screen.findByRole('button', { name: 'Übungen ergänzen' }));
    await vi.waitFor(() => expect(equipment.addExercises).toHaveBeenCalledWith('m1', ['x2']));
    expect(sheets.open).toHaveBeenCalledWith(
      expect.anything(),
      expect.objectContaining({
        data: expect.objectContaining({ exclude: ['x1'], libraryEquipment: ['cable'] }),
      }),
    );
  });

  it('adds an exercise only in this gym and excludes one on this device', async () => {
    const item = device({ id: 'e1' });
    const equipment = fakeEquipment([item]);
    const sheets = {
      open: vi.fn(() => ({ result: Promise.resolve({ ids: ['x2'], onlyHere: true }) })),
    };
    const { container, fixture } = await render(EquipmentEdit, {
      providers: providers(equipment, { sheets }),
      inputs: { id: 'g1', equipmentId: 'e1' },
    });
    const executability = TestBed.inject(ExecutabilityService) as unknown as ReturnType<
      typeof fakeExecutability
    >;
    fireEvent.click(await screen.findByRole('button', { name: 'Übungen ergänzen' }));
    await vi.waitFor(() =>
      expect(executability.setOverride).toHaveBeenCalledWith('g1', 'x2', 'e1', 'added'),
    );
    expect(equipment.addExercises).not.toHaveBeenCalled();
    await fixture.whenStable();
    expect(screen.getByText('Übungen an diesem Gerät · 2')).toBeTruthy();
    expect(screen.getByText('nur in diesem Gym')).toBeTruthy();
    expect(screen.getByRole('button', { name: 'Face Pulls entfernen' })).toBeTruthy();

    fireEvent.click(
      screen.getByRole('button', { name: 'Rudern am Kabel an diesem Gerät ausschließen' }),
    );
    await vi.waitFor(() => expect(screen.getByText('hier ausgeschlossen')).toBeTruthy());
    expect(executability.setOverride).toHaveBeenCalledWith('g1', 'x1', 'e1', 'excluded');
    expect(screen.getByText('Übungen an diesem Gerät · 1')).toBeTruthy();
    await expectNoA11yViolations(container);

    fireEvent.click(screen.getByRole('button', { name: 'Rudern am Kabel wieder zulassen' }));
    await vi.waitFor(() =>
      expect(executability.setOverride).toHaveBeenCalledWith('g1', 'x1', 'e1', null),
    );
  });
});

describe('GymSetup', () => {
  it('counts the devices, offers the copy while empty and asks how the gym is used', async () => {
    const equipment = fakeEquipment();
    const sheets = { open: vi.fn(() => ({ result: Promise.resolve('home') })) };
    const { container } = await render(GymSetup, {
      providers: providers(equipment, { sheets }),
      inputs: { id: 'g1' },
    });
    const navigate = vi.spyOn(TestBed.inject(Router), 'navigate').mockResolvedValue(true);
    await vi.waitFor(() =>
      expect(screen.getByText('0 Geräte erfasst · 0 Übungen ausführbar')).toBeTruthy(),
    );
    expect(
      screen.getByRole('button', { name: /Als Kopie eines anderen Gyms starten/ }),
    ).toBeTruthy();
    await expectNoA11yViolations(container);

    equipment.items.set([device({ id: 'e1' })]);
    await vi.waitFor(() =>
      expect(screen.getByText('1 Gerät erfasst · 1 Übung ausführbar')).toBeTruthy(),
    );
    expect(screen.queryByRole('button', { name: /Als Kopie/ })).toBeNull();

    fireEvent.click(screen.getByRole('button', { name: 'Fertig' }));
    const gyms = TestBed.inject(GymStore) as unknown as { setHomeGym: ReturnType<typeof vi.fn> };
    await vi.waitFor(() => expect(gyms.setHomeGym).toHaveBeenCalledWith('g1'));
    expect(navigate).toHaveBeenCalledWith(['/gyms', 'g1'], { replaceUrl: true });
  });
});

describe('GymChecklist', () => {
  it('shows the source as checklist; checking reveals the quantity and done applies one batch', async () => {
    const source = [
      device({ id: 's1', gymId: 'g0', quantity: 2 }),
      device({ id: 's2', gymId: 'g0', modelId: 'm2', name: 'Latzug', quantity: 1 }),
    ];
    const equipment = fakeEquipment(source);
    const sheets = { open: vi.fn(() => ({ result: Promise.resolve('keep') })) };
    const { container } = await render(GymChecklist, {
      providers: providers(equipment, { sheets }),
      inputs: { id: 'g1', sourceId: 'g0' },
    });
    vi.spyOn(TestBed.inject(Router), 'navigate').mockResolvedValue(true);
    await vi.waitFor(() => expect(screen.getByText('0 Geräte ausgewählt')).toBeTruthy());
    expect(screen.queryByRole('spinbutton')).toBeNull();
    await expectNoA11yViolations(container);

    fireEvent.click(screen.getByRole('checkbox', { name: /Kabelzug doppelt/ }));
    await vi.waitFor(() => expect(screen.getByText('1 Gerät ausgewählt')).toBeTruthy());
    const quantity = screen.getByRole('spinbutton', { name: 'Anzahl Kabelzug doppelt' });
    expect(quantity).toHaveProperty('value', '2');
    await expectNoA11yViolations(container);

    fireEvent.click(screen.getByRole('button', { name: 'Fertig' }));
    await vi.waitFor(() => expect(equipment.applyChecklist).toHaveBeenCalled());
    const [gymId, sourceId, rows, keep] = equipment.applyChecklist.mock.calls[0] as unknown as [
      string,
      string,
      { key: string; checked: boolean }[],
      boolean,
    ];
    expect([gymId, sourceId, keep]).toEqual(['g1', 'g0', true]);
    expect(rows.map((row) => [row.key, row.checked])).toEqual([
      ['s1', true],
      ['s2', false],
    ]);
  });
});
