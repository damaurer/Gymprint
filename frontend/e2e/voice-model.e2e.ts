import type { Route } from '@playwright/test';

import { expect, signInOtherPerson, test, waitForServiceWorker } from './fixtures';
import { createPlan, fakeRecognition, installPackage, say } from './voice-helpers';

/**
 * Befehlsauswertung durch das Sprachmodell (#113, docs/02 §4.3a Stufe 3): Die Fake-Erkennung aus #74 spielt frei
 * formulierte Texte ein, `POST /api/voice/interpret` und der Chat sind vorgespielt (die Auswertung selbst prüft
 * `VoiceInterpretIT` gegen `ReplayChatModel`). Geprüft werden Ausführung über dieselben Aktionen wie beim Tippen,
 * Zusammenhang der Anfrage, Rückfall auf die Grundbefehle nach 1,5 Sekunden, Frage an den Trainer ohne Unterbrechung
 * und die Zeit bis zur Bestätigung (TNFA-00: online unter 2,5 s).
 */

const RUN = {
  conversationId: '7d1f6f0e-6a4b-4d43-9f2a-1d7c1e2b0b01',
  userMessageId: '7d1f6f0e-6a4b-4d43-9f2a-1d7c1e2b0b02',
  assistantMessageId: '7d1f6f0e-6a4b-4d43-9f2a-1d7c1e2b0b03',
  runId: '7d1f6f0e-6a4b-4d43-9f2a-1d7c1e2b0b04',
};

function interpretation(intent: string, extra: Record<string, unknown> = {}) {
  return {
    intent,
    values: [],
    seconds: null,
    reason: null,
    question: null,
    side: null,
    name: null,
    setting: null,
    planned: false,
    confidence: 0.95,
    ...extra,
  };
}

const ANSWERS: Record<string, { body: ReturnType<typeof interpretation>; delayMs?: number }> = {
  'schreib acht mal sechzig auf': {
    body: interpretation('complete', {
      values: [
        { value: 8, kind: 'reps', unit: null },
        { value: 60, kind: 'weight', unit: 'kg' },
      ],
    }),
  },
  'das waren nur sieben, nicht acht': {
    body: interpretation('correct', { values: [{ value: 7, kind: 'reps', unit: null }] }),
  },
  'Trainer, wie tief soll ich gehen?': { body: interpretation('coach') },
  // Antwortet zu spät: die Grundbefehle übernehmen, die späte Antwort („Training beenden“) verfällt
  'Pause überspringen': { body: interpretation('end'), delayMs: 2_500 },
};

test.describe('Sprachbefehle mit dem Sprachmodell (#113)', { tag: '@zeitkritisch' }, () => {
  test('versteht frei formulierte Befehle, fällt nach 1,5 s auf die Grundbefehle zurück und fragt den Trainer', async ({
    browser,
  }) => {
    test.slow();
    const { context, page } = await signInOtherPerson(browser);
    const requests: Record<string, unknown>[] = [];
    const sent: unknown[] = [];
    await context.route('**/api/voice/interpret', async (route: Route) => {
      const body = route.request().postDataJSON() as Record<string, unknown>;
      requests.push(body);
      const answer = ANSWERS[String(body['text'])];
      if (!answer) return route.fulfill({ status: 200, json: interpretation('none') });
      if (answer.delayMs) await new Promise((resolve) => setTimeout(resolve, answer.delayMs));
      await route.fulfill({ status: 200, json: answer.body }).catch(() => undefined);
    });
    await context.route('**/api/ai/conversations/*/messages', async (route: Route) => {
      sent.push(route.request().postDataJSON());
      await route.fulfill({
        status: 202,
        json: { ...RUN, conversationId: route.request().url().split('/').at(-2) },
      });
    });
    await context.route(`**/api/ai/runs/${RUN.runId}/events`, (route: Route) =>
      route.fulfill({
        status: 200,
        headers: { 'Content-Type': 'text/event-stream', 'Cache-Control': 'no-cache' },
        body:
          'id:1\nevent:started\ndata:{}\n\n' +
          `id:2\nevent:token\ndata:${JSON.stringify({ text: 'Bis die Oberschenkel parallel zum Boden sind.' })}\n\n` +
          'id:3\nevent:done\ndata:{"status":"done"}\n\n',
      }),
    );
    await fakeRecognition(page);
    await page.reload();
    await waitForServiceWorker(page);
    await installPackage(page);
    const plan = await createPlan(page, ['Kniebeuge']);

    await page
      .getByTestId('plan-list')
      .getByRole('link', { name: `${plan} starten` })
      .click();
    await expect(page).toHaveURL(/\/workout$/);
    await expect(page.getByTestId('voice-mic')).toContainText('hört zu');
    await expect(page.getByTestId('voice-note')).toHaveCount(0);
    const band = page.getByTestId('confirm-band');
    const progress = page.getByRole('progressbar', { name: 'Fortschritt' });

    // Frei formuliert: dieselbe Aktion wie „Satz abschließen“ mit diesen Werten
    const first = await say(page, 'schreib acht mal sechzig auf');
    // 60 kg weicht stark von der Vorbelegung ab: erst die Rückfrage der Plausibilitätsprüfung (wie bei den Grundbefehlen)
    await expect(band).toContainText('60 kg?');
    await say(page, 'Ja');
    await expect(band).toContainText('Satz 1 · 60 kg × 8');
    await expect(progress).toHaveAttribute('aria-valuetext', /^1 von/);
    expect(first).toBeLessThan(2_500);
    expect(requests[0]).toMatchObject({
      text: 'schreib acht mal sechzig auf',
      language: 'de',
      trackingType: 'reps_weight',
      setNumber: 1,
      unit: 'kg',
    });
    expect(typeof requests[0]!['exerciseId']).toBe('string');

    // Korrektur des letzten Satzes
    await say(page, 'das waren nur sieben, nicht acht');
    await expect(band).toContainText('60 kg × 7');
    expect(requests[1]).toMatchObject({ last: { weightKg: 60, reps: 8 }, resting: true });

    // Frage an den Trainer: geht in den Chat, die Antwort steht oben, die Pause läuft weiter
    await say(page, 'Trainer, wie tief soll ich gehen?');
    await expect(band).toContainText('Frage an den Trainer gesendet');
    expect(sent).toEqual([{ text: 'Aus dem Training: Trainer, wie tief soll ich gehen?' }]);
    await expect(page.getByTestId('coach-answer')).toContainText(
      'Bis die Oberschenkel parallel zum Boden sind.',
    );
    await expect(page.getByTestId('rest-skip')).toBeVisible();

    // Modell zu langsam: nach 1,5 s die Grundbefehle, „Nur Grundbefehle“; die späte Antwort beendet nichts
    const late = await say(page, 'Pause überspringen');
    await expect(band).toContainText('Pause übersprungen');
    expect(late).toBeGreaterThanOrEqual(1_400);
    expect(late).toBeLessThan(2_500);
    await expect(page.getByTestId('voice-note')).toHaveText('Nur Grundbefehle');
    await page.waitForTimeout(1_500);
    await expect(page).toHaveURL(/\/workout$/);
    await expect(page.getByRole('dialog', { name: 'Training beenden?' })).toHaveCount(0);

    // Die nächste schnelle Antwort nimmt den Hinweis wieder weg
    await say(page, 'schreib acht mal sechzig auf');
    if ((await band.textContent())?.includes('?')) await say(page, 'Ja');
    await expect(progress).toHaveAttribute('aria-valuetext', /^2 von/);
    await expect(page.getByTestId('voice-note')).toHaveCount(0);
    test.info().annotations.push({
      type: 'Sprechende bis Bestätigung (online, vorgespielt)',
      description: `${Math.round(first)} ms; Rückfall nach ${Math.round(late)} ms`,
    });
    await context.close();
  });
});
