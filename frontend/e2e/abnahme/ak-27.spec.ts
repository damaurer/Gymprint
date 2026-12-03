import {
  abgeglichen,
  expect,
  geraetErfassen,
  gymAnlegen,
  nachweis,
  neuePerson,
  test,
} from './abnahme';

/**
 * Abnahmekriterium 27 (MVP): Ein Mitglied legt ein Gym an, erfasst eine Beinpresse von Hand und ordnet ihr zwei Übungen
 * zu. Ein zweites Mitglied findet sie in der Gerätesuche und übernimmt sie in ein anderes Gym, ohne Angaben erneut
 * einzugeben; beide Übungen gelten dort als ausführbar. „Leere Installation“: in der Abnahme auf staging mit frischer
 * Datenbank (docs/abnahme.md); hier mit eindeutigen Namen je Lauf.
 */
test('AK 27: Beinpresse von Hand, zweites Mitglied übernimmt sie, Übungen ausführbar', async ({
  browser,
}, info) => {
  const token = Date.now().toString(36);
  const geraet = `Beinpresse ${token}`;

  const a = await neuePerson(browser, info);
  await gymAnlegen(a.page, `Alphahalle ${token}`, `Aachen ${token}`);
  const uebungen = await geraetErfassen(a.page, geraet, /Maschine/, /Beinpresse/);
  await abgeglichen(a.page);
  nachweis(info, `Mitglied A: Beinpresse von Hand mit ${uebungen.join(' und ')}`);
  await a.context.close();

  const b = await neuePerson(browser, info);
  const gymB = await gymAnlegen(b.page, `Betahalle ${token}`, `Bonn ${token}`);
  await b.page.getByTestId('equipment-add').click();
  const sheet = b.page.getByRole('dialog');
  await sheet.getByRole('searchbox', { name: 'Gerät suchen' }).fill(token);
  const treffer = sheet
    .getByTestId('equipment-results')
    .getByRole('button', { name: new RegExp(geraet) });
  await expect(treffer).toContainText('2 Übungen');
  await treffer.click();
  await sheet.getByTestId('equipment-save').click();
  await expect(sheet).toBeHidden();
  await abgeglichen(b.page);
  nachweis(info, 'Mitglied B: in der Gerätesuche gefunden und in drei Eingaben übernommen');

  await b.page.goto(`/gyms/${gymB}`);
  await expect(b.page.getByTestId('gym-equipment-count')).toHaveText('1');
  const tab = b.page.getByRole('tab', { name: 'Ausführbare Übungen' });
  if (await tab.isVisible()) await tab.click();
  await expect(b.page.getByTestId('executable-search')).toBeVisible();
  for (const uebung of uebungen) {
    await b.page.getByTestId('executable-search').fill(uebung);
    await expect(
      b.page.getByTestId('executable-row').filter({ hasText: uebung }).first(),
    ).toContainText(`über ${geraet}`);
  }
  nachweis(info, 'Beide Übungen im Gym von B als ausführbar über die Beinpresse');
});
