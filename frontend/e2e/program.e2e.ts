import type { Page } from '@playwright/test';

import { expect, test } from './fixtures';
import { person, synced } from './sessions';

/** Dienstag, 24. November 2026, 10 Uhr in Berlin (Zeitzone der Projekte). */
const TUESDAY = new Date('2026-11-24T09:00:00Z');

interface SampleProgram {
  readonly days: readonly {
    readonly id: string;
    readonly planId: string;
    readonly label: string;
  }[];
}

/** Beispielprogramm „Push Pull Beine“ Mo/Mi/Fr (nur im Profil `dev`) und Tag A am Montag erledigt. */
async function seedProgram(page: Page): Promise<SampleProgram> {
  await page.goto('/');
  return page.evaluate(async () => {
    const token = decodeURIComponent(
      document.cookie
        .split('; ')
        .find((part) => part.startsWith('XSRF-TOKEN='))
        ?.split('=')[1] ?? '',
    );
    const headers = { 'Content-Type': 'application/json', 'X-XSRF-TOKEN': token };
    const response = await fetch('/api/dev/program', {
      method: 'POST',
      headers,
      body: JSON.stringify({ weekdays: [1, 3, 5] }),
    });
    if (!response.ok) throw new Error(`program ${response.status}`);
    const program = (await response.json()) as SampleProgram;
    const dayA = program.days[0]!;
    const push = await fetch('/api/sync/push', {
      method: 'POST',
      headers,
      body: JSON.stringify({
        operations: [
          {
            idempotencyKey: crypto.randomUUID(),
            entity: 'workout-session',
            id: crypto.randomUUID(),
            op: 'CREATE',
            clientTs: new Date().toISOString(),
            patch: {
              planId: dayA.planId,
              planName: dayA.label,
              programDayId: dayA.id,
              startedAt: '2026-11-23T17:00:00Z',
              endedAt: '2026-11-23T18:00:00Z',
              exercises: [],
            },
          },
        ],
      }),
    });
    const body = (await push.json()) as { results: { status: string }[] };
    if (body.results[0]?.status !== 'APPLIED') throw new Error('session');
    return program;
  });
}

/**
 * Programm und Wochenplan (#106): Akzeptanzkriterium 21 (nach Tag A am Montag ist am Dienstag Tag B dran, auf der
 * Startseite und im Programm), Wochenleiste mit Zuständen und Verschieben nur für diese Woche ohne Verbindung, das nach
 * dem Abgleich auf einem zweiten Gerät erscheint.
 */
test.describe('Programm (#106)', () => {
  test('zeigt nach Tag A Tag B als nächsten Trainingstag und verschiebt ihn offline', async ({
    browser,
  }, info) => {
    const { page, device } = await person(browser, info);
    await page.clock.setFixedTime(TUESDAY);
    await seedProgram(page);

    // Startseite: „Nächster Trainingstag“ Tag B (Mittwoch), Start mit Trainingstag
    await page.goto('/');
    await expect(page.getByTestId('home-due')).toHaveText('Nächster Trainingstag');
    await expect(page.getByTestId('home-quick-plan')).toHaveText('Tag B · Pull');
    await expect(page.getByTestId('home-quick-start')).toHaveAttribute('href', /day=/);
    await expect(page.getByTestId('home-streak')).toContainText('ab 3 Einheiten');

    // Programmseite: Montag erledigt, Dienstag heute, Mittwoch geplant
    await page.getByTestId('home-program').click();
    await expect(page).toHaveURL(/\/program$/);
    await expect(page.getByTestId('program-name')).toHaveText('Push Pull Beine');
    await expect(page.getByTestId('program-progress')).toContainText('1 von 3');
    const strip = page.getByTestId('program-strip-day');
    await expect(strip.nth(0)).toHaveAttribute('data-state', 'done');
    await expect(strip.nth(1)).toHaveAttribute('aria-current', 'date');
    await expect(strip.nth(2)).toHaveAttribute('data-state', 'planned');
    const due = page.locator('[data-testid="program-day"][data-due]');
    await expect(due).toContainText('Tag B · Pull');
    await expect(due.getByTestId('program-due')).toHaveText('Als Nächstes');

    // Offline: Tag B nur diese Woche auf Donnerstag
    await synced(page);
    await page.context().setOffline(true);
    await page.getByRole('button', { name: 'Tag B · Pull verschieben' }).click();
    const sheet = page.getByRole('dialog', { name: 'Tag B · Pull verschieben' });
    await sheet.getByTestId('program-move-target').getByRole('radio', { name: 'Do' }).click();
    await sheet.getByTestId('program-move-save').click();
    await expect(sheet).toBeHidden();
    await expect(strip.nth(2)).toHaveAttribute('data-state', 'moved');
    await expect(strip.nth(3)).toHaveAttribute('data-state', 'planned');
    await expect(due).toContainText('Donnerstag');
    await page.context().setOffline(false);
    await synced(page);

    // Zweites Gerät: dieselbe Verschiebung nach dem Abgleich
    const second = await (await device()).newPage();
    await second.clock.setFixedTime(TUESDAY);
    await second.goto('/program');
    const otherStrip = second.getByTestId('program-strip-day');
    await expect(otherStrip.nth(3)).toHaveAttribute('data-state', 'planned', { timeout: 20_000 });
    await expect(otherStrip.nth(2)).toHaveAttribute('data-state', 'moved');
  });

  test('zeigt ohne Programm den Weg zum Trainer', async ({ browser }, info) => {
    const { page } = await person(browser, info);
    await page.goto('/program');
    await expect(page.getByTestId('program-empty')).toBeVisible();
    // seit #107 fordert der Leerzustand den Vorschlag direkt an (Sheet mit Gym-Auswahl)
    await expect(page.getByRole('button', { name: 'Programm erstellen lassen' })).toBeVisible();
  });
});
