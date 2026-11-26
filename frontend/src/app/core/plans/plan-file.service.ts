import { Injectable, inject } from '@angular/core';

import { EXERCISE_LIBRARY_TABLE, type LibraryExercise } from '../exercises/exercise-library';
import { OWN_EXERCISE_ENTITY, toLibraryExercise } from '../exercises/own-exercise';
import type { LocalDb } from '../offline/local-db';
import { LOCAL_NOW, LocalStore } from '../offline/local-store.service';
import { PLAN_ENTITY, toPlan } from './plan';
import {
  PLAN_FILE_MAX_BYTES,
  PlanFileError,
  type ResolvedImport,
  buildPlanFile,
  parsePlanFile,
  planFileName,
  resolveImport,
} from './plan-file';
import { normalizeDraft } from './plan.service';

/** Vorschau des Import-Dialogs (#63). */
export interface PlanImportPreview {
  readonly resolved: ResolvedImport;
  readonly name: string;
  readonly exerciseCount: number;
  /** Namen der eigenen Übungen, die neu angelegt werden. */
  readonly newExercises: readonly string[];
  /** Übungen der Datei, die einer vorhandenen Übung gleichen Namens zugeordnet werden. */
  readonly matchedExercises: readonly LibraryExercise[];
  /** Es gibt schon einen Plan mit diesem Namen. */
  readonly nameTaken: boolean;
}

/** Name der Datei, die das Teilen-Menü (Share Target) an die App übergibt (`sw.ts`). */
export const SHARE_TARGET_CACHE = 'gp-share-target';
export const SHARE_TARGET_ENTRY = '/share-target/file';

/**
 * Plandateien (#63, FA-PLAN-09/10): Export und Import ganz auf dem Gerät, also auch offline. Der Import schreibt
 * neue eigene Übungen und den Plan in einer Transaktion (`LocalStore.writeAll`), über die Warteschlange.
 */
@Injectable({ providedIn: 'root' })
export class PlanFileService {
  private readonly store = inject(LocalStore);
  private readonly now = inject(LOCAL_NOW);

  /** Plandatei eines Plans als `File` (für Download oder Web Share API). */
  async export(planId: string): Promise<File> {
    const db = await this.store.database();
    const record = await db.records(PLAN_ENTITY).get(planId);
    if (!record) throw new Error('missing');
    const plan = toPlan(record);
    const { exercises, ownIds } = await this.exercises(db);
    const byId = new Map(exercises.map((exercise) => [exercise.id, exercise]));
    const file = buildPlanFile(plan, (id) => byId.get(id), ownIds, this.now());
    return new File([JSON.stringify(file, null, 2)], planFileName(plan.name), {
      type: 'application/json',
    });
  }

  /** Trockener Lauf: liest die Datei und gleicht ab, ohne etwas zu schreiben. */
  async preview(file: Blob): Promise<PlanImportPreview> {
    if (file.size > PLAN_FILE_MAX_BYTES) throw new PlanFileError('tooLarge');
    const parsed = parsePlanFile(await file.text());
    const db = await this.store.database();
    const { exercises, ownIds, mirrored } = await this.exercises(db);
    let resolved: ResolvedImport;
    try {
      resolved = resolveImport(parsed, exercises, ownIds);
    } catch (error) {
      // Ohne gespiegelte Bibliothek (noch nie online) kennt das Gerät keine Übung für alle
      if (!mirrored && error instanceof PlanFileError && error.code === 'unknownExercise')
        throw new PlanFileError('libraryMissing');
      throw error;
    }
    const names = new Set(
      (await db.records(PLAN_ENTITY).toArray()).map((plan) => toPlan(plan).name.toLowerCase()),
    );
    return {
      resolved,
      name: resolved.draft.name,
      exerciseCount: resolved.draft.exercises.length,
      newExercises: resolved.create.map((own) => own.draft.nameDe),
      matchedExercises: resolved.matched,
      nameTaken: names.has(resolved.draft.name.toLowerCase()),
    };
  }

  /** Legt neue eigene Übungen und den Plan (Herkunft „importiert“) an; liefert die ID des Plans. */
  async import(resolved: ResolvedImport): Promise<string> {
    const id = crypto.randomUUID();
    await this.store.writeAll([
      ...resolved.create.map((own) => ({
        entity: OWN_EXERCISE_ENTITY,
        id: own.id,
        op: 'CREATE' as const,
        patch: { ...own.draft },
      })),
      {
        entity: PLAN_ENTITY,
        id,
        op: 'CREATE' as const,
        patch: { ...normalizeDraft(resolved.draft), origin: 'imported' },
      },
    ]);
    return id;
  }

  /** Vom Service Worker übergebene Datei (Share Target); wird beim Lesen entfernt. `null`, wenn keine da ist. */
  async takeSharedFile(): Promise<File | null> {
    if (typeof caches === 'undefined') return null;
    try {
      const cache = await caches.open(SHARE_TARGET_CACHE);
      const response = await cache.match(SHARE_TARGET_ENTRY);
      await cache.delete(SHARE_TARGET_ENTRY);
      if (!response) return null;
      const name = decodeURIComponent(response.headers.get('X-Gp-File-Name') ?? 'plan.json');
      return new File([await response.blob()], name, { type: 'application/json' });
    } catch {
      return null;
    }
  }

  private async exercises(
    db: LocalDb,
  ): Promise<{ exercises: LibraryExercise[]; ownIds: Set<string>; mirrored: boolean }> {
    const mirror = await db.table<LibraryExercise, string>(EXERCISE_LIBRARY_TABLE).toArray();
    const own = (await db.records(OWN_EXERCISE_ENTITY).toArray()).map(toLibraryExercise);
    const ownIds = new Set(own.map((exercise) => exercise.id));
    return {
      exercises: [...mirror.filter((exercise) => !ownIds.has(exercise.id)), ...own],
      ownIds,
      mirrored: mirror.length > 0,
    };
  }
}
