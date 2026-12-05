import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { fireEvent, render, screen } from '@testing-library/angular';

import { AccountService } from '../../core/auth/account.service';
import { expectNoA11yViolations } from '../../../testing/a11y';
import { provideTestTranslations } from '../../../testing/translations';
import { AccountSettings } from './account';

describe('AccountSettings', () => {
  it('shows the person and signs out', async () => {
    const { container } = await render(AccountSettings, {
      providers: [provideHttpClient(), provideHttpClientTesting(), provideTestTranslations()],
    });
    const account = TestBed.inject(AccountService);
    const loaded = account.load();
    TestBed.inject(HttpTestingController).expectOne('/api/account').flush({
      login: 'sportler1',
      name: 'Sportler Eins',
      email: 'sportler1@example.org',
      authorities: [],
      appVersion: null,
      id: 'p1',
      language: 'de',
      timeZone: 'Europe/Berlin',
    });
    await loaded;
    const logout = vi.spyOn(account, 'logout').mockImplementation(() => undefined);

    expect(await screen.findByText('Angemeldet als Sportler Eins.')).toBeTruthy();
    fireEvent.click(screen.getByRole('button', { name: 'Abmelden' }));
    expect(logout).toHaveBeenCalledTimes(1);
    await expectNoA11yViolations(container);
  });
});
