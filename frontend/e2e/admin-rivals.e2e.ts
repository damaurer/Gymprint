import { type Page, type TestInfo } from '@playwright/test';

import { expect, signedIn, test } from './fixtures';

/** Optional: Bildschirmfotos zum Vergleich mit dem Artboard `AdminReaktionen` (`RIVALS_SCREENSHOTS=<ordner>`). */
const SHOTS = process.env['RIVALS_SCREENSHOTS'];

async function shot(page: Page, info: TestInfo, name: string): Promise<void> {
  if (SHOTS) await page.screenshot({ path: `${SHOTS}/${name}-${info.project.name}.png` });
}

/**
 * Administration des Kontrahenten-Modus (#121). Wie in admin-moderation.e2e.ts spielt der Test die Antworten eines
 * Admins vor (das Konto `admin` verlangt einen zweiten Faktor); die Regeln gegen den echten Server prüft RivalAdminIT.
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
          { key: 'reactions', openItems: 0 },
          { key: 'rivalReports', openItems: 2 },
        ],
        openItems: 2,
        keycloakConsoleUrl: null,
      },
    }),
  );
}

const texts = (
  deNeutral: string,
  deFemale: string,
  deMale: string,
  enNeutral: string,
  enFemale = enNeutral,
  enMale = enNeutral,
) => ({ deNeutral, deFemale, deMale, enNeutral, enFemale, enMale });

const template = (
  id: string,
  occasion: 'started' | 'record',
  position: number,
  emoji: string,
  t: ReturnType<typeof texts>,
  active = true,
) => ({ id, occasion, position, emoji, active, texts: t, version: 0, used: position < 3 });

const TEMPLATES = {
  templates: [
    template(
      's1',
      'started',
      1,
      '💪',
      texts('Viel Erfolg!', 'Viel Erfolg!', 'Viel Erfolg!', 'Good luck!'),
    ),
    template(
      's2',
      'started',
      2,
      '🔥',
      texts(
        'Ich bin auch gleich dran!',
        'Ich bin auch gleich dran!',
        'Ich bin auch gleich dran!',
        'I’m right behind you!',
      ),
    ),
    template(
      's3',
      'started',
      3,
      '👀',
      texts(
        'Pass auf, ich hole auf!',
        'Pass auf, ich hole auf!',
        'Pass auf, ich hole auf!',
        'Watch out, I’m catching up!',
      ),
    ),
    template(
      's4',
      'started',
      4,
      '😴',
      texts('Schon wieder?', 'Schon wieder?', 'Schon wieder?', 'Again?'),
      false,
    ),
    template('r1', 'record', 1, '🏆', texts('Respekt!', 'Respekt!', 'Respekt!', 'Respect!')),
    template(
      'r2',
      'record',
      2,
      '⚡',
      texts(
        'Heute bist du vorn!',
        'Heute bist du die Stärkere!',
        'Heute bist du der Stärkere!',
        'You’re ahead today!',
        'You’re the stronger one today!',
        'You’re the stronger one today!',
      ),
    ),
    template(
      'r3',
      'record',
      3,
      '🎯',
      texts(
        'Das hole ich mir zurück!',
        'Das hole ich mir zurück!',
        'Das hole ich mir zurück!',
        'I’ll take that back!',
      ),
    ),
  ],
  pushFormat: { de: 'reagiert: {0}', en: 'reacted: {0}' },
  notificationActions: 2,
};

const subject = { number: 4812, excluded: false, excludedUntil: null, openReports: 2 };
const REPORTS = {
  open: [
    {
      id: 'rep1',
      reason: 'many_connections',
      source: 'auto',
      reporter: null,
      reported: subject,
      note: null,
      ended: false,
      status: 'open',
      result: null,
      count: 96,
      limit: 100,
      days: 2,
      createdAt: '2026-11-28T02:55:00Z',
      resolvedAt: null,
    },
    {
      id: 'rep2',
      reason: 'unwanted',
      source: 'member',
      reporter: 1207,
      reported: subject,
      note: 'Kenne die Person nicht.',
      ended: true,
      status: 'open',
      result: null,
      count: null,
      limit: null,
      days: null,
      createdAt: '2026-11-27T18:10:00Z',
      resolvedAt: null,
    },
  ],
  done: [],
  openCount: 2,
};

test.describe('Administration des Kontrahenten-Modus', () => {
  test.use(signedIn);
  test.use({ serviceWorkers: 'block' });

  test('pflegt Reaktionsvorlagen mit Vorschau und Reihenfolge', async ({ page }, info) => {
    let order: unknown = null;
    let saved: unknown = null;
    await actAsAdmin(page);
    await page.route('/api/admin/rivals/reaction-templates', (route) =>
      route.fulfill({ json: TEMPLATES }),
    );
    await page.route('/api/admin/rivals/reports', (route) => route.fulfill({ json: REPORTS }));
    await page.route('/api/admin/rivals/reaction-templates/order', (route) => {
      order = route.request().postDataJSON();
      const ids = (order as { ids: string[] }).ids;
      const started = ids.map((id, i) => ({
        ...TEMPLATES.templates.find((t) => t.id === id)!,
        position: i + 1,
      }));
      return route.fulfill({
        json: {
          ...TEMPLATES,
          templates: [...started, ...TEMPLATES.templates.filter((t) => t.occasion === 'record')],
        },
      });
    });
    await page.route('/api/admin/rivals/reaction-templates/r2', (route) => {
      saved = route.request().postDataJSON();
      return route.fulfill({
        json: { ...TEMPLATES.templates[5], ...(saved as object), version: 1 },
      });
    });

    await page.goto('/admin/reactions');
    await expect(page.getByRole('heading', { level: 2, name: 'Reaktionsvorlagen' })).toBeVisible();
    const started = page.getByTestId('reactions-list-started');
    await expect(started.getByTestId('reaction-item')).toHaveCount(4);
    await expect(started.getByTestId('reaction-item').nth(3)).toContainText('aus');

    await page
      .getByTestId('reactions-list-record')
      .locator('button.pick', { hasText: 'Heute bist du vorn!' })
      .click();
    await expect(page.getByRole('textbox', { name: 'Deutsch, weiblich' })).toHaveValue(
      'Heute bist du die Stärkere!',
    );
    await expect(page.getByTestId('reaction-preview')).toContainText(
      'reagiert: ⚡ Heute bist du vorn!',
    );
    await shot(page, info, 'admin-reaktionen');

    await page.getByRole('button', { name: 'weiblich', exact: true }).click();
    await expect(page.getByTestId('reaction-preview')).toContainText('Heute bist du die Stärkere!');

    // Pflichtfeld leeren: Speichern meldet das Feld
    const enMale = page.getByRole('textbox', { name: 'Englisch, männlich' });
    await enMale.fill('');
    await page.getByTestId('reaction-save').click();
    await expect(page.getByTestId('reaction-invalid')).toContainText('Englisch, männlich');
    await enMale.fill('You’re the strongest today!');
    await page.getByTestId('reaction-save').click();
    await expect(page.getByText('Gespeichert. Gilt ab sofort.')).toBeVisible();
    expect((saved as { texts: { enMale: string } }).texts.enMale).toBe(
      'You’re the strongest today!',
    );

    // Per Tastatur verschieben: dritte Trainingsstart-Reaktion nach oben
    const handle = started.getByRole('button', { name: /Pass auf, ich hole auf! verschieben/ });
    await handle.focus();
    await page.keyboard.press('ArrowUp');
    await expect.poll(() => order).toEqual({ occasion: 'started', ids: ['s1', 's3', 's2', 's4'] });
    await expect(started.getByTestId('reaction-item').nth(1)).toContainText(
      'in der Benachrichtigung',
    );
    await expect(started.getByTestId('reaction-item').nth(1)).toContainText('Pass auf');
  });

  test('zeigt Meldungen nur mit Nummern und schließt aus', async ({ page }, info) => {
    let excluded: unknown = null;
    await actAsAdmin(page);
    await page.route('/api/admin/rivals/reports', (route) =>
      route.fulfill({
        json: excluded ? { ...REPORTS, open: [REPORTS.open[0]], openCount: 1 } : REPORTS,
      }),
    );
    await page.route('/api/admin/rivals/exclusions', (route) => route.fulfill({ json: [] }));
    await page.route('/api/admin/rivals/settings', (route) =>
      route.fulfill({ json: { maxRivals: 100, defaultMaxRivals: 100, version: 0, history: [] } }),
    );
    await page.route('/api/admin/kpis', (route) =>
      route.fulfill({
        json: {
          computedAt: '2026-11-28T10:00:00Z',
          from: '2026-10-30',
          to: '2026-11-28',
          sections: [
            {
              key: 'rivals',
              tiles: [
                { key: 'active_persons', value: 214, unit: 'count' },
                { key: 'connections', value: 388, unit: 'count' },
                { key: 'events_30d', value: 5120, unit: 'count' },
                { key: 'reactions_30d', value: 2034, unit: 'count' },
                { key: 'max_rivals', value: 100, unit: 'count' },
              ],
              series: [],
            },
          ],
        },
      }),
    );
    await page.route('/api/admin/rivals/reports/rep2/exclude', (route) => {
      excluded = route.request().postDataJSON();
      return route.fulfill({ json: { ...REPORTS.open[1], status: 'done' } });
    });

    await page.goto('/admin/rival-reports');
    await expect(
      page.getByRole('heading', { name: 'Kontrahenten-Meldungen · 2 offen' }),
    ).toBeVisible();
    const reports = page.getByTestId('rival-report');
    await expect(reports.first()).toContainText('Auffällig viele Verbindungen');
    await expect(reports.first()).toContainText('96 von 100 in 2 Tagen');
    await expect(reports.nth(1)).toContainText('Mitglied 1.207');
    await expect(reports.nth(1)).toContainText('Mitglied 4.812');
    await shot(page, info, 'admin-kontrahenten-meldungen');

    await reports.nth(1).getByTestId('rival-report-exclude').click();
    const sheet = page.getByRole('dialog', { name: 'Vom Kontrahenten-Modus ausschließen' });
    await sheet.getByTestId('rival-exclude-reason').fill('Belästigung');
    await sheet.getByTestId('rival-exclude-duration').selectOption('7');
    await sheet.getByTestId('rival-exclude-save').click();
    await expect(page.getByText('Ausgeschlossen, Meldung geschlossen')).toBeVisible();
    expect((excluded as { reason: string }).reason).toBe('Belästigung');
    await expect(
      page.getByRole('heading', { name: 'Kontrahenten-Meldungen · 1 offen' }),
    ).toBeVisible();
  });

  test('zeigt Meldungen über gelöschte Konten ohne Nummer (#122)', async ({ page }, info) => {
    const deleted = { number: null, excluded: false, excludedUntil: null, openReports: 0 };
    await actAsAdmin(page);
    await page.route('/api/admin/rivals/reports', (route) =>
      route.fulfill({
        json: {
          open: [],
          done: [
            {
              ...REPORTS.open[1],
              id: 'rep9',
              reported: deleted,
              status: 'done',
              result: null,
              closure: 'account_deleted',
              resolvedAt: '2026-11-28T12:00:00Z',
            },
          ],
          openCount: 0,
        },
      }),
    );
    await page.route('/api/admin/rivals/exclusions', (route) => route.fulfill({ json: [] }));
    await page.route('/api/admin/rivals/settings', (route) =>
      route.fulfill({ json: { maxRivals: 100, defaultMaxRivals: 100, version: 0, history: [] } }),
    );
    await page.route('/api/admin/kpis', (route) =>
      route.fulfill({
        json: {
          computedAt: '2026-11-28T10:00:00Z',
          from: '2026-10-30',
          to: '2026-11-28',
          sections: [],
        },
      }),
    );

    await page.goto('/admin/rival-reports');
    await expect(
      page.getByRole('heading', { name: 'Kontrahenten-Meldungen · 0 offen' }),
    ).toBeVisible();
    await page.getByText('Zuletzt geschlossen').click();
    const done = page.getByTestId('rival-report-done');
    await expect(done).toContainText('Gelöschtes Konto');
    await expect(done).toContainText('Geschlossen: Konto der gemeldeten Person gelöscht');
    await shot(page, info, 'admin-kontrahenten-geloescht');
  });
});
