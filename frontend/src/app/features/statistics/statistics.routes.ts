import { Routes } from '@angular/router';

import { withAreaTranslations } from '../../core/i18n/area-translations';
import { PageData } from '../../layout/page';

/**
 * Statistik (#79, docs/02 §4.3): Zeitraum in der URL (`/statistics?period=3m`). Texte der Diagrammbausteine (#78)
 * und der Statistik liegen im Bereich `statistics`, Namen der Muskelgruppen im Bereich `exercises`.
 */
export const routes: Routes = [
  {
    path: '',
    canMatch: [
      withAreaTranslations('statistics'),
      withAreaTranslations('exercises'),
      withAreaTranslations('profile'),
    ],
    loadComponent: () => import('./statistics').then((m) => m.Statistics),
    data: { title: 'nav.statistics', icon: 'statistics' } satisfies PageData,
  },
];
