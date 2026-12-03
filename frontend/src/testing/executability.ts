import { type Signal, computed, signal } from '@angular/core';
import { vi } from 'vitest';

import type { LibraryExercise } from '../app/core/exercises/exercise-library';
import { isListed } from '../app/core/exercises/exercise-library';
import type { GymEquipment } from '../app/core/gyms/equipment';
import { type OverrideKind, computeExecutable } from '../app/core/gyms/executability';
import {
  type ExerciseOverride,
  ExecutabilityService,
  equipmentRef,
} from '../app/core/gyms/executability.service';

/**
 * `ExecutabilityService` für Komponententests: rechnet mit der echten Regel aus den übergebenen Geräten und Übungen;
 * `setOverride` schreibt in `overrides` statt in den `LocalStore`.
 */
export function fakeExecutability({
  inGym,
  exercises,
  myGymId = null,
}: {
  inGym: (gymId: string) => readonly GymEquipment[];
  exercises: Signal<readonly LibraryExercise[] | null>;
  myGymId?: string | null;
}) {
  const overrides = signal<ExerciseOverride[]>([]);
  const gym = signal(myGymId);
  const preview = (items: readonly GymEquipment[], gymId: string | null) => {
    const all = exercises();
    if (all === null) return null;
    return computeExecutable(
      all.filter(isListed).map((item) => ({ id: item.id, equipment: item.equipment })),
      items.map((item) => equipmentRef(item)),
      overrides()
        .filter((item) => item.gymId === gymId && item.kind !== null)
        .map((item) => ({
          exerciseId: item.exerciseId,
          kind: item.kind!,
          equipmentId: item.equipmentId,
        })),
    );
  };
  const executableIn = (gymId: string) => preview(inGym(gymId), gymId);
  const fake = {
    overrides,
    myGymId: gym,
    inMyGym: computed(() => {
      const id = gym();
      const result = id ? executableIn(id) : null;
      return result ? new Set(result.map((item) => item.exerciseId)) : null;
    }),
    preview,
    executableIn,
    overridesOf: (gymId: string) => overrides().filter((item) => item.gymId === gymId),
    setOverride: vi.fn(
      async (
        gymId: string,
        exerciseId: string,
        equipmentId: string | null,
        kind: OverrideKind | null,
      ) => {
        const id = `${gymId}/${exerciseId}/${equipmentId ?? 'none'}`;
        overrides.update((list) => [
          ...list.filter((item) => item.id !== id),
          ...(kind ? [{ id, gymId, exerciseId, equipmentId, kind }] : []),
        ]);
      },
    ),
    refresh: vi.fn(async () => true),
  };
  return fake;
}

export function provideFakeExecutability(fake: ReturnType<typeof fakeExecutability>) {
  return { provide: ExecutabilityService, useValue: fake };
}
