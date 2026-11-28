import { provideHttpClient } from '@angular/common/http';
import { provideHttpClientTesting } from '@angular/common/http/testing';
import { signal } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { fireEvent, render, screen, waitFor, within } from '@testing-library/angular';
import { Dexie } from 'dexie';
import { IDBFactory, IDBKeyRange } from 'fake-indexeddb';

import { AccountService } from '../../core/auth/account.service';
import {
  INDEXED_DB,
  LOCAL_NOW,
  LocalStore,
  STORAGE_MANAGER,
} from '../../core/offline/local-store.service';
import { SyncService } from '../../core/offline/sync.service';
import { PLAN_ENTITY } from '../../core/plans/plan';
import {
  PROGRAM_DAY_ENTITY,
  PROGRAM_ENTITY,
  PROGRAM_SETTINGS_ENTITY,
  PROGRAM_VERSION_ENTITY,
  SCHEDULE_OVERRIDE_ENTITY,
  scheduleOverrideId,
} from '../../core/program/program';
import { WORKOUT_SESSION_ENTITY } from '../../core/workout/workout';
import { expectNoA11yViolations } from '../../../testing/a11y';
import { provideTestTranslations } from '../../../testing/translations';
import { Program } from './program';

const OWNER = '11111111-1111-4111-8111-111111111111';
/** Dienstag, 24. November 2026 */
const NOW = new Date('2026-11-24T12:00:00');

async function setup() {
  vi.stubGlobal('matchMedia', (query: string) => ({
    matches: false,
    media: query,
    addListener: vi.fn(),
    removeListener: vi.fn(),
    addEventListener: vi.fn(),
    removeEventListener: vi.fn(),
  }));
  const factory = new IDBFactory();
  Object.assign(Dexie.dependencies, { indexedDB: factory, IDBKeyRange });
  const view = await render(Program, {
    providers: [
      provideTestTranslations(),
      provideRouter([]),
      provideHttpClient(),
      provideHttpClientTesting(),
      { provide: INDEXED_DB, useValue: { indexedDB: factory, IDBKeyRange } },
      { provide: STORAGE_MANAGER, useValue: null },
      { provide: LOCAL_NOW, useValue: () => NOW },
      { provide: AccountService, useValue: { account: signal({ id: OWNER }) } },
      { provide: SyncService, useValue: { sync: vi.fn(() => Promise.resolve()) } },
    ],
  });
  const db = (await TestBed.inject(LocalStore).open(OWNER))!;
  return { view, db };
}

const plan = (id: string, name: string) => ({
  id,
  version: 1,
  name,
  origin: 'ai_program',
  tags: [],
  archived: false,
  exercises: [
    { id: `${id}-1`, exerciseId: 'e1', sets: [{ reps: 8, restSeconds: 90 }] },
    { id: `${id}-2`, exerciseId: 'e2', sets: [{ reps: 8, restSeconds: 90 }] },
  ],
  fieldClock: {},
});

async function seedProgram(db: Awaited<ReturnType<typeof setup>>['db']) {
  await db
    .records(PLAN_ENTITY)
    .bulkPut([plan('pa', 'Push'), plan('pb', 'Pull'), plan('pc', 'Beine')]);
  await db.records(PROGRAM_ENTITY).put({
    id: 'prog',
    version: 1,
    name: 'Push Pull Beine',
    status: 'active',
    activeVersionId: 'v2',
    fieldClock: {},
  });
  await db.records(PROGRAM_VERSION_ENTITY).put({
    id: 'v2',
    version: 1,
    programId: 'prog',
    number: 2,
    validFrom: '2026-10-20',
    explanation: 'Drei Tage pro Woche, jeder Muskel einmal.',
    fieldClock: {},
  });
  await db.records(PROGRAM_DAY_ENTITY).bulkPut([
    {
      id: 'da',
      version: 1,
      versionId: 'v2',
      planId: 'pa',
      label: 'Tag A',
      weekday: 1,
      position: 0,
      fieldClock: {},
    },
    {
      id: 'db',
      version: 1,
      versionId: 'v2',
      planId: 'pb',
      label: 'Tag B',
      weekday: 3,
      position: 1,
      fieldClock: {},
    },
    {
      id: 'dc',
      version: 1,
      versionId: 'v2',
      planId: 'pc',
      label: 'Tag C',
      weekday: 5,
      position: 2,
      fieldClock: {},
    },
  ]);
  await db
    .records(PROGRAM_SETTINGS_ENTITY)
    .put({ id: OWNER, version: 1, autoUpdate: true, fieldClock: {} });
  // Montag: Tag A erledigt
  await db.records(WORKOUT_SESSION_ENTITY).put({
    id: 's1',
    version: 1,
    planId: 'pa',
    programDayId: 'da',
    startedAt: '2026-11-23T17:00:00',
    endedAt: new Date('2026-11-23T18:00:00').toISOString(),
    exercises: [],
    fieldClock: {},
  });
}

describe('Program', () => {
  afterEach(() => {
    TestBed.resetTestingModule();
    vi.unstubAllGlobals();
  });

  it('offers the coach without a program', async () => {
    const { view } = await setup();
    await waitFor(() => screen.getByTestId('program-empty'));
    expect(screen.getByRole('heading', { name: 'Noch kein Programm' })).toBeTruthy();
    expect(screen.getByRole('button', { name: 'Programm erstellen lassen' })).toBeTruthy();
    await expectNoA11yViolations(view.container);
  });

  it('shows version, week and day B as next after day A (acceptance criterion 21)', async () => {
    const { view, db } = await setup();
    await seedProgram(db);
    await waitFor(() => screen.getByTestId('program-name'));
    expect(screen.getByTestId('program-name').textContent).toContain('Push Pull Beine');
    expect(screen.getByTestId('program-version').textContent).toContain('Version 2');
    await waitFor(() =>
      expect(screen.getByTestId('program-progress').textContent).toContain('1 von 3'),
    );

    const strip = screen.getAllByTestId('program-strip-day');
    expect(strip).toHaveLength(7);
    expect(strip[0]!.getAttribute('data-state')).toBe('done');
    expect(strip[0]!.textContent).toContain('Tag A erledigt');
    expect(strip[1]!.getAttribute('aria-current')).toBe('date');
    expect(strip[2]!.getAttribute('data-state')).toBe('planned');

    const due = screen.getAllByTestId('program-day').find((card) => card.getAttribute('data-due'));
    expect(due?.textContent).toContain('Tag B');
    expect(within(due!).getByTestId('program-due').textContent).toContain('Als Nächstes');
    expect(
      within(due!).getByRole('link', { name: 'Tag B starten' }).getAttribute('href'),
    ).toContain('day=db');
    await expectNoA11yViolations(view.container);
  });

  it('moves day B to Thursday only this week through the queue', async () => {
    const { db } = await setup();
    await seedProgram(db);
    await waitFor(() => screen.getByRole('button', { name: 'Tag B verschieben' }));
    fireEvent.click(screen.getByRole('button', { name: 'Tag B verschieben' }));
    const dialog = await screen.findByRole('dialog');
    fireEvent.click(
      within(within(dialog).getByTestId('program-move-target')).getByRole('radio', { name: /Do/ }),
    );
    fireEvent.click(within(dialog).getByTestId('program-move-save'));

    const id = await scheduleOverrideId(OWNER, 'db', '2026-11-23');
    await vi.waitFor(async () => {
      const outbox = await db.outbox.toArray();
      expect(outbox).toHaveLength(1);
      expect(outbox[0]).toMatchObject({
        entity: SCHEDULE_OVERRIDE_ENTITY,
        id,
        op: 'CREATE',
        patch: {
          programDayId: 'db',
          weekStart: '2026-11-23',
          kind: 'moved',
          newDate: '2026-11-26',
        },
      });
    });
    await waitFor(() =>
      expect(screen.getAllByTestId('program-strip-day')[2]!.getAttribute('data-state')).toBe(
        'moved',
      ),
    );
    expect(screen.getAllByTestId('program-strip-day')[3]!.getAttribute('data-state')).toBe(
      'planned',
    );
  });

  it('changes the weekday permanently and switches the automatic update off', async () => {
    const { db } = await setup();
    await seedProgram(db);
    await waitFor(() => screen.getByRole('button', { name: 'Tag C verschieben' }));
    fireEvent.click(screen.getByRole('button', { name: 'Tag C verschieben' }));
    const dialog = await screen.findByRole('dialog');
    fireEvent.click(
      within(within(dialog).getByTestId('program-move-target')).getByRole('radio', { name: /Sa/ }),
    );
    fireEvent.click(
      within(within(dialog).getByTestId('program-move-scope')).getByRole('radio', {
        name: 'Dauerhaft',
      }),
    );
    fireEvent.click(within(dialog).getByTestId('program-move-save'));
    await vi.waitFor(async () =>
      expect(await db.outbox.toArray()).toEqual([
        expect.objectContaining({
          entity: PROGRAM_DAY_ENTITY,
          id: 'dc',
          op: 'UPDATE',
          patch: { weekday: 6 },
        }),
      ]),
    );

    fireEvent.click(within(screen.getByTestId('program-auto')).getByRole('switch'));
    await vi.waitFor(async () =>
      expect((await db.outbox.toArray()).at(-1)).toMatchObject({
        entity: PROGRAM_SETTINGS_ENTITY,
        id: OWNER,
        patch: { autoUpdate: false },
      }),
    );
  });

  it('shows the last nightly decision and blocks the update after ten requests (acceptance criterion 25)', async () => {
    const { db, view } = await setup();
    await seedProgram(db);
    await db.records(PROGRAM_SETTINGS_ENTITY).put({
      id: OWNER,
      version: 2,
      autoUpdate: true,
      lastDecisionOutcome: 'none',
      lastDecision: 'Deine Werte steigen noch, das Programm passt.',
      lastDecisionSignals: 'long_unchanged',
      lastDecisionAt: '2026-11-24T02:10:00Z',
      manualTriggers: 3,
      manualTriggersOn: '2026-11-24',
      fieldClock: {},
    });
    const last = await screen.findByTestId('program-last-decision');
    await waitFor(() => expect(last.textContent).toContain('Keine Veränderung nötig'));
    expect(last.textContent).toContain('Deine Werte steigen noch, das Programm passt.');
    await waitFor(() =>
      expect(screen.getByTestId('program-update-left').textContent).toContain(
        'noch 7 von 10 heute',
      ),
    );
    expect(screen.getByTestId('program-update-now').getAttribute('aria-disabled')).not.toBe('true');

    await db.records(PROGRAM_SETTINGS_ENTITY).update(OWNER, { manualTriggers: 10 });
    await waitFor(() =>
      expect(screen.getByTestId('program-update-left').textContent).toContain(
        'Heute schon 10-mal angefordert. Ab Mitternacht wieder möglich.',
      ),
    );
    expect(screen.getByTestId('program-update-now').getAttribute('aria-disabled')).toBe('true');
    // am nächsten Tag zählt der Zähler nicht mehr
    await db.records(PROGRAM_SETTINGS_ENTITY).update(OWNER, { manualTriggersOn: '2026-11-23' });
    await waitFor(() =>
      expect(screen.getByTestId('program-update-left').textContent).toContain(
        'noch 10 von 10 heute',
      ),
    );
    await expectNoA11yViolations(view.container);
  });

  it('swaps two days permanently when the target weekday belongs to another day', async () => {
    const { db } = await setup();
    await seedProgram(db);
    await waitFor(() => screen.getByRole('button', { name: 'Tag C verschieben' }));
    fireEvent.click(screen.getByRole('button', { name: 'Tag C verschieben' }));
    const dialog = await screen.findByRole('dialog');
    fireEvent.click(
      within(within(dialog).getByTestId('program-move-target')).getByRole('radio', { name: /Mi/ }),
    );
    fireEvent.click(
      within(within(dialog).getByTestId('program-move-scope')).getByRole('radio', {
        name: 'Dauerhaft',
      }),
    );
    expect(within(dialog).getByTestId('program-move-swap')).toBeTruthy();
    fireEvent.click(within(dialog).getByTestId('program-move-save'));
    await vi.waitFor(async () =>
      expect(await db.outbox.toArray()).toEqual([
        expect.objectContaining({
          entity: PROGRAM_DAY_ENTITY,
          id: 'dc',
          op: 'UPDATE',
          patch: { weekday: 3 },
        }),
        expect.objectContaining({
          entity: PROGRAM_DAY_ENTITY,
          id: 'db',
          op: 'UPDATE',
          patch: { weekday: 5 },
        }),
      ]),
    );
  });
});
