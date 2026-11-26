import { signal } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { Navigation, Router } from '@angular/router';

import { BackStackService } from './back-stack.service';

describe('BackStackService', () => {
  let service: BackStackService;
  let back: ReturnType<typeof vi.spyOn>;

  beforeEach(() => {
    service = TestBed.inject(BackStackService);
    back = vi
      .spyOn(window.history, 'back')
      .mockImplementation(() => window.dispatchEvent(new PopStateEvent('popstate')));
  });

  afterEach(() => back.mockRestore());

  it('closes only the top entry on the back gesture', () => {
    const first = vi.fn();
    const second = vi.fn();
    service.push(first);
    service.push(second);
    window.dispatchEvent(new PopStateEvent('popstate'));
    expect(second).toHaveBeenCalledTimes(1);
    expect(first).not.toHaveBeenCalled();
    expect(service.size).toBe(1);
  });

  it('removes its history entry when closed another way, without closing anything else', () => {
    const first = vi.fn();
    const second = vi.fn();
    service.push(first);
    const id = service.push(second);
    service.release(id);
    expect(back).toHaveBeenCalledTimes(1);
    expect(first).not.toHaveBeenCalled();
    expect(second).not.toHaveBeenCalled();
    expect(service.size).toBe(1);
  });

  it('can leave the history alone during a navigation', () => {
    const id = service.push(vi.fn());
    service.release(id, { restoreHistory: false });
    expect(back).not.toHaveBeenCalled();
    expect(service.size).toBe(0);
  });

  it('waits for its own history.back() before adding the next entry (sheet closes, confirm opens)', async () => {
    // Im Browser kommt popstate erst nach history.back(); ein sofortiges pushState käme davor.
    back.mockImplementation(() => {
      setTimeout(() => window.dispatchEvent(new PopStateEvent('popstate')));
    });
    const pushState = vi.spyOn(window.history, 'pushState');
    const sheet = service.push(vi.fn());
    service.release(sheet);
    const confirm = vi.fn();
    service.push(confirm);
    expect(pushState).toHaveBeenCalledTimes(1);

    await new Promise((resolve) => setTimeout(resolve));
    expect(pushState).toHaveBeenCalledTimes(2);

    window.dispatchEvent(new PopStateEvent('popstate'));
    expect(confirm).toHaveBeenCalledTimes(1);
    expect(service.size).toBe(0);
    pushState.mockRestore();
  });

  it('does not go back for an entry that never reached the history', async () => {
    back.mockImplementation(() => {
      setTimeout(() => window.dispatchEvent(new PopStateEvent('popstate')));
    });
    service.release(service.push(vi.fn()));
    service.release(service.push(vi.fn()));
    expect(back).toHaveBeenCalledTimes(1);
    await new Promise((resolve) => setTimeout(resolve));
    expect(service.size).toBe(0);
  });
});

/** Ersetzt die letzte Navigation des Routers: mit oder ohne Vorgänger in der App. */
function previousNavigation(router: Router, previous: object | null): void {
  Object.defineProperty(router, 'lastSuccessfulNavigation', {
    configurable: true,
    get: () => signal({ previousNavigation: previous } as Navigation),
  });
}

describe('BackStackService.intercept', () => {
  let service: BackStackService;
  let back: ReturnType<typeof vi.spyOn>;
  let go: ReturnType<typeof vi.spyOn>;

  beforeEach(() => {
    service = TestBed.inject(BackStackService);
    back = vi
      .spyOn(window.history, 'back')
      .mockImplementation(() => window.dispatchEvent(new PopStateEvent('popstate')));
    go = vi.spyOn(window.history, 'go').mockImplementation(() => undefined);
  });

  afterEach(() => {
    back.mockRestore();
    go.mockRestore();
  });

  it('asks instead of leaving and stays armed', () => {
    const onBack = vi.fn();
    service.intercept(onBack);
    window.dispatchEvent(new PopStateEvent('popstate'));
    window.dispatchEvent(new PopStateEvent('popstate'));
    expect(onBack).toHaveBeenCalledTimes(2);
    expect(service.size).toBe(1);
  });

  it('leaves behind its own entry on request', async () => {
    const router = TestBed.inject(Router);
    previousNavigation(router, {});
    const intercept = service.intercept(vi.fn());
    await intercept.leave();
    expect(go).toHaveBeenCalledWith(-2);
    expect(service.size).toBe(0);
  });

  it('goes to the start page instead of leaving the app when the page was the entry point', async () => {
    const router = TestBed.inject(Router);
    previousNavigation(router, null);
    const navigate = vi.spyOn(router, 'navigateByUrl').mockResolvedValue(true);
    const intercept = service.intercept(vi.fn());
    await intercept.leave();
    expect(go).not.toHaveBeenCalled();
    expect(back).toHaveBeenCalledTimes(1);
    expect(navigate).toHaveBeenCalledWith('/', { replaceUrl: true });
    expect(service.size).toBe(0);
  });

  it('can be disposed without touching the history', () => {
    service.intercept(vi.fn()).dispose();
    expect(back).not.toHaveBeenCalled();
    expect(service.size).toBe(0);
  });
});
