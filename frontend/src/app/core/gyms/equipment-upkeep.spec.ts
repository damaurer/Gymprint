import fixtures from '../../../../../docs/formate/bestaetigungsfrage-fixtures.json';
import { toGymEquipment } from './equipment';
import {
  type QuestionDevice,
  answerStatus,
  chooseQuestion,
  devicesFor,
  isUnchecked,
  questionAnswers,
  reportState,
  skipStatus,
  skipTarget,
} from './equipment-upkeep';

interface QuestionCase {
  name: string;
  devices: QuestionDevice[];
  sessionExercises: string[];
  excluded: string[];
  expected: string | null;
}

const device = (id: string, extra: Record<string, unknown> = {}) =>
  toGymEquipment({ id, gymId: 'g1', modelId: 'm-' + id, name: id, exerciseIds: ['row'], ...extra });

describe('confirmation question (shared cases with ConfirmationQuestionRules on the server)', () => {
  for (const item of fixtures.cases as unknown as QuestionCase[]) {
    it(item.name, () => {
      const chosen = chooseQuestion(
        item.devices,
        new Set(item.sessionExercises),
        new Set(item.excluded),
        new Date(fixtures.now),
        fixtures.questionAfterDays,
      );
      expect(chosen?.id ?? null).toBe(item.expected);
    });
  }
});

describe('equipment upkeep', () => {
  it('offers answers that fit the state of the device', () => {
    expect(questionAnswers({ status: 'available' })).toEqual(['confirm', 'defective', 'removed']);
    expect(questionAnswers({ status: 'defective' })).toEqual([
      'stillDefective',
      'available',
      'removed',
    ]);
    expect(answerStatus('confirm')).toBeNull();
    expect(answerStatus('stillDefective')).toBe('defective');
    expect(answerStatus('available')).toBe('available');
  });

  it('turns only equipment reasons into reports', () => {
    expect(skipStatus('equipment_broken')).toBe('defective');
    expect(skipStatus('equipment_missing')).toBe('removed');
    expect(skipStatus('equipment_busy')).toBeNull();
    expect(skipStatus('pain')).toBeNull();
  });

  it('reports the only device, else the last used one, else asks', () => {
    const a = device('a');
    const b = device('b');
    const executable = [{ exerciseId: 'row', equipmentIds: ['a', 'b'], anywhere: false }];
    expect(devicesFor('row', executable, [a, b]).map((item) => item.id)).toEqual(['a', 'b']);
    expect(devicesFor('squat', executable, [a, b])).toEqual([]);
    expect(skipTarget([a], null)).toBe(a);
    expect(skipTarget([a, b], 'b')).toBe(b);
    expect(skipTarget([a, b], null)).toBe('ask');
    expect(skipTarget([], 'a')).toBe('none');
  });

  it('marks devices unchecked when never or not confirmed for 90 days', () => {
    const now = new Date('2026-11-27T12:00:00Z');
    expect(isUnchecked(device('a', { unverified: true }), now)).toBe(true);
    expect(isUnchecked(device('a', { lastConfirmedAt: '2026-08-01T00:00:00Z' }), now)).toBe(true);
    expect(isUnchecked(device('a', { lastConfirmedAt: '2026-11-01T00:00:00Z' }), now)).toBe(false);
    expect(isUnchecked(device('a', { stale: true }), now)).toBe(true);
  });

  it('describes the state of a report', () => {
    expect(reportState(device('a'))).toBeNull();
    expect(
      reportState(
        device('a', {
          status: 'defective',
          ownReport: 'defective',
          pendingStatus: 'defective',
          pendingEffectiveAt: '2026-11-29T12:00:00Z',
        }),
      ),
    ).toEqual({ kind: 'own', status: 'defective', effectiveAt: '2026-11-29T12:00:00Z' });
    expect(
      reportState(
        device('a', {
          pendingStatus: 'removed',
          pendingByOthers: true,
          pendingEffectiveAt: '2026-11-29T12:00:00Z',
        }),
      ),
    ).toEqual({ kind: 'pending', status: 'removed', effectiveAt: '2026-11-29T12:00:00Z' });
    expect(reportState(device('a', { status: 'defective', effectiveStatus: 'defective' }))).toEqual(
      {
        kind: 'effective',
        status: 'defective',
      },
    );
  });
});
