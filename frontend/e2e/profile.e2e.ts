import { expect, test } from './fixtures';
import { person, synced } from './sessions';

/**
 * Fitnessprofil (#105): Abschnitte mit „keine Angabe“, Bearbeiten im Sheet, Gesundheitsangaben erst nach Zustimmung
 * (online), Körperdaten mit Verlauf, Widerruf mit „auch löschen“ und eine Änderung offline auf dem ersten Gerät, die
 * nach dem Abgleich auf dem zweiten erscheint (Abnahmekriterium). Einstieg über Einstellungen → „Fitnessprofil“.
 */
test.describe('Fitnessprofil (#105)', () => {
  test('füllt Abschnitte, stimmt Gesundheitsangaben zu, trägt Körperdaten ein und widerruft', async ({
    browser,
  }, info) => {
    const { page } = await person(browser, info);
    await page.goto('/settings');
    await page.getByTestId('settings-profile').click();
    await expect(page).toHaveURL(/\/profile$/);
    await expect(page.getByTestId('profile-section-goal')).toContainText('keine Angabe');
    await expect(
      page.getByTestId('profile-section-limitations').getByTestId('profile-locked'),
    ).toBeVisible();

    // Ziel und Verfügbarkeit
    await page.getByRole('button', { name: 'Ziel bearbeiten' }).click();
    let sheet = page.getByRole('dialog', { name: 'Ziel' });
    await sheet
      .getByRole('group', { name: 'Hauptziel' })
      .getByRole('button', { name: 'Kraft' })
      .click();
    await sheet.getByTestId('profile-sheet-save').click();
    await expect(sheet).toBeHidden();
    await expect(page.getByTestId('profile-section-goal')).toContainText('Kraft');

    await page.getByRole('button', { name: 'Verfügbarkeit bearbeiten' }).click();
    sheet = page.getByRole('dialog', { name: 'Verfügbarkeit' });
    await sheet.getByLabel('Trainingstage pro Woche').fill('3');
    await sheet.getByLabel('Minuten je Einheit').fill('60');
    await sheet.getByTestId('profile-sheet-save').click();
    await expect(page.getByTestId('profile-section-availability')).toContainText(
      '3 × pro Woche, je 60 min',
    );

    // Zustimmung (online), dann Einschränkungen und Körperdaten
    await page.getByRole('switch', { name: /Gesundheitsangaben verwenden/ }).check();
    await expect(page.getByTestId('profile-consent')).toContainText('Eingewilligt am');
    await page.getByRole('button', { name: 'Einschränkungen bearbeiten' }).click();
    sheet = page.getByRole('dialog', { name: 'Einschränkungen' });
    await sheet.getByRole('button', { name: 'Knie links' }).click();
    await sheet.getByLabel('Beschreibung').fill('Keine tiefen Sprünge');
    await sheet.getByTestId('profile-sheet-save').click();
    await expect(page.getByTestId('profile-section-limitations')).toContainText('Knie links');

    for (const weight of ['82.5', '81.9']) {
      await page.getByTestId('profile-add-measurement').click();
      sheet = page.getByRole('dialog', { name: 'Messung' });
      if (weight === '82.5') {
        const yesterday = new Date(Date.now() - 86_400_000).toLocaleDateString('sv');
        await sheet.getByTestId('profile-measurement-date').fill(yesterday);
      }
      await sheet.getByTestId('profile-measurement-weight').fill(weight);
      await sheet.getByTestId('profile-measurement-save').click();
      await expect(sheet).toBeHidden();
    }
    await expect(page.getByTestId('profile-section-body')).toContainText('81,9 kg');
    await expect(page.getByTestId('body-chart')).toBeVisible();
    await synced(page);
    await expect(page.getByText('Gespeichert')).toHaveCount(0, { timeout: 10_000 });
    await page.screenshot({ path: info.outputPath('fitnessprofil.png'), fullPage: true });

    // Widerruf mit Löschen: Gesundheitsangaben gesperrt und nach dem Abgleich weg
    await page.getByRole('switch', { name: /Gesundheitsangaben verwenden/ }).uncheck();
    await page.getByTestId('profile-revoke-purge').click();
    await expect(
      page.getByTestId('profile-section-limitations').getByTestId('profile-locked'),
    ).toBeVisible();
    await synced(page);
    await page.reload();
    await expect(page.getByTestId('profile-section-limitations')).not.toContainText('Knie links');
    await expect(page.getByTestId('profile-section-goal')).toContainText('Kraft');
    await page.context().close();
  });

  test('eine Änderung offline auf einem Gerät erscheint nach dem Abgleich auf dem zweiten', async ({
    browser,
  }, info) => {
    const { page: first, device } = await person(browser, info);
    const secondContext = await device();
    const second = await secondContext.newPage();
    for (const page of [first, second]) {
      await page.goto('/profile');
      await expect(page.getByTestId('profile-section-experience')).toContainText('keine Angabe');
      await synced(page);
    }

    await first.context().setOffline(true);
    await first.getByRole('button', { name: 'Erfahrung bearbeiten' }).click();
    const sheet = first.getByRole('dialog', { name: 'Erfahrung' });
    await sheet.getByRole('button', { name: 'Fortgeschritten' }).click();
    await sheet.getByLabel('Trainingsjahre').fill('4');
    await sheet.getByTestId('profile-sheet-save').click();
    await expect(first.getByTestId('profile-section-experience')).toContainText('4 Jahre Training');
    // Offline lässt sich nicht zustimmen
    await expect(
      first.getByRole('switch', { name: /Gesundheitsangaben verwenden/ }),
    ).toBeDisabled();

    await first.context().setOffline(false);
    await synced(first);
    await synced(second);
    await second.reload();
    await expect(second.getByTestId('profile-section-experience')).toContainText('Fortgeschritten');
    await expect(second.getByTestId('profile-section-experience')).toContainText(
      '4 Jahre Training',
    );

    await secondContext.close();
    await first.context().close();
  });
});
