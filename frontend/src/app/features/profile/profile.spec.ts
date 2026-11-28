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
  BODY_MEASUREMENT_ENTITY,
  FITNESS_PROFILE_ENTITY,
  HEALTH_CONSENT_ENTITY,
  LIMITATION_ENTITY,
  PROVENANCE_ENTITY,
  TRAINING_NOTE_ENTITY,
  bodyMeasurementId,
} from '../../core/profile/profile';
import { expectNoA11yViolations } from '../../../testing/a11y';
import { provideTestTranslations } from '../../../testing/translations';
import { Profile } from './profile';
import { parse } from './section-sheet';

const OWNER = '11111111-1111-4111-8111-111111111111';
const NOW = new Date('2026-11-27T12:00:00');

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
  const sync = { sync: vi.fn(() => Promise.resolve()) };
  const view = await render(Profile, {
    providers: [
      provideTestTranslations(),
      provideRouter([]),
      provideHttpClient(),
      provideHttpClientTesting(),
      { provide: INDEXED_DB, useValue: { indexedDB: factory, IDBKeyRange } },
      { provide: STORAGE_MANAGER, useValue: null },
      { provide: LOCAL_NOW, useValue: () => NOW },
      { provide: AccountService, useValue: { account: signal({ id: OWNER }) } },
      { provide: SyncService, useValue: sync },
    ],
  });
  const db = (await TestBed.inject(LocalStore).open(OWNER))!;
  return { view, db, sync };
}

const consent = (overrides: Record<string, unknown> = {}) => ({
  id: 'c1',
  version: 0,
  consentVersion: 1,
  grantedAt: '2026-11-02T09:00:00Z',
  revokedAt: null,
  fieldClock: {},
  ...overrides,
});

describe('Profile', () => {
  afterEach(() => {
    TestBed.resetTestingModule();
    vi.unstubAllGlobals();
  });

  it('shows every section, “not specified” and locks health data without consent', async () => {
    const { view, db } = await setup();
    await db.records(FITNESS_PROFILE_ENTITY).put({
      id: OWNER,
      version: 1,
      mainGoal: 'strength',
      daysPerWeek: 3,
      sessionMinutes: 60,
      preferredWeekdays: 1 + 4 + 16,
      fieldClock: {},
    });
    await db.records(PROVENANCE_ENTITY).put({
      id: 'p1',
      version: 0,
      section: 'availability',
      origin: 'conversation',
      recordedAt: '2026-11-12T18:00:00Z',
      quote: 'Drei Mal die Woche, je eine Stunde',
      fieldClock: {},
    });

    await waitFor(() =>
      expect(screen.getByTestId('profile-section-goal').textContent).toContain('Kraft'),
    );
    const availability = screen.getByTestId('profile-section-availability');
    expect(availability.textContent).toContain('3 × pro Woche, je 60 min');
    await waitFor(() => expect(within(availability).getByText('aus dem Gespräch')).toBeTruthy());
    expect(within(availability).getByTestId('profile-provenance').textContent).toContain(
      'Drei Mal die Woche, je eine Stunde',
    );
    expect(
      within(screen.getByTestId('profile-section-experience')).getByText('keine Angabe'),
    ).toBeTruthy();
    expect(
      within(screen.getByTestId('profile-section-limitations')).getByTestId('profile-locked'),
    ).toBeTruthy();
    expect(
      within(screen.getByTestId('profile-section-body')).getByTestId('profile-locked'),
    ).toBeTruthy();
    expect(screen.queryByTestId('profile-add-measurement')).toBeNull();
    const toggle = screen.getByRole('switch', {
      name: /Gesundheitsangaben verwenden/,
    }) as HTMLInputElement;
    expect(toggle.checked).toBe(false);
    expect(screen.getByText(/Gymprint stellt keine Diagnosen/)).toBeTruthy();
    await expectNoA11yViolations(view.container);
  });

  it('edits a section in a sheet and sends only the changed fields', async () => {
    const { db } = await setup();
    await db
      .records(FITNESS_PROFILE_ENTITY)
      .put({ id: OWNER, version: 1, mainGoal: 'strength', experience: 'beginner', fieldClock: {} });
    await waitFor(() =>
      expect(screen.getByTestId('profile-section-goal').textContent).toContain('Kraft'),
    );

    fireEvent.click(screen.getByRole('button', { name: 'Ziel bearbeiten' }));
    const dialog = await screen.findByRole('dialog');
    fireEvent.click(within(dialog).getAllByRole('button', { name: 'Ausdauer' })[1]!);
    fireEvent.click(within(dialog).getByTestId('profile-sheet-save'));

    await waitFor(() =>
      expect(screen.getByTestId('profile-section-goal').textContent).toContain(
        'Nebenziel: Ausdauer',
      ),
    );
    const outbox = await db.outbox.toArray();
    expect(outbox).toHaveLength(1);
    expect(outbox[0]).toMatchObject({
      entity: FITNESS_PROFILE_ENTITY,
      id: OWNER,
      op: 'UPDATE',
      patch: { secondaryGoal: 'endurance' },
    });
  });

  it('grants the consent online, then shows body data and its history', async () => {
    const { db, sync } = await setup();
    const http = TestBed.inject(HttpTestingController);
    await waitFor(() => screen.getByTestId('profile-consent'));

    fireEvent.click(screen.getByRole('switch', { name: /Gesundheitsangaben verwenden/ }));
    const request = http.expectOne('/api/profile/health-consent');
    expect(request.request.body).toEqual({ version: 1 });
    request.flush({
      id: 'c1',
      version: 0,
      currentVersion: 1,
      grantedAt: '2026-11-27T11:00:00Z',
      revokedAt: null,
      active: true,
    });
    await waitFor(() => expect(sync.sync).toHaveBeenCalled());
    // Der Abgleich bringt die Einwilligung und Messungen
    await db.records(HEALTH_CONSENT_ENTITY).put(consent());
    for (const [date, weightKg] of [
      ['2026-11-20', 82.5],
      ['2026-11-25', 81.8],
    ] as const)
      await db.records(BODY_MEASUREMENT_ENTITY).put({
        id: await bodyMeasurementId(OWNER, date),
        version: 0,
        date,
        weightKg,
        bodyFatPct: null,
        fieldClock: {},
      });

    await waitFor(() =>
      expect(screen.getByTestId('profile-section-body').textContent).toContain(
        '81,8 kg am 25. Nov.',
      ),
    );
    expect(screen.getByTestId('body-chart')).toBeTruthy();
    expect(screen.getByText(/Eingewilligt am 2\. Nov\./)).toBeTruthy();

    fireEvent.click(screen.getByTestId('profile-add-measurement'));
    const dialog = await screen.findByRole('dialog');
    fireEvent.input(within(dialog).getByTestId('profile-measurement-weight'), {
      target: { value: '80.4' },
    });
    fireEvent.click(within(dialog).getByTestId('profile-measurement-save'));
    await vi.waitFor(async () => expect(await db.outbox.count()).toBe(1));
    const [op] = await db.outbox.toArray();
    expect(op).toMatchObject({
      entity: BODY_MEASUREMENT_ENTITY,
      id: await bodyMeasurementId(OWNER, '2026-11-27'),
      op: 'CREATE',
      patch: { date: '2026-11-27', weightKg: 80.4, bodyFatPct: null },
    });
  });

  it('revokes offline-capable through the queue and can delete the health data too', async () => {
    const { db } = await setup();
    await db.records(HEALTH_CONSENT_ENTITY).put(consent());
    await db.records(LIMITATION_ENTITY).put({
      id: OWNER,
      version: 0,
      bodyAreas: ['knee_left'],
      avoidedMovements: [],
      note: null,
      activeSince: '2026-11-02',
      fieldClock: {},
    });
    await waitFor(() =>
      expect(screen.getByTestId('profile-section-limitations').textContent).toContain('Knie links'),
    );

    fireEvent.click(screen.getByRole('switch', { name: /Gesundheitsangaben verwenden/ }));
    const dialog = await screen.findByRole('dialog');
    fireEvent.click(within(dialog).getByTestId('profile-revoke-purge'));

    await waitFor(() =>
      expect(
        within(screen.getByTestId('profile-section-limitations')).getByTestId('profile-locked'),
      ).toBeTruthy(),
    );
    expect(screen.getByTestId('profile-section-limitations').textContent).not.toContain(
      'Knie links',
    );
    const [op] = await db.outbox.toArray();
    expect(op).toMatchObject({
      entity: HEALTH_CONSENT_ENTITY,
      id: 'c1',
      op: 'UPDATE',
      patch: { revoked: true, purge: true },
    });
  });

  it('adds and pauses notes for the coach', async () => {
    const { db } = await setup();
    await waitFor(() => screen.getByTestId('profile-section-notes'));
    fireEvent.click(screen.getByRole('button', { name: 'Notizen bearbeiten' }));
    const dialog = await screen.findByRole('dialog');
    fireEvent.input(within(dialog).getByTestId('profile-note-new'), {
      target: { value: ' Hindernislauf im Mai ' },
    });
    fireEvent.click(within(dialog).getByTestId('profile-note-add'));
    await vi.waitFor(async () => expect(await db.records(TRAINING_NOTE_ENTITY).count()).toBe(1));
    const note = (await db.records(TRAINING_NOTE_ENTITY).toArray())[0]!;
    expect(note['text']).toBe('Hindernislauf im Mai');
    await waitFor(() => within(dialog).getByRole('switch', { name: 'Für den Trainer verwenden' }));
    fireEvent.click(within(dialog).getByRole('switch', { name: 'Für den Trainer verwenden' }));
    await waitFor(() =>
      expect(screen.getByTestId('profile-section-notes').textContent).toContain(
        'Hindernislauf im Mai (pausiert)',
      ),
    );
  });

  it('parses optional numbers', () => {
    expect(parse('', 1, 7)).toBeNull();
    expect(parse(' 4 ', 1, 7)).toBe(4);
    expect(parse('8', 1, 7)).toBeUndefined();
    expect(parse('2.5', 1, 7)).toBeUndefined();
    expect(parse('80,5', 0, 400, true)).toBe(80.5);
  });
});
