import { ActivatedRoute, convertToParamMap } from '@angular/router';
import { fireEvent, render, screen, waitFor } from '@testing-library/angular';

import type { BillingStatus } from '../../core/billing/billing';
import { BillingService, OPEN_STRIPE } from '../../core/billing/billing.service';
import { expectNoA11yViolations } from '../../../testing/a11y';
import { provideTestTranslations } from '../../../testing/translations';
import { BillingSettings } from './billing-settings';

const BASE: BillingStatus = {
  enabled: true,
  passThrough: true,
  status: 'none',
  termsVersion: 3,
  termsAccepted: false,
  lastPaidAt: null,
  lastPaidCents: null,
  openCents: 0,
  minimumCents: 500,
  currency: 'EUR',
};

async function show(status: BillingStatus, query: Record<string, string> = {}) {
  const billing = {
    status: vi.fn(() => Promise.resolve(status)),
    checkoutUrl: vi.fn(() => Promise.resolve('https://checkout.stripe.com/c/pay/cs_1')),
    portalUrl: vi.fn(() => Promise.resolve('https://billing.stripe.com/p/session/1')),
  };
  const assign = vi.fn();
  const view = await render(BillingSettings, {
    providers: [
      provideTestTranslations(),
      { provide: BillingService, useValue: billing },
      { provide: OPEN_STRIPE, useValue: assign },
      {
        provide: ActivatedRoute,
        useValue: { snapshot: { queryParamMap: convertToParamMap(query) } },
      },
    ],
  });
  return { ...view, billing, assign };
}

describe('BillingSettings (#255)', () => {
  it('asks to confirm the terms before opening Stripe Checkout', async () => {
    const { container, billing, assign } = await show(BASE);

    expect(await screen.findByRole('heading', { name: 'Abrechnung' })).toBeTruthy();
    expect(screen.getByText(/unter 5,00\s€/)).toBeTruthy();
    const setup = screen.getByRole('button', { name: 'Zahlungsmittel hinterlegen' });
    fireEvent.click(setup);
    expect(screen.getByRole('alert').textContent).toContain('Kostenumlage');
    expect(billing.checkoutUrl).not.toHaveBeenCalled();

    fireEvent.click(screen.getByRole('checkbox'));
    fireEvent.click(setup);
    expect(billing.checkoutUrl).toHaveBeenCalledWith(3);
    await waitFor(() => expect(assign).toHaveBeenCalled());
    expect(assign).toHaveBeenCalledWith('https://checkout.stripe.com/c/pay/cs_1');
    await expectNoA11yViolations(container);
  });

  it('shows the last payment and opens the portal', async () => {
    const { billing, assign } = await show({
      ...BASE,
      status: 'active',
      lastPaidAt: '2026-12-01T08:00:00Z',
      lastPaidCents: 734,
    });

    expect(await screen.findByText(/Zuletzt bezahlt: 7,34\s€/)).toBeTruthy();
    fireEvent.click(screen.getByRole('button', { name: 'Zahlungen verwalten' }));
    expect(billing.portalUrl).toHaveBeenCalled();
    await waitFor(() => expect(assign).toHaveBeenCalled());
    expect(assign).toHaveBeenCalledWith('https://billing.stripe.com/p/session/1');
  });

  it('warns about an unpaid invoice', async () => {
    const { container } = await show({ ...BASE, status: 'overdue', openCents: 1250 });

    expect((await screen.findByTestId('billing-overdue')).textContent).toMatch(/12,50\s€/);
    expect(screen.getByRole('alert')).toBeTruthy();
    await expectNoA11yViolations(container);
  });

  it('says when the operator covers the costs', async () => {
    await show({ ...BASE, passThrough: false });

    expect(await screen.findByTestId('billing-operator')).toBeTruthy();
    expect(screen.queryByRole('button')).toBeNull();
  });

  it('shows nothing when billing is off', async () => {
    const { billing } = await show({ ...BASE, enabled: false });

    await waitFor(() => expect(billing.status).toHaveBeenCalled());
    await Promise.resolve();
    expect(screen.queryByTestId('billing')).toBeNull();
  });

  it('reports a pending confirmation after returning from Checkout', async () => {
    await show(BASE, { billing: 'done' });

    expect(await screen.findByText(/Stripe bestätigt dein Zahlungsmittel/)).toBeTruthy();
  });
});
