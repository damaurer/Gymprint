import { localRecord } from '../fixtures';
import {
  abgeglichen,
  bibliothek,
  bibliothekLaden,
  expect,
  nachweis,
  neuePerson,
  nurMitAnbieter,
  test,
  trainerFragen,
} from './abnahme';

/**
 * Abnahmekriterium 3: „Erstelle mir einen Push-Tag für Muskelaufbau mit Kurzhanteln“ ergibt einen gespeicherten Plan
 * mit 5 Übungen, die in der Bibliothek existieren, mit Kurzhanteln ausführbar sind und Brust, Schultern und Trizeps
 * abdecken. Deterministische Prüfungen statt Textvergleich.
 */
test('AK 3: Push-Tag mit Kurzhanteln vom Trainer @ki', async ({ browser, kiModus }, info) => {
  nurMitAnbieter(kiModus, info, ['CoachToolsIT (AK 3)', 'AgentLoopIT', 'coach.e2e.ts']);
  const { page } = await neuePerson(browser, info);
  await bibliothekLaden(page);
  await trainerFragen(page, 'Erstelle mir einen Push-Tag für Muskelaufbau mit Kurzhanteln');
  const chip = page.getByRole('link', { name: /Trainingsplan erstellt/ }).last();
  await expect(chip).toBeVisible();
  const planId = (await chip.getAttribute('href'))!.split('/').at(-1)!;
  await abgeglichen(page);
  await page.goto(`/plans/${planId}`);
  await expect.poll(() => localRecord(page, 'plan', planId), { timeout: 30_000 }).not.toBeNull();
  const plan = (await localRecord(page, 'plan', planId)) as {
    exercises: { exerciseId: string }[];
  };
  const uebungen = await bibliothek(page);

  expect(plan.exercises).toHaveLength(5);
  const gefunden = plan.exercises.map((item) => uebungen.get(item.exerciseId));
  expect(gefunden.every((exercise) => exercise !== undefined)).toBe(true);
  nachweis(info, `5 Übungen, alle in der Bibliothek: ${gefunden.map((e) => e!.nameDe).join(', ')}`);
  // Mit Kurzhanteln ausführbar: Kurzhantel oder ohne Gerät
  for (const exercise of gefunden)
    expect(['dumbbell', 'bodyweight']).toContain(exercise!.equipment);
  nachweis(info, 'Alle Übungen mit Kurzhanteln (oder ohne Gerät) ausführbar');
  const muskeln = new Set(gefunden.flatMap((exercise) => exercise!.muscleGroups));
  expect(muskeln.has('chest') || muskeln.has('upper_chest')).toBe(true);
  expect(['front_delts', 'side_delts', 'rear_delts'].some((m) => muskeln.has(m))).toBe(true);
  expect(muskeln.has('triceps')).toBe(true);
  nachweis(info, 'Brust, Schultern und Trizeps abgedeckt');
});
