import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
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
import {
  PLAN_PROPOSAL_ENTITY,
  PROGRAM_ENTITY,
  PROGRAM_VERSION_ENTITY,
  PROPOSAL_CHANGE_ENTITY,
} from '../../core/program/program';
import { expectNoA11yViolations } from '../../../testing/a11y';
import { provideTestTranslations } from '../../../testing/translations';
import { ProgramHistory } from './history';

const OWNER = '11111111-1111-4111-8111-111111111111';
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
  const sync = vi.fn(() => Promise.resolve());
  const view = await render(ProgramHistory, {
    providers: [
      provideTestTranslations(),
      provideRouter([]),
      provideHttpClient(),
      provideHttpClientTesting(),
      { provide: INDEXED_DB, useValue: { indexedDB: factory, IDBKeyRange } },
      { provide: STORAGE_MANAGER, useValue: null },
      { provide: LOCAL_NOW, useValue: () => NOW },
      { provide: AccountService, useValue: { account: signal({ id: OWNER }) } },
      { provide: SyncService, useValue: { sync } },
    ],
  });
  const db = (await TestBed.inject(LocalStore).open(OWNER))!;
  return { view, db, http: TestBed.inject(HttpTestingController), sync };
}

async function seed(db: Awaited<ReturnType<typeof setup>>['db']) {
  await db.records(PROGRAM_ENTITY).put({
    id: 'prog',
    version: 1,
    name: 'Push Pull Beine',
    status: 'active',
    activeVersionId: 'v2',
    fieldClock: {},
  });
  await db.records(PROGRAM_VERSION_ENTITY).bulkPut([
    {
      id: 'v1',
      version: 2,
      programId: 'prog',
      number: 1,
      validFrom: '2026-10-01',
      endedAt: '2026-10-20T08:00:00Z',
      explanation: 'Drei Tage Ganzkörper.',
      origin: 'agent',
      restorable: true,
      days: [{ label: 'Tag A', weekday: 1, exercises: [{ exerciseId: 'e1', sets: 3 }] }],
      fieldClock: {},
    },
    {
      id: 'v2',
      version: 1,
      programId: 'prog',
      number: 2,
      validFrom: '2026-10-20',
      endedAt: null,
      explanation: 'Mehr Abwechslung beim Drücken.',
      origin: 'agent',
      proposalId: 'p2',
      restorable: true,
      days: [],
      fieldClock: {},
    },
  ]);
  await db.records(PLAN_PROPOSAL_ENTITY).put({
    id: 'p2',
    version: 3,
    status: 'accepted',
    trigger: 'performance',
    triggerRule: 'stagnation',
    kind: 'rebuild',
    startedAt: '2026-10-19T02:00:00Z',
    proposedVersion: {},
    fieldClock: {},
  });
  await db.records(PROPOSAL_CHANGE_ENTITY).put({
    id: 'c1',
    version: 2,
    proposalId: 'p2',
    position: 0,
    kind: 'exchange',
    dayIndex: 0,
    dayLabel: 'Tag A',
    oldExerciseId: 'e1',
    newExerciseId: 'e2',
    reason: 'stagnation',
    explanation: 'Kein Fortschritt seit drei Einheiten.',
    decision: 'accepted',
    fieldClock: {},
  });
}

describe('ProgramHistory', () => {
  it('zeigt alle Versionen mit Zeitraum, Herkunft, Anlass und Änderungen, auch ohne Server', async () => {
    const { db, view } = await setup();
    await seed(db);

    const entries = await screen.findAllByTestId('program-history-entry');
    expect(entries).toHaveLength(2);
    expect(entries[0].textContent).toContain('Version 2');
    expect(entries[0].textContent).toContain('Aktiv');
    // der Vorschlag kommt aus einer eigenen Live-Abfrage
    await waitFor(() => expect(entries[0].textContent).toContain('Trainer · Stagnation'));
    expect(entries[1].textContent).toContain('Version 1');
    expect(entries[1].textContent).toContain('bis');

    const detail = screen.getByTestId('program-history-detail');
    expect(detail.textContent).toContain('Mehr Abwechslung beim Drücken.');
    const change = await within(detail).findByTestId('program-history-change');
    expect(change.textContent).toContain('Kein Fortschritt seit drei Einheiten.');
    expect(change.textContent).toContain('übernommen');
    // die aktive Version lässt sich nicht „zurückholen“
    expect(screen.queryByTestId('program-history-revert')).toBeNull();
    await expectNoA11yViolations(view.container);
  });

  it('nennt vor der Rückkehr die Folgen und kehrt nach Bestätigung zurück', async () => {
    const { db, http, sync } = await setup();
    await seed(db);

    const entries = await screen.findAllByTestId('program-history-entry');
    fireEvent.click(entries[1]);
    expect((await screen.findByTestId('program-history-explanation')).textContent).toContain(
      'Drei Tage Ganzkörper.',
    );
    fireEvent.click(screen.getByTestId('program-history-revert'));

    http.expectOne({ method: 'GET', url: '/api/program/versions/v1/revert' }).flush({
      targetVersionId: 'v1',
      targetNumber: 1,
      days: 1,
      changedExercises: 3,
      applied: 2,
      notApplied: [],
    });
    const dialog = await screen.findByRole('dialog');
    expect(dialog.textContent).toContain('3 Übungen ändern sich.');
    expect(dialog.textContent).toContain('2 eigene Änderungen bleiben erhalten.');
    expect(dialog.textContent).toContain('Ein laufendes Training bleibt, wie es ist.');
    fireEvent.click(within(dialog).getByRole('button', { name: 'Zurückkehren' }));

    const post = await waitFor(() =>
      http.expectOne({ method: 'POST', url: '/api/program/versions/v1/revert' }),
    );
    post.flush({
      versionId: 'v3',
      number: 3,
      targetNumber: 1,
      changedExercises: 3,
      applied: 2,
      notApplied: [],
    });
    await waitFor(() => expect(sync).toHaveBeenCalled());
  });

  it('meldet eine Version vor dem Verlauf als nicht wiederherstellbar', async () => {
    const { db } = await setup();
    await seed(db);
    await db.records(PROGRAM_VERSION_ENTITY).update('v1', { restorable: false });

    const entries = await screen.findAllByTestId('program-history-entry');
    fireEvent.click(entries[1]);
    await screen.findByText(/lässt sich nicht zurückholen/);
    await waitFor(() =>
      expect(screen.getByTestId('program-history-revert').getAttribute('aria-disabled')).toBe(
        'true',
      ),
    );
  });
});
