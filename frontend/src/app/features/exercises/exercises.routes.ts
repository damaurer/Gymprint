import { Routes } from '@angular/router';

import { withAreaTranslations } from '../../core/i18n/area-translations';
import { PageData } from '../../layout/page';

/**
 * Übungsbibliothek (#55): Liste mit Suche und Filtern, ab Tablet mit dem Detail rechts daneben (`/exercises/:id`),
 * dazu das Formular für eigene Übungen (#56, `/exercises/new`, `/exercises/:id/edit`).
 * Auf dem Smartphone öffnet die Liste das Detail als Sheet; ein direkter Link zeigt es als eigenen Bildschirm.
 */
export const routes: Routes = [
  {
    path: '',
    // „Meine Einstellungen“ (#71) nutzt das Sheet „Erfassungsart“ aus den Plänen
    canMatch: [
      withAreaTranslations('exercises'),
      withAreaTranslations('plans'),
      withAreaTranslations('statistics'),
    ],
    loadComponent: () => import('./library').then((m) => m.ExerciseLibrary),
    data: { title: 'area.exercises' } satisfies PageData,
    children: [
      // Eigene Übung anlegen oder kopieren (#56): `?copy=<id>`, `?name=<vorbelegt>`
      {
        path: 'new',
        loadComponent: () => import('./exercise-form').then((m) => m.ExerciseForm),
        data: { title: 'area.exercises', back: '/exercises' } satisfies PageData,
      },
      {
        path: ':id/edit',
        loadComponent: () => import('./exercise-form').then((m) => m.ExerciseForm),
        data: { title: 'area.exercises', back: '/exercises' } satisfies PageData,
      },
      {
        path: ':id',
        loadComponent: () => import('./exercise-detail').then((m) => m.ExerciseDetail),
        data: { title: 'area.exercises', back: '/exercises' } satisfies PageData,
      },
    ],
  },
];
