import { signal } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { fireEvent, render, screen } from '@testing-library/angular';

import { ConnectivityService } from '../../core/offline/connectivity.service';
import { LOCAL_NOW } from '../../core/offline/local-store.service';
import type { SharedPlanLink } from '../../core/plans/shared-plan';
import { SharedPlanService } from '../../core/plans/shared-plan.service';
import { ConfirmService } from '../../shared/ui/confirm/confirm';
import { ToastService } from '../../shared/ui/toast/toast.service';
import { expectNoA11yViolations } from '../../../testing/a11y';
import { provideTestTranslations } from '../../../testing/translations';
import { ShareSheet } from './share-sheet';
import { SHEET_DATA, SheetRef } from '../../shared/ui/sheet/sheet-ref';

const NOW = new Date('2026-11-26T08:00:00Z');

function link(overrides: Partial<SharedPlanLink>): SharedPlanLink {
  return {
    id: 's1',
    planId: 'p1',
    note: null,
    expiresAt: null,
    revoked: false,
    createdAt: '2026-11-20T08:00:00Z',
    pending: false,
    ...overrides,
  };
}

async function setup(links: SharedPlanLink[] = [], confirmed = true) {
  const shares = {
    links: signal(links),
    create: vi.fn().mockResolvedValue({ id: 's9', token: 'tokentokentokentokento' }),
    revoke: vi.fn().mockResolvedValue(undefined),
  };
  const confirm = vi.fn().mockResolvedValue(confirmed);
  const writeText = vi.fn().mockResolvedValue(undefined);
  Object.defineProperty(navigator, 'clipboard', { value: { writeText }, configurable: true });
  const result = await render(ShareSheet, {
    providers: [
      provideTestTranslations(),
      { provide: SHEET_DATA, useValue: { planId: 'p1', name: 'Tag A · Push' } },
      { provide: SheetRef, useValue: { close: vi.fn() } },
      { provide: SharedPlanService, useValue: shares },
      { provide: ConfirmService, useValue: { confirm } },
      { provide: LOCAL_NOW, useValue: () => NOW },
    ],
  });
  const toast = vi.spyOn(TestBed.inject(ToastService), 'show');
  return { ...result, shares, confirm, writeText, toast };
}

describe('ShareSheet', () => {
  it('creates a link with expiry and note and offers to copy it', async () => {
    const { container, shares, writeText, toast, fixture } = await setup();
    await expectNoA11yViolations(container);
    fireEvent.click(screen.getByRole('radio', { name: '30 Tage' }));
    fireEvent.input(screen.getByLabelText(/Hinweis/), { target: { value: 'Von Anna' } });
    fireEvent.click(screen.getByRole('button', { name: 'Link erstellen' }));
    await fixture.whenStable();

    expect(shares.create).toHaveBeenCalledWith('p1', { expiry: 30, note: 'Von Anna' });
    const field = await screen.findByLabelText<HTMLInputElement>('Link zum Plan');
    expect(field.value).toBe(`${location.origin}/share/tokentokentokentokento`);
    expect(screen.getByText(/Den Link siehst du nur jetzt/)).toBeTruthy();
    await expectNoA11yViolations(container);

    fireEvent.click(screen.getByRole('button', { name: 'Link kopieren' }));
    await vi.waitFor(() => expect(toast).toHaveBeenCalledWith('Link kopiert.'));
    expect(writeText).toHaveBeenCalledWith(field.value);
  });

  it('explains offline that the link works after the next sync', async () => {
    const { fixture } = await setup();
    TestBed.inject(ConnectivityService).markUnreachable();
    fireEvent.click(screen.getByRole('button', { name: 'Link erstellen' }));
    await fixture.whenStable();
    expect(await screen.findByText(/sobald dein Gerät abgeglichen hat/)).toBeTruthy();
  });

  it('lists the links of the plan with their state and revokes after confirmation', async () => {
    const { shares, confirm, toast, fixture } = await setup([
      link({ id: 'a', note: 'Für Ben' }),
      link({ id: 'b', revoked: true }),
      link({ id: 'c', expiresAt: '2026-11-25T08:00:00Z' }),
      link({ id: 'd', pending: true, createdAt: null }),
      link({ id: 'e', planId: 'other' }),
    ]);
    const items = screen.getAllByTestId('share-item');
    expect(items.map((item) => item.dataset['state'])).toEqual([
      'active',
      'revoked',
      'expired',
      'pending',
    ]);
    expect(screen.getByText('„Für Ben“')).toBeTruthy();
    expect(screen.getAllByRole('button', { name: 'Widerrufen' })).toHaveLength(2);

    fireEvent.click(screen.getAllByRole('button', { name: 'Widerrufen' })[0]);
    await fixture.whenStable();
    expect(confirm).toHaveBeenCalledWith(expect.objectContaining({ title: 'Link widerrufen?' }));
    await vi.waitFor(() => expect(shares.revoke).toHaveBeenCalledWith('a'));
    expect(toast).toHaveBeenCalledWith('Link widerrufen.');
  });
});
