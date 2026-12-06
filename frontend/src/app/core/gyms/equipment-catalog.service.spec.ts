import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { computed, signal } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { Dexie } from 'dexie';
import { IDBFactory, IDBKeyRange } from 'fake-indexeddb';

import { AccountService } from '../auth/account.service';
import { INDEXED_DB, LOCAL_NOW, LocalStore, STORAGE_MANAGER } from '../offline/local-store.service';
import { PAGE_RELOAD } from '../pwa/pwa-update.service';
import { type EquipmentCatalog, exercisesWithType, sourceAttribution } from './equipment-catalog';
import { EQUIPMENT_CATALOG_META, EquipmentCatalogService } from './equipment-catalog.service';

const CATALOG: EquipmentCatalog = {
  revision: 3,
  version: '2026.12.1/2026.12.1',
  deviceTypes: [],
  required: { 'eq-leg-press-45': ['leg-press', 'calf-press'] },
  optional: { 'eq-leg-press-45': ['band'] },
};

function setup() {
  const factory = new IDBFactory();
  Object.assign(Dexie.dependencies, { indexedDB: factory, IDBKeyRange });
  TestBed.configureTestingModule({
    providers: [
      provideHttpClient(),
      provideHttpClientTesting(),
      { provide: INDEXED_DB, useValue: { indexedDB: factory, IDBKeyRange } },
      { provide: STORAGE_MANAGER, useValue: null },
      { provide: LOCAL_NOW, useValue: () => new Date('2026-12-03T08:00:00Z') },
      { provide: PAGE_RELOAD, useValue: vi.fn() },
      {
        provide: AccountService,
        useValue: { account: signal({ id: 'p1' }), sessionExpired: signal(false) },
      },
    ],
  });
  return {
    store: TestBed.inject(LocalStore),
    catalog: TestBed.inject(EquipmentCatalogService),
    http: TestBed.inject(HttpTestingController),
  };
}

/** Wartet, bis der Dienst die nächste Anfrage gestellt hat. */
async function nextRequest(http: HttpTestingController, url: string) {
  for (let i = 0; i < 100; i++) {
    const found = http.match(url);
    if (found.length > 0) return found[0];
    await new Promise((resolve) => setTimeout(resolve, 2));
  }
  return http.expectOne(url);
}

describe('exercisesWithType', () => {
  it('adds only the required exercises of the device type, without duplicates', () => {
    expect(exercisesWithType(['own', 'leg-press'], 'eq-leg-press-45', CATALOG)).toEqual([
      'own',
      'leg-press',
      'calf-press',
    ]);
    expect(exercisesWithType(['own'], null, CATALOG)).toEqual(['own']);
    expect(exercisesWithType(['own'], 'eq-unknown', CATALOG)).toEqual(['own']);
    expect(exercisesWithType(['own'], 'eq-leg-press-45', null)).toEqual(['own']);
  });
});

describe('sourceAttribution', () => {
  it('names the source of manufacturer data only if it asks for attribution (#133)', () => {
    const catalog: EquipmentCatalog = {
      ...CATALOG,
      sources: [{ id: 'q1', manufacturer: 'Beispielwerk', attribution: 'Daten: Beispielwerk' }],
    };
    expect(sourceAttribution('q1', catalog)).toBe('Daten: Beispielwerk');
    expect(sourceAttribution('q2', catalog)).toBeNull();
    expect(sourceAttribution(null, catalog)).toBeNull();
    expect(sourceAttribution('q1', CATALOG)).toBeNull();
  });
});

describe('EquipmentCatalogService', () => {
  afterEach(() => TestBed.resetTestingModule());

  it('mirrors the catalog and asks again with the ETag', async () => {
    const { store, catalog, http } = setup();
    const db = (await store.open('p1'))!;

    let done = catalog.refresh();
    const first = await nextRequest(http, '/api/equipment-catalog');
    expect(first.request.headers.has('If-None-Match')).toBe(false);
    first.flush(CATALOG, { headers: { ETag: '"catalog-3"' } });
    await done;
    expect((await db.meta.get(EQUIPMENT_CATALOG_META))?.value).toEqual({
      etag: '"catalog-3"',
      catalog: CATALOG,
    });

    done = catalog.refresh();
    const second = await nextRequest(http, '/api/equipment-catalog');
    expect(second.request.headers.get('If-None-Match')).toBe('"catalog-3"');
    second.flush(null, { status: 304, statusText: 'Not Modified' });
    await done;
    expect(((await db.meta.get(EQUIPMENT_CATALOG_META))?.value as { etag: string }).etag).toBe(
      '"catalog-3"',
    );
    http.verify();
  });

  it('can be read first from a computed signal (NG0602)', () => {
    const { catalog } = setup();
    // Wie GymPage.exerciseCount über ExecutabilityService.preview: der erste Zugriff startet den Abgleich
    const fromComputed = computed(() => catalog.catalog());

    expect(() => fromComputed()).not.toThrow();
    expect(fromComputed()).toBeNull();
  });
});
