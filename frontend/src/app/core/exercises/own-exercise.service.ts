import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { firstValueFrom } from 'rxjs';

import { LocalStore } from '../offline/local-store.service';
import { SyncService } from '../offline/sync.service';
import type { LibraryExercise } from './exercise-library';
import { ExerciseLibraryService } from './exercise-library.service';
import { EXERCISE_USAGE } from './exercise-usage';
import {
  DRAFT_FIELDS,
  type ExerciseDraft,
  type ExerciseUse,
  OWN_EXERCISE_ENTITY,
} from './own-exercise';

/** Ergebnis von „Löschen“: gelöscht oder verwendet (mit Hinweis, wo). */
export type RemoveResult = { removed: true } | { removed: false; uses: readonly ExerciseUse[] };

/** Die Übung liegt noch in der Warteschlange; vorschlagen geht erst, wenn der Server sie kennt. */
export class NotSyncedError extends Error {
  constructor() {
    super('notSynced');
    this.name = 'NotSyncedError';
  }
}

/**
 * Eigene Übungen (#56, ADR 0031): anlegen, ändern und löschen offline über `LocalStore.write` und die Warteschlange
 * (Entität `exercise`), lesen über `ExerciseLibraryService.exercises()`. Vorschlagen für alle und die Prüfung auf
 * ähnliche Übungen beim Server brauchen Verbindung.
 */
@Injectable({ providedIn: 'root' })
export class OwnExerciseService {
  private readonly store = inject(LocalStore);
  private readonly sync = inject(SyncService);
  private readonly library = inject(ExerciseLibraryService);
  private readonly http = inject(HttpClient);
  private readonly usages = inject(EXERCISE_USAGE);

  /** Legt eine eigene Übung an, auch offline; liefert die neue ID. */
  async create(draft: ExerciseDraft): Promise<string> {
    const id = crypto.randomUUID();
    await this.store.write({ entity: OWN_EXERCISE_ENTITY, id, op: 'CREATE', patch: { ...draft } });
    return id;
  }

  /** Ändert nur Felder, die sich wirklich geändert haben; ohne Änderung schreibt sie nichts. */
  async update(id: string, draft: ExerciseDraft): Promise<void> {
    const db = await this.store.database();
    const current = await db.records(OWN_EXERCISE_ENTITY).get(id);
    if (!current) throw new Error('missing');
    const patch: Record<string, unknown> = {};
    for (const field of DRAFT_FIELDS) {
      if (JSON.stringify(current[field] ?? null) !== JSON.stringify(draft[field] ?? null))
        patch[field] = draft[field];
    }
    if (Object.keys(patch).length === 0) return;
    await this.store.write({ entity: OWN_EXERCISE_ENTITY, id, op: 'UPDATE', patch });
  }

  /** Wo die Übung lokal verwendet wird (Pläne, Training, …); leer heißt löschbar. */
  async usesOf(id: string): Promise<ExerciseUse[]> {
    const db = await this.store.database();
    const all = await Promise.all(this.usages.map((usage) => usage.uses(db, id)));
    return all.flat();
  }

  /** Löscht eine eigene Übung, wenn sie nirgends verwendet wird (FA-EXER-06). */
  async remove(id: string): Promise<RemoveResult> {
    const uses = await this.usesOf(id);
    if (uses.length > 0) return { removed: false, uses };
    await this.store.write({ entity: OWN_EXERCISE_ENTITY, id, op: 'DELETE' });
    return { removed: true };
  }

  /** Ähnliche Übungen für alle laut Server (Trigramm-Ähnlichkeit), für „Meinst du …?“ vor dem Vorschlag. */
  async similarOnServer(id: string): Promise<LibraryExercise[]> {
    await this.ensureSynced(id);
    return firstValueFrom(
      this.http.get<LibraryExercise[]>(`/api/exercises/${encodeURIComponent(id)}/similar`),
    );
  }

  /**
   * Schlägt die Übung für alle vor (FA-EXER-10). Danach holt die App den neuen Stand (Änderungsfolge und
   * Bibliotheksversion), damit Kennzeichen und Menü sofort stimmen.
   */
  async propose(id: string, ignoreSimilar: boolean): Promise<void> {
    await this.ensureSynced(id);
    await firstValueFrom(
      this.http.post(`/api/exercises/${encodeURIComponent(id)}/proposal`, { ignoreSimilar }),
    );
    await this.sync.sync();
    void this.library.refresh({ force: true });
  }

  /** Bringt offene Änderungen an der Übung zum Server; bleibt etwas liegen, `NotSyncedError`. */
  private async ensureSynced(id: string): Promise<void> {
    const pending = async () => {
      const db = await this.store.database();
      return db.outbox.where('[entity+id]').equals([OWN_EXERCISE_ENTITY, id]).count();
    };
    for (let attempt = 0; attempt < 2 && (await pending()) > 0; attempt++) await this.sync.sync();
    if ((await pending()) > 0) throw new NotSyncedError();
  }
}
