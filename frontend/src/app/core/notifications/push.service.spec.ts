import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { signal } from '@angular/core';
import { TestBed } from '@angular/core/testing';

import { AccountService } from '../auth/account.service';
import { LocaleService } from '../i18n/locale.service';
import { RestNotificationService } from '../workout/rest-notification.service';
import { fromBase64Url } from './push';
import { PUSH_WINDOW, PushService } from './push.service';

const KEY =
  'BP4z9KsN6nGRTbVYI_c7VJSPQTBtkgcy27mlmlMoZIIgDll6e3vCYLocInmYWAmS6TlzAC8wEqKK6PBru3jl7A8';
const OTHER_KEY =
  'BCVxsr7N_eNgVRqvHtD0zTZsEc6-VV-JvLexhqUzORcxaOzi6-AYWXvTBHm4bjyPjs7Vd8pZGH6SRpkNtoIAiw4';

class FakeSubscription {
  unsubscribed = false;
  constructor(
    readonly endpoint: string,
    readonly key: string,
  ) {}
  get options() {
    return { applicationServerKey: fromBase64Url(this.key).buffer };
  }
  toJSON() {
    return { endpoint: this.endpoint, keys: { p256dh: 'p-' + this.endpoint, auth: 'a' } };
  }
  unsubscribe = vi.fn(() => {
    this.unsubscribed = true;
    manager.current = null;
    return Promise.resolve(true);
  });
}

const manager = {
  current: null as FakeSubscription | null,
  count: 0,
  getSubscription: vi.fn(() => Promise.resolve(manager.current)),
  subscribe: vi.fn((options: { applicationServerKey: Uint8Array }) => {
    const key = btoa(String.fromCharCode(...options.applicationServerKey))
      .replace(/\+/g, '-')
      .replace(/\//g, '_')
      .replace(/=+$/, '');
    manager.current = new FakeSubscription('https://fcm.googleapis.com/x' + ++manager.count, key);
    return Promise.resolve(manager.current);
  }),
};

function fakeWindow(): Window {
  const storage = new Map<string, string>();
  return {
    navigator: {
      userAgent: 'Mozilla/5.0 (Linux; Android 14; Pixel 8) Chrome/131.0 Mobile',
      maxTouchPoints: 5,
      serviceWorker: {
        getRegistration: () => Promise.resolve({ pushManager: manager }),
      },
    },
    PushManager: class {},
    Notification: class {},
    localStorage: {
      getItem: (key: string) => storage.get(key) ?? null,
      setItem: (key: string, value: string) => storage.set(key, value),
      removeItem: (key: string) => storage.delete(key),
    },
  } as unknown as Window;
}

describe('PushService', () => {
  let http: HttpTestingController;
  let view: Window;
  const permission = signal<NotificationPermission | 'unsupported'>('default');
  const request = vi.fn(() => {
    permission.set('granted');
    return Promise.resolve();
  });

  function setUp(account = 'p1'): PushService {
    TestBed.configureTestingModule({
      providers: [
        provideHttpClient(),
        provideHttpClientTesting(),
        { provide: PUSH_WINDOW, useValue: view },
        { provide: RestNotificationService, useValue: { permission, request } },
        { provide: LocaleService, useValue: { language: signal('de') } },
        {
          provide: AccountService,
          useValue: {
            account: signal({ id: account }),
            ensureLoaded: () => Promise.resolve({ id: account }),
          },
        },
      ],
    });
    http = TestBed.inject(HttpTestingController);
    return TestBed.inject(PushService);
  }

  async function respond(url: string, body: object, status = 200): Promise<void> {
    await vi.waitFor(() => {
      // match nimmt die Anfragen aus der Liste der offenen; deshalb gleich beantworten
      const requests = http.match(url);
      for (const request of requests)
        request.flush(body, { status, statusText: status === 200 ? 'OK' : 'Error' });
      expect(requests.length).toBeGreaterThan(0);
    });
  }

  async function take(url: string) {
    let found: ReturnType<HttpTestingController['match']> = [];
    await vi.waitFor(() => {
      found = [...found, ...http.match(url)];
      expect(found.length).toBe(1);
    });
    return found[0];
  }

  beforeEach(() => {
    view = fakeWindow();
    manager.current = null;
    manager.count = 0;
    manager.subscribe.mockClear();
    permission.set('default');
  });

  afterEach(() => {
    try {
      http.verify();
    } finally {
      TestBed.resetTestingModule();
    }
  });

  it('does not ask on its own and subscribes once the permission is granted', async () => {
    const service = setUp();
    const first = service.refresh();
    await respond('/api/push/vapid-public-key', { publicKey: KEY });
    await first;
    expect(manager.subscribe).not.toHaveBeenCalled();
    expect(service.status()).toBe('off');

    const status = service.enable();
    let posted: ReturnType<HttpTestingController['match']> = [];
    await vi.waitFor(() => {
      for (const key of http.match('/api/push/vapid-public-key')) key.flush({ publicKey: KEY });
      posted = [...posted, ...http.match('/api/push/subscriptions')];
      expect(posted.length).toBe(1);
    });
    const registration = posted[0];
    expect(registration.request.body).toMatchObject({
      endpoint: 'https://fcm.googleapis.com/x1',
      keys: { p256dh: 'p-https://fcm.googleapis.com/x1', auth: 'a' },
      deviceLabel: 'Android · Chrome',
      platform: 'android',
    });
    expect(registration.request.body.id).toBeUndefined();
    registration.flush({ id: 's1' });
    await expect(status).resolves.toBe('on');
    expect(request).toHaveBeenCalled();
  });

  it('renews with its id on every start and stays off when removed elsewhere', async () => {
    permission.set('granted');
    view.localStorage.setItem(
      'gp.push',
      JSON.stringify({ account: 'p1', id: 's1', key: KEY, optOut: false }),
    );
    manager.current = new FakeSubscription('https://fcm.googleapis.com/old', KEY);
    const service = setUp();

    const first = service.refresh();
    await respond('/api/push/vapid-public-key', { publicKey: KEY });
    const renewal = await take('/api/push/subscriptions');
    expect(renewal.request.body).toMatchObject({
      id: 's1',
      endpoint: 'https://fcm.googleapis.com/old',
    });
    renewal.flush(null, { status: 404, statusText: 'Not Found' });
    await first;
    expect(manager.current).toBeNull();
    expect(service.status()).toBe('off');

    const again = service.refresh();
    await respond('/api/push/vapid-public-key', { publicKey: KEY });
    await again;
    expect(manager.subscribe).not.toHaveBeenCalled();
  });

  it('subscribes again after a change of the VAPID key', async () => {
    permission.set('granted');
    view.localStorage.setItem(
      'gp.push',
      JSON.stringify({ account: 'p1', id: 's1', key: KEY, optOut: false }),
    );
    const old = new FakeSubscription('https://fcm.googleapis.com/old', KEY);
    manager.current = old;
    const service = setUp();

    const done = service.refresh();
    await respond('/api/push/vapid-public-key', { publicKey: OTHER_KEY });
    await respond('/api/push/subscriptions', { id: 's1' });
    await done;
    expect(old.unsubscribed).toBe(true);
    expect(manager.current?.key).toBe(OTHER_KEY);
  });

  it('drops the subscription of another account on this browser', async () => {
    permission.set('granted');
    view.localStorage.setItem(
      'gp.push',
      JSON.stringify({ account: 'p0', id: 's0', key: KEY, optOut: true }),
    );
    const previous = new FakeSubscription('https://fcm.googleapis.com/p0', KEY);
    manager.current = previous;
    const service = setUp('p1');

    const done = service.refresh();
    await respond('/api/push/vapid-public-key', { publicKey: KEY });
    const registration = await take('/api/push/subscriptions');
    expect(registration.request.body.id).toBeUndefined();
    expect(registration.request.body.endpoint).not.toBe(previous.endpoint);
    registration.flush({ id: 's1' });
    await done;
    expect(previous.unsubscribed).toBe(true);
    expect(service.subscriptionId()).toBe('s1');
  });

  it('removes this device before signing out and marks it in the list', async () => {
    permission.set('granted');
    view.localStorage.setItem(
      'gp.push',
      JSON.stringify({ account: 'p1', id: 's1', key: KEY, optOut: false }),
    );
    manager.current = new FakeSubscription('https://fcm.googleapis.com/me', KEY);
    const service = setUp();

    const devices = service.devices();
    http.expectOne('/api/push/subscriptions').flush([
      {
        id: 's1',
        deviceLabel: 'Pixel 8 · Chrome',
        platform: 'android',
        createdAt: 'x',
        lastSuccessAt: null,
      },
      { id: 's2', deviceLabel: 'Firefox', platform: 'linux', createdAt: 'x', lastSuccessAt: null },
    ]);
    expect((await devices).map((device) => device.current)).toEqual([true, false]);

    const signOut = service.beforeSignOut();
    const removal = await take('/api/push/subscriptions/s1');
    expect(removal.request.method).toBe('DELETE');
    removal.flush(null, { status: 204, statusText: 'No Content' });
    await signOut;
    expect(manager.current).toBeNull();
    expect(view.localStorage.getItem('gp.push')).toBeNull();
  });

  it('keeps a device that was switched off switched off for the next sign-in', async () => {
    view.localStorage.setItem(
      'gp.push',
      JSON.stringify({ account: 'p1', id: null, key: null, optOut: true }),
    );
    const service = setUp();

    await service.beforeSignOut();
    expect(JSON.parse(view.localStorage.getItem('gp.push') ?? 'null')).toEqual({
      account: 'p1',
      id: null,
      key: null,
      optOut: true,
    });
  });

  it('reports a server without VAPID key as unavailable', async () => {
    permission.set('granted');
    const service = setUp();
    const done = service.refresh();
    await respond('/api/push/vapid-public-key', { errorKey: 'error.push.unavailable' }, 503);
    await done;
    expect(service.status()).toBe('unavailable');
  });
});
