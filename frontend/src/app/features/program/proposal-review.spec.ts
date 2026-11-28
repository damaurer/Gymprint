import { signal } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { Router, provideRouter } from '@angular/router';
import { fireEvent, render, screen, waitFor, within } from '@testing-library/angular';

import { ExerciseLibraryService } from '../../core/exercises/exercise-library.service';
import { ConnectivityService } from '../../core/offline/connectivity.service';
import { PlanService } from '../../core/plans/plan.service';
import type { PlanProposal } from '../../core/program/program';
import { ProgramService } from '../../core/program/program.service';
import { type ProposalChangeRecord, proposedDays } from '../../core/program/proposal-review';
import { expectNoA11yViolations } from '../../../testing/a11y';
import { provideTestTranslations } from '../../../testing/translations';
import { ConfirmService } from '../../shared/ui/confirm/confirm';
import { SheetService } from '../../shared/ui/sheet/sheet.service';
import { ToastService } from '../../shared/ui/toast/toast.service';
import { ProgramProposalReview } from './proposal-review';

const NOW = new Date('2026-11-24T12:00:00Z');

const proposal: PlanProposal = {
  id: 'p1',
  status: 'open',
  trigger: 'stagnation',
  kind: 'intensity',
  gymId: null,
  validUntil: '2026-12-08T11:00:00Z',
  explanation: 'Beine stagnieren seit drei Wochen.',
  failureReason: null,
  startedAt: '2026-11-24T11:00:00Z',
  name: 'Ganzkörper',
  gymChecked: true,
  days: [],
  proposedDays: proposedDays({
    days: [
      {
        index: 0,
        programDayId: 'd1',
        planId: 'plan-a',
        label: 'Tag A',
        exercises: [
          { exerciseId: 'hack', sets: 3, reps: 10, previousExerciseId: 'press' },
          {
            exerciseId: 'squat',
            sets: 3,
            reps: 5,
            targetWeightKg: 102.5,
            previousExerciseId: 'squat',
          },
          { exerciseId: 'calf', sets: 1, reps: 15, previousExerciseId: 'calf' },
        ],
      },
      { index: 1, programDayId: 'd2', planId: 'plan-b', label: 'Tag B', exercises: [] },
    ],
  }),
};

const change = (id: string, position: number, extra: Partial<ProposalChangeRecord>) =>
  ({
    id,
    proposalId: 'p1',
    position,
    kind: 'exchange',
    dayIndex: 0,
    dayLabel: 'Tag A',
    slotKey: null,
    oldExerciseId: null,
    newExerciseId: null,
    reason: 'stagnation',
    explanation: 'Neuer Reiz.',
    decision: 'open',
    ...extra,
  }) as ProposalChangeRecord;

const changes = [
  change('c1', 0, { oldExerciseId: 'press', newExerciseId: 'hack' }),
  change('c2', 1, { kind: 'intensity', oldExerciseId: 'squat', newExerciseId: 'squat' }),
];

async function setup(options: { offline?: boolean; open?: PlanProposal | null } = {}) {
  vi.stubGlobal('matchMedia', (query: string) => ({
    matches: false,
    media: query,
    addListener: vi.fn(),
    removeListener: vi.fn(),
    addEventListener: vi.fn(),
    removeEventListener: vi.fn(),
  }));
  const programs = {
    openProposal: signal(options.open === undefined ? proposal : options.open),
    proposal: signal(null),
    openChanges: signal(changes),
    now: signal(NOW),
    acceptProposal: vi.fn(),
    rejectProposal: vi.fn(),
    askAboutProposal: vi.fn(),
  };
  const sheets = { open: vi.fn() };
  const confirm = { confirm: vi.fn() };
  const toasts = { show: vi.fn() };
  const view = await render(ProgramProposalReview, {
    providers: [
      provideTestTranslations(),
      provideRouter([]),
      { provide: ProgramService, useValue: programs },
      { provide: SheetService, useValue: sheets },
      { provide: ConfirmService, useValue: confirm },
      { provide: ToastService, useValue: toasts },
      {
        provide: ConnectivityService,
        useValue: { offline: signal(options.offline ?? false), online: signal(!options.offline) },
      },
      {
        provide: ExerciseLibraryService,
        useValue: {
          exercises: () => [
            { id: 'press', nameDe: 'Beinpresse', nameEn: 'Leg press' },
            { id: 'hack', nameDe: 'Hackenschmidt', nameEn: 'Hack squat' },
            { id: 'squat', nameDe: 'Kniebeuge', nameEn: 'Squat' },
            { id: 'calf', nameDe: 'Wadenheben', nameEn: 'Calf raise' },
          ],
        },
      },
      {
        provide: PlanService,
        useValue: {
          plans: signal([
            {
              id: 'plan-a',
              name: 'A',
              tags: [],
              origin: 'ai_program',
              archived: false,
              exercises: [
                { id: 'e1', exerciseId: 'press', sets: [{ reps: 10, weightKg: 150 }] },
                { id: 'e2', exerciseId: 'squat', sets: [{ reps: 5, weightKg: 100 }] },
                { id: 'e3', exerciseId: 'calf', sets: [{ reps: 15 }] },
              ],
            },
          ]),
        },
      },
    ],
  });
  const router = TestBed.inject(Router);
  vi.spyOn(router, 'navigateByUrl').mockResolvedValue(true);
  return { view, programs, sheets, confirm, toasts, router };
}

describe('ProgramProposalReview', () => {
  it('shows the comparison per day with reason and counts', async () => {
    const { view } = await setup();
    expect(screen.getByRole('heading', { level: 2, name: 'Intensität angepasst' })).toBeTruthy();
    expect(screen.getByText('Noch 14 Tage gültig')).toBeTruthy();
    expect(screen.getByTestId('proposal-counts').textContent).toContain('1 ersetzt');
    expect(screen.getByTestId('proposal-counts').textContent).toContain('1 unverändert');
    const tabs = screen.getAllByRole('tab');
    expect(tabs.map((tab) => tab.getAttribute('aria-selected'))).toEqual(['true', 'false']);
    const cards = screen.getAllByTestId('proposal-change');
    expect(cards).toHaveLength(2);
    expect(within(cards[0]).getByText('Beinpresse')).toBeTruthy();
    expect(within(cards[0]).getByText('Hackenschmidt')).toBeTruthy();
    expect(within(cards[0]).getByText('Stagnation')).toBeTruthy();
    expect(cards[1].getAttribute('aria-label')).toContain('Angepasst: erhöht');
    await expectNoA11yViolations(view.container);
  });

  it('switches the choice with space and accepts only the taken changes', async () => {
    const { programs, toasts, router } = await setup();
    programs.acceptProposal.mockResolvedValue({ ok: true, result: {} });
    const [first, second] = screen.getAllByTestId('proposal-change');
    first.focus();
    fireEvent.keyDown(first, { key: 'ArrowRight' });
    expect(document.activeElement).toBe(second);
    fireEvent.keyDown(second, { key: ' ' });
    expect(within(second).getByTestId('proposal-keep').getAttribute('aria-pressed')).toBe('true');
    const accept = screen.getByRole('button', { name: '1 von 2 Änderungen annehmen' });
    fireEvent.click(accept);
    await waitFor(() => expect(router.navigateByUrl).toHaveBeenCalledWith('/program'));
    expect(programs.acceptProposal).toHaveBeenCalledWith('p1', ['c2'], false);
    expect(toasts.show).toHaveBeenCalledWith(
      'Teilweise angenommen. Behaltene Übungen bleiben im Plan.',
    );
  });

  it('starts the choice anew when a follow-up replaces the proposal', async () => {
    const { programs, view } = await setup();
    programs.acceptProposal.mockResolvedValue({ ok: true, result: {} });
    const [, second] = screen.getAllByTestId('proposal-change');
    fireEvent.keyDown(second, { key: ' ' });
    expect(screen.getByRole('button', { name: '1 von 2 Änderungen annehmen' })).toBeTruthy();
    programs.openProposal.set({ ...proposal, id: 'p2' });
    programs.openChanges.set(changes.map((c) => ({ ...c, id: `${c.id}-2`, proposalId: 'p2' })));
    view.fixture.detectChanges();
    fireEvent.click(await screen.findByRole('button', { name: 'Annehmen' }));
    await waitFor(() => expect(programs.acceptProposal).toHaveBeenCalledWith('p2', [], false));
  });

  it('asks once about manual changes and repeats with the acknowledgement', async () => {
    const { programs, confirm } = await setup();
    programs.acceptProposal
      .mockResolvedValueOnce({ ok: false, error: { kind: 'manualChanges', count: 2 } })
      .mockResolvedValueOnce({ ok: true, result: {} });
    confirm.confirm.mockResolvedValue(true);
    fireEvent.click(screen.getByRole('button', { name: 'Annehmen' }));
    await waitFor(() => expect(programs.acceptProposal).toHaveBeenCalledTimes(2));
    expect(confirm.confirm.mock.calls[0][0].message).toContain('2 Änderungen');
    expect(programs.acceptProposal).toHaveBeenLastCalledWith('p1', [], true);
  });

  it('rejects with the reasons from the sheet', async () => {
    const { programs, sheets } = await setup();
    sheets.open.mockReturnValue({
      result: Promise.resolve({ reasons: ['too_hard'], text: 'zu viel' }),
    });
    programs.rejectProposal.mockResolvedValue({ ok: true, result: {} });
    fireEvent.click(screen.getByRole('button', { name: 'Weitere Entscheidungen' }));
    fireEvent.click(await screen.findByRole('menuitem', { name: 'Ablehnen' }));
    await waitFor(() =>
      expect(programs.rejectProposal).toHaveBeenCalledWith('p1', ['too_hard'], 'zu viel'),
    );
  });

  it('shows the unchanged exercises on request and an empty day without changes', async () => {
    await setup();
    const toggle = screen.getByRole('button', { name: '1 unverändert anzeigen' });
    fireEvent.click(toggle);
    expect(within(screen.getByTestId('proposal-unchanged')).getByText('Wadenheben')).toBeTruthy();
    const tabs = screen.getAllByRole('tab');
    fireEvent.keyDown(tabs[0], { key: 'ArrowRight' });
    expect(screen.getByTestId('proposal-no-changes')).toBeTruthy();
  });

  it('keeps decisions disabled offline', async () => {
    await setup({ offline: true });
    expect((screen.getByRole('button', { name: 'Annehmen' }) as HTMLButtonElement).disabled).toBe(
      true,
    );
  });

  it('shows an empty state without an open proposal', async () => {
    const { view } = await setup({ open: null });
    expect(screen.getByText('Kein offener Vorschlag')).toBeTruthy();
    await expectNoA11yViolations(view.container);
  });
});
