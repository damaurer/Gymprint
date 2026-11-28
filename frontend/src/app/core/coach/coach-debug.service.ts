import { HttpClient } from '@angular/common/http';
import { Injectable, computed, effect, inject, signal, untracked } from '@angular/core';
import { firstValueFrom } from 'rxjs';

import { AccountService } from '../auth/account.service';
import { ADMIN_ROLE } from '../auth/auth.guard';

/** Ein Eintrag der Spur (#103): anonymisierte Anfrage, rohe Ausgabe, Aufruf, gekürztes Ergebnis, Abbruch. */
export interface CoachDebugEntry {
  readonly iteration: number;
  readonly kind: string;
  readonly label: string;
  readonly content: string;
  readonly mode?: string;
  readonly promptTokens?: number;
  readonly completionTokens?: number;
  readonly durationMs?: number;
}

/** Debug-Daten einer Antwort (GET /api/ai/messages/{id}/debug, `AgentRunService.debug`). */
export interface CoachDebug {
  readonly format: number;
  readonly promptVersion: number;
  readonly toolMode?: string;
  readonly stop?: string;
  readonly ending?: string | null;
  readonly iterations?: number;
  readonly promptTokens?: number;
  readonly completionTokens?: number;
  readonly trace: readonly CoachDebugEntry[];
}

/** Iteration mit ihren Einträgen in der Reihenfolge der Spur. */
export interface CoachDebugIteration {
  readonly index: number;
  readonly entries: readonly CoachDebugEntry[];
}

/** Gruppiert die Spur nach Iteration; Einträge vor der ersten Iteration (Weiche) gehören zur Iteration 0. */
export function debugIterations(debug: CoachDebug): CoachDebugIteration[] {
  const groups = new Map<number, CoachDebugEntry[]>();
  for (const entry of debug.trace) {
    const index = Number.isInteger(entry.iteration) ? entry.iteration : 0;
    const list = groups.get(index) ?? [];
    list.push(entry);
    groups.set(index, list);
  }
  return [...groups.entries()]
    .sort(([a], [b]) => a - b)
    .map(([index, entries]) => ({ index, entries }));
}

/**
 * Debug-Ansicht des Trainers (#103, FA-AI-17): nur für Administratoren und nur, wenn die aktive Konfiguration Debug
 * erlaubt (`GET /api/ai/debug`). „Debug anzeigen“ im Chat-Menü schaltet die Bereiche unter den Antworten ein; die
 * Daten lädt jeder Bereich erst beim Aufklappen. Für alle anderen fehlen Menüpunkt und Anfragen. Nichts wird lokal
 * gespeichert.
 */
@Injectable({ providedIn: 'root' })
export class CoachDebugService {
  private readonly http = inject(HttpClient);
  private readonly accounts = inject(AccountService);

  private readonly availableState = signal(false);
  private readonly shownState = signal(false);
  private readonly cache = new Map<string, Promise<CoachDebug | null>>();
  private checkedFor: string | null = null;

  /** Der Server zeigt dieser Person Debug-Daten (Rolle und Freigabe). */
  readonly available = this.availableState.asReadonly();
  /** „Debug anzeigen“ ist eingeschaltet. */
  readonly shown = computed(() => this.availableState() && this.shownState());

  constructor() {
    // Nur für Administratoren nachfragen; bei einem Wechsel der Person neu
    effect(() => {
      const account = this.accounts.account();
      untracked(() => {
        const admin = !!account?.authorities.includes(ADMIN_ROLE);
        const id = admin ? (account?.id ?? 'admin') : null;
        if (id === this.checkedFor) return;
        this.checkedFor = id;
        this.cache.clear();
        this.shownState.set(false);
        this.availableState.set(false);
        if (admin) void this.check();
      });
    });
  }

  toggle(): void {
    this.shownState.update((shown) => !shown);
  }

  /** Debug-Daten einer Antwort; `null`, wenn es keine gibt (404) oder der Abruf scheitert. */
  load(messageId: string): Promise<CoachDebug | null> {
    let pending = this.cache.get(messageId);
    if (!pending) {
      pending = firstValueFrom(
        this.http.get<CoachDebug>(`/api/ai/messages/${encodeURIComponent(messageId)}/debug`),
      ).catch(() => {
        this.cache.delete(messageId);
        return null;
      });
      this.cache.set(messageId, pending);
    }
    return pending;
  }

  private async check(): Promise<void> {
    try {
      const status = await firstValueFrom(this.http.get<{ available: boolean }>('/api/ai/debug'));
      this.availableState.set(status.available === true);
    } catch {
      this.availableState.set(false);
    }
  }
}
