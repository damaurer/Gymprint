import { readFile } from 'node:fs/promises';

import { type Page } from '@playwright/test';

import {
  expect,
  expectAccessible,
  signInOtherPerson,
  signedIn,
  test,
  waitForServiceWorker,
} from './fixtures';

test.use(signedIn);

/** Spiegel der Bibliothek laden, damit Export, Import und Auswahl auch offline gehen. */
async function mirrorLibrary(page: Page): Promise<void> {
  await page.goto('/exercises');
  await expect(page.getByTestId('exercise-count')).toHaveText(/\d\.\d{3} Übungen/, {
    timeout: 30_000,
  });
}

/** Legt einen Plan an; liefert die Namen der gewählten Übungen. */
async function createPlan(page: Page, name: string, queries: string[]): Promise<string[]> {
  await page.goto('/plans/new');
  await page.getByTestId('plan-name').fill(name);
  await page.getByRole('button', { name: 'Kraft' }).click();
  await page.getByTestId('plan-next').click();
  await expect(page).toHaveURL(/\/plans\/[0-9a-f-]{36}$/);
  await page.getByTestId('plan-add-exercise').click();
  const sheet = page.getByRole('dialog', { name: 'Übung hinzufügen' });
  for (const query of queries) {
    await sheet.getByRole('searchbox', { name: 'Übungen suchen' }).fill(query);
    await sheet.getByTestId('picker-list').getByTestId('picker-row').first().click();
  }
  await sheet.getByTestId('picker-done').click();
  await expect(sheet).toBeHidden();
  await expect(exerciseNames(page)).toHaveCount(queries.length);
  const names = await exerciseNames(page).allTextContents();
  await page.getByTestId('plan-save').click();
  await expect(page).toHaveURL(/\/plans$/);
  return names.map((text) => text.trim());
}

/** Exportiert über das `PlanMenue`; ohne Teilen-Menü für Dateien lädt der Browser die Datei herunter. */
async function exportPlan(page: Page, name: string): Promise<{ file: string; text: string }> {
  await page.goto('/plans');
  await page.getByRole('button', { name: `Aktionen für ${name}` }).click();
  const download = page.waitForEvent('download');
  await page.getByTestId('plan-menu-export').click();
  const file = await (await download).path();
  return { file: (await download).suggestedFilename(), text: await readFile(file, 'utf8') };
}

async function chooseImport(page: Page, name: string, text: string) {
  await page.goto('/plans');
  await page
    .getByTestId('plan-import-file')
    .setInputFiles({ name, mimeType: 'application/json', buffer: Buffer.from(text) });
  return page.getByRole('dialog', { name: 'Plan importieren' });
}

function exerciseNames(page: Page) {
  return page.getByTestId('plan-exercise-list').locator('.name');
}

test.describe('Plandatei (#63)', () => {
  test.describe.configure({ timeout: 180_000 });

  test('exportiert und importiert im Flugmodus; ein anderes Konto bekommt denselben Plan', async ({
    page,
    context,
    browser,
  }, testInfo) => {
    const name = `Datei ${Date.now().toString(36)} ${testInfo.project.name}`;
    await mirrorLibrary(page);
    const names = await createPlan(page, name, ['Kniebeuge', 'Bankdrücken']);
    await waitForServiceWorker(page);

    await context.setOffline(true);
    const exported = await exportPlan(page, name);
    expect(exported.file).toMatch(/\.gymprint\.json$/);
    const data = JSON.parse(exported.text) as { type: string; plan: { exercises: unknown[] } };
    expect(data.type).toBe('gymprint-plan');
    expect(data.plan.exercises).toHaveLength(2);
    expect(exported.text).not.toMatch(/[0-9a-f]{8}-[0-9a-f]{4}-/);

    // Im Flugmodus wieder importiert: Hinweis auf den gleichen Namen, Kopie mit Herkunft „importiert“
    const dialog = await chooseImport(page, exported.file, exported.text);
    await expect(dialog.getByTestId('plan-import-preview')).toContainText(name);
    await expect(dialog.getByTestId('plan-import-preview')).toContainText('2 Übungen');
    await expect(dialog.getByTestId('plan-import-name-taken')).toBeVisible();
    await expectAccessible(page);
    await dialog.getByTestId('plan-import-confirm').click();
    await expect(page).toHaveURL(/\/plans\/[0-9a-f-]{36}$/);
    await expect(page.getByTestId('plan-name')).toHaveValue(name);
    await expect(exerciseNames(page)).toHaveText(names);
    await page.goto('/plans');
    await expect(
      page.getByTestId('plan-list').getByRole('listitem').filter({ hasText: name }),
    ).toHaveCount(2);
    await context.setOffline(false);

    // Anderes Konto: gleicher Plan mit denselben Übungen und Sätzen
    const other = await signInOtherPerson(browser);
    await mirrorLibrary(other.page);
    const otherDialog = await chooseImport(other.page, exported.file, exported.text);
    await expect(otherDialog.getByTestId('plan-import-name-taken')).toHaveCount(0);
    await otherDialog.getByTestId('plan-import-confirm').click();
    await expect(other.page).toHaveURL(/\/plans\/[0-9a-f-]{36}$/);
    await expect(other.page.getByTestId('plan-name')).toHaveValue(name);
    await expect(exerciseNames(other.page)).toHaveText(names);
    const again = await exportPlan(other.page, name);
    const strip = (text: string) => ({ ...JSON.parse(text), exportedAt: '' }) as unknown;
    expect(strip(again.text)).toEqual(strip(exported.text));
    await other.context.close();
  });

  test('importiert eine LOCALlift-Plandatei: bekannte Übungen zugeordnet, unbekannte als eigene', async ({
    page,
  }, testInfo) => {
    const suffix = `${Date.now().toString(36)} ${testInfo.project.name}`;
    const own = `Wombat-Drücken ${suffix}`;
    const localift = {
      type: 'localift-plan',
      version: 1,
      plan: {
        name: `LOCALlift ${suffix}`,
        description: 'Aus der alten App',
        tags: ['push'],
        estimatedDuration: 30,
        exercises: [
          {
            id: 'a',
            exerciseId: 'ex-abductor',
            order: 0,
            sets: [{ id: 's1', weight: 40, weightUnit: 'kg', reps: 12, restSeconds: 60 }],
          },
          {
            id: 'b',
            exerciseId: 'custom-1',
            order: 1,
            sets: [{ id: 's2', weight: 45, weightUnit: 'lbs', reps: 10, restSeconds: 90 }],
          },
        ],
      },
      exercises: [
        {
          id: 'ex-abductor',
          name: 'Thigh Abductor',
          equipment: 'machine',
          muscleGroups: ['glutes'],
          category: 'Legs',
        },
        {
          id: 'custom-1',
          name: own,
          equipment: 'dumbbell',
          muscleGroups: ['shoulders'],
          category: 'Custom',
        },
      ],
    };
    await mirrorLibrary(page);
    const dialog = await chooseImport(page, 'plan.localift', JSON.stringify(localift));
    await expect(dialog.getByText('Aus LOCALlift')).toBeVisible();
    await expect(dialog.getByTestId('plan-import-new')).toHaveText(own);
    await expect(dialog.getByTestId('plan-import-matched')).toContainText('Abduktoren-Maschine');
    await dialog.getByTestId('plan-import-confirm').click();
    await expect(page).toHaveURL(/\/plans\/[0-9a-f-]{36}$/);
    await expect(exerciseNames(page)).toHaveText(['Abduktoren-Maschine', own]);

    // Die unbekannte Übung ist jetzt eine eigene Übung
    await page.goto('/exercises');
    await page.getByRole('searchbox').first().fill(own);
    await expect(
      page.getByTestId('exercise-list').getByRole('link', { name: new RegExp(own) }),
    ).toBeVisible();
  });

  test('meldet eine ungültige Datei verständlich und importiert nichts', async ({ page }) => {
    await mirrorLibrary(page);
    const dialog = await chooseImport(page, 'kaputt.json', '{"type":"gymprint-plan","version":1}');
    await expect(dialog.getByRole('alert')).toContainText('Es wurde nichts importiert');
    await expect(dialog.getByTestId('plan-import-confirm')).toHaveCount(0);
  });

  test('öffnet „Teilen → Gymprint“ mit einer Plandatei im Import-Dialog, auch offline', async ({
    page,
    context,
  }, testInfo) => {
    const name = `Geteilte Datei ${Date.now().toString(36)} ${testInfo.project.name}`;
    await mirrorLibrary(page);
    await createPlan(page, name, ['Kniebeuge']);
    const exported = await exportPlan(page, name);
    await waitForServiceWorker(page);
    await context.setOffline(true);

    // So schickt Android das Teilen-Menü: Formular-POST an das Share Target aus dem Manifest
    await page.evaluate(
      ({ text, file }) => {
        const form = document.createElement('form');
        form.method = 'POST';
        form.action = '/share-target';
        form.enctype = 'multipart/form-data';
        const input = document.createElement('input');
        input.type = 'file';
        input.name = 'file';
        const transfer = new DataTransfer();
        transfer.items.add(new File([text], file, { type: 'application/json' }));
        input.files = transfer.files;
        form.append(input);
        document.body.append(form);
        form.submit();
      },
      { text: exported.text, file: exported.file },
    );
    await expect(page).toHaveURL(/\/plans$/);
    const dialog = page.getByRole('dialog', { name: 'Plan importieren' });
    await expect(dialog.getByTestId('plan-import-preview')).toContainText(name);
    await dialog.getByTestId('plan-import-confirm').click();
    await expect(page).toHaveURL(/\/plans\/[0-9a-f-]{36}$/);
    await expect(page.getByTestId('plan-name')).toHaveValue(name);

    // Der Cache ist danach leer: ein erneutes Öffnen meldet, dass keine Datei ankam
    await page.goto('/plans?import=shared');
    await expect(
      page.getByRole('dialog', { name: 'Plan importieren' }).getByRole('alert'),
    ).toContainText('Es kam keine Datei an');
    await context.setOffline(false);
  });
});
