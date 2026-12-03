import {
  bibliothekLaden,
  expect,
  nachweis,
  neuePerson,
  planAnlegen,
  test,
  trainingStarten,
} from './abnahme';

/**
 * Abnahmekriterium 18: Ein planmäßiger Satz braucht genau ein Tippen. Gezählt werden alle Zeigerereignisse zwischen
 * zwei Sätzen; die Bestätigung erscheint im nächsten Frame (Ziel unter 100 ms auf dem Smartphone).
 */
test('AK 18: planmäßiger Satz mit genau einem Tippen', async ({ browser }, info) => {
  const { page } = await neuePerson(browser, info);
  await bibliothekLaden(page);
  const plan = await planAnlegen(page, ['Bankdrücken']);
  await trainingStarten(page, plan);
  await page.evaluate(() => {
    const state = window as unknown as { __gpTaps: number };
    state.__gpTaps = 0;
    document.addEventListener('pointerdown', () => (state.__gpTaps += 1), { capture: true });
  });
  const fortschritt = page.getByRole('progressbar', { name: 'Fortschritt' });
  for (let satz = 1; satz <= 3; satz++) {
    // Der Hinweis „Ohne Gym“ liegt nicht über der Daumenzone; trotzdem nur der Satz-Knopf
    await page.getByTestId('complete-set').click();
    await expect(page.getByTestId('confirm-band')).toContainText(`Satz ${satz}`);
    await expect(fortschritt).toHaveAttribute('aria-valuetext', `${satz} von 3 Sätzen`);
  }
  const taps = await page.evaluate(() => (window as unknown as { __gpTaps: number }).__gpTaps);
  expect(taps).toBe(3);
  nachweis(info, 'Drei planmäßige Sätze mit genau drei Tippern erfasst');
});
