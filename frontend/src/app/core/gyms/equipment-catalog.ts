/**
 * Gerätekatalog im Client (#132, ADR 0104): feine Gerätetypen und ihre globale Zuordnung zu Übungen wie
 * `EquipmentCatalogService.CatalogDto`. Notwendige Übungen (`required`) eines Typs macht jedes verfügbare Gerät mit
 * diesem Typ ausführbar (FR-11), zusätzlich zu den Übungen seines Datensatzes; `optional` ist nur ein Hinweis
 * (Zubehör) und zählt nicht.
 */

export interface DeviceTypeAdjustment {
  readonly nameDe: string;
  readonly nameEn: string;
}

export interface DeviceType {
  readonly id: string;
  /** Art aus dem MVP (`eq-machine` …). */
  readonly kindId: string;
  readonly nameDe: string;
  readonly nameEn: string;
  readonly libraryEquipment: readonly string[];
  readonly weightKind: string | null;
  readonly weightMin: number | null;
  readonly weightMax: number | null;
  readonly weightStep: number | null;
  readonly adjustments: readonly DeviceTypeAdjustment[];
  readonly synonyms: readonly string[];
}

/** Herstellerquelle mit Quellenangabe (#133, FA-HERST-07), wie `EquipmentCatalogService.SourceDto`. */
export interface CatalogSource {
  readonly id: string;
  readonly manufacturer: string;
  readonly attribution: string;
}

export interface EquipmentCatalog {
  readonly revision: number;
  readonly version: string;
  readonly deviceTypes: readonly DeviceType[];
  readonly required: Readonly<Record<string, readonly string[]>>;
  readonly optional: Readonly<Record<string, readonly string[]>>;
  /** Quellen mit Quellenangabe; fehlt in Spiegeln von vor #133. */
  readonly sources?: readonly CatalogSource[];
}

/** Quellenangabe der Quelle eines Geräts, sonst `null`. */
export function sourceAttribution(
  sourceId: string | null | undefined,
  catalog: EquipmentCatalog | null,
): string | null {
  if (!sourceId || !catalog?.sources) return null;
  return catalog.sources.find((source) => source.id === sourceId)?.attribution ?? null;
}

/** Übungen des Geräts für die Regel: eigene des Datensatzes und notwendige seines Typs, ohne Doppelte. */
export function exercisesWithType(
  exerciseIds: readonly string[],
  deviceTypeId: string | null | undefined,
  catalog: EquipmentCatalog | null,
): readonly string[] {
  const fromType = deviceTypeId && catalog ? (catalog.required[deviceTypeId] ?? []) : [];
  if (fromType.length === 0) return exerciseIds;
  return [...new Set([...exerciseIds, ...fromType])];
}

/** Name eines Typs in der Sprache der Oberfläche (`de` sonst Englisch). */
export function deviceTypeName(
  type: Pick<DeviceType, 'nameDe' | 'nameEn'>,
  language: string,
): string {
  return language.startsWith('de') ? type.nameDe : type.nameEn;
}
