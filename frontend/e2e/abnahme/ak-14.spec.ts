import { localRecord } from '../fixtures';
import {
  abgeglichen,
  expect,
  geoCalls,
  nachweis,
  neuePerson,
  simulateLocation,
  test,
} from './abnahme';

/** Gyms aus den Entwicklungsdaten (`dev-data-gyms`, auf staging gleich angelegt). */
const EHRENFELD = 'b7c1e0f0-0000-4000-8000-000000000001';
const SUEDSTADT = 'b7c1e0f0-0000-4000-8000-000000000002';
/** Wenige Meter neben Kraftwerk Köln Südstadt. */
const AT_SUEDSTADT = { latitude: 50.9207, longitude: 6.9591, accuracy: 25 };

/**
 * Abnahmekriterium 14: Mit Zustimmung wird ein Standort des hinterlegten Anbieters ohne Rückfrage aktuelles Gym; ohne
 * Zustimmung ist das feste Gym vorausgewählt und mit einem Tippen änderbar. Der Standort ist simuliert; auf realen
 * Geräten im Studio prüft ihn das manuelle Protokoll.
 */
test('AK 14: Anbieter-Standort ohne Rückfrage, sonst festes Gym', async ({ browser }, info) => {
  // Mit Zustimmung
  const { page } = await neuePerson(browser, info);
  await simulateLocation(page, AT_SUEDSTADT);
  const umkreis: string[] = [];
  page.on('request', (request) => {
    if (request.url().endsWith('/api/gyms/nearby')) umkreis.push(request.postData() ?? '');
  });
  await page.goto(`/gyms/${EHRENFELD}`);
  await page.getByRole('button', { name: 'Anbieter hinterlegen' }).click();
  await abgeglichen(page);
  await expect.poll(() => localRecord(page, 'gym', SUEDSTADT), { timeout: 20_000 }).not.toBeNull();
  await page.goto('/settings/gym');
  const schalter = page.getByRole('switch', { name: /Gym automatisch erkennen/ });
  await schalter.click();
  await page
    .getByRole('dialog', { name: 'Gym automatisch erkennen?' })
    .getByRole('button', { name: 'Zustimmen' })
    .click();
  await expect(schalter).toBeChecked();
  await page.goto('/');
  await expect(page.getByTestId('gym-chip')).toHaveText(/Kraftwerk Köln Südstadt/);
  await expect(page.getByRole('dialog', { name: 'Gym wählen' })).toBeHidden();
  expect(umkreis).toEqual([]);
  nachweis(
    info,
    'Mit Zustimmung: Standort des Anbieters ohne Rückfrage gesetzt, ohne Serveranfrage',
  );

  // Ohne Zustimmung
  const ohne = await neuePerson(browser, info);
  await simulateLocation(ohne.page, AT_SUEDSTADT);
  await ohne.page.goto(`/gyms/${EHRENFELD}`);
  await ohne.page.getByRole('button', { name: 'Als festes Gym hinterlegen' }).click();
  await abgeglichen(ohne.page);
  await ohne.page.goto('/');
  const chip = ohne.page.getByTestId('gym-chip');
  await expect(chip).toHaveText(/Kraftwerk Köln Ehrenfeld/);
  await chip.click();
  await ohne.page
    .getByRole('dialog', { name: 'Gym wählen' })
    .getByRole('button', { name: /Kraftwerk Köln Südstadt|Ohne Gym trainieren/ })
    .first()
    .click();
  await expect(chip).not.toHaveText(/Kraftwerk Köln Ehrenfeld/);
  expect(await geoCalls(ohne.page)).toBe(0);
  nachweis(
    info,
    'Ohne Zustimmung: festes Gym vorausgewählt, mit einem Tippen gewechselt, keine Standortabfrage',
  );
  await ohne.context.close();
});
