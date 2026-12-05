import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { Router, provideRouter } from '@angular/router';
import { fireEvent, render, screen, waitFor, within } from '@testing-library/angular';

import { AccountService } from '../../core/auth/account.service';
import { ConsentStatus } from '../../core/privacy/privacy';
import { expectNoA11yViolations } from '../../../testing/a11y';
import { provideTestTranslations } from '../../../testing/translations';
import { Consent } from './consent';
import { PrivacyPage } from './privacy-page';

const notice = {
  noticeVersion: 2,
  textDe: '# Datenschutzhinweise\n\n## Speicherung auf dem Server\n\nServer in Deutschland.',
  textEn: '# Privacy notice\n\nServer in Germany.',
  validFrom: '2026-11-20T08:00:00Z',
};
const firstTime: ConsentStatus = {
  currentVersion: 2,
  acceptedVersion: null,
  acceptedAt: null,
  required: true,
};

function stubMedia() {
  vi.stubGlobal('matchMedia', () => ({
    matches: false,
    addEventListener: vi.fn(),
    removeEventListener: vi.fn(),
  }));
  vi.spyOn(window.history, 'back').mockImplementation(() => undefined);
}

describe('Consent', () => {
  let backend: HttpTestingController;

  beforeEach(() => {
    localStorage.clear();
    stubMedia();
  });

  afterEach(() => {
    vi.unstubAllGlobals();
    vi.restoreAllMocks();
  });

  async function renderConsent(status = firstTime, returnUrl?: string) {
    const view = await render(Consent, {
      inputs: returnUrl ? { returnUrl } : {},
      providers: [
        provideRouter([]),
        provideHttpClient(),
        provideHttpClientTesting(),
        provideTestTranslations(),
      ],
    });
    backend = TestBed.inject(HttpTestingController);
    backend.expectOne('/api/public/privacy-notice').flush(notice);
    backend.expectOne('/api/account/consent').flush(status);
    await view.fixture.whenStable();
    view.fixture.detectChanges();
    return view;
  }

  it('confirms only after the checkbox and returns to the target', async () => {
    const { container } = await renderConsent(firstTime, '/plans');
    const navigate = vi.spyOn(TestBed.inject(Router), 'navigateByUrl').mockResolvedValue(true);
    expect(
      screen.getByRole('heading', { level: 1, name: 'Deine Daten bei Gymprint' }),
    ).toBeTruthy();
    expect(screen.getByText('Speicherung auf dem Server')).toBeTruthy();
    const confirm = screen.getByRole('button', { name: 'Bestätigen & fortfahren' });
    expect(confirm.hasAttribute('disabled')).toBe(true);
    await expectNoA11yViolations(container);

    fireEvent.click(
      screen.getByRole('checkbox', {
        name: 'Ich habe die Datenschutzhinweise gelesen und stimme zu.',
      }),
    );
    await waitFor(() => expect(confirm.hasAttribute('disabled')).toBe(false));
    fireEvent.click(confirm);
    const post = backend.expectOne({ method: 'POST', url: '/api/account/consent' });
    expect(post.request.body).toEqual({ noticeVersion: 2 });
    post.flush({
      ...firstTime,
      acceptedVersion: 2,
      acceptedAt: '2026-11-25T08:00:00Z',
      required: false,
    });
    await waitFor(() => expect(navigate).toHaveBeenCalledWith('/plans'));
  });

  it('never follows foreign targets', async () => {
    await renderConsent(firstTime, '//evil.example/');
    const navigate = vi.spyOn(TestBed.inject(Router), 'navigateByUrl').mockResolvedValue(true);
    fireEvent.click(screen.getByRole('checkbox'));
    fireEvent.click(await screen.findByRole('button', { name: 'Bestätigen & fortfahren' }));
    backend
      .expectOne({ method: 'POST', url: '/api/account/consent' })
      .flush({ ...firstTime, acceptedVersion: 2, required: false });
    // ohne eigenes Ziel führt die erste Bestätigung ins Erstgespräch (#112)
    await waitFor(() => expect(navigate).toHaveBeenCalledWith('/onboarding'));
  });

  it('explains a new version and shows the full text', async () => {
    await renderConsent({ ...firstTime, acceptedVersion: 1, acceptedAt: '2026-01-01T08:00:00Z' });
    expect(
      screen.getByRole('heading', { level: 1, name: 'Neue Datenschutzhinweise' }),
    ).toBeTruthy();
    expect(screen.getByText(/neue Fassung \(Version 2\)/)).toBeTruthy();
    fireEvent.click(screen.getByRole('button', { name: 'Datenschutzhinweise lesen' }));
    const sheet = await screen.findByRole('dialog', { name: 'Datenschutzhinweise' });
    expect(
      within(sheet).getByRole('heading', { level: 3, name: 'Speicherung auf dem Server' }),
    ).toBeTruthy();
    expect(within(sheet).getByText(/Version 2 · gültig ab 20. November 2026/)).toBeTruthy();
  });

  it('asks again when the version was replaced meanwhile and needs a connection', async () => {
    await renderConsent();
    fireEvent.click(screen.getByRole('checkbox'));
    fireEvent.click(await screen.findByRole('button', { name: 'Bestätigen & fortfahren' }));
    backend
      .expectOne({ method: 'POST', url: '/api/account/consent' })
      .error(new ProgressEvent('error'), { status: 0 });
    expect(await screen.findByRole('alert')).toHaveProperty(
      'textContent',
      expect.stringContaining('braucht Gymprint eine Verbindung'),
    );

    fireEvent.click(screen.getByRole('checkbox'));
    fireEvent.click(await screen.findByRole('button', { name: 'Bestätigen & fortfahren' }));
    backend
      .expectOne({ method: 'POST', url: '/api/account/consent' })
      .flush(
        { errorKey: 'error.privacy.consentOutdated' },
        { status: 409, statusText: 'Conflict' },
      );
    await waitFor(() =>
      backend.expectOne('/api/public/privacy-notice').flush({ ...notice, noticeVersion: 3 }),
    );
    backend.expectOne('/api/account/consent').flush({ ...firstTime, currentVersion: 3 });
    expect(await screen.findByText(/neue Fassung\. Bitte lies sie/)).toBeTruthy();
    expect((screen.getByRole('checkbox') as HTMLInputElement).checked).toBe(false);
  });

  it('signs out after confirming the decline', async () => {
    await renderConsent();
    const logout = vi
      .spyOn(TestBed.inject(AccountService), 'logout')
      .mockImplementation(() => undefined);
    fireEvent.click(screen.getByRole('button', { name: 'Ablehnen' }));
    const dialog = await screen.findByRole('dialog', { name: 'Ohne Zustimmung abmelden?' });
    fireEvent.click(within(dialog).getByRole('button', { name: 'Abmelden' }));
    await waitFor(() => expect(logout).toHaveBeenCalledTimes(1));
  });
});

describe('PrivacyPage', () => {
  afterEach(() => vi.restoreAllMocks());

  it('shows the stored notice while offline', async () => {
    localStorage.setItem('gp.privacyNotice', JSON.stringify(notice));
    const view = await render(PrivacyPage, {
      providers: [provideHttpClient(), provideHttpClientTesting(), provideTestTranslations()],
    });
    TestBed.inject(HttpTestingController)
      .expectOne('/api/public/privacy-notice')
      .error(new ProgressEvent('error'), { status: 0 });
    await view.fixture.whenStable();
    view.fixture.detectChanges();
    expect(screen.getByRole('status').textContent).toContain('Ohne Verbindung');
    expect(screen.getByRole('heading', { level: 2, name: 'Datenschutzhinweise' })).toBeTruthy();
    await expectNoA11yViolations(view.container);
  });

  it('explains when nothing is stored yet', async () => {
    localStorage.clear();
    const view = await render(PrivacyPage, {
      providers: [provideHttpClient(), provideHttpClientTesting(), provideTestTranslations()],
    });
    TestBed.inject(HttpTestingController)
      .expectOne('/api/public/privacy-notice')
      .error(new ProgressEvent('error'), { status: 0 });
    await view.fixture.whenStable();
    view.fixture.detectChanges();
    expect(screen.getByRole('alert').textContent).toContain('noch nicht gespeichert');
  });
});
