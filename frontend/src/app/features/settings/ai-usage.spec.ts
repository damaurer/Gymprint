import { render, screen } from '@testing-library/angular';

import { BillingService } from '../../core/billing/billing.service';
import type { AiUsageOverview } from '../../core/coach/ai-usage';
import { AiUsageService } from '../../core/coach/ai-usage.service';
import { expectNoA11yViolations } from '../../../testing/a11y';
import { provideTestTranslations } from '../../../testing/translations';
import { AiUsageSettings } from './ai-usage';

const OVERVIEW: AiUsageOverview = {
  currency: 'USD',
  month: '2026-12',
  months: [
    {
      month: '2026-11',
      costMicros: 1_500_000,
      calls: 40,
      unpricedCalls: 0,
      tokens: { input: 1, cacheWrite: 0, cacheRead: 0, output: 1 },
    },
    {
      month: '2026-12',
      costMicros: 2_720_000,
      calls: 12,
      unpricedCalls: 2,
      tokens: { input: 1, cacheWrite: 0, cacheRead: 0, output: 1 },
    },
  ],
  kinds: [
    { kind: 'chat', costMicros: 720_000, calls: 10, unpricedCalls: 2 },
    { kind: 'plan', costMicros: 2_000_000, calls: 2, unpricedCalls: 0 },
    { kind: 'voice', costMicros: 0, calls: 0, unpricedCalls: 0 },
  ],
  today: { runs: 3, quota: 30 },
  generatedAt: '2026-12-03T10:00:00Z',
};

async function show(state: Awaited<ReturnType<AiUsageService['load']>>) {
  return render(AiUsageSettings, {
    providers: [
      provideTestTranslations(),
      { provide: AiUsageService, useValue: { load: () => Promise.resolve(state) } },
      { provide: BillingService, useValue: { status: () => Promise.reject(new Error('off')) } },
    ],
  });
}

describe('AiUsageSettings', () => {
  it('shows the month, the breakdown and six months (#254)', async () => {
    const { container } = await show({ overview: OVERVIEW, stale: false });

    expect(
      await screen.findByRole('heading', { name: /Laufender Monat · Dezember 2026/ }),
    ).toBeTruthy();
    expect(screen.getByTestId('ai-usage-total').textContent).toContain('2,72');
    expect(screen.getByText(/2 Aufrufe ohne hinterlegten Preis/)).toBeTruthy();
    expect(screen.getByText('Heute 3 von 30 Anfragen an den Trainer')).toBeTruthy();
    const kinds = screen.getByTestId('ai-usage-kinds');
    // Teuerste zuerst, Arten ohne Aufrufe nicht
    expect(kinds.textContent?.indexOf('Pläne und Programme')).toBeLessThan(
      kinds.textContent?.indexOf('Chat') ?? 0,
    );
    expect(kinds.textContent).not.toContain('Sprachbefehle');
    expect(screen.getByText('74 %')).toBeTruthy();
    const months = screen.getByTestId('ai-usage-months');
    expect(months.textContent?.indexOf('Dezember 2026')).toBeLessThan(
      months.textContent?.indexOf('November 2026') ?? 0,
    );
    expect(screen.queryByTestId('ai-usage-stale')).toBeNull();
    await expectNoA11yViolations(container);
  });

  it('marks the last loaded state when offline', async () => {
    await show({ overview: OVERVIEW, stale: true });

    expect(await screen.findByTestId('ai-usage-stale')).toBeTruthy();
  });

  it('says so when nothing could be loaded', async () => {
    const { container } = await show(null);

    expect(await screen.findByText('Verbrauch nicht verfügbar')).toBeTruthy();
    await expectNoA11yViolations(container);
  });
});
