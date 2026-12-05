import type { PlanExercise, PlanGroupType } from './plan';
import { moveItem } from './plan-exercise';

/**
 * Gruppen von Planübungen (#61, FA-TYPE-10, FA-TYPE-11, ADR 0035). Jede Planübung der Gruppe trägt dieselbe
 * `groupId`, `groupType` und `groupParams`; die Übungen einer Gruppe stehen hintereinander. Die Prüfung entspricht
 * `PlanGroups` auf dem Server.
 */
export const GROUP_TYPES: readonly PlanGroupType[] = ['superset', 'circuit', 'amrap', 'emom'];

/** Parameter einer Gruppe; je Art gilt einer der ersten drei, die Pause nach der Gruppe bei allen. */
export interface GroupParams {
  /** Supersatz und Zirkel: Runden. */
  readonly rounds?: number;
  /** AMRAP: Zeitfenster in Sekunden. */
  readonly timeCapSeconds?: number;
  /** EMOM: Minuten; jede Minute die nächste Übung der Gruppe. */
  readonly minutes?: number;
  /** Pause nach jeder Runde (Supersatz, Zirkel) bzw. nach dem Zeitfenster (AMRAP, EMOM). */
  readonly restAfterSeconds?: number;
}

export type GroupParamKey = keyof GroupParams;

/** Hauptwert je Art mit Grenzen wie auf dem Server. */
export const GROUP_MAIN: Readonly<
  Record<PlanGroupType, { key: GroupParamKey; min: number; max: number }>
> = {
  superset: { key: 'rounds', min: 1, max: 50 },
  circuit: { key: 'rounds', min: 1, max: 50 },
  amrap: { key: 'timeCapSeconds', min: 60, max: 7200 },
  emom: { key: 'minutes', min: 1, max: 120 },
};
export const MAX_REST_AFTER_SECONDS = 3600;

/** Supersatz und Zirkel brauchen mindestens zwei Übungen, AMRAP und EMOM gehen auch mit einer. */
export function minMembers(type: PlanGroupType): number {
  return type === 'superset' || type === 'circuit' ? 2 : 1;
}

export function groupParam(
  params: PlanExercise['groupParams'] | GroupParams | undefined,
  key: GroupParamKey,
): number {
  const value = (params as Record<string, unknown> | undefined)?.[key];
  return typeof value === 'number' ? value : 0;
}

/** Startwerte: Runden = meiste Sätze der Übungen (nichts geht verloren), AMRAP 12 Min., EMOM 10 Min. */
export function defaultGroupParams(
  type: PlanGroupType,
  members: readonly Pick<PlanExercise, 'sets'>[],
): GroupParams {
  switch (type) {
    case 'amrap':
      return { timeCapSeconds: 720 };
    case 'emom':
      return { minutes: 10 };
    default: {
      const rounds = Math.max(1, ...members.map((member) => member.sets.length));
      return { rounds: Math.min(GROUP_MAIN[type].max, rounds), restAfterSeconds: 90 };
    }
  }
}

/** Parameter auf die Art zuschneiden: nur ihr Hauptwert (begrenzt) und die Pause nach der Gruppe. */
export function shapeGroupParams(type: PlanGroupType, params: GroupParams): GroupParams {
  const main = GROUP_MAIN[type];
  const value = groupParam(params, main.key) || groupParam(defaultGroupParams(type, []), main.key);
  const shaped: Record<string, number> = {
    [main.key]: Math.round(Math.max(main.min, Math.min(main.max, value))),
  };
  const rest = params.restAfterSeconds;
  if (rest !== undefined && rest > 0)
    shaped['restAfterSeconds'] = Math.round(Math.min(MAX_REST_AFTER_SECONDS, rest));
  return shaped as GroupParams;
}

/** Ein Abschnitt der Planliste: eine Übung ohne Gruppe oder eine Gruppe mit ihren Übungen (mit Index im Plan). */
export type PlanBlock =
  | { readonly kind: 'single'; readonly exercise: PlanExercise; readonly index: number }
  | {
      readonly kind: 'group';
      readonly groupId: string;
      readonly type: PlanGroupType;
      readonly params: GroupParams;
      readonly members: readonly { readonly exercise: PlanExercise; readonly index: number }[];
    };

export function planBlocks(exercises: readonly PlanExercise[]): PlanBlock[] {
  const blocks: PlanBlock[] = [];
  exercises.forEach((exercise, index) => {
    const last = blocks.at(-1);
    if (!exercise.groupId) {
      blocks.push({ kind: 'single', exercise, index });
    } else if (last?.kind === 'group' && last.groupId === exercise.groupId) {
      (last.members as { exercise: PlanExercise; index: number }[]).push({ exercise, index });
    } else {
      blocks.push({
        kind: 'group',
        groupId: exercise.groupId,
        type: exercise.groupType ?? 'superset',
        params: (exercise.groupParams ?? {}) as GroupParams,
        members: [{ exercise, index }],
      });
    }
  });
  return blocks;
}

/** Wie `PlanGroups.consistent` auf dem Server: gleiche Gruppe = gleiche Art und Parameter, hintereinander. */
export function groupsConsistent(exercises: readonly PlanExercise[]): boolean {
  const closed = new Set<string>();
  let previous: PlanExercise | undefined;
  for (const exercise of exercises) {
    if (previous?.groupId && previous.groupId !== exercise.groupId) closed.add(previous.groupId);
    if (exercise.groupId) {
      if (closed.has(exercise.groupId)) return false;
      if (
        previous?.groupId === exercise.groupId &&
        (previous.groupType !== exercise.groupType ||
          JSON.stringify(sorted(previous.groupParams)) !==
            JSON.stringify(sorted(exercise.groupParams)))
      )
        return false;
    }
    previous = exercise;
  }
  return true;
}

function sorted(params: object | undefined): object | undefined {
  if (!params) return params;
  return Object.fromEntries(Object.entries(params).sort(([a], [b]) => a.localeCompare(b)));
}

function join(
  exercise: PlanExercise,
  groupId: string,
  type: PlanGroupType,
  params: GroupParams,
): PlanExercise {
  return { ...exercise, groupId, groupType: type, groupParams: { ...params } };
}

/** Planübung ohne Gruppe; Sätze und alles andere bleiben. */
export function withoutGroup(exercise: PlanExercise): PlanExercise {
  const next = { ...exercise };
  delete (next as { groupId?: unknown }).groupId;
  delete (next as { groupType?: unknown }).groupType;
  delete (next as { groupParams?: unknown }).groupParams;
  return next;
}

/**
 * Fasst die gewählten Übungen zu einer neuen Gruppe zusammen. Sie rücken in ihrer Reihenfolge an die Stelle der
 * ersten gewählten (bzw. hinter eine Gruppe, die dort stehen bleibt); aus bisherigen Gruppen treten sie aus.
 */
export function groupExercises(
  exercises: readonly PlanExercise[],
  ids: readonly string[],
  type: PlanGroupType,
  groupId: string = crypto.randomUUID(),
): { exercises: PlanExercise[]; groupId: string } {
  const chosen = exercises.filter((exercise) => ids.includes(exercise.id));
  if (chosen.length === 0) return { exercises: exercises.slice(), groupId };
  const params = shapeGroupParams(type, defaultGroupParams(type, chosen));
  const first = exercises.findIndex((exercise) => ids.includes(exercise.id));
  const rest = exercises.filter((exercise) => !ids.includes(exercise.id));
  let at = exercises.slice(0, first).filter((exercise) => !ids.includes(exercise.id)).length;
  // Nicht mitten in eine verbleibende Gruppe einfügen, sonst wäre sie getrennt
  while (
    at > 0 &&
    at < rest.length &&
    rest[at - 1]!.groupId &&
    rest[at - 1]!.groupId === rest[at]!.groupId
  )
    at++;
  return {
    exercises: [
      ...rest.slice(0, at),
      ...chosen.map((exercise) => join(exercise, groupId, type, params)),
      ...rest.slice(at),
    ],
    groupId,
  };
}

/** Löst eine Gruppe auf; ihre Übungen bleiben mit allen Sätzen an ihrer Stelle. */
export function dissolveGroup(exercises: readonly PlanExercise[], groupId: string): PlanExercise[] {
  return exercises.map((exercise) =>
    exercise.groupId === groupId ? withoutGroup(exercise) : exercise,
  );
}

/** Ändert Art und Parameter einer Gruppe in allen ihren Übungen. */
export function configureGroup(
  exercises: readonly PlanExercise[],
  groupId: string,
  type: PlanGroupType,
  params: GroupParams,
): PlanExercise[] {
  const shaped = shapeGroupParams(type, params);
  return exercises.map((exercise) =>
    exercise.groupId === groupId ? join(exercise, groupId, type, shaped) : exercise,
  );
}

/** Ergebnis eines Tastaturschritts: neue Liste, neue Position und was passiert ist. */
export interface StepResult {
  readonly exercises: PlanExercise[];
  readonly index: number;
  readonly change: 'moved' | 'joined' | 'left' | 'none';
  /** Gruppe, in die die Übung eingetreten bzw. aus der sie ausgetreten ist. */
  readonly groupId?: string;
}

/**
 * Ein Schritt per Tastatur (Alt+↑/↓ bzw. Pfeiltasten am Ziehgriff). An der Grenze einer Gruppe tritt die Übung erst
 * aus ihr aus bzw. in die benachbarte Gruppe ein, ohne die Stelle zu wechseln; sonst tauscht sie mit dem Nachbarn.
 * So lässt sich innerhalb und zwischen Gruppen sortieren.
 */
export function stepExercise(
  exercises: readonly PlanExercise[],
  index: number,
  delta: -1 | 1,
): StepResult {
  const list = exercises.slice();
  const item = list[index];
  if (!item) return { exercises: list, index, change: 'none' };
  const neighbour = list[index + delta];
  if (item.groupId && neighbour?.groupId !== item.groupId) {
    list[index] = withoutGroup(item);
    return { exercises: list, index, change: 'left', groupId: item.groupId };
  }
  if (!neighbour) return { exercises: list, index, change: 'none' };
  if (!item.groupId && neighbour.groupId) {
    list[index] = join(
      item,
      neighbour.groupId,
      neighbour.groupType ?? 'superset',
      (neighbour.groupParams ?? {}) as GroupParams,
    );
    return { exercises: list, index, change: 'joined', groupId: neighbour.groupId };
  }
  return { exercises: moveItem(list, index, index + delta), index: index + delta, change: 'moved' };
}

/**
 * Nach dem Ziehen an eine neue Stelle: Steht die Übung zwischen zwei Übungen derselben Gruppe, gehört sie dazu; bleibt
 * sie neben ihrer eigenen Gruppe, bleibt sie darin; sonst steht sie ohne Gruppe.
 */
export function dropExercise(
  exercises: readonly PlanExercise[],
  from: number,
  to: number,
): PlanExercise[] {
  const list = moveItem(exercises, from, to);
  const index = Math.max(0, Math.min(list.length - 1, to));
  const item = list[index];
  if (!item) return list;
  const before = list[index - 1];
  const after = list[index + 1];
  if (before?.groupId && before.groupId === after?.groupId) {
    list[index] =
      item.groupId === before.groupId
        ? item
        : join(
            item,
            before.groupId,
            before.groupType ?? 'superset',
            (before.groupParams ?? {}) as GroupParams,
          );
  } else if (
    !item.groupId ||
    (before?.groupId !== item.groupId && after?.groupId !== item.groupId)
  ) {
    list[index] = withoutGroup(item);
  }
  return list;
}

/** Verschiebt eine ganze Gruppe um einen Abschnitt (Übung oder Gruppe) nach oben oder unten. */
export function moveGroup(
  exercises: readonly PlanExercise[],
  groupId: string,
  delta: -1 | 1,
): PlanExercise[] {
  const blocks = planBlocks(exercises);
  const at = blocks.findIndex((block) => block.kind === 'group' && block.groupId === groupId);
  const target = at + delta;
  if (at < 0 || target < 0 || target >= blocks.length) return exercises.slice();
  const reordered = blocks.slice();
  [reordered[at], reordered[target]] = [reordered[target]!, reordered[at]!];
  return reordered.flatMap((block) =>
    block.kind === 'single' ? [block.exercise] : block.members.map((member) => member.exercise),
  );
}
