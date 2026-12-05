import { Page } from '@playwright/test';

import { expect, signedIn, test } from './fixtures';

/**
 * Administration der Übungsbibliothek (#57). Wie in admin.e2e.ts spielt der Test die Antworten eines Admins
 * vor (das Konto `admin` verlangt einen zweiten Faktor); die Abläufe gegen den echten Server prüft
 * ExerciseAdminIT. Der Spiegel der Bibliothek kommt echt vom Server.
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
          { key: 'review', openItems: openItems() },
          { key: 'exercises', openItems: 0 },
          { key: 'operations', openItems: 0 },
        ],
        openItems: openItems(),
        keycloakConsoleUrl: null,
      },
    }),
  );
  // Die Prüfliste lädt auch neue Gerätedatensätze (#90)
  await page.route('/api/admin/equipment-models/review', (route) => route.fulfill({ json: [] }));
}

const PROPOSAL = {
  id: '0b9c6c55-5f3e-4c43-9d3a-6a3c1f1b5e01',
  slug: 'ex-0b9c6c55-5f3e-4c43-9d3a-6a3c1f1b5e01',
  nameDe: 'Kabelrudern breit',
  nameEn: 'Wide cable row',
  nameDeTranslated: false,
  descriptionDe: null,
  descriptionEn: null,
  aliases: [],
  category: 'pull',
  movementPattern: 'horizontal_pull',
  equipment: 'cable',
  muscleGroups: ['upper_back'],
  difficulty: null,
  defaultTrackingType: 'reps_weight',
  trackingTypes: ['reps_weight'],
  unilateral: false,
  imageUrl: null,
  active: true,
  origin: 'member',
  visibility: 'public',
  reviewStatus: 'unreviewed',
  mergedIntoId: null,
  source: 'gymprint',
  sourceRef: null,
  license: 'gymprint',
  licenseAuthor: null,
  updatedAt: '2026-11-25T10:00:00Z',
};

// Vollständig wie ImportCounts (seit #104 mit Beschreibungen und Konflikten); fehlende Felder lassen die Vorschau scheitern
const COUNTS = {
  created: 1,
  updated: 2,
  deactivated: 0,
  unchanged: 1517,
  kept: 0,
  descriptions: 0,
  conflicts: 0,
};

test.describe('Administration der Übungsbibliothek', () => {
  test.use(signedIn);
  // Ohne Service Worker gelten die vorgespielten Antworten in allen Browsern (siehe admin.e2e.ts).
  test.use({ serviceWorkers: 'block' });

  test('zeigt den Vorschlag in der Prüfliste und gibt ihn frei', async ({ page }) => {
    let open = 1;
    let approved: unknown = null;
    await actAsAdmin(page, () => open);
    await page.route('/api/admin/exercises/review', (route) =>
      route.fulfill({
        json: open
          ? [
              {
                kind: 'exercise',
                item: {
                  exercise: PROPOSAL,
                  version: 2,
                  curated: false,
                  proposedAt: '2026-11-25T10:00:00Z',
                  memberOwned: true,
                  uses: 3,
                },
                similar: [],
              },
            ]
          : [],
      }),
    );
    await page.route(`/api/admin/exercises/${PROPOSAL.id}/approve`, (route) => {
      approved = route.request().postDataJSON();
      open = 0;
      return route.fulfill({
        json: {
          exercise: { ...PROPOSAL, reviewStatus: 'reviewed' },
          version: 3,
          curated: false,
          proposedAt: '2026-11-25T10:00:00Z',
          memberOwned: true,
          uses: 3,
        },
      });
    });

    await page.goto('/admin/review');
    await expect(page.getByRole('heading', { level: 2, name: 'Prüfliste' })).toBeVisible();
    const nav = page.getByRole('navigation', { name: 'Bereiche der Administration' });
    await expect(nav.getByRole('link', { name: /Prüfliste/ })).toContainText('1');

    const item = page.getByTestId('review-item');
    await expect(item.getByRole('heading', { name: 'Kabelrudern breit' })).toBeVisible();
    await expect(item.getByText(/Verwendet: 3/)).toBeVisible();
    await item.getByRole('button', { name: 'Freigeben' }).click();

    await expect(page.getByText('Keine offenen Einträge.')).toBeVisible();
    expect(approved).toEqual({ version: 2 });
  });

  test('zeigt die Vorschau eines Imports und führt ihn nach Rückfrage aus', async ({ page }) => {
    await actAsAdmin(page, () => 0);
    const preview = {
      id: 'imp-1',
      status: 'previewed',
      dataVersion: '2026-12-01',
      currentDataVersion: '2026-11-20',
      olderThanCurrent: false,
      previewedAt: '2026-11-26T09:00:00Z',
      executedAt: null,
      preview: COUNTS,
      result: null,
      samples: {
        created: [{ slug: 'neu', nameDe: 'Neue Übung', nameEn: 'New exercise' }],
        updated: [],
        deactivated: [],
        kept: [],
        descriptions: [],
        conflicts: [],
      },
    };
    let log: unknown[] = [];
    let uploaded = '';
    await page.route('/api/admin/exercises/imports', async (route) => {
      if (route.request().method() === 'POST') {
        uploaded = route.request().postData() ?? '';
        await route.fulfill({ status: 201, json: preview });
        return;
      }
      await route.fulfill({ json: log });
    });
    await page.route('/api/admin/exercises/imports/imp-1/execute', (route) => {
      const done = {
        ...preview,
        status: 'executed',
        executedAt: '2026-11-26T09:01:00Z',
        result: COUNTS,
        samples: null,
      };
      log = [done];
      return route.fulfill({ json: done });
    });

    await page.goto('/admin/exercises');
    await expect(page.getByRole('heading', { level: 2, name: 'Übungsbibliothek' })).toBeVisible();
    await page.getByTestId('admin-exercise-file').setInputFiles({
      name: 'uebungen.json',
      mimeType: 'application/json',
      buffer: Buffer.from('{"dataVersion":"2026-12-01","exercises":[]}'),
    });
    await expect(page.getByText('Vorschau für Fassung 2026-12-01')).toBeVisible();
    await expect(page.getByText('Neue Übung', { exact: true })).toBeVisible();
    expect(uploaded).toContain('2026-12-01');

    await page.getByRole('button', { name: 'Import ausführen' }).click();
    const dialog = page.getByRole('dialog', { name: 'Import ausführen?' });
    await expect(dialog).toContainText('1 neu, 2 geändert, 0 deaktiviert');
    await dialog.getByRole('button', { name: 'Import ausführen' }).click();
    await expect(page.getByText('Import ausgeführt.')).toBeVisible();
    await expect(page.getByText('1 neu, 2 geändert, 0 deaktiviert, 0 behalten')).toBeVisible();
  });
});
