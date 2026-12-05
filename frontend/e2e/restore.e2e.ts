import { expect, test } from './fixtures';
import { type Seed, person, seed, synced } from './sessions';

/**
 * Wiederherstellung des Servers (#125, docs/03 B7): Nach dem Zurückspielen einer älteren Sicherung fehlen dem Server
 * die Einheiten seit der Sicherung, und eine neue Sync-Epoche beginnt. Das Gerät erkennt sie, sendet seine Einheiten
 * der letzten 24 Stunden erneut und lädt neu; ein zweites Gerät sieht danach wieder alles.
 *
 * Die Wiederherstellung spielt `POST /api/dev/restore` nach (nur Profil `dev`): Es löscht die Einheiten der Person aus
 * den letzten 24 Stunden ohne Meldung an die Änderungsfolge und legt eine Wiederherstellung an. Die neue Epoche gilt
 * für alle; parallel laufende Tests laden dabei einmal neu, ohne etwas zu verlieren.
 */

function session(id: string, startedAt: Date, planName: string): Seed {
  return {
    id,
    planName,
    startedAt: startedAt.toISOString(),
    exercises: [
      {
        slug: 'ex-bench-press',
        name: 'Bankdrücken LH',
        trackingType: 'reps_weight',
        sets: [{ weightKg: 70, reps: 8 }],
      },
    ],
  };
}

test.describe('Wiederherstellung (#125)', () => {
  test('sendet Einheiten der letzten 24 Stunden nach einer Wiederherstellung erneut', async ({
    browser,
  }, info) => {
    const { page, device } = await person(browser, info);
    const recent = crypto.randomUUID();
    const older = crypto.randomUUID();
    const now = Date.now();
    await seed(page, [
      session(older, new Date(now - 3 * 24 * 60 * 60_000), 'Vor drei Tagen'),
      session(recent, new Date(now - 2 * 60 * 60_000), 'Heute'),
    ]);

    await page.goto('/history');
    const entries = page.getByTestId('history-entry');
    await expect(entries).toHaveCount(2, { timeout: 20_000 });
    await synced(page);

    const forgotten = await page.evaluate(async () => {
      const token = decodeURIComponent(
        document.cookie
          .split('; ')
          .find((part) => part.startsWith('XSRF-TOKEN='))
          ?.split('=')[1] ?? '',
      );
      const response = await fetch('/api/dev/restore', {
        method: 'POST',
        headers: { 'X-XSRF-TOKEN': token },
      });
      if (!response.ok) throw new Error(`restore ${response.status}`);
      return ((await response.json()) as { forgottenSessions: number }).forgottenSessions;
    });
    expect(forgotten).toBe(1);

    // Ein neues Gerät lädt den Stand des Servers: die heutige Einheit fehlt dort, bis das erste Gerät sie sendet
    await page.reload();
    await expect(entries).toHaveCount(2, { timeout: 20_000 });
    await synced(page);
    const second = await (await device()).newPage();
    await second.goto('/history');
    const secondEntries = second.getByTestId('history-entry');
    await expect(secondEntries).toHaveCount(2, { timeout: 20_000 });
    await expect(secondEntries.first()).toContainText('Heute');
  });
});
