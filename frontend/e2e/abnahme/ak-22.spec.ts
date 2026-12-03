import {
  alleSaetzeErfassen,
  api,
  bibliothekLaden,
  expect,
  nachweis,
  neuePerson,
  planAnlegen,
  test,
  trainingBeenden,
  trainingStarten,
} from './abnahme';

/**
 * Abnahmekriterium 22: Nach dem Training zeigt die Zusammenfassung Dauer (aktiv und Pause), Planerfüllung, neue
 * Bestleistungen und den Vergleich zum letzten gleichen Trainingstag; die Statistik zeigt die Werte im Diagramm der
 * Woche.
 */
test('AK 22: Zusammenfassung nach dem Training und Wochendiagramm', async ({ browser }, info) => {
  const { page } = await neuePerson(browser, info);
  await bibliothekLaden(page);
  const plan = await planAnlegen(page, ['Bankdrücken']);

  // Erstes Training nach Plan
  await trainingStarten(page, plan);
  await alleSaetzeErfassen(page);
  await trainingBeenden(page);
  await expect(page.getByTestId('result-first')).toBeVisible();

  // Gleicher Trainingstag, eine Wiederholung mehr je Satz
  await trainingStarten(page, plan);
  await page.getByTestId('active-set').getByRole('button', { name: '+1 Wdh.' }).click();
  await alleSaetzeErfassen(page);
  await trainingBeenden(page);
  const zeiten = page.getByTestId('result-times');
  await expect(zeiten).toContainText('aktiv');
  await expect(zeiten).toContainText('Pausen');
  await expect(page.getByTestId('result-fulfillment')).toHaveText(/\d+\s*%/);
  await expect(page.getByTestId('result-record').first()).toBeVisible();
  const vergleich = page.getByTestId('result-comparison');
  await expect(vergleich).toContainText('Bankdrücken');
  await expect(vergleich).toContainText('mehr');
  await expect(page.getByTestId('result-local')).toBeHidden({ timeout: 30_000 });
  nachweis(
    info,
    'Zusammenfassung: aktiv und Pausen, Planerfüllung, neue Bestleistung, Vergleich zum letzten Mal',
  );

  // Statistik: Diagramme zeigt sie ab zwei Wochen mit Training; dafür eine Einheit der Vorwoche
  const vorwoche = new Date(Date.now() - 7 * 86_400_000).toISOString();
  const gemeldet = await api<{ results: { status: string }[] }>(page, 'POST', '/api/sync/push', {
    operations: [
      {
        idempotencyKey: crypto.randomUUID(),
        entity: 'workout-session',
        id: crypto.randomUUID(),
        op: 'CREATE',
        clientTs: new Date().toISOString(),
        patch: {
          planName: 'Vorwoche',
          startedAt: vorwoche,
          endedAt: new Date(Date.parse(vorwoche) + 3_600_000).toISOString(),
          exercises: [],
        },
      },
    ],
  });
  expect(gemeldet.json.results[0]?.status).toBe('APPLIED');
  await page.goto('/statistics');
  await expect(page.getByTestId('kpi-sessions')).toContainText('3', { timeout: 30_000 });
  const haeufigkeit = page.getByTestId('card-frequency');
  await expect(haeufigkeit.getByRole('img')).toBeVisible();
  await haeufigkeit.getByRole('button', { name: 'Als Tabelle' }).click();
  await expect(haeufigkeit.locator('gp-data-table')).toContainText('KW');
  const kw = page.evaluate(() => {
    const d = new Date();
    const t = new Date(Date.UTC(d.getFullYear(), d.getMonth(), d.getDate()));
    t.setUTCDate(t.getUTCDate() + 4 - (t.getUTCDay() || 7));
    return Math.ceil(((t.getTime() - Date.UTC(t.getUTCFullYear(), 0, 1)) / 86_400_000 + 1) / 7);
  });
  await expect(haeufigkeit.locator('gp-data-table')).toContainText(`KW ${await kw}`);
  nachweis(info, 'Statistik: zwei Trainings im Diagramm der aktuellen Woche');
});
