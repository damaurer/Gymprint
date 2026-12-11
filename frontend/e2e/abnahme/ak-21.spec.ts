import {
  abgeglichen,
  alleSaetzeErfassen,
  beispielprogramm,
  einheitMelden,
  expect,
  nachweis,
  neuePerson,
  test,
  trainingBeenden,
} from './abnahme';

/** Dienstag, 24. November 2026, 10 Uhr in Berlin. */
const DIENSTAG = new Date('2026-11-24T09:00:00Z');
/** Samstag derselben Woche. */
const SAMSTAG = new Date('2026-11-28T09:00:00Z');

/**
 * Abnahmekriterium 21: Wochenplan Mo/Mi/Fr, Montag ausgelassen, Dienstag trainiert: Die App schlägt „Tag A“ vor, der
 * Montag erscheint als verschoben, und die Woche zählt mit drei Trainings als erfüllt.
 */
test('AK 21: Montag ausgelassen, Dienstag Tag A, Woche erfüllt', async ({ browser }, info) => {
  const { page } = await neuePerson(browser, info);
  // Laufende Uhr ab Dienstag statt fester Zeit: Mit fester Uhr tragen alle Änderungen am Training denselben Zeitpunkt,
  // der Server verwirft gleich alte Stände (jüngster gewinnt), und die aufgeklappte Übung springt zurück
  await page.clock.install({ time: DIENSTAG });
  const programm = await beispielprogramm(page, [1, 3, 5]);
  const [tagA, tagB, tagC] = programm.days;

  // Dienstag: Vorschlag Tag A, Start von der Startseite
  await page.goto('/');
  await expect(page.getByTestId('home-quick-plan')).toHaveText(tagA!.label);
  nachweis(info, `Dienstag schlägt die App „${tagA!.label}“ vor`);
  await page.getByTestId('home-quick-start').click();
  await expect(page).toHaveURL(/\/workout/);
  await alleSaetzeErfassen(page);
  await trainingBeenden(page);
  await abgeglichen(page);

  await page.goto('/program');
  const woche = page.getByTestId('program-strip-day');
  await expect(woche.nth(0)).toHaveAttribute('data-state', 'moved');
  await expect(woche.nth(1)).toHaveAttribute('data-state', 'done');
  await expect(page.getByTestId('program-progress')).toContainText('1 von 3');
  nachweis(info, 'Montag im Kalender als verschoben, Dienstag erledigt');

  // Mittwoch und Freitag trainiert (über die Synchronisation wie von einem zweiten Gerät)
  await einheitMelden(page, tagB!, '2026-11-25T17:00:00Z');
  await einheitMelden(page, tagC!, '2026-11-27T17:00:00Z');
  await page.clock.setSystemTime(SAMSTAG);
  await page.goto('/program');
  await expect(page.getByTestId('program-progress')).toContainText('3 von 3', { timeout: 30_000 });
  await expect(woche.nth(0)).toHaveAttribute('data-state', 'moved');
  nachweis(info, 'Woche mit drei Trainings als vollständig erfüllt (3 von 3)');
});
