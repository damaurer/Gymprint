import {
  type RivalContact,
  type RivalHistoryEntry,
  groupByDay,
  matchesSearch,
  rivalState,
  unreadCount,
  withLocalMutes,
} from './rival-overview';

const now = new Date(2026, 10, 28, 18, 0);

function contact(overrides: Partial<RivalContact> = {}): RivalContact {
  return {
    id: 'r1',
    name: 'Sam Berger',
    firstName: 'Sam',
    connectedAt: '2026-10-03T10:00:00Z',
    lastActivityAt: now.toISOString(),
    lastStartedAt: null,
    lastStartedPlan: null,
    paused: false,
    muted: false,
    ...overrides,
  };
}

function entry(id: string, at: Date): RivalHistoryEntry {
  return {
    id,
    kind: 'started',
    own: false,
    senderId: 'r1',
    sender: 'Sam',
    text: 'hat ein Training gestartet',
    occurredAt: at.toISOString(),
    late: false,
    reactions: [],
    options: [],
    chosen: null,
  };
}

describe('rival-overview', () => {
  it('leitet den Zustand ab: pausiert vor gestartet vor heute trainiert', () => {
    const minutesAgo = (m: number) => new Date(now.getTime() - m * 60_000).toISOString();
    expect(rivalState(contact({ lastStartedAt: minutesAgo(12) }), now)).toBe('started');
    expect(rivalState(contact({ lastStartedAt: minutesAgo(120) }), now)).toBe('today');
    expect(rivalState(contact({ lastStartedAt: minutesAgo(12), paused: true }), now)).toBe(
      'paused',
    );
    expect(rivalState(contact({ lastStartedAt: minutesAgo(60 * 24) }), now)).toBe('idle');
    expect(rivalState(contact(), now)).toBe('idle');
  });

  it('zählt Ungelesenes nach dem Lesestand', () => {
    const incoming = ['2026-11-28T10:00:00Z', '2026-11-28T08:00:00Z', '2026-11-27T08:00:00Z'];
    expect(unreadCount(incoming, null)).toBe(3);
    expect(unreadCount(incoming, '2026-11-28T09:00:00Z')).toBe(1);
    expect(unreadCount(incoming, '2026-11-28T10:00:00Z')).toBe(0);
  });

  it('gruppiert nach Tagen mit heute und gestern', () => {
    const days = groupByDay(
      [
        entry('a', new Date(2026, 10, 28, 17)),
        entry('b', new Date(2026, 10, 28, 9)),
        entry('c', new Date(2026, 10, 27, 20)),
        entry('d', new Date(2026, 10, 20, 7)),
      ],
      now,
    );
    expect(days.map((day) => [day.label, day.entries.map((e) => e.id)])).toEqual([
      ['today', ['a', 'b']],
      ['yesterday', ['c']],
      ['date', ['d']],
    ]);
  });

  it('übernimmt den lokalen Stand der Stummschaltung', () => {
    const [one, two] = withLocalMutes(
      [contact(), contact({ id: 'r2', muted: true })],
      new Map([
        ['r1', true],
        ['r2', true],
      ]),
    );
    expect(one!.muted).toBe(true);
    expect(two!.muted).toBe(true);
  });

  it('sucht im Namen ohne Groß- und Kleinschreibung', () => {
    expect(matchesSearch(contact(), 'berg')).toBe(true);
    expect(matchesSearch(contact(), '  ')).toBe(true);
    expect(matchesSearch(contact(), 'noah')).toBe(false);
  });
});
