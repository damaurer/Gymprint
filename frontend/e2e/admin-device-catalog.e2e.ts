import { Page } from '@playwright/test';

import { expect, signedIn, test } from './fixtures';

/**
 * Administration „Gerätetypen und Hersteller“ (#132, ADR 0104). Wie in admin-moderation.e2e.ts spielt der Test die
 * Antworten eines Admins vor (das Konto `admin` verlangt einen zweiten Faktor); die Abläufe gegen den echten Server
 * prüft EquipmentCatalogIT. axe prüft die Seite nach dem Test hell und dunkel.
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
        areas: [{ key: 'catalog', openItems: 1 }],
        openItems: 1,
        keycloakConsoleUrl: null,
      },
    }),
  );
}

const BASE = '/api/admin/equipment-catalog';

const LEG_PRESS = {
  type: {
    id: 'eq-leg-press-45',
    kindId: 'eq-machine',
    nameDe: '45°-Beinpresse',
    nameEn: '45° leg press',
    libraryEquipment: ['machine'],
    weightKind: 'plates',
    weightMin: 0,
    weightMax: 400,
    weightStep: 2.5,
    adjustments: [],
    synonyms: ['Leg Press'],
  },
  version: 0,
  position: 1,
  active: true,
  curatedAt: null,
  required: 3,
  optional: 0,
  models: 2,
};

test.describe('Gerätetypen und Hersteller', () => {
  test.use(signedIn);
  // Antworten der Administration kommen aus page.route, nicht aus dem Service Worker
  test.use({ serviceWorkers: 'block' });

  test('gibt einen Vorschlag frei und zeigt vor einer Zuordnung die Wirkung', async ({ page }) => {
    await actAsAdmin(page);
    let suggestions = [
      {
        id: 's1',
        kind: 'unknown-type',
        createdAt: '2026-12-03T02:30:00Z',
        modelId: 'm1',
        modelName: 'Beinpresse Studio',
        modelText: null,
        manufacturerText: 'gym80',
        kindId: 'eq-machine',
        suggestedDeviceTypeId: 'eq-leg-press-45',
        suggestedManufacturerId: null,
        gyms: 4,
      },
    ];
    let approved: unknown = null;
    await page.route(`${BASE}/device-types`, (route) => route.fulfill({ json: [LEG_PRESS] }));
    await page.route(`${BASE}/suggestions`, (route) => route.fulfill({ json: suggestions }));
    await page.route(`${BASE}/manufacturers?**`, (route) =>
      route.fulfill({
        json: [
          {
            id: 'f1',
            version: 0,
            slug: 'mf-gym80',
            name: 'gym80',
            country: 'DE',
            website: null,
            wikidataId: null,
            source: 'manuell',
            aliases: [],
            active: true,
          },
        ],
      }),
    );
    await page.route(`${BASE}/imports`, (route) => route.fulfill({ json: [] }));
    await page.route(`${BASE}/suggestions/s1/approve`, (route) => {
      approved = route.request().postDataJSON();
      suggestions = [];
      return route.fulfill({ json: {} });
    });
    await page.route(`${BASE}/device-types/eq-leg-press-45`, (route) =>
      route.fulfill({ json: { type: LEG_PRESS, assignments: [] } }),
    );
    let impact: unknown = null;
    await page.route(`${BASE}/device-types/eq-leg-press-45/assignments/impact`, (route) => {
      impact = route.request().postDataJSON();
      return route.fulfill({ json: { gyms: 3, athletes: 7 } });
    });

    await page.goto('/admin/device-catalog');
    await expect(
      page.getByRole('heading', { level: 2, name: 'Gerätetypen und Hersteller' }),
    ).toBeVisible();
    const card = page.getByTestId('suggestion-s1');
    await expect(card).toContainText('Beinpresse Studio');
    await card.getByRole('button', { name: 'Freigeben' }).click();
    await expect(page.getByText('Freigegeben.')).toBeVisible();
    expect(approved).toEqual({ deviceTypeId: 'eq-leg-press-45', manufacturerId: null });
    await expect(page.getByText('Keine offenen Vorschläge.')).toBeVisible();

    await page
      .getByRole('button', { name: /45°-Beinpresse/ })
      .first()
      .click();
    const detail = page.getByTestId('device-type-detail');
    await detail.getByTestId('assign-search').fill('Beinpresse');
    await detail.getByRole('button', { name: 'Notwendig' }).first().click();
    const dialog = page.getByRole('dialog', { name: 'Zuordnung ändern?' });
    await expect(dialog).toContainText('Betrifft 3 Gyms und 7 Sportler.');
    expect(impact).toMatchObject({ role: 'required' });
    await dialog.getByRole('button', { name: 'Abbrechen' }).click();
  });
});
