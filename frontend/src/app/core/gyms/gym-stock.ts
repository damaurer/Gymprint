import {
  type CatalogManufacturer,
  type DeviceType,
  type EquipmentCatalog,
  type GymTemplate,
  deviceTypeName,
  localized,
} from './equipment-catalog';
import type { EquipmentModel, EquipmentValues, WeightKind } from './equipment';
import { normalizeSearchText } from '../exercises/exercise-search';

/**
 * Regeln für „Gym bestücken“ (#135, FA-GYM-30, ADR 0107): Zeilen der Abhakliste aus Herstellermodellen oder aus einer
 * Vorlage, Gruppierung, Filter und Suche der Hersteller. Ohne Zugriff auf Speicher oder Server, damit Komponenten und
 * Tests dieselben Regeln nutzen.
 */

/** Modell eines Herstellers wie `GymManufacturerService.ManufacturerModelDto`. */
export interface ManufacturerModel {
  readonly id: string;
  readonly version: number;
  readonly name: string;
  readonly typeId: string;
  readonly deviceTypeId: string | null;
  readonly modelText: string | null;
  readonly productLine: string | null;
  readonly weightKind: WeightKind | null;
  readonly weightMin: number | null;
  readonly weightMax: number | null;
  readonly weightStep: number | null;
  readonly status: 'current' | 'discontinued';
  readonly manufacturerId: string;
  readonly sourceId: string | null;
  readonly sourceAsOf: string | null;
  readonly exerciseIds: readonly string[];
}

/** Hersteller zur Auswahl wie `ManufacturerChoiceDto`; `provider`: an anderen Standorten desselben Anbieters. */
export interface ManufacturerChoice {
  readonly id: string;
  readonly name: string;
  readonly models: number;
  readonly provider: boolean;
}

export interface GymManufacturers {
  readonly gymId: string;
  readonly assigned: readonly ManufacturerChoice[];
  readonly suggested: readonly ManufacturerChoice[];
}

/** Zeile der Abhakliste: ein Modell (Hersteller oder Typmodell) mit Anzahl, Bereich und Gewichtswerten. */
export interface StockRow {
  readonly key: string;
  readonly model: EquipmentModel;
  /** Gruppe (Bereich der Vorlage bzw. Art des Geräts) für die zuklappbaren Abschnitte. */
  readonly group: string;
  /** Hersteller der Zeile (Filter-Chips); `null` bei Vorlagen und „Anderes Gerät“. */
  readonly manufacturerId: string | null;
  /** Gerätetyp für die Anzeige (Typname), sonst leer. */
  readonly typeName: string | null;
  readonly discontinued: boolean;
  readonly checked: boolean;
  readonly values: EquipmentValues;
}

/** Typmodell aus Katalog und Vorlage als Gerätedatensatz (lokal, offline übernehmbar). */
export function typeModel(
  type: DeviceType,
  modelId: string,
  catalog: EquipmentCatalog,
  language: string,
): EquipmentModel {
  const exerciseIds = [...(catalog.required[type.id] ?? [])];
  return {
    id: modelId,
    name: deviceTypeName(type, language),
    typeId: type.kindId,
    deviceTypeId: type.id,
    manufacturerText: null,
    modelText: null,
    weightKind: (type.weightKind as WeightKind | null) ?? null,
    weightMin: type.weightMin,
    weightMax: type.weightMax,
    weightStep: type.weightStep,
    origin: 'type',
    reviewStatus: 'reviewed',
    adjustments: [],
    exerciseIds,
    exercisesMissing: exerciseIds.length === 0,
  };
}

/** Zeilen einer Vorlage: je Gerätetyp eine Zeile mit Standardanzahl, nicht abgehakt. Unbekannte Typen fallen weg. */
export function templateRows(
  template: GymTemplate,
  catalog: EquipmentCatalog,
  language: string,
): StockRow[] {
  const types = new Map(catalog.deviceTypes.map((type) => [type.id, type]));
  const rows: StockRow[] = [];
  for (const item of template.items) {
    const type = types.get(item.deviceTypeId);
    if (!type) continue;
    const area = localized(item.areaDe, item.areaEn, language);
    rows.push({
      key: `${template.id}:${item.deviceTypeId}`,
      model: typeModel(type, item.modelId, catalog, language),
      group: area,
      manufacturerId: null,
      typeName: null,
      discontinued: false,
      checked: false,
      values: { quantity: item.quantity, area },
    });
  }
  return rows;
}

/** Herstellermodell als Gerätedatensatz. */
export function manufacturerModel(model: ManufacturerModel, manufacturer: string): EquipmentModel {
  return {
    id: model.id,
    version: model.version,
    name: model.name,
    typeId: model.typeId,
    deviceTypeId: model.deviceTypeId,
    manufacturerText: manufacturer,
    modelText: model.modelText,
    weightKind: model.weightKind,
    weightMin: model.weightMin,
    weightMax: model.weightMax,
    weightStep: model.weightStep,
    origin: 'manufacturer',
    reviewStatus: 'reviewed',
    adjustments: [],
    exerciseIds: [...model.exerciseIds],
    exercisesMissing: model.exerciseIds.length === 0,
    sourceId: model.sourceId,
    sourceAsOf: model.sourceAsOf,
  };
}

/**
 * Zeilen der Modelle eines Herstellers, gruppiert nach Art des Geräts (`kindName`). Eingestellte Modelle bleiben
 * wählbar und stehen am Ende ihrer Gruppe.
 */
export function manufacturerRows(
  manufacturerId: string,
  manufacturer: string,
  models: readonly ManufacturerModel[],
  catalog: EquipmentCatalog | null,
  language: string,
  kindName: (kindId: string) => string,
): StockRow[] {
  const types = new Map((catalog?.deviceTypes ?? []).map((type) => [type.id, type]));
  return [...models]
    .sort(
      (a, b) =>
        Number(a.status === 'discontinued') - Number(b.status === 'discontinued') ||
        a.name.localeCompare(b.name),
    )
    .map((model) => {
      const type = model.deviceTypeId ? types.get(model.deviceTypeId) : undefined;
      return {
        key: model.id,
        model: manufacturerModel(model, manufacturer),
        group: kindName(model.typeId),
        manufacturerId,
        typeName: type ? deviceTypeName(type, language) : null,
        discontinued: model.status === 'discontinued',
        checked: false,
        values: { quantity: 1 },
      };
    });
}

/** Abschnitte in der Reihenfolge des ersten Auftretens. */
export function stockGroups(
  rows: readonly StockRow[],
): { readonly group: string; readonly rows: readonly StockRow[] }[] {
  const groups = new Map<string, StockRow[]>();
  for (const row of rows) groups.set(row.group, [...(groups.get(row.group) ?? []), row]);
  return [...groups.entries()].map(([group, items]) => ({ group, rows: items }));
}

/** Autovervollständigung der Hersteller über Name und Aliasnamen (Wortanfang), höchstens `limit`. */
export function matchManufacturers(
  manufacturers: readonly CatalogManufacturer[],
  query: string,
  limit = 8,
): CatalogManufacturer[] {
  const needle = normalizeSearchText(query);
  if (!needle) return [];
  const scored: { item: CatalogManufacturer; score: number }[] = [];
  for (const item of manufacturers) {
    let best = -1;
    for (const name of [item.name, ...item.aliases]) {
      const text = normalizeSearchText(name);
      if (text.startsWith(needle)) best = Math.max(best, 2);
      else if (text.split(' ').some((word) => word.startsWith(needle))) best = Math.max(best, 1);
    }
    if (best >= 0) scored.push({ item, score: best });
  }
  return scored
    .sort((a, b) => b.score - a.score || a.item.name.localeCompare(b.item.name))
    .slice(0, limit)
    .map((entry) => entry.item);
}
