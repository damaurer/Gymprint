import type { Page, Route } from '@playwright/test';

import { expect, signedIn, test } from './fixtures';

/**
 * KI-Trainer-Chat (#101). Senden, Ereignisstrom und Abbruch spielt der Test vor (der Lauf selbst ist in `AgentRunIT`
 * und `AgentLoopIT` mit `ReplayChatModel` geprüft); Abgleich, Einstellungen und Rahmen laufen gegen das echte Backend.
 */

const RUN = {
  conversationId: '6d1f6f0e-6a4b-4d43-9f2a-1d7c1e2b0a01',
  userMessageId: '6d1f6f0e-6a4b-4d43-9f2a-1d7c1e2b0a02',
  assistantMessageId: '6d1f6f0e-6a4b-4d43-9f2a-1d7c1e2b0a03',
  runId: '6d1f6f0e-6a4b-4d43-9f2a-1d7c1e2b0a04',
};
const PLAN_ID = '6d1f6f0e-6a4b-4d43-9f2a-1d7c1e2b0a05';

type Event = readonly [id: number, type: string, data: Record<string, unknown>];

function sse(events: readonly Event[]): string {
  return events
    .map(([id, type, data]) => `id:${id}\nevent:${type}\ndata:${JSON.stringify(data)}\n\n`)
    .join('');
}

/** Spielt Senden und je Verbindung einen Ausschnitt des Ereignisstroms vor; merkt sich `Last-Event-ID`. */
async function fakeCoach(page: Page, streams: (readonly Event[] | 'hang')[]) {
  const sent: unknown[] = [];
  const lastEventIds: (string | null)[] = [];
  await page.route('**/api/ai/conversations/*/messages', async (route: Route) => {
    sent.push(route.request().postDataJSON());
    await route.fulfill({
      status: 202,
      json: { ...RUN, conversationId: route.request().url().split('/').at(-2) },
    });
  });
  await page.route(`**/api/ai/runs/${RUN.runId}/events`, async (route: Route) => {
    lastEventIds.push((await route.request().headerValue('last-event-id')) ?? null);
    const events = streams.shift();
    if (!events) return route.fulfill({ status: 404, json: {} });
    // Verbindung bleibt ohne Antwort offen (bis die Seite neu lädt)
    if (events === 'hang') return new Promise<void>(() => undefined);
    await route.fulfill({
      status: 200,
      headers: { 'Content-Type': 'text/event-stream', 'Cache-Control': 'no-cache' },
      body: sse(events),
    });
  });
  return { sent, lastEventIds };
}

const ANSWER =
  'Dein **Push-Tag** steht:\n\n| Übung | Sätze |\n| --- | --- |\n| Bankdrücken | 3 × 8 |';

test.describe('KI-Trainer', () => {
  test.use(signedIn);
  // Ohne Service Worker gelten die vorgespielten Antworten in allen Browsern (siehe admin.e2e.ts).
  test.use({ serviceWorkers: 'block' });

  test('beantwortet eine Schnellaktion mit Chip, der den Plan öffnet', async ({ page }) => {
    const coach = await fakeCoach(page, [
      [
        [1, 'snapshot', { content: '', status: 'queued' }],
        [2, 'started', {}],
        [3, 'tool_started', { name: 'generate_workout_plan', label: 'Trainingsplan erstellt' }],
        [
          4,
          'tool_finished',
          {
            name: 'generate_workout_plan',
            label: 'Trainingsplan erstellt',
            success: true,
            planId: PLAN_ID,
          },
        ],
        [5, 'token', { text: ANSWER }],
        [6, 'done', { status: 'done' }],
      ],
    ]);
    await page.goto('/coach');
    await expect(page.getByRole('heading', { name: 'Woran arbeiten wir heute?' })).toBeVisible();
    await page.getByRole('button', { name: /Neuer Plan/ }).click();

    await expect(page.getByRole('cell', { name: 'Bankdrücken' })).toBeVisible();
    expect(coach.sent).toEqual([
      {
        text: 'Erstelle mir einen neuen Trainingsplan, passend zu meinem Ziel und den Geräten in meinem Gym.',
      },
    ]);
    const chip = page.getByRole('link', { name: /Trainingsplan erstellt/ });
    await expect(chip).toHaveAttribute('href', `/plans/${PLAN_ID}`);
    await expect(page.getByTestId('coach-status')).toHaveText('Bereit');
  });

  test('zeigt eine auf einmal gelieferte Antwort Wort für Wort und bleibt am Ende des Verlaufs', async ({
    page,
  }) => {
    const answer = Array.from({ length: 120 }, (_, index) => `Wort${index + 1}`).join(' ');
    await fakeCoach(page, [
      [
        [1, 'snapshot', { content: '', status: 'running' }],
        [2, 'token', { text: `${answer}\n\nEnde der Antwort.` }],
        [3, 'done', { status: 'done' }],
      ],
    ]);
    await page.goto('/coach');
    const field = page.getByRole('textbox', { name: 'Nachricht an den Trainer' });
    await field.fill('Erkläre mir die Pausen.');
    // Jeden gezeigten Stand der Antwort mitschreiben
    await page.evaluate(() => {
      const lengths: number[] = [];
      Object.assign(window, { revealed: lengths });
      new MutationObserver(() => {
        const length = document.querySelector('gp-coach-text')?.textContent?.trim().length ?? 0;
        if (length > (lengths.at(-1) ?? 0)) lengths.push(length);
      }).observe(document.body, { childList: true, characterData: true, subtree: true });
    });
    await field.press('Enter');
    await expect(page.locator('gp-coach-text').getByText('Ende der Antwort.')).toBeInViewport();
    const lengths = await page.evaluate(
      () => (window as unknown as { revealed: number[] }).revealed,
    );
    expect(lengths[0]).toBeLessThan(40);
    expect(lengths.length).toBeGreaterThan(20);
  });

  test('zeigt nach dem Neuladen während der Antwort die vollständige Antwort (Abnahmekriterium 4)', async ({
    page,
  }) => {
    const coach = await fakeCoach(page, [
      // Erste Verbindung reißt mitten in der Antwort ab
      [
        [1, 'snapshot', { content: '', status: 'running' }],
        [2, 'token', { text: 'Erster Teil, ' }],
      ],
      // Neuer Versuch hängt
      'hang',
      // Nach dem Neuladen: gespeicherter Stand und Ende
      [
        [1, 'snapshot', { content: 'Erster Teil, zweiter Teil.', status: 'done' }],
        [2, 'done', { status: 'done' }],
      ],
    ]);
    await page.goto('/coach');
    const field = page.getByRole('textbox', { name: 'Nachricht an den Trainer' });
    await field.fill('Wie lange Pause zwischen den Sätzen?');
    await field.press('Enter');
    await expect(page.getByText('Erster Teil,')).toBeVisible();
    // Der neue Versuch nach dem Abriss läuft, bevor die App neu lädt
    await expect.poll(() => coach.lastEventIds.length).toBe(2);

    await page.reload();
    await expect(page.locator('gp-markdown').getByText('Erster Teil, zweiter Teil.')).toBeVisible();
    await expect(page.getByText('Wie lange Pause zwischen den Sätzen?')).toBeVisible();
    // Wiederaufnahme nach dem Abriss mit Last-Event-ID, nach dem Neuladen ohne (Stand per snapshot)
    expect(coach.lastEventIds).toEqual([null, '2', null]);
  });

  test('Enter sendet, Umschalt+Enter macht eine neue Zeile, die Kopfzeile zeigt die Warteposition', async ({
    page,
  }) => {
    const coach = await fakeCoach(page, [[[1, 'queued', { position: 2 }]]]);
    await page.goto('/coach');
    const field = page.getByRole('textbox', { name: 'Nachricht an den Trainer' });
    await field.fill('Erste Zeile');
    await field.press('Shift+Enter');
    await field.pressSequentially('zweite Zeile');
    await expect(field).toHaveValue('Erste Zeile\nzweite Zeile');
    await field.press('Enter');
    await expect(page.getByTestId('coach-status')).toHaveText('Wartet, Position 2');
    await expect(field).toBeFocused();
    await expect(page.getByRole('button', { name: 'Stopp' })).toBeVisible();
    expect(coach.sent).toEqual([{ text: 'Erste Zeile\nzweite Zeile' }]);
  });

  test('meldet eine fertige Antwort außerhalb des Chats als Toast', async ({ page }) => {
    let release: () => void = () => undefined;
    const answered = new Promise<void>((resolve) => (release = resolve));
    await page.route('**/api/ai/conversations/*/messages', (route) =>
      route.fulfill({ status: 202, json: RUN }),
    );
    await page.route(`**/api/ai/runs/${RUN.runId}/events`, async (route) => {
      await answered;
      await route.fulfill({
        status: 200,
        headers: { 'Content-Type': 'text/event-stream' },
        body: sse([
          [1, 'token', { text: 'Fertig.' }],
          [2, 'done', { status: 'done' }],
        ]),
      });
    });
    await page.goto('/coach');
    const field = page.getByRole('textbox', { name: 'Nachricht an den Trainer' });
    await field.fill('Kurze Frage');
    await field.press('Enter');
    await page.goto('/plans');
    release();
    await expect(page.getByText('KI hat geantwortet')).toBeVisible();
    await page.getByRole('button', { name: 'Chat öffnen' }).click();
    await expect(page).toHaveURL(/\/coach$/);
    await expect(page.locator('gp-markdown').getByText('Fertig.')).toBeVisible();
  });

  test('beginnt nach dem Öffnen der App mit einem leeren Chat und bietet den Verlauf an (ADR 0124)', async ({
    page,
  }) => {
    await fakeCoach(page, [
      [
        [1, 'token', { text: 'Drei Sätze reichen.' }],
        [2, 'done', { status: 'done' }],
      ],
    ]);
    await page.goto('/coach');
    const field = page.getByRole('textbox', { name: 'Nachricht an den Trainer' });
    const before = await field.boundingBox();
    await field.fill('Wie viele Sätze?');
    await field.press('Enter');
    await expect(page.locator('gp-markdown').getByText('Drei Sätze reichen.')).toBeVisible();
    // Die Eingabe bleibt am unteren Rand und springt nicht mit der Antwort
    expect((await field.boundingBox())?.y).toBe(before?.y);
    expect(await page.evaluate(() => document.documentElement.scrollHeight - innerHeight)).toBe(0);

    // Verlauf als Sheet, daraus ein neuer Chat
    await page.getByRole('button', { name: 'Chat-Verlauf' }).click();
    const sheet = page.getByRole('dialog', { name: 'Chat-Verlauf' });
    await expect(sheet.getByRole('heading', { name: 'Chat-Verlauf' })).toBeVisible();
    await sheet.getByRole('button', { name: 'Neuer Chat' }).click();
    await expect(page.getByTestId('coach-empty')).toBeVisible();

    // Neu geöffnet: leerer Chat
    await page.reload();
    await expect(page.getByTestId('coach-empty')).toBeVisible();
    await expect(page.getByText('Wie viele Sätze?')).toBeHidden();
  });

  test('sperrt die Eingabe offline', async ({ page, context }) => {
    await page.goto('/coach');
    await expect(page.getByRole('textbox', { name: 'Nachricht an den Trainer' })).toBeVisible();
    await context.setOffline(true);
    await expect(page.getByRole('heading', { name: 'Keine Verbindung' })).toBeVisible();
    await expect(page.getByRole('textbox', { name: 'Nachricht an den Trainer' })).toBeHidden();
    await context.setOffline(false);
  });

  test('zeigt den Chat auf dem Desktop als Seitenpanel neben jedem Bildschirm', async ({
    page,
  }) => {
    await page.setViewportSize({ width: 1440, height: 900 });
    await page.goto('/plans');
    const toggle = page.getByRole('button', { name: 'KI-Trainer als Seitenpanel' });
    await expect(toggle).toHaveAttribute('aria-expanded', 'false');
    await toggle.click();
    const panel = page.getByRole('complementary', { name: 'KI-Trainer' });
    await expect(panel.getByRole('textbox', { name: 'Nachricht an den Trainer' })).toBeVisible();

    // Zustand je Gerät gemerkt
    await page.reload();
    await expect(panel.getByRole('textbox', { name: 'Nachricht an den Trainer' })).toBeVisible();
    await panel.getByRole('button', { name: 'Seitenpanel schließen' }).click();
    await expect(panel).toBeHidden();
  });
});
