import { Routes } from '@angular/router';

import { withAreaTranslations } from '../../core/i18n/area-translations';
import { rivalActiveGuard, rivalConsentGuard } from '../../core/rivals/rival.guard';
import { AreaListPlaceholder, AreaPlaceholder } from '../../layout/placeholder/area-placeholder';
import { PageData } from '../../layout/page';

/**
 * Routen des Bereichs (docs/02 §4.3). Einschalten in drei Schritten unter `consent` (#115); alles andere nur mit
 * gültiger Einwilligung ohne Ausschluss, `connect` (Verbinden, #117) zusätzlich nur bei eingeschaltetem Modus.
 * Übersicht und Kontrahent bleiben Platzhalter bis zu ihren Aufgaben (#118, #120).
 */
export const routes: Routes = [
  {
    path: 'consent',
    canMatch: [withAreaTranslations('rivals')],
    loadComponent: () => import('./consent').then((m) => m.RivalConsent),
    data: { title: 'area.rivalsConsent', back: '/settings/rivals' } satisfies PageData,
  },
  {
    path: 'connect',
    canMatch: [withAreaTranslations('rivals')],
    canActivate: [rivalConsentGuard, rivalActiveGuard],
    loadComponent: () => import('./connect').then((m) => m.RivalConnect),
    // Zurück zur Übersicht ab #120, bis dahin zu den Einstellungen
    data: { title: 'area.rivalsConnect', back: '/settings/rivals' } satisfies PageData,
  },
  {
    path: '',
    canActivate: [rivalConsentGuard],
    component: AreaListPlaceholder,
    data: { title: 'nav.rivals', icon: 'rivals' } satisfies PageData,
    children: [
      {
        path: ':id',
        component: AreaPlaceholder,
        data: { title: 'area.rival', icon: 'rivals', back: '/rivals' } satisfies PageData,
      },
    ],
  },
];
