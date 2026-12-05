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
  /** Angaben zur Datei (#95): Fassung, was ihr fehlt, Gewichtseinheit, Hinweise. */
  readonly source: ImportSource;
  readonly sections: readonly {
    readonly section: string;
    readonly created: number;
    readonly existing: number;
    readonly conflicts: number;
  }[];
}

/** Gewichtseinheit für Gewichte ohne eigene Einheit in der Datei (LOCALlift, #95). */
export type ImportWeightUnit = 'kg' | 'lb';

/** Angaben zur Datei (`ImportSummaryDto.SourceDto`). */
export interface ImportSource {
  /** Fassung des Formats: Gymprint-Schemaversion bzw. LOCALlift 1 oder 2. */
  readonly version: number;
  /** Abschnitte, die diese Fassung gar nicht enthalten kann (`settings`, `nutrition`). */
  readonly missing: readonly string[];
  /** Übungen der Datei, die der Bibliothek zugeordnet werden. */
  readonly libraryExercises: number;
  readonly weightUnit: ImportWeightUnit;
  /** Die Datei nennt Pfund: die Vorschau fragt nach der Einheit. */
  readonly weightUnitQuestion: boolean;
  /** Weitere Hinweise als Schlüssel (`settings.import.notice.<key>`). */
  readonly notices: readonly string[];
}

/** Wünsche zum Import aus der Vorschau. */
export interface ImportOptions {
  readonly includeSettings: boolean;
  /** Nur bei LOCALlift-Sicherungen mit Pfund; ohne Angabe gilt, was die Datei vermuten lässt. */
  readonly weightUnit?: ImportWeightUnit;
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
 * Import einer Sicherung im Client (#94, FA-SET-07; LOCALlift-Sicherungen #95): Vorschau und Import laden dieselbe Datei auf den Server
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
    options: ImportOptions,
    progress?: (share: number) => void,
  ): Promise<ImportSummary> {
    return this.upload(IMPORT_PREVIEW_URL, file, options, progress);
  }

  /** Import ausführen, danach abgleichen. */
  async apply(
    file: Blob,
    options: ImportOptions,
    progress?: (share: number) => void,
  ): Promise<ImportSummary> {
    const summary = await this.upload(IMPORT_URL, file, options, progress);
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
    options: ImportOptions,
    progress?: (share: number) => void,
  ): Promise<ImportSummary> {
    const params: Record<string, string | boolean> = { includeSettings: options.includeSettings };
    if (options.weightUnit) params['weightUnit'] = options.weightUnit;
    return lastValueFrom(
      this.http
        .post<ImportSummary>(url, file, {
          params,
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
