import type { Page, Route } from '@playwright/test';

import { expect, secondDevice, signedIn, test } from './fixtures';
import { person } from './sessions';

/**
 * Erstgespräch im Client (#112, ADR 0085). Die Antworten von `/api/ai/onboarding` und den Ereignisstrom spielt der
 * Test vor wie `coach.e2e.ts` (Gesprächsführung und Abnahmekriterium 16 prüft `OnboardingIT` mit `ReplayChatModel`);
 * Rahmen, Übersetzungen und Abgleich laufen gegen das echte Backend. Das Formular schreibt offline über die
 * Warteschlange einer neuen Person.
 */

const ID = '7a1f6f0e-6a4b-4d43-9f2a-1d7c1e2b0b01';
const CONVERSATION = '7a1f6f0e-6a4b-4d43-9f2a-1d7c1e2b0b02';
const RUN = '7a1f6f0e-6a4b-4d43-9f2a-1d7c1e2b0b03';

type Status = 'recognized' | 'assumed' | 'missing' | 'consent_needed';

function field(name: string, status: Status, value: unknown = null, required = false) {
  return { field: name, required, status, value, confidence: null, quote: null };
}

function message(id: string, role: 'user' | 'assistant', content: string, extra = {}) {
  return {
    id: `7a1f6f0e-6a4b-4d43-9f2a-1d7c1e2b0c${id}`,
    role,
    content,
    sentAt: `2026-11-28T10:00:${id}Z`,
    status: 'done',
    errorKey: null,
    runId: null,
    ...extra,
  };
}

const GREETING = message(
  '00',
  'assistant',
  'Hallo! Was möchtest du mit deinem Training erreichen?',
);
const ANSWER = 'Muskelaufbau, dreimal die Woche eine Stunde, Schulter zwickt';
const QUESTION = 'Wie lange trainierst du schon?';

const BASE = {
  id: ID,
  conversationId: CONVERSATION,
  status: 'running',
  repeated: false,
  questions: 0,
  remaining: 4,
  pending: { kind: 'open', field: null, chips: [] },
  fields: [
    field('goal', 'missing', null, true),
    field('experience', 'missing', null, true),
    field('days_per_week', 'missing', null, true),
    field('session_minutes', 'missing', null, true),
  ],
  assumptions: [] as string[],
  consent: null as string | null,
  working: false,
  proposalId: null as string | null,
  startedAt: '2026-11-28T10:00:00Z',
  endedAt: null,
  messages: [GREETING],
};

const RECOGNIZED = [
  field('goal', 'recognized', 'hypertrophy', true),
  field('experience', 'missing', null, true),
  field('days_per_week', 'recognized', 3, true),
  field('session_minutes', 'recognized', 60, true),
  field('limitations', 'consent_needed'),
];

type State = typeof BASE;

function sse(events: readonly [number, string, Record<string, unknown>][]): string {
  return events
    .map(([id, type, data]) => `id:${id}\nevent:${type}\ndata:${JSON.stringify(data)}\n\n`)
    .join('');
}

/** Spielt den Server vor: Stand je Schritt, ein Lauf mit Antwort, Einwilligung, Korrektur und Bestätigung. */
async function fakeOnboarding(page: Page, shared: { state: State; sent: unknown[] }) {
  await page.route('**/api/ai/onboarding/current', (route: Route) =>
    route.fulfill({ json: shared.state }),
  );
  await page.route(`**/api/ai/onboarding/${ID}`, (route: Route) =>
    route.fulfill({ json: shared.state }),
  );
  await page.route(`**/api/ai/onboarding/${ID}/messages`, async (route: Route) => {
    shared.sent.push(route.request().postDataJSON());
    const user = message('10', 'user', ANSWER);
    const streaming = message('11', 'assistant', '', { status: 'streaming', runId: RUN });
    shared.state = { ...shared.state, working: true, messages: [GREETING, user, streaming] };
    await route.fulfill({
      status: 202,
      json: {
        onboarding: shared.state,
        run: {
          conversationId: CONVERSATION,
          userMessageId: user.id,
          assistantMessageId: streaming.id,
          runId: RUN,
        },
        followUp: null,
      },
    });
  });
  await page.route(`**/api/ai/runs/${RUN}/events`, async (route: Route) => {
    // Nach dem Lauf: erkannte Angaben und die offene Einwilligung
    shared.state = {
      ...shared.state,
      working: false,
      questions: 1,
      remaining: 2,
      consent: 'open',
      pending: { kind: 'consent', field: 'limitations', chips: [] },
      fields: RECOGNIZED,
      messages: [GREETING, message('10', 'user', ANSWER), message('11', 'assistant', QUESTION)],
    };
    await route.fulfill({
      status: 200,
      headers: { 'Content-Type': 'text/event-stream', 'Cache-Control': 'no-cache' },
      body: sse([
        [1, 'token', { text: QUESTION }],
        [2, 'onboarding', { status: 'running' }],
        [3, 'done', { status: 'done' }],
      ]),
    });
  });
  await page.route(`**/api/ai/onboarding/${ID}/consent`, async (route: Route) => {
    shared.sent.push(route.request().postDataJSON());
    shared.state = {
      ...shared.state,
      consent: 'declined',
      pending: {
        kind: 'field',
        field: 'experience',
        chips: [
          { label: 'Einsteiger', value: 'beginner' },
          { label: 'Fortgeschritten', value: 'intermediate' },
        ],
      },
    };
    await route.fulfill({ json: { onboarding: shared.state, run: null, followUp: null } });
  });
  await page.route(`**/api/ai/onboarding/${ID}/enough`, async (route: Route) => {
    shared.state = {
      ...shared.state,
      status: 'summary',
      remaining: 0,
      pending: { kind: 'summary', field: null, chips: [] },
      fields: RECOGNIZED.map((entry) =>
        entry.field === 'experience' ? field('experience', 'assumed', 'beginner', true) : entry,
      ),
      assumptions: ['experience'],
    };
    await route.fulfill({ json: shared.state });
  });
  await page.route(`**/api/ai/onboarding/${ID}/fields/*`, async (route: Route) => {
    shared.sent.push(route.request().postDataJSON());
    shared.state = {
      ...shared.state,
      assumptions: [],
      fields: shared.state.fields.map((entry) =>
        entry.field === 'experience'
          ? field('experience', 'recognized', 'intermediate', true)
          : entry,
      ),
    };
    await route.fulfill({ json: shared.state });
  });
  await page.route(`**/api/ai/onboarding/${ID}/confirm`, async (route: Route) => {
    shared.state = { ...shared.state, status: 'confirmed', pending: null as never };
    await route.fulfill({
      json: { onboarding: shared.state, proposal: null, locationDetection: null },
    });
  });
}

test.describe('Erstgespräch (#112)', () => {
  test.use(signedIn);
  // Ohne Service Worker gelten die vorgespielten Antworten in allen Browsern (siehe admin.e2e.ts).
  test.use({ serviceWorkers: 'block' });

  test('führt mit Einwilligungskarte, Antwortvorschlägen und Korrektur zur Zusammenfassung', async ({
    page,
    browser,
  }, info) => {
    const shared = { state: BASE as State, sent: [] as unknown[] };
    await fakeOnboarding(page, shared);
    await page.goto('/onboarding');
    await expect(page.getByRole('heading', { level: 2, name: 'Dein erster Plan' })).toBeVisible();
    const messages = page.getByTestId('onboarding-messages');
    await expect(messages.getByText(GREETING.content)).toBeVisible();

    const input = page.getByTestId('onboarding-input');
    await input.fill(ANSWER);
    await input.press('Enter');
    await expect(messages.getByText(QUESTION)).toBeVisible();
    await expect(page.getByTestId('onboarding-understood')).toContainText('Verstanden:');
    expect(shared.sent[0]).toEqual({ text: ANSWER, chip: null });

    // Gesundheitsangaben: Karte statt Antwortvorschlägen
    const consent = page.getByTestId('onboarding-consent');
    await expect(consent).toBeVisible();
    await expect(page.getByRole('list', { name: 'Antwortvorschläge' })).toBeHidden();
    await consent.getByRole('button', { name: 'Nein, nicht speichern' }).click();
    expect(shared.sent[1]).toMatchObject({ granted: false });

    const chips = page.getByRole('list', { name: 'Antwortvorschläge' });
    await expect(chips.getByRole('button', { name: 'Einsteiger' })).toBeVisible();
    await expect(page.getByTestId('onboarding-progress')).toContainText('Noch etwa 2 Fragen');

    // Ab 600 px steht daneben, was der Trainer schon weiß
    const known = page.getByTestId('onboarding-known');
    if ((page.viewportSize()?.width ?? 0) >= 600) {
      await expect(known).toBeVisible();
      await expect(known.getByText('Muskelaufbau')).toBeVisible();
    } else {
      await expect(known).toBeHidden();
    }

    // Zweites Gerät setzt dasselbe Gespräch fort
    const other = await secondDevice(browser, info.project.use.storageState as string);
    const second = await other.newPage();
    await fakeOnboarding(second, shared);
    await second.goto('/onboarding');
    await expect(second.getByTestId('onboarding-messages').getByText(QUESTION)).toBeVisible();
    await other.close();

    // „Reicht so“ führt zur Zusammenfassung, eine Annahme wird korrigiert
    await chips.getByRole('button', { name: 'Reicht so, erstell den Plan' }).click();
    const summary = page.getByTestId('onboarding-summary');
    await expect(summary).toBeVisible();
    const experience = summary.locator('[data-field="experience"]');
    await expect(experience.getByText('Annahme')).toBeVisible();
    await experience.getByRole('button', { name: 'Erfahrung ändern' }).click();
    const sheet = page.getByRole('dialog');
    await sheet.getByRole('button', { name: 'Fortgeschritten' }).click();
    await sheet.getByTestId('onboarding-sheet-save').click();
    await expect(sheet).toBeHidden();
    await expect(experience.getByText('Annahme')).toBeHidden();
    expect(shared.sent.at(-1)).toEqual({ value: 'intermediate' });

    await page.getByTestId('onboarding-confirm').click();
    await expect(page.getByTestId('onboarding-result')).toBeVisible();
  });
});

test.describe('Formular statt Gespräch (#112)', () => {
  test('schreibt die Angaben offline und gleicht sie danach ab (Herkunft „Formular“)', async ({
    browser,
    browserName,
  }, info) => {
    test.skip(
      browserName !== 'chromium',
      'Offline-Emulation erfasst Service Worker nur in Chromium zuverlässig',
    );
    const { page, device } = await person(browser, info);
    await page.goto('/onboarding');
    await page.getByTestId('onboarding-form-link').click();
    await expect(page).toHaveURL(/\/onboarding\/form$/);

    await page.context().setOffline(true);
    await page.getByRole('button', { name: 'Kraft' }).click();
    await page.getByRole('button', { name: 'Weiter' }).click();
    await page.getByRole('button', { name: /Einsteiger/ }).click();
    await page.getByRole('button', { name: 'Weiter' }).click();
    await expect(page.getByText('Wie oft und wie lange möchtest du trainieren?')).toBeVisible();
    await page.getByRole('button', { name: 'Weiter' }).click();
    await page.getByRole('button', { name: 'Überspringen' }).click();
    await page.getByRole('button', { name: 'Nein, ich wähle selbst' }).click();
    await page.getByRole('button', { name: 'Weiter' }).click();
    await expect(page.getByTestId('onboarding-form-offline')).toBeVisible();

    await page.context().setOffline(false);
    // Nach dem Abgleich sieht ein zweites Gerät die Angaben mit Herkunft „Formular“
    await expect(page.getByTestId('onboarding-form-offline')).toBeHidden();
    const other = await device();
    const second = await other.newPage();
    await second.goto('/profile');
    await expect(second.getByTestId('profile-section-goal')).toContainText('Kraft');
    await expect(second.getByTestId('profile-section-goal')).toContainText('Aus dem Formular am');
    await other.close();
  });
});
