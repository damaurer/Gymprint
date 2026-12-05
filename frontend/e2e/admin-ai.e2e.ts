import { Page } from '@playwright/test';

import { expect, signedIn, test } from './fixtures';

/**
 * KI-Konfiguration (#96). Wie in admin.e2e.ts spielt der Test die Antworten eines Admins vor (das Konto `admin`
 * verlangt einen zweiten Faktor); Anlegen, Test und Aktivieren gegen den echten Server prüft AiAdminIT.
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
  // Letzte Läufe (#103): der Testserver verlangt die Rolle, hier leer vorgespielt
  await page.route('/api/admin/ai/runs', (route) => route.fulfill({ json: [] }));
  await page.route('/api/admin/overview', (route) =>
    route.fulfill({
      json: { areas: [{ key: 'ai', openItems: 0 }], openItems: 0, keycloakConsoleUrl: null },
    }),
  );
}

const CONFIG = {
  id: '6f0e3a3e-1c1b-4e8e-9c55-0a6a1f0c0096',
  version: 0,
  purpose: 'chat',
  provider: 'replay',
  model: 'fixtures',
  apiKeyRef: null,
  apiKeyPresent: false,
  region: 'local',
  contextWindow: 128000,
  temperature: 0.3,
  maxIterations: 8,
  dailyQuota: 10,
  concurrency: 4,
  debugAllowed: false,
  active: false,
  tested: false,
  testedAt: null,
  providerAllowed: true,
  updatedAt: '2026-11-26T10:00:00Z',
};

const PROVIDERS = [
  {
    key: 'replay',
    allowed: true,
    needsApiKey: false,
    regions: ['local'],
    defaultChatModel: 'fixtures',
    defaultVoiceModel: 'fixtures',
  },
];

test.describe('KI-Konfiguration', () => {
  test.use(signedIn);
  // Ohne Service Worker gelten die vorgespielten Antworten in allen Browsern (siehe admin.e2e.ts).
  test.use({ serviceWorkers: 'block' });

  test('testet eine Konfiguration und aktiviert sie erst danach', async ({ page }) => {
    let config = { ...CONFIG };
    await actAsAdmin(page);
    await page.route('/api/admin/ai', (route) =>
      route.fulfill({
        json: { configs: [config], providers: PROVIDERS, coachEnabled: true, today: [], log: [] },
      }),
    );
    await page.route(`/api/admin/ai/configs/${CONFIG.id}/test`, (route) => {
      config = { ...config, tested: true, testedAt: '2026-11-27T10:00:00Z' };
      return route.fulfill({
        json: {
          passed: true,
          config,
          checks: [
            { check: 'reachable', status: 'passed', durationMs: 12, errorKey: null },
            { check: 'tool_call', status: 'passed', durationMs: 20, errorKey: null },
            { check: 'structured_output', status: 'passed', durationMs: 15, errorKey: null },
            { check: 'anonymization', status: 'passed', durationMs: 30, errorKey: null },
          ],
        },
      });
    });
    await page.route(`/api/admin/ai/configs/${CONFIG.id}/activate`, (route) => {
      config = { ...config, active: true, version: 1 };
      return route.fulfill({ json: config });
    });

    await page.goto('/admin/ai');
    await expect(page.getByRole('heading', { level: 2, name: 'KI-Konfiguration' })).toBeVisible();
    // Tabelle ab Tablet, Karten (Liste) auf dem Smartphone
    const configs = page
      .getByRole('table', { name: 'Konfigurationen' })
      .or(page.getByRole('list', { name: 'Konfigurationen' }));
    await configs.getByRole('button', { name: /Aufzeichnungen/ }).click();
    const activate = page.getByRole('button', { name: 'Aktivieren' });
    await expect(activate).toBeDisabled();

    await page.getByRole('button', { name: 'Verbindung testen' }).click();
    const results = page.getByRole('list', { name: 'Ergebnis des Verbindungstests' });
    await expect(results.getByText('Werkzeugaufruf')).toBeVisible();
    await expect(results.getByText('Anonymisierung')).toBeVisible();
    await expect(activate).toBeEnabled();

    await activate.click();
    await page.getByRole('dialog').getByRole('button', { name: 'Aktivieren' }).click();
    await expect(configs.getByText('Aktiv', { exact: true })).toBeVisible();
  });
});
