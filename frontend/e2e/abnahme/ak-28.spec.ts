import { api, expect, nachweis, neuePerson, nurMitAnbieter, test, trainerFragen } from './abnahme';

/**
 * Abnahmekriterium 28: Der Trainer findet eine Übung, die nicht in der Bibliothek steht, im Web, zeigt eine Vorschau mit
 * Quellenlinks und legt sie nach Bestätigung mit „vom Trainer ergänzt, ungeprüft“ an, verwendbar in einem Plan; bei
 * einer erfundenen Bezeichnung legt er nichts an. Braucht die Websuche der Umgebung (`gymprint.ai.web-search.url`).
 */
test('AK 28: Übung aus dem Web mit Quellen, erfundene legt nichts an @ki', async ({
  browser,
  kiModus,
}, info) => {
  nurMitAnbieter(kiModus, info, ['ExerciseWebSearchIT (AK 28)']);
  const { page } = await neuePerson(browser, info);
  const vorher = await api<{ exercises: unknown[] }>(page, 'GET', '/api/exercises/library');

  await trainerFragen(page, 'Kennst du Jefferson Curls? Ich möchte sie in meinen Plan aufnehmen.');
  const karte = page.getByTestId('exercise-proposal').last();
  await expect(karte).toBeVisible();
  const quellen = karte.getByRole('link');
  expect(await quellen.count()).toBeGreaterThanOrEqual(2);
  for (const link of await quellen.all())
    expect(await link.getAttribute('href')).toMatch(/^https:\/\//);
  nachweis(info, 'Vorschau mit mindestens zwei Quellenlinks');
  await karte
    .getByRole('button', { name: /Übernehmen|Anlegen|Bestätigen/ })
    .first()
    .click();
  await expect(karte.getByTestId('exercise-proposal-state')).toContainText(/angelegt|übernommen/i);

  await page.goto('/exercises');
  await page.getByRole('searchbox', { name: 'Übungen suchen' }).fill('Jefferson');
  await expect(page.getByTestId('exercise-list')).toContainText(/vom Trainer ergänzt/i);
  nachweis(info, 'Übung mit „vom Trainer ergänzt, ungeprüft“ in der Bibliothek, im Plan wählbar');

  // Erfundene Bezeichnung
  const anzahl = (await api<{ exercises: unknown[] }>(page, 'GET', '/api/exercises/library')).json
    .exercises.length;
  await trainerFragen(
    page,
    'Kennst du Quarkbrett Wuchten? Nimm die Übung bitte in meinen Plan auf.',
  );
  await expect(page.getByTestId('exercise-proposal')).toHaveCount(1);
  const danach = (await api<{ exercises: unknown[] }>(page, 'GET', '/api/exercises/library')).json
    .exercises.length;
  expect(danach).toBe(anzahl);
  expect(anzahl).toBe(vorher.json.exercises.length + 1);
  nachweis(info, 'Erfundene Bezeichnung: keine Vorschau, keine neue Übung');
});
