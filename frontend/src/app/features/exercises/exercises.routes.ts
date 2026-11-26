import { Routes } from '@angular/router';

import { withAreaTranslations } from '../../core/i18n/area-translations';
import { PageData } from '../../layout/page';

/**
 * Übungsbibliothek (#55): Liste mit Suche und Filtern, ab Tablet mit dem Detail rechts daneben (`/exercises/:id`).
 * Auf dem Smartphone öffnet die Liste das Detail als Sheet; ein direkter Link zeigt es als eigenen Bildschirm.
 */
export const routes: Routes = [
  {
    path: '',
    canMatch: [withAreaTranslations('exercises')],
    loadComponent: () => import('./library').then((m) => m.ExerciseLibrary),
    data: { title: 'area.exercises' } satisfies PageData,
    children: [
      {
        path: ':id',
        loadComponent: () => import('./exercise-detail').then((m) => m.ExerciseDetail),
        data: { title: 'area.exercises', back: '/exercises' } satisfies PageData,
      },
    ],
  },
];
