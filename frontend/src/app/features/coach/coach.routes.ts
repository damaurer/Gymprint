import { Routes } from '@angular/router';

import { PageData } from '../../layout/page';
import { Coach } from './coach';

/** Routen des KI-Trainers (docs/02 §4.3); geladen erst beim Aufruf. */
export const routes: Routes = [
  {
    path: '',
    component: Coach,
    data: { title: 'shell.ai.name', icon: 'ai' } satisfies PageData,
  },
];
