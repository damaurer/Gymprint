import { CDPSession } from '@playwright/test';

import { expect, keycloakAdmin, signInOtherPerson, test } from './fixtures';

/**
 * Passkeys (ADR 0120): In den Einstellungen einrichten, danach ohne Passwort anmelden. Fingerabdruck bzw. Face ID
 * übernimmt ein virtueller Authenticator von Chromium (WebAuthn über CDP) mit bestätigter Person am Gerät.
 */
test.describe('Passkey', () => {
  test.skip(
    ({ browserName }) => browserName !== 'chromium',
    'Virtueller Authenticator nur in Chromium',
  );

  test('einrichten und damit ohne Passwort anmelden, als Admin ohne Einmalcode', async ({
    browser,
    baseURL,
  }) => {
    const { context, page } = await signInOtherPerson(browser);
    const cdp = await context.newCDPSession(page);
    await addFingerprintAuthenticator(cdp);

    await page.goto('/settings');
    const card = page.getByTestId('settings-passkey');
    await expect(
      card.getByRole('heading', { name: 'Mit Fingerabdruck oder Face ID anmelden' }),
    ).toBeVisible();
    await card.getByRole('button', { name: 'Passkey einrichten' }).click();

    // Seite von Keycloak; der Name des Passkeys kommt über eine Abfrage des Browsers
    await expect(page.getByRole('heading', { name: 'Passkey einrichten' })).toBeVisible();
    page.once('dialog', (dialog) => void dialog.accept('Testgerät'));
    await expect(page.getByText(/nur auf Einladung/)).toHaveCount(0);
    await page.getByRole('button', { name: 'Einrichten' }).click();
    await page.waitForURL(
      (url) => url.pathname === '/settings' && url.search === '?passkey=success',
    );
    await expect(page.getByTestId('settings-passkey').getByRole('status')).toContainText(
      'Passkey eingerichtet.',
    );
    const { credentials } = (await cdp.send('WebAuthn.getCredentials', {
      authenticatorId: authenticator,
    })) as { credentials: { isResidentCredential: boolean }[] };
    expect(credentials).toHaveLength(1);
    expect(credentials[0]?.isResidentCredential).toBe(true);

    // Abmelden und mit dem Passkey wieder anmelden, jetzt als Administrator
    const login = (await (await page.request.get('/api/account')).json()) as { login: string };
    await makeAdmin(login.login);
    // Neue Sitzung ohne Cookies von App und Keycloak; der Passkey bleibt im Authenticator
    await page.context().clearCookies();
    // Ohne Berührung bietet das Feld den Passkey nur an (Conditional UI), sonst meldete es sofort an
    await setTouch(cdp, false);
    await page.goto('/oauth2/authorization/keycloak');
    await expect(page.locator('#username')).toHaveAttribute('autocomplete', 'username webauthn');
    await setTouch(cdp, true);
    await page.getByRole('link', { name: 'Mit Passkey anmelden' }).click();
    await page.waitForURL(
      (url) => url.origin === new URL(baseURL ?? '').origin && !url.pathname.startsWith('/login/'),
    );
    expect(page.url()).not.toContain('CONFIGURE_TOTP');
    const account = (await (await page.request.get('/api/account')).json()) as {
      login: string;
      authorities: string[];
    };
    expect(account.login).toBe(login.login);
    expect(account.authorities).toContain('ROLE_ADMIN');
    await context.close();
  });
});

let authenticator = '';

/** Plattform-Authenticator wie Touch ID oder Face ID: auffindbare Schlüssel, Person am Gerät bestätigt. */
async function addFingerprintAuthenticator(cdp: CDPSession): Promise<void> {
  await cdp.send('WebAuthn.enable');
  const added = (await cdp.send('WebAuthn.addVirtualAuthenticator', {
    options: {
      protocol: 'ctap2',
      transport: 'internal',
      hasResidentKey: true,
      hasUserVerification: true,
      isUserVerified: true,
      automaticPresenceSimulation: true,
    },
  })) as { authenticatorId: string };
  authenticator = added.authenticatorId;
}

async function makeAdmin(username: string): Promise<void> {
  const { api, users } = await keycloakAdmin();
  const [user] = (await (await api.get(`${users}?username=${username}&exact=true`)).json()) as {
    id: string;
  }[];
  const role = await (await api.get('/admin/realms/gymprint/roles/ROLE_ADMIN')).json();
  const assigned = await api.post(`${users}/${user?.id}/role-mappings/realm`, { data: [role] });
  expect(assigned.ok()).toBe(true);
  await api.dispose();
}

/** Finger auf dem Sensor: Der virtuelle Authenticator bestätigt Anfragen sofort oder gar nicht. */
async function setTouch(cdp: CDPSession, enabled: boolean): Promise<void> {
  await cdp.send('WebAuthn.setAutomaticPresenceSimulation', {
    authenticatorId: authenticator,
    enabled,
  });
}
