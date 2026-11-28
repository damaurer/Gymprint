import { HttpClient, HttpErrorResponse } from '@angular/common/http';
import { Injectable, computed, effect, inject, signal, untracked } from '@angular/core';
import { TranslateService } from '@ngx-translate/core';
import { firstValueFrom } from 'rxjs';

import { ExerciseLibraryService } from '../exercises/exercise-library.service';
import { LocalStore } from '../offline/local-store.service';
import { SyncService } from '../offline/sync.service';
import { ToastService } from '../../shared/ui/toast/toast.service';
import { CoachService } from './coach.service';
import {
  EXERCISE_PROPOSAL_ENTITY,
  proposalStatus,
  type AcceptedProposal,
  type ExerciseProposalRecord,
} from './exercise-proposal';

/** Schlüssel für „Aktion nötig“ an der KI-Schaltfläche (FA-AI-13). */
export const EXERCISE_PROPOSAL_ACTION = 'exercise-proposal';

/**
 * Vorschauen des Trainers für neue Übungen (#102, ADR 0075): Spiegel lesen (auch offline), Übernehmen und Verwerfen
 * über den Server. Solange eine Vorschau offen ist, meldet der Dienst „Aktion nötig“ an. Nach dem Übernehmen holt die
 * App die Änderungsfolge und die Bibliothek neu, damit die Übung sofort in Suche und Plänen steht.
 */
@Injectable({ providedIn: 'root' })
export class ExerciseProposalService {
  private readonly http = inject(HttpClient);
  private readonly store = inject(LocalStore);
  private readonly sync = inject(SyncService);
  private readonly library = inject(ExerciseLibraryService);
  private readonly coach = inject(CoachService);
  private readonly toasts = inject(ToastService);
  private readonly translate = inject(TranslateService);

  private readonly mirror = this.store.live<ExerciseProposalRecord[]>(
    async (db) =>
      (await db.records(EXERCISE_PROPOSAL_ENTITY).toArray()) as unknown as ExerciseProposalRecord[],
    [],
  );
  private readonly busyIds = signal<ReadonlySet<string>>(new Set());

  /**
   * Vorschauen je Antwort des Trainers. Den Ablauf schreibt der Server stündlich in den Spiegel
   * (`ExerciseProposalExpiryJob`); dazwischen zählt eine überfällige Vorschau beim nächsten Lesen als abgelaufen.
   */
  readonly byMessage = computed(() => {
    const now = Date.now();
    const result = new Map<string, ExerciseProposalRecord[]>();
    for (const proposal of this.mirror()) {
      const shown = { ...proposal, status: proposalStatus(proposal, now) };
      result.set(proposal.messageId, [...(result.get(proposal.messageId) ?? []), shown]);
    }
    return result;
  });
  readonly open = computed(() =>
    [...this.byMessage().values()].flat().filter((proposal) => proposal.status === 'open'),
  );
  readonly busy = this.busyIds.asReadonly();

  constructor() {
    effect(() => {
      const open = this.open().length > 0;
      untracked(() => {
        if (open)
          this.coach.requireAction(EXERCISE_PROPOSAL_ACTION, {
            reason: 'coach.proposal.reason',
            target: '/coach',
          });
        else this.coach.resolveAction(EXERCISE_PROPOSAL_ACTION);
      });
    });
  }

  /** Legt die Übung an (oder nimmt die schon vorhandene); `null`, wenn es nicht ging (Hinweis als Toast). */
  async accept(id: string): Promise<AcceptedProposal | null> {
    return this.decide(id, async () => {
      const accepted = await firstValueFrom(
        this.http.post<AcceptedProposal>(
          `/api/ai/exercise-proposals/${encodeURIComponent(id)}/accept`,
          {},
        ),
      );
      await this.sync.sync().catch(() => undefined);
      await this.library.refresh({ force: true }).catch(() => undefined);
      this.toasts.show(
        this.translate.instant(
          accepted.created ? 'coach.proposal.accepted' : 'coach.proposal.acceptedExisting',
        ),
      );
      return accepted;
    });
  }

  async discard(id: string): Promise<boolean> {
    const result = await this.decide(id, async () => {
      await firstValueFrom(
        this.http.post<void>(`/api/ai/exercise-proposals/${encodeURIComponent(id)}/discard`, {}),
      );
      await this.sync.sync().catch(() => undefined);
      this.toasts.show(this.translate.instant('coach.proposal.discarded'));
      return true;
    });
    return result === true;
  }

  private async decide<T>(id: string, action: () => Promise<T>): Promise<T | null> {
    if (this.busyIds().has(id)) return null;
    this.busyIds.update((ids) => new Set(ids).add(id));
    try {
      return await action();
    } catch (error) {
      this.toasts.show(this.translate.instant(errorKey(error)));
      // Ein anderes Gerät hat schon entschieden: Stand holen
      if (error instanceof HttpErrorResponse && error.status === 409)
        await this.sync.sync().catch(() => undefined);
      return null;
    } finally {
      this.busyIds.update((ids) => {
        const next = new Set(ids);
        next.delete(id);
        return next;
      });
    }
  }
}

function errorKey(error: unknown): string {
  if (error instanceof HttpErrorResponse) {
    if (error.status === 0) return 'coach.proposal.offline';
    const key = (error.error as { errorKey?: string } | null)?.errorKey;
    if (key) return key;
  }
  return 'coach.proposal.failed';
}
