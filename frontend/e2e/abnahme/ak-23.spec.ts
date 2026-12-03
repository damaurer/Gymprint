import { waitForServiceWorker } from '../fixtures';
import {
  abgeglichen,
  alleSaetzeErfassen,
  bibliothekLaden,
  expect,
  geraetErfassen,
  gymAnlegen,
  nachweis,
  neuePerson,
  planAnlegen,
  test,
  trainingBeenden,
  trainingStarten,
  zweitesGeraet,
} from './abnahme';

/**
 * Abnahmekriterium 23: Im Flugmodus lassen sich ein Plan anlegen, ein Training absolvieren, ein Gerät als defekt
 * melden und das Fitnessprofil ändern; danach sind alle Änderungen auf einem zweiten Gerät sichtbar. Nur der
 * KI-Trainer ist offline gesperrt.
 */
test('AK 23: Plan, Training, Defektmeldung und Profil offline, danach auf dem zweiten Gerät', async ({
  browser,
}, info) => {
  test.slow();
  const { context, page } = await neuePerson(browser, info);
  const token = Date.now().toString(36);
  const geraet = `Beinpresse ${token}`;
  // Vorher online: Gym mit Beinpresse, Bibliothek und Profil gespiegelt
  const gym = await gymAnlegen(page, `Offlinehalle ${token}`, `Köln ${token}`);
  await geraetErfassen(page, geraet, /Maschine/);
  await bibliothekLaden(page);
  await page.goto('/profile');
  await expect(page.getByTestId('profile-section-experience')).toBeVisible();
  await page.goto(`/gyms/${gym}`);
  await expect(page.getByTestId('gym-page')).toContainText(geraet);
  await abgeglichen(page);
  await waitForServiceWorker(page);

  await context.setOffline(true);
  // Plan und Training
  const plan = await planAnlegen(page, ['Kniebeuge', 'Bankdrücken', 'Rudern']);
  await trainingStarten(page, plan);
  await alleSaetzeErfassen(page);
  const einheit = await trainingBeenden(page);
  // Gerät als defekt melden
  await page.goto(`/gyms/${gym}`);
  await page.getByRole('button', { name: `Aktionen für ${geraet}` }).click();
  await page.getByRole('menuitem', { name: 'Defekt' }).click();
  await expect(page.getByText(`${geraet} als defekt gemeldet.`, { exact: false })).toBeVisible();
  // Fitnessprofil ändern
  await page.goto('/profile');
  await page.getByRole('button', { name: 'Erfahrung bearbeiten' }).click();
  const sheet = page.getByRole('dialog', { name: 'Erfahrung' });
  await sheet.getByRole('button', { name: 'Fortgeschritten' }).click();
  await sheet.getByLabel('Trainingsjahre').fill('4');
  await sheet.getByTestId('profile-sheet-save').click();
  await expect(page.getByTestId('profile-section-experience')).toContainText('4 Jahre Training');
  // Nur der KI-Trainer ist gesperrt
  await page
    .getByRole('link', { name: /KI-Trainer/ })
    .first()
    .click();
  await expect(page.getByRole('heading', { name: 'Keine Verbindung' })).toBeVisible();
  nachweis(
    info,
    'Offline: Plan angelegt, Training gespeichert, Defekt gemeldet, Profil geändert, KI-Trainer gesperrt',
  );

  await context.setOffline(false);
  await abgeglichen(page);
  const zweites = await zweitesGeraet(context, info);
  const b = zweites.page;
  await b.goto('/plans');
  await expect(b.getByTestId('plan-list')).toContainText(plan, { timeout: 30_000 });
  await b.goto(`/history/${einheit}`);
  await expect(b.getByTestId('history-exercise')).toHaveCount(3, { timeout: 30_000 });
  await b.goto(`/gyms/${gym}`);
  await expect(b.getByTestId('gym-page')).toContainText('Defekt', { timeout: 30_000 });
  await b.goto('/profile');
  await expect(b.getByTestId('profile-section-experience')).toContainText('Fortgeschritten', {
    timeout: 30_000,
  });
  nachweis(info, 'Zweites Gerät: Plan, Einheit, Defektmeldung und Profil sichtbar');
  await zweites.context.close();
});
