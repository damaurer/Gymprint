import { HttpClient, HttpHeaders } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { firstValueFrom } from 'rxjs';

import type { DeviceType } from '../../core/gyms/equipment-catalog';

const BASE = '/api/admin/equipment-catalog';

/** Rolle einer Zuordnung; `removed` = Zeile der Datei, die die Administration entfernt hat. */
export type AssignmentRole = 'required' | 'optional' | 'removed';

/** Gerätetyp in der Administration wie `EquipmentCatalogService.AdminTypeDto`. */
export interface AdminDeviceType {
  readonly type: DeviceType;
  readonly version: number;
  readonly position: number;
  readonly active: boolean;
  readonly curatedAt: string | null;
  readonly required: number;
  readonly optional: number;
  readonly models: number;
}

export interface DeviceTypeAssignment {
  readonly exerciseId: string;
  readonly role: AssignmentRole;
  readonly origin: 'file' | 'admin';
}

export interface AdminDeviceTypeDetail {
  readonly type: AdminDeviceType;
  readonly assignments: readonly DeviceTypeAssignment[];
}

/** Wirkung einer Änderung: betroffene Gyms und Sportler (nur Anzahlen). */
export interface CatalogImpact {
  readonly gyms: number;
  readonly athletes: number;
}

export interface AssignmentResult {
  readonly deviceTypeId: string;
  readonly exerciseId: string;
  readonly role: AssignmentRole | null;
  readonly impact: CatalogImpact;
}

export interface Manufacturer {
  readonly id: string;
  readonly version: number;
  readonly slug: string | null;
  readonly name: string;
  readonly country: string | null;
  readonly website: string | null;
  readonly wikidataId: string | null;
  readonly source: 'wikidata' | 'manuell' | 'admin';
  readonly aliases: readonly string[];
  readonly active: boolean;
}

export interface ManufacturerInput {
  readonly name: string;
  readonly country: string | null;
  readonly website: string | null;
  readonly active?: boolean;
}

/** Offener Prüfpunkt „unbekannter Gerätetyp“ bzw. „unbekannter Hersteller“. */
export interface CatalogSuggestion {
  readonly id: string;
  readonly kind: 'unknown-type' | 'unknown-manufacturer';
  readonly createdAt: string;
  readonly modelId: string;
  readonly modelName: string;
  readonly modelText: string | null;
  readonly manufacturerText: string | null;
  readonly kindId: string;
  readonly suggestedDeviceTypeId: string | null;
  readonly suggestedManufacturerId: string | null;
  readonly gyms: number;
}

export interface SuggestionRun {
  readonly deviceTypes: number;
  readonly withSuggestion: number;
  readonly manufacturersAssigned: number;
  readonly manufacturerReview: number;
}

export interface ImportCounts {
  readonly created: number;
  readonly updated: number;
  readonly removed: number;
  readonly unchanged: number;
  readonly kept: number;
  readonly skipped: number;
  readonly assigned: number;
  readonly review: number;
  readonly gyms: number;
}

export interface CatalogImport {
  readonly id: string;
  readonly kind: 'device-types' | 'assignments' | 'manufacturers' | 'templates';
  readonly status: 'previewed' | 'executed' | 'discarded';
  readonly dataVersion: string;
  readonly currentVersion: string | null;
  readonly previewedAt: string;
  readonly executedAt: string | null;
  readonly preview: {
    readonly counts: ImportCounts;
    readonly gyms: number;
    readonly athletes: number;
    readonly created: readonly string[];
    readonly updated: readonly string[];
    readonly removed: readonly string[];
  };
  readonly result: ImportCounts | null;
}

/** Änderbare Angaben eines Typs (`EquipmentCatalogAdminResource.TypeRequest`). */
export interface DeviceTypeChange {
  readonly version: number;
  readonly nameDe: string;
  readonly nameEn: string;
  readonly libraryEquipment: readonly string[];
  readonly weightKind: string | null;
  readonly weightMin: number | null;
  readonly weightMax: number | null;
  readonly weightStep: number | null;
  readonly synonyms: readonly string[];
  readonly active: boolean;
}

/** Aufrufe der Administration des Gerätekatalogs (#132, ADR 0104); alles nur online. */
@Injectable({ providedIn: 'root' })
export class DeviceCatalogApi {
  private readonly http = inject(HttpClient);

  types(): Promise<AdminDeviceType[]> {
    return firstValueFrom(this.http.get<AdminDeviceType[]>(`${BASE}/device-types`));
  }

  type(id: string): Promise<AdminDeviceTypeDetail> {
    return firstValueFrom(
      this.http.get<AdminDeviceTypeDetail>(`${BASE}/device-types/${encodeURIComponent(id)}`),
    );
  }

  changeType(id: string, change: DeviceTypeChange): Promise<AdminDeviceType> {
    return firstValueFrom(
      this.http.put<AdminDeviceType>(`${BASE}/device-types/${encodeURIComponent(id)}`, change),
    );
  }

  impact(
    typeId: string,
    exerciseId: string,
    role: 'required' | 'optional' | null,
  ): Promise<CatalogImpact> {
    return firstValueFrom(
      this.http.post<CatalogImpact>(
        `${BASE}/device-types/${encodeURIComponent(typeId)}/assignments/impact`,
        {
          exerciseId,
          role,
        },
      ),
    );
  }

  assign(
    typeId: string,
    exerciseId: string,
    role: 'required' | 'optional',
  ): Promise<AssignmentResult> {
    return firstValueFrom(
      this.http.put<AssignmentResult>(
        `${BASE}/device-types/${encodeURIComponent(typeId)}/assignments`,
        {
          exerciseId,
          role,
        },
      ),
    );
  }

  unassign(typeId: string, exerciseId: string): Promise<AssignmentResult> {
    return firstValueFrom(
      this.http.delete<AssignmentResult>(
        `${BASE}/device-types/${encodeURIComponent(typeId)}/assignments/${encodeURIComponent(exerciseId)}`,
      ),
    );
  }

  manufacturers(query = ''): Promise<Manufacturer[]> {
    return firstValueFrom(
      this.http.get<Manufacturer[]>(`${BASE}/manufacturers`, { params: { q: query } }),
    );
  }

  createManufacturer(input: ManufacturerInput): Promise<Manufacturer> {
    return firstValueFrom(this.http.post<Manufacturer>(`${BASE}/manufacturers`, input));
  }

  changeManufacturer(item: Manufacturer, input: ManufacturerInput): Promise<Manufacturer> {
    return firstValueFrom(
      this.http.put<Manufacturer>(`${BASE}/manufacturers/${item.id}`, {
        ...input,
        version: item.version,
      }),
    );
  }

  suggestions(): Promise<CatalogSuggestion[]> {
    return firstValueFrom(this.http.get<CatalogSuggestion[]>(`${BASE}/suggestions`));
  }

  runSuggestions(): Promise<SuggestionRun> {
    return firstValueFrom(this.http.post<SuggestionRun>(`${BASE}/suggestions/run`, null));
  }

  approve(
    item: CatalogSuggestion,
    deviceTypeId: string | null,
    manufacturerId: string | null = null,
  ): Promise<CatalogSuggestion> {
    return firstValueFrom(
      this.http.post<CatalogSuggestion>(`${BASE}/suggestions/${item.id}/approve`, {
        deviceTypeId,
        manufacturerId,
      }),
    );
  }

  dismiss(item: CatalogSuggestion): Promise<void> {
    return firstValueFrom(this.http.post<void>(`${BASE}/suggestions/${item.id}/dismiss`, null));
  }

  /** Lädt eine Katalogdatei hoch; die Antwort ist die Vorschau (Probelauf). */
  previewImport(content: string): Promise<CatalogImport> {
    return firstValueFrom(
      this.http.post<CatalogImport>(`${BASE}/imports`, content, {
        headers: new HttpHeaders({ 'Content-Type': 'application/json' }),
      }),
    );
  }

  imports(): Promise<CatalogImport[]> {
    return firstValueFrom(this.http.get<CatalogImport[]>(`${BASE}/imports`));
  }

  executeImport(item: CatalogImport): Promise<CatalogImport> {
    return firstValueFrom(
      this.http.post<CatalogImport>(`${BASE}/imports/${item.id}/execute`, null),
    );
  }

  discardImport(item: CatalogImport): Promise<CatalogImport> {
    return firstValueFrom(
      this.http.post<CatalogImport>(`${BASE}/imports/${item.id}/discard`, null),
    );
  }
}
