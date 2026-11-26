import { ChangeDetectionStrategy, Component, inject } from '@angular/core';
import { TranslatePipe } from '@ngx-translate/core';

import { ConnectivityService } from '../../core/offline/connectivity.service';
import { AreaPlaceholder } from '../../layout/placeholder/area-placeholder';
import { EmptyState } from '../../shared/ui/empty-state/empty-state';

/**
 * KI-Trainer. Offline zeigt er den Leerzustand `KiTrainerOffline` (#50); der Chat selbst kommt
 * mit #101, bis dahin der Platzhalter.
 */
@Component({
  selector: 'gp-coach',
  imports: [AreaPlaceholder, EmptyState, TranslatePipe],
  template: `
    @if (offline()) {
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
}
