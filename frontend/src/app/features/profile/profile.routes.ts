import { Routes } from '@angular/router';

import { AreaPlaceholder } from '../../layout/placeholder/area-placeholder';
import { PageData } from '../../layout/page';

/** Routen des Bereichs (docs/02 §4.3); Platzhalter bis zur Fachaufgabe, geladen erst beim Aufruf. */
export const routes: Routes = [
  {
    path: '',
    component: AreaPlaceholder,
    data: { title: 'area.profile', icon: 'target', back: '/settings' } satisfies PageData,
  },
];
