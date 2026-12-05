import { waitForServiceWorker } from '../fixtures';
import {
  abgeglichen,
  alleSaetzeErfassen,
  bibliothekLaden,
  expect,
  nachweis,
  neuePerson,
  planAnlegen,
  test,
  trainingBeenden,
  trainingStarten,
  zweitesGeraet,
} from './abnahme';

/**
 * Abnahmekriterium 2: Das Training aus Kriterium 1 läuft im Flugmodus vollständig durch und erscheint nach
 * Wiederherstellung der Verbindung auf einem zweiten Gerät. Automatisiert mit `setOffline`; der Flugmodus auf realen
 * Geräten ist Teil des manuellen Protokolls (docs/abnahme.md).
 */
test('AK 2: Training im Flugmodus, danach auf dem zweiten Gerät', async ({ browser }, info) => {
  const { context, page } = await neuePerson(browser, info);
  await bibliothekLaden(page);
  const plan = await planAnlegen(page, ['Kniebeuge', 'Bankdrücken', 'Rudern']);
  await abgeglichen(page);
  await waitForServiceWorker(page);

  // Ab hier ohne Verbindung, auch beim Neuladen
  await context.setOffline(true);
  await trainingStarten(page, plan);
  await expect(page.getByTestId('workout-sync')).toHaveText(/Offline gesichert/);
  const saetze = await alleSaetzeErfassen(page);
  const einheit = await trainingBeenden(page);
  await page.reload();
  await expect(
    page.getByRole('heading', { level: 1, name: `${plan} · gespeichert` }),
  ).toBeVisible();
  nachweis(
    info,
    `Training mit ${saetze} Sätzen offline abgeschlossen, Neuladen offline übersteht es`,
  );

  // Verbindung zurück: Abgleich, dann das zweite Gerät
  await context.setOffline(false);
  await abgeglichen(page);
  const zweites = await zweitesGeraet(context, info);
  await zweites.page.goto(`/history/${einheit}`);
  await expect(zweites.page.getByTestId('history-exercise')).toHaveCount(3, { timeout: 30_000 });
  await zweites.page.goto('/history');
  await expect(zweites.page.getByTestId('history-entry').first()).toContainText(plan);
  nachweis(info, 'Einheit nach dem Abgleich in der Historie des zweiten Geräts');
  await zweites.context.close();
});
