import { type BillingStatus, billingView } from './billing';
import { stripeUrl } from './billing.service';

const BASE: BillingStatus = {
  enabled: true,
  passThrough: true,
  status: 'none',
  termsVersion: 1,
  termsAccepted: false,
  lastPaidAt: null,
  lastPaidCents: null,
  openCents: 0,
  minimumCents: 500,
  currency: 'EUR',
};

describe('billingView (#255)', () => {
  it('hides the section when billing is off or unknown', () => {
    expect(billingView(null)).toBe('hidden');
    expect(billingView({ ...BASE, enabled: false })).toBe('hidden');
  });

  it('shows the operator note when costs are not passed on', () => {
    expect(billingView({ ...BASE, passThrough: false, status: 'overdue' })).toBe('operator');
  });

  it('asks for a payment method without one or after cancellation', () => {
    expect(billingView(BASE)).toBe('setup');
    expect(billingView({ ...BASE, status: 'canceled' })).toBe('setup');
  });

  it('distinguishes active and overdue', () => {
    expect(billingView({ ...BASE, status: 'active' })).toBe('active');
    expect(billingView({ ...BASE, status: 'overdue' })).toBe('overdue');
  });
});

describe('stripeUrl', () => {
  it('only accepts https', () => {
    expect(stripeUrl('https://checkout.stripe.com/c/pay/cs_1')).toBe(
      'https://checkout.stripe.com/c/pay/cs_1',
    );
    expect(() => stripeUrl('http://checkout.stripe.com/x')).toThrow();
    expect(() => stripeUrl('javascript:alert(1)')).toThrow();
  });
});
