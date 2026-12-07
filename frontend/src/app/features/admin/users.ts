import { ChangeDetectionStrategy, Component, computed, inject } from '@angular/core';
import { RouterLink } from '@angular/router';
import { TranslatePipe } from '@ngx-translate/core';

import { Icon } from '../../shared/icon/icon';
import { Button } from '../../shared/ui/button/button';
import { Card } from '../../shared/ui/card/card';
import { AdminOverviewStore } from './admin-overview.store';
import { AdminPage } from './admin-page';

/**
 * Benutzer (FA-ADM-06): Gymprint verwaltet keine Benutzer selbst. Sperren, Rollen und Passwörter liegen in
 * Keycloak; hier steht nur der Absprung in die Konsole (Adresse aus `gymprint.admin.keycloak-console-url`).
 * Neue Personen legt die Administration nicht in Keycloak an, sondern lädt sie ein (FA-AUTH-02); der Hinweis führt
 * dorthin. Offene Punkte sind Kontolöschungen, bei denen Keycloak nicht erreichbar war (#52); Gymprint holt sie nach.
 */
@Component({
  selector: 'gp-admin-users',
  imports: [AdminPage, Button, Card, Icon, RouterLink, TranslatePipe],
  template: `
    <gp-admin-page
      [title]="'admin.users.title' | translate"
      [description]="'admin.users.description' | translate"
    >
      @if (pendingDeletions() > 0) {
        <gp-card class="users" data-testid="admin-users-pending-deletions">
          <p class="notice">
            {{ 'admin.users.pendingDeletions' | translate: { count: pendingDeletions() } }}
          </p>
        </gp-card>
      }
      <gp-card class="users" data-testid="admin-users-invite">
        <p>{{ 'admin.users.invite' | translate }}</p>
        <a gpButton="secondary" routerLink="/admin/invitations">
          {{ 'admin.users.toInvitations' | translate }}
          <gp-icon name="arrow-right" />
        </a>
      </gp-card>
      <gp-card class="users">
        <ul class="tasks">
          <li>{{ 'admin.users.lock' | translate }}</li>
          <li>{{ 'admin.users.roles' | translate }}</li>
          <li>{{ 'admin.users.password' | translate }}</li>
        </ul>
        @if (store.overview()?.keycloakConsoleUrl; as url) {
          <a gpButton [href]="url" target="_blank" rel="noopener noreferrer">
            {{ 'admin.users.open' | translate }}
            <gp-icon name="arrow-right" />
            <span class="gp-sr-only">{{ 'admin.users.newWindow' | translate }}</span>
          </a>
        } @else {
          <p class="hint">{{ 'admin.users.notConfigured' | translate }}</p>
        }
        <p class="notice">{{ 'admin.users.notPublic' | translate }}</p>
      </gp-card>
    </gp-admin-page>
  `,
  styleUrl: './admin-common.scss',
  styles: `
    .users {
      display: grid;
      justify-items: start;
      gap: var(--gp-space-4);
      max-width: 640px;
    }

    .tasks {
      display: grid;
      gap: var(--gp-space-1);
      margin: 0;
      padding-inline-start: var(--gp-space-5);
      color: var(--gp-color-text-secondary);
    }

    .notice {
      color: var(--gp-color-notice-text);
      font: var(--gp-text-body-s);
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class AdminUsers {
  protected readonly store = inject(AdminOverviewStore);
  protected readonly pendingDeletions = computed(
    () => this.store.overview()?.areas.find((area) => area.key === 'users')?.openItems ?? 0,
  );
}
