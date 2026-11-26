import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { fireEvent, render, screen, waitFor, within } from '@testing-library/angular';

import { expectNoA11yViolations } from '../../../testing/a11y';
import { provideTestTranslations } from '../../../testing/translations';
import { InvitationSettings } from './invitations';

const PROVIDERS = [provideHttpClient(), provideHttpClientTesting(), provideTestTranslations()];

const INVITATION = {
  id: 'i1',
  email: 'freundin@example.org',
  status: 'OPEN',
  byAdmin: false,
  invitedByName: 'Sportler Eins',
  sentAt: '2026-11-20T08:00:00Z',
  expiresAt: '2026-11-27T08:00:00Z',
  closedAt: null,
};

describe('InvitationSettings', () => {
  beforeEach(() =>
    vi.stubGlobal('matchMedia', (query: string) => ({
      matches: false,
      media: query,
      addListener: vi.fn(),
      removeListener: vi.fn(),
      addEventListener: vi.fn(),
      removeEventListener: vi.fn(),
    })),
  );
  afterEach(() => {
    vi.unstubAllGlobals();
    vi.restoreAllMocks();
  });

  it('stays hidden while the quota is 0', async () => {
    const view = await render(InvitationSettings, { providers: PROVIDERS });
    TestBed.inject(HttpTestingController)
      .expectOne('/api/invitations')
      .flush({ quota: 0, used: 0, invitations: [] });
    await view.fixture.whenStable();
    expect(screen.queryByRole('heading', { name: 'Einladungen' })).toBeNull();
  });

  it('stays hidden offline', async () => {
    const view = await render(InvitationSettings, { providers: PROVIDERS });
    TestBed.inject(HttpTestingController)
      .expectOne('/api/invitations')
      .error(new ProgressEvent('error'), { status: 0 });
    await view.fixture.whenStable();
    expect(screen.queryByRole('heading', { name: 'Einladungen' })).toBeNull();
  });

  it('lets members invite within their quota and revoke their own invitations', async () => {
    vi.spyOn(window.history, 'back').mockImplementation(() => undefined);
    const view = await render(InvitationSettings, { providers: PROVIDERS });
    const backend = TestBed.inject(HttpTestingController);
    backend.expectOne('/api/invitations').flush({ quota: 2, used: 1, invitations: [INVITATION] });
    await view.fixture.whenStable();
    view.fixture.detectChanges();

    expect(screen.getByRole('heading', { level: 3, name: 'Einladungen' })).toBeTruthy();
    expect(screen.getByText('1 von 2 Einladungen verwendet.')).toBeTruthy();
    const list = screen.getByRole('list', { name: 'Deine Einladungen' });
    expect(within(list).getByText('freundin@example.org')).toBeTruthy();
    expect(within(list).getByText('Offen')).toBeTruthy();
    await expectNoA11yViolations(view.container);

    fireEvent.click(
      screen.getByRole('button', { name: 'Einladung an freundin@example.org widerrufen' }),
    );
    const dialog = await screen.findByRole('dialog', { name: 'Einladung widerrufen?' });
    fireEvent.click(within(dialog).getByRole('button', { name: 'Widerrufen' }));
    await waitFor(() =>
      backend
        .expectOne({ method: 'POST', url: '/api/invitations/i1/revoke' })
        .flush({ ...INVITATION, status: 'REVOKED' }),
    );
    await waitFor(() =>
      backend
        .expectOne('/api/invitations')
        .flush({ quota: 2, used: 0, invitations: [{ ...INVITATION, status: 'REVOKED' }] }),
    );
    view.fixture.detectChanges();
    expect(screen.getByText('0 von 2 Einladungen verwendet.')).toBeTruthy();
    expect(screen.queryByRole('button', { name: /widerrufen$/ })).toBeNull();
    backend.verify();
  });
});
