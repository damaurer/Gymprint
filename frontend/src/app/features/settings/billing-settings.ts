import {
  ChangeDetectionStrategy,
  Component,
  ElementRef,
  OnDestroy,
  OnInit,
  computed,
  inject,
  signal,
  viewChild,
} from '@angular/core';
import { HttpErrorResponse } from '@angular/common/http';
import { ActivatedRoute } from '@angular/router';
import { TranslatePipe } from '@ngx-translate/core';

import { type BillingStatus, billingView } from '../../core/billing/billing';
import { BillingService, OPEN_STRIPE } from '../../core/billing/billing.service';
import { FormatService } from '../../core/format/format.service';
import { Button } from '../../shared/ui/button/button';
import { Card } from '../../shared/ui/card/card';
import { OnlineOnly } from '../../shared/ui/online-only/online-only';

/** Nach der Rückkehr aus Checkout fragt der Abschnitt einmal nach, bis der Webhook das Abo angelegt hat. */
const RECHECK_MS = 3000;

/**
 * Einstellungen → KI-Trainer → Verbrauch, Abschnitt „Abrechnung“ (#255, ADR 0112, FA-AI-20): Zahlungsmittel bei
 * Stripe hinterlegen (nach Bestätigung der Kostenumlage), Zahlungen verwalten, Hinweis bei offener Rechnung oder
 * wenn der Betreiber die Kosten trägt. Die Seiten von Stripe öffnen sich im selben Fenster; Gymprint sieht keine
 * Zahlungsdaten. Ohne Abrechnung (aus) oder ohne Verbindung beim Laden erscheint nichts.
 */
@Component({
  selector: 'gp-billing-settings',
  imports: [Button, Card, OnlineOnly, TranslatePipe],
  template: `
    @if (view() !== 'hidden') {
      @let current = status()!;
      <section class="group" aria-labelledby="billing-title" data-testid="billing">
        <h2 id="billing-title" class="group-title">{{ 'settings.billing.title' | translate }}</h2>
        <gp-card class="card">
          @switch (view()) {
            @case ('operator') {
              <p data-testid="billing-operator">{{ 'settings.billing.operator' | translate }}</p>
            }
            @case ('setup') {
              @if (returned() === 'done') {
                <p class="hint" role="status">{{ 'settings.billing.pending' | translate }}</p>
              }
              @if (current.status === 'canceled') {
                <p class="hint">{{ 'settings.billing.canceled' | translate }}</p>
              }
              <p>{{ 'settings.billing.required' | translate }}</p>
              <ul class="terms">
                <li>{{ 'settings.billing.terms.amount' | translate }}</li>
                <li>
                  {{
                    'settings.billing.terms.monthly'
                      | translate: { minimum: amount(current.minimumCents) }
                  }}
                </li>
                <li>{{ 'settings.billing.terms.block' | translate }}</li>
                <li>{{ 'settings.billing.terms.stripe' | translate }}</li>
              </ul>
              <label class="agree">
                <input
                  #agreeBox
                  type="checkbox"
                  data-testid="billing-agree"
                  [checked]="agreed()"
                  (change)="agree($any($event.target).checked)"
                />
                <span>{{ 'settings.billing.agree' | translate }}</span>
              </label>
              <div class="actions">
                <button
                  gpButton
                  type="button"
                  gpOnlineOnly="settings.billing.offline"
                  data-testid="billing-setup"
                  [attr.aria-busy]="busy()"
                  (click)="setup()"
                >
                  {{ 'settings.billing.setup' | translate }}
                </button>
              </div>
            }
            @case ('active') {
              <p data-testid="billing-active">{{ 'settings.billing.active' | translate }}</p>
              @if (current.lastPaidAt && current.lastPaidCents !== null) {
                <p class="hint">
                  {{
                    'settings.billing.lastPaid'
                      | translate
                        : { amount: amount(current.lastPaidCents), date: date(current.lastPaidAt) }
                  }}
                </p>
              }
              <div class="actions">
                <button
                  gpButton="secondary"
                  type="button"
                  gpOnlineOnly="settings.billing.offline"
                  data-testid="billing-portal"
                  (click)="portal()"
                >
                  {{ 'settings.billing.manage' | translate }}
                </button>
              </div>
            }
            @case ('overdue') {
              <p class="warning" role="alert" data-testid="billing-overdue">
                {{ 'settings.billing.overdue' | translate: { amount: amount(current.openCents) } }}
              </p>
              <div class="actions">
                <button
                  gpButton
                  type="button"
                  gpOnlineOnly="settings.billing.offline"
                  data-testid="billing-portal"
                  (click)="portal()"
                >
                  {{ 'settings.billing.manage' | translate }}
                </button>
              </div>
            }
          }
          @if (message(); as key) {
            <p class="error" role="alert">{{ key | translate }}</p>
          }
        </gp-card>
      </section>
    }
  `,
  styles: `
    :host {
      display: contents;
    }

    .group {
      display: grid;
      gap: var(--gp-space-3);
    }

    .group-title {
      font: var(--gp-text-label);
      letter-spacing: var(--gp-tracking-label);
      text-transform: uppercase;
      color: var(--gp-color-text-muted);
    }

    .card {
      display: grid;
      gap: var(--gp-space-3);
    }

    .terms {
      display: grid;
      gap: var(--gp-space-1);
      margin: 0;
      padding-inline-start: var(--gp-space-5);
      color: var(--gp-color-text-secondary);
      font: var(--gp-text-body-s);
    }

    .agree {
      display: flex;
      gap: var(--gp-space-2);
      align-items: start;
      min-height: var(--gp-touch-min);
    }

    .agree input {
      width: 1.25rem;
      height: 1.25rem;
      margin-top: 0.125rem;
      accent-color: var(--gp-color-action);
    }

    .actions {
      display: flex;
      flex-wrap: wrap;
      gap: var(--gp-space-2);
    }

    .hint {
      color: var(--gp-color-text-secondary);
      font: var(--gp-text-body-s);
    }

    .warning,
    .error {
      color: var(--gp-color-error-text);
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class BillingSettings implements OnInit, OnDestroy {
  private readonly billing = inject(BillingService);
  private readonly format = inject(FormatService);
  private readonly route = inject(ActivatedRoute);
  private readonly openStripe = inject(OPEN_STRIPE);
  private readonly agreeBox = viewChild<ElementRef<HTMLInputElement>>('agreeBox');

  protected readonly status = signal<BillingStatus | null>(null);
  protected readonly view = computed(() => billingView(this.status()));
  protected readonly agreed = signal(false);
  protected readonly busy = signal(false);
  protected readonly message = signal<string | null>(null);
  /** `done` oder `canceled` nach der Rückkehr aus Checkout. */
  protected readonly returned = signal<string | null>(null);
  private recheck: ReturnType<typeof setTimeout> | undefined;

  ngOnInit(): void {
    this.returned.set(this.route.snapshot.queryParamMap.get('billing'));
    void this.load().then(() => {
      if (this.returned() === 'done' && this.view() === 'setup') {
        this.recheck = setTimeout(() => void this.load(), RECHECK_MS);
      }
    });
  }

  ngOnDestroy(): void {
    clearTimeout(this.recheck);
  }

  protected agree(value: boolean): void {
    this.agreed.set(value);
    if (value) this.message.set(null);
  }

  protected async setup(): Promise<void> {
    const current = this.status();
    if (!current || this.busy()) return;
    if (!this.agreed()) {
      this.message.set('settings.billing.agreeFirst');
      this.agreeBox()?.nativeElement.focus();
      return;
    }
    await this.open(() => this.billing.checkoutUrl(current.termsVersion));
  }

  protected async portal(): Promise<void> {
    if (this.busy()) return;
    await this.open(() => this.billing.portalUrl());
  }

  protected amount(cents: number): string {
    return this.format.cents(cents, this.status()?.currency ?? 'EUR');
  }

  protected date(at: string): string {
    return this.format.date(at, 'short');
  }

  private async load(): Promise<void> {
    try {
      this.status.set(await this.billing.status());
    } catch {
      // ohne Verbindung oder Fehler: Abschnitt bleibt aus, „Verbrauch“ zeigt den Rest
    }
  }

  private async open(url: () => Promise<string>): Promise<void> {
    this.busy.set(true);
    this.message.set(null);
    try {
      this.openStripe(await url());
    } catch (error) {
      this.message.set(errorKey(error));
      this.busy.set(false);
    }
  }
}

function errorKey(error: unknown): string {
  if (error instanceof HttpErrorResponse) {
    const key = (error.error as { errorKey?: unknown } | null)?.errorKey;
    if (key === 'error.billing.notNeeded' || key === 'error.billing.termsOutdated') return key;
  }
  return 'settings.billing.failed';
}
