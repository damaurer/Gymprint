import { Routes } from '@angular/router';

import { AreaPlaceholder } from '../../layout/placeholder/area-placeholder';
import { PageData } from '../../layout/page';

/**
 * Gyms (#82, docs/02 §4.3): Suche (`GymSuche`), Anlegen (`GymNameOrt`) und Gym-Seite (`Gym`), je ein eigener
 * Bildschirm; Geräte pflegen (#84) und Verlauf (#88) folgen mit ihren Aufgaben.
 */
export const routes: Routes = [
  {
    // `?name=` belegt den Namen aus der Suche vor
    path: 'new',
    loadComponent: () => import('./gym-new').then((m) => m.GymNew),
    data: { title: 'area.gymNew', back: '/gyms' } satisfies PageData,
  },
  {
    path: ':id/edit',
    component: AreaPlaceholder,
    data: {
      title: 'area.gymEdit',
      icon: 'edit',
      back: (params) => `/gyms/${params['id']}`,
    } satisfies PageData,
  },
  {
    path: ':id/history',
    component: AreaPlaceholder,
    data: {
      title: 'area.gymHistory',
      icon: 'swap',
      back: (params) => `/gyms/${params['id']}`,
    } satisfies PageData,
  },
  {
    // `?offer=1` nach „Das ist es“ beim Anlegen
    path: ':id',
    loadComponent: () => import('./gym-page').then((m) => m.GymPage),
    data: { title: 'area.gym', back: '/gyms' } satisfies PageData,
  },
  {
    path: '',
    pathMatch: 'full',
    loadComponent: () => import('./gym-search').then((m) => m.GymSearch),
    data: { title: 'area.gyms' } satisfies PageData,
  },
];
