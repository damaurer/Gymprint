import type { LocalExportSection } from '../data/user-data-export';
import {
  PROGRAM_DAY_ENTITY,
  PROGRAM_ENTITY,
  SCHEDULE_OVERRIDE_ENTITY,
  toDay,
  toOverride,
} from './program';

/**
 * Abschnitt `program` der Datenauskunft ohne Verbindung (#106, ADR 0079): Programme, Tage und Änderungen nur einer
 * Woche aus der lokalen Kopie (auch nicht übertragene Verschiebungen); Versionen mit Grundlage, Einstellungen,
 * Protokoll, Varianten für heute und Programmvorschläge (#107) führt nur der Server und kommen aus dem letzten Abruf.
 */
export const programExportSection: LocalExportSection = {
  section: 'program',
  mirrored: ['version', 'settings', 'manualChange', 'todayWorkout', 'proposal', 'proposalChange'],
  async build(db): Promise<Record<string, unknown[]>> {
    const result: Record<string, unknown[]> = {};
    const programs = await db.records(PROGRAM_ENTITY).toArray();
    if (programs.length > 0)
      result['program'] = programs.map((p) => ({
        id: p.id,
        name: p['name'],
        status: p['status'],
        activeVersionId: p['activeVersionId'] ?? null,
        createdAt: p['createdAt'],
        endedAt: p['endedAt'] ?? null,
      }));
    const days = (await db.records(PROGRAM_DAY_ENTITY).toArray()).map(toDay);
    if (days.length > 0)
      result['day'] = days
        .sort((a, b) => a.versionId.localeCompare(b.versionId) || a.position - b.position)
        .map((d) => ({
          id: d.id,
          versionId: d.versionId,
          planId: d.planId,
          label: d.label,
          weekday: d.weekday,
          position: d.position,
        }));
    const overrides = (await db.records(SCHEDULE_OVERRIDE_ENTITY).toArray())
      .map(toOverride)
      .filter((o) => o !== null);
    if (overrides.length > 0)
      result['scheduleOverride'] = overrides
        .sort((a, b) => a.weekStart.localeCompare(b.weekStart) || a.id.localeCompare(b.id))
        .map((o) => ({
          id: o.id,
          programDayId: o.programDayId,
          weekStart: o.weekStart,
          kind: o.kind,
          newDate: o.newDate,
        }));
    return result;
  },
};
