// Testdaten je Konto als Gymprint-Sicherung (#126, Schema docs/formate/gymprint-export.schema.json). Eingespielt über
// den Import (#94, ADR 0067): Er prüft wie die Synchronisation, erzeugt keine Domänenereignisse (keine Push-Flut,
// keine Kontrahenten-Mitteilungen) und rechnet Bestleistungen, Wochenwerte und Statistik danach einmal neu.
import { int, libraryId, pick, rng, uuid } from './random.mjs';

/** Übungen des Grundbestands mit Erfassungsart reps_weight (docs/daten/uebungen-grundbestand.json). */
export const EXERCISES = [
  ['ex-bench-press', 'Bankdrücken LH', 60],
  ['ex-squat', 'Kniebeuge', 80],
  ['ex-deadlift', 'Kreuzheben', 100],
  ['ex-barbell-shoulder-press', 'Schulterdrücken LH', 40],
  ['ex-hip-thrust', 'Beckenheben', 80],
  ['ex-lunge', 'Ausfallschritt', 20],
  ['ex-machine-bench-press', 'Bankdrücken an der Maschine', 50],
  ['ex-alternating-bicep-curls', 'Abwechselnde Bizepscurls', 12],
  ['ex-arnold', 'Arnold Press', 16],
  ['ex-upright-cable-row', 'Aufrechtes Rudern am Kabelzug', 25],
  ['ex-cable-chest-press', 'Brustpresse am Kabelzug', 30],
  ['ex-abductor', 'Abduktoren-Maschine', 40],
  ['ex-bent-over-two-arm-long-bar-row', 'Beidarmiges Landmine-Rudern vorgebeugt', 40],
  ['ex-rope-crunch', 'Crunch am Seil', 30],
  ['ex-cable-pullthrough', 'Cable Pull-Through', 30],
  ['ex-smith-machine-stiff-legged-deadlift', 'Gestrecktes Kreuzheben an der Multipresse', 60],
].map(([slug, name, weight]) => ({ slug, id: libraryId(slug), name, weight }));

const DAY = 86_400_000;

/**
 * Umfang je Konto: 5 % mit fünf Jahren Historie (wie #77), sonst zwei Jahre; 2 bis 4 Einheiten je Woche, Pläne,
 * Ernährung der letzten 180 Tage bei jedem zweiten Konto, Homegym bei jedem zehnten.
 */
export function profileOf(index) {
  const random = rng(index * 7919 + 17);
  return {
    years: index % 20 === 3 ? 5 : 2,
    perWeek: int(random, 2, 4),
    nutrition: index % 2 === 0,
    homegym: index % 10 === 5,
  };
}

/** Die Sicherung eines Kontos; dieselben Argumente ergeben dieselbe Datei. */
export function exportFor(index, { seed = 126, now = Date.now(), equipmentModels = [] } = {}) {
  const random = rng(seed * 1_000_003 + index);
  const profile = profileOf(index);
  const plans = makePlans(random);
  const sessions = makeSessions(random, profile, plans, now);
  const sections = {
    plans: { plan: plans },
    workouts: { session: sessions },
  };
  if (profile.nutrition) sections.nutrition = makeNutrition(random, now);
  if (profile.homegym && equipmentModels.length > 0) sections.gyms = makeHomegym(random, index, equipmentModels, now);
  return { format: 'gymprint-export', schemaVersion: 1, exportedAt: new Date(now).toISOString(), sections };
}

function makePlans(random) {
  const names = ['Push', 'Pull', 'Beine'];
  return names.map((name, p) => {
    const exercises = Array.from({ length: 5 }, (_, i) => {
      const exercise = EXERCISES[(p * 5 + i) % EXERCISES.length];
      return {
        id: uuid(random),
        exerciseId: exercise.id,
        trackingType: 'reps_weight',
        sets: Array.from({ length: 3 }, () => ({ weightKg: exercise.weight, reps: 10, restSeconds: 90 })),
      };
    });
    return {
      id: uuid(random),
      name: `Lasttest ${name}`,
      description: null,
      tags: [],
      origin: 'own',
      archived: false,
      estimatedDurationSeconds: 3600,
      exercises,
    };
  });
}

function makeSessions(random, profile, plans, now) {
  const sessions = [];
  const weeks = profile.years * 52;
  // Fortschritt über die Zeit: Gewicht steigt langsam, damit Bestleistungen entstehen
  for (let week = weeks; week >= 1; week--) {
    for (let n = 0; n < profile.perWeek; n++) {
      const day = Math.floor((7 / profile.perWeek) * n);
      const start = now - week * 7 * DAY + day * DAY + int(random, 16, 20) * 3_600_000 - 7 * DAY;
      const plan = plans[(sessions.length) % plans.length];
      const progress = 1 + (weeks - week) / weeks / 2;
      let clock = start;
      const exercises = plan.exercises.map((item) => {
        const exercise = EXERCISES.find((e) => e.id === item.exerciseId);
        const sets = Array.from({ length: int(random, 3, 4) }, (_, position) => {
          clock += int(random, 60, 150) * 1000;
          return {
            id: uuid(random),
            position,
            setType: 'normal',
            weightKg: Math.round(exercise.weight * progress * 2) / 2,
            reps: int(random, 6, 12),
            inputMethod: 'tap',
            completedAt: new Date(clock).toISOString(),
          };
        });
        return {
          id: uuid(random),
          exerciseId: exercise.id,
          exerciseName: exercise.name,
          trackingType: 'reps_weight',
          planExerciseId: item.id,
          sets,
        };
      });
      sessions.push({
        id: uuid(random),
        planId: plan.id,
        planName: plan.name,
        startedAt: new Date(start).toISOString(),
        endedAt: new Date(clock + 60_000).toISOString(),
        rating: int(random, 3, 5),
        origin: 'imported',
        exercises,
      });
    }
  }
  return sessions;
}

const FOODS = [
  ['Haferflocken mit Milch', 'breakfast', 420, 18, 60, 10],
  ['Hähnchen mit Reis', 'lunch', 650, 45, 80, 12],
  ['Quark mit Beeren', 'snack', 220, 25, 18, 3],
  ['Nudeln mit Tomatensoße', 'dinner', 700, 22, 120, 14],
  ['Proteinshake', 'snack', 180, 30, 6, 3],
];

function makeNutrition(random, now) {
  const goals = { kcal: 2400, proteinG: 150, carbsG: 280, fatG: 70, waterMl: 2500 };
  const day = [];
  const entry = [];
  for (let d = 180; d >= 1; d--) {
    const date = new Date(now - d * DAY).toISOString().slice(0, 10);
    day.push({ date, waterMl: int(random, 1000, 3000), goals });
    for (let i = 0; i < int(random, 2, 4); i++) {
      const [name, meal, kcal, proteinG, carbsG, fatG] = pick(random, FOODS);
      entry.push({ id: uuid(random), date, name, kcal, proteinG, carbsG, fatG, meal, eatenAt: null, favorite: false });
    }
  }
  return { goals: [goals], day, entry };
}

function makeHomegym(random, index, equipmentModels, now) {
  const gymId = uuid(random);
  const equipment = equipmentModels.slice(0, 12).map((modelId) => ({ id: uuid(random), gymId, modelId, quantity: int(random, 1, 3), area: null }));
  return {
    homegym: [{ id: gymId, name: `Lasttest Homegym ${index + 1}`, timeZone: 'Europe/Berlin', createdAt: new Date(now - 400 * DAY).toISOString() }],
    homegymEquipment: equipment,
  };
}

/** Zahl der Datensätze (für die Ausgabe des Generators). */
export function countRecords(doc) {
  let records = 0;
  for (const section of Object.values(doc.sections)) for (const list of Object.values(section)) records += list.length;
  return records;
}
