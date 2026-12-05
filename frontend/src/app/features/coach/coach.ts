import { ChangeDetectionStrategy, Component, inject } from '@angular/core';
import { RouterLink } from '@angular/router';
import { TranslatePipe } from '@ngx-translate/core';

import { ConnectivityService } from '../../core/offline/connectivity.service';
import { SettingsService } from '../../core/settings/settings.service';
import { AreaPlaceholder } from '../../layout/placeholder/area-placeholder';
import { Button } from '../../shared/ui/button/button';
import { EmptyState } from '../../shared/ui/empty-state/empty-state';

/**
 * KI-Trainer. Abgeschaltet in den Einstellungen (FA-AI-14, #51) erklärt er das und führt dorthin;
 * offline zeigt er den Leerzustand `KiTrainerOffline` (#50); der Chat selbst kommt mit #101, bis
 * dahin der Platzhalter.
 */
@Component({
  selector: 'gp-coach',
  imports: [AreaPlaceholder, Button, EmptyState, RouterLink, TranslatePipe],
  template: `
    @if (!aiEnabled()) {
      <gp-empty-state
        icon="ai"
        data-testid="coach-disabled"
        [title]="'coach.disabled.title' | translate"
        [text]="'coach.disabled.text' | translate"
      >
        <a gpEmptyAction gpButton routerLink="/settings">{{
          'coach.disabled.action' | translate
        }}</a>
      </gp-empty-state>
    } @else if (offline()) {
      <gp-empty-state
        icon="cloud-off"
        data-testid="coach-offline"
        [title]="'coach.offline.title' | translate"
        [text]="'coach.offline.text' | translate"
      />
    } @else {
      <gp-area-placeholder />
    }
  `,
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class Coach {
  protected readonly offline = inject(ConnectivityService).offline;
  protected readonly aiEnabled = inject(SettingsService).aiEnabled;
}
