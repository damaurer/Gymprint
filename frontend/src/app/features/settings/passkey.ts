import {
  ChangeDetectionStrategy,
  Component,
  InjectionToken,
  OnInit,
  inject,
  signal,
} from '@angular/core';
import { ActivatedRoute } from '@angular/router';
import { TranslatePipe } from '@ngx-translate/core';

import { AccountService } from '../../core/auth/account.service';
import { Button } from '../../shared/ui/button/button';
import { Card } from '../../shared/ui/card/card';
import { OnlineOnly } from '../../shared/ui/online-only/online-only';

/** Kann der Browser Passkeys (WebAuthn)? Eigenes Token, damit Tests beide Fälle zeigen. */
export const PASSKEYS_SUPPORTED = new InjectionToken<boolean>('PASSKEYS_SUPPORTED', {
  providedIn: 'root',
  factory: () => typeof globalThis.PublicKeyCredential === 'function',
});

/** Ergebnis der Einrichtung, das der Server nach der Rückkehr aus Keycloak als `?passkey=` mitgibt. */
type PasskeyResult = 'success' | 'cancelled' | 'error';

/**
 * Anmelden mit Fingerabdruck, Face ID oder der Displaysperre (ADR 0120): Passkey einrichten startet die Aktion
 * `webauthn-register-passwordless` in Keycloak über den Server und kehrt mit dem Ergebnis hierher zurück. Passkeys
 * entfernen geht auf der Kontoseite von Keycloak („Konto bei der Anmeldung verwalten“).
 */
@Component({
  selector: 'gp-passkey-settings',
  imports: [Button, Card, OnlineOnly, TranslatePipe],
  template: `
    <gp-card data-testid="settings-passkey">
      <h3 class="title">{{ 'settings.passkey.title' | translate }}</h3>
      <p class="hint">{{ 'settings.passkey.hint' | translate }}</p>
      @switch (result()) {
        @case ('success') {
          <p class="success" role="status">{{ 'settings.passkey.success' | translate }}</p>
        }
        @case ('cancelled') {
          <p class="hint" role="status">{{ 'settings.passkey.cancelled' | translate }}</p>
        }
        @case ('error') {
          <p class="error" role="alert">{{ 'settings.passkey.error' | translate }}</p>
        }
      }
      @if (supported) {
        <button
          gpButton="secondary"
          type="button"
          gpOnlineOnly="settings.passkey.offline"
          data-testid="settings-passkey-set-up"
          (click)="setUp()"
        >
          {{ 'settings.passkey.setUp' | translate }}
        </button>
      } @else {
        <p class="hint">{{ 'settings.passkey.unsupported' | translate }}</p>
      }
      <p class="hint">{{ 'settings.passkey.manage' | translate }}</p>
    </gp-card>
  `,
  styles: `
    gp-card {
      display: grid;
      justify-items: start;
      gap: var(--gp-space-2);
    }

    .title {
      font: var(--gp-text-title-m);
    }

    .hint {
      color: var(--gp-color-text-secondary);
      font: var(--gp-text-body-s);
    }

    .error {
      color: var(--gp-color-error-text);
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class PasskeySettings implements OnInit {
  private readonly account = inject(AccountService);
  private readonly route = inject(ActivatedRoute);
  protected readonly supported = inject(PASSKEYS_SUPPORTED);
  protected readonly result = signal<PasskeyResult | null>(null);

  ngOnInit(): void {
    const value = this.route.snapshot.queryParamMap.get('passkey');
    if (value === 'success' || value === 'cancelled' || value === 'error') this.result.set(value);
  }

  protected setUp(): void {
    this.account.setUpPasskey();
  }
}
