import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { firstValueFrom } from 'rxjs';

import type { AdminAuditEntry } from './admin-api';

/** Anlass einer Vorlage (`rival_reaction_template.occasion`). */
export type ReactionOccasion = 'started' | 'record';

export const REACTION_OCCASIONS: readonly ReactionOccasion[] = ['started', 'record'];

/** Sprache × Fassung; alle sechs Pflicht (`RivalAdminService.TemplateTexts`). */
export interface ReactionTexts {
  readonly deNeutral: string;
  readonly deFemale: string;
  readonly deMale: string;
  readonly enNeutral: string;
  readonly enFemale: string;
  readonly enMale: string;
}

export const TEXT_FIELDS: readonly (keyof ReactionTexts)[] = [
  'deNeutral',
  'deFemale',
  'deMale',
  'enNeutral',
  'enFemale',
  'enMale',
];

/** Höchstlänge je Fassung wie die Spalte (`RivalAdminService.MAX_TEXT`). */
export const REACTION_TEXT_MAX = 120;

export interface ReactionTemplate {
  readonly id: string;
  readonly occasion: ReactionOccasion;
  readonly position: number;
  readonly emoji: string | null;
  readonly active: boolean;
  readonly texts: ReactionTexts;
  readonly version: number;
  /** Schon in einer Reaktion verwendet: nur abschalten, nicht löschen (FA-RIVAL-14). */
  readonly used: boolean;
}

export interface ReactionTemplates {
  readonly templates: readonly ReactionTemplate[];
  /** Text der Benachrichtigung je Sprache, `{0}` steht für Emoji und Text. */
  readonly pushFormat: Readonly<Record<'de' | 'en', string>>;
  /** So viele aktive Vorlagen erscheinen als Aktionen in der Benachrichtigung. */
  readonly notificationActions: number;
}

/** Person nur als Nummer (`RivalAdminService.SubjectDto`); `null`, wenn ihr Konto gelöscht ist (#122). */
export interface RivalSubject {
  readonly number: number | null;
  readonly excluded: boolean;
  readonly excludedUntil: string | null;
  readonly openReports: number;
}

export type RivalReportReason =
  'unwanted' | 'reactions' | 'name' | 'other' | 'many_connections' | 'many_reactions';

export interface RivalReport {
  readonly id: string;
  readonly reason: RivalReportReason;
  readonly source: 'member' | 'auto';
  /** Meldende Person als Nummer; `null` bei automatischer Erkennung oder gelöschtem Konto. */
  readonly reporter: number | null;
  readonly reported: RivalSubject;
  readonly note: string | null;
  readonly ended: boolean;
  readonly status: 'open' | 'done';
  readonly result: string | null;
  /** `account_deleted`: von der Kontolöschung der gemeldeten Person geschlossen, ohne Ergebnis (#122). */
  readonly closure: 'account_deleted' | null;
  readonly count: number | null;
  readonly limit: number | null;
  readonly days: number | null;
  readonly createdAt: string;
  readonly resolvedAt: string | null;
}

export interface RivalReports {
  readonly open: readonly RivalReport[];
  readonly done: readonly RivalReport[];
  readonly openCount: number;
}

export interface RivalExclusion {
  readonly number: number;
  readonly excludedAt: string;
  /** `null` = dauerhaft. */
  readonly until: string | null;
  readonly reason: string;
}

export interface RivalSettings {
  readonly maxRivals: number;
  readonly defaultMaxRivals: number;
  readonly version: number;
  readonly history: readonly AdminAuditEntry[];
}

/** Aufrufe der Administration des Kontrahenten-Modus (#121, `/api/admin/rivals`); alles nur online. */
@Injectable({ providedIn: 'root' })
export class RivalAdminApi {
  private readonly http = inject(HttpClient);
  private static readonly BASE = '/api/admin/rivals';

  templates(): Promise<ReactionTemplates> {
    return firstValueFrom(
      this.http.get<ReactionTemplates>(`${RivalAdminApi.BASE}/reaction-templates`),
    );
  }

  createTemplate(draft: {
    occasion: ReactionOccasion;
    emoji: string | null;
    active: boolean;
    texts: ReactionTexts;
  }): Promise<ReactionTemplate> {
    return firstValueFrom(
      this.http.post<ReactionTemplate>(`${RivalAdminApi.BASE}/reaction-templates`, draft),
    );
  }

  updateTemplate(
    template: ReactionTemplate,
    change: { emoji: string | null; active: boolean; texts: ReactionTexts },
  ): Promise<ReactionTemplate> {
    return firstValueFrom(
      this.http.put<ReactionTemplate>(
        `${RivalAdminApi.BASE}/reaction-templates/${encodeURIComponent(template.id)}`,
        { version: template.version, ...change },
      ),
    );
  }

  reorder(occasion: ReactionOccasion, ids: readonly string[]): Promise<ReactionTemplates> {
    return firstValueFrom(
      this.http.put<ReactionTemplates>(`${RivalAdminApi.BASE}/reaction-templates/order`, {
        occasion,
        ids,
      }),
    );
  }

  deleteTemplate(id: string): Promise<unknown> {
    return firstValueFrom(
      this.http.delete(`${RivalAdminApi.BASE}/reaction-templates/${encodeURIComponent(id)}`),
    );
  }

  reports(): Promise<RivalReports> {
    return firstValueFrom(this.http.get<RivalReports>(`${RivalAdminApi.BASE}/reports`));
  }

  closeReport(id: string, result: string): Promise<RivalReport> {
    return firstValueFrom(
      this.http.post<RivalReport>(`${RivalAdminApi.BASE}/reports/${encodeURIComponent(id)}/close`, {
        result,
      }),
    );
  }

  excludeReported(id: string, reason: string, until: string | null): Promise<RivalReport> {
    return firstValueFrom(
      this.http.post<RivalReport>(
        `${RivalAdminApi.BASE}/reports/${encodeURIComponent(id)}/exclude`,
        { reason, until },
      ),
    );
  }

  exclusions(): Promise<RivalExclusion[]> {
    return firstValueFrom(this.http.get<RivalExclusion[]>(`${RivalAdminApi.BASE}/exclusions`));
  }

  lift(number: number): Promise<unknown> {
    return firstValueFrom(this.http.post(`${RivalAdminApi.BASE}/exclusions/${number}/lift`, null));
  }

  settings(): Promise<RivalSettings> {
    return firstValueFrom(this.http.get<RivalSettings>(`${RivalAdminApi.BASE}/settings`));
  }

  changeSettings(version: number, maxRivals: number): Promise<RivalSettings> {
    return firstValueFrom(
      this.http.put<RivalSettings>(`${RivalAdminApi.BASE}/settings`, { version, maxRivals }),
    );
  }
}
