import { Routes } from '@angular/router';

import { withAreaTranslations } from '../../core/i18n/area-translations';
import { rivalActiveGuard, rivalConsentGuard } from '../../core/rivals/rival.guard';
import { AreaPlaceholder } from '../../layout/placeholder/area-placeholder';
import { PageData } from '../../layout/page';

/**
 * Routen des Bereichs (docs/02 §4.3). Einschalten in drei Schritten unter `consent` (#115); alles andere nur mit
 * gültiger Einwilligung ohne Ausschluss, `connect` (Verbinden, #117) zusätzlich nur bei eingeschaltetem Modus.
 * Bis zur Übersicht (#120) zeigt `/rivals` die Mitteilungen der Kontrahenten (#118, Ziel der Pushes); der einzelne
 * Kontrahent bleibt Platzhalter.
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
    pathMatch: 'full',
    canMatch: [withAreaTranslations('rivals')],
    canActivate: [rivalConsentGuard],
    loadComponent: () => import('./feed').then((m) => m.RivalFeed),
    data: { title: 'nav.rivals', icon: 'rivals' } satisfies PageData,
  },
  {
    path: ':id',
    canActivate: [rivalConsentGuard],
    component: AreaPlaceholder,
    data: { title: 'area.rival', icon: 'rivals', back: '/rivals' } satisfies PageData,
  },
];
