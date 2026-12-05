#!/usr/bin/env node
// Schlägt die globale Zuordnung von Übungen zu Gerätetypen vor (#132, ADR 0104).
//
// Aufruf (im Repository-Wurzelordner): node tools/geraetetypen/vorschlag.mjs [--check]
//
// Liest docs/daten/uebungen-grundbestand.json und docs/daten/geraetetypen.json und schreibt
// - docs/daten/geraetetypen-uebungen.json: Zuordnungen mit Grundlage "regel" (aus den Regeln unten) oder
//   "entschieden" (von Hand eingetragen, bleibt immer stehen, auch "keine": die Übung braucht keinen Typ);
// - docs/daten/geraetetypen-offen.md: Übungen mit Gerät, für die keine Regel sicher greift. Nichts wird geraten:
//   Diese Übungen bekommen erst eine Zuordnung, wenn jemand sie in der Zuordnungsdatei als "entschieden" einträgt.
//
// Mit --check schreibt das Skript nichts und endet mit 1, wenn die Dateien nicht dem Ergebnis entsprechen (CI).
// Übungen mit Equipment "bodyweight" brauchen keinen Gerätetyp (FR-11: ohne Gerät ausführbar).

import { readFileSync, writeFileSync } from 'node:fs';

const LIBRARY = 'docs/daten/uebungen-grundbestand.json';
const TYPES = 'docs/daten/geraetetypen.json';
const MAPPING = 'docs/daten/geraetetypen-uebungen.json';
const OPEN = 'docs/daten/geraetetypen-offen.md';

const check = process.argv.includes('--check');
const library = JSON.parse(readFileSync(LIBRARY, 'utf8'));
const types = JSON.parse(readFileSync(TYPES, 'utf8'));
const previous = JSON.parse(readFileSync(MAPPING, 'utf8'));
const typeIds = new Set(types.deviceTypes.map((type) => type.id));

/** Gerätetypen je Equipment-Klasse, wenn die Klasse allein eindeutig ist. */
const BY_EQUIPMENT = {
  dumbbell: ['eq-dumbbells', 'eq-dumbbells-adjustable'],
  kettlebell: ['eq-kettlebells'],
  ez_bar: ['eq-ez-bar', 'eq-ez-bar-fixed'],
  trap_bar: ['eq-trap-bar'],
  band: ['eq-resistance-bands'],
  exercise_ball: ['eq-exercise-ball'],
  foam_roller: ['eq-foam-roller'],
  ab_wheel: ['eq-ab-wheel'],
  suspension_trainer: ['eq-suspension-trainer'],
  rings: ['eq-gymnastic-rings'],
  pull_up_bar: ['eq-pull-up-bar', 'eq-power-tower'],
  box: ['eq-plyo-box'],
};

/** Regeln nach Slug (ohne "ex-"), erste passende gilt. `null` = bewusst offen. */
const RULES = {
  barbell: [
    [/curl|extension|skull|upright-row|front-raise|-row|shrug|drag/, ['eq-barbell-olympic', 'eq-barbell-fixed']],
    [/.*/, ['eq-barbell-olympic']],
  ],
  medicine_ball: [
    [/slam/, ['eq-slam-balls', 'eq-medicine-balls']],
    [/wall-ball/, ['eq-wall-balls', 'eq-medicine-balls']],
    [/.*/, ['eq-medicine-balls']],
  ],
  cable: [
    [/pulldown|pull-down|lat-pull|pullover-?straight|straight-arm/, ['eq-lat-pulldown', 'eq-lat-row-combo', 'eq-multi-station']],
    [/seated.*row|cablerow|cable-row|low-row|seated-cable/, ['eq-low-row', 'eq-lat-row-combo', 'eq-multi-station']],
    [/.*/, ['eq-cable-tower', 'eq-cable-crossover', 'eq-functional-trainer']],
  ],
  cardio_machine: [
    [/assault|air-bike/, ['eq-air-bike']],
    [/recumbent/, ['eq-bike-recumbent']],
    [/bike|bicycling/, ['eq-bike-upright', 'eq-bike-indoor']],
    [/treadmill/, ['eq-treadmill']],
    [/elliptical/, ['eq-elliptical']],
    [/rowing/, ['eq-rower']],
    [/ski/, ['eq-ski-erg']],
    [/stairmaster|step-mill/, ['eq-stepmill', 'eq-stair-climber']],
  ],
  machine: [
    [/smith|multi-press/, ['eq-smith-machine']],
    [/calf-raise-using-hack|hackenschm|hacksquat|hack-squat/, ['eq-hack-squat']],
    [/calf-press|toe-press|leg-press-calf/, ['eq-leg-press-45', 'eq-leg-press-seated', 'eq-leg-press-horizontal']],
    [/leg-?press/, ['eq-leg-press-45', 'eq-leg-press-seated', 'eq-leg-press-horizontal']],
    [/legext|leg-extension/, ['eq-leg-extension', 'eq-leg-extension-curl']],
    [/seated-leg-curl/, ['eq-leg-curl-seated', 'eq-leg-extension-curl']],
    [/standing-leg-curl/, ['eq-leg-curl-standing']],
    [/^legcurl$/, ['eq-leg-curl-lying', 'eq-leg-curl-seated', 'eq-leg-extension-curl']],
    [/abductor|abduction/, ['eq-hip-abduction', 'eq-abductor-adductor']],
    [/adductor/, ['eq-hip-adduction', 'eq-abductor-adductor']],
    [/glute-kickback/, ['eq-glute-kickback', 'eq-multi-hip']],
    [/hip-thrust/, ['eq-hip-thrust']],
    [/glute-ham/, ['eq-glute-ham-developer']],
    [/reverse-hyper/, ['eq-reverse-hyper']],
    [/back-extension-machine/, ['eq-back-extension-machine']],
    [/seated-calf/, ['eq-calf-raise-seated']],
    [/calf-machine-shoulder-shrug/, ['eq-calf-raise-standing']],
    [/standing-calf-raise-machine|^calfrise$/, ['eq-calf-raise-standing']],
    [/shrug/, ['eq-shrug-machine']],
    [/incline.*(press|chest)/, ['eq-incline-chest-press']],
    [/decline.*(press|chest)/, ['eq-decline-chest-press']],
    [/leverage-chest-press/, ['eq-chest-press-plate']],
    [/^chestpress$|machine-bench-press|flat-machine-press/, ['eq-chest-press', 'eq-chest-press-plate']],
    [/pecdeck|machine-chest-fly/, ['eq-pec-deck', 'eq-pec-deck-rear-delt']],
    [/rear-delt|reverse-machine-fly/, ['eq-rear-delt', 'eq-pec-deck-rear-delt']],
    [/leverage-shoulder-press/, ['eq-shoulder-press-plate']],
    [/shoulder-press-on-machine|machine-ohp/, ['eq-shoulder-press', 'eq-shoulder-press-plate']],
    [/lateral-raise/, ['eq-lateral-raise']],
    [/leverage-high-row/, ['eq-high-row']],
    [/leverage-iso-row/, ['eq-row-plate']],
    [/chest-supported-row-machine|^machine-row$/, ['eq-seated-row', 'eq-row-plate']],
    [/plate-loaded-lat-pulldown/, ['eq-lat-pulldown-plate']],
    [/seated-dip-machine/, ['eq-seated-dip']],
    [/pull-ups-on-machine|assisted-pull-up|assisted-dip|^dip-machine$/, ['eq-assisted-dip-chin']],
    [/triceps/, ['eq-triceps-extension']],
    [/preacher/, ['eq-preacher-curl-machine', 'eq-biceps-curl']],
    [/bicep/, ['eq-biceps-curl']],
    [/ab-crunch|crunches-on-machine/, ['eq-ab-crunch']],
    [/rotary-torso/, ['eq-rotary-torso']],
    [/captains-chair/, ['eq-captains-chair', 'eq-power-tower']],
    [/pullover/, ['eq-pullover']],
    [/leverage-deadlift/, ['eq-deadlift-machine']],
    [/lying-machine-squat/, ['eq-v-squat']],
    [/ski-machine/, ['eq-ski-erg']],
  ],
  other: [
    [/donkey-calf/, ['eq-donkey-calf']],
    [/knee-hip-raise-on-parallel-bars/, ['eq-dip-station', 'eq-power-tower', 'eq-captains-chair']],
    [/parallel-bar-dip|dips-chest-version/, ['eq-dip-station', 'eq-power-tower']],
    [/chin|one-handed-hang/, ['eq-pull-up-bar', 'eq-power-tower']],
    [/suspended|inverted-row-with-straps/, ['eq-suspension-trainer', 'eq-gymnastic-rings']],
    [/head-harness/, ['eq-neck-harness']],
    [/plate|svend-press/, ['eq-weight-plates']],
    [/wrist-roller/, ['eq-wrist-roller']],
    [/-smr$/, ['eq-foam-roller']],
    [/balance-board/, ['eq-balance-board']],
    [/hurdle|cone/, ['eq-agility-set']],
    [/rickshaw/, ['eq-rickshaw']],
    [/drag/, ['eq-sled']],
    [/heavy-bag/, ['eq-heavy-bag']],
  ],
  strongman_implement: [
    [/atlas/, ['eq-atlas-stones']],
    [/log-lift/, ['eq-log']],
    [/chain/, ['eq-chains']],
    [/keg/, ['eq-keg']],
    [/axle/, ['eq-axle-bar']],
    [/tire/, ['eq-tire']],
    [/sandbag/, ['eq-sandbag']],
    [/yoke/, ['eq-yoke']],
  ],
  sled: [
    [/sledgehammer/, ['eq-sledgehammer']],
    [/.*/, ['eq-sled']],
  ],
  rope: [
    [/battle/, ['eq-battle-rope']],
    [/climb/, ['eq-climbing-rope']],
    [/skip|jumprope|double-under/, ['eq-jump-rope']],
  ],
};

/** Zubehör, das hilft, aber allein nicht ausführbar macht (Rolle "optional"). */
const OPTIONAL = [
  [/incline/, ['dumbbell', 'barbell'], ['eq-adjustable-bench']],
  [/decline/, ['dumbbell', 'barbell'], ['eq-decline-bench']],
  [/bench|lying|flye|fly|pullover/, ['dumbbell'], ['eq-flat-bench', 'eq-adjustable-bench']],
  [/bench-press|lying|skull|floor/, ['barbell'], ['eq-flat-bench']],
  [/squat|overhead-press|military|shoulder-press|push-press/, ['barbell'], ['eq-power-rack', 'eq-half-rack', 'eq-squat-rack']],
  [/preacher|scott/, ['ez_bar', 'dumbbell', 'barbell'], ['eq-preacher-bench']],
];

function propose(exercise) {
  const slug = exercise.id.replace(/^ex-/, '');
  const required = BY_EQUIPMENT[exercise.equipment] ?? match(RULES[exercise.equipment], slug);
  if (!required) return null;
  const optional = [];
  for (const [pattern, equipment, ids] of OPTIONAL) {
    if (equipment.includes(exercise.equipment) && pattern.test(slug)) {
      for (const id of ids) if (!required.includes(id) && !optional.includes(id)) optional.push(id);
    }
  }
  return { required, optional };
}

function match(rules, slug) {
  for (const [pattern, ids] of rules ?? []) if (pattern.test(slug)) return ids;
  return null;
}

const decided = previous.assignments.filter((item) => item.basis === 'entschieden');
const decidedExercises = new Set(decided.map((item) => item.exercise));
const assignments = [...decided];
const open = [];
for (const exercise of library.exercises) {
  if (exercise.equipment === 'bodyweight' || decidedExercises.has(exercise.id)) continue;
  const proposal = propose(exercise);
  if (!proposal) {
    open.push(exercise);
    continue;
  }
  for (const id of proposal.required) assignments.push({ exercise: exercise.id, deviceType: id, role: 'required', basis: 'regel' });
  for (const id of proposal.optional) assignments.push({ exercise: exercise.id, deviceType: id, role: 'optional', basis: 'regel' });
}
for (const item of assignments) {
  if (!typeIds.has(item.deviceType)) throw new Error(`Unbekannter Gerätetyp ${item.deviceType}`);
}
assignments.sort((a, b) => cmp(a.exercise, b.exercise) || cmp(a.deviceType, b.deviceType));

const mapping =
  JSON.stringify(
    {
      version: types.version,
      hinweis: previous.hinweis,
      assignments: assignments.map(({ exercise, deviceType, role, basis }) =>
        deviceType === undefined ? { exercise, role, basis } : { exercise, deviceType, role, basis },
      ),
    },
    null,
    2,
  ) + '\n';

const lines = [
  '# Gerätetypen: offene Zuordnungen',
  '',
  'Erzeugt von `node tools/geraetetypen/vorschlag.mjs` (#132, ADR 0104), nicht von Hand ändern.',
  '',
  'Für diese Übungen mit Gerät greift keine Regel sicher. Sie bekommen keinen Gerätetyp, bis jemand entscheidet: in',
  '`docs/daten/geraetetypen-uebungen.json` je Typ eine Zeile mit `"basis": "entschieden"` eintragen (oder eine Zeile',
  'ohne `deviceType` mit `"role": "none"`, wenn die Übung keinen Typ braucht) und das Skript neu laufen lassen. Bis',
  'dahin sind sie nur über die Übungen eines Gerätedatensatzes oder eine Anpassung je Gym ausführbar.',
  '',
  `Stand: ${open.length} offen, Fassung ${types.version}.`,
  '',
  '| Übung | Name | Equipment |',
  '|---|---|---|',
  ...open.map((exercise) => `| \`${exercise.id}\` | ${exercise.nameDe.replaceAll('|', '/')} | ${exercise.equipment} |`),
  '',
];
const openText = lines.join('\n');

if (check) {
  const same = readFileSync(MAPPING, 'utf8') === mapping && readFileSync(OPEN, 'utf8') === openText;
  if (!same) {
    console.error('geraetetypen-uebungen.json oder geraetetypen-offen.md ist nicht aktuell: node tools/geraetetypen/vorschlag.mjs');
    process.exit(1);
  }
  console.log(`Zuordnung aktuell: ${assignments.length} Zeilen, ${open.length} offen`);
} else {
  writeFileSync(MAPPING, mapping);
  writeFileSync(OPEN, openText);
  console.log(`${assignments.length} Zuordnungen, ${open.length} offen`);
}

function cmp(a, b) {
  return a < b ? -1 : a > b ? 1 : 0;
}
