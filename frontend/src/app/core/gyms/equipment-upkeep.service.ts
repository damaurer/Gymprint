import { Injectable, inject } from '@angular/core';

import { ExerciseSettingsService } from '../exercises/exercise-settings.service';
import { LOCAL_NOW, LocalStore } from '../offline/local-store.service';
import { DeviceSettingsService } from '../settings/device-settings.service';
import type { EquipmentSkip } from '../workout/workout-result';
import type { EquipmentStatus, GymEquipment } from './equipment';
import { EquipmentStore } from './equipment.service';
import {
  QUESTION_SNOOZE_DAYS,
  type QuestionAnswer,
  answerStatus,
  devicesFor,
  skipStatus,
  skipTarget,
} from './equipment-upkeep';
import { ExecutabilityService } from './executability.service';
import { canMaintainGym } from './gym';
import { GymStore } from './gym.service';

/** Schlüssel in `meta` (Datenbank je Person, nie synchronisiert). */
const SNOOZE_KEY = 'gymQuestionSnooze';
const ASKED_KEY = 'gymQuestionAsked';
/** So viele Einheiten merkt sich das Gerät als „schon gefragt“. */
const ASKED_LIMIT = 50;
const DAY_MS = 24 * 60 * 60_000;

/** Nachfrage in der Zusammenfassung: welches Gerät beim Überspringen gemeint war. */
export interface SkipQuestion {
  readonly skip: EquipmentSkip;
  readonly status: EquipmentStatus;
  readonly candidates: readonly GymEquipment[];
}

/** Was die Zusammenfassung zeigt: höchstens eine Karte. */
export type UpkeepCard =
  | { readonly kind: 'which'; readonly question: SkipQuestion }
  | { readonly kind: 'confirm'; readonly item: GymEquipment };

/** Die Teile einer Einheit, die die Pflege nebenbei braucht (`SessionResult`). */
export interface UpkeepSession {
  readonly id: string;
  readonly gymId: string | null;
  readonly exerciseIds: readonly string[];
  readonly equipmentSkips: readonly EquipmentSkip[];
}

/**
 * Pflege nebenbei im Client (#87, FA-GYM-10, FA-GYM-11, ADR 0060): Gerätemeldung aus dem Grund beim Überspringen und
 * die eine Karte nach dem Training. Alles geht über `EquipmentStore` und die Warteschlange, also auch offline; die
 * Meldung gilt für die Person sofort. Ob gefragt wird, ist eine Einstellung dieses Geräts („Gym-Fragen nach dem
 * Training“); übersprungene Geräte und schon gefragte Einheiten merkt sich nur dieses Gerät.
 */
@Injectable({ providedIn: 'root' })
export class EquipmentUpkeepService {
  private readonly equipment = inject(EquipmentStore);
  private readonly executability = inject(ExecutabilityService);
  private readonly exerciseSettings = inject(ExerciseSettingsService);
  private readonly device = inject(DeviceSettingsService);
  private readonly gyms = inject(GymStore);
  private readonly store = inject(LocalStore);
  private readonly now = inject(LOCAL_NOW);

  /**
   * Meldung beim Überspringen (FA-GYM-10): „Gerät defekt“ und „Nicht vorhanden“ melden ohne weiteren Schritt das
   * Gerät des Gyms, über das die Übung ausführbar ist (bei mehreren das zuletzt genutzte). Ohne Gym nichts
   * (FA-GYM-28). `ask`: mehrere passende Geräte ohne bekanntes, die Zusammenfassung fragt nach.
   */
  async reportSkip(
    gymId: string | null,
    exerciseId: string,
    reason: string,
  ): Promise<GymEquipment | 'ask' | 'none'> {
    const status = skipStatus(reason);
    if (!gymId || !status || !this.allowed(gymId, status)) return 'none';
    const candidates = devicesFor(
      exerciseId,
      this.executability.executableIn(gymId),
      this.equipment.inGym(gymId),
    );
    if (candidates.length === 0) return 'none';
    const lastUsed =
      candidates.length > 1
        ? await this.exerciseSettings.lastUsedEquipment(exerciseId, gymId)
        : null;
    const target = skipTarget(candidates, lastUsed);
    if (typeof target === 'string') return target;
    await this.equipment.report(target, status, 'skip');
    return target;
  }

  /**
   * Die eine Karte nach dem Training: zuerst die Nachfrage, welches Gerät beim Überspringen gemeint war, sonst
   * „Stimmt das noch?“ (wenn eingeschaltet). Je Einheit nur einmal; `null` ohne Gym oder wenn nichts zu fragen ist.
   */
  async card(session: UpkeepSession): Promise<UpkeepCard | null> {
    const gymId = session.gymId;
    if (!gymId || (await this.asked(session.id))) return null;
    const card = await this.next(gymId, session);
    // Wer die Seite ohne Antwort verlässt, wird zu dieser Einheit nicht noch einmal gefragt
    if (card) await this.markAsked(session.id);
    return card;
  }

  private async next(gymId: string, session: UpkeepSession): Promise<UpkeepCard | null> {
    const which = this.skipQuestion(gymId, session);
    if (which) return { kind: 'which', question: which };
    // Mit „Nur ansehen“ (#89) keine Frage: „Stimmt“ und „Nicht mehr da“ wären Pflege
    if (!this.device.gymQuestions() || this.viewOnly(gymId)) return null;
    const item = await this.equipment
      .question(gymId, session.exerciseIds, await this.snoozed(), this.now())
      .catch(() => null);
    return item ? { kind: 'confirm', item: this.equipment.item(item.id) ?? item } : null;
  }

  /** „Welches Gerät?“: meldet das gewählte und merkt es als zuletzt genutzt. */
  async chooseSkipDevice(
    session: UpkeepSession,
    question: SkipQuestion,
    item: GymEquipment,
  ): Promise<void> {
    await this.equipment.report(item, question.status, 'skip');
    if (session.gymId)
      await this.exerciseSettings.linkEquipment(question.skip.exerciseId, session.gymId, item.id);
  }

  /** Antwort auf „Stimmt das noch?“. */
  async answer(item: GymEquipment, answer: QuestionAnswer): Promise<void> {
    const status = answerStatus(answer);
    if (status === null) await this.equipment.confirm(item, 'question');
    else await this.equipment.report(item, status, 'question');
  }

  /** „Überspringen“: dasselbe Gerät 14 Tage nicht erneut fragen. */
  async skip(item: GymEquipment): Promise<void> {
    const db = await this.store.database();
    const until = this.now().getTime() + QUESTION_SNOOZE_DAYS * DAY_MS;
    const current = await this.snoozeMap();
    await db.meta.put({ key: SNOOZE_KEY, value: { ...current, [item.id]: until } });
  }

  private skipQuestion(gymId: string, session: UpkeepSession): SkipQuestion | null {
    // Alle Geräte des Gyms mit der Übung, auch die gerade gemeldeten (für die Person nicht mehr ausführbar)
    const items = this.equipment.items().filter((item) => item.gymId === gymId);
    for (const skip of session.equipmentSkips) {
      const status = skipStatus(skip.reason);
      if (!status || !this.allowed(gymId, status)) continue;
      const candidates = items.filter(
        (item) => item.status !== 'removed' && item.exerciseIds.includes(skip.exerciseId),
      );
      // Schon gemeldet (eindeutig oder über das zuletzt genutzte): nichts zu fragen
      if (candidates.length < 2 || candidates.some((item) => item.ownReport)) continue;
      return { skip, status, candidates };
    }
    return null;
  }

  /** Mitgenutztes Homegym mit „Nur ansehen“ (#89): nur „Defekt“ und „wieder verfügbar“ melden. */
  private viewOnly(gymId: string): boolean {
    const gym = this.gyms.mirrored(gymId);
    return gym !== null && !canMaintainGym(gym);
  }

  private allowed(gymId: string, status: EquipmentStatus): boolean {
    return status !== 'removed' || !this.viewOnly(gymId);
  }

  private async snoozeMap(): Promise<Record<string, number>> {
    const db = await this.store.database();
    const value = (await db.meta.get(SNOOZE_KEY))?.value;
    if (!value || typeof value !== 'object') return {};
    const now = this.now().getTime();
    return Object.fromEntries(
      Object.entries(value as Record<string, unknown>).filter(
        (entry): entry is [string, number] => typeof entry[1] === 'number' && entry[1] > now,
      ),
    );
  }

  private async snoozed(): Promise<string[]> {
    return Object.keys(await this.snoozeMap());
  }

  private async asked(sessionId: string): Promise<boolean> {
    const db = await this.store.database();
    const value = (await db.meta.get(ASKED_KEY))?.value;
    return Array.isArray(value) && value.includes(sessionId);
  }

  private async markAsked(sessionId: string): Promise<void> {
    const db = await this.store.database();
    const value = (await db.meta.get(ASKED_KEY))?.value;
    const list = (Array.isArray(value) ? (value as string[]) : []).filter((id) => id !== sessionId);
    await db.meta.put({ key: ASKED_KEY, value: [...list, sessionId].slice(-ASKED_LIMIT) });
  }
}
