import { Page } from '@playwright/test';

import { expect, signedIn, test } from './fixtures';

/**
 * Moderation der Gym-Daten und Gerätekatalog (#90). Wie in admin.e2e.ts spielt der Test die Antworten eines Admins
 * vor (das Konto `admin` verlangt einen zweiten Faktor); die Abläufe gegen den echten Server prüft GymModerationIT.
 * „Meine Mitwirkung“ kommt echt vom Server.
 */
async function actAsAdmin(page: Page, openItems: () => number): Promise<void> {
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
          { key: 'moderation', openItems: openItems() },
          { key: 'catalog', openItems: 0 },
          { key: 'operations', openItems: 0 },
        ],
        openItems: openItems(),
        keycloakConsoleUrl: null,
      },
    }),
  );
}

const REPORT = {
  id: '6f0e3a3e-1c1b-4e8e-9c55-0a6a1f0c0001',
  createdAt: '2026-11-26T10:00:00Z',
  gym: { id: 'g1', name: 'Studio Mitte', city: 'Köln', status: 'active' },
  reason: 'vandalism',
  text: null,
  change: {
    id: 'c1',
    gymId: 'g1',
    equipmentId: 'e1',
    equipmentName: 'Beinpresse',
    kind: 'equipment-changed',
    oldValue: { status: 'available' },
    newValue: { status: 'removed' },
    changedAt: '2026-11-26T09:00:00Z',
    undone: false,
    revertible: true,
  },
  subject: { pseudonym: 'P-7K2Q9M', otherChanges: 2, banned: false, bannedUntil: null },
};

test.describe('Moderation der Gym-Daten', () => {
  test.use(signedIn);
  // Ohne Service Worker gelten die vorgespielten Antworten in allen Browsern (siehe admin.e2e.ts).
  test.use({ serviceWorkers: 'block' });

  test('zeigt eine gemeldete Änderung mit Vorher und Nachher und nimmt sie zurück', async ({
    page,
  }) => {
    let open = 1;
    let reverted: unknown = null;
    await actAsAdmin(page, () => open);
    await page.route('/api/admin/gyms/moderation', (route) =>
      route.fulfill({ json: { reports: open ? [REPORT] : [], anomalies: [] } }),
    );
    await page.route('/api/admin/gyms/bans', (route) => route.fulfill({ json: [] }));
    await page.route(`/api/admin/gyms/reports/${REPORT.id}/revert`, (route) => {
      reverted = route.request().postDataJSON();
      open = 0;
      return route.fulfill({ json: { id: REPORT.id, resolution: 'reverted', change: null } });
    });

    await page.goto('/admin/moderation');
    await expect(page.getByRole('heading', { level: 2, name: 'Moderation' })).toBeVisible();
    const report = page.getByTestId('moderation-report');
    await expect(report.getByText('Gerät geändert: Beinpresse')).toBeVisible();
    const row = report.getByRole('row', { name: /Status/ });
    await expect(row).toContainText('In Betrieb');
    await expect(row).toContainText('Nicht mehr da');
    await expect(report).toContainText('Von P-7K2Q9M');

    await report.getByRole('button', { name: 'Rückgängig machen' }).click();
    await expect(page.getByText('Keine offenen Meldungen.')).toBeVisible();
    expect(reverted).toEqual({ force: false });
  });

  test('pflegt eine Art im Gerätekatalog', async ({ page }) => {
    let saved: unknown = null;
    await actAsAdmin(page, () => 0);
    await page.route('/api/admin/equipment-types', (route) =>
      route.fulfill({
        json: [
          {
            id: 'eq-cable',
            libraryEquipment: ['cable'],
            weightKind: 'stack',
            weightMin: null,
            weightMax: null,
            weightStep: null,
            version: 1,
          },
        ],
      }),
    );
    await page.route('/api/admin/equipment-types/eq-cable', (route) => {
      saved = route.request().postDataJSON();
      return route.fulfill({ json: { ...(saved as object), id: 'eq-cable', version: 2 } });
    });
    await page.route('**/api/admin/equipment-models?**', (route) =>
      route.fulfill({ json: { items: [], page: 0, size: 20 } }),
    );

    await page.goto('/admin/catalog');
    await expect(page.getByRole('heading', { level: 2, name: 'Gerätekatalog' })).toBeVisible();
    await page.getByRole('button', { name: /Kabelzug/ }).click();
    const sheet = page.getByRole('dialog', { name: 'Kabelzug' });
    await sheet.getByRole('button', { name: 'Seil' }).click();
    await sheet.getByRole('button', { name: 'Speichern' }).click();
    await expect(page.getByText('Art gespeichert.')).toBeVisible();
    expect(saved).toMatchObject({ version: 1, libraryEquipment: ['cable', 'rope'] });
  });

  test('zeigt die eigene Mitwirkung in den Einstellungen', async ({ page }) => {
    await page.goto('/settings/gym');
    const card = page.getByTestId('my-gym-contribution');
    await expect(card).toContainText('Geräte bestätigt');
    await expect(card).toContainText('Nur du siehst diese Zahlen.');
  });
});
