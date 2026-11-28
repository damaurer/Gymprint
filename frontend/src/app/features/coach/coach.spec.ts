import { computed, signal } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { fireEvent, render, screen, within } from '@testing-library/angular';

import {
  CoachService,
  type CoachMessage,
  type CoachNotice,
  type LiveRun,
} from '../../core/coach/coach.service';
import { ConnectivityService } from '../../core/offline/connectivity.service';
import { SettingsService } from '../../core/settings/settings.service';
import { ConfirmService } from '../../shared/ui/confirm/confirm';
import { expectNoA11yViolations } from '../../../testing/a11y';
import { provideTestTranslations } from '../../../testing/translations';
import { Coach } from './coach';

function fakeCoach(messages: CoachMessage[] = []) {
  const state = {
    messages: signal(messages),
    run: signal<LiveRun | null>(null),
    notice: signal<CoachNotice | null>(null),
    active: signal(false),
    status: signal<'ready' | 'writing' | 'queued'>('ready'),
    canSend: signal(true),
  };
  const coach = {
    ...state,
    loaded: computed(() => true),
    send: vi.fn(async () => true),
    cancel: vi.fn(async () => undefined),
    retry: vi.fn(async () => true),
    clear: vi.fn(async () => true),
    dismissNotice: vi.fn(),
    attachView: vi.fn(() => () => undefined),
  };
  return coach;
}

async function setup(messages: CoachMessage[] = [], options: { aiEnabled?: boolean } = {}) {
  const coach = fakeCoach(messages);
  const aiEnabled = signal(options.aiEnabled ?? true);
  const view = await render(Coach, {
    providers: [
      provideRouter([]),
      provideTestTranslations(),
      { provide: CoachService, useValue: coach },
      { provide: SettingsService, useValue: { aiEnabled } },
    ],
  });
  return { ...view, coach, aiEnabled };
}

const QUESTION: CoachMessage = {
  id: 'u1',
  role: 'user',
  content: 'Ich habe heute nur 30 Minuten.',
  sentAt: '2026-11-27T08:00:00Z',
  status: 'done',
  errorKey: null,
  actions: [],
};

const ANSWER: CoachMessage = {
  id: 'a1',
  role: 'assistant',
  content:
    'Dann nimm diese Übungen:\n\n| Übung | Sätze |\n| --- | --- |\n| Klimmzüge | 3 × max. |\n\n<script>alert(1)</script>',
  sentAt: '2026-11-27T08:00:00.001Z',
  status: 'done',
  errorKey: null,
  actions: [
    { name: 'generate_workout_plan', label: null, state: 'success', planId: 'p-1' },
    { name: 'get_statistics', label: null, state: 'error', planId: null },
  ],
};

describe('Coach', () => {
  it('shows the welcome with four quick actions that each send a request (KiTrainerLeer)', async () => {
    const { container, coach } = await setup();
    expect(screen.getByRole('heading', { name: 'Woran arbeiten wir heute?' })).toBeTruthy();
    expect(screen.getByTestId('coach-status').textContent?.trim()).toBe('Bereit');
    const tiles = within(screen.getByRole('list')).getAllByRole('button');
    expect(tiles.map((tile) => tile.querySelector('.tile-title')?.textContent)).toEqual([
      'Plan analysieren',
      'Trainingstipp',
      'Regeneration',
      'Neuer Plan',
    ]);
    fireEvent.click(tiles[3]);
    expect(coach.send).toHaveBeenCalledWith(
      'Erstelle mir einen neuen Trainingsplan, passend zu meinem Ziel und den Geräten in meinem Gym.',
    );
    await expectNoA11yViolations(container);
  });

  it('renders answers as safe markdown with chips; the plan chip opens the plan (KiTrainer)', async () => {
    const { container } = await setup([QUESTION, ANSWER]);
    expect(screen.getByText('Ich habe heute nur 30 Minuten.')).toBeTruthy();
    expect(screen.getByRole('table')).toBeTruthy();
    expect(screen.getByRole('cell', { name: '3 × max.' })).toBeTruthy();
    expect(container.querySelector('script')).toBeNull();
    expect(screen.getByText('<script>alert(1)</script>')).toBeTruthy();

    const plan = screen.getByRole('link', { name: /Trainingsplan erstellt/ });
    expect(plan.getAttribute('href')).toBe('/plans/p-1');
    // Fehler nie nur über Farbe: Text „fehlgeschlagen“
    expect(screen.getByText(/Statistik gelesen\s+· fehlgeschlagen/)).toBeTruthy();
    await expectNoA11yViolations(container);
  });

  it('sends with Enter, keeps Shift+Enter as a new line and keeps the focus', async () => {
    const { coach } = await setup([QUESTION, ANSWER]);
    const field = screen.getByRole('textbox', {
      name: 'Nachricht an den Trainer',
    }) as HTMLTextAreaElement;
    field.focus();
    fireEvent.input(field, { target: { value: 'Erste Zeile' } });
    const shifted = fireEvent.keyDown(field, { key: 'Enter', shiftKey: true });
    expect(shifted).toBe(true);
    expect(coach.send).not.toHaveBeenCalled();
    fireEvent.input(field, { target: { value: 'Erste Zeile\nzweite' } });
    const sent = fireEvent.keyDown(field, { key: 'Enter' });
    expect(sent).toBe(false);
    await new Promise((resolve) => setTimeout(resolve, 0));
    expect(coach.send).toHaveBeenCalledWith('Erste Zeile\nzweite');
    expect(field.value).toBe('');
    expect(document.activeElement).toBe(field);
  });

  it('shows the queue position and turns Send into Stop while a run is active', async () => {
    const { coach, fixture } = await setup([QUESTION]);
    coach.active.set(true);
    coach.status.set('queued');
    coach.run.set({
      runId: 'r1',
      conversationId: 'c1',
      userMessageId: 'u1',
      assistantMessageId: 'a1',
      userText: null,
      sentAt: QUESTION.sentAt,
      content: '',
      actions: [],
      phase: 'queued',
      position: 2,
      errorKey: null,
    });
    fixture.detectChanges();
    expect(screen.getByTestId('coach-status').textContent?.trim()).toBe('Wartet, Position 2');
    fireEvent.click(screen.getByRole('button', { name: 'Stopp' }));
    expect(coach.cancel).toHaveBeenCalled();
  });

  it('offers to send again after a provider error', async () => {
    const failed: CoachMessage = { ...ANSWER, status: 'error', errorKey: 'timeout', actions: [] };
    const { coach, container } = await setup([QUESTION, failed]);
    expect(
      screen.getByText('Die Antwort hat zu lange gedauert und wurde abgebrochen.'),
    ).toBeTruthy();
    fireEvent.click(screen.getByRole('button', { name: 'Erneut senden' }));
    expect(coach.retry).toHaveBeenCalledWith('a1');
    await expectNoA11yViolations(container);
  });

  it('names a stopped answer instead of a provider error', async () => {
    const stopped: CoachMessage = {
      ...ANSWER,
      content: '',
      status: 'error',
      errorKey: 'cancelled',
      actions: [],
    };
    await setup([QUESTION, stopped]);
    expect(screen.getByText('Du hast die Antwort angehalten.')).toBeTruthy();
    expect(screen.queryByText(/konnte nicht antworten/)).toBeNull();
  });

  it('names the release time when the daily quota is used up', async () => {
    const { coach, fixture } = await setup([QUESTION, ANSWER]);
    coach.notice.set({ kind: 'quota', resetAt: '2026-11-28T00:00:00+01:00' });
    coach.canSend.set(false);
    fixture.detectChanges();
    const alert = screen.getByRole('alert');
    expect(alert.textContent).toContain(
      'Dein Tageskontingent für den KI-Trainer ist aufgebraucht.',
    );
    // Zeitpunkt in der Zeitzone des Geräts
    expect(alert.textContent).toMatch(/Wieder verfügbar ab \d{1,2}\. \w+\.?, \d{2}:\d{2}\./);
  });

  it('keeps the history readable offline and replaces the input (KiTrainerOffline)', async () => {
    const { container, fixture } = await setup([QUESTION, ANSWER]);
    TestBed.inject(ConnectivityService).markUnreachable();
    fixture.detectChanges();
    expect(await screen.findByRole('heading', { name: 'Keine Verbindung' })).toBeTruthy();
    expect(screen.queryByRole('textbox')).toBeNull();
    expect(screen.getByText('Ich habe heute nur 30 Minuten.')).toBeTruthy();
    expect(screen.getByTestId('coach-status').textContent?.trim()).toBe('Offline');
    await expectNoA11yViolations(container);
  });

  it('leads to the settings when the coach is switched off', async () => {
    await setup([], { aiEnabled: false });
    expect(screen.getByRole('heading', { name: 'Der KI-Trainer ist ausgeschaltet' })).toBeTruthy();
    expect(
      screen.getByRole('link', { name: 'In den Einstellungen aktivieren' }).getAttribute('href'),
    ).toBe('/settings');
    expect(screen.queryByRole('textbox')).toBeNull();
  });

  it('clears the chat after confirming in the sheet', async () => {
    const { coach } = await setup([QUESTION, ANSWER]);
    const confirm = vi.spyOn(TestBed.inject(ConfirmService), 'confirm').mockResolvedValue(true);
    fireEvent.click(screen.getByRole('button', { name: 'Chat-Menü' }));
    fireEvent.click(await screen.findByRole('menuitem', { name: 'Chat leeren' }));
    await new Promise((resolve) => setTimeout(resolve, 0));
    expect(confirm).toHaveBeenCalledWith(
      expect.objectContaining({ title: 'Chat leeren?', danger: true }),
    );
    expect(coach.clear).toHaveBeenCalled();
  });
});
