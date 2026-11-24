import { Routes } from '@angular/router';

import { AreaPlaceholder } from '../../layout/placeholder/area-placeholder';
import { PageData } from '../../layout/page';

/** Routen des Bereichs (docs/02 §4.3); Platzhalter bis zur Fachaufgabe, geladen erst beim Aufruf. */
export const routes: Routes = [
  {
    path: '',
    component: AreaPlaceholder,
    data: { title: 'nav.plans', icon: 'plans' } satisfies PageData,
  },
  {
    path: 'new',
    component: AreaPlaceholder,
    data: { title: 'area.plans.new', icon: 'plus', back: '/plans' } satisfies PageData,
  },
  {
    path: ':id',
    component: AreaPlaceholder,
    data: { title: 'area.plans.edit', icon: 'edit', back: '/plans' } satisfies PageData,
  },
  {
    path: ':id/exercise/:planExerciseId',
    component: AreaPlaceholder,
    data: {
      title: 'area.plans.exercise',
      icon: 'target',
      back: (params) => `/plans/${params['id']}`,
    } satisfies PageData,
  },
];
