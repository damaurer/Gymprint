import { InjectionToken } from '@angular/core';

import type { LocalDb } from '../offline/local-db';
import { ownExerciseExportSection } from '../exercises/own-exercise-export';
import { exerciseSettingsExportSection } from '../exercises/exercise-settings-export';
import { settingsExportSection } from '../settings/settings-export';
import { planExportSection } from '../plans/plan-usage';
import { coachExportSection } from '../coach/coach-export';
import { rivalExportSection } from '../rivals/rival-export';
import { nutritionExportSection } from '../nutrition/nutrition-export';
import { fitnessProfileExportSection } from '../profile/profile-export';
import { programExportSection } from '../program/program-export';
import { workoutExportSection } from '../workout/workout-usage';

/** Dateiformat der Datenauskunft (#52); Schema: `docs/formate/gymprint-export.schema.json`. */
export const EXPORT_FORMAT = 'gymprint-export';
/** Wie `UserDataExport.SCHEMA_VERSION` auf dem Server. */
export const EXPORT_SCHEMA_VERSION = 1;

/** Abschnitt → Typ → Datensätze, wie `UserDataDocument` auf dem Server. */
export type ExportSections = Record<string, Record<string, unknown[]>>;

export interface UserDataExport {
  readonly format: typeof EXPORT_FORMAT;
  readonly schemaVersion: number;
  readonly exportedAt: string;
  readonly sections: ExportSections;
}

/**
 * Ein Abschnitt, den der Client selbst in IndexedDB führt (synchronisierte Fachobjekte). Ohne Verbindung baut er
 * daraus denselben Abschnitt wie der `UserDataContributor` des Servers; Felder und Reihenfolge wie dort.
 * Module ergänzen ihren Abschnitt in `LOCAL_EXPORT_SECTIONS`.
 */
export interface LocalExportSection {
  /** Name wie `UserDataContributor.section()`. */
  readonly section: string;
  /** Typ → Datensätze; ein leeres Objekt heißt „keine Datensätze“, dann fehlt der Abschnitt. */
  build(db: LocalDb): Promise<Record<string, unknown[]>>;
  /**
   * Typen des Abschnitts, die nur der Server führt (z. B. Bestleistungen): ohne Verbindung aus dem letzten Abruf.
   */
  readonly mirrored?: readonly string[];
}

export const LOCAL_EXPORT_SECTIONS = new InjectionToken<readonly LocalExportSection[]>(
  'LOCAL_EXPORT_SECTIONS',
  {
    factory: () => [
      settingsExportSection,
      ownExerciseExportSection,
      exerciseSettingsExportSection,
      planExportSection,
      workoutExportSection,
      nutritionExportSection,
      fitnessProfileExportSection,
      programExportSection,
      coachExportSection,
      rivalExportSection,
    ],
  },
);

/**
 * Abschnitte, die der Client nicht selbst führt (Profil, Einwilligungen, Einladungen), aus dem letzten Abruf mit
 * Verbindung. Sie lassen sich ohne Verbindung ohnehin nicht ändern.
 */
export interface ExportMirror {
  readonly at: string;
  readonly sections: ExportSections;
}

export const EXPORT_MIRROR_KEY = 'exportMirror';

/**
 * Baut die Datei ohne Server: gespiegelte Abschnitte plus die lokal geführten. Ergibt mit übertragenen Änderungen
 * dieselben Daten wie `GET /api/account/export`; nicht übertragene Änderungen dieses Geräts sind schon enthalten.
 */
export async function buildLocalExport(
  db: LocalDb,
  locals: readonly LocalExportSection[],
  mirror: ExportMirror | null,
  exportedAt: Date,
): Promise<UserDataExport> {
  const localNames = new Set(locals.map((local) => local.section));
  const sections: ExportSections = {};
  for (const [name, content] of Object.entries(mirror?.sections ?? {})) {
    if (!localNames.has(name)) sections[name] = content;
  }
  for (const local of locals) {
    const content = await local.build(db);
    for (const type of local.mirrored ?? []) {
      const records = mirror?.sections[local.section]?.[type];
      if (Array.isArray(records) && records.length > 0) content[type] = records;
    }
    if (Object.values(content).some((records) => records.length > 0))
      sections[local.section] = content;
  }
  return {
    format: EXPORT_FORMAT,
    schemaVersion: EXPORT_SCHEMA_VERSION,
    exportedAt: exportedAt.toISOString(),
    sections,
  };
}

/** Dateiname wie beim Server: Datum des Exports in UTC. */
export function exportFileName(exportedAt: string): string {
  return `gymprint-export-${exportedAt.slice(0, 10)}.json`;
}
