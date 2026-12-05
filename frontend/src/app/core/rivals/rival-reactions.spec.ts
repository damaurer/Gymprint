import { parseReactAction, reactionLabel } from './rival-reactions';

describe('rival-reactions', () => {
  const EVENT = '11111111-1111-4111-8111-111111111111';
  const TEMPLATE = '5a1c0002-0000-4000-8000-000000000001';

  it('liest die Aktion der Benachrichtigung', () => {
    expect(parseReactAction(`rival-react:${EVENT}:${TEMPLATE}`)).toEqual({
      eventId: EVENT,
      templateId: TEMPLATE,
    });
  });

  it('lehnt fremde oder unvollständige Aktionen ab', () => {
    expect(parseReactAction('rival-more')).toBeNull();
    expect(parseReactAction(`rival-react:${EVENT}`)).toBeNull();
    expect(parseReactAction(`rival-react:${EVENT}:x`)).toBeNull();
    expect(parseReactAction(`other:${EVENT}:${TEMPLATE}`)).toBeNull();
  });

  it('setzt das Emoji vor den Text', () => {
    expect(reactionLabel({ emoji: '👏', text: 'Respekt!' })).toBe('👏 Respekt!');
    expect(reactionLabel({ emoji: null, text: 'Respekt!' })).toBe('Respekt!');
  });
});
