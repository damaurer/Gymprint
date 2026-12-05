import { HttpClient, HttpErrorResponse, HttpEventType } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { filter, lastValueFrom, map, tap } from 'rxjs';

import { SyncService } from '../offline/sync.service';
import { UserDataService } from './user-data.service';

export const IMPORT_URL = '/api/account/import';
export const IMPORT_PREVIEW_URL = '/api/account/import/preview';

/** Neu übernommen, schon vorhanden und Konflikte (der vorhandene Stand bleibt). */
export interface ImportCount {
  readonly created: number;
  readonly existing: number;
  readonly conflicts: number;
}

/** Antwort von Vorschau und Import (#94, `ImportSummaryDto`). */
export interface ImportSummary {
  readonly format: string;
  readonly applied: boolean;
  readonly settingsInFile: boolean;
  /** Einstellungen würden übernommen (die Person hat noch keine). */
  readonly settingsApplicable: boolean;
  readonly settingsIncluded: boolean;
  readonly plans: ImportCount;
  readonly workouts: ImportCount;
  readonly exercises: ImportCount;
  readonly nutritionDays: ImportCount;
  readonly other: ImportCount;
  readonly consents: number;
  readonly sections: readonly {
    readonly section: string;
    readonly created: number;
    readonly existing: number;
    readonly conflicts: number;
  }[];
}

/** Kategorien der Vorschau-Karte in ihrer Reihenfolge. */
export const IMPORT_CATEGORIES = [
  'plans',
  'workouts',
  'exercises',
  'nutritionDays',
  'other',
] as const;
export type ImportCategory = (typeof IMPORT_CATEGORIES)[number];

/** Kategorien mit Zahl größer null für eine Spalte der Vorschau, z. B. alle „schon vorhanden“. */
export function importParts(
  summary: ImportSummary,
  kind: keyof ImportCount,
): readonly { readonly category: ImportCategory; readonly count: number }[] {
  return IMPORT_CATEGORIES.map((category) => ({ category, count: summary[category][kind] })).filter(
    (part) => part.count > 0,
  );
}

/** Fehler als Übersetzungsschlüssel mit Werten (z. B. `maxBytes` bei zu großen Dateien). */
export interface ImportError {
  readonly key: string;
  readonly params: Record<string, unknown>;
}

export function importErrorOf(error: unknown): ImportError {
  if (error instanceof HttpErrorResponse) {
    if (error.status === 0) return { key: 'settings.import.offline', params: {} };
    const body = error.error as {
      errorKey?: string;
      maxBytes?: number;
      supportedVersion?: number;
    } | null;
    if (body?.errorKey?.startsWith('error.import.'))
      return {
        key: body.errorKey,
        params: {
          maxMb: body.maxBytes == null ? undefined : Math.round(body.maxBytes / (1024 * 1024)),
          version: body.supportedVersion,
        },
      };
    if (error.status === 413) return { key: 'error.import.tooLarge', params: {} };
    if (body?.errorKey) return { key: body.errorKey, params: {} };
  }
  return { key: 'settings.import.failed', params: {} };
}

/**
 * Import einer Sicherung im Client (#94, FA-SET-07): Vorschau und Import laden dieselbe Datei auf den Server
 * (nur online, docs/02 §3.4), mit Fortschritt beim Hochladen. Nach dem Import holt der Abgleich die neuen Daten auf
 * dieses Gerät; andere Geräte bekommen sie über die Änderungsfolge.
 */
@Injectable({ providedIn: 'root' })
export class UserDataImportService {
  private readonly http = inject(HttpClient);
  private readonly sync = inject(SyncService);
  private readonly userData = inject(UserDataService);

  /** Probelauf: schreibt nichts. `progress` bekommt den Anteil 0 bis 1 beim Hochladen. */
  preview(
    file: Blob,
    includeSettings: boolean,
    progress?: (share: number) => void,
  ): Promise<ImportSummary> {
    return this.upload(IMPORT_PREVIEW_URL, file, includeSettings, progress);
  }

  /** Import ausführen, danach abgleichen. */
  async apply(
    file: Blob,
    includeSettings: boolean,
    progress?: (share: number) => void,
  ): Promise<ImportSummary> {
    const summary = await this.upload(IMPORT_URL, file, includeSettings, progress);
    try {
      await this.sync.sync();
      await this.userData.refreshMirror({ force: true });
    } catch {
      // Der Import ist auf dem Server; der nächste Abgleich holt den Rest
    }
    return summary;
  }

  private upload(
    url: string,
    file: Blob,
    includeSettings: boolean,
    progress?: (share: number) => void,
  ): Promise<ImportSummary> {
    return lastValueFrom(
      this.http
        .post<ImportSummary>(url, file, {
          params: { includeSettings },
          headers: { 'Content-Type': 'application/json' },
          reportProgress: true,
          observe: 'events',
        })
        .pipe(
          tap((event) => {
            if (event.type === HttpEventType.UploadProgress && event.total)
              progress?.(Math.min(1, event.loaded / event.total));
          }),
          filter((event) => event.type === HttpEventType.Response),
          map((event) => event.body as ImportSummary),
        ),
    );
  }
}
