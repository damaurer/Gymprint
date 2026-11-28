import { IDBFactory, IDBKeyRange } from 'fake-indexeddb';

import { LocalDb } from '../offline/local-db';
import { LOCAL_MIGRATIONS } from '../offline/local-schema';
import { CHAT_MESSAGE_ENTITY, CONVERSATION_ENTITY } from './coach';
import { coachExportSection } from './coach-export';
import { EXERCISE_PROPOSAL_ENTITY } from './exercise-proposal';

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

  it('exports the exercise proposals of the coach with their state (#102)', async () => {
    await db.records(EXERCISE_PROPOSAL_ENTITY).bulkPut([
      {
        id: 'p2',
        version: 1,
        messageId: 'm2',
        status: 'open',
        createdAt: '2026-11-27T10:00:00Z',
        expiresAt: '2000-01-01T00:00:00Z',
        decidedAt: null,
        exerciseId: null,
        exercise: { nameDe: 'Jefferson Curl' },
        sourceLinks: ['https://a.example.de/x'],
        fieldClock: {},
      },
      {
        id: 'p1',
        version: 2,
        messageId: 'm1',
        status: 'accepted',
        createdAt: '2026-11-26T10:00:00Z',
        expiresAt: '2026-12-03T10:00:00Z',
        decidedAt: '2026-11-26T11:00:00Z',
        exerciseId: 'x1',
        exercise: { nameDe: 'Zercher Walk' },
        sourceLinks: [],
        fieldClock: {},
      },
    ]);

    const section = await coachExportSection.build(db);

    expect(section['exerciseProposal']).toEqual([
      {
        id: 'p1',
        messageId: 'm1',
        status: 'accepted',
        exercise: { nameDe: 'Zercher Walk' },
        sourceLinks: [],
        createdAt: '2026-11-26T10:00:00Z',
        expiresAt: '2026-12-03T10:00:00Z',
        decidedAt: '2026-11-26T11:00:00Z',
        exerciseId: 'x1',
      },
      {
        id: 'p2',
        messageId: 'm2',
        status: 'expired',
        exercise: { nameDe: 'Jefferson Curl' },
        sourceLinks: ['https://a.example.de/x'],
        createdAt: '2026-11-27T10:00:00Z',
        expiresAt: '2000-01-01T00:00:00Z',
        decidedAt: null,
        exerciseId: null,
      },
    ]);
  });
});
