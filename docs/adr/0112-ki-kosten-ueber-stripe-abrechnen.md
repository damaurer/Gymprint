# ADR 0112: KI-Kosten über Stripe abrechnen

- Status: angenommen
- Datum: 05.12.2026
- Aufgabe: #255 (nachträglich ergänzt, nicht im Fahrplan #2)
- Anforderungen: FA-AI-20 (neu) · FA-AI-19 · TNFA-05 · TNFA-06
- Bezug: ADR 0069 (KI-Grundlagen, `AiAccessGuard`) · ADR 0096 (ausgehender Proxy) · ADR 0098 (Aufbewahrung) · ADR 0110 (Kosten je Person) · ADR 0019 (Administration) · ADR 0027 (Datenauskunft, Kontolöschung)

## Kontext

Seit #254 (ADR 0110) kennt Gymprint die KI-Kosten je Person und Tag in USD. Maurer möchte sie als reine Kostenumlage ohne Gewinn an die Mitglieder weitergeben, ohne selbst etwas tun zu müssen. Die Mitglieder hinterlegen einmal ein Zahlungsmittel, danach zieht Stripe monatlich ein. Die Stripe-Gebühren tragen die Mitglieder. Für einzelne Mitglieder soll der Betreiber die Kosten weiter selbst tragen können. Das Stripe-Konto läuft auf Maurer als Privatperson; Quittungen weisen keine Umsatzsteuer aus (Entscheidung 02.12.2026).

## Entscheidung

### Modul `billing` und Stripe-Anbindung

- Neues Modul `app.gymprint.billing`. Es liest Kosten nur über `AiCostService.daily` und die Zeitzone über `AiCostService.zoneOf`. Die Sperre des KI-Trainers erreicht `ai` über die Schnittstelle `AiBillingGate` (in `ai`, umgesetzt von `BillingGate` in `billing`), damit kein Zyklus zwischen den Modulen entsteht.
- **Eigener schlanker Client `StripeClient` statt `com.stripe:stripe-java`.** Abweichung von der Empfehlung im Issue: Das SDK bringt einen eigenen HTTP-Client mit und umgeht damit `OutboundHttp.external()` (ArchUnit `OUTBOUND_HTTP_ONLY_THROUGH_OUTBOUND_HTTP`, ausgehender Proxy nach ADR 0096). Gebraucht werden nur elf Aufrufe (Kunde, Checkout, Portal, Setup Intent, Standard-Zahlungsmittel, Abo anlegen und kündigen, Meter-Event, Rechnungsposition, Zahlung mit Balance Transaction). Der Client sendet Formular-Parameter, die API-Version ist fest (`2025-03-31.basil`, Kopfzeile `Stripe-Version`), jede schreibende Anfrage trägt einen `Idempotency-Key`. Fehler werden zu `StripeException` mit Status, ohne Antwortkörper im Log.
- Freigabeliste: `api.stripe.com` und `www.ecb.europa.eu` in `deploy/egress/allowlist.txt`.

### Einrichten durch die Person

- Einstellungen → KI-Trainer → Verbrauch (`/settings/ai-usage`), Abschnitt „Abrechnung“ (`gp-billing-settings`). Die Person bestätigt die Kostenumlage (Betrag = KI-Kosten ohne Aufschlag plus Zahlungsgebühr, monatlich, Sperre nur des KI-Trainers bei offener Rechnung, Zahlung über Stripe). `POST /api/billing/checkout` mit der Fassung der Bedingungen (`gymprint.billing.terms-version`, sonst 400 `error.billing.termsOutdated`) legt bei Bedarf den Stripe-Kunden an (nur E-Mail und interne Kontonummer in `metadata`) und liefert die Adresse von Stripe Checkout im Modus `setup` (Karte, SEPA-Lastschrift, PayPal). Die ganze Seite wechselt zu Stripe (kein Einbetten, `OPEN_STRIPE`), danach zurück mit `?billing=done`.
- Webhook `checkout.session.completed`: Zahlungsmittel des Setup Intents wird Standard, dann entsteht das Abo mit dem nutzungsbasierten Preis (`GYMPRINT_STRIPE_PRICE_ID`, 1 Einheit = 1 Cent) und Abrechnung am Monatsersten (`billing_cycle_anchor_config[day_of_month]=1`).
- „Zahlungen verwalten“ öffnet das Customer Portal (`POST /api/billing/portal`). Zahlungsmittel, Quittungen und Rechnungen bleiben bei Stripe; Gymprint speichert keine Zahlungsmitteldaten, nur die Art der letzten Zahlung für die Gebührenformel.

### Verbrauch melden

- `BillingReporter` (ShedLock `billing-report`, stündlich, `GYMPRINT_BILLING_REPORT_CRON`) legt je Person mit Abo und abgeschlossenem Tag (Zeitzone der Person) genau eine Meldung in `billing_usage_report` an (Schlüssel Person + Tag), rechnet USD mit dem EZB-Referenzkurs des Verbrauchstags in Euro um (Kurs gespeichert; fehlt er, höchstens sieben Tage zurück, z. B. Wochenende) und sendet danach das Meter-Event. Der `identifier` ist eine aus Person und Tag abgeleitete UUID (`BillingReporter.identifier`), eine Wiederholung nach einem Fehler zählt bei Stripe nicht doppelt.
- Bruchteile unter einem Cent wandern in den nächsten Tag (`carry_micros`), sodass über die Monate nichts verloren geht und nichts aufgerundet wird.
- Kurse holt `EcbRates` aus `eurofxref-hist-90d.xml` (DTD verboten), höchstens einmal je Stunde, wenn ein Kurs fehlt; Tabelle `exchange_rate`.
- An Stripe gehen nur Kundennummer, Betrag in Cent, Schlüssel und Zeitpunkt, nie Inhalte, Zwecke oder Trainingsdaten (TNFA-05).
- **Zeitpunkt des Meter-Events ist der Meldezeitpunkt, nicht der Verbrauchstag.** Stripe ordnet Ereignisse dem Abrechnungszeitraum ihres Zeitstempels zu, und am Monatsersten ist die Rechnung des Vormonats schon erstellt. Der letzte Tag eines Monats erscheint deshalb auf der Rechnung des Folgemonats. Das ist für eine Umlage ohne Fristen unerheblich und vermeidet Ereignisse in bereits abgeschlossenen Zeiträumen.

### Gebühren, Mindestbetrag und Ausgleich

- Webhook `invoice.created` (Entwurf, vor der Finalisierung): KI-Kosten K = Zwischensumme der Rechnung (Verbrauch, Übertrag, Ausgleich). Darauf die Position „Zahlungsgebühr“ nach `Brutto = ⌈(K + fest) / (1 − (prozentual + 0,7) / 100)⌉` (Cent, `BillingFees`) für die Art des Standard-Zahlungsmittels. Die Quittung zeigt so KI-Kosten und Gebühr getrennt.
- Sätze in `gymprint.billing.fees` (Stand 05.12.2026): Karte 1,5 % + 0,25 €, SEPA-Lastschrift 0,35 €, PayPal 3,19 % + 0,49 € (Stripe 0,2 % + 0,10 € plus PayPal 2,99 % + 0,39 €), Billing 0,7 %. Unbekannte Arten rechnen wie Karte.
- Das Beispiel im Issue für SEPA (2,87 €) ist ein Rundungsfehler: (2,50 + 0,35) / 0,993 = 2,8701…, aufgerundet **2,88 €**. Mit 2,87 € blieben nach Gebühren 2,4998 € übrig; der Test `BillingFeesTest` hält 2,88 € fest. Das Kartenbeispiel (2,82 €) stimmt.
- Mindestbetrag `minimum-amount` (5,00 €): Liegt das Brutto darunter, kommt auf die aktuelle Rechnung eine Gegenposition −K (Rechnung 0 €, nichts eingezogen) und als offene Position +K „Übertrag aus dem Vormonat“ auf die nächste. Höchstens `max-deferred-months` (2) Mal in Folge, also wird spätestens im dritten Monat eingezogen.
- Webhook `invoice.paid`: tatsächliche Gebühr aus der Balance Transaction der Zahlung plus 0,7 % Billing-Gebühr; die Abweichung zur berechneten Gebühr geht als Position „Ausgleich Zahlungsgebühr“ (Gutschrift oder Nachbelastung) in die nächste Rechnung. Über die Monate bleiben so genau die KI-Kosten übrig (Test in `BillingIT`).
- Alle Positionen tragen Idempotenzschlüssel aus der Rechnungsnummer (`fee-`, `defer-out-`, `defer-in-`, `adjust-`); jedes Ereignis wird über `billing_webhook_event` genau einmal verarbeitet (in derselben Transaktion wie seine Wirkung).

### Sperre und Freigabe

- `AiAccessGuard` fragt nach den bisherigen Prüfungen `AiBillingGate.blocked`. Gesperrt ist nur der KI-Trainer, alle anderen Funktionen bleiben nutzbar: ohne Abo bei Kostenweitergabe Grund `payment_required`, nach dem letzten fehlgeschlagenen Versuch (`invoice.payment_failed` mit leerem `next_payment_attempt`) `payment_overdue`. `invoice.paid` gibt sofort frei. Ist die Abrechnung aus (`GYMPRINT_BILLING_ENABLED=false`, Vorgabe), sperrt nichts.
- Der Chat zeigt bei diesen Gründen einen eigenen Hinweis mit Link zur Abrechnung und meldet „Aktion nötig“ an der KI-Schaltfläche (`requireAction('billing')`).
- Überfällige Rechnungen zählen als offene Punkte der Administration (`AiAdminArea.openItems`); Stripe schickt die Mahnungen selbst (Smart Retries).

### Kostenweitergabe aussetzen

- Zeiträume, in denen der Betreiber die Kosten trägt, stehen in `billing_exemption` (Beginn, optional Ende, Tage in der Zone der Person). Standard für neue Mitglieder: `GYMPRINT_BILLING_PASS_THROUGH_DEFAULT` (Vorgabe `true` = weitergeben; `false` legt beim ersten Kontakt einen offenen Zeitraum an).
- Administration → KI-Konfiguration → „Abrechnung der KI-Kosten“ (`gp-admin-billing`, `GET /api/admin/billing`, `PUT /api/admin/billing/members/{id}/pass-through`): je Mitglied Name, E-Mail, Weitergabe, Zahlungsstatus, letzter Einzug und offener Betrag, Überfällige zuerst. Wirkung ab einem Tag (30 Tage zurück bis ein Jahr voraus); beim Aussetzen wird bis dahin angefallener Verbrauch noch abgerechnet oder auf Wunsch verworfen (`discarded`). Jede Änderung protokolliert `AdminAuditService` (`billing.pass-through.suspended`/`resumed`, nur Verweis und Datum).
- Tage im Zeitraum werden `exempt` und nicht gemeldet; die Erfassung aus #254 läuft weiter.
- **Abweichung: Das Stripe-Abo wird beim Aussetzen nicht pausiert.** Ohne Meldungen ist die Rechnung 0 € und Stripe zieht nichts ein; das Zahlungsmittel bleibt erhalten, ohne dass Gymprint Pausen und Wiederaufnahmen mit Stripe abgleichen muss. Eine Rechnung über 0 € erzeugt keine Gebühr und keine Position.

### Webhook-Endpunkt

- **Abweichung:** `POST /api/public/billing/stripe/webhook` statt `/api/billing/stripe/webhook`. Unter `/api/public/**` gilt keine Einwilligungsprüfung (ADR 0020) und keine Anmeldung; die Prüfung übernimmt die Signatur (`StripeSignature`, HMAC-SHA256 mit `GYMPRINT_STRIPE_WEBHOOK_SECRET`, 5 Minuten Toleranz, sonst 400 `error.billing.signature`). CSRF ist nur für diesen Pfad ausgenommen, Ratenbegrenzung `stripe-webhook` je IP.

### Datenauskunft, Kontolöschung und Aufbewahrung

- `BillingDataContributor` (Abschnitt `billing`, Reihenfolge `BILLING`, vor `COACH`): Export von Konto, Zeiträumen, Meldungen und Rechnungen ohne Zahlungsmitteldaten; kein Import (Abrechnungen sind nicht übertragbar).
- Kontolöschung: Der Verbrauch bis einschließlich heute wird noch gemeldet; `billing_closure` hält Kundennummer, Abo und Schlussbetrag ohne Personenbezug fest. Der nächste Lauf sendet das letzte Meter-Event und kündigt das Abo mit `invoice_now=true`; diese Schlussrechnung bekommt die Gebühr, aber keinen Übertrag mehr.
- Aufbewahrung (`RetentionPolicy`): `billing-webhook-events` 30 Tage, `billing-records` 25 Monate für Meldungen und Rechnungen (offene Meldungen bleiben).

### Einrichtung bei Stripe (Betrieb)

Meter mit Ereignisname `gymprint_ai_cost` (Summe), nutzungsbasierter Preis in EUR mit 0,01 € je Einheit am Meter, Customer Portal aktiviert, Webhook auf `https://<host>/api/public/billing/stripe/webhook` mit den fünf Ereignissen und derselben API-Version. Geheimnisse `GYMPRINT_STRIPE_SECRET_KEY` und `GYMPRINT_STRIPE_WEBHOOK_SECRET` nur über `gymprint-secret`; Testmodus und Produktion mit getrennten Schlüsseln. Details in docs/03 A13.

## Folgen

- Ohne `GYMPRINT_BILLING_ENABLED=true` und vollständige Einrichtung ändert sich nichts; die Administration zeigt „nicht vollständig eingerichtet“.
- Stripe-Gebührensätze ändern sich gelegentlich; falsche Sätze gleicht `invoice.paid` aus, die Konfiguration sollte trotzdem jährlich geprüft werden.
- Die Kostenwerte bleiben eine Berechnung aus Tokens und hinterlegten Preisen (ADR 0110); Abweichungen zur Rechnung des Anbieters gleicht die Umlage nicht aus.
- Tests ohne Netz gegen einen Fake von Stripe (`FakeStripe`, `BillingIT`); ein Lauf gegen den Stripe-Testmodus vor dem Einschalten steht in docs/03 A13.
