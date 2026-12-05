import { signal } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { fireEvent, render, screen } from '@testing-library/angular';

import type { GymShareLink } from '../../core/gyms/homegym';
import { HomegymShareService } from '../../core/gyms/homegym.service';
import { LOCAL_NOW } from '../../core/offline/local-store.service';
import { ConfirmService } from '../../shared/ui/confirm/confirm';
import { ToastService } from '../../shared/ui/toast/toast.service';
import { expectNoA11yViolations } from '../../../testing/a11y';
import { provideTestTranslations } from '../../../testing/translations';
import { HomegymShareSheet } from './homegym-share-sheet';
import { SHEET_DATA, SheetRef } from '../../shared/ui/sheet/sheet-ref';

const NOW = new Date('2026-11-27T08:00:00Z');

function link(overrides: Partial<GymShareLink>): GymShareLink {
  return {
    id: 's1',
    gymId: 'h1',
    permission: 'view',
    expiresAt: null,
    revoked: false,
    createdAt: '2026-11-20T08:00:00Z',
    pending: false,
    ...overrides,
  };
}

async function setup(links: GymShareLink[] = [], members = 2) {
  const shares = {
    links: signal(links),
    create: vi.fn().mockResolvedValue({ id: 's9', token: 'tokentokentokentokento' }),
    revoke: vi.fn().mockResolvedValue(undefined),
    memberCount: vi.fn().mockResolvedValue(members),
    endAll: vi.fn().mockResolvedValue(undefined),
  };
  const confirm = vi.fn().mockResolvedValue(true);
  const writeText = vi.fn().mockResolvedValue(undefined);
  Object.defineProperty(navigator, 'clipboard', { value: { writeText }, configurable: true });
  const result = await render(HomegymShareSheet, {
    providers: [
      provideTestTranslations(),
      { provide: SHEET_DATA, useValue: { gymId: 'h1', name: 'Garage' } },
      { provide: SheetRef, useValue: { close: vi.fn() } },
      { provide: HomegymShareService, useValue: shares },
      { provide: ConfirmService, useValue: { confirm } },
      { provide: LOCAL_NOW, useValue: () => NOW },
    ],
  });
  const toast = vi.spyOn(TestBed.inject(ToastService), 'show');
  return { ...result, shares, confirm, writeText, toast };
}

describe('HomegymShareSheet (#89)', () => {
  it('shares a view-only link by default, with “Mitpflegen” and expiry on request', async () => {
    const { container, shares, writeText, toast, fixture } = await setup();
    expect(await screen.findByText('2 Personen nutzen mit')).toBeTruthy();
    expect(screen.getByRole('radio', { name: 'Nur ansehen' }).getAttribute('aria-checked')).toBe(
      'true',
    );
    await expectNoA11yViolations(container);

    fireEvent.click(screen.getByRole('radio', { name: 'Mitpflegen' }));
    fireEvent.click(screen.getByRole('radio', { name: '7 Tage' }));
    fireEvent.click(screen.getByRole('button', { name: 'Link teilen' }));
    await fixture.whenStable();
    expect(shares.create).toHaveBeenCalledWith('h1', { permission: 'edit', expiry: 7 });

    const field = await screen.findByLabelText<HTMLInputElement>('Link');
    expect(field.value).toBe(`${location.origin}/share/gym/tokentokentokentokento`);
    fireEvent.click(screen.getByRole('button', { name: 'Link kopieren' }));
    await vi.waitFor(() => expect(toast).toHaveBeenCalledWith('Link kopiert.'));
    expect(writeText).toHaveBeenCalledWith(field.value);
    await expectNoA11yViolations(container);
  });

  it('lists the own links with revoke and ends access for everyone', async () => {
    const { shares, confirm, fixture } = await setup([
      link({ id: 's1', permission: 'edit' }),
      link({ id: 's2', revoked: true }),
    ]);
    const items = await screen.findAllByTestId('gym-share-item');
    expect(items.map((item) => item.getAttribute('data-state'))).toEqual(['active', 'revoked']);
    expect(items[0].textContent).toContain('Mitpflegen');
    fireEvent.click(screen.getByRole('button', { name: 'Widerrufen' }));
    await vi.waitFor(() => expect(shares.revoke).toHaveBeenCalledWith('s1'));

    fireEvent.click(screen.getByRole('button', { name: 'Zugriff für alle beenden' }));
    await vi.waitFor(() => expect(shares.endAll).toHaveBeenCalledWith('h1'));
    expect(confirm).toHaveBeenCalledTimes(2);
    await fixture.whenStable();
    expect(screen.getByTestId('gym-share-members').textContent).toContain('Noch niemand');
  });
});
