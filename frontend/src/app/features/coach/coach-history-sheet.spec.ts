import { signal } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { fireEvent, render, screen, within } from '@testing-library/angular';

import { CoachService, type CoachConversation } from '../../core/coach/coach.service';
import { ConnectivityService } from '../../core/offline/connectivity.service';
import { ConfirmService } from '../../shared/ui/confirm/confirm';
import { SheetRef } from '../../shared/ui/sheet/sheet-ref';
import { expectNoA11yViolations } from '../../../testing/a11y';
import { provideTestTranslations } from '../../../testing/translations';
import { CoachHistorySheet } from './coach-history-sheet';

const HISTORY: CoachConversation[] = [
  {
    id: 'c2',
    title: 'Wie trainiere ich Beine?',
    lastActivityAt: new Date().toISOString(),
    messageCount: 4,
  },
  { id: 'c1', title: null, lastActivityAt: '2026-11-20T08:00:00Z', messageCount: 2 },
];

async function open({ history = HISTORY, online = true } = {}) {
  const close = vi.fn();
  const coach = {
    history: signal(history),
    conversationId: signal('c2'),
    openConversation: vi.fn(),
    newConversation: vi.fn(),
    deleteConversation: vi.fn(async () => true),
    clear: vi.fn(async () => true),
  };
  const { container } = await render(CoachHistorySheet, {
    providers: [
      provideTestTranslations(),
      { provide: CoachService, useValue: coach },
      {
        provide: ConnectivityService,
        useValue: { online: signal(online), offline: signal(!online) },
      },
      { provide: SheetRef, useValue: { close } },
    ],
  });
  const confirm = vi.spyOn(TestBed.inject(ConfirmService), 'confirm').mockResolvedValue(true);
  return { container, close, coach, confirm };
}

describe('CoachHistorySheet', () => {
  it('lists earlier chats and opens one', async () => {
    const { container, close, coach } = await open();
    const list = screen.getByTestId('coach-history');
    const entries = within(list).getAllByRole('listitem');
    expect(entries).toHaveLength(2);
    expect(entries[0].textContent).toContain('Wie trainiere ich Beine?');
    expect(entries[0].textContent).toContain('4 Nachrichten');
    expect(entries[1].textContent).toContain('Chat ohne Titel');
    expect(within(entries[0]).getAllByRole('button')[0].getAttribute('aria-current')).toBe('true');
    await expectNoA11yViolations(container);

    fireEvent.click(within(entries[1]).getAllByRole('button')[0]);
    expect(coach.openConversation).toHaveBeenCalledWith('c1');
    expect(close).toHaveBeenCalledWith(true);
  });

  it('starts a new chat', async () => {
    const { close, coach } = await open();
    fireEvent.click(screen.getByRole('button', { name: 'Neuer Chat' }));
    expect(coach.newConversation).toHaveBeenCalled();
    expect(close).toHaveBeenCalledWith(true);
  });

  it('deletes one chat after confirming', async () => {
    const { coach, confirm, close } = await open();
    fireEvent.click(screen.getByRole('button', { name: '„Wie trainiere ich Beine?“ löschen' }));
    await new Promise((resolve) => setTimeout(resolve, 0));
    expect(confirm).toHaveBeenCalledWith(
      expect.objectContaining({ title: 'Chat löschen?', danger: true }),
    );
    expect(coach.deleteConversation).toHaveBeenCalledWith('c2');
    expect(close).not.toHaveBeenCalled();
  });

  it('deletes the whole history after confirming', async () => {
    const { coach, confirm, close } = await open();
    fireEvent.click(screen.getByRole('button', { name: 'Gesamten Verlauf löschen' }));
    await new Promise((resolve) => setTimeout(resolve, 0));
    expect(confirm).toHaveBeenCalledWith(
      expect.objectContaining({ title: 'Gesamten Verlauf löschen?', danger: true }),
    );
    expect(coach.clear).toHaveBeenCalled();
    expect(close).toHaveBeenCalledWith(true);
  });

  it('reads offline but deletes only online', async () => {
    await open({ online: false });
    expect(
      (
        screen.getByRole('button', {
          name: '„Wie trainiere ich Beine?“ löschen',
        }) as HTMLButtonElement
      ).disabled,
    ).toBe(true);
    expect(
      (screen.getByRole('button', { name: 'Gesamten Verlauf löschen' }) as HTMLButtonElement)
        .disabled,
    ).toBe(true);
    expect(screen.getByText(/Ohne Verbindung kannst du frühere Chats lesen/)).toBeTruthy();
  });

  it('says when there are no earlier chats', async () => {
    await open({ history: [] });
    expect(screen.getByTestId('coach-history-empty')).toBeTruthy();
    expect(screen.queryByRole('button', { name: 'Gesamten Verlauf löschen' })).toBeNull();
  });
});
