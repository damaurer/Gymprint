import { isDevMode } from '@angular/core';
import { Routes } from '@angular/router';

import { guestGuard, signedInGuard } from './core/auth/auth.guard';
import { withAreaTranslations } from './core/i18n/area-translations';
import { consentGuard } from './core/privacy/consent.guard';
import { PageData } from './layout/page';
import { Shell } from './layout/shell';

/**
 * Routen nach docs/02 §4.3. Jeder Bereich ist eine eigene Routendatei und wird erst beim Aufruf
 * geladen (docs/04 §9); bis dahin zeigt der Rahmen ein Skeleton. Alles im Rahmen und das Training verlangen eine
 * Anmeldung (#42) und die Einwilligung in die aktuellen Datenschutzhinweise (#45); Admin (#44) und
 * Kontrahenten-Modus (#115) schützen ihre Bereiche selbst.
 */
export const routes: Routes = [
  {
    // Aktives Training im Vollbild, ohne Kopfzeile und Navigation
    path: 'workout',
    // Erfassungsart wechseln (#68) nutzt das Sheet und die Namen aus Plänen und Übungsbibliothek
    canMatch: [
      signedInGuard,
      consentGuard,
      withAreaTranslations('plans'),
      withAreaTranslations('exercises'),
    ],
    loadComponent: () => import('./features/workout/workout').then((m) => m.Workout),
    data: { title: 'workout.title' } satisfies PageData,
  },
  {
    // Ergebnis nach dem Training (#67) im Vollbild, wie das Training ohne Kopfzeile und Navigation
    path: 'result/:id',
    // Namen der Muskelgruppen für die Körperkarte (ADR 0121) stehen im Bereich der Übungsbibliothek
    canMatch: [signedInGuard, consentGuard, withAreaTranslations('exercises')],
    loadComponent: () => import('./features/workout/result/result').then((m) => m.Result),
    data: { title: 'workout.result.title' } satisfies PageData,
  },
  {
    // Öffentliche Startseite mit Login (#42), ohne Rahmen
    path: 'welcome',
    canMatch: [guestGuard],
    loadComponent: () => import('./features/welcome/welcome').then((m) => m.Welcome),
    data: { title: 'area.welcome' } satisfies PageData,
  },
  {
    // Bestätigung der Datenschutzhinweise vor der Nutzung (#45), ohne Rahmen
    path: 'consent',
    canMatch: [signedInGuard, withAreaTranslations('privacy')],
    loadComponent: () => import('./features/privacy/consent').then((m) => m.Consent),
    data: { title: 'area.privacy' } satisfies PageData,
  },
  {
    // Geteilter Plan (#62), ohne Rahmen: auch ohne Anmeldung erreichbar, die Seite bittet selbst darum. Die Einwilligung
    // prüft der Guard nur mit Sitzung (ohne Sitzung lässt er durch).
    path: 'share',
    canMatch: [consentGuard, withAreaTranslations('plans')],
    loadChildren: () => import('./features/share/share.routes').then((m) => m.routes),
  },
  {
    // Musterseite des Designsystems (#32), ohne Anmeldung und ohne Daten
    path: 'design',
    loadComponent: () => import('./features/design/design-system').then((m) => m.DesignSystem),
    data: { title: 'design.title' } satisfies PageData,
  },
  {
    // Lebende Referenz der Basisbausteine (#34), nur im Entwicklungsbuild (pnpm start)
    path: 'dev/ui',
    canMatch: [() => isDevMode(), withAreaTranslations('statistics')],
    loadComponent: () => import('./features/dev-ui/dev-ui').then((m) => m.DevUi),
    data: { title: 'devUi.title' } satisfies PageData,
  },
  {
    // Der Rahmen gehört zum main-Bundle (#258, ADR 0113): Jeder angemeldete Bildschirm außer dem Training braucht ihn.
    path: '',
    canMatch: [signedInGuard, consentGuard],
    component: Shell,
    children: [
      {
        path: '',
        pathMatch: 'full',
        loadComponent: () => import('./features/home/home').then((m) => m.Home),
        data: { title: 'nav.home', brand: true } satisfies PageData,
      },
      {
        path: 'plans',
        loadChildren: () => import('./features/plans/plans.routes').then((m) => m.routes),
      },
      {
        path: 'history',
        loadChildren: () => import('./features/history/history.routes').then((m) => m.routes),
      },
      {
        path: 'statistics',
        loadChildren: () => import('./features/statistics/statistics.routes').then((m) => m.routes),
      },
      {
        path: 'nutrition',
        loadChildren: () => import('./features/nutrition/nutrition.routes').then((m) => m.routes),
      },
      {
        path: 'coach',
        loadChildren: () => import('./features/coach/coach.routes').then((m) => m.routes),
      },
      {
        path: 'exercises',
        loadChildren: () => import('./features/exercises/exercises.routes').then((m) => m.routes),
      },
      {
        path: 'settings',
        loadChildren: () => import('./features/settings/settings.routes').then((m) => m.routes),
      },
      {
        path: 'program',
        loadChildren: () => import('./features/program/program.routes').then((m) => m.routes),
      },
      {
        path: 'profile',
        loadChildren: () => import('./features/profile/profile.routes').then((m) => m.routes),
      },
      {
        path: 'onboarding',
        loadChildren: () => import('./features/onboarding/onboarding.routes').then((m) => m.routes),
      },
      {
        path: 'gyms',
        canMatch: [withAreaTranslations('gyms')],
        loadChildren: () => import('./features/gyms/gyms.routes').then((m) => m.routes),
      },
      {
        path: 'rivals',
        loadChildren: () => import('./features/rivals/rivals.routes').then((m) => m.routes),
      },
      {
        path: 'admin',
        loadChildren: () => import('./features/admin/admin.routes').then((m) => m.routes),
      },
    ],
  },
  { path: '**', redirectTo: '' },
];
