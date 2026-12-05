import { HttpClient, HttpErrorResponse } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { firstValueFrom } from 'rxjs';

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
}
