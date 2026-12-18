import { type Page } from '@playwright/test';

import {
  expect,
  expectAccessible,
  localRecord,
  secondDevice,
  signedIn,
  test,
  waitForServiceWorker,
} from './fixtures';

test.use(signedIn);

/** Spiegel der Bibliothek laden, damit die Übungsauswahl auch offline sucht. */
async function mirrorLibrary(page: Page): Promise<void> {
  await page.goto('/exercises');
  await expect(page.getByTestId('exercise-count')).toHaveText(/\d\.\d{3} Übungen/, {
    timeout: 30_000,
  });
}

/** Wählt in der Übungsauswahl je Suchbegriff den ersten Treffer. */
async function pickExercises(page: Page, queries: string[]): Promise<void> {
  await page.getByTestId('plan-add-exercise').click();
  const sheet = page.getByRole('dialog', { name: 'Übung hinzufügen' });
  for (const query of queries) {
    await sheet.getByRole('searchbox', { name: 'Übungen suchen' }).fill(query);
    await sheet.getByTestId('picker-list').getByTestId('picker-row').first().click();
  }
  await expect(sheet.getByTestId('picker-count')).toHaveText(
    queries.length === 1 ? '1 Übung ausgewählt' : `${queries.length} Übungen ausgewählt`,
  );
  await sheet.getByTestId('picker-done').click();
  await expect(sheet).toBeHidden();
}

function exerciseNames(page: Page) {
  return page.getByTestId('plan-exercise-list').locator('.name');
}

test.describe('Trainingspläne', () => {
  test('legt offline einen Plan mit drei Übungen in zwei Schritten an, das zweite Gerät sieht ihn', async ({
    page,
    context,
    browser,
  }) => {
    const name = `Flugmodus ${Date.now().toString(36)} ${test.info().project.name}`;
    await mirrorLibrary(page);
    await waitForServiceWorker(page);
    await page.goto('/plans');
    await context.setOffline(true);
    await expect(page.getByText('Offline – alles außer KI verfügbar')).toBeVisible();

    await page
      .getByRole('link', { name: /Neuer Plan|Ersten Plan erstellen|Plan selbst erstellen/ })
      .first()
      .click();
    await expect(page).toHaveURL(/\/plans\/new$/);
    // Schritt 2 ist gesperrt, bis der Plan einen Namen hat
    await expect(page.getByTestId('plan-locked')).toBeVisible();
    await page.getByTestId('plan-name').fill(name);
    await page.getByRole('button', { name: 'Ganzkörper' }).click();
    await page.getByTestId('plan-next').click();
    await expect(page).toHaveURL(/\/plans\/[0-9a-f-]{36}$/);

    await pickExercises(page, ['Kniebeuge', 'Bankdrücken', 'Klimmzug']);
    await expect(exerciseNames(page)).toHaveCount(3);
    await expect(page.getByTestId('plan-duration')).toContainText('ca.');
    await page.getByTestId('plan-save').click();
    await expect(page).toHaveURL(/\/plans$/);
    const card = page.getByTestId('plan-list').getByRole('listitem').filter({ hasText: name });
    await expect(card).toContainText('3 Übungen');
    await expect(card).toContainText('Ganzkörper');

    // Wieder online: Gerät B sieht den Plan mit denselben drei Übungen
    await context.setOffline(false);
    const deviceB = await secondDevice(browser);
    const pageB = await deviceB.newPage();
    await pageB.goto('/plans');
    const cardB = pageB.getByTestId('plan-list').getByRole('listitem').filter({ hasText: name });
    await expect(cardB).toContainText('3 Übungen', { timeout: 30_000 });
    await deviceB.close();
  });

  test('sortiert per Tastatur, entfernt mit Rückgängig, dupliziert und löscht mit Rückfrage', async ({
    page,
  }) => {
    const name = `Tastatur ${Date.now().toString(36)} ${test.info().project.name}`;
    await mirrorLibrary(page);
    await page.goto('/plans/new');
    await page.getByTestId('plan-name').fill(name);
    await page.getByTestId('plan-next').click();
    await expect(page).toHaveURL(/\/plans\/[0-9a-f-]{36}$/);
    await pickExercises(page, ['Kniebeuge', 'Bankdrücken', 'Klimmzug']);
    const before = await exerciseNames(page).allTextContents();

    // Ziehgriff der ersten Übung: Pfeil runter verschiebt, der Fokus bleibt am Griff
    const handle = page.getByRole('button', { name: /verschieben, Position 1 von 3/ });
    await handle.focus();
    await page.keyboard.press('ArrowDown');
    await expect(exerciseNames(page)).toHaveText([before[1]!, before[0]!, before[2]!]);
    await expect(page.locator(':focus')).toHaveAttribute(
      'aria-label',
      /verschieben, Position 2 von 3/,
    );
    // Alt+↑ in der Zeile der letzten Übung
    await page
      .getByTestId('plan-exercise-list')
      .getByRole('link', { name: new RegExp(`^${before[2]} .*einstellen$`) })
      .focus();
    await page.keyboard.press('Alt+ArrowUp');
    await expect(exerciseNames(page)).toHaveText([before[1]!, before[2]!, before[0]!]);

    // Entfernen mit Rückgängig
    await page.getByRole('button', { name: `${before[2]} entfernen` }).click();
    await expect(exerciseNames(page)).toHaveCount(2);
    await page.getByRole('button', { name: 'Rückgängig' }).click();
    await expect(exerciseNames(page)).toHaveText([before[1]!, before[2]!, before[0]!]);

    // Reihenfolge bleibt nach dem Neuladen, sobald „Rückgängig“ gespeichert ist (die App schreibt asynchron)
    const planId = new URL(page.url()).pathname.split('/').at(-1)!;
    await expect
      .poll(
        async () => ((await localRecord(page, 'plan', planId))?.['exercises'] as unknown[])?.length,
      )
      .toBe(3);
    await page.reload();
    await expect(exerciseNames(page)).toHaveText([before[1]!, before[2]!, before[0]!]);

    // Duplizieren und Löschen über das Planmenü
    await page.goto('/plans');
    await page.getByRole('button', { name: `Aktionen für ${name}` }).click();
    await page.getByRole('dialog').getByRole('button', { name: 'Duplizieren' }).click();
    const copy = page
      .getByTestId('plan-list')
      .getByRole('listitem')
      .filter({ hasText: `${name} (Kopie)` });
    await expect(copy).toContainText('3 Übungen');

    await page.getByRole('button', { name: `Aktionen für ${name} (Kopie)` }).click();
    await page.getByRole('dialog').getByRole('button', { name: 'Löschen' }).click();
    const confirm = page.getByRole('dialog', { name: 'Plan löschen?' });
    await confirm.getByRole('button', { name: 'Plan löschen' }).click();
    await expect(copy).toHaveCount(0);
    await expect(
      page.getByTestId('plan-list').getByRole('listitem').filter({ hasText: name }),
    ).toHaveCount(1);
  });

  test('konfiguriert ein Rudergerät als Intervall 40/20 × 10 und speichert die Sätze', async ({
    page,
  }) => {
    const name = `Konfigurator ${Date.now().toString(36)} ${test.info().project.name}`;
    await mirrorLibrary(page);
    await page.goto('/plans/new');
    await page.getByTestId('plan-name').fill(name);
    await page.getByTestId('plan-next').click();
    await expect(page).toHaveURL(/\/plans\/[0-9a-f-]{36}$/);
    await pickExercises(page, ['Rudergerät']);
    const planUrl = page.url();

    await page.getByTestId('plan-exercise-list').getByRole('link').first().click();
    await expect(page).toHaveURL(/\/plans\/[0-9a-f-]{36}\/exercise\/[0-9a-f-]{36}$/);
    await expect(page.getByTestId('config-name')).toContainText('Rudergerät');
    await expect(page.getByTestId('config-insight')).toContainText('Noch kein Training');

    // Erfassungsart: nur erlaubte Arten, Wahl Intervall
    await page.getByTestId('config-type').click();
    const sheet = page.getByRole('dialog', { name: 'Erfassungsart' });
    await expect(sheet.getByRole('button', { name: /^Ausdauer/ })).toBeVisible();
    await expect(sheet.getByRole('button', { name: /^Wiederholungen und Gewicht/ })).toHaveCount(0);
    await sheet.getByRole('button', { name: /^Intervall/ }).click();
    await expect(sheet).toBeHidden();
    await expect(page.getByTestId('config-type')).toContainText('Intervall');

    await page.getByRole('button', { name: '40/20 × 10' }).click();
    await expect(page.getByRole('button', { name: '40/20 × 10' })).toHaveAttribute(
      'aria-pressed',
      'true',
    );
    await expect(page.getByTestId('config-duration')).toContainText('ca. 10 Min');
    await expectAccessible(page);

    await page.getByTestId('config-save').click();
    await expect(page).toHaveURL(planUrl);
    await expect(page.getByTestId('plan-exercise-list')).toContainText('10 Runden · 40 s');
    await expect(page.getByTestId('plan-duration')).toContainText('ca. 10 Min');

    // Nach dem Neuladen bleibt die Konfiguration
    await page.reload();
    await expect(page.getByTestId('plan-exercise-list')).toContainText('10 Runden · 40 s');
  });
  test('plant einen Supersatz, stellt ihn als AMRAP ein, sortiert per Tastatur und löst ihn auf (#61)', async ({
    page,
    browser,
  }) => {
    // Zwei Geräte und der Spiegel der Bibliothek brauchen mehr als die Standardzeit
    test.slow();
    const name = `Gruppen ${Date.now().toString(36)} ${test.info().project.name}`;
    await mirrorLibrary(page);
    await page.goto('/plans/new');
    await page.getByTestId('plan-name').fill(name);
    await page.getByTestId('plan-next').click();
    await expect(page).toHaveURL(/\/plans\/[0-9a-f-]{36}$/);
    await pickExercises(page, ['Kniebeuge', 'Bankdrücken', 'Klimmzug']);
    const planUrl = page.url();
    const before = await exerciseNames(page).allTextContents();

    // Zwei Übungen auswählen und als Supersatz gruppieren
    await page.getByTestId('plan-select').click();
    const list = page.getByTestId('plan-exercise-list');
    await list.locator('button[aria-pressed]').filter({ hasText: before[0]! }).click();
    await list.locator('button[aria-pressed]').filter({ hasText: before[1]! }).click();
    await expect(page.getByText('2 Übungen ausgewählt')).toBeVisible();
    await page.getByTestId('plan-group').click();
    const sheet = page.getByRole('dialog', { name: 'Gruppe' });
    await sheet.getByRole('button', { name: /^Supersatz/ }).click();
    await expect(sheet).toBeHidden();
    const head = page.getByTestId('plan-group-head');
    await expect(head).toContainText('Supersatz · 3 Runden · 1:30 Pause danach');
    await expectAccessible(page);

    // Klimmzug per Tastatur in die Gruppe: am Rand erst eintreten
    await page.getByRole('button', { name: /verschieben, Position 3 von 3/ }).focus();
    await page.keyboard.press('ArrowUp');
    await expect(list.locator('.item.grouped')).toHaveCount(3);
    await expect(exerciseNames(page)).toHaveText(before);

    // Gruppen-Konfigurator: AMRAP mit 12 Minuten
    await head.getByRole('link').click();
    await expect(page).toHaveURL(/\/plans\/[0-9a-f-]{36}\/group\/[0-9a-f-]{36}$/);
    await page.getByTestId('group-type').click();
    await page
      .getByRole('dialog', { name: 'Gruppe' })
      .getByRole('button', { name: /^AMRAP/ })
      .click();
    await expect(page.getByTestId('group-title')).toHaveText('AMRAP');
    await expect(page.getByRole('spinbutton', { name: 'Zeitfenster' })).toHaveValue('12');
    // 720 s + 90 s Pause danach
    await expect(page.getByTestId('group-duration')).toContainText('ca. 14 Min');
    await expectAccessible(page);
    await page.getByTestId('group-save').click();
    await expect(page).toHaveURL(planUrl);
    await expect(head).toContainText('AMRAP 12 Min. · 1:30 Pause danach');
    await expect(page.getByTestId('plan-duration')).toContainText('ca. 14 Min');

    // Das zweite Gerät sieht die Gruppe
    const deviceB = await secondDevice(browser);
    const pageB = await deviceB.newPage();
    await pageB.goto('/plans');
    await pageB
      .getByTestId('plan-list')
      .getByRole('listitem')
      .filter({ hasText: name })
      .getByRole('link', { name: new RegExp(name) })
      .first()
      .click({ timeout: 30_000 });
    await expect(pageB.getByTestId('plan-group-head')).toContainText('AMRAP 12 Min.');
    await deviceB.close();

    // Auflösen behält alle Übungen und Sätze
    await page.getByTestId('plan-group-dissolve').click();
    await expect(head).toHaveCount(0);
    await expect(exerciseNames(page)).toHaveText(before);
    await page.reload();
    await expect(page.getByTestId('plan-group-head')).toHaveCount(0);
    await expect(list).toContainText('3 × 10');
  });
});
