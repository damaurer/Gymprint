import { type BrowserContext, type Page } from '@playwright/test';

import { expect, signedIn, syncedSeq, test, waitForServiceWorker } from './fixtures';

test.use(signedIn);

/** Nachricht wie vom Server (`PushDispatcher`), nur unverschlüsselt: CDP übergibt sie direkt an den Service Worker. */
async function deliverPush(page: Page, context: BrowserContext, payload: object): Promise<void> {
  const cdp = await context.newCDPSession(page);
  const registration = new Promise<string>((resolve) =>
    cdp.on('ServiceWorker.workerRegistrationUpdated', ({ registrations }) => {
      const active = registrations.find((entry) => !entry.isDeleted);
      if (active) resolve(active.registrationId);
    }),
  );
  await cdp.send('ServiceWorker.enable');
  await cdp.send('ServiceWorker.deliverPushMessage', {
    origin: new URL(page.url()).origin,
    registrationId: await registration,
    data: JSON.stringify(payload),
  });
}

test.describe('Einstellungen → Geräte', () => {
  test('zeigt Benachrichtigungen und Offline-Daten dieses Geräts (FA-SET-09)', async ({ page }) => {
    await page.goto('/settings');
    await expect.poll(() => syncedSeq(page)).not.toBeNull();
    await page.getByTestId('settings-devices').click();
    await expect(page).toHaveURL(/\/settings\/devices$/);
    await expect(page.getByRole('heading', { level: 2, name: 'Benachrichtigungen' })).toBeVisible();
    await expect(page.getByRole('heading', { level: 2, name: 'Offline-Daten' })).toBeVisible();
    await expect(page.getByTestId('push-status')).toBeVisible();
    await expect(
      page.getByRole('heading', { name: 'Geräte mit Benachrichtigungen' }),
    ).toBeVisible();
    await expect(page.getByText('Alle Änderungen sind übertragen.')).toBeVisible();
    await expect(page.getByTestId('settings-storage-delete')).toBeVisible();
  });

  test('zeigt eine Nachricht vom Push-Dienst an und öffnet beim Antippen den Bereich (FA-NOTI-04)', async ({
    page,
    context,
  }, info) => {
    test.skip(!info.project.name.includes('chromium'), 'CDP und Service Worker nur in Chromium');
    await context.grantPermissions(['notifications']);
    await page.goto('/');
    await waitForServiceWorker(page);

    await deliverPush(page, context, {
      kind: 'test',
      title: 'Gymprint-Test',
      body: 'Benachrichtigungen kommen an.',
      url: '/settings/devices',
      tag: 'gp-test',
    });
    const [worker] = context.serviceWorkers();
    expect(worker).toBeTruthy();
    const shown = (tag: string) =>
      worker!.evaluate(async (wanted) => {
        const scope = self as unknown as ServiceWorkerGlobalScope;
        return (await scope.registration.getNotifications({ tag: wanted })).map((item) => ({
          title: item.title,
          body: item.body,
          url: (item.data as { url: string }).url,
        }));
      }, tag);
    await expect
      .poll(() => shown('gp-test'))
      .toEqual([
        { title: 'Gymprint-Test', body: 'Benachrichtigungen kommen an.', url: '/settings/devices' },
      ]);

    // Antippen: offenes Fenster nach vorn, Navigation in den Bereich
    await worker!.evaluate(async () => {
      const scope = self as unknown as ServiceWorkerGlobalScope;
      const [notification] = await scope.registration.getNotifications({ tag: 'gp-test' });
      scope.dispatchEvent(
        new NotificationEvent('notificationclick', { notification: notification! }),
      );
    });
    await expect(page).toHaveURL(/\/settings\/devices$/);
    await expect(page.getByTestId('push-status')).toBeVisible();

    // Fremde Ziele öffnen nur die Startseite; ohne lesbare Nutzlast trotzdem eine Benachrichtigung
    await deliverPush(page, context, {
      kind: 'x',
      title: 'Fremd',
      url: 'https://evil.example/',
      tag: 'gp-evil',
    });
    await expect.poll(() => shown('gp-evil')).toEqual([{ title: 'Fremd', body: '', url: '/' }]);
  });
});
