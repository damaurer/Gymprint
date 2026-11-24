import { Routes } from '@angular/router';

import { AreaListPlaceholder, AreaPlaceholder } from '../../layout/placeholder/area-placeholder';
import { PageData } from '../../layout/page';

/** Routen des Bereichs (docs/02 §4.3); Platzhalter bis zur Fachaufgabe, geladen erst beim Aufruf. */
export const routes: Routes = [
  {
    path: '',
    component: AreaListPlaceholder,
    data: { title: 'area.history', icon: 'statistics' } satisfies PageData,
    children: [
      {
        path: ':id',
        component: AreaPlaceholder,
        data: {
          title: 'area.historyDetail',
          icon: 'statistics',
          back: '/history',
        } satisfies PageData,
      },
    ],
  },
];
