import { ChangeDetectionStrategy, Component, booleanAttribute, inject, input } from '@angular/core';
import { TranslatePipe } from '@ngx-translate/core';

import { InstallService } from '../../core/pwa/install.service';
import { Icon } from '../icon/icon';
import { Button } from '../ui/button/button';
import { Card } from '../ui/card/card';

/**
 * Hinweis zur Installation (#38, docs/07 1.1) für `Willkommen` und `Einstellungen`: eigener
 * Knopf, wo der Browser es anbietet, Anleitung auf iOS außerhalb der installierten App.
 * Mit `showStatus` erscheint auch, dass die App installiert ist oder nur das Browsermenü hilft.
 */
@Component({
  selector: 'gp-install-hint',
  imports: [Button, Card, Icon, TranslatePipe],
  template: `
    @let mode = install.mode();
    @if (showStatus() || mode === 'prompt' || mode === 'ios') {
      <gp-card>
        <h2 class="title">{{ 'pwa.install.title' | translate }}</h2>
        @switch (mode) {
          @case ('prompt') {
            <p class="text">{{ 'pwa.install.benefit' | translate }}</p>
            <button gpButton type="button" (click)="install.install()">
              <gp-icon name="download" />
              {{ 'pwa.install.action' | translate }}
            </button>
          }
          @case ('ios') {
            <p class="text">{{ 'pwa.install.benefit' | translate }}</p>
            <ol class="steps">
              <li>
                {{ 'pwa.install.iosShare' | translate }}
                <gp-icon name="share" [label]="'pwa.install.iosShareIcon' | translate" />
              </li>
              <li>{{ 'pwa.install.iosAdd' | translate }}</li>
              <li>{{ 'pwa.install.iosConfirm' | translate }}</li>
            </ol>
          }
          @case ('installed') {
            <p class="text status">
              <gp-icon name="check" />
              {{ 'pwa.install.installed' | translate }}
            </p>
          }
          @default {
            <p class="text">{{ 'pwa.install.browser' | translate }}</p>
          }
        }
      </gp-card>
    }
  `,
  styles: `
    gp-card {
      display: grid;
      gap: var(--gp-space-3);
      justify-items: start;
      max-width: 640px;
    }

    .title {
      font: var(--gp-text-title-m);
    }

    .text {
      color: var(--gp-color-text-muted);
    }

    .status {
      display: flex;
      gap: var(--gp-space-2);
      align-items: center;
      color: var(--gp-color-text);
    }

    .steps {
      display: grid;
      gap: var(--gp-space-2);
      padding-inline-start: var(--gp-space-5);
    }

    .steps gp-icon {
      vertical-align: middle;
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class InstallHint {
  protected readonly install = inject(InstallService);
  readonly showStatus = input(false, { transform: booleanAttribute });
}
