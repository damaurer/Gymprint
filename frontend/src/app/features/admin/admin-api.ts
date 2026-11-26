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

/** Eintrag der Prüfliste; Art zunächst nur `exercise`, später Geräte, Gym-Meldungen, Herstellerzuordnungen. */
export interface ReviewItem {
  readonly kind: 'exercise';
  readonly item: AdminExercise;
  readonly similar: readonly SimilarExercise[];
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
  } | null;
}

/** Felder wie im Sync-Protokoll eigener Übungen. */
export type ExerciseFields = Partial<ExerciseDraft>;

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

  private exerciseAction(exercise: AdminExercise, action: string): Promise<AdminExercise> {
    return firstValueFrom(
      this.http.post<AdminExercise>(`/api/admin/exercises/${exercise.exercise.id}/${action}`, {
        version: exercise.version,
      }),
    );
  }
}
