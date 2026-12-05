import { localRecord } from '../fixtures';
import {
  abgeglichen,
  api,
  beispielprogramm,
  bibliothek,
  expect,
  nachweis,
  neuePerson,
  test,
} from './abnahme';

/**
 * Abnahmekriterium 10: Ein Austausch wird abgelehnt, der Rest angenommen; im aktiven Programm stehen danach die neuen
 * und die eine bisherige Übung, und der abgelehnte Austausch erscheint im nächsten regulären Vorschlag nicht erneut.
 * Der Vorschlag kommt hier aus den Entwicklungsdaten (ein Austausch an Tag A, eine Steigerung an Tag C, ohne Modell);
 * drei Austausche und „nicht erneut vorgeschlagen“ prüft `ProgramProposalDecisionIT` (AK 10).
 */
test('AK 10: Austausch ablehnen, Rest annehmen', async ({ browser }, info) => {
  const { page } = await neuePerson(browser, info);
  const programm = await beispielprogramm(page, [1, 3, 5]);
  const vorschlag = await api(page, 'POST', '/api/dev/program/proposal');
  expect(vorschlag.status).toBe(200);
  await abgeglichen(page);

  await page.goto('/');
  const karte = page.getByTestId('program-proposal-open');
  await expect(karte).toBeVisible({ timeout: 30_000 });
  await karte.getByRole('link', { name: 'Ansehen' }).click();
  await expect(page.getByTestId('proposal-counts')).toContainText('1 ersetzt');
  const uebungen = [...(await bibliothek(page)).values()];
  const name = (slug: string) => uebungen.find((exercise) => exercise.slug === slug)!.nameDe;
  // Tag A: den Austausch nicht übernehmen (bisherige Übung behalten), die Steigerung an Tag C annehmen
  const austausch = page.getByTestId('proposal-change');
  await expect(austausch).toHaveCount(1);
  await austausch.getByTestId('proposal-keep').click();
  await expect(austausch.getByTestId('proposal-keep')).toHaveAttribute('aria-pressed', 'true');
  await page.getByRole('button', { name: '1 von 2 Änderungen annehmen' }).click();
  await expect(page.getByText('Teilweise angenommen.')).toBeVisible();
  await expect(page).toHaveURL(/\/program$/);
  nachweis(info, 'Austausch an Tag A abgelehnt (behalten), Steigerung an Tag C angenommen');

  await abgeglichen(page);
  const planA = async () => {
    const plan = (await localRecord(page, 'plan', programm.days[0]!.planId)) as {
      exercises: { exerciseId: string }[];
    } | null;
    return (
      plan?.exercises.map((item) => uebungen.find((e) => e.id === item.exerciseId)?.slug) ?? []
    );
  };
  await expect.poll(planA, { timeout: 30_000 }).toContain('ex-dips');
  expect(await planA()).not.toContain('ex-deficit-push-ups');
  nachweis(
    info,
    `Aktives Programm: an Tag A die bisherige Übung ${name('ex-dips')}, kein abgelehnter Austausch`,
  );
});
