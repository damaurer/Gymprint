import { type DeviceType, type EquipmentCatalog, deviceTypeName } from './equipment-catalog';
import type { GymEquipment } from './equipment';

/**
 * Regeln der Geräteerkennung per Foto (#253, ADR 0109): Größe des gesendeten Bildes, Zahl der Fotos je Erkennung,
 * Stufen der Sicherheit und die erkannten Geräte (mehrere je Foto) mit ihren Kandidaten und den Übungen ihres
 * Gerätetyps (globale Zuordnung, #132). Ohne Zugriff auf Kamera, Speicher oder Server, damit Komponenten und Tests
 * dieselben Regeln nutzen.
 */

/** Lange Kante des Bildes, das an den Server geht (dort noch einmal geprüft). */
export const PHOTO_MAX_EDGE = 1024;
/** Höchstens so viele Fotos auf einmal; jedes ist eine eigene Anfrage (Tagesgrenze `equipment-photo`). */
export const PHOTO_MAX_FILES = 5;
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

/**
 * Ein Gerät im Foto wie `EquipmentPhotoService.Device`: Lage im Bild und Erklärung für den KI-Chat (Texte, dürfen
 * fehlen; ältere Antworten haben keine Erklärung) und Kandidaten.
 */
export interface PhotoDevice {
  readonly position: string | null;
  readonly explanation?: string | null;
  readonly candidates: readonly PhotoCandidate[];
}

/** Antwort für ein Foto: die erkannten Geräte, das auffälligste zuerst. */
export interface PhotoResult {
  readonly devices: readonly PhotoDevice[];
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

/** Ein erkanntes Gerät für die Anzeige: aus welchem Foto (ab 1), Lage und Kandidaten, die der Spiegel kennt. */
export interface PhotoDeviceView {
  /** Fest je Foto und Gerät, für `track` und die Auswahl. */
  readonly key: string;
  readonly photo: number;
  readonly position: string | null;
  readonly explanation: string | null;
  readonly candidates: readonly PhotoCandidateView[];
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
 * Kandidaten eines Geräts für die Auswahl: nur Typen, die der Spiegel kennt (ein Typ kann seit der Antwort abgeschaltet
 * sein), jeweils mit den notwendigen Übungen des Typs, die es auf dem Gerät gibt (`known`).
 */
export function photoCandidates(
  device: PhotoDevice,
  catalog: EquipmentCatalog | null,
  language: string,
  known: (exerciseId: string) => boolean = () => true,
): PhotoCandidateView[] {
  if (!catalog) return [];
  const types = new Map(catalog.deviceTypes.map((type) => [type.id, type]));
  const views: PhotoCandidateView[] = [];
  for (const candidate of device.candidates) {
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

/**
 * Alle erkannten Geräte aus mehreren Fotos in der Reihenfolge der Fotos; Geräte ohne bekannten Kandidaten fallen weg.
 */
export function photoDevices(
  results: readonly PhotoResult[],
  catalog: EquipmentCatalog | null,
  language: string,
  known: (exerciseId: string) => boolean = () => true,
): PhotoDeviceView[] {
  const views: PhotoDeviceView[] = [];
  results.forEach((result, photo) =>
    result.devices.forEach((device, index) => {
      const candidates = photoCandidates(device, catalog, language, known);
      if (candidates.length > 0)
        views.push({
          key: `${photo}-${index}`,
          photo: photo + 1,
          position: device.position,
          explanation: device.explanation ?? null,
          candidates,
        });
    }),
  );
  return views;
}

/** Typ-IDs aller Kandidaten, um vor der Anzeige zu prüfen, ob der Spiegel sie kennt. */
export function photoTypeIds(results: readonly PhotoResult[]): Set<string> {
  return new Set(
    results.flatMap((result) =>
      result.devices.flatMap((device) => device.candidates.map((c) => c.deviceTypeId)),
    ),
  );
}

/**
 * Vorauswahl je Gerät: der wahrscheinlichste Kandidat, wenn er mindestens „möglich“ ist; bei „unsicher“ entscheidet
 * die Person selbst (`null` = nicht übernehmen).
 */
export function preselect(device: PhotoDeviceView): string | null {
  const best = device.candidates[0];
  return best && best.level !== 'low' ? best.type.id : null;
}

/** Gerät, das es im Gym schon gibt: das Gerät, das „eines mehr“ bekommt, und die Zahl aller passenden Geräte. */
export interface PhotoExisting {
  readonly item: GymEquipment;
  readonly count: number;
}

/** Gewählter Kandidat eines Geräts; mit `existing` heißt übernehmen „eines mehr“ am vorhandenen Gerät. */
export interface PhotoChoice {
  readonly view: PhotoCandidateView;
  readonly existing: PhotoExisting | null;
}

/**
 * Ist der erkannte Kandidat schon im Gym hinterlegt? Mit Herstellermodell aus dem Katalog passen Geräte dieses Modells
 * und das Typmodell des Gerätetyps, sonst alle Geräte des Gerätetyps. Gezählt wird die Anzahl aller passenden Geräte;
 * „eines mehr“ bekommt das Gerät mit genau diesem Modell, sonst das erste.
 */
export function photoExisting(
  candidate: PhotoCandidate,
  inventory: readonly GymEquipment[],
): PhotoExisting | null {
  const modelId = candidate.catalogModel?.id ?? null;
  const matches = inventory.filter((item) =>
    modelId
      ? item.modelId === modelId || item.modelId === candidate.typeModelId
      : item.modelId === candidate.typeModelId || item.deviceTypeId === candidate.deviceTypeId,
  );
  if (matches.length === 0) return null;
  const exact = modelId ?? candidate.typeModelId;
  return {
    item: matches.find((item) => item.modelId === exact) ?? matches[0],
    count: matches.reduce((sum, item) => sum + Math.max(1, item.quantity), 0),
  };
}

/** Gym, zu dem ein Gerät aus dem Chat dazukommen kann (aktuelles Gym, ADR 0059). */
export interface PhotoGym {
  readonly id: string;
  readonly name: string;
  /** Darf die Person die Geräte pflegen (`canMaintainGym`)? */
  readonly maintain: boolean;
}

/**
 * Frage nach dem erkannten Gerät im KI-Chat: ohne aktives Gym erst ein Gym wählen, in einem Homegym nur zum Ansehen
 * keine Frage, sonst „hinzufügen?“ bzw. bei einem schon hinterlegten Gerät „eines mehr?“ mit der Zahl im Gym.
 */
export type PhotoGymOffer =
  | { readonly kind: 'noGym' }
  | { readonly kind: 'readOnly'; readonly gym: PhotoGym }
  | { readonly kind: 'add'; readonly gym: PhotoGym }
  | { readonly kind: 'more'; readonly gym: PhotoGym; readonly existing: PhotoExisting };

export function photoGymOffer(
  candidate: PhotoCandidate,
  gym: PhotoGym | null,
  inventory: readonly GymEquipment[],
): PhotoGymOffer {
  if (!gym) return { kind: 'noGym' };
  if (!gym.maintain) return { kind: 'readOnly', gym };
  const existing = photoExisting(candidate, inventory);
  return existing ? { kind: 'more', gym, existing } : { kind: 'add', gym };
}
