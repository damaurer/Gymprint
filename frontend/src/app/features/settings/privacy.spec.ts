import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { render, screen } from '@testing-library/angular';

import { expectNoA11yViolations } from '../../../testing/a11y';
import { provideTestTranslations } from '../../../testing/translations';
import { PrivacySettings } from './privacy';

describe('PrivacySettings', () => {
  it('shows the accepted version and links to the full text', async () => {
    const view = await render(PrivacySettings, {
      providers: [
        provideRouter([]),
        provideHttpClient(),
        provideHttpClientTesting(),
        provideTestTranslations(),
      ],
    });
    TestBed.inject(HttpTestingController).expectOne('/api/account/consent').flush({
      currentVersion: 2,
      acceptedVersion: 2,
      acceptedAt: '2026-11-21T08:00:00Z',
      required: false,
    });
    await view.fixture.whenStable();
    view.fixture.detectChanges();
    expect(screen.getByText('Zugestimmt am 21. November 2026 (Version 2).')).toBeTruthy();
    const link = screen.getByRole('link', { name: 'Datenschutzhinweise lesen' });
    expect(link.getAttribute('href')).toBe('/settings/privacy');
    await expectNoA11yViolations(view.container);
  });

  it('still offers the notice offline', async () => {
    await render(PrivacySettings, {
      providers: [
        provideRouter([]),
        provideHttpClient(),
        provideHttpClientTesting(),
        provideTestTranslations(),
      ],
    });
    TestBed.inject(HttpTestingController)
      .expectOne('/api/account/consent')
      .error(new ProgressEvent('error'), { status: 0 });
    expect(await screen.findByRole('link', { name: 'Datenschutzhinweise lesen' })).toBeTruthy();
    expect(screen.queryByText(/Zugestimmt/)).toBeNull();
  });
});
