import { Routes } from '@angular/router';

import { AreaListPlaceholder, AreaPlaceholder } from '../../layout/placeholder/area-placeholder';
import { PageData } from '../../layout/page';

/** Routen des Bereichs (docs/02 §4.3); Platzhalter bis zur Fachaufgabe, geladen erst beim Aufruf. */
export const routes: Routes = [
  {
    path: 'connect',
    component: AreaPlaceholder,
    data: { title: 'area.rivalsConnect', icon: 'qr-code', back: '/rivals' } satisfies PageData,
  },
  {
    path: '',
    component: AreaListPlaceholder,
    data: { title: 'nav.rivals', icon: 'rivals' } satisfies PageData,
    children: [
      {
        path: ':id',
        component: AreaPlaceholder,
        data: { title: 'area.rival', icon: 'rivals', back: '/rivals' } satisfies PageData,
      },
    ],
  },
];
