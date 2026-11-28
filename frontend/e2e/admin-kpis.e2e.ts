import { Page } from '@playwright/test';

import { expect, signedIn, test } from './fixtures';

/**
 * Kennzahlen (#103). Wie in admin-ai.e2e.ts spielt der Test die Antworten eines Admins vor (das Konto `admin`
 * verlangt einen zweiten Faktor); die Berechnung gegen den echten Server prüft KpiAdminIT.
 */
async function actAsAdmin(page: Page): Promise<void> {
  await page.route('/api/account', async (route) => {
    const response = await route.fetch();
    const account = (await response.json()) as { authorities: string[] };
    await route.fulfill({
      response,
      json: { ...account, authorities: [...account.authorities, 'ROLE_ADMIN'] },
    });
  });
  await page.route('/api/admin/overview', (route) =>
    route.fulfill({
      json: { areas: [{ key: 'kpis', openItems: 0 }], openItems: 0, keycloakConsoleUrl: null },
    }),
  );
}

function days(values: readonly (number | null)[]) {
  return values.map((value, index) => ({
    day: `2026-11-${String(index + 1).padStart(2, '0')}`,
    value,
  }));
}

const KPIS = {
  computedAt: '2026-11-28T09:15:00Z',
  from: '2026-11-01',
  to: '2026-11-05',
  sections: [
    {
      key: 'accounts',
      tiles: [
        { key: 'active_7d', value: 12, unit: 'count' },
        { key: 'active_30d', value: 30, unit: 'count' },
      ],
      series: [{ key: 'active_daily', unit: 'count', points: days([4, 6, 5, 7, 3]) }],
    },
    {
      key: 'ai',
      tiles: [
        { key: 'requests_today', value: 9, unit: 'count' },
        { key: 'error_rate_30d', value: 2.5, unit: 'percent' },
      ],
      series: [{ key: 'error_rate', unit: 'percent', points: days([0, null, 10, 5, 2]) }],
    },
    {
      key: 'push',
      tiles: [{ key: 'delivery_rate_30d', value: 97.5, unit: 'percent' }],
      series: [{ key: 'delivery_rate', unit: 'percent', points: days([100, 95, null, 90, 99]) }],
    },
  ],
};

test.describe('Kennzahlen', () => {
  test.use(signedIn);
  // Ohne Service Worker gelten die vorgespielten Antworten in allen Browsern (siehe admin.e2e.ts).
  test.use({ serviceWorkers: 'block' });

  test('zeigt Kacheln und den Verlauf einer Kennzahl ohne Personenbezug', async ({ page }) => {
    await actAsAdmin(page);
    await page.route('/api/admin/kpis', (route) => route.fulfill({ json: KPIS }));
    await page.goto('/admin/kpis');

    await expect(page.getByRole('heading', { level: 2, name: 'Kennzahlen' })).toBeVisible();
    const accounts = page.getByRole('region', { name: 'Konten' });
    await expect(accounts.getByText('Aktiv in 7 Tagen')).toBeVisible();
    await expect(page.getByRole('region', { name: 'KI-Trainer' }).getByText('2,5 %')).toBeVisible();

    await page
      .getByRole('button', { name: /Fehlerquote/ })
      .first()
      .click();
    await expect(page.getByRole('heading', { level: 3, name: 'Fehlerquote' })).toBeVisible();
  });
});
