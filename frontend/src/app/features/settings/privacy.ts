import { ChangeDetectionStrategy, Component, inject } from '@angular/core';
import { RouterLink } from '@angular/router';
import { TranslatePipe } from '@ngx-translate/core';

import { DatePipe } from '../../core/format/format.pipes';
import { PrivacyService } from '../../core/privacy/privacy.service';
import { Button } from '../../shared/ui/button/button';
import { Card } from '../../shared/ui/card/card';

/** Datenschutz in den Einstellungen (FA-SET-11, #45): bestätigte Fassung und Weg zum Volltext. */
@Component({
  selector: 'gp-privacy-settings',
  imports: [Button, Card, DatePipe, RouterLink, TranslatePipe],
  template: `
    <gp-card>
      <h2 class="title">{{ 'settings.privacy.title' | translate }}</h2>
      @if (privacy.status(); as status) {
        @if (status.acceptedVersion !== null && status.acceptedAt) {
          <p>
            {{
              'settings.privacy.accepted'
                | translate
                  : { version: status.acceptedVersion, date: status.acceptedAt | gpDate: 'year' }
            }}
          </p>
        }
      }
      <a gpButton="secondary" routerLink="/settings/privacy">
        {{ 'settings.privacy.read' | translate }}
      </a>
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
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class PrivacySettings {
  protected readonly privacy = inject(PrivacyService);

  constructor() {
    // Stand für die Anzeige; ohne Verbindung bleibt die Zeile weg
    void this.privacy.ensureStatus().catch(() => undefined);
  }
}
