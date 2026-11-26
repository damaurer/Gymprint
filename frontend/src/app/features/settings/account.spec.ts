import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { fireEvent, render, screen } from '@testing-library/angular';

import { AccountService } from '../../core/auth/account.service';
import { SignOutService } from '../../core/offline/sign-out.service';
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
    const signOut = vi.spyOn(TestBed.inject(SignOutService), 'signOut').mockResolvedValue(true);

    expect(await screen.findByText('Angemeldet als Sportler Eins.')).toBeTruthy();
    fireEvent.click(screen.getByRole('button', { name: 'Abmelden' }));
    expect(signOut).toHaveBeenCalledWith({ deleteLocalData: false });

    fireEvent.click(screen.getByRole('switch', { name: /Lokale Daten beim Abmelden löschen/ }));
    fireEvent.click(screen.getByRole('button', { name: 'Abmelden' }));
    expect(signOut).toHaveBeenLastCalledWith({ deleteLocalData: true });
    expect(screen.queryByRole('link', { name: 'Administration' })).toBeNull();
    await expectNoA11yViolations(container);
  });

  it('offers the administration only to admins', async () => {
    await render(AccountSettings, {
      providers: [
        provideRouter([]),
        provideHttpClient(),
        provideHttpClientTesting(),
        provideTestTranslations(),
      ],
    });
    const loaded = TestBed.inject(AccountService).load();
    TestBed.inject(HttpTestingController)
      .expectOne('/api/account')
      .flush({
        id: 'p1',
        login: 'admin',
        name: 'Ada Admin',
        email: null,
        language: 'de',
        timeZone: 'Europe/Berlin',
        authorities: ['ROLE_ADMIN', 'ROLE_USER'],
        appVersion: null,
      });
    await loaded;
    const link = await screen.findByRole('link', { name: 'Administration' });
    expect(link.getAttribute('href')).toBe('/admin');
  });
});
