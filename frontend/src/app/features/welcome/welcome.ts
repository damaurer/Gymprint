import { ChangeDetectionStrategy, Component, inject } from '@angular/core';
import { TranslatePipe } from '@ngx-translate/core';

import { AccountService } from '../../core/auth/account.service';
import { InstallHint } from '../../shared/install/install-hint';
import { Logo } from '../../shared/logo/logo';
import { Button } from '../../shared/ui/button/button';

/**
 * Öffentliche Startseite ohne Rahmen (#42): Ziel für alle ohne Sitzung und nach dem Abmelden. Angemeldete
 * leitet der guestGuard ins Dashboard. Gestaltung und Einladungsablauf folgen mit #46 und #47.
 */
@Component({
  selector: 'gp-welcome',
  imports: [Button, InstallHint, Logo, TranslatePipe],
  template: `
    <main class="welcome">
      <gp-logo class="logo" />
      <h1 class="title">{{ 'welcome.title' | translate }}</h1>
      <p>{{ 'welcome.subtitle' | translate }}</p>
      <button gpButton type="button" (click)="account.login()">
        {{ 'welcome.login' | translate }}
      </button>
      <p class="hint">{{ 'welcome.invite' | translate }}</p>
      <gp-install-hint class="install" />
    </main>
  `,
  styles: `
    .welcome {
      display: grid;
      justify-items: start;
      align-content: center;
      gap: var(--gp-space-4);
      max-width: 40rem;
      min-height: 100dvh;
      margin: 0 auto;
      padding: var(--gp-page-margin);
    }

    .logo {
      --gp-logo-size: 48px;

      color: var(--gp-color-action);
    }

    .title {
      font: var(--gp-text-title-l);
    }

    .hint {
      color: var(--gp-color-text-secondary);
      font: var(--gp-text-body-s);
    }

    .install {
      justify-self: stretch;
      margin-top: var(--gp-space-4);
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class Welcome {
  protected readonly account = inject(AccountService);
}
