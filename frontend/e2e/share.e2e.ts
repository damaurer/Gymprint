import { type Browser, type Page } from '@playwright/test';

import {
  expect,
  expectAccessible,
  keycloakAdmin,
  signedIn,
  test,
  waitForServiceWorker,
} from './fixtures';

test.use(signedIn);

/** Wegwerfkonto im Realm, noch nicht angemeldet. */
async function createPerson(): Promise<{ username: string; password: string }> {
  const { api, users } = await keycloakAdmin();
  const username = `teilen-${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 6)}`;
  const password = 'Andere-Person-2026!';
  const created = await api.post(users, {
    data: {
      username,
      email: `${username}@example.org`,
      firstName: 'Sam',
      lastName: 'Empfang',
      enabled: true,
      emailVerified: true,
      credentials: [{ type: 'password', value: password, temporary: false }],
    },
  });
  expect(created.status()).toBe(201);
  await api.dispose();
  return { username, password };
}

/** Öffnet den Link ohne Anmeldung, meldet sich an, bestätigt die Hinweise und landet wieder auf dem Link. */
async function openSignedOut(browser: Browser, link: string): Promise<Page> {
  const person = await createPerson();
  const context = await browser.newContext({ storageState: { cookies: [], origins: [] } });
  const page = await context.newPage();
  await page.goto(link);
  await page.getByRole('button', { name: 'Anmelden, um den Plan zu übernehmen' }).click();
  await page.locator('#username').fill(person.username);
  await page.locator('#password').fill(person.password);
  await page.locator('#kc-login').click();
  await page.waitForURL((url) => url.pathname === '/consent');
  await page.getByRole('checkbox', { name: /Datenschutzhinweise gelesen/ }).check();
  await page.getByRole('button', { name: /Bestätigen & fortfahren/ }).click();
  await page.waitForURL((url) => url.pathname === new URL(link).pathname);
  return page;
}

async function createOwnExercise(page: Page, name: string): Promise<void> {
  await page.goto('/exercises/new');
  const form = page.getByTestId('exercise-form');
  await form.getByTestId('exercise-form-name').fill(name);
  await form.getByTestId('exercise-form-category').selectOption('pull');
  await form.getByTestId('exercise-form-pattern').selectOption('horizontal_pull');
  await form.getByRole('button', { name: 'oberer Rücken', exact: true }).click();
  await form.getByRole('button', { name: 'Langhantel', exact: true }).click();
  await form.getByTestId('exercise-form-save').click();
  await expect(page.getByTestId('exercise-detail').getByRole('heading', { level: 2 })).toHaveText(
    name,
  );
}

async function createPlan(page: Page, name: string, queries: string[]): Promise<void> {
  await page.goto('/exercises');
  await expect(page.getByTestId('exercise-count')).toHaveText(/\d\.\d{3} Übungen/, {
    timeout: 30_000,
  });
  await page.goto('/plans/new');
  await page.getByTestId('plan-name').fill(name);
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
  await page.getByTestId('plan-save').click();
  await expect(page).toHaveURL(/\/plans$/);
}

async function openShareSheet(page: Page, name: string) {
  await page.goto('/plans');
  await page.getByRole('button', { name: `Aktionen für ${name}` }).click();
  await page.getByTestId('plan-menu-share').click();
  return page.getByRole('dialog', { name: 'Plan teilen' });
}

test.describe('Plan teilen (#62)', () => {
  // Zwei Konten, Anmeldung über Keycloak und mehrere Abgleiche
  test.describe.configure({ timeout: 180_000 });

  test('teilt offline mit eigener Übung; eine andere Person übernimmt nach dem Abgleich eine unabhängige Kopie', async ({
    page,
    context,
    browser,
  }, testInfo) => {
    // Alle Geräteprojekte teilen sich sportler1: die Kette läuft in einem Projekt je Gerätegröße
    test.skip(
      testInfo.project.name.endsWith('webkit') || testInfo.project.name.endsWith('firefox'),
    );
    const suffix = `${Date.now().toString(36)} ${testInfo.project.name}`;
    const own = `Wombat-Zug ${suffix}`;
    const plan = `Geteilt ${suffix}`;
    await createOwnExercise(page, own);
    await createPlan(page, plan, [own, 'Bankdrücken']);

    // Im Flugmodus erzeugt: Der Link funktioniert für andere erst nach dem Abgleich
    await waitForServiceWorker(page);
    await context.setOffline(true);
    const sheet = await openShareSheet(page, plan);
    await sheet.getByRole('radio', { name: '7 Tage' }).click();
    await sheet.getByTestId('share-note').fill('Von deinem Trainingspartner');
    await sheet.getByTestId('share-create').click();
    await expect(sheet.getByText(/sobald dein Gerät abgeglichen hat/)).toBeVisible();
    const link = await sheet.getByTestId('share-link').inputValue();
    expect(link).toMatch(/\/share\/[A-Za-z0-9_-]{22}$/);
    await expect(sheet.getByTestId('share-item')).toHaveAttribute('data-state', 'pending');
    await expectAccessible(page);
    await page.keyboard.press('Escape');

    const other = await openSignedOut(browser, link);
    await expect(other.getByTestId('shared-unavailable')).toBeVisible();

    // Wieder online: nach dem Abgleich sieht die andere Person die Vorschau, ohne wer geteilt hat
    await context.setOffline(false);
    await expect(async () => {
      await other.reload();
      await expect(other.getByTestId('shared-name')).toHaveText(plan, { timeout: 2_000 });
    }).toPass({ timeout: 30_000 });
    await expect(other.getByTestId('shared-note')).toContainText('Von deinem Trainingspartner');
    await expect(other.getByTestId('shared-exercise')).toHaveCount(2);
    await expect(other.getByTestId('shared-exercise').first()).toContainText('eigene Übung');
    await expect(other.locator('main')).not.toContainText('sportler1');
    await expectAccessible(other);

    await other.getByTestId('shared-accept').click();
    await expect(other).toHaveURL(/\/plans\/[0-9a-f-]{36}$/, { timeout: 30_000 });
    await expect(other.getByTestId('plan-name')).toHaveValue(plan);
    const names = other.getByTestId('plan-exercise-list').locator('.name');
    await expect(names.first()).toHaveText(own);
    await expect(names).toHaveCount(2);
    // Die eigene Übung ist jetzt eine eigene Übung der anderen Person
    await other.goto('/exercises');
    await other.getByRole('searchbox').first().fill(own);
    await expect(
      other.getByTestId('exercise-list').getByRole('link', { name: new RegExp(own) }),
    ).toBeVisible({ timeout: 30_000 });

    // Änderungen am Original nach der Übernahme ändern die Kopie nicht
    await page.goto('/plans');
    await page
      .getByRole('link', { name: new RegExp(plan) })
      .first()
      .click();
    await page.getByTestId('plan-name').fill(`${plan} neu`);
    await page.getByTestId('plan-save').click();
    await other.goto('/plans');
    await expect(other.getByTestId('plan-list')).toContainText(plan);
    await other.reload();
    await expect(other.getByTestId('plan-list')).not.toContainText(`${plan} neu`);

    // Widerrufen: danach zeigt der Link nur noch die neutrale Meldung
    const again = await openShareSheet(page, `${plan} neu`);
    await again.getByTestId('share-revoke').click();
    await page.getByRole('dialog').getByRole('button', { name: 'Link widerrufen' }).click();
    await expect(again.getByTestId('share-item')).toHaveAttribute('data-state', 'revoked');
    await expect(async () => {
      await other.goto(link);
      await expect(other.getByTestId('shared-unavailable')).toBeVisible({ timeout: 2_000 });
    }).toPass({ timeout: 30_000 });
    await other.context().close();
  });
});
