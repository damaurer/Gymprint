import { IDBFactory, IDBKeyRange } from 'fake-indexeddb';

import { LocalDb } from './local-db';
import { LOCAL_MIGRATIONS, LOCAL_SCHEMA_VERSION, type LocalMigration } from './local-schema';

const deps = () => ({ indexedDB: new IDBFactory(), IDBKeyRange });

/** Schema bis einschließlich `version`. */
const upTo = (version: number) => LOCAL_MIGRATIONS.filter((m) => m.version <= version);

/**
 * Ein Test je Migration (Regel in local-schema.ts): Er legt Daten mit dem Stand davor an, öffnet mit der Migration
 * und prüft, dass nichts verloren geht. Fehlt hier eine Version, bricht der erste Test.
 */
const MIGRATION_TESTS: Record<
  number,
  (factory: { indexedDB: IDBFactory; IDBKeyRange: typeof IDBKeyRange }) => Promise<void>
> = {
  1: async (dependencies) => {
    const db = new LocalDb('gymprint-data-test', dependencies, upTo(1));
    await db.open();
    expect(db.tables.map((t) => t.name).sort()).toEqual([
      'meta',
      'outbox',
      'readCache',
      'syncState',
    ]);
    await db.outbox.add({
      idempotencyKey: 'k1',
      entity: 'example-note',
      id: 'n1',
      op: 'CREATE',
      clientTs: '2026-11-26T08:00:00Z',
      status: 'pending',
      attempts: 0,
    });
    await expect(
      db.outbox.add({
        idempotencyKey: 'k1',
        entity: 'example-note',
        id: 'n2',
        op: 'CREATE',
        clientTs: '2026-11-26T08:00:00Z',
        status: 'pending',
        attempts: 0,
      }),
    ).rejects.toThrow();
    expect(await db.outbox.where('[entity+id]').equals(['example-note', 'n1']).count()).toBe(1);
    db.close();
  },
  2: async (dependencies) => {
    const before = new LocalDb('gymprint-data-test', dependencies, upTo(1));
    await before.open();
    await before.meta.put({ key: 'schemaVersion', value: 1 });
    before.close();

    const db = new LocalDb('gymprint-data-test', dependencies, upTo(2));
    await db.open();
    expect(await db.meta.get('schemaVersion')).toEqual({ key: 'schemaVersion', value: 1 });
    await db.conflicts.put({
      id: 'k1',
      kind: 'conflict',
      entity: 'example-note',
      objectId: 'n1',
      op: 'UPDATE',
      at: '2026-11-26T08:00:00Z',
    });
    expect(
      await db.conflicts.where('[entity+objectId]').equals(['example-note', 'n1']).count(),
    ).toBe(1);
    db.close();
  },
  3: async (dependencies) => {
    const before = new LocalDb('gymprint-data-test', dependencies, upTo(2));
    await before.open();
    await before.outbox.add({
      idempotencyKey: 'k1',
      entity: 'settings',
      id: 'p1',
      op: 'CREATE',
      patch: { theme: 'dark' },
      clientTs: '2026-11-26T08:00:00Z',
      status: 'pending',
      attempts: 0,
    });
    before.close();

    const db = new LocalDb('gymprint-data-test', dependencies, upTo(3));
    await db.open();
    expect(await db.outbox.count()).toBe(1);
    await db.records('settings').put({ id: 'p1', theme: 'dark', fieldClock: {} });
    expect(await db.records('settings').get('p1')).toMatchObject({ theme: 'dark' });
    db.close();
  },
  4: async (dependencies) => {
    const before = new LocalDb('gymprint-data-test', dependencies, upTo(3));
    await before.open();
    await before.records('settings').put({ id: 'p1', theme: 'dark', fieldClock: {} });
    before.close();

    const db = new LocalDb('gymprint-data-test', dependencies, upTo(4));
    await db.open();
    expect(await db.records('settings').get('p1')).toMatchObject({ theme: 'dark' });
    const library = db.table('exerciseLibrary');
    await library.put({ id: 'e1', slug: 'ex-squat', nameDe: 'Kniebeuge' });
    await expect(library.put({ id: 'e2', slug: 'ex-squat', nameDe: 'Doppelt' })).rejects.toThrow();
    expect(await library.where('slug').equals('ex-squat').count()).toBe(1);
    db.close();
  },
  5: async (dependencies) => {
    const before = new LocalDb('gymprint-data-test', dependencies, upTo(4));
    await before.open();
    await before.table('exerciseLibrary').put({ id: 'e1', slug: 'ex-squat', nameDe: 'Kniebeuge' });
    before.close();

    const db = new LocalDb('gymprint-data-test', dependencies, upTo(5));
    await db.open();
    expect(await db.table('exerciseLibrary').count()).toBe(1);
    await db.records('exercise').put({ id: 'o1', nameDe: 'Eigene', fieldClock: {} });
    expect(await db.records('exercise').get('o1')).toMatchObject({ nameDe: 'Eigene' });
    db.close();
  },
  6: async (dependencies) => {
    const before = new LocalDb('gymprint-data-test', dependencies, upTo(5));
    await before.open();
    await before.records('exercise').put({ id: 'o1', nameDe: 'Eigene', fieldClock: {} });
    before.close();

    const db = new LocalDb('gymprint-data-test', dependencies, upTo(6));
    await db.open();
    expect(await db.records('exercise').count()).toBe(1);
    await db.records('plan').put({ id: 'p1', name: 'Push', exercises: [], fieldClock: {} });
    expect(await db.records('plan').get('p1')).toMatchObject({ name: 'Push' });
    db.close();
  },
  7: async (dependencies) => {
    const before = new LocalDb('gymprint-data-test', dependencies, upTo(6));
    await before.open();
    await before.records('plan').put({ id: 'p1', name: 'Push', exercises: [], fieldClock: {} });
    before.close();

    const db = new LocalDb('gymprint-data-test', dependencies, upTo(7));
    await db.open();
    expect(await db.records('plan').count()).toBe(1);
    await db.records('shared-plan').put({ id: 's1', planId: 'p1', revoked: false, fieldClock: {} });
    expect(await db.records('shared-plan').where('planId').equals('p1').count()).toBe(1);
    db.close();
  },
  8: async (dependencies) => {
    const before = new LocalDb('gymprint-data-test', dependencies, upTo(7));
    await before.open();
    await before.records('plan').put({ id: 'p1', name: 'Push', exercises: [], fieldClock: {} });
    before.close();

    const db = new LocalDb('gymprint-data-test', dependencies, upTo(8));
    await db.open();
    expect(await db.records('plan').count()).toBe(1);
    await db.records('active-workout').put({ id: 'w1', state: { exercises: [] }, fieldClock: {} });
    await db
      .records('workout-session')
      .put({ id: 's1', endedAt: '2026-11-20T10:00:00.000Z', fieldClock: {} });
    await db
      .records('workout-session')
      .put({ id: 's2', endedAt: '2026-11-25T10:00:00.000Z', fieldClock: {} });
    expect(await db.records('active-workout').get('w1')).toMatchObject({
      state: { exercises: [] },
    });
    const latest = await db.records('workout-session').orderBy('endedAt').reverse().first();
    expect(latest?.id).toBe('s2');
    db.close();
  },
  9: async (dependencies) => {
    const before = new LocalDb('gymprint-data-test', dependencies, upTo(8));
    await before.open();
    await before
      .records('active-workout')
      .put({ id: 'w1', state: { exercises: [] }, fieldClock: {} });
    before.close();

    const db = new LocalDb('gymprint-data-test', dependencies, upTo(9));
    await db.open();
    expect(await db.records('active-workout').count()).toBe(1);
    await db.records('exercise-setting').put({ id: 'a', exerciseId: 'e1', fieldClock: {} });
    await db
      .records('equipment-setting')
      .put({ id: 'b', exerciseId: 'e1', entries: [{ name: 'Sitz', value: '5' }], fieldClock: {} });
    expect(await db.records('exercise-setting').where('exerciseId').equals('e1').count()).toBe(1);
    expect(await db.records('equipment-setting').where('exerciseId').equals('e1').count()).toBe(1);
    db.close();
  },
  10: async (dependencies) => {
    const before = new LocalDb('gymprint-data-test', dependencies, upTo(9));
    await before.open();
    await before.records('exercise-setting').put({ id: 'a', exerciseId: 'e1', fieldClock: {} });
    before.close();

    const db = new LocalDb('gymprint-data-test', dependencies, upTo(10));
    await db.open();
    expect(await db.records('exercise-setting').count()).toBe(1);
    await db
      .records('weekly-stat')
      .put({ id: 'w1', weekStart: '2026-11-16', sessionCount: 2, fieldClock: {} });
    await db
      .records('weekly-stat')
      .put({ id: 'w2', weekStart: '2026-11-23', sessionCount: 1, fieldClock: {} });
    const recent = await db
      .records('weekly-stat')
      .where('weekStart')
      .aboveOrEqual('2026-11-20')
      .toArray();
    expect(recent.map((week) => week.id)).toEqual(['w2']);
    db.close();
  },
  11: async (dependencies) => {
    const before = new LocalDb('gymprint-data-test', dependencies, upTo(10));
    await before.open();
    await before.records('weekly-stat').put({ id: 'w1', weekStart: '2026-11-16', fieldClock: {} });
    before.close();

    const db = new LocalDb('gymprint-data-test', dependencies, upTo(11));
    await db.open();
    expect(await db.records('weekly-stat').count()).toBe(1);
    await db.records('gym').bulkPut([
      { id: 'g1', name: 'Studio Mitte', providerId: 'p1', fieldClock: {} },
      { id: 'g2', name: 'Kraftraum Nord', providerId: null, fieldClock: {} },
    ]);
    await db.records('gym-preference').put({ id: 'me', favorites: ['g2'], fieldClock: {} });
    expect(await db.records('gym').where('providerId').equals('p1').count()).toBe(1);
    expect(await db.records('gym-preference').count()).toBe(1);
    db.close();
  },
  12: async (dependencies) => {
    const before = new LocalDb('gymprint-data-test', dependencies, upTo(11));
    await before.open();
    await before.records('gym').put({ id: 'g1', name: 'Studio Mitte', fieldClock: {} });
    before.close();

    const db = new LocalDb('gymprint-data-test', dependencies, upTo(12));
    await db.open();
    expect(await db.records('gym').count()).toBe(1);
    await db.records('gym-equipment').bulkPut([
      { id: 'e1', gymId: 'g1', modelId: 'm1', fieldClock: {} },
      { id: 'e2', gymId: 'g2', modelId: 'm1', fieldClock: {} },
    ]);
    await db.records('equipment-model').put({ id: 'm1', name: 'Kabelzug', fieldClock: {} });
    expect(await db.records('gym-equipment').where('gymId').equals('g1').count()).toBe(1);
    expect(await db.records('gym-equipment').where('modelId').equals('m1').count()).toBe(2);
    expect(await db.records('equipment-model').count()).toBe(1);
    db.close();
  },
  13: async (dependencies) => {
    const before = new LocalDb('gymprint-data-test', dependencies, upTo(12));
    await before.open();
    await before
      .records('gym-equipment')
      .put({ id: 'e1', gymId: 'g1', modelId: 'm1', fieldClock: {} });
    before.close();

    const db = new LocalDb('gymprint-data-test', dependencies, upTo(13));
    await db.open();
    expect(await db.records('gym-equipment').count()).toBe(1);
    await db.records('gym-exercise-override').bulkPut([
      { id: 'o1', gymId: 'g1', exerciseId: 'x1', kind: 'excluded', fieldClock: {} },
      { id: 'o2', gymId: 'g2', exerciseId: 'x1', kind: 'added', fieldClock: {} },
    ]);
    expect(await db.records('gym-exercise-override').where('gymId').equals('g1').count()).toBe(1);
    db.close();
  },
  14: async (dependencies) => {
    const before = new LocalDb('gymprint-data-test', dependencies, upTo(13));
    await before.open();
    await before
      .records('gym-exercise-override')
      .put({ id: 'o1', gymId: 'g1', exerciseId: 'x1', kind: 'excluded', fieldClock: {} });
    before.close();

    const db = new LocalDb('gymprint-data-test', dependencies, upTo(14));
    await db.open();
    expect(await db.records('gym-exercise-override').count()).toBe(1);
    await db.records('gym-change').bulkPut([
      { id: 'c1', gymId: 'g1', kind: 'equipment-changed', fieldClock: {} },
      { id: 'c2', gymId: 'g2', kind: 'gym-changed', fieldClock: {} },
    ]);
    expect(await db.records('gym-change').where('gymId').equals('g1').count()).toBe(1);
    db.close();
  },
  15: async (dependencies) => {
    const before = new LocalDb('gymprint-data-test', dependencies, upTo(14));
    await before.open();
    await before
      .records('gym-change')
      .put({ id: 'c1', gymId: 'g1', kind: 'gym-changed', fieldClock: {} });
    before.close();

    const db = new LocalDb('gymprint-data-test', dependencies, upTo(15));
    await db.open();
    expect(await db.records('gym-change').count()).toBe(1);
    await db.records('gym-share').bulkPut([
      { id: 's1', gymId: 'g1', permission: 'view', revoked: false, fieldClock: {} },
      { id: 's2', gymId: 'g2', permission: 'edit', revoked: false, fieldClock: {} },
    ]);
    await db
      .records('gym-member')
      .put({ id: 'm1', gymId: 'g3', permission: 'view', fieldClock: {} });
    expect(await db.records('gym-share').where('gymId').equals('g1').count()).toBe(1);
    expect(await db.records('gym-member').where('gymId').equals('g3').count()).toBe(1);
    db.close();
  },
  16: async (dependencies) => {
    const before = new LocalDb('gymprint-data-test', dependencies, upTo(15));
    await before.open();
    await before.records('gym-member').put({ id: 'm1', gymId: 'g1', fieldClock: {} });
    before.close();

    const db = new LocalDb('gymprint-data-test', dependencies, upTo(16));
    await db.open();
    expect(await db.records('gym-member').count()).toBe(1);
    await db
      .records('nutrition-day')
      .put({ id: 'd1', date: '2026-11-27', waterMl: 250, fieldClock: {} });
    await db.records('food-entry').bulkPut([
      { id: 'e1', date: '2026-11-27', name: 'Quark', fieldClock: {} },
      { id: 'e2', date: '2026-11-26', name: 'Reis', fieldClock: {} },
    ]);
    await db.records('nutrition-goals').put({ id: 'p1', kcal: 2500, fieldClock: {} });
    expect(await db.records('food-entry').where('date').equals('2026-11-27').count()).toBe(1);
    expect(await db.records('nutrition-day').where('date').equals('2026-11-27').count()).toBe(1);
    expect(await db.records('nutrition-goals').count()).toBe(1);
    db.close();
  },
  17: async (dependencies) => {
    const before = new LocalDb('gymprint-data-test', dependencies, upTo(16));
    await before.open();
    await before.records('food-entry').put({ id: 'e1', date: '2026-11-27', fieldClock: {} });
    before.close();

    const db = new LocalDb('gymprint-data-test', dependencies, upTo(17));
    await db.open();
    expect(await db.records('food-entry').count()).toBe(1);
    await db
      .records('conversation')
      .put({ id: 'c1', title: null, lastActivityAt: '2026-11-27T20:00:00Z', fieldClock: {} });
    await db.records('chat-message').bulkPut([
      { id: 'm1', conversationId: 'c1', sentAt: '2026-11-27T20:00:00Z', fieldClock: {} },
      { id: 'm2', conversationId: 'c1', sentAt: '2026-11-27T20:00:01Z', fieldClock: {} },
      { id: 'm3', conversationId: 'c2', sentAt: '2026-11-27T19:00:00Z', fieldClock: {} },
    ]);
    const inOrder = await db
      .records('chat-message')
      .where('[conversationId+sentAt]')
      .between(['c1', ''], ['c1', '\uffff'])
      .toArray();
    expect(inOrder.map((message) => message.id)).toEqual(['m1', 'm2']);
    expect(await db.records('conversation').orderBy('lastActivityAt').count()).toBe(1);
    db.close();
  },
  18: async (dependencies) => {
    const before = new LocalDb('gymprint-data-test', dependencies, upTo(17));
    await before.open();
    await before
      .records('chat-message')
      .put({ id: 'm1', conversationId: 'c1', sentAt: '2026-11-27T20:00:00Z', fieldClock: {} });
    before.close();

    const db = new LocalDb('gymprint-data-test', dependencies, upTo(18));
    await db.open();
    expect(await db.records('chat-message').count()).toBe(1);
    await db.records('exercise-proposal').bulkPut([
      { id: 'p1', messageId: 'm1', status: 'open', fieldClock: {} },
      { id: 'p2', messageId: 'm2', status: 'accepted', fieldClock: {} },
    ]);
    const ofMessage = await db
      .records('exercise-proposal')
      .where('messageId')
      .equals('m1')
      .toArray();
    expect(ofMessage.map((proposal) => proposal.id)).toEqual(['p1']);
    db.close();
  },
  19: async (dependencies) => {
    const before = new LocalDb('gymprint-data-test', dependencies, upTo(18));
    await before.open();
    await before.records('exercise-proposal').put({ id: 'p1', messageId: 'm1', fieldClock: {} });
    before.close();

    const db = new LocalDb('gymprint-data-test', dependencies, upTo(19));
    await db.open();
    expect(await db.records('exercise-proposal').count()).toBe(1);
    await db.records('fitness-profile').put({ id: 'o1', mainGoal: 'strength', fieldClock: {} });
    await db.records('body-measurement').bulkPut([
      { id: 'b2', date: '2026-11-21', weightKg: 80, fieldClock: {} },
      { id: 'b1', date: '2026-11-20', weightKg: 81, fieldClock: {} },
    ]);
    await db
      .records('exercise-preference')
      .put({ id: 'x1', exerciseId: 'e1', kind: 'favorite', fieldClock: {} });
    await db.records('setting-provenance').put({ id: 's1', section: 'goal', fieldClock: {} });
    for (const table of ['limitation', 'training-note', 'health-data-consent']) {
      expect(await db.records(table).count()).toBe(0);
    }
    const history = await db.records('body-measurement').orderBy('date').toArray();
    expect(history.map((entry) => entry.id)).toEqual(['b1', 'b2']);
    expect(await db.records('exercise-preference').where('exerciseId').equals('e1').count()).toBe(
      1,
    );
    expect(await db.records('setting-provenance').where('section').equals('goal').count()).toBe(1);
    db.close();
  },
  20: async (dependencies) => {
    const before = new LocalDb('gymprint-data-test', dependencies, upTo(19));
    await before.open();
    await before.records('fitness-profile').put({ id: 'o1', mainGoal: 'strength', fieldClock: {} });
    before.close();

    const db = new LocalDb('gymprint-data-test', dependencies, upTo(20));
    await db.open();
    expect(await db.records('fitness-profile').count()).toBe(1);
    await db.records('program-day').bulkPut([
      { id: 'd1', versionId: 'v1', position: 0, fieldClock: {} },
      { id: 'd2', versionId: 'v2', position: 0, fieldClock: {} },
    ]);
    await db.records('schedule-override').bulkPut([
      { id: 'o1', weekStart: '2026-11-23', fieldClock: {} },
      { id: 'o2', weekStart: '2026-11-16', fieldClock: {} },
    ]);
    await db.records('today-workout').put({ id: 't1', date: '2026-11-24', fieldClock: {} });
    for (const table of ['training-program', 'program-version', 'program-settings']) {
      expect(await db.records(table).count()).toBe(0);
    }
    expect(await db.records('program-day').where('versionId').equals('v1').count()).toBe(1);
    expect(
      await db.records('schedule-override').where('weekStart').equals('2026-11-23').count(),
    ).toBe(1);
    expect(await db.records('today-workout').where('date').equals('2026-11-24').count()).toBe(1);
    db.close();
  },
  21: async (dependencies) => {
    const before = new LocalDb('gymprint-data-test', dependencies, upTo(20));
    await before.open();
    await before.records('program-settings').put({ id: 'o1', autoUpdate: true, fieldClock: {} });
    before.close();

    const db = new LocalDb('gymprint-data-test', dependencies, upTo(21));
    await db.open();
    expect(await db.records('program-settings').count()).toBe(1);
    await db.records('plan-proposal').bulkPut([
      { id: 'p1', status: 'generating', fieldClock: {} },
      { id: 'p2', status: 'superseded', fieldClock: {} },
    ]);
    await db.records('proposal-change').bulkPut([
      { id: 'c1', proposalId: 'p1', position: 0, fieldClock: {} },
      { id: 'c2', proposalId: 'p2', position: 0, fieldClock: {} },
    ]);
    expect(await db.records('plan-proposal').where('status').equals('generating').count()).toBe(1);
    expect(await db.records('proposal-change').where('proposalId').equals('p1').count()).toBe(1);
    db.close();
  },
  22: async (dependencies) => {
    const before = new LocalDb('gymprint-data-test', dependencies, upTo(21));
    await before.open();
    await before.records('plan-proposal').put({ id: 'p1', status: 'open', fieldClock: {} });
    before.close();

    const db = new LocalDb('gymprint-data-test', dependencies, upTo(22));
    await db.open();
    expect(await db.records('plan-proposal').count()).toBe(1);
    await db.records('rival-profile').put({ id: 'o1', active: true, fieldClock: {} });
    expect(await db.records('rival-profile').get('o1')).toMatchObject({ active: true });
    db.close();
  },
  23: async (dependencies) => {
    const before = new LocalDb('gymprint-data-test', dependencies, upTo(22));
    await before.open();
    await before.records('rival-profile').put({ id: 'o1', active: true, fieldClock: {} });
    before.close();

    const db = new LocalDb('gymprint-data-test', dependencies, upTo(23));
    await db.open();
    expect(await db.records('rival-profile').count()).toBe(1);
    await db.records('rival-reaction').put({ id: 'e1', templateId: 't1', fieldClock: {} });
    expect(await db.records('rival-reaction').get('e1')).toMatchObject({ templateId: 't1' });
    db.close();
  },
  24: async (dependencies) => {
    const before = new LocalDb('gymprint-data-test', dependencies, upTo(23));
    await before.open();
    await before.records('rival-reaction').put({ id: 'e1', templateId: 't1', fieldClock: {} });
    before.close();

    const db = new LocalDb('gymprint-data-test', dependencies, upTo(24));
    await db.open();
    expect(await db.records('rival-reaction').count()).toBe(1);
    await db.records('rival-mute').put({ id: 'p1', muted: true, fieldClock: {} });
    expect(await db.records('rival-mute').get('p1')).toMatchObject({ muted: true });
    db.close();
  },
};

describe('local schema', () => {
  it('has one test per migration and strictly increasing versions', () => {
    const versions = LOCAL_MIGRATIONS.map((m) => m.version);
    expect(versions).toEqual([...versions].sort((a, b) => a - b));
    expect(new Set(versions).size).toBe(versions.length);
    expect(Object.keys(MIGRATION_TESTS).map(Number)).toEqual(versions);
    expect(LOCAL_SCHEMA_VERSION).toBe(versions.at(-1));
  });

  for (const migration of LOCAL_MIGRATIONS) {
    it(`migration ${migration.version}: ${migration.description}`, async () => {
      await MIGRATION_TESTS[migration.version](deps());
    });
  }

  it('runs pending migrations on open before any access and keeps all data', async () => {
    const dependencies = deps();
    const v1: LocalMigration[] = [
      ...LOCAL_MIGRATIONS,
      { version: 100, description: 'Notizen', stores: { 'example-note': 'id' } },
    ];
    const before = new LocalDb('gymprint-data-test', dependencies, v1);
    await before.open();
    await before.records('example-note').bulkPut([
      { id: 'n1', text: 'Kniebeuge', fieldClock: {} },
      { id: 'n2', text: 'Kreuzheben', fieldClock: {} },
    ]);
    await before.outbox.add({
      idempotencyKey: 'k1',
      entity: 'example-note',
      id: 'n1',
      op: 'UPDATE',
      patch: { text: 'Kniebeuge' },
      clientTs: '2026-11-26T08:00:00Z',
      status: 'pending',
      attempts: 0,
    });
    before.close();

    // Neue App-Version: Feld umbenannt, neuer Index; der Umbau läuft beim Öffnen, bevor die Abfrage durchkommt.
    const v2: LocalMigration[] = [
      ...v1,
      {
        version: 101,
        description: 'text heißt title',
        stores: { 'example-note': 'id, title' },
        upgrade: (tx) =>
          tx
            .table('example-note')
            .toCollection()
            .modify((note: Record<string, unknown>) => {
              note['title'] = note['text'];
              delete note['text'];
            }),
      },
    ];
    const after = new LocalDb('gymprint-data-test', dependencies, v2);
    await after.open();

    expect(after.verno).toBe(101);
    expect(await after.records('example-note').where('title').equals('Kreuzheben').count()).toBe(1);
    expect(await after.records('example-note').get('n1')).toEqual({
      id: 'n1',
      title: 'Kniebeuge',
      fieldClock: {},
    });
    expect(await after.outbox.count()).toBe(1);
    after.close();
  });
});
