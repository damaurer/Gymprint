import { signal } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { Dexie } from 'dexie';
import { IDBFactory, IDBKeyRange } from 'fake-indexeddb';

import { ExerciseSettingsService } from '../exercises/exercise-settings.service';
import { INDEXED_DB, LOCAL_NOW, LocalStore } from '../offline/local-store.service';
import { SyncService } from '../offline/sync.service';
import { DeviceSettingsService } from '../settings/device-settings.service';
import type { GymEquipment } from './equipment';
import { EquipmentStore } from './equipment.service';
import { EquipmentUpkeepService, type UpkeepSession } from './equipment-upkeep.service';
import { ExecutabilityService } from './executability.service';
import type { Gym } from './gym';
import { GymStore } from './gym.service';

const NOW = Date.parse('2026-11-27T12:00:00.000Z');

function device(id: string, extra: Partial<GymEquipment> = {}): GymEquipment {
  return {
    id,
    gymId: 'g1',
    name: `Gerät ${id}`,
    status: 'available',
    exerciseIds: ['lat'],
    ...extra,
  } as GymEquipment;
}

async function setup({
  items = [device('e1')],
  lastUsed = null as string | null,
  questions = true,
  question = null as GymEquipment | null,
  gym = null as Partial<Gym> | null,
} = {}) {
  const factory = new IDBFactory();
  Object.assign(Dexie.dependencies, { indexedDB: factory, IDBKeyRange });
  const clock = { now: NOW };
  const equipment = {
    items: signal(items),
    inGym: (gymId: string) => items.filter((item) => item.gymId === gymId),
    item: (id: string) => items.find((item) => item.id === id),
    report: vi.fn().mockResolvedValue(undefined),
    confirm: vi.fn().mockResolvedValue(undefined),
    question: vi.fn().mockResolvedValue(question),
  };
  const settings = {
    lastUsedEquipment: vi.fn().mockResolvedValue(lastUsed),
    linkEquipment: vi.fn().mockResolvedValue(undefined),
  };
  TestBed.configureTestingModule({
    providers: [
      { provide: INDEXED_DB, useValue: { indexedDB: factory, IDBKeyRange } },
      { provide: SyncService, useValue: { sync: vi.fn().mockResolvedValue(undefined) } },
      { provide: LOCAL_NOW, useValue: () => new Date(clock.now) },
      { provide: EquipmentStore, useValue: equipment },
      {
        provide: ExecutabilityService,
        useValue: {
          executableIn: () => [
            { exerciseId: 'lat', equipmentIds: items.map((item) => item.id), anywhere: false },
          ],
        },
      },
      { provide: ExerciseSettingsService, useValue: settings },
      { provide: DeviceSettingsService, useValue: { gymQuestions: signal(questions) } },
      { provide: GymStore, useValue: { mirrored: () => gym } },
    ],
  });
  await TestBed.inject(LocalStore).open('me');
  return { service: TestBed.inject(EquipmentUpkeepService), equipment, settings, clock };
}

const SESSION: UpkeepSession = {
  id: 's1',
  gymId: 'g1',
  exerciseIds: ['lat'],
  equipmentSkips: [],
};

describe('EquipmentUpkeepService', () => {
  it('meldet beim Überspringen mit „Gerät defekt“ das einzige passende Gerät (FA-GYM-10)', async () => {
    const { service, equipment } = await setup();
    const target = await service.reportSkip('g1', 'lat', 'equipment_broken');
    expect(target).toMatchObject({ id: 'e1' });
    expect(equipment.report).toHaveBeenCalledWith(
      expect.objectContaining({ id: 'e1' }),
      'defective',
      'skip',
    );
  });

  it('meldet ohne Gym, bei anderen Gründen und ohne passendes Gerät nichts (FA-GYM-28)', async () => {
    const { service, equipment } = await setup();
    expect(await service.reportSkip(null, 'lat', 'equipment_broken')).toBe('none');
    expect(await service.reportSkip('g1', 'lat', 'equipment_busy')).toBe('none');
    expect(await service.reportSkip('g1', 'squat', 'equipment_missing')).toBe('none');
    expect(equipment.report).not.toHaveBeenCalled();
  });

  it('nimmt bei mehreren Geräten das zuletzt genutzte, sonst fragt die Zusammenfassung', async () => {
    const items = [device('e1'), device('e2')];
    const known = await setup({ items, lastUsed: 'e2' });
    expect(await known.service.reportSkip('g1', 'lat', 'equipment_missing')).toMatchObject({
      id: 'e2',
    });
    expect(known.equipment.report).toHaveBeenCalledWith(items[1], 'removed', 'skip');

    TestBed.resetTestingModule();
    const unknown = await setup({ items });
    expect(await unknown.service.reportSkip('g1', 'lat', 'equipment_missing')).toBe('ask');
    expect(unknown.equipment.report).not.toHaveBeenCalled();
  });

  it('fragt zuerst, welches Gerät beim Überspringen gemeint war, und merkt es als zuletzt genutzt', async () => {
    const items = [device('e1'), device('e2')];
    const { service, equipment, settings } = await setup({ items, question: items[0]! });
    const session: UpkeepSession = {
      ...SESSION,
      equipmentSkips: [{ exerciseId: 'lat', exerciseName: 'Latzug', reason: 'equipment_broken' }],
    };
    const card = await service.card(session);
    expect(card?.kind).toBe('which');
    if (card?.kind !== 'which') return;
    expect(card.question.candidates.map((item) => item.id)).toEqual(['e1', 'e2']);
    expect(equipment.question).not.toHaveBeenCalled();
    await service.chooseSkipDevice(session, card.question, items[1]!);
    expect(equipment.report).toHaveBeenCalledWith(items[1], 'defective', 'skip');
    expect(settings.linkEquipment).toHaveBeenCalledWith('lat', 'g1', 'e2');
    // Je Einheit nur einmal
    expect(await service.card(session)).toBeNull();
  });

  it('meldet mit „Nur ansehen“ nur „Defekt“ und fragt nicht „Stimmt das noch?“ (#89)', async () => {
    const viewOnly = { id: 'g1', kind: 'home', access: 'view' } as const;
    const { service, equipment } = await setup({ gym: viewOnly, question: device('e1') });
    expect(await service.reportSkip('g1', 'lat', 'equipment_missing')).toBe('none');
    expect(await service.reportSkip('g1', 'lat', 'equipment_broken')).toMatchObject({ id: 'e1' });
    expect(equipment.report).toHaveBeenCalledTimes(1);
    expect(
      await service.card({
        ...SESSION,
        equipmentSkips: [
          { exerciseId: 'lat', exerciseName: 'Latzug', reason: 'equipment_missing' },
        ],
      }),
    ).toBeNull();
    expect(equipment.question).not.toHaveBeenCalled();

    TestBed.resetTestingModule();
    const editing = await setup({ gym: { ...viewOnly, access: 'edit' }, question: device('e1') });
    expect(await editing.service.card(SESSION)).toMatchObject({ kind: 'confirm' });
  });

  it('fragt „Stimmt das noch?“ nur mit Gym, eingeschaltet und einmal je Einheit', async () => {
    const item = device('e1', { lastConfirmedAt: null });
    const { service, equipment } = await setup({ question: item });
    expect(await service.card({ ...SESSION, gymId: null })).toBeNull();
    const card = await service.card(SESSION);
    expect(card).toMatchObject({ kind: 'confirm', item: { id: 'e1' } });
    expect(equipment.question).toHaveBeenCalledWith('g1', ['lat'], [], new Date(NOW));
    expect(await service.card(SESSION)).toBeNull();

    TestBed.resetTestingModule();
    const off = await setup({ question: item, questions: false });
    expect(await off.service.card(SESSION)).toBeNull();
    expect(off.equipment.question).not.toHaveBeenCalled();
  });

  it('antwortet über Bestätigen oder Melden und lässt übersprungene Geräte 14 Tage aus', async () => {
    const item = device('e1');
    const { service, equipment, clock } = await setup({ question: item });
    await service.answer(item, 'confirm');
    expect(equipment.confirm).toHaveBeenCalledWith(item, 'question');
    await service.answer(item, 'stillDefective');
    expect(equipment.report).toHaveBeenCalledWith(item, 'defective', 'question');
    await service.answer(item, 'available');
    expect(equipment.report).toHaveBeenLastCalledWith(item, 'available', 'question');

    await service.skip(item);
    await service.card({ ...SESSION, id: 's2' });
    expect(equipment.question).toHaveBeenLastCalledWith('g1', ['lat'], ['e1'], new Date(NOW));
    clock.now = NOW + 15 * 24 * 60 * 60_000;
    await service.card({ ...SESSION, id: 's3' });
    expect(equipment.question).toHaveBeenLastCalledWith('g1', ['lat'], [], new Date(clock.now));
  });
});
