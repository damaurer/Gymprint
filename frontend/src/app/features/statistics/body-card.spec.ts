import { signal } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { render, screen } from '@testing-library/angular';

import type { BodyMeasurement } from '../../core/profile/profile';
import { ProfileService } from '../../core/profile/profile.service';
import { expectNoA11yViolations } from '../../../testing/a11y';
import { provideTestTranslations } from '../../../testing/translations';
import { StatisticsBodyCard } from './body-card';

const RANGE = { from: '2026-11-02', to: '2026-11-29', weeks: 4 };

async function setup(consent: boolean, measurements: BodyMeasurement[]) {
  return render(StatisticsBodyCard, {
    inputs: { range: RANGE },
    providers: [
      provideTestTranslations(),
      {
        provide: ProfileService,
        useValue: { healthConsent: signal(consent), measurements: signal(measurements) },
      },
    ],
  });
}

const m = (date: string, weightKg: number | null, bodyFatPct: number | null = null) => ({
  id: date,
  date,
  weightKg,
  bodyFatPct,
});

describe('StatisticsBodyCard', () => {
  afterEach(() => TestBed.resetTestingModule());

  it('shows weight and body fat of the period only with consent', async () => {
    const view = await setup(true, [
      m('2026-10-01', 84),
      m('2026-11-10', 82.5, 18),
      m('2026-11-24', 81.9),
    ]);
    expect(screen.getByTestId('card-body')).toBeTruthy();
    expect(screen.getByRole('img', { name: /2 Messungen/ })).toBeTruthy();
    await expectNoA11yViolations(view.container);
  });

  it('stays hidden without consent or without measurements in the period', async () => {
    await setup(false, [m('2026-11-10', 82.5)]);
    expect(screen.queryByTestId('card-body')).toBeNull();
    TestBed.resetTestingModule();
    await setup(true, [m('2026-10-01', 84)]);
    expect(screen.queryByTestId('card-body')).toBeNull();
  });
});
