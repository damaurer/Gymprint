import { abgeglichen, api, expect, nachweis, neuePerson, test } from './abnahme';

/**
 * Abnahmekriterium 26: Ein Homegym erscheint nicht in der Gym-Suche anderer. Über einen Link nutzt ein zweites Mitglied
 * es mit und erhält ein dazu passendes Programm; nach Widerruf des Links und Beenden des Zugriffs ist es für das zweite
 * Mitglied nicht mehr sichtbar. Das Programm selbst erstellt der KI-Agent: in `abnahme` prüft der Ablauf, dass das
 * Homegym für den Vorschlag wählbar ist (Inhalt: `ProgramProposalIT` mit `ReplayChatModel`), in `abnahme-ki` entsteht
 * der Vorschlag beim echten Anbieter.
 */
test('AK 26: Homegym unsichtbar, Mitnutzung per Link mit Programm, Widerruf @ki', async ({
  browser,
  kiModus,
}, info) => {
  test.slow();
  const name = `Keller ${Date.now().toString(36)}`;

  // A: Homegym anlegen
  const a = await neuePerson(browser, info);
  await a.page.goto('/gyms');
  await a.page.getByTestId('homegym-add').click();
  const anlegen = a.page.getByRole('dialog', { name: 'Homegym anlegen' });
  await anlegen.getByTestId('homegym-name').fill(name);
  await anlegen.getByTestId('homegym-create').click();
  await expect(a.page).toHaveURL(/\/gyms\/[0-9a-f-]+\/setup$/);
  const gymId = a.page.url().split('/').at(-2)!;
  await abgeglichen(a.page);

  // B sucht es vergeblich
  const b = await neuePerson(browser, info);
  await b.page.goto('/gyms');
  await b.page.getByTestId('gym-search').fill(name);
  await expect(b.page.getByText(/Kein Gym gefunden/)).toBeVisible();
  const direkt = await api(b.page, 'GET', `/api/gyms/${gymId}`);
  expect(direkt.status).toBe(404);
  nachweis(info, 'Homegym nicht in der Suche anderer, direkter Abruf 404');

  // A teilt per Link
  await a.page.goto(`/gyms/${gymId}`);
  await a.page.getByTestId('gym-share').click();
  const teilen = a.page.getByRole('dialog', { name: 'Homegym teilen' });
  await teilen.getByTestId('gym-share-create').click();
  const link = await teilen.getByTestId('gym-share-link').inputValue();
  await a.page.keyboard.press('Escape');
  await abgeglichen(a.page);

  // B nutzt mit und kann es für einen Programmvorschlag wählen
  await b.page.goto(new URL(link).pathname);
  await expect(b.page.getByTestId('shared-gym-name')).toHaveText(name);
  await b.page.getByTestId('shared-gym-join').click();
  await expect(b.page).toHaveURL(new RegExp(`/gyms/${gymId}$`));
  await abgeglichen(b.page);
  // Gyms für den Programmvorschlag (dieselbe Abfrage wie das Sheet „Programm erstellen lassen“)
  const wahl = await api<{ options: { gymId: string; name: string }[] }>(
    b.page,
    'GET',
    '/api/program/proposals/gyms',
  );
  expect(wahl.json.options.map((option) => option.gymId)).toContain(gymId);
  nachweis(info, 'B nutzt das Homegym über den Link mit; es ist für den Programmvorschlag wählbar');
  if (kiModus === 'anbieter') {
    const start = await api(b.page, 'POST', '/api/program/proposals', { gymId, source: 'manual' });
    expect(start.status).toBe(202);
    await b.page.goto('/');
    const karte = b.page.getByTestId('program-proposal-open');
    await expect(karte).toBeVisible({ timeout: 300_000 });
    await karte.getByRole('link', { name: 'Ansehen' }).click();
    await expect(b.page.getByTestId('proposal-counts')).toBeVisible();
    nachweis(info, 'Echter Anbieter: Programmvorschlag für das Homegym erstellt');
  }

  // A widerruft den Link und beendet den Zugriff
  await a.page.reload();
  await a.page.getByTestId('gym-share').click();
  const wieder = a.page.getByRole('dialog', { name: 'Homegym teilen' });
  await wieder.getByTestId('gym-share-revoke').first().click();
  const rueckfrage = a.page
    .getByRole('dialog')
    .filter({ hasText: /widerrufen/i })
    .last();
  if (
    await rueckfrage
      .getByRole('button', { name: /Widerrufen/ })
      .isVisible()
      .catch(() => false)
  )
    await rueckfrage.getByRole('button', { name: /Widerrufen/ }).click();
  await wieder.getByTestId('gym-share-end').click();
  await a.page
    .getByRole('dialog', { name: 'Zugriff für alle beenden?' })
    .getByRole('button', { name: 'Beenden' })
    .click();
  await expect(wieder.getByTestId('gym-share-members')).toContainText('Noch niemand');
  nachweis(info, 'A hat den Link widerrufen und den Zugriff beendet');

  // B sieht das Homegym nicht mehr, auch nicht zur Auswahl
  const danach = await api<{ options: { gymId: string }[] }>(
    b.page,
    'GET',
    '/api/program/proposals/gyms',
  );
  expect(danach.json.options.map((option) => option.gymId)).not.toContain(gymId);
  await b.page.goto('/gyms');
  await abgeglichen(b.page);
  await expect(b.page.getByTestId('ended-homegym')).toContainText(name, { timeout: 30_000 });
  expect((await api(b.page, 'GET', `/api/gyms/${gymId}`)).status).toBe(404);
  await b.page.goto(new URL(link).pathname);
  await expect(b.page.getByTestId('shared-gym-join')).toHaveCount(0);
  nachweis(info, 'Für B nicht mehr sichtbar (404), der Link funktioniert nicht mehr');
});
