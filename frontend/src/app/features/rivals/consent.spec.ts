import { signal } from '@angular/core';
import { Router, provideRouter } from '@angular/router';
import { fireEvent, render, screen } from '@testing-library/angular';

import { AccountService } from '../../core/auth/account.service';
import { PushService, PushStatus } from '../../core/notifications/push.service';
import { ConnectivityService } from '../../core/offline/connectivity.service';
import type { RivalStatus } from '../../core/rivals/rival';
import { RivalService } from '../../core/rivals/rival.service';
import { InstallService } from '../../core/pwa/install.service';
import { expectNoA11yViolations } from '../../../testing/a11y';
import { provideTestTranslations } from '../../../testing/translations';
import { RivalConsent } from './consent';

describe('RivalConsent', () => {
  async function setup(
    options: {
      status?: RivalStatus;
      push?: PushStatus;
      next?: string;
      offline?: boolean;
      shareValues?: boolean;
    } = {},
  ) {
    const rivals = {
      status: signal<RivalStatus>(options.status ?? 'none'),
      profile: signal(
        options.shareValues === undefined ? null : { shareValues: options.shareValues },
      ),
      preview: vi.fn(() =>
        Promise.resolve({
          name: 'Alex Muster',
          sender: 'Sam',
          reaction: 'Heute bist du die Stärkere!',
          form: 'Form: weiblich, aus deinem Fitnessprofil',
        }),
      ),
      consent: vi.fn(() => Promise.resolve()),
    };
    const pushStatus = signal<PushStatus>(options.push ?? 'off');
    const push = {
      status: pushStatus,
      enable: vi.fn(() => {
        pushStatus.set('on');
        return Promise.resolve('on' as PushStatus);
      }),
    };
    const view = await render(RivalConsent, {
      inputs: options.next ? { next: options.next } : {},
      providers: [
        provideTestTranslations(),
        provideRouter([]),
        { provide: RivalService, useValue: rivals },
        { provide: PushService, useValue: push },
        { provide: AccountService, useValue: { account: signal({ id: 'p1', name: 'Alex' }) } },
        {
          provide: ConnectivityService,
          useValue: { offline: signal(options.offline ?? false), online: signal(!options.offline) },
        },
        { provide: InstallService, useValue: { mode: signal('ios') } },
      ],
    });
    const router = view.fixture.debugElement.injector.get(Router);
    const navigate = vi.spyOn(router, 'navigateByUrl').mockResolvedValue(true);
    return { rivals, push, view, navigate };
  }

  it('shows what is shared and what never is before anything changes', async () => {
    const { rivals, view } = await setup();
    expect(screen.getByText('Kontrahenten-Modus · Schritt 1 von 3')).toBeTruthy();
    expect(screen.getByRole('heading', { name: 'Das erfahren deine Kontrahenten' })).toBeTruthy();
    expect(screen.getByText('Wann du dein Training beendest')).toBeTruthy();
    expect(screen.getByText('Deine Gespräche mit dem KI-Trainer')).toBeTruthy();
    expect(rivals.consent).not.toHaveBeenCalled();
    await expectNoA11yViolations(view.container);
  });

  it('previews the start with the real name and the own reaction form', async () => {
    const { rivals, view } = await setup();
    fireEvent.click(screen.getByRole('button', { name: 'Weiter' }));
    expect(await screen.findByText('Alex Muster')).toBeTruthy();
    expect(screen.getByText(/hat ein Training gestartet: Tag B Pull · 6 Übungen/)).toBeTruthy();
    const share = screen.getByRole('switch', { name: /Wert bei Bestleistungen mitteilen/ });
    expect((share as HTMLInputElement).checked).toBe(true);
    await expectNoA11yViolations(view.container);

    fireEvent.click(share);
    fireEvent.click(screen.getByRole('button', { name: 'Weiter' }));
    expect(screen.getByText('Heute bist du die Stärkere!')).toBeTruthy();
    expect(screen.getByText(/Form: weiblich, aus deinem Fitnessprofil/)).toBeTruthy();
    expect(screen.getByRole('link', { name: 'im Fitnessprofil ändern' })).toBeTruthy();
    await expectNoA11yViolations(view.container);

    fireEvent.click(screen.getByRole('button', { name: 'Zustimmen und einschalten' }));
    await vi.waitFor(() => expect(rivals.consent).toHaveBeenCalledWith(false));
  });

  it('asks for notifications after agreeing and continues to connecting', async () => {
    const { push, navigate } = await setup({ next: 'connect' });
    fireEvent.click(screen.getByRole('button', { name: 'Weiter' }));
    fireEvent.click(screen.getByRole('button', { name: 'Weiter' }));
    fireEvent.click(screen.getByRole('button', { name: 'Zustimmen und einschalten' }));
    await vi.waitFor(() => expect(navigate).toHaveBeenCalledWith('/rivals/connect'));
    expect(push.enable).toHaveBeenCalled();
  });

  it('shows the home screen hint on an iPhone without installation', async () => {
    const { push, navigate } = await setup({ push: 'ios-install' });
    fireEvent.click(screen.getByRole('button', { name: 'Weiter' }));
    fireEvent.click(screen.getByRole('button', { name: 'Weiter' }));
    fireEvent.click(screen.getByRole('button', { name: 'Zustimmen und einschalten' }));
    expect(
      await screen.findByRole('heading', { name: 'Der Kontrahenten-Modus ist an.' }),
    ).toBeTruthy();
    expect(push.enable).not.toHaveBeenCalled();
    expect(navigate).not.toHaveBeenCalled();
    fireEvent.click(screen.getByRole('button', { name: 'Weiter' }));
    expect(navigate).toHaveBeenCalledWith('/settings/rivals');
  });

  it('explains a new consent version and refuses while excluded', async () => {
    await setup({ status: 'outdated' });
    expect(screen.getByText(/Die Einwilligung hat sich geändert/)).toBeTruthy();
  });

  it('cannot be agreed to offline', async () => {
    await setup({ offline: true });
    fireEvent.click(screen.getByRole('button', { name: 'Weiter' }));
    fireEvent.click(screen.getByRole('button', { name: 'Weiter' }));
    expect(
      (screen.getByRole('button', { name: /Zustimmen und einschalten/ }) as HTMLButtonElement)
        .disabled,
    ).toBe(true);
  });

  it('offers nothing when excluded', async () => {
    await setup({ status: 'excluded' });
    expect(screen.getByText(/ausgeschlossen/)).toBeTruthy();
    expect(screen.queryByRole('button', { name: 'Weiter' })).toBeNull();
  });

  it('keeps the previous choice for sharing values when consenting again', async () => {
    const { rivals } = await setup({ status: 'outdated', shareValues: false });
    fireEvent.click(screen.getByRole('button', { name: 'Weiter' }));
    fireEvent.click(screen.getByRole('button', { name: 'Weiter' }));
    fireEvent.click(screen.getByRole('button', { name: 'Zustimmen und einschalten' }));
    await vi.waitFor(() => expect(rivals.consent).toHaveBeenCalledWith(false));
  });
});
