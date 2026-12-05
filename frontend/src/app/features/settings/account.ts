import { ChangeDetectionStrategy, Component, computed, inject } from '@angular/core';
import { RouterLink } from '@angular/router';
import { TranslatePipe } from '@ngx-translate/core';

import { AccountService } from '../../core/auth/account.service';
import { ADMIN_ROLE } from '../../core/auth/auth.guard';
import { Button } from '../../shared/ui/button/button';
import { Card } from '../../shared/ui/card/card';

/** Konto in den Einstellungen (#42): angemeldete Person und Abmelden; Profil und Daten folgen mit #43 und #51. */
@Component({
  selector: 'gp-account-settings',
  imports: [Button, Card, RouterLink, TranslatePipe],
  template: `
    <gp-card>
      <h2 class="title">{{ 'settings.account.title' | translate }}</h2>
      @if (account.account(); as person) {
        <p>
          {{ 'settings.account.signedInAs' | translate: { name: person.name ?? person.login } }}
        </p>
        @if (person.email) {
          <p class="email">{{ person.email }}</p>
        }
      }
      @if (isAdmin()) {
        <a gpButton="secondary" routerLink="/admin">
          {{ 'settings.account.admin' | translate }}
        </a>
      }
      <p class="hint">{{ 'settings.account.logoutHint' | translate }}</p>
      <button gpButton="secondary" type="button" (click)="account.logout()">
        {{ 'settings.account.logout' | translate }}
      </button>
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

    .email,
    .hint {
      color: var(--gp-color-text-secondary);
      font: var(--gp-text-body-s);
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class AccountSettings {
  protected readonly account = inject(AccountService);
  /** Einstieg in die Administration (#44), nur mit ROLE_ADMIN. */
  protected readonly isAdmin = computed(
    () => this.account.account()?.authorities.includes(ADMIN_ROLE) ?? false,
  );
}
