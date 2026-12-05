import { Routes } from '@angular/router';

import { withAreaTranslations } from '../../core/i18n/area-translations';
import { AreaPlaceholder } from '../../layout/placeholder/area-placeholder';
import { PageData } from '../../layout/page';

/**
 * Gyms (#82, docs/02 §4.3): Suche (`GymSuche`), Anlegen (`GymNameOrt`) und Gym-Seite (`Gym`), je ein eigener
 * Bildschirm; dazu Geräteliste beim Einrichten, Abhakliste der Kopie, `GeraetNeu` und `GeraetBearbeiten` (#84). Dazu der
 * Verlauf (#88).
 */
export const routes: Routes = [
  {
    // `?name=` belegt den Namen aus der Suche vor
    path: 'new',
    loadComponent: () => import('./gym-new').then((m) => m.GymNew),
    data: { title: 'area.gymNew', back: '/gyms' } satisfies PageData,
  },
  {
    // `GymHersteller` (#135, Schritt 2 von 4); `?edit=1` von der Gym-Seite
    path: ':id/manufacturers',
    loadComponent: () => import('./gym-manufacturers').then((m) => m.GymManufacturers),
    data: {
      title: 'area.gymManufacturers',
      back: (params) => `/gyms/${params['id']}`,
    } satisfies PageData,
  },
  {
    // Vorlage wählen (#135, Schritt 3 von 4, nur ohne Hersteller)
    path: ':id/template',
    loadComponent: () => import('./gym-template').then((m) => m.GymTemplate),
    data: {
      title: 'area.gymTemplate',
      back: (params) => `/gyms/${params['id']}/manufacturers`,
    } satisfies PageData,
  },
  {
    // `GymAbhakliste` aus Herstellern oder `?template=` (#135, Schritt 4 von 4); Vorschau braucht `exercises`
    path: ':id/stock',
    canMatch: [withAreaTranslations('exercises')],
    loadComponent: () => import('./gym-stock').then((m) => m.GymStock),
    data: { title: 'area.gymStock', back: (params) => `/gyms/${params['id']}` } satisfies PageData,
  },
  {
    // Geräteliste beim Einrichten (#84; seit #135 nach Abhakliste oder „Ohne Vorlage“)
    path: ':id/setup',
    // Muskelgruppen der ausführbaren Übungen (#85) aus dem Bereich `exercises`
    canMatch: [withAreaTranslations('exercises')],
    loadComponent: () => import('./gym-setup').then((m) => m.GymSetup),
    data: { title: 'area.gymSetup', back: (params) => `/gyms/${params['id']}` } satisfies PageData,
  },
  {
    // Kopie eines anderen Gyms als Abhakliste (#84, FA-GYM-07)
    path: ':id/copy/:sourceId',
    loadComponent: () => import('./gym-checklist').then((m) => m.GymChecklist),
    data: {
      title: 'area.gymChecklist',
      back: (params) => `/gyms/${params['id']}/setup`,
    } satisfies PageData,
  },
  {
    // `?name=`, `?area=`, `?return=setup`; Übungsnamen und -werte aus dem Bereich `exercises`
    path: ':id/equipment/new',
    canMatch: [withAreaTranslations('exercises')],
    loadComponent: () => import('./equipment-new').then((m) => m.EquipmentNew),
    data: {
      title: 'area.equipmentNew',
      back: (params) => `/gyms/${params['id']}`,
    } satisfies PageData,
  },
  {
    path: ':id/equipment/:equipmentId',
    canMatch: [withAreaTranslations('exercises')],
    loadComponent: () => import('./equipment-edit').then((m) => m.EquipmentEdit),
    data: {
      title: 'area.equipmentEdit',
      back: (params) => `/gyms/${params['id']}`,
    } satisfies PageData,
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
    // Änderungsverlauf (#88, `GymVerlauf`); auf dem Desktop zusätzlich als dritte Spalte der Gym-Seite
    path: ':id/history',
    loadComponent: () => import('./gym-history').then((m) => m.GymHistory),
    data: {
      title: 'area.gymHistory',
      back: (params) => `/gyms/${params['id']}`,
    } satisfies PageData,
  },
  {
    // `?offer=1` nach „Das ist es“ beim Anlegen
    path: ':id',
    canMatch: [withAreaTranslations('exercises')],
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
