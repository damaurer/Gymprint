import fixtures from '../../../../../docs/formate/ausfuehrbarkeit-fixtures.json';
import {
  type EquipmentRef,
  type Executable,
  type ExerciseRef,
  type OverrideRef,
  type ReplacementCandidate,
  computeExecutable,
  forViewer,
  rankReplacements,
} from './executability';

interface ExecutabilityCase {
  name: string;
  exercises: ExerciseRef[];
  equipment: EquipmentRef[];
  overrides: OverrideRef[];
  ownReports: Record<string, string>;
  expected: Executable[];
  expectedForViewer: Executable[];
}

interface ReplacementCase {
  name: string;
  original: ReplacementCandidate & { name: string };
  candidates: (ReplacementCandidate & { name: string })[];
  executable: string[];
  exclude: string[];
  limit: number;
  expected: string[];
}

/** Wie `String.compareTo` in Java; die Fälle haben nur ASCII-Namen. */
const byCode = (a: string, b: string) => (a < b ? -1 : a > b ? 1 : 0);

describe('executability rules (shared cases with ExecutabilityRules on the server)', () => {
  for (const item of fixtures.cases as unknown as ExecutabilityCase[]) {
    it(item.name, () => {
      const result = computeExecutable(item.exercises, item.equipment, item.overrides);
      expect(result).toEqual(item.expected);
      expect(forViewer(result, item.ownReports)).toEqual(item.expectedForViewer);
    });
  }

  for (const item of fixtures.replacementCases as unknown as ReplacementCase[]) {
    it(`replacements: ${item.name}`, () => {
      const result = rankReplacements(item.original, item.candidates, {
        executable: new Set(item.executable),
        exclude: new Set(item.exclude),
        limit: item.limit,
        name: (candidate) => candidate.name,
        compare: byCode,
      });
      expect(result.map((candidate) => candidate.id)).toEqual(item.expected);
    });
  }
});
