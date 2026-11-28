import { signal } from '@angular/core';
import { provideRouter } from '@angular/router';
import { fireEvent, render, screen, waitFor, within } from '@testing-library/angular';

import { AccountService } from '../../core/auth/account.service';
import { ConnectivityService } from '../../core/offline/connectivity.service';
import { PreferencesService } from '../../core/preferences/preferences.service';
import type { Pairing, PairingDisplay } from '../../core/rivals/rival-pairing';
import {
  type PairingStreamItem,
  RivalPairingService,
} from '../../core/rivals/rival-pairing.service';
import { expectNoA11yViolations } from '../../../testing/a11y';
import { provideTestTranslations } from '../../../testing/translations';
import { RivalConnect } from './connect';

const TOKEN = 'q7Vf3kL0xYw2bN8sRt5uZA';

function display(): PairingDisplay {
  const now = Date.now();
  return {
    displayId: 'd1',
    token: TOKEN,
    tokenExpiresAt: new Date(now + 15_000).toISOString(),
    code: '482913',
    codeExpiresAt: new Date(now + 42_000).toISOString(),
    displayEndsAt: new Date(now + 300_000).toISOString(),
  };
}

const PAIRING: Pairing = {
  pairingId: 'p1',
  role: 'scanner',
  name: 'Alex Hartmann',
  confirmDeadline: new Date(Date.now() + 120_000).toISOString(),
  confirmed: false,
  otherConfirmed: false,
  state: 'pending',
};

describe('RivalConnect', () => {
  let getUserMedia: ReturnType<typeof vi.fn>;

  beforeEach(() =>
    vi.stubGlobal('matchMedia', (query: string) => ({
      matches: false,
      media: query,
      addEventListener: () => undefined,
      removeEventListener: () => undefined,
    })),
  );

  afterEach(() => {
    vi.unstubAllGlobals();
    history.replaceState(null, '', '/');
    Object.defineProperty(document, 'visibilityState', { configurable: true, value: 'visible' });
  });

  async function setup(options: { offline?: boolean; url?: string } = {}) {
    if (options.url) history.replaceState(null, '', options.url);
    const api = {
      startDisplay: vi.fn(async () => display()),
      nextToken: vi.fn(async () => display()),
      stopDisplay: vi.fn(),
      redeem: vi.fn(async () => PAIRING),
      get: vi.fn(async () => PAIRING),
      confirm: vi.fn(async () => ({ ...PAIRING, confirmed: true })),
      decline: vi.fn(async () => undefined),
      events: vi.fn(async function* (signal: AbortSignal): AsyncGenerator<PairingStreamItem> {
        yield { type: 'open' };
        await new Promise((resolve) => signal.addEventListener('abort', resolve, { once: true }));
      }),
    };
    getUserMedia = vi.fn(async () => {
      const error = new Error('denied');
      error.name = 'NotAllowedError';
      throw error;
    });
    Object.defineProperty(navigator, 'mediaDevices', {
      configurable: true,
      value: { getUserMedia },
    });
    const view = await render(RivalConnect, {
      providers: [
        provideTestTranslations(),
        provideRouter([]),
        { provide: RivalPairingService, useValue: api },
        {
          provide: AccountService,
          useValue: { account: signal({ id: 'p2', name: 'Sam Becker' }) },
        },
        {
          provide: ConnectivityService,
          useValue: { offline: signal(options.offline ?? false), online: signal(!options.offline) },
        },
      ],
    });
    view.fixture.debugElement.injector.get(PreferencesService).theme.set('dark');
    return { api, view };
  }

  it('shows the own code by default, with name, number code and the brightness hint', async () => {
    const { api, view } = await setup();
    expect(
      screen.getByRole('radio', { name: /Meinen Code zeigen/ }).getAttribute('aria-checked'),
    ).toBe('true');
    expect(screen.getByTestId('rival-code-name').textContent).toContain('Sam Becker');
    await screen.findByRole('img', { name: 'QR-Code zum Verbinden' });
    expect(api.startDisplay).toHaveBeenCalledTimes(1);
    expect(screen.getByRole('img', { name: 'Zahlencode 4 8 2 9 1 3' }).textContent).toContain(
      '482 913',
    );
    expect(
      screen.getByText(/QR-Code wechselt alle 10 Sekunden · Zahlencode gültig noch 0:4/),
    ).toBeTruthy();
    expect(screen.getByTestId('rival-code-brightness')).toBeTruthy();
    await expectNoA11yViolations(view.container);
  });

  it('hides the code as soon as the app is no longer in the foreground', async () => {
    const { api } = await setup();
    await screen.findByRole('img', { name: 'QR-Code zum Verbinden' });
    Object.defineProperty(document, 'visibilityState', { configurable: true, value: 'hidden' });
    document.dispatchEvent(new Event('visibilitychange'));
    await screen.findByText('Code ausgeblendet');
    expect(screen.queryByRole('img', { name: 'QR-Code zum Verbinden' })).toBeNull();
    expect(api.stopDisplay).toHaveBeenCalledWith('d1');
    Object.defineProperty(document, 'visibilityState', { configurable: true, value: 'visible' });
    fireEvent.click(screen.getByTestId('rival-code-veil'));
    await screen.findByRole('img', { name: 'QR-Code zum Verbinden' });
    expect(api.startDisplay).toHaveBeenCalledTimes(2);
  });

  it('starts the camera only after “Kamera öffnen” and offers the number code when denied', async () => {
    const { api, view } = await setup();
    await screen.findByRole('img', { name: 'QR-Code zum Verbinden' });
    fireEvent.click(screen.getByRole('radio', { name: /Code scannen/ }));
    await screen.findByRole('heading', { name: 'Code deines Gegenübers scannen' });
    expect(getUserMedia).not.toHaveBeenCalled();
    expect(api.stopDisplay).toHaveBeenCalled();
    await expectNoA11yViolations(view.container);

    fireEvent.click(screen.getByRole('button', { name: 'Kamera öffnen' }));
    await screen.findByTestId('rival-scan-problem');
    expect(getUserMedia).toHaveBeenCalledWith({
      audio: false,
      video: { facingMode: { ideal: 'environment' } },
    });
    expect(screen.getByTestId('rival-scan-problem').textContent).toContain('Zahlencode');
  });

  it('checks the number code right after the sixth digit and asks both to confirm', async () => {
    const { api, view } = await setup();
    fireEvent.click(screen.getByRole('radio', { name: /Code scannen/ }));
    fireEvent.click(await screen.findByRole('button', { name: 'Zahlencode eingeben' }));
    const fields = await screen.findByRole('group', {
      name: 'Zahlencode, 0 von 6 Ziffern eingegeben',
    });
    expect(screen.getByText('Der Code gilt 60 Sekunden und nur einmal.')).toBeTruthy();
    await expectNoA11yViolations(view.container);
    for (const digit of '48291') fireEvent.click(screen.getByRole('button', { name: digit }));
    expect(fields.getAttribute('aria-label')).toBe('Zahlencode, 5 von 6 Ziffern eingegeben');
    expect(api.redeem).not.toHaveBeenCalled();
    fireEvent.keyDown(fields, { key: '3' });
    expect(api.redeem).toHaveBeenCalledWith({ code: '482913' });

    const sheet = await screen.findByRole('dialog', { name: 'Verbinden' });
    await within(sheet).findByText('Alex Hartmann');
    expect(within(sheet).getByText('Mit dir verbinden möchte')).toBeTruthy();
    fireEvent.click(within(sheet).getByRole('button', { name: 'Verbinden' }));
    await within(sheet).findByText(/Warte auf Alex …/);
    expect(api.confirm).toHaveBeenCalledWith('p1');
  });

  it('removes the token from the address at once and redeems it', async () => {
    const { api } = await setup({ url: `/rivals/connect#${TOKEN}` });
    expect(location.hash).toBe('');
    expect(location.pathname).toBe('/rivals/connect');
    expect(api.redeem).toHaveBeenCalledWith({ token: TOKEN });
    expect(api.startDisplay).not.toHaveBeenCalled();
    await screen.findByRole('dialog', { name: 'Verbinden' });
  });

  it('is locked while offline', async () => {
    const { api, view } = await setup({ offline: true });
    expect(screen.getByRole('heading', { name: 'Keine Internetverbindung' })).toBeTruthy();
    expect(screen.queryByRole('img', { name: 'QR-Code zum Verbinden' })).toBeNull();
    await waitFor(() => expect(api.startDisplay).not.toHaveBeenCalled());
    await expectNoA11yViolations(view.container);
  });
});
