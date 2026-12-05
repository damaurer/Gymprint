import {
  changedFields,
  changedSince,
  type GymChange,
  groupByDay,
  newestFirst,
  toGymChange,
} from './gym-history';

function change(overrides: Partial<GymChange> & { id: string; changedAt: string }): GymChange {
  return {
    gymId: 'g1',
    equipmentId: 'e1',
    equipmentName: 'Bank',
    kind: 'equipment-changed',
    oldValue: null,
    newValue: null,
    undone: false,
    revertsId: null,
    revertible: true,
    byAdmin: false,
    ...overrides,
  };
}

describe('gym-history', () => {
  it('reads server entries defensively and never carries a person', () => {
    const entry = toGymChange({
      id: 'c1',
      version: 2,
      gymId: 'g1',
      kind: 'gym-changed',
      oldValue: { name: 'Alt' },
      newValue: [1],
      changedAt: '2026-11-27T10:00:00Z',
      changedBy: 'p1',
      undone: true,
    });
    expect(entry).toEqual({
      id: 'c1',
      version: 2,
      gymId: 'g1',
      equipmentId: null,
      equipmentName: null,
      kind: 'gym-changed',
      oldValue: { name: 'Alt' },
      newValue: null,
      changedAt: '2026-11-27T10:00:00Z',
      undone: true,
      revertsId: null,
      revertible: false,
      byAdmin: false,
    });
    expect(Object.keys(entry)).not.toContain('changedBy');
  });

  it('sorts newest first and groups by local day', () => {
    const a = change({ id: 'a', changedAt: '2026-11-25T10:00:00Z' });
    const b = change({ id: 'b', changedAt: '2026-11-27T10:00:00Z' });
    const c = change({ id: 'c', changedAt: '2026-11-27T09:00:00Z' });
    const sorted = [a, c, b].sort(newestFirst);
    expect(sorted.map((item) => item.id)).toEqual(['b', 'c', 'a']);
    expect(groupByDay(sorted).map((group) => group.changes.map((item) => item.id))).toEqual([
      ['b', 'c'],
      ['a'],
    ]);
  });

  it('finds later changes of the same device, master data or exercise adjustment', () => {
    const first = change({ id: 'a', changedAt: '2026-11-25T10:00:00Z' });
    const later = change({ id: 'b', changedAt: '2026-11-26T10:00:00Z', kind: 'equipment-removed' });
    const undone = change({ id: 'c', changedAt: '2026-11-26T11:00:00Z', undone: true });
    const other = change({ id: 'd', changedAt: '2026-11-26T12:00:00Z', equipmentId: 'e2' });
    const earlier = change({ id: 'e', changedAt: '2026-11-24T10:00:00Z' });
    expect(changedSince(first, [first, later, undone, other, earlier]).map((x) => x.id)).toEqual([
      'b',
    ]);

    const master = change({
      id: 'm1',
      changedAt: '2026-11-25T10:00:00Z',
      kind: 'gym-changed',
      equipmentId: null,
    });
    const master2 = { ...master, id: 'm2', changedAt: '2026-11-26T10:00:00Z' };
    expect(changedSince(master, [master, master2, later]).map((x) => x.id)).toEqual(['m2']);

    const override = change({
      id: 'o1',
      changedAt: '2026-11-25T10:00:00Z',
      kind: 'exercise-override-set',
      equipmentId: null,
      newValue: { exerciseId: 'x1', kind: 'excluded' },
    });
    const sameExercise = {
      ...override,
      id: 'o2',
      changedAt: '2026-11-26T10:00:00Z',
      kind: 'exercise-override-cleared',
    };
    const otherExercise = {
      ...override,
      id: 'o3',
      changedAt: '2026-11-26T10:00:00Z',
      newValue: { exerciseId: 'x2' },
    };
    expect(
      changedSince(override, [override, sameExercise, otherExercise, master2]).map((x) => x.id),
    ).toEqual(['o2']);
  });

  it('shows only visible fields that differ', () => {
    expect(
      changedFields(
        change({
          id: 'a',
          changedAt: '2026-11-25T10:00:00Z',
          oldValue: { weightMax: '50.00', weightMaxCustom: false, modelId: 'm1', area: 'A' },
          newValue: { weightMax: '60.00', weightMaxCustom: true, modelId: 'm2', area: 'A' },
        }),
      ),
    ).toEqual(['weightMax']);
    expect(
      changedFields(
        change({
          id: 'b',
          changedAt: '2026-11-25T10:00:00Z',
          kind: 'equipment-added',
          newValue: { area: 'A' },
        }),
      ),
    ).toEqual([]);
  });
});
