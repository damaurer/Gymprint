import { IDBFactory, IDBKeyRange } from 'fake-indexeddb';

import { LocalDb } from '../offline/local-db';
import { LOCAL_MIGRATIONS } from '../offline/local-schema';
import { CHAT_MESSAGE_ENTITY, CONVERSATION_ENTITY } from './coach';
import { coachExportSection } from './coach-export';

describe('coachExportSection', () => {
  let db: LocalDb;

  beforeEach(async () => {
    db = new LocalDb(
      'gymprint-data-coach',
      { indexedDB: new IDBFactory(), IDBKeyRange },
      LOCAL_MIGRATIONS,
    );
    await db.open();
  });

  afterEach(() => db.close());

  it('is empty without conversations', async () => {
    expect(await coachExportSection.build(db)).toEqual({});
  });

  it('exports conversations and messages in the order of the server, without the run', async () => {
    await db.records(CONVERSATION_ENTITY).bulkPut([
      { id: 'c1', title: null, lastActivityAt: '2026-11-26T10:00:00Z', fieldClock: {} },
      { id: 'c2', title: 'Knie', lastActivityAt: '2026-11-27T10:00:00Z', fieldClock: {} },
    ]);
    await db.records(CHAT_MESSAGE_ENTITY).bulkPut([
      {
        id: 'm2',
        conversationId: 'c2',
        role: 'assistant',
        content: 'Gern.',
        sentAt: '2026-11-27T10:00:00.001Z',
        status: 'done',
        errorKey: null,
        runId: 'r1',
        fieldClock: {},
      },
      {
        id: 'm1',
        conversationId: 'c2',
        role: 'user',
        content: 'Hilfe?',
        sentAt: '2026-11-27T10:00:00Z',
        status: 'done',
        errorKey: null,
        runId: null,
        fieldClock: {},
      },
    ]);

    const section = await coachExportSection.build(db);

    expect(section['conversation']).toEqual([
      { id: 'c2', title: 'Knie', lastActivityAt: '2026-11-27T10:00:00Z' },
      { id: 'c1', title: null, lastActivityAt: '2026-11-26T10:00:00Z' },
    ]);
    expect(section['message']).toEqual([
      {
        id: 'm1',
        conversationId: 'c2',
        role: 'user',
        content: 'Hilfe?',
        sentAt: '2026-11-27T10:00:00Z',
        status: 'done',
        errorKey: null,
      },
      {
        id: 'm2',
        conversationId: 'c2',
        role: 'assistant',
        content: 'Gern.',
        sentAt: '2026-11-27T10:00:00.001Z',
        status: 'done',
        errorKey: null,
      },
    ]);
    expect(coachExportSection.mirrored).toEqual(['toolInvocation', 'run', 'usage']);
  });
});
