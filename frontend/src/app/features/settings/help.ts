import { ChangeDetectionStrategy, Component, computed, inject, input } from '@angular/core';
import { RouterLink } from '@angular/router';
import { TranslatePipe } from '@ngx-translate/core';

import { AccountService } from '../../core/auth/account.service';
import { DatePipe } from '../../core/format/format.pipes';
import { PrivacyService } from '../../core/privacy/privacy.service';
import { Icon } from '../../shared/icon/icon';
import { Card } from '../../shared/ui/card/card';

/**
 * Hilfe und Rechtliches (#51): Feedback über die GitHub-Issues (FA-SET-10), Datenschutzhinweise
 * (FA-SET-11, auch offline), „Über Gymprint“ mit Quellen und Lizenzen (#55) und die App-Version (#27).
 */
@Component({
  selector: 'gp-help-settings',
  imports: [Card, DatePipe, Icon, RouterLink, TranslatePipe],
  template: `
    <gp-card class="rows">
      @if (feedbackUrl(); as url) {
        <a class="row" data-testid="settings-feedback" [href]="url" target="_blank" rel="noopener">
          <span class="text">
            <span class="label">{{ 'settings.help.feedback' | translate }}</span>
            <span class="hint">{{ 'settings.help.feedbackHint' | translate }}</span>
          </span>
          <gp-icon name="arrow-up" class="external" />
          <span class="gp-sr-only">{{ 'settings.help.newWindow' | translate }}</span>
        </a>
      }
      <a class="row" routerLink="/settings/privacy" data-testid="settings-privacy">
        <span class="text">
          <span class="label">{{ 'settings.privacy.read' | translate }}</span>
          @if (privacy.status(); as status) {
            @if (status.acceptedVersion !== null && status.acceptedAt) {
              <span class="hint">
                {{
                  'settings.privacy.accepted'
                    | translate
                      : {
                          version: status.acceptedVersion,
                          date: status.acceptedAt | gpDate: 'year',
                        }
                }}
              </span>
            }
          }
        </span>
        <gp-icon name="chevron-right" />
      </a>
      <a class="row" routerLink="/settings/about" data-testid="settings-about">
        <span class="text">
          <span class="label">{{ 'settings.help.about' | translate }}</span>
          <span class="hint">{{ 'settings.help.aboutHint' | translate }}</span>
        </span>
        <gp-icon name="chevron-right" />
      </a>
      <p class="row version" data-testid="settings-version">
        <span class="label">{{ 'settings.help.version' | translate }}</span>
        <span class="value gp-num">{{
          appVersion() ?? ('settings.help.versionUnknown' | translate)
        }}</span>
      </p>
    </gp-card>
  `,
  styles: `
    .rows {
      display: grid;
      gap: var(--gp-space-2);
    }

    .row {
      display: flex;
      align-items: center;
      gap: var(--gp-space-3);
      min-height: var(--gp-touch-min);
      margin: 0;
      color: var(--gp-color-text);
      text-decoration: none;
    }

    .text {
      display: grid;
      flex: 1;
    }

    .version .label {
      flex: 1;
    }

    .hint,
    .value {
      color: var(--gp-color-text-muted);
      font: var(--gp-text-body-s);
    }

    gp-icon {
      color: var(--gp-color-text-muted);
    }

    .external {
      transform: rotate(45deg);
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class HelpSettings {
  protected readonly privacy = inject(PrivacyService);
  private readonly account = inject(AccountService);

  readonly appVersion = input<string | null>(null);
  protected readonly feedbackUrl = computed(() => this.account.account()?.links?.feedback ?? null);

  constructor() {
    // Stand für die Anzeige; ohne Verbindung bleibt die Zeile weg
    void this.privacy.ensureStatus().catch(() => undefined);
  }
}
