import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { signal } from '@angular/core';
import { TestBed } from '@angular/core/testing';

import { SessionHistory } from '../history/session-history';
import type { LocalRecord } from '../offline/local-db';
import { ConnectivityService } from '../offline/connectivity.service';
import { LOCAL_NOW, LocalStore } from '../offline/local-store.service';
import type { Plan } from '../plans/plan';
import { PlanService } from '../plans/plan.service';
import { ProgramService } from '../program/program.service';
import { PreferencesService } from '../preferences/preferences.service';
import {
  DashboardService,
  type DashboardResponse,
  recentSessions,
  suggestedPlan,
} from './dashboard.service';

function plan(id: string, overrides: Partial<Plan> = {}): Plan {
  return {
    id,
    name: id,
    tags: [],
    origin: 'own',
    archived: false,
    exercises: [{ id: `${id}-1` }] as unknown as Plan['exercises'],
    ...overrides,
  };
}

function session(id: string, startedAt: string, planId: string | null = null): LocalRecord {
  return {
    id,
    fieldClock: {},
    planId,
    planName: planId,
    startedAt,
    endedAt: new Date(Date.parse(startedAt) + 3_600_000).toISOString(),
    durationSeconds: 3600,
    activeSeconds: 1000,
    pauseSeconds: 2600,
    setCount: 10,
    volumeKg: 1000.5,
    workSeconds: 0,
    distanceMeters: 0,
    personalRecords: [],
    exercises: [],
  } as unknown as LocalRecord;
}

describe('suggestedPlan', () => {
  it('suggests the trained plan that waited longest, so a rotation continues', () => {
    const plans = [plan('A'), plan('B'), plan('C'), plan('Ganzkörper')];
    const records = [
      session('1', '2026-11-25T16:00:00Z', 'A'),
      session('2', '2026-11-23T16:00:00Z', 'C'),
      session('3', '2026-11-20T16:00:00Z', 'B'),
      session('4', '2026-11-18T16:00:00Z', 'A'),
    ];
    expect(suggestedPlan(plans, records)?.id).toBe('B');
  });

  it('suggests the first plan before any workout and never archived or empty plans', () => {
    expect(
      suggestedPlan([plan('A', { archived: true }), plan('B', { exercises: [] }), plan('C')], [])
        ?.id,
    ).toBe('C');
    expect(suggestedPlan([], [])).toBeNull();
    expect(suggestedPlan([plan('A', { archived: true })], [])).toBeNull();
  });
});

describe('recentSessions', () => {
  it('lists the three newest sessions with their figures', () => {
    const recent = recentSessions([
      session('old', '2026-11-01T10:00:00Z'),
      session('new', '2026-11-25T10:00:00Z', 'A'),
      session('mid', '2026-11-20T10:00:00Z'),
      session('older', '2026-10-01T10:00:00Z'),
    ]);
    expect(recent.map((item) => item.id)).toEqual(['new', 'mid', 'old']);
    expect(recent[0]).toMatchObject({ planName: 'A', totals: { volumeKg: 1000.5, setCount: 10 } });
  });
});

describe('DashboardService', () => {
  const records = signal<LocalRecord[] | undefined>(undefined);
  const program = signal<unknown>(null);
  let complete: boolean | undefined;

  function setup(syncComplete: boolean | undefined) {
    complete = syncComplete;
    TestBed.configureTestingModule({
      providers: [
        provideHttpClient(),
        provideHttpClientTesting(),
        { provide: SessionHistory, useValue: { records: () => records } },
        { provide: PlanService, useValue: { plans: signal<Plan[] | null>([]) } },
        { provide: ConnectivityService, useValue: { online: signal(true) } },
        { provide: LOCAL_NOW, useValue: () => new Date('2026-11-26T08:00:00Z') },
        { provide: LocalStore, useValue: { live: () => signal(complete) } },
        { provide: PreferencesService, useValue: { weekStart: signal(1) } },
        {
          provide: ProgramService,
          useValue: { active: program, weeklyTarget: signal(null), tick: () => undefined },
        },
      ],
    });
    return TestBed.inject(DashboardService);
  }

  afterEach(() => {
    records.set(undefined);
    program.set(null);
  });

  it('suggests the due training day and counts the program days as weekly target (#106)', () => {
    const service = setup(true);
    const due = plan('b');
    program.set({ dueDay: { id: 'day-b', plan: due } });
    const weeklyTarget = TestBed.inject(ProgramService).weeklyTarget as ReturnType<
      typeof signal<number | null>
    >;
    weeklyTarget.set(3);
    records.set([session('a', '2026-11-23T10:00:00Z', 'a')]);
    TestBed.tick();
    expect(service.suggested()?.id).toBe('b');
    expect(service.view()?.weeklyTarget).toBe(3);
  });

  it('asks the server before the local database answers unless the sync left its cookie (#280)', () => {
    document.cookie = 'gymprint-local=; Max-Age=0; Path=/';
    setup(undefined);
    TestBed.tick();
    TestBed.inject(HttpTestingController).expectOne((req) => req.url === '/api/dashboard');
    TestBed.resetTestingModule();

    document.cookie = 'gymprint-local=1; Path=/';
    try {
      const service = setup(undefined);
      TestBed.tick();
      TestBed.inject(HttpTestingController).expectNone((req) => req.url === '/api/dashboard');
      expect(service.view()).toBeUndefined();
    } finally {
      document.cookie = 'gymprint-local=; Max-Age=0; Path=/';
    }
  });

  it('computes from the local copy once it is complete', () => {
    const service = setup(true);
    records.set([session('a', '2026-11-25T10:00:00Z', 'A')]);
    TestBed.tick();
    TestBed.inject(HttpTestingController).expectNone('/api/dashboard');
    const view = service.view();
    expect(view?.source).toBe('local');
    expect(view?.week.totals.sessionCount).toBe(1);
    expect(view?.week.totals.volumeKg).toBe(1000.5);
    expect(view?.streak.weeks).toBe(1);
    expect(view?.recent).toHaveLength(1);
  });

  it('shows neither the empty state nor a plan suggestion before the server answers', async () => {
    const service = setup(false);
    records.set([]);
    TestBed.tick();
    expect(service.view()).toBeUndefined();
    expect(service.suggested()).toBeUndefined();
    TestBed.inject(HttpTestingController)
      .expectOne((req) => req.url === '/api/dashboard')
      .flush(null, { status: 503, statusText: 'Unavailable' });
    await Promise.resolve();
    await Promise.resolve();
    expect(service.view()?.source).toBe('local');
    expect(service.suggested()).toBeUndefined();
  });

  it('uses the server while the first snapshot has not arrived', async () => {
    const service = setup(false);
    records.set([]);
    TestBed.tick();
    const request = TestBed.inject(HttpTestingController).expectOne(
      (req) => req.url === '/api/dashboard',
    );
    expect(request.request.params.get('zone')).toBeTruthy();
    const totals = {
      sessionCount: 3,
      durationSeconds: 9000,
      setCount: 50,
      volumeKg: 20000,
      workSeconds: 0,
      distanceMeters: 0,
    };
    request.flush({
      zone: 'UTC',
      weekStart: 1,
      today: '2026-11-26',
      todayTotals: totals,
      week: { from: '2026-11-23', to: '2026-11-29', totals },
      days: [],
      streak: { weeks: 4, currentWeekCounted: true, weeklyTarget: 1 },
      recent: [
        {
          id: 'x',
          planName: 'A',
          startedAt: '2026-11-25T10:00:00Z',
          endedAt: '2026-11-25T11:00:00Z',
          ...totals,
        },
      ],
      nextDue: null,
    } satisfies DashboardResponse);
    await Promise.resolve();
    expect(service.view()?.source).toBe('server');
    expect(service.view()?.streak.weeks).toBe(4);
    expect(service.view()?.recent[0]?.id).toBe('x');
  });
});
