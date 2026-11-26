import { TestBed } from '@angular/core/testing';

import { DeviceSettingsService } from '../settings/device-settings.service';
import {
  COMPLETE_SET_ACTION,
  REST_NOTIFICATION_TAG,
  RestNotificationService,
  type RestNotificationData,
} from './rest-notification.service';

const DATA = { kind: 'rest', workoutId: 'w1' } as unknown as RestNotificationData;

function setup(permission: NotificationPermission, maxActions = 2) {
  const showNotification = vi.fn().mockResolvedValue(undefined);
  const close = vi.fn();
  const getNotifications = vi.fn().mockResolvedValue([{ close }]);
  const requestPermission = vi.fn().mockResolvedValue('granted');
  const api = { permission, maxActions, requestPermission };
  vi.stubGlobal('Notification', api);
  Object.defineProperty(navigator, 'serviceWorker', {
    configurable: true,
    value: {
      getRegistration: vi.fn().mockResolvedValue({ showNotification, getNotifications }),
    },
  });
  localStorage.clear();
  TestBed.configureTestingModule({});
  const service = TestBed.inject(RestNotificationService);
  return { service, showNotification, close, getNotifications, requestPermission, api };
}

describe('RestNotificationService', () => {
  afterEach(() => {
    vi.unstubAllGlobals();
    delete (navigator as { serviceWorker?: unknown }).serviceWorker;
  });

  it('fragt einmal nach der Erlaubnis und merkt sich die Antwort auf diesem Gerät', async () => {
    const { service, requestPermission } = setup('default');
    expect(service.shouldAsk()).toBe(true);
    await service.request();
    expect(requestPermission).toHaveBeenCalled();
    expect(service.permission()).toBe('granted');
    expect(TestBed.inject(DeviceSettingsService).notificationsAsked()).toBe(true);
    expect(service.shouldAsk()).toBe(false);
  });

  it('„Nicht jetzt“ fragt nicht wieder', () => {
    const { service } = setup('default');
    service.decline();
    expect(service.shouldAsk()).toBe(false);
  });

  it('zeigt die Pause still mit Aktion, das Ende mit Signal', async () => {
    const { service, showNotification } = setup('granted');
    await service.showRest({
      title: 'Pause bis 18:59',
      body: 'Nächster Satz',
      alert: false,
      data: DATA,
      actionTitle: 'Satz abschließen',
    });
    expect(showNotification).toHaveBeenCalledWith(
      'Pause bis 18:59',
      expect.objectContaining({
        tag: REST_NOTIFICATION_TAG,
        silent: true,
        data: DATA,
        actions: [{ action: COMPLETE_SET_ACTION, title: 'Satz abschließen' }],
      }),
    );
    await service.showRest({ title: 'Pause vorbei', body: '', alert: true });
    expect(showNotification).toHaveBeenLastCalledWith(
      'Pause vorbei',
      expect.objectContaining({ silent: false, renotify: true, vibrate: [200, 100, 200] }),
    );
  });

  it('lässt die Aktion weg, wo Benachrichtigungen keine Aktionen können (iOS)', async () => {
    const { service, showNotification } = setup('granted', 0);
    await service.showRest({
      title: 'Pause',
      body: '',
      alert: false,
      data: DATA,
      actionTitle: 'Satz abschließen',
    });
    expect(showNotification.mock.calls[0]![1].actions).toBeUndefined();
  });

  it('zeigt ohne Erlaubnis nichts und schließt die Pausen-Benachrichtigung', async () => {
    const denied = setup('denied');
    await denied.service.showRest({ title: 'Pause', body: '', alert: false });
    expect(denied.showNotification).not.toHaveBeenCalled();
    TestBed.resetTestingModule();

    const granted = setup('granted');
    await granted.service.closeRest();
    expect(granted.getNotifications).toHaveBeenCalledWith({ tag: REST_NOTIFICATION_TAG });
    expect(granted.close).toHaveBeenCalled();
  });

  it('lässt beim Schließen nach einer Änderung im Hintergrund die Bestätigung des Service Workers stehen', async () => {
    const { service, getNotifications } = setup('granted');
    const rest = { data: DATA, close: vi.fn() };
    const confirmation = { data: { kind: 'open', url: '/workout' }, close: vi.fn() };
    getNotifications.mockResolvedValue([rest, confirmation]);
    await service.closeRest(true);
    expect(rest.close).toHaveBeenCalled();
    expect(confirmation.close).not.toHaveBeenCalled();
    await service.closeRest();
    expect(confirmation.close).toHaveBeenCalled();
  });
});
