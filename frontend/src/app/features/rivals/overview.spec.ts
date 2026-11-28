import { signal } from '@angular/core';
import { ActivatedRoute, convertToParamMap, type ParamMap, provideRouter } from '@angular/router';
import { BehaviorSubject } from 'rxjs';
import { fireEvent, render, screen } from '@testing-library/angular';

import { ConnectivityService } from '../../core/offline/connectivity.service';
import { SyncService } from '../../core/offline/sync.service';
import type {
  RivalContact,
  RivalContacts,
  RivalHistoryEntry,
} from '../../core/rivals/rival-overview';
import { RivalOverviewService } from '../../core/rivals/rival-overview.service';
import { RivalReactionService } from '../../core/rivals/rival-reaction.service';
import { RivalService } from '../../core/rivals/rival.service';
import { SheetService } from '../../shared/ui/sheet/sheet.service';
import { expectNoA11yViolations } from '../../../testing/a11y';
import { provideTestTranslations } from '../../../testing/translations';
import { RivalOverview } from './overview';

function contact(id: string, name: string, overrides: Partial<RivalContact> = {}): RivalContact {
  return {
    id,
    name,
    firstName: name.split(' ')[0]!,
    connectedAt: '2026-10-03T10:00:00Z',
    lastActivityAt: new Date().toISOString(),
    lastStartedAt: null,
    lastStartedPlan: null,
    paused: false,
    muted: false,
    ...overrides,
  };
}

const ENTRIES: RivalHistoryEntry[] = [
  {
    id: 'e2',
    kind: 'started',
    own: false,
    senderId: 'r1',
    sender: 'Sam',
    text: 'hat ein Training gestartet: Tag A',
    occurredAt: new Date().toISOString(),
    late: false,
    reactions: [],
    options: [],
    chosen: null,
  },
  {
    id: 'e1',
    kind: 'record',
    own: true,
    senderId: 'me',
    sender: null,
    text: 'Du hast eine neue Bestleistung aufgestellt: Bankdrücken',
    occurredAt: new Date().toISOString(),
    late: false,
    reactions: [
      { id: 'x1', personId: 'r1', name: 'Sam Berger', emoji: '👏', text: 'Respekt!', own: false },
    ],
    options: [],
    chosen: null,
  },
];

describe('RivalOverview (#120)', () => {
  async function setup(
    options: {
      rivals?: RivalContact[];
      status?: 'active' | 'paused';
      fail?: boolean;
      params?: BehaviorSubject<ParamMap>;
    } = {},
  ) {
    const contacts = signal<RivalContacts | null>(null);
    const value: RivalContacts = {
      status: 'active',
      max: 100,
      rivals: options.rivals ?? [
        contact('r1', 'Sam Berger', {
          lastStartedAt: new Date(Date.now() - 12 * 60_000).toISOString(),
        }),
        contact('r2', 'Noah Klein', { paused: true, muted: true }),
      ],
      incoming: [],
    };
    const overview = {
      contacts,
      loadContacts: vi.fn(async () => {
        if (options.fail) throw new Error('down');
        contacts.set(value);
        return { value, cached: false };
      }),
      cachedHistory: vi.fn(async () => undefined),
      history: vi.fn(async () => {
        if (options.fail) throw new Error('down');
        return { value: { entries: ENTRIES, next: null }, cached: false };
      }),
      markRead: vi.fn(() => Promise.resolve()),
    };
    const status = options.status ?? 'active';
    const rivals = {
      active: signal(status === 'active'),
      status: signal(status),
      update: vi.fn(() => Promise.resolve()),
    };
    const sheets = { open: vi.fn(() => ({ result: new Promise<void>(() => undefined) })) };
    const view = await render(RivalOverview, {
      providers: [
        provideTestTranslations(),
        provideRouter([]),
        { provide: RivalOverviewService, useValue: overview },
        { provide: RivalService, useValue: rivals },
        { provide: SheetService, useValue: sheets },
        { provide: RivalReactionService, useValue: { chosen: signal(new Map()) } },
        { provide: SyncService, useValue: { sync: vi.fn(() => Promise.resolve()) } },
        {
          provide: ConnectivityService,
          useValue: { online: signal(true), offline: signal(false) },
        },
        ...(options.params
          ? [
              {
                provide: ActivatedRoute,
                useValue: {
                  queryParamMap: options.params,
                  snapshot: { queryParamMap: options.params.value },
                },
              },
            ]
          : []),
      ],
    });
    return { view, overview, rivals, sheets };
  }

  it('zeigt Kontrahenten mit Zustand als Text und den Verlauf nach Tagen', async () => {
    const { view, overview } = await setup();
    expect(await screen.findByText('hat ein Training gestartet: Tag A')).toBeTruthy();
    expect(screen.getByRole('button', { name: 'Sam Berger, gestartet' })).toBeTruthy();
    expect(screen.getByRole('button', { name: 'Noah Klein, pausiert · stumm' })).toBeTruthy();
    expect(screen.getByRole('heading', { level: 3, name: 'Heute' })).toBeTruthy();
    expect(screen.getByText('Sam: 👏 Respekt!')).toBeTruthy();
    expect(
      screen.getAllByRole('button', { name: 'Auf die Mitteilung von Sam reagieren' }),
    ).toHaveLength(1);
    expect(overview.markRead).toHaveBeenCalled();
    await expectNoA11yViolations(view.container);
  });

  it('filtert den Verlauf nach einem Kontrahenten', async () => {
    const { overview } = await setup();
    fireEvent.click(await screen.findByRole('button', { name: 'Sam Berger, gestartet' }));
    expect(await screen.findByText('Nur mit Sam')).toBeTruthy();
    expect(overview.history).toHaveBeenLastCalledWith('de', 'r1');
    expect(screen.getByRole('link', { name: 'Details' }).getAttribute('href')).toBe('/rivals/r1');
  });

  it('erklärt den leeren Zustand mit „Kontrahent hinzufügen“', async () => {
    const { view } = await setup({ rivals: [] });
    expect(await screen.findByRole('heading', { name: 'Noch keine Kontrahenten' })).toBeTruthy();
    expect(screen.getAllByRole('link', { name: /Kontrahent hinzufügen/ }).length).toBeGreaterThan(
      0,
    );
    await expectNoA11yViolations(view.container);
  });

  it('zeigt pausiert ein Band, sperrt Reagieren und schaltet wieder ein', async () => {
    const { rivals } = await setup({ status: 'paused' });
    expect(await screen.findByText(/Kontrahenten sehen dich als pausiert/)).toBeTruthy();
    expect(
      (
        screen.getByRole('button', {
          name: 'Auf die Mitteilung von Sam reagieren',
        }) as HTMLButtonElement
      ).disabled,
    ).toBe(true);
    fireEvent.click(screen.getByRole('button', { name: 'Einschalten' }));
    expect(rivals.update).toHaveBeenCalledWith({ active: true });
  });

  it('bietet ab zehn Kontrahenten „Alle“ an', async () => {
    await setup({
      rivals: Array.from({ length: 12 }, (_, i) => contact(`r${i}`, `Person ${i}`)),
    });
    const all = await screen.findByRole('link', { name: /Alle/ });
    expect(all.getAttribute('href')).toBe('/rivals/all');
    expect(screen.getAllByTestId('rival-person')).toHaveLength(9);
  });

  it('öffnet zu einem Push das Reaktionsblatt', async () => {
    const params = new BehaviorSubject(convertToParamMap({ event: 'e2' }));
    const { sheets } = await setup({ params });
    expect(sheets.open).toHaveBeenCalledWith(
      expect.anything(),
      expect.objectContaining({ data: { eventId: 'e2' } }),
    );
    expect(await screen.findByText('hat ein Training gestartet: Tag A')).toBeTruthy();
    expect(screen.getAllByTestId('rival-history-entry')[0]!.getAttribute('aria-current')).toBe(
      'true',
    );
  });

  it('meldet einen Fehler ohne Cache', async () => {
    await setup({ fail: true });
    expect(await screen.findByRole('alert')).toBeTruthy();
  });
});
