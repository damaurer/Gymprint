import { readFile } from 'node:fs/promises';
import { join } from 'node:path';

import { syncedSeq } from '../fixtures';
import { expect, nachweis, neuePerson, test } from './abnahme';

/** Sicherung aus dem Export-Code von LOCALlift (#95). */
const SICHERUNG = join(
  __dirname,
  '../../../src/test/resources/importexport/localift/localift-backup-v2.json',
);

/** Abnahmekriterium 6: Ein LOCALlift-Backup zweimal importiert erzeugt keine doppelten Einträge. */
test('AK 6: LOCALlift-Sicherung zweimal importieren, keine Doppelten', async ({
  browser,
}, info) => {
  const { page } = await neuePerson(browser, info);
  await page.goto('/settings');
  await expect.poll(() => syncedSeq(page)).not.toBeNull();
  const datei = {
    name: 'localift-backup.json',
    mimeType: 'application/json',
    buffer: Buffer.from(await readFile(SICHERUNG, 'utf8')),
  };

  await page.getByTestId('settings-import-file').setInputFiles(datei);
  await expect(page.getByTestId('settings-import-source')).toContainText('LOCALlift-Sicherung');
  await expect(page.getByTestId('settings-import-preview')).toContainText('2 Pläne, 4 Einheiten');
  await page.getByTestId('settings-import-apply').click();
  await expect(page.getByTestId('settings-import-done')).toContainText('2 Pläne, 4 Einheiten');
  nachweis(info, 'Erster Import: 2 Pläne, 4 Einheiten');

  await page.getByTestId('settings-import-file').setInputFiles(datei);
  await expect(page.getByTestId('settings-import-preview')).toContainText(
    'Schon vorhanden: 2 Pläne, 4 Einheiten',
  );
  await expect(page.getByTestId('settings-import-apply')).toBeDisabled();
  nachweis(info, 'Zweiter Import: alles schon vorhanden, nichts zu übernehmen');

  await page.goto('/history');
  await expect(page.getByTestId('history-entry')).toHaveCount(4, { timeout: 30_000 });
  await page.goto('/plans');
  await expect(page.getByTestId('plan-list').getByRole('link', { name: / starten$/ })).toHaveCount(
    2,
  );
  nachweis(info, 'Historie mit 4 Einheiten und 2 Pläne, keine doppelten Einträge');
});
