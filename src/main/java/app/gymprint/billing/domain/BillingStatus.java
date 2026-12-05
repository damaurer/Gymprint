package app.gymprint.billing.domain;

import app.gymprint.exercise.domain.WireValue;

/** Zustand des Abrechnungskontos (#255, ADR 0112). */
public enum BillingStatus implements WireValue {
    /** Noch kein Zahlungsmittel hinterlegt. */
    NONE,
    /** Zahlungsmittel und Abo bestehen. */
    ACTIVE,
    /** Rechnung nach dem letzten Einzugsversuch offen: KI-Trainer gesperrt, bis sie bezahlt ist. */
    OVERDUE,
    /** Abo beendet (in Stripe gekündigt); ein neues Zahlungsmittel startet ein neues Abo. */
    CANCELED,
}
