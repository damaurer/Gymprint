import { signal } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { fireEvent, render, screen } from '@testing-library/angular';

import { PushDevice, PushService, PushStatus } from '../../core/notifications/push.service';
import { BlockedGuide } from '../../core/notifications/push';
import { expectNoA11yViolations } from '../../../testing/a11y';
import { provideTestTranslations } from '../../../testing/translations';
import { ToastService } from '../../shared/ui/toast/toast.service';
import { PushSettings } from './push';

describe('PushSettings', () => {
  const devices: PushDevice[] = [
    {
      id: 's1',
      deviceLabel: 'Pixel 8 · Chrome',
      platform: 'android',
      createdAt: '2026-11-01T10:00:00Z',
      lastSuccessAt: '2026-11-20T10:00:00Z',
      current: true,
    },
    {
      id: 's2',
      deviceLabel: 'Linux · Firefox',
      platform: 'linux',
      createdAt: '2026-11-02T10:00:00Z',
      lastSuccessAt: null,
      current: false,
    },
  ];

  async function setup(status: PushStatus, guide: BlockedGuide = 'chromeAndroid') {
    const push = {
      status: signal(status),
      guide,
      refresh: vi.fn(() => Promise.resolve()),
      devices: vi.fn(() => Promise.resolve(devices)),
      enable: vi.fn(() => Promise.resolve('on' as PushStatus)),
      disable: vi.fn(() => Promise.resolve()),
      remove: vi.fn(() => Promise.resolve()),
      sendTest: vi.fn(() => Promise.resolve(2)),
    };
    const view = await render(PushSettings, {
      providers: [provideTestTranslations(), { provide: PushService, useValue: push }],
    });
    return { push, view };
  }

  it('explains before asking and lists every device with this one marked', async () => {
    const { push, view } = await setup('off');

    expect(screen.getByText(/auch bei geschlossener App erinnern/)).toBeTruthy();
    expect(await screen.findByText('Pixel 8 · Chrome')).toBeTruthy();
    expect(screen.getByTestId('push-devices').textContent).toContain('Dieses Gerät');
    expect(screen.getByText('Noch nichts zugestellt')).toBeTruthy();
    await expectNoA11yViolations(view.container);

    fireEvent.click(screen.getByRole('button', { name: /Benachrichtigungen aktivieren/ }));
    await vi.waitFor(() => expect(push.enable).toHaveBeenCalled());

    fireEvent.click(screen.getByRole('button', { name: 'Linux · Firefox entfernen' }));
    await vi.waitFor(() => expect(push.remove).toHaveBeenCalledWith('s2'));
  });

  it('sends a test when notifications are on', async () => {
    const { push } = await setup('on');
    const toast = vi.spyOn(TestBed.inject(ToastService), 'show');
    fireEvent.click(await screen.findByRole('button', { name: 'Test senden' }));
    await vi.waitFor(() =>
      expect(toast).toHaveBeenCalledWith('Testbenachrichtigung an 2 Gerät(e) gesendet.'),
    );
    expect(push.sendTest).toHaveBeenCalled();
  });

  it('shows the steps to allow notifications when they are blocked', async () => {
    const { view } = await setup('blocked', 'iosApp');
    const steps = await screen.findByTestId('push-blocked-steps');
    expect(steps.textContent).toContain('„Mitteilungen“');
    expect(steps.querySelectorAll('li')).toHaveLength(3);
    await expectNoA11yViolations(view.container);
  });

  it('points to the installation on iOS outside the installed app', async () => {
    await setup('ios-install');
    expect(screen.getByText(/nur in der installierten App/)).toBeTruthy();
  });
});
