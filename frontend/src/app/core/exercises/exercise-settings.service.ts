import { Injectable, inject } from '@angular/core';

import { AccountService } from '../auth/account.service';
import type { LocalDb } from '../offline/local-db';
import {
  LOCAL_NOW,
  LocalChangeError,
  LocalStore,
  type LocalChange,
} from '../offline/local-store.service';
import {
  EQUIPMENT_SETTING_ENTITY,
  EXERCISE_SETTING_ENTITY,
  cleanEntries,
  equipmentSettingId,
  exerciseSettingId,
  toEquipmentSetting,
  toExerciseSetting,
  type EquipmentEntry,
  type EquipmentSetting,
  type ExerciseSetting,
  type SettingSource,
} from './exercise-settings';

/** Was sich an einer Übungseinstellung ändert; `null` leert ein Feld („zurücksetzen“). */
export type ExerciseSettingPatch = {
  -readonly [K in 'trackingType' | 'params' | 'setCount' | 'restSeconds']?:
    ExerciseSetting[K] | null;
};

/** Eine Änderung je Übung: Übungseinstellung und/oder Geräteeinstellungen (`null` leert die Liste). */
export interface SettingUpdate {
  readonly exerciseId: string;
  readonly setting?: ExerciseSettingPatch;
  readonly entries?: readonly EquipmentEntry[] | null;
}

/** Stand einer Übung für Anzeige und Training. */
export interface ExerciseSettingsOf {
  readonly setting?: ExerciseSetting;
  readonly equipment?: EquipmentSetting;
}

/**
 * Übungs- und Geräteeinstellungen der Person (#71, ADR 0044): lesen über `LocalStore.live`, schreiben über
 * `LocalStore.write` und die Warteschlange, „neuester gewinnt“ je Feld. Die IDs leitet jedes Gerät aus Person und
 * Übung ab; so führt der Server Änderungen zweier Geräte am selben Datensatz zusammen. Geräteeinstellungen gibt es je
 * Gym (#86, E-34): Das Training liest die des Gyms mit Rückfall auf „ohne Gym“ und speichert für sein Gym.
 */
@Injectable({ providedIn: 'root' })
export class ExerciseSettingsService {
  private readonly store = inject(LocalStore);
  private readonly account = inject(AccountService);
  private readonly now = inject(LOCAL_NOW);
  private queue: Promise<unknown> = Promise.resolve();

  /** Alle Übungseinstellungen je Übung, live (auch von anderen Geräten). */
  readonly settings = this.store.live(
    async (db) =>
      new Map(
        (await db.records(EXERCISE_SETTING_ENTITY).toArray())
          .map(toExerciseSetting)
          .map((setting) => [setting.exerciseId, setting] as const),
      ),
    new Map<string, ExerciseSetting>(),
  );

  /** Geräteeinstellungen „ohne Gym“ je Übung, live. */
  readonly equipment = this.store.live(
    async (db) =>
      new Map(
        (await db.records(EQUIPMENT_SETTING_ENTITY).toArray())
          .map(toEquipmentSetting)
          .filter((setting) => setting.gymId === null)
          .map((setting) => [setting.exerciseId, setting] as const),
      ),
    new Map<string, EquipmentSetting>(),
  );

  /**
   * Liest den Stand für mehrere Übungen direkt (z. B. beim Start eines Trainings). Geräteeinstellungen des Gyms gehen
   * vor, sonst die „ohne Gym“ (#86).
   */
  async forExercises(
    exerciseIds: readonly string[],
    gymId: string | null = null,
  ): Promise<Map<string, ExerciseSettingsOf>> {
    const db = await this.store.database();
    const ids = [...new Set(exerciseIds)];
    const settings = await db
      .records(EXERCISE_SETTING_ENTITY)
      .where('exerciseId')
      .anyOf(ids)
      .toArray();
    const equipment = await db
      .records(EQUIPMENT_SETTING_ENTITY)
      .where('exerciseId')
      .anyOf(ids)
      .toArray();
    const result = new Map<string, ExerciseSettingsOf>();
    for (const record of settings) {
      const setting = toExerciseSetting(record);
      result.set(setting.exerciseId, { ...result.get(setting.exerciseId), setting });
    }
    const inGym = new Map<string, EquipmentSetting>();
    const anywhere = new Map<string, EquipmentSetting>();
    for (const record of equipment) {
      const item = toEquipmentSetting(record);
      if (item.gymId === null) anywhere.set(item.exerciseId, item);
      else if (item.gymId === gymId) inGym.set(item.exerciseId, item);
    }
    for (const exerciseId of ids) {
      // Eintrag des Gyms gewinnt; eine leere Liste dort heißt „nichts eingestellt“, dann gilt „ohne Gym“
      const own = inGym.get(exerciseId);
      const item = own && own.entries.length > 0 ? own : (anywhere.get(exerciseId) ?? own);
      if (item) result.set(exerciseId, { ...result.get(exerciseId), equipment: item });
    }
    return result;
  }

  /** Zuletzt genutztes Gerät einer Übung im Gym (#87) oder `null`. */
  async lastUsedEquipment(exerciseId: string, gymId: string): Promise<string | null> {
    const owner = this.account.account()?.id ?? (await this.store.profileId());
    if (!owner) return null;
    const db = await this.store.database();
    const record = await db
      .records(EQUIPMENT_SETTING_ENTITY)
      .get(await equipmentSettingId(owner, exerciseId, gymId));
    return record ? (toEquipmentSetting(record).gymEquipmentId ?? null) : null;
  }

  /**
   * Merkt das Gerät, an dem die Übung im Gym zuletzt lief (#87): die Gerätemeldung beim Überspringen und die stille
   * Bestätigung nach dem Training nehmen dann dieses, wenn mehrere passen.
   */
  linkEquipment(exerciseId: string, gymId: string, gymEquipmentId: string): Promise<void> {
    const work = this.queue.then(async () => {
      const owner = this.account.account()?.id ?? (await this.store.profileId());
      if (!owner) return;
      const db = await this.store.database();
      const id = await equipmentSettingId(owner, exerciseId, gymId);
      const existing = await db.records(EQUIPMENT_SETTING_ENTITY).get(id);
      if (existing && existing['gymEquipmentId'] === gymEquipmentId) return;
      await this.store.write({
        entity: EQUIPMENT_SETTING_ENTITY,
        id,
        op: existing ? 'UPDATE' : 'CREATE',
        patch: existing
          ? { gymEquipmentId }
          : { exerciseId, gymId, gymEquipmentId, changedAt: this.now().toISOString() },
      });
    });
    this.queue = work.catch(() => undefined);
    return work;
  }

  /** Ändert eine Übungseinstellung (Konfigurator, Bibliothek); wirkt sofort und offline. */
  save(exerciseId: string, setting: ExerciseSettingPatch, source: SettingSource): Promise<void> {
    return this.apply([{ exerciseId, setting }], source);
  }

  /** Ersetzt die Geräteeinstellungen einer Übung. */
  saveEquipment(exerciseId: string, entries: readonly EquipmentEntry[]): Promise<void> {
    return this.apply([{ exerciseId, entries }], 'configurator');
  }

  /** „Zurücksetzen“ (FA-SET-EX-04): alle Felder leer; es gelten wieder Plan und Übung. */
  reset(exerciseId: string): Promise<void> {
    return this.apply(
      [
        {
          exerciseId,
          setting: { trackingType: null, params: null, setCount: null, restSeconds: null },
          entries: null,
        },
      ],
      'configurator',
    );
  }

  private apply(updates: readonly SettingUpdate[], source: SettingSource): Promise<void> {
    const work = this.queue.then(async () => {
      const changes = await this.changes(updates, source);
      if (changes.length === 0) return;
      try {
        await this.store.writeAll(changes);
      } catch (error) {
        // Der Abgleich hat einen Datensatz zwischen Lesen und Schreiben angelegt: noch einmal mit dem neuen Stand
        if (!(error instanceof LocalChangeError)) throw error;
        await this.store.writeAll(await this.changes(updates, source));
      }
    });
    this.queue = work.catch(() => undefined);
    return work;
  }

  /**
   * Operationen für die Warteschlange, ohne sie zu schreiben (das Training schreibt sie zusammen mit der Einheit in
   * einer Transaktion, docs/02 §4.3a). Leere Änderungen entfallen.
   */
  async changes(
    updates: readonly SettingUpdate[],
    source: SettingSource,
    gymId: string | null = null,
  ): Promise<LocalChange[]> {
    const db = await this.store.database();
    const owner = this.account.account()?.id ?? (await this.store.profileId());
    if (!owner) return [];
    const changedAt = this.now().toISOString();
    const result: LocalChange[] = [];
    for (const update of updates) {
      if (update.setting && Object.keys(update.setting).length > 0) {
        const id = await exerciseSettingId(owner, update.exerciseId);
        result.push({
          entity: EXERCISE_SETTING_ENTITY,
          id,
          op: (await exists(db, EXERCISE_SETTING_ENTITY, id)) ? 'UPDATE' : 'CREATE',
          patch: { exerciseId: update.exerciseId, ...update.setting, source, changedAt },
        });
      }
      if (update.entries !== undefined) {
        const id = await equipmentSettingId(owner, update.exerciseId, gymId);
        const entries = update.entries === null ? null : cleanEntries(update.entries);
        result.push({
          entity: EQUIPMENT_SETTING_ENTITY,
          id,
          op: (await exists(db, EQUIPMENT_SETTING_ENTITY, id)) ? 'UPDATE' : 'CREATE',
          patch: {
            exerciseId: update.exerciseId,
            gymId,
            entries: entries && entries.length > 0 ? entries : null,
            changedAt,
          },
        });
      }
    }
    return result;
  }
}

async function exists(db: LocalDb, entity: string, id: string): Promise<boolean> {
  return (await db.records(entity).get(id)) !== undefined;
}
