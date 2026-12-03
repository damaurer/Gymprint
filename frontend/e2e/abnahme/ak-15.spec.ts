import {
  alleSaetzeErfassen,
  bibliothekLaden,
  expect,
  nachweis,
  neuePerson,
  planAnlegen,
  test,
  trainingBeenden,
  trainingStarten,
} from './abnahme';

/** Abnahmekriterium 15: Ein Training nach Plan lässt sich ohne Gym starten und abschließen, mit Hinweis. */
test('AK 15: Training ohne Gym mit Hinweis', async ({ browser }, info) => {
  const { page } = await neuePerson(browser, info);
  await bibliothekLaden(page);
  const plan = await planAnlegen(page, ['Bankdrücken', 'Kniebeuge']);
  await trainingStarten(page, plan);
  const hinweis = page.getByTestId('training-notice');
  await expect(hinweis).toContainText('Ohne Gym: Ausführbarkeit nicht geprüft');
  await expect(page.getByTestId('gym-chip')).toHaveText(/Ohne Gym/);
  nachweis(info, 'Hinweis „Ohne Gym: Ausführbarkeit nicht geprüft“ beim Start');
  await hinweis.getByRole('button', { name: 'Verstanden' }).click();
  await alleSaetzeErfassen(page);
  await trainingBeenden(page);
  await expect(page.getByText('Training gespeichert')).toBeVisible();
  nachweis(info, 'Training ohne Gym abgeschlossen und gespeichert');
});
