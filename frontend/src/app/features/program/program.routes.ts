import { Routes } from '@angular/router';

import { AreaPlaceholder } from '../../layout/placeholder/area-placeholder';
import { PageData } from '../../layout/page';

/** Routen des Bereichs (docs/02 §4.3); Platzhalter bis zur Fachaufgabe, geladen erst beim Aufruf. */
export const routes: Routes = [
  {
    path: '',
    component: AreaPlaceholder,
    data: { title: 'area.program', icon: 'target' } satisfies PageData,
  },
  {
    path: 'proposal',
    component: AreaPlaceholder,
    data: { title: 'area.programProposal', icon: 'sparkle', back: '/program' } satisfies PageData,
  },
  {
    path: 'history',
    component: AreaPlaceholder,
    data: { title: 'area.programHistory', icon: 'swap', back: '/program' } satisfies PageData,
  },
];
