import { type Browser, type BrowserContext, type Page, type TestInfo } from '@playwright/test';

import {
  expect,
  expectAccessible,
  signInOtherPerson,
  test,
  waitForServiceWorker,
} from './fixtures';

/**
 * Aktives Training (#65). Jeder Test nutzt eine eigene Person: Es gibt je Person nur ein aktives Training (FR-01), und
 * die Projekte laufen parallel.
 */

/** Eigene Person mit den Geräteeinstellungen des Projekts (Smartphone, Tablet, Desktop). */
async function person(
  browser: Browser,
  info: TestInfo,
): Promise<{ context: BrowserContext; page: Page; device: () => Promise<BrowserContext> }> {
  const other = await signInOtherPerson(browser);
  const storageState = await other.context.storageState();
  await other.context.close();
  const {
    viewport,
    userAgent,
    deviceScaleFactor,
    isMobile,
    hasTouch,
    locale,
    timezoneId,
    baseURL,
  } = info.project.use;
  const options = {
    viewport,
    userAgent,
    deviceScaleFactor,
    isMobile,
    hasTouch,
    locale,
    timezoneId,
    baseURL,
  };
  const context = await browser.newContext({ ...options, storageState });
  const device = () => browser.newContext({ ...options, storageState });
  return { context, page: await context.newPage(), device };
}

/** Bibliothek spiegeln und einen Plan mit drei Übungen anlegen; liefert den Plannamen. */
async function createPlan(page: Page, queries: string[]): Promise<string> {
  await page.goto('/exercises');
  await expect(page.getByTestId('exercise-count')).toHaveText(/\d\.\d{3} Übungen/, {
    timeout: 30_000,
  });
  const name = `Training ${Date.now().toString(36)}`;
  await page.goto('/plans/new');
  await page.getByTestId('plan-name').fill(name);
  await page.getByTestId('plan-next').click();
  await expect(page).toHaveURL(/\/plans\/[0-9a-f-]{36}$/);
  await page.getByTestId('plan-add-exercise').click();
  const sheet = page.getByRole('dialog', { name: 'Übung hinzufügen' });
  for (const query of queries) {
    await sheet.getByRole('searchbox', { name: 'Übungen suchen' }).fill(query);
    // Erst klicken, wenn die Liste zur Suche passt; sonst landet ein Treffer der vorigen Suche im Plan
    const first = sheet.getByTestId('picker-list').getByTestId('picker-row').first();
    await expect(first).toContainText(query);
    await first.click();
  }
  await sheet.getByTestId('picker-done').click();
  await expect(sheet).toBeHidden();
  await page.getByTestId('plan-save').click();
  await expect(page).toHaveURL(/\/plans$/);
  return name;
}

/** Wiederholungen im Entwurf der aktuellen Übung, wie sie in der lokalen Datenbank stehen. */
function storedDraftReps(page: Page): Promise<number | undefined> {
  return page.evaluate(async () => {
    const names = (await indexedDB.databases())
      .map((db) => db.name ?? '')
      .filter((name) => name.startsWith('gymprint-data-'));
    for (const name of names) {
      const db = await new Promise<IDBDatabase>((resolve, reject) => {
        const request = indexedDB.open(name);
        request.onsuccess = () => resolve(request.result);
        request.onerror = () => reject(request.error);
      });
      if (!db.objectStoreNames.contains('active-workout')) continue;
      const rows = await new Promise<
        { state?: { exercises: { draft?: { reps?: number } }[]; currentIndex: number } }[]
      >((resolve, reject) => {
        const request = db.transaction('active-workout').objectStore('active-workout').getAll();
        request.onsuccess = () => resolve(request.result);
        request.onerror = () => reject(request.error);
      });
      db.close();
      const state = rows[0]?.state;
      if (state) return state.exercises[state.currentIndex]?.draft?.reps;
    }
    return undefined;
  });
}

/** Erfasste Sätze im gespeicherten Stand und ob dort eine Pause läuft (vor dem Neuladen abwarten). */
function storedProgress(page: Page): Promise<string> {
  return page.evaluate(async () => {
    const names = (await indexedDB.databases())
      .map((db) => db.name ?? '')
      .filter((name) => name.startsWith('gymprint-data-'));
    for (const name of names) {
      const db = await new Promise<IDBDatabase>((resolve, reject) => {
        const request = indexedDB.open(name);
        request.onsuccess = () => resolve(request.result);
        request.onerror = () => reject(request.error);
      });
      if (!db.objectStoreNames.contains('active-workout')) continue;
      const rows = await new Promise<
        { state?: { exercises: { loggedSets: unknown[] }[]; rest?: unknown } }[]
      >((resolve, reject) => {
        const request = db.transaction('active-workout').objectStore('active-workout').getAll();
        request.onsuccess = () => resolve(request.result);
        request.onerror = () => reject(request.error);
      });
      db.close();
      const state = rows[0]?.state;
      if (state) {
        const sets = state.exercises.reduce((sum, exercise) => sum + exercise.loggedSets.length, 0);
        return `${sets} Sätze${state.rest ? ', Pause' : ''}`;
      }
    }
    return '';
  });
}

/** Noch nicht übertragene Änderungen in der Warteschlange der lokalen Datenbank. */
function pendingChanges(page: Page): Promise<number> {
  return page.evaluate(async () => {
    let count = 0;
    const names = (await indexedDB.databases())
      .map((db) => db.name ?? '')
      .filter((name) => name.startsWith('gymprint-data-'));
    for (const name of names) {
      const db = await new Promise<IDBDatabase>((resolve, reject) => {
        const request = indexedDB.open(name);
        request.onsuccess = () => resolve(request.result);
        request.onerror = () => reject(request.error);
      });
      if (db.objectStoreNames.contains('outbox')) {
        count += await new Promise<number>((resolve, reject) => {
          const request = db.transaction('outbox').objectStore('outbox').count();
          request.onsuccess = () => resolve(request.result);
          request.onerror = () => reject(request.error);
        });
      }
      db.close();
    }
    return count;
  });
}

/** Wischt die Pausen-Schublade am Griff um `dy` Pixel (positiv nach unten), auf Touch-Geräten mit dem Finger. */
async function swipeRest(page: Page, dy: number): Promise<void> {
  // Erst wenn das Ausfahren vorbei ist, steht der Griff still
  await page
    .getByTestId('rest')
    .evaluate((rest) =>
      Promise.all(
        rest
          .getAnimations({ subtree: true })
          .map((animation) => animation.finished.catch(() => undefined)),
      ),
    );
  const box = (await page.getByTestId('rest-toggle').boundingBox())!;
  const x = box.x + box.width / 2;
  const y = box.y + box.height / 2;
  const steps = [0.25, 0.5, 0.75, 1].map((share) => y + dy * share);
  if (test.info().project.use.hasTouch) {
    const cdp = await page.context().newCDPSession(page);
    const touch = (type: string, at?: number) =>
      cdp.send('Input.dispatchTouchEvent', {
        type,
        touchPoints: at === undefined ? [] : [{ x, y: at }],
      });
    await touch('touchStart', y);
    for (const at of steps) await touch('touchMove', at);
    await touch('touchEnd');
    await cdp.detach();
    return;
  }
  await page.mouse.move(x, y);
  await page.mouse.down();
  for (const at of steps) await page.mouse.move(x, at);
  await page.mouse.up();
}

/** Schiebt die laufende Pause zur Leiste zu, damit die Übungen darüber frei liegen. */
async function collapseRest(page: Page): Promise<void> {
  await expect(page.getByTestId('rest-countdown')).toBeVisible();
  await page.getByTestId('rest-toggle').click();
  await expect(page.getByTestId('rest-bar')).toBeVisible();
}

function completeButton(page: Page) {
  return page.getByTestId('complete-set');
}

/**
 * Zeit vom Tippen auf „Satz abschließen“ bis zur sichtbaren Bestätigung (Ziel unter 100 ms): Start beim
 * `pointerdown`, Ende im nächsten Frame nach dem Erscheinen des Bestätigungsbands.
 */
async function measureCompletion(page: Page): Promise<number> {
  const measured = page.evaluate(
    () =>
      new Promise<number>((resolve) => {
        let start = 0;
        document.addEventListener('pointerdown', () => (start = performance.now()), {
          capture: true,
          once: true,
        });
        const observer = new MutationObserver(() => {
          if (start && document.querySelector('[data-testid="confirm-band"]')) {
            observer.disconnect();
            requestAnimationFrame(() => resolve(performance.now() - start));
          }
        });
        observer.observe(document.body, { childList: true, subtree: true });
      }),
  );
  await completeButton(page).click();
  return measured;
}

test.describe('Aktives Training', () => {
  test(
    'läuft offline mit drei Übungen durch, übersteht Neuladen und erscheint auf dem zweiten Gerät',
    { tag: '@zeitkritisch' },
    async ({ browser }, info) => {
      test.slow();
      const { context, page, device } = await person(browser, info);
      const plan = await createPlan(page, ['Kniebeuge', 'Bankdrücken', 'Rudern']);
      await waitForServiceWorker(page);

      // Mittelklasse-Smartphone nachstellen (nur Chromium kennt die CPU-Drosselung)
      if (info.project.name.includes('chromium')) {
        const cdp = await context.newCDPSession(page);
        await cdp.send('Emulation.setCPUThrottlingRate', { rate: 4 });
      }

      await context.setOffline(true);
      await page
        .getByTestId('plan-list')
        .getByRole('link', { name: `${plan} starten` })
        .click();
      await expect(page).toHaveURL(/\/workout$/);
      await expect(page.getByRole('heading', { level: 1, name: plan })).toBeVisible();
      await expect(page.getByTestId('workout-sync')).toHaveText(/Offline gesichert/);
      await expect(page.getByRole('progressbar', { name: 'Fortschritt' })).toHaveAttribute(
        'aria-valuetext',
        '0 von 9 Sätzen',
      );

      // Der Hinweis „Plan gespeichert.“ liegt sonst über der Daumenzone
      await expect(page.getByText('Plan gespeichert.')).toBeHidden({ timeout: 15_000 });
      // Abnahmekriterium 18: Ein planmäßiger Satz braucht genau ein Tippen; Bestätigung unter 100 ms
      const active = page.getByTestId('active-set');
      const elapsed = await measureCompletion(page);
      info.annotations.push({
        type: 'Satzabschluss bis Bestätigung',
        description: `${elapsed.toFixed(1)} ms (${info.project.name})`,
      });
      console.log(`Satzabschluss bis Bestätigung: ${elapsed.toFixed(1)} ms (${info.project.name})`);
      expect(elapsed).toBeLessThan(100);
      const band = page.getByTestId('confirm-band');
      await expect(band).toContainText('Satz 1');
      await expect(page.getByRole('progressbar', { name: 'Fortschritt' })).toHaveAttribute(
        'aria-valuetext',
        '1 von 9 Sätzen',
      );

      // Rückgängig nimmt den Satz zurück
      await band.getByRole('button', { name: 'Rückgängig' }).click();
      await expect(page.getByRole('progressbar', { name: 'Fortschritt' })).toHaveAttribute(
        'aria-valuetext',
        '0 von 9 Sätzen',
      );

      // Abweichung mit Schnellchip, dann alle drei Sätze der ersten Übung
      await active.getByRole('button', { name: '−2 Wdh.' }).click();
      await expect(active.getByRole('spinbutton', { name: 'Wiederholungen' })).toHaveValue('8');
      await completeButton(page).click();
      // Der geänderte Wert gilt auch für den nächsten Satz (FR-26)
      await expect(active.getByRole('spinbutton', { name: 'Wiederholungen' })).toHaveValue('8');
      await completeButton(page).click();
      await completeButton(page).click();
      // Automatischer Wechsel zur zweiten Übung (FA-WORK-06)
      const second = page.locator('[data-exercise="1"]');
      await expect(second.getByRole('button', { expanded: true })).toBeVisible();
      await expect(page.locator('[data-exercise="0"]')).toContainText('3 von 3 Sätzen');

      // Mitten im Satz geänderter Wert übersteht das Neuladen (auch offline)
      await collapseRest(page);
      await active.getByRole('button', { name: '+1 Wdh.' }).click();
      await expect(active.getByRole('spinbutton', { name: 'Wiederholungen' })).toHaveValue('11');
      // Erst neu laden, wenn der Wert in IndexedDB steht (die Transaktion braucht unter Drosselung etwas)
      await expect.poll(() => storedDraftReps(page)).toBe(11);
      await page.reload();
      await expect(page.getByRole('heading', { level: 1, name: plan })).toBeVisible();
      await expect(
        page.locator('[data-exercise="1"]').getByRole('button', { expanded: true }),
      ).toBeVisible();
      await expect(
        page.getByTestId('active-set').getByRole('spinbutton', { name: 'Wiederholungen' }),
      ).toHaveValue('11');
      await expect(page.getByRole('progressbar', { name: 'Fortschritt' })).toHaveAttribute(
        'aria-valuetext',
        '3 von 9 Sätzen',
      );

      // Korrektur eines erledigten Satzes der ersten Übung (FA-LOG-03)
      await collapseRest(page);
      await page.locator('[data-exercise="0"]').getByRole('button', { expanded: false }).click();
      await page.getByRole('button', { name: /^Satz 1: .*korrigieren$/ }).click();
      const edit = page.getByRole('dialog', { name: 'Satz 1 korrigieren' });
      await edit.getByRole('button', { name: 'Wiederholungen um 1 Wdh. erhöhen' }).click();
      await edit.getByTestId('set-edit-save').click();
      await expect(
        page.getByRole('button', { name: /^Satz 1: .*× 9 erledigt, korrigieren$/ }),
      ).toBeVisible();
      await page.locator('[data-exercise="1"]').getByRole('button', { expanded: false }).click();

      // Restliche sechs Sätze
      for (let i = 0; i < 6; i++) await completeButton(page).click();
      await expect(page.getByRole('progressbar', { name: 'Fortschritt' })).toHaveAttribute(
        'aria-valuetext',
        '9 von 9 Sätzen',
      );
      await expect(page.getByTestId('finish')).toBeVisible();

      // Wieder online: Das zweite Gerät sieht den Zwischenstand
      await context.setOffline(false);
      await expect(page.getByTestId('workout-sync')).toHaveText('Alles übertragen', {
        timeout: 20_000,
      });
      const other = await device();
      const pageB = await other.newPage();
      await pageB.goto('/workout');
      await expect(pageB.getByRole('heading', { level: 1, name: plan })).toBeVisible();
      await expect(pageB.getByRole('progressbar', { name: 'Fortschritt' })).toHaveAttribute(
        'aria-valuetext',
        '9 von 9 Sätzen',
      );

      // Beenden speichert die Einheit; das zweite Gerät hat danach kein Training mehr
      await page.getByTestId('finish').click();
      const confirm = page.getByRole('dialog', { name: 'Training beenden?' });
      await confirm.getByRole('button', { name: 'Training speichern' }).click();
      // Danach die Detailansicht der Einheit (FA-WORK-12, Inhalt mit #67)
      await expect(page).toHaveURL(/\/result\/[0-9a-f-]{36}$/);
      await expect(page.getByText('Training gespeichert')).toBeVisible();
      await page.goto('/workout');
      await expect(page.getByRole('heading', { name: 'Kein Training aktiv' })).toBeVisible();
      await other.close();
    },
  );

  test('fragt bei einem zweiten Start nach und setzt fort (FR-01)', async ({ browser }, info) => {
    const { page } = await person(browser, info);
    const plan = await createPlan(page, ['Bankdrücken']);
    const card = page.getByTestId('plan-list').getByRole('link', { name: `${plan} starten` });
    await card.click();
    await completeButton(page).click();
    await expect(page.getByRole('progressbar', { name: 'Fortschritt' })).toHaveAttribute(
      'aria-valuetext',
      '1 von 3 Sätzen',
    );

    // Zurück-Geste fragt nach und lässt das Training gespeichert
    await page.goBack();
    const leave = page.getByRole('dialog', { name: 'Training verlassen?' });
    await leave.getByRole('button', { name: 'Verlassen' }).click();
    await page.goto('/plans');
    await page
      .getByTestId('plan-list')
      .getByRole('link', { name: `${plan} starten` })
      .click();
    const sheet = page.getByRole('dialog', { name: 'Es läuft schon ein Training' });
    await expect(sheet).toContainText('erfasste Sätze: 1');
    await sheet.getByRole('button', { name: 'Laufendes fortsetzen' }).click();
    await expect(page).toHaveURL(/\/workout$/);
    await expect(page.getByRole('progressbar', { name: 'Fortschritt' })).toHaveAttribute(
      'aria-valuetext',
      '1 von 3 Sätzen',
    );
  });

  test('zeigt im Tablet-Querformat drei Spalten und bedient sich per Tastatur', async ({
    browser,
  }, info) => {
    const { page } = await person(browser, info);
    const plan = await createPlan(page, ['Bankdrücken', 'Kniebeuge']);
    await page.setViewportSize({ width: 1024, height: 768 });
    await page
      .getByTestId('plan-list')
      .getByRole('link', { name: `${plan} starten` })
      .click();
    await expect(page).toHaveURL(/\/workout$/);

    // Artboard `TabletTraining`: Übungsliste, aktiver Satz, Verlauf und Ausführung
    const list = page.getByRole('navigation', { name: 'Übungen' });
    // Zwei Übungen und „Übung hinzufügen“ (#72)
    await expect(list.getByRole('button')).toHaveCount(3);
    await expect(list.getByRole('button', { name: 'Übung hinzufügen' })).toBeVisible();
    await expect(list.getByRole('button', { name: /Bankdrücken/ })).toHaveAttribute(
      'aria-current',
      'step',
    );
    const side = page.getByRole('complementary', { name: 'Verlauf und Ausführung' });
    await expect(side.getByRole('heading', { name: 'Dieses Training' })).toBeVisible();
    await expect(side.getByRole('heading', { name: 'Letztes Mal' })).toBeVisible();

    // Klärung #23 Punkt 8: ↑/↓ Wiederholungen, ←/→ Gewicht, Enter abschließen, U rückgängig, N nächste Übung
    const active = page.getByTestId('active-set');
    await page.locator('body').click({ position: { x: 5, y: 5 } });
    await page.keyboard.press('ArrowUp');
    await expect(active.getByRole('spinbutton', { name: 'Wiederholungen' })).toHaveValue('11');
    await page.keyboard.press('ArrowRight');
    await expect(active.getByRole('spinbutton', { name: 'Gewicht' })).toHaveValue('22,5');
    await page.keyboard.press('Enter');
    await expect(page.getByTestId('confirm-band')).toContainText('Satz 1 · 22,5 kg × 11');
    await expect(side.getByRole('button', { name: /^Satz 1: 22,5 kg × 11/ })).toBeVisible();
    await page.keyboard.press('u');
    await expect(page.getByTestId('confirm-band')).toBeHidden();
    await expect(side.getByText('Noch kein Satz erfasst.')).toBeVisible();
    await page.keyboard.press('n');
    await expect(list.getByRole('button', { name: /Kniebeuge/ })).toHaveAttribute(
      'aria-current',
      'step',
    );
    await expect(page.getByRole('heading', { level: 2, name: 'Kniebeuge' })).toBeVisible();
  });

  test('zeigt die Ausführung der aktuellen Übung und hält die Animationen der Einheit offline bereit (ADR 0118)', async ({
    browser,
  }, info) => {
    test.slow();
    const { context, page } = await person(browser, info);
    const plan = await createPlan(page, ['Kniebeuge', 'Bizepscurl']);
    await waitForServiceWorker(page);
    await page
      .getByTestId('plan-list')
      .getByRole('link', { name: `${plan} starten` })
      .click();
    await expect(page).toHaveURL(/\/workout$/);

    // Beim Start vorab geladen: Standbild und Clip beider Übungen liegen in der Ablage des Service Workers
    await expect
      .poll(
        () =>
          page.evaluate(async () => {
            const cache = await caches.open('gp-exercise-media');
            return (await cache.keys())
              .map((request) => new URL(request.url).pathname)
              .filter((path) => /\.(webp|webm|mp4)$/.test(path)).length;
          }),
        { timeout: 20_000 },
      )
      .toBeGreaterThanOrEqual(4);

    // Eine Spalte (Smartphone, schmaler Desktop) oder drei Spalten (Tablet quer)
    const howTo = page.getByTestId('how-to');
    await expect(howTo.or(page.getByTestId('how-to-card'))).toBeVisible();
    const single = (await howTo.count()) > 0;
    if (single) {
      // Eine Spalte: kleiner Clip neben der Übung, groß mit Beschreibung im Sheet
      await expect(howTo.getByLabel('Animation der Übung Kniebeuge')).toBeVisible();
      await howTo.getByRole('button', { name: 'Ausführung ansehen: Kniebeuge' }).click();
      const sheet = page.getByRole('dialog', { name: 'Kniebeuge' });
      await expect(sheet.getByLabel('Animation der Übung Kniebeuge')).toBeVisible();
      await page.keyboard.press('Escape');
      await expect(sheet).toBeHidden();
    } else {
      // Drei Spalten: Clip in der Karte „Ausführung“ der rechten Spalte
      const card = page.getByTestId('how-to-card');
      await expect(card.getByLabel('Animation der Übung Kniebeuge')).toBeVisible();
    }

    // Offline wechselt die nächste Übung ihren Clip aus der Ablage, ohne Hinweis auf fehlende Verbindung
    await context.setOffline(true);
    if (single) {
      await page.getByRole('button', { name: /^Bizepscurl/ }).click();
    } else {
      await page.locator('body').click({ position: { x: 5, y: 5 } });
      await page.keyboard.press('n');
    }
    const next = page.getByLabel('Animation der Übung Bizepscurl');
    await expect(next).toBeVisible();
    await expect
      .poll(() => next.evaluate((video: HTMLVideoElement) => video.readyState), { timeout: 10_000 })
      .toBeGreaterThanOrEqual(1);
    await expect(
      page.getByText('Die Animation ist gerade nicht verfügbar.', { exact: false }),
    ).toHaveCount(0);
  });

  test('Pause läuft über Neuladen weiter, endet zur richtigen Zeit und lässt sich verlängern und überspringen', async ({
    browser,
  }, info) => {
    const { page } = await person(browser, info);
    await page.clock.install();
    const plan = await createPlan(page, ['Bankdrücken', 'Kniebeuge']);
    await page
      .getByTestId('plan-list')
      .getByRole('link', { name: `${plan} starten` })
      .click();
    await expect(page).toHaveURL(/\/workout$/);

    // FA-WORK-04: Nach dem Satz startet die Pause aus dem Plan (90 s), der nächste Satz steht schon darüber
    await completeButton(page).click();
    const countdown = page.getByTestId('rest-countdown');
    await expect(countdown).toHaveText(/^1:(30|29|28)$/);
    await expect(page.getByTestId('rest-next')).toContainText('Satz 2');
    await expect(page.getByTestId('rest-status')).toHaveText(/Pause gestartet/);
    // Barrierefreiheit dieses Zustands (#127, Prüfliste Pause)
    await expectAccessible(page);
    await page.getByTestId('rest-extend').click();
    await expect(countdown).toHaveText(/^(2:00|1:5\d)$/);

    // Die Pause fährt von unten aus; nach unten wischen lässt nur die Zeit in einer Leiste stehen, nach oben öffnet sie
    // Trefferfläche im Training mindestens 56 px (docs/04)
    expect((await page.getByTestId('rest-toggle').boundingBox())!.height).toBeGreaterThanOrEqual(
      56,
    );
    // Auch auf einem niedrigen Bildschirm bleibt der Griff erreichbar
    const size = page.viewportSize()!;
    await page.setViewportSize({ width: 360, height: 568 });
    await expect(page.getByTestId('rest-toggle')).toBeInViewport({ ratio: 1 });
    await expect(completeButton(page)).toBeInViewport({ ratio: 1 });
    await page.setViewportSize(size);
    // Die Prüfungen auf Barrierefreiheit laufen in echter Zeit mit (in der CI rund 15 s). Ohne die Verlängerung stünde
    // die Pause hier schon unter 1:30
    const extended = /^(2:00|1:[345]\d)$/;
    await swipeRest(page, 120);
    await expect(countdown).toBeHidden();
    await expect(page.getByTestId('rest-bar-countdown')).toHaveText(extended);
    await expect(completeButton(page)).toBeVisible();
    await expectAccessible(page);
    await swipeRest(page, -120);
    await expect(countdown).toBeVisible();

    // Neuladen: Die Restzeit kommt aus dem gespeicherten Endzeitpunkt
    await page.reload();
    await expect(countdown).toHaveText(extended);
    await page.clock.fastForward('01:00');
    await expect(countdown).toHaveText(/^(1:00|0:[345]\d)$/);
    await page.clock.fastForward('01:01');
    await expect(page.getByTestId('rest')).toBeHidden();
    await expect(page.getByTestId('rest-status')).toHaveText('Pause vorbei');

    // Überspringen beendet die nächste Pause sofort
    await completeButton(page).click();
    await expect(page.getByTestId('rest')).toBeVisible();
    await page.getByTestId('rest-skip').click();
    await expect(page.getByTestId('rest')).toBeHidden();
  });

  test('schließt den nächsten Satz aus der Pausen-Benachrichtigung ab und überträgt ihn (FA-LOG-07)', async ({
    browser,
  }, info) => {
    test.skip(
      !info.project.name.includes('chromium'),
      'Zugriff auf den Service Worker nur in Chromium',
    );
    const { context, page, device } = await person(browser, info);
    await context.grantPermissions(['notifications']);
    const plan = await createPlan(page, ['Bankdrücken']);
    await waitForServiceWorker(page);
    await page
      .getByTestId('plan-list')
      .getByRole('link', { name: `${plan} starten` })
      .click();
    await completeButton(page).click();

    // Schon erlaubt: keine Frage in der Pause
    await expect(page.getByTestId('rest')).toBeVisible();
    await expect(page.getByTestId('notification-ask')).toBeHidden();

    // Bildschirm gesperrt bzw. App im Hintergrund
    const setVisibility = (state: 'hidden' | 'visible') =>
      page.evaluate((value) => {
        Object.defineProperty(document, 'visibilityState', {
          configurable: true,
          get: () => value,
        });
        document.dispatchEvent(new Event('visibilitychange'));
      }, state);
    await setVisibility('hidden');
    const [worker] = context.serviceWorkers();
    expect(worker).toBeTruthy();
    const titles = () =>
      worker!.evaluate(async () => {
        const scope = self as unknown as ServiceWorkerGlobalScope;
        return (await scope.registration.getNotifications({ tag: 'gp-rest' })).map(
          (item) => item.title + ' | ' + item.body,
        );
      });
    await expect
      .poll(titles)
      .toEqual([expect.stringMatching(/^Pause bis \d\d:\d\d \| Nächster Satz: .+ · Satz 2 · .+$/)]);

    // „Satz abschließen“ in der Benachrichtigung (der Service Worker schreibt selbst in IndexedDB)
    await worker!.evaluate(async () => {
      const scope = self as unknown as ServiceWorkerGlobalScope;
      const [notification] = await scope.registration.getNotifications({ tag: 'gp-rest' });
      scope.dispatchEvent(
        new NotificationEvent('notificationclick', {
          notification: notification!,
          action: 'complete-set',
        }),
      );
    });
    // Die App im Hintergrund liest den neuen Stand und bietet gleich den dritten Satz an
    await expect
      .poll(titles)
      .toEqual([expect.stringMatching(/^Pause bis \d\d:\d\d \| Nächster Satz: .+ · Satz 3 · .+$/)]);

    await setVisibility('visible');
    await expect(page.getByRole('progressbar', { name: 'Fortschritt' })).toHaveAttribute(
      'aria-valuetext',
      '2 von 3 Sätzen',
    );
    await expect(page.getByTestId('rest')).toBeVisible();
    await expect(page.getByTestId('workout-sync')).toHaveText('Alles übertragen', {
      timeout: 20_000,
    });
    const other = await device();
    const pageB = await other.newPage();
    await pageB.goto('/workout');
    await expect(pageB.getByRole('progressbar', { name: 'Fortschritt' })).toHaveAttribute(
      'aria-valuetext',
      '2 von 3 Sätzen',
    );
    await other.close();
  });

  test('öffnet den KI-Trainer im Training als Sheet, das Training läuft weiter (ADR 0124)', async ({
    browser,
  }, info) => {
    const { page } = await person(browser, info);
    const plan = await createPlan(page, ['Bankdrücken']);
    await page
      .getByTestId('plan-list')
      .getByRole('link', { name: `${plan} starten` })
      .click();
    await completeButton(page).click();
    const open = page.getByRole('button', { name: 'KI-Trainer öffnen' });
    // Trefferfläche im aktiven Training mindestens 56 × 56 px
    expect((await open.boundingBox())?.height).toBeGreaterThanOrEqual(56);
    await open.click();
    const sheet = page.getByRole('dialog', { name: 'KI-Trainer' });
    await expect(sheet.getByRole('textbox', { name: 'Nachricht an den Trainer' })).toBeVisible();
    await expectAccessible(page);
    await sheet.getByRole('button', { name: 'Chat schließen' }).click();
    await expect(sheet).toBeHidden();
    await expect(page).toHaveURL(/\/workout$/);
    await expect(page.getByTestId('workout-end')).toBeVisible();
  });

  test('bricht mit zweiter Bestätigung ab, ohne eine Einheit zu speichern (FR-02)', async ({
    browser,
  }, info) => {
    const { page } = await person(browser, info);
    const plan = await createPlan(page, ['Bankdrücken']);
    await page
      .getByTestId('plan-list')
      .getByRole('link', { name: `${plan} starten` })
      .click();
    await completeButton(page).click();
    await page.getByTestId('workout-end').click();
    const sheet = page.getByRole('dialog', { name: 'Training beenden?' });
    // Barrierefreiheit dieses Zustands (#127, Prüfliste TrainingBeenden)
    await expectAccessible(page);
    await expect(sheet.getByTestId('summary-sets')).toHaveText('1');
    await expect(sheet.getByTestId('summary-open')).toContainText('1 Übung mit 2 Sätzen');

    // Weitertrainieren schließt nur
    await sheet.getByRole('button', { name: 'Weitertrainieren' }).click();
    await expect(sheet).toBeHidden();
    await page.getByTestId('workout-end').click();
    await page
      .getByRole('dialog', { name: 'Training beenden?' })
      .getByRole('button', { name: 'Training abbrechen' })
      .click();
    const warning = page.getByRole('dialog', { name: 'Training abbrechen?' });
    await expect(warning).toContainText('keine Einheit gespeichert');
    await warning.getByRole('button', { name: 'Abbrechen und verwerfen' }).click();
    await expect(page).toHaveURL(/\/$/);
    await expect(page.getByText('Training abgebrochen')).toBeVisible();
    await page.goto('/workout');
    await expect(page.getByRole('heading', { name: 'Kein Training aktiv' })).toBeVisible();
  });

  test('schlägt nach 30 Minuten ohne Eingabe das Ende nach der letzten Eingabe vor (FA-RES-01)', async ({
    browser,
  }, info) => {
    const { page } = await person(browser, info);
    await page.clock.install();
    const plan = await createPlan(page, ['Bankdrücken']);
    await page
      .getByTestId('plan-list')
      .getByRole('link', { name: `${plan} starten` })
      .click();
    await completeButton(page).click();
    const lastInput = await page.evaluate(() =>
      new Intl.DateTimeFormat('de', { hour: '2-digit', minute: '2-digit' }).format(new Date()),
    );
    await page.clock.fastForward('31:00');
    await page.getByTestId('workout-end').click();
    const sheet = page.getByRole('dialog', { name: 'Training beenden?' });
    await expect(sheet.getByTestId('end-correction')).toContainText(`Ende um ${lastInput}`);
    await sheet.getByRole('button', { name: 'Training speichern' }).click();
    await expect(page).toHaveURL(/\/result\/[0-9a-f-]{36}$/);
  });
});

test.describe('Ergebnis (#67)', () => {
  /** Plan starten, ersten Satz mit optionaler Gewichtserhöhung abschließen und das Training speichern. */
  async function train(page: Page, plan: string, heavier: boolean): Promise<void> {
    await page.goto('/plans');
    await page
      .getByTestId('plan-list')
      .getByRole('link', { name: `${plan} starten` })
      .click();
    await expect(page).toHaveURL(/\/workout$/);
    const active = page.getByTestId('active-set');
    await expect(active.getByRole('spinbutton', { name: 'Gewicht' })).toBeVisible();
    if (heavier) await active.getByRole('button', { name: 'Gewicht um 2,5 kg erhöhen' }).click();
    await completeButton(page).click();
    if (heavier) {
      // Bestleistung sofort im Training hervorgehoben (FA-RES-04)
      await expect(page.getByTestId('confirm-band')).toContainText('Neue Bestleistung');
    }
    await page.getByTestId('workout-end').click();
    const sheet = page.getByRole('dialog', { name: 'Training beenden?' });
    await sheet.getByRole('button', { name: 'Training speichern' }).click();
    await expect(page).toHaveURL(/\/result\/[0-9a-f-]{36}$/);
  }

  test('zeigt Kennzahlen, speichert Bewertung und Notiz und hebt eine Bestleistung hervor', async ({
    browser,
  }, info) => {
    test.slow();
    const { page } = await person(browser, info);
    const plan = await createPlan(page, ['Bankdrücken']);

    // Erstes Training: noch keine Bestleistung und kein Vergleich
    await train(page, plan, false);
    const firstUrl = new URL(page.url()).pathname;
    await expect(page.getByRole('heading', { level: 1 })).toContainText(`${plan} · gespeichert`);
    await expect(page.getByTestId('result-sets')).toHaveText('1');
    await expect(page.getByTestId('result-first')).toBeVisible();
    await expect(page.getByTestId('result-record')).toHaveCount(0);
    // Trainierte Muskeln auf der Körperkarte (ADR 0121), erst sichtbar geladen
    const muscles = page.getByTestId('result-muscles');
    await muscles.scrollIntoViewIfNeeded();
    await expect(muscles.getByTestId('body-map')).toBeVisible();
    // Bankdrücken: Brust bzw. Trizeps hauptsächlich, je nach erstem Suchtreffer
    await expect(muscles.getByTestId('trained-muscles-primary')).toContainText(/Brust|Trizeps/);
    const ratings = page.getByRole('group', { name: 'Wie war das Training?' });
    await ratings.getByRole('button', { name: 'Gut', exact: true }).click();
    await page.getByRole('textbox', { name: 'Notiz' }).fill('Schulter frei');
    await page.getByRole('button', { name: 'Fertig' }).click();
    await expect(page).toHaveURL(/\/$/);

    // Zweites Training mit 2,5 kg mehr: Bestleistung als Karte, Vergleich mit dem letzten Mal
    await train(page, plan, true);
    const resultUrl = page.url();
    // Schwerstes Gewicht und geschätztes Maximum aus demselben Satz
    const records = page.getByTestId('result-record');
    await expect(records).toHaveCount(2);
    await expect(records.first()).toContainText(/Schwerstes Gewicht: 22,5 kg × \d+/);
    await expect(records.nth(1)).toContainText('Geschätztes Maximum');
    await expect(page.getByTestId('result-comparison')).toContainText('+2,5 kg');
    await expect(page.getByTestId('result-comparison')).toHaveAttribute('data-direction', 'up');

    // Nach dem Abgleich rechnet der Server: dieselben Werte, Hinweis auf Gerätewerte verschwindet
    await expect(page.getByTestId('result-local')).toBeHidden({ timeout: 20_000 });
    await page.reload();
    await expect(page).toHaveURL(resultUrl);
    await expect(records).toHaveCount(2);
    await expect(records.first()).toContainText('Bankdrücken');

    // Bewertung und Notiz der ersten Einheit sind gespeichert (FA-RES-03)
    await page.goto(firstUrl);
    await expect(
      page
        .getByRole('group', { name: 'Wie war das Training?' })
        .getByRole('button', { name: 'Gut', exact: true }),
    ).toHaveAttribute('aria-pressed', 'true');
    await expect(page.getByRole('textbox', { name: 'Notiz' })).toHaveValue('Schulter frei');
  });
});

test.describe('Erfassungsarten I (#68)', () => {
  test('erfasst Körpergewicht, Unterstützung und einseitig mit je einem Tippen, Aufwärmsatz ohne Volumen', async ({
    browser,
  }, info) => {
    test.slow();
    const { page } = await person(browser, info);
    const plan = await createPlan(page, [
      'Liegestütz',
      'Klimmzug mit Unterstützung',
      'Einseitige Ausfallschritte',
    ]);
    await page
      .getByTestId('plan-list')
      .getByRole('link', { name: `${plan} starten` })
      .click();
    await expect(page).toHaveURL(/\/workout$/);
    const active = page.getByTestId('active-set');

    // Körpergewicht: Wiederholungen groß, Zusatzgewicht eingeklappt; ein Aufwärmsatz zählt nicht als Satz
    await expect(active.getByRole('spinbutton', { name: 'Wiederholungen' })).toBeVisible();
    await expect(active.getByRole('button', { name: '+ Zusatzgewicht' })).toBeVisible();
    await active.getByTestId('set-type').click();
    await expect(active.getByTestId('set-type')).toHaveText('Aufwärmen');
    await completeButton(page).click();
    await expect(page.getByTestId('confirm-band')).toContainText('Aufwärmsatz');
    await expect(page.getByRole('progressbar', { name: 'Fortschritt' })).toHaveAttribute(
      'aria-valuetext',
      '0 von 9 Sätzen',
    );
    await completeButton(page).click();
    await expect(page.getByRole('progressbar', { name: 'Fortschritt' })).toHaveAttribute(
      'aria-valuetext',
      '1 von 9 Sätzen',
    );

    // Unterstützung: Unterstützungsgewicht statt Zusatzgewicht
    await collapseRest(page);
    await page.getByRole('button', { name: /Klimmzug mit Unterstützung.* von / }).click();
    await expect(active.getByRole('spinbutton', { name: 'Unterstützung' })).toBeVisible();
    await completeButton(page).click();
    await expect(page.getByTestId('confirm-band')).toContainText('Satz 1');

    // Einseitig: „Seite abschließen“ wechselt zur rechten Seite, erst dann ist der Satz fertig
    await collapseRest(page);
    await page.getByRole('button', { name: /Einseitige Ausfallschritte.* von / }).click();
    await expect(active.getByTestId('sides')).toBeVisible();
    await expect(active.locator('[data-side="left"]')).toHaveAttribute('aria-current', 'step');
    // Barrierefreiheit dieses Zustands (#127, Prüfliste TrainingEinseitig)
    await expectAccessible(page);
    await page.getByRole('button', { name: 'Seite abschließen' }).click();
    await expect(page.getByTestId('confirm-band')).toContainText('Satz 1 · Links');
    await expect(active.locator('[data-side="right"]')).toHaveAttribute('aria-current', 'step');
    await expect(page.getByRole('progressbar', { name: 'Fortschritt' })).toHaveAttribute(
      'aria-valuetext',
      '2 von 9 Sätzen',
    );
    await completeButton(page).click();
    await expect(page.getByTestId('confirm-band')).toContainText('Satz 1 · Rechts');
    await expect(page.getByRole('progressbar', { name: 'Fortschritt' })).toHaveAttribute(
      'aria-valuetext',
      '3 von 9 Sätzen',
    );

    await page.getByTestId('workout-end').click();
    const sheet = page.getByRole('dialog', { name: 'Training beenden?' });
    await sheet.getByRole('button', { name: 'Training speichern' }).click();
    await expect(page).toHaveURL(/\/result\/[0-9a-f-]{36}$/);

    // Ergebnis: je Art die passenden Kennzahlen, Seitenvergleich, Aufwärmsatz in der Einheit (5 Einträge, 4 Sätze)
    const rows = page.getByTestId('result-exercise');
    await expect(rows).toHaveCount(3);
    await expect(rows.first()).toContainText('1 Satz · 10 Wdh. gesamt');
    await expect(rows.first()).toContainText('1 Aufwärmsatz');
    await expect(rows.nth(1)).toContainText('Geringste Unterstützung');
    await expect(page.getByTestId('result-sides')).toHaveText('Links 10 Wdh. · Rechts 10 Wdh.');
    await expect(page.getByTestId('result-sets')).toHaveText('4');
    // Nach dem Abgleich dieselben Werte vom Server
    await expect(page.getByTestId('result-local')).toBeHidden({ timeout: 20_000 });
    await expect(page.getByTestId('result-sets')).toHaveText('4');
  });
});

test.describe('Erfassungsarten II (#69)', () => {
  test('erfasst eine Plank mit Timer, ein Intervall mit Phasen über Neuladen und ein Laufband mit Dauer und Distanz', async ({
    browser,
  }, info) => {
    test.slow();
    const { page } = await person(browser, info);
    await page.clock.install();
    const plan = await createPlan(page, [
      'Hohe Planke',
      'Rudergerät-Intervalle',
      'Joggen auf dem Laufband',
    ]);
    await page
      .getByTestId('plan-list')
      .getByRole('link', { name: `${plan} starten` })
      .click();
    await expect(page).toHaveURL(/\/workout$/);
    const active = page.getByTestId('active-set');
    const status = page.getByTestId('rest-status');

    // Halten auf Zeit (Abnahmekriterium 20): Countdown ab der Zielzeit, „Stopp“ erfasst die gehaltene Zeit
    await expect(active.getByRole('button', { name: 'Countdown' })).toHaveAttribute(
      'aria-pressed',
      'true',
    );
    // Barrierefreiheit dieses Zustands (#127, Prüfliste TrainingHalten), bevor die Uhr läuft (axe braucht Sekunden)
    await expectAccessible(page);
    await page.getByTestId('timer-start').click();
    await expect(status).toHaveText('Timer läuft');
    await expect(page.getByTestId('hold-time')).toHaveText(/^\s*0:(30|29)\s*$/);
    await page.clock.fastForward('00:12');
    await expect(page.getByTestId('hold-time')).toHaveText(/^\s*0:1[78]\s*$/);
    await page.getByTestId('timer-stop').click();
    // Die Uhr läuft auch zwischen den Schritten echt weiter (unter Last ein, zwei Sekunden)
    await expect(page.getByTestId('confirm-band')).toContainText(/Satz 1 · 1[2-4] s/);
    await expect(page.getByTestId('rest')).toBeVisible();

    // Intervall: Phasen mit Text, Wechsel angesagt; nach dem Neuladen an der richtigen Stelle
    await collapseRest(page);
    await page.getByRole('button', { name: /Rudergerät-Intervalle.* von / }).click();
    await expect(active.getByTestId('interval-plan')).toHaveText(
      /Arbeit 0:20 · Pause 0:10 · 8 Runden/,
    );
    // Barrierefreiheit dieses Zustands (#127, Prüfliste TrainingIntervall), bevor die Uhr läuft
    await expectAccessible(page);
    await page.getByTestId('timer-start').click();
    await expect(page.getByTestId('rest')).toBeHidden();
    await expect(page.getByTestId('interval-phase')).toHaveText(/Arbeit/);
    await expect(page.getByTestId('interval-round')).toHaveText('Runde 1 von 8');
    await page.clock.fastForward('00:21');
    await expect(page.getByTestId('interval-phase')).toHaveText(/Pause/);
    await expect(status).toHaveText('Pause · Runde 1 von 8');
    await page.reload();
    await expect(page.getByTestId('interval-phase')).toHaveText(/Pause/);
    await page.clock.fastForward('00:50');
    await expect(page.getByTestId('interval-round')).toHaveText('Runde 3 von 8');
    // Bis nach dem Ende (8 × 20 s + 7 × 10 s): Der Satz steht mit allen Runden
    await page.clock.fastForward('03:00');
    await expect(page.getByTestId('confirm-band')).toContainText('8 Runden · 20 s');

    // Ausdauer: laufende Dauer groß, Distanz und Herzfrequenz eingeben, „Satz beenden“
    await page.getByRole('button', { name: /Joggen auf dem Laufband.* von / }).click();
    await page.getByTestId('timer-start').click();
    await page.clock.fastForward('05:00');
    await expect(page.getByTestId('endurance-time')).toHaveText(/^\s*5:0[01]\s*$/);
    // Barrierefreiheit dieses Zustands (#127, Prüfliste TrainingAusdauer)
    await expectAccessible(page);
    const distance = active.getByRole('spinbutton', { name: 'Distanz' });
    await distance.fill('1100');
    await distance.blur();
    const pulse = active.getByRole('spinbutton', { name: 'Herzfrequenz' });
    await pulse.fill('152');
    await pulse.blur();
    await page.getByRole('button', { name: 'Satz beenden' }).click();
    await expect(page.getByTestId('confirm-band')).toContainText(/5:0\d · 1,1 km/);

    await page.getByTestId('workout-end').click();
    const sheet = page.getByRole('dialog', { name: 'Training beenden?' });
    await sheet.getByRole('button', { name: 'Training speichern' }).click();
    await expect(page).toHaveURL(/\/result\/[0-9a-f-]{36}$/);
    const rows = page.getByTestId('result-exercise');
    await expect(rows).toHaveCount(3);
    await expect(rows.first()).toContainText(/Längste Haltezeit 1[2-4] s/);
    await expect(rows.nth(1)).toContainText('8 Runden');
    await expect(rows.nth(2)).toContainText(/1,1 km · Tempo 4:3\d \/km/);
    await expect(page.getByTestId('result-local')).toBeHidden({ timeout: 20_000 });
    await expect(rows.nth(1)).toContainText('8 Runden');
  });
});

test.describe('Gruppen im Training (#70)', () => {
  /** Plan mit zwei Übungen als Supersatz (3 Runden, 1:30 Pause danach), wahlweise als AMRAP 12 Minuten. */
  async function groupPlan(page: Page, amrap: boolean): Promise<string> {
    await page.goto('/exercises');
    await expect(page.getByTestId('exercise-count')).toHaveText(/\d\.\d{3} Übungen/, {
      timeout: 30_000,
    });
    const name = `Gruppe ${Date.now().toString(36)}`;
    await page.goto('/plans/new');
    await page.getByTestId('plan-name').fill(name);
    await page.getByTestId('plan-next').click();
    await expect(page).toHaveURL(/\/plans\/[0-9a-f-]{36}$/);
    const planUrl = page.url();
    await page.getByTestId('plan-add-exercise').click();
    const picker = page.getByRole('dialog', { name: 'Übung hinzufügen' });
    for (const query of ['Kniebeuge', 'Bankdrücken']) {
      await picker.getByRole('searchbox', { name: 'Übungen suchen' }).fill(query);
      const first = picker.getByTestId('picker-list').getByTestId('picker-row').first();
      await expect(first).toContainText(query);
      await first.click();
    }
    await picker.getByTestId('picker-done').click();
    await expect(picker).toBeHidden();
    await page.getByTestId('plan-select').click();
    const list = page.getByTestId('plan-exercise-list');
    await list.locator('button[aria-pressed]').nth(0).click();
    await list.locator('button[aria-pressed]').nth(1).click();
    await page.getByTestId('plan-group').click();
    const sheet = page.getByRole('dialog', { name: 'Gruppe' });
    await sheet.getByRole('button', { name: /^Supersatz/ }).click();
    await expect(sheet).toBeHidden();
    const head = page.getByTestId('plan-group-head');
    await expect(head).toContainText('Supersatz · 3 Runden');
    if (amrap) {
      await head.getByRole('link').click();
      await page.getByTestId('group-type').click();
      await page
        .getByRole('dialog', { name: 'Gruppe' })
        .getByRole('button', { name: /^AMRAP/ })
        .click();
      await page.getByTestId('group-save').click();
      await expect(page).toHaveURL(planUrl);
      await expect(head).toContainText('AMRAP 12 Min.');
      // Die Meldung „Gruppe gespeichert.“ liegt auf dem Smartphone über den Plan-Aktionen
      const toast = page.getByRole('button', { name: 'Meldung schließen' });
      if (await toast.isVisible()) await toast.click();
    }
    await page.getByTestId('plan-save').click();
    await expect(page).toHaveURL(/\/plans$/);
    await page
      .getByTestId('plan-list')
      .getByRole('link', { name: `${name} starten` })
      .click();
    await expect(page).toHaveURL(/\/workout$/);
    return name;
  }

  test('wechselt im Supersatz nach jedem Satz die Übung, pausiert erst nach der Runde und übersteht Neuladen', async ({
    browser,
  }, info) => {
    test.slow();
    const { page } = await person(browser, info);
    await groupPlan(page, false);
    const title = page.getByTestId('group-title');
    // Die aktive Übung der Gruppe: auf jedem Gerät der hervorgehobene Chip
    const current = page.locator('[data-testid="group-member"][aria-current="step"] .name');
    await expect(title).toHaveText('Supersatz · Runde 1 von 3');
    await expect(page.getByTestId('group-member')).toHaveCount(2);
    const first = (await current.textContent())!.trim();

    await completeButton(page).click();
    await expect(current).not.toHaveText(first);
    const second = (await current.textContent())!.trim();
    await expect(page.getByTestId('rest')).toBeHidden();
    await expect(title).toHaveText('Supersatz · Runde 1 von 3');

    // Nach der Runde: Pause und zurück zur ersten Übung
    await completeButton(page).click();
    await expect(page.getByTestId('rest')).toBeVisible();
    await expect(title).toHaveText('Supersatz · Runde 2 von 3');
    await expect(current).toHaveText(first);

    await expect.poll(() => storedProgress(page)).toBe('2 Sätze, Pause');
    await page.reload();
    await expect(title).toHaveText('Supersatz · Runde 2 von 3');
    await expect(current).toHaveText(first);
    await expect(page.getByTestId('rest')).toBeVisible();
    // Ein Tippen auf den Chip wechselt die Übung
    await page.getByTestId('group-member').filter({ hasText: second }).click();
    await expect(current).toHaveText(second);
  });

  test('zählt im AMRAP Runden über Neuladen und speichert die angefangene Runde', async ({
    browser,
  }, info) => {
    test.slow();
    const { page } = await person(browser, info);
    await page.clock.install();
    await groupPlan(page, true);
    const panel = page.getByTestId('round-panel');
    await expect(page.getByTestId('group-title')).toHaveText(/^AMRAP · 12:00$/);
    await expect(panel).toContainText('So viele Runden wie möglich in 12:00');

    await page.getByTestId('round-start').click();
    await expect(page.getByTestId('round-clock')).toHaveText(/^\s*1[12]:\d\d\s*$/);
    await page.clock.fastForward('02:00');
    await page.getByTestId('round-complete').click();
    await expect(page.getByTestId('confirm-band')).toContainText('Runde 1 erfasst');
    await page.clock.fastForward('02:00');
    // Enter als Hauptaktion schließt die Runde ab
    await page.keyboard.press('Enter');
    await expect(page.getByTestId('round-headline')).toHaveText('2 Runden fertig');

    // Neuladen mitten in der dritten Runde: Uhr und Runde stehen wieder
    await expect.poll(() => storedProgress(page)).toBe('4 Sätze');
    await page.reload();
    await expect(page.getByTestId('round-headline')).toHaveText('2 Runden fertig');
    await expect(page.getByTestId('round-clock')).toHaveText(/^\s*[78]:\d\d\s*$/);

    await page.clock.fastForward('09:00');
    await expect(panel).toContainText('Zeit vorbei');
    await expect(page.getByTestId('round-complete')).toBeHidden();
    const partial = panel.getByRole('spinbutton').first();
    await partial.fill('5');
    await partial.blur();
    await page.getByTestId('round-save').click();
    await expect(page.getByTestId('round-panel')).toBeHidden();

    await page.getByTestId('workout-end').click();
    const sheet = page.getByRole('dialog', { name: 'Training beenden?' });
    await sheet.getByRole('button', { name: 'Training speichern' }).click();
    await expect(page).toHaveURL(/\/result\/[0-9a-f-]{36}$/);
    await expect(page.getByTestId('result-group')).toContainText('AMRAP 12:00 · 2 Runden + 5 Wdh.');
    await expect(page.getByTestId('result-local')).toBeHidden({ timeout: 20_000 });
    await expect(page.getByTestId('result-group')).toContainText('AMRAP 12:00 · 2 Runden + 5 Wdh.');
  });
});

test.describe('Übungs- und Geräteeinstellungen (#71)', () => {
  test('merkt Intervall und Sitzhöhe für das nächste Training, fragt einmal nach dem Plan und setzt zurück (Abnahmekriterium 19)', async ({
    browser,
  }, info) => {
    // Zwei Trainings mit Abschluss und Planfrage: braucht mehr als die üblichen 30 s (#297)
    test.slow();
    const { page } = await person(browser, info);
    const plan = await createPlan(page, ['Beinpresse', 'Rudergerät-Intervalle']);
    const start = async () => {
      await page
        .getByTestId('plan-list')
        .getByRole('link', { name: `${plan} starten` })
        .click();
      await expect(page).toHaveURL(/\/workout$/);
    };
    await start();
    const active = page.getByTestId('active-set');
    const equipment = page.locator('[data-testid="equipment-settings"]:visible');

    // Beinpresse: „Sitz 5“ gilt sofort und trägt „geändert“; ein geänderter Zielwert löst die Plan-Rückfrage aus
    await equipment.click();
    const sheet = page.getByRole('dialog', { name: 'Geräteeinstellungen' });
    await sheet.getByRole('button', { name: 'Sitz' }).click();
    await sheet.getByRole('textbox', { name: 'Wert' }).fill('5');
    await sheet.getByTestId('equipment-save').click();
    await expect(sheet).toBeHidden();
    await expect(equipment).toContainText('Sitz 5');
    await expect(equipment).toContainText('geändert');
    await active.getByRole('button', { name: '+1 Wdh.' }).click();
    await completeButton(page).click();
    await expect(page.getByTestId('confirm-band')).toBeVisible();

    // Rudergerät: Intervalle von 20/10 auf 30/30
    await page.getByRole('button', { name: /Rudergerät-Intervalle.* von / }).click();
    await expect(active.getByTestId('interval-plan')).toHaveText(/Arbeit 0:20 · Pause 0:10/);
    const work = active.getByRole('spinbutton', { name: 'Arbeitszeit' });
    await work.fill('0:30');
    await work.blur();
    const rest = active.getByRole('spinbutton', { name: 'Pausenzeit' });
    await rest.fill('0:30');
    await rest.blur();
    await expect(active.getByTestId('interval-plan')).toHaveText(/Arbeit 0:30 · Pause 0:30/);

    await page.getByTestId('workout-end').click();
    await page
      .getByRole('dialog', { name: 'Training beenden?' })
      .getByRole('button', { name: 'Training speichern' })
      .click();
    await expect(page).toHaveURL(/\/result\/[0-9a-f-]{36}$/);
    const proposal = page.getByTestId('plan-proposal');
    await expect(proposal).toContainText('Auch im Plan übernehmen?');
    await expect(proposal).toContainText('Beinpresse: 1 Satz geändert');
    await page.getByTestId('plan-proposal-no').click();
    await expect(proposal).toBeHidden();
    await page.reload();
    await expect(page.getByTestId('result-exercise').first()).toBeVisible();
    await expect(page.getByTestId('plan-proposal')).toHaveCount(0);

    // Nächstes Training: beides vorbelegt, der Plan selbst unverändert
    await page.goto('/plans');
    await start();
    await expect(equipment).toContainText('Sitz 5');
    await expect(equipment).not.toContainText('geändert');
    await expect(active.getByRole('spinbutton', { name: 'Wiederholungen' })).toHaveValue('10');
    await page.getByRole('button', { name: /Rudergerät-Intervalle.* von / }).click();
    await expect(active.getByTestId('interval-plan')).toHaveText(/Arbeit 0:30 · Pause 0:30/);
    await page.getByTestId('workout-end').click();
    await page
      .getByRole('dialog', { name: 'Training beenden?' })
      .getByRole('button', { name: 'Training abbrechen' })
      .click();
    await page
      .getByRole('dialog', { name: 'Training abbrechen?' })
      .getByRole('button', { name: 'Abbrechen und verwerfen' })
      .click();
    await expect(page).toHaveURL(/\/$/);

    // „Meine Einstellungen“ in der Bibliothek: ansehen und zurücksetzen
    await page.goto('/exercises');
    await page.getByRole('searchbox', { name: 'Übungen suchen' }).fill('Rudergerät-Intervalle');
    await page.getByTestId('exercise-list').getByRole('link').first().click();
    const mine = page.getByTestId('my-settings');
    await expect(mine.getByTestId('my-settings-interval')).toContainText(
      '0:30 Arbeit / 0:30 Pause',
    );
    await expect(mine.getByTestId('my-settings-changed')).toContainText('im Training');
    await mine.getByTestId('my-settings-reset').click();
    await page
      .getByRole('dialog', { name: 'Einstellungen zurücksetzen?' })
      .getByRole('button', { name: 'Zurücksetzen' })
      .click();
    await expect(mine.getByTestId('my-settings-interval')).toHaveCount(0);
    await expect(mine).toContainText('Noch nichts eingestellt.');
  });
});

test.describe('Neuladen direkt nach Eingaben', () => {
  test('verliert keine Eingabe, die beim Neuladen noch nicht in IndexedDB stand', async ({
    browser,
  }, info) => {
    const { page } = await person(browser, info);
    const plan = await createPlan(page, ['Bankdrücken', 'Kniebeuge']);
    await page
      .getByTestId('plan-list')
      .getByRole('link', { name: `${plan} starten` })
      .click();
    await expect(page).toHaveURL(/\/workout$/);
    const reps = page.getByTestId('active-set').getByRole('spinbutton', { name: 'Wiederholungen' });
    const before = Number(await reps.inputValue());
    // Viele schnelle Eingaben stehen hintereinander in der Schreibreihe; neu geladen wird ohne zu warten
    for (let i = 0; i < 8; i++)
      await page.getByTestId('active-set').getByRole('button', { name: '+1 Wdh.' }).click();
    await expect(reps).toHaveValue(String(before + 8));
    await page.reload();
    await expect(page.getByRole('heading', { level: 1, name: plan })).toBeVisible();
    await expect(
      page.getByTestId('active-set').getByRole('spinbutton', { name: 'Wiederholungen' }),
    ).toHaveValue(String(before + 8));
  });
});

test.describe('Schmale Displays (zugeklapptes Foldable)', () => {
  /** Waagerechter Überlauf der Seite und große Zahlen, die unter Minus oder Plus laufen. */
  async function overflow(page: Page): Promise<string[]> {
    return page.evaluate(() => {
      const found: string[] = [];
      const width = document.documentElement.clientWidth;
      if (document.documentElement.scrollWidth > width) found.push('Seite');
      for (const row of document.querySelectorAll('[data-testid="active-set"] .row.training')) {
        const [minus, plus] = [...row.querySelectorAll('.step')].map((step) =>
          step.getBoundingClientRect(),
        );
        const value = row.querySelector('.value')!;
        const field = row.querySelector('.mirror')!.getBoundingClientRect();
        const unit = row.querySelector('.unit')!.getBoundingClientRect();
        const text = value.textContent!.trim();
        const sideBySide = minus.top === plus.top && Math.abs(minus.top - field.top) < minus.height;
        if (unit.right > width || field.right > width) found.push(`${text}: über den Rand`);
        if (sideBySide && (field.left < minus.right || unit.right > plus.left))
          found.push(`${text}: unter Minus oder Plus`);
        if (field.right > unit.left + 1) found.push(`${text}: über der Einheit`);
      }
      return found;
    });
  }

  test('passt lange Werte und die Ausführung bei 280 bis 390 px ein', async ({ browser }, info) => {
    test.skip(!info.project.name.startsWith('phone'), 'nur Smartphone');
    test.slow();
    const { page } = await person(browser, info);
    const plan = await createPlan(page, ['Bankdrücken', 'Joggen auf dem Laufband']);
    await page
      .getByTestId('plan-list')
      .getByRole('link', { name: `${plan} starten` })
      .click();
    await expect(page).toHaveURL(/\/workout$/);
    await expect(page.getByTestId('how-to')).toBeVisible();
    const active = page.getByTestId('active-set');
    const weight = active.getByRole('spinbutton', { name: 'Gewicht' });
    await weight.fill('102,5');
    await weight.blur();
    await expect(weight).toHaveValue('102,5');
    for (const width of [280, 344, 360, 390]) {
      await page.setViewportSize({ width, height: 800 });
      expect(await overflow(page), `Bankdrücken bei ${width} px`).toEqual([]);
      // Ausführung ansehen: ab üblicher Smartphone-Breite neben dem Clip, auf dem Foldable darunter
      const clip = (await page.getByTestId('how-to').getByTestId('exercise-media').boundingBox())!;
      const button = (await page.getByTestId('how-to-open').boundingBox())!;
      expect(button.x >= clip.x + clip.width, `neben dem Clip bei ${width} px`).toBe(width >= 360);
    }
    // Ausdauer mit Zielzeit 20:00 (vier Ziffern und Doppelpunkt)
    await page.locator('[data-exercise="1"]').getByRole('button', { expanded: false }).click();
    await expect(
      active.locator('[data-field="durationSeconds"]').getByRole('spinbutton'),
    ).toHaveValue(/^\d+:\d{2}$/);
    for (const width of [280, 344, 360, 390]) {
      await page.setViewportSize({ width, height: 800 });
      expect(await overflow(page), `Laufband bei ${width} px`).toEqual([]);
    }
  });
});

test.describe('Zoom und Breite im Training', () => {
  test('bleibt mit langem Gym-Namen so breit wie das Display und zoomt in der App nicht', async ({
    browser,
  }, info) => {
    test.skip(!info.project.name.startsWith('phone'), 'nur Smartphone');
    test.slow();
    const { page } = await person(browser, info);
    const plan = await createPlan(page, ['Bankdrücken']);
    await page
      .getByTestId('plan-list')
      .getByRole('link', { name: `${plan} starten` })
      .click();
    const chip = page.getByTestId('gym-chip');
    await expect(chip).toBeVisible();
    await page.setViewportSize({ width: 390, height: 763 });
    await chip.locator('.name').evaluate((name) => {
      name.textContent = 'Fitness First Black Label Club Frankfurt am Main MyZeil';
    });
    // Ist der Inhalt breiter als das Display, wächst auf dem Smartphone `innerWidth` mit
    const widths = await page.evaluate(() => [
      window.innerWidth,
      document.documentElement.scrollWidth,
    ]);
    expect(widths).toEqual([390, 390]);
    const box = (await chip.boundingBox())!;
    expect(box.x + box.width).toBeLessThanOrEqual(390 - 16);

    // Zoomen: im Browser weiter möglich, in der installierten App im Training nicht
    await expect(page.locator('meta[name="viewport"]')).toHaveAttribute(
      'content',
      /minimum-scale=1/,
    );
    // Playwright kann `display-mode` nicht nachstellen, daher die Regel selbst: gilt sie für diese Seite?
    const rule = await page.evaluate(() => {
      const root = document.documentElement;
      for (const sheet of document.styleSheets)
        for (const media of sheet.cssRules)
          if (media instanceof CSSMediaRule && media.conditionText.includes('standalone'))
            for (const inner of media.cssRules)
              if (inner instanceof CSSStyleRule && root.matches(inner.selectorText))
                return {
                  zoom: inner.style.touchAction,
                  browser: getComputedStyle(root).touchAction,
                };
      return null;
    });
    expect(rule).toEqual({ zoom: 'pan-x pan-y', browser: 'auto' });
  });

  test('passt Sätze mit Bestleistung auf ein zugeklapptes Foldable, auch während der Pause', async ({
    browser,
  }, info) => {
    test.skip(!info.project.name.startsWith('phone'), 'nur Smartphone');
    test.slow();
    const { page } = await person(browser, info);
    const plan = await createPlan(page, ['Bankdrücken', 'Kniebeuge an Hackenschmidtmaschine']);
    // Galaxy Z Fold zugeklappt
    await page.setViewportSize({ width: 344, height: 882 });
    const start = async () => {
      await page.goto('/plans');
      await page
        .getByTestId('plan-list')
        .getByRole('link', { name: `${plan} starten` })
        .click();
      await expect(page.getByTestId('active-set')).toBeVisible();
    };
    const weight = page.getByTestId('active-set').getByRole('spinbutton', { name: 'Gewicht' });
    await start();
    await completeButton(page).click();
    await page.getByTestId('workout-end').click();
    await page
      .getByRole('dialog', { name: 'Training beenden?' })
      .getByRole('button', { name: 'Training speichern' })
      .click();
    await expect(page).toHaveURL(/\/result\/[0-9a-f-]{36}$/);

    await start();
    await weight.fill('102,5');
    await weight.blur();
    await completeButton(page).click();
    await expect(page.getByTestId('set-record')).toBeVisible();
    await expect(page.getByTestId('rest')).toBeVisible();
    const check = async (state: string) => {
      for (const width of [280, 344, 390]) {
        await page.setViewportSize({ width, height: 882 });
        // Nichts ragt über seine Karte; die Karten sind so breit wie die Daumenzone
        const found = await page.evaluate(() => {
          const thumb = document.querySelector('.thumb')!.getBoundingClientRect().right;
          const outside: string[] = [];
          for (const card of document.querySelectorAll('.exercise, [data-testid="rest"]')) {
            if (card.getBoundingClientRect().right > thumb + 1) outside.push('Karte');
            for (const element of card.querySelectorAll('*:not(.gp-sr-only)')) {
              if (element.getBoundingClientRect().right > thumb + 1)
                outside.push(`${element.className} ${element.textContent?.trim().slice(0, 30)}`);
            }
          }
          return [...new Set(outside)];
        });
        expect(found, `${state} bei ${width} px`).toEqual([]);
        expect(await page.evaluate(() => window.innerWidth)).toBe(width);
      }
    };
    await check('Pause');
    // Langes Wort im Namen der aktuellen Übung
    await collapseRest(page);
    await page.locator('[data-exercise="1"] .toggle').click();
    await check('Langer Name');
  });
});

test.describe('Training anpassen und Gerät wechseln (#72)', () => {
  function progress(page: Page) {
    return page.getByRole('progressbar', { name: 'Fortschritt' });
  }

  test('überspringt mit Grund, ersetzt nur für heute und fügt eine Übung hinzu, ohne den Plan zu ändern', async ({
    browser,
  }, info) => {
    test.slow();
    const { page } = await person(browser, info);
    const plan = await createPlan(page, ['Kniebeuge', 'Bankdrücken']);
    await page
      .getByTestId('plan-list')
      .getByRole('link', { name: `${plan} starten` })
      .click();
    await expect(page).toHaveURL(/\/workout$/);
    await expect(progress(page)).toHaveAttribute('aria-valuetext', '0 von 6 Sätzen');
    await expect(page.getByText('Plan gespeichert.')).toBeHidden({ timeout: 15_000 });

    // Überspringen: Grund mit einem Tippen, Notiz freiwillig (FA-WORK-13)
    await page.getByRole('button', { name: /^Kniebeuge.* überspringen$/ }).click();
    const skip = page.getByRole('dialog', { name: 'Übung überspringen' });
    await skip.getByTestId('skip-note').fill('Rack belegt');
    // Barrierefreiheit dieses Zustands (#127, Prüfliste TrainingUeberspringen)
    await expectAccessible(page);
    await skip.getByRole('button', { name: 'Gerät belegt' }).click();
    await expect(skip).toBeHidden();
    await expect(page.locator('[data-exercise="0"]').getByTestId('exercise-status')).toHaveText(
      'Übersprungen · Gerät belegt',
    );
    await expect(progress(page)).toHaveAttribute('aria-valuetext', '0 von 3 Sätzen');

    // Ersetzen nur für heute: Vorschläge mit gleichem Muster oder gleicher Muskelgruppe (FR-16)
    await page.getByRole('button', { name: /^Bankdrücken.* für heute ersetzen$/ }).click();
    const replace = page.getByRole('dialog', { name: 'Übung ersetzen' });
    const candidate = replace.getByTestId('replace-candidate').first();
    await expect(candidate).toBeVisible();
    const replacement = (await candidate.locator('.name').textContent())!.trim();
    await candidate.click();
    await expect(replace).toBeHidden();
    const second = page.locator('[data-exercise="1"]');
    await expect(second).toContainText(replacement);
    await expect(second.getByTestId('exercise-status')).toHaveText('nur heute ersetzt');
    for (let i = 0; i < 3; i++) await completeButton(page).click();
    await expect(progress(page)).toHaveAttribute('aria-valuetext', '3 von 3 Sätzen');

    // Spontan hinzufügen: erscheint in der Einheit, nicht im Plan
    await page.getByTestId('add-exercise').click();
    const picker = page.getByRole('dialog', { name: 'Übung hinzufügen' });
    await picker.getByRole('searchbox', { name: 'Übungen suchen' }).fill('Rudern');
    const first = picker.getByTestId('picker-list').getByTestId('picker-row').first();
    await expect(first).toContainText('Rudern');
    await first.click();
    await picker.getByTestId('picker-done').click();
    await expect(picker).toBeHidden();
    await expect(page.locator('[data-exercise="2"]').getByTestId('exercise-status')).toHaveText(
      'hinzugefügt',
    );
    await expect(progress(page)).not.toHaveAttribute('aria-valuetext', '3 von 3 Sätzen');
    // Sätze aus den Standardsätzen der Art (drei)
    for (let i = 0; i < 3; i++) await completeButton(page).click();
    await expect(progress(page)).toHaveAttribute('aria-valuetext', '6 von 6 Sätzen');

    await page.getByTestId('finish').click();
    await page
      .getByRole('dialog', { name: 'Training beenden?' })
      .getByRole('button', { name: 'Training speichern' })
      .click();
    await expect(page).toHaveURL(/\/result\/[0-9a-f-]{36}$/);
    await expect(page.getByText('Übersprungen: Kniebeuge', { exact: true })).toBeVisible();
    await expect(
      page.getByText(/Ersetzt: Bankdrücken/).filter({ hasText: `durch ${replacement}` }),
    ).toBeVisible();

    // Der Plan hat weiter genau die zwei Übungen aus dem Plan
    await page.goto('/plans');
    await page.getByTestId('plan-list').getByRole('link', { name: plan, exact: true }).click();
    await expect(page.getByText('Kniebeuge').first()).toBeVisible();
    await expect(page.getByText('Rudern')).toHaveCount(0);
  });

  test('setzt auf einem zweiten Gerät fort; das erste zeigt den Hinweis und behält offline erfasste Sätze (FA-WORK-11)', async ({
    browser,
  }, info) => {
    test.slow();
    const { context, page, device } = await person(browser, info);
    const plan = await createPlan(page, ['Kniebeuge', 'Bankdrücken']);
    await waitForServiceWorker(page);
    await page
      .getByTestId('plan-list')
      .getByRole('link', { name: `${plan} starten` })
      .click();
    await expect(page.getByText('Plan gespeichert.')).toBeHidden({ timeout: 15_000 });
    await completeButton(page).click();
    await expect.poll(() => storedProgress(page)).toMatch(/^1 Sätze/);
    await expect.poll(() => pendingChanges(page), { timeout: 20_000 }).toBe(0);

    // Gerät A erfasst offline noch einen Satz, den Gerät B nicht kennt
    await context.setOffline(true);
    await completeButton(page).click();
    await expect(progress(page)).toHaveAttribute('aria-valuetext', '2 von 6 Sätzen');

    // Gerät B sieht das Training nur lesend und übernimmt es
    const other = await device();
    const pageB = await other.newPage();
    await pageB.goto('/workout');
    await expect(pageB.getByRole('heading', { level: 1, name: plan })).toBeVisible();
    await expect(pageB.getByTestId('elsewhere')).toContainText('Läuft auf einem anderen Gerät');
    await expect(pageB.getByTestId('elsewhere-last')).toContainText('Zuletzt übertragen');
    await expect(completeButton(pageB)).toHaveCount(0);
    await pageB.getByTestId('take-over').click();
    await expect(pageB.getByTestId('elsewhere')).toBeHidden();
    await expect(progress(pageB)).toHaveAttribute('aria-valuetext', '1 von 6 Sätzen');
    await completeButton(pageB).click();
    await expect(progress(pageB)).toHaveAttribute('aria-valuetext', '2 von 6 Sätzen');
    await expect.poll(() => storedProgress(pageB)).toMatch(/^2 Sätze/);
    await expect.poll(() => pendingChanges(pageB), { timeout: 20_000 }).toBe(0);

    // Gerät A wieder online: Sein offline erfasster Satz bleibt, danach zeigt es den Hinweis und erfasst nicht mehr
    await context.setOffline(false);
    await expect.poll(() => pendingChanges(page), { timeout: 30_000 }).toBe(0);
    await page.reload();
    await expect(page.getByTestId('elsewhere')).toBeVisible({ timeout: 20_000 });
    await expect(completeButton(page)).toHaveCount(0);
    await expect(page.getByTestId('finish')).toHaveCount(0);
    await expect(progress(page)).toHaveAttribute('aria-valuetext', '3 von 6 Sätzen');

    await pageB.reload();
    await expect(progress(pageB)).toHaveAttribute('aria-valuetext', '3 von 6 Sätzen');
    // Gerät B erfasst weiter (die Pause nach dem letzten Satz läuft)
    await expect(pageB.getByTestId('elsewhere')).toHaveCount(0);
    await expect(pageB.getByRole('region', { name: 'Pause' })).toBeVisible();
    await other.close();
  });
});
