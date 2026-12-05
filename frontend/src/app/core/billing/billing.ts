/**
 * Abrechnung der KI-Kosten über Stripe (#255, ADR 0112): Zustand vom Server (`GET /api/billing`) und die Regel, was die
 * Einstellungen und der Chat zeigen. Zahlungsmitteldaten gibt es im Client nie, nur Zustand und Beträge in Cent.
 */
export type BillingStatusValue = 'none' | 'active' | 'overdue' | 'canceled';

export interface BillingStatus {
  /** Abrechnung an; aus = kein Abschnitt. */
  readonly enabled: boolean;
  /** Kosten werden heute weitergegeben; `false` = „Kosten übernimmt der Betreiber“. */
  readonly passThrough: boolean;
  readonly status: BillingStatusValue;
  readonly termsVersion: number;
  readonly termsAccepted: boolean;
  readonly lastPaidAt: string | null;
  readonly lastPaidCents: number | null;
  readonly openCents: number;
  readonly minimumCents: number;
  readonly currency: string;
}

/** Was der Abschnitt „Abrechnung“ zeigt. */
export type BillingView =
  /** Abrechnung aus: nichts zeigen. */
  | 'hidden'
  /** Betreiber trägt die Kosten. */
  | 'operator'
  /** Zahlungsmittel hinterlegen (noch keins oder Abo beendet). */
  | 'setup'
  /** Alles in Ordnung: Zahlungen verwalten. */
  | 'active'
  /** Rechnung offen: KI-Trainer gesperrt, Zahlungen verwalten. */
  | 'overdue';

export function billingView(status: BillingStatus | null): BillingView {
  if (!status?.enabled) return 'hidden';
  if (!status.passThrough) return 'operator';
  if (status.status === 'overdue') return 'overdue';
  if (status.status === 'active') return 'active';
  return 'setup';
}

/** Gründe der Sperre des KI-Trainers durch die Abrechnung (`AiUnavailableException.Reason`). */
export const BILLING_REASONS: readonly string[] = ['payment_required', 'payment_overdue'];

/** Ziel des Hinweises im Chat. */
export const BILLING_ROUTE = '/settings/ai-usage';
