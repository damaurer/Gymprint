import { TestBed } from '@angular/core/testing';

import { PAGE_RELOAD, PwaUpdateService, SERVICE_WORKER_ENABLED } from './pwa-update.service';

class FakeWorker extends EventTarget {
  state = 'installing';
  readonly postMessage = vi.fn();
}

class FakeRegistration extends EventTarget {
  waiting: FakeWorker | null = null;
  installing: FakeWorker | null = null;
  active: FakeWorker | null = new FakeWorker();
  readonly update = vi.fn(async () => undefined);

  /** Simuliert eine neue Version, die installiert wird und dann wartet. */
  deliverUpdate(): FakeWorker {
    const worker = new FakeWorker();
    this.installing = worker;
    this.dispatchEvent(new Event('updatefound'));
    worker.state = 'installed';
    this.installing = null;
    this.waiting = worker;
    worker.dispatchEvent(new Event('statechange'));
    return worker;
  }
}

class FakeContainer extends EventTarget {
  controller: object | null = {};
  readonly registration = new FakeRegistration();
  readonly register = vi.fn(async () => this.registration);
}

describe('PwaUpdateService', () => {
  let container: FakeContainer;
  let reload: ReturnType<typeof vi.fn>;

  function setup(enabled = true): PwaUpdateService {
    container = new FakeContainer();
    reload = vi.fn();
    Object.defineProperty(window.navigator, 'serviceWorker', {
      value: container,
      configurable: true,
    });
    TestBed.configureTestingModule({
      providers: [
        { provide: SERVICE_WORKER_ENABLED, useValue: enabled },
        { provide: PAGE_RELOAD, useValue: reload },
      ],
    });
    return TestBed.inject(PwaUpdateService);
  }

  afterEach(() => {
    delete (window.navigator as { serviceWorker?: unknown }).serviceWorker;
  });

  it('registers /sw.js without HTTP cache and stays silent on the first install', async () => {
    const updates = setup();
    container.registration.active = null;
    await updates.start();
    expect(container.register).toHaveBeenCalledWith('/sw.js', {
      scope: '/',
      updateViaCache: 'none',
    });
    container.registration.deliverUpdate();
    expect(updates.available()).toBe(false);
  });

  it('does not register in the development server', async () => {
    const updates = setup(false);
    await updates.start();
    expect(container.register).not.toHaveBeenCalled();
  });

  it('announces a new version and activates it only after confirmation', async () => {
    const updates = setup();
    await updates.start();
    const worker = container.registration.deliverUpdate();
    expect(updates.available()).toBe(true);
    expect(worker.postMessage).not.toHaveBeenCalled();

    expect(await updates.activate()).toBe(true);
    expect(worker.postMessage).toHaveBeenCalledWith({ type: 'SKIP_WAITING' });
    container.dispatchEvent(new Event('controllerchange'));
    expect(reload).toHaveBeenCalledTimes(1);
  });

  it('saves the open queue before switching, and keeps the old version if that fails', async () => {
    const updates = setup();
    await updates.start();
    const worker = container.registration.deliverUpdate();
    const queue = ['set 1', 'set 2'];
    const saved: string[] = [];
    let failing = true;
    updates.beforeActivate(async () => {
      if (failing) throw new Error('storage busy');
      await Promise.resolve();
      saved.push(...queue);
    });

    expect(await updates.activate()).toBe(false);
    expect(worker.postMessage).not.toHaveBeenCalled();
    expect(updates.available()).toBe(true);

    failing = false;
    expect(await updates.activate()).toBe(true);
    expect(saved).toEqual(queue);
    expect(worker.postMessage).toHaveBeenCalledTimes(1);
  });

  it('does not reload when another tab activated the version, but offers the reload after the own hooks', async () => {
    const updates = setup();
    await updates.start();
    const saved: string[] = [];
    updates.beforeActivate(() => {
      saved.push('queue');
    });
    container.controller = {};
    container.dispatchEvent(new Event('controllerchange'));
    expect(reload).not.toHaveBeenCalled();
    expect(updates.available()).toBe(true);

    expect(await updates.activate()).toBe(true);
    expect(saved).toEqual(['queue']);
    expect(reload).toHaveBeenCalledTimes(1);
  });

  it('stays silent when the first install takes over the page', async () => {
    const updates = setup();
    container.controller = null;
    await updates.start();
    container.controller = {};
    container.dispatchEvent(new Event('controllerchange'));
    expect(updates.available()).toBe(false);
    expect(await updates.activate()).toBe(false);
    expect(reload).not.toHaveBeenCalled();
  });

  it('checks for updates when the app returns to the foreground and every hour', async () => {
    vi.useFakeTimers();
    try {
      const updates = setup();
      await updates.start();
      document.dispatchEvent(new Event('visibilitychange'));
      expect(container.registration.update).toHaveBeenCalledTimes(1);
      vi.advanceTimersByTime(60 * 60 * 1000);
      expect(container.registration.update).toHaveBeenCalledTimes(2);
    } finally {
      vi.useRealTimers();
    }
  });
});
