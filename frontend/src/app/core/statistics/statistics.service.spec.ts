import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { type WritableSignal, signal } from '@angular/core';
import { TestBed } from '@angular/core/testing';

import type { LocalRecord } from '../offline/local-db';
import { ConnectivityService } from '../offline/connectivity.service';
import { LOCAL_NOW, LocalStore } from '../offline/local-store.service';
import { PreferencesService } from '../preferences/preferences.service';
import type { StatisticsPeriod, WeeklyStat } from './statistics';
import {
  type QueryState,
  StatisticsService,
  type SummaryResponse,
  isPeriod,
  localSummary,
} from './statistics.service';

const NOW = new Date('2026-11-26T08:00:00Z');

function week(weekStart: string, overrides: Partial<WeeklyStat> = {}): WeeklyStat {
  return {
    weekStart,
    sessionCount: 2,
    plannedCount: null,
    durationSeconds: 7200,
    strengthSeconds: 6000,
    intervalSeconds: 600,
    enduranceSeconds: 600,
    activeSeconds: 3000,
    setCount: 30,
    volumeKg: 5000,
    distanceMeters: 0,
    personalRecordCount: 1,
    planFulfillmentSum: 0,
    planFulfillmentCount: 0,
    muscleGroups: [{ group: 'chest', sets: 20, volumeKg: 3000 }],
    ...overrides,
  };
}

function record(stat: WeeklyStat, version = 1): LocalRecord {
  return { id: `w-${stat.weekStart}`, version, fieldClock: {}, ...stat } as unknown as LocalRecord;
}

describe('isPeriod', () => {
  it('accepts only the periods of FA-STAT-01', () => {
    expect(isPeriod('3m')).toBe(true);
    expect(isPeriod('all')).toBe(true);
    expect(isPeriod('2w')).toBe(false);
    expect(isPeriod(null)).toBe(false);
  });
});

describe('localSummary', () => {
  const options = { now: NOW, zone: 'UTC', weekStart: 1, asOf: '2026-11-26T07:00:00Z' };

  it('computes the period with change to the previous one from the mirrored weeks', () => {
    const summary = localSummary(
      [
        week('2026-11-23'),
        week('2026-11-16', { sessionCount: 1, durationSeconds: 3600 }),
        week('2026-10-19', { sessionCount: 4, durationSeconds: 14_400 }),
      ],
      '4w',
      options,
    );
    expect(summary.range).toEqual({ from: '2026-11-02', to: '2026-11-29', weeks: 4 });
    expect(summary.weeks.map((w) => w.sessionCount)).toEqual([0, 0, 1, 2]);
    expect(summary.kpis.sessionCount).toBe(3);
    expect(summary.previousKpis?.sessionCount).toBe(4);
    expect(summary.change?.sessionCount).toBe(-25);
    expect(summary.streak).toEqual({ weeks: 2, currentWeekCounted: true });
    expect(summary.currentWeek).toBe('2026-11-23');
    expect(summary.weeksWithData).toBe(3);
    expect(summary.trainedWeeks.map((w) => w.weekStart)).toEqual([
      '2026-10-19',
      '2026-11-16',
      '2026-11-23',
    ]);
    expect(summary.muscles[0]).toMatchObject({ group: 'chest', sets: 40 });
    expect(summary.asOf).toBe(options.asOf);
  });

  it('has no previous period for "all"', () => {
    const summary = localSummary([week('2026-11-16')], 'all', options);
    expect(summary.range.from).toBe('2026-11-16');
    expect(summary.previousRange).toBeNull();
    expect(summary.change).toBeNull();
  });
});

describe('StatisticsService', () => {
  let weeks: LocalRecord[];
  let sync: { at: string } | null;
  let cache: Map<string, unknown>;
  let online: WritableSignal<boolean>;
  const lives: { query: (db: unknown) => unknown; value: WritableSignal<unknown> }[] = [];

  const db = {
    records: () => ({ toArray: async () => weeks }),
    syncState: { get: async () => sync ?? undefined },
  };

  async function refresh(): Promise<void> {
    for (const live of lives) live.value.set(await live.query(db));
    TestBed.tick();
  }

  async function settle(): Promise<void> {
    for (let round = 0; round < 3; round++) {
      TestBed.tick();
      for (let i = 0; i < 5; i++) await Promise.resolve();
    }
  }

  function setup() {
    lives.length = 0;
    TestBed.configureTestingModule({
      providers: [
        provideHttpClient(),
        provideHttpClientTesting(),
        { provide: ConnectivityService, useValue: { online } },
        { provide: LOCAL_NOW, useValue: () => NOW },
        { provide: PreferencesService, useValue: { weekStart: signal(1) } },
        {
          provide: LocalStore,
          useValue: {
            live: (query: (db: unknown) => unknown, initial: unknown) => {
              const value = signal(initial);
              lives.push({ query, value });
              return value;
            },
            cached: async (key: string) => cache.get(key),
            cache: async (key: string, value: unknown) => void cache.set(key, value),
          },
        },
      ],
    });
    return TestBed.inject(StatisticsService);
  }

  beforeEach(() => {
    weeks = [record(week('2026-11-23')), record(week('2026-11-16'))];
    sync = { at: '2026-11-26T07:30:00Z' };
    cache = new Map();
    online = signal(true);
  });

  it('reads the summary from the mirror once the first snapshot is complete', async () => {
    const service = setup();
    const period = signal<StatisticsPeriod>('4w');
    const summary = TestBed.runInInjectionContext(() => service.summary(period));
    summary();
    await refresh();
    await settle();
    expect(summary()?.source).toBe('local');
    expect(summary()?.kpis.sessionCount).toBe(4);
    expect(summary()?.asOf).toBe('2026-11-26T07:30:00Z');
    TestBed.inject(HttpTestingController).expectNone('/api/statistics');
  });

  it('asks the server while the mirror is incomplete', async () => {
    sync = null;
    weeks = [];
    const service = setup();
    const period = signal<StatisticsPeriod>('3m');
    const summary = TestBed.runInInjectionContext(() => service.summary(period));
    summary();
    await refresh();
    await settle();
    expect(summary()).toBeUndefined();
    const request = TestBed.inject(HttpTestingController).expectOne(
      (req) => req.url === '/api/statistics',
    );
    expect(request.request.params.get('period')).toBe('3m');
    const local = localSummary([week('2026-11-23', { sessionCount: 5 })], '3m', {
      now: NOW,
      zone: 'UTC',
      weekStart: 1,
      asOf: null,
    });
    request.flush({ ...local, today: '2026-11-26' } satisfies SummaryResponse);
    await settle();
    expect(summary()?.source).toBe('server');
    expect(summary()?.kpis.sessionCount).toBe(5);
    expect(cache.has('statistics:summary:3m')).toBe(true);
  });

  it('shows the cached answer offline and marks it as stale', async () => {
    online.set(false);
    cache.set('statistics:records', {
      value: [{ kind: 'most_reps' }],
      fetchedAt: '2026-11-20T10:00:00Z',
    });
    const service = setup();
    const state = TestBed.runInInjectionContext(() =>
      service.query<unknown[]>(() => ({
        key: 'statistics:records',
        url: '/api/statistics/records',
      })),
    );
    await settle();
    expect(state()).toEqual({
      status: 'ready',
      value: [{ kind: 'most_reps' }],
      fetchedAt: '2026-11-20T10:00:00Z',
      stale: true,
    });
    TestBed.inject(HttpTestingController).expectNone('/api/statistics/records');
  });

  it('is unavailable offline without a cached answer', async () => {
    online.set(false);
    const service = setup();
    const state = TestBed.runInInjectionContext(() =>
      service.query(() => ({ key: 'statistics:calendar:4w', url: '/api/statistics/calendar' })),
    );
    await settle();
    expect(state().status).toBe('unavailable');
  });

  it('reloads open queries when the server has recalculated a week (Abnahmekriterium 22)', async () => {
    const service = setup();
    const state = TestBed.runInInjectionContext(() =>
      service.query<{ days: number }>(() => ({
        key: 'statistics:calendar:4w',
        url: '/api/statistics/calendar',
        params: { period: '4w' },
      })),
    );
    // Die Fassung der Wochenwerte abonnieren
    service.revision();
    await refresh();
    await settle();
    const http = TestBed.inject(HttpTestingController);
    http.expectOne((req) => req.url === '/api/statistics/calendar').flush({ days: 1 });
    await settle();
    expect(state()).toMatchObject({ status: 'ready', value: { days: 1 }, stale: false });

    // Gleicher Stand: keine neue Abfrage
    await refresh();
    await settle();
    http.expectNone('/api/statistics/calendar');

    // Neue Einheit gespeichert: der Server meldet die Woche mit neuer Fassung
    weeks = [record(week('2026-11-23', { sessionCount: 3 }), 2), weeks[1]!];
    await refresh();
    await settle();
    http.expectOne((req) => req.url === '/api/statistics/calendar').flush({ days: 2 });
    await settle();
    expect((state() as Extract<QueryState<{ days: number }>, { status: 'ready' }>).value.days).toBe(
      2,
    );
  });

  it('reports unknown or foreign exercises as missing', async () => {
    const service = setup();
    const state = TestBed.runInInjectionContext(() =>
      service.query(() => ({
        key: 'statistics:progress:x:4w',
        url: '/api/statistics/exercises/x',
      })),
    );
    await settle();
    TestBed.inject(HttpTestingController)
      .expectOne('/api/statistics/exercises/x')
      .flush(null, { status: 404, statusText: 'Not Found' });
    await settle();
    expect(state().status).toBe('missing');
  });
});
