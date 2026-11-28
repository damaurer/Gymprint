import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { signal } from '@angular/core';
import { TestBed } from '@angular/core/testing';

import type { Account } from '../auth/account';
import { AccountService } from '../auth/account.service';
import { CoachDebugService, debugIterations } from './coach-debug.service';

function account(authorities: string[]): Account {
  return {
    id: 'p1',
    login: 'x',
    name: null,
    email: null,
    language: 'de',
    timeZone: 'Europe/Berlin',
    authorities,
    appVersion: null,
  } as Account;
}

describe('CoachDebugService (#103)', () => {
  let backend: HttpTestingController;
  const current = signal<Account | null>(null);

  function setup(person: Account | null): CoachDebugService {
    current.set(person);
    TestBed.configureTestingModule({
      providers: [
        provideHttpClient(),
        provideHttpClientTesting(),
        { provide: AccountService, useValue: { account: current } },
      ],
    });
    backend = TestBed.inject(HttpTestingController);
    const service = TestBed.inject(CoachDebugService);
    TestBed.tick();
    return service;
  }

  it('never asks the server for people without the admin role', () => {
    const service = setup(account(['ROLE_USER']));
    backend.expectNone('/api/ai/debug');
    expect(service.available()).toBe(false);
    service.toggle();
    expect(service.shown()).toBe(false);
  });

  it('is available for administrators when the server releases it and loads data once', async () => {
    const service = setup(account(['ROLE_USER', 'ROLE_ADMIN']));
    backend.expectOne('/api/ai/debug').flush({ available: true });
    await Promise.resolve();
    expect(service.available()).toBe(true);
    service.toggle();
    expect(service.shown()).toBe(true);

    const first = service.load('m1');
    const second = service.load('m1');
    backend
      .expectOne('/api/ai/messages/m1/debug')
      .flush({ format: 2, promptVersion: 1, trace: [] });
    expect(await first).toEqual({ format: 2, promptVersion: 1, trace: [] });
    expect(await second).toEqual(await first);

    const missing = service.load('m2');
    backend
      .expectOne('/api/ai/messages/m2/debug')
      .flush(null, { status: 404, statusText: 'Not Found' });
    expect(await missing).toBeNull();
  });

  it('groups the trace by iteration', () => {
    const groups = debugIterations({
      format: 2,
      promptVersion: 1,
      trace: [
        { iteration: 0, kind: 'route', label: 'r', content: '' },
        { iteration: 1, kind: 'request', label: 'q', content: '' },
        { iteration: 1, kind: 'completion', label: 'c', content: '' },
        { iteration: 2, kind: 'completion', label: 'c', content: '' },
      ],
    });
    expect(groups.map((group) => [group.index, group.entries.length])).toEqual([
      [0, 1],
      [1, 2],
      [2, 1],
    ]);
  });
});
