import type { LocalExportSection } from '../data/user-data-export';
import { SETTINGS_ENTITY } from './settings.service';

/** Felder in der Reihenfolge von `UserSettingsDataContributor.SettingsRecord`. */
export const SETTINGS_EXPORT_FIELDS = [
  'weightUnit',
  'theme',
  'language',
  'reduceMotion',
  'weekStart',
  'aiEnabled',
  'logEffort',
  'logNote',
  'undoSeconds',
  'reminderEnabled',
  'reminderTime',
  'reminderDays',
  'notifyPlanProposal',
  'notifyProposalExpiring',
  'notifyCoachAnswer',
  'singleKeyShortcuts',
] as const;

/** Einstellungen im Export ohne Server (#52): wie auf dem Server ohne ID, Version und Feld-Uhren; leer = `null`. */
export const settingsExportSection: LocalExportSection = {
  section: 'settings',
  async build(db): Promise<Record<string, unknown[]>> {
    const records = await db.records(SETTINGS_ENTITY).toArray();
    if (records.length === 0) return {};
    return {
      settings: records.map((record) =>
        Object.fromEntries(SETTINGS_EXPORT_FIELDS.map((field) => [field, record[field] ?? null])),
      ),
    };
  },
};
