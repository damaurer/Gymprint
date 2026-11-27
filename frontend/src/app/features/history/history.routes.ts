import { Routes } from '@angular/router';

import { withAreaTranslations } from '../../core/i18n/area-translations';
import { PageData } from '../../layout/page';

/**
 * Trainingshistorie (#75, docs/02 §4.3): Liste (`/history`) und Detail (`/history/:id`) als Kindroute, ab Stufe L
 * nebeneinander. Das Korrektur-Sheet für Sätze stammt aus dem Training und nutzt dessen (globale) Texte.
 */
export const routes: Routes = [
  {
    path: '',
    canMatch: [withAreaTranslations('history'), withAreaTranslations('statistics')],
    loadComponent: () => import('./history-list').then((m) => m.HistoryList),
    data: { title: 'area.history' } satisfies PageData,
    children: [
      {
        path: ':id',
        loadComponent: () => import('./history-detail').then((m) => m.HistoryDetailView),
        data: { title: 'area.historyDetail', back: '/history' } satisfies PageData,
      },
    ],
  },
];
