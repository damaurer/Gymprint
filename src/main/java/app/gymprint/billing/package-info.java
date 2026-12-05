/**
 * Fachmodul {@code billing}: Abrechnung der KI-Kosten über Stripe (#255, ADR 0112, FA-AI-20).
 *
 * <p>Je Person ein Abrechnungskonto ({@code billing_account}) mit Stripe-Kundennummer, Abo und Zustand; Zahlungsmittel
 * hinterlegt die Person auf den Seiten von Stripe (Checkout, Customer Portal), Gymprint sieht nie Karten- oder
 * Kontodaten. Der Verbrauch aus {@code ai} ({@code AiCostService.daily}) geht je Person und Tag genau einmal als
 * Meter-Event an Stripe ({@code BillingReporter}); die Zahlungsgebühr hängt der Webhook an die Rechnung
 * ({@code StripeWebhookService}, Formel in {@code BillingFees}). Die Sperre des KI-Trainers meldet {@code BillingGate}
 * über {@code ai.service.AiBillingGate}. Hängt von {@code account}, {@code admin}, {@code ai} und {@code retention} ab.
 */
package app.gymprint.billing;
