import { TestBed } from '@angular/core/testing';
import { ActivatedRoute, convertToParamMap } from '@angular/router';
import { fireEvent, render, screen } from '@testing-library/angular';

import { AccountService } from '../../core/auth/account.service';
import { ConnectivityService } from '../../core/offline/connectivity.service';
import { expectNoA11yViolations } from '../../../testing/a11y';
import { provideTestTranslations } from '../../../testing/translations';
import { PASSKEYS_SUPPORTED, PasskeySettings } from './passkey';

async function renderPasskey(options: { supported?: boolean; passkey?: string } = {}) {
  const query = options.passkey ? { passkey: options.passkey } : {};
  return render(PasskeySettings, {
    providers: [
      provideTestTranslations(),
      { provide: PASSKEYS_SUPPORTED, useValue: options.supported ?? true },
      {
        provide: ActivatedRoute,
        useValue: { snapshot: { queryParamMap: convertToParamMap(query) } },
      },
    ],
  });
}

describe('PasskeySettings', () => {
  it('starts the passkey setup in Keycloak', async () => {
    const { container } = await renderPasskey();
    const setUp = vi
      .spyOn(TestBed.inject(AccountService), 'setUpPasskey')
      .mockReturnValue(undefined);

    expect(
      screen.getByRole('heading', { name: 'Mit Fingerabdruck oder Face ID anmelden' }),
    ).toBeTruthy();
    fireEvent.click(screen.getByRole('button', { name: 'Passkey einrichten' }));
    expect(setUp).toHaveBeenCalledOnce();
    expect(screen.queryByRole('status')).toBeNull();
    await expectNoA11yViolations(container);
  });

  it('needs a connection to set up a passkey', async () => {
    const { fixture } = await renderPasskey();
    TestBed.inject(ConnectivityService).markUnreachable();
    fixture.detectChanges();

    expect(
      screen.getByRole('button', {
        name: 'Passkey einrichten',
        description: 'Passkeys lassen sich nur online einrichten.',
      }),
    ).toHaveProperty('disabled', true);
  });

  it('shows the result after returning from Keycloak', async () => {
    const { container } = await renderPasskey({ passkey: 'success' });
    expect(screen.getByRole('status').textContent).toContain('Passkey eingerichtet.');
    await expectNoA11yViolations(container);
  });

  it('reports a failed setup as an alert', async () => {
    await renderPasskey({ passkey: 'error' });
    expect(screen.getByRole('alert').textContent).toContain(
      'Der Passkey ließ sich nicht einrichten.',
    );
  });

  it('ignores unknown results', async () => {
    await renderPasskey({ passkey: '<b>x</b>' });
    expect(screen.queryByRole('status')).toBeNull();
    expect(screen.queryByRole('alert')).toBeNull();
  });

  it('explains when the browser cannot use passkeys', async () => {
    await renderPasskey({ supported: false });
    expect(screen.queryByRole('button', { name: 'Passkey einrichten' })).toBeNull();
    expect(screen.getByText(/Dieser Browser kann keine Passkeys/)).toBeTruthy();
  });
});
