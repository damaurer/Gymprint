import { Page } from '@playwright/test';

import { expect, signedIn, test } from './fixtures';

/**
 * Administration (#44). Der Server-Zugriff mit echtem Konto steht im Integrationstest AdminAccessIT; das
 * Konto `admin` verlangt einen zweiten Faktor, den der E2E-Test nicht einrichtet. Für Layout und Bedienung
 * spielt der Test deshalb die Antworten eines Admins vor, angemeldet bleibt `sportler1`.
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
      json: {
        areas: [
          { key: 'operations', openItems: 0 },
          { key: 'users', openItems: 0 },
        ],
        openItems: 0,
        keycloakConsoleUrl: 'http://localhost:9080/admin/gymprint/console/',
      },
    }),
  );
  // Ist ein Dienst gestört, antwortet Actuator mit 503 und dem Gesamtzustand DOWN
  await page.route('/management/health', (route) =>
    route.fulfill({
      status: 503,
      json: {
        status: 'DOWN',
        components: {
          db: { status: 'UP', details: { database: 'PostgreSQL', validationQuery: 'isValid()' } },
          diskSpace: { status: 'UP', details: { total: 1000, free: 500, threshold: 10 } },
          mail: { status: 'DOWN', details: { error: 'Verbindung abgelehnt' } },
        },
      },
    }),
  );
  await page.route('/management/loggers', (route) =>
    route.fulfill({
      json: {
        levels: ['OFF', 'ERROR', 'WARN', 'INFO', 'DEBUG', 'TRACE'],
        loggers: {
          ROOT: { configuredLevel: 'INFO', effectiveLevel: 'INFO' },
          'app.gymprint': { configuredLevel: null, effectiveLevel: 'INFO' },
        },
      },
    }),
  );
}

test.describe('Administration als Mitglied', () => {
  test.use(signedIn);

  test('leitet ins Dashboard und der Server verweigert die Daten', async ({ page }) => {
    await page.goto('/admin');
    await expect(page).toHaveURL((url) => url.pathname === '/');
    const response = await page.request.get('/api/admin/overview');
    expect(response.status()).toBe(403);
    expect((await page.request.get('/management/loggers')).status()).toBe(403);
  });
});

test.describe('Administration als Admin', () => {
  test.use(signedIn);
  // Sobald der Service Worker die Seite steuert, sieht page.route() in WebKit ihre Anfragen nicht mehr;
  // ohne Service Worker gelten die vorgespielten Antworten in allen Browsern.
  test.use({ serviceWorkers: 'block' });

  test('zeigt Bereiche, Gesundheit mit Details und das Log-Level', async ({ page }) => {
    await actAsAdmin(page);
    await page.goto('/admin');
    await expect(page).toHaveURL(/\/admin\/health$/);
    await expect(page.getByRole('heading', { level: 1, name: 'Administration' })).toBeVisible();
    const nav = page.getByRole('navigation', { name: 'Bereiche der Administration' });
    await expect(nav.getByRole('link')).toHaveText([
      'Gesundheit',
      'Metriken',
      'Konfiguration',
      'Log-Level',
      'Benutzer',
    ]);

    await expect(page.getByRole('heading', { level: 2, name: 'Gesundheit' })).toBeVisible();
    // Unter 600 px Karten, sonst eine Tabelle
    if ((page.viewportSize()?.width ?? 0) < 600) {
      await expect(page.getByRole('table')).toHaveCount(0);
      await expect(page.getByRole('list', { name: 'Dienste' }).getByRole('listitem')).toHaveCount(
        3,
      );
    } else {
      await expect(page.getByRole('table', { name: 'Dienste' }).getByRole('row')).toHaveCount(4);
    }
    await page.getByRole('button', { name: 'mail' }).click();
    await expect(
      page.getByRole('complementary', { name: 'Details' }).getByText('Verbindung abgelehnt'),
    ).toBeVisible();

    await nav.getByRole('link', { name: 'Log-Level' }).click();
    await expect(page.getByRole('heading', { level: 2, name: 'Log-Level' })).toBeVisible();
    await expect(page.getByRole('combobox', { name: 'Log-Level für ROOT' })).toHaveValue('INFO');
  });

  test('öffnet die Benutzerverwaltung in Keycloak', async ({ page }) => {
    await actAsAdmin(page);
    await page.goto('/admin/users');
    const link = page.getByRole('link', { name: /Keycloak-Konsole öffnen/ });
    await expect(link).toHaveAttribute('href', 'http://localhost:9080/admin/gymprint/console/');
    await expect(link).toHaveAttribute('target', '_blank');
  });
});
