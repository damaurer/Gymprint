import { type Page } from '@playwright/test';

import { expect } from './fixtures';

/** Hilfen der Kontrahenten-Tests (#117 bis #119): einschalten, zwei Personen per Zahlencode verbinden, Plan anlegen. */

export const BENCH = 'Bankdrücken LH';

/** Einschalten in drei Schritten; mit `?next=connect` geht es danach gleich zum Verbinden. */
export async function consent(page: Page): Promise<void> {
  await expect(page).toHaveURL(/\/rivals\/consent\?next=connect$/);
  await page.getByTestId('rival-consent-next').click();
  await page.getByTestId('rival-consent-next').click();
  await expect(page.getByTestId('rival-consent-reaction')).toBeVisible();
  await page.getByTestId('rival-consent-agree').click();
  await expect(page).toHaveURL(/\/rivals\/connect$/);
}

/** Zahlencode, wie ihn die zeigende Person sieht. */
export async function shownCode(page: Page): Promise<string> {
  const code = page.getByTestId('rival-code-number');
  await expect(code).toHaveText(/^\d{3} \d{3}$/);
  return ((await code.textContent()) ?? '').replace(/\D/g, '');
}

export async function typeCode(page: Page, code: string): Promise<void> {
  for (const digit of code) await page.getByTestId(`rival-key-${digit}`).click();
}

export async function enterCodeView(page: Page): Promise<void> {
  await page.getByRole('radio', { name: /Code scannen/ }).click();
  await page.getByTestId('rival-scan-enter-code').click();
  await expect(page.getByRole('heading', { name: 'Zahlencode' })).toBeVisible();
}

/** Beide schalten den Modus ein; `b` gibt den Code von `a` ein, beide bestätigen. */
export async function connectRivals(a: Page, b: Page): Promise<void> {
  await a.goto('/rivals/connect');
  await consent(a);
  await b.goto('/rivals/connect');
  await consent(b);
  await enterCodeView(b);
  await typeCode(b, await shownCode(a));
  const sheetA = a.getByRole('dialog', { name: 'Verbinden' });
  const sheetB = b.getByRole('dialog', { name: 'Verbinden' });
  await expect(sheetA).toContainText('Mit dir verbinden möchte');
  await sheetB.getByRole('button', { name: 'Verbinden' }).click();
  await sheetA.getByRole('button', { name: 'Verbinden' }).click();
  await expect(sheetA.getByTestId('rival-pairing-success')).toContainText('Verbunden mit');
  await expect(sheetB.getByTestId('rival-pairing-success')).toContainText('Verbunden mit');
}

/** Plan mit Bankdrücken anlegen (Bibliothek erst spiegeln); liefert den Namen. */
export async function benchPlan(page: Page): Promise<string> {
  await page.goto('/exercises');
  await expect(page.getByTestId('exercise-count')).toHaveText(/\d\.\d{3} Übungen/, {
    timeout: 30_000,
  });
  const name = `Push ${Date.now().toString(36)}`;
  await page.goto('/plans/new');
  await page.getByTestId('plan-name').fill(name);
  await page.getByTestId('plan-next').click();
  await expect(page).toHaveURL(/\/plans\/[0-9a-f-]{36}$/);
  await page.getByTestId('plan-add-exercise').click();
  const sheet = page.getByRole('dialog', { name: 'Übung hinzufügen' });
  await sheet.getByRole('searchbox', { name: 'Übungen suchen' }).fill(BENCH);
  const first = sheet.getByTestId('picker-list').getByTestId('picker-row').first();
  await expect(first).toContainText(BENCH);
  await first.click();
  await sheet.getByTestId('picker-done').click();
  await expect(sheet).toBeHidden();
  await page.getByTestId('plan-save').click();
  await expect(page).toHaveURL(/\/plans$/);
  return name;
}
