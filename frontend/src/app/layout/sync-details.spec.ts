import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { Component, inject } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { fireEvent, render, screen, within } from '@testing-library/angular';
import { Dexie } from 'dexie';
import { IDBFactory, IDBKeyRange } from 'fake-indexeddb';

import { ConnectivityService } from '../core/offline/connectivity.service';
import { LOCAL_MIGRATIONS } from '../core/offline/local-schema';
import { INDEXED_DB, LOCAL_SCHEMA, LocalStore } from '../core/offline/local-store.service';
import { SheetService } from '../shared/ui/sheet/sheet.service';
import { expectNoA11yViolations } from '../../testing/a11y';
import { provideTestTranslations } from '../../testing/translations';
import { SyncDetails } from './sync-details';

@Component({ template: '' })
class Host {
  readonly sheets = inject(SheetService);
}

async function open() {
  const factory = new IDBFactory();
  Object.assign(Dexie.dependencies, { indexedDB: factory, IDBKeyRange });
  await render(Host, {
    providers: [
      provideHttpClient(),
      provideHttpClientTesting(),
      provideTestTranslations(),
      { provide: INDEXED_DB, useValue: { indexedDB: factory, IDBKeyRange } },
      {
        provide: LOCAL_SCHEMA,
        useValue: [
          ...LOCAL_MIGRATIONS,
          { version: 100, description: 'Test', stores: { 'example-note': 'id' } },
        ],
      },
    ],
  });
  const db = (await TestBed.inject(LocalStore).open('profile-a'))!;
  TestBed.inject(SheetService).open(SyncDetails, { label: 'Abgleich' });
  return { db, dialog: await screen.findByRole('dialog', { name: 'Abgleich' }) };
}

beforeEach(() => {
  vi.stubGlobal('matchMedia', (query: string) => ({
    matches: false,
    media: query,
    addEventListener: vi.fn(),
    removeEventListener: vi.fn(),
  }));
});
afterEach(() => vi.unstubAllGlobals());

describe('SyncDetails', () => {
  afterEach(() => TestBed.resetTestingModule());

  it('lists conflicts and syncs on request', async () => {
    const { db, dialog } = await open();
    await db.conflicts.bulkPut([
      {
        id: 'k1',
        kind: 'discarded',
        entity: 'example-note',
        objectId: 'n1',
        op: 'UPDATE',
        errorKey: 'error.sync.deleted',
        at: '',
      },
      {
        id: 'k2',
        kind: 'conflict',
        entity: 'example-note',
        objectId: 'n2',
        op: 'UPDATE',
        local: { text: 'A' },
        server: { text: 'B' },
        at: '',
      },
    ]);

    expect(await within(dialog).findByText(/auf einem anderen Gerät gelöscht/)).toBeTruthy();
    expect(within(dialog).getByText('Noch nicht abgeglichen.')).toBeTruthy();
    await expectNoA11yViolations(dialog);

    fireEvent.click(within(dialog).getByRole('button', { name: 'Verstanden' }));
    await vi.waitFor(async () => expect(await db.conflicts.count()).toBe(1));

    fireEvent.click(within(dialog).getByRole('button', { name: 'Jetzt abgleichen' }));
    await vi.waitFor(() => TestBed.inject(HttpTestingController).expectOne('/api/sync/snapshot'));
  });

  it('disables syncing offline and says why', async () => {
    const { dialog } = await open();
    TestBed.inject(ConnectivityService).markUnreachable();

    const button = await within(dialog).findByRole('button', {
      name: 'Jetzt abgleichen',
      description: 'Abgleichen geht nur mit Verbindung.',
    });
    expect(button.hasAttribute('disabled')).toBe(true);
    expect(within(dialog).getByText(/^Offline – alles außer KI verfügbar/)).toBeTruthy();
  });
});
