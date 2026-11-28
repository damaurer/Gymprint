import type { Transaction } from 'dexie';

/**
 * Eine Version des lokalen Schemas (#49, ADR 0024). Dexie führt beim Öffnen alle noch nicht gelaufenen
 * Versionen der Reihe nach aus, bevor irgendein Zugriff durchkommt.
 *
 * Regeln:
 * - Bestehende Einträge nie ändern; jede Änderung ist eine neue Version mit höherer Nummer.
 * - `stores` nennt nur die Tabellen, die sich ändern (neu, andere Indizes, `null` = löschen).
 * - Datenumbau gehört in `upgrade`; er läuft in derselben Transaktion wie der Schemawechsel.
 * - Jede Version bekommt einen Test in `local-schema.spec.ts` (`MIGRATION_TESTS`).
 */
export interface LocalMigration {
  readonly version: number;
  readonly description: string;
  readonly stores: Readonly<Record<string, string | null>>;
  readonly upgrade?: (tx: Transaction) => PromiseLike<unknown> | void;
}

/**
 * Fachtabellen heißen wie die Entität im Sync-Protokoll (`SyncHandler.entity()`, z. B. `exercise`) und haben
 * den Primärschlüssel `id`. Module ergänzen sie hier als neue Version.
 */
export const LOCAL_MIGRATIONS: readonly LocalMigration[] = [
  {
    version: 1,
    description: 'Warteschlange, Sync-Stand, Lese-Cache und Metadaten',
    stores: {
      // ++seq: Reihenfolge der Operationen; &idempotencyKey: dieselbe Operation nie zweimal
      outbox: '++seq, &idempotencyKey, status, [entity+id]',
      syncState: 'key',
      readCache: 'key, expiresAt',
      meta: 'key',
    },
  },
  {
    version: 2,
    description: 'Konfliktspeicher für Antworten des Servers',
    stores: {
      conflicts: 'id, [entity+objectId], kind',
    },
  },
  {
    version: 3,
    description: 'Einstellungen der Person (#51)',
    stores: {
      // Genau ein Eintrag; die ID ist die Profil-ID
      settings: 'id',
    },
  },
  {
    version: 4,
    description: 'Gespiegelte Übungsbibliothek (#55)',
    stores: {
      // Lesespiegel des Gesamtabzugs, ersetzt bei neuer Version; Stand in meta (Schlüssel exerciseLibrary)
      exerciseLibrary: 'id, &slug',
    },
  },
  {
    version: 5,
    description: 'Eigene Übungen (#56)',
    stores: {
      // Synchronisierte eigene Übungen der Person, auch vorgeschlagene; Name wie ExerciseSyncHandler.ENTITY
      exercise: 'id',
    },
  },
  {
    version: 6,
    description: 'Trainingspläne (#58)',
    stores: {
      // Ganze Pläne mit Übungen und Sätzen; Name wie PlanSyncHandler.ENTITY
      plan: 'id',
    },
  },
  {
    version: 7,
    description: 'Links auf geteilte Pläne (#62)',
    stores: {
      // Eigene Links; Name wie SharedPlanSyncHandler.ENTITY, Index für die Links eines Plans im Planmenü
      'shared-plan': 'id, planId',
    },
  },
  {
    version: 8,
    description: 'Aktives Training und Einheiten (#65)',
    stores: {
      // Namen wie ActiveWorkoutSyncHandler.ENTITY und WorkoutSessionSyncHandler.ENTITY; Einheiten nach Ende für die
      // Vorbelegung aus der Historie
      'active-workout': 'id',
      'workout-session': 'id, endedAt',
    },
  },
  {
    version: 9,
    description: 'Übungs- und Geräteeinstellungen (#71)',
    stores: {
      // Namen wie ExerciseSettingSyncHandler.ENTITY und EquipmentSettingSyncHandler.ENTITY; IDs aus Person und Übung
      // abgeleitet, Index für die Einstellungen einer Übung
      'exercise-setting': 'id, exerciseId',
      'equipment-setting': 'id, exerciseId',
    },
  },
  {
    version: 10,
    description: 'Gespiegelte Wochenwerte der Statistik (#77)',
    stores: {
      // Name wie WeeklyStatSyncHandler.ENTITY; nur vom Server geschrieben, Index für Zeiträume nach Wochenbeginn
      'weekly-stat': 'id, weekStart',
    },
  },
  {
    version: 11,
    description: 'Gespiegelte Gyms und Gym-Vorlieben (#82)',
    stores: {
      // Namen wie GymSyncHandler (gemeinsame Daten im Spiegelungsumfang, dazu offline angelegte) und
      // GymPreferenceSyncHandler (genau ein Eintrag, ID = Profil-ID); Index für die Standorte eines Anbieters
      gym: 'id, providerId',
      'gym-preference': 'id',
    },
  },
  {
    version: 12,
    description: 'Gym-Geräte und Gerätedatensätze (#84)',
    stores: {
      // Namen wie GymEquipmentSyncHandler (gemeinsame Daten im Bereich des Gyms, mit den Angaben des Datensatzes) und
      // EquipmentModelSyncHandler (nur auf diesem Gerät erfasste oder ergänzte Datensätze, Stand der Antwort);
      // Indizes für den Bestand eines Gyms und die Geräte eines Datensatzes
      'gym-equipment': 'id, gymId, modelId',
      'equipment-model': 'id',
    },
  },
  {
    version: 13,
    description: 'Anpassungen der Übungszuordnung je Gym (#85)',
    stores: {
      // Name wie GymExerciseOverrideSyncHandler (gemeinsame Daten im Bereich des Gyms, ID aus Gym, Übung und Gerät);
      // Index für die Anpassungen eines Gyms
      'gym-exercise-override': 'id, gymId',
    },
  },
  {
    version: 14,
    description: 'Änderungsverlauf der Gyms (#88)',
    stores: {
      // Name wie GymChangeSyncHandler (gemeinsame Daten im Bereich des Gyms, nur vom Server geschrieben; Rückgängig als
      // Gemeinschaftsoperation); Index für den Verlauf eines Gyms
      'gym-change': 'id, gymId',
    },
  },
  {
    version: 15,
    description: 'Homegyms teilen und mitnutzen (#89)',
    stores: {
      // Namen wie GymShareSyncHandler (eigene Teilen-Links, Token nur auf dem erzeugenden Gerät) und
      // GymMemberSyncHandler (eigene Mitnutzungen fremder Homegyms); Index für die Links bzw. die Mitnutzung eines Gyms
      'gym-share': 'id, gymId',
      'gym-member': 'id, gymId',
    },
  },
  {
    version: 16,
    description: 'Ernährung (#93)',
    stores: {
      // Namen wie NutritionDaySyncHandler (ID aus Person und Datum, Wasser als Zähler), FoodEntrySyncHandler und
      // NutritionGoalsSyncHandler (genau ein Eintrag, ID = Profil-ID); Index für Tag und Einträge eines Datums
      'nutrition-day': 'id, date',
      'food-entry': 'id, date',
      'nutrition-goals': 'id',
    },
  },
  {
    version: 17,
    description: 'Konversationen mit dem KI-Trainer (#98)',
    stores: {
      // Namen wie ConversationSyncHandler und ChatMessageSyncHandler (nur vom Server geschrieben); Indizes für die
      // Liste nach letzter Aktivität und die Nachrichten einer Konversation in Reihenfolge
      conversation: 'id, lastActivityAt',
      'chat-message': 'id, [conversationId+sentAt]',
    },
  },
  {
    version: 18,
    description: 'Übungsvorschläge des KI-Trainers aus der Websuche (#102)',
    stores: {
      // Name wie ExerciseProposalSyncHandler (nur vom Server geschrieben); Index für die Karten unter einer Antwort
      'exercise-proposal': 'id, messageId',
    },
  },
  {
    version: 19,
    description: 'Fitnessprofil (#105)',
    stores: {
      // Namen wie die SyncHandler im Modul profile: Profil und Einschränkungen genau ein Eintrag (ID = Profil-ID),
      // Körperdaten je Tag (ID aus Person und Datum), Vorlieben je Übung, Notizen, Einwilligung und Herkunft
      // (Herkunft schreibt nur der Server); Indizes für den Verlauf nach Datum, die Vorliebe einer Übung und die
      // Herkunft eines Abschnitts
      'fitness-profile': 'id',
      'body-measurement': 'id, date',
      limitation: 'id',
      'exercise-preference': 'id, exerciseId',
      'training-note': 'id',
      'health-data-consent': 'id',
      'setting-provenance': 'id, section',
    },
  },
  {
    version: 20,
    description: 'Trainingsprogramm und Wochenplan (#106)',
    stores: {
      // Namen wie die SyncHandler im Modul program: Programm, Versionen und Varianten für heute schreibt nur der
      // Server; Tage (Index für die Tage einer Version), Änderungen nur einer Woche (Index für die Woche) und die
      // Einstellungen (ID = Profil-ID) schreibt auch das Gerät
      'training-program': 'id',
      'program-version': 'id',
      'program-day': 'id, versionId',
      'schedule-override': 'id, weekStart',
      'program-settings': 'id',
      'today-workout': 'id, date',
    },
  },
  {
    version: 21,
    description: 'Programmvorschläge (#107)',
    stores: {
      // Namen wie die SyncHandler im Modul program, beide schreibt nur der Server: Vorschläge mit Status (Index für
      // den laufenden bzw. offenen) und ihre Änderungen (Index für die Änderungen eines Vorschlags)
      'plan-proposal': 'id, status',
      'proposal-change': 'id, proposalId',
    },
  },
  {
    version: 22,
    description: 'Kontrahenten-Modus (#115)',
    stores: {
      // Name wie RivalProfileSyncHandler.ENTITY; genau ein Eintrag, die ID ist die Profil-ID
      'rival-profile': 'id',
    },
  },
  {
    version: 23,
    description: 'Reaktionen im Kontrahenten-Modus (#119)',
    stores: {
      // Name wie RivalReactionService.ENTITY; ID ist die der Mitteilung (höchstens eine eigene Reaktion je Mitteilung).
      // Der Service Worker schreibt hierher, wenn eine Reaktion aus der Benachrichtigung gewählt wird
      'rival-reaction': 'id',
    },
  },
  {
    version: 24,
    description: 'Stummschaltung je Kontrahent (#120)',
    stores: {
      // Name wie RivalContactService.MUTE_ENTITY; ID ist die andere Person, einziges Feld muted
      'rival-mute': 'id',
    },
  },
];

/** Aktuelle Schemaversion; steht zusätzlich in `meta` für Diagnose und Export. */
export const LOCAL_SCHEMA_VERSION = Math.max(...LOCAL_MIGRATIONS.map((m) => m.version));
