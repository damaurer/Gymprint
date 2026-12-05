import type { LocalExportSection } from '../data/user-data-export';
import {
  BODY_MEASUREMENT_ENTITY,
  EXERCISE_PREFERENCE_ENTITY,
  FITNESS_PROFILE_ENTITY,
  HEALTH_CONSENT_ENTITY,
  LIMITATION_ENTITY,
  PROVENANCE_ENTITY,
  TRAINING_NOTE_ENTITY,
  toProfile,
  wireFields,
} from './profile';

/**
 * Abschnitt `fitnessProfile` der Datenauskunft ohne Server (#105), wie `ProfileDataContributor`: Profil, Körperdaten
 * nach Datum, Einschränkungen, Vorlieben, Notizen, Einwilligungen nach Erteilung und Herkunft nach Abschnitt.
 */
export const fitnessProfileExportSection: LocalExportSection = {
  section: 'fitnessProfile',
  async build(db): Promise<Record<string, unknown[]>> {
    const result: Record<string, unknown[]> = {};
    const profile = await db.records(FITNESS_PROFILE_ENTITY).toCollection().first();
    if (profile) result['profile'] = [wireFields(toProfile(profile))];
    const measurements = await db.records(BODY_MEASUREMENT_ENTITY).orderBy('date').toArray();
    if (measurements.length > 0)
      result['bodyMeasurement'] = measurements.map((m) => ({
        date: m['date'],
        weightKg: m['weightKg'] ?? null,
        bodyFatPct: m['bodyFatPct'] ?? null,
      }));
    const limitation = await db.records(LIMITATION_ENTITY).toCollection().first();
    if (limitation)
      result['limitation'] = [
        {
          bodyAreas: limitation['bodyAreas'] ?? [],
          avoidedMovements: limitation['avoidedMovements'] ?? [],
          note: limitation['note'] ?? null,
          activeSince: limitation['activeSince'] ?? null,
        },
      ];
    const preferences = await db.records(EXERCISE_PREFERENCE_ENTITY).toArray();
    if (preferences.length > 0)
      result['exercisePreference'] = preferences.map((p) => ({
        exerciseId: p['exerciseId'],
        kind: p['kind'],
      }));
    const notes = await db.records(TRAINING_NOTE_ENTITY).toArray();
    if (notes.length > 0)
      result['trainingNote'] = notes
        .sort((a, b) => String(a['createdAt'] ?? '').localeCompare(String(b['createdAt'] ?? '')))
        .map((n) => ({
          id: n.id,
          text: n['text'],
          origin: n['origin'] ?? 'manual',
          active: n['active'] !== false,
        }));
    const consents = await db.records(HEALTH_CONSENT_ENTITY).toArray();
    if (consents.length > 0)
      result['healthConsent'] = consents
        .sort((a, b) => String(a['grantedAt']).localeCompare(String(b['grantedAt'])))
        .map((c) => ({
          consentVersion: c['consentVersion'],
          grantedAt: c['grantedAt'],
          revokedAt: c['revokedAt'] ?? null,
        }));
    const provenance = await db.records(PROVENANCE_ENTITY).toArray();
    if (provenance.length > 0)
      result['provenance'] = provenance
        .sort((a, b) => String(a['section']).localeCompare(String(b['section'])))
        .map((p) => ({
          section: p['section'],
          origin: p['origin'],
          recordedAt: p['recordedAt'],
          quote: p['quote'] ?? null,
        }));
    return result;
  },
};
