import { Routes } from '@angular/router';

import { withAreaTranslations } from '../../core/i18n/area-translations';
import { AreaPlaceholder } from '../../layout/placeholder/area-placeholder';
import { PageData } from '../../layout/page';

/**
 * Routen des Bereichs (docs/02 §4.3): Programm mit Wochenplan (#106), Texte im Bereich `program`; Planvorschlag
 * prüfen (#108, Texte im globalen Bereich `programProposal`); Versionsverlauf (#110) noch als Platzhalter.
 */
export const routes: Routes = [
  {
    path: '',
    canMatch: [withAreaTranslations('program')],
    loadComponent: () => import('./program').then((m) => m.Program),
    data: { title: 'area.program', icon: 'target' } satisfies PageData,
  },
  {
    path: 'proposal',
    canMatch: [withAreaTranslations('program')],
    loadComponent: () => import('./proposal-review').then((m) => m.ProgramProposalReview),
    data: { title: 'area.programProposal', icon: 'sparkle', back: '/program' } satisfies PageData,
  },
  {
    path: 'history',
    component: AreaPlaceholder,
    data: { title: 'area.programHistory', icon: 'swap', back: '/program' } satisfies PageData,
  },
];
