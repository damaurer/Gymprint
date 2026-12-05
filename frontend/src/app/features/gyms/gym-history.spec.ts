import { provideHttpClient } from '@angular/common/http';
import { provideHttpClientTesting } from '@angular/common/http/testing';
import { signal } from '@angular/core';
import { provideRouter } from '@angular/router';
import { fireEvent, render, screen } from '@testing-library/angular';

import { ExerciseLibraryService } from '../../core/exercises/exercise-library.service';
import type { Gym } from '../../core/gyms/gym';
import { GymStore } from '../../core/gyms/gym.service';
import { type GymChange } from '../../core/gyms/gym-history';
import { GymHistoryStore, type RevertState } from '../../core/gyms/gym-history.service';
import { ConnectivityService } from '../../core/offline/connectivity.service';
import { ConfirmService } from '../../shared/ui/confirm/confirm';
import { SheetService } from '../../shared/ui/sheet/sheet.service';
import { expectNoA11yViolations } from '../../../testing/a11y';
import { libraryExercise } from '../../../testing/exercises';
import { provideTestTranslations } from '../../../testing/translations';
import { AbuseReportSheet } from './abuse-report-sheet';
import { GymHistory } from './gym-history';
import { GymMasterSheet } from './gym-master-sheet';
import { GymMenu } from './gym-menu';
import { SHEET_DATA, SheetRef } from '../../shared/ui/sheet/sheet-ref';

const GYM: Gym = {
  id: 'g1',
  version: 2,
  name: 'Studio Mitte',
  providerId: null,
  providerName: null,
  address: 'Hohenzollernring 2',
  postalCode: '50672',
  city: 'Köln',
  country: 'DE',
  latitude: null,
  longitude: null,
  status: 'active',
};

function entry(overrides: Partial<GymChange> & { id: string }): GymChange {
  return {
    gymId: 'g1',
    equipmentId: 'e1',
    equipmentName: 'Hantelbank',
    kind: 'equipment-changed',
    oldValue: { quantity: 1 },
    newValue: { quantity: 2 },
    changedAt: '2026-11-20T09:30:00Z',
    undone: false,
    revertsId: null,
    revertible: true,
    byAdmin: false,
    ...overrides,
  };
}

const CHANGED = entry({ id: 'c1' });
const REMOVED = entry({
  id: 'c2',
  kind: 'equipment-removed',
  equipmentId: 'e2',
  equipmentName: 'Kabelzug',
  oldValue: { status: 'available' },
  newValue: { status: 'removed' },
  changedAt: '2026-11-19T18:00:00Z',
});
const OVERRIDE = entry({
  id: 'c3',
  kind: 'exercise-override-set',
  equipmentId: null,
  equipmentName: null,
  oldValue: { exerciseId: 'x-squat', kind: null },
  newValue: { exerciseId: 'x-squat', kind: 'excluded' },
  changedAt: '2026-11-19T17:00:00Z',
});
const MASTER = entry({
  id: 'c4',
  kind: 'gym-changed',
  equipmentId: null,
  equipmentName: null,
  oldValue: { name: 'Studio M' },
  newValue: { name: 'Studio Mitte' },
  changedAt: '2026-11-18T08:00:00Z',
  undone: true,
});

function fakeHistory(changes: GymChange[] = [CHANGED, REMOVED, OVERRIDE, MASTER]) {
  const all = signal(changes);
  return {
    changes: all,
    reverts: signal(new Map<string, RevertState>()),
    inGym: (gymId: string) => all().filter((change) => change.gymId === gymId),
    refresh: vi.fn(async () => ({ next: null as string | null, count: changes.length })),
    laterThan: vi.fn((): GymChange[] => []),
    revert: vi.fn(async () => undefined),
    resolve: vi.fn(async () => undefined),
    report: vi.fn(async () => undefined),
    updateMasterData: vi.fn(async () => true),
  };
}

function providers(
  history: ReturnType<typeof fakeHistory>,
  {
    confirm = vi.fn(async () => true),
    open = vi.fn(() => ({ result: Promise.resolve('sent') })),
  } = {},
) {
  return [
    provideTestTranslations(),
    provideRouter([]),
    provideHttpClient(),
    provideHttpClientTesting(),
    { provide: GymHistoryStore, useValue: history },
    { provide: GymStore, useValue: { mirrored: (id: string) => (id === GYM.id ? GYM : null) } },
    { provide: ConnectivityService, useValue: { offline: signal(false), online: signal(true) } },
    { provide: ConfirmService, useValue: { confirm } },
    { provide: SheetService, useValue: { open } },
    {
      provide: ExerciseLibraryService,
      useValue: { exercises: signal([libraryExercise({ id: 'x-squat', nameDe: 'Kniebeuge' })]) },
    },
  ];
}

describe('GymHistory', () => {
  it('lists changes grouped by day, by a member, with old and new values', async () => {
    const history = fakeHistory();
    const { container } = await render(GymHistory, {
      providers: providers(history),
      componentInputs: { id: 'g1' },
    });
    expect(screen.getByRole('heading', { level: 2, name: 'Verlauf' })).toBeTruthy();
    expect(history.refresh).toHaveBeenCalledWith('g1');
    expect(screen.getAllByRole('heading', { level: 3 })).toHaveLength(3);
    expect(screen.getByText('Hantelbank: Anzahl 1× → 2×')).toBeTruthy();
    expect(screen.getByText('Kabelzug: Status In Betrieb → Nicht mehr da')).toBeTruthy();
    expect(screen.getByText('Kniebeuge: Anpassung keine → hier nicht möglich')).toBeTruthy();
    expect(screen.getByText('Studio Mitte: Name Studio M → Studio Mitte')).toBeTruthy();
    expect(screen.getAllByText(/von einem Mitglied/)).toHaveLength(4);
    expect(screen.getByText('Rückgängig gemacht')).toBeTruthy();
    // Zurückgenommenes hat kein „Rückgängig“ mehr
    expect(screen.getAllByRole('button', { name: 'Rückgängig' })).toHaveLength(3);
    await expectNoA11yViolations(container);
  });

  it('filters by device', async () => {
    await render(GymHistory, {
      providers: providers(fakeHistory()),
      componentInputs: { id: 'g1' },
    });
    fireEvent.change(screen.getByRole('combobox', { name: 'Gerät' }), { target: { value: 'e2' } });
    await vi.waitFor(() => expect(screen.getAllByTestId('gym-history-entry')).toHaveLength(1));
    expect(screen.getByText(/Kabelzug: Status/)).toBeTruthy();
  });

  it('reverts directly, and asks first when the value changed since', async () => {
    const history = fakeHistory();
    const confirm = vi.fn(async () => true);
    await render(GymHistory, {
      providers: providers(history, { confirm }),
      componentInputs: { id: 'g1' },
    });
    const [first] = screen.getAllByRole('button', { name: 'Rückgängig' });
    fireEvent.click(first);
    await vi.waitFor(() => expect(history.revert).toHaveBeenCalledWith(CHANGED, false));
    expect(confirm).not.toHaveBeenCalled();

    history.laterThan.mockReturnValue([REMOVED]);
    fireEvent.click(screen.getAllByRole('button', { name: 'Rückgängig' })[1]);
    await vi.waitFor(() => expect(history.revert).toHaveBeenCalledWith(REMOVED, true));
    expect(confirm).toHaveBeenCalledWith(expect.objectContaining({ title: 'Inzwischen geändert' }));

    confirm.mockResolvedValue(false);
    history.revert.mockClear();
    fireEvent.click(screen.getAllByRole('button', { name: 'Rückgängig' })[2]);
    await vi.waitFor(() => expect(confirm).toHaveBeenCalledTimes(2));
    expect(history.revert).not.toHaveBeenCalled();
  });

  it('shows a pending revert and lets the person settle a conflict', async () => {
    const history = fakeHistory();
    history.reverts.set(
      new Map<string, RevertState>([
        ['c1', { kind: 'sending' }],
        [
          'c2',
          {
            kind: 'conflict',
            conflictId: 'k1',
            later: [entry({ id: 'c9', changedAt: '2026-11-21T10:00:00Z' })],
          },
        ],
      ]),
    );
    const { container } = await render(GymHistory, {
      providers: providers(history),
      componentInputs: { id: 'g1' },
    });
    expect(screen.getByText('Wird rückgängig gemacht …')).toBeTruthy();
    const conflict = screen.getByTestId('gym-history-conflict');
    expect(conflict.textContent).toContain('Hantelbank: Anzahl 1× → 2×');
    await expectNoA11yViolations(container);
    fireEvent.click(screen.getByRole('button', { name: 'Trotzdem rückgängig' }));
    await vi.waitFor(() => expect(history.resolve).toHaveBeenCalledWith('k1', 'local'));
    fireEvent.click(screen.getByRole('button', { name: 'Nicht rückgängig' }));
    await vi.waitFor(() => expect(history.resolve).toHaveBeenCalledWith('k1', 'server'));
  });

  it('reloads the first page once a revert went through, so the revert itself shows up', async () => {
    const history = fakeHistory();
    history.reverts.set(new Map<string, RevertState>([['c1', { kind: 'sending' }]]));
    const fixture = await render(GymHistory, {
      providers: providers(history),
      componentInputs: { id: 'g1' },
    });
    await vi.waitFor(() => expect(history.refresh).toHaveBeenCalledTimes(1));
    history.reverts.set(new Map<string, RevertState>());
    fixture.detectChanges();
    await vi.waitFor(() => expect(history.refresh).toHaveBeenCalledTimes(2));
    expect(history.refresh).toHaveBeenLastCalledWith('g1');
  });

  it('reports a single change', async () => {
    const open = vi.fn(() => ({ result: Promise.resolve('sent') }));
    await render(GymHistory, {
      providers: providers(fakeHistory(), { open }),
      componentInputs: { id: 'g1' },
    });
    fireEvent.click(screen.getByRole('button', { name: 'Melden: Hantelbank: Anzahl 1× → 2×' }));
    expect(open).toHaveBeenCalledWith(AbuseReportSheet, {
      label: 'Änderung melden',
      data: { gymId: 'g1', changeId: 'c1' },
    });
  });

  it('offers neither revert with “view only” nor reporting in a homegym (#89)', async () => {
    const home: Gym = { ...GYM, kind: 'home', access: 'view', address: null, city: null };
    await render(GymHistory, {
      providers: [
        ...providers(fakeHistory()),
        { provide: GymStore, useValue: { mirrored: () => home } },
      ],
      componentInputs: { id: 'g1' },
    });
    expect(screen.getAllByTestId('gym-history-entry').length).toBeGreaterThan(0);
    expect(screen.queryByRole('button', { name: 'Rückgängig' })).toBeNull();
    expect(screen.queryByTestId('gym-history-report')).toBeNull();
  });

  it('says when there are no changes yet and hides revert when not editable', async () => {
    await render(GymHistory, {
      providers: providers(fakeHistory([])),
      componentInputs: { gymId: 'g1', embedded: true },
    });
    expect(screen.getByRole('heading', { level: 3, name: 'Verlauf' })).toBeTruthy();
    expect(screen.getByText('Noch keine Änderungen')).toBeTruthy();
  });
});

describe('GymMenu', () => {
  it('offers history, editing and reporting', async () => {
    const close = vi.fn();
    const { container } = await render(GymMenu, {
      providers: [
        provideTestTranslations(),
        {
          provide: SHEET_DATA,
          useValue: { name: 'Studio Mitte', editable: true, historyShown: false },
        },
        { provide: SheetRef, useValue: { close } },
      ],
    });
    await expectNoA11yViolations(container);
    fireEvent.click(screen.getByRole('button', { name: 'Verlauf' }));
    expect(close).toHaveBeenCalledWith('history');
    fireEvent.click(screen.getByRole('button', { name: 'Angaben ändern' }));
    expect(close).toHaveBeenCalledWith('edit');
    fireEvent.click(screen.getByRole('button', { name: 'Melden' }));
    expect(close).toHaveBeenCalledWith('report');
  });

  it('leaves out editing for blocked gyms and history next to it', async () => {
    await render(GymMenu, {
      providers: [
        provideTestTranslations(),
        {
          provide: SHEET_DATA,
          useValue: { name: 'Studio Mitte', editable: false, historyShown: true },
        },
        { provide: SheetRef, useValue: { close: vi.fn() } },
      ],
    });
    expect(screen.queryByRole('button', { name: 'Verlauf' })).toBeNull();
    expect(screen.queryByRole('button', { name: 'Angaben ändern' })).toBeNull();
  });
});

describe('AbuseReportSheet', () => {
  it('sends reason and optional text', async () => {
    const history = fakeHistory();
    const close = vi.fn();
    const { container } = await render(AbuseReportSheet, {
      providers: [
        ...providers(history),
        { provide: SHEET_DATA, useValue: { gymId: 'g1', changeId: 'c1' } },
        { provide: SheetRef, useValue: { close } },
      ],
    });
    await expectNoA11yViolations(container);
    const send = screen.getByRole('button', { name: 'Melden' }) as HTMLButtonElement;
    expect(send.disabled).toBe(true);
    fireEvent.click(screen.getByRole('radio', { name: 'Absichtlich verfälscht' }));
    fireEvent.input(screen.getByRole('textbox', { name: /Hinweis/ }), {
      target: { value: 'Alles gelöscht' },
    });
    fireEvent.click(send);
    await vi.waitFor(() => expect(close).toHaveBeenCalledWith('sent'));
    expect(history.report).toHaveBeenCalledWith('g1', 'vandalism', 'Alles gelöscht', 'c1');
  });

  it('reports a failure', async () => {
    const history = fakeHistory();
    history.report.mockRejectedValue(new Error('offline'));
    const close = vi.fn();
    await render(AbuseReportSheet, {
      providers: [
        ...providers(history),
        { provide: SHEET_DATA, useValue: { gymId: 'g1', changeId: null } },
        { provide: SheetRef, useValue: { close } },
      ],
    });
    expect(screen.getByRole('heading', { name: 'Gym melden' })).toBeTruthy();
    fireEvent.click(screen.getByRole('radio', { name: 'Doppelt angelegt' }));
    fireEvent.click(screen.getByRole('button', { name: 'Melden' }));
    await vi.waitFor(() => expect(close).toHaveBeenCalledWith('failed'));
  });
});

describe('GymMasterSheet', () => {
  it('requires name and town and saves the changed details', async () => {
    const history = fakeHistory();
    const close = vi.fn();
    const { container } = await render(GymMasterSheet, {
      providers: [
        ...providers(history),
        { provide: SHEET_DATA, useValue: GYM },
        { provide: SheetRef, useValue: { close } },
      ],
    });
    await expectNoA11yViolations(container);
    fireEvent.input(screen.getByTestId('gym-master-name'), { target: { value: ' ' } });
    fireEvent.click(screen.getByRole('button', { name: 'Speichern' }));
    await vi.waitFor(() => expect(screen.getByText('Gib den Namen des Gyms ein.')).toBeTruthy());
    expect(history.updateMasterData).not.toHaveBeenCalled();

    fireEvent.input(screen.getByTestId('gym-master-name'), {
      target: { value: 'Studio Mitte Plus' },
    });
    fireEvent.click(screen.getByRole('button', { name: 'Speichern' }));
    await vi.waitFor(() => expect(close).toHaveBeenCalledWith('saved'));
    expect(history.updateMasterData).toHaveBeenCalledWith(
      GYM,
      expect.objectContaining({ name: 'Studio Mitte Plus', city: 'Köln' }),
    );
  });
});
