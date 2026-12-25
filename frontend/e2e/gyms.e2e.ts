import { type Page } from '@playwright/test';

import {
  expect,
  expectAccessible,
  localRecord,
  signedIn,
  syncedSeq,
  test,
  waitForServiceWorker,
} from './fixtures';
import { person, synced } from './sessions';

test.use(signedIn);

/** Gyms aus den Entwicklungsdaten (`dev-data-gyms`). */
const EHRENFELD = 'b7c1e0f0-0000-4000-8000-000000000001';

async function openSearch(page: Page): Promise<void> {
  await page.goto('/gyms');
  await expect(page.getByRole('heading', { level: 1, name: 'Gyms' })).toBeVisible();
  await expect.poll(() => syncedSeq(page)).not.toBeNull();
}

test.describe('Gyms', () => {
  test('findet Gyms über Name, Anbieter und Ort und zeigt die Gym-Seite', async ({ page }) => {
    await openSearch(page);
    await expectAccessible(page);

    const search = page.getByRole('searchbox', { name: 'Gym oder Ort' });
    await search.fill('kraftwerk koeln');
    const results = page.getByTestId('gym-results');
    await expect(results.getByRole('link', { name: 'Kraftwerk Köln Ehrenfeld' })).toBeVisible();
    await expect(results.getByRole('link', { name: 'Kraftwerk Köln Südstadt' })).toBeVisible();
    await expect(results).not.toContainText('Berlin Mitte');
    await expectAccessible(page);

    await results.getByRole('link', { name: 'Kraftwerk Köln Ehrenfeld' }).click();
    await expect(page).toHaveURL(new RegExp(`/gyms/${EHRENFELD}$`));
    const gym = page.getByTestId('gym-page');
    await expect(
      gym.getByRole('heading', { level: 2, name: 'Kraftwerk Köln Ehrenfeld' }),
    ).toBeVisible();
    await expect(gym).toContainText('Venloer Straße 300, 50823 Köln');
    await expect(gym).toContainText('zuletzt aktualisiert');
    await expect(gym.getByRole('button', { name: 'Anbieter hinterlegen' })).toBeVisible();
    await expectAccessible(page);
  });

  test('zeigt beim Anlegen ähnliche Gyms; „Das ist es“ öffnet das vorhandene', async ({ page }) => {
    await page.goto('/gyms/new');
    await expect(page.getByRole('heading', { level: 2, name: 'Wie heißt das Gym?' })).toBeVisible();
    await page.getByRole('textbox', { name: /^Name/ }).fill('Iron Temple');
    await page.getByRole('textbox', { name: /^Ort/ }).fill('Köln');
    const similar = page.getByTestId('gym-similar');
    await expect(similar).toContainText('Iron Temple Köln');
    await expect(page.getByRole('button', { name: 'Trotzdem neu anlegen' })).toBeVisible();
    await expectAccessible(page);

    await similar.getByRole('link', { name: 'Das ist es' }).first().click();
    await expect(page).toHaveURL(/\/gyms\/[0-9a-f-]+\?offer=1$/);
    await expect(page.getByText('Gefunden. Hinterlege es als festes Gym')).toBeVisible();
  });

  test('legt ein Gym an, merkt es als Favorit und findet es danach', async ({ page }, testInfo) => {
    // Alle Geräteprojekte teilen sich das Konto; Favoriten ändert nur ein Projekt
    test.skip(testInfo.project.name !== 'phone-chromium', 'nur ein Projekt je Konto');
    // Eindeutig in Name und Ort, sonst hält der Server es für eine Dublette früherer Läufe
    const token = Date.now().toString(36);
    const name = `E2E ${token} Studio`;

    await openSearch(page);
    await page.getByRole('searchbox', { name: 'Gym oder Ort' }).fill(name);
    await page.getByTestId('gym-add').click();
    await expect(page.getByRole('textbox', { name: /^Name/ })).toHaveValue(name);
    await page.getByRole('textbox', { name: /^Ort/ }).fill(`Ort ${token}`);
    await page.getByTestId('gym-next').click();

    // Schritt 2 (Hersteller) und 3 (Vorlage) überspringen (#135)
    await expect(page).toHaveURL(/\/gyms\/[0-9a-f-]{36}\/manufacturers$/);
    await expect(page.getByText('Gym anlegen · Schritt 2 von 4')).toBeVisible();
    await page.getByTestId('makers-unknown').click();
    await expect(page.getByText('Gym anlegen · Schritt 3 von 4')).toBeVisible();
    await page.getByTestId('template-none').click();
    await expect(page).toHaveURL(/\/gyms\/[0-9a-f-]{36}\/setup$/);
    await expect(page.getByTestId('gym-setup-count')).toContainText('0 Geräte erfasst');
    await expect(page.getByTestId('gym-copy')).toBeVisible();
    await expectAccessible(page);
    await page.getByTestId('gym-done').click();
    await page.getByRole('dialog').getByRole('button', { name: 'Zu Favoriten' }).click();

    await expect(page).toHaveURL(/\/gyms\/[0-9a-f-]{36}$/);
    const id = page.url().split('/').at(-1)!;
    await expect(page.getByTestId('gym-page')).toContainText(name);
    // Übertragen: die Seite zeigt keinen lokalen Zustand mehr, der Spiegel kennt die Version
    await expect(page.getByTestId('gym-local-state')).toHaveCount(0);
    await expect.poll(async () => (await localRecord(page, 'gym', id))?.['version']).toBe(0);
    await expect(page.getByTestId('gym-favorite')).toHaveAttribute('aria-pressed', 'true');

    // Unter „Mein Gym“ und in der Suche
    await page.goto('/settings/gym');
    await expect(page.getByTestId('my-gym-favorites')).toContainText(name);
    await expectAccessible(page);
    await page.getByRole('button', { name: `${name} aus den Favoriten entfernen` }).click();
    await expect(page.getByTestId('my-gym-favorites')).toHaveCount(0);

    await openSearch(page);
    await page.getByRole('searchbox', { name: 'Gym oder Ort' }).fill(name);
    await expect(page.getByTestId('gym-results').getByRole('link', { name })).toBeVisible();
  });
});

/** Legt ein Gym an und landet ohne Hersteller und Vorlage in der Einrichtung (#84, #135). */
async function createGym(page: Page, name: string, city: string): Promise<string> {
  await page.goto('/gyms/new');
  await page.getByRole('textbox', { name: /^Name/ }).fill(name);
  await page.getByRole('textbox', { name: /^Ort/ }).fill(city);
  await page.getByTestId('gym-next').click();
  await expect(page).toHaveURL(/\/gyms\/[0-9a-f-]{36}\/manufacturers$/);
  await page.getByTestId('makers-unknown').click();
  await page.getByTestId('template-none').click();
  await expect(page).toHaveURL(/\/gyms\/[0-9a-f-]{36}\/setup$/);
  await expect(page.getByTestId('gym-setup-count')).toContainText('0 Geräte erfasst');
  return page.url().split('/').at(-2)!;
}

/** Erfasst über „Gerät hinzufügen“ ein neues Gerät (`GeraetNeu`) mit Art Kabelzug und den ersten beiden Übungen. */
async function createEquipment(page: Page, name: string): Promise<string[]> {
  await page.getByTestId('equipment-add').click();
  const sheet = page.getByRole('dialog');
  await sheet.getByRole('searchbox', { name: 'Gerät suchen' }).fill(name);
  await sheet.getByRole('button', { name: `„${name}“ als neues Gerät erfassen` }).click();
  await expect(page).toHaveURL(/\/equipment\/new\?/);
  await expect(page.getByTestId('equipment-name')).toHaveValue(name);
  // Das Optionsfeld liegt unter seiner Karte; geklickt wird die Karte wie beim Antippen
  await page.locator('label', { has: page.getByRole('radio', { name: /Kabelzug/ }) }).click();
  await expect(page.getByRole('radio', { name: /Kabelzug/ })).toBeChecked();
  // Smartphone: drei Schritte; ab 900 px alles auf einer Seite
  for (let step = 0; step < 2 && (await page.getByTestId('equipment-next').isVisible()); step++)
    await page.getByTestId('equipment-next').click();
  await expect(page.getByRole('heading', { name: 'Passend zu „Kabelzug“' })).toBeVisible();
  const list = page.getByTestId('equipment-exercises');
  const names: string[] = [];
  for (const index of [0, 1]) {
    const item = list.getByRole('button').nth(index);
    names.push((await item.locator('.name').textContent())!.trim());
    await item.click();
  }
  await expect(page.getByTestId('equipment-new-count')).toContainText('2 Übungen gewählt');
  await expectAccessible(page);
  await page.getByTestId('equipment-new-save').click();
  return names;
}

/** Kandidat der Fotoerkennung mit dem Typmodell aus dem Katalog (`TypeModels.modelId`). */
function photoCandidate(deviceTypeId: string, typeModelId: string, features: string[]) {
  return {
    deviceTypeId,
    typeModelId,
    confidence: 0.9,
    manufacturer: null,
    model: null,
    features,
    catalogModel: null,
  };
}

test.describe('Gym einrichten und Geräte pflegen', () => {
  // Je Test neue Personen: die Projekte laufen parallel, das Tageslimit gilt je Person
  test.describe.configure({ timeout: 120_000 });
  test('erfasst ein Studio aus mehreren Fotos in einer Anfrage mit Gewichten', async ({
    browser,
  }, testInfo) => {
    const { page } = await person(browser, testInfo);
    // Kein Anbieter in der Testumgebung: die Antwort des Servers ist nachgestellt
    const requests: string[] = [];
    await page.route('/api/ai/equipment-photo*', async (route) => {
      requests.push(new URL(route.request().url()).pathname);
      await route.fulfill({
        json: {
          incomplete: false,
          devices: [
            {
              position: 'links',
              explanation: null,
              count: 1,
              photos: [1, 3],
              weights: { min: 7, max: 98, step: 7 },
              candidates: [
                photoCandidate('eq-lat-pulldown', 'd908a53c-3f72-394e-9db3-5e68bae12d7b', [
                  'Steckgewicht',
                ]),
              ],
            },
            {
              position: 'hinten',
              explanation: null,
              count: 2,
              photos: [2],
              weights: { min: 2, max: 40, step: 2 },
              candidates: [
                photoCandidate('eq-dumbbells', '067a0e1d-d09d-3f8a-bb6e-4652c57da013', [
                  'Hantelablage',
                ]),
              ],
            },
          ],
        },
      });
    });
    const token = `${Date.now().toString(36)}${testInfo.project.name.slice(0, 3)}`;
    await createGym(page, `Fotohalle ${token}`, `Fulda ${token}`);
    await page.getByTestId('equipment-add').click();
    const sheet = page.getByRole('dialog');
    await sheet.getByTestId('equipment-photo-start').click();
    await sheet
      .getByTestId('photo-file')
      .setInputFiles(
        ['icon-512.png', 'icon-192.png', 'icon-maskable-512.png'].map(
          (name) => `public/icons/${name}`,
        ),
      );
    await expect(sheet.getByTestId('photo-pending')).toHaveCount(3);
    await expectAccessible(page);
    await testInfo.attach('sammeln', { body: await page.screenshot(), contentType: 'image/png' });
    await sheet.getByRole('button', { name: '3 Fotos auswerten' }).click();

    await expect(sheet.getByTestId('photo-device')).toHaveCount(2);
    expect(requests).toEqual(['/api/ai/equipment-photos']);
    await expect(sheet.getByTestId('photo-found').first()).toContainText('7–98 kg · Schritt 7 kg');
    await expectAccessible(page);
    await testInfo.attach('ergebnis', { body: await page.screenshot(), contentType: 'image/png' });
    await sheet.getByRole('button', { name: '2 Geräte übernehmen' }).click();

    // Der Server hat Anzahl und abgelesene Gewichte übernommen
    await expect(sheet).toBeHidden();
    const setup = page.getByTestId('gym-setup');
    await expect(setup).toContainText('7–98 kg');
    await expect(setup).toContainText('2–40 kg');
  });

  test('Abnahmekriterium 27: B übernimmt das Gerät von A in drei Eingaben ohne Neuerfassung', async ({
    browser,
  }, testInfo) => {
    const token = `${Date.now().toString(36)}${testInfo.project.name.slice(0, 3)}`;
    const deviceName = `Kabelturm ${token}`;

    // Person A: Gym anlegen, neues Gerät mit zwei Übungen erfassen
    const a = await person(browser, testInfo);
    await createGym(a.page, `Alphahalle ${token}`, `Aachen ${token}`);
    await expectAccessible(a.page);
    const exercises = await createEquipment(a.page, deviceName);
    await expect(a.page).toHaveURL(/\/setup$/);
    await expect(a.page.getByTestId('gym-setup-count')).toContainText('1 Gerät erfasst');
    await expect(a.page.getByTestId('gym-setup')).toContainText(deviceName);
    await synced(a.page);
    await a.page.context().close();

    // Person B: eigenes Gym, „Gerät hinzufügen“ – Suche, Auswahl, Speichern
    const b = await person(browser, testInfo);
    const gymB = await createGym(b.page, `Betahalle ${token}`, `Bonn ${token}`);
    await b.page.getByTestId('equipment-add').click();
    const sheet = b.page.getByRole('dialog');
    await sheet.getByRole('searchbox', { name: 'Gerät suchen' }).fill(token); // 1
    const result = sheet
      .getByTestId('equipment-results')
      .getByRole('button', { name: new RegExp(deviceName) });
    await expect(result).toContainText('2 Übungen');
    await expectAccessible(b.page);
    await result.click(); // 2
    await expect(sheet.getByTestId('equipment-chosen')).toContainText(deviceName);
    await sheet.getByTestId('equipment-save').click(); // 3
    await expect(sheet).toBeHidden();
    await expect(b.page.getByTestId('gym-setup-count')).toContainText('1 Gerät erfasst');
    await synced(b.page);

    // Übungen kommen mit: die Bearbeitung zeigt beide, ohne dass B sie eingegeben hat
    await b.page.goto(`/gyms/${gymB}`);
    await expect(b.page.getByTestId('gym-equipment-count')).toHaveText('1');
    // Auf dem Desktop steht der Name auch im Verlauf daneben
    const row = b.page.getByTestId('gym-page').getByRole('link', { name: deviceName });
    await expect(row).toBeVisible();
    await expectAccessible(b.page);
    await row.click();
    await expect(b.page).toHaveURL(new RegExp(`/gyms/${gymB}/equipment/[0-9a-f-]{36}$`));
    const assigned = b.page.getByTestId('equipment-edit-exercises');
    for (const name of exercises) await expect(assigned).toContainText(name);
    await expectAccessible(b.page);

    // Abhakliste: ein weiteres Gym von B als Kopie von A
    await createGym(b.page, `Gammahalle ${token}`, `Gera ${token}`);
    await b.page.getByTestId('gym-copy').click();
    const source = b.page.getByRole('dialog');
    await source.getByRole('searchbox').fill(`Alphahalle ${token}`);
    await source.getByRole('button', { name: 'Wählen' }).first().click();
    await expect(b.page).toHaveURL(/\/copy\/[0-9a-f-]{36}$/);
    await expect(b.page.getByTestId('checklist-count')).toHaveText('0 Geräte ausgewählt');
    await expectAccessible(b.page);
    await b.page.getByRole('checkbox', { name: new RegExp(deviceName) }).check();
    await expect(b.page.getByTestId('checklist-count')).toHaveText('1 Gerät ausgewählt');
    await b.page.getByTestId('checklist-done').click();
    await expect(b.page).toHaveURL(/\/setup$/);
    await expect(b.page.getByTestId('gym-setup-count')).toContainText('1 Gerät erfasst');
    await expect(b.page.getByTestId('gym-setup')).toContainText(deviceName);
    await b.page.context().close();
  });

  test('erfasst ohne Verbindung ein Gerät; nach dem Abgleich sieht es ein zweites Gerät', async ({
    browser,
  }, testInfo) => {
    const token = `${Date.now().toString(36)}${testInfo.project.name.slice(0, 3)}`;
    const deviceName = `Beinpresse ${token}`;
    const { page, device } = await person(browser, testInfo);
    const gymId = await createGym(page, `E2E ${token} Offline`, `Ort ${token}`);
    await synced(page);
    await waitForServiceWorker(page);

    await page.context().setOffline(true);
    await createEquipment(page, deviceName);
    await expect(page.getByTestId('gym-setup-count')).toContainText('1 Gerät erfasst');
    await expect(page.getByTestId('gym-setup')).toContainText('wird übertragen');
    await page.context().setOffline(false);
    await synced(page);
    await expect(page.getByTestId('gym-setup')).not.toContainText('wird übertragen');

    const second = await (await device()).newPage();
    await second.goto(`/gyms/${gymId}`);
    await expect(second.getByTestId('gym-equipment-count')).toHaveText('1');
    await expect(second.getByTestId('gym-page')).toContainText(deviceName);
    await second.context().close();
    await page.context().close();
  });

  test('zeigt die ausführbaren Übungen eines Gyms und schließt eine im ganzen Gym aus (#85)', async ({
    browser,
  }, testInfo) => {
    const token = `${Date.now().toString(36)}${testInfo.project.name.slice(0, 3)}`;
    const deviceName = `Seilzug ${token}`;
    const { page } = await person(browser, testInfo);
    const gymId = await createGym(page, `Ausführbar ${token}`, `Ort ${token}`);
    // Körpergewichtsübungen gehen überall: schon ohne Geräte ist der Zähler nicht 0
    await expect(page.getByTestId('gym-setup-count')).toContainText('Übungen ausführbar');
    const [exercise] = await createEquipment(page, deviceName);
    await expect(page).toHaveURL(/\/setup$/);
    await synced(page);

    await page.goto(`/gyms/${gymId}`);
    await expect(page.getByTestId('gym-exercise-count')).not.toHaveText('0');
    const tab = page.getByRole('tab', { name: 'Ausführbare Übungen' });
    if (await tab.isVisible()) await tab.click();
    await page.getByTestId('executable-search').fill(exercise!);
    const row = page.getByTestId('executable-row').filter({ hasText: exercise! }).first();
    await expect(row).toContainText(`über ${deviceName}`);
    await expectAccessible(page);

    await row.getByTestId('executable-exclude').click();
    await expect(page.getByTestId('executable-excluded')).toContainText('Ausgeschlossen · 1');
    await synced(page);
    // Nach dem Neuladen kommt der Ausschluss vom Server
    await page.reload();
    if (await tab.isVisible()) await tab.click();
    await expect(page.getByTestId('executable-excluded')).toContainText('Ausgeschlossen · 1');
    await page.context().close();
  });
});

test.describe('Verlauf, Rückgängig und Melden (#88)', () => {
  test.describe.configure({ timeout: 120_000 });
  test('B sieht die Änderung von A ohne Person, nimmt sie zurück und meldet das Gym', async ({
    browser,
  }, testInfo) => {
    const token = `${Date.now().toString(36)}${testInfo.project.name.slice(0, 3)}`;
    const name = `Verlaufhalle ${token}`;

    // Person A: Gym anlegen und den Namen über „Angaben ändern“ korrigieren
    const a = await person(browser, testInfo);
    const gymId = await createGym(a.page, name, `Ort ${token}`);
    await synced(a.page);
    await a.page.goto(`/gyms/${gymId}`);
    await a.page.getByTestId('gym-menu').click();
    await a.page.getByRole('dialog').getByRole('button', { name: 'Angaben ändern' }).click();
    const master = a.page.getByRole('dialog');
    await master.getByTestId('gym-master-name').fill(`${name} falsch`);
    await expectAccessible(a.page);
    await master.getByTestId('gym-master-save').click();
    await expect(master).toBeHidden();
    await synced(a.page);
    await a.page.context().close();

    // Person B: Verlauf mit „von einem Mitglied“, Rückgängig
    const b = await person(browser, testInfo);
    await b.page.goto(`/gyms/${gymId}/history`);
    const history = b.page.getByTestId('gym-history');
    const entry = history
      .getByTestId('gym-history-entry')
      .filter({ hasText: 'Angaben geändert', hasNotText: 'nimmt eine Änderung zurück' })
      .first();
    await expect(entry).toContainText(`Name ${name} → ${name} falsch`);
    await expect(entry).toContainText('von einem Mitglied');
    await expectAccessible(b.page);
    await entry.getByTestId('gym-history-revert').click();
    await synced(b.page);
    await expect(entry).toContainText('Rückgängig gemacht');
    // Das Rückgängig steht selbst im Verlauf, ohne neu zu laden
    await expect(
      history.getByTestId('gym-history-entry').filter({ hasText: 'nimmt eine Änderung zurück' }),
    ).toHaveCount(1);

    // Die Gym-Seite trägt wieder den alten Namen; Melden über das Menü
    await b.page.goto(`/gyms/${gymId}`);
    await expect(b.page.getByRole('heading', { level: 2, name })).toBeVisible();
    await b.page.getByTestId('gym-menu').click();
    await b.page.getByRole('dialog').getByRole('button', { name: 'Melden' }).click();
    const report = b.page.getByRole('dialog');
    await report.getByText('Falsche Angaben').click();
    await expectAccessible(b.page);
    await report.getByTestId('abuse-send').click();
    await expect(b.page.getByText('Danke, die Meldung ist eingegangen.')).toBeVisible();
    await b.page.context().close();
  });
});

test.describe('Homegym anlegen und teilen (#89)', () => {
  test.describe.configure({ timeout: 150_000 });
  test('A legt ein Homegym an und teilt es; B nutzt es zum Ansehen mit, bis A den Zugriff beendet', async ({
    browser,
  }, testInfo) => {
    const name = `Keller ${Date.now().toString(36)}${testInfo.project.name.slice(0, 3)}`;

    // Person A: Homegym anlegen (nur ein Name), danach Vorlage und Geräteliste
    const a = await person(browser, testInfo);
    await openSearch(a.page);
    await a.page.getByTestId('homegym-add').click();
    const sheet = a.page.getByRole('dialog', { name: 'Homegym anlegen' });
    await expect(sheet.getByTestId('homegym-name')).toHaveValue('Homegym');
    await sheet.getByTestId('homegym-name').fill(name);
    await expectAccessible(a.page);
    await sheet.getByTestId('homegym-create').click();
    // Homegyms beginnen bei der Vorlage (#135); hier ohne Vorlage
    await expect(a.page).toHaveURL(/\/gyms\/[0-9a-f-]+\/template$/);
    await a.page.getByTestId('template-none').click();
    await expect(a.page).toHaveURL(/\/gyms\/[0-9a-f-]+\/setup$/);
    const gymId = a.page.url().split('/').at(-2)!;
    await synced(a.page);

    // Nie in der Suche, aber unter „Deine Gyms“ als Homegym
    await openSearch(a.page);
    await expect(a.page.getByTestId('gym-results')).toContainText(name);
    await a.page.getByTestId('gym-search').fill(name);
    await expect(a.page.getByText(/Kein Gym gefunden/)).toBeVisible();

    // Teilen: „Nur ansehen“ ist vorgewählt
    await a.page.goto(`/gyms/${gymId}`);
    await expect(a.page.getByRole('heading', { level: 2, name })).toBeVisible();
    await a.page.getByTestId('gym-share').click();
    const share = a.page.getByRole('dialog', { name: 'Homegym teilen' });
    await expect(share.getByRole('radio', { name: 'Nur ansehen' })).toBeChecked();
    await expectAccessible(a.page);
    await share.getByTestId('gym-share-create').click();
    const link = await share.getByTestId('gym-share-link').inputValue();
    expect(link).toMatch(/\/share\/gym\/[A-Za-z0-9_-]{22}$/);
    await expectAccessible(a.page);
    await a.page.keyboard.press('Escape');
    await synced(a.page);

    // Person B: Vorschau und „Mitnutzen“
    const b = await person(browser, testInfo);
    await b.page.goto(new URL(link).pathname);
    await expect(b.page.getByTestId('shared-gym-name')).toHaveText(name);
    await expectAccessible(b.page);
    await b.page.getByTestId('shared-gym-join').click();
    await expect(b.page).toHaveURL(new RegExp(`/gyms/${gymId}$`));
    await expect(b.page.getByTestId('gym-shared')).toBeVisible();
    await expect(b.page.getByTestId('gym-view-only')).toBeVisible();
    await expect(b.page.getByTestId('equipment-add')).toHaveCount(0);
    await expectAccessible(b.page);

    // A: eine Person nutzt mit; „Zugriff für alle beenden“
    await a.page.reload();
    await a.page.getByTestId('gym-share').click();
    const again = a.page.getByRole('dialog', { name: 'Homegym teilen' });
    await expect(again.getByTestId('gym-share-members')).toContainText('1 Personen nutzen mit');
    await again.getByTestId('gym-share-end').click();
    await a.page
      .getByRole('dialog', { name: 'Zugriff für alle beenden?' })
      .getByRole('button', { name: 'Beenden' })
      .click();
    await expect(again.getByTestId('gym-share-members')).toContainText('Noch niemand');
    await a.page.context().close();

    // B: nach dem Abgleich der Hinweis mit der Kopie
    await b.page.goto('/gyms');
    await synced(b.page);
    await expect(b.page.getByTestId('ended-homegym')).toContainText(name, { timeout: 30_000 });
    await expectAccessible(b.page);
    await b.page.getByTestId('ended-homegym-copy').click();
    await expect(b.page.getByRole('heading', { level: 2, name })).toBeVisible();
    await expect(b.page.getByTestId('gym-share')).toBeVisible();
    await b.page.context().close();
  });
});

test.describe('Gym bestücken über Hersteller und Vorlagen (#135)', () => {
  test.describe.configure({ timeout: 120_000 });

  /** Modelle wie aus der erfundenen Beispielquelle (docs/hersteller/beispiel/, ADR 0103). */
  const BEISPIEL = [
    ['bw-1003', 'Lat Pulldown', 'eq-lat-pulldown', 5, 120, 'current'],
    ['bw-1002', 'Seated Leg Curl', 'eq-leg-curl-seated', 5, 100, 'current'],
    ['bw-0900', 'Chest Press Gen 1', null, 5, 90, 'discontinued'],
  ] as const;

  test('weist dem Gym Hersteller zu und zeigt deren Modelle mit Gewichtsbereichen in der Abhakliste', async ({
    page,
  }) => {
    const token = Date.now().toString(36);
    await page.route(/\/api\/manufacturers\/[0-9a-f-]+\/models$/, (route) =>
      route.fulfill({
        json: {
          manufacturerId: route.request().url().split('/').at(-2),
          name: 'gym80',
          models: BEISPIEL.map(([id, name, deviceTypeId, weightMin, weightMax, status], index) => ({
            id: `00000000-0000-4000-8000-00000000000${index}`,
            version: 1,
            name: `${name} ${id}`,
            typeId: 'eq-machine',
            deviceTypeId,
            modelText: null,
            productLine: null,
            weightKind: 'stack',
            weightMin,
            weightMax,
            weightStep: 5,
            status,
            manufacturerId: route.request().url().split('/').at(-2),
            sourceId: null,
            sourceAsOf: '2026-11-30',
            exerciseIds: [],
          })),
        },
      }),
    );
    await page.goto('/gyms/new');
    await page.getByRole('textbox', { name: /^Name/ }).fill(`Herstellerstudio ${token}`);
    await page.getByRole('textbox', { name: /^Ort/ }).fill(`Ort ${token}`);
    await page.getByTestId('gym-next').click();
    await expect(page).toHaveURL(/\/gyms\/[0-9a-f-]{36}\/manufacturers$/);
    const gymId = page.url().split('/').at(-2)!;

    // Suche über Aliasnamen
    await page.getByRole('combobox', { name: 'Hersteller suchen' }).fill('gym 8');
    await page.getByTestId('makers-matches').getByRole('button', { name: /gym80/ }).click();
    await expect(page.getByTestId('makers-chosen')).toContainText('gym80');
    await expectAccessible(page);
    await page.getByTestId('makers-next').click();

    await expect(page).toHaveURL(new RegExp(`/gyms/${gymId}/stock$`));
    await expect(page.getByText('Gym anlegen · Schritt 4 von 4')).toBeVisible();
    await expect(page.getByText('Lat Pulldown bw-1003')).toBeVisible();
    await expect(page.getByText('5–120 kg').first()).toBeVisible();
    await expect(page.getByText(/eingestellt/)).toBeVisible();
    await page.getByRole('checkbox', { name: /Lat Pulldown bw-1003/ }).check();
    await expect(page.getByTestId('stock-count')).toContainText('1 Gerät ausgewählt');
    await expectAccessible(page);

    // Zuweisung auf der Gym-Seite sichtbar und änderbar
    await page.goto(`/gyms/${gymId}`);
    await expect(page.getByTestId('gym-makers')).toContainText('gym80');
    await page.getByTestId('gym-makers-edit').click();
    await expect(page).toHaveURL(new RegExp(`/gyms/${gymId}/manufacturers\\?edit=1$`));
    await expect(page.getByTestId('makers-chosen')).toContainText('gym80');
  });
});

test.describe('Falsch zugeordnete Geräte entfernen (ADR 0119)', () => {
  test.describe.configure({ timeout: 150_000 });
  test('B stimmt für das Entfernen, A nimmt das eigene Gerät sofort heraus', async ({
    browser,
  }, testInfo) => {
    const token = `${Date.now().toString(36)}${testInfo.project.name.slice(0, 3)}`;
    const deviceName = `Fehlgerät ${token}`;

    // Person A: Gym anlegen und ein Gerät erfassen
    const a = await person(browser, testInfo);
    const gymId = await createGym(a.page, `Entfernhalle ${token}`, `Essen ${token}`);
    await createEquipment(a.page, deviceName);
    await expect(a.page.getByTestId('gym-setup')).toContainText(deviceName);
    await synced(a.page);

    // Person B: ohne Bezug zum Gym zählt die Stimme nur für B
    const b = await person(browser, testInfo);
    await b.page.goto(`/gyms/${gymId}`);
    await b.page.getByTestId('gym-page').getByRole('link', { name: deviceName }).click();
    await expect(b.page).toHaveURL(new RegExp(`/gyms/${gymId}/equipment/[0-9a-f-]{36}$`));
    const hint = b.page.getByTestId('equipment-removal-hint');
    await expect(hint).toContainText('sobald 2 Personen');
    await expect(hint).toContainText('Deine Stimme zählt erst');
    await expect(b.page.getByRole('button', { name: 'Aus dem Gym nehmen' })).toHaveCount(0);
    await expectAccessible(b.page);
    await b.page.getByRole('button', { name: 'Falsch zugeordnet' }).click();
    await expect(b.page.getByText(new RegExp(`${deviceName} ist für dich weg`))).toBeVisible();
    await synced(b.page);
    await b.page.context().close();

    // Person A: für alle noch da; „Aus dem Gym nehmen“ mit Rückfrage
    await a.page.goto(`/gyms/${gymId}`);
    await expect(a.page.getByTestId('gym-equipment-count')).toHaveText('1');
    await a.page
      .getByRole('button', { name: `Aktionen für ${deviceName}` })
      .first()
      .click();
    await a.page.getByRole('menuitem', { name: 'Aus dem Gym nehmen' }).click();
    const confirm = a.page.getByRole('dialog', { name: `${deviceName} aus dem Gym nehmen?` });
    await expectAccessible(a.page);
    await confirm.getByRole('button', { name: 'Aus dem Gym nehmen' }).click();
    await expect(a.page.getByText(`${deviceName} ist nicht mehr im Gym.`)).toBeVisible();
    await synced(a.page);
    await expect(a.page.getByTestId('gym-equipment-count')).toHaveText('0');
    await a.page.context().close();
  });
});
