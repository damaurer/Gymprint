import {
  allIntegers,
  bands,
  level,
  linear,
  nearestIndex,
  niceStep,
  niceTicks,
  segments,
  spread,
  stack,
  stepDecimals,
  thin,
  totals,
} from './chart-scale';

describe('chart scale helpers', () => {
  describe('niceStep', () => {
    it.each([
      [10, 4, 2.5],
      [100, 4, 25],
      [7, 4, 2],
      [3, 3, 1],
      [0.9, 4, 0.25],
      [1234, 5, 250],
      [60, 4, 20],
    ])('divides %d into at most %d nice steps of %d', (range, count, step) => {
      expect(niceStep(range, count)).toBe(step);
    });

    it('falls back to 1 for an empty range', () => {
      expect(niceStep(0, 4)).toBe(1);
      expect(niceStep(5, 0)).toBe(1);
    });
  });

  describe('niceTicks', () => {
    it('starts bars at zero and ends on a nice value above the maximum', () => {
      expect(niceTicks(1, 4.2, 4)).toEqual({ min: 0, max: 6, step: 2, values: [0, 2, 4, 6] });
    });

    it('keeps a line near its values when zero is not required', () => {
      expect(niceTicks(55, 62.5, 4, false)).toEqual({
        min: 54,
        max: 64,
        step: 2,
        values: [54, 56, 58, 60, 62, 64],
      });
    });

    it('avoids floating point noise in tick values', () => {
      expect(niceTicks(0, 0.3, 3).values).toEqual([0, 0.1, 0.2, 0.3]);
    });

    it('does not split counts finer than 1', () => {
      expect(niceTicks(0, 1, 4).values).toEqual([0, 0.25, 0.5, 0.75, 1]);
      expect(niceTicks(0, 1, 4, true, true)).toEqual({ min: 0, max: 1, step: 1, values: [0, 1] });
      expect(niceTicks(0, 0, 4, true, true).values).toEqual([0, 1]);
      expect(niceTicks(60, 61, 4, false, true).values).toEqual([60, 61]);
      expect(niceTicks(0, 12, 4, true, true).step).toBe(5);
    });

    it('gives a single value or only zeros a range', () => {
      expect(niceTicks(0, 0)).toMatchObject({ min: 0, max: 1 });
      expect(niceTicks(3, 3)).toMatchObject({ min: 0 });
      expect(niceTicks(3, 3).max).toBeGreaterThanOrEqual(3);
      expect(niceTicks(80, 80, 4, false).max).toBeGreaterThanOrEqual(80);
      expect(niceTicks(80, 80, 4, false).min).toBeLessThan(80);
    });

    it('treats missing values as an empty axis', () => {
      expect(niceTicks(Infinity, -Infinity)).toMatchObject({ min: 0, max: 1 });
    });
  });

  it('maps values linearly, inverted for a vertical axis', () => {
    const y = linear([0, 10], [100, 0]);
    expect(y(0)).toBe(100);
    expect(y(5)).toBe(50);
    expect(y(10)).toBe(0);
    expect(linear([3, 3], [0, 40])(3)).toBe(20);
  });

  describe('bands', () => {
    it('splits the width into bars with gaps', () => {
      const result = bands(4, 100, 0.2);
      expect(result.map((b) => b.width)).toEqual([20, 20, 20, 20]);
      expect(result.map((b) => b.x)).toEqual([2.5, 27.5, 52.5, 77.5]);
      expect(result.map((b) => b.center)).toEqual([12.5, 37.5, 62.5, 87.5]);
    });

    it('places points of a line on the edges without gap', () => {
      expect(bands(3, 100, 0).map((b) => b.center)).toEqual([0, 50, 100]);
      expect(bands(1, 100, 0).map((b) => b.center)).toEqual([50]);
    });

    it('returns nothing without data or width', () => {
      expect(bands(0, 100)).toEqual([]);
      expect(bands(3, 0)).toEqual([]);
    });
  });

  it('finds the nearest center for taps and swipes', () => {
    expect(nearestIndex([10, 30, 50], 0)).toBe(0);
    expect(nearestIndex([10, 30, 50], 38)).toBe(1);
    expect(nearestIndex([10, 30, 50], 400)).toBe(2);
    expect(nearestIndex([], 4)).toBe(-1);
  });

  describe('spread and thin', () => {
    it('keeps all labels that fit', () => {
      expect(spread(3, 5)).toEqual([0, 1, 2]);
    });

    it('always keeps the first and last label', () => {
      expect(spread(12, 3)).toEqual([0, 11]);
      expect(spread(13, 3)).toEqual([0, 6, 12]);
      expect(spread(53, 5)).toEqual([0, 13, 26, 39, 52]);
      expect(spread(10, 1)).toEqual([9]);
      expect(spread(0, 3)).toEqual([]);
    });

    it('keeps equal gaps and drops a label too close to the last one', () => {
      expect(spread(12, 11)).toEqual([0, 2, 4, 6, 8, 11]);
      expect(spread(12, 5)).toEqual([0, 3, 6, 11]);
    });

    it('thins ticks in their order', () => {
      expect(thin(['a', 'b', 'c', 'd', 'e'], 3)).toEqual(['a', 'c', 'e']);
    });
  });

  it('splits a line into segments at missing values', () => {
    expect(segments([1, 2, null, 4, null, null, 7, 8])).toEqual([
      { start: 0, end: 1 },
      { start: 3, end: 3 },
      { start: 6, end: 7 },
    ]);
    expect(segments([null, null])).toEqual([]);
    expect(segments([])).toEqual([]);
  });

  it('stacks series from bottom to top, missing values as zero', () => {
    expect(
      stack([
        [1, 2, null],
        [3, null, 1],
      ]),
    ).toEqual([
      [
        { y0: 0, y1: 1 },
        { y0: 0, y1: 2 },
        { y0: 0, y1: 0 },
      ],
      [
        { y0: 1, y1: 4 },
        { y0: 2, y1: 2 },
        { y0: 0, y1: 1 },
      ],
    ]);
    expect(totals([[1, 2, null], [3, null, 1], [-2]])).toEqual([4, 2, 1]);
    expect(stack([])).toEqual([]);
  });

  it.each([
    [0, 0],
    [null, 0],
    [1, 1],
    [30, 1],
    [31, 2],
    [60, 2],
    [90, 3],
    [91, 4],
    [120, 4],
    [500, 4],
  ])('ranks %s minutes at level %d of four (maximum 120)', (value, expected) => {
    expect(level(value, 120)).toBe(expected);
  });

  it('has no level without a maximum', () => {
    expect(level(10, 0)).toBe(0);
  });

  describe('stepDecimals', () => {
    it.each([
      [1, 0],
      [25, 0],
      [0.5, 1],
      [0.25, 2],
      [0.1 + 0.2, 1],
      [0.025, 3],
      [1e-7, 7],
    ])('step %d has %d decimals', (step, digits) => {
      expect(stepDecimals(step)).toBe(digits);
    });

    it('treats invalid steps as whole numbers', () => {
      expect(stepDecimals(0)).toBe(0);
      expect(stepDecimals(NaN)).toBe(0);
    });
  });

  describe('allIntegers', () => {
    it('ignores missing values', () => {
      expect(allIntegers([3, null, 0, undefined])).toBe(true);
      expect(allIntegers([3, 2.5])).toBe(false);
      expect(allIntegers([])).toBe(true);
    });
  });
});
