import { HttpErrorResponse } from '@angular/common/http';
import { TestBed } from '@angular/core/testing';
import { Router, provideRouter } from '@angular/router';
import { fireEvent, render, screen } from '@testing-library/angular';

import { AccountService } from '../../core/auth/account.service';
import type { SharedPlanPreview } from '../../core/plans/shared-plan';
import { SharedPlanService } from '../../core/plans/shared-plan.service';
import { ToastService } from '../../shared/ui/toast/toast.service';
import { expectNoA11yViolations } from '../../../testing/a11y';
import { provideTestTranslations } from '../../../testing/translations';
import { SharedPlanPage } from './shared-plan-page';

const TOKEN = 'abcdefghijklmnopqrstuv';

const PREVIEW: SharedPlanPreview = {
  name: 'Oberkörper',
  description: 'Zweimal pro Woche',
  tags: ['push'],
  estimatedDurationSeconds: 1800,
  note: 'Von deinem Trainingspartner',
  exercises: [
    {
      nameDe: 'Kabelzug einarmig',
      nameEn: 'Single arm cable',
      defaultTrackingType: 'reps_weight',
      own: true,
      groupType: 'superset',
      sets: [
        { reps: 10, weightKg: 20, restSeconds: 60 },
        { reps: 10, weightKg: 20, restSeconds: 60 },
      ],
    },
    {
      exerciseId: 'b1',
      nameDe: 'Bankdrücken LH',
      nameEn: 'Bench Press',
      defaultTrackingType: 'reps_weight',
      own: false,
      sets: [{ reps: 5, weightKg: 80, restSeconds: 120 }],
    },
  ],
};

async function setup(options: { account?: unknown; preview?: () => Promise<SharedPlanPreview> }) {
  const account = {
    ensureLoaded: vi
      .fn()
      .mockImplementation(() =>
        'account' in options ? Promise.resolve(options.account) : Promise.resolve({ id: 'p2' }),
      ),
    login: vi.fn(),
  };
  const shares = {
    preview: vi.fn().mockImplementation(options.preview ?? (() => Promise.resolve(PREVIEW))),
    accept: vi.fn().mockResolvedValue('copy-1'),
  };
  const result = await render(SharedPlanPage, {
    inputs: { token: TOKEN },
    providers: [
      provideTestTranslations(),
      provideRouter([]),
      { provide: AccountService, useValue: account },
      { provide: SharedPlanService, useValue: shares },
    ],
  });
  const navigate = vi.spyOn(TestBed.inject(Router), 'navigate').mockResolvedValue(true);
  const toast = vi.spyOn(TestBed.inject(ToastService), 'show');
  return { ...result, account, shares, navigate, toast };
}

describe('SharedPlanPage', () => {
  it('asks to sign in first and returns to the same link afterwards', async () => {
    const { account, shares, container } = await setup({ account: null });
    const button = await screen.findByRole('button', {
      name: 'Anmelden, um den Plan zu übernehmen',
    });
    await expectNoA11yViolations(container);
    fireEvent.click(button);
    expect(account.login).toHaveBeenCalledWith(`/share/${TOKEN}`);
    expect(shares.preview).not.toHaveBeenCalled();
  });

  it('shows the preview without the sharing person and takes over a copy', async () => {
    const { shares, navigate, toast, container } = await setup({});
    expect(await screen.findByRole('heading', { level: 1, name: 'Oberkörper' })).toBeTruthy();
    expect(shares.preview).toHaveBeenCalledWith(TOKEN);
    expect(screen.getByText('2 Übungen · ca. 30 Min')).toBeTruthy();
    expect(screen.getByText('Von deinem Trainingspartner')).toBeTruthy();
    const items = screen.getAllByTestId('shared-exercise');
    expect(items[0].textContent).toContain('Kabelzug einarmig');
    expect(items[0].textContent).toContain('eigene Übung');
    expect(items[0].textContent).toContain('Supersatz');
    expect(items[0].textContent).toContain('2 × 10');
    expect(items[1].textContent).toContain('Bankdrücken LH');
    await expectNoA11yViolations(container);

    fireEvent.click(screen.getByRole('button', { name: 'Plan übernehmen' }));
    await vi.waitFor(() => expect(navigate).toHaveBeenCalledWith(['/plans', 'copy-1']));
    expect(shares.accept).toHaveBeenCalledWith(TOKEN);
    expect(toast).toHaveBeenCalledWith('Plan übernommen.');
  });

  it('shows the same neutral message for invalid, expired and revoked links', async () => {
    await setup({
      preview: () => Promise.reject(new HttpErrorResponse({ status: 404 })),
    });
    expect(
      await screen.findByRole('heading', { name: 'Dieser Link ist nicht gültig' }),
    ).toBeTruthy();
    expect(screen.queryByRole('button', { name: 'Plan übernehmen' })).toBeNull();
  });

  it('explains that shared plans need a connection', async () => {
    await setup({ preview: () => Promise.reject(new HttpErrorResponse({ status: 0 })) });
    expect(await screen.findByRole('heading', { name: 'Keine Verbindung' })).toBeTruthy();
    expect(screen.getByRole('button', { name: 'Erneut versuchen' })).toBeTruthy();
  });
});
