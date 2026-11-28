/**
 * Erstgespräch im Client (#112, docs/02 §3.7.14, ADR 0085): Stand vom Server (`/api/ai/onboarding`, ADR 0084) und
 * reine Regeln für die Oberfläche. Das Gespräch geht nur online; den Verlauf liefert der Stand selbst, nicht der
 * Spiegel. Feldnamen und Werte wie `OnboardingField` und `OnboardingExtraction` auf dem Server.
 */

export const ONBOARDING_FIELDS = [
  'goal',
  'secondary_goal',
  'experience',
  'training_years',
  'days_per_week',
  'preferred_days',
  'session_minutes',
  'gym',
  'location_detection',
  'limitations',
  'preferences',
  'exclusions',
  'auto_update',
  'notes',
] as const;
export type OnboardingFieldName = (typeof ONBOARDING_FIELDS)[number];

/** Pflichtangaben für den ersten Plan (FA-ONB-04). */
export const REQUIRED_FIELDS: readonly OnboardingFieldName[] = [
  'goal',
  'experience',
  'days_per_week',
  'session_minutes',
];

export const WEEKDAY_NAMES = [
  'monday',
  'tuesday',
  'wednesday',
  'thursday',
  'friday',
  'saturday',
  'sunday',
] as const;

/** Grenzen wie `OnboardingExtraction` (Tage, Dauer, Jahre). */
export const ONBOARDING_LIMITS = {
  days: { min: 1, max: 7 },
  minutes: { min: 10, max: 300 },
  years: { min: 0, max: 80 },
} as const;

export type OnboardingStatus = 'running' | 'summary' | 'confirmed' | 'cancelled';
export type FieldStatus =
  'missing' | 'recognized' | 'uncertain' | 'confirmed' | 'assumed' | 'consent_needed';

export interface OnboardingChip {
  readonly label: string;
  readonly value: string;
}

/** Offene Frage: `field`, `confirm`, `contradiction`, `consent`, `gym_choice`, `changes`, `summary` oder `open`. */
export interface OnboardingQuestion {
  readonly kind: string;
  readonly field: string | null;
  readonly chips: readonly OnboardingChip[];
}

export interface OnboardingFieldState {
  readonly field: OnboardingFieldName;
  readonly required: boolean;
  readonly status: FieldStatus;
  readonly value: unknown;
  readonly confidence: number | null;
  readonly quote: string | null;
}

export interface OnboardingMessage {
  readonly id: string;
  readonly role: 'user' | 'assistant';
  readonly content: string;
  readonly sentAt: string;
  readonly status: 'streaming' | 'done' | 'error';
  readonly errorKey: string | null;
  readonly runId: string | null;
}

export interface Onboarding {
  readonly id: string;
  readonly conversationId: string;
  readonly status: OnboardingStatus;
  readonly repeated: boolean;
  readonly questions: number;
  /** Schätzung des Servers aus offenen Feldern („Noch etwa 3 Fragen“). */
  readonly remaining: number;
  readonly pending: OnboardingQuestion | null;
  readonly fields: readonly OnboardingFieldState[];
  /** Felder mit Annahme. */
  readonly assumptions: readonly string[];
  /** Einwilligung im Gespräch: `null`, `open`, `granted`, `declined`. */
  readonly consent: string | null;
  readonly working: boolean;
  readonly proposalId: string | null;
  readonly startedAt: string;
  readonly endedAt: string | null;
  readonly messages: readonly OnboardingMessage[];
}

/** Wert eines bekannten Felds; sonst `undefined`. */
export function known(onboarding: Onboarding | null, field: OnboardingFieldName): unknown {
  const entry = onboarding?.fields.find((candidate) => candidate.field === field);
  if (!entry || !isKnown(entry)) return undefined;
  return entry.value ?? undefined;
}

export function isKnown(entry: OnboardingFieldState): boolean {
  return (
    (entry.status === 'recognized' || entry.status === 'confirmed' || entry.status === 'assumed') &&
    entry.value !== null &&
    entry.value !== undefined
  );
}

/** Erkannte Felder in fester Reihenfolge (Spalte „Was ich bisher weiß“, „Verstanden: …“). */
export function recognized(onboarding: Onboarding | null): OnboardingFieldState[] {
  if (!onboarding) return [];
  return ONBOARDING_FIELDS.map((name) => onboarding.fields.find((entry) => entry.field === name))
    .filter((entry): entry is OnboardingFieldState => !!entry)
    .filter((entry) => isKnown(entry) || entry.status === 'uncertain');
}

/**
 * Felder, die eine Antwort neu erkannt oder geändert hat („Verstanden: Muskelaufbau · Rücken, Schultern“): Vergleich
 * der Stände vor und nach dem Lauf. Unveränderte und vorbelegte Felder zählen nicht.
 */
export function understoodFields(
  before: Onboarding | null,
  after: Onboarding | null,
): OnboardingFieldName[] {
  if (!after) return [];
  return recognized(after)
    .filter((entry) => {
      const previous = before?.fields.find((candidate) => candidate.field === entry.field);
      return (
        !previous ||
        previous.status !== entry.status ||
        JSON.stringify(previous.value) !== JSON.stringify(entry.value)
      );
    })
    .map((entry) => entry.field);
}

/** Gruppen der Zusammenfassung (FA-ONB-08) in der Reihenfolge des Artboards. */
export const SUMMARY_GROUPS: readonly {
  readonly key: 'goal' | 'availability' | 'gym' | 'limitations' | 'preferences' | 'notes';
  readonly fields: readonly OnboardingFieldName[];
}[] = [
  { key: 'goal', fields: ['goal', 'secondary_goal', 'experience', 'training_years'] },
  { key: 'availability', fields: ['days_per_week', 'session_minutes', 'preferred_days'] },
  { key: 'gym', fields: ['gym', 'location_detection', 'auto_update'] },
  { key: 'limitations', fields: ['limitations'] },
  { key: 'preferences', fields: ['preferences', 'exclusions'] },
  { key: 'notes', fields: ['notes'] },
];

/** Übersetzer für {@link fieldText} (Tests geben einen eigenen). */
export type Translate = (key: string, params?: Record<string, unknown>) => string;

/** Wert eines Felds als Text; Schlüssel unter `onboarding.value.*` bzw. dem Bereich `profile`. */
export function fieldText(field: OnboardingFieldName, value: unknown, t: Translate): string {
  if (value === null || value === undefined) return t('onboarding.value.none');
  switch (field) {
    case 'goal':
    case 'secondary_goal':
      return t(`profile.goal.value.${String(value)}`);
    case 'experience':
      return t(`profile.experience.value.${String(value)}`);
    case 'training_years':
      return t('onboarding.value.years', { count: value });
    case 'days_per_week':
      return t('onboarding.value.days', { count: value });
    case 'session_minutes':
      return t('onboarding.value.minutes', { count: value });
    case 'preferred_days':
      return strings(value)
        .map((day) => t(`onboarding.value.weekday.${day}`))
        .join(', ');
    case 'location_detection':
    case 'auto_update':
      return t(value === true ? 'onboarding.value.yes' : 'onboarding.value.no');
    case 'gym': {
      const gym = record(value);
      if (gym['kind'] === 'none') return t('onboarding.value.gymNone');
      if (gym['kind'] === 'choice') return t('onboarding.value.gymChoice');
      if (typeof gym['name'] === 'string' && gym['name']) return gym['name'];
      return t(gym['kind'] === 'provider' ? 'onboarding.value.provider' : 'onboarding.value.gym');
    }
    case 'limitations': {
      const limitation = record(value);
      const parts = [
        ...strings(limitation['bodyAreas']).map((area) => t(`profile.limitations.area.${area}`)),
        ...strings(limitation['avoidedMovements']).map((movement) =>
          t(`profile.limitations.movement.${movement}`),
        ),
      ];
      if (typeof limitation['note'] === 'string' && limitation['note'])
        parts.push(limitation['note']);
      return parts.length ? parts.join(', ') : t('onboarding.value.none');
    }
    case 'preferences': {
      const preferences = record(value);
      const parts: string[] = [];
      const favorites = names(preferences['favorites']);
      const disliked = names(preferences['disliked']);
      if (favorites.length)
        parts.push(t('onboarding.value.favorites', { names: favorites.join(', ') }));
      if (disliked.length)
        parts.push(t('onboarding.value.disliked', { names: disliked.join(', ') }));
      const open = strings(preferences['unresolved']);
      if (open.length) parts.push(open.join(', '));
      return parts.length ? parts.join(' · ') : t('onboarding.value.none');
    }
    case 'exclusions': {
      const exclusions = Array.isArray(value) ? { exercises: value } : record(value);
      const all = [...names(exclusions['exercises']), ...strings(exclusions['unresolved'])];
      return all.length ? all.join(', ') : t('onboarding.value.none');
    }
    case 'notes':
      return strings(value).join(' · ') || t('onboarding.value.none');
  }
}

/** Kurzform für „Verstanden: …“ (mehrere Werte mit „·“). */
export function understoodText(
  onboarding: Onboarding | null,
  fields: readonly OnboardingFieldName[],
  t: Translate,
): string {
  if (!onboarding) return '';
  return fields
    .map((name) => onboarding.fields.find((entry) => entry.field === name))
    .filter((entry): entry is OnboardingFieldState => !!entry && isKnown(entry))
    .map((entry) => fieldText(entry.field, entry.value, t))
    .join(' · ');
}

/** Namen von Übungen aus `{id, name}` oder Text. */
function names(value: unknown): string[] {
  if (!Array.isArray(value)) return [];
  return value
    .map((item) =>
      typeof item === 'string'
        ? item
        : item && typeof item === 'object' && typeof (item as { name?: unknown }).name === 'string'
          ? (item as { name: string }).name
          : '',
    )
    .filter((name) => name.length > 0);
}

export function strings(value: unknown): string[] {
  return Array.isArray(value)
    ? value.filter((item): item is string => typeof item === 'string')
    : [];
}

export function record(value: unknown): Record<string, unknown> {
  return value && typeof value === 'object' && !Array.isArray(value)
    ? (value as Record<string, unknown>)
    : {};
}

/** Wert eines Antwortvorschlags für „Reicht so, erstell den Plan“ (`OnboardingRules.ENOUGH`). */
export const ENOUGH_CHIP = 'enough';
/** Antwortvorschläge der Einwilligungsfrage (`OnboardingState.Turn`). */
export const CONSENT_CHIPS: readonly string[] = ['consent_granted', 'consent_declined'];

/**
 * Erkennt „Reicht so“ im Text, bevor er gesendet wird (FA-ONB-07); der Server erkennt es auch selbst, so geht es aber
 * ohne Lauf sofort zur Zusammenfassung.
 */
export function isEnough(text: string): boolean {
  const normalized = text
    .toLowerCase()
    .normalize('NFD')
    .replace(/[̀-ͯ]/g, '')
    .replace(/[^a-z ]/g, ' ')
    .replace(/\s+/g, ' ')
    .trim();
  return /^(das )?reicht( so| jetzt| mir)?( erstell( mir)? (den|einen|meinen) plan)?$|^(that s )?enough( create (the|my) plan)?$|^erstell (mir )?(jetzt )?(den|einen|meinen) plan$|^create (the|my) plan( now)?$/.test(
    normalized,
  );
}

/**
 * Ob die Pflichtangaben für den ersten Plan im Profil stehen (dann statt des Gesprächs direkt Gym bestätigen und
 * Vorschlag, #107).
 */
export function profileComplete(
  profile: {
    readonly mainGoal: string | null;
    readonly experience: string | null;
    readonly daysPerWeek: number | null;
    readonly sessionMinutes: number | null;
  } | null,
): boolean {
  return (
    !!profile &&
    profile.mainGoal !== null &&
    profile.experience !== null &&
    profile.daysPerWeek !== null &&
    profile.sessionMinutes !== null
  );
}
