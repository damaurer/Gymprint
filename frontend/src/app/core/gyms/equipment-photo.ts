import { type DeviceType, type EquipmentCatalog, deviceTypeName } from './equipment-catalog';

/**
 * Regeln der Geräteerkennung per Foto (#253, ADR 0109): Größe des gesendeten Bildes, Stufen der Sicherheit und die
 * Kandidaten für die Auswahl mit den Übungen ihres Gerätetyps (globale Zuordnung, #132). Ohne Zugriff auf Kamera,
 * Speicher oder Server, damit Komponenten und Tests dieselben Regeln nutzen.
 */

/** Lange Kante des Bildes, das an den Server geht (dort noch einmal geprüft). */
export const PHOTO_MAX_EDGE = 1024;
/** JPEG-Qualität beim Neukodieren im Client. */
export const PHOTO_QUALITY = 0.85;
/** Ab dieser Sicherheit gilt ein Kandidat als „wahrscheinlich“, ab der unteren als „möglich“. */
export const PHOTO_CONFIDENCE = { high: 0.7, medium: 0.4 } as const;

/** Herstellermodell aus dem Katalog, das zum Kandidaten passt (wie `PhotoMatchDto`). */
export interface PhotoCatalogModel {
  readonly id: string;
  readonly name: string;
  readonly manufacturer: string;
}

/** Kandidat wie `EquipmentPhotoService.Candidate`. */
export interface PhotoCandidate {
  readonly deviceTypeId: string;
  readonly typeModelId: string;
  readonly confidence: number;
  readonly manufacturer: string | null;
  readonly model: string | null;
  readonly features: readonly string[];
  readonly catalogModel: PhotoCatalogModel | null;
}

export interface PhotoResult {
  readonly candidates: readonly PhotoCandidate[];
}

export type ConfidenceLevel = 'high' | 'medium' | 'low';

/** Kandidat für die Anzeige: Typ aus dem Spiegel, Übungen des Typs in Reihenfolge der Namen. */
export interface PhotoCandidateView {
  readonly candidate: PhotoCandidate;
  readonly type: DeviceType;
  readonly name: string;
  readonly level: ConfidenceLevel;
  readonly exerciseIds: readonly string[];
}

/** Zielgröße beim Verkleinern; kleinere Bilder bleiben, wie sie sind. */
export function scaledSize(
  width: number,
  height: number,
  maxEdge = PHOTO_MAX_EDGE,
): { width: number; height: number } {
  const scale = Math.min(1, maxEdge / Math.max(width, height, 1));
  return {
    width: Math.max(1, Math.round(width * scale)),
    height: Math.max(1, Math.round(height * scale)),
  };
}

export function confidenceLevel(confidence: number): ConfidenceLevel {
  if (confidence >= PHOTO_CONFIDENCE.high) return 'high';
  if (confidence >= PHOTO_CONFIDENCE.medium) return 'medium';
  return 'low';
}

/**
 * Kandidaten für die Auswahl: nur Typen, die der Spiegel kennt (ein Typ kann seit der Antwort abgeschaltet sein),
 * jeweils mit den notwendigen Übungen des Typs, die es auf dem Gerät gibt (`known`).
 */
export function photoCandidates(
  result: PhotoResult,
  catalog: EquipmentCatalog | null,
  language: string,
  known: (exerciseId: string) => boolean = () => true,
): PhotoCandidateView[] {
  if (!catalog) return [];
  const types = new Map(catalog.deviceTypes.map((type) => [type.id, type]));
  const views: PhotoCandidateView[] = [];
  for (const candidate of result.candidates) {
    const type = types.get(candidate.deviceTypeId);
    if (!type) continue;
    views.push({
      candidate,
      type,
      name: deviceTypeName(type, language),
      level: confidenceLevel(candidate.confidence),
      exerciseIds: (catalog.required[type.id] ?? []).filter(known),
    });
  }
  return views;
}
