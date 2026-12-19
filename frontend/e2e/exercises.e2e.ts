import { type Page } from '@playwright/test';

import {
  expect,
  secondDevice,
  signInOtherPerson,
  signedIn,
  test,
  waitForServiceWorker,
} from './fixtures';

test.use(signedIn);

/** Zählt Abrufe von Version und Gesamtabzug (Netzwerkprotokoll, #55). */
function countLibraryRequests(page: Page) {
  const counts = { version: 0, library: 0 };
  page.on('request', (request) => {
    const { pathname } = new URL(request.url());
    if (pathname === '/api/exercises/library-version') counts.version++;
    if (pathname === '/api/exercises/library') counts.library++;
  });
  return counts;
}

/** Öffnet die Bibliothek und wartet, bis der Spiegel gefüllt ist. */
async function openLibrary(page: Page): Promise<void> {
  await page.goto('/exercises');
  await expect(page.getByTestId('exercise-count')).toHaveText(/\d\.\d{3} Übungen/, {
    timeout: 30_000,
  });
}

async function search(page: Page, query: string): Promise<void> {
  await page.getByRole('searchbox', { name: 'Übungen suchen' }).fill(query);
}

test.describe('Übungsbibliothek', () => {
  test('spiegelt die Bibliothek nur bei neuer Version und sucht offline', async ({
    page,
    context,
  }) => {
    const counts = countLibraryRequests(page);
    await openLibrary(page);
    expect(counts.library).toBe(1);

    // Neu laden: Version wird geprüft, der Gesamtabzug nicht erneut geladen
    const versionChecks = counts.version;
    await page.reload();
    await expect(page.getByTestId('exercise-count')).toHaveText(/\d\.\d{3} Übungen/);
    await expect.poll(() => counts.version).toBeGreaterThan(versionChecks);
    expect(counts.library).toBe(1);

    await waitForServiceWorker(page);
    await context.setOffline(true);
    await expect(page.getByText('Offline – alles außer KI verfügbar')).toBeVisible();

    const list = page.getByTestId('exercise-list');
    for (const query of ['Kniebeuge', 'kniebeuge']) {
      await search(page, query);
      await expect(list.getByRole('link').first()).toContainText('Kniebeuge');
    }
    // Englisch: Kniebeuge unter den ersten Treffern (vorn stehen Übungen, deren Name mit „Squat“ beginnt)
    await search(page, 'squat');
    await expect(list.getByRole('link', { name: /^Kniebeuge/ }).first()).toBeVisible();
    await search(page, 'bankdrucken');
    await expect(list.getByRole('link').first()).toContainText('Bankdrücken');

    // Detail auch offline: Smartphone als Sheet, ab Tablet rechts daneben mit eigener Adresse
    await list.getByRole('link').first().click();
    const detail = page.getByTestId('exercise-detail');
    await expect(detail.getByRole('heading', { level: 2 })).toContainText('Bankdrücken');
    await expect(detail).toContainText('Hauptmuskel');
    await expect(detail).toContainText('Herkunft und Prüfung');
    const isPhone = (page.viewportSize()?.width ?? 0) < 900;
    if (isPhone) {
      await expect(page.getByRole('dialog')).toBeVisible();
      await page.keyboard.press('Escape');
      await expect(page.getByRole('dialog')).toBeHidden();
      await expect(page).toHaveURL(/\/exercises$/);
    } else {
      await expect(page).toHaveURL(/\/exercises\/[0-9a-f-]{36}$/);
      await expect(page.getByTestId('exercise-list')).toBeVisible();
    }
    await context.setOffline(false);
  });

  test('zeigt bei keinem Treffer den leeren Zustand und filtert über Chips', async ({ page }) => {
    await openLibrary(page);
    await search(page, 'Landmine Meadows');
    await expect(page.getByTestId('exercise-empty')).toContainText(
      'Keine Übung gefunden für „Landmine Meadows“.',
    );
    await page.getByRole('button', { name: 'Suche und Filter zurücksetzen' }).click();

    await page.getByRole('button', { name: 'Rücken', exact: true }).click();
    await page.getByTestId('exercise-filters').click();
    const sheet = page.getByRole('dialog', { name: 'Filter' });
    await sheet.getByRole('button', { name: 'Kabelzug' }).click();
    await sheet.getByRole('button', { name: 'Fertig' }).click();
    await expect(sheet).toBeHidden();
    await expect(page.getByRole('button', { name: 'Filter „Kabelzug“ entfernen' })).toBeVisible();
    await expect(page.getByTestId('exercise-count')).toHaveText(/\d+ Übungen/);
    await expect(page.getByTestId('exercise-list').getByRole('link').first()).toBeVisible();
  });

  test('öffnet das Detail über einen direkten Link', async ({ page }) => {
    await openLibrary(page);
    const first = page.getByTestId('exercise-list').getByRole('link').first();
    const href = await first.getAttribute('href');
    await page.goto(href!);
    await expect(
      page.getByTestId('exercise-detail').getByRole('heading', { level: 2 }),
    ).toBeVisible();
    await expect(page.getByRole('link', { name: 'Zurück' })).toHaveAttribute('href', '/exercises');
  });

  test('zeigt nur die passende Animation einer Übung, auch offline, und sonst „Animation folgt“ (ADR 0118)', async ({
    page,
    context,
  }) => {
    // Der Grundbestand hat für jede Übung einen Clip (#327): für den Hinweis fehlt hier der Clip von Seitheben
    await context.route('**/exercise-media/manifest.json', async (route) => {
      const response = await route.fetch();
      const manifest = (await response.json()) as { clips: Record<string, unknown> };
      delete manifest.clips['ex-lateral'];
      await route.fulfill({ response, json: manifest });
    });
    await openLibrary(page);
    await waitForServiceWorker(page);
    const list = page.getByTestId('exercise-list');
    const detail = page.getByTestId('exercise-detail');
    const openExercise = async (query: string, name: string) => {
      await search(page, query);
      await list
        .getByRole('link', { name: new RegExp(`^${name}\\b`) })
        .first()
        .click();
      await expect(detail.getByRole('heading', { level: 2 })).toHaveText(name);
    };
    const closeDetail = async () => {
      if ((page.viewportSize()?.width ?? 0) < 900) await page.keyboard.press('Escape');
    };

    await openExercise('Kniebeuge', 'Kniebeuge');
    const video = detail.getByLabel('Animation der Übung Kniebeuge');
    await expect(video).toBeVisible();
    // Chromium nimmt die erste Quelle (VP9) und spielt stumm in Schleife
    await expect
      .poll(() => video.evaluate((v: HTMLVideoElement) => v.currentSrc))
      .toMatch(/\/exercise-media\/clip-[0-9a-f]{8}-[0-9a-f]{8}\.webm$/);
    await expect
      .poll(() => video.evaluate((v: HTMLVideoElement) => v.currentTime))
      .toBeGreaterThan(0);
    await detail.getByRole('button', { name: 'Animation anhalten' }).click();
    await expect(detail.getByRole('button', { name: 'Animation abspielen' })).toBeVisible();
    expect(await video.evaluate((v: HTMLVideoElement) => v.paused)).toBe(true);
    await closeDetail();

    // Clip aus Bewegung, Gerät und Muskeln (Charge Arme), geteilt von Übungen mit gleichem Inhalt
    await openExercise('Bizepscurl', 'Bizepscurl');
    await expect
      .poll(() =>
        detail
          .getByLabel('Animation der Übung Bizepscurl')
          .evaluate((v: HTMLVideoElement) => v.currentSrc),
      )
      .toMatch(/\/exercise-media\/clip-[0-9a-f]{8}-[0-9a-f]{8}\.webm$/);
    await closeDetail();

    // Ohne passenden Clip keine fremde Animation, sondern der Hinweis, dass sie folgt
    await openExercise('Seitheben', 'Seitheben');
    await expect(detail.getByTestId('exercise-media-missing')).toContainText(
      'Die Animation dieser Übung folgt',
    );
    await expect(detail.locator('video')).toHaveCount(0);
    await closeDetail();

    // Einmal angesehen, läuft die Animation auch ohne Netz (Ablage des Service Workers)
    await context.setOffline(true);
    await page.reload();
    await expect(page.getByTestId('exercise-count')).toHaveText(/\d\.\d{3} Übungen/);
    await openExercise('Kniebeuge', 'Kniebeuge');
    await expect
      .poll(() => video.evaluate((v: HTMLVideoElement) => v.readyState))
      .toBeGreaterThanOrEqual(2);
    await context.setOffline(false);
  });

  test('„Über Gymprint“ nennt Quellen und Lizenzen', async ({ page }) => {
    await page.goto('/settings');
    await page.getByTestId('settings-about').click();
    await expect(page).toHaveURL(/\/settings\/about$/);
    const sources = page.getByTestId('about-sources');
    for (const name of ['free-exercise-db', 'wger Workout Manager', 'LOCALlift (eigener Bestand)'])
      await expect(sources.getByRole('heading', { name })).toBeVisible();
    await expect(sources.getByRole('link', { name: 'Lizenztext CC-BY-SA 4.0' })).toBeVisible();
    await expect(page.getByText(/Inter von Rasmus Andersson/)).toBeVisible();
    await expect(page.getByText(/eigene Gestaltung für Gymprint/)).toBeVisible();
    await expect(page.getByTestId('about-animations')).toContainText('Open Anatomy 3D (CC BY 4.0)');
  });
});

/** Füllt die Pflichtfelder von `UebungNeu` aus (Name, Kategorie, Muster, Muskelgruppe, Equipment). */
async function fillExercise(page: Page, name: string): Promise<void> {
  const form = page.getByTestId('exercise-form');
  await form.getByTestId('exercise-form-name').fill(name);
  await form.getByTestId('exercise-form-category').selectOption('pull');
  await form.getByTestId('exercise-form-pattern').selectOption('horizontal_pull');
  await form.getByRole('button', { name: 'oberer Rücken', exact: true }).click();
  await form.getByRole('button', { name: 'Bizeps', exact: true }).click();
  await form.getByRole('button', { name: 'Langhantel', exact: true }).click();
}

/** Sucht in der Bibliothek, bis die Übung nach dem Abgleich erscheint (oder verschwindet). */
async function expectInLibrary(page: Page, name: string, present = true): Promise<void> {
  await expect(async () => {
    await page.reload();
    await expect(page.getByTestId('exercise-count')).toHaveText(/\d+ Übungen?/);
    await search(page, name);
    const link = page.getByTestId('exercise-list').getByRole('link', { name: new RegExp(name) });
    if (present) await expect(link).toBeVisible({ timeout: 2_000 });
    else await expect(page.getByTestId('exercise-empty')).toBeVisible({ timeout: 2_000 });
  }).toPass({ timeout: 30_000 });
}

test.describe('Eigene Übungen (#56)', () => {
  // Ganze Ketten mit zwei Geräten bzw. zwei Konten
  test.describe.configure({ timeout: 120_000 });

  test('legt offline an, schlägt Vorhandenes vor und erscheint nach dem Abgleich auf Gerät B', async ({
    page,
    context,
    browser,
  }, testInfo) => {
    // Alle Geräteprojekte teilen sich das Konto sportler1: die Kette läuft in einem Projekt
    test.skip(testInfo.project.name !== 'desktop-chromium', 'nur ein Projekt je Konto');
    const name = `Meadows-Rudern ${Date.now().toString(36)}`;

    await openLibrary(page);
    await waitForServiceWorker(page);
    await context.setOffline(true);
    await expect(page.getByText('Offline – alles außer KI verfügbar')).toBeVisible();

    // Leeres Suchergebnis: „Selbst anlegen“ übernimmt den Suchbegriff
    await search(page, name);
    await page.getByRole('link', { name: 'Selbst anlegen' }).click();
    await expect(page).toHaveURL(/\/exercises\/new\?name=/);
    await expect(page.getByTestId('exercise-form-name')).toHaveValue(name);

    // Duplikatprüfung auf dem Gerät: „Bankdruecken“ findet „Bankdrücken“
    await page.getByTestId('exercise-form-name').fill('Bankdruecken');
    const similar = page.getByTestId('exercise-similar');
    await expect(similar.getByText(/^Bankdrücken/).first()).toBeVisible();

    await fillExercise(page, name);
    await page.getByTestId('exercise-form-save').click();
    const detail = page.getByTestId('exercise-detail');
    await expect(detail.getByRole('heading', { level: 2 })).toHaveText(name);
    await expect(detail.getByText('eigen', { exact: true })).toBeVisible();

    // Ändern geht ebenfalls offline
    await detail.getByRole('button', { name: 'Bearbeiten', exact: true }).click();
    await page.getByTestId('exercise-form-name').fill(`${name} breit`);
    await page.getByTestId('exercise-form-save').click();
    await expect(detail.getByRole('heading', { level: 2 })).toHaveText(`${name} breit`);

    // Wiederverbindung: Gerät B sieht die Übung nach dem Abgleich
    await context.setOffline(false);
    const deviceB = await secondDevice(browser);
    const pageB = await deviceB.newPage();
    await openLibrary(pageB);
    await expectInLibrary(pageB, `${name} breit`);

    // Löschen offline auf A, B sieht sie danach nicht mehr
    await context.setOffline(true);
    await detail.getByRole('button', { name: 'Löschen' }).click();
    await page.getByRole('dialog').getByRole('button', { name: 'Löschen' }).click();
    await expect(page).toHaveURL(/\/exercises$/);
    await context.setOffline(false);
    await expectInLibrary(pageB, `${name} breit`, false);
    await deviceB.close();
  });

  test('vorgeschlagene Übungen findet eine andere Person sofort als ungeprüft, eigene nicht', async ({
    page,
    browser,
  }, testInfo) => {
    test.skip(testInfo.project.name !== 'desktop-chromium', 'nur ein Projekt je Konto');
    const suffix = Date.now().toString(36);
    const proposed = `Quokka-Zug ${suffix}`;
    const privateName = `Wombat-Heben ${suffix}`;

    const urls: string[] = [];
    for (const name of [proposed, privateName]) {
      await page.goto('/exercises/new');
      await fillExercise(page, name);
      await page.getByTestId('exercise-form-save').click();
      await expect(
        page.getByTestId('exercise-detail').getByRole('heading', { level: 2 }),
      ).toHaveText(name);
      urls.push(page.url());
    }
    const [proposedUrl, privateUrl] = urls;
    await page.goto(proposedUrl);
    const detail = page.getByTestId('exercise-detail');
    await expect(detail.getByRole('heading', { level: 2 })).toHaveText(proposed);

    await detail.getByRole('button', { name: 'Für alle vorschlagen' }).click();
    const sheet = page.getByRole('dialog', { name: 'Für alle vorschlagen' });
    const confirm = sheet.getByTestId('propose-confirm');
    await expect(confirm).toBeEnabled({ timeout: 15_000 });
    await confirm.click();
    await expect(sheet).toBeHidden();
    await expect(detail.getByTestId('exercise-proposed')).toBeVisible();
    await expect(detail.getByRole('button', { name: 'Bearbeiten', exact: true })).toHaveCount(0);

    const other = await signInOtherPerson(browser);
    await openLibrary(other.page);
    await search(other.page, proposed);
    const row = other.page
      .getByTestId('exercise-list')
      .getByRole('link', { name: new RegExp(proposed) });
    await expect(row).toBeVisible();
    await expect(row).toContainText('ungeprüft');
    await search(other.page, privateName);
    await expect(other.page.getByTestId('exercise-empty')).toBeVisible();
    const id = new URL(privateUrl).pathname.split('/').pop()!;
    expect((await other.page.request.get(`/api/exercises/${id}`)).status()).toBe(404);
    await other.context.close();
  });
});
