import { ChangeDetectionStrategy, Component, computed, inject, signal } from '@angular/core';
import { RouterLink } from '@angular/router';
import { TranslatePipe } from '@ngx-translate/core';

import { AccountService } from '../../core/auth/account.service';
import { ADMIN_ROLE } from '../../core/auth/auth.guard';
import { LocalStore } from '../../core/offline/local-store.service';
import { SignOutService } from '../../core/offline/sign-out.service';
import { Button } from '../../shared/ui/button/button';
import { Card } from '../../shared/ui/card/card';
import { Switch } from '../../shared/ui/form/switch';

/**
 * Konto in den Einstellungen (#42, #51): angemeldete Person, Kontoseite von Keycloak (Passwort, Zwei-Faktor,
 * Sitzungen; Benutzer bleiben in Keycloak), Administration nur mit ROLE_ADMIN und Abmelden, auf Wunsch mit
 * Löschen der lokalen Kopie (#49, nur bei leerer Warteschlange).
 */
@Component({
  selector: 'gp-account-settings',
  imports: [Button, Card, RouterLink, Switch, TranslatePipe],
  template: `
    <gp-card>
      @if (account.account(); as person) {
        <p>
          {{ 'settings.account.signedInAs' | translate: { name: person.name ?? person.login } }}
        </p>
        @if (person.email) {
          <p class="email">{{ person.email }}</p>
        }
      }
      @if (account.account()?.links?.account; as accountUrl) {
        <a
          gpButton="secondary"
          data-testid="settings-keycloak-account"
          [href]="accountUrl"
          target="_blank"
          rel="noopener"
        >
          {{ 'settings.account.manage' | translate }}
          <span class="gp-sr-only">{{ 'settings.help.newWindow' | translate }}</span>
        </a>
      }
      @if (isAdmin()) {
        <a gpButton="secondary" routerLink="/admin">
          {{ 'settings.account.admin' | translate }}
        </a>
      }
      <p class="hint">{{ 'settings.account.logoutHint' | translate }}</p>
      <gp-switch
        class="delete"
        [label]="'settings.account.deleteLocalData' | translate"
        [hint]="
          (pending() > 0
            ? 'settings.account.deleteLocalDataPending'
            : 'settings.account.deleteLocalDataHint'
          ) | translate: { count: pending() }
        "
        [(value)]="deleteLocalData"
      />
      <button gpButton="secondary" type="button" (click)="signOut()">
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

    .delete {
      justify-self: stretch;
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
  private readonly signOutService = inject(SignOutService);
  protected readonly pending = inject(LocalStore).pendingChanges;
  protected readonly deleteLocalData = signal(false);
  /** Einstieg in die Administration (#44), nur mit ROLE_ADMIN. */
  protected readonly isAdmin = computed(
    () => this.account.account()?.authorities.includes(ADMIN_ROLE) ?? false,
  );

  protected signOut(): void {
    void this.signOutService.signOut({ deleteLocalData: this.deleteLocalData() });
  }
}
