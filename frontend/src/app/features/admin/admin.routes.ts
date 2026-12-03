import { Routes } from '@angular/router';

import { adminGuard } from '../../core/auth/auth.guard';
import { withAreaTranslations } from '../../core/i18n/area-translations';
import { PageData } from '../../layout/page';
import { AdminLayout } from './admin-layout';

/** Titel im Rahmen bleibt „Administration“; die Seite nennt sich in ihrer Überschrift (h2). */
const page: PageData = { title: 'area.admin' };

/** Administration nur mit ROLE_ADMIN (#44); der Server prüft jeden Aufruf selbst. */
export const routes: Routes = [
  {
    path: '',
    canMatch: [adminGuard, withAreaTranslations('admin')],
    component: AdminLayout,
    data: page,
    children: [
      { path: '', pathMatch: 'full', redirectTo: 'health' },
      {
        path: 'health',
        loadComponent: () => import('./health').then((m) => m.AdminHealth),
        data: page,
      },
      {
        path: 'metrics',
        loadComponent: () => import('./metrics').then((m) => m.AdminMetrics),
        data: page,
      },
      {
        path: 'kpis',
        loadComponent: () => import('./kpis').then((m) => m.AdminKpis),
        data: page,
      },
      {
        path: 'config',
        loadComponent: () => import('./config').then((m) => m.AdminConfig),
        data: page,
      },
      {
        path: 'loggers',
        loadComponent: () => import('./loggers').then((m) => m.AdminLoggers),
        data: page,
      },
      {
        path: 'review',
        canMatch: [withAreaTranslations('exercises'), withAreaTranslations('gyms')],
        loadComponent: () => import('./review').then((m) => m.AdminReview),
        data: page,
      },
      {
        path: 'reactions',
        canMatch: [withAreaTranslations('rivals')],
        loadComponent: () => import('./reactions').then((m) => m.AdminReactions),
        data: page,
      },
      {
        path: 'rival-reports',
        canMatch: [withAreaTranslations('rivals')],
        loadComponent: () => import('./rival-reports').then((m) => m.AdminRivalReports),
        data: page,
      },
      {
        path: 'moderation',
        canMatch: [withAreaTranslations('gyms')],
        loadComponent: () => import('./moderation').then((m) => m.AdminModeration),
        data: page,
      },
      {
        path: 'catalog',
        canMatch: [withAreaTranslations('exercises'), withAreaTranslations('gyms')],
        loadComponent: () => import('./catalog').then((m) => m.AdminCatalog),
        data: page,
      },
      {
        path: 'device-catalog',
        canMatch: [withAreaTranslations('exercises'), withAreaTranslations('gyms')],
        loadComponent: () => import('./device-catalog').then((m) => m.AdminDeviceCatalog),
        data: page,
      },
      {
        path: 'manufacturer-sources',
        canMatch: [withAreaTranslations('exercises'), withAreaTranslations('gyms')],
        loadComponent: () =>
          import('./manufacturer-sources').then((m) => m.AdminManufacturerSources),
        data: page,
      },
      {
        path: 'exercises',
        canMatch: [withAreaTranslations('exercises')],
        loadComponent: () => import('./exercises').then((m) => m.AdminExercises),
        data: page,
      },
      {
        path: 'ai',
        loadComponent: () => import('./ai').then((m) => m.AdminAi),
        data: page,
      },
      {
        path: 'plan-update',
        canMatch: [withAreaTranslations('program')],
        loadComponent: () => import('./plan-update').then((m) => m.AdminPlanUpdate),
        data: page,
      },
      {
        path: 'privacy',
        loadComponent: () => import('./privacy').then((m) => m.AdminPrivacy),
        data: page,
      },
      {
        path: 'invitations',
        loadComponent: () => import('./invitations').then((m) => m.AdminInvitations),
        data: page,
      },
      {
        path: 'users',
        loadComponent: () => import('./users').then((m) => m.AdminUsers),
        data: page,
      },
    ],
  },
];
