import { Routes } from '@angular/router';

import { withAreaTranslations } from '../../core/i18n/area-translations';
import { PageData } from '../../layout/page';

/**
 * Routen des Bereichs (docs/02 §4.3): Programm mit Wochenplan (#106), Texte im Bereich `program`; Planvorschlag
 * prüfen (#108, Texte im globalen Bereich `programProposal`); Versionsverlauf mit Rückkehr (#110).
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
    canMatch: [withAreaTranslations('program')],
    loadComponent: () => import('./history').then((m) => m.ProgramHistory),
    data: { title: 'area.programHistory', icon: 'swap', back: '/program' } satisfies PageData,
  },
];
