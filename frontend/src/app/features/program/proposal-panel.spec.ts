import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { signal } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { Router, provideRouter } from '@angular/router';
import { fireEvent, render, screen, waitFor } from '@testing-library/angular';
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
import { PLAN_PROPOSAL_ENTITY, currentProposal, toProposal } from '../../core/program/program';
import { ProgramService } from '../../core/program/program.service';
import { FITNESS_PROFILE_ENTITY } from '../../core/profile/profile';
import { ProfileService } from '../../core/profile/profile.service';
import { expectNoA11yViolations } from '../../../testing/a11y';
import { provideTestTranslations } from '../../../testing/translations';
import { ToastService } from '../../shared/ui/toast/toast.service';
import { ProgramProposalPanel } from './proposal-panel';

const OWNER = '11111111-1111-4111-8111-111111111111';
const NOW = new Date('2026-11-24T12:00:00Z');

async function setup(options: { profile?: boolean } = {}) {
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
  const view = await render(ProgramProposalPanel, {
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
  if (options.profile !== false) {
    // Pflichtangaben im Profil; ohne sie führt „Programm erstellen lassen“ ins Erstgespräch (#112)
    await db.records(FITNESS_PROFILE_ENTITY).put({
      id: OWNER,
      mainGoal: 'hypertrophy',
      experience: 'beginner',
      daysPerWeek: 3,
      sessionMinutes: 60,
      fieldClock: {},
    } as never);
    const profiles = TestBed.inject(ProfileService);
    await waitFor(() => expect(profiles.profile()?.mainGoal).toBe('hypertrophy'));
  }
  const navigate = vi.spyOn(TestBed.inject(Router), 'navigateByUrl').mockResolvedValue(true);
  return { view, db, sync, navigate, http: TestBed.inject(HttpTestingController) };
}

const proposal = (id: string, status: string, extra: Record<string, unknown> = {}) => ({
  id,
  status,
  trigger: 'initial',
  kind: 'new',
  gymId: null,
  startedAt: '2026-11-24T11:00:00Z',
  validUntil: '2026-12-08T11:00:00Z',
  explanation: null,
  failureReason: null,
  proposedVersion: {},
  fieldClock: {},
  ...extra,
});

describe('currentProposal', () => {
  const now = Date.parse('2026-11-24T12:00:00Z');
  const of = (records: Record<string, unknown>[]) =>
    records.map((r) => toProposal(r as never)!).filter((p) => p !== null);

  it('prefers the running, then the valid open, then a failed last one', () => {
    expect(currentProposal(of([proposal('a', 'open'), proposal('b', 'generating')]), now)?.id).toBe(
      'b',
    );
    expect(
      currentProposal(
        of([
          proposal('a', 'open', { validUntil: '2026-11-20T00:00:00Z' }),
          proposal('b', 'superseded'),
        ]),
        now,
      ),
    ).toBeNull();
    expect(
      currentProposal(
        of([
          proposal('a', 'superseded', { startedAt: '2026-11-20T00:00:00Z' }),
          proposal('b', 'failed', { startedAt: '2026-11-24T00:00:00Z' }),
        ]),
        now,
      )?.id,
    ).toBe('b');
    expect(currentProposal(of([proposal('a', 'accepted')]), now)).toBeNull();
  });
});

describe('ProgramProposalPanel', () => {
  afterEach(() => {
    TestBed.resetTestingModule();
    vi.unstubAllGlobals();
  });

  it('asks for the gym and requests a proposal', async () => {
    const { view, http, sync } = await setup();
    fireEvent.click(await screen.findByRole('button', { name: 'Programm erstellen lassen' }));
    http.expectOne('/api/program/proposals/gyms').flush({
      options: [
        { gymId: 'g1', name: 'Studio Mitte', city: 'Berlin', source: 'provider' },
        { gymId: 'g2', name: 'Garage', city: null, source: 'home' },
      ],
      defaultGymId: 'g1',
    });
    const first = await screen.findByRole('radio', { name: /Studio Mitte/ });
    expect((first as HTMLInputElement).checked).toBe(true);
    fireEvent.click(screen.getByRole('radio', { name: 'Ohne Gym' }));
    expect(screen.getByTestId('program-proposal-none-hint').textContent).toContain(
      'verbreiteten Geräten',
    );
    fireEvent.click(screen.getByRole('radio', { name: /Garage/ }));
    await expectNoA11yViolations(document.body);
    fireEvent.click(screen.getByRole('button', { name: 'Erstellen lassen' }));
    const request = await waitFor(() => http.expectOne('/api/program/proposals'));
    expect(request.request.method).toBe('POST');
    expect(request.request.body).toEqual({
      gymId: 'g2',
      withoutGym: false,
      source: 'initial',
      feedback: null,
    });
    request.flush({ proposalId: 'p1', status: 'generating', trigger: 'initial', created: true });
    await waitFor(() => expect(sync).toHaveBeenCalled());
    view.fixture.destroy();
  });

  it('leads to the first-plan conversation while the profile lacks required answers (#112)', async () => {
    const { http, navigate } = await setup({ profile: false });
    fireEvent.click(await screen.findByRole('button', { name: 'Programm erstellen lassen' }));
    await waitFor(() => expect(navigate).toHaveBeenCalledWith('/onboarding'));
    http.expectNone('/api/program/proposals/gyms');
  });

  it('shows a hint when the daily limit is reached', async () => {
    const { http } = await setup();
    const show = vi.spyOn(TestBed.inject(ToastService), 'show');
    fireEvent.click(await screen.findByRole('button', { name: 'Programm erstellen lassen' }));
    http.expectOne('/api/program/proposals/gyms').flush({ options: [], defaultGymId: null });
    fireEvent.click(await screen.findByRole('button', { name: 'Erstellen lassen' }));
    (await waitFor(() => http.expectOne('/api/program/proposals'))).flush(
      { errorKey: 'error.program.proposalLimit' },
      { status: 429, statusText: 'Too Many' },
    );
    await waitFor(() =>
      expect(show).toHaveBeenCalledWith(
        'Für heute kannst du keinen weiteren Programmvorschlag anfordern.',
      ),
    );
  });

  it('shows the running proposal', async () => {
    const { view, db } = await setup();
    await db.records(PLAN_PROPOSAL_ENTITY).put(proposal('p1', 'generating'));
    expect(await screen.findByRole('heading', { name: 'Wird erstellt …' })).toBeTruthy();
    expect(screen.getByRole('status')).toBeTruthy();
    await expectNoA11yViolations(view.container);
  });

  it('starts watching when a running proposal arrives after the first render', async () => {
    const { db } = await setup();
    const watch = vi
      .spyOn(TestBed.inject(ProgramService), 'watchProposal')
      .mockImplementation(() => undefined);
    expect(watch).not.toHaveBeenCalled();
    // z. B. aus dem Chat angefordert: der Vorschlag kommt erst mit dem nächsten Abgleich
    await db.records(PLAN_PROPOSAL_ENTITY).put(proposal('p1', 'generating'));
    await waitFor(() => expect(watch).toHaveBeenCalled());
  });

  it('shows the finished proposal with a summary and a link to the review', async () => {
    const { view, db } = await setup();
    await db.records(PLAN_PROPOSAL_ENTITY).put(
      proposal('p1', 'open', {
        explanation: 'Drei Ganzkörpertage passen zu deinem Ziel.',
        proposedVersion: {
          name: 'Ganzkörper',
          gymChecked: true,
          days: [
            { label: 'Ganzkörper A', weekday: 1, exercises: [{}, {}, {}] },
            { label: 'Ganzkörper B', weekday: 3, exercises: [{}, {}] },
          ],
        },
      }),
    );
    expect(await screen.findByRole('heading', { name: 'Neuer Plan vorgeschlagen' })).toBeTruthy();
    expect(screen.getByText('Drei Ganzkörpertage passen zu deinem Ziel.')).toBeTruthy();
    expect(screen.getByTestId('program-proposal-summary').textContent).toContain(
      '2 Trainingstage · Noch 14 Tage gültig',
    );
    expect(screen.getByRole('link', { name: 'Ansehen' }).getAttribute('href')).toBe(
      '/program/proposal',
    );
    await expectNoA11yViolations(view.container);
  });

  it('offers a retry after a failure', async () => {
    const { view, db } = await setup();
    await db
      .records(PLAN_PROPOSAL_ENTITY)
      .put(proposal('p1', 'failed', { failureReason: 'invalid_output' }));
    expect(await screen.findByRole('button', { name: 'Erneut versuchen' })).toBeTruthy();
    await expectNoA11yViolations(view.container);
  });
});
