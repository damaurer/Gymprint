import { signal } from '@angular/core';
import { ActivatedRoute, convertToParamMap, type ParamMap, provideRouter } from '@angular/router';
import { BehaviorSubject } from 'rxjs';
import { fireEvent, render, screen } from '@testing-library/angular';

import { ConnectivityService } from '../../core/offline/connectivity.service';
import { SyncService } from '../../core/offline/sync.service';
import { RivalReactionService } from '../../core/rivals/rival-reaction.service';
import type { RivalFeedEntry } from '../../core/rivals/rival-events';
import { RivalService } from '../../core/rivals/rival.service';
import { SheetService } from '../../shared/ui/sheet/sheet.service';
import { expectNoA11yViolations } from '../../../testing/a11y';
import { provideTestTranslations } from '../../../testing/translations';
import { RivalFeed } from './feed';

describe('RivalFeed', () => {
  const entries: RivalFeedEntry[] = [
    {
      id: 'e2',
      kind: 'record',
      sender: 'Sam',
      text: 'neue Bestleistung: Bankdrücken, 85,0 kg × 5',
      occurredAt: new Date().toISOString(),
      late: false,
    },
    {
      id: 'e1',
      kind: 'started',
      sender: 'Sam',
      text: 'hat um 07:30 trainiert',
      occurredAt: new Date(Date.now() - 3_600_000).toISOString(),
      late: true,
    },
  ];

  async function setup(
    options: {
      offline?: boolean;
      entries?: RivalFeedEntry[];
      fail?: boolean;
      active?: boolean;
      chosen?: Map<string, string | null>;
      params?: BehaviorSubject<ParamMap>;
    } = {},
  ) {
    // Das Blatt bleibt offen: nach dem Schließen lädt der Verlauf neu
    const sheets = { open: vi.fn(() => ({ result: new Promise<void>(() => undefined) })) };
    const reactions = {
      chosen: signal(options.chosen ?? new Map<string, string | null>()),
      cachedOption: vi.fn(() => ({ templateId: 't3', emoji: '🤖', text: 'Maschine!' })),
    };
    const rivals = {
      active: signal(options.active ?? true),
      events: vi.fn(() =>
        options.fail
          ? Promise.reject(new Error('down'))
          : Promise.resolve(options.entries ?? entries),
      ),
    };
    const view = await render(RivalFeed, {
      providers: [
        provideTestTranslations(),
        provideRouter([]),
        { provide: RivalService, useValue: rivals },
        { provide: SheetService, useValue: sheets },
        { provide: RivalReactionService, useValue: reactions },
        { provide: SyncService, useValue: { sync: vi.fn(() => Promise.resolve()) } },
        ...(options.params
          ? [{ provide: ActivatedRoute, useValue: { queryParamMap: options.params } }]
          : []),
        {
          provide: ConnectivityService,
          useValue: { offline: signal(!!options.offline), online: signal(!options.offline) },
        },
      ],
    });
    return { view, rivals, sheets };
  }

  it('zeigt die Mitteilungen der Kontrahenten mit fertigem Text', async () => {
    const { view, rivals } = await setup();
    expect(await screen.findByText(/neue Bestleistung: Bankdrücken/)).toBeTruthy();
    expect(screen.getByText(/hat um 07:30 trainiert/)).toBeTruthy();
    expect(screen.getByText(/nachgemeldet/)).toBeTruthy();
    expect(rivals.events).toHaveBeenCalledWith('de');
    expect(
      screen.getByRole('heading', { level: 2, name: 'Neues von deinen Kontrahenten' }),
    ).toBeTruthy();
    await expectNoA11yViolations(view.container);
  });

  it('erklärt die leere Liste', async () => {
    await setup({ entries: [] });
    expect(await screen.findByText('Noch nichts Neues')).toBeTruthy();
  });

  it('lädt offline nichts und sagt es', async () => {
    const { rivals } = await setup({ offline: true });
    expect(screen.getByText('Gerade offline')).toBeTruthy();
    expect(rivals.events).not.toHaveBeenCalled();
  });

  it('meldet einen Fehler beim Laden', async () => {
    await setup({ fail: true });
    expect(await screen.findByRole('alert')).toBeTruthy();
  });

  it('öffnet zu einer Mitteilung das Reaktionsblatt und zeigt die eigene Reaktion', async () => {
    const { sheets } = await setup({
      entries: [
        {
          ...entries[0]!,
          reaction: { templateId: 't1', emoji: '👏', text: 'Respekt!' },
        },
        entries[1]!,
      ],
    });
    expect(await screen.findByText(/Respekt!/)).toBeTruthy();
    const buttons = screen.getAllByRole('button', { name: /reagieren/ });
    expect(buttons).toHaveLength(2);
    fireEvent.click(buttons[1]!);
    expect(sheets.open).toHaveBeenCalledWith(
      expect.anything(),
      expect.objectContaining({ data: { eventId: 'e1' } }),
    );
  });

  it('zeigt eine lokal geänderte Reaktion vor dem Stand des Servers', async () => {
    await setup({
      chosen: new Map([['e2', 't3']]),
      entries: [{ ...entries[0]!, reaction: { templateId: 't1', emoji: '👏', text: 'Respekt!' } }],
    });
    expect(await screen.findByText(/Maschine!/)).toBeTruthy();
    expect(screen.queryByText(/Respekt!/)).toBeNull();
  });

  it('zeigt eine hier zurückgenommene Reaktion nicht mehr, auch wenn der Server sie noch nannte', async () => {
    await setup({
      chosen: new Map([['e2', null]]),
      entries: [{ ...entries[0]!, reaction: { templateId: 't1', emoji: '👏', text: 'Respekt!' } }],
    });
    await screen.findByText(/neue Bestleistung/);
    expect(screen.queryByTestId('rival-feed-reaction')).toBeNull();
  });

  it('sperrt Reaktionen, solange der Modus pausiert ist', async () => {
    await setup({ active: false });
    await screen.findByText(/neue Bestleistung/);
    for (const button of screen.getAllByRole('button', { name: /reagieren/ })) {
      expect((button as HTMLButtonElement).disabled).toBe(true);
    }
  });

  it('hebt die angetippte Mitteilung hervor und lädt bei einem weiteren Push neu', async () => {
    const params = new BehaviorSubject(convertToParamMap({ event: 'e1' }));
    const { view, rivals, sheets } = await setup({ params });
    await screen.findByText(/hat um 07:30 trainiert/);
    expect(view.container.querySelector('[aria-current="true"]')?.textContent).toContain(
      'hat um 07:30 trainiert',
    );
    expect(rivals.events).toHaveBeenCalledTimes(1);
    params.next(convertToParamMap({ event: 'e2' }));
    await view.fixture.whenStable();
    view.fixture.detectChanges();
    expect(rivals.events).toHaveBeenCalledTimes(2);
    expect(view.container.querySelector('[aria-current="true"]')?.textContent).toContain(
      'neue Bestleistung',
    );
    // Zu einer Mitteilung öffnet sich gleich das Reaktionsblatt (docs/07 11.15)
    expect(sheets.open).toHaveBeenLastCalledWith(
      expect.anything(),
      expect.objectContaining({ data: { eventId: 'e2' } }),
    );
  });
});
