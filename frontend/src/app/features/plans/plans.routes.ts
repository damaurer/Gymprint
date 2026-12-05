import { Routes } from '@angular/router';

import { withAreaTranslations } from '../../core/i18n/area-translations';
import { AreaPlaceholder } from '../../layout/placeholder/area-placeholder';
import { PageData } from '../../layout/page';

/**
 * Trainingspläne (#59, docs/02 §4.3): Übersicht als Kartenraster, Anlegen in zwei Schritten (`/plans/new`) und
 * Bearbeiten (`/plans/:id`) als eigener Bildschirm wie in den Artboards `Plaene` und `PlanBearbeiten`. Die
 * Übungsauswahl braucht die Texte der Bibliothek, deshalb lädt der Bereich beide Übersetzungen.
 */
export const routes: Routes = [
  {
    path: '',
    canMatch: [withAreaTranslations('plans'), withAreaTranslations('exercises')],
    children: [
      {
        path: '',
        loadComponent: () => import('./plan-list').then((m) => m.PlanList),
        data: { title: 'nav.plans' } satisfies PageData,
      },
      {
        path: 'new',
        loadComponent: () => import('./plan-editor').then((m) => m.PlanEditor),
        data: { title: 'area.plans.new', back: '/plans' } satisfies PageData,
      },
      {
        // Übungs-Konfigurator (#60)
        path: ':id/exercise/:planExerciseId',
        component: AreaPlaceholder,
        data: {
          title: 'area.plans.exercise',
          icon: 'target',
          back: (params) => `/plans/${params['id']}`,
        } satisfies PageData,
      },
      {
        path: ':id',
        loadComponent: () => import('./plan-editor').then((m) => m.PlanEditor),
        data: { title: 'area.plans.edit', back: '/plans' } satisfies PageData,
      },
    ],
  },
];
