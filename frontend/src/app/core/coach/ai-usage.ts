/**
 * KI-Kosten der Person (#254, ADR 0110, FA-AI-19): Antwort von `GET /api/ai/usage`. Beträge in Millionstel der Währung
 * (Kosten beim Anbieter, Standard USD), Monate als `YYYY-MM` in der Zeitzone der Person.
 */
export interface AiUsageTokens {
  readonly input: number;
  readonly cacheWrite: number;
  readonly cacheRead: number;
  readonly output: number;
}

export interface AiUsageMonth {
  readonly month: string;
  readonly costMicros: number;
  readonly calls: number;
  /** Aufrufe ohne Preis in der Konfiguration: Kosten teilweise unbekannt. */
  readonly unpricedCalls: number;
  readonly tokens: AiUsageTokens;
}

/** Art des Verbrauchs wie `AiUsageKind` auf dem Server. */
export type AiUsageKind =
  | 'chat'
  | 'plan'
  | 'voice'
  | 'equipment_photo'
  | 'food_photo'
  | 'web_search'
  | 'background'
  | 'admin';

export const AI_USAGE_KINDS: readonly AiUsageKind[] = [
  'chat',
  'plan',
  'voice',
  'equipment_photo',
  'food_photo',
  'web_search',
  'background',
  'admin',
];

export interface AiUsageKindSum {
  readonly kind: AiUsageKind;
  readonly costMicros: number;
  readonly calls: number;
  readonly unpricedCalls: number;
}

export interface AiUsageOverview {
  readonly currency: string;
  /** Letzter Monat des Zeitraums, zu dem `kinds` gehört. */
  readonly month: string;
  /** Älteste zuerst, auch Monate ohne Verbrauch. */
  readonly months: readonly AiUsageMonth[];
  readonly kinds: readonly AiUsageKindSum[];
  readonly today: { readonly runs: number; readonly quota: number | null };
  readonly generatedAt: string;
}

/** Stand für die Anzeige: frisch vom Server oder der zuletzt geladene (offline). */
export interface AiUsageState {
  readonly overview: AiUsageOverview;
  readonly stale: boolean;
}

/** Monat aus `YYYY-MM` als Datum (Monatsmitte, damit keine Zeitzone den Monat verschiebt). */
export function monthDate(month: string): Date {
  const [year, value] = month.split('-').map(Number);
  return new Date(Date.UTC(year, value - 1, 15));
}

/** Der Monat des Zeitraums, zu dem `kinds` gehört; `undefined`, wenn er fehlt. */
export function currentMonth(overview: AiUsageOverview): AiUsageMonth | undefined {
  return overview.months.find((month) => month.month === overview.month);
}

/** Anteil einer Art an den Kosten des Monats in Prozent (0 bis 100), ohne Kosten 0. */
export function share(kind: AiUsageKindSum, overview: AiUsageOverview): number {
  const total = overview.kinds.reduce((sum, entry) => sum + entry.costMicros, 0);
  return total > 0 ? Math.round((kind.costMicros / total) * 100) : 0;
}
