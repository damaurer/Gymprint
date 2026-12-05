import { keycloakAdmin, localDatabases } from '../fixtures';
import { api, expect, nachweis, neuePerson, test } from './abnahme';

/**
 * Abnahmekriterium 7: Nach der Kontolöschung sind in der Datenbank und in Keycloak keine Daten der Person mehr
 * vorhanden. Die Oberfläche, die Sitzung und Keycloak prüft dieser Ablauf; dass in keiner Tabelle mit `owner_id`
 * Zeilen bleiben, prüft `AccountDeletionIT` im selben nächtlichen Lauf (docs/abnahme.md).
 */
test('AK 7: Kontolöschung entfernt Daten in Gymprint und Keycloak', async ({ browser }, info) => {
  const { page } = await neuePerson(browser, info);
  await page.goto('/');
  const konto = await api<{ login: string; id: string }>(page, 'GET', '/api/account');
  expect(konto.status).toBe(200);
  const benutzername = konto.json.login;

  await page.goto('/settings');
  await page.getByTestId('settings-delete-account').click();
  await page.getByRole('dialog').getByRole('button', { name: 'Weiter' }).click();
  const letzte = page.getByRole('dialog', { name: 'Letzte Bestätigung' });
  await letzte.getByRole('textbox').fill('LÖSCHEN');
  await letzte.getByRole('button', { name: 'Endgültig löschen' }).click();
  await page.waitForURL((url) => url.pathname === '/welcome');
  nachweis(info, 'Konto nach doppelter Bestätigung gelöscht');

  expect(await localDatabases(page)).toEqual([]);
  expect((await page.request.get('/api/account')).status()).toBe(401);
  const { api: keycloak, users } = await keycloakAdmin();
  const uebrig = (await (
    await keycloak.get(users, { params: { username: benutzername, exact: 'true' } })
  ).json()) as unknown[];
  expect(uebrig).toEqual([]);
  await keycloak.dispose();
  nachweis(info, 'Keine lokale Datenbank, Sitzung ungültig, kein Benutzer in Keycloak');
});
