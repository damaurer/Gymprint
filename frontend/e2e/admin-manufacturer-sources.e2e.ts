import { Page } from '@playwright/test';

import { expect, signedIn, test } from './fixtures';

/**
 * Administration „Herstellerquellen“ und Prüfliste der Herstellerdaten (#133, #134, ADR 0105, ADR 0106). Wie in admin-device-catalog.e2e.ts spielt der Test die Antworten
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
  openReviews: 0,
  running: false,
  endedAt: null,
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
  preview: {
    samples: { created: ['Leg Press 45°'] },
    rowErrors: [],
    gyms: 0,
    equipment: 0,
    columns: [{ column: 'modelName', fileColumn: 'model_name', samples: ['Leg Press 45°'] }],
    unmapped: ['farbe'],
  },
};

const DETAIL = {
  run: TRIAL,
  changes: [
    {
      kind: 'created',
      modelId: 'm-maker',
      name: 'Leg Press 45°',
      before: null,
      after: { weightKind: 'plates', weightMax: 400 },
      equipment: 0,
    },
  ],
  changesTruncated: false,
  reviews: [],
};

const DUPLICATE = {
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
  sourceId: 'q1',
  sourceName: 'Beispielwerk',
  runId: 'r1',
  suggestedDeviceTypeId: null,
  confidence: 0.72,
  suggestionOrigin: 'rule',
  modelWeights: 'plates|0|320|2.5',
  suggestedWeights: 'plates|0|400|2.5',
};

test.describe('Herstellerquellen', () => {
  test.use(signedIn);
  // Antworten der Administration kommen aus page.route, nicht aus dem Service Worker
  test.use({ serviceWorkers: 'block' });

  test('prüft eine Datei im Probelauf, aktiviert, zeigt die Abfrage und beendet die Quelle', async ({
    page,
  }) => {
    await actAsAdmin(page);
    let source: Record<string, unknown> = { ...SOURCE };
    let runs: unknown[] = [];
    let uploaded: string | null = null;
    let endedWith: unknown = null;
    await page.route(BASE, (route) => route.fulfill({ json: [source] }));
    await page.route('/api/admin/equipment-catalog/manufacturers?**', (route) =>
      route.fulfill({ json: [] }),
    );
    await page.route(`${BASE}/q1/runs`, (route) => route.fulfill({ json: runs }));
    await page.route(`${BASE}/q1/runs/r1`, (route) => route.fulfill({ json: DETAIL }));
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
    await page.route(`${BASE}/q1/end-impact`, (route) =>
      route.fulfill({ json: { models: 8, equipment: 3 } }),
    );
    await page.route(`${BASE}/q1/end`, (route) => {
      endedWith = route.request().postDataJSON();
      source = { ...source, state: 'ended', endedAt: '2026-12-03T09:00:00Z', nextRunAt: null };
      return route.fulfill({ json: source });
    });

    await page.goto('/admin/manufacturer-sources');
    await expect(page.getByRole('heading', { level: 2, name: 'Herstellerquellen' })).toBeVisible();
    await page
      .getByRole('button', { name: /Beispielwerk/ })
      .first()
      .click();
    const detail = page.getByTestId('source-detail');
    await expect(detail.getByRole('button', { name: 'Einschalten' })).toBeDisabled();
    await expect(detail.getByTestId('source-missing')).toBeVisible();

    await detail.getByTestId('source-data-as-of').fill('2026-11-30');
    await detail.getByTestId('source-file').setInputFiles({
      name: 'beispielwerk.csv',
      mimeType: 'text/csv',
      buffer: Buffer.from('article_number,model_name\nBW-1001,Leg Press 45°\n'),
    });
    const preview = page.getByTestId('source-preview');
    await expect(preview).toContainText('8 neu, 0 geändert, 0 eingestellt, 2 zur Prüfung');
    await expect(preview).toContainText('+ Leg Press 45°');
    await expect(preview.getByTestId('source-columns')).toContainText('model_name');
    expect(uploaded).toBe('2026-11-30');

    await detail.getByRole('button', { name: 'Einschalten' }).click();
    await expect(page.getByText('Quelle aktiv.', { exact: false })).toBeVisible();
    await expect(detail.getByTestId('source-run')).toBeVisible();

    await detail.locator('.run-link').first().click();
    const run = page.getByTestId('run-detail');
    await expect(run).toContainText('Leg Press 45°');

    await detail.getByTestId('source-end').click();
    const dialog = page.getByRole('dialog', { name: 'Quelle von Beispielwerk beenden?' });
    await expect(dialog).toContainText('8 Modelle');
    await expect(dialog).toContainText('3 Gym-Geräten');
    await dialog.getByRole('button', { name: 'Quelle beenden' }).click();
    await expect(page.getByText('Quelle beendet.', { exact: false })).toBeVisible();
    expect(endedWith).toEqual({ models: 8 });
  });

  test('führt in der Prüfliste eine Dublette nach Rückfrage zusammen', async ({ page }) => {
    await actAsAdmin(page);
    let reviews: unknown[] = [DUPLICATE];
    await page.route('/api/admin/exercises/review', (route) => route.fulfill({ json: [] }));
    await page.route('/api/admin/equipment-models/review', (route) => route.fulfill({ json: [] }));
    await page.route(BASE, (route) => route.fulfill({ json: [SOURCE] }));
    await page.route(`${BASE}/reviews?**`, (route) => route.fulfill({ json: reviews }));
    await page.route(`${BASE}/reviews`, (route) => route.fulfill({ json: reviews }));
    await page.route('/api/admin/equipment-catalog/device-types', (route) =>
      route.fulfill({ json: [] }),
    );
    await page.route(`${BASE}/reviews/v1/approve`, (route) => {
      reviews = [];
      return route.fulfill({ status: 204 });
    });

    await page.goto('/admin/review?kind=catalog');
    const card = page.getByTestId('catalog-review-manufacturer-duplicate');
    await expect(card.getByTestId('duplicate-member')).toContainText('Beispielwerk Beinpresse');
    await expect(card.getByTestId('duplicate-manufacturer')).toContainText('Leg Press 45°');
    await card.getByRole('button', { name: 'Zusammenführen' }).click();
    const dialog = page.getByRole('dialog', { name: 'Datensätze zusammenführen?' });
    await expect(dialog).toContainText('(2 Gyms)');
    await dialog.getByRole('button', { name: 'Zusammenführen' }).click();
    await expect(card).toHaveCount(0);
  });
});
