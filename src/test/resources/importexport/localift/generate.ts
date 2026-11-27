// Testdaten für den LOCALlift-Umzug (#95), erzeugt mit dem Export-Code von LOCALlift (src/data/backup.ts).
// Aufruf mit Node 24 (Typen werden entfernt): node generate.ts <Pfad zum LOCALlift-Checkout>
// Fassung 1 ist genau das, was LOCALlift vor Fassung 2 schrieb: exportDate, plans, sessions, exercises.
import { writeFileSync } from 'node:fs';
import { join, resolve } from 'node:path';
import { pathToFileURL } from 'node:url';

const localift = resolve(process.argv[2] ?? '../localift');
const { buildBackup } = await import(pathToFileURL(join(localift, 'src/data/backup.ts')).href);

const own = {
  id: '1732000000000-own0001',
  name: 'Kabelzug Hüftstrecker Spezial',
  equipment: 'cable',
  muscleGroups: ['Gesäß', 'Hintere Schultern', 'Unbekannt'],
  category: 'Hinge',
  tags: ['Eigene'],
  description: 'Eigene Übung aus LOCALlift',
  imageUrl: null,
};
const ownEnglish = {
  id: '1732000000000-own0002',
  name: 'Brustpresse Spezial',
  equipment: 'machine',
  muscleGroups: ['chest', 'triceps'],
  category: 'Custom',
};
const byName = { id: '1732000000000-own0003', name: 'Hammer Curl', equipment: 'dumbbell', muscleGroups: ['Bizeps'], category: 'Arme' };
const byAlias = { id: '1732000000000-own0004', name: 'Barbell squat', equipment: 'barbell', muscleGroups: ['Oberschenkel'], category: 'Beine' };
// Platzhalter, wie ihn LOCALlift beim eigenen Import anlegt (SettingsProvider.importBackup)
const placeholder = {
  id: '1732000000000-ph00001',
  name: 'Importierte Übung',
  equipment: 'other',
  muscleGroups: [],
  category: 'Import',
  tags: ['Import'],
};
const library = [
  { id: 'ex-bench', name: 'Bench Press', equipment: 'barbell', muscleGroups: ['Brust', 'Trizeps', 'Schultern'], category: 'Drücken' },
  { id: 'ex-row', name: 'Rudern mit Langhantel', equipment: 'barbell', muscleGroups: ['Rücken', 'Bizeps', 'Trapez'], category: 'Ziehen' },
  { id: 'ex-crunch', name: 'Crunch', equipment: 'bodyweight', muscleGroups: ['Bauchmuskulatur'], category: 'Core' },
];

const set = (id: string, weight: number, reps: number, weightUnit: 'kg' | 'lbs', restSeconds = 90) => ({ id, weight, reps, restSeconds, weightUnit });
const plans = [
  {
    id: '1732000000100-plana01',
    name: 'Push Tag',
    description: 'Brust und Schultern',
    tags: ['Kraft', 'Oberkörper', 'Push', 'Eigenes Tag'],
    exercises: [
      { id: 'pe-a1', exerciseId: 'ex-bench', order: 0, sets: [set('s1', 80, 8, 'kg'), set('s2', 80, 8, 'kg'), set('s3', 75, 10, 'kg', 120)] },
      { id: 'pe-a2', exerciseId: own.id, order: 1, sets: [set('s4', 20, 12, 'kg', 60)] },
      { id: 'pe-a3', exerciseId: ownEnglish.id, order: 2, sets: [set('s5', 50, 10, 'kg')] },
    ],
    estimatedDuration: 45,
    createdAt: '2026-10-01T08:00:00.000Z',
    updatedAt: '2026-10-02T08:00:00.000Z',
  },
  {
    id: '1732000000200-planb01',
    name: 'Pull Tag (lbs)',
    description: '',
    tags: ['Pull'],
    exercises: [
      { id: 'pe-b2', exerciseId: placeholder.id, order: 1, sets: [set('s7', 30, 12, 'lbs', 60)] },
      { id: 'pe-b1', exerciseId: 'ex-row', order: 0, sets: [set('s6', 135, 8, 'lbs'), set('s6b', 135, 8, 'lbs')] },
      { id: 'pe-b3', exerciseId: byName.id, order: 2, sets: [set('s8', 25, 10, 'lbs')] },
    ],
    estimatedDuration: 40,
    createdAt: '2026-10-03T08:00:00.000Z',
    updatedAt: '2026-10-03T08:00:00.000Z',
  },
];

const logged = (weight: number, reps: number, completedAt: string) => ({ weight, reps, completedAt });
const sessions = [
  {
    id: '1732000001000-sess001',
    planId: plans[0].id,
    planName: 'Push Tag',
    startedAt: '2026-10-05T17:00:00.000Z',
    completedAt: '2026-10-05T17:50:00.000Z',
    durationSeconds: 3000,
    exercises: [
      { exerciseId: 'ex-bench', exerciseName: 'Bench Press', loggedSets: [logged(80, 8, '2026-10-05T17:05:00.000Z'), logged(80, 7, '2026-10-05T17:09:00.000Z'), logged(75, 10, '2026-10-05T17:14:00.000Z')] },
      { exerciseId: own.id, exerciseName: own.name, loggedSets: [logged(20, 12, '2026-10-05T17:25:00.000Z')] },
    ],
  },
  {
    id: '1732000002000-sess002',
    planId: plans[1].id,
    planName: 'Pull Tag (lbs)',
    startedAt: '2026-10-07T17:00:00.000Z',
    completedAt: '2026-10-07T17:40:00.000Z',
    durationSeconds: 2400,
    exercises: [
      { exerciseId: 'ex-row', exerciseName: 'Rudern mit Langhantel', loggedSets: [logged(135, 8, '2026-10-07T17:06:00.000Z'), logged(135, 8, '2026-10-07T17:10:00.000Z')] },
      { exerciseId: placeholder.id, exerciseName: 'Zottman-Curl Spezial', loggedSets: [logged(30, 12, '2026-10-07T17:20:00.000Z')] },
    ],
  },
  {
    // Unvollständig: ohne completedAt und Dauer (Absturz während des Trainings)
    id: '1732000003000-sess003',
    planId: plans[0].id,
    planName: 'Push Tag',
    startedAt: '2026-10-09T17:00:00.000Z',
    exercises: [
      { exerciseId: 'ex-bench', exerciseName: 'Bench Press', loggedSets: [logged(82.5, 8, '2026-10-09T17:05:00.000Z'), logged(82.5, 6, '2026-10-09T17:12:00.000Z')] },
    ],
  },
  {
    // Plan in LOCALlift gelöscht; Körpergewicht ohne Gewicht und Übung, die nur in der Einheit vorkommt
    id: '1732000004000-sess004',
    planId: '1732000000300-deleted',
    planName: 'Alter Plan',
    startedAt: '2026-10-11T09:00:00.000Z',
    completedAt: '2026-10-11T09:20:00.000Z',
    durationSeconds: 1200,
    exercises: [
      { exerciseId: 'ex-crunch', exerciseName: 'Crunch', loggedSets: [logged(0, 20, '2026-10-11T09:05:00.000Z'), logged(0, 18, '2026-10-11T09:08:00.000Z')] },
      { exerciseId: byAlias.id, exerciseName: byAlias.name, loggedSets: [logged(100, 5, '2026-10-11T09:15:00.000Z')] },
    ],
  },
];

const exercises = [...library, own, ownEnglish, byName, byAlias, placeholder];
const settings = {
  weightUnit: 'kg',
  language: 'en',
  theme: 'light',
  reminderEnabled: true,
  reminderTime: '18:30',
  reminderDays: [true, false, true, false, true, false, false],
  vibration: true,
  aiTrainer: { enabled: true, debugOutput: false, modelUrl: 'https://example.org/model.gguf' },
};
const nutritionDays = [
  {
    date: '2026-10-05',
    waterMl: 2250,
    entries: [
      { id: '1732000005000-food001', name: 'Haferflocken', calories: 380, protein: 13.5, carbs: 60, fat: 7, loggedAt: '2026-10-05T06:30:00.000Z', mealType: 'fruehstueck' },
      { id: '1732000005001-food002', name: 'Hähnchen mit Reis', calories: 650.4, protein: 45, carbs: 80, fat: 12, loggedAt: '2026-10-05T11:45:00.000Z', mealType: 'mittagessen' },
    ],
  },
  { date: '2026-10-06', waterMl: 1500, entries: [{ id: '1732000005002-food003', name: 'Quark', calories: 150, protein: 24, carbs: 8, fat: 0.4, loggedAt: '2026-10-06T19:00:00.000Z', mealType: 'abendessen' }] },
];
const nutritionGoals = { calories: 2600, protein: 170, carbs: 300, fat: 80, waterMl: 3200 };

const now = new Date('2026-11-27T12:00:00.000Z');
const v2 = buildBackup({ plans, sessions, exercises, settings, nutritionDays, nutritionGoals }, now);
const { exportDate } = v2;
const v1 = { exportDate, plans, sessions, exercises };
const here = import.meta.dirname;
writeFileSync(join(here, 'localift-backup-v1.json'), JSON.stringify(v1, null, 2) + '\n');
writeFileSync(join(here, 'localift-backup-v2.json'), JSON.stringify(v2, null, 2) + '\n');
console.log('localift-backup-v1.json, localift-backup-v2.json geschrieben');
