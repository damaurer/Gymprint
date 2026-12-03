import { HttpClient, HttpHeaders } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { firstValueFrom } from 'rxjs';

const BASE = '/api/admin/manufacturer-sources';

/** Zustand einer Quelle wie `ManufacturerSourceService.SourceDto.state`. */
export type SourceState = 'inactive' | 'active' | 'paused' | 'ended';

/** Spalten der Vorlage `docs/hersteller/produktliste-vorlage.csv` (`FileManufacturerAdapter.COLUMNS`). */
export const SOURCE_COLUMNS = [
  'article_number',
  'model_name',
  'product_line',
  'equipment_type',
  'weight_kind',
  'weight_min',
  'weight_max',
  'weight_step',
  'weight_unit',
  'adjustments',
  'exercises',
  'status',
  'external_id',
] as const;
export type SourceColumn = (typeof SOURCE_COLUMNS)[number];

export interface ManufacturerSource {
  readonly id: string;
  readonly version: number;
  readonly manufacturerId: string;
  readonly manufacturerName: string;
  readonly kind: 'file' | 'feed';
  readonly address: string | null;
  readonly credentialRef: string | null;
  readonly intervalDays: number | null;
  readonly licenseRef: string;
  readonly attribution: string | null;
  readonly columnMapping: Readonly<Partial<Record<SourceColumn, string>>>;
  readonly state: SourceState;
  readonly lastRunAt: string | null;
  readonly lastResult: 'success' | 'partial' | 'failed' | null;
  readonly nextRunAt: string | null;
  readonly consecutiveFailures: number;
  readonly pausedAt: string | null;
  readonly pendingDataAsOf: string | null;
  readonly pendingUploadedAt: string | null;
  readonly trialPassed: boolean;
  readonly targetAllowed: boolean;
}

export interface SourceInput {
  readonly manufacturerId?: string;
  readonly kind?: 'file' | 'feed';
  readonly address: string | null;
  readonly credentialRef: string | null;
  readonly intervalDays: number | null;
  readonly licenseRef: string;
  readonly attribution: string | null;
  readonly columnMapping: Readonly<Partial<Record<SourceColumn, string>>>;
}

/** Vorschau eines Laufs: Beispiele (Modellnamen), Zeilenfehler mit Grund und Wirkung als Zahl. */
export interface RunPreview {
  readonly samples?: Readonly<Partial<Record<'created' | 'updated' | 'discontinued', string[]>>>;
  readonly rowErrors?: readonly { readonly row: number; readonly reason: string }[];
  readonly gyms?: number;
  readonly equipment?: number;
}

export interface SyncRun {
  readonly id: string;
  readonly sourceId: string;
  readonly startedAt: string;
  readonly finishedAt: string | null;
  readonly dataAsOf: string | null;
  readonly status: 'running' | 'success' | 'partial' | 'failed' | 'unchanged';
  readonly trigger: 'schedule' | 'manual' | 'upload';
  readonly trial: boolean;
  readonly created: number;
  readonly updated: number;
  readonly discontinued: number;
  readonly review: number;
  readonly errors: number;
  readonly errorKind: string | null;
  readonly preview: RunPreview | null;
}

/** Prüfpunkt der Herstellerabfrage: unsichere Übung oder Dublette eines Mitgliederdatensatzes. */
export interface SourceReview {
  readonly id: string;
  readonly kind: 'uncertain-exercise' | 'manufacturer-duplicate';
  readonly createdAt: string;
  readonly modelId: string;
  readonly modelName: string;
  readonly manufacturerText: string | null;
  readonly modelText: string | null;
  readonly suggestedModelId: string | null;
  readonly suggestedModelName: string | null;
  readonly suggestedExerciseId: string | null;
  readonly detailText: string | null;
  readonly gyms: number;
}

/** Aufrufe der Administration der Herstellerquellen (#133, ADR 0105); alles nur online. */
@Injectable({ providedIn: 'root' })
export class ManufacturerSourcesApi {
  private readonly http = inject(HttpClient);

  sources(): Promise<ManufacturerSource[]> {
    return firstValueFrom(this.http.get<ManufacturerSource[]>(BASE));
  }

  create(input: SourceInput): Promise<ManufacturerSource> {
    return firstValueFrom(this.http.post<ManufacturerSource>(BASE, input));
  }

  update(source: ManufacturerSource, input: SourceInput): Promise<ManufacturerSource> {
    return firstValueFrom(
      this.http.put<ManufacturerSource>(`${BASE}/${source.id}`, {
        ...input,
        version: source.version,
      }),
    );
  }

  /** Lädt eine Datei (CSV oder xlsx) mit ihrem Stand hoch; die Antwort ist der Probelauf. */
  upload(source: ManufacturerSource, content: ArrayBuffer, dataAsOf: string): Promise<SyncRun> {
    return firstValueFrom(
      this.http.post<SyncRun>(`${BASE}/${source.id}/files`, content, {
        params: { dataAsOf },
        headers: new HttpHeaders({ 'Content-Type': 'application/octet-stream' }),
      }),
    );
  }

  trial(source: ManufacturerSource): Promise<SyncRun> {
    return firstValueFrom(this.http.post<SyncRun>(`${BASE}/${source.id}/trial`, null));
  }

  activate(source: ManufacturerSource): Promise<ManufacturerSource> {
    return firstValueFrom(
      this.http.post<ManufacturerSource>(`${BASE}/${source.id}/activate`, null),
    );
  }

  pause(source: ManufacturerSource): Promise<ManufacturerSource> {
    return firstValueFrom(this.http.post<ManufacturerSource>(`${BASE}/${source.id}/pause`, null));
  }

  resume(source: ManufacturerSource): Promise<ManufacturerSource> {
    return firstValueFrom(this.http.post<ManufacturerSource>(`${BASE}/${source.id}/resume`, null));
  }

  /** „Jetzt abfragen“. */
  run(source: ManufacturerSource): Promise<SyncRun> {
    return firstValueFrom(this.http.post<SyncRun>(`${BASE}/${source.id}/run`, null));
  }

  runs(source: ManufacturerSource): Promise<SyncRun[]> {
    return firstValueFrom(this.http.get<SyncRun[]>(`${BASE}/${source.id}/runs`));
  }

  reviews(): Promise<SourceReview[]> {
    return firstValueFrom(this.http.get<SourceReview[]>(`${BASE}/reviews`));
  }

  approve(item: SourceReview, exerciseId: string | null): Promise<void> {
    return firstValueFrom(
      this.http.post<void>(`${BASE}/reviews/${item.id}/approve`, { exerciseId }),
    );
  }

  dismiss(item: SourceReview): Promise<void> {
    return firstValueFrom(this.http.post<void>(`${BASE}/reviews/${item.id}/dismiss`, null));
  }
}
