import { Routes } from '@angular/router';

import { withAreaTranslations } from '../../core/i18n/area-translations';
import { AreaPlaceholder } from '../../layout/placeholder/area-placeholder';
import { PageData } from '../../layout/page';

/** Routen des Bereichs (docs/02 §4.3); Platzhalter bis zur Fachaufgabe, geladen erst beim Aufruf. */
export const routes: Routes = [
  {
    path: '',
    // Texte der Diagrammbausteine (#78) liegen im Bereich, damit sie nur hier geladen werden
    canMatch: [withAreaTranslations('statistics')],
    component: AreaPlaceholder,
    data: { title: 'nav.statistics', icon: 'statistics' } satisfies PageData,
  },
];
