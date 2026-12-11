import { type Browser, type BrowserContext, type Page, type TestInfo } from '@playwright/test';

import { expect, signInOtherPerson, syncedSeq, test, waitForServiceWorker } from './fixtures';

/**
 * Dashboard (#76): Leerzustand, Kennzahlen der Woche, Streak und letzte Einheiten aus der lokalen Kopie wie
 * `GET /api/dashboard`, Schnellstart mit vorgeladenen Gewichten, laufendes Training fortsetzen, offline dieselben
 * Werte. Pläne und Einheiten legt der Test über die Synchronisation an; jede Person ist neu.
 */

async function person(
  browser: Browser,
  info: TestInfo,
): Promise<{ context: BrowserContext; page: Page }> {
  const other = await signInOtherPerson(browser);
  const storageState = await other.context.storageState();
  await other.context.close();
  const {
    viewport,
    userAgent,
    deviceScaleFactor,
    isMobile,
    hasTouch,
    locale,
    timezoneId,
    baseURL,
  } = info.project.use;
  const context = await browser.newContext({
    viewport,
    userAgent,
    deviceScaleFactor,
    isMobile,
    hasTouch,
    locale,
    timezoneId,
    baseURL,
    storageState,
  });
  return { context, page: await context.newPage() };
}

interface SeedPlan {
  readonly id: string;
  readonly name: string;
}

interface SeedSession {
  readonly planId: string | null;
  readonly planName: string;
  readonly endedAt: string;
  readonly weightKg: number;
}

/** Legt Pläne und Einheiten über `POST /api/sync/push` an, wie es ein anderes Gerät tut. */
async function seed(page: Page, plans: readonly SeedPlan[], sessions: readonly SeedSession[]) {
  await page.goto('/');
  await page.evaluate(
    async ({ plans, sessions }) => {
      const token = decodeURIComponent(
        document.cookie
          .split('; ')
          .find((part) => part.startsWith('XSRF-TOKEN='))
          ?.split('=')[1] ?? '',
      );
      const library = (await (await fetch('/api/exercises/library')).json()) as {
        exercises: { id: string; slug: string }[];
      };
      const bench = library.exercises.find((exercise) => exercise.slug === 'ex-bench-press')!.id;
      const treadmill = library.exercises.find(
        (exercise) => exercise.slug === 'ex-treadmill-intervals',
      )!.id;
      const operations = [
        ...plans.map((plan) => ({
          idempotencyKey: crypto.randomUUID(),
          entity: 'plan',
          id: plan.id,
          op: 'CREATE',
          clientTs: new Date().toISOString(),
          patch: {
            name: plan.name,
            tags: [],
            origin: 'own',
            exercises: [
              {
                id: crypto.randomUUID(),
                exerciseId: bench,
                sets: [
                  { reps: 5, restSeconds: 90 },
                  { reps: 5, restSeconds: 90 },
                ],
              },
            ],
          },
        })),
        ...sessions.map((session) => ({
          idempotencyKey: crypto.randomUUID(),
          entity: 'workout-session',
          id: crypto.randomUUID(),
          op: 'CREATE',
          clientTs: new Date().toISOString(),
          patch: {
            planId: session.planId,
            planName: session.planName,
            startedAt: new Date(Date.parse(session.endedAt) - 50 * 60_000).toISOString(),
            endedAt: session.endedAt,
            exercises: [
              {
                id: crypto.randomUUID(),
                exerciseId: bench,
                exerciseName: 'Bankdrücken LH',
                trackingType: 'reps_weight',
                sets: [
                  { id: crypto.randomUUID(), position: 0, weightKg: session.weightKg, reps: 5 },
                  { id: crypto.randomUUID(), position: 1, weightKg: session.weightKg, reps: 5 },
                ],
              },
              {
                id: crypto.randomUUID(),
                exerciseId: treadmill,
                exerciseName: 'Laufband',
                trackingType: 'endurance',
                sets: [
                  {
                    id: crypto.randomUUID(),
                    position: 0,
                    durationSeconds: 900,
                    distanceMeters: 2500,
                  },
                ],
              },
            ],
          },
        })),
      ];
      const response = await fetch('/api/sync/push', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', 'X-XSRF-TOKEN': token },
        body: JSON.stringify({ operations }),
      });
      const body = (await response.json()) as { results: { status: string }[] };
      if (!response.ok || body.results.some((result) => result.status !== 'APPLIED'))
        throw new Error(`push ${response.status} ${JSON.stringify(body)}`);
    },
    { plans, sessions },
  );
}

interface ServerDashboard {
  week: { totals: { sessionCount: number; setCount: number; volumeKg: number } };
  streak: { weeks: number };
  days: { date: string; sessionCount: number }[];
  recent: { planName: string }[];
}

function serverDashboard(page: Page): Promise<ServerDashboard> {
  return page.evaluate(async () => {
    const zone = Intl.DateTimeFormat().resolvedOptions().timeZone;
    const response = await fetch(`/api/dashboard?zone=${encodeURIComponent(zone)}`);
    return (await response.json()) as ServerDashboard;
  });
}

const HOUR = 3_600_000;
const DAY = 24 * HOUR;

function ago(ms: number): string {
  return new Date(Date.now() - ms).toISOString();
}

test.describe('Dashboard (#76)', () => {
  test('zeigt neuen Konten den Willkommensblock', async ({ browser }, info) => {
    const { context, page } = await person(browser, info);
    await page.goto('/');
    await expect.poll(() => syncedSeq(page)).not.toBeNull();
    const welcome = page.getByTestId('home-empty');
    await expect(welcome).toBeVisible();
    await expect(page.getByRole('heading', { level: 2 })).toContainText('Willkommen');
    // Ohne Plan steht der KI-Fragebogen vorn, der eigene Plan als zweiter Weg
    await expect(welcome.getByRole('link', { name: 'Fragebogen starten' })).toHaveAttribute(
      'href',
      '/onboarding',
    );
    await welcome.getByRole('link', { name: 'Plan selbst erstellen' }).click();
    await expect(page).toHaveURL(/\/plans\/new$/);
    await context.close();
  });

  test('rechnet wie der Server, startet den vorgeschlagenen Plan mit letzten Gewichten und steht offline', async ({
    browser,
  }, info) => {
    test.slow();
    const { context, page } = await person(browser, info);
    const suffix = Date.now().toString(36);
    const a = { id: crypto.randomUUID(), name: `Tag A ${suffix}` };
    const b = { id: crypto.randomUUID(), name: `Tag B ${suffix}` };
    const c = { id: crypto.randomUUID(), name: `Tag C ${suffix}` };
    await seed(
      page,
      [a, b, c],
      [
        // A zuletzt, dann C, B am längsten her: vorgeschlagen wird B (Reihe läuft weiter)
        { planId: a.id, planName: a.name, endedAt: ago(HOUR), weightKg: 100 },
        { planId: c.id, planName: c.name, endedAt: ago(9 * DAY), weightKg: 90 },
        { planId: b.id, planName: b.name, endedAt: ago(10 * DAY), weightKg: 82.5 },
        { planId: a.id, planName: a.name, endedAt: ago(16 * DAY), weightKg: 95 },
      ],
    );

    await page.goto('/');
    await waitForServiceWorker(page);
    await expect.poll(() => syncedSeq(page)).not.toBeNull();
    const server = await serverDashboard(page);
    expect(server.recent.map((item) => item.planName)).toEqual([a.name, c.name, b.name]);

    // Lokal gerechnet zeigt das Dashboard dieselben Werte wie GET /api/dashboard
    const expectServerValues = async () => {
      await expect(page.getByTestId('home-week-sets')).toHaveText(
        String(server.week.totals.setCount),
      );
      await expect(page.getByTestId('home-week-sessions')).toHaveText(
        String(server.week.totals.sessionCount),
      );
      await expect(page.getByTestId('home-streak-value')).toHaveText(
        server.streak.weeks === 1 ? '1 Woche' : `${server.streak.weeks} Wochen`,
      );
      const trained = server.days.filter((day) => day.sessionCount > 0).length;
      await expect(page.locator('[data-testid="home-day"].trained')).toHaveCount(trained);
      await expect(page.getByTestId('home-recent-item')).toHaveCount(3);
      await expect(page.getByTestId('home-recent-item').first()).toContainText(a.name);
    };
    await expectServerValues();
    expect(server.streak.weeks).toBeGreaterThanOrEqual(1);
    await expect(page.getByTestId('home-week-endurance')).toBeVisible();
    await expect(page.getByTestId('home-status')).toContainText('Bereit');

    // Aufbau: Tablet zwei, Desktop drei Spalten
    const columns = await page
      .locator('.columns > .col')
      .evaluateAll(
        (cols) => new Set(cols.map((col) => Math.round(col.getBoundingClientRect().left))).size,
      );
    const width = page.viewportSize()?.width ?? 0;
    expect(columns).toBe(width >= 1200 ? 3 : width >= 900 ? 2 : 1);

    // Keine waagrechte Verschiebung der Seite, auch nicht durch die wischbare Planreihe
    expect(
      await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth),
    ).toBe(true);

    // Schnellstart: B mit dem zuletzt erreichten Gewicht der Übung (100 kg aus Tag A vor einer Stunde); der Plan nennt
    // kein Gewicht (FR-26)
    const quick = page.getByTestId('home-quick');
    await expect(quick).toContainText(b.name);
    await expect(quick).toContainText('letzte Gewichte vorgeladen');
    await expect(page.getByTestId('home-plans')).toContainText(a.name);
    // Aus einer Trainingserinnerung (#92, FA-NOTI-04): Fokus liegt auf dem Schnellstart
    await page.goto('/?start=quick');
    await expect(quick.getByRole('link', { name: /Workout starten/ })).toBeFocused();
    await quick.getByRole('link', { name: /Workout starten/ }).click();
    await expect(page).toHaveURL(/\/workout$/);
    await expect(page.getByRole('heading', { level: 1, name: b.name })).toBeVisible();
    await expect(
      page.getByTestId('active-set').getByRole('spinbutton', { name: 'Gewicht' }),
    ).toHaveValue('100');

    // Zurück aufs Dashboard: laufendes Training mit „Fortsetzen“
    await page.goto('/');
    const active = page.getByTestId('home-active');
    await expect(active).toContainText(b.name);
    await active.getByRole('link', { name: 'Fortsetzen' }).click();
    await expect(page.getByRole('heading', { level: 1, name: b.name })).toBeVisible();

    // Offline nach dem Neuladen dieselben Werte
    await page.goto('/');
    await context.setOffline(true);
    await page.reload();
    await expect(page.getByTestId('home-status')).toContainText('Offline');
    await expectServerValues();
    await context.setOffline(false);
    await context.close();
  });
});
