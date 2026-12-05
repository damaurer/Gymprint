import type { LocalExportSection } from '../data/user-data-export';
import { RIVAL_PROFILE_ENTITY } from './rival';

/** Felder in der Reihenfolge von `RivalDataContributor.ProfileRecord`. */
export const RIVAL_EXPORT_FIELDS = [
  'active',
  'shareValues',
  'hideDetails',
  'quietFrom',
  'quietTo',
  'consentVersion',
  'consentedAt',
  'excludedAt',
] as const;

/** Kontrahentenprofil im Export ohne Server (#115): wie auf dem Server ohne ID, Version und Feld-Uhren. */
export const rivalExportSection: LocalExportSection = {
  section: 'rival',
  async build(db): Promise<Record<string, unknown[]>> {
    const records = await db.records(RIVAL_PROFILE_ENTITY).toArray();
    if (records.length === 0) return {};
    return {
      rivalProfile: records.map((record) =>
        Object.fromEntries(RIVAL_EXPORT_FIELDS.map((field) => [field, record[field] ?? null])),
      ),
    };
  },
};
