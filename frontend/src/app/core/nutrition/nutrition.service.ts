import { Injectable, computed, inject } from '@angular/core';

import { AccountService } from '../auth/account.service';
import { deviceZone } from '../dashboard/dashboard.service';
import { LOCAL_NOW, LocalChangeError, LocalStore } from '../offline/local-store.service';
import {
  DEFAULT_GOALS,
  FOOD_ENTRY_ENTITY,
  type FoodEntry,
  type FoodInput,
  NUTRITION_DAY_ENTITY,
  NUTRITION_GOALS_ENTITY,
  type NutritionDay,
  type NutritionGoals,
  calendarDay,
  goalsFor,
  normalizeGrams,
  nutritionDayId,
  toFoodEntry,
  toGoals,
  toNutritionDay,
} from './nutrition';

/**
 * Ernährung der Person (#93, ADR 0066): liest aus der lokalen Kopie (auch offline) und schreibt über
 * `LocalStore.write` in die Warteschlange. Wasser geht als Differenz (`waterDeltaMl`) an den Server, der addiert; so
 * gehen gleichzeitige Einträge auf zwei Geräten nicht verloren. Tage liegen in der Zeitzone des Geräts.
 */
@Injectable({ providedIn: 'root' })
export class NutritionService {
  private readonly store = inject(LocalStore);
  private readonly account = inject(AccountService);
  private readonly now = inject(LOCAL_NOW);
  /** Schreibvorgänge nacheinander, damit aus zwei schnellen Tippern nicht zweimal „anlegen“ wird. */
  private queue: Promise<unknown> = Promise.resolve();

  /** Alle Einträge (für Tag, Verlauf und „Häufig“); `null`, solange die lokale Datenbank lädt. */
  readonly entries = this.store.live(
    async (db) => (await db.records(FOOD_ENTRY_ENTITY).toArray()).map(toFoodEntry),
    null as FoodEntry[] | null,
  );

  readonly days = this.store.live(
    async (db) => (await db.records(NUTRITION_DAY_ENTITY).toArray()).map(toNutritionDay),
    [] as NutritionDay[],
  );

  private readonly storedGoals = this.store.live(
    async (db) => toGoals(await db.records(NUTRITION_GOALS_ENTITY).toCollection().first()),
    null as NutritionGoals | null,
  );

  /** Aktuelle Ziele; ohne gespeicherte die Startwerte. */
  readonly goals = computed(() => this.storedGoals() ?? DEFAULT_GOALS);

  /** Heute in der Zeitzone des Geräts. */
  today(): string {
    return calendarDay(this.now(), deviceZone());
  }

  entriesOn(date: string): FoodEntry[] {
    return (this.entries() ?? []).filter((entry) => entry.date === date);
  }

  dayOn(date: string): NutritionDay | undefined {
    return this.days().find((day) => day.date === date);
  }

  goalsOn(date: string): NutritionGoals {
    return goalsFor(this.dayOn(date), this.goals(), date, this.today());
  }

  /** Neuer Eintrag am Tag `date`; Zeitpunkt jetzt. */
  add(date: string, input: FoodInput, favorite = false): Promise<string> {
    const id = crypto.randomUUID();
    return this.enqueue(async () => {
      await this.store.write({
        entity: FOOD_ENTRY_ENTITY,
        id,
        op: 'CREATE',
        patch: { ...fields(input), date, eatenAt: this.now().toISOString(), favorite },
      });
      return id;
    });
  }

  /** Ändert einen Eintrag; nur die geänderten Felder gehen an den Server. */
  update(entry: FoodEntry, input: FoodInput): Promise<void> {
    const next = fields(input);
    const patch = Object.fromEntries(
      Object.entries(next).filter(([field, value]) => entry[field as keyof FoodEntry] !== value),
    );
    if (Object.keys(patch).length === 0) return Promise.resolve();
    return this.enqueue(async () => {
      await this.store.write({ entity: FOOD_ENTRY_ENTITY, id: entry.id, op: 'UPDATE', patch });
    });
  }

  toggleFavorite(entry: FoodEntry): Promise<void> {
    return this.enqueue(async () => {
      await this.store.write({
        entity: FOOD_ENTRY_ENTITY,
        id: entry.id,
        op: 'UPDATE',
        patch: { favorite: !entry.favorite },
      });
    });
  }

  remove(entry: FoodEntry): Promise<void> {
    return this.enqueue(async () => {
      await this.store.write({ entity: FOOD_ENTRY_ENTITY, id: entry.id, op: 'DELETE' });
    });
  }

  /** Rückgängig nach dem Löschen: legt den Eintrag mit neuer ID wieder an (Löschen gewinnt auf dem Server). */
  restore(entry: FoodEntry): Promise<string> {
    const id = crypto.randomUUID();
    const patch: Record<string, unknown> = { ...entry };
    delete patch['id'];
    return this.enqueue(async () => {
      await this.store.write({ entity: FOOD_ENTRY_ENTITY, id, op: 'CREATE', patch });
      return id;
    });
  }

  /** Wasser am Tag ändern, auch über das Ziel hinaus; negative Werte nehmen zurück (nie unter 0). */
  addWater(date: string, deltaMl: number): Promise<void> {
    return this.enqueue(async () => {
      const profileId = await this.profileId();
      if (!profileId) return;
      const id = await nutritionDayId(profileId, date);
      const db = await this.store.database();
      const existing = await db.records(NUTRITION_DAY_ENTITY).get(id);
      const change = { entity: NUTRITION_DAY_ENTITY, id, patch: { date, waterDeltaMl: deltaMl } };
      try {
        await this.store.write({ ...change, op: existing ? 'UPDATE' : 'CREATE' });
      } catch (error) {
        // Der Abgleich hat den Tag zwischen Lesen und Schreiben angelegt
        if (!(error instanceof LocalChangeError) || error.reason !== 'exists') throw error;
        await this.store.write({ ...change, op: 'UPDATE' });
      }
    });
  }

  /** Ändert Tagesziele; gelten ab heute (vergangene Tage behalten ihre Momentaufnahme). */
  saveGoals(goals: Partial<NutritionGoals>): Promise<void> {
    return this.enqueue(async () => {
      const id = await this.profileId();
      if (!id) return;
      const db = await this.store.database();
      const existing = await db.records(NUTRITION_GOALS_ENTITY).get(id);
      // Nur geänderte Felder: „neuester gewinnt“ je Feld, ein unveränderter Wert würde sonst die Änderung eines
      // anderen Geräts an diesem Feld überschreiben
      const changed = existing ? changedGoals(existing, goals) : goals;
      if (Object.keys(changed).length === 0) return;
      const patch = existing ? changed : { ...DEFAULT_GOALS, ...goals };
      const change = { entity: NUTRITION_GOALS_ENTITY, id, patch };
      try {
        await this.store.write({ ...change, op: existing ? 'UPDATE' : 'CREATE' });
      } catch (error) {
        if (!(error instanceof LocalChangeError) || error.reason !== 'exists') throw error;
        const stored = await db.records(NUTRITION_GOALS_ENTITY).get(id);
        const update = stored ? changedGoals(stored, goals) : goals;
        if (Object.keys(update).length > 0)
          await this.store.write({ ...change, op: 'UPDATE', patch: update });
      }
    });
  }

  private async profileId(): Promise<string | null> {
    return this.account.account()?.id ?? (await this.store.profileId());
  }

  private enqueue<T>(work: () => Promise<T>): Promise<T> {
    const result = this.queue.then(work);
    this.queue = result.catch(() => undefined);
    return result;
  }
}

function changedGoals(
  stored: Readonly<Record<string, unknown>>,
  goals: Partial<NutritionGoals>,
): Partial<NutritionGoals> {
  return Object.fromEntries(
    Object.entries(goals).filter(([field, value]) => stored[field] !== value),
  ) as Partial<NutritionGoals>;
}

function fields(input: FoodInput): Record<string, unknown> {
  return {
    name: input.name.trim(),
    kcal: input.kcal,
    proteinG: normalizeGrams(input.proteinG),
    carbsG: normalizeGrams(input.carbsG),
    fatG: normalizeGrams(input.fatG),
    meal: input.meal,
  };
}
