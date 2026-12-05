import { HttpErrorResponse } from '@angular/common/http';
import { signal } from '@angular/core';
import { ActivatedRoute, Router, convertToParamMap, provideRouter } from '@angular/router';
import { of } from 'rxjs';
import { fireEvent, render, screen } from '@testing-library/angular';

import { ConnectivityService } from '../../core/offline/connectivity.service';
import { SyncService } from '../../core/offline/sync.service';
import type { RivalContact, RivalContacts } from '../../core/rivals/rival-overview';
import { RivalOverviewService } from '../../core/rivals/rival-overview.service';
import { RivalReactionService } from '../../core/rivals/rival-reaction.service';
import { RivalService } from '../../core/rivals/rival.service';
import { SheetService } from '../../shared/ui/sheet/sheet.service';
import { expectNoA11yViolations } from '../../../testing/a11y';
import { provideTestTranslations } from '../../../testing/translations';
import { RivalDetail } from './detail';

const SAM: RivalContact = {
  id: 'r1',
  name: 'Sam Berger',
  firstName: 'Sam',
  connectedAt: '2026-10-03T10:00:00Z',
  lastActivityAt: new Date().toISOString(),
  lastStartedAt: new Date(Date.now() - 12 * 60_000).toISOString(),
  lastStartedPlan: 'Tag A Push',
  paused: false,
  muted: false,
};

describe('RivalDetail (#120)', () => {
  async function setup(options: { missing?: boolean; sheetResult?: unknown } = {}) {
    const contacts = signal<RivalContacts | null>(null);
    const overview = {
      contacts,
      mutes: signal(new Map<string, boolean>()),
      detail: vi.fn(async () => {
        if (options.missing) throw new HttpErrorResponse({ status: 404 });
        return {
          rival: SAM,
          week: { mineWorkouts: 3, mineRecords: 1, theirWorkouts: 2, theirRecords: 0 },
        };
      }),
      loadContacts: vi.fn(async () => ({ value: null, cached: false })),
      cachedHistory: vi.fn(async () => undefined),
      history: vi.fn(async () => ({ value: { entries: [], next: null }, cached: false })),
      mute: vi.fn(() => Promise.resolve()),
      end: vi.fn(() => Promise.resolve()),
      block: vi.fn(() => Promise.resolve()),
      report: vi.fn(() => Promise.resolve()),
    };
    const sheets = { open: vi.fn(() => ({ result: Promise.resolve(options.sheetResult) })) };
    const view = await render(RivalDetail, {
      providers: [
        provideTestTranslations(),
        provideRouter([]),
        {
          provide: ActivatedRoute,
          useValue: {
            paramMap: of(convertToParamMap({ id: 'r1' })),
            snapshot: { paramMap: convertToParamMap({ id: 'r1' }) },
          },
        },
        { provide: RivalOverviewService, useValue: overview },
        { provide: RivalService, useValue: { active: signal(true) } },
        { provide: SheetService, useValue: sheets },
        { provide: RivalReactionService, useValue: { chosen: signal(new Map()) } },
        { provide: SyncService, useValue: { sync: vi.fn(() => Promise.resolve()) } },
        {
          provide: ConnectivityService,
          useValue: { online: signal(true), offline: signal(false) },
        },
      ],
    });
    const navigate = vi.spyOn(view.fixture.debugElement.injector.get(Router), 'navigateByUrl');
    navigate.mockResolvedValue(true);
    return { view, overview, sheets, navigate };
  }

  it('zeigt Kopf, Wochenvergleich und Aktionen', async () => {
    const { view } = await setup();
    expect(await screen.findByRole('heading', { level: 2, name: 'Sam Berger' })).toBeTruthy();
    expect(screen.getByText(/verbunden seit/)).toBeTruthy();
    expect(screen.getByTestId('rival-detail-last').textContent).toContain('Tag A Push');
    expect(screen.getByText('Bestleistungen: du 1, Sam 0')).toBeTruthy();
    expect(screen.getByRole('switch', { name: /Stummschalten/ })).toBeTruthy();
    expect(screen.getByRole('button', { name: 'Verbindung beenden' })).toBeTruthy();
    await expectNoA11yViolations(view.container);
  });

  it('schaltet stumm über die Warteschlange', async () => {
    const { overview } = await setup();
    fireEvent.click(await screen.findByRole('switch', { name: /Stummschalten/ }));
    expect(overview.mute).toHaveBeenCalledWith('r1', true);
  });

  it('beendet nach Rückfrage und geht zur Übersicht', async () => {
    const { overview, navigate } = await setup({ sheetResult: true });
    fireEvent.click(await screen.findByRole('button', { name: 'Verbindung beenden' }));
    await vi.waitFor(() => expect(overview.end).toHaveBeenCalledWith('r1'));
    await vi.waitFor(() => expect(navigate).toHaveBeenCalledWith('/rivals'));
  });

  it('blockiert nicht ohne Bestätigung', async () => {
    const { overview, sheets } = await setup({ sheetResult: false });
    fireEvent.click(await screen.findByRole('button', { name: /Blockieren/ }));
    await vi.waitFor(() => expect(sheets.open).toHaveBeenCalled());
    expect(overview.block).not.toHaveBeenCalled();
  });

  it('meldet mit Anlass und beendet auf Wunsch', async () => {
    const { overview, navigate } = await setup({
      sheetResult: { reason: 'reactions', note: 'nervt', end: true },
    });
    fireEvent.click(await screen.findByRole('button', { name: 'Melden' }));
    await vi.waitFor(() =>
      expect(overview.report).toHaveBeenCalledWith('r1', 'reactions', 'nervt', true),
    );
    await vi.waitFor(() => expect(navigate).toHaveBeenCalledWith('/rivals'));
  });

  it('sagt, wenn keine Verbindung (mehr) besteht', async () => {
    await setup({ missing: true });
    expect(await screen.findByTestId('rival-detail-missing')).toBeTruthy();
    expect(screen.getByRole('link', { name: 'Zur Übersicht' })).toBeTruthy();
  });
});
