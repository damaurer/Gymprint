import { Page } from '@playwright/test';

import { expect, signedIn, test } from './fixtures';

/**
 * Administration „Herstellerquellen“ (#133, ADR 0105). Wie in admin-device-catalog.e2e.ts spielt der Test die Antworten
 * eines Admins vor (das Konto `admin` verlangt einen zweiten Faktor); Abgleich, Zeitplan und Weitergabe an die Gyms
 * gegen den echten Server prüft ManufacturerSyncIT. axe prüft die Seite nach dem Test hell und dunkel.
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
        areas: [{ key: 'manufacturer-sources', openItems: 1 }],
        openItems: 1,
        keycloakConsoleUrl: null,
      },
    }),
  );
}

const BASE = '/api/admin/manufacturer-sources';

const SOURCE = {
  id: 'q1',
  version: 1,
  manufacturerId: 'f1',
  manufacturerName: 'Beispielwerk',
  kind: 'file',
  address: null,
  credentialRef: null,
  intervalDays: 7,
  licenseRef: 'docs/hersteller/quellen.md#beispielwerk',
  attribution: 'Gerätedaten: Beispielwerk GmbH',
  columnMapping: {},
  state: 'inactive',
  lastRunAt: null,
  lastResult: null,
  nextRunAt: null,
  consecutiveFailures: 0,
  pausedAt: null,
  pendingDataAsOf: null,
  pendingUploadedAt: null,
  trialPassed: false,
  targetAllowed: true,
};

const TRIAL = {
  id: 'r1',
  sourceId: 'q1',
  startedAt: '2026-12-03T08:00:00Z',
  finishedAt: '2026-12-03T08:00:01Z',
  dataAsOf: '2026-11-30',
  status: 'success',
  trigger: 'upload',
  trial: true,
  created: 8,
  updated: 0,
  discontinued: 0,
  review: 2,
  errors: 0,
  errorKind: null,
  preview: { samples: { created: ['Leg Press 45°'] }, rowErrors: [], gyms: 0, equipment: 0 },
};

test.describe('Herstellerquellen', () => {
  test.use(signedIn);
  // Antworten der Administration kommen aus page.route, nicht aus dem Service Worker
  test.use({ serviceWorkers: 'block' });

  test('prüft eine Datei im Probelauf, aktiviert die Quelle und führt eine Dublette zusammen', async ({
    page,
  }) => {
    await actAsAdmin(page);
    let source = { ...SOURCE };
    let runs: unknown[] = [];
    let reviews = [
      {
        id: 'v1',
        kind: 'manufacturer-duplicate',
        createdAt: '2026-12-03T02:30:00Z',
        modelId: 'm-member',
        modelName: 'Beispielwerk Beinpresse',
        manufacturerText: 'Beispielwerk',
        modelText: null,
        suggestedModelId: 'm-maker',
        suggestedModelName: 'Leg Press 45°',
        suggestedExerciseId: null,
        detailText: null,
        gyms: 2,
      },
    ];
    let uploaded: string | null = null;
    await page.route(BASE, (route) => route.fulfill({ json: [source] }));
    await page.route(`${BASE}/reviews`, (route) => route.fulfill({ json: reviews }));
    await page.route('/api/admin/equipment-catalog/manufacturers?**', (route) =>
      route.fulfill({ json: [] }),
    );
    await page.route(`${BASE}/q1/runs`, (route) => route.fulfill({ json: runs }));
    await page.route(`${BASE}/q1/files?**`, (route) => {
      uploaded = new URL(route.request().url()).searchParams.get('dataAsOf');
      source = { ...source, trialPassed: true, pendingDataAsOf: '2026-11-30' };
      runs = [TRIAL];
      return route.fulfill({ json: TRIAL });
    });
    await page.route(`${BASE}/q1/activate`, (route) => {
      source = { ...source, state: 'active', nextRunAt: '2026-12-10T01:00:00Z' };
      return route.fulfill({ json: source });
    });
    await page.route(`${BASE}/reviews/v1/approve`, (route) => {
      reviews = [];
      return route.fulfill({ status: 204 });
    });

    await page.goto('/admin/manufacturer-sources');
    await expect(page.getByRole('heading', { level: 2, name: 'Herstellerquellen' })).toBeVisible();
    await page
      .getByRole('button', { name: /Beispielwerk/ })
      .first()
      .click();
    const detail = page.getByTestId('source-detail');
    await expect(detail.getByRole('button', { name: 'Einschalten' })).toBeDisabled();

    await detail.getByTestId('source-data-as-of').fill('2026-11-30');
    await detail.getByTestId('source-file').setInputFiles({
      name: 'beispielwerk.csv',
      mimeType: 'text/csv',
      buffer: Buffer.from('article_number,model_name\nBW-1001,Leg Press 45°\n'),
    });
    const preview = page.getByTestId('source-preview');
    await expect(preview).toContainText('8 neu, 0 geändert, 0 eingestellt, 2 zur Prüfung');
    await expect(preview).toContainText('+ Leg Press 45°');
    expect(uploaded).toBe('2026-11-30');

    await detail.getByRole('button', { name: 'Einschalten' }).click();
    await expect(page.getByText('Quelle aktiv.', { exact: false })).toBeVisible();
    await expect(detail.getByTestId('source-run')).toBeVisible();

    const card = page.getByTestId('source-review-v1');
    await card.getByRole('button', { name: 'Zusammenführen' }).click();
    const dialog = page.getByRole('dialog', { name: 'Datensätze zusammenführen?' });
    await expect(dialog).toContainText('(2 Gyms)');
    await dialog.getByRole('button', { name: 'Zusammenführen' }).click();
    await expect(page.getByText('Keine offenen Prüfpunkte.')).toBeVisible();
  });
});
