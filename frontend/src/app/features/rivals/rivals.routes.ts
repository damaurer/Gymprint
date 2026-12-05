import { Routes } from '@angular/router';

import { withAreaTranslations } from '../../core/i18n/area-translations';
import { rivalActiveGuard, rivalConsentGuard } from '../../core/rivals/rival.guard';
import { PageData } from '../../layout/page';

/**
 * Routen des Bereichs (docs/02 §4.3). Einschalten in drei Schritten unter `consent` (#115); alles andere nur mit
 * gültiger Einwilligung ohne Ausschluss, `connect` (Verbinden, #117) zusätzlich nur bei eingeschaltetem Modus.
 * `/rivals` ist die Übersicht (#120, Ziel der Pushes), `all` alle Kontrahenten, `blocked` blockierte Personen und
 * `:id` ein Kontrahent.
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
    data: { title: 'area.rivalsConnect', back: '/rivals' } satisfies PageData,
  },
  {
    path: '',
    pathMatch: 'full',
    canMatch: [withAreaTranslations('rivals')],
    canActivate: [rivalConsentGuard],
    loadComponent: () => import('./overview').then((m) => m.RivalOverview),
    data: { title: 'nav.rivals', icon: 'rivals' } satisfies PageData,
  },
  {
    path: 'all',
    canMatch: [withAreaTranslations('rivals')],
    canActivate: [rivalConsentGuard],
    loadComponent: () => import('./all').then((m) => m.RivalAll),
    data: { title: 'area.rivalsAll', back: '/rivals' } satisfies PageData,
  },
  {
    path: 'blocked',
    canMatch: [withAreaTranslations('rivals')],
    canActivate: [rivalConsentGuard],
    loadComponent: () => import('./blocked').then((m) => m.RivalBlockedList),
    data: { title: 'area.rivalsBlocked', back: '/settings/rivals' } satisfies PageData,
  },
  {
    path: ':id',
    canMatch: [withAreaTranslations('rivals'), withAreaTranslations('statistics')],
    canActivate: [rivalConsentGuard],
    loadComponent: () => import('./detail').then((m) => m.RivalDetail),
    data: { title: 'area.rival', icon: 'rivals', back: '/rivals' } satisfies PageData,
  },
];
