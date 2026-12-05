import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { signal } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { render, screen } from '@testing-library/angular';

import { AccountService } from '../../core/auth/account.service';
import { expectNoA11yViolations } from '../../../testing/a11y';
import { provideTestTranslations } from '../../../testing/translations';
import { HelpSettings } from './help';

function providers(feedback: string | null) {
  return [
    provideRouter([]),
    provideHttpClient(),
    provideHttpClientTesting(),
    provideTestTranslations(),
    {
      provide: AccountService,
      useValue: {
        account: signal({ links: { account: 'https://sso.example.org/account', feedback } }),
      },
    },
  ];
}

describe('HelpSettings', () => {
  it('links feedback, the privacy notice with the accepted version and shows the app version', async () => {
    const view = await render(HelpSettings, {
      inputs: { appVersion: '0.4.0' },
      providers: providers('https://github.com/damaurer/Gymprint/issues'),
    });
    TestBed.inject(HttpTestingController).expectOne('/api/account/consent').flush({
      currentVersion: 2,
      acceptedVersion: 2,
      acceptedAt: '2026-11-21T08:00:00Z',
      required: false,
    });
    await view.fixture.whenStable();
    view.fixture.detectChanges();

    const feedback = screen.getByRole('link', { name: /Feedback und Fehler melden/ });
    expect(feedback.getAttribute('href')).toBe('https://github.com/damaurer/Gymprint/issues');
    expect(feedback.getAttribute('rel')).toBe('noopener');
    expect(screen.getByText('Zugestimmt am 21. November 2026 (Version 2).')).toBeTruthy();
    const privacy = screen.getByRole('link', { name: /Datenschutzhinweise/ });
    expect(privacy.getAttribute('href')).toBe('/settings/privacy');
    expect(screen.getByText('0.4.0')).toBeTruthy();
    await expectNoA11yViolations(view.container);
  });

  it('still offers the notice offline and hides feedback when not configured', async () => {
    await render(HelpSettings, { providers: providers(null) });
    TestBed.inject(HttpTestingController)
      .expectOne('/api/account/consent')
      .error(new ProgressEvent('error'), { status: 0 });
    expect(await screen.findByRole('link', { name: /Datenschutzhinweise/ })).toBeTruthy();
    expect(screen.queryByText(/Zugestimmt/)).toBeNull();
    expect(screen.queryByRole('link', { name: /Feedback/ })).toBeNull();
    expect(screen.getByText('unbekannt')).toBeTruthy();
  });
});
