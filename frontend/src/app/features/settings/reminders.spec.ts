import { signal } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { fireEvent, render, screen } from '@testing-library/angular';

import { AccountService } from '../../core/auth/account.service';
import { PushService, PushStatus } from '../../core/notifications/push.service';
import { LocalStore } from '../../core/offline/local-store.service';
import { SettingsService, UserSettings } from '../../core/settings/settings.service';
import { expectNoA11yViolations } from '../../../testing/a11y';
import { provideTestTranslations } from '../../../testing/translations';
import { ToastService } from '../../shared/ui/toast/toast.service';
import { ReminderSettings } from './reminders';

describe('ReminderSettings', () => {
  beforeEach(() => {
    // Wenige Zonen statt aller rund 400 hält axe schnell
    vi.spyOn(Intl, 'supportedValuesOf').mockReturnValue([
      'America/New_York',
      'Asia/Tokyo',
      'Europe/Berlin',
    ]);
  });

  afterEach(() => vi.restoreAllMocks());

  async function setup(options: { enabled?: boolean; status?: PushStatus; devices?: number } = {}) {
    const reminderEnabled = signal(options.enabled ?? false);
    const reminderDays = signal(0b0010101);
    const settings = {
      reminderEnabled,
      reminderTime: signal('18:00'),
      reminderDays,
      notifyPlanProposal: signal(true),
      notifyProposalExpiring: signal(true),
      notifyCoachAnswer: signal(true),
      update: vi.fn((patch: Partial<UserSettings>) => {
        if (patch.reminderEnabled !== undefined) reminderEnabled.set(!!patch.reminderEnabled);
        if (patch.reminderDays != null) reminderDays.set(patch.reminderDays);
        return Promise.resolve();
      }),
    };
    const status = signal<PushStatus>(options.status ?? 'off');
    const push = {
      status,
      devices: vi.fn(() =>
        Promise.resolve(
          Array.from({ length: options.devices ?? 1 }, (_, index) => ({ id: `s${index}` })),
        ),
      ),
      enable: vi.fn(() => {
        status.set('on');
        return Promise.resolve('on' as PushStatus);
      }),
      sendTest: vi.fn(() => Promise.resolve(1)),
    };
    const account = {
      account: signal({ id: 'p1', timeZone: 'Europe/Berlin' }),
      changeTimeZone: vi.fn(() => Promise.resolve({})),
    };
    const view = await render(ReminderSettings, {
      providers: [
        provideTestTranslations(),
        provideRouter([]),
        { provide: SettingsService, useValue: settings },
        { provide: PushService, useValue: push },
        { provide: AccountService, useValue: account },
        { provide: LocalStore, useValue: { pendingChanges: signal(0) } },
      ],
    });
    return { settings, push, account, view };
  }

  it('asks for permission the first time reminders are switched on', async () => {
    const { settings, push, view } = await setup();

    fireEvent.click(screen.getByRole('switch', { name: /An Trainingstage erinnern/ }));
    await vi.waitFor(() => expect(push.enable).toHaveBeenCalled());
    expect(settings.update).toHaveBeenCalledWith({ reminderEnabled: true });
    expect(await screen.findByRole('group', { name: 'Wochentage' })).toBeTruthy();
    expect(screen.getByRole('button', { name: 'Test senden' })).toBeTruthy();
    await expectNoA11yViolations(view.container);
  });

  it('stores weekdays as a bit mask and the time as local time', async () => {
    const { settings } = await setup({ enabled: true, status: 'on' });
    const monday = screen.getByRole('button', { name: 'Montag' });
    expect(monday.getAttribute('aria-pressed')).toBe('true');
    fireEvent.click(screen.getByRole('button', { name: 'Dienstag' }));
    expect(settings.update).toHaveBeenCalledWith({ reminderDays: 0b0010111 });

    const time = screen.getByLabelText('Uhrzeit') as HTMLInputElement;
    expect(time.value).toBe('18:00');
    fireEvent.change(time, { target: { value: '07:30' } });
    expect(settings.update).toHaveBeenCalledWith({ reminderTime: '07:30' });
    fireEvent.change(time, { target: { value: '' } });
    expect(settings.update).toHaveBeenCalledTimes(2);
  });

  it('changes the time zone by hand', async () => {
    const { account } = await setup({ enabled: true, status: 'on' });
    const zone = screen.getByLabelText('Zeitzone') as HTMLSelectElement;
    expect(zone.value).toBe('Europe/Berlin');
    fireEvent.change(zone, { target: { value: 'America/New_York' } });
    await vi.waitFor(() => expect(account.changeTimeZone).toHaveBeenCalledWith('America/New_York'));
  });

  it('shows the stored time zone again when changing it fails', async () => {
    const { account } = await setup({ enabled: true, status: 'on' });
    account.changeTimeZone.mockReturnValueOnce(Promise.reject(new Error('offline')));
    const zone = screen.getByLabelText('Zeitzone') as HTMLSelectElement;
    fireEvent.change(zone, { target: { value: 'Asia/Tokyo' } });
    await vi.waitFor(() => expect(zone.value).toBe('Europe/Berlin'));
  });

  it('warns when no device can receive reminders', async () => {
    await setup({ enabled: true, status: 'off', devices: 0 });
    expect((await screen.findByTestId('reminders-warning')).textContent).toContain(
      'Auf keinem Gerät',
    );
  });

  it('switches every other occasion on its own', async () => {
    const { settings } = await setup();
    fireEvent.click(screen.getByRole('switch', { name: /KI-Antwort fertig/ }));
    expect(settings.update).toHaveBeenCalledWith({ notifyCoachAnswer: false });
    fireEvent.click(screen.getByRole('switch', { name: /Vorschlag läuft bald ab/ }));
    expect(settings.update).toHaveBeenCalledWith({ notifyProposalExpiring: false });
  });

  it('sends a test notification', async () => {
    const { push } = await setup({ enabled: true, status: 'on' });
    const toast = vi.spyOn(TestBed.inject(ToastService), 'show');
    fireEvent.click(screen.getByRole('button', { name: 'Test senden' }));
    await vi.waitFor(() => expect(toast).toHaveBeenCalled());
    expect(push.sendTest).toHaveBeenCalled();
  });
});
