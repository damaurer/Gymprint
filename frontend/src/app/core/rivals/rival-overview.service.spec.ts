import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { signal } from '@angular/core';
import { TestBed } from '@angular/core/testing';

import { ShellStateService } from '../../layout/shell-state.service';
import { ConnectivityService } from '../offline/connectivity.service';
import { LocalStore } from '../offline/local-store.service';
import { RivalReactionService } from './rival-reaction.service';
import type { RivalContacts, RivalHistoryPage } from './rival-overview';
import { RivalOverviewService } from './rival-overview.service';
import { RivalService } from './rival.service';

const CONTACTS: RivalContacts = {
  status: 'active',
  max: 100,
  rivals: [
    {
      id: 'r1',
      name: 'Sam Berger',
      firstName: 'Sam',
      connectedAt: '2026-10-03T10:00:00Z',
      lastActivityAt: '2026-11-28T10:00:00Z',
      lastStartedAt: '2026-11-28T10:00:00Z',
      lastStartedPlan: 'Tag A',
      paused: false,
      muted: false,
    },
  ],
  incoming: ['2026-11-28T10:00:00Z', '2026-11-27T10:00:00Z'],
};

const PAGE: RivalHistoryPage = { entries: [], next: null };

function setup(options: { readAt?: string | null; muted?: Map<string, boolean> } = {}) {
  const readCache = new Map<string, unknown>();
  const rows = new Map<string, { id: string; muted: boolean }>();
  const write = vi.fn(async (change: { id: string; op: string; patch: { muted: boolean } }) => {
    rows.set(change.id, { id: change.id, muted: change.patch.muted });
  });
  const rivals = {
    active: signal(true),
    consented: signal(true),
    profile: signal({ readAt: options.readAt ?? null }),
    update: vi.fn(() => Promise.resolve()),
  };
  const reactions = { remember: vi.fn(() => Promise.resolve()) };
  const online = signal(true);
  TestBed.configureTestingModule({
    providers: [
      provideHttpClient(),
      provideHttpClientTesting(),
      { provide: RivalService, useValue: rivals },
      { provide: RivalReactionService, useValue: reactions },
      { provide: ConnectivityService, useValue: { online, offline: signal(false) } },
      {
        provide: LocalStore,
        useValue: {
          live: () => signal(options.muted ?? new Map()),
          write,
          database: async () => ({ records: () => ({ get: async (id: string) => rows.get(id) }) }),
          cache: vi.fn(async (key: string, value: unknown) => void readCache.set(key, value)),
          cached: vi.fn(async (key: string) => readCache.get(key)),
        },
      },
    ],
  });
  return {
    service: TestBed.inject(RivalOverviewService),
    http: TestBed.inject(HttpTestingController),
    shell: TestBed.inject(ShellStateService),
    rivals,
    reactions,
    write,
    readCache,
  };
}

describe('RivalOverviewService (#120)', () => {
  it('lädt die Kontrahenten, legt sie in den Lese-Cache und liest sie offline daraus', async () => {
    const { service, http, readCache } = setup();
    const loaded = service.loadContacts();
    http.expectOne('/api/rivals/contacts').flush(CONTACTS);
    expect(await loaded).toEqual({ value: CONTACTS, cached: false });
    expect(readCache.get('rivals:contacts')).toEqual(CONTACTS);

    const offline = service.loadContacts();
    http.expectOne('/api/rivals/contacts').error(new ProgressEvent('offline'), { status: 0 });
    expect(await offline).toEqual({ value: CONTACTS, cached: true });
  });

  it('zählt Ungelesenes ab dem Lesestand, setzt die Navigation und markiert als gelesen', async () => {
    const { service, http, shell, rivals } = setup({ readAt: '2026-11-28T00:00:00Z' });
    service.start();
    TestBed.tick();
    http.expectOne('/api/rivals/contacts').flush(CONTACTS);
    await Promise.resolve();
    TestBed.tick();
    expect(service.unread()).toBe(1);
    expect(shell.rivalsUnread()).toBe(1);

    const now = new Date('2026-11-28T12:00:00Z');
    await service.markRead(now);
    expect(rivals.update).toHaveBeenCalledWith({ readAt: now.toISOString() });
  });

  it('cacht die erste Seite des Verlaufs je Sprache und Person und gibt die Auswahl weiter', async () => {
    const { service, http, readCache, reactions } = setup();
    const page = service.history('de', 'r1');
    http.expectOne('/api/rivals/history?language=de&limit=50&rival=r1').flush(PAGE);
    expect((await page).cached).toBe(false);
    expect(readCache.get('rivals:history:de:r1')).toEqual(PAGE);
    expect(reactions.remember).toHaveBeenCalledWith([], 'de');

    const more = service.history('de', null, 'cursor');
    http.expectOne('/api/rivals/history?language=de&limit=50&before=cursor').flush(PAGE);
    await more;
    expect(readCache.has('rivals:history:de:all')).toBe(false);
  });

  it('schaltet stumm über die Warteschlange und zeigt den lokalen Stand', async () => {
    const { service, http, write } = setup({ muted: new Map([['r1', true]]) });
    const loaded = service.loadContacts();
    http.expectOne('/api/rivals/contacts').flush(CONTACTS);
    await loaded;
    expect(service.contacts()!.rivals[0]!.muted).toBe(true);

    await service.mute('r1', true);
    await service.mute('r1', false);
    expect(write.mock.calls.map(([change]) => change.op)).toEqual(['CREATE', 'UPDATE']);
    expect(write).toHaveBeenLastCalledWith({
      entity: 'rival-mute',
      id: 'r1',
      op: 'UPDATE',
      patch: { muted: false },
    });
  });

  it('nimmt nach dem Beenden die Person sofort aus der Liste', async () => {
    const { service, http } = setup();
    const loaded = service.loadContacts();
    http.expectOne('/api/rivals/contacts').flush(CONTACTS);
    await loaded;

    const ended = service.end('r1');
    http.expectOne({ method: 'DELETE', url: '/api/rivals/contacts/r1' }).flush(null);
    await Promise.resolve();
    await Promise.resolve();
    expect(service.contacts()!.rivals).toEqual([]);
    http.expectOne('/api/rivals/contacts').flush({ ...CONTACTS, rivals: [] });
    await ended;
  });

  it('sendet eine Meldung mit Anlass, Beschreibung und Beenden', async () => {
    const { service, http } = setup();
    const sent = service.report('r1', 'name', '  ', false);
    const request = http.expectOne({ method: 'POST', url: '/api/rivals/contacts/r1/report' });
    expect(request.request.body).toEqual({ reason: 'name', note: null, end: false });
    request.flush(null);
    await sent;
  });
});
