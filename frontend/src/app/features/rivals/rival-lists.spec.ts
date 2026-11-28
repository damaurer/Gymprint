import { signal } from '@angular/core';
import { provideRouter } from '@angular/router';
import { fireEvent, render, screen } from '@testing-library/angular';

import { ConnectivityService } from '../../core/offline/connectivity.service';
import type { RivalContact, RivalContacts } from '../../core/rivals/rival-overview';
import { RivalOverviewService } from '../../core/rivals/rival-overview.service';
import { RivalReactionService } from '../../core/rivals/rival-reaction.service';
import { RivalService } from '../../core/rivals/rival.service';
import { ConfirmService } from '../../shared/ui/confirm/confirm';
import { expectNoA11yViolations } from '../../../testing/a11y';
import { provideTestTranslations } from '../../../testing/translations';
import { RivalAll } from './all';
import { RivalBlockedList } from './blocked';
import { RivalCard } from './rival-card';

function contact(id: string, name: string, overrides: Partial<RivalContact> = {}): RivalContact {
  return {
    id,
    name,
    firstName: name.split(' ')[0]!,
    connectedAt: '2026-10-03T10:00:00Z',
    lastActivityAt: new Date(Date.now() - 3 * 24 * 3_600_000).toISOString(),
    lastStartedAt: null,
    lastStartedPlan: null,
    paused: false,
    muted: false,
    ...overrides,
  };
}

const CONTACTS: RivalContacts = {
  status: 'active',
  max: 100,
  rivals: [
    contact('r1', 'Sam Berger', {
      lastStartedAt: new Date(Date.now() - 12 * 60_000).toISOString(),
    }),
    contact('r2', 'Noah Klein', { muted: true }),
    contact('r3', 'Mia Roth', { paused: true }),
  ],
  incoming: [],
};

const online = {
  provide: ConnectivityService,
  useValue: { online: signal(true), offline: signal(false) },
};

describe('RivalAll (#120)', () => {
  it('listet und durchsucht alle Kontrahenten mit Zustand', async () => {
    const view = await render(RivalAll, {
      providers: [
        provideTestTranslations(),
        provideRouter([]),
        online,
        {
          provide: RivalOverviewService,
          useValue: { contacts: signal(CONTACTS), loadContacts: vi.fn(() => Promise.resolve()) },
        },
      ],
    });
    expect(screen.getByText('3 von 100 Kontrahenten · nach Aktivität')).toBeTruthy();
    expect(screen.getAllByTestId('rival-all-row')).toHaveLength(3);
    expect(screen.getByText(/gestartet/)).toBeTruthy();
    expect(screen.getByText(/^stumm · zuletzt/)).toBeTruthy();
    expect(screen.getByText('pausiert')).toBeTruthy();
    await expectNoA11yViolations(view.container);

    fireEvent.input(screen.getByRole('searchbox', { name: 'Kontrahenten suchen' }), {
      target: { value: 'kle' },
    });
    expect(screen.getAllByTestId('rival-all-row')).toHaveLength(1);
    expect(screen.getByText('1 von 3 Kontrahenten')).toBeTruthy();
  });
});

describe('RivalBlockedList (#120)', () => {
  it('gibt eine blockierte Person nach Rückfrage frei', async () => {
    const unblock = vi.fn(() => Promise.resolve());
    const view = await render(RivalBlockedList, {
      providers: [
        provideTestTranslations(),
        online,
        { provide: ConfirmService, useValue: { confirm: vi.fn(() => Promise.resolve(true)) } },
        {
          provide: RivalOverviewService,
          useValue: {
            blocked: vi.fn(() =>
              Promise.resolve([
                { id: 'b1', name: 'Alex Stein', blockedAt: '2026-11-01T10:00:00Z' },
              ]),
            ),
            unblock,
          },
        },
      ],
    });
    expect(await screen.findByText('Alex Stein')).toBeTruthy();
    await expectNoA11yViolations(view.container);
    fireEvent.click(screen.getByRole('button', { name: 'Alex Stein freigeben' }));
    await vi.waitFor(() => expect(unblock).toHaveBeenCalledWith('b1'));
    expect(await screen.findByText('Du hast niemanden blockiert.')).toBeTruthy();
  });
});

describe('RivalCard (#120)', () => {
  async function setup(active: boolean, contacts: RivalContacts | null = CONTACTS) {
    return render(RivalCard, {
      providers: [
        provideTestTranslations(),
        provideRouter([]),
        online,
        { provide: RivalService, useValue: { active: signal(active) } },
        { provide: RivalReactionService, useValue: { chosen: signal(new Map()) } },
        {
          provide: RivalOverviewService,
          useValue: {
            contacts: signal(contacts),
            unread: signal(2),
            cachedHistory: vi.fn(async () => undefined),
            history: vi.fn(async () => ({
              value: {
                entries: [
                  {
                    id: 'e1',
                    kind: 'started',
                    own: false,
                    senderId: 'r1',
                    sender: 'Sam',
                    text: 'hat ein Training gestartet',
                    occurredAt: new Date(Date.now() - 12 * 60_000).toISOString(),
                    late: false,
                    reactions: [],
                    options: [],
                    chosen: null,
                  },
                ],
                next: null,
              },
              cached: false,
            })),
          },
        },
      ],
    });
  }

  it('zeigt die jüngste Mitteilung mit „Reagieren“ und die Kontrahenten', async () => {
    const view = await setup(true);
    const react = await screen.findByRole('link', { name: 'Auf die Mitteilung von Sam reagieren' });
    expect(react.getAttribute('href')).toBe('/rivals?event=e1');
    expect(screen.getByText('3 Kontrahenten')).toBeTruthy();
    expect(screen.getByText('2 neue Mitteilungen')).toBeTruthy();
    await expectNoA11yViolations(view.container);
  });

  it('fehlt bei ausgeschaltetem Modus', async () => {
    await setup(false);
    expect(screen.queryByTestId('home-rival-card')).toBeNull();
  });

  it('zeigt ohne Kontrahenten nur „Kontrahent hinzufügen“ (docs/04 §5.3)', async () => {
    const view = await setup(true, { ...CONTACTS, rivals: [] });
    const link = await screen.findByRole('link', { name: /Kontrahent hinzufügen/ });
    expect(link.getAttribute('href')).toBe('/rivals/connect');
    expect(screen.queryByTestId('home-rival-react')).toBeNull();
    await expectNoA11yViolations(view.container);
  });

  it('fehlt ausgeschaltet auch ohne Kontrahenten', async () => {
    await setup(false, { ...CONTACTS, rivals: [] });
    expect(screen.queryByTestId('home-rival-card')).toBeNull();
  });
});
