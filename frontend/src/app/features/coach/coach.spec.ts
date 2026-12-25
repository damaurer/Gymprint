import { computed, signal } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { fireEvent, render, screen, within } from '@testing-library/angular';

import {
  CoachService,
  type CoachConversation,
  type CoachMessage,
  type CoachNotice,
  type LiveRun,
} from '../../core/coach/coach.service';
import { CoachDebugService, type CoachDebug } from '../../core/coach/coach-debug.service';
import type { ExerciseProposalRecord } from '../../core/coach/exercise-proposal';
import { ExerciseProposalService } from '../../core/coach/exercise-proposal.service';
import { ConnectivityService } from '../../core/offline/connectivity.service';
import { SettingsService } from '../../core/settings/settings.service';
import { ConfirmService } from '../../shared/ui/confirm/confirm';
import { expectNoA11yViolations } from '../../../testing/a11y';
import { provideTestTranslations } from '../../../testing/translations';
import { fakeVoice } from '../../../testing/voice';
import { ShellStateService } from '../../layout/shell-state.service';
import { Coach } from './coach';

function fakeCoach(messages: CoachMessage[] = []) {
  const state = {
    messages: signal(messages),
    run: signal<LiveRun | null>(null),
    notice: signal<CoachNotice | null>(null),
    active: signal(false),
    status: signal<'ready' | 'writing' | 'queued'>('ready'),
    canSend: signal(true),
    history: signal<CoachConversation[]>([]),
    conversationId: signal('c1'),
  };
  const coach = {
    ...state,
    loaded: computed(() => true),
    send: vi.fn(async () => true),
    cancel: vi.fn(async () => undefined),
    retry: vi.fn(async () => true),
    clear: vi.fn(async () => true),
    newConversation: vi.fn(),
    openConversation: vi.fn(),
    deleteConversation: vi.fn(async () => true),
    dismissNotice: vi.fn(),
    attachView: vi.fn(() => () => undefined),
  };
  return coach;
}

async function setup(
  messages: CoachMessage[] = [],
  options: {
    aiEnabled?: boolean;
    proposals?: ExerciseProposalRecord[];
    debug?: { available: boolean; data?: CoachDebug | null };
  } = {},
) {
  // Spracheingabe (#114) mit simuliertem Transkriber; die Erklärung zum Mikrofon ist schon gesehen
  localStorage.setItem('gp.device', JSON.stringify({ micExplained: true }));
  const voice = fakeVoice();
  const coach = fakeCoach(messages);
  const aiEnabled = signal(options.aiEnabled ?? true);
  const byMessage = new Map<string, ExerciseProposalRecord[]>();
  for (const proposal of options.proposals ?? [])
    byMessage.set(proposal.messageId, [...(byMessage.get(proposal.messageId) ?? []), proposal]);
  const proposals = {
    byMessage: signal(byMessage),
    busy: signal(new Set<string>()),
    accept: vi.fn(async () => ({ exerciseId: 'x1', created: true })),
    discard: vi.fn(async () => true),
  };
  // Debug-Ansicht (#103): nur bei Rolle und Freigabe verfügbar
  const shown = signal(false);
  const debug = {
    available: signal(options.debug?.available ?? false),
    shown: computed(() => (options.debug?.available ?? false) && shown()),
    toggle: vi.fn(() => shown.update((value) => !value)),
    load: vi.fn(async () => options.debug?.data ?? null),
  };
  const view = await render(Coach, {
    providers: [
      provideRouter([]),
      provideTestTranslations(),
      { provide: CoachService, useValue: coach },
      { provide: SettingsService, useValue: { aiEnabled } },
      { provide: ExerciseProposalService, useValue: proposals },
      { provide: CoachDebugService, useValue: debug },
      ...voice.providers,
    ],
  });
  return { ...view, coach, aiEnabled, proposals, debug, voice };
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
  it('shows the welcome with four quick actions that each send a request and the plan photo (KiTrainerLeer)', async () => {
    const { container, coach } = await setup();
    expect(screen.getByRole('heading', { name: 'Woran arbeiten wir heute?' })).toBeTruthy();
    expect(screen.getByTestId('coach-status').textContent?.trim()).toBe('Bereit');
    const tiles = within(screen.getByRole('list')).getAllByRole('button');
    expect(tiles.map((tile) => tile.querySelector('.tile-title')?.textContent)).toEqual([
      'Plan analysieren',
      'Trainingstipp',
      'Regeneration',
      'Neuer Plan',
      'Gerät erklären lassen',
      'Plan vom Foto',
    ]);
    // Gerät (ADR 0123) und Plan vom Foto (ADR 0122) senden keine Nachricht; im Eingabefeld führt „Foto senden“ zu
    // beiden Wegen
    expect(screen.getByRole('button', { name: 'Foto senden' })).toBeTruthy();
    fireEvent.click(tiles[3]);
    expect(coach.send).toHaveBeenCalledWith(
      'Erstelle mir einen neuen Trainingsplan, passend zu meinem Ziel und den Geräten in meinem Gym.',
    );
    await expectNoA11yViolations(container);
  });

  it('puts a device photo into the chat as its own card instead of sending a message (ADR 0123)', async () => {
    URL.createObjectURL = vi.fn().mockReturnValue('blob:preview');
    URL.revokeObjectURL = vi.fn();
    const { container, coach } = await setup();
    const input = container.querySelector<HTMLInputElement>('[data-testid="coach-device-file"]')!;
    const file = new File([new Uint8Array([0xff, 0xd8])], 'geraet.jpg', { type: 'image/jpeg' });
    Object.defineProperty(input, 'files', { value: [file], configurable: true });
    fireEvent.change(input);
    expect(await screen.findByTestId('equipment-chat-answer')).toBeTruthy();
    expect(screen.queryByTestId('coach-empty')).toBeNull();
    expect(coach.send).not.toHaveBeenCalled();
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

  it('links to billing when the coach is locked for payment (#255)', async () => {
    const { coach, fixture } = await setup([QUESTION, ANSWER]);
    coach.notice.set({ kind: 'unavailable', reason: 'payment_overdue' });
    fixture.detectChanges();
    expect(screen.getByRole('alert').textContent).toContain(
      'Eine Rechnung für den KI-Trainer ist offen.',
    );
    const link = screen.getByRole('link', { name: 'Zur Abrechnung' });
    expect(link.getAttribute('href')).toBe('/settings/ai-usage');

    coach.notice.set({ kind: 'unavailable', reason: 'disabled' });
    fixture.detectChanges();
    expect(screen.getByRole('alert').textContent).toContain('steht gerade nicht zur Verfügung');
    expect(screen.queryByRole('link', { name: 'Zur Abrechnung' })).toBeNull();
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

  it('deletes the open chat after confirming', async () => {
    const { coach } = await setup([QUESTION, ANSWER]);
    const confirm = vi.spyOn(TestBed.inject(ConfirmService), 'confirm').mockResolvedValue(true);
    fireEvent.click(screen.getByRole('button', { name: 'Chat-Menü' }));
    fireEvent.click(await screen.findByRole('menuitem', { name: 'Diesen Chat löschen' }));
    await new Promise((resolve) => setTimeout(resolve, 0));
    expect(confirm).toHaveBeenCalledWith(
      expect.objectContaining({ title: 'Chat löschen?', danger: true }),
    );
    expect(coach.deleteConversation).toHaveBeenCalledWith('c1');
  });

  it('starts a new chat and offers the history (ADR 0124)', async () => {
    const { coach } = await setup([QUESTION, ANSWER]);
    expect(screen.getByRole('button', { name: 'Chat-Verlauf' })).toBeTruthy();
    fireEvent.click(screen.getByRole('button', { name: 'Neuer Chat' }));
    expect(coach.newConversation).toHaveBeenCalled();
  });

  it('drops the device photos of the old chat when a new one starts (ADR 0123, 0124)', async () => {
    const { coach, fixture } = await setup();
    const input = screen.getByTestId('coach-device-file');
    fireEvent.change(input, {
      target: { files: [new File(['x'], 'geraet.jpg', { type: 'image/jpeg' })] },
    });
    fixture.detectChanges();
    expect(document.querySelectorAll('gp-equipment-photo-answer')).toHaveLength(1);
    fireEvent.click(screen.getByRole('button', { name: 'Neuer Chat' }));
    fixture.detectChanges();
    expect(coach.newConversation).toHaveBeenCalled();
    expect(document.querySelectorAll('gp-equipment-photo-answer')).toHaveLength(0);
  });

  it('shows the history button on an empty chat only when there are earlier chats', async () => {
    const { coach, fixture } = await setup();
    expect(screen.queryByRole('button', { name: 'Chat-Verlauf' })).toBeNull();
    expect(screen.queryByRole('button', { name: 'Neuer Chat' })).toBeNull();
    coach.history.set([
      { id: 'c0', title: 'Rücken', lastActivityAt: '2026-11-26T08:00:00Z', messageCount: 2 },
    ]);
    fixture.detectChanges();
    expect(screen.getByRole('button', { name: 'Chat-Verlauf' })).toBeTruthy();
  });

  describe('exercise proposals (#102)', () => {
    const WEB_ANSWER: CoachMessage = {
      ...ANSWER,
      id: 'a2',
      content: 'Ich habe den Jefferson Curl gefunden.',
      actions: [
        { name: 'get_exercise_library', label: null, state: 'success', planId: null },
        {
          name: 'search_exercise_web',
          label: null,
          state: 'success',
          planId: null,
          outcome: 'proposed',
        },
      ],
    };
    const PROPOSAL: ExerciseProposalRecord = {
      id: 'p1',
      messageId: 'a2',
      status: 'open',
      createdAt: '2026-11-27T08:00:00Z',
      expiresAt: '2026-12-04T08:00:00Z',
      exerciseId: null,
      exercise: {
        nameDe: 'Jefferson Curl',
        nameEn: 'Jefferson Curl',
        descriptionDe: 'Wirbel für Wirbel abrollen. Langsam wieder aufrichten.',
        muscleGroups: ['hamstrings', 'lower_back'],
        equipment: 'dumbbell',
      },
      sourceLinks: ['https://www.muskelguide.example.de/a', 'https://strength.example.com/b'],
    };

    it('names the outcome in the chip and shows the preview card under the answer', async () => {
      const { container, proposals } = await setup([QUESTION, WEB_ANSWER], {
        proposals: [PROPOSAL],
      });
      expect(screen.getByText(/Übung vorgeschlagen/)).toBeTruthy();
      const card = screen.getByRole('article', { name: 'Jefferson Curl' });
      expect(within(card).getByText('Vorschlag des Trainers')).toBeTruthy();
      expect(within(card).getByText('Oberschenkel hinten · unterer Rücken')).toBeTruthy();
      expect(within(card).getByText('Wirbel für Wirbel abrollen.')).toBeTruthy();
      expect(within(card).getByText('2 Quellen')).toBeTruthy();
      fireEvent.click(within(card).getByRole('button', { name: 'Übernehmen' }));
      expect(proposals.accept).toHaveBeenCalledWith('p1');
      fireEvent.click(within(card).getByRole('button', { name: 'Verwerfen' }));
      expect(proposals.discard).toHaveBeenCalledWith('p1');
      await expectNoA11yViolations(container);
    });

    it('can be viewed offline, but deciding needs a connection (Klärung #23 Punkt 5)', async () => {
      const { fixture } = await setup([QUESTION, WEB_ANSWER], { proposals: [PROPOSAL] });
      TestBed.inject(ConnectivityService).markUnreachable();
      fixture.detectChanges();
      const card = screen.getByRole('article', { name: 'Jefferson Curl' });
      const accept = within(card).getByRole('button', { name: 'Übernehmen' }) as HTMLButtonElement;
      expect(accept.disabled).toBe(true);
      expect(
        (within(card).getByRole('button', { name: 'Verwerfen' }) as HTMLButtonElement).disabled,
      ).toBe(true);
      expect(
        within(card).getByText('Übernehmen und Verwerfen gehen nur mit Verbindung.'),
      ).toBeTruthy();
    });

    it('shows the decision and links to the accepted exercise', async () => {
      await setup([QUESTION, WEB_ANSWER], {
        proposals: [{ ...PROPOSAL, status: 'accepted', exerciseId: 'x1' }],
      });
      const card = screen.getByRole('article', { name: 'Jefferson Curl' });
      expect(within(card).queryByRole('button', { name: 'Übernehmen' })).toBeNull();
      expect(within(card).getByRole('link', { name: 'Übung ansehen' }).getAttribute('href')).toBe(
        '/exercises/x1',
      );
    });

    it('keeps the plain tool name without an outcome', async () => {
      await setup([
        QUESTION,
        { ...WEB_ANSWER, actions: [{ ...WEB_ANSWER.actions[1], outcome: null }] },
      ]);
      expect(screen.getByText(/Übung im Web gesucht/)).toBeTruthy();
    });
  });

  describe('Debug-Ansicht (#103)', () => {
    const DEBUG: CoachDebug = {
      format: 2,
      promptVersion: 7,
      toolMode: 'native',
      stop: 'done',
      ending: null,
      iterations: 1,
      promptTokens: 120,
      completionTokens: 30,
      trace: [
        { iteration: 1, kind: 'request', label: 'Anonymized request', content: 'Hallo [Name]' },
        {
          iteration: 1,
          kind: 'completion',
          label: 'Raw completion 1',
          content: 'Mach Kniebeugen.',
          mode: 'native',
          promptTokens: 120,
          completionTokens: 30,
          durationMs: 420,
        },
      ],
    };

    it('offers no debug menu item without role or release', async () => {
      await setup([QUESTION, ANSWER]);
      fireEvent.click(screen.getByRole('button', { name: 'Chat-Menü' }));
      expect(await screen.findByRole('menuitem', { name: 'Diesen Chat löschen' })).toBeTruthy();
      expect(screen.queryByRole('menuitem', { name: 'Debug anzeigen' })).toBeNull();
      expect(screen.queryByTestId('coach-debug')).toBeNull();
    });

    it('shows the anonymized iterations under each answer for administrators', async () => {
      const { container, debug, fixture } = await setup([QUESTION, ANSWER], {
        debug: { available: true, data: DEBUG },
      });
      expect(screen.queryByTestId('coach-debug')).toBeNull();
      fireEvent.click(screen.getByRole('button', { name: 'Chat-Menü' }));
      fireEvent.click(await screen.findByRole('menuitem', { name: 'Debug anzeigen' }));
      fixture.detectChanges();
      // nur unter der Antwort, nicht unter der Frage
      const section = await screen.findByTestId('coach-debug');
      expect(screen.getAllByTestId('coach-debug')).toHaveLength(1);
      const details = section as HTMLDetailsElement;
      details.open = true;
      fireEvent(details, new Event('toggle'));
      expect(await screen.findByText('Hallo [Name]')).toBeTruthy();
      expect(debug.load).toHaveBeenCalledWith('a1');
      expect(screen.getByText('Mach Kniebeugen.')).toBeTruthy();
      expect(screen.getByRole('heading', { level: 3, name: 'Iteration 1' })).toBeTruthy();
      expect(
        screen.getByText(/Prompt-Version 7 · Modus native · Ende: done · 120 \+ 30 Tokens/),
      ).toBeTruthy();
      expect(screen.getByText(/· native · 120 \+ 30 Tokens · 420 ms/)).toBeTruthy();
      expect(screen.getByRole('button', { name: 'Kopieren' })).toBeTruthy();
      await expectNoA11yViolations(container);
    });

    it('says so when an answer has no debug data', async () => {
      await setup([QUESTION, ANSWER], { debug: { available: true, data: null } });
      fireEvent.click(screen.getByRole('button', { name: 'Chat-Menü' }));
      fireEvent.click(await screen.findByRole('menuitem', { name: 'Debug anzeigen' }));
      const details = (await screen.findByTestId('coach-debug')) as HTMLDetailsElement;
      details.open = true;
      fireEvent(details, new Event('toggle'));
      expect(await screen.findByText('Für diese Antwort gibt es keine Debug-Daten.')).toBeTruthy();
    });
  });

  describe('Spracheingabe (#114)', () => {
    afterEach(() => localStorage.removeItem('gp.device'));

    it('puts the recognised text into the field and sends it only on submit', async () => {
      const { container, coach, voice, fixture } = await setup();
      const mic = screen.getByRole('button', { name: 'Spracheingabe starten' });
      fireEvent.click(mic);
      await fixture.whenStable();
      const stop = await screen.findByRole('button', { name: 'Aufnahme beenden' });
      expect(stop.getAttribute('aria-pressed')).toBe('true');
      expect(screen.getByTestId('voice-input-status').textContent).toContain('Hört zu · 0:00');
      await expectNoA11yViolations(container);

      fireEvent.click(stop);
      await fixture.whenStable();
      expect(screen.getByTestId('voice-input-status').textContent).toContain('umgewandelt');
      voice.recognition.say('Wie viele Sätze für Kniebeugen?');
      await fixture.whenStable();
      const field = screen.getByRole('textbox', { name: 'Nachricht an den Trainer' });
      expect((field as HTMLTextAreaElement).value).toBe('Wie viele Sätze für Kniebeugen?');
      // Nie automatisch gesendet (FA-AI-12), Ton ist verworfen (NFA-13)
      expect(coach.send).not.toHaveBeenCalled();
      expect(voice.recognition.buffered).toBe(false);

      // Tippen und Sprechen abwechseln: weiterer Text wird angehängt
      fireEvent.click(screen.getByRole('button', { name: 'Spracheingabe starten' }));
      await fixture.whenStable();
      fireEvent.click(await screen.findByRole('button', { name: 'Aufnahme beenden' }));
      voice.recognition.say('Und wie lange Pause?');
      await fixture.whenStable();
      expect((field as HTMLTextAreaElement).value).toBe(
        'Wie viele Sätze für Kniebeugen? Und wie lange Pause?',
      );

      fireEvent.click(screen.getByRole('button', { name: 'Senden' }));
      await fixture.whenStable();
      expect(coach.send).toHaveBeenCalledWith(
        'Wie viele Sätze für Kniebeugen? Und wie lange Pause?',
      );
    });

    it('starts and stops the recording with M and Ctrl+M', async () => {
      const { fixture } = await setup();
      fireEvent.keyDown(document.body, { key: 'm' });
      await fixture.whenStable();
      expect(await screen.findByRole('button', { name: 'Aufnahme beenden' })).toBeTruthy();
      const field = screen.getByRole('textbox', { name: 'Nachricht an den Trainer' });
      // Im Textfeld ist „m“ ein Buchstabe, Strg+M beendet
      fireEvent.keyDown(field, { key: 'm' });
      expect(screen.getByRole('button', { name: 'Aufnahme beenden' })).toBeTruthy();
      fireEvent.keyDown(field, { key: 'm', ctrlKey: true });
      await fixture.whenStable();
      expect(screen.queryByRole('button', { name: 'Aufnahme beenden' })).toBeNull();
    });

    it('starts recording right away after a long press on the AI button', async () => {
      const { fixture } = await setup();
      const shell = TestBed.inject(ShellStateService);
      shell.dictationRequested.set(true);
      fixture.detectChanges();
      await fixture.whenStable();
      expect(await screen.findByRole('button', { name: 'Aufnahme beenden' })).toBeTruthy();
      expect(shell.dictationRequested()).toBe(false);
    });

    it('switches reading answers aloud in the menu', async () => {
      vi.stubGlobal('speechSynthesis', { speak: vi.fn(), cancel: vi.fn() });
      vi.stubGlobal('SpeechSynthesisUtterance', class {});
      try {
        await setup([QUESTION, ANSWER]);
        fireEvent.click(screen.getByRole('button', { name: 'Chat-Menü' }));
        const item = await screen.findByRole('menuitemcheckbox', { name: 'Antworten vorlesen' });
        expect(item.getAttribute('aria-checked')).toBe('false');
        fireEvent.click(item);
        expect(JSON.parse(localStorage.getItem('gp.device') ?? '{}').readAnswers).toBe(true);
      } finally {
        vi.unstubAllGlobals();
      }
    });
  });
});
