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
  /** Offene Prüfpunkte aus dieser Quelle („12 Änderungen offen“). */
  readonly openReviews: number;
  /** Eine Abfrage läuft gerade; „Jetzt abfragen“ ist gesperrt. */
  readonly running: boolean;
  readonly endedAt: string | null;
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

/** Zielspalte der Vorlage mit der Spalte der Datei und den ersten Werten (Spaltenvorschau, #134). */
export interface ColumnPreview {
  readonly column: SourceColumn;
  readonly fileColumn: string | null;
  readonly samples: readonly string[];
}

/** Vorschau eines Laufs: Beispiele (Modellnamen), Zeilenfehler mit Grund und Wirkung als Zahl. */
export interface RunPreview {
  readonly columns?: readonly ColumnPreview[];
  readonly unmapped?: readonly string[];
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

/** Modell einer Abfrage mit Vorher und Nachher (nur Werte des Herstellers) und betroffenen Gym-Geräten. */
export interface SyncChange {
  readonly kind: 'created' | 'updated' | 'discontinued';
  readonly modelId: string | null;
  readonly name: string;
  readonly before: Readonly<Record<string, unknown>> | null;
  readonly after: Readonly<Record<string, unknown>> | null;
  readonly equipment: number;
}

export interface RunDetail {
  readonly run: SyncRun;
  readonly changes: readonly SyncChange[];
  readonly changesTruncated: boolean;
  readonly reviews: readonly {
    readonly id: string;
    readonly kind: SourceReviewKind;
    readonly status: 'open' | 'approved' | 'dismissed';
    readonly modelName: string;
    readonly detailText: string | null;
  }[];
}

export const SOURCE_REVIEW_KINDS = [
  'unknown-type',
  'uncertain-exercise',
  'manufacturer-duplicate',
] as const;
export type SourceReviewKind = (typeof SOURCE_REVIEW_KINDS)[number];

/** Ab dieser Sicherheit darf ein Vorschlag in die Sammelfreigabe (wie `HIGH_CONFIDENCE` am Server). */
export const HIGH_CONFIDENCE = 0.9;

export interface ReviewFilter {
  readonly sourceId?: string | null;
  readonly runId?: string | null;
  readonly kind?: SourceReviewKind | null;
}

/** Prüfpunkt der Herstellerabfrage: unbekannter Gerätetyp, unsichere Übung oder Dublette eines Mitgliederdatensatzes. */
export interface SourceReview {
  readonly id: string;
  readonly kind: SourceReviewKind;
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
  readonly sourceId: string | null;
  readonly sourceName: string | null;
  readonly runId: string | null;
  readonly suggestedDeviceTypeId: string | null;
  /** Sicherheit des Vorschlags 0 bis 1, ohne Vorschlag `null`. */
  readonly confidence: number | null;
  /** Herkunft des Vorschlags: Regel oder Sprachmodell. */
  readonly suggestionOrigin: 'rule' | 'model' | null;
  /** Gewichtsart, von, bis, Schritt mit `|` getrennt (Vergleich bei Dubletten). */
  readonly modelWeights: string | null;
  readonly suggestedWeights: string | null;
}

/** Vorschlag mit hoher Sicherheit (Sammelfreigabe). */
export function isHighConfidence(item: SourceReview): boolean {
  const suggestion =
    item.kind === 'unknown-type'
      ? item.suggestedDeviceTypeId
      : item.kind === 'uncertain-exercise'
        ? item.suggestedExerciseId
        : item.suggestedModelId;
  return suggestion !== null && item.confidence !== null && item.confidence >= HIGH_CONFIDENCE;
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

  runDetail(source: ManufacturerSource, runId: string): Promise<RunDetail> {
    return firstValueFrom(this.http.get<RunDetail>(`${BASE}/${source.id}/runs/${runId}`));
  }

  /** Wirkung von „Quelle beenden“ für die Rückfrage. */
  endImpact(source: ManufacturerSource): Promise<{ models: number; equipment: number }> {
    return firstValueFrom(
      this.http.get<{ models: number; equipment: number }>(`${BASE}/${source.id}/end-impact`),
    );
  }

  end(source: ManufacturerSource, models: number): Promise<ManufacturerSource> {
    return firstValueFrom(
      this.http.post<ManufacturerSource>(`${BASE}/${source.id}/end`, { models }),
    );
  }

  reviews(filter: ReviewFilter = {}): Promise<SourceReview[]> {
    const params: Record<string, string> = {};
    if (filter.sourceId) params['sourceId'] = filter.sourceId;
    if (filter.runId) params['runId'] = filter.runId;
    if (filter.kind) params['kind'] = filter.kind;
    return firstValueFrom(this.http.get<SourceReview[]>(`${BASE}/reviews`, { params }));
  }

  approve(
    item: SourceReview,
    exerciseId: string | null,
    deviceTypeId: string | null = null,
  ): Promise<void> {
    return firstValueFrom(
      this.http.post<void>(`${BASE}/reviews/${item.id}/approve`, { exerciseId, deviceTypeId }),
    );
  }

  /** Sammelfreigabe; der Server gibt nur Vorschläge mit hoher Sicherheit frei. */
  approveAll(items: readonly SourceReview[]): Promise<{ approved: number; skipped: number }> {
    return firstValueFrom(
      this.http.post<{ approved: number; skipped: number }>(`${BASE}/reviews/approve-all`, {
        ids: items.map((item) => item.id),
      }),
    );
  }

  dismiss(item: SourceReview): Promise<void> {
    return firstValueFrom(this.http.post<void>(`${BASE}/reviews/${item.id}/dismiss`, null));
  }
}
