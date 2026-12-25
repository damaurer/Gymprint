import type { Page, Route } from '@playwright/test';

import { expect, signedIn, test } from './fixtures';
import { fakeRecognition, installPackage } from './voice-helpers';

/**
 * Spracheingabe in Chat und Erstgespräch, Vorlesen von Antworten (#114, ADR 0087). Erkennung ohne Modell über
 * `fakeRecognition` (`window.gpSay` liefert den Text wie der Worker nach dem Stopp), die Sprachausgabe des Browsers ist
 * ersetzt und merkt sich, was gelesen wird. Antworten von Trainer und Erstgespräch spielt der Test vor wie
 * `coach.e2e.ts` und `onboarding.e2e.ts`. Mit echtem Modell und Mikrofon aus einer Datei prüft `voice.e2e.ts`.
 */

const SENTENCE =
  'Ich will Muskeln aufbauen, kann dreimal die Woche eine Stunde und habe Probleme mit der linken Schulter';
const ONBOARDING = '8b1f6f0e-6a4b-4d43-9f2a-1d7c1e2b0d01';
const RUN = {
  conversationId: '8b1f6f0e-6a4b-4d43-9f2a-1d7c1e2b0d02',
  userMessageId: '8b1f6f0e-6a4b-4d43-9f2a-1d7c1e2b0d03',
  assistantMessageId: '8b1f6f0e-6a4b-4d43-9f2a-1d7c1e2b0d04',
  runId: '8b1f6f0e-6a4b-4d43-9f2a-1d7c1e2b0d05',
};
const ANSWER = 'Dein **Push-Tag** steht:\n\n- Bankdrücken 3 × 8\n- Dips 3 × 10';

/** Sprachausgabe ohne Ton: merkt sich gelesene Texte und Abbrüche. */
async function fakeSpeech(page: Page): Promise<void> {
  await page.addInitScript(() => {
    const w = window as unknown as { gpSpoken: string[]; gpCancelled: number };
    w.gpSpoken = [];
    w.gpCancelled = 0;
    class Utterance {
      lang = '';
      rate = 1;
      onend: (() => void) | null = null;
      onerror: (() => void) | null = null;
      constructor(readonly text: string) {}
    }
    Object.defineProperty(window, 'SpeechSynthesisUtterance', { value: Utterance });
    Object.defineProperty(window, 'speechSynthesis', {
      value: {
        speak: (utterance: Utterance) => w.gpSpoken.push(utterance.text),
        cancel: () => w.gpCancelled++,
      },
    });
  });
}

/** Sprachpaket „geladen“ und Erkennung ohne Modell; `explained`: Erklärung zum Mikrofon schon gesehen. */
async function prepare(page: Page, explained: boolean): Promise<void> {
  await fakeRecognition(page);
  await fakeSpeech(page);
  await page.goto('/');
  await installPackage(page);
  await page.evaluate((seen) => {
    const device = JSON.parse(localStorage.getItem('gp.device') ?? '{}') as Record<string, unknown>;
    // Sprachbefehle aus: die Spracheingabe braucht nur das Modell
    localStorage.setItem(
      'gp.device',
      JSON.stringify({ ...device, voiceEnabled: false, micExplained: seen, readAnswers: false }),
    );
  }, explained);
}

function sse(events: readonly [number, string, Record<string, unknown>][]): string {
  return events
    .map(([id, type, data]) => `id:${id}\nevent:${type}\ndata:${JSON.stringify(data)}\n\n`)
    .join('');
}

test.describe('Spracheingabe (#114)', () => {
  test.use(signedIn);
  // Ohne Service Worker gelten die vorgespielten Antworten in allen Browsern (siehe admin.e2e.ts).
  test.use({ serviceWorkers: 'block' });

  test('nimmt im Erstgespräch den Satz aus Abnahmekriterium 16 als Text auf und sendet erst nach Prüfung', async ({
    page,
  }) => {
    await prepare(page, false);
    const sent: unknown[] = [];
    const state = {
      id: ONBOARDING,
      conversationId: RUN.conversationId,
      status: 'running',
      repeated: false,
      questions: 0,
      remaining: 4,
      pending: { kind: 'open', field: null, chips: [] },
      fields: [],
      assumptions: [],
      consent: null,
      working: false,
      proposalId: null,
      startedAt: '2026-11-28T10:00:00Z',
      endedAt: null,
      messages: [
        {
          id: '8b1f6f0e-6a4b-4d43-9f2a-1d7c1e2b0e00',
          role: 'assistant',
          content: 'Hallo! Was möchtest du mit deinem Training erreichen?',
          sentAt: '2026-11-28T10:00:00Z',
          status: 'done',
          errorKey: null,
          runId: null,
        },
      ],
    };
    await page.route('**/api/ai/onboarding/current', (route: Route) =>
      route.fulfill({ json: state }),
    );
    await page.route(`**/api/ai/onboarding/${ONBOARDING}/messages`, async (route: Route) => {
      sent.push(route.request().postDataJSON());
      await route.fulfill({ status: 202, json: { onboarding: state, run: null, followUp: null } });
    });

    await page.goto('/onboarding');
    const mic = page.getByRole('button', { name: 'Spracheingabe starten' });
    await mic.click();
    // Kurze Erklärung vor der Abfrage des Browsers
    const explain = page.getByRole('dialog', { name: 'Mikrofon verwenden?' });
    await expect(explain).toContainText('verlässt das Gerät nie');
    await explain.getByRole('button', { name: 'Weiter' }).click();

    const status = page.getByTestId('voice-input-status');
    await expect(status).toHaveText(/hört zu · 0:0\d/i);
    await expect(status).toHaveCSS('text-transform', 'uppercase');
    await page.getByRole('button', { name: 'Aufnahme beenden' }).click();
    await expect(status).toContainText('umgewandelt');
    await page.evaluate(
      (text) => (window as unknown as { gpSay: (t: string) => void }).gpSay(text),
      SENTENCE,
    );

    const input = page.getByTestId('onboarding-input');
    await expect(input).toHaveValue(SENTENCE);
    await expect(input).toBeFocused();
    // Nicht gesendet und nichts gespeichert, bis die Person prüft
    expect(sent).toEqual([]);
    const stored = await page.evaluate(
      () => JSON.stringify(localStorage) + JSON.stringify(sessionStorage),
    );
    expect(stored).not.toContain('Schulter');

    await input.press('End');
    await input.pressSequentially('.');
    await input.press('Enter');
    await expect.poll(() => sent).toEqual([expect.objectContaining({ text: `${SENTENCE}.` })]);
  });

  test('langes Drücken öffnet den Chat mit laufender Aufnahme, Strg+M beendet, Vorlesen liest die fertige Antwort', async ({
    page,
  }) => {
    await prepare(page, true);
    const sent: unknown[] = [];
    await page.route('**/api/ai/conversations/*/messages', async (route: Route) => {
      sent.push(route.request().postDataJSON());
      await route.fulfill({
        status: 202,
        json: { ...RUN, conversationId: route.request().url().split('/').at(-2) },
      });
    });
    await page.route(`**/api/ai/runs/${RUN.runId}/events`, (route: Route) =>
      route.fulfill({
        status: 200,
        headers: { 'Content-Type': 'text/event-stream', 'Cache-Control': 'no-cache' },
        body: sse([
          [1, 'snapshot', { content: '', status: 'queued' }],
          [2, 'started', {}],
          [3, 'token', { text: ANSWER }],
          [4, 'done', { status: 'done' }],
        ]),
      }),
    );
    await page.reload();

    // Langes Drücken der KI-Schaltfläche (Bottom-Navigation, Schiene oder Seitenleiste)
    const ai = page.getByRole('link', { name: /^KI-Trainer/ }).first();
    const box = (await ai.boundingBox())!;
    await page.mouse.move(box.x + box.width / 2, box.y + box.height / 2);
    await page.mouse.down();
    await page.waitForTimeout(700);
    await page.mouse.up();

    const stop = page.getByRole('button', { name: 'Aufnahme beenden' });
    await expect(stop).toBeVisible();
    await expect(stop).toHaveAttribute('aria-pressed', 'true');
    const field = page.getByRole('textbox', { name: 'Nachricht an den Trainer' });
    await field.focus();
    await page.keyboard.press('Control+m');
    await expect(page.getByTestId('voice-input-status')).toContainText('umgewandelt');
    await page.evaluate(() =>
      (window as unknown as { gpSay: (t: string) => void }).gpSay(
        'Stell mir einen Push-Tag zusammen',
      ),
    );
    await expect(field).toHaveValue('Stell mir einen Push-Tag zusammen');
    expect(sent).toEqual([]);

    // M außerhalb des Textfelds startet wieder, noch einmal M beendet ohne Text
    await page.getByRole('button', { name: 'Senden', exact: true }).focus();
    await page.keyboard.press('m');
    await expect(page.getByRole('button', { name: 'Aufnahme beenden' })).toBeVisible();
    await page.keyboard.press('m');
    await expect(page.getByTestId('voice-input-status')).toContainText('umgewandelt');
    await page.evaluate(() => (window as unknown as { gpSay: (t: string) => void }).gpSay(''));
    await expect(page.getByTestId('voice-input-note')).toHaveText(/Nichts verstanden/);
    await expect(field).toHaveValue('Stell mir einen Push-Tag zusammen');

    // Vorlesen einschalten, senden: gelesen wird die fertige Antwort ohne Markdown
    await page.getByRole('button', { name: 'Chat-Menü' }).click();
    await page.getByRole('menuitemcheckbox', { name: 'Antworten vorlesen' }).click();
    await field.press('Enter');
    await expect.poll(() => sent.length).toBe(1);
    await expect
      .poll(() => page.evaluate(() => (window as unknown as { gpSpoken: string[] }).gpSpoken))
      .toEqual(['Dein Push-Tag steht: Bankdrücken 3 × 8. Dips 3 × 10.']);

    // Eine neue Eingabe stoppt das Vorlesen
    const cancelled = await page.evaluate(
      () => (window as unknown as { gpCancelled: number }).gpCancelled,
    );
    await field.pressSequentially('Danke');
    expect(
      await page.evaluate(() => (window as unknown as { gpCancelled: number }).gpCancelled),
    ).toBeGreaterThan(cancelled);
  });
});
