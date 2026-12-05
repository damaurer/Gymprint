import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { signal } from '@angular/core';
import { TestBed } from '@angular/core/testing';

import { ExerciseLibraryService } from '../exercises/exercise-library.service';
import { LocalStore } from '../offline/local-store.service';
import { SyncService } from '../offline/sync.service';
import { ToastService } from '../../shared/ui/toast/toast.service';
import { provideTestTranslations } from '../../../testing/translations';
import { CoachService } from './coach.service';
import type { ExerciseProposalRecord } from './exercise-proposal';
import { EXERCISE_PROPOSAL_ACTION, ExerciseProposalService } from './exercise-proposal.service';

const OPEN: ExerciseProposalRecord = {
  id: 'p1',
  messageId: 'm1',
  status: 'open',
  createdAt: '2026-11-27T10:00:00Z',
  expiresAt: '2999-01-01T00:00:00Z',
  exerciseId: null,
  exercise: { nameDe: 'Jefferson Curl' },
  sourceLinks: [],
};

function setup(records: ExerciseProposalRecord[]) {
  const mirror = signal(records);
  const coach = { requireAction: vi.fn(), resolveAction: vi.fn() };
  const sync = { sync: vi.fn(async () => undefined) };
  const library = { refresh: vi.fn(async () => ({})) };
  TestBed.configureTestingModule({
    providers: [
      provideHttpClient(),
      provideHttpClientTesting(),
      provideTestTranslations(),
      { provide: LocalStore, useValue: { live: () => mirror } },
      { provide: CoachService, useValue: coach },
      { provide: SyncService, useValue: sync },
      { provide: ExerciseLibraryService, useValue: library },
    ],
  });
  const service = TestBed.inject(ExerciseProposalService);
  TestBed.tick();
  return {
    service,
    mirror,
    coach,
    sync,
    library,
    http: TestBed.inject(HttpTestingController),
    toasts: vi.spyOn(TestBed.inject(ToastService), 'show'),
  };
}

describe('ExerciseProposalService (#102)', () => {
  it('reports "action needed" while a proposal is open and withdraws it afterwards', () => {
    const { coach, mirror } = setup([OPEN, { ...OPEN, id: 'p2', status: 'discarded' }]);
    expect(coach.requireAction).toHaveBeenCalledWith(EXERCISE_PROPOSAL_ACTION, {
      reason: 'coach.proposal.reason',
      target: '/coach',
    });
    mirror.set([{ ...OPEN, status: 'accepted' }]);
    TestBed.tick();
    expect(coach.resolveAction).toHaveBeenCalledWith(EXERCISE_PROPOSAL_ACTION);
  });

  it('counts an open proposal past its expiry as expired', () => {
    const { service, coach } = setup([{ ...OPEN, expiresAt: '2000-01-01T00:00:00Z' }]);
    expect(service.byMessage().get('m1')?.[0].status).toBe('expired');
    expect(service.open()).toEqual([]);
    expect(coach.requireAction).not.toHaveBeenCalled();
  });

  it('accepts on the server, then fetches the changes and the library', async () => {
    const { service, http, sync, library, toasts } = setup([OPEN]);
    const accepted = service.accept('p1');
    expect(service.busy().has('p1')).toBe(true);
    http
      .expectOne({ method: 'POST', url: '/api/ai/exercise-proposals/p1/accept' })
      .flush({ exerciseId: 'x1', created: true });
    expect(await accepted).toEqual({ exerciseId: 'x1', created: true });
    expect(sync.sync).toHaveBeenCalled();
    expect(library.refresh).toHaveBeenCalledWith({ force: true });
    expect(toasts).toHaveBeenCalledWith('Übung übernommen. Du findest sie in der Bibliothek.');
    expect(service.busy().has('p1')).toBe(false);
  });

  it('names a proposal that another device already decided', async () => {
    const { service, http, sync, toasts } = setup([OPEN]);
    const accepted = service.accept('p1');
    http
      .expectOne('/api/ai/exercise-proposals/p1/accept')
      .flush(
        { errorKey: 'error.ai.proposalClosed', status: 'discarded' },
        { status: 409, statusText: 'Conflict' },
      );
    expect(await accepted).toBeNull();
    expect(toasts).toHaveBeenCalledWith('Die Vorschau ist schon entschieden oder abgelaufen.');
    expect(sync.sync).toHaveBeenCalled();
  });

  it('discards on the server', async () => {
    const { service, http } = setup([OPEN]);
    const discarded = service.discard('p1');
    http.expectOne({ method: 'POST', url: '/api/ai/exercise-proposals/p1/discard' }).flush(null);
    expect(await discarded).toBe(true);
  });
});
