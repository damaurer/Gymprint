import { HttpClient, HttpErrorResponse } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { firstValueFrom } from 'rxjs';

import type { LibraryExercise } from '../../core/exercises/exercise-library';
import type { ExerciseDraft } from '../../core/exercises/own-exercise';
import { Invitation } from '../../core/invitations/invitation';

/** Bereich mit offenen Punkten (Prüflisten-Zähler, GET /api/admin/overview). */
export interface AdminArea {
  readonly key: string;
  readonly openItems: number;
}

export interface AdminOverview {
  readonly areas: readonly AdminArea[];
  readonly openItems: number;
  readonly keycloakConsoleUrl: string | null;
}

/** Lauf in der KI-Administration (#103, GET /api/admin/ai/runs): nur technische Angaben, keine Person. */
/** Kosten einer Person im Monat (#254): Name und E-Mail für die Kostenumlage, Beträge in Millionstel der Währung. */
export interface AiCostPerson {
  readonly displayName: string | null;
  readonly email: string | null;
  readonly costMicros: number;
  readonly calls: number;
  readonly unpricedCalls: number;
  readonly tokens: {
    readonly input: number;
    readonly cacheWrite: number;
    readonly cacheRead: number;
    readonly output: number;
  };
}

export interface AiCostMonth {
  readonly month: string;
  readonly currency: string;
  readonly totalMicros: number;
  readonly unpricedCalls: number;
  readonly people: readonly AiCostPerson[];
}

export interface AiRunSummary {
  /** Kurzer Hash der Lauf-ID. */
  readonly ref: string;
  readonly queuedAt: string;
  readonly purpose: string;
  readonly status: 'queued' | 'running' | 'done' | 'error' | 'cancelled';
  readonly errorKey: string | null;
  readonly iterations: number;
  readonly tools: readonly string[];
  readonly toolErrors: readonly string[];
  readonly queueWaitMs: number | null;
  readonly durationMs: number | null;
  readonly firstTokenMs: number | null;
  readonly promptTokens: number;
  readonly completionTokens: number;
}

/** Schwellen der Signale (#110, `ProgramRules.Thresholds`). */
export interface ProgramThresholds {
  readonly stagnatingExercises: number;
  readonly exceedingExercises: number;
  readonly exceedSessions: number;
  readonly exceedReps: number;
  readonly minAdherencePercent: number;
  readonly adherenceWeeks: number;
  readonly minFulfilmentPercent: number;
  readonly replacedTimes: number;
  readonly moves: number;
  readonly unchangedWeeks: number;
  readonly maxRating: number;
}

/** Regeln der Planaktualisierung (#110, FA-ADM-09, `ProgramRules`); Zeiten als `HH:mm`. */
export interface ProgramRules {
  readonly nightStart: string;
  readonly nightEnd: string;
  readonly manualLimit: number;
  readonly validityDays: number;
  readonly maxExchangePercent: number;
  readonly acceptancePercent: number;
  readonly signals: Readonly<Record<string, boolean>>;
  readonly thresholds: ProgramThresholds;
}

/** `GET /api/admin/program-rules`: Regeln, Standard und Änderungsprotokoll. */
export interface ProgramRulesOverview {
  readonly version: number;
  readonly rules: ProgramRules;
  readonly defaults: ProgramRules;
  readonly history: readonly AdminAuditEntry[];
}

/** Einheit einer Kennzahl (#103). */
export type KpiUnit = 'count' | 'percent' | 'milliseconds';

export interface KpiTile {
  readonly key: string;
  readonly value: number | null;
  readonly unit: KpiUnit;
}

export interface KpiSeries {
  readonly key: string;
  readonly unit: KpiUnit;
  readonly points: readonly { readonly day: string; readonly value: number | null }[];
}

export interface KpiSection {
  readonly key: string;
  readonly tiles: readonly KpiTile[];
  readonly series: readonly KpiSeries[];
}

/** Kennzahlen (#103, GET /api/admin/kpis): Kacheln und Verlauf über 30 Tage, nur Summen. */
export interface KpiOverview {
  readonly computedAt: string;
  readonly from: string;
  readonly to: string;
  readonly sections: readonly KpiSection[];
}

/** Spring Boot Actuator: GET /management/health (Details nur für Admins). */
export interface HealthComponent {
  readonly status: string;
  readonly details?: Record<string, unknown>;
  readonly components?: Record<string, HealthComponent>;
}

export interface MetricNames {
  readonly names: readonly string[];
}

export interface Metric {
  readonly name: string;
  readonly description?: string | null;
  readonly baseUnit?: string | null;
  readonly measurements: readonly { statistic: string; value: number }[];
  readonly availableTags: readonly { tag: string; values: readonly string[] }[];
}

export interface EnvProperty {
  readonly value: unknown;
  readonly origin?: string;
}

export interface Environment {
  readonly activeProfiles: readonly string[];
  readonly propertySources: readonly {
    name: string;
    properties?: Record<string, EnvProperty>;
  }[];
}

export interface LoggerLevels {
  readonly configuredLevel?: string | null;
  readonly effectiveLevel?: string | null;
}

export interface Loggers {
  readonly levels: readonly string[];
  readonly loggers: Record<string, LoggerLevels>;
}

/** Fassung der Datenschutzhinweise in der Administration (#45); `validFrom` ist bei Entwürfen `null`. */
export interface AdminPrivacyNotice {
  readonly id: string;
  /** Stand für optimistisches Sperren. */
  readonly version: number;
  readonly noticeVersion: number;
  readonly textDe: string;
  readonly textEn: string;
  readonly validFrom: string | null;
}

/** Übung für alle in der Administration (#57); wer sie vorgeschlagen hat, steht nie darin. */
export interface AdminExercise {
  readonly exercise: LibraryExercise;
  /** Stand für optimistisches Sperren. */
  readonly version: number;
  /** Von der Administration angelegt oder geändert; ein späterer Import der Übungsdatei lässt sie unverändert. */
  readonly curated: boolean;
  readonly proposedAt: string | null;
  /** Gehört noch der Person, die sie vorgeschlagen hat (Ablehnen lässt sie ihr als eigene Übung). */
  readonly memberOwned: boolean;
  /** Verwendungen über alle Personen (Pläne, Trainings …). */
  readonly uses: number;
}

/** Ähnliche Übung für alle im Eintrag der Prüfliste (`ExerciseSummaryDto`). */
export type SimilarExercise = Pick<
  LibraryExercise,
  'id' | 'slug' | 'nameDe' | 'nameEn' | 'origin' | 'reviewStatus' | 'visibility'
>;

/** Eintrag der Prüfliste: Übung (#57); Geräte stehen in `EquipmentReviewItem` (#90). */
export interface ReviewItem {
  readonly kind: 'exercise';
  readonly item: AdminExercise;
  readonly similar: readonly SimilarExercise[];
}

// --- Gym-Moderation, Geräteprüfung, Gerätekatalog (#90) ---

/** Gym in einem Eintrag der Moderation. */
export interface ModerationGym {
  readonly id: string;
  readonly name: string;
  readonly city: string | null;
  readonly status: 'active' | 'blocked' | 'merged';
}

/** Person hinter einer Änderung, nur als Pseudonym (nie Name oder ID). */
export interface ModerationSubject {
  readonly pseudonym: string;
  readonly otherChanges: number;
  readonly banned: boolean;
  /** Ende des geltenden Ausschlusses; `null` bei dauerhaftem oder keinem. */
  readonly bannedUntil: string | null;
}

/** Eintrag im Verlauf, wie ihn `GET /api/gyms/{id}/changes` liefert. */
export interface ModerationChange {
  readonly id: string;
  readonly gymId: string;
  readonly equipmentId: string | null;
  readonly equipmentName: string | null;
  readonly kind: string;
  readonly oldValue: Readonly<Record<string, unknown>> | null;
  readonly newValue: Readonly<Record<string, unknown>> | null;
  readonly changedAt: string;
  readonly undone: boolean;
  readonly revertible: boolean;
}

export interface ModerationReport {
  readonly id: string;
  readonly createdAt: string;
  readonly gym: ModerationGym;
  readonly reason: string;
  readonly text: string | null;
  readonly change: ModerationChange | null;
  readonly subject: ModerationSubject | null;
}

export interface ModerationAnomaly {
  readonly id: string;
  readonly createdAt: string;
  readonly kind: 'many_removals' | 'many_defects' | 'bulk_change' | 'flip_flop';
  readonly gym: ModerationGym | null;
  readonly equipmentId: string | null;
  readonly equipmentName: string | null;
  readonly detail: Readonly<Record<string, unknown>>;
  readonly subject: ModerationSubject | null;
}

export interface ModerationQueue {
  readonly reports: readonly ModerationReport[];
  readonly anomalies: readonly ModerationAnomaly[];
}

export interface ContributionBan {
  readonly id: string;
  readonly pseudonym: string;
  readonly reason: string;
  /** `null` = dauerhaft. */
  readonly until: string | null;
  readonly createdAt: string;
}

/** Gym in der Suche der Moderation (Auszug aus `GymDto`). */
export interface AdminGym {
  readonly id: string;
  readonly name: string;
  readonly city: string | null;
  readonly providerName: string | null;
  readonly status: 'active' | 'blocked' | 'merged';
}

export interface GymMergeResult {
  readonly movedEquipment: number;
  readonly combinedEquipment: number;
  readonly movedOverrides: number;
  readonly reassigned: number;
}

/** Gerätedatensatz (`EquipmentModelDto`) im Auszug für die Administration. */
export interface AdminEquipmentModelData {
  readonly id: string;
  readonly name: string;
  readonly typeId: string;
  readonly manufacturerText: string | null;
  readonly modelText: string | null;
  readonly weightKind: string | null;
  readonly weightMin: number | null;
  readonly weightMax: number | null;
  readonly weightStep: number | null;
  readonly exercises: readonly { exerciseId: string; origin: string }[];
  readonly gymCount: number;
}

export interface AdminEquipmentModel {
  readonly model: AdminEquipmentModelData;
  /** Stand für optimistisches Sperren. */
  readonly version: number;
  readonly createdAt: string;
  readonly reviewStatus: 'unreviewed' | 'reviewed' | 'discarded' | 'merged';
  readonly mergedIntoId: string | null;
  /** Gym-Geräte mit dem Datensatz, auch entfernte (Verwerfen nur ohne). */
  readonly equipmentCount: number;
}

export interface SimilarEquipment {
  readonly id: string;
  readonly name: string;
  readonly typeId: string;
  readonly weightKind: string | null;
  readonly weightMin: number | null;
  readonly weightMax: number | null;
  readonly rangeDiffers: boolean;
}

/** Eintrag „Neues Gerät · Studio Mitte · vor 3 Tagen“ der Prüfliste. */
export interface EquipmentReviewItem {
  readonly kind: 'equipment';
  readonly item: AdminEquipmentModel;
  readonly gym: { readonly id: string; readonly name: string; readonly city: string | null } | null;
  readonly similar: readonly SimilarEquipment[];
}

export interface EquipmentModelPage {
  readonly items: readonly AdminEquipmentModel[];
  readonly page: number;
  readonly size: number;
}

/** Felder wie beim Ergänzen eines Datensatzes (`EquipmentInput.model`). */
export interface EquipmentModelFields {
  readonly name?: string;
  readonly typeId?: string;
  readonly manufacturerText?: string | null;
  readonly modelText?: string | null;
  readonly weightKind?: string | null;
  readonly weightMin?: number | null;
  readonly weightMax?: number | null;
  readonly weightStep?: number | null;
}

/** Art mit pflegbaren Angaben (`GET /api/admin/equipment-types`). */
export interface AdminEquipmentType {
  readonly id: string;
  readonly libraryEquipment: readonly string[];
  readonly weightKind: string | null;
  readonly weightMin: number | null;
  readonly weightMax: number | null;
  readonly weightStep: number | null;
  readonly version: number;
}

export interface MergeResult {
  readonly merged: AdminExercise;
  readonly target: AdminExercise;
  readonly reassigned: number;
}

/** Zählungen einer Vorschau bzw. eines Imports der Übungsdatei. */
export interface ImportCounts {
  readonly created: number;
  readonly updated: number;
  readonly deactivated: number;
  readonly unchanged: number;
  /** Von der Administration geändert; der Import lässt sie unverändert. */
  readonly kept: number;
  /** Übungen mit geänderter Beschreibung (#104). */
  readonly descriptions: number;
  /** Beschreibungen, über die die Administration entschieden hat und die die Datei anders hätte; sie bleiben (#104). */
  readonly conflicts: number;
}

export interface ImportSample {
  readonly slug: string;
  readonly nameDe: string;
  readonly nameEn: string;
}

/** Import einer Fassung der Übungsdatei (#57): Vorschau, ausgeführt oder verworfen. */
export interface ExerciseImport {
  readonly id: string;
  readonly status: 'previewed' | 'executed' | 'discarded';
  readonly dataVersion: string;
  readonly currentDataVersion: string;
  readonly olderThanCurrent: boolean;
  readonly previewedAt: string;
  readonly executedAt: string | null;
  readonly preview: ImportCounts;
  readonly result: ImportCounts | null;
  /** Beispiele je Art (höchstens 50), nur direkt nach dem Hochladen. */
  readonly samples: {
    readonly created: readonly ImportSample[];
    readonly updated: readonly ImportSample[];
    readonly deactivated: readonly ImportSample[];
    readonly kept: readonly ImportSample[];
    readonly descriptions: readonly ImportSample[];
    readonly conflicts: readonly ImportSample[];
  } | null;
}

/** Sprache einer Übungsbeschreibung. */
export type DescriptionLanguage = 'de' | 'en';

/**
 * Eintrag der Prüfliste „Beschreibungen“ (#104, ADR 0077): Übung des Grundbestands mit automatischem, ungeprüftem Text
 * (`unreviewed`) oder ohne Text (`missing`) je Sprache; `gap` nennt den Grund einer Lücke aus dem Stapellauf.
 */
export interface DescriptionReviewItem {
  readonly exercise: LibraryExercise;
  readonly version: number;
  readonly uses: number;
  readonly gap: 'ambiguous' | 'checks_failed' | null;
  readonly unreviewed: readonly DescriptionLanguage[];
  readonly missing: readonly DescriptionLanguage[];
}

/** Prüfliste „Beschreibungen“: höchstens 500 Einträge, `total` nennt alle. */
export interface DescriptionReview {
  readonly total: number;
  readonly items: readonly DescriptionReviewItem[];
}

/** Felder wie im Sync-Protokoll eigener Übungen. */
export type ExerciseFields = Partial<ExerciseDraft>;

/** Zweck einer KI-Modellkonfiguration (#96): Trainer und Chat oder schnelles Modell für Sprachbefehle. */
export type AiPurpose = 'chat' | 'voice' | 'equipment_photo';

/** Pflegbare Felder einer Modellkonfiguration; der Schlüssel nur als Referenz `GYMPRINT_AI_KEY_…`. */
export interface AiConfigFields {
  readonly provider: string;
  readonly model: string;
  readonly apiKeyRef: string | null;
  readonly region: string;
  readonly contextWindow: number;
  readonly temperature: number;
  readonly maxIterations: number;
  readonly dailyQuota: number;
  readonly concurrency: number;
  readonly debugAllowed: boolean;
}

/** Modellkonfiguration (GET /api/admin/ai); `apiKeyPresent` sagt nur, ob der Geheimnisspeicher einen Wert hat. */
export interface AiModelConfig extends AiConfigFields {
  readonly id: string;
  readonly version: number;
  readonly purpose: AiPurpose;
  readonly apiKeyPresent: boolean;
  readonly active: boolean;
  /** „Verbindung testen“ für genau diesen Stand bestanden; Voraussetzung fürs Aktivieren. */
  readonly tested: boolean;
  readonly testedAt: string | null;
  /** Anbieter ist in dieser Umgebung freigegeben. */
  readonly providerAllowed: boolean;
  readonly updatedAt: string;
}

export interface AiProvider {
  readonly key: string;
  readonly allowed: boolean;
  readonly needsApiKey: boolean;
  readonly regions: readonly string[];
  readonly defaultChatModel: string;
  readonly defaultVoiceModel: string;
  /** Vorgabe für die Geräteerkennung per Foto (#253). */
  readonly defaultPhotoModel: string;
}

/** Aufrufe heute auf dieser Instanz; `failing` = Ausfallschutz offen. */
/** Abrechnung der KI-Kosten (#255, ADR 0112): ein Mitglied ohne Zahlungsmitteldaten. */
export interface BillingMember {
  readonly id: string;
  readonly displayName: string | null;
  readonly email: string | null;
  /** Kosten werden weitergegeben (sonst trägt sie der Betreiber). */
  readonly passThrough: boolean;
  /** Betreiber trägt die Kosten seit (Tag). */
  readonly exemptSince: string | null;
  /** Weitergabe beginnt (wieder) ab (Tag). */
  readonly passThroughFrom: string | null;
  readonly status: 'none' | 'active' | 'overdue' | 'canceled';
  readonly lastPaidAt: string | null;
  readonly lastPaidCents: number | null;
  readonly openCents: number;
}

export interface BillingOverview {
  readonly enabled: boolean;
  readonly configured: boolean;
  readonly passThroughDefault: boolean;
  readonly currency: string;
  readonly members: readonly BillingMember[];
}

export interface BillingPassThroughChange {
  readonly passThrough: boolean;
  /** `YYYY-MM-DD`; leer = heute in der Zone der Person. */
  readonly effectiveFrom: string | null;
  /** Beim Aussetzen: noch nicht gemeldeten Verbrauch vor dem Tag verwerfen. */
  readonly discardPending: boolean;
}

export interface AiUsageToday {
  readonly purpose: AiPurpose;
  readonly calls: number;
  readonly failures: number;
  readonly failing: boolean;
}

/** Eintrag im Änderungsprotokoll der Administration (#57). */
export interface AdminAuditEntry {
  readonly id: string;
  readonly at: string;
  readonly actorId: string;
  readonly action: string;
  readonly targetType: string;
  readonly targetId: string | null;
  readonly detail: string | null;
}

export interface AiOverview {
  readonly configs: readonly AiModelConfig[];
  readonly providers: readonly AiProvider[];
  readonly coachEnabled: boolean;
  readonly today: readonly AiUsageToday[];
  readonly log: readonly AdminAuditEntry[];
}

export type AiCheck = 'reachable' | 'tool_call' | 'structured_output' | 'anonymization';
export type AiCheckStatus = 'passed' | 'failed' | 'skipped';

export interface AiCheckResult {
  readonly check: AiCheck;
  readonly status: AiCheckStatus;
  readonly durationMs: number;
  readonly errorKey: string | null;
}

export interface AiTestResult {
  readonly passed: boolean;
  readonly checks: readonly AiCheckResult[];
  readonly config: AiModelConfig;
}

/**
 * Daten der Administration (#44). Die Betriebsansichten lesen die Actuator-Endpunkte direkt; der Server
 * erlaubt sie nur ROLE_ADMIN und maskiert Geheimnisse. Keine Zwischenspeicherung: Betriebsdaten sind
 * nur aktuell nützlich, und der Service Worker cacht keine API-Antworten.
 */
@Injectable({ providedIn: 'root' })
export class AdminApi {
  private readonly http = inject(HttpClient);

  overview(): Promise<AdminOverview> {
    return firstValueFrom(this.http.get<AdminOverview>('/api/admin/overview'));
  }

  /**
   * Ist ein Dienst gestört (DOWN, OUT_OF_SERVICE), antwortet Actuator mit 503, liefert aber denselben
   * Inhalt. Genau dann braucht die Seite ihn; nur Antworten ohne Zustand gelten als Fehler.
   */
  async health(): Promise<HealthComponent> {
    try {
      return await firstValueFrom(this.http.get<HealthComponent>('/management/health'));
    } catch (error) {
      const body: unknown = error instanceof HttpErrorResponse ? error.error : null;
      if (
        error instanceof HttpErrorResponse &&
        error.status === 503 &&
        typeof (body as HealthComponent | null)?.status === 'string'
      ) {
        return body as HealthComponent;
      }
      throw error;
    }
  }

  metricNames(): Promise<MetricNames> {
    return firstValueFrom(this.http.get<MetricNames>('/management/metrics'));
  }

  metric(name: string): Promise<Metric> {
    return firstValueFrom(this.http.get<Metric>(`/management/metrics/${encodeURIComponent(name)}`));
  }

  environment(): Promise<Environment> {
    return firstValueFrom(this.http.get<Environment>('/management/env'));
  }

  loggers(): Promise<Loggers> {
    return firstValueFrom(this.http.get<Loggers>('/management/loggers'));
  }

  /** Setzt das Log-Level sofort; `null` übernimmt wieder das Level des übergeordneten Loggers. */
  setLogLevel(name: string, level: string | null): Promise<unknown> {
    return firstValueFrom(
      this.http.post(`/management/loggers/${encodeURIComponent(name)}`, {
        configuredLevel: level,
      }),
    );
  }

  privacyNotices(): Promise<AdminPrivacyNotice[]> {
    return firstValueFrom(this.http.get<AdminPrivacyNotice[]>('/api/admin/privacy-notices'));
  }

  createPrivacyDraft(textDe: string, textEn: string): Promise<AdminPrivacyNotice> {
    return firstValueFrom(
      this.http.post<AdminPrivacyNotice>('/api/admin/privacy-notices', { textDe, textEn }),
    );
  }

  changePrivacyDraft(
    notice: AdminPrivacyNotice,
    textDe: string,
    textEn: string,
  ): Promise<AdminPrivacyNotice> {
    return firstValueFrom(
      this.http.put<AdminPrivacyNotice>(`/api/admin/privacy-notices/${notice.id}`, {
        version: notice.version,
        textDe,
        textEn,
      }),
    );
  }

  /** Ab sofort aktuell; alle müssen beim nächsten Online-Start erneut zustimmen. */
  activatePrivacyNotice(id: string): Promise<AdminPrivacyNotice> {
    return firstValueFrom(
      this.http.post<AdminPrivacyNotice>(`/api/admin/privacy-notices/${id}/activate`, {}),
    );
  }

  invitations(): Promise<Invitation[]> {
    return firstValueFrom(this.http.get<Invitation[]>('/api/admin/invitations'));
  }

  invite(email: string): Promise<Invitation> {
    return firstValueFrom(this.http.post<Invitation>('/api/admin/invitations', { email }));
  }

  resendInvitation(id: string): Promise<Invitation> {
    return firstValueFrom(this.http.post<Invitation>(`/api/admin/invitations/${id}/resend`, null));
  }

  revokeInvitation(id: string): Promise<Invitation> {
    return firstValueFrom(this.http.post<Invitation>(`/api/admin/invitations/${id}/revoke`, null));
  }

  invitationPolicy(): Promise<{ memberQuota: number }> {
    return firstValueFrom(this.http.get<{ memberQuota: number }>('/api/admin/invitations/policy'));
  }

  changeInvitationPolicy(memberQuota: number): Promise<{ memberQuota: number }> {
    return firstValueFrom(
      this.http.put<{ memberQuota: number }>('/api/admin/invitations/policy', { memberQuota }),
    );
  }

  // --- Übungsbibliothek (#57) ---

  reviewList(): Promise<ReviewItem[]> {
    return firstValueFrom(this.http.get<ReviewItem[]>('/api/admin/exercises/review'));
  }

  /** Prüfliste „Beschreibungen“ (#104), häufig verwendete zuerst. */
  descriptionReview(): Promise<DescriptionReview> {
    return firstValueFrom(this.http.get<DescriptionReview>('/api/admin/exercises/descriptions'));
  }

  /** Beschreibung freigeben bzw. verwerfen (#104). */
  descriptionAction(
    item: Pick<DescriptionReviewItem, 'exercise' | 'version'>,
    language: DescriptionLanguage,
    action: 'approve' | 'discard',
  ): Promise<AdminExercise> {
    return firstValueFrom(
      this.http.post<AdminExercise>(
        `/api/admin/exercises/${item.exercise.id}/descriptions/${language}/${action}`,
        { version: item.version },
      ),
    );
  }

  /** Beschreibung bearbeiten (#104): neuer Text, gilt als geprüft. */
  editDescription(
    item: Pick<DescriptionReviewItem, 'exercise' | 'version'>,
    language: DescriptionLanguage,
    text: string,
  ): Promise<AdminExercise> {
    return firstValueFrom(
      this.http.put<AdminExercise>(
        `/api/admin/exercises/${item.exercise.id}/descriptions/${language}`,
        { version: item.version, text },
      ),
    );
  }

  adminExercise(id: string): Promise<AdminExercise> {
    return firstValueFrom(this.http.get<AdminExercise>(`/api/admin/exercises/${id}`));
  }

  createExercise(fields: ExerciseFields): Promise<AdminExercise> {
    return firstValueFrom(this.http.post<AdminExercise>('/api/admin/exercises', { fields }));
  }

  /** Ändern bzw. korrigieren; mit `approve` danach freigeben. */
  changeExercise(
    exercise: AdminExercise,
    fields: ExerciseFields,
    approve = false,
  ): Promise<AdminExercise> {
    return firstValueFrom(
      this.http.put<AdminExercise>(`/api/admin/exercises/${exercise.exercise.id}`, {
        version: exercise.version,
        fields,
        approve,
      }),
    );
  }

  approveExercise(exercise: AdminExercise): Promise<AdminExercise> {
    return this.exerciseAction(exercise, 'approve');
  }

  rejectExercise(exercise: AdminExercise): Promise<AdminExercise> {
    return this.exerciseAction(exercise, 'reject');
  }

  setExerciseActive(exercise: AdminExercise, active: boolean): Promise<AdminExercise> {
    return this.exerciseAction(exercise, active ? 'activate' : 'deactivate');
  }

  mergeExercise(exercise: AdminExercise, targetId: string): Promise<MergeResult> {
    return firstValueFrom(
      this.http.post<MergeResult>(`/api/admin/exercises/${exercise.exercise.id}/merge`, {
        version: exercise.version,
        targetId,
      }),
    );
  }

  /** Lädt eine Fassung der Übungsdatei hoch: Prüfung und Vorschau, die Bibliothek bleibt unverändert. */
  previewImport(content: string): Promise<ExerciseImport> {
    return firstValueFrom(
      this.http.post<ExerciseImport>('/api/admin/exercises/imports', content, {
        headers: { 'Content-Type': 'application/json' },
      }),
    );
  }

  executeImport(id: string): Promise<ExerciseImport> {
    return firstValueFrom(
      this.http.post<ExerciseImport>(`/api/admin/exercises/imports/${id}/execute`, null),
    );
  }

  discardImport(id: string): Promise<ExerciseImport> {
    return firstValueFrom(
      this.http.post<ExerciseImport>(`/api/admin/exercises/imports/${id}/discard`, null),
    );
  }

  imports(): Promise<ExerciseImport[]> {
    return firstValueFrom(this.http.get<ExerciseImport[]>('/api/admin/exercises/imports'));
  }

  // --- Gym-Moderation (#90) ---

  moderation(): Promise<ModerationQueue> {
    return firstValueFrom(this.http.get<ModerationQueue>('/api/admin/gyms/moderation'));
  }

  /** „Rückgängig machen“; 409 `gym-change-conflict`, wenn sich der Wert seither geändert hat (dann mit `force`). */
  revertReport(id: string, force = false): Promise<unknown> {
    return firstValueFrom(this.http.post(`/api/admin/gyms/reports/${id}/revert`, { force }));
  }

  keepReport(id: string): Promise<unknown> {
    return firstValueFrom(this.http.post(`/api/admin/gyms/reports/${id}/keep`, null));
  }

  closeAnomaly(id: string, dismissed: boolean): Promise<unknown> {
    return firstValueFrom(this.http.post(`/api/admin/gyms/anomalies/${id}/close`, { dismissed }));
  }

  searchGyms(q: string): Promise<{ items: AdminGym[] }> {
    return firstValueFrom(
      this.http.get<{ items: AdminGym[] }>('/api/admin/gyms', { params: { q, size: 20 } }),
    );
  }

  blockGym(id: string, blocked: boolean, reportId?: string): Promise<ModerationGym> {
    return firstValueFrom(
      this.http.post<ModerationGym>(`/api/admin/gyms/${id}/block`, { blocked, reportId }),
    );
  }

  /** Führt `sourceId` in `targetId` zusammen. */
  mergeGyms(sourceId: string, targetId: string): Promise<GymMergeResult> {
    return firstValueFrom(
      this.http.post<GymMergeResult>(`/api/admin/gyms/${sourceId}/merge`, { targetId }),
    );
  }

  bans(): Promise<ContributionBan[]> {
    return firstValueFrom(this.http.get<ContributionBan[]>('/api/admin/gyms/bans'));
  }

  /** `until` leer = dauerhaft. */
  ban(pseudonym: string, reason: string, until: string | null): Promise<ContributionBan> {
    return firstValueFrom(
      this.http.post<ContributionBan>('/api/admin/gyms/bans', { pseudonym, reason, until }),
    );
  }

  liftBan(id: string): Promise<unknown> {
    return firstValueFrom(this.http.post(`/api/admin/gyms/bans/${id}/lift`, null));
  }

  // --- Geräteprüfung und Gerätekatalog (#90) ---

  equipmentReview(): Promise<EquipmentReviewItem[]> {
    return firstValueFrom(
      this.http.get<EquipmentReviewItem[]>('/api/admin/equipment-models/review'),
    );
  }

  equipmentModels(q: string, reviewStatus = 'all', page = 0): Promise<EquipmentModelPage> {
    return firstValueFrom(
      this.http.get<EquipmentModelPage>('/api/admin/equipment-models', {
        params: { q, reviewStatus, page, size: 20 },
      }),
    );
  }

  approveEquipment(model: AdminEquipmentModel): Promise<AdminEquipmentModel> {
    return this.equipmentAction(model, 'approve');
  }

  discardEquipment(model: AdminEquipmentModel): Promise<AdminEquipmentModel> {
    return this.equipmentAction(model, 'discard');
  }

  /** Korrigieren; `removeExerciseIds` entfernt Übungen (nur Administration), mit `approve` danach freigeben. */
  changeEquipment(
    model: AdminEquipmentModel,
    fields: EquipmentModelFields,
    removeExerciseIds: readonly string[],
    approve: boolean,
  ): Promise<AdminEquipmentModel> {
    return firstValueFrom(
      this.http.put<AdminEquipmentModel>(`/api/admin/equipment-models/${model.model.id}`, {
        version: model.version,
        fields,
        removeExerciseIds,
        approve,
      }),
    );
  }

  mergeEquipment(
    model: AdminEquipmentModel,
    targetId: string,
  ): Promise<{ merged: AdminEquipmentModel; target: AdminEquipmentModel; reassigned: number }> {
    return firstValueFrom(
      this.http.post<{
        merged: AdminEquipmentModel;
        target: AdminEquipmentModel;
        reassigned: number;
      }>(`/api/admin/equipment-models/${model.model.id}/merge`, {
        version: model.version,
        targetId,
      }),
    );
  }

  equipmentTypes(): Promise<AdminEquipmentType[]> {
    return firstValueFrom(this.http.get<AdminEquipmentType[]>('/api/admin/equipment-types'));
  }

  changeEquipmentType(
    type: AdminEquipmentType,
    change: Omit<AdminEquipmentType, 'id' | 'version'>,
  ): Promise<AdminEquipmentType> {
    return firstValueFrom(
      this.http.put<AdminEquipmentType>(`/api/admin/equipment-types/${type.id}`, {
        version: type.version,
        ...change,
      }),
    );
  }

  private equipmentAction(
    model: AdminEquipmentModel,
    action: string,
  ): Promise<AdminEquipmentModel> {
    return firstValueFrom(
      this.http.post<AdminEquipmentModel>(
        `/api/admin/equipment-models/${model.model.id}/${action}`,
        {
          version: model.version,
        },
      ),
    );
  }

  private exerciseAction(exercise: AdminExercise, action: string): Promise<AdminExercise> {
    return firstValueFrom(
      this.http.post<AdminExercise>(`/api/admin/exercises/${exercise.exercise.id}/${action}`, {
        version: exercise.version,
      }),
    );
  }

  aiOverview(): Promise<AiOverview> {
    return firstValueFrom(this.http.get<AiOverview>('/api/admin/ai'));
  }

  /** KI-Kosten je Person in einem Monat `YYYY-MM` (#254, ADR 0110); ohne Monat der laufende. */
  aiUsage(month?: string): Promise<AiCostMonth> {
    const params: Record<string, string> = month ? { month } : {};
    return firstValueFrom(this.http.get<AiCostMonth>('/api/admin/ai/usage', { params }));
  }

  /** Abrechnung der KI-Kosten (#255, ADR 0112). */
  billing(): Promise<BillingOverview> {
    return firstValueFrom(this.http.get<BillingOverview>('/api/admin/billing'));
  }

  setBillingPassThrough(
    memberId: string,
    change: BillingPassThroughChange,
  ): Promise<BillingMember> {
    return firstValueFrom(
      this.http.put<BillingMember>(
        `/api/admin/billing/members/${encodeURIComponent(memberId)}/pass-through`,
        change,
      ),
    );
  }

  aiRuns(): Promise<readonly AiRunSummary[]> {
    return firstValueFrom(this.http.get<readonly AiRunSummary[]>('/api/admin/ai/runs'));
  }

  programRules(): Promise<ProgramRulesOverview> {
    return firstValueFrom(this.http.get<ProgramRulesOverview>('/api/admin/program-rules'));
  }

  changeProgramRules(version: number, rules: ProgramRules): Promise<ProgramRulesOverview> {
    return firstValueFrom(
      this.http.put<ProgramRulesOverview>('/api/admin/program-rules', { version, rules }),
    );
  }

  kpis(): Promise<KpiOverview> {
    return firstValueFrom(this.http.get<KpiOverview>('/api/admin/kpis'));
  }

  createAiConfig(purpose: AiPurpose, config: AiConfigFields): Promise<AiModelConfig> {
    return firstValueFrom(
      this.http.post<AiModelConfig>('/api/admin/ai/configs', { purpose, config }),
    );
  }

  changeAiConfig(current: AiModelConfig, config: AiConfigFields): Promise<AiModelConfig> {
    return firstValueFrom(
      this.http.put<AiModelConfig>(`/api/admin/ai/configs/${current.id}`, {
        version: current.version,
        config,
      }),
    );
  }

  deleteAiConfig(config: AiModelConfig): Promise<void> {
    return firstValueFrom(
      this.http.delete<void>(`/api/admin/ai/configs/${config.id}`, {
        params: { version: config.version },
      }),
    );
  }

  /** Ruft den Anbieter mehrmals auf; dauert je nach Anbieter einige Sekunden. */
  testAiConfig(config: AiModelConfig): Promise<AiTestResult> {
    return firstValueFrom(
      this.http.post<AiTestResult>(`/api/admin/ai/configs/${config.id}/test`, {}),
    );
  }

  activateAiConfig(config: AiModelConfig): Promise<AiModelConfig> {
    return firstValueFrom(
      this.http.post<AiModelConfig>(`/api/admin/ai/configs/${config.id}/activate`, {
        version: config.version,
      }),
    );
  }

  deactivateAiConfig(config: AiModelConfig): Promise<AiModelConfig> {
    return firstValueFrom(
      this.http.post<AiModelConfig>(`/api/admin/ai/configs/${config.id}/deactivate`, {
        version: config.version,
      }),
    );
  }

  /** `false` = „Trainer für alle aus“. */
  changeAiCoach(enabled: boolean): Promise<{ enabled: boolean }> {
    return firstValueFrom(this.http.put<{ enabled: boolean }>('/api/admin/ai/coach', { enabled }));
  }
}
