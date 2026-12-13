import { HttpClient, HttpErrorResponse, HttpParams } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { firstValueFrom } from 'rxjs';

import { ConnectivityService } from '../offline/connectivity.service';
import type { LocalDb, LocalRecord } from '../offline/local-db';
import { type LocalChange, LocalStore } from '../offline/local-store.service';
import { SyncService } from '../offline/sync.service';
import {
  DEFAULT_EQUIPMENT_TYPES,
  EQUIPMENT_LIMITS,
  EQUIPMENT_MODEL_ENTITY,
  type EquipmentModel,
  type EquipmentModelDraft,
  type EquipmentStatus,
  type EquipmentType,
  type EquipmentValues,
  GYM_EQUIPMENT_ENTITY,
  type GymEquipment,
  WEIGHT_FIELDS,
  type WeightField,
  adoptedEquipment,
  blankToNull,
  matchesModel,
  modelOf,
  toEquipmentModel,
  toGymEquipment,
} from './equipment';
import { canRemoveAtOnce, chooseQuestion, questionDevice } from './equipment-upkeep';

/** Woher eine Pflege kommt (nur Zähler auf dem Server, `EquipmentInput.Via`). */
export type EquipmentVia = 'list' | 'skip' | 'question';

/** Höchstzahl Übungen bzw. ausgeschlossener Geräte einer Bestätigungsfrage (`GymEquipmentService.QUESTION_LIMIT`). */
const QUESTION_LIMIT = 200;

/** Lese-Cache der Arten (ändern sich praktisch nie). */
const TYPES_CACHE_KEY = 'equipment-types';
const TYPES_CACHE_MS = 7 * 24 * 60 * 60_000;

export interface EquipmentSearchResult {
  readonly models: readonly EquipmentModel[];
  /** Ohne Verbindung: nur Datensätze, die dieses Gerät kennt. */
  readonly offline: boolean;
}

/**
 * Zustand eines Geräts mit offener Operation: `sending` (wartet), `later` (Tageslimit oder Ausschluss, `retryAt`),
 * `rejected` (abgelehnt, `errorKey`, verwerfen über `discard`).
 */
export type LocalEquipmentState =
  | { readonly kind: 'sending' }
  | { readonly kind: 'later'; readonly reason: string; readonly retryAt: string }
  | { readonly kind: 'rejected'; readonly conflictId: string; readonly errorKey?: string };

/** Eintrag für eine Kopie: Datensatz des Quell-Geräts mit Anzahl, Bereich und Werten. */
export interface ChecklistEntry {
  /** ID des Quell-Geräts bzw. für „Anderes Gerät hinzufügen“ eine neue. */
  readonly key: string;
  readonly model: EquipmentModel;
  readonly values: EquipmentValues;
  readonly checked: boolean;
  /** Aus der Vorlage (sonst über „Anderes Gerät hinzufügen“). */
  readonly fromSource: boolean;
}

/** Ergebnis der Übernahme aus Vorlage oder Herstellermodellen (#135). */
export type AdoptAllResult =
  | { readonly kind: 'saved'; readonly adopted: number; readonly failed: number }
  | { readonly kind: 'queued'; readonly adopted: number };

export type CopyResult =
  | {
      readonly kind: 'copied';
      readonly confirmed: number;
      readonly kept: number;
      readonly failed: number;
    }
  | { readonly kind: 'queued'; readonly adopted: number };

/**
 * Geräte im Client (#84, ADR 0057): Bestand der Gyms in der Tabelle `gym-equipment` (Spiegel der Bereichsänderungen
 * und beim Öffnen frisch vom Server), eigene Erfassungen in `equipment-model`. Jede Pflege (Übernehmen, Erfassen,
 * Ändern, Bestätigen, Melden, Entfernen) geht als Gemeinschaftsoperation über die Warteschlange und steht sofort
 * lokal; nur die Kopie eines Gyms (`copy-from` plus Sammelpflege) braucht Verbindung.
 */
@Injectable({ providedIn: 'root' })
export class EquipmentStore {
  private readonly http = inject(HttpClient);
  private readonly store = inject(LocalStore);
  private readonly sync = inject(SyncService);
  private readonly connectivity = inject(ConnectivityService);

  /** Alle bekannten Gym-Geräte (auch entfernte), lokal. */
  readonly items = this.store.live(
    async (db) => (await db.records(GYM_EQUIPMENT_ENTITY).toArray()).map(toGymEquipment),
    [] as GymEquipment[],
  );

  /** Zustand der Geräte mit offener Operation, nach ID. */
  readonly localStates = this.store.live(async (db) => {
    const states = new Map<string, LocalEquipmentState>();
    const conflicts = await db.conflicts
      .filter((item) => item.entity === GYM_EQUIPMENT_ENTITY)
      .toArray();
    for (const entry of await db.outbox
      .filter((item) => item.entity === GYM_EQUIPMENT_ENTITY)
      .toArray()) {
      const conflict = conflicts.find((item) => item.id === entry.idempotencyKey);
      if (conflict)
        states.set(entry.id, {
          kind: 'rejected',
          conflictId: conflict.id,
          errorKey: conflict.errorKey,
        });
      else if (entry.notBefore && entry.lastError)
        states.set(entry.id, { kind: 'later', reason: entry.lastError, retryAt: entry.notBefore });
      else if (!states.has(entry.id)) states.set(entry.id, { kind: 'sending' });
    }
    return states;
  }, new Map<string, LocalEquipmentState>());

  /** Bestand eines Gyms aus der lokalen Tabelle (ohne entfernte). */
  inGym(gymId: string): GymEquipment[] {
    return this.items().filter((item) => item.gymId === gymId && item.status !== 'removed');
  }

  item(id: string): GymEquipment | null {
    return this.items().find((item) => item.id === id) ?? null;
  }

  /**
   * Lädt den Bestand eines Gyms vom Server in die lokale Tabelle (Geräte mit offener Operation bleiben, wie sie sind).
   * Ohne Verbindung oder bei Serverfehlern bleibt der lokale Stand; `false` heißt „nicht aufgefrischt“.
   */
  async refresh(gymId: string): Promise<boolean> {
    if (this.connectivity.offline()) return false;
    let list: { areas: { items: Record<string, unknown>[] }[] };
    try {
      list = await firstValueFrom(
        this.http.get<{ areas: { items: Record<string, unknown>[] }[] }>(
          `/api/gyms/${encodeURIComponent(gymId)}/equipment`,
        ),
      );
    } catch (error) {
      if (unreachable(error) || isNotFound(error)) return false;
      throw error;
    }
    const items = list.areas.flatMap((area) => area.items);
    await this.replaceGym(gymId, items);
    return true;
  }

  /** Bestand eines anderen Gyms (Vorlage der Kopie), online frisch, sonst lokal. */
  async inventoryOf(gymId: string): Promise<GymEquipment[] | null> {
    if (await this.refresh(gymId)) return this.read(gymId);
    const local = await this.read(gymId);
    return local.length > 0 ? local : null;
  }

  /** Arten mit Vorsortierung; ohne Antwort die eingebaute Zuordnung. */
  async types(): Promise<readonly EquipmentType[]> {
    const cached = await this.store.cached<EquipmentType[]>(TYPES_CACHE_KEY).catch(() => undefined);
    if (cached) return cached;
    if (this.connectivity.offline()) return DEFAULT_EQUIPMENT_TYPES;
    try {
      const types = await firstValueFrom(this.http.get<EquipmentType[]>('/api/equipment-types'));
      const compact = types.map(({ id, libraryEquipment }) => ({ id, libraryEquipment }));
      await this.store.cache(TYPES_CACHE_KEY, compact, TYPES_CACHE_MS).catch(() => undefined);
      return compact;
    } catch {
      return DEFAULT_EQUIPMENT_TYPES;
    }
  }

  /**
   * Gerätesuche (FA-GYM-08): online über den Server (Anbieter des Gyms zuerst, dann Verbreitung), ohne Verbindung
   * über die Datensätze, die dieses Gerät aus Gym-Geräten und eigenen Erfassungen kennt.
   */
  async search(query: string, gymId: string | null): Promise<EquipmentSearchResult> {
    if (this.connectivity.online()) {
      try {
        const params = new HttpParams().set('q', query.trim()).set('size', 20);
        const get = (withGym: boolean) =>
          firstValueFrom(
            this.http.get<{ items: Record<string, unknown>[] }>('/api/equipment-models', {
              params: withGym && gymId ? params.set('gymId', gymId) : params,
            }),
          );
        // Ein eben angelegtes Gym kennt der Server erst nach dem Abgleich (404); dann ohne Vorsortierung nach Anbieter
        const page = await get(true).catch((error: unknown) => {
          if (gymId && isNotFound(error)) return get(false);
          throw error;
        });
        return { models: page.items.map(toEquipmentModel), offline: false };
      } catch (error) {
        if (!unreachable(error) && !isNotFound(error)) throw error;
      }
    }
    const known = await this.knownModels();
    return { models: known.filter((model) => matchesModel(model, query)), offline: true };
  }

  /** Datensatz mit seinen Werten (für „Wert des Datensatzes“); ohne Verbindung der lokal bekannte Stand. */
  async model(id: string): Promise<EquipmentModel | null> {
    if (this.connectivity.online()) {
      try {
        return toEquipmentModel(
          await firstValueFrom(
            this.http.get<Record<string, unknown>>(
              `/api/equipment-models/${encodeURIComponent(id)}`,
            ),
          ),
        );
      } catch (error) {
        if (!unreachable(error) && !isNotFound(error)) throw error;
      }
    }
    return (await this.knownModels()).find((model) => model.id === id) ?? null;
  }

  /** Übernimmt einen Datensatz ins Gym (gilt als Bestätigung); liefert die ID des Geräts. */
  async adopt(gymId: string, model: EquipmentModel, values: EquipmentValues = {}): Promise<string> {
    const id = crypto.randomUUID();
    await this.store.write(this.adoptChange(id, gymId, model, values));
    void this.sync.sync();
    return id;
  }

  /**
   * Erfasst ein neues Gerät (FA-GYM-31) und übernimmt es ins Gym, beides in einer Transaktion der Warteschlange
   * (das Gym-Gerät wartet auf den Datensatz, `ENTITY_DEPENDENCIES`). Ohne Übungen trägt es „Übungen fehlen“.
   */
  async create(
    gymId: string,
    draft: EquipmentModelDraft,
    values: EquipmentValues = {},
  ): Promise<{ modelId: string; equipmentId: string }> {
    const modelId = crypto.randomUUID();
    const equipmentId = crypto.randomUUID();
    const patch = modelPatch(draft);
    const model: EquipmentModel = toEquipmentModel({ ...patch, id: modelId, origin: 'member' });
    await this.store.writeAll([
      { entity: EQUIPMENT_MODEL_ENTITY, id: modelId, op: 'COMMUNITY', patch },
      this.adoptChange(equipmentId, gymId, model, values),
    ]);
    void this.sync.sync();
    return { modelId, equipmentId };
  }

  /**
   * Ändert Anzahl, Bereich oder Gewichte am Gym-Gerät (gilt als Bestätigung). Ein Gewicht `null` heißt „wieder wie
   * der Datensatz“ (`modelValues` liefert dann den Wert für die lokale Anzeige).
   */
  async update(
    item: GymEquipment,
    values: EquipmentValues,
    modelValues: Partial<Record<WeightField, number | null>> = {},
  ): Promise<void> {
    const patch: Record<string, unknown> = { action: 'update' };
    const record: Record<string, unknown> = { unverified: false };
    if (values.quantity !== undefined) {
      patch['quantity'] = values.quantity;
      record['quantity'] = values.quantity;
    }
    if (values.area !== undefined) {
      patch['area'] = blankToNull(values.area);
      record['area'] = patch['area'];
    }
    for (const field of WEIGHT_FIELDS) {
      if (values[field] === undefined) continue;
      patch[field] = values[field];
      const reset = values[field] === null;
      record[field] = reset ? (modelValues[field] ?? item[field]) : values[field];
      record[`${field}Custom`] = !reset;
    }
    if (Object.keys(patch).length === 1) return;
    await this.write(item, patch, record);
  }

  /**
   * „Stimmt“ (FR-20): ein Tippen. Widerspricht offenen Meldungen anderer und erledigt die eigene (#87); `via` nur für
   * Zähler (Antwort auf „Stimmt das noch?“).
   */
  confirm(item: GymEquipment, via: EquipmentVia = 'list'): Promise<void> {
    const status = item.effectiveStatus ?? (item.ownReport ? 'available' : item.status);
    return this.write(item, via === 'list' ? { action: 'confirm' } : { action: 'confirm', via }, {
      unverified: false,
      stale: false,
      lastConfirmedAt: new Date().toISOString(),
      status,
      ownReport: null,
      pendingStatus: null,
      pendingByOthers: false,
      pendingEffectiveAt: null,
    });
  }

  /**
   * Meldet „defekt“, „nicht mehr da“ oder „wieder verfügbar“; gilt für die Person sofort, für alle nach E-18 (#87).
   * Die Wartezeit läuft ab dem Melden auf diesem Gerät (Zeitpunkt der Operation), auch offline.
   */
  report(item: GymEquipment, status: EquipmentStatus, via: EquipmentVia = 'list'): Promise<void> {
    const patch: Record<string, unknown> = { action: 'report', status };
    if (via !== 'list') patch['via'] = via;
    return this.write(
      item,
      patch,
      status === 'available'
        ? {
            status,
            ownReport: null,
            effectiveStatus: 'available',
            pendingStatus: null,
            pendingByOthers: false,
            pendingEffectiveAt: null,
          }
        : { status, ownReport: status },
    );
  }

  /**
   * Nächste offene Bestätigungsfrage (FA-GYM-11): online vom Server, ohne Verbindung mit derselben Regel aus dem
   * lokalen Bestand (`chooseQuestion`). `null`, wenn nichts zu fragen ist.
   */
  async question(
    gymId: string,
    exerciseIds: readonly string[],
    excludedIds: readonly string[],
    now = new Date(),
  ): Promise<GymEquipment | null> {
    const ids = [...new Set(exerciseIds)].slice(0, QUESTION_LIMIT);
    const excluded = [...new Set(excludedIds)].slice(0, QUESTION_LIMIT);
    if (ids.length === 0) return null;
    if (!this.connectivity.offline()) {
      try {
        const response = await firstValueFrom(
          this.http.post<Record<string, unknown> | null>(
            `/api/gyms/${encodeURIComponent(gymId)}/confirmation-question`,
            { exerciseIds: ids, excludedIds: excluded },
            { observe: 'response' },
          ),
        );
        return response.status === 204 || !response.body ? null : toGymEquipment(response.body);
      } catch (error) {
        if (!unreachable(error) && !isNotFound(error)) throw error;
        if (isNotFound(error)) return null;
      }
    }
    const devices = (await this.read(gymId)).map((item) => ({ ...questionDevice(item), item }));
    return chooseQuestion(devices, new Set(ids), new Set(excluded), now)?.item ?? null;
  }

  /**
   * „Aus dem Gym nehmen“ (ADR 0119): sofort für alle, wenn die Person es darf (`canRemoveAtOnce`); sonst ist es eine
   * Stimme zum Entfernen, die für die Person sofort gilt.
   */
  remove(item: GymEquipment, homegym = false): Promise<void> {
    return this.write(
      item,
      { action: 'remove' },
      canRemoveAtOnce(item, homegym)
        ? { status: 'removed', effectiveStatus: 'removed' }
        : { status: 'removed', ownReport: 'removed' },
    );
  }

  /**
   * Entfernt ein Gerät als Administration (ADR 0119): nur online, sofort für alle, im Verlauf „von der
   * Administration“. Der Stand des Servers ersetzt den lokalen.
   */
  async removeAsAdmin(item: GymEquipment): Promise<void> {
    const result = await firstValueFrom(
      this.http.post<Record<string, unknown>>(
        `/api/admin/gyms/equipment/${encodeURIComponent(item.id)}/remove`,
        null,
      ),
    );
    await this.putServer([result]);
  }

  /**
   * Ergänzt Übungen am Datensatz für alle (FA-GYM-32) über die Warteschlange; lokal sofort an allen Geräten dieses
   * Datensatzes.
   */
  async addExercises(modelId: string, exerciseIds: readonly string[]): Promise<void> {
    if (exerciseIds.length === 0) return;
    const db = await this.store.database();
    const devices = db.records(GYM_EQUIPMENT_ENTITY);
    const merge = (record: LocalRecord | undefined) => {
      const ids = [...new Set([...((record?.['exerciseIds'] as string[]) ?? []), ...exerciseIds])];
      return { exerciseIds: ids, exercisesMissing: ids.length === 0 };
    };
    const own = await db.records(EQUIPMENT_MODEL_ENTITY).get(modelId);
    const device = own ? undefined : await devices.where('modelId').equals(modelId).first();
    await this.store.write({
      entity: EQUIPMENT_MODEL_ENTITY,
      id: modelId,
      op: 'COMMUNITY',
      patch: { exerciseIds: [...new Set(exerciseIds)].slice(0, EQUIPMENT_LIMITS.exercises) },
      record: merge(own ?? device),
    });
    await db.transaction('rw', devices, async () => {
      for (const item of await devices.where('modelId').equals(modelId).toArray())
        await devices.put({ ...item, ...merge(item) });
    });
    void this.sync.sync();
  }

  /** Verwirft eine abgelehnte Änderung; der Stand des Servers kommt mit dem nächsten Laden. */
  discard(conflictId: string): Promise<void> {
    return this.sync.resolve(conflictId, 'server');
  }

  /**
   * Kopie eines Gyms (FA-GYM-07) als eine Sammelpflege: Online und in ein Gym ohne Geräte `copy-from` (alles
   * „ungeprüft“), danach je abgehaktem Gerät Bestätigen bzw. Ändern der Anzahl, je nicht abgehaktem Entfernen oder
   * Stehenlassen (`keepUnchecked`), dazu „Anderes Gerät hinzufügen“ als Übernehmen. Ohne Verbindung, solange das Gym
   * noch nicht übertragen ist, oder wenn es schon Geräte hat, gehen nur die abgehakten über die Warteschlange.
   */
  async applyChecklist(
    gymId: string,
    sourceId: string,
    entries: readonly ChecklistEntry[],
    keepUnchecked: boolean,
  ): Promise<CopyResult> {
    const checked = entries.filter((entry) => entry.checked);
    if (
      this.connectivity.online() &&
      (await this.onServer(gymId)) &&
      this.inGym(gymId).length === 0
    ) {
      const copied = await this.copyOnline(gymId, sourceId, entries, keepUnchecked);
      if (copied) return copied;
    }
    await this.store.writeAll(
      checked.map((entry) =>
        this.adoptChange(crypto.randomUUID(), gymId, entry.model, entry.values),
      ),
    );
    void this.sync.sync();
    return { kind: 'queued', adopted: checked.length };
  }

  /**
   * Übernimmt viele Geräte auf einmal (#135, Abhakliste aus Vorlage oder Herstellermodellen, docs/02 §3.7.11): online
   * und mit übertragenem Gym als Sammelpflege (je Aufruf höchstens `EQUIPMENT_LIMITS.batch`), sonst – und für den Rest,
   * wenn die Verbindung mittendrin abreißt – über die Warteschlange. Jedes Gerät steht sofort lokal.
   */
  async adoptAll(
    gymId: string,
    entries: readonly { readonly model: EquipmentModel; readonly values: EquipmentValues }[],
  ): Promise<AdoptAllResult> {
    const changes = entries.map((entry) =>
      this.adoptChange(crypto.randomUUID(), gymId, entry.model, entry.values),
    );
    if (changes.length === 0) return { kind: 'saved', adopted: 0, failed: 0 };
    if (!this.connectivity.online() || !(await this.onServer(gymId))) {
      await this.store.writeAll(changes);
      void this.sync.sync();
      return { kind: 'queued', adopted: changes.length };
    }
    let adopted = 0;
    let failed = 0;
    for (let start = 0; start < changes.length; start += EQUIPMENT_LIMITS.batch) {
      const chunk = changes.slice(start, start + EQUIPMENT_LIMITS.batch);
      let response: { results: { status: string; equipment: Record<string, unknown> | null }[] };
      try {
        response = await firstValueFrom(
          this.http.post<typeof response>(
            `/api/gyms/${encodeURIComponent(gymId)}/equipment/batch`,
            { items: chunk.map((change) => ({ ...change.patch, id: change.id })) },
          ),
        );
      } catch (error) {
        if (!unreachable(error)) throw error;
        const rest = changes.slice(start);
        await this.store.writeAll(rest);
        void this.sync.sync();
        return { kind: 'queued', adopted: adopted + rest.length };
      }
      const applied: Record<string, unknown>[] = [];
      for (const result of response.results) {
        if (result.status === 'applied' && result.equipment) {
          applied.push(result.equipment);
          adopted++;
        } else if (result.status !== 'applied') failed++;
      }
      await this.putServer(applied);
    }
    return { kind: 'saved', adopted, failed };
  }

  private async copyOnline(
    gymId: string,
    sourceId: string,
    entries: readonly ChecklistEntry[],
    keepUnchecked: boolean,
  ): Promise<CopyResult | null> {
    // Nur wenn die Kopie selbst nicht durchgeht (keine Verbindung, Gym inzwischen nicht mehr leer), übernimmt der
    // Aufrufer über die Warteschlange; danach stehen die Kopien auf dem Server und dürfen nicht doppelt entstehen.
    let copy: { equipment: { areas: { items: Record<string, unknown>[] }[] } };
    try {
      copy = await firstValueFrom(
        this.http.post<typeof copy>(
          `/api/gyms/${encodeURIComponent(gymId)}/copy-from/${encodeURIComponent(sourceId)}`,
          {},
        ),
      );
    } catch (error) {
      if (unreachable(error) || isConflict(error)) return null;
      throw error;
    }
    const copied = copy.equipment.areas.flatMap((area) => area.items).map(toGymEquipment);
    await this.replaceGym(
      gymId,
      copy.equipment.areas.flatMap((area) => area.items),
    );

    // Kopien den Zeilen der Abhakliste zuordnen: gleicher Datensatz und Bereich, sonst nur Datensatz
    const pool = [...copied];
    const take = (entry: ChecklistEntry): GymEquipment | undefined => {
      const index = pool.findIndex(
        (item) =>
          item.modelId === entry.model.id && (item.area ?? null) === (entry.values.area ?? null),
      );
      const at = index >= 0 ? index : pool.findIndex((item) => item.modelId === entry.model.id);
      return at >= 0 ? pool.splice(at, 1)[0] : undefined;
    };
    // Je Eintrag der Sammelpflege der lokale Stand, falls er doch über die Warteschlange gehen muss
    const items: { patch: Record<string, unknown>; record: Record<string, unknown> }[] = [];
    const confirmedRecord = () => ({
      unverified: false,
      lastConfirmedAt: new Date().toISOString(),
    });
    let kept = 0;
    for (const entry of entries.filter((item) => item.fromSource)) {
      const target = take(entry);
      if (!target) continue;
      if (!entry.checked) {
        if (keepUnchecked) kept++;
        else
          items.push({ patch: { action: 'remove', id: target.id }, record: { status: 'removed' } });
      } else if (entry.values.quantity !== undefined && entry.values.quantity !== target.quantity) {
        items.push({
          patch: { action: 'update', id: target.id, quantity: entry.values.quantity },
          record: { unverified: false, quantity: entry.values.quantity },
        });
      } else {
        items.push({ patch: { action: 'confirm', id: target.id }, record: confirmedRecord() });
      }
    }
    for (const entry of entries.filter((item) => !item.fromSource && item.checked)) {
      const change = this.adoptChange(crypto.randomUUID(), gymId, entry.model, entry.values);
      items.push({ patch: { ...change.patch, id: change.id }, record: change.record! });
    }
    let confirmed = 0;
    let failed = 0;
    for (let start = 0; start < items.length; start += EQUIPMENT_LIMITS.batch) {
      const chunk = items.slice(start, start + EQUIPMENT_LIMITS.batch);
      let response: { results: { status: string; equipment: Record<string, unknown> | null }[] };
      try {
        response = await firstValueFrom(
          this.http.post<typeof response>(
            `/api/gyms/${encodeURIComponent(gymId)}/equipment/batch`,
            {
              items: chunk.map((item) => item.patch),
            },
          ),
        );
      } catch (error) {
        if (!unreachable(error)) throw error;
        // Die Kopie steht schon auf dem Server: den Rest einzeln über die Warteschlange, nicht noch einmal übernehmen
        const rest = items.slice(start);
        await this.store.writeAll(
          rest.map(({ patch: { id, ...patch }, record }) => ({
            entity: GYM_EQUIPMENT_ENTITY,
            id: String(id),
            op: 'COMMUNITY' as const,
            patch,
            record,
          })),
        );
        void this.sync.sync();
        confirmed += rest.filter((item) => item.patch['action'] !== 'remove').length;
        break;
      }
      const applied: Record<string, unknown>[] = [];
      for (const result of response.results) {
        if (result.status === 'applied' && result.equipment) {
          applied.push(result.equipment);
          if (result.equipment['status'] !== 'removed') confirmed++;
        } else if (result.status !== 'applied') failed++;
      }
      await this.putServer(applied);
    }
    return { kind: 'copied', confirmed, kept, failed };
  }

  /** Das Gym ist beim Server (nicht nur offline angelegt); wartet kurz auf einen laufenden Abgleich. */
  async onServer(gymId: string): Promise<boolean> {
    const db = await this.store.database();
    const pending = async () =>
      (await db.outbox.where('[entity+id]').equals(['gym', gymId]).count()) > 0;
    if (await pending()) await this.sync.sync().catch(() => undefined);
    return !(await pending());
  }

  private adoptChange(
    id: string,
    gymId: string,
    model: EquipmentModel,
    values: EquipmentValues,
  ): LocalChange {
    return {
      entity: GYM_EQUIPMENT_ENTITY,
      id,
      op: 'COMMUNITY',
      patch: { action: 'adopt', gymId, modelId: model.id, ...valuesPatch(model, values) },
      record: adoptedEquipment(gymId, model, values) as unknown as Record<string, unknown>,
    };
  }

  private async write(
    item: GymEquipment,
    patch: Record<string, unknown>,
    record: Record<string, unknown>,
  ): Promise<void> {
    await this.store.write({
      entity: GYM_EQUIPMENT_ENTITY,
      id: item.id,
      op: 'COMMUNITY',
      patch,
      record,
    });
    void this.sync.sync();
  }

  private async read(gymId: string): Promise<GymEquipment[]> {
    const db = await this.store.database();
    return (await db.records(GYM_EQUIPMENT_ENTITY).where('gymId').equals(gymId).toArray())
      .map(toGymEquipment)
      .filter((item) => item.status !== 'removed');
  }

  /** Datensätze, die dieses Gerät kennt: eigene Erfassungen und die Angaben der Gym-Geräte, je ID einmal. */
  private async knownModels(): Promise<EquipmentModel[]> {
    const db = await this.store.database();
    const byId = new Map<string, EquipmentModel>();
    for (const raw of await db.records(EQUIPMENT_MODEL_ENTITY).toArray())
      if (typeof raw['name'] === 'string') byId.set(raw.id, toEquipmentModel(raw));
    for (const item of (await db.records(GYM_EQUIPMENT_ENTITY).toArray()).map(toGymEquipment))
      if (!byId.has(item.modelId)) byId.set(item.modelId, modelOf(item));
    return [...byId.values()].sort((a, b) => a.name.localeCompare(b.name));
  }

  /** Ersetzt den lokalen Bestand eines Gyms durch den des Servers; Geräte mit offener Operation bleiben. */
  private async replaceGym(gymId: string, items: Record<string, unknown>[]): Promise<void> {
    const db = await this.store.database();
    const table = db.records(GYM_EQUIPMENT_ENTITY);
    await db.transaction('rw', table, db.outbox, async () => {
      const waiting = await this.waiting(db);
      const ids = new Set(items.map((item) => String(item['id'])));
      for (const item of items)
        if (!waiting.has(String(item['id'])))
          await table.put({ ...item, id: String(item['id']), fieldClock: {} } as LocalRecord);
      for (const local of await table.where('gymId').equals(gymId).toArray())
        if (!ids.has(local.id) && !waiting.has(local.id)) await table.delete(local.id);
    });
  }

  private async putServer(items: Record<string, unknown>[]): Promise<void> {
    if (items.length === 0) return;
    const db = await this.store.database();
    const table = db.records(GYM_EQUIPMENT_ENTITY);
    await db.transaction('rw', table, db.outbox, async () => {
      const waiting = await this.waiting(db);
      for (const item of items)
        if (!waiting.has(String(item['id'])))
          await table.put({ ...item, id: String(item['id']), fieldClock: {} } as LocalRecord);
    });
  }

  private async waiting(db: LocalDb): Promise<Set<string>> {
    return new Set(
      (await db.outbox.filter((entry) => entry.entity === GYM_EQUIPMENT_ENTITY).toArray()).map(
        (entry) => entry.id,
      ),
    );
  }
}

/** Felder der ersten Erfassung, leere weggelassen (der Server liest „fehlt“ und „leer“ verschieden). */
export function modelPatch(draft: EquipmentModelDraft): Record<string, unknown> {
  const patch: Record<string, unknown> = { name: draft.name.trim(), typeId: draft.typeId };
  const text = (field: 'manufacturerText' | 'modelText') => {
    const value = blankToNull(draft[field]);
    if (value) patch[field] = value;
  };
  text('manufacturerText');
  text('modelText');
  if (draft.weightKind) patch['weightKind'] = draft.weightKind;
  for (const field of WEIGHT_FIELDS) {
    const value = draft[field];
    if (value !== undefined && value !== null) patch[field] = value;
  }
  const adjustments = (draft.adjustments ?? [])
    .map((item) => ({ name: blankToNull(item.name), steps: blankToNull(item.steps) }))
    .filter((item) => item.name !== null);
  if (adjustments.length > 0) patch['adjustments'] = adjustments;
  if (draft.exerciseIds && draft.exerciseIds.length > 0)
    patch['exerciseIds'] = [...new Set(draft.exerciseIds)];
  return patch;
}

/** Anzahl, Bereich und nur die Gewichte, die vom Datensatz abweichen. */
function valuesPatch(model: EquipmentModel, values: EquipmentValues): Record<string, unknown> {
  const patch: Record<string, unknown> = { quantity: values.quantity ?? 1 };
  const area = blankToNull(values.area);
  if (area) patch['area'] = area;
  for (const field of WEIGHT_FIELDS) {
    const value = values[field];
    if (value !== undefined && value !== null && value !== model[field]) patch[field] = value;
  }
  return patch;
}

function unreachable(error: unknown): boolean {
  return error instanceof HttpErrorResponse && (error.status === 0 || error.status >= 500);
}

function isNotFound(error: unknown): boolean {
  return error instanceof HttpErrorResponse && error.status === 404;
}

function isConflict(error: unknown): boolean {
  return error instanceof HttpErrorResponse && error.status === 409;
}
