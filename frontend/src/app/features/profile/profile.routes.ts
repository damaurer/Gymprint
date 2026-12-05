import { Routes } from '@angular/router';

import { withAreaTranslations } from '../../core/i18n/area-translations';
import { PageData } from '../../layout/page';

/**
 * Fitnessprofil (#105, docs/02 §4.3): erreichbar über Einstellungen → „Fitnessprofil“. Texte im Bereich `profile`,
 * Diagrammtexte im Bereich `statistics`.
 */
export const routes: Routes = [
  {
    path: '',
    canMatch: [withAreaTranslations('profile'), withAreaTranslations('statistics')],
    loadComponent: () => import('./profile').then((m) => m.Profile),
    data: { title: 'area.profile', icon: 'target', back: '/settings' } satisfies PageData,
  },
];
