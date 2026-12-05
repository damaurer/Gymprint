import { HttpErrorResponse } from '@angular/common/http';
import { signal } from '@angular/core';
import { fireEvent, render, screen } from '@testing-library/angular';

import { ConnectivityService } from '../../core/offline/connectivity.service';
import { RivalReactionService } from '../../core/rivals/rival-reaction.service';
import type { RivalReactionOptions } from '../../core/rivals/rival-reactions';
import { RivalService } from '../../core/rivals/rival.service';
import { ToastService } from '../../shared/ui/toast/toast.service';
import { expectNoA11yViolations } from '../../../testing/a11y';
import { provideTestTranslations } from '../../../testing/translations';
import { RivalReactionSheet } from './reaction-sheet';
import { SHEET_DATA, SheetRef } from '../../shared/ui/sheet/sheet-ref';

describe('RivalReactionSheet', () => {
  const OPTIONS: RivalReactionOptions = {
    eventId: 'e1',
    recipient: 'Sam',
    kind: 'record',
    event: 'Neue Bestleistung: Bankdrücken, 85,0 kg × 5',
    occurredAt: new Date().toISOString(),
    options: [
      { templateId: 't1', emoji: '👏', text: 'Respekt!' },
      { templateId: 't2', emoji: '😤', text: 'Das hole ich mir zurück!' },
      { templateId: 't4', emoji: '👑', text: 'Starker Auftritt, Königin!' },
    ],
    chosen: null,
  };

  async function setup(
    options: {
      online?: boolean;
      active?: boolean;
      chosen?: string | null;
      local?: Map<string, string>;
      load?: () => Promise<RivalReactionOptions>;
      previous?: string | null;
    } = {},
  ) {
    const close = vi.fn();
    const reactions = {
      chosen: signal(options.local ?? new Map<string, string>()),
      options: vi.fn(
        options.load ?? (() => Promise.resolve({ ...OPTIONS, chosen: options.chosen ?? null })),
      ),
      react: vi.fn(() => Promise.resolve(options.previous ?? null)),
      withdraw: vi.fn(() => Promise.resolve()),
      restore: vi.fn(() => Promise.resolve()),
    };
    const toasts = { show: vi.fn() };
    const online = options.online ?? true;
    const view = await render(RivalReactionSheet, {
      providers: [
        provideTestTranslations(),
        { provide: SheetRef, useValue: { close } },
        { provide: SHEET_DATA, useValue: { eventId: 'e1' } },
        { provide: RivalReactionService, useValue: reactions },
        { provide: RivalService, useValue: { active: signal(options.active ?? true) } },
        { provide: ToastService, useValue: toasts },
        {
          provide: ConnectivityService,
          useValue: { online: signal(online), offline: signal(!online) },
        },
      ],
    });
    return { view, close, reactions, toasts };
  }

  it('zeigt die Mitteilung und genau die Texte, die bei Sam ankommen', async () => {
    const { view, reactions } = await setup();
    expect(await screen.findByText('Respekt!')).toBeTruthy();
    expect(screen.getByText('Starker Auftritt, Königin!')).toBeTruthy();
    expect(screen.getByText(/Neue Bestleistung: Bankdrücken/)).toBeTruthy();
    expect(screen.getByText('Deine Reaktion · so kommt sie bei Sam an')).toBeTruthy();
    expect(reactions.options).toHaveBeenCalledWith('e1', 'de');
    await expectNoA11yViolations(view.container);
  });

  it('sendet mit einem Tippen, schließt und bietet Rückgängig', async () => {
    const { close, reactions, toasts } = await setup();
    fireEvent.click(await screen.findByRole('button', { name: /Respekt!/ }));
    await vi.waitFor(() => expect(close).toHaveBeenCalled());
    expect(reactions.react).toHaveBeenCalledWith('e1', 't1');
    const [message, toast] = toasts.show.mock.calls[0]! as unknown as [
      string,
      { actionLabel: string; action: () => void },
    ];
    expect(message).toBe('Gesendet');
    expect(toast.actionLabel).toBe('Rückgängig');
    toast.action();
    expect(reactions.restore).toHaveBeenCalledWith('e1', null);
  });

  it('sagt offline, dass die Reaktion später gesendet wird', async () => {
    const { toasts } = await setup({ online: false });
    fireEvent.click(await screen.findByRole('button', { name: /Respekt!/ }));
    await vi.waitFor(() =>
      expect(toasts.show).toHaveBeenCalledWith('Wird gesendet, sobald du online bist'),
    );
  });

  it('markiert die gewählte Reaktion und nimmt sie zurück', async () => {
    const { close, reactions, toasts } = await setup({ chosen: 't2' });
    const chosen = await screen.findByRole('button', { name: /Das hole ich mir zurück!/ });
    expect(chosen.getAttribute('aria-pressed')).toBe('true');
    expect(screen.getByRole('button', { name: /Respekt!/ }).getAttribute('aria-pressed')).toBe(
      'false',
    );
    fireEvent.click(screen.getByRole('button', { name: 'Zurücknehmen' }));
    await vi.waitFor(() => expect(close).toHaveBeenCalled());
    expect(reactions.withdraw).toHaveBeenCalledWith('e1');
    expect(toasts.show).toHaveBeenCalledWith('Reaktion zurückgenommen');
  });

  it('zeigt die lokal (offline) gewählte Reaktion vor dem Stand des Servers', async () => {
    await setup({ chosen: 't2', local: new Map([['e1', 't4']]) });
    const local = await screen.findByRole('button', { name: /Königin!/ });
    expect(local.getAttribute('aria-pressed')).toBe('true');
  });

  it('sendet nichts erneut und zeigt keinen Toast bei derselben Reaktion', async () => {
    const { toasts, close } = await setup({ chosen: 't1', previous: 't1' });
    fireEvent.click(await screen.findByRole('button', { name: /Respekt!/ }));
    await vi.waitFor(() => expect(close).toHaveBeenCalled());
    expect(toasts.show).not.toHaveBeenCalled();
  });

  it('sperrt die Auswahl, solange der Modus pausiert ist', async () => {
    await setup({ active: false });
    expect(await screen.findByText(/pausiert/)).toBeTruthy();
    expect(screen.getByRole('button', { name: /Respekt!/ })).toHaveProperty('disabled', true);
  });

  it('erklärt, wenn die Mitteilung nicht mehr erreichbar ist oder das Netz fehlt', async () => {
    await setup({
      load: () => Promise.reject(new HttpErrorResponse({ status: 404 })),
    });
    expect(
      await screen.findByText('Auf diese Mitteilung kannst du nicht mehr reagieren.'),
    ).toBeTruthy();
  });

  it('sagt offline, dass die Auswahl später lädt', async () => {
    await setup({ online: false, load: () => Promise.reject(new Error('offline')) });
    expect(await screen.findByText(/sobald du wieder online bist/)).toBeTruthy();
  });
});
