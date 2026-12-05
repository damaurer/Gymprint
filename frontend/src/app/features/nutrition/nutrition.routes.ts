import { Routes } from '@angular/router';

import { withAreaTranslations } from '../../core/i18n/area-translations';
import { PageData } from '../../layout/page';

/** Ernährung (#93, docs/02 §4.3): Tag in der URL (`/nutrition?day=2026-11-26`), Texte im Bereich `nutrition`. */
export const routes: Routes = [
  {
    path: '',
    canMatch: [withAreaTranslations('nutrition')],
    loadComponent: () => import('./nutrition').then((m) => m.Nutrition),
    data: { title: 'nav.nutrition', icon: 'nutrition' } satisfies PageData,
  },
];
