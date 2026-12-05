import { HttpClient } from '@angular/common/http';
import { Injectable, computed, inject } from '@angular/core';
import { firstValueFrom } from 'rxjs';

import { AccountService } from '../auth/account.service';
import type { LocalDb } from '../offline/local-db';
import { LocalChangeError, LocalStore } from '../offline/local-store.service';
import { SyncService } from '../offline/sync.service';
import {
  BODY_MEASUREMENT_ENTITY,
  type BodyMeasurement,
  EXERCISE_PREFERENCE_ENTITY,
  type ExercisePreference,
  FITNESS_PROFILE_ENTITY,
  HEALTH_CONSENT_ENTITY,
  HEALTH_CONSENT_VERSION,
  type HealthConsent,
  LIMITATION_ENTITY,
  type Limitation,
  PROVENANCE_ENTITY,
  type PreferenceKind,
  type ProfileFields,
  type ProfileSection,
  type Provenance,
  TRAINING_NOTE_ENTITY,
  type TrainingNote,
  bodyMeasurementId,
  changedFields,
  consentActive,
  exercisePreferenceId,
  latestConsent,
  toConsent,
  toLimitation,
  toMeasurement,
  toNote,
  toPreference,
  toProfile,
  toProvenance,
  wireFields,
} from './profile';

/** Antwort von `POST /api/profile/health-consent` (`HealthConsentService.ConsentDto`). */
export interface ConsentResponse {
  readonly id: string;
  readonly version: number;
  readonly currentVersion: number;
  readonly grantedAt: string;
  readonly revokedAt: string | null;
  readonly active: boolean;
}

export type LimitationInput = Pick<Limitation, 'bodyAreas' | 'avoidedMovements' | 'note'>;

/**
 * Fitnessprofil der Person (#105, ADR 0078): liest aus der lokalen Kopie (auch offline) und schreibt über
 * `LocalStore.write` in die Warteschlange, je Feld gewinnt der neueste Stand. Die Einwilligung in Gesundheitsangaben
 * erteilt nur der Server (online, `gpOnlineOnly`); widerrufen geht auch offline über die Warteschlange und wirkt
 * sofort: ohne gültige Einwilligung sind Körperdaten und Einschränkungen gesperrt.
 */
@Injectable({ providedIn: 'root' })
export class ProfileService {
  private readonly store = inject(LocalStore);
  private readonly account = inject(AccountService);
  private readonly http = inject(HttpClient);
  private readonly sync = inject(SyncService);
  /** Schreibvorgänge nacheinander, damit aus zwei schnellen Tippern nicht zweimal „anlegen“ wird. */
  private queue: Promise<unknown> = Promise.resolve();

  /** `null`, solange die lokale Datenbank lädt. */
  readonly profile = this.store.live(
    async (db) => toProfile(await db.records(FITNESS_PROFILE_ENTITY).toCollection().first()),
    null as ProfileFields | null,
  );

  /** Körperdaten nach Datum, älteste zuerst. */
  readonly measurements = this.store.live(
    async (db) =>
      (await db.records(BODY_MEASUREMENT_ENTITY).orderBy('date').toArray()).map(toMeasurement),
    [] as BodyMeasurement[],
  );

  readonly limitation = this.store.live(
    async (db) => toLimitation(await db.records(LIMITATION_ENTITY).toCollection().first()),
    null as Limitation | null,
  );

  readonly preferences = this.store.live(
    async (db) =>
      (await db.records(EXERCISE_PREFERENCE_ENTITY).toArray())
        .map(toPreference)
        .filter((preference): preference is ExercisePreference => preference !== null),
    [] as ExercisePreference[],
  );

  /** Notizen, älteste zuerst. */
  readonly notes = this.store.live(
    async (db) =>
      (await db.records(TRAINING_NOTE_ENTITY).toArray())
        .map(toNote)
        .sort((a, b) => (a.createdAt ?? '￿').localeCompare(b.createdAt ?? '￿')),
    [] as TrainingNote[],
  );

  readonly consent = this.store.live(
    async (db) => latestConsent((await db.records(HEALTH_CONSENT_ENTITY).toArray()).map(toConsent)),
    null as HealthConsent | null,
  );

  readonly provenance = this.store.live(
    async (db) =>
      (await db.records(PROVENANCE_ENTITY).toArray())
        .map(toProvenance)
        .filter((entry): entry is Provenance => entry !== null),
    [] as Provenance[],
  );

  /** Gesundheitsangaben dürfen verwendet werden. */
  readonly healthConsent = computed(() => consentActive(this.consent()));

  provenanceOf(section: ProfileSection): Provenance | null {
    return this.provenance().find((entry) => entry.section === section) ?? null;
  }

  /**
   * Ändert Profilfelder; nur die geänderten gehen an den Server. `origin: 'form'` (Formular des Erstgesprächs, #112,
   * FA-ONB-16) setzt auf dem Server die Herkunft „Formular“ statt sie aufzuheben.
   */
  saveProfile(next: Partial<ProfileFields>, options: { origin?: 'form' } = {}): Promise<void> {
    const mark = (patch: Record<string, unknown>) =>
      options.origin && Object.keys(patch).length > 0
        ? { ...patch, origin: options.origin }
        : patch;
    return this.enqueue(async () => {
      const id = await this.profileId();
      if (!id) return;
      const db = await this.store.database();
      const existing = await db.records(FITNESS_PROFILE_ENTITY).get(id);
      const changed = changedFields(toProfile(existing), next);
      if (Object.keys(changed).length === 0) return;
      await this.upsert(db, FITNESS_PROFILE_ENTITY, id, mark(wireFields(changed)), (stored) =>
        mark(wireFields(changedFields(toProfile(stored), next))),
      );
    });
  }

  /** Körperdaten eines Tages (eine Messung je Tag, ID aus Person und Datum). */
  saveMeasurement(
    date: string,
    values: Pick<BodyMeasurement, 'weightKg' | 'bodyFatPct'>,
  ): Promise<void> {
    return this.enqueue(async () => {
      const profileId = await this.profileId();
      if (!profileId) return;
      const id = await bodyMeasurementId(profileId, date);
      const db = await this.store.database();
      const patch = { date, weightKg: values.weightKg, bodyFatPct: values.bodyFatPct };
      await this.upsert(db, BODY_MEASUREMENT_ENTITY, id, patch, () => patch);
    });
  }

  removeMeasurement(measurement: BodyMeasurement): Promise<void> {
    return this.enqueue(async () => {
      await this.store.write({ entity: BODY_MEASUREMENT_ENTITY, id: measurement.id, op: 'DELETE' });
    });
  }

  /** Einschränkungen (ein Eintrag je Person); alles leer heißt „keine“. */
  saveLimitation(input: LimitationInput): Promise<void> {
    return this.enqueue(async () => {
      const id = await this.profileId();
      if (!id) return;
      const db = await this.store.database();
      const patch = {
        bodyAreas: [...input.bodyAreas],
        avoidedMovements: [...input.avoidedMovements],
        note: input.note?.trim() || null,
      };
      await this.upsert(db, LIMITATION_ENTITY, id, patch, () => patch);
    });
  }

  /** Vorliebe zu einer Übung setzen; `null` entfernt sie. */
  setPreference(exerciseId: string, kind: PreferenceKind | null): Promise<void> {
    return this.enqueue(async () => {
      const profileId = await this.profileId();
      if (!profileId) return;
      const id = await exercisePreferenceId(profileId, exerciseId);
      const db = await this.store.database();
      const existing = await db.records(EXERCISE_PREFERENCE_ENTITY).get(id);
      if (kind === null) {
        if (existing)
          await this.store.write({ entity: EXERCISE_PREFERENCE_ENTITY, id, op: 'DELETE' });
        return;
      }
      if (existing?.['kind'] === kind) return;
      await this.upsert(db, EXERCISE_PREFERENCE_ENTITY, id, { exerciseId, kind }, () => ({ kind }));
    });
  }

  addNote(text: string): Promise<string> {
    const id = crypto.randomUUID();
    return this.enqueue(async () => {
      await this.store.write({
        entity: TRAINING_NOTE_ENTITY,
        id,
        op: 'CREATE',
        patch: { text: text.trim(), active: true, origin: 'manual' },
      });
      return id;
    });
  }

  updateNote(
    note: TrainingNote,
    patch: Partial<Pick<TrainingNote, 'text' | 'active'>>,
  ): Promise<void> {
    const changed = Object.fromEntries(
      Object.entries({ ...patch, text: patch.text?.trim() })
        .filter(([, value]) => value !== undefined)
        .filter(([field, value]) => note[field as keyof TrainingNote] !== value),
    );
    if (Object.keys(changed).length === 0) return Promise.resolve();
    return this.enqueue(async () => {
      await this.store.write({
        entity: TRAINING_NOTE_ENTITY,
        id: note.id,
        op: 'UPDATE',
        patch: changed,
      });
    });
  }

  removeNote(note: TrainingNote): Promise<void> {
    return this.enqueue(async () => {
      await this.store.write({ entity: TRAINING_NOTE_ENTITY, id: note.id, op: 'DELETE' });
    });
  }

  /** Einwilligung in die aktuelle Fassung erteilen (nur online); danach holt der Abgleich den neuen Stand. */
  async grantConsent(): Promise<ConsentResponse> {
    const result = await firstValueFrom(
      this.http.post<ConsentResponse>('/api/profile/health-consent', {
        version: HEALTH_CONSENT_VERSION,
      }),
    );
    await this.sync.sync();
    return result;
  }

  /**
   * Widerruf, auch offline: wirkt ab sofort für neue Vorschläge des Trainers; mit `purge` löscht der Server auch die
   * Gesundheitsangaben (Körperdaten, Einschränkungen, Geburtsjahr und Größe).
   */
  revokeConsent(purge: boolean): Promise<void> {
    return this.enqueue(async () => {
      const consent = this.consent();
      if (!consent || !consentActive(consent)) return;
      await this.store.write({
        entity: HEALTH_CONSENT_ENTITY,
        id: consent.id,
        op: 'UPDATE',
        patch: { revoked: true, purge },
      });
    });
  }

  /** Anlegen oder ändern; legt der Abgleich das Objekt zwischen Lesen und Schreiben an, folgt eine Änderung. */
  private async upsert(
    db: LocalDb,
    entity: string,
    id: string,
    patch: Record<string, unknown>,
    update: (stored: Parameters<typeof toProfile>[0]) => Record<string, unknown>,
  ): Promise<void> {
    const existing = await db.records(entity).get(id);
    try {
      await this.store.write({
        entity,
        id,
        op: existing ? 'UPDATE' : 'CREATE',
        patch: existing ? update(existing) : patch,
      });
    } catch (error) {
      if (!(error instanceof LocalChangeError) || error.reason !== 'exists') throw error;
      const changed = update(await db.records(entity).get(id));
      if (Object.keys(changed).length > 0)
        await this.store.write({ entity, id, op: 'UPDATE', patch: changed });
    }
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
