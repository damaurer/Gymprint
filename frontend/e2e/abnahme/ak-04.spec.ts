import { expect, geraet, nachweis, neuePerson, nurMitAnbieter, test } from './abnahme';

/**
 * Abnahmekriterium 4: Während eine KI-Antwort entsteht, wird die App geschlossen; nach dem erneuten Öffnen ist die
 * vollständige Antwort im Chat sichtbar.
 */
test('AK 4: App während der Antwort schließen, danach vollständige Antwort @ki', async ({
  browser,
  kiModus,
}, info) => {
  nurMitAnbieter(kiModus, info, ['AgentRunIT', 'coach.e2e.ts (Abnahmekriterium 4)']);
  const { context, page } = await neuePerson(browser, info);
  await page.goto('/coach');
  const feld = page.getByRole('textbox', { name: 'Nachricht an den Trainer' });
  await feld.fill(
    'Erkläre mir ausführlich in mehreren Absätzen, wie ich als Einsteiger meine Kniebeuge sauber lerne.',
  );
  await feld.press('Enter');
  await expect(page.getByTestId('coach-status')).not.toHaveText('Bereit');
  // Erste Wörter da, dann die App schließen (alle Seiten des Kontexts)
  const state = await context.storageState();
  await page.close();
  await context.close();
  nachweis(info, 'App während der laufenden Antwort geschlossen');

  const wieder = await browser.newContext({ ...geraet(info), storageState: state });
  const neu = await wieder.newPage();
  await neu.goto('/coach');
  await expect(neu.getByTestId('coach-status')).toHaveText('Bereit', { timeout: 180_000 });
  const antworten = neu.getByRole('article').filter({ hasText: /Kniebeuge/ });
  await expect(antworten.last()).toBeVisible();
  await expect(neu.getByText(/abgebrochen|unterbrochen/i)).toHaveCount(0);
  nachweis(info, 'Nach dem Öffnen steht die vollständige Antwort im Chat');
  await wieder.close();
});
