import { Routes } from '@angular/router';

import { AreaListPlaceholder, AreaPlaceholder } from '../../layout/placeholder/area-placeholder';
import { PageData } from '../../layout/page';

/** Routen des Bereichs (docs/02 §4.3); Platzhalter bis zur Fachaufgabe, geladen erst beim Aufruf. */
export const routes: Routes = [
  {
    path: 'new',
    component: AreaPlaceholder,
    data: { title: 'area.gymNew', icon: 'plus', back: '/gyms' } satisfies PageData,
  },
  {
    path: ':id/edit',
    component: AreaPlaceholder,
    data: {
      title: 'area.gymEdit',
      icon: 'edit',
      back: (params) => `/gyms/${params['id']}`,
    } satisfies PageData,
  },
  {
    path: ':id/history',
    component: AreaPlaceholder,
    data: {
      title: 'area.gymHistory',
      icon: 'swap',
      back: (params) => `/gyms/${params['id']}`,
    } satisfies PageData,
  },
  {
    path: '',
    component: AreaListPlaceholder,
    data: { title: 'area.gyms', icon: 'location' } satisfies PageData,
    children: [
      {
        path: ':id',
        component: AreaPlaceholder,
        data: { title: 'area.gym', icon: 'location', back: '/gyms' } satisfies PageData,
      },
    ],
  },
];
