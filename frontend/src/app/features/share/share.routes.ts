import { Routes } from '@angular/router';

import { withAreaTranslations } from '../../core/i18n/area-translations';
import { PageData } from '../../layout/page';

/**
 * Bildschirm `GeteilterPlan` (#62, docs/02 §4.3) unter `/share/:token`. Ohne Rahmen, weil er auch ohne Anmeldung
 * erreichbar sein muss; die Seite fragt selbst nach der Anmeldung und kehrt danach auf denselben Link zurück. Ebenso
 * `GeteiltesHomegym` (#89) unter `/share/gym/:token`.
 */
export const routes: Routes = [
  {
    path: 'gym/:token',
    canMatch: [withAreaTranslations('gyms')],
    loadComponent: () => import('./shared-gym-page').then((m) => m.SharedGymPage),
    data: { title: 'area.shareGym' } satisfies PageData,
  },
  {
    path: ':token',
    loadComponent: () => import('./shared-plan-page').then((m) => m.SharedPlanPage),
    data: { title: 'area.share' } satisfies PageData,
  },
];
