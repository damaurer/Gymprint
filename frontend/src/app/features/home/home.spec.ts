import { signal } from '@angular/core';
import { provideRouter } from '@angular/router';
import { render, screen, within } from '@testing-library/angular';

import { AccountService } from '../../core/auth/account.service';
import { type DashboardDay, dayString, localDay } from '../../core/dashboard/dashboard';
import {
  DashboardService,
  type DashboardView,
  deviceZone,
} from '../../core/dashboard/dashboard.service';
import { CurrentGymService } from '../../core/gyms/current-gym.service';
import { ConnectivityService } from '../../core/offline/connectivity.service';
import type { Plan } from '../../core/plans/plan';
import type { ActiveWorkout } from '../../core/workout/workout';
import { ProgramService } from '../../core/program/program.service';
import { WorkoutService } from '../../core/workout/workout.service';
import { expectNoA11yViolations } from '../../../testing/a11y';
import { provideTestTranslations } from '../../../testing/translations';
import { Home, calendarDate, greetingKey } from './home';

const NOW = new Date('2026-11-26T08:00:00Z');

function plan(id: string, name: string, overrides: Partial<Plan> = {}): Plan {
  return {
    id,
    name,
    tags: [],
    origin: 'own',
    archived: false,
    exercises: [
      {
        id: `${id}-1`,
        exerciseId: 'bench',
        sets: [{ reps: 8, weightKg: 60, restSeconds: 90 }],
      },
    ] as unknown as Plan['exercises'],
    ...overrides,
  };
}

function days(): DashboardDay[] {
  const today = localDay(NOW, deviceZone());
  const from = today - 3;
  return Array.from({ length: 7 }, (_, i) => ({
    date: dayString(from + i),
    sessionCount: i === 0 || i === 2 ? 1 : 0,
    durationSeconds: i === 0 ? 3360 : i === 2 ? 3120 : 0,
    volumeKg: i === 0 ? 9820 : i === 2 ? 8820 : 0,
  }));
}

function view(overrides: Partial<DashboardView> = {}): DashboardView {
  const totals = {
    sessionCount: 2,
    durationSeconds: 6480,
    setCount: 46,
    volumeKg: 18640,
    workSeconds: 0,
    distanceMeters: 0,
  };
  return {
    today: dayString(localDay(NOW, deviceZone())),
    todayTotals: { ...totals, sessionCount: 0, durationSeconds: 0, setCount: 0, volumeKg: 0 },
    week: { from: days()[0]!.date, to: days()[6]!.date, totals },
    days: days(),
    streak: { weeks: 5, currentWeekCounted: true },
    source: 'local',
    weeklyTarget: 1,
    sessionCount: 12,
    recent: [
      {
        id: 's1',
        startedAt: '2026-11-25T16:00:00Z',
        planName: 'Tag A · Push',
        totals: {
          durationSeconds: 3360,
          setCount: 24,
          volumeKg: 9820,
          workSeconds: 0,
          distanceMeters: 0,
        },
      },
      {
        id: 's2',
        startedAt: '2026-11-23T16:00:00Z',
        planName: null,
        totals: {
          durationSeconds: 1800,
          setCount: 1,
          volumeKg: 0,
          workSeconds: 1500,
          distanceMeters: 4200,
        },
      },
    ],
    ...overrides,
  };
}

async function setup(options: {
  view?: DashboardView | undefined;
  suggested?: Plan | null | undefined;
  plans?: Plan[];
  emptyOnServer?: boolean;
  active?: ActiveWorkout | null;
  offline?: boolean;
  gymName?: string | null;
  /** Kein Programm und kein Vorschlag (sonst lädt das echte `ProgramService` nie und bleibt `undefined`). */
  withoutProgram?: boolean;
}) {
  const currentGym = {
    name: signal(options.gymName ?? null),
    detecting: signal(false),
    openChoice: vi.fn().mockResolvedValue(undefined),
  };
  const result = await render(Home, {
    providers: [
      provideTestTranslations(),
      provideRouter([]),
      {
        provide: DashboardService,
        useValue: {
          view: signal('view' in options ? options.view : view()),
          suggested: signal('suggested' in options ? options.suggested : plan('b', 'Tag B · Pull')),
          emptyOnServer: signal(options.emptyOnServer ?? false),
          plans: signal(options.plans ?? [plan('a', 'Tag A · Push'), plan('b', 'Tag B · Pull')]),
          now: signal(NOW),
          tick: () => undefined,
        },
      },
      { provide: WorkoutService, useValue: { active: signal(options.active ?? null) } },
      ...(options.withoutProgram
        ? [
            {
              provide: ProgramService,
              useValue: {
                active: signal(null),
                openProposal: signal(null),
                proposal: signal(null),
                todayVariant: () => null,
              },
            },
          ]
        : []),
      { provide: CurrentGymService, useValue: currentGym },
      {
        provide: ConnectivityService,
        useValue: { offline: signal(options.offline ?? false), online: signal(!options.offline) },
      },
      {
        provide: AccountService,
        useValue: {
          account: signal({ login: 'alex', name: 'Alex' }),
          ensureLoaded: () => Promise.resolve(),
        },
      },
    ],
  });
  return { ...result, currentGym };
}

describe('Home (dashboard)', () => {
  it('greets by time of day', () => {
    expect(greetingKey(new Date(2026, 10, 26, 7))).toBe('home.greeting.morning');
    expect(greetingKey(new Date(2026, 10, 26, 13))).toBe('home.greeting.day');
    expect(greetingKey(new Date(2026, 10, 26, 20))).toBe('home.greeting.evening');
  });

  it('shows week volume, streak, quick start, plans and recent sessions', async () => {
    const rendered = await setup({});

    expect(screen.getByTestId('home-status').textContent).toContain('Bereit');
    expect(screen.getByTestId('home-week-volume').textContent).toContain('18.640');
    expect(screen.getByTestId('home-week-duration').textContent?.trim()).toBe('1:48');
    expect(screen.getByTestId('home-week-sets').textContent?.trim()).toBe('46');
    expect(screen.getByTestId('home-streak-value').textContent?.trim()).toBe('5 Wochen');
    const bars = screen.getAllByTestId('home-day');
    expect(bars).toHaveLength(7);
    expect(bars.filter((bar) => bar.classList.contains('trained'))).toHaveLength(2);
    expect(bars[3]?.getAttribute('aria-current')).toBe('date');

    const quick = screen.getByTestId('home-quick');
    expect(quick.textContent).toContain('Tag B · Pull');
    expect(quick.textContent).toContain('letzte Gewichte vorgeladen');
    expect(
      within(quick)
        .getByRole('link', { name: /Workout starten/ })
        .getAttribute('href'),
    ).toBe('/workout?plan=b');

    // Meine Pläne ohne den vorgeschlagenen
    const plans = screen.getAllByTestId('home-plan');
    expect(plans).toHaveLength(1);
    expect(plans[0]?.textContent).toContain('Tag A · Push');
    expect(screen.getByRole('link', { name: 'Tag A · Push starten' }).getAttribute('href')).toBe(
      '/workout?plan=a',
    );

    const recent = screen.getAllByTestId('home-recent-item');
    expect(recent).toHaveLength(2);
    expect(recent[0]?.getAttribute('href')).toBe('/history/s1');
    expect(recent[0]?.textContent).toContain('9.820 kg');
    // Ausdauer: Arbeitszeit und Strecke statt Volumen (FR-25)
    expect(recent[1]?.textContent).toContain('Freies Training');
    expect(recent[1]?.textContent).toContain('Arbeitszeit 25:00');
    expect(recent[1]?.textContent).toContain('4,2 km');
    expect(screen.getByTestId('home-statistics').getAttribute('href')).toBe('/statistics');
    await expectNoA11yViolations(rendered.container);
  });

  it('shows endurance separately from volume', async () => {
    const base = view();
    await setup({
      view: {
        ...base,
        week: {
          ...base.week,
          totals: { ...base.week.totals, workSeconds: 1500, distanceMeters: 4200 },
        },
      },
    });
    const endurance = screen.getByTestId('home-week-endurance').textContent ?? '';
    expect(endurance).toContain('Ausdauer');
    expect(endurance).toContain('4,2 km');
  });

  it('offers to resume a running workout', async () => {
    await setup({
      active: {
        id: 'w',
        startedAt: new Date(NOW.getTime() - 12 * 60_000).toISOString(),
        planId: 'a',
        planName: 'Tag A · Push',
        state: { exercises: [], currentIndex: 0 },
      } as ActiveWorkout,
    });
    const card = screen.getByTestId('home-active');
    expect(card.textContent).toContain('Tag A · Push');
    expect(card.textContent).toContain('seit 12 Min.');
    expect(within(card).getByRole('link', { name: 'Fortsetzen' }).getAttribute('href')).toBe(
      '/workout',
    );
  });

  it('shows the welcome state for a new account without plan and workout', async () => {
    const rendered = await setup({
      view: view({ sessionCount: 0, recent: [] }),
      suggested: null,
      plans: [],
    });
    expect(screen.getByRole('heading', { level: 2 }).textContent).toContain('Willkommen, Alex');
    expect(screen.getByTestId('home-empty')).toBeTruthy();
    expect(screen.getByRole('link', { name: 'Ersten Plan erstellen' }).getAttribute('href')).toBe(
      '/plans/new',
    );
    expect(screen.getByRole('link', { name: /KI-Trainer schlägt einen Plan vor/ })).toBeTruthy();
    expect(screen.queryByTestId('home-week')).toBeNull();
    await expectNoA11yViolations(rendered.container);
  });

  it('puts the AI questionnaire first for a new account without plan (no program yet)', async () => {
    const rendered = await setup({
      view: view({ sessionCount: 0, recent: [] }),
      suggested: null,
      plans: [],
      withoutProgram: true,
    });
    const welcome = screen.getByTestId('home-empty');
    expect(
      within(welcome).getByRole('heading', { name: 'Lass dir deinen Plan erstellen' }),
    ).toBeTruthy();
    expect(
      within(welcome).getByRole('link', { name: 'Fragebogen starten' }).getAttribute('href'),
    ).toBe('/onboarding');
    expect(
      within(welcome).getByRole('link', { name: 'Plan selbst erstellen' }).getAttribute('href'),
    ).toBe('/plans/new');
    await expectNoA11yViolations(rendered.container);
  });

  it('invites to the questionnaire after workouts without any plan', async () => {
    await setup({ suggested: null, plans: [], withoutProgram: true });
    expect(screen.getByTestId('home-week')).toBeTruthy();
    expect(screen.getByTestId('home-onboarding-invite')).toBeTruthy();
    expect(screen.queryByTestId('home-no-plan')).toBeNull();
    expect(screen.queryByTestId('home-program-proposal')).toBeNull();
  });

  it('shows the welcome state while the first sync runs when the server knows nothing (#280)', async () => {
    // Pläne und Vorschlag noch offen (Erstbefüllung), der Server meldet ein leeres Konto
    await setup({
      view: view({ sessionCount: 0, recent: [] }),
      suggested: undefined,
      plans: [],
      emptyOnServer: true,
    });
    expect(screen.getByTestId('home-empty')).toBeTruthy();
    expect(screen.queryByTestId('home-no-sessions')).toBeNull();
  });

  it('shows the quick start but no figures before the first workout', async () => {
    await setup({ view: view({ sessionCount: 0, recent: [] }) });
    expect(screen.getByTestId('home-no-sessions')).toBeTruthy();
    expect(screen.getByTestId('home-quick')).toBeTruthy();
    expect(screen.queryByTestId('home-week')).toBeNull();
  });

  it('keeps weekday labels on their calendar day east of UTC+12', async () => {
    // Node übernimmt eine geänderte Zeitzone sofort für Date und Intl
    const env = (globalThis as unknown as { process: { env: Record<string, string | undefined> } })
      .process.env;
    const zone = env['TZ'];
    env['TZ'] = 'Pacific/Kiritimati';
    try {
      expect(calendarDate('2026-11-23').getDay()).toBe(1);
      expect(calendarDate('2026-11-29').getDate()).toBe(29);
      await setup({});
      const labels = screen.getAllByTestId('home-day').map((bar) => bar.textContent ?? '');
      const expected = days().map((day) =>
        new Intl.DateTimeFormat('de', { weekday: 'short' }).format(calendarDate(day.date)),
      );
      expected.forEach((label, i) => expect(labels[i]).toContain(label));
      expect(new Date(`${days()[0]!.date}T12:00:00Z`).getDay()).not.toBe(
        calendarDate(days()[0]!.date).getDay(),
      );
    } finally {
      if (zone === undefined) delete env['TZ'];
      else env['TZ'] = zone;
    }
  });

  it('shows the offline state in the greeting', async () => {
    await setup({ offline: true });
    expect(screen.getByTestId('home-status').textContent).toContain('Offline');
  });

  it('shows a skeleton until the local copy is read', async () => {
    const rendered = await setup({ view: undefined });
    expect(rendered.container.querySelector('[aria-busy="true"]')).not.toBeNull();
  });

  it('zeigt das aktuelle Gym als Chip und öffnet die Gym-Auswahl (#86)', async () => {
    const { container, currentGym } = await setup({ gymName: 'Studio Mitte' });
    const chip = screen.getByRole('button', { name: 'Gym: Studio Mitte, wechseln' });
    await expectNoA11yViolations(container);
    chip.click();
    expect(currentGym.openChoice).toHaveBeenCalled();
  });

  it('zeigt ohne Gym „Ohne Gym“ im Chip (#86)', async () => {
    await setup({});
    expect(screen.getByRole('button', { name: 'Ohne Gym, Gym wählen' }).textContent).toContain(
      'Ohne Gym',
    );
  });
});
