import { HttpErrorResponse } from '@angular/common/http';
import { TestBed } from '@angular/core/testing';
import { Router, provideRouter } from '@angular/router';
import { fireEvent, render, screen } from '@testing-library/angular';

import { AccountService } from '../../core/auth/account.service';
import type { HomegymPreview } from '../../core/gyms/homegym';
import { HomegymShareService } from '../../core/gyms/homegym.service';
import { expectNoA11yViolations } from '../../../testing/a11y';
import { provideTestTranslations } from '../../../testing/translations';
import { SharedGymPage } from './shared-gym-page';

const TOKEN = 'abcdefghijklmnopqrstuv';

const PREVIEW: HomegymPreview = {
  gymId: 'h1',
  name: 'Kellergym',
  permission: 'view',
  access: null,
  equipment: {
    gymId: 'h1',
    areas: [
      {
        area: 'Keller',
        items: [{ id: 'e1', name: 'Kurzhanteln', quantity: 2 } as never],
      },
    ],
  },
};

async function setup(options: { account?: unknown; preview?: () => Promise<HomegymPreview> }) {
  const account = {
    ensureLoaded: vi
      .fn()
      .mockImplementation(() =>
        'account' in options ? Promise.resolve(options.account) : Promise.resolve({ id: 'p2' }),
      ),
    login: vi.fn(),
  };
  const homegyms = {
    preview: vi.fn().mockImplementation(options.preview ?? (() => Promise.resolve(PREVIEW))),
    join: vi.fn().mockResolvedValue({ gymId: 'h1', access: 'view' }),
  };
  const result = await render(SharedGymPage, {
    inputs: { token: TOKEN },
    providers: [
      provideTestTranslations(),
      provideRouter([{ path: '**', children: [] }]),
      { provide: AccountService, useValue: account },
      { provide: HomegymShareService, useValue: homegyms },
    ],
  });
  const navigate = vi.spyOn(TestBed.inject(Router), 'navigate').mockResolvedValue(true);
  return { ...result, account, homegyms, navigate };
}

describe('SharedGymPage (#89)', () => {
  it('asks to sign in first and returns to the same link', async () => {
    const { account, homegyms, container } = await setup({ account: null });
    const button = await screen.findByRole('button', { name: 'Anmelden' });
    await expectNoA11yViolations(container);
    fireEvent.click(button);
    expect(account.login).toHaveBeenCalledWith(`/share/gym/${TOKEN}`);
    expect(homegyms.preview).not.toHaveBeenCalled();
  });

  it('previews the equipment by area without naming the owner and joins', async () => {
    const { homegyms, navigate, container } = await setup({});
    expect(await screen.findByRole('heading', { level: 1, name: 'Kellergym' })).toBeTruthy();
    expect(screen.getByRole('heading', { name: 'Keller · 1' })).toBeTruthy();
    expect(screen.getByText(/Kurzhanteln/)).toBeTruthy();
    expect(screen.getByText(/„Defekt“ melden/)).toBeTruthy();
    await expectNoA11yViolations(container);
    fireEvent.click(screen.getByRole('button', { name: 'Mitnutzen' }));
    await vi.waitFor(() => expect(homegyms.join).toHaveBeenCalledWith(TOKEN));
    await vi.waitFor(() =>
      expect(navigate).toHaveBeenCalledWith(['/gyms', 'h1'], { replaceUrl: true }),
    );
  });

  it('goes straight to the gym for people already using it', async () => {
    await setup({ preview: () => Promise.resolve({ ...PREVIEW, access: 'edit' }) });
    await vi.waitFor(() => expect(TestBed.inject(Router).url).toBe('/gyms/h1'));
    expect(screen.queryByRole('button', { name: 'Mitnutzen' })).toBeNull();
  });

  it('shows the same neutral message for every invalid link', async () => {
    await setup({
      preview: () => Promise.reject(new HttpErrorResponse({ status: 404 })),
    });
    expect(await screen.findByTestId('shared-gym-unavailable')).toBeTruthy();
  });
});
