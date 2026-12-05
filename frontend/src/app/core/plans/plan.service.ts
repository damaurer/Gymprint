import { Injectable, inject } from '@angular/core';

import { normalizeKg } from '../format/weight';
import { LocalStore } from '../offline/local-store.service';
import {
  PLAN_DRAFT_FIELDS,
  PLAN_ENTITY,
  PLAN_TAGS,
  type Plan,
  type PlanDraft,
  type PlanExercise,
  type SetTemplate,
  toPlan,
} from './plan';

/**
 * Trainingspläne (#58, ADR 0033): lesen über `LocalStore.live`, schreiben offline über `LocalStore.write` und die
 * Warteschlange (Entität `plan`). Übungen gehen bei jeder Änderung als vollständige Liste; der Server führt getrennte
 * Änderungen zweier Geräte über die UUIDs der Planübungen zusammen, sonst zeigt das Konflikt-Sheet beide Fassungen.
 */
@Injectable({ providedIn: 'root' })
export class PlanService {
  private readonly store = inject(LocalStore);

  /** Alle Pläne der Person, nach Name sortiert; `null`, solange die Datenbank nicht offen ist. */
  readonly plans = this.store.live<Plan[] | null>(
    async (db) =>
      (await db.records(PLAN_ENTITY).toArray())
        .map(toPlan)
        .sort((a, b) => a.name.localeCompare(b.name) || a.id.localeCompare(b.id)),
    null,
  );

  async get(id: string): Promise<Plan | undefined> {
    const db = await this.store.database();
    const record = await db.records(PLAN_ENTITY).get(id);
    return record ? toPlan(record) : undefined;
  }

  /** Legt einen Plan an, auch offline; liefert die neue ID. */
  async create(draft: PlanDraft, origin: 'own' | 'imported' = 'own'): Promise<string> {
    const id = crypto.randomUUID();
    await this.store.write({
      entity: PLAN_ENTITY,
      id,
      op: 'CREATE',
      patch: { ...normalizeDraft(draft), origin },
    });
    return id;
  }

  /** Ändert nur Felder, die sich wirklich geändert haben; ohne Änderung schreibt sie nichts. */
  async update(id: string, draft: PlanDraft): Promise<void> {
    const current = await this.get(id);
    if (!current) throw new Error('missing');
    const next = normalizeDraft(draft);
    const patch: Record<string, unknown> = {};
    for (const field of PLAN_DRAFT_FIELDS) {
      if (field in next && !sameValue(current[field], next[field])) patch[field] = next[field];
    }
    if (Object.keys(patch).length === 0) return;
    await this.store.write({ entity: PLAN_ENTITY, id, op: 'UPDATE', patch });
  }

  /** Kopie mit neuen UUIDs für Plan, Planübungen und Gruppen (FA-PLAN-07); liefert die neue ID. */
  async duplicate(id: string, name: string): Promise<string> {
    const plan = await this.get(id);
    if (!plan) throw new Error('missing');
    const groups = new Map<string, string>();
    const exercises = plan.exercises.map((exercise) => ({
      ...exercise,
      id: crypto.randomUUID(),
      groupId: exercise.groupId
        ? (groups.get(exercise.groupId) ??
          groups.set(exercise.groupId, crypto.randomUUID()).get(exercise.groupId))
        : undefined,
    }));
    return this.create({ ...plan, name, archived: false, exercises });
  }

  /** Löscht den Plan; abgeschlossene Trainings behalten ihren Plannamen (FA-PLAN-07). */
  async remove(id: string): Promise<void> {
    await this.store.write({ entity: PLAN_ENTITY, id, op: 'DELETE' });
  }
}

/** Gleiche Form wie auf dem Server: gekürzte Texte, Tags in Listenreihenfolge, Gewichte auf 0,1 kg, ohne leere Felder. */
export function normalizeDraft(draft: PlanDraft): Record<string, unknown> {
  const description = draft.description?.trim();
  const result: Record<string, unknown> = {
    name: draft.name.trim(),
    description: description ? description : null,
    tags: PLAN_TAGS.filter((tag) => draft.tags.includes(tag)),
    exercises: draft.exercises.map(normalizeExercise),
  };
  if (draft.archived !== undefined) result['archived'] = draft.archived;
  return result;
}

function normalizeExercise(exercise: PlanExercise): PlanExercise {
  return compact({ ...exercise, sets: exercise.sets.map(normalizeSet) }) as unknown as PlanExercise;
}

function normalizeSet(set: SetTemplate): SetTemplate {
  return compact({
    ...set,
    weightKg: set.weightKg === undefined ? undefined : normalizeKg(set.weightKg),
    distanceMeters:
      set.distanceMeters === undefined ? undefined : Math.round(set.distanceMeters * 10) / 10,
  }) as SetTemplate;
}

function compact(value: object): Record<string, unknown> {
  return Object.fromEntries(
    Object.entries(value).filter(([, item]) => item !== undefined && item !== null),
  );
}

function sameValue(a: unknown, b: unknown): boolean {
  return JSON.stringify(a ?? null) === JSON.stringify(b ?? null);
}
