import { abgeglichen, expect, nachweis, neuePerson, test } from './abnahme';

/**
 * Abnahmekriterium 12 (Ausbaustufe 2, #135): Eine Person richtet auf dem Smartphone ein neues Gym aus der Vorlage
 * „typisches Fitnessstudio“ in unter fünf Minuten ein, ohne Gewichtsbereiche von Hand einzugeben. Bis ein Hersteller
 * zusagt, ist die Vorlage der Normalfall (ADR 0103); die Gewichtsbereiche kommen aus den Gerätetypen (ADR 0107).
 * Die Messung mit einer realen Person steht im manuellen Teil von docs/abnahme.md.
 */
test('AK 12: Gym aus der Vorlage „typisches Fitnessstudio“ in unter fünf Minuten', async ({
  browser,
}, info) => {
  test.slow();
  const { page } = await neuePerson(browser, info);
  const token = Date.now().toString(36);
  const start = Date.now();
  let eingaben = 0;

  await page.goto('/gyms/new');
  await page.getByRole('textbox', { name: /^Name/ }).fill(`Vorlagenstudio ${token}`);
  await page.getByRole('textbox', { name: /^Ort/ }).fill(`Köln ${token}`);
  await page.getByTestId('gym-next').click();
  await expect(page).toHaveURL(/\/gyms\/[0-9a-f-]{36}\/manufacturers$/);
  await page.getByTestId('makers-unknown').click();
  await page.getByRole('button', { name: /Typisches Fitnessstudio/ }).click();
  await expect(page).toHaveURL(/\/stock\?template=tpl-typical-gym$/);
  await expect(page.getByTestId('stock-count')).toContainText('0 Geräte ausgewählt');

  // Abhaken: jede Zeile genau ein Tippen; Anzahl bleibt beim Vorschlag, kein Gewichtsfeld wird angefasst
  const zeilen = page.locator('[data-testid^="stock-tpl-typical-gym:"]');
  const anzahl = await zeilen.count();
  expect(anzahl).toBeGreaterThanOrEqual(30);
  for (let i = 0; i < anzahl; i++) {
    await zeilen.nth(i).check();
    eingaben++;
  }
  await expect(page.getByTestId('stock-count')).toContainText(`${anzahl} Geräte ausgewählt`);
  const zaehler = (await page.getByTestId('stock-count').innerText()).match(/(\d+) Übungen/);
  expect(Number(zaehler?.[1])).toBeGreaterThan(100);
  nachweis(info, `${anzahl} Gerätetypen abgehakt, ${zaehler?.[1]} Übungen ausführbar`);

  await page.getByTestId('stock-done').click();
  eingaben++;
  await page
    .getByRole('dialog')
    .getByRole('button', { name: 'Als festes Gym hinterlegen' })
    .click();
  eingaben++;
  await expect(page).toHaveURL(/\/gyms\/[0-9a-f-]{36}$/);
  await abgeglichen(page);

  const dauer = (Date.now() - start) / 1000;
  expect(dauer).toBeLessThan(300);
  nachweis(
    info,
    `Eingerichtet in ${Math.round(dauer)} s mit ${eingaben} Eingaben nach Name und Ort`,
  );

  // Gewichtsbereiche aus den Gerätetypen, nicht von Hand
  await expect(page.getByTestId('gym-page')).toContainText(/\d+(,\d+)?–\d+ kg/);
  nachweis(info, 'Gewichtsbereiche aus den Gerätetypen übernommen');
});
