import { Routes } from '@angular/router';

import { PageData } from '../../layout/page';

/**
 * Bildschirm `GeteilterPlan` (#62, docs/02 §4.3) unter `/share/:token`. Ohne Rahmen, weil er auch ohne Anmeldung
 * erreichbar sein muss; die Seite fragt selbst nach der Anmeldung und kehrt danach auf denselben Link zurück.
 */
export const routes: Routes = [
  {
    path: ':token',
    loadComponent: () => import('./shared-plan-page').then((m) => m.SharedPlanPage),
    data: { title: 'area.share' } satisfies PageData,
  },
];
