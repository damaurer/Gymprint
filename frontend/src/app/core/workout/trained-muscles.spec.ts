import { BODY_MAP_GROUPS, bodyMapHighlights, trainedMuscles } from './trained-muscles';

describe('trainedMuscles', () => {
  it('zählt die erste Muskelgruppe als Hauptmuskel, die übrigen als mitbeteiligt, je mit den Sätzen', () => {
    expect(
      trainedMuscles([
        { setCount: 3, muscleGroups: ['chest', 'triceps', 'front_delts'] },
        { setCount: 4, muscleGroups: ['triceps'] },
        { setCount: 2, muscleGroups: ['lats', 'biceps'] },
      ]),
    ).toEqual([
      { group: 'triceps', role: 'primary', sets: 4 },
      { group: 'chest', role: 'primary', sets: 3 },
      { group: 'lats', role: 'primary', sets: 2 },
      { group: 'front_delts', role: 'secondary', sets: 3 },
      { group: 'biceps', role: 'secondary', sets: 2 },
    ]);
  });

  it('lässt Übungen ohne Arbeitssatz (übersprungen, nur Aufwärmen) und ohne Muskelgruppen weg', () => {
    expect(
      trainedMuscles([
        { setCount: 0, muscleGroups: ['quads', 'glutes'] },
        { setCount: 2, muscleGroups: [] },
      ]),
    ).toEqual([]);
  });

  it('ordnet bei gleichen Sätzen nach Schlüssel', () => {
    expect(
      trainedMuscles([
        { setCount: 2, muscleGroups: ['quads'] },
        { setCount: 2, muscleGroups: ['glutes'] },
      ]).map((muscle) => muscle.group),
    ).toEqual(['glutes', 'quads']);
  });
});

describe('bodyMapHighlights', () => {
  it('übernimmt die Rollen je Fläche', () => {
    const highlights = bodyMapHighlights([
      { group: 'chest', role: 'primary', sets: 3 },
      { group: 'triceps', role: 'secondary', sets: 3 },
    ]);
    expect([...highlights]).toEqual([
      ['chest', 'primary'],
      ['triceps', 'secondary'],
    ]);
  });

  it('färbt bei „Ganzkörper“ alle Flächen mindestens als mitbeteiligt', () => {
    const highlights = bodyMapHighlights([
      { group: 'quads', role: 'primary', sets: 3 },
      { group: 'full_body', role: 'primary', sets: 2 },
    ]);
    expect(highlights.size).toBe(BODY_MAP_GROUPS.length);
    expect(highlights.get('quads')).toBe('primary');
    expect(highlights.get('chest')).toBe('secondary');
    expect(highlights.has('full_body')).toBe(false);
  });
});
